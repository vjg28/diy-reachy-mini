"""Option B's head drive, for six TowerPro MG996R: crank arms on the 25T disc horn, the
Stewart plate and the speaker tray, in the bigger body (body_b.py).

Pollen's six-leg layout and 40 mm cranks, anchors spread 1.25x and raised, rods 113.2 mm
(lib/layout_b.py); the kinematics differ from Pollen's, so the SDK's leg geometry is
re-entered for B (see the README).
"""

import build123d as bd
import numpy as np
from cadgen import materials, model

import head_drive as HA
from lib import drive as D
from lib import layout_b as B
from lib import stewart as S
from lib.drive import UP
from lib.servos import MG996R

PETG = materials("petg")
WHITE = "#e8e4da"

HUB_R = 12.5
DISC_HORN_D = 21.0  # MG996R 25T round horn
HORN_SCREWS = [(r * np.cos(np.radians(a)), r * np.sin(np.radians(a))) for r in (7.0, 9.5) for a in (45.0, 135.0, 225.0, 315.0)]
CENTRE_HOLE_D = 6.5  # the horn's M3 centre screw head
PLATE_BOSS_R = 86.0  # body_down_b's three plate bosses, between the servo pairs
PLATE_BOSS_ANGLES = (0.0, 120.0, 240.0)

SPEC = D.DriveSpec(
    legs=S.legs_b,
    servo=MG996R,
    case_top=B.CASE_TOP,
    sweep_r=HA.CRANK + HA.TIP_R + 2.0,
    sweep_axial=(B.ARM_BACK - HA.TIP_BOSS_BACK - 1.5, 7.0 + 6.5),
    deck_z=B.DECK_Z,
    deck_r=B.body_inner_r(B.DECK_Z[1]) - 1.2,
    clear_columns=tuple((*B.body_point((x, y, 0))[:2], 12.0) for x, y in HA.L.BODY_TOP_BOSSES),
    speaker=(HA.L.SPEAKER_BODY[0], HA.L.SPEAKER_BODY[1], (B.SPEAKER_BOTTOM_Z, B.SPEAKER_BOTTOM_Z + 21.9)),
    ear_pilot=3.4,  # M4 self-tapping through the MG996R's 4.4 mm ears
    wall_t=7.0,
)


def plate_bosses():
    return [(PLATE_BOSS_R * np.cos(np.radians(a)), PLATE_BOSS_R * np.sin(np.radians(a))) for a in PLATE_BOSS_ANGLES]


@model
def crank_arm_b():
    z0 = B.ARM_BACK - 0.01
    horn = bd.Pos(0, 0, z0) * bd.Cylinder(DISC_HORN_D / 2 + 0.3, B.HORN_RECESS + 0.01, align=UP)
    arm = HA.arm_body(HUB_R, B.ARM_BACK, B.ARM_OUTER, B.STUD_SINK, horn, HORN_SCREWS, CENTRE_HOLE_D)
    arm.label = "crank_arm_b"
    return arm


def servo_location(leg):
    return D.servo_location(SPEC, leg)


@model
def stewart_plate_b():
    body = D.plate_body(SPEC, plate_bosses(), head_d=6.2, clear_d=3.4)
    body.label = "stewart_plate_b"
    body.color = WHITE
    body.material = PETG
    return body


@model
def speaker_tray_b():
    tray = D.speaker_tray_body(SPEC)
    tray.label = "speaker_tray_b"
    tray.color = WHITE
    tray.material = PETG
    return tray


if __name__ == "__main__":
    crank_arm_b()
    stewart_plate_b()
    speaker_tray_b()
