"""
Provider factory for creating LLM providers based on configuration.

Uses registry pattern for extensibility (Open/Closed Principle).
Adding new providers only requires registration, not modification of factory logic.
"""

import logging

from document_splitting_service.config import SplittingConfig
from document_splitting_service.providers.base import LLMProvider
from document_splitting_service.providers.mistral_annotations import MistralAnnotationsProvider
from document_splitting_service.providers.ollama import OllamaProvider

logger = logging.getLogger(__name__)


class ProviderFactory:
    """
    Factory for creating LLM providers using registry pattern.

    The registry pattern allows adding new providers without modifying
    the factory logic (Open/Closed Principle).

    Registered providers:
    - mistral-annotations: Mistral Document AI ($3/1k pages, 99.3% accuracy)
    - mistral-vision: Mistral Pixtral Large ($55.62/1k pages, backup)
    - ollama: Local Ollama server (free, ~85% accuracy)

    To add new providers:
        >>> ProviderFactory.register("my-provider", MyProviderClass)
        >>> config = SplittingConfig(llm_provider="my-provider")
        >>> provider = ProviderFactory.create_provider(config)

    Example:
        >>> from document_splitting_service.config import SplittingConfig
        >>> config = SplittingConfig(llm_provider="mistral-annotations")
        >>> provider = ProviderFactory.create_provider(config)
        >>> isinstance(provider, MistralAnnotationsProvider)
        True
    """

    # Registry: Maps provider name → Provider class
    _registry: dict[str, type[LLMProvider]] = {}

    @classmethod
    def register(cls, name: str, provider_class: type[LLMProvider]) -> None:
        """
        Register a provider class with a name.

        This is the ONLY place you modify when adding a new provider!

        Args:
            name: Provider identifier (e.g., "mistral-annotations")
            provider_class: The provider class to instantiate

        Example:
            >>> ProviderFactory.register("mistral-annotations", MistralAnnotationsProvider)
            >>> ProviderFactory.register("ollama", OllamaProvider)
            >>> # Future: ProviderFactory.register("openai", OpenAIProvider)
        """
        cls._registry[name.lower()] = provider_class
        logger.debug(f"Registered provider: '{name}' -> {provider_class.__name__}")

    @classmethod
    def create_provider(
        cls,
        config: SplittingConfig,
        provider_override: str | None = None,
    ) -> LLMProvider:
        """
        Create a provider using the registry.

        This method NEVER changes, even when adding new providers!
        That's the beauty of the registry pattern.

        Args:
            config: Splitting service configuration
            provider_override: Optional provider name to override config.llm_provider
                              Useful for per-agent provider selection

        Returns:
            Configured LLM provider instance

        Raises:
            ValueError: If provider is not registered

        Example:
            >>> config = SplittingConfig(llm_provider="ollama")
            >>> provider = ProviderFactory.create_provider(config)
            >>> # Or override for specific agent:
            >>> provider = ProviderFactory.create_provider(
            ...     config,
            ...     provider_override="mistral-annotations"
            ... )
        """
        provider_name = (provider_override or config.llm_provider).lower()

        logger.info(f"Creating LLM provider: {provider_name}")

        # Look up provider class in registry
        provider_class = cls._registry.get(provider_name)

        if provider_class is None:
            available = ", ".join(sorted(cls._registry.keys()))
            raise ValueError(
                f"Unknown provider '{provider_name}'. "
                f"Available providers: {available}. "
                f"Use ProviderFactory.register() to add new providers."
            )

        # Ensure provider is available/configured before instantiation
        if not cls.is_provider_available(provider_name, config):
            raise ValueError(
                f"Provider '{provider_name}' is not available with the current configuration"
            )

        # Instantiate the provider (concrete classes accept these kwargs;
        # Protocol type doesn't express constructor signatures)
        return provider_class(  # type: ignore[call-arg]
            config=config,
            max_retries=config.max_retries,
            retry_delay=config.retry_delay,
        )

    @classmethod
    def get_supported_providers(cls) -> list[str]:
        """
        Get list of registered provider names.

        Returns:
            List of provider names that can be used in configuration

        Example:
            >>> providers = ProviderFactory.get_supported_providers()
            >>> print(providers)
            ['mistral-annotations', 'mistral-vision', 'ollama']
        """
        return sorted(cls._registry.keys())

    @classmethod
    def is_provider_available(cls, provider_name: str, config: SplittingConfig) -> bool:
        """
        Check if a provider is registered and properly configured.

        Args:
            provider_name: Name of the provider to check
            config: Configuration to validate against

        Returns:
            True if provider is available and configured, False otherwise

        Example:
            >>> config = SplittingConfig(
            ...     llm_provider="mistral-annotations",
            ...     mistral_api_key="test_key"
            ... )
            >>> ProviderFactory.is_provider_available("mistral-annotations", config)
            True
            >>> ProviderFactory.is_provider_available("openai", config)
            False
        """
        provider_name = provider_name.lower()

        # Registry check first — if not registered, it's unavailable
        if provider_name not in cls._registry:
            return False

        # Check if configured (basic validation)
        if provider_name in ("mistral-annotations", "mistral-vision"):
            return bool(config.mistral_api_key)
        elif provider_name == "openai":
            return bool(config.openai_api_key)
        elif provider_name == "ollama":
            # Ollama is considered available for local testing even if a base
            # URL isn't explicitly provided (we default to localhost in provider).
            return True
        elif provider_name == "lmstudio":
            return bool(config.lmstudio_base_url)

        # Registered and no additional checks
        return True


# =============================================================================
# PROVIDER REGISTRATION
# =============================================================================
# This is the ONLY section you modify when adding new providers!

# Register built-in providers
ProviderFactory.register("mistral-annotations", MistralAnnotationsProvider)
ProviderFactory.register("mistral-vision", MistralAnnotationsProvider)  # Fallback for now
ProviderFactory.register("ollama", OllamaProvider)

# Future providers just need registration here:
# from document_splitting_service.providers.openai import OpenAIProvider
# ProviderFactory.register("openai", OpenAIProvider)
#
# from document_splitting_service.providers.lmstudio import LMStudioProvider
# ProviderFactory.register("lmstudio", LMStudioProvider)


# Convenience function for backward compatibility
def create_provider(
    config: SplittingConfig,
    provider_override: str | None = None,
) -> LLMProvider:
    """
    Create an LLM provider (convenience function).

    Args:
        config: Splitting service configuration
        provider_override: Optional provider name override

    Returns:
        Configured LLM provider instance

    Example:
        >>> from document_splitting_service.config import get_config
        >>> from document_splitting_service.providers import create_provider
        >>> config = get_config()
        >>> provider = create_provider(config)
        >>> result = await provider.analyze_document_boundary(image_base64)
    """
    return ProviderFactory.create_provider(config, provider_override)
