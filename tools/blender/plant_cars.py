#!/usr/bin/env python3
"""
Epiphany prologue: the background cars in the Halvorsen Stamping lot (Blender 5.2). Eight period body types a
Michigan plant lot held in the early 2010s, none of them a real model: a 2000s compact sedan, a 1990s midsize
sedan, an older full-size sedan, an extended-cab pickup, a minivan, a small SUV, a boxy 1990s SUV and a cargo van.
They stand 8 to 40 m from the walk in sodium light or overcast, so the silhouette, the glass, the wheels and the
lamps carry them; 3k to 6k triangles each.

Run:   blender --background --python tools/blender/plant_cars.py
Writes assets/plant_cars.glb: one root per variant (pc_<variant>), origin on the ground at the middle of the car,
nose toward glTF -z. Children: <root>_body (paint), <root>_panel (the front-left door, paint, so a car can wear a
mismatched door), <root>_glass, <root>_trim (bumpers, grille, mirrors, rubber), <root>_wheels, <root>_lamps.
Paint is white vertex color: the game tints each car's copy.
"""

import math
import os
import sys

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gw_common as gw  # noqa: E402
import plant_common as pc  # noqa: E402

OUT_GLB = os.path.join(gw.REPO_ROOT, "assets", "plant_cars.glb")

