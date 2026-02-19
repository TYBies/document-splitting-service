"""
Configuration management for the document splitting service.

Uses pydantic-settings for environment-based configuration with
validation and type safety.
"""

from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class SplittingConfig(BaseSettings):
    """
    Configuration for the document splitting service.

    Loads configuration from environment variables and .env files
    with validation and type conversion.
    """

    # ============================================================
    # LLM Provider Selection
    # ============================================================
    llm_provider: str = Field(
        default="mistral-annotations",
        description="LLM provider to use: mistral-annotations, mistral-vision, openai, ollama, lmstudio",
        alias="LLM_PROVIDER",
    )

    # Mistral Configuration (Cloud)
    mistral_api_key: str | None = Field(
        default=None, description="Mistral API key for cloud models", alias="MISTRAL_API_KEY"
    )
    mistral_api_base: str = Field(
        default="https://api.mistral.ai",
        description="Mistral API base URL",
        alias="MISTRAL_API_BASE",
    )
    mistral_model: str = Field(
        default="pixtral-large-latest",
        description="Mistral vision model to use",
        alias="MISTRAL_MODEL",
    )
    mistral_ocr_model: str = Field(
        default="pixtral-large-latest",
        description="Mistral OCR/Document Annotations model",
        alias="MISTRAL_OCR_MODEL",
    )

    # OpenAI Configuration (Alternative Cloud)
    openai_api_key: str | None = Field(
        default=None, description="OpenAI API key", alias="OPENAI_API_KEY"
    )
    openai_model: str = Field(
        default="gpt-4o", description="OpenAI vision model to use", alias="OPENAI_MODEL"
    )

    # Ollama Configuration (Local)
    ollama_base_url: str = Field(
        default="http://localhost:11434",
        description="Ollama server base URL",
        alias="OLLAMA_BASE_URL",
    )
    ollama_model: str = Field(
        default="llava", description="Ollama vision model to use", alias="OLLAMA_MODEL"
    )

    # LM Studio Configuration (Local)
    lmstudio_base_url: str = Field(
        default="http://localhost:1234",
        description="LM Studio server base URL",
        alias="LMSTUDIO_BASE_URL",
    )
    lmstudio_model: str = Field(
        default="mistral-7b-instruct", description="LM Studio model to use", alias="LMSTUDIO_MODEL"
    )

    # Legacy fields (for backward compatibility)
    use_local_llm: bool = Field(
        default=False,
        description="Use local LLM instead of Mistral API (deprecated, use llm_provider)",
        alias="USE_LOCAL_LLM",
    )
    local_llm_base_url: str | None = Field(
        default=None,
        description="Base URL for local LLM (deprecated, use ollama_base_url or lmstudio_base_url)",
        alias="LOCAL_LLM_BASE_URL",
    )
    local_llm_api_key: str | None = Field(
        default=None, description="API key for local LLM (deprecated)", alias="LOCAL_LLM_API_KEY"
    )

    # Processing Configuration
    batch_size: int = Field(
        default=10,
        ge=1,
        le=50,
        description="Number of pages to process in parallel",
        alias="BATCH_SIZE",
    )
    batch_poll_enabled: bool = Field(
        default=True,
        description="Enable batch polling loop (false = one-shot run)",
        alias="BATCH_POLL_ENABLED",
    )
    batch_poll_interval_seconds: int = Field(
        default=10,
        ge=1,
        le=3600,
        description="Polling interval in seconds for batch processor",
        alias="BATCH_POLL_INTERVAL_SECONDS",
    )
    batch_max_parallel: int = Field(
        default=1,
        ge=1,
        le=10,
        description="Max batches to process concurrently",
        alias="BATCH_MAX_PARALLEL",
    )
    max_retries: int = Field(
        default=3,
        ge=0,
        le=10,
        description="Maximum retry attempts for API calls",
        alias="MAX_RETRIES",
    )
    retry_delay: float = Field(
        default=1.0,
        ge=0.1,
        le=60.0,
        description="Base delay between retries in seconds",
        alias="RETRY_DELAY",
    )
    timeout_seconds: int = Field(
        default=60,
        ge=10,
        le=300,
        description="API request timeout in seconds",
        alias="TIMEOUT_SECONDS",
    )

    # ============================================================
    # Agent Configuration (Enable/Disable)
    # ============================================================
    # Boundary Detection Agent
    agent_boundary_detection_enabled: bool = Field(
        default=True,
        description="Enable boundary detection agent",
        alias="AGENT_BOUNDARY_DETECTION_ENABLED",
    )
    agent_boundary_detection_provider: str | None = Field(
        default=None,
        description="LLM provider for boundary detection (uses llm_provider if not set)",
        alias="AGENT_BOUNDARY_DETECTION_PROVIDER",
    )
    agent_boundary_detection_confidence_threshold: float = Field(
        default=0.90,
        ge=0.0,
        le=1.0,
        description="Confidence threshold for boundary detection",
        alias="AGENT_BOUNDARY_DETECTION_CONFIDENCE_THRESHOLD",
    )

    # Register Detection Agent
    agent_register_detection_enabled: bool = Field(
        default=True,
        description="Enable register detection agent",
        alias="AGENT_REGISTER_DETECTION_ENABLED",
    )

    # Register Detection Strategies (enable/disable individually)
    strategy_vision_enabled: bool = Field(
        default=True,
        description="Enable vision-based text extraction from detected registers",
        alias="STRATEGY_VISION_ENABLED",
    )
    strategy_vision_detection_enabled: bool = Field(
        default=False,
        description="Enable vision strategy for register DETECTION (expensive, use dimension instead)",
        alias="STRATEGY_VISION_DETECTION_ENABLED",
    )
    strategy_vision_provider: str | None = Field(
        default=None,
        description="LLM provider for vision strategy (uses llm_provider if not set)",
        alias="STRATEGY_VISION_PROVIDER",
    )
    strategy_barcode_enabled: bool = Field(
        default=True,
        description="Enable barcode register detection",
        alias="STRATEGY_BARCODE_ENABLED",
    )
    strategy_blank_page_enabled: bool = Field(
        default=True,
        description="Enable blank page register detection",
        alias="STRATEGY_BLANK_PAGE_ENABLED",
    )
    strategy_blank_page_threshold: float = Field(
        default=0.05,
        ge=0.0,
        le=1.0,
        description="Blank page threshold (5% foreground pixels)",
        alias="STRATEGY_BLANK_PAGE_THRESHOLD",
    )
    strategy_edge_holes_enabled: bool = Field(
        default=False,
        description="Enable edge-hole register detection (binder holes/tabs)",
        alias="STRATEGY_EDGE_HOLES_ENABLED",
    )
    strategy_edge_holes_margin_ratio: float = Field(
        default=0.15,
        ge=0.05,
        le=0.5,
        description="Margin ratio to scan for holes/slots on each edge (left and right)",
        alias="STRATEGY_EDGE_HOLES_MARGIN_RATIO",
    )
    strategy_edge_holes_min_area_ratio: float = Field(
        default=0.001,
        ge=0.0,
        le=0.01,
        description="Min component area ratio for hole/slot candidates",
        alias="STRATEGY_EDGE_HOLES_MIN_AREA_RATIO",
    )
    strategy_edge_holes_blank_foreground_ratio: float = Field(
        default=0.12,
        ge=0.0,
        le=1.0,
        description="Foreground ratio threshold for blankish divider pages",
        alias="STRATEGY_EDGE_HOLES_BLANK_FOREGROUND_RATIO",
    )
    strategy_edge_holes_blank_margin_ratio: float = Field(
        default=0.05,
        ge=0.0,
        le=0.2,
        description="Margin ratio to ignore when computing blankness",
        alias="STRATEGY_EDGE_HOLES_BLANK_MARGIN_RATIO",
    )
    strategy_edge_holes_uniform_stddev: float = Field(
        default=15.0,
        ge=0.0,
        le=100.0,
        description="Max grayscale stddev for uniform-colored divider pages",
        alias="STRATEGY_EDGE_HOLES_UNIFORM_STDDEV",
    )
    strategy_edge_holes_min_color_saturation: float = Field(
        default=12.0,
        ge=0.0,
        le=255.0,
        description="Min HSV saturation to classify as colored paper (0-255). Pale registers (beige/gray) need ~12+",
        alias="STRATEGY_EDGE_HOLES_MIN_COLOR_SATURATION",
    )
    strategy_edge_holes_content_veto_ratio: float = Field(
        default=0.15,
        ge=0.0,
        le=1.0,
        description="Foreground ratio above which a page is vetoed as register",
        alias="STRATEGY_EDGE_HOLES_CONTENT_VETO_RATIO",
    )
    strategy_dimension_content_veto_ratio: float = Field(
        default=0.10,
        ge=0.0,
        le=1.0,
        description="Content ratio above which dimension strategy vetoes register detection",
        alias="STRATEGY_DIMENSION_CONTENT_VETO_RATIO",
    )
    # OCR Sparsity strategy configuration
    strategy_ocr_sparsity_enabled: bool = Field(
        default=False,
        description="Enable OCR sparsity register detection (text sparsity via Tesseract)",
        alias="STRATEGY_OCR_SPARSITY_ENABLED",
    )
    strategy_ocr_sparsity_max_words: int = Field(
        default=15,
        ge=0,
        le=100,
        description="Maximum word count to consider a page as sparse (potential register)",
        alias="STRATEGY_OCR_SPARSITY_MAX_WORDS",
    )
    strategy_ocr_sparsity_min_confidence: int = Field(
        default=60,
        ge=0,
        le=100,
        description="Minimum Tesseract word confidence to count a word",
        alias="STRATEGY_OCR_SPARSITY_MIN_CONFIDENCE",
    )
    strategy_ocr_sparsity_lang: str = Field(
        default="deu+eng",
        description="Tesseract language(s) for OCR (e.g., 'deu+eng', 'eng')",
        alias="STRATEGY_OCR_SPARSITY_LANG",
    )
    strategy_ocr_sparsity_psm: int = Field(
        default=6,
        ge=0,
        le=13,
        description="Tesseract page segmentation mode (PSM). 6=single block of text",
        alias="STRATEGY_OCR_SPARSITY_PSM",
    )
    strategy_ocr_sparsity_max_dimension: int = Field(
        default=1024,
        ge=256,
        le=4096,
        description="Max image dimension (px) for OCR. Larger images downscaled for speed.",
        alias="STRATEGY_OCR_SPARSITY_MAX_DIMENSION",
    )

    strategy_keyword_enabled: bool = Field(
        default=False,
        description="Enable keyword register detection",
        alias="STRATEGY_KEYWORD_ENABLED",
    )
    strategy_dimension_enabled: bool = Field(
        default=True,
        description="Enable dimension-based register detection",
        alias="STRATEGY_DIMENSION_ENABLED",
    )
    strategy_dimension_threshold: float = Field(
        default=1.5,
        ge=1.0,
        le=3.0,
        description="Dimension threshold (aspect ratio for landscape)",
        alias="STRATEGY_DIMENSION_THRESHOLD",
    )
    strategy_dimension_a4_width_mm: float = Field(
        default=210.0,
        ge=100.0,
        le=500.0,
        description="Standard A4 page width in mm for wider-than-A4 detection",
        alias="STRATEGY_DIMENSION_A4_WIDTH_MM",
    )
    strategy_dimension_width_tolerance_mm: float = Field(
        default=5.0,
        ge=0.0,
        le=50.0,
        description="Tolerance in mm above A4 width before flagging as wider-than-A4",
        alias="STRATEGY_DIMENSION_WIDTH_TOLERANCE_MM",
    )

    # Document Assembly Agent
    agent_assembly_enabled: bool = Field(
        default=True, description="Enable document assembly agent", alias="AGENT_ASSEMBLY_ENABLED"
    )
    agent_assembly_use_llm: bool = Field(
        default=False,
        description="Use LLM for document assembly (save costs with simple logic)",
        alias="AGENT_ASSEMBLY_USE_LLM",
    )

    # Validation Agent (optional - costs extra)
    agent_validation_enabled: bool = Field(
        default=False, description="Enable validation agent", alias="AGENT_VALIDATION_ENABLED"
    )
    agent_validation_provider: str | None = Field(
        default=None,
        description="LLM provider for validation (uses llm_provider if not set)",
        alias="AGENT_VALIDATION_PROVIDER",
    )

    # Detection Configuration (legacy - kept for compatibility)
    confidence_threshold: float = Field(
        default=0.95,
        ge=0.0,
        le=1.0,
        description="Minimum confidence for boundary detection (legacy)",
        alias="CONFIDENCE_THRESHOLD",
    )
    enable_context_refinement: bool = Field(
        default=True,
        description="Enable PASS-2 context-aware refinement",
        alias="ENABLE_CONTEXT_REFINEMENT",
    )
    enable_post_processing: bool = Field(
        default=False,
        description="Enable post-processing refinement",
        alias="ENABLE_POST_PROCESSING",
    )
    blank_page_threshold: float = Field(
        default=0.99,
        ge=0.9,
        le=1.0,
        description="Threshold for blank page detection (legacy)",
        alias="BLANK_PAGE_THRESHOLD",
    )

    # File Handling
    max_file_size_mb: int = Field(
        default=100, ge=1, le=500, description="Maximum file size in MB", alias="MAX_FILE_SIZE_MB"
    )
    allowed_upload_dirs: list[str] = Field(
        default_factory=list,
        description="Comma-separated list of allowed directories",
        alias="ALLOWED_UPLOAD_DIRS",
    )
    output_format: str = Field(
        default="pdf", description="Output format for split documents", alias="OUTPUT_FORMAT"
    )

    # ============================================================
    # Filesystem Configuration
    # ============================================================
    filesystem_type: str = Field(
        default="local", description="Filesystem type: local, webdav", alias="FILESYSTEM_TYPE"
    )

    # Local Filesystem Configuration
    # Used when FILESYSTEM_TYPE=local
    local_input_dir: str = Field(
        default="/data/docyardInput",
        description="Local directory for input documents",
        alias="LOCAL_INPUT_DIR",
    )
    local_output_dir: str = Field(
        default="/data/docyardOutput",
        description="Local directory for JSON output documents",
        alias="LOCAL_OUTPUT_DIR",
    )
    local_pdf_output_dir: str = Field(
        default="/data/docyardOutputPdf",
        description="Local directory for PDF output documents",
        alias="LOCAL_PDF_OUTPUT_DIR",
    )

    # WebDAV/Nextcloud Configuration
    # Used when FILESYSTEM_TYPE=webdav
    webdav_url: str | None = Field(
        default=None,
        description="WebDAV server URL (e.g., https://cloud.smart-store.de/remote.php/dav)",
        alias="WEBDAV_URL",
    )
    webdav_username: str | None = Field(
        default=None, description="WebDAV username", alias="WEBDAV_USERNAME"
    )
    webdav_password: str | None = Field(
        default=None, description="WebDAV password", alias="WEBDAV_PASSWORD"
    )
    webdav_path: str = Field(
        default="/files/smart-store_ai_integration",
        description="WebDAV base path for documents",
        alias="WEBDAV_PATH",
    )
    webdav_verify_ssl: bool = Field(
        default=True,
        description="Verify SSL certificates for WebDAV connections",
        alias="WEBDAV_VERIFY_SSL",
    )

    # WebDAV input/output directories (relative to webdav_path)
    # Input and output use the SAME filesystem for consistency
    webdav_input_dir: str = Field(
        default="docyardInput",
        description="WebDAV input directory (relative to webdav_path)",
        alias="WEBDAV_INPUT_DIR",
    )
    webdav_output_dir: str = Field(
        default="docyardOutput",
        description="WebDAV JSON output directory (relative to webdav_path)",
        alias="WEBDAV_OUTPUT_DIR",
    )
    webdav_pdf_output_dir: str = Field(
        default="docyardOutputPdf",
        description="WebDAV PDF output directory (relative to webdav_path)",
        alias="WEBDAV_PDF_OUTPUT_DIR",
    )

    # Circuit Breaker Configuration
    circuit_failure_threshold: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Failures before opening circuit",
        alias="CIRCUIT_FAILURE_THRESHOLD",
    )
    circuit_recovery_timeout: int = Field(
        default=60,
        ge=10,
        le=300,
        description="Seconds before attempting recovery",
        alias="CIRCUIT_RECOVERY_TIMEOUT",
    )

    # Logging Configuration
    log_level: str = Field(default="INFO", description="Logging level", alias="LOG_LEVEL")
    log_format: str = Field(
        default="json", description="Log format (json or text)", alias="LOG_FORMAT"
    )

    # Model configuration
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore"
    )

    @field_validator("mistral_api_key")
    @classmethod
    def validate_api_keys(cls, v: str | None, info) -> str | None:
        """Validate API keys are present when needed."""
        # Check if we need Mistral API key based on llm_provider
        llm_provider = info.data.get("llm_provider", "mistral-annotations")

        # Mistral providers require Mistral API key
        if llm_provider in ("mistral-annotations", "mistral-vision"):
            if not v:
                # Allow missing key in test/dev mode
                use_local = info.data.get("use_local_llm", False)
                if not use_local:
                    # In production, Mistral key is required
                    pass  # Will be validated in validate_config()

        return v

    @field_validator("allowed_upload_dirs")
    @classmethod
    def parse_allowed_dirs(cls, v: str | None) -> list[str]:
        """Parse comma-separated directory list."""
        if not v:
            return []
        if isinstance(v, list):
            return [str(d).strip() for d in v if str(d).strip()]
        return [d.strip() for d in v.split(",") if d.strip()]

    @property
    def max_file_size_bytes(self) -> int:
        """Get max file size in bytes."""
        return self.max_file_size_mb * 1024 * 1024

    @property
    def timeout_ms(self) -> int:
        """Get timeout in milliseconds for Mistral client."""
        return self.timeout_seconds * 1000

    def get_vision_config(self) -> dict[str, Any]:
        """Get configuration for vision client."""
        return {
            "api_key": self.mistral_api_key or self.local_llm_api_key,
            "model": self.mistral_model,
            "use_local": self.use_local_llm,
            "local_base_url": self.local_llm_base_url,
            "timeout_ms": self.timeout_ms,
            "max_retries": self.max_retries,
            "retry_delay": self.retry_delay,
        }

    def get_processing_config(self) -> dict[str, Any]:
        """Get configuration for document processing."""
        return {
            "batch_size": self.batch_size,
            "confidence_threshold": self.confidence_threshold,
            "enable_context_refinement": self.enable_context_refinement,
            "enable_post_processing": self.enable_post_processing,
            "blank_page_threshold": self.blank_page_threshold,
        }

    def get_circuit_breaker_config(self) -> dict[str, Any]:
        """Get configuration for circuit breaker."""
        return {
            "failure_threshold": self.circuit_failure_threshold,
            "recovery_timeout": self.circuit_recovery_timeout,
        }


