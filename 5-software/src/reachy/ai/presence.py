"""The AI mode's reflexes: seeing, following, hearing, and the awake/asleep state machine.

    eng = PresenceEngine(controller, bus, camera_hub, audio_hub, settings)
    eng.start()          # threads: vision, motion, mic, speech-to-text
    eng.people(); eng.follow("closest"); eng.look(20, 5); eng.sleep(); ...
    eng.stop()

The contract is docs/ai-mode.md. In short:

- Seeing: one shared camera (`dashboard.camera.CameraHub`), faces at ~10 fps awake, ~2 fps
  asleep (plus a frame-difference motion check). A small IoU / centroid tracker gives each
  person a stable id; `people()` lists them with their direction (robot frame, degrees: yaw + =
  the robot's left, pitch + = UP, the same convention as `look()` and the brain's look tool).
- Following: body-led gaze streamed with `set_target` (vision.LookController's limits, split
  and latency compensation). Only while the controller runs no behaviour: a brain move always
  wins, and gaze picks up from wherever the move left the head.
- Layers on top of the gaze: listening pose (still, antennas up and a little forward), speech
  wobble (a few degrees of smooth noise, as voice.Body), idle breathing and look-around,
  curious glances. Every pose is lifted clear of the body (collision.lift_to_safe) before it
  is sent; the robot checks it again.
- Hearing: the shared mic (AudioHub), EnergyVAD, local whisper per utterance, with the name
  and its learned aliases in whisper's prompt. Asleep, only utterances are transcribed (CPU
  stays low) and only to spot the robot's name; each one is logged with its name score and
  published as `wake_heard`.
- Asleep: the sleep pose, held by the controller; nothing here moves the robot.

Every timed decision takes `now` (monotonic seconds) so tests drive it without threads.
"""

from __future__ import annotations

import logging
import math
import queue
import random
import re
import threading
import time
import unicodedata
from dataclasses import dataclass, field

import numpy as np

from .. import collision as C
from ..behaviors import P
from ..vision import Command, LookController, TrackConfig, focal_px, face_distance_mm, look_angles

log = logging.getLogger("reachy.ai.presence")

# --- tunables -------------------------------------------------------------------------------
TICK_S = 0.04  # motion stream, 25 Hz
AWAKE_FPS = 10.0
ASLEEP_FPS = 2.0
LOST_S = 2.0  # a person missing this long is gone (person_left; attention moves on)
CONFIRM_HITS = 2  # detections before a track counts as a person
SEARCH_S = 1.2  # after losing the chosen person: keep looking where they were, then the next
FACE_WAKE_S = 1.0  # wake_on "face": a face seen this long
MOTION_VOICE_S = 3.0  # wake_on "motion_voice": motion and voice activity this close together
MOTION_PIXELS = 0.02  # fraction of the (small, grey) frame that changed = motion
MOTION_LEVEL = 25.0  # grey-level change that counts, 0..255
CLOSE_SIZE = 0.15  # face box width / frame width above this = close to the robot
FACING_MIN = 0.5  # facing score (0..1, smoothed) at or above this = facing the robot
SPEAKER_RECENT_S = 1.0  # speaker_candidate(): seen within this
GLANCE_EVERY_S = (6.0, 15.0)
GLANCE_HOLD_S = (0.6, 1.0)
IDLE_EVERY_S = (20.0, 40.0)
IDLE_HOLD_S = (2.0, 3.5)
IDLE_YAW_DEG = 30.0
PEOPLE_EVERY_S = 1.0
ECHO_TAIL_S = 0.4  # ignore the mic this long after the robot stops talking
ASLEEP_MAX_UTTERANCE_S = 6.0  # asleep: transcribe at most this much (the name comes first)
LISTEN_ANTENNAS_DEG = (-15.0, 15.0)  # (right, left): up and leaning a little; same sign as antennas_sad. Unverified direction
LISTEN_DEADBAND_DEG = 6.0  # listening: follow only big moves, stay still otherwise
LISTEN_RATE_DEG_S = 15.0
WOBBLE_PITCH_DEG = 3.0
WOBBLE_ROLL_DEG = 2.0
BREATHE_Z_MM = 2.0  # idle breathing: 0..+2 mm (never below the gaze height: clearance)
BREATHE_ANTENNA_DEG = 6.0
BREATHE_PERIOD_S = 4.0
DEFAULT_SLEEP_AFTER_MIN = 15.0
DEFAULT_WAKE_ON = ("name",)
WAKE_TRIGGERS = ("name", "face", "motion_voice")
STATES = ("asleep", "idle", "engaged", "conversing")


def _setting(settings, key: str, default):
    """A setting from a Settings object, a dict, a callable(key), or None (the default)."""
    if settings is None:
        return default
    try:
        if isinstance(settings, dict):
            v = settings.get(key, default)
        elif hasattr(settings, "get"):
            v = settings.get(key)
        else:
            v = settings(key)
    except (KeyError, TypeError, AttributeError):
        return default
    return default if v is None else v


def wake_triggers(value) -> set[str]:
    """`wake_on` as a set: a list of "name" / "face" / "motion_voice", or the old one-string form."""
    if value is None:
        return set(DEFAULT_WAKE_ON)
    if isinstance(value, str):
        if value in ("", "none", "off", "never"):
            return set()
        if value == "face_or_motion_voice":
            return {"face", "motion_voice"}
        value = [v.strip() for v in value.split(",")]
    return {v for v in value if v in WAKE_TRIGGERS}


# --- the robot's name in speech -------------------------------------------------------------
GREETINGS = {"hey", "hi", "hello", "hallo", "hiya", "heya", "hay", "okay", "ok", "oh", "yo", "o", "a",
             "excuse", "me", "dear", "good", "morning", "afternoon", "evening"}
FILLERS = {"um", "umm", "uh", "uhh", "uhm", "er", "erm", "ah", "ahh", "hmm", "hm", "mm", "mmm", "mhm"}
_VOWELS = set("aeiou")
_SPOKEN = {"mister": "mr", "missus": "mrs", "doctor": "dr", "saint": "st"}
_KEEP_SHORT = set(_SPOKEN.values())  # vowel-less words that are words, not spelled letters
# whisper writes numbers and letters for sounds: "Cutu" -> "Q2". Fold them back into sounds.
_DIGITS = {"0": "zero", "1": "one", "2": "too", "3": "three", "4": "for", "5": "five", "6": "six",
           "7": "seven", "8": "ate", "9": "nine"}
_HOMOPHONES = {"two": "too", "to": "too", "four": "for", "eight": "ate"}
_LETTERS = {"b": "bee", "c": "see", "d": "dee", "e": "ee", "f": "ef", "g": "jee", "h": "aitch", "j": "jay",
            "k": "kay", "l": "el", "m": "em", "n": "en", "p": "pee", "q": "kyu", "r": "ar", "s": "es", "t": "tee",
            "u": "yoo", "v": "vee", "w": "dubelyoo", "x": "ex", "y": "why", "z": "zee"}
USE_HOTWORDS = False  # faster-whisper's hotwords: measured, it turns "you are cute" into "you are cutu"


