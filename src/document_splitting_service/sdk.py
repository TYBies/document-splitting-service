"""
High-level SDK facade for document splitting.

This module provides a simple, self-contained interface for detecting
register/separator pages and document boundaries in scanned page images.
It wraps the full micro-agent detection pipeline so consuming applications
do not need to understand the internal architecture.

Terminology:
    - **Register**: A separator/divider page (colored tab, blank divider,
      "Trennblatt") used to separate sections in a physical binder.
      These are NOT content pages and should be excluded from documents.
    - **Deckblatt**: Cover page (page index 0000). Automatically excluded
      from register output by default.
    - **Boundary**: A transition point between two consecutive pages that
      indicates a new document starts.

System requirements:
    - Python 3.11+
    - Tesseract OCR (for full accuracy). Without it, only visual strategies
      (dimension, edge_holes, blank_page) are used — OCR sparsity is disabled.
      Install: ``apt install tesseract-ocr`` (Linux) |
      ``brew install tesseract`` (macOS) |
      https://github.com/UB-Mannheim/tesseract/wiki (Windows)

Quick start (async):
    >>> from document_splitting_service.sdk import DocumentSplitter
    >>>
    >>> splitter = DocumentSplitter()
    >>> images, filenames = splitter.load_images_from_directory("/path/to/batch")
    >>> result = await splitter.detect_registers(images, filenames)
    >>> for reg in result.registers:
    ...     print(f"Page {reg['page_number']}: {reg['detection_method']}")

Quick start (sync):
    >>> splitter = DocumentSplitter()
    >>> images, filenames = splitter.load_images_from_directory("/path/to/batch")
    >>> result = DocumentSplitter.run_sync(
    ...     splitter.detect_registers(images, filenames)
    ... )

Configuration:
    Config is loaded from environment variables / .env file by default.
    Key options can be overridden via constructor kwargs::

        splitter = DocumentSplitter(
            llm_provider="ollama",                  # LLM backend (default: mistral-annotations)
            strategy_ocr_sparsity_enabled=True,     # enable/disable OCR strategy
            strategy_dimension_enabled=True,         # enable/disable dimension strategy
            strategy_edge_holes_enabled=True,        # enable/disable edge holes strategy
        )

    See ``SplittingConfig`` in ``config.py`` for all available options.

Output format:
    ``RegisterDetectionOutput`` contains:
        - ``pages_processed``: total number of pages analyzed
        - ``registers_detected``: count of register pages found
        - ``processing_time_ms``: elapsed time in milliseconds
        - ``registers``: list of dicts, each with:
            - ``page_number``: zero-padded 4-digit index (e.g. "0005")
            - ``filename``: original filename of the page image
            - ``confidence``: float 0.0-1.0
            - ``detection_method``: which strategy detected it
            - ``register_type``: type of register (if known)
        - ``page_results``: full ``RegisterResult`` per page (for advanced use)
        - ``register_page_numbers``: convenience property returning list of page numbers

Install:
    # Core SDK only (no web server)
    pip install git+https://github.com/TYBies/document-splitting-service.git@feature/sdk-facade

    # With optional REST API server (includes FastAPI/Starlette)
    pip install "git+https://github.com/TYBies/document-splitting-service.git@feature/sdk-facade#egg=document-splitting-service[api]"
"""

from __future__ import annotations

import asyncio
import logging
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from document_splitting_service.config import SplittingConfig
from document_splitting_service.core.types import BoundaryResult, RegisterResult
from document_splitting_service.factories import MicroAgentFactory, MicroAgentPipeline

logger = logging.getLogger(__name__)


def _check_system_dependencies() -> dict[str, bool]:
    """Check availability of system-level dependencies."""
    deps = {}

    # Tesseract OCR
    deps["tesseract"] = shutil.which("tesseract") is not None
    if not deps["tesseract"]:
        logger.warning(
            "Tesseract OCR is not installed or not in PATH. "
            "OCR sparsity strategy will be disabled. "
            "Install: apt install tesseract-ocr (Linux) | "
            "brew install tesseract (macOS) | "
            "https://github.com/UB-Mannheim/tesseract/wiki (Windows)"
        )

    return deps


