"""
Tests for BoundaryDetectionAgent.
"""

from unittest.mock import AsyncMock

import pytest

from document_splitting_service.agents.boundary_detection import BoundaryDetectionAgent
from document_splitting_service.strategies.base import BoundaryResult


class TestBoundaryDetectionAgentInit:
    """Tests for BoundaryDetectionAgent initialization."""

    def test_init_with_single_strategy(self, mock_boundary_strategy, mock_config):
        """Test initialization with a single strategy."""
        agent = BoundaryDetectionAgent(
            strategies=[mock_boundary_strategy],
            config=mock_config,
            combination_method="weighted",
        )

        assert len(agent.strategies) == 1
        assert agent.combination_method == "weighted"
        assert agent.config == mock_config

    def test_init_with_multiple_strategies(self, mock_boundary_strategy, mock_config):
        """Test initialization with multiple strategies."""
        strategy1 = mock_boundary_strategy
        strategy2 = AsyncMock()
        strategy2.name = "strategy2"
        strategy2.weight = 0.5

        agent = BoundaryDetectionAgent(
            strategies=[strategy1, strategy2],
            config=mock_config,
            combination_method="voting",
        )

        assert len(agent.strategies) == 2
        assert agent.combination_method == "voting"

    def test_init_fails_without_strategies(self, mock_config):
        """Test that initialization fails without strategies."""
        with pytest.raises(ValueError, match="At least one detection strategy required"):
            BoundaryDetectionAgent(strategies=[], config=mock_config)


