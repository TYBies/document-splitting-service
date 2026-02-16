"""
Tests for OcrSparsityRegisterStrategy.
"""

import io
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from PIL import Image

from document_splitting_service.strategies.ocr_sparsity_register import (
    OcrSparsityRegisterStrategy,
    _FOREGROUND_SKIP_RATIO,
    _word_count_to_confidence,
)

# ---- Unit tests for confidence mapping ----


class TestWordCountToConfidence:
    """Tests for the _word_count_to_confidence helper function."""

    def test_zero_words(self):
        assert _word_count_to_confidence(0) == 0.95

    def test_one_word(self):
        assert _word_count_to_confidence(1) == 0.90

    def test_three_words(self):
        assert _word_count_to_confidence(3) == 0.90

    def test_four_words(self):
        assert _word_count_to_confidence(4) == 0.80

    def test_seven_words(self):
        assert _word_count_to_confidence(7) == 0.80

    def test_eight_words(self):
        assert _word_count_to_confidence(8) == 0.65

    def test_ten_words(self):
        assert _word_count_to_confidence(10) == 0.65

    def test_eleven_words(self):
        assert _word_count_to_confidence(11) == 0.30

    def test_fifteen_words(self):
        assert _word_count_to_confidence(15) == 0.30

    def test_sixteen_words(self):
        assert _word_count_to_confidence(16) == 0.0

    def test_hundred_words(self):
        assert _word_count_to_confidence(100) == 0.0


# ---- Strategy property tests ----


class TestOcrSparsityRegisterStrategyInit:
    """Tests for OcrSparsityRegisterStrategy initialization and properties."""

    def test_default_init(self):
        strategy = OcrSparsityRegisterStrategy()
        assert strategy.lang == "deu+eng"
        assert strategy.min_confidence == 60
        assert strategy.max_words == 15
        assert strategy.psm == 6
        assert strategy.foreground_skip_ratio == _FOREGROUND_SKIP_RATIO
        assert strategy.ocr_max_dimension == 1024

    def test_custom_init(self):
        strategy = OcrSparsityRegisterStrategy(
            lang="eng",
            min_confidence=70,
            max_words=20,
            psm=3,
            foreground_skip_ratio=0.12,
            ocr_max_dimension=800,
        )
        assert strategy.lang == "eng"
        assert strategy.min_confidence == 70
        assert strategy.max_words == 20
        assert strategy.psm == 3
        assert strategy.foreground_skip_ratio == 0.12
        assert strategy.ocr_max_dimension == 800

    def test_name_property(self):
        strategy = OcrSparsityRegisterStrategy()
        assert strategy.name == "ocr_sparsity"

    def test_weight_property(self):
        strategy = OcrSparsityRegisterStrategy()
        assert strategy.weight == 2.0

    def test_requires_llm_property(self):
        strategy = OcrSparsityRegisterStrategy()
        assert strategy.requires_llm is False


# ---- Helpers ----


