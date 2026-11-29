"""Option A's electronics bay: a printed tray on the Stewart plate's deck, under the speaker.

Pollen keeps its power board in the foot and its controller in the head: its Dynamixels share
one daisy-chained bus, so one cable reaches them all. Hobby servos each need their own signal
wire, so this controller sits in the body beside the seven it drives (six head, yaw), and only
the two antennas' cables go up the neck.

The V1 build's redesign (reviewed as drafts bay v2..v8 in tmp/bay_plan). It fills
the triangle the six arms leave free between the deck (z 41) and the speaker tray (z 63), its
apex cut where the servo plugs end, and its walls carry the speaker tray on four corner screws.

- the header card (15 x 5 holes, as built): rows from the top 1 empty, 2 G, 3 V, 4 S, 5 the
  RP2040's link; the 3 x 9 servo header in rows 2-4 points back (-X), the KF301 (screws up)
  on the front at the +Y end. It stands in V1's two slotted posts (walls 2.4 mm, V1's 1.2
  broke); its ends are free, so a card a little longer or shorter fits.
- the RP2040-Zero, joined to row 5, flat on V1's raised pad on foam tape, no border; the base
  wall is open in front of it, so a different gap between card and chip still fits. Its USB-C
  (-Y) takes a 90-degree plug whose cable leaves through that opening.
- the PAM8403, outside the base wall, standing loose between two 8 mm walls; inputs and 5 V at
  +Y, the speaker at -Y; both pin ends free for the male pins and jumpers.
- the space between the KF301 and the PAM is kept empty, for a DC-DC converter if the PAM ever
  needs its own supply.

Cables: the 5 V pair comes up the deck's slot at 215 deg, round outside and into the KF301
through the base wall's notch, and on from there to the PAM. The six head servos' leads come in
two bundles, servos 1-3 along the +Y wall and 4-6 along the -Y wall, each held by zip ties
through the wall's two slit pairs; the floor's apex end is round, so the leads slide over a
curve, not a corner.
"""

import build123d as bd
import numpy as np
from cadgen import materials, model

import head_drive as H
from lib import drive as D
from lib import layout as L

PETG = materials("petg")
WHITE = "#e8e4da"
UP = (bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)

# --- the bay -----------------------------------------------------------------------------
FREE_TRIANGLE = [(-60.0, 0.0), (29.0, 54.0), (29.0, -51.0)]  # the arms' sweeps leave it clear to z 63
SWEEP_MARGIN = 5.0  # the outline's inset from it
RIGHT_X = L.BAY_RIGHT_X  # the base wall's outside: under the speaker tray's edge
APEX_CUT = -20.0  # the side walls stop here: past the servo plugs, the leads bend away
APEX_ROUND_C = -9.0  # the floor's apex end: a circle centred here, tangent to both sides
Z0 = H.DECK_Z[1]
Z1 = L.BAY_TOP_Z
FLOOR_T = 2.0
FLOOR = Z0 + FLOOR_T
WALL_T = 3.0
BOSS_D = 9.0

# --- the controller (as built) ---------------------------------------------------------------
PITCH = 2.54
CARD_X = (-3.5, -1.9)  # the card's back and front faces
CARD_Y = (-14.0, 24.5)  # 15 x 5 holes
CARD_TOP = 56.0
POST = (2.4, 5.0, 2.0)  # wall, length along y, the card's engagement
RP2040 = ((2.0, 20.0), (-12.0, 11.5))  # x, y; USB-C at -Y
PAD_TOP = 46.0  # V1's raised pad; the RP2040 rides on 1 mm foam tape
RP_SIDE_ROOM = 6.0  # the base wall's opening runs this far past the RP2040's +Y edge, so it can slide
TERMINAL = ((-1.9, 5.6), (12.3, 22.3), 10.0)  # KF301 on the card's front: x, y, height
USB_L_PLUG = ((5.0, 17.0), 12.0, (-1.5, 5.5))  # x, reach off the RP2040's -Y end, z about its underside
PAM = (28.5, 11.0)  # the board's back face x, its centre y; 21 long, 18.5 tall, 1.6 thick
PAM_WALLS = ((-2.6, -1.2), (4.6, 6.0), 12.0, 8.0)  # x off the board's back (back, front), length, height
DCDC_SPACE = (9.0, 19.5, 13.0, 30.0)  # kept free

# --- cable holders: zip ties (2.5-3.6 mm wide) -------------------------------------------------
SLIT = (4.2, 1.8)  # a slit through the side wall: along the wall, tall
SLIT_Z = (FLOOR + 3.0, FLOOR + 13.0)  # one pair: the tie goes out the top one, round the bundle, in the bottom one
SLIT_X = (-8.0, 8.0)  # along each side wall


