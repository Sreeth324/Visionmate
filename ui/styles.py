"""Simple, calm, humane light theme for VisionMate AI."""

from __future__ import annotations

VISIONMATE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

:root {
    --vm-bg: #f4f2ee;
    --vm-surface: #ffffff;
    --vm-surface-soft: #f0ede7;
    --vm-border: #e2ddd4;
    --vm-text: #2b3036;
    --vm-muted: #646d77;
    --vm-accent: #3b6e8c;
    --vm-accent-hover: #2f5a74;
    --vm-accent-soft: #eaf1f5;
    --vm-success: #2e7d5b;
    --vm-success-soft: #eaf4ef;
    --vm-warning: #9c651b;
    --vm-warning-soft: #faf2e4;
    --vm-danger: #b24840;
    --vm-danger-soft: #f9eceb;
    --vm-future: #5f5882;
    --vm-future-soft: #f0eff6;
    --vm-shadow: 0 1px 3px rgba(43, 48, 54, 0.05);
}

html, body, [class*="css"] {
    font-family: 'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif;
    color: var(--vm-text);
}

.stApp {
    background-color: var(--vm-bg);
    color: var(--vm-text);
}

/* Blend Streamlit Cloud's fixed top toolbar with our warm light background */
header[data-testid="stHeader"] {
    background-color: rgba(244, 242, 238, 0.92) !important;
    backdrop-filter: blur(6px);
}

.block-container,
.stMainBlockContainer {
    padding-top: 4.25rem !important;
    padding-bottom: 2.5rem !important;
    max-width: 1380px;
}

/* Sidebar */
section[data-testid="stSidebar"] {
    background-color: #ece9e2 !important;
    border-right: 1px solid var(--vm-border);
}

section[data-testid="stSidebar"] .block-container,
section[data-testid="stSidebar"] div[data-testid="stSidebarUserContent"] {
    padding-top: 2rem !important;
}

.vm-sidebar-brand {
    padding: 0.9rem 1rem;
    background-color: var(--vm-surface);
    border: 1px solid var(--vm-border);
    border-radius: 12px;
    margin-bottom: 1rem;
    box-shadow: var(--vm-shadow);
}

.vm-sidebar-title {
    font-size: 1.12rem;
    font-weight: 700;
    color: var(--vm-text);
    margin: 0;
    letter-spacing: -0.01em;
}

.vm-sidebar-tagline {
    font-size: 0.82rem;
    color: var(--vm-muted);
    margin: 0.18rem 0 0 0;
    font-weight: 400;
}

/* Header bar */
.vm-header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    padding: 1rem 1.25rem;
    background-color: var(--vm-surface);
    border: 1px solid var(--vm-border);
    border-radius: 14px;
    margin-bottom: 1.1rem;
    box-shadow: var(--vm-shadow);
}

.vm-brand-wrap {
    display: flex;
    align-items: center;
    gap: 0.85rem;
}

.vm-logo-mark {
    width: 40px;
    height: 40px;
    border-radius: 10px;
    display: flex;
    align-items: center;
    justify-content: center;
    background-color: var(--vm-accent-soft);
    color: var(--vm-accent);
    font-size: 1rem;
    font-weight: 700;
    letter-spacing: 0.02em;
}

.vm-brand-title {
    font-size: 1.32rem;
    font-weight: 700;
    letter-spacing: -0.01em;
    line-height: 1.2;
    color: var(--vm-text);
    margin: 0;
}

.vm-brand-sub {
    font-size: 0.87rem;
    color: var(--vm-muted);
    margin: 0.12rem 0 0 0;
}

.vm-status-group {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    align-items: center;
}

.vm-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.42rem;
    padding: 0.36rem 0.78rem;
    border-radius: 999px;
    font-size: 0.80rem;
    font-weight: 500;
    border: 1px solid transparent;
}

.vm-pill-online {
    background-color: var(--vm-success-soft);
    color: var(--vm-success);
    border-color: #cde3d7;
}