def _make_image_bytes(width=400, height=600, color="white") -> bytes:
    """Helper to create test image bytes."""
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_content_heavy_image_bytes(width=400, height=600, foreground_ratio=0.15) -> bytes:
    """Create RGB image with lots of dark pixels (simulating content page).

    foreground_ratio: fraction of pixels that should be dark (<100 in grayscale).
    Returns RGB image with low saturation (black text on white = grayscale).
    """
    rng = np.random.RandomState(42)
    # Start with white image (RGB)
    pixels = np.full((height, width, 3), 255, dtype=np.uint8)
    # Add dark pixels to simulate black text content
    n_dark = int(height * width * foreground_ratio)
    dark_indices = rng.choice(height * width, size=n_dark, replace=False)
    for ch in range(3):
        pixels.reshape(-1, 3)[dark_indices, ch] = 50  # dark pixel (text)
    img = Image.fromarray(pixels, mode="RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_colored_register_image_bytes(
    width=400,
    height=600,
    color=(255, 165, 0),
) -> bytes:
    """Create a colored register tab image (e.g. orange, green, blue).

    High color saturation — should NOT be skipped by pre-filter even if
    grayscale foreground ratio is high (saturation guard protects it).
    """
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_gray_content_image_bytes(
    width=400,
    height=600,
    foreground_ratio=0.15,
) -> bytes:
    """Create RGB image with gray text (pixel value ~130) on white background.

    These pixels are above 100 (so tier 1 won't catch them) but below 180
    (so tier 2 will). Low saturation since it's grayscale text.
    """
    rng = np.random.RandomState(42)
    pixels = np.full((height, width, 3), 255, dtype=np.uint8)
    n_dark = int(height * width * foreground_ratio)
    dark_indices = rng.choice(height * width, size=n_dark, replace=False)
    for ch in range(3):
        pixels.reshape(-1, 3)[dark_indices, ch] = 130  # gray text
    img = Image.fromarray(pixels, mode="RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _mock_tesseract_data(words: list[tuple[str, int]]) -> dict:
    """Create mock pytesseract.image_to_data output."""
    texts = [w[0] for w in words] + [""]
    confs = [w[1] for w in words] + [-1]
    return {
        "text": texts,
        "conf": confs,
        "level": [5] * len(texts),
        "page_num": [1] * len(texts),
        "block_num": [1] * len(texts),
        "par_num": [1] * len(texts),
        "line_num": [1] * len(texts),
        "word_num": list(range(len(texts))),
        "left": [0] * len(texts),
        "top": [0] * len(texts),
        "width": [50] * len(texts),
        "height": [20] * len(texts),
    }


# ---- Foreground pre-filter tests ----


@pytest.mark.asyncio
class TestOcrSparsityPreFilter:
    """Tests for the foreground pixel pre-filter that skips Tesseract on content pages."""

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_content_heavy_page_skips_ocr(self, mock_pytesseract):
        """Page with >8% dark pixels should skip Tesseract entirely."""
        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_content_heavy_image_bytes(foreground_ratio=0.15))

        assert result.is_register is False
        assert result.confidence == 0.0
        assert result.metadata["ocr_skipped"] is True
        assert result.metadata["foreground_ratio"] > _FOREGROUND_SKIP_RATIO
        # Tesseract should NOT have been called
        mock_pytesseract.image_to_data.assert_not_called()

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_blank_page_passes_prefilter_to_ocr(self, mock_pytesseract):
        """White/blank page should pass pre-filter and reach Tesseract."""
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data([])
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_image_bytes())

        assert result.metadata["ocr_skipped"] is False
        assert result.metadata["foreground_ratio"] < _FOREGROUND_SKIP_RATIO
        mock_pytesseract.image_to_data.assert_called_once()

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_borderline_foreground_passes_to_ocr(self, mock_pytesseract):
        """Page with foreground just below threshold should still run OCR."""
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data([("word", 80)])
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        # 5% foreground — below the 8% threshold
        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_content_heavy_image_bytes(foreground_ratio=0.05))

        assert result.metadata["ocr_skipped"] is False
        mock_pytesseract.image_to_data.assert_called_once()

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_custom_foreground_threshold(self, mock_pytesseract):
        """Custom foreground_skip_ratio should be respected."""
        strategy = OcrSparsityRegisterStrategy(foreground_skip_ratio=0.20)
        # 15% foreground — would be skipped at default 8%, but not at custom 20%
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data([])
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        result = await strategy.detect(_make_content_heavy_image_bytes(foreground_ratio=0.15))

        assert result.metadata["ocr_skipped"] is False
        mock_pytesseract.image_to_data.assert_called_once()

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_prefilter_reasoning_mentions_skip(self, mock_pytesseract):
        """Skipped result reasoning should explain the pre-filter decision."""
        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_content_heavy_image_bytes(foreground_ratio=0.15))

        assert "pre-filter" in result.reasoning.lower()
        assert "content page" in result.reasoning.lower() or "OCR skipped" in result.reasoning

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_tier2_skips_gray_text_page(self, mock_pytesseract):
        """Gray text (>100, <180) on white should be caught by tier 2 pre-filter."""
        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_gray_content_image_bytes(foreground_ratio=0.15))

        assert result.is_register is False
        assert result.confidence == 0.0
        assert result.metadata["ocr_skipped"] is True
        assert result.metadata["prefilter_tier"] == "relaxed"
        mock_pytesseract.image_to_data.assert_not_called()

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_colored_register_not_skipped_by_tier2(self, mock_pytesseract):
        """Colored register page (high saturation) should NOT be skipped by tier 2."""
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data([])
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()
        # Orange register tab: high saturation protects it from tier 2 skip
        result = await strategy.detect(_make_colored_register_image_bytes(color=(255, 165, 0)))

        assert result.metadata["ocr_skipped"] is False
        mock_pytesseract.image_to_data.assert_called_once()

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_green_register_not_skipped(self, mock_pytesseract):
        """Green register tab should NOT be skipped (high saturation guard)."""
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data([])
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_colored_register_image_bytes(color=(0, 180, 0)))

        assert result.metadata["ocr_skipped"] is False
        mock_pytesseract.image_to_data.assert_called_once()

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_strict_tier_metadata(self, mock_pytesseract):
        """Strict tier skip should include prefilter_tier='strict' in metadata."""
        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_content_heavy_image_bytes(foreground_ratio=0.15))

        assert result.metadata["prefilter_tier"] == "strict"

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_dark_blue_register_not_skipped(self, mock_pytesseract):
        """Dark blue register (high foreground in grayscale but high saturation) NOT skipped."""
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data([])
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()
        # Blue (0,0,255) → grayscale ~29 → high foreground, but high saturation
        result = await strategy.detect(_make_colored_register_image_bytes(color=(0, 0, 255)))

        assert result.metadata["ocr_skipped"] is False
        mock_pytesseract.image_to_data.assert_called_once()

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_red_register_not_skipped(self, mock_pytesseract):
        """Red register (high foreground in grayscale but high saturation) NOT skipped."""
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data([])
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()
        # Red (255,0,0) → grayscale ~76 → high foreground, but high saturation
        result = await strategy.detect(_make_colored_register_image_bytes(color=(255, 0, 0)))

        assert result.metadata["ocr_skipped"] is False
        mock_pytesseract.image_to_data.assert_called_once()

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_portrait_page_reaches_ocr(self, mock_pytesseract):
        """Portrait pages (no dimension pre-filter) should reach OCR if sparse."""
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data([])
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()
        # Portrait white page — sparse, should reach Tesseract
        result = await strategy.detect(_make_image_bytes(400, 600, "white"))

        assert result.metadata["ocr_skipped"] is False
        mock_pytesseract.image_to_data.assert_called_once()

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_portrait_scan_tinted_content_skipped(self, mock_pytesseract):
        """Portrait page with scan tint (sat ~25) and text is skipped.

        Scan-tinted pages have saturation 20-40 which bypasses the strict
        threshold (20) but is caught by the portrait-adaptive threshold (50).
        This is the key speed optimization for typical scanned documents.
        """
        rng = np.random.RandomState(42)
        # Warm off-white background (sat ~31 per pixel)
        pixels = np.full((600, 400, 3), [245, 235, 215], dtype=np.uint8)
        # Add 15% dark text pixels (low saturation)
        n_dark = int(600 * 400 * 0.15)
        dark_indices = rng.choice(600 * 400, size=n_dark, replace=False)
        for ch in range(3):
            pixels.reshape(-1, 3)[dark_indices, ch] = 50
        img = Image.fromarray(pixels, mode="RGB")
        buf = io.BytesIO()
        img.save(buf, format="PNG")

        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(buf.getvalue())

        assert result.metadata["ocr_skipped"] is True
        assert result.metadata["is_portrait"] is True
        mock_pytesseract.image_to_data.assert_not_called()

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_landscape_scan_tinted_not_skipped(self, mock_pytesseract):
        """Landscape page with scan tint (sat ~25) is NOT skipped — strict threshold.

        Landscape pages use the strict saturation threshold (20) to protect
        colored register tabs. A scan-tinted landscape page with sat > 20
        reaches Tesseract, which helps suppress dimension strategy false positives.
        """
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data([])
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        rng = np.random.RandomState(42)
        # Landscape warm off-white with 15% text
        pixels = np.full((400, 600, 3), [245, 235, 215], dtype=np.uint8)
        n_dark = int(400 * 600 * 0.15)
        dark_indices = rng.choice(400 * 600, size=n_dark, replace=False)
        for ch in range(3):
            pixels.reshape(-1, 3)[dark_indices, ch] = 50
        img = Image.fromarray(pixels, mode="RGB")
        buf = io.BytesIO()
        img.save(buf, format="PNG")

        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(buf.getvalue())

        assert result.metadata["ocr_skipped"] is False
        assert result.metadata["is_portrait"] is False
        mock_pytesseract.image_to_data.assert_called_once()


