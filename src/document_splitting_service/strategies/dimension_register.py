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

            # Detect register by two patterns:
            # 1. Landscape registers: very wide (aspect ratio > 2.0)
            is_landscape_register = aspect_ratio > 2.0

            # 2. Wide portrait registers: slightly wider than normal portrait
            #    Normal documents: ~0.71, Wide portrait registers: 0.72-0.85
            is_wide_portrait_register = 0.72 <= aspect_ratio <= 0.85

            is_register = is_landscape_register or is_wide_portrait_register

            # Calculate confidence
            if is_landscape_register:
                # Very high confidence for landscape registers
                confidence = min(0.95, 0.7 + (aspect_ratio - 2.0) * 0.1)
                register_type = "Landscape"
            elif is_wide_portrait_register:
                # Medium-high confidence for wide portrait registers
                # Closer to 0.72 = lower confidence, closer to 0.85 = higher confidence
                confidence = 0.75 + (aspect_ratio - 0.72) * 0.5
                register_type = "Wide portrait"
            else:
                # Not a register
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
