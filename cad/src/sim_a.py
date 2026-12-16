"""Option A in MuJoCo: Pollen's MJCF, rebuilt with option A's servos, masses and parts.

    cadgen +0.8.0 run src/sim_a.py          # writes MJCF/scene_a.xml, MJCF/reachy_mini_a.xml and MJCF/meshes/
    uv run --no-project --with mujoco --with numpy python src/sim_run.py   # checks it, drives it, renders it

MJCF, not URDF: the head hangs on six rods, a closed loop, and URDF holds only trees. Pollen's
MJCF closes the loops with five `connect` equalities, and Pollen's SDK simulates that file, so
option A's model is that file with option A's changes:

- every actuated joint is an MG90S: a position servo whose torque is clipped at its stall at
  5 V, with a velocity term so it slows to its no-load speed (0.1 s per 60 degrees) as a DC
  motor does; the gain makes it reach full torque 8 degrees off target (estimates, below);
- the rods' ball joints get an RC ball link's light friction (Pollen's file gives them a
  motor's 0.1 N.m, which alone would hold back an MG90S);
- the body turns +-90 degrees (Pollen: +-160), against the bearing's and the cables' drag;
- option A's own parts (torque_report.extras_a: the hub, sound card, amplifier, controller,
  their printed bay and shelf, the cables, the MG90S-for-XL330 swap) are merged into the
  turning body's and the head's inertials;
- the parts option A replaces (the Dynamixels, the tricap, the main plate, the arms, the foot,
  the 85 mm bearing, the Arducam, the eye glasses) are left out of the visuals, and option A's
  parts are drawn instead, each on the body it moves with;
- the eye camera moves to the big eye, at the OV4689's lens, with its field of view.

MJCF/ is written, not committed: Pollen's meshes it points at are fetched (fetch_reference.py).
"""

import argparse
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import build123d as bd
import numpy as np

import antenna as A
import base as B
import base_a as BA
import camera as C
import electronics as E
import head_drive as H
import torque_report as T
from lib import layout as L
from lib import reference as R
from lib import stewart as S
from lib.servos import MG90S, frame_location, servo_body

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "MJCF"
MESHES = OUT / "meshes"

# --- the MG90S as a MuJoCo position servo (5 V) ----------------------------------------------
STALL = MG90S.stall_torque_6v * T.STALL_5V  # N.m
NO_LOAD_SPEED = np.radians(60) / 0.10  # rad/s, the datasheet's 0.1 s per 60 degrees at 4.8 V
FULL_TORQUE_ERROR = np.radians(8.0)  # how far off target it pushes with full torque (estimate)
MG90S_CLASS = {
    "joint": {"damping": "0.005", "frictionloss": "0.01", "armature": "0.0006"},  # gear train (estimates)
    "position": {
        "kp": f"{STALL / FULL_TORQUE_ERROR:.4f}",
        "kv": f"{STALL / NO_LOAD_SPEED:.5f}",  # torque falls to 0 at the no-load speed
        "forcerange": f"{-STALL:.4f} {STALL:.4f}",
    },
}
BALL_LINK = {"damping": "0.0005", "frictionloss": "0.002", "armature": "0.0001"}  # an M3 RC ball link (estimates)
YAW_RANGE = np.radians(90.0)
ANTENNA_RANGE = np.radians(90.0)
ACTUATED = ["yaw_body"] + [f"stewart_{i}" for i in range(1, 7)] + ["right_antenna", "left_antenna"]

# --- what option A draws differently ----------------------------------------------------------
HIDDEN = {  # Pollen's meshes option A replaces, by body
    "body_foot_3dprint": {"body_foot_3dprint", "body_turning_3dprint", "dc15_a01_horn_dummy"},
    "body_down_3dprint": {"bearing_85x110x13", "stewart_main_plate_3dprint", "stewart_tricap_3dprint"},
    "xl_330": {"antenna_holder_l_3dprint", "antenna_holder_r_3dprint", "arducam", "pp01102_arducam_carter", "big_lens_d40", "small_lens_d30"},
    "horn": {"dc15_a01_horn_dummy", "mp01062_stewart_arm_3", "antenna_interface_3dprint"},
}
DYNAMIXEL = ("dc15_", "phs_", "bts2_", "b3b_eh")
SHELLS = {"body_down_3dprint", "body_top_3dprint", "head_back_3dprint", "head_front_3dprint", "head_mic_3dprint"}  # geom group 4: hide it to see inside  # the servo dummies, their screws and plugs
HORNS = ["dc15_a01_horn_dummy"] + [f"dc15_a01_horn_dummy_{i}" for i in range(2, 7)]
ANTENNA_HORNS = {"right": "dc15_a01_horn_dummy_7", "left": "dc15_a01_horn_dummy_8"}
CAMERA_VFOV = 53.8  # degrees: the OV4689's 92 diagonal (2.88 mm lens) on a 16:9 frame, 84 across


