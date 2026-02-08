"""
Barcode/QR code detection strategy (FREE - no LLM).

Detects separator pages by scanning for QR codes/barcodes with separator strings.
Uses zxing-cpp library for fast, accurate barcode reading.
"""

import logging
from io import BytesIO

import numpy as np
from PIL import Image

from document_splitting_service.strategies.base import RegisterDetectionStrategy, RegisterResult

logger = logging.getLogger(__name__)

# Try to import zxing-cpp (optional dependency)
try:
    import zxingcpp

    ZXING_AVAILABLE = True
except ImportError:
    ZXING_AVAILABLE = False
    logger.warning("zxing-cpp not available, barcode strategy will be disabled")


class BarcodeRegisterStrategy(RegisterDetectionStrategy):
    """
    Detect separator pages by barcode/QR code content.

    Looks for barcodes containing separator keywords:
    - "SEPARATOR"
    - "DIVIDER"
    - "TRENNBLATT"
    - etc.

    Cost: FREE (zxing-cpp, no LLM)
    Accuracy: 100% for barcoded separators
    """

    DEFAULT_SEPARATOR_KEYWORDS = [
        "SEPARATOR",
        "DIVIDER",
        "TRENNBLATT",
        "REGISTER",
        "SPLIT",
        "BOUNDARY",
    ]

    def __init__(self, separator_keywords: list[str] | None = None) -> None:
        """
        Initialize barcode register strategy.

        Args:
            separator_keywords: List of keywords to look for in barcodes
                              (default: standard separator keywords)

        Raises:
            RuntimeError: If zxing-cpp not available
        """
        if not ZXING_AVAILABLE:
            raise RuntimeError("zxing-cpp not available. Install with: poetry add zxing-cpp")

        self.separator_keywords = separator_keywords or self.DEFAULT_SEPARATOR_KEYWORDS
        # Convert to uppercase for case-insensitive matching
        self.separator_keywords = [kw.upper() for kw in self.separator_keywords]

    async def detect(self, image: bytes) -> RegisterResult:
        """
        Detect if image has a separator barcode.

        Args:
            image: Page image bytes

        Returns:
            RegisterResult with detection outcome
        """
        try:
            # Convert bytes to numpy array for zxing
            img_pil = Image.open(BytesIO(image))
            img_array = np.array(img_pil)

            # Scan for barcodes
            results = zxingcpp.read_barcodes(img_array)

            if not results:
                return RegisterResult(
                    is_register=False,
                    confidence=0.0,
                    reasoning="No barcodes found on page",
                    detection_method="barcode",
                    metadata={"barcodes_found": 0},
                )

            # Check if any barcode contains separator keyword
            found_separators = []
            for barcode in results:
                barcode_text = barcode.text.upper()
                for keyword in self.separator_keywords:
                    if keyword in barcode_text:
                        found_separators.append(
                            {
                                "text": barcode.text,
                                "keyword": keyword,
                                "format": barcode.format.name,
                            }
                        )

            is_register = len(found_separators) > 0

            if is_register:
                confidence = 1.0  # 100% confidence if separator keyword found
                reasoning = f"Found {len(found_separators)} separator barcode(s): {found_separators[0]['text']}"
            else:
                confidence = 0.0
                reasoning = f"Found {len(results)} barcode(s) but none contain separator keywords"

            return RegisterResult(
                is_register=is_register,
                confidence=confidence,
                reasoning=reasoning,
                detection_method="barcode",
                metadata={
                    "barcodes_found": len(results),
                    "separator_barcodes": found_separators,
                    "all_barcodes": [{"text": b.text, "format": b.format.name} for b in results],
                },
            )

        except Exception as e:
            logger.error(f"Barcode register detection failed: {e}")
            return RegisterResult(
                is_register=False,
                confidence=0.0,
                reasoning=f"Detection failed: {e!s}",
                detection_method="barcode",
                metadata={"error": str(e)},
            )

    @property
    def name(self) -> str:
        """Strategy name."""
        return "barcode"

    @property
    def weight(self) -> float:
        """Strategy weight."""
        return 0.15  # 15% weight (perfect for barcoded separators, but rare)

    @property
    def requires_llm(self) -> bool:
        """Does not require LLM (FREE)."""
        return False
