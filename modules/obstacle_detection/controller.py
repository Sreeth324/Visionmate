"""Obstacle Detection module implementing the common AssistiveModule interface."""

from __future__ import annotations

import threading
import time
from typing import Any, Optional

import cv2
import numpy as np

from core.base_module import AssistiveModule
from core.detection_engine import DetectionEngine, DetectionEngineError
from core.event_manager import EventManager
from core.models import (
    PROXIMITY_RANK,
    AnalyzedObject,
    DetectionEvent,
    ModuleDescriptor,
    ModuleFrameResult,
    ModuleTelemetry,
    PositionZone,
    ProximityLevel,
)
from core.position_analyzer import PositionAnalyzer
from core.proximity_analyzer import ProximityAnalyzer
from modules.obstacle_detection.settings import ObstacleDetectionSettings
from services.notification_manager import NotificationManager


# Calm, human-friendly BGR color palette matching VisionAssist's light UI
_COLOR_FAR = (166, 128, 82)       # Muted slate blue (#5280A6)
_COLOR_MEDIUM = (78, 158, 212)    # Warm ochre (#D49E4E)
_COLOR_CLOSE = (78, 88, 194)      # Muted terracotta (#C2584E)
_COLOR_DIVIDER = (210, 214, 218)  # Gentle light slate divider
_COLOR_TEXT_DARK = (28, 32, 36)
_COLOR_TEXT_LIGHT = (248, 246, 242)


