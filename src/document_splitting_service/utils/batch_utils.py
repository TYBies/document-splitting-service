"""
Batch processing utilities for parallel operations.

Provides utilities for chunking lists into batches for parallel processing.
"""

from collections.abc import Iterator
from typing import TypeVar

T = TypeVar("T")


def chunk_list(lst: list[T], chunk_size: int) -> Iterator[list[T]]:
    """
    Split list into chunks of chunk_size.

    Args:
        lst: List to split into chunks
        chunk_size: Maximum size of each chunk

    Yields:
        Lists of chunk_size elements (last chunk may be smaller)

    Example:
        >>> list(chunk_list([1, 2, 3, 4, 5], 2))
        [[1, 2], [3, 4], [5]]
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    for i in range(0, len(lst), chunk_size):
        yield lst[i : i + chunk_size]
