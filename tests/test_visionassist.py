"""Automated verification tests for VisionAssist AI core, services, and modules."""

from __future__ import annotations

import time
import unittest
from datetime import datetime
from unittest.mock import MagicMock

import numpy as np

from config.settings import EventConfig, ProximityConfig, VoiceConfig
from core.base_module import AssistiveModule, ModuleRegistry
from core.camera_manager import CameraManager
from core.detection_engine import DetectionEngine
from core.event_manager import EventManager
from core.models import (
    AnalyzedObject,
    DetectionEvent,
    ModuleDescriptor,
    ModuleFrameResult,
    ModuleTelemetry,
    PositionZone,
    ProximityLevel,
    RawDetection,
)
from core.position_analyzer import PositionAnalyzer
from core.proximity_analyzer import (
    BaseDepthEstimator,
    ProximityAnalyzer,
    ProximityEstimate,
)
from core.session_runner import SessionRunner
from modules.obstacle_detection import ObstacleDetectionModule, ObstacleDetectionSettings
from services.notification_manager import NotificationManager
from services.voice_assistant import VoiceAssistant


class TestPositionAnalyzer(unittest.TestCase):
    def setUp(self) -> None:
        self.analyzer = PositionAnalyzer()

    def test_left_centre_right_classification(self) -> None:
        width = 600
        zone_l, center_l = self.analyzer.classify_bbox((10, 20, 110, 120), width)
        zone_c, center_c = self.analyzer.classify_bbox((250, 20, 350, 120), width)
        zone_r, center_r = self.analyzer.classify_bbox((450, 20, 580, 120), width)

        self.assertEqual(zone_l, PositionZone.LEFT)
        self.assertEqual(center_l, (60.0, 70.0))
        self.assertEqual(zone_c, PositionZone.CENTRE)
        self.assertEqual(center_c, (300.0, 70.0))
        self.assertEqual(zone_r, PositionZone.RIGHT)
        self.assertEqual(center_r, (515.0, 70.0))

    def test_count_by_zone(self) -> None:
        counts = self.analyzer.count_by_zone(
            [PositionZone.LEFT, PositionZone.LEFT, PositionZone.RIGHT]
        )
        self.assertEqual(counts, {"LEFT": 2, "CENTRE": 0, "RIGHT": 1})


class _DummyDepthEstimator(BaseDepthEstimator):
    @property
    def name(self) -> str:
        return "Dummy Monocular Depth"

    def estimate(self, bbox, frame_shape, label, frame=None) -> ProximityEstimate:
        return ProximityEstimate(
            level=ProximityLevel.CLOSE,
            score=0.95,
            area_ratio=0.5,
            height_ratio=0.7,
            method=self.name,
            is_approximation=False,
        )


class TestProximityAnalyzer(unittest.TestCase):
    def test_far_medium_close_approximation(self) -> None:
        analyzer = ProximityAnalyzer(config=ProximityConfig())
        frame_shape = (480, 640, 3)

        far = analyzer.analyze((20, 40, 70, 100), frame_shape, "person")
        mid = analyzer.analyze((180, 120, 340, 360), frame_shape, "person")
        close = analyzer.analyze((100, 40, 480, 470), frame_shape, "person")

        self.assertEqual(far.level, ProximityLevel.FAR)
        self.assertEqual(mid.level, ProximityLevel.MEDIUM)
        self.assertEqual(close.level, ProximityLevel.CLOSE)
        self.assertTrue(far.is_approximation)
        self.assertTrue(close.is_approximation)

    def test_pluggable_depth_estimator(self) -> None:
        analyzer = ProximityAnalyzer()
        analyzer.set_estimator(_DummyDepthEstimator())
        est = analyzer.analyze((0, 0, 10, 10), (480, 640, 3), "chair")
        self.assertEqual(est.level, ProximityLevel.CLOSE)
        self.assertEqual(est.method, "Dummy Monocular Depth")
        self.assertFalse(est.is_approximation)


