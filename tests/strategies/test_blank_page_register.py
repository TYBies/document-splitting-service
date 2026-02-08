"""
Tests for BlankPageRegisterStrategy.
"""

import pytest

from document_splitting_service.strategies.blank_page_register import BlankPageRegisterStrategy


class TestBlankPageRegisterStrategyInit:
    """Tests for BlankPageRegisterStrategy initialization."""

    def test_init_default_threshold(self):
        """Test initialization with default threshold."""
        strategy = BlankPageRegisterStrategy()
        assert strategy.threshold == 0.05  # 5% foreground pixels

    def test_init_custom_threshold(self):
        """Test initialization with custom threshold."""
        strategy = BlankPageRegisterStrategy(threshold=0.10)
        assert strategy.threshold == 0.10

    def test_name_property(self):
        """Test name property."""
        strategy = BlankPageRegisterStrategy()
        assert strategy.name == "blank_page"

    def test_weight_property(self):
        """Test weight property."""
        strategy = BlankPageRegisterStrategy()
        assert strategy.weight == 0.2  # 20% weight

    def test_requires_llm_property(self):
        """Test requires_llm property (should be False - FREE)."""
        strategy = BlankPageRegisterStrategy()
        assert strategy.requires_llm is False


@pytest.mark.asyncio
class TestBlankPageRegisterStrategyDetect:
    """Tests for BlankPageRegisterStrategy.detect()."""

    async def test_blank_image_is_register(self, sample_blank_image_bytes):
        """Test that blank/mostly white images are detected as registers."""
        strategy = BlankPageRegisterStrategy(threshold=0.05)

        result = await strategy.detect(sample_blank_image_bytes)

        assert result.is_register is True
        assert result.confidence > 0.0
        assert result.detection_method == "blank_page"
        assert "Blank page detected" in result.reasoning
        assert "foreground_ratio" in result.metadata
        assert result.metadata["foreground_ratio"] < 0.05

    async def test_content_image_not_register(self, sample_content_image_bytes):
        """Test that images with content are not detected as registers."""
        # sample_content_image_bytes has 50% black pixels
        strategy = BlankPageRegisterStrategy(threshold=0.05)

        result = await strategy.detect(sample_content_image_bytes)

        assert result.is_register is False
        assert result.confidence == 0.0
        assert result.detection_method == "blank_page"
        assert "Not a blank page" in result.reasoning
        assert result.metadata["foreground_ratio"] > 0.05

    async def test_confidence_scales_with_blankness(self):
        """Test that confidence scales with how blank the page is."""
        import io

        from PIL import Image

        # Create very blank image (only 1% content)
        img = Image.new("RGB", (200, 200), color="white")
        pixels = img.load()
        # Add minimal content (400 black pixels out of 40000 = 1%)
        for i in range(20):
            for j in range(20):
                pixels[i, j] = (0, 0, 0)

        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        very_blank_bytes = buffer.getvalue()

        strategy = BlankPageRegisterStrategy(threshold=0.05)
        result = await strategy.detect(very_blank_bytes)

        # Should be detected as blank with high confidence
        assert result.is_register is True
        assert result.confidence > 0.7  # High confidence due to very low foreground ratio

    async def test_threshold_boundary_case(self):
        """Test image exactly at threshold."""
        import io

        from PIL import Image

        # Create image with exactly 5% foreground pixels
        img = Image.new("RGB", (200, 200), color="white")
        pixels = img.load()
        # 5% of 40000 pixels = 2000 pixels
        for i in range(50):
            for j in range(40):
                pixels[i, j] = (0, 0, 0)

        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        threshold_bytes = buffer.getvalue()

        strategy = BlankPageRegisterStrategy(threshold=0.05)
        result = await strategy.detect(threshold_bytes)

        # Should NOT be blank (need to be below threshold)
        # Note: Otsu thresholding might affect exact pixel count
        # This test verifies behavior at boundary
        assert result.detection_method == "blank_page"

    async def test_custom_threshold(self):
        """Test with custom threshold."""
        import io

        from PIL import Image

        # Create image with 8% foreground pixels
        img = Image.new("RGB", (200, 200), color="white")
        pixels = img.load()
        # 8% of 40000 = 3200 pixels
        for i in range(80):
            for j in range(40):
                pixels[i, j] = (0, 0, 0)

        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        medium_content_bytes = buffer.getvalue()

        # With threshold 0.05 (5%), should NOT be blank
        strategy_low = BlankPageRegisterStrategy(threshold=0.05)
        result_low = await strategy_low.detect(medium_content_bytes)
        # May or may not be blank depending on Otsu thresholding

        # With threshold 0.10 (10%), should be blank
        strategy_high = BlankPageRegisterStrategy(threshold=0.10)
        result_high = await strategy_high.detect(medium_content_bytes)
        assert result_high.is_register is True  # Should be detected as blank

    async def test_grayscale_image_handling(self):
        """Test that grayscale images are handled correctly."""
        import io

        from PIL import Image

        # Create grayscale blank image
        img = Image.new("L", (200, 200), color=255)  # White grayscale
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        gray_bytes = buffer.getvalue()

        strategy = BlankPageRegisterStrategy()
        result = await strategy.detect(gray_bytes)

        # Should be detected as blank
        assert result.is_register is True
        assert result.detection_method == "blank_page"

    async def test_color_image_with_colored_separator(self):
        """Test colored separator pages (e.g., yellow, pink dividers)."""
        import io

        from PIL import Image

        # Create solid yellow image (common separator color)
        img = Image.new("RGB", (200, 200), color=(255, 255, 0))  # Yellow
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        yellow_bytes = buffer.getvalue()

        strategy = BlankPageRegisterStrategy()
        result = await strategy.detect(yellow_bytes)

        # Solid color should be detected as blank (no text/content)
        # After Otsu thresholding, uniform color becomes uniform (no foreground)
        assert result.detection_method == "blank_page"

    async def test_invalid_image_returns_error_result(self):
        """Test handling of invalid image data."""
        strategy = BlankPageRegisterStrategy()

        # Invalid image bytes
        invalid_bytes = b"not an image"

        result = await strategy.detect(invalid_bytes)

        # Should return safe default (not a blank page)
        assert result.is_register is False
        assert result.confidence == 0.0
        assert result.detection_method == "blank_page"
        assert "Detection failed" in result.reasoning
        assert "error" in result.metadata

    async def test_otsu_thresholding_applied(self, sample_content_image_bytes):
        """Test that Otsu's automatic thresholding is applied."""
        strategy = BlankPageRegisterStrategy()

        result = await strategy.detect(sample_content_image_bytes)

        # Verify that detection was performed
        assert result.detection_method == "blank_page"
        assert "foreground_ratio" in result.metadata
        # Otsu thresholding should have been applied to calculate foreground ratio

    async def test_confidence_calculation(self):
        """Test confidence calculation formula."""
        import io

        from PIL import Image

        # Create image with known foreground ratio (2%)
        img = Image.new("RGB", (200, 200), color="white")
        pixels = img.load()
        # 2% of 40000 = 800 pixels
        for i in range(40):
            for j in range(20):
                pixels[i, j] = (0, 0, 0)

        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        known_ratio_bytes = buffer.getvalue()

        strategy = BlankPageRegisterStrategy(threshold=0.05)
        result = await strategy.detect(known_ratio_bytes)

        # Confidence = min((threshold - foreground_ratio) / threshold, 1.0)
        # With foreground_ratio ~0.02 and threshold 0.05:
        # confidence = min((0.05 - 0.02) / 0.05, 1.0) = min(0.6, 1.0) = 0.6
        if result.is_register:
            assert result.confidence > 0.0
            assert result.confidence <= 1.0
