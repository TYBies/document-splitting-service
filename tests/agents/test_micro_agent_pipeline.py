"""Tests for micro-agent pipeline and configuration behavior."""

from pathlib import Path

import pytest

from document_splitting_service.agents import (
    BoundaryDetectionAgent,
    DocumentAssemblyAgent,
    RegisterDetectionAgent,
)
from document_splitting_service.api.dependencies import (
    get_boundary_agent,
    get_register_agent,
)
from document_splitting_service.config import SplittingConfig
from document_splitting_service.core.types import BoundaryResult, RegisterResult
from document_splitting_service.factories import MicroAgentFactory


class DummyProvider:
    async def analyze_document_boundary(self, image_base64: str, context=None):
        return BoundaryResult(
            is_boundary=False,
            confidence=0.0,
            reasoning="dummy",
            detection_method="dummy",
            page_summary="",
        )

    async def detect_register(self, image_base64: str) -> bool:
        return False

    async def close(self) -> None:
        return None


def test_micro_agent_factory_creates_pipeline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    config = SplittingConfig()

    factory = MicroAgentFactory(config=config)
    pipeline = factory.create_pipeline()

    assert isinstance(pipeline.boundary_agent, BoundaryDetectionAgent)
    assert isinstance(pipeline.register_agent, RegisterDetectionAgent)
    assert isinstance(pipeline.assembly_agent, DocumentAssemblyAgent)


@pytest.mark.asyncio
async def test_disabled_agents_return_noop(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AGENT_BOUNDARY_DETECTION_ENABLED", "false")
    monkeypatch.setenv("AGENT_REGISTER_DETECTION_ENABLED", "false")

    config = SplittingConfig()
    provider = DummyProvider()

    boundary_agent = get_boundary_agent(provider=provider, config=config)
    register_agent = get_register_agent(provider=provider, config=config)

    boundary_result = await boundary_agent.detect_boundary(b"a", b"b")
    register_result = await register_agent.detect_register(b"a")

    assert boundary_result.is_boundary is False
    assert boundary_result.detection_method == "noop"
    assert register_result.is_register is False
    assert register_result.detection_method == "noop"


@pytest.mark.asyncio
async def test_assembly_first_page_register_is_standalone() -> None:
    config = SplittingConfig()
    agent = DocumentAssemblyAgent(config)

    pages = [Path("/tmp/p1.tif"), Path("/tmp/p2.tif")]
    boundary_results = [
        BoundaryResult(
            is_boundary=False,
            confidence=0.2,
            reasoning="no boundary",
            detection_method="test",
        )
    ]
    register_results = [
        RegisterResult(
            is_register=True,
            confidence=0.9,
            reasoning="register",
            detection_method="test",
        ),
        RegisterResult(
            is_register=False,
            confidence=0.1,
            reasoning="not register",
            detection_method="test",
        ),
    ]

    result = await agent.assemble_documents(
        pages=pages,
        boundary_results=boundary_results,
        register_results=register_results,
        batch_id="BK0001",
    )

    assert result.document_count == 2
    assert result.documents[0].page_count == 1
    assert result.documents[1].page_count == 1
