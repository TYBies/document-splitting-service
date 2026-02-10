"""
Tests for DimensionRegisterStrategy.
"""

import io

import pytest
from PIL import Image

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
        assert strategy.weight == 0.3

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
        assert result.confidence == 0.0
        assert result.detection_method == "dimension"
        assert "Regular document" in result.reasoning
        assert result.metadata["aspect_ratio"] < 1.5
        assert result.metadata["threshold"] == 1.5

    async def test_landscape_image_is_register(self, sample_landscape_image_bytes):
        """Test that landscape images are detected as registers."""
        # sample_landscape_image_bytes is 200x100 (landscape, aspect ratio 2.0)
        strategy = DimensionRegisterStrategy(threshold=1.5)

        result = await strategy.detect(sample_landscape_image_bytes)

        assert result.is_register is True
        assert result.confidence > 0.0
        assert result.detection_method == "dimension"
        assert "Landscape register" in result.reasoning
        assert result.metadata["aspect_ratio"] == 2.0
        assert result.metadata["threshold"] == 1.5
        assert result.metadata["width"] == 200
        assert result.metadata["height"] == 100

    async def test_confidence_scales_with_aspect_ratio(self, sample_landscape_image_bytes):
        """Test that confidence scales with how far above threshold."""
        strategy = DimensionRegisterStrategy(threshold=1.5)

        result = await strategy.detect(sample_landscape_image_bytes)

        # Aspect ratio is 2.0, threshold is 1.5
        assert result.is_register is True
        assert result.confidence > 0.7
        assert result.confidence <= 1.0

    async def test_threshold_boundary_case(self):
        """Test image exactly at threshold."""
        # Create image with aspect ratio exactly 1.5
        img = Image.new("RGB", (150, 100), color="white")
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        image_bytes = buffer.getvalue()

        strategy = DimensionRegisterStrategy(threshold=1.5)
        result = await strategy.detect(image_bytes)

        # Exactly at threshold should NOT be register (need to exceed)
        assert result.is_register is False

    async def test_high_aspect_ratio_confidence_capped(self):
        """Test that confidence is capped at 1.0 for very high aspect ratios."""
        # Create very wide landscape image (aspect ratio 10.0)
        img = Image.new("RGB", (1000, 100), color="white")
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        image_bytes = buffer.getvalue()

        strategy = DimensionRegisterStrategy(threshold=1.5)
        result = await strategy.detect(image_bytes)

        assert result.is_register is True
        assert result.confidence <= 1.0
        assert result.metadata["aspect_ratio"] == 10.0

    async def test_custom_threshold(self):
        """Test with custom threshold."""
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

    async def test_content_veto_landscape_with_text(self):
        """Test that landscape pages with real content are vetoed."""
        # Create a landscape image with significant dark content (>10%)
        img = Image.new("RGB", (300, 100), color="white")
        pixels = img.load()
        # Fill 20% of pixels with black (text-like content)
        for x in range(60):
            for y in range(100):
                pixels[x, y] = (0, 0, 0)

        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        image_bytes = buffer.getvalue()

        strategy = DimensionRegisterStrategy(threshold=1.5, content_veto_ratio=0.10)
        result = await strategy.detect(image_bytes)

        # Landscape (3.0 > 1.5) but has content -> vetoed
        assert result.is_register is False
        assert result.metadata["vetoed"] is True

    async def test_landscape_without_content_is_register(self):
        """Test that blank landscape pages are still detected as registers."""
        # White landscape image with no content
        img = Image.new("RGB", (300, 100), color="white")
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        image_bytes = buffer.getvalue()

        strategy = DimensionRegisterStrategy(threshold=1.5, content_veto_ratio=0.10)
        result = await strategy.detect(image_bytes)

        assert result.is_register is True
        assert result.metadata["vetoed"] is False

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
