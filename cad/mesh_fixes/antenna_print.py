# printed antenna whip: Pollen's 165 mm length, a 5.9 plug for antenna_body's 6.1 side hole, a collar
# against the body, a 4 mm rod, a 5 mm ball tip; laid flat with a 0.3 mm flat underneath to stick to the bed
import numpy as np, trimesh
from trimesh.creation import cylinder, icosphere
import os
P = os.path.join(os.path.expanduser(os.environ.get('TEXT_TO_CAD', '~/Work/text-to-cad')), 'models/reachy_mini_hobby/STL/')  # text-to-cad checkout; set TEXT_TO_CAD if yours is elsewhere
L, PLUG, COLLAR = 165.0, 8.0, 1.5
def rod(r, x0, x1):
    c = cylinder(radius=r, height=x1 - x0, sections=64)
    c.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0])); c.apply_translation([(x0 + x1) / 2, 0, 0]); return c
tip = icosphere(subdivisions=3, radius=2.5); tip.apply_translation([L - 2.5, 0, 0])
a = trimesh.boolean.union([rod(2.95, 0, PLUG), rod(3.75, PLUG, PLUG + COLLAR), rod(2.0, PLUG + COLLAR, L - 2.5), tip], engine='manifold')
a = trimesh.intersections.slice_mesh_plane(a, [0, 0, 1], [0, 0, -1.7], cap=True); a.apply_translation([0, 0, 1.7])
a.export(P + 'a/antenna_whip_print.stl'); print('whip', a.is_watertight, a.bounds.round(2).tolist(), round(a.volume / 1000 * 1.24, 1), 'g')
plate = trimesh.util.concatenate([a.copy().apply_translation([110 - L / 2, y, 0]) for y in (100, 120)])
plate.export(P + 'plates_mint_ranger/C8_orange_antennas.stl'); print('plate', plate.bounds.round(1).tolist())
