"""The camera: a Waveshare OV4689 4MP USB Camera (A) (Robu R267718: USB 2.0, MJPG 1080p60,
M12 lens, 92 deg diagonal) in the big eye, looking out along +X through Pollen's d40 lens.

Pollen's eyes each carry an M12 lens behind their glass, held in the lens cap's bore. The
OV4689's lens is an M12 too (its front ring 14 mm across), so it takes the big eye's place: the
ring sits in lens_cap_d40's bore just behind the glass, and none of Pollen's parts change. The
small eye keeps its M12 lens, as Pollen's.

The module is a 25 x 25 mm board screwed onto a 4.5 mm white base, four holes at 21 mm pitch
through both; its USB-C socket is in the base's edge beside the board's SH1.0 header, on the
image's bottom edge, so it points down. The holder screws into the two glasses_dolder bosses
Pollen's Arducam carrier used (the Arducam leaves): a plate behind the camera, four standoffs
forward from it to the base's back. Waveshare's four short screws come out; four M2 x 20 go in
from behind, through the plate, a standoff, the base and the board, a nut on the board's front
(its corners are clear of the lens seat). The holes are 2.0 mm: drill board and base to 2.2 mm
first. The lens is fixed-focus and its length is on
Waveshare's drawing, so the standoffs set the ring's place (a washer under the base if it stands
short).

The camera's cable is a 90-degree USB-C to USB-A lead, the flat kind whose cable leaves along a
phone's back: there are 15 mm between the base's edge and neck_reference's top, too little for a
straight plug. The cable leaves the plug backward (-X), under the plate (the plate's lower arm
goes to the panel, not across beneath the camera), to a hub port.

The head's electronics sit low, on the head's floor, under the antennas: a printed tray
(hub_shelf) screwed to the holder's foot carries the USB hub (Robu R253737: FE1.1S, 41 x 33 mm,
four upright USB-A sockets on one long edge, its PH2.0 input on the other), its plugs pointing
right (-Y) toward the camera, and on a wing to the left the PAM8403 (Robu's, with its volume
knob: 30 x 20 mm, 17 mm tall; the plain 21 x 18 module fits too). The USB sound card is the one
part the floor can't take: with room for its two 3.5 mm plugs it is 65 mm long, and the head's
free floor is 48. It straps to the holder's back just above the hub, its jacks pointing right
over the camera's plate, its cable leaving left to a hub port. The servo controller is in the
body (electronics.py).

Module figures measured on the module: Waveshare's drawing held (25 x 25 board, holes
2.0 mm at 21 mm pitch, 1.6 mm board, lens front 16 mm ahead of the board, the ring 14 mm
across); the base is 4.4, the seat and its ears smaller than the photos read, and the USB-C
socket is in the middle of its edge.
"""

import build123d as bd
from cadgen import materials, model

PETG = materials("petg")
DARK = "#2a2a2e"
UP = (bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)

# --- where the camera looks out: the big eye's axis -------------------------------------
LENS_Y, LENS_Z = -32.5, 202.07
LENS_FRONT_X = 35.0  # the ring's front, 0.6 mm behind the d40 glass (lens_cap_d40's bore is r 8.6)

# --- the OV4689 USB Camera (A) -------------------------------------------------------------
PCB, PCB_T = 25.0, 1.6
BASE_T = 4.4  # the white base behind the board (measured; the drawing's 22.1 overall gave 4.5)
HOLE_PITCH = 21.0
HOLE_D = 2.0  # drilled to 2.2 for the M2 screws
SEAT = (13.0, 3.0)  # the M12 lens seat: square, height off the board
SEAT_EARS = (20.0, 4.0, 1.2)  # its two screw lugs across Y: span, height, thickness (thickness from the photos)
LENS_THREAD_D = 11.0
LENS_RING = (14.0, 6.0)  # the lens's front ring: diameter, length
LENS_STACK = 16.0  # board front to the ring's front
PCB_X = LENS_FRONT_X - LENS_STACK  # the board's front face; the seat stays behind the cap (x 27)
BASE_X = PCB_X - PCB_T - BASE_T  # the base's back face
USB_C = (0.0, 9.0, 3.4)  # the socket in the base's bottom edge: y offset toward +Y, width, height
USB_C_X = 1.67  # the socket's centre forward of the base's back face
PLUG = (12.5, 7.0, 11.5)  # a 90-degree USB-C plug's body: along Y, along X, down from the edge
CABLE_D = 4.5  # its cable, leaving the body backward (-X)

