#!/usr/bin/env python3
"""
Epiphany prologue: the Halvorsen Stamping employee parking lot and plant facade (Blender 5.2).

Run:   blender --background --python tools/blender/plant_lot.py
Writes assets/plant_lot.glb and assets/plant_lot.json (node contract, car spot, collision spec).

Plant frame (shared with plant_interior.glb, so both load at the origin): glTF Y-up meters, the facade's outer
face is the plane z = 0, the building is at z < 0, the lot at z > 0, and the employee door is centered on x = 0.
Dimensions follow US practice: 9 x 18 ft stalls (2.7 x 5.5 m), 24 ft aisles (7.3 m), a 30 ft pole (9.1 m),
a 3070 door (0.914 x 2.134 m), 8 x 16 in block (0.2 x 0.4 m), 12 in rib pitch R-panel siding.
"""

import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gw_common as gw  # noqa: E402
import plant_common as pc  # noqa: E402
from plant_cars import VARIANTS as PLANT_CAR_VARIANTS  # noqa: E402

OUT_GLB = os.path.join(gw.REPO_ROOT, "assets", "plant_lot.glb")
OUT_JSON = os.path.join(gw.REPO_ROOT, "assets", "plant_lot.json")

# Facade and building
FX0, FX1 = -56.0, 46.0          # facade extent along x
EAVE = 11.6                      # front bay eave height
HIGH_Z, HIGH_H = -26.0, 16.6     # press bay behind: its wall plane and eave
BLOCK_H = 2.44                   # painted block wainscot (8 ft)
DOOR_W, DOOR_H = 0.914, 2.134    # employee door leaf
DOOR_HINGE_X = -DOOR_W / 2
OHD_X0, OHD_X1, OHD_H = 28.85, 33.15, 4.88   # drive-in overhead door

# Ground
WALK_Y = 0.10                    # sidewalk top
SIDEWALK_Z = 2.4                 # curb face
LOT_X0, LOT_X1, LOT_Z1 = -56.0, 46.0, 42.0
STALL_W, STALL_D, AISLE = 2.7, 5.5, 7.3
ROW_A = (SIDEWALK_Z, SIDEWALK_Z + STALL_D)                 # nose to the curb (-z)
ROW_B = (ROW_A[1] + AISLE, ROW_A[1] + AISLE + STALL_D)     # nose +z
ROW_C = (ROW_B[1], ROW_B[1] + STALL_D)                     # nose -z
ROW_D = (ROW_C[1] + AISLE, ROW_C[1] + AISLE + STALL_D)     # nose +z
STALL_X0 = -52.0
FENCE_Z, FENCE_X = 46.0, -58.0
DRIVE_X = (36.0, 44.0)           # gap in the south fence for the drive

PLAYER_STALL = ("C", 11)         # row, index: x center = STALL_X0 + (i + 0.5) * STALL_W
SMOKE_PAD = (7.62, 12.6)         # 25 ft from the door, as the sign asks
HATCH = (-4.0, 4.0)              # no-parking hatch in front of the door

# Colors (sRGB hex -> linear)
C = {
    "siding": pc.hexc("#b9ab8c"),      # faded almond
    "siding_alt": pc.hexc("#c2b597"),  # a replaced panel, less faded
    "trim": pc.hexc("#4a3a2c"),        # dark bronze brown
    "cmu": pc.hexc("#8d908c"),         # gray painted block
    "door": pc.hexc("#54402f"),
    "bronze": pc.hexc("#3b3128"),
    "yellow": pc.hexc("#d8a514"),
    "line": pc.hexc("#d9c46a"),        # faded traffic yellow
    "white": pc.hexc("#e6e4dc"),
    "red": pc.hexc("#a8221c"),
    "blue": pc.hexc("#1b3f86"),
    "black": pc.hexc("#141414"),
    "tar": pc.hexc("#0b0b0a"),
    "galv": pc.hexc("#a6a8a6"),
    "concrete": pc.hexc("#c9c6bd"),
    "gas": pc.hexc("#c8c04a"),
    "far": pc.hexc("#1a1c1a"),
    "wood": pc.hexc("#6b5a45"),
}

RNG = np.random.default_rng(1997)


def stall_x(i):
    return STALL_X0 + (i + 0.5) * STALL_W


