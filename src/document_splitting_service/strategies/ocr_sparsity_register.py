"""
OCR Sparsity register detection strategy (FREE - no LLM).

Detects separator pages by text sparsity: register/divider pages
have very few or zero words, while content pages have many.
Uses Tesseract OCR via pytesseract.

Performance optimization: A fast foreground pixel pre-filter (~5ms) skips
Tesseract OCR (~300ms) on content-heavy pages. This typically reduces
Tesseract calls from ~270 to ~30-50 per batch, cutting processing time
from ~14 minutes to ~2-3 minutes.
"""

import asyncio
import logging
from io import BytesIO

import numpy as np
import pytesseract
from PIL import Image

from document_splitting_service.strategies.base import RegisterDetectionStrategy, RegisterResult

logger = logging.getLogger(__name__)

# Confidence mapping: word_count -> register confidence
# Register pages are nearly blank (0-5 words at most)
# Content pages have many words (16+)
_WORD_CONFIDENCE_MAP: list[tuple[int, float]] = [
    (0, 0.95),  # 0 words: almost certainly a register
    (3, 0.90),  # 1-3 words: very likely register (just a tab label)
    (7, 0.80),  # 4-7 words: likely register
    (10, 0.65),  # 8-10 words: ambiguous, needs other strategies
    (15, 0.30),  # 11-15 words: unlikely register
    # 16+ words: confidence = 0.0 (not a register)
]


def _word_count_to_confidence(word_count: int) -> float:
    """Map OCR word count to register confidence.

    Lower word counts produce higher confidence that the page is a register.
    Pages with 16+ words get confidence 0.0 (content pages).
    """
    for max_words, confidence in _WORD_CONFIDENCE_MAP:
        if word_count <= max_words:
            return confidence
    return 0.0


_FOREGROUND_SKIP_RATIO = 0.08


