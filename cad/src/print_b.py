"""Option B's own printed parts, each laid on the bed (Ender 3 V2 Neo, 220 x 220 x 250 mm).

Option B also prints, from option A's set: the two antenna holders and the two antenna
interfaces; and Pollen's head parts as they are, with Pollen's body_top at 138%
(STL/pollen_b/).
"""

from cadgen import model

import base as B
import body_b as BB
import head_drive_b as HB
from print_a import on_bed


@model
def print_crank_arm_b():  # x6: ball-stud face down
    return on_bed(HB.crank_arm_b().shape, (180, 0, 0))


@model
def print_stewart_plate_b():  # deck down
    return on_bed(HB.stewart_plate_b().shape)


@model
def print_speaker_tray_b():
    return on_bed(HB.speaker_tray_b().shape)


@model
def print_body_down_b():  # floor down; supports under the four body_top columns' feet
    return on_bed(BB.body_down_b().shape)


@model
def print_bearing_retainer_b():
    return on_bed(BB.bearing_retainer_b().shape)


@model
def print_bearing_cup_b():
    return on_bed(BB.bearing_cup_b().shape)


@model
def print_yaw_coupler_b():  # deck face down, horn pocket up
    return on_bed(BB.yaw_coupler_b().shape, (180, 0, 0))


@model
def print_base_plinth():  # deck down: the wall prints up from it
    return on_bed(B.base_plinth().shape, (180, 0, 0))


@model
def print_base_rim():  # tabs down
    return on_bed(B.base_rim().shape)


@model
def print_base_bottom():
    return on_bed(B.base_bottom().shape)


@model
def print_bearing_seat():  # ring down, the sleeve up
    return on_bed(B.bearing_seat().shape)


@model
def print_base_cap():
    return on_bed(B.base_cap().shape)


PARTS = {
    print_crank_arm_b: 6,
    print_stewart_plate_b: 1,
    print_speaker_tray_b: 1,
    print_body_down_b: 1,
    print_bearing_retainer_b: 1,
    print_bearing_cup_b: 1,
    print_yaw_coupler_b: 1,
    print_base_plinth: 1,
    print_base_rim: 1,
    print_base_bottom: 1,
    print_bearing_seat: 1,
    print_base_cap: 1,
}

if __name__ == "__main__":
    for part in PARTS:
        part()
