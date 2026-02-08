"""
Tests for RegisterDetectionAgent.
"""

from unittest.mock import AsyncMock

import pytest

from document_splitting_service.agents.register_detection import RegisterDetectionAgent
from document_splitting_service.strategies.base import RegisterResult


class TestRegisterDetectionAgentInit:
    """Tests for RegisterDetectionAgent initialization."""

    def test_init_with_single_strategy(self, mock_register_strategy, mock_config):
        """Test initialization with a single strategy."""
        agent = RegisterDetectionAgent(
            strategies=[mock_register_strategy],
            combination_method="weighted",
            config=mock_config,
        )

        assert len(agent.strategies) == 1
        assert agent.combination_method == "weighted"

    def test_init_with_multiple_strategies(self, mock_register_strategy, mock_config):
        """Test initialization with multiple strategies."""
        strategy1 = mock_register_strategy
        strategy2 = AsyncMock()
        strategy2.name = "strategy2"
        strategy2.weight = 0.5
        strategy2.requires_llm = True

        agent = RegisterDetectionAgent(
            strategies=[strategy1, strategy2],
            combination_method="voting",
            config=mock_config,
        )

        assert len(agent.strategies) == 2

    def test_init_fails_without_strategies(self):
        """Test that initialization fails without strategies."""
        with pytest.raises(ValueError, match="At least one detection strategy required"):
            RegisterDetectionAgent(strategies=[], combination_method="weighted")

    def test_init_validates_combination_method(self, mock_register_strategy):
        """Test that initialization validates combination method."""
        with pytest.raises(ValueError, match="Invalid combination method: invalid_method"):
            RegisterDetectionAgent(
                strategies=[mock_register_strategy],
                combination_method="invalid_method",
            )

    def test_init_accepts_valid_combination_methods(self, mock_register_strategy):
        """Test that all valid combination methods are accepted."""
        valid_methods = ["weighted", "voting", "any", "all"]

        for method in valid_methods:
            agent = RegisterDetectionAgent(
                strategies=[mock_register_strategy],
                combination_method=method,
            )
            assert agent.combination_method == method


