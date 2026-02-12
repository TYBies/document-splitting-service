"""
Tests for EdgeHolesRegisterStrategy.
"""

import io

import pytest
from PIL import Image, ImageDraw

from document_splitting_service.strategies.edge_holes_register import (
    EdgeHolesRegisterStrategy,
)


class TestEdgeHolesRegisterStrategyInit:
    """Tests for EdgeHolesRegisterStrategy initialization."""

    def test_defaults(self):
        strategy = EdgeHolesRegisterStrategy()
        assert strategy.margin_ratio == 0.15
        assert strategy.min_component_area_ratio == 0.0005
        assert strategy.blank_foreground_ratio == 0.12
        assert strategy.min_color_saturation == 12.0
        assert strategy.content_veto_foreground_ratio == 0.15

    def test_name_property(self):
        strategy = EdgeHolesRegisterStrategy()
        assert strategy.name == "edge_holes"

    def test_weight_property(self):
        strategy = EdgeHolesRegisterStrategy()
        assert strategy.weight == 0.5

    def test_requires_llm_property(self):
        strategy = EdgeHolesRegisterStrategy()
        assert strategy.requires_llm is False


def _image_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.mark.asyncio
class TestEdgeHolesRegisterStrategyDetect:
    """Tests for EdgeHolesRegisterStrategy.detect()."""

    # --- Right-side hole tests (existing behavior) ---

    async def test_blank_with_holes_on_right_is_register(self):
        """Beige colored page with 2 holes on right edge -> register."""
        img = Image.new("RGB", (400, 400), color=(230, 220, 200))
        draw = ImageDraw.Draw(img)
        # Two punch holes on right edge
        draw.ellipse((360, 40, 390, 70), fill=(0, 0, 0))
        draw.ellipse((360, 320, 390, 350), fill=(0, 0, 0))
        # Small label on left
        draw.rectangle((0, 180, 40, 210), fill=(255, 255, 255))

        strategy = EdgeHolesRegisterStrategy()
        result = await strategy.detect(_image_bytes(img))

        assert result.is_register is True
        assert result.detection_method == "edge_holes"
        assert result.metadata["hole_count"] >= 1
        assert result.metadata["hole_side"] == "right"

    async def test_uniform_color_with_holes_is_register(self):
        """Yellow/orange page with holes and thin lines -> register."""
        img = Image.new("RGB", (400, 400), color=(240, 200, 80))
        draw = ImageDraw.Draw(img)
        draw.ellipse((360, 60, 390, 90), fill=(0, 0, 0))
        draw.ellipse((360, 310, 390, 340), fill=(0, 0, 0))
        # Add thin lines (simulate index lines)
        for y in range(40, 360, 40):
            draw.line((20, y, 340, y), fill=(60, 60, 60), width=1)

        strategy = EdgeHolesRegisterStrategy(
            uniform_stddev_threshold=25.0,
        )
        result = await strategy.detect(_image_bytes(img))

        assert result.is_register is True
        assert result.detection_method == "edge_holes"

    async def test_blank_without_holes_not_register(self):
        """Blank beige page without holes -> NOT register."""
        img = Image.new("RGB", (400, 400), color=(230, 220, 200))
        strategy = EdgeHolesRegisterStrategy()
        result = await strategy.detect(_image_bytes(img))

        assert result.is_register is False
        assert result.detection_method == "edge_holes"
        assert result.metadata["hole_side"] == "none"

    async def test_holes_with_content_not_register(self):
        """Page with holes but lots of content -> NOT register."""
        img = Image.new("RGB", (400, 400), color=(230, 220, 200))
        draw = ImageDraw.Draw(img)
        draw.ellipse((360, 40, 390, 70), fill=(0, 0, 0))
        draw.ellipse((360, 320, 390, 350), fill=(0, 0, 0))
        # Large content block exceeds blankness threshold
        draw.rectangle((50, 100, 300, 300), fill=(0, 0, 0))

        strategy = EdgeHolesRegisterStrategy()
        result = await strategy.detect(_image_bytes(img))

        assert result.is_register is False
        assert result.detection_method == "edge_holes"

    async def test_white_paper_one_hole_not_register(self):
        """White paper with only 1 hole on right -> NOT register."""
        img = Image.new("RGB", (400, 400), color=(255, 255, 255))
        draw = ImageDraw.Draw(img)
        draw.ellipse((360, 180, 390, 210), fill=(0, 0, 0))

        strategy = EdgeHolesRegisterStrategy()
        result = await strategy.detect(_image_bytes(img))

        # White paper needs 2+ holes
        assert result.is_register is False

    async def test_colored_paper_one_hole_is_register(self):
        """Colored (salmon) paper with 1 hole on right -> register."""
        img = Image.new("RGB", (400, 400), color=(220, 150, 130))
        draw = ImageDraw.Draw(img)
        draw.ellipse((360, 180, 390, 210), fill=(0, 0, 0))

        strategy = EdgeHolesRegisterStrategy(
            min_color_saturation=20.0,
        )
        result = await strategy.detect(_image_bytes(img))

        assert result.is_register is True
        assert result.metadata["is_colored_paper"] is True
        assert result.confidence == 0.75

    async def test_content_veto_overrides_detection(self):
        """Content veto fires when blankish gate passes but
        foreground still exceeds the veto threshold.

        Use a permissive blank_foreground_ratio so the page passes
        the blankish gate, then a low content_veto to catch it.
        """
        # Colored page with a small amount of dark content
        img = Image.new("RGB", (400, 400), color=(220, 150, 130))
        draw = ImageDraw.Draw(img)
        # Holes on right edge
        draw.ellipse((360, 40, 390, 70), fill=(0, 0, 0))
        draw.ellipse((360, 320, 390, 350), fill=(0, 0, 0))
        # Small dark content (will register as foreground)
        draw.rectangle((50, 150, 120, 200), fill=(0, 0, 0))

        strategy = EdgeHolesRegisterStrategy(
            # Permissive blank gate so page passes
            blank_foreground_ratio=0.50,
            # Low content veto to catch even small content
            content_veto_foreground_ratio=0.005,
        )
        result = await strategy.detect(_image_bytes(img))

        assert result.is_register is False
        assert result.metadata.get("content_vetoed") is True

    async def test_white_two_spread_holes_is_register(self):
        """White paper with 2 vertically spread holes on right -> register."""
        img = Image.new("RGB", (400, 400), color=(250, 250, 250))
        draw = ImageDraw.Draw(img)
        # Two holes spread vertically (top and bottom)
        draw.ellipse((360, 30, 390, 60), fill=(0, 0, 0))
        draw.ellipse((360, 330, 390, 360), fill=(0, 0, 0))

        strategy = EdgeHolesRegisterStrategy()
        result = await strategy.detect(_image_bytes(img))

        assert result.is_register is True

    async def test_white_clustered_holes_not_register(self):
        """White paper, 2 holes clustered together -> NOT register."""
        img = Image.new("RGB", (400, 400), color=(250, 250, 250))
        draw = ImageDraw.Draw(img)
        # Two holes clustered close together (artifacts)
        draw.ellipse((360, 180, 390, 210), fill=(0, 0, 0))
        draw.ellipse((360, 215, 390, 245), fill=(0, 0, 0))

        strategy = EdgeHolesRegisterStrategy()
        result = await strategy.detect(_image_bytes(img))

        # Clustered holes (spread < 0.2) -> not register
        assert result.is_register is False

    # --- Left-side hole tests (NEW) ---

    async def test_left_side_holes_detected(self):
        """Beige page with 2 holes on LEFT edge -> register (hole_side=left)."""
        img = Image.new("RGB", (400, 400), color=(230, 220, 200))
        draw = ImageDraw.Draw(img)
        # Two punch holes on left edge
        draw.ellipse((10, 40, 40, 70), fill=(0, 0, 0))
        draw.ellipse((10, 320, 40, 350), fill=(0, 0, 0))

        strategy = EdgeHolesRegisterStrategy()
        result = await strategy.detect(_image_bytes(img))

        assert result.is_register is True
        assert result.metadata["hole_side"] == "left"
        assert result.metadata["left_hole_count"] >= 2

    async def test_left_holes_higher_confidence_than_right(self):
        """Left-side holes give higher confidence (canonical binder position)."""
        # Left-side colored
        img_left = Image.new("RGB", (400, 400), color=(220, 150, 130))
        draw_left = ImageDraw.Draw(img_left)
        draw_left.ellipse((10, 180, 40, 210), fill=(0, 0, 0))

        # Right-side colored (same color, same single hole)
        img_right = Image.new("RGB", (400, 400), color=(220, 150, 130))
        draw_right = ImageDraw.Draw(img_right)
        draw_right.ellipse((360, 180, 390, 210), fill=(0, 0, 0))

        strategy = EdgeHolesRegisterStrategy()

        result_left = await strategy.detect(_image_bytes(img_left))
        result_right = await strategy.detect(_image_bytes(img_right))

        assert result_left.is_register is True
        assert result_right.is_register is True
        # Left gets 0.80, right gets 0.75 for colored paper
        assert result_left.confidence == 0.80
        assert result_right.confidence == 0.75

    async def test_portrait_register_with_left_holes(self):
        """Portrait (400x600) beige page with left-side holes -> register.

        This tests that portrait tabbed dividers are caught via edge holes
        even though the dimension strategy won't flag them.
        """
        img = Image.new("RGB", (400, 600), color=(230, 220, 200))
        draw = ImageDraw.Draw(img)
        # Binder holes on left edge, spread vertically
        draw.ellipse((10, 80, 40, 110), fill=(0, 0, 0))
        draw.ellipse((10, 480, 40, 510), fill=(0, 0, 0))

        strategy = EdgeHolesRegisterStrategy()
        result = await strategy.detect(_image_bytes(img))

        assert result.is_register is True
        assert result.metadata["hole_side"] == "left"

    # --- Color detection improvements ---

    async def test_grayish_beige_passes_color_check(self):
        """Grayish-beige register (sat ~19) passes with lowered threshold.

        RGB (200, 195, 185) has HSV saturation ~19 which is above the
        new default threshold of 12.0.
        """
        img = Image.new("RGB", (400, 400), color=(200, 195, 185))
        draw = ImageDraw.Draw(img)
        # Single hole on left
        draw.ellipse((10, 180, 40, 210), fill=(0, 0, 0))

        strategy = EdgeHolesRegisterStrategy()
        result = await strategy.detect(_image_bytes(img))

        assert result.metadata["is_colored_paper"] is True
        assert result.is_register is True

    async def test_white_paper_still_not_colored(self):
        """Pure white paper (sat ~0) is still classified as non-colored."""
        img = Image.new("RGB", (400, 400), color=(250, 250, 250))

        strategy = EdgeHolesRegisterStrategy()
        result = await strategy.detect(_image_bytes(img))

        assert result.metadata["is_colored_paper"] is False

    # --- >4 holes confidence boost ---

    async def test_many_holes_high_confidence(self):
        """Page with >4 holes should get confidence 0.95 (definitive binder signal)."""
        img = Image.new("RGB", (400, 600), color=(230, 220, 200))
        draw = ImageDraw.Draw(img)
        # 5 punch holes on left edge, evenly spread
        for y in [60, 160, 260, 360, 460]:
            draw.ellipse((10, y, 40, y + 30), fill=(0, 0, 0))

        strategy = EdgeHolesRegisterStrategy()
        result = await strategy.detect(_image_bytes(img))

        assert result.is_register is True
        assert result.confidence == 0.95
        assert result.metadata["hole_count"] >= 5

    async def test_four_holes_normal_confidence(self):
        """Page with exactly 4 holes should use normal confidence (not 0.95)."""
        img = Image.new("RGB", (400, 600), color=(230, 220, 200))
        draw = ImageDraw.Draw(img)
        # 4 punch holes on left edge
        for y in [60, 200, 340, 480]:
            draw.ellipse((10, y, 40, y + 30), fill=(0, 0, 0))

        strategy = EdgeHolesRegisterStrategy()
        result = await strategy.detect(_image_bytes(img))

        assert result.is_register is True
        # 4 holes: NOT > 4, so normal confidence applies
        assert result.confidence < 0.95

    # --- Error handling ---

    async def test_invalid_image_returns_error_result(self):
        strategy = EdgeHolesRegisterStrategy()
        result = await strategy.detect(b"not an image")

        assert result.is_register is False
        assert result.confidence == 0.0
        assert result.detection_method == "edge_holes"
        assert "Detection failed" in result.reasoning
