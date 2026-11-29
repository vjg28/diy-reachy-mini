"""Shared helpers for the rod-length study: the repo's own `reachy` kinematics and collision
guard, a context manager that sets the rod length and puts it back, and the feasibility test
every number in the study uses.

Nothing here changes the robot's software: it imports `5-software/src/reachy` and calls it.
"""

from __future__ import annotations

import contextlib
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "5-software" / "src"))

from reachy import collision as C  # noqa: E402
from reachy import kinematics as K  # noqa: E402
from reachy.robot import Limits  # noqa: E402

OUT = ROOT / "media" / "sim"
LIMITS = Limits()
SERVO_LIMIT_DEG = LIMITS.joint  # the software's +-45 deg per arm (CAD limits checked by ik too)
MIN_GAP_MM = LIMITS.min_gap_mm  # 3 mm head-to-body, kept at all times
US_PER_DEG = 11.1  # MG90S: 2000 us over 180 deg (calibration.py's default)
POLLEN_ROD = 85.0
OUR_ROD = 105.0


@contextlib.contextmanager
def rod(mm: float):
    """Compute with `mm` rods, then put the previous length back."""
    before = K.ROD_MM
    K.set_rod_length(mm)
    try:
        yield
    finally:
        K.set_rod_length(before)


def pose(**kw) -> np.ndarray:
    return K.create_head_pose(**kw)


# --- the full CAD shells, from the repo's own robot model (media/robot_a.glb) ------------
GLB = ROOT / "media" / "robot_a.glb"
HEAD_SHELLS = ("pollen_head_front", "pollen_head_back", "pollen_neck_reference", "pollen_head_mic")
BODY_SHELLS = ("pollen_body_top",)
Y_UP_TO_Z_UP = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1.0]])


def glb_parts() -> dict[str, "object"]:
    """{node name: trimesh mesh in the robot's frame, mm, Z up} from media/robot_a.glb.
    The model is drawn at Pollen's home: arms level, 85 mm rods."""
    import trimesh

    sc = trimesh.load(str(GLB))
    out = {}
    for node in sc.graph.nodes_geometry:
        t, g = sc.graph[node]
        m = sc.geometry[g].copy()
        m.apply_transform(Y_UP_TO_Z_UP @ t)
        m.apply_scale(1000.0)
        out[node] = m
    return out


_SHELLS = None


def _shells():
    """Head shell vertices in the head frame (1 mm voxels) and a KD-tree of the body top."""
    global _SHELLS
    if _SHELLS is None:
        from scipy.spatial import cKDTree

        parts = glb_parts()
        z85 = K.neutral_head_z(POLLEN_ROD)  # the GLB's head height
        head = np.vstack([m.vertices for n, m in parts.items() if n.split("/")[-1] in HEAD_SHELLS]) - [0, 0, z85]
        head = np.unique(np.round(head), axis=0)  # 1 mm voxels
        body = np.vstack([m.vertices for n, m in parts.items() if n.split("/")[-1] in BODY_SHELLS])
        body = body[body[:, 2] > 100.0]  # the top of the body: the head never reaches lower
        _SHELLS = (head, cKDTree(body), float(body[:, 2].max()))
    return _SHELLS


def shell_gap(p: np.ndarray, body_yaw: float = 0.0, cap: float = 30.0) -> float:
    """Smallest distance (mm) between the full head and body-top shells of the CAD, up to `cap`.
    Vertex to vertex (both meshes are dense, ~1-2 mm spacing), so it reads ~0 at contact."""
    head, tree, top = _shells()
    w = head @ p[:3, :3].T + p[:3, 3] + [0.0, 0.0, K.NEUTRAL_Z]
    w = w[w[:, 2] < top + cap]  # only the part of the head that can be within `cap` of the body
    if not len(w):
        return cap
    w = w @ K.rot_z(body_yaw)
    return float(min(cap, tree.query(w, distance_upper_bound=cap)[0].min()))


def gap(p: np.ndarray, model: str, body_yaw: float = 0.0, cap: float = 30.0) -> float:
    """Head-to-body gap by `model`: "shells" (full CAD meshes), "guard" (the robot's own
    collision.py cloud, as drawn), "guard12" (collision.py with the calibrated 12 mm allowance)."""
    if model == "shells":
        return shell_gap(p, body_yaw, cap)
    if model == "guard":
        return C.model_gap(p, body_yaw)
    if model == "guard12":
        return C.model_gap(p, body_yaw) - 12.0
    if model == "none":
        return 99.0
    raise ValueError(model)


