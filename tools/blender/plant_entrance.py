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


def oak_wood_images(size=512, seed=83):
    """Worn varnished red-oak locker bench plank texture: warm amber grain, subtle cathedral arcs, satin varnish."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    warp = gw.fbm((size, size), 6, seed, 3, periodic=True)
    fine_x = gw.fbm((size, size), 18, seed + 1, 3, periodic=True)
    # Longitudinal wood fibers running along X with gentle cathedral ring undulation.
    rings = np.sin((yy * 18.0 + 1.8 * warp + 0.45 * fine_x) * 2.0 * math.pi) * 0.5 + 0.5
    rings = rings ** 0.75
    fibers = np.repeat(gw.fbm((size, 32), 28, seed + 2, 3, periodic=True), size // 32, axis=1)
    pores = (gw.fbm((size, size), 120, seed + 3, 2, periodic=True) > 0.72).astype(np.float32)
    wear = gw.fbm((size, size), 5, seed + 4, 3, periodic=True)
    # Warm honey-amber varnished oak palette (neutralized slightly so vertex colors add plank-to-plank variation).
    c_light = np.array([0.74, 0.54, 0.32], dtype=np.float32)
    c_dark = np.array([0.46, 0.30, 0.16], dtype=np.float32)
    mix_r = np.clip(0.62 * rings + 0.28 * fibers + 0.10 * wear, 0.0, 1.0)[:, :, None]
    col = c_dark * (1.0 - mix_r) + c_light * mix_r
    col = col * (1.0 - 0.22 * pores[:, :, None]) * (0.90 + 0.14 * wear[:, :, None])
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = np.clip(1.0 - 0.18 * pores - 0.08 * (1.0 - rings), 0.72, 1.0)
    orm[:, :, 1] = np.clip(0.36 + 0.16 * pores + 0.12 * (1.0 - wear) + 0.06 * fibers, 0.28, 0.62)
    orm[:, :, 2] = 0.0
    h = 0.00026 * rings + 0.00014 * fibers - 0.00042 * pores
    nrm = gw.height_to_normal(h, 1.0)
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


PROP_ATLAS_N = (1024, 1024)
PROP_RECTS = {
    "osha_ppe": (0, 0, 512, 384),
    "card_0": (512, 0, 640, 192),
    "card_1": (640, 0, 768, 192),
    "card_2": (768, 0, 896, 192),
    "card_3": (896, 0, 1024, 192),
    "card_4": (512, 192, 640, 384),
    "card_5": (640, 192, 768, 384),
    "card_6": (768, 192, 896, 384),
    "card_7": (896, 192, 1024, 384),
    "break_sched": (0, 384, 512, 768),
    "wet_floor": (512, 384, 768, 768),
    "glasses_lbl": (768, 384, 1024, 480),
    "earplugs_lbl": (768, 480, 1024, 576),
    "sugar_lbl": (768, 576, 896, 672),
    "creamer_lbl": (896, 576, 1024, 672),
    "coffee_lbl": (768, 672, 1024, 768),
    "newspaper": (0, 768, 512, 1024),
    "rack_in": (512, 768, 640, 896),
    "rack_out": (640, 768, 768, 896),
    "fire_pull": (768, 768, 1024, 896),
    "fountain_splash": (512, 896, 1024, 1024),
}


def prop_atlas_image():
    """1024 x 1024 crisp printed industrial signage, timecards, OSHA plaque, dispenser labels, and break-room graphics."""
    W, H = PROP_ATLAS_N
    atlas = np.ones((H, W, 3), dtype=np.float32) * 0.88
    gc = glyphs()
    ink = _srgb("#18191b")
    ink_soft = _srgb("#33363b")
    ink_red = _srgb("#a81f18")
    ink_blue = _srgb("#1b407d")
    ink_green = _srgb("#22583a")
    safety_yel = _srgb("#e6b619")
    paper_w = _srgb("#f0ece0")

    def sub_rect(key):
        x0, y0, x1, y1 = PROP_RECTS[key]
        return atlas[y0:y1, x0:x1], x1 - x0, y1 - y0

    def fill_grain(sub, hex_c, seed, amp=0.045):
        sh, sw = sub.shape[:2]
        n = gw.fbm((sh, sw), 36, seed, 3)
        sub[:] = np.clip(_srgb(hex_c) * (1.0 - amp * 0.5 + amp * n[:, :, None]), 0.0, 1.0)

    def draw_circle(sub, cx, cy, r, col, thick=None):
        sh, sw = sub.shape[:2]
        yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
        d = np.hypot(xx - cx, yy - cy)
        mask = (np.abs(d - r) <= thick * 0.5) if thick is not None else (d <= r)
        sub[mask] = col

    # 1. OSHA Door Plaque: EYE & HEARING PROTECTION REQUIRED BEYOND THIS DOOR
    s, sw, sh = sub_rect("osha_ppe")
    fill_grain(s, "#ece9df", 401, 0.03)
    # Thick outer yellow/black OSHA frame and CAUTION header bar.
    s[8:sh - 8, 8:sw - 8] = ink
    s[16:sh - 16, 16:sw - 16] = paper_w
    s[20:112, 20:sw - 20] = safety_yel
    s[30:102, 74:sw - 74] = ink
    s[35:97, 80:sw - 80] = safety_yel
    gc.draw(s, "CAUTION", sw // 2, 86, 54, ink, bold=True, align="center")
    # Crisp safety-glasses & hearing-protection icons flanking the upper body.
    # Left icon: safety goggles silhouette
    draw_circle(s, 72, 164, 22, ink_blue, thick=6)
    draw_circle(s, 118, 164, 22, ink_blue, thick=6)
    s[154:162, 88:102] = ink_blue
    s[148:156, 46:144] = ink_blue
    # Right icon: ear protection muff silhouette
    draw_circle(s, 418, 164, 28, ink_blue, thick=6)
    s[154:194, 384:402] = ink_blue
    s[154:194, 434:452] = ink_blue
    s[172:200, 404:432] = paper_w
    gc.draw(s, "EYE & HEARING", sw // 2, 166, 32, ink, bold=True, align="center", max_w=228)
    gc.draw(s, "PROTECTION", sw // 2, 202, 32, ink, bold=True, align="center", max_w=228)
    s[218:222, 34:sw - 34] = ink
    gc.draw(s, "REQUIRED BEYOND THIS DOOR", sw // 2, 268, 30, ink_red, bold=True, align="center", max_w=448)
    gc.draw(s, "SAFETY GLASSES & EARPLUGS PROVIDED BELOW", sw // 2, 314, 20, ink, bold=True, align="center", max_w=452)
    gc.draw(s, "OSHA 1910.133 / 1910.95  -  HALVORSEN STAMPING", sw // 2, 352, 15, ink_soft, bold=True, align="center", max_w=448)
    for (rx, ry) in ((26, 26), (sw - 26, 26), (26, sh - 26), (sw - 26, sh - 26)):
        draw_circle(s, rx, ry, 5, _srgb("#5e6166"))

    # 2. Eight distinct Manila Weekly Timecards matching the Shift 1 roster (zero duplicate surnames!)
    card_workers = [
        ("card_0", "114", "DOMBROWSKI", "L-4"),
        ("card_1", "118", "KOWALSKI", "L-4"),
        ("card_2", "122", "PRUITT", "L-3"),
        ("card_3", "127", "HERNANDEZ", "L-2"),
        ("card_4", "131", "PATEL", "L-1"),
        ("card_5", "136", "NOVAK", "L-4"),
        ("card_6", "142", "HENDERSON", "L-3"),
        ("card_7", "148", "GARCIA", "L-2"),
    ]
    for ci, (key, num, name, dept) in enumerate(card_workers):
        s, sw, sh = sub_rect(key)
        fill_grain(s, "#e2ce98", 410 + ci, 0.05)
        s[:, :2] = _srgb("#b8a36f")
        s[:, sw - 2:] = _srgb("#b8a36f")
        s[:3, :] = _srgb("#cbb680")
        # Top printed header band (visible sticking out of steel pocket slots!).
        s[12:15, 8:sw - 8] = ink_green
        gc.draw(s, f"NO. {num}   {dept}", sw // 2, 32, 13, ink_green, bold=True, align="center", max_w=sw - 14)
        gc.draw(s, name, sw // 2, 60, 16, ink, bold=True, align="center", max_w=sw - 10)
        s[72:75, 8:sw - 8] = ink_green
        gc.draw(s, "WEEK END 10/25", sw // 2, 96, 11, ink_green, bold=True, align="center", max_w=sw - 14)
        gc.draw(s, "IN        OUT", sw // 2, 122, 11, ink_blue, bold=True, align="center", max_w=sw - 16)
        s[130:132, 8:sw - 8] = ink_green
        # First two ruled punch rows visible right above the steel pocket lip.
        for di, dch in enumerate(("M", "T")):
            ry = 134 + di * 27
            s[min(ry + 25, sh - 2):min(ry + 27, sh), 8:sw - 8] = _srgb("#6d8c74")
            s[ry:min(ry + 27, sh), 26:28] = _srgb("#6d8c74")
            s[ry:min(ry + 27, sh), sw // 2 + 8:sw // 2 + 10] = _srgb("#6d8c74")
            gc.draw(s, dch, 17, ry + 19, 12, ink_green, bold=True, align="center")
            gc.draw(s, "5:56", 50, ry + 19, 11, ink_blue, bold=True, align="center")
            gc.draw(s, "2:31", 98, ry + 19, 11, ink_blue, bold=True, align="center")

    # 3. Laminated Break Room Schedule Flyer
    s, sw, sh = sub_rect("break_sched")
    fill_grain(s, "#eeebe0", 420, 0.03)
    # Subtle glossy lamination border around outer 12 px.
    s[:10, :] = _srgb("#d6d8db")
    s[sh - 10:, :] = _srgb("#d6d8db")
    s[:, :10] = _srgb("#d6d8db")
    s[:, sw - 10:] = _srgb("#d6d8db")
    s[18:84, 22:sw - 22] = ink_blue
    gc.draw(s, "BREAK ROOM SCHEDULE", sw // 2, 62, 34, _srgb("#f4f2eb"), bold=True, align="center", max_w=444)
    gc.draw(s, "HALVORSEN STAMPING  -  ALL SHIFTS", sw // 2, 116, 20, ink_soft, bold=True, align="center", max_w=444)
    s[128:131, 26:sw - 26] = ink
    sched = [
        ("1ST SHIFT START:", "6:00 AM"),
        ("MORNING BREAK:", "9:00 - 9:15 AM"),
        ("LUNCH PERIOD:", "11:30 - 12:00 PM"),
        ("AFTERNOON BREAK:", "2:00 - 2:15 PM"),
        ("2ND SHIFT LUNCH:", "7:00 - 7:30 PM"),
    ]
    for si, (k_t, v_t) in enumerate(sched):
        ry = 166 + si * 34
        gc.draw(s, k_t, 32, ry, 19, ink, bold=True)
        gc.draw(s, v_t, sw - 32, ry, 19, ink_blue, bold=True, align="right")
        s[ry + 10:ry + 12, 30:sw - 30] = _srgb("#b2b4b8")
    s[312:360, 26:sw - 26] = ink_red
    gc.draw(s, "SHUT OFF COFFEE POT AFTER 2ND BREAK", sw // 2, 344, 20, _srgb("#f6f4ee"), bold=True, align="center", max_w=440)

    # 4. Yellow CAUTION WET FLOOR A-frame cone face
    s, sw, sh = sub_rect("wet_floor")
    fill_grain(s, "#e6b817", 430, 0.04)
    s[10:sh - 10, 10:sw - 10] = ink
    s[16:sh - 16, 16:sw - 16] = safety_yel
    gc.draw(s, "CAUTION", sw // 2, 68, 42, ink, bold=True, align="center", max_w=212)
    # Bold black warning triangle in center
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    tx0, ty0, t_h = sw * 0.5, 96.0, 128.0
    in_tri = (yy >= ty0) & (yy <= ty0 + t_h) & (np.abs(xx - tx0) <= (yy - ty0) * 0.58)
    inner_tri = (yy >= ty0 + 18) & (yy <= ty0 + t_h - 12) & (np.abs(xx - tx0) <= (yy - ty0 - 18) * 0.55)
    s[in_tri] = ink
    s[inner_tri] = safety_yel
    # Simple geometric slipping figure inside triangle
    draw_circle(s, tx0 + 6, ty0 + 48, 9, ink)
    s[int(ty0 + 60):int(ty0 + 88), int(tx0 - 4):int(tx0 + 12)] = ink
    s[int(ty0 + 86):int(ty0 + 96), int(tx0 - 26):int(tx0 + 18)] = ink
    s[int(ty0 + 96):int(ty0 + 106), int(tx0 + 6):int(tx0 + 34)] = ink
    s[int(ty0 + 108):int(ty0 + 114), int(tx0 - 42):int(tx0 + 42)] = ink
    gc.draw(s, "WET FLOOR", sw // 2, 286, 36, ink, bold=True, align="center", max_w=214)
    gc.draw(s, "SLIPPERY WHEN WET", sw // 2, 326, 18, ink, bold=True, align="center", max_w=214)

    # 5. Dispenser & Coffee-station labels
    s, sw, sh = sub_rect("glasses_lbl")
    fill_grain(s, "#f2efe4", 440, 0.025)
    s[:44, :] = ink_blue
    gc.draw(s, "SAFETY GLASSES", sw // 2, 33, 24, _srgb("#f6f4ee"), bold=True, align="center", max_w=240)
    gc.draw(s, "REQUIRED ON PRESS FLOOR", sw // 2, 74, 15, ink, bold=True, align="center", max_w=240)

    s, sw, sh = sub_rect("earplugs_lbl")
    fill_grain(s, "#f2efe4", 441, 0.025)
    s[:44, :] = safety_yel
    gc.draw(s, "EARPLUGS", sw // 2, 34, 28, ink, bold=True, align="center", max_w=236)
    gc.draw(s, "TURN KNOB FOR FOAM PLUGS", sw // 2, 74, 15, ink, bold=True, align="center", max_w=240)

    s, sw, sh = sub_rect("sugar_lbl")
    fill_grain(s, "#f0eee6", 442, 0.03)
    s[8:42, 6:sw - 6] = ink_blue
    gc.draw(s, "SUGAR", sw // 2, 34, 24, _srgb("#f5f4ee"), bold=True, align="center", max_w=110)
    gc.draw(s, "PURE CANE", sw // 2, 68, 14, ink_blue, bold=True, align="center", max_w=112)

    s, sw, sh = sub_rect("creamer_lbl")
    fill_grain(s, "#f3e8c8", 443, 0.03)
    s[8:42, 6:sw - 6] = ink_red
    gc.draw(s, "CREAMER", sw // 2, 33, 20, _srgb("#f8f5ea"), bold=True, align="center", max_w=112)
    gc.draw(s, "NON-DAIRY", sw // 2, 68, 14, ink_red, bold=True, align="center", max_w=112)

    s, sw, sh = sub_rect("coffee_lbl")
    fill_grain(s, "#a8211a", 444, 0.04)
    s[8:14, :] = _srgb("#d8aa38")
    s[sh - 14:sh - 8, :] = _srgb("#d8aa38")
    gc.draw(s, "GREAT LAKES", sw // 2, 42, 24, _srgb("#f2d06b"), bold=True, align="center", max_w=236)
    gc.draw(s, "CLASSIC ROAST COFFEE", sw // 2, 74, 18, _srgb("#f7f4ec"), bold=True, align="center", max_w=236)

    # 6. Folded Newspaper Front Page
    s, sw, sh = sub_rect("newspaper")
    fill_grain(s, "#dcd8cc", 450, 0.05)
    s[14:18, 16:sw - 16] = ink
    gc.draw(s, "MICHIGAN MORNING CHRONICLE", sw // 2, 48, 28, ink, bold=True, align="center", max_w=470)
    s[56:59, 16:sw - 16] = ink
    gc.draw(s, "AUTO SUPPLIERS BRACE FOR Q4 ORDERS", sw // 2, 92, 24, ink, bold=True, align="center", max_w=472)
    # Halftone photo rectangle + 3-column newsprint copy lines.
    s[108:218, 22:234] = _srgb("#595b5e")
    s[114:212, 28:228] = _srgb("#7c8085")
    for ci_col, cx0 in enumerate((250, 376)):
        for row_i in range(11):
            ry = 114 + row_i * 11
            ln_w = 104 if (row_i % 4 != 3) else 72
            s[ry:ry + 4, cx0:cx0 + ln_w] = _srgb("#4a4c50")

    # 7. Timecard Rack IN / OUT Headers & Fire Alarm Faceplate
    for key, txt, bg in (("rack_in", "IN", "#1d4a35"), ("rack_out", "OUT", "#7d221c")):
        s, sw, sh = sub_rect(key)
        fill_grain(s, bg, 460 if txt == "IN" else 461, 0.03)
        s[6:sh - 6, 6:sw - 6] = _srgb("#e9e6dc")
        s[12:sh - 12, 12:sw - 12] = _srgb(bg)
        gc.draw(s, txt, sw // 2, 82, 48, _srgb("#f5f3ea"), bold=True, align="center", max_w=96)

    s, sw, sh = sub_rect("fire_pull")
    fill_grain(s, "#b41d16", 465, 0.03)
    s[6:44, 10:sw - 10] = _srgb("#f4f2ec")
    gc.draw(s, "FIRE ALARM", sw // 2, 34, 26, _srgb("#a81c16"), bold=True, align="center", max_w=228)
    gc.draw(s, "PULL DOWN", sw // 2, 84, 24, _srgb("#f4f2ec"), bold=True, align="center", max_w=228)
    gc.draw(s, "IN CASE OF FIRE", sw // 2, 114, 15, _srgb("#f4f2ec"), bold=True, align="center", max_w=228)

    # 8. Stainless water-spot backing plate for drinking fountain (bright brushed silver matching Elkay basin)
    s, sw, sh = sub_rect("fountain_splash")
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    streak = np.repeat(gw.fbm((sh, 16), 24, 470, 3), sw // 16, axis=1)
    base_g = 0.84 + 0.05 * (streak - 0.5)
    col = np.stack([base_g * 0.99, base_g, base_g * 1.01], -1)
    # Subtle mineral water-spot rings low on the splash plate.
    rng_sp = np.random.default_rng(471)
    for _ in range(24):
        sx = rng_sp.uniform(35, sw - 35)
        sy = rng_sp.uniform(sh * 0.50, sh - 12)
        sr = rng_sp.uniform(4, 13)
        d = np.hypot(xx - sx, yy - sy)
        ring = np.exp(-((d - sr) / 2.2) ** 2) * rng_sp.uniform(0.05, 0.11)
        fill = (d < sr).astype(np.float32) * 0.025
        col = np.clip(col * (1.0 - fill[:, :, None]) + ring[:, :, None] * _srgb("#eceee9"), 0.0, 1.0)
    s[:] = col

    return atlas[::-1].copy()


def allhands_flyer_image():
    """Crisp 512 x 640 printed ALL-HANDS MEETING flyer (Break room) baked onto plant_entrance_flyer (0..1 UVs)."""
    W, H = 512, 640
    n = gw.fbm((H, W), 36, 512, 3)
    # Warm matte office-stock cream paper (never clips to blown-out #FFFFFF under bright break-room troffers).
    img = np.clip(_srgb("#dcd6c6") * (0.95 + 0.05 * n[:, :, None]), 0.0, 1.0)
    gc = glyphs()
    ink = _srgb("#191a1d")
    ink_red = _srgb("#a32018")
    # Crisp printed border rule and bold industrial typography
    img[22:26, 28:W - 28] = ink
    img[H - 26:H - 22, 28:W - 28] = ink
    img[22:H - 22, 28:32] = ink
    img[22:H - 22, W - 32:W - 28] = ink
    gc.draw(img, "ALL-HANDS", W // 2, 118, 56, ink, bold=True, align="center", max_w=424)
    gc.draw(img, "MEETING", W // 2, 180, 56, ink, bold=True, align="center", max_w=424)
    img[204:209, 54:W - 54] = ink_red
    gc.draw(img, "Friday, 9:00 AM", W // 2, 286, 38, ink, bold=True, align="center", max_w=416)
    gc.draw(img, "Break room", W // 2, 348, 40, ink_red, bold=True, align="center", max_w=416)
    img[388:391, 76:W - 76] = _srgb("#55585e")
    gc.draw(img, "Attendance required", W // 2, 476, 30, ink, bold=True, align="center", max_w=410)
    gc.draw(img, "Management", W // 2, 562, 28, _srgb("#35383e"), bold=True, align="center", max_w=410)
    return img[::-1].copy()


def clock_face_image(size=512):
    """Crisp 1990s industrial quartz wall clock dial with bold high-contrast 1-12 numerals and 60 minute ticks."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cx = cy = size * 0.5
    dx, dy = xx - cx, yy - cy
    r = np.hypot(dx, dy) / (size * 0.5)
    # Matte anti-glare warm parchment dial (0.64-0.70 sRGB) so bright overhead troffers never wash out numerals/hands.
    shade = np.clip(0.70 - 0.10 * np.clip((r - 0.74) / 0.26, 0.0, 1.0), 0.56, 0.71)
    img = np.stack([shade * 0.99, shade * 0.96, shade * 0.90], -1).astype(np.float32)
    ink = np.array([0.008, 0.009, 0.012], dtype=np.float32)
    ink_mid = np.array([0.045, 0.048, 0.055], dtype=np.float32)
    # Bold outer minute track ring
    ring_outer = (r > 0.912) & (r < 0.966)
    img[ring_outer] = ink
    # 60 high-contrast minute tick marks (heavy jet-black bars on each 5-minute hour mark)
    for m_idx in range(60):
        ang = m_idx * (2.0 * math.pi / 60.0)
        sx, sy = math.sin(ang), -math.cos(ang)
        is_hr = (m_idx % 5 == 0)
        r0 = (0.798 if is_hr else 0.858) * (size * 0.5)
        r1 = 0.920 * (size * 0.5)
        hw = 6.2 if is_hr else 2.5
        proj = dx * sx + dy * sy
        perp = np.abs(dx * (-sy) + dy * sx)
        mask = (proj >= r0) & (proj <= r1) & (perp <= hw)
        img[mask] = ink if is_hr else ink_mid
    # Extra-bold jet-black 1-12 sans-serif numerals sized and double-struck to read crisply across the Break Room!
    gc = glyphs()
    r_num = 0.665 * (size * 0.5)
    for hr in range(1, 13):
        ang = hr * (2.0 * math.pi / 12.0)
        nx = cx + math.sin(ang) * r_num
        ny = cy - math.cos(ang) * r_num + 26.0
        for ox, oy in ((0.0, 0.0), (1.0, 0.0), (-1.0, 0.0), (0.0, 1.0)):
            gc.draw(img, str(hr), nx + ox, ny + oy, 74, ink, bold=True, align="center", max_w=104)
    gc.draw(img, "QUARTZ", cx, cy - 60, 22, ink_mid, bold=True, align="center", max_w=148)
    return np.clip(img[::-1].copy(), 0.0, 1.0)


def locker_mirror_images(size=512, seed=1149):
    """Crisp reflective silvered-glass locker-room mirror (metalness ~0.98, roughness ~0.025) with subtle lower-edge specks."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    rng = np.random.default_rng(seed)
    grain = gw.fbm((size, size), 12, seed, 2, periodic=True)
    # Delicate dried mineral water-spot specks strictly near the bottom 15% above the porcelain basins.
    spots = np.zeros((size, size), dtype=np.float32)
    for _ in range(22):
        sx = float(rng.uniform(0.08, 0.92))
        sy = float(rng.uniform(0.02, 0.16))
        sr = float(rng.uniform(0.004, 0.011))
        d = np.hypot(xx - sx, yy - sy) / sr
        ring = np.exp(-((d - 0.85) / 0.28) ** 2) * 0.55 + np.exp(-((d / 0.75) ** 2)) * 0.18
        spots = np.maximum(spots, ring * float(rng.uniform(0.35, 0.80)))
    # Crisp optical silvered glass tint: subtle diagonal room/troffer reflection band + cool silver-green glass backing
    # so the mirror reads as bright reflective silvered glass even under low-intensity interior IBL.
    edge = np.minimum(np.minimum(xx, 1.0 - xx), np.minimum(yy, 1.0 - yy))
    bevel_vig = 0.86 + 0.14 * np.clip(edge / 0.035, 0.0, 1.0)
    # Soft reflected ceiling/fluorescent band across upper half + subtle locker-room room tone across lower half.
    ceil_refl = 0.78 + 0.22 * np.clip((yy - 0.42) / 0.48, 0.0, 1.0)
    glint = 0.14 * np.exp(-(((xx - 0.34) * 0.8 + (yy - 0.72) * 0.6) / 0.16) ** 2) + 0.10 * np.exp(-(((xx - 0.74) * 0.8 + (yy - 0.66) * 0.6) / 0.14) ** 2)
    v = np.clip((ceil_refl + glint + 0.012 * (grain - 0.5) - 0.06 * spots) * bevel_vig, 0.45, 0.98)
    col = np.stack([v * 0.86, v * 0.92, v * 0.95], axis=-1).astype(np.float32)
    orm = np.ones((size, size, 3), dtype=np.float32)
    # Optical silvered mirror glass: crisp low roughness 0.035 across clean field, rising gently on lower water specks.
    orm[:, :, 1] = np.clip(0.035 + 0.005 * (grain - 0.5) + 0.16 * spots, 0.030, 0.24)
    # Balanced high-reflectance silvered glass metalness 0.72 so it catches sharp room highlights without crushing dark under 0.15 IBL.
    orm[:, :, 2] = np.clip(0.72 - 0.18 * spots, 0.50, 0.74)
    nrm = gw.height_to_normal(grain * 0.000003 + spots * 0.000025, 1.0)
    return np.clip(col, 0.0, 1.0), orm, nrm


def vending_atlas_image(size=512):
    """512x512 vending machine texture atlas: left half = 12 varied realistic 1990s snack bags/candy bars (3x4 grid);
    right half = vintage 1990s COLD DRINKS backlit soda machine marquee graphic."""
    img = np.ones((size, size, 3), dtype=np.float32) * 0.16
    gc = glyphs()
    half = size // 2
    # Left half: 3 columns x 4 rows of realistic printed snack bags, chips, pretzels, crackers, and candy bars.
    snacks = [
        ("#c89e26", "#8c1e16", "CHIPS", "CLASSIC"),
        ("#94241c", "#d8a828", "BBQ", "CRISP"),
        ("#2c6838", "#e8e4d4", "ONION", "RIDGE"),
        ("#22487a", "#d8b42c", "CORN", "NACHO"),
        ("#5a321e", "#d4a644", "CHOCO", "PEANUT"),
        ("#c86220", "#f0e8d0", "CHEESE", "CRACKERS"),
        ("#8c4420", "#e6d8b4", "PRETZEL", "TWISTS"),
        ("#3c5268", "#d89c2a", "TRAIL", "MIX"),
        ("#7e2838", "#e4d29a", "PEANUT", "ROAST"),
        ("#2c5848", "#dce4d4", "MINT", "PATTY"),
        ("#b04224", "#ece4d0", "NACHO", "TORTILLA"),
        ("#4c3a2c", "#d8b65c", "FUDGE", "BAR"),
    ]
    cw, ch = half // 3, size // 4
    rng_v = np.random.default_rng(77)
    for idx, (bg_h, acc_h, title, sub) in enumerate(snacks):
        c_i, r_i = idx % 3, idx // 3
        x0, y0 = c_i * cw, r_i * ch
        cell = img[y0:y0 + ch, x0:x0 + cw]
        bg = _srgb(bg_h)
        acc = _srgb(acc_h)
        wht = _srgb("#ece8dc")
        dk = _srgb("#18191c")
        yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
        # Foil bag crinkle shading & pillow highlight
        crinkle = 0.88 + 0.14 * np.sin((xx / cw) * math.pi) + 0.05 * np.sin(yy * 0.35 + idx)
        cell[:] = np.clip(bg * crinkle[:, :, None], 0.04, 0.92)
        # Top and bottom crimped silver/dark foil seals
        cell[0:7, :] = np.clip(bg * 0.55 + 0.18, 0, 1)
        cell[ch - 7:ch, :] = np.clip(bg * 0.55 + 0.18, 0, 1)
        # Diagonal or horizontal brand banner stripe
        cell[int(ch * 0.26):int(ch * 0.58), 5:cw - 5] = acc
        cell[int(ch * 0.62):int(ch * 0.78), 8:cw - 8] = wht * 0.92
        gc.draw(cell, title, cw // 2, int(ch * 0.49), 15, wht if bg_h != "#c89e26" else dk, bold=True, align="center", max_w=cw - 14)
        gc.draw(cell, sub, cw // 2, int(ch * 0.75), 11, dk, bold=True, align="center", max_w=cw - 18)
        # Dark outer bag seam margin so adjacent cells never bleed
        cell[:, 0:2] = dk
        cell[:, cw - 2:cw] = dk
        cell[0:2, :] = dk
        cell[ch - 2:ch, :] = dk

    # Right half: vintage 1990s backlit COLD DRINKS soda machine front graphic (rich burgundy/red + cream wave).
    pane = img[:, half:size]
    pw, ph = half, size
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float32)
    u, v = xx / pw, yy / ph
    # Deep crimson/burgundy gradient with subtle retro cream wave band
    r_ch = 0.54 - 0.18 * v + 0.06 * np.exp(-((v - 0.38) / 0.22) ** 2)
    g_ch = 0.08 + 0.04 * (1.0 - v)
    b_ch = 0.07 + 0.03 * (1.0 - v)
    pane[:] = np.stack([r_ch, g_ch, b_ch], -1)
    wave_y = 0.52 + 0.045 * np.sin(u * math.pi * 2.2 - 0.6)
    wave_band = np.abs(v - wave_y) < 0.042
    pane[wave_band] = _srgb("#ece4d2")
    wave_trim = (np.abs(v - (wave_y + 0.046)) < 0.010) | (np.abs(v - (wave_y - 0.046)) < 0.010)
    pane[wave_trim] = _srgb("#d8a436")
    # Recessed icy glass silhouette below wave
    cup = (np.abs(u - 0.50) < (0.14 + 0.04 * (0.86 - v))) & (v > 0.62) & (v < 0.88)
    pane[cup] = _srgb("#2e1612")
    foam = (np.abs(u - 0.50) < 0.17) & (v > 0.60) & (v < 0.65)
    pane[foam] = _srgb("#ebe5d8")
    # Dark outer frame border
    pane[:10, :] = _srgb("#1b1212")
    pane[ph - 10:, :] = _srgb("#1b1212")
    pane[:, :10] = _srgb("#1b1212")
    pane[:, pw - 10:] = _srgb("#1b1212")
    cream = _srgb("#f2ece0")
    gold = _srgb("#e6bd54")
    gc.draw(pane, "ICE COLD", pw // 2, 108, 28, gold, bold=True, align="center", max_w=pw - 36)
    gc.draw(pane, "DRINKS", pw // 2, 174, 52, cream, bold=True, align="center", max_w=pw - 30)
    gc.draw(pane, "REFRESHMENT", pw // 2, 224, 18, cream, bold=True, align="center", max_w=pw - 40)
    gc.draw(pane, "65 CENTS", pw // 2, 482, 20, gold, bold=True, align="center", max_w=pw - 40)
    return np.clip(img[::-1].copy(), 0.0, 1.0)


def wall_art_atlas_image():
    """1536 x 512 atlas (3 panels of 512 x 512):
    0: MICHIGAN OSHA LABOR LAW official break-room poster
    1: HALVORSEN STAMPING 25-YEAR SAFETY AWARD brushed-brass plaque face
    2: HALVORSEN STAMPING CO. QUALITY POLICY framed vestibule plaque"""
    CW, CH = 512, 512
    atlas = np.ones((CH, CW * 3, 3), dtype=np.float32) * 0.90
    gc = glyphs()
    ink = _srgb("#1a1c20")
    ink_soft = _srgb("#383c42")
    navy = _srgb("#16315c")
    red = _srgb("#94201a")
    gold = _srgb("#c69832")
    cream = _srgb("#f0ece0")

    # Panel 0: MICHIGAN OSHA LABOR LAW poster
    p0 = atlas[:, 0:CW]
    g0 = gw.fbm((CH, CW), 36, 401, 3)
    p0[:] = np.clip(_srgb("#eeebe2") * (0.96 + 0.04 * g0[:, :, None]), 0, 1)
    p0[14:98, 16:CW - 16] = navy
    p0[98:106, 16:CW - 16] = gold
    gc.draw(p0, "STATE OF MICHIGAN", CW // 2, 50, 22, gold, bold=True, align="center", max_w=450)
    gc.draw(p0, "MIOSHA LABOR LAW", CW // 2, 86, 34, cream, bold=True, align="center", max_w=460)
    # 3 dense official notice columns
    col_titles = ["SAFETY & HEALTH", "MINIMUM WAGE", "WORKERS COMP"]
    col_lines = [
        ["EMPLOYEES HAVE THE", "RIGHT TO A SAFE", "WORKPLACE FREE OF", "RECOGNIZED HAZARDS.", "REPORT UNSAFE", "CONDITIONS TO YOUR", "SHIFT SUPERVISOR", "OR SAFETY REP.", "PPE REQUIRED ON", "ALL PRESS LINES.", "MIOSHA ACT 154"],
        ["MICHIGAN MINIMUM", "WAGE & OVERTIME", "STANDARDS APPLY", "TO ALL HOURLY", "PLANT PERSONNEL.", "OVERTIME AT 1.5X", "OVER 40 HOURS", "PER WORK WEEK.", "BREAK & MEAL", "PERIODS POSTED", "DEPT OF LABOR"],
        ["INJURED ON THE", "JOB? REPORT ANY", "INJURY AT ONCE", "TO FIRST AID OR", "SUPERVISOR.", "MEDICAL CARE AND", "WAGE BENEFITS", "PROVIDED UNDER", "MICHIGAN ACT 317.", "POST IN COMMON", "EMPLOYEE AREA"],
    ]
    cw3 = (CW - 48) // 3
    for ci in range(3):
        x0 = 24 + ci * cw3
        if ci > 0:
            p0[118:CH - 36, x0 - 4:x0 - 2] = _srgb("#b8b4aa")
        p0[120:148, x0 + 2:x0 + cw3 - 6] = red if ci == 0 else navy
        gc.draw(p0, col_titles[ci], x0 + cw3 // 2 - 2, 140, 13, cream, bold=True, align="center", max_w=cw3 - 14)
        y_t = 172
        for ln in col_lines[ci]:
            gc.draw(p0, ln, x0 + 6, y_t, 11, ink_soft, bold=False, align="left", max_w=cw3 - 16)
            y_t += 26
    p0[CH - 30:CH - 16, 16:CW - 16] = navy
    gc.draw(p0, "OFFICIAL MANDATORY WORKPLACE POSTING  -  DO NOT REMOVE", CW // 2, CH - 18, 11, cream, bold=True, align="center", max_w=465)

    # Panel 1: 25-YEAR SAFETY AWARD brushed-brass plaque face
    p1 = atlas[:, CW:CW * 2]
    yy, xx = np.mgrid[0:CH, 0:CW].astype(np.float32)
    brush = np.repeat(gw.fbm((CH, 16), 24, 411, 3), CW // 16, axis=1)[:, :CW]
    vig = 1.0 - 0.16 * np.hypot((xx - CW * 0.5) / (CW * 0.5), (yy - CH * 0.5) / (CH * 0.5))
    brass = _srgb("#c89e46") * (0.86 + 0.16 * brush[:, :, None]) * np.clip(vig[:, :, None], 0.78, 1.04)
    p1[:] = np.clip(brass, 0.05, 0.95)
    dark_engr = _srgb("#22190c")
    # Ornate double engraved border
    for pad, th in ((18, 5), (30, 2)):
        p1[pad:pad + th, pad:CW - pad] = dark_engr
        p1[CH - pad - th:CH - pad, pad:CW - pad] = dark_engr
        p1[pad:CH - pad, pad:pad + th] = dark_engr
        p1[pad:CH - pad, CW - pad - th:CW - pad] = dark_engr
    # Engraved crest circle emblem at top
    rc = np.hypot(xx - CW * 0.5, yy - 110.0)
    p1[(rc > 40) & (rc < 46)] = dark_engr
    p1[(rc > 32) & (rc < 35)] = dark_engr
    gc.draw(p1, "25", CW // 2, 124, 38, dark_engr, bold=True, align="center")
    gc.draw(p1, "HALVORSEN STAMPING CO.", CW // 2, 198, 28, dark_engr, bold=True, align="center", max_w=420)
    p1[214:218, 86:CW - 86] = dark_engr
    gc.draw(p1, "25-YEAR SAFETY AWARD", CW // 2, 268, 34, dark_engr, bold=True, align="center", max_w=430)
    gc.draw(p1, "PLANT 2  -  MACOMB COUNTY", CW // 2, 314, 21, dark_engr, bold=True, align="center", max_w=410)
    gc.draw(p1, "IN RECOGNITION OF OUTSTANDING", CW // 2, 366, 17, dark_engr, bold=False, align="center", max_w=410)
    gc.draw(p1, "PRESS FLOOR SAFETY RECORD", CW // 2, 396, 17, dark_engr, bold=False, align="center", max_w=410)
    gc.draw(p1, "MICHIGAN INDUSTRIAL SAFETY COUNCIL", CW // 2, 452, 16, dark_engr, bold=True, align="center", max_w=420)

    # Panel 2: HALVORSEN STAMPING - QUALITY POLICY framed vestibule plaque
    p2 = atlas[:, CW * 2:CW * 3]
    g2 = gw.fbm((CH, CW), 30, 421, 3)
    p2[:] = np.clip(_srgb("#f2efe6") * (0.96 + 0.04 * g2[:, :, None]), 0, 1)
    p2[18:106, 20:CW - 20] = navy
    p2[106:114, 20:CW - 20] = red
    # Subtle silver border
    for pad, th in ((12, 3),):
        p2[pad:pad + th, pad:CW - pad] = navy
        p2[CH - pad - th:CH - pad, pad:CW - pad] = navy
        p2[pad:CH - pad, pad:pad + th] = navy
        p2[pad:CH - pad, CW - pad - th:CW - pad] = navy
    gc.draw(p2, "HALVORSEN STAMPING", CW // 2, 58, 30, cream, bold=True, align="center", max_w=440)
    gc.draw(p2, "QUALITY POLICY", CW // 2, 94, 26, gold, bold=True, align="center", max_w=420)
    gc.draw(p2, "OUR COMMITMENT ON EVERY SHIFT:", CW // 2, 158, 20, navy, bold=True, align="center", max_w=430)
    bullets = [
        "1. BUILD EVERY STAMPING TO PRINT",
        "   AND ZERO-DEFECT OEM TOLERANCE.",
        "2. DELIVER ON SCHEDULE TO EVERY",
        "   ASSEMBLY PLANT WE SERVE.",
        "3. MAINTAIN DIE AND PRESS HEALTH",
        "   THROUGH PROACTIVE INSPECTION.",
        "4. PROTECT EVERY TEAM MEMBER WITH",
        "   UNCOMPROMISING FLOOR SAFETY.",
    ]
    yb = 204
    for bi, line in enumerate(bullets):
        is_head = (bi % 2 == 0)
        gc.draw(p2, line, 44, yb, 17 if is_head else 15, ink if is_head else ink_soft, bold=is_head, align="left", max_w=428)
        yb += 28 if is_head else 36
    p2[CH - 58:CH - 56, 68:CW - 68] = ink_soft
    gc.draw(p2, "QS-9000 CERTIFIED  -  PLANT 2 OPERATIONS", CW // 2, CH - 30, 15, red, bold=True, align="center", max_w=430)
    return np.clip(atlas[::-1].copy(), 0.0, 1.0)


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


def locker_plate_images(size=128):
    """Crisp brushed satin-enamel aluminum texture for locker number plates (zero cloudy blotches)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    rng = np.random.default_rng(1146)
    # Ultra-fine horizontal brushed satin grain only (no low-frequency blotchy clouds).
    row_var = rng.normal(0.0, 0.009, size=(size, 1)).astype(np.float32)
    fine = gw.fbm((size, size), 32, 1146, 2, periodic=True) - 0.5
    v = np.clip(0.87 + row_var + 0.014 * fine, 0.82, 0.92)
    col = np.stack([v * 0.985, v * 0.995, v * 1.005], axis=-1).astype(np.float32)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = 0.98
    orm[:, :, 1] = np.clip(0.36 + 0.02 * fine, 0.32, 0.40)
    orm[:, :, 2] = 0.26
    h = np.broadcast_to(row_var, (size, size)) * 0.00018 + fine * 0.00005
    nrm = gw.height_to_normal(h, 1.0)
    return col, orm, nrm


