"""The power monitor never flaps to off on bad probes, and never acts on the robot by default.

On the real robot a failed probe (no recording, ratio 0.0) counted as off, and every
off put the robot to sleep between the owner's moves. These tests script probe results with a
fake hub and a fake clock.
"""

from __future__ import annotations

import time

import numpy as np
import pytest

from reachy import power
from reachy.audiohub import SpeakerBusy
from reachy.power import PowerMonitor, classify

FS = 48000


class ScriptHub:
    """Each probe takes the next item: a ratio (float), "fail" (PortAudio error), "empty",
    "short", "silent" or "busy" (SpeakerBusy). `band_ratio` is patched to return the scripted
    ratio, so the numbers are exactly the ones seen on the robot."""

    mic_name, mic_on_robot, output_name = "fake mic", False, None

    def __init__(self, script=()):
        self.script = list(script)
        self.speaker_busy = False
        self.idle_s = float("inf")
        self.probes = 0
        self.reopened = 0
        self.ratio = 0.0

    def speaker_idle_s(self):
        return 0.0 if self.speaker_busy else self.idle_s

    def reopen(self):
        self.reopened += 1

    def play_and_record(self, data, fs):
        item = self.script.pop(0)
        self.probes += 1
        if item == "fail":
            raise RuntimeError("||PaMacCore (AUHAL)|| Error on line 2523: err='-50'")
        if item == "busy":
            raise SpeakerBusy("speech")
        if item == "empty":
            return np.zeros(0, np.float32), FS
        if item == "short":
            return np.full(500, 0.01, np.float32), FS
        if item == "silent":
            return np.zeros(int(0.55 * FS), np.float32), FS
        self.ratio = float(item)
        return (0.002 * np.random.default_rng(self.probes).standard_normal(int(0.55 * FS))).astype(np.float32), FS


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class Robot:
    """What the monitor asks about the robot."""

    def __init__(self):
        self.busy = False
        self.idle = float("inf")
        self.awake = True


@pytest.fixture()
def rig(monkeypatch):
    hub = ScriptHub()
    monkeypatch.setattr(power, "band_ratio", lambda x, fs, *a, **k: hub.ratio)
    clock = Clock()
    robot = Robot()
    changes = []
    m = PowerMonitor(hub, on_change=lambda a, b: changes.append((a, b)), clock=clock)
    m.robot_busy = lambda: robot.busy
    m.move_idle_s = lambda: 0.0 if robot.busy else robot.idle
    m.robot_awake = lambda: robot.awake
    return m, hub, clock, robot, changes


def feed(m, hub, clock, items, every=20.0):
    for item in items:
        hub.script.append(item)
        m.check()
        clock.t += every


def turn_on(m, hub, clock):
    feed(m, hub, clock, [120.0, 120.0], every=1.0)
    assert m.state == "on"


# --- classification -----------------------------------------------------------------------------
def test_classify_failures_are_unknown_never_off():
    noise = 0.002 * np.random.default_rng(1).standard_normal(int(0.55 * FS))
    assert classify(np.zeros(0), FS)[0] == "unknown"
    assert classify(np.zeros(int(0.55 * FS)), FS)[0] == "unknown"  # dead stream
    assert classify(noise[:1000], FS)[0] == "unknown"  # too short
    assert classify(noise, 16000)[:2] == ("unknown", 0.0)  # cannot carry the tone: ratio 0
    assert classify(noise, FS)[0] == "off"  # real background: a valid off


# --- state rules -------------------------------------------------------------------------------
def test_failed_and_zero_probes_do_not_change_the_state(rig):
    m, hub, clock, robot, changes = rig
    turn_on(m, hub, clock)
    feed(m, hub, clock, ["fail", 0.0, "empty", "short", "silent"] * 4)
    assert m.state == "on" and changes == [("unknown", "on")]
    assert not m.unconfirmed
    assert hub.reopened >= 3  # failures in a row reopen the hub's streams
    assert all(h["failed"] and h["result"] == "unknown" for h in m.history)


def test_one_off_and_three_quick_offs_do_not_change_it(rig):
    m, hub, clock, robot, changes = rig
    turn_on(m, hub, clock)
    feed(m, hub, clock, [3.0])
    assert m.state == "on"
    feed(m, hub, clock, [3.0, 3.0], every=20.0)  # 3 offs spanning 40 s
    assert m.state == "on"
    feed(m, hub, clock, [120.0])  # an on breaks the run
    feed(m, hub, clock, [3.0, 3.0, 3.0, 3.0, 3.0], every=5.0)  # 5 offs within 20 s
    assert m.state == "on"


def test_three_offs_over_a_minute_change_it(rig):
    m, hub, clock, robot, changes = rig
    turn_on(m, hub, clock)
    feed(m, hub, clock, [3.0, 3.0, 3.0], every=30.0)  # at 0, 30, 60 s
    assert m.state == "off" and changes[-1] == ("on", "off")