@pytest.mark.asyncio
class TestRegisterDetectionAgentDetect:
    """Tests for RegisterDetectionAgent.detect_register()."""

    async def test_single_strategy_direct_execution(
        self, mock_register_strategy, sample_image_bytes
    ):
        """Test that single strategy is executed directly without combination."""
        agent = RegisterDetectionAgent(
            strategies=[mock_register_strategy],
            combination_method="weighted",
        )

        result = await agent.detect_register(image=sample_image_bytes)

        # Strategy should be called once
        mock_register_strategy.detect.assert_called_once()

        # Result should be the strategy's result
        assert result.is_register is False
        assert result.confidence == 0.80

    async def test_weighted_combination(self, sample_image_bytes):
        """Test weighted combination of multiple strategies."""
        # Strategy 1: High confidence register detection (70% weight)
        strategy1 = AsyncMock()
        strategy1.name = "vision"
        strategy1.weight = 0.7
        strategy1.requires_llm = True
        strategy1.detect = AsyncMock(
            return_value=RegisterResult(
                is_register=True,
                confidence=0.95,
                reasoning="Colored separator page",
                detection_method="vision",
            )
        )

        # Strategy 2: Low confidence no register (30% weight)
        strategy2 = AsyncMock()
        strategy2.name = "dimension"
        strategy2.weight = 0.3
        strategy2.requires_llm = False
        strategy2.detect = AsyncMock(
            return_value=RegisterResult(
                is_register=False,
                confidence=0.30,
                reasoning="Portrait orientation",
                detection_method="dimension",
            )
        )

        agent = RegisterDetectionAgent(
            strategies=[strategy1, strategy2],
            combination_method="weighted",
        )

        result = await agent.detect_register(image=sample_image_bytes)

        # Weighted confidence = (0.95 * 0.7 + 0.30 * 0.3) / 1.0 = 0.755
        # is_register = 0.755 > 0.5 = True
        assert result.is_register is True
        assert result.confidence == pytest.approx(0.755, abs=0.01)
        assert result.detection_method == "weighted_combination"

    async def test_voting_combination_majority_yes(self, sample_image_bytes):
        """Test voting combination where majority votes yes."""
        # 3 strategies: 2 vote register, 1 votes not register
        strategy1 = AsyncMock()
        strategy1.name = "s1"
        strategy1.weight = 1.0
        strategy1.requires_llm = False
        strategy1.detect = AsyncMock(
            return_value=RegisterResult(
                is_register=True, confidence=0.90, reasoning="Yes", detection_method="s1"
            )
        )

        strategy2 = AsyncMock()
        strategy2.name = "s2"
        strategy2.weight = 1.0
        strategy2.requires_llm = False
        strategy2.detect = AsyncMock(
            return_value=RegisterResult(
                is_register=True, confidence=0.85, reasoning="Yes", detection_method="s2"
            )
        )

        strategy3 = AsyncMock()
        strategy3.name = "s3"
        strategy3.weight = 1.0
        strategy3.requires_llm = False
        strategy3.detect = AsyncMock(
            return_value=RegisterResult(
                is_register=False, confidence=0.70, reasoning="No", detection_method="s3"
            )
        )

        agent = RegisterDetectionAgent(
            strategies=[strategy1, strategy2, strategy3],
            combination_method="voting",
        )

        result = await agent.detect_register(image=sample_image_bytes)

        # 2 out of 3 vote register = majority yes
        assert result.is_register is True
        assert result.detection_method == "voting"
        # Confidence = average of agreeing strategies (0.90 + 0.85) / 2 = 0.875
        assert result.confidence == pytest.approx(0.875, abs=0.01)

    async def test_any_combination_high_recall(self, sample_image_bytes):
        """Test 'any' combination (high recall - register if ANY strategy detects)."""
        # 3 strategies: only 1 detects register
        strategy1 = AsyncMock()
        strategy1.name = "s1"
        strategy1.weight = 0.5
        strategy1.requires_llm = False
        strategy1.detect = AsyncMock(
            return_value=RegisterResult(
                is_register=False, confidence=0.20, reasoning="No", detection_method="s1"
            )
        )

        strategy2 = AsyncMock()
        strategy2.name = "s2"
        strategy2.weight = 0.3
        strategy2.requires_llm = False
        strategy2.detect = AsyncMock(
            return_value=RegisterResult(
                is_register=True,
                confidence=0.95,
                reasoning="Landscape detected",
                detection_method="s2",
            )
        )

        strategy3 = AsyncMock()
        strategy3.name = "s3"
        strategy3.weight = 0.2
        strategy3.requires_llm = False
        strategy3.detect = AsyncMock(
            return_value=RegisterResult(
                is_register=False, confidence=0.10, reasoning="No", detection_method="s3"
            )
        )

        agent = RegisterDetectionAgent(
            strategies=[strategy1, strategy2, strategy3],
            combination_method="any",
        )

        result = await agent.detect_register(image=sample_image_bytes)

        # ANY strategy detected = True
        assert result.is_register is True
        # Uses highest confidence from detecting strategies
        assert result.confidence == 0.95
        assert "any" in result.detection_method

    async def test_any_combination_all_negative(self, sample_image_bytes):
        """Test 'any' combination when all strategies say no register."""
        strategy1 = AsyncMock()
        strategy1.name = "s1"
        strategy1.weight = 1.0
        strategy1.requires_llm = False
        strategy1.detect = AsyncMock(
            return_value=RegisterResult(
                is_register=False, confidence=0.80, reasoning="No", detection_method="s1"
            )
        )

        strategy2 = AsyncMock()
        strategy2.name = "s2"
        strategy2.weight = 1.0
        strategy2.requires_llm = False
        strategy2.detect = AsyncMock(
            return_value=RegisterResult(
                is_register=False, confidence=0.90, reasoning="No", detection_method="s2"
            )
        )

        agent = RegisterDetectionAgent(
            strategies=[strategy1, strategy2],
            combination_method="any",
        )

        result = await agent.detect_register(image=sample_image_bytes)

        # No strategy detected = False
        assert result.is_register is False
        # High confidence in negative result
        assert result.confidence == 1.0
        assert "No strategy detected register" in result.reasoning

    async def test_all_combination_high_precision(self, sample_image_bytes):
        """Test 'all' combination (high precision - register if ALL strategies agree)."""
        # All 3 strategies agree: register
        strategy1 = AsyncMock()
        strategy1.name = "s1"
        strategy1.weight = 1.0
        strategy1.requires_llm = False
        strategy1.detect = AsyncMock(
            return_value=RegisterResult(
                is_register=True, confidence=0.95, reasoning="Yes", detection_method="s1"
            )
        )

        strategy2 = AsyncMock()
        strategy2.name = "s2"
        strategy2.weight = 1.0
        strategy2.requires_llm = False
        strategy2.detect = AsyncMock(
            return_value=RegisterResult(
                is_register=True, confidence=0.90, reasoning="Yes", detection_method="s2"
            )
        )

        strategy3 = AsyncMock()
        strategy3.name = "s3"
        strategy3.weight = 1.0
        strategy3.requires_llm = False
        strategy3.detect = AsyncMock(
            return_value=RegisterResult(
                is_register=True, confidence=0.85, reasoning="Yes", detection_method="s3"
            )
        )

        agent = RegisterDetectionAgent(
            strategies=[strategy1, strategy2, strategy3],
            combination_method="all",
        )

        result = await agent.detect_register(image=sample_image_bytes)

        # ALL strategies agree = True
        assert result.is_register is True
        # Uses minimum confidence (conservative)
        assert result.confidence == 0.85
        assert "all_agree" in result.detection_method

    async def test_all_combination_one_disagrees(self, sample_image_bytes):
        """Test 'all' combination when one strategy disagrees."""
        strategy1 = AsyncMock()
        strategy1.name = "s1"
        strategy1.weight = 1.0
        strategy1.requires_llm = False
        strategy1.detect = AsyncMock(
            return_value=RegisterResult(
                is_register=True, confidence=0.95, reasoning="Yes", detection_method="s1"
            )
        )

        strategy2 = AsyncMock()
        strategy2.name = "s2"
        strategy2.weight = 1.0
        strategy2.requires_llm = False
        strategy2.detect = AsyncMock(
            return_value=RegisterResult(
                is_register=False,  # Disagrees
                confidence=0.70,
                reasoning="No",
                detection_method="s2",
            )
        )

        agent = RegisterDetectionAgent(
            strategies=[strategy1, strategy2],
            combination_method="all",
        )

        result = await agent.detect_register(image=sample_image_bytes)

        # Not all agree = False
        assert result.is_register is False
        assert "all_disagree" in result.detection_method

    async def test_strategy_failure_handling(self, sample_image_bytes):
        """Test graceful handling when a strategy fails."""
        # Strategy 1 fails
        strategy1 = AsyncMock()
        strategy1.name = "failing"
        strategy1.weight = 0.5
        strategy1.requires_llm = False
        strategy1.detect = AsyncMock(side_effect=Exception("Failed"))

        # Strategy 2 succeeds
        strategy2 = AsyncMock()
        strategy2.name = "working"
        strategy2.weight = 0.5
        strategy2.requires_llm = False
        strategy2.detect = AsyncMock(
            return_value=RegisterResult(
                is_register=True, confidence=0.90, reasoning="Success", detection_method="s2"
            )
        )

        agent = RegisterDetectionAgent(
            strategies=[strategy1, strategy2],
            combination_method="weighted",
        )

        result = await agent.detect_register(image=sample_image_bytes)

        # Should use only the working strategy
        assert result.is_register is True
        assert result.confidence == 0.90

    async def test_all_strategies_fail(self, sample_image_bytes):
        """Test handling when all strategies fail."""
        strategy1 = AsyncMock()
        strategy1.name = "failing1"
        strategy1.requires_llm = False
        strategy1.detect = AsyncMock(side_effect=Exception("Fail 1"))

        strategy2 = AsyncMock()
        strategy2.name = "failing2"
        strategy2.requires_llm = False
        strategy2.detect = AsyncMock(side_effect=Exception("Fail 2"))

        agent = RegisterDetectionAgent(
            strategies=[strategy1, strategy2],
            combination_method="weighted",
        )

        result = await agent.detect_register(image=sample_image_bytes)

        # Should return safe default (not a register, low confidence)
        assert result.is_register is False
        assert result.confidence == 0.0
        assert "error" in result.detection_method
        assert "All detection strategies failed" in result.reasoning
