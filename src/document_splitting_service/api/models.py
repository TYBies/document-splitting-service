"""
API request/response models for document-splitting-service.

Pydantic models for FastAPI endpoints.
"""

from typing import Any

from pydantic import BaseModel, Field


class SplitRequest(BaseModel):
    """
    Request to split documents.

    Attributes:
        batch_id: Unique batch identifier
        input_path: Path to input directory (relative to filesystem base)
        pattern: Optional glob pattern for filtering files (e.g., "*.tif")
        filesystem_type: Optional override for filesystem type
    """

    batch_id: str = Field(..., description="Unique batch identifier", min_length=1)
    input_path: str = Field(..., description="Input directory path", min_length=1)
    pattern: str | None = Field(default="*.tif", description="Glob pattern for files")
    filesystem_type: str | None = Field(
        default=None, description="Override filesystem type (local, webdav)"
    )


class DocumentInfo(BaseModel):
    """
    Information about a split document.

    Attributes:
        id: Document identifier
        page_count: Number of pages
        confidence: Splitting confidence
        has_register: True if document contains register pages
        pages: List of page file names
    """

    id: str = Field(..., description="Document identifier")
    page_count: int = Field(..., ge=1, description="Number of pages")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Splitting confidence")
    has_register: bool = Field(default=False, description="Contains register pages")
    pages: list[str] = Field(default_factory=list, description="Page file names")


class RegisterInfo(BaseModel):
    """
    Information about a detected register/separator page.
    """

    page_number: str = Field(..., description="Page number extracted from filename")
    filename: str = Field(..., description="Register page filename")
    register_type: str = Field(..., description="Type of register (Landscape, Wide portrait)")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Detection confidence")
    notes: str = Field(default="", description="Text extracted from register by vision model")


class RegisterSplitResponse(BaseModel):
    """
    Response for register detection in a batch.
    """

    batch_id: str = Field(..., description="Batch identifier")
    total_pages_processed: int = Field(..., ge=0, description="Total pages processed")
    total_registers: int = Field(..., ge=0, description="Total registers detected")
    registers: list[RegisterInfo] = Field(default_factory=list, description="Detected registers")


class SplitResponse(BaseModel):
    """
    Response from split operation.

    Attributes:
        batch_id: Batch identifier
        document_count: Number of documents created
        pages_processed: Total pages processed
        average_confidence: Average splitting confidence
        documents: List of document information
        processing_time_ms: Processing time in milliseconds
        metadata: Additional processing metadata
    """

    batch_id: str = Field(..., description="Batch identifier")
    document_count: int = Field(..., ge=0, description="Documents created")
    pages_processed: int = Field(..., ge=0, description="Pages processed")
    average_confidence: float = Field(..., ge=0.0, le=1.0, description="Average confidence")
    documents: list[DocumentInfo] = Field(default_factory=list, description="Document information")
    processing_time_ms: int = Field(..., ge=0, description="Processing time (ms)")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class HealthResponse(BaseModel):
    """
    Health check response.

    Attributes:
        status: Service status
        version: Service version
        providers: Available LLM providers
        filesystem: Configured filesystem type
    """

    status: str = Field(..., description="Service status")
    version: str = Field(..., description="Service version")
    providers: dict[str, bool] = Field(default_factory=dict, description="Available providers")
    filesystem: str = Field(..., description="Configured filesystem")


class ErrorResponse(BaseModel):
    """
    Error response.

    Attributes:
        error: Error type
        message: Error message
        details: Optional error details
    """

    error: str = Field(..., description="Error type")
    message: str = Field(..., description="Error message")
    details: dict[str, Any] | None = Field(default=None, description="Error details")
