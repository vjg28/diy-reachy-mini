"""The base, rebuilt around a TowerPro MG996R and a Raspberry Pi 4.

Pollen turned the body with a Dynamixel riding in it, its horn bolted to the static
foot. Here the MG996R stands still, coaxial with the yaw axis, in a plinth that also
holds the electronics; its disc horn drives the turning body through the yaw coupler
bolted under the Stewart plate. The bearing is a 6012ZZ (60 x 95 x 18): its inner race is
clamped on the static seat, its outer race carried by the turning bearing adapter, which
sits in Pollen's body_down where Pollen's 85 x 110 x 13 bearing sat.

Static: base_plinth, base_rim, base_bottom, bearing_seat, base_cap. Turning:
bearing_adapter, yaw_coupler.
"""

import build123d as bd
import numpy as np
from cadgen import materials, model

from lib import layout as L
from lib.servos import MG996R

PETG = materials("petg")
WHITE = "#e8e4da"
GREY = "#9aa0a6"


def _cyl(r, z0, z1, x=0.0, y=0.0):
    return bd.Pos(x, y, z0) * bd.Cylinder(r, z1 - z0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))


def _ring(r0, r1, z0, z1):
    return _cyl(r1, z0, z1) - _cyl(r0, z0 - 1, z1 + 1)


def _polar(r, deg):
    return r * np.cos(np.radians(deg)), r * np.sin(np.radians(deg))


def _sector(r0, r1, a0, a1, z0, z1, n=24):
    pts = [_polar(r1, a) for a in np.linspace(a0, a1, n)] + [_polar(r0, a) for a in np.linspace(a1, a0, n)]
    return bd.Pos(0, 0, z0) * bd.extrude(bd.Polygon(*pts, align=None), amount=z1 - z0)


# --- the yaw coupler: MG996R disc horn -> plate deck ------------------------------------
HORN_DISC_D = 21.0  # MG996R 25T round horn
HORN_DISC_T = 2.5
COUPLER_R = 15.0
HORN_SCREW_RADII = (7.0, 9.5)
HORN_SCREW_ANGLES = (45.0, 135.0, 225.0, 315.0)


def coupler_body():
    z0 = L.YAW_HORN_FACE_Z - HORN_DISC_T
    body = _cyl(COUPLER_R, z0, L.YAW_COUPLER_TOP_Z)
    body -= _cyl(HORN_DISC_D / 2 + 0.4, z0 - 1, L.YAW_HORN_FACE_Z)
    body -= _cyl(3.5, z0 - 1, L.YAW_COUPLER_TOP_Z + 1)  # horn screw, through the deck above
    for r in HORN_SCREW_RADII:
        for a in HORN_SCREW_ANGLES:
            body -= _cyl(1.1, z0, L.YAW_HORN_FACE_Z + 6, *_polar(r, a))  # M2.5 self-tapping, from below
    import head_drive as H

    for a in H.COUPLER_SCREW_ANGLES:
        body -= _cyl(1.3, L.YAW_COUPLER_TOP_Z - 7, L.YAW_COUPLER_TOP_Z + 1, *_polar(H.COUPLER_SCREW_R, a))
    body.label = "yaw_coupler"
    body.color = WHITE
    body.material = PETG
    return body


@model
def yaw_coupler():
    return coupler_body()


# --- the bearing: 6012ZZ, its inner race static, its outer race turning ----------------
CLEAR = 0.15  # printed bores and spigots around the bearing's steel
SEAT_R = 35.5  # the seat's ring under the inner race (to r 35.6)
SLEEVE_R0 = 27.0  # the sleeve through the bearing's bore; inside it, the cables and the coupler
LUG_R0, LUG_W = 21.5, 8.0  # the cap's screws go into three lugs inside the sleeve
LUG_ANGLES = (90.0, 180.0, 270.0)  # clear of the MG996R, so they stand on the deck
LUG_SCREW_R = 24.25
SEAT_SCREW_R = 31.5
SEAT_SCREW_ANGLES = (180.0, 270.0, 315.0)  # clear of the MG996R's case and ears
CAP_T = 2.0
CAP_R = 35.2  # inside the inner race's land: the cap never touches the turning shield
ADAPTER_SHOULDER_R = 42.3  # outside the outer race's land
ADAPTER_R = L.LIP_HOLE_R - 0.3  # the tube passes through body_down's lip
ADAPTER_COLLAR_R = L.POCKET_R - 0.25  # in body_down's pocket, where Pollen's bearing sat
ADAPTER_T = 2.0  # the shoulder over the outer race