# --- the holder ---------------------------------------------------------------------------
CARRIER_SCREWS = [(12.0, 221.5), (-12.0, 182.6)]  # glasses_dolder's bosses: M2 self-tapping
EAR_FRONT_X = 30.5  # the bosses' faces
EAR_T, EAR_R = 2.5, 3.8
PLATE_T = 3.0
STANDOFF = 6.1  # plate front to the base's back
PLATE_X = BASE_X - STANDOFF  # the plate's front (x 6.9, where the U20CAM's plate was: the panel and tray keep their place)
PLATE_Y = (LENS_Y - 14.5, -14.5)  # to the panel's edge
PLATE_Z = (LENS_Z - 14.5, LENS_Z + 18.0)  # its foot clears the plug's cable; its top meets the upper arm
STANDOFF_R = 2.4  # trimmed to the base's outline, clear of the plug below it
SCREW_CLEAR = 2.4  # M2
WEB_W = 7.0

# --- the panel on the holder's back: the sound card, and the tray's screws -------------------
PANEL = [(-14.5, 34.0, 180.0, 219.0)]  # y0, y1, z0, z1: beside the camera's plate, over the hub
SOUND_CARD = ((7.5, 205.0), (45.0, 18.0), 12.0)  # centre y, z; size y, z; thickness off the panel (envelope: measure yours)
JACK_REACH = 20.0  # its two 3.5 mm plugs, off its right (-Y) end
ZIP_SLOT = (3.2, 2.0)  # across, along the tie: for 2.5 mm zip ties

# --- the tray on the head's floor: the hub, and the amplifier on a wing ----------------------
HUB = (41.0, 33.0)  # x (along the port edge), y
HUB_CORNER = (-40.0, -16.0)  # the board's low x, low y corner: the ports' edge is at low y
SHELF_Z = (175.0, 178.0)  # on the head's floor; the parts on it top out under the antenna holders (z 195.8)
HUB_PARTS = 16.0  # the board and its upright sockets
PLUG_REACH = 30.0  # a USB-A plug and its cable's bend, off the ports' edge
INPUT_REACH = 12.0  # the input's plug, off the other edge
AMP = (30.0, 20.0, 17.0)  # x, y, height: the PAM8403 board with its volume knob
AMP_CORNER = (-29.0, 31.0)  # its low x, low y corner, under the left antenna
TAB = (2.5, 187.0, (-17.0, 18.0))  # the tray's upright tab against the panel's back: thickness, top, y span
SHELF_SCREWS = [(-8.0, 183.0), (9.0, 183.0)]  # M2 x 8 through the panel into the tab


def _along_x(shape):
    """A shape built along +Z, turned so +Z points along +X."""
    return bd.Rot(0, 90, 0) * shape


def _disc_x(r, x0, x1, y=LENS_Y, z=LENS_Z):
    return bd.Pos(x0, y, z) * _along_x(bd.Cylinder(r, x1 - x0, align=UP))


def _box_x(x0, x1, y0, y1, z0, z1):
    return bd.Pos(x0, (y0 + y1) / 2, (z0 + z1) / 2) * bd.Box(x1 - x0, y1 - y0, z1 - z0, align=(bd.Align.MIN, bd.Align.CENTER, bd.Align.CENTER))


def _holes():
    h = HOLE_PITCH / 2
    return [(LENS_Y + sy * h, LENS_Z + sz * h) for sy in (-1, 1) for sz in (-1, 1)]


def ov4689():
    """The camera module (board, base, lens seat and lens), for the assembly and the fit checks."""
    h = PCB / 2
    body = _box_x(BASE_X, PCB_X, LENS_Y - h, LENS_Y + h, LENS_Z - h, LENS_Z + h)
    for y, z in _holes():
        body -= _disc_x(HOLE_D / 2, BASE_X - 1, PCB_X + 1, y, z)
    s = SEAT[0] / 2
    body += _box_x(PCB_X, PCB_X + SEAT[1], LENS_Y - s, LENS_Y + s, LENS_Z - s, LENS_Z + s)
    span, eh, et = SEAT_EARS
    body += _box_x(PCB_X, PCB_X + et, LENS_Y - span / 2, LENS_Y + span / 2, LENS_Z - eh / 2, LENS_Z + eh / 2)
    ring_d, ring_l = LENS_RING
    body += _disc_x(LENS_THREAD_D / 2, PCB_X + SEAT[1], LENS_FRONT_X - ring_l)
    body += _disc_x(ring_d / 2, LENS_FRONT_X - ring_l, LENS_FRONT_X)
    body.label = "ov4689_camera"
    body.color = "#1b1b1f"
    return body


