"""The antennas, rebuilt for two TowerPro MG90S.

Each holder screws into head_back's three original bosses (their screw axes measured on
Pollen's mesh, all along world X) and carries an MG90S whose output shaft is Pollen's
antenna axis. The interface fits the MG90S's double-arm horn and takes Pollen's
antenna_body unchanged. The right side is the left mirrored across the head's XZ plane.
"""

import build123d as bd
import numpy as np
from cadgen import materials, model

from lib import layout as L
from lib.servos import MG90S, ear_holes, frame_location, pocket

PETG = materials("petg")
WHITE = "#e8e4da"

# head_back's bosses for the left holder: screw axis point, and the boss face (x) the pad meets
# and the pad diameter that clears the shell around it (a rib passes 2.65 mm from the third)
LEFT_BOSSES = [
    ((-42.82, 30.04, 210.08), -36.5, 6.5),
    ((-26.56, 62.52, 199.07), -22.5, 6.5),
    ((-27.65, 43.02, 235.07), -22.5, 5.0),
]
PAD_T = 3.0
PAD_GAP = 0.3
PAD_HOLE = 2.7  # M2.5 clearance; head_back's bosses take it self-tapping
STRUT_D = 6.0
CRADLE_T = 4.0
CRADLE_SIDE = 6.5  # wide enough that the struts land clear of the servo's ears

# interface, along the antenna axis (out of the head), 0 = Pollen's horn plane
IF_R = 8.7  # passes through head_back's 18.8 mm opening, as Pollen's did
HORN_FACE = -1.0  # the MG90S horn's outer face
IF_BACK = HORN_FACE - 2.0  # the horn's arm sits in a 2 mm recess
IF_FRONT = 4.9  # just under antenna_body's floor (Pollen's interface reached 5.6 around it)
HORN_HUB_R = 3.9
HORN_TRIM_R = 7.5  # cut the double-arm horn down to 15 mm across
HORN_ARM_HALF_W = 2.6
HORN_SCREW_R = 5.5  # drill the horn's arms here (1.5 mm) through the interface: M2 x 6
BODY_POCKET = (2.9, 7.7, 2.0)  # antenna_body's tube: inner r, outer r, pocket floor
BODY_PILOT = 2.2


def servo_location(side: str) -> bd.Location:
    return frame_location(*L.antenna_servo_frame(side, HORN_FACE))


def _left_holder():
    s = MG90S
    loc = servo_location("left")
    ear_plane = -(s.tab_drop + s.tab_t)
    half_y = s.width / 2 + CRADLE_SIDE
    x0 = s.centre_x - s.tab_span / 2  # flush with the upper ear: head_back's shell is just above
    x1 = s.centre_x + s.tab_span / 2 + 2.0
    plate = bd.Pos((x0 + x1) / 2, 0, ear_plane - CRADLE_T / 2) * bd.Box(x1 - x0, 2 * half_y, CRADLE_T)
    body = loc * plate
    # three pads on head_back's bosses, each joined to the cradle by a strut
    anchors = [loc * bd.Location((x, y, ear_plane - CRADLE_T / 2)) for x in (x0 + 3, x1 - 3) for y in (-half_y + 3.0, half_y - 3.0)]
    anchor_pts = [np.array(a.position.to_tuple()) for a in anchors]
    for (cx, cy, cz), face_x, pad_d in LEFT_BOSSES:
        pad = bd.Pos(face_x + PAD_GAP, cy, cz) * bd.Rot(0, 90, 0) * bd.Cylinder(pad_d / 2, PAD_T, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
        body += pad
        # the strut leaves the pad's inner face, never back toward the shell
        start = np.array([face_x + PAD_GAP + PAD_T - 0.5, cy, cz])
        ahead = [p for p in anchor_pts if p[0] > start[0] + 1.0] or anchor_pts
        end = min(ahead, key=lambda p: np.linalg.norm(p - start))
        d = end - start
        length = float(np.linalg.norm(d))
        strut = bd.Solid.make_cylinder(min(STRUT_D, pad_d) / 2, length, bd.Plane(origin=tuple(start), z_dir=tuple(d / length)))
        body += strut
    body -= loc * (pocket(s, depth_below=CRADLE_T + 30) + ear_holes(s, depth=CRADLE_T, pilot=1.8))
    for (cx, cy, cz), face_x, _ in LEFT_BOSSES:
        body -= bd.Pos(face_x - 1, cy, cz) * bd.Rot(0, 90, 0) * bd.Cylinder(PAD_HOLE / 2, 40, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    # keep clear of the horn, the interface and the antenna as they turn
    anchor, out = L.antenna_axis("left")
    clear = frame_location(anchor, out, (0, 0, -1)) * bd.Pos(0, 0, IF_BACK - 1.5) * bd.Cylinder(
        HORN_TRIM_R + 1.5, 30, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)
    )
    body -= clear
    return body


@model
def antenna_holder_left():
    body = _left_holder()
    body.label = "antenna_holder_left"
    body.color = WHITE
    body.material = PETG
    return body


@model
def antenna_holder_right():
    body = bd.mirror(_left_holder(), about=bd.Plane.XZ)
    body.label = "antenna_holder_right"
    body.color = WHITE
    body.material = PETG
    return body


def _z(r, z0, z1, x=0.0, y=0.0):
    return bd.Pos(x, y, z0) * bd.Cylinder(r, z1 - z0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))


def interface_body():
    """In the antenna frame: +Z out of the head along the shaft, z = 0 Pollen's horn plane."""
    body = _z(IF_R, IF_BACK, IF_FRONT)
    c = 0.25
    horn = bd.extrude(
        bd.Circle(HORN_HUB_R + c) + bd.Rectangle(2 * (HORN_TRIM_R + c), 2 * (HORN_ARM_HALF_W + c)),
        amount=HORN_FACE - IF_BACK,
    )
    body -= bd.Pos(0, 0, IF_BACK - 0.01) * horn
    body -= _z(2.6, IF_BACK - 1, HORN_FACE + 1.3)  # the horn's centre screw head
    r0, r1, floor = BODY_POCKET
    body -= _z(r1, floor, IF_FRONT + 1) - _z(r0, floor - 1, IF_FRONT + 2)  # antenna_body's tube
    body -= _z(BODY_PILOT / 2, HORN_FACE + 2.0, IF_FRONT + 1)  # antenna_body's centre screw
    for x in (-HORN_SCREW_R, HORN_SCREW_R):
        body -= _z(1.1, IF_BACK - 1, floor, x=x)  # M2 into the horn's arms
        body -= _z(2.1, floor - 1.6, floor + 0.1, x=x)  # their heads, below the tube
    body.label = "antenna_interface"
    body.color = WHITE
    body.material = PETG
    return body


@model
def antenna_interface():
    return interface_body()


def interface_location(side: str) -> bd.Location:
    anchor, out = L.antenna_axis(side)
    return frame_location(anchor, out, (0, 0, -1))


if __name__ == "__main__":
    antenna_holder_left()
    antenna_holder_right()
    antenna_interface()