def _outline(inset=0.0):
    tri = bd.offset(bd.Polygon(*FREE_TRIANGLE, align=None), -(SWEEP_MARGIN + inset))
    right = RIGHT_X - inset
    return tri & bd.Pos((right + APEX_CUT) / 2, 0) * bd.Rectangle(right - APEX_CUT, 200)


def _floor_face():
    tri = bd.offset(bd.Polygon(*FREE_TRIANGLE, align=None), -SWEEP_MARGIN)
    half = np.arctan2(52.5, 89.0)  # the triangle's half angle at its apex
    xa = FREE_TRIANGLE[0][0] + SWEEP_MARGIN / np.sin(half)
    r = (APEX_ROUND_C - xa) * np.sin(half)
    return tri & (bd.Pos((RIGHT_X + APEX_ROUND_C) / 2, 0) * bd.Rectangle(RIGHT_X - APEX_ROUND_C, 200) + bd.Pos(APEX_ROUND_C, 0) * bd.Circle(r - 0.3))


def _edge_y(x, inset, side):
    """Where the outline offset by `inset` crosses x, on the +Y (side 1) or -Y (side -1) wall."""
    face = _outline(inset)
    ys = [y for y in np.arange(-60, 60, 0.1) if face.is_inside(bd.Vector(x, y, 0))]
    return max(ys) if side > 0 else min(ys)


def tray_screws():
    """The speaker tray's four screws as derived from the outline (L.BAY_TRAY_SCREWS holds them)."""
    xa, xb = APEX_CUT + WALL_T + 3.0, RIGHT_X - WALL_T / 2 - 1.5
    out = [(xa, round(_edge_y(xa, WALL_T / 2, s) - 2.0 * s, 1)) for s in (1, -1)]
    return out + [(xb, round(_edge_y(xb, WALL_T / 2, s) - 4.0 * s, 1)) for s in (1, -1)]


def _sweeps():
    out = None
    for leg in H.SPEC.legs():
        s = D.sweep(H.SPEC, leg)
        out = s if out is None else out + s
    return out


def _up(face, z0, h):
    return bd.Pos(0, 0, z0) * bd.extrude(face, amount=h, dir=(0, 0, 1))


def _box(x0, x1, y0, y1, z0, z1):
    return bd.Pos((x0 + x1) / 2, (y0 + y1) / 2, z0) * bd.Box(x1 - x0, y1 - y0, z1 - z0, align=UP)


def _cyl(r, z0, z1, x=0.0, y=0.0):
    return bd.Pos(x, y, z0) * bd.Cylinder(r, z1 - z0, align=UP)


def _deck_openings(z0, z1):
    """The floor clears the yaw coupler's screw heads and the horn's centre screw. The deck's
    cable slot (215 deg) is left alone: its outer part lies beyond the round floor, where the
    5 V pair comes up."""
    sp = H.SPEC
    cut = _cyl(4.0, z0, z1)
    for a in sp.coupler_screw_angles:
        x, y = sp.coupler_screw_r * np.cos(np.radians(a)), sp.coupler_screw_r * np.sin(np.radians(a))
        cut += _cyl(3.4, z0, z1, x, y)
    return cut


def _wall_frame(x, side):
    """A point on a side wall's centreline at x, and the wall's direction (apex to base)."""
    (ax, ay), (bx, by) = FREE_TRIANGLE[0], FREE_TRIANGLE[1 if side > 0 else 2]
    d = np.array([bx - ax, by - ay]) / np.hypot(bx - ax, by - ay)
    return np.array([x, _edge_y(x, WALL_T / 2, side)]), d


