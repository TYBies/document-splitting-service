"""Base LLM provider protocol for swappable AI backends."""

from typing import Any, Protocol

from document_splitting_service.core.types import BoundaryResult


class LLMProvider(Protocol):
    """
    Swappable LLM provider interface for document analysis.

    Implementations may call cloud (Mistral/OpenAI) or local (Ollama/LM Studio)
    backends. Results must align with core.types.BoundaryResult.
    """

    async def analyze_document_boundary(
        self,
        image_base64: str,
        context: dict[str, Any] | None = None,
    ) -> BoundaryResult:
        """
        Analyze if an image starts a NEW document or continues the previous one.

        Returns:
            BoundaryResult with:
            - is_boundary: bool
            - confidence: float (0.0-1.0)
            - reasoning: str
            - optional metadata fields
        """
        ...

    async def detect_register(
        self,
        image_base64: str,
    ) -> bool:
        """
        Detect if an image is a register/separator page.

        Returns:
            True if separator page, False otherwise
        """
        ...

    async def close(self) -> None:
        """Release any underlying resources (HTTP clients, sessions, etc.)."""
        ...
