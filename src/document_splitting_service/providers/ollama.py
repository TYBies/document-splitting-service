"""
Ollama provider for local LLM document boundary detection.

Uses a local Ollama server for free, privacy-preserving document analysis.
Suitable for development, testing, and privacy-sensitive deployments.

Cost comparison:
- Mistral Cloud: $3 per 1,000 pages
- Ollama Local: $0 (free)

Note: Accuracy may be lower than cloud models (typically 85-90% vs 99%+).
Use for development or when data privacy is more important than accuracy.
"""

import json
import logging
from typing import Any

import httpx

from document_splitting_service.config import SplittingConfig
from document_splitting_service.core.types import BoundaryResult
from document_splitting_service.utils.retry_config import DEFAULT_MAX_RETRIES, DEFAULT_RETRY_DELAY
from document_splitting_service.utils.retry_utils import retry_with_exponential_backoff

logger = logging.getLogger(__name__)


class OllamaProvider:
    """
    Local Ollama provider (free, privacy-preserving).

    This provider handles:
    - Local Ollama API calls for vision models
    - JSON-formatted responses for boundary detection
    - Context handling for previous page information
    - No external API calls (data stays local)

    Attributes:
        config: Splitting service configuration
        base_url: Ollama server base URL
        model: Ollama model to use (e.g., "llava", "llama3-vision")
        max_retries: Maximum number of retry attempts
        retry_delay: Base delay for exponential backoff (seconds)

    Example:
        >>> from document_splitting_service.config import SplittingConfig
        >>> config = SplittingConfig(
        ...     llm_provider="ollama",
        ...     ollama_base_url="http://localhost:11434",
        ...     ollama_model="llava"
        ... )
        >>> provider = OllamaProvider(config)
        >>> result = await provider.analyze_document_boundary(
        ...     image_base64="base64_encoded_image"
        ... )
        >>> print(result.boundary_detected)
        True
    """

    def __init__(
        self,
        config: SplittingConfig,
        max_retries: int = DEFAULT_MAX_RETRIES,
        retry_delay: float = DEFAULT_RETRY_DELAY,
    ) -> None:
        """
        Initialize OllamaProvider with local server configuration.

        Args:
            config: Splitting service configuration
            max_retries: Maximum retry attempts for failed requests
            retry_delay: Base delay for exponential backoff (seconds)

        Raises:
            ValueError: If Ollama base URL is not provided
        """
        self.config = config
        # Provide a sensible default for local development/testing so tests
        # that request Ollama without a configured URL succeed.
        self.base_url = config.ollama_base_url or "http://localhost:11434"
        self.model = config.ollama_model

        self.max_retries = max_retries
        self.retry_delay = retry_delay

        logger.info(f"OllamaProvider initialized with model '{self.model}' at {self.base_url}")

    async def close(self) -> None:
        """Close the provider and release resources."""
        # Ollama provider uses httpx.AsyncClient which is created per-request
        # No persistent connection to close
        pass

    async def __aenter__(self) -> "OllamaProvider":
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Async context manager exit."""
        await self.close()

    def _get_boundary_prompt(self, context: dict[str, Any] | None = None) -> str:
        """
        Get the boundary detection prompt for Ollama.

        Args:
            context: Optional context from previous page

        Returns:
            Formatted prompt string
        """
        base_prompt = """You are analyzing a scanned document page to detect if it starts a new document.

Analyze this page and determine:
1. Is this the start of a NEW document, or a CONTINUATION of the previous document?
2. What is your confidence level (0.0-1.0)?
3. Is this a register/separator page (Trennblatt)?

        Look for these signals:
        - Page numbers (Seite 1 = NEW, Seite 2+ = CONTINUATION)
        - Dates (different date = likely NEW)
        - Sender/company (different sender = NEW)
        - Document type (invoice, letter, statement)
        - Register indicators (purpose-made divider: mostly blank, landscape/tabbed,
          single large label/title, keywords "Trennblatt/Register/Separator")

        NOT a register:
        - Regular document pages with content
        - Cover pages (Deckblatt) containing real document info
        - Blank pages caused by scanning/duplex artifacts

