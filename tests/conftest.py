"""
Pytest configuration and shared fixtures for document-splitting-service tests.
"""

import io
from unittest.mock import AsyncMock

import pytest
from PIL import Image

from document_splitting_service.config import SplittingConfig
from document_splitting_service.providers.base import LLMProvider
from document_splitting_service.strategies.base import BoundaryResult, RegisterResult


@pytest.fixture
def mock_config():
    """Provide a mock SplittingConfig for testing."""
    return SplittingConfig(
        llm_provider="mistral-annotations",
        mistral_model="pixtral-large-latest",
        batch_size=10,
    )


@pytest.fixture
def mock_llm_provider():
    """Provide a mock LLM provider for testing."""
    provider = AsyncMock(spec=LLMProvider)
    provider.provider_name = "mock_provider"
    provider.model_name = "mock_model"
    return provider


@pytest.fixture
def sample_image_bytes():
    """Create a sample image as bytes (portrait orientation)."""
    # Create a simple 100x150 white image (portrait)
    img = Image.new("RGB", (100, 150), color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture
def sample_landscape_image_bytes():
    """Create a sample landscape image as bytes."""
    # Create a 200x100 white image (landscape, aspect ratio 2.0)
    img = Image.new("RGB", (200, 100), color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture
def sample_blank_image_bytes():
    """Create a blank/mostly white image as bytes."""
    # Create a 200x200 white image with minimal content
    img = Image.new("RGB", (200, 200), color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture
def sample_content_image_bytes():
    """Create an image with content as bytes."""
    # Create a 200x200 image with black content (50% filled)
    img = Image.new("RGB", (200, 200), color="white")
    # Add some black content
    pixels = img.load()
    for i in range(100):
        for j in range(100):
            pixels[i, j] = (0, 0, 0)  # Black pixels
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture
def sample_boundary_result():
    """Create a sample BoundaryResult for testing."""
    return BoundaryResult(
        is_boundary=True,
        confidence=0.95,
        reasoning="Logo change detected",
        detection_method="vision",
        metadata={"strategy": "vision"},
    )


@pytest.fixture
def sample_register_result():
    """Create a sample RegisterResult for testing."""
    return RegisterResult(
        is_register=True,
        confidence=0.90,
        reasoning="Landscape orientation detected",
        detection_method="dimension",
        metadata={"aspect_ratio": 2.0},
    )


@pytest.fixture
def sample_page_paths(tmp_path):
    """Create sample page file paths for testing."""
    pages = []
    for i in range(5):
        page = tmp_path / f"page_{i:03d}.tif"
        page.touch()  # Create empty file
        pages.append(page)
    return pages


@pytest.fixture
def mock_boundary_strategy():
    """Create a mock boundary detection strategy."""
    strategy = AsyncMock()
    strategy.name = "mock_boundary"
    strategy.weight = 1.0
    strategy.detect = AsyncMock(
        return_value=BoundaryResult(
            is_boundary=True,
            confidence=0.95,
            reasoning="Mock boundary detection",
            detection_method="mock",
        )
    )
    return strategy


@pytest.fixture
def mock_register_strategy():
    """Create a mock register detection strategy."""
    strategy = AsyncMock()
    strategy.name = "mock_register"
    strategy.weight = 1.0
    strategy.requires_llm = False
    strategy.detect = AsyncMock(
        return_value=RegisterResult(
            is_register=False,
            confidence=0.80,
            reasoning="Mock register detection",
            detection_method="mock",
        )
    )
    return strategy
