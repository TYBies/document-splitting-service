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
from document_splitting_service.providers import ProviderFactory
from document_splitting_service.utils.image_utils import filter_bottom_tiff_files

logger = logging.getLogger(__name__)


@dataclass
class BatchJob:
    """Represents a batch processing job."""

    batch_id: str
    lock_file: str
    input_dir: str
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

        # Input/output roots (relative for WebDAV, absolute for local output)
        if self.config.filesystem_type == "webdav":
            self.input_root = self.config.webdav_input_dir
            self.output_root = self.config.webdav_output_dir
        else:
            # Local filesystem: input is rooted at LocalFilesystem base_path
            self.input_root = ""
            self.output_root = self.config.local_output_dir

        # Batch processing settings
        self.poll_interval = self.config.batch_poll_interval_seconds
        self.poll_enabled = self.config.batch_poll_enabled
        self.max_parallel_batches = 3  # Process up to 3 batches concurrently
        self.retry_delay = 60  # Wait 60 seconds before retry

        logger.info(
            f"BatchProcessor initialized: poll={self.poll_interval}s, "
            f"poll_enabled={self.poll_enabled}, max_parallel={self.max_parallel_batches}, "
            f"retry_delay={self.retry_delay}s"
        )

    async def start(self) -> None:
        """Start the batch processor daemon."""
        self.running = True
        logger.info("Batch processor started")

        if not self.poll_enabled:
            logger.info("Batch polling disabled; running single scan and exiting")
            try:
                await self._scan_and_process()
                if self.active_jobs:
                    logger.info(f"Waiting for {len(self.active_jobs)} active jobs to complete...")
                    await asyncio.gather(*self.active_jobs.values(), return_exceptions=True)
            except Exception as e:
                logger.error(f"Batch processor error: {e}", exc_info=True)
            finally:
                await self._cleanup()
            return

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

    def _join(self, *parts: str) -> str:
        """Join path components using the filesystem helper if available."""
        if hasattr(self.filesystem, "join_paths"):
            return self.filesystem.join_paths(*parts)
        return str(Path(*parts))

    def _build_output_dir(self, batch_id: str) -> str:
        """Build output directory path for the current filesystem."""
        if self.config.filesystem_type == "webdav":
            return self._join(self.output_root, batch_id)
        output_root = Path(self.output_root)
        if not output_root.is_absolute():
            output_root = (Path.cwd() / output_root).resolve()
        return str(output_root / batch_id)

    def _build_output_file(self, output_dir: str, filename: str) -> str:
        """Build output file path for the current filesystem."""
        if self.config.filesystem_type == "webdav":
            return self._join(output_dir, filename)
        return str(Path(output_dir) / filename)

    def _get_provider(self):
        """
        Create an LLM provider based on this instance's config.

        Falls back to a NoOp provider if the configured provider is unavailable.
        """
        if ProviderFactory.is_provider_available(self.config.llm_provider, self.config):
            return ProviderFactory.create_provider(self.config)

        logger.warning(
            f"Configured provider '{self.config.llm_provider}' unavailable; using NoOp provider"
        )

        from document_splitting_service.core.types import BoundaryResult

        class _NoOpProvider:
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

        return _NoOpProvider()

    async def _scan_and_process(self) -> None:
        """Scan for .lock files and process batches."""
        try:
            # Always cleanup completed jobs so batches can be re-processed
            self._cleanup_completed_jobs()

            # Find all .lock files in input directory
            lock_files = await self._find_lock_files()

            if not lock_files:
                return

            logger.info(f"Found {len(lock_files)} batch(es) ready for processing")

            # Process batches (respecting max parallel limit)
            for lock_entry in lock_files:
                # Check if we're at max capacity
                while len(self.active_jobs) >= self.max_parallel_batches:
                    # Wait for a job to complete
                    await asyncio.sleep(1)
                    self._cleanup_completed_jobs()

                # Start processing this batch
                batch_job = await self._create_batch_job(lock_entry)
                if batch_job:
                    await self._start_batch_job(batch_job)

        except Exception as e:
            logger.error(f"Error scanning for batches: {e}", exc_info=True)

    async def _find_lock_files(self) -> list[tuple[str, str, str]]:
        """
        Find all .lock files in input directory.

        Returns:
            List of tuples (batch_id, lock_file_path, input_dir_path)
        """
        try:
            # List entries under the input root
            entries = await self.filesystem.list_directory(self.input_root)

            lock_entries: list[tuple[str, str, str]] = []
            for entry in entries:
                input_dir = self._join(self.input_root, entry)

                if not await self.filesystem.is_directory(input_dir):
                    continue

                lock_file = self._join(input_dir, ".lock")
                if not await self.filesystem.exists(lock_file):
                    continue

                batch_id = entry
                if batch_id in self.active_jobs:
                    continue

                lock_entries.append((batch_id, lock_file, input_dir))

            return lock_entries

        except Exception as e:
            logger.error(f"Error finding .lock files: {e}")
            return []

    async def _create_batch_job(self, lock_entry: tuple[str, str, str]) -> BatchJob | None:
        """
        Create batch job from lock file entry.

        Args:
            lock_entry: Tuple of (batch_id, lock_file_path, input_dir_path)

        Returns:
            BatchJob or None if invalid
        """
        try:
            batch_id, lock_file, input_dir = lock_entry

            # Validate batch has TIFF files (input is always .tif)
            tiff_files = await self.filesystem.list_directory(input_dir, pattern="*.tif")
            tiff_files, removed = filter_bottom_tiff_files(tiff_files)
            if removed:
                logger.info(f"Batch {batch_id}: Filtered {removed} bottom .tif file(s)")
            if not tiff_files:
                logger.warning(f"Batch {batch_id}: No non-bottom .tif files found, skipping")
                return None

            logger.info(f"Batch {batch_id}: Found {len(tiff_files)} .tif file(s) at {input_dir}")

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
        logger.info(f"Batch {job.batch_id}: Processing started")

        last_error: Exception | None = None
        for attempt in range(job.max_retries + 1):
            try:
                result = await self._do_process_batch(job)

                # Mark as complete
                await self._mark_batch_complete(job, result)

                processing_time = int((time.time() - start_time) * 1000)
                logger.info(
                    f"Batch {job.batch_id}: Completed successfully in {processing_time}ms "
                    f"({result.pages_processed} pages, {result.registers_detected} registers)"
                )

                job.retry_count = attempt
                return result

            except Exception as e:
                last_error = e
                logger.error(
                    f"Batch {job.batch_id}: Processing failed (attempt {attempt + 1}): {e}",
                    exc_info=True,
                )

                if attempt < job.max_retries:
                    job.retry_count = attempt + 1
                    logger.info(
                        f"Batch {job.batch_id}: Retrying in {self.retry_delay}s "
                        f"(attempt {job.retry_count}/{job.max_retries})"
                    )
                    await asyncio.sleep(self.retry_delay)
                    continue
                break

        # Max retries exceeded - mark as error
        processing_time = int((time.time() - start_time) * 1000)
        result = BatchResult(
            success=False,
            batch_id=job.batch_id,
            pages_processed=0,
            registers_detected=0,
            processing_time_ms=processing_time,
            error=str(last_error) if last_error else "Unknown error",
            retry_count=job.retry_count,
        )

        await self._mark_batch_error(job, result)

        logger.error(
            f"Batch {job.batch_id}: Failed after {job.retry_count} retries: {result.error}"
        )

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
        from document_splitting_service.api.dependencies import get_register_agent

        start_time = time.time()

        # List TIFF files (input is always .tif)
        files = await self.filesystem.list_directory(job.input_dir, pattern=job.pattern)
        files, removed = filter_bottom_tiff_files(files)
        if removed:
            logger.info(f"Batch {job.batch_id}: Filtered {removed} bottom .tif file(s)")
        files.sort()

        if not files:
            raise ValueError(f"No files matching pattern {job.pattern} after filtering")

        logger.info(f"Batch {job.batch_id}: Processing {len(files)} file(s)")

        # Read TIFF images (raw bytes, no upfront conversion)
        page_images: list[bytes] = []
        for filename in files:
            file_path = self._join(job.input_dir, filename)
            tiff_bytes = await self.filesystem.read_bytes(file_path)
            page_images.append(tiff_bytes)

        # Create register detection agent using this instance's config
        config = self.config
        provider = self._get_provider()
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
                if isinstance(result, BaseException):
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

        # Build output data — exclude page 0000 (Deckblatt / cover page)
        register_infos = []
        deckblatt_info = None
        for idx, result in enumerate(register_results):
            if result.is_register:
                filename = files[idx]
                parts = filename.split("_")
                page_number = parts[1] if len(parts) > 1 else str(idx)

                # Page 0000 is always the cover page (Deckblatt), not a register
                if page_number.startswith("0000"):
                    deckblatt_info = {
                        "page_number": page_number,
                        "filename": filename,
                        "confidence": result.confidence,
                        "detection_method": result.detection_method,
                    }
                    logger.info(
                        f"Batch {job.batch_id}: Page {page_number} identified as "
                        f"Deckblatt (cover page), excluding from registers"
                    )
                    continue

                register_infos.append(
                    {
                        "page_number": page_number,
                        "filename": filename,
                        "register_type": result.metadata.get("register_type", "Unknown"),
                        "confidence": result.confidence,
                        "detection_method": result.detection_method,
                    }
                )

        # Recount after excluding Deckblatt
        registers_detected = len(register_infos)
        processing_time_ms = int((time.time() - start_time) * 1000)

        # Save register detection results to output directory
        output_dir = self._build_output_dir(job.batch_id)
        await self.filesystem.create_directory(output_dir)

        output_file = self._build_output_file(output_dir, "register_detection.json")
        output_data: dict = {
            "batch_id": job.batch_id,
            "pages_processed": len(files),
            "registers_detected": registers_detected,
            "processing_time_ms": processing_time_ms,
            "timestamp": datetime.now().isoformat(),
            "registers": register_infos,
        }
        if deckblatt_info:
            output_data["deckblatt"] = deckblatt_info
        await self.filesystem.write_text(output_file, json.dumps(output_data, indent=2))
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
            fertig_file = self._join(job.input_dir, ".fertig")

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

            await self.filesystem.write_text(fertig_file, json.dumps(summary, indent=2))

            # Remove .lock file
            await self.filesystem.delete(job.lock_file)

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
            error_file = self._join(job.input_dir, ".error")

            # Write error details to .error file
            error_summary = {
                "batch_id": job.batch_id,
                "status": "error",
                "error": result.error,
                "retry_count": result.retry_count,
                "failed_at": datetime.now().isoformat(),
                "pages_processed": result.pages_processed,
            }

            await self.filesystem.write_text(error_file, json.dumps(error_summary, indent=2))

            # Remove .lock file
            if await self.filesystem.exists(job.lock_file):
                await self.filesystem.delete(job.lock_file)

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
