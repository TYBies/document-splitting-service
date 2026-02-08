"""
Dependency injection for FastAPI endpoints.

Provides singleton instances and agent factories via FastAPI's dependency injection.
"""

import logging
from functools import lru_cache

from fastapi import Depends

from document_splitting_service.agents import (
    BoundaryDetectionAgent,
    DocumentAssemblyAgent,
    RegisterDetectionAgent,
)
from document_splitting_service.config import SplittingConfig
from document_splitting_service.filesystem import FilesystemFactory, FilesystemStrategy
from document_splitting_service.providers.base import LLMProvider
from document_splitting_service.providers.factory import ProviderFactory
from document_splitting_service.strategies import (
    BarcodeRegisterStrategy,
    BlankPageRegisterStrategy,
    DimensionRegisterStrategy,
    ExampleRegisterStrategy,
    VisionBoundaryStrategy,
    VisionRegisterStrategy,
)

logger = logging.getLogger(__name__)


@lru_cache
def get_config() -> SplittingConfig:
    """
    Get cached configuration instance (singleton).

    Returns:
        SplittingConfig instance
    """
    return SplittingConfig()


@lru_cache
def get_vision_provider() -> LLMProvider:
    """Get cached LLM provider instance for vision strategies (singleton).

    Note: This function is intentionally parameterless so it can be cached by
    lru_cache. FastAPI will call it via Depends() in request-scoped dependencies
    while the provider instance is reused across requests.
    """
    config = SplittingConfig()
    try:
        if not ProviderFactory.is_provider_available(config.llm_provider, config):
            logger.warning(
                f"Configured provider '{config.llm_provider}' is not available; using NoOp provider"
            )
            raise ValueError("Configured provider unavailable")

        provider = ProviderFactory.create_provider(config)
        logger.debug(f"Created vision provider: {provider.__class__.__name__}")
        return provider
    except Exception as e:
        # Fall back to a NoOp provider that satisfies the LLMProvider protocol
        # but returns conservative defaults. This prevents missing secrets
        # from bringing down endpoints that don't actually need LLM calls.
        logger.warning(f"Falling back to NoOp LLM provider: {e}")

        from document_splitting_service.core.types import BoundaryResult

        class NoOpProvider:
            async def analyze_document_boundary(self, image_base64: str, context=None):
                return BoundaryResult(
                    is_boundary=False,
                    confidence=0.0,
                    reasoning="No LLM provider available",
                    detection_method="noop",
                    page_summary="",
                )

            async def detect_register(self, image_base64: str) -> bool:
                return False

            async def close(self) -> None:
                return None

        return NoOpProvider()


def get_filesystem(
    config: SplittingConfig = Depends(get_config),
) -> FilesystemStrategy:
    """
    Get filesystem instance based on configuration.

    Args:
        config: Application configuration

    Returns:
        FilesystemStrategy instance (local or webdav)
    """
    factory = FilesystemFactory()
    return factory.from_config(config)


def get_boundary_agent(
    provider: LLMProvider = Depends(get_vision_provider),
    config: SplittingConfig = Depends(get_config),
) -> BoundaryDetectionAgent:
    """
    Get BoundaryDetectionAgent instance.

    Builds strategies based on configuration flags.

    Args:
        provider: Injected LLM provider (singleton)
        config: Application configuration

    Returns:
        Configured BoundaryDetectionAgent

    Note:
        Creates new agent instance per request (stateless)
        But reuses provider instance across requests
    """
    # If boundary detection agent disabled, use no-op strategy
    if not config.agent_boundary_detection_enabled:

        class _NoOpBoundaryStrategy:
            name = "noop"
            weight = 1.0

            async def detect(self, current_image, next_image, context=None):
                from document_splitting_service.core.types import BoundaryResult

                return BoundaryResult(
                    is_boundary=False,
                    confidence=0.0,
                    reasoning="Boundary detection disabled",
                    detection_method="noop",
                    metadata={"disabled": True},
                )

        return BoundaryDetectionAgent(
            strategies=[_NoOpBoundaryStrategy()],
            config=config,
            combination_method="weighted",
        )

    # Provider override for boundary detection
    if config.agent_boundary_detection_provider:
        provider = ProviderFactory.create_provider(
            config, provider_override=config.agent_boundary_detection_provider
        )

    # Build strategies based on config
    strategies: list = []

    # Vision strategy (LLM-based, if enabled)
    if config.strategy_vision_enabled:
        strategies.append(VisionBoundaryStrategy(provider))
        logger.debug("Enabled vision boundary strategy (LLM)")

    if not strategies:
        # Fallback to vision if nothing explicitly enabled
        strategies.append(VisionBoundaryStrategy(provider))
        logger.warning("No boundary strategies enabled in config, defaulting to vision")

    # Create agent with confidence threshold from config
    agent = BoundaryDetectionAgent(
        strategies=strategies,
        config=config,
        combination_method="weighted",
    )

    logger.debug(f"Created BoundaryDetectionAgent with {len(strategies)} strategies")
    return agent


