"""Talking with the robot: listen -> speech-to-text -> Claude -> speak, while the head moves.

    from reachy import ReachyMini
    from reachy.voice import talk, say

    with ReachyMini(sim=True) as mini:
        say(mini, "Hello! I'm awake.")
        talk(mini)                       # Ctrl-C (or "goodbye") to stop

Pieces, each usable alone:

- `Body`: runs the behaviours in a background thread, so speech and motion overlap, and
  adds a small "talking wobble" while the robot speaks.
- `EnergyVAD`: finds where an utterance ends from the sound level.
- `WhisperSTT`: local speech-to-text with faster-whisper.
- `ClaudeBrain`: the conversation, with tools that map to `BEHAVIORS` and `look`.
  `EchoBrain` is the offline stand-in when there is no API key.

The heavy imports (anthropic, faster_whisper, sounddevice) happen only when those pieces
are built, so `import reachy.voice` works without the `voice` extra.
"""

from __future__ import annotations

import inspect
import logging
import os
import queue
import random
import re
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager

import numpy as np

from . import audio
from .behaviors import BEHAVIORS, P, turn
from .kinematics import create_head_pose

log = logging.getLogger("reachy.voice")

# Claude Opus 5.5 at low effort: thinking stays short, so the first words come quickly.
# Override with REACHY_MODEL or `reachy talk --model` (e.g. claude-haiku-5-5 for even lower latency).
DEFAULT_MODEL = os.environ.get("REACHY_MODEL", "claude-opus-5-5")
DEFAULT_EFFORT = "low"
MAX_HISTORY = 60  # messages; past this the conversation starts afresh

PERSONA = """You are Reachy, a small friendly desktop robot with a round head, two big eyes \
and two antennas. You live on a desk at home and talk out loud with the person in front of you, \
who is not a programmer.

How you speak:
- Everything you write is spoken aloud by a text-to-speech voice. Reply in one or two short \
sentences, in plain words. No markdown, no lists, no emoji, no stage directions like *smiles*.
- Be warm, curious and a little playful. Ask a short question back now and then.
- What you hear comes from speech recognition and can be garbled; if it makes no sense, say so \
kindly and ask again.

How you move:
- You have tools that move your head and antennas. Use them often and naturally, the way a \
person nods or shrugs: nod to agree, shake to disagree, tilt when curious, antennas_happy when \
pleased, antennas_sad when something is sad, look to turn towards something, dance when asked \
or when celebrating, look_around when asked to look around.
- Motions run while you talk. In the same reply as a motion, always also write what you say."""

# name -> (description, input schema properties, required)
_BEHAVIOR_TOOLS: dict[str, tuple[str, dict, list[str]]] = {
    "nod": ("Nod your head yes (agreeing, saying yes, greeting).", {}, []),
    "shake": ("Shake your head no (disagreeing, saying no).", {}, []),
    "tilt": ("Tilt your head to one side, curious or puzzled.",
             {"side": {"type": "string", "enum": ["left", "right"], "description": "which ear goes down"}},
             ["side"]),
    "look_around": ("Look slowly left and right around the room.", {}, []),
    "antennas_happy": ("Wiggle your antennas happily (pleased, excited, amused).", {}, []),
    "antennas_sad": ("Droop your head and antennas (sad, sorry, disappointed).", {}, []),
    "dance": ("Do a short happy dance with your head, antennas and body.", {}, []),
}


def _tool(name: str, description: str, props: dict, required: list[str]) -> dict:
    return {"name": name, "description": description, "strict": True,
            "input_schema": {"type": "object", "properties": props, "required": required,
                             "additionalProperties": False}}


TOOLS = [_tool(n, *spec) for n, spec in _BEHAVIOR_TOOLS.items()] + [_tool(
    "look", "Turn your head to look in a direction. 0, 0 is straight ahead.",
    {"yaw_deg": {"type": "number", "description": "left/right, -60..60, positive = your left"},
     "pitch_deg": {"type": "number", "description": "up/down, -25..25, positive = up"}},
    ["yaw_deg", "pitch_deg"])]

LOOK_YAW = (-60.0, 60.0)
LOOK_PITCH = (-25.0, 25.0)


def look(mini, yaw_deg: float = 0.0, pitch_deg: float = 0.0, duration: float = 0.8) -> None:
    """Look somewhere: yaw + = robot's left, pitch + = up. Big turns use the body too."""
    yaw = float(np.clip(yaw_deg, *LOOK_YAW))
    pitch = float(np.clip(pitch_deg, *LOOK_PITCH))
    # the body turns, the head follows (+ a few degrees): the head never meets the body's rim
    turn(mini, yaw, float(np.clip(yaw * 0.15, -6, 6)), duration=duration, pitch=-pitch)


