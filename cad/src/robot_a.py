"""Option A, assembled at the home pose: Pollen's Reachy Mini on nine TowerPro MG90S, wired
to a laptop over one USB-C cable.

The parts kept from Pollen are their meshes drawn as faceted shells (see lib/faceted.py);
everything new is the project's own models. Pollen's frame, mm.
"""

import build123d as bd
import numpy as np
from cadgen import materials, memo, model

import antenna as A
import base as B
import base_a as BA
import camera as C
import electronics as E
import head_drive as H
from lib import layout as L
from lib import stewart as S
from lib.faceted import faceted
from lib.servos import MG90S, frame_location, servo_body

SHELL = "#f2efe8"
SHELL_SEE_THROUGH = "#f2efe859"
DARK = "#2a2a2e"

# (mesh, index or None for every instance, colour) of every Pollen part the build keeps
KEPT = [
    ("body_down_3dprint", None, SHELL_SEE_THROUGH),
    ("body_top_3dprint", None, SHELL_SEE_THROUGH),
    ("5w_speaker", None, DARK),
    ("neck_reference_3dprint", None, SHELL),
    ("head_back_3dprint", None, SHELL_SEE_THROUGH),
    ("head_front_3dprint", None, SHELL_SEE_THROUGH),
    ("head_mic_3dprint", None, SHELL),
    ("glasses_dolder_3dprint", None, DARK),
    ("lens_cap_d40_3dprint", None, DARK),
    ("lens_cap_d30_3dprint", None, DARK),
    ("m12_fisheye_lens_1_8mm", 1, "#1b1b1f"),  # the small eye's; the big eye's is the camera's
    ("antenna_body_3dprint", 0, DARK),
    ("antenna_body_3dprint", 1, DARK),
    ("antenna", 0, DARK),
    ("antenna", 1, DARK),
]


@memo
def pollen_parts():
    out = []
    for mesh, index, colour in KEPT:
        shell = faceted(mesh, index or 0)
        shell.label = f"pollen_{mesh.replace('_3dprint', '')}" + ("" if index is None else f"_{index}")
        shell.color = colour
        out.append(shell)
    return bd.Compound(children=out, label="pollen_kept")


def rods():
    """The six M3 tie rods (ball-to-ball 85.0 mm, as Pollen's), drawn at the home pose."""
    out = []
    for i, leg in enumerate(S.legs(), 1):
        a, b = leg.crank_ball(0.0), leg.head_ball
        d = b - a
        n = float(np.linalg.norm(d))
        rod = bd.Solid.make_cylinder(1.5, n, bd.Plane(origin=tuple(a), z_dir=tuple(d / n)))
        balls = [bd.Pos(*p) * bd.Sphere(2.9) for p in (a, b)]
        sockets = [bd.Solid.make_cylinder(4.5, 9.0, bd.Plane(origin=tuple(p - 4.5 * d / n), z_dir=tuple(d / n))) for p in (a, b)]
        link = bd.Compound(children=[rod, *balls, *sockets], label=f"tie_rod_{i}")
        link.color = "#7a7f87"
        out.append(link)
    return out


def robot_a_compound():
    legs = S.legs()
    head = []
    arm = H.crank_arm().shape
    for i, leg in enumerate(legs, 1):
        placed = H.arm_location(leg) * arm
        placed.label = f"crank_arm_{i}"
        servo = H.servo_location(leg) * servo_body(MG90S)
        servo.label = f"mg90s_stewart_{i}"
        head += [placed, servo]
    plate = H.stewart_plate().shape
    frame = H.speaker_tray().shape
    spacers = []
    for i, (x, y) in enumerate(L.PLATE_SCREWS, 1):
        sp = H.spacer_location(x, y) * H.plate_spacer().shape
        sp.label = f"plate_spacer_{i}"
        spacers.append(sp)
    drive = bd.Compound(children=[plate, frame, *spacers, *head, *rods()], label="head_drive")

    yaw_servo = frame_location(*BA.yaw_servo_frame()) * servo_body(MG90S)
    yaw_servo.label = "mg90s_yaw"
    base = bd.Compound(
        children=[BA.foot().shape, BA.base_cap_a().shape, B.bearing_6012(), B.bearing_adapter().shape, BA.yaw_coupler_a().shape, yaw_servo],
        label="base",
    )

    ant = []
    iface = A.antenna_interface().shape
    for side in ("left", "right"):
        holder = getattr(A, f"antenna_holder_{side}")().shape
        servo = A.servo_location(side) * servo_body(MG90S)
        servo.label = f"mg90s_antenna_{side}"
        placed = A.interface_location(side) * iface
        placed.label = f"antenna_interface_{side}"
        ant += [holder, servo, placed]
    antennas = bd.Compound(children=ant, label="antennas")

    camera = bd.Compound(children=[C.camera_holder().shape, C.hub_shelf().shape, C.ov4689(), *C.eye_windows(), *C.head_modules()], label="camera")

    bay = bd.Compound(children=[E.electronics_bay().shape, E.controller_board()], label="electronics")

    return [base, drive, antennas, camera, bay]


@model
def robot_a():
    return bd.Compound(children=[*robot_a_compound(), pollen_parts()], label="reachy_mini_hobby_a")


@model
def robot_a_new_parts():
    """The new parts alone, placed: the STEP a CAD tool opens (Pollen's meshes left out)."""
    return bd.Compound(children=robot_a_compound(), label="reachy_mini_hobby_a_new_parts")


if __name__ == "__main__":
    robot_a()
    robot_a_new_parts()
