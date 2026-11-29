"""Listen (the robot's mic, live, with a local transcript) and Talk (a voice conversation).

Both run on plain threads and report through an `emit(dict)` callback; the web layer turns
those into WebSocket messages. They share the process's AudioHub (one mic stream) and one
lazily loaded whisper model.

Listen messages: {"type": "audio", "rate": 16000, "pcm16": <base64>} every ~100 ms,
{"type": "level", "rms": ...}, {"type": "transcript", "text": ..., "final": true},
{"type": "error", "code": "no_mic" | "no_stt", "message": ...}.

Talk events: {"type": "state", "state": "starting|listening|thinking|speaking|stopped"},
{"type": "heard", "text"}, {"type": "reply", "text"}, {"type": "action", "name", "args"},
{"type": "error", "code": "no_key|no_mic|no_stt|brain", "message"}.
"""

from __future__ import annotations

import base64
import logging
import queue
import re
import threading
import time
from collections.abc import Callable

import numpy as np

from .. import voice
from ..audiohub import MicStream

log = logging.getLogger("reachy.dashboard.live")

Emit = Callable[[dict], None]
_WORDS = re.compile(r"[A-Za-z0-9]")


class SharedSTT(voice.STTPool):
    """The process's whisper models, shared by Listen, Talk, AI mode and "Teach me my name":
    the light wake model and the conversation model (the `stt_model` setting), each loaded on
    first use, used one call at a time. `SharedSTT(factory)`: a factory taking a model name, or
    none (one model for everything, as in the tests)."""

    def __init__(self, factory=None, settings=None):
        def setting():
            try:
                return settings.get("stt_model") if settings is not None else None
            except (KeyError, AttributeError):
                return None

        super().__init__(factory, setting)


def pcm16_b64(x: np.ndarray) -> str:
    return base64.b64encode((np.clip(x, -1.0, 1.0) * 32767).astype("<i2").tobytes()).decode("ascii")


# --- listen ---------------------------------------------------------------------------------
class ListenSession:
    """Streams the mic as 16 kHz PCM16 chunks with levels, and whisper transcripts per utterance."""

    def __init__(self, hub, stt: Callable[[np.ndarray], str], emit: Emit, chunk_s: float = 0.1,
                 vad_factory: Callable[[], voice.EnergyVAD] = voice.EnergyVAD):
        self.hub = hub
        self.stt = stt
        self.emit = emit
        self.chunk = int(16000 * chunk_s)
        self._vad_factory = vad_factory
        self._stop = threading.Event()
        self._utts: queue.Queue = queue.Queue()
        self._threads: list[threading.Thread] = []

    def start(self) -> "ListenSession":
        for target, name in ((self._run, "listen"), (self._transcribe, "listen-stt")):
            t = threading.Thread(target=target, name=name, daemon=True)
            t.start()
            self._threads.append(t)
        return self

    def stop(self, wait: bool = True) -> None:
        self._stop.set()
        if wait:
            for t in self._threads:
                t.join(timeout=2)

    def _run(self) -> None:
        try:
            ms = MicStream(self.hub)
        except Exception as e:
            self.emit({"type": "error", "code": "no_mic", "message": str(e)})
            self._stop.set()
            return
        vad = self._vad_factory()
        buf, n = [], 0
        try:
            while not self._stop.is_set():
                blk = ms.read(0.5)
                if blk.size == 0:
                    continue
                utt = vad.feed(blk)
                if utt is not None:
                    self._utts.put(utt)
                buf.append(blk)
                n += blk.size
                if n >= self.chunk:
                    x = np.concatenate(buf)
                    buf, n = [], 0
                    self.emit({"type": "audio", "rate": 16000, "pcm16": pcm16_b64(x)})
                    self.emit({"type": "level", "rms": round(float(np.sqrt(np.mean(x.astype(np.float64) ** 2))), 4)})
        finally:
            ms.close()

    def _transcribe(self) -> None:
        while not self._stop.is_set():
            try:
                utt = self._utts.get(timeout=0.3)
            except queue.Empty:
                continue
            try:
                text = self.stt(utt).strip()
            except Exception as e:  # faster-whisper missing or failed: audio keeps flowing
                log.warning("transcription failed: %s", e)
                self.emit({"type": "error", "code": "no_stt", "message": f"speech-to-text unavailable: {e}"})
                return
            if _WORDS.search(text):
                self.emit({"type": "transcript", "text": text, "final": True})