# Side profile keys: (t along the length from the front bumper 0 to the rear 1, top y, belt y, roof half-width
# factor). Between keys the loft interpolates linearly. bottom is the rocker height.
# glass: (t windshield base, t roof front, t roof rear, t backlight base); bpillar: t of the B pillar.
VARIANTS = {
    "compact": dict(L=4.45, W=1.72, bottom=0.30, wheel_r=0.31, axles=(0.17, 0.78), bumper="body",
                    keys=[(0.0, 0.62, 0.62, 0.9), (0.04, 0.78, 0.78, 0.95), (0.30, 0.93, 0.93, 0.95), (0.36, 0.95, 0.95, 0.80),
                          (0.53, 1.42, 0.97, 0.74), (0.72, 1.40, 0.99, 0.74), (0.86, 1.06, 1.02, 0.85), (0.97, 1.0, 1.0, 0.92), (1.0, 0.72, 0.72, 0.9)],
                    glass=(0.36, 0.53, 0.72, 0.86), bpillar=0.62, pickup=False),
    "midsize90": dict(L=4.85, W=1.78, bottom=0.30, wheel_r=0.32, axles=(0.17, 0.78), bumper="gray",
                      keys=[(0.0, 0.60, 0.60, 0.9), (0.03, 0.74, 0.74, 0.96), (0.28, 0.86, 0.86, 0.96), (0.34, 0.88, 0.88, 0.80),
                            (0.48, 1.38, 0.90, 0.76), (0.70, 1.37, 0.92, 0.76), (0.80, 0.99, 0.95, 0.88), (0.97, 0.96, 0.96, 0.93), (1.0, 0.66, 0.66, 0.9)],
                      glass=(0.34, 0.48, 0.70, 0.80), bpillar=0.59, pickup=False),
    "fullsize": dict(L=5.35, W=1.96, bottom=0.32, wheel_r=0.34, axles=(0.17, 0.75), bumper="chrome",
                     keys=[(0.0, 0.62, 0.62, 0.92), (0.02, 0.80, 0.80, 0.97), (0.30, 0.90, 0.90, 0.97), (0.35, 0.92, 0.92, 0.80),
                           (0.47, 1.44, 0.94, 0.77), (0.67, 1.43, 0.95, 0.77), (0.76, 1.00, 0.98, 0.90), (0.98, 0.98, 0.98, 0.95), (1.0, 0.70, 0.70, 0.92)],
                     glass=(0.35, 0.47, 0.67, 0.76), bpillar=0.56, pickup=False),
    "pickup": dict(L=5.55, W=1.98, bottom=0.50, wheel_r=0.39, axles=(0.15, 0.77), bumper="chrome",
                   keys=[(0.0, 0.85, 0.85, 0.95), (0.02, 1.08, 1.08, 0.98), (0.24, 1.18, 1.18, 0.98), (0.29, 1.20, 1.20, 0.82),
                         (0.38, 1.84, 1.22, 0.80), (0.56, 1.84, 1.22, 0.80), (0.575, 1.24, 1.22, 0.98), (0.995, 1.24, 1.22, 0.98), (1.0, 1.0, 1.0, 0.98)],
                   glass=(0.29, 0.38, 0.56, 0.575), bpillar=0.45, pickup=True),
    "minivan": dict(L=5.05, W=1.93, bottom=0.30, wheel_r=0.33, axles=(0.17, 0.79), bumper="body",
                    keys=[(0.0, 0.62, 0.62, 0.9), (0.04, 0.82, 0.82, 0.95), (0.16, 0.98, 0.98, 0.95), (0.20, 1.0, 1.0, 0.84),
                          (0.36, 1.74, 1.04, 0.80), (0.93, 1.76, 1.06, 0.80), (0.985, 1.62, 1.06, 0.84), (1.0, 0.70, 0.70, 0.9)],
                    glass=(0.20, 0.36, 0.93, 0.985), bpillar=0.43, pickup=False),
    "suv_small": dict(L=4.40, W=1.80, bottom=0.42, wheel_r=0.35, axles=(0.16, 0.79), bumper="gray",
                      keys=[(0.0, 0.70, 0.70, 0.92), (0.03, 0.90, 0.90, 0.96), (0.22, 1.02, 1.02, 0.96), (0.27, 1.04, 1.04, 0.84),
                            (0.40, 1.68, 1.08, 0.80), (0.93, 1.68, 1.10, 0.80), (0.98, 1.55, 1.10, 0.86), (1.0, 0.80, 0.80, 0.92)],
                      glass=(0.27, 0.40, 0.93, 0.98), bpillar=0.53, pickup=False),
    "suv_boxy": dict(L=4.80, W=1.86, bottom=0.45, wheel_r=0.37, axles=(0.17, 0.78), bumper="gray",
                     keys=[(0.0, 0.74, 0.74, 0.94), (0.02, 0.98, 0.98, 0.98), (0.27, 1.08, 1.08, 0.98), (0.31, 1.10, 1.10, 0.86),
                           (0.40, 1.78, 1.12, 0.84), (0.97, 1.78, 1.12, 0.84), (0.995, 1.74, 1.12, 0.86), (1.0, 0.85, 0.85, 0.94)],
                     glass=(0.31, 0.40, 0.97, 0.995), bpillar=0.52, pickup=False),
    "workvan": dict(L=5.40, W=2.01, bottom=0.40, wheel_r=0.36, axles=(0.14, 0.74), bumper="gray",
                    keys=[(0.0, 0.80, 0.80, 0.94), (0.03, 1.02, 1.02, 0.97), (0.14, 1.16, 1.16, 0.97), (0.18, 1.18, 1.18, 0.90),
                          (0.30, 2.04, 1.20, 0.92), (0.99, 2.06, 1.20, 0.94), (1.0, 1.95, 1.20, 0.94)],
                    glass=(0.18, 0.30, 0.30, 0.30), bpillar=0.30, pickup=False, van=True),
}
STATIONS = 44


def lerp_keys(keys, t):
    for (t0, *a), (t1, *b) in zip(keys[:-1], keys[1:]):
        if t0 <= t <= t1:
            u = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            return [x + (y - x) * u for x, y in zip(a, b)]
    return list(keys[-1][1:])


