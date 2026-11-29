"""Fit check for option A: every new part against the parts kept from Pollen, and the arms
swept through their range against everything around them.

    cadgen +0.8.0 run src/check_fit.py

Prints each collision found (how many reference-mesh points sit inside a new part and
where), then the arm sweep. A clean run prints no COLLISION line.
"""

import sys

import numpy as np

from lib import fit
from lib import stewart as S

KEPT = [
    "body_down_3dprint", "body_top_3dprint", "5w_speaker",
    "neck_reference_3dprint", "head_back_3dprint", "head_front_3dprint",
    "head_mic_3dprint", "glasses_dolder_3dprint", "lens_cap_d40_3dprint", "lens_cap_d30_3dprint",
    "antenna_body_3dprint",
]


def report(label, solid, refs=KEPT):
    clean = True
    for ref in refs:
        hits = fit.inside(solid, fit.reference_points(ref))
        if len(hits):
            clean = False
            cells = {}
            for p in hits:
                cells.setdefault(tuple((p // 6).astype(int)), []).append(p)
            spots = sorted(cells.values(), key=len, reverse=True)[:4]
            where = "; ".join(f"{len(c)} near {np.mean(c, axis=0).round(1).tolist()}" for c in spots)
            print(f"  COLLISION {label} x {ref}: {len(hits)} points ({where})")
    if clean:
        print(f"  ok {label}")
    return clean


def main(names):
    import build123d as bd

    from lib import layout as L
    from lib.servos import MG90S, frame_location, servo_body

    parts = {}
    if "plate" in names or not names:
        import head_drive as H

        parts["stewart_plate"] = H.stewart_plate().shape
        parts["speaker_tray"] = H.speaker_tray().shape
        for k, (x, y) in enumerate(L.PLATE_SCREWS, 1):
            parts[f"plate_spacer_{k}"] = H.spacer_location(x, y) * H.plate_spacer().shape
        legs = S.legs()
        for i, leg in enumerate(legs, 1):
            parts[f"mg90s_head_{i}"] = H.servo_location(leg) * servo_body(MG90S)
            parts[f"crank_arm_{i}"] = H.arm_location(leg) * H.crank_arm().shape
    if "base" in names or not names:
        import base as B
        import base_a as BA

        parts["foot"] = BA.foot().shape
        parts["yaw_coupler_a"] = BA.yaw_coupler_a().shape
        parts["base_cap_a"] = BA.base_cap_a().shape
        parts["bearing_adapter"] = B.bearing_adapter().shape
        parts["bearing_6012zz"] = B.bearing_6012()
        parts["mg90s_yaw"] = frame_location(*BA.yaw_servo_frame()) * servo_body(MG90S)
    if "camera" in names or not names:
        import camera as C

        parts["camera_holder"] = C.camera_holder().shape
        parts["hub_shelf"] = C.hub_shelf().shape
        parts["ov4689_camera"] = C.ov4689()
        for w in C.eye_windows() + C.head_modules():
            parts[w.label] = w
    if "electronics" in names or not names:
        import electronics as E

        parts["electronics_bay"] = E.electronics_bay().shape
        parts["controller_board"] = E.controller_board()
    if "antenna" in names or not names:
        import antenna as A

        for side in ("left", "right"):
            parts[f"antenna_holder_{side}"] = getattr(A, f"antenna_holder_{side}")().shape
            parts[f"mg90s_antenna_{side}"] = A.servo_location(side) * servo_body(MG90S)
            parts[f"antenna_interface_{side}"] = A.interface_location(side) * A.antenna_interface().shape

    print("== new parts against Pollen's kept parts")
    for label, solid in parts.items():
        report(label, solid)

    print("== new parts against each other")
    labels = list(parts)
    for i, a in enumerate(labels):
        for b in labels[i + 1 :]:
            if not parts[a].bounding_box().overlaps(parts[b].bounding_box()):
                continue
            v = (parts[a] & parts[b]).volume
            if v > 1.0:
                print(f"  OVERLAP {a} x {b}: {v:.1f} mm3")

    if "plate" in names or not names:
        print("== arms swept through their joint ranges")
        import head_drive as H

        legs = S.legs()
        arm = H.crank_arm().shape
        for i, leg in enumerate(legs, 1):
            lo, hi = leg.limits
            for theta in np.linspace(lo, hi, 9):
                placed = H.arm_location(leg, theta) * arm
                bearing = [n for n in ("base_cap_a", "bearing_adapter", "yaw_coupler_a") if n in parts]
                bay = [n for n in ("electronics_bay", "controller_board") if n in parts]
                for label in ["stewart_plate", *bearing, *bay] + [f"mg90s_head_{k}" for k in range(1, 7) if k != i]:
                    v = (placed & parts[label]).volume
                    if v > 0.5:
                        print(f"  SWEEP arm {i} at {np.degrees(theta):.0f} deg x {label}: {v:.1f} mm3")
                for ref in ("5w_speaker", "body_down_3dprint", "body_top_3dprint"):
                    hits = fit.inside(placed, fit.reference_points(ref))
                    if len(hits):
                        print(f"  SWEEP arm {i} at {np.degrees(theta):.0f} deg x {ref}: {len(hits)} points")
                for label in ("speaker_tray",):
                    v = (placed & parts[label]).volume
                    if v > 0.5:
                        print(f"  SWEEP arm {i} at {np.degrees(theta):.0f} deg x {label}: {v:.1f} mm3")


if __name__ == "__main__":
    main(sys.argv[1:])
