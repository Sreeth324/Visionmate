"""Centralized application configuration for VisionAssist AI."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent
MODELS_DIR: Path = PROJECT_ROOT / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_MODEL_NAME: str = "yolo11n.pt"
DEFAULT_MODEL_PATH: Path = MODELS_DIR / DEFAULT_MODEL_NAME


@dataclass
class CameraConfig:
    """Configuration for the reusable webcam capture manager."""

    camera_index: int = 0
    width: int = 640
    height: int = 480
    capture_fps: int = 30
    process_fps: float = 10.0
    mirror_preview: bool = False
    preferred_backend: str = "auto"  # "auto" | "dshow" | "msmf" | "default"
    read_retry_limit: int = 40
    open_timeout_seconds: float = 3.0


@dataclass
class DetectionConfig:
    """Configuration for the YOLO object detection engine."""

    model_name: str = DEFAULT_MODEL_NAME
    model_path: Path = field(default_factory=lambda: DEFAULT_MODEL_PATH)
    confidence_threshold: float = 0.40
    iou_threshold: float = 0.45
    imgsz: int = 480
    device: str = "cpu"
    max_detections: int = 20
    enabled_classes: Optional[list[str]] = None  # None = all COCO classes


@dataclass
class ProximityConfig:
    """Configuration for experimental visual proximity approximation.

    Note:
        These thresholds produce a visual approximation based on bounding-box
        geometry only, NOT a physical distance measurement.
    """

    close_score_threshold: float = 0.60
    medium_score_threshold: float = 0.30
    height_weight: float = 0.50
    area_weight: float = 0.30
    vertical_position_weight: float = 0.20


@dataclass
class EventConfig:
    """Configuration for temporal confirmation and detection history."""

    confirm_frames: int = 3
    confirm_window_seconds: float = 1.6
    stale_timeout_seconds: float = 1.2
    history_max_items: int = 60


@dataclass
class VoiceConfig:
    """Configuration for the independent offline voice assistant."""

    enabled: bool = True
    rate: int = 165
    volume: float = 0.90
    global_cooldown_seconds: float = 2.5
    duplicate_cooldown_seconds: float = 6.5
    escalation_cooldown_seconds: float = 2.0
    voice_id: Optional[str] = None
    max_queue_size: int = 3


@dataclass
class AppSettings:
    """Top-level settings container for VisionAssist AI."""

    app_name: str = "VISIONASSIST AI"
    tagline: str = "See Beyond Limitations."
    phase: str = "Phase 1"
    version: str = "1.0.0"
    camera: CameraConfig = field(default_factory=CameraConfig)
    detection: DetectionConfig = field(default_factory=DetectionConfig)
    proximity: ProximityConfig = field(default_factory=ProximityConfig)
    events: EventConfig = field(default_factory=EventConfig)
    voice: VoiceConfig = field(default_factory=VoiceConfig)

