"""Tests for provider factory."""

import pytest

from document_splitting_service.config import SplittingConfig
from document_splitting_service.providers import (
    MistralAnnotationsProvider,
    OllamaProvider,
    ProviderFactory,
)


class TestProviderFactory:
    """Test provider factory creation and configuration."""

    def test_create_mistral_annotations_provider(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test creating Mistral Annotations provider."""
        monkeypatch.setenv("MISTRAL_API_KEY", "test_key")
        monkeypatch.setenv("LLM_PROVIDER", "mistral-annotations")

        config = SplittingConfig()

        provider = ProviderFactory.create_provider(config)

        assert isinstance(provider, MistralAnnotationsProvider)
        assert provider.config.mistral_api_key == "test_key"

    def test_create_ollama_provider(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test creating Ollama provider."""
        monkeypatch.setenv("LLM_PROVIDER", "ollama")
        monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434")
        monkeypatch.setenv("OLLAMA_MODEL", "llava")

        config = SplittingConfig()

        provider = ProviderFactory.create_provider(config)

        assert isinstance(provider, OllamaProvider)
        assert provider.base_url == "http://localhost:11434"
        assert provider.model == "llava"

    def test_create_provider_with_override(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test creating provider with override."""
        monkeypatch.setenv("LLM_PROVIDER", "ollama")
        monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434")
        monkeypatch.setenv("MISTRAL_API_KEY", "test_key")

        config = SplittingConfig()

        # Override to use Mistral instead of Ollama
        provider = ProviderFactory.create_provider(config, provider_override="mistral-annotations")

        assert isinstance(provider, MistralAnnotationsProvider)

    def test_unsupported_provider_raises_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that unsupported provider raises ValueError."""
        monkeypatch.setenv("LLM_PROVIDER", "invalid-provider")

        config = SplittingConfig()

        with pytest.raises(ValueError, match="Unknown provider"):
            ProviderFactory.create_provider(config)

    def test_openai_not_registered(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that unregistered OpenAI provider raises error."""
        monkeypatch.setenv("LLM_PROVIDER", "openai")
        monkeypatch.setenv("OPENAI_API_KEY", "test_key")

        config = SplittingConfig()

        with pytest.raises(ValueError, match="Unknown provider"):
            ProviderFactory.create_provider(config)

    def test_lmstudio_not_registered(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that unregistered LM Studio provider raises error."""
        monkeypatch.setenv("LLM_PROVIDER", "lmstudio")
        monkeypatch.setenv("LMSTUDIO_BASE_URL", "http://localhost:1234")

        config = SplittingConfig()

        with pytest.raises(ValueError, match="Unknown provider"):
            ProviderFactory.create_provider(config)

    def test_get_supported_providers(self) -> None:
        """Test getting list of registered providers."""
        providers = ProviderFactory.get_supported_providers()

        assert isinstance(providers, list)
        # Only registered providers should be listed
        assert "mistral-annotations" in providers
        assert "mistral-vision" in providers
        assert "ollama" in providers
        # Unregistered providers should not be listed
        assert "openai" not in providers
        assert "lmstudio" not in providers

    def test_is_provider_available_mistral(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test checking Mistral provider availability."""
        monkeypatch.setenv("LLM_PROVIDER", "mistral-annotations")
        monkeypatch.setenv("MISTRAL_API_KEY", "test_key")

        config = SplittingConfig()

        assert ProviderFactory.is_provider_available("mistral-annotations", config)
        assert not ProviderFactory.is_provider_available("openai", config)

    def test_is_provider_available_ollama(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test checking Ollama provider availability."""
        monkeypatch.setenv("LLM_PROVIDER", "ollama")
        monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434")
        monkeypatch.delenv("MISTRAL_API_KEY", raising=False)

        config = SplittingConfig(_env_file=None)

        assert ProviderFactory.is_provider_available("ollama", config)
        assert not ProviderFactory.is_provider_available("mistral-annotations", config)

    def test_mistral_annotations_requires_api_key(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that Mistral Annotations requires API key."""
        monkeypatch.setenv("LLM_PROVIDER", "mistral-annotations")
        monkeypatch.delenv("MISTRAL_API_KEY", raising=False)

        config = SplittingConfig(_env_file=None)

        with pytest.raises(ValueError, match="not available"):
            ProviderFactory.create_provider(config)

    def test_ollama_requires_base_url(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that Ollama requires base URL."""
        monkeypatch.setenv("LLM_PROVIDER", "ollama")
        # No base URL provided (will use default)

        config = SplittingConfig()

        # Should not raise - Ollama has a default base URL
        provider = ProviderFactory.create_provider(config)
        assert isinstance(provider, OllamaProvider)
        assert provider.base_url == "http://localhost:11434"  # Default