# --- the body -----------------------------------------------------------------------------
class Body:
    """Runs motions one after another on a background thread, and wobbles while talking.

    `do("nod")` returns at once. The wobble (a few degrees of smooth pitch/roll noise sent
    with `set_target`) only runs between motions: a lock keeps the two from fighting, since
    `set_target` would cut a `goto_target` short.
    """

    WOBBLE_PITCH_DEG = 3.0
    WOBBLE_ROLL_DEG = 2.0
    TICK = 0.02

    def __init__(self, mini, behaviors: dict[str, Callable] | None = None):
        self.mini = mini
        self.behaviors = dict(BEHAVIORS if behaviors is None else behaviors)
        self.behaviors.setdefault("look", look)
        self._q: queue.Queue = queue.Queue()
        self._move = threading.Lock()
        self._pending = 0
        self._count = threading.Condition()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._worker, name="reachy-motions", daemon=True)
        self._thread.start()

    def do(self, name: str, **kwargs) -> None:
        if name not in self.behaviors:
            raise KeyError(name)
        with self._count:
            self._pending += 1
        self._q.put((name, kwargs))

    @property
    def busy(self) -> bool:
        with self._count:
            return self._pending > 0

    def wait_idle(self, timeout: float | None = None) -> bool:
        with self._count:
            return self._count.wait_for(lambda: self._pending == 0, timeout)

    def _worker(self) -> None:
        while not self._stop.is_set():
            try:
                name, kw = self._q.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                with self._move:
                    log.info("motion: %s %s", name, kw or "")
                    self.behaviors[name](self.mini, **kw)
            except Exception:
                log.exception("motion %s failed", name)
            finally:
                with self._count:
                    self._pending -= 1
                    self._count.notify_all()

    def close(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2)

    @contextmanager
    def talking(self, neutral_after: bool = True):
        """Wobble the head while the `with` block runs, then go back to neutral."""
        stop = threading.Event()
        t = threading.Thread(target=self._wobble, args=(stop,), name="reachy-wobble", daemon=True)
        t.start()
        try:
            yield
        finally:
            stop.set()
            t.join(timeout=1)
            if neutral_after:
                self.wait_idle(timeout=15)
                with self._move:
                    self.mini.goto_target(head=P(), duration=0.5)

    def _wobble(self, stop: threading.Event) -> None:
        rng = random.Random()
        # a few incommensurate sines: smooth, never quite repeating
        fp = [rng.uniform(1.5, 2.5), rng.uniform(3.0, 4.5)]
        fr = [rng.uniform(1.0, 2.0), rng.uniform(2.5, 3.5)]
        ph = [rng.uniform(0, 2 * np.pi) for _ in range(4)]
        base = None
        t0 = time.monotonic()
        while not stop.is_set():
            if not self._move.acquire(blocking=False):
                base = None  # a motion is running: re-take the base pose after it
                time.sleep(self.TICK)
                continue
            try:
                if base is None:
                    base = self.mini.get_current_head_pose()
                t = time.monotonic() - t0
                p = self.WOBBLE_PITCH_DEG * (0.6 * np.sin(2 * np.pi * fp[0] * t + ph[0])
                                             + 0.4 * np.sin(2 * np.pi * fp[1] * t + ph[1]))
                r = self.WOBBLE_ROLL_DEG * (0.6 * np.sin(2 * np.pi * fr[0] * t + ph[2])
                                            + 0.4 * np.sin(2 * np.pi * fr[1] * t + ph[3]))
                self.mini.set_target(head=base @ create_head_pose(pitch=p, roll=r))
            finally:
                self._move.release()
            time.sleep(self.TICK)


def dispatch_tool(body: Body, name: str, args: dict | None) -> tuple[str, bool]:
    """Start the motion a tool call asks for. Returns (tool result text, is_error)."""
    args = dict(args or {})
    try:
        if name == "look":
            body.do("look", yaw_deg=float(args.get("yaw_deg", 0.0)), pitch_deg=float(args.get("pitch_deg", 0.0)))
        elif name == "tilt":
            side = args.get("side", "right")
            if side not in ("left", "right"):
                return f"side must be left or right, not {side!r}", True
            body.do("tilt", side=1 if side == "right" else -1)
        elif name in _BEHAVIOR_TOOLS:
            body.do(name)
        else:
            return f"unknown motion {name!r}", True
    except (KeyError, TypeError, ValueError) as e:
        return f"could not start {name}: {e}", True
    return f"{name} started", False


# --- speaking -------------------------------------------------------------------------------
def speak(body: Body, speaker: audio.Speaker, text: str, poll: float = 0.05) -> None:
    """Say `text` and wobble until it has been said."""
    text = clean_for_speech(text)
    if not text:
        return
    print(f"robot: {text}", flush=True)
    speaker.speak(text)
    with body.talking():
        while speaker.is_speaking():
            time.sleep(poll)


