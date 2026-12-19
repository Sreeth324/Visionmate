"""Lightweight CPU-friendly Ultralytics YOLO object detection engine."""

from __future__ import annotations

import logging
import shutil
import threading
import time
from pathlib import Path
from typing import Optional

import numpy as np

from config.settings import MODELS_DIR, DetectionConfig
from core.models import RawDetection

logger = logging.getLogger(__name__)
_UNSET = object()


class DetectionEngineError(RuntimeError):
    """Raised when the YOLO model cannot be loaded or executed."""


class DetectionEngine:
    """Wraps a pretrained Ultralytics YOLO nano model for real-time CPU inference."""

    def __init__(self, config: Optional[DetectionConfig] = None) -> None:
        self.config = config or DetectionConfig()
        self._lock = threading.Lock()
        self._model = None
        self._class_names: dict[int, str] = {}
        self._last_inference_ms: float = 0.0
        self._loaded_model_path: Optional[Path] = None
        self._last_error: str = ""

    @property
    def is_loaded(self) -> bool:
        with self._lock:
            return self._model is not None

    @property
    def last_inference_ms(self) -> float:
        with self._lock:
            return round(self._last_inference_ms, 1)

    @property
    def last_error(self) -> str:
        with self._lock:
            return self._last_error

    @property
    def class_names(self) -> dict[int, str]:
        with self._lock:
            return dict(self._class_names)

    @property
    def model_path(self) -> Path:
        return Path(self.config.model_path)

    def load_model(self, force_reload: bool = False) -> None:
        """Load the pretrained YOLO weights, downloading automatically if missing."""
        with self._lock:
            if self._model is not None and not force_reload:
                return

        try:
            from ultralytics import YOLO
        except ImportError as exc:
            msg = (
                "Ultralytics is not installed. Run `pip install ultralytics` "
                "inside your VisionAssist virtual environment."
            )
            with self._lock:
                self._last_error = msg
            raise DetectionEngineError(msg) from exc

        target_path = Path(self.config.model_path)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        model_name = self.config.model_name or target_path.name

        try:
            if target_path.exists():
                logger.info("Loading YOLO weights from %s", target_path)
                model = YOLO(str(target_path))
            else:
                logger.info(
                    "Model weights not found at %s. Downloading '%s' automatically...",
                    target_path,
                    model_name,
                )
                # Passing the target path lets Ultralytics download directly into models/
                # when supported; fallback handles downloads landing in cwd.
                model = YOLO(str(target_path))
                if not target_path.exists():
                    cwd_candidate = Path.cwd() / model_name
                    if cwd_candidate.exists():
                        shutil.move(str(cwd_candidate), str(target_path))
                        model = YOLO(str(target_path))
                    else:
                        # Also check MODELS_DIR by model_name
                        alt = MODELS_DIR / model_name
                        if alt.exists() and alt != target_path:
                            model = YOLO(str(alt))

            names = model.names
            if isinstance(names, list):
                class_map = {idx: str(name) for idx, name in enumerate(names)}
            else:
                class_map = {int(k): str(v) for k, v in dict(names).items()}

            # Lightweight CPU warm-up so the first live frame is responsive
            try:
                dummy = np.zeros((self.config.imgsz, self.config.imgsz, 3), dtype=np.uint8)
                model.predict(
                    source=dummy,
                    conf=self.config.confidence_threshold,
                    imgsz=self.config.imgsz,
                    device=self.config.device,
                    verbose=False,
                )
            except Exception as warmup_exc:
                logger.debug("Model warm-up skipped: %s", warmup_exc)

            with self._lock:
                self._model = model
                self._class_names = class_map
                self._loaded_model_path = target_path
                self._last_error = ""
            logger.info("YOLO model loaded successfully (%d classes).", len(class_map))
        except Exception as exc:
            msg = (
                f"Failed to load or download YOLO model '{model_name}': {exc}. "
                "Verify internet access for first-time download or place "
                f"'{model_name}' in '{MODELS_DIR}'."
            )
            with self._lock:
                self._model = None
                self._last_error = msg
            raise DetectionEngineError(msg) from exc

    def detect(self, frame: np.ndarray) -> list[RawDetection]:
        """Run object detection on a single BGR numpy image."""
        if frame is None or frame.size == 0:
            return []

        if not self.is_loaded:
            self.load_model()

        with self._lock:
            model = self._model
            conf = float(self.config.confidence_threshold)
            iou = float(self.config.iou_threshold)
            imgsz = int(self.config.imgsz)
            device = str(self.config.device)
            max_det = int(self.config.max_detections)
            allowed = (
                {c.lower() for c in self.config.enabled_classes}
                if self.config.enabled_classes
                else None
            )
            names = dict(self._class_names)

        if model is None:
            return []

        t0 = time.perf_counter()
        try:
            results = model.predict(
                source=frame,
                conf=conf,
                iou=iou,
                imgsz=imgsz,
                device=device,
                max_det=max_det,
                verbose=False,
            )
        except Exception as exc:
            msg = f"YOLO inference error: {exc}"
            with self._lock:
                self._last_error = msg
            logger.warning(msg)
            return []

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        with self._lock:
            self._last_inference_ms = elapsed_ms

        detections: list[RawDetection] = []
        if not results:
            return detections

        boxes = results[0].boxes
        if boxes is None or len(boxes) == 0:
            return detections

        xyxy_arr = boxes.xyxy.cpu().numpy()
        conf_arr = boxes.conf.cpu().numpy()
        cls_arr = boxes.cls.cpu().numpy()

        for xyxy, score, cls_idx_raw in zip(xyxy_arr, conf_arr, cls_arr):
            cls_id = int(cls_idx_raw)
            label = names.get(cls_id, f"object_{cls_id}")
            if allowed is not None and label.lower() not in allowed:
                continue
            x1, y1, x2, y2 = (float(xyxy[0]), float(xyxy[1]), float(xyxy[2]), float(xyxy[3]))
            detections.append(
                RawDetection(
                    class_id=cls_id,
                    label=label,
                    confidence=round(float(score), 3),
                    bbox=(x1, y1, x2, y2),
                )
            )
        return detections

    def update_config(
        self,
        *,
        confidence_threshold: Optional[float] = None,
        iou_threshold: Optional[float] = None,
        imgsz: Optional[int] = None,
        enabled_classes: object = _UNSET,
    ) -> None:
        """Thread-safe runtime update of inference parameters."""
        with self._lock:
            if confidence_threshold is not None:
                self.config.confidence_threshold = max(0.05, min(0.95, float(confidence_threshold)))
            if iou_threshold is not None:
                self.config.iou_threshold = max(0.10, min(0.90, float(iou_threshold)))
            if imgsz is not None:
                self.config.imgsz = int(imgsz)
            if enabled_classes is not _UNSET:
                if enabled_classes:
                    self.config.enabled_classes = list(enabled_classes)  # type: ignore[arg-type]
                else:
                    self.config.enabled_classes = None

    def unload(self) -> None:
        """Release model reference to free memory."""
        with self._lock:
            self._model = None
