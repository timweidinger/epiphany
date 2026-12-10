#!/usr/bin/env python3
"""
Epiphany prologue: inside Halvorsen Stamping (Blender 5.2). This first slice is the entrance: the entry hall with
the time clock and card racks, the corridor to the press floor, and glimpses of the break room and locker room.

Run:   blender --background --python tools/blender/plant_entrance.py
Writes assets/plant_entrance.glb and assets/plant_entrance.json.

Same frame as plant_lot.glb (see plant_lot.py): the facade's outer face is z = 0, the employee door is centered on
x = 0, and the building runs north toward -z. The office and locker block is painted 8 in block under a 2 x 4
lay-in ceiling at 8 ft 6 in; the press floor starts past the double doors at z = -16.2.
"""

import json
import math
import os
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gw_common as gw  # noqa: E402
import plant_common as pc  # noqa: E402

OUT_GLB = os.path.join(gw.REPO_ROOT, "assets", "plant_entrance.glb")
OUT_JSON = os.path.join(gw.REPO_ROOT, "assets", "plant_entrance.json")

CEIL = 2.59                    # 8 ft 6 in lay-in ceiling
WALL_T = 0.2                   # 8 in block
EXT_IN = -0.2                  # inside face of the exterior wall
HALL = (-2.0, 2.0, EXT_IN, -4.2)          # entry hall x0, x1, z0, z1
COR = (-1.0, 1.0, -4.2, -16.2)            # corridor
BREAK = (-8.0, -1.0, -4.2, -11.0)          # break room
LOCKER = (1.0, 8.0, -4.2, -9.0)            # locker room
DOOR_W, DOOR_H, OPEN_W, OPEN_H = 0.914, 2.134, 1.016, 2.184
FLOOR_DOORS_Z = -16.2

C = {
    "wall_upper": pc.hexc("#d8ceb3"),   # institutional cream
    "wall_lower": pc.hexc("#7f8a7a"),   # gray-green wainscot paint
    "stripe": pc.hexc("#4f5a4c"),
    "door": pc.hexc("#6b4a33"),
    "frame": pc.hexc("#4a3a2c"),
    "steel_gray": pc.hexc("#8f9494"),
    "locker": pc.hexc("#7d868a"),
    "beige": pc.hexc("#cdbf9c"),
    "red": pc.hexc("#b3261e"),
    "yellow": pc.hexc("#e0b31a"),
    "black": pc.hexc("#121212"),
    "white": pc.hexc("#efede6"),
    "manila": pc.hexc("#d9c38f"),
    "cork": pc.hexc("#a07a4c"),
    "alum": pc.hexc("#b9bcbd"),
    "stainless": pc.hexc("#c4c6c6"),
    "blue": pc.hexc("#23488f"),
    "wood": pc.hexc("#8a6a48"),
    "rubber": pc.hexc("#1b1b1b"),
}
RNG = np.random.default_rng(1998)


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def vct_images(size=1024, tile_m=0.3048, tiles=4, seed=21):
    """Vinyl composition tile, 12 in, laid in a two-color checker with chips; a worn wax film. One image covers
    tiles x tiles. Returns (color, orm, normal)."""
    n = size // tiles
    yy, xx = np.mgrid[0:size, 0:size]
    ti, tj = xx // n, yy // n
    rng = np.random.default_rng(seed)
    a = np.array([0.80, 0.77, 0.69], dtype=np.float32)
    b = np.array([0.66, 0.65, 0.60], dtype=np.float32)
    checker = ((ti + tj) % 2)[:, :, None]
    col = a * (1 - checker) + b * checker
    tone = rng.normal(1.0, 0.025, (tiles, tiles))[tj, ti][:, :, None]
    chips = gw.fbm((size, size), 220, seed + 1, 2, periodic=True)
    chip_mask = (chips > 0.62).astype(np.float32)[:, :, None]
    chip2 = (gw.fbm((size, size), 260, seed + 2, 2, periodic=True) > 0.64).astype(np.float32)[:, :, None]
    col = col * tone * (1 - 0.25 * chip_mask) + 0.06 * chip2
    fx, fy = xx % n, yy % n
    seam = ((fx < 2) | (fy < 2)).astype(np.float32)
    col = col * (1 - 0.35 * seam[:, :, None])
    scuff = np.clip((gw.fbm((size, size), 30, seed + 3, 4, periodic=True) - 0.6) * 3, 0, 1)
    col = col * (1 - 0.12 * scuff[:, :, None])
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 1] = np.clip(0.32 + 0.25 * scuff + 0.2 * seam + 0.05 * chips, 0, 1)
    orm[:, :, 2] = 0.0
    h = -0.0006 * seam + 0.0001 * chips
    nrm = gw.height_to_normal(h / (tile_m * tiles), 1.0)
    return col.astype(np.float32), orm, nrm


def ceiling_images(size=512, seed=33):
    """Two 2 x 4 ft mineral fiber tiles side by side (1.22 m square) with fissures, in a white T-bar grid."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    fiss = gw.fbm((size, size), 70, seed, 3, periodic=True)
    pits = (gw.fbm((size, size), 180, seed + 1, 2, periodic=True) > 0.66).astype(np.float32)
    base = 0.86 + 0.06 * (fiss - 0.5) - 0.12 * pits
    grid = ((np.abs(xx - 0.5) < 0.012) | (xx < 0.012) | (xx > 0.988) | (yy < 0.006) | (yy > 0.994)).astype(np.float32)
    col = np.stack([base] * 3, -1) * np.array([0.97, 0.96, 0.92])
    col = col * (1 - grid[:, :, None]) + grid[:, :, None] * np.array([0.92, 0.92, 0.9])
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 1] = np.where(grid > 0, 0.4, 0.95)
    orm[:, :, 2] = np.where(grid > 0, 0.6, 0.0)
    nrm = gw.height_to_normal(-0.0015 * pits - 0.002 * grid + 0.0004 * fiss, 1.0)
    return col.astype(np.float32), orm, nrm


def prism_image(size=256):
    """A12 prismatic acrylic lens lit from behind: a fine grid of pyramids catching the tubes."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    g = np.abs(np.sin(xx * math.pi * 48)) * np.abs(np.sin(yy * math.pi * 48))
    tubes = 0.75 + 0.25 * np.clip(np.cos((xx - 0.5) * math.pi * 6), 0, 1)
    lum = (0.78 + 0.22 * g) * tubes
    normal = np.stack([lum * 0.97, lum, lum * 0.98], -1)
    band = np.exp(-((xx - 5 / 6) / 0.07) ** 2)
    dead = normal * (1 - 0.55 * band)[..., None]
    band = np.exp(-((xx - 1 / 6) / 0.07) ** 2)
    warm = normal * np.stack([1 + 0.0 * band, 1 - 0.1 * band, 1 - 0.3 * band], -1)
    return np.concatenate([normal, dead, warm], 0).astype(np.float32)


TROFFER_ROW = {3: 2, 5: 1}     # spot index -> lens atlas row: a warm tube in one corridor fixture, a dead one in another


def build_materials():
    m = {}
    col, orm, nrm = pc.cmu_images(1024)
    m["cmu"] = gw.pbr_material("pi_cmu", color=gw.np_image("pi_cmu_color", col * 1.05), normal=gw.np_image("pi_cmu_normal", nrm, "Non-Color"),
                               orm=gw.np_image("pi_cmu_orm", orm[::2, ::2], "Non-Color"), vertex_color=True)
    col, orm, nrm = vct_images()
    m["vct"] = gw.pbr_material("pi_vct", color=gw.np_image("pi_vct_color", col), normal=gw.np_image("pi_vct_normal", nrm, "Non-Color"),
                               orm=gw.np_image("pi_vct_orm", orm[::2, ::2], "Non-Color"), vertex_color=True)
    col, orm, nrm = ceiling_images()
    m["ceiling"] = gw.pbr_material("pi_ceiling", color=gw.np_image("pi_ceiling_color", col), normal=gw.np_image("pi_ceiling_normal", nrm, "Non-Color"),
                                   orm=gw.np_image("pi_ceiling_orm", orm, "Non-Color"), vertex_color=True)
    m["paint"] = gw.worn_paint_material("pi_paint", (0.93, 0.93, 0.93), size=1024, seed=9, dirt=0.25, roughness=0.45, vertex_color=True)
    m["steel"] = gw.pbr_material("pi_steel", base=(0.8, 0.8, 0.8), roughness=0.32, metallic=1.0, vertex_color=True)
    m["plastic"] = gw.pbr_material("pi_plastic", base=(0.9, 0.9, 0.9), roughness=0.55, vertex_color=True)
    m["paper"] = gw.pbr_material("pi_paper", base=(0.95, 0.95, 0.95), roughness=0.85, vertex_color=True, double_sided=True)
    m["glass"] = gw.pbr_material("pi_glass", base=(0.05, 0.06, 0.06), roughness=0.05, alpha=True)
    m["troffer"] = gw.pbr_material("pi_troffer_lens", color=gw.np_image("pi_troffer_color", prism_image()), roughness=0.4,
                                   emission=(1.0, 1.0, 1.0), emission_strength=1.0)
    # Emissive lens: drive emission from the prism image too.
    nt = m["troffer"].node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.1
    m["exit"] = gw.pbr_material("pi_exit_glow", base=(0.8, 0.1, 0.08), roughness=0.3, emission=(1.0, 0.08, 0.05), emission_strength=5.0)
    m["led_green"] = gw.pbr_material("pi_led_green", base=(0.1, 0.6, 0.2), roughness=0.3, emission=(0.2, 1.0, 0.3), emission_strength=3.0)
    m["lcd"] = gw.pbr_material("pi_lcd", base=(0.32, 0.38, 0.30), roughness=0.25, emission=(0.55, 0.68, 0.5), emission_strength=0.6)
    m["vend_glow"] = gw.pbr_material("pi_vend_glow", base=(0.9, 0.9, 0.85), roughness=0.3, emission=(1.0, 0.97, 0.9), emission_strength=1.4)
    return m


# ---------------------------------------------------------------------------
# Building blocks
# ---------------------------------------------------------------------------
def wall(bm, a, b, holes=(), y0=0.0, y1=CEIL, t=WALL_T):
    """Block wall on the centerline a -> b (glTF x, z) as boxes around holes [(s0, s1, top), ...] along the wall."""
    ax, az = a
    bx, bz = b
    L = math.hypot(bx - ax, bz - az)
    ux, uz = (bx - ax) / L, (bz - az) / L
    pieces = []
    cuts = sorted({0.0, L} | {h[0] for h in holes} | {h[1] for h in holes})
    for s0, s1 in zip(cuts[:-1], cuts[1:]):
        top = y0
        bottom_top = None
        for h in holes:
            if h[0] <= s0 + 1e-6 and s1 <= h[1] + 1e-6:
                bottom_top = h
        if bottom_top is None:
            pieces.append((s0, s1, y0, y1))
        else:
            hb = bottom_top[3] if len(bottom_top) > 3 else 0.0
            if hb > y0:
                pieces.append((s0, s1, y0, hb))
            if bottom_top[2] < y1:
                pieces.append((s0, s1, bottom_top[2], y1))
    for s0, s1, ya, yb in pieces:
        cx, cz = ax + ux * (s0 + s1) / 2, az + uz * (s0 + s1) / 2
        ln = s1 - s0
        sx = abs(ux) * ln + abs(uz) * t
        sz = abs(uz) * ln + abs(ux) * t
        gw.bm_box(bm, (cx, (ya + yb) / 2, cz), (sx, yb - ya, sz), uv_scale=1 / 1.6256)


def wall_paint(q):
    """Cream above, gray-green wainscot below 1.22 m, a dark stripe on the line, scuffs low down."""
    y = q[:, 1]
    up = np.array(C["wall_upper"])
    lo = np.array(C["wall_lower"])
    st = np.array(C["stripe"])
    col = np.where((y > 1.22)[:, None], up, lo)
    col = np.where((np.abs(y - 1.22) < 0.05)[:, None], st, col)
    col = col * (1.0 - 0.18 * np.clip(1.0 - y / 0.35, 0, 1))[:, None]
    return col


DOORS = []