def satin_steel_images(size=256):
    """Calm brushed satin industrial steel (prevents high-frequency salt-and-pepper specular noise on dark press bars/rungs)."""
    rng = np.random.default_rng(1148)
    row_var = rng.normal(0.0, 0.012, size=(size, 1)).astype(np.float32)
    fine = gw.fbm((size, size), 18, 1148, 2, periodic=True) - 0.5
    v = np.clip(0.84 + row_var + 0.022 * fine, 0.76, 0.92)
    col = np.stack([v * 0.98, v * 0.99, v * 1.01], axis=-1).astype(np.float32)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = 0.96
    orm[:, :, 1] = np.clip(0.46 + 0.05 * fine, 0.40, 0.54)
    orm[:, :, 2] = 0.78
    h = np.broadcast_to(row_var, (size, size)) * 0.00014 + fine * 0.00004
    nrm = gw.height_to_normal(h, 1.0)
    return col, orm, nrm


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
    m["allhands_flyer"] = gw.pbr_material("pi_allhands_flyer", color=gw.np_image("pi_allhands_flyer_color", allhands_flyer_image()),
                                          roughness=0.92, metallic=0.0, vertex_color=False, double_sided=True)
    # Muted matte break-room corkboard flyer materials (prevents troffer-lit white paper blowout behind Glen).
    m["allhands_flyer_brk"] = gw.pbr_material("pi_allhands_flyer_brk",
                                              color=gw.np_image("pi_allhands_flyer_brk_color", allhands_flyer_image() * 0.74),
                                              roughness=0.95, metallic=0.0, vertex_color=False, double_sided=True)
    m["paint"] = gw.worn_paint_material("pi_paint", (0.93, 0.93, 0.93), size=1024, seed=9, dirt=0.25, roughness=0.45, vertex_color=True)
    st_col, st_orm, st_nrm = satin_steel_images(256)
    m["steel"] = gw.pbr_material("pi_steel", color=gw.np_image("pi_steel_color", st_col),
                                 normal=gw.np_image("pi_steel_normal", st_nrm, "Non-Color"),
                                 orm=gw.np_image("pi_steel_orm", st_orm[::2, ::2], "Non-Color"),
                                 vertex_color=True, normal_strength=0.14)
    m["brass"] = gw.pbr_material("pi_brass", base=pc.hexc("#c8a048"), roughness=0.30, metallic=0.84, vertex_color=False)
    m["brass_tag"] = gw.pbr_material("pi_brass_tag", base=pc.hexc("#efd27c"), roughness=0.38, metallic=0.32,
                                     emission=pc.hexc("#3a2b0d"), emission_strength=0.22, vertex_color=False)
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
    m["exit"] = gw.pbr_material("pi_exit_glow", base=(0.62, 0.015, 0.012), roughness=0.25, emission=(1.0, 0.03, 0.015), emission_strength=1.8)
    m["led_green"] = gw.pbr_material("pi_led_green", base=(0.08, 0.55, 0.18), roughness=0.26, emission=(0.18, 0.95, 0.28), emission_strength=1.8)
    m["lcd"] = gw.pbr_material("pi_lcd", base=(0.32, 0.38, 0.30), roughness=0.25, emission=(0.55, 0.68, 0.5), emission_strength=0.6)
    m["vend_glow"] = gw.pbr_material("pi_vend_glow", base=(0.90, 0.84, 0.72), roughness=0.35, emission=(0.95, 0.78, 0.52), emission_strength=0.36)
    vend_img = gw.np_image("pi_vend_atlas_color", vending_atlas_image())
    m["vend_snacks"] = gw.pbr_material("pi_vend_snacks", color=vend_img, roughness=0.42, metallic=0.06, vertex_color=False)
    m["vend_soda"] = gw.pbr_material("pi_vend_soda", color=vend_img, roughness=0.22, metallic=0.02, coat=0.45,
                                     emission=(1.0, 1.0, 1.0), emission_strength=0.26, vertex_color=False)
    nt_vs = m["vend_soda"].node_tree
    bsdf_vs = next(n for n in nt_vs.nodes if n.type == "BSDF_PRINCIPLED")
    tex_vs = next(n for n in nt_vs.nodes if n.type == "TEX_IMAGE")
    nt_vs.links.new(tex_vs.outputs["Color"], bsdf_vs.inputs["Emission Color"])
    bsdf_vs.inputs["Emission Strength"].default_value = 0.26
    m["clock_face"] = gw.pbr_material("pi_clock_face", color=gw.np_image("pi_clock_face_color", clock_face_image()),
                                      roughness=0.94, metallic=0.0, vertex_color=False)
    m["clock_hand"] = gw.pbr_material("pi_clock_hand", base=(0.008, 0.009, 0.012), roughness=0.92, metallic=0.0, vertex_color=False)
    lp_col, lp_orm, lp_nrm = locker_plate_images(128)
    m["locker_plate"] = gw.pbr_material("pi_locker_plate", color=gw.np_image("pi_locker_plate_color", lp_col),
                                        normal=gw.np_image("pi_locker_plate_normal", lp_nrm, "Non-Color"),
                                        orm=gw.np_image("pi_locker_plate_orm", lp_orm, "Non-Color"),
                                        vertex_color=False, normal_strength=0.18)
    m["wall_art"] = gw.pbr_material("pi_wall_art", color=gw.np_image("pi_wall_art_color", wall_art_atlas_image()),
                                    roughness=0.34, metallic=0.06, coat=0.28, vertex_color=False)
    m["rfid_pad"] = gw.pbr_material("pi_rfid_pad", base=pc.hexc("#1c2b3a"), roughness=0.86, metallic=0.0, vertex_color=False)
    col, orm, nrm = oak_wood_images()
    m["oak_wood"] = gw.pbr_material("pi_oak_wood", color=gw.np_image("pi_oak_wood_color", col),
                                    normal=gw.np_image("pi_oak_wood_normal", nrm, "Non-Color"),
                                    orm=gw.np_image("pi_oak_wood_orm", orm[::2, ::2], "Non-Color"),
                                    vertex_color=True, normal_strength=0.55)
    prop_img = gw.np_image("pi_prop_atlas_color", prop_atlas_image())
    m["prop_atlas"] = gw.pbr_material("pi_prop_atlas", color=prop_img, roughness=0.78, metallic=0.0, vertex_color=False, double_sided=True)
    m["prop_atlas_brk"] = gw.pbr_material("pi_prop_atlas_brk",
                                          color=gw.np_image("pi_prop_atlas_brk_color", prop_atlas_image() * 0.72),
                                          roughness=0.95, metallic=0.0, vertex_color=False, double_sided=True)
    m["prop_atlas_gloss"] = gw.pbr_material("pi_prop_atlas_gloss", color=prop_img, roughness=0.26, metallic=0.04, coat=0.45,
                                            vertex_color=False, double_sided=True)
    m["fountain_splash"] = gw.pbr_material("pi_fountain_splash", color=prop_img, roughness=0.34, metallic=0.72, vertex_color=False)
    poly_arr = np.empty((16, 16, 4), dtype=np.float32)
    poly_arr[:, :, :3] = _srgb("#dce8ef")
    poly_arr[:, :, 3] = 0.24
    m["polycarb"] = gw.pbr_material("pi_polycarb", color=gw.np_image("pi_polycarb_color", poly_arr),
                                    roughness=0.08, metallic=0.0, coat=0.55, alpha=True, double_sided=True)
    m["chrome"] = gw.pbr_material("pi_chrome", base=(0.90, 0.91, 0.92), roughness=0.10, metallic=0.98, vertex_color=False)
    mr_col, mr_orm, mr_nrm = locker_mirror_images(512)
    m["mirror"] = gw.pbr_material("pi_mirror", color=gw.np_image("pi_mirror_color", mr_col),
                                  normal=gw.np_image("pi_mirror_normal", mr_nrm, "Non-Color"),
                                  orm=gw.np_image("pi_mirror_orm", mr_orm[::2, ::2], "Non-Color"),
                                  coat=0.35, vertex_color=False)
    m["cast_iron"] = gw.pbr_material("pi_cast_iron", base=(0.11, 0.115, 0.12), roughness=0.58, metallic=0.82, vertex_color=False)
    m["porcelain"] = gw.pbr_material("pi_porcelain", base=(0.91, 0.91, 0.89), roughness=0.14, metallic=0.0, coat=0.65, vertex_color=False)
    m["earplug_yellow"] = gw.pbr_material("pi_earplug_yellow", base=pc.hexc("#f0c818"), roughness=0.88, metallic=0.0, vertex_color=False)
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


def atlas_quad(bm, a, b, c, d, rect_key, mat=0):
    """Map quad (a=BL, b=BR, c=TR, d=TL counterclockwise from front) onto PROP_RECTS[rect_key] in prop_atlas_image()."""
    x0, y0, x1, y1 = PROP_RECTS[rect_key]
    W, H = PROP_ATLAS_N
    u0, u1 = (x0 + 1.5) / W, (x1 - 1.5) / W
    v1, v0 = 1.0 - (y0 + 1.5) / H, 1.0 - (y1 - 1.5) / H
    f = pc.bm_quad(bm, a, b, c, d, mat=mat)
    uv = bm.loops.layers.uv.verify()
    for lp, uvp in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
        lp[uv].uv = uvp
    return f


def wall_atlas_quad(bm, pos, normal, w, h, rect_key, mat=0, off=0.002):
    """Wall-aligned quad facing normal=(nx, nz) mapped to PROP_RECTS[rect_key]."""
    nx, nz = normal
    ux, uz = nz, -nx
    cx, cy, cz = pos[0] + nx * off, pos[1], pos[2] + nz * off
    hw, hh = w * 0.5, h * 0.5
    a = (cx - ux * hw, cy - hh, cz - uz * hw)
    b = (cx + ux * hw, cy - hh, cz + uz * hw)
    c = (cx + ux * hw, cy + hh, cz + uz * hw)
    d = (cx - ux * hw, cy + hh, cz - uz * hw)
    return atlas_quad(bm, a, b, c, d, rect_key, mat=mat)


def exit_sign_assembly(m, name, pos, normal_z, parent, double_sided=False, stem_top=None):
    """Illuminated industrial red EXIT sign housing with satin dark-steel stencil face and optional ceiling stems."""
    cx, cy, cz = pos
    w, h, d = 0.34, 0.195, 0.058

    def housing(bm):
        # mat 0: satin white/enamel steel housing, mat 1: brushed stainless trim & ceiling stems, mat 2: dark charcoal stencil plate
        gw.bm_box(bm, (cx, cy, cz), (w, h, d), mat=0, bevel=0.005, segs=1, uv_scale=1.0)
        sides = (1, -1) if double_sided else (normal_z,)
        for sgn in sides:
            fz = cz + sgn * (d * 0.5 + 0.001)
            # Dark anodized stencil faceplate so glowing red EXIT letters read with crisp contrast
            gw.bm_box(bm, (cx, cy, fz), (w - 0.022, h - 0.022, 0.003), mat=2, uv_scale=1.0)
            for dy in (-h * 0.47, h * 0.47):
                gw.bm_box(bm, (cx, cy + dy, fz + sgn * 0.001), (w, 0.012, 0.005), mat=1, uv_scale=1.0)
            for dx in (-w * 0.47, w * 0.47):
                gw.bm_box(bm, (cx + dx, cy, fz + sgn * 0.001), (0.012, h, 0.005), mat=1, uv_scale=1.0)
        if stem_top is not None and stem_top > cy + h * 0.5 + 0.005:
            for dx in (-0.10, 0.10):
                gw.bm_cyl(bm, (cx + dx, cy + h * 0.5, cz), (cx + dx, stem_top, cz), 0.0065, mat=1, segs=10)
            gw.bm_box(bm, (cx, stem_top - 0.006, cz), (0.26, 0.012, 0.064), mat=1, bevel=0.002, segs=1, uv_scale=1.0)

    hs = pc.bm_obj(name, housing, [m["ceil_trim"], m["thermos_steel"], m["rubber_black"]], parent=parent, smooth_angle=35)
    sides = (1, -1) if double_sided else (normal_z,)
    txts = []
    for k, sgn in enumerate(sides):
        u = (1, 0, 0) if sgn > 0 else (-1, 0, 0)
        txts.append(pc.text_object(f"{name}_t{k}", "EXIT", 0.114, m["exit"], (cx, cy - 0.044, cz + sgn * (d * 0.5 + 0.0035)),
                                   u, (0, 1, 0), depth=0.0025, parent=parent))
    join(txts, name + "_text", parent)
    return hs


def fire_pull_station(m, name, pos, normal, parent):
    """Recessed red Simplex-style T-bar fire alarm pull-station with white FIRE lettering and stainless trim."""
    nx, nz = normal
    ux, uz = nz, -nx
    x, y, z = pos

    def P(lu, ly, ln):
        return (x + ux * lu + nx * ln, y + ly, z + uz * lu + nz * ln)

    def sz(su, sy, sn):
        return (abs(ux) * su + abs(nx) * sn, sy, abs(uz) * su + abs(nz) * sn)

    def body(bm):
        # mat 0: glossy fire red enamel, mat 1: brushed stainless trim, mat 2: white plastic T-bar, mat 3: prop_atlas
        # Recessed brushed-steel wall trim plate
        gw.bm_box(bm, P(0.0, 0.0, 0.004), sz(0.128, 0.168, 0.008), mat=1, bevel=0.002, segs=1, uv_scale=1.0)
        # Die-cast red alarm housing with recessed center pull channel
        gw.bm_box(bm, P(0.0, 0.0, 0.022), sz(0.106, 0.146, 0.036), mat=0, bevel=0.006, segs=2, uv_scale=1.0)
        # Recessed center vertical pull slot trim
        gw.bm_box(bm, P(0.0, -0.012, 0.041), sz(0.068, 0.072, 0.005), mat=1, bevel=0.001, segs=1, uv_scale=1.0)
        # Protruding white T-bar pull handle
        gw.bm_box(bm, P(0.0, -0.008, 0.049), sz(0.058, 0.018, 0.014), mat=2, bevel=0.003, segs=1, uv_scale=1.0)
        gw.bm_box(bm, P(0.0, -0.024, 0.047), sz(0.018, 0.034, 0.012), mat=2, bevel=0.002, segs=1, uv_scale=1.0)
        # Small top key-reset cylinder
        gw.bm_cyl(bm, P(0.0, 0.059, 0.038), P(0.0, 0.059, 0.043), 0.0055, mat=1, segs=10)
        # Crisp printed FIRE ALARM / PULL DOWN upper faceplate strip
        wall_atlas_quad(bm, (x, y + 0.036, z), normal, 0.094, 0.040, "fire_pull", mat=3, off=0.0412)

    obj = pc.bm_obj(name, body, [m["ext_red"], m["thermos_steel"], m["porcelain"], m["prop_atlas"]], parent=parent, smooth_angle=35)
    t = pc.text_object(name + "_text", "FIRE", 0.020, m["porcelain"], P(0.0, 0.042, 0.042), (ux, 0, uz), (0, 1, 0),
                       depth=0.0006, parent=parent)
    return obj, t


def light_switch_plate(bm, pos, normal, gangs=2, mat_plate=0, mat_toggle=1):
    """Brushed-stainless industrial light switch wallplate with toggle levers and slot screws."""
    nx, nz = normal
    ux, uz = nz, -nx
    x, y, z = pos
    w = 0.074 if gangs == 1 else 0.118

    def P(lu, ly, ln):
        return (x + ux * lu + nx * ln, y + ly, z + uz * lu + nz * ln)

    def sz(su, sy, sn):
        return (abs(ux) * su + abs(nx) * sn, sy, abs(uz) * su + abs(nz) * sn)

    gw.bm_box(bm, P(0.0, 0.0, 0.0035), sz(w, 0.118, 0.007), mat=mat_plate, bevel=0.002, segs=1, uv_scale=1.0)
    offsets = (0.0,) if gangs == 1 else (-0.024, 0.024)
    for du in offsets:
        # Dark recessed toggle slot + angled toggle bat
        gw.bm_box(bm, P(du, 0.0, 0.0075), sz(0.011, 0.026, 0.002), mat=mat_toggle, uv_scale=1.0)
        gw.bm_box(bm, P(du, 0.004, 0.015), sz(0.0075, 0.012, 0.016), mat=mat_toggle, bevel=0.0015, segs=1, uv_scale=1.0)
        for dy in (-0.032, 0.032):
            gw.bm_cyl(bm, P(du, dy, 0.0068), P(du, dy, 0.0086), 0.0026, mat=mat_plate, segs=8)


def door_leaf(m, name, hinge, width, height, open_deg, side, parent, lite=None, color=None, kick=True, sign=None, swing=90.0,
              crash_bar_side=0):
    """A hollow metal door on a hinge Empty. hinge (glTF), side +1 hinge on the left looking from +normal, the leaf
    spans +local x. open_deg rotates it about +y (negative opens toward the viewer's side).
    crash_bar_side: +1 or -1 in local Z puts an industrial horizontal panic crash bar on that face."""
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
        # mat 0: brushed stainless steel (kick plates, crash bar rail, bezels), mat 1: chrome levers/hinges, mat 2: dark rubber/anodized push pad
        hx = width - 0.07
        for zz in (t / 2, -t / 2):
            sgn = 1 if zz > 0 else -1
            if crash_bar_side == sgn:
                # Heavy-duty industrial panic crash bar across the corridor-facing side of the press floor doors.
                y_bar = 0.99
                x0_b, x1_b = 0.085, width - 0.085
                # Latch-side & hinge-side chassis housings
                gw.bm_box(bm, (x0_b, y_bar, zz + sgn * 0.024), (0.056, 0.125, 0.048), mat=0, bevel=0.004, segs=1, uv_scale=1.0)
                gw.bm_box(bm, (x1_b, y_bar, zz + sgn * 0.028), (0.072, 0.138, 0.056), mat=0, bevel=0.005, segs=1, uv_scale=1.0)
                # Stainless mounting channel & protruding push-bar rail
                gw.bm_box(bm, ((x0_b + x1_b) * 0.5, y_bar, zz + sgn * 0.022), (x1_b - x0_b - 0.02, 0.068, 0.036), mat=0, bevel=0.003, segs=1, uv_scale=1.0)
                gw.bm_box(bm, ((x0_b + x1_b) * 0.5, y_bar, zz + sgn * 0.058), (x1_b - x0_b - 0.06, 0.054, 0.026), mat=1, bevel=0.005, segs=2, uv_scale=1.0)
                # Dark anodized inset touch-bar pad along center
                gw.bm_box(bm, ((x0_b + x1_b) * 0.5, y_bar, zz + sgn * 0.072), (x1_b - x0_b - 0.12, 0.036, 0.006), mat=2, bevel=0.002, segs=1, uv_scale=1.0)
                # Pivot arms linking end cases to the push rail
                for bx in (x0_b + 0.015, x1_b - 0.015):
                    gw.bm_box(bm, (bx, y_bar, zz + sgn * 0.046), (0.020, 0.032, 0.032), mat=0, uv_scale=1.0)
            else:
                gw.bm_cyl(bm, (hx, 1.0, zz), (hx, 1.0, zz + sgn * 0.016), 0.032, mat=1, segs=16)
                gw.bm_cyl(bm, (hx, 1.0, zz + sgn * 0.016), (hx, 1.0, zz + sgn * 0.055), 0.01, mat=1, segs=10)
                gw.bm_cyl(bm, (hx, 1.0, zz + sgn * 0.055), (hx - 0.12, 1.0, zz + sgn * 0.062), 0.009, mat=1, segs=10)
            if kick:
                # Brushed stainless-steel kick plate with crisp beveled edge and tiny corner fasteners.
                kw, kh = width - 0.04, 0.27
                gw.bm_box(bm, (width / 2, 0.015 + kh / 2, zz + sgn * 0.0022), (kw, kh, 0.004), mat=0, bevel=0.001, segs=1, uv_scale=2.2)
                for sx in (0.04, width - 0.04):
                    for sy in (0.035, kh - 0.005):
                        gw.bm_cyl(bm, (sx, sy, zz + sgn * 0.0038), (sx, sy, zz + sgn * 0.0052), 0.003, mat=1, segs=6)
            if lite:
                lx0, lx1, ly0, ly1 = lite
                # Stainless steel vision-lite glazing bead trim frame
                gw.bm_box(bm, ((lx0 + lx1) / 2, ly0 - 0.010, zz + sgn * 0.003), (lx1 - lx0 + 0.04, 0.020, 0.008), mat=0, uv_scale=1.0)
                gw.bm_box(bm, ((lx0 + lx1) / 2, ly1 + 0.010, zz + sgn * 0.003), (lx1 - lx0 + 0.04, 0.020, 0.008), mat=0, uv_scale=1.0)
                gw.bm_box(bm, (lx0 - 0.010, (ly0 + ly1) / 2, zz + sgn * 0.003), (0.020, ly1 - ly0 + 0.04, 0.008), mat=0, uv_scale=1.0)
                gw.bm_box(bm, (lx1 + 0.010, (ly0 + ly1) / 2, zz + sgn * 0.003), (0.020, ly1 - ly0 + 0.04, 0.008), mat=0, uv_scale=1.0)
        for y in (0.28, 1.06, 1.86):
            gw.bm_cyl(bm, (-0.004, y - 0.057, 0.0), (-0.004, y + 0.057, 0.0), 0.011, mat=1, segs=10)

    pc.bm_obj(name + "_hardware", hw, [m["thermos_steel"], m["chrome"], m["rubber_black"]], parent=piv, smooth_angle=40)
    if lite:
        def g(bm):
            lx0, lx1, ly0, ly1 = lite
            gw.bm_box(bm, ((lx0 + lx1) / 2, (ly0 + ly1) / 2, 0.0), (lx1 - lx0, ly1 - ly0, 0.006), uv_scale=1.0)

        pc.bm_obj(name + "_glass", g, [m["glass"]], parent=piv, smooth_angle=None)
    piv.rotation_euler = (0.0, 0.0, math.radians(side + open_deg))
    return piv


