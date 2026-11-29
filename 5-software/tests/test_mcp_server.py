"""The MCP server (`reachy.mcp_server`) against a simulated robot only, with fakes for the
speaker, microphone, speech-to-text, camera and face detector. No audio, camera or serial port
is ever opened. Recorded moves come from a tiny test-owned library (`REACHY_DATA`).
"""

from __future__ import annotations

import json
import threading
import time

import anyio
import numpy as np
import pytest

from reachy import ReachyMini
from reachy import moves as M
from reachy.behaviors import P
from reachy.kinematics import create_head_pose
from reachy.mcp_server import RobotTools, build_server
from reachy.vision import Face

pytest.importorskip("mcp")

W, H = 1080, 1920  # an upright camera frame


# --- fakes --------------------------------------------------------------------------------
class FakeSpeaker:
    def __init__(self, seconds: float = 0.4):
        self.seconds = seconds
        self.said: list[str] = []
        self._until = 0.0
        self.stopped = 0

    def speak(self, text: str, block: bool = False) -> None:
        self.said.append(text)
        self._until = time.monotonic() + self.seconds

    def is_speaking(self) -> bool:
        return time.monotonic() < self._until

    def stop(self) -> None:
        self.stopped += 1
        self._until = 0.0


def _speech(fs: int = 16000, quiet_s: float = 0.6, talk_s: float = 0.8, after_s: float = 1.2) -> list[np.ndarray]:
    rng = np.random.default_rng(0)
    quiet = lambda s: 0.002 * rng.standard_normal(int(fs * s))  # noqa: E731
    t = np.arange(int(fs * talk_s)) / fs
    sig = np.concatenate([quiet(quiet_s), 0.3 * np.sin(2 * np.pi * 220 * t), quiet(after_s)]).astype(np.float32)
    n = int(fs * 0.03)
    return [sig[i:i + n] for i in range(0, sig.size, n)]


class FakeMic:
    def __init__(self, blocks: list[np.ndarray]):
        self._blocks = blocks
        self.muted = True
        self.mutes: list[bool] = []
        self.closed = False

    def mute(self, on: bool = True) -> None:
        self.muted = on
        self.mutes.append(on)

    def blocks(self, timeout: float = 1.0):
        for b in self._blocks:
            yield b
        while True:  # then nothing more arrives
            time.sleep(0.01)
            yield np.zeros(0, np.float32)

    def close(self) -> None:
        self.closed = True


class FakeSTT:
    def __init__(self, text: str = "hello robot"):
        self.text = text
        self.heard: list[int] = []

    def __call__(self, audio16k: np.ndarray) -> str:
        self.heard.append(len(audio16k))
        return self.text


