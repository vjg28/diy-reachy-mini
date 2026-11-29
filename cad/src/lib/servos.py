"""TowerPro hobby servos as envelopes: the dimensions the printed parts are built around.

Datasheet and retailer figures, not a vendor drawing (TowerPro publishes none, and
clones vary by a few tenths of a millimetre): measure one servo with calipers and
correct the numbers here before printing. Every pocket in the project reads them.

The servo frame: origin on the output shaft's axis in the case's top face; +Z out along
the shaft; +X along the case away from the shaft (the shaft sits near the -X end); +Y
across the case.
"""

from __future__ import annotations

from dataclasses import dataclass

import build123d as bd


@dataclass(frozen=True)
class Servo:
    name: str
    length: float  # case, along X
    width: float  # case, along Y
    height: float  # case bottom to top face, along Z
    shaft_offset: float  # shaft axis to the case's near (-X) end
    boss_d: float  # the round gear boss around the shaft on top of the case
    boss_h: float
    spline_d: float
    spline_h: float  # above the boss
    tab_span: float  # mounting ears, end to end along X, centred on the case
    tab_t: float
    tab_drop: float  # case top face to the ears' top face
    hole_d: float
    hole_span: float  # hole centres along X
    hole_pitch_y: float  # 0: one hole per ear; else two holes this far apart across Y
    horn_face: float  # case top face to the outer face of the stock horn
    stall_torque_6v: float  # N.m
    mass: float  # kg

    @property
    def centre_x(self) -> float:
        return self.length / 2 - self.shaft_offset

    def holes(self) -> list[tuple[float, float]]:
        ys = [0.0] if self.hole_pitch_y == 0 else [-self.hole_pitch_y / 2, self.hole_pitch_y / 2]
        return [(self.centre_x + s * self.hole_span / 2, y) for s in (-1, 1) for y in ys]


MG90S = Servo(
    "MG90S", length=22.8, width=12.2, height=22.5, shaft_offset=6.1,
    boss_d=11.6, boss_h=4.0, spline_d=4.8, spline_h=3.0,
    tab_span=32.5, tab_t=2.5, tab_drop=4.5, hole_d=2.2, hole_span=27.8, hole_pitch_y=0.0,
    horn_face=7.8, stall_torque_6v=0.216, mass=0.0134,
)

MG996R = Servo(
    "MG996R", length=40.7, width=19.7, height=37.0, shaft_offset=10.0,
    boss_d=13.0, boss_h=3.0, spline_d=5.9, spline_h=2.9,
    tab_span=54.0, tab_t=2.5, tab_drop=8.0, hole_d=4.4, hole_span=49.5, hole_pitch_y=10.0,
    horn_face=6.5, stall_torque_6v=1.08, mass=0.055,
)


def servo_body(s: Servo) -> bd.Part:
    """The servo as one solid, for the assembly and interference checks."""
    case = bd.Pos(s.centre_x, 0, -s.height / 2) * bd.Box(s.length, s.width, s.height)
    ears = bd.Pos(s.centre_x, 0, -s.tab_drop - s.tab_t / 2) * bd.Box(s.tab_span, s.width, s.tab_t)
    for x, y in s.holes():
        ears -= bd.Pos(x, y, -s.tab_drop - s.tab_t / 2) * bd.Cylinder(s.hole_d / 2, s.tab_t * 2)
    boss = bd.Pos(0, 0, s.boss_h / 2) * bd.Cylinder(s.boss_d / 2, s.boss_h)
    spline = bd.Pos(0, 0, s.boss_h + s.spline_h / 2) * bd.Cylinder(s.spline_d / 2, s.spline_h)
    body = case + ears + boss + spline
    body.label = s.name.lower()
    body.color = "#2b3a8c" if s is MG90S else "#1d1d1f"
    return body


def pocket(s: Servo, clearance: float = 0.3, depth_below: float | None = None) -> bd.Part:
    """What a cradle cuts for the servo: the case below the ears, with clearance.

    The ears rest on the cradle's face (the plane z = -(tab_drop + tab_t)); the case
    passes through. `depth_below` limits how far below the ears the cut runs.
    """
    below = s.height - s.tab_drop - s.tab_t if depth_below is None else depth_below
    top = -s.tab_drop - s.tab_t
    cut = bd.Pos(s.centre_x, 0, top - below / 2) * bd.Box(
        s.length + 2 * clearance, s.width + 2 * clearance, below + 0.02
    )
    return cut


def ear_holes(s: Servo, depth: float, pilot: float) -> bd.Part:
    """Self-tapping pilot holes under the ears, `depth` deep into the cradle."""
    top = -s.tab_drop - s.tab_t
    return bd.Compound(
        children=[bd.Pos(x, y, top - depth / 2) * bd.Cylinder(pilot / 2, depth + 0.02) for x, y in s.holes()]
    )


def frame_location(origin, z_axis, x_axis) -> bd.Location:
    """A Location whose +Z and +X are the given world directions (x is orthogonalised)."""
    import numpy as np

    z = np.asarray(z_axis, float)
    z /= np.linalg.norm(z)
    x = np.asarray(x_axis, float)
    x = x - (x @ z) * z
    x /= np.linalg.norm(x)
    plane = bd.Plane(origin=tuple(float(v) for v in origin), x_dir=tuple(x), z_dir=tuple(z))
    return bd.Location(plane)
