"""Option B's body: the turning bowl (the project's own, after Pollen's body_down, 1.38x),
the bearing retainer, and a taller yaw coupler.

The bowl's outside follows Pollen's body_down (a soft square, a superellipse at each height)
scaled 1.38x about its underside, and its inner lip rises into Pollen's body_top printed at
138%, as Pollen's body_down's does: body_top laps onto its rim as it laps onto Pollen's. Inside, it is drawn
for option B: option A's 6012ZZ bearing at the same height as in option A (so A's base
serves B unchanged), three plate bosses, and four columns for body_top's screws.
"""

import build123d as bd
import numpy as np
from cadgen import materials, model

import base as BA
import head_drive_b as HB
from lib import layout as L
from lib import layout_b as B
from lib.drive import UP

PETG = materials("petg")
WHITE = "#e8e4da"

WALL = B.BODY_WALL
FLOOR_T = 2.5
LIP_T = 1.8  # the inner lip that rises into body_top
LIP_CLEAR = 0.25

# the bearing's outer race: in a plain bore in a housing tied to the floor, at option A's
# height. The race's bottom stands below the bowl, in the base's rim: the retainer above it
# carries the body's weight onto it, the cup below holds it in when the body is lifted.
RACE_SEAT_R = L.BEARING_OD / 2 + BA.CLEAR
HOUSING_R = RACE_SEAT_R + 4.0
RETAINER_R = (BA.ADAPTER_SHOULDER_R, HOUSING_R)
RETAINER_T = 2.0
RETAINER_SCREW_R = RACE_SEAT_R + 2.0
RETAINER_SCREW_ANGLES = (60.0, 180.0, 300.0)
CUP_SCREW_ANGLES = (0.0, 120.0, 240.0)

# body_top's four screws come up through columns from underneath
BODY_TOP_COLUMN_D = 12.0
BODY_TOP_SCREW_TOP = B.to_b(66.3)  # Pollen's column top, scaled
PLATE_BOSS_D = 10.0


def _loft(levels):
    """A solid lofted (ruled) through closed outlines: [(z, (n, 2) points), ...]."""
    wires = [bd.Wire.make_polygon([bd.Vector(x, y, z) for x, y in pts], close=True) for z, pts in levels]
    return bd.Solid.make_loft(wires, ruled=True)


@model
def body_down_b():
    zs_pollen = [z for z, _, _ in B.POLLEN_BODY_DOWN_OUTSIDE]
    z_bottom, z_skin = B.to_b(zs_pollen[0]), B.to_b(zs_pollen[-1])
    shell = _loft([(B.to_b(z), B.outline(z)) for z in zs_pollen])
    floor_top = z_bottom + FLOOR_T
    inner_levels = [(floor_top, B.outline(B.to_pollen(floor_top), WALL))]
    inner_levels += [(B.to_b(z), B.outline(z, WALL)) for z in zs_pollen if B.to_b(z) > floor_top + 0.5]
    inner_levels[-1] = (z_skin + 1.0, inner_levels[-1][1])
    shell -= _loft(inner_levels)
    # the inner lip that rises into body_top (body_top's inside, less clearance, 1.8 thick)
    lip_out = B.outline(zs_pollen[-1], (B.POLLEN_BODY_DOWN_OUTSIDE[-1][1] - B.POLLEN_BODY_TOP_INSIDE_FLAT) * B.BODY_SCALE + LIP_CLEAR)
    lip_in = B.outline(zs_pollen[-1], (B.POLLEN_BODY_DOWN_OUTSIDE[-1][1] - B.POLLEN_BODY_TOP_INSIDE_FLAT) * B.BODY_SCALE + LIP_CLEAR + LIP_T)
    lip_top = B.to_b(B.POLLEN_LIP_TOP)
    lip = _loft([(z_skin - 3.0, lip_out), (lip_top, lip_out)]) - _loft([(z_skin - 4.0, lip_in), (lip_top + 1, lip_in)])
    shell += lip
    # the bearing: its outer race in a plain bore through a housing tied to the floor
    z0, z1 = L.BEARING_Z
    shell -= bd.Pos(0, 0, z_bottom - 1) * bd.Cylinder(HOUSING_R - 1.0, z1 + 1 - z_bottom + 1, align=UP)  # the housing overlaps the floor
    housing = bd.Pos(0, 0, z_bottom) * bd.Cylinder(HOUSING_R, z1 - z_bottom, align=UP)
    housing -= bd.Pos(0, 0, z_bottom - 1) * bd.Cylinder(RACE_SEAT_R, 40, align=UP)
    body = shell + housing
    for a in RETAINER_SCREW_ANGLES:
        x, y = RETAINER_SCREW_R * np.cos(np.radians(a)), RETAINER_SCREW_R * np.sin(np.radians(a))
        body -= bd.Pos(x, y, z1 - 8) * bd.Cylinder(1.0, 9, align=UP)  # M2.5 self-tapping: the retainer
    for a in CUP_SCREW_ANGLES:
        x, y = RETAINER_SCREW_R * np.cos(np.radians(a)), RETAINER_SCREW_R * np.sin(np.radians(a))
        body -= bd.Pos(x, y, z_bottom - 1) * bd.Cylinder(1.0, 9, align=UP)  # M2.5 self-tapping: the cup, from below

    def rises_from(x, y, r):
        """Where the bowl's outside first reaches past a column of radius r at (x, y): below
        it, the column would stick out, so it grows out of the wall there."""
        theta, reach = float(np.arctan2(y, x)), float(np.hypot(x, y)) + r
        return next(z for z in np.arange(z_bottom, z_skin, 0.25) if B.body_outer_r(theta, z) >= reach)

    # three plate bosses, to the deck's underside
    for x, y in HB.plate_bosses():
        z_start = rises_from(x, y, PLATE_BOSS_D / 2)
        boss = bd.Pos(x, y, z_start) * bd.Cylinder(PLATE_BOSS_D / 2, B.DECK_Z[0] - z_start, align=UP)
        boss -= bd.Pos(x, y, B.DECK_Z[0] - 14) * bd.Cylinder(1.25, 15, align=UP)  # M3 self-tapping
        body += boss
    # four columns for body_top's screws, bored from below for a long screwdriver
    for x, y in L.BODY_TOP_BOSSES:
        cx, cy = B.body_point((x, y, 0))[:2]
        z_start = rises_from(cx, cy, BODY_TOP_COLUMN_D / 2)
        column = bd.Pos(cx, cy, z_start) * bd.Cylinder(BODY_TOP_COLUMN_D / 2, BODY_TOP_SCREW_TOP - z_start, align=UP)
        column -= bd.Pos(cx, cy, z_bottom) * bd.Cylinder(1.7, 200, align=UP)  # M3 x 12 up into body_top
        body += column
        # the screwdriver's way in, up through the bowl's sloping underside
        body -= bd.Pos(cx, cy, z_bottom - 1) * bd.Cylinder(3.6, BODY_TOP_SCREW_TOP - 4 - z_bottom + 1, align=UP)
    body.label = "body_down_b"
    body.color = "#f2efe8"
    body.material = PETG
    return body


