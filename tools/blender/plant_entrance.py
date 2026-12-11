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
    """Two 2 x 4 ft fine perforated mineral-fiber ceiling tiles (1.22 m square) in a satin-white T-bar grid."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    rng = np.random.default_rng(seed)
    grain = gw.fbm((size, size), 96, seed, 3, periodic=True)
    # Fine acoustic pin-perforations + sparse delicate worm fissures (soft low-contrast mineral fiber).
    pin_h = np.zeros((size, size), dtype=np.float32)
    n_pins = 2400
    py = rng.integers(0, size, n_pins)
    px = rng.integers(0, size, n_pins)
    pr = rng.uniform(0.65, 1.35, n_pins).astype(np.float32)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            w = np.clip(1.0 - math.hypot(dx, dy) / 1.45, 0.0, 1.0)
            np.maximum.at(pin_h, ((py + dy) % size, (px + dx) % size), w * (0.55 + 0.35 * (pr > 1.0)))
    # Sparse short fine fissures so tiles read as mineral fiber rather than plain plaster.
    fiss_raw = gw.fbm((size, size), 48, seed + 5, 3, periodic=True)
    fiss = np.clip((fiss_raw - 0.67) * 5.0, 0.0, 1.0) * 0.45
    perf = np.clip(pin_h * 0.72 + fiss, 0.0, 1.0)
    # 2 x 4 ft T-bar metal grid with a thin recessed reveal shadow beside the bar.
    gx = np.minimum(np.abs(xx - 0.5), np.minimum(xx, 1.0 - xx))
    gy = np.minimum(yy, 1.0 - yy)
    grid = ((gx < 0.011) | (gy < 0.0065)).astype(np.float32)
    reveal = (((gx >= 0.011) & (gx < 0.016)) | ((gy >= 0.0065) & (gy < 0.010))).astype(np.float32)
    base = 0.90 + 0.028 * (grain - 0.5) - 0.068 * perf - 0.055 * reveal
    col = np.stack([base] * 3, -1) * np.array([0.97, 0.965, 0.935], dtype=np.float32)
    col = col * (1.0 - grid[:, :, None]) + grid[:, :, None] * np.array([0.93, 0.93, 0.91], dtype=np.float32)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = np.clip(1.0 - 0.08 * perf - 0.12 * reveal, 0.78, 1.0)
    orm[:, :, 1] = np.where(grid > 0, 0.48, np.clip(0.91 + 0.05 * grain, 0.88, 0.97))
    orm[:, :, 2] = np.where(grid > 0, 0.08, 0.0)
    h = -0.00022 * perf - 0.00045 * reveal + 0.00018 * grid + 0.00008 * grain
    nrm = gw.height_to_normal(h, 1.0)
    return col.astype(np.float32), orm, nrm


def cork_images(size=512, seed=41):
    """Fine granular pressed corkboard texture: multi-scale cork chips, warm ochre variation, pinhole dimples."""
    rng = np.random.default_rng(seed)

    def voronoi_cells(cells, s):
        r = np.random.default_rng(s)
        pts = r.random((cells, cells, 2)).astype(np.float32)
        val = r.random((cells, cells)).astype(np.float32)
        ys, xs = np.meshgrid(np.arange(size, dtype=np.float32) * cells / size,
                             np.arange(size, dtype=np.float32) * cells / size, indexing="ij")
        cy, cx = ys.astype(int), xs.astype(int)
        d1 = np.full((size, size), 1e9, dtype=np.float32)
        d2 = np.full((size, size), 1e9, dtype=np.float32)
        v1 = np.zeros((size, size), dtype=np.float32)
        for oy in (-1, 0, 1):
            for ox in (-1, 0, 1):
                ny, nx = (cy + oy) % cells, (cx + ox) % cells
                d = (cy + oy + pts[ny, nx, 1] - ys) ** 2 + (cx + ox + pts[ny, nx, 0] - xs) ** 2
                better = d < d1
                d2 = np.where(better, d1, np.minimum(d2, d))
                v1 = np.where(better, val[ny, nx], v1)
                d1 = np.where(better, d, d1)
        edge = np.clip(1.0 - (np.sqrt(d2) - np.sqrt(d1)) * 5.0, 0.0, 1.0)
        return v1, edge

    c_med, e_med = voronoi_cells(56, seed + 1)
    c_fine, e_fine = voronoi_cells(128, seed + 2)
    n_lo = gw.fbm((size, size), 8, seed + 3, 3, periodic=True)
    n_hi = gw.fbm((size, size), 160, seed + 4, 2, periodic=True)
    # Subtle scattered pinholes from past postings.
    holes = np.zeros((size, size), dtype=np.float32)
    hy = rng.integers(0, size, 140)
    hx = rng.integers(0, size, 140)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            w = max(0.0, 1.0 - math.hypot(dx, dy) / 1.5)
            np.maximum.at(holes, ((hy + dy) % size, (hx + dx) % size), w)
    # Blend warm tan, honey brown, and dark roasted cork flecks.
    mix_v = 0.58 * c_med + 0.42 * c_fine
    c_light = np.array([0.74, 0.56, 0.36], dtype=np.float32)
    c_mid = np.array([0.56, 0.39, 0.23], dtype=np.float32)
    c_dark = np.array([0.34, 0.22, 0.12], dtype=np.float32)
    col = np.where((mix_v > 0.45)[:, :, None],
                   c_mid + (c_light - c_mid) * ((mix_v - 0.45) / 0.55)[:, :, None],
                   c_dark + (c_mid - c_dark) * (mix_v / 0.45)[:, :, None])
    crevice = np.clip(0.55 * e_med + 0.45 * e_fine, 0.0, 1.0)
    col = col * (0.90 + 0.14 * n_lo[:, :, None]) * (1.0 - 0.26 * crevice[:, :, None]) * (1.0 - 0.42 * holes[:, :, None])
    col = np.clip(col + 0.035 * (n_hi - 0.5)[:, :, None], 0.03, 0.92)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = np.clip(1.0 - 0.20 * crevice - 0.30 * holes, 0.55, 1.0)
    orm[:, :, 1] = np.clip(0.88 + 0.08 * crevice + 0.04 * (1.0 - n_hi), 0.84, 0.98)
    orm[:, :, 2] = 0.0
    h = 0.00055 * (c_med - 0.5) + 0.00035 * (c_fine - 0.5) - 0.00055 * crevice - 0.0009 * holes + 0.00018 * n_hi
    nrm = gw.height_to_normal(h, 1.0)
    return col.astype(np.float32), orm, nrm


def liner_bag_images(size=256, seed=57):
    """Dark charcoal crinkled polyethylene trash liner bag: subtle sheen folds and creases."""
    n_lo = gw.fbm((size, size), 10, seed, 3, periodic=True)
    n_cr = np.abs(gw.fbm((size, size), 22, seed + 1, 4, periodic=True) - 0.5) * 2.0
    n_hi = gw.fbm((size, size), 56, seed + 2, 2, periodic=True)
    base = 0.065 + 0.022 * n_lo + 0.015 * (1.0 - n_cr)
    col = np.stack([base * 0.96, base * 0.98, base * 1.04], -1)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = np.clip(0.86 + 0.14 * n_cr, 0.72, 1.0)
    orm[:, :, 1] = np.clip(0.28 + 0.14 * n_lo + 0.06 * n_hi, 0.22, 0.46)
    orm[:, :, 2] = 0.0
    h = 0.0018 * n_lo - 0.0014 * n_cr + 0.00035 * n_hi
    nrm = gw.height_to_normal(h, 1.0)
    return col.astype(np.float32), orm, nrm


def work_twill_images(size=512, seed=63):
    """Matte 2/1 diagonal cotton work-shirt twill weave (washed slate-blue cloth, zero plastic sheen)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    # 2/1 diagonal twill ridges + subtle cross weft threads.
    diag = np.sin((xx * 0.55 + yy * 0.55) * 2.0 * math.pi / 4.0) * 0.5 + 0.5
    weft = np.sin(yy * 2.0 * math.pi / 3.0) * 0.5 + 0.5
    weave = 0.72 * diag + 0.28 * weft
    wash = gw.fbm((size, size), 12, seed, 4, periodic=True)
    slub = gw.fbm((size, size), 90, seed + 2, 2, periodic=True)
    # Neutral light gray-white so vertex colors control the washed navy-slate tint and fold AO.
    tone = 0.86 + 0.08 * (wash - 0.5) + 0.055 * (weave - 0.5) + 0.03 * (slub - 0.5)
    col = np.stack([tone, tone, tone * 1.01], -1)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = np.clip(0.90 + 0.10 * weave, 0.85, 1.0)
    orm[:, :, 1] = np.clip(0.92 + 0.05 * (1.0 - weave) + 0.02 * slub, 0.89, 0.98)
    orm[:, :, 2] = 0.0
    h = 0.00028 * weave + 0.00018 * slub + 0.00035 * wash
    nrm = gw.height_to_normal(h, 1.0)
    return col.astype(np.float32), orm, nrm


def hammertone_green_images(size=512, seed=71):
    """Classic Stanley-style green hammer-tone baked metallic enamel."""
    cells = 64
    r = np.random.default_rng(seed)
    pts = r.random((cells, cells, 2)).astype(np.float32)
    val = r.random((cells, cells)).astype(np.float32)
    ys, xs = np.meshgrid(np.arange(size, dtype=np.float32) * cells / size,
                         np.arange(size, dtype=np.float32) * cells / size, indexing="ij")
    cy, cx = ys.astype(int), xs.astype(int)
    d1 = np.full((size, size), 1e9, dtype=np.float32)
    v1 = np.zeros((size, size), dtype=np.float32)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            ny, nx = (cy + oy) % cells, (cx + ox) % cells
            d = (cy + oy + pts[ny, nx, 1] - ys) ** 2 + (cx + ox + pts[ny, nx, 0] - xs) ** 2
            better = d < d1
            v1 = np.where(better, val[ny, nx], v1)
            d1 = np.where(better, d, d1)
    dimple = np.clip(np.sqrt(d1) * 1.45, 0.0, 1.0)
    flake = gw.fbm((size, size), 120, seed + 3, 2, periodic=True)
    # Deep forest green in dimple centers, brighter silver-green metallic flake on dimple rims.
    c_deep = np.array([0.09, 0.24, 0.14], dtype=np.float32)
    c_rim = np.array([0.21, 0.40, 0.26], dtype=np.float32)
    w = np.clip(0.55 * dimple + 0.30 * v1 + 0.15 * flake, 0.0, 1.0)[:, :, None]
    col = c_deep * (1.0 - w) + c_rim * w
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = np.clip(0.88 + 0.12 * dimple, 0.82, 1.0)
    orm[:, :, 1] = np.clip(0.30 + 0.14 * (1.0 - dimple) + 0.05 * flake, 0.24, 0.48)
    orm[:, :, 2] = np.clip(0.38 + 0.14 * dimple, 0.30, 0.55)
    h = 0.00055 * (dimple ** 1.6) + 0.00012 * flake
    nrm = gw.height_to_normal(h, 1.0)
    return col.astype(np.float32), orm, nrm


def brushed_stainless_images(size=256, seed=79):
    """Fine circumferential brushed stainless steel for thermos cup cap and retaining bands."""
    streak = np.repeat(gw.fbm((size, 16), 32, seed, 3, periodic=True), size // 16, axis=1)
    fine = gw.fbm((size, size), 96, seed + 1, 2, periodic=True)
    g = 0.78 + 0.06 * (streak - 0.5) + 0.03 * (fine - 0.5)
    col = np.stack([g * 0.99, g, g * 1.01], -1)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 1] = np.clip(0.24 + 0.09 * streak + 0.04 * fine, 0.18, 0.38)
    orm[:, :, 2] = 0.94
    nrm = gw.height_to_normal(0.00018 * streak + 0.00006 * fine, 1.0)
    return col.astype(np.float32), orm, nrm


