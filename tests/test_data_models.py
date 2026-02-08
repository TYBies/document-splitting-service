"""
Tests for data models following TDD approach.
These tests are written BEFORE copying the actual models.
"""

import sys
from pathlib import Path

import pytest

from document_splitting_service.interfaces import (
    BoundaryResult,
    Document,
    DocumentPage,
    SplitResult,
)

# Add src to path for testing
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


class TestDocumentPage:
    """Test DocumentPage data transfer object."""

    def test_create_document_page_minimal(self):
        """Test creating DocumentPage with minimal data."""
        from pathlib import Path

        page = DocumentPage(page_number=1, path=Path("/tmp/page1.png"))

        assert page.page_number == 1
        assert page.path == Path("/tmp/page1.png")
        assert page.is_register is False
        assert page.ocr_text is None

    def test_create_document_page_with_image_path(self):
        """Test creating DocumentPage with image path."""
        path = Path("/tmp/page1.tiff")
        page = DocumentPage(page_number=1, path=path)

        assert page.page_number == 1
        assert page.path == path

    def test_create_document_page_with_image_data(self):
        """Test creating DocumentPage with image bytes."""
        # DocumentPage stores OCR/text, not raw image bytes in canonical model
        page = DocumentPage(page_number=2, path=Path("/tmp/page2.png"), ocr_text="Sample text")

        assert page.page_number == 2
        assert page.ocr_text == "Sample text"

    def test_document_page_immutable(self):
        """Test that DocumentPage fields are validated."""
        page = DocumentPage(page_number=1, path=Path("/tmp/p.png"))

        # Pydantic will raise on invalid assignment
        with pytest.raises(Exception):
            page.page_number = "invalid"  # Should be int


class TestBoundaryResult:
    """Test BoundaryResult data transfer object."""

    def test_create_boundary_result_detected(self):
        """Test creating BoundaryResult when boundary is detected."""
        result = BoundaryResult(
            is_boundary=True,
            confidence=0.98,
            detection_method="vision",
            reasoning="Different document structure detected",
        )

        assert result.is_boundary is True
        assert result.confidence == 0.98
        assert result.detection_method == "vision"
        assert result.reasoning == "Different document structure detected"

    def test_create_boundary_result_not_detected(self):
        """Test creating BoundaryResult when no boundary."""
        result = BoundaryResult(
            is_boundary=False,
            confidence=0.15,
            detection_method="blank_page",
        )

        assert result.is_boundary is False
        assert result.confidence == 0.15
        assert result.detection_method == "blank_page"
        assert result.reasoning == ""

    def test_boundary_result_confidence_validation(self):
        """Test that confidence is within valid range."""
        # Should accept values between 0 and 1
        result = BoundaryResult(is_boundary=True, confidence=0.5, detection_method="test")
        assert result.confidence == 0.5


