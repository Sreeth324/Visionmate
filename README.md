# VISIONASSIST AI

**Tagline:** *See Beyond Limitations.*

**Phase 1 — Real-Time AI Obstacle Detection for Visually Impaired Individuals**

VisionAssist AI is a modular, locally hosted assistive technology application built with Python, Streamlit, OpenCV, Ultralytics YOLO11n, and offline `pyttsx3` text-to-speech. It uses your Windows laptop webcam as a simulated outward-facing smart-glasses camera to detect everyday objects, classify their horizontal position (`LEFT | CENTRE | RIGHT`), approximate relative visual proximity, and deliver calm, non-repetitive spoken alerts.

---

## Features (Phase 1)

- **Real-time CPU object detection** powered by **Ultralytics YOLO11n** (automatic weight download into `models/yolo11n.pt`).
- **Spatial zone classification**: divides the frame into `LEFT | CENTRE | RIGHT` using each object's bounding-box centre.
- **Experimental visual proximity estimation**: categorizes objects as *Relatively far*, *Medium proximity*, or *Visually close* based on bounding-box geometry (clearly labeled as a visual approximation, not physical distance). Pluggable `BaseDepthEstimator` interface allows future monocular depth model integration without modifying the detector.
- **Intelligent offline Voice Assistant (`pyttsx3`)**:
  - Dedicated background thread (non-blocking UI and video pipeline, Windows COM-safe).
  - Temporal confirmation (objects must appear across multiple frames before speaking).
  - Global speech cooldown, per-object duplicate suppression, and priority/escalation handling.
  - Configurable speech speed, volume, voice selection, and mute toggle.
- **Accessible Dark Dashboard (Streamlit)**:
  - High-contrast dark charcoal theme with cyan accents and clear typography.
  - Start / Stop Camera and Pause / Resume Detection controls.
  - Live detection count, LEFT / CENTRE / RIGHT distribution, latest detection, approx. FPS, voice panel, and chronological confirmed detection history.
  - Multi-section sidebar: *Dashboard*, *Obstacle Detection (Active)*, *Gesture to Speech (Coming Soon)*, *Settings*, *About VisionAssist*.
- **Phase 2 Ready Architecture**:
  - Reusable `CameraManager` and independent `VoiceAssistant`.
  - Abstract `AssistiveModule` contract and `ModuleRegistry`.
  - `SessionRunner` prevents running two competing camera loops at the same time.

---

## Project Structure

```text
VisionAssist/
├── app.py                              # Streamlit entry point & singleton service wiring
├── config/
│   └── settings.py                     # Centralized settings (camera, YOLO, proximity, events, voice)
├── core/
│   ├── models.py                       # Shared dataclasses & enums
│   ├── base_module.py                  # AssistiveModule interface & ModuleRegistry
│   ├── camera_manager.py               # Reusable thread-safe OpenCV webcam capture
│   ├── detection_engine.py             # CPU-friendly Ultralytics YOLO11n wrapper
│   ├── position_analyzer.py            # LEFT / CENTRE / RIGHT analyzer
│   ├── proximity_analyzer.py           # Experimental proximity heuristic + BaseDepthEstimator ABC
│   ├── event_manager.py                # Temporal confirmation & detection history
│   └── session_runner.py               # Single-loop orchestrator for safe module switching
├── services/
│   ├── voice_assistant.py              # Independent offline pyttsx3 TTS worker
│   └── notification_manager.py         # Converts confirmed events into spoken alerts & UI notices
├── modules/
│   ├── obstacle_detection/
│   │   ├── settings.py                 # COCO priorities & friendly display labels
│   │   └── controller.py               # ObstacleDetectionModule(AssistiveModule)
│   └── gesture_recognition/
│       └── README.md                   # Complete Phase 2 integration guide
├── ui/
│   ├── styles.py                       # Accessible dark charcoal + cyan CSS theme
│   ├── components.py                   # Reusable UI cards, badges, header, history widgets
│   └── dashboard.py                    # Navigation & views
├── models/                             # Stores yolo11n.pt (auto-downloaded)
├── tests/
│   └── test_visionassist.py              # Automated unit & integration tests
├── requirements.txt
└── README.md
```

---

## Installation (Windows)

### 1. Create and Activate a Virtual Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. Install CPU-Friendly PyTorch First (Recommended for Intel i5 / No GPU)

```powershell
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
```

### 3. Install Remaining Dependencies

```powershell
pip install -r requirements.txt
```

---

## Pretrained Model Weights (`yolo11n.pt`)

When you click **Start Camera** for the first time, `DetectionEngine` automatically downloads `yolo11n.pt` into `models/yolo11n.pt`.

If you prefer to download the weights manually (or for offline use), run:

```powershell
python -c "from ultralytics import YOLO; YOLO('models/yolo11n.pt')"
```

You can switch to another compatible Ultralytics nano model (e.g., `yolov8n.pt`) by updating `DEFAULT_MODEL_NAME` in `config/settings.py`.

---

## Running VisionAssist AI

```powershell
streamlit run app.py
```

The dashboard opens locally in your browser (typically `http://localhost:8501`).

1. Click **Start Camera** on the Dashboard or Obstacle Detection view.
2. Adjust **Confidence Threshold**, **Speech Speed**, **Volume**, or **Mirror Webcam Feed** (under *Settings → Camera* if testing with a front-facing laptop camera).
3. Use **Pause Detection** to temporarily pause AI inference while keeping live video active.
4. Click **Stop Camera** to cleanly release the webcam hardware handle.

---

## Running Tests

```powershell
python -m pytest tests/test_visionassist.py -v
```

*(or with standard unittest: `python -m unittest discover -s tests -v`)*

---

## Supported Objects & Limitations

VisionAssist AI initially supports the pretrained COCO dataset classes detected by YOLO11n, including **person, bicycle, car, motorcycle, bus, truck, chair, sofa (couch), dining table, bench, suitcase, backpack, potted plant, dog, cat**, and others.

**Important Safety Limitations:**
- Pretrained COCO models **do not** reliably detect stairs, holes, drop-offs, curbs, glass doors, or hanging obstacles.
- Proximity categories (*Relatively far*, *Medium proximity*, *Visually close*) are **visual approximations** computed from 2D bounding-box geometry, **not** physical distance measurements.
- This prototype **cannot** guarantee whether a path is safe or collision-free and should not replace established mobility aids.

---

## Adding Phase 2: Hand Gesture Recognition to Text and Speech

Phase 2 is intentionally not implemented yet, but the codebase is prepared for it:
- `CameraManager` is shared across modules.
- `VoiceAssistant` is completely independent of object detection.
- `AssistiveModule` defines the standard contract (`activate`, `deactivate`, `process_frame`, `pause`, `resume`, `get_history`, `clear_history`).
- `SessionRunner` enforces **one** active camera-processing loop at a time.

Read [`modules/gesture_recognition/README.md`](modules/gesture_recognition/README.md) for the exact step-by-step Phase 2 integration blueprint using **MediaPipe Hands**.

