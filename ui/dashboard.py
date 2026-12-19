"""Main Streamlit dashboard layout, navigation, and views for VisionAssist AI."""

from __future__ import annotations

from dataclasses import dataclass

import streamlit as st

from config.settings import AppSettings
from core.base_module import ModuleRegistry
from core.camera_manager import CameraManager
from core.detection_engine import DetectionEngine
from core.models import PositionZone
from core.session_runner import SessionRunner
from modules.obstacle_detection.controller import ObstacleDetectionModule
from modules.obstacle_detection.settings import HIGHLIGHTED_OBSTACLE_CLASSES
from services.notification_manager import NotificationManager
from services.voice_assistant import VoiceAssistant
from ui.components import (
    render_active_objects_grid,
    render_camera_placeholder,
    render_header,
    render_history_list,
    render_html,
    render_latest_detection_card,
    render_live_frame,
    render_metric_card,
    render_safety_disclaimer,
    render_voice_status_box,
    render_zone_distribution,
)
from ui.styles import VISIONASSIST_CSS

NAV_DASHBOARD = "Dashboard"
NAV_OBSTACLE = "Obstacle Detection  •  Active"
NAV_GESTURE = "Gesture to Speech  •  Coming Soon"
NAV_SETTINGS = "Settings"
NAV_ABOUT = "About VisionAssist"

NAV_ITEMS = [
    NAV_DASHBOARD,
    NAV_OBSTACLE,
    NAV_GESTURE,
    NAV_SETTINGS,
    NAV_ABOUT,
]


@dataclass
class AppContext:
    """Singleton container shared across Streamlit reruns (never recreated per tick)."""

    settings: AppSettings
    camera: CameraManager
    detection_engine: DetectionEngine
    voice: VoiceAssistant
    notifications: NotificationManager
    obstacle_module: ObstacleDetectionModule
    registry: ModuleRegistry
    session: SessionRunner
    cloud_mode: bool = False


def _render_sidebar(ctx: AppContext) -> str:
    with st.sidebar:
        render_html(
            f"""
            <div class="va-sidebar-brand">
            <div class="va-sidebar-title">{ctx.settings.app_name}</div>
            <div class="va-sidebar-tagline">{ctx.settings.tagline}</div>
            </div>
            """
        )

        st.markdown("##### Navigation")
        selected = st.radio(
            "Navigate VisionAssist AI",
            options=NAV_ITEMS,
            index=0,
            label_visibility="collapsed",
            key="va_nav_selection",
        )

        st.markdown("---")
        st.markdown("##### Registered Modules")
        for desc in ctx.registry.list_descriptors():
            if desc.available:
                st.markdown(
                    f"**{desc.short_label}** &nbsp; "
                    f'<span class="va-badge va-badge-zone">{desc.status_badge}</span>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    f'<span style="color:#646d77;">{desc.short_label}</span> &nbsp; '
                    f'<span class="va-badge va-badge-soon">{desc.status_badge}</span>',
                    unsafe_allow_html=True,
                )

        st.markdown("---")
        st.markdown("##### Quick Status")
        if ctx.cloud_mode:
            st.caption("Mode: **Public Web (Browser)**")
            st.caption("Camera: **Visitor Browser (WebRTC / Photo)**")
            st.caption("Voice Output: **Browser Web Speech**")
        else:
            cam_state = "Connected" if ctx.camera.is_connected else "Disconnected"
            det_state = (
                "Paused"
                if ctx.obstacle_module.is_paused
                else ("Running" if ctx.session.is_running else "Stopped")
            )
            voice_state = "Enabled" if ctx.voice.enabled else "Muted"
            st.caption(f"Camera: **{cam_state}**")
            st.caption(f"Detection: **{det_state}**")
            st.caption(f"Voice Output: **{voice_state}**")
        st.caption(f"Model: `{ctx.settings.detection.model_name}` ({ctx.settings.detection.device.upper()})")

        return selected


