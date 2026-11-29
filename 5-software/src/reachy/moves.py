"""Pollen's recorded moves (emotions and dances from Hugging Face), retargeted for this robot.

Libraries (Apache-2.0, pollen-robotics on the Hub):
- `emotions`: pollen-robotics/reachy-mini-emotions-library (~85 moves, each with a sound)
- `dances`:   pollen-robotics/reachy-mini-dances-library   (~19 moves, motion only)

Each move is a 50 Hz trajectory of head pose (world, metres, relative to Pollen's neutral),
antennas (rad) and body yaw (rad). Pollen's head reaches much further than ours can without
the face touching the body, so `retarget` reshapes every frame:
- yaw: the head still looks where Pollen's did, but the BODY does the turning; the head stays
  within +-REL_YAW of the body (relative head yaw is what brings it to the rim)
- pitch/roll scaled by ROT_SCALE, x/y by XY_SCALE, z by Z_SCALE around the awake height
- antennas clipped to the robot's limits
- then every frame is checked against the shell meshes and lifted where it must be
The retargeted trajectory is cached, so playback is just streaming it.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import subprocess
import threading
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

from . import collision as C
from .behaviors import AWAKE_Z
from . import kinematics as K
from .kinematics import matrix_to_rpy, rpy_matrix
from .robot import interpolate_pose

log = logging.getLogger("reachy.moves")

LIBRARIES = {
    "emotions": "pollen-robotics/reachy-mini-emotions-library",
    "dances": "pollen-robotics/reachy-mini-dances-library",
}
REL_YAW = 6.0  # deg: head yaw relative to the body, at most
ROT_SCALE = 0.7
XY_SCALE = 0.4
Z_SCALE = 0.5
RETARGET_VERSION = 4  # 4: antennas +-160 (re-seated); 2: lift smoothed over LIFT_SMOOTH_S; 3: zero-phase smoothing
SMOOTH_SIGMA_S = 0.03  # zero-phase Gaussian on the recording (~5 Hz cutoff): removes speed spikes
LIFT_SMOOTH_S = 0.25  # the safety lift ramps in/out over this


def data_dir() -> Path:
    env = os.environ.get("REACHY_DATA")
    return Path(env) if env else Path(__file__).resolve().parents[2] / "data" / "hf"


def library_path(lib: str, download: bool = True) -> Path:
    repo = LIBRARIES[lib]
    p = data_dir() / repo.split("/")[1]
    if not p.exists() and download:
        from huggingface_hub import snapshot_download  # `moves` extra

        snapshot_download(repo_id=repo, repo_type="dataset", local_dir=p)
    return p


@dataclass
class Move:
    name: str
    library: str
    description: str
    t: np.ndarray  # s
    head: np.ndarray  # (n, 4, 4), Pollen frame, metres
    antennas: np.ndarray  # (n, 2) rad
    body_yaw: np.ndarray  # (n,) rad
    sound: Path | None

    @property
    def duration(self) -> float:
        return float(self.t[-1])


def load_move(path: Path, library: str) -> Move:
    d = json.loads(path.read_text())
    frames = d["set_target_data"]
    t = np.asarray(d["time"], float)
    head = np.array([np.array(f["head"], float).reshape(4, 4) for f in frames])
    ant = np.array([f.get("antennas", [0.0, 0.0]) for f in frames], float)
    yaw = np.array([f.get("body_yaw", 0.0) or 0.0 for f in frames], float)
    sound = next((path.with_suffix(s) for s in (".ogg", ".wav") if path.with_suffix(s).exists()), None)
    return Move(path.stem, library, d.get("description", ""), t - t[0], head, ant, yaw, sound)


def list_moves(lib: str | None = None) -> dict[str, list[str]]:
    libs = [lib] if lib else list(LIBRARIES)
    return {l: sorted(p.stem for p in library_path(l).glob("*.json")) for l in libs}


def short(description: str, width: int = 80) -> str:
    """The first sentence of a move's description, cut to `width` characters."""
    s = " ".join(description.split())
    for end in (". ", "! ", "? "):
        if end in s:
            s = s[: s.index(end) + 1]
            break
    return s if len(s) <= width else s[: width - 1].rstrip() + "\u2026"


def catalog(lib: str | None = None, download: bool = True) -> list[dict]:
    """Every move with its library, short and full description, duration (s) and whether it has a sound.

    With download=False a library that is not on disk is just left out (the dashboard never
    downloads from inside a request).
    """
    out = []
    for l in ([lib] if lib else list(LIBRARIES)):
        root = library_path(l, download=download)
        if root.exists():
            out += [dict(m) for m in _library_catalog(str(root), l, root.stat().st_mtime_ns)]
    return out