def _servo_clearance(margin=0.5):
    """The MG996R's case and ears, grown by a margin: what the seat keeps clear of."""
    s = MG996R
    o = _servo_origin()
    case = bd.Pos(s.centre_x, 0, o[2] - s.height) * bd.Box(
        s.length + 2 * margin, s.width + 2 * margin, s.height + margin, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)
    )
    ears = bd.Pos(s.centre_x, 0, o[2] - s.tab_drop - s.tab_t) * bd.Box(
        s.tab_span + 2 * margin, s.width + 2 * margin, s.tab_t + margin, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)
    )
    return case + ears


def _servo_origin():
    o, _, _ = L.yaw_servo_frame()
    return o


def seat_body():
    """The static seat: a ring the inner race sits on, standing on the plinth's deck around
    the MG996R, and a sleeve up through the race's bore to the cap's lugs."""
    z0, z1 = L.BEARING_Z
    body = _ring(SLEEVE_R0, SEAT_R, DECK_TOP, z0)
    body += _ring(SLEEVE_R0, L.BEARING_ID / 2 - CLEAR, z0, z1 - 0.3)  # under the race's top: the cap clamps the race
    for a in LUG_ANGLES:
        body += bd.Rot(0, 0, a) * (bd.Pos((LUG_R0 + SLEEVE_R0 + 1) / 2, 0, DECK_TOP) * bd.Box(SLEEVE_R0 + 1 - LUG_R0, LUG_W, z1 - 0.3 - DECK_TOP, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)))
        body -= _cyl(1.0, z1 - 10, z1, *_polar(LUG_SCREW_R, a))  # M2.5 self-tapping
    body -= _servo_clearance()
    for a in SEAT_SCREW_ANGLES:
        x, y = _polar(SEAT_SCREW_R, a)
        body -= _cyl(1.7, DECK_TOP - 1, z0, x, y)
        body -= _cyl(3.0, z0 - 3.0, z0 + 1, x, y)  # M3 head, under the race
    body.label = "bearing_seat"
    body.color = WHITE
    body.material = PETG
    return body


@model
def bearing_seat():
    return seat_body()


def cap_body():
    """Clamps the inner race down onto the seat (3x M2.5 into the seat's lugs)."""
    z1 = L.BEARING_Z[1]
    body = _ring(SLEEVE_R0, CAP_R, z1, z1 + CAP_T)
    for a in LUG_ANGLES:
        body += bd.Rot(0, 0, a) * (bd.Pos((LUG_R0 + SLEEVE_R0 + 1) / 2, 0, z1) * bd.Box(SLEEVE_R0 + 1 - LUG_R0, LUG_W, CAP_T, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)))
        x, y = _polar(LUG_SCREW_R, a)
        body -= _cyl(1.4, z1 - 1, z1 + CAP_T + 1, x, y)
    body.label = "base_cap"
    body.color = WHITE
    body.material = PETG
    return body


@model
def base_cap():
    return cap_body()


def adapter_body():
    """Turns with the body: sits in body_down's pocket on its lip, where Pollen's bearing sat,
    and carries the 6012's outer race under its shoulder (the bearing presses in from below)."""
    z0, z1 = L.BEARING_Z
    bore = L.BEARING_OD / 2 + CLEAR
    body = _ring(bore, ADAPTER_R, z0, z1 + ADAPTER_T)
    # the collar, chamfered at 45 degrees on top: the adapter prints shoulder-down
    c0, c1 = L.POCKET_Z[0], L.POCKET_Z[1] - 0.1
    flat = c1 - c0 - (ADAPTER_COLLAR_R - ADAPTER_R)
    body += _ring(bore, ADAPTER_COLLAR_R, c0, c0 + flat)
    body += bd.Pos(0, 0, c0 + flat) * bd.Cone(ADAPTER_COLLAR_R, ADAPTER_R, c1 - c0 - flat, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)) - _cyl(bore, c0, c1 + 1)
    body += _ring(ADAPTER_SHOULDER_R, L.BEARING_OD / 2 + 0.5, z1, z1 + ADAPTER_T)
    body.label = "bearing_adapter"
    body.color = WHITE
    body.material = PETG
    return body


