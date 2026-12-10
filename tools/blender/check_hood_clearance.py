"""
Closed-hood clearance: builds the car without exporting, closes the hood, and reports every engine-bay part that
reaches within MIN_GAP of the hood's underside (or pokes through it). Run: blender -b -P tools/blender/check_hood_clearance.py
"""
import os
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

os.environ["EPIPHANY_NO_EXPORT"] = "1"
os.environ.pop("EPIPHANY_PREVIEW", None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import garage_car  # noqa: E402

MIN_GAP = 0.010


def descendants(obj):
    out = []
    for c in obj.children:
        out.append(c)
        out += descendants(c)
    return out


def bvh_of(objs):
    verts, polys, owner = [], [], []
    for o in objs:
        if o.type != "MESH":
            continue
        m = o.matrix_world
        base = len(verts)
        verts += [m @ v.co for v in o.data.vertices]
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
        owner += [o.name] * len(o.data.polygons)
    return BVHTree.FromPolygons(verts, polys), owner


garage_car.main()
hood = bpy.data.objects["car_hood"]
hood.rotation_euler.x = 0.0
bpy.context.view_layer.update()
tree, owner = bvh_of(descendants(hood))
up = Vector((0, 0, 1))  # Blender +Z is glTF +Y
worst = {}
for o in descendants(bpy.data.objects["car_engine_bay"]) + [bpy.data.objects["hood_prop_rod_stowed"], bpy.data.objects["hood_prop_rod_clip"]]:
    if o.type != "MESH":
        continue
    m = o.matrix_world
    for v in o.data.vertices:
        p = m @ v.co
        hit = tree.ray_cast(p, up, 0.5)
        below = tree.ray_cast(p, -up, 0.5)
        gap, part = (hit[3], owner[hit[2]]) if hit[0] is not None else (None, None)
        if below[0] is not None:
            gap, part = -below[3], owner[below[2]]  # the hood surface lies under this point: it pokes through
        if gap is not None and gap < MIN_GAP and (o.name not in worst or gap < worst[o.name][0]):
            worst[o.name] = (gap, tuple(round(c, 3) for c in (p.x, p.z, -p.y)), part)
for name, (gap, p, part) in sorted(worst.items(), key=lambda kv: kv[1][0]):
    print(f"[hood] {name}: gap {gap * 1000:.1f} mm at {p} under {part}")
print(f"[hood] parts closer than {MIN_GAP * 1000:.0f} mm: {len(worst)}; through the hood: {sum(1 for w in worst.values() if w[0] < 0)}")
