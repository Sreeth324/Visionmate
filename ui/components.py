"""Reusable accessible UI components for the VisionAssist AI dashboard."""

from __future__ import annotations

import html
from typing import Optional

import streamlit as st

from core.models import (
    AnalyzedObject,
    DetectionEvent,
    PositionZone,
    ProximityLevel,
)


def render_html(markup: str) -> None:
    """Render raw HTML safely without CommonMark treating indented lines as code blocks."""
    compact = "\n".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(compact, unsafe_allow_html=True)


def render_live_frame(jpeg_b64: str) -> None:
    """Render an inline JPEG data-URI camera frame.

    Using an inline JPEG data URI bypasses Streamlit's MemoryMediaFileStorage,
    preventing `/media/<hash>` eviction races that cause broken <img> icons
    during rapid fragment refreshes.
    """
    if not jpeg_b64:
        render_camera_placeholder(
            "Starting Camera Stream...",
            "Waiting for the first processed frame from the webcam and YOLO11n engine.",
        )
        return
    st.markdown(
        f'<div class="va-live-frame-wrap">'
        f'<img class="va-live-frame" src="data:image/jpeg;base64,{jpeg_b64}" '
        f'alt="VisionAssist AI live obstacle detection feed" />'
        f'</div>',
        unsafe_allow_html=True,
    )


def _proximity_badge_class(level: ProximityLevel) -> str:
    if level == ProximityLevel.CLOSE:
        return "va-badge-close"
    if level == ProximityLevel.MEDIUM:
        return "va-badge-medium"
    return "va-badge-far"


def render_header(
    *,
    app_name: str,
    tagline: str,
    system_running: bool,
    detection_paused: bool,
    camera_connected: bool,
    camera_status_text: str,
    has_error: bool = False,
) -> None:
    """Render top header bar with brand identity and real-time status pills."""
    if has_error:
        sys_class, sys_label = "va-pill-error", "System Attention Needed"
    elif system_running and detection_paused:
        sys_class, sys_label = "va-pill-paused", "Detection Paused"
    elif system_running:
        sys_class, sys_label = "va-pill-online", "AI Active"
    else:
        sys_class, sys_label = "va-pill-offline", "Standby"

    if camera_connected:
        cam_class = "va-pill-online"
        cam_label = camera_status_text or "Camera Connected"
    elif has_error and "camera" in (camera_status_text or "").lower():
        cam_class = "va-pill-error"
        cam_label = camera_status_text or "Camera Error"
    else:
        cam_class = "va-pill-offline"
        cam_label = camera_status_text or "Camera Disconnected"

    render_html(
        f"""
        <div class="va-header">
        <div class="va-brand-wrap">
        <div class="va-logo-mark">VA</div>
        <div>
        <div class="va-brand-title">{html.escape(app_name)}</div>
        <div class="va-brand-sub">{html.escape(tagline)} &middot; Phase 1 Assistive Obstacle Detection</div>
        </div>
        </div>
        <div class="va-status-group">
        <span class="va-pill {sys_class}"><span class="va-dot"></span>{html.escape(sys_label)}</span>
        <span class="va-pill {cam_class}"><span class="va-dot"></span>{html.escape(cam_label)}</span>
        </div>
        </div>
        """
    )


def render_metric_card(label: str, value: str, subtext: str = "") -> None:
    sub_html = f'<div class="va-metric-sub">{html.escape(subtext)}</div>' if subtext else ""
    render_html(
        f"""
        <div class="va-metric-card">
        <div class="va-metric-label">{html.escape(label)}</div>
        <div class="va-metric-value">{html.escape(value)}</div>
        {sub_html}
        </div>
        """
    )


def render_zone_distribution(zone_counts: dict[str, int]) -> None:
    """Render visual LEFT | CENTRE | RIGHT count cards."""
    cards_html = []
    for zone in (PositionZone.LEFT.value, PositionZone.CENTRE.value, PositionZone.RIGHT.value):
        count = int(zone_counts.get(zone, 0))
        active_cls = "va-zone-box-active" if count > 0 else ""
        cards_html.append(
            f'<div class="va-zone-box {active_cls}">'
            f'<div class="va-zone-name">{zone}</div>'
            f'<div class="va-zone-count">{count}</div>'
            f'</div>'
        )
    render_html(f'<div class="va-zone-grid">{"".join(cards_html)}</div>')


def render_latest_detection_card(latest: Optional[AnalyzedObject]) -> None:
    if latest is None:
        render_html(
            """
            <div class="va-metric-card">
            <div class="va-metric-label">Latest detection</div>
            <div class="va-metric-value" style="font-size:1.12rem;color:#646d77;font-weight:500;">No objects yet</div>
            <div class="va-metric-sub">Start the camera to begin live analysis</div>
            </div>
            """
        )
        return

    badge_cls = _proximity_badge_class(latest.proximity)
    label_line = f"{latest.label.upper()} - {latest.zone.value}"
    render_html(
        f"""
        <div class="va-metric-card">
        <div class="va-metric-label">Latest Detection</div>
        <div class="va-metric-value" style="font-size:1.22rem;">{html.escape(label_line)}</div>
        <div class="va-metric-sub" style="margin-top:0.35rem;">
        <span class="va-badge {badge_cls}">{html.escape(latest.proximity.value)} (approx.)</span>
        &nbsp;&middot;&nbsp;Confidence {int(round(latest.confidence * 100))}%
        </div>
        </div>
        """
    )