class TestSplitResult:
    """Test SplitResult data transfer object."""

    def test_create_split_result_single_document(self):
        """Test SplitResult for single document."""
        # Build SplitResult using canonical types: documents are Document instances
        doc = Document(
            id="d1",
            pages=[DocumentPage(page_number=i, path=Path(f"/tmp/p{i}.png")) for i in range(1, 6)],
            confidence=0.95,
        )
        result = SplitResult(documents=[doc], average_confidence=0.95, pages_processed=5)

        assert result.pages_processed == 5
        assert result.document_count == 1
        assert result.document_count == result.document_count
        assert result.documents[0].id == "d1"

    def test_create_split_result_multiple_documents(self):
        """Test SplitResult for multiple documents."""
        d1 = Document(
            id="d1",
            pages=[DocumentPage(page_number=i, path=Path(f"/tmp/p{i}.png")) for i in [1, 2, 3]],
            confidence=0.98,
        )
        d2 = Document(
            id="d2",
            pages=[DocumentPage(page_number=i, path=Path(f"/tmp/p{i}.png")) for i in [4, 5]],
            confidence=0.92,
        )
        d3 = Document(
            id="d3",
            pages=[
                DocumentPage(page_number=i, path=Path(f"/tmp/p{i}.png")) for i in [6, 7, 8, 9, 10]
            ],
            confidence=0.96,
        )
        result = SplitResult(
            documents=[d1, d2, d3], average_confidence=(0.98 + 0.92 + 0.96) / 3, pages_processed=10
        )

        assert result.pages_processed == 10
        assert result.document_count == 3
        assert len(result.documents) == 3
        assert result.documents[0].pages[0].page_number == 1
        assert result.documents[1].pages[0].page_number == 4
        assert result.documents[2].pages[-1].page_number == 10

    def test_split_result_validation(self):
        """Test that document count matches documents list."""
        d1 = Document(
            id="d1",
            pages=[
                DocumentPage(page_number=1, path=Path("/tmp/p1.png")),
                DocumentPage(page_number=2, path=Path("/tmp/p2.png")),
            ],
            confidence=0.95,
        )
        d2 = Document(
            id="d2",
            pages=[
                DocumentPage(page_number=3, path=Path("/tmp/p3.png")),
                DocumentPage(page_number=4, path=Path("/tmp/p4.png")),
                DocumentPage(page_number=5, path=Path("/tmp/p5.png")),
            ],
            confidence=0.93,
        )
        result = SplitResult(
            documents=[d1, d2], average_confidence=(0.95 + 0.93) / 2, pages_processed=5
        )

        assert result.document_count == len(result.documents)


class TestDocument:
    """Test Document entity."""

    def test_create_empty_document(self):
        """Test creating empty Document."""
        doc = Document(confidence=0.0)

        assert doc.id is None
        assert doc.pages == []
        assert doc.metadata == {}
        assert doc.page_count == 0

    def test_create_document_with_id(self):
        """Test creating Document with ID."""
        doc = Document(
            id="doc_123", confidence=0.5, metadata={"source": "scanner", "batch": "BK0005"}
        )

        assert doc.id == "doc_123"
        assert doc.metadata["source"] == "scanner"
        assert doc.metadata["batch"] == "BK0005"

    def test_create_document_with_pages(self):
        """Test creating Document with pages."""
        pages = [
            DocumentPage(page_number=1, path=Path("/tmp/p1.png"), ocr_text="Page 1"),
            DocumentPage(page_number=2, path=Path("/tmp/p2.png"), ocr_text="Page 2"),
            DocumentPage(page_number=3, path=Path("/tmp/p3.png"), ocr_text="Page 3"),
        ]

        doc = Document(pages=pages, confidence=0.9)

        assert len(doc.pages) == 3
        assert doc.pages[0].page_number == 1
        assert doc.pages[1].ocr_text == "Page 2"
        assert doc.pages[2].page_number == 3

    def test_document_with_split_result(self):
        """Test Document with attached split result."""
        # In canonical model split results are separate from Document
        split_result = SplitResult(
            documents=[
                Document(
                    id="d1",
                    pages=[
                        DocumentPage(page_number=i, path=Path(f"/tmp/p{i}.png")) for i in [1, 2, 3]
                    ],
                    confidence=0.97,
                )
            ],
            average_confidence=0.97,
            pages_processed=3,
        )

        doc = Document(
            id="doc_456",
            pages=[
                DocumentPage(page_number=1, path=Path("/tmp/p1.png")),
                DocumentPage(page_number=2, path=Path("/tmp/p2.png")),
                DocumentPage(page_number=3, path=Path("/tmp/p3.png")),
            ],
            confidence=0.9,
        )

        assert split_result.document_count == 1
        assert split_result.documents[0].confidence == 0.97

    def test_document_serialization(self):
        """Test that Document can be serialized to dict."""
        doc = Document(
            id="test_123",
            pages=[DocumentPage(page_number=1, path=Path("/tmp/p1.png"))],
            confidence=0.5,
            metadata={"test": True},
        )

        # Pydantic models have .model_dump() method
        doc_dict = doc.model_dump()

        assert isinstance(doc_dict, dict)
        assert doc_dict["id"] == "test_123"
        assert len(doc_dict["pages"]) == 1
        assert doc_dict["metadata"]["test"] is True


