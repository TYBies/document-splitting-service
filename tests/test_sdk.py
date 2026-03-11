"""Tests for the SDK facade (DocumentSplitter)."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from document_splitting_service.core.types import RegisterResult, BoundaryResult
from document_splitting_service.sdk import (
    BoundaryDetectionOutput,
    DocumentSplitter,
    RegisterDetectionOutput,
)


@pytest.fixture
def mock_config():
    """Minimal config that doesn't require env vars."""
    with patch("document_splitting_service.sdk.SplittingConfig") as mock_cls:
        config = MagicMock()
        mock_cls.return_value = config
        yield config


@pytest.fixture
def mock_register_result_positive():
    return RegisterResult(
        is_register=True,
        confidence=0.90,
        reasoning="Detected register",
        detection_method="definitive_dimension_edge_holes",
        metadata={"register_type": "Unknown"},
    )


@pytest.fixture
def mock_register_result_negative():
    return RegisterResult(
        is_register=False,
        confidence=0.10,
        reasoning="Content page",
        detection_method="weighted_combination",
        metadata={},
    )


@pytest.fixture
def mock_boundary_result_positive():
    return BoundaryResult(
        is_boundary=True,
        confidence=0.85,
        reasoning="New document",
        detection_method="vision",
    )


@pytest.fixture
def mock_boundary_result_negative():
    return BoundaryResult(
        is_boundary=False,
        confidence=0.15,
        reasoning="Same document",
        detection_method="vision",
    )


class TestDocumentSplitter:
    """Tests for DocumentSplitter facade."""

    def test_init_default(self, mock_config):
        """Should create splitter with default config."""
        splitter = DocumentSplitter()
        assert splitter.config is not None

    def test_init_with_config(self):
        """Should accept a pre-built config."""
        config = MagicMock()
        splitter = DocumentSplitter(config=config)
        assert splitter.config is config

    def test_pipeline_lazy_init(self, mock_config):
        """Pipeline should be created on first access."""
        with patch("document_splitting_service.sdk.MicroAgentFactory") as mock_factory_cls:
            mock_pipeline = MagicMock()
            mock_factory_cls.return_value.create_pipeline.return_value = mock_pipeline

            splitter = DocumentSplitter()
            assert splitter._pipeline is None

            pipeline = splitter.pipeline
            assert pipeline is mock_pipeline
            mock_factory_cls.return_value.create_pipeline.assert_called_once()

            # Second access should reuse
            pipeline2 = splitter.pipeline
            assert pipeline2 is mock_pipeline
            assert mock_factory_cls.return_value.create_pipeline.call_count == 1


class TestDetectRegisters:
    """Tests for detect_registers method."""

    async def test_empty_input(self, mock_config):
        """Should return empty result for no images."""
        splitter = DocumentSplitter()
        result = await splitter.detect_registers([])
        assert result.pages_processed == 0
        assert result.registers_detected == 0
        assert result.registers == []

    async def test_detects_registers(
        self, mock_config, mock_register_result_positive, mock_register_result_negative
    ):
        """Should detect registers from image list."""
        with patch("document_splitting_service.sdk.MicroAgentFactory") as mock_factory_cls:
            mock_agent = AsyncMock()
            mock_agent.detect_register.side_effect = [
                mock_register_result_negative,  # page 0
                mock_register_result_positive,  # page 1 = register
                mock_register_result_negative,  # page 2
            ]

            mock_pipeline = MagicMock()
            mock_pipeline.register_agent = mock_agent
            mock_factory_cls.return_value.create_pipeline.return_value = mock_pipeline

            splitter = DocumentSplitter()
            result = await splitter.detect_registers(
                [b"img0", b"img1", b"img2"],
                filenames=["page_0.tif", "page_1.tif", "page_2.tif"],
            )

            assert result.pages_processed == 3
            assert result.registers_detected == 1
            assert result.registers[0]["page_number"] == "0001"
            assert result.registers[0]["filename"] == "page_1.tif"
            assert result.registers[0]["confidence"] == 0.90

    async def test_excludes_deckblatt(self, mock_config, mock_register_result_positive):
        """Should exclude page 0000 (Deckblatt) by default."""
        with patch("document_splitting_service.sdk.MicroAgentFactory") as mock_factory_cls:
            mock_agent = AsyncMock()
            mock_agent.detect_register.return_value = mock_register_result_positive

            mock_pipeline = MagicMock()
            mock_pipeline.register_agent = mock_agent
            mock_factory_cls.return_value.create_pipeline.return_value = mock_pipeline

            splitter = DocumentSplitter()
            result = await splitter.detect_registers([b"img0"])

            # Page 0000 should be excluded
            assert result.registers_detected == 0

    async def test_includes_deckblatt_when_disabled(
        self, mock_config, mock_register_result_positive
    ):
        """Should include page 0000 when exclude_deckblatt=False."""
        with patch("document_splitting_service.sdk.MicroAgentFactory") as mock_factory_cls:
            mock_agent = AsyncMock()
            mock_agent.detect_register.return_value = mock_register_result_positive

            mock_pipeline = MagicMock()
            mock_pipeline.register_agent = mock_agent
            mock_factory_cls.return_value.create_pipeline.return_value = mock_pipeline

            splitter = DocumentSplitter()
            result = await splitter.detect_registers([b"img0"], exclude_deckblatt=False)

            assert result.registers_detected == 1

    async def test_handles_detection_errors(self, mock_config):
        """Should handle exceptions from detection gracefully."""
        with patch("document_splitting_service.sdk.MicroAgentFactory") as mock_factory_cls:
            mock_agent = AsyncMock()
            mock_agent.detect_register.side_effect = RuntimeError("OCR failed")

            mock_pipeline = MagicMock()
            mock_pipeline.register_agent = mock_agent
            mock_factory_cls.return_value.create_pipeline.return_value = mock_pipeline

            splitter = DocumentSplitter()
            result = await splitter.detect_registers([b"img0"])

            assert result.pages_processed == 1
            assert result.registers_detected == 0
            assert result.page_results[0].detection_method == "error"


