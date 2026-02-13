"""
Shared thread pool executor for CPU-bound strategy work.

All register detection strategies (dimension, edge_holes, ocr_sparsity)
use this executor via ``run_in_executor`` so that:

1. CPU-bound numpy/cv2/Tesseract work runs off the async event loop.
2. Total concurrency is capped at ``os.cpu_count()`` to prevent
   oversubscription when multiple batches run in parallel.

numpy and cv2 release the GIL during C-level computation, so
ThreadPoolExecutor gives true multi-core parallelism for these ops.
"""

import os
from concurrent.futures import ThreadPoolExecutor

_CPU_EXECUTOR = ThreadPoolExecutor(max_workers=os.cpu_count() or 4)


def get_cpu_executor() -> ThreadPoolExecutor:
    """Return the shared CPU-bound executor."""
    return _CPU_EXECUTOR
