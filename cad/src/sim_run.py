"""Checks option A's MuJoCo model (sim_a.py), drives it as the HobbyBackend will, and renders it.

    uv run --no-project --with mujoco --with numpy --with pillow python src/sim_run.py [--no-render]

Plain MuJoCo and numpy, no CAD kernel: the head poses go through lib/stewart.py's inverse
kinematics, as the backend's would, and each actuator gets its crank angle as a target.

1. Home: every servo holding 0 for 2 s. The rods' loops must stay closed, the head must stay put.
2. Head poses: the everyday workspace's corners (+-15 deg roll/pitch, +-30 yaw, +-5 mm),
   each reached in 1 s on a minimum-jerk ramp. Reports how far the head lands from the pose
   asked for and how hard the servos push (share of the MG90S's stall at 5 V).
3. The body's turn: 90 degrees as a step (what the backend must never send), and on a
   0.75 s minimum-jerk ramp (its limit).
4. Renders into tmp/sim/: a studio view, the same without the shells, and the eye camera.
"""

import sys
from pathlib import Path

import mujoco
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import stewart as S  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT / "MJCF" / "scene_a.xml"
RENDERS = ROOT / "tmp" / "sim"
EVERYDAY = (5.0, (-5.0, 10.0), 15.0, 30.0)  # mm, mm, deg, deg: as torque_report's
HEAD_SERVOS = [f"stewart_{i}" for i in range(1, 7)]


def min_jerk(s):
    s = np.clip(s, 0.0, 1.0)
    return 10 * s**3 - 15 * s**4 + 6 * s**5


class Sim:
    def __init__(self):
        self.m = mujoco.MjModel.from_xml_path(str(SCENE))
        self.d = mujoco.MjData(self.m)
        self.act = {self.m.actuator(i).name: i for i in range(self.m.nu)}
        self.stall = self.m.actuator_forcerange[:, 1].copy()
        self.head = self.m.site("head").id
        mujoco.mj_forward(self.m, self.d)
        self.head_home = self.d.site_xpos[self.head].copy()
        # Read the exported model so editing calibration later cannot change its IK.
        self.rod_mm = 1000 * np.linalg.norm(self.m.body("xl_330").pos)
        self.legs, self.head_geometry = S.option_a_geometry(self.rod_mm)
        self.head_rot_home = self.d.site_xmat[self.head].reshape(3, 3).copy()
        self.pairs = [(self.m.site(f"closing_{i}_1").id, self.m.site(f"closing_{i}_2").id) for i in range(1, 6)]

    def loop_gap(self):
        return max(np.linalg.norm(self.d.site_xpos[a] - self.d.site_xpos[b]) for a, b in self.pairs)

    def run(self, seconds, targets):
        """Step `seconds`, with targets(t) -> {actuator: angle}; returns the peak |force|/stall per actuator."""
        peak = np.zeros(self.m.nu)
        t0 = self.d.time
        while self.d.time - t0 < seconds:
            for name, value in targets(self.d.time - t0).items():
                self.d.ctrl[self.act[name]] = value
            mujoco.mj_step(self.m, self.d)
            peak = np.maximum(peak, np.abs(self.d.actuator_force) / self.stall)
        return peak


def head_poses(xy, z, rp, yaw):
    d = np.radians
    for pose in [(0, 0, z[1], 0, 0, 0), (0, 0, z[0], 0, 0, 0), (xy, 0, 0, 0, 0, 0), (0, -xy, 0, 0, 0, 0),
                 (0, 0, 0, d(rp), 0, 0), (0, 0, 0, -d(rp), 0, 0), (0, 0, 0, 0, d(rp), 0), (0, 0, 0, 0, -d(rp), 0),
                 (0, 0, 0, 0, 0, d(yaw)), (0, 0, 0, 0, 0, -d(yaw)), (0, 0, 5, d(rp), d(rp), d(yaw))]:
        yield np.array(pose, float)


