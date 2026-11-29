"""The robot as a local MCP server: a Claude client (Claude Desktop, Claude Code) is its brain.

    reachy mcp --sim        # stdio; see `reachy mcp-config` and docs/claude-brain.md

Tools: robot_state, list_actions, do_action, stop, look, say, listen, snapshot, people.

One `ReachyMini` per server process, and one motion at a time: behaviours, recorded moves and
`look` run through the dashboard's `Controller` (cancellable by `stop`), and the talking wobble
only runs while nothing else moves. Every motion goes through `ReachyMini`, so the collision
guard applies to all of it. The robot wakes up when the server starts and goes to sleep when it
stops.

The hardware pieces (speaker, microphone, speech-to-text, camera, face detector) are made on
first use from factories, so tests pass fakes and a server without a camera still moves and
talks. Needs the `mcp` extra; `listen` needs `voice`, `snapshot`/`people` need `vision`,
the recorded moves need `moves`.
"""

# No `from __future__ import annotations` here: MCPServer reads the tools' annotations at
# registration, and `Image` is imported inside build_server (the `mcp` extra is optional).
import logging
import re
import threading
import time
from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import Annotated, Any

import numpy as np
from pydantic import Field

from . import audio
from . import kinematics as K
from .behaviors import BEHAVIORS
from .dashboard.controller import Busy, Controller

log = logging.getLogger("reachy.mcp")

SNAPSHOT_MAX_PX = 768
SNAPSHOT_JPEG_QUALITY = 80
LISTEN_RANGE_S = (1.0, 30.0)
WAIT_TIMEOUT_S = 120.0  # do_action(wait=True) gives up waiting after this (the move goes on)

# What each behaviour is for, in the words Claude chooses by.
BEHAVIOR_HELP = {
    "nod": "Nod yes: agreeing, saying yes, greeting, acknowledging.",
    "shake": "Shake the head no: disagreeing, saying no.",
    "tilt": "Tilt the head to one side: curious, puzzled, listening closely.",
    "look_around": "Look slowly left, right and back to the front (about 5 s).",
    "antennas_happy": "Wiggle the antennas: pleased, excited, amused.",
    "antennas_sad": "Droop the head and antennas: sad, sorry, disappointed (stays drooped until the next move).",
    "dance": "A short happy dance with head, antennas and body (about 5 s).",
    "breathe": "Idle breathing: slow up-down and antenna sway for 10 s.",
    "neutral": "Back to the neutral pose, facing straight ahead.",
    "wake_up": "Rise from the sleep pose with a little antenna wiggle.",
    "goto_sleep": "Go to the sleep pose (head down, antennas back). Only when closing up.",
}


def _deg(x) -> float:
    return round(float(np.degrees(x)), 1)


