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
    BoundaryDetectionStrategy,
    BoundaryResult,
    DimensionRegisterStrategy,
    EdgeHolesRegisterStrategy,
    ExampleRegisterStrategy,
    OcrSparsityRegisterStrategy,
    RegisterDetectionStrategy,
    RegisterResult,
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

        class _NoOpBoundaryStrategy(BoundaryDetectionStrategy):
            @property
            def name(self) -> str:
                return "noop"

            @property
            def weight(self) -> float:
                return 1.0

            async def detect(self, current_image, next_image, context=None):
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

        class _NoOpRegisterStrategy(RegisterDetectionStrategy):
            @property
            def name(self) -> str:
                return "noop"

            @property
            def weight(self) -> float:
                return 1.0

            async def detect(self, image):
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
        strategies.append(
            DimensionRegisterStrategy(
                threshold=config.strategy_dimension_threshold,
                content_veto_ratio=config.strategy_dimension_content_veto_ratio,
                a4_width_mm=config.strategy_dimension_a4_width_mm,
                width_tolerance_mm=config.strategy_dimension_width_tolerance_mm,
            )
        )
        logger.debug(
            f"Enabled dimension register strategy (threshold={config.strategy_dimension_threshold}, "
            f"a4_width={config.strategy_dimension_a4_width_mm}mm, "
            f"tolerance={config.strategy_dimension_width_tolerance_mm}mm)"
        )

    # Blank page strategy (pixel density)
    if config.strategy_blank_page_enabled:
        strategies.append(BlankPageRegisterStrategy(threshold=config.strategy_blank_page_threshold))
        logger.debug(
            f"Enabled blank page register strategy (threshold={config.strategy_blank_page_threshold})"
        )

    # Edge holes strategy (binder holes / tab slots)
    if config.strategy_edge_holes_enabled:
        strategies.append(
            EdgeHolesRegisterStrategy(
                margin_ratio=config.strategy_edge_holes_margin_ratio,
                min_component_area_ratio=config.strategy_edge_holes_min_area_ratio,
                blank_foreground_ratio=config.strategy_edge_holes_blank_foreground_ratio,
                blank_margin_ratio=config.strategy_edge_holes_blank_margin_ratio,
                uniform_stddev_threshold=config.strategy_edge_holes_uniform_stddev,
                min_color_saturation=config.strategy_edge_holes_min_color_saturation,
                content_veto_foreground_ratio=config.strategy_edge_holes_content_veto_ratio,
            )
        )
        logger.debug("Enabled edge holes register strategy (binder holes/tabs)")

    # OCR Sparsity strategy (text sparsity via Tesseract)
    if config.strategy_ocr_sparsity_enabled:
        strategies.append(
            OcrSparsityRegisterStrategy(
                lang=config.strategy_ocr_sparsity_lang,
                min_confidence=config.strategy_ocr_sparsity_min_confidence,
                max_words=config.strategy_ocr_sparsity_max_words,
                psm=config.strategy_ocr_sparsity_psm,
                ocr_max_dimension=config.strategy_ocr_sparsity_max_dimension,
            )
        )
        logger.debug(
            f"Enabled OCR sparsity register strategy "
            f"(lang={config.strategy_ocr_sparsity_lang}, weight=2.0)"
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
    # Use "weighted" combination: strategies must build consensus via their weights.
    # This prevents a single noisy strategy from causing false positives.
    # With dimension(0.3) + edge_holes(0.5), both must agree for confidence > 0.5.
    agent = RegisterDetectionAgent(
        strategies=strategies,
        combination_method="weighted",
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
