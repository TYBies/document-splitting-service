"""
Vision-based register detection strategy using LLM providers.

This strategy uses LLM (Mistral/Ollama/etc) to detect separator pages.
Cost: API calls per page (expensive but accurate).
"""

import logging

from document_splitting_service.providers.base import LLMProvider
from document_splitting_service.strategies.base import RegisterDetectionStrategy, RegisterResult

logger = logging.getLogger(__name__)


class VisionRegisterStrategy(RegisterDetectionStrategy):
    """
    Detect separator pages using vision model.

    Looks for:
    - Colored paper (Trennblatt)
    - Hole punches
    - "SEPARATOR", "DIVIDER" text
    - Physical separator sheets

    Cost: API call per page (use sparingly or combine with FREE strategies)
    """

    REGISTER_DETECTION_PROMPT = """Analyze this page and determine if it is a separator/divider page (Register/Trennblatt).

Context: This is a German property management document batch (WEG - Wohnungseigentum).

Definition: A separator page (German: Register/Trennblatt) is a PURPOSE-MADE divider
inserted between document groups to signal a split. It is NOT part of any document.

Typical Register/Trennblatt indicators in German property management:
- Very minimal or no content (mostly blank)
- Single large label/title in center (e.g., property name, unit number, account name)
- May have hole punches or tab markers along edge
- Keywords: "REGISTER", "TRENNBLATT", "SEPARATOR", unit numbers (e.g., "TOP 1", "TOP 2")
- Colored or textured separator paper (different from regular white pages)
- Can be portrait OR landscape orientation
- May show account names, property names, or section titles as single-line headers

NOT a separator (examples):
- Regular document pages with multiple lines of text, paragraphs, tables
- Invoices (Rechnung), receipts (Beleg), statements with financial data
- Letters with letterhead, addresses, body text
- Forms with filled-in fields
- Cover pages (Deckblatt) that contain detailed document info
- Blank pages caused by scanning/duplex artifacts (truly empty, no markings)

Return JSON:
{
  "is_register": true/false,
  "confidence": 0.0-1.0,
  "reasoning": "Brief evidence-based explanation"
}
"""

    def __init__(self, provider: LLMProvider) -> None:
        """
        Initialize vision register strategy.

        Args:
            provider: LLM provider from Day 1's ProviderFactory
        """
        self.provider = provider

    async def detect(self, image: bytes) -> RegisterResult:
        """
        Detect if image is a separator page using vision model.

        Args:
            image: Page image bytes

        Returns:
            RegisterResult with detection outcome
        """
        try:
            # Convert image bytes to base64
            import base64

            image_b64 = base64.b64encode(image).decode("utf-8")

            # Call LLM provider's detect_register method
            is_register = await self.provider.detect_register(image_b64)

            # detect_register returns bool, so we need to create RegisterResult
            # with high confidence since provider made the determination
            return RegisterResult(
                is_register=is_register,
                confidence=0.95 if is_register else 0.05,
                reasoning=(
                    "Register/separator page detected by vision model"
                    if is_register
                    else "Regular document page (not a separator)"
                ),
                detection_method="vision",
                metadata={
                    "provider": self.provider.__class__.__name__,
                },
            )

        except Exception as e:
            logger.error(f"Vision register detection failed: {e}")
            return RegisterResult(
                is_register=False,
                confidence=0.0,
                reasoning=f"Detection failed: {e!s}",
                detection_method="vision",
                metadata={"error": str(e)},
            )

    @property
    def name(self) -> str:
        """Strategy name."""
        return "vision"

    @property
    def weight(self) -> float:
        """Strategy weight."""
        return 0.5  # 50% weight (high accuracy)

    @property
    def requires_llm(self) -> bool:
        """Requires LLM provider (costs money)."""
        return True