def _render_camera_controls(ctx: AppContext, key_prefix: str) -> None:
    running = ctx.session.is_running
    paused = ctx.obstacle_module.is_paused

    c1, c2, c3, c4 = st.columns([1.2, 1.2, 1.2, 1.0])
    with c1:
        if st.button(
            "Start Camera",
            key=f"{key_prefix}_start",
            type="primary",
            disabled=running,
            use_container_width=True,
        ):
            with st.spinner("Starting webcam and loading YOLO11n model..."):
                ok, msg = ctx.session.start("obstacle_detection")
            if ok:
                st.session_state["va_flash"] = ("success", msg)
            else:
                st.session_state["va_flash"] = ("error", msg)
            st.rerun()

    with c2:
        if st.button(
            "Stop Camera",
            key=f"{key_prefix}_stop",
            disabled=not running,
            use_container_width=True,
        ):
            ctx.session.stop()
            st.session_state["va_flash"] = ("info", "Camera stopped and released.")
            st.rerun()

    with c3:
        pause_label = "Resume Detection" if paused else "Pause Detection"
        if st.button(
            pause_label,
            key=f"{key_prefix}_pause",
            disabled=not running,
            use_container_width=True,
        ):
            if paused:
                ctx.obstacle_module.resume()
            else:
                ctx.obstacle_module.pause()
            st.rerun()

    with c4:
        if st.button(
            "Clear History",
            key=f"{key_prefix}_clear",
            use_container_width=True,
        ):
            ctx.obstacle_module.clear_history()
            st.rerun()


def _show_flash_message() -> None:
    flash = st.session_state.pop("va_flash", None)
    if not flash:
        return
    level, message = flash
    if level == "success":
        st.success(message)
    elif level == "error":
        st.error(message)
    elif level == "warning":
        st.warning(message)
    else:
        st.info(message)


def _render_dashboard_view(ctx: AppContext) -> None:
    _show_flash_message()

    render_html('<div class="va-panel-title">Live Camera &amp; Obstacle Detection Controls</div>')
    _render_camera_controls(ctx, key_prefix="dash")

    refresh_interval = 0.3 if ctx.session.is_running else None

    @st.fragment(run_every=refresh_interval)
    def _live_dashboard_fragment() -> None:
        snap = ctx.session.get_snapshot()
        telemetry = snap.telemetry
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
        latest_det = telemetry.latest_detection if telemetry is not None else None
        inference_ms = telemetry.inference_ms if telemetry is not None else 0.0

        main_col, info_col = st.columns([1.85, 1.05], gap="large")

        with main_col:
            if snap.error_message:
                st.error(snap.error_message)

            if snap.running:
                render_live_frame(snap.frame_jpeg_b64)
            else:
                render_camera_placeholder(
                    "Webcam Feed Inactive",
                    "Click 'Start Camera' above to activate the webcam, run real-time YOLO11n "
                    "obstacle detection, and enable spoken LEFT / CENTRE / RIGHT warnings.",
                )
            render_safety_disclaimer()

        with info_col:
            st.markdown('<div class="va-panel-title">Detection Information</div>', unsafe_allow_html=True)
            m1, m2 = st.columns(2)
            with m1:
                render_metric_card("Total Detected", str(total_objects), "Current frame")
            with m2:
                fps_sub = f"{inference_ms:.0f} ms / frame" if inference_ms > 0 else "CPU inference"
                render_metric_card("Approx. FPS", f"{snap.processing_fps:.1f}", fps_sub)

            render_zone_distribution(zone_counts)
            render_latest_detection_card(latest_det)

            last_time = (
                ctx.voice.last_announcement_time.strftime("%H:%M:%S")
                if ctx.voice.last_announcement_time
                else ""
            )
            render_voice_status_box(
                enabled=ctx.voice.enabled,
                available=ctx.voice.is_available,
                speaking=ctx.voice.is_speaking,
                last_announcement=ctx.voice.last_announcement,
                last_time_str=last_time,
                error=ctx.voice.last_error,
            )

        st.markdown("---")
        hist_col, active_col = st.columns([1.25, 1.0], gap="large")
        with hist_col:
            st.markdown('<div class="va-panel-title">Recent Detection History (Confirmed)</div>', unsafe_allow_html=True)
            render_history_list(ctx.obstacle_module.get_history(), max_items=10)
        with active_col:
            st.markdown('<div class="va-panel-title">Currently Visible Objects</div>', unsafe_allow_html=True)
            objs = telemetry.objects if telemetry is not None else []
            render_active_objects_grid(objs)

    _live_dashboard_fragment()

    # Inline speech controls below live fragment so sliders don't flicker every 250ms
    with st.expander("Quick Voice & Detection Controls", expanded=False):
        v1, v2, v3, v4 = st.columns([1.0, 1.2, 1.2, 1.2])
        with v1:
            voice_on = st.toggle(
                "Enable Voice Output",
                value=ctx.voice.enabled,
                key="dash_voice_enabled",
            )
            if voice_on != ctx.voice.enabled:
                ctx.voice.update_config(enabled=voice_on)
            if st.button("Test Voice", key="dash_voice_test", use_container_width=True):
                ctx.voice.test_speak()
        with v2:
            rate = st.slider(
                "Speech Speed (WPM)",
                min_value=110,
                max_value=240,
                value=int(ctx.voice.config.rate),
                step=5,
                key="dash_voice_rate",
            )
            if rate != ctx.voice.config.rate:
                ctx.voice.update_config(rate=rate)
        with v3:
            volume = st.slider(
                "Speech Volume",
                min_value=0.1,
                max_value=1.0,
                value=float(ctx.voice.config.volume),
                step=0.05,
                key="dash_voice_volume",
            )
            if abs(volume - ctx.voice.config.volume) > 0.001:
                ctx.voice.update_config(volume=volume)
        with v4:
            conf = st.slider(
                "Confidence Threshold",
                min_value=0.15,
                max_value=0.85,
                value=float(ctx.detection_engine.config.confidence_threshold),
                step=0.05,
                key="dash_conf_thresh",
            )
            if abs(conf - ctx.detection_engine.config.confidence_threshold) > 0.001:
                ctx.detection_engine.update_config(confidence_threshold=conf)


