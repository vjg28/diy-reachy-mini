"""Option A's base: a short dark foot tucked under the body, as Pollen's, with an MG90S
turning the body from inside the 6012ZZ's bore.

Nothing else lives in the base. The electronics ride in the turning body, so the foot holds
only the yaw servo, the bearing's static seat and the back panel: USB-C to the laptop, the
5 V DC jack and the power switch. The MG90S's far corner is 23.2 mm from the axis, inside the
seat's 27 mm sleeve, so it stands within the bearing and the foot needs Pollen's height.
The bearing adapter is base.py's, shared with option B.

The cables cross from the foot to the turning body inside the bearing's bore, in the ring
between the coupler (r 19.5) and the sleeve: so the bearing's cap screws into a ledge at the
sleeve's top, over the servo, not into lugs across that ring, and the cables can wind round
the coupler through the body's whole turn.

Static: foot, base_cap_a. Turning: bearing_adapter (base.py), yaw_coupler_a.
"""

import build123d as bd
import numpy as np
from cadgen import materials, model

import base as B
import head_drive as H
from base import _cyl, _polar, _ring
from lib import layout as L
from lib.servos import MG90S

PETG = materials("petg")
WHITE = B.WHITE
DARK = "#2a2a2e"
UP = (bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)

# --- the yaw servo: an MG90S standing in the seat's sleeve, its shaft on the yaw axis -----
YAW_HORN_FACE_Z = 31.0  # the stock single-arm horn's outer face
YAW_CASE_TOP_Z = YAW_HORN_FACE_Z - MG90S.horn_face
YAW_EARS_Z = YAW_CASE_TOP_Z - MG90S.tab_drop - MG90S.tab_t  # the ears' underside, on their posts


def yaw_servo_frame():
    """The case runs toward +X (the front) from the shaft; its cable leaves the -X end, by the shaft."""
    return np.array([0.0, 0.0, YAW_CASE_TOP_Z]), np.array([0.0, 0.0, 1.0]), np.array([1.0, 0.0, 0.0])


def _servo_clearance(margin=0.4):
    s = MG90S
    case = bd.Pos(s.centre_x, 0, YAW_CASE_TOP_Z - s.height - margin) * bd.Box(
        s.length + 2 * margin, s.width + 2 * margin, s.height + 2 * margin, align=UP
    )
    ears = bd.Pos(s.centre_x, 0, YAW_EARS_Z) * bd.Box(s.tab_span + 2 * margin, s.width + 2 * margin, s.tab_t + margin, align=UP)
    return case + ears


# --- the yaw coupler: MG90S single-arm horn -> the Stewart plate's deck ------------------
COUPLER_R = 19.5  # around the horn's arm: inside the seat's lugs (r 21.5)
COUPLER_NECK_R = 15.0
COUPLER_NECK_Z = 33.0


def coupler_body():
    z0 = YAW_HORN_FACE_Z - L.HORN_RECESS
    body = _cyl(COUPLER_R, z0, COUPLER_NECK_Z) + _cyl(COUPLER_NECK_R, COUPLER_NECK_Z, L.YAW_COUPLER_TOP_Z)
    c = H.HORN_CLEARANCE
    hub = _cyl(H.HORN_HUB_R + c, z0 - 1, YAW_HORN_FACE_Z)
    tip = _cyl(H.HORN_TIP_R + c, z0 - 1, YAW_HORN_FACE_Z, H.HORN_ARM_LEN, 0)
    web = bd.Pos(0, 0, z0 - 1) * bd.extrude(
        bd.Polygon((0, H.HORN_HUB_R + c), (H.HORN_ARM_LEN, H.HORN_TIP_R + c), (H.HORN_ARM_LEN, -H.HORN_TIP_R - c), (0, -H.HORN_HUB_R - c), align=None),
        amount=YAW_HORN_FACE_Z - z0 + 1,
    )
    body -= hub + tip + web
    body -= _cyl(H.CENTRE_HOLE_D / 2, z0 - 1, L.YAW_COUPLER_TOP_Z + 1)  # the horn's screw, through the deck above
    for r in H.HORN_SCREW_RADII:
        body -= _cyl(H.HORN_SCREW_D / 2 - 0.3, z0 - 1, YAW_HORN_FACE_Z + 6, r, 0)  # M2 self-tapping, through the horn from below
    for a in H.COUPLER_SCREW_ANGLES:
        body -= _cyl(1.05, L.YAW_COUPLER_TOP_Z - 6, L.YAW_COUPLER_TOP_Z + 1, *_polar(H.COUPLER_SCREW_R, a))  # M2.5 x 8 from the deck's top: 4 mm into the coupler
    body.label = "yaw_coupler_a"
    body.color = WHITE
    body.material = PETG
    return body


@model
def yaw_coupler_a():
    return coupler_body()


