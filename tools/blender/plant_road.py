#!/usr/bin/env python3
"""
Epiphany prologue: the drive home (Blender 5.2). The two-lane road in front of Halvorsen Stamping continues east
from where plant_lot.glb ends (x = 180) to a signalized crossroad at x = 560, transitioning from the industrial edge
through a living 1990s Metro Detroit working-class residential corridor (brick and clapboard Michigan ranch/bungalow
houses, driveways, mailboxes, utility poles, autumn trees) to a busy commercial intersection with Oakland Auto Parts,
Macomb Service gas station (with 1990s fuel prices), and Mill Rd Hardware.

Run:   blender --background --python tools/blender/plant_road.py
Writes assets/plant_road.glb and assets/plant_road.json.

Same plant frame as plant_lot.glb: +x east, +z south; the road runs along x between z = 50 and 57.5 (eastbound lane
on the south side, centered on z = 55.6). The runtime loads it with the morning lot, so the drive is one scene.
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
import plant_lot as pl  # noqa: E402

OUT_GLB = os.path.join(gw.REPO_ROOT, "assets", "plant_road.glb")
OUT_JSON = os.path.join(gw.REPO_ROOT, "assets", "plant_road.json")

X0, X1 = 180.0, 660.0           # this GLB's stretch of the road
RZ0, RZ1, RC = 50.0, 57.5, 53.65  # road edges and center line (as in the lot)
LANE_E = 55.6                   # eastbound lane center
LANE_W = 51.7                   # westbound lane center
CROSS_X = 560.0                 # cross road centerline (runs north-south along z)
CW = 3.75                       # half its width
STOP_X = CROSS_X - CW - 2.4     # eastbound stop line (553.85)
RNG = np.random.default_rng(945)

# Working-class Michigan ranch/bungalow houses lining both sides of the corridor.
# (x_center, z_center, side_sign: -1 north facing +z / +1 south facing -z, wall_kind, wall_hex, roof_hex, trim_hex, garage_side, dormer)
HOUSES = [
    # North side (facing south toward road, z ~ 32.5..33.8)
    (380.0, 33.5, -1, "brick", "#8a4a38", "#3a3836", "#e4e0d5", -1, False),
    (412.0, 32.5, -1, "clap",  "#929b94", "#3d3935", "#eae7de",  1, True),
    (444.0, 33.5, -1, "brick", "#9b7e62", "#473c33", "#e8e3d6",  1, False),
    (476.0, 33.0, -1, "clap",  "#7c8b96", "#35383c", "#ebeae2", -1, True),
    # South side (facing north toward road, z ~ 74.5..76.0)
    (330.0, 75.0,  1, "brick", "#874736", "#383635", "#e5e2d8", -1, False),
    (364.0, 75.8,  1, "clap",  "#c2b599", "#463d35", "#ece9e0",  1, True),
    (398.0, 74.8,  1, "clap",  "#8e9699", "#373a3d", "#e9e7df", -1, False),
    (432.0, 74.5,  1, "clap",  "#b8ab8e", "#49413b", "#eceae2",  1, False),
    (466.0, 75.5,  1, "brick", "#7c4234", "#3a3532", "#e4e0d5",  1, True),
    # SW corner neighborhood brick bungalow (west of crossroad sidewalk)
    (524.0, 77.5,  1, "brick", "#94785d", "#3f3833", "#e6e2d7",  1, False),
    # Beyond-intersection continuation houses so looking past the red light never hits empty horizon
    (638.0, 33.5, -1, "brick", "#854b3a", "#3a3734", "#e5e2d8",  1, False),
    (638.0, 75.5,  1, "clap",  "#9b9888", "#3e3b37", "#eae7df", -1, True),
]


def quad_xz(bm, xa, xb, za, zb, y, uv=1 / 2.6):
    pc.bm_quad(bm, (xa, y, zb), (xb, y, zb), (xb, y, za), (xa, y, za), uv_scale=uv)


def box(bm, x0, x1, y0, y1, z0, z1, uv=1.0):
    gw.bm_box(bm, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
              (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), uv_scale=uv)


def sign_quad(bm, bl, br, tr, tl, uv_rect, mat=0):
    """Single textured quad mapped to uv_rect=(u0, v0, u1, v1); vertices ordered BL, BR, TR, TL seen from front."""
    u0, v0, u1, v1 = uv_rect
    vs = [bm.verts.new(gw.g2b(*p)) for p in (bl, br, tr, tl)]
    f = bm.faces.new(vs)
    f.material_index = mat
    uv = bm.loops.layers.uv.verify()
    coords = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
    for lp, (uu, vv) in zip(f.loops, coords):
        lp[uv].uv = (uu, vv)
    gw.keep_winding(bm, [f])
    return f


def diamond_sign_quad(bm, x, y, z, h, uv_rect, mat=0):
    """45-degree diamond sign facing -x (toward approaching eastbound driver), mapped onto its atlas square."""
    u0, v0, u1, v1 = uv_rect
    um, vm = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    # Bottom, right (+z), top, left (-z) -> CCW from -x
    pts = ((x, y - h, z), (x, y, z + h), (x, y + h, z), (x, y, z - h))
    uvs = ((um, v0), (u1, vm), (um, v1), (u0, vm))
    vs = [bm.verts.new(gw.g2b(*p)) for p in pts]
    f = bm.faces.new(vs)
    f.material_index = mat
    uv = bm.loops.layers.uv.verify()
    for lp, (uu, vv) in zip(f.loops, uvs):
        lp[uv].uv = (uu, vv)
    gw.keep_winding(bm, [f])
    return f


# ---------------------------------------------------------------------------
# Procedural textures: 1990s Michigan signage atlas + asphalt roof shingles
# ---------------------------------------------------------------------------
def build_sign_atlas(size=1024):
    """Single 1024x1024 atlas containing all 1990s roadside, business, pylon, street-blade, and pedestrian signs."""
    img = np.full((size, size, 3), 0.12, dtype=np.float32)
    gc = pl.lot_glyphs()
    grime = gw.fbm((size, size), 26, 71, 3)

    # Palette (sRGB floats)
    white = np.array([0.92, 0.91, 0.87], dtype=np.float32)
    cream = np.array([0.93, 0.89, 0.78], dtype=np.float32)
    ink = np.array([0.07, 0.08, 0.09], dtype=np.float32)
    navy = np.array([0.09, 0.19, 0.39], dtype=np.float32)
    red = np.array([0.74, 0.14, 0.11], dtype=np.float32)
    yel = np.array([0.90, 0.71, 0.12], dtype=np.float32)
    grn = np.array([0.11, 0.36, 0.20], dtype=np.float32)
    mutcd_grn = np.array([0.09, 0.39, 0.21], dtype=np.float32)
    amber = np.array([0.92, 0.56, 0.07], dtype=np.float32)
    orange_ped = np.array([0.96, 0.34, 0.06], dtype=np.float32)
    slate = np.array([0.13, 0.14, 0.15], dtype=np.float32)

    regions = {}

    def reg(name, x0, y0, x1, y1):
        regions[name] = (x0 / size, 1.0 - y1 / size, x1 / size, 1.0 - y0 / size)
        return img[y0:y1, x0:x1]

    def frame(sub, col, thick=8, inset=4):
        sub[inset:inset + thick, inset:-inset] = col
        sub[-inset - thick:-inset, inset:-inset] = col
        sub[inset:-inset, inset:inset + thick] = col
        sub[inset:-inset, -inset - thick:-inset] = col

    # 1. OAKLAND AUTO PARTS fascia (0..640, 0..176)
    p = reg("oakland_fascia", 0, 0, 640, 176)
    p[:, :] = navy
    p[118:, :] = cream
    p[114:120, :] = yel
    frame(p, cream, thick=6, inset=4)
    gc.draw(p, "OAKLAND AUTO PARTS", 320, 88, 56, yel, bold=True, align="center", max_w=596)
    gc.draw(p, "TIRES  *  BATTERIES  *  BRAKES  *  HARDWARE", 320, 152, 23, navy, bold=True, align="center", max_w=596)

    # 2. MERRICK TOOL & DIE fascia (640..1024, 0..176)
    p = reg("merrick_fascia", 640, 0, 1024, 176)
    p[:, :] = white
    frame(p, navy, thick=8, inset=6)
    p[112:118, 22:-22] = red
    gc.draw(p, "MERRICK", 192, 62, 42, navy, bold=True, align="center", max_w=340)
    gc.draw(p, "TOOL & DIE CO.", 192, 102, 34, navy, bold=True, align="center", max_w=340)
    gc.draw(p, "STAMPING DIES & FIXTURES", 192, 148, 20, ink, bold=True, align="center", max_w=340)

    # 3. MACOMB SERVICE station fascia (0..512, 176..352)
    p = reg("macomb_fascia", 0, 176, 512, 352)
    p[:, :] = white
    p[:18, :] = red
    p[18:26, :] = navy
    p[-20:, :] = navy
    gc.draw(p, "MACOMB SERVICE", 256, 104, 52, red, bold=True, align="center", max_w=476)
    gc.draw(p, "GAS  *  TIRES  *  AUTO REPAIR", 256, 144, 24, navy, bold=True, align="center", max_w=464)

    # 4. MILL RD HARDWARE corner fascia (512..1024, 176..352)
    p = reg("hardware_fascia", 512, 176, 1024, 352)
    p[:, :] = grn
    frame(p, cream, thick=7, inset=6)
    p[116:122, 20:-20] = yel
    gc.draw(p, "MILL RD HARDWARE", 256, 94, 48, cream, bold=True, align="center", max_w=470)
    gc.draw(p, "TOOLS  *  PAINT  *  PLUMBING  *  KEYS", 256, 152, 21, yel, bold=True, align="center", max_w=464)

    # 5. MACOMB SERVICE 1990s gas price pylon (0..416, 352..768)
    p = reg("pylon_sign", 0, 352, 416, 768)
    p[:, :] = slate
    # Top brand lightbox (0..124)
    p[:124, :] = white
    p[:16, :] = red
    p[114:124, :] = navy
    frame(p[:124, :], navy, thick=5, inset=3)
    gc.draw(p, "MACOMB", 208, 66, 48, red, bold=True, align="center", max_w=380)
    gc.draw(p, "SERVICE", 208, 106, 34, navy, bold=True, align="center", max_w=360)
    # Price rows on dark backlit acrylic board
    rows = [
        (146, "UNLEADED", "1.19", white, red),
        (232, "PLUS",     "1.29", white, red),
        (318, "DIESEL",   "1.24", yel,   grn),
    ]
    for (ry, label, price, lcol, badge) in rows:
        p[ry - 8:ry + 68, 14:402] = np.array([0.92, 0.90, 0.84], dtype=np.float32)
        p[ry - 8:ry + 68, 14:198] = badge
        gc.draw(p, label, 106, ry + 44, 28, lcol, bold=True, align="center", max_w=172)
        gc.draw(p, price, 282, ry + 54, 58, ink, bold=True, align="center", max_w=150)
        gc.draw(p, "9/10", 374, ry + 26, 22, ink, bold=True, align="center", max_w=52)
    p[392:, :] = navy
    gc.draw(p, "SELF SERVE  *  AIR  *  SERVICE BAYS", 208, 412, 16, white, bold=True, align="center", max_w=390)

    # 6. MUTCD SPEED LIMIT 35 (416..608, 352..608)
    p = reg("speed_35", 416, 352, 608, 608)
    p[:, :] = white
    frame(p, ink, thick=8, inset=8)
    gc.draw(p, "SPEED", 96, 64, 34, ink, bold=True, align="center", max_w=160)
    gc.draw(p, "LIMIT", 96, 102, 34, ink, bold=True, align="center", max_w=160)
    gc.draw(p, "35", 96, 212, 108, ink, bold=True, align="center", max_w=164)
    gc.draw(p, "M.P.H.", 96, 240, 18, ink, bold=True, align="center", max_w=140)

    # 7. MUTCD STOP AHEAD diamond (608..816, 352..560)
    p = reg("stop_ahead", 608, 352, 816, 560)
    p[:, :] = yel
    yy, xx = np.mgrid[0:208, 0:208].astype(np.float32)
    cx = cy = 104.0
    dd = np.abs(xx - cx) / cx + np.abs(yy - cy) / cy
    p[(dd >= 0.87) & (dd <= 0.94)] = ink
    # Red octagon icon + upward arrow inside diamond
    oct_m = (np.abs(xx - cx) <= 28) & (np.abs(yy - 110) <= 28) & (np.abs(xx - cx) + np.abs(yy - 110) <= 40)
    p[oct_m] = red
    oct_b = (np.abs(xx - cx) <= 30) & (np.abs(yy - 110) <= 30) & (np.abs(xx - cx) + np.abs(yy - 110) <= 43) & (~oct_m)
    p[oct_b] = white
    # Upward arrow above octagon
    p[56:78, 99:109] = ink
    arr_m = (yy >= 34) & (yy <= 58) & (np.abs(xx - cx) <= (yy - 32) * 0.85)
    p[arr_m] = ink
    gc.draw(p, "STOP", 104, 118, 17, white, bold=True, align="center", max_w=48)
    gc.draw(p, "AHEAD", 104, 166, 20, ink, bold=True, align="center", max_w=88)

    # 8. MUTCD SIGNAL AHEAD diamond (816..1024, 352..560)
    p = reg("signal_ahead", 816, 352, 1024, 560)
    p[:, :] = yel
    p[(dd >= 0.87) & (dd <= 0.94)] = ink
    p[48:152, 86:122] = ink
    for (ly, lcol) in ((68, red), (100, amber), (132, mutcd_grn)):
        p[(xx - 104) ** 2 + (yy - ly) ** 2 <= 11 ** 2] = lcol
    gc.draw(p, "SIGNAL", 104, 172, 16, ink, bold=True, align="center", max_w=76)

    # 9. Street name blades (608..1024, 560..768)
    p = reg("blade_vandyke", 608, 560, 1024, 664)
    p[:, :] = mutcd_grn
    frame(p, white, thick=5, inset=4)
    gc.draw(p, "VAN DYKE AVE", 208, 72, 48, white, bold=True, align="center", max_w=386)

    p = reg("blade_mill", 608, 664, 1024, 768)
    p[:, :] = mutcd_grn
    frame(p, white, thick=5, inset=4)
    gc.draw(p, "MILL RD", 208, 74, 54, white, bold=True, align="center", max_w=370)

    # 10. Pedestrian DON'T WALK box (0..256, 768..1024)
    p = reg("ped_dont_walk", 0, 768, 256, 1024)
    p[:, :] = np.array([0.04, 0.04, 0.04], dtype=np.float32)
    frame(p, np.array([0.16, 0.17, 0.17], dtype=np.float32), thick=8, inset=2)
    gc.draw(p, "DONT", 128, 106, 62, orange_ped, bold=True, align="center", max_w=216)
    gc.draw(p, "WALK", 128, 198, 62, orange_ped, bold=True, align="center", max_w=216)

    # 11. SERVICE BAYS plaque (256..640, 768..896)
    p = reg("service_bay", 256, 768, 640, 896)
    p[:, :] = white
    frame(p, red, thick=6, inset=4)
    gc.draw(p, "SERVICE BAYS", 192, 66, 40, red, bold=True, align="center", max_w=352)
    gc.draw(p, "OIL CHANGE  *  BRAKES  *  TUNE-UP", 192, 106, 19, navy, bold=True, align="center", max_w=356)

    # 12. Canopy fascia valance (256..640, 896..1024)
    p = reg("canopy_valance", 256, 896, 640, 1024)
    p[:, :] = red
    p[:16, :] = white
    p[-16:, :] = navy
    gc.draw(p, "MACOMB SERVICE", 192, 82, 42, white, bold=True, align="center", max_w=360)

    # 13. Storefront OPEN sign (640..832, 768..896)
    p = reg("open_neon", 640, 768, 832, 896)
    p[:, :] = np.array([0.05, 0.06, 0.12], dtype=np.float32)
    frame(p, np.array([0.22, 0.62, 0.96], dtype=np.float32), thick=6, inset=8)
    gc.draw(p, "OPEN", 96, 86, 56, np.array([0.98, 0.20, 0.14], dtype=np.float32), bold=True, align="center", max_w=154)

    # 14. 1990s gas pump front panel (832..1024, 768..1024)
    p = reg("pump_face", 832, 768, 1024, 1024)
    p[:, :] = white
    p[:36, :] = red
    gc.draw(p, "MACOMB", 96, 26, 22, white, bold=True, align="center", max_w=168)
    p[46:112, 18:174] = ink
    gc.draw(p, "$14.28", 96, 82, 26, np.array([0.88, 0.95, 0.84], dtype=np.float32), bold=True, align="center", max_w=140)
    gc.draw(p, "12.00 GAL", 96, 104, 15, np.array([0.72, 0.80, 0.72], dtype=np.float32), bold=True, align="center", max_w=140)
    for idx, (gx, gcol, gtxt) in enumerate(((20, navy, "87"), (72, red, "89"), (124, yel, "93"))):
        p[128:176, gx:gx + 44] = gcol
        gc.draw(p, gtxt, gx + 22, 162, 22, white if idx < 2 else ink, bold=True, align="center", max_w=38)
    p[188:, :] = navy

    # Subtle outdoor weathering across painted signs (skip emissive ped_dont_walk & open_neon)
    weather = (0.93 + 0.07 * grime)[:, :, None]
    img[:768, :] *= weather[:768, :]
    img[768:, 256:640] *= weather[768:, 256:640]
    img[768:, 832:] *= weather[768:, 832:]
    return np.clip(img[::-1].copy(), 0.0, 1.0), regions


def build_autumn_leaf_material(size=512, seed=1017):
    """512x512 alpha-cutout scatter sheet (2x2 tiles) of realistic fallen Michigan maple & oak leaves (matte, vertex-tinted)."""
    rng = np.random.default_rng(seed)
    col = np.zeros((size, size, 3), dtype=np.float32)
    alp = np.zeros((size, size), dtype=np.float32)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    # 2x2 grid of varied realistic fallen-leaf scatter densities (true-scale 7-11 cm Michigan maple & oak leaves).
    tile_counts = (340, 260, 190, 290)
    half = size // 2
    for ti, n_leaves in enumerate(tile_counts):
        tx0 = (ti % 2) * half
        ty0 = (ti // 2) * half
        for _ in range(n_leaves):
            # Keep leaves cleanly inside each 256x256 tile margin so tiles never bleed.
            lx = tx0 + rng.uniform(10.0, half - 10.0)
            ly = ty0 + rng.uniform(10.0, half - 10.0)
            rad = rng.uniform(2.6, 5.2)
            ang = rng.uniform(0.0, 2.0 * math.pi)
            is_maple = rng.random() < 0.62
            x_lo = max(tx0, int(lx - rad * 1.45))
            x_hi = min(tx0 + half, int(lx + rad * 1.45) + 1)
            y_lo = max(ty0, int(ly - rad * 1.45))
            y_hi = min(ty0 + half, int(ly + rad * 1.45) + 1)
            if x_hi <= x_lo or y_hi <= y_lo:
                continue
            dx = xx[y_lo:y_hi, x_lo:x_hi] - lx
            dy = yy[y_lo:y_hi, x_lo:x_hi] - ly
            ca, sa = math.cos(ang), math.sin(ang)
            rx = dx * ca + dy * sa
            ry = -dx * sa + dy * ca
            r = np.hypot(rx, ry) / rad
            th = np.arctan2(ry, rx)
            if is_maple:
                # 5-lobed sugar/red maple leaf silhouette.
                lobe = 0.72 + 0.28 * np.cos(5.0 * th) + 0.08 * np.cos(10.0 * th)
                mask = r < lobe
            else:
                # Elongated scalloped oak leaf silhouette.
                r_oak = np.hypot(rx / (rad * 1.25), ry / (rad * 0.72))
                lobe = 0.84 + 0.16 * np.sin(7.0 * th)
                mask = r_oak < lobe
            # Individual leaf warm autumn brightness variation (multiplied by per-cluster vertex color).
            tone = rng.uniform(0.76, 1.08)
            warm_shift = np.array([
                tone * rng.uniform(0.95, 1.12),
                tone * rng.uniform(0.78, 1.05),
                tone * rng.uniform(0.65, 0.92),
            ], dtype=np.float32)
            # Subtle center midrib vein shading.
            vein = 1.0 - 0.16 * np.exp(-((ry / max(rad * 0.12, 1.0)) ** 2))
            sub_col = col[y_lo:y_hi, x_lo:x_hi]
            sub_alp = alp[y_lo:y_hi, x_lo:x_hi]
            sub_col[mask] = np.clip(warm_shift[None, :] * vein[mask, None], 0.0, 1.0)
            sub_alp[mask] = 1.0
    rgba = np.zeros((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = col
    rgba[:, :, 3] = alp
    mat = gw.pbr_material("pr_autumn_leaves_cutout", color=gw.np_image("pr_autumn_leaves_color", rgba, "sRGB"),
                          roughness=0.95, metallic=0.0, alpha=True, vertex_color=True, double_sided=False, ior=1.0)
    return pl.set_matte_foliage(mat, roughness=0.95, specular_ior_level=0.0)


def build_shingle_material(size=512):
    """Matte 3-tab architectural asphalt roof shingle texture (neutral grayscale for vertex-color tinting)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    rows, cols = 16.0, 8.0
    row = np.floor(yy * rows)
    fy = (yy * rows) % 1.0
    fx = (xx * cols + (row % 2) * 0.5) % 1.0
    tab_shadow = np.clip(1.0 - fy / 0.14, 0.0, 1.0)
    slot = (fx < 0.035).astype(np.float32) * (fy > 0.10).astype(np.float32)
    granule = gw.fbm((size, size), 120, 61, 3, periodic=True)
    patch = gw.fbm((size, size), 7, 67, 4, periodic=True)
    tab_var = 0.92 + 0.08 * np.sin((np.floor(xx * cols + (row % 2) * 0.5) * 5.7 + row * 11.3))
    lum = (0.64 + 0.16 * granule + 0.12 * (patch - 0.5)) * tab_var
    lum *= (1.0 - 0.34 * tab_shadow) * (1.0 - 0.42 * slot)
    col = np.stack([lum, lum * 0.99, lum * 0.97], -1).astype(np.float32)
    h = 0.002 * (1.0 - tab_shadow) - 0.0018 * slot + 0.0005 * granule
    nrm = gw.height_to_normal(h, 1.0)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = np.clip(1.0 - 0.30 * tab_shadow - 0.30 * slot, 0.4, 1.0)
    orm[:, :, 1] = np.clip(0.90 + 0.08 * granule, 0.88, 0.98)
    orm[:, :, 2] = 0.0
    mat = gw.pbr_material("pr_shingle", color=gw.np_image("pr_shingle_color", col),
                          normal=gw.np_image("pr_shingle_normal", nrm, "Non-Color"),
                          orm=gw.np_image("pr_shingle_orm", orm[::2, ::2], "Non-Color"),
                          vertex_color=True)
    return pl.set_matte_foliage(mat, roughness=0.92, specular_ior_level=0.14)