def _render_obstacle_view(ctx: AppContext) -> None:
    _show_flash_message()
    st.markdown("### Obstacle Detection Module (Active · Phase 1)")
    st.caption(
        "Real-time YOLO nano detection on CPU with LEFT | CENTRE | RIGHT framing and visual proximity approximation."
    )

    _render_camera_controls(ctx, key_prefix="obs")

    ctl1, ctl2, ctl3 = st.columns([1.1, 1.1, 1.0])
    with ctl1:
        conf = st.slider(
            "Detection Confidence Threshold",
            min_value=0.15,
            max_value=0.90,
            value=float(ctx.detection_engine.config.confidence_threshold),
            step=0.05,
            key="obs_conf_slider",
        )
        if abs(conf - ctx.detection_engine.config.confidence_threshold) > 0.001:
            ctx.detection_engine.update_config(confidence_threshold=conf)
    with ctl2:
        show_zones = st.toggle(
            "Show LEFT | CENTRE | RIGHT Overlay",
            value=ctx.obstacle_module.settings.show_zone_overlay,
            key="obs_zone_overlay",
        )
        ctx.obstacle_module.settings.show_zone_overlay = show_zones
    with ctl3:
        show_prox = st.toggle(
            "Show Proximity Approximation Tags",
            value=ctx.obstacle_module.settings.show_proximity_tag,
            key="obs_prox_overlay",
        )
        ctx.obstacle_module.settings.show_proximity_tag = show_prox

    refresh_interval = 0.3 if ctx.session.is_running else None

    @st.fragment(run_every=refresh_interval)
    def _live_obstacle_fragment() -> None:
        snap = ctx.session.get_snapshot()
        telemetry = snap.telemetry

        left_col, right_col = st.columns([1.85, 1.05], gap="large")
        with left_col:
            if snap.error_message:
                st.error(snap.error_message)
            if snap.running:
                render_live_frame(snap.frame_jpeg_b64)
            else:
                render_camera_placeholder(
                    "Obstacle Detection Ready",
                    "Start the camera to inspect live YOLO bounding boxes, zone labels, "
                    "and proximity estimates.",
                )
        with right_col:
            zone_counts = telemetry.zone_counts if telemetry else {"LEFT": 0, "CENTRE": 0, "RIGHT": 0}
            render_zone_distribution(zone_counts)
            st.markdown('<div class="va-panel-title">Live Objects (OBJECT – ZONE)</div>', unsafe_allow_html=True)
            render_active_objects_grid(telemetry.objects if telemetry else [])
            st.markdown('<div class="va-panel-title" style="margin-top:0.8rem;">Confirmed Events</div>', unsafe_allow_html=True)
            render_history_list(ctx.obstacle_module.get_history(), max_items=8)

    _live_obstacle_fragment()
    render_safety_disclaimer()