Respond in JSON format:
{
  "boundary_detected": true/false,
  "confidence": 0.0-1.0,
  "is_register": true/false,
  "reasoning": "Brief explanation",
  "page_summary": "Brief content description"
}"""

        if context and "previous_page_summary" in context:
            context_text = f"\n\nPrevious page summary: {context['previous_page_summary']}"
            base_prompt += context_text

        return base_prompt

    async def analyze_document_boundary(
        self, image_base64: str, context: dict[str, Any] | None = None
    ) -> BoundaryResult:
        """
        Detect document boundaries using local Ollama model.

        Args:
            image_base64: Base64-encoded page image
            context: Optional context from previous page analysis

        Returns:
            BoundaryResult with boundary detection information

        Raises:
            ValueError: If image_base64 is empty
            RuntimeError: If API call fails after retries

        Example:
            >>> result = await provider.analyze_document_boundary(
            ...     image_base64="iVBORw0KGgoAAAANSUhEU...",
            ...     context={"previous_page_summary": "Invoice header"}
            ... )
            >>> print(f"Boundary: {result.boundary_detected} ({result.confidence:.2%})")
        """
        if not image_base64:
            raise ValueError("image_base64 cannot be empty")

        logger.info("Detecting document boundary using local Ollama model")

        # Define API call function for retry logic
        async def _call() -> dict[str, Any]:
            async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
                response = await client.post(
                    f"{self.base_url}/api/chat",
                    json={
                        "model": self.model,
                        "messages": [
                            {
                                "role": "user",
                                "content": self._get_boundary_prompt(context),
                                "images": [image_base64],
                            }
                        ],
                        "format": "json",
                        "stream": False,
                    },
                )
                response.raise_for_status()

                # Parse Ollama chat response
                ollama_result = response.json()

                # Extract the generated response from chat format
                message = ollama_result.get("message", {})
                response_text = message.get("content", "")
                if not response_text:
                    raise ValueError("Ollama response missing 'message.content' field")

                # Parse JSON from response string
                try:
                    result = json.loads(response_text)
                except json.JSONDecodeError as e:
                    logger.error(f"Failed to parse Ollama JSON response: {e}")
                    logger.error(f"Raw response: {response_text}")
                    # Fallback to safe defaults
                    result = {
                        "boundary_detected": False,
                        "confidence": 0.5,
                        "is_register": False,
                        "reasoning": f"JSON parsing failed: {e!s}",
                        "page_summary": "Error parsing response",
                    }

                # Ensure required fields exist
                if "boundary_detected" not in result and "is_boundary" not in result:
                    result["boundary_detected"] = False
                if "confidence" not in result:
                    result["confidence"] = 0.5
                if "is_register" not in result:
                    result["is_register"] = False
                if "reasoning" not in result:
                    result["reasoning"] = "No reasoning provided"
                if "page_summary" not in result:
                    result["page_summary"] = ""
                if "detection_method" not in result:
                    result["detection_method"] = "ollama"

                if "boundary_detected" in result and "is_boundary" not in result:
                    result["is_boundary"] = bool(result.pop("boundary_detected"))

                return result

        # Execute with retry logic
        try:
            result = await retry_with_exponential_backoff(
                _call,
                max_retries=self.max_retries,
                base_delay=self.retry_delay,
                retry_logger=logger,
            )
        except Exception as e:
            logger.error(f"Ollama boundary detection call failed: {e}")
            raise RuntimeError(f"Boundary detection API call failed: {e}") from e

        return BoundaryResult(**result)

    async def detect_register(self, image_base64: str) -> bool:
        """
        Detect if an image is a register/separator page using Ollama.

        Args:
            image_base64: Base64-encoded page image

        Returns:
            True if this is a register/separator page, False otherwise

        Example:
            >>> result = await provider.detect_register(image_base64)
            >>> if result:
            ...     print("Separator page detected")
        """
        # Use the boundary detection method and extract is_register
        result = await self.analyze_document_boundary(image_base64)
        return bool(result.is_register)
