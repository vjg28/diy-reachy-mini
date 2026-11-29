"""Interference between the new B-rep parts and Pollen's unchanged meshes.

A mesh is never a solid in a document, so a fit is tested by points: every vertex,
triangle centroid and edge midpoint of the reference mesh (big triangles subdivided)
that lies inside a new solid, deeper than a tolerance, is a collision.
"""

from __future__ import annotations

import numpy as np

from . import meshes as M
from . import reference as R


def mesh_points(tris: np.ndarray, max_edge: float = 3.0) -> np.ndarray:
    pts = [tris.reshape(-1, 3), tris.mean(axis=1)]
    for a, b in ((0, 1), (1, 2), (2, 0)):
        pts.append((tris[:, a] + tris[:, b]) / 2)
    # subdivide long triangles with a barycentric grid
    edge = np.max(np.linalg.norm(tris - np.roll(tris, 1, axis=1), axis=2), axis=1)
    big = tris[edge > max_edge]
    for tri, e in zip(big, edge[edge > max_edge]):
        n = int(np.ceil(e / max_edge))
        for i in range(n + 1):
            for j in range(n + 1 - i):
                k = n - i - j
                pts.append(((i * tri[0] + j * tri[1] + k * tri[2]) / n)[None, :])
    return np.unique(np.round(np.vstack(pts), 3), axis=0)


def reference_points(mesh: str, index: int | None = None, transform=None) -> np.ndarray:
    gs = [g for g in R.geoms() if g.mesh == mesh]
    if index is not None:
        gs = [gs[index]]
    pts = np.vstack([mesh_points(M.world_triangles(g)) for g in gs])
    return transform(pts) if transform is not None else pts


def inside(solid, points: np.ndarray, tol: float = 0.2) -> np.ndarray:
    """The points strictly inside `solid` (more than `tol` from its surface)."""
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.gp import gp_Pnt
    from OCP.TopAbs import TopAbs_IN

    bb = solid.bounding_box()
    lo = np.array([bb.min.X, bb.min.Y, bb.min.Z]) + tol
    hi = np.array([bb.max.X, bb.max.Y, bb.max.Z]) - tol
    cand = points[np.all((points > lo) & (points < hi), axis=1)]
    if len(cand) == 0:
        return cand
    hits = []
    for s in solid.solids():
        clf = BRepClass3d_SolidClassifier(s.wrapped)
        for p in cand:
            clf.Perform(gp_Pnt(*map(float, p)), 1e-4)
            if clf.State() == TopAbs_IN:
                hits.append(p)
    if not hits:
        return np.zeros((0, 3))
    hits = np.array(hits)
    # keep only those deeper than tol: distance to the solid's surface
    import build123d as bd

    skin = bd.Compound(solid.faces())
    deep = [p for p in hits if bd.Vertex(*p).distance_to(skin) > tol] if tol > 0 else list(hits)
    return np.array(deep) if deep else np.zeros((0, 3))