class TestEventManager(unittest.TestCase):
    @staticmethod
    def _make_obj(label: str, zone: PositionZone, prox: ProximityLevel) -> AnalyzedObject:
        return AnalyzedObject(
            class_id=0,
            label=label,
            confidence=0.9,
            bbox=(0, 0, 100, 100),
            center=(50, 50),
            zone=zone,
            proximity=prox,
            proximity_score=0.8 if prox == ProximityLevel.CLOSE else 0.2,
            priority=80,
            area_ratio=0.1,
            height_ratio=0.3,
        )

    def test_temporal_confirmation_and_escalation(self) -> None:
        em = EventManager(EventConfig(confirm_frames=3, confirm_window_seconds=2.0))
        obj = self._make_obj("Person", PositionZone.LEFT, ProximityLevel.FAR)

        self.assertEqual(em.update([obj], now_monotonic=1.0), [])
        self.assertEqual(em.update([obj], now_monotonic=1.2), [])
        confirmed = em.update([obj], now_monotonic=1.4)
        self.assertEqual(len(confirmed), 1)
        self.assertEqual(confirmed[0].reason, "new")

        # Duplicate same proximity should not re-emit
        self.assertEqual(em.update([obj], now_monotonic=2.0), [])
        self.assertEqual(em.update([obj], now_monotonic=2.6), [])

        # Escalating to visually close while track stays active should emit
        close_obj = self._make_obj("Person", PositionZone.LEFT, ProximityLevel.CLOSE)
        esc = em.update([close_obj], now_monotonic=3.2)
        self.assertEqual(len(esc), 1)
        self.assertEqual(esc[0].reason, "proximity_escalated")

        self.assertEqual(len(em.get_history()), 2)
        em.clear()
        self.assertEqual(em.get_history(), [])


class TestVoiceAndNotifications(unittest.TestCase):
    def test_announcement_formatting(self) -> None:
        voice = MagicMock(spec=VoiceAssistant)
        voice.speak.return_value = True
        nm = NotificationManager(voice)

        e_person = DetectionEvent(
            "1", datetime.now(), "Person", PositionZone.LEFT, ProximityLevel.FAR, 0.9, 80, "new"
        )
        e_chair = DetectionEvent(
            "2", datetime.now(), "Chair", PositionZone.CENTRE, ProximityLevel.MEDIUM, 0.8, 60, "new"
        )
        e_car = DetectionEvent(
            "3", datetime.now(), "Car", PositionZone.RIGHT, ProximityLevel.CLOSE, 0.95, 85, "new"
        )

        self.assertEqual(
            nm.format_obstacle_announcement(e_person),
            "Person detected on your left.",
        )
        self.assertEqual(
            nm.format_obstacle_announcement(e_chair),
            "Chair detected ahead, centre.",
        )
        self.assertEqual(
            nm.format_obstacle_announcement(e_car),
            "Vehicle detected on your right, visually close.",
        )

    def test_voice_cooldown_and_duplicate_suppression(self) -> None:
        va = VoiceAssistant(
            VoiceConfig(
                enabled=True,
                global_cooldown_seconds=1.5,
                duplicate_cooldown_seconds=5.0,
                escalation_cooldown_seconds=1.0,
            )
        )
        try:
            self.assertTrue(
                va.speak("Person detected on your left.", dedup_key="obstacle:person:LEFT")
            )
            # Immediate global cooldown blocks
            self.assertFalse(
                va.speak("Chair detected ahead, centre.", dedup_key="obstacle:chair:CENTRE")
            )
            va.update_config(enabled=False)
            self.assertFalse(va.speak("Should not speak", bypass_global_cooldown=True))
        finally:
            va.shutdown()


