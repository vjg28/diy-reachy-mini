"""Quick moves and recorded moves started from sleep: they come alive first (simulated robot only).

The bug: from the sleep pose (antennas pointing down, +-160 deg) a head-only move like `nod`
played with the antennas still down, because it never commands them.
"""

from __future__ import annotations

import json
import threading
import time

import numpy as np
import pytest

from reachy import ReachyMini
from reachy import behaviors as B
from reachy import collision as C
from reachy.dashboard.controller import Controller
from reachy.kinematics import create_head_pose
from reachy.robot import TICK, Limits

SLEEP_DEG = np.degrees(B.SLEEP_ANTENNAS)


class _Recorder:
    """Samples the commanded pose every tick while a move runs."""

    def __init__(self, mini):
        self.mini, self.samples = mini, []
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        m = self.mini
        while not self._stop.is_set():
            self.samples.append((m.get_current_head_pose(), m.get_current_body_yaw(),
                                 np.degrees(m.get_present_antenna_joint_positions())))
            time.sleep(TICK / 2)

    def __enter__(self):
        self._t.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._t.join(timeout=1)

    def assert_safe(self):
        gap = Limits().min_gap_mm
        assert self.samples
        for head, by, _ in self.samples:
            assert C.is_safe(head, by, gap)

    def max_antenna_step(self) -> float:
        a = np.array([s[2] for s in self.samples])
        return float(np.max(np.abs(np.diff(a, axis=0)))) if len(a) > 1 else 0.0


@pytest.fixture()
def ctl():
    mini = ReachyMini(sim=True)
    c = Controller(mini)
    yield c
    c.close()
    mini.close()


def _fall_asleep(ctl):
    """Put the simulated robot straight into the sleep pose."""
    ctl.mini.set_target(head=create_head_pose(**B.SLEEP), antennas=B.SLEEP_ANTENNAS, body_yaw=0.0)
    time.sleep(2 * TICK)
    assert ctl.asleep and ctl.state(True) == "asleep"


def _run(ctl, name, fn, timeout=20.0):
    with _Recorder(ctl.mini) as rec:
        ctl.run_fn(name, fn)
        assert ctl.wait(timeout)
    assert ctl.last_result == {"name": name, "result": "done"}
    rec.assert_safe()
    return rec


QUICK = {
    "nod": dict(times=1), "shake": dict(times=1), "tilt": dict(hold=0.1), "look_around": dict(amp_deg=15),
    "antennas_happy": dict(times=1), "breathe": dict(seconds=0.4), "dance": dict(beats=2, bpm=200),
}


@pytest.mark.parametrize("name", list(QUICK))
def test_quick_move_from_sleep_comes_alive(ctl, name):
    _fall_asleep(ctl)
    rec = _run(ctl, name, lambda m: B.BEHAVIORS[name](m, **QUICK[name]))
    ant = np.degrees(ctl.mini.get_present_antenna_joint_positions())
    assert np.all(np.abs(ant) < 1.0), ant  # up, not left pointing down
    assert not ctl.asleep and ctl.state(True) == "awake"
    assert rec.max_antenna_step() < 15.0  # the antennas rose smoothly, no jump
    # no sample after the start kept the sleep antennas: they left them within the come-alive glide
    downs = [i for i, s in enumerate(rec.samples) if np.max(np.abs(s[2])) > 150]
    assert not downs or downs[-1] < len(rec.samples) // 2


def test_dashboard_run_from_sleep_uses_the_same_path(ctl):
    _fall_asleep(ctl)
    with _Recorder(ctl.mini) as rec:
        ctl.run("nod")
        assert ctl.wait(10)
    rec.assert_safe()
    assert np.allclose(ctl.mini.get_present_antenna_joint_positions(), 0.0, atol=1e-3)
    assert ctl.state(True) == "awake"


def test_awake_move_keeps_awake_antennas(ctl):
    """Awake, a head-only move does not reset the antennas (antennas_sad then nod stays drooped)."""
    _run(ctl, "antennas_sad", B.antennas_sad)
    _run(ctl, "nod", lambda m: B.nod(m, times=1))
    assert np.allclose(np.degrees(ctl.mini.get_present_antenna_joint_positions()), [-45, 45], atol=0.5)


def test_antennas_sad_from_sleep_droops_only_45(ctl):
    _fall_asleep(ctl)
    _run(ctl, "antennas_sad", B.antennas_sad)
    assert np.allclose(np.degrees(ctl.mini.get_present_antenna_joint_positions()), [-45, 45], atol=0.5)
    assert ctl.state(True) == "awake"


def test_goto_sleep_still_points_the_antennas_down(ctl):
    _run(ctl, "nod", lambda m: B.nod(m, times=1))
    _run(ctl, "goto_sleep", B.goto_sleep)
    assert np.allclose(np.degrees(ctl.mini.get_present_antenna_joint_positions()), SLEEP_DEG, atol=0.5)
    assert ctl.asleep and ctl.state(True) == "asleep"


# --- recorded moves -------------------------------------------------------------------------
@pytest.fixture()
def tiny_library(tmp_path, monkeypatch):
    from reachy import moves as M

    d = tmp_path / M.LIBRARIES["dances"].split("/")[1]
    d.mkdir(parents=True)
    (tmp_path / M.LIBRARIES["emotions"].split("/")[1]).mkdir()
    n, dt = 16, 0.05
    data = []
    for i in range(n):
        s = np.sin(2 * np.pi * i / (n - 1))
        head = create_head_pose(roll=8 * s, mm=False)
        data.append({"head": head.tolist(), "antennas": [0.3 * s, -0.3 * s], "body_yaw": 0.0,
                     "check_collision": False})
    (d / "wiggle.json").write_text(json.dumps({
        "description": "A short wiggle.", "time": [10.0 + i * dt for i in range(n)], "set_target_data": data}))
    monkeypatch.setenv("REACHY_DATA", str(tmp_path))
    return tmp_path


def test_recorded_move_from_sleep_does_not_jump(ctl, tiny_library):
    _fall_asleep(ctl)
    with _Recorder(ctl.mini) as rec:
        ctl.play_move("wiggle", sound=False)
        assert ctl.wait(20)
    assert ctl.last_result == {"name": "move:wiggle", "result": "done"}
    rec.assert_safe()
    first = rec.samples[0][2]
    assert np.allclose(first, SLEEP_DEG, atol=1.0)  # it did start asleep
    assert rec.max_antenna_step() < 15.0  # the antennas came up smoothly, frame by frame
    assert np.allclose(ctl.mini.get_present_antenna_joint_positions(), 0.0, atol=1e-3)
    assert ctl.state(True) == "awake"
