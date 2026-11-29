"""PNG plots for the rod-length study, from media/sim/study.json.

    python plots.py      # re-draw the plots without recomputing (study.py calls this too)
"""

from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import ListedColormap  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

import common as M  # noqa: E402

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00a888"  # categorical slots 1-3 (dataviz reference palette)
INK, MUTED, GRID = "#191919", "#666666", "#e3e3e3"
ROD_COLOUR = {"85": BLUE, "105": ORANGE}

plt.rcParams.update({
    "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
    "font.size": 12, "axes.titlesize": 14, "axes.titleweight": "bold", "axes.labelcolor": INK,
    "axes.edgecolor": "#bdbdbd", "xtick.color": MUTED, "ytick.color": MUTED, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
    "lines.linewidth": 2.2, "legend.frameon": False,
})


def save(fig, name):
    path = M.OUT / name
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("wrote", path)


def mark_rods(ax):
    for L, c, lab in ((85, BLUE, "Pollen 85"), (105, ORANGE, "ours 105")):
        ax.axvline(L, color=c, lw=1.2, ls=(0, (4, 3)), zorder=0)
        ax.text(L + 0.6, 0.02, lab, color=c, transform=ax.get_xaxis_transform(), ha="left", va="bottom", fontsize=9, fontweight="bold",
                bbox=dict(fc="white", ec="none", pad=1, alpha=0.8))


def neutral_height(data):
    s = data["sweep"]
    L = [r["rod_mm"] for r in s]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.4))
    ax = axes[0]
    ax.plot(L, [r["neutral_z"] for r in s], color=INK)
    for k, c in ROD_COLOUR.items():
        z = data["rest"][k]["neutral_z"]
        ax.plot(float(k), z, "o", ms=9, color=c, mec="white", mew=2, zorder=3)
        ax.annotate(f"{z:.1f} mm", (float(k), z), xytext=(10, -14), textcoords="offset points", color=INK, fontsize=11)
    ax.set(title="Head height at rest", xlabel="rod length, ball centre to ball centre (mm)", ylabel="table to head origin (mm)")
    mark_rods(ax)
    ax = axes[1]
    ax.plot(L, [r["lean_deg"] for r in s], color=INK)
    for k, c in ROD_COLOUR.items():
        ax.plot(float(k), data["rest"][k]["lean_deg"], "o", ms=9, color=c, mec="white", mew=2, zorder=3)
    ax.set(title="Rod lean from vertical at rest", xlabel="rod length (mm)", ylabel="degrees")
    mark_rods(ax)
    fig.tight_layout(w_pad=3)
    save(fig, "neutral_height.png")


def side_view(data):
    """Side sketch (x-z) of the six legs at rest, 85 vs 105, from the kinematics' own points."""
    g = {k: np.array(v) for k, v in data["geometry"].items()}
    fig, ax = plt.subplots(figsize=(8, 6.4))
    ax.axhline(0, color="#bdbdbd", lw=1)
    ax.axhline(data["body_top_z"], color=MUTED, lw=1, ls=(0, (2, 3)))
    ax.text(-95, data["body_top_z"] + 2, "top rim of the body", color=MUTED, fontsize=10)
    ax.plot([-60, 75], [g["TIPS0"][0, 2]] * 2, color="#9e9e9e", lw=6, solid_capstyle="round", alpha=0.35)
    ax.text(-95, g["TIPS0"][0, 2] - 9, "servo deck, arms level", color=MUTED, fontsize=10)
    for k, c in ROD_COLOUR.items():
        z = data["rest"][k]["neutral_z"]
        hp = g["HEAD_POINTS"] + [0, 0, z]
        for i in range(6):
            ax.plot([g["CENTRES"][i, 0], g["TIPS0"][i, 0]], [g["CENTRES"][i, 2], g["TIPS0"][i, 2]], color="#5f5f5f", lw=3)
            ax.plot([g["TIPS0"][i, 0], hp[i, 0]], [g["TIPS0"][i, 2], hp[i, 2]], color=c, lw=2)
        ax.plot([hp[:, 0].min() - 8, hp[:, 0].max() + 8], [z, z], color=c, lw=7, solid_capstyle="round")
        ax.annotate(f"{k} mm rods: head at {z:.1f} mm", (hp[:, 0].max() + 10, z), xytext=(8, 0), textcoords="offset points",
                    va="center", color=c, fontweight="bold")
    ax.annotate("", (60, data["rest"]["105"]["neutral_z"]), (60, data["rest"]["85"]["neutral_z"]),
                arrowprops=dict(arrowstyle="<->", color=INK, lw=1.4))
    ax.text(63, (data["rest"]["105"]["neutral_z"] + data["rest"]["85"]["neutral_z"]) / 2,
            f"+{data['rest']['105']['rise_vs_85']:.1f} mm", va="center", color=INK, fontsize=11)
    ax.set(title="Side view at rest: the same arms, longer rods", xlabel="x, forward (mm)", ylabel="z, up from the table (mm)",
           xlim=(-100, 150), ylim=(60, 200), aspect="equal")
    ax.grid(False)
    save(fig, "side_view_85_vs_105.png")


