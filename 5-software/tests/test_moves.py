"""Recorded moves (`reachy.moves`) on a tiny test-owned library, against a simulated robot only.

The library is written to a temporary folder and found through `REACHY_DATA`, so these tests
never need (or download) Pollen's datasets, and their retarget plans are cached there too.
"""

from __future__ import annotations

import json
import threading
import time

import numpy as np
import pytest

from reachy import ReachyMini
from reachy import collision as C
from reachy import moves as M
from reachy.behaviors import P
from reachy.kinematics import create_head_pose, matrix_to_rpy
from reachy.robot import Limits


def _frames(n: int, dt: float, fn) -> dict:
    """A move file: fn(s in [0, 1]) -> (pose kwargs in metres/degrees, antennas rad, body_yaw rad)."""
    time_, data = [], []
    for i in range(n):
        s = i / (n - 1)
        pose, ant, by = fn(s)
        head = create_head_pose(**pose, mm=False)
        time_.append(100.0 + i * dt)  # recordings do not start at 0
        data.append({"head": head.tolist(), "antennas": list(ant), "body_yaw": by, "check_collision": False})
    return {"time": time_, "set_target_data": data}


def _wave(s, k=1.0):
    return np.sin(2 * np.pi * k * s)


FIXTURE = {
    "emotions": {
        # gentle: a small nod with happy antennas, 1 s
        "happy1": ("A cheerful little nod. Use it when someone says something nice! More text here.",
                   _frames(26, 0.04, lambda s: (dict(z=0.004, pitch=8 * _wave(s)), (0.5 * _wave(s, 2), -0.5 * _wave(s, 2)), 0.0))),
        # far past what the hobby head can do: big yaw with no body turn, deep pitch, low and forward
        "wild1": ("Everything at once, " + "much too far " * 10,
                  _frames(21, 0.05, lambda s: (dict(x=0.03 * _wave(s), y=-0.02, z=-0.03 + 0.01 * s, roll=35 * _wave(s),
                                                    pitch=40, yaw=70 * _wave(s, 0.5)), (2.5, -2.5), 0.3 * _wave(s)))),
        # long and slow: what Stop cuts short
        "long1": ("Slow look around.", _frames(51, 0.2, lambda s: (dict(z=0.002, yaw=20 * _wave(s)), (0.0, 0.0), 0.0))),
    },
    "dances": {
        "sway": ("Side to side with the body.",
                 _frames(31, 0.05, lambda s: (dict(roll=10 * _wave(s, 2), yaw=15 * _wave(s)), (0.3, 0.3), np.radians(15) * _wave(s)))),
    },
}


@pytest.fixture(scope="session")
def library(tmp_path_factory):
    root = tmp_path_factory.mktemp("hf")
    for lib, moves in FIXTURE.items():
        d = root / M.LIBRARIES[lib].split("/")[1]
        d.mkdir()
        (d / "README.md").write_text("not a move")
        for name, (desc, data) in moves.items():
            (d / f"{name}.json").write_text(json.dumps({"description": desc, **data}))
    (root / "reachy-mini-emotions-library" / "happy1.wav").write_bytes(b"")  # only its presence matters
    return root


@pytest.fixture(autouse=True)
def data(library, monkeypatch):
    monkeypatch.setenv("REACHY_DATA", str(library))
    return library


@pytest.fixture()
def mini():
    m = ReachyMini(sim=True)
    yield m
    m.close()


# --- loading ---------------------------------------------------------------------------
def test_catalog_lists_both_libraries(data):
    cat = {m["name"]: m for m in M.catalog()}
    assert set(cat) == {"happy1", "wild1", "long1", "sway"}  # README.md is skipped
    assert [m["name"] for m in M.catalog("dances")] == ["sway"]
    h = cat["happy1"]
    assert h["library"] == "emotions" and h["duration"] == pytest.approx(1.0) and h["sound"] is True
    assert h["short"] == "A cheerful little nod."
    assert len(cat["wild1"]["short"]) <= 80 and cat["wild1"]["short"].endswith("…")
    assert cat["sway"]["sound"] is False
    assert M.list_moves() == {"emotions": ["happy1", "long1", "wild1"], "dances": ["sway"]}


