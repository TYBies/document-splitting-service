"""
Image processing utilities for TIFF document handling.

Provides utilities for loading TIFFs, detecting blank pages,
converting to base64, and handling TOP/BOTTOM page pairs.
"""

import base64
import logging
from collections.abc import Iterator
from io import BytesIO
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)


def convert_tiff_bytes_to_png_bytes(tiff_bytes: bytes) -> bytes:
    """
    Convert TIFF image bytes to PNG format bytes.

    This is needed because Mistral API expects PNG/JPEG, not TIFF.

    Args:
        tiff_bytes: Raw TIFF file bytes

    Returns:
        PNG format bytes

    Raises:
        ValueError: If bytes are not a valid TIFF image
        IOError: If conversion fails
    """
    try:
        # Load TIFF from bytes
        tiff_buffer = BytesIO(tiff_bytes)

        with Image.open(tiff_buffer) as img:
            # Convert to RGB if necessary (Mistral prefers RGB)
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")  # type: ignore[assignment]  # PIL stub: ImageFile vs Image

            # Save as PNG to buffer
            png_buffer = BytesIO()
            img.save(png_buffer, format="PNG")
            png_buffer.seek(0)

            return png_buffer.read()

    except Exception as e:
        if "cannot identify image file" in str(e).lower():
            raise ValueError("Bytes are not a valid TIFF image") from e
        raise OSError(f"Failed to convert TIFF to PNG: {e!s}") from e


def load_tiff_as_base64(tiff_path: Path) -> str:
    """
    Convert TIFF file to base64-encoded string for AI vision API.

    Args:
        tiff_path: Path to TIFF file

    Returns:
        Base64-encoded string (no data URI prefix)

    Raises:
        FileNotFoundError: If TIFF file doesn't exist
        ValueError: If file is not a valid TIFF
        IOError: If file cannot be opened
    """
    if not tiff_path.exists():
        raise FileNotFoundError(f"TIFF file not found: {tiff_path}")

    # Basic validation
    if tiff_path.suffix.lower() not in {".tif", ".tiff"}:
        raise ValueError(f"Invalid file type (expected .tif/.tiff): {tiff_path}")

    try:
        file_size = tiff_path.stat().st_size
        # Reject files larger than 100 MB
        if file_size > 100 * 1024 * 1024:
            raise ValueError(f"TIFF file too large (>100MB): {tiff_path}")
    except OSError as e:
        raise OSError(f"Could not stat file: {tiff_path}") from e

    try:
        with Image.open(tiff_path) as img:
            # Convert to RGB if necessary
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")  # type: ignore[assignment]  # PIL stub: ImageFile vs Image

            # Save as PNG for better compatibility
            buffer = BytesIO()
            img.save(buffer, format="PNG")
            buffer.seek(0)

            # Encode to base64
            base64_str = base64.b64encode(buffer.read()).decode("utf-8")

        return base64_str

    except Exception as e:
        if "cannot identify image file" in str(e).lower():
            raise ValueError(f"File is not a valid TIFF: {tiff_path}") from e
        raise OSError(f"Failed to load TIFF file: {tiff_path}") from e


def load_tiff_as_pil_image(tiff_path: Path) -> Image.Image:
    """
    Load TIFF as PIL Image object.

    WARNING: Returns an open PIL Image that requires explicit closing.
    Consider using context manager for automatic resource management.

    Args:
        tiff_path: Path to TIFF file

    Returns:
        PIL Image object (caller MUST close when done)

    Raises:
        FileNotFoundError: If TIFF file doesn't exist
        IOError: If file cannot be opened
    """
    if not tiff_path.exists():
        raise FileNotFoundError(f"TIFF file not found: {tiff_path}")

    try:
        return Image.open(tiff_path)
    except Exception as e:
        raise OSError(f"Failed to load TIFF: {tiff_path}") from e