def section(v, t):
    """Half cross-section from the bottom center up the right side to the roof center: [(x, y, kind)], kind is
    which surface the segment starting at that point belongs to (rocker, side, green, roof)."""
    top, belt, roof_f = lerp_keys(v["keys"], t)
    hw = v["W"] / 2
    # Plan view: the corners round off at both ends.
    end = min(t, 1 - t)
    hw_t = hw * (0.86 + 0.14 * min(1.0, end / 0.06) ** 0.5)
    b = v["bottom"]
    rw = hw_t * roof_f
    pts = [(0.0, b, "under"), (hw_t * 0.93, b, "rocker"), (hw_t, b + 0.1, "side"), (hw_t, belt - 0.05, "side"),
           (hw_t * 0.985, belt, "green")]
    if top > belt + 0.05:
        pts += [(rw, top - 0.05, "roof"), (rw * 0.9, top - 0.005, "roof"), (0.0, top, "end")]
    else:
        pts += [(hw_t * 0.9, top + 0.01, "roof"), (hw_t * 0.45, top + 0.018, "roof"), (0.0, top + 0.02, "end")]
    return pts


def is_glass(v, t, kind, x_frac):
    g0, g1, g2, g3 = v["glass"]
    if v.get("van"):
        return kind == "green" and g0 <= t <= g1 + 0.02 or (kind == "roof" and g0 <= t <= g1)
    if kind == "green" and g0 + 0.01 < t < g3 - 0.01:
        if abs(t - v["bpillar"]) < 0.018:
            return False
        if v.get("pickup") and t > g2:
            return False
        return True
    if kind == "roof" and ((g0 <= t <= g1) or (g2 <= t <= g3)):
        return True
    return False


def build_body(v, name, mats, root):
    """The painted shell and its glass in one loft; faces of the front-left door go to a separate panel mesh."""
    L = v["L"]
    # Denser near the ends where the shape turns.
    us = [i / (STATIONS - 1) for i in range(STATIONS)]
    ts = [0.6 * u + 0.4 * (0.5 - 0.5 * math.cos(math.pi * u)) for u in us]
    rings = []
    for t in ts:
        sec = section(v, t)
        right = [(x, y) for x, y, _ in sec]
        kinds = [k for _, _, k in sec]
        z = -L / 2 + t * L
        rings.append((t, z, right, kinds))
    door = (v["glass"][0] + 0.02, v["bpillar"] - 0.01)

    def shell(bm, want_panel):
        out = []
        for side in (1, -1):
            for (t0, z0, r0, k0), (t1, z1, r1, k1) in zip(rings[:-1], rings[1:]):
                n = min(len(r0), len(r1))
                for j in range(n - 1):
                    kind = k0[j]
                    tm = (t0 + t1) / 2
                    panel = side == -1 and kind in ("side", "green") and door[0] <= tm <= door[1] and kind == "side"
                    if panel != want_panel:
                        continue
                    # The pickup's bed is open: no top surface behind the cab.
                    if v.get("pickup") and kind in ("roof", "end") and tm > v["glass"][3] + 0.005:
                        continue
                    a = (side * r0[j][0], r0[j][1], z0)
                    b = (side * r0[j + 1][0], r0[j + 1][1], z0)
                    c = (side * r1[j + 1][0], r1[j + 1][1], z1)
                    d = (side * r1[j][0], r1[j][1], z1)
                    if abs(a[0] - b[0]) + abs(a[1] - b[1]) < 1e-5 and abs(c[0] - d[0]) + abs(c[1] - d[1]) < 1e-5:
                        continue
                    vs = [bm.verts.new(gw.g2b(*p)) for p in (a, b, c, d)]
                    f = bm.faces.new(vs)
                    f.material_index = 1 if is_glass(v, tm, kind, 0) else 0
                    out.append(f)
        if not want_panel:
            # End caps: front and rear fans.
            for (t, z, r, k) in (rings[0], rings[-1]):
                ring = [(x, y) for x, y in r] + [(-x, y) for x, y in reversed(r)]
                vs = [bm.verts.new(gw.g2b(x, y, z)) for x, y in ring]
                c = bm.verts.new(gw.g2b(0.0, sum(y for _, y in ring) / len(ring), z))
                for i in range(len(vs)):
                    f = bm.faces.new((c, vs[i], vs[(i + 1) % len(vs)]))
                    f.material_index = 0
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    body = pc.bm_obj(f"{name}_body", lambda bm: shell(bm, False), [mats["paint"], mats["glass"]], parent=root, smooth_angle=40)
    panel = pc.bm_obj(f"{name}_panel", lambda bm: shell(bm, True), [mats["paint"], mats["glass"]], parent=root, smooth_angle=40)
    for o in (body, panel):
        pc.tint(o, (1.0, 1.0, 1.0))
    return body


