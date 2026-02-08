"""
DocumentAssemblyAgent - Micro-agent for assembling pages into documents.

Single Responsibility: Group pages into documents based on boundary/register detection.
"""

import logging
from pathlib import Path

from document_splitting_service.config import SplittingConfig
from document_splitting_service.models import Document, DocumentPage, SplitResult
from document_splitting_service.strategies.base import BoundaryResult, RegisterResult

logger = logging.getLogger(__name__)


class DocumentAssemblyAgent:
    """
    Micro-agent for assembling pages into documents.

    Takes boundary and register detection results and groups pages
    into logical documents following the assembly logic from smart-automation.

    Assembly Logic:
    1. Start with first page as Document 1
    2. For each subsequent page:
       - If boundary detected → Start new document
       - If register detected → Standalone document
       - Otherwise → Add to current document
    3. Assign metadata (batch_id, confidence)
    4. Generate document IDs

    Example:
        >>> from document_splitting_service.config import SplittingConfig
        >>> from pathlib import Path
        >>>
        >>> # Create agent
        >>> config = SplittingConfig()
        >>> agent = DocumentAssemblyAgent(config)
        >>>
        >>> # Assemble documents
        >>> result = await agent.assemble_documents(
        ...     pages=[Path("page1.tif"), Path("page2.tif")],
        ...     boundary_results=[boundary1, boundary2],
        ...     register_results=[register1, register2],
        ...     batch_id="BK0005"
        ... )
        >>> print(f"Created {result.document_count} documents from {result.pages_processed} pages")
    """

    def __init__(self, config: SplittingConfig | None = None) -> None:
        """
        Initialize document assembly agent.

        Args:
            config: Optional splitting configuration
        """
        self.config = config or SplittingConfig()
        logger.info("DocumentAssemblyAgent initialized")

    async def assemble_documents(
        self,
        pages: list[Path],
        boundary_results: list[BoundaryResult],
        register_results: list[RegisterResult],
        batch_id: str,
    ) -> SplitResult:
        """
        Assemble pages into documents based on boundary and register detection.

        Args:
            pages: List of page file paths (in order)
            boundary_results: Boundary detection results (one per page pair)
            register_results: Register detection results (one per page)
            batch_id: Batch identifier (e.g., "BK0005")

        Returns:
            SplitResult containing assembled documents

        Raises:
            ValueError: If input lists have inconsistent lengths

        Example:
            >>> result = await agent.assemble_documents(
            ...     pages=[Path("p1.tif"), Path("p2.tif"), Path("p3.tif")],
            ...     boundary_results=[boundary1, boundary2],  # N-1 boundaries
            ...     register_results=[reg1, reg2, reg3],      # N registers
            ...     batch_id="BK0005"
            ... )
        """
        if not pages:
            logger.warning("No pages provided for assembly")
            return SplitResult(
                documents=[],
                average_confidence=0.0,
                pages_processed=0,
                metadata={"batch_id": batch_id},
            )

        # Validate input lengths
        if len(boundary_results) != len(pages) - 1:
            raise ValueError(
                f"Boundary results count ({len(boundary_results)}) must be "
                f"pages count - 1 ({len(pages) - 1})"
            )
        if len(register_results) != len(pages):
            raise ValueError(
                f"Register results count ({len(register_results)}) must equal "
                f"pages count ({len(pages)})"
            )

        logger.info(
            f"Assembling {len(pages)} pages with {len(boundary_results)} boundaries "
            f"and {len(register_results)} register results"
        )

        # Assemble documents using extracted logic
        documents = self._assemble_documents_impl(
            pages, boundary_results, register_results, batch_id
        )

        # Calculate statistics
        avg_confidence = (
            sum(doc.confidence for doc in documents) / len(documents) if documents else 0.0
        )

        logger.info(
            f"Assembly complete: {len(documents)} documents created, "
            f"avg confidence: {avg_confidence:.2%}"
        )

        return SplitResult(
            documents=documents,
            average_confidence=avg_confidence,
            pages_processed=len(pages),
            metadata={
                "batch_id": batch_id,
                "boundary_count": len(boundary_results),
                "register_count": sum(1 for r in register_results if r.is_register),
            },
        )

    def _assemble_documents_impl(
        self,
        pages: list[Path],
        boundary_results: list[BoundaryResult],
        register_results: list[RegisterResult],
        batch_id: str,
    ) -> list[Document]:
        """
        Core assembly logic extracted from smart-automation.

        Logic:
        1. Start with first page as Document 1
        2. For each subsequent page:
           - If boundary detected → Start new document
           - If register detected → Standalone document
           - Otherwise → Add to current document
        3. Assign metadata and IDs

        Args:
            pages: List of page paths
            boundary_results: Boundary detection results (N-1)
            register_results: Register detection results (N)
            batch_id: Batch identifier

        Returns:
            List of assembled documents
        """
        documents: list[Document] = []
        current_doc_pages: list[DocumentPage] = []
        current_doc_confidences: list[float] = []

        for i, page_path in enumerate(pages):
            # Create DocumentPage
            doc_page = DocumentPage(
                page_number=i,
                path=page_path,
                is_register=register_results[i].is_register,
            )

            # Decision logic:
            # 1. If this is the first page, start first document
            if i == 0:
                if doc_page.is_register:
                    documents.append(
                        self._create_document(
                            [doc_page],
                            [register_results[i].confidence],
                            batch_id,
                            len(documents) + 1,
                        )
                    )
                    current_doc_pages = []
                    current_doc_confidences = []
                    continue

                current_doc_pages.append(doc_page)
                current_doc_confidences.append(1.0)  # First page always confident
                continue

            # 2. Check if boundary detected (from previous page to this page)
            boundary_result = boundary_results[i - 1]
            boundary_detected = boundary_result.is_boundary

            # 3. Check if current page is a register (standalone)
            is_register = register_results[i].is_register

            # Decision tree:
            if is_register:
                # Register pages are standalone documents
                # Finish current document first
                if current_doc_pages:
                    documents.append(
                        self._create_document(
                            current_doc_pages,
                            current_doc_confidences,
                            batch_id,
                            len(documents) + 1,
                        )
                    )
                    current_doc_pages = []
                    current_doc_confidences = []

                # Add register as standalone document
                documents.append(
                    self._create_document(
                        [doc_page],
                        [register_results[i].confidence],
                        batch_id,
                        len(documents) + 1,
                    )
                )

            elif boundary_detected:
                # Boundary detected → Start new document
                # Finish current document
                if current_doc_pages:
                    documents.append(
                        self._create_document(
                            current_doc_pages,
                            current_doc_confidences,
                            batch_id,
                            len(documents) + 1,
                        )
                    )

                # Start new document with this page
                current_doc_pages = [doc_page]
                current_doc_confidences = [boundary_result.confidence]

            else:
                # No boundary, not a register → Continue current document
                current_doc_pages.append(doc_page)
                current_doc_confidences.append(
                    boundary_result.confidence
                )  # Confidence of NOT being a boundary

        # Add final document if exists
        if current_doc_pages:
            documents.append(
                self._create_document(
                    current_doc_pages,
                    current_doc_confidences,
                    batch_id,
                    len(documents) + 1,
                )
            )

        logger.debug(f"Assembly complete: {len(documents)} documents from {len(pages)} pages")

        return documents

    def _create_document(
        self,
        pages: list[DocumentPage],
        confidences: list[float],
        batch_id: str,
        doc_number: int,
    ) -> Document:
        """
        Create a Document from pages and confidences.

        Args:
            pages: List of pages in this document
            confidences: Confidence scores for each page
            batch_id: Batch identifier
            doc_number: Sequential document number (1-indexed)

        Returns:
            Document instance
        """
        # Calculate average confidence
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

        # Generate document ID (format: BATCH-DOC_NUM)
        doc_id = f"{batch_id}-{doc_number:03d}"

        # Create document
        doc = Document(
            id=doc_id,
            pages=pages,
            confidence=avg_confidence,
            metadata={
                "batch_id": batch_id,
                "doc_number": doc_number,
                "page_count": len(pages),
                "has_register": any(p.is_register for p in pages),
            },
        )

        logger.debug(
            f"Created document {doc_id}: {len(pages)} pages, " f"confidence {avg_confidence:.2%}"
        )

        return doc
