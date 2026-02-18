"""
Edge-hole register detection strategy (FREE - no LLM).

Detects separator pages that look like divider tabs:
- Colored paper (non-white) with binder holes
- Mostly blank page (low foreground content)
- Binder holes or a vertical tab/slot along either edge (left or right)
"""

import asyncio
import logging
from io import BytesIO

import cv2
import numpy as np
from PIL import Image

from document_splitting_service.strategies.base import RegisterDetectionStrategy, RegisterResult
from document_splitting_service.utils.cpu_executor import get_cpu_executor

logger = logging.getLogger(__name__)


class EdgeHolesRegisterStrategy(RegisterDetectionStrategy):
    """
    Detect separator pages using edge hole/slot heuristics + color analysis.

    Algorithm:
    1. Compute overall foreground ratio (blankness) and color saturation
    2. Inspect BOTH left and right margins for dark components (holes/slots)
    3. Pick the side with more hole-like components
    4. For colored paper: 1+ holes sufficient (high confidence)
    5. For white paper: require 2+ holes with vertical spread
    6. Content veto: high-content pages are never registers

    Cost: FREE (OpenCV, no LLM)
    """

    def __init__(
        self,
        margin_ratio: float = 0.15,
        min_component_area_ratio: float = 0.001,
        blank_foreground_ratio: float = 0.12,
        blank_margin_ratio: float = 0.05,
        uniform_stddev_threshold: float = 15.0,
        min_color_saturation: float = 12.0,
        content_veto_foreground_ratio: float = 0.15,
    ) -> None:
        """
        Initialize edge-hole register strategy.

        Args:
            margin_ratio: Portion of width to scan on each edge (default: 15%)
            min_component_area_ratio: Min area (as ratio of ROI) for hole/slot candidates
            blank_foreground_ratio: Foreground ratio threshold for "blankish" pages
            blank_margin_ratio: Margin ratio to ignore on all sides when
                computing blankness (default: 5%)
            uniform_stddev_threshold: Max grayscale stddev in center area to treat
                as uniform-colored divider (lower = stricter)
            min_color_saturation: Min HSV saturation to classify page as colored
                paper (default: 12.0; white paper is typically 0-5)
            content_veto_foreground_ratio: If foreground ratio exceeds this,
                force not-register (page has real content)
        """
        self.margin_ratio = margin_ratio
        self.min_component_area_ratio = min_component_area_ratio
        self.blank_foreground_ratio = blank_foreground_ratio
        self.blank_margin_ratio = blank_margin_ratio
        self.uniform_stddev_threshold = uniform_stddev_threshold
        self.min_color_saturation = min_color_saturation
        self.content_veto_foreground_ratio = content_veto_foreground_ratio

    def _detect_holes_in_roi(
        self,
        roi: np.ndarray,
    ) -> list[dict]:
        """
        Detect hole/slot components in a margin ROI.

        Args:
            roi: Grayscale image region (margin strip)

        Returns:
            List of hole-like component dicts with shape, area, y_center, etc.
        """
        if roi.size == 0:
            return []

        roi_area = roi.size
        roi_height = roi.shape[0] if roi.shape[0] > 0 else 1

        _, roi_binary = cv2.threshold(roi, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        roi_binary = cv2.morphologyEx(roi_binary, cv2.MORPH_OPEN, kernel, iterations=1)

        num_labels, _, stats, _ = cv2.connectedComponentsWithStats(roi_binary, connectivity=8)

        components: list[dict] = []
        for i in range(1, num_labels):
            x, y, w, h, area = stats[i]
            area_ratio = area / roi_area
            if area_ratio < self.min_component_area_ratio:
                continue
            if w == 0 or h == 0:
                continue
            # Skip full-height edge artifacts (scan borders spanning >50% of ROI)
            if h / roi_height > 0.5:
                continue
            aspect = max(w / h, h / w)
            shape = (
                "hole" if aspect <= 1.8
                else "slot" if h > w and 2.0 <= aspect <= 5.0
                else "blob"
            )
            y_center = (y + h / 2) / roi_height
            components.append(
                {
                    "area": int(area),
                    "area_ratio": float(area_ratio),
                    "aspect": float(aspect),
                    "shape": shape,
                    "y_center": float(y_center),
                }
            )

        return components

    async def detect(self, image: bytes) -> RegisterResult:
        """Detect if image is a divider/register page by edge-hole heuristic."""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(get_cpu_executor(), self._detect_sync, image)

    def _detect_sync(self, image: bytes) -> RegisterResult:
        """Synchronous edge-hole detection (runs in thread pool)."""
        try:
            img_pil = Image.open(BytesIO(image))
            img_array = np.array(img_pil)

            # Convert to grayscale
            if len(img_array.shape) == 3:
                img_gray = cv2.cvtColor(img_array, cv2.COLOR_RGB2GRAY)
            else:
                img_gray = img_array

            height, width = img_gray.shape[:2]
            if height == 0 or width == 0:
                raise ValueError("Empty image")

            # Compute foreground ratio (blankness) on center area to avoid edge holes
            margin_x = int(width * self.blank_margin_ratio)
            margin_y = int(height * self.blank_margin_ratio)
            center = img_gray[margin_y : height - margin_y, margin_x : width - margin_x]
            if center.size == 0:
                center = img_gray

            _, binary_center = cv2.threshold(center, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            foreground_pixels = int(np.count_nonzero(binary_center == 0))
            total_pixels = int(binary_center.size)
            foreground_ratio = foreground_pixels / total_pixels if total_pixels > 0 else 0.0
            uniform_stddev = float(np.std(center)) if center.size > 0 else 0.0
            mean_brightness = float(np.mean(center)) if center.size > 0 else 255.0

            # Color analysis: detect colored (non-white) paper
            avg_saturation = 0.0
            if len(img_array.shape) == 3:
                hsv = cv2.cvtColor(img_array, cv2.COLOR_RGB2HSV)
                center_hsv = hsv[margin_y : height - margin_y, margin_x : width - margin_x]
                if center_hsv.size > 0:
                    avg_saturation = float(np.mean(center_hsv[:, :, 1]))

            uniform = uniform_stddev <= self.uniform_stddev_threshold

            # Colored paper detection with brightness fallback for pale registers
            is_colored_paper = avg_saturation >= self.min_color_saturation or (
                uniform and avg_saturation >= 8.0 and mean_brightness < 230
            )

            # Detect holes on BOTH left and right margins
            margin_px = max(int(width * self.margin_ratio), 1)

            roi_left = img_gray[:, :margin_px]
            roi_right = img_gray[:, width - margin_px :]

            left_components = self._detect_holes_in_roi(roi_left)
            right_components = self._detect_holes_in_roi(roi_right)

            left_holes = [c for c in left_components if c["shape"] in ("hole", "slot")]
            right_holes = [c for c in right_components if c["shape"] in ("hole", "slot")]

            # Pick the side with more holes
            if len(left_holes) >= len(right_holes):
                hole_like = left_holes
                components = left_components
                hole_side = "left"
            else:
                hole_like = right_holes
                components = right_components
                hole_side = "right"

            hole_count = len(hole_like)
            if hole_count == 0:
                hole_side = "none"

            blankish = foreground_ratio <= self.blank_foreground_ratio

            # Decide based on color and hole count
            if is_colored_paper:
                # Colored paper: 1 hole is sufficient
                is_register = hole_count >= 1 and (blankish or uniform)
            else:
                # White/gray paper: require 2+ holes with vertical spread
                is_register = hole_count >= 2 and (blankish or uniform)
                if is_register and hole_count >= 2:
                    is_register = self._holes_vertically_spread(hole_like, threshold=0.2)

            # Content density veto
            content_vetoed = False
            if is_register and foreground_ratio > self.content_veto_foreground_ratio:
                is_register = False
                content_vetoed = True

            if is_register:
                # >4 holes is a definitive binder-hole signal
                if hole_count > 4:
                    confidence = 0.95
                # Left-side holes (canonical binder position) get a slight boost
                elif hole_side == "left":
                    confidence = 0.80 if is_colored_paper else 0.65
                else:
                    confidence = 0.75 if is_colored_paper else 0.60
                reasoning = (
                    f"Edge holes/slot detected on {hole_side} (count={hole_count}) "
                    f"with foreground_ratio={foreground_ratio:.2%} "
                    f"(blankish={blankish}, uniform={uniform}, "
                    f"colored_paper={is_colored_paper}, sat={avg_saturation:.1f})."
                )
            elif content_vetoed:
                confidence = 0.0
                reasoning = (
                    f"Content veto: foreground_ratio={foreground_ratio:.2%} "
                    f"> {self.content_veto_foreground_ratio:.2%}."
                )
            else:
                confidence = 0.0
                reasoning = (
                    f"No register: hole_count={hole_count}, "
                    f"foreground_ratio={foreground_ratio:.2%}, uniform={uniform}, "
                    f"colored_paper={is_colored_paper}."
                )

            return RegisterResult(
                is_register=is_register,
                confidence=confidence,
                reasoning=reasoning,
                detection_method="edge_holes",
                metadata={
                    "foreground_ratio": foreground_ratio,
                    "blank_foreground_ratio": self.blank_foreground_ratio,
                    "blank_margin_ratio": self.blank_margin_ratio,
                    "uniform_stddev": uniform_stddev,
                    "uniform_stddev_threshold": self.uniform_stddev_threshold,
                    "avg_saturation": avg_saturation,
                    "mean_brightness": mean_brightness,
                    "is_colored_paper": is_colored_paper,
                    "content_vetoed": content_vetoed,
                    "hole_count": hole_count,
                    "hole_side": hole_side,
                    "left_hole_count": len(left_holes),
                    "right_hole_count": len(right_holes),
                    "components": components[:5],
                    "margin_ratio": self.margin_ratio,
                    "min_component_area_ratio": self.min_component_area_ratio,
                },
            )

        except Exception as e:
            logger.error(f"Edge holes register detection failed: {e}")
            return RegisterResult(
                is_register=False,
                confidence=0.0,
                reasoning=f"Detection failed: {e!s}",
                detection_method="edge_holes",
                metadata={"error": str(e)},
            )

    @staticmethod
    def _holes_vertically_spread(hole_like: list[dict], threshold: float = 0.2) -> bool:
        """Check that hole-like components are vertically distributed, not clustered."""
        if len(hole_like) < 2:
            return True
        y_positions = sorted(c["y_center"] for c in hole_like)
        spread = y_positions[-1] - y_positions[0]
        return spread >= threshold

    @property
    def name(self) -> str:
        """Strategy name."""
        return "edge_holes"

    @property
    def weight(self) -> float:
        """Strategy weight."""
        return 0.5

    @property
    def requires_llm(self) -> bool:
        """Does not require LLM (FREE)."""
        return False
