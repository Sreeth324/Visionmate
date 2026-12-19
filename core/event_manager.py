"""Temporal confirmation, tracking, and detection history management."""

from __future__ import annotations

import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from config.settings import EventConfig
from core.models import (
    PROXIMITY_RANK,
    AnalyzedObject,
    DetectionEvent,
    PositionZone,
    ProximityLevel,
)


@dataclass
class _TrackState:
    """Internal temporal confirmation state for a (label, zone) observation."""

    label: str
    zone: PositionZone
    hits: deque[float] = field(default_factory=deque)
    last_seen: float = 0.0
    confirmed: bool = False
    last_confirmed_proximity: ProximityLevel = ProximityLevel.FAR
    last_confidence: float = 0.0
    last_priority: int = 0
    last_emitted_at: float = 0.0


class EventManager:
    """Confirms detections temporally to suppress single-frame flicker.

    An object-zone pair must appear across `confirm_frames` observations within
    `confirm_window_seconds` before emitting a confirmed DetectionEvent.
    """

    def __init__(self, config: Optional[EventConfig] = None) -> None:
        self.config = config or EventConfig()
        self._lock = threading.Lock()
        self._tracks: dict[tuple[str, PositionZone], _TrackState] = {}
        self._last_label_zone: dict[str, tuple[PositionZone, float]] = {}
        self._history: deque[DetectionEvent] = deque(maxlen=self.config.history_max_items)

    def update(
        self,
        objects: list[AnalyzedObject],
        now_monotonic: Optional[float] = None,
        now_wall: Optional[datetime] = None,
    ) -> list[DetectionEvent]:
        """Ingest current frame's analyzed objects and emit confirmed events."""
        now = now_monotonic if now_monotonic is not None else time.monotonic()
        wall_time = now_wall if now_wall is not None else datetime.now()

        # Keep strongest detection per (label, zone) in the current frame
        best_per_key: dict[tuple[str, PositionZone], AnalyzedObject] = {}
        for obj in objects:
            key = (obj.label.lower(), obj.zone)
            prev = best_per_key.get(key)
            if prev is None or (obj.proximity_score, obj.confidence) > (
                prev.proximity_score,
                prev.confidence,
            ):
                best_per_key[key] = obj

        emitted: list[DetectionEvent] = []

        with self._lock:
            # Prune stale tracks
            stale_keys = [
                key
                for key, track in self._tracks.items()
                if (now - track.last_seen) > self.config.stale_timeout_seconds
            ]
            for key in stale_keys:
                del self._tracks[key]

            for key, obj in best_per_key.items():
                track = self._tracks.get(key)
                if track is None:
                    track = _TrackState(label=obj.label, zone=obj.zone)
                    self._tracks[key] = track

                track.hits.append(now)
                cutoff = now - self.config.confirm_window_seconds
                while track.hits and track.hits[0] < cutoff:
                    track.hits.popleft()

                track.last_seen = now
                track.last_confidence = obj.confidence
                track.last_priority = obj.priority

                if len(track.hits) < self.config.confirm_frames:
                    continue

                reason: Optional[str] = None
                if not track.confirmed:
                    track.confirmed = True
                    prev_zone_info = self._last_label_zone.get(key[0])
                    if (
                        prev_zone_info is not None
                        and prev_zone_info[0] != obj.zone
                        and (now - prev_zone_info[1]) <= 4.0
                    ):
                        reason = "zone_changed"
                    else:
                        reason = "new"
                elif PROXIMITY_RANK[obj.proximity] > PROXIMITY_RANK[track.last_confirmed_proximity]:
                    # Only escalate once confirmed, e.g., Relatively far -> Visually close
                    if (now - track.last_emitted_at) >= 1.5:
                        reason = "proximity_escalated"

                track.last_confirmed_proximity = obj.proximity
                self._last_label_zone[key[0]] = (obj.zone, now)

                if reason is not None:
                    event = DetectionEvent(
                        event_id=uuid.uuid4().hex[:10],
                        timestamp=wall_time,
                        label=obj.label,
                        zone=obj.zone,
                        proximity=obj.proximity,
                        confidence=obj.confidence,
                        priority=obj.priority,
                        reason=reason,
                    )
                    track.last_emitted_at = now
                    emitted.append(event)
                    self._history.appendleft(event)

            # Prune very old last-zone records
            old_labels = [
                lbl for lbl, (_, ts) in self._last_label_zone.items() if (now - ts) > 10.0
            ]
            for lbl in old_labels:
                del self._last_label_zone[lbl]

        # Highest priority first
        emitted.sort(
            key=lambda e: (e.priority, PROXIMITY_RANK[e.proximity], e.confidence),
            reverse=True,
        )
        return emitted

    def get_history(self, limit: int = 25) -> list[DetectionEvent]:
        """Return most recent confirmed detection events (newest first)."""
        with self._lock:
            return list(self._history)[:limit]

    def clear(self) -> None:
        """Reset all tracking state and history."""
        with self._lock:
            self._tracks.clear()
            self._last_label_zone.clear()
            self._history.clear()

