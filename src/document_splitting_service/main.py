"""
Main entry point for document-splitting-service.

Run the FastAPI application with:
    python -m document_splitting_service.main

Or with uvicorn directly:
    uvicorn document_splitting_service.api.app:app --reload
"""

import logging
import sys

import uvicorn

from document_splitting_service.config import SplittingConfig, validate_config

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

logger = logging.getLogger(__name__)


def main():
    """
    Main entry point for the service.

    Validates configuration and starts the FastAPI server.
    """
    try:
        # Load and validate configuration
        logger.info("Loading configuration...")
        config = SplittingConfig()

        logger.info("Configuration loaded:")
        logger.info(f"  LLM Provider: {config.llm_provider}")
        logger.info(f"  Filesystem Type: {config.filesystem_type}")
        logger.info(
            f"  Model: {config.mistral_model if 'mistral' in config.llm_provider else 'N/A'}"
        )

        # Validate configuration
        try:
            validate_config(config)
            logger.info("Configuration validation passed")
        except ValueError as e:
            logger.error(f"Configuration validation failed: {e}")
            logger.error("Please check your .env file or environment variables")
            sys.exit(1)

        # Log enabled agents and strategies
        logger.info("Enabled agents:")
        logger.info(f"  Boundary Detection: {config.agent_boundary_detection_enabled}")
        logger.info(f"  Register Detection: {config.agent_register_detection_enabled}")
        logger.info(f"  Document Assembly: {config.agent_assembly_enabled}")

        logger.info("Enabled register detection strategies:")
        logger.info(f"  Vision (LLM): {config.strategy_vision_enabled}")
        logger.info(f"  Dimension: {config.strategy_dimension_enabled}")
        logger.info(f"  Blank Page: {config.strategy_blank_page_enabled}")
        logger.info(f"  Barcode: {config.strategy_barcode_enabled}")

        # Start server
        logger.info("Starting FastAPI server...")
        uvicorn.run(
            "document_splitting_service.api.app:app",
            host="0.0.0.0",  # nosec B104 - bind all interfaces in container
            port=8000,
            reload=False,  # Set to True for development
            log_level="info",
        )

    except KeyboardInterrupt:
        logger.info("Server stopped by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Failed to start server: {e}", exc_info=e)
        sys.exit(1)


if __name__ == "__main__":
    main()