def door_leaf(m, name, hinge, width, height, open_deg, side, parent, lite=None, color=None, kick=True, sign=None, swing=90.0):
    """A hollow metal door on a hinge Empty. hinge (glTF), side +1 hinge on the left looking from +normal, the leaf
    spans +local x. open_deg rotates it about +y (negative opens toward the viewer's side)."""
    # openDeg: how far the door opens from closed (positive turns the leaf's free edge from +x toward -z);
    # currentDeg: how it stands in the GLB.
    piv = pc.marker(name, hinge, 0.0, parent=parent, extras={"openDeg": swing, "currentDeg": open_deg})
    DOORS.append({"node": name, "hinge": [round(v, 4) for v in hinge], "width": width, "closedYawDeg": side, "openYawDeg": side + swing,
                  "currentYawDeg": side + open_deg})
    piv.rotation_euler = (0.0, 0.0, math.radians(side))
    t = 0.045

    def leaf(bm):
        if lite:
            lx0, lx1, ly0, ly1 = lite
            for (a, b, y0, y1) in [(0.0, lx0, 0.0, height), (lx1, width, 0.0, height), (lx0, lx1, 0.0, ly0), (lx0, lx1, ly1, height)]:
                gw.bm_box(bm, ((a + b) / 2, (y0 + y1) / 2, 0.0), (b - a, y1 - y0, t), uv_scale=1.0)
        else:
            gw.bm_box(bm, (width / 2, height / 2, 0.0), (width, height, t), uv_scale=1.0)

    lf = pc.bm_obj(name + "_leaf", leaf, [m["paint"]], parent=piv, smooth_angle=30)
    pc.tint(lf, color or C["door"], grime=lambda q: 0.85 + 0.15 * np.clip(q[:, 1] / 0.5, 0, 1))

    def hw(bm):
        hx = width - 0.07
        for zz in (t / 2, -t / 2):
            sgn = 1 if zz > 0 else -1
            gw.bm_cyl(bm, (hx, 1.0, zz), (hx, 1.0, zz + sgn * 0.016), 0.032, segs=16)
            gw.bm_cyl(bm, (hx, 1.0, zz + sgn * 0.016), (hx, 1.0, zz + sgn * 0.055), 0.01, segs=10)
            gw.bm_cyl(bm, (hx, 1.0, zz + sgn * 0.055), (hx - 0.12, 1.0, zz + sgn * 0.062), 0.009, segs=10)
            if kick:
                gw.bm_box(bm, (width / 2, 0.13, zz + sgn * 0.001), (width - 0.05, 0.25, 0.002), uv_scale=1.0)
        for y in (0.28, 1.06, 1.86):
            gw.bm_cyl(bm, (-0.004, y - 0.057, 0.0), (-0.004, y + 0.057, 0.0), 0.011, segs=10)

    h = pc.bm_obj(name + "_hardware", hw, [m["steel"]], parent=piv, smooth_angle=40)
    pc.tint(h, C["alum"])
    if lite:
        def g(bm):
            lx0, lx1, ly0, ly1 = lite
            gw.bm_box(bm, ((lx0 + lx1) / 2, (ly0 + ly1) / 2, 0.0), (lx1 - lx0, ly1 - ly0, 0.006), uv_scale=1.0)

        pc.bm_obj(name + "_glass", g, [m["glass"]], parent=piv, smooth_angle=None)
    piv.rotation_euler = (0.0, 0.0, math.radians(side + open_deg))
    return piv


def frame(bm, center, along, width=OPEN_W, height=OPEN_H, depth=WALL_T + 0.02, face=0.05):
    """Hollow metal frame in a wall opening: two jambs and a head. along: (ux, uz) of the wall."""
    cx, cz = center
    ux, uz = along
    for s in (-1, 1):
        x = cx + ux * s * (width / 2 + face / 2 - 0.05)
        z = cz + uz * s * (width / 2 + face / 2 - 0.05)
        gw.bm_box(bm, (x, height / 2, z), (abs(ux) * face + abs(uz) * depth, height, abs(uz) * face + abs(ux) * depth), uv_scale=1.0)
    gw.bm_box(bm, (cx, height - face / 2 + 0.05, cz), (abs(ux) * (width + 0.1) + abs(uz) * depth, face, abs(uz) * (width + 0.1) + abs(ux) * depth), uv_scale=1.0)


def sign_plate(m, name, pos, normal, w, h, plate_c, lines, text_c, parent, sizes=None):
    """Flat sign on a wall. normal: glTF unit vector out of the wall; lettering reads on that side."""
    nx, nz = normal
    # Reading direction: the viewer's right while facing the sign (looking down -normal).
    u = (nz, 0.0, -nx)
    x, y, z = pos

    def plate(bm):
        gw.bm_box(bm, (x + nx * 0.002, y, z + nz * 0.002), (abs(u[0]) * w + abs(nx) * 0.003, h, abs(u[2]) * w + abs(nz) * 0.003), uv_scale=1.0)

    p = pc.bm_obj(name, plate, [m["plastic"]], parent=parent, smooth_angle=None)
    pc.tint(p, plate_c)
    sizes = sizes or [h * 0.42 / max(1, len(lines))] * len(lines)
    objs = []
    yy = y + (sum(s * 1.25 for s in sizes) / 2) - sizes[0]
    for i, (txt, s) in enumerate(zip(lines, sizes)):
        objs.append(pc.text_object(f"{name}_t{i}", txt, s, m["plastic"], (x + nx * 0.0045, yy, z + nz * 0.0045), u, (0, 1, 0),
                                   depth=0.0006, parent=parent, max_width=w * 0.88))
        yy -= s * 1.25
    t = join(objs, name + "_text", parent)
    pc.tint(t, text_c)
    return p


def join(objs, name, parent):
    objs = [o for o in objs if o is not None]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name
    o.data.name = name
    if parent is not None and o.parent is not parent:
        mw = o.matrix_world.copy()
        o.parent = parent
        o.matrix_world = mw
    return o


# ---------------------------------------------------------------------------
# Shell: walls, floor, ceiling, lights
# ---------------------------------------------------------------------------
BREAK_DOOR_Z, BREAK_WIN = -6.0, (-9.7, -7.3, 1.0, 2.1)
LOCKER_DOOR_Z = -5.8
WEST_DOORS = [("MEN", -12.6), ("FIRST AID", -14.9)]
EAST_DOORS = [("TRAINING", -10.4), ("MAINTENANCE", -14.2)]


def build_walls(m, root):
    def walls(bm):
        hw = OPEN_W / 2
        # Exterior wall inside face (the lot GLB has the outer 6 cm of the jamb).
        wall(bm, (-8.4, EXT_IN / 2), (8.4, EXT_IN / 2), holes=[(8.4 - hw, 8.4 + hw, OPEN_H)], t=-EXT_IN)
        # Entry hall sides and its north shoulders.
        wall(bm, (HALL[0] - 0.1, EXT_IN), (HALL[0] - 0.1, HALL[3] - 0.1))
        wall(bm, (HALL[1] + 0.1, EXT_IN), (HALL[1] + 0.1, HALL[3] - 0.1))
        wall(bm, (HALL[0], HALL[3] - 0.1), (COR[0] - 0.1, HALL[3] - 0.1))
        wall(bm, (COR[1] + 0.1, HALL[3] - 0.1), (HALL[1], HALL[3] - 0.1))
        # Corridor walls with their doors and the break room window (sill 1.0 m, head 2.1 m).
        wz0 = HALL[3] - 0.1
        L = wz0 - (COR[3] - 0.1)
        west_holes = [(wz0 - BREAK_DOOR_Z - hw, wz0 - BREAK_DOOR_Z + hw, OPEN_H),
                      (wz0 - BREAK_WIN[1], wz0 - BREAK_WIN[0], BREAK_WIN[3], BREAK_WIN[2])]
        west_holes += [(wz0 - z - hw, wz0 - z + hw, OPEN_H) for _, z in WEST_DOORS]
        east_holes = [(wz0 - LOCKER_DOOR_Z - hw, wz0 - LOCKER_DOOR_Z + hw, OPEN_H)]
        east_holes += [(wz0 - z - hw, wz0 - z + hw, OPEN_H) for _, z in EAST_DOORS]
        wall(bm, (COR[0] - 0.1, wz0), (COR[0] - 0.1, wz0 - L), holes=west_holes)
        wall(bm, (COR[1] + 0.1, wz0), (COR[1] + 0.1, wz0 - L), holes=east_holes)
        # End wall with the double doors (1.83 m pair).
        wall(bm, (-8.4, FLOOR_DOORS_Z - 0.1), (8.4, FLOOR_DOORS_Z - 0.1), holes=[(8.4 - 0.97, 8.4 + 0.97, OPEN_H + 0.05)])
        # Break room: west and north walls; locker room: east and north walls.
        wall(bm, (BREAK[0] - 0.1, HALL[3] - 0.1), (BREAK[0] - 0.1, BREAK[3] - 0.1))
        wall(bm, (BREAK[0] - 0.1, BREAK[3] - 0.1), (COR[0] - 0.1, BREAK[3] - 0.1))
        wall(bm, (BREAK[0] - 0.1, HALL[3] - 0.1), (HALL[0] - 0.2, HALL[3] - 0.1))
        wall(bm, (LOCKER[1] + 0.1, HALL[3] - 0.1), (LOCKER[1] + 0.1, LOCKER[3] - 0.1))
        wall(bm, (COR[1] + 0.1, LOCKER[3] - 0.1), (LOCKER[1] + 0.1, LOCKER[3] - 0.1))
        wall(bm, (HALL[1] + 0.2, HALL[3] - 0.1), (LOCKER[1] + 0.1, HALL[3] - 0.1))

    w = pc.bm_obj("plant_int_walls", walls, [m["cmu"]], parent=root, smooth_angle=None)
    pc.tint(w, wall_paint(pc.world_verts(w)))

    def base(bm):
        # 4 in black rubber cove base along every corridor face.
        for x in (COR[0] - 0.0, COR[1] + 0.0):
            s = 1 if x < 0 else -1
            gw.bm_box(bm, (x + s * 0.003, 0.05, (COR[2] + COR[3]) / 2), (0.006, 0.1, COR[2] - COR[3]), uv_scale=1.0)
        for x in (HALL[0], HALL[1]):
            s = 1 if x < 0 else -1
            gw.bm_box(bm, (x + s * 0.003, 0.05, (HALL[2] + HALL[3]) / 2), (0.006, 0.1, HALL[2] - HALL[3]), uv_scale=1.0)

    b = pc.bm_obj("plant_int_cove_base", base, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(b, C["rubber"])

    def frames(bm):
        frame(bm, (0.0, EXT_IN / 2), (1, 0), depth=-EXT_IN + 0.02)
        frame(bm, (COR[0] - 0.1, BREAK_DOOR_Z), (0, 1))
        frame(bm, (COR[1] + 0.1, LOCKER_DOOR_Z), (0, 1))
        for _, z in WEST_DOORS:
            frame(bm, (COR[0] - 0.1, z), (0, 1))
        for _, z in EAST_DOORS:
            frame(bm, (COR[1] + 0.1, z), (0, 1))
        frame(bm, (0.0, FLOOR_DOORS_Z - 0.1), (1, 0), width=1.94, height=OPEN_H + 0.05)
        # Break room window: steel frame with a mullion.
        z0, z1, y0, y1 = BREAK_WIN
        x = COR[0] - 0.1
        for zz in (z0, z1):
            gw.bm_box(bm, (x, (y0 + y1) / 2, zz), (0.24, y1 - y0, 0.05), uv_scale=1.0)
        for yy in (y0, y1):
            gw.bm_box(bm, (x, yy, (z0 + z1) / 2), (0.24, 0.05, z1 - z0), uv_scale=1.0)
        gw.bm_box(bm, (x, (y0 + y1) / 2, (z0 + z1) / 2), (0.08, y1 - y0, 0.04), uv_scale=1.0)

    f = pc.bm_obj("plant_int_door_frames", frames, [m["paint"]], parent=root, smooth_angle=30)
    pc.tint(f, C["frame"])

    def win_glass(bm):
        z0, z1, y0, y1 = BREAK_WIN
        gw.bm_box(bm, (COR[0] - 0.1, (y0 + y1) / 2, (z0 + z1) / 2), (0.006, y1 - y0, z1 - z0), uv_scale=1.0)

    pc.bm_obj("plant_int_break_window_glass", win_glass, [m["glass"]], parent=root, smooth_angle=None)


def build_floor_ceiling(m, root):
    rects = [HALL, COR, BREAK, LOCKER]

    def floor(bm):
        for (x0, x1, z0, z1) in rects:
            pc.bm_quad(bm, (x0, 0.0, z0), (x1, 0.0, z0), (x1, 0.0, z1), (x0, 0.0, z1), uv_scale=1 / 1.2192)
        # Through every door opening.
        hw = OPEN_W / 2
        pc.bm_quad(bm, (-hw, 0.0, 0.0), (hw, 0.0, 0.0), (hw, 0.0, EXT_IN), (-hw, 0.0, EXT_IN), uv_scale=1 / 1.2192)

    fl = pc.bm_obj("plant_int_floor", floor, [m["vct"]], parent=root, smooth_angle=None)
    for f in fl.data.polygons:
        pass

    def traffic(q):
        # A gray traffic lane worn down the middle of the hall and corridor, darker at the doors.
        lane = np.exp(-(q[:, 0] ** 2) / 0.35)
        door = np.exp(-((q[:, 2] - 0.0) ** 2) / 2.0) + np.exp(-((q[:, 2] - FLOOR_DOORS_Z) ** 2) / 2.0)
        return 1.0 - 0.10 * lane - 0.12 * np.clip(door, 0, 1)

    # Subdivide for the vertex-color wear: cheaper to rebuild the floor as a grid.
    bpy.data.objects.remove(fl)
    verts, tris, uvs = [], [], []
    for (x0, x1, z0, z1) in rects + [(-OPEN_W / 2, OPEN_W / 2, 0.0, EXT_IN)]:
        xs = np.linspace(x0, x1, max(2, int(abs(x1 - x0) / 0.5) + 1))
        zs = np.linspace(z0, z1, max(2, int(abs(z1 - z0) / 0.5) + 1))
        X, Z = np.meshgrid(xs, zs)
        b0 = len(verts)
        for xv, zv in zip(X.ravel(), Z.ravel()):
            verts.append((xv, 0.0, zv))
            uvs.append((xv / 1.2192, -zv / 1.2192))
        nx = len(xs)
        for j in range(len(zs) - 1):
            for i in range(nx - 1):
                a = b0 + j * nx + i
                q = (a, a + 1, a + nx + 1, a + nx)
                # Normal up: (x0 < x1, z0 > z1) winds counterclockwise seen from above when listed a, a+nx, a+nx+1.
                tris.append((q[0], q[3], q[2]) if z1 < z0 else (q[0], q[1], q[2]))
                tris.append((q[0], q[2], q[1]) if z1 < z0 else (q[0], q[2], q[3]))
    V = np.array(verts, dtype=np.float32)
    col = np.array(C["white"]) * 0 + 1.0
    cols = np.ones((len(V), 3), dtype=np.float32) * traffic(V)[:, None]
    me = gw.mesh_from_arrays("plant_int_floor", np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1), np.array(tris, dtype=np.int32),
                             uvs=np.array(uvs, dtype=np.float32), colors=cols)
    me.materials.append(m["vct"])
    flo = gw.link(bpy.data.objects.new("plant_int_floor", me), root)
    me.update()
    # Make sure every face points up.
    me.calc_loop_triangles()
    up = np.array([p.normal.z for p in me.polygons])
    if (up < 0).any():
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        for f in bm.faces:
            if f.normal.z < 0:
                f.normal_flip()
        bm.to_mesh(me)
        bm.free()
    del flo

    def ceiling(bm):
        for (x0, x1, z0, z1) in rects:
            pc.bm_quad(bm, (x0, CEIL, z1), (x1, CEIL, z1), (x1, CEIL, z0), (x0, CEIL, z0), uv_scale=1 / 1.2192)

    ce = pc.bm_obj("plant_int_ceiling", ceiling, [m["ceiling"]], parent=root, smooth_angle=None)
    # Water stains on a few tiles near the exterior wall and the break room.
    def stains(q):
        s = np.ones(len(q))
        for (sx, sz, r) in ((-0.6, -1.0, 0.45), (0.4, -9.3, 0.35), (-5.2, -8.4, 0.5)):
            s *= 1.0 - 0.35 * np.exp(-((q[:, 0] - sx) ** 2 + (q[:, 2] - sz) ** 2) / (r * r))
        return s

    pc.tint(ce, (1.0, 0.98, 0.95), grime=stains)


