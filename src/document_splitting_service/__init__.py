"""
Document Splitting Service - High-accuracy document boundary detection.

This package provides both library and microservice interfaces for splitting
multi-page documents with 99%+ accuracy using multi-strategy detection.
"""

__version__ = "0.1.0"

# Export canonical types from core module (single source of truth)
# Export custom exceptions
from .core.errors import (
    ConfigurationError,
    FilesystemError,
    ProcessingError,
    ProviderError,
    SplittingServiceException,
)
from .core.types import (
    BoundaryResult,
    Document,
    DocumentPage,
    ProcessingMetrics,
    RegisterResult,
    SplitResult,
    ValidationResult,
)
from .factories import MicroAgentFactory, MicroAgentPipeline, SplittingServiceFactory
from .sdk import DocumentSplitter, RegisterDetectionOutput, BoundaryDetectionOutput

# Export interfaces and factories
from .interfaces import (
    IDetectionStrategy,
    IDocumentProcessor,
    IOCRClient,
    ISplittingAgent,
    IVisionClient,
)

__all__ = [
    # Version
    "__version__",
    # Types (canonical location)
    "DocumentPage",
    "Document",
    "BoundaryResult",
    "RegisterResult",
    "SplitResult",
    "ValidationResult",
    "ProcessingMetrics",
    # Errors
    "SplittingServiceException",
    "ConfigurationError",
    "ProcessingError",
    "FilesystemError",
    "ProviderError",
    # Interfaces
    "ISplittingAgent",
    "IDetectionStrategy",
    "IDocumentProcessor",
    "IVisionClient",
    "IOCRClient",
    # Factories
    "MicroAgentFactory",
    "MicroAgentPipeline",
    "SplittingServiceFactory",
    # SDK facade
    "DocumentSplitter",
    "RegisterDetectionOutput",
    "BoundaryDetectionOutput",
]