def camera_plug():
    """The 90-degree USB-C plug in the base's bottom edge, and its cable's first run backward
    under the plate: an envelope for the fit checks."""
    dy, _, _ = USB_C
    py, px, pz = PLUG
    y = LENS_Y + dy
    xc = BASE_X + USB_C_X
    z0 = LENS_Z - PCB / 2
    plug = _box_x(xc - px / 2, xc + px / 2, y - py / 2, y + py / 2, z0 - pz, z0)
    cz = z0 - pz + CABLE_D / 2 + 1.0
    plug += _box_x(PLATE_X - PLATE_T - 3.0, xc, y - CABLE_D / 2, y + CABLE_D / 2, cz - CABLE_D / 2, cz + CABLE_D / 2)
    plug.label = "camera_plug"
    plug.color = "#6b6f78"
    return plug


def holder_body():
    x0, x1 = PLATE_X - PLATE_T, PLATE_X
    body = _box_x(x0, x1, *PLATE_Y, *PLATE_Z)
    h = PCB / 2 - 0.5
    outline = _box_x(x1 - 1, BASE_X, LENS_Y - h, LENS_Y + h, LENS_Z - h, LENS_Z + h)
    for y, z in _holes():
        body += _disc_x(STANDOFF_R, x1 - 0.5, BASE_X, y, z) & outline
        body -= _disc_x(SCREW_CLEAR / 2, x0 - 1, BASE_X + 1, y, z)
    # to each boss: a band across in the plate's plane (the upper one over the camera to the
    # plate's top, the lower one only to the panel, so the plug's cable passes under the plate),
    # then a post forward to its ear
    for y, z in CARRIER_SCREWS:
        if z > LENS_Z:
            body += _box_x(x0, x1, min(y, LENS_Y) - WEB_W / 2, max(y, LENS_Y) + WEB_W / 2, z - WEB_W / 2, z + WEB_W / 2)
        else:
            body += _box_x(x0, x1, y - WEB_W / 2, max(y, PANEL[0][0]) + WEB_W / 2, z - WEB_W / 2, z + WEB_W / 2)
        body += _box_x(x0, EAR_FRONT_X - EAR_T, y - WEB_W / 2, y + WEB_W / 2, z - WEB_W / 2, z + WEB_W / 2)
        body += _disc_x(EAR_R, EAR_FRONT_X - EAR_T, EAR_FRONT_X, y, z)
        body -= _disc_x(SCREW_CLEAR / 2, x0 - 1, EAR_FRONT_X + 1, y, z)
    for y0, y1, z0, z1 in PANEL:
        body += _box_x(x0, x1, y0, y1, z0, z1)
    for y, z in SHELF_SCREWS:
        body -= _disc_x(SCREW_CLEAR / 2, x0 - 1, x1 + 1, y, z)
    # two zip ties around the sound card's width, through the panel above and below it (its ends
    # stay clear: the jacks' plugs at one, the cable at the other)
    (cy, cz), (wy, hz), _ = SOUND_CARD
    for y in (cy - wy / 4, cy + wy / 4):
        for sz in (-1, 1):
            z = cz + sz * (hz / 2 + ZIP_SLOT[1] / 2 + 0.5)
            body -= _box_x(x0 - 1, x1 + 1, y - ZIP_SLOT[0] / 2, y + ZIP_SLOT[0] / 2, z - ZIP_SLOT[1] / 2, z + ZIP_SLOT[1] / 2)
    body.label = "camera_holder"
    body.color = DARK
    body.material = PETG
    return body


@model
def camera_holder():
    return holder_body()