# ---- max_words cutoff tests ----


@pytest.mark.asyncio
class TestOcrSparsityMaxWordsCutoff:
    """Tests that max_words is used as a hard cutoff for register confidence."""

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_words_above_max_words_gives_zero_confidence(self, mock_pytesseract):
        """6 words with max_words=5 should give confidence 0.0."""
        words = [(f"word{i}", 80) for i in range(6)]
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data(words)
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy(max_words=5)
        result = await strategy.detect(_make_image_bytes())

        assert result.is_register is False
        assert result.confidence == 0.0

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_words_at_max_words_still_has_confidence(self, mock_pytesseract):
        """5 words with max_words=5 should still use the confidence map."""
        words = [(f"word{i}", 80) for i in range(5)]
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data(words)
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy(max_words=5)
        result = await strategy.detect(_make_image_bytes())

        assert result.is_register is True
        assert result.confidence == 0.80  # 5 words -> (4-7) bucket

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_default_max_words_allows_15(self, mock_pytesseract):
        """Default max_words=15 should allow 15 words (confidence 0.30)."""
        words = [(f"word{i}", 80) for i in range(15)]
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data(words)
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()  # default max_words=15
        result = await strategy.detect(_make_image_bytes())

        assert result.is_register is True
        assert result.confidence == 0.30


