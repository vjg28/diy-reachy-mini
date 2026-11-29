"""The rod-length study: numbers, tables and plots, from the repo's own kinematics.

    python study.py              # everything: media/sim/study.json + PNG plots, tables printed
    python study.py --rod 98.5   # a builder's report for one rod length (vs Pollen's 85, our 105)

Collision models (see common.py):
- "shells": the full head and body-top shells of media/robot_a.glb, 3 mm apart at least;
- "guard":  the robot's own collision.py point clouds, as drawn (no allowance);
- "lift":   the head may also rise up to +20 mm to clear the body, as the robot does.
"""

from __future__ import annotations

import json
import sys
import time

import numpy as np

import common as M
from common import C, K

SWEEP = np.arange(75.0, 125.01, 2.5)
POSES = [  # (name, pose keywords)
    ("Rest (arms level)", {}),
    ("Sleep (z -17, pitch 5)", {"z": -17, "pitch": 5}),
    ("Nod down 15°", {"pitch": 15}),
    ("Look up 15°", {"pitch": -15}),
    ("Tilt 15°", {"roll": 15}),
    ("Turn 25°", {"yaw": 25}),
    ("Up 10 mm", {"z": 10}),
    ("Curious (z 5, pitch 10, yaw 20)", {"z": 5, "pitch": 10, "yaw": 20}),
]
WRONG = [("Rest", {}), ("Nod down 20°", {"pitch": 20}), ("Tilt 20°", {"roll": 20}), ("Turn 30°", {"yaw": 30}),
         ("Up 10 mm", {"z": 10}), ("Sleep (z -17, pitch 5)", {"z": -17, "pitch": 5})]


def lean_deg() -> float:
    """Mean angle of the rods from vertical at rest (current rod length)."""
    d = K.HEAD_POINTS + [0, 0, K.NEUTRAL_Z] - K.TIPS0
    return float(np.degrees(np.mean(np.arccos(d[:, 2] / np.linalg.norm(d, axis=1)))))


def servo_per_head_deg(axis: str) -> float:
    """Largest arm angle (deg) for 1 deg of head pitch / roll / yaw at rest."""
    return float(np.max(np.abs(np.degrees(K.ik(M.pose(**{axis: 1.0})).joints))))


def rest_info(rod_mm: float) -> dict:
    with M.rod(rod_mm):
        return {
            "rod_mm": rod_mm,
            "neutral_z": K.NEUTRAL_Z,
            "rise_vs_85": K.NEUTRAL_Z - K.neutral_head_z(85.0),
            "lean_deg": lean_deg(),
            "rest_gap_shells": M.shell_gap(np.eye(4)),
            "rest_gap_guard": C.model_gap(np.eye(4)),
            "servo_per_deg": {a: servo_per_head_deg(a) for a in ("pitch", "roll", "yaw")},
            "servo_per_mm_z": float(np.max(np.abs(np.degrees(K.ik(M.pose(z=1.0)).joints)))),
        }


def pose_table(rod_mm: float) -> list[dict]:
    out = []
    with M.rod(rod_mm):
        for name, kw in POSES:
            p = M.pose(**kw)
            r = K.ik(p)
            ok, why, _ = M.check(p)
            out.append({"pose": name, "kw": kw, "ik_ok": bool(r.ok), "joints_deg": np.degrees(r.joints).round(1).tolist(),
                        "max_abs_deg": float(np.max(np.abs(np.degrees(r.joints)))),
                        "gap_shells": M.shell_gap(p), "gap_guard": C.model_gap(p), "ok_shells": ok, "why": why})
    return out


def wrong_table(assumed: float, real: float) -> list[dict]:
    out = []
    for name, kw in WRONG:
        w = M.wrong_rod(M.pose(**kw), assumed, real)
        w.pop("real_pose", None)
        out.append({"pose": name, **w})
    return out


def pr_map(rod_mm: float, step=2.0, lim=50.0) -> dict:
    """Pitch x roll grid: 2 = reachable at rest height, 1 = only with the head lifted, 0 = not."""
    vals = np.arange(-lim, lim + 0.01, step)
    grid = np.zeros((len(vals), len(vals)), int)
    with M.rod(rod_mm):
        for i, pr in enumerate(vals):
            for j, pp in enumerate(vals):
                kw = {"pitch": pp, "roll": pr}
                if M.check(M.pose(**kw))[0]:
                    grid[i, j] = 2
                elif M.feasible(kw, lift=True)[0]:
                    grid[i, j] = 1
    return {"values": vals.tolist(), "grid": grid.tolist()}


