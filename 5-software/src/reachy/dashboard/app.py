"""The dashboard's web server: the app's page and its JSON API (contract: docs/app-api.md).

    GET  /                  the app (static/index.html if present, else the old one-page dashboard)
    GET  /static/...        the app's files (also served at the root: /app.js -> static/app.js)
    GET  /api/limits        slider ranges (mm, degrees)
    GET  /api/info          behaviours, whether "Say" is available
    GET  /api/status        connected, power, state, running, devices, listening, talking, pose...
    POST /api/pose          {x, y, z, roll, pitch, yaw, body_yaw, antenna_right, antenna_left, duration?}
    POST /api/behavior/{name}
    POST /api/neutral
    POST /api/stop          cancel the behaviour, hold the pose
    POST /api/say           {text}
    GET  /api/moves         recorded moves: {"emotions": [{name, short, description, duration, sound}], "dances": [...]}
    POST /api/moves/{name}  play one (?speed=1.0&sound=true); Stop cancels it like a behaviour
    POST /api/wake          wake up (409 while the power is off)
    POST /api/sleep         go to sleep
    POST /api/power/check   probe the power now -> {"power", "ratio", "checked_at", "skipped"}
    GET  /api/settings      the owner's settings (never the API key) and the personality presets
    PUT  /api/settings      change any writable subset
    GET  /api/voices        English voices, nice ones first
    POST /api/voices/try    {voice} say a short line in it
    GET  /api/camera.mjpg   the robot's eye, upright, ~10 fps, 640 px wide (?frames=N stops after N)
    GET  /api/camera.jpg    one frame
    WS   /api/listen        live mic audio, levels, transcripts
    POST /api/talk/start    start the conversation (409 {"code": "no_key"} without an API key)
    POST /api/talk/stop
    WS   /api/talk/events   heard / reply / action / state / error
    POST /api/ai/start      AI mode on (?brain=false: reflexes only); 409 {"code": "no_key"} without a key
    POST /api/ai/stop
    GET  /api/ai/state      running, brain, presence, people, following, camera, listening, speaking,
                            turns_today, cost_today
    WS   /api/ai/events     every AI bus event, plus reply / action / thinking / speaking / error
    POST /api/name/learn/start  {name?} "Teach me my name": 3 tries, saves name_aliases (409 busy)
    POST /api/name/learn/stop   cancel (nothing saved)
    GET  /api/name/learn        running, step, attempt, total, say, name, heard, aliases
    WS   /api/name/learn/events name_learn events: start / wait / listen / speech / heard / done ...
    GET  /api/dev          Dev mode: firmware, loop rate/jitter, power, clearance, calibration,
                            audio and camera devices, the last 20 log lines

A pose or behaviour asked for while a behaviour runs gets 409 {"detail": "busy: <name>"}.
Needs the `dashboard` extra (FastAPI, uvicorn).
"""

from __future__ import annotations

import asyncio
import logging
import os
import threading
import time
from contextlib import asynccontextmanager
from importlib.resources import files
from pathlib import Path

import anyio
from fastapi import Body, FastAPI, HTTPException, Request, WebSocket
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse
from starlette.websockets import WebSocketDisconnect

from .. import moves as M
from ..behaviors import BEHAVIORS
from ..settings import Settings, SettingsError, list_voices
from .camera import CameraHub, CameraUnavailable
from .controller import POSE_KEYS, Busy, Controller, PowerOff
from .live import ListenSession, NoKey, SharedSTT, TalkManager

log = logging.getLogger("reachy.dashboard")

STATIC = Path(__file__).resolve().parent / "static"


def _page() -> str:
    return files("reachy.dashboard").joinpath("index.html").read_text(encoding="utf-8")