def test_failures_between_offs_neither_count_nor_reset(rig):
    m, hub, clock, robot, changes = rig
    turn_on(m, hub, clock)
    feed(m, hub, clock, [3.0, "fail", 3.0, 0.0, 3.0], every=15.0)  # 3 valid offs over 60 s
    assert m.state == "off"


def test_ambiguous_ratio_is_unknown(rig):
    m, hub, clock, robot, changes = rig
    turn_on(m, hub, clock)
    feed(m, hub, clock, [15.0, 25.0, 10.0, 29.9] * 3, every=30.0)
    assert m.state == "on" and not m.unconfirmed
    assert m.last_result == "unknown" and not m.history[-1]["failed"] and m.history[-1]["why"] == "ambiguous"
    m2, hub2 = PowerMonitor(hub, clock=clock), hub  # from unknown, ambiguous never confirms on
    feed(m2, hub2, clock, [20.0, 20.0, 20.0], every=1.0)
    assert m2.state == "unknown"


def test_going_on_takes_two_probes(rig):
    m, hub, clock, robot, changes = rig
    feed(m, hub, clock, [120.0], every=1.0)
    assert m.state == "unknown" and m.unconfirmed
    feed(m, hub, clock, [120.0], every=1.0)
    assert m.state == "on"
    feed(m, hub, clock, [3.0, 3.0, 3.0], every=30.0)
    assert m.state == "off"
    feed(m, hub, clock, [120.0], every=1.0)
    assert m.state == "off"
    feed(m, hub, clock, [120.0], every=1.0)
    assert m.state == "on" and changes == [("unknown", "on"), ("on", "off"), ("off", "on")]


def test_no_off_while_awake_and_a_move_ran_recently(rig):
    m, hub, clock, robot, changes = rig
    turn_on(m, hub, clock)
    robot.idle = 30.0  # a move ended 30 s ago
    feed(m, hub, clock, [3.0, 3.0, 3.0], every=30.0)
    assert m.state == "on" and m.unconfirmed
    robot.idle = 61.0
    hub.idle_s = 5.0 + 1  # but speech 6 s ago
    feed(m, hub, clock, [3.0])
    assert m.state == "on"
    hub.idle_s = 11.0
    feed(m, hub, clock, [3.0])
    assert m.state == "off"
    # asleep, the move and sound conditions do not apply (only the minute of evidence)
    turn_on(m, hub, clock)
    robot.awake, robot.idle, hub.idle_s = False, 6.0, 6.0
    feed(m, hub, clock, [3.0, 3.0, 3.0], every=30.0)
    assert m.state == "off"


def test_probes_are_skipped_while_busy_and_just_after(rig):
    m, hub, clock, robot, changes = rig
    turn_on(m, hub, clock)
    n = hub.probes
    robot.busy = True
    assert m.check() is None
    robot.busy, robot.idle = False, 4.0  # a move ended 4 s ago
    assert m.check() is None
    robot.idle = float("inf")
    hub.speaker_busy = True
    assert m.check() is None
    hub.speaker_busy, hub.idle_s = False, 2.0  # speech ended 2 s ago
    assert m.check() is None
    assert hub.probes == n and m.skipped == 4 and m.state == "on"
    assert m.check_now()["skipped"] is True and hub.probes == n
    hub.idle_s = 5.5
    hub.script.append(120.0)
    assert m.check() == 120.0 and hub.probes == n + 1
    hub.script.append("busy")  # the speaker got taken between the check and the probe
    assert m.check() is None and m.state == "on"


def test_the_reported_flapping_never_changes_the_state(rig):
    """The live log: on, then 0.0 / 0.0 / 120 / 0.0 ... every ~20 s, with the owner
    playing emotions and dances between, and a PortAudio error now and then."""
    m, hub, clock, robot, changes = rig
    turn_on(m, hub, clock)
    seq = [0.0, 0.0, 120.0, 0.0, "fail", 0.0, 0.0, 95.0, 0.0, 0.0, 0.0, 137.0, 0.0, "fail", 0.0, 0.0] * 5
    for i, item in enumerate(seq):
        robot.busy = i % 4 == 1  # a move every so often: those probes are skipped
        hub.script.append(item)
        m.check()
        hub.script.clear()
        clock.t += 20.0
    assert m.state == "on" and changes == [("unknown", "on")]
    assert len(m.history) == 10


# --- the app: display only by default ------------------------------------------------------------
pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from reachy import ReachyMini  # noqa: E402
from reachy.dashboard import create_app  # noqa: E402
from reachy.dashboard.app import Devices  # noqa: E402
from reachy.dashboard.camera import CameraHub  # noqa: E402

ACTIONS = ("run", "stop", "sleep", "wake", "hold_sleep", "prepare_sleep", "play_move", "run_fn",
           "set_pose", "neutral", "stream_target")


