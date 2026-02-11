"""
Canonical type definitions for document splitting service.

This module is the single source of truth for all data models.
All other modules must import from here, not define their own.
"""

from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DocumentPage(BaseModel):
    """Represents a single page in a document."""

    page_number: int = Field(..., ge=0, description="Page number (0-indexed)")
    path: Path | None = Field(default=None, description="Path to page image file")
    # Backward-compatibility: some tests and internal callers pass image bytes
    # directly as `image_data`. Accept it here to avoid breaking callers.
    image_data: bytes | None = Field(default=None, description="Raw image bytes (optional)")
    is_register: bool = Field(default=False, description="True if page is a register/separator")
    ocr_text: str | None = Field(None, description="Optional extracted text")

    model_config = ConfigDict(
        arbitrary_types_allowed=True,
        frozen=True,
        json_encoders={
            Path: lambda p: str(p),
        },
    )

    def model_dump(self, *args, **kwargs):
        # Ensure dumps produce JSON-compatible primitives (apply encoders)
        return super().model_dump(*args, mode="json", **kwargs)


class Document(BaseModel):
    """Represents a complete document with multiple pages."""

    id: str | None = Field(None, description="Unique document identifier")
    pages: list[DocumentPage] = Field(default_factory=list, description="Pages in this document")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Overall confidence score (0-1)")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

    @property
    def page_count(self) -> int:
        """Return number of pages."""
        return len(self.pages)

    @property
    def has_register(self) -> bool:
        """Check if any page is a register."""
        return any(page.is_register for page in self.pages)

    def generate_filename(self, batch_id: str) -> str:
        """Generate LectorAI-compatible filename."""
        import hashlib

        if not self.id:
            raise ValueError("Document id required for filename generation")

        doc_num = self.id.split("-")[-1]
        page_paths = "".join([p.path.name if p.path else "" for p in self.pages])
        hash_value = hashlib.md5(page_paths.encode(), usedforsecurity=False).hexdigest()
        return f"{batch_id}-{doc_num}-{hash_value}.pdf"

    model_config = ConfigDict(
        arbitrary_types_allowed=True,
        json_encoders={
            Path: lambda p: str(p),
        },
    )

    def model_dump(self, *args, **kwargs):
        return super().model_dump(*args, mode="json", **kwargs)


class BoundaryResult(BaseModel):
    """Result from boundary detection between two pages."""

    is_boundary: bool = Field(..., description="True if new document detected")
    is_register: bool | None = Field(
        default=None,
        description="True if page is a register/separator (optional signal)",
    )
    confidence: float = Field(..., ge=0.0, le=1.0, description="Detection confidence (0-1)")
    reasoning: str = Field(default="", description="Human-readable explanation")
    detection_method: str = Field(
        ..., description="Strategy used (e.g., vision, dimension, blank_page)"
    )
    page_summary: str | None = Field(None, description="Brief summary of page content")
    page_number_info: dict[str, Any] | None = Field(
        None, description="Extracted page numbering info"
    )
    date_info: dict[str, Any] | None = Field(None, description="Extracted date information")
    document_type: dict[str, Any] | None = Field(None, description="Document type hints")
    evidence_signals: dict[str, list[str]] | None = Field(
        None, description="Evidence for the decision"
    )
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

    model_config = ConfigDict(frozen=True)


class RegisterResult(BaseModel):
    """Result from register/separator page detection."""

    is_register: bool = Field(..., description="True if separator page detected")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Detection confidence (0-1)")
    reasoning: str = Field(default="", description="Human-readable explanation")
    detection_method: str = Field(
        ..., description="Strategy used (vision, dimension, barcode, etc.)"
    )
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

    model_config = ConfigDict(frozen=True)


class SplitResult(BaseModel):
    """Result from document splitting operation."""

    documents: list[Document] = Field(default_factory=list, description="Split documents")
    average_confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="Average confidence")
    pages_processed: int = Field(default=0, ge=0, description="Number of pages processed")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

    @property
    def document_count(self) -> int:
        """Return number of documents."""
        return len(self.documents)

    model_config = ConfigDict(
        arbitrary_types_allowed=True,
        json_encoders={
            Path: lambda p: str(p),
        },
    )

    def model_dump(self, *args, **kwargs):
        return super().model_dump(*args, mode="json", **kwargs)


class ValidationResult(BaseModel):
    """Result from file validation."""

    is_valid: bool = Field(..., description="True if file is valid")
    error_message: str | None = Field(None, description="Error if invalid")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Validation metadata")


class ProcessingMetrics(BaseModel):
    """Performance metrics for processing."""

    pages_processed: int = Field(default=0, ge=0)
    documents_created: int = Field(default=0, ge=0)
    average_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    processing_time_ms: int = Field(default=0, ge=0)
    api_calls: int = Field(default=0, ge=0)
    errors: int = Field(default=0, ge=0)

    model_config = ConfigDict(extra="allow")