class RobotTools:
    """What the MCP tools do, as plain methods (the tests call these directly).

    mini: the one ReachyMini. The factories make each hardware piece on first use:
    speaker() -> audio.Speaker-like, mic() -> audio.Mic-like (blocks(), mute(), close()),
    stt() -> callable(16 kHz float32 audio) -> text, camera() -> vision.Camera-like (read(),
    close()), detector() -> object with detect(frame) -> [vision.Face].
    """

    def __init__(self, mini, speaker: Callable | None = None, mic: Callable | None = None,
                 stt: Callable | None = None, camera: Callable | None = None, detector: Callable | None = None,
                 whisper_model: str = "base.en"):
        self.mini = mini
        self.ctl = Controller(mini)
        self._make_speaker = speaker or audio.Speaker
        self._make_mic = mic or self._default_mic
        self._make_stt = stt or (lambda: self._default_stt(whisper_model))
        self._make_camera = camera or self._default_camera
        self._make_detector = detector or self._default_detector
        self._speaker = self._mic = self._stt = self._camera = self._detector = None
        self._lock = threading.RLock()  # starting/stopping any motion (the wobble included)
        self._make_lock = threading.Lock()
        self._say_lock = threading.Lock()
        self._listen_lock = threading.Lock()
        self._camera_lock = threading.Lock()
        self._hush = threading.Event()  # stop(): cut speech short
        self._deaf = threading.Event()  # stop(): end a listen early
        self._wobble: tuple[threading.Event, threading.Thread, np.ndarray] | None = None
        self.speaking = False
        self.listening = False
        self.asleep = True

    # --- hardware, made on first use ----------------------------------------------------
    def _get(self, attr: str, make: Callable):
        with self._make_lock:
            if getattr(self, attr) is None:
                setattr(self, attr, make())
            return getattr(self, attr)

    @property
    def speaker(self):
        return self._get("_speaker", self._make_speaker)

    @staticmethod
    def _default_mic():
        audio.ensure_mic_volume(1.0)  # macOS resets the robot card's mic volume to 0
        m = audio.Mic()
        m.mute(True)
        m.__enter__()
        return m

    @staticmethod
    def _default_stt(model: str):
        from .voice import WhisperSTT

        return WhisperSTT(model)

    @staticmethod
    def _default_camera():
        from . import vision as V

        return V.Camera().open()

    @staticmethod
    def _default_detector():
        from . import vision as V

        return V.make_detector()

    # --- life ---------------------------------------------------------------------------
    def wake(self) -> None:
        """Start waking up in the background (the server answers meanwhile)."""
        self.asleep = False
        try:
            self.ctl.run("wake_up")
        except Busy:
            pass

    def sleep(self) -> None:
        """Stop everything and go to sleep (blocking), then let go of the hardware."""
        self.stop()
        try:
            if not self.asleep:
                BEHAVIORS["goto_sleep"](self.mini)
                self.asleep = True
        finally:
            self.close()

    def close(self) -> None:
        self.ctl.close()
        for attr in ("_mic", "_camera"):
            dev = getattr(self, attr)
            if dev is not None:
                try:
                    dev.close()
                except Exception:
                    log.exception("closing %s", attr)
                setattr(self, attr, None)
        if self._speaker is not None:
            self._speaker.stop()

    # --- state --------------------------------------------------------------------------
    def robot_state(self) -> dict:
        m = self.mini
        h = m.get_current_head_pose()
        roll, pitch, yaw = np.degrees(K.matrix_to_rpy(h[:3, :3]))
        body = _deg(m.get_current_body_yaw())
        ar, al = (_deg(a) for a in m.get_present_antenna_joint_positions())
        board = m.board
        simulated = bool(getattr(board, "simulated", False))
        return {
            "simulated": simulated,
            "board": "simulated" if simulated else str(board.port),
            "board_resets": m.board_resets,
            "asleep": self.asleep,
            "running": self.ctl.current,
            "last_action": self.ctl.last_result,
            "speaking": self.speaking,
            "listening": self.listening,
            "body_yaw_deg": body,
            "head": {"x_mm": round(float(h[0, 3]), 1), "y_mm": round(float(h[1, 3]), 1),
                     "z_mm": round(float(h[2, 3]), 1), "roll_deg": round(float(roll), 1),
                     # pitch + = looking up, yaw + = to the robot's left (like look())
                     "pitch_up_deg": round(float(-pitch), 1), "yaw_deg": round(float(yaw), 1),
                     "yaw_relative_to_body_deg": round(float((yaw - body + 180) % 360 - 180), 1)},
            "antennas_deg": {"right": ar, "left": al},
        }

    def list_actions(self) -> dict:
        behaviours = [{"name": n, "description": BEHAVIOR_HELP.get(n, (fn.__doc__ or "").strip().split("\n")[0])}
                      for n, fn in BEHAVIORS.items()]
        out: dict[str, Any] = {"behaviours": behaviours, "emotions": [], "dances": []}
        try:
            from . import moves as M

            for m in M.catalog(download=False):
                out[m["library"]].append({"name": m["name"], "description": m["short"],
                                          "seconds": m["duration"]})
        except Exception as e:  # pragma: no cover - a broken library folder
            log.warning("recorded moves unavailable: %s", e)
        if not out["emotions"] and not out["dances"]:
            out["note"] = "the recorded emotions/dances are not downloaded (uv sync --extra moves; reachy moves)"
        return out

    def _move_names(self) -> set[str]:
        try:
            from . import moves as M

            return {m["name"] for m in M.catalog(download=False)}
        except Exception:
            return set()

    # --- motion -------------------------------------------------------------------------
    def _start(self, name: str, start: Callable[[], None]) -> None:
        """Start one motion: the talking wobble yields, anything else running makes it Busy."""
        if self.ctl.current == "wake_up":  # the server just started: let it finish waking
            self.ctl.wait(10)
        with self._lock:
            self._end_wobble(settle=False)
            try:
                start()
            except Busy as e:
                raise RuntimeError(f"busy: {e.args[0] if e.args else 'a motion'} is still running; "
                                   "wait for it, or call stop() first") from None
            self.asleep = name == "goto_sleep"  # any other motion leaves the sleep pose

    def _await(self, name: str, wait: bool, timeout: float = WAIT_TIMEOUT_S) -> str:
        if not wait:
            return f"{name} started"
        if not self.ctl.wait(timeout):
            return f"{name} still running after {timeout:.0f} s"
        last = self.ctl.last_result or {}
        return f"{name}: {last.get('result', 'done')}"

    def do_action(self, name: str, wait: bool = True) -> str:
        name = name.strip()
        if name in BEHAVIORS:
            self._start(name, lambda: self.ctl.run(name))
            return self._await(name, wait)
        if name in self._move_names():
            self._start(name, lambda: self.ctl.play_move(name))
            return self._await(f"move:{name}", wait)
        raise ValueError(f"no action called {name!r}; see list_actions()")

    def look(self, yaw_deg: float = 0.0, pitch_deg: float = 0.0) -> str:
        from .voice import LOOK_PITCH, LOOK_YAW, look

        yaw = float(np.clip(yaw_deg, *LOOK_YAW))
        pitch = float(np.clip(pitch_deg, *LOOK_PITCH))
        self._start("look", lambda: self.ctl._start("look", lambda m: look(m, yaw, pitch)))
        return self._await(f"look (yaw {yaw:+.0f}, pitch {pitch:+.0f})", True)

    def stop(self) -> str:
        with self._lock:
            self._hush.set()
            self._deaf.set()
            self._end_wobble(settle=False)
            self.ctl.stop()
            if self._speaker is not None:
                self._speaker.stop()
        return "stopped: holding the current pose"

    # --- the talking wobble -------------------------------------------------------------
    def _start_wobble(self) -> object | None:
        """Wobble while speaking, only if nothing else moves. Returns a token for _end_wobble."""
        from .voice import Body

        with self._lock:
            if self.ctl.busy or self._wobble is not None:
                return None
            done = threading.Event()
            base = self.mini.get_current_head_pose()

            def run():
                body = Body(self.mini, behaviors={})
                try:
                    with body.talking(neutral_after=False):
                        done.wait()
                finally:
                    body.close()

            t = threading.Thread(target=run, name="reachy-mcp-wobble", daemon=True)
            self._wobble = (done, t, base)
            t.start()
            return self._wobble

    def _end_wobble(self, settle: bool = True, token: object | None = None) -> None:
        with self._lock:
            w = self._wobble
            if w is None or (token is not None and w is not token):
                return
            done, t, base = w
            done.set()
            t.join(timeout=1)
            self._wobble = None
            if settle and not self.ctl.busy:
                self.mini.goto_target(head=base, duration=0.3, wait=False)  # back to where it was

    # --- speech -------------------------------------------------------------------------
    def say(self, text: str) -> str:
        from .voice import clean_for_speech

        text = clean_for_speech(text)
        if not text:
            return "nothing to say"
        with self._say_lock:
            self._hush.clear()
            sp = self.speaker
            self.speaking = True
            token = None
            try:
                sp.speak(text)
                token = self._start_wobble()
                while sp.is_speaking() and not self._hush.is_set():
                    time.sleep(0.05)
            finally:
                if token is not None:
                    self._end_wobble(token=token)
                self.speaking = False
        return "interrupted" if self._hush.is_set() else "said"

    def listen(self, seconds_max: float = 8.0) -> str:
        from .voice import EnergyVAD

        seconds_max = float(np.clip(seconds_max, *LISTEN_RANGE_S))
        with self._listen_lock:
            self._deaf.clear()
            while self.speaking and not self._deaf.is_set():  # never hear ourselves
                time.sleep(0.05)
            mic = self._get("_mic", self._make_mic)
            stt = self._get("_stt", self._make_stt)
            vad = EnergyVAD(max_s=seconds_max)
            utt = None
            self.listening = True
            mic.mute(False)
            end = time.monotonic() + seconds_max
            try:
                for block in mic.blocks(timeout=0.2):
                    if self._deaf.is_set():
                        break
                    if block.size:
                        utt = vad.feed(block)
                        if utt is not None:
                            break
                    if time.monotonic() >= end:  # out of time: keep what was said so far
                        if vad.active and vad._voiced >= vad.min_frames:
                            utt = np.concatenate(vad._speech)
                        break
            finally:
                mic.mute(True)
                self.listening = False
            if utt is None:
                return ""
            text = (stt(utt) or "").strip()
            return text if re.search(r"[A-Za-z0-9]", text) else ""

    # --- camera -------------------------------------------------------------------------
    def _frame(self) -> np.ndarray:
        from . import vision as V

        with self._camera_lock:
            fresh = self._camera is None
            cam = self._get("_camera", self._make_camera)
            frame = None
            for _ in range(10 if fresh else 3):  # auto-exposure settles; skip buffered frames
                got = cam.read()
                frame = got if got is not None else frame
        if frame is None:
            raise V.CameraError("the camera gave no frame")
        return frame

    def snapshot(self) -> bytes:
        """An upright frame as JPEG bytes, at most SNAPSHOT_MAX_PX on its long side."""
        from .vision import _cv2

        cv2 = _cv2()
        frame = self._frame()
        s = min(1.0, SNAPSHOT_MAX_PX / max(frame.shape[:2]))
        if s < 1:
            frame = cv2.resize(frame, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, SNAPSHOT_JPEG_QUALITY])
        if not ok:
            raise RuntimeError("could not encode the frame as JPEG")
        return buf.tobytes()

    def people(self) -> dict:
        from . import vision as V
        from .voice import LOOK_PITCH, LOOK_YAW

        frame = self._frame()
        det = self._get("_detector", self._make_detector)
        faces = sorted(det.detect(frame), key=lambda f: f.area, reverse=True)
        h, w = frame.shape[:2]
        head = self.mini.get_current_head_pose()
        _, head_pitch, head_yaw = np.degrees(K.matrix_to_rpy(head[:3, :3]))  # head pitch + = nose down
        out = []
        for f in faces:
            cx, cy = f.center
            dist = V.face_distance_mm(f.w, w, h)
            ey, ep = V.look_angles(cx, cy, w, h, dist)  # ep + = below the gaze
            look_yaw = float(np.clip(head_yaw + ey, *LOOK_YAW))
            look_pitch = float(np.clip(-(head_pitch + ep), *LOOK_PITCH))
            side = "centre" if abs(ey) < 5 else ("robot's left" if ey > 0 else "robot's right")
            out.append({"look_yaw_deg": round(look_yaw, 1), "look_pitch_deg": round(look_pitch, 1),
                        "offset_from_gaze_yaw_deg": round(ey, 1), "offset_from_gaze_pitch_up_deg": round(-ep, 1),
                        "where": side, "distance_m": round(dist / 1000.0, 1),
                        "confidence": round(float(f.score), 2)})
        return {"count": len(out), "faces": out}