# ---------------------------------------------------------------------------
# Road surface, curbing, sidewalks, markings, manholes & storm drains
# ---------------------------------------------------------------------------
def _driveway_gaps(side_sgn):
    """Sorted list of (x_lo, x_hi) curb openings along main road for house driveways and commercial aprons."""
    gaps = []
    if side_sgn < 0:
        # North side: Merrick Tool & Die apron + house driveways + Oakland Auto Parts + Macomb Service
        gaps.append((300.0, 354.0))
        gaps.append((511.0, 523.0))
        gaps.append((535.0, 545.0))
        gaps.append((569.0, 578.0))
        gaps.append((589.0, 605.0))
    else:
        # South side: Mill Rd Hardware apron
        gaps.append((576.0, 594.0))
    for (hx, hz, sgn, _wk, _wc, _rc, _tc, gside, _dorm) in HOUSES:
        if sgn != side_sgn:
            continue
        dx = hx + gside * 8.4
        gaps.append((dx - 2.1, dx + 2.1))
    gaps.sort()
    return gaps


def _subtract_intervals(a, b, holes):
    segs = [(a, b)]
    for (h0, h1) in holes:
        nxt = []
        for (s0, s1) in segs:
            if h1 <= s0 or h0 >= s1:
                nxt.append((s0, s1))
            else:
                if s0 < h0:
                    nxt.append((s0, h0))
                if h1 < s1:
                    nxt.append((h1, s1))
        segs = nxt
    return [(s0, s1) for (s0, s1) in segs if s1 - s0 > 0.6]


