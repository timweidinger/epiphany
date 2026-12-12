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


def set_matte_foliage(mat, roughness=0.96, specular_ior_level=0.10):
    """Ensure foliage, grass, and treeline materials stay dead matte under headlights and sodium lamps."""
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular_ior_level
    return mat


class _GlyphCache:
    """Rasterizes Liberation Sans glyphs via Blender's font curve mesh into 2x supersampled alpha masks."""

    def __init__(self, cap_px=48, ss=2):
        self.cap_px = cap_px
        self.ss = ss
        self._cache = {}
        self._ref_w = {}

    def _font_width(self, text, bold, condensed):
        cu = bpy.data.curves.new("_pl_gw_c", "FONT")
        cu.body = text
        cu.font = pc.font(bold, condensed)
        cu.size = 1.0
        cu.resolution_u = 2
        tmp = bpy.data.objects.new("_pl_gw_o", cu)
        bpy.context.scene.collection.objects.link(tmp)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
        bpy.data.objects.remove(tmp)
        bpy.data.curves.remove(cu)
        n = len(me.vertices)
        if n == 0:
            bpy.data.meshes.remove(me)
            return 0.0
        co = np.empty(n * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        bpy.data.meshes.remove(me)
        xs = co.reshape(-1, 3)[:, 0]
        return float(xs.max() - xs.min())

    def get(self, ch, bold=True, condensed=False):
        key = (ch, bold, condensed)
        if key in self._cache:
            return self._cache[key]
        fk = (bold, condensed)
        if fk not in self._ref_w:
            self._ref_w[fk] = self._font_width("II", bold, condensed)
        adv = max(0.22, self._font_width("I" + ch + "I", bold, condensed) - self._ref_w[fk])
        if ch == " ":
            res = (None, 0.0, 0.0, adv)
            self._cache[key] = res
            return res
        cu = bpy.data.curves.new("_pl_gl_c", "FONT")
        cu.body = ch
        cu.font = pc.font(bold, condensed)
        cu.size = 1.0
        cu.resolution_u = 4
        tmp = bpy.data.objects.new("_pl_gl_o", cu)
        bpy.context.scene.collection.objects.link(tmp)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
        bpy.data.objects.remove(tmp)
        bpy.data.curves.remove(cu)
        me.calc_loop_triangles()
        nv, nt = len(me.vertices), len(me.loop_triangles)
        if nv == 0 or nt == 0:
            bpy.data.meshes.remove(me)
            res = (None, 0.0, 0.0, adv)
            self._cache[key] = res
            return res
        co = np.empty(nv * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        tris = np.empty(nt * 3, dtype=np.int32)
        me.loop_triangles.foreach_get("vertices", tris)
        tris = tris.reshape(-1, 3)
        bpy.data.meshes.remove(me)
        scale = self.cap_px * self.ss
        xy = co[:, :2] * scale
        minx = (int(math.floor(xy[:, 0].min())) - self.ss) // self.ss * self.ss
        miny = (int(math.floor(xy[:, 1].min())) - self.ss) // self.ss * self.ss
        maxx = ((int(math.ceil(xy[:, 0].max())) + 2 * self.ss - 1) // self.ss) * self.ss
        maxy = ((int(math.ceil(xy[:, 1].max())) + 2 * self.ss - 1) // self.ss) * self.ss
        W, H = max(self.ss, maxx - minx), max(self.ss, maxy - miny)
        buf = np.zeros((H, W), dtype=np.uint8)
        for t in tris:
            x0, y0 = xy[t[0]]
            x1, y1 = xy[t[1]]
            x2, y2 = xy[t[2]]
            bx0 = max(0, int(math.floor(min(x0, x1, x2))) - minx)
            bx1 = min(W - 1, int(math.ceil(max(x0, x1, x2))) - minx)
            by0 = max(0, int(math.floor(min(y0, y1, y2))) - miny)
            by1 = min(H - 1, int(math.ceil(max(y0, y1, y2))) - miny)
            if bx1 < bx0 or by1 < by0:
                continue
            gx = np.arange(bx0, bx1 + 1, dtype=np.float32)[None, :] + (minx + 0.5)
            gy = np.arange(by0, by1 + 1, dtype=np.float32)[:, None] + (miny + 0.5)
            e0 = (gx - x0) * (y1 - y0) - (gy - y0) * (x1 - x0)
            e1 = (gx - x1) * (y2 - y1) - (gy - y1) * (x2 - x1)
            e2 = (gx - x2) * (y0 - y2) - (gy - y2) * (x0 - x2)
            inside = ((e0 >= 0) & (e1 >= 0) & (e2 >= 0)) | ((e0 <= 0) & (e1 <= 0) & (e2 <= 0))
            buf[by0:by1 + 1, bx0:bx1 + 1] |= inside
        aa = buf.reshape(H // self.ss, self.ss, W // self.ss, self.ss).mean(axis=(1, 3)).astype(np.float32)
        aa = aa[::-1].copy()
        res = (aa, minx / scale, maxy / scale, adv)
        self._cache[key] = res
        return res

    def measure(self, text, px_h, bold=True, condensed=False):
        return sum(self.get(ch, bold, condensed)[3] for ch in text) * px_h

    def draw(self, img, text, x, y_base, px_h, color, bold=True, condensed=False, align="center", max_w=None):
        tot_w = self.measure(text, px_h, bold, condensed)
        sx = 1.0
        if max_w is not None and tot_w > max_w and tot_w > 1e-4:
            sx = max_w / tot_w
            tot_w = max_w
        cx = x - tot_w * 0.5 if align == "center" else (x - tot_w if align == "right" else x)
        H, W = img.shape[:2]
        col = np.asarray(color, dtype=np.float32)
        for ch in text:
            aa, x_off, y_top, adv = self.get(ch, bold, condensed)
            if aa is not None:
                gh, gw_ = aa.shape
                tw = max(1, int(round(gw_ * (px_h / self.cap_px) * sx)))
                th = max(1, int(round(gh * (px_h / self.cap_px))))
                dx0 = int(round(cx + x_off * px_h * sx))
                dy0 = int(round(y_base - y_top * px_h))
                ys = np.linspace(0, gh - 1, th, dtype=np.float32)
                xs = np.linspace(0, gw_ - 1, tw, dtype=np.float32)
                y0, x0 = np.floor(ys).astype(np.int32), np.floor(xs).astype(np.int32)
                y1, x1 = np.minimum(y0 + 1, gh - 1), np.minimum(x0 + 1, gw_ - 1)
                fy, fx = (ys - y0)[:, None], (xs - x0)[None, :]
                sub = (aa[y0][:, x0] * (1.0 - fx) + aa[y0][:, x1] * fx) * (1.0 - fy) + (
                    aa[y1][:, x0] * (1.0 - fx) + aa[y1][:, x1] * fx
                ) * fy
                ix0, iy0, ix1, iy1 = max(0, dx0), max(0, dy0), min(W, dx0 + tw), min(H, dy0 + th)
                if ix1 > ix0 and iy1 > iy0:
                    a = sub[iy0 - dy0:iy1 - dy0, ix0 - dx0:ix1 - dx0, None]
                    img[iy0:iy1, ix0:ix1] = img[iy0:iy1, ix0:ix1] * (1.0 - a) + col * a
            cx += adv * px_h * sx


_LOT_GLYPHS = None


def lot_glyphs():
    global _LOT_GLYPHS
    if _LOT_GLYPHS is None:
        _LOT_GLYPHS = _GlyphCache(cap_px=48, ss=2)
    return _LOT_GLYPHS


def brushed_metal_images(size=256, seed=33):
    """Fine horizontal brushed aluminum/stainless texture: (color, orm, normal)."""
    fine = np.repeat(gw.fbm((size, 16), 32, seed, 3, periodic=True), size // 16, axis=1)[:, :size]
    micro = gw.fbm((size, size), 96, seed + 5, 2, periodic=True)
    smudge = gw.fbm((size, size), 5, seed + 9, 3, periodic=True)
    lum = np.clip(0.74 + 0.09 * (fine - 0.5) + 0.05 * (micro - 0.5) - 0.07 * np.clip(smudge - 0.55, 0, 1), 0.45, 0.92)
    col = np.stack([lum * 0.98, lum * 0.99, lum], -1).astype(np.float32)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 1] = np.clip(0.28 + 0.14 * (fine - 0.5) + 0.14 * np.clip(smudge - 0.5, 0, 1), 0.18, 0.55)
    orm[:, :, 2] = 0.90
    nrm = gw.height_to_normal(fine * 0.00045 + micro * 0.0002, 1.0)
    return col, orm, nrm


def weathered_brick_images(size=512, seed=47):
    """Running-bond Michigan red-brown industrial brick with weathered mortar joints."""
    cols_n, rows_n = 8, 16
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    row = np.floor(yy * rows_n)
    ux = (xx * cols_n + (row % 2) * 0.5) % cols_n
    col_id = np.floor(ux)
    fx = ux - col_id
    fy = (yy * rows_n) - row
    jx = 0.045
    jy = 0.10
    joint = np.clip(np.maximum(1.0 - np.minimum(fx, 1.0 - fx) / jx, 1.0 - np.minimum(fy, 1.0 - fy) / jy), 0.0, 1.0)
    hval = ((col_id * 17.3 + row * 31.7) % 1.0)
    n_lo = gw.fbm((size, size), 6, seed, 4, periodic=True)
    n_hi = gw.fbm((size, size), 80, seed + 3, 3, periodic=True)
    # Mix of weathered Michigan clay-red, brown-russet, and muted clinker brick tones.
    r = 0.34 + 0.08 * np.sin(hval * 19.0) + 0.05 * (n_lo - 0.5)
    g = 0.19 + 0.04 * np.sin(hval * 23.0 + 1.2) + 0.03 * (n_lo - 0.5)
    b = 0.15 + 0.03 * np.sin(hval * 29.0 + 2.4) + 0.02 * (n_lo - 0.5)
    brick_rgb = np.stack([r, g, b], -1) * (0.86 + 0.20 * n_hi[:, :, None])
    mortar_rgb = np.array([0.44, 0.42, 0.39], dtype=np.float32) * (0.88 + 0.16 * n_hi[:, :, None])
    col = brick_rgb * (1.0 - joint[:, :, None]) + mortar_rgb * joint[:, :, None]
    col = np.clip(col, 0.05, 0.92).astype(np.float32)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = 1.0 - 0.35 * joint
    orm[:, :, 1] = np.clip(0.86 + 0.08 * (n_hi - 0.5) + 0.06 * joint, 0.78, 0.98)
    orm[:, :, 2] = 0.0
    height = -0.004 * joint + (n_hi - 0.5) * 0.0012
    nrm = gw.height_to_normal(height, 1.0)
    return col, orm, nrm


def monument_sign_image(wpx=1024, hpx=384, seed=71):
    """Backlit acrylic face for HALVORSEN STAMPING CO. - PLANT 2 monument sign."""
    yy, xx = np.mgrid[0:hpx, 0:wpx].astype(np.float32)
    u, v = xx / wpx, yy / hpx
    # Warm cream backlit acrylic with subtle dual-tube glow falloff and edge dirt.
    lum = 0.80 + 0.14 * np.exp(-((v - 0.34) / 0.26) ** 2) + 0.12 * np.exp(-((v - 0.72) / 0.24) ** 2)
    lum *= 0.82 + 0.18 * np.clip(np.minimum(u, 1.0 - u) / 0.08, 0.0, 1.0)
    lum *= 0.86 + 0.14 * np.clip(np.minimum(v, 1.0 - v) / 0.10, 0.0, 1.0)
    grime = gw.fbm((hpx, wpx), 24, seed, 3)
    bottom = np.clip((v - 0.86) / 0.14, 0.0, 1.0)
    lum *= (0.95 + 0.05 * grime) * (1.0 - 0.22 * bottom)
    img = np.stack([lum * 0.97, lum * 0.94, lum * 0.87], -1).astype(np.float32)

    navy = np.array([0.09, 0.18, 0.38], dtype=np.float32)
    red = np.array([0.62, 0.13, 0.11], dtype=np.float32)
    charcoal = np.array([0.16, 0.17, 0.18], dtype=np.float32)
    white = np.array([0.94, 0.93, 0.89], dtype=np.float32)

    # Outer inset border frame
    img[16:24, 24:wpx - 24] = navy
    img[hpx - 24:hpx - 16, 24:wpx - 24] = navy
    img[16:hpx - 16, 24:32] = navy
    img[16:hpx - 16, wpx - 32:wpx - 24] = navy

    # Left stamped-H company badge matching main building sign
    img[58:234, 58:226] = navy
    # White H
    img[84:204, 88:114] = white
    img[84:204, 170:196] = white
    img[132:156, 114:170] = white
    # Red stamped flange stripe across bottom of badge
    img[186:206, 72:162] = red
    for dx in range(52):
        y0 = int(186 + dx * 0.45)
        img[y0:y0 + 18, 162 + dx:163 + dx] = red

    # Horizontal red divider rule
    img[244:258, 250:wpx - 52] = red

    gc = lot_glyphs()
    gc.draw(img, "HALVORSEN", 618, 146, 98, navy, bold=True, align="center", max_w=700)
    gc.draw(img, "STAMPING CO.", 618, 224, 62, navy, bold=True, align="center", max_w=680)
    gc.draw(img, "PLANT 2  -  AUTOMOTIVE STAMPING", 512, 316, 40, charcoal, bold=True, align="center", max_w=900)
    gc.draw(img, "RECEIVING & EMPLOYEE ENTRANCE", 512, 352, 22, red, bold=True, align="center", max_w=780)
    return np.clip(img[::-1].copy(), 0.0, 1.0)


def road_signs_atlas(size=512):
    """2-panel MUTCD roadside sign atlas: left = SPEED LIMIT 35, right = SIGNAL AHEAD diamond."""
    img = np.ones((size, size, 3), dtype=np.float32) * 0.90
    half = size // 2
    ink = np.array([0.07, 0.07, 0.07], dtype=np.float32)
    yel = np.array([0.88, 0.68, 0.10], dtype=np.float32)
    red = np.array([0.78, 0.14, 0.10], dtype=np.float32)
    grn = np.array([0.12, 0.56, 0.24], dtype=np.float32)
    amb = np.array([0.88, 0.62, 0.08], dtype=np.float32)
    grime = gw.fbm((size, size), 18, 93, 3)

    # Left half: SPEED LIMIT 35 (white reflective plate, black border)
    left = img[:, :half]
    left[:, :] = np.array([0.89, 0.89, 0.86], dtype=np.float32) * (0.94 + 0.06 * grime[:, :half, None])
    b = 14
    left[b:b + 10, b:half - b] = ink
    left[size - b - 10:size - b, b:half - b] = ink
    left[b:size - b, b:b + 10] = ink
    left[b:size - b, half - b - 10:half - b] = ink
    gc = lot_glyphs()
    gc.draw(left, "SPEED", half // 2, 118, 56, ink, bold=True, align="center", max_w=half - 52)
    gc.draw(left, "LIMIT", half // 2, 184, 56, ink, bold=True, align="center", max_w=half - 52)
    gc.draw(left, "35", half // 2, 396, 182, ink, bold=True, align="center", max_w=half - 44)
    gc.draw(left, "M.P.H.", half // 2, 466, 30, ink, bold=True, align="center", max_w=half - 64)

    # Right half: SIGNAL AHEAD diamond (yellow warning face with true inset diamond border, signal icon & text).
    right = img[:, half:]
    right[:, :] = yel[None, None, :] * (0.93 + 0.07 * grime[:, half:, None])
    yy, xx = np.mgrid[0:size, 0:half].astype(np.float32)
    cx = half * 0.5
    cy = size * 0.5
    # Manhattan distance normalized to the diamond boundary (0 at center, 1 at diamond edge).
    d_diam = np.abs(xx - cx) / cx + np.abs(yy - cy) / cy
    border_mask = (d_diam >= 0.88) & (d_diam <= 0.94)
    right[border_mask] = ink
    # Signal housing icon in upper center (fits well inside the diamond)
    icx = half // 2
    right[106:262, icx - 28:icx + 28] = ink
    for (ly, lcol) in ((136, red), (184, amb), (232, grn)):
        mask = (xx - icx) ** 2 + (yy - ly) ** 2 <= 18 ** 2
        right[mask] = lcol
    gc.draw(right, "SIGNAL", icx, 326, 36, ink, bold=True, align="center", max_w=half - 96)
    gc.draw(right, "AHEAD", icx, 370, 36, ink, bold=True, align="center", max_w=half - 116)
    return np.clip(img[::-1].copy(), 0.0, 1.0)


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
    m["puddle"] = gw.pbr_material("pl_puddle", color=gw.np_image("pl_puddle_color", puddle_image(256)), roughness=0.36, alpha=True)
    m["chainlink"] = gw.pbr_material("pl_chainlink_cutout", color=gw.np_image("pl_chainlink_color", chainlink_image(256)),
                                     roughness=0.45, metallic=1.0, alpha=True, double_sided=True)
    # Matte Michigan grass: clamp ORM roughness to 0.94..0.98 and cut specular IOR level so lamps never create plastic glare.
    g_col = gw.load_np(gw.ph_tex("aerial_grass_rock", "diff"), 512, "sRGB") * np.array([0.62, 0.66, 0.52], dtype=np.float32)
    g_nrm = gw.load_np(gw.ph_tex("aerial_grass_rock", "nor_gl"), 512, "Non-Color")
    g_arm = gw.load_np(gw.ph_tex("aerial_grass_rock", "arm"), 512, "Non-Color")
    g_arm[:, :, 1] = np.clip(0.94 + 0.04 * g_arm[:, :, 1], 0.94, 0.98)
    g_arm[:, :, 2] = 0.0
    m["grass"] = set_matte_foliage(
        gw.pbr_material("pl_grass", color=gw.np_image("pl_grass_color", g_col, "sRGB"),
                        normal=gw.np_image("pl_grass_normal", g_nrm, "Non-Color"),
                        orm=gw.np_image("pl_grass_orm", g_arm, "Non-Color"), vertex_color=True),
        roughness=0.96, specular_ior_level=0.10,
    )
    m["wireglass"] = gw.pbr_material("pl_wireglass", color=gw.np_image("pl_wireglass_color", wireglass_image(256)),
                                     roughness=0.08, alpha=True)
    m["sodium"] = gw.pbr_material("pl_lens_sodium", base=(0.9, 0.7, 0.45), roughness=0.3,
                                  emission=(1.0, 0.58, 0.22), emission_strength=6.0)
    m["wall_glow"] = glow_material("pl_wall_glow", gw.np_image("pl_wall_glow_color", fiberglass_image(256)),
                                   (1.0, 0.72, 0.44), 0.48)
    m["warm_lens"] = gw.pbr_material("pl_lens_warm", base=(0.95, 0.9, 0.8), roughness=0.2,
                                     emission=(1.0, 0.8, 0.55), emission_strength=4.0)
    # Brushed aluminum/stainless steel for door kick plate, hardware, ash urns, and trim.
    bm_col, bm_orm, bm_nrm = brushed_metal_images(256)
    m["brushed_metal"] = gw.pbr_material("pl_brushed_metal", color=gw.np_image("pl_brushed_color", bm_col),
                                         normal=gw.np_image("pl_brushed_normal", bm_nrm, "Non-Color"),
                                         orm=gw.np_image("pl_brushed_orm", bm_orm, "Non-Color"))
    # Spangled galvanized steel for smokers' bench and exhaust stacks.
    m["galv"] = gw.galvanized_material("pl_galv_steel", size=512, seed=19, cells=40, base=0.58, rust=0.06)
    # Oxidized matte-zinc galvanized steel for highway W-beam guardrails (reads crisp silvery-gray even in shade).
    gr_n = gw.fbm((256, 256), 24, 53, 3, periodic=True)
    gr_col = np.stack([0.56 + 0.10 * (gr_n - 0.5)] * 3, -1).astype(np.float32) * np.array([0.98, 0.99, 1.0], dtype=np.float32)
    gr_orm = np.ones((256, 256, 3), dtype=np.float32)
    gr_orm[:, :, 1] = np.clip(0.56 + 0.12 * (gr_n - 0.5), 0.46, 0.72)
    gr_orm[:, :, 2] = 0.52
    m["guardrail"] = gw.pbr_material("pl_guardrail_zinc", color=gw.np_image("pl_guardrail_color", gr_col),
                                     orm=gw.np_image("pl_guardrail_orm", gr_orm, "Non-Color"), double_sided=True)
    # Weathered cast iron for recessed storm-drain grates and catch-basin frames.
    m["cast_iron"] = gw.pbr_material("pl_cast_iron", base=(0.085, 0.078, 0.072), roughness=0.68, metallic=0.72, vertex_color=True)
    # Weathered running-bond Michigan brick for the illuminated monument sign base.
    br_col, br_orm, br_nrm = weathered_brick_images(512)
    m["brick"] = gw.pbr_material("pl_brick", color=gw.np_image("pl_brick_color", br_col),
                                 normal=gw.np_image("pl_brick_normal", br_nrm, "Non-Color"),
                                 orm=gw.np_image("pl_brick_orm", br_orm, "Non-Color"), vertex_color=True)
    set_matte_foliage(m["brick"], roughness=0.90, specular_ior_level=0.16)
    # Warm interior vestibule glow (employee entrance vision lite).
    m["vestibule_glow"] = gw.pbr_material("pl_vestibule_glow", base=(0.24, 0.21, 0.16), roughness=0.85,
                                          emission=(1.0, 0.86, 0.64), emission_strength=1.45)
    # Gatehouse subtle interior light sources: warm amber desk lamp, muted green monochrome CRT, dim ceiling strip.
    m["booth_amber_lamp"] = gw.pbr_material("pl_booth_amber_lamp", base=(0.98, 0.64, 0.24), roughness=0.30,
                                            emission=(1.0, 0.55, 0.16), emission_strength=1.65)
    m["booth_crt_glow"] = gw.pbr_material("pl_booth_crt_glow", base=(0.12, 0.24, 0.16), roughness=0.30,
                                          emission=(0.24, 0.56, 0.30), emission_strength=0.45)
    m["booth_ceil_soft"] = gw.pbr_material("pl_booth_ceil_soft", base=(0.48, 0.34, 0.18), roughness=0.55,
                                           emission=(0.98, 0.62, 0.26), emission_strength=0.42)
    # Dark tinted clear glass for guard booth windows: subtle sky/lamp reflection showing warm amber desk & guard inside.
    bg_rgba = np.zeros((64, 64, 4), dtype=np.float32)
    bg_rgba[:, :, :3] = np.array([0.025, 0.038, 0.048], dtype=np.float32)
    bg_rgba[:, :, 3] = 0.32
    m["booth_glass"] = gw.pbr_material("pl_booth_glass", color=gw.np_image("pl_booth_glass_color", bg_rgba),
                                       roughness=0.07, metallic=0.16, alpha=True, double_sided=True)
    # 53-ft dry-van corrugated aluminum sidewall livery ("MIDWEST FREIGHT" + vertical ribs + DOT conspicuity tape).
    tr_col, tr_orm, tr_nrm = trailer_side_images()
    m["trailer_side"] = gw.pbr_material("pl_trailer_side", color=gw.np_image("pl_trailer_side_color", tr_col, "sRGB"),
                                        normal=gw.np_image("pl_trailer_side_normal", tr_nrm, "Non-Color"),
                                        orm=gw.np_image("pl_trailer_side_orm", tr_orm, "Non-Color"))
    # Red aviation warning beacon for distant water tower and industrial stacks.
    m["red_beacon"] = gw.pbr_material("pl_red_beacon", base=(0.6, 0.06, 0.04), roughness=0.25,
                                      emission=(1.0, 0.10, 0.05), emission_strength=5.5)
    return m


def puddle_image(size=256):
    """Soft radially feathered damp-asphalt moisture ring around catch basins (never a harsh spotlight blob)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size - 0.5
    r = np.hypot(xx, yy) * 2.0
    n = gw.fbm((size, size), 5, 137, 3)
    feathered = np.clip((0.82 - r + 0.16 * (n - 0.5)) / 0.58, 0.0, 1.0)
    feathered = feathered * feathered * (3.0 - 2.0 * feathered)
    out = np.zeros((size, size, 4), dtype=np.float32)
    out[:, :, 0] = 0.024
    out[:, :, 1] = 0.026
    out[:, :, 2] = 0.030
    out[:, :, 3] = feathered * 0.22
    return out


def trailer_side_images(wpx=1024, hpx=256, seed=91):
    """Weathered corrugated aluminum 53-ft dry-van semi-trailer flank with MIDWEST FREIGHT livery and DOT tape."""
    yy, xx = np.mgrid[0:hpx, 0:wpx].astype(np.float32)
    u, v = xx / wpx, yy / hpx  # v=0 top, v=1 bottom before flip
    # Vertical corrugated aluminum sheet ribs (~36 posts along the 53-ft trailer) + fine brushed grain & road grime.
    rib_phase = (u * 34.0) % 1.0
    rib = np.exp(-((rib_phase - 0.5) / 0.14) ** 2)
    seam = np.exp(-((rib_phase - 0.0) / 0.04) ** 2) + np.exp(-((rib_phase - 1.0) / 0.04) ** 2)
    n_lo = gw.fbm((hpx, wpx), 10, seed, 3)
    n_hi = gw.fbm((hpx, wpx), 64, seed + 4, 2)
    road_grime = np.clip((v - 0.62) / 0.38, 0.0, 1.0) ** 1.4
    lum = 0.72 + 0.06 * rib - 0.10 * seam + 0.05 * (n_lo - 0.5) + 0.025 * (n_hi - 0.5) - 0.24 * road_grime * (0.65 + 0.35 * n_lo)
    img = np.stack([lum * 0.98, lum * 0.99, lum * 0.97], -1).astype(np.float32)

    navy = np.array([0.09, 0.17, 0.34], dtype=np.float32)
    red = np.array([0.62, 0.13, 0.11], dtype=np.float32)
    charcoal = np.array([0.16, 0.17, 0.18], dtype=np.float32)
    rail_gray = np.array([0.42, 0.44, 0.45], dtype=np.float32)
    white = np.array([0.90, 0.90, 0.87], dtype=np.float32)

    # Top and bottom extruded anodized aluminum rub rails + corner posts
    img[0:14, :] = rail_gray * (0.92 + 0.08 * n_hi[0:14, :, None])
    img[hpx - 22:hpx, :] = rail_gray * (0.82 + 0.12 * n_hi[hpx - 22:hpx, :, None])
    img[:, 0:18] = rail_gray * 0.95
    img[:, wpx - 18:wpx] = rail_gray * 0.95

    # Horizontal 1990s fleet accent bands running the length of the trailer
    img[150:166, 26:wpx - 26] = navy * (0.86 + 0.14 * rib[150:166, 26:wpx - 26, None])
    img[169:177, 26:wpx - 26] = red * (0.86 + 0.14 * rib[169:177, 26:wpx - 26, None])

    # Crisp stenciled MIDWEST FREIGHT fleet markings & unit numbers
    gc = lot_glyphs()
    gc.draw(img, "MIDWEST FREIGHT", 512, 118, 86, navy, bold=True, align="center", max_w=820)
    gc.draw(img, "DETROIT, MI  -  GREAT LAKES CARRIER", 512, 146, 24, charcoal, bold=True, align="center", max_w=720)
    gc.draw(img, "5314", 94, 52, 30, charcoal, bold=True, align="center", max_w=120)
    gc.draw(img, "53'", wpx - 66, 52, 28, red, bold=True, align="center", max_w=90)

    # Alternating red & white DOT reflective conspicuity tape along the lower rub rail
    seg_w = 34
    for sx in range(24, wpx - 24, seg_w):
        ex = min(sx + seg_w - 2, wpx - 24)
        c_tape = red if ((sx // seg_w) % 2 == 0) else white
        img[hpx - 20:hpx - 8, sx:ex] = c_tape

    col = np.clip(img[::-1].copy(), 0.03, 0.95)
    orm = np.ones((hpx, wpx, 3), dtype=np.float32)
    orm[:, :, 0] = np.clip(1.0 - 0.30 * seam[::-1] - 0.16 * road_grime[::-1], 0.55, 1.0)
    orm[:, :, 1] = np.clip(0.50 + 0.14 * road_grime[::-1] + 0.08 * (n_lo[::-1] - 0.5), 0.35, 0.78)
    orm[:, :, 2] = 0.28
    h_map = (0.0022 * rib - 0.0014 * seam)[::-1]
    nrm = gw.height_to_normal(h_map, 1.0)
    return col, orm, nrm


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
    rgba[:, :, :3] = 0.04 + 0.48 * wire[:, :, None]
    rgba[:, :, 3] = 0.30 + 0.58 * wire
    return rgba


def fiberglass_image(size=256):
    """4-bay horizontal atlas of industrial clerestory fiberglass bays: dark steel mullions, vertical grime/soot
    gradient, interior truss shadows, and varied warm interior luminance (bright, medium, dim, and unlit bays)."""
    h, w = size, size * 4
    out = np.zeros((h, w, 3), dtype=np.float32)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / size
    v = yy / size  # v=0 bottom, v=1 top in Blender image coords

    # 4 bay presets: (luminance_scale, tint_rgb, seed_offset)
    bay_specs = (
        (0.92, np.array([1.00, 0.76, 0.44], dtype=np.float32), 11),  # Slot 0: active press bay, bright warm amber
        (0.56, np.array([0.96, 0.72, 0.42], dtype=np.float32), 29),  # Slot 1: working bay, medium warm sodium glow
        (0.24, np.array([0.82, 0.64, 0.42], dtype=np.float32), 47),  # Slot 2: dim shadowed aisle bay
        (0.055, np.array([0.36, 0.44, 0.52], dtype=np.float32), 71), # Slot 3: unlit bay, dark dusty glass
    )
    mullion_col = np.array([0.020, 0.018, 0.017], dtype=np.float32)

    for slot, (lum_scale, tint, seed) in enumerate(bay_specs):
        fib = gw.fbm((size, size), 72, seed, 3, periodic=True)
        coarse = gw.fbm((size, size), 10, seed + 3, 3, periodic=True)
        streak = np.repeat(gw.fbm((8, size), 36, seed + 7, 3, periodic=True)[:1], size, axis=0)
        # Subtle vertical industrial grime & soot gradient: heavy dirt near top eave drip and bottom sill splash.
        top_soot = np.clip((v - 0.62) / 0.38, 0.0, 1.0) ** 1.35
        bot_grime = np.clip((0.36 - v) / 0.36, 0.0, 1.0) ** 1.25
        rain_run = np.clip(streak * 1.45 - 0.32, 0.0, 1.0) * (0.35 + 0.65 * (1.0 - v))
        grime = np.clip(0.42 * top_soot + 0.46 * bot_grime + 0.34 * rain_run + 0.14 * coarse, 0.0, 0.78)
        # Soft localized high-bay lamp hotspot + subtle diagonal roof truss shadow silhouette behind the glazing.
        lamp_glow = 0.76 + 0.30 * np.exp(-((u - 0.50) / 0.34) ** 2 - ((v - 0.56) / 0.38) ** 2)
        truss = 1.0 - 0.18 * np.exp(-((np.abs((u * 2.0) % 1.0 - v) / 0.06) ** 2))
        lum = (0.74 + 0.18 * fib) * lamp_glow * truss * (1.0 - grime) * lum_scale
        bay = lum[:, :, None] * tint[None, None, :]

        # Crisp dark industrial steel outer frame + 3 vertical mullions (4 panes wide) + 2 horizontal transoms (3 panes high).
        frame = (u < 0.032) | (u > 0.968) | (v < 0.055) | (v > 0.945)
        v_mul = (np.abs(u - 0.25) < 0.018) | (np.abs(u - 0.50) < 0.022) | (np.abs(u - 0.75) < 0.018)
        h_mul = (np.abs(v - 0.34) < 0.024) | (np.abs(v - 0.67) < 0.024)
        steel = frame | v_mul | h_mul
        # Slight dark grime halo tucked right beside every steel mullion bar.
        near_m = (
            (np.abs(u - 0.25) < 0.036) | (np.abs(u - 0.50) < 0.042) | (np.abs(u - 0.75) < 0.036)
            | (np.abs(v - 0.34) < 0.048) | (np.abs(v - 0.67) < 0.048)
        )
        bay[near_m] *= 0.74
        bay[steel] = mullion_col
        out[:, slot * size:(slot + 1) * size] = bay
    return np.clip(out, 0.0, 1.0)


# ---------------------------------------------------------------------------
# Ground
# ---------------------------------------------------------------------------
BASINS = [
    (-20.0, (ROW_A[1] + ROW_B[0]) / 2),
    (-4.5, (ROW_A[1] + ROW_B[0]) / 2),
    (12.0, (ROW_C[1] + ROW_D[0]) / 2),
    (26.0, (ROW_C[1] + ROW_D[0]) / 2),
]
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
        for off in (-1.65, -0.45, 0.45, 1.65):
            tone *= 1.0 - 0.11 * np.exp(-((Z - zc - off) ** 2) / 0.45)
    # Subtle dual tire-wear tracks turning out toward the exit drive lane.
    drive_xc = (DRIVE_X[0] + DRIVE_X[1]) / 2
    for xoff in (-0.82, 0.82):
        tone *= 1.0 - 0.13 * np.exp(-((X - drive_xc - xoff) ** 2) / 0.35) * np.clip((Z - 28.0) / 4.0, 0.0, 1.0)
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
    """Single weathered precast concrete wheel stop per parking bay (never duplicate yellow/gray pairs)."""

    def one(bm):
        # Swept trapezoidal precast concrete curb: 1.70 m long, 0.17 m base, 0.105 m top, 0.13 m high.
        L = 1.70
        prof = [(-0.085, -0.015), (0.085, -0.015), (0.064, 0.110), (0.046, 0.130), (-0.046, 0.130), (-0.064, 0.110)]
        gw.bm_sweep(bm, [(-L / 2, 0.0, 0.0), (L / 2, 0.0, 0.0)], prof, (0, 1, 0), closed_profile=True, uv_scale=1.0)
        # Dual recessed anchor pin holes with dark rebar cap washers on the top face.
        for px in (-0.52, 0.52):
            gw.bm_cyl(bm, (px, 0.127, 0.0), (px, 0.136, 0.0), 0.022, segs=10, uv_scale=1.0)

    src = pc.bm_obj("_wheel_stop_src", one, [m["concrete"]], smooth_angle=32)
    stops = []
    # One wheel stop per perimeter stall (Rows A and D) plus ONE shared center wheel stop along the back-to-back
    # Row B / Row C dividing line (ROW_B[1] == ROW_C[0]) so opposing stalls never show duplicate parallel curbs.
    row_specs = (
        ("A", ROW_A[0] + 0.62, 0.0),
        ("BC", ROW_B[1], 0.0),
        ("D", ROW_D[1] - 0.58, 180.0),
    )
    for row, face, base_yaw in row_specs:
        for i in range(36):
            x_raw = stall_x(i)
            if row == "A" and (HATCH[0] - 1.0 < x_raw < SMOKE_PAD[1] + 1.2 or OHD_X0 - 1.5 < x_raw < OHD_X1 + 1.5):
                continue
            if row == "D" and not (4 <= i < 34):
                continue
            if abs(x_raw) > 28.0 and RNG.random() < 0.08:
                continue
            x = x_raw + RNG.normal(0, 0.03)
            yaw = RNG.normal(0, 1.0) + base_yaw
            zf = face + RNG.normal(0, 0.015)
            gy = float(ground_height(np.array([x]), np.array([zf]))[0])
            o = pc.place_copy(src, f"plant_lot_wheel_stop_{row}{i}", (x, gy, zf), yaw, parent=root, linked=False)
            col = np.array(C["concrete"]) * (0.78 + 0.16 * RNG.random())
            pc.tint(o, col, grime=lambda q: (0.70 + 0.30 * np.clip(q[:, 1] / 0.130, 0, 1)) * (1.0 - 0.28 * (q[:, 1] > 0.131)))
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
        # Curb ramp: the slab slopes down to the lot over 1.2 m, with solid cheek return walls sealing both sides.
        pc.bm_quad(bm, (-1.6, 0.0, z1), (1.6, 0.0, z1), (1.6, WALK_Y, z1 - 1.2), (-1.6, WALK_Y, z1 - 1.2), uv_scale=uvs)
        # Left cheek wall at x = -1.6 (facing +x into the ramp) & right cheek wall at x = +1.6 (facing -x into the ramp).
        pc.bm_quad(bm, (-1.6, -0.02, z1), (-1.6, -0.02, z1 - 1.2), (-1.6, WALK_Y, z1 - 1.2), (-1.6, WALK_Y, z1), uv_scale=uvs)
        pc.bm_quad(bm, (1.6, -0.02, z1 - 1.2), (1.6, -0.02, z1), (1.6, WALK_Y, z1), (1.6, WALK_Y, z1 - 1.2), uv_scale=uvs)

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
    # Concrete catch-basin collar aprons framing each recessed storm drain.
    def collars(bm):
        for bx, bz in BASINS:
            y = float(ground_height(np.array([bx]), np.array([bz]))[0])
            for (cx, cz, sx, sz) in (
                (bx, bz - 0.44, 1.02, 0.14),
                (bx, bz + 0.44, 1.02, 0.14),
                (bx - 0.44, bz, 0.14, 0.76),
                (bx + 0.44, bz, 0.14, 0.76),
            ):
                gw.bm_box(bm, (cx, y - 0.008, cz), (sx, 0.03, sz), bevel=0.006, segs=1, uv_scale=1.0)

    col_obj = pc.bm_obj("plant_lot_basin_collars", collars, [m["concrete"]], parent=root, smooth_angle=30)
    pc.tint(col_obj, C["concrete"], grime=lambda q: 0.62)

    # Heavy recessed cast-iron storm-drain frames, slotted grate bars, cross ribs, and dark sump floor.
    def grates(bm):
        for bx, bz in BASINS:
            y = float(ground_height(np.array([bx]), np.array([bz]))[0])
            # Outer cast-iron curb frame (recessed slightly below collar lip)
            for (cx, cz, sx, sz) in (
                (bx, bz - 0.34, 0.76, 0.08),
                (bx, bz + 0.34, 0.76, 0.08),
                (bx - 0.34, bz, 0.08, 0.60),
                (bx + 0.34, bz, 0.08, 0.60),
            ):
                gw.bm_box(bm, (cx, y - 0.006, cz), (sx, 0.026, sz), bevel=0.004, segs=1, uv_scale=1.0)
            # 9 heavy slotted cast-iron grate bars + 2 cross-tie stiffener ribs
            for k in range(9):
                gx = bx - 0.26 + k * 0.065
                gw.bm_box(bm, (gx, y - 0.008, bz), (0.024, 0.022, 0.60), uv_scale=1.0)
            for rz in (-0.15, 0.15):
                gw.bm_box(bm, (bx, y - 0.011, bz + rz), (0.60, 0.016, 0.026), uv_scale=1.0)
            # Dark recessed catch-basin sump floor beneath the slots
            gw.bm_box(bm, (bx, y - 0.12, bz), (0.66, 0.02, 0.66), uv_scale=1.0)

    g = pc.bm_obj("plant_lot_catch_basins", grates, [m["cast_iron"]], parent=root, smooth_angle=30)
    pc.tint(g, (0.85, 0.76, 0.68), grime=lambda q: np.where(q[:, 1] < -0.09, 0.12, 0.85 + 0.15 * np.sin(q[:, 0] * 17.0 + q[:, 2] * 13.0)))

    def puddles(bm):
        # Soft radially feathered damp-asphalt wet rings tightly hugging the catch basins (no orphaned empty-stall ovals).
        uv = bm.loops.layers.uv.verify()
        for (px, pz) in BASINS:
            r = 0.88
            y = float(ground_height(np.array([px]), np.array([pz]))[0]) + 0.004
            f = pc.bm_quad(bm, (px - r, y, pz + r), (px + r, y, pz + r), (px + r, y, pz - r), (px - r, y, pz - r))
            for lp, (uu, vv) in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
                lp[uv].uv = (uu, vv)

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
        # Weathered runoff & oil-sheen rings around each storm drain grate.
        for idx, (bx, bz) in enumerate(BASINS):
            s = 1.65
            k = idx % 4
            u0, v0 = (k % 2) * 0.5, (k // 2) * 0.5
            y = float(ground_height(np.array([bx]), np.array([bz]))[0]) + 0.007
            f = pc.bm_quad(bm, (bx - s, y, bz + s), (bx + s, y, bz + s), (bx + s, y, bz - s), (bx - s, y, bz - s))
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
    # Map each clerestory bay (8 ribs = 2.4384 m wide, separated by 4 steel ribs) into one of the 4 atlas slots
    # (0=bright warm, 1=medium warm, 2=dim dusty, 3=unlit dark) so bays vary naturally along the facade.
    bay_stride = 12 * pitch
    bay_w = 8 * pitch
    bay_slots = (3, 2, 1, 3, 2, 1, 0, 2, 1, 0, 1, 3, 0, 1, 2, 0, 1, 3, 2, 1, 0, 2, 3, 1, 2, 3, 2, 3)
    uvl = glow.data.uv_layers[0].data
    loops = np.empty(len(glow.data.loops), dtype=np.int32)
    glow.data.loops.foreach_get("vertex_index", loops)
    vv = np.array(glow_v, dtype=np.float32)[loops]
    bay_idx = np.floor((vv[:, 0] - FX0 + 1e-4) / bay_stride).astype(np.int32)
    local_u = np.clip(((vv[:, 0] - FX0) - bay_idx * bay_stride) / bay_w, 0.0, 1.0)
    slots = np.array([bay_slots[int(b) % len(bay_slots)] for b in bay_idx], dtype=np.float32)
    u_atlas = (slots + 0.015 + 0.970 * local_u) * 0.25
    v_atlas = np.clip((vv[:, 1] - band[0]) / (band[1] - band[0]), 0.0, 1.0)
    uv = np.stack([u_atlas, v_atlas], 1)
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
        # 3D dark steel clerestory window perimeter frames, horizontal transom, and vertical center mullions.
        pitch_c = 0.3048
        n_c = int((FX1 - FX0) / pitch_c)
        n_bays = (n_c + 11) // 12
        by0, by1 = 8.65, 9.75
        bym = 0.5 * (by0 + by1)
        bh = by1 - by0
        for b_i in range(n_bays):
            bx0 = FX0 + b_i * 12 * pitch_c
            bx1 = min(FX1, bx0 + 8 * pitch_c)
            bw = bx1 - bx0
            if bw < 0.4:
                continue
            bxc = 0.5 * (bx0 + bx1)
            # Top header drip lip and bottom sill ledge
            gw.bm_box(bm, (bxc, by1 + 0.025, 0.052), (bw + 0.08, 0.055, 0.075), uv_scale=1.0)
            gw.bm_box(bm, (bxc, by0 - 0.025, 0.052), (bw + 0.08, 0.055, 0.075), uv_scale=1.0)
            # Side jambs + center vertical steel mullion + quarter mullions
            for mx in (bx0, bx0 + bw * 0.25, bxc, bx0 + bw * 0.75, bx1):
                mw = 0.065 if (mx == bx0 or mx == bx1) else (0.052 if mx == bxc else 0.036)
                gw.bm_box(bm, (mx, bym, 0.046), (mw, bh + 0.02, 0.052), uv_scale=1.0)
            # Two horizontal steel transom muntin bars across the bay
            for ty in (by0 + bh * 0.34, by0 + bh * 0.67):
                gw.bm_box(bm, (bxc, ty, 0.044), (bw, 0.042, 0.044), uv_scale=1.0)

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
        # Brushed-aluminum kick plate with mounting screws, stainless threshold sill, lever handle, and overhead closer.
        gw.bm_box(bm, (DOOR_W / 2, 0.145, 0.0475), (DOOR_W - 0.045, 0.28, 0.003), bevel=0.001, segs=1, uv_scale=2.0)
        for sx in (0.045, DOOR_W / 2, DOOR_W - 0.045):
            for sy in (0.025, 0.265):
                gw.bm_cyl(bm, (sx, sy, 0.048), (sx, sy, 0.052), 0.005, segs=8)
        hx = DOOR_W - 0.07
        gw.bm_cyl(bm, (hx, 1.0, 0.045), (hx, 1.0, 0.062), 0.034, segs=20)
        gw.bm_cyl(bm, (hx, 1.0, 0.062), (hx, 1.0, 0.10), 0.011, segs=12)
        gw.bm_tube(bm, gw.arc_pts((hx - 0.03, 1.0, 0.10), 0.03, 0.0, math.pi * 0.5, (1, 0, 0), (0, 0, 1), 6)
                   + [(hx - 0.13, 1.0, 0.13)], 0.009, segs=10)
        gw.bm_cyl(bm, (hx, 1.0, 0.098), (hx, 1.0, 0.104), 0.008, segs=10)
        gw.bm_cyl(bm, (hx, 0.93, 0.045), (hx, 0.93, 0.058), 0.017, segs=16)
        # Hydraulic aluminum door closer body on top rail + articulated arm to header.
        gw.bm_box(bm, (0.28, DOOR_H - 0.07, 0.075), (0.24, 0.055, 0.055), bevel=0.005, segs=1, uv_scale=2.0)
        gw.bm_cyl(bm, (0.36, DOOR_H - 0.05, 0.095), (0.50, DOOR_H + 0.02, 0.13), 0.007, segs=8)
        gw.bm_cyl(bm, (0.50, DOOR_H + 0.02, 0.13), (0.40, DOOR_H + 0.04, 0.03), 0.007, segs=8)

    pc.bm_obj("plant_lot_door_hardware", hardware, [m["brushed_metal"]], parent=hinge, smooth_angle=40)

    # Brushed-aluminum threshold sill plate at the base of the door frame.
    def sill(bm):
        gw.bm_box(bm, (0.0, 0.018, 0.025), (0.98, 0.022, 0.16), bevel=0.004, segs=1, uv_scale=2.0)

    pc.bm_obj("plant_lot_door_sill", sill, [m["brushed_metal"]], parent=root, smooth_angle=30)

    def glass(bm):
        pc.bm_quad(bm, (lite_x0, lite_y0, 0.03), (lite_x1, lite_y0, 0.03), (lite_x1, lite_y1, 0.03), (lite_x0, lite_y1, 0.03), uv_scale=1 / 0.1)

    pc.bm_obj("plant_lot_door_glass", glass, [m["wireglass"]], parent=hinge, smooth_angle=None)

    # Warm-lit interior vestibule enclosure directly behind the door vision panel so glass shows soft interior glow.
    def vestibule(bm):
        pc.bm_quad(bm, (-0.52, 0.0, -0.78), (0.52, 0.0, -0.78), (0.52, 2.22, -0.78), (-0.52, 2.22, -0.78))
        pc.bm_quad(bm, (-0.52, 0.0, -0.09), (-0.52, 0.0, -0.78), (-0.52, 2.22, -0.78), (-0.52, 2.22, -0.09))
        pc.bm_quad(bm, (0.52, 0.0, -0.78), (0.52, 0.0, -0.09), (0.52, 2.22, -0.09), (0.52, 2.22, -0.78))
        pc.bm_quad(bm, (-0.52, 2.22, -0.09), (0.52, 2.22, -0.09), (0.52, 2.22, -0.78), (-0.52, 2.22, -0.78))

    pc.bm_obj("plant_lot_vestibule_box", vestibule, [m["vestibule_glow"]], parent=root, smooth_angle=None)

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
    """Weathered backlit polycarbonate face: five aged fluorescent tubes behind sun-yellowed acrylic, one failing tube,
    oxidized Michigan rust/grime streaks dripping from the top frame corners, and dead insects along the bottom channel."""
    yy, xx = np.mgrid[0:hpx, 0:wpx].astype(np.float32)
    u, v = xx / wpx, yy / hpx                      # v = 0 at the top row
    tubes = [0.14, 0.32, 0.5, 0.68, 0.86]
    lum = np.full((hpx, wpx), 0.44, dtype=np.float32)
    for k, ty in enumerate(tubes):
        gain = np.ones_like(u)
        if k == 2:
            gain = np.where((u > 0.52) & (u < 0.81), 0.32, 1.0)          # a failing tube: dim over a stretch
        lum += 0.25 * gain * np.exp(-((v - ty) ** 2) / (2 * 0.075 ** 2))
    # Tube ends and sockets: deeper vignette near the frame corners and perimeter retainers.
    edge_u = np.clip(np.minimum(u, 1 - u) / 0.085, 0, 1)
    edge_v = np.clip(np.minimum(v, 1 - v) / 0.16, 0, 1)
    lum *= (0.62 + 0.38 * edge_u) * (0.74 + 0.26 * edge_v)
    # Corner grime & aged Michigan rain-runoff rust streaks weeping downward from the top bronze frame and bracket bolts.
    streak_n = gw.fbm((hpx, wpx), 18, seed + 4, 3)
    vert_streaks = np.repeat(gw.fbm((16, wpx), 42, seed + 7, 3)[:1, :], hpx, axis=0)
    corner_mask = (1.0 - edge_u) * np.clip(1.0 - v / 0.62, 0.0, 1.0) + 0.65 * (1.0 - edge_u) * np.clip((v - 0.55) / 0.45, 0.0, 1.0)
    top_drip = np.exp(-v / (0.14 + 0.26 * vert_streaks)) * np.clip((vert_streaks - 0.44) * 2.2, 0.0, 1.0)
    # Extra rust runoff stains aligned beneath the four top mounting standoff brackets.
    bolt_rust = np.zeros_like(u)
    for bu in (0.075, 0.333, 0.667, 0.925):
        bolt_rust += np.exp(-((u - bu) / 0.022) ** 2) * np.exp(-v / 0.34)
    rust_stain = np.clip(0.55 * corner_mask + 0.48 * top_drip + 0.42 * bolt_rust, 0.0, 0.85) * (0.70 + 0.30 * streak_n)
    # Bugs and grit settle in the bottom channel; a water line above them.
    bottom = np.clip((v - 0.86) / 0.14, 0, 1)
    specks = (gw.fbm((hpx, wpx), 90, seed, 2) > 0.55).astype(np.float32)
    lum *= 1.0 - bottom * (0.40 + 0.42 * specks)
    lum *= 1.0 - 0.10 * np.exp(-((v - 0.86) ** 2) / (2 * 0.012 ** 2))
    lum *= 0.91 + 0.09 * gw.fbm((hpx, wpx), 16, seed + 1, 3)
    # Aged warm ivory polycarbonate base (toned down from stark white) blended with warm rust-brown frame stains.
    base_col = np.stack([lum * 0.84, lum * 0.78, lum * 0.67], -1)
    rust_rgb = np.array([0.28, 0.16, 0.09], dtype=np.float32)
    col = base_col * (1.0 - 0.52 * rust_stain[:, :, None]) + rust_rgb[None, None, :] * (0.34 * rust_stain[:, :, None])
    return np.clip(col / 1.18, 0.0, 1.0).astype(np.float32)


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
    pc.tint(b, C["bronze"], grime=lambda q: 0.72 + 0.26 * np.clip((q[:, 1] - cy + h / 2) / h, 0, 1))

    def face(bm):
        f = pc.bm_quad(bm, (cx - w / 2, cy - h / 2, zf), (cx + w / 2, cy - h / 2, zf), (cx + w / 2, cy + h / 2, zf),
                       (cx - w / 2, cy + h / 2, zf))
        uv = bm.loops.layers.uv.verify()
        for lp in f.loops:
            x, y = lp.vert.co.x, lp.vert.co.z           # Blender coords: z is up
            lp[uv].uv = ((x - (cx - w / 2)) / w, (y - (cy - h / 2)) / h)

    face_mat = glow_material("pl_sign_face", gw.np_image("pl_sign_face_color", sign_face_image()), (0.93, 0.85, 0.71), 0.78)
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

    for nm, fn, col in (("plant_lot_main_sign_logo", logo_navy, C["blue"]), ("plant_lot_main_sign_logo_h", logo_white, (0.82, 0.80, 0.74)),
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

    # Galvanized steel industrial smokers' bench bolted to the pad along the block wall (clear of picnic table & smoker).
    def metal_bench(bm):
        bx, bz, blen = 10.1, 0.52, 1.85
        # Three contoured galvanized steel seat slats + two backrest slats.
        for dz in (-0.15, 0.0, 0.15):
            gw.bm_box(bm, (bx, WALK_Y + 0.44, bz + dz), (blen, 0.028, 0.11), bevel=0.005, segs=1, uv_scale=2.0)
        for dy in (0.64, 0.80):
            gw.bm_box(bm, (bx, WALK_Y + dy, bz - 0.24), (blen, 0.11, 0.026), bevel=0.005, segs=1, uv_scale=2.0)
        # Tubular galvanized leg frames, armrests, and bolted concrete base plates.
        for sx in (-blen / 2 + 0.18, 0.0, blen / 2 - 0.18):
            lx = bx + sx
            gw.bm_box(bm, (lx, WALK_Y + 0.01, bz), (0.08, 0.02, 0.52), uv_scale=2.0)
            gw.bm_cyl(bm, (lx, WALK_Y + 0.02, bz + 0.20), (lx, WALK_Y + 0.43, bz + 0.20), 0.022, segs=10)
            gw.bm_cyl(bm, (lx, WALK_Y + 0.02, bz - 0.22), (lx, WALK_Y + 0.84, bz - 0.24), 0.022, segs=10)
            gw.bm_cyl(bm, (lx, WALK_Y + 0.43, bz + 0.20), (lx, WALK_Y + 0.43, bz - 0.23), 0.020, segs=10)
            if sx != 0.0:
                gw.bm_cyl(bm, (lx, WALK_Y + 0.43, bz + 0.20), (lx, WALK_Y + 0.61, bz + 0.20), 0.018, segs=10)
                gw.bm_cyl(bm, (lx, WALK_Y + 0.61, bz + 0.20), (lx, WALK_Y + 0.61, bz - 0.23), 0.018, segs=10)

    pc.bm_obj("plant_lot_smoker_bench_metal", metal_bench, [m["galv"]], parent=root, smooth_angle=35)

    # Wall-mounted brushed-stainless ash urns / cigarette butt receptacles (by the door sign and smokers' pad).
    def ash_urns(bm):
        for ux, uy in ((2.15, 0.96), (7.75, 0.90)):
            # Wall mounting backplate & brackets
            gw.bm_box(bm, (ux, uy + 0.18, 0.012), (0.14, 0.38, 0.018), bevel=0.003, segs=1, uv_scale=2.0)
            gw.bm_box(bm, (ux, uy + 0.06, 0.055), (0.08, 0.022, 0.09), uv_scale=2.0)
            gw.bm_box(bm, (ux, uy + 0.30, 0.055), (0.08, 0.022, 0.09), uv_scale=2.0)
            # Cylindrical brushed stainless canister + domed snuff-out hood
            gw.bm_cyl(bm, (ux, uy, 0.105), (ux, uy + 0.34, 0.105), 0.055, segs=18, uv_scale=2.0)
            gw.bm_lathe(bm, (ux, uy + 0.34, 0.105), (0, 1, 0),
                        [(0.058, 0.0), (0.058, 0.025), (0.042, 0.055), (0.0, 0.065)], segs=18)
            gw.bm_cyl(bm, (ux, uy - 0.015, 0.105), (ux, uy, 0.105), 0.048, segs=16)

    pc.bm_obj("plant_lot_ash_urns", ash_urns, [m["brushed_metal"]], parent=root, smooth_angle=40)


def build_transformer_and_bollards(m, root):
    """Pad-mounted electrical transformer east of the smokers' pad + yellow steel pipe safety bollards."""
    tx, tz = 14.3, 0.65

    def pad(bm):
        gw.bm_box(bm, (tx, WALK_Y + 0.06, tz), (1.85, 0.12, 1.25), bevel=0.012, segs=1, uv_scale=1.0)

    pd = pc.bm_obj("plant_lot_transformer_pad", pad, [m["concrete"]], parent=root, smooth_angle=30)
    pc.tint(pd, C["concrete"], grime=lambda q: 0.72)

    def cabinet(bm):
        by = WALK_Y + 0.12
        # Main pad-mounted steel enclosure
        gw.bm_box(bm, (tx, by + 0.62, tz), (1.36, 1.24, 0.90), bevel=0.015, segs=1, uv_scale=1.0)
        # Overhanging drip-edge lid
        gw.bm_box(bm, (tx, by + 1.26, tz), (1.44, 0.05, 0.98), bevel=0.008, segs=1, uv_scale=1.0)
        # Front cabinet door split & padlock latch
        gw.bm_box(bm, (tx, by + 0.62, tz + 0.455), (0.015, 1.12, 0.01), uv_scale=1.0)
        gw.bm_box(bm, (tx + 0.06, by + 0.62, tz + 0.465), (0.06, 0.12, 0.03), uv_scale=1.0)
        # Cooling radiator fins on both sides
        for sgn in (-1, 1):
            for k in range(6):
                fz = tz - 0.30 + k * 0.12
                gw.bm_box(bm, (tx + sgn * 0.74, by + 0.64, fz), (0.12, 0.96, 0.022), uv_scale=1.0)
        # Twin galvanized rigid conduit risers up the block wall
        for cx in (tx - 0.22, tx + 0.22):
            gw.bm_cyl(bm, (cx, by + 1.24, tz - 0.25), (cx, BLOCK_H + 0.6, tz - 0.25), 0.038, segs=10)
            gw.bm_cyl(bm, (cx, BLOCK_H + 0.6, tz - 0.25), (cx, BLOCK_H + 0.6, -0.02), 0.038, segs=10)

    tr = pc.bm_obj("plant_lot_transformer", cabinet, [m["paint"]], parent=root, smooth_angle=30)
    pc.tint(tr, pc.hexc("#284331"), grime=lambda q: pc.ground_dirt(q, 0.55, 0.35))

    # Yellow HIGH VOLTAGE warning plate on the transformer front face.
    def hv_plate(bm):
        gw.bm_box(bm, (tx - 0.28, WALK_Y + 0.96, tz + 0.458), (0.28, 0.18, 0.004), uv_scale=1.0)

    hp = pc.bm_obj("plant_lot_transformer_sign", hv_plate, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(hp, C["yellow"])
    ht = pc.text_object("plant_lot_transformer_sign_text", "HIGH VOLTAGE", 0.032, m["paint"],
                        (tx - 0.28, WALK_Y + 0.95, tz + 0.462), (1, 0, 0), (0, 1, 0), depth=0.001, parent=root, max_width=0.25)
    pc.tint(ht, C["black"])

    # Yellow steel pipe safety bollards guarding the transformer pad, building corners, and entrance sidewalk flanks.
    bollards(m, root, "plant_lot_transformer_bollards", [
        (tx - 0.95, 1.48), (tx, 1.48), (tx + 0.95, 1.48), (tx - 0.95, 0.58),
    ])
    bollards(m, root, "plant_lot_corner_bollards", [
        (FX0 + 0.65, 0.65), (FX0 + 0.65, 1.75),
        (FX1 - 0.65, 0.65), (FX1 - 0.65, 1.75),
        (-2.25, 2.05), (2.25, 2.05),
    ])


def build_poles(m, root):
    """30 ft square steel poles on chamfered concrete plinths with bolted steel baseplates, 4 anchor bolts, and shoebox HPS heads."""
    seam = ROW_B[1]
    poles = [(STALL_X0 + k * STALL_W, seam, 2) for k in (4, 13, 22, 31)] + [(x, ROW_D[1] + 1.1, 1) for x in (-30.0, -4.0, 22.0)]
    H = 8.4

    def steel(bm):
        # mat 0: dark bronze powder-coated pole shaft, baseplate, gussets & shoebox arms;
        # mat 1: galvanized steel anchor bolts, leveling nuts, washers & hand-hole screws.
        for x, z, heads in poles:
            # Dark grout shim pad + heavy beveled square steel baseplate (0.34 x 0.028 x 0.34 m) sitting at y = 0.772..0.800.
            gw.bm_box(bm, (x, 0.766, z), (0.28, 0.014, 0.28), mat=0, bevel=0.003, segs=1, uv_scale=1.0)
            gw.bm_box(bm, (x, 0.786, z), (0.34, 0.028, 0.34), mat=0, bevel=0.005, segs=1, uv_scale=1.0)
            # Four welded triangular corner stiffener gussets bracing the square pole shaft to the baseplate.
            for sx, sz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                gw.bm_box(bm, (x + sx * 0.088, 0.838, z + sz * 0.088),
                          (0.054 if sx else 0.014, 0.078, 0.054 if sz else 0.014), mat=0, bevel=0.002, segs=1, uv_scale=1.0)
            # Four exposed galvanized anchor bolts (leveling nut, washer, hex top nut, threaded stud) at baseplate corners.
            for sx in (-1, 1):
                for sz in (-1, 1):
                    bx_, bz_ = x + sx * 0.130, z + sz * 0.130
                    gw.bm_cyl(bm, (bx_, 0.758, bz_), (bx_, 0.773, bz_), 0.016, mat=1, segs=6)
                    gw.bm_cyl(bm, (bx_, 0.799, bz_), (bx_, 0.805, bz_), 0.022, mat=1, segs=12)
                    gw.bm_cyl(bm, (bx_, 0.805, bz_), (bx_, 0.823, bz_), 0.017, mat=1, segs=6)
                    gw.bm_cyl(bm, (bx_, 0.823, bz_), (bx_, 0.844, bz_), 0.011, mat=1, segs=10)
            # Square tapered-look steel light pole shaft + lower electrical hand-hole cover plate with stainless screws.
            gw.bm_box(bm, (x, (0.80 + H) / 2, z), (0.127, H - 0.80, 0.127), mat=0, bevel=0.006, segs=1, uv_scale=1.0)
            gw.bm_box(bm, (x, 1.32, z + 0.066), (0.072, 0.145, 0.008), mat=0, bevel=0.002, segs=1, uv_scale=1.0)
            for sy_h in (1.275, 1.365):
                gw.bm_cyl(bm, (x, sy_h, z + 0.069), (x, sy_h, z + 0.074), 0.005, mat=1, segs=6)
            dirs = [(0, 1), (0, -1)] if heads == 2 else [(0, -1)]
            for dx, dz in dirs:
                ax, az = x + dx * 1.2, z + dz * 1.2
                gw.bm_box(bm, ((x + ax) / 2, H - 0.12, (z + az) / 2), (0.09 if dz else 1.2, 0.09, 1.2 if dz else 0.09), mat=0, uv_scale=1.0)
                gw.bm_box(bm, (ax, H - 0.12, az + dz * 0.25), (0.46, 0.2, 0.66), mat=0, bevel=0.02, segs=1, uv_scale=1.0)

    s = pc.bm_obj("plant_lot_poles", steel, [m["paint"], m["galv"]], parent=root, smooth_angle=35)
    pc.tint(s, C["bronze"], grime=lambda q: 0.9)

    def bases(bm):
        # Chamfered precast concrete light-pole plinths: flared curb collar, cylindrical pier, and 45 deg beveled crown.
        prof = [
            (0.0, -0.05),
            (0.345, -0.05),
            (0.345, 0.045),
            (0.320, 0.075),
            (0.312, 0.700),
            (0.268, 0.758),
            (0.0, 0.760),
        ]
        for x, z, _ in poles:
            gw.bm_lathe(bm, (x, 0.0, z), (0, 1, 0), prof, segs=28, uv_scale=1.0)

    b = pc.bm_obj("plant_lot_pole_bases", bases, [m["concrete"]], parent=root, smooth_angle=38)
    pc.tint(b, C["concrete"], grime=lambda q: 0.74 + 0.26 * np.clip(q[:, 1] / 0.76, 0, 1))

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

    # Gravel road shoulders meeting plant_road.glb seamlessly at x = 180.
    def shoulders(bm):
        for (xa, xb) in ((-160.0, DRIVE_X[0] - 0.5), (DRIVE_X[1] + 0.5, 180.0)):
            pc.bm_quad(bm, (xa, -0.015, 50.0), (xb, -0.015, 50.0), (xb, -0.015, 48.6), (xa, -0.015, 48.6), uv_scale=1 / 2.0)
        pc.bm_quad(bm, (-160.0, -0.015, 58.9), (180.0, -0.015, 58.9), (180.0, -0.015, 57.5), (-160.0, -0.015, 57.5), uv_scale=1 / 2.0)

    sh = pc.bm_obj("plant_lot_road_shoulders", shoulders, [m["concrete"]], parent=root, smooth_angle=None)
    pc.tint(sh, (0.34, 0.32, 0.28), grime=lambda q: 0.82 + 0.18 * np.sin(q[:, 0] * 0.7 + q[:, 2] * 2.1))

    def road_lines(bm):
        x = -160.0
        while x < 180.0:
            pc.bm_strip_on_ground(bm, (x, 53.65), (x + 3.0, 53.65), 0.1, 0.0, uv_len=0.9)
            x += 9.0

    rl = pc.bm_obj("plant_lot_road_lines", road_lines, [m["line"]], parent=root, smooth_angle=None)
    pc.tint(rl, C["line"])

    # White fog/edge lines along both sides of the county road (gapped cleanly at the plant drive apron).
    def road_edges(bm):
        for (xa, xb) in ((-160.0, DRIVE_X[0] - 0.5), (DRIVE_X[1] + 0.5, 180.0)):
            pc.bm_strip_on_ground(bm, (xa, 50.25), (xb, 50.25), 0.1, 0.0, uv_len=0.9)
        pc.bm_strip_on_ground(bm, (-160.0, 57.25), (180.0, 57.25), 0.1, 0.0, uv_len=0.9)

    re_ = pc.bm_obj("plant_lot_road_edge_lines", road_edges, [m["line"]], parent=root, smooth_angle=None)
    pc.tint(re_, C["white"])

    # Tapered creosote timber utility poles along the south roadside with double crossarms, steel V-braces,
    # ceramic pin insulators, distribution transformers, streetlights, and sagging conductors.
    pole_xs = np.arange(-150.0, 175.0, 42.0)

    def poles(bm):
        for x in pole_xs:
            gw.bm_cyl(bm, (x, -0.5, 59.5), (x, 11.2, 59.5), 0.16, segs=10, radius2=0.115)
            # Double timber crossarms bolted to pole top
            for dx in (-0.11, 0.11):
                gw.bm_box(bm, (x + dx, 10.45, 59.5), (0.09, 0.11, 2.55), uv_scale=1.0)
            # Diagonal steel V-braces under crossarms
            for sz in (-0.75, 0.75):
                gw.bm_cyl(bm, (x, 9.75, 59.5), (x, 10.42, 59.5 + sz), 0.016, segs=6)
            # Secondary lower crossarm / telecom bracket
            gw.bm_box(bm, (x, 7.8, 59.35), (0.08, 0.08, 0.35), uv_scale=1.0)
        # Primary conductors + lower neutral/telecom bundle cable
        for off in (-1.08, 0.0, 1.08):
            for xa, xb in zip(pole_xs[:-1], pole_xs[1:]):
                gw.bm_tube(bm, gw.sag_curve((xa, 10.65, 59.5 + off), (xb, 10.65, 59.5 + off), 0.72, n=10), 0.010, segs=4)
        for xa, xb in zip(pole_xs[:-1], pole_xs[1:]):
            gw.bm_tube(bm, gw.sag_curve((xa, 7.8, 59.22), (xb, 7.8, 59.22), 0.52, n=10), 0.014, segs=4)

    up = pc.bm_obj("plant_lot_utility_poles", poles, [m["paint"]], parent=root, smooth_angle=30)
    pc.tint(up, pc.hexc("#3d3226"), grime=lambda q: pc.ground_dirt(q, 1.4, 0.35))

    def pole_hardware(bm):
        for x in pole_xs:
            # Glazed ceramic pin insulators on crossarms
            for off in (-1.08, 0.0, 1.08):
                gw.bm_cyl(bm, (x, 10.50, 59.5 + off), (x, 10.66, 59.5 + off), 0.042, segs=8, radius2=0.028)
        # Cylindrical pole-mounted distribution transformer cans with porcelain bushings on select poles
        for tx in (18.0, 102.0):
            gw.bm_cyl(bm, (tx, 8.2, 59.05), (tx, 9.25, 59.05), 0.24, segs=14)
            for dz in (-0.09, 0.09):
                gw.bm_cyl(bm, (tx, 9.25, 59.05 + dz), (tx, 9.52, 59.05 + dz), 0.032, segs=8, radius2=0.022)
        # Cobra-head galvanized streetlight arms overhanging the road near the plant entrance
        for sx in (18.0, 60.0):
            gw.bm_tube(bm, [(sx, 8.8, 59.4), (sx, 9.3, 58.6), (sx, 9.55, 57.6)], 0.032, segs=8)
            gw.bm_box(bm, (sx, 9.52, 57.35), (0.32, 0.14, 0.56), bevel=0.02, segs=1, uv_scale=1.0)

    ph = pc.bm_obj("plant_lot_utility_hardware", pole_hardware, [m["galv"]], parent=root, smooth_angle=35)

    def road_lamp_lenses(bm):
        for sx in (18.0, 60.0):
            pc.bm_quad(bm, (sx - 0.12, 9.44, 57.15), (sx + 0.12, 9.44, 57.15), (sx + 0.12, 9.44, 57.55), (sx - 0.12, 9.44, 57.55))

    pc.bm_obj("plant_lot_road_lamp_lenses", road_lamp_lenses, [m["sodium"]], parent=root, smooth_angle=None)

    build_road_guardrails_and_signs(m, root)
    build_gatehouse_and_monument(m, root)
    build_shipping_dock_and_trailer(m, root)
    build_tree_lines(m, root)
    build_industrial_skyline(m, root)


def build_road_guardrails_and_signs(m, root):
    """Weathered galvanized W-beam steel road guardrails and crisp MUTCD roadside signs along the county road."""
    # W-beam guardrail sections on south shoulder (z = 58.65) and north shoulder (z = 48.85), clear of drive apron.
    runs = [
        ((-48.0, 58.65), (14.0, 58.65), -1.0),
        ((56.0, 58.65), (114.0, 58.65), -1.0),
        ((128.0, 58.65), (176.0, 58.65), -1.0),
        ((62.0, 48.85), (126.0, 48.85), 1.0),
    ]

    def rails(bm):
        for (x0, z0), (x1, z1), face_sgn in runs:
            L = x1 - x0
            # Closed-solid corrugated W-beam horizontal steel profile facing the road (visible from both sides).
            w_prof = [
                (0.0, 0.42), (0.045 * face_sgn, 0.45), (0.045 * face_sgn, 0.52),
                (0.008 * face_sgn, 0.56), (0.008 * face_sgn, 0.60),
                (0.045 * face_sgn, 0.64), (0.045 * face_sgn, 0.71), (0.0, 0.74),
                (-0.025 * face_sgn, 0.74), (-0.025 * face_sgn, 0.42),
            ]
            pts = [(x0, 0.0, z0), (x1, 0.0, z1)]
            prof_adj = [(-a, b) for (a, b) in w_prof]
            gw.bm_sweep(bm, pts, prof_adj, (0, 1, 0), closed_profile=True, uv_scale=1.0)
            # Flared bullnose terminal caps at both ends
            for xe in (x0, x1):
                gw.bm_box(bm, (xe, 0.58, z0 - 0.02 * face_sgn), (0.24, 0.31, 0.11), bevel=0.02, segs=1, uv_scale=1.0)
            # Grounded steel I-posts + block-outs every 2.0 m
            n_posts = max(2, int(round(L / 2.0)))
            for k in range(n_posts + 1):
                px = x0 + L * k / n_posts
                gw.bm_box(bm, (px, 0.30, z0 - 0.09 * face_sgn), (0.10, 0.96, 0.10), uv_scale=1.0)
                gw.bm_box(bm, (px, 0.58, z0 - 0.04 * face_sgn), (0.11, 0.32, 0.09), uv_scale=1.0)

    pc.bm_obj("plant_lot_road_guardrails", rails, [m["guardrail"]], parent=root, smooth_angle=35)

    # Crisp MUTCD roadside signs facing -x (eastbound drivers leaving Halvorsen Stamping):
    # SPEED LIMIT 35 at x = 74.0 and SIGNAL AHEAD diamond at x = 142.0 along south shoulder (z = 59.15).
    sign_mat = gw.pbr_material("pl_road_signs", color=gw.np_image("pl_road_signs_color", road_signs_atlas(512)),
                               roughness=0.42, metallic=0.14)

    def sign_posts(bm):
        for sx in (74.0, 142.0):
            gw.bm_box(bm, (sx, 1.12, 59.15), (0.06, 2.55, 0.06), uv_scale=1.0)
            # Aluminum backing plates behind each sign face
        gw.bm_box(bm, (74.02, 2.00, 59.15), (0.012, 0.92, 0.72), uv_scale=1.0)
        # Diamond backing plate for SIGNAL AHEAD (rotated 45 deg about x)
        sx, cy, cz, h = 142.02, 2.05, 59.15, 0.54
        pc.bm_quad(bm, (sx, cy - h, cz), (sx, cy, cz - h), (sx, cy + h, cz), (sx, cy, cz + h))

    pc.bm_obj("plant_lot_road_sign_posts", sign_posts, [m["galv"]], parent=root, smooth_angle=None)

    def sign_faces(bm):
        uv = bm.loops.layers.uv.verify()
        # SPEED LIMIT 35 plate facing -x (viewer looking east sees +z to their right, +y up).
        x = 73.988
        f1 = pc.bm_quad(bm, (x, 1.54, 58.79), (x, 1.54, 59.51), (x, 2.46, 59.51), (x, 2.46, 58.79))
        for lp, (uu, vv) in zip(f1.loops, ((0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (0.0, 1.0))):
            lp[uv].uv = (uu, vv)
        # SIGNAL AHEAD diamond facing -x (corners: bottom, right (+z), top, left (-z)).
        x2, cy, cz, h = 141.988, 2.05, 59.15, 0.54
        f2 = pc.bm_quad(bm, (x2, cy - h, cz), (x2, cy, cz + h), (x2, cy + h, cz), (x2, cy, cz - h))
        for lp, (uu, vv) in zip(f2.loops, ((0.75, 0.0), (1.0, 0.5), (0.75, 1.0), (0.5, 0.5))):
            lp[uv].uv = (uu, vv)

    pc.bm_obj("plant_lot_road_signs", sign_faces, [sign_mat], parent=root, smooth_angle=None)


def build_gatehouse_and_monument(m, root):
    """Security gatehouse guard booth with warm interior window light + raised striped barrier gate arm
    on the west edge of the exit drive, and a weathered brick-base illuminated HALVORSEN STAMPING CO. - PLANT 2
    monument sign on the east road edge (completely clear of DRIVE_X = (36, 44) and road)."""
    # 1. Security Gatehouse / Guard Booth at (33.4, 44.0) - clear of ROW_D (z <= 39) and DRIVE_X (x >= 36).
    gx, gz = 33.4, 44.0
    by = 0.14

    def booth_island(bm):
        gw.bm_box(bm, (gx, by / 2, gz), (3.1, by + 0.04, 2.7), bevel=0.025, segs=1, uv_scale=1.0)

    isl = pc.bm_obj("plant_lot_gatehouse_island", booth_island, [m["concrete"]], parent=root, smooth_angle=30)
    pc.tint(isl, C["concrete"], grime=lambda q: 0.72)

    def booth_shell(bm):
        w, d, h_low, h_top = 2.30, 1.85, 1.06, 2.62
        # Lower painted steel walls & corner mullions
        gw.bm_box(bm, (gx, by + (h_low - by) / 2, gz), (w, h_low - by, d), bevel=0.01, segs=1, uv_scale=1.0)
        for sx in (-1, 1):
            for sz in (-1, 1):
                gw.bm_box(bm, (gx + sx * (w / 2 - 0.05), by + (h_top - by) / 2, gz + sz * (d / 2 - 0.05)),
                          (0.10, h_top - by, 0.10), uv_scale=1.0)
        # Window header transom band & overhanging flat steel canopy roof
        gw.bm_box(bm, (gx, h_top - 0.14, gz), (w + 0.04, 0.28, d + 0.04), uv_scale=1.0)
        gw.bm_box(bm, (gx, h_top + 0.09, gz), (w + 0.68, 0.18, d + 0.62), bevel=0.015, segs=1, uv_scale=1.0)
        # Small galvanized rooftop exhaust vent & window sill ledges
        gw.bm_cyl(bm, (gx - 0.45, h_top + 0.18, gz - 0.25), (gx - 0.45, h_top + 0.44, gz - 0.25), 0.11, segs=12)
        gw.bm_box(bm, (gx + w / 2 + 0.06, h_low + 0.02, gz), (0.14, 0.04, 1.25), uv_scale=1.0)  # attendant pass-through counter
        # Mid-window vertical mullions
        gw.bm_box(bm, (gx + w / 2 - 0.03, (h_low + h_top - 0.28) / 2, gz), (0.04, h_top - 0.28 - h_low, 0.04), uv_scale=1.0)
        gw.bm_box(bm, (gx, (h_low + h_top - 0.28) / 2, gz - d / 2 + 0.03), (0.04, h_top - 0.28 - h_low, 0.04), uv_scale=1.0)
        gw.bm_box(bm, (gx, (h_low + h_top - 0.28) / 2, gz + d / 2 - 0.03), (0.04, h_top - 0.28 - h_low, 0.04), uv_scale=1.0)

    bs = pc.bm_obj("plant_lot_gatehouse", booth_shell, [m["paint"]], parent=root, smooth_angle=30)
    pc.tint(bs, C["bronze"], grime=lambda q: pc.ground_dirt(q, 0.5, 0.3))

    # Hollow 360-degree glass interior room inside the guard booth: security desk, CRT monitor,
    # glowing warm amber desk lamp, and a seated security guard silhouette clearly visible through dark tinted glass.
    def booth_interior_walls(bm):
        w, d, y0, y1 = 2.08, 1.62, 0.18, 2.38
        # Inner floor, lower interior wainscots (below window sill y = 1.06 so all 4 wraparound windows stay open!), desk, CRT & logbook.
        gw.bm_box(bm, (gx, y0 + 0.02, gz), (w, 0.04, d), uv_scale=1.0)
        gw.bm_box(bm, (gx + 0.46, 0.98, gz), (0.72, 0.06, d - 0.14), uv_scale=1.0)    # attendant desk
        gw.bm_box(bm, (gx + 0.54, 1.19, gz - 0.42), (0.30, 0.30, 0.30), uv_scale=1.0) # security CRT monitor housing
        gw.bm_box(bm, (gx + 0.38, 1.02, gz + 0.04), (0.30, 0.02, 0.36), uv_scale=1.0) # open logbook clipboard
        # Classic banker / gooseneck desk lamp on south-east desk corner casting warm amber light onto desk & guard.
        gw.bm_cyl(bm, (gx + 0.44, 1.01, gz + 0.38), (gx + 0.44, 1.045, gz + 0.38), 0.070, segs=12)
        gw.bm_cyl(bm, (gx + 0.44, 1.045, gz + 0.38), (gx + 0.44, 1.44, gz + 0.38), 0.014, segs=8)
        gw.bm_box(bm, (gx + 0.38, 1.44, gz + 0.34), (0.18, 0.085, 0.26), bevel=0.018, segs=1, uv_scale=1.0)
        # Swivel guard chair + seated security guard silhouette facing the drive window (+x), head & shoulders cleanly in window!
        gw.bm_cyl(bm, (gx - 0.16, 0.20, gz + 0.04), (gx - 0.16, 0.66, gz + 0.04), 0.028, segs=8)
        gw.bm_box(bm, (gx - 0.16, 0.70, gz + 0.04), (0.44, 0.06, 0.44), bevel=0.01, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (gx - 0.36, 1.04, gz + 0.04), (0.06, 0.58, 0.40), bevel=0.015, segs=1, uv_scale=1.0)
        # Seated guard torso, broad shoulders, forearms resting toward desk, head, and peaked security cap (y = 1.06..1.74 in window).
        gw.bm_box(bm, (gx - 0.14, 1.12, gz + 0.04), (0.28, 0.58, 0.48), bevel=0.060, segs=2, uv_scale=1.0)
        gw.bm_box(bm, (gx + 0.10, 1.10, gz + 0.22), (0.34, 0.11, 0.11), bevel=0.025, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (gx + 0.10, 1.10, gz - 0.14), (0.34, 0.11, 0.11), bevel=0.025, segs=1, uv_scale=1.0)
        gw.bm_cyl(bm, (gx - 0.12, 1.40, gz + 0.04), (gx - 0.12, 1.50, gz + 0.04), 0.056, segs=10)
        gw.bm_lathe(bm, (gx - 0.12, 1.48, gz + 0.04), (0, 1, 0),
                    [(0.0, 0.0), (0.082, 0.02), (0.104, 0.095), (0.100, 0.18), (0.072, 0.23), (0.0, 0.245)], segs=14)
        gw.bm_cyl(bm, (gx - 0.12, 1.67, gz + 0.04), (gx - 0.12, 1.75, gz + 0.04), 0.112, segs=14)
        gw.bm_box(bm, (gx + 0.01, 1.68, gz + 0.04), (0.14, 0.020, 0.17), bevel=0.004, segs=1, uv_scale=1.0)
        # Warm-lit interior ceiling backing
        gw.bm_box(bm, (gx, y1 + 0.02, gz), (w, 0.04, d), uv_scale=1.0)

    biw = pc.bm_obj("plant_lot_gatehouse_interior_room", booth_interior_walls, [m["paint"]], parent=root, smooth_angle=30)
    bq = pc.world_verts(biw)
    is_guard = (bq[:, 0] > gx - 0.42) & (bq[:, 0] < gx + 0.28) & (bq[:, 1] > 0.76) & (bq[:, 1] < 1.80) & (np.abs(bq[:, 2] - (gz + 0.04)) < 0.34)
    d_lamp = np.sqrt((bq[:, 0] - (gx + 0.38)) ** 2 + (bq[:, 1] - 1.24) ** 2 + (bq[:, 2] - (gz + 0.34)) ** 2)
    amber_pool = np.exp(-(d_lamp / 1.05) ** 2)
    base_col = np.array(pc.hexc("#383126"), dtype=np.float32)[None, :] + np.array([0.46, 0.28, 0.10], dtype=np.float32)[None, :] * amber_pool[:, None]
    guard_col = np.array(pc.hexc("#131822"), dtype=np.float32)[None, :] + np.array([0.10, 0.06, 0.02], dtype=np.float32)[None, :] * amber_pool[:, None]
    pc.tint(biw, np.where(is_guard[:, None], guard_col, base_col))

    def booth_lights(bm):
        # mat 0: warm amber desk lamp globe & warm illuminated desk-blotter pool, mat 1: muted green CRT screen, mat 2: dim ceiling strip
        gw.bm_box(bm, (gx + 0.38, 1.385, gz + 0.34), (0.15, 0.055, 0.22), mat=0, uv_scale=1.0)
        # Subtle warm amber-lit desktop pool right beneath the banker's lamp so the booth interior reads warmly at night!
        gw.bm_box(bm, (gx + 0.38, 1.015, gz + 0.20), (0.44, 0.008, 0.62), mat=2, uv_scale=1.0)
        gw.bm_box(bm, (gx + 0.385, 1.19, gz - 0.42), (0.015, 0.20, 0.22), mat=1, uv_scale=1.0)
        gw.bm_box(bm, (gx, 2.34, gz), (0.95, 0.04, 0.24), mat=2, uv_scale=1.0)

    pc.bm_obj("plant_lot_gatehouse_interior", booth_lights,
              [m["booth_amber_lamp"], m["booth_crt_glow"], m["booth_ceil_soft"]], parent=root, smooth_angle=None)

    def booth_glass(bm):
        w, d, y0, y1 = 2.24, 1.79, 1.06, 2.34
        pc.bm_quad(bm, (gx - w / 2, y0, gz + d / 2), (gx + w / 2, y0, gz + d / 2), (gx + w / 2, y1, gz + d / 2), (gx - w / 2, y1, gz + d / 2))
        pc.bm_quad(bm, (gx + w / 2, y0, gz - d / 2), (gx - w / 2, y0, gz - d / 2), (gx - w / 2, y1, gz - d / 2), (gx + w / 2, y1, gz - d / 2))
        pc.bm_quad(bm, (gx + w / 2, y0, gz + d / 2), (gx + w / 2, y0, gz - d / 2), (gx + w / 2, y1, gz - d / 2), (gx + w / 2, y1, gz + d / 2))
        pc.bm_quad(bm, (gx - w / 2, y0, gz - d / 2), (gx - w / 2, y0, gz + d / 2), (gx - w / 2, y1, gz + d / 2), (gx - w / 2, y1, gz - d / 2))

    pc.bm_obj("plant_lot_gatehouse_glass", booth_glass, [m["booth_glass"]], parent=root, smooth_angle=None)

    # Small exterior porch lamp under gatehouse overhang facing the exit drive.
    def booth_lamp(bm):
        gw.bm_box(bm, (gx + 1.22, 2.54, gz), (0.18, 0.08, 0.24), uv_scale=1.0)

    pc.bm_obj("plant_lot_gatehouse_lamp", booth_lamp, [m["warm_lens"]], parent=root, smooth_angle=None)

    # Security barrier gate operator cabinet (x = 35.50, completely west of DRIVE_X[0] = 36.0)
    # and raised yellow/black striped barrier arm angled 78 deg upward so the entire drive lane is 100% clear!
    px, pz = 35.48, 44.3

    def gate_pedestal(bm):
        gw.bm_box(bm, (px, 0.05, pz), (0.44, 0.10, 0.44), uv_scale=1.0)
        gw.bm_box(bm, (px, 0.62, pz), (0.34, 1.04, 0.32), bevel=0.015, segs=1, uv_scale=1.0)
        gw.bm_cyl(bm, (px, 0.96, pz + 0.16), (px, 0.96, pz + 0.26), 0.055, segs=12)

    gp = pc.bm_obj("plant_lot_gate_pedestal", gate_pedestal, [m["paint"]], parent=root, smooth_angle=30)
    pc.tint(gp, C["yellow"], grime=lambda q: pc.ground_dirt(q, 0.4, 0.4))

    def gate_arm(bm):
        # 10 alternating yellow/black segments along a 3.6 m boom angled 78 deg upward toward +x.
        ang = math.radians(78.0)
        ca, sa = math.cos(ang), math.sin(ang)
        ax0, ay0, az0 = px + 0.02, 0.96, pz + 0.24
        seg_l = 0.36
        for k in range(10):
            t0, t1 = k * seg_l, (k + 1) * seg_l
            tm = 0.5 * (t0 + t1)
            rot = pc.yaw_matrix(0.0)  # placeholder; build via tube/cyl along arm direction
            p0 = (ax0 + ca * t0, ay0 + sa * t0, az0)
            p1 = (ax0 + ca * t1, ay0 + sa * t1, az0)
            gw.bm_cyl(bm, p0, p1, 0.036, segs=8)

    ga = pc.bm_obj("plant_lot_gate_arm", gate_arm, [m["paint"]], parent=root, smooth_angle=None)
    v = pc.world_verts(ga)
    # Distance along arm from pivot determines yellow vs black hazard stripes.
    ang = math.radians(78.0)
    s_dist = (v[:, 0] - (px + 0.02)) * math.cos(ang) + (v[:, 1] - 0.96) * math.sin(ang)
    stripe = (np.floor(np.clip(s_dist, 0.0, 3.59) / 0.36).astype(int) % 2) == 0
    pc.tint(ga, np.where(stripe[:, None], np.array(C["yellow"])[None, :], np.array(C["black"])[None, :]))

    # 2. Weathered Brick-Base Illuminated Monument Sign: HALVORSEN STAMPING CO. - PLANT 2
    # Placed east of the exit drive (x = 48.2, z = 47.7, angled -10 deg yaw) clear of fence (46.0), road (50.0), and drive (36..44).
    mx, mz, myaw = 48.2, 47.7, -10.0
    mon_root = pc.marker("plant_lot_monument_root", (mx, 0.0, mz), myaw, parent=root)

    def mon_brick(bm):
        # Main brick masonry base plinth + flanking brick end piers.
        gw.bm_box(bm, (0.0, 0.44, 0.0), (3.76, 0.88, 0.66), bevel=0.01, segs=1, uv_scale=1.1)
        for sx in (-1.68, 1.68):
            gw.bm_box(bm, (sx, 1.08, 0.0), (0.44, 2.16, 0.70), bevel=0.01, segs=1, uv_scale=1.1)

    mb = pc.bm_obj("plant_lot_monument_brick", mon_brick, [m["brick"]], parent=mon_root, smooth_angle=30)
    pc.tint(mb, (0.94, 0.92, 0.90), grime=lambda q: pc.ground_dirt(q, 0.45, 0.35))

    def mon_caps(bm):
        # Concrete footing + precast limestone coping caps on plinth & piers.
        gw.bm_box(bm, (0.0, 0.03, 0.0), (4.05, 0.08, 0.98), bevel=0.012, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (0.0, 0.91, 0.0), (3.12, 0.08, 0.74), bevel=0.012, segs=1, uv_scale=1.0)
        for sx in (-1.68, 1.68):
            gw.bm_box(bm, (sx, 2.20, 0.0), (0.52, 0.09, 0.78), bevel=0.012, segs=1, uv_scale=1.0)
        # Concrete planter pads for front/back ground floodlights
        for sz in (-0.85, 0.85):
            gw.bm_box(bm, (0.0, 0.03, sz), (2.4, 0.06, 0.36), bevel=0.008, segs=1, uv_scale=1.0)

    mc = pc.bm_obj("plant_lot_monument_caps", mon_caps, [m["concrete"]], parent=mon_root, smooth_angle=30)
    pc.tint(mc, C["concrete"], grime=lambda q: 0.78)

    def mon_cabinet(bm):
        # Dark bronze aluminum backlit sign cabinet nestled cleanly between the brick piers.
        gw.bm_box(bm, (0.0, 1.54, 0.0), (2.94, 1.18, 0.36), bevel=0.012, segs=1, uv_scale=1.0)
        # Ground-mounted floodlight housings aimed up at both faces.
        for sz in (-0.82, 0.82):
            for sx in (-0.82, 0.82):
                gw.bm_cyl(bm, (sx, 0.06, sz), (sx, 0.16, sz), 0.025, segs=8)
                gw.bm_box(bm, (sx, 0.21, sz), (0.24, 0.14, 0.16), bevel=0.01, segs=1, uv_scale=1.0)

    mk = pc.bm_obj("plant_lot_monument_cabinet", mon_cabinet, [m["paint"]], parent=mon_root, smooth_angle=30)
    pc.tint(mk, C["bronze"])

    mon_face_mat = glow_material("pl_monument_face", gw.np_image("pl_monument_face_color", monument_sign_image()),
                                 (1.0, 0.94, 0.82), 1.05)

    def mon_faces(bm):
        uv = bm.loops.layers.uv.verify()
        hw, y0, y1, zf = 1.41, 1.00, 2.08, 0.186
        # South face (+z, facing the road)
        f1 = pc.bm_quad(bm, (-hw, y0, zf), (hw, y0, zf), (hw, y1, zf), (-hw, y1, zf))
        for lp, (uu, vv) in zip(f1.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            lp[uv].uv = (uu, vv)
        # North face (-z, facing the parking lot and exit drive)
        f2 = pc.bm_quad(bm, (hw, y0, -zf), (-hw, y0, -zf), (-hw, y1, -zf), (hw, y1, -zf))
        for lp, (uu, vv) in zip(f2.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            lp[uv].uv = (uu, vv)

    pc.bm_obj("plant_lot_monument_face", mon_faces, [mon_face_mat], parent=mon_root, smooth_angle=None)

    def mon_uplights(bm):
        for sz in (-0.82, 0.82):
            for sx in (-0.82, 0.82):
                pc.bm_quad(bm, (sx - 0.10, 0.285, sz + 0.06), (sx + 0.10, 0.285, sz + 0.06),
                           (sx + 0.10, 0.285, sz - 0.06), (sx - 0.10, 0.285, sz - 0.06))

    pc.bm_obj("plant_lot_monument_lights", mon_uplights, [m["warm_lens"]], parent=mon_root, smooth_angle=None)


def build_shipping_dock_and_trailer(m, root):
    """Corrugated shipping warehouse wing on the west flank of Halvorsen Stamping (outside west fence x < -58),
    with two recessed loading docks, rubber dock bumpers, and a parked 53-ft dry-van semi-trailer backed into Dock 1."""
    wx0, wx1 = -74.0, FX0
    wz0, wz1 = -26.0, -4.0
    wh = 8.8
    dock_xs = (-62.5, -68.5)

    # Concrete truck apron outside the west fence (x = -76..-58.5, z = -4..24).
    def apron(bm):
        pc.bm_quad(bm, (-76.0, -0.008, 24.0), (-58.4, -0.008, 24.0), (-58.4, -0.008, -4.0), (-76.0, -0.008, -4.0), uv_scale=1 / 3.0)

    ap = pc.bm_obj("plant_lot_shipping_apron", apron, [m["concrete"]], parent=root, smooth_angle=None)
    pc.tint(ap, C["concrete"], grime=lambda q: 0.72 + 0.12 * np.sin(q[:, 0] * 0.4 + q[:, 2] * 0.3))

    # Corrugated warehouse wing shell, concrete dock wall, ribs, eave fascia, and cantilevered dock canopy.
    def wing(bm):
        gw.bm_box(bm, ((wx0 + wx1) / 2, wh / 2, (wz0 + wz1) / 2), (wx1 - wx0, wh, wz1 - wz0), uv_scale=1.0)
        # Vertical R-panel ribs along south & west faces of the shipping wing
        x = wx0 + 0.3
        while x < wx1 - 0.2:
            if not any(abs(x - dx) < 1.5 for dx in dock_xs):
                gw.bm_box(bm, (x, 5.05, wz1 + 0.025), (0.05, 7.4, 0.04), uv_scale=1.0)
            x += 0.61
        # Cantilevered loading dock steel canopy over both bays
        gw.bm_box(bm, (-65.5, 4.55, wz1 + 0.95), (14.5, 0.16, 1.9), uv_scale=1.0)
        for sx in (-72.0, -65.5, -59.0):
            gw.bm_cyl(bm, (sx, 4.62, wz1 + 1.75), (sx, 5.65, wz1 + 0.02), 0.025, segs=8)
        # Roof parapet trim
        gw.bm_box(bm, ((wx0 + wx1) / 2, wh + 0.08, wz1 + 0.06), (wx1 - wx0 + 0.2, 0.18, 0.16), uv_scale=1.0)

    wg = pc.bm_obj("plant_lot_shipping_wing", wing, [m["paint"]], parent=root, smooth_angle=None)
    v = pc.world_verts(wg)
    pc.tint(wg, np.where((v[:, 1] < 1.32)[:, None], np.array(C["cmu"])[None, :],
                         np.where((v[:, 1] > wh - 0.1)[:, None], np.array(C["trim"])[None, :], np.array(C["siding"])[None, :])),
            grime=lambda q: pc.ground_dirt(q, 0.9, 0.35))

    # Recessed loading dock doors, black foam dock seals/shelters, heavy rubber dock bumpers, and dock plates.
    def docks(bm):
        for dx in dock_xs:
            # Dock roll-up door
            gw.bm_box(bm, (dx, 2.70, wz1 + 0.02), (2.72, 2.86, 0.06), uv_scale=1.0)
            # Black foam dock shelter pads framing left, right, and header
            gw.bm_box(bm, (dx - 1.48, 2.72, wz1 + 0.18), (0.28, 3.05, 0.32), bevel=0.03, segs=1, uv_scale=1.0)
            gw.bm_box(bm, (dx + 1.48, 2.72, wz1 + 0.18), (0.28, 3.05, 0.32), bevel=0.03, segs=1, uv_scale=1.0)
            gw.bm_box(bm, (dx, 4.26, wz1 + 0.18), (3.24, 0.34, 0.32), bevel=0.03, segs=1, uv_scale=1.0)
            # Heavy bolted black rubber dock bumpers at sill height (y = 1.05..1.35)
            for sgn in (-1, 1):
                gw.bm_box(bm, (dx + sgn * 1.15, 1.16, wz1 + 0.12), (0.34, 0.28, 0.22), bevel=0.015, segs=1, uv_scale=1.0)

    dk = pc.bm_obj("plant_lot_loading_docks", docks, [m["paint"]], parent=root, smooth_angle=30)
    v = pc.world_verts(dk)
    pc.tint(dk, np.where((v[:, 2] > wz1 + 0.06)[:, None], np.array(C["black"])[None, :], np.array(C["white"])[None, :]))

    # 53-ft dry-van semi-trailer backed squarely into Dock 1 (x = -62.5, z = -3.85..12.30, L = 16.15 m, W = 2.59 m, H = 4.10 m).
    tx, tz0, tz1 = dock_xs[0], wz1 + 0.18, wz1 + 0.18 + 16.15
    tzc = 0.5 * (tz0 + tz1)

    def trailer_box(bm):
        # Main aluminum dry-van body (floor at y = 1.30, roof at y = 4.10)
        gw.bm_box(bm, (tx, 2.70, tzc), (2.58, 2.80, 16.15), bevel=0.04, segs=1, uv_scale=0.5)
        # Vertical aluminum side-post ribs along both flanks (pronounced extruded exterior posts)
        z = tz0 + 0.45
        while z < tz1 - 0.3:
            for sgn in (-1, 1):
                gw.bm_box(bm, (tx + sgn * 1.305, 2.70, z), (0.032, 2.66, 0.055), uv_scale=1.0)
            z += 0.56
        # Heavy extruded top, bottom, and vertical corner rub rails
        for ry in (1.33, 4.07):
            for sgn in (-1, 1):
                gw.bm_box(bm, (tx + sgn * 1.315, ry, tzc), (0.055, 0.13, 16.20), uv_scale=1.0)
        for cz_e in (tz0 + 0.08, tz1 - 0.08):
            for sgn in (-1, 1):
                gw.bm_box(bm, (tx + sgn * 1.30, 2.70, cz_e), (0.08, 2.82, 0.16), uv_scale=1.0)
        # Lower steel frame rails, landing gear legs + sand shoes resting on y = 0.0, and ICC bumper
        for sgn in (-0.86, 0.86):
            gw.bm_box(bm, (tx + sgn, 1.18, tzc), (0.12, 0.24, 15.6), uv_scale=1.0)
            # Landing gear legs at z = tz0 + 12.6
            lz = tz0 + 12.6
            gw.bm_box(bm, (tx + sgn, 0.58, lz), (0.12, 1.16, 0.12), uv_scale=1.0)
            gw.bm_box(bm, (tx + sgn, 0.03, lz), (0.28, 0.06, 0.34), uv_scale=1.0)
            gw.bm_cyl(bm, (tx + sgn, 0.38, lz), (tx + sgn, 1.12, lz - 0.85), 0.024, segs=6)
        gw.bm_box(bm, (tx, 0.45, tz0 + 12.6), (1.72, 0.06, 0.06), uv_scale=1.0)
        # Rear tandem bogie axles & 8 dual rubber tires resting cleanly on y = 0.0 (r = 0.52 m)
        for az in (tz0 + 2.1, tz0 + 3.4):
            gw.bm_cyl(bm, (tx - 1.18, 0.52, az), (tx + 1.18, 0.52, az), 0.08, segs=10)
            for sgn in (-1, 1):
                for dual in (0.82, 1.12):
                    gw.bm_cyl(bm, (tx + sgn * (dual - 0.12), 0.52, az), (tx + sgn * (dual + 0.12), 0.52, az), 0.52, segs=18)
        # Mudflaps behind rear tandem
        for sgn in (-0.95, 0.95):
            gw.bm_box(bm, (tx + sgn, 0.50, tz0 + 1.15), (0.60, 0.72, 0.02), uv_scale=1.0)
        # Front glad-hand service box & kingpin plate
        gw.bm_box(bm, (tx, 1.68, tz1 + 0.04), (0.36, 0.26, 0.08), uv_scale=1.0)
        # Blue industrial roll-off scrap dumpster & stacked wood pallets beside Dock 2
        gw.bm_box(bm, (-72.2, 0.85, 2.2), (2.3, 1.7, 5.2), bevel=0.03, segs=1, uv_scale=1.0)
        for k in range(5):
            gw.bm_box(bm, (-71.2, 0.07 + k * 0.15, -1.6), (1.22, 0.13, 1.02), uv_scale=1.0)

    tr = pc.bm_obj("plant_lot_semi_trailer", trailer_box, [m["paint"]], parent=root, smooth_angle=30)
    v = pc.world_verts(tr)
    col = np.tile(np.array(pc.hexc("#b2b5b0")), (len(v), 1))
    # Darker brushed anodized aluminum for exterior rub rails, corner posts, and vertical ribs
    is_trim = (v[:, 1] > 3.98) | ((v[:, 1] >= 1.24) & (v[:, 1] < 1.44)) | (np.abs(v[:, 0] - tx) > 1.298)
    col[is_trim] = pc.hexc("#787c7a")
    # Dark rubber tires, undercarriage, mudflaps, and landing gear
    col[v[:, 1] < 1.24] = pc.hexc("#1a1b1c")
    # Blue roll-off dumpster & wood pallets beside Dock 2
    col[v[:, 0] < -70.0] = pc.hexc("#234264")
    col[(v[:, 0] < -70.0) & (v[:, 2] < -0.5)] = C["wood"]
    pc.tint(tr, col, grime=lambda q: np.where(q[:, 1] > 1.24, 0.74 + 0.24 * np.clip((q[:, 1] - 1.3) / 1.4, 0, 1), 0.9))

    # Full-length weathered corrugated aluminum livery flanks ("MIDWEST FREIGHT" + stripes + DOT rail graphics).
    def trailer_sides(bm):
        uv = bm.loops.layers.uv.verify()
        y0_s, y1_s = 1.32, 4.08
        # East flank (+x, facing the parking lot directly - clearly visible in 10c!)
        xe = tx + 1.296
        fe = pc.bm_quad(bm, (xe, y0_s, tz1 - 0.05), (xe, y0_s, tz0 + 0.05), (xe, y1_s, tz0 + 0.05), (xe, y1_s, tz1 - 0.05))
        for lp, (uu, vv) in zip(fe.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            lp[uv].uv = (uu, vv)
        # West flank (-x)
        xw = tx - 1.296
        fw = pc.bm_quad(bm, (xw, y0_s, tz0 + 0.05), (xw, y0_s, tz1 - 0.05), (xw, y1_s, tz1 - 0.05), (xw, y1_s, tz0 + 0.05))
        for lp, (uu, vv) in zip(fw.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            lp[uv].uv = (uu, vv)

    pc.bm_obj("plant_lot_trailer_sides", trailer_sides, [m["trailer_side"]], parent=root, smooth_angle=None)

    # Alternating red/white DOT reflective conspicuity stripe along both lower trailer sides (proud of rub rail).
    def dot_tape(bm):
        for sgn in (-1, 1):
            z = tz0 + 0.35
            while z < tz1 - 0.35:
                gw.bm_box(bm, (tx + sgn * 1.345, 1.35, z + 0.22), (0.010, 0.092, 0.44), uv_scale=1.0)
                z += 0.46

    dt = pc.bm_obj("plant_lot_trailer_tape", dot_tape, [m["paint"]], parent=root, smooth_angle=None)
    v = pc.world_verts(dt)
    red_seg = (np.floor((v[:, 2] - tz0) / 0.46).astype(int) % 2) == 0
    pc.tint(dt, np.where(red_seg[:, None], np.array(C["red"])[None, :], np.array(C["white"])[None, :]))


def build_industrial_skyline(m, root):
    """Distant Michigan industrial skyline: elevated braced steel water tower rising cleanly above the south treeline,
    plus articulated far industrial factory silhouettes with monitor roofs and smokestacks."""
    # 1. Elevated Steel Water Tower at (-58.0, 112.0), total height ~33.5 m (visible cleanly above 12-17 m treeline).
    wx, wz = -58.0, 112.0

    def tower(bm):
        r_bot, r_top, h_leg = 4.6, 3.3, 22.8
        angles = [math.radians(45 + 90 * k) for k in range(4)]
        # 4 battered tubular steel legs on concrete piers
        for a in angles:
            ca, sa = math.cos(a), math.sin(a)
            gw.bm_cyl(bm, (wx + ca * r_bot, -0.3, wz + sa * r_bot), (wx + ca * r_top, h_leg, wz + sa * r_top), 0.26, segs=10, radius2=0.22)
        # 2 tiers of horizontal struts + diagonal X-bracing rods
        for tier_y in (8.0, 15.6):
            f = tier_y / h_leg
            r = r_bot + (r_top - r_bot) * f
            for k in range(4):
                a0, a1 = angles[k], angles[(k + 1) % 4]
                p0 = (wx + math.cos(a0) * r, tier_y, wz + math.sin(a0) * r)
                p1 = (wx + math.cos(a1) * r, tier_y, wz + math.sin(a1) * r)
                gw.bm_cyl(bm, p0, p1, 0.11, segs=8)
                # Diagonal X-bracing down to lower tier
                y_lo = tier_y - 7.6
                f_lo = max(0.0, y_lo / h_leg)
                r_lo = r_bot + (r_top - r_bot) * f_lo
                q0 = (wx + math.cos(a0) * r_lo, y_lo, wz + math.sin(a0) * r_lo)
                q1 = (wx + math.cos(a1) * r_lo, y_lo, wz + math.sin(a1) * r_lo)
                gw.bm_cyl(bm, p0, q1, 0.055, segs=6)
                gw.bm_cyl(bm, p1, q0, 0.055, segs=6)
        # Central vertical riser pipe
        gw.bm_cyl(bm, (wx, -0.3, wz), (wx, h_leg + 1.0, wz), 0.62, segs=14)
        # Ellipsoidal/cylindrical welded steel water tank + conical roof + catwalk balcony ring
        prof = [
            (0.0, 0.0), (2.2, 0.4), (3.8, 1.3), (4.65, 2.5), (4.80, 3.6),
            (4.80, 7.6), (4.95, 7.7), (4.80, 7.8), (2.4, 9.6), (0.25, 11.2), (0.0, 11.4),
        ]
        gw.bm_lathe(bm, (wx, h_leg - 1.2, wz), (0, 1, 0), prof, segs=24, uv_scale=0.3)
        # Catwalk balcony deck ring around tank base
        gw.bm_cyl(bm, (wx, h_leg + 1.4, wz), (wx, h_leg + 1.56, wz), 5.35, segs=24)
        # Finial spire
        gw.bm_cyl(bm, (wx, h_leg + 10.1, wz), (wx, h_leg + 11.6, wz), 0.08, segs=8, radius2=0.04)

    wt = pc.bm_obj("plant_lot_water_tower", tower, [m["paint"]], parent=root, smooth_angle=40)
    pc.tint(wt, pc.hexc("#79858d"), grime=lambda q: 0.72 + 0.28 * np.clip((q[:, 1] - 12.0) / 20.0, 0.0, 1.0))

    # 2. Articulated far Michigan industrial plant silhouettes (replacing flat boxes) with monitor roofs & smokestacks,
    # plus a distant elevated east industrial expressway viaduct and eastern foundry complex visible beyond the lot.
    def far_buildings(bm):
        # East manufacturing plant complex (x = 122, z = 148)
        gw.bm_box(bm, (122.0, 4.8, 148.0), (62.0, 9.6, 30.0), uv_scale=1.0)
        gw.bm_box(bm, (118.0, 11.2, 148.0), (46.0, 3.4, 14.0), uv_scale=1.0)  # clerestory monitor bay
        gw.bm_box(bm, (162.0, 3.4, 152.0), (24.0, 6.8, 22.0), uv_scale=1.0)  # shipping annex
        gw.bm_cyl(bm, (98.0, 9.0, 142.0), (98.0, 26.5, 142.0), 0.95, segs=12, radius2=0.62)   # tall boiler stack
        gw.bm_cyl(bm, (105.0, 9.0, 144.0), (105.0, 22.0, 144.0), 0.75, segs=12, radius2=0.50)
        # West industrial stamping warehouse (x = -112, z = 136)
        gw.bm_box(bm, (-112.0, 4.0, 136.0), (48.0, 8.0, 26.0), uv_scale=1.0)
        gw.bm_box(bm, (-112.0, 9.4, 136.0), (32.0, 2.8, 12.0), uv_scale=1.0)
        gw.bm_cyl(bm, (-94.0, 7.5, 132.0), (-94.0, 20.5, 132.0), 0.72, segs=12, radius2=0.48)
        # Distant east elevated industrial expressway viaduct (x = 128, z = -112..+38, north of county road).
        # Raised to y = 7.4 m (24 ft Detroit freeway viaduct) so passing dawn headlights/taillights read cleanly
        # above the parked employee cars along the eastern horizon without distracting from Roger's car.
        vx, vz0, vz1 = 128.0, -112.0, 38.0
        vzc, vlen = 0.5 * (vz0 + vz1), vz1 - vz0
        gw.bm_box(bm, (vx, 7.35, vzc), (11.4, 0.72, vlen), uv_scale=0.5)
        for sx in (-5.45, 0.0, 5.45):
            gw.bm_box(bm, (vx + sx, 8.02, vzc), (0.42, 0.66, vlen), uv_scale=0.5)
        for pz in range(-102, 36, 18):
            for sx in (-3.8, 3.8):
                gw.bm_cyl(bm, (vx + sx, -0.3, float(pz)), (vx + sx, 7.05, float(pz)), 0.52, segs=10)
            gw.bm_box(bm, (vx, 6.75, float(pz)), (9.6, 0.65, 1.15), uv_scale=0.5)
        # Highway cobra-head light poles along the expressway center median.
        for lz in (-84.0, -54.0, -24.0, 6.0, 30.0):
            gw.bm_cyl(bm, (vx, 8.3, lz), (vx, 13.4, lz), 0.11, segs=8, radius2=0.075)
            gw.bm_box(bm, (vx, 13.42, lz), (3.4, 0.14, 0.16), uv_scale=1.0)
        # Distant east Detroit foundry & twin boiler smokestacks behind the viaduct (visible in dawn vista).
        gw.bm_box(bm, (156.0, 5.0, -18.0), (30.0, 10.0, 54.0), uv_scale=1.0)
        gw.bm_box(bm, (154.0, 11.4, -18.0), (18.0, 2.8, 38.0), uv_scale=1.0)
        gw.bm_cyl(bm, (146.0, 9.2, -24.0), (146.0, 24.8, -24.0), 0.92, segs=12, radius2=0.56)
        gw.bm_cyl(bm, (150.0, 9.2, -8.0), (150.0, 21.2, -8.0), 0.78, segs=12, radius2=0.48)

    fb = pc.bm_obj("plant_lot_far_buildings", far_buildings, [m["paint"]], parent=root, smooth_angle=30)
    pc.tint(fb, pc.hexc("#787a76"), grime=lambda q: 0.75 + 0.2 * np.clip(q[:, 1] / 24.0, 0, 1))

    # Subtle red aviation obstruction beacons atop the water tower and far boiler stacks.
    def beacons(bm):
        for (bx, by, bz) in ((wx, 34.45, wz), (98.0, 26.7, 142.0), (146.0, 25.0, -24.0)):
            gw.bm_cyl(bm, (bx, by, bz), (bx, by + 0.42, bz), 0.22, segs=10)

    pc.bm_obj("plant_lot_skyline_beacons", beacons, [m["red_beacon"]], parent=root, smooth_angle=35)

    # Distant expressway sodium lamp lenses and faint industrial yard pinpoints along the east horizon.
    def horizon_lamps(bm):
        for lz in (-84.0, -54.0, -24.0, 6.0, 30.0):
            for sx in (-1.55, 1.55):
                gw.bm_box(bm, (128.0 + sx, 13.32, lz), (0.48, 0.12, 0.24), uv_scale=1.0)
        for yz in (-30.0, -16.0, -2.0):
            gw.bm_box(bm, (140.8, 5.2, yz), (0.18, 0.34, 0.34), uv_scale=1.0)

    pc.bm_obj("plant_lot_horizon_lamps", horizon_lamps, [m["sodium"]], parent=root, smooth_angle=None)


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
    weeds_mat = set_matte_foliage(
        gw.pbr_material("pl_weeds_cutout", color=img, roughness=0.95, metallic=0.0, alpha=True, double_sided=True),
        roughness=0.95, specular_ior_level=0.10,
    )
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
    "maple": ["#7a3222", "#8a4626", "#965b2b", "#642b1f", "#7e4d29", "#5c3d24"],
    "oak": ["#6a4f2d", "#5c4527", "#795d33", "#524d2c", "#644827", "#484225"],
    "yellow": ["#9e7f34", "#8e702d", "#aa8c3e", "#796a2f", "#847330", "#6b612c"],
    "mixed": ["#5a6432", "#756732", "#8c572b", "#4c562d", "#7f6c32", "#674a28"],
    "thinning": ["#87642d", "#724f27", "#957635", "#63552a", "#574925"],
    "brush": ["#5b4d2b", "#4e4d2c", "#694527", "#454b2c", "#74592c", "#3a4329"],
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
    # Irregular feathery autumn foliage sub-clusters (avoids uniform round "pompom" blobs & keeps natural crown gaps).
    per_tip = 9 if kind != "thinning" else 3
    for (tx, ty) in tips:
        tx, ty = sx(tx), sy(ty)
        # Skip occasional inner tips so dark forked branches peek organically through the October canopy.
        if rng.random() < (0.14 if kind != "thinning" else 0.30):
            continue
        for j in range(per_tip):
            ang_j = rng.uniform(0.0, 2.0 * math.pi)
            dist_j = abs(rng.normal(0.0, n * 0.036))
            x = tx + math.cos(ang_j) * dist_j * 1.18
            y = ty + math.sin(ang_j) * dist_j * 0.88
            col_base = pal[int(rng.integers(0, len(pal)))] * rng.uniform(0.72, 1.12)
            # Stronger interior-crown AO darkening toward center/bottom, soft cool overcast sky lift at top tips.
            radial_ao = 0.72 + 0.28 * np.clip(math.hypot(x - cx, y - n * 0.42) / (n * 0.34), 0.0, 1.0)
            height_ao = 0.68 + 0.34 * np.clip(1.12 - y / n, 0.0, 1.0)
            col = col_base * radial_ao * height_ao * (0.90 + 0.16 * np.clip((x - cx) / (n * 0.42), -1.0, 1.0))
            # Stamp an asymmetric 3-leaf feathery sprig cluster rather than a single big round pompom disc.
            r_main = rng.uniform(1.8, 3.8) * max(k, 0.72)
            _stamp_disc(img, a, x, y, r_main, col)
            for _sub in range(2):
                ox = rng.normal(0.0, r_main * 1.05)
                oy = rng.normal(0.0, r_main * 0.85)
                _stamp_disc(img, a, x + ox, y + oy, r_main * rng.uniform(0.55, 0.85), col * rng.uniform(0.86, 1.08))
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
    """Tree lines across the road, behind the plant, and lining the eastbound county road drive:
    single-sided front+back alpha cards cut from a generated October Michigan atlas with smooth upward-biased
    hemispherical crown normals (double_sided=False avoids Three.js DoubleSide normal inversion on back faces,
    eliminating harsh vertical half-lit/half-black seams down the middle of crossed trees)."""
    rng = np.random.default_rng(31)
    mat = set_matte_foliage(
        gw.pbr_material("pl_trees_cutout", color=gw.np_image("pl_trees_color", tree_atlas_image()),
                        roughness=0.97, metallic=0.0, alpha=True, vertex_color=True, double_sided=False),
        roughness=0.97, specular_ior_level=0.09,
    )
    weights = np.array([3, 3, 3, 3, 2, 1.2, 1.4, 1.0])
    weights = weights / weights.sum()
    verts, tris, uvs, cols, vnorms = [], [], [], [], []

    def emit_card(x, z, a, h, w, u0, v0, tint):
        dx, dz = math.cos(a) * w / 2, math.sin(a) * w / 2
        # Soft hemispherical upward-biased normals in Blender Z-up (x, -z, y): gentle radial tilt + dominant +Z sky normal.
        rx, ry = math.cos(a) * 0.22, -math.sin(a) * 0.22
        n_left = Vector((-rx, -ry, 0.94)).normalized()
        n_right = Vector((rx, ry, 0.94)).normalized()
        n_top_l = Vector((-rx * 0.6, -ry * 0.6, 0.98)).normalized()
        n_top_r = Vector((rx * 0.6, ry * 0.6, 0.98)).normalized()
        quad_pts = (
            (x - dx, -0.2, z - dz, 0, 0, tuple(n_left)),
            (x + dx, -0.2, z + dz, 1, 0, tuple(n_right)),
            (x + dx, h, z + dz, 1, 1, tuple(n_top_r)),
            (x - dx, h, z - dz, 0, 1, tuple(n_top_l)),
        )
        # Emit opposing single-sided front and back quads with IDENTICAL upward crown normals so neither side ever flips dark.
        bf = len(verts)
        for (px, py, pz, uu, vv, nrm) in quad_pts:
            verts.append((px, py, pz))
            uvs.append((u0 + uu * 0.25, v0 + vv * 0.5))
            cols.append((tint, tint, tint))
            vnorms.append(nrm)
        tris.extend([(bf, bf + 1, bf + 2), (bf, bf + 2, bf + 3)])
        bb = len(verts)
        for (px, py, pz, uu, vv, nrm) in quad_pts:
            verts.append((px, py, pz))
            uvs.append((u0 + uu * 0.25, v0 + vv * 0.5))
            cols.append((tint, tint, tint))
            vnorms.append(nrm)
        tris.extend([(bb, bb + 3, bb + 2), (bb, bb + 2, bb + 1)])

    def add_tree(x, z, k, h, w, tint):
        u0, v0 = (k % 4) / 4.0, 1.0 - (k // 4 + 1) / 2.0
        yaw = rng.uniform(0, math.pi)
        for a in (yaw, yaw + math.pi / 2):
            emit_card(x, z, a, h, w, u0, v0, tint)

    def add_brush(x, z, h, w, tint):
        k = TREE_KINDS.index("brush")
        u0, v0 = (k % 4) / 4.0, 1.0 - (k // 4 + 1) / 2.0
        a = rng.uniform(0, math.pi)
        emit_card(x, z, a, h, w, u0, v0, tint)

    # Far horizon treelines south of the county road and north behind the press bay.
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
                add_tree(x, z, k, h, w, tint)
                x += rng.uniform(3.0, 5.5) * (1.0 + 0.3 * row)
        for (zoff, hmin, hmax, step, tmin, tmax) in ((rng.uniform(0, 2), 2.6, 4.8, 3.2, 0.7, 0.95), (depth + 3.0, 7.0, 11.0, 5.0, 0.45, 0.65)):
            x = x0
            while x < x1:
                h = rng.uniform(hmin, hmax)
                add_brush(x, z0 + sgn * (zoff + rng.uniform(0.0, 2.0)), h, h * rng.uniform(1.4, 2.0), rng.uniform(tmin, tmax))
                x += rng.uniform(0.6, 1.0) * step

    # Varied autumn Michigan roadside trees & hedgerows framing the county road drive and west campus edge.
    roadside_bands = (
        (65.0, 18.0, 54.0, 178.0, 1.0, 5.8, 9.5),     # South roadside woods east of plant drive
        (42.5, 22.0, 65.0, 178.0, -1.0, 6.2, 10.5),   # North roadside woods east of plant fence
        (67.0, 16.0, -145.0, 26.0, 1.0, 8.5, 14.0),   # Scattered mid-ground trees across road from lot
    )
    for (z0, depth, x0, x1, sgn, smin, smax) in roadside_bands:
        x = x0 + rng.uniform(0, 3.0)
        while x < x1:
            k = int(rng.choice(len(TREE_KINDS), p=weights))
            kind = TREE_KINDS[k]
            if kind == "brush":
                kind, k = "maple", TREE_KINDS.index("maple")
            h = rng.uniform(7.5, 14.5)
            w = h * (0.52 if kind == "spruce" else rng.uniform(0.82, 1.02))
            z = z0 + sgn * rng.uniform(0.0, depth)
            add_tree(x, z, k, h, w, rng.uniform(0.76, 1.02))
            if rng.random() < 0.55:
                bh = rng.uniform(2.0, 3.8)
                add_brush(x + rng.normal(0, 1.4), z0 + sgn * rng.uniform(-1.0, 2.5), bh, bh * rng.uniform(1.3, 1.8), rng.uniform(0.68, 0.92))
            x += rng.uniform(smin, smax)

    # West woods wrapping cleanly behind the shipping apron (x = -128..-86, z = -30..64) so horizon stays natural.
    z = -28.0
    while z < 62.0:
        for row in range(2):
            k = int(rng.choice(len(TREE_KINDS), p=weights))
            kind = TREE_KINDS[k]
            if kind == "brush":
                kind, k = "oak", TREE_KINDS.index("oak")
            h = rng.uniform(9.5, 15.5)
            w = h * (0.52 if kind == "spruce" else rng.uniform(0.84, 1.02))
            x = -88.0 - row * 12.0 - rng.uniform(0.0, 10.0)
            add_tree(x, z + rng.uniform(-2.0, 2.0), k, h, w, rng.uniform(0.72, 0.96))
        z += rng.uniform(5.5, 8.5)
    # Dense low dark-autumn understory brush along the west woods edge to soften/seal the bright pale horizon
    # strip peeking between bare lower tree trunks in dawn vista shots.
    for (bx0, bx1, hmin, hmax, step, tmin, tmax) in (
        (-86.5, -82.5, 3.2, 5.4, 3.4, 0.44, 0.64),
        (-99.0, -93.0, 4.4, 7.2, 4.6, 0.34, 0.52),
    ):
        zb = -34.0
        while zb < 66.0:
            bh = rng.uniform(hmin, hmax)
            add_brush(rng.uniform(bx0, bx1), zb + rng.uniform(-0.8, 0.8), bh, bh * rng.uniform(1.45, 2.05), rng.uniform(tmin, tmax))
            zb += rng.uniform(0.65, 1.0) * step

    V = np.array(verts, dtype=np.float32)
    me = gw.mesh_from_arrays("plant_lot_trees", np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1), np.array(tris, dtype=np.int32),
                             uvs=np.array(uvs, dtype=np.float32), colors=np.array(cols, dtype=np.float32), smooth=True)
    # Apply per-vertex smooth hemispherical upward-biased normals across every loop (front + back cards share identical +Z canopy shading).
    me.normals_split_custom_set_from_vertices(vnorms)
    me.materials.append(mat)
    gw.link(bpy.data.objects.new("plant_lot_trees", me), root)


def build_building_mass(m, root):
    """Roof edge, taller press bay, detailed rooftop HVAC air handlers, ductwork, and galvanized exhaust stacks."""

    def mass(bm):
        gw.bm_box(bm, ((FX0 + FX1) / 2, EAVE / 2, HIGH_Z / 2), (FX1 - FX0, EAVE, -HIGH_Z - 0.4), uv_scale=1.0)
        gw.bm_box(bm, ((FX0 + FX1) / 2 - 4.0, HIGH_H / 2, HIGH_Z - 30.0), (FX1 - FX0 - 8.0, HIGH_H, 60.0), uv_scale=1.0)
        # Parapet coping on press bay
        gw.bm_box(bm, ((FX0 + FX1) / 2 - 4.0, HIGH_H + 0.14, HIGH_Z + 0.05), (FX1 - FX0 - 7.6, 0.28, 0.24), uv_scale=1.0)
        # Detailed rooftop HVAC RTUs with base curbs, condenser shrouds, intake hoods, and supply ducts
        for (x, z, w, d, h) in (
            (-36.0, -8.5, 3.4, 2.2, 1.55),
            (-13.0, -12.5, 2.8, 2.0, 1.35),
            (6.0, -10.0, 3.0, 2.1, 1.45),
            (20.0, -8.0, 3.8, 2.3, 1.60),
            (34.0, -15.0, 2.6, 2.0, 1.30),
        ):
            gw.bm_box(bm, (x, EAVE + 0.18, z), (w + 0.22, 0.36, d + 0.22), uv_scale=1.0)
            gw.bm_box(bm, (x, EAVE + 0.36 + h / 2, z), (w, h, d), bevel=0.02, segs=1, uv_scale=1.0)
            # Intake louver hood on south face + twin rooftop fan shrouds
            gw.bm_box(bm, (x - w * 0.22, EAVE + 0.36 + h * 0.45, z + d / 2 + 0.22), (w * 0.36, h * 0.55, 0.44), uv_scale=1.0)
            for fx in (-w * 0.24, w * 0.24):
                gw.bm_cyl(bm, (x + fx, EAVE + 0.36 + h, z - d * 0.12), (x + fx, EAVE + 0.36 + h + 0.28, z - d * 0.12), 0.42, segs=12)
            # Sheet-metal supply duct elbow stepping down into the roof
            gw.bm_box(bm, (x + w / 2 + 0.55, EAVE + 0.72, z), (1.1, 0.58, 0.74), uv_scale=1.0)
            gw.bm_box(bm, (x + w / 2 + 0.85, EAVE + 0.36, z), (0.62, 0.72, 0.74), uv_scale=1.0)

    o = pc.bm_obj("plant_lot_building_mass", mass, [m["paint"]], parent=root, smooth_angle=30)
    pc.tint(o, C["siding"], grime=lambda q: np.where(q[:, 1] > EAVE + 0.05, 0.66, 0.75))

    # Galvanized steel press-bay exhaust stacks with conical weather rain caps & cyclone dust collector silhouette.
    def stacks(bm):
        for (x, z, r, h) in ((-32.0, -34.0, 0.38, 5.2), (-18.0, -38.0, 0.44, 6.0), (6.0, -42.0, 0.40, 5.4), (24.0, -35.0, 0.34, 4.6)):
            gw.bm_cyl(bm, (x, HIGH_H - 0.2, z), (x, HIGH_H + h, z), r, segs=14)
            # Bracing flange collar + conical rain cap on standoffs
            gw.bm_cyl(bm, (x, HIGH_H + h * 0.55, z), (x, HIGH_H + h * 0.55 + 0.14, z), r + 0.08, segs=14)
            gw.bm_lathe(bm, (x, HIGH_H + h + 0.28, z), (0, 1, 0), [(r * 1.48, 0.0), (0.0, 0.42)], segs=14)
        # Front-bay galvanized rooftop steam/exhaust vent stacks visible above the Halvorsen facade in pre-dawn lot views.
        for (vx, vz, vr, vh) in ((-14.0, -3.5, 0.24, 1.75), (3.0, -3.2, 0.28, 2.05), (18.0, -4.0, 0.24, 1.70)):
            gw.bm_box(bm, (vx, EAVE + 0.16, vz), (vr * 3.2, 0.32, vr * 3.2), uv_scale=1.0)
            gw.bm_cyl(bm, (vx, EAVE + 0.30, vz), (vx, EAVE + vh, vz), vr, segs=14)
            gw.bm_cyl(bm, (vx, EAVE + vh * 0.62, vz), (vx, EAVE + vh * 0.62 + 0.10, vz), vr + 0.06, segs=14)
            gw.bm_lathe(bm, (vx, EAVE + vh + 0.18, vz), (0, 1, 0), [(vr * 1.55, 0.0), (0.0, 0.28)], segs=14)
        # Cyclone dust-collector hopper silhouette on the west side of the high bay
        cx, cz = -42.0, -30.0
        gw.bm_lathe(bm, (cx, HIGH_H, cz), (0, 1, 0),
                    [(0.45, 0.0), (0.45, 0.8), (1.35, 2.8), (1.35, 5.4), (0.55, 5.8), (0.55, 7.2), (0.0, 7.2)], segs=16)

    pc.bm_obj("plant_lot_roof_stacks", stacks, [m["galv"]], parent=root, smooth_angle=35)

    # The press bay's own band of translucent panels shows above the front roof.
    def band(bm):
        for (a, b) in [(FX0 + 6.0, FX0 + 30.0), (FX0 + 36.0, FX1 - 30.0), (FX1 - 26.0, FX1 - 10.0)]:
            pc.bm_quad(bm, (a, HIGH_H - 2.6, HIGH_Z + 0.21), (b, HIGH_H - 2.6, HIGH_Z + 0.21), (b, HIGH_H - 1.4, HIGH_Z + 0.21), (a, HIGH_H - 1.4, HIGH_Z + 0.21))

    bb = pc.bm_obj("plant_lot_press_bay_lights", band, [m["wall_glow"]], parent=root, smooth_angle=None)
    uvl = bb.data.uv_layers[0].data
    co = np.array([bb.data.vertices[l.vertex_index].co for l in bb.data.loops])
    uvl.foreach_set("uv", np.stack([co[:, 0] / 9.7536, (co[:, 2] - (HIGH_H - 2.6)) / 1.2], 1).astype(np.float32).ravel())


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
                alt = PAINTS[int(rng.integers(0, len(PAINTS)))]
                # Avoid harsh near-black mismatched doors on light sedans (reads like a vertical shadow artifact under sodium lamps).
                p_lum = sum(pc.hexc(paint)) / 3.0
                a_lum = sum(pc.hexc(alt)) / 3.0
                if abs(p_lum - a_lum) < 0.22:
                    car["panelPaint"] = alt
            cars.append(car)
    # Keep Row B/C vehicles in the dock wing cleanly clear (>= 1.6 m) of the concrete light-pole base at (-41.20, 20.70)
    # without disturbing the RNG layout for the rest of the lot.
    pole0_x, pole0_z = STALL_X0 + 4 * STALL_W, ROW_B[1]
    for c in cars:
        if ROW_B[0] <= c["pos"][2] <= ROW_B[1] and abs(c["pos"][0] - pole0_x) < 2.2:
            # Shift pickup cleanly two stalls east into open stall i = 5 (-37.15) with ~2.76 m pole clearance.
            c["pos"][0] = round(stall_x(5) + (c["pos"][0] - stall_x(3)), 3)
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
    # Populate the shipping-dock parking wing (facing the MIDWEST FREIGHT dock, x in [-50, -30], Rows B/C/D)
    # with 4 early-shift commuter vehicles + utility workvan so the 5:41 AM dock wing feels lived-in and balanced
    # while staying completely clear of the player walk, driving aisles, and lot walkers.
    dock_wing = sorted([c for c in cars if c not in near_walk and -50.5 <= c["pos"][0] <= -30.5 and c["pos"][2] >= 14.0],
                       key=lambda c: c["pos"][0])
    dock_night = dock_wing[:4]
    if len(dock_night) >= 2:
        # Make one of the early dock-wing vehicles a weathered plant utility workvan parked near the freight bays.
        dock_night[0]["class"] = "workvan"
        dock_night[0]["paint"] = "#c9c6bb"
    occupied_dock = {(round(c["pos"][0]), round(c["pos"][2])) for c in cars}
    extra_dock_specs = [
        ("C", 6, "pickup", "#5a1e22", 0.0),
        ("D", 5, "midsize90", "#4b5a66", 180.0),
        ("B", 4, "workvan", "#c9c6bb", 180.0),
    ]
    for (erow, eidx, ecls, epaint, eyaw) in extra_dock_specs:
        if len(dock_night) >= 4:
            break
        ex = stall_x(eidx)
        ez0, ez1 = row_z(erow)
        eL = CAR_CLASSES[ecls][0]
        ezc = (ez0 + 0.54 + eL / 2) if erow == "C" else (ez1 - 0.54 - eL / 2)
        if any(abs(ex - ox) < 2.2 and abs(ezc - oz) < 3.5 for (ox, oz) in occupied_dock):
            continue
        ecar = {"name": f"plant_lot_parked_{len(cars)}", "class": ecls, "paint": epaint,
                "pos": [round(ex, 3), 0.0, round(ezc, 3)], "yawDeg": round(eyaw + float(rng.normal(0, 1.6)), 2)}
        cars.append(ecar)
        dock_night.append(ecar)
        occupied_dock.add((round(ex), round(ezc)))
    reserved_night = near_walk + dock_night
    rest = sorted([c for c in cars if c not in reserved_night], key=lambda c: math.hypot(c["pos"][0], c["pos"][2]) + rng.normal(0, 6.0))
    order = reserved_night + rest
    night_count = max(NIGHT_CARS + len(dock_night), len(reserved_night))
    for k, c in enumerate(order):
        c["arrive"] = k
        c["sets"] = ["night", "morning"] if k < night_count else ["morning"]
        pc.marker(c["name"], tuple(c["pos"]), c["yawDeg"], parent=root, extras={"class": c["class"], "paint": c["paint"], "arrive": k})
    arrival = plan_arrival(player, cars, root)
    return player, cars, arrival


def plan_arrival(player, cars, root):
    """At 5:41 the next car to arrive (the first one not parked yet) pulls in with its lights on: in from the road's
    westbound lane, right through the fence gap, west along the C/D aisle, into its stall a few spaces from the player."""
    near = [c for c in cars if "night" not in c["sets"] and c["class"] != "alder"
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
        "nightCars": sum(1 for c in cars if "night" in c["sets"]),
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
                          "plant_lot_oil_stains", "plant_lot_grass", "plant_lot_road", "plant_lot_road_shoulders", "plant_lot_road_lines",
                          "plant_lot_road_edge_lines", "plant_lot_stencil", "plant_lot_trees", "plant_lot_far_buildings",
                          "plant_lot_utility_poles", "plant_lot_utility_hardware", "plant_lot_road_lamp_lenses", "plant_lot_road_guardrails",
                          "plant_lot_road_sign_posts", "plant_lot_road_signs", "plant_lot_building_mass", "plant_lot_roof_stacks",
                          "plant_lot_press_bay_lights", "plant_lot_sidewalk_joints", "plant_lot_curb_paint", "plant_lot_basin_collars",
                          "plant_lot_catch_basins", "plant_lot_wheel_stops", "plant_lot_entrance_door", "plant_lot_door_sill",
                          "plant_lot_vestibule_box", "plant_lot_ash_urns", "plant_lot_gate_arm", "plant_lot_gatehouse_interior_room",
                          "plant_lot_monument_root",
                          "plant_lot_shipping_apron", "plant_lot_shipping_wing", "plant_lot_loading_docks", "plant_lot_semi_trailer",
                          "plant_lot_trailer_tape", "plant_lot_water_tower", "plant_lot_skyline_beacons", "plant_lot_horizon_lamps", "plant_lot_grime",
                          "plant_lot_weeds", "plant_lot_wall_stencil", "plant_lot_car_shadows_night", "plant_lot_car_shadows_morning"],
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
    build_transformer_and_bollards(m, root)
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
