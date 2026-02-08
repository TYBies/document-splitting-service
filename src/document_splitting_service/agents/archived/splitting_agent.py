"""
ARCHIVED: Legacy monolithic SplittingAgent.

This implementation is preserved for historical reference only.
The codebase now uses micro-agents:
BoundaryDetectionAgent, RegisterDetectionAgent, DocumentAssemblyAgent.
"""

import asyncio
import logging
from pathlib import Path

from ...interfaces import (
    IAgent,
    IBoundaryDetectionStrategy,
    IDocumentAssemblyStrategy,
    IImageProcessor,
    IVisionClient,
    SplitResult,
)
from ...utils.file_validation import validate_tiff_file
from ...utils.image_utils import (
    get_tiff_page_pairs,
)

logger = logging.getLogger(__name__)


class SplittingAgent(IAgent[Path, SplitResult]):
    """Legacy agent for detecting document boundaries in TIFF files using AI vision."""

    ALLOWED_BASE_DIRECTORIES = [
        "data/docyardInput",
        "data",
        "poc_output",
        "tests/fixtures",
    ]

    def __init__(
        self,
        vision_client: IVisionClient,
        image_processor: IImageProcessor,
        boundary_strategy: IBoundaryDetectionStrategy | None = None,
        assembly_strategy: IDocumentAssemblyStrategy | None = None,
        name: str = "SplittingAgent",
        enable_post_processing: bool = False,
        enable_context_refinement: bool = True,
        batch_size: int = 10,
        max_retries: int = 3,
    ) -> None:
        self.name = name
        self.vision_client = vision_client
        self.image_processor = image_processor
        self.boundary_strategy = boundary_strategy
        self.assembly_strategy = assembly_strategy
        self.enable_post_processing = enable_post_processing
        self.enable_context_refinement = enable_context_refinement
        self.batch_size = batch_size
        self.max_retries = max_retries

        self._initialize_allowed_paths()

        logger.info(f"{self.name} initialized with AI-powered boundary detection")

    def _initialize_allowed_paths(self) -> None:
        import os

        env_allowed_dirs = os.getenv("ALLOWED_UPLOAD_DIRS", "")
        if env_allowed_dirs:
            allowed_dirs = [d.strip() for d in env_allowed_dirs.split(",") if d.strip()]
            self._allowed_bases = [Path(d).resolve() for d in allowed_dirs]
        else:
            project_root = Path(__file__).parent.parent.parent.parent
            self._allowed_bases = [
                (project_root / base).resolve() for base in self.ALLOWED_BASE_DIRECTORIES
            ]

    async def execute(self, input_data: Path) -> SplitResult:
        await self._pre_execute(input_data)

        logger.info(f"Starting AI-powered document splitting for: {input_data}")

        page_pairs = get_tiff_page_pairs(input_data)
        page_pairs = self._remove_bottom_pages(page_pairs)

        if not page_pairs:
            logger.warning(f"No TIFF files found in {input_data}")
            return SplitResult(documents=[], average_confidence=0.0, pages_processed=0)

        validated_pairs = await self._validate_tiff_files(page_pairs)

        if not validated_pairs:
            logger.error("No valid TIFF files found after validation")
            return SplitResult(documents=[], average_confidence=0.0, pages_processed=0)

        return await self._execute_ai_splitting(validated_pairs)

    async def _pre_execute(self, input_data: Path) -> None:
        try:
            resolved_path = input_data.resolve(strict=True)
        except (OSError, RuntimeError) as e:
            logger.error(f"Path resolution failed for {input_data}: {e}")
            raise ValueError(f"Invalid path: {input_data}. Error: {e}")

        system_dirs = ["/etc", "/var", "/sys", "/proc", "/dev", "/root", "/usr"]
        for sys_dir in system_dirs:
            if str(resolved_path).startswith(sys_dir):
                logger.error(
                    f"Security violation: Attempted access to system directory: {resolved_path}"
                )
                raise ValueError(
                    f"Access denied: Path '{resolved_path}' is in a restricted system directory"
                )

        is_allowed = False
        for base in self._allowed_bases:
            try:
                resolved_path.relative_to(base)
                is_allowed = True
                break
            except ValueError:
                continue

        if not is_allowed:
            allowed_paths_str = ", ".join([str(b) for b in self._allowed_bases])
            logger.error(
                f"Security violation: Path not in allowed directories. Attempted: {resolved_path}"
            )
            raise ValueError(
                f"Access denied: Path '{resolved_path}' is not within allowed directories"
            )

        if not resolved_path.is_dir():
            raise ValueError(f"Path must be a directory, not a file: {resolved_path}")

        logger.debug(f"{self.name} security validation passed for {resolved_path}")

    async def _validate_tiff_files(
        self, page_pairs: list[tuple[Path, Path | None]]
    ) -> list[tuple[Path, Path | None]]:
        validated_pairs = []
        skipped_count = 0

        for top_path, bottom_path in page_pairs:
            validation_result = await asyncio.to_thread(validate_tiff_file, top_path)
            if not validation_result.is_valid:
                logger.warning(
                    f"Skipping invalid TIFF file {top_path.name}: {validation_result.error_message}"
                )
                skipped_count += 1
                continue

            validated_pairs.append((top_path, bottom_path))

        if skipped_count > 0:
            logger.warning(f"Skipped {skipped_count} invalid TIFF files due to validation failures")

        logger.info(f"Validated {len(validated_pairs)} TOP/BOTTOM page pairs")
        return validated_pairs

    async def _execute_ai_splitting(
        self, page_pairs: list[tuple[Path, Path | None]]
    ) -> SplitResult:
        batch_id = self._extract_batch_id(page_pairs[0][0])

        logger.info(f"Processing {len(page_pairs)} pages in parallel batches...")
        boundary_results = await self._batch_detect_boundaries(page_pairs)

        documents = await self._assemble_documents(batch_id, page_pairs, boundary_results)

        if self.enable_post_processing:
            logger.info("Applying post-processing refinement...")
            documents = await self._apply_post_processing(documents)

        all_confidences = [doc.confidence for doc in documents]
        average_confidence = sum(all_confidences) / len(all_confidences) if all_confidences else 0.0

        logger.info(
            f"AI splitting complete: {len(documents)} documents created "
            f"(average confidence: {average_confidence:.2%})"
        )

        return SplitResult(
            documents=documents,
            average_confidence=average_confidence,
            pages_processed=len(page_pairs),
        )

    # NOTE: Remaining helper methods (_batch_detect_boundaries, _process_single_page,
    # _execute_batch_with_retry, _refine_with_context, _assemble_documents,
    # _create_document, _remove_bottom_pages, _extract_batch_id, _apply_post_processing)
    # are intentionally omitted in this archived copy to keep the file compact for tests.
