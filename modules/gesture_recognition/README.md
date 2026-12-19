# Phase 2 Module — Hand Gesture Recognition to Text and Speech

> **Status:** Planned (Coming Soon) — Not implemented in Phase 1.

VisionAssist AI has been architected so that **Hand Gesture Recognition to Text and Speech** can be added as an independent module in Phase 2 **without rewriting** the camera manager, voice assistant, session runner, or Streamlit dashboard.

---

## Existing Reusable Components

Phase 2 will reuse these components directly:

| Component | Path | Purpose in Phase 2 |
| --- | --- | --- |
| `CameraManager` | `core/camera_manager.py` | Shared thread-safe webcam capture (single camera handle). |
| `VoiceAssistant` | `services/voice_assistant.py` | Independent offline `pyttsx3` TTS worker for speaking recognized gestures. |
| `NotificationManager` | `services/notification_manager.py` | Optional UI alert logging via `notify_text(...)`. |
| `AssistiveModule` | `core/base_module.py` | Common module contract implemented by every AI mode. |
| `ModuleRegistry` | `core/base_module.py` | Registers active modules and drives sidebar navigation. |
| `SessionRunner` | `core/session_runner.py` | Guarantees only **one** AI processing loop runs at a time. |

---

## Planned Phase 2 Architecture

```text
modules/gesture_recognition/
├── __init__.py
├── README.md
├── settings.py            # Gesture thresholds, stability frames, phrase mappings
├── landmark_tracker.py    # MediaPipe Hands wrapper (21 landmarks per hand)
├── gesture_classifier.py  # Rule-based or ML classifier mapping landmarks -> gesture label
├── phrase_mapper.py       # Gesture label -> human-readable text phrase
└── controller.py          # GestureRecognitionModule(AssistiveModule)
```

### Target Dependencies (Phase 2)

```bash
pip install mediapipe
```

*(Note: Verify MediaPipe wheel compatibility with your Python version before Phase 2; Python 3.11 or 3.12 is typically the safest choice for MediaPipe releases.)*

---

## Step-by-Step Integration Guide

### 1. Implement `GestureRecognitionModule`

Subclass `AssistiveModule` from `core/base_module.py`:

```python
from core.base_module import AssistiveModule
from core.models import ModuleDescriptor, ModuleFrameResult, ModuleTelemetry
from services.voice_assistant import VoiceAssistant


class GestureRecognitionModule(AssistiveModule):
    DESCRIPTOR = ModuleDescriptor(
        module_id="gesture_recognition",
        display_name="Gesture to Speech",
        short_label="Gesture to Speech",
        description="Hand landmark detection translating sign/hand gestures into text and speech.",
        phase="Phase 2",
        available=True,
        status_badge="ACTIVE",
        icon="✋",
    )

    def __init__(self, voice_assistant: VoiceAssistant) -> None:
        self.voice = voice_assistant
        self._paused = False
        self._history = []

    @property
    def descriptor(self) -> ModuleDescriptor:
        return self.DESCRIPTOR

    def activate(self) -> None:
        # Initialize MediaPipe Hands detector here
        self._paused = False

    def deactivate(self) -> None:
        # Close MediaPipe Hands resources here
        pass

    def process_frame(self, frame) -> ModuleFrameResult:
        # 1. Convert BGR -> RGB and detect hand landmarks via MediaPipe
        # 2. Classify gesture (e.g., "OPEN_PALM" -> "Hello", "THUMBS_UP" -> "Yes")
        # 3. Apply temporal smoothing (confirm across N consecutive frames)
        # 4. Speak using the existing VoiceAssistant:
        #    self.voice.speak(
        #        phrase,
        #        priority=70,
        #        dedup_key=f"gesture:{gesture_id}",
        #        source_module="gesture_recognition",
        #    )
        # 5. Draw landmarks and recognized text onto annotated_frame
        # 6. Return ModuleFrameResult(annotated_frame=..., telemetry=...)
        ...

    def pause(self) -> None:
        self._paused = True

    def resume(self) -> None:
        self._paused = False

    @property
    def is_paused(self) -> bool:
        return self._paused

    def get_history(self):
        return list(self._history)

    def clear_history(self) -> None:
        self._history.clear()
```

### 2. Replace the Placeholder Registration in `app.py`

In `app.py`, replace:

```python
registry.register_placeholder(GESTURE_RECOGNITION_PLACEHOLDER)
```

with:

```python
from modules.gesture_recognition import GestureRecognitionModule

gesture_module = GestureRecognitionModule(voice_assistant=voice_assistant)
registry.register_module(gesture_module)
```

### 3. Add a Mode View (Optional Customization)

Because `SessionRunner.switch_module("gesture_recognition")` automatically:
1. Stops the `ObstacleDetectionModule` worker loop,
2. Calls `obstacle_module.deactivate()`,
3. Calls `gesture_module.activate()`,
4. Reuses the **same** `CameraManager` handle in a **single** worker thread,

no two camera-processing loops can ever run simultaneously.

You only need to replace the "Coming Soon" view in `ui/dashboard.py` with a live Gesture-to-Speech view displaying the recognized text transcript, confidence, hand status, and shared `VoiceAssistant` panel.

---

## Gesture-to-Text Design Notes

- Apply **temporal confirmation** (e.g., gesture held for 0.6s–1.0s) before speaking to avoid accidental triggers.
- Include a **gesture-specific cooldown** via `VoiceAssistant.speak(..., dedup_key=...)`.
- Consider supporting a **sentence buffer** so sequential gestures can be combined before speaking aloud.