def ranges_vs_rod(data):
    s = data["sweep"]
    L = np.array([r["rod_mm"] for r in s])
    fig, axes = plt.subplots(2, 2, figsize=(12, 8.4), sharex=True)
    for ax, (axis, unit) in zip(axes.ravel(), (("pitch", "deg"), ("roll", "deg"), ("yaw", "deg"), ("z", "mm"))):
        servo = np.array([[r["ranges_servo"][axis]["min"], r["ranges_servo"][axis]["max"]] for r in s])
        rest = np.array([[r["ranges"][axis]["min"], r["ranges"][axis]["max"]] for r in s])
        ax.fill_between(L, servo[:, 0], servo[:, 1], color="#ececec", lw=0, label="servos alone (±45°)")
        if axis != "z":
            lift = np.array([[r["ranges_lift"][axis]["min"], r["ranges_lift"][axis]["max"]] for r in s])
            ax.fill_between(L, lift[:, 0], lift[:, 1], color=AQUA, alpha=0.28, lw=0, label="no collision, head may lift 20 mm")
            ax.plot(L, lift[:, 0], color=AQUA, lw=1.6)
            ax.plot(L, lift[:, 1], color=AQUA, lw=1.6)
        ax.fill_between(L, rest[:, 0], rest[:, 1], color=AQUA, alpha=0.75, lw=0, label="no collision, at rest height")
        ax.axhline(0, color="#9e9e9e", lw=0.8)
        ax.set(title=f"{axis} ({unit})" + (": ±90° is the search's end" if axis == "yaw" else ""), ylabel=unit)
        mark_rods(ax)
        if axis in ("z",):
            ax.set_xlabel("rod length (mm)")
        if axis == "yaw":
            ax.set_xlabel("rod length (mm)")
    h, lab = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.02))
    fig.suptitle("How far the head can go, one axis at a time (full CAD shells, 3 mm gap)", fontweight="bold", fontsize=15)
    fig.tight_layout(rect=(0, 0.04, 1, 0.97), h_pad=2.5, w_pad=3)
    save(fig, "range_vs_rod_length.png")


def pr_maps(data):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.8))
    for ax, k in zip(axes, ("85", "105")):
        m = data["pr_map"][k]
        v = np.array(m["values"])
        grid = np.array(m["grid"])
        c = ROD_COLOUR[k]
        cmap = ListedColormap(["#ffffff", matplotlib.colors.to_hex(np.array(matplotlib.colors.to_rgb(c)) * 0.35 + 0.65), c])
        st = v[1] - v[0]
        ax.imshow(grid, origin="lower", cmap=cmap, vmin=0, vmax=2, extent=(v[0] - st / 2, v[-1] + st / 2, v[0] - st / 2, v[-1] + st / 2),
                  interpolation="nearest")
        ax.set(title=f"{k} mm rods", xlabel="pitch (deg, + = nod down)", ylabel="roll (deg)")
        ax.grid(color="#00000018")
        n2, n1 = (grid == 2).mean() * 100, (grid >= 1).mean() * 100
        ax.text(0.02, 0.02, f"{n2:.0f}% at rest height\n{n1:.0f}% with lift", transform=ax.transAxes, fontsize=10, color=INK,
                bbox=dict(fc="white", ec="#d0d0d0", boxstyle="round,pad=0.4"))
        ax.legend(handles=[Patch(color=c, label="reachable at rest height"),
                           Patch(color=matplotlib.colors.to_hex(np.array(matplotlib.colors.to_rgb(c)) * 0.35 + 0.65), label="only if the head lifts (≤ 20 mm)"),
                           Patch(fc="white", ec="#bdbdbd", label="servo limit or collision")], loc="upper right", fontsize=9, frameon=True)
    fig.suptitle("Pitch and roll together: where the head can go (full CAD shells, arms ±45°)", fontweight="bold", fontsize=15)
    fig.tight_layout(rect=(0, 0, 1, 0.95), w_pad=3)
    save(fig, "pitch_roll_map.png")


