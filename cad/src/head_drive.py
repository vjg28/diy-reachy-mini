"""Option A's head drive, for six TowerPro MG90S: crank arms, the Stewart plate, its
spacers and the speaker tray.

Every MG90S output shaft lies on Pollen's joint axis and every crank ball lands where
Pollen's did (40 mm crank, 7 mm off the horn plane), so the head's kinematics, and
Pollen's SDK inverse kinematics, are unchanged.

All parts are modelled where they sit in the robot (Pollen's frame, mm); print_a.py lays
each one flat for printing.
"""

import build123d as bd
import numpy as np
from cadgen import materials, model

from lib import drive as D
from lib import layout as L
from lib import stewart as S
from lib.drive import UP, prism
from lib.servos import MG90S

PETG = materials("petg")
WHITE = "#e8e4da"

# crank arm
CRANK = 40.0
HUB_R = 8.0
TIP_R = 5.5
CENTRE_HOLE_D = 5.0  # horn screw access
HORN_HUB_R = 3.9  # MG90S single-arm horn: hub, and its arm tapering to the tip
HORN_TIP_R = 2.3
HORN_ARM_LEN = 16.0
HORN_CLEARANCE = 0.25
HORN_SCREW_RADII = (9.5, 13.5)  # through the arm into the horn's holes, M2 self-tapping
HORN_SCREW_D = 2.2
BALL_HOLE_D = 3.2
STUD_COLLAR_D = 6.8  # counterbore for the ball stud's collar
TIP_BOSS_BACK = 3.0  # the tip boss stands proud of the back face, for the stud's thread
NUT_AF, NUT_DEPTH = 5.8, 2.6  # M3 nut trap under the tip boss

SPEC = D.DriveSpec(
    legs=S.legs,
    servo=MG90S,
    case_top=L.STEWART_CASE_TOP,
    sweep_r=CRANK + TIP_R + 2.0,
    sweep_axial=(L.ARM_BACK - TIP_BOSS_BACK - 1.5, 7.0 + 6.5),  # tip boss back .. far side of the rod-end socket
    deck_z=(L.YAW_COUPLER_TOP_Z, L.YAW_COUPLER_TOP_Z + 4.0),
    deck_r=L.BODY_DOWN_INNER_R - 1.2,
    clear_columns=tuple((x, y, L.BODY_TOP_BOSS_CLEAR_R) for x, y in L.BODY_TOP_BOSSES),
    speaker=L.SPEAKER_BODY,
    speaker_magnet=L.SPEAKER_MAGNET,
    # only the slot over the foot's cable tunnel (215 deg): the bundle from the base comes up
    # there; the V1 build left the other three (30, 150, 270 deg) unused, so the deck is whole
    cable_slots=((215.0, 24.0),),
    speaker_post_angles=(),  # the electronics bay's walls carry the speaker tray
    # the V1 build's walls were thin: 8 mm (grown toward the deck edge, the servo ears' face
    # unchanged, so the ear screws bite 8 mm) and 3 mm wider beside each servo
    wall_t=8.0,
    wall_side=7.0,
    # the yaw coupler's three M2.5 x 8 from the top: the head 2.5 mm down, so the tip stops
    # 0.5 mm short of the coupler's 6 mm pilots (an M3 x 10 came out of the coupler's bottom)
    coupler_clear_d=2.9,
    coupler_head_d=5.0,
    coupler_head_depth=2.5,
)
DECK_Z = SPEC.deck_z
COUPLER_SCREW_R, COUPLER_SCREW_ANGLES = SPEC.coupler_screw_r, SPEC.coupler_screw_angles


def arm_body(hub_r, arm_back, arm_outer, stud_sink, horn_cut, horn_screws, centre_hole_d):
    """A crank arm in its frame (see drive.arm_location): the stock horn let into its back
    face, an M3 ball stud at the crank radius, its collar sunk, a nut trapped under it."""
    arm = (
        bd.Pos(0, 0, arm_back) * bd.Cylinder(hub_r, arm_outer - arm_back, align=UP)
        + prism([(0, hub_r), (CRANK, TIP_R), (CRANK, -TIP_R), (0, -hub_r)], arm_back, arm_outer - arm_back)
        + bd.Pos(CRANK, 0, arm_back) * bd.Cylinder(TIP_R, arm_outer - arm_back, align=UP)
    )
    arm -= horn_cut
    arm -= bd.Cylinder(centre_hole_d / 2, 40)
    for x, y in horn_screws:
        arm -= bd.Pos(x, y, 0) * bd.Cylinder(HORN_SCREW_D / 2, 40)
    tip_back = arm_back - TIP_BOSS_BACK
    arm += bd.Pos(CRANK, 0, tip_back) * bd.Cylinder(TIP_R, TIP_BOSS_BACK, align=UP)
    arm -= bd.Pos(CRANK, 0, 0) * bd.Cylinder(BALL_HOLE_D / 2, 40)
    arm -= bd.Pos(CRANK, 0, arm_outer - stud_sink) * bd.Cylinder(STUD_COLLAR_D / 2, stud_sink + 1, align=UP)
    arm -= bd.Pos(CRANK, 0, tip_back) * bd.extrude(bd.RegularPolygon(NUT_AF / np.sqrt(3), 6, major_radius=True), amount=NUT_DEPTH)
    arm.color = WHITE
    arm.material = PETG
    return arm


