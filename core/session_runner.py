"""Single-loop session orchestrator coordinating CameraManager and active module.

Guarantees that VisionAssist AI never runs two competing camera-processing loops
simultaneously, making switching between Phase 1 (Obstacle Detection) and future
Phase 2 (Hand Gesture Recognition) safe and seamless.
"""

from __future__ import annotations

import base64
import logging
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np

from core.base_module import AssistiveModule, ModuleRegistry
from core.camera_manager import CameraManager
from core.models import ModuleTelemetry

logger = logging.getLogger(__name__)


@dataclass
class SessionSnapshot:
    """Thread-safe snapshot consumed by the Streamlit UI fragment."""

    active_module_id: Optional[str] = None
    running: bool = False
    camera_connected: bool = False
    frame: Optional[np.ndarray] = None
    frame_jpeg_b64: str = ""
    frame_seq: int = 0
    telemetry: Optional[ModuleTelemetry] = None
    processing_fps: float = 0.0
    error_message: str = ""
    status_message: str = "System ready"


class SessionRunner:
    """Owns the single background AI-processing thread."""

    def __init__(self, camera: CameraManager, registry: ModuleRegistry) -> None:
        self.camera = camera
        self.registry = registry

        self._lifecycle_lock = threading.Lock()
        self._data_lock = threading.Lock()

        self._active_module: Optional[AssistiveModule] = None
        self._worker: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._running = False

        self._latest_frame: Optional[np.ndarray] = None
        self._latest_jpeg_b64: str = ""
        self._processed_seq: int = 0
        self._latest_telemetry: Optional[ModuleTelemetry] = None
        self._error_message: str = ""
        self._status_message: str = "System ready"
        self._fps_timestamps: deque[float] = deque(maxlen=25)
        self._processing_fps: float = 0.0

    @property
    def is_running(self) -> bool:
        with self._data_lock:
            return self._running

    @property
    def active_module(self) -> Optional[AssistiveModule]:
        with self._data_lock:
            return self._active_module

    @property
    def active_module_id(self) -> Optional[str]:
        with self._data_lock:
            return self._active_module.module_id if self._active_module else None

    def start(self, module_id: str) -> tuple[bool, str]:
        """Start camera (if stopped) and run the specified module in the single loop."""
        module = self.registry.get_module(module_id)
        if module is None:
            return False, f"Module '{module_id}' is not available."

        with self._lifecycle_lock:
            # If already running the requested module, nothing to duplicate
            if (
                self._running
                and self._active_module is not None
                and self._active_module.module_id == module_id
                and self._worker is not None
                and self._worker.is_alive()
            ):
                return True, f"{module.descriptor.display_name} is already running."

            # If another module is active, cleanly stop its loop first (camera stays alive)
            if self._active_module is not None and self._active_module.module_id != module_id:
                self._stop_worker_locked(deactivate_module=True)

            self._set_state(status="Initializing AI module...", error="")
            try:
                module.activate()
            except Exception as exc:
                msg = f"Failed to initialize {module.descriptor.display_name}: {exc}"
                logger.exception(msg)
                self._set_state(status="Model error", error=msg)
                return False, msg

            ok, cam_msg = self.camera.start()
            if not ok:
                try:
                    module.deactivate()
                except Exception:
                    pass
                self._set_state(status="Camera unavailable", error=cam_msg)
                return False, cam_msg

            with self._data_lock:
                self._active_module = module
                self._running = True
                self._error_message = ""
                self._status_message = f"{module.descriptor.display_name} active"
                self._fps_timestamps.clear()
                self._processing_fps = 0.0

            self._stop_event.clear()
            self._worker = threading.Thread(
                target=self._process_loop,
                name=f"VisionAssist-Loop-{module_id}",
                daemon=True,
            )
            self._worker.start()
            return True, f"{module.descriptor.display_name} started."

    def switch_module(self, module_id: str) -> tuple[bool, str]:
        """Switch active module safely without ever opening two camera loops."""
        if not self.is_running:
            module = self.registry.get_module(module_id)
            if module is None:
                return False, f"Module '{module_id}' is not available."
            with self._data_lock:
                self._active_module = module
            return True, f"Selected {module.descriptor.display_name}."
        return self.start(module_id)

    def stop(self) -> None:
        """Stop the processing loop, deactivate module, and release the camera."""
        with self._lifecycle_lock:
            self._stop_worker_locked(deactivate_module=True)
            self.camera.stop()
            with self._data_lock:
                self._latest_frame = None
                self._latest_jpeg_b64 = ""
                self._processed_seq = 0
                self._processing_fps = 0.0
                self._status_message = "Camera stopped"
                self._error_message = ""

    def restart_camera(self) -> tuple[bool, str]:
        """Restart camera hardware (e.g., after changing camera index/resolution)."""
        module_id = self.active_module_id
        was_running = self.is_running
        self.stop()
        if was_running and module_id:
            return self.start(module_id)
        return True, "Camera settings saved."

    def _stop_worker_locked(self, *, deactivate_module: bool) -> None:
        self._stop_event.set()
        worker = self._worker
        self._worker = None
        if worker is not None and worker.is_alive():
            worker.join(timeout=3.0)

        with self._data_lock:
            module = self._active_module
            self._running = False
            if deactivate_module:
                self._active_module = None

        if deactivate_module and module is not None:
            try:
                module.deactivate()
            except Exception as exc:
                logger.warning("Error deactivating module %s: %s", module.module_id, exc)

    def _process_loop(self) -> None:
        last_seq = -1
        try:
            while not self._stop_event.is_set():
                if not self.camera.is_running:
                    cam_err = self.camera.last_error or "Camera stream stopped."
                    self._set_state(status="Camera disconnected", error=cam_err)
                    break

                seq, frame = self.camera.get_latest_frame()
                if frame is None or seq == last_seq:
                    time.sleep(0.01)
                    continue

                last_seq = seq
                loop_start = time.monotonic()

                with self._data_lock:
                    module = self._active_module

                if module is None:
                    break

                try:
                    result = module.process_frame(frame)
                except Exception as exc:
                    logger.exception("Frame processing error in %s", module.module_id)
                    self._set_state(status="Processing error", error=str(exc))
                    time.sleep(0.1)
                    continue

                # Pre-encode compact JPEG outside the UI thread so Streamlit never hits
                # MemoryMediaFileStorage eviction races (which cause broken <img> icons).
                jpeg_b64 = ""
                try:
                    ok, encoded = cv2.imencode(
                        ".jpg",
                        result.annotated_frame,
                        [int(cv2.IMWRITE_JPEG_QUALITY), 78],
                    )
                    if ok:
                        jpeg_b64 = base64.b64encode(encoded.tobytes()).decode("ascii")
                except Exception as enc_exc:
                    logger.debug("Frame JPEG encoding failed: %s", enc_exc)

                now = time.monotonic()
                with self._data_lock:
                    self._fps_timestamps.append(now)
                    if len(self._fps_timestamps) >= 2:
                        span = self._fps_timestamps[-1] - self._fps_timestamps[0]
                        if span > 0:
                            self._processing_fps = (len(self._fps_timestamps) - 1) / span
                    result.telemetry.fps = round(self._processing_fps, 1)
                    self._latest_frame = result.annotated_frame
                    if jpeg_b64:
                        self._latest_jpeg_b64 = jpeg_b64
                    self._processed_seq += 1
                    self._latest_telemetry = result.telemetry
                    self._error_message = result.telemetry.error_message
                    if result.telemetry.status_message:
                        self._status_message = result.telemetry.status_message

                # Controlled frame-processing rate to keep CPU usage responsive on i5 laptops
                target_fps = max(1.0, float(self.camera.config.process_fps))
                min_interval = 1.0 / target_fps
                elapsed = time.monotonic() - loop_start
                sleep_for = min_interval - elapsed
                if sleep_for > 0:
                    self._stop_event.wait(timeout=sleep_for)
        finally:
            with self._data_lock:
                self._running = False

    def get_snapshot(self) -> SessionSnapshot:
        """Return an immutable snapshot for UI rendering."""
        with self._data_lock:
            return SessionSnapshot(
                active_module_id=self._active_module.module_id if self._active_module else None,
                running=self._running,
                camera_connected=self.camera.is_connected,
                frame=self._latest_frame.copy() if self._latest_frame is not None else None,
                frame_jpeg_b64=self._latest_jpeg_b64,
                frame_seq=self._processed_seq,
                telemetry=self._latest_telemetry,
                processing_fps=round(self._processing_fps, 1),
                error_message=self._error_message or self.camera.last_error,
                status_message=self._status_message,
            )

    def _set_state(self, *, status: str, error: str) -> None:
        with self._data_lock:
            self._status_message = status
            self._error_message = error