@model
def bearing_retainer_b():
    """Bears down on the outer race's top: the body's weight onto the bearing (3x M2.5 x 8)."""
    r0, r1 = RETAINER_R
    z1 = L.BEARING_Z[1]
    ring = bd.Pos(0, 0, z1) * (bd.Cylinder(r1, RETAINER_T, align=UP) - bd.Cylinder(r0, 10, align=UP))
    for a in RETAINER_SCREW_ANGLES:
        x, y = RETAINER_SCREW_R * np.cos(np.radians(a)), RETAINER_SCREW_R * np.sin(np.radians(a))
        ring -= bd.Pos(x, y, z1 - 1) * bd.Cylinder(1.45, 10, align=UP)
    ring.label = "bearing_retainer_b"
    ring.color = WHITE
    ring.material = PETG
    return ring


@model
def bearing_cup_b():
    """Under the outer race, below the bowl: holds the bearing in when the body is lifted
    (3x M2.5 x 8 up into the housing)."""
    r0, r1 = RETAINER_R
    z0 = L.BEARING_Z[0]
    z_bottom = B.BODY_Z0
    cup = bd.Pos(0, 0, z0 - RETAINER_T) * bd.Cylinder(r1, z_bottom - z0 + RETAINER_T, align=UP)
    cup -= bd.Pos(0, 0, z0) * bd.Cylinder(RACE_SEAT_R, 10, align=UP)
    cup -= bd.Cylinder(r0, 100)
    for a in CUP_SCREW_ANGLES:
        x, y = RETAINER_SCREW_R * np.cos(np.radians(a)), RETAINER_SCREW_R * np.sin(np.radians(a))
        cup -= bd.Pos(x, y, z0 - RETAINER_T - 1) * bd.Cylinder(1.45, 20, align=UP)
        cup -= bd.Pos(x, y, z0 - RETAINER_T - 1) * bd.Cylinder(2.5, 1.0 + 2.0, align=UP)  # M2.5 head, sunk
    cup.label = "bearing_cup_b"
    cup.color = WHITE
    cup.material = PETG
    return cup


@model
def yaw_coupler_b():
    """Option A's coupler, reaching up to option B's higher deck."""
    a = BA.coupler_body()
    top = L.YAW_COUPLER_TOP_Z
    extra = bd.Pos(0, 0, top) * (bd.Cylinder(BA.COUPLER_R, B.DECK_Z[0] - top, align=UP) - bd.Cylinder(3.5, 200))
    body = a + extra
    import head_drive as HA

    for ang in HA.COUPLER_SCREW_ANGLES:
        x, y = HA.COUPLER_SCREW_R * np.cos(np.radians(ang)), HA.COUPLER_SCREW_R * np.sin(np.radians(ang))
        body -= bd.Pos(x, y, B.DECK_Z[0] - 7) * bd.Cylinder(1.3, 8, align=UP)
    body.label = "yaw_coupler_b"
    body.color = WHITE
    body.material = PETG
    return body


if __name__ == "__main__":
    body_down_b()
    bearing_retainer_b()
    bearing_cup_b()
    yaw_coupler_b()