def main(render=True):
    sim = Sim()
    m, d = sim.m, sim.d
    print(f"{SCENE.name}: {m.nbody} bodies, {m.njnt} joints, {m.nu} actuators, {m.neq} loop closures")
    print(f"  MG90S: stall {sim.stall[0]:.3f} N.m, kp {m.actuator_gainprm[0, 0]:.3f}, kv {-m.actuator_biasprm[0, 2]:.4f}")

    # 1. home
    home = sim.run(2.0, lambda t: {})
    drift = np.linalg.norm(d.site_xpos[sim.head] - sim.head_home) * 1000
    print(f"home, 2 s: head moved {drift:.2f} mm, loops open by {sim.loop_gap() * 1000:.3f} mm at most; "
          f"head servos hold {100 * home[[sim.act[n] for n in HEAD_SERVOS]].max():.0f}% of stall at most")

    # 2. head poses through the IK
    legs, head = sim.legs, sim.head_geometry
    print(f"rod length: {sim.rod_mm:g} mm")
    centre = head.centre
    print("head poses (x, y, z mm, roll, pitch, yaw deg), 1 s ramp + 0.5 s hold:")
    for pose in head_poses(*EVERYDAY):
        angles = S.ik(pose, legs, head)
        label = f"  {np.round(pose[:3], 1).tolist()} {np.round(np.degrees(pose[3:]), 0).tolist()}"
        if angles is None:
            print(label, "unreachable")
            continue
        start = np.array([d.ctrl[sim.act[n]] for n in HEAD_SERVOS])
        peak = sim.run(1.5, lambda t: dict(zip(HEAD_SERVOS, start + (angles - start) * min_jerk(t / 1.0))))
        want = S.place(sim.head_home * 1000, pose, centre) / 1000
        err = np.linalg.norm(d.site_xpos[sim.head] - want) * 1000
        r_want = S.rotation(*pose[3:]) @ sim.head_rot_home
        r_err = np.degrees(np.arccos(np.clip((np.trace(r_want.T @ d.site_xmat[sim.head].reshape(3, 3)) - 1) / 2, -1, 1)))
        track = np.degrees(np.abs(np.array([d.qpos[m.jnt_qposadr[m.actuator_trnid[sim.act[n], 0]]] for n in HEAD_SERVOS]) - angles)).max()
        print(f"{label}: head off by {err:.2f} mm, {r_err:.2f} deg; servos {track:.1f} deg behind; peak "
              f"{100 * peak[[sim.act[n] for n in HEAD_SERVOS]].max():.0f}% of stall")
    sim.run(1.5, lambda t: dict(zip(HEAD_SERVOS, [0.0] * 6)))

    # 3. the body's turn
    yaw = sim.act["yaw_body"]
    qadr = m.jnt_qposadr[m.joint("yaw_body").id]
    for label, profile in (("step", lambda t: {"yaw_body": np.pi / 2}),
                           ("0.75 s ramp", lambda t: {"yaw_body": np.pi / 2 * min_jerk(t / 0.75)})):
        sim.run(1.5, lambda t: {"yaw_body": 0.0})
        t_reach, t0, peak = None, d.time, 0.0
        while d.time - t0 < 1.5:
            for k, v in profile(d.time - t0).items():
                d.ctrl[yaw] = v
            mujoco.mj_step(m, d)
            peak = max(peak, abs(d.actuator_force[yaw]) / sim.stall[yaw])
            if t_reach is None and abs(d.qpos[qadr] - np.pi / 2) < np.radians(2):
                t_reach = d.time - t0
        print(f"body turn 90 deg, {label}: within 2 deg after {t_reach if t_reach is None else round(t_reach, 2)} s, "
              f"peak {100 * peak:.0f}% of stall")
    sim.run(1.5, lambda t: {"yaw_body": 0.0})

    if render:
        RENDERS.mkdir(parents=True, exist_ok=True)
        from PIL import Image

        sim.run(1.0, lambda t: dict(zip(HEAD_SERVOS, S.ik(np.array([0, 0, 5, 0, np.radians(10), np.radians(20)]), legs, head))))
        m.vis.global_.offwidth, m.vis.global_.offheight = 960, 720
        inside = mujoco.MjvOption()
        inside.geomgroup[4] = 0  # the shells (sim_a.SHELLS)
        with mujoco.Renderer(m, 720, 960) as r:
            for cam, name, opt in (("studio_close", "studio.png", None), ("studio_close", "inside.png", inside), ("eye_camera", "eye_camera.png", None)):
                r.update_scene(d, camera=cam, scene_option=opt)
                Image.fromarray(r.render()).save(RENDERS / name)
                print("rendered", RENDERS / name)


if __name__ == "__main__":
    main(render="--no-render" not in sys.argv)
