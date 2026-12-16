"""Check the exported option A scene: python src/check_sim_rods.py 105."""

import argparse

import numpy as np

from lib import stewart as S
from sim_run import HEAD_SERVOS, Sim, min_jerk


def check(rod_mm):
    sim = Sim()
    legs, head = S.option_a_geometry(rod_mm)
    np.testing.assert_allclose(sim.head_home * 1000, head.centre, atol=0.001)
    np.testing.assert_allclose(sim.head_rot_home, np.eye(3), atol=1e-5)
    for i, leg in enumerate(legs, 1):
        crank = sim.d.joint(f"passive_{i}").xanchor
        end = sim.d.site(f"closing_{i}_2").xpos if i < 6 else sim.d.joint("passive_7").xanchor
        np.testing.assert_allclose(end * 1000, leg.head_ball, atol=0.001)
        np.testing.assert_allclose(np.linalg.norm(end - crank) * 1000, rod_mm, atol=0.001)
    assert sim.loop_gap() < 1e-6

    # Drive the same IK and actuators as sim_run and check both ends of a small nod.
    start = np.zeros(6)
    for pitch in (5, 0):
        pose = np.array([0, 0, 0, 0, np.radians(pitch), 0])
        angles = S.ik(pose, sim.legs, sim.head_geometry)
        assert angles is not None
        sim.run(1.5, lambda t: dict(zip(HEAD_SERVOS, start + (angles - start) * min_jerk(t))))
        rotation = sim.d.site_xmat[sim.head].reshape(3, 3) @ sim.head_rot_home.T
        measured = np.degrees(np.arctan2(-rotation[2, 0], rotation[0, 0]))
        np.testing.assert_allclose(measured, pitch, atol=1.0)
        assert sim.loop_gap() < 1e-5
        start = angles
    print(f"{rod_mm:g} mm: all six rods, loop closures and pitch-and-return passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rod_mm", type=float, help="expected ball-to-ball length in mm")
    check(parser.parse_args().rod_mm)
