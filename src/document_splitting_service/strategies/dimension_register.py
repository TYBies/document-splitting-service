"""
Dimension-based register detection strategy (FREE - no LLM).

Detects separator pages by:
1. Aspect ratio (landscape vs portrait)
2. Physical width wider than A4 (using DPI metadata from TIFF scans)

Register tabs/dividers are often wider than standard A4 (210mm) because
they have physical tabs sticking out. Scanners capture this extra width
in the TIFF DPI metadata, allowing reliable detection.

Extracted from smart-automation's validate_register_by_dimensions().
"""

import logging
from io import BytesIO

import numpy as np
from PIL import Image

from document_splitting_service.strategies.base import RegisterDetectionStrategy, RegisterResult

logger = logging.getLogger(__name__)

# Standard A4 width in mm
_A4_WIDTH_MM = 210.0


class DimensionRegisterStrategy(RegisterDetectionStrategy):
    """
    Detect separator pages by image dimensions/aspect ratio and physical width.

    Physical separator sheets are often:
    - Landscape orientation (aspect ratio > threshold)
    - Wider than A4 (210mm) due to protruding tabs

    Both signals independently indicate a register candidate.
    A content density veto prevents pages with real text
    from being misclassified as registers.

    Cost: FREE (no LLM, just image metadata + quick pixel check)
    """

    def __init__(
        self,
        threshold: float = 1.5,
        content_veto_ratio: float = 0.10,
        a4_width_mm: float = _A4_WIDTH_MM,
        width_tolerance_mm: float = 5.0,
    ) -> None:
        """
        Initialize dimension register strategy.

        Args:
            threshold: Aspect ratio threshold for register detection (default: 1.5)
                      Values > threshold indicate landscape/register page
            content_veto_ratio: If dark pixel ratio exceeds this, veto the
                      register classification (page has real content)
            a4_width_mm: Standard A4 page width in mm (default: 210.0)
            width_tolerance_mm: Tolerance above A4 width before flagging as
                      wider-than-A4 (default: 5.0mm). Pages wider than
                      a4_width_mm + width_tolerance_mm are register candidates.
        """
        self.threshold = threshold
        self.content_veto_ratio = content_veto_ratio
        self.a4_width_mm = a4_width_mm
        self.width_tolerance_mm = width_tolerance_mm

    def _get_physical_width_mm(self, img: Image.Image) -> float | None:
        """
        Calculate physical page width in mm from image DPI metadata.

        Reads DPI from TIFF/image metadata and converts pixel width
        to millimeters. Returns None if DPI metadata is unavailable.

        Args:
            img: PIL Image with potential DPI metadata

        Returns:
            Physical width in mm, or None if DPI unknown
        """
        dpi_info = img.info.get("dpi")
        if not dpi_info:
            return None

        try:
            x_dpi = float(dpi_info[0])
            if x_dpi <= 0:
                return None
            width_px = img.size[0]
            return (width_px / x_dpi) * 25.4
        except (TypeError, IndexError, ZeroDivisionError):
            return None

    async def detect(self, image: bytes) -> RegisterResult:
        """
        Detect if image is a separator page by dimensions.

        Two independent signals:
        1. Landscape: aspect ratio > threshold
        2. Wider-than-A4: physical width > a4_width_mm + tolerance (from DPI metadata)

        Both are subject to content density veto.

        Args:
            image: Page image bytes

        Returns:
            RegisterResult with detection outcome
        """
        try:
            img = Image.open(BytesIO(image))
            width, height = img.size

            aspect_ratio = width / height if height > 0 else 0.0

            # Signal 1: Landscape orientation
            is_landscape = aspect_ratio > self.threshold

            # Signal 2: Physical width wider than A4 (from DPI metadata)
            physical_width_mm = self._get_physical_width_mm(img)
            width_threshold_mm = self.a4_width_mm + self.width_tolerance_mm
            is_wider_than_a4 = (
                physical_width_mm is not None and physical_width_mm > width_threshold_mm
            )

            is_register = is_landscape or is_wider_than_a4

            # Content density veto: landscape-only pages with real text are
            # not registers.  Skip the veto when the page is wider-than-A4
            # because physical width is an unambiguous signal (normal
            # documents are never wider than A4; colored register tabs
            # may have high dark-pixel ratios from their background).
            vetoed = False
            content_ratio = 0.0
            if is_register and not is_wider_than_a4:
                gray = img.convert("L")
                arr = np.array(gray)
                dark_pixels = int(np.sum(arr < 128))
                total = int(arr.size)
                content_ratio = dark_pixels / total if total > 0 else 0.0
                if content_ratio > self.content_veto_ratio:
                    is_register = False
                    vetoed = True

            if is_register:
                if is_landscape and is_wider_than_a4:
                    confidence = min(0.95, 0.85 + (aspect_ratio - self.threshold) * 0.05)
                    register_type = "Landscape + wider-than-A4 register"
                elif is_wider_than_a4 and physical_width_mm is not None:
                    # Width-only detection: confidence scales with how much wider
                    extra_mm = physical_width_mm - width_threshold_mm
                    confidence = min(0.90, 0.70 + extra_mm * 0.01)
                    register_type = "Wider-than-A4 register"
                else:
                    confidence = min(0.95, 0.7 + (aspect_ratio - self.threshold) * 0.1)
                    register_type = "Landscape register"
            elif vetoed:
                confidence = 0.0
                if is_landscape and is_wider_than_a4:
                    register_type = "Landscape + wider-than-A4 with content (vetoed)"
                elif is_wider_than_a4:
                    register_type = "Wider-than-A4 with content (vetoed)"
                else:
                    register_type = "Landscape with content (vetoed)"
            else:
                confidence = 0.0
                register_type = "Regular document"

            width_info = ""
            if physical_width_mm is not None:
                width_info = (
                    f" Physical width: {physical_width_mm:.1f}mm (A4={self.a4_width_mm}mm)."
                )
            else:
                width_info = " No DPI metadata available."

            reasoning = (
                f"Aspect ratio: {aspect_ratio:.2f} (width={width}, height={height})."
                f"{width_info} "
                f"{register_type}. "
                f"{'Register detected' if is_register else 'Not a register'}"
            )

            return RegisterResult(
                is_register=is_register,
                confidence=confidence,
                reasoning=reasoning,
                detection_method="dimension",
                metadata={
                    "aspect_ratio": aspect_ratio,
                    "threshold": self.threshold,
                    "width": width,
                    "height": height,
                    "physical_width_mm": (
                        round(physical_width_mm, 1) if physical_width_mm is not None else None
                    ),
                    "a4_width_mm": self.a4_width_mm,
                    "width_tolerance_mm": self.width_tolerance_mm,
                    "is_landscape": is_landscape,
                    "is_wider_than_a4": is_wider_than_a4,
                    "register_type": register_type if is_register else None,
                    "content_ratio": content_ratio,
                    "vetoed": vetoed,
                },
            )

        except Exception as e:
            logger.error(f"Dimension register detection failed: {e}")
            return RegisterResult(
                is_register=False,
                confidence=0.0,
                reasoning=f"Detection failed: {e!s}",
                detection_method="dimension",
                metadata={"error": str(e)},
            )

    @property
    def name(self) -> str:
        """Strategy name."""
        return "dimension"

    @property
    def weight(self) -> float:
        """Strategy weight.

        Weight 2.0: The dimension strategy now has a strong binary signal
        (wider-than-A4 from DPI metadata) that cleanly separates registers
        from normal documents. This high weight ensures that pages without
        the width/landscape signal are penalized in the weighted combination,
        reducing false positives from sparse-but-normal pages.
        """
        return 2.0

    @property
    def requires_llm(self) -> bool:
        """Does not require LLM (FREE)."""
        return False
