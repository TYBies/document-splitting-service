"""Core types, exceptions, and constants for document splitting service."""

from .errors import (
    ConfigurationError,
    FilesystemError,
    ProcessingError,
    ProviderError,
    SplittingServiceException,
)
from .types import (
    BoundaryResult,
    Document,
    DocumentPage,
    ProcessingMetrics,
    RegisterResult,
    SplitResult,
    ValidationResult,
)

__all__ = [
    # Types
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
]
