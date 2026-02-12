"""Test batch processor with a sample batch."""

import asyncio
import logging
from pathlib import Path
from tempfile import TemporaryDirectory

from document_splitting_service.batch_processor import BatchProcessor
from document_splitting_service.config import SplittingConfig

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


async def create_test_batch(test_dir: Path, batch_name: str) -> Path:
    """
    Create a test batch directory with dummy TIFF files and .lock file.

    Args:
        test_dir: Parent test directory
        batch_name: Name of the batch

    Returns:
        Path to batch directory
    """
    batch_dir = test_dir / batch_name
    batch_dir.mkdir(parents=True, exist_ok=True)

    # Create dummy TIFF files (just placeholders for testing)
    # In production, these would be actual TIFF images
    for i in range(1, 4):
        tiff_file = batch_dir / f"page_{i:04d}.tif"
        # Create a minimal TIFF file (magic bytes + minimal header)
        # This creates a 1x1 pixel TIFF for testing
        tiff_bytes = bytes.fromhex(
            "49492a00"  # TIFF magic bytes (little-endian)
            "08000000"  # Offset to first IFD
            "0800"  # Number of directory entries
            "00010300010000000100000001010300010000000100000002010300010000000800000003010300010000000500000006010300010000000200000011010400010000000800000015010300010000000300000017010400010000000300000000000000"
            "ffffff"  # RGB data (white pixel)
        )
        tiff_file.write_bytes(tiff_bytes)
        logger.info(f"Created test TIFF: {tiff_file.name}")

    # Create .lock file to trigger processing
    lock_file = batch_dir / ".lock"
    lock_file.touch()
    logger.info(f"Created .lock file: {lock_file}")

    return batch_dir


async def test_batch_processor() -> None:
    """Test batch processor with temporary directory."""
    with TemporaryDirectory() as temp_dir:
        test_dir = Path(temp_dir)
        logger.info(f"Test directory: {test_dir}")

        # Create test batches
        batch1 = await create_test_batch(test_dir, "batch001")
        batch2 = await create_test_batch(test_dir, "batch002")

        logger.info("\n" + "=" * 70)
        logger.info("BATCH PROCESSOR TEST")
        logger.info("=" * 70)

        # Configure batch processor to use test directory
        config = SplittingConfig()
        config.local_input_dir = str(test_dir)
        config.local_output_dir = str(test_dir / "output")

        processor = BatchProcessor(config)

        # Override poll interval for faster testing
        processor.poll_interval = 2  # Check every 2 seconds
        processor.max_parallel_batches = 2

        logger.info(f"\nMonitoring directory: {test_dir}")
        logger.info(f"Poll interval: {processor.poll_interval}s")
        logger.info(f"Max parallel batches: {processor.max_parallel_batches}")

        # Start processor in background
        processor_task = asyncio.create_task(processor.start())

        try:
            # Let it run for 30 seconds to process batches
            logger.info("\nStarting batch processor (will run for 30 seconds)...")
            await asyncio.sleep(30)

            # Stop processor
            logger.info("\nStopping batch processor...")
            await processor.stop()

            # Check results
            logger.info("\n" + "=" * 70)
            logger.info("RESULTS")
            logger.info("=" * 70)

            for batch_dir in [batch1, batch2]:
                batch_name = batch_dir.name
                lock_file = batch_dir / ".lock"
                fertig_file = batch_dir / ".fertig"
                error_file = batch_dir / ".error"

                logger.info(f"\nBatch: {batch_name}")
                logger.info(f"  .lock exists: {lock_file.exists()}")
                logger.info(f"  .fertig exists: {fertig_file.exists()}")
                logger.info(f"  .error exists: {error_file.exists()}")

                if fertig_file.exists():
                    import json

                    result = json.loads(fertig_file.read_text())
                    logger.info(f"  Status: {result.get('status')}")
                    logger.info(f"  Pages processed: {result.get('pages_processed')}")
                    logger.info(f"  Registers detected: {result.get('registers_detected')}")
                    logger.info(f"  Processing time: {result.get('processing_time_ms')}ms")
                    logger.info(f"  Completed at: {result.get('completed_at')}")

                if error_file.exists():
                    import json

                    error = json.loads(error_file.read_text())
                    logger.info(f"  Status: {error.get('status')}")
                    logger.info(f"  Error: {error.get('error')}")
                    logger.info(f"  Retry count: {error.get('retry_count')}")
                    logger.info(f"  Failed at: {error.get('failed_at')}")

        except KeyboardInterrupt:
            logger.info("\nReceived interrupt, stopping...")
            await processor.stop()
        finally:
            processor_task.cancel()
            try:
                await processor_task
            except asyncio.CancelledError:
                pass

        logger.info("\n" + "=" * 70)
        logger.info("TEST COMPLETE")
        logger.info("=" * 70)


if __name__ == "__main__":
    asyncio.run(test_batch_processor())
