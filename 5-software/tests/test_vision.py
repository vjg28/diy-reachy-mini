"""Vision tests: no camera, no robot. Synthetic frames and a fake detector."""

from __future__ import annotations

import math

import numpy as np
import pytest

from reachy import collision
from reachy.vision import (CAMERA_LENS_MM, Command, Face, LookController, TrackConfig, face_distance_mm,
                           focal_px, fov_deg, head_pose, look_angles, opencv_index_for, pixel_to_angles, track,
                           upright)

W, H = 1080, 1920  # an upright frame from the 1920x1080 camera mounted a quarter turn off


# --- orientation ----------------------------------------------------------------------------
def test_upright_undoes_a_clockwise_mount():
    # A scene with a red mark at world top-left and a blue one at world top-right.
    scene = np.zeros((4, 6, 3), np.uint8)
    scene[0, 0] = (0, 0, 255)
    scene[0, -1] = (255, 0, 0)
    rotated = np.rot90(scene, -1)  # the camera sees it rotated 90 deg clockwise ...
    raw = rotated[::-1, :]  # ... and mirrored by the sensor (found on the robot)
    assert raw.shape == (6, 4, 3)
    out = upright(raw)
    assert out.shape == scene.shape and np.array_equal(out, scene)  # world-left back on image-left
    assert out.flags["C_CONTIGUOUS"]
    assert np.array_equal(upright(rotated, mirror=False), scene)  # rotation alone, unmirrored sensor


def test_upright_zero_rotation_is_identity():
    f = np.arange(24, dtype=np.uint8).reshape(2, 4, 3)
    assert np.array_equal(upright(f, 0, mirror=False), f)  # no rotation, no mirror: unchanged


def test_camera_index_follows_unique_id_order():
    cams = [("MacBook Pro Camera", "6C707041-05AC"), ("AK-Camera", "0x11100002bcf1258"), ("iPhone Camera", "82A0")]
    assert opencv_index_for("AK-Camera", cams) == 0
    assert opencv_index_for("MacBook Pro Camera", cams) == 1
    assert opencv_index_for("Nope", cams) is None


# --- pixel -> angle -------------------------------------------------------------------------
def test_centre_is_zero():
    assert pixel_to_angles(W / 2, H / 2, W, H) == pytest.approx((0.0, 0.0))


def test_signs():
    yaw, _ = pixel_to_angles(W * 0.9, H / 2, W, H)
    assert yaw < 0  # face on the image's right -> turn RIGHT -> negative yaw
    yaw, _ = pixel_to_angles(W * 0.1, H / 2, W, H)
    assert yaw > 0
    _, pitch = pixel_to_angles(W / 2, H * 0.9, W, H)
    assert pitch > 0  # face low in the image -> nose DOWN
    _, pitch = pixel_to_angles(W / 2, H * 0.1, W, H)
    assert pitch < 0


def test_fov_from_the_92_deg_diagonal():
    t = math.tan(math.radians(46))
    h_expected = 2 * math.degrees(math.atan(t * 9 / math.sqrt(337)))
    v_expected = 2 * math.degrees(math.atan(t * 16 / math.sqrt(337)))
    hfov, vfov = fov_deg(W, H, 92)
    assert hfov == pytest.approx(h_expected) and hfov == pytest.approx(53.8, abs=0.1)  # upright: portrait
    assert vfov == pytest.approx(v_expected) and vfov == pytest.approx(84.1, abs=0.1)
    assert fov_deg(H, W, 92) == pytest.approx((vfov, hfov))  # the raw landscape frame: swapped
    # the frame's edges are half the FOV away from its centre
    assert pixel_to_angles(W, H / 2, W, H)[0] == pytest.approx(-hfov / 2)
    assert pixel_to_angles(W / 2, 0, W, H)[1] == pytest.approx(-vfov / 2)
    # and the corner is half the diagonal
    yaw, pitch = pixel_to_angles(W, H, W, H)
    f = focal_px(W, H)
    assert math.degrees(math.atan(math.hypot(W / 2, H / 2) / f)) == pytest.approx(46.0)


