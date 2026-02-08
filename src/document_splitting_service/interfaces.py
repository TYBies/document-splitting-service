"""
Interface definitions following SOLID principles.
Interface Segregation Principle: Small, focused interfaces.
Dependency Inversion Principle: Depend on abstractions, not concretions.

IMPORTANT:
- Type definitions moved to core/types.py (canonical).
- Legacy monolithic interfaces remain for compatibility but the codebase
  now defaults to micro-agents (BoundaryDetectionAgent, RegisterDetectionAgent,
  DocumentAssemblyAgent).
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Generic, Protocol, TypeVar

import numpy as np

# Import canonical types
from .core.types import BoundaryResult, Document, DocumentPage, SplitResult

# ============== Core Interfaces ==============


class IDetectionStrategy(Protocol):
    """
    Strategy interface for boundary detection (Strategy Pattern).
    Single Responsibility: Detect document boundaries using a specific method.
    """

    @abstractmethod
    async def detect(
        self, current_page: DocumentPage, next_page: DocumentPage | None
    ) -> BoundaryResult:
        """
        Detect if there's a boundary between current and next page.

        Args:
            current_page: The current page to analyze
            next_page: The next page (None if current is last)

        Returns:
            BoundaryResult with detection outcome
        """
        pass

    @property
    @abstractmethod
    def strategy_name(self) -> str:
        """Return the name of this detection strategy."""
        pass

    @property
    @abstractmethod
    def priority(self) -> int:
        """Return priority for chain of responsibility (lower = higher priority)."""
        pass


class IVisionClient(Protocol):
    """
    Interface for vision AI services (Adapter Pattern).
    Single Responsibility: Provide vision AI capabilities.
    """

    @abstractmethod
    async def analyze_image(self, image_data: bytes, prompt: str) -> dict[str, Any]:
        """
        Analyze an image with a prompt.

        Args:
            image_data: Image bytes
            prompt: Analysis prompt

        Returns:
            Analysis results
        """
        pass

    @abstractmethod
    async def detect_boundary(
        self, current_image: bytes, next_image: bytes | None
    ) -> BoundaryResult:
        """
        Detect document boundary using vision AI.

        Args:
            current_image: Current page image
            next_image: Next page image (None if last)

        Returns:
            Boundary detection result
        """
        pass


class IOCRClient(Protocol):
    """
    Interface for OCR services (Adapter Pattern).
    Single Responsibility: Extract text from images.
    """

    @abstractmethod
    async def extract_text(self, image_data: bytes) -> str:
        """
        Extract text from image.

        Args:
            image_data: Image bytes

        Returns:
            Extracted text
        """
        pass

    @abstractmethod
    async def extract_with_layout(self, image_data: bytes) -> dict[str, Any]:
        """
        Extract text with layout information.

        Args:
            image_data: Image bytes

        Returns:
            Text and layout information
        """
        pass


class IDocumentProcessor(Protocol):
    """
    Interface for document preprocessing (Template Method Pattern).
    Single Responsibility: Process raw documents into standardized format.
    """

    @abstractmethod
    async def load_document(self, file_path: Path) -> Document:
        """
        Load a document from file.

        Args:
            file_path: Path to document file

        Returns:
            Loaded Document
        """
        pass

    @abstractmethod
    async def preprocess_pages(self, document: Document) -> Document:
        """
        Preprocess document pages (resize, enhance, etc).

        Args:
            document: Document to preprocess

        Returns:
            Preprocessed Document
        """
        pass

    @abstractmethod
    async def extract_page_images(self, file_path: Path) -> list[np.ndarray]:
        """
        Extract images from multi-page document.

        Args:
            file_path: Path to document

        Returns:
            List of page images as numpy arrays
        """
        pass


class ISplittingAgent(Protocol):
    """
    Main interface for document splitting (Facade Pattern).
    Single Responsibility: Orchestrate document splitting process.
    """

    @abstractmethod
    async def split_document(self, file_path: Path) -> SplitResult:
        """
        Split a multi-page document into individual documents.

        Args:
            file_path: Path to input document

        Returns:
            Split result with document boundaries
        """
        pass

    @abstractmethod
    async def split_with_ground_truth(
        self, file_path: Path, ground_truth: list[list[int]]
    ) -> tuple[SplitResult, float]:
        """
        Split document and compare with ground truth.

        Args:
            file_path: Path to input document
            ground_truth: Expected document boundaries

        Returns:
            Tuple of (split result, accuracy score)
        """
        pass

    @abstractmethod
    def add_strategy(self, strategy: IDetectionStrategy) -> None:
        """
        Add a detection strategy to the agent.

        Args:
            strategy: Detection strategy to add
        """
        pass

    @abstractmethod
    def set_confidence_threshold(self, threshold: float) -> None:
        """
        Set minimum confidence threshold for boundaries.

        Args:
            threshold: Confidence threshold (0-1)
        """
        pass


class IStrategyRegistry(Protocol):
    """
    Registry for managing detection strategies (Registry Pattern).
    Single Responsibility: Manage available detection strategies.
    """

    @abstractmethod
    def register(self, strategy: IDetectionStrategy) -> None:
        """Register a detection strategy."""
        pass

    @abstractmethod
    def get_strategy(self, name: str) -> IDetectionStrategy | None:
        """Get strategy by name."""
        pass

    @abstractmethod
    def get_all_strategies(self) -> list[IDetectionStrategy]:
        """Get all registered strategies sorted by priority."""
        pass

    @abstractmethod
    def unregister(self, name: str) -> None:
        """Remove a strategy from registry."""
        pass


class ICircuitBreaker(Protocol):
    """
    Circuit breaker for fault tolerance (Circuit Breaker Pattern).
    Single Responsibility: Prevent cascading failures.
    """

    @abstractmethod
    async def call(self, func, *args, **kwargs):
        """Execute function with circuit breaker protection."""
        pass

    @abstractmethod
    def is_open(self) -> bool:
        """Check if circuit is open (failing)."""
        pass

    @abstractmethod
    def reset(self) -> None:
        """Reset circuit breaker state."""
        pass


class IRetryPolicy(Protocol):
    """
    Retry policy interface (Strategy Pattern for retries).
    Single Responsibility: Define retry behavior.
    """

    @abstractmethod
    async def execute(self, func, *args, **kwargs):
        """Execute function with retry policy."""
        pass

    @abstractmethod
    def get_max_attempts(self) -> int:
        """Get maximum retry attempts."""
        pass


class IMetricsCollector(Protocol):
    """
    Interface for collecting performance metrics (Observer Pattern).
    Single Responsibility: Collect and report metrics.
    """

    @abstractmethod
    def record_split_accuracy(self, accuracy: float) -> None:
        """Record splitting accuracy."""
        pass

    @abstractmethod
    def record_processing_time(self, time_seconds: float) -> None:
        """Record processing time."""
        pass

    @abstractmethod
    def record_detection_confidence(self, strategy: str, confidence: float) -> None:
        """Record detection confidence by strategy."""
        pass

    @abstractmethod
    def get_metrics_summary(self) -> dict[str, Any]:
        """Get summary of collected metrics."""
        pass


class IConfigurationProvider(Protocol):
    """
    Configuration provider interface (Repository Pattern).
    Single Responsibility: Provide configuration settings.
    """

    @abstractmethod
    def get_vision_config(self) -> dict[str, Any]:
        """Get vision client configuration."""
        pass

    @abstractmethod
    def get_ocr_config(self) -> dict[str, Any]:
        """Get OCR client configuration."""
        pass

    @abstractmethod
    def get_splitting_config(self) -> dict[str, Any]:
        """Get splitting agent configuration."""
        pass

    @abstractmethod
    def get_strategy_config(self, strategy_name: str) -> dict[str, Any]:
        """Get configuration for specific strategy."""
        pass


# ============== Additional Core Interfaces ==============

# Type variables for generic agent
TInput = TypeVar("TInput")
TOutput = TypeVar("TOutput")


class IAgent(ABC, Generic[TInput, TOutput]):
    """
    Base agent interface following Template Method pattern.
    Generic type parameters for input and output.
    """

    @abstractmethod
    async def execute(self, input_data: TInput) -> TOutput:
        """
        Execute the agent's main task.

        Args:
            input_data: Input data for processing

        Returns:
            Processing result
        """
        pass


class IImageProcessor(Protocol):
    """
    Interface for image processing operations.
    Single Responsibility: Handle image operations.
    """

    @abstractmethod
    async def load_as_base64(self, image_path: Path) -> str:
        """
        Load image as base64-encoded string.

        Args:
            image_path: Path to image file

        Returns:
            Base64-encoded image
        """
        pass

    @abstractmethod
    async def get_dimensions(self, image_path: Path) -> tuple[int, int]:
        """
        Get image dimensions.

        Args:
            image_path: Path to image file

        Returns:
            Tuple of (width, height)
        """
        pass

    @abstractmethod
    async def is_blank(self, image_path: Path) -> bool:
        """
        Check if image is mostly blank.

        Args:
            image_path: Path to image file

        Returns:
            True if image is blank
        """
        pass

    @abstractmethod
    async def extract_text(self, image_path: Path) -> str | None:
        """
        Extract text from image using OCR.

        Args:
            image_path: Path to image file

        Returns:
            Extracted text or None
        """
        pass


class IBoundaryDetectionStrategy(Protocol):
    """
    Interface for boundary detection strategies.
    Single Responsibility: Detect document boundaries.
    """

    @abstractmethod
    async def detect(
        self, current_page: Path, context: dict[str, Any] | None = None
    ) -> BoundaryResult:
        """
        Detect if current page is a document boundary.

        Args:
            current_page: Path to current page
            context: Optional context from previous pages

        Returns:
            Boundary detection result
        """
        pass


class IDocumentAssemblyStrategy(Protocol):
    """
    Interface for document assembly strategies.
    Single Responsibility: Assemble pages into documents.
    """

    @abstractmethod
    async def assemble(
        self, pages: list[Path], boundary_results: list[BoundaryResult]
    ) -> list[Document]:
        """
        Assemble pages into documents based on boundaries.

        Args:
            pages: List of page paths
            boundary_results: Boundary detection results

        Returns:
            List of assembled documents
        """
        pass