def _render_gesture_coming_soon(ctx: AppContext) -> None:
    render_html(
        """
        <div class="va-panel" style="background-color:#f6f5fa;border-color:#dcd8ea;">
        <span class="va-badge va-badge-soon">Phase 2 &middot; Coming soon</span>
        <h2 style="margin:0.6rem 0 0.35rem 0;color:#2b3036;font-size:1.38rem;">Hand Gesture Recognition to Text and Speech</h2>
        <p style="color:#49525c;font-size:0.96rem;max-width:780px;line-height:1.6;margin:0;">
        This module is planned for Phase 2 and intentionally inactive right now. VisionAssist AI already keeps
        the camera, voice assistant, and processing loop separate so it can be added without rewriting Phase 1.
        </p>
        </div>
        """
    )

    c1, c2 = st.columns(2, gap="large")
    with c1:
        render_html(
            """
            <div class="va-feature-card">
            <h4>Planned Phase 2 Pipeline</h4>
            <ul>
            <li><strong>MediaPipe Hands</strong> landmark extraction (21 hand keypoints).</li>
            <li><strong>Gesture Classification</strong> with temporal confirmation.</li>
            <li><strong>Gesture-to-Text Mapping</strong> for customizable assistive phrases.</li>
            <li><strong>Direct Speech Output</strong> via the existing offline <code>VoiceAssistant</code>.</li>
            </ul>
            </div>
            """
        )
    with c2:
        render_html(
            """
            <div class="va-feature-card">
            <h4>Already Prepared in Phase 1</h4>
            <ul>
            <li>Reusable <code>CameraManager</code> shared across modules.</li>
            <li>Independent <code>VoiceAssistant</code> decoupled from YOLO.</li>
            <li>Common <code>AssistiveModule</code> abstract interface &amp; <code>ModuleRegistry</code>.</li>
            <li><code>SessionRunner</code> enforcing one active camera-processing loop at a time.</li>
            </ul>
            </div>
            """
        )

    st.info(
        "Developer Blueprint: See `modules/gesture_recognition/README.md` for step-by-step instructions "
        "on implementing `GestureRecognitionModule` and registering it in `app.py`."
    )
    if ctx.session.is_running:
        st.caption("Note: Obstacle Detection continues running safely in the background while viewing this page.")


