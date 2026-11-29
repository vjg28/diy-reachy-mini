"""A MuJoCo scene of the hobby Reachy Mini, built from the repo's own model (media/robot_a.glb)
for any rod length, and posed by the repo's own kinematics.

The robot is split the way it moves:
- the body (foot, deck, servos, shells): fixed;
- six crank arms, each turning about its servo shaft (kinematics.CENTRES / AXES);
- six rods, each a rigid body from its arm's ball to the head's ball; the threaded shaft is
  stretched to the scene's rod length, the ball ends keep their size;
- the head (shells, eyes, camera, antennas), placed at the pose the kinematics gives.

Every moving part is a mocap body: this is kinematic playback (the pose comes from IK/FK, not
from integrating physics), rendered with MuJoCo's renderer. The physics model of option A
(servo torque, droop) is `cad/src/sim_a.py`; see docs/SIMULATION.md.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

import common as M
from common import K

CACHE = M.ROOT / "tmp" / "sim_study" / "meshes"
HEAD_PREFIXES = ("antennas/", "camera/")
HEAD_POLLEN = ("pollen_antenna", "pollen_m12", "pollen_lens_cap", "pollen_glasses", "pollen_head_", "pollen_neck_reference")
TRANSLUCENT = {"pollen_body_top": 0.22, "pollen_body_down": 0.22, "pollen_head_front": 0.30, "pollen_head_back": 0.30}
ARM_RGBA = (0.09, 0.47, 0.35, 1.0)  # the robot's green
ROD_RGBA = (0.89, 0.41, 0.24, 1.0)  # antenna orange, so the rods stand out
GHOST_RGBA = (0.15, 0.49, 0.88, 0.28)


def _group(node: str) -> tuple[str, int]:
    """('head' | 'arm' | 'rod' | 'body', leg index or -1)."""
    leaf = node.split("/")[-1]
    if node.startswith("head_drive/crank_arm_"):
        return "arm", int(leaf.rsplit("_", 1)[1]) - 1
    if node.startswith("head_drive/tie_rod_"):
        return "rod", int(node.split("/")[1].rsplit("_", 1)[1]) - 1
    if node.startswith(HEAD_PREFIXES) or leaf.startswith(HEAD_POLLEN):
        return "head", -1
    return "body", -1


def _quat(r: np.ndarray) -> np.ndarray:
    """Rotation matrix -> MuJoCo quaternion (w, x, y, z)."""
    import mujoco

    q = np.zeros(4)
    mujoco.mju_mat2Quat(q, np.asarray(r, float).ravel())
    return q


def _axis_angle(axis: np.ndarray, a: float) -> np.ndarray:
    axis = axis / np.linalg.norm(axis)
    k = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    return np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * k @ k


def _align(u0: np.ndarray, u: np.ndarray) -> np.ndarray:
    """The smallest rotation taking unit u0 to unit u."""
    v, c = np.cross(u0, u), float(u0 @ u)
    if np.linalg.norm(v) < 1e-12:
        return np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


def _rgba(m, leaf: str) -> tuple:
    c = np.asarray(m.visual.material.baseColorFactor, float) / 255.0
    c[3] = TRANSLUCENT.get(leaf, 1.0 if c[3] > 0.5 else c[3])
    return tuple(np.round(c, 3))


def build_xml(rod_mm: float, ghost: bool = False, width: int = 960, height: int = 1080) -> str:
    """MJCF text for the robot with `rod_mm` rods (meshes cached under tmp/sim_study)."""
    import trimesh

    CACHE.mkdir(parents=True, exist_ok=True)
    parts = M.glb_parts()
    z85 = K.neutral_head_z(M.POLLEN_ROD)
    head_home = np.array([0.0, 0.0, z85])
    hp0 = K.HEAD_POINTS + head_home  # head balls in the GLB (85 mm rods)
    with M.rod(rod_mm):
        rods = K.RODS.copy()

    root = ET.Element("mujoco", {"model": f"reachy_mini_hobby_{rod_mm:g}mm"})
    ET.SubElement(root, "compiler", {"inertiafromgeom": "false", "angle": "radian"})
    vis = ET.SubElement(root, "visual")
    ET.SubElement(vis, "global", {"offwidth": str(width), "offheight": str(height), "fovy": "30"})
    ET.SubElement(vis, "quality", {"shadowsize": "4096", "offsamples": "8"})
    ET.SubElement(vis, "headlight", {"ambient": "0.45 0.45 0.45", "diffuse": "0.45 0.45 0.45", "specular": "0.05 0.05 0.05"})
    ET.SubElement(vis, "rgba", {"haze": "0.97 0.97 0.97 1"})
    asset = ET.SubElement(root, "asset")
    ET.SubElement(asset, "texture", {"name": "sky", "type": "skybox", "builtin": "gradient", "rgb1": "1 1 1",
                                     "rgb2": "0.93 0.945 0.94", "width": "512", "height": "512"})
    ET.SubElement(asset, "texture", {"name": "floor", "type": "2d", "builtin": "checker", "rgb1": "0.95 0.96 0.955",
                                     "rgb2": "0.925 0.94 0.935", "width": "512", "height": "512"})
    ET.SubElement(asset, "material", {"name": "floor", "texture": "floor", "texrepeat": "300 300", "reflectance": "0.0"})
    world = ET.SubElement(root, "worldbody")
    ET.SubElement(world, "light", {"directional": "true", "pos": "0.4 -0.5 1.2", "dir": "-0.3 0.4 -1", "diffuse": "0.5 0.5 0.5", "castshadow": "true"})
    ET.SubElement(world, "light", {"directional": "true", "pos": "-0.6 0.4 0.8", "dir": "0.6 -0.4 -0.8", "diffuse": "0.2 0.2 0.2", "castshadow": "false"})
    ET.SubElement(world, "geom", {"type": "plane", "size": "30 30 0.01", "material": "floor", "contype": "0", "conaffinity": "0"})

    bodies = {"head": ET.SubElement(world, "body", {"name": "head", "mocap": "true"})}
    for i in range(6):
        bodies[f"arm{i}"] = ET.SubElement(world, "body", {"name": f"arm{i}", "mocap": "true"})
        bodies[f"rod{i}"] = ET.SubElement(world, "body", {"name": f"rod{i}", "mocap": "true"})
    if ghost:
        bodies["ghost"] = ET.SubElement(world, "body", {"name": "ghost", "mocap": "true"})
    for b in bodies.values():
        ET.SubElement(b, "inertial", {"pos": "0 0 0", "mass": "0.01", "diaginertia": "1e-6 1e-6 1e-6"})

    def add(name: str, verts_mm: np.ndarray, faces: np.ndarray, parent, rgba, cls_group: int = 0):
        f = CACHE / f"{name}.stl"
        if not f.exists():
            trimesh.Trimesh(verts_mm / 1000.0, faces, process=False).export(f)
        ET.SubElement(asset, "mesh", {"name": name, "file": str(f), "inertia": "shell"})
        ET.SubElement(parent, "geom", {"type": "mesh", "mesh": name, "rgba": " ".join(f"{v:g}" for v in rgba),
                                       "contype": "0", "conaffinity": "0", "group": str(cls_group)})

    for node, m in parts.items():
        leaf = node.split("/")[-1]
        kind, i = _group(node)
        v, fc = np.asarray(m.vertices), np.asarray(m.faces)
        safe = node.replace("/", "__")
        if kind == "body":
            add(safe, v, fc, world, _rgba(m, leaf))
        elif kind == "head":
            add(safe, v - head_home, fc, bodies["head"], _rgba(m, leaf))
            if ghost and leaf in ("pollen_head_front", "pollen_head_back", "pollen_neck_reference"):
                add(f"{safe}__ghost", v - head_home, fc, bodies["ghost"], GHOST_RGBA)
        elif kind == "arm":
            add(safe, v - K.CENTRES[i], fc, bodies[f"arm{i}"], ARM_RGBA)
        else:  # rod: frame at the arm's ball, the shaft stretched to the rod length
            t0, h0 = K.TIPS0[i], hp0[i]
            l0 = float(np.linalg.norm(h0 - t0))
            u0 = (h0 - t0) / l0
            ext = np.ptp(v, axis=0).max()
            local = v - t0
            if ext > 30:  # the threaded shaft
                along = local @ u0
                local = local + np.outer(along * (rods[i] / l0 - 1.0), u0)
            elif np.linalg.norm(v.mean(0) - h0) < np.linalg.norm(v.mean(0) - t0):  # head-end ball and housing
                local = local + (rods[i] - l0) * u0
            add(f"{safe}__{rod_mm:g}", local, fc, bodies[f"rod{i}"], ROD_RGBA)
    ET.indent(root)
    return ET.tostring(root, encoding="unicode")


class Robot:
    """One robot (one rod length) in MuJoCo, posed kinematically."""

    def __init__(self, rod_mm: float, ghost: bool = False, width: int = 960, height: int = 1080):
        import mujoco

        self.rod_mm = rod_mm
        self.model = mujoco.MjModel.from_xml_string(build_xml(rod_mm, ghost, width, height))
        self.data = mujoco.MjData(self.model)
        self.mocap = {self.model.body(i).name: self.model.body_mocapid[i] for i in range(self.model.nbody) if self.model.body_mocapid[i] >= 0}
        z85 = K.neutral_head_z(M.POLLEN_ROD)
        self.u0 = (K.HEAD_POINTS + [0, 0, z85] - K.TIPS0)
        self.u0 /= np.linalg.norm(self.u0, axis=1)[:, None]
        self.renderer = mujoco.Renderer(self.model, height, width)

    def _set(self, name: str, pos, rot) -> None:
        k = self.mocap[name]
        self.data.mocap_pos[k] = np.asarray(pos) / 1000.0
        self.data.mocap_quat[k] = _quat(rot)

    def pose(self, head: np.ndarray, joints: np.ndarray, ghost: np.ndarray | None = None) -> None:
        """Head pose relative to THIS robot's neutral, and the six arm angles (rad)."""
        import mujoco

        with M.rod(self.rod_mm):
            hz = K.NEUTRAL_Z
            tips = K.tips(joints)
            balls = K.HEAD_POINTS @ head[:3, :3].T + head[:3, 3] + [0, 0, hz]
        self._set("head", head[:3, 3] + [0, 0, hz], head[:3, :3])
        for i in range(6):
            self._set(f"arm{i}", K.CENTRES[i], _axis_angle(K.AXES[i], joints[i]))
            u = balls[i] - tips[i]
            self._set(f"rod{i}", tips[i], _align(self.u0[i], u / np.linalg.norm(u)))
        if ghost is not None and "ghost" in self.mocap:
            self._set("ghost", ghost[:3, 3] + [0, 0, hz], ghost[:3, :3])
        mujoco.mj_forward(self.model, self.data)

    def render(self, cam) -> np.ndarray:
        self.renderer.update_scene(self.data, camera=cam)
        return self.renderer.render()


def camera(azimuth=150.0, elevation=-9.0, distance=1.12, lookat=(0.0, 0.0, 0.235)):
    import mujoco

    c = mujoco.MjvCamera()
    c.type = mujoco.mjtCamera.mjCAMERA_FREE
    c.azimuth, c.elevation, c.distance = azimuth, elevation, distance
    c.lookat[:] = lookat
    return c