def test_parallax_of_the_right_eye_camera():
    # A face centred in the right-eye camera, 0.8 m away, is 32.5 mm to the robot's right of
    # its centre line: the robot must turn RIGHT ~2.3 deg to face it.
    yaw, pitch = look_angles(W / 2, H / 2, W, H, 800.0)
    assert CAMERA_LENS_MM[1] < 0
    assert yaw == pytest.approx(-math.degrees(math.atan(32.5 / 800)), abs=0.01)
    assert yaw == pytest.approx(-2.3, abs=0.1)
    assert pitch == pytest.approx(0.0, abs=1e-9)  # the lens is at the aim point's height
    assert abs(look_angles(W / 2, H / 2, W, H, 3000.0)[0]) < 0.7  # it fades with distance
    no_offset = look_angles(W * 0.8, H * 0.3, W, H, 800.0, camera_mm=(35.0, 0.0, 52.5))
    assert no_offset == pytest.approx(pixel_to_angles(W * 0.8, H * 0.3, W, H))


def test_face_distance_from_its_size():
    f = focal_px(W, H)
    assert face_distance_mm(f * 150 / 800, W, H) == pytest.approx(800.0)
    assert face_distance_mm(None, W, H) == 800.0  # unknown -> the default
    assert face_distance_mm(5000, W, H) == 250.0  # clamped


# --- controller -----------------------------------------------------------------------------
def run(ctl, center, seconds, t0=0.0, fps=30):
    t = t0
    cmd = None
    for _ in range(int(seconds * fps)):
        t += 1 / fps
        cmd = ctl.update(center, (H, W), t)
    return cmd, t


def test_deadband_holds_still():
    ctl = LookController(TrackConfig(deadband_deg=2.0, camera_mm=(35.0, 0.0, 52.5)))
    near = (W / 2 + 15, H / 2 - 15)  # well under 2 deg
    assert max(map(abs, pixel_to_angles(*near, W, H))) < 2
    cmd, _ = run(ctl, near, 2.0)
    assert cmd.gaze_yaw == 0.0 and cmd.pitch == 0.0


def test_a_centred_face_still_turns_the_head_onto_it():
    # the camera is in the right eye: a face dead ahead of it is right of the face's centre line
    ctl = LookController(TrackConfig(deadband_deg=1.0))
    cmd, _ = run(ctl, (W / 2, H / 2), 2.0)
    assert cmd.gaze_yaw < -1.0


def test_follows_a_face_on_the_right_by_turning_right():
    ctl = LookController()
    cmd, _ = run(ctl, (W * 0.85, H / 2), 1.0)
    assert cmd.body_yaw < 0 and cmd.head_extra <= 0
    assert abs(cmd.head_extra) <= 6.0


def test_rate_limit():
    cfg = TrackConfig(max_rate_deg_s=60.0, smoothing_s=0.0)
    ctl = LookController(cfg)
    prev = ctl.update((W, H), (H, W), 0.0)
    t = 0.0
    for _ in range(60):  # the face stays at the corner, so the target keeps running away
        t += 1 / 30
        cmd = ctl.update((W, H), (H, W), t)
        assert abs(cmd.gaze_yaw - prev.gaze_yaw) <= 60 / 30 + 1e-9
        assert abs(cmd.pitch - prev.pitch) <= 60 / 30 + 1e-9
        prev = cmd
    assert prev.pitch == pytest.approx(10.0)  # pinned at the down limit


def test_low_pass_is_smoother_than_the_target():
    ctl = LookController(TrackConfig(smoothing_s=0.5, max_rate_deg_s=1000))
    ctl.update((W * 0.9, H / 2), (H, W), 0.0)
    cmd = ctl.update((W * 0.9, H / 2), (H, W), 1 / 30)
    jump = -look_angles(W * 0.9, H / 2, W, H)[0]
    assert 0 < -cmd.gaze_yaw < 0.1 * jump


def test_clamps():
    ctl = LookController()
    for center in [(W, H / 2), (0, H / 2), (W / 2, 0), (W / 2, H)]:
        ctl = LookController()
        cmd, _ = run(ctl, center, 6.0)
        assert -45 <= cmd.body_yaw <= 45
        assert -6 <= cmd.head_extra <= 6
        assert -15 <= cmd.pitch <= 10
    left, _ = run(LookController(), (0, H / 2), 6.0)
    assert left.body_yaw == pytest.approx(45.0, abs=0.01)
    up, _ = run(LookController(), (W / 2, 0), 6.0)
    assert up.pitch == pytest.approx(-15.0, abs=0.01)