def bay_body():
    outer, inner = _outline(), _outline(WALL_T)
    body = _up(_floor_face(), Z0, FLOOR_T) + _up(outer - inner, Z0, Z1 - Z0)
    body -= _box(APEX_CUT - 1, APEX_CUT + WALL_T + 0.5, -40, 40, FLOOR, Z1 + 1)  # open apex: the leads leave there
    # the card's two slotted posts (V1's, walls doubled); the card's ends are free
    wall, length, grip = POST
    (cx0, cx1), (cy0, cy1) = CARD_X, CARD_Y
    for y0, y1 in ((cy0 - length + grip, cy0 + grip), (cy1 - grip, cy1 + length - grip)):
        body += _box(cx0 - 0.1 - wall, cx1 + 0.1 + wall, y0, y1, FLOOR, CARD_TOP - 1.0) & _up(outer, Z0, Z1 - Z0)
        body -= _box(cx0 - 0.1, cx1 + 0.1, y0 - 1, y1 + 1, FLOOR, CARD_TOP)
    # the RP2040's pad, no border
    (rx0, rx1), (ry0, ry1) = RP2040
    body += _box(rx0, rx1, ry0, ry1, FLOOR, PAD_TOP)
    # the base wall: open top to floor in front of the RP2040 and on to the -Y corner's boss (the
    # USB cable leaves there); a top-open notch at +Y for the 5 V pair and the PAM's leads
    by_minus = L.BAY_TRAY_SCREWS[3][1] + BOSS_D / 2 - 0.1
    body -= _box(RIGHT_X - WALL_T - 1, RIGHT_X + 1, by_minus, ry1 + RP_SIDE_ROOM, FLOOR, Z1 + 1)
    body -= _box(RIGHT_X - WALL_T - 1, RIGHT_X + 1, ry1 + RP_SIDE_ROOM, 26.0, FLOOR + 9.0, Z1 + 1)
    # the PAM's bed beyond the base wall: the floor and two walls, loose, the pin ends free
    px, py = PAM
    (b0, b1), (f0, f1), wl, wh = PAM_WALLS
    body += _box(RIGHT_X - 1, px + 9, py - 16, py + 16, Z0, FLOOR)
    for x0, x1 in ((b0, b1), (f0, f1)):
        body += _box(px + x0, px + x1, py - wl / 2, py + wl / 2, FLOOR, FLOOR + wh)
    # the speaker tray's four bosses, at the corners
    for x, y in L.BAY_TRAY_SCREWS:
        body += _cyl(BOSS_D / 2, FLOOR, Z1, x, y) & _up(outer, Z0, Z1 - Z0)
        body -= _cyl(1.1, Z1 - 10, Z1 + 1, x, y)  # the tray's M2.5 x 10 self-tapping screws
    # zip-tie slits through each side wall, two pairs
    sw, sh = SLIT
    for side in (1, -1):
        for x in SLIT_X:
            (px_, py_), d = _wall_frame(x, side)
            for z in SLIT_Z:
                body -= bd.Pos(px_, py_, z) * bd.Rot(0, 0, np.degrees(np.arctan2(d[1], d[0]))) * bd.Box(sw, 4 * WALL_T, sh)
    for x, y in L.BAY_DECK_SCREWS:
        body -= _cyl(1.5, Z0 - 1, PAD_TOP + 1, x, y)  # M2.5 x 8 into the deck
        body -= _cyl(2.6, FLOOR - 0.01, PAD_TOP + 1, x, y)
    body -= _deck_openings(Z0 - 1, PAD_TOP + 1)
    body -= _sweeps()
    body.label = "electronics_bay"
    body.color = WHITE
    body.material = PETG
    return body


@model
def electronics_bay():
    return bay_body()


def controller_board():
    """The header card with its pins, plugs and terminal, the RP2040-Zero with its USB plug, and
    the PAM8403 with its jumpers: for the assembly and the fit checks."""
    (cx0, cx1), (cy0, cy1) = CARD_X, CARD_Y
    h = 9 * PITCH / 2
    row = lambda r: FLOOR + 5 * PITCH - PITCH / 2 - (r - 1) * PITCH  # noqa: E731
    board = _box(cx0, cx1, cy0, cy1, FLOOR, CARD_TOP)
    board += _box(cx0 - 2.5, cx0, -h, h, row(4) - PITCH / 2, row(2) + PITCH / 2)  # servo header, rows 2-4
    board += _box(APEX_CUT, cx0 - 2.5, -h, h, row(4) - PITCH / 2 - 0.2, row(2) + PITCH / 2 + 0.2)  # nine plugs
    (rx0, rx1), (ry0, ry1) = RP2040
    rz = PAD_TOP + 1.0
    board += _box(cx1, rx0, -h, h, row(5) - PITCH / 2, rz + 1.6)  # row 5 to the RP2040
    board += _box(rx0, rx1, ry0, ry1, rz, rz + 1.6)
    board += _box(rx0 + 4.5, rx0 + 13.5, ry0 - 1.0, ry0 + 6.4, rz + 1.6, rz + 4.8)  # USB-C socket
    (ux0, ux1), reach, (uz0, uz1) = USB_L_PLUG
    board += _box(ux0, ux1, ry0 - reach, ry0 - 1.0, rz + uz0, rz + uz1)
    (tx0, tx1), (ty0, ty1), th = TERMINAL
    board += _box(tx0, tx1, ty0, ty1, FLOOR, FLOOR + th)
    px, py = PAM
    board += _box(px, px + 1.6, py - 10.5, py + 10.5, FLOOR + 0.6, FLOOR + 19.1)
    board += _box(px + 1.6, px + 4.2, py - 7, py + 7, FLOOR + 5.5, FLOOR + 16)
    for y0, y1 in ((py + 10.5, py + 26), (py - 26, py - 10.5)):  # male pins and jumpers, both ends
        board += _box(px - 3.0, px + 4.6, y0, y1, FLOOR + 1.5, FLOOR + 18.5)
    board.label = "controller_board"
    board.color = "#1f5a3a"
    return board


if __name__ == "__main__":
    electronics_bay()
