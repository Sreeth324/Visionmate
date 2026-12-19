"""Runtime environment detection for dual Local (Windows) / Cloud (Browser) modes."""

from __future__ import annotations

import os
import sys


def get_runtime_mode() -> str:
    """Return 'local' or 'cloud'.

    Defaults to 'cloud' when running on Streamlit Community Cloud or non-Windows
    hosts where local OpenCV capture + SAPI5 pyttsx3 are unavailable.
    Override explicitly via environment variable:
        VISIONASSIST_MODE=cloud   or   VISIONASSIST_MODE=local
    """
    override = os.environ.get("VISIONASSIST_MODE", "").strip().lower()
    if override in {"cloud", "browser", "web"}:
        return "cloud"
    if override in {"local", "desktop"}:
        return "local"

    # Streamlit Community Cloud / container indicators
    cloud_env_vars = (
        "STREAMLIT_SHARING_MODE",
        "STREAMLIT_RUNTIME_ENV",
        "IS_STREAMLIT_CLOUD",
        "HOME",
    )
    if os.environ.get("STREAMLIT_SHARING_MODE") or os.environ.get("IS_STREAMLIT_CLOUD"):
        return "cloud"
    if str(os.environ.get("HOME", "")).startswith("/home/appuser"):
        return "cloud"
    if os.environ.get("MOUNT_POINT") == "/mount/src":
        return "cloud"
    if not sys.platform.startswith("win"):
        # Linux / headless servers default to browser-based camera + Web Speech API
        return "cloud"

    _ = cloud_env_vars
    return "local"


def is_cloud_mode() -> bool:
    """Return True when VisionAssist should use browser camera & Web Speech API."""
    return get_runtime_mode() == "cloud"
