"""Build the print plates in 2-print/plates/ from the single parts in 2-print/parts/.

Each part is turned into its print orientation, dropped onto the bed, and packed onto a
220 x 220 mm plate. The visible shells each get their own plate; the rest is grouped by colour.

    uv run --no-project --python 3.12 --with trimesh --with numpy --with manifold3d \
        --with mapbox-earcut --with shapely --with scipy --with networkx --with rtree python tools/print_art/make_plates.py
"""
import pathlib

import numpy as np
import trimesh

ROOT = pathlib.Path(__file__).resolve().parents[2]
PARTS = ROOT / "2-print" / "parts"
OUT = ROOT / "2-print" / "plates"
BED, GAP = 220.0, 6.0

# part file -> (rotation about X, Y, Z in degrees from the file to the print pose, mm cut off the bottom)
POSE = {
    "pollen_modified/head_back_rebuilt": ((90, 0, 0), 0),  # the file's -Y face down: dome up
    "pollen_modified/glasses_dolder_no_centre_hole": ((90, 0, 0), 0),
    "pollen_original/head_mic_3dprint": ((90, 0, 0), 0),  # on its edge
    "pollen_original/lens_cap_d40_3dprint": ((90, 0, 0), 0),
    "pollen_original/lens_cap_d30_3dprint": ((90, 0, 0), 0),
    "pollen_original/antenna_body_3dprint_x2": ((90, 0, 0), 0),  # pocket face down
    "ours/yaw_coupler_a": ((180, 0, 0), 0),  # wide horn face down
    "ours/antenna_holder_left": ((180, 0, 0), 0.9),  # cradle's flat back down, sunk 0.9 mm
    "ours/antenna_holder_right": ((180, 0, 0), 0.9),
}

# plate file name -> [(part, copies)]
PLATES = {
    "00_test_plate": [("ours/antenna_interface_x2", 2), ("ours/yaw_coupler_a", 1)],
    "01_body_down": [("pollen_modified/body_down_no_clips", 1)],
    "02_body_top": [("pollen_original/body_top_3dprint", 1)],
    "03_head_back": [("pollen_modified/head_back_rebuilt", 1)],
    "04_head_front": [("pollen_original/head_front_3dprint", 1)],
    "05_head_base": [("pollen_original/neck_reference_3dprint", 1)],
    "06_head_top_antennas": [("ours/antenna_whip_print", 2), ("pollen_original/head_mic_3dprint", 1),
                             ("pollen_original/antenna_body_3dprint_x2", 2), ("ours/antenna_interface_x2", 2)],
    "07_foot_glasses": [("ours/foot", 1), ("pollen_modified/glasses_dolder_no_centre_hole", 1)],
    "08_deck_eyes": [("ours/stewart_plate", 1), ("ours/yaw_coupler_a", 1),
                     ("pollen_original/lens_cap_d40_3dprint", 1), ("pollen_original/lens_cap_d30_3dprint", 1),
                     ("ours/eye_spacer_d40", 1), ("ours/eye_spacer_d30", 1)],
    "09_inside_a": [("ours/bearing_adapter", 1), ("ours/electronics_bay", 1),
                    ("ours/antenna_holder_left", 1), ("ours/antenna_holder_right", 1)],
    "10_inside_b": [("ours/speaker_tray", 1), ("ours/camera_holder", 1), ("ours/hub_shelf", 1),
                    ("ours/base_cap_a", 1), ("ours/plate_spacer_x3", 3)],
    "11_crank_arms": [("ours/crank_arm_x6", 6)],
    "12_foot_pads": [("ours/foot_pad_x4", 4)],
}


def posed(name):
    """The part in its print pose, lowest point at z = 0, centred on x, y = 0."""
    mesh = trimesh.load(PARTS / f"{name}.stl", force="mesh")
    (rx, ry, rz), cut = POSE.get(name, ((0, 0, 0), 0))
    for angle, axis in ((rx, [1, 0, 0]), (ry, [0, 1, 0]), (rz, [0, 0, 1])):
        if angle:
            mesh.apply_transform(trimesh.transformations.rotation_matrix(np.radians(angle), axis))
    mesh.apply_translation([0, 0, -mesh.bounds[0][2]])
    if cut:
        mesh = mesh.slice_plane([0, 0, cut], [0, 0, 1], cap=True)
        mesh.apply_translation([0, 0, -cut])
    lo, hi = mesh.bounds
    mesh.apply_translation([-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, 0])
    return mesh


def pack(meshes):
    """Shelf-pack the footprints, largest first, then centre the whole group on the bed."""
    order = sorted(meshes, key=lambda m: -m.extents[1])
    x = y = shelf = 0.0
    placed = []
    for m in order:
        w, d = m.extents[0], m.extents[1]
        if x and x + w > BED:
            x, y, shelf = 0.0, y + shelf + GAP, 0.0
        m = m.copy()
        m.apply_translation([x + w / 2, y + d / 2, 0])
        placed.append(m)
        x += w + GAP
        shelf = max(shelf, d)
    group = trimesh.util.concatenate(placed)
    lo, hi = group.bounds
    if hi[0] - lo[0] > BED or hi[1] - lo[1] > BED:
        raise SystemExit(f"does not fit the bed: {hi - lo}")
    group.apply_translation([BED / 2 - (lo[0] + hi[0]) / 2, BED / 2 - (lo[1] + hi[1]) / 2, 0])
    return group


def main():
    OUT.mkdir(exist_ok=True)
    for plate, items in PLATES.items():
        meshes = [posed(name) for name, n in items for _ in range(n)]
        group = pack(meshes)
        group.export(OUT / f"{plate}.stl")
        print(f"{plate}: {len(meshes)} parts, {group.extents[0]:.0f} x {group.extents[1]:.0f} x {group.extents[2]:.0f} mm")


if __name__ == "__main__":
    main()
