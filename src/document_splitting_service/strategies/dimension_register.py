"""
Dimension-based register detection strategy (FREE - no LLM).

Detects separator pages by aspect ratio (landscape vs portrait).
Extracted from smart-automation's validate_register_by_dimensions().
"""

import logging
from io import BytesIO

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

    Cost: FREE (no LLM, just image metadata)
    """

    def __init__(self, threshold: float = 1.5) -> None:
        """
        Initialize dimension register strategy.

        Args:
            threshold: Aspect ratio threshold for register detection (default: 1.5)
                      Values > threshold indicate landscape/register page
                      Default 1.5 means width must be 1.5x+ the height
        """
        self.threshold = threshold

    async def detect(self, image: bytes) -> RegisterResult:
        """
        Detect if image is a separator page by dimensions.

        Registers can be:
        1. Landscape orientation (aspect ratio > 2.0) - wide separator tabs
        2. Wide portrait (aspect ratio 0.72-0.85) - portrait but wider than normal (0.71)

        Args:
            image: Page image bytes

        Returns:
            RegisterResult with detection outcome
        """
        try:
            # Load image and get dimensions
            img = Image.open(BytesIO(image))
            width, height = img.size

            # Calculate aspect ratio
            aspect_ratio = width / height if height > 0 else 0.0

            # Detect register by landscape orientation (aspect ratio > threshold)
            is_register = aspect_ratio > self.threshold

            # Calculate confidence based on how far above threshold
            if is_register:
                # Confidence scales with how much wider than threshold
                # threshold=1.15, aspect=1.19 → confidence ~0.7
                # threshold=1.15, aspect=2.40 → confidence ~0.95
                confidence = min(0.95, 0.6 + (aspect_ratio - self.threshold) * 0.3)
                if aspect_ratio > 2.0:
                    register_type = "Landscape"
                else:
                    register_type = "Slightly-Landscape"
            else:
                # Not a register
                confidence = 0.0
                register_type = "Portrait/Regular document"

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
        return 0.8  # 80% weight (accurate for BK0005 register patterns)

    @property
    def requires_llm(self) -> bool:
        """Does not require LLM (FREE)."""
        return False
