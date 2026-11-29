"""The dashboard's API against a simulated robot (never the real one)."""

from __future__ import annotations

import time

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from reachy import ReachyMini  # noqa: E402
from reachy.dashboard import create_app  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("REACHY_HOME", str(tmp_path / "home"))
    mini = ReachyMini(sim=True)
    # an empty static folder: this file tests the old one-page dashboard (tests/test_app_v2.py the app)
    app = create_app(mini, static_dir=tmp_path / "no-static", power_monitor=False)
    with TestClient(app) as c:
        c.ctl = app.state.controller
        yield c
    mini.close()


def test_page_is_self_contained(client):
    r = client.get("/")
    assert r.status_code == 200 and "Stop / hold" in r.text
    assert "http://" not in r.text and "https://" not in r.text  # no CDN


def test_limits_come_from_the_robot(client):
    L = client.ctl.mini.limits
    r = client.get("/api/limits").json()
    assert r["x"] == list(L.x) and r["yaw"] == list(L.yaw) and r["body_yaw"] == list(L.body_yaw)
    assert r["antenna_right"] == r["antenna_left"] == list(L.antenna)


def test_set_pose_streams_and_clamps(client):
    r = client.post("/api/pose", json={"z": 8, "pitch": 4, "yaw": 5, "body_yaw": 20, "antenna_right": 30})
    assert r.status_code == 200
    p = client.get("/api/status").json()["pose"]
    assert p["z"] == pytest.approx(8, abs=0.05) and p["pitch"] == pytest.approx(4, abs=0.05)
    assert p["yaw"] == pytest.approx(5, abs=0.05) and p["body_yaw"] == pytest.approx(20, abs=0.05)
    assert p["antenna_right"] == pytest.approx(30, abs=0.05)
    client.post("/api/pose", json={"pitch": 999})  # past the limit: clamped, and never into the body
    pitch = client.get("/api/status").json()["pose"]["pitch"]
    assert pitch <= client.ctl.mini.limits.pitch[1] + 0.05
    from reachy import collision as C
    m = client.ctl.mini
    assert C.real_gap(m.get_current_head_pose(), m.get_current_body_yaw()) >= m.limits.min_gap_mm - 0.5
    assert client.post("/api/pose", json={"z": "up"}).status_code == 422


def test_run_a_behaviour(client):
    r = client.post("/api/behavior/antennas_sad")
    assert r.status_code == 200 and r.json()["running"] == "antennas_sad"
    assert client.get("/api/status").json()["busy"] is True
    assert client.ctl.wait(timeout=5)
    s = client.get("/api/status").json()
    assert s["busy"] is False and s["last"] == {"name": "antennas_sad", "result": "done"}
    assert s["pose"]["antenna_right"] == pytest.approx(-45, abs=0.5)
    assert client.post("/api/behavior/nope").status_code == 404


def test_busy_rejects_moves_and_poses(client):
    assert client.post("/api/behavior/breathe").status_code == 200
    r = client.post("/api/behavior/nod")
    assert r.status_code == 409 and "breathe" in r.json()["detail"]
    assert client.post("/api/pose", json={"z": 3}).status_code == 409
    client.post("/api/stop")


def test_stop_cancels_and_holds(client):
    client.post("/api/behavior/breathe")  # 10 s long
    time.sleep(0.3)
    t0 = time.monotonic()
    r = client.post("/api/stop")
    assert r.status_code == 200 and time.monotonic() - t0 < 1.0
    s = client.get("/api/status").json()
    assert s["busy"] is False and s["last"]["result"] == "stopped"
    held = r.json()["pose"]
    time.sleep(0.2)
    assert client.get("/api/status").json()["pose"] == held  # frozen, nothing moves it on
    assert client.post("/api/pose", json={"z": 1}).status_code == 200  # free again


def test_status_shows_simulated_board(client):
    s = client.get("/api/status").json()
    assert s["simulated"] is True and s["port"] == "simulated" and s["connected"] is True
    assert len(s["pulses"]) == 9 and s["resets"] == 0


def test_say_box_follows_the_audio_module(client, monkeypatch):
    said = []

    def say(text, **kw):  # the app passes the settings' voice
        said.append(text)

    monkeypatch.setattr(type(client.ctl), "_audio", staticmethod(lambda: type("A", (), {"say": staticmethod(say)})))
    assert client.get("/api/info").json()["say"] is True
    assert client.post("/api/say", json={"text": "hello"}).status_code == 200
    for _ in range(50):
        if said:
            break
        time.sleep(0.01)
    assert said == ["hello"]
    monkeypatch.setattr(type(client.ctl), "_audio", staticmethod(lambda: None))
    assert client.get("/api/info").json()["say"] is False
    assert client.post("/api/say", json={"text": "hello"}).status_code == 501