def crank_arm_body():
    c = HORN_CLEARANCE
    z0 = L.ARM_BACK - 0.01
    horn = (
        bd.Pos(0, 0, z0) * bd.Cylinder(HORN_HUB_R + c, L.HORN_RECESS, align=UP)
        + bd.Pos(HORN_ARM_LEN, 0, z0) * bd.Cylinder(HORN_TIP_R + c, L.HORN_RECESS, align=UP)
        + prism([(0, HORN_HUB_R + c), (HORN_ARM_LEN, HORN_TIP_R + c), (HORN_ARM_LEN, -HORN_TIP_R - c), (0, -HORN_HUB_R - c)], z0, L.HORN_RECESS + 0.01)
    )
    arm = arm_body(HUB_R, L.ARM_BACK, L.ARM_OUTER, L.STUD_SINK, horn, [(r, 0) for r in HORN_SCREW_RADII], CENTRE_HOLE_D)
    arm.label = "crank_arm"
    return arm


@model
def crank_arm():
    return crank_arm_body()


arm_location = D.arm_location


def servo_location(leg):
    return D.servo_location(SPEC, leg)


# --- the plate, fixed through three L-shaped spacers --------------------------------------
SPACER_D = 9.0
SPACER_TAB = 8.5  # inboard from the boss to the deck's screw, clear of wall and sweep
SPACER_TAB_T = 4.0
SPACER_NIPPLE_D = 5.8  # body_down's bosses end in a 5.2 mm nipple, 2.0 mm proud of their shoulder
SPACER_NIPPLE_H = 2.4
SPACER_SCREW = 10.0  # M2.5 x 10 down the column into the boss
SPACER_BITE = 6.5  # of it into the boss, below the nipple's top
SPACER_HEAD_D = 5.0  # the counterbore: an M2.5 socket head is 4.5


def _tab_screw(x, y):
    r = np.hypot(x, y)
    return x * (r - SPACER_TAB) / r, y * (r - SPACER_TAB) / r


# a buttress at each cradle wall's outer end, on the arm side, from the deck up the wall's
# face: clear of every arm's sweep, the servos and the deck's edge (checked)
BUTTRESS = (8.0, 15.0, 4.0)  # out along the deck, up the wall, thick
PAIRS = {0: 1, 1: 0, 2: 3, 3: 2, 4: 5, 5: 4}  # the two servos sharing a wall


def buttress(legs, i):
    s = MG90S
    leg, sib = legs[i], legs[PAIRS[i]]
    loc = servo_location(leg)
    side = -np.sign((loc.inverse() * bd.Pos(*sib.anchor)).position.Y)  # away from the sibling
    half_y = s.width / 2 + SPEC.wall_side
    dep, up, t = BUTTRESS
    y0 = half_y if side > 0 else -half_y + t  # extruded toward -Y by t
    ear = -(s.tab_drop + s.tab_t)
    deck_x = float(leg.anchor[2]) - DECK_Z[1]  # servo +X is world down
    # plane x: toward the arm (servo +Z); plane y: up (servo -X)
    plane = bd.Plane(origin=(deck_x + 0.5, y0, ear - 0.01), x_dir=(0, 0, 1), z_dir=(0, -1, 0))
    return loc * bd.extrude(plane * bd.Polygon((0, 0), (dep, 0), (0, up), align=None), amount=t)


def plate_body():
    # every body_down boss lies under a cradle wall, so each spacer is screwed down first
    # and the deck is screwed to the spacer's tab, inboard of the wall
    body = D.plate_body(SPEC, [_tab_screw(x, y) for x, y in L.PLATE_SCREWS], head_d=5.8, clear_d=2.9)
    legs = SPEC.legs()
    for i in range(len(legs)):
        body += buttress(legs, i)
    body &= bd.Cylinder(SPEC.deck_r, 400)  # the thicker walls' back corners trimmed flush with the deck's edge
    for x, y in L.BAY_DECK_SCREWS:  # the electronics bay's M2.5 self-tapping screws
        body -= bd.Pos(x, y, DECK_Z[0] - 1) * bd.Cylinder(1.0, 10, align=UP)
    body.label = "stewart_plate"
    body.color = WHITE
    body.material = PETG
    return body


@model
def stewart_plate():
    return plate_body()


SPEAKER_RING_WALL = 1.5  # round on top: just what the magnet needs
TRAY_FRAME_W = 5.0  # square underneath: a frame on the bay's wall tops (its 3 mm walls + 2)