def parts():
    """{MJCF body: [option A's parts on it, placed at the home pose, mm]}."""
    legs = S.legs()
    out = {
        "world": [BA.foot().shape, BA.base_cap_a().shape, B.bearing_6012(), frame_location(*BA.yaw_servo_frame()) * servo_body(MG90S)],
        "body_down_3dprint": [
            B.bearing_adapter().shape, BA.yaw_coupler_a().shape, H.stewart_plate().shape, H.speaker_tray().shape,
            E.electronics_bay().shape, E.controller_board(),
            *[H.spacer_location(x, y) * H.plate_spacer().shape for x, y in L.PLATE_SCREWS],
            *[H.servo_location(leg) * servo_body(MG90S) for leg in legs],
        ],
        "xl_330": [
            C.camera_holder().shape, C.hub_shelf().shape, C.ov4689(), *C.eye_windows(), *C.head_modules(),
            *[getattr(A, f"antenna_holder_{s}")().shape for s in ("left", "right")],
            *[A.servo_location(s) * servo_body(MG90S) for s in ("left", "right")],
        ],
    }
    for horn, leg in zip(HORNS, legs):
        out[horn] = [H.arm_location(leg) * H.crank_arm().shape]
    for side, horn in ANTENNA_HORNS.items():
        out[horn] = [A.interface_location(side) * A.antenna_interface().shape]
    return out


def _quat(m):
    """A rotation matrix's (w, x, y, z)."""
    w = np.sqrt(max(0.0, 1 + m[0, 0] + m[1, 1] + m[2, 2])) / 2
    x = np.copysign(np.sqrt(max(0.0, 1 + m[0, 0] - m[1, 1] - m[2, 2])) / 2, m[2, 1] - m[1, 2])
    y = np.copysign(np.sqrt(max(0.0, 1 - m[0, 0] + m[1, 1] - m[2, 2])) / 2, m[0, 2] - m[2, 0])
    z = np.copysign(np.sqrt(max(0.0, 1 - m[0, 0] - m[1, 1] + m[2, 2])) / 2, m[1, 0] - m[0, 1])
    return np.array([w, x, y, z])


def _fmt(v):
    return " ".join(f"{float(x):.6g}" for x in v)


def _world(body):
    return np.eye(4) if body == "world" else R.bodies()[body].world


def _local(body, p_mm):
    """A world point (mm) in a body's frame (m)."""
    t = _world(body)
    return t[:3, :3].T @ (np.asarray(p_mm) - t[:3, 3]) / 1000.0


def _colour(shape):
    c = getattr(shape, "color", None)
    if isinstance(c, str) and c.startswith("#"):
        h = c[1:]
        return [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)] + [int(h[6:8], 16) / 255 if len(h) == 8 else 1.0]
    if c is not None:  # a build123d Color
        return list(tuple(c))
    # a model's .shape carries no colour: the robot's, as robot_a draws them
    dark = getattr(shape, "label", "") in {"foot", "base_cap_a", "camera_holder", "hub_shelf", "antenna_interface"}
    return [0.165, 0.165, 0.18, 1.0] if dark else [0.91, 0.89, 0.85, 1.0]


def merge_inertial(el, body, points):
    """Fold point masses (kg, world mm) into a body's <inertial>, about its new centre."""
    m0 = float(el.get("mass"))
    c0 = np.array([float(v) for v in el.get("pos").split()])
    a = [float(v) for v in el.get("fullinertia").split()]
    i0 = np.array([[a[0], a[3], a[4]], [a[3], a[1], a[5]], [a[4], a[5], a[2]]])
    pts = [(m, _local(body, p)) for m, p in points]
    mass = m0 + sum(m for m, _ in pts)
    com = (m0 * c0 + sum(m * p for m, p in pts)) / mass

    def shift(m, d):
        return m * ((d @ d) * np.eye(3) - np.outer(d, d))

    inertia = i0 + shift(m0, c0 - com) + sum(shift(m, p - com) for m, p in pts)
    assert np.all(np.linalg.eigvalsh(inertia) > 0), body
    el.set("mass", f"{mass:.6g}")
    el.set("pos", _fmt(com))
    el.set("fullinertia", _fmt([inertia[0, 0], inertia[1, 1], inertia[2, 2], inertia[0, 1], inertia[0, 2], inertia[1, 2]]))
    return mass