class OcrSparsityRegisterStrategy(RegisterDetectionStrategy):
    """
    Detect separator pages by OCR text sparsity.

    Register/divider pages are physically distinct sheets (colored tabs,
    blank separators) that have very few or no words. Content pages
    have substantial text. This strategy uses Tesseract OCR to count
    words and maps the count to a register confidence.

    Algorithm:
    1. Quick foreground pixel check (~5ms): skip OCR if page has >8% dark pixels
    2. Run Tesseract OCR on the page image (async via executor)
    3. Filter words by confidence >= min_confidence
    4. Count high-confidence words
    5. Map word count to register confidence using _WORD_CONFIDENCE_MAP
    6. Return RegisterResult

    Cost: FREE (Tesseract is local, no LLM)
    Performance: ~5ms for content pages (pre-filter), ~200-500ms for sparse pages (OCR)

    Weight: 2.0 (dominant in weighted combination)
    With dimension(0.3) + edge_holes(0.5) + ocr_sparsity(2.0), total=2.8:
    - Register with 0 words: 0.95*2.0/2.8 = 0.679 > 0.5 (detected alone)
    - Content page with visual FP: diluted to 0.204 < 0.5 (suppressed)
    """

    def __init__(
        self,
        lang: str = "deu+eng",
        min_confidence: int = 60,
        max_words: int = 15,
        psm: int = 6,
        foreground_skip_ratio: float = _FOREGROUND_SKIP_RATIO,
    ) -> None:
        self.lang = lang
        self.min_confidence = min_confidence
        self.max_words = max_words
        self.psm = psm
        self.foreground_skip_ratio = foreground_skip_ratio

    async def detect(self, image: bytes) -> RegisterResult:
        """Detect if image is a register by OCR text sparsity."""
        try:
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, self._detect_sync, image)
        except Exception as e:
            logger.error(f"OCR sparsity register detection failed: {e}")
            return RegisterResult(
                is_register=False,
                confidence=0.0,
                reasoning=f"Detection failed: {e!s}",
                detection_method="ocr_sparsity",
                metadata={"error": str(e)},
            )

    def _detect_sync(self, image: bytes) -> RegisterResult:
        """Synchronous OCR detection (runs in thread pool)."""
        img = Image.open(BytesIO(image))

        # ---- Two-tier foreground pre-filter (~5-10ms) ----
        # Check color saturation BEFORE converting to grayscale.
        # Colored register tabs (orange, green, blue) have high saturation.
        mean_saturation = 0.0
        if img.mode in ("RGB", "RGBA"):
            sat_channel = np.array(img.convert("HSV"))[:, :, 1]
            mean_saturation = float(np.mean(sat_channel))

        if img.mode != "L":
            img = img.convert("L")  # type: ignore[assignment]  # PIL stub: ImageFile vs Image

        pixels = np.array(img)

        # Tier 1 (strict): truly dark pixels (< 100).
        # Black text on white reliably detected. Colored backgrounds
        # (orange≈166, green≈120 in grayscale) stay above 100.
        foreground_ratio = float(np.mean(pixels < 100))
        if foreground_ratio > self.foreground_skip_ratio:
            logger.debug(
                f"OCR pre-filter (strict): foreground={foreground_ratio:.3f} "
                f"> {self.foreground_skip_ratio} — skipping Tesseract (content page)"
            )
            return RegisterResult(
                is_register=False,
                confidence=0.0,
                reasoning=(
                    f"OCR pre-filter: foreground ratio {foreground_ratio:.3f} "
                    f"exceeds {self.foreground_skip_ratio} — content page, OCR skipped."
                ),
                detection_method="ocr_sparsity",
                metadata={
                    "foreground_ratio": round(foreground_ratio, 4),
                    "foreground_skip_ratio": self.foreground_skip_ratio,
                    "ocr_skipped": True,
                    "prefilter_tier": "strict",
                },
            )

        # Tier 2 (relaxed): lighter pixels (< 180) catch gray text, images.
        # Guard: only skip if page has LOW color saturation (< 20).
        # Colored register backgrounds have HIGH saturation → protected.
        if mean_saturation < 20.0:
            foreground_relaxed = float(np.mean(pixels < 180))
            if foreground_relaxed > self.foreground_skip_ratio:
                logger.debug(
                    f"OCR pre-filter (relaxed): foreground={foreground_relaxed:.3f} "
                    f"> {self.foreground_skip_ratio}, saturation={mean_saturation:.1f} "
                    f"— skipping Tesseract (content page, no colored background)"
                )
                return RegisterResult(
                    is_register=False,
                    confidence=0.0,
                    reasoning=(
                        f"OCR pre-filter: foreground ratio {foreground_relaxed:.3f} "
                        f"(relaxed) exceeds {self.foreground_skip_ratio}, "
                        f"saturation={mean_saturation:.1f} — content page, OCR skipped."
                    ),
                    detection_method="ocr_sparsity",
                    metadata={
                        "foreground_ratio": round(foreground_relaxed, 4),
                        "foreground_skip_ratio": self.foreground_skip_ratio,
                        "mean_saturation": round(mean_saturation, 1),
                        "ocr_skipped": True,
                        "prefilter_tier": "relaxed",
                    },
                )

        logger.debug(
            f"OCR pre-filter: foreground_strict={foreground_ratio:.3f}, "
            f"saturation={mean_saturation:.1f} — running Tesseract"
        )

        custom_config = f"--psm {self.psm} --oem 1"
        data = pytesseract.image_to_data(
            img,
            lang=self.lang,
            config=custom_config,
            output_type=pytesseract.Output.DICT,
        )

        # Filter words by confidence and non-empty text
        all_words = []
        high_conf_words = []
        for i, text in enumerate(data["text"]):
            text_stripped = text.strip()
            if not text_stripped:
                continue
            conf = int(data["conf"][i])
            all_words.append({"text": text_stripped, "conf": conf})
            if conf >= self.min_confidence:
                high_conf_words.append({"text": text_stripped, "conf": conf})

        word_count = len(high_conf_words)
        # max_words is the hard cutoff: pages with more words are NOT registers
        if word_count > self.max_words:
            confidence = 0.0
        else:
            confidence = _word_count_to_confidence(word_count)
        is_register = confidence > 0.0

        if is_register:
            word_list = ", ".join(w["text"] for w in high_conf_words[:5])
            reasoning = (
                f"OCR sparsity: {word_count} high-confidence word(s) detected "
                f"(min_conf={self.min_confidence}). "
                f"{'No words' if word_count == 0 else f'Words: [{word_list}]'}. "
                f"Sparse page likely a register."
            )
        else:
            reasoning = (
                f"OCR sparsity: {word_count} high-confidence word(s) detected "
                f"(min_conf={self.min_confidence}). "
                f"Page has sufficient text content, not a register."
            )

        return RegisterResult(
            is_register=is_register,
            confidence=confidence,
            reasoning=reasoning,
            detection_method="ocr_sparsity",
            metadata={
                "word_count": word_count,
                "all_word_count": len(all_words),
                "high_conf_words": high_conf_words[:10],
                "min_confidence": self.min_confidence,
                "lang": self.lang,
                "psm": self.psm,
                "max_words": self.max_words,
                "foreground_ratio": round(foreground_ratio, 4),
                "ocr_skipped": False,
            },
        )

    @property
    def name(self) -> str:
        return "ocr_sparsity"

    @property
    def weight(self) -> float:
        return 2.0

    @property
    def requires_llm(self) -> bool:
        return False