# --- talk -----------------------------------------------------------------------------------
class NoKey(RuntimeError):
    pass


CAMERA_TOOL = voice._tool("look_with_camera", "See what your eye (the camera) sees right now, as a picture.",
                          {}, [])


def move_tool(names: list[str]) -> dict:
    return voice._tool(
        "play_move",
        "Play one of your recorded emotions or dances (head, antennas and body together). "
        "Available: " + ", ".join(names) + ".",
        {"name": {"type": "string", "description": "the move's name, exactly as listed"}}, ["name"])


def default_brain_factory(api_key: str, system: str, tools: list[dict], followup: set[str]):
    import anthropic  # the `voice` extra

    return voice.ClaudeBrain(client=anthropic.Anthropic(api_key=api_key), system=system, tools=tools,
                             followup_tools=followup)


class TalkManager:
    """One conversation at a time: listen -> whisper -> Claude -> speak, with motions through the
    dashboard's Controller (so Stop cancels them and the status shows them)."""

    def __init__(self, ctl, hub_get: Callable[[], object], stt: Callable[[np.ndarray], str], settings,
                 camera=None, brain_factory=default_brain_factory,
                 vad_factory: Callable[[], voice.EnergyVAD] = voice.EnergyVAD,
                 move_names: Callable[[], list[str]] | None = None):
        self.ctl = ctl
        self._hub_get = hub_get
        self.stt = stt
        self.settings = settings
        self.camera = camera
        self.brain_factory = brain_factory
        self._vad_factory = vad_factory
        self._move_names = move_names or _available_moves
        self.state = "stopped"
        self._subs: list[Emit] = []
        self._subs_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._motions: queue.Queue = queue.Queue()
        self._lock = threading.Lock()

    # --- events -------------------------------------------------------------------------
    def subscribe(self, emit: Emit) -> Callable[[], None]:
        with self._subs_lock:
            self._subs.append(emit)
        emit({"type": "state", "state": self.state})

        def unsubscribe():
            with self._subs_lock:
                if emit in self._subs:
                    self._subs.remove(emit)
        return unsubscribe

    def _emit(self, msg: dict) -> None:
        with self._subs_lock:
            subs = list(self._subs)
        for s in subs:
            try:
                s(msg)
            except Exception:
                log.exception("talk event subscriber failed")

    def _set_state(self, state: str) -> None:
        if state != self.state:
            self.state = state
            self._emit({"type": "state", "state": state})

    # --- start / stop -------------------------------------------------------------------
    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        """Start talking. Raises NoKey without an API key (and says so on the event stream)."""
        with self._lock:
            if self.running:
                return
            key = self.settings.api_key
            if not key:
                self._emit({"type": "error", "code": "no_key",
                            "message": "Add an Anthropic API key in Settings to talk with the robot."})
                raise NoKey("no API key")
            self._stop.clear()
            self._set_state("starting")
            self._thread = threading.Thread(target=self._run, args=(key,), name="talk", daemon=True)
            self._thread.start()

    def stop(self, wait: float = 3.0) -> None:
        self._stop.set()
        t = self._thread
        if t is not None and t is not threading.current_thread():
            t.join(timeout=wait)

    # --- the loop -----------------------------------------------------------------------
    def _run(self, key: str) -> None:
        ms = None
        motion = threading.Thread(target=self._motion_worker, name="talk-motions", daemon=True)
        motion.start()
        try:
            try:
                ms = MicStream(self._hub_get())
            except Exception as e:
                self._emit({"type": "error", "code": "no_mic", "message": str(e)})
                return
            names = self._move_names()
            tools = list(voice.TOOLS) + ([move_tool(names)] if names else []) + \
                ([CAMERA_TOOL] if self.camera is not None else [])
            try:
                brain = self.brain_factory(key, self.settings.system_prompt(), tools, {"look_with_camera"})
            except Exception as e:
                self._emit({"type": "error", "code": "brain", "message": f"could not start the AI: {e}"})
                return
            vad = self._vad_factory()
            while not self._stop.is_set():
                self._set_state("listening")
                ms.flush()
                vad.reset()
                utt = None
                while not self._stop.is_set():
                    blk = ms.read(0.3)
                    if blk.size and (utt := vad.feed(blk)) is not None:
                        break
                if self._stop.is_set() or utt is None:
                    break
                self._set_state("thinking")
                try:
                    text = self._transcribe(utt)
                except Exception as e:
                    self._emit({"type": "error", "code": "no_stt", "message": f"speech-to-text unavailable: {e}"})
                    return
                if not _WORDS.search(text):
                    continue
                self._emit({"type": "heard", "text": text})
                if voice.GOODBYE.search(text):
                    self._act("antennas_sad", {})
                    self._say("Goodbye! Talk to you soon.")
                    break
                brain.respond(text, self._say, self._act)
        except Exception as e:
            log.exception("talk failed")
            self._emit({"type": "error", "code": "brain", "message": str(e)})
        finally:
            self._stop.set()
            if ms is not None:
                ms.close()
            motion.join(timeout=1)
            self._set_state("stopped")

    def _transcribe(self, utt: np.ndarray) -> str:
        """The conversation model, with the robot's name (and learned aliases) as the hint."""
        from ..ai.presence import whisper_hint

        try:
            name = self.settings.get("name") or "Reachy"
            aliases = self.settings.get("name_aliases") or []
        except (KeyError, AttributeError, TypeError):
            name, aliases = "Reachy", []
        prompt, hotwords = whisper_hint(str(name), list(aliases), "conversation")
        return (voice.transcribe(self.stt, utt, prompt=prompt, hotwords=hotwords, purpose="conversation")
                or "").strip()

    def _say(self, text: str) -> None:
        text = voice.clean_for_speech(text)
        if not text or self._stop.is_set():
            return
        self._emit({"type": "reply", "text": text})
        self._set_state("speaking")
        try:
            self._hub_get().say(text, voice=self.settings.get("voice") or None, stop=self._stop)
        except Exception as e:
            log.warning("speaking failed: %s", e)
        self._set_state("thinking")

    def _act(self, name: str, args: dict | None) -> tuple:
        args = dict(args or {})
        self._emit({"type": "action", "name": name, "args": args})
        ctl = self.ctl
        if name == "look_with_camera":
            if self.camera is None:
                return "no camera", True
            try:
                jpg = self.camera.jpeg(timeout=5.0)
            except Exception as e:
                return f"the camera is not working: {e}", True
            return [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                 "data": base64.b64encode(jpg).decode("ascii")}},
                    {"type": "text", "text": "This is what your eye sees right now."}], False
        try:
            if name == "play_move":
                move = str(args.get("name", ""))
                if move not in set(self._move_names()):
                    return f"no move called {move!r}", True
                self._motions.put(lambda: ctl.play_move(move))
            elif name == "look":
                yaw, pitch = float(args.get("yaw_deg", 0.0)), float(args.get("pitch_deg", 0.0))
                self._motions.put(lambda: ctl.run_fn("look", lambda m: voice.look(m, yaw, pitch)))
            elif name == "tilt":
                side = args.get("side", "right")
                if side not in ("left", "right"):
                    return f"side must be left or right, not {side!r}", True
                s = 1 if side == "right" else -1
                self._motions.put(lambda: ctl.run_fn("tilt", lambda m: voice.BEHAVIORS["tilt"](m, side=s)))
            elif name in voice._BEHAVIOR_TOOLS:
                self._motions.put(lambda: ctl.run(name))
            else:
                return f"unknown motion {name!r}", True
        except (TypeError, ValueError) as e:
            return f"could not start {name}: {e}", True
        return f"{name} started", False

    def _motion_worker(self) -> None:
        """Start queued motions one after another, each once the robot is free."""
        from .controller import Busy

        while not (self._stop.is_set() and self._motions.empty()):
            try:
                start = self._motions.get(timeout=0.2)
            except queue.Empty:
                continue
            if self._stop.is_set():
                continue
            self.ctl.wait(timeout=15)
            try:
                start()
            except Busy as e:
                log.info("talk motion skipped: busy (%s)", e)
            except Exception:
                log.exception("talk motion failed")


def _available_moves() -> list[str]:
    try:
        from .. import moves as M

        return sorted(m["name"] for m in M.catalog(download=False))
    except Exception:
        return []


__all__ = ["ListenSession", "NoKey", "SharedSTT", "TalkManager", "pcm16_b64"]