@model
def bearing_adapter():
    return adapter_body()


def bearing_6012():
    """The 6012ZZ, for the assembly and the fit checks (not printed)."""
    z0, z1 = L.BEARING_Z
    body = _ring(L.BEARING_ID / 2, L.BEARING_OD / 2, z0, z1)
    body -= _ring(L.BEARING_INNER_LAND_R, L.BEARING_OUTER_LAND_R, z1 - 0.3, z1 + 1)  # the shields sit in
    body -= _ring(L.BEARING_INNER_LAND_R, L.BEARING_OUTER_LAND_R, z0 - 1, z0 + 0.3)
    body.label = "bearing_6012zz"
    body.color = "#b8bcc2"
    return body


# --- the plinth: static, holds the MG996R, the seat, and the electronics -----------------
PLINTH_R = 86.0
WALL = 2.6
DECK_T = 2.5
DECK_TOP = _servo_origin()[2] - MG996R.tab_drop - MG996R.tab_t  # the MG996R's ears rest on the deck
PLINTH_TOP = 14.0  # the rim's top: 1.8 mm under the turning body
PLINTH_BOTTOM = -26.0  # 1.5 mm under the MG996R's case
BOTTOM_T = 2.5
SERVO_CLEAR = 0.3
EAR_POST_D = 9.0
EAR_PILOT = 2.6  # M3 x 16 self-tapping through the MG996R's ears
POST_DEPTH = 9.0  # the posts under the deck, for the screws' threads
BOTTOM_SCREW_R = PLINTH_R - WALL - 3.5
BOTTOM_SCREW_ANGLES = (45.0, 135.0, 225.0, 315.0)
CABLE_SLOTS = ((19.0, 27.0, 105.0, 145.0), (19.0, 27.0, 215.0, 255.0))  # r0, r1, deg from, deg to: up into the sleeve
PORT_WINDOW = (126.0, 170.0, PLINTH_BOTTOM + 8.0, PLINTH_BOTTOM + 25.0)  # Pi 4 USB/Ethernet: deg from, deg to, z from, z to
DC_JACK = (200.0, PLINTH_BOTTOM + 14.0, 11.2)  # deg, z, hole diameter: 5.5 x 2.1/2.5 panel jack


