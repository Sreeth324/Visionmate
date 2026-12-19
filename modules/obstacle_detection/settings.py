"""Settings and COCO obstacle prioritization for Obstacle Detection (Phase 1)."""

from __future__ import annotations

from dataclasses import dataclass, field


# Relevant indoor/outdoor COCO classes prioritized for assistive awareness.
# Note: Pretrained COCO models do NOT recognize stairs, holes, curbs, or all doors.
CLASS_PRIORITY_MAP: dict[str, int] = {
    "car": 85,
    "bus": 85,
    "truck": 85,
    "motorcycle": 82,
    "bicycle": 78,
    "person": 80,
    "dog": 65,
    "cat": 55,
    "chair": 62,
    "couch": 60,
    "dining table": 60,
    "bench": 60,
    "suitcase": 58,
    "backpack": 52,
    "bed": 55,
    "potted plant": 52,
    "refrigerator": 55,
    "stop sign": 65,
    "traffic light": 65,
    "fire hydrant": 62,
    "tv": 45,
    "laptop": 40,
    "bottle": 35,
    "cup": 32,
    "cell phone": 30,
}

# Friendly labels for UI / overlay display
DISPLAY_LABEL_MAP: dict[str, str] = {
    "couch": "Sofa",
    "dining table": "Dining Table",
    "potted plant": "Plant",
    "fire hydrant": "Hydrant",
    "traffic light": "Traffic Light",
    "stop sign": "Stop Sign",
    "cell phone": "Phone",
    "tv": "TV / Screen",
}

HIGHLIGHTED_OBSTACLE_CLASSES: list[str] = [
    "person",
    "bicycle",
    "car",
    "motorcycle",
    "bus",
    "truck",
    "chair",
    "couch",
    "dining table",
    "bench",
    "suitcase",
    "backpack",
    "potted plant",
    "dog",
    "cat",
    "stop sign",
    "traffic light",
    "fire hydrant",
    "refrigerator",
    "bed",
    "laptop",
    "bottle",
    "cup",
    "tv",
    "cell phone",
]


@dataclass
class ObstacleDetectionSettings:
    """Visual and behavioral settings specific to Obstacle Detection."""

    show_zone_overlay: bool = True
    show_zone_counts_on_frame: bool = True
    show_proximity_tag: bool = True
    show_confidence: bool = True
    draw_center_dot: bool = True
    default_priority: int = 40
    class_priorities: dict[str, int] = field(default_factory=lambda: dict(CLASS_PRIORITY_MAP))
    display_labels: dict[str, str] = field(default_factory=lambda: dict(DISPLAY_LABEL_MAP))

    def get_priority(self, label: str) -> int:
        return self.class_priorities.get(label.lower(), self.default_priority)

    def get_display_label(self, label: str) -> str:
        return self.display_labels.get(label.lower(), label.replace("_", " ").title())