def troffer_spots():
    spots = []
    for z in (-1.3, -3.2):
        spots.append((0.0, z, "x"))
    z = -5.4
    while z > COR[3] + 0.8:
        spots.append((0.0, z, "z"))
        z -= 2.44
    for (x, z) in ((-5.6, -5.6), (-3.0, -5.6), (-5.6, -9.2), (-3.0, -9.2), (3.6, -5.6), (6.0, -5.6), (3.6, -7.8), (6.0, -7.8)):
        spots.append((x, z, "x"))
    return spots


def build_lights(m, root):
    spots = troffer_spots()

    def housings(bm):
        for (x, z, ax) in spots:
            w, d = (1.2192, 0.6096) if ax == "x" else (0.6096, 1.2192)
            gw.bm_box(bm, (x, CEIL - 0.004, z), (w + 0.02, 0.012, d + 0.02), uv_scale=1.0)

    hs = pc.bm_obj("plant_int_troffer_frames", housings, [m["steel"]], parent=root, smooth_angle=None)
    pc.tint(hs, (0.85, 0.85, 0.83))

    def lenses(bm):
        uv = bm.loops.layers.uv.verify()
        for k, (x, z, ax) in enumerate(spots):
            row = TROFFER_ROW.get(k, 0)
            w, d = (1.18, 0.57) if ax == "x" else (0.57, 1.18)
            f = pc.bm_quad(bm, (x - w / 2, CEIL - 0.012, z + d / 2), (x + w / 2, CEIL - 0.012, z + d / 2), (x + w / 2, CEIL - 0.012, z - d / 2),
                           (x - w / 2, CEIL - 0.012, z - d / 2))
            f.normal_flip()
            for lp in f.loops:
                p = lp.vert.co
                u = (p.x - (x - w / 2)) / w
                v = (-p.y - (z - d / 2)) / d
                uu, vv = (u, v) if ax == "x" else (v, u)
                lp[uv].uv = (uu, (row + 0.01 + vv * 0.98) / 3.0)

    pc.bm_obj("plant_int_troffer_lenses", lenses, [m["troffer"]], parent=root, smooth_angle=None)
    for k, (x, z, ax) in enumerate(spots):
        pc.marker(f"plant_int_light_{k}", (x, CEIL - 0.05, z), 0.0, parent=root, extras={"kind": "troffer_2x4", "lamps": 3})
    # One tube out and one flickering, as in any plant hallway.
    pc.marker("plant_int_light_flicker", (0.0, CEIL - 0.05, -10.28), 0.0, parent=root)
    return spots


# ---------------------------------------------------------------------------
# Entry hall: time clock, card racks, bulletin board, safety counter
# ---------------------------------------------------------------------------
def uv_quad(bm, a, b, c, d):
    """A quad (counterclockwise from its front) with UVs 0..1 across it: u along a -> b, v along a -> d."""
    f = pc.bm_quad(bm, a, b, c, d)
    uv = bm.loops.layers.uv.verify()
    o = Vector(gw.g2b(*a))
    eu, ev = Vector(gw.g2b(*b)) - o, Vector(gw.g2b(*d)) - o
    for lp in f.loops:
        r = lp.vert.co - o
        lp[uv].uv = (r.dot(eu) / eu.length_squared, r.dot(ev) / ev.length_squared)
    return f


