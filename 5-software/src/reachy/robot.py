"""`ReachyMini`: the robot, with the same calls as Pollen's Reachy Mini SDK.

    from reachy import ReachyMini, create_head_pose

    with ReachyMini() as mini:                     # ReachyMini(sim=True) without hardware
        mini.wake_up()
        mini.goto_target(head=create_head_pose(pitch=-10), antennas=[0.4, -0.4], duration=1.0)
        mini.goto_target(body_yaw=np.radians(20), duration=1.0)
        mini.goto_sleep()

A 50 Hz control thread streams pulses to the board. Every target is clamped to SAFE limits,
interpolated (min-jerk) and, on top of that, every pulse is slew-limited, so nothing jumps.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass

import numpy as np

from . import collision as C
from . import kinematics as K
from .calibration import Calibration
from .hardware import Board, SimBoard

log = logging.getLogger("reachy.robot")

TICK = 0.02  # 50 Hz, the firmware's rate
# Each servo follows its target through a critically damped spring (zeta 1, FOLLOW_HZ): velocity
# and acceleration stay continuous, so nothing snaps. Speed and acceleration are capped, and for
# the six head servos the cap scales all six together, so the head keeps its shape when one leg
# is the fast one. (Smoothness research: 900 us/s clipped simple_nod in 16% of
# frames, and the old "stop at the target" rule snapped velocity to zero in one tick.)
MAX_SLEW_US_S = 3000.0  # speed cap per servo, us/s (~270 deg/s)
HARD_SLEW_US_S = 4000.0  # never above this, whatever a caller sets
ACCEL_US_S2 = 35000.0  # acceleration cap, us/s^2
FOLLOW_HZ = 3.0  # natural frequency of the follower spring
HEAD = range(6)


@dataclass
class Limits:
    """What the hobby head is allowed to do (mm, degrees)."""

    x: tuple[float, float] = (-12, 12)
    y: tuple[float, float] = (-12, 12)
    z: tuple[float, float] = (-20, 20)
    roll: tuple[float, float] = (-25, 25)
    pitch: tuple[float, float] = (-30, 30)
    yaw: tuple[float, float] = (-40, 40)  # head yaw relative to the body
    body_yaw: tuple[float, float] = (-60, 60)
    antenna: tuple[float, float] = (-160, 160)  # 0 = up, +-160 = pointing down (sleep); the pulse clamp stops them at vertical
    joint: float = 45.0  # any Stewart arm, either way from level
    # Head-to-body clearance kept at all times (real mm; see collision.py). The servos have
    # no feedback, so this is checked in software for every pose before it is sent.
    min_gap_mm: float = 3.0



def _log_so3(r: np.ndarray) -> np.ndarray:
    c = np.clip((np.trace(r) - 1) / 2, -1, 1)
    a = np.arccos(c)
    if a < 1e-9:
        return np.zeros(3)
    w = np.array([r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1]]) / (2 * np.sin(a))
    return w * a


def _exp_so3(v: np.ndarray) -> np.ndarray:
    a = np.linalg.norm(v)
    if a < 1e-12:
        return np.eye(3)
    k = v / a
    kx = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(a) * kx + (1 - np.cos(a)) * kx @ kx


def interpolate_pose(a: np.ndarray, b: np.ndarray, s: float) -> np.ndarray:
    out = np.eye(4)
    out[:3, 3] = a[:3, 3] + (b[:3, 3] - a[:3, 3]) * s
    out[:3, :3] = a[:3, :3] @ _exp_so3(_log_so3(a[:3, :3].T @ b[:3, :3]) * s)
    return out


def minjerk(s: float) -> float:
    s = min(1.0, max(0.0, s))
    return s**3 * (10 - 15 * s + 6 * s * s)


INTERPOLATIONS = {
    "minjerk": minjerk,
    "linear": lambda s: min(1.0, max(0.0, s)),
    "ease_in_out": lambda s: 0.5 - 0.5 * np.cos(np.pi * min(1.0, max(0.0, s))),
}


@dataclass
class _State:
    head: np.ndarray
    body_yaw: float
    antennas: np.ndarray

    def copy(self) -> "_State":
        return _State(self.head.copy(), float(self.body_yaw), self.antennas.copy())


class ReachyMini:
    def __init__(self, port: str | None = None, sim: bool = False, calibration: Calibration | str | None = None,
                 limits: Limits | None = None, slew_us_s: float = MAX_SLEW_US_S):
        self.cal = calibration if isinstance(calibration, Calibration) else Calibration.load(calibration)
        self.limits = limits or Limits()
        self.slew_us_s = min(slew_us_s, HARD_SLEW_US_S)
        self._timeline = None  # (t0, t, heads, antennas, body_yaw, speed): played by the loop itself
        self.board = SimBoard(self.cal.pulses(np.zeros(6), 0.0, [0.0, 0.0])) if (sim or port == "sim") else Board(port)
        start_us = self.board.now()
        if start_us is None:
            raise RuntimeError("the servo board did not answer '?': is firmware/main.py running?")
        self._us = [float(v) for v in start_us]
        self._vel = [0.0] * len(self._us)
        q, yaw, ant = self.cal.angles(start_us)
        try:
            head = self.cal.trim_matrix() @ K.fk(q, yaw)
        except Exception:  # pulses from before calibration, etc.
            head = np.eye(4)
        self._cmd = _State(head, yaw, ant)
        self._goal = self._cmd.copy()
        self._traj: tuple[_State, _State, float, float, callable] | None = None
        self._lock = threading.Lock()
        self._warned = ""
        self._trim_inv = np.linalg.inv(self.cal.trim_matrix())
        C.OFFSET_MM = self.cal.clearance_offset_mm
        self._stop = threading.Event()
        self._ticks: deque = deque(maxlen=250)  # loop start times (monotonic s): for loop_stats() only
        self._thread = threading.Thread(target=self._loop, name="reachy-control", daemon=True)
        self._thread.start()

    # --- context manager ----------------------------------------------------------------
    def __enter__(self) -> "ReachyMini":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        """Stop streaming. The board keeps holding the last pose (firmware HOLD)."""
        self._stop.set()
        self._thread.join(timeout=1)
        self.board.close()

    # --- targets ------------------------------------------------------------------------
    def _clamp(self, st: _State) -> _State:
        L = self.limits
        h = st.head.copy()
        h[0, 3], h[1, 3], h[2, 3] = (np.clip(h[i, 3], *lim) for i, lim in enumerate((L.x, L.y, L.z)))
        roll, pitch, yaw = np.degrees(K.matrix_to_rpy(h[:3, :3]))
        body = float(np.clip(np.degrees(st.body_yaw), *L.body_yaw))
        rel = np.clip(yaw - body, *L.yaw)
        h[:3, :3] = K.rpy_matrix(*np.radians([np.clip(roll, *L.roll), np.clip(pitch, *L.pitch), body + rel]))
        ant = np.radians(np.clip(np.degrees(st.antennas), *L.antenna))
        safe = C.lift_to_safe(h, np.radians(body), z_max=L.z[1], min_gap_mm=L.min_gap_mm)
        if safe is None:  # no height clears the body: refuse the move, keep the current goal
            log.warning("pose refused: the head would touch the body")
            with self._lock:
                return self._goal.copy()
        return _State(safe, np.radians(body), ant)

    def _merge(self, head, antennas, body_yaw) -> _State:
        with self._lock:
            g = self._goal.copy()
        if head is not None:
            g.head = np.array(head, float)
        if antennas is not None:
            g.antennas = np.array(antennas, float)
        if body_yaw is not None:
            g.body_yaw = float(body_yaw)
        return self._clamp(g)

    def set_target(self, head=None, antennas=None, body_yaw=None) -> None:
        """Go there now (still slew-limited). For streaming: call it every tick."""
        g = self._merge(head, antennas, body_yaw)
        with self._lock:
            self._goal = g
            self._traj = None
            self._timeline = None
            self._cmd = g.copy()

    def goto_target(self, head=None, antennas=None, duration: float = 0.5, method: str = "minjerk",
                    body_yaw=None, wait: bool = True) -> None:
        """Move smoothly to the target in `duration` seconds.

        head: 4x4 pose relative to neutral (see `create_head_pose`), antennas: [right, left] rad,
        body_yaw: rad. Anything left None keeps its current goal.
        """
        g = self._merge(head, antennas, body_yaw)
        f = INTERPOLATIONS[method]
        with self._lock:
            start = self._cmd.copy()
            self._goal = g
            self._timeline = None
            self._traj = (start, g, time.monotonic(), max(duration, TICK), f)
        if wait:
            self.wait()

    def play_timeline(self, t, heads, antennas, body_yaw, speed: float = 1.0, stop=None) -> bool:
        """Play a pre-planned trajectory (times s, head poses, antennas, body yaw), evaluated by the
        control loop at its own tick time: no second clock to beat against. Blocks; returns False
        if `stop` (an Event) ended it, holding where it was. Poses must already be safe
        (moves.retarget plans them so); the loop still checks every tick."""
        t = np.asarray(t, float)
        with self._lock:
            self._traj = None
            self._timeline = (time.monotonic(), t, np.asarray(heads, float), np.asarray(antennas, float),
                              np.asarray(body_yaw, float), float(speed))
        end = time.monotonic() + t[-1] / speed + 0.1
        while time.monotonic() < end:
            if stop is not None and stop.is_set():
                with self._lock:
                    self._timeline = None
                    self._goal = self._cmd.copy()
                return False
            with self._lock:
                if self._timeline is None:  # replaced by another command
                    return False
            time.sleep(TICK)
        with self._lock:
            self._timeline = None
            self._goal = self._cmd.copy()
        return True

    def _timeline_state(self, now: float):
        t0, t, heads, ant, by, speed = self._timeline
        tt = (now - t0) * speed
        if tt >= t[-1]:
            return _State(heads[-1].copy(), float(by[-1]), ant[-1].copy())
        i = int(np.searchsorted(t, tt, side="right") - 1)
        i = max(0, min(i, len(t) - 2))
        f = float(np.clip((tt - t[i]) / max(t[i + 1] - t[i], 1e-6), 0.0, 1.0))
        return _State(interpolate_pose(heads[i], heads[i + 1], f), float(by[i] + (by[i + 1] - by[i]) * f),
                      ant[i] + (ant[i + 1] - ant[i]) * f)

    def wait(self) -> None:
        """Block until the current goto_target has finished."""
        while True:
            with self._lock:
                t = self._traj
            if t is None or time.monotonic() >= t[2] + t[3]:
                break
            time.sleep(TICK)
        time.sleep(2 * TICK)

    def look_at_world(self, x: float, y: float, z: float, duration: float = 0.8, wait: bool = True) -> None:
        """Turn the face towards a point (mm, world frame, origin at the neutral head centre)."""
        d = np.array([x, y, z], float)
        yaw = np.arctan2(d[1], d[0])
        pitch = -np.arctan2(d[2], np.hypot(d[0], d[1]))
        self.goto_target(head=K.create_head_pose(pitch=pitch, yaw=yaw, degrees=False), duration=duration, wait=wait)

    # --- state --------------------------------------------------------------------------
    def get_current_head_pose(self) -> np.ndarray:
        with self._lock:
            return self._cmd.head.copy()

    def get_current_body_yaw(self) -> float:
        with self._lock:
            return float(self._cmd.body_yaw)

    def get_present_antenna_joint_positions(self) -> list[float]:
        with self._lock:
            return self._cmd.antennas.tolist()

    def get_current_joint_positions(self):
        """(six Stewart joint angles rad, body_yaw rad), from the pose being commanded."""
        with self._lock:
            st = self._cmd.copy()
        return K.ik(self._trim_inv @ st.head, st.body_yaw).joints.tolist(), st.body_yaw

    @property
    def pulses(self) -> list[int]:
        return [int(round(v)) for v in self._us]

    @property
    def board_resets(self) -> int:
        return self.board.resets

    # --- behaviours (Pollen names) ------------------------------------------------------
    def wake_up(self) -> None:
        from .behaviors import wake_up
        wake_up(self)

    def goto_sleep(self) -> None:
        from .behaviors import goto_sleep
        goto_sleep(self)

    # --- reconnect ----------------------------------------------------------------------
    def _reconnect(self) -> None:
        """The board went away (USB unplugged or reset): wait for it, reopen it, and carry on
        from the pulses it reports, so the follower eases back to the commanded pose."""
        if self.board.simulated:
            time.sleep(0.5)
            return
        port = getattr(self.board, "port", None)
        try:
            self.board.close()
        except Exception:
            pass
        while not self._stop.is_set():
            time.sleep(1.0)
            try:
                b = Board(None)  # find it again: the port name can change on re-plug
            except Exception:
                continue
            now_us = b.now()
            if now_us is None:
                b.close()
                continue
            self.board = b
            self._us = [float(v) for v in now_us]
            self._vel = [0.0] * len(self._us)
            log.warning("servo board back on %s (was %s): easing to the commanded pose", b.port, port)
            return

    # --- control loop -------------------------------------------------------------------
    def loop_stats(self) -> dict:
        """The control loop's measured rate (Hz) and tick jitter (ms, p95 of |interval - TICK|)
        over the last ~250 ticks (for the app's Dev mode)."""
        t = np.asarray(list(self._ticks), float)
        if t.size < 3:
            return {"rate_hz": None, "jitter_p95_ms": None, "target_hz": round(1.0 / TICK, 1), "ticks": int(t.size)}
        dt = np.diff(t)
        return {"rate_hz": round(float(1.0 / dt.mean()), 1),
                "jitter_p95_ms": round(float(np.percentile(np.abs(dt - TICK), 95) * 1000), 2),
                "target_hz": round(1.0 / TICK, 1), "ticks": int(t.size)}

    def _loop(self) -> None:
        next_t = time.monotonic()
        last_ok = None
        while not self._stop.is_set():
            now = time.monotonic()
            self._ticks.append(now)  # measurement only: nothing in the loop reads it
            with self._lock:
                if self._timeline is not None:
                    self._cmd = self._timeline_state(now)
                elif self._traj is not None:
                    a, b, t0, dur, f = self._traj
                    s = f((now - t0) / dur)
                    st = _State(interpolate_pose(a.head, b.head, s), a.body_yaw + (b.body_yaw - a.body_yaw) * s,
                                a.antennas + (b.antennas - a.antennas) * s)
                    self._cmd = st
                    if now >= t0 + dur:
                        self._traj = None
                st = self._cmd.copy()
            r = K.ik(self._trim_inv @ st.head, st.body_yaw)  # command the inverse of the head's real offset
            clear = C.is_safe(st.head, st.body_yaw, self.limits.min_gap_mm)
            if r.ok and clear and np.max(np.abs(np.degrees(r.joints))) <= self.limits.joint:
                last_ok = r.joints
                self.last_safe_body_yaw = st.body_yaw
            elif self._warned != (r.reason or ("too close to the body" if not clear else "joint limit")):
                self._warned = r.reason or ("too close to the body" if not clear else "joint limit")
                log.warning("head pose not reachable (%s): holding the last good one", self._warned)
            joints = last_ok if last_ok is not None else K.ik(np.eye(4)).joints
            yaw = st.body_yaw if last_ok is joints and r.ok and clear else getattr(self, "last_safe_body_yaw", 0.0)
            want = self.cal.pulses(joints, yaw, st.antennas)
            wn = 2 * np.pi * FOLLOW_HZ
            acc = [wn * wn * (w - u) - 2 * wn * v for u, w, v in zip(self._us, want, self._vel)]
            acc = [float(np.clip(a, -ACCEL_US_S2, ACCEL_US_S2)) for a in acc]
            vel = [v + a * TICK for v, a in zip(self._vel, acc)]
            head_peak = max(abs(vel[k]) for k in HEAD)
            if head_peak > self.slew_us_s:  # slow the six head servos together: the head keeps its shape
                for k in HEAD:
                    vel[k] *= self.slew_us_s / head_peak
            for k in range(6, len(vel)):
                vel[k] = float(np.clip(vel[k], -self.slew_us_s, self.slew_us_s))
            self._vel = vel
            self._us = [u + v * TICK for u, v in zip(self._us, vel)]
            try:
                self.board.send([round(v, 1) for v in self._us])
            except Exception as e:  # unplugged
                log.error("servo board write failed: %s", e)
                self._reconnect()
            next_t += TICK
            time.sleep(max(0.0, next_t - time.monotonic()))
            if time.monotonic() - next_t > 0.2:
                next_t = time.monotonic()