def _render_settings_view(ctx: AppContext) -> None:
    st.markdown("### System Settings")
    st.caption("Changes take effect live where possible. Camera index/resolution changes apply on restart.")

    t_cam, t_det, t_voice, t_ui = st.tabs(
        ["Camera", "AI Detection & Proximity", "Voice Assistant", "Display Overlays"]
    )

    with t_cam:
        if ctx.cloud_mode:
            st.info(
                "Running in **Public Web Mode**. Each visitor uses their own browser webcam "
                "via **WebRTC Live Stream** or **Snapshot Mode (Photo)**—no local camera index setup needed."
            )
        else:
            col1, col2 = st.columns(2)
            with col1:
                cam_idx = st.number_input(
                    "Webcam Index",
                    min_value=0,
                    max_value=5,
                    value=int(ctx.camera.config.camera_index),
                    step=1,
                )
                backend = st.selectbox(
                    "OpenCV Capture Backend",
                    options=["auto", "dshow", "msmf", "default"],
                    index=["auto", "dshow", "msmf", "default"].index(
                        ctx.camera.config.preferred_backend
                        if ctx.camera.config.preferred_backend in {"auto", "dshow", "msmf", "default"}
                        else "auto"
                    ),
                    help="On Windows, 'dshow' (DirectShow) typically opens quickly and releases reliably.",
                )
                res_choice = st.selectbox(
                    "Capture Resolution",
                    options=["640x480", "800x600", "1280x720"],
                    index=0
                    if ctx.camera.config.width <= 640
                    else (1 if ctx.camera.config.width <= 800 else 2),
                )
            with col2:
                target_fps = st.slider(
                    "Target AI Processing FPS",
                    min_value=2,
                    max_value=20,
                    value=int(round(ctx.camera.config.process_fps)),
                    help="Lower values reduce CPU load on Intel i5 laptops.",
                )
                mirror = st.toggle(
                    "Mirror Webcam Feed (Front-facing laptop webcam mode)",
                    value=bool(ctx.camera.config.mirror_preview),
                    help=(
                        "Leave OFF for outward-facing smart-glasses orientation so LEFT/RIGHT matches the scene. "
                        "Turn ON if testing in front of a laptop webcam so your left side appears on the left."
                    ),
                )
                ctx.camera.update_config(process_fps=float(target_fps), mirror_preview=mirror)

            if st.button("Apply Camera Hardware Settings", type="primary"):
                w_str, h_str = res_choice.split("x")
                restart_needed = ctx.camera.update_config(
                    camera_index=int(cam_idx),
                    width=int(w_str),
                    height=int(h_str),
                    preferred_backend=backend,
                )
                if restart_needed and ctx.session.is_running:
                    with st.spinner("Restarting camera with new settings..."):
                        ok, msg = ctx.session.restart_camera()
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)
                else:
                    st.success("Camera settings saved.")

            if st.button("Scan Available Webcams"):
                if ctx.session.is_running:
                    st.warning("Stop the active camera first before scanning camera indices.")
                else:
                    found = CameraManager.probe_available_cameras(max_index=4)
                    if found:
                        st.success(f"Detected webcam indices: {found}")
                    else:
                        st.warning("No accessible webcams detected.")

    with t_det:
        c1, c2 = st.columns(2)
        with c1:
            conf = st.slider(
                "Confidence Threshold",
                min_value=0.10,
                max_value=0.90,
                value=float(ctx.detection_engine.config.confidence_threshold),
                step=0.05,
                key="set_conf",
            )
            iou = st.slider(
                "NMS IoU Threshold",
                min_value=0.20,
                max_value=0.80,
                value=float(ctx.detection_engine.config.iou_threshold),
                step=0.05,
                key="set_iou",
            )
            imgsz = st.select_slider(
                "Inference Input Size (CPU Speed vs Accuracy)",
                options=[320, 416, 480, 640],
                value=(
                    int(ctx.detection_engine.config.imgsz)
                    if int(ctx.detection_engine.config.imgsz) in {320, 416, 480, 640}
                    else 480
                ),
                help="320-480 runs noticeably faster on CPU-only laptops; 640 maximizes small-object detail.",
            )
            ctx.detection_engine.update_config(
                confidence_threshold=conf,
                iou_threshold=iou,
                imgsz=int(imgsz),
            )

        with c2:
            current_filter = ctx.detection_engine.config.enabled_classes or []
            selected_classes = st.multiselect(
                "Filter Active COCO Classes (leave empty to detect all 80 COCO classes)",
                options=HIGHLIGHTED_OBSTACLE_CLASSES,
                default=[c for c in current_filter if c in HIGHLIGHTED_OBSTACLE_CLASSES],
            )
            ctx.detection_engine.update_config(
                enabled_classes=selected_classes if selected_classes else None
            )

            st.caption(f"Model path: `{ctx.detection_engine.model_path}`")
            st.caption(
                f"Proximity estimator: **{ctx.obstacle_module.proximity.estimator_name}** "
                "(pluggable for future monocular depth models)."
            )

    with t_voice:
        if ctx.cloud_mode:
            st.caption(
                "In Public Web Mode, spoken announcements play directly in each visitor's browser "
                "using the Web Speech API."
            )
        vc1, vc2 = st.columns(2)
        with vc1:
            v_enabled = st.toggle(
                "Enable Browser Voice Announcements"
                if ctx.cloud_mode
                else "Enable Offline Voice Announcements (pyttsx3)",
                value=ctx.voice.enabled,
                key="set_voice_enabled",
            )
            v_rate = st.slider(
                "Speech Speed (WPM)",
                min_value=100,
                max_value=250,
                value=int(ctx.voice.config.rate),
                step=5,
                key="set_voice_rate",
            )
            v_volume = st.slider(
                "Speech Volume",
                min_value=0.0,
                max_value=1.0,
                value=float(ctx.voice.config.volume),
                step=0.05,
                key="set_voice_volume",
            )
        with vc2:
            global_cd = st.slider(
                "Global Speech Cooldown (seconds)",
                min_value=1.0,
                max_value=10.0,
                value=float(ctx.voice.config.global_cooldown_seconds),
                step=0.5,
                key="set_global_cd",
            )
            dup_cd = st.slider(
                "Duplicate Object Cooldown (seconds)",
                min_value=2.0,
                max_value=20.0,
                value=float(ctx.voice.config.duplicate_cooldown_seconds),
                step=0.5,
                key="set_dup_cd",
            )
            if ctx.cloud_mode:
                chosen_vid = None
                st.caption("Voice selection is managed automatically by your browser.")
            else:
                voices = ctx.voice.available_voices
                if voices:
                    voice_options = [("System Default", "")] + [(name, vid) for vid, name in voices]
                    labels = [opt[0] for opt in voice_options]
                    current_vid = ctx.voice.config.voice_id or ""
                    idx = next(
                        (i for i, (_, vid) in enumerate(voice_options) if vid == current_vid),
                        0,
                    )
                    chosen_label = st.selectbox("System Voice", options=labels, index=idx)
                    chosen_vid = dict(voice_options)[chosen_label]
                else:
                    chosen_vid = None
                    st.caption("No system voices enumerated yet.")

        ctx.voice.update_config(
            enabled=v_enabled,
            rate=v_rate,
            volume=v_volume,
            global_cooldown_seconds=global_cd,
            duplicate_cooldown_seconds=dup_cd,
            voice_id=chosen_vid,
        )

        if st.button("Speak Test Announcement", type="primary"):
            test_text = "VisionAssist AI voice assistant is active. Person detected on your left."
            if ctx.cloud_mode:
                import time
                from services.browser_speech import speak_in_browser

                speak_in_browser(
                    test_text,
                    rate_wpm=v_rate,
                    volume=v_volume,
                    event_id=f"settings_test_{time.monotonic_ns()}",
                )
                st.success("Test announcement sent to your browser.")
            else:
                ok = ctx.voice.test_speak(test_text)
                if ok:
                    st.success("Test announcement queued.")
                else:
                    st.warning("Voice output is currently disabled.")

        if ctx.voice.last_error:
            st.error(ctx.voice.last_error)

    with t_ui:
        s = ctx.obstacle_module.settings
        s.show_zone_overlay = st.toggle("Show LEFT | CENTRE | RIGHT Dividers", value=s.show_zone_overlay)
        s.show_zone_counts_on_frame = st.toggle("Show Object Counts in Top Frame Bar", value=s.show_zone_counts_on_frame)
        s.show_proximity_tag = st.toggle("Show Visual Proximity Tag on Boxes", value=s.show_proximity_tag)
        s.show_confidence = st.toggle("Show Confidence Score on Boxes", value=s.show_confidence)
        s.draw_center_dot = st.toggle("Draw Bounding-Box Centre Point", value=s.draw_center_dot)


