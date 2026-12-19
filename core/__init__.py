"""Core infrastructure for VisionAssist AI."""

from core.base_module import AssistiveModule, ModuleRegistry
from core.camera_manager import CameraManager
from core.detection_engine import DetectionEngine
from core.event_manager import EventManager
from core.models import (
    AnalyzedObject,
    DetectionEvent,
    ModuleDescriptor,
    ModuleFrameResult,
    ModuleRunState,
    ModuleTelemetry,
    PositionZone,
    ProximityLevel,
    RawDetection,
)
from core.position_analyzer import PositionAnalyzer
from core.proximity_analyzer import (
    BaseDepthEstimator,
    HeuristicProximityEstimator,
    ProximityAnalyzer,
    ProximityEstimate,
)
from core.session_runner import SessionRunner, SessionSnapshot

__all__ = [
    "AssistiveModule",
    "ModuleRegistry",
    "CameraManager",
    "DetectionEngine",
    "EventManager",
    "AnalyzedObject",
    "DetectionEvent",
    "ModuleDescriptor",
    "ModuleFrameResult",
    "ModuleRunState",
    "ModuleTelemetry",
    "PositionZone",
    "ProximityLevel",
    "RawDetection",
    "PositionAnalyzer",
    "BaseDepthEstimator",
    "HeuristicProximityEstimator",
    "ProximityAnalyzer",
    "ProximityEstimate",
    "SessionRunner",
    "SessionSnapshot",
]