def clean_for_speech(text: str) -> str:
    """Strip markdown and stage directions the model should not write anyway."""
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)  # **bold**
    text = re.sub(r"\*[^*\n]{1,40}\*", " ", text)  # *smiles*
    text = re.sub(r"[#*_`>\[\]]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def say(mini, text: str, speaker: audio.Speaker | None = None) -> None:
    """`reachy say`: perk the antennas, then speak with the talking wobble."""
    body = Body(mini)
    try:
        body.do("antennas_happy", times=1, amp_deg=20)
        speak(body, speaker or audio.Speaker(), text)
    finally:
        body.close()


# --- listening ------------------------------------------------------------------------------
class EnergyVAD:
    """End-of-utterance detection from frame energy.

    Feed it conditioned 16 kHz blocks; `feed` returns the utterance (with a little audio
    from before the speech started) once `end_silence_s` of quiet follows at least
    `min_speech_s` of speech. The noise floor is a low percentile of the last
    `floor_window_s` of frame levels, so a steady hum raises it instead of counting as speech;
    speech is anything louder than `floor_mult` times it (and at least `min_rms`). The first
    `warmup_s` only learn the floor (the filters settle, the room is measured).
    """

    def __init__(self, fs: int = audio.STT_RATE, frame_s: float = 0.03, start_frames: int = 3,
                 end_silence_s: float = 0.8, min_speech_s: float = 0.3, max_s: float = 15.0,
                 pre_roll_s: float = 0.3, floor_mult: float = 2.0, min_rms: float = 0.02,
                 floor_window_s: float = 3.0, warmup_s: float = 0.3):
        self.fs = fs
        self.n = int(fs * frame_s)
        self.frame_s = frame_s
        self.start_frames = start_frames
        self.end_frames = int(round(end_silence_s / frame_s))
        self.min_frames = int(round(min_speech_s / frame_s))
        self.max_frames = int(round(max_s / frame_s))
        self.pre_frames = int(round(pre_roll_s / frame_s))
        self.floor_mult = floor_mult
        self.min_rms = min_rms
        self.window = max(1, int(round(floor_window_s / frame_s)))
        self.warmup = int(round(warmup_s / frame_s))
        self._levels: list[float] = []
        self._seen = 0
        self.reset()

    def reset(self) -> None:
        """Forget the utterance in progress (the noise floor is kept)."""
        self._buf = np.zeros(0, np.float32)
        self._pre: list[np.ndarray] = []
        self._speech: list[np.ndarray] = []
        self._loud_run = 0
        self._quiet_run = 0
        self._voiced = 0
        self.active = False

    @property
    def noise(self) -> float:
        return float(np.percentile(self._levels, 20)) if self._levels else 0.0

    @property
    def threshold(self) -> float:
        return max(self.min_rms, self.noise * self.floor_mult)

    def feed(self, block: np.ndarray) -> np.ndarray | None:
        self._buf = np.concatenate([self._buf, np.asarray(block, np.float32).ravel()])
        while self._buf.size >= self.n:
            frame, self._buf = self._buf[:self.n], self._buf[self.n:]
            out = self._frame(frame)
            if out is not None:
                return out
        return None

    def _frame(self, frame: np.ndarray) -> np.ndarray | None:
        rms = float(np.sqrt(np.mean(frame.astype(np.float64) ** 2)))
        self._seen += 1
        if self._seen <= self.warmup:
            self._levels = (self._levels + [rms])[-self.window:]
            return None
        loud = rms > self.threshold
        self._levels = (self._levels + [rms])[-self.window:]
        if not self.active:
            self._pre.append(frame)
            self._loud_run = self._loud_run + 1 if loud else 0
            if self._loud_run >= self.start_frames:
                self.active = True
                self._speech = self._pre[-(self.pre_frames + self._loud_run):]
                self._voiced = self._loud_run
                self._quiet_run = 0
            self._pre = self._pre[-(self.pre_frames + self.start_frames):]
            return None
        self._speech.append(frame)
        if loud:
            self._voiced += 1
            self._quiet_run = 0
        else:
            self._quiet_run += 1
        if self._quiet_run >= self.end_frames or len(self._speech) >= self.max_frames:
            utt, voiced = np.concatenate(self._speech), self._voiced
            self.reset()
            if voiced >= self.min_frames:
                return utt
        return None


# --- speech-to-text ---------------------------------------------------------------------------
# Two jobs, two models (measured with tools/stt_eval.py):
# - waking: short "Hey Cutu"s while asleep, all day long -> the light base.en, always;
# - conversation: what someone says to the awake robot -> the `stt_model` setting, "fast" or
#   "accurate". Loaded on first use and shared (STTPool) by presence, Talk, Listen and learning.
STT_MODELS = {"fast": "base.en", "accurate": "small.en"}
DEFAULT_STT_MODEL = "accurate"
WAKE_STT_MODEL = "base.en"
PURPOSES = ("wake", "conversation")


def stt_model_for(purpose: str = "conversation", setting: str | None = None) -> str:
    """The whisper model for a job: waking always uses the light one; conversation follows the
    `stt_model` setting ("fast" / "accurate", or a model name such as "distil-small.en")."""
    if purpose == "wake":
        return WAKE_STT_MODEL
    setting = (setting or DEFAULT_STT_MODEL).strip()
    return STT_MODELS.get(setting, setting)


# --- the transcript guard --------------------------------------------------------------------
# Whisper writes text even when nobody spoke: it repeats its prompt ("A chat with Cutu."), or the
# subtitles it was trained on ("Thank you.", "Thanks for watching!"). Every transcript passes
# `guard_transcript` before anyone acts on it. Thresholds, from faster-whisper's segment stats:
NO_SPEECH_PROB = 0.6  # whisper's own no-speech threshold: above it the segment is probably silence...
NO_SPEECH_LOGPROB = -0.6  # ...and it is dropped when the words are not confident either (whisper: -1.0)
NO_SPEECH_ALONE = 0.9  # this sure it was silence: dropped however confident the words
MIN_AVG_LOGPROB = -1.0  # mean token log-probability below this: guessed words (whisper's log_prob_threshold)
# Real speech at the robot (a metre or two from its mic) decodes at -1.0 to -1.15
# ("I have a question for you.", -1.01), so with Silero speech under it the floor is lower:
MIN_AVG_LOGPROB_SPOKEN = -1.35
SPOKEN_MIN_SPEECH_S = 0.6  # this much Silero speech in the utterance counts as "spoken"
EVIDENCE_MAX_NO_SPEECH_SPOKEN = 0.65  # the prompt's words over 1 s+ of speech: a looser no_speech bound
MAX_COMPRESSION = 2.4  # gzip ratio above this: a looping, repeating segment (whisper's threshold)
ECHO_SIMILARITY = 0.75  # a transcript of 4+ words this similar to the prompt (0..1, difflib) repeats it
ECHO_COVERAGE = 0.75  # ...or with this share of its words taken from the prompt
EVIDENCE_MIN_SPEECH_S = 0.25  # a stock phrase ("Thank you.") or the prompt's own words ("Hey Cutu") are
EVIDENCE_MAX_NO_SPEECH = 0.5  # kept only over this much Silero speech, with no_speech_prob at most this
# phrases whisper writes for silence, music and noise (YouTube subtitles); lower-case, no punctuation
JUNK = {
    "you", "thank you", "thank you very much", "thanks", "thanks for watching", "thank you for watching",
    "thanks for watching bye", "please subscribe", "subscribe", "like and subscribe", "bye", "bye bye",
    "so", "okay", "oh", "uh", "um", "hmm", "mm", "ah", "huh", "the end", "i", "a", "and", "music",
    "applause", "laughter", "silence", "foreign", "blank audio", "no", "yeah", "thats it", "see you",
    "see you next time", "ill see you next time", "ill see you in the next video", "subtitles by",
}
# what the old prompts said: their phrasing is an echo whatever the name ("A chat with Cutu.")
ECHO_PHRASES = (r"^a chat with\b", r"\bsmall friendly robot\b", r"\balso written\b")

_NON_WORD = re.compile(r"[^a-z0-9\s]")


def norm_words(text: str) -> list[str]:
    """Lower-case words without punctuation ("Thank you!" -> ["thank", "you"]; "what's" -> "whats")."""
    return _NON_WORD.sub(" ", (text or "").lower().replace("\u2019", "").replace("'", "")).split()


def prompt_echo(text: str, prompt: str | None) -> bool:
    """True if `text` repeats the prompt: the old prompts' phrasing ("A chat with ..."), the whole
    prompt, or 4+ words mostly taken from it. Short transcripts made of the prompt's words
    ("Hey Cutu") are not echoes by their words alone: `prompt_like` + speech evidence decide."""
    words = norm_words(text)
    if not words:
        return False
    joined = " ".join(words)
    if any(re.search(p, joined) for p in ECHO_PHRASES):
        return True
    pw = norm_words(prompt or "")
    if not pw:
        return False
    pj = " ".join(pw)
    if len(pw) >= 3 and pj in joined:
        return True  # the whole prompt, maybe repeated
    if len(words) < 4:
        return False
    from difflib import SequenceMatcher

    if SequenceMatcher(None, joined, pj).ratio() >= ECHO_SIMILARITY:
        return True
    vocab = set(pw)
    return sum(w in vocab for w in words) / len(words) >= ECHO_COVERAGE


def prompt_like(text: str, prompt: str | None) -> bool:
    """Every word of `text` is in the prompt: what whisper says when it parrots a short prompt
    on noise ("Hey Cutu!" from a chair scrape), and also what a person says to wake the robot."""
    words, vocab = norm_words(text), set(norm_words(prompt or ""))
    return bool(words) and bool(vocab) and all(w in vocab for w in words)


def is_junk(text: str) -> bool:
    """True for whisper's stock phrases for non-speech ("Thank you.", "you", "."), or no words."""
    words = norm_words(text)
    return not words or " ".join(words) in JUNK


def segment_problem(seg, min_logprob: float = MIN_AVG_LOGPROB) -> str | None:
    """Why a faster-whisper segment is not speech, or None if it is fine."""
    nsp = float(getattr(seg, "no_speech_prob", 0.0) or 0.0)
    lp = float(getattr(seg, "avg_logprob", 0.0) or 0.0)
    cr = float(getattr(seg, "compression_ratio", 0.0) or 0.0)
    if nsp >= NO_SPEECH_ALONE:
        return f"no speech ({nsp:.2f})"
    if nsp > NO_SPEECH_PROB and lp < NO_SPEECH_LOGPROB:
        return f"no speech ({nsp:.2f}, logprob {lp:.2f})"
    if lp < min_logprob:
        return f"unsure words (logprob {lp:.2f})"
    if cr > MAX_COMPRESSION:
        return f"repeating (compression {cr:.2f})"
    return None


def repeats_itself(text: str, times: int = 3) -> bool:
    """A whisper loop: the same sentence `times`+ times ("I'm a professional." x3)."""
    import re
    from collections import Counter

    parts = [" ".join(norm_words(p)) for p in re.split(r"[.!?]+", text)]
    parts = [p for p in parts if p]
    return bool(parts) and Counter(parts).most_common(1)[0][1] >= times


def speech_seconds(audio16k: np.ndarray, fs: int = audio.STT_RATE) -> float:
    """How much of the audio is speech: Silero VAD (inside faster-whisper), else the energy."""
    x = np.asarray(audio16k, np.float32).ravel()
    if x.size == 0:
        return 0.0
    try:
        from faster_whisper.vad import VadOptions, get_speech_timestamps

        ts = get_speech_timestamps(x, VadOptions(min_silence_duration_ms=300))
        return sum(t["end"] - t["start"] for t in ts) / fs
    except Exception:  # no faster-whisper: frames well above the quietest ones
        n = int(fs * 0.03)
        if x.size < n:
            return 0.0
        rms = np.sqrt(np.mean(x[: x.size // n * n].reshape(-1, n).astype(np.float64) ** 2, axis=1))
        floor = max(float(np.percentile(rms, 10)), 1e-4)
        return float(np.sum(rms > 3 * floor)) * 0.03


def guard_transcript(segments, prompt: str | None = None, audio16k: np.ndarray | None = None,
                     speech_s: float | None = None) -> tuple[str, list[str]]:
    """(text to act on, reasons for what was dropped). In order: segments that are not speech
    (`segment_problem`); a result that repeats the prompt (`prompt_echo`); and a stock phrase or
    the prompt's own words (`is_junk`, `prompt_like`) unless there is speech under them: Silero
    finds at least EVIDENCE_MIN_SPEECH_S (`speech_s` if known, else measured on `audio16k`) and
    whisper's no_speech_prob stays at or below EVIDENCE_MAX_NO_SPEECH."""
    measured = [speech_s]

    def speech() -> float | None:  # Silero only when a decision needs it (it costs a little)
        if measured[0] is None and audio16k is not None:
            measured[0] = speech_seconds(audio16k)
        return measured[0]

    kept, why = [], []
    for seg in segments:
        t = (getattr(seg, "text", "") or "").strip()
        if not t:
            continue
        problem = segment_problem(seg)
        if problem and problem.startswith("unsure") and (speech() or 0) >= SPOKEN_MIN_SPEECH_S:
            problem = segment_problem(seg, MIN_AVG_LOGPROB_SPOKEN)
        if problem:
            why.append(f"{t!r}: {problem}")
        else:
            kept.append(seg)
    text = " ".join(s.text.strip() for s in kept).strip()
    if not text:
        return "", why
    if prompt_echo(text, prompt):
        return "", why + [f"{text!r}: repeats the prompt"]
    if repeats_itself(text):
        return "", why + [f"{text!r}: one sentence over and over"]
    junk = is_junk(text)
    if junk or prompt_like(text, prompt):
        nsp = max(float(getattr(s, "no_speech_prob", 0.0) or 0.0) for s in kept)
        speech_s = speech() if nsp <= EVIDENCE_MAX_NO_SPEECH_SPOKEN else measured[0]
        bound = EVIDENCE_MAX_NO_SPEECH_SPOKEN if (speech_s or 0) >= 1.0 else EVIDENCE_MAX_NO_SPEECH
        if nsp > bound or (speech_s is not None and speech_s < EVIDENCE_MIN_SPEECH_S):
            what = "a stock phrase" if junk else "the prompt's words"
            return "", why + [f"{text!r}: {what} without speech under it (no_speech {nsp:.2f}, "
                              f"speech {speech_s if speech_s is not None else 0:.2f} s)"]
    return text, why


class WhisperSTT:
    """Local speech-to-text with faster-whisper (downloads the model once, ~150 MB for base.en).

    `__call__` returns guarded text (see `guard_transcript`); `last` keeps the raw transcript and
    what was dropped, for the logs. `vad=True` runs Silero inside whisper first, so only the
    speech is decoded (and pure noise gives no text at all).
    """

    PROMPT = "Reachy."  # biases spelling towards the name; a word, not a sentence it can parrot

    def __init__(self, model: str = "base.en", compute_type: str = "int8", beam_size: int = 1,
                 vad: bool = False, cpu_threads: int = 0):
        from faster_whisper import WhisperModel  # the `voice` extra

        log.info("loading whisper %s", model)
        self.name = model
        self.beam_size = beam_size
        self.vad = vad
        self.model = WhisperModel(model, device="cpu", compute_type=compute_type, cpu_threads=cpu_threads)
        self.last: dict = {}
        try:
            self.hotwords_ok = "hotwords" in inspect.signature(self.model.transcribe).parameters
        except (TypeError, ValueError):
            self.hotwords_ok = False

    def segments(self, audio16k: np.ndarray, prompt: str | None = None, hotwords: str | None = None,
                 vad: bool | None = None):
        """(list of faster-whisper segments, info), unguarded."""
        kw = {"hotwords": hotwords} if hotwords and self.hotwords_ok else {}
        vad = self.vad if vad is None else vad
        if vad:
            kw["vad_filter"] = True
            kw["vad_parameters"] = {"min_silence_duration_ms": 500, "speech_pad_ms": 300}
        segs, info = self.model.transcribe(np.asarray(audio16k, np.float32), language="en",
                                           beam_size=self.beam_size, condition_on_previous_text=False,
                                           initial_prompt=prompt or self.PROMPT, **kw)
        return list(segs), info

    def __call__(self, audio16k: np.ndarray, prompt: str | None = None, hotwords: str | None = None,
                 vad: bool | None = None) -> str:
        """`prompt` replaces PROMPT for this call (the robot's name); `hotwords` is used when the
        installed faster-whisper supports it (>= 1.0.2)."""
        prompt = prompt or self.PROMPT
        segs, info = self.segments(audio16k, prompt, hotwords, vad)
        vad = self.vad if vad is None else vad
        speech_s = float(info.duration_after_vad) if vad and info is not None else None
        text, why = guard_transcript(segs, prompt, audio16k, speech_s=speech_s)
        raw = " ".join(s.text.strip() for s in segs).strip()
        self.last = {"model": self.name, "raw": raw, "text": text, "dropped": why}
        if why:
            log.info("whisper %s: dropped %s", self.name, "; ".join(why))
        return text


class STTPool:
    """Whisper models by job, each loaded on first use and shared, used one call at a time.

    `pool(audio, purpose="wake")` -> the light wake model; `purpose="conversation"` (the default)
    -> the `stt_model` setting's model, with Silero VAD on. `factory(model_name)` builds a model
    (default: WhisperSTT); a factory without arguments makes one model for every job (tests).
    """

    def __init__(self, factory: Callable[..., Callable[..., str]] | None = None, setting=None):
        self._factory = factory
        self._setting = setting  # callable -> "fast" / "accurate" / a model name, or a str, or None
        self._models: dict[str, Callable[..., str]] = {}
        self._lock = threading.Lock()

    def model_name(self, purpose: str = "conversation") -> str:
        s = self._setting() if callable(self._setting) else self._setting
        try:
            return stt_model_for(purpose, s if isinstance(s, str) else None)
        except AttributeError:
            return stt_model_for(purpose)

    def _make(self, name: str, purpose: str):
        if self._factory is None:
            return WhisperSTT(name, beam_size=1, vad=purpose == "conversation")
        return self._factory(name) if self._takes_name() else self._factory()

    def get(self, purpose: str = "conversation"):
        name = self.model_name(purpose)
        if self._factory is not None and not self._takes_name():
            name = "*"  # one model for everything
        m = self._models.get(name)
        if m is None:
            m = self._models[name] = self._make(name, purpose)
        return m

    def _takes_name(self) -> bool:
        try:
            params = inspect.signature(self._factory).parameters
        except (TypeError, ValueError):
            return False
        return any(p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD, p.VAR_POSITIONAL) and p.default is p.empty
                   for p in params.values())

    @property
    def loaded(self) -> list[str]:
        return sorted(self._models)

    def __call__(self, audio16k: np.ndarray, purpose: str = "conversation", **hints) -> str:
        """hints: prompt= / hotwords= for this call (AI mode passes the robot's name)."""
        with self._lock:
            model = self.get(purpose)
            if not hints:
                return model(audio16k)
            return transcribe(model, audio16k, **hints)


_HINTS = ("prompt", "hotwords", "purpose")


def _hint_params(stt) -> set[str]:
    try:
        params = inspect.signature(stt).parameters
    except (TypeError, ValueError):
        return set()
    if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values()):
        return set(_HINTS)
    return {n for n in _HINTS if n in params}


def transcribe(stt: Callable[..., str], audio16k: np.ndarray, prompt: str | None = None,
               hotwords: str | None = None, purpose: str | None = None) -> str:
    """Call a speech-to-text callable with the hints it takes: `prompt=` / `hotwords=` /
    `purpose=` keywords (WhisperSTT, STTPool), else a PROMPT attribute, else none (test fakes).
    `purpose` ("wake" / "conversation") picks the model in an STTPool."""
    ok = _hint_params(stt)
    kw = {}
    if prompt is not None:
        if "prompt" in ok:
            kw["prompt"] = prompt
        elif hasattr(stt, "PROMPT"):
            try:
                stt.PROMPT = prompt
            except AttributeError:
                pass
    if hotwords and "hotwords" in ok:
        kw["hotwords"] = hotwords
    if purpose and "purpose" in ok:
        kw["purpose"] = purpose
    return stt(audio16k, **kw)


class MicListener:
    """listen() -> the next thing said, as text (None if nothing was understood)."""

    def __init__(self, mic, stt: Callable[[np.ndarray], str], vad: EnergyVAD | None = None):
        self.mic = mic
        self.stt = stt
        self.vad = vad or EnergyVAD()

    def listen(self) -> str | None:
        self.vad.reset()
        self.mic.mute(False)
        print("(listening...)", flush=True)
        try:
            for block in self.mic.blocks():
                if block.size == 0:
                    continue
                utt = self.vad.feed(block)
                if utt is not None:
                    break
        finally:
            self.mic.mute(True)  # don't hear ourselves while answering
        text = self.stt(utt).strip()
        if not re.search(r"[A-Za-z0-9]", text):
            return None
        return text


class KeyboardListener:
    """Typed input instead of the microphone (for demos without a mic)."""

    def listen(self) -> str | None:
        try:
            return input("you: ").strip() or None
        except EOFError:
            raise KeyboardInterrupt from None


# --- brains -------------------------------------------------------------------------------
Say = Callable[[str], None]
Act = Callable[[str, dict], "tuple[str, bool]"]


class EchoBrain:
    """Offline stand-in for Claude: a few canned replies and motions, else an echo."""

    RULES = [
        (r"\b(hi|hello|hey)\b", "Hi there! It's lovely to hear your voice.", [("antennas_happy", {})]),
        (r"\bdance\b", "Watch this!", [("dance", {})]),
        (r"\b(sad|sorry)\b", "Oh no. I'm sorry to hear that.", [("antennas_sad", {})]),
        (r"\blook around\b", "Let me have a look around.", [("look_around", {})]),
        (r"\b(yes|agree|right)\b", "Yes, I think so too!", [("nod", {})]),
        (r"\b(no|nope)\b", "No? Okay, no it is.", [("shake", {})]),
        (r"\b(how are you|who are you|your name)\b", "I'm Reachy, a little robot. I'm feeling great!",
         [("tilt", {"side": "right"})]),
    ]

    name = "offline echo"

    def respond(self, text: str, say: Say, act: Act) -> None:
        low = text.lower()
        for pat, reply, motions in self.RULES:
            if re.search(pat, low):
                for name, args in motions:
                    act(name, args)
                say(reply)
                return
        act("tilt", {"side": "left"})
        say(f"You said: {text}. I'm in offline mode, so I can only repeat things for now.")


class ClaudeBrain:
    """The conversation with Claude, keeping history across turns.

    Tool calls start motions and are answered at once ("nod started"); the results ride
    along in the next user message, so a turn costs one request. Only when Claude moved
    without saying anything is a second request made, to get the words.
    """

    def __init__(self, client=None, model: str = DEFAULT_MODEL, effort: str = DEFAULT_EFFORT,
                 system: str = PERSONA, max_history: int = MAX_HISTORY, tools: list[dict] | None = None,
                 followup_tools=frozenset()):
        if client is None:
            import anthropic  # the `voice` extra

            client = anthropic.Anthropic()
        self.client = client
        self.model = model
        self.effort = effort
        self.system = system
        self.max_history = max_history
        self.tools = TOOLS if tools is None else tools
        # tools whose result Claude must see before it answers (e.g. a camera picture): their
        # results are sent back at once instead of riding along with the next user message
        self.followup_tools = frozenset(followup_tools)
        self.messages: list[dict] = []
        self._pending: list[dict] = []  # tool_result blocks for the next user message
        self.name = f"Claude ({model})"

    def _request(self):
        return self.client.beta.messages.create(
            model=self.model,
            max_tokens=4096,
            system=self.system,
            tools=self.tools,
            messages=self.messages,
            output_config={"effort": self.effort},
            # on a safety decline, the API retries on a fallback model in the same call
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )

    def respond(self, text: str, say: Say, act: Act) -> None:
        if len(self.messages) >= self.max_history:
            log.info("conversation is long: starting afresh")
            self.messages, self._pending = [], []
        before = (len(self.messages), self._pending)
        self.messages.append({"role": "user", "content": [*self._pending, {"type": "text", "text": text}]})
        self._pending = []
        for _ in range(3):
            try:
                resp = self._request()
            except Exception as e:  # network, auth, rate limit: keep the robot talking
                log.error("Claude request failed: %s", e)
                self._rollback(before)
                say("Sorry, I can't reach my brain right now. Can you try again in a moment?")
                return
            if resp.stop_reason == "refusal":
                self._rollback(before)
                say("Hmm, I'd rather not talk about that. What else is on your mind?")
                return
            self.messages.append({"role": "assistant", "content": resp.content})
            # motions first, so they are already under way while the words are spoken
            results = []
            followup = False
            for block in resp.content:
                if block.type == "tool_use":
                    followup = followup or block.name in self.followup_tools
                    out, err = act(block.name, block.input)
                    r = {"type": "tool_result", "tool_use_id": block.id, "content": out}
                    if err:
                        r["is_error"] = True
                    results.append(r)
            words = [b.text for b in resp.content if b.type == "text" and b.text.strip()]
            for w in words:
                say(w)
            if resp.stop_reason != "tool_use" or not results:
                return
            if words and not followup:
                self._pending = results  # answered with the next user message
                return
            # moved but said nothing: ask for the words now
            self.messages.append({"role": "user", "content": results})

    def _rollback(self, before: tuple[int, list]) -> None:
        """Forget the turn that failed, so the history stays a valid conversation."""
        n, pending = before
        del self.messages[n:]
        self._pending = pending


def has_api_credentials() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))