def plinth_body():
    s = MG996R
    deck_z0 = DECK_TOP - DECK_T
    body = _ring(PLINTH_R - WALL, PLINTH_R, PLINTH_BOTTOM, DECK_TOP) + _cyl(PLINTH_R - WALL / 2, deck_z0, DECK_TOP)
    # posts under the deck: the servo's ears, the seat's screws, the bottom's (and rim's) screws
    for hx, hy in s.holes():
        body += _cyl(EAR_POST_D / 2, deck_z0 - POST_DEPTH, deck_z0, hx, hy)
    for a in SEAT_SCREW_ANGLES:
        body += _cyl(4.0, deck_z0 - POST_DEPTH + 2.5, deck_z0, *_polar(SEAT_SCREW_R, a))
    for a in BOTTOM_SCREW_ANGLES:
        body += _cyl(4.5, PLINTH_BOTTOM, deck_z0, *_polar(BOTTOM_SCREW_R, a))
    # the servo drops through the deck, its ears resting on it
    body -= bd.Pos(s.centre_x, 0, -100) * bd.Box(
        s.length + 2 * SERVO_CLEAR, s.width + 2 * SERVO_CLEAR, 200, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)
    )
    for hx, hy in s.holes():
        body -= _cyl(EAR_PILOT / 2, deck_z0 - POST_DEPTH + 1, DECK_TOP + 1, hx, hy)
    for a in SEAT_SCREW_ANGLES:
        body -= _cyl(1.3, deck_z0 - POST_DEPTH + 3.5, DECK_TOP + 1, *_polar(SEAT_SCREW_R, a))
    for a in BOTTOM_SCREW_ANGLES:
        x, y = _polar(BOTTOM_SCREW_R, a)
        body -= _cyl(1.3, PLINTH_BOTTOM - 1, PLINTH_BOTTOM + 10, x, y)
        body -= _cyl(1.3, deck_z0 - 8, DECK_TOP + 1, x, y)  # the rim's screws, from above
    # cables from the electronics up into the seat's sleeve and the turning body
    for r0, r1, a0, a1 in CABLE_SLOTS:
        body -= _sector(r0, r1, a0, a1, deck_z0 - 1, DECK_TOP + 1)
    # rear: the Pi's ports, and the DC jack
    a0, a1, z0, z1 = PORT_WINDOW
    body -= _sector(PLINTH_R - WALL - 2, PLINTH_R + 2, a0, a1, z0, z1)
    a, z, d = DC_JACK
    x, y = _polar(PLINTH_R - WALL / 2, a)
    body -= bd.Pos(x, y, z) * (bd.Rot(0, 90, a) * bd.Cylinder(d / 2, 12))
    body.label = "base_plinth"
    body.color = WHITE
    body.material = PETG
    return body


@model
def base_plinth():
    return plinth_body()


RIM_TAB_D = 9.0


def rim_body():
    """The plinth's wall from its deck up to under the turning body, a print of its own so
    the plinth prints deck-down. Screwed to the deck through four tabs (M3 x 10)."""
    body = _ring(PLINTH_R - WALL, PLINTH_R, DECK_TOP, PLINTH_TOP)
    for a in BOTTOM_SCREW_ANGLES:
        x, y = _polar(BOTTOM_SCREW_R, a)
        tab = _cyl(RIM_TAB_D / 2, DECK_TOP, DECK_TOP + 3.0, x, y)
        tab += bd.Pos(x, y, DECK_TOP) * (bd.Rot(0, 0, a) * bd.Box(PLINTH_R - BOTTOM_SCREW_R, RIM_TAB_D, 3.0, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN)))
        body += tab
        body -= _cyl(1.7, DECK_TOP - 1, DECK_TOP + 4, x, y)
        body -= bd.Pos(x, y, DECK_TOP + 3.0) * bd.Cone(1.7, 3.3, 1.6, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MAX), rotation=(180, 0, 0))
    body.label = "base_rim"
    body.color = WHITE
    body.material = PETG
    return body


@model
def base_rim():
    return rim_body()


# --- the bottom: the electronics tray ---------------------------------------------------
# Raspberry Pi 4 (85 x 56), turned 180 degrees so its USB/Ethernet face the rear port
# window and its GPIO header faces the servo driver.
PI_BOARD = ((-42.5, 42.5), (12.5, 68.5))
PI_HOLES = [(39.0, 65.0), (-19.0, 65.0), (39.0, 16.0), (-19.0, 16.0)]
PI_STANDOFF_H = 6.0
PCA9685_HOLES = [(-28.0, -21.0), (28.0, -21.0), (-28.0, -40.0), (28.0, -40.0)]  # 62 x 25.4 board, 56 x 19
PCA_STANDOFF_H = 5.0
UBEC_PAD = ((-22.5, 22.5), (-78.0, -49.0))  # 8 A RC UBEC, 6.0 V out
BUCK5_PAD = ((-66.0, -43.0), (-42.0, -21.0))  # Mini560 5 V 5 A, for the Pi
FEET = [(*_polar(68.0, a),) for a in (0.0, 90.0, 180.0, 270.0)]