def build_ground(m, root):
    # Subdivided road asphalt so vertex colors carry realistic tire-track darkening in both travel lanes.
    def road(bm):
        zs = [RZ0, 50.65, 51.15, 52.25, 52.75, RC, 54.55, 55.05, 56.15, 56.65, RZ1]
        xs = list(np.arange(X0, X1, 16.0)) + [X1]
        for xa, xb in zip(xs[:-1], xs[1:]):
            for za, zb in zip(zs[:-1], zs[1:]):
                quad_xz(bm, xa, xb, za, zb, -0.01)
        cxs = [CROSS_X - CW, 557.2, 558.15, 559.1, CROSS_X, 560.9, 561.85, 562.8, CROSS_X + CW]
        for (z_start, z_end) in ((-160.0, RZ0), (RZ1, 260.0)):
            czs = list(np.arange(z_start, z_end, 20.0)) + [z_end]
            for za, zb in zip(czs[:-1], czs[1:]):
                for xa, xb in zip(cxs[:-1], cxs[1:]):
                    quad_xz(bm, xa, xb, za, zb, -0.01)

    r = pc.bm_obj("plant_road_asphalt", road, [m["asphalt"]], parent=root, smooth_angle=None)

    def asphalt_wear(q):
        # Match plant_lot.glb edge color cleanly at x = 180, then blend in realistic wheel-track & braking wear.
        fade = np.clip((q[:, 0] - X0) / 14.0, 0.0, 1.0)
        on_main = (q[:, 2] >= RZ0 - 0.05) & (q[:, 2] <= RZ1 + 0.05)
        w_e1 = np.exp(-((q[:, 2] - (LANE_E - 0.72)) / 0.42) ** 2)
        w_e2 = np.exp(-((q[:, 2] - (LANE_E + 0.72)) / 0.42) ** 2)
        w_w1 = np.exp(-((q[:, 2] - (LANE_W - 0.72)) / 0.42) ** 2)
        w_w2 = np.exp(-((q[:, 2] - (LANE_W + 0.72)) / 0.42) ** 2)
        track = np.where(on_main, (w_e1 + w_e2 + w_w1 + w_w2) * 0.14 * fade, 0.0)
        brake = np.where(on_main & (q[:, 2] > RC), np.exp(-((q[:, 0] - (STOP_X - 7.0)) / 10.0) ** 2) * 0.10, 0.0)
        cross_wear = np.where(~on_main, (np.exp(-((q[:, 0] - 558.15) / 0.75) ** 2) + np.exp(-((q[:, 0] - 561.85) / 0.75) ** 2)) * 0.09, 0.0)
        patch = 0.04 * np.sin(q[:, 0] * 0.09) * np.cos(q[:, 2] * 0.35) * fade
        return np.clip(1.0 - track - brake - cross_wear + patch, 0.72, 1.04)

    pc.tint(r, (0.7, 0.7, 0.7), grime=asphalt_wear)

    # Gravel shoulders seamlessly meeting plant_lot.glb at x = 180 (same color tone as plant_lot_road_shoulders).
    def shoulders(bm):
        # Rural gravel shoulders from x=180..308, plus crossroad rural shoulders beyond commercial zone.
        for (za, zb) in ((RZ0 - 1.4, RZ0), (RZ1, RZ1 + 1.4)):
            quad_xz(bm, X0, 308.0, za, zb, -0.015, uv=1 / 2.0)
            quad_xz(bm, 624.0, X1, za, zb, -0.015, uv=1 / 2.0)
        for (xa, xb) in ((CROSS_X - CW - 1.4, CROSS_X - CW), (CROSS_X + CW, CROSS_X + CW + 1.4)):
            for (za, zb) in ((-160.0, 20.0), (88.0, 260.0)):
                quad_xz(bm, xa, xb, za, zb, -0.015, uv=1 / 2.0)

    s = pc.bm_obj("plant_road_shoulders", shoulders, [m["concrete"]], parent=root, smooth_angle=None)
    pc.tint(s, (0.34, 0.32, 0.28), grime=lambda q: 0.82 + 0.18 * np.sin(q[:, 0] * 0.7 + q[:, 2] * 2.1))

    # Raised concrete curb & gutter + residential & commercial sidewalks + driveways, subdivided for slab-level weathering.
    def _subdiv_quad_xz(bm, xa, xb, za, zb, y, step_x=2.4, step_z=2.4, uv=1 / 2.2):
        nx = max(1, int(math.ceil(abs(xb - xa) / step_x)))
        nz = max(1, int(math.ceil(abs(zb - za) / step_z)))
        xs_s = np.linspace(xa, xb, nx + 1)
        zs_s = np.linspace(za, zb, nz + 1)
        for ix in range(nx):
            for iz in range(nz):
                quad_xz(bm, float(xs_s[ix]), float(xs_s[ix + 1]), float(zs_s[iz]), float(zs_s[iz + 1]), y, uv=uv)

    def _subdiv_box_x(bm, xa, xb, yc, h, zc, d, step_x=2.8, bevel=0.012, uv_scale=1 / 2.0):
        nx = max(1, int(math.ceil(abs(xb - xa) / step_x)))
        xs_s = np.linspace(xa, xb, nx + 1)
        for ix in range(nx):
            x0_, x1_ = float(xs_s[ix]), float(xs_s[ix + 1])
            gw.bm_box(bm, ((x0_ + x1_) * 0.5, yc, zc), (x1_ - x0_, h, d), bevel=bevel, segs=1, uv_scale=uv_scale)

    res_walk_runs = []
    for (sgn, z_lo, z_hi) in ((-1, 46.85, 48.20), (1, 59.30, 60.65)):
        # Suburban residential sidewalks along x = 308..496, cleanly gapped at every driveway apron.
        for (xa, xb) in _subtract_intervals(308.0, 496.0, _driveway_gaps(sgn)):
            if xb - xa >= 0.8:
                res_walk_runs.append((xa, xb, z_lo, z_hi))

    def curbs_and_walks(bm):
        # Main road concrete gutter pan & 14 cm vertical curb from x = 308..624 (gapped at driveways & intersection).
        for (sgn, z_edge) in ((-1, RZ0), (1, RZ1)):
            gaps = _driveway_gaps(sgn) + [(CROSS_X - CW - 1.6, CROSS_X + CW + 1.6)]
            # Gutter pan (flat concrete apron at road edge, subdivided for salt/grime variation)
            for (xa, xb) in _subtract_intervals(308.0, 624.0, [(CROSS_X - CW - 1.4, CROSS_X + CW + 1.4)]):
                za, zb = (z_edge - 0.42, z_edge) if sgn < 0 else (z_edge, z_edge + 0.42)
                _subdiv_quad_xz(bm, xa, xb, za, zb, -0.008, step_x=3.0, step_z=0.5, uv=1 / 1.8)
            # Raised curb stone (beveled top edge, subdivided per 2.8 m stone, gapped cleanly at driveways)
            for (xa, xb) in _subtract_intervals(308.0, 624.0, gaps):
                zc0, zc1 = (z_edge - 0.62, z_edge - 0.40) if sgn < 0 else (z_edge + 0.40, z_edge + 0.62)
                _subdiv_box_x(bm, xa, xb, 0.06, 0.16, (zc0 + zc1) * 0.5, zc1 - zc0, step_x=2.8, bevel=0.014, uv_scale=1 / 1.5)
            # Dropped apron lip across driveway openings
            for (ga, gb) in _driveway_gaps(sgn):
                if 308.0 <= ga and gb <= 624.0:
                    zc0, zc1 = (z_edge - 0.62, z_edge - 0.40) if sgn < 0 else (z_edge + 0.40, z_edge + 0.62)
                    box(bm, ga, gb, -0.02, 0.035, zc0, zc1, uv=1 / 1.5)

        # Crossroad concrete curbs around the intersection corners (z = 20..48.2 and 59.3..88)
        for (x_edge, sgn) in ((CROSS_X - CW, -1), (CROSS_X + CW, 1)):
            xc0, xc1 = (x_edge - 0.58, x_edge - 0.36) if sgn < 0 else (x_edge + 0.36, x_edge + 0.58)
            xg0, xg1 = (x_edge - 0.38, x_edge) if sgn < 0 else (x_edge, x_edge + 0.38)
            for (za, zb) in ((20.0, 48.2), (59.3, 88.0)):
                _subdiv_quad_xz(bm, xg0, xg1, za, zb, -0.008, step_x=0.5, step_z=3.0, uv=1 / 1.8)
                gw.bm_box(bm, ((xc0 + xc1) * 0.5, 0.06, (za + zb) * 0.5), (xc1 - xc0, 0.16, zb - za),
                          bevel=0.014, segs=1, uv_scale=1 / 1.5)

        # Suburban residential sidewalks (y = 0.025, flush with residential driveways and clear of mailboxes at 48.85/58.65).
        for (xa, xb, za, zb) in res_walk_runs:
            _subdiv_box_x(bm, xa, xb, 0.002, 0.048, (za + zb) * 0.5, zb - za, step_x=1.5, bevel=0.008, uv_scale=1 / 2.2)

        # Concrete sidewalks around all 4 intersection corners & commercial frontages (y = 0.11), subdivided per 1.5 m slab.
        walks_x = [
            (496.0, 554.4, 46.8, 48.6),
            (565.6, 622.0, 46.8, 48.6),
            (496.0, 554.4, 58.9, 60.7),
            (565.6, 622.0, 58.9, 60.7),
        ]
        for (xa, xb, za, zb) in walks_x:
            _subdiv_box_x(bm, xa, xb, 0.045, 0.13, (za + zb) * 0.5, zb - za, step_x=1.5, bevel=0.010, uv_scale=1 / 2.2)
        walks_z = [
            (553.0, 555.0, 22.0, 47.0),
            (565.0, 567.0, 22.0, 47.0),
            (553.0, 555.0, 60.5, 86.0),
            (565.0, 567.0, 60.5, 86.0),
        ]
        for (xa, xb, za, zb) in walks_z:
            nz = max(1, int(math.ceil((zb - za) / 1.5)))
            zs_s = np.linspace(za, zb, nz + 1)
            for iz in range(nz):
                z0_, z1_ = float(zs_s[iz]), float(zs_s[iz + 1])
                gw.bm_box(bm, ((xa + xb) * 0.5, 0.045, (z0_ + z1_) * 0.5), (xb - xa, 0.13, z1_ - z0_),
                          bevel=0.010, segs=1, uv_scale=1 / 2.2)

        # Concrete residential driveways connecting every house garage smoothly to the road apron (subdivided per slab).
        for (hx, hz, sgn, _wk, _wc, _rc, _tc, gside, _dorm) in HOUSES:
            dx = hx + gside * 8.4
            if sgn < 0:
                _subdiv_quad_xz(bm, dx - 1.9, dx + 1.9, hz + 3.0, RZ0 - 0.4, 0.015, step_x=0.95, step_z=2.2, uv=1 / 2.2)
            else:
                _subdiv_quad_xz(bm, dx - 1.9, dx + 1.9, RZ1 + 0.4, hz - 3.0, 0.015, step_x=0.95, step_z=2.2, uv=1 / 2.2)

        # Curb-inlet storm drain concrete throats along gutters
        for x in (348.0, 420.0, 486.0, 548.5, 571.5):
            for z in (RZ0 - 0.35, RZ1 + 0.35):
                box(bm, x - 0.55, x + 0.55, -0.012, 0.02, z - 0.22, z + 0.22, uv=1 / 1.2)

    cw_obj = pc.bm_obj("plant_road_curbs_walks", curbs_and_walks, [m["concrete"]], parent=root, smooth_angle=35)
    cw_v = pc.world_verts(cw_obj)
    # Weathered salt-aged Michigan concrete: slab-to-slab tonal shifts, tire-oil driveway tracks, and overcast-balanced gray.
    near_road = (cw_v[:, 2] > RZ0 - 0.75) & (cw_v[:, 2] < RZ1 + 0.75)
    slab_id = np.floor(cw_v[:, 0] / 1.5) * 0.73 + np.floor(cw_v[:, 2] / 2.4) * 1.19
    slab_var = 0.84 + 0.16 * np.sin(slab_id * 3.7 + 0.5)
    # Tire-wear / oil-drip darkening down residential driveways and warm rain-stain mottling across sidewalk slabs.
    mottle = 0.82 + 0.15 * np.sin(cw_v[:, 0] * 0.42 + cw_v[:, 2] * 0.63) * np.cos(cw_v[:, 0] * 0.19 - cw_v[:, 2] * 0.31)
    edge_grime = np.where((cw_v[:, 1] < 0.03) | near_road, 0.84, 0.94)
    cw_base = np.where(near_road[:, None], np.array([0.22, 0.21, 0.195], dtype=np.float32)[None, :],
                       np.array([0.24, 0.232, 0.212], dtype=np.float32)[None, :])
    cw_tint = cw_base * np.clip(slab_var * mottle * edge_grime, 0.52, 1.00)[:, None]
    # Add subtle warm-ochre autumn leaf-tannin/silt tint near the curb gutter and residential sidewalk borders.
    warm_stain = np.clip(0.5 + 0.5 * np.sin(cw_v[:, 0] * 0.65 + cw_v[:, 2] * 0.85), 0.0, 1.0) * 0.12
    cw_tint[:, 0] *= (1.0 + warm_stain * 0.55)
    cw_tint[:, 2] *= (1.0 - warm_stain * 0.80)
    pc.tint(cw_obj, np.clip(cw_tint, 0.0, 1.0))

    # Expansion & control joint grooves + hairline weather cracks across ALL residential/commercial sidewalks, driveways, and curbs.
    def sidewalk_joints(bm):
        j_rng = np.random.default_rng(199510)
        # 1. Suburban residential sidewalks (x = 308..496): 1.5 m transverse expansion joints + occasional hairline cracks.
        for (xa, xb, za, zb) in res_walk_runs:
            x_j = xa + 1.5
            while x_j < xb - 0.35:
                pc.bm_strip_on_ground(bm, (x_j, za + 0.015), (x_j, zb - 0.015), 0.032, 0.030)
                # Subtle diagonal hairline weather crack on ~36% of suburban sidewalk slabs.
                if j_rng.random() < 0.36:
                    xc = x_j - float(j_rng.uniform(0.35, 1.15))
                    zc0 = za + float(j_rng.uniform(0.05, 0.35))
                    zc1 = zb - float(j_rng.uniform(0.05, 0.35))
                    pc.bm_strip_on_ground(bm, (xc, zc0), (xc + float(j_rng.uniform(-0.34, 0.34)), zc1), 0.015, 0.030)
                x_j += 1.5
        # 2. Intersection & commercial sidewalks (x = 496..622, y = 0.11): 1.5 m joints + hairline weathering.
        for (xa, xb, za, zb) in (
            (496.0, 554.4, 46.8, 48.6), (565.6, 622.0, 46.8, 48.6),
            (496.0, 554.4, 58.9, 60.7), (565.6, 622.0, 58.9, 60.7),
        ):
            x_j = xa + 1.5
            while x_j < xb - 0.5:
                pc.bm_strip_on_ground(bm, (x_j, za + 0.02), (x_j, zb - 0.02), 0.024, 0.112)
                if j_rng.random() < 0.25:
                    xc = x_j - float(j_rng.uniform(0.4, 1.1))
                    pc.bm_strip_on_ground(bm, (xc, za + 0.15), (xc + float(j_rng.uniform(-0.35, 0.35)), zb - 0.15), 0.011, 0.112)
                x_j += 1.5
        for (xa, xb, za, zb) in (
            (553.0, 555.0, 22.0, 47.0), (565.0, 567.0, 22.0, 47.0),
            (553.0, 555.0, 60.5, 86.0), (565.0, 567.0, 60.5, 86.0),
        ):
            z_j = za + 1.5
            while z_j < zb - 0.5:
                pc.bm_strip_on_ground(bm, (xa + 0.02, z_j), (xb - 0.02, z_j), 0.024, 0.112)
                z_j += 1.5
        # 3. Residential driveways: transverse control joints every 2.5 m + center longitudinal seam + sidewalk-crossing joints!
        for (hx, hz, sgn, _wk, _wc, _rc, _tc, gside, _dorm) in HOUSES:
            dx = hx + gside * 8.4
            za, zb = (hz + 3.0, RZ0 - 0.4) if sgn < 0 else (RZ1 + 0.4, hz - 3.0)
            # Center longitudinal driveway expansion joint
            pc.bm_strip_on_ground(bm, (dx, za + 0.1), (dx, zb - 0.1), 0.022, 0.018)
            z_j = za + 2.2
            while z_j < zb - 0.6:
                pc.bm_strip_on_ground(bm, (dx - 1.88, z_j), (dx + 1.88, z_j), 0.024, 0.018)
                z_j += 2.5
            # Apron throat joint right behind the dropped curb
            z_apron = (RZ0 - 0.62) if sgn < 0 else (RZ1 + 0.62)
            pc.bm_strip_on_ground(bm, (dx - 1.88, z_apron), (dx + 1.88, z_apron), 0.028, 0.018)
        # 4. Curb stone contraction joints every 2.8 m along the entire suburban & commercial curb (x = 308..622).
        for (sgn, z_c) in ((-1, RZ0 - 0.51), (1, RZ1 + 0.51)):
            gaps = _driveway_gaps(sgn) + [(CROSS_X - CW - 1.8, CROSS_X + CW + 1.8)]
            for x_j in np.arange(309.4, 622.0, 2.8):
                if not any(ga - 0.2 <= x_j <= gb + 0.2 for (ga, gb) in gaps):
                    pc.bm_strip_on_ground(bm, (x_j, z_c - 0.11), (x_j, z_c + 0.11), 0.024, 0.142)

    sj = pc.bm_obj("plant_road_sidewalk_joints", sidewalk_joints, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(sj, (0.042, 0.041, 0.038))

    # Cast-iron manhole covers & storm-drain grates along road & gutters.
    def iron_drainage(bm):
        for (mx, mz) in ((238.0, 54.4), (312.0, 53.0), (384.0, 54.8), (456.0, 52.8),
                         (518.0, 54.6), (560.0, 53.7), (596.0, 54.5)):
            gw.bm_cyl(bm, (mx, -0.015, mz), (mx, -0.002, mz), 0.38, segs=16)
            gw.bm_cyl(bm, (mx, -0.002, mz), (mx, 0.001, mz), 0.33, segs=16)
        for x in (348.0, 420.0, 486.0, 548.5, 571.5):
            for z in (RZ0 - 0.28, RZ1 + 0.28):
                box(bm, x - 0.42, x + 0.42, -0.009, 0.004, z - 0.18, z + 0.18)

    dr = pc.bm_obj("plant_road_drainage", iron_drainage, [m["cast_iron"]], parent=root, smooth_angle=35)
    pc.tint(dr, (0.75, 0.72, 0.68))

    # Grass & lawn terrain: ditch profile in rural stretch (180..308), gentle residential/commercial lawns beyond.
    def grass(bm):
        prof = [(0.0, -0.03), (1.2, -0.28), (2.4, -0.48), (3.8, -0.26), (5.6, -0.05), (7.2, -0.02)]
        for (edge, sgn, far) in ((RZ1 + 1.4, 1, 260.0), (RZ0 - 1.4, -1, -160.0)):
            pts = [(edge + sgn * d, y) for (d, y) in prof] + [(far, -0.02)]
            for (z0, y0), (z1, y1) in zip(pts[:-1], pts[1:]):
                q = [(X0, y0, z0), (308.0, y0, z0), (308.0, y1, z1), (X0, y1, z1)]
                pc.bm_quad(bm, *(q if sgn > 0 else q[::-1]), uv_scale=1 / 3.0)
        # Residential & commercial lawns (x = 308..555 and 565..700), subdivided for rich October Michigan grass variation.
        for (xa, xb) in ((308.0, CROSS_X - CW - 0.5), (CROSS_X + CW + 0.5, X1 + 40.0)):
            xs = list(np.arange(xa, xb, 12.0)) + [xb]
            for x0, x1 in zip(xs[:-1], xs[1:]):
                for (za, zb) in ((RZ1 + 0.55, 68.0), (68.0, 86.0), (86.0, 260.0), (-160.0, 22.0), (22.0, 40.0), (40.0, RZ0 - 0.55)):
                    quad_xz(bm, x0, x1, za, zb, -0.025, uv=1 / 3.2)

    g = pc.bm_obj("plant_road_grass", grass, [m["grass"]], parent=root, smooth_angle=None)
    gq = pc.world_verts(g)
    # Authentic October Michigan cool-season grass: bright lively autumn green-olive turf (never dark muddy brown!),
    # with subtle yard-to-yard variation and faint golden-ochre dry-grass warmth near curbs and tree lines.
    patch_a = 0.5 + 0.5 * np.sin(gq[:, 0] * 0.085 + 0.6) * np.cos(gq[:, 2] * 0.13 - 0.4)
    patch_b = 0.5 + 0.5 * np.sin(gq[:, 0] * 0.21 - gq[:, 2] * 0.17)
    fresh_green = np.array([0.84, 1.00, 0.72], dtype=np.float32)
    october_warm = np.array([0.96, 0.94, 0.64], dtype=np.float32)
    gcol = fresh_green[None, :] * (1.0 - 0.36 * patch_a[:, None]) + october_warm[None, :] * (0.36 * patch_a[:, None])
    gcol *= (0.86 + 0.14 * patch_b)[:, None]
    pc.tint(g, np.clip(gcol, 0.0, 1.0))

    # Scattered fallen autumn orange, gold, amber, and russet maple/oak leaves along curbs, tree lawns, and residential yards!
    lf_rng = np.random.default_rng(101795)
    leaf_palette = [
        pc.hexc("#a84c22"),  # muted October sugar-maple rust
        pc.hexc("#b58a30"),  # weathered golden-ochre maple
        pc.hexc("#85341e"),  # deep russet red-brown
        pc.hexc("#9c6828"),  # warm dry amber-bronze
        pc.hexc("#6e4624"),  # dried red-oak umber
    ]
    n_gaps = _driveway_gaps(-1)
    s_gaps = _driveway_gaps(1)
    LV, LT, LUV, LC = [], [], [], []

    def add_leaf_patch(cx, cz, y, w, d, yaw, tile_i, col_rgb):
        ca, sa = math.cos(yaw), math.sin(yaw)
        hw, hd = w * 0.5, d * 0.5
        u0 = (tile_i % 2) * 0.5 + 0.004
        v0 = (tile_i // 2) * 0.5 + 0.004
        u1, v1 = u0 + 0.492, v0 + 0.492
        base = len(LV)
        corners = [(-hw, -hd, u0, v0), (hw, -hd, u1, v0), (hw, hd, u1, v1), (-hw, hd, u0, v1)]
        for (lx, lz, uu, vv) in corners:
            LV.append((cx + lx * ca - lz * sa, y, cz + lx * sa + lz * ca))
            LUV.append((uu, vv))
            LC.append(col_rgb)
        # Upward (+y) normal winding in glTF (x, y, z) -> Blender (x, -z, y).
        LT.extend([(base, base + 3, base + 2), (base, base + 2, base + 1)])

    def in_gap(x, gaps):
        return any(ga - 0.6 <= x <= gb + 0.6 for ga, gb in gaps)

    # 1. Curb-edge & gutter-side leaf drifts along both sides of the suburban & commercial corridor (x = 290..645).
    for (z_curb, sgn_out, gaps) in ((RZ0, -1.0, n_gaps), (RZ1, 1.0, s_gaps)):
        x = 292.0
        while x < 644.0:
            if not (CROSS_X - CW - 2.0 <= x <= CROSS_X + CW + 2.0) and not in_gap(x, gaps):
                # Leaf ribbon tucked right onto the turf edge beside the raised concrete curb (y = -0.012).
                col = leaf_palette[int(lf_rng.integers(0, len(leaf_palette)))]
                shade = float(lf_rng.uniform(0.84, 1.08))
                c_rgb = tuple(min(1.0, c * shade) for c in col)
                add_leaf_patch(x + float(lf_rng.uniform(-0.8, 0.8)),
                               z_curb + sgn_out * float(lf_rng.uniform(1.05, 2.35)),
                               -0.011, float(lf_rng.uniform(1.8, 3.0)), float(lf_rng.uniform(1.1, 1.8)),
                               float(lf_rng.uniform(0.0, math.pi)), int(lf_rng.integers(0, 4)), c_rgb)
                # Occasional wind-blown leaf drift right inside the asphalt curb gutter edge (y = 0.006).
                if lf_rng.random() < 0.65:
                    col2 = leaf_palette[int(lf_rng.integers(0, len(leaf_palette)))]
                    add_leaf_patch(x + float(lf_rng.uniform(-0.6, 0.6)),
                                   z_curb - sgn_out * float(lf_rng.uniform(0.20, 0.46)),
                                   0.006, float(lf_rng.uniform(1.4, 2.3)), float(lf_rng.uniform(0.42, 0.72)),
                                   float(lf_rng.uniform(-0.22, 0.22)), int(lf_rng.integers(0, 2)), col2)
                # Wind-blown autumn leaves & curb grit scattered right onto the suburban concrete sidewalk edges!
                if 310.0 <= x <= 495.0 and lf_rng.random() < 0.62:
                    col3 = leaf_palette[int(lf_rng.integers(0, len(leaf_palette)))]
                    z_sw = 47.55 if sgn_out < 0 else 59.95
                    add_leaf_patch(x + float(lf_rng.uniform(-0.7, 0.7)),
                                   z_sw + float(lf_rng.uniform(-0.48, 0.48)),
                                   0.029, float(lf_rng.uniform(1.1, 1.9)), float(lf_rng.uniform(0.55, 0.95)),
                                   float(lf_rng.uniform(0.0, math.pi)), int(lf_rng.integers(0, 4)), col3)
            x += float(lf_rng.uniform(2.2, 3.8))

    # 1b. Scattered autumn leaf drifts & wind-blown grit on residential driveway aprons & edges.
    for (hx, hz, sgn, _wk, _wc, _rc, _tc, gside, _dorm) in HOUSES:
        dx = hx + gside * 8.4
        z_ap = (RZ0 - 1.25) if sgn < 0 else (RZ1 + 1.25)
        for side_d in (-1.45, 1.45):
            col_d = leaf_palette[int(lf_rng.integers(0, len(leaf_palette)))]
            add_leaf_patch(dx + side_d + float(lf_rng.uniform(-0.25, 0.25)),
                           z_ap + float(lf_rng.uniform(-0.9, 0.9)),
                           0.019, float(lf_rng.uniform(0.95, 1.55)), float(lf_rng.uniform(0.65, 1.15)),
                           float(lf_rng.uniform(0.0, math.pi)), int(lf_rng.integers(0, 4)), col_d)

    # 2. Residential & commercial front-yard autumn leaf scatter blankets (north & south yards x = 312..640).
    for (z_lo, z_hi, gaps) in ((40.5, RZ0 - 1.6, n_gaps), (RZ1 + 1.6, 67.5, s_gaps)):
        x = 312.0
        while x < 640.0:
            if not (CROSS_X - CW - 3.5 <= x <= CROSS_X + CW + 3.5) and not in_gap(x, gaps):
                for _ in range(3):
                    col = leaf_palette[int(lf_rng.integers(0, len(leaf_palette)))]
                    shade = float(lf_rng.uniform(0.82, 1.08))
                    c_rgb = tuple(min(1.0, c * shade) for c in col)
                    add_leaf_patch(x + float(lf_rng.uniform(-2.0, 2.0)),
                                   float(lf_rng.uniform(z_lo, z_hi)),
                                   -0.010 - float(lf_rng.uniform(0.0, 0.004)),
                                   float(lf_rng.uniform(2.0, 3.4)), float(lf_rng.uniform(1.8, 3.0)),
                                   float(lf_rng.uniform(0.0, math.pi)), int(lf_rng.integers(0, 4)), c_rgb)
            x += float(lf_rng.uniform(4.2, 7.2))

    LVa = np.array(LV, dtype=np.float32)
    l_me = gw.mesh_from_arrays("plant_road_autumn_leaves", np.stack([LVa[:, 0], -LVa[:, 2], LVa[:, 1]], 1),
                               np.array(LT, dtype=np.int32), uvs=np.array(LUV, dtype=np.float32),
                               colors=np.array(LC, dtype=np.float32), smooth=False)
    l_me.materials.append(m["autumn_leaves"])
    gw.link(bpy.data.objects.new("plant_road_autumn_leaves", l_me), root)

    # Yellow traffic markings: dashed rural center, double yellow approaching & leaving the intersection.
    def yellow(bm):
        x = X0
        while x < 492.0:
            pc.bm_strip_on_ground(bm, (x, RC), (x + 3.0, RC), 0.11, 0.0, uv_len=0.9)
            x += 9.0
        for dz in (-0.11, 0.11):
            pc.bm_strip_on_ground(bm, (492.0, RC + dz), (STOP_X, RC + dz), 0.10, 0.001, uv_len=0.9)
            pc.bm_strip_on_ground(bm, (CROSS_X + CW + 2.4, RC + dz), (X1, RC + dz), 0.10, 0.001, uv_len=0.9)
            pc.bm_strip_on_ground(bm, (CROSS_X + dz, 10.0), (CROSS_X + dz, RZ0 - 3.2), 0.10, 0.001, uv_len=0.9)
            pc.bm_strip_on_ground(bm, (CROSS_X + dz, RZ1 + 3.2), (CROSS_X + dz, 96.0), 0.10, 0.001, uv_len=0.9)
        for (za, zb) in ((-160.0, 10.0), (96.0, 260.0)):
            z = za
            while z < zb - 3.0:
                pc.bm_strip_on_ground(bm, (CROSS_X, z), (CROSS_X, z + 3.0), 0.11, 0.0, uv_len=0.9)
                z += 9.0

    yl = pc.bm_obj("plant_road_lines_yellow", yellow, [m["line"]], parent=root, smooth_angle=None)
    pc.tint(yl, pl.C["line"])

    # White markings: fog lines, thick stop bars on all 4 legs, weathered zebra crosswalks, lane arrow.
    def white(bm):
        for z in (RZ0 + 0.25, RZ1 - 0.25):
            for (xa, xb) in ((X0, STOP_X - 0.4), (CROSS_X + CW + 2.8, X1)):
                pc.bm_strip_on_ground(bm, (xa, z), (xb, z), 0.10, 0.0, uv_len=0.9)
        for x in (CROSS_X - CW + 0.25, CROSS_X + CW - 0.25):
            for (za, zb) in ((-160.0, RZ0 - 3.5), (RZ1 + 3.5, 260.0)):
                pc.bm_strip_on_ground(bm, (x, za), (x, zb), 0.10, 0.0, uv_len=0.9)
        # Helper: subdivided road-paint bar so vertex colors capture realistic tire-track scrubbing across wheel paths.
        def painted_bar(p0, p1, width, y_off=0.002, segs=6):
            for k in range(segs):
                t0, t1 = k / segs, (k + 1) / segs
                qa = (p0[0] + (p1[0] - p0[0]) * t0, p0[1] + (p1[1] - p0[1]) * t0)
                qb = (p0[0] + (p1[0] - p0[0]) * t1, p0[1] + (p1[1] - p0[1]) * t1)
                pc.bm_strip_on_ground(bm, qa, qb, width, y_off, uv_len=0.9)

        # Thick white stop bars (0.55 m wide, subdivided for wheel-path scrubbing)
        painted_bar((STOP_X, RC + 0.2), (STOP_X, RZ1 - 0.15), 0.55, 0.002, segs=8)
        painted_bar((CROSS_X + CW + 2.4, RZ0 + 0.15), (CROSS_X + CW + 2.4, RC - 0.2), 0.55, 0.002, segs=8)
        painted_bar((CROSS_X - CW + 0.15, RZ0 - 3.2), (CROSS_X - 0.2, RZ0 - 3.2), 0.50, 0.002, segs=8)
        painted_bar((CROSS_X + 0.2, RZ1 + 3.2), (CROSS_X + CW - 0.15, RZ1 + 3.2), 0.50, 0.002, segs=8)
        # Continental zebra crosswalk bars on all 4 intersection legs (subdivided for realistic tire-track darkening)
        for x_cw in (CROSS_X - CW - 1.15, CROSS_X + CW + 1.15):
            for z_bar in np.arange(RZ0 + 0.55, RZ1 - 0.35, 0.95):
                painted_bar((x_cw - 0.85, z_bar), (x_cw + 0.85, z_bar), 0.42, 0.002, segs=4)
        for z_cw in (RZ0 - 1.45, RZ1 + 1.45):
            for x_bar in np.arange(CROSS_X - CW + 0.55, CROSS_X + CW - 0.35, 0.95):
                painted_bar((x_bar, z_cw - 0.80), (x_bar, z_cw + 0.80), 0.42, 0.002, segs=4)
        # Subtle straight-ahead pavement arrow in eastbound lane ahead of the stop bar
        pc.bm_strip_on_ground(bm, (535.5, LANE_E), (538.2, LANE_E), 0.22, 0.002, uv_len=0.9)
        for (p0, p1) in (((538.0, LANE_E - 0.42), (539.5, LANE_E)), ((538.0, LANE_E + 0.42), (539.5, LANE_E))):
            pc.bm_strip_on_ground(bm, p0, p1, 0.20, 0.002, uv_len=0.9)

    wl = pc.bm_obj("plant_road_lines_white", white, [m["line"]], parent=root, smooth_angle=None)

    def white_paint_wear(q):
        # Weathered aged thermoplastic road paint: darkened along all 4 main/crossroad wheel-track paths + salt mottling.
        w_e = np.exp(-((q[:, 2] - (LANE_E - 0.72)) / 0.48) ** 2) + np.exp(-((q[:, 2] - (LANE_E + 0.72)) / 0.48) ** 2)
        w_w = np.exp(-((q[:, 2] - (LANE_W - 0.72)) / 0.48) ** 2) + np.exp(-((q[:, 2] - (LANE_W + 0.72)) / 0.48) ** 2)
        w_c = np.exp(-((q[:, 0] - 558.15) / 0.55) ** 2) + np.exp(-((q[:, 0] - 561.85) / 0.55) ** 2)
        in_main = (q[:, 2] >= RZ0 - 0.2) & (q[:, 2] <= RZ1 + 0.2)
        in_cross = (q[:, 0] >= CROSS_X - CW - 0.2) & (q[:, 0] <= CROSS_X + CW + 0.2)
        tire_wear = np.where(in_main, (w_e + w_w) * 0.42, 0.0) + np.where(in_cross & ~in_main, w_c * 0.42, 0.0)
        mottle = 0.08 * np.sin(q[:, 0] * 1.7 + q[:, 2] * 2.3) + 0.05 * np.cos(q[:, 0] * 3.1 - q[:, 2] * 1.9)
        return np.clip(0.84 - tire_wear + mottle, 0.34, 0.92)

    pc.tint(wl, pc.hexc("#b5b0a2"), grime=white_paint_wear)
    pc.marker("plant_road_stop_line", (STOP_X, 0.0, LANE_E), -90.0, parent=root,
              extras={"note": "eastbound stop line; the car's front stops here"})


# ---------------------------------------------------------------------------
# Detailed galvanized steel mast-arm traffic signal & pedestrian controls
# ---------------------------------------------------------------------------
def build_signal(m, uv_reg, root):
    """Galvanized steel mast-arm signal assembly on SE and NW corners; preserves exact signal node contract."""
    px, pz = CROSS_X + CW + 3.0, RZ1 + 3.2   # (566.75, 60.7) SE corner
    nx, nz = CROSS_X - CW - 3.0, RZ0 - 3.2   # (553.25, 46.8) NW corner
    hx, hy, hz = px - 0.15, 5.95, LANE_E     # primary eastbound head over Roger's lane
    # Secondary eastbound signal head mounted on same mast arm over right edge (authentic MUTCD dual-head!)
    east_heads = [(hx, hy, hz), (hx, hy, hz + 2.35)]

    # Galvanized steel poles, flanged bases, tapered mast arms, streetlamp arms, gussets, controller cabinet
    def galv_steel(bm):
        for (sx, sz, arm_z, lamp_z) in ((px, pz, hz - 1.2, pz - 2.6), (nx, nz, RC - 0.2, nz + 2.6)):
            # Bolted steel base flange + 4 anchor bolts
            gw.bm_cyl(bm, (sx, 0.42, sz), (sx, 0.48, sz), 0.29, segs=12)
            for ang in (0.4, 1.97, 3.54, 5.11):
                gw.bm_cyl(bm, (sx + 0.22 * math.cos(ang), 0.46, sz + 0.22 * math.sin(ang)),
                          (sx + 0.22 * math.cos(ang), 0.56, sz + 0.22 * math.sin(ang)), 0.022, segs=6)
            # Tapered galvanized vertical mast shaft + top finial cap
            gw.bm_cyl(bm, (sx, 0.48, sz), (sx, 7.6, sz), 0.175, segs=14, radius2=0.12)
            gw.bm_cyl(bm, (sx, 7.6, sz), (sx, 7.72, sz), 0.135, segs=12, radius2=0.04)
            # Mast-arm mounting collar & flange plate
            gw.bm_cyl(bm, (sx, 6.72, sz), (sx, 7.12, sz), 0.195, segs=12)
            # Tapered horizontal mast arm spanning the traffic lanes
            gw.bm_cyl(bm, (sx, 6.92, sz), (sx, 6.98, arm_z), 0.11, segs=12, radius2=0.055)
            # Curved luminaire extension arm at top of signal pole
            gw.bm_tube(bm, [(sx, 7.55, sz), (sx, 8.35, (sz + lamp_z) * 0.5), (sx, 8.65, lamp_z)], 0.036, segs=8)
            gw.bm_box(bm, (sx, 8.62, lamp_z), (0.34, 0.14, 0.62), bevel=0.02, segs=1)
        # Mounting astro-brackets for both eastbound heads
        for (ex, ey, ez) in east_heads:
            gw.bm_cyl(bm, (ex + 0.15, 6.95, ez), (ex + 0.15, ey + 0.58, ez), 0.032, segs=8)
            box(bm, ex + 0.08, ex + 0.22, 6.86, 7.06, ez - 0.09, ez + 0.09)
        # Pedestrian push-button plate & housing on SE pole + short SW push-button bollard (clear of sightline)
        box(bm, px - 0.24, px - 0.16, 1.05, 1.38, pz - 0.09, pz + 0.09)
        gw.bm_cyl(bm, (px - 0.26, 1.15, pz), (px - 0.23, 1.15, pz), 0.028, segs=10)
        # NE pedestrian stub pole (with pedestrian box) + low 1.15 m SW push-button bollard (never blocks Mill Rd Hardware)
        gw.bm_cyl(bm, (px, 0.0, nz), (px, 3.55, nz), 0.085, segs=10)
        gw.bm_cyl(bm, (nx, 0.0, pz + 0.2), (nx, 1.18, pz + 0.2), 0.055, segs=10)
        box(bm, nx - 0.08, nx + 0.08, 0.92, 1.15, pz + 0.12, pz + 0.28)
        # NEMA brushed-galvanized traffic controller cabinet on SE corner behind pole
        box(bm, px + 2.0, px + 2.95, 0.25, 1.82, pz + 1.1, pz + 1.78)
        box(bm, px + 1.96, px + 2.99, 1.82, 1.92, pz + 1.06, pz + 1.82)
        # Overhead diagonal span wire supporting crossroad heads
        gw.bm_tube(bm, gw.sag_curve((nx, 7.05, nz), (px, 7.05, pz), 0.42, n=12), 0.012, segs=4)

    pc.bm_obj("plant_road_signal_pole", galv_steel, [m["galv"]], parent=root, smooth_angle=35)

    # Concrete pedestal bases for signal poles + controller cabinet pad
    def pedestals(bm):
        for (sx, sz) in ((px, pz), (nx, nz)):
            gw.bm_cyl(bm, (sx, -0.1, sz), (sx, 0.44, sz), 0.34, segs=14)
        box(bm, px + 1.88, px + 3.07, -0.05, 0.25, pz + 0.98, pz + 1.90)

    ped_obj = pc.bm_obj("plant_road_signal_pedestals", pedestals, [m["concrete"]], parent=root, smooth_angle=35)
    pc.tint(ped_obj, (0.62, 0.60, 0.56))

    # Warm intersection cobra-head lenses
    def lamp_lenses(bm):
        for (sx, lamp_z) in ((px, pz - 2.6), (nx, nz + 2.6)):
            quad_xz(bm, sx - 0.13, sx + 0.13, lamp_z - 0.22, lamp_z + 0.22, 8.54)

    pc.bm_obj("plant_road_signal_lamps", lamp_lenses, [m["sodium"]], parent=root, smooth_angle=None)

    # Street-name blade backings + pedestrian signal box housings
    def blade_and_ped_boxes(bm):
        # VAN DYKE AVE blade hanging cleanly along SE mast arm (z = 58.65..60.45, unobstructed by cross heads)
        box(bm, px - 0.04, px + 0.04, 6.22, 6.72, pz - 2.05, pz - 0.20)
        # MILL RD cross-street blade mounted on SE pole facing +z/-z
        box(bm, px - 1.45, px - 0.15, 6.22, 6.68, pz - 0.04, pz + 0.04)
        # Pedestrian signal housings on SE pole & NE stub pole (mounted at y=3.0..3.52 so DONT WALK reads clearly above steam)
        box(bm, px - 0.44, px - 0.16, 3.00, 3.52, pz - 0.25, pz + 0.25)
        box(bm, px - 0.44, px - 0.16, 3.00, 3.52, nz - 0.25, nz + 0.25)
        # Black hoods on pedestrian boxes
        box(bm, px - 0.60, px - 0.44, 3.48, 3.52, pz - 0.25, pz + 0.25)
        box(bm, px - 0.60, px - 0.44, 3.48, 3.52, nz - 0.25, nz + 0.25)

    bp = pc.bm_obj("plant_road_street_blade", blade_and_ped_boxes, [m["paint"]], parent=root, smooth_angle=None)
    v = pc.world_verts(bp)
    pc.tint(bp, np.where((v[:, 1] > 5.0)[:, None], np.array(pc.hexc("#155a30"))[None, :],
                         np.array(pc.hexc("#1c1e1d"))[None, :]))

    # Textured street-blade faces (VAN DYKE AVE + MILL RD)
    def blade_faces(bm):
        sign_quad(bm, (px - 0.045, 6.22, pz - 2.05), (px - 0.045, 6.22, pz - 0.20),
                  (px - 0.045, 6.72, pz - 0.20), (px - 0.045, 6.72, pz - 2.05), uv_reg["blade_vandyke"])
        sign_quad(bm, (px - 1.45, 6.22, pz + 0.045), (px - 0.15, 6.22, pz + 0.045),
                  (px - 0.15, 6.68, pz + 0.045), (px - 1.45, 6.68, pz + 0.045), uv_reg["blade_mill"])
        sign_quad(bm, (px - 0.15, 6.22, pz - 0.045), (px - 1.45, 6.22, pz - 0.045),
                  (px - 1.45, 6.68, pz - 0.045), (px - 0.15, 6.68, pz - 0.045), uv_reg["blade_mill"])

    pc.bm_obj("plant_road_street_blade_faces", blade_faces, [m["signs"]], parent=root, smooth_angle=None)

    # Glowing pedestrian DON'T WALK faces
    def ped_faces(bm):
        for zp in (pz, nz):
            sign_quad(bm, (px - 0.445, 3.03, zp - 0.22), (px - 0.445, 3.03, zp + 0.22),
                      (px - 0.445, 3.49, zp + 0.22), (px - 0.445, 3.49, zp - 0.22), uv_reg["ped_dont_walk"])

    pc.bm_obj("plant_road_ped_faces", ped_faces, [m["signs_lit"]], parent=root, smooth_angle=None)

    # REQUIRED contract empty: plant_road_signal + exact red/yellow/green children
    head = gw.empty("plant_road_signal", (hx, hy, hz), root)

    # Yellow signal housings (authentic Michigan DOT yellow signal bodies)
    def signal_bodies(bm):
        for (ex, ey, ez) in east_heads:
            box(bm, ex - 0.16, ex + 0.16, ey - 0.56, ey + 0.56, ez - 0.19, ez + 0.19)
            # Yellow retroreflective border rim on the backplate perimeter
            box(bm, ex - 0.035, ex - 0.015, ey - 0.74, ey + 0.74, ez - 0.36, ez + 0.36)

    sb = pc.bm_obj("plant_road_signal_body", signal_bodies, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(sb, pc.hexc("#d8a112"))

    # Matte black backplates + deep hooded tunnel visors for both eastbound heads
    def housing_black(bm):
        for (ex, ey, ez) in east_heads:
            box(bm, ex - 0.04, ex - 0.01, ey - 0.70, ey + 0.70, ez - 0.32, ez + 0.32)
            for k in range(3):
                y = ey + 0.36 - k * 0.36
                gw.bm_cyl(bm, (ex - 0.16, y + 0.02, ez), (ex - 0.44, y + 0.08, ez), 0.165, segs=16, cap=False)

    hs = pc.bm_obj("plant_road_signal_housing", housing_black, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(hs, pc.hexc("#1b1d1b"))

    # Exact contract lenses: red, yellow, green (both eastbound heads live inside each color mesh so they switch together)
    for k, name in enumerate(("red", "yellow", "green")):
        def lens(bm, k=k):
            for (ex, ey, ez) in east_heads:
                y = ey + 0.36 - k * 0.36
                gw.bm_cyl(bm, (ex - 0.165, y, ez), (ex - 0.18, y, ez), 0.145, segs=20)

        o = pc.bm_obj(f"plant_road_signal_{name}", lens, [m["signal_" + name]], parent=root, smooth_angle=None)
        bpy.context.view_layer.update()
        o.parent = head
        o.matrix_parent_inverse = head.matrix_world.inverted()

    # Westbound & crossroad signal heads (positioned cleanly over crossroad lanes so VAN DYKE AVE blade stays 100% clear)
    def other_heads(bm):
        for (x, y, z, ax) in ((nx, 5.95, LANE_W, "x"), (nx, 5.95, LANE_W - 2.1, "x"),
                              (CROSS_X + 1.85, 5.95, RZ1 + 0.3, "z"),
                              (CROSS_X - 1.85, 5.95, RZ0 - 0.3, "z")):
            if ax == "x":
                box(bm, x - 0.15, x + 0.15, y - 0.55, y + 0.55, z - 0.18, z + 0.18)
            else:
                box(bm, x - 0.18, x + 0.18, y - 0.55, y + 0.55, z - 0.15, z + 0.15)
            gw.bm_cyl(bm, (x, y + 0.55, z), (x, 6.96, z), 0.028, segs=6)

    oh = pc.bm_obj("plant_road_signal_others", other_heads, [m["paint"]], parent=root, smooth_angle=30)
    pc.tint(oh, pc.hexc("#2a2c29"))


# ---------------------------------------------------------------------------
# Timber utility poles, crossarms, insulators, transformers, power lines,
# highway W-beam guardrails, and MUTCD roadside signs
# ---------------------------------------------------------------------------
def build_roadside(m, uv_reg, root):
    # Utility pole positions continuing seamlessly from plant_lot.glb (spacing 42 m, clear of intersection & driveways)
    pole_xs = [189.0, 231.0, 273.0, 315.0, 355.0, 396.0, 444.0, 486.0, 528.0, 598.0, 640.0]
    pole_z = 59.5

    def poles(bm):
        for x in pole_xs:
            # Tapered creosote timber pole
            gw.bm_cyl(bm, (x, -0.5, pole_z), (x, 11.2, pole_z), 0.155, segs=10, radius2=0.11)
            # Double timber crossarms bolted near top
            for dx in (-0.11, 0.11):
                gw.bm_box(bm, (x + dx, 10.45, pole_z), (0.09, 0.11, 2.55), uv_scale=1.0)
            # Diagonal steel V-braces
            for sz in (-0.75, 0.75):
                gw.bm_cyl(bm, (x, 9.75, pole_z), (x, 10.42, pole_z + sz), 0.016, segs=6)
            # Lower telecom bracket
            gw.bm_box(bm, (x, 7.8, pole_z - 0.15), (0.08, 0.08, 0.36), uv_scale=1.0)
        # Three primary sagging power conductors + lower telecom cable bundle
        for off in (-1.08, 0.0, 1.08):
            for xa, xb in zip(pole_xs[:-1], pole_xs[1:]):
                sag = 0.75 if (xb - xa) < 55.0 else 1.05
                gw.bm_tube(bm, gw.sag_curve((xa, 10.66, pole_z + off), (xb, 10.66, pole_z + off), sag, n=10), 0.010, segs=4)
        for xa, xb in zip(pole_xs[:-1], pole_xs[1:]):
            sag = 0.55 if (xb - xa) < 55.0 else 0.80
            gw.bm_tube(bm, gw.sag_curve((xa, 7.8, pole_z - 0.25), (xb, 7.8, pole_z - 0.25), sag, n=10), 0.014, segs=4)

    up = pc.bm_obj("plant_road_utility_poles", poles, [m["paint"]], parent=root, smooth_angle=30)
    pc.tint(up, pc.hexc("#3d3226"), grime=lambda q: pc.ground_dirt(q, 1.4, 0.35))

    # Glazed ceramic pin insulators, pole-mounted transformers, and cobra-head streetlamps
    def pole_hardware(bm):
        for x in pole_xs:
            for off in (-1.08, 0.0, 1.08):
                gw.bm_cyl(bm, (x, 10.50, pole_z + off), (x, 10.66, pole_z + off), 0.042, segs=8, radius2=0.028)
        for tx in (273.0, 396.0, 528.0):
            gw.bm_cyl(bm, (tx, 8.2, pole_z - 0.45), (tx, 9.25, pole_z - 0.45), 0.24, segs=12)
            for dz in (-0.09, 0.09):
                gw.bm_cyl(bm, (tx, 9.25, pole_z - 0.45 + dz), (tx, 9.52, pole_z - 0.45 + dz), 0.030, segs=8, radius2=0.020)
        for sx in (355.0, 444.0, 528.0, 598.0):
            gw.bm_tube(bm, [(sx, 8.8, pole_z - 0.1), (sx, 9.3, 58.6), (sx, 9.55, 57.5)], 0.032, segs=8)
            gw.bm_box(bm, (sx, 9.52, 57.25), (0.32, 0.14, 0.56), bevel=0.02, segs=1)

    pc.bm_obj("plant_road_utility_hardware", pole_hardware, [m["galv"]], parent=root, smooth_angle=35)

    def street_lamp_lenses(bm):
        for sx in (355.0, 444.0, 528.0, 598.0):
            quad_xz(bm, sx - 0.12, sx + 0.12, 57.05, 57.45, 9.44)

    pc.bm_obj("plant_road_street_lamps", street_lamp_lenses, [m["sodium"]], parent=root, smooth_angle=None)

    # Galvanized W-beam highway guardrail along rural transition (x = 182..302, continuing plant_lot.glb)
    def guardrails(bm):
        for (x0, x1, z0, face_sgn) in ((182.0, 300.0, 58.65, -1.0), (184.0, 290.0, 48.85, 1.0)):
            w_prof = [
                (0.0, 0.42), (0.045 * face_sgn, 0.45), (0.045 * face_sgn, 0.52),
                (0.008 * face_sgn, 0.56), (0.008 * face_sgn, 0.60),
                (0.045 * face_sgn, 0.64), (0.045 * face_sgn, 0.71), (0.0, 0.74),
                (-0.025 * face_sgn, 0.74), (-0.025 * face_sgn, 0.42),
            ]
            gw.bm_sweep(bm, [(x0, 0.0, z0), (x1, 0.0, z0)], [(-a, b) for (a, b) in w_prof], (0, 1, 0), closed_profile=True)
            for xe in (x0, x1):
                gw.bm_box(bm, (xe, 0.58, z0 - 0.02 * face_sgn), (0.24, 0.31, 0.11), bevel=0.02, segs=1)
            px_ = x0 + 1.0
            while px_ < x1 - 0.5:
                gw.bm_box(bm, (px_, 0.34, z0 - 0.07 * face_sgn), (0.08, 0.78, 0.10))
                px_ += 2.5

    pc.bm_obj("plant_road_guardrails", guardrails, [m["guardrail"]], parent=root, smooth_angle=30)

    # Roadside MUTCD signs: SPEED LIMIT 35 (x=205 & x=346), SIGNAL AHEAD (x=426), STOP AHEAD (x=496)
    sign_specs = [
        (205.0, RZ1 + 1.45, "rect", "speed_35"),
        (346.0, RZ1 + 1.25, "rect", "speed_35"),
        (426.0, RZ1 + 1.25, "diam", "signal_ahead"),
        (496.0, RZ1 + 1.25, "diam", "stop_ahead"),
    ]

    def sign_posts_and_backs(bm):
        for (sx, sz, kind, _key) in sign_specs:
            box(bm, sx - 0.028, sx + 0.028, -0.25, 2.55, sz - 0.028, sz + 0.028)
            if kind == "rect":
                box(bm, sx - 0.036, sx - 0.020, 1.55, 2.48, sz - 0.34, sz + 0.34)
            else:
                # Diamond backing plate behind the face
                h = 0.46
                x = sx - 0.026
                pc.bm_quad(bm, (x, 2.08 - h, sz), (x, 2.08, sz - h), (x, 2.08 + h, sz), (x, 2.08, sz + h))

    pc.bm_obj("plant_road_sign_posts", sign_posts_and_backs, [m["galv"]], parent=root, smooth_angle=None)

    def sign_faces(bm):
        for (sx, sz, kind, key) in sign_specs:
            if kind == "rect":
                sign_quad(bm, (sx - 0.040, 1.55, sz - 0.34), (sx - 0.040, 1.55, sz + 0.34),
                          (sx - 0.040, 2.48, sz + 0.34), (sx - 0.040, 2.48, sz - 0.34), uv_reg[key])
            else:
                diamond_sign_quad(bm, sx - 0.036, 2.08, sz, 0.46, uv_reg[key])

    pc.bm_obj("plant_road_sign_faces", sign_faces, [m["signs"]], parent=root, smooth_angle=None)

    # Corner red cast-iron Michigan fire hydrant (SE corner, x=568.0, z=60.1) & blue USPS corner drop box (x=570.4, z=60.35)
    def street_furniture(bm):
        # Fire hydrant
        hx_, hz_ = 568.0, 60.15
        gw.bm_cyl(bm, (hx_, 0.10, hz_), (hx_, 0.68, hz_), 0.105, segs=12)
        gw.bm_cyl(bm, (hx_, 0.68, hz_), (hx_, 0.80, hz_), 0.125, segs=12, radius2=0.04)
        gw.bm_cyl(bm, (hx_, 0.80, hz_), (hx_, 0.86, hz_), 0.032, segs=6)
        gw.bm_cyl(bm, (hx_, 0.54, hz_ - 0.16), (hx_, 0.54, hz_ + 0.16), 0.045, segs=8)
        gw.bm_cyl(bm, (hx_ - 0.15, 0.52, hz_), (hx_, 0.52, hz_), 0.055, segs=8)
        # Blue USPS mailbox collection box
        mx_, mz_ = 570.4, 60.45
        box(bm, mx_ - 0.28, mx_ + 0.28, 0.32, 1.22, mz_ - 0.26, mz_ + 0.26)
        gw.bm_cyl(bm, (mx_ - 0.28, 1.22, mz_), (mx_ + 0.28, 1.22, mz_), 0.26, segs=10)
        for lx in (-0.22, 0.22):
            for lz in (-0.20, 0.20):
                box(bm, mx_ + lx - 0.03, mx_ + lx + 0.03, 0.08, 0.34, mz_ + lz - 0.03, mz_ + lz + 0.03)

    sf = pc.bm_obj("plant_road_street_furniture", street_furniture, [m["paint"]], parent=root, smooth_angle=35)
    v = pc.world_verts(sf)
    pc.tint(sf, np.where((v[:, 0] < 569.2)[:, None], np.array(pc.hexc("#b52018"))[None, :],
                         np.array(pc.hexc("#1c3f7a"))[None, :]))


# ---------------------------------------------------------------------------
# Buildings: Industrial annex, Merrick Tool & Die, 10 Michigan Ranch/Bungalow
# Houses, Oakland Auto Parts (NW), Macomb Service Gas Station (NE), Mill Rd
# Hardware (SE)
# ---------------------------------------------------------------------------
def build_buildings(m, uv_reg, root):
    glass = gw.pbr_material("pr_window_glass", base=(0.035, 0.045, 0.055), roughness=0.09, metallic=0.22)

    # --- 1. Brick walls (weathered running-bond Michigan brick, vertex-tinted per building) ---
    def brick_walls(bm):
        # Industrial annex pump house (south side, x=242..252, z=66..73)
        box(bm, 242.0, 252.0, 0.0, 3.6, 66.0, 73.0, uv=1 / 1.4)
        # Merrick Tool & Die brick office wing front
        box(bm, 336.0, 352.0, 0.0, 4.2, 30.0, 40.0, uv=1 / 1.4)
        # Brick houses + brick lower wainscot on clapboard houses + brick chimneys on all houses
        for (hx, hz, sgn, wk, _wc, _rc, _tc, gside, _dorm) in HOUSES:
            if wk == "brick":
                box(bm, hx - 6.0, hx + 6.0, 0.42, 3.0, hz - 4.5, hz + 4.5, uv=1 / 1.4)
                box(bm, hx + gside * 6.0, hx + gside * 11.4, 0.35, 2.7, hz - 3.6, hz + 3.6, uv=1 / 1.4)
            else:
                # Brick wainscot on front facade of clapboard houses
                zf = hz + 4.5 if sgn < 0 else hz - 4.5
                box(bm, hx - 6.03, hx + 6.03, 0.42, 1.15, zf - 0.05, zf + 0.05, uv=1 / 1.4)
            # Brick chimney on every house
            box(bm, hx - 3.3, hx - 2.5, 3.3, 5.7, hz - sgn * 1.4, hz - sgn * 0.6, uv=1 / 1.2)
        # Oakland Auto Parts (NW corner, x=510..547, z=24.5..37.5): brick pilasters, west bay wall, parapet piers
        box(bm, 510.0, 520.2, 0.0, 4.7, 24.5, 37.5, uv=1 / 1.5)
        box(bm, 545.6, 547.2, 0.0, 5.3, 24.5, 37.65, uv=1 / 1.5)
        box(bm, 519.6, 521.0, 0.0, 5.3, 36.8, 37.65, uv=1 / 1.5)
        box(bm, 510.0, 547.2, 0.0, 0.95, 37.1, 37.62, uv=1 / 1.4)
        # Macomb Service (NE corner, x=591..614, z=22..36): weathered brick base & end walls
        box(bm, 591.0, 614.0, 0.0, 1.1, 22.0, 36.05, uv=1 / 1.4)
        box(bm, 612.8, 614.2, 0.0, 4.5, 22.0, 36.1, uv=1 / 1.5)
        box(bm, 591.0, 592.4, 0.0, 4.5, 22.0, 26.2, uv=1 / 1.5)
        # Mill Rd Hardware (SE corner, x=574..612, z=70..81.5): full weathered brick commercial shell
        box(bm, 574.0, 612.0, 0.0, 4.7, 70.0, 81.5, uv=1 / 1.5)
        box(bm, 573.8, 612.2, 4.7, 5.35, 69.9, 71.0, uv=1 / 1.5)
        # Distant crossroad commercial brick building north of intersection (fills far-left horizon past gas station!)
        box(bm, 576.0, 610.0, 0.0, 5.4, -14.0, 6.0, uv=1 / 1.6)
        box(bm, 514.0, 544.0, 0.0, 5.0, -10.0, 8.0, uv=1 / 1.6)

    br_obj = pc.bm_obj("plant_road_brick_walls", brick_walls, [m["brick"]], parent=root, smooth_angle=None)
    bv = pc.world_verts(br_obj)
    bcol = np.tile(np.array(pc.hexc("#8c4a38")), (len(bv), 1))
    # Vary brick tone per house & commercial building
    for (hx, hz, sgn, wk, wc, _rc, _tc, _g, _d) in HOUSES:
        if wk == "brick":
            mask = (np.abs(bv[:, 0] - hx) < 12.2) & (np.abs(bv[:, 2] - hz) < 6.0) & (bv[:, 1] < 3.2)
            bcol[mask] = pc.hexc(wc)
    bcol[(bv[:, 0] > 508) & (bv[:, 0] < 549) & (bv[:, 2] < 42)] = pc.hexc("#8a4b3a")   # Oakland Auto Parts brick
    bcol[(bv[:, 0] > 589) & (bv[:, 2] < 42)] = pc.hexc("#965c46")                      # Macomb Service brick
    bcol[(bv[:, 0] > 572) & (bv[:, 2] > 68)] = pc.hexc("#7e4535")                      # Mill Rd Hardware brick
    pc.tint(br_obj, bcol, grime=lambda q: pc.ground_dirt(q, 0.85, 0.28))

    # --- 2. Painted CMU cinderblock walls (industrial annex, Merrick wainscot, Oakland Auto Parts, Macomb Service) ---
    def cmu_walls(bm):
        # Industrial annex storage warehouse (north side, x=216..252, z=24..37)
        box(bm, 216.0, 252.0, 0.0, 5.2, 24.0, 37.0, uv=1 / 1.6)
        # Merrick Tool & Die CMU wainscot
        box(bm, 299.9, 336.1, 0.0, 2.3, 21.9, 40.1, uv=1 / 1.6)
        # Oakland Auto Parts main painted block body & upper parapet
        box(bm, 520.2, 546.8, 0.0, 4.7, 24.5, 37.45, uv=1 / 1.6)
        box(bm, 510.0, 547.0, 4.65, 5.35, 36.8, 37.55, uv=1 / 1.6)
        # Macomb Service station painted white cinderblock walls (upper service bays & office)
        box(bm, 591.1, 613.8, 1.05, 4.45, 22.1, 35.95, uv=1 / 1.6)
        # Concrete block foundations for all houses
        for (hx, hz, _sgn, _wk, _wc, _rc, _tc, gside, _d) in HOUSES:
            box(bm, hx - 6.1, hx + 6.1, -0.05, 0.45, hz - 4.6, hz + 4.6, uv=1 / 1.4)
            box(bm, hx + gside * 6.0, hx + gside * 11.45, -0.05, 0.38, hz - 3.65, hz + 3.65, uv=1 / 1.4)

    cmu_obj = pc.bm_obj("plant_road_cmu_walls", cmu_walls, [m["cmu"]], parent=root, smooth_angle=None)
    cv = pc.world_verts(cmu_obj)
    ccol = np.tile(np.array(pc.hexc("#8d8b83")), (len(cv), 1))
    ccol[(cv[:, 0] > 508) & (cv[:, 0] < 549) & (cv[:, 2] < 42)] = pc.hexc("#cfc5b0")   # Oakland Auto tan CMU
    ccol[(cv[:, 0] > 589) & (cv[:, 2] < 42)] = pc.hexc("#dad6cc")                      # Macomb Service white CMU
    pc.tint(cmu_obj, ccol, grime=lambda q: pc.ground_dirt(q, 0.75, 0.30))

    # --- 3. Painted shells (Merrick steel upper walls, clapboard house walls, gas station canopy) ---
    def painted_shells(bm):
        # Merrick Tool & Die upper steel bay
        box(bm, 300.0, 336.0, 2.25, 6.2, 22.0, 40.0)
        # Clapboard house walls + attached garages
        for (hx, hz, _sgn, wk, _wc, _rc, _tc, gside, dorm) in HOUSES:
            if wk == "clap":
                box(bm, hx - 6.0, hx + 6.0, 0.42, 3.0, hz - 4.5, hz + 4.5)
                box(bm, hx + gside * 6.0, hx + gside * 11.4, 0.35, 2.7, hz - 3.6, hz + 3.6)
            if dorm:
                # Front roof dormer (box height ends flush at dormer eaves y=4.30 + solid front gable triangle up to ridge 4.86)
                out_d = 1.0 if _sgn < 0 else -1.0
                zd = hz + 2.2 if _sgn < 0 else hz - 2.2
                box(bm, hx - 1.35, hx + 1.35, 3.1, 4.30, zd - 1.0, zd + 1.0)
                z_df = zd + out_d * 1.0
                if out_d > 0:
                    pc.bm_quad(bm, (hx - 1.35, 4.28, z_df), (hx + 1.35, 4.28, z_df),
                               (hx + 0.02, 4.86, z_df), (hx - 0.02, 4.86, z_df))
                else:
                    pc.bm_quad(bm, (hx + 1.35, 4.28, z_df), (hx - 1.35, 4.28, z_df),
                               (hx - 0.02, 4.86, z_df), (hx + 0.02, 4.86, z_df))
        # Macomb Service fuel canopy structural deck & 4 clad steel columns
        box(bm, 568.5, 586.5, 4.70, 5.42, 31.5, 43.5)
        for (cx_, cz_) in ((571.0, 33.8), (584.0, 33.8), (571.0, 41.2), (584.0, 41.2)):
            box(bm, cx_ - 0.24, cx_ + 0.24, 0.0, 4.70, cz_ - 0.24, cz_ + 0.24)
        # Fuel dispensers (4 detailed 1990s pumps on 2 islands)
        for cz_ in (35.2, 39.8):
            for cx_ in (574.0, 581.0):
                box(bm, cx_ - 0.42, cx_ + 0.42, 0.18, 1.85, cz_ - 0.28, cz_ + 0.28)
                box(bm, cx_ - 0.45, cx_ + 0.45, 1.85, 2.02, cz_ - 0.30, cz_ + 0.30)

    ps_obj = pc.bm_obj("plant_road_buildings", painted_shells, [m["paint"]], parent=root, smooth_angle=None)
    pv = pc.world_verts(ps_obj)
    pcol = np.tile(np.array(pc.hexc("#958f80")), (len(pv), 1))
    for (hx, hz, _sgn, wk, wc, _rc, _tc, _g, _d) in HOUSES:
        mask = (np.abs(pv[:, 0] - hx) < 12.2) & (np.abs(pv[:, 2] - hz) < 5.5)
        pcol[mask] = pc.hexc(wc)
    pcol[(pv[:, 0] > 566) & (pv[:, 2] < 46)] = pc.hexc("#e2dfd6")                      # Macomb canopy white
    pcol[(pv[:, 0] > 572) & (pv[:, 0] < 583) & (pv[:, 1] > 1.82) & (pv[:, 1] < 2.05)] = pc.hexc("#b3261e")  # pump caps
    pc.tint(ps_obj, pcol, grime=lambda q: pc.ground_dirt(q, 0.7, 0.22))

    # --- 4. Siding ribs (Merrick steel R-panel ribs + full-wrap clapboard lap siding on all clapboard houses) ---
    def siding_ribs(bm):
        x = 300.2
        while x < 336.0:
            box(bm, x - 0.02, x + 0.02, 2.3, 6.2, 40.0, 40.035)
            x += 0.32
        for (hx, hz, sgn, wk, _wc, _rc, _tc, gside, _d) in HOUSES:
            if wk != "clap":
                continue
            zf = hz + 4.51 if sgn < 0 else hz - 4.51
            # Crisp 17 cm horizontal clapboard lap courses across the road-facing facade AND west/east gable walls + garage.
            y = 1.22
            while y < 2.94:
                box(bm, hx - 6.02, hx + 6.02, y, y + 0.022, zf - 0.018, zf + 0.018)
                y += 0.175
            # West-facing & east-facing side gable walls (directly visible as Roger drives east!)
            y = 0.50
            while y < 2.94:
                box(bm, hx - 6.03, hx - 5.99, y, y + 0.022, hz - 4.52, hz + 4.52)
                box(bm, hx + 5.99, hx + 6.03, y, y + 0.022, hz - 4.52, hz + 4.52)
                y += 0.175
            # Gable triangle clapboard courses tapering cleanly up to the ridge at y = 4.82.
            y = 3.06
            while y < 4.72:
                frac = (y - 2.98) / (4.85 - 2.98)
                hw_g = max(0.25, 4.45 * (1.0 - frac))
                box(bm, hx - 6.03, hx - 5.99, y, y + 0.022, hz - hw_g, hz + hw_g)
                box(bm, hx + 5.99, hx + 6.03, y, y + 0.022, hz - hw_g, hz + hw_g)
                y += 0.19
            # Garage front & outer side clapboard courses.
            gx0, gx1 = (hx + 6.0, hx + 11.4) if gside > 0 else (hx - 11.4, hx - 6.0)
            zg = hz + 3.61 if sgn < 0 else hz - 3.61
            gx_out = gx1 if gside > 0 else gx0
            y = 0.48
            while y < 2.62:
                box(bm, gx0, gx1, y, y + 0.020, zg - 0.015, zg + 0.015)
                box(bm, gx_out - 0.02, gx_out + 0.02, y, y + 0.020, hz - 3.62, hz + 3.62)
                y += 0.18

    rb = pc.bm_obj("plant_road_siding", siding_ribs, [m["paint"]], parent=root, smooth_angle=None)
    rv = pc.world_verts(rb)
    rcol = np.tile(np.array(pc.hexc("#827c70")), (len(rv), 1))
    # Tint each clapboard house's lap courses to a crisp 0.84 shadow-edge shade of that house's own wall paint!
    for (hx, hz, _sgn, wk, wc, _rc, _tc, _g, _d) in HOUSES:
        if wk == "clap":
            mask = (np.abs(rv[:, 0] - hx) < 12.2) & (np.abs(rv[:, 2] - hz) < 5.6)
            rcol[mask] = np.array(pc.hexc(wc)) * 0.82
    pc.tint(rb, rcol, grime=lambda q: pc.ground_dirt(q, 0.7, 0.22))

    # --- 5. Pitched asphalt-shingle house roofs (gable roofs, overhangs, garage roofs, dormers) ---
    def shingle_roofs(bm):
        for (hx, hz, sgn, _wk, _wc, _rc, _tc, gside, dorm) in HOUSES:
            # Main house gable roof (ridge along x)
            for rs in (-1, 1):
                pc.bm_quad(bm, (hx - 6.55, 2.92, hz + rs * 5.15), (hx + 6.55, 2.92, hz + rs * 5.15),
                           (hx + 6.55, 4.95, hz), (hx - 6.55, 4.95, hz), uv_scale=1 / 1.4)
                pc.bm_quad(bm, (hx + 6.55, 2.92, hz + rs * 5.15), (hx - 6.55, 2.92, hz + rs * 5.15),
                           (hx - 6.55, 4.95, hz), (hx + 6.55, 4.95, hz), uv_scale=1 / 1.4)
            # Porch roof overhang on front side
            z_porch = hz + 4.5 if sgn < 0 else hz - 4.5
            z_out = z_porch - sgn * 1.9
            pc.bm_quad(bm, (hx - 2.4, 2.88, z_porch), (hx + 2.4, 2.88, z_porch),
                       (hx + 2.4, 2.52, z_out), (hx - 2.4, 2.52, z_out), uv_scale=1 / 1.4)
            pc.bm_quad(bm, (hx + 2.4, 2.88, z_porch), (hx - 2.4, 2.88, z_porch),
                       (hx - 2.4, 2.52, z_out), (hx + 2.4, 2.52, z_out), uv_scale=1 / 1.4)
            # Attached garage low-pitch gable roof (ridge along z)
            gx_c = hx + gside * 8.7
            for gs in (-1, 1):
                pc.bm_quad(bm, (gx_c + gs * 3.1, 2.62, hz - 4.0), (gx_c + gs * 3.1, 2.62, hz + 4.0),
                           (gx_c, 3.68, hz + 4.0), (gx_c, 3.68, hz - 4.0), uv_scale=1 / 1.4)
                pc.bm_quad(bm, (gx_c + gs * 3.1, 2.62, hz + 4.0), (gx_c + gs * 3.1, 2.62, hz - 4.0),
                           (gx_c, 3.68, hz - 4.0), (gx_c, 3.68, hz + 4.0), uv_scale=1 / 1.4)
            if dorm:
                out_d = 1.0 if sgn < 0 else -1.0
                zd = hz + 2.2 if sgn < 0 else hz - 2.2
                z_d0 = zd - out_d * 1.02
                z_d1 = zd + out_d * 1.18
                for ds in (-1, 1):
                    pc.bm_quad(bm, (hx + ds * 1.56, 4.26, z_d0), (hx + ds * 1.56, 4.26, z_d1),
                               (hx, 4.90, z_d1), (hx, 4.90, z_d0), uv_scale=1 / 1.2)
                    pc.bm_quad(bm, (hx + ds * 1.56, 4.26, z_d1), (hx + ds * 1.56, 4.26, z_d0),
                               (hx, 4.90, z_d0), (hx, 4.90, z_d1), uv_scale=1 / 1.2)

    sr = pc.bm_obj("plant_road_roofs", shingle_roofs, [m["shingle"]], parent=root, smooth_angle=None)
    sv = pc.world_verts(sr)
    scol = np.tile(np.array(pc.hexc("#3e3a36")), (len(sv), 1))
    for (hx, hz, _sgn, _wk, _wc, rc, _tc, _g, _d) in HOUSES:
        mask = (np.abs(sv[:, 0] - hx) < 12.5) & (np.abs(sv[:, 2] - hz) < 6.5)
        scol[mask] = pc.hexc(rc)
    pc.tint(sr, scol)

    # --- 6. Architectural trim: gable ends, porches, windows, shutters, garage doors, parapets, service bay doors, HVAC ---
    def trim_and_details(bm):
        for (hx, hz, sgn, _wk, _wc, _rc, _tc, gside, _d) in HOUSES:
            zf = hz + 4.5 if sgn < 0 else hz - 4.5
            out = -sgn  # points from facade toward road (+1 north side, -1 south side)
            # Gable end triangles
            for xe in (hx - 6.0, hx + 6.0):
                pc.bm_quad(bm, (xe, 2.98, hz - 4.5), (xe, 2.98, hz + 4.5), (xe, 4.85, hz + 0.02), (xe, 4.85, hz - 0.02))
                pc.bm_quad(bm, (xe, 2.98, hz + 4.5), (xe, 2.98, hz - 4.5), (xe, 4.85, hz - 0.02), (xe, 4.85, hz + 0.02))
            # Garage gable triangles
            gx0, gx1 = (hx + 6.0, hx + 11.4) if gside > 0 else (hx - 11.4, hx - 6.0)
            gx_c = 0.5 * (gx0 + gx1)
            for ze in (hz - 3.6, hz + 3.6):
                pc.bm_quad(bm, (gx0, 2.68, ze), (gx1, 2.68, ze), (gx_c, 3.62, ze), (gx_c, 3.62, ze))
                pc.bm_quad(bm, (gx1, 2.68, ze), (gx0, 2.68, ze), (gx_c, 3.62, ze), (gx_c, 3.62, ze))
            # Crisp outer corner trim boards on clapboard houses + gable rake bargeboards & frieze trim on every house.
            for cx_c in (hx - 6.0, hx + 6.0):
                for cz_c in (hz - 4.5, hz + 4.5):
                    box(bm, cx_c - 0.065, cx_c + 0.065, 0.42, 2.98, cz_c - 0.065, cz_c + 0.065)
            # Crisp pitched white gable rake boards (bargeboards) framing west & east roof overhangs.
            for xe_r in (hx - 6.52, hx + 6.52):
                for rs in (-1, 1):
                    p0_r = (xe_r, 2.86, hz + rs * 5.15)
                    p1_r = (xe_r, 4.94, hz)
                    gw.bm_tube(bm, [p0_r, p1_r], 0.065, segs=4)
            # Crisp eave frieze board running along top of front wall under the gutter.
            box(bm, hx - 6.08, hx + 6.08, 2.84, 2.98, zf, zf + out * 0.06)
            # Mullioned 6-over-6 window frames with projecting sills, header drip-caps, inner muntins & side shutters.
            # Siding ribs extend to out*0.028; window glazing sits cleanly at out*0.048 and muntins sit proud at out*0.058..0.088.
            for wx in (hx - 4.1, hx + 3.8):
                # Projecting sill & top drip-cap header lintel
                box(bm, wx - 0.78, wx + 0.78, 1.00, 1.09, zf, zf + out * 0.125)
                box(bm, wx - 0.76, wx + 0.76, 2.20, 2.30, zf, zf + out * 0.110)
                # Outer jamb casings + central meeting rail + vertical/horizontal 6-over-6 sash mullions
                for e in (-0.70, 0.70):
                    box(bm, wx + e - 0.055, wx + e + 0.055, 1.09, 2.20, zf, zf + out * 0.096)
                for e in (-0.23, 0.23):
                    box(bm, wx + e - 0.022, wx + e + 0.022, 1.09, 2.20, zf + out * 0.058, zf + out * 0.084)
                box(bm, wx - 0.68, wx + 0.68, 1.61, 1.67, zf + out * 0.056, zf + out * 0.090)
                for ym_h in (1.35, 1.93):
                    box(bm, wx - 0.68, wx + 0.68, ym_h - 0.018, ym_h + 0.018, zf + out * 0.058, zf + out * 0.082)
            # West-facing side gable windows with projecting sills, drip-caps, and 4-over-4 mullions (faces approaching driver!)
            xw = hx - 6.00
            for wz in (hz - 1.6, hz + 1.6):
                box(bm, xw - 0.125, xw + 0.01, 1.04, 1.13, wz - 0.60, wz + 0.60)
                box(bm, xw - 0.110, xw + 0.01, 2.13, 2.23, wz - 0.58, wz + 0.58)
                for e in (-0.54, 0.54):
                    box(bm, xw - 0.096, xw + 0.01, 1.13, 2.13, wz + e - 0.048, wz + e + 0.048)
                box(bm, xw - 0.084, xw - 0.058, 1.13, 2.13, wz - 0.022, wz + 0.022)
                box(bm, xw - 0.090, xw - 0.056, 1.60, 1.66, wz - 0.54, wz + 0.54)
                for ym_s in (1.36, 1.88):
                    box(bm, xw - 0.082, xw - 0.058, ym_s - 0.016, ym_s + 0.016, wz - 0.52, wz + 0.52)
            # Dormer trim: crisp white gable bargeboards, corner trim & mullioned dormer window.
            if _d:
                zd = hz + 2.2 if sgn < 0 else hz - 2.2
                z_df = zd + out * 1.0
                z_d_rake = zd + out * 1.17
                for ds in (-1, 1):
                    gw.bm_tube(bm, [(hx + ds * 1.56, 4.24, z_d_rake), (hx, 4.90, z_d_rake)], 0.052, segs=4)
                    box(bm, hx + ds * 1.35 - 0.045, hx + ds * 1.35 + 0.045, 3.30, 4.30, z_df - 0.04, z_df + out * 0.05)
                # Dormer 2-over-2 window sill, header, jambs & muntins
                box(bm, hx - 0.56, hx + 0.56, 3.40, 3.46, z_df, z_df + out * 0.095)
                box(bm, hx - 0.55, hx + 0.55, 4.14, 4.21, z_df, z_df + out * 0.085)
                for e in (-0.50, 0.50):
                    box(bm, hx + e - 0.042, hx + e + 0.042, 3.46, 4.14, z_df, z_df + out * 0.078)
                box(bm, hx - 0.018, hx + 0.018, 3.46, 4.14, z_df + out * 0.052, z_df + out * 0.072)
                box(bm, hx - 0.48, hx + 0.48, 3.78, 3.82, z_df + out * 0.052, z_df + out * 0.074)
            # Front door 3-sided outer trim casing (side jambs + header framing the recessed accent door leaf!)
            for e in (-0.52, 0.52):
                box(bm, hx + e - 0.065, hx + e + 0.065, 0.44, 2.54, zf, zf + out * 0.085)
            box(bm, hx - 0.60, hx + 0.60, 2.44, 2.57, zf, zf + out * 0.100)
            # Upper door lite muntins inside the front door glass opening
            box(bm, hx - 0.014, hx + 0.014, 1.78, 2.28, zf + out * 0.064, zf + out * 0.080)
            box(bm, hx - 0.30, hx + 0.30, 2.02, 2.05, zf + out * 0.064, zf + out * 0.080)
            # Covered porch slab, steps, columns, top rail & porch railing spindles!
            box(bm, hx - 2.35, hx + 2.35, 0.0, 0.44, zf, zf + out * 1.75)
            box(bm, hx - 0.95, hx + 0.95, 0.0, 0.22, zf + out * 1.75, zf + out * 2.15)
            for px_ in (hx - 2.15, hx - 0.95, hx + 0.95, hx + 2.15):
                box(bm, px_ - 0.065, px_ + 0.065, 0.44, 2.54, zf + out * 1.62, zf + out * 1.74)
            for rx0, rx1 in ((hx - 2.15, hx - 0.95), (hx + 0.95, hx + 2.15)):
                box(bm, rx0, rx1, 1.14, 1.21, zf + out * 1.65, zf + out * 1.71)
                box(bm, rx0, rx1, 0.52, 0.57, zf + out * 1.66, zf + out * 1.70)
                for sp_i in range(1, 6):
                    spx = rx0 + (rx1 - rx0) * (sp_i / 6.0)
                    box(bm, spx - 0.018, spx + 0.018, 0.56, 1.15, zf + out * 1.665, zf + out * 1.695)
            # Porch fascia board along porch roof front edge + main gutter & downspout
            box(bm, hx - 2.42, hx + 2.42, 2.44, 2.58, zf + out * 1.84, zf + out * 1.94)
            box(bm, hx - 6.55, hx + 6.55, 2.80, 2.94, zf + out * 0.55, zf + out * 0.68)
            box(bm, hx + 5.85, hx + 5.96, 0.0, 2.82, zf + out * 0.55, zf + out * 0.66)
            # Sectional white garage door with outer perimeter jamb/header trim, recessed panel stiles & top window mullions!
            zg = hz + 3.60 if sgn < 0 else hz - 3.60
            # Outer white perimeter casing framing the recessed garage opening
            for e in (-2.22, 2.22):
                box(bm, gx_c + e - 0.08, gx_c + e + 0.08, 0.0, 2.30, zg, zg + out * 0.115)
            box(bm, gx_c - 2.32, gx_c + 2.32, 2.21, 2.34, zg, zg + out * 0.125)
            # Main white sectional door slab (recessed cleanly inside outer frame) + raised horizontal/vertical panel stiles
            box(bm, gx_c - 2.14, gx_c + 2.14, 0.04, 2.21, zg, zg + out * 0.045)
            for k in range(4):
                y_row = 0.06 + k * 0.54
                # Horizontal rails framing each door section
                box(bm, gx_c - 2.14, gx_c + 2.14, y_row, y_row + 0.075, zg + out * 0.045, zg + out * 0.072)
                box(bm, gx_c - 2.14, gx_c + 2.14, y_row + 0.435, y_row + 0.505, zg + out * 0.045, zg + out * 0.072)
                # Vertical stiles separating the 4 raised/recessed carriage panels across each row
                for sx_g in (-2.14, -1.07, 0.0, 1.07, 2.14):
                    box(bm, gx_c + sx_g - 0.055, gx_c + sx_g + 0.055, y_row, y_row + 0.505, zg + out * 0.045, zg + out * 0.072)
                if k == 3:
                    # Top row: crisp white central window muntin bars dividing each of the 4 garage lites
                    for wx_g in (-1.605, -0.535, 0.535, 1.605):
                        box(bm, gx_c + wx_g - 0.015, gx_c + wx_g + 0.015, y_row + 0.075, y_row + 0.435, zg + out * 0.060, zg + out * 0.076)
                        box(bm, gx_c + wx_g - 0.46, gx_c + wx_g + 0.46, y_row + 0.245, y_row + 0.270, zg + out * 0.060, zg + out * 0.076)

        # Industrial annex roof coping & roll-up door
        box(bm, 215.8, 252.2, 5.18, 5.45, 23.8, 37.2)
        box(bm, 224.0, 229.0, 0.0, 4.0, 37.0, 37.1)
        box(bm, 241.8, 252.2, 3.55, 3.85, 65.8, 73.2)

        # Merrick Tool & Die overhead doors, roof coping, HVAC units, dumpster
        box(bm, 299.8, 336.2, 6.2, 6.48, 21.8, 40.2)
        box(bm, 336.0, 352.2, 4.2, 4.45, 29.8, 40.2)
        for dx0 in (303.0, 310.0):
            box(bm, dx0, dx0 + 4.3, 0.0, 4.4, 40.04, 40.12)
            for k in range(1, 8):
                box(bm, dx0, dx0 + 4.3, k * 0.55, k * 0.55 + 0.02, 40.12, 40.14)
        box(bm, 318.0, 318.95, 0.0, 2.15, 40.04, 40.10)
        box(bm, 306.0, 309.5, 6.2, 7.25, 29.0, 33.0)  # rooftop HVAC
        box(bm, 337.0, 340.0, 0.0, 1.4, 41.0, 42.8)   # green dumpster

        # Oakland Auto Parts (NW corner): service bay door, aluminum mullions, parapet coping, awning, HVAC, bollards, tire rack
        box(bm, 509.8, 547.4, 5.32, 5.52, 36.7, 37.75)
        box(bm, 509.8, 547.4, 4.65, 4.88, 24.3, 37.65)
        # West service bay overhead door (x=512.0..517.8, facing +z)
        box(bm, 512.0, 517.8, 0.0, 3.45, 37.48, 37.58)
        for k in range(1, 7):
            box(bm, 512.0, 517.8, k * 0.54, k * 0.54 + 0.025, 37.58, 37.61)
        # Storefront flat metal canopy overhang & vertical mullions (x=521..545)
        box(bm, 520.5, 546.0, 3.08, 3.38, 37.5, 38.85)
        for mx in np.arange(521.5, 545.5, 2.4):
            box(bm, mx - 0.05, mx + 0.05, 0.95, 3.08, 37.44, 37.56)
        box(bm, 531.5, 533.8, 0.0, 2.35, 37.42, 37.56)  # entry door frame
        # Rooftop HVAC + yellow corner bollards + outside oil/tire display rack
        box(bm, 526.0, 530.5, 4.7, 5.65, 29.5, 33.0)
        for bx in (511.4, 518.4):
            gw.bm_cyl(bm, (bx, 0.0, 38.1), (bx, 1.05, 38.1), 0.085, segs=10)
        # Tire rack outside west service bay
        for tx in np.arange(521.5, 525.0, 0.36):
            gw.bm_cyl(bm, (tx, 0.36, 38.15), (tx + 0.24, 0.36, 38.15), 0.34, segs=12)

        # Macomb Service (NE corner): canopy red/navy valance trim, pump islands, hoses, service bay doors, bollards, ice chest
        box(bm, 590.8, 614.4, 4.45, 4.75, 21.8, 36.2)
        # Two concrete pump islands
        for cz_ in (35.2, 39.8):
            box(bm, 571.0, 584.0, 0.0, 0.18, cz_ - 0.65, cz_ + 0.65)
        # Yellow protective bollards at canopy columns & island ends
        for (bx, bz) in ((570.6, 35.2), (584.4, 35.2), (570.6, 39.8), (584.4, 39.8)):
            gw.bm_cyl(bm, (bx, 0.0, bz), (bx, 1.02, bz), 0.08, segs=10)
        # Pump black rubber hoses
        for cz_ in (35.2, 39.8):
            for cx_ in (574.0, 581.0):
                gw.bm_tube(bm, [(cx_ - 0.43, 1.55, cz_), (cx_ - 0.56, 0.95, cz_), (cx_ - 0.43, 1.22, cz_)], 0.018, segs=6)
        # Two service bay roll-up doors on Macomb Service west wall (x=591.0, facing -x toward Roger!)
        for bz0 in (26.6, 31.2):
            box(bm, 590.92, 591.08, 0.0, 3.25, bz0, bz0 + 3.8)
            for k in range(1, 6):
                box(bm, 590.89, 590.94, k * 0.54, k * 0.54 + 0.025, bz0, bz0 + 3.8)
        # Storefront door & office window mullions on south face (z=36.0)
        for mx in np.arange(593.0, 612.0, 2.6):
            box(bm, mx - 0.05, mx + 0.05, 1.05, 3.15, 35.96, 36.08)
        # Outside blue ice chest & air/water stand
        box(bm, 591.2, 592.2, 0.0, 1.25, 22.8, 25.0)
        gw.bm_cyl(bm, (568.2, 0.0, 44.6), (568.2, 1.35, 44.6), 0.06, segs=8)
        box(bm, 568.0, 568.4, 1.15, 1.55, 44.45, 44.75)

        # Mill Rd Hardware (SE corner, x=574..612, z=70..81.5): green metal canopy awning, mullions, coping, HVAC
        box(bm, 573.7, 612.3, 5.32, 5.52, 69.8, 71.2)
        box(bm, 573.7, 612.3, 4.65, 4.88, 69.9, 81.7)
        box(bm, 575.0, 610.5, 3.05, 3.42, 68.5, 70.05)  # storefront awning facing road (-z)
        for mx in np.arange(576.5, 609.5, 2.8):
            box(bm, mx - 0.05, mx + 0.05, 0.90, 3.05, 69.92, 70.04)
        box(bm, 591.0, 593.6, 0.0, 2.40, 69.90, 70.06)  # hardware entry door
        box(bm, 586.0, 590.5, 4.7, 5.65, 74.5, 78.0)    # rooftop HVAC

        # Concrete parking wheel stops at Oakland Auto Parts & Mill Rd Hardware
        for wx in (524.0, 534.0, 542.0):
            box(bm, wx - 0.85, wx + 0.85, 0.0, 0.14, 39.2, 39.42)
        for wx in (582.0, 594.0, 604.0):
            box(bm, wx - 0.85, wx + 0.85, 0.0, 0.14, 67.6, 67.82)

    tr = pc.bm_obj("plant_road_trim", trim_and_details, [m["paint"]], parent=root, smooth_angle=None)
    tv = pc.world_verts(tr)
    tcol = np.tile(np.array(pc.hexc("#e6e4dc")), (len(tv), 1))
    # Subtle poured-concrete porch slabs & front steps so porch stoops separate cleanly from white railings/doors!
    for (hx, hz, sgn, *_r) in HOUSES:
        zf = hz + 4.5 if sgn < 0 else hz - 4.5
        out = -sgn
        porch_m = (np.abs(tv[:, 0] - hx) < 2.42) & (tv[:, 1] <= 0.46) & ((tv[:, 2] - zf) * out > -0.05) & ((tv[:, 2] - zf) * out < 2.25)
        tcol[porch_m] = pc.hexc("#b2b0a8")
    # Dark shutters on houses (outer sides of windows)
    tcol[(tv[:, 0] > 300) & (tv[:, 0] < 345) & (tv[:, 2] < 45)] = pc.hexc("#c5c2b8")
    tcol[(tv[:, 0] > 336.5) & (tv[:, 0] < 340.5) & (tv[:, 1] < 1.5) & (tv[:, 2] < 45)] = pc.hexc("#2c5838")  # dumpster
    # Oakland Auto Parts blue awning + black tire rack + yellow bollards
    tcol[(tv[:, 0] > 520) & (tv[:, 0] < 546.5) & (tv[:, 1] > 3.0) & (tv[:, 1] < 3.45) & (tv[:, 2] > 37.3) & (tv[:, 2] < 39.2)] = pc.hexc("#1b3a6b")
    tcol[(tv[:, 0] > 521.0) & (tv[:, 0] < 525.5) & (tv[:, 1] < 0.8) & (tv[:, 2] > 37.6) & (tv[:, 2] < 38.8)] = pc.hexc("#18191b")
    tcol[(tv[:, 0] > 510.8) & (tv[:, 0] < 519.0) & (tv[:, 1] < 1.15) & (tv[:, 2] > 37.7) & (tv[:, 2] < 38.6)] = pc.hexc("#d8a214")
    # Macomb Service yellow bollards + black pump hoses + concrete islands
    tcol[(tv[:, 0] > 570) & (tv[:, 0] < 585) & (tv[:, 1] < 1.1) & (tv[:, 2] > 34.4) & (tv[:, 2] < 40.6)] = pc.hexc("#d8a214")
    tcol[(tv[:, 0] > 570.5) & (tv[:, 0] < 584.5) & (tv[:, 1] < 0.22) & (tv[:, 2] > 34.2) & (tv[:, 2] < 40.8)] = pc.hexc("#9c9a92")
    tcol[(tv[:, 0] > 573) & (tv[:, 0] < 582) & (tv[:, 1] > 0.8) & (tv[:, 1] < 1.7) & (tv[:, 2] > 34.5) & (tv[:, 2] < 40.5)] = pc.hexc("#161718")
    # Mill Rd Hardware dark green awning
    tcol[(tv[:, 0] > 574.5) & (tv[:, 0] < 611.0) & (tv[:, 1] > 3.0) & (tv[:, 1] < 3.5) & (tv[:, 2] > 68.3) & (tv[:, 2] < 70.2)] = pc.hexc("#1c4d2e")
    pc.tint(tr, tcol)

    # Distinctly tinted dark louvered exterior shutters, paneled accent front doors & sectional garage door grooves/hardware.
    shutter_pal = ("#25382c", "#263344", "#452422", "#353431")

    def house_shutters(bm):
        for (hx, hz, sgn, _wk, _wc, _rc, _tc, gside, _d) in HOUSES:
            zf = hz + 4.5 if sgn < 0 else hz - 4.5
            out = -sgn
            for wx in (hx - 4.1, hx + 3.8):
                for sh in (-0.96, 0.96):
                    box(bm, wx + sh - 0.21, wx + sh + 0.21, 1.04, 2.24, zf + out * 0.028, zf + out * 0.072)
            # Side gable shutters flanking the west-facing windows facing approaching traffic.
            xw = hx - 6.00
            for wz in (hz - 1.6, hz + 1.6):
                for sh in (-0.76, 0.76):
                    box(bm, xw - 0.072, xw - 0.028, 1.08, 2.18, wz + sh - 0.17, wz + sh + 0.17)
            # Recessed 6-panel accent front door leaf + raised stiles/rails + threshold sill + brass-toned handle!
            box(bm, hx - 0.46, hx + 0.46, 0.47, 2.44, zf, zf + out * 0.048)
            # Outer door stiles, bottom/lock/top rails & center mullion stile creating authentic recessed panels
            for sx_d in (-0.40, 0.0, 0.40):
                hw_s = 0.065 if abs(sx_d) > 0.1 else 0.045
                box(bm, hx + sx_d - hw_s, hx + sx_d + hw_s, 0.48, 2.43, zf + out * 0.048, zf + out * 0.066)
            for y0_d, y1_d in ((0.48, 0.68), (1.12, 1.24), (1.66, 1.78), (2.28, 2.43)):
                box(bm, hx - 0.46, hx + 0.46, y0_d, y1_d, zf + out * 0.048, zf + out * 0.066)
            # Dark stoop threshold & raised metallic door knob + deadbolt on right lock stile
            box(bm, hx - 0.56, hx + 0.56, 0.44, 0.485, zf, zf + out * 0.12)
            gw.bm_cyl(bm, (hx + 0.36, 1.38, zf + out * 0.066), (hx + 0.36, 1.38, zf + out * 0.125), 0.028, segs=10)
            gw.bm_cyl(bm, (hx + 0.36, 1.50, zf + out * 0.066), (hx + 0.36, 1.50, zf + out * 0.096), 0.020, segs=8)
            # Sectional garage door: dark horizontal panel joint shadow grooves, recessed panel bevel shadows,
            # bottom rubber weatherstrip seal, and center locking T-handle!
            gx0, gx1 = (hx + 6.0, hx + 11.4) if gside > 0 else (hx - 11.4, hx - 6.0)
            gx_c = 0.5 * (gx0 + gx1)
            zg = hz + 3.60 if sgn < 0 else hz - 3.60
            # Bottom rubber weatherstrip grounding garage door cleanly to the concrete driveway
            box(bm, gx_c - 2.15, gx_c + 2.15, 0.0, 0.048, zg, zg + out * 0.075)
            # Crisp dark horizontal shadow seams separating the 4 garage door sections
            for k in (1, 2, 3):
                ys_g = 0.04 + k * 0.54
                box(bm, gx_c - 2.14, gx_c + 2.14, ys_g - 0.016, ys_g + 0.016, zg + out * 0.066, zg + out * 0.079)
            # Subtle recessed shadow bevels inside the 12 lower carriage panels (gives real depth under overcast sky!)
            for k in range(3):
                y_row = 0.06 + k * 0.54
                for wx_g in (-1.605, -0.535, 0.535, 1.605):
                    box(bm, gx_c + wx_g - 0.43, gx_c + wx_g + 0.43, y_row + 0.415, y_row + 0.438, zg + out * 0.045, zg + out * 0.058)
                    box(bm, gx_c + wx_g - 0.43, gx_c + wx_g - 0.405, y_row + 0.078, y_row + 0.435, zg + out * 0.045, zg + out * 0.058)
            # Center garage door locking T-handle
            box(bm, gx_c - 0.09, gx_c + 0.09, 0.89, 0.93, zg + out * 0.072, zg + out * 0.115)

    sh_obj = pc.bm_obj("plant_road_house_shutters", house_shutters, [m["paint"]], parent=root, smooth_angle=None)
    shv = pc.world_verts(sh_obj)
    shcol = np.tile(np.array(pc.hexc("#263344")), (len(shv), 1))
    for idx_h, (hx, hz, sgn, _wk, _wc, _rc, _tc, gside, _d) in enumerate(HOUSES):
        mask = (np.abs(shv[:, 0] - hx) < 12.2) & (np.abs(shv[:, 2] - hz) < 5.5)
        shcol[mask] = pc.hexc(shutter_pal[idx_h % len(shutter_pal)])
        # Shade garage door seams, panel bevels, seal & handle in crisp neutral charcoal-gray so they never look colored.
        gx_c = hx + gside * 8.7
        gmask = (np.abs(shv[:, 0] - gx_c) < 2.35) & (np.abs(shv[:, 2] - hz) < 4.2)
        shcol[gmask] = pc.hexc("#4b4e52")
        # Brass doorknob accent on the front door lock stile
        knob_m = (np.abs(shv[:, 0] - (hx + 0.36)) < 0.06) & (shv[:, 1] > 1.32) & (shv[:, 1] < 1.56) & (np.abs(shv[:, 2] - hz) < 5.0)
        shcol[knob_m] = pc.hexc("#c8a248")
    pc.tint(sh_obj, shcol)

    # --- 7. Warm interior glow behind commercial storefront windows & select house windows/porches + dark window glazing ---
    house_warm = gw.pbr_material("pr_house_warm_glow", base=(1.0, 0.80, 0.46), roughness=0.35,
                                 emission=(1.0, 0.72, 0.30), emission_strength=4.5, double_sided=True)
    porch_bulb = gw.pbr_material("pr_porch_lantern_glow", base=(1.0, 0.88, 0.62), roughness=0.20,
                                 emission=(1.0, 0.80, 0.42), emission_strength=7.5, double_sided=True)

    def warm_interiors(bm):
        # Oakland Auto Parts glowing retail storefront interior
        pc.bm_quad(bm, (521.0, 0.98, 37.38), (545.0, 0.98, 37.38), (545.0, 3.04, 37.38), (521.0, 3.04, 37.38))
        # Macomb Service glowing station office interior
        pc.bm_quad(bm, (592.5, 1.08, 35.90), (612.0, 1.08, 35.90), (612.0, 3.12, 35.90), (592.5, 3.12, 35.90))
        # Mill Rd Hardware glowing retail storefront interior (facing -z toward road)
        pc.bm_quad(bm, (609.5, 0.95, 70.08), (576.0, 0.95, 70.08), (576.0, 3.02, 70.08), (609.5, 3.02, 70.08))
        # Canopy recessed soffit light strips under Macomb Service canopy
        for cz_ in (34.4, 37.5, 40.6):
            for cx_ in (572.5, 577.5, 582.5):
                pc.bm_quad(bm, (cx_ - 0.55, 4.68, cz_ - 0.35), (cx_ - 0.55, 4.68, cz_ + 0.35),
                           (cx_ + 0.55, 4.68, cz_ + 0.35), (cx_ + 0.55, 4.68, cz_ - 0.35))

    pc.bm_obj("plant_road_warm_interiors", warm_interiors, [m["vestibule_glow"]], parent=root, smooth_angle=None)

    # Warm glowing kitchen/living-room windows & porch lanterns on select Michigan houses along Drive Home!
    LIT_HOUSES = {0, 2, 4, 5, 7, 8, 9}

    def house_warm_lights(bm):
        for idx, (hx, hz, sgn, *_r) in enumerate(HOUSES):
            if idx not in LIT_HOUSES:
                continue
            out = 1.0 if sgn < 0 else -1.0
            zf = hz + 4.548 if sgn < 0 else hz - 4.548
            # Warm lit front kitchen/living-room window (mutually exclusive with dark window_glass, 2 cm clear of siding!).
            wx_lit = hx - 4.1 if idx % 2 == 0 else hx + 3.8
            if sgn < 0:
                pc.bm_quad(bm, (wx_lit - 0.65, 1.10, zf), (wx_lit + 0.65, 1.10, zf),
                           (wx_lit + 0.65, 2.18, zf), (wx_lit - 0.65, 2.18, zf), mat=0)
            else:
                pc.bm_quad(bm, (wx_lit + 0.65, 1.10, zf), (wx_lit - 0.65, 1.10, zf),
                           (wx_lit - 0.65, 2.18, zf), (wx_lit + 0.65, 2.18, zf), mat=0)
            # Warm lit west-facing side kitchen window (mutually exclusive with dark window_glass, 2.2 cm clear of siding!).
            xw_lit = hx - 6.052
            wz_lit = hz + (1.6 if sgn < 0 else -1.6)
            pc.bm_quad(bm, (xw_lit, 1.14, wz_lit - 0.50), (xw_lit, 1.14, wz_lit + 0.50),
                       (xw_lit, 2.12, wz_lit + 0.50), (xw_lit, 2.12, wz_lit - 0.50), mat=0)
            # Glowing warm-amber covered porch wall sconce lantern + soft soffit lamp glow beside the front door.
            lx_p = hx - 0.72
            lz_p = zf + out * 0.14
            gw.bm_box(bm, (lx_p, 2.12, lz_p), (0.16, 0.24, 0.16), mat=1, bevel=0.02, segs=1, uv_scale=1.0)
            # Warm porch ceiling globe under the covered porch overhang.
            gw.bm_cyl(bm, (hx, 2.74, zf + out * 0.85), (hx, 2.60, zf + out * 0.85), 0.14, mat=1, segs=12)

    pc.bm_obj("plant_road_house_lights", house_warm_lights, [house_warm, porch_bulb], parent=root, smooth_angle=30)

    def window_glass(bm):
        for idx, (hx, hz, sgn, _wk, _wc, _rc, _tc, gside, dorm) in enumerate(HOUSES):
            out = 1.0 if sgn < 0 else -1.0
            zf = hz + 4.548 if sgn < 0 else hz - 4.548
            is_lit = idx in LIT_HOUSES
            wx_lit = (hx - 4.1 if idx % 2 == 0 else hx + 3.8) if is_lit else None
            wz_lit = (hz + (1.6 if sgn < 0 else -1.6)) if is_lit else None
            for wx in (hx - 4.1, hx + 3.8):
                if wx_lit is not None and abs(wx - wx_lit) < 0.05:
                    continue  # Mutually exclusive with house_warm_lights: zero Z-fighting!
                pc.bm_quad(bm, (wx - 0.65, 1.10, zf), (wx + 0.65, 1.10, zf), (wx + 0.65, 2.18, zf), (wx - 0.65, 2.18, zf))
            # West-facing side window glass (skip lit window to guarantee zero Z-fighting)
            xw = hx - 6.052
            for wz in (hz - 1.6, hz + 1.6):
                if wz_lit is not None and abs(wz - wz_lit) < 0.05:
                    continue
                pc.bm_quad(bm, (xw, 1.14, wz - 0.50), (xw, 1.14, wz + 0.50), (xw, 2.12, wz + 0.50), (xw, 2.12, wz - 0.50))
            # Dormer dark window glazing
            if dorm:
                zd_g = (hz + 2.2 if sgn < 0 else hz - 2.2) + out * 1.045
                pc.bm_quad(bm, (hx - 0.48, 3.46, zd_g), (hx + 0.48, 3.46, zd_g), (hx + 0.48, 4.14, zd_g), (hx - 0.48, 4.14, zd_g))
            # Front door upper glass lite
            z_dl = hz + 4.558 if sgn < 0 else hz - 4.558
            pc.bm_quad(bm, (hx - 0.30, 1.78, z_dl), (hx + 0.30, 1.78, z_dl), (hx + 0.30, 2.28, z_dl), (hx - 0.30, 2.28, z_dl))
            # Top-row dark glazed windows across the sectional garage door
            gx_c = hx + gside * 8.7
            zg_w = (hz + 3.60 if sgn < 0 else hz - 3.60) + out * 0.054
            for wx_g in (-1.605, -0.535, 0.535, 1.605):
                pc.bm_quad(bm, (gx_c + wx_g - 0.46, 1.76, zg_w), (gx_c + wx_g + 0.46, 1.76, zg_w),
                           (gx_c + wx_g + 0.46, 2.11, zg_w), (gx_c + wx_g - 0.46, 2.11, zg_w))
        # Merrick office windows
        for (x0, x1) in ((337.0, 341.0), (343.0, 347.0)):
            pc.bm_quad(bm, (x0, 1.0, 40.02), (x1, 1.0, 40.02), (x1, 2.25, 40.02), (x0, 2.25, 40.02))
        # Storefront glazing over warm interiors
        pc.bm_quad(bm, (521.0, 0.98, 37.50), (545.0, 0.98, 37.50), (545.0, 3.04, 37.50), (521.0, 3.04, 37.50))
        pc.bm_quad(bm, (592.5, 1.08, 36.02), (612.0, 1.08, 36.02), (612.0, 3.12, 36.02), (592.5, 3.12, 36.02))
        pc.bm_quad(bm, (609.5, 0.95, 69.98), (576.0, 0.95, 69.98), (576.0, 3.02, 69.98), (609.5, 3.02, 69.98))

    pn = pc.bm_obj("plant_road_window_glass", window_glass, [m["booth_glass"]], parent=root, smooth_angle=None)
    pn.data.materials[0].use_backface_culling = False

    # --- 8. Commercial asphalt parking lots & aprons ---
    def side_lots(bm):
        quad_xz(bm, 212.0, 286.0, 36.5, RZ0 - 1.4, -0.012)          # industrial annex yard
        quad_xz(bm, 296.0, 356.0, 40.0, RZ0 - 0.4, -0.012)          # Merrick Tool & Die lot
        quad_xz(bm, 506.0, 553.0, 37.2, 46.8, -0.010)               # Oakland Auto Parts customer lot
        quad_xz(bm, 567.0, 620.0, 20.0, 46.8, -0.010)               # Macomb Service station forecourt
        quad_xz(bm, 567.0, 618.0, 60.7, 70.2, -0.010)               # Mill Rd Hardware customer lot

    lt = pc.bm_obj("plant_road_side_lots", side_lots, [m["asphalt"]], parent=root, smooth_angle=None)
    pc.tint(lt, (0.60, 0.60, 0.58))

    # --- 9. Wooden residential fences & galvanized rural mailboxes on timber posts ---
    def wood_fences(bm):
        # Privacy & split-rail fences separating house yards and wrapping the SW corner yard
        fence_runs = [
            # North side lot dividers & backyard rails
            ((364.0, 22.0), (364.0, 42.0), 1.65),
            ((396.0, 24.0), (396.0, 40.0), 1.55),
            ((428.0, 24.0), (428.0, 40.0), 1.55),
            ((460.0, 24.0), (460.0, 40.0), 1.65),
            ((496.0, 24.0), (496.0, 44.5), 1.75),
            # South side lot dividers + SW corner cedar privacy fence
            ((314.0, 65.0), (314.0, 84.0), 1.55),
            ((347.0, 66.0), (347.0, 84.0), 1.60),
            ((381.0, 66.0), (381.0, 84.0), 1.55),
            ((415.0, 66.0), (415.0, 84.0), 1.60),
            ((449.0, 66.0), (449.0, 84.0), 1.65),
            ((486.0, 65.0), (486.0, 84.0), 1.65),
            ((538.0, 63.0), (549.5, 63.0), 1.75),  # SW corner front cedar fence
            ((549.5, 63.0), (549.5, 84.0), 1.75),  # SW corner side cedar fence along crossroad
        ]
        for (p0, p1, h) in fence_runs:
            x0_, z0_ = p0
            x1_, z1_ = p1
            dx, dz = x1_ - x0_, z1_ - z0_
            L = math.hypot(dx, dz)
            if abs(dx) > abs(dz):
                box(bm, min(x0_, x1_), max(x0_, x1_), 0.05, h, z0_ - 0.04, z0_ + 0.04)
            else:
                box(bm, x0_ - 0.04, x0_ + 0.04, 0.05, h, min(z0_, z1_), max(z0_, z1_))
            steps = max(2, int(L / 2.6))
            for i in range(steps + 1):
                f = i / steps
                px_, pz_ = x0_ + dx * f, z0_ + dz * f
                box(bm, px_ - 0.06, px_ + 0.06, -0.1, h + 0.08, pz_ - 0.06, pz_ + 0.06)

    fn = pc.bm_obj("plant_road_fences", wood_fences, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(fn, pc.hexc("#7b654c"), grime=lambda q: pc.ground_dirt(q, 0.55, 0.30))

    # Galvanized rural mailboxes on timber posts along both residential sides
    def mailbox_posts(bm):
        for (hx, hz, sgn, _wk, _wc, _rc, _tc, gside, _d) in HOUSES:
            if hx > 500:
                continue
            dx = hx + gside * 8.4
            mx = dx - gside * 2.5
            mz = (RZ0 - 1.15) if sgn < 0 else (RZ1 + 1.15)
            box(bm, mx - 0.055, mx + 0.055, -0.25, 1.04, mz - 0.055, mz + 0.055)
            box(bm, mx - 0.24, mx + 0.24, 1.00, 1.05, mz - 0.14, mz + 0.14)

    mp = pc.bm_obj("plant_road_mailbox_posts", mailbox_posts, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(mp, pc.hexc("#5d4b38"))

    def mailbox_cans(bm):
        for (hx, hz, sgn, _wk, _wc, _rc, _tc, gside, _d) in HOUSES:
            if hx > 500:
                continue
            dx = hx + gside * 8.4
            mx = dx - gside * 2.5
            mz = (RZ0 - 1.15) if sgn < 0 else (RZ1 + 1.15)
            # Rounded-top galvanized mailbox facing the road
            gw.bm_lathe(bm, (mx, 1.13, mz - 0.24), (0, 0, 1), [(0.0, 0.0), (0.10, 0.0), (0.10, 0.48), (0.0, 0.48)], segs=12)
            box(bm, mx - 0.10, mx + 0.10, 1.04, 1.13, mz - 0.24, mz + 0.24)

    pc.bm_obj("plant_road_mailboxes", mailbox_cans, [m["galv"]], parent=root, smooth_angle=35)

    # --- 10. Crisp 1990s business signage cabinets, price pylon, canopy valances & fuel pump faces ---
    def sign_structures(bm):
        # Merrick Tool & Die fascia board (facing +z)
        box(bm, 314.0, 323.0, 4.45, 5.75, 40.02, 40.12)
        # Oakland Auto Parts main fascia cabinet (facing +z) & east corner sign (facing +x)
        box(bm, 521.0, 545.0, 3.60, 5.15, 37.55, 37.76)
        box(bm, 547.1, 547.3, 3.60, 4.95, 29.0, 35.8)
        # Oakland service bay header plaque
        box(bm, 512.0, 518.0, 3.55, 4.35, 37.55, 37.65)
        # Macomb Service building fascia cabinet (facing -x toward Roger & facing +z)
        box(bm, 590.85, 591.05, 3.55, 4.55, 25.0, 35.2)
        box(bm, 593.0, 611.5, 3.50, 4.55, 36.02, 36.18)
        # Macomb Service tall price pylon (x=583.0, z=45.4: frames 100% cleanly inside open windshield at stop bar!)
        gw.bm_cyl(bm, (583.0, -0.2, 44.65), (583.0, 4.6, 44.65), 0.12, segs=10)
        gw.bm_cyl(bm, (583.0, -0.2, 46.15), (583.0, 4.6, 46.15), 0.12, segs=10)
        box(bm, 582.78, 583.22, 4.20, 7.85, 44.15, 46.65)
        # Mill Rd Hardware fascia cabinet (facing -z toward road & facing -x toward stopped driver!)
        box(bm, 577.0, 608.0, 3.65, 5.15, 69.74, 69.96)
        box(bm, 573.76, 573.98, 3.65, 5.05, 71.5, 79.5)

    sg_st = pc.bm_obj("plant_road_sign_cabinets", sign_structures, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(sg_st, pc.hexc("#2b2e30"))

    # Painted (non-emissive) sign faces from atlas
    def painted_sign_faces(bm):
        # Merrick Tool & Die (facing +z)
        sign_quad(bm, (314.0, 4.45, 40.13), (323.0, 4.45, 40.13),
                  (323.0, 5.75, 40.13), (314.0, 5.75, 40.13), uv_reg["merrick_fascia"])
        # Oakland Auto Parts main fascia (facing +z) & east corner sign (facing +x)
        sign_quad(bm, (521.0, 3.60, 37.77), (545.0, 3.60, 37.77),
                  (545.0, 5.15, 37.77), (521.0, 5.15, 37.77), uv_reg["oakland_fascia"])
        sign_quad(bm, (547.32, 3.60, 35.8), (547.32, 3.60, 29.0),
                  (547.32, 4.95, 29.0), (547.32, 4.95, 35.8), uv_reg["oakland_fascia"])
        # Oakland Service Bays plaque (facing +z)
        sign_quad(bm, (512.0, 3.55, 37.66), (518.0, 3.55, 37.66),
                  (518.0, 4.35, 37.66), (512.0, 4.35, 37.66), uv_reg["service_bay"])
        # Macomb Service station fascia (facing -x & facing +z)
        sign_quad(bm, (590.83, 3.55, 25.0), (590.83, 3.55, 35.2),
                  (590.83, 4.55, 35.2), (590.83, 4.55, 25.0), uv_reg["macomb_fascia"])
        sign_quad(bm, (593.0, 3.50, 36.19), (611.5, 3.50, 36.19),
                  (611.5, 4.55, 36.19), (593.0, 4.55, 36.19), uv_reg["macomb_fascia"])
        # Macomb Service canopy valance on BOTH west (-x) and south (+z) faces!
        sign_quad(bm, (568.48, 4.74, 31.5), (568.48, 4.74, 43.5),
                  (568.48, 5.40, 43.5), (568.48, 5.40, 31.5), uv_reg["canopy_valance"])
        sign_quad(bm, (568.5, 4.74, 43.52), (586.5, 4.74, 43.52),
                  (586.5, 5.40, 43.52), (568.5, 5.40, 43.52), uv_reg["canopy_valance"])
        # Fuel pump front panels (facing -x & +z)
        for cz_ in (35.2, 39.8):
            for cx_ in (574.0, 581.0):
                sign_quad(bm, (cx_ - 0.36, 0.35, cz_ + 0.29), (cx_ + 0.36, 0.35, cz_ + 0.29),
                          (cx_ + 0.36, 1.78, cz_ + 0.29), (cx_ - 0.36, 1.78, cz_ + 0.29), uv_reg["pump_face"])
        # Mill Rd Hardware fascia (facing -z toward road AND -x directly toward stopped driver!)
        sign_quad(bm, (608.0, 3.65, 69.72), (577.0, 3.65, 69.72),
                  (577.0, 5.15, 69.72), (608.0, 5.15, 69.72), uv_reg["hardware_fascia"])
        sign_quad(bm, (573.74, 3.65, 71.5), (573.74, 3.65, 79.5),
                  (573.74, 5.05, 79.5), (573.74, 5.05, 71.5), uv_reg["hardware_fascia"])

    pc.bm_obj("plant_road_business_signs", painted_sign_faces, [m["signs"]], parent=root, smooth_angle=None)

    # Gently backlit signs: Macomb Service gas price pylon (UNLEADED 1.19 / PLUS 1.29 / DIESEL 1.24) + OPEN window signs
    def lit_sign_faces(bm):
        # Price pylon facing -x (directly toward approaching/stopped driver, completely clear of A-pillar!) & +x back side
        sign_quad(bm, (582.76, 4.24, 44.20), (582.76, 4.24, 46.60),
                  (582.76, 7.80, 46.60), (582.76, 7.80, 44.20), uv_reg["pylon_sign"])
        sign_quad(bm, (583.24, 4.24, 46.60), (583.24, 4.24, 44.20),
                  (583.24, 7.80, 44.20), (583.24, 7.80, 46.60), uv_reg["pylon_sign"])
        # Storefront OPEN neon signs in Oakland Auto Parts & Mill Rd Hardware windows
        sign_quad(bm, (535.2, 2.05, 37.54), (536.6, 2.05, 37.54),
                  (536.6, 2.65, 37.54), (535.2, 2.65, 37.54), uv_reg["open_neon"])
        sign_quad(bm, (588.6, 2.05, 69.94), (587.2, 2.05, 69.94),
                  (587.2, 2.65, 69.94), (588.6, 2.65, 69.94), uv_reg["open_neon"])

    pc.bm_obj("plant_road_lit_signs", lit_sign_faces, [m["signs_lit"]], parent=root, smooth_angle=None)


# ---------------------------------------------------------------------------
# Parked 1990s Michigan vehicles (spawned from plant_cars.glb via plant_road.json)
# ---------------------------------------------------------------------------
ROAD_CARS = [
    # Merrick Tool & Die lot (north side)
    ("shop_1", "pickup", "#6d1f1a", (305.0, 45.2), 2.0),
    ("shop_2", "pickup", "#d8d6cf", (312.0, 45.5), -3.0),
    ("shop_3", "midsize90", "#3a4a5c", (326.0, 45.0), 1.0),
    ("shop_4", "workvan", "#e8e6df", (343.5, 45.5), 88.0),
    # Residential house driveways (north & south sides)
    ("house_n1", "midsize90", "#44515e", (371.6, 42.2), 180.0),
    ("house_n2", "pickup", "#7c2d25", (420.4, 41.8), 178.0),
    ("house_n3", "compact", "#c6c1b4", (452.4, 42.2), 182.0),
    ("house_n4", "suv_small", "#2e463a", (467.6, 42.0), 179.0),
    ("house_s1", "pickup", "#364654", (321.6, 67.5), 2.0),
    ("house_s2", "fullsize", "#6b5d4e", (372.4, 67.8), -2.0),
    ("house_s3", "compact", "#8a2e2a", (389.6, 67.4), 1.0),
    ("house_drive", "minivan", "#7c2c2f", (440.4, 67.6), 0.0),
    ("house_s5", "midsize90", "#c8c5bc", (474.4, 67.8), -1.0),
    ("house_sw", "compact", "#48594e", (532.4, 68.5), 3.0),
    # Oakland Auto Parts customer parking (NW corner)
    ("oakland_1", "fullsize", "#2b3d54", (524.0, 41.6), 181.0),
    ("oakland_2", "pickup", "#8d2b22", (534.0, 41.6), 178.0),
    ("oakland_3", "compact", "#d2cfc5", (542.0, 41.8), 183.0),
    # Macomb Service gas station (NE corner)
    ("station_pump", "suv_small", "#56606b", (577.5, 37.5), 90.0),
    ("station_store", "compact", "#8b8f93", (594.5, 40.5), 178.0),
    # Mill Rd Hardware customer parking (SE corner)
    ("hardware_1", "midsize90", "#3a4c3e", (582.0, 65.2), 2.0),
    ("hardware_2", "pickup", "#b5a992", (594.0, 65.2), -2.0),
    # Waiting at the red light across the crossroad, westbound (clear of moving oncoming lane!)
    ("oncoming", "suv_boxy", "#2f3d34", (CROSS_X + CW + 5.2, LANE_W), 90.0),
]


# ---------------------------------------------------------------------------
# Matte autumn Michigan trees & brush (zero specular sheen, zero building clips)
# ---------------------------------------------------------------------------
def build_trees(m, root):
    """Matte October Michigan tree lines and neighborhood yard trees; single-sided opposing quads with upward-biased
    hemispherical crown normals eliminate vertical half-lit/half-black seams where crossed cards meet."""
    mat = pl.set_matte_foliage(
        gw.pbr_material("pl_trees_cutout", color=gw.np_image("pl_trees_color", pl.tree_atlas_image()),
                        roughness=0.97, metallic=0.0, alpha=True, vertex_color=True, double_sided=False, ior=1.0),
        roughness=0.97, specular_ior_level=0.0,
    )
    for node in mat.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            if "Specular IOR Level" in node.inputs:
                node.inputs["Specular IOR Level"].default_value = 0.0
            if "Specular Tint" in node.inputs:
                node.inputs["Specular Tint"].default_value = (0.0, 0.0, 0.0, 1.0)

    weights = np.array([3.2, 3.2, 3.0, 3.0, 2.0, 1.2, 1.4, 0.0])
    weights = weights / weights.sum()

    # Strict exclusion boxes for buildings, lots, sidewalks, driveways, intersection, and signs
    holes = [
        (210.0, 290.0, 20.0, 50.0),              # industrial annex
        (238.0, 256.0, 62.0, 77.0),              # county pump house
        (294.0, 358.0, 18.0, 50.0),              # Merrick Tool & Die
        (364.0, 496.0, 24.0, 49.0),              # north house row & front lawns
        (314.0, 488.0, 58.0, 84.0),              # south house row & front lawns
        (502.0, 555.0, 18.0, 50.0),              # Oakland Auto Parts (NW)
        (504.0, 555.0, 58.0, 88.0),              # SW corner bungalow & yard
        (564.0, 624.0, 16.0, 50.0),              # Macomb Service (NE)
        (564.0, 624.0, 58.0, 86.0),              # Mill Rd Hardware (SE)
        (626.0, 654.0, 24.0, 49.0),              # far east north house
        (626.0, 654.0, 58.0, 84.0),              # far east south house
        (CROSS_X - 10.0, CROSS_X + 10.0, -160.0, 260.0),  # crossroad corridor
    ]
    V, T, UV, Cc, Nrm = [], [], [], [], []
    trunks = []

    def card(x, z, h, w, k, tint):
        u0, v0 = (k % 4) / 4.0, 1.0 - (k // 4 + 1) / 2.0
        yaw = RNG.uniform(0, math.pi)
        for a in (yaw, yaw + math.pi / 3, yaw + 2 * math.pi / 3):
            dx, dz = math.cos(a) * w / 2, math.sin(a) * w / 2
            rx, ry = math.cos(a) * 0.20, -math.sin(a) * 0.20
            nl = tuple(Vector((-rx, -ry, 0.95)).normalized())
            nr = tuple(Vector((rx, ry, 0.95)).normalized())
            ntl = tuple(Vector((-rx * 0.55, -ry * 0.55, 0.98)).normalized())
            ntr = tuple(Vector((rx * 0.55, ry * 0.55, 0.98)).normalized())
            qpts = (
                (x - dx, -0.2, z - dz, 0, 0, nl),
                (x + dx, -0.2, z + dz, 1, 0, nr),
                (x + dx, h, z + dz, 1, 1, ntr),
                (x - dx, h, z - dz, 0, 1, ntl),
            )
            bf = len(V)
            for (px, py, pz, uu, vv, n_v) in qpts:
                V.append((px, py, pz))
                UV.append((u0 + uu * 0.25, v0 + vv * 0.5))
                Cc.append((tint, tint, tint))
                Nrm.append(n_v)
            T.extend([(bf, bf + 1, bf + 2), (bf, bf + 2, bf + 3)])
            bb = len(V)
            for (px, py, pz, uu, vv, n_v) in qpts:
                V.append((px, py, pz))
                UV.append((u0 + uu * 0.25, v0 + vv * 0.5))
                Cc.append((tint, tint, tint))
                Nrm.append(n_v)
            T.extend([(bb, bb + 3, bb + 2), (bb, bb + 2, bb + 1)])

    # Background woodland & treeline behind houses and commercial lots on both sides
    for (za, zb, xs) in ((RZ1 + 9.0, RZ1 + 36.0, X0), (RZ0 - 42.0, RZ0 - 9.0, 56.0)):
        x = xs + RNG.uniform(0, 3)
        while x < X1 + 30.0:
            z = RNG.uniform(za, zb)
            if not any(h[0] < x < h[1] and h[2] < z < h[3] for h in holes):
                k = int(RNG.choice(len(pl.TREE_KINDS), p=weights))
                h = RNG.uniform(10.0, 18.0)
                card(x, z, h, h * (0.55 if pl.TREE_KINDS[k] == "spruce" else RNG.uniform(0.85, 1.05)),
                     k, RNG.uniform(0.76, 1.02))
                trunks.append((x, z, h * RNG.uniform(0.28, 0.38), RNG.uniform(0.14, 0.24)))
            x += RNG.uniform(2.8, 5.2)

    # Intentional mature autumn yard trees nestled cleanly between houses & behind corner shops!
    yard_trees = [
        # Between north houses & back yards
        (363.0, 42.0, 11.5, 1), (396.0, 41.5, 12.2, 2), (428.0, 42.0, 11.0, 0),
        (460.0, 41.5, 12.6, 3), (496.5, 42.2, 11.8, 1),
        # North backyards behind roofs (frame roofline against sky)
        (380.0, 21.0, 15.0, 2), (414.0, 20.5, 14.5, 0), (448.0, 21.5, 15.5, 1),
        (480.0, 21.0, 14.8, 3), (525.0, 18.0, 15.0, 2), (602.0, 15.5, 15.2, 1),
        # Between south houses & front/side yards (kept clear of driveways and curb sightlines)
        (312.0, 66.5, 11.8, 0), (347.5, 67.5, 12.4, 2), (381.0, 67.0, 11.2, 1),
        (415.0, 67.5, 12.8, 3), (450.0, 67.0, 11.6, 0), (496.0, 79.5, 12.5, 2),
        (544.5, 67.0, 10.6, 1),  # SW corner maple inside cedar fence
        # South backyards behind roofs & behind Mill Rd Hardware + far east horizon trees
        (332.0, 88.0, 15.2, 1), (366.0, 89.0, 14.6, 3), (402.0, 88.5, 15.6, 2),
        (438.0, 88.0, 14.8, 0), (474.0, 89.0, 15.4, 1), (524.0, 91.0, 15.0, 2),
        (586.0, 89.0, 15.5, 3), (618.0, 74.0, 13.5, 1),
        (624.0, 41.0, 13.5, 2), (656.0, 42.0, 14.5, 1), (654.0, 68.0, 14.2, 0),
        (666.0, 46.0, 16.0, 3), (668.0, 62.0, 15.8, 2),
        # Trees along north crossroad behind gas station (fills far-left horizon cleanly)
        (568.0, 14.0, 15.0, 1), (588.0, 12.0, 15.8, 2), (546.0, 14.0, 14.8, 0),
    ]
    for (tx, tz, th, kind) in yard_trees:
        card(tx, tz, th, th * RNG.uniform(0.92, 1.12), kind, RNG.uniform(0.72, 0.92))
        trunks.append((tx, tz, th * 0.34, RNG.uniform(0.16, 0.24)))

    # Low autumn brush ONLY in the rural industrial stretches (x < 306 and x > 654), never inside suburban yards/sidewalks!
    kb = pl.TREE_KINDS.index("brush")
    for z0 in (RZ1 + 6.2, RZ0 - 6.2):
        x = 56.0
        while x < X1 + 30.0:
            z = z0 + RNG.uniform(-0.8, 0.8)
            if (x < 306.0 or x > 654.0) and not any(h[0] < x < h[1] and h[2] < z < h[3] for h in holes):
                hh = RNG.uniform(2.3, 4.1)
                card(x, z, hh, hh * RNG.uniform(1.4, 1.9), kb, RNG.uniform(0.70, 0.92))
            x += RNG.uniform(2.2, 4.2)

    Va = np.array(V, dtype=np.float32)
    me = gw.mesh_from_arrays("plant_road_trees", np.stack([Va[:, 0], -Va[:, 2], Va[:, 1]], 1),
                             np.array(T, dtype=np.int32), uvs=np.array(UV, dtype=np.float32),
                             colors=np.array(Cc, dtype=np.float32), smooth=True)
    me.normals_split_custom_set_from_vertices(Nrm)
    me.materials.append(mat)
    gw.link(bpy.data.objects.new("plant_road_trees", me), root)

    def bark(bm):
        for (x, z, h, r) in trunks:
            gw.bm_cyl(bm, (x, -0.3, z), (x, h, z), r, segs=7, radius2=r * 0.55)

    tk = pc.bm_obj("plant_road_trunks", bark, [m["paint"]], parent=root, smooth_angle=50)
    pc.tint(tk, pc.hexc("#3b3128"), grime=lambda q: 0.8 + 0.2 * np.sin(q[:, 0] * 1.7 + q[:, 2] * 2.3))


def build_road_car_shadows(root):
    """Dead-matte dark contact shadow decals beneath every parked residential driveway and lot car so tires & chassis
    read solidly grounded against bright concrete driveways with zero grazing-angle specular Fresnel glow."""
    sz = 256
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    u, v = (xx + 0.5) / sz * 2.0 - 1.0, (yy + 0.5) / sz * 2.0 - 1.0
    # Full chassis footprint AO (reaching cleanly under front/rear overhangs) + deeper tire contact patches.
    # Convert perceptual sRGB darkening into linear HDR alpha (1 - (1 - s)^2.2) so shadows stay rich on concrete.
    d = (np.abs(u / 0.88) ** 4 + np.abs(v / 0.78) ** 4) ** 0.25
    s = 0.78 * np.clip((1.24 - d) / 0.44, 0.0, 1.0) ** 1.30
    for (wu, wv) in ((-0.58, -0.62), (-0.58, 0.62), (0.58, -0.62), (0.58, 0.62)):
        s = np.maximum(s, 0.90 * np.exp(-(((u - wu) / 0.14) ** 2 + ((v - wv) / 0.24) ** 2)))
    a = 1.0 - np.power(1.0 - np.clip(s, 0.0, 0.92), 2.2)
    rgba = np.zeros((sz, sz, 4), dtype=np.float32)
    rgba[..., 3] = np.clip(a, 0.0, 0.985)
    img = gw.np_image("pr_car_shadow_color", rgba[::-1].copy())
    decal = gw.pbr_material("pr_car_shadow", color=img, roughness=1.0, metallic=0.0, alpha=True, ior=1.0)
    for node in decal.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            if "Specular IOR Level" in node.inputs:
                node.inputs["Specular IOR Level"].default_value = 0.0
            if "Specular Tint" in node.inputs:
                node.inputs["Specular Tint"].default_value = (0.0, 0.0, 0.0, 1.0)
    V, T, UV = [], [], []
    for (name, cls, _paint, (x, z), yaw) in ROAD_CARS:
        L, W = pl.CAR_CLASSES.get(cls, (4.85, 1.78))[:2]
        a_rad = math.radians(yaw)
        ca, sa = math.cos(a_rad), math.sin(a_rad)
        hl, hw = L * 0.5 + 0.24, W * 0.5 + 0.22
        # Residential driveways sit at y = 0.015; place shadow safely at y = 0.028 (clear of Draco quantization & concrete).
        y = 0.028 if name.startswith("house_") else 0.008
        b = len(V)
        for (px, pz, uu, vv) in ((-hw, -hl, 0.0, 0.0), (-hw, hl, 1.0, 0.0), (hw, hl, 1.0, 1.0), (hw, -hl, 0.0, 1.0)):
            V.append((x + px * ca + pz * sa, y, z - px * sa + pz * ca))
            UV.append((uu, vv))
        T += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
    Va = np.array(V, dtype=np.float32)
    me = gw.mesh_from_arrays("plant_road_car_shadows", np.stack([Va[:, 0], -Va[:, 2], Va[:, 1]], 1),
                             np.array(T, dtype=np.int32), uvs=np.array(UV, dtype=np.float32), smooth=False)
    me.materials.append(decal)
    gw.link(bpy.data.objects.new("plant_road_car_shadows", me), root)


def build_path(root):
    """The car's route from the end of plant_lot_exit_path (x 70, eastbound lane) to the stop line: car-root points,
    the last one with the front bumper on the line."""
    xs = list(np.arange(70.0, STOP_X - 2.4, 40.0)) + [STOP_X - 2.4]
    for k, x in enumerate(xs):
        pc.marker(f"plant_road_path_{k}", (float(x), 0.0, LANE_E), -90.0, parent=root)
    pc.marker("plant_road_path", (float(xs[-1]), 0.0, LANE_E), -90.0, parent=root, extras={"points": len(xs)})
    return xs


REQUIRED_NODES = [
    "plant_road_signal", "plant_road_signal_red", "plant_road_signal_yellow", "plant_road_signal_green",
    "plant_road_stop_line", "plant_road_path", "plant_road_path_0",
]


def main():
    gw.reset_scene()
    m = pl.build_materials()
    for k, col in (("red", (1.0, 0.1, 0.06)), ("yellow", (1.0, 0.62, 0.05)), ("green", (0.15, 1.0, 0.55))):
        m["signal_" + k] = gw.pbr_material("pr_signal_" + k, base=tuple(c * 0.35 for c in col),
                                           roughness=0.25, emission=col, emission_strength=12.0)

    sign_arr, uv_reg = build_sign_atlas(1024)
    sign_img = gw.np_image("pr_signs_atlas", sign_arr, "sRGB")
    m["signs"] = gw.pbr_material("pr_signs", color=sign_img, roughness=0.45, metallic=0.04)
    m["signs_lit"] = pl.glow_material("pr_signs_lit", sign_img, (1.0, 0.96, 0.90), 0.62)
    m["shingle"] = build_shingle_material(512)
    m["autumn_leaves"] = build_autumn_leaf_material(512)

    root = gw.empty("plant_road")
    build_ground(m, root)
    build_signal(m, uv_reg, root)
    build_roadside(m, uv_reg, root)
    build_buildings(m, uv_reg, root)
    build_trees(m, root)
    build_road_car_shadows(root)
    xs = build_path(root)

    missing = [n for n in REQUIRED_NODES if n not in bpy.data.objects]
    assert not missing, f"missing nodes: {missing}"
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
    print(f"[road] total triangles {tris}, path points {len(xs)}, parked cars {len(ROAD_CARS)}")
    if os.environ.get("EPIPHANY_NO_EXPORT") != "1":
        data = {
            "glb": "assets/plant_road.glb",
            "units": "meters_gltf_yup",
            "frame": "plant (same as plant_lot.glb): +x east, +z south; loaded with the morning lot",
            "requiredNodes": REQUIRED_NODES,
            "road": {"x": [X0, X1], "z": [RZ0, RZ1], "eastboundLaneZ": LANE_E, "crossRoadX": CROSS_X, "stopLineX": STOP_X},
            "path": [[round(float(x), 3), LANE_E] for x in xs],
            "parkedCars": [{"name": "plant_road_car_" + n, "class": c, "paint": p,
                            "pos": [x, 0.015 if n.startswith("house_") else 0.0, z], "yawDeg": y, "sets": ["morning"]}
                           for (n, c, p, (x, z), y) in ROAD_CARS],
        }
        with open(OUT_JSON, "w") as f:
            json.dump(data, f, indent=1)
            f.write("\n")
        gw.export_glb(OUT_GLB)


if __name__ == "__main__":
    main()
