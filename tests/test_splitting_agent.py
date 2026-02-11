"""
Tests for splitting agent core logic following TDD approach.
"""

import pytest

pytest.skip(
    "Legacy SplittingAgent archived; use micro-agent pipeline tests", allow_module_level=True
)
import sys
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import numpy as np

# Add src to path for testing
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from document_splitting_service.factories import SplittingAgentBuilder, SplittingServiceFactory
from document_splitting_service.interfaces import (
    BoundaryResult,
    Document,
    DocumentPage,
    IDetectionStrategy,
    IDocumentProcessor,
    IMetricsCollector,
    IOCRClient,
    IVisionClient,
)


@pytest.fixture
def mock_vision_client():
    """Create mock vision client."""
    client = Mock(spec=IVisionClient)
    client.analyze_image = AsyncMock(return_value={"result": "test"})
    client.detect_boundary = AsyncMock(
        return_value=BoundaryResult(
            is_boundary=False, confidence=0.1, detection_method="vision", reasoning="Same document"
        )
    )
    return client


@pytest.fixture
def mock_ocr_client():
    """Create mock OCR client."""
    client = Mock(spec=IOCRClient)
    client.extract_text = AsyncMock(return_value="Sample text")
    client.extract_with_layout = AsyncMock(return_value={"text": "Sample text", "layout": []})
    return client


@pytest.fixture
def mock_document_processor():
    """Create mock document processor."""
    processor = Mock(spec=IDocumentProcessor)

    # Create sample document with pages
    sample_doc = Document(
        id="test_doc",
        pages=[
            DocumentPage(page_number=i, image_data=b"fake_image")
            for i in range(1, 6)  # 5 pages
        ],
    )

    processor.load_document = AsyncMock(return_value=sample_doc)
    processor.preprocess_pages = AsyncMock(return_value=sample_doc)
    processor.extract_page_images = AsyncMock(
        return_value=[np.zeros((100, 100, 3)) for _ in range(5)]
    )
    return processor


@pytest.fixture
def mock_metrics_collector():
    """Create mock metrics collector."""
    collector = Mock(spec=IMetricsCollector)
    collector.record_split_accuracy = Mock()
    collector.record_processing_time = Mock()
    collector.record_detection_confidence = Mock()
    collector.get_metrics_summary = Mock(return_value={"accuracy": 0.99, "avg_time": 2.5})
    return collector


@pytest.fixture
def mock_detection_strategy():
    """Create mock detection strategy."""
    strategy = Mock(spec=IDetectionStrategy)
    strategy.detect = AsyncMock(
        return_value=BoundaryResult(
            is_boundary=False,
            confidence=0.2,
            detection_method="mock_strategy",
            reasoning="Test reasoning",
        )
    )
    strategy.strategy_name = "mock_strategy"
    strategy.priority = 10
    return strategy