def render_voice_status_box(
    *,
    enabled: bool,
    available: bool,
    speaking: bool,
    last_announcement: str,
    last_time_str: str = "",
    error: str = "",
) -> None:
    if not available:
        pill_cls, pill_text = "va-pill-error", "TTS Unavailable"
    elif not enabled:
        pill_cls, pill_text = "va-pill-offline", "Voice Disabled"
    elif speaking:
        pill_cls, pill_text = "va-pill-online", "Speaking..."
    else:
        pill_cls, pill_text = "va-pill-online", "Voice Enabled"

    spoken_text = (
        html.escape(last_announcement)
        if last_announcement
        else "No spoken announcements yet."
    )
    time_html = (
        f'<div class="va-metric-sub">Last announced at {html.escape(last_time_str)}</div>'
        if last_time_str
        else '<div class="va-metric-sub">Uses temporal confirmation and cooldown to avoid repetition.</div>'
    )
    err_html = (
        f'<div class="va-metric-sub" style="color:#b24840;margin-top:0.35rem;">{html.escape(error)}</div>'
        if error
        else ""
    )
    render_html(
        f"""
        <div class="va-panel">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:0.5rem;margin-bottom:0.45rem;">
        <div class="va-panel-title" style="margin:0;">Voice Assistant</div>
        <span class="va-pill {pill_cls}" style="padding:0.22rem 0.62rem;font-size:0.74rem;">
        <span class="va-dot"></span>{html.escape(pill_text)}
        </span>
        </div>
        <div class="va-speech-box">&ldquo;{spoken_text}&rdquo;</div>
        {time_html}
        {err_html}
        </div>
        """
    )


def render_history_list(events: list[DetectionEvent], max_items: int = 12) -> None:
    if not events:
        render_html(
            """
            <div class="va-panel" style="color:#646d77;font-size:0.92rem;text-align:center;padding:1.35rem;">
            Confirmed detections will appear here once objects stay visible across a few frames.
            </div>
            """
        )
        return

    rows = []
    for event in events[:max_items]:
        badge_cls = _proximity_badge_class(event.proximity)
        spoken_label = "Spoken" if event.announced else "Logged"
        rows.append(
            f'<div class="va-history-row">'
            f'<div class="va-history-main">'
            f'<span>{html.escape(event.label)}</span>'
            f'<span class="va-badge va-badge-zone">{html.escape(event.zone.value)}</span>'
            f'<span class="va-badge {badge_cls}">{html.escape(event.proximity.value)}</span>'
            f'<span style="color:#646d77;font-size:0.78rem;">{int(round(event.confidence * 100))}% &middot; {spoken_label}</span>'
            f'</div>'
            f'<div class="va-history-time">{html.escape(event.formatted_time())}</div>'
            f'</div>'
        )
    render_html("".join(rows))


def render_active_objects_grid(objects: list[AnalyzedObject]) -> None:
    if not objects:
        render_html(
            '<div style="color:#646d77;font-size:0.92rem;padding:0.4rem 0;">'
            'Nothing detected right now above the confidence threshold.'
            '</div>'
        )
        return

    rows = []
    for obj in objects[:12]:
        badge_cls = _proximity_badge_class(obj.proximity)
        rows.append(
            f'<div class="va-history-row">'
            f'<div class="va-history-main">'
            f'<span>{html.escape(obj.label)} &ndash; {html.escape(obj.zone.value)}</span>'
            f'<span class="va-badge {badge_cls}">{html.escape(obj.proximity.value)} (approx.)</span>'
            f'</div>'
            f'<div class="va-history-time">{int(round(obj.confidence * 100))}%</div>'
            f'</div>'
        )
    render_html("".join(rows))


def render_camera_placeholder(title: str, subtitle: str) -> None:
    render_html(
        f"""
        <div class="va-cam-placeholder">
        <div style="font-size:1.9rem;color:#3b6e8c;">&#9675;</div>
        <h3>{html.escape(title)}</h3>
        <p>{html.escape(subtitle)}</p>
        </div>
        """
    )


def render_safety_disclaimer() -> None:
    render_html(
        """
        <div class="va-disclaimer">
        <strong>Assistive Prototype Notice:</strong> Proximity labels are <strong>visual approximations</strong>
        derived from 2D bounding-box geometry, not physical distance measurements. Pretrained COCO models
        do not reliably detect stairs, holes, drop-offs, glass doors, or all hazards, and this system
        cannot verify whether a path is safe or free of collisions.
        </div>
        """
    )
