"""
Tests for strategy base classes and result models.
"""

import pytest
from pydantic import ValidationError

from document_splitting_service.strategies.base import (
    BoundaryDetectionStrategy,
    BoundaryResult,
    RegisterDetectionStrategy,
    RegisterResult,
)


class TestBoundaryResult:
    """Tests for BoundaryResult model."""

    def test_create_valid_result(self):
        """Test creating a valid BoundaryResult."""
        result = BoundaryResult(
            is_boundary=True,
            confidence=0.95,
            reasoning="Logo change detected",
            detection_method="vision",
        )

        assert result.is_boundary is True
        assert result.confidence == 0.95
        assert result.reasoning == "Logo change detected"
        assert result.detection_method == "vision"
        assert result.metadata == {}

    def test_create_with_metadata(self):
        """Test creating BoundaryResult with metadata."""
        result = BoundaryResult(
            is_boundary=False,
            confidence=0.30,
            reasoning="Same letterhead",
            detection_method="vision",
            metadata={"logo_similarity": 0.95, "sender": "same"},
        )

        assert result.metadata["logo_similarity"] == 0.95
        assert result.metadata["sender"] == "same"

    def test_confidence_must_be_between_0_and_1(self):
        """Test that confidence is validated to be between 0 and 1."""
        # Valid confidence
        result = BoundaryResult(
            is_boundary=True, confidence=0.5, reasoning="test", detection_method="test"
        )
        assert result.confidence == 0.5

        # Invalid confidence > 1
        with pytest.raises(ValidationError):
            BoundaryResult(
                is_boundary=True,
                confidence=1.5,
                reasoning="test",
                detection_method="test",
            )

        # Invalid confidence < 0
        with pytest.raises(ValidationError):
            BoundaryResult(
                is_boundary=True,
                confidence=-0.1,
                reasoning="test",
                detection_method="test",
            )

    def test_immutable(self):
        """Test that BoundaryResult is immutable."""
        result = BoundaryResult(
            is_boundary=True, confidence=0.95, reasoning="test", detection_method="test"
        )

        with pytest.raises(ValidationError):
            result.is_boundary = False


class TestRegisterResult:
    """Tests for RegisterResult model."""

    def test_create_valid_result(self):
        """Test creating a valid RegisterResult."""
        result = RegisterResult(
            is_register=True,
            confidence=0.90,
            reasoning="Landscape orientation detected",
            detection_method="dimension",
        )

        assert result.is_register is True
        assert result.confidence == 0.90
        assert result.reasoning == "Landscape orientation detected"
        assert result.detection_method == "dimension"
        assert result.metadata == {}

    def test_create_with_metadata(self):
        """Test creating RegisterResult with metadata."""
        result = RegisterResult(
            is_register=True,
            confidence=0.85,
            reasoning="Aspect ratio exceeds threshold",
            detection_method="dimension",
            metadata={"aspect_ratio": 2.0, "threshold": 1.5},
        )

        assert result.metadata["aspect_ratio"] == 2.0
        assert result.metadata["threshold"] == 1.5

    def test_confidence_validation(self):
        """Test confidence validation."""
        # Valid
        result = RegisterResult(
            is_register=False, confidence=0.0, reasoning="test", detection_method="test"
        )
        assert result.confidence == 0.0

        # Invalid > 1
        with pytest.raises(ValidationError):
            RegisterResult(
                is_register=True, confidence=1.1, reasoning="test", detection_method="test"
            )

    def test_immutable(self):
        """Test that RegisterResult is immutable."""
        result = RegisterResult(
            is_register=True, confidence=0.90, reasoning="test", detection_method="test"
        )

        with pytest.raises(ValidationError):
            result.confidence = 0.50


class TestBoundaryDetectionStrategy:
    """Tests for BoundaryDetectionStrategy abstract base class."""

    def test_cannot_instantiate_abstract_class(self):
        """Test that BoundaryDetectionStrategy cannot be instantiated directly."""
        with pytest.raises(TypeError):
            BoundaryDetectionStrategy()

    def test_must_implement_detect(self):
        """Test that subclasses must implement detect()."""

        class InvalidStrategy(BoundaryDetectionStrategy):
            @property
            def name(self):
                return "invalid"

        with pytest.raises(TypeError):
            InvalidStrategy()

    def test_must_implement_name(self):
        """Test that subclasses must implement name property."""

        class InvalidStrategy(BoundaryDetectionStrategy):
            async def detect(self, current_image, next_image, context=None):
                pass

        with pytest.raises(TypeError):
            InvalidStrategy()

    def test_default_weight(self):
        """Test that default weight is 1.0."""

        class ValidStrategy(BoundaryDetectionStrategy):
            @property
            def name(self):
                return "valid"

            async def detect(self, current_image, next_image, context=None):
                return BoundaryResult(
                    is_boundary=False,
                    confidence=0.5,
                    reasoning="test",
                    detection_method="test",
                )

        strategy = ValidStrategy()
        assert strategy.weight == 1.0


class TestRegisterDetectionStrategy:
    """Tests for RegisterDetectionStrategy abstract base class."""

    def test_cannot_instantiate_abstract_class(self):
        """Test that RegisterDetectionStrategy cannot be instantiated directly."""
        with pytest.raises(TypeError):
            RegisterDetectionStrategy()

    def test_must_implement_detect(self):
        """Test that subclasses must implement detect()."""

        class InvalidStrategy(RegisterDetectionStrategy):
            @property
            def name(self):
                return "invalid"

        with pytest.raises(TypeError):
            InvalidStrategy()

    def test_must_implement_name(self):
        """Test that subclasses must implement name property."""

        class InvalidStrategy(RegisterDetectionStrategy):
            async def detect(self, image):
                pass

        with pytest.raises(TypeError):
            InvalidStrategy()

    def test_default_weight(self):
        """Test that default weight is 1.0."""

        class ValidStrategy(RegisterDetectionStrategy):
            @property
            def name(self):
                return "valid"

            async def detect(self, image):
                return RegisterResult(
                    is_register=False,
                    confidence=0.5,
                    reasoning="test",
                    detection_method="test",
                )

        strategy = ValidStrategy()
        assert strategy.weight == 1.0

    def test_default_requires_llm(self):
        """Test that default requires_llm is False."""

        class ValidStrategy(RegisterDetectionStrategy):
            @property
            def name(self):
                return "valid"

            async def detect(self, image):
                return RegisterResult(
                    is_register=False,
                    confidence=0.5,
                    reasoning="test",
                    detection_method="test",
                )

        strategy = ValidStrategy()
        assert strategy.requires_llm is False