@lru_cache(maxsize=8)
def _library_catalog(root: str, lib: str, _mtime: int) -> tuple[dict, ...]:  # cached until the folder changes
    out = []
    for p in sorted(Path(root).glob("*.json")):
        try:
            d = json.loads(p.read_text())
            t = d["time"]
            dur = float(t[-1] - t[0])
        except (ValueError, KeyError, IndexError, TypeError):
            continue  # not a move file
        desc = d.get("description", "") or ""
        out.append({"name": p.stem, "library": lib, "short": short(desc), "description": desc,
                    "duration": round(dur, 2), "sound": any(p.with_suffix(x).exists() for x in (".ogg", ".wav"))})
    return tuple(out)


def find(name: str) -> Move:
    for lib in LIBRARIES:
        p = library_path(lib) / f"{name}.json"
        if p.exists():
            return load_move(p, lib)
    raise KeyError(f"no move called {name!r}; see `reachy moves`")


# --- retargeting --------------------------------------------------------------------------
@dataclass
class Plan:
    """A retargeted move, ready to stream: our head poses (mm, relative to neutral)."""

    name: str
    t: np.ndarray
    head: np.ndarray
    antennas: np.ndarray
    body_yaw: np.ndarray
    lifted: int  # frames that had to be raised to clear the body
    sound: Path | None


def _gauss_smooth(x: np.ndarray, sigma_frames: float) -> np.ndarray:
    """Zero-phase Gaussian smoothing along axis 0 (no delay), edges held."""
    if sigma_frames <= 0.3 or len(x) < 3:
        return x
    r = int(np.ceil(3 * sigma_frames))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma_frames) ** 2)
    k /= k.sum()
    pad = np.pad(x, [(r, r)] + [(0, 0)] * (x.ndim - 1), mode="edge")
    return np.apply_along_axis(lambda c: np.convolve(c, k, mode="valid"), 0, pad)


def smooth_move(move: Move) -> Move:
    """The same move with its sharp speed spikes taken out (zero-phase, SMOOTH_SIGMA_S)."""
    n = len(move.t)
    if n < 3:
        return move
    dt = float(np.median(np.diff(move.t)))
    sig = SMOOTH_SIGMA_S / max(dt, 1e-3)
    rpy = np.unwrap(np.array([matrix_to_rpy(h[:3, :3]) for h in move.head]), axis=0)
    xyz = move.head[:, :3, 3]
    rpy, xyz = _gauss_smooth(rpy, sig), _gauss_smooth(xyz, sig)
    heads = np.repeat(np.eye(4)[None], n, axis=0)
    for i in range(n):
        heads[i, :3, :3] = rpy_matrix(*rpy[i])
        heads[i, :3, 3] = xyz[i]
    return Move(move.name, move.library, move.description, move.t, heads,
                _gauss_smooth(move.antennas, sig), _gauss_smooth(np.unwrap(move.body_yaw), sig), move.sound)


def retarget(move: Move, limits=None) -> Plan:
    from .robot import Limits

    move = smooth_move(move)

    L = limits or Limits()
    n = len(move.t)
    heads = np.empty((n, 4, 4))
    body = np.empty(n)
    lifted = 0
    for i in range(n):
        h = move.head[i]
        roll, pitch, yaw = matrix_to_rpy(h[:3, :3])
        by = move.body_yaw[i]
        rel = np.clip(np.degrees(yaw - by), -REL_YAW, REL_YAW)
        body_deg = np.clip(np.degrees(yaw) - rel, *L.body_yaw)  # the body takes the rest
        yaw_deg = body_deg + rel
        r = np.clip(np.degrees(roll) * ROT_SCALE, *L.roll)
        p = np.clip(np.degrees(pitch) * ROT_SCALE, *L.pitch)
        x, y, z = h[:3, 3] * 1000.0
        out = np.eye(4)
        out[:3, :3] = rpy_matrix(*np.radians([r, p, yaw_deg]))
        out[:3, 3] = [np.clip(x * XY_SCALE, *L.x), np.clip(y * XY_SCALE, *L.y),
                      np.clip(AWAKE_Z + z * Z_SCALE, L.z[0], L.z[1])]
        safe = C.lift_to_safe(out, np.radians(body_deg), z_max=L.z[1], min_gap_mm=L.min_gap_mm + 1.0)
        if safe is None:  # cannot clear: drop the tilt, keep the turn
            out[:3, :3] = rpy_matrix(0.0, 0.0, np.radians(yaw_deg))
            safe = C.lift_to_safe(out, np.radians(body_deg), z_max=L.z[1], min_gap_mm=L.min_gap_mm + 1.0)
            if safe is None:
                safe = heads[i - 1] if i else np.eye(4)
                body_deg = np.degrees(body[i - 1]) if i else 0.0
        if abs(safe[2, 3] - out[2, 3]) > 0.05:
            lifted += 1
        heads[i] = safe
        body[i] = np.radians(body_deg)
    # The lift (how far a frame was raised to clear the body) jumps where it starts and stops.
    # Smooth it: a running max over +-w then a running mean over +-w. Every frame still gets
    # at least its own lift (its index lies in every window the mean averages).
    base_z = np.array([np.clip(AWAKE_Z + move.head[i][2, 3] * 1000.0 * Z_SCALE, L.z[0], L.z[1]) for i in range(n)])
    lift = np.maximum(heads[:, 2, 3] - base_z, 0.0)
    dt = float(np.median(np.diff(move.t))) if n > 1 else 0.02
    w = max(1, int(round(LIFT_SMOOTH_S / max(dt, 1e-3))))
    if lift.any():
        pad = np.pad(lift, w, mode="edge")
        mx = np.array([pad[k:k + 2 * w + 1].max() for k in range(n + 2 * w)])[w:-w] if n else lift
        pad2 = np.pad(mx, w, mode="edge")
        smooth = np.convolve(pad2, np.ones(2 * w + 1) / (2 * w + 1), mode="valid")
        heads[:, 2, 3] = np.minimum(base_z + np.maximum(smooth, lift), L.z[1])
    ant = np.clip(move.antennas, *np.radians(L.antenna))
    return Plan(move.name, move.t, heads, ant, body, lifted, move.sound)


