"""
Tests for DimensionRegisterStrategy.
"""

import io

import pytest
from PIL import Image

from document_splitting_service.strategies.dimension_register import DimensionRegisterStrategy


def _make_tiff(width: int, height: int, dpi: tuple[int, int] = (300, 300), color="white") -> bytes:
    """Create a TIFF image with DPI metadata."""
    img = Image.new("RGB", (width, height), color=color)
    buffer = io.BytesIO()
    img.save(buffer, format="TIFF", dpi=dpi)
    return buffer.getvalue()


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

    def test_init_default_width_params(self):
        """Test default width detection parameters."""
        strategy = DimensionRegisterStrategy()
        assert strategy.a4_width_mm == 210.0
        assert strategy.width_tolerance_mm == 5.0

    def test_init_custom_width_params(self):
        """Test custom width detection parameters."""
        strategy = DimensionRegisterStrategy(a4_width_mm=215.0, width_tolerance_mm=3.0)
        assert strategy.a4_width_mm == 215.0
        assert strategy.width_tolerance_mm == 3.0

    def test_name_property(self):
        """Test name property."""
        strategy = DimensionRegisterStrategy()
        assert strategy.name == "dimension"

    def test_weight_property(self):
        """Test weight property."""
        strategy = DimensionRegisterStrategy()
        assert strategy.weight == 2.0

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

    async def test_png_without_dpi_no_width_detection(self, sample_image_bytes):
        """Test that PNG images without DPI metadata don't trigger width detection."""
        strategy = DimensionRegisterStrategy(threshold=1.5)
        result = await strategy.detect(sample_image_bytes)

        assert result.metadata["physical_width_mm"] is None
        assert result.metadata["is_wider_than_a4"] is False

    async def test_metadata_includes_width_fields(self, sample_landscape_image_bytes):
        """Test that metadata includes width-related fields."""
        strategy = DimensionRegisterStrategy(threshold=1.5)
        result = await strategy.detect(sample_landscape_image_bytes)

        assert "physical_width_mm" in result.metadata
        assert "a4_width_mm" in result.metadata
        assert "width_tolerance_mm" in result.metadata
        assert "is_landscape" in result.metadata
        assert "is_wider_than_a4" in result.metadata


