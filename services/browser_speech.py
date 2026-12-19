"""Browser-side speech output via the Web Speech API (for public cloud deployment).

Allows visitors opening the deployed website from any laptop or phone to hear
spoken obstacle alerts directly through their own browser speakers.
"""

from __future__ import annotations

import json

import streamlit as st
import streamlit.components.v1 as components


def speak_in_browser(
    text: str,
    *,
    rate_wpm: int = 165,
    volume: float = 0.9,
    event_id: str = "",
) -> None:
    """Queue a spoken announcement inside the visitor's browser once per event_id."""
    cleaned = (text or "").strip()
    if not cleaned:
        return

    if event_id:
        last_id = st.session_state.get("_vm_last_browser_event_id", "")
        if event_id == last_id:
            return
        st.session_state["_vm_last_browser_event_id"] = event_id

    # Map WPM (110..240) to Web Speech API rate (~0.75..1.45)
    speech_rate = max(0.6, min(1.6, round(float(rate_wpm) / 165.0, 2)))
    speech_vol = max(0.0, min(1.0, round(float(volume), 2)))

    payload_text = json.dumps(cleaned)
    components.html(
        f"""
        <script>
        (function() {{
            try {{
                if (!('speechSynthesis' in window)) return;
                const utter = new SpeechSynthesisUtterance({payload_text});
                utter.rate = {speech_rate};
                utter.volume = {speech_vol};
                utter.lang = 'en-US';
                window.speechSynthesis.cancel();
                window.speechSynthesis.speak(utter);
            }} catch (e) {{
                // Browser blocked autoplay speech until user interacts
            }}
        }})();
        </script>
        """,
        height=0,
        width=0,
    )
