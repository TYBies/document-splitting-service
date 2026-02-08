"""
Base strategy interfaces for document processing.

Following Strategy Pattern (SOLID: Open/Closed Principle).
Each strategy can be swapped without modifying agent code.
"""

from abc import ABC, abstractmethod
from typing import Any

# Import canonical types from core
from document_splitting_service.core.types import BoundaryResult, RegisterResult


class BoundaryDetectionStrategy(ABC):
    """
    Strategy interface for detecting document boundaries.

    Implementations:
    - VisionBoundaryStrategy: Uses LLM provider for vision-based detection
    - HeaderFooterStrategy: Detects header/footer changes (future)
    - FontChangeStrategy: Detects typography changes (future)

    Strategy Pattern Benefits:
    - Open/Closed: Add new strategies without modifying agents
    - Single Responsibility: Each strategy focuses on one detection method
    - Testability: Strategies can be tested in isolation
    """

    @abstractmethod
    async def detect(
        self,
        current_image: bytes,
        next_image: bytes | None,
        context: dict[str, Any] | None = None,
    ) -> BoundaryResult:
        """
        Detect if there's a document boundary between two images.

        Args:
            current_image: Current page image (bytes)
            next_image: Next page image (bytes), None if current is last
            context: Optional context (previous page summary, batch info, etc.)

        Returns:
            BoundaryResult with detection outcome

        Example:
            >>> strategy = VisionBoundaryStrategy(provider)
            >>> result = await strategy.detect(img1, img2)
            >>> if result.is_boundary:
            ...     print(f"Boundary detected: {result.reasoning}")
        """
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """
        Strategy name for logging and metrics.

        Returns:
            Human-readable strategy name (e.g., "vision", "header-footer")
        """
        pass

    @property
    def weight(self) -> float:
        """
        Strategy weight for weighted combination (default: 1.0).

        Override to customize strategy importance in multi-strategy scenarios.

        Returns:
            Weight value (0.0 to 1.0)
        """
        return 1.0


class RegisterDetectionStrategy(ABC):
    """
    Strategy interface for detecting register/separator pages.

    Implementations:
    - VisionRegisterStrategy: Uses LLM provider (expensive but accurate)
    - DimensionRegisterStrategy: Uses aspect ratio (FREE - no LLM)
    - BlankPageRegisterStrategy: Uses pixel density (FREE - no LLM)
    - BarcodeRegisterStrategy: Uses QR code scanning (FREE - no LLM)
    - KeywordRegisterStrategy: Uses text matching (optional LLM)

    Cost Optimization:
    - FREE strategies don't use LLM providers
    - Combine FREE + LLM strategies for best accuracy/cost ratio
    - Configure via .env which strategies to enable
    """

    @abstractmethod
    async def detect(self, image: bytes) -> RegisterResult:
        """
        Detect if image is a register/separator page.

        Args:
            image: Page image (bytes)

        Returns:
            RegisterResult with detection outcome

        Example:
            >>> strategy = DimensionRegisterStrategy(threshold=1.5)
            >>> result = await strategy.detect(image_bytes)
            >>> if result.is_register:
            ...     print(f"Register detected: {result.reasoning}")
        """
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """
        Strategy name for logging and metrics.

        Returns:
            Human-readable strategy name (e.g., "dimension", "barcode")
        """
        pass

    @property
    def weight(self) -> float:
        """
        Strategy weight for weighted combination (default: 1.0).

        Override to customize strategy importance in multi-strategy scenarios.
        Example: Vision strategy might have weight=0.6, dimension=0.2, etc.

        Returns:
            Weight value (0.0 to 1.0)
        """
        return 1.0

    @property
    def requires_llm(self) -> bool:
        """
        Whether strategy requires LLM provider (affects cost).

        Returns:
            True if strategy needs LLM, False for FREE strategies

        Example:
            >>> vision_strategy.requires_llm
            True
            >>> dimension_strategy.requires_llm
            False
        """
        return False  # Default: FREE (no LLM)
