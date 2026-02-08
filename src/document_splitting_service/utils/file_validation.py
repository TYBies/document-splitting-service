"""
File validation utilities for TIFF processing.

Provides comprehensive validation for TIFF files to ensure
they are valid and safe to process.
"""

import logging
from pathlib import Path

from PIL import Image

from ..core.types import ValidationResult

logger = logging.getLogger(__name__)

# Maximum file size (100 MB)
MAX_FILE_SIZE = 100 * 1024 * 1024

# Allowed file extensions
ALLOWED_EXTENSIONS = {".tif", ".tiff"}

# Minimum and maximum dimensions
MIN_DIMENSION = 100  # pixels
MAX_DIMENSION = 10000  # pixels


def validate_tiff_file(
    file_path: Path, check_content: bool = True, max_file_size: int = MAX_FILE_SIZE
) -> ValidationResult:
    """
    Validate a TIFF file for processing.

    Performs comprehensive validation including:
    - File existence
    - File extension
    - File size limits
    - Image format verification
    - Dimension validation
    - Corruption detection

    Args:
        file_path: Path to TIFF file
        check_content: Whether to open and validate image content
        max_file_size: Maximum allowed file size in bytes

    Returns:
        ValidationResult with validation status and details
    """
    # Check file exists
    if not file_path.exists():
        return ValidationResult(
            is_valid=False,
            error_message=f"File not found: {file_path}",
        )

    # Check file is actually a file (not directory)
    if not file_path.is_file():
        return ValidationResult(
            is_valid=False,
            error_message=f"Path is not a file: {file_path}",
        )

    # Check file extension
    if file_path.suffix.lower() not in ALLOWED_EXTENSIONS:
        return ValidationResult(
            is_valid=False,
            error_message=f"Invalid file extension: {file_path.suffix}",
            metadata={"allowed_extensions": list(ALLOWED_EXTENSIONS)},
        )

    # Check file size
    try:
        file_size = file_path.stat().st_size

        if file_size == 0:
            return ValidationResult(
                is_valid=False,
                error_message="File is empty (0 bytes)",
            )

        if file_size > max_file_size:
            return ValidationResult(
                is_valid=False,
                error_message=f"File too large: {file_size} bytes (max: {max_file_size})",
                metadata={"file_size": file_size, "max_size": max_file_size},
            )

    except OSError as e:
        return ValidationResult(
            is_valid=False,
            error_message=f"Could not read file stats: {e}",
        )

    # Validate image content
    if check_content:
        content_result = _validate_image_content(file_path)
        if not content_result.is_valid:
            return content_result

    # All validations passed
    return ValidationResult(
        is_valid=True,
        metadata={
            "file_size": file_path.stat().st_size,
            "file_name": file_path.name,
        },
    )


def _validate_image_content(file_path: Path) -> ValidationResult:
    """
    Validate image content by attempting to open and read it.

    Args:
        file_path: Path to image file

    Returns:
        ValidationResult with content validation status
    """
    try:
        with Image.open(file_path) as img:
            # Check image format
            if img.format not in ["TIFF", "TIF"]:
                return ValidationResult(
                    is_valid=False,
                    error_message=f"Not a TIFF image: format is {img.format}",
                )

            # Check dimensions
            width, height = img.size

            if width < MIN_DIMENSION or height < MIN_DIMENSION:
                return ValidationResult(
                    is_valid=False,
                    error_message=f"Image too small: {width}x{height}",
                    metadata={"width": width, "height": height},
                )

            if width > MAX_DIMENSION or height > MAX_DIMENSION:
                return ValidationResult(
                    is_valid=False,
                    error_message=f"Image too large: {width}x{height}",
                    metadata={"width": width, "height": height},
                )

            # Try to load image data (detects corruption)
            try:
                img.load()
            except Exception as e:
                return ValidationResult(
                    is_valid=False,
                    error_message=f"Image data corrupted: {e}",
                )

            # Image is valid
            return ValidationResult(
                is_valid=True,
                metadata={
                    "width": width,
                    "height": height,
                    "mode": img.mode,
                    "format": img.format,
                },
            )

    except OSError as e:
        return ValidationResult(
            is_valid=False,
            error_message=f"Cannot open image file: {e}",
        )
    except Exception as e:
        return ValidationResult(
            is_valid=False,
            error_message=f"Unexpected error validating image: {e}",
        )


def validate_batch_directory(
    directory: Path, required_pattern: str | None = None
) -> ValidationResult:
    """
    Validate a directory containing TIFF files.

    Args:
        directory: Path to directory
        required_pattern: Optional glob pattern files must match

    Returns:
        ValidationResult with directory validation status
    """
    # Check directory exists
    if not directory.exists():
        return ValidationResult(
            is_valid=False,
            error_message=f"Directory not found: {directory}",
        )

    # Check it's actually a directory
    if not directory.is_dir():
        return ValidationResult(
            is_valid=False,
            error_message=f"Path is not a directory: {directory}",
        )

    # Find TIFF files
    pattern = required_pattern or "*_TOP.tif*"
    tiff_files = list(directory.glob(pattern))

    if not tiff_files:
        return ValidationResult(
            is_valid=False,
            error_message=f"No TIFF files found matching pattern: {pattern}",
            metadata={"pattern": pattern, "directory": str(directory)},
        )

    # Directory is valid
    return ValidationResult(
        is_valid=True,
        metadata={
            "file_count": len(tiff_files),
            "directory": str(directory),
            "pattern": pattern,
        },
    )


def sanitize_filename(filename: str) -> str:
    """
    Sanitize a filename for safe file system operations.

    Removes or replaces potentially dangerous characters.

    Args:
        filename: Original filename

    Returns:
        Sanitized filename safe for file system operations
    """
    import re

    # Remove path traversal attempts
    filename = filename.replace("..", "")
    filename = filename.replace("/", "_")
    filename = filename.replace("\\", "_")

    # Remove control characters
    filename = "".join(char for char in filename if ord(char) >= 32)

    # Remove special characters (keep alphanumeric, dash, underscore, dot)
    filename = re.sub(r"[^a-zA-Z0-9._-]", "_", filename)

    # Limit length
    max_length = 255
    if len(filename) > max_length:
        # Preserve extension if present
        parts = filename.rsplit(".", 1)
        if len(parts) == 2:
            name, ext = parts
            max_name_length = max_length - len(ext) - 1
            filename = f"{name[:max_name_length]}.{ext}"
        else:
            filename = filename[:max_length]

    return filename
