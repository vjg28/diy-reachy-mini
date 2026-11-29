"""What the dashboard does to the robot, without any web framework.

One `Controller` wraps the server's one `ReachyMini`. It runs behaviours in a thread, one at a
time, and can cancel the running one ("Stop / hold") between any two of its moves. Behaviours are
plain functions that call `goto_target` / `set_target`, so cancelling works by handing them a
stand-in robot that checks a stop flag before every move and while it waits.
"""

from __future__ import annotations

import importlib
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import asdict

import numpy as np

from .. import kinematics as K
from ..behaviors import BEHAVIORS, SLEEP, SLEEP_ANTENNAS
from ..robot import TICK

log = logging.getLogger("reachy.dashboard")

POSE_KEYS = ("x", "y", "z", "roll", "pitch", "yaw", "body_yaw", "antenna_right", "antenna_left")


class Busy(RuntimeError):
    """A behaviour is already running."""


class PowerOff(RuntimeError):
    """The robot's power is off (the power monitor says so): it cannot wake up."""


class Cancelled(Exception):
    """Raised inside a behaviour thread when Stop was pressed."""


class _WriteFailures(logging.Handler):
    """Notices the robot's 'servo board write failed' log lines: that is how a lost board shows."""

    def __init__(self) -> None:
        super().__init__(logging.ERROR)
        self.last = 0.0

    def emit(self, record: logging.LogRecord) -> None:
        if "write failed" in record.getMessage():
            self.last = time.monotonic()


class _CancellableMini:
    """The real robot, as a behaviour sees it, except every move first checks the stop flag."""

    def __init__(self, mini, ctl: "Controller"):
        self._mini = mini
        self._ctl = ctl

    def __getattr__(self, name):
        return getattr(self._mini, name)

    def _check(self) -> None:
        if self._ctl._cancel.is_set():
            raise Cancelled()

    def set_target(self, head=None, antennas=None, body_yaw=None) -> None:
        with self._ctl._move_lock:
            self._check()
            self._mini.set_target(head=head, antennas=antennas, body_yaw=body_yaw)

    def goto_target(self, head=None, antennas=None, duration: float = 0.5, method: str = "minjerk",
                    body_yaw=None, wait: bool = True) -> None:
        with self._ctl._move_lock:
            self._check()
            self._mini.goto_target(head=head, antennas=antennas, duration=duration, method=method,
                                   body_yaw=body_yaw, wait=False)
            end = time.monotonic() + max(duration, TICK) + 2 * TICK
        if wait:
            self._sleep_until(end)

    def wait(self) -> None:  # every goto_target above already waited
        self._check()

    def look_at_world(self, x, y, z, duration: float = 0.8, wait: bool = True) -> None:
        d = np.array([x, y, z], float)
        yaw = np.arctan2(d[1], d[0])
        pitch = -np.arctan2(d[2], np.hypot(d[0], d[1]))
        self.goto_target(head=K.create_head_pose(pitch=pitch, yaw=yaw, degrees=False), duration=duration, wait=wait)

    def _sleep_until(self, end: float) -> None:
        while (left := end - time.monotonic()) > 0:
            if self._ctl._cancel.wait(min(left, TICK)):
                raise Cancelled()


