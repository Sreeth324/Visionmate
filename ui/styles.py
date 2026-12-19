"""Simple, calm, humane light theme for VisionAssist AI."""

from __future__ import annotations

VISIONASSIST_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

:root {
    --va-bg: #f4f2ee;
    --va-surface: #ffffff;
    --va-surface-soft: #f0ede7;
    --va-border: #e2ddd4;
    --va-text: #2b3036;
    --va-muted: #646d77;
    --va-accent: #3b6e8c;
    --va-accent-hover: #2f5a74;
    --va-accent-soft: #eaf1f5;
    --va-success: #2e7d5b;
    --va-success-soft: #eaf4ef;
    --va-warning: #9c651b;
    --va-warning-soft: #faf2e4;
    --va-danger: #b24840;
    --va-danger-soft: #f9eceb;
    --va-future: #5f5882;
    --va-future-soft: #f0eff6;
    --va-shadow: 0 1px 3px rgba(43, 48, 54, 0.05);
}

html, body, [class*="css"] {
    font-family: 'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif;
    color: var(--va-text);
}

.stApp {
    background-color: var(--va-bg);
    color: var(--va-text);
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
    border-right: 1px solid var(--va-border);
}

section[data-testid="stSidebar"] .block-container,
section[data-testid="stSidebar"] div[data-testid="stSidebarUserContent"] {
    padding-top: 2rem !important;
}

.va-sidebar-brand {
    padding: 0.9rem 1rem;
    background-color: var(--va-surface);
    border: 1px solid var(--va-border);
    border-radius: 12px;
    margin-bottom: 1rem;
    box-shadow: var(--va-shadow);
}

.va-sidebar-title {
    font-size: 1.12rem;
    font-weight: 700;
    color: var(--va-text);
    margin: 0;
    letter-spacing: -0.01em;
}

.va-sidebar-tagline {
    font-size: 0.82rem;
    color: var(--va-muted);
    margin: 0.18rem 0 0 0;
    font-weight: 400;
}

/* Header bar */
.va-header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    padding: 1rem 1.25rem;
    background-color: var(--va-surface);
    border: 1px solid var(--va-border);
    border-radius: 14px;
    margin-bottom: 1.1rem;
    box-shadow: var(--va-shadow);
}

.va-brand-wrap {
    display: flex;
    align-items: center;
    gap: 0.85rem;
}

.va-logo-mark {
    width: 40px;
    height: 40px;
    border-radius: 10px;
    display: flex;
    align-items: center;
    justify-content: center;
    background-color: var(--va-accent-soft);
    color: var(--va-accent);
    font-size: 1rem;
    font-weight: 700;
    letter-spacing: 0.02em;
}

.va-brand-title {
    font-size: 1.32rem;
    font-weight: 700;
    letter-spacing: -0.01em;
    line-height: 1.2;
    color: var(--va-text);
    margin: 0;
}

.va-brand-sub {
    font-size: 0.87rem;
    color: var(--va-muted);
    margin: 0.12rem 0 0 0;
}

.va-status-group {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    align-items: center;
}

.va-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.42rem;
    padding: 0.36rem 0.78rem;
    border-radius: 999px;
    font-size: 0.80rem;
    font-weight: 500;
    border: 1px solid transparent;
}

.va-pill-online {
    background-color: var(--va-success-soft);
    color: var(--va-success);
    border-color: #cde3d7;
}

.va-pill-paused {
    background-color: var(--va-warning-soft);
    color: var(--va-warning);
    border-color: #ebd7b3;
}

.va-pill-offline {
    background-color: var(--va-surface-soft);
    color: var(--va-muted);
    border-color: var(--va-border);
}

.va-pill-error {
    background-color: var(--va-danger-soft);
    color: var(--va-danger);
    border-color: #e8c7c4;
}

.va-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    display: inline-block;
    background: currentColor;
}

/* Panels & Cards */
.va-panel {
    background-color: var(--va-surface);
    border: 1px solid var(--va-border);
    border-radius: 14px;
    padding: 1rem 1.15rem;
    margin-bottom: 0.9rem;
    box-shadow: var(--va-shadow);
}

.va-panel-title {
    font-size: 0.82rem;
    font-weight: 600;
    color: var(--va-muted);
    letter-spacing: 0.02em;
    margin: 0 0 0.65rem 0;
}

.va-metric-card {
    background-color: var(--va-surface);
    border: 1px solid var(--va-border);
    border-radius: 12px;
    padding: 0.82rem 0.95rem;
    margin-bottom: 0.65rem;
    box-shadow: var(--va-shadow);
}

.va-metric-label {
    font-size: 0.78rem;
    font-weight: 500;
    color: var(--va-muted);
    margin: 0;
}

.va-metric-value {
    font-size: 1.55rem;
    font-weight: 700;
    color: var(--va-text);
    margin: 0.16rem 0 0 0;
    line-height: 1.25;
}

.va-metric-sub {
    font-size: 0.80rem;
    color: var(--va-muted);
    margin: 0.18rem 0 0 0;
}