class _StubGestureModule(AssistiveModule):
    DESCRIPTOR = ModuleDescriptor(
        module_id="gesture_stub",
        display_name="Gesture Stub",
        short_label="Gesture Stub",
        description="Test stub verifying Phase 2 single-loop switching.",
        phase="Phase 2",
        available=True,
        status_badge="TEST",
        icon="✋",
    )

    def __init__(self) -> None:
        self.activated = False
        self.deactivated = False
        self._paused = False

    @property
    def descriptor(self) -> ModuleDescriptor:
        return self.DESCRIPTOR

    def activate(self) -> None:
        self.activated = True

    def deactivate(self) -> None:
        self.deactivated = True

    def process_frame(self, frame: np.ndarray) -> ModuleFrameResult:
        return ModuleFrameResult(
            annotated_frame=frame,
            telemetry=ModuleTelemetry(module_id=self.module_id, timestamp=time.monotonic()),
        )

    def pause(self) -> None:
        self._paused = True

    def resume(self) -> None:
        self._paused = False

    @property
    def is_paused(self) -> bool:
        return self._paused

    def get_history(self):
        return []

    def clear_history(self) -> None:
        pass


class TestModuleRegistryAndObstaclePipeline(unittest.TestCase):
    def test_registry_placeholder_not_activatable(self) -> None:
        reg = ModuleRegistry()
        placeholder = ModuleDescriptor(
            module_id="gesture_recognition",
            display_name="Gesture to Speech",
            short_label="Gesture to Speech",
            description="Coming soon",
            phase="Phase 2",
            available=False,
            status_badge="COMING SOON",
            icon="✋",
        )
        reg.register_placeholder(placeholder)
        self.assertIsNone(reg.get_module("gesture_recognition"))
        self.assertIsNotNone(reg.get_descriptor("gesture_recognition"))

        cam = CameraManager()
        runner = SessionRunner(camera=cam, registry=reg)
        ok, msg = runner.start("gesture_recognition")
        self.assertFalse(ok)
        self.assertIn("not available", msg)

    def test_obstacle_module_renders_boxes_and_pause(self) -> None:
        mock_engine = MagicMock(spec=DetectionEngine)
        mock_engine.is_loaded = True
        mock_engine.last_error = ""
        mock_engine.last_inference_ms = 24.0
        mock_engine.config = MagicMock(model_name="yolo11n.pt", imgsz=480, confidence_threshold=0.4)
        mock_engine.model_path = "models/yolo11n.pt"
        mock_engine.detect.return_value = [
            RawDetection(0, "person", 0.92, (40, 80, 200, 440)),
            RawDetection(56, "chair", 0.77, (260, 200, 380, 420)),
        ]

        voice = MagicMock(spec=VoiceAssistant)
        voice.speak.return_value = True
        notif = NotificationManager(voice)

        module = ObstacleDetectionModule(
            detection_engine=mock_engine,
            position_analyzer=PositionAnalyzer(),
            proximity_analyzer=ProximityAnalyzer(),
            event_manager=EventManager(EventConfig(confirm_frames=2)),
            notification_manager=notif,
            settings=ObstacleDetectionSettings(),
        )

        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        r1 = module.process_frame(frame)
        self.assertEqual(r1.telemetry.total_objects, 2)
        self.assertEqual(r1.telemetry.zone_counts["LEFT"], 1)
        self.assertEqual(r1.telemetry.zone_counts["CENTRE"], 1)
        self.assertEqual(r1.telemetry.zone_counts["RIGHT"], 0)
        self.assertEqual(r1.annotated_frame.shape, frame.shape)
        self.assertFalse(np.array_equal(r1.annotated_frame, frame))

        module.pause()
        r_paused = module.process_frame(frame)
        self.assertTrue(r_paused.telemetry.paused)
        self.assertEqual(r_paused.telemetry.total_objects, 0)
        module.resume()

    def test_invalid_camera_index_graceful_error(self) -> None:
        cam = CameraManager()
        cam.update_config(camera_index=99)
        ok, msg = cam.start()
        self.assertFalse(ok)
        self.assertIn("Unable to open camera", msg)
        self.assertFalse(cam.is_connected)
        cam.stop()

    def test_stub_module_switch_contract(self) -> None:
        reg = ModuleRegistry()
        stub = _StubGestureModule()
        reg.register_module(stub)
        cam = CameraManager()
        runner = SessionRunner(camera=cam, registry=reg)
        ok, _ = runner.switch_module("gesture_stub")
        self.assertTrue(ok)
        self.assertEqual(runner.active_module_id, "gesture_stub")


if __name__ == "__main__":
    unittest.main()

