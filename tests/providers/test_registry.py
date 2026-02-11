"""Tests for provider registry pattern."""

import pytest

from document_splitting_service.config import SplittingConfig
from document_splitting_service.providers import (
    OllamaProvider,
    ProviderFactory,
)


class MockProvider:
    """Mock provider for testing registration."""

    def __init__(
        self, config: SplittingConfig, max_retries: int = 3, retry_delay: float = 1.0
    ) -> None:
        self.config = config
        self.max_retries = max_retries
        self.retry_delay = retry_delay

    async def analyze_document_boundary(self, image_base64: str, context=None):
        """Mock implementation."""
        pass

    async def detect_register(self, image_base64: str):
        """Mock implementation."""
        return False

    async def close(self):
        """Mock implementation."""
        pass


class TestProviderRegistry:
    """Test provider registry pattern functionality."""

    def test_register_new_provider(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test registering a new provider at runtime."""
        # Register a mock provider
        ProviderFactory.register("mock-provider", MockProvider)

        # Verify it's in the registry
        assert "mock-provider" in ProviderFactory.get_supported_providers()

        # Verify we can create it
        monkeypatch.setenv("LLM_PROVIDER", "mock-provider")
        config = SplittingConfig()

        provider = ProviderFactory.create_provider(config)
        assert isinstance(provider, MockProvider)

        # Cleanup: unregister
        del ProviderFactory._registry["mock-provider"]

    def test_register_overwrites_existing(self) -> None:
        """Test that registering with same name overwrites."""
        original_class = ProviderFactory._registry.get("ollama")

        # Register mock with same name
        ProviderFactory.register("ollama", MockProvider)

        # Verify it was overwritten
        assert ProviderFactory._registry["ollama"] == MockProvider

        # Restore original
        if original_class is not None:
            ProviderFactory.register("ollama", original_class)

    def test_registry_case_insensitive(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that provider names are case-insensitive."""
        monkeypatch.setenv("LLM_PROVIDER", "OLLAMA")  # Uppercase
        monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434")

        config = SplittingConfig()

        # Should still work despite uppercase
        provider = ProviderFactory.create_provider(config)
        assert isinstance(provider, OllamaProvider)

    def test_get_supported_providers_returns_sorted_list(self) -> None:
        """Test that supported providers are returned in sorted order."""
        providers = ProviderFactory.get_supported_providers()

        # Should be sorted alphabetically
        assert providers == sorted(providers)
        assert providers[0] == "mistral-annotations"

    def test_error_message_shows_available_providers(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that error message lists available providers."""
        monkeypatch.setenv("LLM_PROVIDER", "nonexistent")

        config = SplittingConfig()

        with pytest.raises(ValueError) as exc_info:
            ProviderFactory.create_provider(config)

        error_message = str(exc_info.value)
        assert "Unknown provider 'nonexistent'" in error_message
        assert "Available providers:" in error_message
        assert "mistral-annotations" in error_message
        assert "ollama" in error_message

    def test_registry_persists_between_calls(self) -> None:
        """Test that registry persists between factory calls."""
        providers_first = ProviderFactory.get_supported_providers()
        providers_second = ProviderFactory.get_supported_providers()

        # Should be identical
        assert providers_first == providers_second

    def test_is_provider_available_checks_registry_first(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Test that is_provider_available checks registry before config."""
        monkeypatch.setenv("OPENAI_API_KEY", "test_key")

        config = SplittingConfig()

        # OpenAI not registered, so should return False even with API key
        assert not ProviderFactory.is_provider_available("openai", config)

        # Ollama is registered, so should check config
        assert ProviderFactory.is_provider_available("ollama", config)
