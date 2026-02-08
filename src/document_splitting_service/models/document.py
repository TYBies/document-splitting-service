"""
DEPRECATED: Document models have moved to core/types.py

This module is kept for backward compatibility only.
ALL new code should import from: document_splitting_service.core.types

This module will be removed in v0.2.0
"""

# Re-export from canonical location for backward compatibility
from document_splitting_service.core.types import (
    BoundaryResult,
    Document,
    DocumentPage,
    ProcessingMetrics,
    SplitResult,
    ValidationResult,
)

__all__ = [
    "BoundaryResult",
    "Document",
    "DocumentPage",
    "ProcessingMetrics",
    "SplitResult",
    "ValidationResult",
]
