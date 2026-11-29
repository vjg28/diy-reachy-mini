"""Option B, assembled at the home pose: six TowerPro MG996R drive Pollen's head, unchanged
and raised 61 mm, from a body 1.38x Pollen's; base and antennas as option A's.

Pollen's kept parts are faceted shells (lib/faceted.py): body_top printed at 138%, the head
parts as they are. Pollen's frame, mm.
"""

import build123d as bd
import numpy as np
from cadgen import memo, model

import antenna as A
import base as BA
import body_b as BB
import head_drive_b as HB
import robot_a as RA
from lib import layout_b as B
from lib import stewart as S
from lib.faceted import faceted
from lib.servos import MG90S, MG996R, frame_location, servo_body
from lib import layout as L

HEAD = [
    ("neck_reference_3dprint", None, RA.SHELL),
    ("head_back_3dprint", None, RA.SHELL_SEE_THROUGH),
    ("head_front_3dprint", None, RA.SHELL_SEE_THROUGH),
    ("head_mic_3dprint", None, RA.SHELL),
    ("glasses_dolder_3dprint", None, RA.DARK),
    ("big_lens_d40", None, "#20242a"),
    ("small_lens_d30", None, "#20242a"),
    ("lens_cap_d40_3dprint", None, RA.DARK),
    ("lens_cap_d30_3dprint", None, RA.DARK),
    ("arducam", None, "#1b5e20"),
    ("pp01102_arducam_carter", None, RA.DARK),
    ("antenna_body_3dprint", 0, RA.DARK),
    ("antenna_body_3dprint", 1, RA.DARK),
    ("antenna", 0, RA.DARK),
    ("antenna", 1, RA.DARK),
]


@memo
def pollen_parts_b():
    out = []
    for mesh, index, colour, transform in (
        [("body_top_3dprint", None, RA.SHELL_SEE_THROUGH, B.scale_body), ("5w_speaker", None, RA.DARK, B.place_speaker)]
        + [(m, i, c, B.raise_head) for m, i, c in HEAD]
    ):
        shell = faceted(mesh, index or 0, transform)
        shell.label = f"pollen_{mesh.replace('_3dprint', '')}" + ("" if index is None else f"_{index}") + ("_138pct" if transform is B.scale_body else "")
        shell.color = colour
        out.append(shell)
    return bd.Compound(children=out, label="pollen_kept")


def rods_b():
    out = []
    for i, leg in enumerate(S.legs_b(), 1):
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


def robot_b_compound():
    rise = bd.Pos(0, 0, B.head_rise())
    drive = []
    arm = HB.crank_arm_b().shape
    for i, leg in enumerate(S.legs_b(), 1):
        placed = HB.D.arm_location(leg) * arm
        placed.label = f"crank_arm_b_{i}"
        servo = HB.servo_location(leg) * servo_body(MG996R)
        servo.label = f"mg996r_stewart_{i}"
        drive += [placed, servo]
    drive = bd.Compound(children=[HB.stewart_plate_b().shape, HB.speaker_tray_b().shape, *drive, *rods_b()], label="head_drive_b")
    yaw = frame_location(*L.yaw_servo_frame()) * servo_body(MG996R)
    yaw.label = "mg996r_yaw"
    base = bd.Compound(
        children=[
            BA.base_plinth().shape, BA.base_rim().shape, BA.bearing_seat().shape, BA.base_bottom().shape, BA.base_cap().shape,
            BA.bearing_6012(), BB.yaw_coupler_b().shape, yaw, *BA.electronics(),
        ],
        label="base",
    )
    body = bd.Compound(children=[BB.body_down_b().shape, BB.bearing_retainer_b().shape, BB.bearing_cup_b().shape], label="body_b")
    ant = []
    iface = A.antenna_interface().shape
    for side in ("left", "right"):
        holder = rise * getattr(A, f"antenna_holder_{side}")().shape
        holder.label = f"antenna_holder_{side}"
        servo = rise * (A.servo_location(side) * servo_body(MG90S))
        servo.label = f"mg90s_antenna_{side}"
        placed = rise * (A.interface_location(side) * iface)
        placed.label = f"antenna_interface_{side}"
        ant += [holder, servo, placed]
    antennas = bd.Compound(children=ant, label="antennas")
    return [base, body, drive, antennas]


@model
def robot_b():
    return bd.Compound(children=[*robot_b_compound(), pollen_parts_b()], label="reachy_mini_hobby_b")


@model
def robot_b_new_parts():
    """The new parts alone, placed: the STEP a CAD tool opens (Pollen's meshes left out)."""
    return bd.Compound(children=robot_b_compound(), label="reachy_mini_hobby_b_new_parts")


if __name__ == "__main__":
    robot_b()
    robot_b_new_parts()