def get_register_agent(
    provider: LLMProvider = Depends(get_vision_provider),
    config: SplittingConfig = Depends(get_config),
) -> RegisterDetectionAgent:
    """
    Get RegisterDetectionAgent instance.

    Builds strategies based on configuration flags to optimize cost/accuracy.

    Args:
        provider: Injected LLM provider (singleton)
        config: Application configuration

    Returns:
        Configured RegisterDetectionAgent with 1+ enabled strategies

    Note:
        Respects configuration flags for each strategy. Prefers FREE strategies
        (dimension, blank_page, barcode) over expensive LLM strategy (vision).
    """
    if not config.agent_register_detection_enabled:

        class _NoOpRegisterStrategy:
            name = "noop"
            weight = 1.0
            requires_llm = False

            async def detect(self, image):
                from document_splitting_service.core.types import RegisterResult

                return RegisterResult(
                    is_register=False,
                    confidence=0.0,
                    reasoning="Register detection disabled",
                    detection_method="noop",
                    metadata={"disabled": True},
                )

        return RegisterDetectionAgent(
            strategies=[_NoOpRegisterStrategy()],
            combination_method="weighted",
            config=config,
        )

    # Provider override for register vision strategy
    vision_provider = provider
    if config.strategy_vision_provider:
        vision_provider = ProviderFactory.create_provider(
            config, provider_override=config.strategy_vision_provider
        )

    strategies: list = []

    # FREE strategies (no LLM cost)

    # Dimension strategy (aspect ratio)
    if config.strategy_dimension_enabled:
        strategies.append(DimensionRegisterStrategy(threshold=config.strategy_dimension_threshold))
        logger.debug(
            f"Enabled dimension register strategy (threshold={config.strategy_dimension_threshold})"
        )

    # Blank page strategy (pixel density)
    if config.strategy_blank_page_enabled:
        strategies.append(BlankPageRegisterStrategy(threshold=config.strategy_blank_page_threshold))
        logger.debug(
            f"Enabled blank page register strategy (threshold={config.strategy_blank_page_threshold})"
        )

    # Barcode strategy (QR code)
    if config.strategy_barcode_enabled:
        try:
            strategies.append(BarcodeRegisterStrategy())
            logger.debug("Enabled barcode register strategy")
        except RuntimeError as e:
            logger.warning(f"Barcode strategy unavailable: {e}")

    # Example / keyword strategy (optional plugin)
    if config.strategy_keyword_enabled:
        # ExampleRegisterStrategy is a lightweight, FREE strategy
        strategies.append(ExampleRegisterStrategy(threshold=0.03))
        logger.debug("Enabled example keyword register strategy (plugin)")

    # EXPENSIVE strategy (uses LLM)
    # Controlled by STRATEGY_VISION_DETECTION_ENABLED (separate from text extraction)
    if config.strategy_vision_detection_enabled:
        strategies.append(VisionRegisterStrategy(vision_provider))
        logger.debug("Enabled vision register strategy (LLM - highest cost)")

    if not strategies:
        # Fallback: enable dimension + blank page
        logger.warning("No register strategies enabled in config, enabling fallback strategies")
        strategies.append(DimensionRegisterStrategy(threshold=config.strategy_dimension_threshold))
        strategies.append(BlankPageRegisterStrategy(threshold=config.strategy_blank_page_threshold))

    # Create agent
    # Use "any" combination: if ANY strategy detects register, count it
    # This allows FREE dimension strategy to detect registers without vision
    # overriding with "not a register" votes
    agent = RegisterDetectionAgent(
        strategies=strategies,
        combination_method="any",  # Changed from "weighted" to "any"
        config=config,
    )

    logger.debug(
        f"Created RegisterDetectionAgent with {len(strategies)} strategies: "
        f"{[s.name for s in strategies]}"
    )
    return agent


def get_assembly_agent(
    config: SplittingConfig = Depends(get_config),
) -> DocumentAssemblyAgent:
    """
    Get DocumentAssemblyAgent instance.

    Args:
        config: Application configuration

    Returns:
        Configured DocumentAssemblyAgent

    Note:
        Creates new instance per request (stateless)
    """
    agent = DocumentAssemblyAgent(config=config)
    logger.debug("Created DocumentAssemblyAgent")
    return agent