@dataclass
class RegisterDetectionOutput:
    """Result of register detection on a batch of pages.

    Attributes:
        page_results: One ``RegisterResult`` per input page (same order as input).
            Each has ``is_register``, ``confidence``, ``detection_method``, ``reasoning``.
        registers: List of dicts for pages identified as registers. Each dict has keys:
            ``page_number`` (str, zero-padded), ``filename`` (str), ``confidence`` (float),
            ``detection_method`` (str), ``register_type`` (str).
        pages_processed: Total number of pages analyzed.
        registers_detected: Number of register pages found.
        processing_time_ms: Elapsed wall-clock time in milliseconds.
    """

    page_results: list[RegisterResult]
    registers: list[dict[str, Any]]
    pages_processed: int
    registers_detected: int
    processing_time_ms: float

    @property
    def register_page_numbers(self) -> list[str]:
        """Get just the page numbers identified as registers (e.g. ['0005', '0012'])."""
        return [r["page_number"] for r in self.registers]


@dataclass
class BoundaryDetectionOutput:
    """Result of boundary detection on a batch of pages.

    Attributes:
        page_results: One ``BoundaryResult`` per consecutive page pair.
        boundaries: List of page indices where a new document starts.
            E.g. [3, 7] means documents are pages [0-2], [3-6], [7-end].
        pages_processed: Total number of pages analyzed.
        processing_time_ms: Elapsed wall-clock time in milliseconds.
    """

    page_results: list[BoundaryResult]
    boundaries: list[int]
    pages_processed: int
    processing_time_ms: float