.vm-pill-paused {
    background-color: var(--vm-warning-soft);
    color: var(--vm-warning);
    border-color: #ebd7b3;
}

.vm-pill-offline {
    background-color: var(--vm-surface-soft);
    color: var(--vm-muted);
    border-color: var(--vm-border);
}

.vm-pill-error {
    background-color: var(--vm-danger-soft);
    color: var(--vm-danger);
    border-color: #e8c7c4;
}

.vm-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    display: inline-block;
    background: currentColor;
}

/* Panels & Cards */
.vm-panel {
    background-color: var(--vm-surface);
    border: 1px solid var(--vm-border);
    border-radius: 14px;
    padding: 1rem 1.15rem;
    margin-bottom: 0.9rem;
    box-shadow: var(--vm-shadow);
}

.vm-panel-title {
    font-size: 0.82rem;
    font-weight: 600;
    color: var(--vm-muted);
    letter-spacing: 0.02em;
    margin: 0 0 0.65rem 0;
}

.vm-metric-card {
    background-color: var(--vm-surface);
    border: 1px solid var(--vm-border);
    border-radius: 12px;
    padding: 0.82rem 0.95rem;
    margin-bottom: 0.65rem;
    box-shadow: var(--vm-shadow);
}

.vm-metric-label {
    font-size: 0.78rem;
    font-weight: 500;
    color: var(--vm-muted);
    margin: 0;
}

.vm-metric-value {
    font-size: 1.55rem;
    font-weight: 700;
    color: var(--vm-text);
    margin: 0.16rem 0 0 0;
    line-height: 1.25;
}

.vm-metric-sub {
    font-size: 0.80rem;
    color: var(--vm-muted);
    margin: 0.18rem 0 0 0;
}

/* Zone distribution boxes */
.vm-zone-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 0.55rem;
    margin: 0.5rem 0 0.8rem 0;
}

.vm-zone-box {
    background-color: var(--vm-surface);
    border: 1px solid var(--vm-border);
    border-radius: 12px;
    padding: 0.65rem 0.5rem;
    text-align: center;
    box-shadow: var(--vm-shadow);
}

.vm-zone-box-active {
    background-color: var(--vm-accent-soft);
    border-color: #b7d0df;
}

.vm-zone-name {
    font-size: 0.73rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    color: var(--vm-muted);
}

.vm-zone-box-active .vm-zone-name {
    color: var(--vm-accent);
}

.vm-zone-count {
    font-size: 1.48rem;
    font-weight: 700;
    color: var(--vm-text);
    margin-top: 0.1rem;
}

/* Camera viewport & placeholder */
.vm-live-frame-wrap {
    background-color: #e6e2da;
    border: 1px solid var(--vm-border);
    border-radius: 14px;
    overflow: hidden;
    width: 100%;
    aspect-ratio: 4 / 3;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: var(--vm-shadow);
}

.vm-live-frame {
    width: 100%;
    height: 100%;
    object-fit: contain;
    display: block;
}

.vm-cam-placeholder {
    background-color: var(--vm-surface);
    border: 1px dashed #ccc5b8;
    border-radius: 14px;
    min-height: 360px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
    padding: 2rem;
}

.vm-cam-placeholder h3 {
    font-size: 1.18rem;
    font-weight: 600;
    color: var(--vm-text);
    margin: 0.5rem 0 0.3rem 0;
}

.vm-cam-placeholder p {
    font-size: 0.93rem;
    color: var(--vm-muted);
    max-width: 440px;
    margin: 0;
    line-height: 1.55;
}

/* History & active object rows */
.vm-history-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    padding: 0.65rem 0.85rem;
    background-color: var(--vm-surface);
    border: 1px solid var(--vm-border);
    border-radius: 10px;
    margin-bottom: 0.45rem;
    font-size: 0.90rem;
}

.vm-history-main {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.48rem;
    font-weight: 500;
    color: var(--vm-text);
}