def test_load_a_move(data):
    m = M.find("sway")
    assert m.library == "dances" and m.name == "sway"
    assert m.t[0] == 0.0 and m.duration == pytest.approx(1.5)
    assert m.head.shape == (31, 4, 4) and m.antennas.shape == (31, 2) and m.body_yaw.shape == (31,)
    assert M.find("happy1").sound == data / "reachy-mini-emotions-library" / "happy1.wav"
    with pytest.raises(KeyError):
        M.find("nope")


# --- retarget safety -------------------------------------------------------------------
@pytest.mark.parametrize("name", ["happy1", "wild1", "long1", "sway"])
def test_every_planned_frame_is_safe(name, data):
    L = Limits()
    pl = M.plan(M.find(name))
    assert len(pl.t) == len(pl.head) == len(pl.body_yaw) == len(pl.antennas)
    for head, by in zip(pl.head, pl.body_yaw):
        assert C.real_gap(head, by) >= L.min_gap_mm
        rel = np.degrees(matrix_to_rpy(head[:3, :3])[2] - by)
        assert abs((rel + 180) % 360 - 180) <= M.REL_YAW + 1e-6
        assert L.body_yaw[0] - 1e-6 <= np.degrees(by) <= L.body_yaw[1] + 1e-6
    assert np.all(np.abs(np.degrees(pl.antennas)) <= L.antenna[1] + 1e-6)
    # cached: a second plan is read back, the same
    assert list((data / "plans").glob(f"*-{name}-*.npz"))
    again = M.plan(M.find(name))
    assert np.allclose(again.head, pl.head) and np.allclose(again.body_yaw, pl.body_yaw)


def test_the_wild_move_had_to_be_tamed(data):
    pl = M.plan(M.find("wild1"))
    assert pl.lifted > 0  # it was raised to clear the body somewhere
    yaws = np.degrees([matrix_to_rpy(h[:3, :3])[2] for h in pl.head])
    assert np.max(np.abs(yaws)) > 30  # the look still happens, the body doing most of it


# --- playback ---------------------------------------------------------------------------
class _Spy:
    """The simulated robot, recording every streamed target."""

    def __init__(self, mini):
        self._m, self.streamed = mini, []

    def __getattr__(self, k):
        return getattr(self._m, k)

    def set_target(self, head=None, antennas=None, body_yaw=None):
        self.streamed.append((np.array(head), body_yaw))
        self._m.set_target(head=head, antennas=antennas, body_yaw=body_yaw)

    def play_timeline(self, t, heads, antennas, body_yaw, **kw):
        # the control loop plays it; record the frames it was given (and what it really commanded)
        self.streamed.extend((np.array(h), float(b)) for h, b in zip(heads, body_yaw))
        return self._m.play_timeline(t, heads, antennas, body_yaw, **kw)


def test_play_in_sim_streams_the_plan_then_returns_to_neutral(mini):
    spy = _Spy(mini)
    stop = threading.Event()
    pl = M.play(spy, "sway", speed=2.0, sound=False, stop=stop)
    assert not stop.is_set()  # the caller's Event is only read
    assert len(spy.streamed) >= 10
    lo, hi = pl.head[:, :3, 3].min(0) - 1e-6, pl.head[:, :3, 3].max(0) + 1e-6
    for head, by in spy.streamed:  # blends between neighbouring plan frames: inside the plan, safe
        assert np.all(head[:3, 3] >= lo) and np.all(head[:3, 3] <= hi)
        assert C.is_safe(head, by, Limits().min_gap_mm)
    assert np.allclose(mini.get_current_head_pose(), P(), atol=1e-6) and mini.get_current_body_yaw() == 0.0
    with pytest.raises(ValueError):
        M.play(mini, "sway", speed=0)


