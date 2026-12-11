#!/usr/bin/env python3
"""
Epiphany prologue: inside Halvorsen Stamping (Blender 5.2): the entry hall, the corridor to the press floor with
the break room and the women's locker room off it, and the locker corridor east to the men's locker room, where
Roger's locker is. The walk from the lot door to his locker is about 33 m (24 s at the walker's 1.4 m/s); the way
back passes the time clock on the main corridor just before the floor doors.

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
from mathutils import Matrix, Vector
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
LOCKER = (1.0, 8.0, -4.2, -9.0)            # women's locker room (its door stays shut)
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
EAST_DOORS = [("MAINTENANCE", -14.75)]
# The locker corridor: a cased opening off the main corridor's east wall, then 18 m east to the men's locker room.
# SIDE holds its clear faces (x0, x1, south z, north z); SIDE_DOORS (label, x, +1 south wall / -1 north wall).
SIDE = (1.0, 18.8, -10.6, -12.4)
SIDE_Z, SIDE_OPEN_H = -11.5, 2.25
SIDE_DOORS = [("ELECTRICAL", 4.5, -1), ("TRAINING", 10.0, 1), ("JANITOR", 12.8, -1), ("STORAGE", 15.4, 1)]
EXT_X = 6.5                                  # extinguisher on the corridor's south wall
# Men's locker room (clear faces). The old room off the main corridor (LOCKER) is the women's, its door shut.
LKR = (19.0, 29.0, -7.8, -16.8)
SHOWER_DOOR_Z = -9.6
LK_W, LK_D, LK_H, LK_BASE = 0.3048, 0.4572, 1.8288, 0.1524    # 12 x 18 x 72 in lockers on a 6 in base
ROW_X0, ROW_N, AISLE = 21.0, 18, 2.0
SHELF_Y = 1.58
R1_ZF = LKR[2] - LK_D - 0.01                 # front of the bank on the south wall (faces -z)
I1_ZF = R1_ZF - AISLE                        # island 1, south face (faces +z); its north face is 2 * LK_D behind
I2_ZF = I1_ZF - 2 * LK_D - AISLE             # island 2, south face: Roger's aisle is between the islands
LOCKER_BANKS = [("r1", R1_ZF, -1), ("i1s", I1_ZF, 1), ("i1n", I1_ZF - 2 * LK_D, -1), ("i2s", I2_ZF, 1), ("i2n", I2_ZF - 2 * LK_D, -1)]
BANK_NUMBERS = {"r1": 1101, "i1s": 1122, "i1n": 1161, "i2s": 1140, "i2n": 1182}
ROGER_LOCKER, ROGER_LABEL = ("i2s", 7), "ROGER"     # locker 1147
AISLE_Z = ((R1_ZF + I1_ZF) / 2, (I1_ZF - 2 * LK_D + I2_ZF) / 2)
BENCHES = [(ROW_X0 + 0.3, ROW_X0 + ROW_N * LK_W - 0.3, z) for z in AISLE_Z]
CHANGE = (27.4, -15.2, 28.2)                 # changing corner: side panel x, front panel z, front panel's east end
CHANGE_SPOT = (28.15, 0.0, -15.95)
CORK_Z = -14.6
# Coworkers at the east end of Roger's aisle: (x, z, pose), all facing the cluster's center.
CLUSTER_CENTER = (25.6, AISLE_Z[1])
COWORKERS = [(25.0, AISLE_Z[1], "sit_bench"), (26.85, AISLE_Z[1] - 0.05, "stand"), (25.7, AISLE_Z[1] + 0.63, "stand_lean"),
             (25.95, AISLE_Z[1] - 0.57, "stand")]
LISTEN_SPOT = (23.5, 0.0, -11.6)            # in Roger's aisle between the bench and island 1, 1.6 m from the bench end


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
        east_holes += [(wz0 - SIDE[2], wz0 - SIDE[3], SIDE_OPEN_H)]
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
        # Locker corridor walls with their doors, then the men's locker room around its door and the showers door.
        sx0, sx1 = COR[1] + 0.2, LKR[0] - 0.2
        for zc, side in ((SIDE[2] + 0.1, 1), (SIDE[3] - 0.1, -1)):
            wall(bm, (sx0, zc), (sx1, zc), holes=[(x - sx0 - hw, x - sx0 + hw, OPEN_H) for _, x, s in SIDE_DOORS if s == side])
        lx0, lx1, lz0, lz1 = LKR
        wall(bm, (lx0 - 0.1, lz0 + 0.2), (lx0 - 0.1, lz1 - 0.2), holes=[(lz0 + 0.2 - SIDE_Z - hw, lz0 + 0.2 - SIDE_Z + hw, OPEN_H)])
        wall(bm, (lx1 + 0.1, lz0 + 0.2), (lx1 + 0.1, lz1 - 0.2), holes=[(lz0 + 0.2 - SHOWER_DOOR_Z - hw, lz0 + 0.2 - SHOWER_DOOR_Z + hw, OPEN_H)])
        wall(bm, (lx0, lz0 + 0.1), (lx1, lz0 + 0.1))
        wall(bm, (lx0, lz1 - 0.1), (lx1, lz1 - 0.1))

    w = pc.bm_obj("plant_int_walls", walls, [m["cmu"]], parent=root, smooth_angle=None)
    pc.tint(w, wall_paint(pc.world_verts(w)))

    def base(bm):
        # 4 in black rubber cove base along every corridor face.
        gw.bm_box(bm, (COR[0] + 0.003, 0.05, (COR[2] + COR[3]) / 2), (0.006, 0.1, COR[2] - COR[3]), uv_scale=1.0)
        # East side: stopped at the jambs of the locker corridor's opening.
        for (za, zb) in ((COR[2], SIDE[2] + 0.05), (SIDE[3] - 0.05, COR[3])):
            gw.bm_box(bm, (COR[1] - 0.003, 0.05, (za + zb) / 2), (0.006, 0.1, za - zb), uv_scale=1.0)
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
    rects = [HALL, COR, BREAK, LOCKER, SIDE, (SIDE[1], LKR[0], SIDE_Z + OPEN_W / 2, SIDE_Z - OPEN_W / 2), LKR]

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
        x, z = q[:, 0], q[:, 2]
        lane = np.exp(-(x ** 2) / 0.35) * (x < 1.2)
        # Down the locker corridor, and in the locker room from the door into Roger's aisle.
        lane += np.exp(-((z - SIDE_Z) ** 2) / 0.35) * (x > 0.8) * (x < LKR[0] + 1.2)
        lane += np.exp(-((z - (SIDE_Z - 0.2)) ** 2) / 0.3) * (x > LKR[0]) * (x < 24.0)
        lane = np.clip(lane, 0, 1)
        door = np.exp(-((z - 0.0) ** 2) / 2.0) + np.exp(-((z - FLOOR_DOORS_Z) ** 2) / 2.0) * (x < 1.2)
        door += np.exp(-((x - LKR[0]) ** 2 + (z - SIDE_Z) ** 2) / 1.5)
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
    for (x, z) in ((-5.6, -5.6), (-3.0, -5.6), (-5.6, -9.2), (-3.0, -9.2)):
        spots.append((x, z, "x"))
    # The locker corridor (a fixture every 4.9 m), then three across the locker room over each aisle and by the
    # coverall wall.
    for x in (2.9, 7.8, 12.7, 17.6):
        spots.append((x, SIDE_Z, "x"))
    for z in AISLE_Z + (-15.45,):
        for x in (21.9, 25.0, 28.0):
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


# The time clock was drawn on the entry hall's west wall (face x = HALL[0], centered at z = -2.2). It now hangs on
# the main corridor's east wall just past the locker corridor, where the walk from the lockers to the floor passes it.
CLOCK_Z = -13.15


def move_time_clock(objs):
    """Turn the time clock group 180 degrees about y and set it on the corridor's east wall face at z = CLOCK_Z."""
    tx, tz = HALL[0] + COR[1], -2.2 + CLOCK_Z          # glTF: x -> tx - x, z -> tz - z
    M = Matrix.Translation(gw.g2b(tx, 0.0, tz)) @ Matrix.Rotation(math.pi, 4, "Z")
    for o in objs:
        o.matrix_world = M @ o.matrix_world
    bpy.context.view_layer.update()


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
        "NOTICE": ["EFFECTIVE MONDAY OCT 20", "LINE 4 BREAKS MOVE TO", "9:00 / 11:30 / 2:00"],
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
    # Break room door propped open into the room; the others closed (the women's locker room too).
    door_leaf(m, "plant_entrance_break_room_door", (COR[0] - 0.1, 0.0, BREAK_DOOR_Z + DOOR_W / 2), DOOR_W, DOOR_H, 80.0, 90.0, root,
              lite=(0.62, 0.78, 1.1, 1.74))
    door_leaf(m, "plant_entrance_locker_room_door", (COR[1] + 0.1, 0.0, LOCKER_DOOR_Z - DOOR_W / 2), DOOR_W, DOOR_H, 0.0, -90.0, root)
    for label, z in WEST_DOORS:
        door_leaf(m, "plant_entrance_door_" + label.lower().replace(" ", "_"), (COR[0] - 0.1, 0.0, z + DOOR_W / 2), DOOR_W, DOOR_H, 0.0, 90.0, root)
    for label, z in EAST_DOORS:
        door_leaf(m, "plant_entrance_door_" + label.lower().replace(" ", "_"), (COR[1] + 0.1, 0.0, z - DOOR_W / 2), DOOR_W, DOOR_H, 0.0, -90.0, root)
    # Door signs on the latch side at 1.5 m.
    for label, z in [("BREAK ROOM", BREAK_DOOR_Z)] + WEST_DOORS:
        sign_plate(m, "plant_entrance_sign_" + label.lower().replace(" ", "_"), (COR[0] + 0.003, 1.55, z - hw - 0.25), (1, 0), 0.3, 0.1, C["blue"], [label],
                   C["white"], root, sizes=[0.034])
    for label, z in EAST_DOORS:
        sign_plate(m, "plant_entrance_sign_" + label.lower().replace(" ", "_"), (COR[1] - 0.003, 1.55, z + hw + 0.25), (-1, 0), 0.3, 0.1, C["blue"], [label],
                   C["white"], root, sizes=[0.034])
    sign_plate(m, "plant_entrance_sign_locker_room", (COR[1] - 0.003, 1.55, LOCKER_DOOR_Z + hw + 0.25), (-1, 0), 0.3, 0.12, C["blue"],
               ["WOMEN'S", "LOCKER ROOM"], C["white"], root, sizes=[0.03, 0.03])
    pc.marker("plant_entrance_spawn", (0.25, 0.0, -0.75), 0.0, parent=root)
    pc.marker("plant_entrance_door_floor", (0.0, 1.1, FLOOR_DOORS_Z + 0.3), 0.0, parent=root, extras={"radius": 1.2})
    # Double doors to the floor, vision lites, closed; PUSH plates on the corridor side.
    zf = FLOOR_DOORS_Z - 0.1
    door_leaf(m, "plant_entrance_door_floor_l", (-0.915, 0.0, zf), 0.905, DOOR_H + 0.05, 0.0, 0.0, root, lite=(0.3, 0.6, 1.15, 1.85), color=C["frame"])
    door_leaf(m, "plant_entrance_door_floor_r", (0.915, 0.0, zf), 0.905, DOOR_H + 0.05, 0.0, 180.0, root, lite=(0.3, 0.6, 1.15, 1.85), color=C["frame"],
              swing=-90.0)
    sign_plate(m, "plant_entrance_floor_sign", (0.0, 2.42, zf + 0.105), (0, 1), 1.6, 0.26, C["yellow"],
               ["CAUTION", "HEARING AND EYE PROTECTION REQUIRED BEYOND THIS POINT"], C["black"], root, sizes=[0.075, 0.04])
    sign_plate(m, "plant_entrance_floor_sign_area", (-1.4 + 0.0, 1.55, zf + 0.105), (0, 1), 0.36, 0.16, C["white"], ["PRESS LINE 4", "STAMPING"],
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
# Break room; the locker corridor and the men's locker room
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


def fquad(bm, x0, x1, y0, y1, z, f):
    """A quad in the plane z facing +z (f = 1) or -z (f = -1)."""
    if f > 0:
        return pc.bm_quad(bm, (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z))
    return pc.bm_quad(bm, (x1, y0, z), (x0, y0, z), (x0, y1, z), (x1, y1, z))


def facing_poly(bm, pts, normal):
    f = bm.faces.new([bm.verts.new(gw.g2b(*p)) for p in pts])
    f.normal_update()
    if f.normal.dot(Vector(gw.g2b(*normal))) < 0:
        f.normal_flip()
    return f


def yaw_to(src, dst):
    """FP yaw (degrees) for a marker at src facing dst: yaw 0 faces -z, +90 faces -x."""
    return math.degrees(math.atan2(-(dst[0] - src[0]), -(dst[1] - src[1])))


def locker_x(k):
    return ROW_X0 + (k + 0.5) * LK_W


def extinguisher(bm, x, z, nx, nz):
    """A 10 lb ABC extinguisher on its wall hook, the wall facing (nx, nz)."""
    cx, cz = x + nx * 0.1, z + nz * 0.1
    gw.bm_lathe(bm, (cx, 0.95, cz), (0, 1, 0), [(0.0, 0.0), (0.075, 0.0), (0.078, 0.02), (0.078, 0.38), (0.06, 0.43), (0.0, 0.44)], segs=16)
    gw.bm_cyl(bm, (cx, 1.39, cz), (cx, 1.45, cz), 0.018, segs=8)
    gw.bm_box(bm, (x + nx * 0.02, 1.2, z + nz * 0.02), (abs(nz) * 0.06 + abs(nx) * 0.04, 0.12, abs(nx) * 0.06 + abs(nz) * 0.04), uv_scale=1.0)


def build_locker_corridor(m, root):
    """The corridor from the main corridor to the men's locker room: closed doors with signs, an extinguisher, cove
    base and bump rail, and the cased opening off the main corridor."""
    x0, x1, zs, zn = SIDE              # zs: south wall's clear face (the corridor lies toward -z), zn: north wall's
    hw = OPEN_W / 2
    for label, x, wall_side in SIDE_DOORS:
        zw = zs + 0.1 if wall_side > 0 else zn - 0.1
        door_leaf(m, "plant_entrance_door_" + label.lower().replace(" ", "_"), (x - DOOR_W / 2, 0.0, zw), DOOR_W, DOOR_H, 0.0, 0.0, root)
        face_z, nz = (zs, -1) if wall_side > 0 else (zn, 1)
        sign_plate(m, "plant_entrance_sign_" + label.lower().replace(" ", "_"), (x + hw + 0.25, 1.55, face_z + nz * 0.003), (0, nz), 0.3, 0.1,
                   C["blue"], [label], C["white"], root, sizes=[0.034])
    # The way there: a sign on the header of the opening, one over the locker room door.
    sign_plate(m, "plant_entrance_sign_lockers_way", (COR[1] - 0.003, 2.42, SIDE_Z), (-1, 0), 0.9, 0.15, C["blue"],
               ["MEN'S LOCKER ROOM", "TRAINING ROOM"], C["white"], root, sizes=[0.042, 0.034])
    sign_plate(m, "plant_entrance_sign_men_lockers", (LKR[0] - 0.203, 2.42, SIDE_Z), (-1, 0), 0.62, 0.11, C["blue"], ["MEN'S LOCKER ROOM"], C["white"],
               root, sizes=[0.042])
    # Door into the locker room, held open into the room.
    door_leaf(m, "plant_entrance_men_locker_door", (LKR[0] - 0.1, 0.0, SIDE_Z + DOOR_W / 2), DOOR_W, DOOR_H, -90.0, 90.0, root)

    def frames(bm):
        frame(bm, (COR[1] + 0.1, SIDE_Z), (0, 1), width=zs - zn, height=SIDE_OPEN_H)
        for _, x, wall_side in SIDE_DOORS:
            frame(bm, (x, zs + 0.1 if wall_side > 0 else zn - 0.1), (1, 0))
        frame(bm, (LKR[0] - 0.1, SIDE_Z), (0, 1))
        frame(bm, (LKR[1] + 0.1, SHOWER_DOOR_Z), (0, 1))

    f = pc.bm_obj("plant_lkr_door_frames", frames, [m["paint"]], parent=root, smooth_angle=30)
    pc.tint(f, C["frame"])

    def base(bm):
        # Black rubber cove base: both corridor walls cut at the doors, and around the locker room.
        for (z, nz, side) in ((zs, -1, 1), (zn, 1, -1)):
            cuts = sorted([(x - hw - 0.06, x + hw + 0.06) for _, x, s in SIDE_DOORS if s == side])
            xa = x0 + 0.2
            for (c0, c1) in cuts + [(x1, x1)]:
                if c0 > xa:
                    gw.bm_box(bm, ((xa + c0) / 2, 0.05, z + nz * 0.003), (c0 - xa, 0.1, 0.006), uv_scale=1.0)
                xa = c1
        lx0, lx1, lz0, lz1 = LKR
        for (x, nx, zh) in ((lx0, 1, SIDE_Z), (lx1, -1, SHOWER_DOOR_Z)):
            for (za, zb) in ((lz0, zh + hw + 0.06), (zh - hw - 0.06, lz1)):
                gw.bm_box(bm, (x + nx * 0.003, 0.05, (za + zb) / 2), (0.006, 0.1, za - zb), uv_scale=1.0)
        for (z, nz) in ((lz0, -1), (lz1, 1)):
            gw.bm_box(bm, ((lx0 + lx1) / 2, 0.05, z + nz * 0.003), (lx1 - lx0, 0.1, 0.006), uv_scale=1.0)

    b = pc.bm_obj("plant_lkr_cove_base", base, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(b, C["rubber"])

    def rail(bm):
        for (z, nz, side) in ((zs, -1, 1), (zn, 1, -1)):
            cuts = [(x - hw - 0.06, x + hw + 0.06) for _, x, s in SIDE_DOORS if s == side]
            if side > 0:
                cuts.append((EXT_X - 0.2, EXT_X + 0.2))
            xa = x0 + 0.25
            for (c0, c1) in sorted(cuts) + [(x1 - 0.05, x1)]:
                if c0 > xa:
                    gw.bm_box(bm, ((xa + c0) / 2, 0.9, z + nz * 0.015), (c0 - xa, 0.14, 0.03), bevel=0.006, segs=1, uv_scale=1.0)
                xa = c1

    rl = pc.bm_obj("plant_lkr_corridor_rail", rail, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(rl, pc.hexc("#5c5f58"))

    def extinguishers(bm):
        extinguisher(bm, EXT_X, zs, 0, -1)
        extinguisher(bm, LKR[0], -8.7, 1, 0)

    ex = pc.bm_obj("plant_lkr_extinguishers", extinguishers, [m["paint"]], parent=root, smooth_angle=40)
    pc.tint(ex, pc.hexc("#c0281f"))
    for (name, pos, normal) in (("plant_lkr_extinguisher_sign", (EXT_X, 1.75, zs - 0.003), (0, -1)),
                                ("plant_lkr_extinguisher_sign_room", (LKR[0] + 0.003, 1.75, -8.7), (1, 0))):
        sign_plate(m, name, pos, normal, 0.2, 0.2, C["red"], ["FIRE", "EXTINGUISHER"], C["white"], root, sizes=[0.03, 0.022])


def garments(bm, items, zw, y_top, sw=1.0):
    """Work clothes hung on wall pegs facing +z at zw: continuous one-piece draped coveralls (connected yoke,
    collar, chest pockets, placket, cinched waist, bifurcated trouser legs, smoothly blended sleeves) and shop
    jackets. items: [(x, kind, length)]; sw narrows them (e.g. inside a locker)."""
    n_torso = 28
    n_leg = n_torso // 2 + 1  # 15 verts per bifurcated leg ring (shares front/back crotch seams)
    n_sleeve = 16

    def _torso_pt(x, a, d, hw, zf, zb, pinch, fold_amp, ph, sway):
        ca, sa = math.cos(a), math.sin(a)
        # Front (+z) billows softly with natural gravity pleats; back (-z) rests flatter against the wall.
        front_w = max(0.0, sa)
        back_w = max(0.0, -sa)
        pleat = fold_amp * (0.65 * math.sin(3.0 * a + ph) + 0.35 * math.cos(5.0 * a - ph * 0.7)) * (0.25 + 0.75 * front_w)
        xx = x + sway * (d / 1.4) + ca * (hw + pleat * 0.45)
        z_mid = zw + 0.5 * (zf + zb)
        z_half = 0.5 * (zf - zb)
        # Flatten the back slightly against the cinderblock wall while keeping the front rounded.
        zz = z_mid + sa * z_half * (1.0 - 0.16 * ca * ca) + pleat * (0.9 * front_w - 0.25 * back_w)
        # Pinch front/back center inward toward z_mid as we approach the coverall crotch saddle.
        if pinch > 0.0:
            mid_w = math.exp(-((ca / 0.24) ** 2))
            zz = zz + (z_mid - zz) * (pinch * mid_w)
        zz = max(zz, zw + 0.011)
        return (xx, y_top - d, zz)

    def _add_ring_loft(rings, cap_top=False, cap_bot=False):
        n = len(rings[0])
        for r0, r1 in zip(rings[:-1], rings[1:]):
            for k in range(n):
                k1 = (k + 1) % n
                try:
                    bm.faces.new((r0[k], r0[k1], r1[k1], r1[k]))
                except ValueError:
                    pass
        if cap_top:
            try:
                bm.faces.new(list(reversed(rings[0])))
            except ValueError:
                pass
        if cap_bot:
            try:
                bm.faces.new(rings[-1])
            except ValueError:
                pass

    for idx, (x, kind, L) in enumerate(items):
        ph = 0.73 * idx + 0.4
        sway = 0.008 * math.sin(1.9 * idx + 0.5) * sw
        is_cov = kind == "coverall"
        body_l = 0.68 if is_cov else L

        # Continuous vertical cross-sections from hook hang-point through yoke, chest, waist, and hips.
        if is_cov:
            prof = [
                (0.000, 0.048 * sw, 0.072, 0.032, 0.00, 0.001),
                (0.035, 0.105 * sw, 0.088, 0.022, 0.00, 0.003),
                (0.080, 0.185 * sw, 0.100, 0.018, 0.00, 0.006),
                (0.145, 0.222 * sw, 0.108, 0.016, 0.00, 0.009),
                (0.240, 0.214 * sw, 0.114, 0.015, 0.00, 0.012),
                (0.360, 0.204 * sw, 0.110, 0.015, 0.00, 0.014),
                (0.490, 0.194 * sw, 0.102, 0.015, 0.00, 0.013),
                (0.600, 0.184 * sw, 0.095, 0.016, 0.04, 0.010),  # cinched coverall waistband
                (0.650, 0.192 * sw, 0.100, 0.016, 0.08, 0.011),
                (0.730, 0.208 * sw, 0.106, 0.016, 0.24, 0.013),  # hips
                (0.805, 0.212 * sw, 0.105, 0.017, 0.56, 0.013),
                (0.865, 0.208 * sw, 0.102, 0.018, 0.94, 0.010),  # crotch bifurcation saddle
            ]
        else:
            prof = [
                (0.000, 0.048 * sw, 0.072, 0.032, 0.00, 0.001),
                (0.035, 0.105 * sw, 0.088, 0.022, 0.00, 0.003),
                (0.085, 0.188 * sw, 0.100, 0.018, 0.00, 0.006),
                (0.155, 0.224 * sw, 0.110, 0.016, 0.00, 0.009),
                (0.155 + body_l * 0.25, 0.218 * sw, 0.114, 0.015, 0.00, 0.013),
                (0.155 + body_l * 0.58, 0.215 * sw, 0.110, 0.015, 0.00, 0.015),
                (0.155 + body_l * 0.92, 0.220 * sw, 0.106, 0.016, 0.00, 0.014),
                (0.155 + body_l, 0.222 * sw, 0.102, 0.018, 0.00, 0.011),
                (0.155 + body_l - 0.025, 0.206 * sw, 0.086, 0.028, 0.00, 0.005),  # tucked-in lower hem
            ]

        rings = []
        for (d, hw, zf, zb, pinch, fold_amp) in prof:
            ring = []
            for k in range(n_torso):
                a = 2.0 * math.pi * k / n_torso
                ring.append(bm.verts.new(gw.g2b(*_torso_pt(x, a, d, hw, zf, zb, pinch, fold_amp, ph, sway))))
            rings.append(ring)
        _add_ring_loft(rings, cap_top=True, cap_bot=(not is_cov))

        # Seamless topological leg bifurcation for one-piece coveralls: split the 28-vert crotch ring
        # into two closed 15-vert trouser legs sharing the pinched front (k=7) and back (k=21) seams.
        if is_cov:
            crotch_r = rings[-1]
            q = n_torso // 4  # 7 (front center)
            q3 = 3 * q        # 21 (back center)
            right_start = [crotch_r[k % n_torso] for k in range(q3, n_torso + q + 1)]
            left_start = [crotch_r[k] for k in range(q, q3 + 1)]
            leg_len = max(0.68, L)
            d0 = prof[-1][0]
            # Leg sections from crotch down to ankle cuff + tucked-in hem.
            leg_steps = [
                (0.045, 0.103, 0.095, 0.044, 0.009),
                (0.160, 0.106, 0.092, 0.044, 0.011),
                (0.320, 0.109, 0.089, 0.043, 0.013),
                (0.500, 0.111, 0.087, 0.042, 0.014),
                (0.660, 0.112, 0.085, 0.040, 0.012),
                (leg_len, 0.114, 0.082, 0.038, 0.010),
                (leg_len - 0.022, 0.114, 0.072, 0.028, 0.004),  # tucked-in ankle cuff
            ]
            for sgn, start_ring in ((1.0, right_start), (-1.0, left_start)):
                leg_rings = [start_ring]
                # Order angles so k=0 aligns with back-center (or front-center) matching start_ring's loop order.
                a_start = -0.5 * math.pi if sgn > 0 else 0.5 * math.pi
                for (dl, cx_off, rx, rz, fold_amp) in leg_steps:
                    d = d0 + dl
                    cx = x + sway * (d / 1.4) + sgn * cx_off * sw
                    cz = zw + 0.058 + 0.006 * math.sin(dl * 3.0 + ph)
                    lring = []
                    for k in range(n_leg):
                        a = a_start + 2.0 * math.pi * k / n_leg
                        ca, sa = math.cos(a), math.sin(a)
                        pleat = fold_amp * (0.65 * math.sin(3.0 * a + ph * sgn) + 0.35 * math.cos(4.0 * a + ph))
                        lx = cx + ca * (rx * sw + pleat * 0.5)
                        lz = max(cz + sa * rz + pleat * 0.7 * max(0.0, sa), zw + 0.012)
                        lring.append(bm.verts.new(gw.g2b(lx, y_top - d, lz)))
                    leg_rings.append(lring)
                _add_ring_loft(leg_rings, cap_top=False, cap_bot=True)

        # Smoothly blended draped sleeves: root tucks cleanly inside the rounded shoulder yoke (zero detached
        # cylinder top), droops downward with realistic gravity curve, soft fabric folds, and tucked-in wrist cuff.
        sl_len = 0.58 if is_cov else min(0.58, body_l * 0.84)
        sl_prof = [
            # (t, x_off, d_off, z_off, rx, rz, fold_amp)
            (0.00, 0.135, 0.105, 0.056, 0.036, 0.030, 0.000),  # nestled inside shoulder yoke
            (0.08, 0.188, 0.132, 0.060, 0.054, 0.044, 0.002),  # smooth shoulder cap tangent
            (0.20, 0.222, 0.195, 0.064, 0.056, 0.046, 0.004),  # upper arm
            (0.38, 0.232, 0.155 + sl_len * 0.36, 0.068, 0.052, 0.044, 0.006),  # mid arm
            (0.58, 0.224, 0.155 + sl_len * 0.58, 0.074, 0.049, 0.042, 0.007),  # soft elbow drape
            (0.78, 0.206, 0.155 + sl_len * 0.80, 0.076, 0.045, 0.038, 0.006),  # forearm
            (0.95, 0.188, 0.155 + sl_len * 0.96, 0.075, 0.041, 0.034, 0.004),  # wrist cuff
            (1.00, 0.184, 0.155 + sl_len, 0.074, 0.040, 0.033, 0.003),
            (0.97, 0.184, 0.155 + sl_len - 0.020, 0.074, 0.031, 0.024, 0.001),  # tucked-in cuff opening
        ]
        for sgn in (-1.0, 1.0):
            s_rings = []
            for (t, xo, do, zo, rx, rz, fold_amp) in sl_prof:
                cx = x + sway * (do / 1.4) + sgn * xo * sw
                cy = y_top - do
                cz = zw + zo
                sring = []
                for k in range(n_sleeve):
                    a = 2.0 * math.pi * k / n_sleeve
                    ca, sa = math.cos(a), math.sin(a)
                    pleat = fold_amp * math.sin(3.0 * a + ph + sgn)
                    sx = cx + ca * (rx * sw + pleat * 0.5)
                    sz = max(cz + sa * (rz + pleat * 0.6), zw + 0.013)
                    sring.append(bm.verts.new(gw.g2b(sx, cy, sz)))
                s_rings.append(sring)
            _add_ring_loft(s_rings, cap_top=True, cap_bot=True)

        # Turned-down work-shirt collar hugging the neck around the hook, with folded collar points in front.
        col_steps = 12
        col_top, col_bot = [], []
        for k in range(col_steps + 1):
            # Sweep from front-left collar point around the back of the neck to front-right collar point.
            u = k / col_steps
            ang = 0.62 * math.pi + u * (1.76 * math.pi)
            ca, sa = math.cos(ang), math.sin(ang)
            front_dip = 0.042 * max(0.0, sa) ** 1.4
            rx_t, rx_b = 0.088 * sw, 0.128 * sw
            zf_t, zb_t = 0.086, 0.026
            zf_b, zb_b = 0.106, 0.020
            zmt, zht = zw + 0.5 * (zf_t + zb_t), 0.5 * (zf_t - zb_t)
            zmb, zhb = zw + 0.5 * (zf_b + zb_b), 0.5 * (zf_b - zb_b)
            col_top.append(bm.verts.new(gw.g2b(x + ca * rx_t, y_top - 0.012 - front_dip * 0.35, max(zmt + sa * zht, zw + 0.018))))
            col_bot.append(bm.verts.new(gw.g2b(x + ca * rx_b, y_top - 0.068 - front_dip, max(zmb + sa * zhb + 0.008 * max(0.0, sa), zw + 0.015))))
        for k in range(col_steps):
            try:
                bm.faces.new((col_top[k], col_top[k + 1], col_bot[k + 1], col_bot[k]))
            except ValueError:
                pass

        # Front center zipper placket and chest flap pockets (real work-coverall silhouette in closeup).
        placket_end = 0.80 if is_cov else (0.14 + body_l * 0.96)
        pl_w = 0.015 * sw
        pl_pts = [0.065, 0.15, 0.28, 0.42, 0.56, 0.68, placket_end]
        pl_l, pl_r = [], []
        for d in pl_pts:
            if d > placket_end + 1e-4:
                continue
            cx = x + sway * (d / 1.4)
            zf_approx = 0.114 if d < 0.40 else (0.104 if d < 0.62 else 0.108)
            z_pl = zw + zf_approx + 0.006
            pl_l.append(bm.verts.new(gw.g2b(cx - pl_w, y_top - d, z_pl)))
            pl_r.append(bm.verts.new(gw.g2b(cx + pl_w, y_top - d, z_pl)))
        for k in range(len(pl_l) - 1):
            try:
                bm.faces.new((pl_l[k], pl_r[k], pl_r[k + 1], pl_l[k + 1]))
            except ValueError:
                pass

        # Two chest patch pockets with top flaps on the front of the torso.
        for sgn in (-1.0, 1.0):
            px = x + sway * 0.22 + sgn * 0.095 * sw
            pz = zw + 0.114
            pw, ph_p = 0.092 * sw, 0.105
            gw.bm_box(bm, (px, y_top - 0.295, pz), (pw, ph_p, 0.009), bevel=0.002, segs=1, uv_scale=1.0)
            gw.bm_box(bm, (px, y_top - 0.242, pz + 0.003), (pw + 0.004 * sw, 0.026, 0.008), bevel=0.002, segs=1, uv_scale=1.0)

        # Cinched coverall waistband belt band around the front and sides.
        if is_cov:
            wb_t, wb_b = [], []
            for k in range(15):
                ang = -0.15 * math.pi + (k / 14.0) * 1.30 * math.pi
                ca, sa = math.cos(ang), math.sin(ang)
                cx = x + sway * (0.625 / 1.4) + ca * 0.194 * sw
                cz = zw + 0.056 + sa * 0.049 + 0.005 * max(0.0, sa)
                wb_t.append(bm.verts.new(gw.g2b(cx, y_top - 0.595, cz)))
                wb_b.append(bm.verts.new(gw.g2b(cx, y_top - 0.645, cz)))
            for k in range(14):
                try:
                    bm.faces.new((wb_t[k], wb_t[k + 1], wb_b[k + 1], wb_b[k]))
                except ValueError:
                    pass


def build_locker_room(m, root):
    """The men's locker room at the end of the locker corridor: five banks of 12 x 18 x 72 in single-tier lockers
    (one along the south wall, two back-to-back islands) with sloped tops, louvers, lift handles, number plates and
    padlocks; pedestal benches down each aisle; the coverall wall with hooks and a hard hat shelf; a changing corner
    with steel partitions, a bench and hooks; the showers door; and Roger's locker, 1147, with his name on label tape."""
    x0, x1, z0, z1 = LKR
    rng = np.random.default_rng(1147)
    xe = ROW_X0 + ROW_N * LK_W
    rbank, rk = ROGER_LOCKER
    rx = locker_x(rk)
    rzf, rf = next((zf, f) for name, zf, f in LOCKER_BANKS if name == rbank)
    assert rf > 0, "Roger's locker faces +z (his clothes hang against the compartment's back)"

    def bodies(bm):
        for name, zf, f in LOCKER_BANKS:
            zb = zf - f * LK_D
            zc = (zf + zb) / 2 - f * 0.006
            spans = [(ROW_X0, rx - LK_W / 2), (rx + LK_W / 2, xe)] if name == rbank else [(ROW_X0, xe)]
            for (a, b) in spans:
                gw.bm_box(bm, ((a + b) / 2, LK_BASE + LK_H / 2, zc), (b - a, LK_H, LK_D - 0.012), uv_scale=1.0)
            # Sloped top: up from the front edge to the back (a ridge over the islands' shared back).
            yb0, yb1 = LK_BASE + LK_H, LK_BASE + LK_H + 0.2
            facing_poly(bm, [(ROW_X0, yb0, zf - f * 0.006), (xe, yb0, zf - f * 0.006), (xe, yb1, zb), (ROW_X0, yb1, zb)], (0.0, 1.0, float(f)))
            for xx, nx in ((ROW_X0, -1.0), (xe, 1.0)):
                facing_poly(bm, [(xx, yb0, zf - f * 0.006), (xx, yb1, zb), (xx, yb0, zb)], (nx, 0.0, 0.0))
            # End panels.
            for xx in (ROW_X0 - 0.012, xe + 0.012):
                gw.bm_box(bm, (xx, (LK_BASE + LK_H) / 2 + 0.01, (zf + zb) / 2), (0.024, LK_BASE + LK_H + 0.02, LK_D + 0.01), uv_scale=1.0)
        # Roger's compartment: back, sides, floor, top, and a shelf, open to the aisle behind its door.
        zb = rzf - LK_D
        gw.bm_box(bm, (rx, LK_BASE + LK_H / 2, zb + 0.01), (LK_W, LK_H, 0.02), uv_scale=1.0)
        for s_ in (-1, 1):
            gw.bm_box(bm, (rx + s_ * (LK_W / 2 - 0.008), LK_BASE + LK_H / 2, (rzf + zb) / 2), (0.016, LK_H, LK_D - 0.012), uv_scale=1.0)
        for y in (LK_BASE + 0.008, LK_BASE + LK_H - 0.008, SHELF_Y - 0.008):
            gw.bm_box(bm, (rx, y, (rzf + zb) / 2 - 0.006), (LK_W - 0.03, 0.016, LK_D - 0.024), uv_scale=1.0)

    b = pc.bm_obj("plant_lkr_lockers", bodies, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(b, C["locker"], grime=lambda q: 0.86 + 0.14 * np.clip((q[:, 1] - 0.2) / 1.2, 0, 1))

    def toe(bm):
        for name, zf, f in LOCKER_BANKS:
            zb = zf - f * LK_D
            gw.bm_box(bm, ((ROW_X0 + xe) / 2, LK_BASE / 2, (zf + zb) / 2 - f * 0.02), (xe - ROW_X0, LK_BASE, LK_D - 0.04), uv_scale=1.0)

    tb = pc.bm_obj("plant_lkr_bases", toe, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(tb, pc.hexc("#3b3e3f"), grime=lambda q: 0.7 + 0.3 * np.clip(q[:, 1] / 0.15, 0, 1))

    # Doors, every one but Roger's, each a little different: repainted, faded, two beige replacements.
    doors = [(locker_x(k), zf, f, name, k) for name, zf, f in LOCKER_BANKS for k in range(ROW_N) if (name, k) != (rbank, rk)]

    def door_geo(bm, x, zf, f):
        gw.bm_box(bm, (x, LK_BASE + 0.015 + 0.89, zf - f * 0.006), (LK_W - 0.012, 1.78, 0.012), uv_scale=1.0)

    def louvers(bm, x, zf, f):
        for yb in (0.36, 1.72):
            for j in range(6):
                y = yb + j * 0.024
                fquad(bm, x - 0.08, x + 0.08, y, y + 0.009, zf + f * 0.0006, f)

    def plates(bm, x, zf, f):
        hx = x + LK_W / 2 - 0.05
        gw.bm_box(bm, (hx, 1.02, zf + f * 0.006), (0.028, 0.13, 0.016), bevel=0.004, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (hx, 0.93, zf + f * 0.012), (0.012, 0.03, 0.02), uv_scale=1.0)
        gw.bm_box(bm, (x, 1.62, zf + f * 0.0015), (0.07, 0.028, 0.003), uv_scale=1.0)

    def all_doors(bm):
        for (x, zf, f, _, _) in doors:
            door_geo(bm, x, zf, f)

    d = pc.bm_obj("plant_lkr_doors", all_doors, [m["paint"]], parent=root, smooth_angle=None)
    q = pc.world_verts(d)
    col = np.zeros((len(q), 3), np.float32)
    base_c, beige = np.array(C["locker"], np.float32), np.array(C["beige"], np.float32)
    for (x, zf, f, name, k) in doors:
        sel = (np.abs(q[:, 0] - x) < LK_W / 2) & (np.abs(q[:, 2] - zf) < 0.03)
        col[sel] = beige * 0.9 if (name, k) in (("i1s", 3), ("r1", 15)) else base_c * rng.uniform(0.86, 1.04)
    pc.tint(d, col * (0.8 + 0.2 * np.clip((q[:, 1] - 0.15) / 0.6, 0, 1))[:, None])

    def all_louvers(bm):
        for (x, zf, f, _, _) in doors:
            louvers(bm, x, zf, f)

    def all_plates(bm):
        for (x, zf, f, _, _) in doors:
            plates(bm, x, zf, f)

    vt = pc.bm_obj("plant_lkr_vents", all_louvers, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(vt, (0.03, 0.03, 0.03))
    hd = pc.bm_obj("plant_lkr_handles", all_plates, [m["steel"]], parent=root, smooth_angle=None)
    pc.tint(hd, C["alum"])
    nums = []
    for (x, zf, f, name, k) in doors:
        nums.append(pc.text_object(f"plant_lkr_num_{name}_{k}", str(BANK_NUMBERS[name] + k), 0.016, m["plastic"], (x, 1.613, zf + f * 0.0035),
                                   (f, 0, 0), (0, 1, 0), depth=0.0, parent=root))
    nm = join(nums, "plant_lkr_numbers", root)
    pc.tint(nm, (0.04, 0.04, 0.04))

    # Padlocks on a little under half the doors: laminated steel bodies, brass ones, a few black ones.
    locked = [dd for dd in doors if rng.random() < 0.45]

    def padlocks(bm):
        for (x, zf, f, _, _) in locked:
            hx, zz = x + LK_W / 2 - 0.05, zf + f * 0.03
            gw.bm_box(bm, (hx, 0.86, zz), (0.04, 0.045, 0.018), bevel=0.004, segs=1, uv_scale=1.0)
            gw.bm_tube(bm, [(hx - 0.012, 0.88, zz), (hx - 0.012, 0.91, zz), (hx, 0.92, zz), (hx + 0.012, 0.91, zz), (hx + 0.012, 0.88, zz)], 0.003, segs=6)

    pl = pc.bm_obj("plant_lkr_padlocks", padlocks, [m["steel"]], parent=root, smooth_angle=40)
    pq = pc.world_verts(pl)
    lock_cols = np.array([C["stainless"], pc.hexc("#b08d45"), pc.hexc("#222222")], np.float32)
    pick = rng.choice(3, size=len(locked), p=[0.6, 0.3, 0.1])
    lx = np.array([x + LK_W / 2 - 0.05 for (x, _, _, _, _) in locked])
    lz = np.array([zf for (_, zf, _, _, _) in locked])
    owner = np.argmin(np.abs(pq[:, 0][:, None] - lx[None, :]) + np.abs(pq[:, 2][:, None] - lz[None, :]), axis=1)
    pc.tint(pl, lock_cols[pick[owner]])

    # Roger's locker: the door and its trim on the hinge Empty the story swings by openDeg (outward, into the aisle).
    piv = pc.marker("plant_entrance_locker", (rx - LK_W / 2 + 0.006, 0.0, rzf - 0.006), 0.0, parent=root, extras={"openDeg": -100.0})
    pd = pc.bm_obj("plant_entrance_locker_door", lambda bm: door_geo(bm, rx, rzf, rf), [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(pd, np.array(C["locker"]) * 0.97)
    pv = pc.bm_obj("plant_entrance_locker_vents", lambda bm: louvers(bm, rx, rzf, rf), [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(pv, (0.03, 0.03, 0.03))
    rh = pc.bm_obj("plant_entrance_locker_hardware", lambda bm: plates(bm, rx, rzf, rf), [m["steel"]], parent=root, smooth_angle=None)
    pc.tint(rh, C["alum"])
    lt = pc.text_object("plant_entrance_locker_tag", "1147", 0.016, m["plastic"], (rx, 1.613, rzf + 0.0035), (1, 0, 0), (0, 1, 0), depth=0.0, parent=root)
    pc.tint(lt, (0.04, 0.04, 0.04))
    # Black embossing-label tape under the number, white letters.
    tp = pc.bm_obj("plant_entrance_locker_nameplate", lambda bm: gw.bm_box(bm, (rx, 1.566, rzf + 0.0012), (0.1, 0.017, 0.0015), uv_scale=1.0),
                   [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(tp, (0.02, 0.02, 0.025))
    nt = pc.text_object("plant_entrance_locker_name", ROGER_LABEL, 0.0115, m["plastic"], (rx, 1.5615, rzf + 0.0022), (1, 0, 0), (0, 1, 0), depth=0.0,
                        parent=root)
    pc.tint(nt, (0.95, 0.95, 0.93))
    for o in (pd, pv, rh, lt, tp, nt):
        mw = o.matrix_world.copy()
        o.parent = piv
        o.matrix_world = mw

    # Inside: the green steel thermos and a 4 x 6 photo on the shelf, his work shirt on the hook, boots on the floor.
    zmid = rzf - LK_D / 2

    def thermos(bm):
        gw.bm_lathe(bm, (rx + 0.07, SHELF_Y, zmid), (0, 1, 0),
                    [(0.0, 0.0), (0.042, 0.0), (0.045, 0.01), (0.045, 0.25), (0.036, 0.27), (0.036, 0.31), (0.0, 0.31)], segs=20)

    th = pc.bm_obj("plant_entrance_locker_thermos", thermos, [m["paint"]], parent=root, smooth_angle=40)
    pc.tint(th, pc.hexc("#2f5a3c"), grime=lambda q: 0.85 + 0.15 * np.sin(q[:, 1] * 60.0))
    ph = pc.bm_obj("plant_entrance_locker_photo", lambda bm: fquad(bm, rx - 0.11, rx + 0.0, SHELF_Y + 0.06, SHELF_Y + 0.21, rzf - LK_D + 0.022, 1),
                   [m["paper"]], parent=root, smooth_angle=None)
    pc.tint(ph, pc.hexc("#c8b9a0"))
    sh = pc.bm_obj("plant_entrance_locker_clothes", lambda bm: garments(bm, [(rx, "jacket", 0.5)], rzf - LK_D + 0.025, SHELF_Y - 0.06, sw=0.55),
                   [m["paint"]], parent=root, smooth_angle=40)
    pc.tint(sh, pc.hexc("#5d6b78"))

    def boots(bm):
        for dx in (-0.065, 0.065):
            gw.bm_box(bm, (rx + dx, LK_BASE + 0.085, zmid - 0.05), (0.095, 0.15, 0.12), bevel=0.02, segs=2, uv_scale=1.0)
            gw.bm_box(bm, (rx + dx, LK_BASE + 0.035, zmid + 0.03), (0.1, 0.06, 0.27), bevel=0.02, segs=2, uv_scale=1.0)

    bo = pc.bm_obj("plant_entrance_locker_boots", boots, [m["plastic"]], parent=root, smooth_angle=40)
    pc.tint(bo, pc.hexc("#5a3e26"))

    # Benches: oak tops on bolted steel pedestals, one down the middle of each aisle.
    def benches(bm):
        for (bx0, bx1, bz) in BENCHES:
            gw.bm_box(bm, ((bx0 + bx1) / 2, 0.445, bz), (bx1 - bx0, 0.038, 0.24), bevel=0.008, segs=1, uv_scale=1.0)

    be = pc.bm_obj("plant_lkr_bench", benches, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(be, C["wood"], grime=lambda q: 0.8 + 0.2 * np.abs(np.sin(q[:, 0] * 3.1)))

    def pedestals(bm):
        for (bx0, bx1, bz) in BENCHES:
            n = max(2, int((bx1 - bx0) / 1.6) + 1)
            for k in range(n):
                px = bx0 + 0.3 + k * (bx1 - bx0 - 0.6) / (n - 1)
                gw.bm_cyl(bm, (px, 0.0, bz), (px, 0.425, bz), 0.024, segs=10)
                gw.bm_cyl(bm, (px, 0.0, bz), (px, 0.01, bz), 0.08, segs=12)
                gw.bm_box(bm, (px, 0.42, bz), (0.1, 0.008, 0.2), uv_scale=1.0)

    pe = pc.bm_obj("plant_lkr_bench_pedestals", pedestals, [m["steel"]], parent=root, smooth_angle=40)
    pc.tint(pe, (0.35, 0.36, 0.36))

    # The coverall wall on the north wall: a hook board with the uniform service's coveralls and two work jackets,
    # a hard hat shelf above.
    zw = z1
    items = [(20.95, "coverall", 0.7), (21.5, "coverall", 0.72), (22.05, "jacket", 0.66), (22.6, "coverall", 0.7), (23.15, "coverall", 0.68),
             (23.7, "jacket", 0.72), (24.3, "coverall", 0.7), (24.9, "coverall", 0.74)]

    def hook_board(bm):
        gw.bm_box(bm, (22.9, 1.72, zw + 0.01), (4.6, 0.1, 0.02), uv_scale=1.0)
        for (x, _, _) in items + [(25.45, "", 0), (20.4, "", 0)]:
            gw.bm_cyl(bm, (x, 1.7, zw + 0.02), (x, 1.74, zw + 0.09), 0.008, segs=6)
        gw.bm_box(bm, (22.9, 1.98, zw + 0.15), (4.6, 0.02, 0.3), uv_scale=1.0)
        for x in (21.0, 23.0, 24.8):
            gw.bm_box(bm, (x, 1.92, zw + 0.02), (0.02, 0.12, 0.04), uv_scale=1.0)

    hb = pc.bm_obj("plant_lkr_hook_board", hook_board, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(hb, pc.hexc("#6a5a44"))
    # plant_int_jackets: plant_3d.js gives this node its cloth material.
    jk = pc.bm_obj("plant_int_jackets", lambda bm: garments(bm, items, zw, 1.7), [m["paint"]], parent=root, smooth_angle=55)
    jq = pc.world_verts(jk)
    # Dark-blue uniform shop coveralls with natural wash variation, plus dark navy work jackets.
    palette = {"coverall": [pc.hexc("#1e2d48"), pc.hexc("#243552"), pc.hexc("#1b283f"), pc.hexc("#293b59"), pc.hexc("#20304a"), pc.hexc("#263448")],
               "jacket": [pc.hexc("#222e42"), pc.hexc("#2b3749")]}
    seen = {"coverall": 0, "jacket": 0}
    item_cols = []
    for (_, kind, _) in items:
        item_cols.append(palette[kind][seen[kind] % len(palette[kind])])
        seen[kind] += 1
    xs_arr = np.array([x for x, _, _ in items])
    owner = np.argmin(np.abs(jq[:, 0][:, None] - xs_arr[None, :]), axis=1)
    # Subtle depth/fold shading: darken creases near the wall, waist, and crotch so folds and pockets read richly.
    depth_shade = 0.78 + 0.22 * np.clip((jq[:, 2] - zw) / 0.11, 0.0, 1.0)
    waist_ao = 1.0 - 0.12 * np.exp(-((jq[:, 1] - 1.08) / 0.045) ** 2)
    collar_ao = 1.0 - 0.10 * np.exp(-((jq[:, 1] - 1.65) / 0.04) ** 2)
    pc.tint(jk, np.array(item_cols, np.float32)[owner] * (depth_shade * waist_ao * collar_ao)[:, None])

    hat_x = np.array([21.2, 21.75, 22.6, 24.1, 24.6])

    def hats(bm):
        for x in hat_x:
            gw.bm_lathe(bm, (x, 1.99, zw + 0.16), (0, 1, 0), [(0.0, 0.0), (0.15, 0.0), (0.15, 0.01), (0.11, 0.02), (0.11, 0.09), (0.07, 0.14), (0.0, 0.15)],
                        segs=16)

    hh = pc.bm_obj("plant_lkr_hard_hats", hats, [m["plastic"]], parent=root, smooth_angle=50)
    hq = pc.world_verts(hh)
    hat_c = np.array([C["white"], C["yellow"], C["white"], pc.hexc("#2a5bb0"), C["white"]], np.float32)
    pc.tint(hh, hat_c[np.argmin(np.abs(hq[:, 0][:, None] - hat_x[None, :]), axis=1)])

    # Changing corner (northeast): beige steel partitions on pilasters, a bench and hooks.
    cx0, cz0, cx1 = CHANGE

    def partitions(bm):
        gw.bm_box(bm, (cx0, 1.03, (cz0 + z1) / 2), (0.025, 1.45, cz0 - z1), uv_scale=1.0)
        gw.bm_box(bm, ((cx0 + cx1) / 2, 1.03, cz0), (cx1 - cx0, 1.45, 0.025), uv_scale=1.0)
        gw.bm_box(bm, (cx0, 1.0, cz0), (0.06, 2.0, 0.06), uv_scale=1.0)
        gw.bm_box(bm, (cx1, 1.0, cz0), (0.06, 2.0, 0.06), uv_scale=1.0)
        for zz in (z1 + 0.35, z1 + 0.85, z1 + 1.35):
            gw.bm_cyl(bm, (cx0 + 0.013, 1.62, zz), (cx0 + 0.08, 1.66, zz), 0.008, segs=6)

    pt = pc.bm_obj("plant_lkr_partitions", partitions, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(pt, C["beige"], grime=lambda q: 0.85 + 0.15 * np.clip((q[:, 1] - 0.3) / 1.0, 0, 1))

    def change_bench(bm):
        gw.bm_box(bm, ((cx0 + x1) / 2, 0.445, z1 + 0.2), (x1 - cx0 - 0.1, 0.038, 0.3), bevel=0.008, segs=1, uv_scale=1.0)
        for xx in (cx0 + 0.25, x1 - 0.25):
            gw.bm_cyl(bm, (xx, 0.0, z1 + 0.2), (xx, 0.425, z1 + 0.2), 0.024, segs=10)

    cb = pc.bm_obj("plant_lkr_change_bench", change_bench, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(cb, C["wood"])
    # Showers door on the east wall, closed; a soiled-uniform hamper cart; a trash can; the clock; a floor drain;
    # the corkboard by the door.
    door_leaf(m, "plant_entrance_door_showers", (x1 + 0.1, 0.0, SHOWER_DOOR_Z - DOOR_W / 2), DOOR_W, DOOR_H, 0.0, -90.0, root)
    sign_plate(m, "plant_lkr_sign_showers", (x1 - 0.003, 1.55, SHOWER_DOOR_Z + OPEN_W / 2 + 0.25), (-1, 0), 0.3, 0.1, C["blue"], ["SHOWERS"], C["white"],
               root, sizes=[0.034])

    def cart(bm):
        cxx, czz = 19.75, z1 + 0.75
        gw.bm_box(bm, (cxx, 0.55, czz), (0.62, 0.7, 0.9), bevel=0.04, segs=2, uv_scale=1.0)
        for (dx, dz) in ((-0.25, -0.38), (0.25, -0.38), (-0.25, 0.38), (0.25, 0.38)):
            gw.bm_cyl(bm, (cxx + dx, 0.0, czz + dz), (cxx + dx, 0.2, czz + dz), 0.04, segs=8)

    ct = pc.bm_obj("plant_lkr_uniform_cart", cart, [m["plastic"]], parent=root, smooth_angle=40)
    pc.tint(ct, pc.hexc("#4b5866"), grime=lambda q: 0.75 + 0.25 * np.clip(q[:, 1] / 0.9, 0, 1))

    def can(bm):
        gw.bm_lathe(bm, (19.45, 0.0, z0 - 0.4), (0, 1, 0), [(0.0, 0.0), (0.24, 0.0), (0.27, 0.78), (0.285, 0.8), (0.0, 0.8)], segs=18)

    cn = pc.bm_obj("plant_lkr_trash_can", can, [m["plastic"]], parent=root, smooth_angle=40)
    pc.tint(cn, pc.hexc("#5f6163"))

    cxw, cyw = 20.1, 2.12
    wc = pc.bm_obj("plant_lkr_wall_clock", lambda bm: gw.bm_cyl(bm, (cxw, cyw, z0), (cxw, cyw, z0 - 0.05), 0.16, segs=28), [m["plastic"]], parent=root,
                   smooth_angle=None)
    pc.tint(wc, C["black"])
    wf = pc.bm_obj("plant_lkr_wall_clock_face", lambda bm: gw.bm_cyl(bm, (cxw, cyw, z0 - 0.05), (cxw, cyw, z0 - 0.052), 0.145, segs=28),
                   [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(wf, C["white"])

    def hands(bm):
        # 6:54; the clock faces -z, so clockwise as seen is toward -x.
        for k in range(12):
            a = k * math.pi / 6
            gw.bm_box(bm, (cxw - math.sin(a) * 0.125, cyw + math.cos(a) * 0.125, z0 - 0.054), (0.008, 0.008, 0.002), uv_scale=1.0)
        for (ang, ln, w) in ((math.radians((6 + 54 / 60) * 30), 0.075, 0.008), (math.radians(54 * 6), 0.115, 0.005)):
            gw.bm_cyl(bm, (cxw, cyw, z0 - 0.056), (cxw - math.sin(ang) * ln, cyw + math.cos(ang) * ln, z0 - 0.056), w / 2, segs=6)

    wh = pc.bm_obj("plant_lkr_wall_clock_hands", hands, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(wh, C["black"])
    dr = pc.bm_obj("plant_lkr_floor_drain", lambda bm: gw.bm_cyl(bm, (26.9, 0.0, -15.4), (26.9, 0.004, -15.4), 0.11, segs=20), [m["steel"]],
                   parent=root, smooth_angle=None)
    pc.tint(dr, (0.3, 0.3, 0.28))
    ck = pc.bm_obj("plant_lkr_corkboard", lambda bm: gw.bm_box(bm, (x0 + 0.012, 1.45, CORK_Z), (0.024, 0.9, 1.2), uv_scale=1.0), [m["paint"]],
                   parent=root, smooth_angle=None)
    pc.tint(ck, C["cork"])

    # Story anchors (names agreed with epi-story): the room's zone just inside the door and its exit, Roger's spot at
    # his locker, the changing spot, the coworkers' talk at the east end of his aisle (one on the bench, three
    # standing, all facing its center) and where the player stands to listen.
    pc.marker("plant_entrance_locker_room_zone", (x0 + 0.8, 0.0, SIDE_Z), -90.0, parent=root, extras={"radius": 1.2})
    pc.marker("plant_entrance_locker_room_exit", (x0 - 0.8, 0.0, SIDE_Z), 90.0, parent=root, extras={"radius": 1.2})
    pc.marker("plant_entrance_locker_stand", (rx + 0.1, 0.0, rzf + 0.6), 0.0, parent=root)
    pc.marker("plant_entrance_locker_change", CHANGE_SPOT, -90.0, parent=root)
    cc = CLUSTER_CENTER
    pc.marker("plant_locker_talk_center", (cc[0], 0.0, cc[1]), 0.0, parent=root)
    for k, (x, z, pose) in enumerate(COWORKERS):
        extras = {"pose": pose}
        if pose == "sit_bench":
            extras.update({"seat": True, "seatY": 0.464})
        pc.marker(f"plant_locker_talk_{k}", (x, 0.0, z), yaw_to((x, z), cc), parent=root, extras=extras)
    pc.marker("plant_locker_player_listen", LISTEN_SPOT, yaw_to((LISTEN_SPOT[0], LISTEN_SPOT[2]), cc), parent=root)


# ---------------------------------------------------------------------------
REQUIRED_NODES = [
    "plant_entrance", "plant_entrance_spawn", "plant_int_walls", "plant_int_floor", "plant_int_ceiling", "plant_int_troffer_lenses", "plant_int_light_0",
    "plant_entrance_door_lot", "plant_entrance_door_floor", "plant_entrance_door_floor_l", "plant_entrance_door_floor_r",
    "plant_entrance_time_clock", "plant_entrance_time_clock_display", "plant_entrance_time_clock_slot", "plant_entrance_bulletin_board",
    "plant_entrance_flyer", "plant_entrance_safety_board", "plant_entrance_locker", "plant_entrance_locker_door", "plant_entrance_locker_thermos",
    "plant_entrance_locker_photo", "plant_entrance_break_room_door", "plant_entrance_locker_room_door",
    "plant_entrance_locker_room_zone", "plant_entrance_locker_room_exit", "plant_entrance_locker_stand", "plant_entrance_locker_change",
    "plant_locker_talk_center", "plant_locker_talk_0", "plant_locker_talk_1", "plant_locker_talk_2", "plant_locker_talk_3", "plant_locker_player_listen",
    "plant_lkr_bench",
    "plant_entrance_men_locker_door", "plant_entrance_locker_name", "plant_entrance_locker_clothes",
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


HORNS = ((COR[1], -7.5, -1), (COR[0], -13.8, 1), (HALL[1], -0.8, -1), (LKR[0], -10.2, 1))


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
        for (dz, y1) in ((-7.5, 2.25), (-15.7, 1.25)):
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
        pts = [(0.0, -2.3), (0.0, -6.6), (0.0, -9.1), (0.0, -11.5), (0.0, -14.0), (-6.2, -7.4), (-2.6, -7.4), (4.8, -6.7),
               (4.0, SIDE_Z), (9.0, SIDE_Z), (14.0, SIDE_Z), (21.0, AISLE_Z[0]), (24.0, AISLE_Z[1]), (27.0, -15.0), (27.7, -10.5)]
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
        for (x, z, nx) in HORNS:
            gw.bm_box(bm, (x + nx * 0.035, 2.25, z), (0.07, 0.14, 0.13), bevel=0.008, segs=1, uv_scale=1.0)

    h = pc.bm_obj("plant_int_horn_strobes", hs, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(h, C["red"])

    def hs_lens(bm):
        for (x, z, nx) in HORNS:
            gw.bm_box(bm, (x + nx * 0.075, 2.29, z), (0.014, 0.035, 0.07), uv_scale=1.0)

    hl = pc.bm_obj("plant_int_horn_strobe_lenses", hs_lens, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(hl, (0.92, 0.92, 0.9))
    for k, (x, z, nx) in enumerate(HORNS):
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
            cuts = sorted([(z - hw, z + hw) for z in holes] + [(SIDE[3] - 0.06, SIDE[2] + 0.06)] * (nx < 0))
            za = HALL[3] - 0.25
            for (h0, h1) in sorted(cuts, key=lambda c: -c[1]):
                if za > h1:
                    gw.bm_box(bm, (x + nx * 0.015, 0.9, (za + h1) / 2), (0.03, 0.14, za - h1), bevel=0.006, segs=1, uv_scale=1.0)
                za = min(za, h0)
            if za > FLOOR_DOORS_Z + 0.3:
                gw.bm_box(bm, (x + nx * 0.015, 0.9, (za + FLOOR_DOORS_Z + 0.3) / 2), (0.03, 0.14, za - FLOOR_DOORS_Z - 0.3), bevel=0.006, segs=1, uv_scale=1.0)

    rl = pc.bm_obj("plant_int_bump_rail", rail, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(rl, pc.hexc("#5c5f58"))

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
        y, w, h = rng.uniform(0.18, 0.45), rng.uniform(0.4, 0.9), rng.uniform(0.15, 0.3)
        if nx < 0 and SIDE[3] - w / 2 - 0.1 < zc < SIDE[2] + w / 2 + 0.1:
            continue        # the locker corridor's opening
        on_wall(x, nx, zc, y, w, h, WEAR_TILES["scuff"], 0.005)

    def on_wall_z(z, nz, xc, yc, w, h, t, off=0.004):
        zf = z + nz * off
        xa, xb = (xc - w / 2, xc + w / 2) if nz > 0 else (xc + w / 2, xc - w / 2)
        quad([(xa, yc - h / 2, zf), (xb, yc - h / 2, zf), (xb, yc + h / 2, zf), (xa, yc + h / 2, zf)], t)

    # The locker corridor: scuffs low on both walls (clear of the doors), heel marks down its middle; postings on
    # the locker room's corkboard; heel marks from its door into Roger's aisle.
    door_xs = [x for _, x, _ in SIDE_DOORS]
    for j in range(18):
        z, nz = (SIDE[2], -1) if j % 2 else (SIDE[3], 1)
        xc, w = rng.uniform(SIDE[0] + 0.8, SIDE[1] - 0.5), rng.uniform(0.4, 0.9)
        if any(abs(xc - dx) < OPEN_W / 2 + w / 2 + 0.1 for dx in door_xs):
            continue
        on_wall_z(z, nz, xc, rng.uniform(0.18, 0.45), w, rng.uniform(0.15, 0.3), WEAR_TILES["scuff"], 0.005)
    for j in range(12):
        on_floor(rng.uniform(SIDE[0] + 0.6, SIDE[1] - 0.3), SIDE_Z + rng.uniform(-0.45, 0.45), rng.uniform(0.5, 0.9), rng.uniform(0, 6.28), WEAR_TILES["heel"])
    for j in range(7):
        on_floor(rng.uniform(LKR[0] + 0.4, 24.0), SIDE_Z + rng.uniform(-0.5, 0.2), rng.uniform(0.5, 0.8), rng.uniform(0, 6.28), WEAR_TILES["heel"])
    for (zc, yc, k) in ((CORK_Z + 0.3, 1.56, 0), (CORK_Z - 0.25, 1.48, 2), (CORK_Z + 0.05, 1.22, 1)):
        on_wall(LKR[0] + 0.024, 1, zc, yc, 0.3, 0.3, WEAR_TILES["post"][k], 0.004)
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
        "rooms": {"entryHall": HALL, "corridor": COR, "breakRoom": BREAK, "womensLockerRoom": LOCKER, "lockerCorridor": SIDE, "lockerRoom": LKR},
        "floorDoorsZ": FLOOR_DOORS_Z,
        "collision": {
            "out": "assets/plant_entrance_collision.json",
            "bounds": {"x": [-8.6, 29.6], "z": [-17.4, 0.6]},
            "cell": 0.08,
            "skipNodes": ["plant_int_floor", "plant_int_ceiling", "plant_int_troffer_lenses", "plant_int_troffer_frames", "plant_entrance_floor_mat", "plant_int_wear",
                          "plant_entrance_threshold_tape", "plant_entrance_threshold_tape_b", "plant_int_cove_base", "plant_lkr_cove_base",
                          "plant_lkr_floor_drain"],
            "boxes": [
                {"name": "col_floor_doors_closed", "center": [0.0, 1.1, FLOOR_DOORS_Z - 0.1], "half": [0.92, 1.1, 0.03], "dynamic": "plant_entrance_door_floor_l"},
            ],
            "footprints": ["plant_int_walls", "plant_entrance_time_clock", "plant_brk_tables", "plant_lkr_bench", "plant_brk_chair_stack",
                           "plant_brk_fan", "plant_int_sprinkler_riser", "plant_lkr_lockers", "plant_lkr_partitions", "plant_lkr_uniform_cart",
                           "plant_lkr_change_bench", "plant_lkr_trash_can"],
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
    before = set(bpy.data.objects)
    build_time_clock(m, root)
    move_time_clock([o for o in bpy.data.objects if o not in before and o.parent is root])
    build_bulletin(m, root)
    build_hall_details(m, root)
    build_corridor(m, root)
    build_break_room(m, root)
    build_locker_corridor(m, root)
    build_locker_room(m, root)
    build_services_and_wear(m, root)
    # Interaction nodes need real positions: the story aims prompts and its clock face at them (PR01, PR06).
    pc.center_origins(["plant_entrance_time_clock", "plant_entrance_time_clock_display", "plant_entrance_flyer",
                       "plant_entrance_bulletin_board", "plant_entrance_locker_thermos", "plant_entrance_locker_photo",
                       "plant_entrance_locker_clothes"])
    missing = [n for n in REQUIRED_NODES if n not in bpy.data.objects]
    assert not missing, f"missing nodes: {missing}"
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
    print(f"[interior] total triangles {tris}")
    if os.environ.get("EPIPHANY_NO_EXPORT") != "1":
        write_contract(spots)
        gw.export_glb(OUT_GLB)


if __name__ == "__main__":
    main()
