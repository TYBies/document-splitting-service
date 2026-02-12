"""
FastAPI application for document-splitting-service.

Production-ready REST API for document splitting with:
- Micro-agent architecture
- Pluggable filesystem backends (local, WebDAV)
- Error handling and logging
- Health checks
"""

import asyncio
import logging
import time
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from document_splitting_service import __version__
from document_splitting_service.agents import (
    BoundaryDetectionAgent,
    DocumentAssemblyAgent,
    RegisterDetectionAgent,
)
from document_splitting_service.api.dependencies import (
    get_assembly_agent,
    get_boundary_agent,
    get_config,
    get_filesystem,
    get_register_agent,
)
from document_splitting_service.api.models import (
    DocumentInfo,
    ErrorResponse,
    HealthResponse,
    RegisterInfo,
    RegisterSplitResponse,
    SplitRequest,
    SplitResponse,
)
from document_splitting_service.config import SplittingConfig
from document_splitting_service.filesystem import FilesystemFactory, FilesystemStrategy
from document_splitting_service.strategies.base import BoundaryResult, RegisterResult
from document_splitting_service.utils.batch_utils import chunk_list
from document_splitting_service.utils.image_utils import (
    convert_tiff_bytes_to_png_bytes,
    filter_bottom_tiff_files,
)

logger = logging.getLogger(__name__)


def _is_within_path(child: Path, parent: Path) -> bool:
    """Return True if child is within parent directory."""
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def _validate_local_input_path(input_path: str, config: SplittingConfig) -> None:
    """Validate local input path against traversal and allow-list rules."""
    path_obj = Path(input_path)
    if path_obj.is_absolute():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="input_path must be relative for local filesystem",
        )
    if ".." in path_obj.parts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="input_path must not contain '..' path segments",
        )

    base_dir = Path(config.local_input_dir).resolve()
    resolved = (base_dir / path_obj).resolve()

    if not _is_within_path(resolved, base_dir):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="input_path resolves outside configured local input directory",
        )

    allowed_dirs = config.allowed_upload_dirs
    if isinstance(allowed_dirs, str):
        allowed_dirs = [d.strip() for d in allowed_dirs.split(",") if d.strip()]

    if allowed_dirs:
        allowed_paths: list[Path] = []
        for raw_dir in allowed_dirs:
            dir_path = Path(raw_dir)
            if not dir_path.is_absolute():
                dir_path = (base_dir / dir_path).resolve()
            else:
                dir_path = dir_path.resolve()
            allowed_paths.append(dir_path)

        if not any(_is_within_path(resolved, allowed) for allowed in allowed_paths):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="input_path is not within allowed upload directories",
            )