def _fold(token: str) -> list[str]:
    """One lower-case token -> the words it sounds like: digits and letter names become sounds
    ("q2" -> kyu too, "qt" -> kyu tee, "2" -> too); fillers ("um") vanish."""
    if not token or token in FILLERS:
        return []
    token = _SPOKEN.get(token, token)
    out: list[str] = []
    for part in re.findall(r"[a-z]+|[0-9]", token):
        if part.isdigit():
            out.append(_DIGITS[part])
        elif len(part) == 1 and part in _LETTERS:
            out.append(_LETTERS[part])
        elif 2 <= len(part) <= 4 and not set(part) & set("aeiouy") and part not in _KEEP_SHORT:
            out.extend(_LETTERS[c] for c in part)  # "QT", "KT": read as letters
        else:
            out.append(_HOMOPHONES.get(part, part))
    return out


def _tokens(text: str) -> tuple[list[str], list[int], list[str]]:
    """(folded words, the raw token index of each word, the raw tokens)."""
    raw = re.findall(r"[A-Za-z0-9'’]+", unicodedata.normalize("NFKD", text))
    words: list[str] = []
    idx: list[int] = []
    for k, r in enumerate(raw):
        t = re.sub(r"['’]s$", "", r.lower())  # "reachy's" -> "reachy"
        t = re.sub(r"[^a-z0-9]", "", t.encode("ascii", "ignore").decode())
        for w in _fold(t):
            words.append(w)
            idx.append(k)
    return words, idx, raw


def _norm_words(text: str) -> list[str]:
    return _tokens(text)[0]


def _sounded(word: str) -> str:
    """A word spelled roughly as it sounds: "cute" -> kut, "cootoo" -> kutu, "reachy" -> riXi
    (X = ch / sh). Vowel groups keep a rough quality (oo/ew/ou -> u, ee/ea/ie/final y -> i)."""
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return ""
    if len(w) >= 4 and w[-1] == "e" and w[-2] not in "aeiouy":
        w = w[:-1]  # silent e: "cute" -> "cut"
    for a, b in (("tch", "X"), ("ch", "X"), ("sh", "X"), ("ph", "f"), ("ck", "k"), ("qu", "kw"), ("q", "k"),
                 ("wh", "w"), ("dg", "j"), ("x", "ks"), ("gh", ""), ("z", "s")):
        w = w.replace(a, b)
    if w[:2] in ("kn", "wr"):
        w = w[1:]
    w = re.sub(r"c(?=[eiy])", "s", w).replace("c", "k")
    for a, b in (("oo", "u"), ("ew", "u"), ("ue", "u"), ("ou", "u"), ("ee", "i"), ("ea", "i"), ("ie", "i"),
                 ("ey", "i"), ("ay", "e"), ("ai", "e"), ("ei", "e")):
        w = w.replace(a, b)
    w = re.sub(r"(?<=[^aeiou])y$", "i", w)
    return re.sub(r"(.)\1+", r"\1", w)


def _skeleton(s: str) -> str:
    """Consonant sounds, each vowel group as 'A' (y after a consonant and h after a vowel too)."""
    out: list[str] = []
    for i, ch in enumerate(s):
        vowel = ch in _VOWELS or (ch in "yh" and i > 0)
        if vowel and ch == "h" and out and out[-1] != "A":
            continue  # "h" after a consonant adds nothing
        sym = "A" if vowel else ch.upper()
        if not out or out[-1] != sym:
            out.append(sym)
    return "".join(out)


def phonetic_key(word: str) -> str:
    """A rough sound skeleton: consonant sounds, each vowel group as 'A'. "Reachy", "Richie",
    "Ritchie", "Reechy" -> RAXA; "reach" -> RAX; "peachy" -> PAXA; "cute too", "Q2" -> KATA."""
    words = _norm_words(word) if re.search(r"[^a-z]", word) else [word]
    return _sound(words)[1]


def _sound(words) -> tuple[str, str]:
    """(sounded spelling, skeleton) of words said together; sounds run across word boundaries
    ("cute" + "too" = kutu, KATA)."""
    s = re.sub(r"(.)\1+", r"\1", "".join(_sounded(w) for w in words))
    k = ""
    for w in words:
        part = _skeleton(_sounded(w))
        k += part[1:] if k and part[:1] == k[-1:] else part
    return s, k