def _render_about_view(ctx: AppContext) -> None:
    render_html(
        f"""
        <div class="va-panel">
        <h2 style="margin:0 0 0.2rem 0;color:#2b3036;font-size:1.38rem;">{ctx.settings.app_name}</h2>
        <p style="color:#3b6e8c;font-weight:500;margin:0 0 0.65rem 0;">{ctx.settings.tagline}</p>
        <p style="color:#49525c;line-height:1.65;margin:0;">
        VisionAssist AI is a calm, modular assistive prototype designed to help visually impaired
        individuals stay aware of everyday surroundings using lightweight computer vision and clear
        offline spoken feedback. Your laptop webcam simulates an outward-facing smart-glasses camera.
        </p>
        </div>
        """
    )

    a1, a2 = st.columns(2, gap="large")
    with a1:
        render_html(
            """
            <div class="va-feature-card">
            <h4>Phase 1 Capabilities</h4>
            <ul>
            <li>Real-time YOLO11n object detection (CPU-compatible).</li>
            <li>Horizontal frame analysis: <strong>LEFT | CENTRE | RIGHT</strong>.</li>
            <li>Experimental visual proximity approximation.</li>
            <li>Temporal confirmation &amp; duplicate suppression.</li>
            <li>Offline <code>pyttsx3</code> voice assistant in a non-blocking worker thread.</li>
            <li>Modern dark high-contrast Streamlit dashboard.</li>
            </ul>
            </div>
            """
        )
    with a2:
        render_html(
            """
            <div class="va-feature-card">
            <h4>Modular Architecture</h4>
            <ul>
            <li><code>core/camera_manager.py</code> &mdash; Reusable capture thread.</li>
            <li><code>core/detection_engine.py</code> &mdash; Pretrained YOLO nano wrapper.</li>
            <li><code>core/position_analyzer.py</code> &mdash; 3-zone spatial classifier.</li>
            <li><code>core/proximity_analyzer.py</code> &mdash; Pluggable depth interface.</li>
            <li><code>core/event_manager.py</code> &mdash; Temporal confirmation &amp; history.</li>
            <li><code>services/voice_assistant.py</code> &mdash; Shared offline TTS service.</li>
            <li><code>modules/gesture_recognition/</code> &mdash; Phase 2 integration blueprint.</li>
            </ul>
            </div>
            """
        )

    render_safety_disclaimer()
    st.markdown("##### Commonly Supported COCO Classes")
    st.write(", ".join(c.title() for c in HIGHLIGHTED_OBSTACLE_CLASSES))
    st.caption(
        "Limitations: Pretrained COCO object detectors cannot reliably detect stairs, holes, uneven pavement, "
        "curbs, glass doors, or hanging obstacles. Always rely on established mobility aids alongside prototypes."
    )


