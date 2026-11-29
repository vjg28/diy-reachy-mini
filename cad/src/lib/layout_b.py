"""Option B: six MG996R in the head drive, which needs a bigger body; the head is Pollen's,
unchanged, carried higher.

The drive keeps Pollen's six-leg layout and 40 mm cranks, with the motor anchors spread
ANCHOR_SCALE wider and set higher, and the rods lengthened to reach Pollen's head balls,
the head raised by HEAD_RISE. Pollen's body_top is printed BODY_SCALE (138%) larger (scaled about
the body's underside, BODY_Z0); body_down is the project's own (body_b.py).
"""

from __future__ import annotations

import numpy as np

from . import reference as R
from .servos import MG996R

ANCHOR_SCALE = 1.25  # anchors' distance from the yaw axis, against Pollen's
ANCHOR_Z = 109.0  # the shafts' height (Pollen: 76.6)
ROD_RISE = 102.0  # crank ball to head ball, vertically, at home (Pollen: 73.0)
BODY_SCALE = 1.38  # Pollen's 155 mm body becomes 214 mm: within the Ender's 220 mm bed, skirt included
BODY_Z0 = 15.8  # body_down's underside: the body scales about it

# crank arms for the MG996R's 25T disc horn
BALL_STUD_HEIGHT, STUD_SINK, ARM_T, HORN_RECESS = 4.0, 1.5, 5.0, 2.5
ARM_OUTER = 7.0 - (BALL_STUD_HEIGHT - STUD_SINK)
ARM_BACK = ARM_OUTER - ARM_T
HORN_FACE = ARM_BACK + HORN_RECESS
CASE_TOP = HORN_FACE - MG996R.horn_face

DECK_Z = (55.0, 59.0)
SPEAKER_BOTTOM_Z = 90.0


def body_point(p):
    """A point of Pollen's body in option B's (scaled about the axis and BODY_Z0)."""
    p = np.asarray(p, float)
    return np.array([p[0] * BODY_SCALE, p[1] * BODY_SCALE, BODY_Z0 + (p[2] - BODY_Z0) * BODY_SCALE])


def head_rise() -> float:
    j = R.joints()
    return ANCHOR_Z + ROD_RISE - float(j["passive_1"].anchor[2]) - (float(R.sites()["closing_1_2"][2]) - float(j["passive_1"].anchor[2]))


# Pollen body_down's outside, measured on its mesh: a soft square, a superellipse at each
# height: (z, across-flats half-width, half-diagonal). Option B's bowl follows it, 138%.
POLLEN_BODY_DOWN_OUTSIDE = [
    (15.8, 63.0, 70.0), (16.2, 64.0, 70.9), (18.0, 66.2, 73.2), (22.0, 68.5, 75.2),
    (30.0, 71.9, 78.0), (45.0, 75.8, 80.8), (60.0, 77.3, 82.1), (65.0, 77.5, 82.1),  # body_top sits on it from 65.1
]
POLLEN_BODY_TOP_INSIDE_FLAT = 74.6  # body_top's inside, across flats, where it laps over the lip
POLLEN_LIP_TOP = 68.13  # body_down's inner lip rises into body_top to here
BODY_WALL = 2.6


def superellipse_r(theta, a, d):
    """Radius of the superellipse with half-width a (across flats) and half-diagonal d."""
    n = 1.0 / (0.5 - np.log2(d / a))
    c, s = np.abs(np.cos(theta)), np.abs(np.sin(theta))
    return a / (c**n + s**n) ** (1.0 / n)


def outline(z_pollen: float, inset: float = 0.0, thetas=None):
    """Pollen's body outline at a height (Pollen's z), scaled to option B, inset inward."""
    zs = [z for z, _, _ in POLLEN_BODY_DOWN_OUTSIDE]
    a = float(np.interp(z_pollen, zs, [a for _, a, _ in POLLEN_BODY_DOWN_OUTSIDE])) * BODY_SCALE - inset
    d = float(np.interp(z_pollen, zs, [d for _, _, d in POLLEN_BODY_DOWN_OUTSIDE])) * BODY_SCALE - inset
    thetas = np.radians(np.arange(0, 360, 5.0)) if thetas is None else thetas
    r = superellipse_r(thetas, a, d)
    return np.stack([r * np.cos(thetas), r * np.sin(thetas)], axis=1)


def to_b(z_pollen: float) -> float:
    return BODY_Z0 + (z_pollen - BODY_Z0) * BODY_SCALE


def to_pollen(z_b: float) -> float:
    return BODY_Z0 + (z_b - BODY_Z0) / BODY_SCALE


def body_outer_r(theta: float, z_b: float) -> float:
    zp = to_pollen(z_b)
    zs = [z for z, _, _ in POLLEN_BODY_DOWN_OUTSIDE]
    a = float(np.interp(zp, zs, [a for _, a, _ in POLLEN_BODY_DOWN_OUTSIDE])) * BODY_SCALE
    d = float(np.interp(zp, zs, [d for _, _, d in POLLEN_BODY_DOWN_OUTSIDE])) * BODY_SCALE
    return float(superellipse_r(theta, a, d))


def body_inner_r(z: float) -> float:
    """Option B's bowl, least inside radius (across its flats) at height z."""
    return body_outer_r(0.0, z) - BODY_WALL


def scale_body(points: np.ndarray) -> np.ndarray:
    """Pollen body_top's vertices, printed 138%: scaled about the axis and BODY_Z0."""
    p = np.array(points, float)
    p[:, :2] *= BODY_SCALE
    p[:, 2] = BODY_Z0 + (p[:, 2] - BODY_Z0) * BODY_SCALE
    return p


def raise_head(points: np.ndarray) -> np.ndarray:
    return np.asarray(points, float) + np.array([0.0, 0.0, head_rise()])


def place_speaker(points: np.ndarray) -> np.ndarray:
    return np.asarray(points, float) + np.array([0.0, 0.0, SPEAKER_BOTTOM_Z - 66.1])