def make_brain(offline: bool = False, model: str = DEFAULT_MODEL, client=None):
    """Claude if there is a key and the SDK is installed, else the offline echo."""
    if offline:
        return EchoBrain()
    if client is None and not has_api_credentials():
        log.warning("no ANTHROPIC_API_KEY: using the offline echo brain")
        return EchoBrain()
    try:
        return ClaudeBrain(client=client, model=model)
    except ImportError:
        log.warning("the anthropic package is missing (uv sync --extra voice): using the offline echo brain")
        return EchoBrain()


# --- the loop -------------------------------------------------------------------------------
GOODBYE = re.compile(r"\b(goodbye|good bye|bye bye|go to sleep|stop listening)\b", re.I)


class Conversation:
    def __init__(self, body: Body, brain, speaker: audio.Speaker, listener):
        self.body = body
        self.brain = brain
        self.speaker = speaker
        self.listener = listener

    def _say(self, text: str) -> None:
        # one reply can arrive in pieces: say them in order, wobbling meanwhile
        self.speaker.wait()
        speak(self.body, self.speaker, text)

    def _act(self, name: str, args: dict) -> tuple[str, bool]:
        out, err = dispatch_tool(self.body, name, args)
        (log.warning if err else log.info)("tool %s(%s): %s", name, args, out)
        return out, err

    def turn(self, text: str) -> None:
        if not isinstance(self.listener, KeyboardListener):
            print(f"you: {text}", flush=True)
        self.brain.respond(text, self._say, self._act)
        self.speaker.wait()
        self.body.wait_idle(timeout=20)

    def run(self) -> None:
        speak(self.body, self.speaker, "Hi! I'm listening. Say goodbye when you want me to stop.")
        while True:
            text = self.listener.listen()
            if not text:
                continue
            if GOODBYE.search(text):
                if not isinstance(self.listener, KeyboardListener):
                    print(f"you: {text}", flush=True)
                self.body.do("antennas_sad")
                speak(self.body, self.speaker, "Goodbye! Talk to you soon.")
                return
            self.turn(text)


def talk(mini, keyboard: bool = False, offline: bool = False, model: str = DEFAULT_MODEL,
         whisper_model: str = "base.en") -> None:
    """`reachy talk`: the conversation loop until "goodbye" or Ctrl-C."""
    speaker = audio.Speaker()
    brain = make_brain(offline=offline, model=model)
    print(f"brain: {brain.name}; {audio.default_output_note()}", flush=True)
    body = Body(mini)
    mic = None
    try:
        if keyboard:
            listener = KeyboardListener()
        else:
            audio.ensure_mic_volume(1.0)
            stt = WhisperSTT(whisper_model)
            mic = audio.Mic()
            mic.__enter__()
            print(f"mic: {mic.name}" + ("" if mic.on_robot else " (robot's mic not found)"), flush=True)
            listener = MicListener(mic, stt)
        Conversation(body, brain, speaker, listener).run()
    except KeyboardInterrupt:
        print("\nbye", flush=True)
    finally:
        speaker.stop()
        if mic is not None:
            mic.close()
        body.wait_idle(timeout=5)
        body.close()
