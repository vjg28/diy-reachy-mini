# body_down without Pollen's four cable clips (no wire comes up there in option A): each clip is cut
# down to the floor top (2.3) between the wall and the inner ring, and above the ring top (7.3) out past
# its post; the wall, floor (and its wire slot) and ring stay as Pollen drew them
import numpy as np, trimesh, manifold3d as mf
from shapely.geometry import LineString
from shapely.ops import unary_union

import os
R = os.path.join(os.path.expanduser(os.environ.get('TEXT_TO_CAD', '~/Work/text-to-cad')), 'models/reachy_mini_hobby/STL/')  # text-to-cad checkout; set TEXT_TO_CAD if yours is elsewhere
src = trimesh.load(R + 'pollen/body_down_3dprint.stl')
body = max(src.split(only_watertight=False), key=lambda c: len(c.faces))  # drop a 2-face sliver
FLOOR, RING, TOP = 2.38, 7.32, 14.5
WALL_IN = 0.05  # cutter reaches this far into the wall at the clip's edges (the wall bows away between)

def wall_t(z, o, u, v, vv, t_from):
    """distance along u from o to the wall's inner face, on the line at offset vv"""
    poly = unary_union(body.section([0, 0, 1], [0, 0, z]).to_2D(to_2D=np.eye(4))[0].polygons_full)
    a = o + v * vv + u * t_from
    hit = LineString([a, o + v * vv - u * 5]).intersection(poly.boundary)
    pts = [np.array(g.coords[0]) for g in getattr(hit, 'geoms', [hit])]
    return max(np.dot(p - o, u) for p in pts)  # nearest face to the inside

def cutter(o, u, vlo, vhi, z0, z1, t_from, t_max, step=0.5):
    o, u = np.asarray(o, float), np.asarray(u, float) / np.linalg.norm(u)
    v = np.array([-u[1], u[0]])
    zs = np.linspace(z0, z1, max(2, int(np.ceil((z1 - z0) / step)) + 1))
    out = None
    for za, zb in zip(zs[:-1], zs[1:]):
        pts = []
        for z in (za, zb):
            for vv in (vlo, vhi):
                t = wall_t(min(max(z, z0 + 0.01), z1 - 0.01), o, u, v, vv, t_from) - WALL_IN
                pts += [[*(o + v * vv + u * t), z], [*(o + v * vv + u * t_max), z]]
        h = trimesh.convex.convex_hull(np.array(pts))
        piece = mf.Manifold(mf.Mesh(vert_properties=np.asarray(h.vertices, np.float32), tri_verts=np.asarray(h.faces, np.uint32)))
        out = piece if out is None else out + piece
    return out

def mirror(o, u): return (155 - o[0], o[1]), (-u[0], u[1])

cuts = []
for o, u, w in [((5, 77.5), (1, 0), (-3.0, 3.0)), ((17, 128), (10.5, -9), (-3.5, 3.5))]:
    ring_in = 16.3 if w[1] == 3.0 else 22.3  # inner ring's inside face along u (side, corner)
    reach = 19.0 if w[1] == 3.0 else 25.0  # past the post above the ring
    for oo, uu in [(o, u), mirror(o, u)]:
        vlo, vhi = w  # symmetric, so the mirrored frame's flipped v changes nothing
        cuts.append(cutter(oo, uu, vlo, vhi, FLOOR, RING, ring_in - 0.5, ring_in))
        cuts.append(cutter(oo, uu, vlo, vhi, RING, TOP, ring_in - 0.5, reach))

M = mf.Manifold(mf.Mesh(vert_properties=np.asarray(body.vertices, np.float32), tri_verts=np.asarray(body.faces, np.uint32)))
for c in cuts: M = M - c
g = M.to_mesh(); out = trimesh.Trimesh(g.vert_properties[:, :3], g.tri_verts)
print('removed mm3', round(body.volume - out.volume, 1), 'watertight', out.is_watertight, out.bounds.round(3).tolist())
out.export(R + 'a/body_down_no_clips.stl')
plate = out.copy(); plate.apply_translation(np.array([110, 110, 0]) - np.r_[(out.bounds[0][:2] + out.bounds[1][:2]) / 2, out.bounds[0][2]])
plate.export(R + 'plates_mint_ranger/C1_mint_body_down.stl'); print('C1', plate.bounds.round(3).tolist())