def test_stop_ends_a_move_quickly_and_holds(mini):
    stop = threading.Event()
    th = threading.Thread(target=M.play, args=(mini, "long1"), kwargs=dict(sound=False, stop=stop))
    th.start()
    time.sleep(1.5)  # past the 0.8 s glide in, into the 10 s move
    t0 = time.monotonic()
    stop.set()
    th.join(timeout=2)
    assert not th.is_alive() and time.monotonic() - t0 < 0.3
    held = mini.get_current_head_pose()
    time.sleep(0.2)
    assert np.allclose(mini.get_current_head_pose(), held)  # no glide back: it holds


# --- CLI ----------------------------------------------------------------------------------
def test_cli_lists_moves(capsys):
    from reachy.cli import main

    assert main(["moves"]) == 0
    out = capsys.readouterr().out
    assert "emotions (3):" in out and "dances (1):" in out
    assert "happy1" in out and "1.0 s" in out and "A cheerful little nod." in out
    assert main(["moves", "dances"]) == 0
    out = capsys.readouterr().out
    assert "sway" in out and "happy1" not in out


def test_cli_plays_in_sim(capsys):
    from reachy.cli import main

    assert main(["--sim", "play", "sway", "--speed", "3", "--no-sound"]) == 0
    assert "dances/sway" in capsys.readouterr().out
    assert main(["play", "--random", "dances", "--sim", "--no-sound", "--speed", "3"]) == 0
    assert "dances/sway" in capsys.readouterr().out
    assert main(["play", "--sim"]) == 2  # neither a name nor --random
    assert main(["play", "nope", "--sim"]) == 2
    assert main(["play", "sway", "--sim", "--speed", "0"]) == 2


# --- dashboard -------------------------------------------------------------------------
@pytest.fixture()
def client(mini, tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from reachy.dashboard import create_app

    monkeypatch.setenv("REACHY_HOME", str(tmp_path / "home"))
    app = create_app(mini, static_dir=tmp_path / "no-static", power_monitor=False)  # the old page
    with TestClient(app) as c:
        c.ctl = app.state.controller
        yield c


def test_dashboard_lists_moves(client):
    r = client.get("/api/moves").json()
    assert [m["name"] for m in r["emotions"]] == ["happy1", "long1", "wild1"]
    assert [m["name"] for m in r["dances"]] == ["sway"]
    m = r["emotions"][0]
    assert set(m) == {"name", "short", "description", "duration", "sound"} and m["duration"] == pytest.approx(1.0)
    page = client.get("/").text
    assert 'id="recorded"' in page and 'id="rec-search"' in page


def test_dashboard_plays_a_move(client):
    r = client.post("/api/moves/sway?speed=2&sound=false")
    assert r.status_code == 200 and r.json()["running"] == "move:sway"
    s = client.get("/api/status").json()
    assert s["busy"] is True and s["behaviour"] == "move:sway"
    assert client.post("/api/moves/happy1?sound=false").status_code == 409  # one at a time
    assert client.post("/api/behavior/nod").status_code == 409
    assert client.ctl.wait(timeout=10)
    assert client.get("/api/status").json()["last"] == {"name": "move:sway", "result": "done"}
    assert client.post("/api/moves/nope").status_code == 404
    assert client.post("/api/moves/sway?speed=50").status_code == 422


def test_dashboard_stop_cancels_a_move(client):
    assert client.post("/api/moves/long1?sound=false").status_code == 200
    time.sleep(1.5)
    t0 = time.monotonic()
    r = client.post("/api/stop")
    assert r.status_code == 200 and time.monotonic() - t0 < 0.5
    s = client.get("/api/status").json()
    assert s["busy"] is False and s["last"] == {"name": "move:long1", "result": "stopped"}
    held = r.json()["pose"]
    time.sleep(0.2)
    assert client.get("/api/status").json()["pose"] == held
    assert client.post("/api/moves/sway?sound=false&speed=3").status_code == 200  # free again
    assert client.ctl.wait(timeout=10)