# --- the bearing's cap: clamps the inner race, screwed into the sleeve's ledge -------------
LEDGE_R = 24.5  # the sleeve's bore, floor to top: clears the servo's ears (r 23.7) and holds the cap screws
CAP_SCREW_R = 27.2  # M2.5 self-tapping, in the ledge
CAP_SCREW_ANGLES = (90.0, 210.0, 330.0)


def cap_body():
    z1 = L.BEARING_Z[1]
    body = _ring(LEDGE_R, B.CAP_R, z1, z1 + B.CAP_T)
    for a in CAP_SCREW_ANGLES:
        body -= _cyl(1.4, z1 - 1, z1 + B.CAP_T + 1, *_polar(CAP_SCREW_R, a))
    body.label = "base_cap_a"
    body.color = WHITE
    body.material = PETG
    return body


@model
def base_cap_a():
    return cap_body()


# --- the foot: floor, wall, the bearing's seat, the servo's posts, the back panel ---------
FLOOR_Z = (-4.0, -1.5)
FOOT_TOP = 14.0  # 1.8 mm under the turning body
FOOT_R = (59.0, 62.5)  # the wall's outside at the floor and at the top: flared, as Pollen's foot
WALL = 2.6
EAR_POST = (5.0, 7.0)  # along X, across Y
EAR_PILOT = 1.6  # the MG90S's M2 self-tapping screws
CABLE_POST_W = 10.0  # the lead-end post across Y: two legs either side of the wire slot
WIRE_SLOT = (5.5, 9.0)  # width, top z: the MG90S's lead leaves its shaft-end face ~5 mm up (photo), under the post's bridge
CABLE_PILOT_DEPTH = 6.0  # the bridged post's pilot stops 1.2 above the slot
CABLE_TUNNEL = (215.0, 14.0, 9.0)  # deg, width, height: under the seat into the sleeve
FEET = [_polar(50.0, a) for a in (45.0, 135.0, 225.0, 315.0)]  # 12 mm rubber feet

# the back panel: a flat face let into the wall at the rear (-X), the robot facing +X.
# Sizes measured on the parts.
PANEL_X = -57.0  # the panel's outer face
PANEL_T = 4.5
PANEL_HALF_W = 23.0
PANEL_Z = (-1.0, 12.5)  # the recess the panel sits in: the DC jack's 13 mm flange fits it
USB_C = (9.0, 6.0, 9.6, 3.9)  # y, z, slot width, height: Upside Down Labs breakout, socket 9 x 3
USB_MOUTH = (13.5, 7.5, 1.0)  # outside, for the plug's overmould: width, height, the lip left
USB_BOARD = (20.0, 13.0, 1.6)  # along the panel, inward, thick; the socket flush with its front edge
USB_HOLES = (16.0, 2.5)  # M2, pitch along the front edge, in from that edge (estimated)
DC_JACK = (-10.0, 5.75, 12.3, 16.0)  # y, z, hole (thread 12), the nut across corners
# the KCD11 rocker on a flat of its own: its clips grip 3 mm and the panel is 4.5
SWITCH_ANGLE = 228.0
SWITCH_FACE = 58.5  # the flat's distance from the axis
SWITCH_T = 2.8
SWITCH_HALF_W = 9.0
SWITCH = (12.3, 8.3, 5.75)  # cut-out width, height (body 12 x 8, bezel 14 x 11), z


def _cone_solid(r0, r1, z0, z1):
    return bd.Pos(0, 0, z0) * bd.Cone(r0, r1, z1 - z0, align=UP)


def _outside(z0, z1):
    """The foot's outer flare between two heights."""
    (ra, rb), (za, zb) = FOOT_R, (FLOOR_Z[0], FOOT_TOP)
    r = lambda z: ra + (rb - ra) * (z - za) / (zb - za)
    return _cone_solid(r(z0), r(z1), z0, z1)


def _along_x(x0, x1, y, z, d):
    return bd.Pos(x0, y, z) * (bd.Rot(0, 90, 0) * bd.Cylinder(d / 2, x1 - x0, align=UP))


def _flat(face, t, half_w, floor_top):
    """A flat let into the wall at -X: (the block it is cut from, the recess in front of it)."""
    z0, z1 = PANEL_Z
    block = bd.Pos(-face - 10, 0, floor_top) * bd.Box(10 + t, 2 * half_w + 6, FOOT_TOP - floor_top, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN))
    recess = bd.Pos(-face, 0, z0) * bd.Box(20, 2 * half_w, z1 - z0, align=(bd.Align.MAX, bd.Align.CENTER, bd.Align.MIN))
    return block, recess