class DocumentSplitter:
    """
    High-level facade for the document splitting pipeline.

    This is the main entry point for consuming applications. It wraps the
    internal micro-agent pipeline (BoundaryDetectionAgent, RegisterDetectionAgent,
    DocumentAssemblyAgent) behind simple async methods.

    Typical workflow:
        1. Create a ``DocumentSplitter`` instance (config from env or kwargs).
        2. Load images with ``load_images_from_directory()`` or provide raw bytes.
        3. Call ``detect_registers()`` to find separator pages.
        4. Optionally call ``detect_boundaries()`` to find document splits.
        5. Use the results to split/filter your documents.

    The splitter is thread-safe for concurrent reads. Pipeline is lazily
    initialized on first use.

    Example (async):
        >>> splitter = DocumentSplitter()
        >>> images, names = splitter.load_images_from_directory("/scans/batch_001")
        >>> result = await splitter.detect_registers(images, names)
        >>> print(f"Found {result.registers_detected} registers")
        >>> for reg in result.registers:
        ...     print(f"  Page {reg['page_number']}: {reg['detection_method']}")

    Example (sync — for non-async applications):
        >>> result = DocumentSplitter.run_sync(
        ...     splitter.detect_registers(images, names)
        ... )
    """

    def __init__(self, config: SplittingConfig | None = None, **config_overrides: Any) -> None:
        """
        Initialize the splitter.

        Args:
            config: Optional pre-built config. If None, loads from env.
            **config_overrides: Override specific config fields
                (e.g., llm_provider="ollama", strategy_dimension_enabled=True)
        """
        if config is not None:
            self._config = config
        elif config_overrides:
            self._config = SplittingConfig(**config_overrides)
        else:
            self._config = SplittingConfig()

        self._system_deps = _check_system_dependencies()
        self._factory = MicroAgentFactory(self._config)
        self._pipeline: MicroAgentPipeline | None = None

    @property
    def config(self) -> SplittingConfig:
        """Access the current configuration."""
        return self._config

    @property
    def system_deps(self) -> dict[str, bool]:
        """Check which system dependencies are available."""
        return self._system_deps

    @property
    def pipeline(self) -> MicroAgentPipeline:
        """Lazy-initialize and return the agent pipeline."""
        if self._pipeline is None:
            self._pipeline = self._factory.create_pipeline()
        return self._pipeline

    async def detect_registers(
        self,
        images: list[bytes],
        filenames: list[str] | None = None,
        batch_size: int = 10,
        exclude_deckblatt: bool = True,
    ) -> RegisterDetectionOutput:
        """
        Detect register/separator pages in a list of page images.

        Each page is analyzed independently using multiple strategies
        (dimension analysis, edge hole detection, OCR sparsity, blank page).
        Results are combined via weighted voting to produce a final verdict.

        Images should be in page order. Filenames are used for output metadata
        only — pass the original scan filenames (e.g. "0002_0117_TOP.tif")
        so results can be traced back.

        Args:
            images: List of image bytes (TIFF, PNG, JPEG). One per page.
            filenames: Optional filenames for each image (for output metadata).
                If omitted, pages are labeled "page_0000", "page_0001", etc.
            batch_size: Number of pages to process concurrently (default 10).
                Increase for faster throughput if memory allows.
            exclude_deckblatt: If True (default), exclude page index 0000
                (the cover page / Deckblatt) from the register list.

        Returns:
            RegisterDetectionOutput with per-page results and register list.
        """
        if not images:
            return RegisterDetectionOutput(
                page_results=[],
                registers=[],
                pages_processed=0,
                registers_detected=0,
                processing_time_ms=0,
            )

        start = time.monotonic()
        agent = self.pipeline.register_agent

        # Process in batches
        all_results: list[RegisterResult] = []
        tasks = [agent.detect_register(img) for img in images]
        total_batches = (len(tasks) + batch_size - 1) // batch_size

        for batch_idx in range(total_batches):
            batch_start = batch_idx * batch_size
            batch_end = min(batch_start + batch_size, len(tasks))
            batch_tasks = tasks[batch_start:batch_end]

            batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)
            for result in batch_results:
                if isinstance(result, BaseException):
                    logger.error("Register detection failed: %s", result)
                    all_results.append(
                        RegisterResult(
                            is_register=False,
                            confidence=0.0,
                            reasoning=f"Detection failed: {result!s}",
                            detection_method="error",
                        )
                    )
                else:
                    all_results.append(result)

        # Build register list
        registers = []
        for idx, result in enumerate(all_results):
            if not result.is_register:
                continue

            page_num = f"{idx:04d}"
            if exclude_deckblatt and page_num == "0000":
                continue

            fname = filenames[idx] if filenames and idx < len(filenames) else f"page_{page_num}"
            registers.append(
                {
                    "page_number": page_num,
                    "filename": fname,
                    "register_type": result.metadata.get("register_type", "Unknown"),
                    "confidence": result.confidence,
                    "detection_method": result.detection_method,
                }
            )

        elapsed_ms = (time.monotonic() - start) * 1000

        return RegisterDetectionOutput(
            page_results=all_results,
            registers=registers,
            pages_processed=len(images),
            registers_detected=len(registers),
            processing_time_ms=round(elapsed_ms, 1),
        )

    async def detect_boundaries(
        self,
        images: list[bytes],
        batch_size: int = 5,
    ) -> BoundaryDetectionOutput:
        """
        Detect document boundaries between consecutive pages.

        Compares each pair of consecutive pages to determine if a new
        document starts. Requires an LLM provider to be configured.

        Args:
            images: List of image bytes in page order. Must have at least 2.
            batch_size: Number of page pairs to process concurrently (default 5).

        Returns:
            BoundaryDetectionOutput with boundary indices.
            E.g. boundaries=[3, 7] means: doc1=[pages 0-2], doc2=[pages 3-6],
            doc3=[pages 7-end].
        """
        if len(images) < 2:
            return BoundaryDetectionOutput(
                page_results=[],
                boundaries=[],
                pages_processed=len(images),
                processing_time_ms=0,
            )

        start = time.monotonic()
        agent = self.pipeline.boundary_agent

        # Create tasks for consecutive page pairs
        tasks = []
        for i in range(len(images) - 1):
            tasks.append(agent.detect_boundary(images[i], images[i + 1]))

        # Process in batches
        all_results: list[BoundaryResult] = []
        total_batches = (len(tasks) + batch_size - 1) // batch_size

        for batch_idx in range(total_batches):
            batch_start = batch_idx * batch_size
            batch_end = min(batch_start + batch_size, len(tasks))
            batch_tasks = tasks[batch_start:batch_end]

            batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)
            for result in batch_results:
                if isinstance(result, BaseException):
                    logger.error("Boundary detection failed: %s", result)
                    all_results.append(
                        BoundaryResult(
                            is_boundary=False,
                            confidence=0.0,
                            reasoning=f"Detection failed: {result!s}",
                            detection_method="error",
                        )
                    )
                else:
                    all_results.append(result)

        boundaries = [i + 1 for i, r in enumerate(all_results) if r.is_boundary]
        elapsed_ms = (time.monotonic() - start) * 1000

        return BoundaryDetectionOutput(
            page_results=all_results,
            boundaries=boundaries,
            pages_processed=len(images),
            processing_time_ms=round(elapsed_ms, 1),
        )

    async def detect_register_single(self, image: bytes) -> RegisterResult:
        """
        Detect if a single page is a register.

        Args:
            image: Image bytes

        Returns:
            RegisterResult
        """
        return await self.pipeline.register_agent.detect_register(image)

    @staticmethod
    def load_images_from_directory(
        directory: str | Path,
        pattern: str = "*.tif",
        sort: bool = True,
    ) -> tuple[list[bytes], list[str]]:
        """
        Load page images from a directory.

        Reads all files matching the glob pattern and returns their bytes
        along with filenames. Files are sorted alphabetically by default
        to ensure correct page order.

        Common patterns:
            - ``"*.tif"`` — all TIFF files (default)
            - ``"*_TOP.tif"`` — only top-half scans (excludes BOTTOM)
            - ``"*.{tif,png,jpg}"`` — multiple formats

        Args:
            directory: Path to directory containing page images.
            pattern: Glob pattern for image files (default "*.tif").
            sort: Whether to sort filenames alphabetically (default True).

        Returns:
            Tuple of (image_bytes_list, filename_list). Both lists have
            the same length and are in the same order.

        Raises:
            FileNotFoundError: If directory does not exist.
        """
        dirpath = Path(directory)
        if not dirpath.is_dir():
            raise FileNotFoundError(f"Directory not found: {directory}")

        files = list(dirpath.glob(pattern))
        if sort:
            files.sort()

        images = []
        filenames = []
        for f in files:
            images.append(f.read_bytes())
            filenames.append(f.name)

        return images, filenames

    @staticmethod
    def run_sync(coro):
        """
        Run an async SDK method synchronously (for non-async applications).

        This is a convenience wrapper around ``asyncio.run()``. Do NOT call
        this from inside an async context (e.g. FastAPI handler) — use
        ``await`` directly instead.

        Args:
            coro: An awaitable coroutine from any SDK async method.

        Returns:
            The result of the coroutine.

        Raises:
            RuntimeError: If called from inside an async event loop.

        Example:
            >>> splitter = DocumentSplitter()
            >>> images, names = splitter.load_images_from_directory("/scans/batch")
            >>> result = DocumentSplitter.run_sync(
            ...     splitter.detect_registers(images, names)
            ... )
            >>> print(result.registers_detected)
        """
        try:
            asyncio.get_running_loop()
            raise RuntimeError(
                "Cannot use run_sync inside an async context. Use 'await' directly instead."
            )
        except RuntimeError as e:
            if "no current event loop" in str(e) or "no running event loop" in str(e):
                return asyncio.run(coro)
            raise