def test_lost_face_glides_home_after_two_seconds():
    ctl = LookController()
    cmd, t = run(ctl, (W * 0.9, H * 0.8), 1.5)
    held = cmd
    assert held.gaze_yaw < -5 and held.pitch > 2
    cmd, t = run(ctl, None, 1.9, t)  # under 2 s: hold
    assert cmd.gaze_yaw == pytest.approx(held.gaze_yaw, abs=1.5)
    assert not ctl.lost
    cmd, t = run(ctl, None, 0.2, t)
    assert ctl.lost
    gliding = cmd
    assert abs(gliding.gaze_yaw) < abs(held.gaze_yaw)  # moving, but not jumping
    assert abs(gliding.gaze_yaw) > 1
    cmd, t = run(ctl, None, 5.0, t)
    assert cmd.gaze_yaw == 0.0 and cmd.pitch == 0.0 and cmd.body_yaw == 0.0


# --- safety ---------------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def _calibrated_offset(monkeypatch):
    """The robot runs with the calibrated clearance offset (robot.py sets it); so do these."""
    from reachy.calibration import Calibration
    monkeypatch.setattr(collision, "OFFSET_MM", Calibration.load().clearance_offset_mm)


@pytest.mark.parametrize("gaze", [-51.0, -30.0, -10.0, 0.0, 10.0, 30.0, 51.0])
@pytest.mark.parametrize("pitch", [-15.0, -8.0, 0.0, 4.0, 8.0, 10.0])
def test_every_reachable_pose_is_safe(gaze, pitch):
    cfg = TrackConfig()
    ctl = LookController(cfg)
    b, extra = ctl.split(gaze)
    z = cfg.lift_mm_per_down_deg * max(pitch, 0)
    for e in {extra, -6.0, 6.0}:  # whatever the head's lead, within its +-6 deg
        cmd = Command(b, e, pitch, z)
        assert collision.is_safe(head_pose(cmd), math.radians(cmd.body_yaw)), cmd
        assert collision.real_gap(head_pose(cmd), math.radians(cmd.body_yaw)) >= 4.0, cmd  # 1 mm to spare


class FakeMini:
    def __init__(self):
        self.calls = []

    def goto_target(self, **kw):
        self.calls.append(("goto", kw))

    def set_target(self, **kw):
        self.calls.append(("set", kw))


class FakeCamera:
    """A face that sweeps across the frame, then vanishes."""

    def __init__(self, n=120):
        self.i, self.n = 0, n

    def read(self):
        self.i += 1
        return np.zeros((H, W, 3), np.uint8)


class FakeDetector:
    def __init__(self, cam):
        self.cam = cam

    def detect(self, frame):
        i = self.cam.i
        if i > 150:
            return []
        u = W * (0.05 + 0.9 * (i % 50) / 50)
        v = H * (0.1 + 0.8 * ((i * 7) % 50) / 50)
        return [Face(u - 50, v - 50, 100, 100), Face(0, 0, 10, 10)]


def test_track_loop_commands_are_all_safe():
    mini, cam = FakeMini(), FakeCamera()
    clock = iter(np.arange(0, 100, 1 / 30))
    stats = track(mini, cam, FakeDetector(cam), max_frames=300, clock=lambda: next(clock), keep_commands=True)
    assert stats.frames == 300 and stats.with_face == 150
    sets = [kw for k, kw in mini.calls if k == "set"]
    assert len(sets) == 300
    assert mini.calls[0][0] == "goto" and mini.calls[-1][0] == "goto"  # starts and ends at P()
    for kw in sets:
        assert collision.is_safe(kw["head"], kw["body_yaw"])
        assert abs(math.degrees(kw["body_yaw"])) <= 45
    assert any(abs(c.body_yaw) > 5 for c in stats.commands)  # it did move
    assert stats.commands[-1].gaze_yaw == 0.0  # and came home after losing the face


def test_track_with_the_sim_robot():
    from reachy import ReachyMini

    cam = FakeCamera()
    clock = iter(np.arange(0, 100, 1 / 30))
    with ReachyMini(sim=True) as mini:
        track(mini, cam, FakeDetector(cam), max_frames=40, clock=lambda: next(clock))
        assert collision.is_safe(mini.get_current_head_pose(), mini.get_current_body_yaw())
