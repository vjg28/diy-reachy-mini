"""The app API v2 (docs/app-api.md) with fakes: no sound card, camera, whisper, Claude or robot."""

from __future__ import annotations

import base64
import json
import os
import stat
import threading
import time

import numpy as np
import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from reachy import ReachyMini  # noqa: E402
from reachy.audiohub import AudioHub, Downsampler, SpeakerBusy  # noqa: E402
from reachy.dashboard import create_app  # noqa: E402
from reachy.dashboard.app import Devices  # noqa: E402
from reachy.dashboard.camera import CameraHub  # noqa: E402
from reachy.power import TONE_AMP, PowerMonitor, band_ratio, tone  # noqa: E402
from reachy.settings import Settings, parse_voices  # noqa: E402

FS = 48000


# --- fakes ------------------------------------------------------------------------------------
class FakeSub:
    def __init__(self, hub):
        self.hub, self.fs, self.closed = hub, FS, False

    def get(self, timeout=1.0):
        time.sleep(0.02)
        return (0.01 * np.random.default_rng().standard_normal(960)).astype(np.float32)

    def flush(self):
        pass

    def drain(self):
        return np.zeros(0, np.float32)

    def close(self):
        self.closed = True


class FakeHub:
    """Power on/off decides whether the probe 'hears' its tone; speech is recorded."""

    mic_name, mic_on_robot = "fake mic", False

    def __init__(self, power_on=True):
        self.power_on = power_on
        self.speaker_busy = False
        self.probes = 0
        self.said: list[tuple[str, str | None]] = []

    def play_and_record(self, data, fs):
        if self.speaker_busy:
            raise SpeakerBusy("speech")
        self.probes += 1
        rng = np.random.default_rng(self.probes)
        rec = 0.002 * rng.standard_normal(int(0.6 * FS))
        if self.power_on:  # the tone arrives with some latency, quieter than it left
            start = int(0.2 * FS)
            rec[start:start + data.size] += 0.05 * data / max(1e-9, np.abs(data).max())
        return rec.astype(np.float32), FS

    def subscribe(self):
        return FakeSub(self)

    def say(self, text, voice=None, stop=None, timeout=None, **kw):
        self.said.append((text, voice))


class FakeVAD:
    """Ends an 'utterance' every 10 blocks."""

    def __init__(self):
        self.n = 0

    def reset(self):
        pass

    def feed(self, block):
        self.n += 1
        return np.ones(1600, np.float32) if self.n % 10 == 0 else None


class FakeCamera:
    def __init__(self):
        self.closed = False

    def read(self):
        time.sleep(0.01)
        return np.zeros((1920, 1080, 3), np.uint8)

    def close(self):
        self.closed = True


def fake_encode(frame, width):
    return b"\xff\xd8" + f"{width}x{frame.shape[0] * width // frame.shape[1]}".encode() + b"\xff\xd9"


