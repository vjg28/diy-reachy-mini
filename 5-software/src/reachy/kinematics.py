"""Stewart-platform kinematics of the hobby Reachy Mini.

Geometry is Pollen's (read from the MJCF at its home pose, every joint 0, millimetres,
world frame: +X forward, +Z up), except the rod length. Pollen's rods are 85 mm, but hand-cut
rods rarely come out at that, so the length is a parameter: `rod_mm` in `calibration.json`
(measured ball centre to ball centre), applied with `set_rod_length`. Everything that depends
on it (NEUTRAL_Z, RODS) follows. This build's rods are 105 mm.
At joint 0 every crank arm is horizontal, which is what `calibration.json`'s "home" pulses
hold, so joint 0 here == home pulse there.

Frames:
- The six arms sit on the body, which turns with `body_yaw` about +Z.
- The head pose is given in the world frame, relative to the NEUTRAL head pose: arms
  level, body_yaw 0. So `np.eye(4)` means "head straight, at rest height", like Pollen's SDK.

Everything here is pure numpy: no hardware.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

# --- geometry (mm), CAD names stewart_1..6 ---------------------------------------------
# Motor shaft anchor, shaft axis (unit), arm tip (ball centre) at joint 0.
ANCHORS = np.array([
    [30.49, 32.81, 76.63], [13.17, 42.81, 76.63], [-43.66, 10.0, 76.63],
    [-43.66, -10.0, 76.63], [13.17, -42.81, 76.63], [30.49, -32.81, 76.63],
])
AXES = np.array([
    [-0.5, -0.8660254, 0.0], [-0.5, -0.8660254, 0.0], [1.0, 0.0, 0.0],
    [1.0, 0.0, 0.0], [-0.5, 0.8660254, 0.0], [-0.5, 0.8660254, 0.0],
])
TIPS0 = np.array([
    [61.63, 6.75, 76.63], [-24.97, 56.75, 76.63], [-36.66, 50.0, 76.63],
    [-36.66, -50.0, 76.63], [-24.97, -56.75, 76.63], [61.63, -6.75, 76.63],
])
# Rod ends on the head, in the head frame (head origin at Pollen's "head" site).
HEAD_POINTS = np.array([
    [20.65, 21.76, 0.0], [8.52, 28.76, 0.0], [-29.17, 7.0, 0.0],
    [-29.17, -7.0, 0.0], [8.52, -28.76, 0.0], [20.65, -21.76, 0.0],
])
# CAD joint limits (rad), per arm.
JOINT_LIMITS = np.array([
    [-0.838, 1.396], [-1.396, 1.222], [-0.838, 1.396],
    [-1.396, 0.838], [-1.222, 1.396], [-1.396, 0.838],
])
DEFAULT_ROD_MM = 105.0  # when calibration.json has no rod_mm
ARM_MM = 40.0

# The ball sits 7 mm out along the shaft from the anchor: split the tip offset into that
# axial part (the circle's centre) and the 40 mm radius the tip swings on.
_r = TIPS0 - ANCHORS
CENTRES = ANCHORS + np.einsum("ij,ij->i", _r, AXES)[:, None] * AXES
ARM_R0 = TIPS0 - CENTRES  # perpendicular to each axis, length 40
ARM_W = np.cross(AXES, ARM_R0)  # tip velocity direction at joint 0 (+ angle)
ARM_R = np.linalg.norm(ARM_R0, axis=1)


def neutral_head_z(rod_mm: float) -> float:
    """Head origin height (world z) when every arm is level."""
    d = TIPS0[0, :2] - HEAD_POINTS[0, :2]
    return float(TIPS0[0, 2] + np.sqrt(rod_mm**2 - d @ d))


def set_rod_length(rod_mm: float) -> None:
    """Set the rod length (mm, ball centre to ball centre) every pose is computed with.

    NEUTRAL_Z: the head's height with every arm level. RODS: per-arm lengths that make that
    pose exactly "all arms level" (the CAD's 0.01 mm rounding leaves them within 2 microns of
    rod_mm). Read these as `kinematics.NEUTRAL_Z`, never copied at import, so they follow.
    """
    global ROD_MM, NEUTRAL_Z, RODS
    rod_mm = float(rod_mm)
    if not 60.0 <= rod_mm <= 160.0:
        raise ValueError(f"rod length {rod_mm} mm is not plausible (Pollen's are 85 mm)")
    ROD_MM = rod_mm
    NEUTRAL_Z = neutral_head_z(rod_mm)
    RODS = np.linalg.norm(HEAD_POINTS + [0.0, 0.0, NEUTRAL_Z] - TIPS0, axis=1)


def _rod_from_calibration_file() -> float:
    """rod_mm from calibration.json (repo root or $REACHY_CALIBRATION), else the default."""
    import json
    import os
    from pathlib import Path

    p = Path(os.environ.get("REACHY_CALIBRATION") or Path(__file__).resolve().parents[2] / "calibration.json")
    try:
        return float(json.loads(p.read_text()).get("rod_mm", DEFAULT_ROD_MM))
    except (OSError, ValueError):
        return DEFAULT_ROD_MM


ROD_MM: float
NEUTRAL_Z: float
RODS: np.ndarray
set_rod_length(_rod_from_calibration_file())


def rot_z(a: float) -> np.ndarray:
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def rpy_matrix(roll: float, pitch: float, yaw: float) -> np.ndarray:
    """Rotation from roll (x), pitch (y), yaw (z), applied as Rz @ Ry @ Rx. Radians."""
    cr, sr, cp, sp, cy, sy = np.cos(roll), np.sin(roll), np.cos(pitch), np.sin(pitch), np.cos(yaw), np.sin(yaw)
    rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
    ry = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]])
    rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    return rz @ ry @ rx


def create_head_pose(x=0.0, y=0.0, z=0.0, roll=0.0, pitch=0.0, yaw=0.0, *, mm=True, degrees=True) -> np.ndarray:
    """4x4 head pose relative to neutral, like Pollen's `reachy_mini.utils.create_head_pose`.

    Positive pitch tips the face DOWN (right-hand rule about +Y), positive yaw turns it LEFT.
    """
    if degrees:
        roll, pitch, yaw = np.radians([roll, pitch, yaw])
    k = 1.0 if mm else 1000.0
    t = np.eye(4)
    t[:3, :3] = rpy_matrix(roll, pitch, yaw)
    t[:3, 3] = [x * k, y * k, z * k]
    return t


def matrix_to_rpy(r: np.ndarray) -> tuple[float, float, float]:
    pitch = -np.arcsin(np.clip(r[2, 0], -1, 1))
    roll = np.arctan2(r[2, 1], r[2, 2])
    yaw = np.arctan2(r[1, 0], r[0, 0])
    return float(roll), float(pitch), float(yaw)


class Unreachable(ValueError):
    pass


@dataclass
class IKResult:
    joints: np.ndarray  # rad, CAD stewart_1..6
    ok: bool
    reason: str = ""


def head_points_world(head_pose: np.ndarray, body_yaw: float = 0.0) -> np.ndarray:
    """Rod ends on the head, in the BODY frame (the frame the arms live in)."""
    t = np.array(head_pose, float)
    world_r = t[:3, :3]
    world_p = t[:3, 3] + [0.0, 0.0, NEUTRAL_Z]
    pts = HEAD_POINTS @ world_r.T + world_p
    return pts @ rot_z(body_yaw)  # world -> body: multiply by Rz(-yaw), row form


def ik(head_pose: np.ndarray, body_yaw: float = 0.0) -> IKResult:
    """Joint angles (rad) that put the head at `head_pose` (relative to neutral)."""
    p = head_points_world(head_pose, body_yaw)
    d = CENTRES - p
    a = 2 * np.einsum("ij,ij->i", d, ARM_R0)
    b = 2 * np.einsum("ij,ij->i", d, ARM_W)
    c = RODS**2 - np.einsum("ij,ij->i", d, d) - ARM_R**2
    r = np.hypot(a, b)
    q = np.zeros(6)
    for i in range(6):
        if abs(c[i]) > r[i]:
            return IKResult(q, False, f"arm {i + 1} cannot reach")
        base, spread = np.arctan2(b[i], a[i]), np.arccos(c[i] / r[i])
        sols = [(base + spread + np.pi) % (2 * np.pi) - np.pi, (base - spread + np.pi) % (2 * np.pi) - np.pi]
        q[i] = min(sols, key=abs)
        lo, hi = JOINT_LIMITS[i]
        if not lo <= q[i] <= hi:
            return IKResult(q, False, f"arm {i + 1} past its limit ({np.degrees(q[i]):.0f} deg)")
    return IKResult(q, True)


def tips(joints: np.ndarray) -> np.ndarray:
    q = np.asarray(joints, float)[:, None]
    return CENTRES + ARM_R0 * np.cos(q) + ARM_W * np.sin(q)


def fk(joints: np.ndarray, body_yaw: float = 0.0, guess: np.ndarray | None = None, iters: int = 30) -> np.ndarray:
    """Head pose from joint angles (Newton on the six rod-length equations)."""
    x = np.zeros(6) if guess is None else np.array(guess, float)  # x y z roll pitch yaw (mm, rad)
    target = tips(joints)

    def resid(v):
        pose = create_head_pose(*v, degrees=False)
        return np.linalg.norm(head_points_world(pose, body_yaw) - target, axis=1) - RODS

    for _ in range(iters):
        f = resid(x)
        if np.max(abs(f)) < 1e-6:
            break
        jac = np.empty((6, 6))
        for k in range(6):
            h = np.zeros(6); h[k] = 1e-5
            jac[:, k] = (resid(x + h) - f) / 1e-5
        x = x - np.linalg.lstsq(jac, f, rcond=None)[0]
    return create_head_pose(*x, degrees=False)