class TestSplittingAgent:
    """Test SplittingAgent implementation."""

    @pytest.mark.asyncio
    async def test_create_agent_with_factory(
        self, mock_vision_client, mock_ocr_client, mock_document_processor, mock_metrics_collector
    ):
        """Test creating agent using factory."""
        factory = SplittingServiceFactory()

        # Mock the factory's creation methods
        factory.create_vision_client = Mock(return_value=mock_vision_client)
        factory.create_ocr_client = Mock(return_value=mock_ocr_client)
        factory.create_document_processor = Mock(return_value=mock_document_processor)
        factory.create_metrics_collector = Mock(return_value=mock_metrics_collector)

        agent = factory.create_splitting_agent(confidence_threshold=0.90)

        assert agent is not None
        assert hasattr(agent, "split_document")
        assert hasattr(agent, "add_strategy")

    @pytest.mark.asyncio
    async def test_create_agent_with_builder(
        self, mock_vision_client, mock_ocr_client, mock_metrics_collector
    ):
        """Test creating agent using builder pattern."""
        builder = SplittingAgentBuilder()

        agent = (
            builder.with_vision_client(mock_vision_client)
            .with_ocr_client(mock_ocr_client)
            .with_metrics_collector(mock_metrics_collector)
            .with_confidence_threshold(0.85)
            .build()
        )

        assert agent is not None
        agent.set_confidence_threshold(0.85)

    @pytest.mark.asyncio
    async def test_split_single_document(
        self, mock_vision_client, mock_document_processor, mock_metrics_collector
    ):
        """Test splitting a single document (no boundaries detected)."""
        # Configure mock to return no boundaries
        mock_vision_client.detect_boundary = AsyncMock(
            return_value=BoundaryResult(
                is_boundary=False,
                confidence=0.1,
                detection_method="vision",
                reasoning="Same document throughout",
            )
        )

        # Create agent manually
        from document_splitting_service.agents.splitting_agent import SplittingAgent

        agent = SplittingAgent(
            vision_client=mock_vision_client,
            ocr_client=None,
            document_processor=mock_document_processor,
            metrics_collector=mock_metrics_collector,
            confidence_threshold=0.95,
        )

        # Split document
        result = await agent.split_document(Path("/fake/path.tiff"))

        # Verify results
        assert result.document_count == 1
        assert result.total_pages == 5
        assert result.documents == [[1, 2, 3, 4, 5]]
        assert len(result.confidence_scores) == 1
        assert result.processing_time > 0

    @pytest.mark.asyncio
    async def test_split_multiple_documents(
        self, mock_vision_client, mock_document_processor, mock_metrics_collector
    ):
        """Test splitting into multiple documents."""
        # Configure mock to return boundaries at specific pages
        call_count = 0

        async def boundary_detection(current_img, next_img):
            nonlocal call_count
            call_count += 1
            # Boundaries after page 2 and page 4
            if call_count in [2, 4]:
                return BoundaryResult(
                    is_boundary=True,
                    confidence=0.96,
                    detection_method="vision",
                    reasoning="New document detected",
                )
            return BoundaryResult(
                is_boundary=False,
                confidence=0.15,
                detection_method="vision",
                reasoning="Same document",
            )

        mock_vision_client.detect_boundary = boundary_detection

        from document_splitting_service.agents.splitting_agent import SplittingAgent

        agent = SplittingAgent(
            vision_client=mock_vision_client,
            ocr_client=None,
            document_processor=mock_document_processor,
            metrics_collector=mock_metrics_collector,
            confidence_threshold=0.95,
        )

        result = await agent.split_document(Path("/fake/path.tiff"))

        # Should have 3 documents: [1,2], [3,4], [5]
        assert result.document_count == 3
        assert result.total_pages == 5
        assert result.documents == [[1, 2], [3, 4], [5]]
        assert len(result.confidence_scores) == 3

    @pytest.mark.asyncio
    async def test_add_detection_strategy(
        self,
        mock_vision_client,
        mock_document_processor,
        mock_detection_strategy,
        mock_metrics_collector,
    ):
        """Test adding custom detection strategies."""
        from document_splitting_service.agents.splitting_agent import SplittingAgent

        agent = SplittingAgent(
            vision_client=mock_vision_client,
            ocr_client=None,
            document_processor=mock_document_processor,
            metrics_collector=mock_metrics_collector,
        )

        # Add custom strategy
        agent.add_strategy(mock_detection_strategy)

        # Split document - should use the added strategy
        result = await agent.split_document(Path("/fake/path.tiff"))

        # Verify strategy was called
        assert mock_detection_strategy.detect.called

    @pytest.mark.asyncio
    async def test_confidence_threshold(
        self, mock_vision_client, mock_document_processor, mock_metrics_collector
    ):
        """Test that confidence threshold affects boundary detection."""
        # Return boundary with confidence just below threshold
        mock_vision_client.detect_boundary = AsyncMock(
            return_value=BoundaryResult(
                is_boundary=True,
                confidence=0.89,  # Below 0.90 threshold
                detection_method="vision",
                reasoning="Possible boundary",
            )
        )

        from document_splitting_service.agents.splitting_agent import SplittingAgent

        agent = SplittingAgent(
            vision_client=mock_vision_client,
            ocr_client=None,
            document_processor=mock_document_processor,
            metrics_collector=mock_metrics_collector,
            confidence_threshold=0.90,
        )

        result = await agent.split_document(Path("/fake/path.tiff"))

        # Should not split due to confidence below threshold
        assert result.document_count == 1
        assert result.documents == [[1, 2, 3, 4, 5]]

    @pytest.mark.asyncio
    async def test_split_with_ground_truth(
        self, mock_vision_client, mock_document_processor, mock_metrics_collector
    ):
        """Test splitting with ground truth comparison."""
        # Configure perfect detection matching ground truth
        call_count = 0

        async def perfect_detection(current_img, next_img):
            nonlocal call_count
            call_count += 1
            # Boundaries after page 3 and page 5 (matching ground truth)
            if call_count in [3, 5]:
                return BoundaryResult(is_boundary=True, confidence=0.98, detection_method="vision")
            return BoundaryResult(is_boundary=False, confidence=0.1, detection_method="vision")

        mock_vision_client.detect_boundary = perfect_detection

        # Need 7 pages for this test
        mock_document_processor.load_document = AsyncMock(
            return_value=Document(pages=[DocumentPage(page_number=i) for i in range(1, 8)])
        )

        from document_splitting_service.agents.splitting_agent import SplittingAgent

        agent = SplittingAgent(
            vision_client=mock_vision_client,
            ocr_client=None,
            document_processor=mock_document_processor,
            metrics_collector=mock_metrics_collector,
        )

        ground_truth = [[1, 2, 3], [4, 5], [6, 7]]
        result, accuracy = await agent.split_with_ground_truth(
            Path("/fake/path.tiff"), ground_truth
        )

        # Should match ground truth perfectly
        assert accuracy == 1.0  # 100% accuracy
        assert result.documents == ground_truth
        assert result.document_count == 3

    @pytest.mark.asyncio
    async def test_metrics_collection(
        self, mock_vision_client, mock_document_processor, mock_metrics_collector
    ):
        """Test that metrics are properly collected."""
        from document_splitting_service.agents.splitting_agent import SplittingAgent

        agent = SplittingAgent(
            vision_client=mock_vision_client,
            ocr_client=None,
            document_processor=mock_document_processor,
            metrics_collector=mock_metrics_collector,
        )

        await agent.split_document(Path("/fake/path.tiff"))

        # Verify metrics were recorded
        assert mock_metrics_collector.record_processing_time.called
        assert mock_metrics_collector.record_detection_confidence.called

    @pytest.mark.asyncio
    async def test_error_handling(
        self, mock_vision_client, mock_document_processor, mock_metrics_collector
    ):
        """Test error handling in splitting agent."""
        # Configure processor to fail
        mock_document_processor.load_document = AsyncMock(
            side_effect=Exception("Failed to load document")
        )

        from document_splitting_service.agents.splitting_agent import SplittingAgent

        agent = SplittingAgent(
            vision_client=mock_vision_client,
            ocr_client=None,
            document_processor=mock_document_processor,
            metrics_collector=mock_metrics_collector,
        )

        # Should raise or handle error gracefully
        with pytest.raises(Exception) as exc:
            await agent.split_document(Path("/fake/path.tiff"))

        assert "Failed to load document" in str(exc.value)
