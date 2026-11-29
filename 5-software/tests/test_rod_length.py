"""The rod length is a calibration parameter: every pose follows it."""

import json

import numpy as np
import pytest

from reachy import collision as C
from reachy import kinematics as K
from reachy.calibration import Calibration


@pytest.fixture(autouse=True)
def restore_rods():
    before = K.ROD_MM
    yield
    K.set_rod_length(before)


@pytest.mark.parametrize("rod", [85.0, 98.0, 105.0, 112.0])
def test_ik_and_fk_close_for_any_rod_length(rod):
    K.set_rod_length(rod)
    assert np.allclose(K.RODS, rod, atol=0.01)
    pose = K.create_head_pose(z=5, pitch=8, yaw=10)
    r = K.ik(pose)
    assert r.ok
    assert np.allclose(np.linalg.norm(K.head_points_world(pose) - K.tips(r.joints), axis=1), K.RODS)
    assert np.allclose(K.fk(r.joints)[:3, 3], pose[:3, 3], atol=1e-3)


def test_pollen_rods_give_pollen_head_height_and_longer_rods_raise_it():
    K.set_rod_length(85.0)
    z85, gap85 = K.NEUTRAL_Z, C.model_gap(np.eye(4))
    assert z85 == pytest.approx(C.POLLEN_HEAD_Z, abs=0.01)
    K.set_rod_length(105.0)
    assert K.NEUTRAL_Z - z85 == pytest.approx(22.56, abs=0.05)  # the rods lean, so more than 20
    assert C.model_gap(np.eye(4)) > gap85  # the collision check sees the new height


def test_calibration_file_sets_the_rod_length(tmp_path):
    p = tmp_path / "calibration.json"
    p.write_text(json.dumps({"rod_mm": 97.5}))
    cal = Calibration.load(p)
    assert cal.rod_mm == 97.5 and K.ROD_MM == 97.5


def test_implausible_rod_length_is_refused():
    with pytest.raises(ValueError):
        K.set_rod_length(10)