def bottom_body():
    z0 = PLINTH_BOTTOM - BOTTOM_T
    body = _cyl(PLINTH_R, z0, PLINTH_BOTTOM)
    for x, y in PI_HOLES:
        body += _cyl(3.2, PLINTH_BOTTOM, PLINTH_BOTTOM + PI_STANDOFF_H, x, y) - _cyl(1.1, PLINTH_BOTTOM, PLINTH_BOTTOM + PI_STANDOFF_H + 1, x, y)
    for x, y in PCA9685_HOLES:
        body += _cyl(3.0, PLINTH_BOTTOM, PLINTH_BOTTOM + PCA_STANDOFF_H, x, y) - _cyl(1.1, PLINTH_BOTTOM, PLINTH_BOTTOM + PCA_STANDOFF_H + 1, x, y)
    # low rails around the two regulators, with zip-tie slots through the floor
    for (x0, x1), (y0, y1) in (UBEC_PAD, BUCK5_PAD):
        rail = bd.Pos((x0 + x1) / 2, (y0 + y1) / 2, PLINTH_BOTTOM) * bd.Box(x1 - x0 + 4, y1 - y0 + 4, 3, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
        rail -= bd.Pos((x0 + x1) / 2, (y0 + y1) / 2, PLINTH_BOTTOM) * bd.Box(x1 - x0 + 0.6, y1 - y0 + 0.6, 10)
        body += rail
        for y in (y0 + 5, y1 - 5):
            body -= bd.Pos((x0 + x1) / 2 - 8, y, z0) * bd.Box(4.0, 2.0, 10)
            body -= bd.Pos((x0 + x1) / 2 + 8, y, z0) * bd.Box(4.0, 2.0, 10)
    # ventilation under the Pi
    for i in range(7):
        x = -30 + i * 10
        body -= bd.Pos(x, 40.0, z0) * bd.Box(4.0, 30.0, 10)
    for a in BOTTOM_SCREW_ANGLES:
        x, y = _polar(BOTTOM_SCREW_R, a)
        body -= _cyl(1.7, z0 - 1, PLINTH_BOTTOM + 1, x, y)
        body -= _cyl(3.0, z0 - 1, z0 + 1.6, x, y)  # M3 head, flush
    for x, y in FEET:
        body -= _cyl(6.2, z0 - 1, z0 + 1.0, x, y)  # 12 mm rubber feet
    body.label = "base_bottom"
    body.color = GREY
    body.material = PETG
    return body


@model
def base_bottom():
    return bottom_body()


def electronics():
    """Placeholders for the boards in the plinth, to see they fit: Raspberry Pi 4, PCA9685
    servo driver, 6 V UBEC, 5 V buck."""
    out = []
    z = PLINTH_BOTTOM + PI_STANDOFF_H
    (x0, x1), (y0, y1) = PI_BOARD
    pi = bd.Pos((x0 + x1) / 2, (y0 + y1) / 2, z) * bd.Box(x1 - x0, y1 - y0, 1.6, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    pi += bd.Pos(x0 + 10.5, (y0 + y1) / 2, z + 1.6) * bd.Box(21, 53, 16, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))  # USB/Ethernet
    pi += bd.Pos(1.0, y0 + 3.5, z + 1.6) * bd.Box(51, 5, 8.5, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))  # GPIO header
    pi.label, pi.color = "raspberry_pi_4", "#1b7f3a"
    z = PLINTH_BOTTOM + PCA_STANDOFF_H
    pca = bd.Pos(0, -30.5, z) * bd.Box(62, 25.4, 12, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    pca.label, pca.color = "pca9685_servo_driver", "#1f3f8f"
    regs = []
    for name, ((x0, x1), (y0, y1)), h in (("ubec_6v_8a", UBEC_PAD, 9.0), ("buck_5v_5a", BUCK5_PAD, 8.0)):
        r = bd.Pos((x0 + x1) / 2, (y0 + y1) / 2, PLINTH_BOTTOM) * bd.Box(x1 - x0, y1 - y0, h, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
        r.label, r.color = name, "#333333"
        regs.append(r)
    return [pi, pca, *regs]


if __name__ == "__main__":
    yaw_coupler()
    bearing_seat()
    base_cap()
    bearing_adapter()
    base_plinth()
    base_rim()
    base_bottom()
