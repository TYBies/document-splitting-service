"""Example register detection strategy plugin.

This is a small, self-contained FREE strategy that computes the
foreground pixel density to decide whether a page is a separator.

It's intended as an example plugin showing how to add/enable new
strategies without modifying agent code.
"""

from __future__ import annotations

import io

import numpy as np
from PIL import Image

from document_splitting_service.core.types import RegisterResult
from document_splitting_service.strategies.base import (
    RegisterDetectionStrategy,
)


class ExampleRegisterStrategy(RegisterDetectionStrategy):
    """Example pixel-density based register detector.

    Configurable threshold (fraction of foreground pixels). If the
    foreground fraction is below `threshold` the page is considered
    a register/separator.
    """

    def __init__(self, threshold: float = 0.03) -> None:
        if not 0.0 <= threshold <= 1.0:
            raise ValueError("threshold must be between 0.0 and 1.0")
        self._threshold = float(threshold)

    @property
    def name(self) -> str:
        return "example_register"

    @property
    def weight(self) -> float:
        return 1.0

    @property
    def requires_llm(self) -> bool:
        return False

    async def detect(self, image: bytes) -> RegisterResult:
        """Return RegisterResult computed from pixel density.

        Args:
            image: Raw image bytes (any format PIL understands)

        Returns:
            RegisterResult
        """
        try:
            img = Image.open(io.BytesIO(image)).convert("L")
            arr = np.asarray(img)
            # foreground = pixels that are not (nearly) white
            fg = (arr < 250).astype(float)
            fg_frac = float(fg.mean())

            is_register = fg_frac <= self._threshold
            # Confidence heuristic: lower fg_frac -> higher confidence for register
            confidence = float(max(0.0, min(1.0, 1.0 - fg_frac)))

            reasoning = f"foreground_fraction={fg_frac:.4f}, threshold={self._threshold}"

            return RegisterResult(
                is_register=is_register,
                confidence=confidence,
                reasoning=reasoning,
                detection_method=self.name,
                metadata={"foreground_fraction": fg_frac},
            )
        except Exception as exc:  # pragma: no cover - defensive
            return RegisterResult(
                is_register=False,
                confidence=0.0,
                reasoning=f"error processing image: {exc}",
                detection_method=self.name,
                metadata={"error": str(exc)},
            )