def load_label_art(stem, embed_as):
    """Load a pre-rendered texture from tools/label_art/out/<stem>.webp and pack it into the blend."""
    path = os.path.join(gw.REPO_ROOT, "tools", "label_art", "out", f"{stem}.webp")
    img = bpy.data.images.load(path, check_existing=False)
    img.name = embed_as
    img.colorspace_settings.name = "sRGB"
    img.pack()
    return img


def locker_photo_image():
    """Warm 1990s 4x6 snapshot of Roger's family on the porch with a thin vintage white photo border."""
    path = os.path.join(gw.REPO_ROOT, "tools", "label_art", "out", "family_photo.webp")
    src = gw.load_np(path, colorspace="sRGB")  # (H, W, 3), rows bottom-up
    h, w = src.shape[:2]
    # Warm 1990s Kodak print tone and gentle contrast lift so faces read clearly inside the dim locker.
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r2 = ((xx / max(w - 1, 1) - 0.5) * 2.0) ** 2 + ((yy / max(h - 1, 1) - 0.5) * 2.0) ** 2
    vig = np.clip(1.0 - 0.10 * r2, 0.85, 1.0)[:, :, None]
    warm = np.clip(src * np.array([1.04, 1.01, 0.94], dtype=np.float32) * vig, 0.0, 1.0)
    # Subtle 1990s glossy print white border (~4% all around).
    bw, bh = max(8, int(w * 0.042)), max(8, int(h * 0.048))
    out = np.empty((h + 2 * bh, w + 2 * bw, 3), dtype=np.float32)
    out[:] = np.array([0.93, 0.91, 0.86], dtype=np.float32)
    out[bh:bh + h, bw:bw + w] = warm
    # Faint film grain across the photo.
    grain = gw.fbm(out.shape[:2], 140, 1147, 2)
    out = np.clip(out * (0.97 + 0.05 * grain[:, :, None]), 0.0, 1.0)
    return gw.np_image("pi_locker_photo_color", out, "sRGB")


