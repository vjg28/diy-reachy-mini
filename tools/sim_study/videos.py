"""The study's videos, rendered with MuJoCo from media/robot_a.glb and posed by the repo's own
IK/FK (5-software/src/reachy/kinematics.py).

    python videos.py            # both videos, posters and the GIF, into media/sim/
    python videos.py --quick    # 12 fps drafts, to check framing

1. rods_85_vs_105.mp4: the same head motion (nod, tilt, look around, up/down) on Pollen's
   85 mm rods (left) and our 105 mm rods (right). Each side runs its own IK.
2. wrong_rod_setting.mp4: the software assumes 85 mm rods; the robot has 105 mm ones. Left:
   what the software believes. Right: where the head really goes (FK of the same servo angles
   on 105 mm rods), with the pose that was asked for as a blue ghost.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import common as M
import scene as SC
from common import K

FPS = 30
W, H = 1920, 1080
FONT = Path(__import__("matplotlib").get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"
FONT_B = FONT.with_name("DejaVuSans-Bold.ttf")
INK, MUTED, BLUE, ORANGE = (22, 32, 28), (86, 100, 94), (37, 125, 224), (226, 104, 60)

# (seconds to get there, label, pose keywords): each leg is a minimum-jerk move.
MOTION = [
    (0.8, "Rest", {}),
    (1.0, "Nod", {"pitch": 15}),
    (1.0, "Nod", {"pitch": -15}),
    (0.8, "Nod", {}),
    (1.0, "Tilt", {"roll": 15}),
    (1.2, "Tilt", {"roll": -15}),
    (0.8, "Tilt", {}),
    (1.1, "Look around", {"yaw": 25}),
    (1.4, "Look around", {"yaw": -25}),
    (1.0, "Look around", {}),
    (0.9, "Up and down", {"z": 10}),
    (1.2, "Up and down", {"z": -10}),
    (0.9, "Up and down", {}),
    (0.6, "Rest", {}),
]
KEYS = ("x", "y", "z", "roll", "pitch", "yaw")


def minjerk(s):
    s = np.clip(s, 0, 1)
    return s**3 * (10 - 15 * s + 6 * s * s)


def timeline(motion=MOTION, fps=FPS):
    """[(label, {pose kw})] per frame."""
    frames, prev = [], {k: 0.0 for k in KEYS}
    for dur, label, kw in motion:
        goal = {k: float(kw.get(k, 0.0)) for k in KEYS}
        n = max(1, int(round(dur * fps)))
        for i in range(1, n + 1):
            s = minjerk(i / n)
            frames.append((label, {k: prev[k] + (goal[k] - prev[k]) * s for k in KEYS}))
        prev = goal
    return frames


def font(size, bold=False):
    return ImageFont.truetype(str(FONT_B if bold else FONT), size)


def fmt_pose(kw):
    return f"pitch {kw['pitch']:+5.1f}°   roll {kw['roll']:+5.1f}°   yaw {kw['yaw']:+5.1f}°   z {kw['z']:+5.1f} mm"


def panel_text(img, title, colour, lines, x0):
    band = Image.new("RGBA", (W // 2, 92 + 40 * 3), (255, 255, 255, 215))
    img.paste(band, (x0, 0), band)
    d = ImageDraw.Draw(img)
    d.rectangle([x0 + 36, 40, x0 + 46, 92], fill=colour)
    d.text((x0 + 62, 34), title, font=font(44, True), fill=INK)
    y = 100
    for ln in lines:
        d.text((x0 + 62, y), ln, font=font(28), fill=MUTED)
        y += 40


def encode(frames_iter, path: Path, fps=FPS, crf=27):
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
           "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", str(crf), "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", str(path)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    poster = None
    for i, (img, keep) in enumerate(frames_iter):
        p.stdin.write(np.asarray(img.convert("RGB")).tobytes())
        if keep:
            poster = img.copy()
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg failed")
    if poster is not None:
        poster.convert("RGB").save(path.with_name(path.stem + "_poster.jpg"), quality=88)
    print("wrote", path, f"{path.stat().st_size / 1e6:.1f} MB")


def lifted(kw: dict) -> tuple[np.ndarray, float]:
    """The pose, raised just enough (<= 20 mm) for the full CAD shells to keep 3 mm apart, as the
    robot's own guard raises it (collision.lift_to_safe). Current rod length. (pose, lift mm)."""
    p = K.create_head_pose(**kw)
    if M.check(p)[0]:
        return p, 0.0
    lo, hi = 0.0, M.LIMITS.z[1] - kw.get("z", 0.0)
    top = K.create_head_pose(**{**kw, "z": kw.get("z", 0.0) + hi})
    if not M.check(top)[0]:
        return p, float("nan")  # cannot clear: shown as is
    while hi - lo > 0.1:
        mid = (lo + hi) / 2
        if M.check(K.create_head_pose(**{**kw, "z": kw.get("z", 0.0) + mid}))[0]:
            hi = mid
        else:
            lo = mid
    return K.create_head_pose(**{**kw, "z": kw.get("z", 0.0) + hi}), hi


