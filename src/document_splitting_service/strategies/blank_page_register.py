"""
Blank page detection strategy (FREE - no LLM).

Detects blank separator pages using pixel density analysis.
Uses OpenCV + Otsu's automatic thresholding.
"""

import logging
from io import BytesIO

import cv2
import numpy as np
from PIL import Image

from document_splitting_service.strategies.base import RegisterDetectionStrategy, RegisterResult

logger = logging.getLogger(__name__)


class BlankPageRegisterStrategy(RegisterDetectionStrategy):
    """
    Detect blank separator pages using pixel density.

    Separator pages are often mostly blank/empty sheets
    inserted between document batches.

    Algorithm:
    1. Convert image to grayscale
    2. Apply Otsu's automatic thresholding (adaptive)
    3. Count foreground pixels
    4. If foreground_ratio < threshold → Blank page

    Cost: FREE (OpenCV, no LLM)
    """

    def __init__(self, threshold: float = 0.05) -> None:
        """
        Initialize blank page register strategy.

        Args:
            threshold: Foreground pixel ratio threshold (default: 0.05 = 5%)
                      Pages with < threshold foreground are considered blank
        """
        self.threshold = threshold

    async def detect(self, image: bytes) -> RegisterResult:
        """
        Detect if image is a blank separator page.

        Args:
            image: Page image bytes

        Returns:
            RegisterResult with detection outcome
        """
        try:
            # Convert bytes to numpy array
            img_pil = Image.open(BytesIO(image))
            img_array = np.array(img_pil)

            # Convert to grayscale if needed
            if len(img_array.shape) == 3:  # Color image
                img_gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
            else:  # Already grayscale
                img_gray = img_array

            # Apply Otsu's automatic thresholding
            # This adaptively finds the best threshold for binarization
            _, binary = cv2.threshold(img_gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

            # Count foreground pixels (black pixels after binarization)
            # In the binary image produced by Otsu, content is typically 0 (black)
            # and background is 255 (white). Count black pixels as foreground.
            foreground_pixels = int(np.count_nonzero(binary == 0))
            total_pixels = binary.size
            foreground_ratio = foreground_pixels / total_pixels if total_pixels > 0 else 0.0

            # Blank if foreground ratio < threshold
            is_blank = foreground_ratio < self.threshold

            # Calculate confidence
            if is_blank:
                # More blank = higher confidence
                # e.g., threshold=0.05, ratio=0.01 → confidence = (0.05-0.01)/0.05 = 0.8
                confidence = min((self.threshold - foreground_ratio) / self.threshold, 1.0)
            else:
                # Not blank
                confidence = 0.0

            if is_blank:
                reasoning = f"Blank page detected. Foreground pixels: {foreground_ratio:.2%} (threshold: {self.threshold:.2%}). Mostly blank/separator"
            else:
                reasoning = f"Not a blank page. Foreground pixels: {foreground_ratio:.2%} (threshold: {self.threshold:.2%}). Has content/not blank"

            return RegisterResult(
                is_register=is_blank,  # Blank page = potential separator
                confidence=confidence,
                reasoning=reasoning,
                detection_method="blank_page",
                metadata={
                    "foreground_ratio": foreground_ratio,
                    "threshold": self.threshold,
                    "foreground_pixels": int(foreground_pixels),
                    "total_pixels": int(total_pixels),
                },
            )

        except Exception as e:
            logger.error(f"Blank page register detection failed: {e}")
            return RegisterResult(
                is_register=False,
                confidence=0.0,
                reasoning=f"Detection failed: {e!s}",
                detection_method="blank_page",
                metadata={"error": str(e)},
            )

    @property
    def name(self) -> str:
        """Strategy name."""
        return "blank_page"

    @property
    def weight(self) -> float:
        """Strategy weight."""
        return 0.2  # 20% weight (good signal for truly blank separators)

    @property
    def requires_llm(self) -> bool:
        """Does not require LLM (FREE)."""
        return False
