import numpy as np
import pytest

from reachy import ReachyMini, create_head_pose as P
from reachy import kinematics as K
from reachy.calibration import Calibration


def test_neutral_is_all_arms_level():
    r = K.ik(np.eye(4))
    assert r.ok and np.allclose(r.joints, 0, atol=1e-9)


def test_neutral_height_with_105_rods():
    assert K.NEUTRAL_Z == pytest.approx(172.13, abs=0.01)


@pytest.mark.parametrize("pose", [P(z=10), P(pitch=15), P(roll=-12), P(yaw=25), P(x=5, y=-4, z=-8, pitch=8, roll=5, yaw=-10)])
@pytest.mark.parametrize("body_yaw", [0.0, 0.4])
def test_fk_inverts_ik(pose, body_yaw):
    r = K.ik(pose, body_yaw)
    assert r.ok
    assert np.allclose(K.fk(r.joints, body_yaw), pose, atol=1e-6)


def test_rods_keep_their_length():
    r = K.ik(P(pitch=10, z=5))
    pts = K.head_points_world(P(pitch=10, z=5))
    assert np.allclose(np.linalg.norm(pts - K.tips(r.joints), axis=1), K.RODS)


def test_pitch_down_lowers_front_arms():
    # +pitch = nose down (checked on the robot): the front arms (1, 6) drop.
    q = K.ik(P(pitch=10)).joints
    tip_z = K.tips(q)[:, 2]
    assert tip_z[0] < K.TIPS0[0, 2] and tip_z[5] < K.TIPS0[5, 2]


def test_body_yaw_with_head_following_keeps_arms_level():
    assert np.allclose(K.ik(P(yaw=30), np.radians(30)).joints, 0, atol=1e-9)


def test_unreachable_is_reported():
    assert not K.ik(P(z=80)).ok


def test_pulses_round_trip(tmp_path):
    cal = Calibration.load(tmp_path / "none.json")
    cal.home_us = [1598, 1450, 1523, 1525, 1560, 1492]
    cal.lower_sign = [1, -1, 1, -1, 1, -1]
    q = np.radians([5, -3, 2, 7, -6, 1])
    us = cal.pulses(q, np.radians(10), np.radians([20, -20]))
    q2, yaw, ant = cal.angles(us)
    assert np.allclose(q2, q, atol=np.radians(0.1)) and abs(yaw - np.radians(10)) < 0.01


def test_level_pulses_are_calibrated_home():
    cal = Calibration.load()
    assert cal.pulses(np.zeros(6), 0, [0, 0])[:6] == cal.home_us


def test_raising_tip_follows_the_bench_sign(tmp_path):
    # bench rule: to raise GP n's tip by u us, send home - sign*u
    cal = Calibration.load()
    q = np.zeros(6); q[5] = np.radians(5) * K.np.sign(K.ARM_W[5, 2])  # stewart_6 = GP0 tip up 5 deg
    us = cal.pulses(q, 0, [0, 0])
    assert us[0] == round(cal.home_us[0] - cal.lower_sign[0] * 5 * cal.us_per_deg)


def test_sim_robot_moves_smoothly():
    with ReachyMini(sim=True) as m:
        m.goto_target(head=P(pitch=5), duration=0.3)
        assert np.allclose(m.get_current_head_pose(), P(pitch=5), atol=1e-6)
        m.goto_target(head=P(pitch=80), duration=0.1)  # clamped to the limit
        roll, pitch, yaw = np.degrees(K.matrix_to_rpy(m.get_current_head_pose()[:3, :3]))
        assert pitch == pytest.approx(m.limits.pitch[1])


def test_head_never_sinks_into_the_body():
    from reachy import collision as C
    with ReachyMini(sim=True) as m:
        for pose, yaw in ((P(z=-15, pitch=20), 0.0), (P(roll=25, z=-20), 0.0), (P(yaw=40), 0.0), (P(z=-20), 0.5)):
            m.goto_target(head=pose, body_yaw=yaw, duration=0.05)
            assert C.real_gap(m.get_current_head_pose(), m.get_current_body_yaw()) >= m.limits.min_gap_mm - 0.5


def test_known_touch_poses_are_unsafe():
    from reachy import collision as C
    # observed on the robot with the ORIGINAL home pulses, where the allowance was 17 mm
    assert not C.is_safe(P(z=-15, pitch=20), offset_mm=17.0)  # nearly touched
    assert not C.is_safe(P(z=-6, pitch=10), offset_mm=17.0)  # touched
    assert C.is_safe(P(), offset_mm=17.0)


def test_head_trim_is_compensated(tmp_path):
    import json
    p = tmp_path / "cal.json"
    p.write_text(json.dumps({"head_trim": {"z": -5.0, "yaw": -5.0}, "clearance_offset_mm": 17.0}))
    cal = Calibration.load(p)
    with ReachyMini(sim=True, calibration=cal) as m:
        m.goto_target(head=P(z=10), duration=0.05)
        joints, _ = m.get_current_joint_positions()
        # the real head (trim @ fk(joints)) lands where it was asked
        real = cal.trim_matrix() @ K.fk(np.array(joints))
        assert np.allclose(real, P(z=10), atol=1e-6)