def resize_rods(root, bodies, rod_mm):
    """Stretch Pollen's rods along their length at constant density."""
    legs, _ = S.option_a_geometry(rod_mm)
    scale = rod_mm / S.legs()[-1].rod
    root.find(".//mesh[@file='stewart_link_rod.stl']").set("scale", _fmt([scale, 1, 1]))
    for i, leg in enumerate(legs, 1):
        name = R.joints()[f"passive_{i}"].body
        rod = bodies[name]
        end = rod.find(f"site[@name='closing_{i}_1']") if i < 6 else bodies["xl_330"]
        offset = np.fromstring(end.get("pos"), sep=" ")
        axis = offset / np.linalg.norm(offset)
        target = _local(name, leg.head_ball)
        direction = target / np.linalg.norm(target)
        # Shortest rotation from the reference rod to its new direction in the rod frame.
        turn = R.quat_to_matrix([1 + axis @ direction, *np.cross(axis, direction)])
        rod.set("quat", _fmt(_quat(R.quat_to_matrix(rod.get("quat").split()) @ turn)))
        end.set("pos", _fmt(offset * scale))
        if i == 6:  # the head must stay level as its parent rod tilts
            end.set("quat", _fmt(_quat(turn.T @ R.quat_to_matrix(end.get("quat").split()))))

        geom = rod.find("geom[@mesh='stewart_link_rod']")
        geom.set("pos", _fmt(np.fromstring(geom.get("pos"), sep=" ") * scale))
        inertial = rod.find("inertial")
        inertial.set("mass", f"{float(inertial.get('mass')) * scale:.9g}")
        inertial.set("pos", _fmt(np.fromstring(inertial.get("pos"), sep=" ") * scale))
        # Stretch the second moment along the rod, which is not always the body's X axis.
        xx, yy, zz, xy, xz, yz = np.fromstring(inertial.get("fullinertia"), sep=" ")
        inertia = np.array([[xx, xy, xz], [xy, yy, yz], [xz, yz, zz]])
        moment = np.trace(inertia) / 2 * np.eye(3) - inertia
        stretch = np.eye(3) + (scale - 1) * np.outer(axis, axis)
        moment = scale * stretch @ moment @ stretch.T
        inertia = np.trace(moment) * np.eye(3) - moment
        inertial.set("fullinertia", _fmt([*inertia.diagonal(), inertia[0, 1], inertia[0, 2], inertia[1, 2]]))