def sweep() -> list[dict]:
    rows = []
    for L in SWEEP:
        t = time.time()
        row = rest_info(float(L))
        with M.rod(L):
            row["ranges"] = M.ranges("shells")
            row["ranges_lift"] = M.ranges("shells", lift=True, axes=["pitch", "roll", "yaw"])
            row["ranges_servo"] = M.ranges("none", coarse=2.0)
        for assumed in (85.0, 105.0):
            ww = {}
            for name, kw in (("yaw30", {"yaw": 30}), ("pitch20", {"pitch": 20}), ("roll20", {"roll": 20}), ("z10", {"z": 10})):
                w = M.wrong_rod(M.pose(**kw), assumed, float(L))
                ww[name] = {"rpy": w["got"]["rpy"], "xyz": w["got"]["xyz"], "height_err": w["height_err_mm"]} if w["ok"] else None
            row[f"assume_{assumed:g}"] = ww
        rows.append(row)
        print(f"  {L:6.1f} mm: rest z {row['neutral_z']:.1f}, pitch {row['ranges']['pitch']['min']}..{row['ranges']['pitch']['max']} "
              f"(lift {row['ranges_lift']['pitch']['min']}..{row['ranges_lift']['pitch']['max']}), {time.time() - t:.0f} s", flush=True)
    return rows


# --- printing -----------------------------------------------------------------------------------
def md_rest(infos):
    print("| | " + " | ".join(f"{i['rod_mm']:g} mm" for i in infos) + " |")
    print("| --- | " + " | ".join("---:" for _ in infos) + " |")
    rows = [("Head height at rest (mm, table to head origin)", "neutral_z", "{:.2f}"),
            ("Higher than Pollen's (mm)", "rise_vs_85", "{:+.2f}"),
            ("Rod lean from vertical at rest (deg)", "lean_deg", "{:.1f}"),
            ("Head-to-body gap at rest, full shells (mm)", "rest_gap_shells", "{:.1f}"),
            ("Head-to-body gap at rest, collision.py cloud (mm)", "rest_gap_guard", "{:.1f}"),
            ("Servo deg per 1 mm of lift", "servo_per_mm_z", "{:.2f}")]
    for label, key, f in rows:
        print(f"| {label} | " + " | ".join(f.format(i[key]) for i in infos) + " |")
    for a in ("pitch", "roll", "yaw"):
        print(f"| Servo deg per 1 deg of {a} | " + " | ".join(f"{i['servo_per_deg'][a]:.2f}" for i in infos) + " |")


def md_ranges(by_rod):
    print("| Axis | " + " | ".join(by_rod) + " |")
    print("| --- | " + " | ".join("---" for _ in by_rod) + " |")
    for a, (_, unit, *_r) in M.AXES.items():
        cells = []
        for rr in by_rod.values():
            if a not in rr:
                cells.append("-")
                continue
            r = rr[a]
            cells.append(f"{r['min']:+g} to {r['max']:+g} {unit} ({r['min_by'] if r['min_by'] == r['max_by'] else r['min_by'] + ' / ' + r['max_by']})")
        print(f"| {a} | " + " | ".join(cells) + " |")


def md_poses(tables):
    for rod_mm, rows in tables.items():
        print(f"\n{rod_mm:g} mm rods:\n")
        print("| Pose | arm 1 | arm 2 | arm 3 | arm 4 | arm 5 | arm 6 | largest | gap (shells) | gap (collision.py) |")
        print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
        for r in rows:
            q = " | ".join(f"{v:+.1f}" for v in r["joints_deg"])
            print(f"| {r['pose']} | {q} | {r['max_abs_deg']:.1f}° ({r['max_abs_deg'] * M.US_PER_DEG:.0f} µs) | "
                  f"{r['gap_shells']:.1f}{'' if r['ok_shells'] else ' ✗'} | {r['gap_guard']:.1f} |")


def md_wrong(rows, assumed, real):
    print(f"\nSoftware assumes {assumed:g} mm, rods are {real:g} mm:\n")
    print("| Asked | Got (pitch, roll, yaw deg; x, y, z mm from the real rest pose) | Angle error | Position error | Head height vs belief | Gap where it thinks the head is | Real gap |")
    print("| --- | --- | ---: | ---: | ---: | ---: | ---: |")
    for r in rows:
        g = r["got"]
        print(f"| {r['pose']} | {g['rpy'][1]:+.1f}, {g['rpy'][0]:+.1f}, {g['rpy'][2]:+.1f}; {g['xyz'][0]:+.1f}, {g['xyz'][1]:+.1f}, {g['xyz'][2]:+.1f} | "
              f"{r['angle_err_deg']:.1f}° | {r['motion_err_mm']:.1f} mm | {r['height_err_mm']:+.1f} mm | {r['gap_believed_mm']:.1f} mm | {r['gap_real_mm']:.1f} mm |")