def frame(bm, center, along, width=OPEN_W, height=OPEN_H, depth=WALL_T + 0.02, face=0.05):
    """Hollow metal frame in a wall opening: two jambs and a rabbeted head soffit sealing down to the door top."""
    cx, cz = center
    ux, uz = along
    for s in (-1, 1):
        x = cx + ux * s * (width / 2 + face / 2 - 0.05)
        z = cz + uz * s * (width / 2 + face / 2 - 0.05)
        gw.bm_box(bm, (x, height / 2, z), (abs(ux) * face + abs(uz) * depth, height, abs(uz) * face + abs(ux) * depth), uv_scale=1.0)
    # Head header spans from height - 0.048 (2 mm above the door leaf, zero dark gap!) up to height + 0.036 (clean masonry trim).
    y_bot, y_top = height - 0.048, height + 0.036
    gw.bm_box(bm, (cx, (y_bot + y_top) * 0.5, cz),
              (abs(ux) * (width + 0.1) + abs(uz) * depth, y_top - y_bot, abs(uz) * (width + 0.1) + abs(ux) * depth), uv_scale=1.0)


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
    # Two extra break-room troffers over Glen's west All-Hands stage and the central gathering zone.
    spots.append((-6.65, -7.6, "z"))
    spots.append((-4.25, -7.45, "x"))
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
        # Crisp flat matte recessed RFID proximity badge reader pad (no glossy blue sphere/ball).
        # mat 0: matte black recessed bezel frame, mat 1: flat matte dark-slate RFID target pad
        py, pz = yc - 0.066, zc + 0.064
        gw.bm_box(bm, (x + 0.1112, py, pz), (0.004, 0.058, 0.058), mat=0, bevel=0.0015, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (x + 0.1128, py, pz), (0.002, 0.048, 0.048), mat=1, bevel=0.0006, segs=1, uv_scale=1.0)
        # Subtle raised matte concentric RFID target outline on the flat pad face
        for r_ring, th_ring in ((0.017, 0.0014), (0.010, 0.0012)):
            pts = [(x + 0.1140, py + r_ring * math.cos(2 * math.pi * i / 20), pz + r_ring * math.sin(2 * math.pi * i / 20))
                   for i in range(21)]
            gw.bm_tube(bm, pts, th_ring, mat=0, segs=4)

    pc.bm_obj("plant_entrance_time_clock_pad", pad, [m["rubber_black"], m["rfid_pad"]], parent=root, smooth_angle=None)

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
        # Compression connector gland + locknut collar exiting the right side of the time clock body.
        gw.bm_box(bm, (x + 0.03, yc + 0.1, zc - 0.118), (0.036, 0.038, 0.026), bevel=0.004, segs=1, uv_scale=1.0)
        gw.bm_cyl(bm, (x + 0.03, yc + 0.1, zc - 0.130), (x + 0.03, yc + 0.1, zc - 0.146), 0.016, segs=6)
        # Horizontal EMT run + smooth swept 90 deg conduit elbow + vertical EMT riser up to ceiling.
        r_el = 0.042
        z_v = zc - 0.25
        y_h = yc + 0.1
        gw.bm_cyl(bm, (x + 0.03, y_h, zc - 0.142), (x + 0.03, y_h, z_v + r_el), 0.011, segs=12)
        el_pts = [(x + 0.03, y_h + r_el - r_el * math.cos(a), z_v + r_el - r_el * math.sin(a))
                  for a in np.linspace(0.0, math.pi * 0.5, 9)]
        gw.bm_tube(bm, el_pts, 0.011, segs=12)
        gw.bm_cyl(bm, (x + 0.03, y_h + r_el, z_v), (x + 0.03, CEIL, z_v), 0.011, segs=12)
        # Galvanized 2-hole EMT conduit mounting saddle straps with screw flanges clamping conduit to steel backplate!
        # 1) Horizontal leg strap (clamped to backing plate at x + 0.020):
        zs_h = zc - 0.180
        gw.bm_cyl(bm, (x + 0.030, y_h, zs_h - 0.009), (x + 0.030, y_h, zs_h + 0.009), 0.0145, segs=14)
        gw.bm_box(bm, (x + 0.022, y_h, zs_h), (0.006, 0.056, 0.018), bevel=0.001, segs=1, uv_scale=1.0)
        for dy_s in (-0.021, 0.021):
            gw.bm_cyl(bm, (x + 0.020, y_h + dy_s, zs_h), (x + 0.029, y_h + dy_s, zs_h), 0.0042, segs=6)
        # 2) Three vertical riser 2-hole EMT straps on backing plate & upper CMU wall (y = 1.62, 1.85, 2.22):
        for ys_v in (1.62, 1.85, 2.22):
            x_base = x + 0.022 if ys_v < 1.94 else x + 0.012
            gw.bm_cyl(bm, (x + 0.030, ys_v - 0.009, z_v), (x + 0.030, ys_v + 0.009, z_v), 0.0145, segs=14)
            gw.bm_box(bm, (x_base, ys_v, z_v), (0.006, 0.018, 0.058), bevel=0.001, segs=1, uv_scale=1.0)
            for dz_s in (-0.021, 0.021):
                gw.bm_cyl(bm, (x_base - 0.002, ys_v, z_v + dz_s), (x_base + 0.007, ys_v, z_v + dz_s), 0.0042, segs=6)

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

    # The story's flyer: letter size, portrait, its own mesh with UVs 0..1 across the face (baked Break room text + runtime override).
    fz_hero, fy_hero, fw_hero, fh_hero = zc + 0.07, 1.56, 0.216, 0.279

    def flyer(bm):
        xf = x - 0.0278
        uv_quad(bm, (xf, fy_hero - fh_hero / 2, fz_hero - fw_hero / 2), (xf, fy_hero - fh_hero / 2, fz_hero + fw_hero / 2),
                (xf, fy_hero + fh_hero / 2, fz_hero + fw_hero / 2), (xf, fy_hero + fh_hero / 2, fz_hero - fw_hero / 2))

    pc.bm_obj("plant_entrance_flyer", flyer, [m["allhands_flyer"]], parent=root, smooth_angle=None)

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
    # Heavy ribbed wet-boot commercial rubber scraper mat inside the employee entrance (clearly visible in vestibule).
    def mat(bm):
        # mat 0: heavy matte black vulcanized rubber base & beveled safety edge + 24 deep scraper ribs
        gw.bm_box(bm, (0.0, 0.005, -1.70), (1.48, 0.010, 2.48), mat=0, bevel=0.004, segs=1, uv_scale=1.0)
        for sx in (-0.70, 0.70):
            gw.bm_box(bm, (sx, 0.010, -1.70), (0.075, 0.004, 2.42), mat=0, bevel=0.0015, segs=1, uv_scale=1.0)
        for sz in (-0.50, -2.90):
            gw.bm_box(bm, (0.0, 0.010, sz), (1.44, 0.004, 0.075), mat=0, bevel=0.0015, segs=1, uv_scale=1.0)
        for k in range(24):
            gw.bm_box(bm, (0.0, 0.0115, -0.59 - k * 0.096), (1.30, 0.0045, 0.036), mat=0, bevel=0.001, segs=1, uv_scale=1.0)

    pc.bm_obj("plant_entrance_floor_mat", mat, [m["rubber_black"]], parent=root, smooth_angle=None)

    # Framed HALVORSEN STAMPING - QUALITY POLICY plaque on the bare west (left) vestibule wall facing +x.
    def vestibule_quality_sign(bm):
        # mat 0: oak/dark-wood frame, mat 1: wall_art (panel 2 = QUALITY POLICY), mat 2: clear glazing
        uv = bm.loops.layers.uv.verify()
        qx, qy, qz = HALL[0], 1.56, -2.15
        qw, qh = 0.60, 0.74
        gw.bm_box(bm, (qx + 0.012, qy, qz), (0.024, qh + 0.05, qw + 0.05), mat=0, bevel=0.005, segs=1, uv_scale=1.2)
        f = pc.bm_quad(bm, (qx + 0.0245, qy - qh * 0.5, qz + qw * 0.5),
                       (qx + 0.0245, qy - qh * 0.5, qz - qw * 0.5),
                       (qx + 0.0245, qy + qh * 0.5, qz - qw * 0.5),
                       (qx + 0.0245, qy + qh * 0.5, qz + qw * 0.5), mat=1)
        for lp, (uu, vv) in zip(f.loops, ((2.0 / 3.0 + 0.003, 0.004), (0.997, 0.004), (0.997, 0.996), (2.0 / 3.0 + 0.003, 0.996))):
            lp[uv].uv = (uu, vv)
        gw.bm_box(bm, (qx + 0.026, qy, qz), (0.002, qh, qw), mat=2, uv_scale=1.0)

    qs_o = pc.bm_obj("plant_entrance_quality_sign", vestibule_quality_sign, [m["oak_wood"], m["wall_art"], m["glass"]],
                     parent=root, smooth_angle=None)
    pc.tint(qs_o, pc.hexc("#5a4028"))

    # Single double-sided ceiling-hung EXIT sign at the vestibule/corridor header (no redundant wall EXIT box underneath).
    exit_sign_assembly(m, "plant_entrance_corridor_exit_sign", (0.0, 2.35, HALL[3] + 0.02), 1, root, double_sided=True, stem_top=CEIL)

    # Detailed T-bar fire alarm pull stations at the lot door and along the corridor.
    fire_pull_station(m, "plant_entrance_pull_station", (0.85, 1.22, EXT_IN), (0, -1), root)
    fire_pull_station(m, "plant_corridor_pull_station_south", (COR[0], 1.26, -4.62), (1, 0), root)
    fire_pull_station(m, "plant_corridor_pull_station_north", (COR[0], 1.26, -15.62), (1, 0), root)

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

    # Thermostat on the south vestibule wall + brushed-metal light switch plates near doorways.
    def small(bm):
        gw.bm_box(bm, (-1.7, 1.45, EXT_IN - 0.015), (0.12, 0.08, 0.03), bevel=0.008, segs=2, uv_scale=1.0)

    sm = pc.bm_obj("plant_entrance_controls", small, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(sm, C["beige"])

    def switch_plates(bm):
        # mat 0: brushed stainless wallplate, mat 1: dark toggle levers
        light_switch_plate(bm, (HALL[0], 1.22, -0.65), (1, 0), gangs=2)
        light_switch_plate(bm, (COR[0], 1.22, -5.28), (1, 0), gangs=2)
        light_switch_plate(bm, (COR[1], 1.22, -5.12), (-1, 0), gangs=1)
        light_switch_plate(bm, (COR[1], 1.24, -15.37), (-1, 0), gangs=2)
        light_switch_plate(bm, (LKR[0], 1.22, -10.80), (1, 0), gangs=2)

    pc.bm_obj("plant_entrance_light_switches", switch_plates, [m["thermos_steel"], m["rubber_black"]], parent=root, smooth_angle=35)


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
    # Double doors to the floor, vision lites, closed; stainless kick plates & panic crash bars on corridor side.
    zf = FLOOR_DOORS_Z - 0.1
    door_leaf(m, "plant_entrance_door_floor_l", (-0.915, 0.0, zf), 0.905, DOOR_H + 0.05, 0.0, 0.0, root, lite=(0.3, 0.6, 1.15, 1.85), color=C["frame"],
              crash_bar_side=1)
    door_leaf(m, "plant_entrance_door_floor_r", (0.915, 0.0, zf), 0.905, DOOR_H + 0.05, 0.0, 180.0, root, lite=(0.3, 0.6, 1.15, 1.85), color=C["frame"],
              swing=-90.0, crash_bar_side=-1)
    sign_plate(m, "plant_entrance_floor_sign", (0.0, 2.332, zf + 0.114), (0, 1), 1.66, 0.106, pc.hexc("#d8a614"),
               ["CAUTION: EYE & HEARING PROTECTION REQUIRED BEYOND THIS DOOR"], C["black"], root, sizes=[0.044])
    exit_sign_assembly(m, "plant_entrance_floor_exit_sign", (0.0, 2.490, FLOOR_DOORS_Z + 0.045), 1, root, double_sided=False, stem_top=CEIL)
    sign_plate(m, "plant_entrance_floor_sign_area", (-1.4 + 0.0, 1.55, zf + 0.105), (0, 1), 0.36, 0.16, C["white"], ["PRESS LINE 4", "STAMPING"],
               C["black"], root, sizes=[0.04, 0.03])

    # Painted-steel dual-pocket wall timecard rack (IN / OUT) right beside the time clock on the east corridor wall.
    def timecard_rack(bm):
        # mat 0: slate-gray painted steel chassis/pockets, mat 1: prop_atlas (manila timecards + IN/OUT headers)
        xw = COR[1]
        z_rc, y_rc = -13.63, 1.38
        rw, rh = 0.26, 0.62
        # Steel backing plate & side/center dividing flanges
        gw.bm_box(bm, (xw - 0.006, y_rc, z_rc), (0.012, rh, rw), mat=0, bevel=0.002, segs=1, uv_scale=1.0)
        for dz in (-rw * 0.5 + 0.004, 0.0, rw * 0.5 - 0.004):
            gw.bm_box(bm, (xw - 0.020, y_rc - 0.025, z_rc + dz), (0.028, rh - 0.07, 0.007), mat=0, bevel=0.001, segs=1, uv_scale=1.0)
        # Header hood bar with crisp IN (left, -z) and OUT (right, +z) enamel labels
        gw.bm_box(bm, (xw - 0.018, y_rc + rh * 0.5 - 0.028, z_rc), (0.032, 0.056, rw + 0.004), mat=0, bevel=0.002, segs=1, uv_scale=1.0)
        wall_atlas_quad(bm, (xw - 0.034, y_rc + rh * 0.5 - 0.028, z_rc - 0.064), (-1, 0), 0.112, 0.044, "rack_in", mat=1, off=0.0012)
        wall_atlas_quad(bm, (xw - 0.034, y_rc + rh * 0.5 - 0.028, z_rc + 0.064), (-1, 0), 0.112, 0.044, "rack_out", mat=1, off=0.0012)
        # Two columns of 6 stepped steel pockets populated with 8 unique Shift 1 roster timecards (zero repeats!).
        card_keys = ("card_0", "card_1", "card_2", "card_3", "card_4", "card_5", "card_6", "card_7")
        card_cursor = 0
        rng_tc = np.random.default_rng(1994)
        for col_i, dz_col in enumerate((-0.064, 0.064)):
            zc_p = z_rc + dz_col
            for slot_i in range(6):
                yp = y_rc - 0.258 + slot_i * 0.078
                # Compact sheet-metal pocket front lip (2.6 cm tall) leaving ~4.8 cm of manila card exposed above!
                gw.bm_box(bm, (xw - 0.030, yp, zc_p), (0.005, 0.026, 0.116), mat=0, bevel=0.001, segs=1, uv_scale=1.0)
                gw.bm_box(bm, (xw - 0.020, yp - 0.012, zc_p), (0.024, 0.004, 0.116), mat=0, uv_scale=1.0)
                occupied = (slot_i in (0, 1, 3, 5)) if col_i == 0 else (slot_i in (0, 2, 3, 4))
                if occupied and card_cursor < len(card_keys):
                    ckey = card_keys[card_cursor]
                    card_cursor += 1
                    jz = float(rng_tc.uniform(-0.004, 0.004))
                    jy = float(rng_tc.uniform(-0.003, 0.005))
                    # Exposed upper portion of unique manila timecard (8 distinct shift-roster surnames).
                    cw, ch = 0.092, 0.068
                    xc = xw - 0.022 - 0.0012 * (slot_i % 2)
                    yc_c = yp + 0.032 + jy
                    zc_c = zc_p + jz
                    # Map top 86% of the 128x192 card tile (NO., SURNAME, WEEK END, IN/OUT, punch rows) onto visible face!
                    x0_r, y0_r, x1_r, y1_r = PROP_RECTS[ckey]
                    W_a, H_a = PROP_ATLAS_N
                    u0, u1 = (x0_r + 1.5) / W_a, (x1_r - 1.5) / W_a
                    v1 = 1.0 - (y0_r + 1.5) / H_a
                    v0 = 1.0 - (y0_r + (y1_r - y0_r) * 0.86) / H_a
                    xf_c = xc - 0.0018
                    f_c = pc.bm_quad(bm, (xf_c, yc_c - ch * 0.5, zc_c - cw * 0.5), (xf_c, yc_c - ch * 0.5, zc_c + cw * 0.5),
                                     (xf_c, yc_c + ch * 0.5, zc_c + cw * 0.5), (xf_c, yc_c + ch * 0.5, zc_c - cw * 0.5), mat=1)
                    uv_l = bm.loops.layers.uv.verify()
                    for lp, uvp in zip(f_c.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                        lp[uv_l].uv = uvp
                    gw.bm_box(bm, (xc - 0.001, yc_c + ch * 0.5, zc_c), (0.0018, 0.0018, cw), mat=0, uv_scale=1.0)

    tcr = pc.bm_obj("plant_entrance_timecard_rack", timecard_rack, [m["paint"], m["prop_atlas"]], parent=root, smooth_angle=None)
    pc.tint(tcr, pc.hexc("#4b5359"))

    # PPE Station right beside the double press-floor doors (east corridor wall, z = -15.52..-16.08):
    # OSHA wall plaque + clear polycarbonate safety-glasses dispenser bin + yellow foam earplug dispenser.
    def ppe_station_solid(bm):
        # mat 0: white/slate painted housing, mat 1: brushed stainless trim, mat 2: prop_atlas_gloss,
        # mat 3: dark rubber/black dispenser knob, mat 4: yellow foam earplugs
        xw = COR[1]
        # 1. Crisp OSHA wall plaque: EYE & HEARING PROTECTION REQUIRED BEYOND THIS DOOR
        gw.bm_box(bm, (xw - 0.006, 1.76, -15.80), (0.012, 0.34, 0.50), mat=1, bevel=0.002, segs=1, uv_scale=1.0)
        wall_atlas_quad(bm, (xw - 0.012, 1.76, -15.80), (-1, 0), 0.484, 0.324, "osha_ppe", mat=2, off=0.0015)

        # 2. Safety-glasses dispenser backing plate, top hinged lid, bottom chute lip, and header decal
        gz, gy = -15.65, 1.32
        gw.bm_box(bm, (xw - 0.006, gy, gz), (0.012, 0.34, 0.215), mat=0, bevel=0.002, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (xw - 0.056, gy + 0.172, gz), (0.112, 0.012, 0.218), mat=0, bevel=0.003, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (xw - 0.056, gy - 0.168, gz), (0.112, 0.012, 0.218), mat=0, bevel=0.003, segs=1, uv_scale=1.0)
        # Bottom tray retainer lip holding the ready-to-grab pair
        gw.bm_box(bm, (xw - 0.110, gy - 0.145, gz), (0.008, 0.044, 0.214), mat=0, bevel=0.002, segs=1, uv_scale=1.0)
        # Printed SAFETY GLASSES label on upper front face
        wall_atlas_quad(bm, (xw - 0.111, gy + 0.115, gz), (-1, 0), 0.188, 0.072, "glasses_lbl", mat=2, off=0.002)
        # Temple frames of wrap-around safety glasses stacked inside bin (dark translucent/slate frames visible through clear bin)
        rng_g = np.random.default_rng(1995)
        for gi in range(7):
            gy_i = gy - 0.132 + gi * 0.036
            gz_i = gz + float(rng_g.uniform(-0.018, 0.018))
            gx_i = xw - 0.062 + float(rng_g.uniform(-0.010, 0.010))
            rot_g = Matrix.Rotation(float(rng_g.uniform(-0.18, 0.18)), 3, "Z")
            # Left & right wrap-around safety temple arms + brow bar
            gw.bm_box(bm, (gx_i - 0.024, gy_i + 0.010, gz_i), (0.016, 0.007, 0.132), mat=3, bevel=0.002, segs=1, rot=rot_g, uv_scale=1.0)
            for sgn_t in (-1.0, 1.0):
                gw.bm_box(bm, (gx_i + 0.016, gy_i + 0.008, gz_i + sgn_t * 0.066), (0.088, 0.008, 0.005), mat=3, rot=rot_g, uv_scale=1.0)

        # 3. Yellow foam earplug dispenser right beside the glasses bin (z = -15.96)
        ez, ey = -15.96, 1.33
        # Wall bracket & lower funnel + black rotary dispensing knob + catch tray
        gw.bm_box(bm, (xw - 0.010, ey - 0.01, ez), (0.020, 0.31, 0.125), mat=0, bevel=0.003, segs=1, uv_scale=1.0)
        gw.bm_lathe(bm, (xw - 0.068, ey - 0.145, ez), (0, 1, 0), [
            (0.0, 0.0), (0.032, 0.0), (0.038, 0.018), (0.034, 0.034), (0.066, 0.072), (0.068, 0.084), (0.0, 0.084),
        ], mat=3, segs=22)
        # Star-knob grip for turning to dispense plugs
        gw.bm_cyl(bm, (xw - 0.095, ey - 0.125, ez), (xw - 0.122, ey - 0.125, ez), 0.018, mat=3, segs=12)
        # Small catch tray below funnel
        gw.bm_box(bm, (xw - 0.068, ey - 0.168, ez), (0.096, 0.012, 0.118), mat=0, bevel=0.002, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (xw - 0.114, ey - 0.156, ez), (0.008, 0.024, 0.118), mat=0, uv_scale=1.0)
        # Top cap dome above the clear cylindrical hopper
        gw.bm_lathe(bm, (xw - 0.068, ey + 0.140, ez), (0, 1, 0), [
            (0.0, 0.0), (0.072, 0.0), (0.072, 0.018), (0.062, 0.028), (0.0, 0.032),
        ], mat=0, segs=24)
        # EARPLUGS label plaque on lower front bracket
        wall_atlas_quad(bm, (xw - 0.106, ey - 0.086, ez), (-1, 0), 0.096, 0.038, "earplugs_lbl", mat=2, off=0.002)
        # Pile of bright yellow foam earplugs visible inside the translucent hopper!
        rng_ep = np.random.default_rng(1996)
        for epi in range(42):
            ang = float(rng_ep.uniform(0.0, 2.0 * math.pi))
            rad = float(rng_ep.uniform(0.010, 0.052))
            epx = xw - 0.068 + rad * math.cos(ang)
            epz = ez + rad * math.sin(ang)
            epy = ey - 0.055 + float(rng_ep.uniform(0.0, 0.145))
            dx, dy, dz = float(rng_ep.uniform(-1, 1)), float(rng_ep.uniform(-0.6, 0.6)), float(rng_ep.uniform(-1, 1))
            ln = max(1e-4, math.sqrt(dx * dx + dy * dy + dz * dz))
            dx, dy, dz = dx / ln * 0.011, dy / ln * 0.011, dz / ln * 0.011
            gw.bm_cyl(bm, (epx - dx, epy - dy, epz - dz), (epx + dx, epy + dy, epz + dz), 0.0062, mat=4, segs=8)

    ppe = pc.bm_obj("plant_entrance_ppe_station", ppe_station_solid,
                    [m["paint"], m["thermos_steel"], m["prop_atlas_gloss"], m["rubber_black"], m["earplug_yellow"]],
                    parent=root, smooth_angle=35)
    pc.tint(ppe, pc.hexc("#e0e2e4"))

    def ppe_station_clear(bm):
        # Clear polycarbonate walls for the safety-glasses bin + clear wrap-around lenses + clear earplug hopper cylinder
        xw = COR[1]
        gz, gy = -15.65, 1.32
        # Polycarbonate bin front, left, and right walls (open at bottom dispensing gap)
        gw.bm_box(bm, (xw - 0.108, gy + 0.028, gz), (0.005, 0.275, 0.212), uv_scale=1.0)
        for sgn_z in (-1.0, 1.0):
            gw.bm_box(bm, (xw - 0.058, gy + 0.002, gz + sgn_z * 0.104), (0.102, 0.332, 0.005), uv_scale=1.0)
        # Clear wrap-around safety-glasses lenses inside the bin
        rng_g = np.random.default_rng(1995)
        for gi in range(7):
            gy_i = gy - 0.132 + gi * 0.036
            gz_i = gz + float(rng_g.uniform(-0.018, 0.018))
            gx_i = xw - 0.062 + float(rng_g.uniform(-0.010, 0.010))
            rot_g = Matrix.Rotation(float(rng_g.uniform(-0.18, 0.18)), 3, "Z")
            gw.bm_box(bm, (gx_i - 0.028, gy_i - 0.005, gz_i), (0.014, 0.034, 0.132), bevel=0.003, segs=1, rot=rot_g, uv_scale=1.0)
        # Clear cylindrical hopper shell for yellow foam earplug dispenser
        ez, ey = -15.96, 1.33
        gw.bm_cyl(bm, (xw - 0.068, ey - 0.065, ez), (xw - 0.068, ey + 0.142, ez), 0.068, segs=24, cap=False)

    pc.bm_obj("plant_entrance_ppe_clear", ppe_station_clear, [m["polycarb"]], parent=root, smooth_angle=45)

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

    # Upgraded Elkay-style stainless corridor drinking fountain (clear of the wall phone at z=-10.9
    # and framed cleanly inside the split corridor bump rail at z in [-11.72, -11.18]).
    fz = -11.45

    def fountain(bm):
        # mat 0: brushed stainless basin/deck & wall backing, mat 1: chrome bubbler/pushbar/P-trap/fasteners,
        # mat 2: dark drain grate & louvers, mat 3: slate-enamel cooler shroud, mat 4: water-spot stainless backsplash plate
        x = COR[0]
        # Flush wall-mounted brushed stainless backing & upper backsplash plate seated cleanly on the cinderblock wall
        gw.bm_box(bm, (x + 0.005, 0.84, fz), (0.010, 0.68, 0.44), mat=0, bevel=0.003, segs=1, uv_scale=1.5)
        # Perimeter stainless return lip framing the upper water-spot backsplash panel cleanly
        gw.bm_box(bm, (x + 0.0085, 1.175, fz), (0.013, 0.012, 0.442), mat=0, bevel=0.002, segs=1, uv_scale=1.5)
        for sgn_z in (-1.0, 1.0):
            gw.bm_box(bm, (x + 0.0085, 1.05, fz + sgn_z * 0.216), (0.013, 0.24, 0.010), mat=0, bevel=0.002, segs=1, uv_scale=1.5)
        wall_atlas_quad(bm, (x + 0.010, 1.055, fz), (1, 0), 0.414, 0.224, "fountain_splash", mat=4, off=0.0012)
        # Four tiny chrome oval-head mounting screws anchoring the stainless backsplash corners flush to the wall
        for sy_sc in (0.96, 1.15):
            for sgn_z in (-1.0, 1.0):
                gw.bm_cyl(bm, (x + 0.009, sy_sc, fz + sgn_z * 0.200), (x + 0.014, sy_sc, fz + sgn_z * 0.200), 0.0045, mat=1, segs=8)
        # Concave stainless top basin deck (outer raised rim walls around a recessed sunken bowl floor!)
        by0, by1 = 0.88, 0.945
        # Rear, front, left, right raised rims framing the recessed bowl (seated flush against backsplash)
        gw.bm_box(bm, (x + 0.052, (by0 + by1) * 0.5, fz), (0.090, by1 - by0, 0.42), mat=0, bevel=0.008, segs=2, uv_scale=2.0)
        gw.bm_box(bm, (x + 0.345, (by0 + by1) * 0.5, fz), (0.070, by1 - by0, 0.42), mat=0, bevel=0.008, segs=2, uv_scale=2.0)
        for sgn_z in (-1.0, 1.0):
            gw.bm_box(bm, (x + 0.20, (by0 + by1) * 0.5, fz + sgn_z * 0.175), (0.28, by1 - by0, 0.070), mat=0, bevel=0.008, segs=2, uv_scale=2.0)
        # Sunken basin bottom floor (recessed 3.8 cm below rim)
        gw.bm_box(bm, (x + 0.20, by0 + 0.014, fz), (0.25, 0.028, 0.30), mat=0, uv_scale=2.0)
        # Dark recessed circular drain grate with radial slots
        gw.bm_cyl(bm, (x + 0.195, by0 + 0.026, fz), (x + 0.195, by0 + 0.031, fz), 0.036, mat=2, segs=20)
        gw.bm_cyl(bm, (x + 0.195, by0 + 0.029, fz), (x + 0.195, by0 + 0.032, fz), 0.039, mat=1, segs=20, cap=False)
        for k in range(4):
            a = k * math.pi / 4.0
            gw.bm_box(bm, (x + 0.195, by0 + 0.0315, fz), (0.064, 0.002, 0.004), mat=1, rot=Matrix.Rotation(a, 3, "Z"), uv_scale=1.0)
        # Chrome arched bubbler spout with protective mouthguard hood & escutcheon base
        gw.bm_cyl(bm, (x + 0.320, by1 - 0.004, fz + 0.075), (x + 0.320, by1 + 0.014, fz + 0.075), 0.022, mat=1, segs=16)
        gw.bm_cyl(bm, (x + 0.320, by1 + 0.014, fz + 0.075), (x + 0.285, by1 + 0.056, fz + 0.055), 0.009, mat=1, segs=12)
        gw.bm_box(bm, (x + 0.304, by1 + 0.052, fz + 0.065), (0.036, 0.024, 0.026), mat=1, bevel=0.006, segs=2, uv_scale=1.0)
        # Wide front Elkay stainless push-bar actuator + side push-pad
        gw.bm_box(bm, (x + 0.382, by0 + 0.030, fz), (0.014, 0.038, 0.22), mat=1, bevel=0.003, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (x + 0.31, by0 + 0.030, fz - 0.212), (0.09, 0.032, 0.012), mat=1, bevel=0.003, segs=1, uv_scale=1.0)
        # Louvered charcoal/slate wall-hung refrigeration cabinet below basin + exposed chrome P-trap
        gw.bm_box(bm, (x + 0.18, 0.67, fz), (0.34, 0.42, 0.38), mat=3, bevel=0.010, segs=2, uv_scale=1.0)
        for sgn_z in (-1.0, 1.0):
            for li in range(6):
                gw.bm_box(bm, (x + 0.18, 0.54 + li * 0.038, fz + sgn_z * 0.191), (0.20, 0.012, 0.004), mat=2, uv_scale=1.0)
        gw.bm_cyl(bm, (x + 0.16, 0.38, fz), (x + 0.16, 0.47, fz), 0.018, mat=1, segs=12)
        gw.bm_cyl(bm, (x + 0.0, 0.38, fz), (x + 0.16, 0.38, fz), 0.018, mat=1, segs=12)

    fo = pc.bm_obj("plant_entrance_drinking_fountain", fountain,
                   [m["thermos_steel"], m["chrome"], m["rubber_black"], m["paint"], m["fountain_splash"]],
                   parent=root, smooth_angle=40)
    pc.tint(fo, pc.hexc("#585d61"))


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
    # Two break tables neatly flanking the open central All-Hands gathering floor (z = -8.6..-6.0):
    # south table (-3.65, -5.18) and north table (-4.55, -9.42, visible straight through BREAK_WIN).
    tbl_spots = ((-3.65, -5.18), (-4.55, -9.42))

    def tables(bm):
        for (tx, tz) in tbl_spots:
            gw.bm_box(bm, (tx, 0.735, tz), (1.64, 0.03, 0.72), bevel=0.01, segs=1, uv_scale=1.0)

    t = pc.bm_obj("plant_brk_tables", tables, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(t, pc.hexc("#b8ad94"))

    def legs(bm):
        for (tx, tz) in tbl_spots:
            for dx in (-0.72, 0.72):
                for dz in (-0.28, 0.28):
                    gw.bm_cyl(bm, (tx + dx, 0.0, tz + dz), (tx + dx, 0.72, tz + dz), 0.014, segs=8)
        for (tx, tz) in tbl_spots:
            for k, dx in enumerate((-0.48, 0.0, 0.48)):
                # Chair backrest is at local +z: yaw=0 puts backrest on +z (south outer edge), yaw=pi on -z (north outer edge).
                chair(bm, tx + dx, tz + 0.48, 0.0)
                if k != 1:
                    chair(bm, tx + dx, tz - 0.48, math.pi)

    lg = pc.bm_obj("plant_brk_frames", legs, [m["steel"]], parent=root, smooth_angle=40)
    pc.tint(lg, (0.75, 0.75, 0.75))

    def seats(bm):
        for (tx, tz) in tbl_spots:
            for k, dx in enumerate((-0.48, 0.0, 0.48)):
                for side in ((1, 0.0), (-1, math.pi)) if k != 1 else ((1, 0.0),):
                    sgn, yaw = side
                    cz = tz + sgn * 0.48
                    gw.bm_box(bm, (tx + dx, 0.455, cz), (0.42, 0.03, 0.38), bevel=0.01, segs=1, uv_scale=1.0)
                    gw.bm_box(bm, (tx + dx, 0.72, cz + sgn * 0.22), (0.40, 0.26, 0.025), bevel=0.01, segs=1, uv_scale=1.0)

    st = pc.bm_obj("plant_brk_seats", seats, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(st, pc.hexc("#3f5d78"))

    # Soda & snack vending machines cleanly parked against the south side wall (facing -z into the room),
    # with deep dark recessed product shelves, silver spiral vending coils, varied snack-bag textures, subtle glossy glass,
    # and a retro backlit COLD DRINKS soda machine (zero glowing rainbow domino blocks!).
    def vend(bm):
        # mat 0: dark charcoal steel cabinet, mat 1: silver chrome coils & trim rails, mat 2: dark rubber delivery flap & coin bezel
        vx_sn = -6.85
        # Deep recessed cabinet back + perimeter bezel + right-side coin/keypad column
        gw.bm_box(bm, (vx_sn, 0.915, z0 - 0.30), (0.92, 1.83, 0.56), mat=0, bevel=0.012, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (vx_sn - 0.36, 0.915, z0 - 0.72), (0.20, 1.83, 0.30), mat=0, bevel=0.008, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (vx_sn + 0.42, 0.915, z0 - 0.72), (0.08, 1.83, 0.30), mat=0, bevel=0.008, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (vx_sn, 1.77, z0 - 0.72), (0.92, 0.12, 0.30), mat=0, bevel=0.008, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (vx_sn, 0.25, z0 - 0.72), (0.92, 0.50, 0.30), mat=0, bevel=0.008, segs=1, uv_scale=1.0)
        # Recessed push-in delivery bin flap & brushed trim frame around the glass window
        gw.bm_box(bm, (vx_sn + 0.06, 0.28, z0 - 0.86), (0.60, 0.22, 0.03), mat=2, bevel=0.005, segs=1, uv_scale=1.0)
        for dy_f in (0.50, 1.71):
            gw.bm_box(bm, (vx_sn + 0.06, dy_f, z0 - 0.87), (0.66, 0.018, 0.018), mat=1, uv_scale=1.0)
        for dx_f in (-0.26, 0.38):
            gw.bm_box(bm, (vx_sn + dx_f, 1.105, z0 - 0.87), (0.018, 1.22, 0.018), mat=1, uv_scale=1.0)
        # Right-side coin/bill acceptor bezel & metal keypad buttons
        gw.bm_box(bm, (vx_sn - 0.36, 1.22, z0 - 0.874), (0.12, 0.28, 0.014), mat=2, bevel=0.003, segs=1, uv_scale=1.0)
        for kr in range(4):
            for kc in range(3):
                gw.bm_box(bm, (vx_sn - 0.39 + kc * 0.028, 1.00 - kr * 0.026, z0 - 0.875), (0.018, 0.018, 0.008), mat=1, uv_scale=1.0)
        # 6 dark recessed metal product shelves + silver helical spiral vending coils in every column!
        for r in range(6):
            sy = 0.55 + r * 0.19
            gw.bm_box(bm, (vx_sn + 0.06, sy, z0 - 0.70), (0.62, 0.012, 0.24), mat=2, uv_scale=1.0)
            gw.bm_box(bm, (vx_sn + 0.06, sy - 0.008, z0 - 0.822), (0.62, 0.018, 0.006), mat=1, uv_scale=1.0)
            for c_i in range(6):
                cx_s = -7.05 + c_i * 0.100
                # Helical spiral wire coil running from back of tray toward front glass
                coil_pts = []
                for step in range(22):
                    t = step / 21.0
                    ang = t * 3.2 * 2.0 * math.pi
                    coil_pts.append((cx_s + 0.022 * math.cos(ang), sy + 0.032 + 0.022 * math.sin(ang), z0 - 0.62 - t * 0.185))
                gw.bm_tube(bm, coil_pts, 0.0026, mat=1, segs=4)

        # Cold drinks soda machine (-5.80): full cabinet + room-facing (+x) recessed coin/bill/selection bezel
        # + deep recessed bottom dispenser chute with angled push flap and brushed stainless trim!
        vx_dk = -5.80
        gw.bm_box(bm, (vx_dk, 0.915, z0 - 0.45), (0.92, 1.83, 0.86), mat=0, bevel=0.012, segs=1, uv_scale=1.0)
        # Room-facing (+x = -5.46) recessed control bezel housing framed in brushed chrome rails.
        bx_c = vx_dk + 0.34
        gw.bm_box(bm, (bx_c, 1.14, z0 - 0.888), (0.175, 1.18, 0.028), mat=2, bevel=0.004, segs=1, uv_scale=1.0)
        for dx_r in (-0.088, 0.088):
            gw.bm_box(bm, (bx_c + dx_r, 1.14, z0 - 0.902), (0.012, 1.19, 0.012), mat=1, uv_scale=1.0)
        for dy_r in (0.55, 1.73):
            gw.bm_box(bm, (bx_c, dy_r, z0 - 0.902), (0.188, 0.012, 0.012), mat=1, uv_scale=1.0)
        # Recessed dollar bill acceptor slot (y = 1.54) with brushed steel insertion lip & coin-return scoop (y = 0.67).
        gw.bm_box(bm, (bx_c, 1.54, z0 - 0.904), (0.120, 0.095, 0.014), mat=0, bevel=0.002, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (bx_c, 1.535, z0 - 0.912), (0.092, 0.018, 0.008), mat=1, uv_scale=1.0)
        gw.bm_box(bm, (bx_c, 1.535, z0 - 0.915), (0.072, 0.007, 0.006), mat=2, uv_scale=1.0)
        # Vertical chrome coin insertion slot + red/chrome coin-return push button (y = 1.40).
        gw.bm_box(bm, (bx_c - 0.025, 1.40, z0 - 0.904), (0.042, 0.082, 0.014), mat=1, bevel=0.002, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (bx_c - 0.025, 1.40, z0 - 0.912), (0.008, 0.042, 0.006), mat=2, uv_scale=1.0)
        gw.bm_box(bm, (bx_c + 0.036, 1.40, z0 - 0.906), (0.032, 0.032, 0.016), mat=1, bevel=0.003, segs=1, uv_scale=1.0)
        # Recessed coin-return scoop pocket at bottom of control strip (y = 0.67).
        gw.bm_box(bm, (bx_c, 0.67, z0 - 0.896), (0.118, 0.115, 0.022), mat=0, bevel=0.003, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (bx_c, 0.615, z0 - 0.906), (0.118, 0.016, 0.018), mat=1, uv_scale=1.0)
        # 6 sculpted tactile selection push-buttons down the room-facing column with chrome divider bars (y = 1.27..0.84).
        for bi in range(6):
            by_b = 1.275 - bi * 0.082
            gw.bm_box(bm, (bx_c, by_b, z0 - 0.906), (0.128, 0.056, 0.018), mat=1, bevel=0.003, segs=1, uv_scale=1.0)
            gw.bm_box(bm, (bx_c + 0.038, by_b, z0 - 0.916), (0.036, 0.036, 0.008), mat=2, bevel=0.002, segs=1, uv_scale=1.0)
        # Deep recessed bottom can-dispenser chute bay (x = -6.18..-5.58, y = 0.14..0.44) with chrome hood & tilted delivery flap.
        cx_ch = vx_dk - 0.08
        gw.bm_box(bm, (cx_ch, 0.29, z0 - 0.880), (0.62, 0.30, 0.044), mat=2, bevel=0.004, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (cx_ch, 0.442, z0 - 0.896), (0.64, 0.022, 0.032), mat=1, bevel=0.003, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (cx_ch, 0.140, z0 - 0.896), (0.64, 0.022, 0.032), mat=1, bevel=0.003, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (cx_ch, 0.29, z0 - 0.894), (0.56, 0.20, 0.014), mat=0,
                  rot=Matrix.Rotation(math.radians(12.0), 3, "X"), bevel=0.003, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (cx_ch, 0.22, z0 - 0.904), (0.46, 0.016, 0.010), mat=1, uv_scale=1.0)

    v = pc.bm_obj("plant_brk_vending", vend, [m["paint"], m["chrome"], m["rubber_black"]], parent=root, smooth_angle=None)
    pc.tint(v, pc.hexc("#24272b"))

    def vend_faces(bm):
        # mat 0: subtle warm recessed interior light strip & backlit price/selection accents, mat 1: glossy glass, mat 2: COLD DRINKS marquee
        uv = bm.loops.layers.uv.verify()
        gw.bm_box(bm, (-6.79, 1.695, z0 - 0.77), (0.58, 0.022, 0.04), mat=0, uv_scale=1.0)
        gw.bm_box(bm, (-7.21, 1.30, z0 - 0.883), (0.088, 0.036, 0.006), mat=0, uv_scale=1.0)
        gw.bm_box(bm, (-6.79, 1.105, z0 - 0.866), (0.64, 1.21, 0.006), mat=1, uv_scale=1.0)
        # Backlit digital price window & subtle backlit drink-flavor button strips on room-facing soda control column.
        bx_c = -5.80 + 0.34
        gw.bm_box(bm, (bx_c, 1.645, z0 - 0.905), (0.096, 0.034, 0.006), mat=0, uv_scale=1.0)
        for bi in range(6):
            by_b = 1.275 - bi * 0.082
            gw.bm_box(bm, (bx_c - 0.022, by_b, z0 - 0.916), (0.068, 0.034, 0.005), mat=0, uv_scale=1.0)
        # Backlit COLD DRINKS soda machine front graphic cleanly left of the room-facing control bezel!
        sx0, sx1, sy0, sy1, sz_f = -6.20, -5.58, 0.49, 1.77, z0 - 0.888
        f = pc.bm_quad(bm, (sx1, sy0, sz_f), (sx0, sy0, sz_f), (sx0, sy1, sz_f), (sx1, sy1, sz_f), mat=2)
        for lp, (uu, vv) in zip(f.loops, ((0.505, 0.005), (0.995, 0.005), (0.995, 0.995), (0.505, 0.995))):
            lp[uv].uv = (uu, vv)

    pc.bm_obj("plant_brk_vending_glow", vend_faces, [m["vend_glow"], m["glass"], m["vend_soda"]], parent=root, smooth_angle=None)

    def snacks(bm):
        # Varied realistic snack bags & candy packs nestled behind the glass & inside the silver spiral coils.
        uv = bm.loops.layers.uv.verify()
        rng_sn = np.random.default_rng(1994)
        for r in range(6):
            sy = 0.55 + r * 0.19
            for c_i in range(6):
                # Leave 3 authentic sold-out slots empty so the machine feels lived-in.
                if (r, c_i) in ((1, 4), (3, 1), (5, 3)):
                    continue
                cx_s = -7.05 + c_i * 0.100 + float(rng_sn.uniform(-0.004, 0.004))
                # Upper rows = taller chip/pretzel bags; lower rows = compact candy bars & cracker packs.
                is_bag = r >= 2
                pw = 0.072 if is_bag else 0.066
                ph = 0.128 if is_bag else 0.096
                pd = 0.028 if is_bag else 0.020
                pz = z0 - 0.745 - float(rng_sn.uniform(0.0, 0.035))
                tilt = Matrix.Rotation(math.radians(float(rng_sn.uniform(-7.0, 7.0))), 3, "X")
                fs = gw.bm_box(bm, (cx_s, sy + ph * 0.5 + 0.008, pz), (pw, ph, pd), bevel=0.005, segs=1, rot=tilt, uv_scale=1.0)
                # Map front/all faces onto one of the 12 snack-art cells in the left half of vending_atlas_image().
                cell_idx = (r * 3 + c_i + (r % 2)) % 12
                ci, ri = cell_idx % 3, cell_idx // 3
                u0, u1 = (ci / 3.0) * 0.5 + 0.008, ((ci + 1) / 3.0) * 0.5 - 0.008
                v1, v0 = 1.0 - (ri / 4.0) - 0.008, 1.0 - ((ri + 1) / 4.0) + 0.008
                for f in fs:
                    for lp in f.loops:
                        co = lp.vert.co
                        fu = np.clip((co.x - (cx_s - pw * 0.5)) / max(pw, 1e-4), 0.0, 1.0)
                        fv = np.clip((co.z - (sy + 0.008)) / max(ph, 1e-4), 0.0, 1.0)
                        lp[uv].uv = (u0 + (1.0 - fu) * (u1 - u0), v0 + fv * (v1 - v0))

    pc.bm_obj("plant_brk_snacks", snacks, [m["vend_snacks"]], parent=root, smooth_angle=35)

    def counter(bm):
        gw.bm_box(bm, (-3.4, 0.45, z1 + 0.32), (2.4, 0.9, 0.6), uv_scale=1.0)
        gw.bm_box(bm, (-3.4, 0.915, z1 + 0.32), (2.44, 0.03, 0.64), uv_scale=1.0)
        # The sink cabinet's doors and the drawer line.
        for dx in (-0.6, 0.0, 0.6):
            gw.bm_box(bm, (-3.4 + dx, 0.42, z1 + 0.625), (0.58, 0.7, 0.012), bevel=0.004, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (-1.6, 0.85, z1 + 0.37), (0.75, 1.7, 0.7), bevel=0.02, segs=1, uv_scale=1.0)        # refrigerator

    ct = pc.bm_obj("plant_brk_counter", counter, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(ct, pc.hexc("#d8d2c2"))
    # Scale vintage_microwave to true 1990s countertop scale (~0.54 m wide) so canisters & mugs sit completely clear!
    mw_obj = gw.import_ph_model("vintage_microwave", "plant_brk_microwave", res="1k", tex_size=512, parent=root, loc=(-4.24, 0.93, z1 + 0.32), yaw_deg=0.0)
    mw_obj.scale = (0.72, 0.72, 0.72)
    box = gw.import_ph_model("cardboard_box_01", "plant_brk_box_on_fridge", res="1k", tex_size=512, parent=root, loc=(-1.55, 1.7, z1 + 0.4), yaw_deg=8.0)

    # Digital green LED clock display aligned cleanly inside the microwave's upper-right recessed display window.
    bpy.context.view_layer.update()
    mw_pts = []
    for o in [mw_obj] + list(mw_obj.children_recursive):
        if o.type == "MESH":
            for c_pt in o.bound_box:
                w = o.matrix_world @ Vector(c_pt)
                mw_pts.append((w.x, w.z, -w.y))  # glTF (x, y, z)
    if mw_pts:
        mw_arr = np.array(mw_pts, dtype=np.float32)
        mw_x0, mw_x1 = float(mw_arr[:, 0].min()), float(mw_arr[:, 0].max())
        mw_y0, mw_y1 = float(mw_arr[:, 1].min()), float(mw_arr[:, 1].max())
        mw_z1 = float(mw_arr[:, 2].max())
        clk_x = mw_x0 + (mw_x1 - mw_x0) * 0.855
        clk_y = mw_y0 + (mw_y1 - mw_y0) * 0.815
        clk_z = mw_z1 + 0.002

        def mw_clk_bezel(bm):
            gw.bm_box(bm, (clk_x, clk_y, clk_z), (0.068, 0.028, 0.004), uv_scale=1.0)

        pc.bm_obj("plant_brk_microwave_clock_bezel", mw_clk_bezel, [m["rubber_black"]], parent=root, smooth_angle=None)
        pc.text_object("plant_brk_microwave_clock", "5:48", 0.020, m["led_green"], (clk_x, clk_y - 0.007, clk_z + 0.0028),
                       (1, 0, 0), (0, 1, 0), depth=0.0005, parent=root)

    # Bunn-style commercial stainless & black break-room coffee brewer + refrigerator handles.
    def coffee(bm):
        # mat 0: matte black brew head/warmer trim/fridge handles, mat 1: brushed stainless Bunn reservoir & deck, mat 2: glowing red power rocker
        cx, cz = -3.35, z1 + 0.30
        gw.bm_box(bm, (cx, 0.952, cz + 0.01), (0.22, 0.044, 0.27), mat=1, bevel=0.006, segs=1, uv_scale=1.8)       # stainless warmer base
        gw.bm_cyl(bm, (cx, 0.974, cz + 0.06), (cx, 0.980, cz + 0.06), 0.068, mat=0, segs=20)                        # black hotplate ring
        gw.bm_box(bm, (cx, 1.155, cz - 0.085), (0.21, 0.38, 0.11), mat=1, bevel=0.008, segs=1, uv_scale=1.8)        # stainless water tower
        gw.bm_box(bm, (cx, 1.315, cz + 0.005), (0.215, 0.072, 0.25), mat=1, bevel=0.008, segs=1, uv_scale=1.8)      # upper brew hood
        gw.bm_cyl(bm, (cx, 1.245, cz + 0.06), (cx, 1.285, cz + 0.06), 0.056, mat=0, segs=18)                        # black brew funnel basket
        gw.bm_box(bm, (cx, 1.262, cz + 0.125), (0.020, 0.018, 0.036), mat=0, bevel=0.003, segs=1, uv_scale=1.0)     # funnel pull tab
        gw.bm_box(bm, (cx - 0.072, 0.955, cz + 0.146), (0.016, 0.012, 0.006), mat=2, uv_scale=1.0)                  # red warmer switch
        # Fridge: freezer and fresh-food doors, long handles.
        fz = z1 + 0.72
        gw.bm_box(bm, (-1.6, 1.24, fz + 0.004), (0.74, 0.012, 0.008), mat=0, uv_scale=1.0)
        for (y0, y1) in ((1.3, 1.62), (0.55, 1.18)):
            gw.bm_cyl(bm, (-1.3, y0, fz + 0.04), (-1.3, y1, fz + 0.04), 0.012, mat=0, segs=8)
            gw.bm_box(bm, (-1.3, y0, fz + 0.02), (0.02, 0.02, 0.04), mat=0, uv_scale=1.0)
            gw.bm_box(bm, (-1.3, y1, fz + 0.02), (0.02, 0.02, 0.04), mat=0, uv_scale=1.0)

    pc.bm_obj("plant_brk_appliances", coffee, [m["rubber_black"], m["thermos_steel"], m["exit"]], parent=root, smooth_angle=35)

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
        # Brewed coffee liquid & black pouring handle inside/on the carafe
        gw.bm_lathe(bm, (cx, 0.982, cz + 0.06), (0, 1, 0), [(0.0, 0.0), (0.062, 0.0), (0.070, 0.065), (0.065, 0.090), (0.0, 0.090)], segs=16)
        gw.bm_box(bm, (cx, 1.075, cz + 0.145), (0.018, 0.085, 0.026), bevel=0.004, segs=1, uv_scale=1.0)

    wp = pc.bm_obj("plant_brk_coffee_body", warmer_plastic, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(wp, pc.hexc("#1b130e"))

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

    # Utility trash bin with draped dark liner tucked neatly between the north break counters (x = -4.96).
    pc.bm_obj("plant_brk_trash_can", lambda bm: trash_can_with_liner(bm, -4.96, z1 + 0.36),
              [m["trash_bin"], m["liner_bag"]], parent=root, smooth_angle=45)

    # Lived-in 1995 west-north Break Counter dressing the bare right cinderblock wall visible in the All-Hands shot
    # (x = -7.08..-5.32, z = z1..z1+0.56 = -11.0..-10.44: 100% clear of chair stack at -7.55, north table/chairs z >= -10.12,
    # and all-hands standing crowd z >= -8.65!): lower cabinet + countertop, Mr. Coffee glass carafe brewer,
    # nested stack of styrofoam cups, 1995 beige countertop microwave, and framed OSHA/plant safety poster above!
    def west_break_counter(bm):
        # mat 0: warm putty-beige cabinet & microwave shell, mat 1: speckled laminate countertop & dark toe-kick/trim,
        # mat 2: white porcelain/styrofoam cups & brewer shell, mat 3: charcoal rubber/hotplate/microwave window/coffee liquid,
        # mat 4: brushed chrome pulls & brewer trim, mat 5: glowing red brewer switch, mat 6: glowing green microwave clock LED,
        # mat 7: clear glass carafe, mat 8: dark wood/cocoa coffee carafe liquid
        cx0, cx1 = -7.08, -5.32
        cxc = (cx0 + cx1) * 0.5
        cw = cx1 - cx0
        # Recessed dark kick base + cabinet carcass + 3 raised cabinet doors + 3 upper drawers with chrome pulls.
        gw.bm_box(bm, (cxc, 0.045, z1 + 0.25), (cw - 0.04, 0.09, 0.50), mat=3, uv_scale=1.0)
        gw.bm_box(bm, (cxc, 0.495, z1 + 0.27), (cw, 0.81, 0.54), mat=0, bevel=0.006, segs=1, uv_scale=1.0)
        for dx_d in (-0.56, 0.0, 0.56):
            gw.bm_box(bm, (cxc + dx_d, 0.41, z1 + 0.545), (0.52, 0.56, 0.016), mat=0, bevel=0.004, segs=1, uv_scale=1.0)
            gw.bm_box(bm, (cxc + dx_d, 0.785, z1 + 0.545), (0.52, 0.145, 0.016), mat=0, bevel=0.004, segs=1, uv_scale=1.0)
            gw.bm_box(bm, (cxc + dx_d + 0.20, 0.58, z1 + 0.564), (0.014, 0.095, 0.016), mat=4, bevel=0.002, segs=1, uv_scale=1.0)
            gw.bm_box(bm, (cxc + dx_d, 0.785, z1 + 0.564), (0.095, 0.014, 0.016), mat=4, bevel=0.002, segs=1, uv_scale=1.0)
        # Beveled laminated countertop + 9 cm rear backsplash lip flush against the north cinderblock wall.
        gw.bm_box(bm, (cxc, 0.915, z1 + 0.29), (cw + 0.04, 0.032, 0.58), mat=1, bevel=0.008, segs=1, uv_scale=1.5)
        gw.bm_box(bm, (cxc, 0.975, z1 + 0.012), (cw + 0.04, 0.090, 0.024), mat=1, bevel=0.003, segs=1, uv_scale=1.5)
        yt = 0.931

        # 1. Mr. Coffee-style 1995 drip coffee maker with glass carafe (x = -6.68, z = z1 + 0.30).
        mx, mz = -6.68, z1 + 0.30
        gw.bm_box(bm, (mx, yt + 0.022, mz + 0.01), (0.21, 0.044, 0.25), mat=2, bevel=0.008, segs=1, uv_scale=1.0)      # cream base
        gw.bm_cyl(bm, (mx, yt + 0.044, mz + 0.045), (mx, yt + 0.050, mz + 0.045), 0.068, mat=3, segs=20)               # black hotplate
        gw.bm_box(bm, (mx, yt + 0.185, mz - 0.075), (0.195, 0.32, 0.105), mat=2, bevel=0.010, segs=2, uv_scale=1.0)    # rear water tower
        gw.bm_box(bm, (mx, yt + 0.345, mz - 0.075), (0.20, 0.018, 0.112), mat=3, bevel=0.004, segs=1, uv_scale=1.0)    # charcoal flip lid
        gw.bm_box(bm, (mx, yt + 0.312, mz + 0.025), (0.195, 0.075, 0.185), mat=2, bevel=0.008, segs=1, uv_scale=1.0)   # brew head hood
        gw.bm_cyl(bm, (mx, yt + 0.235, mz + 0.045), (mx, yt + 0.278, mz + 0.045), 0.058, mat=3, segs=18)               # black filter basket
        gw.bm_box(bm, (mx - 0.075, yt + 0.024, mz + 0.136), (0.018, 0.012, 0.006), mat=5, uv_scale=1.0)                # red brew rocker LED
        # Dark brewed coffee liquid inside carafe + black carafe collar, lid & curved pouring handle.
        gw.bm_lathe(bm, (mx, yt + 0.052, mz + 0.045), (0, 1, 0), [
            (0.0, 0.0), (0.060, 0.0), (0.070, 0.048), (0.064, 0.088), (0.0, 0.088),
        ], mat=8, segs=18)
        gw.bm_lathe(bm, (mx, yt + 0.050, mz + 0.045), (0, 1, 0), [
            (0.062, 0.0), (0.073, 0.055), (0.068, 0.115), (0.054, 0.148),
        ], mat=7, segs=18)
        gw.bm_cyl(bm, (mx, yt + 0.194, mz + 0.045), (mx, yt + 0.214, mz + 0.045), 0.057, mat=3, segs=18)               # carafe lid & band
        gw.bm_box(bm, (mx + 0.076, yt + 0.136, mz + 0.058), (0.026, 0.095, 0.018), mat=3, bevel=0.005, segs=1, uv_scale=1.0)  # D-handle

        # 2. Tall nested stack of white styrofoam coffee cups + 2 upright ready cups + red coffee tin (x = -6.34..-6.16).
        for (sx_c, sz_c, cnt) in ((-6.36, z1 + 0.34, 12), (-6.24, z1 + 0.24, 7)):
            for ci in range(cnt):
                yc_i = yt + ci * 0.014
                gw.bm_lathe(bm, (sx_c, yc_i, sz_c), (0, 1, 0), [
                    (0.038, 0.0), (0.041, 0.002), (0.041, 0.006), (0.038, 0.008),
                    (0.034, 0.045), (0.029, 0.090), (0.0, 0.090),
                ], mat=2, segs=16)
        for (ux, uz) in ((-6.22, z1 + 0.42), (-6.12, z1 + 0.36)):
            gw.bm_lathe(bm, (ux, yt, uz), (0, 1, 0), [
                (0.0, 0.0), (0.028, 0.0), (0.037, 0.088), (0.040, 0.092), (0.036, 0.094), (0.033, 0.086), (0.025, 0.008), (0.0, 0.008),
            ], mat=2, segs=16)
        # Chrome napkin dispenser beside the cups.
        gw.bm_box(bm, (-6.42, yt + 0.068, z1 + 0.18), (0.10, 0.136, 0.082), mat=4, bevel=0.006, segs=1, uv_scale=1.0)

        # 3. Classic 1995 putty-beige countertop microwave (x = -5.72, z = z1 + 0.30, facing +z into room).
        wx, wz = -5.72, z1 + 0.30
        mw_w, mw_h, mw_d = 0.54, 0.32, 0.38
        # Four rubber feet + enameled putty-beige steel outer housing.
        for dx_f in (-0.21, 0.21):
            for dz_f in (-0.13, 0.13):
                gw.bm_cyl(bm, (wx + dx_f, yt, wz + dz_f), (wx + dx_f, yt + 0.012, wz + dz_f), 0.016, mat=3, segs=10)
        gw.bm_box(bm, (wx, yt + 0.012 + mw_h * 0.5, wz), (mw_w, mw_h, mw_d), mat=0, bevel=0.009, segs=2, uv_scale=1.0)
        # Front door bezel (left 72%) + smoked glass viewing window + vertical pull handle.
        zf_m = wz + mw_d * 0.5
        gw.bm_box(bm, (wx - 0.072, yt + 0.012 + mw_h * 0.5, zf_m + 0.008), (0.375, mw_h - 0.024, 0.018), mat=0, bevel=0.005, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (wx - 0.076, yt + 0.012 + mw_h * 0.5, zf_m + 0.018), (0.305, mw_h - 0.088, 0.006), mat=3, bevel=0.002, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (wx + 0.095, yt + 0.012 + mw_h * 0.5, zf_m + 0.028), (0.018, 0.195, 0.022), mat=3, bevel=0.004, segs=1, uv_scale=1.0)
        # Right-side charcoal membrane keypad panel + glowing green LED clock readout + push-open bar.
        gw.bm_box(bm, (wx + 0.192, yt + 0.012 + mw_h * 0.5, zf_m + 0.007), (0.125, mw_h - 0.028, 0.012), mat=3, bevel=0.003, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (wx + 0.192, yt + 0.265, zf_m + 0.014), (0.074, 0.026, 0.004), mat=6, uv_scale=1.0)
        for kr in range(4):
            for kc in range(3):
                gw.bm_box(bm, (wx + 0.164 + kc * 0.028, yt + 0.215 - kr * 0.026, zf_m + 0.014), (0.018, 0.016, 0.004), mat=2, uv_scale=1.0)
        gw.bm_box(bm, (wx + 0.192, yt + 0.056, zf_m + 0.016), (0.096, 0.036, 0.012), mat=0, bevel=0.003, segs=1, uv_scale=1.0)

    wbc = pc.bm_obj("plant_brk_west_counter", west_break_counter,
                    [m["paint"], m["plastic"], m["porcelain"], m["rubber_black"], m["chrome"], m["exit"], m["led_green"], m["glass"], m["plastic"]],
                    parent=root, smooth_angle=35)
    # Assign warm putty-beige to mat 0, speckled laminate tan to mat 1, dark coffee to mat 8.
    wbc_v = pc.world_verts(wbc)
    wbc_me = wbc.data
    wbc_c = np.ones((len(wbc_v), 3), dtype=np.float32)
    wbc_pal = {0: pc.hexc("#d6cfbe"), 1: pc.hexc("#b5ab96"), 8: pc.hexc("#1c110a")}
    for p_ in wbc_me.polygons:
        if p_.material_index in wbc_pal:
            wbc_c[list(p_.vertices)] = wbc_pal[p_.material_index]
    gw.set_vertex_colors(wbc_me, wbc_c)

    # Proper oscillating pedestal fan tucked cleanly near the NW corner beside the chair stack:
    # molded stand + chrome pole + 3D circular wire-cage safety grille + 4 curved pitched dark charcoal fan blades!
    def fan(bm):
        # mat 0: warm ivory/beige housing & base, mat 1: chrome pole & wire safety cage, mat 2: dark charcoal fan blades & controls
        x, z = x0 + 0.48, -9.55
        yc = 1.20
        # Weighted domed circular base + lower stand column + chrome telescoping upper pipe + switch collar
        gw.bm_lathe(bm, (x, 0.0, z), (0, 1, 0), [
            (0.0, 0.0), (0.21, 0.0), (0.21, 0.018), (0.18, 0.042), (0.06, 0.056), (0.032, 0.070), (0.0, 0.070),
        ], mat=0, segs=24)
        gw.bm_cyl(bm, (x, 0.06, z), (x, 0.74, z), 0.019, mat=0, segs=14)
        gw.bm_cyl(bm, (x, 0.72, z), (x, 1.13, z), 0.013, mat=1, segs=14)
        gw.bm_box(bm, (x + 0.012, 0.76, z), (0.048, 0.11, 0.052), mat=2, bevel=0.008, segs=1, uv_scale=1.0)
        # Rounded motor housing behind the cage + oscillation pull-knob + tilt neck knuckle
        gw.bm_box(bm, (x, 1.14, z), (0.055, 0.055, 0.048), mat=2, bevel=0.006, segs=1, uv_scale=1.0)
        gw.bm_lathe(bm, (x - 0.095, yc, z), (1, 0, 0), [
            (0.0, 0.0), (0.048, 0.008), (0.064, 0.038), (0.066, 0.115), (0.056, 0.155), (0.0, 0.165),
        ], mat=0, segs=20)
        gw.bm_cyl(bm, (x - 0.045, yc + 0.060, z), (x - 0.045, yc + 0.095, z), 0.009, mat=2, segs=10)

        # Circular 3D wire-cage safety grille centered at (x + 0.14, yc, z), facing +x into the break room.
        xc = x + 0.14
        r_cage = 0.225
        # Concentric circular wire rings on front dome & rear dome + heavier outer rim clamp ring
        ring_specs = (
            (xc + 0.055, 0.060, 0.0028),
            (xc + 0.052, 0.115, 0.0026),
            (xc + 0.045, 0.168, 0.0026),
            (xc + 0.032, 0.212, 0.0032),
            (xc + 0.005, r_cage, 0.0055),  # heavy outer perimeter rim ring
            (xc - 0.030, 0.205, 0.0028),
            (xc - 0.044, 0.150, 0.0026),
            (xc - 0.050, 0.095, 0.0026),
        )
        for rx_p, rad, wire_r in ring_specs:
            pts = [(rx_p, yc + rad * math.sin(2 * math.pi * i / 28), z + rad * math.cos(2 * math.pi * i / 28)) for i in range(29)]
            gw.bm_tube(bm, pts, wire_r, mat=1, segs=5)
        # 16 curved radial wire struts wrapping from back motor mount -> outer rim -> front center badge cap
        for k in range(16):
            a = k * (2.0 * math.pi / 16.0)
            sa, ca = math.sin(a), math.cos(a)
            strut = [
                (xc - 0.052, yc + 0.055 * sa, z + 0.055 * ca),
                (xc - 0.044, yc + 0.150 * sa, z + 0.150 * ca),
                (xc - 0.028, yc + 0.208 * sa, z + 0.208 * ca),
                (xc + 0.005, yc + r_cage * sa, z + r_cage * ca),
                (xc + 0.032, yc + 0.212 * sa, z + 0.212 * ca),
                (xc + 0.048, yc + 0.140 * sa, z + 0.140 * ca),
                (xc + 0.056, yc + 0.052 * sa, z + 0.052 * ca),
            ]
            gw.bm_tube(bm, strut, 0.0022, mat=1, segs=4)
        # Solid circular front safety grille center badge cap
        gw.bm_cyl(bm, (xc + 0.052, yc, z), (xc + 0.062, yc, z), 0.054, mat=0, segs=22)
        gw.bm_cyl(bm, (xc + 0.062, yc, z), (xc + 0.065, yc, z), 0.038, mat=2, segs=20)

        # Central blade spinner hub + 4 curved pitched dark charcoal fan blades inside the wire cage!
        gw.bm_lathe(bm, (xc - 0.015, yc, z), (1, 0, 0), [
            (0.0, 0.0), (0.042, 0.0), (0.040, 0.025), (0.026, 0.042), (0.0, 0.048),
        ], mat=2, segs=18)
        for bi in range(4):
            ang0 = bi * (math.pi * 0.5) + 0.35
            # Build a smooth 5-station curved pitched airfoil fan blade from r = 0.038 to r = 0.198
            stations = [
                (0.038, 0.020, 0.34, 0.005),
                (0.082, 0.044, 0.42, 0.005),
                (0.130, 0.062, 0.46, 0.004),
                (0.172, 0.068, 0.44, 0.0035),
                (0.198, 0.046, 0.40, 0.003),
            ]
            rings = []
            for rr, half_w, pitch, thick in stations:
                ca_b, sa_b = math.cos(ang0), math.sin(ang0)
                # Local radial vector u_rad = (0, sa_b, ca_b), tangent u_tan = (0, ca_b, -sa_b), axial u_ax = (1, 0, 0)
                cp, sp = math.cos(pitch), math.sin(pitch)
                pts_r = []
                for (dw, dt) in ((-half_w, -thick * 0.5), (half_w, -thick * 0.5), (half_w, thick * 0.5), (-half_w, thick * 0.5)):
                    # Apply pitch rotation in (tan, ax) plane + subtle forward sweep curve
                    px = xc + dw * sp + dt * cp + (rr - 0.038) * 0.04
                    ptan = dw * cp - dt * sp + 0.012 * ((rr / 0.198) ** 2)
                    py = yc + rr * sa_b + ptan * ca_b
                    pz = z + rr * ca_b - ptan * sa_b
                    pts_r.append(bm.verts.new(gw.g2b(px, py, pz)))
                rings.append(pts_r)
            for r0, r1 in zip(rings[:-1], rings[1:]):
                for side_i in range(4):
                    jn = (side_i + 1) % 4
                    f = bm.faces.new((r0[side_i], r0[jn], r1[jn], r1[side_i]))
                    f.material_index = 2
                    f.smooth = True
            f_tip = bm.faces.new(rings[-1])
            f_tip.material_index = 2
            f_tip.smooth = True

    fn = pc.bm_obj("plant_brk_fan", fan, [m["paint"], m["chrome"], m["rubber_black"]], parent=root, smooth_angle=42)
    pc.tint(fn, pc.hexc("#d2cbb8"))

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

    # Lived-in coffee station props on the north counter (clear of existing mugs, sink, microwave, and coffee maker):
    # nested styrofoam cup stacks, sugar & creamer canisters, red coffee tin, wooden stir-stick jar, and napkin holder.
    def coffee_station_props(bm):
        # mat 0: white styrofoam/porcelain, mat 1: prop_atlas_gloss (canister labels), mat 2: chrome lids/napkin holder,
        # mat 3: red plastic/tin lids, mat 4: natural oak/wood stir sticks, mat 5: dark black tin lid
        y_c = 0.93
        # Nested styrofoam cup stacks (tapered inverted foam cups with crisp rolled rims)
        for (sx, sz, count) in ((-3.12, z1 + 0.24, 9), (-3.14, z1 + 0.44, 4)):
            for ci in range(count):
                yc_i = y_c + ci * 0.014
                gw.bm_lathe(bm, (sx, yc_i, sz), (0, 1, 0), [
                    (0.038, 0.0), (0.041, 0.002), (0.041, 0.006), (0.038, 0.008),
                    (0.034, 0.045), (0.029, 0.090), (0.0, 0.090),
                ], mat=0, segs=18)
        # Upright styrofoam cup ready beside the stack
        gw.bm_lathe(bm, (-3.00, y_c, z1 + 0.30), (0, 1, 0), [
            (0.0, 0.0), (0.028, 0.0), (0.037, 0.088), (0.040, 0.092), (0.036, 0.094), (0.033, 0.086), (0.025, 0.008), (0.0, 0.008),
        ], mat=0, segs=18)

        # Helper to wrap a cylindrical label strip facing +z (toward the break room & corridor window!)
        def cyl_label(cx, cz, y0, y1, r, rect_key):
            x0_r, y0_r, x1_r, y1_r = PROP_RECTS[rect_key]
            W, H = PROP_ATLAS_N
            u0, u1 = (x0_r + 1.5) / W, (x1_r - 1.5) / W
            v1, v0 = 1.0 - (y0_r + 1.5) / H, 1.0 - (y1_r - 1.5) / H
            uv = bm.loops.layers.uv.verify()
            n_seg = 12
            th0, th1 = math.pi * 0.12, math.pi * 0.88  # spans front +z arc
            cols = []
            for i in range(n_seg + 1):
                t = i / n_seg
                th = th1 - (th1 - th0) * t  # left (-x) to right (+x)
                cols.append((t, bm.verts.new(gw.g2b(cx + r * math.cos(th), y0, cz + r * math.sin(th))),
                             bm.verts.new(gw.g2b(cx + r * math.cos(th), y1, cz + r * math.sin(th)))))
            for (t0, b0, t0v), (t1, b1, t1v) in zip(cols, cols[1:]):
                f = bm.faces.new((b0, b1, t1v, t0v))
                f.material_index = 1
                f.smooth = True
                for lp, uvp in zip(f.loops, ((u0 + t0 * (u1 - u0), v0), (u0 + t1 * (u1 - u0), v0),
                                             (u0 + t1 * (u1 - u0), v1), (u0 + t0 * (u1 - u0), v1))):
                    lp[uv].uv = uvp
                gw.keep_winding(bm, [f])

        # Classic red Great Lakes coffee tin (-3.64, z1 + 0.22)
        cx_cf, cz_cf = -3.64, z1 + 0.22
        gw.bm_lathe(bm, (cx_cf, y_c, cz_cf), (0, 1, 0), [
            (0.0, 0.0), (0.056, 0.0), (0.058, 0.006), (0.058, 0.158), (0.060, 0.162), (0.0, 0.162),
        ], mat=3, segs=22)
        gw.bm_lathe(bm, (cx_cf, y_c + 0.160, cz_cf), (0, 1, 0), [
            (0.0, 0.0), (0.061, 0.0), (0.061, 0.014), (0.056, 0.016), (0.0, 0.016),
        ], mat=5, segs=22)
        cyl_label(cx_cf, cz_cf, y_c + 0.022, y_c + 0.140, 0.0592, "coffee_lbl")

        # Sugar pour canister (-3.53, z1 + 0.40) with chrome flip-spout dome lid
        cx_sg, cz_sg = -3.53, z1 + 0.40
        gw.bm_lathe(bm, (cx_sg, y_c, cz_sg), (0, 1, 0), [
            (0.0, 0.0), (0.034, 0.0), (0.036, 0.010), (0.036, 0.118), (0.031, 0.128), (0.0, 0.128),
        ], mat=0, segs=20)
        gw.bm_lathe(bm, (cx_sg, y_c + 0.126, cz_sg), (0, 1, 0), [
            (0.0, 0.0), (0.033, 0.0), (0.033, 0.012), (0.026, 0.024), (0.012, 0.028), (0.0, 0.028),
        ], mat=2, segs=18)
        cyl_label(cx_sg, cz_sg, y_c + 0.022, y_c + 0.104, 0.0370, "sugar_lbl")

        # Non-dairy powdered creamer tub (-3.78, z1 + 0.24) with red snap lid
        cx_cr, cz_cr = -3.78, z1 + 0.24
        gw.bm_lathe(bm, (cx_cr, y_c, cz_cr), (0, 1, 0), [
            (0.0, 0.0), (0.038, 0.0), (0.040, 0.010), (0.040, 0.142), (0.0, 0.142),
        ], mat=0, segs=20)
        gw.bm_lathe(bm, (cx_cr, y_c + 0.140, cz_cr), (0, 1, 0), [
            (0.0, 0.0), (0.043, 0.0), (0.043, 0.015), (0.038, 0.017), (0.0, 0.017),
        ], mat=3, segs=20)
        cyl_label(cx_cr, cz_cr, y_c + 0.024, y_c + 0.122, 0.0410, "creamer_lbl")

        # Ceramic stir-stick cup with fanned wooden stir sticks (-2.86, z1 + 0.34)
        cx_st, cz_st = -2.86, z1 + 0.34
        gw.bm_lathe(bm, (cx_st, y_c, cz_st), (0, 1, 0), [
            (0.0, 0.0), (0.026, 0.0), (0.029, 0.072), (0.024, 0.072), (0.021, 0.008), (0.0, 0.008),
        ], mat=0, segs=16)
        rng_st = np.random.default_rng(1997)
        for _ in range(14):
            a_st = float(rng_st.uniform(0.0, 2.0 * math.pi))
            r_st = float(rng_st.uniform(0.004, 0.018))
            gw.bm_cyl(bm, (cx_st + r_st * 0.4 * math.cos(a_st), y_c + 0.012, cz_st + r_st * 0.4 * math.sin(a_st)),
                      (cx_st + r_st * 1.45 * math.cos(a_st), y_c + 0.132 + float(rng_st.uniform(-0.008, 0.008)),
                       cz_st + r_st * 1.45 * math.sin(a_st)), 0.0022, mat=4, segs=5)

        # Chrome counter napkin dispenser with white napkins (-2.22, z1 + 0.28)
        gw.bm_box(bm, (-2.22, y_c + 0.070, z1 + 0.28), (0.105, 0.140, 0.088), mat=2, bevel=0.008, segs=2, uv_scale=1.0)
        gw.bm_box(bm, (-2.22, y_c + 0.074, z1 + 0.326), (0.076, 0.102, 0.006), mat=0, uv_scale=1.0)

    pc.bm_obj("plant_brk_coffee_station", coffee_station_props,
              [m["porcelain"], m["prop_atlas_gloss"], m["chrome"], m["ext_red"], m["oak_wood"], m["rubber_black"]],
              parent=root, smooth_angle=40)

    # Laminated BREAK ROOM SCHEDULE flyer on the north wall right above the coffee station (clearly visible through window!).
    def brk_schedule_flyer(bm):
        # mat 0: laminated prop_atlas_gloss, mat 1: brushed-steel corner mounting strip/clips
        wall_atlas_quad(bm, (-3.35, 1.68, z1), (0, 1), 0.36, 0.46, "break_sched", mat=0, off=0.006)
        for dx in (-0.15, 0.15):
            for dy in (-0.20, 0.20):
                gw.bm_cyl(bm, (-3.35 + dx, 1.68 + dy, z1 + 0.005), (-3.35 + dx, 1.68 + dy, z1 + 0.011), 0.006, mat=1, segs=10)

    pc.bm_obj("plant_brk_schedule_flyer", brk_schedule_flyer, [m["prop_atlas_gloss"], m["chrome"]], parent=root, smooth_angle=None)

    # Table props visible straight through the break room window and during the All-Hands meeting:
    # north table (-4.55, -9.42) has domed steel lunchbox, styrofoam cup, folded newspaper, salt/pepper & napkin dispenser;
    # south table (-3.65, -5.18) has red/white Playmate cooler lunchbox & styrofoam cup.
    def table_props(bm):
        # mat 0: dark blue-slate painted metal lunchbox, mat 1: chrome latches/handles/shaker tops,
        # mat 2: white styrofoam/cooler lid/napkins, mat 3: red cooler base, mat 4: prop_atlas (newspaper), mat 5: black handle grip
        yt = 0.750
        # North table (-4.55, -9.42): classic domed steel worker's lunchbox angled toward the window
        lx, lz = -4.05, -9.36
        rot_lb = Matrix.Rotation(math.radians(22), 3, "Z")
        gw.bm_box(bm, (lx, yt + 0.056, lz), (0.26, 0.112, 0.135), mat=0, bevel=0.008, segs=2, rot=rot_lb, uv_scale=1.0)
        ca_l, sa_l = math.cos(math.radians(22)), math.sin(math.radians(22))
        p0_d = (lx - 0.128 * ca_l, yt + 0.112, lz + 0.128 * sa_l)
        p1_d = (lx + 0.128 * ca_l, yt + 0.112, lz - 0.128 * sa_l)
        gw.bm_cyl(bm, p0_d, p1_d, 0.066, mat=0, segs=18)
        gw.bm_box(bm, (lx + 0.070 * sa_l, yt + 0.105, lz + 0.070 * ca_l), (0.026, 0.044, 0.012), mat=1, bevel=0.002, segs=1, rot=rot_lb, uv_scale=1.0)
        h_pts = [
            (lx - 0.060 * ca_l, yt + 0.175, lz + 0.060 * sa_l),
            (lx - 0.056 * ca_l, yt + 0.214, lz + 0.056 * sa_l),
            (lx + 0.056 * ca_l, yt + 0.214, lz - 0.056 * sa_l),
            (lx + 0.060 * ca_l, yt + 0.175, lz - 0.060 * sa_l),
        ]
        gw.bm_tube(bm, h_pts, 0.004, mat=1, segs=8)
        gw.bm_cyl(bm, (lx - 0.040 * ca_l, yt + 0.214, lz + 0.040 * sa_l), (lx + 0.040 * ca_l, yt + 0.214, lz - 0.040 * sa_l), 0.009, mat=5, segs=10)

        # Styrofoam coffee cup beside lunchbox (-4.32, -9.26)
        gw.bm_lathe(bm, (-4.32, yt, -9.26), (0, 1, 0), [
            (0.0, 0.0), (0.028, 0.0), (0.038, 0.090), (0.041, 0.094), (0.036, 0.095), (0.033, 0.086), (0.024, 0.008), (0.0, 0.008),
        ], mat=2, segs=18)

        # Folded Michigan newspaper on north table (-4.66, -9.32)
        nx_p, nz_p = -4.66, -9.32
        rot_np = Matrix.Rotation(math.radians(-12), 3, "Z")
        gw.bm_box(bm, (nx_p, yt + 0.005, nz_p), (0.31, 0.010, 0.24), mat=2, bevel=0.002, segs=1, rot=rot_np, uv_scale=1.0)
        c_n, s_n = math.cos(math.radians(-12)), math.sin(math.radians(-12))

        def np_pt(dx, dz):
            return (nx_p + dx * c_n - dz * s_n, yt + 0.0108, nz_p + dx * s_n + dz * c_n)

        atlas_quad(bm, np_pt(-0.15, 0.115), np_pt(0.15, 0.115), np_pt(0.15, -0.115), np_pt(-0.15, -0.115), "newspaper", mat=4)

        # North table chrome napkin holder & salt/pepper shakers (-4.96, -9.48)
        gw.bm_box(bm, (-4.96, yt + 0.068, -9.48), (0.10, 0.136, 0.082), mat=1, bevel=0.007, segs=2, uv_scale=1.0)
        for (sx_p, sz_p) in ((-5.08, -9.44), (-5.08, -9.53)):
            gw.bm_lathe(bm, (sx_p, yt, sz_p), (0, 1, 0), [(0.0, 0.0), (0.018, 0.0), (0.020, 0.066), (0.014, 0.072), (0.0, 0.072)], mat=2, segs=12)
            gw.bm_lathe(bm, (sx_p, yt + 0.068, sz_p), (0, 1, 0), [(0.0, 0.0), (0.016, 0.0), (0.015, 0.014), (0.0, 0.018)], mat=1, segs=12)

        # South table (-3.65, -5.18): iconic red & white Playmate-style tent-top cooler lunchbox + styrofoam cup
        ix, iz = -3.30, -5.16
        rot_ig = Matrix.Rotation(math.radians(-18), 3, "Z")
        gw.bm_box(bm, (ix, yt + 0.078, iz), (0.28, 0.156, 0.19), mat=3, bevel=0.014, segs=2, rot=rot_ig, uv_scale=1.0)
        gw.bm_box(bm, (ix, yt + 0.192, iz), (0.285, 0.084, 0.172), mat=2, bevel=0.018, segs=2, rot=rot_ig, uv_scale=1.0)
        gw.bm_box(bm, (ix, yt + 0.252, iz), (0.18, 0.024, 0.030), mat=2, bevel=0.006, segs=1, rot=rot_ig, uv_scale=1.0)
        gw.bm_lathe(bm, (-3.62, yt, -5.26), (0, 1, 0), [
            (0.0, 0.0), (0.028, 0.0), (0.038, 0.090), (0.041, 0.094), (0.036, 0.095), (0.033, 0.086), (0.024, 0.008), (0.0, 0.008),
        ], mat=2, segs=18)

    tp_o = pc.bm_obj("plant_brk_table_props", table_props,
                     [m["paint"], m["chrome"], m["porcelain"], m["ext_red"], m["prop_atlas"], m["rubber_black"]],
                     parent=root, smooth_angle=40)
    pc.tint(tp_o, pc.hexc("#385b82"))

    # West-wall framed break-room bulletin/safety board & round wall clock behind Glen's All-Hands stage (x = x0 = -8.0).
    def west_board(bm):
        # mat 0: pressed cork, mat 1: brushed stainless trim frame, mat 2: prop_atlas_gloss (OSHA + break schedule), mat 3: allhands_flyer
        bw, bh = 1.42, 0.88
        by, bz = 1.56, -7.60
        gw.bm_box(bm, (x0 + 0.012, by, bz), (0.024, bh, bw), mat=0, uv_scale=2.2)
        for dy in (-bh * 0.5, bh * 0.5):
            gw.bm_box(bm, (x0 + 0.018, by + dy, bz), (0.030, 0.028, bw + 0.028), mat=1, uv_scale=1.0)
        for dz in (-bw * 0.5, bw * 0.5):
            gw.bm_box(bm, (x0 + 0.018, by, bz + dz), (0.030, bh + 0.028, 0.028), mat=1, uv_scale=1.0)
        # Posted notices on the break-room west board (OSHA PPE, Break Room Schedule, and ALL-HANDS MEETING Break room flyer)
        wall_atlas_quad(bm, (x0 + 0.025, by + 0.14, bz + 0.36), (1, 0), 0.44, 0.32, "osha_ppe", mat=2, off=0.0015)
        wall_atlas_quad(bm, (x0 + 0.025, by - 0.02, bz - 0.38), (1, 0), 0.34, 0.44, "break_sched", mat=2, off=0.0015)
        # Copy of the ALL-HANDS MEETING (Break room) flyer pinned center-top on the break room board
        fx, fy, fz_b, fw, fh = x0 + 0.0265, by + 0.08, bz + 0.01, 0.22, 0.28
        f_ah = uv_quad(bm, (fx, fy - fh * 0.5, fz_b + fw * 0.5), (fx, fy - fh * 0.5, fz_b - fw * 0.5),
                       (fx, fy + fh * 0.5, fz_b - fw * 0.5), (fx, fy + fh * 0.5, fz_b + fw * 0.5))
        f_ah.material_index = 3

    pc.bm_obj("plant_brk_west_board", west_board,
              [m["cork"], m["thermos_steel"], m["prop_atlas_brk"], m["allhands_flyer_brk"]],
              parent=root, smooth_angle=None)

    # Dress bare Break Room cinderblock walls: framed MICHIGAN OSHA LABOR LAW poster (west wall left of board),
    # wooden 25-YEAR SAFETY AWARD plaque (west wall right of board), and mounted ABC fire extinguisher (north wall).
    def brk_wall_art(bm):
        # mat 0: dark aluminum frame, mat 1: varnished walnut/oak plaque wood, mat 2: wall_art atlas, mat 3: clear glazing
        uv = bm.loops.layers.uv.verify()
        # 1. Framed MICHIGAN OSHA LABOR LAW poster on west wall south of notice board (x0, 1.54, -5.95)
        py1, pz1, pw1, ph1 = 1.54, -5.95, 0.58, 0.72
        gw.bm_box(bm, (x0 + 0.010, py1, pz1), (0.020, ph1 + 0.036, pw1 + 0.036), mat=0, bevel=0.004, segs=1, uv_scale=1.0)
        f1 = pc.bm_quad(bm, (x0 + 0.0205, py1 - ph1 * 0.5, pz1 + pw1 * 0.5),
                        (x0 + 0.0205, py1 - ph1 * 0.5, pz1 - pw1 * 0.5),
                        (x0 + 0.0205, py1 + ph1 * 0.5, pz1 - pw1 * 0.5),
                        (x0 + 0.0205, py1 + ph1 * 0.5, pz1 + pw1 * 0.5), mat=2)
        for lp, (uu, vv) in zip(f1.loops, ((0.003, 0.004), (1.0 / 3.0 - 0.003, 0.004), (1.0 / 3.0 - 0.003, 0.996), (0.003, 0.996))):
            lp[uv].uv = (uu, vv)
        gw.bm_box(bm, (x0 + 0.022, py1, pz1), (0.002, ph1, pw1), mat=3, uv_scale=1.0)

        # 2. Beveled wooden 25-YEAR SAFETY AWARD plaque with brass plate on west wall north of board (x0, 1.60, -9.02)
        py2, pz2, pw2, ph2 = 1.60, -9.02, 0.42, 0.52
        gw.bm_box(bm, (x0 + 0.014, py2, pz2), (0.028, ph2 + 0.056, pw2 + 0.056), mat=1, bevel=0.010, segs=2, uv_scale=1.5)
        f2 = pc.bm_quad(bm, (x0 + 0.0285, py2 - ph2 * 0.5, pz2 + pw2 * 0.5),
                        (x0 + 0.0285, py2 - ph2 * 0.5, pz2 - pw2 * 0.5),
                        (x0 + 0.0285, py2 + ph2 * 0.5, pz2 - pw2 * 0.5),
                        (x0 + 0.0285, py2 + ph2 * 0.5, pz2 + pw2 * 0.5), mat=2)
        for lp, (uu, vv) in zip(f2.loops, ((1.0 / 3.0 + 0.003, 0.004), (2.0 / 3.0 - 0.003, 0.004), (2.0 / 3.0 - 0.003, 0.996), (1.0 / 3.0 + 0.003, 0.996))):
            lp[uv].uv = (uu, vv)

        # 3. Framed OSHA / Plant Safety Poster mounted cleanly on the right (north) cinderblock wall above the 1995 break counter!
        px3, py3, pw3, ph3 = -6.56, 1.66, 0.64, 0.78
        gw.bm_box(bm, (px3, py3, z1 + 0.010), (pw3 + 0.040, ph3 + 0.040, 0.020), mat=0, bevel=0.004, segs=1, uv_scale=1.0)
        f3 = pc.bm_quad(bm, (px3 - pw3 * 0.5, py3 - ph3 * 0.5, z1 + 0.0205),
                        (px3 + pw3 * 0.5, py3 - ph3 * 0.5, z1 + 0.0205),
                        (px3 + pw3 * 0.5, py3 + ph3 * 0.5, z1 + 0.0205),
                        (px3 - pw3 * 0.5, py3 + ph3 * 0.5, z1 + 0.0205), mat=2)
        for lp, (uu, vv) in zip(f3.loops, ((0.003, 0.004), (1.0 / 3.0 - 0.003, 0.004), (1.0 / 3.0 - 0.003, 0.996), (0.003, 0.996))):
            lp[uv].uv = (uu, vv)
        gw.bm_box(bm, (px3, py3, z1 + 0.022), (pw3, ph3, 0.002), mat=3, uv_scale=1.0)

    wa_o = pc.bm_obj("plant_brk_wall_art", brk_wall_art, [m["rubber_black"], m["oak_wood"], m["wall_art"], m["glass"]],
                     parent=root, smooth_angle=None)
    pc.tint(wa_o, pc.hexc("#583820"))

    # Lived-in 1995 Break Room south upper cinderblock wall dressing (true inner wall face is z_in = z0 - WALL_T = -4.40,
    # facing -z into the room; directly visible behind the South table in 23b and across the back wall in 20b; zero collision!):
    # 1. Framed Union/Safety cork bulletin board above the South table (-3.65, 1.72) with schedule & OSHA postings,
    # 2. Wall-mounted oak & chrome 5-hook coat rack strip (-1.98, 1.72) beside the Break Room doorway,
    # 3. Wall-mounted brushed-steel paper towel dispenser (-4.52, 1.62) with protruding folded white paper towel sheet.
    z_south_in = z0 - WALL_T

    def brk_south_wall_props(bm):
        # mat 0: warm oak wood frame & coat rail, mat 1: warm corkboard backing, mat 2: prop_atlas (schedule/OSHA),
        # mat 3: wall_art (Michigan OSHA poster), mat 4: brushed steel/chrome hooks & towel dispenser,
        # mat 5: white folded paper towel & memo sheet, mat 6: red/blue pushpins.
        uv = bm.loops.layers.uv.verify()
        # 1. Framed cork union/safety bulletin board centered above the South table (x = -3.65, y = 1.72, w = 1.24, h = 0.78).
        bx_b, by_b, bw_b, bh_b = -3.65, 1.72, 1.24, 0.78
        gw.bm_box(bm, (bx_b, by_b, z_south_in - 0.010), (bw_b, bh_b, 0.014), mat=1, uv_scale=2.0)
        for dy_f in (-bh_b * 0.5, bh_b * 0.5):
            gw.bm_box(bm, (bx_b, by_b + dy_f, z_south_in - 0.014), (bw_b + 0.056, 0.032, 0.028), mat=0, bevel=0.003, segs=1, uv_scale=1.0)
        for dx_f in (-bw_b * 0.5, bw_b * 0.5):
            gw.bm_box(bm, (bx_b + dx_f, by_b, z_south_in - 0.014), (0.032, bh_b + 0.056, 0.028), mat=0, bevel=0.003, segs=1, uv_scale=1.0)
        # Pinned Break Room Schedule (left) & OSHA/Union Notice (center-right) & Shift Memo (far-right).
        wall_atlas_quad(bm, (bx_b - 0.34, by_b + 0.02, z_south_in - 0.018), (0, -1), 0.34, 0.42, "break_sched", mat=2, off=0.0018)
        # Michigan OSHA poster pinned cleanly right of center (panel 0 of wall_art).
        ox0, ox1, oy0, oy1, oz_f = bx_b - 0.06, bx_b + 0.32, by_b - 0.24, by_b + 0.24, z_south_in - 0.020
        fo = pc.bm_quad(bm, (ox1, oy0, oz_f), (ox0, oy0, oz_f), (ox0, oy1, oz_f), (ox1, oy1, oz_f), mat=3)
        for lp, (uu, vv) in zip(fo.loops, ((0.003, 0.004), (1.0 / 3.0 - 0.003, 0.004), (1.0 / 3.0 - 0.003, 0.996), (0.003, 0.996))):
            lp[uv].uv = (uu, vv)
        # Small pinned union memo note cards on the far-right of the corkboard.
        gw.bm_box(bm, (bx_b + 0.46, by_b + 0.06, z_south_in - 0.019), (0.18, 0.24, 0.002), mat=5, uv_scale=1.0)
        gw.bm_box(bm, (bx_b + 0.46, by_b - 0.16, z_south_in - 0.019), (0.16, 0.14, 0.002), mat=5, uv_scale=1.0)
        for (px_p, py_p) in ((bx_b - 0.34, by_b + 0.21), (bx_b + 0.13, by_b + 0.22), (bx_b + 0.46, by_b + 0.16), (bx_b + 0.46, by_b - 0.10)):
            gw.bm_cyl(bm, (px_p, py_p, z_south_in - 0.020), (px_p, py_p, z_south_in - 0.030), 0.006, mat=6, segs=8)

        # 2. Wall-mounted oak & chrome 5-hook industrial coat rack strip (x = -1.98, y = 1.72, clear of doorway!).
        cx_r, cy_r = -1.98, 1.72
        gw.bm_box(bm, (cx_r, cy_r, z_south_in - 0.014), (0.86, 0.11, 0.024), mat=0, bevel=0.004, segs=1, uv_scale=1.0)
        for hk in range(5):
            hx = cx_r - 0.34 + hk * 0.17
            gw.bm_box(bm, (hx, cy_r, z_south_in - 0.028), (0.024, 0.044, 0.008), mat=4, uv_scale=1.0)
            gw.bm_tube(bm, [(hx, cy_r + 0.006, z_south_in - 0.030), (hx, cy_r + 0.016, z_south_in - 0.072), (hx, cy_r + 0.042, z_south_in - 0.082)], 0.0055, mat=4, segs=6)
            gw.bm_tube(bm, [(hx, cy_r - 0.012, z_south_in - 0.030), (hx, cy_r - 0.026, z_south_in - 0.056), (hx, cy_r - 0.010, z_south_in - 0.068)], 0.0048, mat=4, segs=6)

        # 3. Wall-mounted brushed stainless paper towel dispenser (x = -4.52, y = 1.62, clear of extinguisher at -4.96!).
        dx_t, dy_t = -4.52, 1.62
        gw.bm_box(bm, (dx_t, dy_t, z_south_in - 0.052), (0.28, 0.34, 0.104), mat=4, bevel=0.008, segs=2, uv_scale=1.0)
        gw.bm_box(bm, (dx_t, dy_t + 0.03, z_south_in - 0.106), (0.22, 0.018, 0.004), mat=0, uv_scale=1.0)
        gw.bm_box(bm, (dx_t, dy_t - 0.205, z_south_in - 0.054), (0.20, 0.075, 0.004), mat=5, uv_scale=1.0)

    swp = pc.bm_obj("plant_brk_south_wall_props", brk_south_wall_props,
                    [m["oak_wood"], m["cork"], m["prop_atlas"], m["wall_art"], m["chrome"], m["porcelain"], m["exit"]],
                    parent=root, smooth_angle=35)
    swp_me = swp.data
    swp_c = np.ones((len(swp_me.vertices), 3), dtype=np.float32)
    swp_pal = {0: pc.hexc("#5a3b22"), 1: pc.hexc("#8f6a46"), 5: pc.hexc("#ece8dc")}
    for p_ in swp_me.polygons:
        if p_.material_index in swp_pal:
            swp_c[list(p_.vertices)] = swp_pal[p_.material_index]
    gw.set_vertex_colors(swp_me, swp_c)

    # Mounted 10 lb ABC fire extinguisher cleanly on the true inner south Break Room wall (z_south_in = -4.40) beside the soda machine.
    ex_bx, ex_bz, ex_by0 = -4.96, z_south_in - 0.095, 0.94

    def brk_ext(bm):
        # mat 0: glossy fire red tank, mat 1: brass valve/handles, mat 2: black hose/bracket/horn
        gw.bm_lathe(bm, (ex_bx, ex_by0, ex_bz), (0, 1, 0), [
            (0.0, 0.0), (0.068, 0.0), (0.074, 0.014), (0.074, 0.385), (0.068, 0.415), (0.042, 0.452), (0.024, 0.466), (0.0, 0.466),
        ], mat=0, segs=26)
        gw.bm_cyl(bm, (ex_bx, ex_by0 + 0.465, ex_bz), (ex_bx, ex_by0 + 0.530, ex_bz), 0.021, mat=1, segs=14)
        gw.bm_box(bm, (ex_bx - 0.048, ex_by0 + 0.514, ex_bz), (0.105, 0.009, 0.020), mat=1, uv_scale=1.0)
        gw.bm_box(bm, (ex_bx - 0.046, ex_by0 + 0.542, ex_bz), (0.100, 0.008, 0.018), mat=1,
                  rot=Matrix.Rotation(math.radians(-14), 3, "Z"), uv_scale=1.0)
        hose = [
            (ex_bx + 0.020, ex_by0 + 0.498, ex_bz),
            (ex_bx + 0.078, ex_by0 + 0.482, ex_bz - 0.012),
            (ex_bx + 0.096, ex_by0 + 0.360, ex_bz - 0.016),
            (ex_bx + 0.092, ex_by0 + 0.165, ex_bz - 0.014),
        ]
        gw.bm_tube(bm, hose, 0.0085, mat=2, segs=10)
        gw.bm_lathe(bm, (ex_bx + 0.092, ex_by0 + 0.165, ex_bz - 0.014), (0, -1, 0), [
            (0.0, 0.0), (0.010, 0.0), (0.014, 0.045), (0.024, 0.115), (0.020, 0.115), (0.0, 0.045),
        ], mat=2, segs=14)
        gw.bm_box(bm, (ex_bx, ex_by0 + 0.32, z_south_in - 0.008), (0.064, 0.28, 0.014), mat=2, uv_scale=1.0)
        gw.bm_box(bm, (ex_bx, ex_by0 + 0.34, ex_bz + 0.074), (0.036, 0.026, 0.024), mat=2, uv_scale=1.0)

    pc.bm_obj("plant_brk_extinguisher", brk_ext, [m["ext_red"], m["brass"], m["rubber_black"]], parent=root, smooth_angle=40)
    sign_plate(m, "plant_brk_extinguisher_sign", (ex_bx, 1.94, z_south_in - 0.004), (0, -1), 0.22, 0.28, C["red"], ["FIRE", "EXTINGUISHER"], C["white"], root,
               sizes=[0.038, 0.024])

    # Single prominent numbered 1-12 quartz wall clock above the west notice board reading 9:00 (duplicate north clock removed!).
    def bclock_body(bm):
        # mat 0: black case bezel & hands, mat 1: numbered 1-12 quartz dial face, mat 2: clear glass lens, mat 3: red second hand, mat 4: brass center cap
        uv = bm.loops.layers.uv.verify()
        cy_w, cz_w, r_out, r_dial = 2.20, -7.60, 0.175, 0.156
        # Stepped outer black case rim (hollow lip around the recessed dial)
        gw.bm_cyl(bm, (x0, cy_w, cz_w), (x0 + 0.042, cy_w, cz_w), r_out, mat=0, segs=36)
        # Bezel trim ring proud of dial
        rim_pts = [(x0 + 0.048, cy_w + (r_out - 0.010) * math.cos(2 * math.pi * i / 36),
                    cz_w - (r_out - 0.010) * math.sin(2 * math.pi * i / 36)) for i in range(37)]
        gw.bm_tube(bm, rim_pts, 0.011, mat=0, segs=8)
        # Crisp UV-mapped circular 1-12 numbered dial face facing +x
        n_seg = 36
        ctr = bm.verts.new(gw.g2b(x0 + 0.043, cy_w, cz_w))
        ring_v = []
        for i in range(n_seg):
            th = 2.0 * math.pi * i / n_seg
            # When facing +x: viewer-right is -z, viewer-up is +y
            pt = (x0 + 0.043, cy_w + r_dial * math.sin(th), cz_w - r_dial * math.cos(th))
            ring_v.append((th, bm.verts.new(gw.g2b(*pt))))
        for (th0, v0), (th1, v1) in zip(ring_v, ring_v[1:] + ring_v[:1]):
            f = bm.faces.new((ctr, v0, v1))
            f.material_index = 1
            for lp, (du, dv) in zip(f.loops, ((0.0, 0.0), (math.cos(th0), math.sin(th0)), (math.cos(th1), math.sin(th1)))):
                lp[uv].uv = (0.5 + 0.49 * du, 0.5 + 0.49 * dv)
            gw.keep_winding(bm, [f])
        # Crisp 3D matte jet-black hour hand pointing straight at 9 (9:00) & minute hand pointing straight at 12 (00)
        # Facing +x: 12 o'clock is +y, 3 o'clock is -z, 9 o'clock is +z!
        gw.bm_box(bm, (x0 + 0.049, cy_w, cz_w + 0.044), (0.004, 0.017, 0.100), mat=2, uv_scale=1.0)      # hour hand -> 9
        gw.bm_box(bm, (x0 + 0.051, cy_w + 0.058, cz_w), (0.004, 0.132, 0.012), mat=2, uv_scale=1.0)      # minute hand -> 12
        # Thin red sweep second hand at 18 seconds + brass center nut
        ang_s = math.radians(18 * 6)
        gw.bm_cyl(bm, (x0 + 0.054, cy_w - 0.022 * math.cos(ang_s), cz_w + 0.022 * math.sin(ang_s)),
                  (x0 + 0.054, cy_w + 0.128 * math.cos(ang_s), cz_w - 0.128 * math.sin(ang_s)), 0.0020, mat=3, segs=6)
        gw.bm_cyl(bm, (x0 + 0.044, cy_w, cz_w), (x0 + 0.057, cy_w, cz_w), 0.0095, mat=4, segs=14)

    pc.bm_obj("plant_brk_clock", bclock_body,
              [m["rubber_black"], m["clock_face"], m["clock_hand"], m["ext_red"], m["brass"]],
              parent=root, smooth_angle=None)

    # All-Hands Meeting contract anchors inside the Break Room (strictly collision-free, >= 0.86 m pairwise spacing,
    # clear direct sightline from Roger at plant_entrance_allhands_player straight to Glen at plant_entrance_allhands_stage).
    ah_stage = (-6.85, -7.60)
    ah_player = (-3.20, -7.50)
    ah_dale = (-2.05, -6.30)
    ah_crowd = [
        (-5.45, -6.70),
        (-5.45, -8.40),
        (-4.55, -6.50),
        (-4.50, -8.22),
        (-3.65, -6.55),
        (-3.55, -8.32),
        (-2.55, -8.65),
        (-2.35, -7.65),
    ]
    pc.marker("plant_entrance_allhands_stage", (ah_stage[0], 0.0, ah_stage[1]), yaw_to(ah_stage, ah_player), parent=root)
    pc.marker("plant_entrance_allhands_player", (ah_player[0], 0.0, ah_player[1]), yaw_to(ah_player, ah_stage), parent=root)
    pc.marker("plant_entrance_allhands_dale", (ah_dale[0], 0.0, ah_dale[1]), yaw_to(ah_dale, ah_stage), parent=root)
    for ci, spot in enumerate(ah_crowd):
        pc.marker(f"plant_entrance_allhands_crowd_{ci}", (spot[0], 0.0, spot[1]), yaw_to(spot, ah_stage), parent=root)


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
    """Roger's naturally draped navy cotton coveralls hanging on a galvanized wire clothes hanger inside locker 1147.
    Sculpted open V-collar with folded spread lapels, pinched cloth drape over sloped wire hanger shoulders,
    deeper gravity-hanging vertical cloth folds, brushed-brass center zipper track, stitched chest pocket flaps,
    and organic creased hanging trouser legs.
    mat 0: work_twill, mat 1: shirt_button, mat 2: chrome/brass hanger & zipper, mat 3: white collar neck label."""
    uv = bm.loops.layers.uv.verify()
    uv_s = 5.5
    n_ring = 32

    # 1. Locker back wall coat peg + visible galvanized steel wire clothes hanger (mat 2).
    gw.bm_cyl(bm, (x, y_top + 0.044, zw - 0.004), (x, y_top + 0.044, zw + 0.036), 0.0045, mat=2, segs=8)
    gw.bm_cyl(bm, (x, y_top + 0.044, zw + 0.036), (x, y_top + 0.056, zw + 0.040), 0.0045, mat=2, segs=8)
    z_h = zw + 0.028
    # Curved top wire hook + twisted neck + triangular sloped wire hanger shoulders visible through open V-collar.
    hook_pts = [
        (x - 0.012, y_top + 0.040, z_h),
        (x - 0.014, y_top + 0.054, z_h),
        (x, y_top + 0.062, z_h),
        (x + 0.013, y_top + 0.053, z_h),
        (x + 0.005, y_top + 0.036, z_h),
        (x, y_top + 0.014, z_h),
    ]
    gw.bm_tube(bm, hook_pts, 0.0024, mat=2, segs=6)
    arm_pts = [
        (x, y_top + 0.016, z_h),
        (x - 0.058, y_top - 0.012, z_h),
        (x - 0.116, y_top - 0.038, z_h),
        (x - 0.118, y_top - 0.048, z_h),
        (x + 0.118, y_top - 0.048, z_h),
        (x + 0.116, y_top - 0.038, z_h),
        (x + 0.058, y_top - 0.012, z_h),
        (x, y_top + 0.016, z_h),
    ]
    gw.bm_tube(bm, arm_pts, 0.0022, mat=2, segs=6)

    def add_uv_loft(rlist, mat_i=0, cap_bot=False, wrap=True):
        n = len(rlist[0])
        segs = n if wrap else n - 1
        for r0, r1 in zip(rlist[:-1], rlist[1:]):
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

    # 2. Natural gravity-draped navy cotton coverall torso with pinched wire-hanger shoulder peaks,
    # deep open front V-neck cutout, and pronounced continuous vertical cloth pleats.
    def torso_pt(a, d, hw, zf, zb, fold_amp):
        ca, sa = math.cos(a), math.sin(a)
        front_w = max(0.0, sa)
        back_w = max(0.0, -sa)
        # Pronounced continuous vertical gravity drapery pleats cascading from hanger shoulder tips down the body.
        hang_k = min(1.0, max(0.0, (d - 0.020) / 0.12))
        vert_pleat = fold_amp * (
            0.52 * math.sin(3.0 * a + 0.42 + d * 0.45)
            + 0.30 * math.cos(5.0 * a - 0.55 - d * 0.35)
            + 0.18 * math.sin(7.0 * a + 0.25)
        ) * (0.20 + 0.80 * front_w) * hang_k
        soft_drape = 0.0055 * math.sin(a * 2.0 + d * 4.8 + 0.5) * front_w * hang_k
        pleat = vert_pleat + soft_drape
        # Subtle cloth peak drape over the sloped wire hanger ends near d = 0.02..0.07.
        sh_peak = 0.0065 * math.exp(-((d - 0.044) / 0.028) ** 2) * (abs(ca) ** 2.2)
        sway_x = 0.0045 * math.sin(d * 4.8 + 0.3)
        xx = x + sway_x + ca * (hw + pleat * 0.30)
        z_mid = zw + 0.5 * (zf + zb)
        z_half = 0.5 * (zf - zb)
        shape_z = sa * z_half * (1.0 - 0.24 * ca * ca) if sa >= 0 else sa * z_half * 0.52
        zz = max(z_mid + shape_z + pleat * (1.15 * front_w - 0.12 * back_w), zw + 0.006)
        # Crisp open front V-collar plunge (drops 8.4 cm at front center down to top zipper pull!).
        v_dip = 0.0
        if d < 0.105 and front_w > 0.25:
            neck_w = math.exp(-((ca / 0.36) ** 2))
            v_dip = 0.084 * neck_w * max(0.0, 1.0 - d / 0.105)
        return (xx, y_top - d - v_dip + sh_peak, zz)

    prof = [
        # (d, hw, zf, zb, fold_amp) - draped hanger shoulder tents + natural vertical gravity folds.
        (0.002, 0.042, 0.038, 0.014, 0.000),   # open collar neckband around hanger neck
        (0.022, 0.088, 0.046, 0.013, 0.006),   # sloped hanger shoulder drape
        (0.048, 0.118, 0.053, 0.012, 0.013),   # pinched cloth tents over wire hanger shoulder tips
        (0.108, 0.108, 0.060, 0.012, 0.023),   # upper chest drape folds below V-neck
        (0.188, 0.103, 0.063, 0.012, 0.028),   # chest / pocket level deep vertical pleats
        (0.272, 0.099, 0.061, 0.012, 0.030),   # mid torso hanging gathers
        (0.356, 0.095, 0.059, 0.012, 0.028),   # lower torso smooth vertical folds
        (0.425, 0.091, 0.055, 0.013, 0.024),   # softly cinched natural waist gather
        (0.468, 0.096, 0.057, 0.013, 0.024),   # upper hip flare
        (0.502, 0.098, 0.058, 0.013, 0.022),   # crotch saddle transition into hanging trouser legs
    ]
    rings = []
    for (d, hw, zf, zb, fold_amp) in prof:
        rings.append([bm.verts.new(gw.g2b(*torso_pt(2.0 * math.pi * k / n_ring, d, hw, zf, zb, fold_amp))) for k in range(n_ring)])
    add_uv_loft(rings, mat_i=0, cap_bot=True, wrap=True)

    # Deep shadowed inner collar/yoke lining + crisp white stitched inner collar tag visible inside the open V-neck!
    in_r = [[bm.verts.new(gw.g2b(*torso_pt(2.0 * math.pi * k / n_ring, d_n, hw_n, zf_n, zb_n, 0.0)))
             for k in range(n_ring)] for (d_n, hw_n, zf_n, zb_n) in ((0.008, 0.038, 0.028, 0.014), (0.092, 0.044, 0.032, 0.015))]
    add_uv_loft([rings[0], in_r[0], in_r[1]], mat_i=0, cap_bot=True, wrap=True)
    # Crisp stitched white woven size label inside the back neckband (instantly reads "open hanging shirt collar!").
    gw.bm_box(bm, (x, y_top - 0.030, zw + 0.017), (0.026, 0.014, 0.002), mat=3, uv_scale=1.0)

    # 3. Sculpted open spread workwear collar lapels flanking the open V-neck with clear folded crease edges.
    for sgn in (-1.0, 1.0):
        c_steps = 10
        ot, ob, it, ib = [], [], [], []
        for k in range(c_steps + 1):
            t = k / c_steps
            ang = -0.5 * math.pi + sgn * t * (0.82 * math.pi)
            ca, sa = math.cos(ang), math.sin(ang)
            col_drop = 0.028 + 0.038 * (t ** 1.35)
            y_f = y_top - 0.002 - 0.024 * (t ** 1.45)
            rx_t = 0.042 + 0.008 * max(0.0, sa)
            rx_b = 0.056 + 0.022 * math.sin(t * math.pi * 0.78)
            z_t = zw + 0.026 + 0.016 * sa
            z_b = zw + 0.032 + 0.030 * sa + 0.012 * (t ** 1.4)
            tip_x = x + ca * rx_b * (1.0 - 0.12 * (t ** 3))
            ot.append(bm.verts.new(gw.g2b(x + ca * rx_t, y_f, max(z_t + 0.003, zw + 0.014))))
            ob.append(bm.verts.new(gw.g2b(tip_x, y_f - col_drop, max(z_b + 0.0045, zw + 0.013))))
            it.append(bm.verts.new(gw.g2b(x + ca * (rx_t - 0.0035), y_f - 0.001, max(z_t - 0.0018, zw + 0.012))))
            ib.append(bm.verts.new(gw.g2b(tip_x - sgn * 0.0025, y_f - col_drop + 0.0015, max(z_b - 0.0025, zw + 0.011))))
        for k in range(c_steps):
            quads = [
                (ot[k], ot[k + 1], ob[k + 1], ob[k]) if sgn > 0 else (ot[k + 1], ot[k], ob[k], ob[k + 1]),
                (it[k + 1], it[k], ib[k], ib[k + 1]) if sgn > 0 else (it[k], it[k + 1], ib[k + 1], ib[k]),
                (it[k], it[k + 1], ot[k + 1], ot[k]) if sgn > 0 else (it[k + 1], it[k], ot[k], ot[k + 1]),
                (ob[k], ob[k + 1], ib[k + 1], ib[k]) if sgn > 0 else (ob[k + 1], ob[k], ib[k], ib[k + 1]),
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

    # 4. Naturally draped, softly creased hanging coverall sleeves cascading smoothly from the wire hanger tips.
    n_sl = 14
    sl_prof = [
        (0.098, 0.044, 0.030, 0.020, 0.018, 0.001),
        (0.118, 0.115, 0.032, 0.022, 0.020, 0.004),
        (0.120, 0.225, 0.034, 0.020, 0.020, 0.005),
        (0.114, 0.345, 0.034, 0.018, 0.018, 0.005),
        (0.106, 0.452, 0.033, 0.016, 0.016, 0.003),
        (0.106, 0.438, 0.033, 0.010, 0.011, 0.001),
    ]
    for sgn in (-1.0, 1.0):
        s_rings = []
        for (xo, do, zc_s, rx_s, rz_s, famp) in sl_prof:
            sr = []
            for k in range(n_sl):
                a = 2.0 * math.pi * k / n_sl
                ca, sa = math.cos(a), math.sin(a)
                pl = famp * (0.65 * math.sin(3.0 * a + sgn * 0.6) + 0.35 * math.cos(5.0 * a - do * 8.0))
                sx = x + sgn * xo + ca * (rx_s + pl * 0.40) + sgn * 0.004 * math.sin(do * 9.0)
                sz = max(zw + zc_s + sa * (rz_s + pl * 0.70), zw + 0.008)
                sr.append(bm.verts.new(gw.g2b(sx, y_top - do, sz)))
            s_rings.append(sr)
        add_uv_loft(s_rings, mat_i=0, cap_bot=True, wrap=True)

    # 5. Bifurcated creased navy trouser legs hanging naturally below the waist seam (cleanly above Roger's boots).
    n_lg = 18
    leg_prof = [
        (0.475, 0.050, 0.036, 0.046, 0.022, 0.0100),
        (0.580, 0.053, 0.037, 0.044, 0.021, 0.0155),
        (0.710, 0.055, 0.037, 0.041, 0.020, 0.0185),
        (0.840, 0.056, 0.036, 0.038, 0.019, 0.0190),
        (0.915, 0.056, 0.036, 0.037, 0.018, 0.0150),
        (0.900, 0.056, 0.036, 0.026, 0.011, 0.0060),
    ]
    for sgn in (-1.0, 1.0):
        l_rings = []
        for (do, xo, zc_l, rx_l, rz_l, famp) in leg_prof:
            lr = []
            for k in range(n_lg):
                a = 2.0 * math.pi * k / n_lg
                ca, sa = math.cos(a), math.sin(a)
                knee_wave = 0.0055 * math.sin((do - 0.50) * 14.0 + sgn * 0.7) * max(0.0, sa)
                crease = 0.0090 * max(0.0, sa) ** 3 + famp * (0.62 * math.sin(3.0 * a + sgn * 0.65) + 0.38 * math.cos(5.0 * a - 0.5)) + knee_wave
                lx = x + sgn * xo + ca * rx_l + sgn * 0.007 * math.sin(do * 8.5 + (0.4 if sgn > 0 else 0.0))
                lz = max(zw + zc_l + sa * rz_l + crease, zw + 0.008)
                lr.append(bm.verts.new(gw.g2b(lx, y_top - do - (0.010 if sgn > 0 else 0.0) * (do / 0.9), lz)))
            l_rings.append(lr)
        add_uv_loft(l_rings, mat_i=0, cap_bot=True, wrap=True)

    # 6. Center front placket, exposed brushed-metal zipper track & pull below the V-neck, and stitched chest pocket flaps.
    def front_z_at(lx, d):
        for (d0, hw0, zf0, zb0, fa0), (d1, hw1, zf1, zb1, fa1) in zip(prof[:-1], prof[1:]):
            if d0 <= d <= d1:
                u = (d - d0) / max(d1 - d0, 1e-6)
                hw = hw0 + u * (hw1 - hw0)
                zf = zf0 + u * (zf1 - zf0)
                zb = zb0 + u * (zb1 - zb0)
                fa = fa0 + u * (fa1 - fa0)
                ca = max(-0.95, min(0.95, lx / max(hw, 0.03)))
                sa = math.sqrt(max(0.0, 1.0 - ca * ca))
                return torso_pt(math.atan2(sa, ca), d, hw, zf, zb, fa)[2]
        return zw + 0.052

    pl_ds = [0.092, 0.145, 0.225, 0.315, 0.405, 0.478]
    pl_w = 0.012
    pl_out_l, pl_out_r = [], []
    for d in pl_ds:
        pl_out_l.append(bm.verts.new(gw.g2b(x - pl_w, y_top - d, front_z_at(-pl_w, d) + 0.0030)))
        pl_out_r.append(bm.verts.new(gw.g2b(x + pl_w, y_top - d, front_z_at(pl_w, d) + 0.0030)))
    for k in range(len(pl_ds) - 1):
        try:
            f = bm.faces.new((pl_out_l[k], pl_out_l[k + 1], pl_out_r[k + 1], pl_out_r[k]))
            f.material_index = 0
        except ValueError:
            pass
    # Fine metallic zipper track & slider pull right at the bottom apex of the open V-collar (mat=2).
    zip_pts = [(x, y_top - dd, front_z_at(0.0, dd) + 0.0038) for dd in np.linspace(0.095, 0.465, 10)]
    gw.bm_tube(bm, zip_pts, 0.0018, mat=2, segs=5)
    gw.bm_box(bm, (x, y_top - 0.104, front_z_at(0.0, 0.104) + 0.0052), (0.007, 0.015, 0.0032), mat=2, uv_scale=1.0)
    for d_btn in (0.165, 0.260, 0.355, 0.438):
        zb_p = front_z_at(0.0, d_btn) + 0.0032
        gw.bm_cyl(bm, (x, y_top - d_btn, zb_p), (x, y_top - d_btn, zb_p + 0.0020), 0.0042, mat=1, segs=10)

    # Two surface-conformed stitched chest pockets with distinct raised top flaps & metal snap studs.
    for sgn in (-1.0, 1.0):
        pcx = sgn * 0.052
        p_xs = [pcx - 0.027, pcx - 0.009, pcx + 0.009, pcx + 0.027]
        p_ds = [0.168, 0.194, 0.240]
        pk_g = [[bm.verts.new(gw.g2b(x + lx_, y_top - dd_, front_z_at(lx_, dd_) + 0.0030)) for lx_ in p_xs] for dd_ in p_ds]
        for r_i in range(len(p_ds) - 1):
            for c_i in range(len(p_xs) - 1):
                try:
                    f = bm.faces.new((pk_g[r_i][c_i], pk_g[r_i + 1][c_i], pk_g[r_i + 1][c_i + 1], pk_g[r_i][c_i + 1]))
                    f.material_index = 0
                    f.smooth = True
                except ValueError:
                    pass
        zf_btn = front_z_at(pcx, 0.184) + 0.0038
        gw.bm_cyl(bm, (x + pcx, y_top - 0.184, zf_btn), (x + pcx, y_top - 0.184, zf_btn + 0.0024), 0.0040, mat=2, segs=10)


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

    # Three neighboring lockers slightly ajar with personal items peeking out (adds lived-in industrial realism without crowding the aisle).
    AJAR_SPECS = [
        ("i2s", 4, -20.0, "hardhat_flannel"),
        ("i2s", 11, -24.0, "duffel_vest"),
        ("r1", 5, 18.0, "lunchbox_jacket"),
    ]
    ajar_keys = {(bn, bk) for (bn, bk, _, _) in AJAR_SPECS}
    open_keys = ajar_keys | {(rbank, rk)}

    def bodies(bm):
        for name, zf, f in LOCKER_BANKS:
            zb = zf - f * LK_D
            zc = (zf + zb) / 2 - f * 0.006
            # Split the solid body around Roger's locker AND any slightly ajar neighboring lockers so their interiors are truly open!
            open_ks = sorted(bk for (bn, bk) in open_keys if bn == name)
            spans = []
            cur_a = ROW_X0
            for bk in open_ks:
                cx_k = locker_x(bk)
                if cx_k - LK_W / 2 > cur_a + 1e-4:
                    spans.append((cur_a, cx_k - LK_W / 2))
                cur_a = cx_k + LK_W / 2
            if xe > cur_a + 1e-4:
                spans.append((cur_a, xe))
            for (a, b) in spans:
                gw.bm_box(bm, ((a + b) / 2, LK_BASE + LK_H / 2, zc), (b - a, LK_H, LK_D - 0.012), uv_scale=1.0)
            # Build recessed open interior compartments (back, sides, floor, top, shelf) for each open/ajar locker in this bank.
            for bk in open_ks:
                cx_k = locker_x(bk)
                gw.bm_box(bm, (cx_k, LK_BASE + LK_H / 2, zb + f * 0.01), (LK_W, LK_H, 0.02), uv_scale=1.0)
                for s_ in (-1, 1):
                    gw.bm_box(bm, (cx_k + s_ * (LK_W / 2 - 0.008), LK_BASE + LK_H / 2, (zf + zb) / 2), (0.016, LK_H, LK_D - 0.012), uv_scale=1.0)
                for y in (LK_BASE + 0.008, LK_BASE + LK_H - 0.008, SHELF_Y - 0.008):
                    gw.bm_box(bm, (cx_k, y, (zf + zb) / 2 - f * 0.006), (LK_W - 0.03, 0.016, LK_D - 0.024), uv_scale=1.0)
            # Sloped top: up from the front edge to the back (a ridge over the islands' shared back).
            yb0, yb1 = LK_BASE + LK_H, LK_BASE + LK_H + 0.2
            facing_poly(bm, [(ROW_X0, yb0, zf - f * 0.006), (xe, yb0, zf - f * 0.006), (xe, yb1, zb), (ROW_X0, yb1, zb)], (0.0, 1.0, float(f)))
            for xx, nx in ((ROW_X0, -1.0), (xe, 1.0)):
                facing_poly(bm, [(xx, yb0, zf - f * 0.006), (xx, yb1, zb), (xx, yb0, zb)], (nx, 0.0, 0.0))
            # End panels.
            for xx in (ROW_X0 - 0.012, xe + 0.012):
                gw.bm_box(bm, (xx, (LK_BASE + LK_H) / 2 + 0.01, (zf + zb) / 2), (0.024, LK_BASE + LK_H + 0.02, LK_D + 0.01), uv_scale=1.0)

    b = pc.bm_obj("plant_lkr_lockers", bodies, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(b, C["locker"], grime=lambda q: 0.86 + 0.14 * np.clip((q[:, 1] - 0.2) / 1.2, 0, 1))

    def toe(bm):
        for name, zf, f in LOCKER_BANKS:
            zb = zf - f * LK_D
            gw.bm_box(bm, ((ROW_X0 + xe) / 2, LK_BASE / 2, (zf + zb) / 2 - f * 0.02), (xe - ROW_X0, LK_BASE, LK_D - 0.04), uv_scale=1.0)

    tb = pc.bm_obj("plant_lkr_bases", toe, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(tb, pc.hexc("#3b3e3f"), grime=lambda q: 0.7 + 0.3 * np.clip(q[:, 1] / 0.15, 0, 1))

    # Doors, every one except Roger's and the 3 slightly ajar neighboring lockers.
    doors = [(locker_x(k), zf, f, name, k) for name, zf, f in LOCKER_BANKS for k in range(ROW_N) if (name, k) not in open_keys]

    def door_geo(bm, x, zf, f):
        gw.bm_box(bm, (x, LK_BASE + 0.015 + 0.89, zf - f * 0.006), (LK_W - 0.012, 1.78, 0.012), uv_scale=1.0)

    def louvers(bm, x, zf, f):
        for yb in (0.36, 1.72):
            for j in range(6):
                y = yb + j * 0.024
                fquad(bm, x - 0.08, x + 0.08, y, y + 0.009, zf + f * 0.0006, f)

    def plates(bm, x, zf, f):
        hx = x + LK_W / 2 - 0.05
        gw.bm_box(bm, (hx, 1.02, zf + f * 0.006), (0.028, 0.13, 0.016), mat=0, bevel=0.004, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (hx, 0.93, zf + f * 0.012), (0.012, 0.03, 0.02), mat=0, uv_scale=1.0)
        # Crisp stamped satin-enamel locker number plate (mat 1) framed by a thin recessed dark rim (mat 0).
        gw.bm_box(bm, (x, 1.622, zf + f * 0.0012), (0.088, 0.042, 0.0022), mat=0, uv_scale=1.0)
        gw.bm_box(bm, (x, 1.622, zf + f * 0.0028), (0.084, 0.038, 0.0040), mat=1, bevel=0.0008, segs=1, uv_scale=1.0)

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
    hd = pc.bm_obj("plant_lkr_handles", all_plates, [m["steel"], m["locker_plate"]], parent=root, smooth_angle=None)
    pc.tint(hd, C["alum"])
    nums = []
    for (x, zf, f, name, k) in doors:
        nums.append(pc.text_object(f"plant_lkr_num_{name}_{k}", str(BANK_NUMBERS[name] + k), 0.0235, m["clock_hand"], (x, 1.612, zf + f * 0.0052),
                                   (f, 0, 0), (0, 1, 0), depth=0.0018, parent=root))
    nm = join(nums, "plant_lkr_numbers", root)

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

    # Three slightly ajar neighboring locker doors rotated gently outward around their hinge, with visible personal items inside!
    for (abn, abk, ajar_deg, item_kind) in AJAR_SPECS:
        ax = locker_x(abk)
        azf, af = next((zf, f) for name, zf, f in LOCKER_BANKS if name == abn)
        apiv = gw.empty(f"plant_lkr_ajar_{abn}_{abk}", (ax - LK_W / 2 + 0.006, 0.0, azf - af * 0.006), root)
        ad = pc.bm_obj(f"plant_lkr_ajar_door_{abn}_{abk}", lambda bm, ax=ax, azf=azf, af=af: door_geo(bm, ax, azf, af), [m["paint"]], parent=root, smooth_angle=None)
        pc.tint(ad, np.array(C["locker"]) * 0.96)
        av = pc.bm_obj(f"plant_lkr_ajar_vents_{abn}_{abk}", lambda bm, ax=ax, azf=azf, af=af: louvers(bm, ax, azf, af), [m["plastic"]], parent=root, smooth_angle=None)
        pc.tint(av, (0.03, 0.03, 0.03))
        ah = pc.bm_obj(f"plant_lkr_ajar_hw_{abn}_{abk}", lambda bm, ax=ax, azf=azf, af=af: plates(bm, ax, azf, af), [m["steel"], m["locker_plate"]], parent=root, smooth_angle=None)
        pc.tint(ah, C["alum"])
        an = pc.text_object(f"plant_lkr_ajar_num_{abn}_{abk}", str(BANK_NUMBERS[abn] + abk), 0.0235, m["clock_hand"],
                            (ax, 1.612, azf + af * 0.0052), (af, 0, 0), (0, 1, 0), depth=0.0018, parent=root)
        for o_a in (ad, av, ah, an):
            mw_a = o_a.matrix_world.copy()
            o_a.parent = apiv
            o_a.matrix_world = mw_a
        apiv.rotation_euler = (0.0, 0.0, math.radians(ajar_deg))
        # Personal items inside the ajar locker compartment peeking cleanly through the cracked door opening.
        az_mid = azf - af * (LK_D * 0.44)
        az_front = azf - af * 0.11

        def ajar_items(bm, ax=ax, az_mid=az_mid, az_front=az_front, af=af, item_kind=item_kind):
            if item_kind == "hardhat_flannel":
                # Yellow safety hard hat resting on the interior shelf + red-plaid flannel work shirt hanging inside.
                gw.bm_lathe(bm, (ax + 0.01, SHELF_Y + 0.004, az_front), (0, 1, 0), [
                    (0.118, 0.0), (0.116, 0.016), (0.105, 0.048), (0.088, 0.092), (0.056, 0.125), (0.0, 0.136)
                ], mat=0, segs=18)
                gw.bm_box(bm, (ax + 0.01, SHELF_Y + 0.010, az_front + af * 0.105), (0.12, 0.012, 0.055), mat=0, bevel=0.003, segs=1, uv_scale=1.0)
                gw.bm_box(bm, (ax - 0.02, SHELF_Y - 0.34, az_mid), (0.18, 0.56, 0.09), mat=1, bevel=0.024, segs=2, uv_scale=1.5)
            elif item_kind == "duffel_vest":
                # Navy canvas gym duffel resting on the shelf + bright hi-vis safety vest hanging inside.
                gw.bm_box(bm, (ax, SHELF_Y + 0.085, az_front), (0.21, 0.16, 0.20), mat=2, bevel=0.026, segs=2, uv_scale=1.5)
                gw.bm_box(bm, (ax, SHELF_Y - 0.32, az_mid), (0.20, 0.52, 0.085), mat=0, bevel=0.022, segs=2, uv_scale=1.5)
                gw.bm_box(bm, (ax, SHELF_Y - 0.28, az_mid + af * 0.044), (0.19, 0.042, 0.006), mat=3, uv_scale=1.0)
                gw.bm_box(bm, (ax, SHELF_Y - 0.42, az_mid + af * 0.044), (0.19, 0.042, 0.006), mat=3, uv_scale=1.0)
            else:
                # Classic green steel domed lunchbox on the shelf + dark work jacket hanging below.
                gw.bm_box(bm, (ax, SHELF_Y + 0.075, az_front), (0.21, 0.145, 0.14), mat=4, bevel=0.014, segs=2, uv_scale=1.5)
                gw.bm_cyl(bm, (ax - 0.095, SHELF_Y + 0.145, az_front), (ax + 0.095, SHELF_Y + 0.145, az_front), 0.068, mat=4, segs=14)
                gw.bm_box(bm, (ax, SHELF_Y - 0.35, az_mid), (0.19, 0.58, 0.095), mat=2, bevel=0.025, segs=2, uv_scale=1.5)

        ai_o = pc.bm_obj(f"plant_lkr_ajar_items_{abn}_{abk}", ajar_items,
                         [m["plastic"], m["paint"], m["paint"], m["steel"], m["thermos_green"]],
                         parent=root, smooth_angle=38)
        ai_q = pc.world_verts(ai_o)
        ai_c = np.ones((len(ai_q), 3), dtype=np.float32)
        for p_a in ai_o.data.polygons:
            mi_a = p_a.material_index
            col_a = (
                pc.hexc("#e6b618") if mi_a == 0 else
                pc.hexc("#8c2d26") if mi_a == 1 else
                pc.hexc("#2a3a4a") if mi_a == 2 else
                (0.84, 0.86, 0.88) if mi_a == 3 else
                (1.0, 1.0, 1.0)
            )
            ai_c[list(p_a.vertices)] = col_a
        gw.set_vertex_colors(ai_o.data, ai_c)

    # Roger's locker: the door and its trim on the hinge Empty the story swings by openDeg (outward, into the aisle).
    # -138 deg clears locker 1146's padlock when fully open, and at clock_in (0.62 * openDeg = -85.6 deg) presents
    # the clean inner steel door panel rather than grazing edge-on where exterior number/name plates look detached.
    piv = pc.marker("plant_entrance_locker", (rx - LK_W / 2 + 0.006, 0.0, rzf - 0.006), 0.0, parent=root, extras={"openDeg": -138.0})
    pd = pc.bm_obj("plant_entrance_locker_door", lambda bm: door_geo(bm, rx, rzf, rf), [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(pd, np.array(C["locker"]) * 0.97)
    pv = pc.bm_obj("plant_entrance_locker_vents", lambda bm: louvers(bm, rx, rzf, rf), [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(pv, (0.03, 0.03, 0.03))
    rh = pc.bm_obj("plant_entrance_locker_hardware", lambda bm: plates(bm, rx, rzf, rf), [m["steel"], m["locker_plate"]], parent=root, smooth_angle=None)
    pc.tint(rh, C["alum"])
    lt = pc.text_object("plant_entrance_locker_tag", "1147", 0.0235, m["clock_hand"], (rx, 1.612, rzf + 0.0052), (1, 0, 0), (0, 1, 0), depth=0.0018, parent=root)
    # Stamped brushed-brass '1147' tag with dark bezel border, corner rivets, and high-contrast deeply-inked black numerals
    # mounted flush on the interior shelf lip face (bright satin brass so engraved 1147 reads crisply inside the shaded locker).
    def inner_brass_tag(bm):
        gw.bm_box(bm, (rx, SHELF_Y - 0.008, rzf - 0.0176), (0.072, 0.0160, 0.0028), mat=1, bevel=0.0005, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (rx, SHELF_Y - 0.008, rzf - 0.0164), (0.067, 0.0138, 0.0016), mat=0, bevel=0.0004, segs=1, uv_scale=1.0)
        for dx_r in (-0.0285, 0.0285):
            gw.bm_cyl(bm, (rx + dx_r, SHELF_Y - 0.008, rzf - 0.0156), (rx + dx_r, SHELF_Y - 0.008, rzf - 0.0142), 0.0018, mat=1, segs=10)

    pc.bm_obj("plant_entrance_locker_inner_plate", inner_brass_tag, [m["brass_tag"], m["brass"]], parent=root, smooth_angle=35)
    pc.text_object("plant_entrance_locker_inner_tag", "1147", 0.0144, m["clock_hand"], (rx, SHELF_Y - 0.0132, rzf - 0.0148), (1, 0, 0), (0, 1, 0), depth=0.0014, parent=root)
    # Black embossing-label tape under the number, white letters, seated flush against the door face.
    tp = pc.bm_obj("plant_entrance_locker_nameplate", lambda bm: gw.bm_box(bm, (rx, 1.566, rzf + 0.0010), (0.104, 0.020, 0.0020), uv_scale=1.0),
                   [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(tp, (0.02, 0.02, 0.025))
    nt = pc.text_object("plant_entrance_locker_name", ROGER_LABEL, 0.013, m["plastic"], (rx, 1.5605, rzf + 0.0022), (1, 0, 0), (0, 1, 0), depth=0.0006,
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

    sh = pc.bm_obj("plant_entrance_locker_clothes", lambda bm: locker_work_shirt(bm, rx, rzf - LK_D + 0.022, SHELF_Y - 0.116),
                   [m["work_twill"], m["shirt_button"], m["chrome"], m["porcelain"]], parent=root, smooth_angle=55)
    sq = pc.world_verts(sh)
    zw_lkr = rzf - LK_D + 0.022
    y_sh_top = SHELF_Y - 0.116
    # Rich dark-navy shop cotton-twill coveralls with crisp vertical fold AO & open V-neck depth,
    # while keeping wire hanger/zipper (mat 2) & white collar label (mat 3) cleanly untinted!
    twill_base = np.array(pc.hexc("#2a3e58"), dtype=np.float32)
    z_depth = np.clip((sq[:, 2] - zw_lkr) / 0.062, 0.0, 1.0)
    fold_ao = 0.56 + 0.54 * (z_depth ** 0.85)
    neck_ao = 1.0 - 0.52 * np.exp(-((sq[:, 0] - rx) / 0.032) ** 2 - ((sq[:, 1] - (y_sh_top - 0.042)) / 0.044) ** 2) * (sq[:, 2] < zw_lkr + 0.048)
    waist_ao = 1.0 - 0.12 * np.exp(-((sq[:, 1] - (y_sh_top - 0.425)) / 0.026) ** 2)
    placket_seam = 1.0 - 0.18 * np.exp(-((np.abs(sq[:, 0] - rx) - 0.013) / 0.0035) ** 2) * (sq[:, 1] < y_sh_top - 0.09) * (sq[:, 1] > y_sh_top - 0.48)
    leg_gap_ao = 1.0 - 0.30 * np.exp(-((sq[:, 0] - rx) / 0.016) ** 2) * (sq[:, 1] < y_sh_top - 0.48)
    side_ao = 0.82 + 0.18 * (1.0 - np.clip(np.abs(sq[:, 0] - rx) / 0.14, 0.0, 1.0) ** 2)
    sh_cols = np.clip(twill_base[None, :] * (fold_ao * neck_ao * waist_ao * placket_seam * leg_gap_ao * side_ao)[:, None], 0.0, 1.0)
    sh_me = sh.data
    for p_ in sh_me.polygons:
        if p_.material_index == 2:
            sh_cols[list(p_.vertices)] = (0.86, 0.84, 0.78)
        elif p_.material_index == 3:
            sh_cols[list(p_.vertices)] = (0.92, 0.90, 0.85)
    gw.set_vertex_colors(sh_me, sh_cols)

    # Sculpted muddy steel-toe leather work boots resting on the floor of Locker 1147 (casually angled toe-out toward door).
    def boots(bm):
        # mat 0: scuffed muddy oiled leather upper, mat 1: thick lugged black rubber outsole & padded ankle collar, mat 2: brass lace hooks
        for (dx_b, dz_b, yaw_deg) in ((-0.068, 0.030, -9.0), (0.068, 0.052, 14.0)):
            ang = math.radians(yaw_deg)
            ca, sa = math.cos(ang), math.sin(ang)
            rot = Matrix.Rotation(ang, 3, "Z")
            bx_, bz_ = rx + dx_b, zmid + dz_b
            # Thick lugged rubber outsole + stepped block heel.
            gw.bm_box(bm, (bx_, LK_BASE + 0.014, bz_), (0.104, 0.028, 0.275), mat=1, bevel=0.006, segs=1, rot=rot, uv_scale=1.0)
            gw.bm_box(bm, (bx_ - 0.088 * sa, LK_BASE + 0.010, bz_ - 0.088 * ca), (0.102, 0.020, 0.085), mat=1, bevel=0.004, segs=1, rot=rot, uv_scale=1.0)
            # Rounded steel-toe vamp & mid-foot leather upper.
            gw.bm_box(bm, (bx_ + 0.015 * sa, LK_BASE + 0.056, bz_ + 0.015 * ca), (0.098, 0.072, 0.245), mat=0, bevel=0.026, segs=2, rot=rot, uv_scale=1.2)
            # Tall laced ankle shaft + gusseted tongue + padded dark leather collar.
            gw.bm_box(bm, (bx_ - 0.055 * sa, LK_BASE + 0.140, bz_ - 0.055 * ca), (0.094, 0.150, 0.126), mat=0, bevel=0.020, segs=2, rot=rot, uv_scale=1.2)
            gw.bm_box(bm, (bx_ - 0.055 * sa, LK_BASE + 0.214, bz_ - 0.055 * ca), (0.098, 0.026, 0.130), mat=1, bevel=0.009, segs=1, rot=rot, uv_scale=1.0)
            # Brass speed-hook lacing eyelets & cross-laces up the boot front.
            for li in range(4):
                ly = LK_BASE + 0.095 + li * 0.026
                lz_l = 0.010
                gw.bm_box(bm, (bx_ + lz_l * sa, ly, bz_ + lz_l * ca), (0.044, 0.006, 0.008), mat=1, rot=rot, uv_scale=1.0)
                for s_e in (-0.026, 0.026):
                    ex_ = bx_ + s_e * ca + lz_l * sa
                    ez_ = bz_ - s_e * sa + lz_l * ca
                    gw.bm_cyl(bm, (ex_, ly, ez_), (ex_ + 0.006 * sa, ly, ez_ + 0.006 * ca), 0.0042, mat=2, segs=8)

    bo = pc.bm_obj("plant_entrance_locker_boots", boots, [m["oak_wood"], m["rubber_black"], m["brass"]], parent=root, smooth_angle=42)
    bv = pc.world_verts(bo)
    # Dried Michigan October mud/clay spatter darkening & dusty tan crusting along the lower vamp, welt, and steel toes!
    h_mud = np.clip((bv[:, 1] - (LK_BASE + 0.02)) / 0.11, 0.0, 1.0)
    spatter = 0.5 + 0.5 * np.sin(bv[:, 0] * 65.0 + bv[:, 2] * 48.0) * np.cos(bv[:, 1] * 55.0 - bv[:, 0] * 32.0)
    mud_mask = np.clip((1.0 - h_mud) * (0.55 + 0.45 * spatter), 0.0, 1.0)
    leather_c = np.array(pc.hexc("#5e3c22"), dtype=np.float32)
    mud_c = np.array(pc.hexc("#4b3f30"), dtype=np.float32)
    b_cols = leather_c[None, :] * (1.0 - 0.72 * mud_mask[:, None]) + mud_c[None, :] * (0.72 * mud_mask[:, None])
    pc.tint(bo, b_cols)

    # Upgraded locker benches: worn varnished oak plank slats (top exact y = 0.464), rounded beveled edges,
    # recessed carriage bolt heads, and cast-iron pedestal legs bolted to the VCT tile floor.
    def benches(bm):
        # mat 0: worn varnished oak slats, mat 1: recessed dark cast-iron carriage bolt heads
        slat_w = 0.076
        slat_gap = 0.006
        slat_h = 0.040
        slat_yc = 0.464 - slat_h * 0.5  # top surface stays exact y = 0.464 for sitting coworker seatY!
        for (bx0, bx1, bz) in BENCHES:
            blen = bx1 - bx0
            bxc = (bx0 + bx1) * 0.5
            n = max(2, int(blen / 1.6) + 1)
            ped_xs = [bx0 + 0.3 + k * (blen - 0.6) / (n - 1) for k in range(n)]
            for si in (-1, 0, 1):
                sz = bz + si * (slat_w + slat_gap)
                gw.bm_box(bm, (bxc, slat_yc, sz), (blen, slat_h, slat_w), mat=0, bevel=0.007, segs=2, uv_scale=1.6)
                # Recessed carriage bolt heads seated into each oak slat over every cast-iron pedestal
                for px in ped_xs:
                    gw.bm_lathe(bm, (px, 0.4625, sz), (0, 1, 0), [
                        (0.0, 0.0), (0.0085, 0.0), (0.0085, 0.0022), (0.0062, 0.0040), (0.0, 0.0046),
                    ], mat=1, segs=12)

    be = pc.bm_obj("plant_lkr_bench", benches, [m["oak_wood"], m["cast_iron"]], parent=root, smooth_angle=45)
    bq = pc.world_verts(be)
    # Natural plank-to-plank oak warmth variation + subtle worn sheen along the bench seating span.
    slat_var = 0.92 + 0.12 * np.sin(bq[:, 2] * 38.0 + 0.7)
    seat_wear = 0.90 + 0.10 * np.abs(np.sin(bq[:, 0] * 1.9))
    pc.tint(be, np.ones((len(bq), 3), dtype=np.float32) * (slat_var * seat_wear)[:, None])

    def pedestals(bm):
        # Cast-iron industrial bench pedestal legs: flared 4-bolt floor flange, ribbed column, and wide saddle bracket.
        for (bx0, bx1, bz) in BENCHES:
            blen = bx1 - bx0
            n = max(2, int(blen / 1.6) + 1)
            for k in range(n):
                px = bx0 + 0.3 + k * (blen - 0.6) / (n - 1)
                # Flared cast-iron floor base + tapered collar + heavy tubular column
                gw.bm_lathe(bm, (px, 0.0, bz), (0, 1, 0), [
                    (0.0, 0.0), (0.092, 0.0), (0.092, 0.012), (0.072, 0.022), (0.044, 0.048),
                    (0.032, 0.075), (0.028, 0.365), (0.038, 0.395), (0.048, 0.416), (0.0, 0.416),
                ], segs=18)
                # Four hex anchor bolts fastening the floor flange to the VCT tile
                for ba in range(4):
                    ang = ba * math.pi * 0.5 + math.pi * 0.25
                    ax, az = px + 0.074 * math.cos(ang), bz + 0.074 * math.sin(ang)
                    gw.bm_cyl(bm, (ax, 0.011, az), (ax, 0.021, az), 0.008, segs=6)
                # Heavy cast-iron top saddle cross-bracket supporting all three oak planks
                gw.bm_box(bm, (px, 0.418, bz), (0.072, 0.012, 0.228), bevel=0.003, segs=1, uv_scale=1.0)
                gw.bm_box(bm, (px, 0.402, bz), (0.024, 0.026, 0.205), bevel=0.003, segs=1, uv_scale=1.0)

    pc.bm_obj("plant_lkr_bench_pedestals", pedestals, [m["cast_iron"]], parent=root, smooth_angle=42)

    # Lived-in worker gear neatly ON and UNDER the locker room oak benches (strictly within bench Z footprint and
    # clear of Roger's standing spot, listen spot, and sitting coworker at x = 25.0!).
    def bench_props(bm):
        # mat 0: canvas gym bag twill, mat 1: dark rubber/nylon straps & lugged boot soles, mat 2: scuffed leather work boots,
        # mat 3: vintage painted steel lunchbox (hammertone green/slate), mat 4: chrome latches & handle hardware,
        # mat 5: red cooler body, mat 6: white cooler lid
        yb = 0.464

        def add_duffel(cx, cz, yaw_deg):
            rot = Matrix.Rotation(math.radians(yaw_deg), 3, "Z")
            ca, sa = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
            # Soft cylindrical-box canvas gym bag resting flat on the bench (0.44m x 0.21m x 0.20m)
            gw.bm_box(bm, (cx, yb + 0.095, cz), (0.42, 0.185, 0.195), mat=0, bevel=0.055, segs=2, rot=rot, uv_scale=1.6)
            # Side end pockets + dark nylon wraparound webbing straps & arched carry handles
            for sx in (-0.215, 0.215):
                gw.bm_box(bm, (cx + sx * ca, yb + 0.088, cz - sx * sa), (0.042, 0.155, 0.165), mat=0, bevel=0.025, segs=1, rot=rot, uv_scale=1.6)
            for sx in (-0.09, 0.09):
                gw.bm_box(bm, (cx + sx * ca, yb + 0.096, cz - sx * sa), (0.026, 0.192, 0.202), mat=1, bevel=0.004, segs=1, rot=rot, uv_scale=1.0)
            # Top zipper track + draped carry handle arch
            gw.bm_box(bm, (cx, yb + 0.188, cz), (0.36, 0.008, 0.014), mat=4, rot=rot, uv_scale=1.0)
            h_pts = [
                (cx - 0.09 * ca, yb + 0.182, cz + 0.09 * sa + 0.07),
                (cx - 0.05 * ca, yb + 0.245, cz + 0.05 * sa + 0.06),
                (cx + 0.05 * ca, yb + 0.245, cz - 0.05 * sa + 0.06),
                (cx + 0.09 * ca, yb + 0.182, cz - 0.09 * sa + 0.07),
            ]
            gw.bm_tube(bm, h_pts, 0.008, mat=1, segs=6)

        def add_lunch_pail(cx, cz, yaw_deg):
            rot = Matrix.Rotation(math.radians(yaw_deg), 3, "Z")
            ca, sa = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
            # Classic 1990s domed metal worker's lunch pail (0.26m x 0.19m x 0.13m)
            gw.bm_box(bm, (cx, yb + 0.058, cz), (0.255, 0.116, 0.130), mat=3, bevel=0.008, segs=2, rot=rot, uv_scale=1.4)
            gw.bm_cyl(bm, (cx - 0.125 * ca, yb + 0.116, cz + 0.125 * sa),
                      (cx + 0.125 * ca, yb + 0.116, cz - 0.125 * sa), 0.064, mat=3, segs=18)
            gw.bm_box(bm, (cx + 0.068 * sa, yb + 0.108, cz + 0.068 * ca), (0.026, 0.044, 0.012), mat=4, rot=rot, uv_scale=1.0)
            h_pts = [
                (cx - 0.058 * ca, yb + 0.178, cz + 0.058 * sa),
                (cx - 0.052 * ca, yb + 0.214, cz + 0.052 * sa),
                (cx + 0.052 * ca, yb + 0.214, cz - 0.052 * sa),
                (cx + 0.058 * ca, yb + 0.178, cz - 0.058 * sa),
            ]
            gw.bm_tube(bm, h_pts, 0.004, mat=4, segs=6)
            gw.bm_cyl(bm, (cx - 0.036 * ca, yb + 0.214, cz + 0.036 * sa),
                      (cx + 0.036 * ca, yb + 0.214, cz - 0.036 * sa), 0.009, mat=1, segs=8)

        def add_boot_pair(cx, cz, yaw_deg):
            # Pair of rugged steel-toe leather work boots tucked neatly under the bench slats
            for side, (dx_l, dz_l, da) in ((-1, (-0.068, 0.00, -7.0)), (1, (0.068, 0.018, 11.0))):
                ang = math.radians(yaw_deg + da)
                ca, sa = math.cos(ang), math.sin(ang)
                rot = Matrix.Rotation(ang, 3, "Z")
                bx = cx + dx_l * math.cos(math.radians(yaw_deg)) - dz_l * math.sin(math.radians(yaw_deg))
                bz = cz + dx_l * math.sin(math.radians(yaw_deg)) + dz_l * math.cos(math.radians(yaw_deg))
                # Lugged black rubber outsole & heel block
                gw.bm_box(bm, (bx, 0.015, bz), (0.104, 0.030, 0.275), mat=1, bevel=0.008, segs=1, rot=rot, uv_scale=1.0)
                # Rounded steel-toe vamp + mid foot
                gw.bm_box(bm, (bx, 0.052, bz + 0.025 * ca), (0.098, 0.068, 0.245), mat=2, bevel=0.024, segs=2, rot=rot, uv_scale=1.2)
                # Padded laced ankle shaft rising neatly under bench (y = 0.07..0.21)
                gw.bm_box(bm, (bx - 0.055 * sa, 0.135, bz - 0.055 * ca), (0.094, 0.145, 0.125), mat=2, bevel=0.020, segs=2, rot=rot, uv_scale=1.2)
                # Dark padded ankle collar lip
                gw.bm_box(bm, (bx - 0.055 * sa, 0.205, bz - 0.055 * ca), (0.098, 0.024, 0.130), mat=1, bevel=0.008, segs=1, rot=rot, uv_scale=1.0)

        def add_under_cooler(cx, cz, yaw_deg):
            rot = Matrix.Rotation(math.radians(yaw_deg), 3, "Z")
            gw.bm_box(bm, (cx, 0.082, cz), (0.28, 0.164, 0.19), mat=5, bevel=0.014, segs=2, rot=rot, uv_scale=1.0)
            gw.bm_box(bm, (cx, 0.200, cz), (0.286, 0.082, 0.172), mat=6, bevel=0.018, segs=2, rot=rot, uv_scale=1.0)
            gw.bm_box(bm, (cx, 0.258, cz), (0.18, 0.022, 0.028), mat=6, bevel=0.005, segs=1, rot=rot, uv_scale=1.0)

        # Roger's aisle bench (AISLE_Z[1]): clearly visible in 04_locker_room_wide.png, all x <= 24.0 (1.0m+ clear of sitter at 25.0!)
        bz_r = AISLE_Z[1]
        add_duffel(22.18, bz_r, 6.0)
        add_lunch_pail(23.58, bz_r, -14.0)
        add_under_cooler(21.85, bz_r, 8.0)
        add_boot_pair(22.64, bz_r, 12.0)
        add_boot_pair(23.86, bz_r, -165.0)
        # South aisle bench (AISLE_Z[0]): extra lived-in worker gear
        bz_s = AISLE_Z[0]
        add_duffel(22.65, bz_s, -9.0)
        add_lunch_pail(24.22, bz_s, 11.0)
        add_boot_pair(23.42, bz_s, -8.0)

    bp_o = pc.bm_obj("plant_lkr_bench_props", bench_props,
                     [m["work_twill"], m["rubber_black"], m["oak_wood"], m["thermos_green"], m["chrome"], m["ext_red"], m["porcelain"]],
                     parent=root, smooth_angle=42)
    bp_v = pc.world_verts(bp_o)
    # Navy canvas twill for gym bags resting on top of the bench (y > 0.45), scuffed brown leather for work boots below.
    bp_col = np.where((bp_v[:, 1] > 0.45)[:, None],
                      np.array(pc.hexc("#2b4260"), dtype=np.float32)[None, :],
                      np.array(pc.hexc("#5e3d24"), dtype=np.float32)[None, :])
    pc.tint(bp_o, bp_col)

    # Hard hats & folded shop coveralls seated cleanly on FLAT surfaces (oak locker benches & north hard-hat shelf) -
    # NEVER perched on the steep 23.9 deg sloped locker roofs!
    def locker_top_props(bm):
        # mat 0: scuffed yellow/white plastic hard hats (vertex-tinted), mat 1: dark-blue shop cotton twill (folded coveralls/rags)
        def add_flat_hardhat(px, py, pz, yaw_deg=0.0):
            gw.bm_lathe(bm, (px, py, pz), (0, 1, 0), [
                (0.0, 0.0), (0.145, 0.0), (0.148, 0.008), (0.118, 0.018), (0.114, 0.068),
                (0.098, 0.115), (0.064, 0.140), (0.0, 0.148),
            ], mat=0, segs=22)
            rot_h = Matrix.Rotation(math.radians(yaw_deg), 3, "Z")
            gw.bm_box(bm, (px, py + 0.132, pz), (0.026, 0.026, 0.185), mat=0,
                      bevel=0.006, segs=1, rot=rot_h, uv_scale=1.0)

        # 1. Yellow hard hat seated flat on Roger's aisle oak bench (between duffel at 22.18 and lunch pail at 23.58,
        # clearly visible in 07_locker_room_wide.png and > 2 m clear of seated coworker at 25.0!).
        add_flat_hardhat(22.92, 0.464, AISLE_Z[1], yaw_deg=18.0)
        # 2. Additional yellow & white hard hats resting flat on the dedicated north wall hard-hat shelf (y = 1.99, z = z1 + 0.16).
        add_flat_hardhat(21.85, 1.990, z1 + 0.16, yaw_deg=-12.0)
        add_flat_hardhat(24.10, 1.990, z1 + 0.16, yaw_deg=24.0)

        # 3. Folded dark-blue shop coveralls neatly stacked on the flat south aisle bench & north hard-hat shelf.
        for (rx_p, ry_p, rz_p, layers) in ((23.45, 0.464, AISLE_Z[0], 2), (22.95, 1.990, z1 + 0.16, 3)):
            for li in range(layers):
                w_l = 0.26 - li * 0.018
                d_l = 0.20 - li * 0.012
                gw.bm_box(bm, (rx_p + (li - 1) * 0.006, ry_p + 0.013 + li * 0.026, rz_p),
                          (w_l, 0.026, d_l), mat=1, bevel=0.008, segs=2, uv_scale=3.0)

    ltp = pc.bm_obj("plant_lkr_top_props", locker_top_props, [m["plastic"], m["work_twill"]], parent=root, smooth_angle=45)
    lq = pc.world_verts(ltp)
    # Assign scuffed yellow/white colors to hard hats and dark shop-navy to folded coveralls by world position.
    lcols = np.broadcast_to(np.array(pc.hexc("#22344d"), dtype=np.float32), (len(lq), 3)).copy()
    hat_centers = [(22.92, AISLE_Z[1], C["yellow"]), (21.85, z1 + 0.16, C["yellow"]), (24.10, z1 + 0.16, C["white"])]
    for hx, hz, hcol in hat_centers:
        sel = (np.abs(lq[:, 0] - hx) < 0.20) & (np.abs(lq[:, 2] - hz) < 0.20)
        scuff = 0.88 + 0.12 * np.sin(lq[sel, 0] * 45.0 + lq[sel, 2] * 33.0)
        lcols[sel] = np.array(hcol, dtype=np.float32)[None, :] * scuff[:, None]
    pc.tint(ltp, lcols)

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

    # Changing corner (northeast): beige baked-enamel steel partitions on pilasters with brushed aluminum
    # overhead headrail, stainless floor plinth shoes, mounting U-brackets, barrel hinges, door stop trim,
    # and slide-bolt latch housing on the visible entry edge.
    cx0, cz0, cx1 = CHANGE

    def partitions(bm):
        # mat 0: beige baked-enamel panels & pilasters, mat 1: brushed aluminum/stainless headrail, hinges, shoes & trim,
        # mat 2: chrome latch bolt/knob & fasteners, mat 3: dark rubber bumper pads & latch slot
        gw.bm_box(bm, (cx0, 1.03, (cz0 + z1) / 2), (0.025, 1.45, cz0 - z1), mat=0, uv_scale=1.0)
        gw.bm_box(bm, ((cx0 + cx1) / 2, 1.03, cz0), (cx1 - cx0, 1.45, 0.025), mat=0, uv_scale=1.0)
        gw.bm_box(bm, (cx0, 1.0, cz0), (0.06, 2.0, 0.06), mat=0, bevel=0.003, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (cx1, 1.0, cz0), (0.06, 2.0, 0.06), mat=0, bevel=0.003, segs=1, uv_scale=1.0)
        # Interior coat hooks on the side partition panel
        for zz in (z1 + 0.35, z1 + 0.85, z1 + 1.35):
            gw.bm_cyl(bm, (cx0 + 0.013, 1.62, zz), (cx0 + 0.08, 1.66, zz), 0.008, mat=2, segs=8)
        # Brushed stainless wrap-around pilaster floor shoes anchored cleanly to the tile floor (y = 0.0..0.095)
        for px_p in (cx0, cx1):
            gw.bm_box(bm, (px_p, 0.048, cz0), (0.070, 0.096, 0.070), mat=1, bevel=0.003, segs=1, uv_scale=1.5)
        # Continuous extruded brushed-aluminum overhead anti-grip headrail tying pilasters into north & east walls
        gw.bm_box(bm, ((cx0 + x1) * 0.5, 2.022, cz0), (x1 - cx0 + 0.06, 0.046, 0.056), mat=1, bevel=0.004, segs=1, uv_scale=1.5)
        gw.bm_box(bm, (cx0, 2.022, (cz0 + z1) * 0.5), (0.056, 0.046, cz0 - z1 + 0.06), mat=1, bevel=0.004, segs=1, uv_scale=1.5)
        # Wall & headrail mounting flange brackets where headrail meets the east and north cinderblock walls
        gw.bm_box(bm, (x1 - 0.008, 2.022, cz0), (0.016, 0.078, 0.086), mat=1, bevel=0.002, segs=1, uv_scale=1.5)
        gw.bm_box(bm, (cx0, 2.022, z1 + 0.008), (0.086, 0.078, 0.016), mat=1, bevel=0.002, segs=1, uv_scale=1.5)
        # Brushed aluminum top & bottom edge-cap trim channels framing the front & side partition panels
        for y_cap in (0.305, 1.755):
            gw.bm_box(bm, ((cx0 + cx1) * 0.5, y_cap, cz0), (cx1 - cx0 - 0.05, 0.014, 0.032), mat=1, bevel=0.002, segs=1, uv_scale=1.5)
            gw.bm_box(bm, (cx0, y_cap, (cz0 + z1) * 0.5), (0.032, 0.014, cz0 - z1 - 0.05), mat=1, bevel=0.002, segs=1, uv_scale=1.5)
        # Brushed aluminum U-bracket mounting stirrups clamping the panels to pilasters and north wall
        for y_br in (0.44, 1.03, 1.62):
            gw.bm_box(bm, (cx0 + 0.038, y_br, cz0), (0.036, 0.056, 0.040), mat=1, bevel=0.002, segs=1, uv_scale=1.5)
            gw.bm_box(bm, (cx1 - 0.038, y_br, cz0), (0.036, 0.056, 0.040), mat=1, bevel=0.002, segs=1, uv_scale=1.5)
            gw.bm_box(bm, (cx0, y_br, cz0 - 0.038), (0.040, 0.056, 0.036), mat=1, bevel=0.002, segs=1, uv_scale=1.5)
            gw.bm_box(bm, (cx0, y_br, z1 + 0.020), (0.048, 0.056, 0.040), mat=1, bevel=0.002, segs=1, uv_scale=1.5)
        # Visible entry-edge hardware along the east pilaster (cx1 = 28.2, z = -15.2):
        # 1) Full-height brushed aluminum door-stop / strike-keeper channel + dark rubber bumper pads
        gw.bm_box(bm, (cx1 + 0.036, 1.03, cz0), (0.016, 1.46, 0.044), mat=1, bevel=0.002, segs=1, uv_scale=1.5)
        for y_pad in (0.50, 1.03, 1.56):
            gw.bm_box(bm, (cx1 + 0.045, y_pad, cz0 - 0.008), (0.009, 0.038, 0.016), mat=3, bevel=0.002, segs=1, uv_scale=1.0)
        # 2) Three brushed-aluminum heavy-duty stall hinge barrels + wrap-around mounting leaves + chrome screw heads
        for y_hg in (0.42, 1.03, 1.66):
            # Wrap-around leaf plates hugging both front (+z) and back (-z) faces of the pilaster edge
            gw.bm_box(bm, (cx1 + 0.012, y_hg, cz0 + 0.032), (0.044, 0.072, 0.007), mat=1, bevel=0.0015, segs=1, uv_scale=1.5)
            gw.bm_box(bm, (cx1 + 0.012, y_hg, cz0 - 0.032), (0.044, 0.072, 0.007), mat=1, bevel=0.0015, segs=1, uv_scale=1.5)
            # Cylindrical brushed-aluminum gravity hinge barrel & chrome pin cap
            gw.bm_cyl(bm, (cx1 + 0.044, y_hg - 0.046, cz0 + 0.012), (cx1 + 0.044, y_hg + 0.046, cz0 + 0.012), 0.0135, mat=1, segs=14)
            gw.bm_cyl(bm, (cx1 + 0.044, y_hg + 0.046, cz0 + 0.012), (cx1 + 0.044, y_hg + 0.052, cz0 + 0.012), 0.010, mat=2, segs=12)
            gw.bm_cyl(bm, (cx1 + 0.044, y_hg - 0.052, cz0 + 0.012), (cx1 + 0.044, y_hg - 0.046, cz0 + 0.012), 0.010, mat=2, segs=12)
            # Pair of chrome mounting screw heads on front (+z) hinge leaf
            for dy_s in (-0.020, 0.020):
                gw.bm_cyl(bm, (cx1 + 0.006, y_hg + dy_s, cz0 + 0.034), (cx1 + 0.006, y_hg + dy_s, cz0 + 0.039), 0.0045, mat=2, segs=8)
        # 3) Heavy brushed-aluminum & chrome slide-bolt latch housing & keeper plate (y = 1.06, front & side faces)
        yl = 1.06
        gw.bm_box(bm, (cx1 - 0.002, yl, cz0 + 0.034), (0.056, 0.115, 0.012), mat=1, bevel=0.0025, segs=1, uv_scale=1.5)
        # Recessed dark emergency-release slot + chrome occupancy screw boss on exterior (+z) face
        gw.bm_box(bm, (cx1 - 0.002, yl + 0.022, cz0 + 0.041), (0.026, 0.008, 0.004), mat=3, uv_scale=1.0)
        gw.bm_cyl(bm, (cx1 - 0.002, yl - 0.022, cz0 + 0.038), (cx1 - 0.002, yl - 0.022, cz0 + 0.046), 0.011, mat=2, segs=12)
        # Protruding chrome slide-bolt bar & knurled sliding handle knob on the strike edge
        gw.bm_box(bm, (cx1 + 0.044, yl, cz0 - 0.004), (0.022, 0.072, 0.028), mat=1, bevel=0.002, segs=1, uv_scale=1.5)
        gw.bm_box(bm, (cx1 + 0.046, yl, cz0 - 0.004), (0.032, 0.020, 0.012), mat=2, bevel=0.002, segs=1, uv_scale=1.0)
        gw.bm_cyl(bm, (cx1 + 0.024, yl, cz0 - 0.030), (cx1 + 0.024, yl, cz0 - 0.054), 0.010, mat=2, segs=12)

    pt = pc.bm_obj("plant_lkr_partitions", partitions,
                   [m["paint"], m["thermos_steel"], m["chrome"], m["rubber_black"]],
                   parent=root, smooth_angle=35)
    pc.tint(pt, C["beige"], grime=lambda q: 0.85 + 0.15 * np.clip((q[:, 1] - 0.3) / 1.0, 0, 1))

    def change_bench(bm):
        # Matching varnished oak plank slats & cast-iron pedestals inside the changing corner.
        blen = x1 - cx0 - 0.1
        bxc = (cx0 + x1) * 0.5
        cz_b = z1 + 0.22
        for si in (-1, 0, 1):
            gw.bm_box(bm, (bxc, 0.444, cz_b + si * 0.082), (blen, 0.040, 0.076), mat=0, bevel=0.007, segs=2, uv_scale=1.6)
        for xx in (cx0 + 0.25, x1 - 0.25):
            gw.bm_lathe(bm, (xx, 0.0, cz_b), (0, 1, 0), [
                (0.0, 0.0), (0.085, 0.0), (0.085, 0.012), (0.042, 0.042), (0.028, 0.415), (0.0, 0.415),
            ], mat=1, segs=16)
            gw.bm_box(bm, (xx, 0.418, cz_b), (0.068, 0.012, 0.23), mat=1, bevel=0.002, segs=1, uv_scale=1.0)

    cb = pc.bm_obj("plant_lkr_change_bench", change_bench, [m["oak_wood"], m["cast_iron"]], parent=root, smooth_angle=42)
    pc.tint(cb, (0.96, 0.94, 0.90))

    # East-wall locker-room wash station (x = 29.0, z = -11.2..-13.5, strictly clear of showers door, coworkers, and changing corner):
    # two wall-hung porcelain hand-wash basins, brushed-stainless framed mirror, wall-mounted brushed-steel paper towel
    # dispenser & soap dispensers, and a yellow CAUTION WET FLOOR A-frame cone tucked neatly against the wash-area corner wall.
    def wash_station(bm):
        # mat 0: glazed porcelain basins, mat 1: brushed stainless mirror frame & dispensers, mat 2: mirror glass,
        # mat 3: chrome faucets & P-traps, mat 4: dark drain grates/trim, mat 5: white paper towel & translucent soap tank
        xw = x1
        # Brushed-stainless framed reflective silvered-glass mirror above the wash basins (z = -12.42, y = 1.56).
        mz, my, mw, mh = -12.42, 1.56, 1.52, 0.72
        gw.bm_box(bm, (xw - 0.010, my, mz), (0.020, mh + 0.044, mw + 0.044), mat=1, bevel=0.004, segs=1, uv_scale=1.5)
        # Thin dark inner shadow rabbet framing the crisp silvered glass pane.
        gw.bm_box(bm, (xw - 0.019, my, mz), (0.004, mh + 0.012, mw + 0.012), mat=4, uv_scale=1.0)
        gw.bm_box(bm, (xw - 0.0215, my, mz), (0.004, mh, mw), mat=2, uv_scale=1.0)
        # Stainless bottom toiletry ledge under the mirror (y = 1.17, clear of soap dispensers below!)
        gw.bm_box(bm, (xw - 0.052, my - mh * 0.5 - 0.030, mz), (0.104, 0.014, mw + 0.04), mat=1, bevel=0.002, segs=1, uv_scale=1.5)

        # Two wall-hung glazed porcelain hand-wash basins with concave bowls, chrome faucets, drain grates, and P-traps
        for sz in (-11.95, -12.90):
            sy = 0.84
            # Back splash lip + outer porcelain rim enclosing a recessed concave bowl
            gw.bm_box(bm, (xw - 0.020, sy + 0.045, sz), (0.040, 0.14, 0.52), mat=0, bevel=0.008, segs=2, uv_scale=1.0)
            gw.bm_box(bm, (xw - 0.065, sy, sz), (0.130, 0.095, 0.52), mat=0, bevel=0.010, segs=2, uv_scale=1.0)
            gw.bm_box(bm, (xw - 0.385, sy, sz), (0.070, 0.095, 0.52), mat=0, bevel=0.010, segs=2, uv_scale=1.0)
            for sgn_z in (-1.0, 1.0):
                gw.bm_box(bm, (xw - 0.225, sy, sz + sgn_z * 0.222), (0.34, 0.095, 0.076), mat=0, bevel=0.010, segs=2, uv_scale=1.0)
            # Sunken porcelain bowl bottom + tapered under-bowl apron
            gw.bm_box(bm, (xw - 0.225, sy - 0.042, sz), (0.28, 0.032, 0.38), mat=0, bevel=0.008, segs=2, uv_scale=1.0)
            gw.bm_box(bm, (xw - 0.20, sy - 0.092, sz), (0.26, 0.088, 0.34), mat=0, bevel=0.016, segs=2, uv_scale=1.0)
            # Chrome drain ring + dark center bore
            gw.bm_cyl(bm, (xw - 0.21, sy - 0.026, sz), (xw - 0.21, sy - 0.021, sz), 0.028, mat=3, segs=16)
            gw.bm_cyl(bm, (xw - 0.21, sy - 0.025, sz), (xw - 0.21, sy - 0.019, sz), 0.019, mat=4, segs=14)
            # Chrome deck-mounted dual-handle faucet + curved gooseneck spout
            gw.bm_box(bm, (xw - 0.072, sy + 0.056, sz), (0.048, 0.018, 0.165), mat=3, bevel=0.004, segs=1, uv_scale=1.0)
            for dz_h in (-0.062, 0.062):
                gw.bm_cyl(bm, (xw - 0.072, sy + 0.065, sz + dz_h), (xw - 0.072, sy + 0.098, sz + dz_h), 0.012, mat=3, segs=10)
                gw.bm_box(bm, (xw - 0.088, sy + 0.098, sz + dz_h), (0.042, 0.010, 0.012), mat=3, bevel=0.002, segs=1, uv_scale=1.0)
            sp_pts = [
                (xw - 0.072, sy + 0.065, sz),
                (xw - 0.078, sy + 0.145, sz),
                (xw - 0.125, sy + 0.175, sz),
                (xw - 0.178, sy + 0.155, sz),
                (xw - 0.185, sy + 0.128, sz),
            ]
            gw.bm_tube(bm, sp_pts, 0.009, mat=3, segs=10)
            # Exposed chrome P-trap & wall supply stop valves underneath
            gw.bm_cyl(bm, (xw - 0.21, sy - 0.28, sz), (xw - 0.21, sy - 0.12, sz), 0.018, mat=3, segs=12)
            gw.bm_cyl(bm, (xw, sy - 0.24, sz), (xw - 0.21, sy - 0.24, sz), 0.018, mat=3, segs=12)
            for dz_v in (-0.09, 0.09):
                gw.bm_cyl(bm, (xw, sy - 0.22, sz + dz_v), (xw - 0.08, sy - 0.22, sz + dz_v), 0.007, mat=3, segs=8)
                gw.bm_cyl(bm, (xw - 0.08, sy - 0.22, sz + dz_v), (xw - 0.08, sy - 0.06, sz + dz_v), 0.006, mat=3, segs=8)

        # Wall-mounted brushed-steel C-fold paper towel dispenser beside the mirror (z = -11.34, y = 1.40)
        ptz, pty = -11.34, 1.40
        gw.bm_box(bm, (xw - 0.058, pty, ptz), (0.116, 0.38, 0.27), mat=1, bevel=0.006, segs=2, uv_scale=1.8)
        gw.bm_box(bm, (xw - 0.117, pty + 0.155, ptz), (0.004, 0.014, 0.014), mat=3, uv_scale=1.0)  # key lock
        # Dark bottom towel dispensing slot + folded white paper towel sheet peeking out
        gw.bm_box(bm, (xw - 0.065, pty - 0.188, ptz), (0.044, 0.008, 0.21), mat=4, uv_scale=1.0)
        gw.bm_box(bm, (xw - 0.072, pty - 0.214, ptz), (0.006, 0.052, 0.185), mat=5, bevel=0.001, segs=1, uv_scale=1.0)

        # Two wall-mounted brushed-steel liquid soap dispensers cleanly below the mirror ledge (y = 1.03, clear of y=1.17 ledge!)
        for spz in (-11.62, -12.42):
            spy = 1.03
            gw.bm_box(bm, (xw - 0.044, spy, spz), (0.088, 0.165, 0.098), mat=1, bevel=0.006, segs=2, uv_scale=2.0)
            gw.bm_box(bm, (xw - 0.088, spy + 0.012, spz), (0.006, 0.068, 0.020), mat=5, uv_scale=1.0)  # level window
            gw.bm_box(bm, (xw - 0.080, spy - 0.064, spz), (0.024, 0.036, 0.048), mat=3, bevel=0.003, segs=1, uv_scale=1.0)  # push paddle
            gw.bm_cyl(bm, (xw - 0.058, spy - 0.098, spz), (xw - 0.058, spy - 0.080, spz), 0.006, mat=3, segs=8)

    pc.bm_obj("plant_lkr_wash_station", wash_station,
              [m["porcelain"], m["thermos_steel"], m["mirror"], m["chrome"], m["rubber_black"], m["ceil_trim"]],
              parent=root, smooth_angle=40)

    # Weathered, slightly dented galvanized/steel open-top waste bin with dark liner rim and crumpled paper towels
    # placed directly beneath the stainless paper-towel dispenser (z = -11.34, snug against east wall x = 28.73..28.97,
    # shallower than the porcelain sinks at x = 28.58 and 100% clear of the player walk path!).
    def wash_wastebin(bm):
        # mat 0: weathered galvanized steel shell, mat 1: dark rubber base & rim trim, mat 2: dark plastic liner, mat 3: crumpled paper towels
        bx, bz = x1 - 0.155, -11.34
        w0x, w0z = 0.21, 0.30   # bottom footprint
        w1x, w1z = 0.24, 0.35   # top open mouth (slightly flared rectangular shop wastebasket)
        bh = 0.54
        # Grounded dark rubber floor-guard base bumper ring (flush on floor y = 0.0)
        gw.bm_box(bm, (bx, 0.012, bz), (w0x + 0.012, 0.024, w0z + 0.012), mat=1, bevel=0.004, segs=1, uv_scale=1.5)
        # Tapered multi-ring galvanized sheet-metal bin walls with subtle organic industrial dents
        n_rings = 7
        rings = []
        for ir in range(n_rings):
            t = ir / (n_rings - 1)
            yy = 0.022 + t * (bh - 0.022)
            hx = 0.5 * (w0x + (w1x - w0x) * t)
            hz = 0.5 * (w0z + (w1z - w0z) * t)
            # Subtle smooth sheet-metal wear bow on front (-x) and south (+z) panels (no harsh triangulation crease).
            dent_f = -0.0032 * math.sin(t * math.pi)
            dent_s = -0.0024 * math.sin(t * math.pi)
            pts = [
                (bx - hx - dent_f * 0.4, yy, bz - hz),
                (bx - hx - dent_f, yy, bz),
                (bx - hx - dent_f * 0.3, yy, bz + hz),
                (bx, yy, bz + hz + dent_s),
                (bx + hx, yy, bz + hz),
                (bx + hx, yy, bz),
                (bx + hx, yy, bz - hz),
                (bx, yy, bz - hz),
            ]
            rings.append([bm.verts.new(gw.g2b(*p)) for p in pts])
        for ir in range(n_rings - 1):
            r0, r1 = rings[ir], rings[ir + 1]
            m_ring = len(r0)
            for k in range(m_ring):
                kn = (k + 1) % m_ring
                try:
                    f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
                    f.material_index = 0
                except ValueError:
                    pass
        # Rolled top galvanized bead rim + overhanging dark trash liner collar + dark interior well
        t_rim = 0.016
        gw.bm_box(bm, (bx - w1x * 0.5, bh + 0.008, bz), (t_rim, 0.020, w1z + t_rim), mat=0, bevel=0.005, segs=2, uv_scale=2.0)
        gw.bm_box(bm, (bx + w1x * 0.5, bh + 0.008, bz), (t_rim, 0.020, w1z + t_rim), mat=0, bevel=0.005, segs=2, uv_scale=2.0)
        gw.bm_box(bm, (bx, bh + 0.008, bz - w1z * 0.5), (w1x + t_rim, 0.020, t_rim), mat=0, bevel=0.005, segs=2, uv_scale=2.0)
        gw.bm_box(bm, (bx, bh + 0.008, bz + w1z * 0.5), (w1x + t_rim, 0.020, t_rim), mat=0, bevel=0.005, segs=2, uv_scale=2.0)
        # Folded dark trash liner skirt hugging upper outer lip + recessed interior dark liner floor at y = 0.34
        gw.bm_box(bm, (bx - w1x * 0.5 - 0.006, bh - 0.024, bz), (0.006, 0.068, w1z + 0.018), mat=2, bevel=0.002, segs=1, uv_scale=2.0)
        gw.bm_box(bm, (bx, bh - 0.024, bz + w1z * 0.5 + 0.006), (w1x + 0.018, 0.068, 0.006), mat=2, bevel=0.002, segs=1, uv_scale=2.0)
        gw.bm_box(bm, (bx, bh - 0.024, bz - w1z * 0.5 - 0.006), (w1x + 0.018, 0.068, 0.006), mat=2, bevel=0.002, segs=1, uv_scale=2.0)
        gw.bm_box(bm, (bx, 0.35, bz), (w1x - 0.025, 0.04, w1z - 0.025), mat=2, uv_scale=2.0)
        # Heap of 9 crumpled white/off-white used paper towels nestled visibly inside the open top mouth!
        tw_specs = [
            (-0.045, 0.43, -0.085, 0.068, 0.052, 0.072, 0.4, 0.6, 0.2),
            (0.032, 0.44, -0.052, 0.074, 0.056, 0.064, -0.5, 0.3, 0.8),
            (-0.015, 0.45, 0.018, 0.082, 0.060, 0.078, 0.7, -0.4, 0.3),
            (0.048, 0.43, 0.075, 0.066, 0.054, 0.070, 0.2, 0.9, -0.4),
            (-0.052, 0.46, 0.088, 0.062, 0.050, 0.066, -0.6, 0.2, 0.5),
            (-0.028, 0.50, -0.035, 0.070, 0.052, 0.062, 0.5, 0.8, -0.3),
            (0.018, 0.51, 0.045, 0.076, 0.056, 0.068, -0.3, -0.6, 0.7),
            (-0.005, 0.535, -0.008, 0.064, 0.048, 0.058, 0.9, 0.3, -0.5),
            (0.038, 0.49, -0.095, 0.058, 0.046, 0.060, -0.4, 0.7, 0.4),
        ]
        for (ox, oy, oz, sx, sy, sz, rx, ry, rz) in tw_specs:
            rot = Matrix.Rotation(rz, 3, "Z") @ Matrix.Rotation(ry, 3, "Y") @ Matrix.Rotation(rx, 3, "X")
            # Faceted crumpled paper wad built from beveled icosphere/box + protruding folded paper flap
            gw.bm_box(bm, (bx + ox, oy, bz + oz), (sx, sy, sz), mat=3, bevel=0.018, segs=1, rot=rot, uv_scale=3.0)
            gw.bm_box(bm, (bx + ox + 0.012, oy + 0.018, bz + oz - 0.008), (sx * 0.78, 0.008, sz * 0.82),
                      mat=3, bevel=0.002, segs=1, rot=rot @ Matrix.Rotation(0.55, 3, "X"), uv_scale=3.0)

    wb = pc.bm_obj("plant_lkr_wash_wastebin", wash_wastebin,
                   [m["steel"], m["rubber_black"], m["liner_bag"], m["paper"]],
                   parent=root, smooth_angle=60)
    # Tint galvanized bin weathered brushed galvanized steel (0.68, 0.70, 0.72) & paper towels warm off-white.
    wb_me = wb.data
    wb_c = np.ones((len(wb_me.vertices), 3), dtype=np.float32)
    for poly in wb_me.polygons:
        if poly.material_index == 0:
            wb_c[list(poly.vertices)] = (0.68, 0.70, 0.72)
        elif poly.material_index == 3:
            wb_c[list(poly.vertices)] = (0.90, 0.88, 0.83)
    gw.set_vertex_colors(wb_me, wb_c)

    # Small yellow CAUTION WET FLOOR A-frame cone tucked neatly against the wash-area corner wall (x = 28.56, z = -10.55).
    def wet_floor_cone(bm):
        # mat 0: molded safety-yellow plastic frame, mat 1: prop_atlas_gloss (CAUTION WET FLOOR graphic)
        wx, wz = 28.56, -10.55
        yaw = math.radians(18.0)
        cy_a, sy_a = math.cos(yaw), math.sin(yaw)
        ch_cone = 0.56
        cw_bot, cw_top = 0.28, 0.20
        spread = 0.155
        thick = 0.012

        def P(lx, ly, lz):
            return (wx + lx * cy_a - lz * sy_a, ly, wz + lx * sy_a + lz * cy_a)

        # Build each angled A-frame leaf directly from exact vertices so the printed CAUTION graphic sits 100% flush!
        tilt = math.atan2(spread, ch_cone)
        for sgn in (-1.0, 1.0):
            nx_l, ny_l = sgn * math.cos(tilt), math.sin(tilt)
            hw_b, hw_t = cw_bot * 0.5, cw_top * 0.5
            # Outer & inner 4 corners of the tapered yellow leaf
            o_bl = P(sgn * spread, 0.0, hw_b)
            o_br = P(sgn * spread, 0.0, -hw_b)
            o_tr = P(sgn * 0.008, ch_cone, -hw_t)
            o_tl = P(sgn * 0.008, ch_cone, hw_t)
            i_bl = P(sgn * spread - nx_l * thick, 0.0, hw_b)
            i_br = P(sgn * spread - nx_l * thick, 0.0, -hw_b)
            i_tr = P(sgn * 0.008 - nx_l * thick, ch_cone, -hw_t)
            i_tl = P(sgn * 0.008 - nx_l * thick, ch_cone, hw_t)
            if sgn > 0:
                pc.bm_quad(bm, o_bl, o_br, o_tr, o_tl, mat=0)
                pc.bm_quad(bm, i_br, i_bl, i_tl, i_tr, mat=0)
                pc.bm_quad(bm, i_bl, o_bl, o_tl, i_tl, mat=0)
                pc.bm_quad(bm, o_br, i_br, i_tr, o_tr, mat=0)
                pc.bm_quad(bm, o_tl, o_tr, i_tr, i_tl, mat=0)
            else:
                pc.bm_quad(bm, o_br, o_bl, o_tl, o_tr, mat=0)
                pc.bm_quad(bm, i_bl, i_br, i_tr, i_tl, mat=0)
                pc.bm_quad(bm, o_bl, i_bl, i_tl, o_tl, mat=0)
                pc.bm_quad(bm, i_br, o_br, o_tr, i_tr, mat=0)
                pc.bm_quad(bm, o_tr, o_tl, i_tl, i_tr, mat=0)
            # Crisp CAUTION WET FLOOR graphic sitting 1.6 mm proud and exactly parallel to the outer leaf face!
            out_off = 0.0018
            y_lo, y_hi = 0.08, 0.48
            t_lo, t_hi = y_lo / ch_cone, y_hi / ch_cone
            x_lo = sgn * (spread * (1.0 - t_lo) + 0.008 * t_lo) + nx_l * out_off
            x_hi = sgn * (spread * (1.0 - t_hi) + 0.008 * t_hi) + nx_l * out_off
            y_lo_o = y_lo + ny_l * out_off
            y_hi_o = y_hi + ny_l * out_off
            hw_lo = (hw_b * (1.0 - t_lo) + hw_t * t_lo) * 0.86
            hw_hi = (hw_b * (1.0 - t_hi) + hw_t * t_hi) * 0.86
            if sgn > 0:
                a = P(x_lo, y_lo_o, hw_lo)
                b = P(x_lo, y_lo_o, -hw_lo)
                c = P(x_hi, y_hi_o, -hw_hi)
                d = P(x_hi, y_hi_o, hw_hi)
            else:
                a = P(x_lo, y_lo_o, -hw_lo)
                b = P(x_lo, y_lo_o, hw_lo)
                c = P(x_hi, y_hi_o, hw_hi)
                d = P(x_hi, y_hi_o, -hw_hi)
            atlas_quad(bm, a, b, c, d, "wet_floor", mat=1)
        # Top hinge crown & molded carry-handle bar
        rot_yaw = Matrix.Rotation(yaw, 3, "Z")
        gw.bm_box(bm, P(0.0, ch_cone + 0.012, 0.0), (0.028, 0.026, cw_top), mat=0, bevel=0.004, segs=1, rot=rot_yaw, uv_scale=1.0)

    wf_c = pc.bm_obj("plant_lkr_wet_floor_cone", wet_floor_cone, [m["plastic"], m["prop_atlas_gloss"]], parent=root, smooth_angle=None)
    pc.tint(wf_c, C["yellow"])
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
    "plant_entrance_allhands_stage", "plant_entrance_allhands_player", "plant_entrance_allhands_dale",
    "plant_entrance_allhands_crowd_0", "plant_entrance_allhands_crowd_1", "plant_entrance_allhands_crowd_2",
    "plant_entrance_allhands_crowd_3", "plant_entrance_allhands_crowd_4", "plant_entrance_allhands_crowd_5",
    "plant_entrance_allhands_crowd_6", "plant_entrance_allhands_crowd_7",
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
    # Industrial EMT steel conduit runs high along both corridor walls and vestibule, with 4x4 junction boxes,
    # mounting straps, and vertical drops into fire alarm pull-stations, horn-strobes, and light switch plates.
    def conduit(bm):
        ye = CEIL - 0.085
        ye2 = CEIL - 0.145
        # East corridor wall: dual parallel EMT runs + 4x4 galvanized junction boxes + straps
        xe = COR[1] - 0.022
        gw.bm_cyl(bm, (xe, ye, HALL[3] - 0.06), (xe, ye, FLOOR_DOORS_Z + 0.05), 0.011, segs=10)
        gw.bm_cyl(bm, (xe, ye2, HALL[3] - 0.06), (xe, ye2, FLOOR_DOORS_Z + 0.05), 0.009, segs=10)
        z = -5.0
        while z > FLOOR_DOORS_Z + 0.5:
            gw.bm_box(bm, (xe - 0.008, ye, z), (0.048, 0.105, 0.105), bevel=0.004, segs=1, uv_scale=1.0)
            z -= 3.0
        for (dz, y1) in ((-5.12, 1.28), (-7.5, 2.30), (-15.37, 1.30)):
            gw.bm_cyl(bm, (xe, ye, dz), (xe, y1, dz), 0.010, segs=8)
            gw.bm_box(bm, (xe - 0.006, ye, dz), (0.044, 0.088, 0.088), bevel=0.003, segs=1, uv_scale=1.0)
        z = -4.6
        while z > FLOOR_DOORS_Z + 0.3:
            gw.bm_box(bm, (xe - 0.004, ye, z), (0.028, 0.032, 0.020), uv_scale=1.0)
            gw.bm_box(bm, (xe - 0.004, ye2, z), (0.026, 0.028, 0.018), uv_scale=1.0)
            z -= 1.2

        # West corridor wall: EMT run + junction boxes + drops to pull stations, horn-strobe, and break-room switch
        xw = COR[0] + 0.022
        gw.bm_cyl(bm, (xw, ye, HALL[3] - 0.06), (xw, ye, FLOOR_DOORS_Z + 0.05), 0.011, segs=10)
        for zj in (-4.62, -7.2, -10.5, -13.8, -15.62):
            gw.bm_box(bm, (xw + 0.008, ye, zj), (0.046, 0.100, 0.100), bevel=0.004, segs=1, uv_scale=1.0)
        for (dz, y1) in ((-4.62, 1.34), (-5.28, 1.28), (-13.8, 2.30), (-15.62, 1.34)):
            gw.bm_cyl(bm, (xw, ye, dz), (xw, y1, dz), 0.010, segs=8)
        z = -4.8
        while z > FLOOR_DOORS_Z + 0.3:
            gw.bm_box(bm, (xw + 0.004, ye, z), (0.028, 0.032, 0.020), uv_scale=1.0)
            z -= 1.25

        # Vestibule west-wall EMT run feeding entry switch + east-wall horn-strobe drop
        gw.bm_cyl(bm, (HALL[0] + 0.022, ye, EXT_IN - 0.08), (HALL[0] + 0.022, ye, HALL[3] + 0.08), 0.010, segs=8)
        gw.bm_cyl(bm, (HALL[0] + 0.022, ye, -0.65), (HALL[0] + 0.022, 1.28, -0.65), 0.010, segs=8)
        gw.bm_box(bm, (HALL[0] + 0.030, ye, -0.65), (0.044, 0.095, 0.095), bevel=0.003, segs=1, uv_scale=1.0)
        gw.bm_box(bm, (HALL[0] + 0.030, ye, -2.5), (0.044, 0.095, 0.095), bevel=0.003, segs=1, uv_scale=1.0)
        gw.bm_cyl(bm, (HALL[1] - 0.022, ye, -0.8), (HALL[1] - 0.022, 2.30, -0.8), 0.010, segs=8)
        gw.bm_cyl(bm, (0.85, CEIL, EXT_IN - 0.022), (0.85, 1.30, EXT_IN - 0.022), 0.010, segs=8)

    cd = pc.bm_obj("plant_int_conduit", conduit, [m["steel"]], parent=root, smooth_angle=40)
    pc.tint(cd, (0.66, 0.67, 0.66))

    # Brushed-stainless HVAC ceiling exhaust vent grilles (locker room, break room, and main corridor).
    def exhaust_grilles(bm):
        # mat 0: brushed stainless frame & angled louver blades, mat 1: recessed dark plenum box
        grilles = [
            (23.45, -9.27),
            (23.45, -12.18),
            (26.52, -12.18),
            (-1.95, -7.50),
            (0.00, -6.60),
        ]
        for (gx, gz) in grilles:
            sz = 0.56
            # Dark plenum recess just below ceiling plane + beveled stainless perimeter bezel
            gw.bm_box(bm, (gx, CEIL - 0.004, gz), (sz - 0.05, 0.006, sz - 0.05), mat=1, uv_scale=1.0)
            for sgn in (-1.0, 1.0):
                gw.bm_box(bm, (gx, CEIL - 0.008, gz + sgn * (sz * 0.5 - 0.018)), (sz, 0.012, 0.036), mat=0, bevel=0.002, segs=1, uv_scale=1.5)
                gw.bm_box(bm, (gx + sgn * (sz * 0.5 - 0.018), CEIL - 0.008, gz), (0.036, 0.012, sz - 0.068), mat=0, bevel=0.002, segs=1, uv_scale=1.5)
            # Seven crisp stainless louver slats across the diffuser opening
            for li in range(7):
                lz = gz - 0.21 + li * 0.070
                gw.bm_box(bm, (gx, CEIL - 0.010, lz), (sz - 0.072, 0.006, 0.022), mat=0,
                          rot=Matrix.Rotation(math.radians(24), 3, "X"), uv_scale=1.5)

    pc.bm_obj("plant_int_exhaust_grilles", exhaust_grilles, [m["thermos_steel"], m["rubber_black"]], parent=root, smooth_angle=35)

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
        # mat 0: fire-red standpipe enamel, mat 1: brushed-steel ceiling/floor escutcheon flanges & wall clamps
        x, z = COR[0] + 0.09, FLOOR_DOORS_Z + 0.12
        gw.bm_cyl(bm, (x, 0.0, z), (x, CEIL + 0.03, z), 0.055, mat=0, segs=18)
        for y in (0.35, 1.9):
            gw.bm_cyl(bm, (x, y - 0.03, z), (x, y + 0.03, z), 0.075, mat=0, segs=18)
        gw.bm_cyl(bm, (x, 1.2, z), (x + 0.16, 1.2, z), 0.04, mat=0, segs=12)
        gw.bm_cyl(bm, (x + 0.16, 1.2, z), (x + 0.19, 1.2, z), 0.12, mat=0, segs=20, cap=False)
        # Stepped brushed-steel ceiling escutcheon flange + collar ring + 4 flange bolts sealing cleanly into acoustic ceiling.
        gw.bm_cyl(bm, (x, CEIL - 0.012, z), (x, CEIL + 0.003, z), 0.105, mat=1, segs=24)
        gw.bm_cyl(bm, (x, CEIL - 0.034, z), (x, CEIL - 0.012, z), 0.072, mat=1, segs=20)
        for bi in range(4):
            ang = bi * (math.pi * 0.5) + math.pi * 0.25
            bx_r = x + math.cos(ang) * 0.086
            bz_r = z + math.sin(ang) * 0.086
            gw.bm_cyl(bm, (bx_r, CEIL - 0.019, bz_r), (bx_r, CEIL - 0.011, bz_r), 0.0065, mat=1, segs=6)
        # Matching steel floor base escutcheon + wall clamp straps.
        gw.bm_cyl(bm, (x, 0.0, z), (x, 0.016, z), 0.092, mat=1, segs=20)
        for y_c in (0.90, 2.28):
            gw.bm_box(bm, (COR[0] + 0.045, y_c, z), (0.09, 0.026, 0.12), mat=1, bevel=0.002, segs=1, uv_scale=1.0)

    rs = pc.bm_obj("plant_int_sprinkler_riser", riser, [m["paint"], m["thermos_steel"]], parent=root, smooth_angle=40)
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
        # mat 0: corridor vinyl bumper rail body, mat 1: chamfered dark-gray rubber return end caps
        hw = OPEN_W / 2 + 0.06
        fountain_cut = (-11.45 - 0.27, -11.45 + 0.27)  # clean 5 cm margin on both sides of the 0.44 m fountain backsplash
        cap_len = 0.026

        def add_rail_seg(x, nx, z_lo, z_hi):
            if z_hi - z_lo <= cap_len * 2.5:
                return
            # Main extruded vinyl bumper rail body tucked cleanly between chamfered rubber end caps
            zb0, zb1 = z_lo + cap_len, z_hi - cap_len
            gw.bm_box(bm, (x + nx * 0.015, 0.9, (zb0 + zb1) * 0.5), (0.030, 0.14, zb1 - zb0), mat=0, bevel=0.006, segs=1, uv_scale=1.0)
            # Chamfered dark-gray rubber return-to-wall end caps at both ends of every rail run
            for z_end, sgn_z in ((z_lo, 1.0), (z_hi, -1.0)):
                gw.bm_box(bm, (x + nx * 0.0125, 0.9, z_end + sgn_z * cap_len * 0.5),
                          (0.025, 0.136, cap_len), mat=1, bevel=0.008, segs=2, uv_scale=1.0)

        for (x, nx, holes) in ((COR[0], 1, [BREAK_DOOR_Z] + [z for _, z in WEST_DOORS]), (COR[1], -1, [LOCKER_DOOR_Z] + [z for _, z in EAST_DOORS])):
            cuts = [(z - hw, z + hw) for z in holes]
            if nx > 0:
                cuts.append(fountain_cut)
            else:
                cuts.append((SIDE[3] - 0.06, SIDE[2] + 0.06))
            za = HALL[3] - 0.25
            for (h0, h1) in sorted(cuts, key=lambda c: -c[1]):
                if za > h1:
                    add_rail_seg(x, nx, h1, za)
                za = min(za, h0)
            if za > FLOOR_DOORS_Z + 0.3:
                add_rail_seg(x, nx, FLOOR_DOORS_Z + 0.3, za)

    rl = pc.bm_obj("plant_int_bump_rail", rail, [m["plastic"], m["rubber_black"]], parent=root, smooth_angle=35)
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
            "skipNodes": ["plant_int_floor", "plant_int_ceiling", "plant_int_ceiling_trim", "plant_int_exhaust_grilles", "plant_int_troffer_lenses", "plant_int_troffer_frames", "plant_entrance_floor_mat", "plant_int_wear",
                          "plant_entrance_threshold_tape", "plant_entrance_threshold_tape_b", "plant_int_cove_base", "plant_lkr_cove_base",
                          "plant_lkr_floor_drain", "plant_lkr_bench_props", "plant_lkr_wash_wastebin", "plant_brk_wall_art", "plant_brk_south_wall_props", "plant_brk_extinguisher", "plant_entrance_quality_sign"],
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