class FakeBrain:
    def __init__(self, key, system, tools, followup):
        self.key, self.system, self.tools = key, system, tools

    def respond(self, text, say, act):
        act("nod", {})
        say(f"**You** said {text}!")


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("REACHY_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return tmp_path / "home"


@pytest.fixture()
def mini():
    m = ReachyMini(sim=True)
    yield m
    m.close()


def make_client(mini, tmp_path, **kw):
    kw.setdefault("hub", FakeHub())
    kw.setdefault("camera", CameraHub(open_camera=FakeCamera, encode=fake_encode, fps=50))
    kw.setdefault("devices", Devices(sound_card=lambda: True, camera=lambda: True, interval=60))
    kw.setdefault("stt", lambda audio: "hello robot")
    kw.setdefault("vad_factory", FakeVAD)
    kw.setdefault("power_monitor", False)
    kw.setdefault("static_dir", tmp_path / "static")
    app = create_app(mini, **kw)
    return app, TestClient(app)


@pytest.fixture()
def client(home, mini, tmp_path):
    app, c = make_client(mini, tmp_path, brain_factory=FakeBrain)
    with c:
        c.app_ = app
        c.ctl = app.state.controller
        yield c


# --- settings ---------------------------------------------------------------------------------
def test_settings_round_trip_never_returns_the_key(client, home):
    s = client.get("/api/settings").json()
    assert s["name"] == "Reachy" and s["api_key_set"] is False and s["first_run_done"] is False
    assert "api_key" not in s and {p["id"] for p in s["presets"]} >= {"friendly", "playful", "calm"}
    r = client.put("/api/settings", json={"name": "Pip", "location": "a bakery in Bangalore",
                                          "personality_preset": "shop", "voice": "Daniel",
                                          "api_key": "sk-ant-secret-123", "first_run_done": True,
                                          "presets": [], "api_key_set": False})  # read-only ones ignored
    assert r.status_code == 200
    for body in (r.text, client.get("/api/settings").text):
        assert "sk-ant-secret-123" not in body
    s = client.get("/api/settings").json()
    assert s["name"] == "Pip" and s["api_key_set"] is True and s["voice"] == "Daniel" and s["first_run_done"]
    f = home / "settings.json"
    assert stat.S_IMODE(os.stat(f).st_mode) == 0o600
    assert json.loads(f.read_text())["api_key"] == "sk-ant-secret-123"
    again = Settings()  # from the file
    assert again.api_key == "sk-ant-secret-123" and again.get("location") == "a bakery in Bangalore"
    prompt = again.system_prompt()
    assert "You are Pip" in prompt and "bakery in Bangalore" in prompt and "shop" in prompt
    assert client.put("/api/settings", json={"api_key": ""}).json()["api_key_set"] is False
    assert client.put("/api/settings", json={"personality_preset": "grumpy"}).status_code == 422
    assert client.put("/api/settings", json={"auto_wake": "yes"}).status_code == 422
    assert client.put("/api/settings", json={"name": "x" * 41}).status_code == 422


def test_voices_are_english_nice_first():
    out = ("Albert              en_US    # Hello! My name is Albert.\n"
           "Amélie              fr_CA    # Bonjour !\n"
           "Daniel              en_GB    # Hello! My name is Daniel.\n"
           "Eddy (English (US)) en_US    # Hello! My name is Eddy.\n"
           "Samantha            en_US    # Hello! My name is Samantha.\n"
           "Tara (English (India)) en_IN    # Hello! My name is Tara.\n"
           "Tara (English (India)) en_IN    # Hi, I'm Siri!\n")
    v = parse_voices(out)
    assert [x["name"] for x in v] == ["Samantha", "Daniel", "Tara (English (India))", "Eddy (English (US))", "Albert"]
    assert v[0] == {"name": "Samantha", "lang": "en_US", "sample": "Hello! My name is Samantha."}


# --- status, wake, sleep ------------------------------------------------------------------------
def test_status_has_the_v2_fields(client):
    s = client.get("/api/status").json()
    assert s["connected"] is True and s["power"] == "unknown" and s["power_checked_at"] is None
    assert s["state"] in ("asleep", "awake") and s["running"] is None
    assert s["devices"] == {"sound_card": True, "camera": True, "board": True}
    assert s["listening"] is False and s["talking"] is False
    assert {"pose", "busy", "pulses"} <= set(s)  # the old fields stay


def test_sleep_and_wake(client):
    assert client.post("/api/sleep").json()["running"] == "goto_sleep"
    assert client.get("/api/status").json()["running"] == "goto_sleep"
    assert client.ctl.wait(timeout=8)
    assert client.get("/api/status").json()["state"] == "asleep"
    assert client.post("/api/wake").status_code == 200
    assert client.get("/api/status").json()["state"] == "waking"
    assert client.ctl.wait(timeout=10)
    assert client.get("/api/status").json()["state"] == "awake"


# --- power ----------------------------------------------------------------------------------------
def test_band_ratio_hears_the_tone_and_not_noise():
    rng = np.random.default_rng(0)
    noise = 0.002 * rng.standard_normal(int(0.6 * FS))
    with_tone = noise.copy()
    t = tone()
    with_tone[int(0.3 * FS):int(0.3 * FS) + t.size] += (0.02 / TONE_AMP) * t  # late: a fixed window would miss it
    assert band_ratio(noise, FS) < 10
    assert band_ratio(with_tone, FS) > 100
    assert band_ratio(with_tone, 16000) == 0.0  # a 16 kHz recording cannot carry the tone


def test_power_state_on_takes_two_probes_off_takes_a_minute():
    hub = FakeHub(power_on=True)
    changes = []
    now = [1000.0]
    m = PowerMonitor(hub, on_change=lambda a, b: changes.append((a, b)), clock=lambda: now[0])
    m.check()
    assert m.state == "unknown" and m.unconfirmed
    m.check()
    assert m.state == "on" and changes == [("unknown", "on")] and m.last_ratio > 20
    hub.power_on = False
    for _ in range(2):
        now[0] += 30
        m.check()
    assert m.state == "on"  # two offs over 30 s are not enough
    hub.power_on = True
    m.check()  # ... and an on resets the count
    hub.power_on = False
    for _ in range(3):
        m.check()
        now[0] += 30
    assert m.state == "off" and changes[-1] == ("on", "off")  # 3 offs over 60 s
    hub.speaker_busy = True  # speech playing: the probe is skipped, nothing counted
    n = hub.probes
    assert m.check() is None and hub.probes == n and m.state == "off"
    hub.speaker_busy = False
    assert m.check_now()["power"] == "off"


def test_power_check_is_display_only(home, mini, tmp_path):
    """The power reading never moves the robot nor blocks a wake (owner)."""
    hub = FakeHub(power_on=False)
    now = [1000.0]
    mon = PowerMonitor(hub, clock=lambda: now[0])
    app, c = make_client(mini, tmp_path, hub=hub, power_monitor=mon)
    with c:
        ctl = app.state.controller
        for _ in range(3):
            r = c.post("/api/power/check").json()
            now[0] += 30
        assert r["power"] == "off" and r["skipped"] is False and r["checked_at"]
        s = c.get("/api/status").json()
        assert s["power"] == "off" and s["power_checked_at"] == r["checked_at"]
        assert ctl.current is None
        assert c.post("/api/wake").status_code == 200
        ctl.stop()


# --- camera ---------------------------------------------------------------------------------------
def test_camera_frame_and_stream(client):
    r = client.get("/api/camera.jpg")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    assert r.content == fake_encode(np.zeros((1920, 1080, 3)), 640)  # upright portrait, 640 wide
    r = client.get("/api/camera.mjpg?frames=3")
    assert r.status_code == 200 and r.headers["content-type"].startswith("multipart/x-mixed-replace")
    assert r.content.count(b"--frame\r\nContent-Type: image/jpeg") == 3
    assert client.get("/api/status").json()["devices"]["camera"] is True


def test_no_camera_is_503(home, mini, tmp_path):
    def broken():
        raise RuntimeError("camera 0 did not open")
    app, c = make_client(mini, tmp_path, camera=CameraHub(open_camera=broken, encode=fake_encode))
    with c:
        for path in ("/api/camera.jpg", "/api/camera.mjpg"):
            r = c.get(path)
            assert r.status_code == 503 and r.json()["error"] == "no_camera" and "did not open" in r.json()["detail"]


def test_camera_hub_shares_one_reader_and_closes_when_idle():
    opened = []

    def open_cam():
        opened.append(FakeCamera())
        return opened[-1]
    cam = CameraHub(open_camera=open_cam, encode=fake_encode, fps=50, idle_close_s=0.3)
    seqs = []
    ts = [threading.Thread(target=lambda: seqs.append(cam.next_jpeg(0, 3.0)[0])) for _ in range(4)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert len(opened) == 1 and len(seqs) == 4
    end = time.monotonic() + 3
    while cam.streaming and time.monotonic() < end:
        time.sleep(0.05)
    assert not cam.streaming and opened[0].closed


# --- listen ---------------------------------------------------------------------------------------
def test_listen_streams_audio_levels_and_transcripts(client):
    seen = set()
    with client.websocket_connect("/api/listen") as ws:
        while seen != {"audio", "level", "transcript"}:
            m = ws.receive_json()
            seen.add(m["type"])
            if m["type"] == "audio":
                assert m["rate"] == 16000
                pcm = np.frombuffer(base64.b64decode(m["pcm16"]), "<i2")
                assert 1500 <= pcm.size <= 1800
            elif m["type"] == "transcript":
                assert m == {"type": "transcript", "text": "hello robot", "final": True}
            assert client.get("/api/status").json()["listening"] is True
    end = time.monotonic() + 3
    while client.get("/api/status").json()["listening"] and time.monotonic() < end:
        time.sleep(0.05)
    assert client.get("/api/status").json()["listening"] is False


# --- talk -------------------------------------------------------------------------------------------
def test_talk_without_a_key(client):
    with client.websocket_connect("/api/talk/events") as ws:
        assert ws.receive_json() == {"type": "state", "state": "stopped"}
        r = client.post("/api/talk/start")
        assert r.status_code == 409 and r.json()["code"] == "no_key"
        m = ws.receive_json()
        assert m["type"] == "error" and m["code"] == "no_key"
    assert client.get("/api/status").json()["talking"] is False


def test_talk_hears_replies_and_moves(client, monkeypatch):
    client.put("/api/settings", json={"api_key": "sk-test", "voice": "Daniel", "name": "Pip"})
    with client.websocket_connect("/api/talk/events") as ws:
        assert ws.receive_json()["state"] == "stopped"
        assert client.post("/api/talk/start").json() == {"ok": True, "talking": True}
        got = []
        while not any(m["type"] == "reply" for m in got):
            got.append(ws.receive_json())
        assert client.get("/api/status").json()["talking"] is True
        types = [m["type"] for m in got]
        assert {"type": "heard", "text": "hello robot"} in got
        assert {"type": "action", "name": "nod", "args": {}} in got
        assert {"type": "reply", "text": "You said hello robot!"} in got
        assert types.index("heard") < types.index("action") < types.index("reply")
        assert {"type": "state", "state": "listening"} in got
        client.post("/api/talk/stop")
        while (m := ws.receive_json()) != {"type": "state", "state": "stopped"}:
            pass
    hub = client.app_.state.talk._hub_get()
    assert ("You said hello robot!", "Daniel") in hub.said
    assert client.ctl.wait(timeout=5)
    assert client.ctl.last_result["name"] == "nod"


def test_talk_brain_gets_the_settings_and_tools(client):
    client.put("/api/settings", json={"api_key": "sk-test", "name": "Pip", "location": "a toy shop"})
    made = []

    class Brain(FakeBrain):
        def __init__(self, *a):
            super().__init__(*a)
            made.append(self)
    client.app_.state.talk.brain_factory = Brain
    client.post("/api/talk/start")
    end = time.monotonic() + 3
    while not made and time.monotonic() < end:
        time.sleep(0.02)
    client.post("/api/talk/stop")
    b = made[0]
    assert b.key == "sk-test" and "You are Pip" in b.system and "a toy shop" in b.system
    names = {t["name"] for t in b.tools}
    assert {"nod", "look", "dance", "look_with_camera"} <= names


def test_talk_camera_tool_returns_an_image(client):
    talk = client.app_.state.talk
    out, err = talk._act("look_with_camera", {})
    assert not err and out[0]["type"] == "image" and out[0]["source"]["media_type"] == "image/jpeg"
    assert base64.b64decode(out[0]["source"]["data"]) == fake_encode(np.zeros((1920, 1080, 3)), 640)
    assert talk._act("tilt", {"side": "up"})[1] is True
    assert talk._act("play_move", {"name": "no_such_move"})[1] is True


def test_claude_brain_sends_camera_results_back_at_once():
    from types import SimpleNamespace as NS

    from reachy import voice

    calls = []

    def create(**kw):
        calls.append([dict(m) for m in kw["messages"]])
        if len(calls) == 1:
            return NS(stop_reason="tool_use", content=[
                NS(type="text", text="Let me look."),
                NS(type="tool_use", id="t1", name="look_with_camera", input={})])
        return NS(stop_reason="end_turn", content=[NS(type="text", text="I see a desk.")])

    brain = voice.ClaudeBrain(client=NS(beta=NS(messages=NS(create=create))), tools=[],
                              followup_tools={"look_with_camera"})
    said = []
    brain.respond("what do you see?", said.append,
                  lambda n, a: ([{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                              "data": "x"}}], False))
    assert said == ["Let me look.", "I see a desk."] and len(calls) == 2
    assert calls[1][-1]["content"][0]["type"] == "tool_result"


# --- the page -----------------------------------------------------------------------------------------
def test_static_app_is_served(home, mini, tmp_path):
    static = tmp_path / "static"
    static.mkdir()
    (static / "index.html").write_text("<html>the new app</html>")
    (static / "app.js").write_text("console.log(1)")
    (tmp_path / "secret.txt").write_text("no")
    app, c = make_client(mini, tmp_path, static_dir=static)
    with c:
        assert c.get("/").text == "<html>the new app</html>"
        assert c.get("/app.js").text == "console.log(1)" and c.get("/static/app.js").status_code == 200
        assert c.get("/static/../secret.txt").status_code == 404
        assert c.get("/static/%2e%2e/secret.txt").status_code == 404
        assert c.get("/api/nothing").status_code == 404


def test_old_page_without_static(home, mini, tmp_path):
    app, c = make_client(mini, tmp_path, static_dir=tmp_path / "none")
    with c:
        assert "Stop / hold" in c.get("/").text


# --- the hub ------------------------------------------------------------------------------------------
def test_downsampler_blocks_the_probe_tone_and_keeps_speech():
    t = np.arange(FS) / FS
    d = Downsampler(FS, 16000)
    speech = np.concatenate([d(b) for b in np.split(np.sin(2 * np.pi * 1000 * t), 50)])
    d = Downsampler(FS, 16000)
    probe = np.concatenate([d(b) for b in np.split(np.sin(2 * np.pi * 17000 * t), 50)])
    assert abs(speech.size - 16000) <= 1
    assert np.sqrt(np.mean(speech[200:] ** 2)) > 0.6  # ~0.707
    assert np.sqrt(np.mean(probe[200:] ** 2)) < 0.01  # no 1 kHz alias


class FakeSD:
    def __init__(self):
        self.streams, self.played = [], []

    def query_devices(self, idx=None, kind=None):
        devs = [{"name": "MacBook Pro Microphone", "max_input_channels": 1, "max_output_channels": 0,
                 "default_samplerate": 48000.0},
                {"name": "USB Audio Device", "max_input_channels": 1, "max_output_channels": 2,
                 "default_samplerate": 48000.0}]
        return devs if idx is None and kind is None else devs[1 if idx is None else idx]

    def InputStream(self, **kw):
        sd = self

        class S:
            def __init__(self):
                self.cb = kw["callback"]
                sd.streams.append(self)

            def start(self):
                pass

            def stop(self):
                pass

            def close(self):
                pass
        return S()

    def play(self, data, fs, device=None):
        self.played.append((np.asarray(data).shape, fs, device))
        self.streams[0].cb(np.full((960, 1), 0.5, np.float32), 960, None, None) if self.streams else None

    def get_stream(self):
        return type("St", (), {"active": False})()

    def stop(self):
        pass


def test_hub_fans_out_one_mic_and_serializes_the_speaker():
    sd = FakeSD()
    hub = AudioHub(sd=sd, list_say_devices=lambda: ["USB Audio Device"])
    a, b = hub.subscribe(), hub.subscribe()
    assert len(sd.streams) == 1 and hub.mic_name == "USB Audio Device" and hub.mic_on_robot
    sd.streams[0].cb(np.ones((960, 1), np.float32), 960, None, None)
    assert a.get(0.1).size == 960 and b.get(0.1).size == 960
    b.close()
    rec, fs = hub.play_and_record(tone(), 48000, extra_s=0.0)
    assert fs == 48000 and rec.size == 960 and np.allclose(rec, 0.5)
    assert sd.played[-1][0] == (12000, 2)  # mono tone sent to both channels of the robot's card
    with hub.speaker("speech"):
        assert hub.speaker_busy and hub.speaker_owner == "speech"
        with pytest.raises(SpeakerBusy):
            hub.play_and_record(tone(), 48000)
    assert not hub.speaker_busy


# --- dev mode -------------------------------------------------------------------------------------
def test_dev_mode(home, mini, tmp_path):
    import logging

    hub = FakeHub(power_on=True)
    mon = PowerMonitor(hub)
    app, c = make_client(mini, tmp_path, hub=hub, power_monitor=mon)
    with c:
        c.post("/api/power/check")
        c.get("/api/camera.jpg")
        logging.getLogger("reachy.test").warning("dev mode sees this line")
        time.sleep(0.3)  # some control-loop ticks
        d = c.get("/api/dev").json()
    assert d["firmware_version"] is None and d["simulated"] is True  # the sim board has no firmware
    assert 30 < d["loop_hz"] < 70 and d["loop_jitter_ms"] >= 0
    assert d["power_probe"]["state"] == "on" and d["power_probe"]["ratio"] > 20 and d["power_probe"]["at"]
    assert d["clearance_mm"] == pytest.approx(
        __import__("reachy.collision", fromlist=["x"]).real_gap(mini.get_current_head_pose(),
                                                                mini.get_current_body_yaw()), abs=0.01)
    cal = d["calibration"]
    assert len(cal["home_us"]) == 6 and len(cal["antenna_home_us"]) == 2
    assert {"lower_sign", "clearance_offset_mm", "path"} <= set(cal)
    assert d["audio_devices"]["input"] == "fake mic"
    assert d["camera_index"] is None and d["camera_open"] is True
    assert any(line["msg"] == "dev mode sees this line" for line in d["log"]) and len(d["log"]) <= 20


def test_websockets_connect_through_uvicorn(home, mini, tmp_path):
    """The sockets work through a real server (uvicorn needs the `websockets` package)."""
    import asyncio

    uvicorn = pytest.importorskip("uvicorn")
    websockets = pytest.importorskip("websockets")
    app, _ = make_client(mini, tmp_path)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning", ws="auto"))
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    end = time.monotonic() + 10
    while not server.started and time.monotonic() < end:
        time.sleep(0.05)
    assert server.started
    port = server.servers[0].sockets[0].getsockname()[1]

    async def talk_and_listen():
        async with websockets.connect(f"ws://127.0.0.1:{port}/api/talk/events") as ws:
            assert json.loads(await asyncio.wait_for(ws.recv(), 5)) == {"type": "state", "state": "stopped"}
        async with websockets.connect(f"ws://127.0.0.1:{port}/api/listen") as ws:
            types = set()
            while "audio" not in types or "level" not in types:
                types.add(json.loads(await asyncio.wait_for(ws.recv(), 5))["type"])

    try:
        asyncio.run(talk_and_listen())
    finally:
        server.should_exit = True
        th.join(timeout=5)