def hub_shelf_body():
    """The head's tray: a slab on the head's floor back from the panel's foot (its far end stops
    short of head_back), a wing to the left for the amplifier, and a tab up the panel's back,
    screwed to it. Zip ties hold the boards, across them: the hub's between its sockets."""
    x0 = PLATE_X - PLATE_T
    hx, hy = HUB_CORNER
    ax, ay = AMP_CORNER
    t, top, (ty0, ty1) = TAB
    margin = ZIP_SLOT[1] + 2.0
    body = _box_x(hx - 1.0, x0, hy - margin - 1.0, hy + HUB[1] + margin + 1.0, *SHELF_Z)
    body += _box_x(ax - 1.0, x0, hy + HUB[1], ay + AMP[1] + margin + 1.0, *SHELF_Z)
    body += _box_x(x0 - t, x0, ty0, ty1, SHELF_Z[0], top)
    for (bx, by), (sx, sy) in (((hx, hy), HUB), ((ax, ay), AMP[:2])):
        for x in (bx + sx / 4, bx + 3 * sx / 4):
            for y in (by - margin / 2 - 0.5, by + sy + margin / 2 + 0.5):
                body -= bd.Pos(x, y, SHELF_Z[0] - 1) * bd.Box(ZIP_SLOT[0], ZIP_SLOT[1], SHELF_Z[1] - SHELF_Z[0] + 2, align=UP)
    for y, z in SHELF_SCREWS:
        body -= _disc_x(0.8, x0 - t - 1, x0 + 1, y, z)  # M2 self-tapping
    body.label = "hub_shelf"
    body.color = DARK
    body.material = PETG
    return body


@model
def hub_shelf():
    return hub_shelf_body()


def head_modules():
    """The hub and the amplifier on the tray, the sound card on the panel, and their plugs, the
    camera's plug among them: for the assembly and the fit checks."""
    x0 = PLATE_X - PLATE_T
    (cy, cz), (wy, hz), t = SOUND_CARD
    card = _box_x(x0 - t, x0, cy - wy / 2, cy + wy / 2, cz - hz / 2, cz + hz / 2)
    card.label, card.color = "sound_card", "#1f5a3a"
    jacks = _box_x(x0 - t + 2, x0 - 2, cy - wy / 2 - JACK_REACH, cy - wy / 2, cz - hz / 2 + 2, cz + hz / 2 - 2)
    jacks.label, jacks.color = "sound_card_plugs", "#6b6f78"
    ax, ay = AMP_CORNER
    amp = bd.Pos(ax, ay, SHELF_Z[1]) * bd.Box(*AMP, align=(bd.Align.MIN, bd.Align.MIN, bd.Align.MIN))
    amp.label, amp.color = "amplifier", "#1f5a3a"
    out = [card, jacks, amp]
    hx, hy = HUB_CORNER
    z0 = SHELF_Z[1]
    hub = bd.Pos(hx, hy, z0) * bd.Box(HUB[0], HUB[1], HUB_PARTS, align=(bd.Align.MIN, bd.Align.MIN, bd.Align.MIN))
    hub.label, hub.color = "usb_hub", "#1f5a3a"
    plugs = bd.Pos(hx + 2, hy - PLUG_REACH, z0) * bd.Box(HUB[0] - 4, PLUG_REACH, HUB_PARTS, align=(bd.Align.MIN, bd.Align.MIN, bd.Align.MIN))
    plugs.label, plugs.color = "usb_hub_plugs", "#6b6f78"
    inlet = bd.Pos(hx + 4, hy + HUB[1], z0) * bd.Box(HUB[0] - 8, INPUT_REACH, 12.0, align=(bd.Align.MIN, bd.Align.MIN, bd.Align.MIN))
    inlet.label, inlet.color = "usb_hub_input", "#6b6f78"
    return out + [hub, plugs, inlet, camera_plug()]


# --- the eyes' glass: flat clear acrylic discs in place of Pollen's moulded lenses ---------
# Pollen's eye lenses are their own mouldings (a domed front over a deep pocket: a strong
# negative lens) and are sold nowhere; a flat window doesn't bend the camera's view. Laser-cut
# 3 mm clear acrylic, in the lenses' seat between lens_cap and glasses_dolder's lip.
EYE_WINDOWS = [(40.0, -32.5), (30.0, 32.5)]  # diameter, y: the big eye (camera), the small eye
WINDOW_X = (35.6, 38.6)


def eye_windows():
    out = []
    for d, y in EYE_WINDOWS:
        disc = _disc_x(d / 2, *WINDOW_X, y=y)
        disc.label = f"eye_window_d{d:.0f}"
        disc.color = "#a9c4d655"
        out.append(disc)
    return out


if __name__ == "__main__":
    camera_holder()
    hub_shelf()