# ---- Detection tests (mock Tesseract) ----


@pytest.mark.asyncio
class TestOcrSparsityRegisterStrategyDetect:
    """Tests for OcrSparsityRegisterStrategy.detect() with mocked Tesseract."""

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_blank_page_zero_words_is_register(self, mock_pytesseract):
        """Zero words detected -> high confidence register."""
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data([])
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_image_bytes())

        assert result.is_register is True
        assert result.confidence == 0.95
        assert result.detection_method == "ocr_sparsity"
        assert result.metadata["word_count"] == 0

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_few_words_is_register(self, mock_pytesseract):
        """1-3 high-confidence words -> register with 0.90 confidence."""
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data(
            [
                ("Register", 85),
                ("A", 70),
            ]
        )
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_image_bytes())

        assert result.is_register is True
        assert result.confidence == 0.90
        assert result.metadata["word_count"] == 2

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_many_words_not_register(self, mock_pytesseract):
        """20 high-confidence words -> not a register."""
        words = [(f"word{i}", 80) for i in range(20)]
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data(words)
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_image_bytes())

        assert result.is_register is False
        assert result.confidence == 0.0
        assert result.metadata["word_count"] == 20

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_low_confidence_words_filtered(self, mock_pytesseract):
        """Words below min_confidence are filtered out."""
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data(
            [
                ("noise1", 30),
                ("noise2", 45),
                ("Register", 80),
            ]
        )
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy(min_confidence=60)
        result = await strategy.detect(_make_image_bytes())

        assert result.metadata["word_count"] == 1
        assert result.metadata["all_word_count"] == 3
        assert result.is_register is True
        assert result.confidence == 0.90

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_ambiguous_word_count(self, mock_pytesseract):
        """8-10 words -> ambiguous zone, confidence=0.65."""
        words = [(f"word{i}", 75) for i in range(9)]
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data(words)
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_image_bytes())

        assert result.is_register is True
        assert result.confidence == 0.65

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_tesseract_error_returns_safe_default(self, mock_pytesseract):
        """Tesseract failure -> safe default (not register)."""
        mock_pytesseract.image_to_data.side_effect = Exception("Tesseract not found")
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_image_bytes())

        assert result.is_register is False
        assert result.confidence == 0.0
        assert "Detection failed" in result.reasoning
        assert "error" in result.metadata

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_invalid_image_returns_error(self, mock_pytesseract):
        """Invalid image bytes -> error result."""
        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(b"not an image")

        assert result.is_register is False
        assert result.confidence == 0.0
        assert result.detection_method == "ocr_sparsity"

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_metadata_includes_word_details(self, mock_pytesseract):
        """Metadata should include word details for debugging."""
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data(
            [
                ("Kunden", 90),
                ("A-Z", 85),
            ]
        )
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy(lang="deu+eng")
        result = await strategy.detect(_make_image_bytes())

        assert result.metadata["lang"] == "deu+eng"
        assert result.metadata["min_confidence"] == 60
        assert len(result.metadata["high_conf_words"]) == 2
        assert result.metadata["high_conf_words"][0]["text"] == "Kunden"

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_borderline_15_words_is_register(self, mock_pytesseract):
        """Exactly 15 words -> confidence 0.30, still is_register=True."""
        words = [(f"word{i}", 75) for i in range(15)]
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data(words)
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_image_bytes())

        assert result.is_register is True
        assert result.confidence == 0.30

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_exactly_16_words_not_register(self, mock_pytesseract):
        """Exactly 16 words -> confidence 0.0, not register."""
        words = [(f"word{i}", 75) for i in range(16)]
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data(words)
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_image_bytes())

        assert result.is_register is False
        assert result.confidence == 0.0