def foot_body():
    z_floor, floor_top = FLOOR_Z
    zs, ze = L.BEARING_Z
    outer = _outside(z_floor, FOOT_TOP)
    inner = _cone_solid(FOOT_R[0] - WALL, FOOT_R[1] - WALL, floor_top, FOOT_TOP + 0.01)
    body = outer - inner
    # the bearing's seat: a ring under the inner race, a sleeve up through its bore, thick enough
    # inside for the cap's screws
    body += _ring(B.SLEEVE_R0, B.SEAT_R, floor_top, zs)
    body += _ring(B.SLEEVE_R0, L.BEARING_ID / 2 - B.CLEAR, zs, ze - 0.3)
    body += _ring(LEDGE_R, B.SLEEVE_R0 + 0.01, floor_top, ze - 0.3)  # one bore from the floor up: nothing overhangs
    for a in CAP_SCREW_ANGLES:
        body -= _cyl(1.0, ze - 7, ze, *_polar(CAP_SCREW_R, a))
    # the MG90S's posts, up from the floor under its ears
    # the lead leaves the shaft's end (-X): that post is wider and stands on two legs, the lead
    # running out under its bridge into the open sleeve; the far end's post is plain
    lead_end = MG90S.centre_x - MG90S.length / 2
    post_x = EAR_POST[0]
    for hx, hy in MG90S.holes():
        w = CABLE_POST_W if hx < lead_end else EAR_POST[1]
        body += bd.Pos(hx, hy, floor_top) * bd.Box(post_x, w, YAW_EARS_Z - floor_top, align=UP)
    body -= _servo_clearance()
    w, z1 = WIRE_SLOT
    x0 = MG90S.holes()[0][0] - post_x / 2 - 3
    body -= bd.Pos(x0, 0, floor_top - 0.1) * bd.Box(lead_end + 1 - x0, w, z1 - floor_top + 0.1, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN))
    for hx, hy in MG90S.holes():
        depth = CABLE_PILOT_DEPTH if hx < lead_end else 8
        body -= _cyl(EAR_PILOT / 2, YAW_EARS_Z - depth, YAW_EARS_Z + 1, hx, hy)
    # the cables' way from the panel, under the seat, into the sleeve and up to the turning body
    a, w, h = CABLE_TUNNEL
    body -= bd.Rot(0, 0, a) * (bd.Pos((LEDGE_R + B.SEAT_R) / 2, 0, floor_top) * bd.Box(B.SEAT_R - LEDGE_R + 2, w, h, align=UP))
    # the back panel: a block behind the wall, cut flat at PANEL_X and pierced for the ports
    block, recess = _flat(-PANEL_X, PANEL_T, PANEL_HALF_W, floor_top)
    body += block & outer
    body -= recess
    inner_face = PANEL_X + PANEL_T
    # USB-C: the board lies flat behind the panel, its socket against the panel's back; a
    # mouth from outside leaves a 1 mm lip, so the plug's overmould goes in and the plug seats
    y, z, w, h = USB_C
    mw, mh, lip = USB_MOUTH
    body -= bd.Pos(PANEL_X - 10, y, z) * (bd.Rot(0, 90, 0) * bd.extrude(bd.SlotOverall(w, h, rotation=90), amount=30))
    body -= bd.Pos(PANEL_X - 10, y, z) * (bd.Rot(0, 90, 0) * bd.extrude(bd.SlotOverall(mw, mh, rotation=90), amount=10 + PANEL_T - lip))
    board_w, board_d, board_t = USB_BOARD
    pitch, inset = USB_HOLES
    board_bottom = z - 1.5 - board_t  # the 3 mm socket sits on the board's top
    for hy in (y - pitch / 2, y + pitch / 2):
        post = bd.Pos(inner_face - 0.01, hy, floor_top) * bd.Box(inset + 2.5, 5.0, board_bottom - floor_top, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.MIN))
        body += post
        body -= _cyl(EAR_PILOT / 2, board_bottom - 4, board_bottom + 1, inner_face + inset, hy)
    # the DC jack: its nut turns behind the panel, a groove in the floor lets it
    y, z, d, nut = DC_JACK
    body -= _along_x(PANEL_X - 10, inner_face + 1, y, z, d)
    body -= _along_x(inner_face, inner_face + 3, y, z, nut + 1.2)
    # the KCD11 on its own flat, thin enough for its clips
    block, recess = _flat(SWITCH_FACE, SWITCH_T, SWITCH_HALF_W, floor_top)
    w, h, z = SWITCH
    cut = bd.Pos(-SWITCH_FACE - 10, 0, z) * bd.Box(30, w, h, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.CENTER))
    turn = bd.Rot(0, 0, SWITCH_ANGLE - 180.0)
    body += turn * block & outer
    body -= turn * recess
    body -= turn * cut
    # the underside: rubber feet
    for x, y in FEET:
        body -= _cyl(6.2, z_floor - 1, z_floor + 1.0, x, y)
    body.label = "foot"
    body.color = DARK
    body.material = PETG
    return body


@model
def foot():
    return foot_body()


if __name__ == "__main__":
    yaw_coupler_a()
    base_cap_a()
    foot()