class Devices:
    """Polls what is plugged in (sound card, camera) every `interval` s on a background thread,
    so the 1 s status poll never waits on `say -a '?'` or system_profiler."""

    def __init__(self, sound_card=None, camera=None, interval: float = 5.0):
        self._probes = {"sound_card": sound_card or _sound_card_present, "camera": camera or _camera_present}
        self.interval = interval
        self.found: dict[str, bool | None] = {k: None for k in self._probes}
        self._stop = threading.Event()

    def poll(self) -> dict:
        for k, fn in self._probes.items():
            try:
                self.found[k] = fn()
            except Exception as e:
                log.debug("device check %s failed: %s", k, e)
                self.found[k] = None
        return dict(self.found)

    def start(self) -> None:
        def loop():
            while not self._stop.is_set():
                self.poll()
                self._stop.wait(self.interval)
        threading.Thread(target=loop, name="devices", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()


def _sound_card_present() -> bool | None:
    from .. import audio

    names = audio.list_say_devices()
    return audio.pick_say_device(names) is not None if names else None


def _camera_present() -> bool | None:
    import sys

    if sys.platform != "darwin":
        return None
    from .. import vision as V

    return any(V.CAMERA_NAME.lower() in n.lower() for n, _ in V._macos_cameras())


def create_app(mini, *, hub=None, camera: CameraHub | None = None, settings: Settings | None = None,
               stt=None, brain_factory=None, power_monitor=None, devices: Devices | None = None,
               static_dir: Path | None = None, vad_factory=None, ai_factory=None) -> FastAPI:
    """The app for one robot. The caller owns `mini` and closes it.

    Everything hardware-facing is injectable for tests. Defaults: the process's AudioHub (opened
    on first use), the robot camera (opened while someone watches), settings from
    ~/.reachy/settings.json, local whisper, Claude. `ai_factory(ctl, settings, get_hub, camera)`
    builds the AI mode's `AIService` (default: the real one). `power_monitor`: a PowerMonitor (the caller
    starts it), True/False, or None = on for a real robot, off in simulation (REACHY_POWER_PROBE=1/0
    overrides).
    """
    from ..power import PowerMonitor

    from ..logring import ring

    logs = ring()
    ctl = Controller(mini)
    settings = settings or Settings()
    ctl.voice = lambda: settings.get("voice") or None
    camera = camera or CameraHub()
    static_dir = STATIC if static_dir is None else Path(static_dir)
    devices = devices if devices is not None else Devices()
    stt = stt or SharedSTT(settings=settings)
    _hub = [hub]

    def get_hub():
        if _hub[0] is None:
            from ..audiohub import default_hub
            _hub[0] = default_hub()
        return _hub[0]

    simulated = bool(getattr(mini.board, "simulated", False))
    if power_monitor is None:
        power_monitor = os.environ.get("REACHY_POWER_PROBE", "0" if simulated else "1") == "1"
    start_monitor = power_monitor is True
    monitor = PowerMonitor(get_hub()) if power_monitor is True else (power_monitor or None)

    # The power monitor is display only (owner): it sets `ctl.power` for the status
    # and the pill, nothing else. Only with the `power_actions` setting does a confirmed off
    # prepare the sleep pose (never during or within 60 s of a move) and an off -> on wake up.
    def on_power(old: str, new: str) -> None:
        ctl.power = new
        if not settings.get("power_actions"):
            return
        if new == "off":
            if ctl.prepare_sleep(quiet_s=60.0):
                log.info("power off: preparing the sleep pose for the next power-on")
            else:
                log.info("power off: robot busy or moved recently, leaving it as it is")
        elif new == "on" and old == "off" and settings.get("auto_wake"):
            def wake_later():
                ctl.wait(timeout=5)
                time.sleep(1.0)  # the servos have settled
                if ctl.power == "on" and not ctl.busy and ctl.asleep:
                    try:
                        ctl.run("wake_up")
                    except Busy:
                        pass
            threading.Thread(target=wake_later, name="auto-wake", daemon=True).start()

    def on_probe(state: str) -> None:
        ctl.power = state

    def attach(m) -> None:
        m.on_change = on_power
        m.on_probe = on_probe
        m.robot_busy = lambda: ctl.busy
        m.move_idle_s = ctl.move_idle_s
        m.robot_awake = lambda: not ctl.asleep

    if monitor is not None:
        attach(monitor)

    talk = TalkManager(ctl, get_hub, stt, settings, camera=camera,
                       **({"brain_factory": brain_factory} if brain_factory else {}),
                       **({"vad_factory": vad_factory} if vad_factory else {}))
    listeners: set[ListenSession] = set()
    page = _page()
    from ..ai.service import AIService

    ai = ai_factory(ctl, settings, get_hub, camera) if ai_factory else \
        AIService(ctl, settings, get_hub, camera, presence_kw={"stt": stt})

    @asynccontextmanager
    async def lifespan(_app):
        devices.start()
        if monitor is not None and start_monitor:
            monitor.start()
        yield
        if monitor is not None:
            monitor.stop()
        devices.stop()
        ai.stop()
        talk.stop(wait=1)
        for s in list(listeners):
            s.stop()
        camera.close()
        ctl.close()

    app = FastAPI(title="Reachy Mini dashboard", docs_url=None, redoc_url=None, lifespan=lifespan)
    app.state.controller = ctl
    app.state.power = monitor
    app.state.talk = talk
    app.state.ai = ai
    app.state.settings = settings
    app.state.camera = camera

    def busy(e: Busy):
        return HTTPException(409, f"busy: {e.args[0] if e.args else ''}")

    # --- the page -------------------------------------------------------------------------
    @app.get("/", response_class=HTMLResponse)
    def index():
        f = static_dir / "index.html"
        if f.is_file():
            return FileResponse(f, media_type="text/html", headers={"Cache-Control": "no-cache"})
        return HTMLResponse(page)

    # --- robot --------------------------------------------------------------------------
    @app.get("/api/limits")
    def limits() -> dict:
        return ctl.limits()

    @app.get("/api/info")
    def info() -> dict:
        return {"behaviors": list(BEHAVIORS), "say": ctl.can_say, "limits": ctl.limits()}

    @app.get("/api/status")
    def status() -> dict:
        s = ctl.status()
        m = app.state.power
        found = devices.found
        cam = found.get("camera")
        if camera.ok is not None:  # frames (or a failure to get any) are the best evidence
            cam = camera.ok or bool(cam)
        s.update({
            "power": m.state if m is not None else "unknown",
            "power_checked_at": m.checked_at if m is not None else None,
            "state": ctl.state(s["connected"]),
            "running": ctl.current,
            "devices": {"sound_card": found.get("sound_card"), "camera": cam, "board": s["connected"]},
            "listening": bool(listeners),
            "talking": talk.running,
            "ai": ai.running,
        })
        return s

    @app.post("/api/pose")
    def pose(body: dict = Body(...)) -> dict:
        try:
            p = {k: float(body[k]) for k in POSE_KEYS if body.get(k) is not None}
            duration = float(body.get("duration") or 0.0)
        except (TypeError, ValueError):
            raise HTTPException(422, "pose values must be numbers")
        try:
            ctl.set_pose(p, duration)
        except Busy as e:
            raise busy(e)
        return {"ok": True}

    @app.post("/api/behavior/{name}")
    def behavior(name: str) -> dict:
        if name not in BEHAVIORS:
            raise HTTPException(404, f"no behaviour {name!r}")
        try:
            ctl.run(name)
        except Busy as e:
            raise busy(e)
        return {"ok": True, "running": name}

    @app.get("/api/moves")
    def moves_list() -> dict:
        out = {lib: [] for lib in M.LIBRARIES}
        for m in M.catalog(download=False):  # never downloads from inside a request
            out[m["library"]].append({k: m[k] for k in ("name", "short", "description", "duration", "sound")})
        return out

    @app.post("/api/moves/{name}")
    def moves_play(name: str, speed: float = 1.0, sound: bool = True) -> dict:
        if not 0.25 <= speed <= 3.0:
            raise HTTPException(422, "speed must be between 0.25 and 3")
        if name not in {m["name"] for m in M.catalog(download=False)}:
            raise HTTPException(404, f"no move {name!r}")
        try:
            ctl.play_move(name, speed=speed, sound=sound)
        except Busy as e:
            raise busy(e)
        return {"ok": True, "running": f"move:{name}"}

    @app.post("/api/neutral")
    def neutral() -> dict:
        try:
            ctl.neutral()
        except Busy as e:
            raise busy(e)
        return {"ok": True}

    @app.post("/api/stop")
    def stop() -> dict:
        ctl.stop()
        return {"ok": True, "pose": ctl.pose()}

    @app.post("/api/wake")
    def wake() -> dict:
        try:
            ctl.wake()
        except PowerOff as e:
            raise HTTPException(409, f"power off: {e}")
        except Busy as e:
            raise busy(e)
        return {"ok": True, "running": "wake_up"}

    @app.post("/api/sleep")
    def sleep() -> dict:
        try:
            ctl.sleep()
        except Busy as e:
            raise busy(e)
        return {"ok": True, "running": "goto_sleep"}

    @app.post("/api/say")
    def say(body: dict = Body(...)) -> dict:
        text = str(body.get("text") or "").strip()
        if not text:
            raise HTTPException(422, "nothing to say")
        try:
            ctl.say(text[:500])
        except Busy as e:
            raise busy(e)
        except RuntimeError as e:
            raise HTTPException(501, str(e))
        return {"ok": True}

    # --- dev mode -----------------------------------------------------------------------
    @app.get("/api/dev")
    def dev() -> dict:
        from .. import collision as C

        cal = mini.cal
        m = app.state.power
        h = _hub[0]
        try:
            clearance = round(float(C.real_gap(mini.get_current_head_pose(), mini.get_current_body_yaw())), 2)
        except Exception:
            clearance = None
        loop = mini.loop_stats()
        return {
            "firmware_version": getattr(mini.board, "version", None),
            "simulated": simulated,
            "loop_hz": loop["rate_hz"],
            "loop_jitter_ms": loop["jitter_p95_ms"],  # p95 of |tick interval - TICK|
            "loop_target_hz": loop["target_hz"],
            "power_probe": {**(m.snapshot() if m is not None else
                                {"state": "unknown", "ratio": None, "at": None, "threshold": None, "history": []}),
                            "actions": bool(settings.get("power_actions"))},
            "clearance_mm": clearance,
            "min_gap_mm": mini.limits.min_gap_mm,
            "calibration": {
                "path": str(cal.path) if cal.path else None,
                "home_us": list(cal.home_us), "lower_sign": list(cal.lower_sign),
                "channel_of_arm": list(cal.channel_of_arm),
                "yaw_home_us": cal.yaw_home_us, "yaw_sign": cal.yaw_sign,
                "antenna_home_us": list(cal.antenna_home_us), "antenna_sign": list(cal.antenna_sign),
                "us_per_deg": cal.us_per_deg, "head_trim": list(cal.head_trim),
                "clearance_offset_mm": cal.clearance_offset_mm,
            },
            "audio_devices": {"input": (h.mic_name or None) if h is not None else None,
                              "output": getattr(h, "output_name", None) if h is not None else None,
                              "mic_open": bool(h is not None and getattr(h, "_stream", None) is not None),
                              "speaker_busy": bool(h is not None and h.speaker_busy)},
            "camera_index": camera.index,
            "camera_open": camera.streaming,
            "log": logs.last(20),
        }

    # --- power --------------------------------------------------------------------------
    @app.post("/api/power/check")
    def power_check() -> dict:
        m = app.state.power
        if m is None:  # simulation: no background probing, but a manual check still works
            m = app.state.power = PowerMonitor(get_hub())
            attach(m)
        return m.check_now()

    # --- settings and voices ------------------------------------------------------------
    @app.get("/api/settings")
    def settings_get() -> dict:
        return settings.public()

    @app.put("/api/settings")
    def settings_put(body: dict = Body(...)) -> dict:
        try:
            return settings.update(body)
        except SettingsError as e:
            raise HTTPException(422, str(e))

    @app.get("/api/voices")
    def voices() -> list:
        return list_voices()

    @app.post("/api/voices/try")
    def voices_try(body: dict = Body(...)) -> dict:
        v = str(body.get("voice") or "").strip()
        known = {x["name"] for x in list_voices()}
        if not v or (known and v not in known):
            raise HTTPException(404, f"no voice {v!r}")
        line = f"Hi! I'm {settings.get('name') or 'Reachy'}. This is how I sound."
        h = get_hub()
        if h.speaker_busy:
            raise HTTPException(409, "busy: speaker")

        def go():
            try:
                h.say(line, voice=v, timeout=5)
            except Exception as e:
                log.info("voice try skipped: %s", e)
        threading.Thread(target=go, name="voice-try", daemon=True).start()
        return {"ok": True, "voice": v}

    # --- camera -------------------------------------------------------------------------
    def no_camera(e: Exception) -> JSONResponse:
        return JSONResponse({"error": "no_camera", "detail": str(e)}, status_code=503)

    @app.get("/api/camera.jpg")
    def camera_jpg():
        try:
            jpg = camera.jpeg(timeout=5.0)
        except CameraUnavailable as e:
            return no_camera(e)
        return Response(jpg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    @app.get("/api/camera.mjpg")
    async def camera_mjpg(request: Request, frames: int = 0):
        try:
            first_seq, first = await run_in_threadpool(camera.next_jpeg, 0, 5.0)
        except CameraUnavailable as e:
            return no_camera(e)

        def part(jpg: bytes) -> bytes:
            return (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(jpg)).encode()
                    + b"\r\n\r\n" + jpg + b"\r\n")

        async def gen():
            seq, sent = first_seq, 1
            yield part(first)
            while not frames or sent < frames:
                if await request.is_disconnected():
                    break
                try:
                    seq, jpg = await run_in_threadpool(camera.next_jpeg, seq, 5.0)
                except CameraUnavailable:
                    break
                yield part(jpg)
                sent += 1

        return StreamingResponse(gen(), media_type="multipart/x-mixed-replace; boundary=frame",
                                 headers={"Cache-Control": "no-store"})

    # --- listen and talk ----------------------------------------------------------------
    def threadsafe_queue(loop: asyncio.AbstractEventLoop, maxsize: int = 200):
        q: asyncio.Queue = asyncio.Queue(maxsize=maxsize)

        def put(msg):
            if not q.full():  # a slow browser: drop messages rather than lag behind
                q.put_nowait(msg)

        def emit(msg: dict) -> None:
            try:
                loop.call_soon_threadsafe(put, msg)
            except RuntimeError:  # the loop has closed
                pass
        return q, emit

    async def pump(ws: WebSocket, q: asyncio.Queue) -> None:
        """Send queued messages until the browser closes the socket.

        An anyio task group (not bare asyncio tasks), so a server shutdown's cancellation of the
        handler unwinds cleanly."""
        async with anyio.create_task_group() as tg:
            async def sender():
                try:
                    while True:
                        await ws.send_json(await q.get())
                except (WebSocketDisconnect, RuntimeError):  # sent after the browser left
                    tg.cancel_scope.cancel()

            async def receiver():
                while (await ws.receive()).get("type") != "websocket.disconnect":
                    pass
                tg.cancel_scope.cancel()

            tg.start_soon(sender)
            tg.start_soon(receiver)

    @app.websocket("/api/listen")
    async def listen_ws(ws: WebSocket):
        await ws.accept()
        q, emit = threadsafe_queue(asyncio.get_running_loop())
        sess = ListenSession(get_hub(), stt, emit, **({"vad_factory": vad_factory} if vad_factory else {}))
        listeners.add(sess)
        sess.start()
        try:
            await pump(ws, q)
        finally:
            listeners.discard(sess)
            sess.stop(wait=False)  # its threads end on their own within ~0.5 s

    @app.post("/api/talk/start")
    def talk_start():
        if ai.running:
            return JSONResponse({"ok": False, "type": "error", "code": "ai_running",
                                 "detail": "AI mode is on. Stop it to talk in Manual mode."}, status_code=409)
        try:
            talk.start()
        except NoKey:
            return JSONResponse({"ok": False, "type": "error", "code": "no_key",
                                 "detail": "Add an Anthropic API key in Settings to talk with the robot."},
                                status_code=409)
        return {"ok": True, "talking": True}

    @app.post("/api/talk/stop")
    def talk_stop() -> dict:
        talk.stop()
        return {"ok": True, "talking": talk.running}

    @app.websocket("/api/talk/events")
    async def talk_events(ws: WebSocket):
        await ws.accept()
        q, emit = threadsafe_queue(asyncio.get_running_loop())
        unsubscribe = talk.subscribe(emit)
        try:
            await pump(ws, q)
        finally:
            unsubscribe()

    # --- AI mode ---------------------------------------------------------------------------
    @app.post("/api/ai/start")
    def ai_start(brain: bool = True):
        from ..ai.providers import ProviderError
        from ..ai.service import PresenceUnavailable

        if talk.running:
            talk.stop()  # one conversation owner at a time: AI mode takes over from Manual Talk
        try:
            ai.start(brain=brain)
        except ProviderError as e:
            return JSONResponse({"ok": False, "type": "error", "code": e.code, "detail": str(e)}, status_code=409)
        except PresenceUnavailable as e:
            return JSONResponse({"ok": False, "type": "error", "code": "no_presence", "detail": str(e)},
                                status_code=503)
        return {"ok": True, **ai.state()}

    @app.post("/api/ai/stop")
    def ai_stop() -> dict:
        ai.stop()
        return {"ok": True, **ai.state()}

    @app.get("/api/ai/state")
    def ai_state() -> dict:
        return ai.state()

    @app.websocket("/api/ai/events")
    async def ai_events(ws: WebSocket):
        await ws.accept()
        q, emit = threadsafe_queue(asyncio.get_running_loop())
        unsubscribe = ai.subscribe(emit)
        try:
            await pump(ws, q)
        finally:
            unsubscribe()

    # --- teach me my name (ai/name_learn.py) ---------------------------------------------------
    from ..ai.name_learn import LearnBusy, NameLearner

    def deafen(on: bool) -> None:  # AI mode must not wake or answer while the owner practises
        p = getattr(ai, "presence", None)
        if p is not None and hasattr(p, "set_deaf"):
            p.set_deaf(on)

    learner = NameLearner(settings, get_hub, stt, deafen=deafen,
                          **({"vad_factory": vad_factory} if vad_factory else {}))
    app.state.name_learner = learner

    @app.post("/api/name/learn/start")
    def name_learn_start(body: dict | None = Body(None)):
        name = str((body or {}).get("name") or "").strip()
        if len(name) > 40:
            raise HTTPException(422, "the name is too long (at most 40 characters)")
        if talk.running:
            return JSONResponse({"ok": False, "type": "error", "code": "talk_running",
                                 "detail": "Stop talking first, then teach me my name."}, status_code=409)
        try:
            return {"ok": True, **learner.start(name or None)}
        except LearnBusy:
            return JSONResponse({"ok": False, "type": "error", "code": "busy",
                                 "detail": "Already learning the name."}, status_code=409)

    @app.post("/api/name/learn/stop")
    def name_learn_stop() -> dict:
        return {"ok": True, **learner.stop()}

    @app.get("/api/name/learn")
    def name_learn_state() -> dict:
        return learner.state()

    @app.websocket("/api/name/learn/events")
    async def name_learn_events(ws: WebSocket):
        await ws.accept()
        q, emit = threadsafe_queue(asyncio.get_running_loop())
        emit({"type": "name_learn", "step": "state", "state": learner.state()})
        unsubscribe = learner.subscribe(emit)
        try:
            await pump(ws, q)
        finally:
            unsubscribe()

    # --- the app's static files (last, so /api always wins) -------------------------------
    def static_file(path: str):
        root = static_dir.resolve()
        f = (root / path).resolve()
        if root not in f.parents or not f.is_file():
            raise HTTPException(404, "not found")
        return FileResponse(f)

    @app.get("/static/{path:path}")
    def static(path: str):
        return static_file(path)

    @app.get("/{path:path}")
    def root_file(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "not found")
        return static_file(path)

    return app
