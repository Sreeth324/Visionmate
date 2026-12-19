"""VisionAssist AI — Phase 1 Entry Point.

Run locally with:
    streamlit run app.py
"""

from __future__ import annotations

import logging

import streamlit as st

from config.settings import AppSettings
from core.base_module import ModuleRegistry
from core.camera_manager import CameraManager
from core.detection_engine import DetectionEngine
from core.event_manager import EventManager
from core.models import ModuleDescriptor
from core.position_analyzer import PositionAnalyzer
from core.proximity_analyzer import ProximityAnalyzer
from core.session_runner import SessionRunner
from modules.obstacle_detection import ObstacleDetectionModule, ObstacleDetectionSettings
from services.notification_manager import NotificationManager
from services.runtime_env import is_cloud_mode
from services.voice_assistant import VoiceAssistant
from ui.dashboard import AppContext, render_app

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

GESTURE_RECOGNITION_PLACEHOLDER = ModuleDescriptor(
    module_id="gesture_recognition",
    display_name="Gesture to Speech",
    short_label="Gesture to Speech",
    description=(
        "Future Phase 2 module using MediaPipe Hands to detect hand gestures "
        "and convert them into text and spoken output via the shared VoiceAssistant."
    ),
    phase="Phase 2",
    available=False,
    status_badge="COMING SOON",
    icon="✋",
)


@st.cache_resource(show_spinner=False)
def get_app_context() -> AppContext:
    """Create process-wide shared services and module registry once."""
    settings = AppSettings()
    cloud_mode = is_cloud_mode()

    # Reusable hardware & audio infrastructure
    camera = CameraManager(config=settings.camera)
    voice = VoiceAssistant(
        config=settings.voice,
        enable_local_tts=not cloud_mode,
    )
    notifications = NotificationManager(voice_assistant=voice)

    # Phase 1: Obstacle Detection module
    detection_engine = DetectionEngine(config=settings.detection)
    position_analyzer = PositionAnalyzer()
    proximity_analyzer = ProximityAnalyzer(config=settings.proximity)
    event_manager = EventManager(config=settings.events)
    obstacle_settings = ObstacleDetectionSettings()

    obstacle_module = ObstacleDetectionModule(
        detection_engine=detection_engine,
        position_analyzer=position_analyzer,
        proximity_analyzer=proximity_analyzer,
        event_manager=event_manager,
        notification_manager=notifications,
        settings=obstacle_settings,
    )

    # Module registry (Phase 1 active + Phase 2 roadmap placeholder)
    registry = ModuleRegistry()
    registry.register_module(obstacle_module)
    registry.register_placeholder(GESTURE_RECOGNITION_PLACEHOLDER)

    # Single-loop session orchestrator preventing dual camera loops
    session = SessionRunner(camera=camera, registry=registry)

    return AppContext(
        settings=settings,
        camera=camera,
        detection_engine=detection_engine,
        voice=voice,
        notifications=notifications,
        obstacle_module=obstacle_module,
        registry=registry,
        session=session,
        cloud_mode=cloud_mode,
    )


def main() -> None:
    st.set_page_config(
        page_title="VISIONASSIST AI — Real-Time Obstacle Detection",
        page_icon="🎯",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    ctx = get_app_context()
    render_app(ctx)


if __name__ == "__main__":
    main()