def build(rod_mm=None):
    tree = ET.parse(R.MJCF)
    root = tree.getroot()
    root.set("model", "reachy_mini_hobby_a")
    root.find("compiler").set("meshdir", str(Path("..") / "reference" / "mjcf" / "assets"))
    bodies = {b.get("name"): b for b in root.iter("body") if b.get("name")}
    if rod_mm is not None:
        resize_rods(root, bodies, rod_mm)

    # the MG90S class, on every actuated joint and its actuator
    defaults = root.find("default")
    mg = ET.SubElement(defaults, "default", {"class": "mg90s"})
    for tag, attrs in MG90S_CLASS.items():
        ET.SubElement(mg, tag, attrs)
    ET.SubElement(ET.SubElement(defaults, "default", {"class": "ball_link"}), "joint", BALL_LINK)
    for j in root.iter("joint"):
        if j.get("name") in ACTUATED:
            j.set("class", "mg90s")
        elif j.get("name", "").startswith("passive"):  # Pollen's file gives them a motor's friction
            j.set("class", "ball_link")
    for name, rng in (("yaw_body", YAW_RANGE), ("right_antenna", ANTENNA_RANGE), ("left_antenna", ANTENNA_RANGE)):
        j = next(j for j in root.iter("joint") if j.get("name") == name)
        j.set("range", f"{-rng:.6f} {rng:.6f}")
    yaw = next(j for j in root.iter("joint") if j.get("name") == "yaw_body")
    yaw.set("frictionloss", f"{T.YAW_DRAG}")
    for act in root.find("actuator"):
        act.set("class", "mg90s")
        act.set("inheritrange", "1")

    # Pollen's collision meshes are not fetched (fetch_reference.py): their geoms go, the robot
    # needs no contact to drive its linkage
    asset = root.find("asset")
    missing = set()
    for mesh in list(asset.findall("mesh")):
        if not (R.ASSETS / mesh.get("file")).exists():
            missing.add(mesh.get("name") or Path(mesh.get("file")).stem)
            asset.remove(mesh)
    for body in root.iter("body"):
        for g in list(body.findall("geom")):
            if g.get("mesh") in missing:
                body.remove(g)

    # Pollen's loop closures settle in 2 ms (solref 0.002): at MuJoCo's default 2 ms step they
    # chatter, so step at 1 ms, and implicitly in the servos' velocity term
    opt = root.find("option")
    if opt is None:
        opt = ET.Element("option")
        root.insert(1, opt)
    opt.set("timestep", "0.001")
    opt.set("integrator", "implicitfast")

    # option A's masses
    extras = T.extras_a()
    head_mass = merge_inertial(bodies["xl_330"].find("inertial"), "xl_330", [(m, p) for m, p, head in extras if head])
    body_mass = merge_inertial(bodies["body_down_3dprint"].find("inertial"), "body_down_3dprint", [(m, p) for m, p, head in extras if not head])

    # the visuals: Pollen's replaced parts out, option A's in
    m12 = [g for g in R.geoms() if g.mesh == "m12_fisheye_lens_1_8mm"]
    for name, body in bodies.items():
        hidden = HIDDEN.get(name, set()) | (HIDDEN["horn"] if name in HORNS or name in ANTENNA_HORNS.values() else set())
        for g in list(body.findall("geom")):
            mesh = g.get("mesh") or ""
            if mesh in hidden or mesh.startswith(DYNAMIXEL):
                body.remove(g)
            elif mesh in SHELLS:
                g.set("group", "4")
        if name == "xl_330":  # the big eye's dummy lens: the camera's own lens is there
            big = [g for g in body.findall("geom") if g.get("mesh") == "m12_fisheye_lens_1_8mm"]
            ys = [R.bodies()["xl_330"].world @ np.array([*(float(v) * 1000 for v in g.get("pos").split()), 1.0]) for g in big]
            for g, p in zip(big, ys):
                if p[1] < 0:
                    body.remove(g)
    assert len(m12) == 2

    MESHES.mkdir(parents=True, exist_ok=True)
    asset = root.find("asset")
    worldbody = root.find("worldbody")
    n = 0
    for body_name, shapes in parts().items():
        parent = worldbody if body_name == "world" else bodies[body_name]
        t = _world(body_name)
        rot = t[:3, :3].T
        pos = -rot @ t[:3, 3] / 1000.0
        for shape in shapes:
            n += 1
            label = (getattr(shape, "label", "") or "part").replace(" ", "_")
            name = f"a_{n:02d}_{label}"
            bd.export_stl(shape, str(MESHES / f"{name}.stl"))
            ET.SubElement(asset, "mesh", {"name": name, "file": str(Path("..") / ".." / ".." / "MJCF" / "meshes" / f"{name}.stl"), "scale": "0.001 0.001 0.001"})
            ET.SubElement(asset, "material", {"name": f"{name}_material", "rgba": _fmt(_colour(shape))})
            attrs = {"type": "mesh", "mesh": name, "material": f"{name}_material", "pos": _fmt(pos), "quat": _fmt(_quat(rot)), "contype": "0", "conaffinity": "0", "group": "2"}
            if body_name != "world":
                attrs["class"] = "visual"
            ET.SubElement(parent, "geom", attrs)

    # the eye camera, at the OV4689's lens in the big eye
    cam_body = next(b for b in root.iter("body") if b.find("camera") is not None and b.find("camera").get("name") == "eye_camera")
    cam_body.set("pos", _fmt(_local("xl_330", (C.LENS_FRONT_X, C.LENS_Y, C.LENS_Z))))
    cam = cam_body.find("camera")
    cam.set("fovy", f"{CAMERA_VFOV}")
    cam.set("resolution", "1920 1080")

    ET.indent(tree)
    OUT.mkdir(exist_ok=True)
    tree.write(OUT / "reachy_mini_a.xml")
    scene = ET.parse(R.MJCF.parent / "scene.xml")
    scene.getroot().find("include").set("file", "reachy_mini_a.xml")
    scene.write(OUT / "scene_a.xml")
    print(f"wrote {OUT / 'scene_a.xml'}: head {head_mass:.3f} kg (with the antennas' {2 * 0.0106:.3f}), turning body {body_mass:.3f} kg, {n} option A meshes")
    print(f"MG90S: stall {STALL:.3f} N.m at 5 V, kp {float(MG90S_CLASS['position']['kp']):.3f} N.m/rad, kv {float(MG90S_CLASS['position']['kv']):.4f} N.m.s/rad")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the option A physics model.")
    parser.add_argument("--calibration", type=Path, help="read rod_mm from this calibration JSON")
    calibration = parser.parse_args().calibration
    build(float(json.loads(calibration.read_text(encoding="utf-8"))["rod_mm"]) if calibration else None)
