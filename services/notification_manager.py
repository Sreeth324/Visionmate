"""Notification manager bridging confirmed AI events to VoiceAssistant."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from core.models import DetectionEvent, PositionZone, ProximityLevel
from services.voice_assistant import VoiceAssistant

VEHICLE_CLASSES = {"car", "bus", "truck", "motorcycle", "bicycle"}


@dataclass(frozen=True)
class UINotification:
    """Short alert entry shown in the dashboard."""

    timestamp: datetime
    level: str  # "info" | "warning" | "high"
    message: str
    source: str
    spoken: bool = False


class NotificationManager:
    """Formats DetectionEvents into concise natural announcements and UI alerts."""

    def __init__(self, voice_assistant: VoiceAssistant, max_alerts: int = 25) -> None:
        self.voice = voice_assistant
        self._alerts: deque[UINotification] = deque(maxlen=max_alerts)

    def format_obstacle_announcement(self, event: DetectionEvent) -> str:
        """Build a concise, non-overclaiming spoken warning for an event."""
        raw_label = event.label.lower()
        spoken_label = self._spoken_label(raw_label)

        zone_phrase = {
            PositionZone.LEFT: "on your left",
            PositionZone.CENTRE: "ahead, centre",
            PositionZone.RIGHT: "on your right",
        }.get(event.zone, "ahead")

        if event.proximity == ProximityLevel.CLOSE:
            return f"{spoken_label} detected {zone_phrase}, visually close."
        if event.reason == "zone_changed":
            return f"{spoken_label} now {zone_phrase}."
        return f"{spoken_label} detected {zone_phrase}."

    @staticmethod
    def _spoken_label(label: str) -> str:
        """Convert COCO class label into natural spoken phrasing."""
        if label in {"car", "bus", "truck"}:
            return f"Vehicle ({label})" if label != "car" else "Vehicle"
        if label == "couch":
            return "Sofa"
        if label == "potted plant":
            return "Plant"
        if label == "tv":
            return "Screen"
        return label.replace("_", " ").capitalize()

    def process_events(
        self,
        events: list[DetectionEvent],
        *,
        source_module: str = "obstacle_detection",
    ) -> list[UINotification]:
        """Dispatch prioritized confirmed events to VoiceAssistant and alert log."""
        if not events:
            return []

        created: list[UINotification] = []
        # Dispatch highest-priority event first so cooldown favors critical cues
        for event in events:
            message = self.format_obstacle_announcement(event)
            event.message = message

            is_escalation = (
                event.reason == "proximity_escalated"
                and event.proximity == ProximityLevel.CLOSE
            )
            priority = event.priority + (15 if event.proximity == ProximityLevel.CLOSE else 0)
            if event.zone == PositionZone.CENTRE:
                priority += 8

            dedup_key = f"{source_module}:{event.label.lower()}:{event.zone.value}"
            spoken = self.voice.speak(
                message,
                priority=priority,
                dedup_key=dedup_key,
                bypass_duplicate_cooldown=is_escalation,
                source_module=source_module,
            )
            event.announced = spoken

            alert_level = (
                "high"
                if event.proximity == ProximityLevel.CLOSE
                else ("warning" if event.label.lower() in VEHICLE_CLASSES else "info")
            )
            note = UINotification(
                timestamp=event.timestamp,
                level=alert_level,
                message=message,
                source=source_module,
                spoken=spoken,
            )
            self._alerts.appendleft(note)
            created.append(note)

        return created

    def notify_text(
        self,
        message: str,
        *,
        speak: bool = True,
        priority: int = 60,
        dedup_key: Optional[str] = None,
        source_module: str = "system",
    ) -> UINotification:
        """Generic helper usable by future modules (e.g., Gesture-to-Speech)."""
        spoken = False
        if speak:
            spoken = self.voice.speak(
                message,
                priority=priority,
                dedup_key=dedup_key or message,
                source_module=source_module,
            )
        note = UINotification(
            timestamp=datetime.now(),
            level="info",
            message=message,
            source=source_module,
            spoken=spoken,
        )
        self._alerts.appendleft(note)
        return note

    def get_alerts(self, limit: int = 15) -> list[UINotification]:
        return list(self._alerts)[:limit]

    def clear_alerts(self) -> None:
        self._alerts.clear()

