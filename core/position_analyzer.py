"""Horizontal frame position analysis (LEFT | CENTRE | RIGHT)."""

from __future__ import annotations

from collections.abc import Iterable

from core.models import PositionZone


class PositionAnalyzer:
    """Categorizes detections into three equal vertical frame zones."""

    def __init__(self, left_boundary: float = 1 / 3, right_boundary: float = 2 / 3) -> None:
        if not (0.0 < left_boundary < right_boundary < 1.0):
            raise ValueError("Boundaries must satisfy 0 < left_boundary < right_boundary < 1.")
        self.left_boundary = left_boundary
        self.right_boundary = right_boundary

    def get_zone_boundaries(self, frame_width: int) -> tuple[int, int]:
        """Return pixel x-coordinates separating LEFT | CENTRE | RIGHT."""
        x_left = int(round(frame_width * self.left_boundary))
        x_right = int(round(frame_width * self.right_boundary))
        return x_left, x_right

    @staticmethod
    def compute_center(bbox: tuple[float, float, float, float]) -> tuple[float, float]:
        """Return bounding-box center (cx, cy)."""
        x1, y1, x2, y2 = bbox
        return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)

    def classify_x(self, center_x: float, frame_width: int) -> PositionZone:
        """Classify a pixel x-coordinate into LEFT, CENTRE, or RIGHT."""
        if frame_width <= 0:
            return PositionZone.CENTRE
        ratio = center_x / float(frame_width)
        if ratio < self.left_boundary:
            return PositionZone.LEFT
        if ratio > self.right_boundary:
            return PositionZone.RIGHT
        return PositionZone.CENTRE

    def classify_bbox(
        self, bbox: tuple[float, float, float, float], frame_width: int
    ) -> tuple[PositionZone, tuple[float, float]]:
        """Return (zone, center) for a detection bounding box."""
        cx, cy = self.compute_center(bbox)
        zone = self.classify_x(cx, frame_width)
        return zone, (cx, cy)

    @staticmethod
    def count_by_zone(zones: Iterable[PositionZone]) -> dict[str, int]:
        """Count occurrences across all three horizontal zones."""
        counts = {
            PositionZone.LEFT.value: 0,
            PositionZone.CENTRE.value: 0,
            PositionZone.RIGHT.value: 0,
        }
        for zone in zones:
            counts[zone.value] = counts.get(zone.value, 0) + 1
        return counts