class FakeCamera:
    def __init__(self):
        self.reads = 0
        self.closed = False

    def read(self):
        self.reads += 1
        f = np.zeros((H, W, 3), np.uint8)
        f[:, : W // 2] = (0, 0, 255)  # left half red
        return f

    def close(self) -> None:
        self.closed = True


class FakeDetector:
    def __init__(self, faces: list[Face]):
        self.faces = faces

    def detect(self, frame):
        return list(self.faces)


# --- fixtures -----------------------------------------------------------------------------
def _move_file(n: int = 21, dt: float = 0.05) -> dict:
    time_, data = [], []
    for i in range(n):
        s = i / (n - 1)
        head = create_head_pose(z=0.003, pitch=6 * np.sin(2 * np.pi * s), mm=False)
        time_.append(i * dt)
        data.append({"head": head.tolist(), "antennas": [0.3 * s, -0.3 * s], "body_yaw": 0.0})
    return {"time": time_, "set_target_data": data}


@pytest.fixture(autouse=True)
def library(tmp_path, monkeypatch):
    d = tmp_path / M.LIBRARIES["emotions"].split("/")[1]
    d.mkdir()
    (d / "cheerful1.json").write_text(json.dumps({"description": "Happy to see you. Long text.", **_move_file()}))
    (tmp_path / M.LIBRARIES["dances"].split("/")[1]).mkdir()
    monkeypatch.setenv("REACHY_DATA", str(tmp_path))
    return tmp_path


@pytest.fixture()
def parts():
    return dict(speaker=FakeSpeaker(), mic=FakeMic(_speech()), stt=FakeSTT(), camera=FakeCamera(),
                detector=FakeDetector([Face(100, 800, 200, 200, 0.9)]))


@pytest.fixture()
def tools(parts):
    mini = ReachyMini(sim=True)
    t = RobotTools(mini, speaker=lambda: parts["speaker"], mic=lambda: parts["mic"], stt=lambda: parts["stt"],
                   camera=lambda: parts["camera"], detector=lambda: parts["detector"])
    yield t
    t.stop()
    t.close()
    mini.close()


# --- tools, called directly ---------------------------------------------------------------
def test_state_says_simulated(tools):
    st = tools.robot_state()
    assert st["simulated"] is True and st["board"] == "simulated"
    assert st["running"] is None and st["speaking"] is False and st["listening"] is False
    assert set(st["head"]) >= {"x_mm", "z_mm", "pitch_up_deg", "yaw_deg"}


def test_list_actions_has_behaviours_and_moves(tools):
    a = tools.list_actions()
    names = {b["name"] for b in a["behaviours"]}
    assert {"nod", "shake", "dance", "tilt"} <= names
    assert all(b["description"] for b in a["behaviours"])
    assert a["emotions"] == [{"name": "cheerful1", "description": "Happy to see you.", "seconds": 1.0}]
    assert a["dances"] == [] and "note" not in a


def test_do_action_runs_a_behaviour_to_the_end(tools):
    assert tools.do_action("nod") == "nod: done"
    assert np.allclose(tools.mini.get_current_head_pose(), P(), atol=1e-6)
    assert tools.robot_state()["last_action"] == {"name": "nod", "result": "done"}
    with pytest.raises(ValueError, match="no action"):
        tools.do_action("moonwalk")


def test_do_action_plays_a_recorded_move(tools):
    assert tools.do_action("cheerful1") == "move:cheerful1: done"


def test_one_motion_at_a_time_and_stop(tools):
    assert tools.do_action("dance", wait=False) == "dance started"
    assert tools.robot_state()["running"] == "dance"
    with pytest.raises(RuntimeError, match="busy"):
        tools.do_action("nod")
    with pytest.raises(RuntimeError, match="busy"):
        tools.look(20, 0)
    t0 = time.monotonic()
    tools.stop()
    assert time.monotonic() - t0 < 1.0
    assert tools.robot_state()["running"] is None
    assert tools.ctl.last_result == {"name": "dance", "result": "stopped"}
    assert tools.do_action("nod") == "nod: done"  # free again


def test_look_turns_the_body(tools):
    out = tools.look(30, 10)
    assert out.startswith("look (yaw +30, pitch +10): done")
    st = tools.robot_state()
    assert st["body_yaw_deg"] == pytest.approx(30, abs=0.5)
    assert st["head"]["pitch_up_deg"] == pytest.approx(10, abs=0.5)
    assert abs(st["head"]["yaw_relative_to_body_deg"]) <= 8
    tools.look(500, -500)  # clamped, not refused
    assert tools.robot_state()["body_yaw_deg"] == pytest.approx(60, abs=0.5)


def test_say_speaks_and_wobbles(tools, parts):
    base = tools.mini.get_current_head_pose()
    seen = []
    th = threading.Thread(target=lambda: seen.append(tools.say("**Hello** there! *smiles*")))
    th.start()
    poses = []
    while th.is_alive():
        poses.append(tools.mini.get_current_head_pose())
        time.sleep(0.02)
    th.join()
    assert seen == ["said"] and parts["speaker"].said == ["Hello there!"]
    assert max(np.abs(p[:3, :3] - base[:3, :3]).max() for p in poses) > 1e-3  # the head moved while talking
    assert tools._wobble is None
    assert tools.say("  ") == "nothing to say"


def test_say_during_an_action_does_not_wobble(tools, parts):
    tools.do_action("breathe", wait=False)
    assert tools.say("Hi!") == "said"
    assert tools.robot_state()["running"] == "breathe"  # the action was not cut short
    tools.stop()


def test_motion_ends_the_wobble(tools, parts):
    parts["speaker"].seconds = 3.0
    th = threading.Thread(target=tools.say, args=("A long sentence.",))
    th.start()
    while tools._wobble is None:
        time.sleep(0.01)
    assert tools.do_action("nod") == "nod: done"  # the wobble yields; speech goes on
    assert th.is_alive()
    tools.stop()
    th.join(timeout=2)
    assert not th.is_alive() and parts["speaker"].stopped


def test_listen_returns_the_transcript(tools, parts):
    assert tools.listen(5) == "hello robot"
    assert parts["stt"].heard and parts["mic"].muted  # muted again afterwards
    assert tools.robot_state()["listening"] is False


def test_listen_on_silence_is_empty(tools, parts):
    parts["mic"]._blocks = [np.zeros(480, np.float32) + 0.001] * 40
    t0 = time.monotonic()
    assert tools.listen(1) == ""
    assert 0.9 < time.monotonic() - t0 < 2.0
    assert parts["stt"].heard == []


def test_snapshot_is_a_small_upright_jpeg(tools):
    import cv2

    data = tools.snapshot()
    assert data[:2] == b"\xff\xd8"
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    assert img.shape[:2] == (768, 432)  # portrait, long side 768
    assert img[400, 50, 2] > 200 and img[400, 400, 2] < 50  # the red half stayed on the left


def test_people_gives_angles_to_look_at(tools, parts):
    p = tools.people()
    assert p["count"] == 1
    f = p["faces"][0]
    assert f["look_yaw_deg"] > 5 and f["where"] == "robot's left"  # a face on the image's left
    assert 0.3 < f["distance_m"] < 4.0
    parts["detector"].faces = []
    assert tools.people() == {"count": 0, "faces": []}


def test_wake_and_sleep(tools):
    tools.wake()
    assert tools.robot_state()["running"] == "wake_up" and not tools.asleep
    assert tools.do_action("nod") == "nod: done"  # waits for the wake-up instead of failing busy
    tools.sleep()
    assert tools.asleep and tools.robot_state()["running"] is None


# --- over MCP -----------------------------------------------------------------------------
def test_mcp_round_trip(tools):
    from mcp.client import Client

    async def main():
        async with Client(build_server(tools)) as c:
            listed = await c.list_tools()
            names = {t.name for t in listed.tools}
            assert names == {"robot_state", "list_actions", "do_action", "stop", "look", "say", "listen",
                             "snapshot", "people"}
            assert all(t.description for t in listed.tools)
            assert "right eye" in next(t for t in listed.tools if t.name == "snapshot").description.lower()
            st = await c.call_tool("robot_state", {})
            assert not st.is_error
            assert json.loads(st.content[0].text)["simulated"] is True
            r = await c.call_tool("do_action", {"name": "nod"})
            assert not r.is_error and r.content[0].text == "nod: done"
            bad = await c.call_tool("do_action", {"name": "moonwalk"})
            assert bad.is_error and "no action" in bad.content[0].text
            img = await c.call_tool("snapshot", {})
            assert img.content[0].type == "image" and img.content[0].mime_type == "image/jpeg"

    anyio.run(main)
    assert tools.asleep  # the server going away put the robot to sleep


def test_cli_mcp_config(capsys):
    from reachy.cli import main

    assert main(["mcp-config", "--sim"]) == 0
    cfg = json.loads(capsys.readouterr().out)
    s = cfg["mcpServers"]["reachy"]
    args = s["args"]
    assert args[:2] == ["run", "--project"] and args[2].startswith("/")
    assert args[-3:] == ["reachy", "mcp", "--sim"] and "mcp" in args[args.index("--extra") + 1:]