def build_trim(v, name, mats, root):
    L, W = v["L"], v["W"]
    hw = W / 2
    front, rear = -L / 2, L / 2
    b = v["bottom"]
    belt_f = lerp_keys(v["keys"], 0.02)[1]
    belt_r = lerp_keys(v["keys"], 0.98)[1]

    def trim(bm):
        bh = 0.16
        by = b + 0.12
        # Bumpers (wrapping a little), grille, mirrors, rocker shadows, wipers, door handles.
        for z, s in ((front - 0.03, 1), (rear + 0.03, -1)):
            gw.bm_box(bm, (0.0, by, z), (W * 0.94, bh, 0.16), bevel=0.04, segs=2)
        gw.bm_box(bm, (0.0, (b + belt_f) / 2 + 0.06, front + 0.005), (W * 0.42, (belt_f - b) * 0.32, 0.02))
        mz = front + (v["glass"][0] + 0.03) * L
        my = lerp_keys(v["keys"], v["glass"][0])[1] + 0.12
        for s in (1, -1):
            gw.bm_box(bm, (s * (hw + 0.06), my, mz), (0.1, 0.1, 0.07), bevel=0.015, segs=1)
            gw.bm_box(bm, (s * (hw - 0.01), b + 0.04, 0.0), (0.03, 0.08, L * 0.55))
            hz = front + (v["bpillar"] - 0.08) * L
            hy = lerp_keys(v["keys"], v["bpillar"])[1] - 0.12
            gw.bm_box(bm, (s * (hw + 0.005), hy, hz), (0.02, 0.025, 0.13))


    mat_trim = mats["chrome"] if v["bumper"] == "chrome" else mats["trim"]
    t = pc.bm_obj(f"{name}_trim", trim, [mat_trim], parent=root, smooth_angle=35)
    pc.tint(t, (0.75, 0.75, 0.75) if v["bumper"] == "chrome" else (0.06, 0.06, 0.06))
    if v["bumper"] == "body":
        pc.tint(t, (1.0, 1.0, 1.0))
        t.data.materials[0] = mats["paint"]

    def bed(bm):
        # The open bed: liner floor, inner side walls, the cab's back wall and the tailgate's inside.
        bz0 = front + v["glass"][3] * L + 0.02
        rail = lerp_keys(v["keys"], 0.8)[0]
        floor = b + 0.32
        iw = hw * 0.95 - 0.045
        gw.bm_box(bm, (0.0, floor, (bz0 + rear) / 2), (2 * iw, 0.02, rear - bz0 - 0.04))
        for sx in (1, -1):
            gw.bm_box(bm, (sx * iw, (floor + rail) / 2, (bz0 + rear) / 2), (0.03, rail - floor, rear - bz0 - 0.04))
        gw.bm_box(bm, (0.0, (floor + rail) / 2, bz0 + 0.02), (2 * iw, rail - floor, 0.03))
        gw.bm_box(bm, (0.0, (floor + rail) / 2, rear - 0.035), (2 * iw, rail - floor, 0.03))

    if v.get("pickup"):
        bd = pc.bm_obj(f"{name}_bed", bed, [mats["trim"]], parent=root, smooth_angle=None)
        pc.tint(bd, (0.05, 0.05, 0.05))

    def lamps(bm):
        ly = (b + belt_f) / 2 + 0.08
        for s in (1, -1):
            f = gw.bm_box(bm, (s * hw * 0.72, ly, front + 0.004), (W * 0.2, 0.12, 0.02))
        ry = (b + belt_r) / 2 + 0.1
        for s in (1, -1):
            gw.bm_box(bm, (s * hw * 0.76, ry, rear - 0.004), (W * 0.16, 0.16, 0.02))

    lp = pc.bm_obj(f"{name}_lamps", lamps, [mats["lamp"]], parent=root, smooth_angle=None)
    # Clear lenses in front, red behind: one material, the color rides on vertex color.
    import numpy as np
    q = pc.world_verts(lp)
    pc.tint(lp, np.where((q[:, 2] < 0)[:, None], np.array([0.85, 0.85, 0.8]), np.array([0.55, 0.04, 0.03])))

    def plate(bm):
        gw.bm_box(bm, (0.0, b + 0.3, rear + 0.035), (0.305, 0.152, 0.01))

    pl = pc.bm_obj(f"{name}_plate", plate, [mats["trim"]], parent=root, smooth_angle=None)
    pc.tint(pl, (0.8, 0.8, 0.75))


