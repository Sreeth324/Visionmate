"""Independent offline text-to-speech service powered by pyttsx3.

Designed to be shared across VisionAssist AI modules:
- Phase 1: Obstacle Detection announcements.
- Phase 2: Hand Gesture-to-Speech output.

Runs all speech synthesis inside a dedicated background worker thread with
Windows COM initialization so the Streamlit UI and CV pipeline never block.
"""

from __future__ import annotations

import itertools
import logging
import queue
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from config.settings import VoiceConfig

logger = logging.getLogger(__name__)


@dataclass(order=True)
class _QueuedSpeech:
    """Internal priority queue item (lower sort_priority speaks first)."""

    sort_priority: int
    sequence: int
    request: "SpeechRequest" = field(compare=False)


@dataclass
class SpeechRequest:
    """A single utterance request submitted to VoiceAssistant."""

    text: str
    priority: int = 50  # Higher value = higher urgency (0..100)
    dedup_key: Optional[str] = None
    bypass_duplicate_cooldown: bool = False
    bypass_global_cooldown: bool = False
    source_module: str = "system"
    created_at: float = field(default_factory=time.monotonic)


class VoiceAssistant:
    """Thread-safe offline TTS service with cooldowns and duplicate suppression."""

    def __init__(
        self,
        config: Optional[VoiceConfig] = None,
        *,
        enable_local_tts: bool = True,
    ) -> None:
        self.config = config or VoiceConfig()
        self._enable_local_tts = bool(enable_local_tts)
        self._lock = threading.Lock()
        self._queue: queue.PriorityQueue[_QueuedSpeech] = queue.PriorityQueue()
        self._seq_counter = itertools.count()
        self._stop_event = threading.Event()
        self._worker: Optional[threading.Thread] = None

        self._available: bool = True
        self._speaking: bool = False
        self._last_error: str = ""
        self._last_announcement: str = ""
        self._last_announcement_time: Optional[datetime] = None
        self._last_spoken_at: float = 0.0
        self._last_key_spoken_at: dict[str, float] = {}
        self._available_voices: list[tuple[str, str]] = []
        self._recent_announcements: list[tuple[str, str, str]] = []  # (HH:MM:SS, source, text)

        if self._enable_local_tts:
            self._probe_engine()
            self._start_worker()
        else:
            # Cloud / browser mode: announcements are spoken client-side via Web Speech API
            self._available = True
            self._last_error = ""

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------
    @property
    def enabled(self) -> bool:
        with self._lock:
            return self.config.enabled

    @property
    def is_available(self) -> bool:
        with self._lock:
            return self._available

    @property
    def is_speaking(self) -> bool:
        with self._lock:
            return self._speaking

    @property
    def last_announcement(self) -> str:
        with self._lock:
            return self._last_announcement

    @property
    def last_announcement_time(self) -> Optional[datetime]:
        with self._lock:
            return self._last_announcement_time

    @property
    def last_error(self) -> str:
        with self._lock:
            return self._last_error

    @property
    def available_voices(self) -> list[tuple[str, str]]:
        with self._lock:
            return list(self._available_voices)

    @property
    def recent_announcements(self) -> list[tuple[str, str, str]]:
        with self._lock:
            return list(self._recent_announcements)

    # ------------------------------------------------------------------
    # Initialization & Worker
    # ------------------------------------------------------------------
    def _init_com(self) -> bool:
        """Initialize Windows COM apartment on the calling thread when available."""
        if not sys.platform.startswith("win"):
            return False
        try:
            import pythoncom

            pythoncom.CoInitialize()
            return True
        except Exception:
            return False

    def _uninit_com(self, initialized: bool) -> None:
        if not initialized:
            return
        try:
            import pythoncom

            pythoncom.CoUninitialize()
        except Exception:
            pass

    def _probe_engine(self) -> None:
        """Verify pyttsx3 is importable and collect available system voices."""
        try:
            import pyttsx3  # noqa: F401
        except ImportError as exc:
            with self._lock:
                self._available = False
                self._last_error = f"pyttsx3 not installed: {exc}"
            return

        # Probe voices inside a short-lived thread with clean COM init
        def _discover() -> None:
            com_init = self._init_com()
            try:
                import pyttsx3

                engine = pyttsx3.init()
                voices = engine.getProperty("voices") or []
                parsed = [(str(v.id), str(v.name)) for v in voices]
                try:
                    engine.stop()
                except Exception:
                    pass
                with self._lock:
                    self._available = True
                    self._available_voices = parsed
                    self._last_error = ""
            except Exception as exc:
                logger.warning("TTS initialization probe failed: %s", exc)
                with self._lock:
                    self._available = False
                    self._last_error = f"Voice engine unavailable: {exc}"
            finally:
                self._uninit_com(com_init)

        t = threading.Thread(target=_discover, name="VisionAssist-TTSProbe", daemon=True)
        t.start()
        t.join(timeout=3.0)

    def _start_worker(self) -> None:
        if self._worker is not None and self._worker.is_alive():
            return
        self._stop_event.clear()
        self._worker = threading.Thread(
            target=self._worker_loop,
            name="VisionAssist-VoiceWorker",
            daemon=True,
        )
        self._worker.start()

    def _worker_loop(self) -> None:
        com_init = self._init_com()
        try:
            while not self._stop_event.is_set():
                try:
                    item = self._queue.get(timeout=0.25)
                except queue.Empty:
                    continue

                req = item.request
                if not self.enabled:
                    self._queue.task_done()
                    continue

                # Drop stale obstacle announcements sitting too long in queue
                if not req.bypass_global_cooldown and (time.monotonic() - req.created_at) > 4.5:
                    self._queue.task_done()
                    continue

                self._speak_blocking(req)
                self._queue.task_done()
        finally:
            self._uninit_com(com_init)

    def _speak_blocking(self, req: SpeechRequest) -> None:
        """Synthesize one utterance safely inside the dedicated TTS thread.

        Creating a fresh SAPI5 engine instance per utterance avoids well-known
        Windows pyttsx3 deadlocks where a reused `runAndWait()` silently hangs
        after the first spoken phrase.
        """
        with self._lock:
            rate = int(self.config.rate)
            volume = max(0.0, min(1.0, float(self.config.volume)))
            voice_id = self.config.voice_id
            self._speaking = True

        engine = None
        try:
            import pyttsx3

            engine = pyttsx3.init()
            engine.setProperty("rate", rate)
            engine.setProperty("volume", volume)
            if voice_id:
                try:
                    engine.setProperty("voice", voice_id)
                except Exception:
                    pass

            engine.say(req.text)
            engine.runAndWait()

            now_mono = time.monotonic()
            now_wall = datetime.now()
            with self._lock:
                self._available = True
                self._last_error = ""
                self._last_announcement = req.text
                self._last_announcement_time = now_wall
                self._last_spoken_at = now_mono
                if req.dedup_key:
                    self._last_key_spoken_at[req.dedup_key] = now_mono
                self._recent_announcements.insert(
                    0, (now_wall.strftime("%H:%M:%S"), req.source_module, req.text)
                )
                del self._recent_announcements[15:]
        except Exception as exc:
            logger.warning("TTS synthesis failed for '%s': %s", req.text, exc)
            with self._lock:
                self._last_error = f"TTS error: {exc}"
        finally:
            if engine is not None:
                try:
                    engine.stop()
                except Exception:
                    pass
                del engine
            with self._lock:
                self._speaking = False

    # ------------------------------------------------------------------
    # Public API (Reusable by Gesture-to-Speech and any future module)
    # ------------------------------------------------------------------
    def speak(
        self,
        text: str,
        *,
        priority: int = 50,
        dedup_key: Optional[str] = None,
        bypass_duplicate_cooldown: bool = False,
        bypass_global_cooldown: bool = False,
        source_module: str = "system",
    ) -> bool:
        """Queue text for spoken output if enabled and allowed by cooldown rules.

        Returns True if the announcement was accepted into the queue.
        """
        cleaned = (text or "").strip()
        if not cleaned:
            return False

        now = time.monotonic()
        with self._lock:
            if not self.config.enabled:
                return False

            if not bypass_global_cooldown:
                if (now - self._last_spoken_at) < self.config.global_cooldown_seconds:
                    return False

            key = (dedup_key or cleaned).lower()
            last_for_key = self._last_key_spoken_at.get(key)
            if last_for_key is not None:
                cooldown = (
                    self.config.escalation_cooldown_seconds
                    if bypass_duplicate_cooldown
                    else self.config.duplicate_cooldown_seconds
                )
                if (now - last_for_key) < cooldown:
                    return False

            # Reserve cooldown immediately so rapid bursts cannot enqueue duplicates
            self._last_key_spoken_at[key] = now
            if not bypass_global_cooldown:
                self._last_spoken_at = now
            max_q = max(1, int(self.config.max_queue_size))

            if not self._enable_local_tts:
                now_wall = datetime.now()
                self._last_announcement = cleaned
                self._last_announcement_time = now_wall
                self._recent_announcements.insert(
                    0, (now_wall.strftime("%H:%M:%S"), source_module, cleaned)
                )
                del self._recent_announcements[15:]
                return True

        # Trim oldest/lowest-priority entries if queue grows beyond max_q
        while self._queue.qsize() >= max_q:
            try:
                _ = self._queue.get_nowait()
                self._queue.task_done()
            except queue.Empty:
                break

        req = SpeechRequest(
            text=cleaned,
            priority=priority,
            dedup_key=key,
            bypass_duplicate_cooldown=bypass_duplicate_cooldown,
            bypass_global_cooldown=bypass_global_cooldown,
            source_module=source_module,
            created_at=now,
        )
        self._queue.put(
            _QueuedSpeech(
                sort_priority=-int(priority),
                sequence=next(self._seq_counter),
                request=req,
            )
        )
        return True

    def test_speak(self, text: str = "VisionAssist AI voice assistant is ready.") -> bool:
        """Speak a manual test phrase, bypassing cooldowns."""
        return self.speak(
            text,
            priority=100,
            dedup_key=f"__voice_test_{next(self._seq_counter)}__",
            bypass_duplicate_cooldown=True,
            bypass_global_cooldown=True,
            source_module="voice_test",
        )

    def update_config(
        self,
        *,
        enabled: Optional[bool] = None,
        rate: Optional[int] = None,
        volume: Optional[float] = None,
        global_cooldown_seconds: Optional[float] = None,
        duplicate_cooldown_seconds: Optional[float] = None,
        voice_id: Optional[str] = None,
    ) -> None:
        """Update voice settings dynamically at runtime."""
        with self._lock:
            if enabled is not None:
                self.config.enabled = bool(enabled)
            if rate is not None:
                self.config.rate = max(90, min(280, int(rate)))
            if volume is not None:
                self.config.volume = max(0.0, min(1.0, float(volume)))
            if global_cooldown_seconds is not None:
                self.config.global_cooldown_seconds = max(0.5, min(15.0, float(global_cooldown_seconds)))
            if duplicate_cooldown_seconds is not None:
                self.config.duplicate_cooldown_seconds = max(1.5, min(30.0, float(duplicate_cooldown_seconds)))
            if voice_id is not None:
                self.config.voice_id = voice_id if voice_id else None

        if enabled is False:
            self.clear_queue()

    def clear_queue(self) -> None:
        """Discard pending queued utterances."""
        while True:
            try:
                self._queue.get_nowait()
                self._queue.task_done()
            except queue.Empty:
                break

    def shutdown(self) -> None:
        """Stop the background voice worker cleanly."""
        self._stop_event.set()
        self.clear_queue()
        if self._worker is not None and self._worker.is_alive():
            self._worker.join(timeout=2.0)

