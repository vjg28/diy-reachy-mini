"""A Pollen mesh as a faceted B-rep, so the parts kept from Pollen can stand in the assembly.

Read through `read_mesh` (an input of the run, by the file's bytes), then made into one
planar face per triangle. `transform` maps the world-placed vertices
(option B scales the body and raises the head). For looking at and posing only: the
printed files for these parts are Pollen's STLs as they are.
"""

from __future__ import annotations

import numpy as np

from . import reference as R


def faceted(mesh: str, index: int = 0, transform=None):
    import build123d as bd
    from cadgen import read_mesh
    from OCP.BRep import BRep_Builder
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
    from OCP.gp import gp_Pnt
    from OCP.TopoDS import TopoDS_Compound

    g = [g for g in R.geoms() if g.mesh == mesh][index]
    data = read_mesh(R.mesh_path(mesh))
    verts = np.asarray(data.vertices, float) * 1000.0
    verts = verts @ g.world[:3, :3].T + g.world[:3, 3]
    if transform is not None:
        verts = transform(verts)
    builder = BRep_Builder()
    comp = TopoDS_Compound()
    builder.MakeCompound(comp)
    for a, b, c in np.asarray(data.triangles, int):
        pa, pb, pc = verts[a], verts[b], verts[c]
        if np.linalg.norm(np.cross(pb - pa, pc - pa)) < 1e-6:
            continue
        poly = BRepBuilderAPI_MakePolygon(gp_Pnt(*pa), gp_Pnt(*pb), gp_Pnt(*pc), True)
        face = BRepBuilderAPI_MakeFace(poly.Wire(), True)
        if face.IsDone():
            builder.Add(comp, face.Face())
    return bd.Compound(comp)