def build_wheels(v, name, mats, root):
    L, W = v["L"], v["W"]
    r = v["wheel_r"]
    tw = 0.21

    def wheels(bm):
        for t in v["axles"]:
            z = -L / 2 + t * L
            for s in (1, -1):
                x = s * (W / 2 - tw / 2 + 0.01)
                gw.bm_cyl(bm, (x - tw / 2, r, z), (x + tw / 2, r, z), r, segs=18)

    w = pc.bm_obj(f"{name}_wheels", wheels, [mats["tire"]], parent=root, smooth_angle=50)
    pc.tint(w, (0.05, 0.05, 0.05))

    def hubs(bm):
        for t in v["axles"]:
            z = -L / 2 + t * L
            for s in (1, -1):
                x = s * (W / 2 + 0.015)
                gw.bm_cyl(bm, (x - s * 0.02, r, z), (x, r, z), r * 0.62, segs=16)

    h = pc.bm_obj(f"{name}_hubs", hubs, [mats["hub"]], parent=root, smooth_angle=30)
    pc.tint(h, (0.5, 0.51, 0.52))
    # Wheel wells: a dark arch just inside the body over each tire.

    def wells(bm):
        for t in v["axles"]:
            z = -L / 2 + t * L
            for s in (1, -1):
                x = s * (W / 2 - 0.02)
                gw.bm_cyl(bm, (x - s * 0.01, r, z), (x + s * 0.012, r, z), r + 0.025, segs=18)

    wl = pc.bm_obj(f"{name}_wells", wells, [mats["trim"]], parent=root, smooth_angle=None)
    pc.tint(wl, (0.02, 0.02, 0.02))


def main():
    gw.reset_scene()
    mats = {
        "paint": gw.pbr_material("pc_paint", base=(1.0, 1.0, 1.0), roughness=0.42, metallic=0.0, vertex_color=True, coat=0.3),
        "glass": gw.pbr_material("pc_glass", base=(0.03, 0.035, 0.04), roughness=0.06),
        "trim": gw.pbr_material("pc_trim", base=(1.0, 1.0, 1.0), roughness=0.7, vertex_color=True),
        "chrome": gw.pbr_material("pc_chrome", base=(1.0, 1.0, 1.0), roughness=0.22, metallic=1.0, vertex_color=True),
        "hub": gw.pbr_material("pc_hub", base=(1.0, 1.0, 1.0), roughness=0.45, metallic=0.6, vertex_color=True),
        "tire": gw.pbr_material("pc_tire", base=(1.0, 1.0, 1.0), roughness=0.85, vertex_color=True),
        "lamp": gw.pbr_material("pc_lamp", base=(1.0, 1.0, 1.0), roughness=0.15, vertex_color=True),
    }
    total = 0
    for k, v in VARIANTS.items():
        name = "pc_" + k
        root = gw.empty(name)
        root["length"] = v["L"]
        root["width"] = v["W"]
        build_body(v, name, mats, root)
        build_trim(v, name, mats, root)
        build_wheels(v, name, mats, root)
        tris = sum(len(p.vertices) - 2 for o in root.children for p in o.data.polygons)
        total += tris
        print(f"[cars] {name}: {tris} triangles")
    print(f"[cars] total {total}")
    if os.environ.get("EPIPHANY_NO_EXPORT") != "1":
        gw.export_glb(OUT_GLB)


if __name__ == "__main__":
    main()
