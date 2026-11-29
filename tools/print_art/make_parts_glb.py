"""Write media/print/robot_parts.glb for the clickable 3D parts map (site/build/parts3d.html).

Takes the assembled robot GLB from the CAD (text-to-cad's robot_a, exported from the current
sources) and renames every printed part to its STL name in 2-print/parts/. Bought parts are kept
for context in a few groups named x_<what> (servos, bearing, rods, boards), so the assembly
pictures can show each one with its step. The eye spacers
are not in the assembly, so they are placed from their STLs behind the eye glass.

    uv run --no-project --python 3.12 --with trimesh --with numpy \
        python tools/print_art/make_parts_glb.py path/to/robot_a.glb
"""
import pathlib
import re
import sys

import numpy as np
import trimesh

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "media" / "print" / "robot_parts.glb"

# assembly node (regex on its last name) -> printed part
NAMES = [
    (r"pollen_antenna_\d", "antenna_whip_print"),
    (r"pollen_antenna_body_\d", "antenna_body_3dprint_x2"),
    (r"pollen_lens_cap_d30", "lens_cap_d30_3dprint"),
    (r"pollen_lens_cap_d40", "lens_cap_d40_3dprint"),
    (r"pollen_glasses_dolder", "glasses_dolder_no_centre_hole"),
    (r"pollen_head_mic", "head_mic_3dprint"),
    (r"pollen_head_front", "head_front_3dprint"),
    (r"pollen_head_back", "head_back_rebuilt"),
    (r"pollen_neck_reference", "neck_reference_3dprint"),
    (r"pollen_body_top", "body_top_3dprint"),
    (r"pollen_body_down", "body_down_no_clips"),
    (r"antenna_interface_(left|right)", "antenna_interface_x2"),
    (r"crank_arm_\d", "crank_arm_x6"),
    (r"plate_spacer_\d", "plate_spacer_x3"),
    (r"(electronics_bay|hub_shelf|camera_holder|antenna_holder_left|antenna_holder_right|speaker_tray"
     r"|stewart_plate|yaw_coupler_a|bearing_adapter|base_cap_a|foot)", None),
]

# eye spacer -> centre of its eye window (mm, Y up); the ring sits behind the 1 mm glass, axis along X
SPACERS = {"eye_spacer_d40": (33.0, 202.0, 32.5), "eye_spacer_d30": (33.0, 202.0, -32.5)}


# bought parts (regex on the full node path) -> group; None leaves it out
BOUGHT = [
    (r".*/mg90s_yaw", "x_yaw_servo"),
    (r".*/mg90s_stewart_\d", "x_head_servos"),
    (r".*/mg90s_antenna_(left|right)", "x_antenna_servos"),
    (r".*/bearing_6012zz", "x_bearing"),
    (r".*/tie_rod_\d/.*", "x_rods"),
    (r".*/pollen_5w_speaker", "x_speaker"),
    (r".*/controller_board", "x_controller"),
    (r".*/(ov4689_camera|camera_plug|pollen_m12_fisheye_lens.*)", "x_camera"),
    (r".*/(usb_hub|usb_hub_input|usb_hub_plugs)", "x_hub"),
    (r".*/(sound_card|sound_card_plugs)", "x_sound_card"),
    (r".*/eye_window_d\d\d", "x_eye_glass"),
    (r".*/amplifier", None),  # drawn in the head; the amp sits in the body now
]


def part_name(node):
    last = node.split("/")[-1]
    for pat, name in NAMES:
        m = re.fullmatch(pat, last)
        if m:
            return name or m[0]
    for pat, name in BOUGHT:
        if re.fullmatch(pat, node):
            return name
    return "x_other"


def main(src):
    scene = trimesh.load(src)
    groups = {}
    for node in scene.graph.nodes_geometry:
        T, g = scene.graph[node]
        m = scene.geometry[g].copy()
        m.apply_transform(T)
        if m.extents.max() < 2:  # metres
            m.apply_scale(1000)
        name = part_name(node)
        if name:
            groups.setdefault(name, []).append(m)
    for name, centre in SPACERS.items():
        m = trimesh.load(ROOT / "2-print" / "parts" / "ours" / f"{name}.stl", force="mesh")
        m.apply_translation(-m.bounds.mean(axis=0))
        m.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))  # Z -> X
        m.apply_translation(centre)
        groups[name] = [m]
    out = trimesh.Scene()
    for name, ms in sorted(groups.items()):
        mesh = trimesh.util.concatenate(ms)
        mesh.merge_vertices()
        mesh.visual = trimesh.visual.ColorVisuals(mesh)
        out.add_geometry(mesh, node_name=name, geom_name=name)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.export(OUT)
    printed = sorted(n for n in groups if not n.startswith("x_"))
    print(f"{OUT.relative_to(ROOT)}: {len(printed)} printed parts, {OUT.stat().st_size / 1e6:.1f} MB")
    missing = {p.stem for p in (ROOT / "2-print" / "parts").glob("*/*.stl")} - set(printed)
    print("not in the model:", ", ".join(sorted(missing)) or "none")


if __name__ == "__main__":
    main(sys.argv[1])