@pytest.fixture()
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("REACHY_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


@pytest.fixture()
def app_rig(home, tmp_path, monkeypatch):
    hub = ScriptHub()
    monkeypatch.setattr(power, "band_ratio", lambda x, fs, *a, **k: hub.ratio)
    clock = Clock()
    mon = PowerMonitor(hub, clock=clock)
    mini = ReachyMini(sim=True)

    class Cam:
        def read(self):
            time.sleep(0.01)
            return np.zeros((8, 8, 3), np.uint8)

        def close(self):
            pass

    app = create_app(mini, hub=hub, power_monitor=mon, static_dir=tmp_path / "static",
                     camera=CameraHub(open_camera=Cam, encode=lambda f, w: b"", fps=50),
                     devices=Devices(sound_card=lambda: True, camera=lambda: True, interval=60),
                     stt=lambda audio: "", ai_factory=lambda *a: type("AI", (), {"running": False,
                                                                                 "stop": lambda self: None})())
    ctl = app.state.controller
    calls = []
    for name in ACTIONS:
        real = getattr(ctl, name)

        def spy(*a, _n=name, _r=real, **k):
            calls.append(_n)
            return _r(*a, **k)
        setattr(ctl, name, spy)
    with TestClient(app) as c:
        yield app, c, mon, hub, clock, ctl, calls
    mini.close()


def test_default_power_changes_never_touch_the_robot(app_rig):
    app, c, mon, hub, clock, ctl, calls = app_rig
    asleep = ctl.asleep
    feed(mon, hub, clock, [120.0, 120.0], every=1.0)
    assert c.get("/api/status").json()["power"] == "on"
    feed(mon, hub, clock, [3.0, 3.0, 3.0, 3.0], every=30.0)
    assert c.get("/api/status").json()["power"] == "off"
    feed(mon, hub, clock, [0.0, "fail", 120.0, 120.0, 3.0, 3.0, 3.0, 3.0, 120.0, 120.0], every=30.0)
    time.sleep(1.5)  # an auto-wake thread, if one were started, would have run by now
    assert calls == [] and ctl.asleep == asleep and not ctl.busy
    d = c.get("/api/dev").json()["power_probe"]
    assert d["state"] == "on" and d["actions"] is False and len(d["history"]) == 10
    assert any(h["failed"] for h in d["history"]) and {"at", "ratio", "result", "failed"} <= set(d["history"][0])


def test_wake_is_not_blocked_by_a_power_off_reading(app_rig):
    app, c, mon, hub, clock, ctl, calls = app_rig
    feed(mon, hub, clock, [3.0, 3.0, 3.0], every=30.0)
    assert c.get("/api/status").json()["power"] == "off"
    assert c.post("/api/wake").status_code == 200
    ctl.stop()


def test_power_actions_prepare_sleep_gently_and_wake_on_return(app_rig):
    app, c, mon, hub, clock, ctl, calls = app_rig
    assert c.put("/api/settings", json={"power_actions": True}).status_code == 200
    feed(mon, hub, clock, [120.0, 120.0], every=1.0)
    assert calls == []  # unknown -> on: nothing
    # a move ended 30 s ago (the monitor's view says otherwise): the app still leaves the robot be
    ctl._ended_at = time.monotonic() - 30
    mon.move_idle_s = lambda: float("inf")
    feed(mon, hub, clock, [3.0, 3.0, 3.0], every=30.0)
    assert mon.state == "off" and calls == ["prepare_sleep"] and ctl.current is None
    # a fresh off, a minute after the last move: goto_sleep at its own pace, nothing stopped
    feed(mon, hub, clock, [120.0, 120.0], every=1.0)
    ctl._ended_at = time.monotonic() - 61
    calls.clear()
    feed(mon, hub, clock, [3.0, 3.0, 3.0], every=30.0)
    assert mon.state == "off" and calls[:2] == ["prepare_sleep", "run"] and "stop" not in calls
    assert ctl.current == "goto_sleep" and ctl.wait(timeout=8) and ctl.asleep
    feed(mon, hub, clock, [120.0, 120.0], every=1.0)  # off -> on: wakes after the servos settle
    end = time.monotonic() + 8
    while ctl.current != "wake_up" and time.monotonic() < end:
        time.sleep(0.05)
    assert ctl.current == "wake_up"
    ctl.stop()


def test_power_actions_never_sleep_a_robot_mid_move(app_rig):
    app, c, mon, hub, clock, ctl, calls = app_rig
    c.put("/api/settings", json={"power_actions": True})
    feed(mon, hub, clock, [120.0, 120.0], every=1.0)
    feed(mon, hub, clock, [3.0, 3.0], every=30.0)
    ctl._ended_at = time.monotonic() - 61
    # the monitor's view lags: the move starts just as off is confirmed
    mon.robot_busy, mon.move_idle_s = (lambda: False), (lambda: float("inf"))
    ctl.run("neutral")
    calls.clear()
    feed(mon, hub, clock, [3.0])
    assert mon.state == "off" and calls == ["prepare_sleep"] and ctl.current == "neutral"
    ctl.wait(timeout=8)
