#!/usr/bin/env python3
"""
Epiphany Act 1 sedan builder (Blender 5.2): the Meridian Alder, a late-1990s compact family sedan.

Run:   blender --background --python tools/blender/garage_car.py
Writes assets/garage_car.glb and assets/garage_car.json (node contract).
Env:   EPIPHANY_PREVIEW=/path/prefix renders previews; EPIPHANY_VIEWS=a,b limits them; EPIPHANY_NO_EXPORT=1 skips
       export; EPIPHANY_CAR_SUBD sets the body's subdivision level (3 for export).

The body skin comes from car_body.py, the engine bay from car_engine.py and the cabin from car_interior.py,
all against the numbers in car_frame.py. Every brand on the car is invented (Meridian, Alder).
"""

import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_body  # noqa: E402
import car_engine  # noqa: E402
import car_frame as cf  # noqa: E402
import car_interior  # noqa: E402
import car_paint  # noqa: E402
import gw_common as gw  # noqa: E402

OUT_GLB = os.path.join(gw.REPO_ROOT, "assets", "garage_car.glb")
OUT_JSON = os.path.join(gw.REPO_ROOT, "assets", "garage_car.json")

# Where the car stands in the garage (root position, glTF). Nose toward the back wall, square to the room: 0.90 m
# of floor ahead of the nose, 0.90 m beside the driver's side (0.66 m at the mirror), 0.84 m behind it, and 0.56 m
# from the passenger front corner to the bench's vise end once garage_world.js moves the bench group.
CAR_POS = (-1.65, 0.0, -0.04)

ARCH_PANELS = {"fender_l", "fender_r", "bumper_f", "bumper_r", "body", "door_rl", "door_rr", "strip_f", "strip_r",
               "molding_rl", "molding_rr"}
GLASS = {"glass_windshield": (0.004, 0.004, True), "glass_rear": (0.004, 0.004, True),
         "glass_fl": (0.014, 0.006, False), "glass_fr": (0.014, 0.006, False),
         "glass_rl": (0.014, 0.006, False), "glass_rr": (0.014, 0.006, False)}
TRIM_PANELS = {"pillar_b_l", "pillar_b_r", "cowl", "grille_surround"}


def b2g(co):
    return (co.x, co.z, -co.y)


def V(p):
    return Vector(gw.g2b(*p))


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def _grain_normal(size, cells, seed, depth):
    return gw.np_image(f"_grain_{seed}", gw.height_to_normal(gw.fbm((size, size), cells, seed, 3, periodic=True) * depth, 1.0), "Non-Color")


def _load_car_font(condensed=True, bold=True):
    """Load the repo's TeX Gyre Heros font (Helvetica/license-plate style), falling back to Blender's built-in font."""
    fname = "texgyreheroscn-bold.otf" if (condensed and bold) else (
        "texgyreheros-bold.otf" if bold else "texgyreheros-regular.otf"
    )
    fpath = os.path.join(gw.REPO_ROOT, "tools", "label_art", "fonts", fname)
    if os.path.exists(fpath):
        return bpy.data.fonts.load(fpath, check_existing=True)
    return None