class Controller:
    def __init__(self, mini):
        self.mini = mini
        self._run_lock = threading.Lock()  # guards _thread/_current
        self._move_lock = threading.Lock()  # a move and Stop never interleave
        self._cancel = threading.Event()
        self._thread: threading.Thread | None = None
        self._current: str | None = None
        self.last_result: dict | None = None
        self._writes = _WriteFailures()
        logging.getLogger("reachy.robot").addHandler(self._writes)
        self._say_lock = threading.Lock()
        self._speaking = False
        self.voice: Callable[[], str | None] = lambda: None  # the settings' voice (set by the app)
        self.power = "unknown"  # set by the app's power monitor (display only)
        self._ended_at = float("-inf")  # monotonic time the last behaviour or move ended

    def close(self) -> None:
        self.stop()
        logging.getLogger("reachy.robot").removeHandler(self._writes)

    # --- limits and pose ---------------------------------------------------------------
    def limits(self) -> dict:
        """Slider ranges. Head yaw is relative to the body; antennas share one range."""
        L = asdict(self.mini.limits)
        out = {k: list(L[k]) for k in ("x", "y", "z", "roll", "pitch", "yaw", "body_yaw")}
        out["antenna_right"] = list(L["antenna"])
        out["antenna_left"] = list(L["antenna"])
        return out

    def pose(self) -> dict:
        """The pose being commanded, in slider units (mm, degrees; yaw relative to the body)."""
        h = self.mini.get_current_head_pose()
        body = float(np.degrees(self.mini.get_current_body_yaw()))
        roll, pitch, yaw = np.degrees(K.matrix_to_rpy(h[:3, :3]))
        ar, al = np.degrees(self.mini.get_present_antenna_joint_positions())
        rel = (yaw - body + 180) % 360 - 180
        vals = (h[0, 3], h[1, 3], h[2, 3], roll, pitch, rel, body, ar, al)
        return {k: round(float(v), 2) for k, v in zip(POSE_KEYS, vals)}

    def set_pose(self, pose: dict, duration: float = 0.0) -> None:
        """Move to a slider pose: streamed (`set_target`) when duration is 0, else smoothly."""
        if self.busy:
            raise Busy(self._current)
        p = {**self.pose(), **{k: float(v) for k, v in pose.items() if k in POSE_KEYS and v is not None}}
        # Clamp here, in slider units: an angle past 180 degrees would wrap before the robot's own clamp.
        p = {k: float(np.clip(v, *lim)) for (k, v), lim in zip(p.items(), (self.limits()[k] for k in p))}
        head = K.create_head_pose(p["x"], p["y"], p["z"], p["roll"], p["pitch"], p["body_yaw"] + p["yaw"])
        ant = np.radians([p["antenna_right"], p["antenna_left"]])
        body = float(np.radians(p["body_yaw"]))
        with self._move_lock:
            if duration > 0:
                self.mini.goto_target(head=head, antennas=ant, body_yaw=body, duration=duration, wait=False)
            else:
                self.mini.set_target(head=head, antennas=ant, body_yaw=body)

    def stream_target(self, head=None, antennas=None, body_yaw=None) -> bool:
        """One streamed target (set_target) for a reflex layer (AI mode's gaze), only while no
        behaviour runs: a running move always wins. Returns False (nothing sent) when busy."""
        with self._move_lock:
            if self.busy:
                return False
            self.mini.set_target(head=head, antennas=antennas, body_yaw=body_yaw)
            return True

    # --- behaviours ------------------------------------------------------------------
    @property
    def busy(self) -> bool:
        t = self._thread
        return t is not None and t.is_alive()

    @property
    def current(self) -> str | None:
        return self._current if self.busy else None

    def run(self, name: str) -> None:
        """Start a behaviour in the background. Raises KeyError if unknown, Busy if one is running."""
        self._start(name, BEHAVIORS[name])

    def play_move(self, name: str, speed: float = 1.0, sound: bool = True) -> None:
        """Start a recorded move (`reachy.moves`) in the background, as `move:<name>`.

        Raises KeyError if there is no such move, Busy if something is running. Stop cancels it
        within a tick and holds the pose, like a behaviour.
        """
        from .. import moves

        move = moves.find(name)

        def fn(m):
            moves.play(m, move, speed=speed, sound=sound, stop=self._cancel)
            if self._cancel.is_set():
                raise Cancelled()

        self._start(f"move:{name}", fn)

    def run_fn(self, name: str, fn: Callable) -> None:
        """Start `fn(mini)` in the background as `name` (Busy if something runs)."""
        self._start(name, fn)

    def _start(self, name: str, fn) -> None:
        with self._run_lock:
            if self.busy:
                raise Busy(self._current)
            self._cancel.clear()
            self._current = name
            self._thread = threading.Thread(target=self._run, args=(name, fn), name=f"behaviour-{name}", daemon=True)
            self._thread.start()

    def _run(self, name: str, fn) -> None:
        result = "done"
        try:
            fn(_CancellableMini(self.mini, self))
        except Cancelled:
            result = "stopped"
        except Exception as e:  # keep the server up whatever a behaviour does
            log.exception("behaviour %s failed", name)
            result = f"error: {e}"
        finally:
            self._ended_at = time.monotonic()
        self.last_result = {"name": name, "result": result}

    def move_idle_s(self) -> float:
        """Seconds since the last behaviour or move ended (0 while one runs)."""
        if self.busy:
            return 0.0
        return time.monotonic() - self._ended_at

    def wait(self, timeout: float | None = None) -> bool:
        """Block until no behaviour runs (tests, shutdown). True if idle."""
        t = self._thread
        if t is not None:
            t.join(timeout)
        return not self.busy

    def stop(self) -> None:
        """Cancel the running behaviour and freeze the head where it is right now."""
        with self._move_lock:
            self._cancel.set()
            m = self.mini
            m.set_target(head=m.get_current_head_pose(), antennas=m.get_present_antenna_joint_positions(),
                         body_yaw=m.get_current_body_yaw())
        self.wait(timeout=2.0)

    def neutral(self) -> None:
        """Stop whatever runs, then glide back to neutral."""
        self.stop()
        self.run("neutral")

    # --- sleep and wake -------------------------------------------------------------------
    @property
    def asleep(self) -> bool:
        """The commanded pose is the sleep pose (head down, antennas down)."""
        p = self.pose()
        return (abs(p["z"] - SLEEP["z"]) < 1.5 and abs(p["pitch"] - SLEEP["pitch"]) < 3.0
                and abs(p["body_yaw"]) < 3.0
                and abs(p["antenna_right"] - np.degrees(SLEEP_ANTENNAS[0])) < 10
                and abs(p["antenna_left"] - np.degrees(SLEEP_ANTENNAS[1])) < 10)

    def sleep(self) -> None:
        """Stop whatever runs, then go to the sleep pose."""
        self.stop()
        self.run("goto_sleep")

    def wake(self) -> None:
        """Stop whatever runs, then wake up. (The power monitor only displays the power: a reading
        of off never blocks a wake-up, owner.)"""
        self.stop()
        self.run("wake_up")

    def hold_sleep(self) -> None:
        """Command the sleep pose unless already there (the power monitor, power off)."""
        if self.busy and self.current == "goto_sleep":
            return
        if self.busy:
            self.stop()
        if not self.asleep:
            try:
                self.run("goto_sleep")
            except Busy:
                pass

    def prepare_sleep(self, quiet_s: float = 60.0) -> bool:
        """Go to the sleep pose gently (goto_sleep's own duration) for a confirmed power off,
        only if nothing runs and no move ended in the last `quiet_s`. Never stops anything.
        True if goto_sleep was started."""
        if self.busy or self.move_idle_s() < quiet_s or self.asleep:
            return False
        try:
            self.run("goto_sleep")
        except Busy:
            return False
        return True

    def state(self, connected: bool) -> str:
        """asleep | waking | awake | busy | disconnected, for the app's status."""
        if not connected:
            return "disconnected"
        cur = self.current
        if cur == "wake_up":
            return "waking"
        if cur is not None:
            return "busy"
        return "asleep" if self.asleep else "awake"

    # --- speech ---------------------------------------------------------------------
    @staticmethod
    def _audio():
        try:
            return importlib.import_module("reachy.audio")
        except Exception:
            return None

    @property
    def can_say(self) -> bool:
        a = self._audio()
        return a is not None and callable(getattr(a, "say", None))

    def say(self, text: str) -> None:
        a = self._audio()
        if a is None or not callable(getattr(a, "say", None)):
            raise RuntimeError("speech is not installed")
        if not self._say_lock.acquire(blocking=False):
            raise Busy("speaking")

        voice = self.voice()

        def go():
            self._speaking = True
            try:
                a.say(text, block=True, voice=voice) if voice else a.say(text)
            except Exception:
                log.exception("say failed")
            finally:
                self._speaking = False
                self._say_lock.release()

        threading.Thread(target=go, name="say", daemon=True).start()

    # --- status ---------------------------------------------------------------------
    def status(self) -> dict:
        m = self.mini
        board = m.board
        simulated = bool(getattr(board, "simulated", False))
        alive = m._thread.is_alive() and not m._stop.is_set()
        ser = getattr(board, "s", None)
        port_open = True if ser is None else bool(getattr(ser, "is_open", True))
        recent_fail = time.monotonic() - self._writes.last < 2.0
        return {
            "simulated": simulated,
            "port": "simulated" if simulated else str(board.port),
            "connected": bool(alive and port_open and not recent_fail),
            "pulses": m.pulses,
            "resets": m.board_resets,
            "busy": self.busy,
            "behaviour": self.current,
            "last": self.last_result,
            "speaking": self._speaking,
            "pose": self.pose(),
        }


__all__ = ["Busy", "Cancelled", "Controller", "POSE_KEYS", "PowerOff"]
