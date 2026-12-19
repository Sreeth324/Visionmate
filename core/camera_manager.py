"""Reusable, thread-safe webcam capture manager for VisionAssist AI.

Designed to be shared across independent AI modules (Obstacle Detection in
Phase 1, Hand Gesture Recognition in Phase 2, and future assistive modes).
Only a single capture loop owns the physical camera handle at any time.
"""

from __future__ import annotations

import logging
import sys
import threading
import time
from collections import deque
from typing import Optional

import cv2
import numpy as np

from config.settings import CameraConfig

logger = logging.getLogger(__name__)


class CameraManager:
    """Manages webcam lifecycle, background frame grabbing, and clean release."""

    def __init__(self, config: Optional[CameraConfig] = None) -> None:
        self.config = config or CameraConfig()
        self._lock = threading.Lock()
        self._lifecycle_lock = threading.Lock()

        self._cap: Optional[cv2.VideoCapture] = None
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

        self._running = False
        self._connected = False
        self._latest_frame: Optional[np.ndarray] = None
        self._frame_seq: int = 0
        self._frame_timestamp: float = 0.0
        self._fps_timestamps: deque[float] = deque(maxlen=30)
        self._camera_fps: float = 0.0
        self._resolution: tuple[int, int] = (0, 0)
        self._status_message: str = "Camera disconnected"
        self._last_error: str = ""
        self._active_backend: str = ""

    # ------------------------------------------------------------------
    # Public properties
    # ------------------------------------------------------------------
    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._running

    @property
    def is_connected(self) -> bool:
        with self._lock:
            return self._connected

    @property
    def status_message(self) -> str:
        with self._lock:
            return self._status_message

    @property
    def last_error(self) -> str:
        with self._lock:
            return self._last_error

    @property
    def camera_fps(self) -> float:
        with self._lock:
            return round(self._camera_fps, 1)

    @property
    def resolution(self) -> tuple[int, int]:
        with self._lock:
            return self._resolution

    @property
    def active_backend(self) -> str:
        with self._lock:
            return self._active_backend

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------
    def update_config(
        self,
        *,
        camera_index: Optional[int] = None,
        mirror_preview: Optional[bool] = None,
        width: Optional[int] = None,
        height: Optional[int] = None,
        process_fps: Optional[float] = None,
        preferred_backend: Optional[str] = None,
    ) -> bool:
        """Update camera settings. Returns True if a restart is recommended."""
        restart_needed = False
        if camera_index is not None and camera_index != self.config.camera_index:
            self.config.camera_index = int(camera_index)
            restart_needed = True
        if width is not None and width != self.config.width:
            self.config.width = int(width)
            restart_needed = True
        if height is not None and height != self.config.height:
            self.config.height = int(height)
            restart_needed = True
        if preferred_backend is not None and preferred_backend != self.config.preferred_backend:
            self.config.preferred_backend = preferred_backend
            restart_needed = True
        if mirror_preview is not None:
            self.config.mirror_preview = bool(mirror_preview)
        if process_fps is not None:
            self.config.process_fps = max(1.0, min(30.0, float(process_fps)))
        return restart_needed

    # ------------------------------------------------------------------
    # Backend selection
    # ------------------------------------------------------------------
    def _candidate_backends(self) -> list[tuple[str, int]]:
        pref = (self.config.preferred_backend or "auto").lower()
        if sys.platform.startswith("win"):
            mapping = {
                "dshow": [("DirectShow", cv2.CAP_DSHOW)],
                "msmf": [("Media Foundation", cv2.CAP_MSMF)],
                "default": [("Default", cv2.CAP_ANY)],
                "auto": [
                    ("DirectShow", cv2.CAP_DSHOW),
                    ("Media Foundation", cv2.CAP_MSMF),
                    ("Default", cv2.CAP_ANY),
                ],
            }
            return mapping.get(pref, mapping["auto"])
        return [("Default", cv2.CAP_ANY)]

    def _open_capture(self) -> tuple[Optional[cv2.VideoCapture], str]:
        index = self.config.camera_index
        for backend_name, backend_flag in self._candidate_backends():
            cap: Optional[cv2.VideoCapture] = None
            try:
                cap = cv2.VideoCapture(index, backend_flag)
                if not cap.isOpened():
                    cap.release()
                    continue

                # Configure lightweight resolution and small buffer for low latency
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.config.width)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.config.height)
                cap.set(cv2.CAP_PROP_FPS, self.config.capture_fps)
                try:
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                except Exception:
                    pass

                # Validate that at least one frame can be grabbed
                ok, frame = cap.read()
                if ok and frame is not None and frame.size > 0:
                    return cap, backend_name

                # Retry briefly in case camera needs warm-up
                deadline = time.monotonic() + 1.5
                while time.monotonic() < deadline:
                    ok, frame = cap.read()
                    if ok and frame is not None and frame.size > 0:
                        return cap, backend_name
                    time.sleep(0.08)

                cap.release()
            except Exception as exc:
                logger.warning("Failed opening camera %s via %s: %s", index, backend_name, exc)
                if cap is not None:
                    try:
                        cap.release()
                    except Exception:
                        pass
        return None, ""

    # ------------------------------------------------------------------
    # Lifecycle controls
    # ------------------------------------------------------------------
    def start(self) -> tuple[bool, str]:
        """Start the webcam capture thread if not already running."""
        with self._lifecycle_lock:
            if self._running and self._thread is not None and self._thread.is_alive():
                return True, self.status_message

            self._set_status("Connecting to camera...", connected=False, error="")
            cap, backend_name = self._open_capture()
            if cap is None:
                msg = (
                    f"Unable to open camera index {self.config.camera_index}. "
                    "Check that a webcam is connected and not used by another application."
                )
                self._set_status("Camera unavailable", connected=False, error=msg)
                return False, msg

            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or self.config.width
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or self.config.height

            with self._lock:
                self._cap = cap
                self._running = True
                self._connected = True
                self._active_backend = backend_name
                self._resolution = (width, height)
                self._fps_timestamps.clear()
                self._camera_fps = 0.0
                self._last_error = ""
                self._status_message = f"Connected ({backend_name}, {width}x{height})"

            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._capture_loop,
                name="VisionAssist-CameraThread",
                daemon=True,
            )
            self._thread.start()
            logger.info("Camera started: index=%s backend=%s", self.config.camera_index, backend_name)
            return True, self.status_message

    def stop(self) -> None:
        """Stop the capture loop and cleanly release the webcam hardware handle."""
        with self._lifecycle_lock:
            self._stop_event.set()
            thread = self._thread
            self._thread = None

            if thread is not None and thread.is_alive():
                thread.join(timeout=2.5)

            with self._lock:
                cap = self._cap
                self._cap = None
                self._running = False
                self._connected = False
                self._latest_frame = None
                self._camera_fps = 0.0
                self._resolution = (0, 0)
                self._active_backend = ""
                self._status_message = "Camera disconnected"

            if cap is not None:
                try:
                    cap.release()
                except Exception as exc:
                    logger.warning("Error releasing camera handle: %s", exc)
            logger.info("Camera stopped and released.")

    def _capture_loop(self) -> None:
        consecutive_failures = 0
        try:
            while not self._stop_event.is_set():
                with self._lock:
                    cap = self._cap
                    mirror = self.config.mirror_preview

                if cap is None or not cap.isOpened():
                    self._set_status(
                        "Camera disconnected",
                        connected=False,
                        error="Webcam stream was closed unexpectedly.",
                    )
                    break

                ok, frame = cap.read()
                if not ok or frame is None or frame.size == 0:
                    consecutive_failures += 1
                    if consecutive_failures >= self.config.read_retry_limit:
                        self._set_status(
                            "Camera read error",
                            connected=False,
                            error=(
                                "Lost frames from the webcam. "
                                "Ensure it is plugged in and not blocked by another app."
                            ),
                        )
                        break
                    time.sleep(0.05)
                    continue

                consecutive_failures = 0
                if mirror:
                    frame = cv2.flip(frame, 1)

                now = time.monotonic()
                with self._lock:
                    self._latest_frame = frame
                    self._frame_seq += 1
                    self._frame_timestamp = now
                    self._fps_timestamps.append(now)
                    if len(self._fps_timestamps) >= 2:
                        elapsed = self._fps_timestamps[-1] - self._fps_timestamps[0]
                        if elapsed > 0:
                            self._camera_fps = (len(self._fps_timestamps) - 1) / elapsed
                    h, w = frame.shape[:2]
                    self._resolution = (w, h)
        except Exception as exc:
            logger.exception("Unexpected error in camera capture loop.")
            self._set_status("Camera error", connected=False, error=str(exc))
        finally:
            with self._lock:
                cap = self._cap
                self._cap = None
                self._running = False
                self._connected = False
            if cap is not None:
                try:
                    cap.release()
                except Exception:
                    pass

    def get_latest_frame(self) -> tuple[int, Optional[np.ndarray]]:
        """Return (sequence_id, frame_copy_bgr) for the freshest captured frame."""
        with self._lock:
            if self._latest_frame is None:
                return self._frame_seq, None
            return self._frame_seq, self._latest_frame.copy()

    def _set_status(self, message: str, *, connected: bool, error: str) -> None:
        with self._lock:
            self._status_message = message
            self._connected = connected
            self._last_error = error

    @staticmethod
    def probe_available_cameras(max_index: int = 3) -> list[int]:
        """Return webcam indices that appear openable (use when camera is stopped)."""
        found: list[int] = []
        backend = cv2.CAP_DSHOW if sys.platform.startswith("win") else cv2.CAP_ANY
        for idx in range(max_index):
            cap = cv2.VideoCapture(idx, backend)
            try:
                if cap.isOpened():
                    ok, _ = cap.read()
                    if ok:
                        found.append(idx)
            except Exception:
                pass
            finally:
                try:
                    cap.release()
                except Exception:
                    pass
        return found