def smooth_lifts(lifts, fps):
    """Ramp the lift in and out (a running max then mean over 0.25 s), as moves.py does."""
    x = np.nan_to_num(np.asarray(lifts, float))
    w = max(1, int(0.25 * fps))
    pad = np.pad(x, w, mode="edge")
    mx = np.array([pad[i:i + 2 * w + 1].max() for i in range(len(x))])
    pad2 = np.pad(mx, w, mode="edge")
    return np.maximum(np.convolve(pad2, np.ones(2 * w + 1) / (2 * w + 1), mode="valid"), x)


def video_compare(fps=FPS, out=M.OUT / "rods_85_vs_105.mp4"):
    frames = timeline(fps=fps)
    robots = [SC.Robot(85.0, width=W // 2, height=H), SC.Robot(105.0, width=W // 2, height=H)]
    cam = SC.camera()
    info, lifts = [], []
    for r in robots:
        info.append(K.neutral_head_z(r.rod_mm))
        with M.rod(r.rod_mm):
            lifts.append(smooth_lifts([lifted(kw)[1] for _, kw in frames], fps))
        print(f"{r.rod_mm:g} mm: head lifted on {np.mean(lifts[-1] > 0.05) * 100:.0f}% of frames, up to {lifts[-1].max():.1f} mm")
    poster_at = next(i for i, (lab, kw) in enumerate(frames) if lab == "Look around" and kw["yaw"] > 24)

    def gen():
        for n, (label, kw) in enumerate(frames):
            canvas = Image.new("RGB", (W, H), (255, 255, 255))
            for side, r in enumerate(robots):
                lift = float(lifts[side][n])
                with M.rod(r.rod_mm):
                    p = K.create_head_pose(**{**kw, "z": kw["z"] + lift})
                    res = K.ik(p)
                r.pose(p, res.joints)
                canvas.paste(Image.fromarray(r.render(cam)), (side * W // 2, 0))
                q = np.degrees(res.joints)
                title = "Pollen's rods: 85 mm" if side == 0 else "Our rods: 105 mm"
                panel_text(canvas, title, BLUE if side == 0 else ORANGE, [
                    f"head at rest: {info[side]:.1f} mm above the table",
                    "arms: " + "  ".join(f"{v:+5.1f}" for v in q) + "  °",
                    f"lifted {lift:4.1f} mm to clear the body" if lift > 0.05 else "no lift needed",
                ], side * W // 2)
            d = ImageDraw.Draw(canvas)
            d.line([(W // 2, 30), (W // 2, H - 110)], fill=(214, 223, 219), width=2)
            d.rounded_rectangle([W // 2 - 520, H - 96, W // 2 + 520, H - 30], radius=14, fill=(243, 245, 244))
            d.text((W // 2, H - 63), f"{label}:  {fmt_pose(kw)}", font=font(30, True), fill=INK, anchor="mm")
            yield canvas, n == poster_at

    encode(gen(), out, fps=fps)
    return out


WRONG_MOTION = [
    (0.8, "Rest", {}),
    (1.2, "Nod down 20°", {"pitch": 20}),
    (0.6, "Nod down 20°", {"pitch": 20}),
    (1.0, "Rest", {}),
    (1.4, "Turn 30°", {"yaw": 30}),
    (0.8, "Turn 30°", {"yaw": 30}),
    (1.4, "Turn -30°", {"yaw": -30}),
    (0.8, "Turn -30°", {"yaw": -30}),
    (1.2, "Rest", {}),
    (1.2, "Sleep pose (z -17, pitch 5)", {"z": -17, "pitch": 5}),
    (0.8, "Sleep pose (z -17, pitch 5)", {"z": -17, "pitch": 5}),
    (1.0, "Rest", {}),
]


def video_wrong(fps=FPS, assumed=85.0, real=105.0, out=M.OUT / "wrong_rod_setting.mp4"):
    frames = timeline(WRONG_MOTION, fps)
    belief = SC.Robot(assumed, width=W // 2, height=H)
    truth = SC.Robot(real, ghost=True, width=W // 2, height=H)
    cam = SC.camera(azimuth=140.0)
    dz = K.neutral_head_z(real) - K.neutral_head_z(assumed)
    poster_at = next(i for i, (lab, kw) in enumerate(frames) if kw["yaw"] > 29.9)

    def gen():
        for n, (label, kw) in enumerate(frames):
            p = K.create_head_pose(**kw)
            with M.rod(assumed):
                q = K.ik(p).joints
            belief.pose(p, q)
            with M.rod(real):
                got = K.fk(q)
            truth.pose(got, q, ghost=p)
            canvas = Image.new("RGB", (W, H), (255, 255, 255))
            canvas.paste(Image.fromarray(belief.render(cam)), (0, 0))
            canvas.paste(Image.fromarray(truth.render(cam)), (W // 2, 0))
            g = M.rpy_deg(got)
            panel_text(canvas, f"What the software thinks ({assumed:g} mm)", BLUE,
                       [f"asked: pitch {kw['pitch']:+.1f}°  yaw {kw['yaw']:+.1f}°  z {kw['z']:+.1f} mm",
                        "same servo angles go to both sides"], 0)
            panel_text(canvas, f"What the robot does ({real:g} mm)", ORANGE,
                       [f"got:   pitch {g[1]:+.1f}°  yaw {g[2]:+.1f}°  z {got[2, 3]:+.1f} mm",
                        f"and the head sits {dz:.1f} mm higher than it believes",
                        "blue ghost: the pose asked for (from the real rest height)"], W // 2)
            d = ImageDraw.Draw(canvas)
            d.line([(W // 2, 30), (W // 2, H - 110)], fill=(214, 223, 219), width=2)
            d.rounded_rectangle([W // 2 - 520, H - 96, W // 2 + 520, H - 30], radius=14, fill=(243, 245, 244))
            d.text((W // 2, H - 63), label, font=font(30, True), fill=INK, anchor="mm")
            yield canvas, n == poster_at

    encode(gen(), out, fps=fps)
    return out


def gif(src: Path, out: Path, start=0.0, seconds=None, width=480, fps=12):
    """A small looping GIF from a video (two-pass palette)."""
    trim = ["-ss", str(start)] + (["-t", str(seconds)] if seconds else [])
    vf = f"fps={fps},scale={width}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *trim, "-i", str(src), "-vf", vf, "-loop", "0", str(out)], check=True)
    print("wrote", out, f"{out.stat().st_size / 1e6:.1f} MB")


def main(argv):
    fps = 12 if "--quick" in argv else FPS
    if "--wrong-only" not in argv:
        a = video_compare(fps)
        gif(a, M.OUT / "rods_85_vs_105.gif")
    video_wrong(fps)


if __name__ == "__main__":
    main(sys.argv[1:])
