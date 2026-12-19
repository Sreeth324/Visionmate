"""Browser-based live camera & snapshot views for public website deployment.

Allows anyone opening the deployed VisionAssist AI URL from a laptop or phone to:
- Stream their own webcam live via WebRTC, or use Snapshot Mode behind strict firewalls.
- Run real YOLO11n detection + LEFT / CENTRE / RIGHT analysis + proximity approximation.
- Hear spoken obstacle warnings directly through their browser's Web Speech API.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Optional

import cv2
import numpy as np
import streamlit as st

from core.detection_engine import DetectionEngine
from core.event_manager import EventManager
from core.models import ModuleTelemetry, PositionZone
from core.position_analyzer import PositionAnalyzer
from core.proximity_analyzer import ProximityAnalyzer
from modules.obstacle_detection import ObstacleDetectionModule, ObstacleDetectionSettings
from services.browser_speech import speak_in_browser
from services.notification_manager import NotificationManager
from services.voice_assistant import VoiceAssistant
from ui.components import (
    render_active_objects_grid,
    render_history_list,
    render_html,
    render_latest_detection_card,
    render_live_frame,
    render_metric_card,
    render_safety_disclaimer,
    render_voice_status_box,
    render_zone_distribution,
)


@dataclass
class _WebRTCState:
    """Thread-safe shared state between WebRTC video callback and Streamlit UI."""

    lock: threading.Lock = field(default_factory=threading.Lock)
    telemetry: Optional[ModuleTelemetry] = None
    last_processed_at: float = 0.0
    last_annotated: Optional[np.ndarray] = None
    fps_timestamps: deque[float] = field(default_factory=lambda: deque(maxlen=20))
    fps: float = 0.0
    last_event_id: str = ""
    last_event_message: str = ""


def _get_session_cloud_module(shared_engine: DetectionEngine) -> tuple[ObstacleDetectionModule, VoiceAssistant, _WebRTCState]:
    """Create one lightweight per-visitor module sharing the single cached YOLO model."""
    if "_va_cloud_bundle" not in st.session_state:
        from config.settings import EventConfig, ProximityConfig, VoiceConfig

        voice = VoiceAssistant(VoiceConfig(enabled=True), enable_local_tts=False)
        notifications = NotificationManager(voice_assistant=voice)
        module = ObstacleDetectionModule(
            detection_engine=shared_engine,
            position_analyzer=PositionAnalyzer(),
            proximity_analyzer=ProximityAnalyzer(config=ProximityConfig()),
            event_manager=EventManager(config=EventConfig(confirm_frames=2)),
            notification_manager=notifications,
            settings=ObstacleDetectionSettings(),
        )
        state = _WebRTCState()
        st.session_state["_va_cloud_bundle"] = (module, voice, state)
    return st.session_state["_va_cloud_bundle"]


def _render_cloud_voice_controls(voice: VoiceAssistant, key_prefix: str) -> None:
    with st.expander("Voice & Detection Settings", expanded=False):
        c1, c2, c3, c4 = st.columns([1.05, 1.15, 1.15, 1.15])
        with c1:
            enabled = st.toggle(
                "Enable Browser Voice",
                value=voice.enabled,
                key=f"{key_prefix}_cv_enable",
            )
            if enabled != voice.enabled:
                voice.update_config(enabled=enabled)
            if st.button("Test Voice", key=f"{key_prefix}_cv_test", use_container_width=True):
                speak_in_browser(
                    "VisionAssist AI browser voice is ready.",
                    rate_wpm=int(voice.config.rate),
                    volume=float(voice.config.volume),
                    event_id=f"test_{time.monotonic_ns()}",
                )
        with c2:
            rate = st.slider(
                "Speech Speed (WPM)",
                110,
                240,
                int(voice.config.rate),
                step=5,
                key=f"{key_prefix}_cv_rate",
            )
            if rate != voice.config.rate:
                voice.update_config(rate=rate)
        with c3:
            volume = st.slider(
                "Speech Volume",
                0.1,
                1.0,
                float(voice.config.volume),
                step=0.05,
                key=f"{key_prefix}_cv_vol",
            )
            if abs(volume - voice.config.volume) > 0.001:
                voice.update_config(volume=volume)
        with c4:
            st.caption("Confidence threshold can be adjusted below or in Settings.")


def _render_telemetry_sidebar(
    module: ObstacleDetectionModule,
    voice: VoiceAssistant,
    telemetry: Optional[ModuleTelemetry],
    fps: float,
) -> None:
    zone_counts = (
        telemetry.zone_counts
        if telemetry is not None
        else {
            PositionZone.LEFT.value: 0,
            PositionZone.CENTRE.value: 0,
            PositionZone.RIGHT.value: 0,
        }
    )
    total_objects = telemetry.total_objects if telemetry is not None else 0
    inference_ms = telemetry.inference_ms if telemetry is not None else 0.0
    latest_det = telemetry.latest_detection if telemetry is not None else None

    render_html('<div class="va-panel-title">Detection Information</div>')
    m1, m2 = st.columns(2)
    with m1:
        render_metric_card("Total Detected", str(total_objects), "Current frame")
    with m2:
        fps_sub = f"{inference_ms:.0f} ms / frame" if inference_ms > 0 else "CPU inference"
        render_metric_card("Approx. FPS", f"{fps:.1f}", fps_sub)

    render_zone_distribution(zone_counts)
    render_latest_detection_card(latest_det)

    last_time = (
        voice.last_announcement_time.strftime("%H:%M:%S")
        if voice.last_announcement_time
        else ""
    )
    render_voice_status_box(
        enabled=voice.enabled,
        available=True,
        speaking=False,
        last_announcement=voice.last_announcement,
        last_time_str=last_time,
        error="",
    )


def render_cloud_obstacle_view(shared_engine: DetectionEngine, *, key_prefix: str = "cloud") -> None:
    """Render browser-ready Obstacle Detection supporting WebRTC live video & snapshots."""
    module, voice, state = _get_session_cloud_module(shared_engine)

    # Ensure YOLO weights are ready once
    try:
        shared_engine.load_model()
    except Exception as exc:
        st.error(f"Could not load YOLO11n model: {exc}")
        return

    render_html(
        '<div class="va-panel-title">Browser Camera &amp; Obstacle Detection (Web Mode)</div>'
    )

    mode_col, conf_col, pause_col, clear_col = st.columns(
        [1.65, 1.35, 0.9, 0.9], vertical_alignment="center"
    )
    with mode_col:
        cam_mode = st.radio(
            "Camera mode",
            options=["Live Stream (WebRTC)", "Snapshot Mode (Photo)"],
            horizontal=True,
            key=f"{key_prefix}_cam_mode",
            label_visibility="collapsed",
        )
    with conf_col:
        conf = st.slider(
            "Confidence threshold",
            0.15,
            0.85,
            float(shared_engine.config.confidence_threshold),
            step=0.05,
            key=f"{key_prefix}_conf",
        )
        if abs(conf - shared_engine.config.confidence_threshold) > 0.001:
            shared_engine.update_config(confidence_threshold=conf)
    with pause_col:
        pause_label = "Resume" if module.is_paused else "Pause"
        if st.button(pause_label, key=f"{key_prefix}_pause", use_container_width=True):
            if module.is_paused:
                module.resume()
            else:
                module.pause()
            st.rerun()
    with clear_col:
        if st.button("Clear Log", key=f"{key_prefix}_clear", use_container_width=True):
            module.clear_history()
            with state.lock:
                state.last_event_id = ""
                state.last_event_message = ""
            st.rerun()

    if cam_mode == "Live Stream (WebRTC)":
        _render_webrtc_mode(module, voice, state, key_prefix=key_prefix)
    else:
        _render_snapshot_mode(module, voice, key_prefix=key_prefix)

    _render_cloud_voice_controls(voice, key_prefix=key_prefix)


def _render_webrtc_mode(
    module: ObstacleDetectionModule,
    voice: VoiceAssistant,
    state: _WebRTCState,
    *,
    key_prefix: str,
) -> None:
    try:
        import av
        from streamlit_webrtc import RTCConfiguration, WebRtcMode, webrtc_streamer
    except ImportError:
        st.warning(
            "Live WebRTC streaming requires `streamlit-webrtc` and `av`. "
            "Switch to **Snapshot Mode (Photo)** above to use your camera immediately."
        )
        return

    rtc_config = RTCConfiguration(
        {
            "iceServers": [
                {"urls": ["stun:stun.l.google.com:19302"]},
                {"urls": ["stun:stun1.l.google.com:19302"]},
            ]
        }
    )

    def _video_frame_callback(frame: "av.VideoFrame") -> "av.VideoFrame":
        img_bgr = frame.to_ndarray(format="bgr24")
        now = time.monotonic()

        # Gentle throttling for smooth CPU performance on cloud free tier
        with state.lock:
            since_last = now - state.last_processed_at
            prev_img = state.last_annotated

        if since_last < 0.22 and prev_img is not None:
            return av.VideoFrame.from_ndarray(prev_img, format="bgr24")

        result = module.process_frame(img_bgr)

        with state.lock:
            state.last_processed_at = now
            state.last_annotated = result.annotated_frame
            state.telemetry = result.telemetry
            state.fps_timestamps.append(now)
            if len(state.fps_timestamps) >= 2:
                span = state.fps_timestamps[-1] - state.fps_timestamps[0]
                if span > 0:
                    state.fps = (len(state.fps_timestamps) - 1) / span
            if result.telemetry.new_events:
                top = result.telemetry.new_events[0]
                if top.message:
                    state.last_event_id = top.event_id
                    state.last_event_message = top.message

        return av.VideoFrame.from_ndarray(result.annotated_frame, format="bgr24")

    main_col, info_col = st.columns([1.85, 1.05], gap="large")
    with main_col:
        ctx_webrtc = webrtc_streamer(
            key=f"va_webrtc_{key_prefix}",
            mode=WebRtcMode.SENDRECV,
            rtc_configuration=rtc_config,
            media_stream_constraints={"video": True, "audio": False},
            video_frame_callback=_video_frame_callback,
            async_processing=True,
        )
        st.caption(
            "Click **START** above and allow camera access in your browser. "
            "If video does not connect on a restricted Wi-Fi network, switch to **Snapshot Mode (Photo)**."
        )
        render_safety_disclaimer()

    refresh_interval = 0.8 if ctx_webrtc.state.playing else None

    @st.fragment(run_every=refresh_interval)
    def _cloud_telemetry_fragment() -> None:
        with state.lock:
            tel = state.telemetry
            fps = state.fps
            ev_id = state.last_event_id
            ev_msg = state.last_event_message

        with info_col:
            _render_telemetry_sidebar(module, voice, tel, fps)

        if voice.enabled and ev_id and ev_msg:
            speak_in_browser(
                ev_msg,
                rate_wpm=int(voice.config.rate),
                volume=float(voice.config.volume),
                event_id=ev_id,
            )

        st.markdown("---")
        h_col, a_col = st.columns([1.25, 1.0], gap="large")
        with h_col:
            render_html('<div class="va-panel-title">Recent Detection History (Confirmed)</div>')
            render_history_list(module.get_history(), max_items=10)
        with a_col:
            render_html('<div class="va-panel-title">Currently Visible Objects</div>')
            render_active_objects_grid(tel.objects if tel else [])

    _cloud_telemetry_fragment()


def _render_snapshot_mode(
    module: ObstacleDetectionModule,
    voice: VoiceAssistant,
    *,
    key_prefix: str,
) -> None:
    import base64

    main_col, info_col = st.columns([1.85, 1.05], gap="large")
    telemetry: Optional[ModuleTelemetry] = None
    fps = 0.0

    with main_col:
        photo = st.camera_input(
            "Take a photo to detect objects around you",
            key=f"{key_prefix}_snapshot_input",
        )
        if photo is not None:
            raw_bytes = np.frombuffer(photo.getvalue(), dtype=np.uint8)
            frame_bgr = cv2.imdecode(raw_bytes, cv2.IMREAD_COLOR)
            if frame_bgr is not None:
                # Run immediate single-frame analysis without waiting for multi-frame confirmation
                prev_confirm = module.events.config.confirm_frames
                module.events.config.confirm_frames = 1
                try:
                    t0 = time.perf_counter()
                    result = module.process_frame(frame_bgr)
                    elapsed = max(0.001, time.perf_counter() - t0)
                finally:
                    module.events.config.confirm_frames = prev_confirm

                telemetry = result.telemetry
                fps = round(1.0 / elapsed, 1)

                ok, enc = cv2.imencode(
                    ".jpg", result.annotated_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 82]
                )
                if ok:
                    render_live_frame(base64.b64encode(enc.tobytes()).decode("ascii"))

                if voice.enabled and result.telemetry.new_events:
                    top = result.telemetry.new_events[0]
                    if top.message:
                        speak_in_browser(
                            top.message,
                            rate_wpm=int(voice.config.rate),
                            volume=float(voice.config.volume),
                            event_id=top.event_id,
                        )
            else:
                st.error("Could not decode the captured image. Please try again.")
        render_safety_disclaimer()

    with info_col:
        _render_telemetry_sidebar(module, voice, telemetry, fps)

    st.markdown("---")
    h_col, a_col = st.columns([1.25, 1.0], gap="large")
    with h_col:
        render_html('<div class="va-panel-title">Recent Detection History</div>')
        render_history_list(module.get_history(), max_items=10)
    with a_col:
        render_html('<div class="va-panel-title">Detected Objects in Photo</div>')
        render_active_objects_grid(telemetry.objects if telemetry else [])
