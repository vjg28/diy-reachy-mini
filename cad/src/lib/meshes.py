"""Pollen's meshes as data: world-placed triangles, plane sections, and holes found in them.

The upstream meshes are simplified exports (onshape-to-robot caps each at 1 MB), so
they are read here to measure mounting interfaces, never placed in a model as-is;
`solid_from_mesh` turns one into a faceted B-rep only for the reference assembly.
"""

from __future__ import annotations

import struct
from functools import lru_cache

import numpy as np

from . import reference as R

_TRI = np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")])


@lru_cache(maxsize=None)
def local_triangles(mesh: str) -> np.ndarray:
    """(n, 3, 3) triangles in the mesh file's frame, mm."""
    data = R.mesh_path(mesh).read_bytes()
    n = struct.unpack("<I", data[80:84])[0]
    if len(data) != 84 + 50 * n:
        raise ValueError(f"{mesh}: not a binary STL")
    tris = np.frombuffer(data[84 : 84 + 50 * n], dtype=_TRI)["v"].reshape(-1, 3, 3)
    return tris.astype(float) * 1000.0


def world_triangles(geom: R.Geom) -> np.ndarray:
    t = local_triangles(geom.mesh)
    return t @ geom.world[:3, :3].T + geom.world[:3, 3]


def section(tris: np.ndarray, origin, normal, u, v):
    """Polygons of the triangles cut by a plane, in the plane's (u, v) coordinates."""
    from shapely.geometry import LineString
    from shapely.ops import polygonize, unary_union

    origin, normal = np.asarray(origin, float), np.asarray(normal, float)
    d = (tris - origin) @ normal
    segs = []
    for tri, dist in zip(tris, d):
        pts = []
        for i in range(3):
            a, b = i, (i + 1) % 3
            if (dist[a] > 0) != (dist[b] > 0):
                # interpolate from a canonical end so both triangles sharing the edge
                # produce the same point, and the section's rings close
                if tuple(tri[a]) > tuple(tri[b]):
                    a, b = b, a
                s = dist[a] / (dist[a] - dist[b])
                pts.append(tri[a] + s * (tri[b] - tri[a]))
        if len(pts) == 2:
            p = [(round((q - origin) @ u, 4), round((q - origin) @ v, 4)) for q in pts]
            if p[0] != p[1]:
                segs.append(LineString(p))
    return list(polygonize(unary_union(segs)))


def holes(polygons, max_diameter=8.0, min_roundness=0.8):
    """Round interior rings: (centre_u, centre_v, diameter), the screw holes of a section."""
    from shapely.geometry import Polygon

    found = []
    for poly in polygons:
        for ring in poly.interiors:
            h = Polygon(ring)
            d = 2 * np.sqrt(h.area / np.pi)
            roundness = 4 * np.pi * h.area / (h.length**2)
            if d <= max_diameter and roundness >= min_roundness:
                found.append((h.centroid.x, h.centroid.y, d))
    # an interior ring of one polygon may also be a polygon of its own: keep each once
    unique = []
    for h in found:
        if not any(abs(h[0] - k[0]) < 0.3 and abs(h[1] - k[1]) < 0.3 for k in unique):
            unique.append(h)
    return unique


def outer_radii(tris: np.ndarray, z: float, thetas_deg) -> np.ndarray:
    """The outermost radius of a section at height z, along each azimuth: the outline of a
    body that is not round (Pollen's is a soft square: 77.9 mm across flats, 82.2 diagonally)."""
    from shapely.geometry import LineString

    polys = section(tris, (0, 0, z), (0, 0, 1), np.array([1.0, 0, 0]), np.array([0, 1.0, 0]))
    outer = max(polys, key=lambda p: p.area).exterior
    out = []
    for t in np.radians(np.asarray(thetas_deg, float)):
        ray = LineString([(0, 0), (300 * np.cos(t), 300 * np.sin(t))])
        hit = ray.intersection(outer)
        pts = [hit] if hit.geom_type == "Point" else list(getattr(hit, "geoms", []))
        out.append(max(np.hypot(p.x, p.y) for p in pts))
    return np.array(out)