def get_config() -> SplittingConfig:
    """
    Get the configuration instance.

    Returns:
        SplittingConfig instance loaded from environment
    """
    return SplittingConfig()


def validate_config(config: SplittingConfig) -> bool:
    """
    Validate configuration completeness.

    Args:
        config: Configuration to validate

    Returns:
        True if configuration is valid

    Raises:
        ValueError: If configuration is invalid
    """
    # Validate LLM provider configuration
    provider = config.llm_provider.lower()

    if provider in ("mistral-annotations", "mistral-vision"):
        if not config.mistral_api_key:
            raise ValueError(f"MISTRAL_API_KEY is required for provider '{provider}'")
    elif provider == "openai":
        if not config.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required for provider 'openai'")
    elif provider == "ollama":
        if not config.ollama_base_url:
            raise ValueError("OLLAMA_BASE_URL is required for provider 'ollama'")
    elif provider == "lmstudio":
        if not config.lmstudio_base_url:
            raise ValueError("LMSTUDIO_BASE_URL is required for provider 'lmstudio'")
    else:
        raise ValueError(
            f"Invalid LLM_PROVIDER: {provider}. "
            f"Must be one of: mistral-annotations, mistral-vision, openai, ollama, lmstudio"
        )

    # Legacy validation for backward compatibility
    if config.use_local_llm:
        if not config.local_llm_base_url:
            raise ValueError("LOCAL_LLM_BASE_URL is required when using local LLM")

    # Validate numeric ranges
    if not 0.0 <= config.confidence_threshold <= 1.0:
        raise ValueError(f"Invalid confidence_threshold: {config.confidence_threshold}")

    if not 0.0 <= config.strategy_blank_page_threshold <= 1.0:
        raise ValueError(
            f"Invalid strategy_blank_page_threshold: {config.strategy_blank_page_threshold}"
        )

    if not 0.9 <= config.blank_page_threshold <= 1.0:
        raise ValueError(f"Invalid blank_page_threshold: {config.blank_page_threshold}")

    return True
