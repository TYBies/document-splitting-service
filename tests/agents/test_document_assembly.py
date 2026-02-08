"""
Tests for DocumentAssemblyAgent.
"""

import pytest

from document_splitting_service.agents.document_assembly import DocumentAssemblyAgent
from document_splitting_service.strategies.base import BoundaryResult, RegisterResult


class TestDocumentAssemblyAgentInit:
    """Tests for DocumentAssemblyAgent initialization."""

    def test_init_with_config(self, mock_config):
        """Test initialization with config."""
        agent = DocumentAssemblyAgent(config=mock_config)
        assert agent.config == mock_config

    def test_init_without_config(self):
        """Test initialization without config (uses defaults)."""
        agent = DocumentAssemblyAgent()
        assert agent.config is not None


@pytest.mark.asyncio
class TestDocumentAssemblyAgentAssemble:
    """Tests for DocumentAssemblyAgent.assemble_documents()."""

    async def test_empty_pages(self):
        """Test assembling with no pages."""
        agent = DocumentAssemblyAgent()

        result = await agent.assemble_documents(
            pages=[],
            boundary_results=[],
            register_results=[],
            batch_id="BK0005",
        )

        assert result.document_count == 0
        assert result.pages_processed == 0
        assert result.average_confidence == 0.0

    async def test_single_page_document(self, tmp_path):
        """Test assembling a single-page document."""
        agent = DocumentAssemblyAgent()

        pages = [tmp_path / "page_0.tif"]
        pages[0].touch()

        # No boundaries (N-1 = 0)
        boundary_results = []

        # Not a register
        register_results = [
            RegisterResult(
                is_register=False,
                confidence=0.95,
                reasoning="Not a register",
                detection_method="dimension",
            )
        ]

        result = await agent.assemble_documents(
            pages=pages,
            boundary_results=boundary_results,
            register_results=register_results,
            batch_id="BK0005",
        )

        assert result.document_count == 1
        assert result.pages_processed == 1
        assert len(result.documents[0].pages) == 1
        assert result.documents[0].id == "BK0005-001"

    async def test_three_pages_no_boundaries(self, tmp_path):
        """Test three pages with no boundaries (single document)."""
        agent = DocumentAssemblyAgent()

        pages = [tmp_path / f"page_{i}.tif" for i in range(3)]
        for page in pages:
            page.touch()

        # No boundaries detected
        boundary_results = [
            BoundaryResult(
                is_boundary=False,
                confidence=0.90,
                reasoning="Same letterhead",
                detection_method="vision",
            ),
            BoundaryResult(
                is_boundary=False,
                confidence=0.92,
                reasoning="Continuation",
                detection_method="vision",
            ),
        ]

        # No registers
        register_results = [
            RegisterResult(
                is_register=False, confidence=0.95, reasoning="Not register", detection_method="dim"
            )
            for _ in range(3)
        ]

        result = await agent.assemble_documents(
            pages=pages,
            boundary_results=boundary_results,
            register_results=register_results,
            batch_id="BK0005",
        )

        # All pages in one document
        assert result.document_count == 1
        assert result.pages_processed == 3
        assert len(result.documents[0].pages) == 3
        assert result.documents[0].id == "BK0005-001"

    async def test_boundary_splits_documents(self, tmp_path):
        """Test that boundary detection splits documents."""
        agent = DocumentAssemblyAgent()

        pages = [tmp_path / f"page_{i}.tif" for i in range(3)]
        for page in pages:
            page.touch()

        # Boundary after page 0 (between page 0 and page 1)
        boundary_results = [
            BoundaryResult(
                is_boundary=True,  # Split here
                confidence=0.95,
                reasoning="Logo change",
                detection_method="vision",
            ),
            BoundaryResult(
                is_boundary=False,
                confidence=0.90,
                reasoning="Same document",
                detection_method="vision",
            ),
        ]

        # No registers
        register_results = [
            RegisterResult(
                is_register=False, confidence=0.95, reasoning="Not register", detection_method="dim"
            )
            for _ in range(3)
        ]

        result = await agent.assemble_documents(
            pages=pages,
            boundary_results=boundary_results,
            register_results=register_results,
            batch_id="BK0005",
        )

        # Two documents: [page 0], [page 1, page 2]
        assert result.document_count == 2
        assert result.pages_processed == 3
        assert len(result.documents[0].pages) == 1  # Page 0
        assert len(result.documents[1].pages) == 2  # Pages 1-2
        assert result.documents[0].id == "BK0005-001"
        assert result.documents[1].id == "BK0005-002"

    async def test_register_page_creates_standalone_document(self, tmp_path):
        """Test that register pages become standalone documents."""
        agent = DocumentAssemblyAgent()

        pages = [tmp_path / f"page_{i}.tif" for i in range(4)]
        for page in pages:
            page.touch()

        # No boundaries
        boundary_results = [
            BoundaryResult(
                is_boundary=False,
                confidence=0.90,
                reasoning="No boundary",
                detection_method="vision",
            )
            for _ in range(3)
        ]

        # Page 1 is a register
        register_results = [
            RegisterResult(
                is_register=False, confidence=0.95, reasoning="Not register", detection_method="dim"
            ),
            RegisterResult(
                is_register=True,  # Register page
                confidence=0.98,
                reasoning="Separator detected",
                detection_method="dimension",
            ),
            RegisterResult(
                is_register=False, confidence=0.95, reasoning="Not register", detection_method="dim"
            ),
            RegisterResult(
                is_register=False, confidence=0.95, reasoning="Not register", detection_method="dim"
            ),
        ]

        result = await agent.assemble_documents(
            pages=pages,
            boundary_results=boundary_results,
            register_results=register_results,
            batch_id="BK0005",
        )

        # Three documents: [page 0], [page 1 register], [pages 2-3]
        assert result.document_count == 3
        assert result.pages_processed == 4

        # Document 1: page 0
        assert len(result.documents[0].pages) == 1
        assert result.documents[0].pages[0].is_register is False

        # Document 2: page 1 (register, standalone)
        assert len(result.documents[1].pages) == 1
        assert result.documents[1].pages[0].is_register is True

        # Document 3: pages 2-3
        assert len(result.documents[2].pages) == 2

    async def test_complex_assembly_scenario(self, tmp_path):
        """Test complex assembly with boundaries and registers."""
        agent = DocumentAssemblyAgent()

        # 6 pages total
        pages = [tmp_path / f"page_{i}.tif" for i in range(6)]
        for page in pages:
            page.touch()

        # Boundaries: split after page 1, no split after others
        boundary_results = [
            BoundaryResult(
                is_boundary=False, confidence=0.90, reasoning="Same", detection_method="vision"
            ),
            BoundaryResult(
                is_boundary=True,  # Split after page 1
                confidence=0.95,
                reasoning="Logo change",
                detection_method="vision",
            ),
            BoundaryResult(
                is_boundary=False, confidence=0.92, reasoning="Same", detection_method="vision"
            ),
            BoundaryResult(
                is_boundary=False, confidence=0.88, reasoning="Same", detection_method="vision"
            ),
            BoundaryResult(
                is_boundary=False, confidence=0.91, reasoning="Same", detection_method="vision"
            ),
        ]

        # Registers: page 3 is a register
        register_results = [
            RegisterResult(
                is_register=False, confidence=0.95, reasoning="Not", detection_method="dim"
            ),
            RegisterResult(
                is_register=False, confidence=0.95, reasoning="Not", detection_method="dim"
            ),
            RegisterResult(
                is_register=False, confidence=0.95, reasoning="Not", detection_method="dim"
            ),
            RegisterResult(
                is_register=True,  # Page 3 is register
                confidence=0.98,
                reasoning="Separator",
                detection_method="dimension",
            ),
            RegisterResult(
                is_register=False, confidence=0.95, reasoning="Not", detection_method="dim"
            ),
            RegisterResult(
                is_register=False, confidence=0.95, reasoning="Not", detection_method="dim"
            ),
        ]

        result = await agent.assemble_documents(
            pages=pages,
            boundary_results=boundary_results,
            register_results=register_results,
            batch_id="BK0005",
        )

        # Expected: [0,1], [2], [3 register], [4,5]
        assert result.document_count == 4
        assert result.pages_processed == 6

        # Document 1: pages 0-1
        assert len(result.documents[0].pages) == 2

        # Document 2: page 2
        assert len(result.documents[1].pages) == 1

        # Document 3: page 3 (register)
        assert len(result.documents[2].pages) == 1
        assert result.documents[2].pages[0].is_register is True

        # Document 4: pages 4-5
        assert len(result.documents[3].pages) == 2

    async def test_confidence_calculation(self, tmp_path):
        """Test average confidence calculation."""
        agent = DocumentAssemblyAgent()

        pages = [tmp_path / f"page_{i}.tif" for i in range(2)]
        for page in pages:
            page.touch()

        boundary_results = [
            BoundaryResult(
                is_boundary=False,
                confidence=0.80,  # 80% confidence
                reasoning="Same",
                detection_method="vision",
            ),
        ]

        register_results = [
            RegisterResult(
                is_register=False, confidence=0.95, reasoning="Not", detection_method="dim"
            ),
            RegisterResult(
                is_register=False, confidence=0.95, reasoning="Not", detection_method="dim"
            ),
        ]

        result = await agent.assemble_documents(
            pages=pages,
            boundary_results=boundary_results,
            register_results=register_results,
            batch_id="BK0005",
        )

        # Single document with confidence from boundary results
        assert result.document_count == 1
        # First page gets 1.0 confidence, second page gets 0.80
        # Average = (1.0 + 0.80) / 2 = 0.90
        assert result.documents[0].confidence == pytest.approx(0.90, abs=0.01)

    async def test_validation_mismatched_boundary_results(self, tmp_path):
        """Test validation when boundary results count is wrong."""
        agent = DocumentAssemblyAgent()

        pages = [tmp_path / f"page_{i}.tif" for i in range(3)]
        for page in pages:
            page.touch()

        # Wrong number of boundary results (should be 2 for 3 pages)
        boundary_results = [
            BoundaryResult(
                is_boundary=False, confidence=0.90, reasoning="Same", detection_method="vision"
            )
        ]

        register_results = [
            RegisterResult(
                is_register=False, confidence=0.95, reasoning="Not", detection_method="dim"
            )
            for _ in range(3)
        ]

        with pytest.raises(ValueError, match="Boundary results count .* must be pages count - 1"):
            await agent.assemble_documents(
                pages=pages,
                boundary_results=boundary_results,
                register_results=register_results,
                batch_id="BK0005",
            )

    async def test_validation_mismatched_register_results(self, tmp_path):
        """Test validation when register results count is wrong."""
        agent = DocumentAssemblyAgent()

        pages = [tmp_path / f"page_{i}.tif" for i in range(3)]
        for page in pages:
            page.touch()

        boundary_results = [
            BoundaryResult(
                is_boundary=False, confidence=0.90, reasoning="Same", detection_method="vision"
            )
            for _ in range(2)
        ]

        # Wrong number of register results (should be 3 for 3 pages)
        register_results = [
            RegisterResult(
                is_register=False, confidence=0.95, reasoning="Not", detection_method="dim"
            )
        ]

        with pytest.raises(ValueError, match="Register results count .* must equal pages count"):
            await agent.assemble_documents(
                pages=pages,
                boundary_results=boundary_results,
                register_results=register_results,
                batch_id="BK0005",
            )

    async def test_metadata_tracking(self, tmp_path):
        """Test that metadata is tracked correctly."""
        agent = DocumentAssemblyAgent()

        pages = [tmp_path / f"page_{i}.tif" for i in range(3)]
        for page in pages:
            page.touch()

        boundary_results = [
            BoundaryResult(
                is_boundary=True, confidence=0.95, reasoning="Split", detection_method="vision"
            ),
            BoundaryResult(
                is_boundary=False, confidence=0.90, reasoning="Same", detection_method="vision"
            ),
        ]

        register_results = [
            RegisterResult(
                is_register=False, confidence=0.95, reasoning="Not", detection_method="dim"
            ),
            RegisterResult(
                is_register=True,  # One register
                confidence=0.98,
                reasoning="Register",
                detection_method="dimension",
            ),
            RegisterResult(
                is_register=False, confidence=0.95, reasoning="Not", detection_method="dim"
            ),
        ]

        result = await agent.assemble_documents(
            pages=pages,
            boundary_results=boundary_results,
            register_results=register_results,
            batch_id="BK0005",
        )

        # Check split result metadata
        assert result.metadata["batch_id"] == "BK0005"
        assert result.metadata["boundary_count"] == 2
        assert result.metadata["register_count"] == 1

        # Check document metadata
        for doc in result.documents:
            assert doc.metadata["batch_id"] == "BK0005"
            assert "doc_number" in doc.metadata
            assert "page_count" in doc.metadata
            assert "has_register" in doc.metadata
