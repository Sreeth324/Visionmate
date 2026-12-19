"""Experimental visual proximity estimation with pluggable depth interface.

IMPORTANT:
The default HeuristicProximityEstimator uses 2D bounding-box geometry only.
It produces a visual approximation ("Relatively far", "Medium proximity",
"Visually close") and MUST NOT be interpreted as a physical distance measurement
or a collision safety guarantee.

A future monocular depth estimation model (e.g., MiDaS or Depth Anything) can be
integrated by subclassing `BaseDepthEstimator` and injecting it into
`ProximityAnalyzer` without modifying the detection engine.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

import numpy as np

from config.settings import ProximityConfig
from core.models import ProximityLevel


# Approximate relative visual scale factors per common COCO class.
# > 1.0 means a small physical object occupying a given screen fraction is likely closer;
# < 1.0 means a large physical object (bus, truck, sofa) occupying the same fraction is farther.
DEFAULT_CLASS_SCALE_FACTORS: dict[str, float] = {
    "person": 1.00,
    "bicycle": 1.05,
    "car": 0.78,
    "motorcycle": 0.95,
    "bus": 0.62,
    "truck": 0.65,
    "chair": 1.15,
    "couch": 0.85,
    "sofa": 0.85,
    "dining table": 0.82,
    "bench": 0.95,
    "suitcase": 1.20,
    "backpack": 1.25,
    "handbag": 1.35,
    "bottle": 1.45,
    "cup": 1.50,
    "cell phone": 1.50,
    "laptop": 1.35,
    "potted plant": 1.15,
    "tv": 0.95,
    "dog": 1.20,
    "cat": 1.30,
    "bed": 0.75,
    "refrigerator": 0.78,
    "door": 0.90,
}


@dataclass(frozen=True)
class ProximityEstimate:
    """Result returned by a proximity estimator."""

    level: ProximityLevel
    score: float  # Normalized [0.0, 1.0]
    area_ratio: float
    height_ratio: float
    method: str
    is_approximation: bool = True


class BaseDepthEstimator(ABC):
    """Extension point for future monocular depth estimation models."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable estimator name."""

    @abstractmethod
    def estimate(
        self,
        bbox: tuple[float, float, float, float],
        frame_shape: tuple[int, ...],
        label: str,
        frame: Optional[np.ndarray] = None,
    ) -> ProximityEstimate:
        """Estimate relative proximity for a single bounding box."""


class HeuristicProximityEstimator(BaseDepthEstimator):
    """Bounding-box geometry heuristic for visual proximity approximation."""

    def __init__(
        self,
        config: Optional[ProximityConfig] = None,
        class_scale_factors: Optional[dict[str, float]] = None,
    ) -> None:
        self.config = config or ProximityConfig()
        self.class_scale_factors = (
            class_scale_factors
            if class_scale_factors is not None
            else dict(DEFAULT_CLASS_SCALE_FACTORS)
        )

    @property
    def name(self) -> str:
        return "Visual Approximation (Bounding-Box Heuristic)"

    def estimate(
        self,
        bbox: tuple[float, float, float, float],
        frame_shape: tuple[int, ...],
        label: str,
        frame: Optional[np.ndarray] = None,
    ) -> ProximityEstimate:
        del frame  # Reserved for future monocular depth models
        frame_h, frame_w = int(frame_shape[0]), int(frame_shape[1])
        if frame_h <= 0 or frame_w <= 0:
            return ProximityEstimate(
                level=ProximityLevel.FAR,
                score=0.0,
                area_ratio=0.0,
                height_ratio=0.0,
                method=self.name,
                is_approximation=True,
            )

        x1, y1, x2, y2 = bbox
        box_w = max(0.0, min(frame_w, x2) - max(0.0, x1))
        box_h = max(0.0, min(frame_h, y2) - max(0.0, y1))

        height_ratio = box_h / float(frame_h)
        area_ratio = (box_w * box_h) / float(frame_w * frame_h)
        bottom_ratio = max(0.0, min(1.0, y2 / float(frame_h)))

        # Mild scale adjustment per object class
        scale = self.class_scale_factors.get(label.lower(), 1.0)
        # Normalize area aggressively so moderate foreground boxes read clearly
        area_component = min(1.0, (area_ratio ** 0.5) * 1.45)
        height_component = min(1.0, height_ratio * 1.15)
        vertical_component = bottom_ratio

        raw_score = (
            self.config.height_weight * height_component
            + self.config.area_weight * area_component
            + self.config.vertical_position_weight * vertical_component
        )
        score = max(0.0, min(1.0, raw_score * (0.75 + 0.25 * min(1.4, max(0.6, scale)))))

        if score >= self.config.close_score_threshold or height_ratio >= 0.72:
            level = ProximityLevel.CLOSE
        elif score >= self.config.medium_score_threshold or height_ratio >= 0.36:
            level = ProximityLevel.MEDIUM
        else:
            level = ProximityLevel.FAR

        return ProximityEstimate(
            level=level,
            score=round(score, 3),
            area_ratio=round(area_ratio, 4),
            height_ratio=round(height_ratio, 4),
            method=self.name,
            is_approximation=True,
        )


class ProximityAnalyzer:
    """Facade wrapping any BaseDepthEstimator implementation."""

    def __init__(
        self,
        estimator: Optional[BaseDepthEstimator] = None,
        config: Optional[ProximityConfig] = None,
    ) -> None:
        if estimator is not None and not isinstance(estimator, BaseDepthEstimator):
            raise TypeError(
                "estimator must be a BaseDepthEstimator instance. "
                "To pass a ProximityConfig, use ProximityAnalyzer(config=...)."
            )
        self._config = config or ProximityConfig()
        self._estimator: BaseDepthEstimator = estimator or HeuristicProximityEstimator(
            config=self._config
        )

    @property
    def estimator_name(self) -> str:
        return self._estimator.name

    def set_estimator(self, estimator: BaseDepthEstimator) -> None:
        """Swap in a future depth estimator (e.g., monocular depth neural model)."""
        self._estimator = estimator

    def analyze(
        self,
        bbox: tuple[float, float, float, float],
        frame_shape: tuple[int, ...],
        label: str,
        frame: Optional[np.ndarray] = None,
    ) -> ProximityEstimate:
        return self._estimator.estimate(bbox=bbox, frame_shape=frame_shape, label=label, frame=frame)