def check(p: np.ndarray, body_yaw: float = 0.0, model: str = "shells") -> tuple[bool, str, np.ndarray]:
    """(ok, why not, joints rad) for a head pose with the CURRENT rod length.

    ok = the IK has a solution inside the CAD joint limits, every arm within the software's
    +-45 deg, and head and body at least MIN_GAP_MM apart by the collision `model`.
    """
    r = K.ik(p, body_yaw)
    if not r.ok:
        return False, "servo", r.joints
    if np.max(np.abs(np.degrees(r.joints))) > SERVO_LIMIT_DEG:
        return False, "servo", r.joints
    if gap(p, model, body_yaw, cap=MIN_GAP_MM + 3.0) < MIN_GAP_MM:
        return False, "collision", r.joints
    return True, "", r.joints


AXES = {  # name: (pose keyword, unit, coarse search step, search end)
    "pitch": ("pitch", "deg", 1.0, 70.0),
    "roll": ("roll", "deg", 1.0, 70.0),
    "yaw": ("yaw", "deg", 1.0, 90.0),
    "z": ("z", "mm", 0.5, 60.0),
}
LIFT_MM = np.arange(0.0, LIMITS.z[1] + 0.1, 2.0)  # how the robot clears the body: it lifts the head (collision.lift_to_safe)


def feasible(kw: dict, model: str = "shells", lift: bool = False) -> tuple[bool, str]:
    """Is this pose reachable (servos, collision model)? With `lift`, the head may also rise
    up to Limits.z[1] (20 mm) to clear the body, as the robot's software does."""
    ok, why, _ = check(pose(**kw), model=model)
    if ok or not lift or why != "collision" or "z" in kw:
        return ok, why
    for dz in LIFT_MM[1:]:
        if check(pose(**kw, z=dz), model=model)[0]:
            return True, ""
    return False, "collision"


def axis_limit(axis: str, sign: int, model: str = "shells", lift: bool = False, coarse: float = 1.0) -> tuple[float, str]:
    """How far the head goes along one axis (others at neutral) before a limit, and which:
    coarse steps outward from neutral, then bisection to ~0.05."""
    key, _, step, end = AXES[axis]
    step *= coarse
    last, v = 0.0, step
    while v <= end + 1e-9:
        ok, why = feasible({key: sign * v}, model, lift)
        if not ok:
            lo, hi = last, v
            while hi - lo > 0.05:
                mid = (lo + hi) / 2
                if feasible({key: sign * mid}, model, lift)[0]:
                    lo = mid
                else:
                    hi = mid
            return sign * lo, why
        last, v = v, v + step
    return sign * end, "search end"


def ranges(model: str = "shells", lift: bool = False, coarse: float = 1.0, axes=None) -> dict:
    out = {}
    for a in axes or AXES:
        lo, why_lo = axis_limit(a, -1, model, lift, coarse)
        hi, why_hi = axis_limit(a, +1, model, lift, coarse)
        out[a] = {"min": round(lo, 1), "max": round(hi, 1), "min_by": why_lo, "max_by": why_hi}
    return out


def rpy_deg(m: np.ndarray) -> np.ndarray:
    return np.degrees(K.matrix_to_rpy(m[:3, :3]))


def wrong_rod(p: np.ndarray, assumed: float, real: float) -> dict:
    """The software computes joints with `assumed` rods; the robot has `real` ones.

    Returns the head's real pose (relative to the real neutral, and in world height) against
    the pose asked for. Arms are levelled at home either way, so joint 0 is level on both.
    """
    with rod(assumed):
        r = K.ik(p)
        z_believed = K.NEUTRAL_Z + p[2, 3]
        gap_believed = shell_gap(p)
        guard_believed = C.model_gap(p)
    if not r.ok:
        return {"ok": False}
    with rod(real):
        real_pose = K.fk(r.joints)
        z_real = K.NEUTRAL_Z + real_pose[2, 3]
        gap_real = shell_gap(real_pose)
    want_rpy, got_rpy = rpy_deg(p), rpy_deg(real_pose)
    return {
        "ok": True,
        "joints_deg": np.degrees(r.joints).round(2).tolist(),
        "asked": {"xyz": p[:3, 3].round(2).tolist(), "rpy": want_rpy.round(2).tolist()},
        "got": {"xyz": real_pose[:3, 3].round(2).tolist(), "rpy": got_rpy.round(2).tolist()},
        "motion_err_mm": float(np.linalg.norm(real_pose[:3, 3] - p[:3, 3])),
        "angle_err_deg": float(np.degrees(np.arccos(np.clip((np.trace(p[:3, :3].T @ real_pose[:3, :3]) - 1) / 2, -1, 1)))),
        "height_err_mm": float(z_real - z_believed),
        "gap_believed_mm": float(gap_believed),  # full shells, where the software thinks the head is
        "guard_believed_mm": float(guard_believed),  # what collision.py computes (cloud, as drawn)
        "gap_real_mm": float(gap_real),  # full shells, where the head really is
        "real_pose": real_pose,
    }
