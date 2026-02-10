"""
Dimension-based register detection strategy (FREE - no LLM).

Detects separator pages by aspect ratio (landscape vs portrait).
Extracted from smart-automation's validate_register_by_dimensions().
"""

import logging
from io import BytesIO

import numpy as np
from PIL import Image

from document_splitting_service.strategies.base import RegisterDetectionStrategy, RegisterResult

logger = logging.getLogger(__name__)


class DimensionRegisterStrategy(RegisterDetectionStrategy):
    """
    Detect separator pages by image dimensions/aspect ratio.

    Physical separator sheets are often landscape orientation,
    while regular documents are portrait.

    Logic:
    - Regular documents: Portrait (aspect ratio < 1.0)
    - Register pages: Landscape (aspect ratio > threshold, default 1.5)

    A content density veto prevents landscape documents with real text
    from being misclassified as registers.

    Cost: FREE (no LLM, just image metadata + quick pixel check)
    """

    def __init__(
        self,
        threshold: float = 1.5,
        content_veto_ratio: float = 0.10,
    ) -> None:
        """
        Initialize dimension register strategy.

        Args:
            threshold: Aspect ratio threshold for register detection (default: 1.5)
                      Values > threshold indicate landscape/register page
            content_veto_ratio: If dark pixel ratio exceeds this, veto the
                      register classification (page has real content)
        """
        self.threshold = threshold
        self.content_veto_ratio = content_veto_ratio

    async def detect(self, image: bytes) -> RegisterResult:
        """
        Detect if image is a separator page by dimensions.

        Landscape pages (aspect ratio > threshold) are register candidates,
        but pages with significant text content are vetoed.

        Args:
            image: Page image bytes

        Returns:
            RegisterResult with detection outcome
        """
        try:
            img = Image.open(BytesIO(image))
            width, height = img.size

            aspect_ratio = width / height if height > 0 else 0.0

            is_register = aspect_ratio > self.threshold

            # Content density veto: landscape pages with real text are not registers
            vetoed = False
            content_ratio = 0.0
            if is_register:
                gray = img.convert("L")
                arr = np.array(gray)
                dark_pixels = int(np.sum(arr < 128))
                total = int(arr.size)
                content_ratio = dark_pixels / total if total > 0 else 0.0
                if content_ratio > self.content_veto_ratio:
                    is_register = False
                    vetoed = True

            if is_register:
                confidence = min(0.95, 0.7 + (aspect_ratio - self.threshold) * 0.1)
                register_type = "Landscape register"
            elif vetoed:
                confidence = 0.0
                register_type = "Landscape with content (vetoed)"
            else:
                confidence = 0.0
                register_type = "Regular document"

            reasoning = (
                f"Aspect ratio: {aspect_ratio:.2f} (width={width}, height={height}). "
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
        """Strategy weight."""
        return 0.3

    @property
    def requires_llm(self) -> bool:
        """Does not require LLM (FREE)."""
        return False
