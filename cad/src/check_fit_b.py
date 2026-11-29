"""Fit check for option B: the new parts against Pollen's body_top printed at 138%, the
raised head and the speaker, against each other, and the arms swept through their range.

    cadgen +0.8.0 run src/check_fit_b.py

A clean run prints no COLLISION, OVERLAP or SWEEP line.
"""

import numpy as np

import antenna as A
import base as BA
import body_b as BB
import head_drive_b as HB
import robot_a as RA
from check_fit import report
from lib import fit
from lib import layout as L
from lib import layout_b as B
from lib import stewart as S
from lib.servos import MG90S, MG996R, frame_location, servo_body

KEPT = [
    ("body_top_3dprint", B.scale_body),
    ("5w_speaker", B.place_speaker),
    ("neck_reference_3dprint", B.raise_head),
    ("head_back_3dprint", B.raise_head),
    ("head_front_3dprint", B.raise_head),
    ("head_mic_3dprint", B.raise_head),
    ("arducam", B.raise_head),
    ("pp01102_arducam_carter", B.raise_head),
    ("glasses_dolder_3dprint", B.raise_head),
    ("antenna_body_3dprint", B.raise_head),
]


def collide(label, solid, refs):
    hits_any = False
    for name, pts in refs.items():
        hits = fit.inside(solid, pts)
        if len(hits):
            hits_any = True
            print(f"  COLLISION {label} x {name}: {len(hits)} points near {hits.mean(axis=0).round(1).tolist()}")
    if not hits_any:
        print(f"  ok {label}")


def main():
    import build123d as bd

    refs = {name: fit.reference_points(name, transform=t) for name, t in KEPT}
    rise = bd.Pos(0, 0, B.head_rise())
    legs = S.legs_b()
    parts = {
        "stewart_plate_b": HB.stewart_plate_b().shape,
        "speaker_tray_b": HB.speaker_tray_b().shape,
        "body_down_b": BB.body_down_b().shape,
        "bearing_retainer_b": BB.bearing_retainer_b().shape,
        "bearing_cup_b": BB.bearing_cup_b().shape,
        "yaw_coupler_b": BB.yaw_coupler_b().shape,
        "base_cap": BA.base_cap().shape,
        "bearing_seat": BA.bearing_seat().shape,
        "base_rim": BA.base_rim().shape,
        "bearing_6012zz": BA.bearing_6012(),
        "base_plinth": BA.base_plinth().shape,
        "mg996r_yaw": frame_location(*L.yaw_servo_frame()) * servo_body(MG996R),
    }
    arm = HB.crank_arm_b().shape
    for i, leg in enumerate(legs, 1):
        parts[f"mg996r_head_{i}"] = HB.servo_location(leg) * servo_body(MG996R)
        parts[f"crank_arm_b_{i}"] = HB.D.arm_location(leg) * arm
    for side in ("left", "right"):
        parts[f"antenna_holder_{side}"] = rise * getattr(A, f"antenna_holder_{side}")().shape
        parts[f"mg90s_antenna_{side}"] = rise * (A.servo_location(side) * servo_body(MG90S))

    print("== new parts against Pollen's kept parts (body_top at 138%, head raised)")
    for label, solid in parts.items():
        collide(label, solid, refs)

    print("== new parts against each other")
    labels = list(parts)
    for i, a in enumerate(labels):
        for b in labels[i + 1 :]:
            if parts[a].bounding_box().overlaps(parts[b].bounding_box()):
                v = (parts[a] & parts[b]).volume
                if v > 1.0:
                    print(f"  OVERLAP {a} x {b}: {v:.1f} mm3")

    print("== arms swept through their joint ranges")
    for i, leg in enumerate(legs, 1):
        lo, hi = leg.limits
        for theta in np.linspace(lo, hi, 9):
            placed = HB.D.arm_location(leg, theta) * arm
            for label in ["stewart_plate_b", "speaker_tray_b", "body_down_b", "bearing_retainer_b", "base_cap"] + [f"mg996r_head_{k}" for k in range(1, 7) if k != i]:
                v = (placed & parts[label]).volume
                if v > 0.5:
                    print(f"  SWEEP arm {i} at {np.degrees(theta):.0f} deg x {label}: {v:.1f} mm3")
            for name in ("body_top_3dprint", "5w_speaker"):
                hits = fit.inside(placed, refs[name])
                if len(hits):
                    print(f"  SWEEP arm {i} at {np.degrees(theta):.0f} deg x {name}: {len(hits)} points")


if __name__ == "__main__":
    main()
