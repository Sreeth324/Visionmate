"""Shared data models for VisionAssist AI core pipeline and modules."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional

import numpy as np


class PositionZone(str, Enum):
    """Horizontal frame division representing relative user direction."""

    LEFT = "LEFT"
    CENTRE = "CENTRE"
    RIGHT = "RIGHT"


class ProximityLevel(str, Enum):
    """Experimental visual proximity approximation (not physical distance)."""

    FAR = "Relatively far"
    MEDIUM = "Medium proximity"
    CLOSE = "Visually close"


PROXIMITY_RANK: dict[ProximityLevel, int] = {
    ProximityLevel.FAR: 0,
    ProximityLevel.MEDIUM: 1,
    ProximityLevel.CLOSE: 2,
}


class ModuleRunState(str, Enum):
    """Lifecycle states for an assistive AI module."""

    IDLE = "IDLE"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    ERROR = "ERROR"


@dataclass(frozen=True)
class RawDetection:
    """Single detection emitted by an object detector before spatial analysis."""

    class_id: int
    label: str
    confidence: float
    bbox: tuple[float, float, float, float]  # (x1, y1, x2, y2) in pixels


@dataclass(frozen=True)
class AnalyzedObject:
    """Detection enriched with spatial zone, visual proximity, and priority."""

    class_id: int
    label: str
    confidence: float
    bbox: tuple[float, float, float, float]  # (x1, y1, x2, y2)
    center: tuple[float, float]  # (cx, cy)
    zone: PositionZone
    proximity: ProximityLevel
    proximity_score: float  # 0.0 (far) to 1.0 (very close), visual heuristic
    priority: int  # Higher value = higher urgency
    area_ratio: float
    height_ratio: float
    proximity_is_approximation: bool = True


@dataclass
class DetectionEvent:
    """Confirmed event after temporal stabilization."""

    event_id: str
    timestamp: datetime
    label: str
    zone: PositionZone
    proximity: ProximityLevel
    confidence: float
    priority: int
    reason: str  # "new" | "zone_changed" | "proximity_escalated"
    message: str = ""
    announced: bool = False

    def formatted_time(self) -> str:
        return self.timestamp.strftime("%H:%M:%S")


@dataclass(frozen=True)
class ModuleDescriptor:
    """Metadata describing an assistive feature module for UI discovery."""

    module_id: str
    display_name: str
    short_label: str
    description: str
    phase: str
    available: bool
    status_badge: str
    icon: str


@dataclass
class ModuleTelemetry:
    """Snapshot of telemetry emitted by a module after processing one frame."""

    module_id: str
    timestamp: float
    fps: float = 0.0
    inference_ms: float = 0.0
    total_objects: int = 0
    zone_counts: dict[str, int] = field(
        default_factory=lambda: {
            PositionZone.LEFT.value: 0,
            PositionZone.CENTRE.value: 0,
            PositionZone.RIGHT.value: 0,
        }
    )
    objects: list[AnalyzedObject] = field(default_factory=list)
    latest_detection: Optional[AnalyzedObject] = None
    new_events: list[DetectionEvent] = field(default_factory=list)
    paused: bool = False
    status_message: str = ""
    error_message: str = ""
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class ModuleFrameResult:
    """Processed frame paired with structured telemetry."""

    annotated_frame: np.ndarray
    telemetry: ModuleTelemetry