def _lev(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _sim(a: str, b: str) -> float:
    return 1.0 - _lev(a, b) / max(len(a), len(b), 1)


def sound_score(heard, target) -> float:
    """How much `heard` sounds like `target` (each a string or a list of words), 0..1: half the
    skeleton's normalised edit distance, half the sounded spelling's; a different first sound
    costs a quarter. 1.0 when they sound the same ("cute too" / "Cutu")."""
    hw = _norm_words(heard) if isinstance(heard, str) else list(heard)
    tw = _norm_words(target) if isinstance(target, str) else list(target)
    hs, hk = _sound(hw)
    ts, tk = _sound(tw)
    if not hs or not ts:
        return 0.0
    if hs == ts:
        return 1.0
    score = 0.5 * _sim(hk, tk) + 0.5 * _sim(hs, ts)
    if hk[:1] != tk[:1]:
        score *= 0.75
    return score


def name_threshold(target) -> float:
    """The score a heard word must reach: stricter for short names (fewer sounds to go on)."""
    n = len(_sound(_norm_words(target) if isinstance(target, str) else list(target))[0])
    if n <= 3:
        return 0.9
    if n == 4:
        return 0.82
    if n <= 6:
        return 0.75
    return 0.7


@dataclass
class NameMatch:
    matched: bool
    score: float  # the best sound score of any heard words against the name or an alias, 0..1
    after: str | None = None  # the words after the name (matched only)
    heard: str = ""  # the heard words that scored best
    target: str = ""  # the name or alias they were matched against


def match_name(text: str, name: str, aliases=()) -> NameMatch:
    """Does `text` call the robot by `name` (or a learned alias)? Always returns the best score,
    for diagnostics; `matched` and `after` say whether it counts.

    Counts: the name at the start (after greetings like hey / hi / okay), at the end ("thanks,
    Reachy"), or anywhere right after a greeting. A mention mid-sentence ("my reachy robot")
    does not. Fuzzy: sounds, not spelling, across word boundaries ("cute too" = "Cutu"), with
    digits and letters read out ("Q2" = "kyu too").
    """
    words, idx, raw = _tokens(text)
    targets, seen = [], set()
    for t in [name, *(aliases or ())]:
        tw = tuple(_norm_words(str(t)))
        if tw and tw not in seen:
            seen.add(tw)
            targets.append((tw, name_threshold(tw)))
    best = NameMatch(False, 0.0)
    if not words or not targets:
        return best
    for i in range(len(words)):
        before = words[:i]
        at_start = all(w in GREETINGS for w in before)
        after_greeting = bool(before) and before[-1] in GREETINGS and before[-1] not in ("a", "o", "me", "good")
        cand = None
        for tw, thr in targets:
            n = len(tw)
            for span in range(max(1, n - 1), n + 3):
                if i + span > len(words):
                    break
                sc = sound_score(words[i:i + span], tw)
                if sc > best.score:
                    best = NameMatch(False, round(sc, 3), None, " ".join(words[i:i + span]), " ".join(tw))
                at_end = i + span == len(words)
                if sc >= thr and (at_start or after_greeting or at_end) and (cand is None or sc > cand[0]):
                    cand = (sc, span, tw)
        if cand is not None:
            sc, span, tw = cand
            after = " ".join(raw[idx[i + span - 1] + 1:]).strip()
            return NameMatch(True, round(sc, 3), after, " ".join(words[i:i + span]), " ".join(tw))
    return best


def find_name(text: str, name: str, aliases=()) -> str | None:
    """If `text` calls the robot by `name` (or an alias), the words after the name ("" if none);
    else None. See match_name."""
    m = match_name(text, name, aliases)
    return m.after if m.matched else None


def normalize_alias(text: str) -> str:
    """A heard name as stored in `name_aliases`: lower case, no punctuation, no fillers, no
    greeting around it ("Hey, Q2!" -> "q2"; "um, cute too." -> "cute too")."""
    toks = []
    for r in re.findall(r"[A-Za-z0-9'’]+", unicodedata.normalize("NFKD", text)):
        t = re.sub(r"[^a-z0-9]", "", re.sub(r"['’]s$", "", r.lower()).encode("ascii", "ignore").decode())
        if t and t not in FILLERS:
            toks.append(t)
    while toks and toks[0] in GREETINGS:
        toks.pop(0)
    while toks and toks[-1] in ("hey", "hi", "hello"):
        toks.pop()
    return " ".join(toks)


def whisper_hint(name: str, aliases=(), purpose: str = "wake") -> tuple[str, str | None]:
    """(initial_prompt, hotwords) that bias whisper towards the name: the same for presence and
    for "Teach me my name". Without the name in the prompt, base.en writes "Cutu" as "Q2".

    Only greetings with the name, no sentence about a chat or a robot: whisper repeated the old
    "A chat with Cutu (also written ...), a small friendly robot. Hey Cutu!" on silence ("A chat
    with Cutu."), and every repeat became a turn. Measured with tools/stt_eval.py (base.en, 40
    spoken "Cutu"s in 5 voices): "Hey Cutu! Hi Cutu." 40/40 recognised, the old sentence 39/40,
    "Cutu." alone 26/40, hotwords alone 26/40, no prompt 22/40. Whatever whisper parrots of it on
    noise ("Hey Cutu!") is caught by voice.guard_transcript (the prompt's own words need speech
    under them). Aliases go in a parenthesis: listed as lines of their own ("q2! cute too!")
    whisper echoed them back."""
    extra = [a for a in (aliases or ()) if a and a.lower() != name.lower()][:4]
    also = f" ({', '.join(extra)})" if extra else ""
    prompt = f"Hey {name}! Hi {name}{also}."
    return prompt, (name if USE_HOTWORDS else None)


# --- faces -----------------------------------------------------------------------------------
def facing_score(face) -> float | None:
    """1.0 for a frontal face, 0.0 for a profile, from YuNet's landmarks; None without them.

    Frontal: both eyes visible (eye distance a fair part of the box width) and the nose tip
    roughly between them.
    """
    lm = getattr(face, "landmarks", None)
    if not lm or len(lm) < 3:
        return None
    (rx, ry), (lx, ly), (nx, ny) = lm[0], lm[1], lm[2]
    span = abs(lx - rx)
    if face.w <= 0 or span < 0.25 * face.w:
        return 0.0
    t = (nx - min(rx, lx)) / span  # 0.5 = nose centred between the eyes
    return 1.0 if 0.2 <= t <= 0.8 else 0.0


def _iou(a, b) -> float:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    ix = max(0.0, min(ax + aw, bx + bw) - max(ax, bx))
    iy = max(0.0, min(ay + ah, by + bh) - max(ay, by))
    inter = ix * iy
    union = aw * ah + bw * bh - inter
    return inter / union if union > 0 else 0.0


@dataclass
class Track:
    id: int
    box: tuple[float, float, float, float]  # px, upright frame
    frame_wh: tuple[int, int]
    yaw: float  # absolute direction, deg, + = left
    pitch: float  # absolute direction, deg, + = DOWN (vision convention; people() flips it)
    ang_w: float  # angular width of the face, deg
    first: float
    last: float
    hits: int = 1
    announced: bool = False
    facing: float = 1.0  # smoothed facing score
    updated: bool = True  # matched in the latest frame

    @property
    def size(self) -> float:
        return self.box[2] / max(1, self.frame_wh[0])

    @property
    def close(self) -> bool:
        return self.size > CLOSE_SIZE

    @property
    def is_facing(self) -> bool:
        return self.facing >= FACING_MIN

    @property
    def center(self) -> tuple[float, float]:
        x, y, w, h = self.box
        return x + w / 2, y + h / 2


class Tracker:
    """Detections -> stable ids. Greedy: image IoU first, then nearness in absolute direction
    (the camera turns with the head, so the image alone would lose people while turning)."""

    def __init__(self, lost_s: float = LOST_S, confirm_hits: int = CONFIRM_HITS):
        self.lost_s = lost_s
        self.confirm_hits = confirm_hits
        self.tracks: dict[int, Track] = {}
        self._next = 1

    def confirmed(self, t: Track) -> bool:
        return t.hits >= self.confirm_hits

    def update(self, dets: list[tuple], frame_wh: tuple[int, int], now: float) -> None:
        """dets: (Face, yaw, pitch, angular width deg) per detection."""
        for t in self.tracks.values():
            t.updated = False
        pairs = []
        for tid, t in self.tracks.items():
            for di, (f, y, p, aw) in enumerate(dets):
                iou = _iou(t.box, (f.x, f.y, f.w, f.h)) if t.frame_wh == tuple(frame_wh) else 0.0
                gate = max(6.0, 1.2 * max(aw, t.ang_w))
                ang = math.hypot(t.yaw - y, t.pitch - p)
                if iou >= 0.2:
                    pairs.append((1.0 + iou, tid, di))
                elif ang <= gate:
                    pairs.append((1.0 - ang / gate, tid, di))
        pairs.sort(reverse=True)
        used_t, used_d = set(), set()
        for _, tid, di in pairs:
            if tid in used_t or di in used_d:
                continue
            used_t.add(tid)
            used_d.add(di)
            self._apply(self.tracks[tid], dets[di], frame_wh, now)
        for di, d in enumerate(dets):
            if di not in used_d:
                f, y, p, aw = d
                t = Track(self._next, (f.x, f.y, f.w, f.h), tuple(frame_wh), y, p, aw, now, now)
                fs = facing_score(f)
                t.facing = 1.0 if fs is None else fs
                self.tracks[t.id] = t
                self._next += 1

    @staticmethod
    def _apply(t: Track, d, frame_wh, now: float) -> None:
        f, y, p, aw = d
        t.box, t.frame_wh, t.yaw, t.pitch, t.ang_w = (f.x, f.y, f.w, f.h), tuple(frame_wh), y, p, aw
        t.last = now
        t.hits += 1
        t.updated = True
        fs = facing_score(f)
        t.facing = 0.5 * t.facing + 0.5 * (1.0 if fs is None else fs)

    def expire(self, now: float) -> list[Track]:
        gone = [t for t in self.tracks.values() if now - t.last >= self.lost_s]
        for t in gone:
            del self.tracks[t.id]
        return gone

    def clear(self) -> list[Track]:
        gone = list(self.tracks.values())
        self.tracks.clear()
        return gone


# --- gaze ------------------------------------------------------------------------------------
class Gaze:
    """Body-led gaze on vision.LookController's limits, split and latency compensation.

    Faces set the wanted direction when a frame arrives (from the gaze commanded when that
    frame was seen); `tick` low-passes and rate-limits towards it at the motion rate.
    Pitch here is the vision convention: + = nose DOWN.
    """

    def __init__(self, cfg: TrackConfig | None = None):
        self.ctl = LookController(cfg)
        self.cfg = self.ctl.cfg
        self.want_yaw = 0.0
        self.want_pitch = 0.0

    @property
    def yaw(self) -> float:
        return self.ctl.yaw

    @property
    def pitch(self) -> float:
        return self.ctl.pitch

    def resync(self, yaw: float, pitch: float, now: float) -> None:
        """Start from where the head is now (after a move, or at start)."""
        y, p = self.ctl._clamp(yaw, pitch)
        c = self.ctl
        c.yaw = c.target_yaw = self.want_yaw = y
        c.pitch = c.target_pitch = self.want_pitch = p
        c.history = [(now, y, p)]
        c.last_t = now

    def direction(self, center, frame_hw, face_w: float, frame_t: float) -> tuple[float, float]:
        """Absolute direction (yaw, pitch+down) of a face seen in a frame taken at frame_t."""
        h, w = frame_hw[:2]
        d = face_distance_mm(face_w, w, h, self.cfg.diag_fov_deg)
        ey, ep = look_angles(center[0], center[1], w, h, d, self.cfg.diag_fov_deg, self.cfg.camera_mm)
        sy, sp = self.ctl._gaze_at(frame_t - self.cfg.latency_s)
        return sy + ey, sp + ep

    def aim_face(self, center, frame_hw, face_w: float, frame_t: float, deadband: float | None = None) -> None:
        c = self.cfg
        db = c.deadband_deg if deadband is None else deadband
        h, w = frame_hw[:2]
        d = face_distance_mm(face_w, w, h, c.diag_fov_deg)
        ey, ep = look_angles(center[0], center[1], w, h, d, c.diag_fov_deg, c.camera_mm)
        sy, sp = self.ctl._gaze_at(frame_t - c.latency_s)
        y = sy + c.error_gain * ey if abs(ey) > db else self.want_yaw
        p = sp + c.error_gain * ep if abs(ep) > db else self.want_pitch
        self.want_yaw, self.want_pitch = self.ctl._clamp(y, p)

    def aim(self, yaw: float, pitch: float) -> None:
        self.want_yaw, self.want_pitch = self.ctl._clamp(yaw, pitch)

    def tick(self, now: float, rate: float | None = None, smoothing: float | None = None) -> Command:
        c, k = self.cfg, self.ctl
        dt = 0.0 if k.last_t is None else min(max(now - k.last_t, 0.0), 0.2)
        k.last_t = now
        tau = c.smoothing_s if smoothing is None else smoothing
        a = 1.0 - math.exp(-dt / tau) if tau > 0 else 1.0
        k.target_yaw += (self.want_yaw - k.target_yaw) * a
        k.target_pitch += (self.want_pitch - k.target_pitch) * a
        step = (c.max_rate_deg_s if rate is None else rate) * dt
        k.yaw += float(np.clip(k.target_yaw - k.yaw, -step, step))
        k.pitch += float(np.clip(k.target_pitch - k.pitch, -step, step))
        k.yaw, k.pitch = k._clamp(k.yaw, k.pitch)
        k.history.append((now, k.yaw, k.pitch))
        k.history = [h for h in k.history if h[0] >= now - 2.0]
        body, extra = k.split(k.yaw)
        return Command(body, extra, k.pitch, c.lift_mm_per_down_deg * max(k.pitch, 0.0))


# --- the engine ------------------------------------------------------------------------------
@dataclass
class _Override:
    kind: str  # "look" | "search" | "glance" | "idle"
    yaw: float
    pitch: float  # + = down
    until: float
    rate: float | None = None


@dataclass
class _Wobble:
    rng: random.Random
    fp: list = field(default_factory=list)
    fr: list = field(default_factory=list)
    ph: list = field(default_factory=list)

    def __post_init__(self):
        r = self.rng
        self.fp = [r.uniform(1.5, 2.5), r.uniform(3.0, 4.5)]
        self.fr = [r.uniform(1.0, 2.0), r.uniform(2.5, 3.5)]
        self.ph = [r.uniform(0, 2 * np.pi) for _ in range(4)]

    def at(self, t: float) -> tuple[float, float]:
        fp, fr, ph = self.fp, self.fr, self.ph
        p = WOBBLE_PITCH_DEG * (0.6 * math.sin(2 * math.pi * fp[0] * t + ph[0])
                                + 0.4 * math.sin(2 * math.pi * fp[1] * t + ph[1]))
        r = WOBBLE_ROLL_DEG * (0.6 * math.sin(2 * math.pi * fr[0] * t + ph[2])
                               + 0.4 * math.sin(2 * math.pi * fr[1] * t + ph[3]))
        return p, r


class PresenceEngine:
    """See the module docstring and docs/ai-mode.md.

    controller: dashboard.controller.Controller (the motion owner). bus: ai.bus.EventBus.
    camera_factory: a CameraHub (has `frame()` and `jpeg()`), a camera with `read()`, or a
    callable returning either. hub: an AudioHub (None: no hearing). settings: Settings, a dict,
    or None. detector / stt / mic: injectable for tests (default: vision.make_detector(),
    voice.WhisperSTT, audiohub.MicStream).
    """

    def __init__(self, controller, bus, camera_factory=None, hub=None, settings=None, *,
                 detector=None, stt=None, mic=None, stt_model: str | None = None,
                 clock=time.monotonic, rng: random.Random | None = None, cfg: TrackConfig | None = None):
        self.controller = controller
        self.bus = bus
        self._camera_factory = camera_factory
        self._camera = None
        self._owns_camera = False
        self.hub = hub
        self.settings = settings
        self._detector = detector
        self._stt = stt
        self._mic = mic
        self._stt_model = stt_model
        self._clock = clock
        self._rng = rng or random.Random()
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self._stt_q: queue.Queue = queue.Queue(maxsize=8)

        self.gaze = Gaze(cfg)
        self.tracker = Tracker()
        self._state = "asleep"
        self._following = True
        self._follow_mode: int | str | None = "closest"
        self._target: int | None = None
        self._override: _Override | None = None
        self._camera_on = True
        self._listen_manual = False
        self._listen_auto = False
        self._speaking = False
        self._speaking_since = 0.0
        self._speaking_ended = -1e9
        self._conversing = False
        self._paused = True  # resync from the robot before the first streamed pose
        self._antennas = np.zeros(2)  # deg, (right, left), smoothed
        self._wobble = _Wobble(self._rng)
        self._wobble_gain = 0.0
        self._last_tick: float | None = None
        now = clock()
        self._last_interaction = now
        self._stay_awake_until = -1e9
        self._next_glance = now + self._rng.uniform(*GLANCE_EVERY_S)
        self._next_idle = now + self._rng.uniform(*IDLE_EVERY_S)
        self._next_people = now
        self._last_motion = -1e9
        self._last_voice = -1e9
        self._prev_small: np.ndarray | None = None
        self._last_frame_obj = None
        self._last_frame = None
        self._vad = None
        self._vad_active = False
        self._deaf = False  # set_deaf: the mic is lent to "Teach me my name"
        self.last_heard: dict | None = None  # asleep: the last transcription and its name score
        self._safe_cache = None
        self.sent = 0  # poses streamed (for status and tests)

    # --- small helpers ------------------------------------------------------------------
    def _publish(self, type_: str, **fields) -> None:
        try:
            self.bus.publish({"type": type_, **fields})
        except Exception:
            log.exception("publish %s failed", type_)

    def _set_state(self, state: str, reason: str | None = None) -> None:
        if state == self._state:
            return
        log.info("presence: %s -> %s%s", self._state, state, f" ({reason})" if reason else "")
        self._state = state
        ev = {"state": state}
        if reason:
            ev["reason"] = reason
        self._publish("presence", **ev)

    def _wake_on(self) -> set[str]:
        return wake_triggers(_setting(self.settings, "wake_on", list(DEFAULT_WAKE_ON)))

    def _sleep_after_s(self) -> float:
        try:
            return max(0.5, float(_setting(self.settings, "sleep_after_min", DEFAULT_SLEEP_AFTER_MIN))) * 60.0
        except (TypeError, ValueError):
            return DEFAULT_SLEEP_AFTER_MIN * 60.0

    def _name(self) -> str:
        return str(_setting(self.settings, "name", "Reachy") or "Reachy")

    def _aliases(self) -> list[str]:
        """Learned ways whisper writes the name ("Teach me my name"), from the settings."""
        v = _setting(self.settings, "name_aliases", [])
        return [str(a) for a in v if str(a).strip()] if isinstance(v, (list, tuple)) else []

    def _person(self, t: Track, now: float) -> dict:
        fw, fh = t.frame_wh
        x, y, w, h = t.box
        return {"id": t.id, "yaw": round(t.yaw, 1), "pitch": round(-t.pitch, 1), "size": round(t.size, 3),
                "seen_for": round(max(0.0, now - t.first), 1), "close": t.close, "facing": t.is_facing,
                "box": [round(x / fw, 3), round(y / fh, 3), round(w / fw, 3), round(h / fh, 3)]}

    def _confirmed(self) -> list[Track]:
        return [t for t in self.tracker.tracks.values() if self.tracker.confirmed(t)]

    # --- read-only API ------------------------------------------------------------------
    @property
    def state(self) -> str:
        return self._state

    def people(self) -> list[dict]:
        now = self._clock()
        with self._lock:
            return [self._person(t, now) for t in sorted(self._confirmed(), key=lambda t: t.id)]

    def speaker_candidate(self, now: float | None = None) -> dict | None:
        """The person most likely talking to the robot: close and facing it, seen in the last
        second (the largest such face), or None."""
        now = self._clock() if now is None else now
        with self._lock:
            c = [t for t in self._confirmed() if t.close and t.is_facing and now - t.last <= SPEAKER_RECENT_S]
            return self._person(max(c, key=lambda t: t.size), now) if c else None

    @property
    def following(self) -> int | None:
        """The id being followed (None: nobody, or following off)."""
        return self._target if self._following else None

    @property
    def camera_on(self) -> bool:
        return self._camera_on

    @property
    def listening(self) -> bool:
        return self._listen_manual or self._listen_auto

    @property
    def speaking(self) -> bool:
        return self._speaking

    def status(self) -> dict:
        return {"presence": self._state, "people": self.people(), "following": self.following,
                "camera": self._camera_on, "listening": self.listening, "speaking": self._speaking,
                "last_heard": self.last_heard}

    # --- controls (the brain's) ---------------------------------------------------------
    def set_following(self, on: bool) -> None:
        with self._lock:
            self._following = bool(on)
            if not on:
                self._target = None

    def follow(self, who: int | str | None) -> bool:
        """A person id, "closest", or None (nobody). False if that id is not in view now
        (it is still remembered: followed if it comes back, else the closest)."""
        with self._lock:
            if who in (None, "none"):
                self._follow_mode, self._target = None, None
                return True
            if who == "closest":
                self._follow_mode = "closest"
                self._target = None
                self._pick_target(self._clock())
                return True
            pid = int(who)
            self._follow_mode = pid
            self._following = True
            t = self.tracker.tracks.get(pid)
            if t is not None and self.tracker.confirmed(t):
                self._target = pid
                if self._override and self._override.kind in ("glance", "idle", "search"):
                    self._override = None
                return True
            return False

    def look(self, yaw_deg: float, pitch_deg: float = 0.0, hold_s: float = 2.0) -> None:
        """Look that way (robot frame: yaw + = left, pitch + = up), body-led; following pauses
        for hold_s. Ignored while asleep."""
        now = self._clock()
        with self._lock:
            y, p = self.gaze.ctl._clamp(float(yaw_deg), -float(pitch_deg))
            self._override = _Override("look", y, p, now + max(0.1, float(hold_s)))

    def set_camera(self, on: bool) -> None:
        with self._lock:
            self._camera_on = bool(on)
            if not on:
                self._drop_all(self._clock())
                self._prev_small = None

    def set_deaf(self, on: bool) -> None:
        """Ignore the mic (while "Teach me my name" records the owner: no waking, no replies)."""
        self._deaf = bool(on)

    def set_listening_pose(self, on: bool) -> None:
        self._listen_manual = bool(on)

    def set_speaking(self, on: bool) -> None:
        now = self._clock()
        with self._lock:
            if on and not self._speaking:
                self._speaking_since = now
                self._last_interaction = now
            if not on and self._speaking:
                self._speaking_ended = now
                self._last_interaction = now
            self._speaking = bool(on)

    def set_conversing(self, on: bool) -> None:
        """The brain: a conversation is active (state "conversing"; no sleep timer meanwhile)."""
        now = self._clock()
        with self._lock:
            self._conversing = bool(on)
            self._last_interaction = now
            if self._state != "asleep":
                self._update_awake_state(now)

    def note_interaction(self) -> None:
        """The brain: someone talked to the robot (an addressed turn). Resets the sleep timer."""
        with self._lock:
            self._last_interaction = self._clock()

    def stay_awake(self, minutes: float) -> None:
        """No sleep for this long (the brain's stay_awake tool)."""
        now = self._clock()
        with self._lock:
            self._stay_awake_until = max(self._stay_awake_until, now + max(0.0, float(minutes)) * 60.0)
            self._last_interaction = now

    def wake(self) -> bool:
        return self._wake(self._clock(), "asked")

    def sleep(self) -> None:
        self._sleep(self._clock(), "asked")

    def snapshot(self) -> bytes:
        """The current camera view, JPEG (opens the camera if needed)."""
        cam = self._cam()
        if cam is None:
            raise RuntimeError("no camera")
        if hasattr(cam, "jpeg"):
            return cam.jpeg()
        frame = cam.frame() if hasattr(cam, "frame") else cam.read()
        if frame is None:
            raise RuntimeError("the camera gave no frame")
        from ..vision import _cv2

        ok, buf = _cv2().imencode(".jpg", frame, [_cv2().IMWRITE_JPEG_QUALITY, 80])
        if not ok:
            raise RuntimeError("could not encode the frame")
        return buf.tobytes()

    # --- wake and sleep -----------------------------------------------------------------
    def _wake(self, now: float, reason: str) -> bool:
        with self._lock:
            if self._state != "asleep":
                return True
            try:
                self.controller.wake()  # stop + wake_up behaviour; gaze waits until it is done
            except Exception as e:  # PowerOff, ...
                log.warning("could not wake (%s): %s", reason, e)
                self._publish("error", code="wake_failed", message=str(e))
                return False
            self._last_interaction = now
            self._last_motion = self._last_voice = -1e9
            self._paused = True
            self._override = None
            self._next_idle = now + self._rng.uniform(*IDLE_EVERY_S)
            self._set_state("conversing" if self._conversing else "idle", reason)
            return True

    def _sleep(self, now: float, reason: str) -> None:
        with self._lock:
            if self._state == "asleep":
                return
            self._set_state("asleep", reason)
            self._override = None
            self._target = None
            self._conversing = False
            self._listen_auto = False
            self._drop_all(now)
            try:
                self.controller.sleep()
            except Exception:
                log.exception("could not go to sleep")

    def _drop_all(self, now: float) -> None:
        for t in self.tracker.clear():
            if t.announced:
                self._publish("person_left", id=t.id)
        self._target = None

    # --- seeing -------------------------------------------------------------------------
    def _cam(self):
        if self._camera is None and self._camera_factory is not None:
            f = self._camera_factory
            if hasattr(f, "frame") or hasattr(f, "read"):
                self._camera = f
            else:
                self._camera = f()
                self._owns_camera = hasattr(self._camera, "read") and not hasattr(self._camera, "frame")
        return self._camera

    def _grab(self):
        cam = self._cam()
        if cam is None:
            return None
        if hasattr(cam, "frame"):
            f = cam.frame(timeout=2.0)
            if f is self._last_frame_obj:
                return None
            self._last_frame_obj = f
            return f
        return cam.read()

    def _detector_obj(self):
        if self._detector is None:
            from ..vision import make_detector

            self._detector = make_detector()
        return self._detector

    def _motion_check(self, frame: np.ndarray) -> bool:
        step = max(1, frame.shape[1] // 64)
        small = frame[::step, ::step].astype(np.float32)
        if small.ndim == 3:
            small = small.mean(axis=2)
        prev, self._prev_small = self._prev_small, small
        if prev is None or prev.shape != small.shape:
            return False
        return float(np.mean(np.abs(small - prev) > MOTION_LEVEL)) > MOTION_PIXELS

    def process_frame(self, frame: np.ndarray, now: float, faces=None) -> None:
        """One camera frame: motion check (asleep), faces, tracking, attention, wake by face.
        `faces` skips the detector (tests)."""
        if frame is None or not self._camera_on:
            return
        asleep = self._state == "asleep"
        if asleep:
            if self._motion_check(frame):
                self._last_motion = now
                self._check_motion_voice(now)
        if faces is None:
            faces = self._detector_obj().detect(frame)
        self.process_faces(faces, frame.shape[:2], now)

    def process_faces(self, faces, frame_hw, now: float) -> None:
        h, w = frame_hw[:2]
        f_px = focal_px(w, h, self.gaze.cfg.diag_fov_deg)
        with self._lock:
            dets = []
            for f in faces:
                yaw, pitch = self.gaze.direction(f.center, (h, w), f.w, now)
                dets.append((f, yaw, pitch, 2 * math.degrees(math.atan(f.w / 2 / f_px))))
            self.tracker.update(dets, (w, h), now)
            self._expire(now)
            if self._state == "asleep":
                if "face" in self._wake_on() and any(
                        self.tracker.confirmed(t) and now - t.first >= FACE_WAKE_S and t.updated
                        for t in self.tracker.tracks.values()):
                    self._wake(now, "face")
                return
            for t in self._confirmed():
                if not t.announced:
                    t.announced = True
                    p = self._person(t, now)
                    self._publish("person_appeared", id=t.id, yaw=p["yaw"], pitch=p["pitch"], size=p["size"],
                                  close=p["close"], facing=p["facing"])
            self._pick_target(now)
            tgt = self.tracker.tracks.get(self._target) if self._target is not None else None
            if tgt is not None and tgt.updated and self._following and self._override is None:
                self.gaze.aim_face(tgt.center, (h, w), tgt.box[2], now,
                                   deadband=LISTEN_DEADBAND_DEG if self.listening else None)
            self._update_awake_state(now)

    def _expire(self, now: float) -> None:
        for t in self.tracker.expire(now):
            if t.announced and self._state != "asleep":
                self._publish("person_left", id=t.id)
            if t.id == self._target:
                self._target = None
                if self._state != "asleep":  # look where they were, then the next person
                    self._override = _Override("search", t.yaw, t.pitch, now + SEARCH_S)
                if isinstance(self._follow_mode, int):
                    self._follow_mode = "closest"

    def _pick_target(self, now: float) -> None:
        if not self._following or self._follow_mode is None:
            self._target = None
            return
        cur = self.tracker.tracks.get(self._target) if self._target is not None else None
        if cur is not None:
            return
        if self._override is not None and self._override.kind == "search" and now < self._override.until:
            return
        people = self._confirmed()
        if not people:
            return
        chosen = None
        if isinstance(self._follow_mode, int):
            chosen = next((t for t in people if t.id == self._follow_mode), None)
        if chosen is None:
            chosen = max(people, key=lambda t: t.size)
        self._target = chosen.id
        self._next_glance = now + self._rng.uniform(*GLANCE_EVERY_S)
        if self._override is not None and self._override.kind in ("idle", "search"):
            self._override = None

    def _update_awake_state(self, now: float) -> None:
        if self._state == "asleep":
            return
        if self._conversing:
            self._set_state("conversing")
        elif self._confirmed():
            self._set_state("engaged")
        else:
            self._set_state("idle")

    # --- hearing ------------------------------------------------------------------------
    def _check_motion_voice(self, now: float) -> None:
        if (self._state == "asleep" and "motion_voice" in self._wake_on()
                and abs(self._last_motion - self._last_voice) <= MOTION_VOICE_S
                and now - max(self._last_motion, self._last_voice) <= MOTION_VOICE_S):
            self._wake(now, "motion_voice")

    def _vad_obj(self):
        if self._vad is None:
            from ..voice import EnergyVAD

            self._vad = EnergyVAD()
        return self._vad

    def process_audio(self, block: np.ndarray, now: float) -> None:
        """One conditioned 16 kHz mic block: voice activity, speech events, utterances to STT."""
        vad = self._vad_obj()
        deaf = self._deaf or self._speaking or now - self._speaking_ended < ECHO_TAIL_S or bool(
            getattr(self.hub, "speaker_busy", False))
        if deaf:  # never listen to ourselves
            if self._vad_active:
                vad.reset()
                self._speech_edge(False, now)
            return
        utt = vad.feed(block)
        if vad.active != self._vad_active:
            self._speech_edge(vad.active, now)
        if utt is not None:
            if self._vad_active:
                self._speech_edge(False, now)
            asleep = self._state == "asleep"
            if asleep and "name" not in self._wake_on():
                return
            if asleep:
                utt = utt[: int(16000 * ASLEEP_MAX_UTTERANCE_S)]
            try:
                self._stt_q.put_nowait((utt, now))
            except queue.Full:
                log.warning("speech-to-text is behind: an utterance was dropped")

    def _speech_edge(self, active: bool, now: float) -> None:
        self._vad_active = active
        if active:
            self._last_voice = now
            self._publish("speech_start")
            if self._state != "asleep":
                self._listen_auto = True
            self._check_motion_voice(now)
        else:
            self._publish("speech_end")
            self._listen_auto = False

    def _stt_obj(self):
        if self._stt is None:
            from ..voice import STTPool

            self._stt = STTPool(setting=lambda: self._stt_model or _setting(self.settings, "stt_model", None))
        return self._stt

    def transcribe(self, audio16k: np.ndarray) -> str:
        """Whisper with the name (and learned aliases) as its hint: the prompt reaches a shared
        model too (dashboard.live.SharedSTT), not only a WhisperSTT of our own. Asleep, the light
        wake model listens for the name; awake, the conversation model (the `stt_model` setting)."""
        from ..voice import transcribe

        purpose = "wake" if self._state == "asleep" else "conversation"
        prompt, hotwords = whisper_hint(self._name(), self._aliases(), purpose)
        return (transcribe(self._stt_obj(), audio16k, prompt=prompt, hotwords=hotwords, purpose=purpose)
                or "").strip()

    def handle_utterance(self, audio16k: np.ndarray, now: float | None = None) -> str | None:
        """Transcribe one utterance; publish name_called (named) or heard (awake). Returns the text."""
        now = self._clock() if now is None else now
        text = self.transcribe(audio16k)
        if not re.search(r"[A-Za-z0-9]", text):
            return None
        self.handle_text(text, now)
        return text

    def handle_text(self, text: str, now: float) -> None:
        m = match_name(text, self._name(), self._aliases())
        after = m.after if m.matched else None
        with self._lock:
            asleep = self._state == "asleep"
            if asleep:  # diagnostics: what it heard, and how close that was to its name
                log.info("heard %r -> name score %.2f (%s)", text, m.score, "match" if m.matched else "no match")
                self.last_heard = {"text": text, "score": round(m.score, 2), "matched": m.matched,
                                   "t": time.time()}
                self._publish("wake_heard", text=text, score=round(m.score, 2), matched=m.matched)
            if after is not None:
                if asleep and "name" not in self._wake_on():
                    return
                self._last_interaction = now
                self._publish("name_called", text=text, after=after)
                if asleep:
                    self._wake(now, "name")
                else:  # attention: the person talking to it, if it can tell
                    cand = self.speaker_candidate(now)
                    if cand is not None and self._following:
                        self._target = cand["id"]
                    if self._override is not None and self._override.kind in ("glance", "idle"):
                        self._override = None
                return
            if not asleep:
                self._publish("heard", text=text)

    # --- motion -------------------------------------------------------------------------
    def _resync(self, now: float) -> None:
        try:
            p = self.controller.pose()
        except Exception:
            return
        self.gaze.resync(p["body_yaw"] + p["yaw"], p["pitch"], now)
        self._antennas = np.array([p["antenna_right"], p["antenna_left"]], float)

    def tick(self, now: float) -> bool:
        """Housekeeping and one streamed pose. Returns True if a pose was sent."""
        with self._lock:
            dt = 0.0 if self._last_tick is None else min(max(now - self._last_tick, 0.0), 0.2)
            self._last_tick = now
            self._housekeeping(now)
            if self._state == "asleep":
                self._paused = True
                return False  # asleep: the controller holds the sleep pose; nothing moves
            if self.controller.busy:
                self._paused = True  # a move (brain, wake-up) runs: never fight it
                return False
            if self._paused:
                self._resync(now)
                self._paused = False
            pose = self._compose(now, dt)
            if pose is None:
                return False
            head, body, ant = pose
            ok = self.controller.stream_target(head=head, antennas=ant, body_yaw=body)
            if ok:
                self.sent += 1
            else:
                self._paused = True
            return ok

    def _housekeeping(self, now: float) -> None:
        self._expire(now)
        if self._state == "asleep":
            return
        self._update_awake_state(now)
        if now >= self._next_people:
            self._next_people = now + PEOPLE_EVERY_S
            self._publish("people", people=[self._person(t, now) for t in sorted(self._confirmed(), key=lambda t: t.id)])
        if (self._state != "conversing" and not self._speaking and not self.controller.busy
                and now - self._last_interaction >= self._sleep_after_s() and now >= self._stay_awake_until):
            self._sleep(now, "nobody talked to it")
            return
        ov = self._override
        if ov is not None and now >= ov.until:
            self._override = ov = None
            if not self._target_present():
                self.gaze.aim(0.0, 0.0)  # home after a look-around / search / look
            self._pick_target(now)
        quiet = not self.listening and not self._speaking
        if ov is None and quiet:
            tgt = self._target_present()
            if tgt is not None and self._state == "engaged" and now >= self._next_glance:
                self._glance(now, tgt)
            elif tgt is None and now >= self._next_idle:
                self._next_idle = now + self._rng.uniform(*IDLE_EVERY_S)
                self._override = _Override("idle", self._rng.uniform(-IDLE_YAW_DEG, IDLE_YAW_DEG),
                                           self._rng.uniform(-6.0, 3.0), now + self._rng.uniform(*IDLE_HOLD_S),
                                           rate=18.0)

    def _target_present(self) -> Track | None:
        if not self._following or self._target is None:
            return None
        return self.tracker.tracks.get(self._target)

    def _glance(self, now: float, tgt: Track) -> None:
        self._next_glance = now + self._rng.uniform(*GLANCE_EVERY_S)
        others = [t for t in self._confirmed() if t.id != tgt.id]
        if others:
            o = self._rng.choice(others)
            y, p = o.yaw, o.pitch
        else:  # curious: a small look off to one side
            y = tgt.yaw + self._rng.choice((-1, 1)) * self._rng.uniform(6.0, 12.0)
            p = tgt.pitch + self._rng.uniform(-4.0, 2.0)
        self._override = _Override("glance", y, p, now + self._rng.uniform(*GLANCE_HOLD_S), rate=30.0)

    def _compose(self, now: float, dt: float):
        ov = self._override
        rate, smoothing = None, None
        if ov is not None:
            self.gaze.aim(ov.yaw, ov.pitch)
            rate = ov.rate
            smoothing = 0.2
        elif self.listening:
            rate = LISTEN_RATE_DEG_S
        cmd = self.gaze.tick(now, rate=rate, smoothing=smoothing)

        # layers: listening (still, antennas up/forward) < idle breathing < speech wobble
        listening = self.listening and not self._speaking
        idle = self._state == "idle" and ov is None and not listening and not self._speaking
        z, pitch, roll = cmd.z, cmd.pitch, 0.0
        ant_want = np.zeros(2)
        if listening:
            ant_want = np.array(LISTEN_ANTENNAS_DEG, float)
        elif idle:
            s = math.sin(2 * math.pi * now / BREATHE_PERIOD_S)
            z += BREATHE_Z_MM * 0.5 * (1 + s)
            ant_want = np.array([BREATHE_ANTENNA_DEG * s, -BREATHE_ANTENNA_DEG * s])
        g_want = 1.0 if self._speaking else 0.0
        self._wobble_gain += float(np.clip(g_want - self._wobble_gain, -dt / 0.3, dt / 0.3))
        if self._wobble_gain > 0:
            wp, wr = self._wobble.at(now)
            pitch += self._wobble_gain * wp
            roll += self._wobble_gain * wr
        a = 1.0 - math.exp(-dt / 0.25) if dt > 0 else 0.0
        self._antennas = self._antennas + (ant_want - self._antennas) * a

        L = self.controller.mini.limits
        body = math.radians(cmd.body_yaw)
        head = P(z=z, yaw=cmd.gaze_yaw, pitch=pitch, roll=roll)
        key = (head.tobytes(), body)
        if self._safe_cache is not None and self._safe_cache[0] == key:  # holding still: same answer
            head = self._safe_cache[1]
        else:
            safe = C.lift_to_safe(head, body, z_max=L.z[1], min_gap_mm=L.min_gap_mm)
            self._safe_cache = (key, safe)
            head = safe
        if head is None:
            return None
        return head, body, np.radians(self._antennas)

    # --- threads ------------------------------------------------------------------------
    def start(self) -> None:
        if self._threads:
            return
        self._stop.clear()
        now = self._clock()
        with self._lock:
            asleep = bool(getattr(self.controller, "asleep", False))
            self._state = "asleep" if asleep else ("conversing" if self._conversing else "idle")
            self._last_interaction = now
            self._paused = True
            self._publish("presence", state=self._state, reason="start")
        for name, fn in (("presence-vision", self._vision_loop), ("presence-motion", self._motion_loop),
                         ("presence-mic", self._mic_loop), ("presence-stt", self._stt_loop)):
            t = threading.Thread(target=fn, name=name, daemon=True)
            t.start()
            self._threads.append(t)

    def stop(self) -> None:
        """Stop the reflexes. The robot stays where it is (the caller decides what comes next)."""
        self._stop.set()
        for t in self._threads:
            t.join(timeout=3)
        self._threads = []
        if self._owns_camera and self._camera is not None:
            try:
                self._camera.close()
            except Exception:
                pass
            self._camera = None
        m, self._mic = self._mic, None
        if m is not None:
            try:
                m.close()
            except Exception:
                pass

    @property
    def running(self) -> bool:
        return bool(self._threads) and not self._stop.is_set()

    def _vision_loop(self) -> None:
        fails = 0
        while not self._stop.is_set():
            period = 1.0 / (ASLEEP_FPS if self._state == "asleep" else AWAKE_FPS)
            t0 = self._clock()
            if self._camera_on and self._camera_factory is not None:
                try:
                    frame = self._grab()
                    fails = 0
                    if frame is not None:
                        self.process_frame(frame, self._clock())
                except Exception as e:
                    fails += 1
                    if fails in (1, 10) or fails % 100 == 0:
                        log.warning("presence camera: %s", e)
                    self._stop.wait(1.0)
                    continue
            self._stop.wait(max(0.005, period - (self._clock() - t0)))

    def _motion_loop(self) -> None:
        nxt = time.monotonic()
        while not self._stop.is_set():
            try:
                self.tick(self._clock())
            except Exception:
                log.exception("presence motion tick failed")
            nxt += TICK_S
            delay = nxt - time.monotonic()
            if delay < -0.2:
                nxt = time.monotonic()
            self._stop.wait(max(0.0, delay))

    def _mic_loop(self) -> None:
        if self._mic is None:
            if self.hub is None:
                return
            try:
                from ..audiohub import MicStream

                self._mic = MicStream(self.hub)
            except Exception as e:
                log.warning("presence: no mic (%s): hearing is off", e)
                return
        while not self._stop.is_set():
            try:
                block = self._mic.read(timeout=0.5)
            except Exception as e:
                log.warning("presence mic: %s", e)
                self._stop.wait(1.0)
                continue
            if block is not None and len(block):
                try:
                    self.process_audio(block, self._clock())
                except Exception:
                    log.exception("presence audio failed")

    def _stt_loop(self) -> None:
        while not self._stop.is_set():
            try:
                utt, t = self._stt_q.get(timeout=0.3)
            except queue.Empty:
                continue
            try:
                self.handle_utterance(utt, self._clock())
            except Exception:
                log.exception("speech-to-text failed")


def run_sim(seconds: float | None = None, camera: bool = True, mic: bool = False) -> None:
    """`python -m reachy.ai.presence`: the reflexes on a SIMULATED robot, printing events.

    Uses the real camera (index 0 or $REACHY_CAMERA) and, with mic=True, the real mic. Never
    opens the servo board.
    """
    from ..dashboard.camera import CameraHub
    from ..dashboard.controller import Controller
    from ..robot import ReachyMini
    from .bus import EventBus

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    mini = ReachyMini(sim=True)
    ctl = Controller(mini)
    bus = EventBus()
    bus.subscribe(lambda e: print({k: v for k, v in e.items() if k != "t"}, flush=True))
    cam = CameraHub() if camera else None
    hub = None
    if mic:
        from ..audiohub import default_hub

        hub = default_hub()
    eng = PresenceEngine(ctl, bus, cam, hub, {"wake_on": ["name", "face"], "sleep_after_min": 15})
    eng.start()
    try:
        t0 = time.monotonic()
        while seconds is None or time.monotonic() - t0 < seconds:
            time.sleep(1.0)
            p = ctl.pose()
            print(f"  state={eng.state} following={eng.following} gaze yaw={p['body_yaw'] + p['yaw']:+.1f} "
                  f"pitch={p['pitch']:+.1f} people={len(eng.people())}", flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        eng.stop()
        if cam is not None:
            cam.close()
        ctl.close()
        mini.close()


if __name__ == "__main__":  # pragma: no cover
    import argparse

    ap = argparse.ArgumentParser(description="AI-mode reflexes on a simulated robot")
    ap.add_argument("--seconds", type=float, default=None)
    ap.add_argument("--no-camera", action="store_true")
    ap.add_argument("--mic", action="store_true", help="also listen (wake word, heard events)")
    a = ap.parse_args()
    run_sim(a.seconds, camera=not a.no_camera, mic=a.mic)


__all__ = ["CLOSE_SIZE", "NameMatch", "PresenceEngine", "Tracker", "Track", "Gaze", "facing_score", "find_name",
           "match_name", "name_threshold", "normalize_alias", "phonetic_key", "sound_score", "wake_triggers",
           "whisper_hint"]