/* Zone distribution boxes */
.va-zone-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 0.55rem;
    margin: 0.5rem 0 0.8rem 0;
}

.va-zone-box {
    background-color: var(--va-surface);
    border: 1px solid var(--va-border);
    border-radius: 12px;
    padding: 0.65rem 0.5rem;
    text-align: center;
    box-shadow: var(--va-shadow);
}

.va-zone-box-active {
    background-color: var(--va-accent-soft);
    border-color: #b7d0df;
}

.va-zone-name {
    font-size: 0.73rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    color: var(--va-muted);
}

.va-zone-box-active .va-zone-name {
    color: var(--va-accent);
}

.va-zone-count {
    font-size: 1.48rem;
    font-weight: 700;
    color: var(--va-text);
    margin-top: 0.1rem;
}

/* Camera viewport & placeholder */
.va-live-frame-wrap {
    background-color: #e6e2da;
    border: 1px solid var(--va-border);
    border-radius: 14px;
    overflow: hidden;
    width: 100%;
    aspect-ratio: 4 / 3;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: var(--va-shadow);
}

.va-live-frame {
    width: 100%;
    height: 100%;
    object-fit: contain;
    display: block;
}

.va-cam-placeholder {
    background-color: var(--va-surface);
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

.va-cam-placeholder h3 {
    font-size: 1.18rem;
    font-weight: 600;
    color: var(--va-text);
    margin: 0.5rem 0 0.3rem 0;
}

.va-cam-placeholder p {
    font-size: 0.93rem;
    color: var(--va-muted);
    max-width: 440px;
    margin: 0;
    line-height: 1.55;
}

/* History & active object rows */
.va-history-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    padding: 0.65rem 0.85rem;
    background-color: var(--va-surface);
    border: 1px solid var(--va-border);
    border-radius: 10px;
    margin-bottom: 0.45rem;
    font-size: 0.90rem;
}

.va-history-main {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 0.48rem;
    font-weight: 500;
    color: var(--va-text);
}

.va-badge {
    display: inline-block;
    padding: 0.16rem 0.52rem;
    border-radius: 999px;
    font-size: 0.73rem;
    font-weight: 600;
}

.va-badge-zone {
    background-color: var(--va-accent-soft);
    color: var(--va-accent);
}

.va-badge-close {
    background-color: var(--va-danger-soft);
    color: var(--va-danger);
}

.va-badge-medium {
    background-color: var(--va-warning-soft);
    color: var(--va-warning);
}

.va-badge-far {
    background-color: var(--va-surface-soft);
    color: var(--va-muted);
}

.va-badge-soon {
    background-color: var(--va-future-soft);
    color: var(--va-future);
}

.va-history-time {
    font-size: 0.80rem;
    color: var(--va-muted);
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
}

/* Voice speech bubble */
.va-speech-box {
    background-color: var(--va-surface-soft);
    border-left: 3px solid var(--va-accent);
    border-radius: 8px;
    padding: 0.72rem 0.9rem;
    font-size: 0.95rem;
    font-weight: 500;
    color: var(--va-text);
    margin: 0.5rem 0;
}

.va-disclaimer {
    background-color: var(--va-warning-soft);
    border: 1px solid #e9d9bd;
    border-radius: 10px;
    padding: 0.72rem 0.95rem;
    font-size: 0.84rem;
    color: #704b16;
    line-height: 1.5;
    margin-top: 0.7rem;
}

/* Feature cards for Roadmap / About */
.va-feature-card {
    background-color: var(--va-surface);
    border: 1px solid var(--va-border);
    border-radius: 14px;
    padding: 1.15rem 1.25rem;
    height: 100%;
    margin-bottom: 0.9rem;
    box-shadow: var(--va-shadow);
}

.va-feature-card h4 {
    color: var(--va-text);
    font-size: 1.02rem;
    font-weight: 600;
    margin: 0 0 0.45rem 0;
}

.va-feature-card p, .va-feature-card li {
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
    background-color: var(--va-surface) !important;
    color: var(--va-text) !important;
    box-shadow: var(--va-shadow) !important;
    transition: background-color 0.12s ease, border-color 0.12s ease;
}

.stButton > button:hover {
    background-color: var(--va-surface-soft) !important;
    border-color: #b7b0a2 !important;
}

.stButton > button[kind="primary"] {
    background-color: var(--va-accent) !important;
    border-color: var(--va-accent) !important;
    color: #ffffff !important;
    font-weight: 600 !important;
}

.stButton > button[kind="primary"]:hover {
    background-color: var(--va-accent-hover) !important;
    border-color: var(--va-accent-hover) !important;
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
    color: var(--va-text);
}

section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
    background-color: rgba(59, 110, 140, 0.08);
}

/* Soft expander styling */
div[data-testid="stExpander"] {
    background-color: var(--va-surface);
    border: 1px solid var(--va-border);
    border-radius: 12px;
}

/* Subtle clean chrome */
footer {visibility: hidden;}
#MainMenu {visibility: hidden;}
</style>
"""