@pytest.mark.asyncio
class TestDimensionWidthDetection:
    """Tests for wider-than-A4 detection using TIFF DPI metadata."""

    async def test_a4_tiff_not_register(self):
        """Test that exact A4 width TIFF is not detected as register."""
        # A4 at 300 DPI: 210mm * 300/25.4 = 2480px
        image_bytes = _make_tiff(2480, 3508, dpi=(300, 300))

        strategy = DimensionRegisterStrategy()
        result = await strategy.detect(image_bytes)

        # 2480/300*25.4 = 209.9mm, not > 215mm
        assert result.is_register is False
        assert result.metadata["physical_width_mm"] is not None
        assert result.metadata["physical_width_mm"] < 215.0
        assert result.metadata["is_wider_than_a4"] is False

    async def test_wider_than_a4_tiff_is_register(self):
        """Test that TIFF wider than A4+tolerance is detected as register."""
        # 230mm at 300 DPI: 230/25.4*300 = 2717px
        image_bytes = _make_tiff(2717, 3508, dpi=(300, 300))

        strategy = DimensionRegisterStrategy()
        result = await strategy.detect(image_bytes)

        # 2717/300*25.4 = 230.0mm > 215mm
        assert result.is_register is True
        assert result.metadata["is_wider_than_a4"] is True
        assert result.metadata["is_landscape"] is False  # still portrait
        assert "Wider-than-A4 register" in result.reasoning
        assert result.confidence > 0.0

    async def test_width_tolerance_boundary(self):
        """Test page at exactly A4 + tolerance is NOT register (need to exceed)."""
        # 215mm at 300 DPI: 215/25.4*300 = 2539px
        image_bytes = _make_tiff(2539, 3508, dpi=(300, 300))

        strategy = DimensionRegisterStrategy(a4_width_mm=210.0, width_tolerance_mm=5.0)
        result = await strategy.detect(image_bytes)

        # 2539/300*25.4 = 215.0mm, NOT > 215.0mm (not strictly greater)
        assert result.metadata["is_wider_than_a4"] is False

    async def test_landscape_plus_wider_than_a4(self):
        """Test page that is both landscape and wider than A4."""
        # Landscape (500x200) at 300 DPI: 500/300*25.4 = 42.3mm (too small for A4)
        # Need a big landscape: 3000x1000 at 300 DPI: 3000/300*25.4 = 254mm > 215mm
        image_bytes = _make_tiff(3000, 1000, dpi=(300, 300))

        strategy = DimensionRegisterStrategy(threshold=1.5)
        result = await strategy.detect(image_bytes)

        assert result.is_register is True
        assert result.metadata["is_landscape"] is True
        assert result.metadata["is_wider_than_a4"] is True
        assert "Landscape + wider-than-A4 register" in result.reasoning

    async def test_wider_than_a4_confidence_scales(self):
        """Test that confidence scales with how much wider than A4."""
        # 220mm register (small tab overhang)
        image_220 = _make_tiff(int(220 / 25.4 * 300), 3508, dpi=(300, 300))
        # 250mm register (large tab)
        image_250 = _make_tiff(int(250 / 25.4 * 300), 3508, dpi=(300, 300))

        strategy = DimensionRegisterStrategy()

        result_220 = await strategy.detect(image_220)
        result_250 = await strategy.detect(image_250)

        # Both should be detected
        assert result_220.is_register is True
        assert result_250.is_register is True
        # Wider page should have higher confidence
        assert result_250.confidence >= result_220.confidence

    async def test_wider_than_a4_skips_content_veto(self):
        """Test that wider-than-A4 pages skip content veto (physical width is unambiguous)."""
        # Create a wider-than-A4 TIFF with significant dark content
        width_px = int(230 / 25.4 * 300)  # 230mm at 300 DPI
        img = Image.new("RGB", (width_px, 3508), color="white")
        pixels = img.load()
        # Fill 20% with black (text-like content)
        dark_width = width_px // 5
        for x in range(dark_width):
            for y in range(3508):
                pixels[x, y] = (0, 0, 0)

        buffer = io.BytesIO()
        img.save(buffer, format="TIFF", dpi=(300, 300))
        image_bytes = buffer.getvalue()

        strategy = DimensionRegisterStrategy(content_veto_ratio=0.10)
        result = await strategy.detect(image_bytes)

        # Wider-than-A4 pages are NOT vetoed — physical width is an
        # unambiguous signal; colored register tabs may have high dark-pixel
        # ratios from their background.
        assert result.is_register is True
        assert result.metadata["vetoed"] is False
        assert result.metadata["is_wider_than_a4"] is True

    async def test_custom_a4_width(self):
        """Test custom A4 width parameter (e.g., for non-A4 standard)."""
        # Page is 220mm wide. With standard A4=210+5=215 threshold, this is wider.
        # But with custom a4_width_mm=220, tolerance=5, threshold=225, NOT wider.
        image_bytes = _make_tiff(int(220 / 25.4 * 300), 3508, dpi=(300, 300))

        strategy_standard = DimensionRegisterStrategy(a4_width_mm=210.0, width_tolerance_mm=5.0)
        result_standard = await strategy_standard.detect(image_bytes)
        assert result_standard.metadata["is_wider_than_a4"] is True

        strategy_custom = DimensionRegisterStrategy(a4_width_mm=220.0, width_tolerance_mm=5.0)
        result_custom = await strategy_custom.detect(image_bytes)
        assert result_custom.metadata["is_wider_than_a4"] is False

    async def test_different_dpi_same_physical_width(self):
        """Test that physical width detection works across DPI values."""
        # 230mm page at 300 DPI = 2717px
        image_300 = _make_tiff(2717, 3508, dpi=(300, 300))
        # 230mm page at 600 DPI = 5433px
        image_600 = _make_tiff(5433, 7016, dpi=(600, 600))

        strategy = DimensionRegisterStrategy()

        result_300 = await strategy.detect(image_300)
        result_600 = await strategy.detect(image_600)

        # Both should detect as wider-than-A4
        assert result_300.metadata["is_wider_than_a4"] is True
        assert result_600.metadata["is_wider_than_a4"] is True
        # Physical widths should be approximately equal
        assert (
            abs(result_300.metadata["physical_width_mm"] - result_600.metadata["physical_width_mm"])
            < 1.0
        )