def get_tiff_page_pairs(input_dir: Path) -> list[tuple[Path, Path | None]]:
    """
    Get TOP/BOTTOM page pairs from directory.

    Matches duplex-scanned pages (e.g., 0005_0001_TOP.tif with 0005_0001_BOTTOM.tif).

    Args:
        input_dir: Directory containing TIFF files

    Returns:
        List of (top_path, bottom_path) tuples sorted by page number
    """
    if not input_dir.is_dir():
        raise ValueError(f"Not a directory: {input_dir}")

    # Find all TOP pages
    top_pages = sorted(input_dir.glob("*_TOP.tif*"))

    page_pairs = []
    for top_path in top_pages:
        # Find corresponding BOTTOM page
        stem_without_top = top_path.stem.replace("_TOP", "")
        bottom_pattern = f"{stem_without_top}_BOTTOM.tif*"
        bottom_matches = list(input_dir.glob(bottom_pattern))

        bottom_path = bottom_matches[0] if bottom_matches else None
        page_pairs.append((top_path, bottom_path))

    return page_pairs


def filter_bottom_tiff_files(files: list[str]) -> tuple[list[str], int]:
    """
    Filter out bottom-side TIFF files by filename.

    This removes files that include "bottom.tif" or "bottom.tiff" (case-insensitive).

    Args:
        files: List of filenames (not full paths)

    Returns:
        (filtered_files, filtered_count)
    """
    filtered: list[str] = []
    removed = 0

    for name in files:
        lowered = name.lower()
        if "bottom.tif" in lowered or "bottom.tiff" in lowered:
            removed += 1
            continue
        filtered.append(name)

    return filtered, removed


def is_blank_page(tiff_path: Path, blank_threshold: float = 0.99, white_value: int = 245) -> bool:
    """
    Detect if a page is mostly blank.

    Args:
        tiff_path: Path to TIFF file
        blank_threshold: Percentage of white pixels to consider blank
        white_value: Pixel value threshold for white (0-255)

    Returns:
        True if page is mostly blank
    """
    try:
        with Image.open(tiff_path) as img:
            # Convert to grayscale
            if img.mode != "L":
                img = img.convert("L")  # type: ignore[assignment]  # PIL stub: ImageFile vs Image

            # Convert to numpy array
            img_array = np.array(img)

            # Count white pixels
            white_pixels = np.sum(img_array >= white_value)
            total_pixels = img_array.size

            # Calculate percentage
            white_percentage = white_pixels / total_pixels

            return bool(white_percentage >= blank_threshold)

    except Exception as e:
        logger.warning(f"Error checking blank page {tiff_path}: {e}")
        return False


def is_deckblatt_file(file_path: Path) -> bool:
    """
    Check if file is a Deckblatt (cover sheet).

    Deckblatt files have format: XXXX_0000... (page 0000 indicates Deckblatt).
    Examples:
    - 0005_0000_TOP.tif
    - 0005_0000=WEG Clayallee....tif

    Args:
        file_path: Path to check

    Returns:
        True if file is a Deckblatt
    """
    stem = file_path.stem.upper()

    # Check for _0000 pattern (Deckblatt indicator)
    # Match _0000_ or _0000= or _0000 at end
    if "_0000_" in stem or "_0000=" in stem or stem.endswith("_0000"):
        return True

    # Alternative patterns
    if "DECKBLATT" in stem:
        return True

    return False


def extract_deckblatt_metadata(file_path: Path) -> dict[str, Any]:
    """
    Extract metadata from Deckblatt filename.

    Deckblatt files contain metadata in their filenames about
    the batch, property, and location.

    Args:
        file_path: Path to Deckblatt file

    Returns:
        Dictionary with extracted metadata
    """
    metadata = {}
    stem = file_path.stem

    # Extract batch ID (first 4 digits)
    parts = stem.split("_")
    if parts and parts[0].isdigit():
        metadata["batch_id"] = f"BK{parts[0]}"

    # Additional metadata can be extracted based on patterns
    # This is simplified - real implementation would parse more details

    return metadata


def validate_register_by_dimensions(tiff_path: Path) -> bool:
    """
    Validate if page is a register based on physical dimensions.

    Register pages are typically landscape orientation
    (wider than tall), unlike regular documents.

    Args:
        tiff_path: Path to TIFF file

    Returns:
        True if dimensions suggest register page
    """
    try:
        with Image.open(tiff_path) as img:
            width, height = img.size

            # Register pages are typically landscape
            # (width > height by significant margin)
            aspect_ratio = width / height if height > 0 else 0

            # Landscape orientation (typical for registers)
            if aspect_ratio > 1.3:  # Width is 30% more than height
                return True

            return False

    except Exception as e:
        logger.warning(f"Could not check dimensions for {tiff_path}: {e}")
        return False