def row_z(row):
    return {"A": ROW_A, "B": ROW_B, "C": ROW_C, "D": ROW_D}[row]


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def glow_material(name, image, color, strength):
    """Emissive panel whose emission is an image times a color (exported as emissiveTexture)."""
    mat = gw.pbr_material(name, base=(0.05, 0.05, 0.05), roughness=0.6)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = image
    nt.links.new(t.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Emission Strength"].default_value = strength
    mat["epiphany_emissive_tint"] = list(color)
    return mat


def build_materials():
    m = {}
    m["asphalt"] = gw.ph_material("pl_asphalt", "asphalt_02", 1024, vertex_color=True)
    m["concrete"] = gw.ph_material("pl_concrete", "concrete_floor_worn_001", 1024, vertex_color=True,
                                   color_fn=lambda c: np.clip((c - c.mean()) * 0.8 + 0.62, 0, 1))
    m["paint"] = gw.worn_paint_material("pl_paint", (0.93, 0.93, 0.93), size=1024, seed=7, dirt=0.32,
                                        roughness=0.5, vertex_color=True)
    col, orm, nrm = pc.cmu_images(1024)
    m["cmu"] = gw.pbr_material("pl_cmu", color=gw.np_image("pl_cmu_color", col), normal=gw.np_image("pl_cmu_normal", nrm, "Non-Color"),
                               orm=gw.np_image("pl_cmu_orm", orm[::2, ::2], "Non-Color"), vertex_color=True)
    # Traffic paint: chipped and worn through in the wheel paths. Alpha cutout (runtime sets alphaTest).
    mask = pc.chipped_mask(512, 41, coverage=0.78)
    rgba = np.ones((512, 512, 4), dtype=np.float32)
    rgba[:, :, :3] = (0.86 + 0.1 * gw.fbm((512, 512), 40, 3, 3, periodic=True))[:, :, None]
    rgba[:, :, 3] = mask
    m["line"] = gw.pbr_material("pl_line_cutout", color=gw.np_image("pl_line_color", rgba), roughness=0.62,
                                vertex_color=True, alpha=True)
    # Oil drip stains under engines: a 2 x 2 atlas.
    m["oil"] = gw.pbr_material("pl_oil_stain", color=gw.np_image("pl_oil_color", oil_atlas(512)), roughness=0.3, alpha=True)
    m["puddle"] = gw.pbr_material("pl_puddle", base=(0.012, 0.012, 0.013), roughness=0.04)
    m["chainlink"] = gw.pbr_material("pl_chainlink_cutout", color=gw.np_image("pl_chainlink_color", chainlink_image(256)),
                                     roughness=0.45, metallic=1.0, alpha=True, double_sided=True)
    m["grass"] = gw.ph_material("pl_grass", "aerial_grass_rock", 512, vertex_color=True,
                                tint=(0.62, 0.66, 0.52))
    m["wireglass"] = gw.pbr_material("pl_wireglass", color=gw.np_image("pl_wireglass_color", wireglass_image(256)),
                                     roughness=0.08, alpha=True)
    m["sodium"] = gw.pbr_material("pl_lens_sodium", base=(0.9, 0.7, 0.45), roughness=0.3,
                                  emission=(1.0, 0.58, 0.22), emission_strength=6.0)
    m["wall_glow"] = glow_material("pl_wall_glow", gw.np_image("pl_wall_glow_color", fiberglass_image(512)),
                                   (1.0, 0.78, 0.5), 0.32)
    m["warm_lens"] = gw.pbr_material("pl_lens_warm", base=(0.95, 0.9, 0.8), roughness=0.2,
                                     emission=(1.0, 0.8, 0.55), emission_strength=4.0)
    return m


def oil_atlas(size):
    out = np.zeros((size, size, 4), dtype=np.float32)
    h = size // 2
    yy, xx = np.mgrid[0:h, 0:h].astype(np.float32) / h - 0.5
    for k in range(4):
        n = gw.fbm((h, h), 7, 100 + k, 4)
        r = np.sqrt((xx * (1.0 + 0.4 * (k % 2))) ** 2 + (yy * (1.3 - 0.3 * (k // 2))) ** 2)
        blot = np.clip((0.36 + 0.14 * (n - 0.5) - r) * 6.0, 0, 1)
        ring = np.clip(1.0 - abs(r - 0.3 - 0.1 * (n - 0.5)) * 25.0, 0, 1) * 0.35
        a = np.clip(blot * (0.35 + 0.5 * n) + ring * blot, 0, 0.85)
        oy, ox = (k // 2) * h, (k % 2) * h
        out[oy:oy + h, ox:ox + h, :3] = np.array([0.02, 0.018, 0.015])
        out[oy:oy + h, ox:ox + h, 3] = a
    return out


def chainlink_image(size):
    """One 2 in (51 mm) diamond of chain-link fabric per tile, 9 gauge galvanized wire, as RGBA."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    d1 = np.abs(((xx + yy) % 1.0) - 0.5)
    d2 = np.abs(((xx - yy) % 1.0) - 0.5)
    wire = np.clip((0.035 - np.minimum(d1, d2)) * 60.0 + 0.5, 0, 1)
    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = 0.62
    rgba[:, :, 3] = wire
    return rgba


def wireglass_image(size):
    """Georgian wire glass: a 1/2 in square wire grid in dark glass (the vestibule shows through)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    g = np.minimum(np.abs(((xx * 8) % 1.0) - 0.5), np.abs(((yy * 8) % 1.0) - 0.5))
    wire = np.clip((0.06 - (0.5 - g)) * 30.0, 0, 1)
    rgba = np.zeros((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = 0.05 + 0.45 * wire[:, :, None]
    rgba[:, :, 3] = 0.42 + 0.5 * wire
    return rgba


def fiberglass_image(size):
    """Translucent fiberglass siding seen from outside at night: lit from within, fibers, dirt streaks."""
    fib = gw.fbm((size, size), 90, 7, 3, periodic=True)
    streak = np.repeat(gw.fbm((8, size), 40, 9, 3, periodic=True)[:1], size, axis=0)
    v = np.linspace(0, 1, size, dtype=np.float32)[:, None]
    dirt = np.clip(streak * 1.4 - 0.3, 0, 1) * (1.0 - v) * 0.6
    lum = (0.72 + 0.2 * fib) * (1.0 - dirt)
    return np.stack([lum, lum * 0.80, lum * 0.55], -1).astype(np.float32)


# ---------------------------------------------------------------------------
# Ground
# ---------------------------------------------------------------------------
BASINS = [(-20.0, (ROW_A[1] + ROW_B[0]) / 2), (12.0, (ROW_C[1] + ROW_D[0]) / 2)]
LOW_SPOTS = [(-31.0, 30.5, 2.2), (4.0, 12.6, 1.6), (-9.0, 37.5, 2.6), (25.0, 10.8, 1.9)]


def ground_height(x, z):
    y = np.zeros_like(x)
    for bx, bz in BASINS:
        y -= 0.045 * np.exp(-((x - bx) ** 2 + (z - bz) ** 2) / 30.0)
    for lx, lz, r in LOW_SPOTS:
        y -= 0.018 * np.exp(-((x - lx) ** 2 + (z - lz) ** 2) / (r * r))
    return y


def build_asphalt(m, root):
    xs = np.arange(LOT_X0, LOT_X1 + 0.01, 1.0, dtype=np.float32)
    zs = np.arange(SIDEWALK_Z, LOT_Z1 + 0.01, 1.0, dtype=np.float32)
    zs[0] = SIDEWALK_Z
    X, Z = np.meshgrid(xs, zs)
    Y = ground_height(X, Z)
    nx, nz = len(xs), len(zs)
    verts = np.stack([X.ravel(), -Z.ravel(), Y.ravel()], 1)
    idx = np.arange(nx * nz).reshape(nz, nx)
    a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
    tris = np.concatenate([np.stack([a, c, b], 1), np.stack([a, d, c], 1)])
    uvs = np.stack([X.ravel() / 2.6, Z.ravel() / 2.6], 1)
    # Macro tone: big faded areas, darker smooth wheel paths down the aisles, darker near the curb (water).
    n1 = gw.fbm((nz, nx), 6, 5, 4)
    tone = 0.86 + 0.22 * (n1 - 0.5)
    for z0, z1 in ((ROW_A[1], ROW_B[0]), (ROW_C[1], ROW_D[0])):
        zc = (z0 + z1) / 2
        for off in (-1.6, 1.6):
            tone *= 1.0 - 0.10 * np.exp(-((Z - zc - off) ** 2) / 0.6)
    tone *= 1.0 - 0.12 * np.exp(-((Z - SIDEWALK_Z) ** 2) / 0.8)
    wet = np.zeros_like(X)
    for bx, bz in BASINS:
        wet = np.maximum(wet, np.exp(-((X - bx) ** 2 + (Z - bz) ** 2) / 14.0))
    for lx, lz, r in LOW_SPOTS:
        wet = np.maximum(wet, np.exp(-((X - lx) ** 2 + (Z - lz) ** 2) / (r * r * 2.2)))
    tone *= 1.0 - 0.35 * wet
    col = np.stack([tone, tone * 0.99, tone * 0.97], -1).reshape(-1, 3)
    me = gw.mesh_from_arrays("plant_lot_asphalt", verts, tris, uvs=uvs, colors=col)
    me.materials.append(m["asphalt"])
    obj = gw.link(bpy.data.objects.new("plant_lot_asphalt", me), root)
    return obj


def ground_strip(bm, p0, p1, width, lift=0.007, seg=1.0):
    """A painted strip that follows the dished asphalt: split into pieces of at most seg meters."""
    L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    n = max(1, int(math.ceil(L / seg)))
    for k in range(n):
        a = (p0[0] + (p1[0] - p0[0]) * k / n, p0[1] + (p1[1] - p0[1]) * k / n)
        b = (p0[0] + (p1[0] - p0[0]) * (k + 1) / n, p0[1] + (p1[1] - p0[1]) * (k + 1) / n)
        y = float(ground_height(np.array([(a[0] + b[0]) / 2]), np.array([(a[1] + b[1]) / 2]))[0]) + lift
        pc.bm_strip_on_ground(bm, a, b, width, y, uv_len=0.9)


def build_patches_and_cracks(m, root):
    """Newer asphalt patches (darker, crisp edges) and rubberized crack sealant 'tar snakes'."""

    def patches(bm):
        for (x0, z0, w, d) in [(-38.0, 9.2, 4.6, 3.1), (-14.5, 27.4, 6.2, 2.4), (6.0, 16.0, 3.2, 4.4), (22.5, 28.8, 5.0, 3.6),
                               (-27.0, 13.0, 2.0, 1.6), (15.0, 9.0, 2.6, 2.0)]:
            pc.bm_quad(bm, (x0, 0.006, z0 + d), (x0 + w, 0.006, z0 + d), (x0 + w, 0.006, z0), (x0, 0.006, z0), uv_scale=1 / 2.6)

    p = pc.bm_obj("plant_lot_patches", patches, [m["asphalt"]], parent=root, smooth_angle=None)
    pc.tint(p, (0.62, 0.61, 0.6), grime=lambda q: 0.9 + 0.1 * np.sin(q[:, 0] * 3.1 + q[:, 2] * 1.7))

    def cracks(bm):
        rng = np.random.default_rng(7)
        for k in range(26):
            x, z = rng.uniform(LOT_X0 + 2, LOT_X1 - 2), rng.uniform(SIDEWALK_Z + 1, LOT_Z1 - 1)
            ang = rng.uniform(0, math.pi)
            pts = [(x, z)]
            for _ in range(rng.integers(8, 30)):
                ang += rng.normal(0, 0.35)
                x += math.cos(ang) * 0.6
                z += math.sin(ang) * 0.6
                if not (LOT_X0 < x < LOT_X1 and SIDEWALK_Z + 0.3 < z < LOT_Z1):
                    break
                pts.append((x, z))
            w = rng.uniform(0.018, 0.034)
            for (ax, az), (bx, bz) in zip(pts[:-1], pts[1:]):
                y = float(ground_height(np.array([ax]), np.array([az]))[0]) + 0.0025
                pc.bm_strip_on_ground(bm, (ax, az), (bx, bz), w, y)

    t = pc.bm_obj("plant_lot_crack_seal", cracks, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(t, pc.hexc("#1d1c1a"), grime=lambda q: 0.8 + 0.2 * np.sin(q[:, 0] * 2.3 + q[:, 2] * 1.9))


def build_stall_lines(m, root):
    """Single 4 in lines, faded traffic yellow, stall numbers on none (it is not that kind of lot)."""
    rows = {
        "A": [i for i in range(36) if not (HATCH[0] - 1.0 < stall_x(i) < SMOKE_PAD[1] + 1.2) and not (OHD_X0 - 1.5 < stall_x(i) < OHD_X1 + 1.5)],
        "B": list(range(36)),
        "C": list(range(36)),
        "D": list(range(4, 34)),
    }

    def lines(bm):
        for row, idxs in rows.items():
            z0, z1 = row_z(row)
            xs = sorted({STALL_X0 + i * STALL_W for i in idxs} | {STALL_X0 + (i + 1) * STALL_W for i in idxs})
            for x in xs:
                if x > LOT_X1 - 0.2:
                    continue
                ground_strip(bm, (x, z0 + 0.15), (x, z1 - 0.1), 0.10)
        # Hatched no-parking zone in front of the door, and a crosswalk across the first aisle.
        z0, z1 = ROW_A
        for x0, x1 in [(HATCH[0], HATCH[1]), (OHD_X0 - 0.4, OHD_X1 + 0.4)]:
            for (a, b) in [((x0, z0 + 0.15), (x0, z1)), ((x1, z0 + 0.15), (x1, z1)), ((x0, z1), (x1, z1))]:
                ground_strip(bm, a, b, 0.10)
            s = x0 - (z1 - z0)
            while s < x1:
                za = max(z0 + 0.2, z0 + (x0 - s))
                zb = min(z1, z0 + (x1 - s))
                if zb - za > 0.3:
                    ground_strip(bm, (s + (za - z0), za), (s + (zb - z0), zb), 0.10)
                s += 0.9
        for k in range(5):
            x = -1.35 + k * 0.675
            ground_strip(bm, (x, ROW_A[1] + 0.3), (x, ROW_B[0] - 0.3), 0.34)
        # One-way arrows down the aisles.
        for zc, sgn in (((ROW_A[1] + ROW_B[0]) / 2, -1), ((ROW_C[1] + ROW_D[0]) / 2, 1)):
            for xa in (-36.0, -8.0, 20.0):
                ground_strip(bm, (xa, zc), (xa + 2.2 * sgn, zc), 0.16)
                tip = xa + 2.2 * sgn
                ground_strip(bm, (tip, zc), (tip - 0.6 * sgn, zc + 0.45), 0.16)
                ground_strip(bm, (tip, zc), (tip - 0.6 * sgn, zc - 0.45), 0.16)

    obj = pc.bm_obj("plant_lot_lines", lines, [m["line"]], parent=root, smooth_angle=None)
    pc.tint(obj, C["line"], grime=lambda q: 0.75 + 0.25 * np.clip(np.sin(q[:, 0] * 0.37 + q[:, 2] * 0.21) * 1.5, -1, 1) * 0.5)
    # Faded stencil lettering on the hatch, readable walking toward the door.
    txt = pc.text_object("plant_lot_stencil", "NO PARKING", 0.62, m["line"], (0.0, 0.013, ROW_A[1] - 0.6), (1, 0, 0), (0, 0, -1),
                         align="CENTER", parent=root)
    pc.tint(txt, C["white"], grime=lambda q: 0.7)


def build_wheel_stops(m, root):
    def one(bm):
        gw.bm_box(bm, (0, 0.065, 0), (1.83, 0.13, 0.15), bevel=0.02, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (0, 0.03, 0.08), (1.83, 0.06, 0.03), bevel=0.008, segs=1, uv_scale=1.0)

    src = pc.bm_obj("_wheel_stop_src", one, [m["concrete"]], smooth_angle=30)
    stops = []
    for row, face in (("B", ROW_B[1] - 0.58), ("C", ROW_C[0] + 0.58), ("D", ROW_D[1] - 0.58)):
        for i in range(36):
            if row == "D" and not (4 <= i < 34):
                continue
            if RNG.random() < 0.14:
                continue
            x = stall_x(i) + RNG.normal(0, 0.08)
            yaw = RNG.normal(0, 2.0) + (180.0 if row != "C" else 0.0)
            zf = face + RNG.normal(0, 0.02)
            gy = float(ground_height(np.array([x]), np.array([zf]))[0])
            o = pc.place_copy(src, f"plant_lot_wheel_stop_{row}{i}", (x, gy, zf), yaw, parent=root, linked=False)
            painted = RNG.random() < 0.4
            col = np.array(C["yellow"] if painted else C["concrete"]) * (0.8 + 0.2 * RNG.random())
            pc.tint(o, col, grime=lambda q: 0.75 + 0.25 * np.clip(q[:, 1] / 0.13, 0, 1))
            stops.append(o)
    bpy.data.objects.remove(src)
    join(stops, "plant_lot_wheel_stops", root)


def build_sidewalk(m, root):
    def walk(bm):
        x0, x1 = FX0, LOT_X1
        p0, p1 = SMOKE_PAD
        z1, zp = SIDEWALK_Z, SIDEWALK_Z + 2.0
        uvs = 1 / 2.4
        # Top slab (cut around the curb ramp at the crosswalk) and the smokers' pad that steps out into row A.
        for a, b, za, zb in ((x0, -1.6, 0.0, z1), (1.6, x1, 0.0, z1), (-1.6, 1.6, 0.0, z1 - 1.2), (p0, p1, z1, zp)):
            pc.bm_quad(bm, (a, WALK_Y, zb), (b, WALK_Y, zb), (b, WALK_Y, za), (a, WALK_Y, za), uv_scale=uvs)
        # Curb faces (toward +z), the pad's own curb, and its two ends.
        for a, b, z in ((x0, -1.6, z1), (1.6, p0, z1), (p1, x1, z1), (p0, p1, zp)):
            pc.bm_quad(bm, (a, -0.02, z), (b, -0.02, z), (b, WALK_Y, z), (a, WALK_Y, z), uv_scale=uvs)
        pc.bm_quad(bm, (p0, -0.02, z1), (p0, -0.02, zp), (p0, WALK_Y, zp), (p0, WALK_Y, z1), uv_scale=uvs)
        pc.bm_quad(bm, (p1, -0.02, zp), (p1, -0.02, z1), (p1, WALK_Y, z1), (p1, WALK_Y, zp), uv_scale=uvs)
        # Curb ramp: the slab slopes down to the lot over 1.2 m.
        pc.bm_quad(bm, (-1.6, 0.0, z1), (1.6, 0.0, z1), (1.6, WALK_Y, z1 - 1.2), (-1.6, WALK_Y, z1 - 1.2), uv_scale=uvs)

    s = pc.bm_obj("plant_lot_sidewalk", walk, [m["concrete"]], parent=root, smooth_angle=None)
    pc.tint(s, C["concrete"], grime=lambda q: (0.86 + 0.14 * np.clip(q[:, 2] / SIDEWALK_Z, 0, 1)) * (1.0 - 0.12 * (q[:, 1] < 0.05)))

    def joints(bm):
        x = FX0 + 1.5
        while x < LOT_X1:
            if not (-1.7 < x < 1.7):
                pc.bm_strip_on_ground(bm, (x, 0.02), (x, SIDEWALK_Z - 0.03), 0.012, WALK_Y + 0.0015)
            x += 1.5
        pc.bm_strip_on_ground(bm, (FX0, 0.03), (LOT_X1, 0.03), 0.02, WALK_Y + 0.0015)

    j = pc.bm_obj("plant_lot_sidewalk_joints", joints, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(j, (0.05, 0.05, 0.05))

    # Yellow fire-lane curb paint, chipped, in front of the hatch and the overhead door.
    def curb_paint(bm):
        for a, b in ((HATCH[0], -1.6), (1.6, HATCH[1]), (OHD_X0 - 0.4, OHD_X1 + 0.4)):
            pc.bm_quad(bm, (a, 0.0, SIDEWALK_Z + 0.003), (b, 0.0, SIDEWALK_Z + 0.003), (b, WALK_Y, SIDEWALK_Z + 0.003), (a, WALK_Y, SIDEWALK_Z + 0.003), uv_scale=1 / 0.9)
            pc.bm_quad(bm, (a, WALK_Y + 0.002, SIDEWALK_Z), (b, WALK_Y + 0.002, SIDEWALK_Z), (b, WALK_Y + 0.002, SIDEWALK_Z - 0.15), (a, WALK_Y + 0.002, SIDEWALK_Z - 0.15), uv_scale=1 / 0.9)

    cp = pc.bm_obj("plant_lot_curb_paint", curb_paint, [m["line"]], parent=root, smooth_angle=None)
    pc.tint(cp, C["yellow"])


def build_basins_puddles_stains(m, root):
    def grates(bm):
        for bx, bz in BASINS:
            y = float(ground_height(np.array([bx]), np.array([bz]))[0])
            gw.bm_box(bm, (bx, y - 0.02, bz), (0.78, 0.05, 0.78), uv_scale=1.0)
            for k in range(7):
                gw.bm_box(bm, (bx - 0.27 + k * 0.09, y + 0.008, bz), (0.035, 0.02, 0.6), uv_scale=1.0)
            gw.bm_box(bm, (bx, y - 0.05, bz), (0.62, 0.02, 0.62), uv_scale=1.0)

    g = pc.bm_obj("plant_lot_catch_basins", grates, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(g, (0.035, 0.03, 0.026))

    def puddles(bm):
        rng = np.random.default_rng(3)
        spots = [(bx, bz, 1.3) for bx, bz in BASINS] + [(x, z, r * 0.8) for x, z, r in LOW_SPOTS]
        for (px, pz, r) in spots:
            n = 28
            ph = rng.uniform(0, 6.28, 3)
            rad = [r * (0.75 + 0.18 * math.sin(2 * a + ph[0]) + 0.1 * math.sin(3 * a + ph[1]) + 0.07 * math.sin(5 * a + ph[2]))
                   for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]
            y = float(ground_height(np.array([px]), np.array([pz]))[0]) + 0.003
            c = bm.verts.new(gw.g2b(px, y, pz))
            ring = [bm.verts.new(gw.g2b(px + rr * math.cos(a), y, pz + rr * 0.7 * math.sin(a)))
                    for rr, a in zip(rad, np.linspace(0, 2 * math.pi, n, endpoint=False))]
            fs = []
            for k in range(n):
                f = bm.faces.new((c, ring[(k + 1) % n], ring[k]))
                f.normal_update()
                if f.normal.z < 0:
                    f.normal_flip()
                fs.append(f)
            gw.keep_winding(bm, fs)

    pc.bm_obj("plant_lot_puddles", puddles, [m["puddle"]], parent=root, smooth_angle=None)

    def stains(bm):
        uv = bm.loops.layers.uv.verify()
        for row in "ABCD":
            z0, z1 = row_z(row)
            zc = z0 + 1.6 if row in "AC" else z1 - 1.6
            for i in range(36):
                if RNG.random() < 0.45:
                    continue
                x = stall_x(i) + RNG.normal(0, 0.15)
                s = RNG.uniform(0.35, 0.8)
                k = int(RNG.integers(0, 4))
                u0, v0 = (k % 2) * 0.5, (k // 2) * 0.5
                y = float(ground_height(np.array([x]), np.array([zc]))[0]) + 0.008
                f = pc.bm_quad(bm, (x - s, y, zc + s), (x + s, y, zc + s), (x + s, y, zc - s), (x - s, y, zc - s))
                for lp, (uu, vv) in zip(f.loops, ((u0, v0), (u0 + 0.5, v0), (u0 + 0.5, v0 + 0.5), (u0, v0 + 0.5))):
                    lp[uv].uv = (uu, vv)

    pc.bm_obj("plant_lot_oil_stains", stains, [m["oil"]], parent=root, smooth_angle=None)


# ---------------------------------------------------------------------------
# Facade
# ---------------------------------------------------------------------------
def rects_minus(x0, x1, y0, y1, holes):
    """Cover [x0,x1] x [y0,y1] with rectangles around the given (hx0, hx1, hy0, hy1) holes (holes touch y0)."""
    out = []
    xs = sorted({x0, x1} | {h[0] for h in holes} | {h[1] for h in holes})
    for a, b in zip(xs[:-1], xs[1:]):
        top = y0
        for h in holes:
            if h[0] <= a and b <= h[1]:
                top = max(top, min(h[3], y1))
        if top < y1:
            out.append((a, b, top, y1))
    return out


def build_block_wainscot(m, root):
    holes = [(-0.508, 0.508, 0.0, 2.184), (OHD_X0, OHD_X1, 0.0, OHD_H)]

    def wall(bm):
        for (a, b, y0, y1) in rects_minus(FX0, FX1, 0.0, BLOCK_H, holes):
            pc.bm_quad(bm, (a, y0, 0.0), (b, y0, 0.0), (b, y1, 0.0), (a, y1, 0.0), uv_scale=1 / 1.6256)
        # Returns into the door opening (8 in block plus the 2 in of the frame setback).
        pc.bm_quad(bm, (-0.508, 0.0, 0.0), (-0.508, 0.0, -0.06), (-0.508, 2.184, -0.06), (-0.508, 2.184, 0.0), uv_scale=1 / 1.6256)
        pc.bm_quad(bm, (0.508, 0.0, -0.06), (0.508, 0.0, 0.0), (0.508, 2.184, 0.0), (0.508, 2.184, -0.06), uv_scale=1 / 1.6256)
        # Building corner return (west end).
        pc.bm_quad(bm, (FX0, 0.0, -40.0), (FX0, 0.0, 0.0), (FX0, BLOCK_H, 0.0), (FX0, BLOCK_H, -40.0), uv_scale=1 / 1.6256)

    w = pc.bm_obj("plant_lot_block_wall", wall, [m["cmu"]], parent=root, smooth_angle=None)

    def grime(q):
        g = pc.ground_dirt(q, height=0.55, strength=0.4)
        # Rust-brown splash under the downspouts and black scuffs beside the door.
        for dx in DOWNSPOUTS:
            g *= 1.0 - 0.25 * np.exp(-((q[:, 0] - dx) ** 2) / 0.4) * np.clip(1.0 - q[:, 1] / 1.2, 0, 1)
        g *= 1.0 - 0.18 * np.exp(-(q[:, 0] ** 2) / 1.2) * np.clip(1.0 - abs(q[:, 1] - 1.0), 0, 1)
        return g

    pc.tint(w, C["cmu"], grime=grime)


DOWNSPOUTS = [-47.5, -31.0, -15.5, 11.0, 26.0, 40.0]


def build_siding(m, root):
    """R-panel ribs from the block cap to the eave, with a band of translucent panels near the top."""
    pitch = 0.3048
    prof = pc.rpanel_profile(pitch)
    rows = [BLOCK_H + 0.02, 3.4, OHD_H, 6.2, 7.6, 8.55, 8.65, 9.75, 9.85, 10.6, 11.15, EAVE]
    band = (8.65, 9.75)
    n = int((FX1 - FX0) / pitch)
    rng = np.random.default_rng(12)
    panel_tone = rng.normal(1.0, 0.035, n // 3 + 2)
    replaced = set(rng.choice(n // 3, 5, replace=False).tolist())

    steel_v, steel_c, glow_v = [], [], []
    tris_s, tris_g = [], []

    def add_quad(vlist, tris, cols, quad, col):
        base = len(vlist)
        vlist.extend(quad)
        if cols is not None:
            cols.extend(col)
        tris.extend([(base, base + 1, base + 2), (base, base + 2, base + 3)])

    for k in range(n):
        x0 = FX0 + k * pitch
        is_glow_col = ((k // 4) % 3) != 2
        panel = k // 3
        tone = panel_tone[panel] * (1.06 if panel in replaced else 1.0)
        base_col = np.array(C["siding_alt"] if panel in replaced else C["siding"]) * tone
        streak = rng.random() < 0.18
        for y0, y1 in zip(rows[:-1], rows[1:]):
            if OHD_X0 - 0.01 <= x0 + pitch * 0.5 <= OHD_X1 + 0.01 and y1 <= OHD_H + 0.01:
                continue
            glow = band[0] <= y0 < band[1] and is_glow_col
            for (a0, b0), (a1, b1) in zip(prof[:-1], prof[1:]):
                q = [(x0 + a0, y0, b0), (x0 + a1, y0, b1), (x0 + a1, y1, b1), (x0 + a0, y1, b0)]
                if glow:
                    add_quad(glow_v, tris_g, None, q, None)
                else:
                    cs = []
                    for (_, yy, _) in q:
                        g = 1.0 - 0.18 * np.clip((yy - 10.4) / 1.2, 0, 1)          # soot and mildew under the eave
                        g *= 1.0 - 0.12 * np.clip((3.2 - yy) / 0.8, 0, 1)           # splash above the block cap
                        if streak:
                            g *= 1.0 - 0.22 * np.clip((yy - 4.0) / 7.0, 0, 1)       # run-off streak from a fastener row
                        for dx in DOWNSPOUTS:
                            if abs(x0 - dx) < 0.9:
                                g *= 0.84
                        cs.append(base_col * g)
                    add_quad(steel_v, tris_s, steel_c, q, cs)

    def mk(name, verts, tris, cols, mat):
        v = np.array([gw.g2b(*p) for p in verts], dtype=np.float32)
        uvs = np.array([(p[0] / 1.0, p[1] / 1.0) for p in verts], dtype=np.float32)
        me = gw.mesh_from_arrays(name, v, np.array(tris, dtype=np.int32), uvs=uvs,
                                 colors=None if cols is None else np.array(cols, dtype=np.float32), smooth=False)
        me.materials.append(mat)
        return gw.link(bpy.data.objects.new(name, me), root)

    mk("plant_lot_siding", steel_v, tris_s, steel_c, m["paint"])
    glow = mk("plant_lot_wall_lights", glow_v, tris_g, None, m["wall_glow"])
    # One tile of the fiberglass image per panel, top to bottom of the band.
    uvl = glow.data.uv_layers[0].data
    loops = np.empty(len(glow.data.loops), dtype=np.int32)
    glow.data.loops.foreach_get("vertex_index", loops)
    vv = np.array(glow_v, dtype=np.float32)[loops]
    uv = np.stack([(vv[:, 0] - FX0) / 1.2192, (vv[:, 1] - band[0]) / (band[1] - band[0])], 1)
    uvl.foreach_set("uv", uv.ravel())


def build_trim(m, root):
    def trim(bm):
        # Base flashing (drip) over the block cap, gutter and fascia at the eave, corner trim.
        gw.bm_box(bm, ((FX0 + FX1) / 2, BLOCK_H + 0.01, 0.025), (FX1 - FX0, 0.05, 0.07), uv_scale=1.0)
        gw.bm_box(bm, ((FX0 + FX1) / 2, EAVE - 0.08, 0.10), (FX1 - FX0 + 0.3, 0.17, 0.16), bevel=0.01, segs=1, uv_scale=1.0)
        gw.bm_box(bm, ((FX0 + FX1) / 2, EAVE + 0.06, 0.02), (FX1 - FX0 + 0.3, 0.14, 0.08), uv_scale=1.0)
        gw.bm_box(bm, (FX0 + 0.06, (BLOCK_H + EAVE) / 2, 0.05), (0.15, EAVE - BLOCK_H, 0.1), uv_scale=1.0)
        for dx in DOWNSPOUTS:
            gw.bm_box(bm, (dx, (0.35 + EAVE - 0.15) / 2, 0.11), (0.10, EAVE - 0.5, 0.075), bevel=0.006, segs=1, uv_scale=1.0)
            gw.bm_box(bm, (dx, 0.28, 0.22), (0.10, 0.075, 0.30), bevel=0.006, segs=1, uv_scale=1.0)
            gw.bm_box(bm, (dx, EAVE - 0.25, 0.13), (0.10, 0.12, 0.09), uv_scale=1.0)
            for y in (2.0, 4.5, 7.0, 9.5):
                gw.bm_box(bm, (dx, y, 0.06), (0.14, 0.025, 0.12), uv_scale=1.0)
        # Overhead door jamb trim and header.
        for x in (OHD_X0 - 0.06, OHD_X1 + 0.06):
            gw.bm_box(bm, (x, OHD_H / 2, 0.04), (0.12, OHD_H, 0.08), uv_scale=1.0)
        gw.bm_box(bm, ((OHD_X0 + OHD_X1) / 2, OHD_H + 0.06, 0.04), (OHD_X1 - OHD_X0 + 0.24, 0.12, 0.08), uv_scale=1.0)

    t = pc.bm_obj("plant_lot_trim", trim, [m["paint"]], parent=root, smooth_angle=30)
    pc.tint(t, C["trim"], grime=lambda q: pc.ground_dirt(q, 0.6, 0.3))

    def splash(bm):
        for dx in DOWNSPOUTS:
            gw.bm_box(bm, (dx, WALK_Y + 0.03, 0.55), (0.32, 0.06, 0.62), bevel=0.01, segs=1, uv_scale=1.0)

    s = pc.bm_obj("plant_lot_splash_blocks", splash, [m["concrete"]], parent=root, smooth_angle=None)
    pc.tint(s, C["concrete"], grime=lambda q: 0.7)


def build_overhead_door(m, root):
    def door(bm):
        secs = 5
        sh = OHD_H / secs
        for k in range(secs):
            y0 = k * sh
            us = gw.panel_lines(OHD_X0, OHD_X1, [(OHD_X0 + 0.08 + j * 1.06, OHD_X0 + 0.08 + j * 1.06 + 0.98) for j in range(4)], 0.03)
            vs = gw.panel_lines(y0, y0 + sh, [(y0 + 0.12, y0 + sh - 0.12)], 0.03)
            gw.bm_sheet(bm, (0.0, 0.0, -0.08), (1, 0, 0), (0, 1, 0), us, vs,
                        gw.panel_height([(OHD_X0 + 0.08 + j * 1.06, OHD_X0 + 0.08 + j * 1.06 + 0.98) for j in range(4)],
                                        [(y0 + 0.12, y0 + sh - 0.12)], 0.03, 0.012), uv_scale=1.0)
        gw.bm_box(bm, ((OHD_X0 + OHD_X1) / 2, 0.03, -0.07), (OHD_X1 - OHD_X0, 0.06, 0.05), uv_scale=1.0)

    d = pc.bm_obj("plant_lot_overhead_door", door, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(d, C["white"], grime=lambda q: pc.ground_dirt(q, 1.2, 0.45) * (1.0 - 0.1 * np.exp(-((q[:, 0] - 31.0) ** 2) / 0.3)))
    bollards(m, root, "plant_lot_ohd_bollards", [(OHD_X0 - 0.45, 0.7), (OHD_X0 - 0.45, 1.7), (OHD_X1 + 0.45, 0.7), (OHD_X1 + 0.45, 1.7)])


def bollards(m, root, name, spots):
    def b(bm):
        for x, z in spots:
            gw.bm_cyl(bm, (x, WALK_Y - 0.05, z), (x, 1.12, z), 0.084, segs=16, uv_scale=1.0)
            gw.bm_lathe(bm, (x, 1.12, z), (0, 1, 0), [(0.084, 0.0), (0.075, 0.035), (0.05, 0.06), (0.0, 0.07)], segs=16)

    o = pc.bm_obj(name, b, [m["paint"]], parent=root, smooth_angle=40)
    pc.tint(o, C["yellow"], grime=lambda q: pc.ground_dirt(q, 0.5, 0.45) * (0.85 + 0.15 * np.sin(q[:, 1] * 9.0 + q[:, 0])))
    return o


def build_employee_door(m, root):
    """Hollow metal frame and a flush steel door with a narrow wire-glass lite; the leaf hangs on a hinge Empty."""

    def frame(bm):
        hw, hh, face = 0.508, 2.184, 0.05
        gw.bm_box(bm, (-hw + face / 2, hh / 2, -0.03), (face, hh, 0.07), bevel=0.004, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (hw - face / 2, hh / 2, -0.03), (face, hh, 0.07), bevel=0.004, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (0.0, hh - face / 2, -0.03), (2 * hw, face, 0.07), bevel=0.004, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (0.0, hh + 0.06, 0.03), (1.2, 0.03, 0.08), uv_scale=1.0)      # drip cap
        gw.bm_box(bm, (0.0, 0.012, -0.10), (0.96, 0.024, 0.16), uv_scale=1.0)       # threshold

    fr = pc.bm_obj("plant_lot_door_frame", frame, [m["paint"]], parent=root, smooth_angle=30)
    pc.tint(fr, C["door"], grime=lambda q: pc.ground_dirt(q, 0.4, 0.3))

    hinge = pc.marker("plant_lot_entrance_door", (DOOR_HINGE_X, 0.0, -0.06), 0.0, parent=root,
                      extras={"opensTowardZ": 1, "openYawDeg": -95.0})
    lite_x0, lite_x1, lite_y0, lite_y1 = 0.70, 0.80, 1.10, 1.74

    def leaf(bm):
        t = 0.045
        # Leaf in hinge space: x from 0 to DOOR_W, front face at z = +t (toward the lot).
        for (a, b, y0, y1) in [(0.0, lite_x0, 0.0, DOOR_H), (lite_x1, DOOR_W, 0.0, DOOR_H), (lite_x0, lite_x1, 0.0, lite_y0),
                               (lite_x0, lite_x1, lite_y1, DOOR_H)]:
            gw.bm_box(bm, ((a + b) / 2, (y0 + y1) / 2, t / 2), (b - a, y1 - y0, t), uv_scale=1.0)
        # Lite stops (a small raised frame around the glass).
        for (cx, cy, sx, sy) in [((lite_x0 + lite_x1) / 2, lite_y0 - 0.01, 0.13, 0.02), ((lite_x0 + lite_x1) / 2, lite_y1 + 0.01, 0.13, 0.02),
                                 (lite_x0 - 0.01, (lite_y0 + lite_y1) / 2, 0.02, 0.66), (lite_x1 + 0.01, (lite_y0 + lite_y1) / 2, 0.02, 0.66)]:
            gw.bm_box(bm, (cx, cy, t + 0.006), (sx, sy, 0.012), uv_scale=1.0)
        # Hinge knuckles (outswing: they show outside).
        for y in (0.28, 1.06, 1.86):
            gw.bm_cyl(bm, (-0.006, y - 0.057, 0.02), (-0.006, y + 0.057, 0.02), 0.011, segs=10)

    lf = pc.bm_obj("plant_lot_entrance_door_leaf", leaf, [m["paint"]], parent=hinge, smooth_angle=30)
    pc.tint(lf, C["door"], grime=lambda q: (pc.ground_dirt(q, 0.35, 0.3)
                                            * (1.0 - 0.25 * np.exp(-((q[:, 0] - 0.33) ** 2 + (q[:, 1] - 1.0) ** 2) / 0.02))))

    def hardware(bm):
        # Kick plate, lever handle with rose and key cylinder (latch side), all in hinge space.
        gw.bm_box(bm, (DOOR_W / 2, 0.13, 0.047), (DOOR_W - 0.05, 0.25, 0.002), uv_scale=1.0)
        hx = DOOR_W - 0.07
        gw.bm_cyl(bm, (hx, 1.0, 0.045), (hx, 1.0, 0.062), 0.034, segs=20)
        gw.bm_cyl(bm, (hx, 1.0, 0.062), (hx, 1.0, 0.10), 0.011, segs=12)
        gw.bm_tube(bm, gw.arc_pts((hx - 0.03, 1.0, 0.10), 0.03, 0.0, math.pi * 0.5, (1, 0, 0), (0, 0, 1), 6)
                   + [(hx - 0.13, 1.0, 0.13)], 0.009, segs=10)
        gw.bm_cyl(bm, (hx, 1.0, 0.098), (hx, 1.0, 0.104), 0.008, segs=10)
        gw.bm_cyl(bm, (hx, 0.93, 0.045), (hx, 0.93, 0.058), 0.017, segs=16)

    hw_obj = pc.bm_obj("plant_lot_door_hardware", hardware, [m["paint"]], parent=hinge, smooth_angle=40)
    pc.tint(hw_obj, (0.55, 0.55, 0.53))

    def glass(bm):
        pc.bm_quad(bm, (lite_x0, lite_y0, 0.03), (lite_x1, lite_y0, 0.03), (lite_x1, lite_y1, 0.03), (lite_x0, lite_y1, 0.03), uv_scale=1 / 0.1)

    pc.bm_obj("plant_lot_door_glass", glass, [m["wireglass"]], parent=hinge, smooth_angle=None)

    # Prox badge reader beside the latch, at 1.1 m, with its conduit up into the wall.
    def reader(bm):
        gw.bm_box(bm, (0.82, 1.12, 0.02), (0.085, 0.125, 0.04), bevel=0.006, segs=2, uv_scale=1.0)
        gw.bm_box(bm, (0.82, 1.12, 0.002), (0.11, 0.15, 0.004), uv_scale=1.0)
        gw.bm_cyl(bm, (0.82, 1.19, 0.02), (0.82, BLOCK_H + 0.3, 0.02), 0.011, segs=8)

    rd = pc.bm_obj("plant_lot_badge_reader", reader, [m["paint"]], parent=root, smooth_angle=40)
    pc.tint(rd, (0.04, 0.04, 0.045))

    def led(bm):
        gw.bm_box(bm, (0.82, 1.165, 0.041), (0.008, 0.008, 0.003), uv_scale=1.0)

    pc.bm_obj("plant_lot_badge_reader_led", led, [m["sodium"]], parent=root, smooth_angle=None)


def build_canopy_and_signs(m, root):
    def canopy(bm):
        gw.bm_box(bm, (0.0, 2.80, 0.62), (2.6, 0.06, 1.24), uv_scale=1.0)
        gw.bm_box(bm, (0.0, 2.73, 1.235), (2.6, 0.2, 0.03), uv_scale=1.0)          # fascia
        for x in (-1.2, 1.2):
            gw.bm_box(bm, (x, 2.73, 0.62), (0.03, 0.2, 1.24), uv_scale=1.0)
            gw.bm_cyl(bm, (x, 2.86, 1.15), (x, 3.75, 0.02), 0.012, segs=8)
            gw.bm_box(bm, (x, 3.75, 0.02), (0.1, 0.12, 0.03), uv_scale=1.0)

    c = pc.bm_obj("plant_lot_canopy", canopy, [m["paint"]], parent=root, smooth_angle=30)
    pc.tint(c, C["trim"], grime=lambda q: 1.0 - 0.15 * (q[:, 1] < 2.78))
    t = pc.text_object("plant_lot_canopy_text", "EMPLOYEE ENTRANCE", 0.11, m["paint"], (0.0, 2.69, 1.252), (1, 0, 0), (0, 1, 0),
                       depth=0.004, parent=root)
    pc.tint(t, C["white"])

    # Painted aluminum signs on the block beside the latch side, at eye height.
    signs = [
        ((1.55, 1.62), 0.46, 0.30, C["red"], C["white"], ["NO SMOKING", "WITHIN 25 FEET", "OF THIS ENTRANCE"], [0.055, 0.032, 0.032]),
        ((1.55, 1.18), 0.46, 0.30, C["white"], C["black"], ["ALL VISITORS", "MUST REPORT TO", "MAIN OFFICE"], [0.045, 0.036, 0.036]),
        ((-1.25, 1.50), 0.36, 0.48, C["yellow"], C["black"], ["CAUTION", "HEARING AND", "EYE PROTECTION", "REQUIRED", "BEYOND THIS", "POINT"],
         [0.05, 0.03, 0.03, 0.03, 0.03, 0.03]),
    ]
    for k, ((x, y), w, h, plate_c, text_c, lines, sizes) in enumerate(signs):
        def plate(bm, x=x, y=y, w=w, h=h):
            gw.bm_box(bm, (x, y, 0.004), (w, h, 0.004), bevel=0.002, segs=1, uv_scale=1.0)
            for sx in (-1, 1):
                gw.bm_cyl(bm, (x + sx * (w / 2 - 0.02), y + h / 2 - 0.02, 0.006), (x + sx * (w / 2 - 0.02), y + h / 2 - 0.02, 0.011), 0.006, segs=8)
                gw.bm_cyl(bm, (x + sx * (w / 2 - 0.02), y - h / 2 + 0.02, 0.006), (x + sx * (w / 2 - 0.02), y - h / 2 + 0.02, 0.011), 0.006, segs=8)

        p = pc.bm_obj(f"plant_lot_sign_{k}", plate, [m["paint"]], parent=root, smooth_angle=None)
        pc.tint(p, plate_c, grime=lambda q: 0.85 + 0.15 * np.clip((q[:, 1] - 1.0), 0, 1))
        yy = y + h / 2 - 0.035 - sizes[0]
        objs = []
        for li, (txt, s) in enumerate(zip(lines, sizes)):
            objs.append(pc.text_object(f"plant_lot_sign_{k}_t{li}", txt, s, m["paint"], (x, yy, 0.0065), (1, 0, 0), (0, 1, 0),
                                       depth=0.0008, parent=root, max_width=w - 0.05))
            yy -= s * 1.3
        tt = join(objs, f"plant_lot_sign_{k}_text", root)
        pc.tint(tt, text_c)


def sign_face_image(wpx=1536, hpx=292, seed=5):
    """Backlit polycarbonate face: five horizontal fluorescent tubes behind it show as soft bright bands, one tube is
    failing over part of its length, the corners fall off, and dead insects and dirt collect along the bottom."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:hpx, 0:wpx].astype(np.float32)
    u, v = xx / wpx, yy / hpx                      # v = 0 at the top row
    tubes = [0.14, 0.32, 0.5, 0.68, 0.86]
    lum = np.full((hpx, wpx), 0.55, dtype=np.float32)
    for k, ty in enumerate(tubes):
        gain = np.ones_like(u)
        if k == 2:
            gain = np.where((u > 0.52) & (u < 0.81), 0.35, 1.0)          # a failing tube: dim over a stretch
        lum += 0.32 * gain * np.exp(-((v - ty) ** 2) / (2 * 0.07 ** 2))
    # Tube ends and sockets: darker near the left and right edges.
    lum *= 0.72 + 0.28 * np.clip(np.minimum(u, 1 - u) / 0.06, 0, 1)
    lum *= 0.85 + 0.15 * np.clip(np.minimum(v, 1 - v) / 0.12, 0, 1)
    # Bugs and grit settle in the bottom channel; a water line above them.
    bottom = np.clip((v - 0.9) / 0.1, 0, 1)
    specks = (gw.fbm((hpx, wpx), 90, seed, 2) > 0.58).astype(np.float32)
    lum *= 1.0 - bottom * (0.35 + 0.45 * specks)
    lum *= 1.0 - 0.08 * np.exp(-((v - 0.88) ** 2) / (2 * 0.01 ** 2))
    lum *= 0.97 + 0.03 * gw.fbm((hpx, wpx), 20, seed + 1, 3)
    col = np.stack([lum * 1.0, lum * 0.97, lum * 0.9], -1)
    return np.clip(col, 0, 1.4).astype(np.float32) / 1.4


def build_main_sign(m, root):
    """Internally lit sign cabinet on standoff brackets: bronze extrusion and face retainers, a backlit face with
    an invented logo (a stamped H with a bent red strip) and the company name in applied vinyl."""
    cx, cy, w, h = -8.0, 7.4, 11.0, 2.1
    zf = 0.36                                   # face plane

    def box(bm):
        # The cabinet's front stops 6 cm behind the face (they were coplanar and flickered, PR17); the retainers
        # close that gap around the face's edge.
        gw.bm_box(bm, (cx, cy, 0.17), (w + 0.16, h + 0.16, 0.26), bevel=0.02, segs=1, uv_scale=1.0)
        # Face retainers: a raised frame around the face.
        for (x, y, sx, sy) in ((cx, cy + h / 2 + 0.03, w + 0.16, 0.1), (cx, cy - h / 2 - 0.03, w + 0.16, 0.1),
                               (cx - w / 2 - 0.03, cy, 0.1, h + 0.16), (cx + w / 2 + 0.03, cy, 0.1, h + 0.16)):
            gw.bm_box(bm, (x, y, zf - 0.018), (sx, sy, 0.09), uv_scale=1.0)
        # Standoff brackets (steel angles into the girts) above and below, a disconnect box and its conduit.
        for x in (cx - w / 2 + 0.8, cx - w / 6, cx + w / 6, cx + w / 2 - 0.8):
            for yb in (cy + h / 2 + 0.16, cy - h / 2 - 0.16):
                gw.bm_box(bm, (x, yb, 0.12), (0.08, 0.16, 0.24), uv_scale=1.0)
        gw.bm_box(bm, (cx + w / 2 + 0.45, cy - 0.6, 0.08), (0.22, 0.3, 0.14), bevel=0.01, segs=1, uv_scale=1.0)
        gw.bm_cyl(bm, (cx + w / 2 + 0.45, cy - 0.75, 0.06), (cx + w / 2 + 0.45, BLOCK_H, 0.06), 0.012, segs=8)
        gw.bm_cyl(bm, (cx + w / 2 + 0.34, cy - 0.5, 0.06), (cx + w / 2 + 0.08, cy - 0.5, 0.06), 0.012, segs=8)

    b = pc.bm_obj("plant_lot_main_sign_box", box, [m["paint"]], parent=root, smooth_angle=30)
    pc.tint(b, C["bronze"], grime=lambda q: 0.8 + 0.2 * np.clip((q[:, 1] - cy + h / 2) / h, 0, 1))

    def face(bm):
        f = pc.bm_quad(bm, (cx - w / 2, cy - h / 2, zf), (cx + w / 2, cy - h / 2, zf), (cx + w / 2, cy + h / 2, zf),
                       (cx - w / 2, cy + h / 2, zf))
        uv = bm.loops.layers.uv.verify()
        for lp in f.loops:
            x, y = lp.vert.co.x, lp.vert.co.z           # Blender coords: z is up
            lp[uv].uv = ((x - (cx - w / 2)) / w, (y - (cy - h / 2)) / h)

    face_mat = glow_material("pl_sign_face", gw.np_image("pl_sign_face_color", sign_face_image()), (1.0, 0.96, 0.86), 1.25)
    pc.bm_obj("plant_lot_main_sign_face", face, [face_mat], parent=root, smooth_angle=None)

    # Logo: a navy square, a white H of three bars, a red strip bent across it like a formed part.
    lx, ly, ls = cx - w / 2 + 1.15, cy, 1.55
    zl = zf + 0.006

    def logo_navy(bm):
        pc.bm_quad(bm, (lx - ls / 2, ly - ls / 2, zl), (lx + ls / 2, ly - ls / 2, zl), (lx + ls / 2, ly + ls / 2, zl), (lx - ls / 2, ly + ls / 2, zl))

    def logo_white(bm):
        z = zl + 0.006
        for (x0, x1, y0, y1) in ((-0.42, -0.22, -0.5, 0.5), (0.22, 0.42, -0.5, 0.5), (-0.22, 0.22, -0.08, 0.08)):
            pc.bm_quad(bm, (lx + x0, ly + y0, z), (lx + x1, ly + y0, z), (lx + x1, ly + y1, z), (lx + x0, ly + y1, z))

    def logo_red(bm):
        z = zl + 0.012
        # A strip that runs flat, then bends down at 30 degrees: a stamped flange.
        pts = [(-0.7, -0.52), (0.05, -0.52), (0.62, -0.19), (0.62, -0.05), (0.02, -0.4), (-0.7, -0.4)]
        vs = [bm.verts.new(gw.g2b(lx + x, ly + y, z)) for x, y in pts]
        bm.faces.new((vs[0], vs[1], vs[4], vs[5]))
        bm.faces.new((vs[1], vs[2], vs[3], vs[4]))

    for nm, fn, col in (("plant_lot_main_sign_logo", logo_navy, C["blue"]), ("plant_lot_main_sign_logo_h", logo_white, (0.95, 0.95, 0.93)),
                        ("plant_lot_main_sign_logo_strip", logo_red, C["red"])):
        o = pc.bm_obj(nm, fn, [m["paint"]], parent=root, smooth_angle=None)
        pc.tint(o, col)
    tx = cx + 1.0
    t1 = pc.text_object("plant_lot_main_sign_text", "HALVORSEN", 0.92, m["paint"], (tx, cy - 0.12, zf + 0.006), (1, 0, 0), (0, 1, 0),
                        depth=0.0, parent=root, max_width=w - 3.2)
    pc.tint(t1, C["blue"])
    t2 = pc.text_object("plant_lot_main_sign_text_sub", "STAMPING, INC.", 0.4, m["paint"], (tx, cy - 0.78, zf + 0.006), (1, 0, 0), (0, 1, 0),
                        depth=0.0, parent=root, max_width=w - 3.2)
    pc.tint(t2, C["red"])


def build_wall_lights(m, root):
    """HPS wall packs on the siding and their lens Empties (the runtime hangs real lights on them)."""
    spots = [(-44.0, 4.6), (-26.0, 4.6), (-12.5, 4.6), (10.0, 3.6), (19.5, 4.6), (35.5, 5.6)]

    def packs(bm):
        for x, y in spots:
            gw.bm_box(bm, (x, y, 0.13), (0.34, 0.26, 0.22), bevel=0.015, segs=2, uv_scale=1.0)
            gw.bm_box(bm, (x, y + 0.14, 0.05), (0.2, 0.05, 0.08), uv_scale=1.0)
            gw.bm_cyl(bm, (x, y + 0.16, 0.05), (x, BLOCK_H, 0.05), 0.011, segs=8)

    p = pc.bm_obj("plant_lot_wall_packs", packs, [m["paint"]], parent=root, smooth_angle=30)
    pc.tint(p, C["bronze"])

    def lenses(bm):
        for x, y in spots:
            pc.bm_quad(bm, (x - 0.14, y - 0.12, 0.245), (x + 0.14, y - 0.12, 0.245), (x + 0.14, y + 0.06, 0.245), (x - 0.14, y + 0.06, 0.245))
            pc.bm_quad(bm, (x - 0.14, y - 0.131, 0.03), (x + 0.14, y - 0.131, 0.03), (x + 0.14, y - 0.131, 0.235), (x - 0.14, y - 0.131, 0.235))

    pc.bm_obj("plant_lot_wall_pack_lenses", lenses, [m["sodium"]], parent=root, smooth_angle=None)
    for k, (x, y) in enumerate(spots):
        pc.marker(f"plant_lot_wall_light_{k}", (x, y - 0.15, 0.4), 0.0, parent=root, extras={"kind": "hps_wall_pack", "watts": 150})
    # Vapor-tight "jelly jar" fixture under the canopy: cast guard and a glass globe, lamp Empty inside it.
    def jar(bm):
        gw.bm_cyl(bm, (0.0, 2.77, 0.62), (0.0, 2.73, 0.62), 0.07, segs=16)
        for a in range(4):
            ang = a * math.pi / 2
            gw.bm_cyl(bm, (0.06 * math.cos(ang), 2.73, 0.62 + 0.06 * math.sin(ang)),
                      (0.045 * math.cos(ang), 2.56, 0.62 + 0.045 * math.sin(ang)), 0.006, segs=6)
        gw.bm_lathe(bm, (0.0, 2.55, 0.62), (0, 1, 0), [(0.0, 0.0), (0.03, 0.0), (0.03, 0.012)], segs=12)

    jo = pc.bm_obj("plant_lot_door_light", jar, [m["paint"]], parent=root, smooth_angle=40)
    pc.tint(jo, C["bronze"])

    def globe(bm):
        gw.bm_lathe(bm, (0.0, 2.565, 0.62), (0, 1, 0), [(0.0, 0.0), (0.035, 0.01), (0.05, 0.07), (0.052, 0.13), (0.055, 0.165)], segs=16)

    pc.bm_obj("plant_lot_door_light_globe", globe, [m["warm_lens"]], parent=root, smooth_angle=50)
    pc.marker("plant_lot_door_light_lamp", (0.0, 2.64, 0.62), 0.0, parent=root, extras={"kind": "incandescent", "watts": 100})


def build_gas_and_fdc(m, root):
    gx = -5.8

    def gas(bm):
        gw.bm_cyl(bm, (gx, WALK_Y, 0.22), (gx, 0.55, 0.22), 0.03, segs=12)
        gw.bm_box(bm, (gx, 0.78, 0.2), (0.34, 0.42, 0.26), bevel=0.04, segs=3, uv_scale=1.0)
        gw.bm_tube(bm, [(gx + 0.17, 0.9, 0.2), (gx + 0.32, 0.9, 0.2), (gx + 0.40, 0.9, 0.12), (gx + 0.40, 0.9, -0.02)], 0.026, segs=12)
        gw.bm_lathe(bm, (gx - 0.28, 0.9, 0.2), (1, 0, 0), [(0.0, -0.06), (0.07, -0.05), (0.09, 0.0), (0.07, 0.05), (0.0, 0.06)], segs=16)
        gw.bm_tube(bm, [(gx - 0.17, 0.9, 0.2), (gx - 0.22, 0.9, 0.2)], 0.026, segs=12)
        gw.bm_cyl(bm, (gx - 0.28, 0.9, 0.2), (gx - 0.28, 0.6, 0.2), 0.026, segs=12)
        gw.bm_tube(bm, [(gx - 0.28, 0.6, 0.2), (gx - 0.28, 0.4, 0.2), (gx - 0.28, 0.4, 0.4), (gx - 0.28, WALK_Y, 0.4)], 0.03, segs=12)

    g = pc.bm_obj("plant_lot_gas_meter", gas, [m["paint"]], parent=root, smooth_angle=40)
    pc.tint(g, C["gas"], grime=lambda q: 0.8)
    bollards(m, root, "plant_lot_gas_bollards", [(gx - 0.55, 1.05), (gx + 0.55, 1.05)])

    def fdc(bm):
        fx = 2.7
        gw.bm_box(bm, (fx, 0.82, 0.02), (0.32, 0.22, 0.04), bevel=0.01, segs=1, uv_scale=1.0)
        for dx in (-0.085, 0.085):
            gw.bm_lathe(bm, (fx + dx, 0.82, 0.04), (0, 0, 1), [(0.05, 0.0), (0.045, 0.05), (0.052, 0.06), (0.052, 0.10), (0.0, 0.105)], segs=16)

    f = pc.bm_obj("plant_lot_fdc", fdc, [m["paint"]], parent=root, smooth_angle=40)
    pc.tint(f, pc.hexc("#9a7a3a"))
    t = pc.text_object("plant_lot_fdc_text", "FDC", 0.09, m["paint"], (2.7, 1.02, 0.005), (1, 0, 0), (0, 1, 0), depth=0.003, parent=root)
    pc.tint(t, C["red"])


def build_smoke_area(m, root):
    x0, x1 = SMOKE_PAD
    cx, cz = (x0 + x1) / 2, (SIDEWALK_Z + 2.0) / 2 + 0.6
    try:
        tbl = gw.import_ph_model("wooden_picnic_table", "plant_lot_picnic_table", res="1k", tex_size=512, loc=(cx, WALK_Y, cz), yaw_deg=94.0,
                                 scale=0.58)
        tbl.parent = root
        pc.marker("plant_lot_smoker_bench", (cx, WALK_Y, cz), 94.0, parent=root)
        pc.marker("plant_lot_coworker_smoker", (x0 + 0.8, WALK_Y, cz + 1.0), 160.0, parent=root)
    except Exception as exc:
        print("[lot] picnic table unavailable:", exc)
    try:
        can = gw.import_ph_model("metal_trash_can", "plant_lot_trash_can", res="1k", tex_size=512, loc=(x1 - 0.6, WALK_Y, 0.55), yaw_deg=30.0)
        can.parent = root
    except Exception as exc:
        print("[lot] trash can unavailable:", exc)

    def bucket(bm):
        bx, bz = x0 + 0.55, 0.45
        gw.bm_lathe(bm, (bx, WALK_Y, bz), (0, 1, 0), [(0.0, 0.0), (0.135, 0.0), (0.15, 0.36), (0.155, 0.37), (0.145, 0.37), (0.13, 0.01)], segs=24)

    b = pc.bm_obj("plant_lot_butt_bucket", bucket, [m["paint"]], parent=root, smooth_angle=40)
    pc.tint(b, pc.hexc("#2d4a7a"), grime=lambda q: 0.7)

    def sand(bm):
        bx, bz = x0 + 0.55, 0.45
        gw.bm_lathe(bm, (bx, WALK_Y + 0.27, bz), (0, 1, 0), [(0.0, 0.015), (0.13, 0.0)], segs=24)

    s = pc.bm_obj("plant_lot_butt_sand", sand, [m["concrete"]], parent=root, smooth_angle=None)
    pc.tint(s, pc.hexc("#8c7c62"))

    def butts(bm):
        rng = np.random.default_rng(25)
        bx, bz = x0 + 0.55, 0.45
        pts = [(bx + rng.normal(0, 0.05), WALK_Y + 0.285, bz + rng.normal(0, 0.05), 0.0) for _ in range(14)]
        pts += [(rng.uniform(x0 - 1.5, x1 + 1.0), WALK_Y + 0.004, rng.uniform(0.1, SIDEWALK_Z + 1.8), 0.0) for _ in range(22)]
        pts += [(rng.uniform(x0 - 1.0, x1), 0.004, SIDEWALK_Z + 2.15 + abs(rng.normal(0, 0.12)), 0.0) for _ in range(10)]
        for (x, y, z, _) in pts:
            a = rng.uniform(0, math.pi)
            d = (math.cos(a) * 0.016, 0.0, math.sin(a) * 0.016)
            gw.bm_cyl(bm, (x - d[0], y, z - d[2]), (x + d[0], y, z + d[2]), 0.0042, segs=6)

    bt = pc.bm_obj("plant_lot_cigarette_butts", butts, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(bt, pc.hexc("#c9a66b"))

    def cup(bm):
        gw.bm_lathe(bm, (cx + 0.3, WALK_Y + 0.765, cz - 0.15), (0, 1, 0), [(0.0, 0.0), (0.028, 0.0), (0.04, 0.11), (0.0405, 0.112), (0.0, 0.112)], segs=16)

    cp = pc.bm_obj("plant_lot_coffee_cup", cup, [m["paint"]], parent=root, smooth_angle=40)
    pc.tint(cp, C["white"])


def build_poles(m, root):
    """30 ft square steel poles on round concrete bases with shoebox HPS heads (twin heads mid-lot)."""
    seam = ROW_B[1]
    poles = [(STALL_X0 + k * STALL_W, seam, 2) for k in (4, 13, 22, 31)] + [(x, ROW_D[1] + 1.1, 1) for x in (-30.0, -4.0, 22.0)]
    H = 8.4

    def steel(bm):
        for x, z, heads in poles:
            gw.bm_box(bm, (x, 0.76 + 0.03, z), (0.32, 0.06, 0.32), uv_scale=1.0)
            gw.bm_box(bm, (x, (0.82 + H) / 2, z), (0.127, H - 0.82, 0.127), uv_scale=1.0)
            dirs = [(0, 1), (0, -1)] if heads == 2 else [(0, -1)]
            for dx, dz in dirs:
                ax, az = x + dx * 1.2, z + dz * 1.2
                gw.bm_box(bm, ((x + ax) / 2, H - 0.12, (z + az) / 2), (0.09 if dz else 1.2, 0.09, 1.2 if dz else 0.09), uv_scale=1.0)
                gw.bm_box(bm, (ax, H - 0.12, az + dz * 0.25), (0.46, 0.2, 0.66), bevel=0.02, segs=1, uv_scale=1.0)

    s = pc.bm_obj("plant_lot_poles", steel, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(s, C["bronze"], grime=lambda q: 0.9)

    def bases(bm):
        for x, z, _ in poles:
            gw.bm_cyl(bm, (x, -0.05, z), (x, 0.76, z), 0.31, segs=24, uv_scale=1.0)

    b = pc.bm_obj("plant_lot_pole_bases", bases, [m["concrete"]], parent=root, smooth_angle=40)
    pc.tint(b, C["concrete"], grime=lambda q: 0.78 + 0.22 * np.clip(q[:, 1] / 0.76, 0, 1))

    def lenses(bm):
        for x, z, heads in poles:
            dirs = [(0, 1), (0, -1)] if heads == 2 else [(0, -1)]
            for dx, dz in dirs:
                ax, az = x + dx * 1.2, z + dz * 1.2 + dz * 0.25
                pc.bm_quad(bm, (ax - 0.2, H - 0.222, az - 0.3), (ax + 0.2, H - 0.222, az - 0.3), (ax + 0.2, H - 0.222, az + 0.3), (ax - 0.2, H - 0.222, az + 0.3))

    pc.bm_obj("plant_lot_pole_lenses", lenses, [m["sodium"]], parent=root, smooth_angle=None)
    k = 0
    for x, z, heads in poles:
        dirs = [(0, 1), (0, -1)] if heads == 2 else [(0, -1)]
        for dx, dz in dirs:
            pc.marker(f"plant_lot_pole_light_{k}", (x, H - 0.25, z + dz * 1.45), 0.0, parent=root,
                      extras={"kind": "hps_shoebox", "watts": 400, "aimZ": dz})
            k += 1
    return poles


def build_fence_and_beyond(m, root):
    runs = [((FENCE_X, 0.0), (FENCE_X, FENCE_Z)), ((FENCE_X, FENCE_Z), (DRIVE_X[0], FENCE_Z)), ((DRIVE_X[1], FENCE_Z), (60.0, FENCE_Z))]
    H = 1.83

    def posts(bm):
        for (x0, z0), (x1, z1) in runs:
            L = math.hypot(x1 - x0, z1 - z0)
            n = max(1, int(L / 3.05))
            for i in range(n + 1):
                t = i / n
                x, z = x0 + (x1 - x0) * t, z0 + (z1 - z0) * t
                gw.bm_cyl(bm, (x, -0.1, z), (x, H + 0.05, z), 0.03 if 0 < i < n else 0.045, segs=8)
                # Barbed wire arm, angled out of the lot.
                ox, oz = (-(z1 - z0) / L, (x1 - x0) / L)
                gw.bm_cyl(bm, (x, H, z), (x + ox * 0.3, H + 0.3, z + oz * 0.3), 0.012, segs=6)
            gw.bm_cyl(bm, (x0, H, z0), (x1, H, z1), 0.021, segs=8)
            ox, oz = (-(z1 - z0) / L, (x1 - x0) / L)
            for k in range(3):
                d = 0.1 * (k + 1)
                gw.bm_cyl(bm, (x0 + ox * d, H + d, z0 + oz * d), (x1 + ox * d, H + d, z1 + oz * d), 0.003, segs=4)

    p = pc.bm_obj("plant_lot_fence_posts", posts, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(p, C["galv"], grime=lambda q: 0.8)

    def fabric(bm):
        for (x0, z0), (x1, z1) in runs:
            f = pc.bm_quad(bm, (x0, 0.04, z0), (x1, 0.04, z1), (x1, H, z1), (x0, H, z0), uv_scale=1 / 0.072)

    pc.bm_obj("plant_lot_fence_fabric", fabric, [m["chainlink"]], parent=root, smooth_angle=None)

    def grass(bm):
        y = -0.03
        for (xa, xb, za, zb) in ((LOT_X0 - 6, LOT_X1 + 20, LOT_Z1, 50.0), (LOT_X0 - 6, LOT_X0, 0.0, LOT_Z1), (-160.0, LOT_X0 - 6, -30.0, 50.0),
                                 (LOT_X1 + 20, 180.0, -30.0, 50.0), (LOT_X1, LOT_X1 + 20, -30.0, LOT_Z1), (-160.0, 180.0, 57.5, 100.0)):
            pc.bm_quad(bm, (xa, y, zb), (xb, y, zb), (xb, y, za), (xa, y, za), uv_scale=1 / 3.0)

    g = pc.bm_obj("plant_lot_grass", grass, [m["grass"]], parent=root, smooth_angle=None)
    pc.tint(g, (0.55, 0.55, 0.5), grime=lambda q: 0.75 + 0.25 * np.sin(q[:, 0] * 0.11) * np.sin(q[:, 2] * 0.17))

    def road(bm):
        pc.bm_quad(bm, (-160.0, -0.01, 57.5), (180.0, -0.01, 57.5), (180.0, -0.01, 50.0), (-160.0, -0.01, 50.0), uv_scale=1 / 2.6)
        pc.bm_quad(bm, (DRIVE_X[0], 0.0, 50.0), (DRIVE_X[1], 0.0, 50.0), (DRIVE_X[1], 0.0, LOT_Z1), (DRIVE_X[0], 0.0, LOT_Z1), uv_scale=1 / 2.6)

    r = pc.bm_obj("plant_lot_road", road, [m["asphalt"]], parent=root, smooth_angle=None)
    pc.tint(r, (0.7, 0.7, 0.7))

    def road_lines(bm):
        x = -160.0
        while x < 180.0:
            pc.bm_strip_on_ground(bm, (x, 53.65), (x + 3.0, 53.65), 0.1, 0.0, uv_len=0.9)
            x += 9.0

    rl = pc.bm_obj("plant_lot_road_lines", road_lines, [m["line"]], parent=root, smooth_angle=None)
    pc.tint(rl, C["line"])

    # Wood utility poles along the far side of the road with three sagging conductors.
    def poles(bm):
        xs = np.arange(-150.0, 175.0, 42.0)
        for x in xs:
            gw.bm_cyl(bm, (x, -0.5, 59.5), (x, 11.0, 59.5), 0.14, segs=10, radius2=0.11)
            gw.bm_box(bm, (x, 10.4, 59.5), (0.1, 0.1, 2.4), uv_scale=1.0)
        for off in (-1.05, 0.0, 1.05):
            for xa, xb in zip(xs[:-1], xs[1:]):
                gw.bm_tube(bm, gw.sag_curve((xa, 10.5, 59.5 + off), (xb, 10.5, 59.5 + off), 0.7, n=10), 0.008, segs=4)

    up = pc.bm_obj("plant_lot_utility_poles", poles, [m["paint"]], parent=root, smooth_angle=30)
    pc.tint(up, pc.hexc("#3d3226"))

    build_tree_lines(m, root)

    def far_buildings(bm):
        for (bx, bz, w, d, h) in ((120.0, 150.0, 60.0, 30.0, 9.0), (-110.0, 135.0, 45.0, 25.0, 7.0)):
            gw.bm_box(bm, (bx, h / 2, bz), (w, h, d), uv_scale=1.0)

    fb = pc.bm_obj("plant_lot_far_buildings", far_buildings, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(fb, pc.hexc("#8a8a84"))


# October in Michigan: maples turning red and orange, ash and poplar yellow, oaks still green-brown.


# ---------------------------------------------------------------------------
# Grime: one decal atlas (sRGB with alpha) on thin quads over the walls, sidewalk and lot
# ---------------------------------------------------------------------------
GRIME_N = 1024
# Tiles as (x, y, w, h) in atlas pixels, y down from the top.
GRIME_TILES = {
    "rust": [(k * 128, 0, 128, 512) for k in range(4)],
    "water": [(512 + k * 128, 0, 128, 512) for k in range(2)],
    "efflor": [(768 + k * 128, 0, 128, 512) for k in range(2)],
    "fasteners": [(0, 512, 1024, 128)],
    "tire": [(0, 640, 256, 256), (256, 640, 256, 256)],
    "gum": [(512, 640, 256, 256)],
    "stain": [(768, 640, 256, 256)],
    "dent": [(0, 896, 256, 128)],
    "weeds": [(256 + k * 256, 896, 256, 128) for k in range(2)],
    "ao": [(768, 896, 256, 128)],
}


def _srgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=np.float32)


def _streaky(rng, h, w, stretch=8):
    """Noise stretched downward, for run-off."""
    f = gw.fbm((max(4, h // stretch), w), max(4, w // 6), int(rng.integers(0, 10000)), 3)
    return np.repeat(f, stretch, axis=0)[:h]


def grime_atlas_image():
    rng = np.random.default_rng(2024)
    N = GRIME_N
    img = np.zeros((N, N, 3), dtype=np.float32)
    al = np.zeros((N, N), dtype=np.float32)

    def put(tile, rgb, a):
        x, y, w, h = tile
        img[y:y + h, x:x + w] = rgb
        al[y:y + h, x:x + w] = np.clip(a, 0, 1)

    for t in GRIME_TILES["rust"]:
        w, h = t[2], t[3]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        f = yy / h
        ph = rng.uniform(0, 6.28)
        cx = w / 2 + 5 * np.sin(yy * 0.02 + ph)
        width = 2.5 + rng.uniform(14, 26) * f ** 0.7
        noise = _streaky(rng, h, w)
        a = np.exp(-((xx - cx) / width) ** 2) * (1 - f) ** rng.uniform(0.8, 1.6) * (0.55 + 0.45 * noise)
        for j in range(int(rng.integers(1, 4))):
            dx = rng.normal(0, 8)
            L = rng.uniform(0.4, 0.95)
            a = np.maximum(a, np.exp(-((xx - cx - dx) / 1.6) ** 2) * np.clip(1 - f / L, 0, 1) * 0.7)
        mix = gw.fbm((h, w), 20, int(rng.integers(0, 9999)), 2)[..., None]
        rgb = _srgb("#5e3319") * (1 - mix) + _srgb("#93582a") * mix
        put(t, rgb, a)
    for t in GRIME_TILES["water"]:
        w, h = t[2], t[3]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        f = yy / h
        edge = np.clip(np.minimum(xx, w - 1 - xx) / (w * 0.3), 0, 1)
        a = edge * (1 - f) ** 0.9 * (0.3 + 0.7 * _streaky(rng, h, w, 16)) * 0.62
        put(t, np.broadcast_to(_srgb("#26281f"), (h, w, 3)), a)
    for t in GRIME_TILES["efflor"]:
        w, h = t[2], t[3]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        f = yy / h
        edge = np.clip(np.minimum(xx, w - 1 - xx) / (w * 0.25), 0, 1)
        n = gw.fbm((h, w), 18, int(rng.integers(0, 9999)), 4)
        tide = np.clip((f - 0.35 - 0.25 * n) * 6, 0, 1)
        a = edge * tide * np.clip(n * 1.6 - 0.25, 0, 1) * 0.45
        put(t, np.broadcast_to(_srgb("#e4dfd2"), (h, w, 3)), a)
    # Fastener row: ten hex-head screws with washers, a rust bleed under some.
    t = GRIME_TILES["fasteners"][0]
    rgb = np.zeros((t[3], t[2], 3), dtype=np.float32)
    a = np.zeros((t[3], t[2]), dtype=np.float32)
    for k in range(10):
        cx = 51.2 + k * 102.4
        if rng.random() < 0.55:
            yy, xx = np.mgrid[0:t[3], 0:t[2]].astype(np.float32)
            bleed = np.exp(-((xx - cx) / rng.uniform(3, 7)) ** 2) * np.clip(1 - (yy - 24) / rng.uniform(40, 100), 0, 1) * (yy > 24) * 0.7
            rgb = rgb * (1 - bleed[..., None]) + _srgb("#6e3d1f") * bleed[..., None]
            a = np.maximum(a, bleed)
        _stamp_disc(rgb, a, cx, 24, 7.5, _srgb("#7d7a72"))
        _stamp_disc(rgb, a, cx, 24, 4.5, _srgb("#4b4842") * rng.uniform(0.8, 1.2))
    put(t, rgb, a)
    for t in GRIME_TILES["tire"]:
        w, h = t[2], t[3]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        r0 = rng.uniform(260, 420)
        d = np.hypot(xx - (w / 2 - r0 * 0.9), yy - h * 1.05)
        a = np.zeros((h, w), dtype=np.float32)
        for off in (0.0, 46.0):
            a = np.maximum(a, np.exp(-((d - r0 - off) / 7.0) ** 2))
        n = gw.fbm((h, w), 12, int(rng.integers(0, 9999)), 3)
        a *= np.clip(n * 1.8 - 0.3, 0, 1) * np.clip(np.minimum(xx, w - 1 - xx) / 30, 0, 1) * np.clip(np.minimum(yy, h - 1 - yy) / 30, 0, 1) * 0.35
        put(t, np.broadcast_to(_srgb("#111110"), (h, w, 3)), a)
    # Gum and cigarette butts.
    t = GRIME_TILES["gum"][0]
    rgb = np.zeros((t[3], t[2], 3), dtype=np.float32)
    a = np.zeros((t[3], t[2]), dtype=np.float32)
    for j in range(30):
        _stamp_disc(rgb, a, rng.uniform(10, 246), rng.uniform(10, 246), rng.uniform(2.5, 6.5), _srgb("#34322f") * rng.uniform(0.8, 1.4), alpha=0.9)
    for j in range(9):
        x, y, ang = rng.uniform(20, 236), rng.uniform(20, 236), rng.uniform(0, 6.28)
        dx, dy = math.cos(ang), math.sin(ang)
        _stamp_segment(rgb, a, x, y, x + dx * 9, y + dy * 9, 4.5, 4.5, _srgb("#b88d55"))
        _stamp_segment(rgb, a, x + dx * 9, y + dy * 9, x + dx * 9 + dx * rng.uniform(4, 14), y + dy * 9 + dy * rng.uniform(4, 14), 4.2, 4.2, _srgb("#d8d3c8"))
    put(t, rgb, a)
    t = GRIME_TILES["stain"][0]
    w, h = t[2], t[3]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n = gw.fbm((h, w), 30, int(rng.integers(0, 9999)), 4)
    r = np.hypot(xx - w / 2, yy - h / 2) / (w * 0.36)
    a = np.clip((1 - r - 0.35 * (n - 0.5)) * 3, 0, 1) * (0.2 + 0.25 * n)
    ring = np.exp(-((1 - r - 0.35 * (n - 0.5) - 0.04) / 0.03) ** 2) * 0.25
    put(t, np.broadcast_to(_srgb("#3e372d"), (h, w, 3)), np.maximum(a, ring))
    # A dent: shadow on the lower half of an ellipse, a highlight on its upper rim.
    t = GRIME_TILES["dent"][0]
    w, h = t[2], t[3]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    e = np.hypot((xx - w / 2) / (w * 0.42), (yy - h / 2) / (h * 0.36))
    inside = np.clip(1 - e, 0, 1)
    dark = inside ** 0.6 * np.clip((yy - h * 0.4) / (h * 0.4), 0, 1) * 0.45
    light = np.exp(-((e - 0.9) / 0.1) ** 2) * np.clip((h * 0.45 - yy) / (h * 0.3), 0, 1) * 0.3
    rgb = np.where(dark[..., None] >= light[..., None], 0.0, 1.0) * np.ones((h, w, 3), dtype=np.float32)
    put(t, rgb, np.maximum(dark, light))
    # Weed tufts, October: browning grass blades, a few still green.
    for t in GRIME_TILES["weeds"]:
        w, h = t[2], t[3]
        rgb = np.zeros((h, w, 3), dtype=np.float32)
        a = np.zeros((h, w), dtype=np.float32)
        cols = [_srgb(c) for c in ("#6b6a33", "#8a7d45", "#9c8a55", "#56602c", "#7a6a3a")]
        for j in range(int(rng.integers(26, 44))):
            x0 = w / 2 + rng.normal(0, w * 0.15)
            L = rng.uniform(0.35, 0.95) * h
            ang = rng.normal(0, 0.45)
            bend = rng.normal(0, 0.5)
            x, y = x0, h - 1
            steps = 6
            for k in range(steps):
                a_k = ang + bend * k / steps
                nx, ny = x + math.sin(a_k) * L / steps, y - math.cos(a_k) * L / steps
                _stamp_segment(rgb, a, x, y, nx, ny, 3.2 * (1 - k / steps) + 0.8, 3.2 * (1 - (k + 1) / steps) + 0.8, cols[j % len(cols)] * rng.uniform(0.75, 1.1))
                x, y = nx, ny
        put(t, rgb, a)
    # Contact shadow under a car, its length along u: a soft rounded box, darker under the four tires.
    t = GRIME_TILES["ao"][0]
    w, h = t[2], t[3]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = (xx + 0.5) / w * 2 - 1, (yy + 0.5) / h * 2 - 1
    d = (np.abs(u / 0.8) ** 4 + np.abs(v / 0.72) ** 4) ** 0.25
    a = 0.62 * np.clip((1.25 - d) / 0.55, 0, 1) ** 1.5
    for (wu, wv) in ((-0.58, -0.62), (-0.58, 0.62), (0.58, -0.62), (0.58, 0.62)):
        a = np.maximum(a, 0.85 * np.exp(-(((u - wu) / 0.09) ** 2 + ((v - wv) / 0.2) ** 2)))
    put(t, np.zeros((h, w, 3), dtype=np.float32), a)
    rgba = np.concatenate([img, al[..., None]], -1)
    return rgba[::-1].copy()


def _tile_uv(tile):
    x, y, w, h = tile
    N = GRIME_N
    return x / N, 1 - (y + h) / N, (x + w) / N, 1 - y / N


def build_grime(m, root):
    """Rust streaks and fastener rows on the siding, mildew under the eave, dents low on the panels, efflorescence on
    the block, tire marks in the aisles, stains, gum and butts on the walk, weeds in the joints, a faded stencil."""
    rng = np.random.default_rng(1017)
    img = gw.np_image("pl_grime_color", grime_atlas_image())
    decal = gw.pbr_material("pl_grime_decal", color=img, roughness=0.85, alpha=True)
    weeds_mat = gw.pbr_material("pl_weeds_cutout", color=img, roughness=0.9, alpha=True, double_sided=True)
    V, T, UV = [], [], []

    def quad(corners, tile, flip_u=False):
        u0, v0, u1, v1 = _tile_uv(tile)
        if flip_u:
            u0, u1 = u1, u0
        b = len(V)
        V.extend(corners)
        UV.extend([(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
        T.extend([(b, b + 1, b + 2), (b, b + 2, b + 3)])

    def wall(x0, x1, y0, y1, z, tile, flip_u=False):
        quad([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], tile, flip_u)

    def ground(cx, cz, sx, sz, ang, y, tile):
        c, s_ = math.cos(ang), math.sin(ang)
        pts = []
        for (u, v) in ((-1, 1), (1, 1), (1, -1), (-1, -1)):
            px, pz = u * sx / 2, v * sz / 2
            pts.append((cx + px * c - pz * s_, y, cz + px * s_ + pz * c))
        quad(pts, tile)

    pitch = 0.3048
    n_ribs = int((FX1 - FX0) / pitch)
    def on_door(x0, x1, y0):
        return (OHD_X0 - 0.2 < x1 and x0 < OHD_X1 + 0.2 and y0 < OHD_H + 0.3)
    # Fastener rows on the girts, a short way above each girt line, screws on the flats.
    for gy in (3.4, 6.2, 8.6, 11.15):
        k = 0
        while k < n_ribs - 10:
            x0 = FX0 + k * pitch - pitch / 2
            if not on_door(x0, x0 + 10 * pitch, gy - 0.3):
                wall(x0, x0 + 10 * pitch, gy - 0.3, gy + 0.08, 0.0035, GRIME_TILES["fasteners"][0])
            k += 10
    # Rust streaks from fasteners, longest under the girts nearest the eave.
    for j in range(150):
        gy = float(rng.choice([3.4, 6.2, 8.6, 11.15]))
        x = FX0 + int(rng.integers(1, n_ribs - 1)) * pitch
        L = rng.uniform(0.6, 2.6) * (1.3 if gy > 8 else 1.0)
        wdt = rng.uniform(0.1, 0.18)
        y1 = gy + 0.04
        y0 = max(y1 - L, BLOCK_H + 0.05)
        if on_door(x - wdt, x + wdt, y0) or (8.65 < y1 < 9.8):
            continue
        wall(x - wdt / 2, x + wdt / 2, y0, y1, 0.004, GRIME_TILES["rust"][j % 4])
    # Mildew and soot washing down from the eave and the wall packs.
    x = FX0 + rng.uniform(0, 2)
    while x < FX1 - 1:
        wdt = rng.uniform(0.6, 1.4)
        L = rng.uniform(1.2, 3.6)
        wall(x, x + wdt, EAVE - L, EAVE - 0.02, 0.0045, GRIME_TILES["water"][int(rng.integers(0, 2))], rng.random() < 0.5)
        x += rng.uniform(1.5, 6.0)
    # Dents low on the panels, mostly beside the overhead door where forks and mirrors hit.
    for j in range(9):
        x = rng.uniform(OHD_X0 - 6, OHD_X1 + 6) if j < 5 else rng.uniform(FX0 + 2, FX1 - 2)
        if OHD_X0 - 0.3 < x < OHD_X1 + 0.3:
            x = OHD_X1 + rng.uniform(0.5, 3)
        wdt = rng.uniform(0.35, 0.7)
        y = rng.uniform(BLOCK_H + 0.15, 3.3)
        wall(x - wdt / 2, x + wdt / 2, y - wdt * 0.25, y + wdt * 0.25, 0.04, GRIME_TILES["dent"][0])
    # Efflorescence and water stains on the block: under the downspouts, and a few elsewhere.
    spots = [(dx + rng.normal(0, 0.3), rng.uniform(1.0, 1.8)) for dx in DOWNSPOUTS] + [(rng.uniform(FX0 + 1, FX1 - 1), rng.uniform(0.6, 1.3)) for _ in range(10)]
    for (x, wdt) in spots:
        if -1.2 < x < 1.2 or OHD_X0 - 0.5 < x < OHD_X1 + 0.5:
            continue
        H = rng.uniform(0.7, 1.9)
        wall(x - wdt / 2, x + wdt / 2, 0.0, H, 0.004, GRIME_TILES["efflor"][int(rng.integers(0, 2))], rng.random() < 0.5)
        if rng.random() < 0.6:
            wall(x - wdt * 0.35, x + wdt * 0.35, BLOCK_H - rng.uniform(0.8, 1.6), BLOCK_H, 0.0045, GRIME_TILES["water"][int(rng.integers(0, 2))])
    # Tire marks in the aisles and the drive lane.
    for (za, zb) in ((ROW_A[1], ROW_B[0]), (ROW_C[1], ROW_D[0])):
        for j in range(9):
            cx, cz = rng.uniform(LOT_X0 + 4, LOT_X1 - 4), rng.uniform(za + 1, zb - 1)
            y = float(ground_height(np.array([cx]), np.array([cz]))[0]) + 0.009
            sz = rng.uniform(2.5, 4.0)
            ground(cx, cz, sz, sz, rng.uniform(0, 6.28), y, GRIME_TILES["tire"][j % 2])
    for j in range(5):
        cx, cz = rng.uniform(DRIVE_X[0] + 1, DRIVE_X[1] - 1), rng.uniform(ROW_D[1], FENCE_Z - 1)
        ground(cx, cz, 3.0, 3.0, rng.uniform(0, 6.28), 0.009, GRIME_TILES["tire"][j % 2])
    # The walk: stains along its length, gum and butts thickest at the door and the smokers' pad.
    for j in range(16):
        cx, cz = rng.uniform(FX0 + 1, LOT_X1 - 1), rng.uniform(0.4, SIDEWALK_Z - 0.4)
        sz = rng.uniform(0.7, 1.6)
        ground(cx, cz, sz, sz * rng.uniform(0.7, 1.0), rng.uniform(0, 6.28), WALK_Y + 0.004, GRIME_TILES["stain"][0])
    for (cx, cz, sz) in ((-0.9, 1.3, 1.0), (0.8, 0.9, 0.9), (1.9, 1.7, 0.8), (-2.2, 1.0, 0.8), (sum(SMOKE_PAD) / 2, SIDEWALK_Z + 1.0, 1.2),
                         (SMOKE_PAD[0] + 0.8, 1.6, 0.9), (SMOKE_PAD[1] - 0.7, SIDEWALK_Z + 1.4, 0.9), (-6.0, 1.2, 0.8)):
        ground(cx, cz, sz, sz, rng.uniform(0, 6.28), WALK_Y + 0.005, GRIME_TILES["gum"][0])
    obj_v = np.array(V, dtype=np.float32)
    me = gw.mesh_from_arrays("plant_lot_grime", np.stack([obj_v[:, 0], -obj_v[:, 2], obj_v[:, 1]], 1), np.array(T, dtype=np.int32),
                             uvs=np.array(UV, dtype=np.float32), smooth=False)
    me.materials.append(decal)
    gw.link(bpy.data.objects.new("plant_lot_grime", me), root)

    # Weeds: in the joint between the wall and the walk, along the curb, and around the fence posts and wheel stops.
    V, T, UV = [], [], []
    tufts = []
    x = FX0 + 0.3
    while x < LOT_X1 - 0.3:
        if not (-1.0 < x < 1.0):
            tufts.append((x, WALK_Y, 0.04))
        x += rng.uniform(0.8, 4.5)
    x = LOT_X0 + 0.5
    while x < LOT_X1 - 0.5:
        if not (-1.7 < x < 1.7):
            tufts.append((x, 0.0, SIDEWALK_Z + 0.06))
        x += rng.uniform(1.2, 6.0)
    for j in range(30):
        tufts.append((rng.uniform(FENCE_X + 2, LOT_X1), 0.0, FENCE_Z - rng.uniform(0.1, 0.5)))
    for (x, y, z) in tufts:
        wdt = rng.uniform(0.22, 0.5)
        hgt = wdt * rng.uniform(0.4, 0.75)
        tile = GRIME_TILES["weeds"][int(rng.integers(0, 2))]
        a0 = rng.uniform(0, math.pi)
        for a in (a0, a0 + math.pi / 2):
            dx, dz = math.cos(a) * wdt / 2, math.sin(a) * wdt / 2
            quad([(x - dx, y - 0.01, z - dz), (x + dx, y - 0.01, z + dz), (x + dx, y + hgt, z + dz), (x - dx, y + hgt, z - dz)], tile)
    obj_v = np.array(V, dtype=np.float32)
    me = gw.mesh_from_arrays("plant_lot_weeds", np.stack([obj_v[:, 0], -obj_v[:, 2], obj_v[:, 1]], 1), np.array(T, dtype=np.int32),
                             uvs=np.array(UV, dtype=np.float32), smooth=False)
    me.materials.append(weeds_mat)
    gw.link(bpy.data.objects.new("plant_lot_weeds", me), root)

    # A faded stencil on the block beside the overhead door.
    txt = pc.text_object("plant_lot_wall_stencil", "KEEP CLEAR", 0.34, m["line"], (OHD_X1 + 1.6, 1.25, 0.004), (1, 0, 0), (0, 1, 0),
                         align="CENTER", parent=root)
    pc.tint(txt, C["yellow"], grime=lambda q: 0.55)
    return decal


def build_car_shadows(decal, player, cars, root):
    """A soft contact shadow under every car, one mesh per car set (the runtime shows the one for the time of day);
    the player's car is in both."""
    u0, v0, u1, v1 = _tile_uv(GRIME_TILES["ao"][0])
    for set_name in ("night", "morning"):
        V, T, UV = [], [], []
        spots = [(player[0], player[1], 0.0, 4.75, 1.8)]
        for c in cars:
            if set_name in c["sets"]:
                L, W = (4.75, 1.8) if c["class"] == "alder" else CAR_CLASSES[c["class"]][:2]
                spots.append((c["pos"][0], c["pos"][2], c["yawDeg"], L, W))
        for (x, z, yaw, L, W) in spots:
            a = math.radians(yaw)
            ca, sa = math.cos(a), math.sin(a)
            hl, hw = L / 2 + 0.3, W / 2 + 0.3
            y = float(ground_height(np.array([x]), np.array([z]))[0]) + 0.01
            b = len(V)
            # Local (across, along): u runs along the car's length.
            for (px, pz, uu, vv) in ((-hw, -hl, u0, v0), (-hw, hl, u1, v0), (hw, hl, u1, v1), (hw, -hl, u0, v1)):
                V.append((x + px * ca + pz * sa, y, z - px * sa + pz * ca))
                UV.append((uu, vv))
            T += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
        Va = np.array(V, dtype=np.float32)
        name = f"plant_lot_car_shadows_{set_name}"
        me = gw.mesh_from_arrays(name, np.stack([Va[:, 0], -Va[:, 2], Va[:, 1]], 1), np.array(T, dtype=np.int32),
                                 uvs=np.array(UV, dtype=np.float32), smooth=False)
        me.materials.append(decal)
        gw.link(bpy.data.objects.new(name, me), root)


TREE_TILE = 512
TREE_KINDS = ["maple", "oak", "yellow", "mixed", "thinning", "bare", "spruce", "brush"]
BARK = np.array(pc.hexc("#3b332b"), dtype=np.float32)
LEAF_PALETTES = {
    "maple": ["#9c2f1f", "#b4441f", "#c0661e", "#7d2a1c", "#a85a24"],
    "oak": ["#7a5a2e", "#6b4f2a", "#8a6a34", "#5e5a30", "#73532b"],
    "yellow": ["#c9a227", "#b58f24", "#d2b03a", "#9c8a2e", "#a9952f"],
    "mixed": ["#6f7a33", "#8a7b2e", "#b0662a", "#5d6a30", "#9c8530"],
    "thinning": ["#a87a2c", "#8e5e26", "#b9942f", "#7d6a2c"],
    "brush": ["#6b5a2e", "#5c5a30", "#7a4e2a", "#4f5530", "#8a6a2c", "#3f4a2c"],
}


def _stamp_disc(img, a, cx, cy, r, col, alpha=1.0):
    h, w = a.shape
    x0, x1 = int(max(0, cx - r - 1)), int(min(w, cx + r + 2))
    y0, y1 = int(max(0, cy - r - 1)), int(min(h, cy + r + 2))
    if x0 >= x1 or y0 >= y1:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1]
    cov = np.clip(r + 0.5 - np.hypot(xx - cx, yy - cy), 0, 1) * alpha
    img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - cov[:, :, None]) + col * cov[:, :, None]
    a[y0:y1, x0:x1] = np.maximum(a[y0:y1, x0:x1], cov)


def _stamp_segment(img, a, x0, y0, x1, y1, w0, w1, col):
    h, w = a.shape
    r = max(w0, w1) / 2 + 1
    bx0, bx1 = int(max(0, min(x0, x1) - r)), int(min(w, max(x0, x1) + r + 1))
    by0, by1 = int(max(0, min(y0, y1) - r)), int(min(h, max(y0, y1) + r + 1))
    if bx0 >= bx1 or by0 >= by1:
        return
    yy, xx = np.mgrid[by0:by1, bx0:bx1].astype(np.float32)
    dx, dy = x1 - x0, y1 - y0
    L2 = max(dx * dx + dy * dy, 1e-6)
    t = np.clip(((xx - x0) * dx + (yy - y0) * dy) / L2, 0, 1)
    d = np.hypot(xx - (x0 + t * dx), yy - (y0 + t * dy))
    half = (w0 + (w1 - w0) * t) / 2
    cov = np.clip(half + 0.5 - d, 0, 1)
    shade = 0.8 + 0.4 * np.clip((xx - (x0 + t * dx)) / np.maximum(half, 0.5), -1, 1)[..., None] * 0.5
    img[by0:by1, bx0:bx1] = img[by0:by1, bx0:bx1] * (1 - cov[:, :, None]) + (col * shade) * cov[:, :, None]
    a[by0:by1, bx0:bx1] = np.maximum(a[by0:by1, bx0:bx1], cov)


def tree_tile(kind, rng, n=TREE_TILE):
    """One tree on a transparent tile, trunk at the bottom center: recursive branches, then leaf clusters (none on
    the bare tree, few on the thinning one); spruces are whorls of dark needles."""
    img = np.zeros((n, n, 3), dtype=np.float32)
    a = np.zeros((n, n), dtype=np.float32)
    tips = []
    if kind == "spruce":
        _stamp_segment(img, a, n / 2, n - 1, n / 2, n * 0.04, 10, 2, BARK)
        for k in range(46):
            f = k / 45.0
            y = n * (0.92 - 0.86 * f)
            half = n * 0.30 * (1 - f) ** 0.9 + 4
            for s in (-1, 1):
                for j in range(14):
                    u = rng.uniform(0.1, 1.0)
                    x = n / 2 + s * half * u
                    yy = y + half * 0.25 * u + rng.normal(0, 3)
                    col = np.array(pc.hexc("#26331f"), dtype=np.float32) * rng.uniform(0.7, 1.25) * (0.75 + 0.35 * (1 - u))
                    _stamp_disc(img, a, x, yy, rng.uniform(2.0, 4.5), col)
        return img, a
    if kind == "brush":
        # Dense brush to the ground: stems, then leaves filling below an irregular top edge.
        pal = [np.array(pc.hexc(c), dtype=np.float32) for c in LEAF_PALETTES["brush"]]
        for j in range(26):
            x = rng.uniform(0.08, 0.92) * n
            _stamp_segment(img, a, x, n - 1, x + rng.normal(0, 14), n * rng.uniform(0.75, 0.9), 3, 1.5, BARK)
        ph = rng.uniform(0, 6.28, 3)
        for j in range(5200):
            u = rng.uniform(0.02, 0.98)
            top = n * (0.4 + 0.1 * math.sin(u * 7 + ph[0]) + 0.06 * math.sin(u * 17 + ph[1]) + 0.25 * (abs(u - 0.5) * 2) ** 2)
            y = rng.uniform(top, n - 1)
            col = pal[int(rng.integers(0, len(pal)))] * rng.uniform(0.6, 1.1) * (0.6 + 0.4 * (1 - (y - top) / max(n - top, 1)))
            _stamp_disc(img, a, u * n, y, rng.uniform(2.0, 5.0), col)
        return img, a
    # Lay the branches out first, then scale the tree to fit its tile and draw it.
    segs = []
    def grow(x, y, ang, length, width, depth):
        x1, y1 = x + math.sin(ang) * length, y - math.cos(ang) * length
        segs.append((x, y, x1, y1, width, width * 0.68))
        if depth == 0 or length < 5:
            tips.append((x1, y1))
            return
        kids = 2 if rng.random() < 0.55 else 3
        for i in range(kids):
            da = rng.uniform(0.22, 0.5) * (1 if i % 2 == 0 else -1) + rng.normal(0, 0.1)
            grow(x1, y1, ang * 0.75 + da, length * rng.uniform(0.68, 0.82), width * 0.68, depth - 1)
        # Leaves along the inner branches as well as at the tips, so the crown is full, not a shell.
        if depth <= 4:
            tips.append((x1, y1))
            tips.append(((x + x1) / 2, (y + y1) / 2))
    trunk_h = n * 0.08
    segs.append((n / 2, n - 1, n / 2 + rng.normal(0, 3), n - 1 - trunk_h, 16, 11))
    grow(segs[0][2], segs[0][3], rng.normal(0, 0.06), n * 0.2, 11, 6)
    leafy = kind != "bare"
    margin = n * (0.07 if leafy else 0.01)
    xs = [p for sg in segs for p in (sg[0], sg[2])]
    ys = [p for sg in segs for p in (sg[1], sg[3])]
    half = max(n / 2 - min(xs), max(xs) - n / 2) + margin
    height = (n - 1) - min(ys) + margin
    k = min(1.0, (n * 0.48) / half, (n * 0.97) / height)
    sx = lambda x: n / 2 + (x - n / 2) * k
    sy = lambda y: (n - 1) - ((n - 1) - y) * k
    for (x0, y0, x1, y1, w0, w1) in segs:
        _stamp_segment(img, a, sx(x0), sy(y0), sx(x1), sy(y1), max(1.2, w0 * k), max(1.0, w1 * k), BARK * rng.uniform(0.85, 1.15))
    if not leafy:
        return img, a
    pal = [np.array(pc.hexc(c), dtype=np.float32) for c in LEAF_PALETTES[kind]]
    cx = n / 2
    per_tip = 7 if kind != "thinning" else 2
    for (tx, ty) in tips:
        tx, ty = sx(tx), sy(ty)
        for j in range(per_tip):
            x = tx + rng.normal(0, n * 0.035)
            y = ty + rng.normal(0, n * 0.03)
            col = pal[int(rng.integers(0, len(pal)))] * rng.uniform(0.75, 1.15)
            # Darker toward the bottom and the inside of the crown, lighter on the upper right.
            col = col * (0.7 + 0.3 * np.clip(1.2 - y / n, 0, 1)) * (0.85 + 0.25 * np.clip((x - cx) / (n * 0.4), -1, 1) * 0.5 + 0.1)
            _stamp_disc(img, a, x, y, rng.uniform(2.5, 6.0) * max(k, 0.7), col)
    return img, a


def tree_atlas_image():
    """Eight 512 px tree tiles side by side in two rows (4 x 2), RGBA."""
    rng = np.random.default_rng(1017)
    n = TREE_TILE
    atlas = np.zeros((2 * n, 4 * n, 4), dtype=np.float32)
    for k, kind in enumerate(TREE_KINDS):
        img, a = tree_tile(kind, rng)
        r, c = k // 4, k % 4
        atlas[r * n:(r + 1) * n, c * n:(c + 1) * n, :3] = img
        atlas[r * n:(r + 1) * n, c * n:(c + 1) * n, 3] = a
    # Colors were built linear (pc.hexc): encode to sRGB for the sRGB image. np_image rows run bottom-up, so flip
    # the rows to put tile row 0 at the top.
    rgb = atlas[:, :, :3]
    atlas[:, :, :3] = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * np.power(np.clip(rgb, 0, None), 1 / 2.4) - 0.055)
    return atlas[::-1].copy()


def build_tree_lines(m, root):
    """Tree lines across the road and behind the plant: each tree is two crossed alpha cards cut from a generated
    atlas of October trees (maples, oaks, yellows, mixed, thinning, bare), spruces and saplings."""
    rng = np.random.default_rng(31)
    mat = gw.pbr_material("pl_trees_cutout", color=gw.np_image("pl_trees_color", tree_atlas_image()), roughness=0.9, alpha=True,
                          vertex_color=True, double_sided=True)
    weights = np.array([3, 3, 3, 3, 2, 1.2, 1.4, 1.0])
    weights = weights / weights.sum()
    verts, tris, uvs, cols = [], [], [], []
    for (z0, depth, x0, x1) in ((86.0, 22.0, -175.0, 195.0), (-126.0, 24.0, -175.0, 195.0)):
        sgn = 1 if z0 > 0 else -1
        for row in range(3):
            x = x0 + rng.uniform(0, 3)
            while x < x1:
                k = int(rng.choice(len(TREE_KINDS), p=weights))
                kind = TREE_KINDS[k]
                if kind == "brush":
                    kind, k = "mixed", TREE_KINDS.index("mixed")
                h = rng.uniform(9.0, 17.0) * (1.0 + 0.12 * row)
                w = h * (0.55 if kind == "spruce" else rng.uniform(0.85, 1.05))
                z = z0 + sgn * (row * depth / 3.0 + rng.uniform(0, depth / 3.0))
                tint = rng.uniform(0.78, 1.05) * (1.0 - 0.06 * row)
                u0, v0 = (k % 4) / 4.0, 1.0 - (k // 4 + 1) / 2.0
                yaw = rng.uniform(0, math.pi)
                for a in (yaw, yaw + math.pi / 2):
                    dx, dz = math.cos(a) * w / 2, math.sin(a) * w / 2
                    b = len(verts)
                    for (px, py, pz, uu, vv) in ((x - dx, -0.2, z - dz, 0, 0), (x + dx, -0.2, z + dz, 1, 0), (x + dx, h, z + dz, 1, 1), (x - dx, h, z - dz, 0, 1)):
                        verts.append((px, py, pz))
                        uvs.append((u0 + uu * 0.25, v0 + vv * 0.5))
                        cols.append((tint, tint, tint))
                    tris += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
                x += rng.uniform(3.0, 5.5) * (1.0 + 0.3 * row)
        for (zoff, hmin, hmax, step, tmin, tmax) in ((rng.uniform(0, 2), 2.6, 4.8, 3.2, 0.7, 0.95), (depth + 3.0, 7.0, 11.0, 5.0, 0.45, 0.65)):
          x = x0
          while x < x1:
            k = TREE_KINDS.index("brush")
            h = rng.uniform(hmin, hmax)
            w = h * rng.uniform(1.4, 2.0)
            z = z0 + sgn * (zoff + rng.uniform(0.0, 2.0))
            tint = rng.uniform(tmin, tmax)
            u0, v0 = (k % 4) / 4.0, 1.0 - (k // 4 + 1) / 2.0
            a = rng.uniform(0, math.pi)
            dx, dz = math.cos(a) * w / 2, math.sin(a) * w / 2
            b = len(verts)
            for (px, py, pz, uu, vv) in ((x - dx, -0.2, z - dz, 0, 0), (x + dx, -0.2, z + dz, 1, 0), (x + dx, h, z + dz, 1, 1), (x - dx, h, z - dz, 0, 1)):
                verts.append((px, py, pz))
                uvs.append((u0 + uu * 0.25, v0 + vv * 0.5))
                cols.append((tint, tint, tint))
            tris += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
            x += rng.uniform(0.6, 1.0) * step
    V = np.array(verts, dtype=np.float32)
    me = gw.mesh_from_arrays("plant_lot_trees", np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1), np.array(tris, dtype=np.int32),
                             uvs=np.array(uvs, dtype=np.float32), colors=np.array(cols, dtype=np.float32), smooth=False)
    me.materials.append(mat)
    gw.link(bpy.data.objects.new("plant_lot_trees", me), root)



def build_building_mass(m, root):
    """Roof edge, the taller press bay and rooftop units behind the facade (seen against the sky only)."""

    def mass(bm):
        gw.bm_box(bm, ((FX0 + FX1) / 2, EAVE / 2, HIGH_Z / 2), (FX1 - FX0, EAVE, -HIGH_Z - 0.4), uv_scale=1.0)
        gw.bm_box(bm, ((FX0 + FX1) / 2 - 4.0, HIGH_H / 2, HIGH_Z - 30.0), (FX1 - FX0 - 8.0, HIGH_H, 60.0), uv_scale=1.0)
        for (x, z, w, d, h) in ((-34.0, -9.0, 3.2, 2.0, 1.3), (-12.0, -14.0, 2.4, 1.8, 1.1), (18.0, -8.0, 3.6, 2.2, 1.4), (30.0, -16.0, 2.4, 2.0, 1.2)):
            gw.bm_box(bm, (x, EAVE + h / 2 + 0.15, z), (w, h, d), uv_scale=1.0)
        for (x, z) in ((-20.0, -40.0), (6.0, -48.0)):
            gw.bm_cyl(bm, (x, HIGH_H, z), (x, HIGH_H + 4.5, z), 0.35, segs=12)

    o = pc.bm_obj("plant_lot_building_mass", mass, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(o, C["siding"], grime=lambda q: 0.75)

    # The press bay's own band of translucent panels shows above the front roof.
    def band(bm):
        for (a, b) in [(FX0 + 6.0, FX0 + 30.0), (FX0 + 36.0, FX1 - 30.0), (FX1 - 26.0, FX1 - 10.0)]:
            pc.bm_quad(bm, (a, HIGH_H - 2.6, HIGH_Z + 0.21), (b, HIGH_H - 2.6, HIGH_Z + 0.21), (b, HIGH_H - 1.4, HIGH_Z + 0.21), (a, HIGH_H - 1.4, HIGH_Z + 0.21))

    bb = pc.bm_obj("plant_lot_press_bay_lights", band, [m["wall_glow"]], parent=root, smooth_angle=None)
    uvl = bb.data.uv_layers[0].data
    co = np.array([bb.data.vertices[l.vertex_index].co for l in bb.data.loops])
    uvl.foreach_set("uv", np.stack([co[:, 0] / 1.2192, (co[:, 2] - (HIGH_H - 2.6)) / 1.2], 1).astype(np.float32).ravel())


# ---------------------------------------------------------------------------
# Cars: positions only (the runtime places garage_car.glb and the parked cars)
# ---------------------------------------------------------------------------
# Background car variants (tools/blender/plant_cars.py): length, width, height.
CAR_CLASSES = {k: (v["L"], v["W"], max(key[1] for key in v["keys"])) for k, v in PLANT_CAR_VARIANTS.items()}
CAR_MIX = ["compact"] * 3 + ["midsize90"] * 2 + ["fullsize"] + ["pickup"] * 3 + ["minivan"] * 2 + ["suv_small"] * 2 + ["suv_boxy", "workvan"]
NIGHT_CARS = 14                   # early arrivals parked at 5:41; the rest are there by 9:40
ALDER_CARS = 0                    # all parked cars use plant_cars.glb (dark tinted glass, smooth fenders)
# Period paints, several faded (oxidized red and maroon, chalky navy and green).
PAINTS = ["#2c3e2d", "#5a1e22", "#9ea2a5", "#d9d7cf", "#151617", "#1f4d52", "#8a7d64", "#243450", "#6d6f70", "#7a2c1d",
          "#a7a9a6", "#c9c6bb", "#8e4a3c", "#4b5a66", "#6b5a3e", "#b3b4b0"]


def place_cars(root):
    rng = np.random.default_rng(1999)
    cars = []
    prow, pidx = PLAYER_STALL
    player = (stall_x(pidx), (ROW_C[0] + ROW_C[1]) / 2)
    pc.marker("plant_lot_car_spot", (player[0], 0.0, player[1]), 0.0, parent=root,
              extras={"note": "garage_car.glb root here, nose toward -z"})
    # Standing spot beside the open driver's door (the driver's side is -x when the nose faces -z).
    # Facing the employee door (yaw about +y, 0 faces -z, positive turns toward -x).
    sx, sz = player[0] - 1.45, player[1] - 0.55
    pc.marker("plant_lot_player_stand", (sx, 0.0, sz), math.degrees(math.atan2(sx, sz)), parent=root)
    # The agreed story anchor for the lot's start: the same spot and facing as the player stand.
    pc.marker("plant_lot_spawn", (sx, 0.0, sz), math.degrees(math.atan2(sx, sz)), parent=root)
    # epi-garage's driver eye: car-local (-0.37, 1.13, 0.05), looking down the car's -z.
    pc.marker("plant_lot_player_seat", (player[0] - 0.37, 1.13, player[1] + 0.05), 0.0, parent=root)
    pc.marker("plant_lot_car_door", (player[0] - 1.0, 1.0, player[1] - 0.3), 0.0, parent=root, extras={"radius": 1.4})
    pc.marker("plant_lot_car_hood", (player[0], 1.1, player[1] - 2.0), 0.0, parent=root)
    # The drive out: back out into the C/D aisle, east along it, out the fence gap, east in the right lane.
    aisle_z = (ROW_C[1] + row_z("D")[0]) / 2
    gap_x = (DRIVE_X[0] + DRIVE_X[1]) / 2
    path = [(player[0], player[1]), (player[0], aisle_z - 0.6), (player[0] + 6.0, aisle_z), (gap_x - 4.0, aisle_z),
            (gap_x, aisle_z + 4.0), (gap_x, FENCE_Z), (gap_x, 52.0), (gap_x + 6.0, 55.6), (gap_x + 30.0, 55.6)]
    for k, (px, pz) in enumerate(path):
        pc.marker(f"plant_lot_exit_path_{k}", (px, 0.0, pz), 0.0, parent=root)
    pc.marker("plant_lot_exit_path", (path[-1][0], 0.0, path[-1][1]), 0.0, parent=root, extras={"points": len(path)})
    fill = {"A": 0.88, "B": 0.62, "C": 0.42, "D": 0.16}
    for row in "ABCD":
        z0, z1 = row_z(row)
        yaw = 0.0 if row in "AC" else 180.0
        for i in range(36):
            x = stall_x(i)
            if (row, i) == PLAYER_STALL or (row == "B" and i == pidx):
                continue
            if row == "A" and (HATCH[0] - 1.0 < x < SMOKE_PAD[1] + 1.2 or OHD_X0 - 1.5 < x < OHD_X1 + 1.5):
                continue
            if row == "D" and not (4 <= i < 34):
                continue
            # Busier nearer the door.
            p = fill[row] * (1.15 - min(abs(x) / 60.0, 0.7))
            if rng.random() > p:
                continue
            cls = str(rng.choice(CAR_MIX))
            paint = PAINTS[int(rng.integers(0, len(PAINTS)))]
            L = CAR_CLASSES[cls][0]
            if row == "A":
                zc = z0 + 0.40 + L / 2
            elif row == "C":
                zc = z0 + 0.54 + L / 2
            else:
                zc = z1 - 0.54 - L / 2
            cx = x + rng.normal(0, 0.12)
            cyaw = yaw + rng.normal(0, 2.0)
            name = f"plant_lot_parked_{len(cars)}"
            car = {"name": name, "class": cls, "paint": paint, "pos": [round(cx, 3), 0.0, round(zc, 3)], "yawDeg": round(cyaw, 2)}
            if rng.random() < 0.15:
                car["panelPaint"] = PAINTS[int(rng.integers(0, len(PAINTS)))]
            cars.append(car)
    # Arrival order: early birds take the stalls nearest the door. The two cars closest to the walk from the
    # player's car to the door are repainted Alders and are there from the start.
    sx, sz = player
    def walk_dist(c):
        x, z = c["pos"][0], c["pos"][2]
        # Projection onto the segment from the player's car (sx, sz) to the door (0, 0).
        t = max(0.0, min(1.0, ((x - sx) * -sx + (z - sz) * -sz) / (sx * sx + sz * sz)))
        return math.hypot(x - (sx - t * sx), z - (sz - t * sz))
    # Keep the two cars closest to the walk from the player's car to the door in the early night arrival set.
    near_walk = sorted(cars, key=walk_dist)[:2]
    order = near_walk + sorted([c for c in cars if c not in near_walk], key=lambda c: math.hypot(c["pos"][0], c["pos"][2]) + rng.normal(0, 6.0))
    for k, c in enumerate(order):
        c["arrive"] = k
        c["sets"] = ["night", "morning"] if k < NIGHT_CARS else ["morning"]
        pc.marker(c["name"], tuple(c["pos"]), c["yawDeg"], parent=root, extras={"class": c["class"], "paint": c["paint"], "arrive": k})
    arrival = plan_arrival(player, cars, root)
    return player, cars, arrival


def plan_arrival(player, cars, root):
    """At 5:41 the next car to arrive (the first one not parked yet) pulls in with its lights on: in from the road's
    westbound lane, right through the fence gap, west along the C/D aisle, into its stall a few spaces from the player."""
    near = [c for c in cars if c["arrive"] >= NIGHT_CARS and c["class"] != "alder"
            and ROW_C[0] < c["pos"][2] < ROW_D[1] and abs(c["pos"][0] - player[0]) < 30.0]
    c = min(near, key=lambda c: (c["arrive"], abs(c["pos"][0] - player[0])))
    aisle_z = (ROW_C[1] + ROW_D[0]) / 2
    gap_x = (DRIVE_X[0] + DRIVE_X[1]) / 2
    sx, sz = c["pos"][0], c["pos"][2]
    side = -1.0 if sz < aisle_z else 1.0          # row C is north of the aisle (-z), row D south
    path = [(gap_x + 90.0, 51.9), (gap_x + 10.0, 51.9), (gap_x + 1.5, 50.0), (gap_x, FENCE_Z), (gap_x, aisle_z + 4.0),
            (gap_x - 4.0, aisle_z), (sx + 5.5, aisle_z), (sx + 1.2, aisle_z + side * 1.8), (sx, aisle_z + side * 3.6), (sx, sz)]
    for k, (px, pz) in enumerate(path):
        pc.marker(f"plant_lot_arrive_path_{k}", (px, 0.0, pz), 0.0, parent=root)
    return {"car": c["name"], "path": [[round(x, 3), round(z, 3)] for x, z in path], "delaySec": 8.0,
            "note": "night only: drives in with headlights, parks, lights off; parked normally in the morning set"}


# ---------------------------------------------------------------------------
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


REQUIRED_NODES = [
    "plant_lot", "plant_lot_asphalt", "plant_lot_sidewalk", "plant_lot_block_wall", "plant_lot_siding", "plant_lot_wall_lights",
    "plant_lot_main_sign_face", "plant_lot_main_sign_text", "plant_lot_entrance_door", "plant_lot_entrance_door_leaf",
    "plant_lot_badge_reader", "plant_lot_car_spot", "plant_lot_player_stand", "plant_lot_spawn", "plant_lot_player_seat", "plant_lot_car_door",
    "plant_lot_car_hood", "plant_lot_exit_path", "plant_lot_smoker_bench", "plant_lot_coworker_smoker", "plant_lot_poles",
    "plant_lot_pole_light_0", "plant_lot_wall_light_0", "plant_lot_door_light_lamp",
]


def write_contract(player, cars, poles, arrival):
    car_boxes = []
    for c in cars:
        L, W, H = CAR_CLASSES.get(c["class"], (4.42, 1.69, 1.385))
        # The arriving car ends in its stall, so its stall blocks at night too.
        sets = ["night", "morning"] if c["name"] == arrival["car"] else c["sets"]
        car_boxes.append({"name": "col_" + c["name"], "center": [c["pos"][0], H / 2, c["pos"][2]], "half": [W / 2, H / 2, L / 2],
                          "yawDeg": c["yawDeg"], "sets": sets})
    # Roger's own car (the garage car, parked on plant_lot_car_spot) blocks like the others (PR19). Its size is the
    # garage car contract's; the drive builds its own walk strip, so the box stays in both sets.
    with open(os.path.join(gw.REPO_ROOT, "assets", "garage_car.json")) as f:
        gsize = json.load(f)["size"]
    car_boxes.append({"name": "col_plant_lot_player_car", "center": [round(player[0], 3), gsize["height"] / 2, round(player[1], 3)],
                      "half": [gsize["width"] / 2, gsize["height"] / 2, gsize["length"] / 2], "yawDeg": 0.0, "sets": ["night", "morning"]})
    # Close slots narrower than a person between neighbors in a row: the walker can slide into a 0.7 m slot and
    # wedge there (PR05). Each filler spans the gap over the length both cars share, for the sets both are in.
    fillers = []
    for i, a in enumerate(car_boxes):
        for b in car_boxes[i + 1:]:
            if abs(a["center"][2] - b["center"][2]) > 1.0:
                continue
            l, r = (a, b) if a["center"][0] < b["center"][0] else (b, a)
            x0, x1 = l["center"][0] + l["half"][0], r["center"][0] - r["half"][0]
            sets = [k for k in l["sets"] if k in r["sets"]]
            if not (0.0 < x1 - x0 < 1.2) or not sets:
                continue
            z0 = max(l["center"][2] - l["half"][2], r["center"][2] - r["half"][2])
            z1 = min(l["center"][2] + l["half"][2], r["center"][2] + r["half"][2])
            fillers.append({"name": f"col_gap_{l['name'][4:]}_{r['name'][4:]}", "center": [round((x0 + x1) / 2, 3), 0.6, round((z0 + z1) / 2, 3)],
                            "half": [round((x1 - x0) / 2 + 0.1, 3), 0.6, round((z1 - z0) / 2, 3)], "sets": sets})
    car_boxes += fillers
    data = {
        "glb": "assets/plant_lot.glb",
        "units": "meters_gltf_yup",
        "frame": "plant: facade outer face z = 0, building z < 0, employee door centered on x = 0",
        "requiredNodes": REQUIRED_NODES,
        "playerCar": {"node": "plant_lot_car_spot", "pos": [round(player[0], 3), 0.0, round(player[1], 3)], "yawDeg": 0.0,
                      "noseToward": "-z", "garageCarGlbPosition": [-1.8, 0.0, 0.1]},
        "parkedCars": cars,
        "nightCars": NIGHT_CARS,
        "arrival": arrival,
        "carsGlb": "assets/plant_cars.glb",
        "carClasses": {k: {"length": v[0], "width": v[1], "height": v[2]} for k, v in CAR_CLASSES.items()},
        "doors": [{"node": "plant_lot_entrance_door", "hinge": [-0.457, 0.0, -0.06], "width": 0.914, "closedYawDeg": 0.0, "openYawDeg": -95.0,
                   "currentYawDeg": 0.0}],
        "employeeDoor": {"hingeNode": "plant_lot_entrance_door", "width": DOOR_W, "height": DOOR_H, "openYawDeg": -95.0},
        "collision": {
            "out": "assets/plant_lot_collision.json",
            "sets": {"night": "assets/plant_lot_collision.json", "morning": "assets/plant_lot_collision_morning.json"},
            "bounds": {"x": [FENCE_X - 0.5, LOT_X1 + 2.0], "z": [-1.0, FENCE_Z + 0.5]},
            "cell": 0.16,
            "skipNodes": ["plant_lot_asphalt", "plant_lot_patches", "plant_lot_crack_seal", "plant_lot_lines", "plant_lot_puddles",
                          "plant_lot_oil_stains", "plant_lot_grass", "plant_lot_road", "plant_lot_road_lines", "plant_lot_stencil",
                          "plant_lot_trees", "plant_lot_far_buildings", "plant_lot_utility_poles", "plant_lot_building_mass", "plant_lot_press_bay_lights",
                          "plant_lot_sidewalk_joints", "plant_lot_curb_paint", "plant_lot_catch_basins", "plant_lot_wheel_stops",
                          "plant_lot_entrance_door", "plant_lot_grime", "plant_lot_weeds", "plant_lot_wall_stencil",
                          "plant_lot_car_shadows_night", "plant_lot_car_shadows_morning"],
            # The employee door stays shut in the lot (E at the door moves the story inside); open, it let the walker
            # through the doorway into the strip behind the facade (PR19).
            # The building itself is solid behind the facade: plant_lot_building_mass is skipped (its roof and units
            # only show against the sky), so without this the walker went round the east corner into the wall (PR19).
            "boxes": car_boxes + [{"name": "col_entrance_door_closed", "center": [0.0, 1.07, -0.035], "half": [0.46, 1.07, 0.03]},
                                  {"name": "col_plant_building", "center": [(FX0 + FX1) / 2, 1.0, -1.65], "half": [(FX1 - FX0) / 2, 1.0, 1.35]}],
            "footprints": ["plant_lot_block_wall", "plant_lot_poles", "plant_lot_picnic_table"],
        },
        "lights": {"poles": [[p[0], 8.15, p[1]] for p in poles], "note": "Empties plant_lot_pole_light_*, plant_lot_wall_light_*, plant_lot_door_light_lamp"},
    }
    with open(OUT_JSON, "w") as f:
        json.dump(data, f, indent=1)
        f.write("\n")


def main():
    gw.reset_scene()
    m = build_materials()
    root = gw.empty("plant_lot")
    build_asphalt(m, root)
    build_patches_and_cracks(m, root)
    build_stall_lines(m, root)
    build_wheel_stops(m, root)
    build_sidewalk(m, root)
    build_basins_puddles_stains(m, root)
    build_block_wainscot(m, root)
    build_siding(m, root)
    build_trim(m, root)
    build_overhead_door(m, root)
    build_employee_door(m, root)
    build_canopy_and_signs(m, root)
    build_main_sign(m, root)
    decal = build_grime(m, root)
    build_wall_lights(m, root)
    build_gas_and_fdc(m, root)
    build_smoke_area(m, root)
    poles = build_poles(m, root)
    build_fence_and_beyond(m, root)
    build_building_mass(m, root)
    player, cars, arrival = place_cars(root)
    build_car_shadows(decal, player, cars, root)
    missing = [n for n in REQUIRED_NODES if n not in bpy.data.objects]
    assert not missing, f"missing nodes: {missing}"
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
    print(f"[lot] total triangles {tris}, parked cars {len(cars)}")
    if os.environ.get("EPIPHANY_NO_EXPORT") != "1":
        write_contract(player, cars, poles, arrival)
        gw.export_glb(OUT_GLB)


if __name__ == "__main__":
    main()
