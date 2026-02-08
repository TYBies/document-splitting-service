"""
Tests for DimensionRegisterStrategy.
"""

import pytest

from document_splitting_service.strategies.dimension_register import DimensionRegisterStrategy


class TestDimensionRegisterStrategyInit:
    """Tests for DimensionRegisterStrategy initialization."""

    def test_init_default_threshold(self):
        """Test initialization with default threshold."""
        strategy = DimensionRegisterStrategy()
        assert strategy.threshold == 1.5

    def test_init_custom_threshold(self):
        """Test initialization with custom threshold."""
        strategy = DimensionRegisterStrategy(threshold=2.0)
        assert strategy.threshold == 2.0

    def test_name_property(self):
        """Test name property."""
        strategy = DimensionRegisterStrategy()
        assert strategy.name == "dimension"

    def test_weight_property(self):
        """Test weight property."""
        strategy = DimensionRegisterStrategy()
        assert strategy.weight == 0.2  # 20% weight

    def test_requires_llm_property(self):
        """Test requires_llm property (should be False - FREE)."""
        strategy = DimensionRegisterStrategy()
        assert strategy.requires_llm is False


@pytest.mark.asyncio
class TestDimensionRegisterStrategyDetect:
    """Tests for DimensionRegisterStrategy.detect()."""

    async def test_portrait_image_not_register(self, sample_image_bytes):
        """Test that portrait images are not detected as registers."""
        # sample_image_bytes is 100x150 (portrait, aspect ratio ~0.67)
        strategy = DimensionRegisterStrategy(threshold=1.5)

        result = await strategy.detect(sample_image_bytes)

        assert result.is_register is False
        assert result.confidence == 0.0  # Not a register
        assert result.detection_method == "dimension"
        assert "Portrait/Regular document" in result.reasoning
        assert result.metadata["aspect_ratio"] < 1.5
        assert result.metadata["threshold"] == 1.5

    async def test_landscape_image_is_register(self, sample_landscape_image_bytes):
        """Test that landscape images are detected as registers."""
        # sample_landscape_image_bytes is 200x100 (landscape, aspect ratio 2.0)
        strategy = DimensionRegisterStrategy(threshold=1.5)

        result = await strategy.detect(sample_landscape_image_bytes)

        assert result.is_register is True
        assert result.confidence > 0.0  # High confidence
        assert result.detection_method == "dimension"
        assert "Landscape/Register" in result.reasoning
        assert result.metadata["aspect_ratio"] == 2.0
        assert result.metadata["threshold"] == 1.5
        assert result.metadata["width"] == 200
        assert result.metadata["height"] == 100

    async def test_confidence_scales_with_aspect_ratio(self, sample_landscape_image_bytes):
        """Test that confidence scales with how far above threshold."""
        strategy = DimensionRegisterStrategy(threshold=1.5)

        result = await strategy.detect(sample_landscape_image_bytes)

        # Aspect ratio is 2.0, threshold is 1.5
        # Confidence should be high (close to 1.0)
        assert result.is_register is True
        assert result.confidence > 0.7  # Should be high
        assert result.confidence <= 1.0  # But capped at 1.0

    async def test_threshold_boundary_case(self):
        """Test image exactly at threshold."""
        import io

        from PIL import Image

        # Create image with aspect ratio exactly 1.5
        img = Image.new("RGB", (150, 100), color="white")  # 150/100 = 1.5
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        image_bytes = buffer.getvalue()

        strategy = DimensionRegisterStrategy(threshold=1.5)
        result = await strategy.detect(image_bytes)

        # Exactly at threshold should NOT be register (need to exceed)
        assert result.is_register is False

    async def test_high_aspect_ratio_confidence_capped(self):
        """Test that confidence is capped at 1.0 for very high aspect ratios."""
        import io

        from PIL import Image

        # Create very wide landscape image (aspect ratio 10.0)
        img = Image.new("RGB", (1000, 100), color="white")
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        image_bytes = buffer.getvalue()

        strategy = DimensionRegisterStrategy(threshold=1.5)
        result = await strategy.detect(image_bytes)

        assert result.is_register is True
        assert result.confidence <= 1.0  # Should be capped
        assert result.metadata["aspect_ratio"] == 10.0

    async def test_custom_threshold(self):
        """Test with custom threshold."""
        import io

        from PIL import Image

        # Create 180x100 image (aspect ratio 1.8)
        img = Image.new("RGB", (180, 100), color="white")
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        image_bytes = buffer.getvalue()

        # With threshold 1.5, should be register
        strategy_low = DimensionRegisterStrategy(threshold=1.5)
        result_low = await strategy_low.detect(image_bytes)
        assert result_low.is_register is True

        # With threshold 2.0, should NOT be register
        strategy_high = DimensionRegisterStrategy(threshold=2.0)
        result_high = await strategy_high.detect(image_bytes)
        assert result_high.is_register is False

    async def test_invalid_image_returns_error_result(self):
        """Test handling of invalid image data."""
        strategy = DimensionRegisterStrategy()

        # Invalid image bytes
        invalid_bytes = b"not an image"

        result = await strategy.detect(invalid_bytes)

        # Should return safe default (not a register)
        assert result.is_register is False
        assert result.confidence == 0.0
        assert result.detection_method == "dimension"
        assert "Detection failed" in result.reasoning
        assert "error" in result.metadata
