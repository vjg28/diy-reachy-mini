"""Option A's printed parts, each laid on the bed the way it prints best on an Ender 3 V2
Neo (220 x 220 x 250 mm): flat face down, no supports but where noted.

Each model is the part from its own script, turned and dropped to z = 0; exports.py writes
their STL and 3MF.
"""

import build123d as bd
from cadgen import model

import antenna as A
import base as B
import base_a as BA
import camera as C
import electronics as E
import head_drive as H


def on_bed(shape, rotation=(0, 0, 0)):
    """Turn a part, then centre it on the origin with its lowest point at z = 0."""
    turned = bd.Rot(*rotation) * shape
    bb = turned.bounding_box()
    placed = bd.Pos(-(bb.min.X + bb.max.X) / 2, -(bb.min.Y + bb.max.Y) / 2, -bb.min.Z) * turned
    placed.label = shape.label
    placed.color = shape.color
    placed.material = shape.material
    return placed


@model
def print_crank_arm():  # x6: ball-stud face down
    return on_bed(H.crank_arm().shape, (180, 0, 0))


@model
def print_stewart_plate():  # deck down
    return on_bed(H.stewart_plate().shape)


@model
def print_plate_spacer():  # x3: tab down
    return on_bed(H.plate_spacer().shape, (180, 0, 0))


@model
def print_speaker_tray():
    return on_bed(H.speaker_tray().shape)


@model
def print_yaw_coupler_a():  # deck face down, horn pocket up
    return on_bed(BA.yaw_coupler_a().shape, (180, 0, 0))


@model
def print_base_cap_a():
    return on_bed(BA.base_cap_a().shape)


@model
def print_bearing_adapter():  # shoulder down
    return on_bed(B.bearing_adapter().shape, (180, 0, 0))


@model
def print_foot():  # floor down: the wall, the seat and the posts print up from it
    return on_bed(BA.foot().shape)


@model
def print_electronics_bay():  # floor down
    return on_bed(E.electronics_bay().shape)


@model
def print_camera_holder():  # plate down, the arms up to their ears
    return on_bed(C.camera_holder().shape, (0, -90, 0))


@model
def print_hub_shelf():  # the slab down, the tab up
    return on_bed(C.hub_shelf().shape, (0, 0, 0))



def _holder(side):
    holder = getattr(A, f"antenna_holder_{side}")().shape
    # into the servo's frame, the cradle's back face down: the pads and struts rise from it
    local = A.servo_location(side).inverse() * holder
    local.label, local.color, local.material = holder.label, holder.color, holder.material
    return on_bed(local, (180, 0, 0))


@model
def print_antenna_holder_left():  # tree supports under the struts
    return _holder("left")


@model
def print_antenna_holder_right():  # tree supports under the struts
    return _holder("right")


@model
def print_antenna_interface():  # x2: the antenna_body face down
    return on_bed(A.antenna_interface().shape, (180, 0, 0))


PARTS = {
    print_crank_arm: 6,
    print_stewart_plate: 1,
    print_plate_spacer: 3,
    print_speaker_tray: 1,
    print_yaw_coupler_a: 1,
    print_base_cap_a: 1,
    print_bearing_adapter: 1,
    print_foot: 1,
    print_antenna_holder_left: 1,
    print_antenna_holder_right: 1,
    print_antenna_interface: 2,
    print_electronics_bay: 1,
    print_camera_holder: 1,
    print_hub_shelf: 1,
}

if __name__ == "__main__":
    for part in PARTS:
        part()