@model
def speaker_tray():
    """Round on top, square underneath: the speaker's magnet sits in a ring on a round floor, and
    a frame following the electronics bay's four sides (a strip bridges its open apex) rests on
    the bay's wall tops; four M2.5 x 10 from the top into the bay's corner bosses."""
    import electronics as E  # the bay's outline; electronics imports this module

    (x0, x1), (y0, y1), (z_bottom, _) = SPEC.speaker
    cx, cy, floor_top = (x0 + x1) / 2, (y0 + y1) / 2, z_bottom - 0.1
    z0, t = floor_top - D.SPEAKER_TRAY_T, D.SPEAKER_TRAY_T
    md, mt = L.SPEAKER_MAGNET
    r_in = md / 2 + D.SPEAKER_CLEAR
    r_out = r_in + SPEAKER_RING_WALL
    outer = E._outline()
    apex = E._up(outer, z0, t) & (bd.Pos(E.APEX_CUT + 1.0, 0, z0) * bd.Box(4.0, 200, t, align=UP))
    tray = E._up(outer - E._outline(E.WALL_T + 2.0), z0, t) + apex
    tray += bd.Pos(cx, cy, z0) * bd.Cylinder(r_out, t, align=UP)
    tray += bd.Pos(cx, cy, floor_top) * bd.Cylinder(r_out, mt, align=UP)
    tray -= bd.Pos(cx, cy, floor_top) * bd.Cylinder(r_in, 40, align=UP)
    tray &= E._up(outer, z0 - 1, 40) + bd.Pos(cx, cy, z0 - 1) * bd.Cylinder(r_out, 40, align=UP)
    tray -= bd.Pos(cx, cy, z0 - 1) * bd.Cylinder(md / 2 - 6, 40, align=UP)  # the magnet's back vent
    # a zip tie each side, through the ring and up a groove beside the magnet, over the basket's spoke
    for a in (0.0, 180.0):
        for dy in (-6.0, 6.0):
            place = bd.Location((cx, cy, 0), (0, 0, a))
            tray -= place * bd.Pos(r_in + SPEAKER_RING_WALL / 2, dy, floor_top + 2.5) * bd.Box(SPEAKER_RING_WALL + 2, 4.0, 2.0)
            tray -= place * bd.Pos(r_in, dy, floor_top + 1.5) * bd.Box(2.6, 4.0, 40, align=UP)
    for x, y in L.BAY_TRAY_SCREWS:
        tray += bd.Pos(x, y, z0) * bd.Cylinder(E.BOSS_D / 2, t, align=UP)
        tray -= bd.Pos(x, y, z0 - 1) * bd.Cylinder(1.4, 30, align=UP)
        if np.hypot(x - cx, y - cy) < r_out + 2.7:  # under the magnet: the head sunk 2 mm
            tray -= bd.Pos(x, y, floor_top - 2.0) * bd.Cylinder(2.7, 30, align=UP)
    for leg in SPEC.legs():
        tray -= D.sweep(SPEC, leg)
    tray.label = "speaker_tray"
    tray.color = WHITE
    tray.material = PETG
    return tray


def spacer_location(x, y) -> bd.Location:
    """A spacer's frame: on the boss at the plate's bottom, +X pointing at the yaw axis."""
    return bd.Location((x, y, L.PLATE_BOTTOM_Z), (0, 0, np.degrees(np.arctan2(-y, -x))))


@model
def plate_spacer():
    """Lifts the deck onto body_down's bosses (print three). Screw it down first (M2.5 x 10
    through the column, its head deep in the counterbore so 6.5 mm bites into the boss), then
    screw the deck to its tab."""
    h = DECK_Z[0] - L.PLATE_BOTTOM_Z
    # the column stands on the boss's shoulder; the boss's 5.2 mm nipple locates it
    spacer = bd.Cylinder(SPACER_D / 2, h, align=UP)
    spacer -= bd.Cylinder(SPACER_NIPPLE_D / 2, 2 * SPACER_NIPPLE_H)
    tab = bd.Pos(SPACER_TAB / 2, 0, h - SPACER_TAB_T) * bd.Box(SPACER_TAB, SPACER_D, SPACER_TAB_T, align=UP)
    tab += bd.Pos(SPACER_TAB, 0, h - SPACER_TAB_T) * bd.Cylinder(SPACER_D / 2, SPACER_TAB_T, align=UP)
    spacer += tab
    spacer -= bd.Cylinder(1.45, 3 * h)
    seat = 1.9 + SPACER_SCREW - SPACER_BITE  # the nipple's top stands 1.9 above the shoulder
    spacer -= bd.Pos(0, 0, seat) * bd.Cylinder(SPACER_HEAD_D / 2, h, align=UP)
    spacer -= bd.Pos(SPACER_TAB, 0, h - SPACER_TAB_T - 1) * bd.Cylinder(1.1, 10, align=UP)
    spacer.label = "plate_spacer"
    spacer.color = WHITE
    spacer.material = PETG
    return spacer


if __name__ == "__main__":
    crank_arm()
    plate_spacer()
    stewart_plate()
    speaker_tray()