class TestDetectBoundaries:
    """Tests for detect_boundaries method."""

    async def test_single_page(self, mock_config):
        """Should return empty for single page (no pairs)."""
        splitter = DocumentSplitter()
        result = await splitter.detect_boundaries([b"img0"])
        assert result.pages_processed == 1
        assert result.boundaries == []

    async def test_detects_boundaries(
        self,
        mock_config,
        mock_boundary_result_positive,
        mock_boundary_result_negative,
    ):
        """Should detect boundaries between page pairs."""
        with patch("document_splitting_service.sdk.MicroAgentFactory") as mock_factory_cls:
            mock_agent = AsyncMock()
            mock_agent.detect_boundary.side_effect = [
                mock_boundary_result_negative,  # pages 0-1: same doc
                mock_boundary_result_positive,  # pages 1-2: boundary
                mock_boundary_result_negative,  # pages 2-3: same doc
            ]

            mock_pipeline = MagicMock()
            mock_pipeline.boundary_agent = mock_agent
            mock_factory_cls.return_value.create_pipeline.return_value = mock_pipeline

            splitter = DocumentSplitter()
            result = await splitter.detect_boundaries([b"img0", b"img1", b"img2", b"img3"])

            assert result.pages_processed == 4
            assert result.boundaries == [2]  # boundary after page 1 (index 2)


class TestDetectRegisterSingle:
    """Tests for detect_register_single method."""

    async def test_single_detection(self, mock_config, mock_register_result_positive):
        """Should detect register on a single page."""
        with patch("document_splitting_service.sdk.MicroAgentFactory") as mock_factory_cls:
            mock_agent = AsyncMock()
            mock_agent.detect_register.return_value = mock_register_result_positive

            mock_pipeline = MagicMock()
            mock_pipeline.register_agent = mock_agent
            mock_factory_cls.return_value.create_pipeline.return_value = mock_pipeline

            splitter = DocumentSplitter()
            result = await splitter.detect_register_single(b"img")

            assert result.is_register is True
            assert result.confidence == 0.90


class TestLoadImages:
    """Tests for load_images_from_directory."""

    def test_nonexistent_directory(self):
        """Should raise FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            DocumentSplitter.load_images_from_directory("/nonexistent/path")

    def test_load_from_directory(self, tmp_path):
        """Should load and sort image files."""
        # Create test files
        (tmp_path / "page_002.tif").write_bytes(b"img2")
        (tmp_path / "page_001.tif").write_bytes(b"img1")
        (tmp_path / "page_003.tif").write_bytes(b"img3")

        images, filenames = DocumentSplitter.load_images_from_directory(tmp_path)

        assert len(images) == 3
        assert filenames == ["page_001.tif", "page_002.tif", "page_003.tif"]
        assert images[0] == b"img1"


class TestRegisterDetectionOutput:
    """Tests for RegisterDetectionOutput."""

    def test_register_page_numbers(self):
        """Should return page numbers of detected registers."""
        output = RegisterDetectionOutput(
            page_results=[],
            registers=[
                {
                    "page_number": "0005",
                    "filename": "f",
                    "confidence": 0.9,
                    "detection_method": "x",
                    "register_type": "Unknown",
                },
                {
                    "page_number": "0010",
                    "filename": "f",
                    "confidence": 0.8,
                    "detection_method": "x",
                    "register_type": "Unknown",
                },
            ],
            pages_processed=20,
            registers_detected=2,
            processing_time_ms=100,
        )
        assert output.register_page_numbers == ["0005", "0010"]