def build_time_clock(m, root):
    """Wall badge terminal (early 2010s): charcoal housing on a painted plywood backing board, prox pad, keypad,
    LEDs, and a separate LCD mesh the story writes "IN 05:46" onto. Conduit runs up to the ceiling."""
    x = HALL[0]            # west wall face; the terminal faces +x
    zc, yc = -2.2, 1.38

    def board(bm):
        gw.bm_box(bm, (x + 0.01, 1.42, zc), (0.02, 0.78, 0.62), bevel=0.003, segs=1, uv_scale=1.0)

    bd = pc.bm_obj("plant_entrance_time_clock_board", board, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(bd, pc.hexc("#5f6466"), grime=lambda q: 0.8 + 0.2 * np.clip((q[:, 1] - 1.0) / 0.5, 0, 1))

    def body(bm):
        gw.bm_box(bm, (x + 0.065, yc, zc), (0.09, 0.30, 0.22), bevel=0.012, segs=2, uv_scale=1.0)
        gw.bm_box(bm, (x + 0.112, yc + 0.075, zc), (0.006, 0.075, 0.16), bevel=0.003, segs=1, uv_scale=1.0)    # display bezel
        gw.bm_box(bm, (x + 0.112, yc - 0.085, zc - 0.035), (0.006, 0.09, 0.095), bevel=0.003, segs=1, uv_scale=1.0)    # keypad plate
        for (dy, dz) in ((0.32, -0.07), (0.32, 0.07), (-0.32, -0.07), (-0.32, 0.07)):
            gw.bm_cyl(bm, (x + 0.02, 1.42 + dy * 1.12, zc + dz * 4.0), (x + 0.026, 1.42 + dy * 1.12, zc + dz * 4.0), 0.009, segs=10)

    b = pc.bm_obj("plant_entrance_time_clock", body, [m["plastic"]], parent=root, smooth_angle=30)
    pc.tint(b, pc.hexc("#2c2e31"), grime=lambda q: 0.9 + 0.1 * (q[:, 1] > yc))

    def display(bm):
        w, h = 0.13, 0.05
        y0, y1 = yc + 0.075 - h / 2, yc + 0.075 + h / 2
        xs = x + 0.1155
        uv_quad(bm, (xs, y0, zc + w / 2), (xs, y0, zc - w / 2), (xs, y1, zc - w / 2), (xs, y1, zc + w / 2))

    pc.bm_obj("plant_entrance_time_clock_display", display, [m["lcd"]], parent=root, smooth_angle=None)

    def keys(bm):
        for r in range(4):
            for c in range(3):
                gw.bm_box(bm, (x + 0.117, yc - 0.05 - r * 0.021, zc - 0.065 + c * 0.028), (0.006, 0.016, 0.022), bevel=0.002, segs=1, uv_scale=1.0)

    k = pc.bm_obj("plant_entrance_time_clock_keys", keys, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(k, pc.hexc("#8d9194"), grime=lambda q: 0.75 + 0.25 * np.abs(np.sin(q[:, 2] * 140.0)))

    def pad(bm):
        gw.bm_cyl(bm, (x + 0.1105, yc - 0.065, zc + 0.065), (x + 0.114, yc - 0.065, zc + 0.065), 0.026, segs=24)

    pd = pc.bm_obj("plant_entrance_time_clock_pad", pad, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(pd, pc.hexc("#5e7d9a"))

    def leds(bm):
        gw.bm_cyl(bm, (x + 0.11, yc + 0.128, zc + 0.06), (x + 0.114, yc + 0.128, zc + 0.06), 0.004, segs=8)

    pc.bm_obj("plant_entrance_time_clock_led", leds, [m["led_green"]], parent=root, smooth_angle=None)
    t = pc.text_object("plant_entrance_time_clock_brand", "KRELLMAN TIMEWORKS", 0.009, m["plastic"], (x + 0.111, yc + 0.128, zc - 0.03),
                       (0, 0, -1), (0, 1, 0), depth=0.0004, parent=root)
    pc.tint(t, pc.hexc("#c9cccf"))
    lab = pc.text_object("plant_entrance_time_clock_label", "PRESENT BADGE", 0.008, m["plastic"], (x + 0.115, yc - 0.105, zc + 0.065),
                         (0, 0, -1), (0, 1, 0), depth=0.0004, parent=root)
    pc.tint(lab, C["white"])
    sign_plate(m, "plant_entrance_time_clock_sign", (x + 0.022, 1.74, zc), (1, 0), 0.42, 0.09, C["white"], ["BADGE IN / BADGE OUT AT START AND END OF SHIFT"],
               C["black"], root, sizes=[0.018])

    def conduit(bm):
        gw.bm_box(bm, (x + 0.03, yc + 0.1, zc - 0.12), (0.04, 0.04, 0.03), uv_scale=1.0)
        gw.bm_cyl(bm, (x + 0.03, yc + 0.1, zc - 0.13), (x + 0.03, yc + 0.1, zc - 0.25), 0.011, segs=10)
        gw.bm_cyl(bm, (x + 0.03, yc + 0.1, zc - 0.25), (x + 0.03, CEIL, zc - 0.25), 0.011, segs=10)

    cd = pc.bm_obj("plant_entrance_time_clock_conduit", conduit, [m["steel"]], parent=root, smooth_angle=40)
    pc.tint(cd, C["alum"])
    pc.marker("plant_entrance_time_clock_slot", (x + 0.12, yc - 0.065, zc + 0.065), -90.0, parent=root)

    # Wall clock beside the terminal, the one everybody checks.
    def wclock(bm):
        gw.bm_cyl(bm, (x + 0.0, 2.2, (zc + 0.5)), (x + 0.05, 2.2, (zc + 0.5)), 0.165, segs=32)

    wc = pc.bm_obj("plant_entrance_wall_clock", wclock, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(wc, C["black"])

    def wface(bm):
        gw.bm_cyl(bm, (x + 0.05, 2.2, (zc + 0.5)), (x + 0.052, 2.2, (zc + 0.5)), 0.15, segs=32)

    wf = pc.bm_obj("plant_entrance_wall_clock_face", wface, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(wf, C["white"])

    def wticks(bm):
        for k in range(12):
            a = k * math.pi / 6
            L = 0.02 if k % 3 == 0 else 0.012
            gw.bm_box(bm, (x + 0.054, 2.2 + math.cos(a) * 0.13, (zc + 0.5) - math.sin(a) * 0.13), (0.002, L if k % 6 == 0 else 0.006, 0.006 if k % 6 == 0 else L),
                      uv_scale=1.0)
        # 6:52 AM: the hour hand just shy of 7, the minute hand on 52.
        for ang, L, w in ((math.radians(-(6 * 30 + 26)), 0.075, 0.008), (math.radians(-312), 0.12, 0.005)):
            dz, dy = math.sin(-ang) * L, math.cos(ang) * L
            gw.bm_cyl(bm, (x + 0.056, 2.2, (zc + 0.5)), (x + 0.056, 2.2 + dy, (zc + 0.5) - dz), w / 2, segs=6)

    wt = pc.bm_obj("plant_entrance_wall_clock_hands", wticks, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(wt, C["black"])


def build_bulletin(m, root):
    x = HALL[1]          # east wall face, facing -x
    zc = -2.0

    def board(bm):
        gw.bm_box(bm, (x - 0.012, 1.45, zc), (0.024, 1.0, 1.52), uv_scale=1.0)

    b = pc.bm_obj("plant_entrance_bulletin_board", board, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(b, C["cork"], grime=lambda q: 0.9 + 0.1 * np.sin(q[:, 2] * 13 + q[:, 1] * 7))

    def trim(bm):
        for dy in (-0.5, 0.5):
            gw.bm_box(bm, (x - 0.02, 1.45 + dy, zc), (0.03, 0.03, 1.55), uv_scale=1.0)
        for dz in (-0.76, 0.76):
            gw.bm_box(bm, (x - 0.02, 1.45, zc + dz), (0.03, 1.03, 0.03), uv_scale=1.0)

    tr = pc.bm_obj("plant_entrance_bulletin_trim", trim, [m["steel"]], parent=root, smooth_angle=None)
    pc.tint(tr, C["alum"])
    notices = [
        # (z offset, y, w, h, paper, headline, body lines)
        (-0.52, 1.66, 0.215, 0.28, C["white"], "NOTICE", 9),
        (-0.24, 1.70, 0.215, 0.28, pc.hexc("#f2e27a"), "OVERTIME SIGN-UP", 12),
        (0.45, 1.68, 0.215, 0.28, pc.hexc("#f6c7c0"), "UNION HALL", 8),
        (-0.48, 1.22, 0.215, 0.28, C["white"], "JOB POSTING", 10),
        (-0.15, 1.24, 0.19, 0.14, pc.hexc("#cfe3f1"), "FOR SALE", 3),
        (0.18, 1.22, 0.215, 0.28, C["white"], "SECOND SHIFT", 9),
        (0.52, 1.20, 0.17, 0.22, pc.hexc("#d9f0c9"), "TURKEY RAFFLE", 4),
    ]
    bodies = {
        "NOTICE": ["EFFECTIVE MONDAY OCT 20", "LINE 3 BREAKS MOVE TO", "9:00 / 11:30 / 2:00"],
        "SAFETY MEETING": ["THURSDAY 2:45 PM", "TRAINING ROOM"],
        "FOR SALE": ["'88 BASS BOAT", "EXT 214"],
        "TURKEY RAFFLE": ["$1 A TICKET", "SEE DEB"],
    }
    papers, heads, lines = [], [], []
    for (dz, y, w, h, colr, head, nlines) in notices:
        z = zc + dz
        tilt = RNG.normal(0, 1.2)

        def pap(bm, z=z, y=y, w=w, h=h):
            gw.bm_box(bm, (x - 0.026, y, z), (0.0015, h, w), uv_scale=1.0)

        p = pc.bm_obj(f"plant_entrance_notice_{head.lower().replace(' ', '_').replace('-', '_')}", pap, [m["paper"]], parent=root, smooth_angle=None)
        pc.tint(p, colr)
        papers.append(p)
        heads.append(pc.text_object(f"_h_{len(heads)}", head, min(0.024, w / max(6, len(head)) * 1.5), m["plastic"], (x - 0.0275, y + h / 2 - 0.045, z), (0, 0, 1),
                                    (0, 1, 0), depth=0.0003, parent=root, max_width=w * 0.85))
        body = bodies.get(head)
        yy = y + h / 2 - 0.075
        if body:
            for ln in body:
                lines.append(pc.text_object(f"_l_{len(lines)}", ln, 0.012, m["plastic"], (x - 0.0275, yy, z), (0, 0, 1), (0, 1, 0),
                                            depth=0.0002, parent=root, max_width=w * 0.85))
                yy -= 0.018
        else:
            def bars(bm, y0=yy, z=z, w=w, n=nlines):
                for k in range(n):
                    ww = w * (0.7 if k % 4 == 3 else 0.82)
                    gw.bm_box(bm, (x - 0.0275, y0 - k * 0.016, z - (w * 0.82 - ww) / 2), (0.0004, 0.005, ww), uv_scale=1.0)

            lines.append(pc.bm_obj(f"_b_{len(lines)}", bars, [m["plastic"]], parent=root, smooth_angle=None))
    pc.tint(join(heads, "plant_entrance_notice_heads", root), C["black"])

    # The story's flyer: letter size, portrait, its own mesh with UVs 0..1 across the face (textured at runtime).
    def flyer(bm):
        fz, fy, w, h = zc + 0.07, 1.56, 0.216, 0.279
        xf = x - 0.0275
        uv_quad(bm, (xf, fy - h / 2, fz - w / 2), (xf, fy - h / 2, fz + w / 2), (xf, fy + h / 2, fz + w / 2), (xf, fy + h / 2, fz - w / 2))

    fl = pc.bm_obj("plant_entrance_flyer", flyer, [m["paper"]], parent=root, smooth_angle=None)
    pc.tint(fl, C["white"])
    pc.tint(join(lines, "plant_entrance_notice_text", root), pc.hexc("#3a3a3a"))

    def pins(bm):
        for (dz, y, w, h, *_rest) in notices:
            gw.bm_cyl(bm, (x - 0.026, y + h / 2 - 0.012, zc + dz), (x - 0.034, y + h / 2 - 0.012, zc + dz), 0.005, segs=8)

    pn = pc.bm_obj("plant_entrance_pins", pins, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(pn, C["red"])

    # Safety counter above the board: white panel, red header, number cards slid into slots.
    def counter(bm):
        gw.bm_box(bm, (x - 0.01, 2.28, zc), (0.02, 0.5, 1.3), uv_scale=1.0)

    ct = pc.bm_obj("plant_entrance_safety_board", counter, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(ct, C["white"])

    def header(bm):
        gw.bm_box(bm, (x - 0.021, 2.47, zc), (0.002, 0.11, 1.3), uv_scale=1.0)

    hd = pc.bm_obj("plant_entrance_safety_board_header", header, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(hd, C["blue"])
    t1 = pc.text_object("_s1", "HALVORSEN STAMPING SAFETY RECORD", 0.05, m["plastic"], (x - 0.0225, 2.452, zc), (0, 0, 1), (0, 1, 0), depth=0.0005,
                        parent=root, max_width=1.2)
    pc.tint(t1, C["white"])
    t2 = pc.text_object("_s2", "DAYS WITHOUT A LOST TIME ACCIDENT", 0.034, m["plastic"], (x - 0.0225, 2.10, zc + 0.12), (0, 0, 1), (0, 1, 0),
                        depth=0.0005, parent=root, max_width=0.95)
    t3 = pc.text_object("_s3", "BEST", 0.03, m["plastic"], (x - 0.0225, 2.33, zc + 0.42), (0, 0, 1), (0, 1, 0), depth=0.0005, parent=root)
    t4 = pc.text_object("_s4", "312", 0.13, m["plastic"], (x - 0.0225, 2.18, zc - 0.44), (0, 0, 1), (0, 1, 0), depth=0.0008, parent=root)
    t5 = pc.text_object("_s5", "1,046", 0.07, m["plastic"], (x - 0.0225, 2.22, zc + 0.42), (0, 0, 1), (0, 1, 0), depth=0.0008, parent=root)
    pc.tint(join([t2, t3, t4, t5], "plant_entrance_safety_board_text", root), C["black"])
    pc.tint(t1, C["white"])
    t1.name = "plant_entrance_safety_board_title"


def build_hall_details(m, root):
    # Walk-off mat at the door: black rubber with ribs.
    def mat(bm):
        gw.bm_box(bm, (0.0, 0.004, -1.25), (1.2, 0.008, 1.8), bevel=0.003, segs=1, uv_scale=1.0)
        for k in range(14):
            gw.bm_box(bm, (0.0, 0.0095, -0.45 - k * 0.12), (1.1, 0.003, 0.035), uv_scale=1.0)

    mt = pc.bm_obj("plant_entrance_floor_mat", mat, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(mt, C["rubber"], grime=lambda q: 0.9 + 0.2 * np.exp(-(q[:, 0] ** 2) / 0.1))

    # Exit sign over the door, inside, and the pull station on the latch side.
    def exit_box(bm):
        gw.bm_box(bm, (0.0, 2.38, EXT_IN - 0.035), (0.33, 0.2, 0.07), bevel=0.006, segs=1, uv_scale=1.0)

    ex = pc.bm_obj("plant_entrance_exit_sign", exit_box, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(ex, C["white"])
    et = pc.text_object("plant_entrance_exit_sign_text", "EXIT", 0.11, m["exit"], (0.0, 2.33, EXT_IN - 0.071), (-1, 0, 0), (0, 1, 0), depth=0.002,
                        parent=root)

    def pull(bm):
        gw.bm_box(bm, (0.85, 1.2, EXT_IN - 0.03), (0.11, 0.15, 0.06), bevel=0.008, segs=2, uv_scale=1.0)

    pl = pc.bm_obj("plant_entrance_pull_station", pull, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(pl, C["red"])
    pt = pc.text_object("plant_entrance_pull_station_text", "FIRE", 0.022, m["plastic"], (0.85, 1.235, EXT_IN - 0.061), (-1, 0, 0), (0, 1, 0), depth=0.0005,
                        parent=root)
    pc.tint(pt, C["white"])

    # Fire extinguisher on its hook, east wall, with the red sign above.
    ez = -3.7

    def ext(bm):
        x = HALL[1] - 0.09
        gw.bm_lathe(bm, (x, 0.92, ez), (0, 1, 0), [(0.0, 0.0), (0.07, 0.0), (0.075, 0.03), (0.075, 0.40), (0.05, 0.46), (0.02, 0.48), (0.0, 0.48)], segs=20)
        gw.bm_tube(bm, [(x + 0.02, 1.38, ez + 0.03), (x + 0.03, 1.3, ez + 0.09), (x + 0.04, 1.05, ez + 0.09)], 0.009, segs=8)

    e = pc.bm_obj("plant_entrance_extinguisher", ext, [m["paint"]], parent=root, smooth_angle=40)
    pc.tint(e, C["red"])

    def ehead(bm):
        x = HALL[1] - 0.09
        gw.bm_box(bm, (x, 1.43, ez), (0.05, 0.06, 0.1), uv_scale=1.0)
        gw.bm_box(bm, (x + 0.02, 1.47, ez - 0.03), (0.02, 0.01, 0.12), uv_scale=1.0)
        gw.bm_box(bm, (HALL[1] - 0.01, 1.3, ez), (0.02, 0.12, 0.06), uv_scale=1.0)

    eh = pc.bm_obj("plant_entrance_extinguisher_head", ehead, [m["steel"]], parent=root, smooth_angle=None)
    pc.tint(eh, C["black"])
    sign_plate(m, "plant_entrance_extinguisher_sign", (HALL[1] - 0.003, 1.95, ez), (-1, 0), 0.22, 0.3, C["red"], ["FIRE", "EXTINGUISHER"], C["white"], root,
               sizes=[0.04, 0.026])

    # A 32 gal trash can by the hall corner.
    def can(bm):
        gw.bm_lathe(bm, (1.55, 0.0, -3.75), (0, 1, 0), [(0.0, 0.0), (0.24, 0.0), (0.27, 0.76), (0.285, 0.77), (0.285, 0.79), (0.26, 0.79), (0.24, 0.02)], segs=24)

    cn = pc.bm_obj("plant_entrance_trash_can", can, [m["plastic"]], parent=root, smooth_angle=40)
    pc.tint(cn, C["steel_gray"])

    # Thermostat and light switch.
    def small(bm):
        gw.bm_box(bm, (-1.7, 1.45, EXT_IN - 0.015), (0.12, 0.08, 0.03), bevel=0.008, segs=2, uv_scale=1.0)
        gw.bm_box(bm, (HALL[0] + 0.01, 1.22, -0.6), (0.01, 0.115, 0.07), uv_scale=1.0)

    sm = pc.bm_obj("plant_entrance_controls", small, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(sm, C["beige"])


# ---------------------------------------------------------------------------
# Corridor doors, signs, fountain
# ---------------------------------------------------------------------------
def build_corridor(m, root):
    hw = OPEN_W / 2
    # The employee door, closed behind the player: same hinge and leaf as plant_lot_entrance_door.
    door_leaf(m, "plant_entrance_door_lot", (-DOOR_W / 2, 0.0, -0.06), DOOR_W, DOOR_H, 0.0, 0.0, root, lite=(0.56, 0.72, 1.12, 1.88),
              swing=-95.0)
    # Break room door propped open into the room; locker room door open; the others closed.
    door_leaf(m, "plant_entrance_break_room_door", (COR[0] - 0.1, 0.0, BREAK_DOOR_Z + DOOR_W / 2), DOOR_W, DOOR_H, 80.0, 90.0, root,
              lite=(0.62, 0.78, 1.1, 1.74))
    door_leaf(m, "plant_entrance_locker_room_door", (COR[1] + 0.1, 0.0, LOCKER_DOOR_Z - DOOR_W / 2), DOOR_W, DOOR_H, 75.0, -90.0, root)
    for label, z in WEST_DOORS:
        door_leaf(m, "plant_entrance_door_" + label.lower().replace(" ", "_"), (COR[0] - 0.1, 0.0, z + DOOR_W / 2), DOOR_W, DOOR_H, 0.0, 90.0, root)
    for label, z in EAST_DOORS:
        door_leaf(m, "plant_entrance_door_" + label.lower().replace(" ", "_"), (COR[1] + 0.1, 0.0, z - DOOR_W / 2), DOOR_W, DOOR_H, 0.0, -90.0, root)
    # Door signs on the latch side at 1.5 m.
    for label, z in [("BREAK ROOM", BREAK_DOOR_Z)] + WEST_DOORS:
        sign_plate(m, "plant_entrance_sign_" + label.lower().replace(" ", "_"), (COR[0] + 0.003, 1.55, z - hw - 0.25), (1, 0), 0.3, 0.1, C["blue"], [label],
                   C["white"], root, sizes=[0.034])
    for label, z in [("LOCKER ROOM", LOCKER_DOOR_Z)] + EAST_DOORS:
        sign_plate(m, "plant_entrance_sign_" + label.lower().replace(" ", "_"), (COR[1] - 0.003, 1.55, z + hw + 0.25), (-1, 0), 0.3, 0.1, C["blue"], [label],
                   C["white"], root, sizes=[0.034])
    pc.marker("plant_entrance_spawn", (0.25, 0.0, -0.75), 0.0, parent=root)
    pc.marker("plant_entrance_door_floor", (0.0, 1.1, FLOOR_DOORS_Z + 0.3), 0.0, parent=root, extras={"radius": 1.2})
    # Double doors to the floor, vision lites, closed; PUSH plates on the corridor side.
    zf = FLOOR_DOORS_Z - 0.1
    door_leaf(m, "plant_entrance_door_floor_l", (-0.915, 0.0, zf), 0.905, DOOR_H + 0.05, 0.0, 0.0, root, lite=(0.3, 0.6, 1.15, 1.85), color=C["frame"])
    door_leaf(m, "plant_entrance_door_floor_r", (0.915, 0.0, zf), 0.905, DOOR_H + 0.05, 0.0, 180.0, root, lite=(0.3, 0.6, 1.15, 1.85), color=C["frame"],
              swing=-90.0)
    sign_plate(m, "plant_entrance_floor_sign", (0.0, 2.42, zf + 0.105), (0, 1), 1.6, 0.26, C["yellow"],
               ["CAUTION", "HEARING AND EYE PROTECTION REQUIRED BEYOND THIS POINT"], C["black"], root, sizes=[0.075, 0.04])
    sign_plate(m, "plant_entrance_floor_sign_area", (-1.4 + 0.0, 1.55, zf + 0.105), (0, 1), 0.36, 0.16, C["white"], ["PRESS LINE 3", "STAMPING"],
               C["black"], root, sizes=[0.04, 0.03])

    # Yellow and black hazard tape across the threshold.
    def tape(bm):
        for k in range(12):
            x0 = -0.97 + k * 0.1617
            gw.bm_box(bm, (x0 + 0.04, 0.0015, FLOOR_DOORS_Z + 0.18), (0.08, 0.003, 0.09), uv_scale=1.0)

    tp = pc.bm_obj("plant_entrance_threshold_tape", tape, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(tp, C["yellow"])

    def tape_b(bm):
        for k in range(12):
            x0 = -0.97 + k * 0.1617
            gw.bm_box(bm, (x0 + 0.12, 0.0015, FLOOR_DOORS_Z + 0.18), (0.08, 0.003, 0.09), uv_scale=1.0)

    tb = pc.bm_obj("plant_entrance_threshold_tape_b", tape_b, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(tb, C["black"])

    # Drinking fountain on the west wall between the window and the restrooms.
    fz = -10.9

    def fountain(bm):
        x = COR[0] + 0.0
        gw.bm_box(bm, (x + 0.2, 0.92, fz), (0.4, 0.12, 0.4), bevel=0.03, segs=3, uv_scale=1.0)
        gw.bm_box(bm, (x + 0.06, 0.65, fz), (0.12, 0.45, 0.3), bevel=0.01, segs=1, uv_scale=1.0)
        gw.bm_cyl(bm, (x + 0.12, 0.99, fz), (x + 0.16, 1.02, fz), 0.012, segs=10)
        gw.bm_box(bm, (x + 0.37, 0.95, fz - 0.15), (0.03, 0.04, 0.05), uv_scale=1.0)

    fo = pc.bm_obj("plant_entrance_drinking_fountain", fountain, [m["steel"]], parent=root, smooth_angle=40)
    pc.tint(fo, C["stainless"])


# ---------------------------------------------------------------------------
# Break room and locker room glimpses
# ---------------------------------------------------------------------------
def chair(bm, x, z, yaw):
    """Stacking chair: chrome tube frame, molded seat and back."""
    c, s = math.cos(yaw), math.sin(yaw)

    def P(dx, y, dz):
        return (x + c * dx + s * dz, y, z - s * dx + c * dz)

    for dx in (-0.2, 0.2):
        for dz in (-0.2, 0.2):
            gw.bm_cyl(bm, P(dx, 0.0, dz), P(dx * 0.95, 0.44, dz * 0.95), 0.011, segs=6)
        gw.bm_cyl(bm, P(dx, 0.44, 0.2), P(dx, 0.86, 0.25), 0.011, segs=6)


def build_break_room(m, root):
    x0, x1, z0, z1 = BREAK

    def tables(bm):
        for (tx, tz) in ((-4.3, -6.3), (-4.3, -8.9)):
            gw.bm_box(bm, (tx, 0.735, tz), (1.83, 0.03, 0.76), bevel=0.01, segs=1, uv_scale=1.0)

    t = pc.bm_obj("plant_brk_tables", tables, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(t, pc.hexc("#b8ad94"))

    def legs(bm):
        for (tx, tz) in ((-4.3, -6.3), (-4.3, -8.9)):
            for dx in (-0.8, 0.8):
                for dz in (-0.3, 0.3):
                    gw.bm_cyl(bm, (tx + dx, 0.0, tz + dz), (tx + dx, 0.72, tz + dz), 0.014, segs=8)
        for (tx, tz) in ((-4.3, -6.3), (-4.3, -8.9)):
            for k, dx in enumerate((-0.55, 0.0, 0.55)):
                chair(bm, tx + dx, tz + 0.62, math.pi + RNG.normal(0, 0.15))
                if k != 1:
                    chair(bm, tx + dx, tz - 0.62, RNG.normal(0, 0.15))

    lg = pc.bm_obj("plant_brk_frames", legs, [m["steel"]], parent=root, smooth_angle=40)
    pc.tint(lg, (0.75, 0.75, 0.75))

    def seats(bm):
        for (tx, tz) in ((-4.3, -6.3), (-4.3, -8.9)):
            for k, dx in enumerate((-0.55, 0.0, 0.55)):
                for side in ((1, math.pi), (-1, 0.0)) if k != 1 else ((1, math.pi),):
                    sgn, yaw = side
                    cz = tz + sgn * 0.62
                    gw.bm_box(bm, (tx + dx, 0.455, cz), (0.44, 0.03, 0.42), bevel=0.01, segs=1, uv_scale=1.0)
                    gw.bm_box(bm, (tx + dx, 0.72, cz + sgn * 0.22), (0.42, 0.26, 0.025), bevel=0.01, segs=1, uv_scale=1.0)

    st = pc.bm_obj("plant_brk_seats", seats, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(st, pc.hexc("#3f5d78"))

    # Vending machines against the west wall, a counter with a microwave and coffee maker on the north wall.
    def vend(bm):
        for vz in (-5.0, -6.05):
            gw.bm_box(bm, (x0 + 0.45, 0.915, vz), (0.9, 1.83, 0.92), bevel=0.01, segs=1, uv_scale=1.0)

    v = pc.bm_obj("plant_brk_vending", vend, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(v, pc.hexc("#2b2d30"))

    def vend_faces(bm):
        gw.bm_box(bm, (x0 + 0.905, 1.05, -5.08), (0.01, 1.3, 0.62), uv_scale=1.0)
        gw.bm_box(bm, (x0 + 0.905, 1.0, -6.05), (0.01, 1.55, 0.82), uv_scale=1.0)

    pc.bm_obj("plant_brk_vending_glow", vend_faces, [m["vend_glow"]], parent=root, smooth_angle=None)

    def snacks(bm):
        for r in range(6):
            for c in range(6):
                gw.bm_box(bm, (x0 + 0.88, 0.55 + r * 0.19, -5.32 + c * 0.095), (0.03, 0.12, 0.07), uv_scale=1.0)

    sn = pc.bm_obj("plant_brk_snacks", snacks, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(sn, np.array([[0.7, 0.2, 0.1], [0.9, 0.7, 0.1], [0.2, 0.4, 0.8], [0.8, 0.5, 0.2]])[
        (np.arange(len(sn.data.vertices)) // 8) % 4])
    tv = pc.text_object("plant_brk_vending_brand", "COLD DRINKS", 0.08, m["plastic"], (x0 + 0.912, 1.6, -6.05), (0, 0, 1), (0, 1, 0), depth=0.001,
                        parent=root, max_width=0.7)
    pc.tint(tv, C["red"])

    def counter(bm):
        gw.bm_box(bm, (-3.4, 0.45, z1 + 0.32), (2.4, 0.9, 0.6), uv_scale=1.0)
        gw.bm_box(bm, (-3.4, 0.915, z1 + 0.32), (2.44, 0.03, 0.64), uv_scale=1.0)
        # The sink cabinet's doors and the drawer line.
        for dx in (-0.6, 0.0, 0.6):
            gw.bm_box(bm, (-3.4 + dx, 0.42, z1 + 0.625), (0.58, 0.7, 0.012), bevel=0.004, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (-1.6, 0.85, z1 + 0.37), (0.75, 1.7, 0.7), bevel=0.02, segs=1, uv_scale=1.0)        # refrigerator

    ct = pc.bm_obj("plant_brk_counter", counter, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(ct, pc.hexc("#d8d2c2"))
    gw.import_ph_model("vintage_microwave", "plant_brk_microwave", res="1k", tex_size=512, parent=root, loc=(-4.15, 0.93, z1 + 0.33), yaw_deg=0.0)
    box = gw.import_ph_model("cardboard_box_01", "plant_brk_box_on_fridge", res="1k", tex_size=512, parent=root, loc=(-1.55, 1.7, z1 + 0.4), yaw_deg=8.0)

    def coffee(bm):
        cx, cz = -3.35, z1 + 0.3
        gw.bm_box(bm, (cx, 0.95, cz), (0.22, 0.04, 0.26), bevel=0.008, segs=1, uv_scale=1.0)            # warmer base
        gw.bm_box(bm, (cx, 1.13, cz - 0.09), (0.22, 0.36, 0.08), bevel=0.01, segs=1, uv_scale=1.0)      # reservoir tower
        gw.bm_box(bm, (cx, 1.27, cz - 0.01), (0.22, 0.08, 0.22), bevel=0.01, segs=1, uv_scale=1.0)      # brew head
        # Fridge: freezer and fresh-food doors, long handles.
        fz = z1 + 0.72
        gw.bm_box(bm, (-1.6, 1.24, fz + 0.004), (0.74, 0.012, 0.008), uv_scale=1.0)
        for (y0, y1) in ((1.3, 1.62), (0.55, 1.18)):
            gw.bm_cyl(bm, (-1.3, y0, fz + 0.04), (-1.3, y1, fz + 0.04), 0.012, segs=8)
            gw.bm_box(bm, (-1.3, y0, fz + 0.02), (0.02, 0.02, 0.04), uv_scale=1.0)
            gw.bm_box(bm, (-1.3, y1, fz + 0.02), (0.02, 0.02, 0.04), uv_scale=1.0)

    cf = pc.bm_obj("plant_brk_appliances", coffee, [m["plastic"]], parent=root, smooth_angle=30)
    pc.tint(cf, (0.05, 0.05, 0.05))

    def sink(bm):
        cz = z1 + 0.3
        # Stainless sink in the counter, a gooseneck faucet and its handles.
        sx = -2.55
        gw.bm_box(bm, (sx, 0.928, cz + 0.03), (0.5, 0.006, 0.4), uv_scale=1.0)
        gw.bm_cyl(bm, (sx, 0.93, cz - 0.16), (sx, 1.2, cz - 0.16), 0.012, segs=10)
        gw.bm_cyl(bm, (sx, 1.2, cz - 0.16), (sx, 1.2, cz + 0.02), 0.012, segs=10)
        gw.bm_cyl(bm, (sx, 1.2, cz + 0.02), (sx, 1.14, cz + 0.02), 0.01, segs=10)
        for dx in (-0.09, 0.09):
            gw.bm_cyl(bm, (sx + dx, 0.93, cz - 0.16), (sx + dx, 0.99, cz - 0.16), 0.016, segs=10)

    sk = pc.bm_obj("plant_brk_sink", sink, [m["steel"]], parent=root, smooth_angle=30)
    pc.tint(sk, (0.8, 0.8, 0.8))

    def warmer_plastic(bm):
        cx, cz = -3.35, z1 + 0.3
        gw.bm_box(bm, (cx, 1.13, cz - 0.135), (0.225, 0.37, 0.012), uv_scale=1.0)
        gw.bm_box(bm, (cx, 0.952, cz + 0.135), (0.2, 0.035, 0.012), uv_scale=1.0)

    wp = pc.bm_obj("plant_brk_coffee_body", warmer_plastic, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(wp, pc.hexc("#1e1e1e"))

    def mugs(bm):
        for (mx, mz, yaw) in ((-3.0, z1 + 0.42, 0.4), (-2.95, z1 + 0.2, 2.0), (-3.7, z1 + 0.45, -0.6), (-2.2, z1 + 0.5, 1.2)):
            gw.bm_lathe(bm, (mx, 0.93, mz), (0, 1, 0), [(0.0, 0.003), (0.04, 0.0), (0.042, 0.095), (0.037, 0.095), (0.035, 0.01), (0.0, 0.01)], segs=14)
            gw.bm_box(bm, (mx + math.cos(yaw) * 0.05, 0.98, mz + math.sin(yaw) * 0.05), (0.012 + 0.006 * abs(math.cos(yaw)), 0.05, 0.012 + 0.006 * abs(math.sin(yaw))), uv_scale=1.0)

    mg = pc.bm_obj("plant_brk_mugs", mugs, [m["plastic"]], parent=root, smooth_angle=40)
    pc.tint(mg, np.array([pc.hexc(c) for c in ("#e9e4d6", "#2a4c7a", "#a8322a", "#e9e4d6")])[
        np.minimum(np.arange(len(mg.data.vertices)) * 4 // max(len(mg.data.vertices), 1), 3)])

    def magnets(bm):
        fz = z1 + 0.72
        for k, (mx, my) in enumerate(((-1.85, 1.5), (-1.7, 1.42), (-1.48, 1.55), (-1.8, 1.0), (-1.6, 0.95), (-1.45, 1.08))):
            gw.bm_box(bm, (mx, my, fz + 0.008), (0.04 + 0.02 * (k % 2), 0.03, 0.012), bevel=0.004, segs=1, uv_scale=1.0)

    mgn = pc.bm_obj("plant_brk_fridge_magnets", magnets, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(mgn, np.array([pc.hexc(c) for c in ("#c8402a", "#e0b31a", "#2f6db0", "#3a8a3a")])[(np.arange(len(mgn.data.vertices)) // 8) % 4])

    def fan(bm):
        x, z = x0 + 0.5, -7.6
        gw.bm_cyl(bm, (x, 0.0, z), (x, 0.03, z), 0.2, segs=20)
        gw.bm_cyl(bm, (x, 0.03, z), (x, 1.12, z), 0.014, segs=8)
        gw.bm_cyl(bm, (x - 0.05, 1.18, z), (x + 0.07, 1.18, z), 0.06, segs=14)
        for dx in (0.1, 0.2):
            gw.bm_cyl(bm, (x + dx, 1.18, z), (x + dx + 0.01, 1.18, z), 0.22, segs=28, cap=False)
        for k in range(12):
            a = k * math.pi / 6
            gw.bm_cyl(bm, (x + 0.2, 1.18, z), (x + 0.2, 1.18 + 0.22 * math.sin(a), z + 0.22 * math.cos(a)), 0.003, segs=4)
        for k in range(3):
            a = k * 2 * math.pi / 3 + 0.3
            gw.bm_box(bm, (x + 0.15, 1.18 + 0.1 * math.sin(a), z + 0.1 * math.cos(a)), (0.01, 0.07 + 0.05 * abs(math.cos(a)), 0.07 + 0.05 * abs(math.sin(a))), uv_scale=1.0)

    fn = pc.bm_obj("plant_brk_fan", fan, [m["plastic"]], parent=root, smooth_angle=40)
    pc.tint(fn, pc.hexc("#cfc8b4"))

    # Spare chairs stacked six high in the corner.
    def stack_frames(bm):
        chair(bm, x0 + 0.45, z1 + 0.45, 0.0)
        for k in range(1, 6):
            for dx in (-0.2, 0.2):
                c, s_ = 1.0, 0.0
                px, pz = x0 + 0.45 + c * dx + s_ * 0.2, z1 + 0.45 - s_ * dx + c * 0.2
                gw.bm_cyl(bm, (px, 0.86 + (k - 1) * 0.055, pz), (px, 0.86 + k * 0.055, pz), 0.011, segs=6)

    sf = pc.bm_obj("plant_brk_chair_stack_frames", stack_frames, [m["steel"]], parent=root, smooth_angle=40)
    pc.tint(sf, (0.75, 0.75, 0.75))

    def stack_seats(bm):
        c, s_ = 1.0, 0.0
        for k in range(6):
            cx, cz = x0 + 0.45, z1 + 0.45
            gw.bm_box(bm, (cx, 0.455 + k * 0.055, cz), (0.44, 0.03, 0.42), bevel=0.01, segs=1, uv_scale=1.0)
            bx, bz = cx + s_ * 0.22, cz + c * 0.22
            gw.bm_box(bm, (bx, 0.72 + k * 0.055, bz), (0.42 * c + 0.025 * s_, 0.26, 0.42 * s_ + 0.025 * c), bevel=0.01, segs=1, uv_scale=1.0)

    ss = pc.bm_obj("plant_brk_chair_stack", stack_seats, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(ss, pc.hexc("#3f5d78"))

    def pot(bm):
        gw.bm_lathe(bm, (-3.35, 0.97, z1 + 0.36), (0, 1, 0), [(0.0, 0.0), (0.065, 0.0), (0.075, 0.08), (0.055, 0.15), (0.0, 0.15)], segs=16)

    pt = pc.bm_obj("plant_brk_coffee_pot", pot, [m["glass"]], parent=root, smooth_angle=50)
    # Wall clock and a notice in the break room.
    def bclock(bm):
        gw.bm_cyl(bm, (-4.3, 2.0, z1 + 0.0), (-4.3, 2.0, z1 + 0.04), 0.15, segs=28)

    bc = pc.bm_obj("plant_brk_clock", bclock, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(bc, C["white"])


def build_locker_room(m, root):
    x0, x1, z0, z1 = LOCKER
    lx = x1 - 0.23                    # locker fronts face -x
    n = 15
    pw = 0.305
    zs = [z0 - 0.35 - k * pw for k in range(n)]
    player_i = 4
    fx = lx - 0.225                   # front plane

    def bodies(bm):
        for i, z in enumerate(zs):
            if i == player_i:
                # Open box: back, two sides, top, bottom, and a shelf.
                zc = z
                gw.bm_box(bm, (lx + 0.215, 1.05, zc), (0.02, 1.83, pw), uv_scale=1.0)
                for s_ in (-1, 1):
                    gw.bm_box(bm, (lx, 1.05, zc + s_ * (pw / 2 - 0.008)), (0.45, 1.83, 0.016), uv_scale=1.0)
                for y in (0.14, 1.965, 1.5):
                    gw.bm_box(bm, (lx + 0.01, y, zc), (0.43, 0.016, pw - 0.03), uv_scale=1.0)
            else:
                gw.bm_box(bm, (lx, 1.05, z), (0.45, 1.83, pw), uv_scale=1.0)
        gw.bm_box(bm, (lx, 0.05, (zs[0] + zs[-1]) / 2), (0.45, 0.1, n * pw), uv_scale=1.0)
        gw.bm_box(bm, (lx, 2.0, (zs[0] + zs[-1]) / 2), (0.45, 0.07, n * pw), uv_scale=1.0)

    b = pc.bm_obj("plant_lkr_lockers", bodies, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(b, C["locker"])

    def door_geo(bm, z):
        gw.bm_box(bm, (fx - 0.003, 1.05, z), (0.012, 1.78, pw - 0.015), uv_scale=1.0)
        for k in range(6):
            gw.bm_box(bm, (fx - 0.011, 1.75 + k * 0.025, z), (0.006, 0.008, 0.18), uv_scale=1.0)
            gw.bm_box(bm, (fx - 0.011, 0.32 + k * 0.025, z), (0.006, 0.008, 0.18), uv_scale=1.0)
        gw.bm_box(bm, (fx - 0.015, 1.05, z + 0.1), (0.02, 0.14, 0.03), uv_scale=1.0)

    def doors(bm):
        for i, z in enumerate(zs):
            if i != player_i:
                door_geo(bm, z)

    d = pc.bm_obj("plant_lkr_doors", doors, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(d, C["locker"], grime=lambda q: 0.82 + 0.18 * np.sin(q[:, 2] * 21.0) ** 2)
    # Hinge on the locker's -z edge; the door swings toward -x (into the room) about +y.
    zp = zs[player_i]
    piv = pc.marker("plant_entrance_locker", (fx, 0.0, zp - pw / 2 + 0.01), 0.0, parent=root, extras={"openDeg": -100})
    pd = pc.bm_obj("plant_entrance_locker_door", lambda bm: door_geo(bm, zp), [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(pd, C["locker"])
    lt = pc.text_object("plant_entrance_locker_tag", "1147", 0.022, m["plastic"], (fx - 0.01, 1.62, zp), (0, 0, 1), (0, 1, 0), depth=0.0005,
                        parent=root)
    pc.tint(lt, C["black"])
    for o in (pd, lt):
        mw = o.matrix_world.copy()
        o.parent = piv
        o.matrix_world = mw

    # Inside: a green steel thermos on the shelf, a 4 x 6 photo taped to the back wall.
    def thermos(bm):
        gw.bm_lathe(bm, (lx + 0.02, 1.508, zp + 0.06), (0, 1, 0),
                    [(0.0, 0.0), (0.042, 0.0), (0.045, 0.01), (0.045, 0.25), (0.036, 0.27), (0.036, 0.33), (0.0, 0.33)], segs=20)

    th = pc.bm_obj("plant_entrance_locker_thermos", thermos, [m["paint"]], parent=root, smooth_angle=40)
    pc.tint(th, pc.hexc("#2f5a3c"), grime=lambda q: 0.85 + 0.15 * np.sin(q[:, 1] * 60.0))

    def photo(bm):
        xp = lx + 0.203
        uv_quad(bm, (xp, 1.62, zp + 0.05), (xp, 1.62, zp - 0.05), (xp, 1.77, zp - 0.05), (xp, 1.77, zp + 0.05))

    ph = pc.bm_obj("plant_entrance_locker_photo", photo, [m["paper"]], parent=root, smooth_angle=None)
    pc.tint(ph, pc.hexc("#c8b9a0"))

    def bench(bm):
        bz = (zs[0] + zs[-1]) / 2
        gw.bm_box(bm, (lx - 1.3, 0.44, bz), (0.3, 0.04, 3.6), bevel=0.008, segs=1, uv_scale=1.0)
        for dz in (-1.4, 0.0, 1.4):
            gw.bm_cyl(bm, (lx - 1.3, 0.0, bz + dz), (lx - 1.3, 0.42, bz + dz), 0.03, segs=10)

    be = pc.bm_obj("plant_lkr_bench", bench, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(be, C["wood"])


# ---------------------------------------------------------------------------
REQUIRED_NODES = [
    "plant_entrance", "plant_entrance_spawn", "plant_int_walls", "plant_int_floor", "plant_int_ceiling", "plant_int_troffer_lenses", "plant_int_light_0",
    "plant_entrance_door_lot", "plant_entrance_door_floor", "plant_entrance_door_floor_l", "plant_entrance_door_floor_r",
    "plant_entrance_time_clock", "plant_entrance_time_clock_display", "plant_entrance_time_clock_slot", "plant_entrance_bulletin_board",
    "plant_entrance_flyer", "plant_entrance_safety_board", "plant_entrance_locker", "plant_entrance_locker_door", "plant_entrance_locker_thermos",
    "plant_entrance_locker_photo", "plant_entrance_break_room_door", "plant_entrance_locker_room_door",
]


# ---------------------------------------------------------------------------
# Services and wear: conduit, sprinklers, horn-strobes, a phone, corner guards, bump rail, coat hooks; decals for
# heel marks, scuffs, taped postings and a ceiling water stain
# ---------------------------------------------------------------------------
WEAR_N = (1024, 512)
WEAR_TILES = {"heel": (0, 0, 256, 256), "scuff": (256, 0, 256, 256), "post": [(512, 0, 256, 256), (768, 0, 256, 256), (0, 256, 256, 256)],
              "ceiling_stain": (256, 256, 256, 256)}


def _srgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=np.float32)


def wear_atlas_image():
    rng = np.random.default_rng(46)
    W, H = WEAR_N
    img = np.zeros((H, W, 3), dtype=np.float32)
    al = np.zeros((H, W), dtype=np.float32)

    def tile_grid(t):
        x, y, w, h = t
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        return xx, yy

    # Heel marks: short black commas and arcs.
    t = WEAR_TILES["heel"]
    xx, yy = tile_grid(t)
    a = np.zeros_like(xx)
    for j in range(34):
        cx, cy, r = rng.uniform(20, 236), rng.uniform(20, 236), rng.uniform(6, 22)
        a0 = rng.uniform(0, 6.28)
        d = np.hypot(xx - cx, yy - cy)
        ang = np.arctan2(yy - cy, xx - cx)
        span = ((ang - a0) % 6.283) < rng.uniform(0.6, 1.8)
        a = np.maximum(a, np.exp(-((d - r) / rng.uniform(0.8, 1.8)) ** 2) * span * rng.uniform(0.35, 0.8))
    img[t[1]:t[1] + t[3], t[0]:t[0] + t[2]] = _srgb("#151413")
    al[t[1]:t[1] + t[3], t[0]:t[0] + t[2]] = a
    # Wall scuffs: horizontal smears.
    t = WEAR_TILES["scuff"]
    xx, yy = tile_grid(t)
    n = np.repeat(gw.fbm((t[3], t[2] // 8), 6, 9, 3), 8, axis=1)[:, :t[2]]
    edge = np.clip(np.minimum(xx, t[2] - 1 - xx) / 60, 0, 1) * np.clip(np.minimum(yy, t[3] - 1 - yy) / 50, 0, 1)
    img[t[1]:t[1] + t[3], t[0]:t[0] + t[2]] = _srgb("#2a2826")
    al[t[1]:t[1] + t[3], t[0]:t[0] + t[2]] = edge * np.clip(n * 1.6 - 0.45, 0, 1) * 0.5
    # Taped postings: a letter sheet with a header, text lines and two strips of tape.
    for k, t in enumerate(WEAR_TILES["post"]):
        x0, y0 = t[0] + 36, t[1] + 9
        pw, ph = 184, 238
        sub = img[y0:y0 + ph, x0:x0 + pw]
        sub[:] = _srgb("#ece8dc") * (0.94 + 0.06 * gw.fbm((ph, pw), 30, 70 + k, 2))[..., None]
        al[y0:y0 + ph, x0:x0 + pw] = 1.0
        head = _srgb(["#1b1b1b", "#a8261e", "#1f3d7a"][k])
        sub[18:40, 16:pw - 16] = head
        y = 54
        while y < ph - 20:
            L = int(rng.uniform(0.45, 1.0) * (pw - 32))
            sub[y:y + 5, 16:16 + L] = _srgb("#6d6a64")
            y += int(rng.choice([11, 11, 11, 22]))
        for (tx, ang) in ((x0 + 6, 0.5), (x0 + pw - 6, -0.5)):
            yy2, xx2 = np.mgrid[t[1]:t[1] + 40, tx - 22:tx + 22].astype(np.float32)
            u = (xx2 - tx) * math.cos(ang) + (yy2 - (y0 + 4)) * math.sin(ang)
            v = -(xx2 - tx) * math.sin(ang) + (yy2 - (y0 + 4)) * math.cos(ang)
            tape = ((np.abs(u) < 18) & (np.abs(v) < 6)).astype(np.float32) * 0.55
            reg = (slice(t[1], t[1] + 40), slice(tx - 22, tx + 22))
            img[reg] = img[reg] * (1 - tape[..., None]) + _srgb("#e6dcae") * tape[..., None]
            al[reg] = np.maximum(al[reg], tape)
    # A water stain on a ceiling tile: a brown tide ring.
    t = WEAR_TILES["ceiling_stain"]
    xx, yy = tile_grid(t)
    n = gw.fbm((t[3], t[2]), 26, 5, 4)
    r = np.hypot(xx - t[2] / 2, yy - t[3] / 2) / (t[2] * 0.42) + 0.3 * (n - 0.5)
    a = np.clip((1 - r) * 3, 0, 1) * 0.18 + np.exp(-((r - 0.97) / 0.04) ** 2) * 0.45
    img[t[1]:t[1] + t[3], t[0]:t[0] + t[2]] = _srgb("#7a5a33")
    al[t[1]:t[1] + t[3], t[0]:t[0] + t[2]] = a
    return np.concatenate([img, al[..., None]], -1)[::-1].copy()


def build_services_and_wear(m, root):
    rng = np.random.default_rng(77)
    # EMT conduit high on the east corridor wall, with boxes and two drops.
    def conduit(bm):
        x = COR[1] - 0.025
        y = CEIL - 0.09
        gw.bm_cyl(bm, (x, y, HALL[3] - 0.1), (x, y, FLOOR_DOORS_Z + 0.05), 0.011, segs=8)
        z = -5.0
        while z > FLOOR_DOORS_Z + 0.5:
            gw.bm_box(bm, (x - 0.01, y, z), (0.05, 0.1, 0.1), uv_scale=1.0)
            z -= 3.0
        for (dz, y1) in ((-7.5, 2.25), (-13.0, 1.25)):
            gw.bm_cyl(bm, (x, y, dz), (x, y1 + 0.08, dz), 0.011, segs=8)
        # Straps.
        z = -4.6
        while z > FLOOR_DOORS_Z + 0.3:
            gw.bm_box(bm, (x - 0.005, y, z), (0.03, 0.03, 0.02), uv_scale=1.0)
            z -= 1.2

    cd = pc.bm_obj("plant_int_conduit", conduit, [m["steel"]], parent=root, smooth_angle=40)
    pc.tint(cd, (0.62, 0.62, 0.6))

    # Pendent sprinkler heads in the lay-in ceiling, and the riser with its control valve by the floor doors.
    def heads(bm):
        pts = [(0.0, -2.3), (0.0, -6.6), (0.0, -9.1), (0.0, -11.5), (0.0, -14.0), (-6.2, -7.4), (-2.6, -7.4), (4.8, -6.7)]
        for (x, z) in pts:
            gw.bm_cyl(bm, (x, CEIL - 0.002, z), (x, CEIL - 0.012, z), 0.035, segs=14)
            gw.bm_cyl(bm, (x, CEIL - 0.012, z), (x, CEIL - 0.05, z), 0.007, segs=6)
            gw.bm_cyl(bm, (x, CEIL - 0.05, z), (x, CEIL - 0.054, z), 0.02, segs=12)

    hd = pc.bm_obj("plant_int_sprinkler_heads", heads, [m["steel"]], parent=root, smooth_angle=None)
    pc.tint(hd, (0.85, 0.83, 0.78))

    def riser(bm):
        x, z = COR[0] + 0.09, FLOOR_DOORS_Z + 0.12
        gw.bm_cyl(bm, (x, 0.0, z), (x, CEIL, z), 0.055, segs=16)
        for y in (0.35, 1.9):
            gw.bm_cyl(bm, (x, y - 0.03, z), (x, y + 0.03, z), 0.075, segs=16)
        gw.bm_cyl(bm, (x, 1.2, z), (x + 0.16, 1.2, z), 0.04, segs=12)
        gw.bm_cyl(bm, (x + 0.16, 1.2, z), (x + 0.19, 1.2, z), 0.12, segs=20, cap=False)

    rs = pc.bm_obj("plant_int_sprinkler_riser", riser, [m["paint"]], parent=root, smooth_angle=40)
    pc.tint(rs, pc.hexc("#a32a20"))
    sg = pc.text_object("plant_int_sprinkler_sign", "SPRINKLER CONTROL VALVE", 0.035, m["plastic"], (COR[0] + 0.006, 1.75, FLOOR_DOORS_Z + 0.5),
                        (0, 0, -1), (0, 1, 0), depth=0.001, parent=root, max_width=0.4)
    pc.tint(sg, C["red"])

    # Horn-strobes: red boxes with a clear lens, FIRE on the face.
    def hs(bm):
        for (x, z, nx) in ((COR[1], -7.5, -1), (COR[0], -13.8, 1), (HALL[1], -0.8, -1)):
            gw.bm_box(bm, (x + nx * 0.035, 2.25, z), (0.07, 0.14, 0.13), bevel=0.008, segs=1, uv_scale=1.0)

    h = pc.bm_obj("plant_int_horn_strobes", hs, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(h, C["red"])

    def hs_lens(bm):
        for (x, z, nx) in ((COR[1], -7.5, -1), (COR[0], -13.8, 1), (HALL[1], -0.8, -1)):
            gw.bm_box(bm, (x + nx * 0.075, 2.29, z), (0.014, 0.035, 0.07), uv_scale=1.0)

    hl = pc.bm_obj("plant_int_horn_strobe_lenses", hs_lens, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(hl, (0.92, 0.92, 0.9))
    for k, (x, z, nx) in enumerate(((COR[1], -7.5, -1), (COR[0], -13.8, 1), (HALL[1], -0.8, -1))):
        t = pc.text_object(f"plant_int_horn_strobe_text_{k}", "FIRE", 0.028, m["plastic"], (x + nx * 0.071, 2.21, z), (0, 0, -nx), (0, 1, 0),
                           depth=0.001, parent=root)
        pc.tint(t, C["white"])

    # Wall phone on the west corridor wall, beige, handset on its hook.
    def phone(bm):
        x, z, y = COR[0], -10.9, 1.45
        gw.bm_box(bm, (x + 0.045, y, z), (0.09, 0.24, 0.19), bevel=0.012, segs=2, uv_scale=1.0)
        gw.bm_box(bm, (x + 0.105, y + 0.01, z - 0.06), (0.04, 0.21, 0.05), bevel=0.012, segs=2, uv_scale=1.0)
        for dy in (-0.09, 0.11):
            gw.bm_box(bm, (x + 0.11, y + 0.01 + dy, z - 0.06), (0.05, 0.05, 0.065), bevel=0.012, segs=2, uv_scale=1.0)
        # Coiled cord, as a sagging loop of small rings.
        for k in range(22):
            f = k / 21
            cy = y - 0.12 - 0.35 * math.sin(f * math.pi)
            cz = z - 0.06 + 0.05 * f
            gw.bm_cyl(bm, (x + 0.1, cy, cz), (x + 0.1, cy - 0.015, cz), 0.012, segs=8, cap=False)

    ph = pc.bm_obj("plant_int_wall_phone", phone, [m["plastic"]], parent=root, smooth_angle=40)
    pc.tint(ph, pc.hexc("#cdbf9c"))
    keys = []
    for r in range(4):
        for c in range(3):
            keys.append((COR[0] + 0.091, 1.5 - r * 0.03, -10.9 + 0.035 - c * 0.03))

    def keypad(bm):
        for (x, y, z) in keys:
            gw.bm_box(bm, (x, y, z), (0.006, 0.02, 0.022), uv_scale=1.0)

    kp = pc.bm_obj("plant_int_wall_phone_keys", keypad, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(kp, pc.hexc("#e8e2d0"))

    # Stainless corner guards on the two outside corners where the hall meets the corridor, and a vinyl bump rail.
    def guards(bm):
        for sx in (-1, 1):
            x = sx * COR[1]
            gw.bm_box(bm, (x + sx * 0.0, 0.75, HALL[3] - 0.02), (0.065, 1.2, 0.004), uv_scale=1.0)
            gw.bm_box(bm, (x - sx * 0.002, 0.75, HALL[3] - 0.05), (0.004, 1.2, 0.065), uv_scale=1.0)

    gd = pc.bm_obj("plant_int_corner_guards", guards, [m["steel"]], parent=root, smooth_angle=None)
    pc.tint(gd, (0.9, 0.9, 0.9))

    def rail(bm):
        hw = OPEN_W / 2 + 0.06
        for (x, nx, holes) in ((COR[0], 1, [BREAK_DOOR_Z] + [z for _, z in WEST_DOORS]), (COR[1], -1, [LOCKER_DOOR_Z] + [z for _, z in EAST_DOORS])):
            cuts = sorted([(z - hw, z + hw) for z in holes])
            za = HALL[3] - 0.25
            for (h0, h1) in sorted(cuts, key=lambda c: -c[1]):
                if za > h1:
                    gw.bm_box(bm, (x + nx * 0.015, 0.9, (za + h1) / 2), (0.03, 0.14, za - h1), bevel=0.006, segs=1, uv_scale=1.0)
                za = min(za, h0)
            if za > FLOOR_DOORS_Z + 0.3:
                gw.bm_box(bm, (x + nx * 0.015, 0.9, (za + FLOOR_DOORS_Z + 0.3) / 2), (0.03, 0.14, za - FLOOR_DOORS_Z - 0.3), bevel=0.006, segs=1, uv_scale=1.0)

    rl = pc.bm_obj("plant_int_bump_rail", rail, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(rl, pc.hexc("#5c5f58"))

    # Coat hooks on a board, east corridor wall, two work jackets and a hard hat hung on them.
    def hooks(bm):
        x = COR[1]
        gw.bm_box(bm, (x - 0.01, 1.68, -12.3), (0.02, 0.1, 1.6), uv_scale=1.0)
        for k in range(6):
            z = -11.65 - k * 0.27
            gw.bm_cyl(bm, (x - 0.02, 1.66, z), (x - 0.09, 1.7, z), 0.008, segs=6)

    hk = pc.bm_obj("plant_int_coat_hooks", hooks, [m["paint"]], parent=root, smooth_angle=40)
    pc.tint(hk, pc.hexc("#6a5a44"))

    def jackets(bm):
        x = COR[1]
        n = 18
        for (z, L) in ((-11.92, 0.72), (-12.73, 0.66)):
            # A hung jacket lofted through cross-sections: pulled in to the hook at the collar, shoulders sloping out,
            # a body that bellies away from the wall and flares a little at the hem; sleeves hang in from the shoulders.
            top = 1.68
            prof = [(0.0, 0.05, 0.02), (0.05, 0.16, 0.04), (0.13, 0.42, 0.07), (0.22, 0.44, 0.085), (0.22 + L * 0.45, 0.43, 0.09),
                    (0.14 + L, 0.47, 0.08), (0.16 + L, 0.48, 0.07)]
            rings = []
            for (d, w, dep) in prof:
                ring = []
                for k in range(n):
                    a = 2 * math.pi * k / n
                    zz = z + math.cos(a) * w / 2
                    xx = x - 0.012 - dep * (1.0 + math.sin(a)) / 2 * (1.0 - 0.25 * math.cos(a) ** 2)
                    ring.append(bm.verts.new(gw.g2b(xx, top - d, zz)))
                rings.append(ring)
            for r0, r1 in zip(rings[:-1], rings[1:]):
                for k in range(n):
                    bm.faces.new((r0[k], r0[(k + 1) % n], r1[(k + 1) % n], r1[k]))
            bm.faces.new(list(reversed(rings[-1])))
            for sgn in (-1, 1):
                sz = z + sgn * 0.2
                gw.bm_tube(bm, [(x - 0.06, top - 0.15, sz), (x - 0.075, top - 0.3, z + sgn * 0.225), (x - 0.09, top - 0.15 - L * 0.55, z + sgn * 0.19),
                                (x - 0.095, top - 0.12 - L * 0.78, z + sgn * 0.15)], 0.045, segs=10)
                gw.bm_cyl(bm, (x - 0.095, top - 0.12 - L * 0.78, z + sgn * 0.15), (x - 0.097, top - 0.17 - L * 0.78, z + sgn * 0.145), 0.038,
                          segs=10)

    jk = pc.bm_obj("plant_int_jackets", jackets, [m["paint"]], parent=root, smooth_angle=40)
    pc.tint(jk, np.array([pc.hexc("#6b4f2e"), pc.hexc("#2e3a4a")])[(np.arange(len(jk.data.vertices)) * 2 // max(len(jk.data.vertices), 1))])

    def hardhat(bm):
        x, z = COR[1] - 0.12, -13.0
        gw.bm_lathe(bm, (x, 1.6, z), (0, 1, 0), [(0.0, 0.0), (0.15, 0.0), (0.15, 0.01), (0.11, 0.02), (0.11, 0.09), (0.07, 0.14), (0.0, 0.15)], segs=18)

    hh = pc.bm_obj("plant_int_hard_hat", hardhat, [m["plastic"]], parent=root, smooth_angle=50)
    pc.tint(hh, C["yellow"])

    # Decals.
    img = gw.np_image("pi_wear_color", wear_atlas_image())
    decal = gw.pbr_material("pi_scuff_decal", color=img, roughness=0.8, alpha=True)
    V, T, UV = [], [], []
    W, Hh = WEAR_N

    def quad(corners, t):
        x, y, w, h = t
        u0, u1 = x / W, (x + w) / W
        v0, v1 = 1 - (y + h) / Hh, 1 - y / Hh
        b = len(V)
        V.extend(corners)
        UV.extend([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
        T.extend([(b, b + 1, b + 2), (b, b + 2, b + 3)])

    def on_wall(x, nx, zc, yc, w, h, t, off=0.004):
        xf = x + nx * off
        za, zb = (zc + w / 2, zc - w / 2) if nx > 0 else (zc - w / 2, zc + w / 2)
        quad([(xf, yc - h / 2, za), (xf, yc - h / 2, zb), (xf, yc + h / 2, zb), (xf, yc + h / 2, za)], t)

    def on_floor(xc, zc, sz, ang, t):
        c, s_ = math.cos(ang), math.sin(ang)
        pts = []
        for (u, v) in ((-1, 1), (1, 1), (1, -1), (-1, -1)):
            px, pz = u * sz / 2, v * sz / 2
            pts.append((xc + px * c - pz * s_, 0.003, zc + px * s_ + pz * c))
        quad(pts, t)

    # Postings taped up along the corridor and on the fridge.
    for (x, nx, zc, yc, k) in ((COR[0], 1, -10.25, 1.5, 0), (COR[1], -1, -6.6, 1.45, 1), (COR[1], -1, -8.7, 1.52, 2), (COR[0], 1, -14.0, 1.5, 1)):
        on_wall(x, nx, zc, yc, 0.3, 0.3, WEAR_TILES["post"][k])
    fz = BREAK[3] + 0.72 + 0.012
    quad([(-1.86, 1.28, fz), (-1.6, 1.28, fz), (-1.6, 1.54, fz), (-1.86, 1.54, fz)], WEAR_TILES["post"][0])
    # Scuffs low on the corridor walls and beside the door frames, heel marks down the middle of the floor.
    for j in range(22):
        x, nx = (COR[0], 1) if j % 2 else (COR[1], -1)
        zc = rng.uniform(FLOOR_DOORS_Z + 0.5, HALL[3] - 0.3)
        on_wall(x, nx, zc, rng.uniform(0.18, 0.45), rng.uniform(0.4, 0.9), rng.uniform(0.15, 0.3), WEAR_TILES["scuff"], 0.005)
    for zd in [BREAK_DOOR_Z, LOCKER_DOOR_Z] + [z for _, z in WEST_DOORS + EAST_DOORS]:
        x, nx = (COR[0], 1) if zd in [BREAK_DOOR_Z] + [z for _, z in WEST_DOORS] else (COR[1], -1)
        on_wall(x, nx, zd + OPEN_W / 2 + 0.2, 0.6, 0.25, 0.9, WEAR_TILES["scuff"], 0.005)
    for j in range(14):
        on_floor(rng.uniform(-0.6, 0.6), rng.uniform(FLOOR_DOORS_Z + 0.6, -0.6), rng.uniform(0.5, 0.9), rng.uniform(0, 6.28), WEAR_TILES["heel"])
    # The stain on one corridor ceiling tile (a 2 x 4 tile between troffers).
    cx, cz = 0.0, -11.5
    quad([(cx - 0.45, CEIL - 0.003, cz - 0.45), (cx + 0.45, CEIL - 0.003, cz - 0.45), (cx + 0.45, CEIL - 0.003, cz + 0.45), (cx - 0.45, CEIL - 0.003, cz + 0.45)],
         WEAR_TILES["ceiling_stain"])
    Va = np.array(V, dtype=np.float32)
    me = gw.mesh_from_arrays("plant_int_wear", np.stack([Va[:, 0], -Va[:, 2], Va[:, 1]], 1), np.array(T, dtype=np.int32),
                             uvs=np.array(UV, dtype=np.float32), smooth=False)
    me.materials.append(decal)
    gw.link(bpy.data.objects.new("plant_int_wear", me), root)


def write_contract(spots):
    data = {
        "glb": "assets/plant_entrance.glb",
        "units": "meters_gltf_yup",
        "frame": "plant (same as plant_lot.glb): facade outer face z = 0, employee door centered on x = 0, building toward -z",
        "requiredNodes": REQUIRED_NODES,
        "ceilingY": CEIL,
        "rooms": {"entryHall": HALL, "corridor": COR, "breakRoom": BREAK, "lockerRoom": LOCKER},
        "floorDoorsZ": FLOOR_DOORS_Z,
        "collision": {
            "out": "assets/plant_entrance_collision.json",
            "bounds": {"x": [-8.6, 8.6], "z": [-16.6, 0.6]},
            "cell": 0.08,
            "skipNodes": ["plant_int_floor", "plant_int_ceiling", "plant_int_troffer_lenses", "plant_int_troffer_frames", "plant_entrance_floor_mat", "plant_int_wear",
                          "plant_entrance_threshold_tape", "plant_entrance_threshold_tape_b", "plant_int_cove_base"],
            "boxes": [
                {"name": "col_floor_doors_closed", "center": [0.0, 1.1, FLOOR_DOORS_Z - 0.1], "half": [0.92, 1.1, 0.03], "dynamic": "plant_entrance_door_floor_l"},
            ],
            "footprints": ["plant_int_walls", "plant_entrance_time_clock", "plant_brk_tables", "plant_lkr_bench", "plant_brk_chair_stack",
                           "plant_brk_fan", "plant_int_sprinkler_riser"],
        },
        "lights": {"troffers": [[x, CEIL - 0.05, z] for x, z, _ in spots]},
        "doors": DOORS,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(data, f, indent=1)
        f.write("\n")


def main():
    gw.reset_scene()
    m = build_materials()
    root = gw.empty("plant_entrance")
    build_walls(m, root)
    build_floor_ceiling(m, root)
    spots = build_lights(m, root)
    build_time_clock(m, root)
    build_bulletin(m, root)
    build_hall_details(m, root)
    build_corridor(m, root)
    build_break_room(m, root)
    build_locker_room(m, root)
    build_services_and_wear(m, root)
    # Interaction nodes need real positions: the story aims prompts and its clock face at them (PR01, PR06).
    pc.center_origins(["plant_entrance_time_clock", "plant_entrance_time_clock_display", "plant_entrance_flyer",
                       "plant_entrance_bulletin_board", "plant_entrance_locker_thermos", "plant_entrance_locker_photo"])
    missing = [n for n in REQUIRED_NODES if n not in bpy.data.objects]
    assert not missing, f"missing nodes: {missing}"
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
    print(f"[interior] total triangles {tris}")
    if os.environ.get("EPIPHANY_NO_EXPORT") != "1":
        write_contract(spots)
        gw.export_glb(OUT_GLB)


if __name__ == "__main__":
    main()
