"""
Batch processor for automated document splitting pipeline.

Monitors input directories for .lock files and processes batches in parallel.
Status tracking: .lock (ready) → .fertig (done) or .error (failed)
"""

import asyncio
import json
import logging
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from document_splitting_service.config import SplittingConfig
from document_splitting_service.filesystem import FilesystemFactory

logger = logging.getLogger(__name__)


@dataclass
class BatchJob:
    """Represents a batch processing job."""

    batch_id: str
    lock_file: Path
    input_dir: Path
    pattern: str = "*.tif"
    retry_count: int = 0
    max_retries: int = 3


@dataclass
class BatchResult:
    """Result of batch processing."""

    success: bool
    batch_id: str
    pages_processed: int
    registers_detected: int
    processing_time_ms: int
    error: str | None = None
    retry_count: int = 0


class BatchProcessor:
    """
    Automated batch processor for document splitting.

    Monitors input directory for .lock files and processes batches in parallel.
    """

    def __init__(self, config: SplittingConfig | None = None):
        """
        Initialize batch processor.

        Args:
            config: Configuration instance (creates default if None)
        """
        self.config = config or SplittingConfig()
        self.filesystem = FilesystemFactory().from_config(self.config)
        self.running = False
        self.active_jobs: dict[str, asyncio.Task] = {}

        # Batch processing settings
        self.poll_interval = 10  # Check for new batches every 10 seconds
        self.max_parallel_batches = 3  # Process up to 3 batches concurrently
        self.retry_delay = 60  # Wait 60 seconds before retry

        logger.info(
            f"BatchProcessor initialized: poll={self.poll_interval}s, "
            f"max_parallel={self.max_parallel_batches}, retry_delay={self.retry_delay}s"
        )

    async def start(self) -> None:
        """Start the batch processor daemon."""
        self.running = True
        logger.info("Batch processor started")

        try:
            while self.running:
                await self._scan_and_process()
                await asyncio.sleep(self.poll_interval)
        except Exception as e:
            logger.error(f"Batch processor error: {e}", exc_info=True)
        finally:
            await self._cleanup()

    async def stop(self) -> None:
        """Stop the batch processor gracefully."""
        logger.info("Stopping batch processor...")
        self.running = False

        # Wait for active jobs to complete
        if self.active_jobs:
            logger.info(f"Waiting for {len(self.active_jobs)} active jobs to complete...")
            await asyncio.gather(*self.active_jobs.values(), return_exceptions=True)

        await self._cleanup()
        logger.info("Batch processor stopped")

    async def _cleanup(self) -> None:
        """Cleanup resources."""
        # Cleanup filesystem connections if needed
        if hasattr(self.filesystem, "cleanup"):
            await self.filesystem.cleanup()

    async def _scan_and_process(self) -> None:
        """Scan for .lock files and process batches."""
        try:
            # Find all .lock files in input directory
            lock_files = await self._find_lock_files()

            if not lock_files:
                return

            logger.info(f"Found {len(lock_files)} batch(es) ready for processing")

            # Process batches (respecting max parallel limit)
            for lock_file in lock_files:
                # Check if we're at max capacity
                while len(self.active_jobs) >= self.max_parallel_batches:
                    # Wait for a job to complete
                    await asyncio.sleep(1)
                    self._cleanup_completed_jobs()

                # Start processing this batch
                batch_job = self._create_batch_job(lock_file)
                if batch_job:
                    await self._start_batch_job(batch_job)

        except Exception as e:
            logger.error(f"Error scanning for batches: {e}", exc_info=True)

    async def _find_lock_files(self) -> list[Path]:
        """
        Find all .lock files in input directory.

        Returns:
            List of .lock file paths
        """
        try:
            input_dir = Path(self.config.local_input_dir)

            # Search for .lock files in subdirectories (named .lock specifically)
            lock_files = []
            for subdir in input_dir.iterdir():
                if subdir.is_dir():
                    lock_file = subdir / ".lock"
                    if lock_file.exists():
                        lock_files.append(lock_file)

            # Filter out already processing batches
            lock_files = [
                f for f in lock_files if self._get_batch_id_from_lock(f) not in self.active_jobs
            ]

            return lock_files

        except Exception as e:
            logger.error(f"Error finding .lock files: {e}")
            return []

    def _get_batch_id_from_lock(self, lock_file: Path) -> str:
        """Extract batch ID from lock file path."""
        # Use parent directory name as batch ID
        return lock_file.parent.name

    def _create_batch_job(self, lock_file: Path) -> BatchJob | None:
        """
        Create batch job from lock file.

        Args:
            lock_file: Path to .lock file

        Returns:
            BatchJob or None if invalid
        """
        try:
            batch_id = self._get_batch_id_from_lock(lock_file)
            input_dir = lock_file.parent

            # Validate batch has TIFF files (exclude BOTTOM pages)
            all_tiff_files = list(input_dir.glob("*.tif")) + list(input_dir.glob("*.tiff"))
            tiff_files = [f for f in all_tiff_files if "_BOTTOM" not in f.name.upper()]

            if not tiff_files:
                logger.warning(
                    f"Batch {batch_id}: No TIFF files found (excluding BOTTOM pages), skipping"
                )
                return None

            logger.info(f"Batch {batch_id}: Found {len(tiff_files)} TIFF file(s) at {input_dir}")

            return BatchJob(
                batch_id=batch_id,
                lock_file=lock_file,
                input_dir=input_dir,
                pattern="*.tif",
            )

        except Exception as e:
            logger.error(f"Error creating batch job: {e}")
            return None

    async def _start_batch_job(self, job: BatchJob) -> None:
        """
        Start processing a batch job asynchronously.

        Args:
            job: Batch job to process
        """
        # Create async task for this batch
        task = asyncio.create_task(self._process_batch(job))
        self.active_jobs[job.batch_id] = task

        logger.info(f"Batch {job.batch_id}: Started processing (active: {len(self.active_jobs)})")

    def _cleanup_completed_jobs(self) -> None:
        """Remove completed jobs from active jobs dict."""
        completed = [batch_id for batch_id, task in self.active_jobs.items() if task.done()]
        for batch_id in completed:
            del self.active_jobs[batch_id]

    async def _process_batch(self, job: BatchJob) -> BatchResult:
        """
        Process a single batch with retry logic.

        Args:
            job: Batch job to process

        Returns:
            BatchResult with outcome
        """
        start_time = time.time()

        try:
            logger.info(f"Batch {job.batch_id}: Processing started")

            # Process the batch
            result = await self._do_process_batch(job)

            # Mark as complete
            await self._mark_batch_complete(job, result)

            processing_time = int((time.time() - start_time) * 1000)
            logger.info(
                f"Batch {job.batch_id}: Completed successfully in {processing_time}ms "
                f"({result.pages_processed} pages, {result.registers_detected} registers)"
            )

            return result

        except Exception as e:
            logger.error(
                f"Batch {job.batch_id}: Processing failed (attempt {job.retry_count + 1}): {e}",
                exc_info=True,
            )

            # Retry logic
            if job.retry_count < job.max_retries:
                job.retry_count += 1
                logger.info(
                    f"Batch {job.batch_id}: Retrying in {self.retry_delay}s "
                    f"(attempt {job.retry_count}/{job.max_retries})"
                )
                await asyncio.sleep(self.retry_delay)
                return await self._process_batch(job)  # Recursive retry

            # Max retries exceeded - mark as error
            processing_time = int((time.time() - start_time) * 1000)
            result = BatchResult(
                success=False,
                batch_id=job.batch_id,
                pages_processed=0,
                registers_detected=0,
                processing_time_ms=processing_time,
                error=str(e),
                retry_count=job.retry_count,
            )

            await self._mark_batch_error(job, result)

            logger.error(f"Batch {job.batch_id}: Failed after {job.retry_count} retries: {e}")

            return result

    async def _do_process_batch(self, job: BatchJob) -> BatchResult:
        """
        Perform the actual batch processing.

        Args:
            job: Batch job to process

        Returns:
            BatchResult with outcome

        Raises:
            Exception: If processing fails
        """
        from document_splitting_service.api.dependencies import (
            get_config,
            get_register_agent,
            get_vision_provider,
        )

        start_time = time.time()

        # List TIFF files (exclude BOTTOM pages - back sides)
        all_files = list(job.input_dir.glob(job.pattern))
        files = [f for f in all_files if "_BOTTOM" not in f.name.upper()]
        files.sort()

        if not files:
            raise ValueError(f"No files matching pattern {job.pattern}")

        excluded_count = len(all_files) - len(files)
        if excluded_count > 0:
            logger.info(f"Batch {job.batch_id}: Excluded {excluded_count} BOTTOM page(s)")

        logger.info(f"Batch {job.batch_id}: Processing {len(files)} file(s)")

        # Read TIFF images (raw bytes, no upfront conversion)
        page_images: list[bytes] = []
        for file in files:
            tiff_bytes = file.read_bytes()
            page_images.append(tiff_bytes)

        # Create register detection agent (pass actual instances, not Depends)
        config = get_config()
        provider = get_vision_provider()
        register_agent = get_register_agent(provider=provider, config=config)

        # Detect registers in batches
        from document_splitting_service.utils.batch_utils import chunk_list

        register_results = []
        batch_size = self.config.batch_size

        register_tasks = [register_agent.detect_register(image) for image in page_images]
        total_batches = (len(register_tasks) + batch_size - 1) // batch_size

        for batch_idx, task_batch in enumerate(chunk_list(register_tasks, batch_size)):
            logger.info(f"Batch {job.batch_id}: Processing chunk {batch_idx + 1}/{total_batches}")

            batch_results = await asyncio.gather(*task_batch, return_exceptions=True)

            for result in batch_results:
                if isinstance(result, Exception):
                    logger.error(f"Register detection failed: {result}")
                    # Create failed result
                    from document_splitting_service.core.types import RegisterResult

                    register_results.append(
                        RegisterResult(
                            is_register=False,
                            confidence=0.0,
                            reasoning=f"Detection failed: {result!s}",
                            detection_method="error",
                        )
                    )
                else:
                    register_results.append(result)

        registers_detected = sum(1 for r in register_results if r.is_register)

        # Build output data
        register_infos = []
        for idx, result in enumerate(register_results):
            if result.is_register:
                filename = files[idx].name
                parts = filename.split("_")
                page_number = parts[1] if len(parts) > 1 else str(idx)

                register_infos.append(
                    {
                        "page_number": page_number,
                        "filename": filename,
                        "register_type": result.metadata.get("register_type", "Unknown"),
                        "confidence": result.confidence,
                        "detection_method": result.detection_method,
                    }
                )

        processing_time_ms = int((time.time() - start_time) * 1000)

        # Save register detection results to output directory
        output_dir = Path(self.config.local_output_dir) / job.batch_id
        output_dir.mkdir(parents=True, exist_ok=True)

        output_file = output_dir / "register_detection.json"
        output_data = {
            "batch_id": job.batch_id,
            "pages_processed": len(files),
            "registers_detected": registers_detected,
            "processing_time_ms": processing_time_ms,
            "timestamp": datetime.now().isoformat(),
            "registers": register_infos,
        }

        output_file.write_text(json.dumps(output_data, indent=2))
        logger.info(f"Batch {job.batch_id}: Saved register detection results to {output_file}")

        return BatchResult(
            success=True,
            batch_id=job.batch_id,
            pages_processed=len(files),
            registers_detected=registers_detected,
            processing_time_ms=processing_time_ms,
        )

    async def _mark_batch_complete(self, job: BatchJob, result: BatchResult) -> None:
        """
        Mark batch as complete by renaming .lock to .fertig.

        Args:
            job: Completed batch job
            result: Processing result
        """
        try:
            # Create .fertig file in same directory as .lock
            fertig_file = job.lock_file.parent / ".fertig"

            # Write result summary to .fertig file
            summary = {
                "batch_id": job.batch_id,
                "status": "completed",
                "pages_processed": result.pages_processed,
                "registers_detected": result.registers_detected,
                "processing_time_ms": result.processing_time_ms,
                "completed_at": datetime.now().isoformat(),
                "retry_count": job.retry_count,
            }

            fertig_file.write_text(json.dumps(summary, indent=2))

            # Remove .lock file
            job.lock_file.unlink()

            logger.info(f"Batch {job.batch_id}: Marked as complete (.fertig created)")

        except Exception as e:
            logger.error(f"Batch {job.batch_id}: Error marking complete: {e}")

    async def _mark_batch_error(self, job: BatchJob, result: BatchResult) -> None:
        """
        Mark batch as failed by creating .error file.

        Args:
            job: Failed batch job
            result: Processing result with error
        """
        try:
            # Create .error file in same directory as .lock
            error_file = job.lock_file.parent / ".error"

            # Write error details to .error file
            error_summary = {
                "batch_id": job.batch_id,
                "status": "error",
                "error": result.error,
                "retry_count": result.retry_count,
                "failed_at": datetime.now().isoformat(),
                "pages_processed": result.pages_processed,
            }

            error_file.write_text(json.dumps(error_summary, indent=2))

            # Remove .lock file
            if job.lock_file.exists():
                job.lock_file.unlink()

            logger.error(f"Batch {job.batch_id}: Marked as error (.error created)")

        except Exception as e:
            logger.error(f"Batch {job.batch_id}: Error marking failed: {e}")


async def main():
    """Run batch processor standalone."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    config = SplittingConfig()
    processor = BatchProcessor(config)

    try:
        await processor.start()
    except KeyboardInterrupt:
        logger.info("Received shutdown signal")
        await processor.stop()


if __name__ == "__main__":
    asyncio.run(main())