# Create FastAPI app
app = FastAPI(
    title="Document Splitting Service",
    description="Micro-agent based document splitting with pluggable storage",
    version=__version__,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Global exception handler for unhandled errors."""
    logger.error(f"Unhandled exception: {exc}", exc_info=exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ErrorResponse(
            error="InternalServerError",
            message=str(exc),
            details={"type": type(exc).__name__},
        ).model_dump(),
    )


@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check(config: SplittingConfig = Depends(get_config)):
    """
    Health check endpoint.

    Returns service status, version, and configuration.
    """
    # Check which providers are available
    providers_status = {
        "mistral": bool(config.mistral_api_key),
        "openai": bool(config.openai_api_key),
        "ollama": True,  # Always available if configured
        "lmstudio": True,  # Always available if configured
    }

    return HealthResponse(
        status="healthy",
        version=__version__,
        providers=providers_status,
        filesystem=config.filesystem_type,
    )


@app.get("/", tags=["System"])
async def root():
    """Root endpoint with service information."""
    return {
        "service": "Document Splitting Service",
        "version": __version__,
        "docs": "/docs",
        "health": "/health",
    }


@app.post(
    "/api/v1/split",
    response_model=SplitResponse,
    status_code=status.HTTP_200_OK,
    tags=["Splitting"],
)
async def split_documents(
    request: SplitRequest,
    config: SplittingConfig = Depends(get_config),
    filesystem: FilesystemStrategy = Depends(get_filesystem),
    boundary_agent: BoundaryDetectionAgent = Depends(get_boundary_agent),
    register_agent: RegisterDetectionAgent = Depends(get_register_agent),
    assembly_agent: DocumentAssemblyAgent = Depends(get_assembly_agent),
):
    """
    Split documents using micro-agent pipeline.

    This endpoint:
    1. Reads documents from filesystem (local or WebDAV)
    2. Detects document boundaries using vision AI
    3. Detects separator/register pages
    4. Assembles pages into logical documents
    5. Returns split results

    Args:
        request: Split request with batch_id and input_path
        config: Application configuration (injected)
        filesystem: Filesystem instance (injected)
        boundary_agent: Boundary detection agent (injected)
        register_agent: Register detection agent (injected)
        assembly_agent: Document assembly agent (injected)

    Returns:
        SplitResponse with document information

    Raises:
        HTTPException: If processing fails
    """
    start_time = time.time()
    logger.info(f"Starting split operation for batch {request.batch_id}")

    try:
        # Enforce assembly availability
        if not config.agent_assembly_enabled:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Document assembly agent is disabled in configuration",
            )

        # Override filesystem per request if specified
        if request.filesystem_type and request.filesystem_type != config.filesystem_type:
            try:
                filesystem = FilesystemFactory().from_config(
                    config, filesystem_type=request.filesystem_type
                )
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=str(exc),
                ) from exc

        # Validate input path safety for local filesystem
        if getattr(filesystem, "filesystem_type", None) == "local":
            _validate_local_input_path(request.input_path, config)

        # 1. List files from filesystem
        logger.info(f"Listing files from {request.input_path} with pattern {request.pattern}")
        files = await filesystem.list_directory(request.input_path, pattern=request.pattern)
        files, removed = filter_bottom_tiff_files(files)
        if removed:
            logger.info(f"Filtered {removed} bottom .tif file(s) from input list")

        if not files:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No files found in {request.input_path} matching pattern {request.pattern}",
            )

        logger.info(f"Found {len(files)} files to process")

        # Sort files for consistent processing
        files.sort()

        # 2. Read all page images and convert TIFF to PNG
        logger.info("Reading page images...")
        from document_splitting_service.utils.image_utils import convert_tiff_bytes_to_png_bytes

        page_images: list[bytes] = []
        page_paths: list[Path] = []

        for file in files:
            file_path = filesystem.join_paths(request.input_path, file)
            tiff_bytes = await filesystem.read_bytes(file_path)

            # Convert TIFF to PNG for Mistral API compatibility
            try:
                png_bytes = convert_tiff_bytes_to_png_bytes(tiff_bytes)
                page_images.append(png_bytes)
                page_paths.append(Path(file))
            except (OSError, ValueError) as e:
                logger.error(f"Failed to convert {file} to PNG: {e}")
                # Skip invalid images
                continue

        logger.info(f"Loaded {len(page_images)} page images (converted TIFF→PNG)")

        # 3. Detect boundaries IN BATCHES (parallel)
        logger.info(f"Detecting document boundaries in batches of {config.batch_size}...")
        boundary_results: list[BoundaryResult] = []

        # Create all boundary detection tasks
        boundary_tasks = [
            boundary_agent.detect_boundary(
                current_image=page_images[i],
                next_image=page_images[i + 1],
            )
            for i in range(len(page_images) - 1)
        ]

        # Process in batches
        total_boundary_batches = (len(boundary_tasks) + config.batch_size - 1) // config.batch_size
        for batch_idx, task_batch in enumerate(chunk_list(boundary_tasks, config.batch_size)):
            logger.info(
                f"Processing boundary batch {batch_idx + 1}/{total_boundary_batches} "
                f"({len(task_batch)} page pairs)"
            )

            # Execute batch in parallel
            batch_results = await asyncio.gather(*task_batch, return_exceptions=True)

            # Handle results and errors
            for i, result in enumerate(batch_results):
                if isinstance(result, BaseException):
                    logger.error(
                        f"Boundary detection failed for page pair {batch_idx * config.batch_size + i}: {result}"
                    )
                    # Fallback to safe default (no boundary)
                    boundary_results.append(
                        BoundaryResult(
                            is_boundary=False,
                            confidence=0.0,
                            reasoning=f"Detection failed: {result!s}",
                            detection_method="error",
                            metadata={"error": str(result)},
                        )
                    )
                else:
                    boundary_results.append(result)

        logger.info(
            f"Boundary detection complete: {sum(1 for r in boundary_results if r.is_boundary)} boundaries detected"
        )

        # 4. Detect registers IN BATCHES (parallel)
        logger.info(f"Detecting register pages in batches of {config.batch_size}...")
        register_results: list[RegisterResult] = []

        # Create all register detection tasks
        register_tasks = [register_agent.detect_register(image) for image in page_images]

        # Process in batches
        total_register_batches = (len(register_tasks) + config.batch_size - 1) // config.batch_size
        for reg_batch_idx, reg_task_batch in enumerate(
            chunk_list(register_tasks, config.batch_size)
        ):
            logger.info(
                f"Processing register batch {reg_batch_idx + 1}/{total_register_batches} "
                f"({len(reg_task_batch)} pages)"
            )

            reg_batch_results = await asyncio.gather(*reg_task_batch, return_exceptions=True)

            for i, reg_result in enumerate(reg_batch_results):
                if isinstance(reg_result, BaseException):
                    logger.error(
                        f"Register detection failed for page {reg_batch_idx * config.batch_size + i}: {reg_result}"
                    )
                    register_results.append(
                        RegisterResult(
                            is_register=False,
                            confidence=0.0,
                            reasoning=f"Detection failed: {reg_result!s}",
                            detection_method="error",
                            metadata={"error": str(reg_result)},
                        )
                    )
                else:
                    register_results.append(reg_result)

        register_count = sum(1 for r in register_results if r.is_register)
        logger.info(f"Register detection complete: {register_count} separator pages detected")

        # 5. Assemble documents
        logger.info("Assembling documents...")
        split_result = await assembly_agent.assemble_documents(
            pages=page_paths,
            boundary_results=boundary_results,
            register_results=register_results,
            batch_id=request.batch_id,
        )

        logger.info(
            f"Assembly complete: {split_result.document_count} documents, "
            f"avg confidence: {split_result.average_confidence:.2%}"
        )

        # 6. Create response
        processing_time_ms = int((time.time() - start_time) * 1000)

        documents_info = [
            DocumentInfo(
                id=doc.id or "",
                page_count=doc.page_count,
                confidence=doc.confidence,
                has_register=doc.has_register,
                pages=[page.path.name if page.path else "" for page in doc.pages],
            )
            for doc in split_result.documents
        ]

        response = SplitResponse(
            batch_id=request.batch_id,
            document_count=split_result.document_count,
            pages_processed=split_result.pages_processed,
            average_confidence=split_result.average_confidence,
            documents=documents_info,
            processing_time_ms=processing_time_ms,
            metadata={
                "filesystem_type": config.filesystem_type,
                "boundary_count": len(boundary_results),
                "register_count": register_count,
                "input_path": request.input_path,
            },
        )

        logger.info(
            f"Split operation complete for batch {request.batch_id}: "
            f"{split_result.document_count} documents in {processing_time_ms}ms"
        )

        return response

    except HTTPException:
        # Re-raise HTTP exceptions
        raise

    except FileNotFoundError as e:
        logger.error(f"File not found: {e}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )

    except Exception as e:
        logger.error(f"Split operation failed: {e}", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Split operation failed: {e!s}",
        )


@app.post(
    "/api/v1/split-by-registers",
    response_model=RegisterSplitResponse,
    status_code=status.HTTP_200_OK,
    tags=["Splitting"],
    summary="Split documents by register/separator pages",
)
async def split_documents_by_registers(
    request: SplitRequest,
    config: SplittingConfig = Depends(get_config),
    filesystem: FilesystemStrategy = Depends(get_filesystem),
    register_agent: RegisterDetectionAgent = Depends(get_register_agent),
):
    """
    Split documents using register/separator detection only.

    Registers are excluded from document pages. Each register splits the batch.
    Returns the register filenames and extracted info as JSON.
    """
    start_time = time.time()
    logger.info(f"Starting register-based split for batch {request.batch_id}")

    try:
        if not config.agent_register_detection_enabled:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Register detection agent is disabled in configuration",
            )

        # Override filesystem per request if specified
        if request.filesystem_type and request.filesystem_type != config.filesystem_type:
            try:
                filesystem = FilesystemFactory().from_config(
                    config, filesystem_type=request.filesystem_type
                )
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=str(exc),
                ) from exc

        # Validate input path safety for local filesystem
        if getattr(filesystem, "filesystem_type", None) == "local":
            _validate_local_input_path(request.input_path, config)

        logger.info(f"Listing files from {request.input_path} with pattern {request.pattern}")
        files = await filesystem.list_directory(request.input_path, pattern=request.pattern)
        files, removed = filter_bottom_tiff_files(files)
        if removed:
            logger.info(f"Filtered {removed} bottom .tif file(s) from input list")

        if not files:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No files found in {request.input_path} matching pattern {request.pattern}",
            )

        files.sort()

        # Read TIFF images (no upfront conversion for performance)
        # Dimension detection works with raw TIFF bytes
        # Only convert to PNG when needed for vision extraction
        page_images: list[bytes] = []
        page_paths: list[Path] = []
        skipped_files: list[str] = []

        for file in files:
            file_path = filesystem.join_paths(request.input_path, file)
            try:
                tiff_bytes = await filesystem.read_bytes(file_path)
                page_images.append(tiff_bytes)  # Store TIFF bytes directly
                page_paths.append(Path(file))
            except Exception as e:
                logger.error(f"Failed to read {file}: {e}")
                skipped_files.append(file)
                continue

        if not page_images:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No valid TIFF images could be read",
            )

        # Detect registers IN BATCHES (parallel)
        logger.info(f"Detecting register pages in batches of {config.batch_size}...")
        register_results: list[RegisterResult] = []

        # Create all register detection tasks
        register_tasks = [register_agent.detect_register(image) for image in page_images]

        # Process in batches
        total_register_batches = (len(register_tasks) + config.batch_size - 1) // config.batch_size
        for batch_idx, task_batch in enumerate(chunk_list(register_tasks, config.batch_size)):
            logger.info(
                f"Processing register batch {batch_idx + 1}/{total_register_batches} "
                f"({len(task_batch)} pages)"
            )

            batch_results = await asyncio.gather(*task_batch, return_exceptions=True)

            for i, result in enumerate(batch_results):
                if isinstance(result, BaseException):
                    logger.error(
                        f"Register detection failed for page {batch_idx * config.batch_size + i}: {result}"
                    )
                    register_results.append(
                        RegisterResult(
                            is_register=False,
                            confidence=0.0,
                            reasoning=f"Detection failed: {result!s}",
                            detection_method="error",
                            metadata={"error": str(result)},
                        )
                    )
                else:
                    register_results.append(result)

        logger.info(
            f"Register detection complete: {len([r for r in register_results if r.is_register])} separator pages detected"
        )

        # Build register info list with vision text extraction if enabled
        register_infos: list[RegisterInfo] = []
        from document_splitting_service.providers.factory import ProviderFactory
        from document_splitting_service.strategies.vision_register import VisionRegisterStrategy

        vision_strategy = None
        if config.strategy_vision_enabled:
            # Create provider for vision strategy
            provider = ProviderFactory.create_provider(
                config, provider_override=config.strategy_vision_provider
            )
            vision_strategy = VisionRegisterStrategy(provider)
            logger.info("Vision strategy enabled - extracting text from registers")

        for idx, result in enumerate(register_results):
            if result.is_register:
                filename = page_paths[idx].name

                # Extract page number from filename (e.g., "0005_0035_TOP.tif" -> "0035")
                parts = filename.split("_")
                page_number = parts[1] if len(parts) > 1 else "unknown"

                # Get register type from metadata
                register_type = result.metadata.get("register_type", "Unknown")

                # Extract text using vision if enabled
                notes = ""
                if vision_strategy:
                    try:
                        logger.info(f"Extracting text from {filename}...")
                        # Convert TIFF to PNG only for detected registers (performance optimization)
                        png_bytes = convert_tiff_bytes_to_png_bytes(page_images[idx])
                        vision_result = await vision_strategy.detect(png_bytes)
                        # Get raw text from reasoning (vision model output)
                        notes = vision_result.reasoning or ""
                        # Remove common prefixes to get raw text
                        for prefix in ["Register detected: ", "Not a register: ", "Detection: "]:
                            if notes.startswith(prefix):
                                notes = notes[len(prefix) :]
                        notes = notes.strip()
                    except Exception as e:
                        logger.error(f"Vision text extraction failed for {filename}: {e}")
                        notes = ""

                register_infos.append(
                    RegisterInfo(
                        page_number=page_number,
                        filename=filename,
                        register_type=register_type,
                        confidence=result.confidence,
                        notes=notes,
                    )
                )

        processing_time_ms = int((time.time() - start_time) * 1000)

        response = RegisterSplitResponse(
            batch_id=request.batch_id,
            total_pages_processed=len(page_paths),
            total_registers=len(register_infos),
            registers=register_infos,
        )

        # Save JSON output to configured output directory
        import json
        from pathlib import Path as PathLib

        output_dir = PathLib(config.local_output_dir)
        output_file = output_dir / f"{request.batch_id}_registers.json"

        try:
            output_dir.mkdir(parents=True, exist_ok=True)
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(response.model_dump(), f, indent=2, ensure_ascii=False)
            logger.info(f"Saved register JSON to: {output_file}")
        except Exception as e:
            logger.error(f"Failed to save JSON output: {e}")

        logger.info(
            f"Register-based split complete for batch {request.batch_id}: "
            f"{len(register_infos)} registers, {processing_time_ms}ms"
        )

        return response

    except HTTPException:
        raise
    except FileNotFoundError as e:
        logger.error(f"File not found: {e}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        )
    except Exception as e:
        logger.error(f"Register-based split failed: {e}", exc_info=e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Register-based split failed: {e!s}",
        )


@app.post(
    "/api/v1/split-library",
    response_model=SplitResponse,
    status_code=status.HTTP_200_OK,
    summary="Split documents using library mode (DISABLED)",
    description="""
    **CURRENTLY DISABLED**

    This endpoint would use smart-automation's SplittingAgent for 99.3% accuracy,
    but is disabled due to:
    1. Hard-coded dependency paths
    2. External package not in standard deployment

    Use `/api/v1/split` (microservice endpoint) instead.
    """,
    responses={
        503: {"description": "Library mode not available"},
    },
)
async def split_documents_library_mode(
    request: SplitRequest,
) -> SplitResponse:
    """
    Library mode is currently disabled.
    Use /api/v1/split instead.
    """
    from document_splitting_service.api.library_mode import (
        get_library_mode_error,
        is_library_mode_available,
    )

    if not is_library_mode_available():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Library mode disabled: {get_library_mode_error()}",
        )

    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Library mode is not available in this build",
    )


# Additional endpoints can be added here:
# - POST /api/v1/split/batch - Batch processing
# - GET /api/v1/status/{batch_id} - Get batch status
# - GET /api/v1/results/{batch_id} - Get split results
