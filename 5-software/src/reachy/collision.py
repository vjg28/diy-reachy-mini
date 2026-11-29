"""Head-to-body clearance from Pollen's shell meshes (head_front + head_back + neck_reference
against body_top), sampled into small point clouds (`shells.npz`, 4 mm voxels).

The servos have no feedback: nothing tells us the head touched. So every pose is checked
here before it is sent, and a pose that would bring the head closer than `min_gap_mm` to the
body's top edge is refused (the robot lifts the head instead, or holds the last safe pose).

`OFFSET_MM`: the real robot sits lower than the CAD says. On V1 the head nearly
touched the body's front-right edge at z -15 / pitch 20 and touched at z -6 / pitch 10,
where the model still predicted 13.5 / 17.2 mm. So the real gap = model gap - OFFSET_MM.
Re-measure it (`reachy clearance`) after any change to rods, arms or calibration.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

from . import kinematics as K
from .kinematics import rot_z

POLLEN_HEAD_Z = 149.57
OFFSET_MM = 17.0  # model minus reality, measured; see above
MIN_GAP_MM = 3.0  # what we always keep, in reality


@lru_cache(maxsize=1)
def _clouds():
    d = np.load(Path(__file__).with_name("shells.npz"))
    return d["head"].astype(float), d["body"].astype(float)


def model_gap(head_pose: np.ndarray, body_yaw: float = 0.0) -> float:
    """Smallest head-to-body distance (mm) in the CAD, for a head pose relative to neutral."""
    head, body = _clouds()
    p = head @ head_pose[:3, :3].T + head_pose[:3, 3] + [0.0, 0.0, K.NEUTRAL_Z]
    p = p @ rot_z(body_yaw)  # world -> body frame (the body shell turns with body_yaw)
    near = body[body[:, 2] > p[:, 2].min() - 25]
    if len(near) == 0:
        return 99.0
    d2 = ((p[:, None, :] - near[None, :, :]) ** 2).sum(-1)
    return float(np.sqrt(d2.min()))


def real_gap(head_pose: np.ndarray, body_yaw: float = 0.0, offset_mm: float | None = None) -> float:
    return model_gap(head_pose, body_yaw) - (OFFSET_MM if offset_mm is None else offset_mm)


def is_safe(head_pose, body_yaw=0.0, min_gap_mm: float = MIN_GAP_MM, offset_mm: float | None = None) -> bool:
    return real_gap(head_pose, body_yaw, offset_mm) >= min_gap_mm


def lift_to_safe(head_pose, body_yaw=0.0, z_max: float = 20.0, min_gap_mm: float = MIN_GAP_MM,
                 offset_mm: float | None = None) -> np.ndarray | None:
    """The same orientation, raised just enough to be safe (None if even z_max is not)."""
    h = np.array(head_pose, float)
    if is_safe(h, body_yaw, min_gap_mm, offset_mm):
        return h
    lo, hi = h[2, 3], z_max
    top = h.copy(); top[2, 3] = hi
    if not is_safe(top, body_yaw, min_gap_mm, offset_mm):
        return None
    for _ in range(12):
        mid = (lo + hi) / 2
        t = h.copy(); t[2, 3] = mid
        if is_safe(t, body_yaw, min_gap_mm, offset_mm):
            hi = mid
        else:
            lo = mid
    h[2, 3] = hi
    return h


# --- calibration from measured gaps -------------------------------------------------------
CORNERS = ("front_left", "front_right", "back_left", "back_right")
_SIGNS = {"front_left": (1, 1), "front_right": (1, -1), "back_left": (-1, 1), "back_right": (-1, -1)}


BODY_TOP_Z = 184.97  # model: table to the highest point of the green body (body_top), mm


def head_corner_points() -> dict[str, np.ndarray]:
    """The head's lowest outer point at each corner, head frame (mm). Where a ruler goes."""
    head, _ = _clouds()
    out = {}
    for name, (sx, sy) in _SIGNS.items():
        q = head[(head[:, 0] * sx > 0) & (head[:, 1] * sy > 0)]
        q = q[(np.abs(q[:, 0]) > np.abs(q[:, 0]).max() - 10) & (np.abs(q[:, 1]) > np.abs(q[:, 1]).max() - 10)]
        out[name] = q[np.argmin(q[:, 2])]
    return out


def corner_heights(head_pose: np.ndarray) -> dict[str, float]:
    """Model height (mm) from the table to the head's underside at each corner."""
    return {k: float((head_pose[:3, :3] @ v + head_pose[:3, 3])[2] + K.NEUTRAL_Z)
            for k, v in head_corner_points().items()}


def fit_head_trim(measured: dict[str, float], twist_deg: float = 0.0, at=None) -> tuple:
    """Head trim (x, y, z, roll, pitch, yaw) from ruler heights, table to the head's underside
    at the four corners, taken with the head commanded to `at` (default neutral).
    Linear least squares on z, roll, pitch; x/y are not observable this way; yaw = twist."""
    from .kinematics import create_head_pose

    at = np.eye(4) if at is None else at
    pts = head_corner_points()
    pred = corner_heights(at)
    # small angles: dz_i = dz + roll*y_i - pitch*x_i (pitch + = nose down lowers the front)
    A = np.array([[1.0, np.radians(1) * pts[c][1], -np.radians(1) * pts[c][0]] for c in CORNERS])
    b = np.array([measured[c] - pred[c] for c in CORNERS])
    v, *_ = np.linalg.lstsq(A, b, rcond=None)
    trim = (0.0, 0.0, float(v[0]), float(v[1]), float(v[2]), float(twist_deg))
    got = corner_heights(create_head_pose(*trim) @ at)
    return trim, float(max(abs(got[c] - measured[c]) for c in CORNERS))