# ---------------------------------------------------------------------------
# Anti-aliased font glyph rasterizer for crisp printed bulletin notices
# ---------------------------------------------------------------------------
class _GlyphCache:
    """Rasterizes Liberation Sans characters from Blender FONT curves into supersampled alpha bitmaps."""

    def __init__(self, cap_px=40, ss=2):
        self.cap_px = cap_px
        self.ss = ss
        self._cache = {}
        self._ref_w = {}

    def _font_width(self, text, bold, condensed):
        cu = bpy.data.curves.new("_gw_c", "FONT")
        cu.body = text
        cu.font = pc.font(bold, condensed)
        cu.size = 1.0
        cu.resolution_u = 2
        tmp = bpy.data.objects.new("_gw_o", cu)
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

    def get(self, ch, bold=False, condensed=False):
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
        cu = bpy.data.curves.new("_gl_c", "FONT")
        cu.body = ch
        cu.font = pc.font(bold, condensed)
        cu.size = 1.0
        cu.resolution_u = 4
        tmp = bpy.data.objects.new("_gl_o", cu)
        bpy.context.scene.collection.objects.link(tmp)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
        bpy.data.objects.remove(tmp)
        bpy.data.curves.remove(cu)
        me.calc_loop_triangles()
        nv = len(me.vertices)
        nt = len(me.loop_triangles)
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
        minx = int(math.floor(xy[:, 0].min())) - self.ss
        maxx = int(math.ceil(xy[:, 0].max())) + self.ss
        miny = int(math.floor(xy[:, 1].min())) - self.ss
        maxy = int(math.ceil(xy[:, 1].max())) + self.ss
        # Snap to ss multiples for clean box downsampling.
        minx = (minx // self.ss) * self.ss
        miny = (miny // self.ss) * self.ss
        maxx = ((maxx + self.ss - 1) // self.ss) * self.ss
        maxy = ((maxy + self.ss - 1) // self.ss) * self.ss
        W = max(self.ss, maxx - minx)
        H = max(self.ss, maxy - miny)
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
        # Downsample ss x ss -> anti-aliased alpha, flipped top-down (row 0 = top of glyph).
        aa = buf.reshape(H // self.ss, self.ss, W // self.ss, self.ss).mean(axis=(1, 3)).astype(np.float32)
        aa = aa[::-1].copy()
        res = (aa, minx / scale, maxy / scale, adv)
        self._cache[key] = res
        return res

    def measure(self, text, px_h, bold=False, condensed=False):
        return sum(self.get(ch, bold, condensed)[3] for ch in text) * px_h

    def draw(self, img, text, x, y_base, px_h, color, bold=False, condensed=False, align="left", max_w=None):
        """Stamp anti-aliased text onto a top-down (H, W, 3) float32 image at baseline y_base."""
        tot_w = self.measure(text, px_h, bold, condensed)
        sx = 1.0
        if max_w is not None and tot_w > max_w and tot_w > 1e-4:
            sx = max_w / tot_w
            tot_w = max_w
        if align == "center":
            cx = x - tot_w * 0.5
        elif align == "right":
            cx = x - tot_w
        else:
            cx = x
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
                # Bilinear resample aa to (th, tw)
                ys = np.linspace(0, gh - 1, th, dtype=np.float32)
                xs = np.linspace(0, gw_ - 1, tw, dtype=np.float32)
                y0 = np.floor(ys).astype(np.int32)
                x0 = np.floor(xs).astype(np.int32)
                y1 = np.minimum(y0 + 1, gh - 1)
                x1 = np.minimum(x0 + 1, gw_ - 1)
                fy = (ys - y0)[:, None]
                fx = (xs - x0)[None, :]
                sub = (aa[y0][:, x0] * (1.0 - fx) + aa[y0][:, x1] * fx) * (1.0 - fy) + (
                    aa[y1][:, x0] * (1.0 - fx) + aa[y1][:, x1] * fx
                ) * fy
                # Clip to image bounds
                ix0, iy0 = max(0, dx0), max(0, dy0)
                ix1, iy1 = min(W, dx0 + tw), min(H, dy0 + th)
                if ix1 > ix0 and iy1 > iy0:
                    a = sub[iy0 - dy0:iy1 - dy0, ix0 - dx0:ix1 - dx0, None]
                    img[iy0:iy1, ix0:ix1] = img[iy0:iy1, ix0:ix1] * (1.0 - a) + col * a
            cx += adv * px_h * sx


_GLYPHS = None


def glyphs():
    global _GLYPHS
    if _GLYPHS is None:
        _GLYPHS = _GlyphCache(cap_px=40, ss=2)
    return _GLYPHS


def _srgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=np.float32)


def bulletin_atlas_image():
    """2048 x 1024 atlas (4 x 2 cells of 512 x 512) of crisp printed plant bulletin notices (zero black bars)."""
    W, H = 2048, 1024
    CW, CH = 512, 512
    atlas = np.ones((H, W, 3), dtype=np.float32) * 0.92
    gc = glyphs()
    ink = _srgb("#1c1d20")
    ink_soft = _srgb("#33363b")
    ink_red = _srgb("#9e221b")
    ink_blue = _srgb("#1d3e76")
    rule_c = _srgb("#474a50")

    def prep_sheet(col_idx, row_idx, paper_hex, seed):
        x0, y0 = col_idx * CW, row_idx * CH
        sub = atlas[y0:y0 + CH, x0:x0 + CW]
        base = _srgb(paper_hex)
        grain = gw.fbm((CH, CW), 42, seed, 3)
        yy, xx = np.mgrid[0:CH, 0:CW].astype(np.float32)
        edge = np.minimum(np.minimum(xx, CW - 1 - xx), np.minimum(yy, CH - 1 - yy))
        vig = np.clip(0.92 + 0.08 * np.clip(edge / 32.0, 0.0, 1.0), 0.90, 1.0)
        # Subtle horizontal fold crease across mid-sheet.
        crease = 1.0 - 0.035 * np.exp(-((yy - CH * 0.51) / 4.5) ** 2)
        sub[:] = np.clip(base * (0.955 + 0.055 * grain[:, :, None]) * vig[:, :, None] * crease[:, :, None], 0.0, 1.0)
        return sub

    def hline(sub, y, x0=34, x1=CW - 34, th=2, c=rule_c):
        sub[max(0, y):min(CH, y + th), x0:x1] = c

    def vline(sub, x, y0, y1, th=2, c=rule_c):
        sub[y0:y1, max(0, x):min(CW, x + th)] = c

    # Cell (0, 0): NOTICE - Line 4 break times
    s = prep_sheet(0, 0, "#f2eee2", 301)
    hline(s, 48, 32, CW - 32, 4, ink)
    gc.draw(s, "NOTICE", CW // 2, 104, 48, ink, bold=True, align="center")
    hline(s, 120, 32, CW - 32, 3, ink)
    gc.draw(s, "EFFECTIVE MONDAY, OCT 20", CW // 2, 166, 26, ink_red, bold=True, align="center", max_w=440)
    gc.draw(s, "PRESS LINE 4 BREAK SCHEDULE", 38, 214, 22, ink, bold=True, max_w=436)
    gc.draw(s, "MOVES TO THE FOLLOWING TIMES:", 38, 246, 20, ink, bold=True, max_w=436)
    hline(s, 264, 38, CW - 38, 2, rule_c)
    for yy, lbl, tm in ((302, "FIRST BREAK:", "9:00 AM"), (338, "LUNCH PERIOD:", "11:30 AM"), (374, "SECOND BREAK:", "2:00 PM")):
        gc.draw(s, lbl, 48, yy, 22, ink, bold=True)
        gc.draw(s, tm, CW - 48, yy, 22, ink, bold=True, align="right")
    hline(s, 394, 38, CW - 38, 2, rule_c)
    gc.draw(s, "RETURN TO STATION ON THE BELL.", 38, 430, 19, ink, bold=True, max_w=436)
    gc.draw(s, "DO NOT LEAVE PRESSES RUNNING.", 38, 458, 19, ink_soft, bold=True, max_w=436)
    gc.draw(s, "FLOOR OPERATIONS  -  POSTED 10/14", CW // 2, 492, 16, ink, bold=True, align="center")

    # Cell (1, 0): OVERTIME SIGN-UP (yellow sheet right beside the hero flyer!)
    s = prep_sheet(1, 0, "#efde74", 302)
    gc.draw(s, "OVERTIME SIGN-UP", CW // 2, 84, 38, ink, bold=True, align="center", max_w=450)
    gc.draw(s, "SATURDAY, OCT 25  |  6 AM - 2 PM", CW // 2, 118, 21, ink, bold=True, align="center", max_w=450)
    hline(s, 134, 28, CW - 28, 3, ink)
    # Ruled table header + rows
    ty0 = 142
    s[ty0:ty0 + 30, 28:CW - 28] *= 0.88
    gc.draw(s, "EMPLOYEE NAME", 38, ty0 + 22, 18, ink, bold=True)
    gc.draw(s, "LINE", 312, ty0 + 22, 18, ink, bold=True)
    gc.draw(s, "SHIFT", 398, ty0 + 22, 18, ink, bold=True)
    rows = [
        ("1. KOWALSKI, M.", "L-4", "1ST"),
        ("2. DOMBROWSKI, S.", "L-4", "1ST"),
        ("3. PATEL, R.", "L-2", "1ST"),
        ("4. HENDERSON, T.", "L-3", "2ND"),
        ("5. GARCIA, L.", "L-1", "1ST"),
        ("6.", "", ""),
        ("7.", "", ""),
        ("8.", "", ""),
        ("9.", "", ""),
    ]
    row_h = 31
    for i, (nm, ln, sh) in enumerate(rows):
        ry = ty0 + 30 + i * row_h
        hline(s, ry, 28, CW - 28, 2, rule_c)
        gc.draw(s, nm, 38, ry + 23, 19, ink_blue if ln else ink, bold=True, max_w=260)
        if ln:
            gc.draw(s, ln, 314, ry + 23, 19, ink_blue, bold=True)
            gc.draw(s, sh, 402, ry + 23, 19, ink_blue, bold=True)
    ty_end = ty0 + 30 + len(rows) * row_h
    hline(s, ty_end, 28, CW - 28, 2, ink)
    vline(s, 28, ty0, ty_end, 2, ink)
    vline(s, 304, ty0, ty_end, 2, rule_c)
    vline(s, 388, ty0, ty_end, 2, rule_c)
    vline(s, CW - 28, ty0, ty_end, 2, ink)
    gc.draw(s, "SIGN BY THURSDAY 3:00 PM - FOREMAN REQ.", CW // 2, 488, 16, ink, bold=True, align="center", max_w=460)

    # Cell (2, 0): UNION HALL (pink sheet)
    s = prep_sheet(2, 0, "#f2c6be", 303)
    hline(s, 46, 32, CW - 32, 3, ink)
    gc.draw(s, "UAW LOCAL 412", CW // 2, 96, 40, ink, bold=True, align="center", max_w=440)
    gc.draw(s, "MONTHLY MEMBERSHIP MEETING", CW // 2, 132, 23, ink_red, bold=True, align="center", max_w=440)
    hline(s, 148, 32, CW - 32, 2, ink)
    gc.draw(s, "THURSDAY, OCT 23 AT 4:30 PM", CW // 2, 188, 23, ink, bold=True, align="center", max_w=440)
    gc.draw(s, "UNION HALL - 418 MILL STREET", CW // 2, 218, 20, ink, bold=True, align="center", max_w=440)
    gc.draw(s, "AGENDA ITEMS:", 40, 264, 21, ink, bold=True)
    for k, ln in enumerate((
        "- SHIFT DIFFERENTIAL VOTE",
        "- CONTRACT COMMITTEE REPORT",
        "- PRESS SAFETY & GRIEVANCES",
        "- NOVEMBER STEWARD ELECTIONS",
    )):
        gc.draw(s, ln, 44, 302 + k * 34, 19, ink, bold=True, max_w=428)
    hline(s, 440, 32, CW - 32, 2, rule_c)
    gc.draw(s, "COFFEE & DONUTS AT 4:15 PM", CW // 2, 472, 18, ink, bold=True, align="center")
    gc.draw(s, "ALL MEMBERS ENCOURAGED TO ATTEND", CW // 2, 496, 16, ink_soft, bold=True, align="center")

    # Cell (3, 0): JOB POSTING (white sheet bottom-left)
    s = prep_sheet(3, 0, "#f2eee2", 304)
    s[44:108, 32:CW - 32] = ink_blue
    gc.draw(s, "JOB POSTING", CW // 2, 91, 40, _srgb("#f4f2eb"), bold=True, align="center", max_w=430)
    gc.draw(s, "DIE SETTER - 2ND SHIFT", CW // 2, 150, 28, ink, bold=True, align="center", max_w=440)
    hline(s, 166, 34, CW - 34, 3, ink)
    for k, (k_lbl, v_lbl) in enumerate((
        ("DEPARTMENT:", "STAMPING BAY B"),
        ("HOURS:", "3:00 PM - 11:30 PM"),
        ("PAY GRADE:", "CLASS 4 ($16.40/HR)"),
        ("OPENINGS:", "1 FULL-TIME POSITION"),
    )):
        ry = 204 + k * 34
        gc.draw(s, k_lbl, 38, ry, 20, ink, bold=True)
        gc.draw(s, v_lbl, 206, ry, 20, ink, bold=True, max_w=272)
    hline(s, 330, 34, CW - 34, 2, rule_c)
    gc.draw(s, "QUALIFICATIONS:", 38, 364, 20, ink, bold=True)
    gc.draw(s, "- 3 YRS PROGRESSIVE DIE EXP.", 42, 396, 18, ink, bold=True, max_w=432)
    gc.draw(s, "- CRANE & FORKLIFT CERTIFIED", 42, 424, 18, ink, bold=True, max_w=432)
    gc.draw(s, "BID AT HR WINDOW BY OCT 28", CW // 2, 464, 19, ink_red, bold=True, align="center", max_w=440)
    gc.draw(s, "HALVORSEN STAMPING CO. - EOE", CW // 2, 492, 16, ink, bold=True, align="center")

    # Cell (0, 1): FOR SALE (light blue half-sheet bottom-center; clear top margin below pushpin)
    s = prep_sheet(0, 1, "#cde0ee", 305)
    hline(s, 68, 28, CW - 28, 3, ink_blue)
    gc.draw(s, "FOR SALE", CW // 2, 130, 54, ink_blue, bold=True, align="center")
    hline(s, 148, 28, CW - 28, 3, ink_blue)
    gc.draw(s, "'88 16 FT BASS BOAT + TRAILER", CW // 2, 204, 30, ink, bold=True, align="center", max_w=456)
    gc.draw(s, "40 HP MERCURY - RUNS STRONG", CW // 2, 256, 26, ink, bold=True, align="center", max_w=456)
    gc.draw(s, "NEW BATTERY & TROLLING MOTOR", CW // 2, 306, 25, ink, bold=True, align="center", max_w=456)
    gc.draw(s, "GARAGE KEPT  -  CLEAN TITLE", CW // 2, 356, 25, ink, bold=True, align="center", max_w=456)
    hline(s, 390, 32, CW - 32, 2, rule_c)
    gc.draw(s, "$2,400 OBO  -  CALL DAVE EXT 214", CW // 2, 450, 30, ink_red, bold=True, align="center", max_w=456)

    # Cell (1, 1): SECOND SHIFT (white sheet bottom-right)
    s = prep_sheet(1, 1, "#f2eee2", 306)
    gc.draw(s, "SECOND SHIFT", CW // 2, 88, 40, ink, bold=True, align="center", max_w=440)
    gc.draw(s, "PRODUCTION SCHEDULE - OCT 20", CW // 2, 124, 22, ink_blue, bold=True, align="center", max_w=440)
    hline(s, 140, 32, CW - 32, 3, ink)
    for k, ln in enumerate((
        "LINE 1:  MON - FRI  3:00 - 11:30",
        "LINE 2:  DIE CHANGEOVER TUE",
        "LINE 3:  MON - THU  3:00 - 11:30",
        "LINE 4:  MON - FRI  3:00 - 11:30",
        "WELD CELL:  MON - FRI  FULL RUN",
        "SHIP DOCK:  OPEN UNTIL 10:00 PM",
    )):
        gc.draw(s, ln, 38, 184 + k * 37, 20, ink, bold=True, max_w=436)
    hline(s, 408, 32, CW - 32, 2, rule_c)
    gc.draw(s, "SUPERVISOR: R. CALLAHAN", 38, 446, 20, ink, bold=True)
    gc.draw(s, "REPORT TO TOOL CRIB AT 2:55 PM", 38, 480, 19, ink, bold=True, max_w=436)

    # Cell (2, 1): TURKEY RAFFLE (light green sheet)
    s = prep_sheet(2, 1, "#d6ebc4", 307)
    hline(s, 48, 30, CW - 30, 3, ink)
    gc.draw(s, "TURKEY RAFFLE", CW // 2, 102, 42, ink_red, bold=True, align="center", max_w=440)
    gc.draw(s, "ANNUAL PLANT FUNDRAISER", CW // 2, 140, 23, ink, bold=True, align="center", max_w=440)
    hline(s, 158, 30, CW - 30, 2, ink)
    gc.draw(s, "$1 PER TICKET", CW // 2, 216, 36, ink, bold=True, align="center")
    gc.draw(s, "6 TICKETS FOR $5", CW // 2, 258, 26, ink_blue, bold=True, align="center")
    gc.draw(s, "12 BUTTERBALL TURKEYS", CW // 2, 314, 25, ink, bold=True, align="center", max_w=440)
    gc.draw(s, "DRAWING: FRI NOV 14 AT NOON", CW // 2, 356, 22, ink, bold=True, align="center", max_w=440)
    gc.draw(s, "PROCEEDS TO LOCAL FOOD BANK", CW // 2, 396, 20, ink, bold=True, align="center", max_w=440)
    hline(s, 424, 34, CW - 34, 2, rule_c)
    gc.draw(s, "SEE DEB IN THE BREAK ROOM", CW // 2, 470, 24, ink, bold=True, align="center", max_w=440)

    # Cell (3, 1): SAFETY REMINDER (spare corridor/board notice)
    s = prep_sheet(3, 1, "#f2eee2", 308)
    s[34:96, 30:CW - 30] = ink_red
    gc.draw(s, "SAFETY FIRST", CW // 2, 80, 38, _srgb("#f6f4ee"), bold=True, align="center")
    gc.draw(s, "EYE & EAR PROTECTION REQUIRED", CW // 2, 146, 22, ink, bold=True, align="center", max_w=440)
    gc.draw(s, "BEYOND THE PRESS FLOOR DOORS.", CW // 2, 182, 20, ink_soft, align="center", max_w=440)
    gc.draw(s, "REPLACE WORN EARPLUGS AT CRIB.", CW // 2, 232, 19, ink_soft, align="center", max_w=440)
    gc.draw(s, "REPORT SPILLS IMMEDIATELY.", CW // 2, 274, 19, ink_soft, align="center", max_w=440)
    hline(s, 326, 36, CW - 36, 2, rule_c)
    gc.draw(s, "SAFETY COMMITTEE - EXT 108", CW // 2, 386, 20, ink, bold=True, align="center")

    return atlas[::-1].copy()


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
                                   orm=gw.np_image("pi_ceiling_orm", orm, "Non-Color"), vertex_color=True, normal_strength=0.28)
    col, orm, nrm = cork_images()
    m["cork"] = gw.pbr_material("pi_cork", color=gw.np_image("pi_cork_color", col), normal=gw.np_image("pi_cork_normal", nrm, "Non-Color"),
                                orm=gw.np_image("pi_cork_orm", orm[::2, ::2], "Non-Color"), vertex_color=False, normal_strength=0.65)
    m["notices"] = gw.pbr_material("pi_bulletin_notices", color=gw.np_image("pi_bulletin_notices_color", bulletin_atlas_image()),
                                   roughness=0.88, metallic=0.0, vertex_color=False, double_sided=True)
    m["paint"] = gw.worn_paint_material("pi_paint", (0.93, 0.93, 0.93), size=1024, seed=9, dirt=0.25, roughness=0.45, vertex_color=True)
    m["steel"] = gw.pbr_material("pi_steel", base=(0.8, 0.8, 0.8), roughness=0.32, metallic=1.0, vertex_color=True)
    m["brass"] = gw.pbr_material("pi_brass", base=pc.hexc("#c8a048"), roughness=0.26, metallic=0.92, vertex_color=False)
    m["ext_red"] = gw.pbr_material("pi_ext_red", base=pc.hexc("#b61c16"), roughness=0.25, metallic=0.08, coat=0.45, vertex_color=False)
    m["rubber_black"] = gw.pbr_material("pi_rubber_black", base=pc.hexc("#1b1c1e"), roughness=0.82, metallic=0.0, vertex_color=False)
    m["ext_label"] = gw.pbr_material("pi_ext_label", color=load_label_art("extinguisher_label", "pi_ext_label_color"),
                                     roughness=0.38, metallic=0.0, vertex_color=False)
    col, orm, nrm = liner_bag_images()
    m["liner_bag"] = gw.pbr_material("pi_liner_bag", color=gw.np_image("pi_liner_bag_color", col),
                                     normal=gw.np_image("pi_liner_bag_normal", nrm, "Non-Color"),
                                     orm=gw.np_image("pi_liner_bag_orm", orm, "Non-Color"),
                                     vertex_color=False, normal_strength=0.75, double_sided=True)
    m["trash_bin"] = gw.pbr_material("pi_trash_bin", base=pc.hexc("#686d71"), roughness=0.64, metallic=0.0, vertex_color=False)
    m["ceil_trim"] = gw.pbr_material("pi_ceil_trim", base=pc.hexc("#e8e7e0"), roughness=0.52, metallic=0.08, vertex_color=False)
    m["locker_photo"] = gw.pbr_material("pi_locker_photo", color=locker_photo_image(), roughness=0.24, metallic=0.0, vertex_color=False)
    # Translucent crepe masking tape strips holding Roger's snapshot to the steel locker back wall.
    tape_arr = np.empty((64, 128, 4), dtype=np.float32)
    tn = gw.fbm((64, 128), 28, 1149, 2)
    tape_arr[:, :, :3] = _srgb("#e4d4a6") * (0.94 + 0.08 * tn[:, :, None])
    tape_arr[:, :, 3] = np.clip(0.64 + 0.08 * tn, 0.56, 0.76)
    m["masking_tape"] = gw.pbr_material("pi_masking_tape", color=gw.np_image("pi_masking_tape_color", tape_arr),
                                        roughness=0.84, metallic=0.0, alpha=True, double_sided=True)
    col, orm, nrm = work_twill_images()
    m["work_twill"] = gw.pbr_material("pi_locker_twill", color=gw.np_image("pi_locker_twill_color", col),
                                      normal=gw.np_image("pi_locker_twill_normal", nrm, "Non-Color"),
                                      orm=gw.np_image("pi_locker_twill_orm", orm[::2, ::2], "Non-Color"),
                                      vertex_color=True, normal_strength=0.55, double_sided=True)
    m["shirt_button"] = gw.pbr_material("pi_shirt_button", base=pc.hexc("#232830"), roughness=0.45, metallic=0.0, vertex_color=False)
    col, orm, nrm = hammertone_green_images()
    m["thermos_green"] = gw.pbr_material("pi_thermos_green", color=gw.np_image("pi_thermos_green_color", col),
                                         normal=gw.np_image("pi_thermos_green_normal", nrm, "Non-Color"),
                                         orm=gw.np_image("pi_thermos_green_orm", orm[::2, ::2], "Non-Color"),
                                         vertex_color=False, normal_strength=0.70)
    col, orm, nrm = brushed_stainless_images()
    m["thermos_steel"] = gw.pbr_material("pi_thermos_steel", color=gw.np_image("pi_thermos_steel_color", col),
                                         normal=gw.np_image("pi_thermos_steel_normal", nrm, "Non-Color"),
                                         orm=gw.np_image("pi_thermos_steel_orm", orm, "Non-Color"),
                                         vertex_color=False, normal_strength=0.45)
    m["thermos_black"] = gw.pbr_material("pi_thermos_black", base=pc.hexc("#191b1d"), roughness=0.48, metallic=0.0, vertex_color=False)
    m["pin_red"] = gw.pbr_material("pi_pin_red", base=pc.hexc("#c4231c"), roughness=0.22, metallic=0.0, coat=0.5, vertex_color=False)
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
def wall(bm, a, b, holes=(), y0=0.0, y1=CEIL + 0.18, t=WALL_T):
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
        # Entry hall sides and its north shoulders (extended cleanly past the corner for zero plenum seam).
        wall(bm, (HALL[0] - 0.1, EXT_IN), (HALL[0] - 0.1, HALL[3] - 0.2))
        wall(bm, (HALL[1] + 0.1, EXT_IN), (HALL[1] + 0.1, HALL[3] - 0.2))
        wall(bm, (HALL[0] - 0.2, HALL[3] - 0.1), (COR[0] - 0.1, HALL[3] - 0.1))
        wall(bm, (COR[1] + 0.1, HALL[3] - 0.1), (HALL[1] + 0.2, HALL[3] - 0.1))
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
        # Embed every ceiling slab 6 cm into the surrounding CMU wall thickness so no corner light leak can appear.
        pad = 0.06
        for (x0, x1, z0, z1) in rects:
            xa, xb = min(x0, x1) - pad, max(x0, x1) + pad
            za, zb = max(z0, z1) + pad, min(z0, z1) - pad
            pc.bm_quad(bm, (xa, CEIL, zb), (xb, CEIL, zb), (xb, CEIL, za), (xa, CEIL, za), uv_scale=1 / 1.2192)

    ce = pc.bm_obj("plant_int_ceiling", ceiling, [m["ceiling"]], parent=root, smooth_angle=None)
    # Water stains on a few tiles near the exterior wall and the break room.
    def stains(q):
        s = np.ones(len(q))
        for (sx, sz, r) in ((-0.6, -1.0, 0.45), (0.4, -9.3, 0.35), (-5.2, -8.4, 0.5)):
            s *= 1.0 - 0.35 * np.exp(-((q[:, 0] - sx) ** 2 + (q[:, 2] - sz) ** 2) / (r * r))
        return s

    pc.tint(ce, (1.0, 0.99, 0.96), grime=stains)

    # Satin-white aluminum perimeter wall-angle molding sealing the CMU-to-ceiling junction around vestibule and corridor.
    def ceil_trim(bm):
        h_leg = 0.026
        w_leg = 0.026
        yt = CEIL - h_leg * 0.5
        # Vestibule west, east, south, and north shoulder walls
        for x, nx in ((HALL[0], 1), (HALL[1], -1)):
            gw.bm_box(bm, (x + nx * (w_leg * 0.5), yt, (HALL[2] + HALL[3]) * 0.5), (w_leg, h_leg, HALL[2] - HALL[3] + 0.02), uv_scale=1.0)
        gw.bm_box(bm, (0.0, yt, HALL[2] - w_leg * 0.5), (HALL[1] - HALL[0] + 0.02, h_leg, w_leg), uv_scale=1.0)
        gw.bm_box(bm, ((HALL[0] + COR[0]) * 0.5, yt, HALL[3] + w_leg * 0.5), (COR[0] - HALL[0] + 0.04, h_leg, w_leg), uv_scale=1.0)
        gw.bm_box(bm, ((COR[1] + HALL[1]) * 0.5, yt, HALL[3] + w_leg * 0.5), (HALL[1] - COR[1] + 0.04, h_leg, w_leg), uv_scale=1.0)
        # Main corridor west, east, and north end walls
        for x, nx in ((COR[0], 1), (COR[1], -1)):
            gw.bm_box(bm, (x + nx * (w_leg * 0.5), yt, (COR[2] + COR[3]) * 0.5), (w_leg, h_leg, COR[2] - COR[3] + 0.02), uv_scale=1.0)
        gw.bm_box(bm, (0.0, yt, COR[3] + w_leg * 0.5), (COR[1] - COR[0] + 0.02, h_leg, w_leg), uv_scale=1.0)

    pc.bm_obj("plant_int_ceiling_trim", ceil_trim, [m["ceil_trim"]], parent=root, smooth_angle=None)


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
        gw.bm_box(bm, (x - 0.012, 1.45, zc), (0.024, 1.0, 1.52), uv_scale=2.2)

    pc.bm_obj("plant_entrance_bulletin_board", board, [m["cork"]], parent=root, smooth_angle=None)

    def trim(bm):
        for dy in (-0.5, 0.5):
            gw.bm_box(bm, (x - 0.02, 1.45 + dy, zc), (0.03, 0.03, 1.55), uv_scale=1.0)
        for dz in (-0.76, 0.76):
            gw.bm_box(bm, (x - 0.02, 1.45, zc + dz), (0.03, 1.03, 0.03), uv_scale=1.0)

    tr = pc.bm_obj("plant_entrance_bulletin_trim", trim, [m["steel"]], parent=root, smooth_angle=None)
    pc.tint(tr, C["alum"])

    # Printed notices mapped to the 4 x 2 cells of bulletin_atlas_image() (zero black-bar placeholders).
    notices = [
        # (z offset, y, w, h, name, atlas_col, atlas_row, tilt_deg)
        (-0.52, 1.66, 0.215, 0.28, "notice", 0, 0, -1.2),
        (-0.24, 1.70, 0.215, 0.28, "overtime_sign_up", 1, 0, 0.9),
        (0.45, 1.68, 0.215, 0.28, "union_hall", 2, 0, -0.8),
        (-0.48, 1.22, 0.215, 0.28, "job_posting", 3, 0, 1.1),
        (-0.15, 1.24, 0.19, 0.14, "for_sale", 0, 1, -1.5),
        (0.18, 1.22, 0.215, 0.28, "second_shift", 1, 1, 0.7),
        (0.52, 1.20, 0.17, 0.22, "turkey_raffle", 2, 1, -1.0),
    ]

    def notice_sheet(bm, cy, cz, w, h, col_i, row_i, tilt_deg):
        """Slightly tilted printed sheet with subtle bottom-corner lift off the corkboard."""
        uv = bm.loops.layers.uv.verify()
        ang = math.radians(tilt_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        u0, u1 = col_i / 4.0 + 0.002, (col_i + 1) / 4.0 - 0.002
        # Row 0 is top of image (v in [0.5, 1.0]); row 1 is bottom (v in [0.0, 0.5]).
        v1 = 1.0 - row_i * 0.5 - 0.002
        v0 = v1 - 0.5 + 0.004
        # 2 x 3 grid so the lower corners gently curl 1.8 mm away from the cork.
        nx_g, ny_g = 3, 4
        grid = []
        for j in range(ny_g):
            tv = j / (ny_g - 1)  # 0 = bottom, 1 = top
            row_vs = []
            for i in range(nx_g):
                tu = i / (nx_g - 1)  # 0 = left (-z), 1 = right (+z)
                lz = (tu - 0.5) * w
                ly = (tv - 0.5) * h
                rz = lz * ca - ly * sa
                ry = lz * sa + ly * ca
                curl = 0.0022 * ((1.0 - tv) ** 2) * (0.35 + 0.65 * abs(tu - 0.5) * 2.0)
                px = x - 0.0258 - curl
                row_vs.append((bm.verts.new(gw.g2b(px, cy + ry, cz + rz)), u0 + tu * (u1 - u0), v0 + tv * (v1 - v0)))
            grid.append(row_vs)
        for j in range(ny_g - 1):
            for i in range(nx_g - 1):
                a, b_, c_, d_ = grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]
                f = bm.faces.new((a[0], b_[0], c_[0], d_[0]))
                f.smooth = True
                for lp, vt in zip(f.loops, (a, b_, c_, d_)):
                    lp[uv].uv = (vt[1], vt[2])
                gw.keep_winding(bm, [f])

    def all_notices(bm):
        for (dz, y, w, h, _nm, ci, ri, tilt) in notices:
            notice_sheet(bm, y, zc + dz, w, h, ci, ri, tilt)

    pc.bm_obj("plant_entrance_notices", all_notices, [m["notices"]], parent=root, smooth_angle=35)

    # The story's flyer: letter size, portrait, its own mesh with UVs 0..1 across the face (textured at runtime).
    fz_hero, fy_hero, fw_hero, fh_hero = zc + 0.07, 1.56, 0.216, 0.279

    def flyer(bm):
        xf = x - 0.0278
        uv_quad(bm, (xf, fy_hero - fh_hero / 2, fz_hero - fw_hero / 2), (xf, fy_hero - fh_hero / 2, fz_hero + fw_hero / 2),
                (xf, fy_hero + fh_hero / 2, fz_hero + fw_hero / 2), (xf, fy_hero + fh_hero / 2, fz_hero - fw_hero / 2))

    fl = pc.bm_obj("plant_entrance_flyer", flyer, [m["paper"]], parent=root, smooth_angle=None)
    pc.tint(fl, C["white"])

    # Realistic lathe-turned red plastic pushpins with brass pin collars on every notice AND the hero ALL-HANDS flyer.
    def pushpin(bm, px, py, pz):
        # Brass needle shank & thin collar against paper (mat 1), glossy red flanged pushpin head (mat 0).
        gw.bm_lathe(bm, (px + 0.002, py, pz), (-1, 0, 0), [
            (0.0, 0.0), (0.0009, 0.0), (0.0009, 0.0032), (0.0032, 0.0034), (0.0032, 0.0044), (0.0, 0.0044),
        ], mat=1, segs=12)
        gw.bm_lathe(bm, (px - 0.0022, py, pz), (-1, 0, 0), [
            (0.0, 0.0), (0.0056, 0.0), (0.0058, 0.0014), (0.0031, 0.0032), (0.0028, 0.0068),
            (0.0052, 0.0086), (0.0054, 0.0108), (0.0036, 0.0124), (0.0, 0.0128),
        ], mat=0, segs=14)

    def pins(bm):
        for (dz, y, w, h, _nm, _ci, _ri, tilt) in notices:
            ang = math.radians(tilt)
            dy_p = h / 2 - 0.014
            pushpin(bm, x - 0.0258, y + dy_p * math.cos(ang), zc + dz - dy_p * math.sin(ang))
        # Hero ALL-HANDS MEETING flyer pushpin at top-center matching adjacent flyers.
        pushpin(bm, x - 0.0278, fy_hero + fh_hero / 2 - 0.015, fz_hero)

    pc.bm_obj("plant_entrance_pins", pins, [m["pin_red"], m["brass"]], parent=root, smooth_angle=40)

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


def trash_can_with_liner(bm, cx, cz):
    """32-gallon utility trash can (mat 0) with rolled rim lip, handles, ribs, and draped dark charcoal liner bag (mat 1)."""
    # Molded commercial utility bin with thick rolled rim lip and inner cavity.
    gw.bm_lathe(bm, (cx, 0.0, cz), (0, 1, 0), [
        (0.0, 0.0), (0.228, 0.0), (0.236, 0.014), (0.242, 0.040), (0.264, 0.720),
        (0.270, 0.734), (0.270, 0.752), (0.282, 0.764), (0.288, 0.776), (0.285, 0.788),
        (0.273, 0.793), (0.261, 0.788), (0.256, 0.765), (0.232, 0.045), (0.0, 0.045),
    ], mat=0, segs=36, uv_scale=1.5)
    # Two molded grip handles tucked cleanly below the draped trash liner skirt (no poke-through).
    for sgn in (-1.0, 1.0):
        gw.bm_box(bm, (cx + sgn * 0.270, 0.585, cz), (0.026, 0.022, 0.110), mat=0, bevel=0.005, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (cx + sgn * 0.278, 0.566, cz), (0.016, 0.032, 0.110), mat=0, bevel=0.004, segs=1, uv_scale=1.0)
    # Subtle vertical reinforcement ribs around the lower skirt of the bin.
    for k in range(8):
        a = k * math.pi / 4.0 + 0.2
        rx0, rz0 = cx + 0.242 * math.cos(a), cz + 0.242 * math.sin(a)
        rx1, rz1 = cx + 0.255 * math.cos(a), cz + 0.255 * math.sin(a)
        gw.bm_cyl(bm, (rx0, 0.04, rz0), (rx1, 0.36, rz1), 0.0055, mat=0, segs=6)

    # Draped dark charcoal polyethylene trash liner bag (mat 1) lining the open top, folded over the rolled rim,
    # and hanging organically down the outside with crinkled waves and a slight side cinch.
    uv = bm.loops.layers.uv.verify()
    n_seg = 48
    # Profile steps: (y_base, r_base, fold_amp, is_skirt_t)
    # First 4 rings descend into the shadowed bin interior; middle 3 wrap over the rim; last 6 drape down outside.
    bag_steps = [
        (0.320, 0.195, 0.018, -1.0),
        (0.540, 0.228, 0.014, -1.0),
        (0.735, 0.248, 0.007, -1.0),
        (0.786, 0.257, 0.003, 0.0),
        (0.799, 0.274, 0.0025, 0.0),
        (0.794, 0.292, 0.003, 0.0),
        (0.774, 0.296, 0.0045, 0.10),
        (0.746, 0.292, 0.0065, 0.28),
        (0.714, 0.287, 0.0085, 0.50),
        (0.680, 0.283, 0.0105, 0.72),
        (0.646, 0.280, 0.0120, 0.90),
        (0.622, 0.278, 0.0125, 1.00),
    ]
    rings = []
    v_acc = [0.0]
    for (y0, r0, _, _), (y1, r1, _, _) in zip(bag_steps[:-1], bag_steps[1:]):
        v_acc.append(v_acc[-1] + math.hypot(y1 - y0, r1 - r0))
    for si, (yb, rb, famp, sk_t) in enumerate(bag_steps):
        ring = []
        for k in range(n_seg):
            a = 2.0 * math.pi * k / n_seg
            # Organic uneven overhang length around the perimeter plus a subtle gathered tuck on one side.
            hem_wave = (0.032 * math.sin(2.0 * a + 0.8) + 0.020 * math.cos(3.0 * a - 0.5)
                        + 0.014 * math.sin(5.0 * a + 1.1) - 0.026 * math.exp(-(((a - 2.4) % (2 * math.pi)) - 0.0) ** 2 / 0.22))
            if sk_t > 0.0:
                # Extra pinch toward the camera-facing side (+z/-x) for a realistic hand-tucked liner look.
                cinch = math.exp(-((math.sin((a - 2.35) * 0.5)) ** 2) / 0.06)
                y = yb - sk_t * (hem_wave - 0.038 * cinch)
                crinkle = famp * (0.55 * math.sin(7.0 * a + 0.4 + si * 0.15) + 0.45 * math.cos(11.0 * a - 0.9))
                # Ensure radial clearance outside the tapered bin wall (~0.264..0.288)
                min_r = 0.272 if y < 0.74 else 0.292
                r = max(min_r, rb + crinkle + 0.005 * sk_t * cinch)
            elif sk_t < 0.0:
                y = yb
                crinkle = famp * (0.6 * math.sin(6.0 * a + si * 0.5) + 0.4 * math.cos(9.0 * a - si * 0.3))
                r = rb + crinkle
            else:
                y = yb + 0.002 * math.sin(7.0 * a + 0.4)
                r = rb + famp * math.sin(7.0 * a + 0.4)
            ring.append(bm.verts.new(gw.g2b(cx + r * math.cos(a), y, cz + r * math.sin(a))))
        rings.append(ring)
    # Close deep inside bottom of liner so looking straight into the bin is solid dark polyethylene.
    ctr_bot = bm.verts.new(gw.g2b(cx, 0.29, cz))
    for k in range(n_seg):
        k1 = (k + 1) % n_seg
        f = bm.faces.new((ctr_bot, rings[0][k], rings[0][k1]))
        f.material_index = 1
        f.smooth = True
        for lp in f.loops:
            lp[uv].uv = (0.5, 0.5)
        gw.keep_winding(bm, [f])
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        v0, v1 = v_acc[ri] * 2.8, v_acc[ri + 1] * 2.8
        for k in range(n_seg):
            k1 = (k + 1) % n_seg
            f = bm.faces.new((r0[k], r0[k1], r1[k1], r1[k]))
            f.material_index = 1
            f.smooth = True
            u0, u1 = (k / n_seg) * 2.6, ((k + 1) / n_seg) * 2.6
            for lp, (uu, vv) in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv].uv = (uu, vv)
            gw.keep_winding(bm, [f])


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

    # Detailed 10 lb ABC fire extinguisher on its wall bracket, east wall, with the red sign above.
    ez = -3.7
    ex_x, ex_y0, ex_r = HALL[1] - 0.095, 0.92, 0.074

    def ext_body(bm):
        gw.bm_lathe(bm, (ex_x, ex_y0, ez), (0, 1, 0), [
            (0.0, 0.0), (0.068, 0.0), (0.075, 0.008), (0.075, 0.022), (0.074, 0.030),
            (0.074, 0.385), (0.071, 0.410), (0.058, 0.438), (0.038, 0.458), (0.024, 0.466), (0.0, 0.466),
        ], mat=0, segs=32)

    pc.bm_obj("plant_entrance_extinguisher", ext_body, [m["ext_red"]], parent=root, smooth_angle=40)

    def ext_head_and_hose(bm):
        # mat 0: brass, mat 1: matte black rubber/hose/horn, mat 2: steel (tinted dark/chrome)
        # Brass neck collar, hexagonal valve body, and hose outlet fitting
        gw.bm_lathe(bm, (ex_x, ex_y0 + 0.465, ez), (0, 1, 0), [
            (0.0, 0.0), (0.025, 0.0), (0.025, 0.022), (0.019, 0.026), (0.019, 0.060), (0.014, 0.066), (0.0, 0.066),
        ], mat=0, segs=18)
        gw.bm_box(bm, (ex_x, ex_y0 + 0.506, ez), (0.044, 0.042, 0.046), mat=0, bevel=0.004, segs=1, uv_scale=1.0)
        # Lower carry handle & raised upper squeeze lever extending toward the wall/corridor (-z)
        gw.bm_box(bm, (ex_x + 0.004, ex_y0 + 0.514, ez + 0.056), (0.022, 0.009, 0.110), mat=0, bevel=0.002, segs=1,
                  rot=Matrix.Rotation(math.radians(-6), 3, "X"), uv_scale=1.0)
        gw.bm_box(bm, (ex_x + 0.004, ex_y0 + 0.544, ez + 0.052), (0.020, 0.008, 0.108), mat=0, bevel=0.002, segs=1,
                  rot=Matrix.Rotation(math.radians(16), 3, "X"), uv_scale=1.0)
        # Safety pull pin + circular finger ring (mat 2 bright steel, visible on +z/-x side)
        gw.bm_cyl(bm, (ex_x - 0.022, ex_y0 + 0.526, ez + 0.014), (ex_x + 0.022, ex_y0 + 0.526, ez + 0.014), 0.0022, mat=2, segs=8)
        pin_ring = [(ex_x - 0.026, ex_y0 + 0.526 + 0.015 * math.sin(2 * math.pi * i / 14),
                     ez + 0.028 + 0.015 * math.cos(2 * math.pi * i / 14)) for i in range(15)]
        gw.bm_tube(bm, pin_ring, 0.0020, mat=2, segs=6)
        # Round brass pressure gauge bezel aimed toward the vestibule entry camera (-x, +z)
        g_dir = Vector((-0.72, 0.0, 0.69)).normalized()
        gp0 = (ex_x + g_dir.x * 0.020, ex_y0 + 0.508, ez + g_dir.z * 0.020)
        gp1 = (ex_x + g_dir.x * 0.036, ex_y0 + 0.508, ez + g_dir.z * 0.036)
        gw.bm_cyl(bm, gp0, gp1, 0.0175, mat=0, segs=22)
        # Flexible black rubber discharge hose looping cleanly down the corridor-facing (-x, -z) silhouette
        hose_ctrl = [
            (ex_x - 0.010, ex_y0 + 0.496, ez - 0.020),
            (ex_x - 0.028, ex_y0 + 0.492, ez - 0.056),
            (ex_x - 0.044, ex_y0 + 0.460, ez - 0.088),
            (ex_x - 0.052, ex_y0 + 0.395, ez - 0.098),
            (ex_x - 0.054, ex_y0 + 0.310, ez - 0.096),
            (ex_x - 0.050, ex_y0 + 0.220, ez - 0.090),
            (ex_x - 0.046, ex_y0 + 0.155, ez - 0.084),
        ]
        # Brass ferrule at hose valve connection + smooth black rubber hose
        gw.bm_cyl(bm, (ex_x - 0.006, ex_y0 + 0.498, ez - 0.012), (ex_x - 0.018, ex_y0 + 0.495, ez - 0.038), 0.010, mat=0, segs=12)
        gw.bm_tube(bm, hose_ctrl, 0.0085, mat=1, segs=12)
        # Flared conical discharge horn nozzle at the bottom of the hose (recessed dark bore)
        hx, hz = ex_x - 0.046, ez - 0.084
        gw.bm_lathe(bm, (hx, ex_y0 + 0.155, hz), (0, -1, 0), [
            (0.0, 0.0), (0.010, 0.0), (0.011, 0.018), (0.013, 0.042), (0.024, 0.115),
            (0.026, 0.122), (0.022, 0.122), (0.011, 0.045), (0.0, 0.045),
        ], mat=1, segs=18)
        # Lower retaining strap clip placed cleanly BELOW the white ABC label
        clip_pts = [(ex_x + (ex_r + 0.003) * math.cos(2 * math.pi * i / 32), ex_y0 + 0.088,
                     ez + (ex_r + 0.003) * math.sin(2 * math.pi * i / 32)) for i in range(33)]
        gw.bm_tube(bm, clip_pts, 0.0035, mat=1, segs=6)
        gw.bm_box(bm, (ex_x - 0.042, ex_y0 + 0.088, ez - 0.078), (0.024, 0.020, 0.024), mat=1, uv_scale=1.0)
        # Wall mounting bracket backplate + upper cradle strap cleanly ABOVE the white ABC label
        gw.bm_box(bm, (HALL[1] - 0.006, ex_y0 + 0.34, ez), (0.012, 0.28, 0.064), mat=1, uv_scale=1.0)
        gw.bm_box(bm, (ex_x + ex_r + 0.006, ex_y0 + 0.345, ez), (0.022, 0.030, 0.036), mat=1, uv_scale=1.0)
        band_pts = [(ex_x + (ex_r + 0.003) * math.cos(2 * math.pi * i / 32), ex_y0 + 0.345,
                     ez + (ex_r + 0.003) * math.sin(2 * math.pi * i / 32)) for i in range(33)]
        gw.bm_tube(bm, band_pts, 0.004, mat=1, segs=6)

    eh = pc.bm_obj("plant_entrance_extinguisher_head", ext_head_and_hose, [m["brass"], m["rubber_black"], m["steel"]], parent=root, smooth_angle=40)
    pc.tint(eh, C["stainless"])

    # Crisp white ABC instructional label wrapped onto cylinder + tiny pressure gauge dial face (extinguisher_label.webp).
    def ext_label_mesh(bm):
        uv = bm.loops.layers.uv.verify()
        lr, ly0, ly1, n_seg = ex_r + 0.0010, ex_y0 + 0.112, ex_y0 + 0.324, 20
        th_center = 0.72 * math.pi  # ~130 deg: faces directly toward the vestibule entry camera (-x, +z)
        half_span = 1.08
        cols = []
        for i in range(n_seg + 1):
            t = i / n_seg
            th = th_center + half_span - 2.0 * half_span * t
            cols.append((t, bm.verts.new(gw.g2b(ex_x + lr * math.cos(th), ly0, ez + lr * math.sin(th))),
                         bm.verts.new(gw.g2b(ex_x + lr * math.cos(th), ly1, ez + lr * math.sin(th)))))
        # Leave 10 px margin above the bottom-left gauge cell so bilinear filtering never bleeds the gauge rim.
        v_lo, v_hi = 138.0 / 768.0, 0.996
        for (t0, b0, t0v), (t1, b1, t1v) in zip(cols, cols[1:]):
            f = bm.faces.new((b0, b1, t1v, t0v))
            f.smooth = True
            for lp, uvp in zip(f.loops, ((t0, v_lo), (t1, v_lo), (t1, v_hi), (t0, v_hi))):
                lp[uv].uv = uvp
            gw.keep_winding(bm, [f])
        # Tiny round pressure gauge dial seated inside the brass gauge bezel
        g_dir = Vector((-0.72, 0.0, 0.69)).normalized()
        g_right = Vector((g_dir.z, 0.0, -g_dir.x)).normalized()  # viewer right when facing -g_dir
        gc_p = Vector((ex_x + g_dir.x * 0.0366, ex_y0 + 0.508, ez + g_dir.z * 0.0366))
        g_rad = 0.0148
        ctr = bm.verts.new(gw.g2b(*gc_p))
        ring = []
        for i in range(20):
            th = 2.0 * math.pi * i / 20
            pt = gc_p + g_right * (g_rad * math.cos(th)) + Vector((0.0, g_rad * math.sin(th), 0.0))
            ring.append((th, bm.verts.new(gw.g2b(*pt))))
        for (th0, v0), (th1, v1) in zip(ring, ring[1:] + ring[:1]):
            f = bm.faces.new((ctr, v0, v1))
            for lp, (du, dv) in zip(f.loops, ((0.0, 0.0), (math.cos(th0), math.sin(th0)), (math.cos(th1), math.sin(th1)))):
                lp[uv].uv = (0.125 + 0.109 * du, 64.0 / 768.0 + 0.0729 * dv)
            gw.keep_winding(bm, [f])

    pc.bm_obj("plant_entrance_extinguisher_label", ext_label_mesh, [m["ext_label"]], parent=root, smooth_angle=None)
    sign_plate(m, "plant_entrance_extinguisher_sign", (HALL[1] - 0.003, 1.95, ez), (-1, 0), 0.22, 0.3, C["red"], ["FIRE", "EXTINGUISHER"], C["white"], root,
               sizes=[0.04, 0.026])

    # A 32 gal commercial utility trash can with rolled rim lip, handles, and draped dark charcoal liner bag.
    pc.bm_obj("plant_entrance_trash_can", lambda bm: trash_can_with_liner(bm, 1.55, -3.75),
              [m["trash_bin"], m["liner_bag"]], parent=root, smooth_angle=45)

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


def locker_work_shirt(bm, x, zw, y_top):
    """Roger's hanging cotton-twill button-up work shirt inside locker 1147: natural flat-hanging cloth drape,
    open V-neck with folded pointed shirt collar flaps, center button placket with buttons, and two stitched
    mitered chest pockets with buttoned flaps. mat 0: work_twill, mat 1: shirt_button."""
    uv = bm.loops.layers.uv.verify()
    uv_s = 5.5
    n_ring = 36

    def torso_pt(a, d, hw, zf, zb, fold_amp):
        ca, sa = math.cos(a), math.sin(a)
        front_w = max(0.0, sa)
        back_w = max(0.0, -sa)
        # Soft vertical gravity pleats across front and lower body; back rests flatter against the locker wall.
        pleat = fold_amp * (
            0.55 * math.sin(4.0 * a + 0.5) + 0.30 * math.cos(6.0 * a - 0.8) + 0.15 * math.sin(9.0 * a + 0.2)
        ) * (0.20 + 0.80 * front_w)
        # Flatter, realistic hanging-shirt cross-section (wide X, slim Z) rather than a round bottle.
        xx = x + ca * (hw + pleat * 0.35)
        z_mid = zw + 0.5 * (zf + zb)
        z_half = 0.5 * (zf - zb)
        # Front curves softly across chest; back stays flat against the steel back wall.
        shape_z = sa * z_half * (1.0 - 0.22 * ca * ca) if sa >= 0 else sa * z_half * 0.65
        zz = max(z_mid + shape_z + pleat * (0.85 * front_w - 0.18 * back_w), zw + 0.008)
        # Open V-neck scoop at the front top (d < 0.10) so it reads as an open-collar shirt, not a capped bottle.
        v_dip = 0.0
        if d < 0.095 and front_w > 0.35:
            neck_w = math.exp(-((ca / 0.32) ** 2))
            v_dip = 0.062 * neck_w * max(0.0, 1.0 - d / 0.095)
        return (xx, y_top - d - v_dip, zz)

    # Profile from neckband down to lower shirt hem (natural hanger-shoulder slope inside 0.27 m locker).
    prof = [
        # (d, hw, zf, zb, fold_amp)
        (0.000, 0.044, 0.048, 0.016, 0.000),   # top neckband resting on locker peg
        (0.022, 0.080, 0.064, 0.015, 0.001),   # upper shoulder yoke
        (0.056, 0.112, 0.075, 0.014, 0.0025),  # crisp hanger shoulders
        (0.118, 0.114, 0.082, 0.013, 0.0045),  # upper chest
        (0.210, 0.112, 0.084, 0.013, 0.0065),  # chest / pocket level
        (0.320, 0.108, 0.080, 0.013, 0.0090),  # mid torso
        (0.435, 0.108, 0.078, 0.014, 0.0110),  # lower waist
        (0.555, 0.112, 0.076, 0.014, 0.0125),  # hip / shirttail drape
        (0.625, 0.114, 0.074, 0.015, 0.0130),  # bottom shirttail hem
        (0.605, 0.102, 0.060, 0.022, 0.0050),  # tucked-in inner hem lip
    ]
    rings = []
    for (d, hw, zf, zb, fold_amp) in prof:
        ring = []
        for k in range(n_ring):
            a = 2.0 * math.pi * k / n_ring
            ring.append(bm.verts.new(gw.g2b(*torso_pt(a, d, hw, zf, zb, fold_amp))))
        rings.append(ring)

    def add_uv_loft(rlist, mat_i=0, cap_bot=False, wrap=True):
        n = len(rlist[0])
        segs = n if wrap else n - 1
        for ri, (r0, r1) in enumerate(zip(rlist[:-1], rlist[1:])):
            for k in range(segs):
                k1 = (k + 1) % n
                try:
                    f = bm.faces.new((r0[k], r0[k1], r1[k1], r1[k]))
                    f.material_index = mat_i
                    f.smooth = True
                    for lp in f.loops:
                        co = lp.vert.co
                        lp[uv].uv = ((co.x - x) * uv_s, (co.z - y_top) * uv_s)
                except ValueError:
                    pass
        if cap_bot:
            try:
                f = bm.faces.new(rlist[-1])
                f.material_index = mat_i
            except ValueError:
                pass

    add_uv_loft(rings, mat_i=0, cap_bot=True, wrap=True)
    # Dark recessed inner neck lining descending inside the open V-neck so no hollow gap shows through.
    inner_neck = []
    for (d_n, hw_n, zf_n, zb_n) in ((0.006, 0.039, 0.044, 0.018), (0.095, 0.048, 0.052, 0.016)):
        nr = []
        for k in range(n_ring):
            a = 2.0 * math.pi * k / n_ring
            p = torso_pt(a, d_n, hw_n, zf_n, zb_n, 0.0)
            nr.append(bm.verts.new(gw.g2b(p[0], p[1], max(p[2] - 0.005, zw + 0.010))))
        inner_neck.append(nr)
    add_uv_loft([rings[0], inner_neck[0], inner_neck[1]], mat_i=0, cap_bot=True, wrap=True)

    # Folded two-piece pointed work-shirt collar: thickened left & right folded collar lapels standing cleanly
    # proud over the upper chest to frame the open V-neck unmistakably.
    for sgn in (-1.0, 1.0):
        # Sweep from back center (ang = -pi/2) around side of neck to pointed front lapel tip (ang = pi/2 - sgn * 0.26)
        c_steps = 10
        outer_top, outer_bot, inner_top, inner_bot = [], [], [], []
        for k in range(c_steps + 1):
            t = k / c_steps  # 0 = back center, 1 = front pointed collar tip
            ang = -0.5 * math.pi + sgn * t * (0.88 * math.pi)
            ca, sa = math.cos(ang), math.sin(ang)
            front_w = max(0.0, sa)
            # Collar widens into distinct pointed front lapels folding forward & down over the upper chest.
            col_drop = 0.038 + 0.056 * (t ** 1.6)
            y_fold = y_top - 0.002 - 0.020 * (t ** 1.7)
            rx_t = 0.048 + 0.010 * front_w
            rx_b = 0.070 + 0.028 * math.sin(t * math.pi * 0.72)
            z_t = zw + 0.032 + 0.028 * sa
            z_b = zw + 0.038 + 0.052 * sa + 0.018 * (t ** 1.8)
            tip_x = x + ca * rx_b * (1.0 - 0.22 * (t ** 4))
            outer_top.append(bm.verts.new(gw.g2b(x + ca * rx_t, y_fold, max(z_t + 0.004, zw + 0.016))))
            outer_bot.append(bm.verts.new(gw.g2b(tip_x, y_fold - col_drop, max(z_b + 0.006, zw + 0.015))))
            inner_top.append(bm.verts.new(gw.g2b(x + ca * (rx_t - 0.004), y_fold - 0.002, max(z_t - 0.002, zw + 0.014))))
            inner_bot.append(bm.verts.new(gw.g2b(tip_x - sgn * 0.003, y_fold - col_drop + 0.002, max(z_b - 0.003, zw + 0.013))))
        for k in range(c_steps):
            quads = [
                (outer_top[k], outer_top[k + 1], outer_bot[k + 1], outer_bot[k]) if sgn > 0 else (outer_top[k + 1], outer_top[k], outer_bot[k], outer_bot[k + 1]),
                (inner_top[k + 1], inner_top[k], inner_bot[k], inner_bot[k + 1]) if sgn > 0 else (inner_top[k], inner_top[k + 1], inner_bot[k + 1], inner_bot[k]),
                (inner_top[k], inner_top[k + 1], outer_top[k + 1], outer_top[k]) if sgn > 0 else (inner_top[k + 1], inner_top[k], outer_top[k], outer_top[k + 1]),
                (outer_bot[k], outer_bot[k + 1], inner_bot[k + 1], inner_bot[k]) if sgn > 0 else (outer_bot[k + 1], outer_bot[k], inner_bot[k], inner_bot[k + 1]),
            ]
            for qv in quads:
                try:
                    f = bm.faces.new(qv)
                    f.material_index = 0
                    f.smooth = True
                    for lp in f.loops:
                        co = lp.vert.co
                        lp[uv].uv = ((co.x - x) * uv_s, (co.z - y_top) * uv_s)
                except ValueError:
                    pass
        # Cap the pointed front collar tip edge
        try:
            f = bm.faces.new((outer_top[-1], inner_top[-1], inner_bot[-1], outer_bot[-1]))
            f.material_index = 0
        except ValueError:
            pass

    # Softly draped sleeves compressed naturally inside the narrow locker walls (clear of x +/- 0.136).
    n_sl = 14
    sl_prof = [
        # (x_off, d, z_c, rx, rz, fold)
        (0.086, 0.075, 0.044, 0.020, 0.024, 0.000),
        (0.106, 0.118, 0.046, 0.023, 0.032, 0.002),
        (0.112, 0.210, 0.048, 0.021, 0.033, 0.004),
        (0.110, 0.330, 0.051, 0.020, 0.031, 0.005),
        (0.105, 0.455, 0.052, 0.019, 0.029, 0.004),
        (0.098, 0.545, 0.052, 0.018, 0.026, 0.003),
        (0.098, 0.525, 0.052, 0.012, 0.018, 0.001),
    ]
    for sgn in (-1.0, 1.0):
        s_rings = []
        for (xo, do, zc_s, rx_s, rz_s, famp) in sl_prof:
            sr = []
            for k in range(n_sl):
                a = 2.0 * math.pi * k / n_sl
                ca, sa = math.cos(a), math.sin(a)
                pl = famp * math.sin(3.0 * a + sgn * 0.7)
                sx = x + sgn * xo + ca * (rx_s + pl * 0.4)
                sz = max(zw + zc_s + sa * (rz_s + pl * 0.6), zw + 0.010)
                sr.append(bm.verts.new(gw.g2b(sx, y_top - do, sz)))
            s_rings.append(sr)
        add_uv_loft(s_rings, mat_i=0, cap_bot=True, wrap=True)

    # Front center folded button placket (2.4 cm wide) conforming snugly to the front torso drape.
    def front_z_at(lx, d):
        """Interpolate approximate front torso surface Z at offset lx and drop d."""
        # Find nearest profile bracket
        for (d0, hw0, zf0, zb0, fa0), (d1, hw1, zf1, zb1, fa1) in zip(prof[:-2], prof[1:-1]):
            if d0 <= d <= d1:
                u = (d - d0) / max(d1 - d0, 1e-6)
                hw = hw0 + u * (hw1 - hw0)
                zf = zf0 + u * (zf1 - zf0)
                zb = zb0 + u * (zb1 - zb0)
                fa = fa0 + u * (fa1 - fa0)
                ca = max(-0.95, min(0.95, lx / max(hw, 0.03)))
                sa = math.sqrt(max(0.0, 1.0 - ca * ca))
                a = math.atan2(sa, ca)
                return torso_pt(a, d, hw, zf, zb, fa)[2]
        return zw + 0.080

    pl_ds = [0.088, 0.140, 0.215, 0.300, 0.390, 0.480, 0.570, 0.618]
    pl_w = 0.0125
    pl_out_l, pl_out_r, pl_in_l, pl_in_r = [], [], [], []
    for d in pl_ds:
        zl = front_z_at(-pl_w, d)
        zr = front_z_at(pl_w, d)
        pl_out_l.append(bm.verts.new(gw.g2b(x - pl_w, y_top - d, zl + 0.0032)))
        pl_out_r.append(bm.verts.new(gw.g2b(x + pl_w, y_top - d, zr + 0.0032)))
        pl_in_l.append(bm.verts.new(gw.g2b(x - pl_w - 0.001, y_top - d, zl - 0.0005)))
        pl_in_r.append(bm.verts.new(gw.g2b(x + pl_w + 0.001, y_top - d, zr - 0.0005)))
    for k in range(len(pl_ds) - 1):
        for qv in (
            (pl_out_l[k], pl_out_l[k + 1], pl_out_r[k + 1], pl_out_r[k]),
            (pl_in_l[k], pl_in_l[k + 1], pl_out_l[k + 1], pl_out_l[k]),
            (pl_out_r[k], pl_out_r[k + 1], pl_in_r[k + 1], pl_in_r[k]),
        ):
            try:
                f = bm.faces.new(qv)
                f.material_index = 0
                f.smooth = False
                for lp in f.loops:
                    co = lp.vert.co
                    lp[uv].uv = ((co.x - x) * uv_s, (co.z - y_top) * uv_s)
            except ValueError:
                pass

    # Five round shirt buttons stitched down the center placket (mat 1).
    for d_btn in (0.125, 0.220, 0.315, 0.410, 0.505):
        zb_p = front_z_at(0.0, d_btn) + 0.0034
        gw.bm_cyl(bm, (x, y_top - d_btn, zb_p), (x, y_top - d_btn, zb_p + 0.0024), 0.0054, mat=1, segs=12)

    # Two tailored contoured chest work-shirt pockets with mitered bottom corners, pointed flaps, and flap buttons.
    for sgn in (-1.0, 1.0):
        pcx = sgn * 0.056
        pw_h = 0.032
        d_top, d_mid, d_bot = 0.196, 0.268, 0.284
        # Thin contoured pocket patch (3 mm proud, following the exact front chest surface)
        p_ring_in, p_ring_out = [], []
        poly_2d = [
            (pcx - pw_h, d_top), (pcx + pw_h, d_top),
            (pcx + pw_h, d_mid), (pcx + pw_h * 0.68, d_bot),
            (pcx - pw_h * 0.68, d_bot), (pcx - pw_h, d_mid),
        ]
        for (lx, ld) in poly_2d:
            zf_p = front_z_at(lx, ld)
            p_ring_in.append(bm.verts.new(gw.g2b(x + lx, y_top - ld, zf_p - 0.0005)))
            p_ring_out.append(bm.verts.new(gw.g2b(x + lx, y_top - ld, zf_p + 0.0032)))
        try:
            f = bm.faces.new(list(reversed(p_ring_out)))
            f.material_index = 0
            for lp in f.loops:
                co = lp.vert.co
                lp[uv].uv = ((co.x - x) * uv_s, (co.z - y_top) * uv_s)
        except ValueError:
            pass
        n_p = len(poly_2d)
        for k in range(n_p):
            k1 = (k + 1) % n_p
            try:
                f = bm.faces.new((p_ring_in[k], p_ring_out[k], p_ring_out[k1], p_ring_in[k1]))
                f.material_index = 0
            except ValueError:
                pass
        # Pointed buttoned pocket flap overlapping top of pocket (1.8 mm proud of pocket body)
        flap_2d = [
            (pcx - pw_h - 0.002, d_top - 0.003), (pcx + pw_h + 0.002, d_top - 0.003),
            (pcx + pw_h + 0.002, d_top + 0.020), (pcx, d_top + 0.029),
            (pcx - pw_h - 0.002, d_top + 0.020),
        ]
        f_in, f_out = [], []
        for (lx, ld) in flap_2d:
            zf_p = front_z_at(lx, ld)
            f_in.append(bm.verts.new(gw.g2b(x + lx, y_top - ld, zf_p + 0.0028)))
            f_out.append(bm.verts.new(gw.g2b(x + lx, y_top - ld, zf_p + 0.0052)))
        try:
            f = bm.faces.new(list(reversed(f_out)))
            f.material_index = 0
            for lp in f.loops:
                co = lp.vert.co
                lp[uv].uv = ((co.x - x) * uv_s, (co.z - y_top) * uv_s)
        except ValueError:
            pass
        nf = len(flap_2d)
        for k in range(nf):
            k1 = (k + 1) % nf
            try:
                f = bm.faces.new((f_in[k], f_out[k], f_out[k1], f_in[k1]))
                f.material_index = 0
            except ValueError:
                pass
        # Small pocket-flap button (mat 1)
        zb_fb = front_z_at(pcx, d_top + 0.017) + 0.0054
        gw.bm_cyl(bm, (x + pcx, y_top - (d_top + 0.017), zb_fb), (x + pcx, y_top - (d_top + 0.017), zb_fb + 0.0020), 0.0046, mat=1, segs=10)
        # Subtle stitched pen-slot seam ridge on left chest pocket
        if sgn < 0:
            px_pen = pcx + pw_h * 0.42
            zf_pt = front_z_at(px_pen, d_top + 0.024) + 0.0036
            zf_pb = front_z_at(px_pen, d_bot - 0.003) + 0.0036
            gw.bm_cyl(bm, (x + px_pen, y_top - (d_top + 0.024), zf_pt), (x + px_pen, y_top - (d_bot - 0.003), zf_pb), 0.0009, mat=0, segs=4)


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

    # Inside: classic green hammer-tone thermos, warm 1990s family snapshot taped to the back wall,
    # matte cotton-twill work shirt on the hook, and steel-toe work boots on the floor.
    zmid = rzf - LK_D / 2

    def thermos(bm):
        # mat 0: green hammer-tone enamel, mat 1: brushed stainless steel, mat 2: matte black plastic collar/handle
        tx, ty0, tz = rx + 0.072, SHELF_Y, zmid
        # Brushed stainless bottom foot ring
        gw.bm_lathe(bm, (tx, ty0, tz), (0, 1, 0), [
            (0.0, 0.0), (0.041, 0.0), (0.0445, 0.004), (0.0445, 0.015), (0.0435, 0.017),
        ], mat=1, segs=28, uv_scale=4.0)
        # Green hammer-tone main vacuum flask body with subtle rolled bead grooves and curved shoulder
        gw.bm_lathe(bm, (tx, ty0, tz), (0, 1, 0), [
            (0.0435, 0.016), (0.0450, 0.022), (0.0450, 0.032), (0.0442, 0.035), (0.0442, 0.194),
            (0.0450, 0.198), (0.0450, 0.207), (0.0435, 0.214), (0.0405, 0.226), (0.0365, 0.238), (0.0355, 0.244),
        ], mat=0, segs=28, uv_scale=3.8)
        # Black ribbed plastic threaded collar ring
        gw.bm_lathe(bm, (tx, ty0, tz), (0, 1, 0), [
            (0.0355, 0.242), (0.0382, 0.245), (0.0382, 0.251), (0.0368, 0.253), (0.0382, 0.255),
            (0.0382, 0.262), (0.0360, 0.264),
        ], mat=2, segs=28, uv_scale=3.0)
        # Brushed stainless steel screw-on insulated cup cap
        gw.bm_lathe(bm, (tx, ty0, tz), (0, 1, 0), [
            (0.0360, 0.262), (0.0394, 0.265), (0.0396, 0.270), (0.0390, 0.273), (0.0382, 0.314),
            (0.0358, 0.321), (0.0300, 0.3245), (0.0, 0.3255),
        ], mat=1, segs=28, uv_scale=4.0)
        # Two stainless steel retaining bands clamping the molded side handle to the thermos body
        for yb in (0.068, 0.180):
            gw.bm_lathe(bm, (tx, ty0 + yb, tz), (0, 1, 0), [
                (0.0442, -0.005), (0.0460, -0.004), (0.0460, 0.004), (0.0442, 0.005),
            ], mat=1, segs=28, uv_scale=4.0)
        # Molded black heavy-duty D-handle facing forward-left (+z, -x) so it reads clearly in the open locker
        hang = math.radians(122)  # cos ~ -0.53 (left), sin ~ +0.85 (forward toward aisle)
        hx_u, hz_u = math.cos(hang), math.sin(hang)
        h_pts = [
            (tx + hx_u * 0.043, ty0 + 0.180, tz + hz_u * 0.043),
            (tx + hx_u * 0.064, ty0 + 0.178, tz + hz_u * 0.064),
            (tx + hx_u * 0.074, ty0 + 0.168, tz + hz_u * 0.074),
            (tx + hx_u * 0.076, ty0 + 0.124, tz + hz_u * 0.076),
            (tx + hx_u * 0.074, ty0 + 0.080, tz + hz_u * 0.074),
            (tx + hx_u * 0.064, ty0 + 0.070, tz + hz_u * 0.064),
            (tx + hx_u * 0.043, ty0 + 0.068, tz + hz_u * 0.043),
        ]
        gw.bm_tube(bm, h_pts, 0.0072, mat=2, segs=10)
        # Molded mounting brackets joining the handle arms to the steel bands
        for yb in (0.068, 0.180):
            gw.bm_box(bm, (tx + hx_u * 0.050, ty0 + yb, tz + hz_u * 0.050), (0.016, 0.018, 0.016), mat=2,
                      bevel=0.003, segs=1, rot=Matrix.Rotation(-hang, 3, "Z"), uv_scale=1.0)

    pc.bm_obj("plant_entrance_locker_thermos", thermos, [m["thermos_green"], m["thermos_steel"], m["thermos_black"]], parent=root, smooth_angle=42)

    def locker_photo_with_tape(bm):
        # Landscape 4x6 snapshot of Roger's family on the porch, tilted slightly, held by translucent masking tape corners.
        pcx, pcy, pz = rx - 0.056, SHELF_Y + 0.132, rzf - LK_D + 0.0218
        pw, ph_h = 0.134, 0.100
        ang = math.radians(-2.2)
        ca, sa = math.cos(ang), math.sin(ang)

        def pt(lx, ly, dz=0.0):
            return (pcx + lx * ca - ly * sa, pcy + lx * sa + ly * ca, pz + dz)

        # Photo face (mat 0) with clean 0..1 UVs
        f = uv_quad(bm, pt(-pw * 0.5, -ph_h * 0.5), pt(pw * 0.5, -ph_h * 0.5),
                    pt(pw * 0.5, ph_h * 0.5), pt(-pw * 0.5, ph_h * 0.5))
        f.material_index = 0
        # Translucent diagonal crepe masking-tape strips across all 4 corners (mat 1)
        for (sx, sy, tang) in ((-1, 1, 42), (1, 1, -44), (-1, -1, -46), (1, -1, 40)):
            tcx, tcy = sx * (pw * 0.46), sy * (ph_h * 0.44)
            ta = math.radians(tang)
            cta, sta = math.cos(ta), math.sin(ta)
            tw, th_t = 0.032, 0.011

            def tpt(u, v):
                lx = tcx + u * cta - v * sta
                ly = tcy + u * sta + v * cta
                return pt(lx, ly, dz=0.0011)

            ft = uv_quad(bm, tpt(-tw * 0.5, -th_t * 0.5), tpt(tw * 0.5, -th_t * 0.5),
                         tpt(tw * 0.5, th_t * 0.5), tpt(-tw * 0.5, th_t * 0.5))
            ft.material_index = 1

    pc.bm_obj("plant_entrance_locker_photo", locker_photo_with_tape, [m["locker_photo"], m["masking_tape"]], parent=root, smooth_angle=None)

    sh = pc.bm_obj("plant_entrance_locker_clothes", lambda bm: locker_work_shirt(bm, rx, rzf - LK_D + 0.022, SHELF_Y - 0.062),
                   [m["work_twill"], m["shirt_button"]], parent=root, smooth_angle=55)
    sq = pc.world_verts(sh)
    zw_lkr = rzf - LK_D + 0.022
    y_sh_top = SHELF_Y - 0.062
    # Matte washed slate-blue cotton twill with crisp AO in open V-neck, collar fold, placket edge, and pocket seams.
    twill_base = np.array(pc.hexc("#5a6c80"), dtype=np.float32)
    z_depth = np.clip((sq[:, 2] - zw_lkr) / 0.092, 0.0, 1.0)
    fold_ao = 0.72 + 0.28 * z_depth
    # Open V-neck hollow shadow right between the folded collar lapels + subtle highlight on proud folded lapels
    neck_ao = 1.0 - 0.42 * np.exp(-((sq[:, 0] - rx) / 0.026) ** 2 - ((sq[:, 1] - (y_sh_top - 0.038)) / 0.038) ** 2) * (sq[:, 2] < zw_lkr + 0.084)
    collar_hi = 1.0 + 0.14 * np.exp(-((sq[:, 1] - (y_sh_top - 0.055)) / 0.036) ** 2) * (sq[:, 2] > zw_lkr + 0.086)
    placket_seam = 1.0 - 0.14 * np.exp(-((np.abs(sq[:, 0] - rx) - 0.013) / 0.003) ** 2) * (sq[:, 1] < y_sh_top - 0.09)
    pocket_ao = 1.0 - 0.16 * np.exp(-((sq[:, 1] - (y_sh_top - 0.220)) / 0.014) ** 2) * (np.abs(sq[:, 0] - rx) > 0.024)
    side_ao = 0.84 + 0.16 * (1.0 - np.clip(np.abs(sq[:, 0] - rx) / 0.13, 0.0, 1.0) ** 2)
    pc.tint(sh, twill_base[None, :] * (fold_ao * neck_ao * collar_hi * placket_seam * pocket_ao * side_ao)[:, None])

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

    pc.bm_obj("plant_lkr_trash_can", lambda bm: trash_can_with_liner(bm, 19.45, z0 - 0.4),
              [m["trash_bin"], m["liner_bag"]], parent=root, smooth_angle=45)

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
    pc.bm_obj("plant_lkr_corkboard", lambda bm: gw.bm_box(bm, (x0 + 0.012, 1.45, CORK_Z), (0.024, 0.9, 1.2), uv_scale=2.2), [m["cork"]],
              parent=root, smooth_angle=None)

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


def wear_atlas_image():
    rng = np.random.default_rng(46)
    W, H = WEAR_N
    img = np.zeros((H, W, 3), dtype=np.float32)
    al = np.zeros((H, W), dtype=np.float32)
    gc = glyphs()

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
    # Taped postings: crisp printed memos with header, real text lines and two diagonal strips of tape.
    memo_copy = [
        ("SHIFT MEMO", "#1b1b1b", ["LOCK OUT PRESSES", "BEFORE DIE CHECK.", "SIGN LOG SHEET AT", "START OF SHIFT.", "KEEP AISLES CLEAR", "FOR FORKLIFT RUNS."]),
        ("SAFETY ALERT", "#a8261e", ["EYE & EAR PPE", "REQUIRED ON FLOOR.", "REPORT OIL SPILLS", "TO MAINTENANCE.", "FIRST AID STATION", "WEST CORRIDOR."]),
        ("LOCKER NOTICE", "#1f3d7a", ["CLEAN OUT TOP OF", "LOCKERS BY FRIDAY.", "UNCLAIMED BOOTS", "HELD IN STORAGE.", "SEE SHIFT FOREMAN", "FOR NEW PADLOCK."]),
    ]
    for k, t in enumerate(WEAR_TILES["post"]):
        x0, y0 = t[0] + 36, t[1] + 9
        pw, ph = 184, 238
        sub = img[y0:y0 + ph, x0:x0 + pw]
        sub[:] = _srgb("#ece8dc") * (0.94 + 0.06 * gw.fbm((ph, pw), 30, 70 + k, 2))[..., None]
        al[y0:y0 + ph, x0:x0 + pw] = 1.0
        hdr, hcol, mlines = memo_copy[k]
        sub[16:42, 14:pw - 14] = _srgb(hcol)
        gc.draw(sub, hdr, pw // 2, 35, 16, _srgb("#f4f2eb"), bold=True, align="center", max_w=pw - 34)
        for li, mtxt in enumerate(mlines):
            gc.draw(sub, mtxt, 16, 66 + li * 25, 12, _srgb("#2b2c30"), bold=(li % 2 == 0), max_w=pw - 32)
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
            "skipNodes": ["plant_int_floor", "plant_int_ceiling", "plant_int_ceiling_trim", "plant_int_troffer_lenses", "plant_int_troffer_frames", "plant_entrance_floor_mat", "plant_int_wear",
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
