"""
OCR Sparsity register detection strategy (FREE - no LLM).

Detects separator pages by text sparsity: register/divider pages
have very few or zero words, while content pages have many.
Uses Tesseract OCR via pytesseract.

Performance optimization: A two-tier foreground pixel pre-filter (~5ms)
skips Tesseract OCR (~300ms) on content-heavy pages. The saturation
threshold is orientation-adaptive: portrait pages use 50 (tolerates scan
tint), landscape/square pages use 20 (protects colored register tabs).
This typically skips ~85-90% of pages.

Keyword detection: Pages containing "Trennblatt" are automatically
classified as registers with confidence 0.99 regardless of word count.
"""

import asyncio
import logging
import re
from io import BytesIO

import numpy as np
import pytesseract
from PIL import Image

from document_splitting_service.strategies.base import RegisterDetectionStrategy, RegisterResult
from document_splitting_service.utils.cpu_executor import get_cpu_executor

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

# Keyword that definitively identifies a register page
_TRENNBLATT_PATTERN = re.compile(r"trennblatt", re.IGNORECASE)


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
    3. Check for "Trennblatt" keyword → automatic register (confidence 0.99)
    4. Filter words by confidence >= min_confidence
    5. Count high-confidence words
    6. Map word count to register confidence using _WORD_CONFIDENCE_MAP
    7. Return RegisterResult

    Cost: FREE (Tesseract is local, no LLM)
    Performance: ~5ms for content pages (pre-filter), ~200-500ms for sparse pages (OCR)

    Weight: 2.0 (dominant in weighted combination)
    With dimension(2.0) + edge_holes(0.5) + ocr_sparsity(2.0), total=4.5:
    - Register with 0 words: 0.95*2.0/4.5 = 0.422 (needs dimension or edge_holes)
    - OCR alone (no dim/edge): 0.95*2.0/2.5 = 0.76 > 0.5 (detected)
    - Content page with visual FP: diluted below 0.5 (suppressed)
    """

    def __init__(
        self,
        lang: str = "deu+eng",
        min_confidence: int = 60,
        max_words: int = 15,
        psm: int = 6,
        foreground_skip_ratio: float = _FOREGROUND_SKIP_RATIO,
        ocr_max_dimension: int = 1024,
    ) -> None:
        self.lang = lang
        self.min_confidence = min_confidence
        self.max_words = max_words
        self.psm = psm
        self.foreground_skip_ratio = foreground_skip_ratio
        self.ocr_max_dimension = ocr_max_dimension
        self._skip_prefilter = False

    async def detect(self, image: bytes) -> RegisterResult:
        """Detect if image is a register by OCR text sparsity."""
        try:
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(get_cpu_executor(), self._detect_sync, image)
        except Exception as e:
            logger.error(f"OCR sparsity register detection failed: {e}")
            return RegisterResult(
                is_register=False,
                confidence=0.0,
                reasoning=f"Detection failed: {e!s}",
                detection_method="ocr_sparsity",
                metadata={"error": str(e)},
            )

    async def detect_without_prefilter(self, image: bytes) -> RegisterResult:
        """Re-run OCR detection bypassing the foreground pre-filter.

        Used when a definitive physical signal (e.g. >4 edge holes) indicates
        the page is likely a register but the pre-filter blocked Tesseract.
        This gives the Trennblatt keyword detection a chance to fire.
        """
        self._skip_prefilter = True
        try:
            return await self.detect(image)
        finally:
            self._skip_prefilter = False

    def _detect_sync(self, image: bytes) -> RegisterResult:
        """Synchronous OCR detection (runs in thread pool)."""
        img = Image.open(BytesIO(image))

        # ---- Orientation-adaptive saturation threshold ----
        # Portrait content pages often have scan tint (sat 20-40) that would
        # bypass the strict saturation guard. Use relaxed threshold (50) for
        # portrait since portrait registers are either sparse (fg < 8%) or
        # deeply colored (sat > 50). Landscape/square pages keep strict
        # threshold (20) to protect colored register tabs.
        img_w, img_h = img.size
        is_portrait = img_h > img_w
        sat_threshold = 50.0 if is_portrait else 20.0

        # ---- Compute saturation before converting to grayscale ----
        # Colored register tabs (any color) have high saturation.
        # Content pages (black text on white) have low saturation.
        mean_saturation = 0.0
        if img.mode in ("RGB", "RGBA"):
            sat_channel = np.array(img.convert("HSV"))[:, :, 1]
            mean_saturation = float(np.mean(sat_channel))

        if img.mode != "L":
            img_gray = img.convert("L")
        else:
            img_gray = img

        pixels = np.array(img_gray)

        # ---- Tier 1 foreground pre-filter (~5ms) ----
        # Count truly dark pixels (< 100 grayscale).
        # Black text on white paper is reliably detected here.
        # Saturation guard: colored pages (sat >= threshold) are protected —
        # dark-colored register backgrounds (blue, red, dark green) have
        # pixels < 100 in grayscale but high saturation.
        # Threshold is orientation-adaptive: portrait=50, landscape=20.
        #
        # Hard cutoff: foreground > 50% with low saturation is always a content
        # page (dark photos, dense text). Colored registers (solid blue/red paper)
        # can have high grayscale foreground but also high saturation — the
        # saturation guard protects them just like tier 1.
        #
        # Bypass: when _skip_prefilter is set (e.g. definitive edge-hole signal),
        # skip both tiers and go straight to Tesseract for keyword detection.
        foreground_ratio = float(np.mean(pixels < 100))
        if not self._skip_prefilter and foreground_ratio > 0.50 and mean_saturation < sat_threshold:
            logger.debug(
                f"OCR pre-filter (hard cutoff): foreground={foreground_ratio:.3f} "
                f"> 0.50 — definitely content, skipping Tesseract"
            )
            return RegisterResult(
                is_register=False,
                confidence=0.0,
                reasoning=(
                    f"OCR pre-filter: foreground ratio {foreground_ratio:.3f} "
                    f"exceeds 0.50 — content page (hard cutoff), OCR skipped."
                ),
                detection_method="ocr_sparsity",
                metadata={
                    "foreground_ratio": round(foreground_ratio, 4),
                    "foreground_skip_ratio": self.foreground_skip_ratio,
                    "mean_saturation": round(mean_saturation, 1),
                    "sat_threshold": sat_threshold,
                    "is_portrait": is_portrait,
                    "ocr_skipped": True,
                    "prefilter_tier": "hard_cutoff",
                },
            )
        if (
            not self._skip_prefilter
            and foreground_ratio > self.foreground_skip_ratio
            and mean_saturation < sat_threshold
        ):
            logger.debug(
                f"OCR pre-filter (tier 1): foreground={foreground_ratio:.3f} "
                f"> {self.foreground_skip_ratio}, saturation={mean_saturation:.1f} "
                f"— skipping Tesseract (content page)"
            )
            return RegisterResult(
                is_register=False,
                confidence=0.0,
                reasoning=(
                    f"OCR pre-filter: foreground ratio {foreground_ratio:.3f} "
                    f"exceeds {self.foreground_skip_ratio}, "
                    f"saturation={mean_saturation:.1f} — content page, OCR skipped."
                ),
                detection_method="ocr_sparsity",
                metadata={
                    "foreground_ratio": round(foreground_ratio, 4),
                    "foreground_skip_ratio": self.foreground_skip_ratio,
                    "mean_saturation": round(mean_saturation, 1),
                    "sat_threshold": sat_threshold,
                    "is_portrait": is_portrait,
                    "ocr_skipped": True,
                    "prefilter_tier": "strict",
                },
            )

        # ---- Tier 2 relaxed pre-filter ----
        # Catches gray text / light images (pixel values 100-180) that
        # tier 1 misses. Only applied to low-saturation pages — colored
        # register backgrounds are protected.
        if not self._skip_prefilter and mean_saturation < sat_threshold:
            foreground_relaxed = float(np.mean(pixels < 180))
            if foreground_relaxed > self.foreground_skip_ratio:
                logger.debug(
                    f"OCR pre-filter (tier 2): foreground={foreground_relaxed:.3f} "
                    f"> {self.foreground_skip_ratio}, saturation={mean_saturation:.1f} "
                    f"— skipping Tesseract (content page, gray text)"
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
                        "sat_threshold": sat_threshold,
                        "is_portrait": is_portrait,
                        "ocr_skipped": True,
                        "prefilter_tier": "relaxed",
                    },
                )

        logger.debug(
            f"OCR pre-filter: foreground={foreground_ratio:.3f}, "
            f"saturation={mean_saturation:.1f} — running Tesseract"
        )

        # Downscale for OCR performance (word counting doesn't need full resolution).
        # Scale based on the shorter side so wide pages keep text readable.
        w, h = img_gray.size
        short_side = min(w, h)
        if short_side > self.ocr_max_dimension:
            scale = self.ocr_max_dimension / short_side
            img_gray = img_gray.resize((int(w * scale), int(h * scale)), Image.LANCZOS)

        custom_config = f"--psm {self.psm} --oem 1"
        data = pytesseract.image_to_data(
            img_gray,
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

        # ---- Trennblatt keyword detection ----
        # Any page containing "Trennblatt" is definitively a register.
        # Check all detected words (including low-confidence) for robustness.
        all_text = " ".join(w["text"] for w in all_words)
        has_trennblatt = bool(_TRENNBLATT_PATTERN.search(all_text))

        if has_trennblatt:
            word_list = ", ".join(w["text"] for w in high_conf_words[:5])
            return RegisterResult(
                is_register=True,
                confidence=0.99,
                reasoning=(
                    f"OCR keyword: 'Trennblatt' detected in page text. "
                    f"Automatic register classification. "
                    f"Words: [{word_list}]."
                ),
                detection_method="ocr_sparsity",
                metadata={
                    "word_count": len(high_conf_words),
                    "all_word_count": len(all_words),
                    "high_conf_words": high_conf_words[:10],
                    "min_confidence": self.min_confidence,
                    "lang": self.lang,
                    "psm": self.psm,
                    "max_words": self.max_words,
                    "foreground_ratio": round(foreground_ratio, 4),
                    "sat_threshold": sat_threshold,
                    "is_portrait": is_portrait,
                    "ocr_skipped": False,
                    "has_trennblatt": True,
                },
            )

        word_count = len(high_conf_words)
        # max_words is the hard cutoff: pages with more words are NOT registers
        if word_count > self.max_words:
            confidence = 0.0
        else:
            confidence = _word_count_to_confidence(word_count)
        is_register = confidence > 0.0

        # ---- Non-text content veto ----
        # Tesseract can't read handwriting, photos, or architectural drawings.
        # When OCR finds few words but the page has significant foreground
        # (> 10%), the "sparsity" is an artefact of non-machine-text content.
        # True register tabs have foreground < 5% (blank or uniformly colored).
        # No saturation guard here — colored photos/handwriting also have high
        # saturation but are NOT registers. The 10% threshold is safe because
        # even deeply colored register backgrounds rarely exceed 10% in
        # grayscale foreground (dark pixels < 100).
        _NON_TEXT_FG_THRESHOLD = 0.10
        if is_register and foreground_ratio > _NON_TEXT_FG_THRESHOLD:
            logger.debug(
                f"OCR non-text veto: {word_count} words but "
                f"foreground={foreground_ratio:.3f} > {_NON_TEXT_FG_THRESHOLD} "
                f"(sat={mean_saturation:.1f}) — likely handwriting/photos"
            )
            confidence = 0.0
            is_register = False

        if is_register:
            word_list = ", ".join(w["text"] for w in high_conf_words[:5])
            reasoning = (
                f"OCR sparsity: {word_count} high-confidence word(s) detected "
                f"(min_conf={self.min_confidence}). "
                f"{'No words' if word_count == 0 else f'Words: [{word_list}]'}. "
                f"Sparse page likely a register."
            )
        elif foreground_ratio > _NON_TEXT_FG_THRESHOLD and word_count <= self.max_words:
            reasoning = (
                f"OCR sparsity: {word_count} word(s) but foreground "
                f"{foreground_ratio:.3f} > {_NON_TEXT_FG_THRESHOLD} suggests "
                f"non-text content (handwriting/photos). Inconclusive."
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
                "sat_threshold": sat_threshold,
                "is_portrait": is_portrait,
                "ocr_skipped": False,
                "has_trennblatt": False,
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