def wrong_rod(data):
    s = data["sweep"]
    L = np.array([r["rod_mm"] for r in s])
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6))
    specs = [("yaw30", 2, 30.0, "Asked to turn 30°: the head turns"), ("pitch20", 1, 20.0, "Asked to nod 20°: the head nods")]
    for ax, (key, idx, asked, title) in zip(axes[:2], specs):
        for assumed, c in (("85", BLUE), ("105", ORANGE)):
            y = [r[f"assume_{assumed}"][key]["rpy"][idx] if r[f"assume_{assumed}"][key] else np.nan for r in s]
            ax.plot(L, y, color=c, label=f"software set to {assumed} mm")
        ax.axhline(asked, color=INK, lw=1, ls=(0, (2, 2)))
        ax.text(L[0], asked, " asked", va="bottom", color=INK, fontsize=10)
        ax.set(title=title, xlabel="real rod length (mm)", ylabel="degrees")
    ax = axes[2]
    for assumed, c in (("85", BLUE), ("105", ORANGE)):
        ax.plot(L, [r[f"assume_{assumed}"]["yaw30"]["height_err"] if r[f"assume_{assumed}"]["yaw30"] else np.nan for r in s], color=c,
                label=f"software set to {assumed} mm")
    ax.axhline(0, color=INK, lw=1, ls=(0, (2, 2)))
    ax.set(title="Head height: real minus believed", xlabel="real rod length (mm)", ylabel="mm (+ = higher than it thinks)")
    axes[0].legend(loc="upper left")
    fig.suptitle("A wrong rod_mm: the same servo angles on the real rods", fontweight="bold", fontsize=15)
    fig.tight_layout(rect=(0, 0, 1, 0.93), w_pad=3)
    save(fig, "wrong_rod_error.png")


def pose_angles(data):
    names = [r["pose"] for r in data["poses"]["85"]]
    y = np.arange(len(names))
    fig, ax = plt.subplots(figsize=(10, 5.6))
    h = 0.36
    for off, k in ((-h / 2, "85"), (h / 2, "105")):
        vals = [r["max_abs_deg"] for r in data["poses"][k]]
        ax.barh(y + off, vals, height=h - 0.04, color=ROD_COLOUR[k], label=f"{k} mm rods")
        for yi, v in zip(y + off, vals):
            ax.text(v + 0.5, yi, f"{v:.1f}°", va="center", fontsize=9, color=INK)
    ax.axvline(M.SERVO_LIMIT_DEG, color=INK, lw=1, ls=(0, (2, 2)))
    ax.text(M.SERVO_LIMIT_DEG + 0.6, 2.0, "software limit ±45°", fontsize=10, color=INK, rotation=90, va="center")
    ax.set_yticks(y, names)
    ax.invert_yaxis()
    ax.set(title="Largest arm angle for some everyday poses", xlabel="degrees from level (11.1 µs per degree on an MG90S)")
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, 48)
    ax.legend(loc="lower right", bbox_to_anchor=(0.93, 0.0))
    save(fig, "pose_arm_angles.png")


def servo_gain(data):
    s = data["sweep"]
    L = [r["rod_mm"] for r in s]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))
    for a, c in (("pitch", BLUE), ("roll", ORANGE), ("yaw", AQUA)):
        axes[0].plot(L, [r["servo_per_deg"][a] for r in s], color=c, label=a)
    axes[0].set(title="Arm degrees per degree of head turn", xlabel="rod length (mm)", ylabel="arm deg / head deg")
    axes[0].legend()
    axes[1].plot(L, [r["servo_per_mm_z"] for r in s], color=INK)
    axes[1].set(title="Arm degrees per mm of lift", xlabel="rod length (mm)", ylabel="arm deg / mm", ylim=(0, 1.6))
    axes[0].set_ylim(0, 0.8)
    for ax in axes:
        mark_rods(ax)
    fig.tight_layout(w_pad=3)
    save(fig, "servo_gain_vs_rod_length.png")


def main(data=None):
    data = data or json.loads((M.OUT / "study.json").read_text())
    neutral_height(data)
    side_view(data)
    ranges_vs_rod(data)
    pr_maps(data)
    wrong_rod(data)
    pose_angles(data)
    servo_gain(data)


if __name__ == "__main__":
    main()
