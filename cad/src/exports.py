"""Writes the print set and the assembly files.

    cadgen +0.8.0 run src/exports.py [a] [b]

- STL/<option>/ and 3MF/<option>/: every new printed part, laid on the bed.
- STL/pollen_b/: Pollen's body_top at 138% for option B.
- STL/pollen/: the parts printed from Pollen unchanged, converted from Pollen's metres
  to millimetres (Pollen's STLs, and orobot's copies of them, are in metres: a slicer
  opens them 1000x too small).
- GLB/: the assembled robot, Pollen's kept parts included; STEP/: its new parts, placed.
"""

import struct
import sys
from pathlib import Path

import numpy as np
from cadgen import export

from lib import meshes as M

OUT = Path(__file__).resolve().parents[1]

# the Pollen parts printed as they are: (mesh, copies); the Arducam carrier is option B's only
POLLEN_PRINTED = [
    ("body_down_3dprint", 1),
    ("body_top_3dprint", 1),
    ("head_back_3dprint", 1),
    ("head_mic_3dprint", 1),
    ("neck_reference_3dprint", 1),
    ("lens_cap_d30_3dprint", 1),
    ("lens_cap_d40_3dprint", 1),
    ("antenna_body_3dprint", 2),
    ("head_front_3dprint", 1),
    ("glasses_dolder_3dprint", 1),
    ("pp01102_arducam_carter", 1),
]


def write_stl_mm(mesh: str, path: Path, scale: float = 1.0):
    tris = M.local_triangles(mesh) * scale  # already mm
    tris = tris - tris.reshape(-1, 3).min(axis=0)
    normals = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    n = np.linalg.norm(normals, axis=1, keepdims=True)
    normals = np.divide(normals, n, out=np.zeros_like(normals), where=n > 0)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.write(f"{mesh} (Pollen Robotics, CC BY-NC-SA 4.0), mm".encode()[:80].ljust(80, b" "))
        f.write(struct.pack("<I", len(tris)))
        for nrm, tri in zip(normals.astype("<f4"), tris.astype("<f4")):
            f.write(nrm.tobytes() + tri.tobytes() + b"\0\0")


def option_a():
    import print_a
    import robot_a

    for part, copies in print_a.PARTS.items():
        name = part.__name__.removeprefix("print_")
        suffix = f"_x{copies}" if copies > 1 else ""
        export(part, OUT / f"STL/a/{name}{suffix}.stl", OUT / f"3MF/a/{name}{suffix}.3mf")
    for mesh, copies in POLLEN_PRINTED:
        suffix = f"_x{copies}" if copies > 1 else ""
        write_stl_mm(mesh, OUT / f"STL/pollen/{mesh}{suffix}.stl")
    export(robot_a.robot_a, OUT / "GLB/robot_a.glb")
    export(robot_a.robot_a_new_parts, OUT / "STEP/robot_a_new_parts.step")


def option_b():
    import print_b
    import robot_b

    for part, copies in print_b.PARTS.items():
        name = part.__name__.removeprefix("print_")
        suffix = f"_x{copies}" if copies > 1 else ""
        export(part, OUT / f"STL/b/{name}{suffix}.stl", OUT / f"3MF/b/{name}{suffix}.3mf")
    from lib import layout_b as B

    write_stl_mm("body_top_3dprint", OUT / "STL/pollen_b/body_top_3dprint_138pct.stl", scale=B.BODY_SCALE)
    export(robot_b.robot_b, OUT / "GLB/robot_b.glb")
    export(robot_b.robot_b_new_parts, OUT / "STEP/robot_b_new_parts.step")


if __name__ == "__main__":
    which = sys.argv[1:] or ["a", "b"]
    if "a" in which:
        option_a()
    if "b" in which:
        option_b()