@pytest.mark.asyncio
class TestBoundaryDetectionAgentDetect:
    """Tests for BoundaryDetectionAgent.detect_boundary()."""

    async def test_single_strategy_direct_execution(
        self, mock_boundary_strategy, mock_config, sample_image_bytes
    ):
        """Test that single strategy is executed directly without combination."""
        agent = BoundaryDetectionAgent(
            strategies=[mock_boundary_strategy],
            config=mock_config,
        )

        result = await agent.detect_boundary(
            current_image=sample_image_bytes,
            next_image=sample_image_bytes,
        )

        # Strategy should be called once
        mock_boundary_strategy.detect.assert_called_once()

        # Result should be the strategy's result
        assert result.is_boundary is True
        assert result.confidence == 0.95

    async def test_last_page_handling(
        self, mock_boundary_strategy, mock_config, sample_image_bytes
    ):
        """Test handling when next_image is None (last page)."""
        agent = BoundaryDetectionAgent(
            strategies=[mock_boundary_strategy],
            config=mock_config,
        )

        result = await agent.detect_boundary(
            current_image=sample_image_bytes,
            next_image=None,
        )

        # Strategy should still be called
        mock_boundary_strategy.detect.assert_called_once()

    async def test_multiple_strategies_weighted_combination(self, mock_config, sample_image_bytes):
        """Test weighted combination of multiple strategies."""
        # Create two strategies with different results
        strategy1 = AsyncMock()
        strategy1.name = "strategy1"
        strategy1.weight = 0.7
        strategy1.detect = AsyncMock(
            return_value=BoundaryResult(
                is_boundary=True,
                confidence=0.90,
                reasoning="Strategy 1 says boundary",
                detection_method="strategy1",
            )
        )

        strategy2 = AsyncMock()
        strategy2.name = "strategy2"
        strategy2.weight = 0.3
        strategy2.detect = AsyncMock(
            return_value=BoundaryResult(
                is_boundary=False,
                confidence=0.40,
                reasoning="Strategy 2 says no boundary",
                detection_method="strategy2",
            )
        )

        agent = BoundaryDetectionAgent(
            strategies=[strategy1, strategy2],
            config=mock_config,
            combination_method="weighted",
        )

        result = await agent.detect_boundary(
            current_image=sample_image_bytes,
            next_image=sample_image_bytes,
        )

        # Weighted confidence = (0.90 * 0.7 + 0.40 * 0.3) / 1.0 = 0.75
        # is_boundary = 0.75 > 0.5 = True
        assert result.is_boundary is True
        assert result.confidence == pytest.approx(0.75, abs=0.01)
        assert result.detection_method == "weighted_combination"

    async def test_multiple_strategies_voting_combination(self, mock_config, sample_image_bytes):
        """Test voting combination of multiple strategies."""
        # Create three strategies: 2 vote boundary, 1 votes no boundary
        strategy1 = AsyncMock()
        strategy1.name = "strategy1"
        strategy1.weight = 1.0
        strategy1.detect = AsyncMock(
            return_value=BoundaryResult(
                is_boundary=True, confidence=0.90, reasoning="Yes", detection_method="s1"
            )
        )

        strategy2 = AsyncMock()
        strategy2.name = "strategy2"
        strategy2.weight = 1.0
        strategy2.detect = AsyncMock(
            return_value=BoundaryResult(
                is_boundary=True, confidence=0.85, reasoning="Yes", detection_method="s2"
            )
        )

        strategy3 = AsyncMock()
        strategy3.name = "strategy3"
        strategy3.weight = 1.0
        strategy3.detect = AsyncMock(
            return_value=BoundaryResult(
                is_boundary=False, confidence=0.70, reasoning="No", detection_method="s3"
            )
        )

        agent = BoundaryDetectionAgent(
            strategies=[strategy1, strategy2, strategy3],
            config=mock_config,
            combination_method="voting",
        )

        result = await agent.detect_boundary(
            current_image=sample_image_bytes,
            next_image=sample_image_bytes,
        )

        # 2 out of 3 vote boundary = majority
        assert result.is_boundary is True
        assert result.detection_method == "voting"
        # Confidence = average of agreeing strategies (0.90 + 0.85) / 2 = 0.875
        assert result.confidence == pytest.approx(0.875, abs=0.01)

    async def test_cascade_combination_high_confidence_wins(self, mock_config, sample_image_bytes):
        """Test cascade combination where first high-confidence result wins."""
        # First strategy has high confidence (>= 0.85)
        strategy1 = AsyncMock()
        strategy1.name = "strategy1"
        strategy1.weight = 1.0
        strategy1.detect = AsyncMock(
            return_value=BoundaryResult(
                is_boundary=True,
                confidence=0.95,
                reasoning="High confidence",
                detection_method="s1",
            )
        )

        # Second strategy would be lower confidence
        strategy2 = AsyncMock()
        strategy2.name = "strategy2"
        strategy2.weight = 1.0
        strategy2.detect = AsyncMock(
            return_value=BoundaryResult(
                is_boundary=False,
                confidence=0.60,
                reasoning="Low confidence",
                detection_method="s2",
            )
        )

        agent = BoundaryDetectionAgent(
            strategies=[strategy1, strategy2],
            config=mock_config,
            combination_method="cascade",
        )

        result = await agent.detect_boundary(
            current_image=sample_image_bytes,
            next_image=sample_image_bytes,
        )

        # First strategy wins (>= 0.85 threshold)
        assert result.is_boundary is True
        assert result.confidence == 0.95
        assert "cascade" in result.detection_method

    async def test_strategy_failure_handling(self, mock_config, sample_image_bytes):
        """Test graceful handling when a strategy fails."""
        # Strategy 1 fails
        strategy1 = AsyncMock()
        strategy1.name = "failing_strategy"
        strategy1.weight = 0.5
        strategy1.detect = AsyncMock(side_effect=Exception("Strategy failed"))

        # Strategy 2 succeeds
        strategy2 = AsyncMock()
        strategy2.name = "working_strategy"
        strategy2.weight = 0.5
        strategy2.detect = AsyncMock(
            return_value=BoundaryResult(
                is_boundary=True, confidence=0.90, reasoning="Success", detection_method="s2"
            )
        )

        agent = BoundaryDetectionAgent(
            strategies=[strategy1, strategy2],
            config=mock_config,
            combination_method="weighted",
        )

        result = await agent.detect_boundary(
            current_image=sample_image_bytes,
            next_image=sample_image_bytes,
        )

        # Should use only the working strategy
        assert result.is_boundary is True
        assert result.confidence == 0.90

    async def test_all_strategies_fail(self, mock_config, sample_image_bytes):
        """Test handling when all strategies fail."""
        strategy1 = AsyncMock()
        strategy1.name = "failing1"
        strategy1.detect = AsyncMock(side_effect=Exception("Fail 1"))

        strategy2 = AsyncMock()
        strategy2.name = "failing2"
        strategy2.detect = AsyncMock(side_effect=Exception("Fail 2"))

        agent = BoundaryDetectionAgent(
            strategies=[strategy1, strategy2],
            config=mock_config,
        )

        result = await agent.detect_boundary(
            current_image=sample_image_bytes,
            next_image=sample_image_bytes,
        )

        # Should return safe default
        assert result.is_boundary is False
        assert result.confidence == 0.0
        assert "error" in result.detection_method
        assert "All detection strategies failed" in result.reasoning
