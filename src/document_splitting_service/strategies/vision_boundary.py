"""
Vision-based boundary detection strategy using LLM providers.

Uses Day 1's ProviderFactory to access Mistral/Ollama/etc.
Extracted prompt template from smart-automation (99.3% accuracy).
"""

import logging
from pathlib import Path
from typing import Any

from document_splitting_service.core.types import BoundaryResult
from document_splitting_service.providers.base import LLMProvider
from document_splitting_service.strategies.base import BoundaryDetectionStrategy

logger = logging.getLogger(__name__)


class VisionBoundaryStrategy(BoundaryDetectionStrategy):
    """
    Vision-based boundary detection using LLM provider.

    This strategy uses the proven prompt template from smart-automation
    that achieved 99.3% accuracy on BK0005 test data.

    Integrates with Day 1's ProviderFactory for swappable LLM backends.
    """

    def __init__(self, provider: LLMProvider, prompt_template: str | None = None) -> None:
        """
        Initialize vision boundary strategy.

        Args:
            provider: LLM provider from Day 1's ProviderFactory
            prompt_template: Optional custom prompt (defaults to extracted template)
        """
        self.provider = provider
        self._prompt_template = prompt_template or self._load_default_prompt()

    def _load_default_prompt(self) -> str:
        """Load default boundary detection prompt template."""
        prompt_path = Path(__file__).parent.parent / "prompts" / "boundary_detection.txt"

        try:
            with open(prompt_path, encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            logger.warning(f"Prompt template not found at {prompt_path}, using fallback")
            return self._get_fallback_prompt()

    def _get_fallback_prompt(self) -> str:
        """Fallback prompt if template file not found."""
        return """Analyze these document pages and determine if there is a boundary between them.
Look for logo changes, sender changes, separator pages, and page number restarts.
Return JSON: {"is_boundary": true/false, "confidence": 0.95, "reasoning": "...", "indicators": [...]}"""

    async def detect(
        self,
        current_image: bytes,
        next_image: bytes | None,
        context: dict[str, Any] | None = None,
    ) -> BoundaryResult:
        """
        Detect document boundary using vision model.

        Args:
            current_image: Current page image bytes
            next_image: Next page image bytes (None if last page)
            context: Optional context (previous page summary, etc.)

        Returns:
            BoundaryResult with detection outcome
        """
        # If no next image, no boundary (last page)
        if next_image is None:
            return BoundaryResult(
                is_boundary=False,
                confidence=1.0,
                reasoning="Last page in sequence",
                detection_method="vision",
                metadata={"last_page": True},
            )

        # Convert image bytes to base64
        import base64

        current_image_b64 = base64.b64encode(current_image).decode("utf-8")

        # Build context dict for provider
        provider_context = context or {}
        if next_image:
            # Include next image in context for comparison
            next_image_b64 = base64.b64encode(next_image).decode("utf-8")
            provider_context["next_image_base64"] = next_image_b64

        try:
            # Call LLM provider (MistralAnnotationsProvider expects single image + context)
            # The provider handles boundary detection using document structure analysis
            result = await self.provider.analyze_document_boundary(
                current_image_b64, provider_context
            )

            # MistralAnnotationsProvider returns BoundaryResult directly
            # (not a dict like the old implementation)
            if isinstance(result, BoundaryResult):
                return result

            # Fallback: if provider returns dict (for backward compatibility)
            is_boundary = result.get("is_boundary", False)
            confidence = float(result.get("confidence", 0.0))
            reasoning = result.get("reasoning", "No reasoning provided")
            indicators = result.get("indicators", [])
            doc_type_hint = result.get("document_type_hint", "Unknown")

            return BoundaryResult(
                is_boundary=is_boundary,
                confidence=confidence,
                reasoning=reasoning,
                detection_method="vision",
                metadata={
                    "indicators": indicators,
                    "document_type_hint": doc_type_hint,
                    "provider": self.provider.__class__.__name__,
                },
            )

        except Exception as e:
            logger.error(f"Vision boundary detection failed: {e}")
            # Return low-confidence non-boundary on error (safe default)
            return BoundaryResult(
                is_boundary=False,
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
        """Strategy weight (vision is usually primary, so higher weight)."""
        return 0.7  # 70% weight in multi-strategy scenarios