def extract_page_number(file_path: Path) -> int:
    """
    Extract page number from filename.

    Expected format: XXXX_YYYY_TOP.tif where YYYY is the page number.

    Args:
        file_path: Path to file

    Returns:
        Page number (0-indexed) or -1 if not found
    """
    stem = file_path.stem
    parts = stem.split("_")

    # Look for numeric part (usually second segment)
    for part in parts:
        if part.isdigit() and len(part) == 4:
            # Skip batch numbers (first segment)
            if parts.index(part) > 0:
                return int(part)

    return -1


def create_page_iterator(page_pairs: list[tuple[Path, Path | None]]) -> Iterator[Path]:
    """
    Create iterator over TOP pages only.

    Args:
        page_pairs: List of (top, bottom) page pairs

    Yields:
        Path to each TOP page
    """
    for top_path, _ in page_pairs:
        yield top_path


def convert_tiff_to_pdf(tiff_path: Path, pdf_output_path: Path) -> None:
    """
    Convert a single TIFF file to PDF.

    Args:
        tiff_path: Path to input TIFF file
        pdf_output_path: Path to output PDF file

    Raises:
        FileNotFoundError: If TIFF file doesn't exist
        IOError: If conversion fails
    """
    if not tiff_path.exists():
        raise FileNotFoundError(f"TIFF file not found: {tiff_path}")

    try:
        with Image.open(tiff_path) as img:
            # Convert to RGB if necessary (PDF prefers RGB)
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")  # type: ignore[assignment]  # PIL stub: ImageFile vs Image

            # Create parent directories if needed
            pdf_output_path.parent.mkdir(parents=True, exist_ok=True)

            # Save as PDF
            img.save(pdf_output_path, "PDF", resolution=100.0)

        logger.info(f"Converted {tiff_path.name} → {pdf_output_path.name}")

    except Exception as e:
        raise OSError(f"Failed to convert {tiff_path} to PDF: {e!s}") from e


def convert_tiff_list_to_pdf(tiff_paths: list[Path], pdf_output_path: Path) -> None:
    """
    Convert multiple TIFF files into a single multi-page PDF.

    Args:
        tiff_paths: List of TIFF file paths (in order)
        pdf_output_path: Path to output PDF file

    Raises:
        ValueError: If tiff_paths is empty
        FileNotFoundError: If any TIFF file doesn't exist
        IOError: If conversion fails
    """
    if not tiff_paths:
        raise ValueError("tiff_paths cannot be empty")

    # Validate all files exist
    for tiff_path in tiff_paths:
        if not tiff_path.exists():
            raise FileNotFoundError(f"TIFF file not found: {tiff_path}")

    try:
        images: list[Image.Image] = []
        first_image = None

        # Load all images
        for tiff_path in tiff_paths:
            img = Image.open(tiff_path)

            # Convert to RGB if necessary
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")  # type: ignore[assignment]  # PIL stub: ImageFile vs Image

            if first_image is None:
                first_image = img
            else:
                images.append(img)

        if first_image is None:
            raise ValueError("No valid images to convert")

        # Create parent directories if needed
        pdf_output_path.parent.mkdir(parents=True, exist_ok=True)

        # Save as multi-page PDF
        if images:
            first_image.save(
                pdf_output_path, "PDF", resolution=100.0, save_all=True, append_images=images
            )
        else:
            # Single-page PDF
            first_image.save(pdf_output_path, "PDF", resolution=100.0)

        # Clean up
        first_image.close()
        for img in images:  # type: ignore[assignment]  # PIL stub: ImageFile vs Image
            img.close()

        logger.info(f"Converted {len(tiff_paths)} TIFF file(s) → {pdf_output_path.name}")

    except Exception as e:
        # Clean up on error
        if first_image:
            first_image.close()
        for img in images:  # type: ignore[assignment]  # PIL stub: ImageFile vs Image
            img.close()

        raise OSError(f"Failed to convert {len(tiff_paths)} TIFFs to PDF: {e!s}") from e