class TestModelIntegration:
    """Test integration between models."""

    def test_document_workflow(self):
        """Test complete document processing workflow with models."""
        # Create a document with pages
        doc = Document(
            id="workflow_test",
            pages=[
                DocumentPage(page_number=i, path=Path(f"/tmp/p{i}.png"), ocr_text=f"Content {i}")
                for i in range(1, 11)
            ],
            confidence=1.0,
        )

        # Simulate boundary detection results
        boundary_results = [
            BoundaryResult(is_boundary=False, confidence=0.1, detection_method="vision"),
            BoundaryResult(is_boundary=False, confidence=0.2, detection_method="vision"),
            BoundaryResult(
                is_boundary=True, confidence=0.95, detection_method="vision"
            ),  # Boundary after page 3
            BoundaryResult(is_boundary=False, confidence=0.1, detection_method="vision"),
            BoundaryResult(
                is_boundary=True, confidence=0.92, detection_method="blank_page"
            ),  # Boundary after page 5
            BoundaryResult(is_boundary=False, confidence=0.15, detection_method="vision"),
            BoundaryResult(is_boundary=False, confidence=0.12, detection_method="vision"),
            BoundaryResult(is_boundary=False, confidence=0.18, detection_method="vision"),
            BoundaryResult(is_boundary=False, confidence=0.20, detection_method="vision"),
        ]

        # Create split result based on boundaries using canonical types
        d1 = Document(
            id="d1",
            pages=[DocumentPage(page_number=i, path=Path(f"/tmp/p{i}.png")) for i in [1, 2, 3]],
            confidence=0.95,
        )
        d2 = Document(
            id="d2",
            pages=[DocumentPage(page_number=i, path=Path(f"/tmp/p{i}.png")) for i in [4, 5]],
            confidence=0.92,
        )
        d3 = Document(
            id="d3",
            pages=[
                DocumentPage(page_number=i, path=Path(f"/tmp/p{i}.png")) for i in [6, 7, 8, 9, 10]
            ],
            confidence=1.0,
        )
        split = SplitResult(
            documents=[d1, d2, d3], average_confidence=(0.95 + 0.92 + 1.0) / 3, pages_processed=10
        )

        # Verify the complete workflow
        assert doc.id == "workflow_test"
        assert len(doc.pages) == 10
        assert split.document_count == 3
        assert split.documents[0].pages[0].page_number == 1
        assert split.documents[1].pages[0].page_number == 4
        assert split.documents[2].pages[-1].page_number == 10

    def test_model_json_serialization(self):
        """Test that all models can be serialized to JSON."""
        import json

        # Create instances of all models
        page = DocumentPage(page_number=1, path=Path("/tmp/p1.png"), ocr_text="Test")
        boundary = BoundaryResult(is_boundary=True, confidence=0.9, detection_method="test")
        split = SplitResult(
            documents=[
                Document(
                    id="d1",
                    pages=[DocumentPage(page_number=1, path=Path("/tmp/p1.png"))],
                    confidence=0.9,
                )
            ],
            average_confidence=0.9,
            pages_processed=1,
        )
        doc = Document(id="test", pages=[page], confidence=0.9)

        # Test JSON serialization
        page_json = json.dumps(page.model_dump())
        boundary_json = json.dumps(boundary.model_dump())
        split_json = json.dumps(split.model_dump())
        doc_json = json.dumps(doc.model_dump())

        assert isinstance(page_json, str)
        assert isinstance(boundary_json, str)
        assert isinstance(split_json, str)
        assert isinstance(doc_json, str)

        # Test JSON deserialization
        page_data = json.loads(page_json)
        assert page_data["page_number"] == 1
