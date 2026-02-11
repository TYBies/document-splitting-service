"""Test WebDAV connection and list directories."""

import asyncio
import logging

from document_splitting_service.config import SplittingConfig
from document_splitting_service.filesystem.webdav import WebDAVFilesystem

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def test_webdav() -> None:
    """Test WebDAV connection and list directories."""
    config = SplittingConfig()

    logger.info(f"WebDAV URL: {config.webdav_url}")
    logger.info(f"WebDAV Path: {config.webdav_path}")
    logger.info(f"WebDAV Username: {config.webdav_username}")
    logger.info(f"WebDAV Input Dir: {config.webdav_input_dir}")

    fs = WebDAVFilesystem(
        base_url=config.webdav_url or "",
        username=config.webdav_username or "",
        password=config.webdav_password or "",
        webdav_path=config.webdav_path,
        verify_ssl=config.webdav_verify_ssl,
    )

    try:
        # Test root listing
        logger.info("\n=== Listing root directory ===")
        try:
            root_files = await fs.list_directory(".")
            logger.info(f"Root contains {len(root_files)} items:")
            for f in root_files[:20]:  # Show first 20
                logger.info(f"  - {f}")
        except Exception as e:
            logger.error(f"Failed to list root: {e}")

        # Test Hallo_Theo directory
        logger.info("\n=== Checking Hallo_Theo directory ===")
        try:
            hallo_files = await fs.list_directory("Hallo_Theo")
            logger.info(f"Hallo_Theo contains {len(hallo_files)} items:")
            for f in hallo_files[:20]:
                logger.info(f"  - {f}")
        except Exception as e:
            logger.error(f"Failed to list Hallo_Theo: {e}")

        # Test Hallo_Theo/docyardInput
        logger.info("\n=== Checking Hallo_Theo/docyardInput directory ===")
        try:
            input_files = await fs.list_directory("Hallo_Theo/docyardInput", pattern="*.tif")
            logger.info(f"Hallo_Theo/docyardInput contains {len(input_files)} TIFF files:")
            for f in input_files[:10]:  # Show first 10
                logger.info(f"  - {f}")
        except Exception as e:
            logger.error(f"Failed to list Hallo_Theo/docyardInput: {e}")

        # Test exists
        logger.info("\n=== Testing directory existence ===")
        try:
            exists_root = await fs.exists(".")
            logger.info(f"Root exists: {exists_root}")

            exists_hallo = await fs.exists("Hallo_Theo")
            logger.info(f"Hallo_Theo exists: {exists_hallo}")

            exists_input = await fs.exists("Hallo_Theo/docyardInput")
            logger.info(f"Hallo_Theo/docyardInput exists: {exists_input}")
        except Exception as e:
            logger.error(f"Failed to check existence: {e}")
    finally:
        await fs.cleanup()


if __name__ == "__main__":
    asyncio.run(test_webdav())
