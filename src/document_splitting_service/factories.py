"""
Factories for the micro-agent pipeline.

Legacy SplittingServiceFactory/SplittingAgentBuilder are archived and replaced
by MicroAgentFactory.
"""

from __future__ import annotations

from dataclasses import dataclass

from document_splitting_service.agents import (
    BoundaryDetectionAgent,
    DocumentAssemblyAgent,
    RegisterDetectionAgent,
)
from document_splitting_service.api.dependencies import (
    get_assembly_agent,
    get_boundary_agent,
    get_register_agent,
)
from document_splitting_service.config import SplittingConfig
from document_splitting_service.providers import LLMProvider, ProviderFactory


@dataclass(frozen=True)
class MicroAgentPipeline:
    boundary_agent: BoundaryDetectionAgent
    register_agent: RegisterDetectionAgent
    assembly_agent: DocumentAssemblyAgent


class MicroAgentFactory:
    """Factory for building the micro-agent pipeline."""

    def __init__(self, config: SplittingConfig | None = None) -> None:
        self.config = config or SplittingConfig()

    def create_provider(self, provider_override: str | None = None) -> LLMProvider:
        return ProviderFactory.create_provider(self.config, provider_override)

    def create_boundary_agent(self, provider: LLMProvider | None = None) -> BoundaryDetectionAgent:
        provider = provider or self.create_provider()
        return get_boundary_agent(provider=provider, config=self.config)

    def create_register_agent(self, provider: LLMProvider | None = None) -> RegisterDetectionAgent:
        provider = provider or self.create_provider()
        return get_register_agent(provider=provider, config=self.config)

    def create_assembly_agent(self) -> DocumentAssemblyAgent:
        return get_assembly_agent(config=self.config)

    def create_pipeline(self, provider_override: str | None = None) -> MicroAgentPipeline:
        provider = self.create_provider(provider_override)
        return MicroAgentPipeline(
            boundary_agent=self.create_boundary_agent(provider),
            register_agent=self.create_register_agent(provider),
            assembly_agent=self.create_assembly_agent(),
        )


class SplittingServiceFactory:  # pragma: no cover - legacy stub
    """Legacy factory archived in favor of MicroAgentFactory."""

    def __init__(self, *args, **kwargs) -> None:
        raise RuntimeError(
            "Legacy SplittingServiceFactory is archived. "
            "Use MicroAgentFactory for micro-agent pipeline construction."
        )


class SplittingAgentBuilder:  # pragma: no cover - legacy stub
    """Legacy builder archived in favor of MicroAgentFactory."""

    def __init__(self, *args, **kwargs) -> None:
        raise RuntimeError(
            "Legacy SplittingAgentBuilder is archived. "
            "Use MicroAgentFactory for micro-agent pipeline construction."
        )
