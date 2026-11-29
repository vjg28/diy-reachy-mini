"""Where every servo and drive part sits, in Pollen's world frame (mm, home pose).

The rule the whole conversion follows: each new servo's output axis is the original
Dynamixel's joint axis, and each crank ball lands where Pollen's did, so Pollen's
kinematics (and its SDK's inverse kinematics) hold unchanged.
"""

from __future__ import annotations

import numpy as np

from . import reference as R
from .servos import MG90S, MG996R

# --- the head's crank arms (printed, one design for all six) ---------------------------
BALL_STUD_HEIGHT = 4.0  # RC M3 ball stud: seating face (under its collar) to ball centre
STUD_SINK = 1.5  # the stud's collar sits in a counterbore this deep
ARM_T = 5.0  # arm thickness
HORN_RECESS = 2.0  # the stock horn's arm sits this deep in the arm's back face
# axial positions from the anchor plane (Pollen's horn face), along the joint axis:
ARM_OUTER = 7.0 - (BALL_STUD_HEIGHT - STUD_SINK)  # ball centre at +7.0, as Pollen's
ARM_BACK = ARM_OUTER - ARM_T
HORN_FACE = ARM_BACK + HORN_RECESS  # the stock horn's outer face
STEWART_CASE_TOP = HORN_FACE - MG90S.horn_face  # the servo's case top, axial

# --- the base: an MG996R fixed in the plinth, coaxial with the yaw axis ----------------
YAW_HORN_FACE_Z = 19.0  # top of the MG996R's disc horn: the case stands under the bearing
YAW_CASE_TOP_Z = YAW_HORN_FACE_Z - MG996R.horn_face
YAW_COUPLER_TOP_Z = 37.0  # the plate's deck underside

# --- the yaw bearing: a 6012ZZ deep-groove ball bearing (60 x 95 x 18) ---------------
# Any bearing shop's (Pollen's 85 x 110 x 13 thin-section costs 20x more in India). Its
# bore clears the coupler and the cables; the MG996R's case, 32.2 mm from the axis at its
# far corners, stands below it.
BEARING_Z = (13.0, 31.0)
BEARING_ID, BEARING_OD = 60.0, 95.0
BEARING_INNER_LAND_R = 35.6  # the inner ring's outside (6012: d1 ~71.3): the cap clamps inside it
BEARING_OUTER_LAND_R = 41.9  # the outer ring's inside (D1 ~83.7): the adapter presses outside it

# --- static interfaces copied from Pollen's parts (measured on its meshes) -------------
# Pollen's body_down held Pollen's 85 x 110 x 13 bearing in a pocket over a lip; the
# bearing adapter takes that bearing's place there
POCKET_R = 55.1  # the pocket's wall
POCKET_Z = (16.8, 22.6)  # the lip's top face to the wall's top
LIP_HOLE_R = 50.5  # the lip's inner edge
BODY_DOWN_FLOOR_Z = 15.8  # the turning body's lowest point
PLATE_SCREWS = [(-61.5, 0.0), (30.75, 53.26), (30.75, -53.26)]  # into body_down, z 18-26
PLATE_BOTTOM_Z = 25.2  # the bosses' shoulder; a 5.2 mm nipple stands to z 27.1
BODY_TOP_BOSSES = [(58.0, 31.5), (58.0, -31.5), (-56.8, 35.2), (-56.8, -35.2)]  # columns inside body_down
BODY_TOP_BOSS_CLEAR_R = 9.5
BODY_DOWN_INNER_R = 69.7  # the bowl's least inner radius above z 37
# Pollen's 5 W speaker, held by its flange; the tricap that clamped it is not used
SPEAKER_BODY = ((-27.8, 17.8), (-22.8, 22.8), (66.1, 88.0))  # x, y, z ranges below the flange
SPEAKER_FLANGE_Z = 88.0
# the 2" 4 ohm 5 W round speaker in its place (measured): magnet down on the tray, the
# rim 24 above the magnet's back, so the rim stands at z 90.1, inside the old speaker's envelope
SPEAKER_RIM_D = 50.0
SPEAKER_DEPTH = 24.0
SPEAKER_MAGNET = (45.0, 8.0)  # diameter, thickness

# --- option A's electronics bay (electronics.py), on the deck under the speaker tray ---------
BAY_RIGHT_X = 23.0  # its right wall's outside, 1 mm inside the arms' sweep margin (x 24)
BAY_TOP_Z = 62.95  # the speaker tray rests on its walls
# the speaker tray's four screws, at the cut triangle's corners (bosses on its walls)
BAY_TRAY_SCREWS = [(-14.0, 18.3), (-14.0, -16.8), (20.0, 36.9), (20.0, -34.3)]
# into the deck, each on open floor, clear of the parts (the bay redesign)
BAY_DECK_SCREWS = [(-1.0, -22.0), (5.0, 28.0), (12.0, -30.0), (-25.5, 1.5)]  # the last at the round tip


def yaw_servo_frame():
    return np.array([0.0, 0.0, YAW_CASE_TOP_Z]), np.array([0.0, 0.0, 1.0]), np.array([1.0, 0.0, 0.0])


def antenna_axis(side: str):
    """(anchor, outward unit): the shaft points out of the head, toward the antenna."""
    j = R.joints()[f"{side}_antenna"]
    return j.anchor, -j.axis


def antenna_servo_frame(side: str, horn_face_offset: float = 0.0):
    """The antenna servo: its horn's outer face on Pollen's anchor plane, case hanging down."""
    anchor, out = antenna_axis(side)
    origin = anchor + (horn_face_offset - MG90S.horn_face) * out
    return origin, out, np.array([0.0, 0.0, -1.0])