def builder_report(rod_mm: float) -> None:
    lengths = sorted({85.0, 105.0, rod_mm})
    print(f"# Rod-length report for {rod_mm:g} mm rods\n")
    md_rest([rest_info(L) for L in lengths])
    print("\nReachable range, one axis at a time (full CAD shells, 3 mm gap, arms within ±45°):\n")
    rr, rl = {}, {}
    for L in lengths:
        with M.rod(L):
            rr[f"{L:g} mm"] = M.ranges("shells")
            rl[f"{L:g} mm, head may lift 20 mm"] = M.ranges("shells", lift=True, axes=["pitch", "roll", "yaw"])
    md_ranges({**rr, **rl})
    md_poses({rod_mm: pose_table(rod_mm)})
    for a in (85.0, 105.0):
        if a != rod_mm:
            md_wrong(wrong_table(a, rod_mm), a, rod_mm)
    print(f"\nSet it: \"rod_mm\": {rod_mm:g} in 5-software/calibration.json. Then re-check clearance_offset_mm there: "
          "drive the head slowly toward the rim (`reachy pose --pitch .. --z ..`) and note where it really touches.")


def main():
    M.OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    data = {"generated_by": "tools/sim_study/study.py", "us_per_deg": M.US_PER_DEG, "servo_limit_deg": M.SERVO_LIMIT_DEG,
            "min_gap_mm": M.MIN_GAP_MM,
            "geometry": {k: getattr(K, k).round(3).tolist() for k in ("TIPS0", "HEAD_POINTS", "CENTRES", "ANCHORS", "AXES")},
            "body_top_z": float(M._shells()[2])}
    data["rest"] = {f"{L:g}": rest_info(L) for L in (85.0, 105.0)}
    data["ranges"] = {}
    for L in (85.0, 105.0):
        with M.rod(L):
            data["ranges"][f"{L:g}"] = {"shells": M.ranges("shells"), "shells_lift": M.ranges("shells", lift=True, axes=["pitch", "roll", "yaw"]),
                                        "guard": M.ranges("guard"), "servo": M.ranges("none")}
    with M.rod(105.0):
        data["ranges"]["105"]["guard12"] = M.ranges("guard12")
    data["poses"] = {f"{L:g}": pose_table(L) for L in (85.0, 105.0)}
    data["wrong"] = {"85_on_105": wrong_table(85.0, 105.0), "105_on_85": wrong_table(105.0, 85.0)}
    with M.rod(105.0):
        data["sink_to_pollen_height"] = {"joints_deg": np.degrees(K.ik(M.pose(z=-(K.NEUTRAL_Z - K.neutral_head_z(85.0)))).joints).round(1).tolist()}
    print("pitch x roll maps ...", flush=True)
    data["pr_map"] = {f"{L:g}": pr_map(L) for L in (85.0, 105.0)}
    print("sweep ...", flush=True)
    data["sweep"] = sweep()
    (M.OUT / "study.json").write_text(json.dumps(data, indent=1, default=float))
    print("wrote", M.OUT / "study.json", f"in {time.time() - t0:.0f} s")

    print("\n## At rest\n")
    md_rest([data["rest"]["85"], data["rest"]["105"]])
    print("\n## Ranges\n")
    md_ranges({f"{L} mm {m}": data["ranges"][L][m] for L in ("85", "105") for m in ("servo", "shells", "shells_lift", "guard")} | {"105 mm guard12": data["ranges"]["105"]["guard12"]})
    print("\n## Poses")
    md_poses({85.0: data["poses"]["85"], 105.0: data["poses"]["105"]})
    print("\n## Wrong rod")
    md_wrong(data["wrong"]["85_on_105"], 85, 105)
    md_wrong(data["wrong"]["105_on_85"], 105, 85)
    print("\n105 mm rods, head sunk to Pollen's rest height: arms", data["sink_to_pollen_height"]["joints_deg"])

    import plots

    plots.main(data)


if __name__ == "__main__":
    if "--rod" in sys.argv:
        builder_report(float(sys.argv[sys.argv.index("--rod") + 1]))
    else:
        main()