# --- the MCP server -------------------------------------------------------------------------
INSTRUCTIONS = """You are the brain of Reachy Mini, a small desktop robot with a round head, two big \
eyes, two antennas and a body that turns. Your tools move it (do_action, look, stop), speak \
through its speaker (say), hear through its microphone (listen) and see through the camera \
in its right eye (snapshot, people). Only one motion runs at a time; say() wobbles the head \
while it speaks if nothing else is moving. Call list_actions() once to learn the moves."""


def build_server(tools: RobotTools, wake_and_sleep: bool = True):
    """The MCPServer for `tools`. With wake_and_sleep, the robot wakes when the server starts
    serving and goes to sleep when it stops."""
    from mcp.server.mcpserver import Image, MCPServer
    from mcp.server.mcpserver.exceptions import ToolError

    @asynccontextmanager
    async def lifespan(_server):
        if wake_and_sleep:
            tools.wake()
        try:
            yield {}
        finally:
            if wake_and_sleep:
                tools.sleep()  # blocking on purpose: finish the move before the process exits

    srv = MCPServer("reachy", instructions=INSTRUCTIONS, lifespan=lifespan)

    def guard(fn, *a):
        try:
            return fn(*a)
        except ToolError:
            raise
        except (ValueError, RuntimeError, ImportError, OSError) as e:
            raise ToolError(str(e)) from e

    @srv.tool()
    def robot_state() -> dict:
        """The robot's state right now: head pose (mm and degrees; pitch_up + = looking up, yaw + = \
to the robot's left), body yaw, antennas, which action is running and how the last one ended, \
whether it is speaking or listening, asleep or not, the servo board, and whether it is simulated."""
        return tools.robot_state()

    @srv.tool()
    def list_actions() -> dict:
        """Everything do_action() can play: the built-in behaviours (nod, shake, tilt, dance, ...) \
and Pollen's recorded emotions and dances, each with a short description of what it expresses \
and how long it takes. Call it once at the start, then pick actions that fit the moment."""
        return tools.list_actions()

    @srv.tool()
    def do_action(
        name: Annotated[str, Field(description="a behaviour, emotion or dance name from list_actions()")],
        wait: Annotated[bool, Field(description="true: return when it has finished; false: return at once "
                                                "while it plays (e.g. to say() something during it)")] = True,
    ) -> str:
        """Play one behaviour, emotion or dance on the robot. Only one action runs at a time: if \
another is still running this fails with 'busy' (wait, or call stop() first). Use actions often \
and naturally, the way a person nods or shrugs while talking."""
        return guard(tools.do_action, name, wait)

    @srv.tool()
    def stop() -> str:
        """Stop at once: ends the running action (the head holds where it is), cuts speech short \
and ends a listen. Use it when someone asks the robot to stop or something looks wrong."""
        return tools.stop()

    @srv.tool()
    def look(
        yaw_deg: Annotated[float, Field(description="left/right, -60..60; positive = the robot's left")] = 0.0,
        pitch_deg: Annotated[float, Field(description="up/down, -25..25; positive = up")] = 0.0,
    ) -> str:
        """Turn to look in a direction; 0, 0 is straight ahead. The body does the turning and the \
head follows. To face a person, pass the look_yaw_deg / look_pitch_deg that people() reports. \
Returns when the robot is looking there (about 1 s)."""
        return guard(tools.look, yaw_deg, pitch_deg)

    @srv.tool()
    def say(text: Annotated[str, Field(description="what to say: plain spoken words, one or two short "
                                                   "sentences, no markdown or emoji")]) -> str:
        """Speak out loud through the robot's speaker (text to speech), wobbling the head as if \
talking while nothing else moves. Returns when it has finished speaking. Everything you want \
the person to hear must go through this tool."""
        return guard(tools.say, text)

    @srv.tool()
    def listen(
        seconds_max: Annotated[float, Field(description="the longest to wait and record, 1..30 s")] = 8.0,
    ) -> str:
        """Listen through the robot's microphone until the person stops talking (or seconds_max \
passes), then return what they said as text (local speech recognition, so it may be garbled). \
Returns an empty string if nobody spoke. Call it after say() to hear the answer."""
        return guard(tools.listen, seconds_max)

    @srv.tool()
    def snapshot() -> Image:
        """A photo from the robot's camera, as it sees the scene right now (JPEG, upright). The \
camera sits in the robot's RIGHT eye, not in the middle of the face, so the image is slightly \
off to the robot's right of where its face points."""
        return Image(data=guard(tools.snapshot), format="jpeg")

    @srv.tool()
    def people() -> dict:
        """The faces the camera sees right now: how many, and for each (biggest/closest first) the \
look_yaw_deg / look_pitch_deg to pass to look() to face them, where they are relative to the \
robot's gaze, a rough distance, and the detector's confidence. Cheaper than snapshot() for \
'is someone there?'."""
        return guard(tools.people)

    return srv


def serve(sim: bool = False, port: str | None = None) -> None:
    """`reachy mcp`: open the robot and serve MCP over stdio until the client disconnects."""
    import signal

    from .robot import ReachyMini

    def on_term(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, on_term)  # Claude Desktop quitting: still go to sleep
    with ReachyMini(port=port, sim=sim) as mini:
        tools = RobotTools(mini)
        try:
            build_server(tools).run("stdio")
        except KeyboardInterrupt:
            pass
        finally:
            if not tools.asleep:  # the lifespan did not get to it
                tools.sleep()


__all__ = ["RobotTools", "build_server", "serve", "BEHAVIOR_HELP", "INSTRUCTIONS"]