def render_app(ctx: AppContext) -> None:
    """Render complete VisionAssist AI Streamlit interface."""
    st.markdown(VISIONASSIST_CSS, unsafe_allow_html=True)
    selected_page = _render_sidebar(ctx)

    snap = ctx.session.get_snapshot()
    if ctx.cloud_mode:
        render_header(
            app_name=ctx.settings.app_name,
            tagline=ctx.settings.tagline,
            system_running=True,
            detection_paused=False,
            camera_connected=True,
            camera_status_text="Browser Camera Mode",
            has_error=False,
        )
    else:
        render_header(
            app_name=ctx.settings.app_name,
            tagline=ctx.settings.tagline,
            system_running=snap.running,
            detection_paused=ctx.obstacle_module.is_paused,
            camera_connected=ctx.camera.is_connected,
            camera_status_text=ctx.camera.status_message,
            has_error=bool(snap.error_message),
        )

    if selected_page == NAV_DASHBOARD:
        if ctx.cloud_mode:
            from ui.cloud_view import render_cloud_obstacle_view

            render_cloud_obstacle_view(ctx.detection_engine, key_prefix="dash")
        else:
            _render_dashboard_view(ctx)
    elif selected_page == NAV_OBSTACLE:
        if ctx.cloud_mode:
            from ui.cloud_view import render_cloud_obstacle_view

            render_cloud_obstacle_view(ctx.detection_engine, key_prefix="obs")
        else:
            _render_obstacle_view(ctx)
    elif selected_page == NAV_GESTURE:
        _render_gesture_coming_soon(ctx)
    elif selected_page == NAV_SETTINGS:
        _render_settings_view(ctx)
    elif selected_page == NAV_ABOUT:
        _render_about_view(ctx)