def _cache_path(move: Move) -> Path:
    key = hashlib.sha1(f"{RETARGET_VERSION}{REL_YAW}{ROT_SCALE}{XY_SCALE}{Z_SCALE}{AWAKE_Z}{C.OFFSET_MM}{C.MIN_GAP_MM}{SMOOTH_SIGMA_S}{K.ROD_MM}"
                       .encode() + move.head.tobytes()).hexdigest()[:12]
    return data_dir() / "plans" / f"{move.library}-{move.name}-{key}.npz"


def plan(move: Move) -> Plan:
    p = _cache_path(move)
    if p.exists():
        d = np.load(p)
        return Plan(move.name, d["t"], d["head"], d["antennas"], d["body_yaw"], int(d["lifted"]), move.sound)
    pl = retarget(move)
    p.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(p, t=pl.t, head=pl.head, antennas=pl.antennas, body_yaw=pl.body_yaw, lifted=pl.lifted)
    return pl


# --- playback -----------------------------------------------------------------------------
def _play_sound(path: Path, stop: threading.Event) -> None:
    """A move's sound, through the process's AudioHub: it waits (briefly) for speech or the
    power probe to finish rather than playing over them, and is skipped if they take longer."""
    try:
        import soundfile as sf

        from .audiohub import SpeakerBusy, default_hub

        data, sr = sf.read(str(path), dtype="float32")
        try:
            default_hub().play(data, sr, stop=stop, timeout=0.5, who="move sound")
        except SpeakerBusy as e:
            log.info("move sound skipped: speaker busy (%s)", e)
    except Exception as e:  # no sound extra / no device: the move still plays
        log.info("move sound skipped: %s", e)


def play(mini, name_or_move, speed: float = 1.0, sound: bool = True, stop: threading.Event | None = None) -> Plan:
    """Play a recorded move on the robot (blocking). Starts and ends with a smooth glide;
    started from sleep, it comes alive first (`behaviors.come_alive`).

    `stop` (an Event) ends it early: playback stops within one tick and the head holds where it
    is (no glide back). The caller's Event is only read, never set.
    """
    if speed <= 0:
        raise ValueError("speed must be > 0")
    move = find(name_or_move) if isinstance(name_or_move, str) else name_or_move
    pl = plan(move)
    stop = stop or threading.Event()
    from .behaviors import come_alive

    come_alive(mini)  # from sleep: up to the awake pose first, so the glide in starts awake
    if stop.is_set():
        return pl
    mini.goto_target(head=pl.head[0], antennas=pl.antennas[0], body_yaw=float(pl.body_yaw[0]), duration=0.8)
    if stop.is_set():
        return pl
    done = threading.Event()  # ends the sound with the motion, without touching the caller's `stop`
    snd = None
    if sound and pl.sound is not None and speed == 1.0:  # the sound cannot follow another speed
        snd = threading.Thread(target=_play_sound, args=(pl.sound, done), daemon=True)
        snd.start()
    try:
        # the control loop plays the plan at its own tick time (no second clock to beat against)
        mini.play_timeline(pl.t, pl.head, pl.antennas, pl.body_yaw, speed=speed, stop=stop)
    finally:
        done.set()
        if snd:
            snd.join(timeout=1)
    if stop.is_set():
        return pl
    from .behaviors import neutral

    neutral(mini, 0.8)
    return pl


def warm_cache(libs=None, log_every: int = 10) -> int:
    """Plan every move now (with the calibration's clearance offset, as the robot will), so the
    first play of each starts at once. Returns how many were planned. Slow: run it in the
    background (`python -m reachy.moves`)."""
    from .calibration import Calibration

    C.OFFSET_MM = Calibration.load().clearance_offset_mm
    n = 0
    for lib, names in list_moves(libs).items():
        for name in names:
            mv = find(name)
            if not _cache_path(mv).exists():
                plan(mv)
                n += 1
                if n % log_every == 0:
                    log.info("planned %d moves", n)
    return n


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")
    t0 = time.monotonic()
    print(f"planned {warm_cache()} moves in {time.monotonic() - t0:.0f} s")