class ObstacleDetectionModule(AssistiveModule):
    """Phase 1 module: real-time YOLO obstacle detection, zone analysis, and voice cues."""

    DESCRIPTOR = ModuleDescriptor(
        module_id="obstacle_detection",
        display_name="Obstacle Detection",
        short_label="Obstacle Detection",
        description=(
            "Real-time YOLO nano object detection with LEFT / CENTRE / RIGHT "
            "zone classification, visual proximity approximation, and spoken alerts."
        ),
        phase="Phase 1",
        available=True,
        status_badge="ACTIVE",
        icon="🎯",
    )

    def __init__(
        self,
        detection_engine: DetectionEngine,
        position_analyzer: PositionAnalyzer,
        proximity_analyzer: ProximityAnalyzer,
        event_manager: EventManager,
        notification_manager: NotificationManager,
        settings: Optional[ObstacleDetectionSettings] = None,
    ) -> None:
        self.engine = detection_engine
        self.position = position_analyzer
        self.proximity = proximity_analyzer
        self.events = event_manager
        self.notifications = notification_manager
        self.settings = settings or ObstacleDetectionSettings()

        self._lock = threading.Lock()
        self._paused = False
        self._last_objects: list[AnalyzedObject] = []
        self._last_latest_detection: Optional[AnalyzedObject] = None

    @property
    def descriptor(self) -> ModuleDescriptor:
        return self.DESCRIPTOR

    @property
    def is_paused(self) -> bool:
        with self._lock:
            return self._paused

    def activate(self) -> None:
        """Ensure YOLO weights are loaded before frame processing begins."""
        self.engine.load_model()
        with self._lock:
            self._paused = False

    def deactivate(self) -> None:
        """Clear transient tracking state when switching away or stopping."""
        self.events.clear()
        with self._lock:
            self._last_objects = []
            self._last_latest_detection = None

    def pause(self) -> None:
        with self._lock:
            self._paused = True

    def resume(self) -> None:
        with self._lock:
            self._paused = False

    def get_history(self) -> list[DetectionEvent]:
        return self.events.get_history(limit=30)

    def clear_history(self) -> None:
        self.events.clear()
        self.notifications.clear_alerts()

    def get_status_summary(self) -> dict[str, Any]:
        return {
            "paused": self.is_paused,
            "model_loaded": self.engine.is_loaded,
            "model_path": str(self.engine.model_path),
            "confidence_threshold": self.engine.config.confidence_threshold,
            "imgsz": self.engine.config.imgsz,
            "proximity_method": self.proximity.estimator_name,
        }

    # ------------------------------------------------------------------
    # Core Frame Pipeline
    # ------------------------------------------------------------------
    def process_frame(self, frame: np.ndarray) -> ModuleFrameResult:
        now = time.monotonic()
        annotated = frame.copy()
        frame_h, frame_w = annotated.shape[:2]

        if self.is_paused:
            zero_counts = {
                PositionZone.LEFT.value: 0,
                PositionZone.CENTRE.value: 0,
                PositionZone.RIGHT.value: 0,
            }
            if self.settings.show_zone_overlay:
                self._draw_zone_guides(annotated, frame_w, frame_h, zero_counts)
            self._draw_paused_banner(annotated, frame_w, frame_h)
            telemetry = ModuleTelemetry(
                module_id=self.module_id,
                timestamp=now,
                inference_ms=0.0,
                total_objects=0,
                zone_counts=zero_counts,
                objects=[],
                latest_detection=self._get_last_detection(),
                paused=True,
                status_message="Detection paused",
                extra={"proximity_method": self.proximity.estimator_name},
            )
            return ModuleFrameResult(annotated_frame=annotated, telemetry=telemetry)

        # 1. Object Detection (YOLO nano)
        try:
            raw_detections = self.engine.detect(frame)
            error_msg = self.engine.last_error
        except DetectionEngineError as exc:
            error_msg = str(exc)
            raw_detections = []

        # 2. Spatial Position + Visual Proximity Analysis
        analyzed: list[AnalyzedObject] = []
        for raw in raw_detections:
            zone, center = self.position.classify_bbox(raw.bbox, frame_w)
            prox = self.proximity.analyze(raw.bbox, frame.shape, raw.label, frame=frame)
            priority = self.settings.get_priority(raw.label)
            analyzed.append(
                AnalyzedObject(
                    class_id=raw.class_id,
                    label=self.settings.get_display_label(raw.label),
                    confidence=raw.confidence,
                    bbox=raw.bbox,
                    center=center,
                    zone=zone,
                    proximity=prox.level,
                    proximity_score=prox.score,
                    priority=priority,
                    area_ratio=prox.area_ratio,
                    height_ratio=prox.height_ratio,
                    proximity_is_approximation=prox.is_approximation,
                )
            )

        # Sort visually close & high-priority objects first
        analyzed.sort(
            key=lambda o: (PROXIMITY_RANK[o.proximity], o.priority, o.confidence),
            reverse=True,
        )

        zone_counts = self.position.count_by_zone(obj.zone for obj in analyzed)

        # 3. Temporal Confirmation & Spoken Announcements
        new_events = self.events.update(analyzed, now_monotonic=now)
        if new_events:
            self.notifications.process_events(new_events, source_module=self.module_id)

        latest = analyzed[0] if analyzed else self._get_last_detection()
        with self._lock:
            self._last_objects = list(analyzed)
            if analyzed:
                self._last_latest_detection = analyzed[0]

        # 4. Draw Overlays
        if self.settings.show_zone_overlay:
            self._draw_zone_guides(annotated, frame_w, frame_h, zone_counts)
        for obj in analyzed:
            self._draw_detection_box(annotated, obj, frame_w, frame_h)

        telemetry = ModuleTelemetry(
            module_id=self.module_id,
            timestamp=now,
            inference_ms=self.engine.last_inference_ms,
            total_objects=len(analyzed),
            zone_counts=zone_counts,
            objects=analyzed,
            latest_detection=latest,
            new_events=new_events,
            paused=False,
            status_message=(
                f"Detecting ({len(analyzed)} object{'s' if len(analyzed) != 1 else ''})"
                if not error_msg
                else "Detection warning"
            ),
            error_message=error_msg,
            extra={
                "proximity_method": self.proximity.estimator_name,
                "model_name": self.engine.config.model_name,
                "imgsz": self.engine.config.imgsz,
            },
        )
        return ModuleFrameResult(annotated_frame=annotated, telemetry=telemetry)

    def _get_last_detection(self) -> Optional[AnalyzedObject]:
        with self._lock:
            return self._last_latest_detection

    # ------------------------------------------------------------------
    # Rendering Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _color_for_proximity(level: ProximityLevel) -> tuple[int, int, int]:
        if level == ProximityLevel.CLOSE:
            return _COLOR_CLOSE
        if level == ProximityLevel.MEDIUM:
            return _COLOR_MEDIUM
        return _COLOR_FAR

    def _draw_zone_guides(
        self,
        img: np.ndarray,
        frame_w: int,
        frame_h: int,
        zone_counts: dict[str, int],
    ) -> None:
        x_left, x_right = self.position.get_zone_boundaries(frame_w)

        # Subtle dashed vertical lines separating LEFT | CENTRE | RIGHT
        dash_len = 12
        gap_len = 10
        overlay = img.copy()
        for x in (x_left, x_right):
            for y in range(40, frame_h, dash_len + gap_len):
                y_end = min(y + dash_len, frame_h)
                cv2.line(overlay, (x, y), (x, y_end), _COLOR_DIVIDER, 1, cv2.LINE_AA)

        # Top semi-transparent warm charcoal bar for clear, readable zone labels
        bar_h = 34
        cv2.rectangle(overlay, (0, 0), (frame_w, bar_h), (42, 47, 52), -1)
        cv2.addWeighted(overlay, 0.72, img, 0.28, 0, img)

        # Subtle horizontal divider hairline below bar
        cv2.line(img, (0, bar_h), (frame_w, bar_h), (120, 126, 132), 1)
        cv2.line(img, (x_left, 0), (x_left, bar_h), (120, 126, 132), 1)
        cv2.line(img, (x_right, 0), (x_right, bar_h), (120, 126, 132), 1)

        zones = [
            (PositionZone.LEFT.value, 0, x_left),
            (PositionZone.CENTRE.value, x_left, x_right),
            (PositionZone.RIGHT.value, x_right, frame_w),
        ]
        for label, sx, ex in zones:
            count = zone_counts.get(label, 0)
            text = (
                f"{label}  ({count})"
                if self.settings.show_zone_counts_on_frame
                else label
            )
            font = cv2.FONT_HERSHEY_SIMPLEX
            scale = 0.48 if frame_w >= 500 else 0.40
            thickness = 1
            (tw, th), _ = cv2.getTextSize(text, font, scale, thickness)
            tx = sx + max(6, (ex - sx - tw) // 2)
            ty = (bar_h + th) // 2 - 1
            color = (248, 246, 242) if count > 0 else (196, 200, 205)
            cv2.putText(img, text, (tx, ty), font, scale, color, thickness, cv2.LINE_AA)

    def _draw_detection_box(
        self,
        img: np.ndarray,
        obj: AnalyzedObject,
        frame_w: int,
        frame_h: int,
    ) -> None:
        x1, y1, x2, y2 = (int(round(v)) for v in obj.bbox)
        x1 = max(2, min(frame_w - 3, x1))
        y1 = max(36, min(frame_h - 3, y1))
        x2 = max(x1 + 4, min(frame_w - 2, x2))
        y2 = max(y1 + 4, min(frame_h - 2, y2))

        color = self._color_for_proximity(obj.proximity)
        cv2.rectangle(img, (x1, y1), (x2, y2), color, 2, cv2.LINE_AA)

        # Corner accent brackets for sleek smart-glasses look
        corner = min(18, max(8, (x2 - x1) // 5, (y2 - y1) // 5))
        t = 4
        # Top-left
        cv2.line(img, (x1, y1), (x1 + corner, y1), color, t, cv2.LINE_AA)
        cv2.line(img, (x1, y1), (x1, y1 + corner), color, t, cv2.LINE_AA)
        # Top-right
        cv2.line(img, (x2, y1), (x2 - corner, y1), color, t, cv2.LINE_AA)
        cv2.line(img, (x2, y1), (x2, y1 + corner), color, t, cv2.LINE_AA)
        # Bottom-left
        cv2.line(img, (x1, y2), (x1 + corner, y2), color, t, cv2.LINE_AA)
        cv2.line(img, (x1, y2), (x1, y2 - corner), color, t, cv2.LINE_AA)
        # Bottom-right
        cv2.line(img, (x2, y2), (x2 - corner, y2), color, t, cv2.LINE_AA)
        cv2.line(img, (x2, y2), (x2, y2 - corner), color, t, cv2.LINE_AA)

        # Bounding-box center dot indicating zone reference point
        if self.settings.draw_center_dot:
            cx, cy = int(round(obj.center[0])), int(round(obj.center[1]))
            cx = max(2, min(frame_w - 2, cx))
            cy = max(36, min(frame_h - 2, cy))
            cv2.circle(img, (cx, cy), 4, color, -1, cv2.LINE_AA)
            cv2.circle(img, (cx, cy), 5, _COLOR_TEXT_DARK, 1, cv2.LINE_AA)

        # Top label pill
        parts = [obj.label.upper(), obj.zone.value]
        if self.settings.show_confidence:
            parts.append(f"{int(round(obj.confidence * 100))}%")
        label_text = " | ".join(parts)

        font = cv2.FONT_HERSHEY_SIMPLEX
        scale = 0.48
        thickness = 1
        (tw, th), baseline = cv2.getTextSize(label_text, font, scale, thickness)
        pad_x, pad_y = 6, 4
        pill_x1 = x1
        pill_x2 = min(frame_w - 2, x1 + tw + pad_x * 2)
        if y1 - (th + pad_y * 2 + baseline) >= 36:
            pill_y2 = y1 - 2
            pill_y1 = pill_y2 - (th + pad_y * 2)
        else:
            pill_y1 = y1 + 2
            pill_y2 = min(frame_h - 2, pill_y1 + th + pad_y * 2)

        cv2.rectangle(img, (pill_x1, pill_y1), (pill_x2, pill_y2), color, -1)
        cv2.putText(
            img,
            label_text,
            (pill_x1 + pad_x, pill_y2 - pad_y),
            font,
            scale,
            _COLOR_TEXT_LIGHT,
            thickness,
            cv2.LINE_AA,
        )

        # Proximity approximation tag
        if self.settings.show_proximity_tag and (y2 - y1) >= 62:
            prox_text = f"{obj.proximity.value} (approx.)"
            (ptw, pth), _ = cv2.getTextSize(prox_text, font, 0.40, 1)
            px1 = x1
            px2 = min(frame_w - 2, x1 + ptw + 10)
            py1 = max(pill_y2 + 2, y2 - (pth + 8))
            py2 = min(frame_h - 2, py1 + pth + 8)
            cv2.rectangle(img, (px1, py1), (px2, py2), (16, 20, 28), -1)
            cv2.rectangle(img, (px1, py1), (px2, py2), color, 1)
            cv2.putText(
                img,
                prox_text,
                (px1 + 5, py2 - 4),
                font,
                0.40,
                _COLOR_TEXT_LIGHT,
                1,
                cv2.LINE_AA,
            )

    @staticmethod
    def _draw_paused_banner(img: np.ndarray, frame_w: int, frame_h: int) -> None:
        overlay = img.copy()
        bh = 52
        by1 = (frame_h - bh) // 2
        by2 = by1 + bh
        cv2.rectangle(overlay, (0, by1), (frame_w, by2), (42, 47, 52), -1)
        cv2.addWeighted(overlay, 0.78, img, 0.22, 0, img)

        text = "DETECTION PAUSED  -  LIVE CAMERA ACTIVE"
        font = cv2.FONT_HERSHEY_SIMPLEX
        scale = 0.54 if frame_w >= 540 else 0.42
        (tw, th), _ = cv2.getTextSize(text, font, scale, 1)
        tx = max(12, (frame_w - tw) // 2)
        ty = by1 + (bh + th) // 2 - 2
        cv2.putText(img, text, (tx, ty), font, scale, (240, 232, 218), 1, cv2.LINE_AA)