def _rasterize_text_mask(text, w, h, cx_px, cy_px, px_h, condensed=True, bold=True, tracking=1.0, ss=2):
    """Rasterize anti-aliased text centered at (cx_px, cy_px) in top-down (h, w) pixel coords via Blender font curves."""
    cu = bpy.data.curves.new("_car_txt_rast", type="FONT")
    cu.body = text
    font = _load_car_font(condensed=condensed, bold=bold)
    if font is not None:
        cu.font = font
    cu.size = 1.0
    cu.space_character = tracking
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.resolution_u = 4
    tmp = bpy.data.objects.new("_car_txt_rast_o", cu)
    bpy.context.scene.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(cu)
    me.calc_loop_triangles()
    nv, nt = len(me.vertices), len(me.loop_triangles)
    out = np.zeros((h, w), dtype=np.float32)
    if nv == 0 or nt == 0:
        bpy.data.meshes.remove(me)
        return out
    co = np.empty(nv * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    tris = np.empty(nt * 3, dtype=np.int32)
    me.loop_triangles.foreach_get("vertices", tris)
    tris = tris.reshape(-1, 3)
    bpy.data.meshes.remove(me)

    # Normalize vertical height to cap height ~0.72 Blender font units -> px_h pixels
    scale = (px_h / 0.72) * ss
    # Map Blender (x right, y up) to top-down supersampled pixels (x right, y down)
    mid_x = 0.5 * (co[:, 0].min() + co[:, 0].max())
    mid_y = 0.5 * (co[:, 1].min() + co[:, 1].max())
    xy = np.empty((nv, 2), dtype=np.float32)
    xy[:, 0] = (co[:, 0] - mid_x) * scale + cx_px * ss
    xy[:, 1] = -(co[:, 1] - mid_y) * scale + cy_px * ss

    H, W = h * ss, w * ss
    buf = np.zeros((H, W), dtype=np.uint8)
    for t in tris:
        x0, y0 = xy[t[0]]
        x1, y1 = xy[t[1]]
        x2, y2 = xy[t[2]]
        bx0 = max(0, int(math.floor(min(x0, x1, x2))))
        bx1 = min(W - 1, int(math.ceil(max(x0, x1, x2))))
        by0 = max(0, int(math.floor(min(y0, y1, y2))))
        by1 = min(H - 1, int(math.ceil(max(y0, y1, y2))))
        if bx1 < bx0 or by1 < by0:
            continue
        gx = np.arange(bx0, bx1 + 1, dtype=np.float32)[None, :] + 0.5
        gy = np.arange(by0, by1 + 1, dtype=np.float32)[:, None] + 0.5
        e0 = (gx - x0) * (y1 - y0) - (gy - y0) * (x1 - x0)
        e1 = (gx - x1) * (y2 - y1) - (gy - y1) * (x2 - x1)
        e2 = (gx - x2) * (y0 - y2) - (gy - y2) * (x0 - x2)
        inside = ((e0 >= 0) & (e1 >= 0) & (e2 >= 0)) | ((e0 <= 0) & (e1 <= 0) & (e2 <= 0))
        buf[by0:by1 + 1, bx0:bx1 + 1] |= inside
    return buf.reshape(h, ss, w, ss).mean(axis=(1, 3)).astype(np.float32)


def _blur2d(arr, passes=2):
    out = arr.astype(np.float32, copy=True)
    for _ in range(passes):
        p = np.pad(out, 1, mode="edge")
        out = (p[:-2, :-2] + 2 * p[:-2, 1:-1] + p[:-2, 2:]
               + 2 * p[1:-1, :-2] + 4 * p[1:-1, 1:-1] + 2 * p[1:-1, 2:]
               + p[2:, :-2] + 2 * p[2:, 1:-1] + p[2:, 2:]) * (1.0 / 16.0)
    return out


def _tread_maps(size=512):
    """Tire tread + sculpted radial sidewall ribs & embossed lettering (u around, v: 0..0.25 in-sidewall, 0.25..0.75 tread, 0.75..1 out-sidewall)."""
    h_px, w_px = size, size * 2
    v = np.linspace(0, 1, h_px, endpoint=False, dtype=np.float32)[:, None]
    u = np.linspace(0, 1, w_px, endpoint=False, dtype=np.float32)[None, :]

    # Tread crown region (v in [0.25, 0.75])
    in_tread = (v >= 0.25) & (v <= 0.75)
    vt = (v - 0.5) / 0.25  # -1..1 across tread
    blocks = (np.sin(u * 2 * math.pi * 68 + 2.4 * np.abs(vt)) > -0.58).astype(np.float32)
    sipes = 1.0 - 0.55 * (np.abs(np.sin(u * 2 * math.pi * 204 + 3.5 * vt)) < 0.085)
    # Four circumferential rain channels in the normal/AO map reinforcing the 3D grooves
    grooves = np.ones_like(v)
    for gc in (-0.62, -0.21, 0.21, 0.62):
        grooves *= (1.0 - 0.75 * np.exp(-((vt - gc) / 0.055) ** 2))
    tread_h = (0.35 + 0.65 * blocks * sipes) * grooves

    # Sidewall region (v < 0.25 or v > 0.75): r_norm = 0 at rim bead, 1 at tread shoulder
    r_sw = np.where(v > 0.5, (1.0 - v) / 0.25, v / 0.25)
    # Shoulder lug buttresses near the outer edge (r_sw in 0.76..1.0)
    sh_mask = np.clip((r_sw - 0.74) / 0.08, 0.0, 1.0)
    sh_lugs = (np.sin(u * 2 * math.pi * 68) > -0.15).astype(np.float32) * sh_mask
    # Concentric styling rings & rim-guard molding rib
    rings = (0.55 * np.exp(-((r_sw - 0.68) / 0.016) ** 2)
             + 0.45 * np.exp(-((r_sw - 0.24) / 0.014) ** 2)
             + 0.30 * np.exp(-((r_sw - 0.10) / 0.018) ** 2))
    # Subtle micro-ribbed serration band along mid sidewall (classic 1990s all-season radial look)
    serr_band = np.exp(-((r_sw - 0.46) / 0.14) ** 2)
    serr = 0.16 * serr_band * (0.5 + 0.5 * np.sin(u * 2 * math.pi * 360))

    # Embossed radial sidewall text on the outboard sidewall (two opposite arcs around u)
    sw_txt = np.zeros((h_px, w_px), dtype=np.float32)
    txt_band_y = int(round(0.115 * h_px))  # in top-down coords, row 0.115*h -> flipped to v=0.885 (mid outboard sidewall)
    txt_h_px = max(14, int(round(0.036 * h_px)))
    for cx_frac, label in ((0.25, "MERIDIAN  ALL-SEASON  RADIAL"), (0.75, "P195/65R15   89S   M+S")):
        sw_txt = np.maximum(sw_txt, _rasterize_text_mask(label, w_px, h_px, cx_frac * w_px, txt_band_y, txt_h_px,
                                                         condensed=True, bold=True, tracking=1.18, ss=2))
    # Flip top-down mask to Blender bottom-up rows
    sw_txt = sw_txt[::-1]
    sidewall_h = 0.48 + 0.34 * sh_lugs + 0.22 * rings + serr + 0.36 * sw_txt

    h = np.where(in_tread, tread_h, sidewall_h).astype(np.float32)
    micro = gw.fbm((h_px, w_px), 48, 7, 3, periodic=True)
    h = h * (0.93 + 0.07 * micro)
    nrm = gw.height_to_normal(h * 0.0014, 1.0)

    # Dark vulcanized rubber with subtle road-dust film inside tread grooves & shoulder
    dust = np.where(in_tread, (1.0 - tread_h) * 0.55, 0.12 * np.clip((r_sw - 0.55) / 0.45, 0.0, 1.0))
    dust += 0.08 * gw.fbm((h_px, w_px), 18, 29, 3, periodic=True)
    rubber_base = np.array([0.026, 0.026, 0.028], dtype=np.float32)
    road_dust = np.array([0.078, 0.073, 0.066], dtype=np.float32)
    col = rubber_base * (0.90 + 0.18 * h[:, :, None]) + road_dust * np.clip(dust, 0.0, 0.45)[:, :, None]
    col += 0.008 * sw_txt[:, :, None]  # faint catch on raised vulcanized lettering

    # ORM: R=AO, G=Roughness (0.84 matte vulcanized rubber), B=Metallic (0)
    orm = np.zeros((h_px // 2, w_px // 2, 3), dtype=np.float32)
    h_ds = h[::2, ::2]
    orm[:, :, 0] = np.clip(0.55 + 0.45 * h_ds, 0.35, 1.0)
    orm[:, :, 1] = np.clip(0.84 + 0.07 * (1.0 - h_ds) - 0.05 * sw_txt[::2, ::2], 0.72, 0.94)
    orm[:, :, 2] = 0.0
    return (gw.np_image("gw_car_tire_color", col),
            gw.np_image("gw_car_tire_normal", nrm, "Non-Color"),
            gw.np_image("gw_car_tire_orm", orm, "Non-Color"))


def _alloy_maps(size=256):
    """Brushed-aluminum OEM alloy wheel maps: fine directional machining streaks + subtle brake-dust speckle."""
    n_lo = gw.fbm((size, size), 10, 61, 3, periodic=True)
    # Fine horizontal brushed lathe grain
    grain = gw.fbm((size, size // 4), 40, 67, 3, periodic=True)
    grain = np.repeat(grain, 4, axis=1)
    micro = gw.fbm((size, size), 64, 71, 2, periodic=True)
    h = 0.65 * grain + 0.25 * micro + 0.10 * n_lo
    nrm = gw.height_to_normal(h * 0.00032, 1.0)
    # Subtle brake-dust grime variation
    dust = np.clip((n_lo - 0.42) * 1.4, 0.0, 1.0)
    col = np.empty((size, size, 3), dtype=np.float32)
    col[:, :, 0] = 0.75 - 0.14 * dust + 0.03 * (grain - 0.5)
    col[:, :, 1] = 0.76 - 0.15 * dust + 0.03 * (grain - 0.5)
    col[:, :, 2] = 0.78 - 0.16 * dust + 0.03 * (grain - 0.5)
    orm = np.zeros((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = np.clip(0.85 + 0.15 * n_lo, 0.7, 1.0)
    orm[:, :, 1] = np.clip(0.24 + 0.14 * dust + 0.04 * (micro - 0.5), 0.18, 0.44)
    orm[:, :, 2] = np.clip(0.84 - 0.16 * dust, 0.62, 0.90)
    return (gw.np_image("gw_car_alloy_color", col),
            gw.np_image("gw_car_alloy_normal", nrm, "Non-Color"),
            gw.np_image("gw_car_alloy_orm", orm, "Non-Color"))


def _rotor_maps(size=256):
    """Machined cast-iron brake rotor disc maps: concentric pad-wear grooves and faint heat/rust edge patina."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = (xx + 0.5) / size * 2.0 - 1.0
    v = (yy + 0.5) / size * 2.0 - 1.0
    r = np.hypot(u, v)
    ang = np.arctan2(v, u)
    # Concentric score rings from brake pad friction
    rings = (0.50 * np.sin(r * 190.0) + 0.30 * np.sin(r * 410.0 + 1.1) + 0.20 * np.sin(r * 78.0))
    blotch = gw.fbm((size, size), 12, 83, 3, periodic=True)
    # Rust lip at very outer edge (r > 0.91) and inner swept boundary (r < 0.55)
    rust_edge = np.clip((r - 0.89) / 0.09, 0.0, 1.0) + np.clip((0.56 - r) / 0.08, 0.0, 1.0)
    rust_edge = np.clip(rust_edge * (0.65 + 0.5 * blotch), 0.0, 1.0)
    h = 0.5 + 0.25 * rings + 0.12 * blotch + 0.10 * np.sin(ang * 2.0) * 0.05
    nrm = gw.height_to_normal(h * 0.00055, 1.0)
    steel = np.array([0.46, 0.45, 0.44], dtype=np.float32) * (0.86 + 0.18 * (0.5 + 0.5 * rings) + 0.08 * (blotch - 0.5))[:, :, None]
    rust = np.array([0.22, 0.11, 0.065], dtype=np.float32) * (0.85 + 0.3 * blotch)[:, :, None]
    col = steel * (1.0 - rust_edge[:, :, None]) + rust * rust_edge[:, :, None]
    orm = np.zeros((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = 1.0 - 0.18 * rust_edge
    orm[:, :, 1] = np.clip(0.32 + 0.10 * (0.5 - 0.5 * rings) + 0.46 * rust_edge, 0.24, 0.86)
    orm[:, :, 2] = np.clip(0.86 - 0.52 * rust_edge, 0.30, 0.90)
    return (gw.np_image("gw_car_rotor_color", col),
            gw.np_image("gw_car_rotor_normal", nrm, "Non-Color"),
            gw.np_image("gw_car_rotor_orm", orm, "Non-Color"))


def _coolant_weep_normal(size=256):
    """Chalky crystalline dried ethylene-glycol mineral weep crust normal map."""
    coarse = gw.fbm((size, size), 18, 521, 4, periodic=True)
    fine = gw.fbm((size, size), 64, 523, 3, periodic=True)
    h = 0.55 * coarse + 0.45 * fine
    return gw.np_image("gw_eng_coolant_weep_nrm", gw.height_to_normal(h * 0.0028, 1.0), "Non-Color")


def _hood_insulation_maps(size=512):
    """Matted charcoal woven/pressed under-hood fiberglass insulation pad maps (color, fibrous normal, matte ORM)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / size
    v = yy / size
    coarse = gw.fbm((size, size), 14, 401, 4, periodic=True)
    mid = gw.fbm((size, size), 48, 409, 3, periodic=True)
    fine = gw.fbm((size, size), 140, 419, 2, periodic=True)
    # Pressed directional glass-fiber mat + subtle molded acoustic dimple grid
    strand_a = np.sin((u * 95.0 + v * 42.0 + coarse * 5.0) * math.pi) * 0.5 + 0.5
    strand_b = np.sin((u * 38.0 - v * 88.0 + mid * 4.5) * math.pi) * 0.5 + 0.5
    fiber = 0.42 * strand_a + 0.36 * strand_b + 0.22 * fine
    dimple = (np.sin(u * 26.0 * math.pi) * np.sin(v * 26.0 * math.pi)) ** 2
    h = 0.45 * fiber + 0.30 * coarse + 0.15 * mid - 0.12 * dimple
    nrm = gw.height_to_normal(h * 0.0022, 1.0)
    # Rich dark charcoal fiber tonal variation (multiplied by pad vertex colors for heat/oil/dust mottling)
    val = np.clip(0.46 + 0.24 * (fiber - 0.5) + 0.16 * (coarse - 0.5) - 0.08 * dimple, 0.24, 0.72)
    col = np.stack([val * 1.00, val * 0.99, val * 0.98], axis=-1)
    orm = np.zeros((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = np.clip(0.56 + 0.34 * h, 0.45, 0.94)  # deep fiber crevice AO
    orm[:, :, 1] = np.clip(0.95 + 0.04 * (1.0 - fiber), 0.94, 0.99)  # dead-matte pressed fiberglass
    orm[:, :, 2] = 0.0
    return (gw.np_image("gw_car_hood_insul_color", col),
            gw.np_image("gw_car_hood_insul_normal", nrm, "Non-Color"),
            gw.np_image("gw_car_hood_insul_orm", orm, "Non-Color"))


def _tail_prism_maps(name, base_rgb, alpha_val, horiz_ribs=16, vert_ribs=24, size=256):
    """Fluted 1990s SAE automotive Fresnel prism tail-lamp lens maps (RGBA translucent color, normal, glossy ORM)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = xx / size
    v = yy / size
    # Horizontal optical flutes + subtle vertical Fresnel pillowing inside each flute
    h_rib = np.abs(np.sin(v * horiz_ribs * math.pi))
    v_pill = 0.5 + 0.5 * np.cos(u * vert_ribs * 2.0 * math.pi)
    groove = np.clip((1.0 - h_rib) ** 2.4, 0.0, 1.0)
    h = 0.68 * h_rib + 0.22 * v_pill * h_rib
    nrm = gw.height_to_normal(h * 0.0020, 1.0)
    # Deepen ruby/amber color inside flute grooves and lift prism crests slightly for jewel-like depth
    br = np.asarray(base_rgb, dtype=np.float32)
    shade = (0.58 + 0.52 * h_rib + 0.12 * v_pill - 0.28 * groove)[..., None]
    rgb = np.clip(br * shade, 0.0, 1.0)
    # Slightly more opaque in flute grooves, clearer in prism centers so recessed chrome bowls shine through
    alp = np.clip(alpha_val + 0.14 * groove - 0.04 * v_pill, 0.28, 0.78)[..., None]
    rgba = np.concatenate([rgb, alp], axis=-1)
    orm = np.zeros((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = np.clip(0.76 + 0.24 * h_rib, 0.68, 1.0)
    orm[:, :, 1] = np.clip(0.07 + 0.09 * groove, 0.06, 0.18)
    orm[:, :, 2] = 0.04
    return (gw.np_image(name + "_color", rgba),
            gw.np_image(name + "_normal", nrm, "Non-Color"),
            gw.np_image(name + "_orm", orm, "Non-Color"))


def _mi_plate_maps(w=512, h=256):
    """Embossed 1997 Michigan 'Great Lakes' blue-and-white license plate: albedo, stamped normal, and ORM."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Classic 1983-2007 Michigan deep royal-navy reflective enamel blue
    blue_base = np.array([0.058, 0.165, 0.405], dtype=np.float32)
    white_paint = np.array([0.90, 0.905, 0.89], dtype=np.float32)
    tab_orange = np.array([0.78, 0.24, 0.085], dtype=np.float32)
    tab_ink = np.array([0.08, 0.08, 0.09], dtype=np.float32)

    # Subtle retroreflective aluminum bead sparkle + gentle aged patina / bottom road spray
    sparkle = gw.fbm((h, w), 96, 91, 2)
    grime = gw.fbm((h, w), 14, 97, 3)
    col = np.broadcast_to(blue_base, (h, w, 3)).copy()
    col *= (0.93 + 0.11 * sparkle[:, :, None])

    # Stamped rounded outer border bead (inset 13 px, stroke 7 px, corner radius 18 px)
    def rrect_sdf(x, y, x0, y0, x1, y1, rad):
        cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
        hx, hy = 0.5 * (x1 - x0) - rad, 0.5 * (y1 - y0) - rad
        qx = np.abs(x - cx) - hx
        qy = np.abs(y - cy) - hy
        return np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0)) + np.minimum(np.maximum(qx, qy), 0.0) - rad

    sd_border = rrect_sdf(xx, yy, 13.0, 12.0, w - 13.0, h - 12.0, 16.0)
    border_mask = np.clip(1.0 - np.abs(sd_border) / 3.8, 0.0, 1.0)
    border_emboss = np.clip(1.0 - np.abs(sd_border) / 5.5, 0.0, 1.0)

    # Crisp stamped white text masks (top-down coordinates)
    m_main = _rasterize_text_mask("KLR 482", w, h, w * 0.50, h * 0.525, 114.0, condensed=True, bold=True, tracking=1.06, ss=2)
    m_state = _rasterize_text_mask("MICHIGAN", w, h, w * 0.485, h * 0.175, 31.0, condensed=False, bold=True, tracking=1.18, ss=2)
    m_motto = _rasterize_text_mask("GREAT LAKES", w, h, w * 0.50, h * 0.855, 22.0, condensed=False, bold=True, tracking=1.16, ss=2)

    stamped_ink = np.clip(np.maximum.reduce([border_mask, m_main, m_state, m_motto]), 0.0, 1.0)
    col = col * (1.0 - stamped_ink[:, :, None]) + white_paint * stamped_ink[:, :, None]

    # Upper-right 1997 registration expiration tab sticker (classic Michigan OCT 97 vermilion-orange decal)
    tx0, ty0, tx1, ty1 = 414.0, 21.0, 488.0, 62.0
    tab_mask = np.clip(0.5 - rrect_sdf(xx, yy, tx0, ty0, tx1, ty1, 4.0), 0.0, 1.0)
    tab_border = np.clip(1.0 - np.abs(rrect_sdf(xx, yy, tx0 + 2.5, ty0 + 2.5, tx1 - 2.5, ty1 - 2.5, 2.5)) / 1.4, 0.0, 1.0)
    m_oct = _rasterize_text_mask("OCT", w, h, 439.0, 42.0, 20.0, condensed=True, bold=True, tracking=1.04, ss=2)
    m_yr = _rasterize_text_mask("97", w, h, 474.0, 42.0, 16.0, condensed=True, bold=True, tracking=1.0, ss=2)
    col = col * (1.0 - tab_mask[:, :, None]) + tab_orange * tab_mask[:, :, None]
    tab_txt = np.clip(np.maximum(m_oct, m_yr) * tab_mask, 0.0, 1.0)
    col = col * (1.0 - tab_border[:, :, None] * 0.45) + white_paint * (tab_border[:, :, None] * 0.45)
    col = col * (1.0 - tab_txt[:, :, None]) + tab_ink * tab_txt[:, :, None]

    # Subtle Michigan road-salt/dirt gradient near bottom + subtle dark washers around the 2 upper bolt holes
    bot_dirt = np.clip((yy - h * 0.68) / (h * 0.32), 0.0, 1.0) ** 1.6 * (0.14 + 0.14 * grime)
    dirt_col = np.array([0.15, 0.14, 0.125], dtype=np.float32)
    col = col * (1.0 - bot_dirt[:, :, None]) + dirt_col * bot_dirt[:, :, None]
    for bx, by in ((110.0, 38.0), (402.0, 38.0)):
        d_bolt = np.hypot((xx - bx) * 0.72, yy - by)
        bolt_ring = np.exp(-((d_bolt - 9.0) / 5.5) ** 2) * 0.28
        bolt_hole = np.clip((6.5 - d_bolt) / 2.0, 0.0, 1.0)
        col *= (1.0 - bolt_ring[:, :, None])
        col = col * (1.0 - bolt_hole[:, :, None]) + np.array([0.04, 0.04, 0.045], dtype=np.float32) * bolt_hole[:, :, None]

    # Embossed height field -> crisp stamped bevel normal map
    emboss_h = _blur2d(np.clip(np.maximum.reduce([border_emboss * 0.85, m_main, m_state * 0.75, m_motto * 0.65]), 0.0, 1.0), passes=2)
    emboss_h += 0.06 * tab_mask + 0.02 * sparkle
    # Flip both color and height from top-down image coords to Blender bottom-up UV coords
    col_bl = np.clip(col[::-1], 0.0, 1.0)
    emboss_bl = emboss_h[::-1]
    nrm = gw.height_to_normal(emboss_bl * 0.0022, 1.0)

    # ORM map (256 x 128): glossy sticker, satin reflective baked enamel, slightly dustier bottom edge
    tab_bl = tab_mask[::-1]
    dirt_bl = bot_dirt[::-1]
    ink_bl = stamped_ink[::-1]
    orm = np.zeros((h // 2, w // 2, 3), dtype=np.float32)
    orm[:, :, 0] = np.clip(1.0 - 0.18 * dirt_bl[::2, ::2], 0.75, 1.0)
    orm[:, :, 1] = np.clip(0.32 + 0.26 * dirt_bl[::2, ::2] - 0.10 * tab_bl[::2, ::2] - 0.04 * ink_bl[::2, ::2], 0.18, 0.72)
    orm[:, :, 2] = np.clip(0.28 * (1.0 - tab_bl[::2, ::2]) * (1.0 - dirt_bl[::2, ::2]), 0.0, 0.35)
    return (gw.np_image("gw_car_mi_plate_color", col_bl),
            gw.np_image("gw_car_mi_plate_normal", nrm, "Non-Color"),
            gw.np_image("gw_car_mi_plate_orm", orm, "Non-Color"))


def _rib_normal(name, size, ribs, amp, vertical):
    """Tiling normal map of parallel prism ribs: vertical flutes (slope along u) or horizontal ribs (along v)."""
    t = (np.arange(size) + 0.5) / size
    slope = amp * np.sin(2 * np.pi * ribs * t)
    nrm = np.zeros((size, size, 3), np.float32)
    if vertical:
        nrm[..., 0] = slope[None, :]
    else:
        nrm[..., 1] = slope[:, None]
    nrm[..., 2] = 1.0
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    return gw.np_image(name, nrm * 0.5 + 0.5, "Non-Color")


def _front_uv(bm, tile):
    """UVs projected on the car's front or rear plane (Blender x and z), one texture tile per 'tile' meters."""
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for lp in f.loops:
            lp[uv].uv = (lp.vert.co.x / tile, lp.vert.co.z / tile)


def build_materials():
    m = {}
    m["paint"] = gw.pbr_material("_car_paint_placeholder", base=(0.012, 0.048, 0.029))  # replaced by car_paint's bake
    m["paint_inner"] = gw.pbr_material("gw_car_paint_inner", base=(0.013, 0.048, 0.030), roughness=0.48, metallic=0.45)
    m["paint_inner_vc"] = gw.pbr_material("gw_car_paint_inner_dirty", base=(1, 1, 1), roughness=0.52, metallic=0.38,
                                          vertex_color=True, double_sided=True)
    m["paint_inner_vc_2s"] = gw.pbr_material("gw_car_paint_inner_dirty_2s", base=(1, 1, 1), roughness=0.55, metallic=0.35,
                                              vertex_color=True, double_sided=True)
    m["gap"] = gw.pbr_material("gw_car_gap", base=(0.006, 0.007, 0.008), roughness=0.92, double_sided=True)
    m["glass"] = gw.pbr_material("gw_car_glass", base=(0.040, 0.058, 0.052), roughness=0.16, metallic=1.0, coat=0.0,
                                 transmission=0.0, ior=1.52, double_sided=True, alpha=True)
    m["glass"].node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.34
    m["glass"].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.25
    m["frit"] = gw.pbr_material("gw_car_glass_frit", base=(0.010, 0.010, 0.012), roughness=0.28, metallic=0.04, double_sided=True)
    m["defroster"] = gw.pbr_material("gw_car_defroster_copper", base=(0.18, 0.075, 0.028), roughness=0.55, metallic=0.45, double_sided=True)
    m["trim"] = gw.pbr_material("gw_car_trim_black", normal=_grain_normal(256, 60, 3, 0.0004), base=(0.024, 0.024, 0.026),
                                roughness=0.62)
    m["trim_skin"] = gw.pbr_material("gw_car_trim_black_skin", normal=_grain_normal(256, 75, 19, 0.00035),
                                     base=(0.016, 0.016, 0.018), roughness=0.52)
    m["jamb"] = gw.pbr_material("gw_car_door_jamb", base=(0.013, 0.048, 0.030), roughness=0.48, metallic=0.45, double_sided=True)
    m["rubber_2s"] = gw.pbr_material("gw_car_weatherstrip", base=(0.013, 0.013, 0.015), roughness=0.78, double_sided=True)
    m["rubber"] = gw.pbr_material("gw_car_rubber_seal", base=(0.014, 0.014, 0.016), roughness=0.82)
    # Crystal-clear fluted automotive headlamp lens (low diffuse haze + high specular clearcoat so internal chrome
    # parabolic reflectors & H4 bulb shield read crisply) and fluted SAE Fresnel prism translucent amber corner marker
    m["lens"] = gw.pbr_material("gw_car_headlamp_lens", normal=_rib_normal("gw_car_lens_flutes", 256, 10, 0.065, True),
                                base=(0.14, 0.18, 0.20), roughness=0.035, metallic=0.0, coat=0.92, transmission=0.0, ior=1.52,
                                double_sided=True, alpha=True)
    m["lens"].node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.11
    m["lens"].node_tree.nodes["Principled BSDF"].inputs["Coat Roughness"].default_value = 0.03
    m["lens"].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.85
    cac, can, cao = _tail_prism_maps("gw_car_corner_prism", (0.64, 0.18, 0.008), 0.42, horiz_ribs=16, vert_ribs=20)
    m["amber_lens"] = gw.pbr_material("gw_car_corner_lens", color=cac, normal=can, orm=cao,
                                      base=(0.64, 0.18, 0.008), roughness=0.06, metallic=0.04, coat=0.80,
                                      transmission=0.0, ior=1.49, double_sided=True, alpha=True)
    m["amber_lens"].node_tree.nodes["Principled BSDF"].inputs["Coat Roughness"].default_value = 0.07
    m["condenser"] = gw.pbr_material("gw_car_condenser", normal=_rib_normal("gw_car_condenser_fins", 128, 32, 0.9, False),
                                     base=(0.05, 0.05, 0.05), roughness=0.55, metallic=0.6)
    m["reflector"] = gw.pbr_material("gw_car_chrome_reflector", base=(0.97, 0.98, 1.00), roughness=0.035, metallic=1.0)
    m["amber"] = gw.pbr_material("gw_car_lamp_amber", base=(0.86, 0.30, 0.015), roughness=0.09, metallic=0.88)
    m["housing"] = gw.pbr_material("gw_car_lamp_housing", base=(0.010, 0.011, 0.013), roughness=0.52, double_sided=True)
    trc, trn, tro = _tail_prism_maps("gw_car_tail_red_prism", (0.46, 0.010, 0.012), 0.44, horiz_ribs=14, vert_ribs=22)
    m["tail_red"] = gw.pbr_material("gw_car_taillamp_lens", color=trc, normal=trn, orm=tro,
                                    base=(0.46, 0.010, 0.012), roughness=0.08, metallic=0.04, coat=0.65,
                                    transmission=0.0, ior=1.49, double_sided=True, alpha=True)
    m["tail_red"].node_tree.nodes["Principled BSDF"].inputs["Coat Roughness"].default_value = 0.10
    tac, tan, tao = _tail_prism_maps("gw_car_tail_amber_prism", (0.64, 0.20, 0.010), 0.46, horiz_ribs=14, vert_ribs=22)
    m["tail_amber"] = gw.pbr_material("gw_car_tail_amber_lens", color=tac, normal=tan, orm=tao,
                                      base=(0.64, 0.20, 0.010), roughness=0.08, metallic=0.04, coat=0.65,
                                      transmission=0.0, ior=1.49, double_sided=True, alpha=True)
    m["tail_amber"].node_tree.nodes["Principled BSDF"].inputs["Coat Roughness"].default_value = 0.10
    m["tail_back"] = gw.pbr_material("gw_car_taillamp_reflector", base=(0.78, 0.14, 0.12), roughness=0.09, metallic=0.95)
    m["bulb"] = gw.pbr_material("gw_car_bulb_glass", base=(0.95, 0.95, 0.9), roughness=0.05, transmission=0.9)
    m["chrome"] = gw.pbr_material("gw_car_chrome", base=(0.90, 0.90, 0.92), roughness=0.10, metallic=1.0)
    m["exhaust_tip"] = gw.pbr_material("gw_car_exhaust_tip", base=(0.78, 0.75, 0.71), roughness=0.22, metallic=0.94)
    # Optically pure silvered automotive mirror glass: crisp high-metalness cool silver-chrome reflectance with zero
    # painted road/sky sticker and zero fake emission, reflecting the real Michigan sky outdoors and garage probe indoors.
    m["mirror"] = gw.pbr_material("gw_car_mirror_glass", base=(0.88, 0.92, 0.96), roughness=0.025, metallic=0.98)
    m["coolant_weep"] = gw.pbr_material("gw_eng_coolant_weep_crust", normal=_coolant_weep_normal(),
                                        base=(0.56, 0.64, 0.48), roughness=0.93, metallic=0.0, normal_strength=1.2)
    m["coolant_weep_wet"] = gw.pbr_material("gw_eng_coolant_weep_wet", normal=_coolant_weep_normal(),
                                            base=(0.09, 0.34, 0.14), roughness=0.10, metallic=0.0, coat=0.90)
    tc, tn, to = _tread_maps()
    m["tire"] = gw.pbr_material("gw_car_tire", color=tc, normal=tn, orm=to, base=(0.035, 0.035, 0.036), roughness=0.84)
    ac, an, ao = _alloy_maps()
    m["hubcap"] = gw.pbr_material("gw_car_wheel_cover", color=ac, normal=an, orm=ao, base=(0.74, 0.76, 0.78),
                                  roughness=0.28, metallic=0.78, coat=0.40)
    m["alloy_lip"] = gw.pbr_material("gw_car_alloy_lip", normal=an, base=(0.78, 0.79, 0.81),
                                     roughness=0.22, metallic=0.88, coat=0.55)
    m["alloy_barrel"] = gw.pbr_material("gw_car_alloy_barrel", normal=_grain_normal(256, 44, 23, 0.0005),
                                        base=(0.13, 0.125, 0.12), roughness=0.58, metallic=0.60)
    rc, rn, ro = _rotor_maps()
    m["rotor_disc"] = gw.pbr_material("gw_car_brake_rotor", color=rc, normal=rn, orm=ro, base=(0.46, 0.45, 0.44),
                                      roughness=0.34, metallic=0.84)
    m["rotor_rust"] = gw.pbr_material("gw_car_rotor_hat_rust", normal=_grain_normal(256, 54, 37, 0.0008),
                                      base=(0.20, 0.105, 0.065), roughness=0.82, metallic=0.35)
    m["caliper"] = gw.pbr_material("gw_car_brake_caliper", normal=_grain_normal(256, 68, 41, 0.0007),
                                   base=(0.085, 0.082, 0.078), roughness=0.72, metallic=0.50)
    m["steel"] = gw.pbr_material("gw_car_steel_dark", base=(0.16, 0.13, 0.11), roughness=0.7, metallic=0.6)
    m["rod"] = gw.pbr_material("gw_car_prop_rod", base=(0.055, 0.058, 0.064), roughness=0.36, metallic=0.78)
    # Weathered dull zinc-plated steel + cooked axle-grease patina for the under-hood latch striker
    s_lt = 256
    lt_lo = gw.fbm((s_lt, s_lt), 6, 81, 3, periodic=True)
    lt_hi = gw.fbm((s_lt, s_lt), 58, 87, 2, periodic=True)
    lt_gr = np.clip((lt_lo - 0.40) * 2.2, 0.0, 1.0) * 0.62 + np.clip((lt_hi - 0.58) * 2.0, 0.0, 1.0) * 0.25
    lt_gr = np.clip(lt_gr, 0.0, 0.84)
    # Dull aged zinc (sRGB ~0.35, 0.34, 0.31 -> linear ~0.10) mottled with dark grease-patina smudges (~0.025)
    lt_zinc = gw.srgb_to_lin(np.array([0.36, 0.35, 0.32], dtype=np.float32)) * (0.86 + 0.22 * lt_hi[:, :, None])
    lt_grease = gw.srgb_to_lin(np.array([0.13, 0.115, 0.095], dtype=np.float32))
    lt_col = lt_zinc * (1.0 - lt_gr[:, :, None]) + lt_grease * lt_gr[:, :, None]
    lt_orm = np.ones((s_lt, s_lt, 3), dtype=np.float32)
    lt_orm[:, :, 0] = np.clip(1.0 - 0.22 * lt_gr, 0.72, 1.0)
    lt_orm[:, :, 1] = np.clip(0.58 + 0.20 * lt_gr + 0.08 * (lt_hi - 0.5), 0.48, 0.86)
    lt_orm[:, :, 2] = np.clip(0.80 - 0.42 * lt_gr, 0.32, 0.84)
    lt_nrm = gw.height_to_normal(lt_hi * 0.0008 + lt_lo * 0.0005, 1.0)
    m["latch_steel"] = gw.pbr_material(
        "gw_car_latch_steel",
        color=gw.np_image("gw_car_latch_steel_color", np.clip(lt_col, 0.0, 1.0)),
        normal=gw.np_image("gw_car_latch_steel_normal", lt_nrm, "Non-Color"),
        orm=gw.np_image("gw_car_latch_steel_orm", lt_orm, "Non-Color"),
        base=(1.0, 1.0, 1.0), roughness=0.66, metallic=0.72, vertex_color=True, normal_strength=0.85,
    )
    m["under"] = gw.pbr_material("gw_car_underbody", base=(0.06, 0.055, 0.05), roughness=0.85, double_sided=True)
    m["liner"] = gw.pbr_material("gw_car_wheelhouse_liner", normal=_grain_normal(256, 30, 11, 0.0008),
                                 base=(0.035, 0.033, 0.031), roughness=0.8, double_sided=True)
    fc, fn, fo = _hood_insulation_maps()
    m["felt"] = gw.pbr_material("gw_car_hood_insulation", color=fc, normal=fn, orm=fo,
                                base=(1, 1, 1), roughness=0.97, vertex_color=True, normal_strength=0.95)
    m["felt"].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.08
    pc_, pn_, po_ = _mi_plate_maps()
    m["plate"] = gw.pbr_material("gw_car_plate", color=pc_, normal=pn_, orm=po_, base=(0.9, 0.9, 0.9), roughness=0.34)
    m["plate_ink"] = gw.pbr_material("gw_car_plate_ink", base=(0.03, 0.06, 0.22), roughness=0.4)
    m["plate_lamp"] = gw.pbr_material("gw_car_plate_lamp", base=(0.88, 0.86, 0.80), roughness=0.28, metallic=0.05)
    return m


PANEL_MAT = {"pillar_b_l": "trim_skin", "pillar_b_r": "trim_skin", "cowl": "trim_skin", "strip_f": "trim_skin",
             "strip_r": "trim_skin", "molding_fl": "trim_skin", "molding_fr": "trim_skin", "molding_rl": "trim_skin", "molding_rr": "trim_skin",
             "intake": "gap"}


# ---------------------------------------------------------------------------
# Panel finishing
# ---------------------------------------------------------------------------
def _boundary_inward(bm):
    bm.normal_update()
    out = {}
    for v in bm.verts:
        if not v.is_boundary:
            continue
        inward = Vector((0, 0, 0))
        for f in v.link_faces:
            inward += f.calc_center_median() - v.co
        inward -= v.normal * inward.dot(v.normal)
        if inward.length > 1e-9:
            inward.normalize()
        out[v] = inward
    return out


def inset_sheet(bm, push, shrink):
    """Pull the boundary in by 'shrink' and move the whole sheet in along its normals by 'push'."""
    inward = _boundary_inward(bm)
    normals = {v: v.normal.copy() for v in bm.verts}
    for v in bm.verts:
        v.co += inward.get(v, Vector()) * shrink - normals[v] * push


def finish_glass(bm, push, shrink, frit, name=""):
    inset_sheet(bm, push, shrink)
    if frit:
        ring0 = {v for v in bm.verts if v.is_boundary}
        ring1 = {e.other_vert(v) for v in ring0 for e in v.link_edges}
        ring2 = {e.other_vert(v) for v in ring1 for e in v.link_edges}
        frit_verts = ring0 | ring1
        ys_gl = [v.co.z for v in bm.verts]
        y_lo, y_hi = min(ys_gl), max(ys_gl)
        for f in bm.faces:
            c = f.calc_center_median()
            in_border = any(v in frit_verts for v in f.verts)
            # Slightly wider ceramic frit band along the top/bottom urethane edges
            in_top_bot = any(v in ring2 for v in f.verts) and (c.z < y_lo + 0.055 or c.z > y_hi - 0.055)
            # Classic center-top windshield frit patch behind the interior rearview mirror mount
            in_mirror_patch = (name == "glass_windshield" and abs(c.x) < 0.075 and c.z > y_hi - 0.095)
            if in_border or in_top_bot or in_mirror_patch:
                f.material_index = 1


def build_rear_defroster(rear_glass_obj, mats, root):
    """Fine horizontal copper-brown resistive defroster traces and side collector bus bars inside the rear window."""
    from mathutils.bvhtree import BVHTree

    me = rear_glass_obj.data
    mw = rear_glass_obj.matrix_world
    vs = [mw @ v.co for v in me.vertices]
    ps = [tuple(p.vertices) for p in me.polygons]
    tree = BVHTree.FromPolygons(vs, ps)

    # Find rear glass extents in glTF coords (excluding outer ceramic frit perimeter)
    pts_gl = [b2g(p) for p in vs]
    z_min = min(p[2] for p in pts_gl) + 0.075
    z_max = max(p[2] for p in pts_gl) - 0.070

    def proj_rear(x_gl, z_gl):
        # Raycast downward from above the car onto the sloped rear window
        hit = tree.ray_cast(V((x_gl, 2.2, z_gl)), V((0.0, -1.0, 0.0)))
        if hit[0] is None:
            return None
        loc, nrm = hit[0], hit[1].normalized()
        # Ensure normal points upward/outward (+Z in Blender) then offset 1.4 mm inward so zero Z-fighting
        if nrm.z < 0:
            nrm = -nrm
        return b2g(loc - nrm * 0.0014)

    bm = gw.new_bm()
    n_lines = 12
    left_bus = []
    right_bus = []
    for k in range(n_lines):
        t = k / (n_lines - 1)
        z = z_min + (z_max - z_min) * t
        # Stay cleanly inside the satin-black ceramic frit perimeter along both C-pillars
        _, _, x_ei, _ = car_body.edges(z)
        x_lim = max(0.36, x_ei - 0.062)
        pts = []
        for j in range(17):
            u = -1.0 + 2.0 * j / 16.0
            p = proj_rear(u * x_lim, z)
            if p is not None:
                pts.append(p)
        if len(pts) >= 4:
            gw.bm_tube(bm, pts, 0.00055, mat=0, segs=4)
            left_bus.append(pts[0])
            right_bus.append(pts[-1])
    for bus in (left_bus, right_bus):
        if len(bus) >= 2:
            gw.bm_tube(bm, bus, 0.0012, mat=0, segs=5)
    return gw.obj_from_bm("car_rear_defroster", bm, [mats["defroster"]], parent=root, smooth_angle=45.0)


def build_window_weatherstrip(bm_src, name, mat_rubber, root, push, width=0.013, depth=0.016):
    """Crisp black EPDM rubber perimeter weatherstrip channel framing a window opening."""
    bm = bm_src.copy()
    inward = _boundary_inward(bm)
    ring = set(inward)
    normals = {v: v.normal.copy() for v in ring}
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v not in ring], context="VERTS")
    bmesh.ops.delete(bm, geom=list(bm.faces), context="FACES_ONLY")
    # Save original aperture positions before offsetting the starting ring
    origin_pos = {v: v.co.copy() for v in ring}
    root_of = {v: v for v in ring}
    for v in ring:
        v.co = origin_pos[v] - inward[v] * 0.002 - normals[v] * 0.001
    cur = list(bm.edges)
    # Profile steps: outer reveal bead -> inner lip down to glass -> recessed glass channel
    steps = [
        (width * 0.45, -0.0018),
        (width, push - 0.0012),
        (width * 0.40, push + depth),
        (-0.002, push + depth * 0.65),
    ]
    for in_off, out_push in steps:
        res = car_body._extrude_ring(bm, cur)
        for v, src in res.items():
            r = root_of[src]
            root_of[v] = r
            # Thicken the bottom beltline wiper strip slightly on side windows
            w_mult = 1.35 if ("glass_f" in name or "glass_r" in name) and origin_pos[r].z < 1.02 else 1.0
            v.co = origin_pos[r] + inward[r] * (in_off * w_mult) - normals[r] * out_push
        cur = [e for e in bm.edges if all(v in res for v in e.verts)]
    return gw.obj_from_bm("car_seal_" + name, bm, [mat_rubber], parent=root, smooth_angle=45.0)


def _windshield_st(x, y):
    """(across, up the glass) coordinates on the windshield from glTF x and height: the glass rises about 2.17 m
    along its slope per meter of height."""
    return x, (y - cf.COWL[1]) * 2.17


WIPERS = ((-0.33, 0.50, 98.0), (0.12, 0.46, 88.0))  # pivot x, blade reach, sweep in degrees


def _windshield_grime_image(size=512):
    """RGBA film on the outside of the windshield: road dust thickest at the base and the edges, the two cleaner
    fans the blades sweep with a streak along each fan's rim, and dried water spots."""
    u = (np.arange(size) + 0.5) / size
    x, sv = np.meshgrid(u * 1.6 - 0.8, u * 1.0)
    a = 0.045 + 0.05 * car_paint.fbm3(np.stack([x * 3, sv * 3, np.zeros_like(x)], -1).reshape(-1, 3), 0.5, 7, 3).reshape(x.shape)
    a += 0.10 * np.clip(1 - sv / 0.10, 0, 1) + 0.07 * np.clip((np.abs(x) - 0.60) / 0.12, 0, 1)
    for px, reach, sweep in WIPERS:
        dx, ds = x - px, sv + 0.01
        r, ang = np.hypot(dx, ds), np.degrees(np.arctan2(ds, dx))
        inside = (r > 0.07) & (r < 0.07 + reach) & (ang > 1.0) & (ang < sweep)
        a = np.where(inside, a * 0.25, a)
        rim = np.exp(-((r - 0.07 - reach) / 0.006) ** 2) * ((ang > 1.0) & (ang < sweep))
        a += 0.10 * rim
    rng = np.random.default_rng(17)
    for _ in range(320):
        cx, cy, rr = rng.uniform(0, size, 2).tolist() + [rng.uniform(1.0, 3.2)]
        yy, xx = np.ogrid[:size, :size]
        a += 0.10 * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (rr * rr))
    img = np.empty((size, size, 4), dtype=np.float32)
    img[:, :, :3] = gw.srgb_to_lin(np.array([0.60, 0.56, 0.48]))
    img[:, :, 3] = np.clip(a, 0, 0.5)
    return img


def build_windshield_grime(bm, push, shrink, root):
    inset_sheet(bm, push - 0.0012, shrink)
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        f.material_index = 0
        for lp in f.loops:
            g = b2g(lp.vert.co)
            x, sv = _windshield_st(g[0], g[1])
            lp[uv].uv = ((x + 0.8) / 1.6, sv)
    mat = gw.pbr_material("gw_car_windshield_grime", color=gw.np_image("gw_car_windshield_grime", _windshield_grime_image()),
                          alpha=True, roughness=0.85)
    gw.obj_from_bm("car_glass_windshield_grime", bm, [mat], parent=root, smooth_angle=60.0, recalc=False)


PAINT_BASE = np.array([0.012, 0.048, 0.029])  # linear; deep dark forest-emerald metallic parity with car_paint.py
PRIMER = np.array([0.105, 0.105, 0.100])  # linear; gray primer


def build_jamb(bm, mats, root):
    """The driver's door opening in the body: painted jamb walls with a rubber weatherstrip band, 4 mm outside the
    door's outline, so the opening reads as a real aperture when the door swings."""
    inward = _boundary_inward(bm)
    ring = set(inward)
    normals = {v: v.normal.copy() for v in ring}
    for v in ring:
        v.co -= inward[v] * 0.004
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v not in ring], context="VERTS")
    bmesh.ops.delete(bm, geom=list(bm.faces), context="FACES_ONLY")
    root_of = {v: v for v in ring}
    cur = list(bm.edges)
    for depth, mat in ((0.016, 0), (0.042, 1), (0.105, 0)):
        res = car_body._extrude_ring(bm, cur)
        for v, src in res.items():
            r = root_of[src]
            root_of[v] = r
            # Along the upper A-pillar / greenhouse door frame (Blender z = glTF y > 0.96), keep the inner jamb
            # return compact so raw sheet metal stays tucked cleanly behind the beveled matte-vinyl interior A-pillar trim.
            upper_t = max(0.0, min(1.0, (r.co.z - 0.94) / 0.10))
            eff_depth = depth * (1.0 - 0.52 * upper_t) if depth > 0.05 else depth * (1.0 - 0.25 * upper_t)
            eff_inward = (0.012 if depth > 0.05 else 0.0) * (1.0 - 0.70 * upper_t)
            v.co = r.co - normals[r] * eff_depth - inward[r] * eff_inward
        for f in {f for v in res for f in v.link_faces}:
            f.material_index = mat
        cur = [e for e in bm.edges if all(v in res for v in e.verts)]
    gw.obj_from_bm("car_door_opening_fl", bm, [mats["jamb"], mats["rubber_2s"]], parent=root, smooth_angle=50.0)


def build_skin(mats, root):
    skin = car_body.subdivided_skin(levels=int(os.environ.get("EPIPHANY_CAR_SUBD", "3")))
    panels = car_body.split_panels(skin, unions={"opening_fl": ["door_fl", "glass_fl", "molding_fl"]})
    build_jamb(panels.pop("opening_fl"), mats, root)
    objs, raw = {}, {}
    for name, bm in panels.items():
        if name in ARCH_PANELS:
            car_body.cut_arches(bm)
        if name in GLASS:
            push, shrink, frit = GLASS[name]
            objs["seal_" + name] = build_window_weatherstrip(
                bm, name, mats["rubber_2s"], root, push,
                width=0.015 if name.startswith("glass_f") or name.startswith("glass_r") else 0.012,
                depth=0.018 if name.startswith("glass_f") or name.startswith("glass_r") else 0.014,
            )
            if name == "glass_windshield":
                build_windshield_grime(bm.copy(), push, shrink, root)
            finish_glass(bm, push, shrink, frit, name=name)
            objs[name] = gw.obj_from_bm("car_" + name, bm, [mats["glass"], mats["frit"]], parent=root, smooth_angle=60.0, recalc=False)
            if name == "glass_rear":
                objs["rear_defroster"] = build_rear_defroster(objs[name], mats, root)
            continue
        if name.startswith(("headlamp", "taillamp", "grille")) and name != "grille_surround":
            raw[name] = bm
            continue
        if name == "hood":
            raw["hood_skin_src"] = bm.copy()
        if name == "grille_surround":
            finish_grille_surround(bm)
            car_body.roll_edges(bm, depth=0.012, gap=0.0018)
        else:
            depth = 0.055 if name.startswith("door") else 0.022
            car_body.roll_edges(bm, depth=depth, gap=0.0016 if name.startswith(("strip", "molding")) else 0.0022)
        mat = mats[PANEL_MAT.get(name, "paint")]
        oname = "car_hood_skin" if name == "hood" else ("car_door_skin_" + name[5:] if name.startswith("door_") else "car_" + name)
        # Keep exterior sheet-metal smooth across <= 35 deg curvature while splitting cleanly at 90-deg rolled flanges
        # and wheel-arch returns so return faces never pull outer-skin vertex normals into dark shading creases.
        obj = gw.obj_from_bm(oname, bm, [mat, mats["gap"]], parent=root, smooth_angle=35.0, recalc=False)
        wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
        wn.mode = "FACE_AREA"
        wn.weight = 50
        wn.keep_sharp = True
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=wn.name)
        obj.select_set(False)
        objs[name] = obj
    painted = [o for o in objs.values() if mats["paint"] in list(o.data.materials)]
    mats["paint"] = car_paint.bake_paint(painted, mats["paint"])
    return objs, raw


# ---------------------------------------------------------------------------
# Lamps and grille
# ---------------------------------------------------------------------------
def _avg_normal(bm):
    bm.normal_update()
    n = Vector()
    for f in bm.faces:
        n += f.normal * f.calc_area()
    return n.normalized()


def _build_parabolic_bowl(bm, center_g, aim_g, r_outer, depth, mat_refl, mat_bezel, segs=24):
    """Recessed multi-reflector parabolic chrome bowl with stepped optical facets, chrome lip, and forward normals."""
    # Reverse profile from outer rim down to back apex so bm_lathe winds every concave bowl face strictly forward (+aim_g)
    prof = [(r_outer, 0.001), (r_outer * 0.98, -depth * 0.03), (r_outer * 0.93, -depth * 0.12),
            (r_outer * 0.89, -depth * 0.15), (r_outer * 0.78, -depth * 0.34), (r_outer * 0.74, -depth * 0.39),
            (r_outer * 0.60, -depth * 0.58), (r_outer * 0.56, -depth * 0.63),
            (r_outer * 0.40, -depth * 0.80), (r_outer * 0.36, -depth * 0.84),
            (r_outer * 0.20, -depth * 0.94), (0.0, -depth)]
    bowl_faces = gw.bm_lathe(bm, center_g, aim_g, prof, mat=mat_refl, segs=segs)
    aim_b = Vector(gw.g2b(*aim_g)).normalized()
    bm.normal_update()
    for f in bowl_faces:
        if f.normal.dot(aim_b) < 0.0:
            f.normal_flip()
    # Bright stepped chrome outer reflector ring framed cleanly inside the dark satin ABS bezel collar
    rim_prof = [(r_outer * 0.99, 0.0015), (r_outer * 1.035, 0.0022), (r_outer * 1.045, -depth * 0.04)]
    rim_faces = gw.bm_lathe(bm, center_g, aim_g, rim_prof, mat=mat_refl, segs=segs)
    bm.normal_update()
    for f in rim_faces:
        if f.normal.dot(aim_b) < 0.0:
            f.normal_flip()
    collar = [(r_outer * 1.04, -depth * 0.30), (r_outer * 1.09, -depth * 0.30), (r_outer * 1.09, 0.0010), (r_outer * 1.04, 0.0005)]
    collar_faces = gw.bm_lathe(bm, center_g, aim_g, collar, mat=mat_bezel, segs=segs)
    bm.normal_update()
    for f in collar_faces:
        if abs(f.normal.dot(aim_b)) > 0.5 and f.normal.dot(aim_b) < 0.0:
            f.normal_flip()


def build_lamp(bm, name, mats, root, kind):
    """Recessed automotive lamp assembly: dark bezel housing, parabolic multi-reflector bowls, bulb cap, and fluted lens."""
    n = _avg_normal(bm)
    if kind == "head":
        sx = -1.0 if name.endswith("_l") else 1.0
        depth = 0.095
        split_x = 0.605
        # Deep dark molded housing tub with side walls stopping strictly 11 mm BEHIND the outer lens (zero Z-fighting)
        housing = bm.copy()
        for v in housing.verts:
            v.co -= n * depth
        edges = [e for e in housing.edges if e.is_boundary]
        res = bmesh.ops.extrude_edge_only(housing, edges=edges)
        for v in [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]:
            v.co += n * (depth - 0.015)
        for f in housing.faces:
            f.material_index = 2  # dark satin ABS housing interior

        # Compute actual centers of main headlamp (|x| <= split_x) and corner turn signal (|x| > split_x)
        main_vs = [v.co for v in bm.verts if abs(v.co.x) <= split_x]
        turn_vs = [v.co for v in bm.verts if abs(v.co.x) > split_x]
        main_c = sum(main_vs, Vector()) / max(1, len(main_vs))
        turn_c = sum(turn_vs, Vector()) / max(1, len(turn_vs))
        main_xs = [v.x for v in main_vs]
        main_zs = [v.z for v in main_vs]
        main_w = max(main_xs) - min(main_xs)
        main_h = max(main_zs) - min(main_zs)

        # Forward aim direction in glTF coords (facing -z front, slightly outboard on corner)
        aim_main = (sx * 0.08, -0.02, -0.996)
        aim_turn = (sx * 0.58, -0.02, -0.814)

        # Clean longitudinal separation: lens at -0.004, housing walls stop at -0.015, reflector rim at -0.022 (>=18 mm gap)
        bowl_y_gl = main_c.z - 0.006
        bowl_main_b = Vector((sx * 0.512, main_c.y, bowl_y_gl)) - n * 0.022
        r_main = min(0.056, main_h * 0.36)
        _build_parabolic_bowl(housing, b2g(bowl_main_b), aim_main, r_main, 0.048, mat_refl=0, mat_bezel=2, segs=24)

        # Secondary inboard high-beam / parking reflector cup beside the main bowl + mini chrome bulb shield
        bowl_in_b = Vector((sx * 0.436, main_c.y, bowl_y_gl)) - n * 0.024
        r_in = min(0.038, main_h * 0.26)
        _build_parabolic_bowl(housing, b2g(bowl_in_b), aim_main, r_in, 0.038, mat_refl=0, mat_bezel=2, segs=20)
        in_cap_g = tuple(Vector(b2g(bowl_in_b)) - Vector(aim_main).normalized() * 0.015)
        in_cap_faces = gw.bm_lathe(housing, in_cap_g, aim_main,
                                   [(0.0, 0.006), (0.007, 0.005), (0.009, 0.001), (0.009, -0.006), (0.0, -0.006)],
                                   mat=0, segs=14)
        bmesh.ops.recalc_face_normals(housing, faces=in_cap_faces)

        # Stepped chrome multi-reflector backing plate filling the main optical chamber behind the two bowls
        plate_b = Vector((sx * 0.506, main_c.y, bowl_y_gl)) - n * 0.058
        plate_faces = gw.bm_box(housing, b2g(plate_b), (min(0.156, main_w * 0.78), min(0.118, main_h * 0.68), 0.006),
                                mat=0, bevel=0.002, segs=1)
        bmesh.ops.recalc_face_normals(housing, faces=plate_faces)

        # Internal dark vertical divider wall tucked strictly inside the housing cavity (never poking above the fender)
        div_y_b = main_c.y - n.y * 0.054
        gw.bm_box(housing, (sx * split_x, bowl_y_gl - 0.004, -div_y_b), (0.008, main_h * 0.56, 0.048), mat=2, bevel=0.0015, segs=1)

        # Corner turn-signal recessed chrome reflector cup and bright amber bulb inside dark bezel housing
        turn_cup_b = Vector((turn_c.x, turn_c.y, bowl_y_gl)) - n * 0.024
        _build_parabolic_bowl(housing, b2g(turn_cup_b), aim_turn, 0.038, 0.034, mat_refl=0, mat_bezel=2, segs=20)
        # Amber corner bulb inside the mini reflector cup (strictly outward normals)
        t_bulb_g = b2g(turn_cup_b - Vector((sx * 0.010, 0.014, 0.0)))
        tb_faces = gw.bm_lathe(housing, t_bulb_g, aim_turn,
                               [(0.0, -0.008), (0.009, -0.004), (0.0115, 0.009), (0.007, 0.018), (0.0, 0.020)], mat=1, segs=16)
        bmesh.ops.recalc_face_normals(housing, faces=tb_faces)

        hmats = [mats["reflector"], mats["amber"], mats["housing"], mats["reflector"]]
        gw.obj_from_bm(name + "_housing", housing, hmats, parent=root, smooth_angle=42.0, recalc=False)

        # Single-layer curved outer lens with dark perimeter bezel gasket and dark divider line
        inset_sheet(bm, 0.004, 0.004)
        bm.normal_update()
        for f in bm.faces:
            if f.normal.dot(n) < 0.0:
                f.normal_flip()
        boundary_vs = {v for v in bm.verts if v.is_boundary}
        for f in bm.faces:
            c = f.calc_center_median()
            ax = abs(c.x)
            if any(v in boundary_vs for v in f.verts) or abs(ax - split_x) < 0.009:
                f.material_index = 2  # dark molded bezel frame around lens perimeter and chamber divider
            elif ax > split_x:
                f.material_index = 1  # beveled translucent amber corner marker lens
            else:
                f.material_index = 0  # fluted clear headlamp lens glass
        # Recess the amber corner section slightly inside its dark housing bezel for crisp beveled depth
        for v in bm.verts:
            if abs(v.co.x) > split_x + 0.005:
                v.co -= n * 0.0035
        _front_uv(bm, 0.090)
        lmats = [mats["lens"], mats["amber_lens"], mats["housing"]]
        gw.obj_from_bm(name + "_lens", bm, lmats, parent=root, smooth_angle=50.0, recalc=False)

        # H4 halogen bulb and chrome glare-shield cap centered at the main parabolic focal point (>= 14 mm behind lens)
        bulb_base_g = b2g(bowl_main_b)
        aim_v = Vector(aim_main).normalized()
        bbm = gw.new_bm()
        # Dark metallic bulb socket collar at back of bowl
        gw.bm_lathe(bbm, tuple(Vector(bulb_base_g) - aim_v * 0.052), aim_main,
                    [(0.0, 0.0), (0.014, 0.0), (0.014, 0.008), (0.010, 0.012), (0.0, 0.012)], mat=2, segs=16)
        # Clear glass H4 halogen envelope
        gw.bm_lathe(bbm, tuple(Vector(bulb_base_g) - aim_v * 0.042), aim_main,
                    [(0.0, 0.0), (0.0085, 0.002), (0.0090, 0.020), (0.0055, 0.030), (0.0, 0.032)], mat=0, segs=16)
        # Chrome glare-shield bulb cap suspended cleanly behind the lens on 3 thin support legs
        cap_origin = Vector(bulb_base_g) - aim_v * 0.008
        gw.bm_lathe(bbm, tuple(cap_origin), aim_main,
                    [(0.0, 0.010), (0.011, 0.009), (0.0145, 0.004), (0.0145, -0.007), (0.013, -0.007), (0.013, 0.003), (0.0, 0.008)],
                    mat=1, segs=18)
        u_leg = aim_v.orthogonal().normalized()
        w_leg = aim_v.cross(u_leg).normalized()
        for k in range(3):
            ang = k * 2.0 * math.pi / 3.0 + 0.5
            rad_dir = u_leg * math.cos(ang) + w_leg * math.sin(ang)
            p_cap = cap_origin + rad_dir * 0.0135 - aim_v * 0.006
            p_back = Vector(bulb_base_g) - aim_v * 0.048 + rad_dir * 0.015
            gw.bm_cyl(bbm, tuple(p_back), tuple(p_cap), 0.0014, mat=1, segs=6)
        gw.obj_from_bm(name + "_bulb", bbm, [mats["bulb"], mats["reflector"], mats["housing"]], parent=root, smooth_angle=40.0)
        return

    # Tail lamp: multi-chamber 1990s automotive assembly (amber turn upper, clear reverse mid-inboard, deep ruby brake/tail lower)
    sx = -1.0 if name.endswith("_l") else 1.0
    depth = 0.068
    housing = bm.copy()
    for v in housing.verts:
        v.co -= n * depth
    edges = [e for e in housing.edges if e.is_boundary]
    res = bmesh.ops.extrude_edge_only(housing, edges=edges)
    for v in [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]:
        v.co += n * (depth - 0.004)
    wall = set(g for g in res["geom"] if isinstance(g, bmesh.types.BMFace))

    # Measure vertical (Blender Z = glTF Y) and lateral extents of the rear face of this lamp
    rear_vs = [v.co for v in bm.verts if -v.co.y > 2.08]
    if not rear_vs:
        rear_vs = [v.co for v in bm.verts]
    z_min = min(v.z for v in rear_vs)
    z_max = max(v.z for v in rear_vs)
    z_span = max(0.08, z_max - z_min)
    z_amber = z_min + 0.68 * z_span
    z_rev_lo = z_min + 0.34 * z_span
    rev_x_split = 0.545

    for f in housing.faces:
        if f in wall:
            f.material_index = 2  # dark molded ABS lamp tub wall
        else:
            c = f.calc_center_median()
            ax = abs(c.x)
            if c.z >= z_amber:
                f.material_index = 1  # amber reflector backing
            elif c.z >= z_rev_lo and ax < rev_x_split:
                f.material_index = 3  # bright chrome reverse reflector backing
            else:
                f.material_index = 0  # deep ruby-chrome brake/tail reflector

    # Recessed parabolic chrome bowls and bulbs inside each optical chamber
    rear_y_b = sum(v.y for v in rear_vs) / len(rear_vs)  # Blender Y (= -glTF Z)
    aim_tail = (sx * 0.08, 0.0, 0.996)
    # 1. Upper amber turn signal reflector bowl + amber bulb
    amber_c = Vector((sx * 0.56, rear_y_b, 0.5 * (z_amber + z_max))) - n * 0.022
    _build_parabolic_bowl(housing, b2g(amber_c), aim_tail, min(0.032, z_span * 0.14), 0.030, mat_refl=3, mat_bezel=2, segs=16)
    gw.bm_lathe(housing, b2g(amber_c - n * 0.016), aim_tail,
                [(0.0, -0.008), (0.008, -0.004), (0.009, 0.007), (0.005, 0.015), (0.0, 0.017)], mat=1, segs=12)
    # 2. Middle-inboard clear reverse lamp bowl + clear chrome bulb tip
    rev_c = Vector((sx * 0.465, rear_y_b, 0.5 * (z_rev_lo + z_amber))) - n * 0.022
    _build_parabolic_bowl(housing, b2g(rev_c), aim_tail, min(0.030, z_span * 0.13), 0.028, mat_refl=3, mat_bezel=2, segs=16)
    # 3. Outboard middle + lower main ruby brake/tail dual bright-chrome parabolic bowls with ruby jewel bulb caps
    brake_hi_c = Vector((sx * 0.625, rear_y_b, 0.5 * (z_rev_lo + z_amber))) - n * 0.022
    _build_parabolic_bowl(housing, b2g(brake_hi_c), aim_tail, min(0.035, z_span * 0.145), 0.032, mat_refl=3, mat_bezel=2, segs=18)
    gw.bm_lathe(housing, b2g(brake_hi_c - n * 0.016), aim_tail,
                [(0.0, -0.008), (0.009, -0.004), (0.010, 0.008), (0.006, 0.016), (0.0, 0.018)], mat=0, segs=12)
    brake_lo_c = Vector((sx * 0.555, rear_y_b, z_min + 0.18 * z_span)) - n * 0.022
    _build_parabolic_bowl(housing, b2g(brake_lo_c), aim_tail, min(0.036, z_span * 0.145), 0.032, mat_refl=3, mat_bezel=2, segs=18)
    gw.bm_lathe(housing, b2g(brake_lo_c - n * 0.016), aim_tail,
                [(0.0, -0.008), (0.009, -0.004), (0.010, 0.008), (0.006, 0.016), (0.0, 0.018)], mat=0, segs=12)
    # Internal dark ABS chamber divider fins tucked inside housing
    div_z_gl = -rear_y_b - 0.032
    gw.bm_box(housing, (sx * 0.56, z_amber, div_z_gl), (0.28, 0.007, 0.044), mat=2)
    gw.bm_box(housing, (sx * 0.56, z_rev_lo, div_z_gl), (0.28, 0.007, 0.044), mat=2)
    gw.bm_box(housing, (sx * rev_x_split, 0.5 * (z_rev_lo + z_amber), div_z_gl), (0.007, z_amber - z_rev_lo, 0.044), mat=2)

    hmats = [mats["tail_back"], mats["amber"], mats["housing"], mats["reflector"]]
    gw.obj_from_bm(name + "_housing", housing, hmats, parent=root, smooth_angle=45.0, recalc=False)

    # Outer curved multi-element fluted Fresnel prism lens with dark rubber perimeter bezel & chamber divider lines
    inset_sheet(bm, 0.0035, 0.0035)
    boundary_vs = {v for v in bm.verts if v.is_boundary}
    for f in bm.faces:
        c = f.calc_center_median()
        ax = abs(c.x)
        if (any(v in boundary_vs for v in f.verts)
                or abs(c.z - z_amber) < 0.0065
                or (abs(c.z - z_rev_lo) < 0.0060 and ax < rev_x_split + 0.015)
                or (z_rev_lo <= c.z <= z_amber and abs(ax - rev_x_split) < 0.0065)):
            f.material_index = 3  # crisp dark molded bezel gasket & chamber divider mullions
        elif c.z > z_amber:
            f.material_index = 2  # fluted SAE amber upper turn-signal prism lens
        elif c.z > z_rev_lo and ax < rev_x_split:
            f.material_index = 1  # fluted clear reverse-lamp lens
        else:
            f.material_index = 0  # deep ruby-red brake/tail fluted prism lens
    _front_uv(bm, 0.14)
    lmats = [mats["tail_red"], mats["lens"], mats["tail_amber"], mats["housing"]]
    gw.obj_from_bm(name + "_lens", bm, lmats, parent=root, smooth_angle=48.0, recalc=False)


def finish_grille_surround(bm):
    """Recess and chamfer the twin vertical front grille surround cheeks cleanly flush inside the fascia bezel
    and below the radiator core support line so no proud upright tabs jut out past the headlamps or open hood lip."""
    n = _avg_normal(bm)
    y_cap = cf.RADIATOR_SUPPORT_TOP_Y + 0.005  # 0.705 m: flush with radiator support header & grille bezel
    y_blend = y_cap - 0.038
    # Measure lateral bounds of each cheek (left/right symmetric) so inboard & outboard edges chamfer smoothly back
    ax_vals = [abs(v.co.x) for v in bm.verts]
    ax_lo, ax_hi = min(ax_vals), max(ax_vals)
    ax_mid = 0.5 * (ax_lo + ax_hi)
    ax_half = max(1e-4, 0.5 * (ax_hi - ax_lo))
    for v in bm.verts:
        # 1. Recess entire cheek 9 mm behind the raw outer nose plane to sit flush inside headlamp/bumper fascia
        recess = 0.009
        # 2. Chamfer inboard & outboard vertical shoulders smoothly back another 7 mm into the grille & lamp bezels
        edge_t = min(1.0, abs(abs(v.co.x) - ax_mid) / ax_half)
        if edge_t > 0.55:
            s = (edge_t - 0.55) / 0.45
            recess += 0.007 * (s * s)
        # 3. Smoothly curve and lower the upper crown flush with the radiator support line (Blender Z = glTF Y)
        if v.co.z > y_blend:
            ty = min(1.0, (v.co.z - y_blend) / max(1e-4, 0.745 - y_blend))
            target_z = y_blend + (y_cap - y_blend) * (1.0 - (1.0 - ty) * (1.0 - ty))
            v.co.z = min(v.co.z, target_z)
            recess += 0.006 * (ty * ty)
        v.co -= n * recess
    bm.normal_update()


def build_grille(bm, mats, root):
    n = _avg_normal(bm)
    # Clamp the grille opening's top lip flush with the chamfered surround & radiator core support line
    y_cap = cf.RADIATOR_SUPPORT_TOP_Y + 0.005
    y_blend = y_cap - 0.035
    for v in bm.verts:
        if v.co.z > y_blend:
            ty = min(1.0, (v.co.z - y_blend) / max(1e-4, 0.748 - y_blend))
            v.co.z = min(v.co.z, y_blend + (y_cap - y_blend) * (1.0 - (1.0 - ty) * (1.0 - ty)))
    bm.normal_update()
    xs = [v.co.x for v in bm.verts]
    zs = [v.co.z for v in bm.verts]  # Blender Z = glTF Y (height)
    ys = [v.co.y for v in bm.verts]  # Blender Y = -glTF Z (front is max y)
    back = bm.copy()
    for v in back.verts:
        v.co -= n * 0.09
    for f in back.faces:
        f.material_index = 1  # the A/C condenser's fins, deep behind the bars
    res = bmesh.ops.extrude_edge_only(back, edges=[e for e in back.edges if e.is_boundary])
    for v in [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]:
        v.co += n * 0.09
    for f in [g for g in res["geom"] if isinstance(g, bmesh.types.BMFace)]:
        f.material_index = 0
    _front_uv(back, 0.05)
    gw.obj_from_bm("car_grille_opening", back, [mats["gap"], mats["condenser"]], parent=root, recalc=False)

    # Fit the actual sloped front plane of the grille opening (glTF z as a function of glTF y)
    # so the slats, egg-crate, and upper header sit flush inside the nose and cleanly below the radiator support.
    y_arr = np.array(zs, dtype=np.float64)
    z_arr = np.array([-y for y in ys], dtype=np.float64)
    slope_z, intercept_z = np.polyfit(y_arr, z_arr, 1)

    def front_z_at(y_val):
        return float(slope_z * y_val + intercept_z)

    x0, x1 = min(xs), max(xs)
    y_bot = min(zs) + 0.012
    y_top = min(max(zs) - 0.018, cf.RADIATOR_SUPPORT_TOP_Y - 0.008)
    y_mid = 0.5 * (y_bot + y_top)
    y_span = max(0.06, y_top - y_bot)
    tilt_rad = math.atan(slope_z)  # nose leans backward (+z glTF = -y Blender) as height (+y glTF = +z Blender) rises
    tilt_rot = Matrix.Rotation(tilt_rad, 3, "X")

    sl = gw.new_bm()
    for k in range(5):
        yy = y_bot + y_span * (0.12 + 0.19 * k)
        gw.bm_box(sl, (0.0, yy, front_z_at(yy) + 0.016), (x1 - x0 - 0.022, 0.0085, 0.018), bevel=0.0038, segs=3)
    # Egg-crate dividers seated behind the bars, tilted to match the sloped fascia so nothing sticks out above
    nd = int((x1 - x0) / 0.045)
    for k in range(1, nd):
        xx = x0 + (x1 - x0) * k / nd
        gw.bm_box(sl, (xx, y_mid, front_z_at(y_mid) + 0.032), (0.004, y_span * 0.84, 0.026), rot=tilt_rot)
    gw.bm_box(sl, (0.0, y_mid, front_z_at(y_mid) + 0.032), (x1 - x0 - 0.04, 0.004, 0.026), rot=tilt_rot)
    # Molded black upper radiator sight-shield / header cap seated flush below the radiator core support tie bar
    z_cap_front = front_z_at(y_top) + 0.014
    z_cap_back = cf.BAY_Z[0] + 0.010
    z_cap_len = max(0.05, z_cap_back - z_cap_front)
    gw.bm_box(sl, (0.0, y_top + 0.002, 0.5 * (z_cap_front + z_cap_back)), (x1 - x0 - 0.018, 0.005, z_cap_len), bevel=0.0015, segs=1)
    # Subtle chrome trim strip along the top bar
    y_bar_top = y_bot + y_span * 0.88
    gw.bm_box(sl, (0.0, y_bar_top + 0.0045, front_z_at(y_bar_top) + 0.011), (x1 - x0 - 0.032, 0.0016, 0.009), mat=1)
    gw.obj_from_bm("car_grille_slats", sl, [mats["trim"], mats["chrome"]], parent=root)

    # Center emblem: a chrome ring with an M (Meridian, invented), seated flush on the sloped grille center
    em_z = front_z_at(y_mid) + 0.002
    em = gw.new_bm()
    gw.bm_lathe(em, (0.0, y_mid, em_z), (0, 0, -1),
                [(0.034, 0.0), (0.036, 0.004), (0.032, 0.009), (0.026, 0.009), (0.024, 0.004), (0.0, 0.004)], segs=32)
    raised_text(em, "M", 0.040, (0.0, y_mid - 0.001, em_z - 0.0045), (-1, 0, 0), (0, 1, 0), height=0.002)
    gw.obj_from_bm("car_grille_emblem", em, [mats["chrome"]], parent=root)


# ---------------------------------------------------------------------------
# Small exterior parts
# ---------------------------------------------------------------------------
def build_mirror(mats, parent, side):
    """Sleek 1990s aerodynamic teardrop door mirror: slim beveled aero housing + optically pure silvered mirror glass."""
    sx = -1 if side == "l" else 1
    door = bpy.data.objects["car_door_skin_f" + side]
    xs = surface_hit([door], (sx * 2.0, 0.945, -0.76), (-sx, 0, 0))[0]
    cx, cy = xs + sx * 0.132, 1.046
    bm = gw.new_bm()

    # Lofted 1990s aerodynamic bullet/teardrop outer shell: sweeps back from a wind-cheating rounded nose (-0.795)
    # to a slim 5.5 mm beveled rear shroud lip (-0.686), gently tapering in height toward the outboard tip.
    n_ang = 32
    # Stations: (z_pos, half_w, half_h, x_shift_outboard, y_shift, mat_idx)
    stations = (
        (-0.802, 0.018, 0.010, -0.010, -0.002, 0),  # rounded aero nose tip
        (-0.792, 0.044, 0.026, -0.008, -0.001, 0),  # forward bullet curve
        (-0.774, 0.064, 0.038, -0.005, 0.000, 0),   # mid-front dome
        (-0.746, 0.076, 0.045, -0.002, 0.001, 0),   # widest aero shoulder
        (-0.712, 0.079, 0.046, 0.000, 0.000, 0),    # rear outer barrel
        (-0.692, 0.078, 0.045, 0.000, 0.000, 0),    # slim outer bevel chamfer
        (-0.686, 0.075, 0.042, 0.000, 0.000, 0),    # crisp rear bezel lip apex
        (-0.688, 0.069, 0.037, 0.000, 0.000, 1),    # recessed inner bezel lip
        (-0.722, 0.067, 0.036, 0.000, 0.000, 1),    # deep recessed dark mirror cup wall (clears tilted glass cleanly!)
    )

    def _ring_pt(st, ang):
        zp, hw_s, hh_s, dx_s, dy_s, _ = st
        ca, sa = math.cos(ang), math.sin(ang)
        # Squircle profile (p=2.7) with natural 1990s aerodynamic outboard taper (slimmer on the outboard side)
        sc_x = math.copysign(abs(ca) ** 0.74, ca)
        sc_y = math.copysign(abs(sa) ** 0.74, sa)
        out_t = max(0.0, sc_x * sx)  # 0 inboard -> 1 outboard
        taper_y = 1.0 - 0.14 * out_t
        # Subtle swept-back outboard curve along Z so the mirror hugs the 1990s fender airflow
        z_sweep = 0.007 * (out_t ** 1.4)
        px = cx + sx * dx_s + sc_x * hw_s
        py = cy + dy_s + sc_y * hh_s * taper_y + 0.003 * out_t
        pz = zp + z_sweep
        return V((px, py, pz))

    rings = []
    for st in stations:
        rings.append([bm.verts.new(_ring_pt(st, 2.0 * math.pi * k / n_ang)) for k in range(n_ang)])
    shell_faces = []
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        mi = stations[i + 1][5]
        for k in range(n_ang):
            k1 = (k + 1) % n_ang
            f = bm.faces.new((r0[k], r0[k1], r1[k1], r1[k]))
            f.material_index = mi
            shell_faces.append(f)
    # Cap front nose dome & deep dark inner recessed cup backplate (strictly behind mirror glass!)
    nose_c = bm.verts.new(V((cx - sx * 0.012, cy - 0.002, -0.806)))
    cup_c = bm.verts.new(V((cx, cy, -0.725)))
    for k in range(n_ang):
        k1 = (k + 1) % n_ang
        fn = bm.faces.new((nose_c, rings[0][k1], rings[0][k]))
        fn.material_index = 0
        shell_faces.append(fn)
        fc = bm.faces.new((cup_c, rings[-1][k], rings[-1][k1]))
        fc.material_index = 1
        shell_faces.append(fc)
    bmesh.ops.recalc_face_normals(bm, faces=shell_faces)

    # Sleek swept mounting stalk & slim triangular A-pillar gusset sail
    stalk_pts = [
        (xs + sx * 0.002, 1.016, -0.752),
        (xs + sx * 0.036, 1.024, -0.746),
        (xs + sx * 0.068, 1.032, -0.740),
    ]
    gw.bm_tube(bm, stalk_pts, 0.0140, mat=0, segs=14)
    car_interior.rbox(bm, (xs + sx * 0.014, 1.016, -0.754), (0.016, 0.018, 0.032), 0.008, mat=0, flat=(1, 1, 2))
    sail = [(xs + sx * 0.003, 0.980, -0.832), (xs + sx * 0.003, 0.980, -0.692), (xs - sx * 0.009, 1.080, -0.802)]
    car_interior.flat_poly(bm, sail, 0, toward=(sx, 0.2, 0.0))

    # Optically pure detached front mirror glass sheet nested cleanly inside the slim beveled aero shroud
    # with generous clearance in front of the recessed dark cup (-0.725) and behind the bezel lip (-0.686).
    gl = gw.new_bm()
    uvl = gl.loops.layers.uv.verify()
    # Aimed so the driver eye catches bright overcast Michigan sky across the upper two-thirds and road/treeline horizon below
    aim_rot = car_interior.rot_y(-sx * 10.5) @ car_interior.rot_x(-7.6)
    center_g = Vector((cx, cy, -0.698))
    hw_m, hh_m = 0.062, 0.0315
    nx_m, ny_m = 10, 6
    grid_v = []
    for iy in range(ny_m + 1):
        v_t = iy / float(ny_m)
        ly = (v_t - 0.5) * 2.0 * hh_m
        row = []
        for ix in range(nx_m + 1):
            u_t = ix / float(nx_m)
            lx = (u_t - 0.5) * 2.0 * hw_m
            # Rounded squircle perimeter matching the slim aero shroud aperture with zero bezel clipping
            nx_u = lx / hw_m
            ny_u = ly / hh_m
            r_sq = (abs(nx_u) ** 2.7 + abs(ny_u) ** 2.7) ** (1.0 / 2.7)
            if r_sq > 1.0:
                lx /= r_sq
                ly_c = ly / r_sq
            else:
                ly_c = ly
            out_m = max(0.0, (lx / hw_m) * sx)
            ly_t = ly_c * (1.0 - 0.13 * out_m) + 0.0025 * out_m
            # True subtle automotive convex crown (1.1 mm) sweeping smoothly across sky and horizon treeline
            rn2 = (lx / hw_m) ** 2 + (ly_c / hh_m) ** 2
            lz = 0.0011 * max(0.0, 1.0 - 0.55 * rn2) + 0.005 * (out_m ** 1.4)
            w_pt = center_g + aim_rot @ Vector((lx, ly_t, lz))
            row.append((gl.verts.new(V(tuple(w_pt))), u_t, v_t))
        grid_v.append(row)
    for iy in range(ny_m):
        for ix in range(nx_m):
            (v00, u00, t00) = grid_v[iy][ix]
            (v10, u10, t10) = grid_v[iy][ix + 1]
            (v11, u11, t11) = grid_v[iy + 1][ix + 1]
            (v01, u01, t01) = grid_v[iy + 1][ix]
            f = gl.faces.new((v00, v10, v11, v01))
            f.material_index = 0
            for lp, (uu, vv) in zip(f.loops, ((u00, t00), (u10, t10), (u11, t11), (u01, t01))):
                lp[uvl].uv = (uu if sx < 0 else 1.0 - uu, vv)
    gl.normal_update()
    o1 = gw.obj_from_bm("car_mirror_" + side, bm, [mats["trim"], mats["gap"]], parent=parent, smooth_angle=48.0)
    o2 = gw.obj_from_bm("car_mirror_glass_" + side, gl, [mats["mirror"]], parent=parent, smooth_angle=35.0, recalc=False)
    return [o1, o2]


def build_handle(mats, parent, name, z, door, lock=False):
    sx = -1 if "l" in name[-1] else 1
    xs = surface_hit([door], (sx * 2.0, 0.872, z), (-sx, 0, 0))[0]
    bm = gw.new_bm()
    car_interior.rbox(bm, (xs + sx * 0.006, 0.872, z), (0.012, 0.018, 0.062), 0.008, mat=0, flat=(1, 1, 4))
    rec = gw.new_bm()
    car_interior.rbox(rec, (xs - sx * 0.002, 0.872, z), (0.006, 0.026, 0.068), 0.006, mat=0)
    objs = [gw.obj_from_bm(name, bm, [mats["trim"]], parent=parent),
            gw.obj_from_bm(name + "_recess", rec, [mats["gap"]], parent=parent)]
    if lock:
        lk = gw.new_bm()
        gw.bm_cyl(lk, (xs, 0.872, z + 0.075), (xs + sx * 0.008, 0.872, z + 0.075), 0.009, segs=16)
        objs.append(gw.obj_from_bm(name + "_lock", lk, [mats["chrome"]], parent=parent))
    return objs


def build_wipers(objs, mats, root):
    """Louvered black cowl vent grille, twin washer nozzles, and dual articulated black-steel windshield wipers."""
    cowl_objs = [objs["cowl"]]
    ws_objs = [objs["glass_windshield"]]

    def hit_down(targets, x, z, fallback_y):
        p = surface_hit(targets, (x, 2.0, z), (0, -1, 0))
        return p if p is not None else (x, fallback_y, z)

    # 1. Louvered cowl vent grille slats + twin molded windshield washer nozzles seated flush on the cowl
    cbm = gw.new_bm()
    for bank_x0, bank_x1 in ((-0.54, -0.06), (0.06, 0.54)):
        n_slats = 16
        for k in range(n_slats):
            sx_ = bank_x0 + (bank_x1 - bank_x0) * (k + 0.5) / n_slats
            p_f = hit_down(cowl_objs, sx_, -0.942, 0.916)
            p_b = hit_down(cowl_objs, sx_, -0.908, 0.946)
            mid = (sx_, 0.5 * (p_f[1] + p_b[1]) + 0.0025, 0.5 * (p_f[2] + p_b[2]))
            slat_len = math.hypot(p_b[1] - p_f[1], p_b[2] - p_f[2])
            pitch = math.atan2(p_b[1] - p_f[1], p_b[2] - p_f[2])
            gw.bm_box(cbm, mid, (0.006, 0.0045, slat_len * 0.88), mat=0,
                      rot=Matrix.Rotation(pitch, 3, "X"))
    # Twin low-profile black plastic washer spray nozzles centered in front of driver & passenger sweep fans
    for nx in (-0.30, 0.28):
        pn = hit_down(cowl_objs, nx, -0.928, 0.930)
        gw.bm_box(cbm, (pn[0], pn[1] + 0.005, pn[2]), (0.018, 0.010, 0.022), mat=0, bevel=0.0025, segs=1)
        gw.bm_cyl(cbm, (pn[0], pn[1] + 0.006, pn[2] + 0.004), (pn[0], pn[1] + 0.009, pn[2] + 0.013), 0.0025, mat=1, segs=8)
    gw.obj_from_bm("car_cowl_louvers", cbm, [mats["trim"], mats["gap"]], parent=root, smooth_angle=40.0)

    # 2. Dual black-steel articulated windshield wiper arms & rubber blades parked cleanly along the lower frit band
    # (kept below y ~ 1.005 so they sit cleanly along the cowl edge and never obstruct the seated driver's road view)
    bm = gw.new_bm()
    specs = (
        (-0.35, -0.922, -0.42, 0.06, -0.848, -0.838),  # driver wiper: pivot x, z, blade x0, x1, z0, z1
        (0.13, -0.922, 0.12, 0.56, -0.848, -0.866),    # passenger wiper: curved slightly down toward right corner
    )
    for px, pz, bx0, bx1, bz0, bz1 in specs:
        p_cowl = hit_down(cowl_objs, px, pz, 0.932)
        # Splined black spindle nut + tapered pivot cap rising from cowl
        piv_top = (p_cowl[0], p_cowl[1] + 0.020, p_cowl[2])
        gw.bm_cyl(bm, (p_cowl[0], p_cowl[1] - 0.004, p_cowl[2]), piv_top, 0.0115, mat=0, segs=14, radius2=0.0095)
        gw.bm_cyl(bm, piv_top, (piv_top[0], piv_top[1] + 0.005, piv_top[2]), 0.0075, mat=1, segs=12)

        # Sample points along the curved windshield glass surface for the rubber squeegee lip & steel bridge
        n_seg = 10
        glass_pts = []
        for k in range(n_seg + 1):
            t = k / n_seg
            gx = bx0 + (bx1 - bx0) * t
            gz = bz0 + (bz1 - bz0) * t - 0.008 * math.sin(math.pi * t)
            gp = hit_down(ws_objs, gx, gz, 0.975)
            glass_pts.append(gp)

        # Mid-blade J-hook attachment point
        mid_gp = glass_pts[n_seg // 2]
        # Dogleg elbow halfway from pivot to blade center
        elbow_x = px + 0.52 * (mid_gp[0] - px)
        elbow_z = pz + 0.45 * (mid_gp[2] - pz)
        elbow_g = hit_down(ws_objs, elbow_x, max(-0.895, elbow_z), p_cowl[1] + 0.025)
        elbow_pt = (elbow_x, max(piv_top[1] + 0.008, elbow_g[1] + 0.022), elbow_z)
        hook_pt = (mid_gp[0], mid_gp[1] + 0.020, mid_gp[2] - 0.006)

        # Hinged cast-steel head + stamped flat-steel wiper arm (pivot -> dogleg elbow -> J-hook clip)
        arm_head = (px + 0.045, piv_top[1] + 0.005, pz + 0.016)
        gw.bm_tube(bm, [piv_top, arm_head], 0.0075, mat=0, segs=8)
        gw.bm_tube(bm, [arm_head, elbow_pt, hook_pt], 0.0048, mat=0, segs=8)
        # J-hook clip housing at center of blade
        gw.bm_box(bm, (mid_gp[0], mid_gp[1] + 0.017, mid_gp[2] - 0.004), (0.026, 0.011, 0.012), mat=0, bevel=0.002, segs=1)

        # Flexible black EPDM rubber squeegee blade resting dead flush on outer windshield glass (+3 mm normal lift)
        sq_pts = [(p[0], p[1] + 0.0035, p[2] - 0.002) for p in glass_pts]
        gw.bm_tube(bm, sq_pts, 0.0032, mat=1, segs=6)

        # Articulated 1990s steel-bridge wiper superstructure: arched primary spine + 2 secondary yoke bridges + 4 claws
        spine_pts = []
        for k, p in enumerate(glass_pts):
            t = k / n_seg
            arch = 0.007 + 0.010 * math.sin(math.pi * t)
            spine_pts.append((p[0], p[1] + arch, p[2] - 0.004))
        gw.bm_tube(bm, spine_pts[1:-1], 0.0034, mat=0, segs=6)
        for i0, i1 in ((0, 4), (6, n_seg)):
            sub_pts = []
            for k in range(i0, i1 + 1):
                tt = (k - i0) / max(1, i1 - i0)
                p = glass_pts[k]
                sub_pts.append((p[0], p[1] + 0.005 + 0.005 * math.sin(math.pi * tt), p[2] - 0.003))
            gw.bm_tube(bm, sub_pts, 0.0024, mat=0, segs=6)
        # Grip claws connecting bridge tips down onto rubber squeegee rail
        for ci in (0, 3, 7, n_seg):
            p = glass_pts[ci]
            gw.bm_cyl(bm, (p[0], p[1] + 0.003, p[2] - 0.002), (p[0], p[1] + 0.009, p[2] - 0.004), 0.0022, mat=0, segs=6)

    gw.obj_from_bm("car_wipers", bm, [mats["trim"], mats["rubber"]], parent=root, smooth_angle=45.0)


def raised_text(bm, s, size, origin, u, v, height=0.002):
    faces = car_interior.text_mesh(bm, s, size, origin, u, v, 0, lift=0.0)
    n = Vector(gw.g2b(*Vector(u).cross(Vector(v)).normalized()))
    res = bmesh.ops.extrude_face_region(bm, geom=faces)
    bmesh.ops.translate(bm, vec=n * height, verts=[g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)])


def surface_hit(objs, origin, direction):
    """First hit (glTF point) of a ray against the given objects, all in car-local space."""
    from mathutils.bvhtree import BVHTree

    best = None
    o, d = V(origin), V(direction).normalized()
    for ob in objs:
        me = ob.data
        mw = ob.matrix_world
        tree = BVHTree.FromPolygons([mw @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
        hit = tree.ray_cast(o, d)
        if hit[0] is not None and (best is None or hit[3] < best[1]):
            best = (hit[0], hit[3])
    return b2g(best[0]) if best else None


def build_badges(objs, mats, root):
    bm = gw.new_bm()
    lid = [objs["trunk"]]
    for word, x in (("ALDER", 0.25), ("MERIDIAN", -0.22)):
        p = surface_hit(lid, (x, 0.862, 3.0), (0, 0, -1))
        raised_text(bm, word, 0.028, (p[0], p[1], p[2] + 0.0005), (1, 0, 0), (0, 0.95, 0.31))
    # Small chrome trunk keyhole cylinder centered above the license plate
    p_lock = surface_hit([objs["trunk"], objs["body"]], (0.0, 0.862, 3.0), (0, 0, -1))
    if p_lock is not None:
        gw.bm_lathe(bm, (0.0, p_lock[1], p_lock[2] - 0.002), (0, 0, 1),
                    [(0.012, 0.0), (0.012, 0.004), (0.010, 0.006), (0.007, 0.006), (0.007, 0.004), (0.0, 0.004)], segs=18)
        gw.bm_box(bm, (0.0, p_lock[1], p_lock[2] + 0.0045), (0.0018, 0.0075, 0.002), mat=1)
    gw.obj_from_bm("car_badges", bm, [mats["chrome"], mats["gap"]], parent=root)

    # Rear embossed 1997 Michigan license plate (12" x 6" = 0.305 m x 0.152 m), dealer frame, Phillips screws, and plate lamps
    rear_targets = [objs["body"], objs["trunk"]]
    yc = 0.732
    p_mid = surface_hit(rear_targets, (0.0, yc, 3.0), (0, 0, -1))
    p_top = surface_hit(rear_targets, (0.0, yc + 0.065, 3.0), (0, 0, -1))
    p_bot = surface_hit(rear_targets, (0.0, yc - 0.065, 3.0), (0, 0, -1))
    # Compute exact local tangent frame aligned to the trunk rear fascia so the plate sits flush with zero clipping
    up_v = Vector((0.0, p_top[1] - p_bot[1], p_top[2] - p_bot[2])).normalized()
    right_v = Vector((1.0, 0.0, 0.0))
    out_v = right_v.cross(up_v).normalized()
    if out_v.z < 0:
        out_v = -out_v
    orig = Vector((0.0, yc, p_mid[2])) + out_v * 0.005

    def pl_pt(u_m, v_m, n_m):
        q = orig + right_v * u_m + up_v * v_m + out_v * n_m
        return (q.x, q.y, q.z)

    pw, ph = 0.1525, 0.0762  # half-width (305 mm total) and half-height (152.4 mm total)
    pl = gw.new_bm()
    uvl = pl.loops.layers.uv.verify()

    # Stamped aluminum plate face (mat 0: gw_car_plate with embossed 1997 Michigan texture)
    v_bl = pl.verts.new(V(pl_pt(-pw, -ph, 0.0022)))
    v_br = pl.verts.new(V(pl_pt(pw, -ph, 0.0022)))
    v_tr = pl.verts.new(V(pl_pt(pw, ph, 0.0022)))
    v_tl = pl.verts.new(V(pl_pt(-pw, ph, 0.0022)))
    f_front = pl.faces.new((v_bl, v_br, v_tr, v_tl))
    f_front.material_index = 0
    for lp, uv_co in zip(f_front.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
        lp[uvl].uv = uv_co
    gw.keep_winding(pl, [f_front])
    # Backing sheet thickness behind the aluminum face (mat 1: trim black)
    b_bl = pl.verts.new(V(pl_pt(-pw, -ph, -0.002)))
    b_br = pl.verts.new(V(pl_pt(pw, -ph, -0.002)))
    b_tr = pl.verts.new(V(pl_pt(pw, ph, -0.002)))
    b_tl = pl.verts.new(V(pl_pt(-pw, ph, -0.002)))
    for quad in ((b_bl, b_br, v_br, v_bl), (b_br, b_tr, v_tr, v_br), (b_tr, b_tl, v_tl, v_tr),
                 (b_tl, b_bl, v_bl, v_tl), (b_tl, b_tr, b_br, b_bl)):
        fc = pl.faces.new(quad)
        fc.material_index = 1

    # Satin-black molded plastic dealer frame wrapping all 4 edges (never obscuring MICHIGAN or GREAT LAKES)
    tilt_x = math.atan2(out_v.y, out_v.z)
    f_rot = Matrix.Rotation(-tilt_x, 3, "X")
    fw_side = 0.0075
    fw_top = 0.0075
    fw_bot = 0.0110
    gw.bm_box(pl, pl_pt(0.0, ph + fw_top * 0.35, 0.0022), (pw * 2 + fw_side * 2, fw_top, 0.0075), mat=1, bevel=0.0018, segs=1, rot=f_rot)
    gw.bm_box(pl, pl_pt(0.0, -ph - fw_bot * 0.35, 0.0022), (pw * 2 + fw_side * 2, fw_bot, 0.0075), mat=1, bevel=0.0018, segs=1, rot=f_rot)
    for s in (-1, 1):
        gw.bm_box(pl, pl_pt(s * (pw + fw_side * 0.35), 0.0, 0.0022), (fw_side, ph * 2 + fw_top + fw_bot * 0.7, 0.0075),
                  mat=1, bevel=0.0018, segs=1, rot=f_rot)

    # Two chrome Phillips-head mounting screws seated in the upper plate mounting slots
    for sx_bolt in (-0.087, 0.087):
        by_bolt = ph - 0.0225
        gw.bm_lathe(pl, pl_pt(sx_bolt, by_bolt, 0.0022), (out_v.x, out_v.y, out_v.z),
                    [(0.0052, 0.0), (0.0052, 0.0020), (0.0044, 0.0034), (0.0022, 0.0040), (0.0, 0.0041)], mat=2, segs=14)
        # Crossed Phillips recess slots on screw head
        gw.bm_box(pl, pl_pt(sx_bolt, by_bolt, 0.0061), (0.0054, 0.0011, 0.0008), mat=3, rot=f_rot)
        gw.bm_box(pl, pl_pt(sx_bolt, by_bolt, 0.0061), (0.0011, 0.0054, 0.0008), mat=3, rot=f_rot)

    # Twin recessed license-plate lamp hoods + frosted diffusers tucked right above the upper plate edge
    for lx in (-0.068, 0.068):
        gw.bm_box(pl, pl_pt(lx, ph + 0.019, 0.007), (0.036, 0.012, 0.018), mat=1, bevel=0.0025, segs=1, rot=f_rot)
        gw.bm_box(pl, pl_pt(lx, ph + 0.013, 0.009), (0.026, 0.003, 0.011), mat=4, rot=f_rot)

    gw.obj_from_bm("car_plate", pl, [mats["plate"], mats["trim"], mats["chrome"], mats["gap"], mats["plate_lamp"]],
                   parent=root, smooth_angle=40.0, recalc=False)


# ---------------------------------------------------------------------------
# Wheels, wheel houses, underbody
# ---------------------------------------------------------------------------
def _add_alloy_spoke(bm, sx, angle, x_hub, x_rim, r_hub, r_rim, mat_face, mat_side):
    """Sculpted tapered 1990s OEM cast-aluminum wheel spoke with chamfered machined front face & recessed cast flanks."""
    # 7 radial stations from hub collar to stepped outer rim lip, with sturdy 1990s OEM Detroit proportions & Y-flares
    stations = (
        (0.00, 0.0265, 0.0215, 0.0000),
        (0.14, 0.0228, 0.0180, 0.0028),
        (0.35, 0.0200, 0.0155, 0.0050),
        (0.60, 0.0185, 0.0142, 0.0058),
        (0.82, 0.0195, 0.0152, 0.0042),
        (0.93, 0.0235, 0.0188, 0.0018),
        (1.00, 0.0275, 0.0222, 0.0000),
    )
    ca, sa = math.cos(angle), math.sin(angle)
    # Local radial unit vector (y, z) and tangential unit vector (y, z) in glTF space
    # Rad: (0, sin a, cos a); Tan: (0, cos a, -sin a)
    rings = []
    for t, hw_back, hw_front, crown in stations:
        r = r_hub + (r_rim - r_hub) * t
        # Graceful deep-dish curve from recessed hub outward to outer rim lip
        dish = t ** 0.85
        xf = x_hub + (x_rim - x_hub) * dish + crown * 0.35
        xb = xf - (0.0175 - 0.0035 * t)
        # 6-point chamfered cross-section: center ridge front -> front-right -> side-right -> back-right -> back-left -> side-left -> front-left
        sec = (
            (xf + 0.0020, 0.0),          # 0: subtle machined center crown
            (xf, hw_front),              # 1: machined front-right bevel edge
            (xf - 0.0045, hw_back),      # 2: cast flank right
            (xb, hw_back * 0.78),        # 3: back right
            (xb, -hw_back * 0.78),       # 4: back left
            (xf - 0.0045, -hw_back),     # 5: cast flank left
            (xf, -hw_front),             # 6: machined front-left bevel edge
        )
        ring = []
        for x_off, w_tan in sec:
            py = r * sa + w_tan * ca
            pz = r * ca - w_tan * sa
            ring.append(bm.verts.new(gw.g2b(sx * x_off, py, pz)))
        rings.append(ring)

    n_sec = len(rings[0])
    spoke_faces = []
    uv = bm.loops.layers.uv.verify()
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(n_sec):
            k1 = (k + 1) % n_sec
            quad = (r0[k], r0[k1], r1[k1], r1[k]) if sx > 0 else (r0[k1], r0[k], r1[k], r1[k1])
            f = bm.faces.new(quad)
            # Front crown + bevel edges (k in 0, 6) get bright brushed alloy; cast recessed flanks get dark brake-dust alloy
            f.material_index = mat_face if k in (0, 6) else mat_side
            f.smooth = (k in (0, 6))
            for lp in f.loops:
                lp[uv].uv = (lp.vert.co.y * 5.0, lp.vert.co.z * 5.0)
            spoke_faces.append(f)
    # Cap both ends so normals recalc cleanly
    for ring, rev in ((rings[0], sx > 0), (rings[-1], sx < 0)):
        fc = bm.faces.new(ring[::-1] if rev else ring)
        fc.material_index = mat_side
        spoke_faces.append(fc)
    bmesh.ops.recalc_face_normals(bm, faces=spoke_faces)


def _add_brake_caliper(bm, sx, r_rotor, x_rotor_mid, angle_rad, mat_cal, mat_steel):
    """Cast-iron floating brake caliper straddling the outer rotor edge with guide pins & pad ears."""
    # Place caliper centered on angle_rad in the wheel (y, z) plane: y = r * sin(a), z = r * cos(a)
    # Build in local (x, rad, tan) then map to glTF (sx * x, rad*sin + tan*cos, rad*cos - tan*sin)
    ca, sa = math.cos(angle_rad), math.sin(angle_rad)

    def map_pt(x_l, r_l, t_l):
        return (sx * x_l, r_l * sa + t_l * ca, r_l * ca - t_l * sa)

    def local_box(x_c, r_c, t_c, dx, dr, dt, mat):
        # 8 corners of a chamfered caliper block mapped cleanly into wheel-local glTF space
        hx, hr, ht = dx * 0.5, dr * 0.5, dt * 0.5
        corners = [
            map_pt(x_c + ix * hx, r_c + ir * hr, t_c + it * ht)
            for ix in (-1, 1) for ir in (-1, 1) for it in (-1, 1)
        ]
        vs = [bm.verts.new(gw.g2b(*p)) for p in corners]
        # 6 faces of cube (indices: ix in {0,4}, ir in {0,2}, it in {0,1})
        quads = (
            (0, 1, 3, 2), (4, 6, 7, 5),
            (0, 4, 5, 1), (2, 3, 7, 6),
            (0, 2, 6, 4), (1, 5, 7, 3),
        )
        faces = []
        for q in quads:
            f = bm.faces.new([vs[i] for i in q])
            f.material_index = mat
            faces.append(f)
        bmesh.ops.recalc_face_normals(bm, faces=faces)

    # Outer bridge straddling the rotor top edge (staying strictly inside r <= r_rotor + 0.015 so zero barrel clip)
    local_box(x_rotor_mid + 0.004, r_rotor + 0.004, 0.0, 0.048, 0.022, 0.096, mat_cal)
    # Outboard cast claw face visible directly through the 5-spoke wheel cutouts
    local_box(x_rotor_mid + 0.022, r_rotor - 0.016, 0.0, 0.016, 0.044, 0.092, mat_cal)
    # Sculpted outer rib & twin pad-window fingers on the visible face
    local_box(x_rotor_mid + 0.028, r_rotor - 0.014, -0.026, 0.008, 0.036, 0.024, mat_cal)
    local_box(x_rotor_mid + 0.028, r_rotor - 0.014, 0.026, 0.008, 0.036, 0.024, mat_cal)
    # Inboard hydraulic piston cylinder housing
    local_box(x_rotor_mid - 0.026, r_rotor - 0.018, 0.0, 0.030, 0.046, 0.072, mat_cal)
    # Brake pad backing plates peeking cleanly inside the caliper window
    local_box(x_rotor_mid + 0.013, r_rotor - 0.018, 0.0, 0.005, 0.032, 0.078, mat_steel)
    # Guide pin bolts at upper & lower caliper ears
    for dt_ear in (-0.046, 0.046):
        p0 = map_pt(x_rotor_mid - 0.018, r_rotor - 0.024, dt_ear)
        p1 = map_pt(x_rotor_mid + 0.024, r_rotor - 0.024, dt_ear)
        gw.bm_cyl(bm, p0, p1, 0.0065, mat=mat_steel, segs=8)


def build_wheels(mats, root):
    out = []
    for i, (x, y, z) in enumerate(cf.axle_points()):
        sx = -1 if x < 0 else 1
        is_front = i < 2
        tag = ["fl", "fr", "rl", "rr"][i]
        grp = gw.empty("car_wheel_" + tag, (x, y, z), root)
        hw = cf.TIRE_WIDTH / 2
        R, rim = cf.TIRE_RADIUS + 0.002, 0.1905  # true 15-inch alloy rim radius (381 mm diameter)

        # 1. Upgraded weathered radial tire with rim-protector flange, rounded sidewall shoulder & arc-length UVs
        prof_in_sw = [
            (rim - 0.002, -hw + 0.014),
            (rim + 0.008, -hw + 0.001),
            (rim + 0.022, -hw - 0.007),
            (R - 0.052, -hw - 0.011),
            (R - 0.020, -hw - 0.002),
            (R - 0.005, -hw + 0.015),
        ]
        prof_tread = []
        for gx in (-0.060, -0.020, 0.020, 0.060):  # tread with four circumferential rain grooves
            prof_tread += [(R, gx - 0.011), (R - 0.0052, gx - 0.0055), (R - 0.0052, gx + 0.0055), (R, gx + 0.011)]
        prof_out_sw = [
            (R - 0.005, hw - 0.015),
            (R - 0.020, hw + 0.002),
            (R - 0.052, hw + 0.011),
            (rim + 0.022, hw + 0.007),
            (rim + 0.008, hw - 0.001),
            (rim - 0.002, hw - 0.014),
        ]
        # Map each profile vertex to v in [0, 1]: 0..0.25 inboard sidewall, 0.25..0.75 tread, 0.75..1.0 outboard sidewall
        prof_raw = prof_in_sw + prof_tread + prof_out_sw
        v_coords = []
        for r_p, x_p in prof_in_sw:
            v_coords.append(0.25 * max(0.0, min(1.0, (r_p - rim) / max(1e-6, (R - 0.005) - rim))))
        for _, x_p in prof_tread:
            v_coords.append(0.25 + 0.50 * max(0.0, min(1.0, (x_p + (hw - 0.015)) / (2.0 * (hw - 0.015)))))
        for r_p, x_p in prof_out_sw:
            v_coords.append(0.75 + 0.25 * max(0.0, min(1.0, ((R - 0.005) - r_p) / max(1e-6, (R - 0.005) - rim))))

        prof = [(r_p, t_p * sx) for r_p, t_p in prof_raw]
        v_ordered = list(v_coords)
        if sx < 0:
            prof = prof[::-1]
            v_ordered = v_ordered[::-1]

        tb = gw.new_bm()
        segs_t = 128
        gw.bm_lathe(tb, (0, 0, 0), (1, 0, 0), prof, segs=segs_t, uv_scale=1.0)
        # Tag each lathed vertex with its exact profile v coordinate before flattening contact patch
        v_layer = tb.verts.layers.float.new("prof_v")
        all_verts = list(tb.verts)
        for idx_v, vert in enumerate(all_verts):
            ring_i = min(len(v_ordered) - 1, idx_v // segs_t)
            vert[v_layer] = v_ordered[ring_i]
        # C1-continuous weighted radial tire contact patch: smoothly blends both tread ribs and recessed rain grooves
        # tangent to the concrete floor (z_floor = -y - 0.0018, zero hover gap, zero polygonal flat-step kink, and
        # zero scalloped rain-groove notches along the bottom contact line), with a gentle smooth sidewall bulge.
        z_floor = -y - 0.0018
        h_fillet = 0.030
        for v in tb.verts:
            # Inside the bottom contact footprint, smoothly lift recessed rain-groove bottoms onto the outer tread
            # radius before applying the C1 floor fillet so grooves never leave small arched notches on the floor.
            if v.co.z < -y + 0.038 and abs(v.co.x) < hw - 0.016:
                r_cur = math.hypot(v.co.y, v.co.z)
                if r_cur > R - 0.008 and r_cur < R - 0.0005:
                    tg = max(0.0, min(1.0, ((-y + 0.038) - v.co.z) / 0.032))
                    tg_s = tg * tg * (3.0 - 2.0 * tg)
                    scale_r = (r_cur * (1.0 - tg_s) + R * tg_s) / max(1e-6, r_cur)
                    v.co.y *= scale_r
                    v.co.z *= scale_r
            dz = v.co.z - z_floor
            if dz <= 0.0:
                v.co.z = z_floor
            elif dz < h_fillet:
                t = dz / h_fillet
                # Hermite C1 fillet: p(0)=0, p'(0)=0, p(1)=1, p'(1)=1 so the arc meets the floor seamlessly
                v.co.z = z_floor + h_fillet * (t * t * (2.0 - t))
            if v.co.z < -y + 0.036 and abs(v.co.x) > hw * 0.72:
                fy = abs(v.co.y)
                tz = max(0.0, min(1.0, 1.0 - (v.co.z - z_floor) / 0.036))
                ty = max(0.0, min(1.0, 1.0 - fy / 0.145))
                tz_s = tz * tz * (3.0 - 2.0 * tz)
                ty_s = ty * ty * (3.0 - 2.0 * ty)
                v.co.x += math.copysign(0.0018 * tz_s * ty_s, v.co.x)
        uvl = tb.loops.layers.uv.verify()
        for f in tb.faces:
            angs = [math.atan2(lp.vert.co.z, -lp.vert.co.y) for lp in f.loops]
            ref = angs[0]
            for lp, an in zip(f.loops, angs):
                an += 2 * math.pi * round((ref - an) / (2 * math.pi))
                lp[uvl].uv = (an / (2 * math.pi), lp.vert[v_layer])
        out.append(gw.obj_from_bm("car_tire_" + tag, tb, [mats["tire"]], parent=grp, smooth_angle=48.0))

        # 2. Deep-dished 15-inch 5-spoke brushed-aluminum alloy wheel (TRUE open windows looking through to brakes!)
        wb = gw.new_bm()
        # Stepped bright machined outer alloy rim lip (mat 1: alloy_lip)
        lip_prof = [
            (rim + 0.005, hw - 0.015),
            (rim + 0.008, hw - 0.005),
            (rim - 0.003, hw - 0.004),
            (rim - 0.011, hw - 0.014),
            (rim - 0.017, hw - 0.022),
            (rim - 0.020, hw - 0.030),
        ]
        gw.bm_lathe(wb, (0, 0, 0), (sx, 0, 0), lip_prof, mat=1, segs=56, uv_scale=4.0)
        # Dark brake-dust inner wheel barrel (mat 2: alloy_barrel), completely OPEN inside r < 0.1685 m
        barrel_prof = [
            (rim - 0.020, hw - 0.030),
            (rim - 0.022, hw - 0.062),
            (rim - 0.022, -hw + 0.024),
            (rim + 0.004, -hw + 0.012),
            (rim - 0.014, -hw + 0.010),
            (rim - 0.018, -hw + 0.026),
            (rim - 0.018, hw - 0.030),
        ]
        gw.bm_lathe(wb, (0, 0, 0), (sx, 0, 0), barrel_prof, mat=2, segs=56, uv_scale=4.0)

        # Recessed 5-lug center hub boss (mat 0: brushed alloy face, mat 2: dark recessed lug bowl & seam groove)
        hub_x = hw - 0.032  # 0.0605 m
        hub_prof = [
            (0.072, hub_x - 0.014),
            (0.072, hub_x - 0.002),
            (0.066, hub_x + 0.002),
            (0.061, hub_x - 0.006),
            (0.035, hub_x - 0.008),
            (0.032, hub_x + 0.002),
            (0.028, hub_x + 0.005),
            (0.0, hub_x + 0.007),
        ]
        gw.bm_lathe(wb, (0, 0, 0), (sx, 0, 0), hub_prof, mat=0, segs=40, uv_scale=5.0)
        # Back closure of center hub meeting the brake rotor mounting face cleanly
        gw.bm_lathe(wb, (0, 0, 0), (sx, 0, 0), [(0.0, hub_x - 0.026), (0.072, hub_x - 0.026), (0.072, hub_x - 0.014)],
                    mat=2, segs=32, uv_scale=4.0)
        # Hairline dark seam ring around the removable center cap
        gw.bm_lathe(wb, (0, 0, 0), (sx, 0, 0),
                    [(0.0315, hub_x + 0.001), (0.0335, hub_x + 0.001), (0.0335, hub_x + 0.003), (0.0315, hub_x + 0.003)],
                    mat=2, segs=32)

        # 5 sculpted tapered alloy spokes radiating from hub collar (r=0.067) to outer rim lip (r=0.176)
        phase_off = 0.22 if is_front else 0.78  # natural slight wheel-angle difference front vs rear
        for k in range(5):
            ang = 2.0 * math.pi * k / 5.0 + phase_off
            _add_alloy_spoke(wb, sx, ang, x_hub=hub_x, x_rim=hw - 0.015, r_hub=0.066, r_rim=rim - 0.014,
                             mat_face=0, mat_side=2)

        # 5 deep recessed lug pockets with real 6-sided chamfered chrome hex lug nuts (between the 5 spokes)
        for k in range(5):
            a_lug = 2.0 * math.pi * (k + 0.5) / 5.0 + phase_off
            ly, lz = 0.049 * math.sin(a_lug), 0.049 * math.cos(a_lug)
            # Dark counterbored lug pocket sleeve
            gw.bm_lathe(wb, (sx * (hub_x - 0.016), ly, lz), (sx, 0, 0),
                        [(0.0142, 0.011), (0.0128, 0.011), (0.0128, 0.0), (0.0, 0.0)], mat=2, segs=16)
            # 6-sided chrome hex lug nut with domed acorn cap
            gw.bm_cyl(wb, (sx * (hub_x - 0.015), ly, lz), (sx * (hub_x - 0.002), ly, lz), 0.0094, mat=3, segs=6)
            gw.bm_lathe(wb, (sx * (hub_x - 0.002), ly, lz), (sx, 0, 0),
                        [(0.0086, 0.0), (0.0072, 0.0028), (0.0040, 0.0045), (0.0, 0.0048)], mat=3, segs=12)

        # Raised Meridian "M" crest on the center cap
        raised_text(wb, "M", 0.022, (sx * (hub_x + 0.0072), 0.0, 0.0), (0, 0, -sx), (0, 1, 0), height=0.0012)

        # Black EPDM rubber Schrader valve stem + ribbed dust cap seated on the stepped rim lip between two spokes
        a_val = phase_off + math.pi / 5.0
        vy, vz = (rim - 0.015) * math.sin(a_val), (rim - 0.015) * math.cos(a_val)
        v_base = (sx * (hw - 0.018), vy, vz)
        v_mid = (sx * (hw - 0.012), (rim - 0.026) * math.sin(a_val), (rim - 0.026) * math.cos(a_val))
        v_tip = (sx * (hw - 0.008), (rim - 0.036) * math.sin(a_val), (rim - 0.036) * math.cos(a_val))
        gw.bm_cyl(wb, v_base, v_mid, 0.0055, mat=4, segs=10, radius2=0.0042)
        gw.bm_cyl(wb, v_mid, v_tip, 0.0048, mat=4, segs=10)

        out.append(gw.obj_from_bm("car_wheel_cover_" + tag, wb,
                                  [mats["hubcap"], mats["alloy_lip"], mats["alloy_barrel"], mats["chrome"], mats["rubber"]],
                                  parent=grp, smooth_angle=38.0))

        # 3. Machined cast-iron brake rotor disc, weathered rusted rotor hat, dust shield, and cast-iron floating caliper
        rb = gw.new_bm()
        r_rot = 0.140 if is_front else 0.128
        x_rot_out = 0.016   # outboard friction face (leaves ~27 mm visible 3D parallax behind the alloy spokes!)
        x_rot_in = -0.006   # inboard friction face (22 mm vented rotor thickness)
        x_rot_mid = 0.5 * (x_rot_out + x_rot_in)

        # Swept machined friction disc (mat 0: rotor_disc with concentric lathe-score UVs)
        rotor_faces = gw.bm_lathe(
            rb, (0, 0, 0), (sx, 0, 0),
            [(0.080, x_rot_in), (r_rot, x_rot_in), (r_rot, x_rot_in + 0.006), (r_rot - 0.004, x_rot_mid),
             (r_rot, x_rot_out - 0.006), (r_rot, x_rot_out), (0.080, x_rot_out)],
            mat=0, segs=44,
        )
        # Planar (y, z) UVs on rotor disc so concentric lathe rings map cleanly centered on the axle
        ruvl = rb.loops.layers.uv.verify()
        for f in rotor_faces:
            for lp in f.loops:
                lp[ruvl].uv = (0.5 + lp.vert.co.y / (2.0 * r_rot), 0.5 + lp.vert.co.z / (2.0 * r_rot))

        # Weathered rusted cast-iron rotor hat extending out to meet the wheel hub mounting flange (mat 1: rotor_rust)
        gw.bm_lathe(
            rb, (0, 0, 0), (sx, 0, 0),
            [(0.082, x_rot_out - 0.002), (0.080, x_rot_out + 0.006), (0.074, x_rot_out + 0.018),
             (0.072, hub_x - 0.025), (0.032, hub_x - 0.025), (0.028, hub_x - 0.016), (0.0, hub_x - 0.016)],
            mat=1, segs=32, uv_scale=4.0,
        )
        # Dark stamped-steel brake dust backing plate behind the rotor (mat 3: steel)
        gw.bm_lathe(
            rb, (0, 0, 0), (sx, 0, 0),
            [(0.030, x_rot_in - 0.018), (r_rot + 0.007, x_rot_in - 0.014), (r_rot + 0.007, x_rot_in - 0.010),
             (0.030, x_rot_in - 0.014)],
            mat=3, segs=36,
        )
        # Cast-iron floating brake caliper straddling the outer rotor edge (visible through the open spokes!)
        # Front calipers mounted toward rear of axle (angle ~ +16 deg = toward +z tail); rear calipers slightly forward-upper
        cal_angle = math.radians(16.0) if is_front else math.radians(156.0)
        _add_brake_caliper(rb, sx, r_rot, x_rot_mid, cal_angle, mat_cal=2, mat_steel=3)

        out.append(gw.obj_from_bm("car_brake_" + tag, rb,
                                  [mats["rotor_disc"], mats["rotor_rust"], mats["caliper"], mats["steel"]],
                                  parent=grp, smooth_angle=38.0))
    return out


def build_wheelhouses(mats, root):
    bm = gw.new_bm()
    for x, y, z in cf.axle_points():
        sx = -1 if x < 0 else 1
        R = cf.ARCH_RADIUS + 0.025
        n = 28
        rings = []
        for k in range(n + 1):
            a = math.radians(-8 + 196 * k / n)
            cz, cy = z - R * math.cos(a), y + R * math.sin(a)
            rings.append([bm.verts.new(gw.g2b(sx * xx, cy, cz)) for xx in (0.52, 0.66, 0.80)])
        for k in range(n):
            for j in range(2):
                bm.faces.new((rings[k][j], rings[k][j + 1], rings[k + 1][j + 1], rings[k + 1][j]))
        # inner wall
        wall = [bm.verts.new(gw.g2b(sx * 0.52, y + 0.02, z))]
        for k in range(n):
            bm.faces.new((rings[k][0], rings[k + 1][0], wall[0]))
    gw.obj_from_bm("car_wheelhouses", bm, [mats["liner"]], parent=root)


def build_underbody(mats, root):
    bm = gw.new_bm()
    # Cabin floorpan begins behind the engine firewall (z = -0.96 .. +1.95) so the under-engine cavity stays open
    gw.bm_box(bm, (0, 0.195, 0.495), (1.42, 0.018, 2.91))
    gw.bm_box(bm, (0, 0.21, cf.REAR_AXLE_Z), (1.10, 0.09, 0.10), bevel=0.01)
    gw.obj_from_bm("car_underbody", bm, [mats["under"]], parent=root)
    ex = gw.new_bm()
    gw.bm_tube(ex, [(0.05, 0.19, -0.8), (0.10, 0.185, 0.6), (0.30, 0.195, 1.55)], 0.025, segs=14)
    gw.bm_box(ex, (0.34, 0.21, 1.82), (0.40, 0.14, 0.36), bevel=0.04, segs=3)
    gw.bm_tube(ex, [(0.45, 0.208, 1.98), (0.47, 0.208, 2.08), (0.47, 0.208, 2.155)], 0.023, segs=14)
    gw.obj_from_bm("car_exhaust", ex, [mats["steel"]], parent=root)
    # Rolled-edge chrome/aluminized steel exhaust tailpipe tip protruding neatly under the rear right bumper valance
    tip = gw.new_bm()
    tip_prof = [
        (0.0225, 0.000),   # slip-joint onto steel tailpipe at z = 2.135
        (0.0265, 0.006),
        (0.0275, 0.098),   # straight aluminized chrome barrel extending to z = 2.233
        (0.0270, 0.106),   # rolled lip outer edge (z = 2.241)
        (0.0242, 0.107),   # rolled lip nose
        (0.0222, 0.102),   # rolled lip inner return
    ]
    gw.bm_lathe(tip, (0.47, 0.208, 2.135), (0, 0, 1), tip_prof, mat=0, segs=28, uv_scale=4.0)
    # Pitch-black soot-coated hollow inner bore extending 11 cm inside so it reads as a genuine hollow pipe
    bore_prof = [(0.0222, 0.102), (0.0218, 0.005), (0.0, 0.005)]
    gw.bm_lathe(tip, (0.47, 0.208, 2.135), (0, 0, 1), bore_prof, mat=1, segs=24)
    # Subtle 12-degree slash-cut bevel at the very outlet tip (upper edge extends slightly past lower edge)
    for v in tip.verts:
        z_gl = -v.co.y
        if z_gl > 2.215:
            t_cut = (z_gl - 2.215) / 0.030
            dy_rel = v.co.z - 0.208
            v.co.y -= dy_rel * 0.22 * t_cut
    gw.obj_from_bm("car_exhaust_tip", tip, [mats["exhaust_tip"], mats["gap"]], parent=root, smooth_angle=45.0)
    # Seen from a crouch: sculpted front subframe crossmember, stamped lower control arms (LCAs), anti-roll sway bar
    # with rubber D-bushing brackets and vertical sway-bar end-links, plus the rear fuel tank and its mounting strap.
    # All vertices stay strictly below cabin FLOOR_Y (0.270 m).
    sf = gw.new_bm()
    fz = cf.FRONT_AXLE_Z
    # Main stamped-steel front subframe crossmember + bolted stiffening bosses
    gw.bm_box(sf, (0, 0.198, fz + 0.13), (1.04, 0.056, 0.105), bevel=0.012, mat=0)
    gw.bm_box(sf, (0, 0.168, fz + 0.13), (0.92, 0.010, 0.070), bevel=0.003, mat=0)
    for sx_b in (-0.42, -0.22, 0.22, 0.42):
        gw.bm_cyl(sf, (sx_b, 0.156, fz + 0.13), (sx_b, 0.168, fz + 0.13), 0.011, mat=2, segs=6)
    for s in (-1, 1):
        # Longitudinal subframe side rails running forward toward the radiator support
        gw.bm_box(sf, (s * 0.43, 0.198, fz - 0.12), (0.072, 0.052, 0.56), bevel=0.010, mat=0)
        gw.bm_cyl(sf, (s * 0.43, 0.162, fz - 0.36), (s * 0.43, 0.174, fz - 0.36), 0.012, mat=2, segs=6)
        # Sculpted A-frame lower control arm (front & rear forged wishbone legs + gusseted web + ball-joint knuckle)
        gw.bm_tube(sf, [(s * 0.44, 0.184, fz + 0.12), (s * 0.56, 0.196, fz + 0.05), (s * 0.67, 0.214, fz)], 0.019, mat=0, segs=12)
        gw.bm_tube(sf, [(s * 0.44, 0.184, fz - 0.14), (s * 0.56, 0.196, fz - 0.06), (s * 0.67, 0.214, fz)], 0.017, mat=0, segs=12)
        gw.bm_box(sf, (s * 0.555, 0.198, fz - 0.005), (0.135, 0.014, 0.115), bevel=0.004, mat=0)
        # Cylindrical pivot bushing barrels at subframe mounts & forged lower ball joint + rubber dust boot
        gw.bm_cyl(sf, (s * 0.44, 0.184, fz - 0.175), (s * 0.44, 0.184, fz - 0.105), 0.022, mat=1, segs=14)
        gw.bm_cyl(sf, (s * 0.44, 0.184, fz + 0.088), (s * 0.44, 0.184, fz + 0.152), 0.022, mat=1, segs=14)
        gw.bm_cyl(sf, (s * 0.675, 0.198, fz), (s * 0.675, 0.228, fz), 0.020, mat=2, segs=14)
        gw.bm_cyl(sf, (s * 0.675, 0.226, fz), (s * 0.675, 0.244, fz), 0.018, mat=1, segs=14, radius2=0.012)
        # Sway-bar D-bushing clamp bracket under each subframe rail + vertical articulated sway-bar end-link
        gw.bm_box(sf, (s * 0.43, 0.162, fz - 0.22), (0.036, 0.028, 0.044), bevel=0.004, mat=2)
        gw.bm_cyl(sf, (s * 0.43, 0.156, fz - 0.22), (s * 0.43, 0.170, fz - 0.22), 0.014, mat=1, segs=12)
        # Articulated vertical sway-bar end-link (zinc rod + rubber bushing washers + hex end nuts) tying sway bar to LCA
        el_x, el_z = s * 0.565, fz - 0.095
        gw.bm_cyl(sf, (el_x, 0.156, el_z), (el_x, 0.214, el_z), 0.0065, mat=2, segs=10)
        for by_w in (0.160, 0.174, 0.196, 0.210):
            gw.bm_cyl(sf, (el_x, by_w - 0.004, el_z), (el_x, by_w + 0.004, el_z), 0.013, mat=1, segs=12)
        gw.bm_cyl(sf, (el_x, 0.148, el_z), (el_x, 0.156, el_z), 0.0085, mat=2, segs=6)
    # Transverse front anti-roll / sway bar (22 mm powder-coated spring steel) clearly silhouetted in front of the crossmember
    sway_pts = [
        (-0.565, 0.166, fz - 0.095),
        (-0.545, 0.160, fz - 0.175),
        (-0.460, 0.156, fz - 0.220),
        (-0.220, 0.156, fz - 0.225),
        (0.0, 0.156, fz - 0.225),
        (0.220, 0.156, fz - 0.225),
        (0.460, 0.156, fz - 0.220),
        (0.545, 0.160, fz - 0.175),
        (0.565, 0.166, fz - 0.095),
    ]
    gw.bm_tube(sf, sway_pts, 0.011, mat=0, segs=12)
    # Keep fuel tank cleanly recessed beneath the rear seat pan (below cabin FLOOR_Y = 0.27) so nothing pokes through carpet
    gw.bm_box(sf, (0.05, 0.205, cf.REAR_AXLE_Z - 0.30), (0.86, 0.092, 0.42), bevel=0.025, segs=2, mat=0)
    gw.bm_box(sf, (0.05, 0.156, cf.REAR_AXLE_Z - 0.30), (0.90, 0.004, 0.04), mat=2)
    gw.obj_from_bm("car_subframe", sf, [mats["steel"], mats["rubber"], mats["exhaust_tip"]], parent=root, smooth_angle=50.0)

    # Contact shadow on the floor: soft under the body, dark where the tires meet the floor
    w, h = 128, 304
    xs = (np.arange(w) + 0.5) / w * 2.0 - 1.0
    zs = (np.arange(h) + 0.5) / h * 4.8 - 2.4
    X, Z = np.meshgrid(xs, zs)
    qx, qz = np.abs(X) - (0.80 - 0.35), np.abs(Z) - (2.12 - 0.35)
    sd = np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) + np.minimum(np.maximum(qx, qz), 0) - 0.35
    body = 0.55 * np.clip((0.18 - sd) / 0.50, 0, 1) ** 1.5
    tire = np.zeros_like(X)
    for az in (cf.FRONT_AXLE_Z, cf.REAR_AXLE_Z):
        for s in (-1, 1):
            tire = np.maximum(tire, 0.9 * np.exp(-(((X - s * cf.TRACK / 2) / 0.11) ** 2 + ((Z - az) / 0.17) ** 2)))
    a = 1 - (1 - body) * (1 - tire)
    rgba = np.zeros((h, w, 4), np.float32)
    rgba[..., 3] = a
    img = gw.np_image("gw_car_contact_shadow", rgba, "Non-Color")
    mat = gw.pbr_material("gw_car_contact_shadow", color=img, base=(0, 0, 0), roughness=1.0, alpha=True)
    cs = gw.new_bm()
    uv = cs.loops.layers.uv.verify()
    corners = [(-1.0, -2.4), (1.0, -2.4), (1.0, 2.4), (-1.0, 2.4)]
    vs = [cs.verts.new(gw.g2b(x, 0.003, z)) for x, z in corners]
    f = cs.faces.new(vs[::-1])
    for lp in f.loops:
        g = b2g(lp.vert.co)
        lp[uv].uv = ((g[0] + 1.0) / 2.0, (g[2] + 2.4) / 4.8)
    cs.normal_update()
    if f.normal.z < 0:
        f.normal_flip()
    gw.obj_from_bm("car_contact_shadow", cs, [mat], parent=root, recalc=False)


# ---------------------------------------------------------------------------
# Hood: skin, stamped inner panel, insulation, grommet and prop rod
# ---------------------------------------------------------------------------
def _hood_rotate(p):
    """glTF point of the hood (closed) to where it is when propped open."""
    a = math.radians(cf.HOOD_OPEN_DEG)
    hz, hy = cf.HOOD_HINGE
    dz, dy = p[2] - hz, p[1] - hy
    return (p[0], hy + dy * math.cos(a) - dz * math.sin(a), hz + dz * math.cos(a) + dy * math.sin(a))


def build_hood(objs, src, mats, root):
    pivot = gw.empty("car_hood", (0.0, cf.HOOD_HINGE[1], cf.HOOD_HINGE[0]), root)
    piv_b = V((0.0, cf.HOOD_HINGE[1], cf.HOOD_HINGE[0]))
    skin = objs["hood"]
    skin.parent = pivot
    skin.location = -piv_b
    # Inner structure from the skin's own surface: a perimeter frame, two ribs, a cross rib and the prop-rod rib
    bm = src
    bm.normal_update()
    bverts = np.array([(v.co.x, v.co.y) for v in bm.verts if v.is_boundary])
    hx, hz = cf.PROP_ROD_HOOD_HOLE

    def dist_b(co):
        return float(np.min(np.hypot(bverts[:, 0] - co.x, bverts[:, 1] - co.y)))

    def in_rib(co):
        g = b2g(co)
        ax, gz = abs(g[0]), g[2]
        # Clean grid-aligned 1990s OEM stamped inner hood skeleton (zero diagonal stair-stepping):
        # twin longitudinal main rails, three transverse structural cross-ribs, center spine web,
        # and the passenger-side prop-rod reinforcement rail.
        in_spine = (ax < 0.032) and (-1.72 < gz < -1.18)
        return (abs(ax - 0.34) < 0.034 or abs(gz + 1.72) < 0.028 or abs(gz + 1.46) < 0.032
                or abs(gz + 1.20) < 0.028 or in_spine
                or (abs(g[0] - hx) < 0.034 and gz < hz + 0.05))

    inner, pad = bm.copy(), bm.copy()
    keep = set()
    for f in inner.faces:
        c = f.calc_center_median()
        if dist_b(c) < 0.085 or in_rib(c):
            keep.add(f)
    bmesh.ops.delete(inner, geom=[f for f in inner.faces if f not in keep], context="FACES")
    bmesh.ops.delete(inner, geom=[v for v in inner.verts if not v.link_faces], context="VERTS")
    inner.normal_update()
    nrm = {v: v.normal.copy() for v in inner.verts}
    for v in inner.verts:
        v.co -= nrm[v] * 0.034
    # Lightening holes stamped through the ribs; their walls come from the edge extrusion below, a rim covers them
    holes = [(s * 0.32, z, "z") for s in (-1, 1) for z in (-1.86, -1.70, -1.30, -1.14)]
    holes += [(x, -1.46, "x") for x in (-0.18, 0.0, 0.18)]
    hole_frames = []
    for hx_, hz_, axis in holes:
        near = min(src.verts, key=lambda v: (v.co.x - hx_) ** 2 + (v.co.y + hz_) ** 2)
        n = near.normal.normalized()
        t = (Vector((0, 1, 0)) if axis == "z" else Vector((1, 0, 0)))
        t = (t - n * t.dot(n)).normalized()
        hole_frames.append((near.co - n * 0.034, n, t, n.cross(t).normalized()))
    cut = []
    for f in inner.faces:
        c = f.calc_center_median()
        for p, n, t, b in hole_frames:
            d = c - p
            if (d.dot(t) / 0.047) ** 2 + (d.dot(b) / 0.024) ** 2 < 1.0:
                cut.append(f)
                break
    bmesh.ops.delete(inner, geom=cut, context="FACES")
    bmesh.ops.delete(inner, geom=[v for v in inner.verts if not v.link_faces], context="VERTS")
    res = bmesh.ops.extrude_edge_only(inner, edges=[e for e in inner.edges if e.is_boundary])
    # walls: lift the extruded ring back toward the skin
    for v in [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]:
        best = min((e.other_vert(v) for e in v.link_edges if e.other_vert(v) in nrm), key=lambda o: (o.co - v.co).length, default=None)
        if best is not None:
            v.co += nrm[best] * 0.028
    for v in inner.verts:
        v.co -= piv_b
    io = gw.obj_from_bm("car_hood_inner", inner, [mats["paint_inner_vc"]], parent=pivot, smooth_angle=35.0)
    # Oil mist and dust darken the inner panel over the engine and along its front edge
    ico = np.array([b2g(v.co + piv_b) for v in io.data.vertices])
    over_engine = np.exp(-((ico[:, 0] - 0.0) / 0.45) ** 2 - ((ico[:, 2] + 1.45) / 0.35) ** 2)
    front = np.clip((-1.80 - ico[:, 2]) / 0.2, 0, 1)
    g = np.clip(0.45 * over_engine + 0.35 * front, 0, 0.7)[:, None]
    # The inner frame got a thin coat: gray primer shows through in patches away from the edges
    thin = np.clip((car_paint.fbm3(ico, 0.08, 31) - 0.55) / 0.10, 0, 1) * 0.45
    base = PAINT_BASE * 0.8 * (1 - thin[:, None]) + PRIMER * thin[:, None]
    gw.set_vertex_colors(io.data, base * (1 - g) + np.array([0.03, 0.026, 0.02]) * g)

    # Stamped rims around the lightening holes, with a short turned-up lip
    rb_ = gw.new_bm()
    k = 28
    for p, n, t, b in hole_frames:
        ring = []
        for a_, b_, lift in ((0.040, 0.017, 0.010), (0.040, 0.017, -0.0008), (0.051, 0.028, -0.0008), (0.054, 0.031, 0.0)):
            ring.append([rb_.verts.new(p + t * a_ * math.cos(2 * math.pi * i / k) + b * b_ * math.sin(2 * math.pi * i / k)
                                       + n * lift) for i in range(k)])
        for r0, r1 in zip(ring, ring[1:]):
            for i in range(k):
                rb_.faces.new((r0[i], r0[(i + 1) % k], r1[(i + 1) % k], r1[i]))
    for v in rb_.verts:
        v.co -= piv_b
    ro = gw.obj_from_bm("car_hood_inner_rims", rb_, [mats["paint_inner_vc_2s"]], parent=pivot, smooth_angle=40.0)
    rco = np.array([b2g(v.co + piv_b) for v in ro.data.vertices])
    rg = np.clip(0.45 * np.exp(-(rco[:, 0] / 0.45) ** 2 - ((rco[:, 2] + 1.45) / 0.35) ** 2), 0, 0.7)[:, None]
    gw.set_vertex_colors(ro.data, PAINT_BASE * 0.8 * (1 - rg) + np.array([0.03, 0.026, 0.02]) * rg)

    # The underside of the outer skin, seen through the holes and between the frame and the pad: primer with green
    # overspray reaching in from the edges
    back = src.copy()
    back.normal_update()
    bn = {v: v.normal.copy() for v in back.verts}
    for v in back.verts:
        v.co -= bn[v] * 0.0025
    bmesh.ops.reverse_faces(back, faces=list(back.faces))
    for v in back.verts:
        v.co -= piv_b
    bo = gw.obj_from_bm("car_hood_skin_back", back, [mats["paint_inner_vc"]], parent=pivot, smooth_angle=60.0, recalc=False)
    bco = np.array([b2g(v.co + piv_b) for v in bo.data.vertices])
    edge = np.array([dist_b(V(c)) for c in bco])
    over = np.clip(1.0 - (edge - 0.03) / 0.12, 0, 1)[:, None]
    gw.set_vertex_colors(bo.data, PRIMER * (1 - over) + PAINT_BASE * 0.85 * over)

    # Latch striker (bright zinc-plated steel bent U-loop + stamped reinforcement plate + bolts + secondary catch hook)
    # and two rubber hood bump stops at the front corners of the inner frame.
    zf = -max(v.co.y for v in src.verts)
    hw = gw.new_bm()
    sp = min(src.verts, key=lambda v: v.co.x ** 2 + (v.co.y + zf + 0.05) ** 2)
    sy = sp.co.z - 0.034
    loop = [(-0.024, sy, zf + 0.05), (-0.024, sy - 0.036, zf + 0.05), (-0.013, sy - 0.049, zf + 0.05),
            (0.013, sy - 0.049, zf + 0.05), (0.024, sy - 0.036, zf + 0.05), (0.024, sy, zf + 0.05)]
    for a_, b_ in zip(loop, loop[1:]):
        gw.bm_cyl(hw, a_, b_, 0.0042, mat=0, segs=10)
    # Stamped steel striker backing plate + 2 hex mounting bolts + side safety catch hook
    gw.bm_box(hw, (0.0, sy - 0.0025, zf + 0.05), (0.088, 0.005, 0.038), mat=0, bevel=0.0012, segs=1)
    for bx in (-0.032, 0.032):
        gw.bm_cyl(hw, (bx, sy - 0.004, zf + 0.05), (bx, sy - 0.010, zf + 0.05), 0.0055, mat=0, segs=6)
    gw.bm_box(hw, (0.048, sy - 0.016, zf + 0.048), (0.008, 0.028, 0.018), mat=0, bevel=0.0015, segs=1)
    gw.bm_box(hw, (0.058, sy - 0.028, zf + 0.048), (0.018, 0.007, 0.016), mat=0, bevel=0.0012, segs=1)
    for sx in (-0.55, 0.55):
        q = min(src.verts, key=lambda v: (v.co.x - sx) ** 2 + (v.co.y + zf + 0.06) ** 2)
        y0 = q.co.z - 0.034
        gw.bm_cyl(hw, (sx, y0, zf + 0.06), (sx, y0 - 0.016, zf + 0.06), 0.012, mat=1, segs=16)
    for v in hw.verts:
        v.co -= piv_b
    latch_obj = gw.obj_from_bm("car_hood_latch", hw, [mats["latch_steel"], mats["rubber"]], parent=pivot, smooth_angle=40.0)
    # Bake darker axle-grease buildup right along the lower U-loop latch jaw contact bar and recessed backing bolts
    lco = np.empty(len(latch_obj.data.vertices) * 3, dtype=np.float32)
    latch_obj.data.vertices.foreach_get("co", lco)
    lco = lco.reshape(-1, 3)
    # In pivot-local Blender coords, lower striker bar sits near the lowest Z (-y in glTF), centered at X=0
    bar_z = float(lco[:, 2].min())
    near_bar = np.clip(1.0 - (lco[:, 2] - bar_z) / 0.032, 0.0, 1.0) * np.clip(1.0 - np.abs(lco[:, 0]) / 0.036, 0.0, 1.0)
    near_plate = np.clip(1.0 - np.abs(lco[:, 0]) / 0.055, 0.0, 1.0) * 0.18
    grease_dark = np.clip(1.0 - 0.56 * near_bar - near_plate, 0.34, 0.92)
    lcols = np.stack([grease_dark * 0.98, grease_dark * 0.95, grease_dark * 0.90], axis=1)
    gw.set_vertex_colors(latch_obj.data, lcols)

    keep = set()
    for f in pad.faces:
        c = f.calc_center_median()
        if dist_b(c) > 0.10 and not in_rib(c):
            keep.add(f)
    bmesh.ops.delete(pad, geom=[f for f in pad.faces if f not in keep], context="FACES")
    bmesh.ops.delete(pad, geom=[v for v in pad.verts if not v.link_faces], context="VERTS")
    # Age: a corner torn away near the rear passenger side, and the felt sagging between its clips
    torn = [f for f in pad.faces if (lambda c: math.hypot(c.x - 0.44, c.y - 1.08) < 0.055 + 0.02 * math.sin(7 * math.atan2(c.y - 1.08, c.x - 0.44)))(f.calc_center_median())]
    bmesh.ops.delete(pad, geom=torn, context="FACES")
    bmesh.ops.delete(pad, geom=[v for v in pad.verts if not v.link_faces], context="VERTS")
    inset_sheet(pad, 0.014, 0.012)
    clips_at = [(cx, cz) for cx in (-0.46, -0.16, 0.16, 0.46) for cz in (-1.78, -1.50, -1.18)]
    pad.normal_update()
    for v in pad.verts:
        d = min(math.hypot(v.co.x - cx, v.co.y + cz) for cx, cz in clips_at)
        v.co -= v.normal * (0.007 * (1 - math.exp(-(d / 0.09) ** 2)) * (0.7 + 0.6 * float(car_paint.fbm3(np.array(b2g(v.co)), 0.12, 43, 2))))
    # Uniform normal-offset thickness (avoids bmesh.ops.solidify miter spikes at torn acute corners)
    pad.normal_update()
    b_edges = [e for e in pad.edges if e.is_boundary]
    orig_verts = list(pad.verts)
    orig_faces = list(pad.faces)
    vmap = {v: pad.verts.new(v.co - v.normal * 0.010) for v in orig_verts}
    for f in orig_faces:
        pad.faces.new([vmap[v] for v in reversed(f.verts)])
    for e in b_edges:
        v0, v1 = e.verts
        f0 = e.link_faces[0]
        i0 = list(f0.verts).index(v0)
        if f0.verts[(i0 + 1) % len(f0.verts)] == v1:
            pad.faces.new((v1, v0, vmap[v0], vmap[v1]))
        else:
            pad.faces.new((v0, v1, vmap[v1], vmap[v0]))
    # Push clips: wide flanged black nylon push-retainer clips holding the charcoal fiberglass pad up.
    cb = gw.new_bm()
    pv = [(v.co.x, -v.co.y, v.co.z) for v in pad.verts]
    for cx in (-0.46, -0.16, 0.16, 0.46):
        for cz in (-1.78, -1.50, -1.18):
            near = [p for p in pv if abs(p[0] - cx) < 0.03 and abs(p[1] - cz) < 0.03]
            if not near:
                continue
            low = min(q[2] for q in near)
            gw.bm_cyl(cb, (cx, low + 0.001, cz), (cx, low - 0.0045, cz), 0.0145, segs=16)
            gw.bm_cyl(cb, (cx, low - 0.0045, cz), (cx, low - 0.0070, cz), 0.0062, segs=12)
    for v in cb.verts:
        v.co -= piv_b
    gw.obj_from_bm("car_hood_clips", cb, [mats["trim"]], parent=pivot)
    puv = pad.loops.layers.uv.verify()
    for f in pad.faces:
        for lp in f.loops:
            g_pt = b2g(lp.vert.co)
            lp[puv].uv = (g_pt[0] * 1.45 + 0.5, g_pt[2] * 1.45 + 0.5)
    for v in pad.verts:
        v.co -= piv_b
    po = gw.obj_from_bm("car_hood_insulation", pad, [mats["felt"]], parent=pivot, smooth_angle=60.0)
    # Stains: deep matted charcoal fiberglass pad with heat/oil mottling over exhaust, dusty front edge, subtle torn fiber.
    pco = np.array([b2g(v.co + piv_b) for v in po.data.vertices])
    heat = np.exp(-((pco[:, 0] - 0.10) / 0.30) ** 2 - ((pco[:, 2] + 1.50) / 0.22) ** 2)
    dusty = np.clip((-1.80 - pco[:, 2]) / 0.12, 0, 1)
    fiber = np.exp(-((np.hypot(pco[:, 0] - 0.44, pco[:, 2] + 1.08) - 0.06) / 0.015) ** 2)
    mott = car_paint.fbm3(pco, 0.06, 41)
    felt = np.array([0.024, 0.023, 0.022]) * (0.80 + 0.38 * mott[:, None])
    col = felt * (1 - 0.50 * heat[:, None]) + np.array([0.011, 0.010, 0.009]) * 0.50 * heat[:, None]
    col = col * (1 - 0.42 * dusty[:, None]) + np.array([0.055, 0.052, 0.047]) * 0.42 * dusty[:, None]
    col = col * (1 - fiber[:, None]) + np.array([0.082, 0.078, 0.070]) * fiber[:, None]
    gw.set_vertex_colors(po.data, col)

    # The prop rod's seat: a rubber grommet in a hole of the prop-rod rib
    near = min(src.verts, key=lambda v: (v.co.x - hx) ** 2 + (-v.co.y - hz) ** 2)
    hole_closed = (hx, near.co.z - 0.036, hz)
    gb = gw.new_bm()
    gw.bm_lathe(gb, (hole_closed[0], hole_closed[1] + 0.003, hole_closed[2]), (0, -1, 0),
                [(0.0045, 0.0), (0.011, 0.0), (0.012, 0.0035), (0.0095, 0.007), (0.0045, 0.007)], segs=20)
    for v in gb.verts:
        v.co -= piv_b
    gw.obj_from_bm("car_hood_grommet", gb, [mats["rubber"]], parent=pivot)
    pivot.rotation_euler.x = math.radians(cf.HOOD_OPEN_DEG)

    # Prop rod: sturdy angled dark-steel rod from the radiator-support pivot clip up into the hood grommet slot,
    # with a molded black EPDM thermal grip sleeve mid-rod so hands stay off hot metal.
    hole = _hood_rotate(hole_closed)
    a = math.radians(cf.HOOD_OPEN_DEG)
    hood_n = (0.0, -math.cos(a), -math.sin(a))  # the inner side faces down and forward once open
    hook = tuple(hole[k] + hood_n[k] * 0.032 for k in range(3))
    base = cf.PROP_ROD_BASE
    elbow = (base[0] - 0.035, base[1], base[2])
    rb = gw.new_bm()
    pts = [elbow, base]
    for k in range(1, 25):
        t = k / 24
        pts.append(tuple(base[i] + (hook[i] - base[i]) * t for i in range(3)))
    pts += [tuple(hook[i] + (hole[i] - hook[i]) * 0.5 for i in range(3)), tuple(hole[i] - hood_n[i] * 0.006 for i in range(3))]
    gw.bm_tube(rb, pts, 0.0048, mat=0, segs=12)
    # Molded rubber thermal finger-grip sleeve mid-rod
    gw.bm_tube(rb, pts[10:15], 0.0080, mat=1, segs=12)
    gw.obj_from_bm("hood_prop_rod", rb, [mats["rod"], mats["rubber"]], parent=root, smooth_angle=60.0)
    # The same rod stowed for a closed hood: swung down across the radiator support into a spring clip.
    # garage_world.js hides it in the garage; a scene that closes the hood swaps the two.
    length = sum(math.dist(pts[k], pts[k + 1]) for k in range(1, len(pts) - 1))
    y = base[1] + 0.0045
    sb = gw.new_bm()
    gw.bm_tube(sb, [elbow, base, (base[0] - 0.02, y, base[2]), (base[0] - length, y, base[2])], 0.0048, segs=10)
    gw.obj_from_bm("hood_prop_rod_stowed", sb, [mats["rod"]], parent=root, smooth_angle=60.0)
    cx = base[0] - length + 0.06
    cb = gw.new_bm()
    gw.bm_box(cb, (cx, base[1] + 0.002, base[2]), (0.014, 0.010, 0.016))
    gw.obj_from_bm("hood_prop_rod_clip", cb, [mats["rubber"]], parent=root)
    return pivot


def build_beltline_molding(door_obj, tag, mats, root):
    """Crisp satin-black EPDM rubber window beltline dew-wipe molding along the top sill of a door."""
    sx = -1 if tag.endswith("l") else 1
    z0, z1 = (-0.84, 0.19) if tag.startswith("f") else (0.23, 1.03)
    pts = []
    n = 14
    for k in range(n + 1):
        z = z0 + (z1 - z0) * k / n
        y_sh = car_body.y_sh(z)
        p = surface_hit([door_obj], (sx * 2.0, y_sh - 0.008, z), (-sx, 0, 0))
        if p is not None:
            pts.append((p[0] + sx * 0.0028, y_sh - 0.006, z))
    if len(pts) < 2:
        return None
    bm = gw.new_bm()
    # Stepped EPDM rubber dew-wipe profile: crisp 16 mm tall outer lip with subtle bevel
    prof = [(-0.003, -0.0085), (0.0035, -0.0075), (0.0042, 0.0065), (-0.002, 0.0085)]
    if sx < 0:
        prof = [(-a, b) for a, b in prof[::-1]]
    gw.bm_sweep(bm, pts, prof, side=(0.0, 1.0, 0.0), mat=0, closed_profile=True)
    return gw.obj_from_bm("car_beltline_" + tag, bm, [mats["rubber"]], parent=root, smooth_angle=35.0)


def build_body_details(objs, mats, root):
    """Exterior 1990s sedan hardware: roof drip moldings, crisp panel shutline seals, fuel door seam, and right-fender whip antenna."""
    # 1. Sleek satin-black rubber roof-edge window drip moldings framing the side windows (A-pillar to rear door edge)
    drip_bm = gw.new_bm()
    for sx in (-1, 1):
        pts = []
        for k in range(24):
            z = -0.82 + (1.02 - (-0.82)) * k / 23
            x_eo, y_eo, _, _ = car_body.edges(z)
            p = surface_hit([objs["body"]], (sx * (x_eo + 0.25), y_eo + 0.15, z), (-sx * 0.7, -0.7, 0.0))
            if p is not None:
                pts.append((p[0] + sx * 0.0018, p[1] + 0.0018, z))
        if len(pts) >= 2:
            gw.bm_tube(drip_bm, pts, 0.0040, mat=0, segs=6)
    gw.obj_from_bm("car_roof_drip_trim", drip_bm, [mats["rubber"]], parent=root, smooth_angle=45.0)

    # 2. Recessed dark shutline backing strips tucked behind door/fender/trunk gaps so seams read sharp with zero light leak
    sh_bm = gw.new_bm()
    for sx in (-1, 1):
        # Vertical door/fender & rear-door/quarter shutlines
        for z_seam, y_lo, y_hi in ((-0.860, 0.22, 0.92), (0.210, 0.22, 0.96), (1.060, 0.44, 0.98)):
            pts = []
            for k in range(12):
                yy = y_lo + (y_hi - y_lo) * k / 11
                p = surface_hit([objs["body"], objs["fender_l" if sx < 0 else "fender_r"],
                                 objs["door_fl" if sx < 0 else "door_fr"], objs["door_rl" if sx < 0 else "door_rr"]],
                                (sx * 2.0, yy, z_seam + (0.008 if z_seam < 0 else -0.008)), (-sx, 0, 0))
                if p is not None:
                    pts.append((p[0] - sx * 0.0035, yy, z_seam))
            if len(pts) >= 2:
                gw.bm_tube(sh_bm, pts, 0.0045, mat=0, segs=5)
        # Trunk lid side shutlines along the rear deck
        pts_t = []
        for k in range(14):
            z = 1.42 + (2.10 - 1.42) * k / 13
            _, _, x_ei, _ = car_body.edges(z)
            p = surface_hit([objs["trunk"], objs["body"]], (sx * x_ei, 2.0, z), (0, -1, 0))
            if p is not None:
                pts_t.append((p[0], p[1] - 0.0035, z))
        if len(pts_t) >= 2:
            gw.bm_tube(sh_bm, pts_t, 0.0042, mat=0, segs=5)

    # 3. Recessed fuel filler door shutline + finger-pull dimple on the driver's rear quarter panel (left side)
    fz0, fz1 = 1.44, 1.59
    fy0, fy1 = 0.77, 0.885
    rad = 0.016
    loop_2d = []
    corners = ((fz0 + rad, fy0 + rad, math.pi, 1.5 * math.pi),
               (fz1 - rad, fy0 + rad, 1.5 * math.pi, 2.0 * math.pi),
               (fz1 - rad, fy1 - rad, 0.0, 0.5 * math.pi),
               (fz0 + rad, fy1 - rad, 0.5 * math.pi, math.pi))
    for cz_, cy_, a0, a1 in corners:
        for k in range(5):
            a = a0 + (a1 - a0) * k / 4
            loop_2d.append((cz_ + rad * math.cos(a), cy_ + rad * math.sin(a)))
    loop_2d.append(loop_2d[0])
    fuel_pts = []
    for fz, fy in loop_2d:
        p = surface_hit([objs["body"]], (-2.0, fy, fz), (1, 0, 0))
        if p is not None:
            fuel_pts.append((p[0] - 0.0008, fy, fz))
    if len(fuel_pts) >= 4:
        gw.bm_tube(sh_bm, fuel_pts, 0.0020, mat=0, segs=5)
    # Tiny finger-pull recess notch at the front edge of the fuel filler door
    p_notch = surface_hit([objs["body"]], (-2.0, 0.5 * (fy0 + fy1), fz0 + 0.014), (1, 0, 0))
    if p_notch is not None:
        gw.bm_box(sh_bm, (p_notch[0] - 0.0006, p_notch[1], p_notch[2]), (0.0025, 0.022, 0.008), mat=0, bevel=0.001, segs=1)
    gw.obj_from_bm("car_shutline_details", sh_bm, [mats["gap"]], parent=root, smooth_angle=45.0)

    # 4. Slender 1990s whip radio antenna mounted cleanly on the right rear quarter-panel deck
    # (strictly outside the open hood sweep, outboard of the trunk lid shut line x_ei = 0.668)
    p_ant = surface_hit([objs["body"]], (0.728, 2.0, 1.720), (0, -1, 0))
    if p_ant is not None:
        abm = gw.new_bm()
        # Molded black rubber quarter-panel bezel grommet + chrome hex base nut
        gw.bm_lathe(abm, (p_ant[0], p_ant[1] - 0.002, p_ant[2]), (0, 1, 0),
                    [(0.014, 0.0), (0.013, 0.006), (0.0085, 0.009), (0.006, 0.009)], mat=0, segs=16)
        gw.bm_cyl(abm, (p_ant[0], p_ant[1] + 0.007, p_ant[2]), (p_ant[0], p_ant[1] + 0.015, p_ant[2]), 0.0055, mat=1, segs=6)
        # Tapered stainless whip mast raked cleanly backward (~20 deg matching the C-pillar) and slightly outboard (~4 deg)
        mast_len = 0.62
        rake = math.radians(20.0)
        lean = math.radians(4.0)
        m0 = (p_ant[0], p_ant[1] + 0.013, p_ant[2])
        m1 = (m0[0] + mast_len * math.sin(lean), m0[1] + mast_len * math.cos(rake), m0[2] + mast_len * math.sin(rake))
        gw.bm_cyl(abm, m0, m1, 0.0022, mat=1, segs=8, radius2=0.0011)
        # Tiny chrome anti-static ball tip at top of whip mast
        gw.bm_lathe(abm, m1, (0, 1, 0),
                    [(0.0, -0.0028), (0.0026, -0.0018), (0.0032, 0.0), (0.0026, 0.0018), (0.0, 0.0028)], mat=1, segs=10)
        gw.obj_from_bm("car_antenna", abm, [mats["rubber"], mats["chrome"]], parent=root, smooth_angle=45.0)


# ---------------------------------------------------------------------------
# Doors
# ---------------------------------------------------------------------------
def build_doors(objs, mats, root):
    pivots = {}
    for tag, z, side, which in (("fl", cf.DOOR_HINGE_Z, "left", "front"), ("fr", cf.DOOR_HINGE_Z, "right", "front"),
                                ("rl", cf.REAR_DOOR_Z[0] + 0.012, "left", "rear"), ("rr", cf.REAR_DOOR_Z[0] + 0.012, "right", "rear")):
        sx = -1 if side == "left" else 1
        piv = gw.empty("car_door_" + tag, (sx * cf.DOOR_HINGE_HALF_X, 0.62, z), root)
        pv_b = V((sx * cf.DOOR_HINGE_HALF_X, 0.62, z))
        parts = [objs["door_" + tag], objs["glass_" + tag], objs["seal_glass_" + tag], objs["molding_" + tag]]
        belt = build_beltline_molding(objs["door_" + tag], tag, mats, root)
        if belt is not None:
            parts.append(belt)
        if which == "front":
            parts += build_mirror(mats, root, tag[1])
        hz = 0.06 if which == "front" else 0.90
        parts += build_handle(mats, root, "car_door_handle_" + tag, hz, objs["door_" + tag], lock=(tag == "fl"))
        for o in parts:
            o.parent = piv
            o.location = o.location - pv_b
        car_interior.build_door_trim(piv, side, which)
        if tag == "fl":
            piv.rotation_euler.z = -math.radians(float(os.environ.get("EPIPHANY_DOOR_OPEN", cf.DOOR_OPEN_DEG)))
        pivots[tag] = piv
    return pivots


# ---------------------------------------------------------------------------
# Contract and main
# ---------------------------------------------------------------------------
CAR_NODES = ["garage_car", "prop_car", "car_hood", "hood_prop_rod", "hood_prop_rod_stowed", "hood_prop_rod_clip", "car_door_fl", "car_door_handle_fl", "car_glass_windshield",
             "car_wheel_fl", "car_wheel_fr", "car_wheel_rl", "car_wheel_rr", "car_bay_core_support", "car_bay_cowl",
             "car_bay_strut_tower_l", "car_bay_strut_tower_r"]

# Engine bay landmarks as empties (car-local glTF), for prompt volumes and story beats that frame the bay
BAY_MARKS = {"car_bay_core_support": (0.0, 0.70, cf.BAY_Z[0]), "car_bay_cowl": (0.0, 0.88, cf.BAY_Z[1] - 0.02),
             "car_bay_strut_tower_l": (-0.565, 0.74, cf.STRUT_TOWER_Z), "car_bay_strut_tower_r": (0.565, 0.74, cf.STRUT_TOWER_Z)}

# Prologue marks (car-local glTF). The seated eye looks down its -z, pitched down a little toward the cluster; the
# standing spot is beside the open driver's door, facing forward (fp_controls sitIn). Steam from a boiling radiator
# leaves through the seam between the hood's front edge and the grille, spread across STEAM_HALF_W either side.
SEAT_EYE = (cf.DRIVER_X, 1.21, 0.22)  # about 0.71 m above and 0.14 m behind the hip point, the torso reclined
SEAT_EYE_PITCH_DEG = -13.0
STAND_SPOT = (-1.20, 0.0, 0.10)
STEAM_EMITTER = (0.10, 0.745, cf.HOOD_FRONT[0] - 0.012)
STEAM_HALF_W = 0.45
PROLOGUE_NODES = ["car_seat_eye_fl", "car_stand_fl", "car_steam_emitter"]


def build_prologue_marks(root):
    gw.empty("car_seat_eye_fl", SEAT_EYE, root).rotation_euler.x = math.radians(SEAT_EYE_PITCH_DEG)
    gw.empty("car_stand_fl", STAND_SPOT, root)
    gw.empty("car_steam_emitter", STEAM_EMITTER, root)


def write_contract(nodes):
    data = {
        "glb": "assets/garage_car.glb",
        "units": "meters_gltf_yup",
        "position": list(CAR_POS),
        "size": {"length": cf.LENGTH, "width": cf.WIDTH, "height": cf.HEIGHT},
        "requiredNodes": nodes,
        "hood": {"hingeY": cf.HOOD_HINGE[1], "hingeZ": cf.HOOD_HINGE[0], "openDeg": cf.HOOD_OPEN_DEG},
        "driverDoor": {"node": "car_door_fl", "axis": "y", "openDegMax": 62.0},
        "insideHandles": car_interior.INNER_HANDLES,
        "propRod": {"raised": "hood_prop_rod", "stowed": "hood_prop_rod_stowed",
                    "note": "show one: raised with the hood propped open, stowed with it closed"},
        "seat": {"eye": "car_seat_eye_fl", "stand": "car_stand_fl"},
        "gauges": {k: dict(v, rotate="needle.rotation.z = -radians(sweepDeg) * t, t from 0 to 1 across the scale")
                   for k, v in car_interior.GAUGES.items()},
        "clusterLight": {"materials": car_interior.CLUSTER_LIGHT,
                         "note": "backlit gauge print and needles: material.emissiveIntensity 1 lit, 0 off (garage_world.js turns them off)"},
        "steam": {"node": "car_steam_emitter", "halfWidthX": STEAM_HALF_W, "direction": [0.0, 1.0, -0.25]},
        "collisionBoxes": [],
        "supersedesInGarageGlb": ["prop_car"],
    }
    with open(OUT_JSON, "w") as f:
        json.dump(data, f, indent=1)
        f.write("\n")


def build_coolant_weep_residue(mats, root):
    """Organic asymmetrical crusty pale sage-green/white dried ethylene-glycol weep scale on thermostat & head necks."""
    cx, cy, cz = car_engine.VALVE_C
    bm = gw.new_bm()
    rng = np.random.default_rng(1995)

    def add_crust_patch(center, rad_x, rad_y, rad_z, count, mat_idx=0, flat=(1.5, 0.45, 1.4)):
        for _ in range(count):
            px = center[0] + rng.normal(0.0, rad_x)
            py = center[1] + rng.normal(0.0, rad_y)
            pz = center[2] + rng.normal(0.0, rad_z)
            r0 = 0.0012 + float(rng.random()) * 0.0026
            g = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r0)
            sx_s = flat[0] * (0.75 + rng.random() * 0.65)
            sy_s = flat[1] * (0.70 + rng.random() * 0.60)
            sz_s = flat[2] * (0.75 + rng.random() * 0.65)
            bmesh.ops.scale(bm, vec=(sx_s, sz_s, sy_s), verts=g["verts"])
            bmesh.ops.translate(bm, vec=V((px, py, pz)), verts=g["verts"])
            for f in {f for v in g["verts"] for f in v.link_faces}:
                f.material_index = mat_idx

    # 1. Irregular crusty dried coolant mineral scale hugging the lower-front edge of the aluminum cylinder-head
    #    thermostat outlet neck (-0.308, 0.680, -1.570) and weeping downward in a crusty mineral streak (zero pearl rings!).
    hx, hy, hz = -0.308, 0.680, -1.570
    r_hose = 0.0154
    for ang in np.linspace(-2.1, 0.65, 14):
        if rng.random() < 0.20:
            continue
        jit = float(rng.normal(0.0, 0.08))
        px = hx + float(rng.normal(0.0, 0.004))
        py = hy + r_hose * math.sin(ang + jit)
        pz = hz + r_hose * math.cos(ang + jit)
        add_crust_patch((px, py, pz), 0.0028, 0.0015, 0.0020, 2, mat_idx=0, flat=(1.6, 0.42, 1.1))
    # Powdery dried mineral weep trail down the lower head flange + damp emerald seep bead
    for step in range(8):
        t = step / 7.0
        add_crust_patch((hx + 0.003 - 0.005 * t, hy - 0.015 - 0.022 * t, hz - 0.005 - 0.002 * t),
                        0.0032, 0.0020, 0.0025, 2, mat_idx=0, flat=(1.3, 0.5, 1.2))
    add_crust_patch((hx - 0.001, hy - 0.016, hz - 0.004), 0.0020, 0.0014, 0.0020, 3, mat_idx=1, flat=(1.2, 0.55, 1.2))

    # 2. Asymmetrical dried glycol crust weeping along the leaking front-inboard hose barb & housing seam
    #    (heaviest right where the crack weeps under pressure, sparse/clean elsewhere, zero uniform rings).
    for ang in np.linspace(-2.4, 0.2, 12):
        px = cx + 0.044 + float(rng.normal(0.0, 0.004))
        py = cy + 0.004 + r_hose * math.sin(ang)
        pz = cz + r_hose * math.cos(ang)
        add_crust_patch((px, py, pz), 0.0028, 0.0014, 0.0018, 2, mat_idx=0, flat=(1.6, 0.45, 1.1))
    for step in range(9):
        t = step / 8.0
        add_crust_patch((cx - 0.032 - 0.005 * t, cy + 0.002 - 0.028 * t, cz - 0.036 - 0.002 * t),
                        0.0030, 0.0022, 0.0024, 2, mat_idx=0, flat=(1.2, 0.5, 1.3))
    add_crust_patch((cx - 0.034, cy - 0.010, cz - 0.038), 0.0024, 0.0028, 0.0018, 3, mat_idx=1, flat=(1.1, 0.6, 1.1))

    gw.obj_from_bm("engine_coolant_weep_crust", bm, [mats["coolant_weep"], mats["coolant_weep_wet"]],
                   parent=root, smooth_angle=55.0)


def main():
    gw.reset_scene()
    mats = build_materials()
    world = gw.empty("garage_car")
    root = gw.empty("prop_car", parent=world)
    objs, raw = build_skin(mats, root)
    for side in ("l", "r"):
        build_lamp(raw["headlamp_" + side], "car_headlamp_" + side, mats, root, "head")
        build_lamp(raw["taillamp_" + side], "car_taillamp_" + side, mats, root, "tail")
    build_grille(raw["grille"], mats, root)
    build_wipers(objs, mats, root)
    build_badges(objs, mats, root)
    build_body_details(objs, mats, root)
    build_wheels(mats, root)
    build_wheelhouses(mats, root)
    build_underbody(mats, root)
    build_hood(objs, raw["hood_skin_src"], mats, root)
    build_doors(objs, mats, root)
    for name, p in BAY_MARKS.items():
        gw.empty(name, p, root)
    build_prologue_marks(root)
    if os.environ.get("EPIPHANY_CAR_PARTS", "1") == "1":
        car_engine.build_engine_bay(root)
        build_coolant_weep_residue(mats, root)
        car_interior.build_interior(root)
    nodes = CAR_NODES + PROLOGUE_NODES + car_engine.ENGINE_NODES + car_interior.INTERIOR_NODES
    dup = [o.name for o in bpy.data.objects if "." in o.name and not o.name.startswith("_")]
    assert not dup, f"renamed duplicate objects: {dup}"
    assert bpy.data.objects["car_hood"].type == "EMPTY" and bpy.data.objects["car_door_fl"].type == "EMPTY"
    missing = [n for n in nodes if n not in bpy.data.objects]
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
    print(f"[car] total triangles {tris}; missing nodes {missing}")
    prev = os.environ.get("EPIPHANY_PREVIEW")
    if os.environ.get("EPIPHANY_NO_EXPORT") != "1" and not missing:
        root.location = gw.g2b(*CAR_POS)
        write_contract(nodes)
        gw.export_glb(OUT_GLB)
        root.location = (0, 0, 0)
    if prev:
        if os.environ.get("EPIPHANY_HOOD_CLOSED") == "1":  # the prologue's state: hood down, prop rod stowed
            bpy.data.objects["car_hood"].rotation_euler.x = 0.0
            bpy.data.objects["hood_prop_rod"].hide_render = True
        else:
            bpy.data.objects["hood_prop_rod_stowed"].hide_render = True
        for o in bpy.data.objects:  # Cycles glass would shade the cabin; the game's glass does not
            if o.type == "MESH" and any(s.material and s.material.node_tree and
                                        s.material.node_tree.nodes.get("Principled BSDF") and
                                        s.material.node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value > 0.5
                                        for s in o.material_slots):
                o.visible_shadow = False
        fbm = gw.new_bm()
        gw.bm_box(fbm, (0, -0.01, 0), (12, 0.02, 12))
        gw.obj_from_bm("_preview_floor", fbm, [gw.pbr_material("_floor", base=(0.35, 0.34, 0.32), roughness=0.8)])
        lights = [((0.0, 2.6, 0.0), 1800, (1.0, 0.96, 0.9), 0.6), ((-3.0, 1.8, -3.0), 900, (0.9, 0.95, 1.0), 1.0),
                  ((3.0, 1.2, 2.5), 500, (1.0, 0.9, 0.8), 1.0)]
        if os.environ.get("EPIPHANY_PREVIEW_NIGHT") == "1":  # before dawn in a lot: one distant sodium lamp
            lights = [((-4.0, 6.0, -14.0), 9000, (1.0, 0.72, 0.42), 0.5)]
        views = {
            "front34": ((-3.2, 1.55, -4.3), (0.0, 0.65, -0.3), 32),
            "side": ((-5.6, 1.0, 0.0), (0.0, 0.70, 0.0), 30),
            "rear34": ((3.0, 1.5, 4.4), (0.0, 0.70, 0.3), 32),
            "bay": ((-0.9, 1.6, -2.75), (0.0, 0.6, -1.45), 24),
            "wheel": ((-1.9, 0.75, -2.1), (-0.8, 0.35, -1.31), 30),
            "lamp": ((-1.2, 0.95, -3.0), (-0.5, 0.64, -2.08), 40),
            "nose": ((0.35, 0.85, -3.05), (0.15, 0.45, -2.2), 34),
            "drain_kneel": ((0.30, 0.38, -2.75), (0.48, 0.18, -1.99), 40),
            "hood_under": ((0.55, 1.0, -2.95), (0.0, 1.42, -1.55), 42),
            "cabin": ((-1.55, 1.45, -0.05), (-0.25, 0.85, -0.45), 22),
            "jamb": ((-1.85, 1.35, 0.75), (-0.70, 0.75, -0.30), 24),
            "interior": ((0.0, 1.30, 0.75), (0.0, 0.85, -0.6), 20),
            "seat": (SEAT_EYE, (cf.DRIVER_X, 0.98, -0.80), 30),
            "cluster": (SEAT_EYE, (cf.DRIVER_X, 0.885, -0.635), 60),
            "seat_wide": (SEAT_EYE, (cf.DRIVER_X + 0.15, 1.10, -0.80), 16),
            "seat_night": (SEAT_EYE, (cf.DRIVER_X, 0.98, -0.80), 30),
            "dash_top": ((0.30, 1.30, -0.15), (0.0, 0.93, -0.80), 26),
            "a_pillar": ((-0.20, 1.20, 0.05), (-0.62, 1.10, -0.60), 30),
            "prop_rod": ((1.15, 1.00, -2.30), (0.30, 0.80, -1.75), 30),
            "door_inner": ((-1.75, 1.15, 0.45), (-1.10, 0.85, -0.55), 30),
        }
        only = os.environ.get("EPIPHANY_VIEWS")
        for name, (cam, look, lens) in views.items():
            if only and name not in only.split(","):
                continue
            gw.preview_render(f"{prev}_{name}.png", cam, look, lights, lens=lens, size=(960, 640), samples=16)


if __name__ == "__main__":
    main()
