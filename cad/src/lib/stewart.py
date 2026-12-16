"""The head's Stewart platform: geometry from Pollen's MJCF, inverse kinematics, statics.

Each leg i is a motor shaft (anchor a_i, axis n_i), a crank carrying a ball b_i at
`CRANK` mm radius and `BALL_AXIAL` mm along the shaft from the anchor plane, and a rod
of fixed length L_i to the head's ball p_i. The head is a rigid body; at the home pose
every motor angle is 0.

`motor_torques(pose, ...)` solves the head's equilibrium for the six rod forces (two-force
members: ball joints at both ends) and returns the torque each motor must hold, in N.m,
with gravity, an optional extra acceleration of the head, and optional crank springs.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from . import reference as R

G = 9.81
HEAD_BODIES = ("xl_330", "dc15_a01_horn_dummy_7", "dc15_a01_horn_dummy_8")


@dataclass(frozen=True)
class Leg:
    name: str
    anchor: np.ndarray  # motor shaft point on the anchor (horn face) plane, mm
    axis: np.ndarray  # unit, the joint's positive rotation axis
    e1: np.ndarray  # unit, crank direction at angle 0 (perpendicular to axis)
    ball_axial: float  # mm along axis from the anchor plane to the crank ball
    crank: float  # mm, crank radius
    head_ball: np.ndarray  # head ball at the home pose, mm
    rod: float  # mm, ball-to-ball
    limits: tuple[float, float]  # rad

    def crank_ball(self, theta: float) -> np.ndarray:
        e2 = np.cross(self.axis, self.e1)
        return (
            self.anchor
            + self.ball_axial * self.axis
            + self.crank * (np.cos(theta) * self.e1 + np.sin(theta) * e2)
        )


@dataclass(frozen=True)
class Head:
    mass: float  # kg
    com: np.ndarray  # mm, home pose
    centre: np.ndarray  # mm, the point poses rotate about


def legs(crank: float | None = None) -> list[Leg]:
    """The six legs as Pollen built them; `crank` re-derives the rods for another crank radius."""
    j, s = R.joints(), R.sites()
    head_balls = [s[f"closing_{i}_2"] for i in range(1, 6)] + [j["passive_7"].anchor]
    out = []
    for i in range(1, 7):
        m = j[f"stewart_{i}"]
        crank_ball_home = j[f"passive_{i}"].anchor
        d = crank_ball_home - m.anchor
        axial = float(d @ m.axis)
        radial = d - axial * m.axis
        r0 = float(np.linalg.norm(radial))
        e1 = radial / r0
        leg = Leg(
            f"stewart_{i}", m.anchor, m.axis, e1, axial, r0, head_balls[i - 1],
            float(np.linalg.norm(head_balls[i - 1] - crank_ball_home)), m.range_rad,
        )
        if crank is not None:
            leg = replace(leg, crank=crank)
            leg = replace(leg, rod=float(np.linalg.norm(leg.head_ball - leg.crank_ball(0.0))))
        out.append(leg)
    return out


def option_a_geometry(rod_mm: float):
    """Raise the level head with all six cranks at zero, keeping its anchors fixed in the head."""
    if not 60.0 <= rod_mm <= 160.0:  # same range as reachy.kinematics.set_rod_length
        raise ValueError(f"implausible rod length: {rod_mm} mm")
    reference = legs()
    h = head()
    if abs(reference[-1].rod - rod_mm) < 1e-6:
        return reference, h
    # The sixth rod carries the head in the MJCF tree. The other five close onto it.
    offset = reference[-1].head_ball - reference[-1].crank_ball(0.0)
    rise = np.array([0.0, 0.0, np.sqrt(rod_mm**2 - offset[:2] @ offset[:2]) - offset[2]])
    adjusted = [replace(leg, head_ball=leg.head_ball + rise, rod=rod_mm) for leg in reference]
    return adjusted, replace(h, centre=h.centre + rise, com=h.com + rise)


def legs_b() -> list[Leg]:
    """Option B's legs: Pollen's anchors spread and raised, the head raised, rods re-cut."""
    from . import layout_b as B

    rise = B.head_rise()
    out = []
    for leg in legs():
        anchor = np.array([leg.anchor[0] * B.ANCHOR_SCALE, leg.anchor[1] * B.ANCHOR_SCALE, B.ANCHOR_Z])
        new = replace(leg, anchor=anchor, head_ball=leg.head_ball + np.array([0.0, 0.0, rise]))
        out.append(replace(new, rod=float(np.linalg.norm(new.head_ball - new.crank_ball(0.0)))))
    return out


def head_b() -> Head:
    from . import layout_b as B

    h = head()
    rise = np.array([0.0, 0.0, B.head_rise()])
    return Head(h.mass, h.com + rise, h.centre + rise)


def head() -> Head:
    b = R.bodies()
    mass = sum(b[n].mass_kg for n in HEAD_BODIES)
    com = sum(b[n].mass_kg * b[n].com for n in HEAD_BODIES) / mass
    return Head(mass, com, R.sites()["head"])


def rotation(roll: float, pitch: float, yaw: float) -> np.ndarray:
    cr, sr, cp, sp, cy, sy = np.cos(roll), np.sin(roll), np.cos(pitch), np.sin(pitch), np.cos(yaw), np.sin(yaw)
    rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
    ry = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]])
    rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    return rz @ ry @ rx


def place(point, pose, centre):
    """A home-pose point moved by pose = (x, y, z mm, roll, pitch, yaw rad) about centre."""
    x, y, z, roll, pitch, yaw = pose
    return centre + rotation(roll, pitch, yaw) @ (np.asarray(point) - centre) + np.array([x, y, z])


def solve_angle(leg: Leg, target: np.ndarray) -> float | None:
    """The crank angle nearest 0 that puts the crank ball one rod length from target."""
    # |target - ball(theta)|^2 = L^2  ->  A cos + B sin = C
    e2 = np.cross(leg.axis, leg.e1)
    q = target - leg.anchor - leg.ball_axial * leg.axis
    a = 2 * leg.crank * (q @ leg.e1)
    b = 2 * leg.crank * (q @ e2)
    c = q @ q + leg.crank**2 - leg.rod**2
    rho = np.hypot(a, b)
    if rho < 1e-9 or abs(c) > rho:
        return None
    phi = np.arctan2(b, a)
    delta = np.arccos(c / rho)
    candidates = [np.arctan2(np.sin(phi + s * delta), np.cos(phi + s * delta)) for s in (1, -1)]
    return min(candidates, key=abs)


def ik(pose, legs_: list[Leg], head_: Head):
    """Motor angles for a head pose, or None where a leg cannot reach or leaves its range."""
    angles = []
    for leg in legs_:
        t = solve_angle(leg, place(leg.head_ball, pose, head_.centre))
        if t is None or not (leg.limits[0] <= t <= leg.limits[1]):
            return None
        angles.append(t)
    return np.array(angles)


def motor_torques(pose, legs_, head_, accel=np.zeros(3), springs=None):
    """Torque (N.m) each motor holds at a pose; positive about the leg's axis.

    accel: the head's extra linear acceleration, m/s^2 (the inertial load is -m*accel).
    springs: optional callable (leg, theta) -> spring torque on that crank, N.m.
    """
    angles = ik(pose, legs_, head_)
    if angles is None:
        return None, None
    balls = [place(l.head_ball, pose, head_.centre) for l in legs_]
    crank_balls = [l.crank_ball(t) for l, t in zip(legs_, angles)]
    units = [(p - c) / np.linalg.norm(p - c) for p, c in zip(balls, crank_balls)]
    com = place(head_.com, pose, head_.centre)
    load = head_.mass * (np.array([0, 0, -G]) - np.asarray(accel))  # N, on the head
    # sum f_i u_i = -load ; sum (p_i - com) x f_i u_i = 0   (mm cancel: moments about com)
    a = np.zeros((6, 6))
    for i, (p, u) in enumerate(zip(balls, units)):
        a[:3, i] = u
        a[3:, i] = np.cross((p - com) / 1000.0, u)
    rhs = np.concatenate([-load, np.zeros(3)])
    f = np.linalg.solve(a, rhs)
    torques = []
    for leg, t, c, u, fi in zip(legs_, angles, crank_balls, units, f):
        force_on_crank = -fi * u  # the rod pushes the crank back
        lever = (c - leg.anchor) / 1000.0
        load_torque = float(leg.axis @ np.cross(lever, force_on_crank))
        spring = springs(leg, t) if springs else 0.0
        torques.append(-(load_torque + spring))  # what the motor must supply
    return np.array(torques), angles