.vm-badge {
    display: inline-block;
    padding: 0.16rem 0.52rem;
    border-radius: 999px;
    font-size: 0.73rem;
    font-weight: 600;
}

.vm-badge-zone {
    background-color: var(--vm-accent-soft);
    color: var(--vm-accent);
}

.vm-badge-close {
    background-color: var(--vm-danger-soft);
    color: var(--vm-danger);
}

.vm-badge-medium {
    background-color: var(--vm-warning-soft);
    color: var(--vm-warning);
}

.vm-badge-far {
    background-color: var(--vm-surface-soft);
    color: var(--vm-muted);
}

.vm-badge-soon {
    background-color: var(--vm-future-soft);
    color: var(--vm-future);
}

.vm-history-time {
    font-size: 0.80rem;
    color: var(--vm-muted);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
}

/* Voice speech bubble */
.vm-speech-box {
    background-color: var(--vm-surface-soft);
    border-left: 3px solid var(--vm-accent);
    border-radius: 8px;
    padding: 0.72rem 0.9rem;
    font-size: 0.95rem;
    font-weight: 500;
    color: var(--vm-text);
    margin: 0.5rem 0;
}

.vm-disclaimer {
    background-color: var(--vm-warning-soft);
    border: 1px solid #e9d9bd;
    border-radius: 10px;
    padding: 0.72rem 0.95rem;
    font-size: 0.84rem;
    color: #704b16;
    line-height: 1.5;
    margin-top: 0.7rem;
}

/* Feature cards for Roadmap / About */
.vm-feature-card {
    background-color: var(--vm-surface);
    border: 1px solid var(--vm-border);
    border-radius: 14px;
    padding: 1.15rem 1.25rem;
    height: 100%;
    margin-bottom: 0.9rem;
    box-shadow: var(--vm-shadow);
}

.vm-feature-card h4 {
    color: var(--vm-text);
    font-size: 1.02rem;
    font-weight: 600;
    margin: 0 0 0.45rem 0;
}

.vm-feature-card p, .vm-feature-card li {
    color: #49525c;
    font-size: 0.92rem;
    line-height: 1.58;
}

/* Clean, friendly buttons */
.stButton > button {
    border-radius: 10px !important;
    font-weight: 500 !important;
    min-height: 2.6rem !important;
    border: 1px solid #d4cec3 !important;
    background-color: var(--vm-surface) !important;
    color: var(--vm-text) !important;
    box-shadow: var(--vm-shadow) !important;
    transition: background-color 0.12s ease, border-color 0.12s ease;
}

.stButton > button:hover {
    background-color: var(--vm-surface-soft) !important;
    border-color: #b7b0a2 !important;
}

.stButton > button[kind="primary"] {
    background-color: var(--vm-accent) !important;
    border-color: var(--vm-accent) !important;
    color: #ffffff !important;
    font-weight: 600 !important;
}

.stButton > button[kind="primary"]:hover {
    background-color: var(--vm-accent-hover) !important;
    border-color: var(--vm-accent-hover) !important;
}

.stButton > button:disabled,
.stButton > button[kind="primary"]:disabled {
    background-color: #ece9e3 !important;
    border-color: #dfd9cf !important;
    color: #9aa2ab !important;
    box-shadow: none !important;
    cursor: not-allowed !important;
}

/* Clean sidebar radio items */
section[data-testid="stSidebar"] div[role="radiogroup"] label {
    padding: 0.45rem 0.65rem;
    border-radius: 9px;
    margin-bottom: 0.18rem;
    font-weight: 500;
    color: var(--vm-text);
}

section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
    background-color: rgba(59, 110, 140, 0.08);
}

/* Soft expander styling */
div[data-testid="stExpander"] {
    background-color: var(--vm-surface);
    border: 1px solid var(--vm-border);
    border-radius: 12px;
}

/* Subtle clean chrome */
footer {visibility: hidden;}
#MainMenu {visibility: hidden;}
</style>
"""
