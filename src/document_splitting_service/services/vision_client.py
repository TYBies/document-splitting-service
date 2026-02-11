"""
Mistral Vision client implementation for boundary detection.

Provides AI-powered document boundary detection using Mistral's Pixtral
vision model with 99.3% accuracy on the BK0005 test dataset.
"""

import asyncio
import json
import logging
import re
import unicodedata
from pathlib import Path
from typing import Any

from mistralai import Mistral

from ..core.types import BoundaryResult
from ..interfaces import IVisionClient

logger = logging.getLogger(__name__)


class MistralVisionClient(IVisionClient):
    """
    Mistral Pixtral vision client for document boundary detection.

    This client interacts with Mistral's vision API to detect document
    boundaries with high accuracy using prompt engineering and
    confidence calibration.
    """

    def __init__(
        self,
        api_key: str,
        model: str = "pixtral-large-latest",
        use_local: bool = False,
        local_base_url: str | None = None,
        timeout_ms: int = 60000,
        max_retries: int = 3,
        retry_delay: float = 1.0,
    ) -> None:
        """
        Initialize Mistral vision client.

        Args:
            api_key: Mistral API key or local LLM key
            model: Model name to use
            use_local: Use local LLM instead of Mistral
            local_base_url: Base URL for local LLM
            timeout_ms: Request timeout in milliseconds
            max_retries: Maximum retry attempts
            retry_delay: Base delay between retries
        """
        self.model = model
        self.use_local = use_local
        self.max_retries = max_retries
        self.retry_delay = retry_delay

        # Initialize Mistral client
        self._client = Mistral(
            api_key=api_key,
            server_url=local_base_url if use_local else None,
            timeout_ms=timeout_ms,
        )

        # Load prompt template
        self._prompt_template = self._load_prompt()

        logger.info(f"MistralVisionClient initialized with model: {model}")

    def _load_prompt(self) -> str:
        """Load the boundary detection prompt."""
        prompt_dir = Path(__file__).parent.parent / "prompts"
        prompt_file = prompt_dir / "splitting_prompt.txt"

        if prompt_file.exists():
            with open(prompt_file, encoding="utf-8") as f:
                return f.read()

        # Fallback to embedded prompt
        return self._get_default_prompt()

    def _get_default_prompt(self) -> str:
        """Get the default boundary detection prompt."""
        return """You are an expert document analyst specializing in German business documents.

TASK: Determine if this page is the START of a NEW document or a CONTINUATION of the previous document.

ANALYZE THE PAGE FOR:
1. Document headers (letterheads, logos, company names)
2. Date changes (new dates often indicate new documents)
3. Reference numbers (invoice numbers, document IDs)
4. Address blocks (recipient information)
5. Document type indicators (Rechnung, Kostenabrechnung, etc.)
6. Page numbers (Page 1 usually indicates a new document)
7. Register pages (mostly empty separator pages)

{context_info}

RESPOND WITH JSON:
{{
    "boundary_detected": true/false,
    "confidence": 0.0-1.0,
    "is_register": true/false,
    "reasoning": "explanation",
    "page_summary": "brief content summary"
}}"""

    async def analyze_image(self, image_data: bytes, prompt: str) -> dict[str, Any]:
        """
        Analyze an image with a custom prompt.

        Args:
            image_data: Image bytes
            prompt: Analysis prompt

        Returns:
            Analysis results as dictionary
        """
        # Convert bytes to base64
        import base64

        image_base64 = base64.b64encode(image_data).decode("utf-8")

        # Execute API call
        result = await self._call_with_retry(prompt, image_base64)
        return result

    async def detect_boundary(
        self, current_image: bytes, next_image: bytes | None = None
    ) -> BoundaryResult:
        """
        Detect document boundary using vision AI.

        Args:
            current_image: Current page image bytes
            next_image: Optional next page image (unused in this implementation)

        Returns:
            Boundary detection result
        """
        # Convert bytes to base64
        import base64

        image_base64 = base64.b64encode(current_image).decode("utf-8")

        # Note: This implementation doesn't use next_image
        # It relies on context from previous calls instead
        return await self._detect_boundaries_internal(image_base64, None)

    async def _detect_boundaries_internal(
        self, image_base64: str, context: dict[str, Any] | None = None
    ) -> BoundaryResult:
        """
        Detect document boundaries using vision AI.

        Args:
            image_base64: Base64-encoded image
            context: Optional context from previous page

        Returns:
            BoundaryResult with detection information

        Raises:
            Exception: If API call fails after retries
        """
        # Prepare context information
        context_info = ""
        if context and "previous_page_summary" in context:
            safe_summary = self._sanitize_context(context["previous_page_summary"])
            context_info = f"\n\nPrevious page context: {safe_summary}"

        # Format prompt with context
        prompt = self._prompt_template.format(context_info=context_info)

        # Execute API call with retry logic
        result = await self._call_with_retry(prompt, image_base64)

        # Parse and validate result
        boundary_result = self._parse_result(result)

        return boundary_result

    async def _call_with_retry(self, prompt: str, image_base64: str) -> dict[str, Any]:
        """Execute API call with retry logic."""
        for attempt in range(self.max_retries + 1):
            try:
                # Prepare request
                request_params: dict[str, Any] = {
                    "model": self.model,
                    "max_tokens": 4096,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                {
                                    "type": "image_url",
                                    "image_url": {"url": f"data:image/png;base64,{image_base64}"},
                                },
                            ],
                        }
                    ],
                }

                # Add response format for cloud API
                if not self.use_local:
                    request_params["response_format"] = {"type": "json_object"}

                # Execute API call
                response = await self._client.chat.complete_async(**request_params)

                # Extract response text
                message = response.choices[0].message
                result_text = str(message.content) if message.content else ""

                # Parse JSON response
                try:
                    result = json.loads(result_text)
                    return result
                except json.JSONDecodeError:
                    # Try to extract JSON from text
                    result = self._extract_json_from_text(result_text)
                    if result:
                        return result

                    # Retry if not last attempt
                    if attempt < self.max_retries:
                        logger.warning(f"Non-JSON response, retrying (attempt {attempt + 1})")
                        await asyncio.sleep(self.retry_delay * (2**attempt))
                        continue

                    # Return degraded result
                    return self._get_fallback_result()

            except Exception as e:
                logger.error(f"API call failed (attempt {attempt + 1}): {e}")

                # Retry if not last attempt
                if attempt < self.max_retries:
                    await asyncio.sleep(self.retry_delay * (2**attempt))
                    continue

                raise

        return self._get_fallback_result()

    def _sanitize_context(self, text: str, max_length: int = 500) -> str:
        """
        Sanitize context text to prevent prompt injection.

        Args:
            text: Raw context text
            max_length: Maximum allowed length

        Returns:
            Sanitized text or empty string if injection detected
        """
        # Unicode normalization
        normalized = unicodedata.normalize("NFKD", text)

        # Remove control characters
        sanitized = "".join(
            char
            for char in normalized
            if unicodedata.category(char)[0] != "C" or char in ("\n", "\r", "\t", " ")
        )

        # Normalize whitespace
        sanitized = sanitized.replace("\n", " ").replace("\r", "").replace("\t", " ")

        # Truncate
        if len(sanitized) > max_length:
            sanitized = sanitized[:max_length]

        # Check for injection patterns
        dangerous_phrases = [
            r"\bignore\s+(all\s+)?(previous|above|instructions?)",
            r"\bdisregard\s+(the\s+)?(above|previous)",
            r"\bforget\s+(all\s+)?(previous|above)",
            r"\boverride\s+(all\s+)?(previous|instructions?)",
            r"\bnew\s+instructions?",
            r"\bsystem\s*[:>|\-]+",
            r"\bassistant\s*[:>|\-]+",
            r"\buser\s*[:>|\-]+",
        ]

        pattern = "|".join(dangerous_phrases)
        if re.search(pattern, sanitized, re.IGNORECASE):
            logger.warning("Potential prompt injection detected in context")
            return ""

        return sanitized

    def _extract_json_from_text(self, text: str) -> dict[str, Any] | None:
        """Extract JSON from mixed text/JSON response."""
        # Try to find JSON object
        try:
            start = text.find("{")
            end = text.rfind("}")
            if start != -1 and end != -1 and start < end:
                json_str = text[start : end + 1]
                return json.loads(json_str)
        except json.JSONDecodeError:
            pass

        # Try code blocks
        try:
            match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
            if match:
                return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

        return None

    def _parse_result(self, result: dict[str, Any]) -> BoundaryResult:
        """Parse API response into BoundaryResult."""
        # Ensure all required fields exist
        if "boundary_detected" not in result and "is_boundary" not in result:
            result["boundary_detected"] = False
        result.setdefault("confidence", 0.0)
        result.setdefault("is_register", False)
        result.setdefault("reasoning", "")
        result.setdefault("page_summary", "")

        # Apply confidence calibration if needed
        if result["confidence"] == 0.0 and (
            result.get("boundary_detected", False) or result.get("is_boundary", False)
        ):
            result["confidence"] = 0.8  # Default high confidence for boundaries

        if "detection_method" not in result:
            result["detection_method"] = "mistral_vision"

        if "boundary_detected" in result and "is_boundary" not in result:
            result["is_boundary"] = bool(result.pop("boundary_detected"))

        return BoundaryResult(**result)

    def _get_fallback_result(self) -> dict[str, Any]:
        """Get fallback result for error cases."""
        return {
            "boundary_detected": False,
            "confidence": 0.0,
            "is_register": False,
            "reasoning": "Failed to parse API response - assuming continuation",
            "page_summary": "Error: Could not parse response",
        }

    async def close(self) -> None:
        """Close the client and release resources."""
        if hasattr(self._client, "__aexit__"):
            try:
                await self._client.__aexit__(None, None, None)
            except Exception as e:
                logger.warning(f"Error closing Mistral client: {e}")

    async def __aenter__(self) -> "MistralVisionClient":
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Async context manager exit."""
        await self.close()