# ---- Weighted combination integration test ----


@pytest.mark.asyncio
class TestOcrSparsityWeightedCombination:
    """Verify that OCR sparsity weight=2.0 produces correct weighted results."""

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_ocr_alone_detects_register(self, mock_pytesseract):
        """OCR confidence=0.95 with weight=2.0 should exceed 0.5 threshold alone.

        With edge_holes(0.5) + ocr(2.0), total=2.5:
        weighted = (0.0*0.5 + 0.95*2.0) / 2.5 = 0.76 > 0.5

        Note: dimension strategy (weight=2.0) is excluded because its high
        weight dilutes OCR below 0.5 when all three run together — which is
        the intended design (dimension absence = strong negative signal).
        """
        from document_splitting_service.agents.register_detection import (
            RegisterDetectionAgent,
        )
        from document_splitting_service.strategies.edge_holes_register import (
            EdgeHolesRegisterStrategy,
        )

        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data([])
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        # White page: edge_holes won't detect, OCR finds 0 words
        image_bytes = _make_image_bytes(400, 600, "white")

        agent = RegisterDetectionAgent(
            strategies=[
                EdgeHolesRegisterStrategy(),
                OcrSparsityRegisterStrategy(),
            ],
            combination_method="weighted",
        )

        result = await agent.detect_register(image_bytes)

        assert result.is_register is True
        assert result.confidence > 0.5

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_ocr_suppresses_visual_false_positive(self, mock_pytesseract):
        """Content page (many words) should dilute visual-only detections below 0.5.

        Even if visual strategies wrongly detect a register, OCR with 0.0 confidence
        dilutes the weighted average: (0.65*0.3 + 0.75*0.5 + 0.0*2.0)/2.8 = 0.204
        """
        # Return many words -> OCR says "not register"
        words = [(f"word{i}", 80) for i in range(50)]
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data(words)
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_image_bytes())

        # OCR returns confidence 0.0 for content page
        assert result.is_register is False
        assert result.confidence == 0.0
        # Weight 2.0 means this 0.0 heavily dilutes any visual strategy scores
        assert strategy.weight == 2.0


# ---- Trennblatt keyword detection tests ----


@pytest.mark.asyncio
class TestTrennblattKeywordDetection:
    """Tests for automatic Trennblatt keyword register detection."""

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_trennblatt_is_automatic_register(self, mock_pytesseract):
        """Page with 'Trennblatt' text is automatically a register."""
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data(
            [("FALKEN", 85), ("Trennblatt", 90)]
        )
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_image_bytes())

        assert result.is_register is True
        assert result.confidence == 0.99
        assert result.metadata["has_trennblatt"] is True
        assert "Trennblatt" in result.reasoning

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_trennblatt_case_insensitive(self, mock_pytesseract):
        """Trennblatt detection should be case-insensitive."""
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data([("trennblatt", 70)])
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_image_bytes())

        assert result.is_register is True
        assert result.confidence == 0.99
        assert result.metadata["has_trennblatt"] is True

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_trennblatt_overrides_many_words(self, mock_pytesseract):
        """Trennblatt should override word-count logic even with many words."""
        words = [(f"word{i}", 80) for i in range(20)] + [("Trennblatt", 75)]
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data(words)
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_image_bytes())

        # Even with 20+ words, Trennblatt keyword forces register
        assert result.is_register is True
        assert result.confidence == 0.99

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_trennblatt_low_confidence_still_detected(self, mock_pytesseract):
        """Trennblatt in low-confidence OCR words should still be detected."""
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data(
            [("Trennblatt", 30)]  # below min_confidence threshold
        )
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy(min_confidence=60)
        result = await strategy.detect(_make_image_bytes())

        # Trennblatt checked against all words, not just high-confidence
        assert result.is_register is True
        assert result.confidence == 0.99

    @patch("document_splitting_service.strategies.ocr_sparsity_register.pytesseract")
    async def test_no_trennblatt_uses_word_count(self, mock_pytesseract):
        """Without Trennblatt, normal word-count logic applies."""
        mock_pytesseract.image_to_data.return_value = _mock_tesseract_data(
            [("Register", 85), ("A", 70)]
        )
        mock_pytesseract.Output = MagicMock()
        mock_pytesseract.Output.DICT = "dict"

        strategy = OcrSparsityRegisterStrategy()
        result = await strategy.detect(_make_image_bytes())

        assert result.metadata["has_trennblatt"] is False
        assert result.confidence == 0.90  # 2 words -> (1-3) bucket
