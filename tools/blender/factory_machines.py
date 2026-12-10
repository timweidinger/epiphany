#!/usr/bin/env python3
"""
Epiphany Act 3+: Photorealistic Industrial Factory Equipment, 6-Axis Robotics & AGV Suite (Blender 5.2 LTS)

Exports (relative to repo root):
  - assets/factory_machines.glb (Draco-compressed, <= 5.5 MB)

Coordinate convention (glTF Y-up meters):
  - Floor rests at y = 0.0.
  - Local +X is forward (conveyor/flow direction East = rotY 0; AGV driving forward along +X).
  - Local +Z faces the main center aisle on Line A (viewing windows, HMI pendants, gauges).

Top-level glTF hierarchy:
  - mach_cnc        (Haas-Style VF-3 5-Axis CNC Machining Center) -> cnc_spindle, cnc_carousel, cnc_beacon
  - mach_swiss      (Swiss-32 Bar-Fed Turning Center)             -> swiss_spindle, swiss_beacon
  - mach_robot      (FANUC/KUKA 6-Axis Industrial Robot + Cell)   -> robot_waist -> robot_shoulder -> robot_elbow, robot_beacon
  - mach_wash       (Ultrasonic Wash & Hard-Anodize Tunnel)       -> wash_beacon
  - mach_leak       (Helium Mass-Spec Leak Tester)                -> leak_ram, leak_beacon
  - mach_feeder     (Heavy-Duty Billet Destacker Magazine)        -> feeder_pusher, feeder_beacon
  - mach_palletizer (Heavy Gantry Robotic Palletizer)             -> pallet_head, pallet_beacon
  - mach_buffer     (Multi-Tier Rotary WIP Accumulator Rack)      -> buffer_rotor, buffer_beacon
  - agv_tug         (Industrial Autonomous Mobile Robot / AGV)    -> agv_wheel_fl/fr/rl/rr, agv_lidar_f/r, agv_beacon_spin, agv_cargo_pallet, agv_cargo_billet
"""

import math
import os
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_GLB = os.path.join(REPO_ROOT, "assets", "factory_machines.glb")
os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)


# ---------------------------------------------------------------------------
# Coordinate Helpers: glTF Y-up (gx, gy, gz) -> Blender Z-up (bx, by, bz)
# ---------------------------------------------------------------------------
def g2b(gx, gy, gz):
    return Vector((gx, -gz, gy))


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


# ---------------------------------------------------------------------------
# Compact 5x7 Pixel Font & Procedural Decal/LCD Rasterizer (Pure NumPy)
# ---------------------------------------------------------------------------
_FONT_5X7 = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10011", "10101", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    "/": ["00001", "00010", "00010", "00100", "01000", "01000", "10000"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    ":": ["00000", "01100", "01100", "00000", "01100", "01100", "00000"],
    "|": ["00100", "00100", "00100", "00100", "00100", "00100", "00100"],
    "%": ["11001", "11010", "00010", "00100", "01000", "01011", "10011"],
    "#": ["01010", "11111", "01010", "01010", "11111", "01010", "00000"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    "+": ["00000", "00100", "00100", "11111", "00100", "00100", "00000"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def _draw_rect(img, x0, y0, x1, y1, color):
    h, w, _ = img.shape
    ix0, ix1 = max(0, int(x0)), min(w, int(x1))
    by0 = max(0, h - int(y1))
    by1 = min(h, h - int(y0))
    if ix1 > ix0 and by1 > by0:
        img[by0:by1, ix0:ix1, :] = color


def _draw_text(img, x, y, text, scale, color, center_w=None):
    text = text.upper()
    char_w = 6 * scale
    total_w = max(0, len(text) * char_w - scale)
    start_x = int(x if center_w is None else x + (center_w - total_w) * 0.5)
    for ci, ch in enumerate(text):
        glyph = _FONT_5X7.get(ch, _FONT_5X7[" "])
        gx = start_x + ci * char_w
        for r, row in enumerate(glyph):
            for c, bit in enumerate(row):
                if bit == "1":
                    px0 = gx + c * scale
                    py0 = int(y) + r * scale
                    _draw_rect(img, px0, py0, px0 + scale, py0 + scale, color)


# ---------------------------------------------------------------------------
# Procedural NumPy Multi-Channel PBR Texture Generators
# ---------------------------------------------------------------------------
def _tile_noise(size, freq, seed):
    rng = np.random.default_rng(seed)
    grid = rng.random((freq, freq), dtype=np.float32)
    coords = np.linspace(0, freq, size, endpoint=False, dtype=np.float32)
    x0 = np.floor(coords).astype(np.int32) % freq
    x1 = (x0 + 1) % freq
    fx = coords - np.floor(coords)
    fx = fx * fx * (3.0 - 2.0 * fx)
    g00 = grid[np.ix_(x0, x0)]
    g10 = grid[np.ix_(x1, x0)]
    g01 = grid[np.ix_(x0, x1)]
    g11 = grid[np.ix_(x1, x1)]
    a = g00 * (1.0 - fx[:, None]) + g10 * fx[:, None]
    b = g01 * (1.0 - fx[:, None]) + g11 * fx[:, None]
    return a * (1.0 - fx[None, :]) + b * fx[None, :]


def _fbm(size, octaves, seed):
    out = np.zeros((size, size), dtype=np.float32)
    amp = 0.5
    tot = 0.0
    for i, freq in enumerate(octaves):
        out += amp * _tile_noise(size, freq, seed + i * 113)
        tot += amp
        amp *= 0.52
    return out / max(tot, 1e-6)


def _height_to_normal(height, strength=2.4):
    gy = np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)
    gx = np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)
    return np.clip(rgb, 0.0, 1.0)


def _make_image(name, rgb, colorspace="sRGB"):
    h, w, _ = rgb.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(rgb, 0.0, 1.0)
    img = bpy.data.images.new(name, width=w, height=h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img


def make_pbr_mat(name, base_img=None, base_rgb=None, orm_img=None, normal_img=None,
                 roughness=0.45, metallic=0.2, normal_strength=0.65,
                 clearcoat=0.0, coat_roughness=0.10, emissive_img=None,
                 emissive_rgb=None, emissive_strength=0.0, alpha=1.0):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic

    if base_img is not None:
        t_col = nt.nodes.new("ShaderNodeTexImage")
        t_col.image = base_img
        nt.links.new(t_col.outputs["Color"], bsdf.inputs["Base Color"])
    elif base_rgb is not None:
        bsdf.inputs["Base Color"].default_value = (*base_rgb, 1.0)

    if orm_img is not None:
        t_orm = nt.nodes.new("ShaderNodeTexImage")
        t_orm.image = orm_img
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        sep.mode = "RGB"
        nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    if normal_img is not None:
        t_nrm = nt.nodes.new("ShaderNodeTexImage")
        t_nrm.image = normal_img
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = normal_strength
        nt.links.new(t_nrm.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    if clearcoat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = clearcoat
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness

    if emissive_img is not None:
        t_em = nt.nodes.new("ShaderNodeTexImage")
        t_em.image = emissive_img
        nt.links.new(t_em.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = max(emissive_strength, 1.0)
    elif emissive_rgb is not None and emissive_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (*emissive_rgb, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emissive_strength

    if alpha < 0.999:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"

    return mat


def _build_lcd_image(name, header, lines, accent_rgb, status_text, bar_fill=0.76):
    w, h = 512, 384
    img = np.zeros((h, w, 3), dtype=np.float32)
    img[:, :] = (0.03, 0.06, 0.09)
    # Subtle CRT/LCD scanline tint
    img[::4, :, :] *= 0.84
    # Outer bezel border
    _draw_rect(img, 6, 6, w - 6, 12, accent_rgb)
    _draw_rect(img, 6, h - 12, w - 6, h - 6, accent_rgb)
    _draw_rect(img, 6, 6, 12, h - 6, accent_rgb)
    _draw_rect(img, w - 12, 6, w - 6, h - 6, accent_rgb)
    # Header bar
    _draw_rect(img, 14, 14, w - 14, 62, (0.08, 0.14, 0.21))
    _draw_text(img, 26, 26, header, 3, accent_rgb)
    # Telemetry lines
    y = 84
    for idx, line in enumerate(lines):
        col = (0.34, 0.95, 0.72) if idx == 0 else ((0.96, 0.82, 0.42) if idx == 1 else (0.72, 0.84, 0.94))
        _draw_text(img, 28, y, line, 3, col)
        y += 40
    # Load bar frame
    _draw_rect(img, 28, h - 102, w - 28, h - 68, (0.08, 0.12, 0.17))
    fill_x = int(32 + (w - 64) * bar_fill)
    _draw_rect(img, 32, h - 98, fill_x, h - 72, (0.20, 0.88, 0.62))
    # Status footer pill
    _draw_rect(img, 28, h - 54, w - 28, h - 20, (0.06, 0.22, 0.16))
    _draw_text(img, 28, h - 46, status_text, 3, (0.42, 0.98, 0.76), center_w=w - 56)
    return _make_image(name, img, "sRGB")


def _build_badge_image(name, title, subtitle, bg_rgb, stripe_rgb, ink_rgb):
    w, h = 512, 128
    img = np.zeros((h, w, 3), dtype=np.float32)
    img[:, :] = bg_rgb
    # Brushed subtle horizontal streaks
    rng = np.random.default_rng(abs(hash(name)) % 100000)
    streak = rng.uniform(-0.025, 0.025, (h, 1, 1)).astype(np.float32)
    img = np.clip(img + streak, 0.0, 1.0)
    _draw_rect(img, 0, 0, w, 12, stripe_rgb)
    _draw_rect(img, 0, h - 10, w, h, stripe_rgb)
    _draw_text(img, 0, 26, title, 5, ink_rgb, center_w=w)
    _draw_text(img, 0, 78, subtitle, 3, stripe_rgb, center_w=w)
    return _make_image(name, img, "sRGB")


def _build_gauge_image(name):
    s = 256
    img = np.ones((s, s, 3), dtype=np.float32) * 0.92
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    cx = cy = s * 0.5
    dx = xx - cx
    dy = yy - cy
    r = np.sqrt(dx * dx + dy * dy)
    # Dark steel bezel ring
    bezel = (r > s * 0.43) & (r <= s * 0.50)
    img[bezel] = (0.14, 0.17, 0.21)
    # Red danger arc on upper right
    ang = np.arctan2(dy, dx)
    red_arc = (r > s * 0.34) & (r < s * 0.40) & (ang > -0.35) & (ang < 0.75)
    img[red_arc] = (0.82, 0.16, 0.12)
    # Tick marks
    for k in range(11):
        a = -2.35 + k * (4.70 / 10.0)
        for rad in range(int(s * 0.31), int(s * 0.41)):
            px = int(cx + math.cos(a) * rad)
            py = int(cy + math.sin(a) * rad)
            if 1 <= px < s - 1 and 1 <= py < s - 1:
                img[py - 1:py + 2, px - 1:px + 2] = (0.10, 0.12, 0.14)
    # Needle pointing to nominal green/center-right
    na = 0.28
    for rad in range(0, int(s * 0.34)):
        px = int(cx + math.cos(na) * rad)
        py = int(cy + math.sin(na) * rad)
        if 2 <= px < s - 2 and 2 <= py < s - 2:
            img[py - 2:py + 3, px - 2:px + 3] = (0.85, 0.16, 0.10)
    # Center pivot cap
    img[r < s * 0.06] = (0.12, 0.14, 0.18)
    _draw_text(img, 0, int(s * 0.68), "BAR/PSI", 2, (0.14, 0.16, 0.20), center_w=s)
    return _make_image(name, img, "sRGB")


def _build_warning_decal_image(name):
    s = 256
    img = np.zeros((s, s, 3), dtype=np.float32)
    img[:, :] = (0.92, 0.70, 0.08)
    _draw_rect(img, 8, 8, s - 8, 22, (0.08, 0.09, 0.10))
    _draw_rect(img, 8, s - 22, s - 8, s - 8, (0.08, 0.09, 0.10))
    _draw_rect(img, 8, 8, 22, s - 8, (0.08, 0.09, 0.10))
    _draw_rect(img, s - 22, 8, s - 8, s - 8, (0.08, 0.09, 0.10))
    _draw_rect(img, 24, 26, s - 24, 78, (0.08, 0.09, 0.10))
    _draw_text(img, 24, 38, "CAUTION", 4, (0.95, 0.74, 0.12), center_w=s - 48)
    _draw_text(img, 24, 102, "AUTO START", 3, (0.08, 0.09, 0.10), center_w=s - 48)
    _draw_text(img, 24, 144, "480V 3-PH", 3, (0.08, 0.09, 0.10), center_w=s - 48)
    _draw_text(img, 24, 186, "PINCH ZONE", 3, (0.76, 0.10, 0.08), center_w=s - 48)
    return _make_image(name, img, "sRGB")


def _build_meridian_carton_maps():
    s = 512
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    fiber = _fbm(s, [8, 24, 64], 812)
    flute = np.sin(xx * (2.0 * math.pi * 48.0 / s)) * 0.5 + 0.5

    # Corrugated kraft cardboard base
    base = np.zeros((s, s, 3), dtype=np.float32)
    base[:, :, 0] = 0.56 + (fiber - 0.5) * 0.10 + (flute - 0.5) * 0.025
    base[:, :, 1] = 0.42 + (fiber - 0.5) * 0.08 + (flute - 0.5) * 0.020
    base[:, :, 2] = 0.26 + (fiber - 0.5) * 0.06 + (flute - 0.5) * 0.014

    # Dark kraft box edges & seam flap
    _draw_rect(base, 0, 0, s, 10, (0.32, 0.23, 0.14))
    _draw_rect(base, 0, s - 10, s, s, (0.32, 0.23, 0.14))
    _draw_rect(base, 0, 0, 10, s, (0.32, 0.23, 0.14))
    _draw_rect(base, s - 10, 0, s, s, (0.32, 0.23, 0.14))
    # Packing tape strip near top
    _draw_rect(base, 10, 14, s - 10, 52, (0.68, 0.56, 0.38))

    # Black polypropylene strapping bands (2 vertical straps)
    _draw_rect(base, 92, 0, 110, s, (0.08, 0.09, 0.10))
    _draw_rect(base, s - 110, 0, s - 92, s, (0.08, 0.09, 0.10))

    # Crisp white shipping manifest label in center
    _draw_rect(base, 128, 108, s - 128, s - 96, (0.93, 0.94, 0.95))
    _draw_rect(base, 128, 108, s - 128, 162, (0.08, 0.11, 0.16))
    _draw_text(base, 128, 122, "MERIDIAN AUTO", 3, (0.96, 0.76, 0.26), center_w=s - 256)
    _draw_text(base, 144, 182, "DETROIT TIER-1", 2, (0.10, 0.12, 0.15))
    _draw_text(base, 144, 212, "THERMOLOCK-82", 2, (0.10, 0.12, 0.15))
    _draw_text(base, 144, 242, "LOT #8204 QTY:24", 2, (0.20, 0.24, 0.28))

    # High-contrast shipping barcode
    rng = np.random.default_rng(771)
    bx = 148
    while bx < s - 152:
        bw = int(rng.choice([3, 5, 8]))
        _draw_rect(base, bx, 284, bx + bw, 368, (0.06, 0.07, 0.08))
        bx += bw + int(rng.choice([3, 5, 7]))

    h_map = flute * 0.45 + fiber * 0.55
    nrm = _height_to_normal(h_map, strength=1.8)
    return _make_image("tex_carton_albedo", base, "sRGB"), _make_image("tex_carton_norm", nrm, "Non-Color")


def _load_plate_rgb(filename, target_size=512):
    path = os.path.join(REPO_ROOT, "assets", "pbr_plates", filename)
    if not os.path.exists(path):
        return None
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size[0], img.size[1]
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    arr = px.reshape((h, w, 4))[:, :, :3].copy()
    if w == target_size * 2 and h == target_size * 2:
        arr = arr.reshape((target_size, 2, target_size, 2, 3)).mean(axis=(1, 3))
    elif w != target_size or h != target_size:
        yi = np.linspace(0, h - 1, target_size).astype(np.int32)
        xi = np.linspace(0, w - 1, target_size).astype(np.int32)
        arr = arr[np.ix_(yi, xi)]
    return np.clip(arr, 0.0, 1.0)


def build_materials():
    mats = {}

    # 1. Real Macro Photographic Anisotropic Brushed 316 Stainless Steel (512x512)
    s5 = 512
    steel_plate = _load_plate_rgb("cnc_brushed_steel.jpg", s5)
    if steel_plate is not None:
        lum_st = steel_plate[:, :, 0] * 0.299 + steel_plate[:, :, 1] * 0.587 + steel_plate[:, :, 2] * 0.114
        lum_st_n = np.clip((lum_st - float(np.mean(lum_st))) * 1.65 + 0.5, 0.0, 1.0)
        # Neutral rich machined 316 stainless steel (zero cold baby-blue cast!)
        st_alb = np.stack([
            np.clip(steel_plate[:, :, 0] * 0.98 + 0.04, 0.26, 0.78),
            np.clip(steel_plate[:, :, 1] * 0.99 + 0.04, 0.27, 0.79),
            np.clip(steel_plate[:, :, 2] * 1.00 + 0.04, 0.28, 0.81),
        ], axis=-1)
        st_orm = np.stack([
            np.ones((s5, s5), dtype=np.float32),
            np.clip(0.26 + (1.0 - lum_st_n) * 0.18, 0.20, 0.48),
            np.full((s5, s5), 0.90, dtype=np.float32),
        ], axis=-1)
        st_nrm_img = _make_image("tex_stainless_norm", _height_to_normal(lum_st_n, 2.2), "Non-Color")
    else:
        rng = np.random.default_rng(101)
        row_streaks = rng.normal(0.0, 0.055, (s5, 1)).astype(np.float32)
        fine_brush = _tile_noise(s5, 64, 102) * 0.4 + _tile_noise(s5, 128, 103) * 0.6
        brush_h = np.clip(0.5 + row_streaks * 2.2 + (fine_brush - 0.5) * 0.28, 0.0, 1.0)
        st_alb = np.stack([
            np.clip(0.52 + (brush_h - 0.5) * 0.16, 0.34, 0.72),
            np.clip(0.53 + (brush_h - 0.5) * 0.16, 0.35, 0.73),
            np.clip(0.55 + (brush_h - 0.5) * 0.16, 0.37, 0.75),
        ], axis=-1)
        st_orm = np.stack([
            np.ones((s5, s5), dtype=np.float32),
            np.clip(0.22 + (1.0 - brush_h) * 0.16, 0.16, 0.42),
            np.full((s5, s5), 0.94, dtype=np.float32),
        ], axis=-1)
        st_nrm_img = _make_image("tex_stainless_norm", _height_to_normal(brush_h, 2.0), "Non-Color")

    mats["stainless"] = make_pbr_mat(
        "mat_stainless_brushed",
        base_img=_make_image("tex_stainless_alb", st_alb, "sRGB"),
        orm_img=_make_image("tex_stainless_orm", st_orm, "Non-Color"),
        normal_img=st_nrm_img,
        normal_strength=0.46,
    )
    mats["chrome"] = make_pbr_mat(
        "mat_chrome_polished",
        base_rgb=(0.80, 0.82, 0.85),
        normal_img=st_nrm_img,
        roughness=0.12,
        metallic=0.97,
        normal_strength=0.18,
    )
    mats["brass"] = make_pbr_mat(
        "mat_brass_turned",
        base_rgb=(0.82, 0.62, 0.22),
        normal_img=st_nrm_img,
        roughness=0.18,
        metallic=0.95,
        normal_strength=0.28,
    )

    # 2. Real Macro Photographic Industrial Powder-Coat Enamel Plate (512x512)
    s2 = 512
    enamel_plate = _load_plate_rgb("industrial_enamel_metal.jpg", s2)
    pc_wear = _fbm(s2, [4, 12, 28, 56], 202)
    pc_smudge = np.clip((_fbm(s2, [6, 14, 30], 209) - 0.56) * 2.8, 0.0, 1.0)
    if enamel_plate is not None:
        en_lum = enamel_plate[:, :, 0] * 0.299 + enamel_plate[:, :, 1] * 0.587 + enamel_plate[:, :, 2] * 0.114
        en_norm = np.clip((en_lum - float(np.mean(en_lum))) * 1.9 + 0.5, 0.0, 1.0)
        pc_norm_img = _make_image("tex_powdercoat_norm", _height_to_normal(en_norm, 2.2), "Non-Color")
    else:
        en_norm = _fbm(s2, [16, 32, 64, 128], 201)
        pc_norm_img = _make_image("tex_powdercoat_norm", _height_to_normal(en_norm, 1.8), "Non-Color")

    # Haas Automotive Warm Off-White / Satin Light Titanium Two-Tone Powder-Coat Enamel (matches DSLR Haas CNC ref!)
    iv_alb = np.stack([
        np.clip(0.68 + (en_norm - 0.5) * 0.05 + (pc_wear - 0.5) * 0.06 - pc_smudge * 0.12, 0.40, 0.76),
        np.clip(0.68 + (en_norm - 0.5) * 0.05 + (pc_wear - 0.5) * 0.06 - pc_smudge * 0.12, 0.40, 0.76),
        np.clip(0.66 + (en_norm - 0.5) * 0.05 + (pc_wear - 0.5) * 0.06 - pc_smudge * 0.11, 0.38, 0.74),
    ], axis=-1)
    iv_orm = np.stack([
        np.ones((s2, s2), dtype=np.float32),
        np.clip(0.38 + (1.0 - en_norm) * 0.14 + pc_smudge * 0.16, 0.28, 0.64),
        np.full((s2, s2), 0.08, dtype=np.float32),
    ], axis=-1)
    mats["sheet_ivory"] = make_pbr_mat(
        "mat_sheet_ivory",
        base_img=_make_image("tex_ivory_alb", iv_alb, "sRGB"),
        orm_img=_make_image("tex_ivory_orm", iv_orm, "Non-Color"),
        normal_img=pc_norm_img,
        normal_strength=0.26,
        clearcoat=0.30,
        coat_roughness=0.28,
    )

    # Automotive Deep Charcoal-Black Powder-Coated Sheet Metal (Haas lower skirt & door frames from DSLR ref!)
    if enamel_plate is not None:
        ch_alb = np.stack([
            np.clip(enamel_plate[:, :, 0] * 0.40 - pc_smudge * 0.03, 0.04, 0.18),
            np.clip(enamel_plate[:, :, 1] * 0.41 - pc_smudge * 0.03, 0.05, 0.19),
            np.clip(enamel_plate[:, :, 2] * 0.43 - pc_smudge * 0.03, 0.05, 0.21),
        ], axis=-1)
    else:
        ch_alb = np.stack([
            np.clip(0.09 + (pc_wear - 0.5) * 0.04, 0.04, 0.16),
            np.clip(0.10 + (pc_wear - 0.5) * 0.04, 0.05, 0.17),
            np.clip(0.11 + (pc_wear - 0.5) * 0.04, 0.06, 0.18),
        ], axis=-1)
    ch_orm = np.stack([
        np.ones((s2, s2), dtype=np.float32),
        np.clip(0.42 + (1.0 - en_norm) * 0.16 - pc_smudge * 0.08, 0.28, 0.64),
        np.full((s2, s2), 0.28, dtype=np.float32),
    ], axis=-1)
    mats["sheet_charcoal"] = make_pbr_mat(
        "mat_sheet_charcoal",
        base_img=_make_image("tex_charcoal_alb", ch_alb, "sRGB"),
        orm_img=_make_image("tex_charcoal_orm", ch_orm, "Non-Color"),
        normal_img=pc_norm_img,
        normal_strength=0.38,
        clearcoat=0.28,
        coat_roughness=0.30,
    )

    # 3. Deep Satin Gunmetal Sand-Cast Iron & Heavy Welded Steel Pedestals (#1c2026, roughness 0.42, metalness 0.78)
    ci_h = _fbm(s2, [12, 28, 64], 305) * 0.55 + en_norm * 0.45
    ci_alb = np.stack([
        np.clip(0.11 + (ci_h - 0.5) * 0.06, 0.06, 0.19),
        np.clip(0.12 + (ci_h - 0.5) * 0.06, 0.07, 0.20),
        np.clip(0.13 + (ci_h - 0.5) * 0.06, 0.08, 0.22),
    ], axis=-1)
    ci_orm = np.stack([
        np.ones((s2, s2), dtype=np.float32),
        np.clip(0.42 + (ci_h - 0.5) * 0.20 - pc_smudge * 0.12, 0.24, 0.62),
        np.full((s2, s2), 0.78, dtype=np.float32),
    ], axis=-1)
    mats["cast_iron"] = make_pbr_mat(
        "mat_cast_iron",
        base_img=_make_image("tex_castiron_alb", ci_alb, "sRGB"),
        orm_img=_make_image("tex_castiron_orm", ci_orm, "Non-Color"),
        normal_img=_make_image("tex_castiron_norm", _height_to_normal(ci_h, 2.8), "Non-Color"),
        normal_strength=0.54,
    )

    # 4. Rich Caterpillar Safety-Yellow Industrial Enamel with Subtle Edge Wear
    yw_edge = np.clip((pc_wear - 0.64) * 3.0, 0.0, 1.0)
    yw_alb = np.stack([
        np.clip(0.82 - yw_edge * 0.34, 0.34, 0.88),
        np.clip(0.56 - yw_edge * 0.26, 0.24, 0.64),
        np.clip(0.05 + yw_edge * 0.10, 0.02, 0.28),
    ], axis=-1)
    yw_orm = np.stack([
        np.ones((s2, s2), dtype=np.float32),
        np.clip(0.28 + yw_edge * 0.24, 0.20, 0.58),
        np.clip(0.16 + yw_edge * 0.50, 0.14, 0.74),
    ], axis=-1)
    mats["safety_yellow"] = make_pbr_mat(
        "mat_safety_yellow",
        base_img=_make_image("tex_yellow_alb", yw_alb, "sRGB"),
        orm_img=_make_image("tex_yellow_orm", yw_orm, "Non-Color"),
        normal_img=pc_norm_img,
        normal_strength=0.32,
        clearcoat=0.48,
        coat_roughness=0.20,
    )

    # 5. Deep Industrial FANUC / KUKA Safety-Orange Cast Aluminum Powder Coat
    fo_alb = np.stack([
        np.clip(0.84 + (pc_wear - 0.5) * 0.08 - pc_smudge * 0.10, 0.60, 0.92),
        np.clip(0.28 + (pc_wear - 0.5) * 0.06 - pc_smudge * 0.06, 0.16, 0.38),
        np.clip(0.03 + (pc_wear - 0.5) * 0.03, 0.01, 0.09),
    ], axis=-1)
    fo_orm = np.stack([
        np.ones((s2, s2), dtype=np.float32),
        np.clip(0.26 + (pc_wear - 0.5) * 0.16, 0.18, 0.44),
        np.full((s2, s2), 0.26, dtype=np.float32),
    ], axis=-1)
    mats["fanuc_orange"] = make_pbr_mat(
        "mat_fanuc_orange",
        base_img=_make_image("tex_fanuc_alb", fo_alb, "sRGB"),
        orm_img=_make_image("tex_fanuc_orm", fo_orm, "Non-Color"),
        normal_img=pc_norm_img,
        normal_strength=0.34,
        clearcoat=0.55,
        coat_roughness=0.18,
    )

    # 6. Industrial Rack Blue, Coolant Blue & Deep Crimson Scrap Bin
    mats["rack_blue"] = make_pbr_mat(
        "mat_rack_blue",
        base_rgb=(0.08, 0.24, 0.44),
        normal_img=pc_norm_img,
        roughness=0.36,
        metallic=0.32,
        normal_strength=0.32,
        clearcoat=0.38,
        coat_roughness=0.24,
    )
    mats["nozzle_blue"] = make_pbr_mat(
        "mat_nozzle_blue",
        base_rgb=(0.07, 0.36, 0.72),
        roughness=0.30,
        metallic=0.08,
    )
    mats["scrap_red"] = make_pbr_mat(
        "mat_scrap_red",
        base_rgb=(0.34, 0.045, 0.04),
        normal_img=pc_norm_img,
        roughness=0.56,
        metallic=0.10,
        normal_strength=0.34,
    )

    # 7. Braided Copper / Stainless High-Pressure Piping (512x512)
    yy2, xx2 = np.mgrid[0:s2, 0:s2].astype(np.float32)
    braid = (np.sin((xx2 + yy2) * (2.0 * math.pi * 12.0 / s2)) * 0.5 + 0.5) * 0.55 + \
            (np.sin((xx2 - yy2) * (2.0 * math.pi * 12.0 / s2)) * 0.5 + 0.5) * 0.45
    cu_alb = np.stack([
        np.clip(0.72 + (braid - 0.5) * 0.20, 0.48, 0.88),
        np.clip(0.36 + (braid - 0.5) * 0.14, 0.22, 0.52),
        np.clip(0.18 + (braid - 0.5) * 0.09, 0.10, 0.30),
    ], axis=-1)
    mats["copper"] = make_pbr_mat(
        "mat_copper_braid",
        base_img=_make_image("tex_copper_alb", cu_alb, "sRGB"),
        normal_img=_make_image("tex_copper_norm", _height_to_normal(braid, 2.2), "Non-Color"),
        roughness=0.22,
        metallic=0.95,
        normal_strength=0.48,
    )

    # 8. Molded Vulcanized Rubber / Corrugated Cable Dress-Pack Conduit
    rib_h = (np.sin(yy2 * (2.0 * math.pi * 16.0 / s2)) * 0.5 + 0.5) * 0.70 + _fbm(s2, [12, 32], 404) * 0.30
    mats["rubber"] = make_pbr_mat(
        "mat_rubber_ribbed",
        base_rgb=(0.06, 0.07, 0.08),
        normal_img=_make_image("tex_rubber_norm", _height_to_normal(rib_h, 2.4), "Non-Color"),
        roughness=0.84,
        metallic=0.04,
        normal_strength=0.58,
    )

    # 9. Wide Anti-Aliased Hazard Chevron Stripes (smooth blended edges to eliminate grazing shimmer!)
    phase = np.mod((xx2 + yy2) / 128.0, 1.0)
    # Smooth band mask with soft 6% transition edges
    edge_a = np.clip((phase - 0.03) / 0.05, 0.0, 1.0)
    edge_b = np.clip((0.50 - phase) / 0.05, 0.0, 1.0)
    stripe_t = np.minimum(edge_a, edge_b)
    stripe_t = stripe_t * stripe_t * (3.0 - 2.0 * stripe_t)
    amber_c = np.array([0.78, 0.52, 0.07], dtype=np.float32)
    dark_c = np.array([0.07, 0.08, 0.10], dtype=np.float32)
    hz_alb = dark_c[None, None, :] * (1.0 - stripe_t[:, :, None]) + amber_c[None, None, :] * stripe_t[:, :, None]
    hz_alb = np.clip(hz_alb - (pc_wear[:, :, None] - 0.5) * 0.08, 0.04, 0.86)
    mats["hazard"] = make_pbr_mat(
        "mat_hazard_chevron",
        base_img=_make_image("tex_hazard_alb", hz_alb, "sRGB"),
        normal_img=pc_norm_img,
        roughness=0.42,
        metallic=0.12,
        normal_strength=0.24,
    )

    # 10. Realistic Kiln-Dried Wooden Euro-Pallet Pine Grain
    w_grain = np.sin(xx2 * (2.0 * math.pi * 10.0 / s2) + _fbm(s2, [4, 10], 505) * 4.5) * 0.5 + 0.5
    w_fine = _fbm(s2, [8, 24, 48], 506)
    w_h = w_grain * 0.55 + w_fine * 0.45
    wd_alb = np.stack([
        np.clip(0.50 + (w_h - 0.5) * 0.18, 0.28, 0.66),
        np.clip(0.36 + (w_h - 0.5) * 0.14, 0.20, 0.50),
        np.clip(0.20 + (w_h - 0.5) * 0.09, 0.10, 0.32),
    ], axis=-1)
    mats["wood_pallet"] = make_pbr_mat(
        "mat_wood_pallet",
        base_img=_make_image("tex_wood_alb", wd_alb, "sRGB"),
        normal_img=_make_image("tex_wood_norm", _height_to_normal(w_h, 2.2), "Non-Color"),
        roughness=0.82,
        metallic=0.02,
        normal_strength=0.52,
    )

    # 11. Meridian Auto Strapped Corrugated Shipping Carton
    carton_alb, carton_nrm = _build_meridian_carton_maps()
    mats["carton"] = make_pbr_mat(
        "mat_carton_meridian",
        base_img=carton_alb,
        normal_img=carton_nrm,
        roughness=0.84,
        metallic=0.02,
        normal_strength=0.40,
    )

    # 12. Tinted Safety Polycarbonate Glass & Warm Amber-Lit Internal CNC Worklights / LEDs / Displays
    mats["glass_tinted"] = make_pbr_mat(
        "mat_glass_tinted",
        base_rgb=(0.10, 0.14, 0.18),
        roughness=0.05,
        metallic=0.14,
        alpha=0.20,
    )
    mats["glass_lidar"] = make_pbr_mat(
        "mat_glass_lidar",
        base_rgb=(0.05, 0.12, 0.16),
        roughness=0.05,
        metallic=0.20,
        alpha=0.44,
    )
    mats["led_worklight"] = make_pbr_mat(
        "mat_led_worklight",
        base_rgb=(1.0, 0.90, 0.72),
        roughness=0.14,
        metallic=0.0,
        emissive_rgb=(1.0, 0.82, 0.48),
        emissive_strength=3.6,
    )
    mats["led_cyan"] = make_pbr_mat(
        "mat_led_cyan",
        base_rgb=(0.30, 0.94, 1.0),
        roughness=0.15,
        emissive_rgb=(0.18, 0.88, 1.0),
        emissive_strength=2.6,
    )
    mats["led_green"] = make_pbr_mat(
        "mat_led_green",
        base_rgb=(0.24, 0.92, 0.56),
        roughness=0.20,
        emissive_rgb=(0.16, 0.90, 0.52),
        emissive_strength=2.2,
    )
    mats["led_amber"] = make_pbr_mat(
        "mat_led_amber",
        base_rgb=(1.0, 0.70, 0.16),
        roughness=0.20,
        emissive_rgb=(1.0, 0.62, 0.10),
        emissive_strength=2.5,
    )
    mats["led_red"] = make_pbr_mat(
        "mat_led_red",
        base_rgb=(0.95, 0.22, 0.18),
        roughness=0.22,
        emissive_rgb=(0.95, 0.16, 0.12),
        emissive_strength=2.2,
    )

    # Crisp G-Code LCDs, Leak Spec HMI, Analog Gauges, Fascia Badges & Decals
    gcode_cnc_img = _build_lcd_image(
        "tex_gcode_cnc",
        "HAAS VF-3 | G-CODE",
        ["N104 G01 X42.50 Z-18.4", "S12400 M03 | F840 MM/M", "T04 CARBIDE 5-AXIS", "COOLANT: 300 PSI ON"],
        (0.96, 0.52, 0.14),
        "CYCLE RUN | LOAD 68%",
        bar_fill=0.68,
    )
    mats["gcode_cnc"] = make_pbr_mat(
        "mat_gcode_cnc",
        base_img=gcode_cnc_img,
        emissive_img=gcode_cnc_img,
        emissive_strength=1.45,
        roughness=0.16,
    )

    gcode_swiss_img = _build_lcd_image(
        "tex_gcode_swiss",
        "SWISS-32 | BAR-FED",
        ["N210 G71 U1.2 R0.5", "S9800 M03 | 6061-T6", "BAR STOCK: 84% REM", "CYCLE: 4.2 SEC / PC"],
        (0.94, 0.76, 0.30),
        "AUTO BAR-FEED ACTIVE",
        bar_fill=0.84,
    )
    mats["gcode_swiss"] = make_pbr_mat(
        "mat_gcode_swiss",
        base_img=gcode_swiss_img,
        emissive_img=gcode_swiss_img,
        emissive_strength=1.40,
        roughness=0.16,
    )

    hmi_leak_img = _build_lcd_image(
        "tex_hmi_leak",
        "HELIUM MASS-SPEC",
        ["VACUUM: 1.2E-7 MBAR", "CLAMP: 45.0 PSI OK", "DECAY: 0.002 SCCM", "FPY RATE: 99.6%"],
        (0.24, 0.88, 0.96),
        "SEAL TEST: PASS",
        bar_fill=0.92,
    )
    mats["hmi_leak"] = make_pbr_mat(
        "mat_hmi_leak",
        base_img=hmi_leak_img,
        emissive_img=hmi_leak_img,
        emissive_strength=1.40,
        roughness=0.16,
    )

    mats["gauge_analog"] = make_pbr_mat(
        "mat_gauge_analog",
        base_img=_build_gauge_image("tex_gauge_analog"),
        roughness=0.18,
        metallic=0.05,
    )
    mats["badge_haas"] = make_pbr_mat(
        "mat_badge_haas",
        base_img=_build_badge_image(
            "tex_badge_haas", "HAAS VF-3", "5-AXIS CNC | 12K RPM",
            (0.09, 0.11, 0.15), (0.94, 0.44, 0.10), (0.96, 0.97, 0.99)
        ),
        roughness=0.28,
        metallic=0.42,
    )
    mats["badge_swiss"] = make_pbr_mat(
        "mat_badge_swiss",
        base_img=_build_badge_image(
            "tex_badge_swiss", "SWISS-32 CNC", "BAR-FED TURNING CENTER",
            (0.08, 0.10, 0.14), (0.92, 0.72, 0.24), (0.96, 0.94, 0.86)
        ),
        roughness=0.30,
        metallic=0.45,
    )
    mats["decal_warning"] = make_pbr_mat(
        "mat_decal_warning",
        base_img=_build_warning_decal_image("tex_decal_warning"),
        roughness=0.34,
        metallic=0.05,
    )
    return mats


# ---------------------------------------------------------------------------
# Multi-Material Beveled BMesh Builder (Low Draw Calls + Crisp Specular Bevels)
# ---------------------------------------------------------------------------
class IndustrialMeshBuilder:
    """Accumulates richly beveled industrial parts into a single multi-material Blender mesh with box/planar UVs."""

    def __init__(self, name, mats):
        self.name = name
        self.mats = mats
        self.bm = bmesh.new()
        self.uv_layer = self.bm.loops.layers.uv.new("UVMap")
        self.mat_list = []
        self.mat_idx = {}

    def _slot(self, mat_key):
        if mat_key not in self.mat_idx:
            self.mat_idx[mat_key] = len(self.mat_list)
            self.mat_list.append(self.mats[mat_key])
        return self.mat_idx[mat_key]

    def _apply_uvs(self, faces, uv_mode="box", uv_scale=1.0, local_extents=None, face_normal_filter=None):
        uv_layer = self.uv_layer
        for f in faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                if uv_mode == "panel_z" and local_extents is not None:
                    # Exact [0,1] UV on front/back Z face (Blender Y axis)
                    cx, cy, cz, sx, sy, sz = local_extents
                    u = (co.x - (cx - sx * 0.5)) / max(sx, 1e-5)
                    v = (co.z - (cz - sz * 0.5)) / max(sz, 1e-5)
                    if n.y > 0:
                        u = 1.0 - u
                    loop[uv_layer].uv = (u, v)
                elif uv_mode == "panel_x" and local_extents is not None:
                    cx, cy, cz, sx, sy, sz = local_extents
                    u = (co.y - (cy - sy * 0.5)) / max(sy, 1e-5)
                    v = (co.z - (cz - sz * 0.5)) / max(sz, 1e-5)
                    if n.x < 0:
                        u = 1.0 - u
                    loop[uv_layer].uv = (u, v)
                elif uv_mode == "carton" and local_extents is not None:
                    cx, cy, cz, sx, sy, sz = local_extents
                    if ax >= ay and ax >= az:
                        u = (co.y - (cy - sy * 0.5)) / max(sy, 1e-5)
                        v = (co.z - (cz - sz * 0.5)) / max(sz, 1e-5)
                    elif ay >= ax and ay >= az:
                        u = (co.x - (cx - sx * 0.5)) / max(sx, 1e-5)
                        v = (co.z - (cz - sz * 0.5)) / max(sz, 1e-5)
                    else:
                        u = (co.x - (cx - sx * 0.5)) / max(sx, 1e-5)
                        v = (co.y - (cy - sy * 0.5)) / max(sy, 1e-5)
                    loop[uv_layer].uv = (u, v)
                else:
                    # Seamless world-meter box projection
                    if az >= ax and az >= ay:
                        u, v = co.x * uv_scale, co.y * uv_scale
                    elif ax >= ay and ax >= az:
                        u, v = co.y * uv_scale, co.z * uv_scale
                    else:
                        u, v = co.x * uv_scale, co.z * uv_scale
                    loop[uv_layer].uv = (u, v)

    def add_box(self, gx, gy, gz, sx, sy, sz, mat_key, bevel=0.012, segments=2,
                rx=0.0, ry=0.0, rz=0.0, uv_mode="box", uv_scale=1.25):
        """Add a beveled box in glTF Y-up meters (sx=width X, sy=height Y, sz=depth Z)."""
        tmp = bmesh.new()
        bmesh.ops.create_cube(tmp, size=1.0)
        # In Blender Z-up: X=sx, Y=sz, Z=sy
        bmesh.ops.scale(tmp, vec=(sx, sz, sy), verts=tmp.verts)
        if bevel > 0.0:
            max_b = min(sx, sy, sz) * 0.36
            b_amt = min(bevel, max_b)
            if b_amt > 1e-4:
                bmesh.ops.bevel(
                    tmp,
                    geom=list(tmp.edges),
                    offset=b_amt,
                    segments=segments,
                    affect="EDGES",
                    clamp_overlap=True,
                )
        # Convert glTF Euler (rx, ry, rz) to Blender Z-up transform
        # glTF rotX(a) -> Blender rotX(a); glTF rotY(a) -> Blender rotZ(a); glTF rotZ(a) -> Blender rotY(-a)
        rot_m = Euler((rx, -rz, ry), "XYZ").to_matrix().to_4x4()
        loc_v = g2b(gx, gy, gz)

        # Assign UVs in local unrotated space for panel/carton, or world space after transform for box
        slot = self._slot(mat_key)
        self._merge_tmp(tmp, slot, rot_m, loc_v, uv_mode, uv_scale, (0.0, 0.0, 0.0, sx, sz, sy), smooth=bevel > 0.0)
        tmp.free()

    def add_tapered_prism(self, gx, gy, gz, bot_x, bot_z, top_x, top_z, height, mat_key,
                          bevel=0.014, segments=2, rx=0.0, ry=0.0, rz=0.0, uv_scale=1.25):
        """Sculpted tapered cast-metal arm or sloped industrial housing with beveled edges."""
        tmp = bmesh.new()
        h2 = height * 0.5
        v0 = tmp.verts.new((-bot_x * 0.5, -bot_z * 0.5, -h2))
        v1 = tmp.verts.new(( bot_x * 0.5, -bot_z * 0.5, -h2))
        v2 = tmp.verts.new(( bot_x * 0.5,  bot_z * 0.5, -h2))
        v3 = tmp.verts.new((-bot_x * 0.5,  bot_z * 0.5, -h2))
        v4 = tmp.verts.new((-top_x * 0.5, -top_z * 0.5,  h2))
        v5 = tmp.verts.new(( top_x * 0.5, -top_z * 0.5,  h2))
        v6 = tmp.verts.new(( top_x * 0.5,  top_z * 0.5,  h2))
        v7 = tmp.verts.new((-top_x * 0.5,  top_z * 0.5,  h2))
        tmp.faces.new((v3, v2, v1, v0))
        tmp.faces.new((v4, v5, v6, v7))
        tmp.faces.new((v0, v1, v5, v4))
        tmp.faces.new((v1, v2, v6, v5))
        tmp.faces.new((v2, v3, v7, v6))
        tmp.faces.new((v3, v0, v4, v7))
        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
        if bevel > 0.0:
            max_b = min(bot_x, bot_z, top_x, top_z, height) * 0.30
            b_amt = min(bevel, max_b)
            if b_amt > 1e-4:
                bmesh.ops.bevel(tmp, geom=list(tmp.edges), offset=b_amt, segments=segments, affect="EDGES", clamp_overlap=True)
        rot_m = Euler((rx, -rz, ry), "XYZ").to_matrix().to_4x4()
        loc_v = g2b(gx, gy, gz)
        self._merge_tmp(tmp, self._slot(mat_key), rot_m, loc_v, "box", uv_scale, None, smooth=True)
        tmp.free()

    def add_cyl(self, gx, gy, gz, r_bot, r_top, height, mat_key, segs=18,
                bevel=0.005, rx=0.0, ry=0.0, rz=0.0, uv_scale=1.5):
        """Add a vertical (glTF Y-axis) cylinder/cone with beveled end-caps."""
        tmp = bmesh.new()
        bmesh.ops.create_cone(
            tmp,
            cap_ends=True,
            cap_tris=False,
            segments=segs,
            radius1=r_bot,
            radius2=r_top,
            depth=height,
        )
        if bevel > 0.0:
            cap_edges = [e for e in tmp.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4]
            max_b = min(max(r_bot, r_top), height) * 0.25
            b_amt = min(bevel, max_b)
            if cap_edges and b_amt > 1e-4:
                bmesh.ops.bevel(tmp, geom=cap_edges, offset=b_amt, segments=1, affect="EDGES", clamp_overlap=True)
        rot_m = Euler((rx, -rz, ry), "XYZ").to_matrix().to_4x4()
        loc_v = g2b(gx, gy, gz)
        self._merge_tmp(tmp, self._slot(mat_key), rot_m, loc_v, "box", uv_scale, None, smooth=True)
        tmp.free()

    def add_tube_path(self, points_gltf, radius, mat_key, segs=10, uv_scale=3.0):
        """Sweeps a smooth cylindrical conduit/braided hose along 3D glTF points."""
        if len(points_gltf) < 2:
            return
        pts = [g2b(*p) for p in points_gltf]
        tmp = bmesh.new()
        rings = []
        prev_up = Vector((0, 0, 1))
        for i, p in enumerate(pts):
            if i == 0:
                tang = (pts[1] - pts[0]).normalized()
            elif i == len(pts) - 1:
                tang = (pts[-1] - pts[-2]).normalized()
            else:
                tang = (pts[i + 1] - pts[i - 1]).normalized()
            if abs(tang.dot(prev_up)) > 0.94:
                prev_up = Vector((1, 0, 0))
            side = tang.cross(prev_up).normalized()
            up = side.cross(tang).normalized()
            prev_up = up
            ring = []
            for k in range(segs):
                a = 2.0 * math.pi * k / segs
                v = p + (side * math.cos(a) + up * math.sin(a)) * radius
                ring.append(tmp.verts.new(v))
            rings.append(ring)
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for k in range(segs):
                kn = (k + 1) % segs
                tmp.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
        tmp.faces.new(list(reversed(rings[0])))
        tmp.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
        self._merge_tmp(tmp, self._slot(mat_key), Matrix.Identity(4), Vector((0, 0, 0)), "box", uv_scale, None, smooth=True)
        tmp.free()

    def _merge_tmp(self, tmp, slot, rot_m, loc_v, uv_mode, uv_scale, local_extents, smooth):
        # Compute local UVs before moving if panel/carton
        tmp.faces.ensure_lookup_table()
        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
        tmp_uv = tmp.loops.layers.uv.new("UVMap")
        if uv_mode in ("panel_z", "panel_x", "carton") and local_extents is not None:
            cx, cy, cz, sx, sy, sz = local_extents
            for f in tmp.faces:
                n = f.normal
                ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
                for loop in f.loops:
                    co = loop.vert.co
                    if uv_mode == "panel_z":
                        u = (co.x - (cx - sx * 0.5)) / max(sx, 1e-5)
                        v = (co.z - (cz - sz * 0.5)) / max(sz, 1e-5)
                        if n.y > 0:
                            u = 1.0 - u
                        loop[tmp_uv].uv = (u, v)
                    elif uv_mode == "panel_x":
                        u = (co.y - (cy - sy * 0.5)) / max(sy, 1e-5)
                        v = (co.z - (cz - sz * 0.5)) / max(sz, 1e-5)
                        if n.x < 0:
                            u = 1.0 - u
                        loop[tmp_uv].uv = (u, v)
                    else:
                        if ax >= ay and ax >= az:
                            u = (co.y - (cy - sy * 0.5)) / max(sy, 1e-5)
                            v = (co.z - (cz - sz * 0.5)) / max(sz, 1e-5)
                        elif ay >= ax and ay >= az:
                            u = (co.x - (cx - sx * 0.5)) / max(sx, 1e-5)
                            v = (co.z - (cz - sz * 0.5)) / max(sz, 1e-5)
                        else:
                            u = (co.x - (cx - sx * 0.5)) / max(sx, 1e-5)
                            v = (co.y - (cy - sy * 0.5)) / max(sy, 1e-5)
                        loop[tmp_uv].uv = (u, v)

        xform = Matrix.Translation(loc_v) @ rot_m
        bmesh.ops.transform(tmp, matrix=xform, verts=tmp.verts)
        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)

        vmap = {}
        for v in tmp.verts:
            vmap[v] = self.bm.verts.new(v.co)
        new_faces = []
        for f in tmp.faces:
            try:
                nf = self.bm.faces.new([vmap[v] for v in f.verts])
            except ValueError:
                continue
            nf.material_index = slot
            nf.smooth = smooth
            if uv_mode in ("panel_z", "panel_x", "carton"):
                for l_src, l_dst in zip(f.loops, nf.loops):
                    l_dst[self.uv_layer].uv = l_src[tmp_uv].uv
            new_faces.append(nf)

        if uv_mode == "box":
            self._apply_uvs(new_faces, uv_mode="box", uv_scale=uv_scale)

    def build_object(self, parent=None, loc_gltf=(0.0, 0.0, 0.0)):
        mesh = bpy.data.meshes.new(self.name + "_mesh")
        self.bm.normal_update()
        self.bm.to_mesh(mesh)
        self.bm.free()
        for m in self.mat_list:
            mesh.materials.append(m)
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        if parent is not None:
            obj.parent = parent
        obj.location = g2b(*loc_gltf)
        return obj


def make_empty(name, parent=None, loc_gltf=(0.0, 0.0, 0.0)):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    obj.location = g2b(*loc_gltf)
    return obj


def add_stack_light_tower(builder, parent, mats, beacon_name, gx, gy, gz):
    """Adds stainless mast + tricolor segmented tower onto static builder, plus live status lens child."""
    # Flanged base + vertical stainless mast
    builder.add_cyl(gx, gy + 0.015, gz, 0.036, 0.032, 0.03, "cast_iron", segs=12, bevel=0.003)
    builder.add_cyl(gx, gy + 0.16, gz, 0.014, 0.014, 0.28, "stainless", segs=12, bevel=0.002)
    # Red & Amber static rings + top anodized cap
    builder.add_cyl(gx, gy + 0.34, gz, 0.034, 0.034, 0.06, "cast_iron", segs=14, bevel=0.004)
    builder.add_cyl(gx, gy + 0.54, gz, 0.038, 0.036, 0.03, "cast_iron", segs=14, bevel=0.004)

    # Separate live status beacon mesh so factory_3d.js swaps material red/amber/green at zero cost!
    b = IndustrialMeshBuilder(beacon_name, mats)
    b.add_cyl(0.0, 0.0, 0.0, 0.035, 0.035, 0.14, "led_green", segs=16, bevel=0.004)
    b.build_object(parent=parent, loc_gltf=(gx, gy + 0.44, gz))


# ---------------------------------------------------------------------------
# 1. mach_cnc: Haas-Style VF-3 5-Axis CNC Machining Center
# ---------------------------------------------------------------------------
def build_mach_cnc(mats):
    root = make_empty("mach_cnc")
    b = IndustrialMeshBuilder("mach_cnc_body", mats)

    # Heavy beveled dark cast-iron plinth + leveling feet + yellow/black hazard toe-kick
    for sx in (-0.40, 0.40):
        for sz in (-0.38, 0.38):
            b.add_cyl(sx, 0.025, sz, 0.048, 0.042, 0.05, "cast_iron", segs=10, bevel=0.003)
    b.add_box(0.0, 0.08, 0.0, 0.96, 0.08, 0.94, "hazard", bevel=0.008, segments=1, uv_scale=2.2)
    b.add_box(0.0, 0.44, 0.0, 0.94, 0.66, 0.92, "cast_iron", bevel=0.022, segments=2)

    # Lower front service access door panels with stainless latches
    b.add_box(-0.22, 0.44, 0.465, 0.38, 0.50, 0.025, "sheet_charcoal", bevel=0.008, segments=2)
    b.add_box( 0.22, 0.44, 0.465, 0.38, 0.50, 0.025, "sheet_charcoal", bevel=0.008, segments=2)
    b.add_box(-0.07, 0.52, 0.482, 0.022, 0.09, 0.018, "chrome", bevel=0.003)
    b.add_box( 0.07, 0.52, 0.482, 0.022, 0.09, 0.018, "chrome", bevel=0.003)

    # Sculpted chamfered ivory/pearl-silver upper sheet-metal enclosure (back + left/right walls)
    b.add_box(0.0, 1.42, -0.27, 0.94, 1.28, 0.38, "sheet_ivory", bevel=0.028, segments=3)
    # Left & right corner stiles framing recessed viewing bay
    for sx in (-0.40, 0.40):
        b.add_box(sx, 1.36, 0.20, 0.14, 1.18, 0.52, "sheet_ivory", bevel=0.020, segments=2)
        # Side louvered ventilation slots
        for lv in range(5):
            b.add_box(sx + (0.074 if sx > 0 else -0.074), 1.16 + lv * 0.085, -0.24, 0.014, 0.034, 0.26, "sheet_charcoal", bevel=0.003)

    # Dark anodized door frame surround + dark brushed interior chamber for high-contrast spindle visibility
    b.add_box(0.0, 1.34, -0.06, 0.68, 1.06, 0.04, "sheet_charcoal", bevel=0.006)
    b.add_box(-0.33, 1.34, 0.18, 0.03, 1.06, 0.46, "sheet_charcoal", bevel=0.004)
    b.add_box( 0.33, 1.34, 0.18, 0.03, 1.06, 0.46, "sheet_charcoal", bevel=0.004)
    # Upper LED chamber worklight bar + rear accent strip
    b.add_box(0.0, 1.84, 0.16, 0.60, 0.045, 0.20, "led_worklight", bevel=0.006)
    b.add_box(0.0, 1.54, -0.03, 0.54, 0.032, 0.024, "led_worklight", bevel=0.004)

    # Precision T-slot machining table + Kurt-style hydraulic vise + aluminum billet inside chamber
    b.add_box(0.0, 0.84, 0.18, 0.58, 0.07, 0.34, "cast_iron", bevel=0.008)
    for tz in (0.09, 0.18, 0.27):
        b.add_box(0.0, 0.88, tz, 0.56, 0.012, 0.016, "chrome", bevel=0.002)
    b.add_box(0.0, 0.94, 0.18, 0.26, 0.11, 0.20, "sheet_charcoal", bevel=0.009)
    b.add_box(0.0, 1.03, 0.18, 0.15, 0.08, 0.11, "chrome", bevel=0.006)

    # Twin articulated blue flexible coolant nozzles aimed at spindle tip
    b.add_tube_path([(-0.18, 1.56, 0.06), (-0.16, 1.36, 0.14), (-0.09, 1.18, 0.18)], 0.014, "nozzle_blue", segs=8)
    b.add_tube_path([( 0.18, 1.56, 0.06), ( 0.16, 1.36, 0.14), ( 0.09, 1.18, 0.18)], 0.014, "nozzle_blue", segs=8)

    # Chamfered dark charcoal roof canopy + crisp Haas VF-3 fascia badges (front, back, left)
    b.add_box(0.0, 2.02, 0.0, 0.98, 0.24, 0.96, "sheet_charcoal", bevel=0.024, segments=2)
    b.add_box(0.0, 2.02, 0.486, 0.88, 0.20, 0.014, "badge_haas", bevel=0.0, uv_mode="panel_z")
    b.add_box(0.0, 2.02, -0.486, 0.88, 0.20, 0.014, "badge_haas", bevel=0.0, uv_mode="panel_z")
    b.add_box(-0.496, 2.02, 0.0, 0.014, 0.20, 0.86, "badge_haas", bevel=0.0, uv_mode="panel_x")
    # Orange accent trim stripe wrapping upper canopy
    b.add_box(0.0, 1.89, 0.0, 0.99, 0.032, 0.97, "fanuc_orange", bevel=0.006)

    # Roof-mounted ATC drive motor housing & hydraulic oil cooler
    b.add_box(-0.20, 2.20, -0.14, 0.42, 0.14, 0.44, "cast_iron", bevel=0.018)
    b.add_cyl(0.18, 2.22, -0.14, 0.11, 0.11, 0.18, "sheet_charcoal", segs=16, bevel=0.01)

    # Sliding tinted polycarbonate safety glass door + metallic door framing + vertical stainless pull handle
    b.add_box(0.0, 1.34, 0.445, 0.64, 0.98, 0.022, "glass_tinted", bevel=0.004, segments=1)
    # Brushed steel door stiles & top sliding rail
    b.add_box(-0.31, 1.34, 0.452, 0.035, 1.00, 0.032, "stainless", bevel=0.004)
    b.add_box( 0.31, 1.34, 0.452, 0.035, 1.00, 0.032, "stainless", bevel=0.004)
    b.add_box( 0.0,  1.83, 0.455, 0.66, 0.04, 0.04, "sheet_charcoal", bevel=0.005)
    b.add_cyl(-0.24, 1.32, 0.485, 0.012, 0.012, 0.34, "chrome", segs=10, bevel=0.002)
    b.add_box(-0.24, 1.48, 0.470, 0.018, 0.022, 0.04, "chrome", bevel=0.002)
    b.add_box(-0.24, 1.16, 0.470, 0.018, 0.022, 0.04, "chrome", bevel=0.002)

    # Articulated Stainless Operator Control Pendant with G-Code LCD, Keypad, E-Stop & MPG Handwheel
    b.add_tube_path([(0.44, 1.42, 0.32), (0.50, 1.42, 0.48), (0.43, 1.40, 0.54)], 0.022, "stainless", segs=10)
    # Angled pendant chassis
    px, py, pz = 0.44, 1.38, 0.56
    pry = -0.34
    b.add_box(px, py, pz, 0.34, 0.42, 0.075, "sheet_charcoal", bevel=0.014, segments=2, ry=pry)
    # Crisp G-Code LCD screen inset on front of pendant
    b.add_box(px - 0.014, py + 0.075, pz + 0.038, 0.28, 0.20, 0.012, "gcode_cnc", bevel=0.0, ry=pry, uv_mode="panel_z")
    # Tactile keypad membrane + start/stop buttons + red E-stop mushroom + chrome MPG handwheel
    b.add_box(px - 0.03, py - 0.11, pz + 0.036, 0.18, 0.12, 0.014, "cast_iron", bevel=0.003, ry=pry)
    b.add_cyl(px + 0.08, py - 0.07, pz + 0.055, 0.020, 0.024, 0.028, "led_red", segs=12, rx=math.pi * 0.5, ry=pry)
    b.add_cyl(px + 0.08, py - 0.14, pz + 0.052, 0.034, 0.034, 0.024, "chrome", segs=14, rx=math.pi * 0.5, ry=pry)

    # Rear/Side Brushed Stainless Chip-Auger Conveyor Chute with Motor Drive
    b.add_box(-0.54, 0.36, -0.06, 0.28, 0.18, 0.32, "stainless", bevel=0.012, rz=0.22)
    b.add_cyl(-0.62, 0.46, -0.06, 0.065, 0.065, 0.16, "cast_iron", segs=12, rz=math.pi * 0.5)
    # Warning decal on right enclosure flank
    b.add_box(0.476, 1.06, -0.10, 0.010, 0.16, 0.16, "decal_warning", bevel=0.0, uv_mode="panel_x")

    add_stack_light_tower(b, root, mats, "cnc_beacon", 0.38, 2.14, -0.34)
    b.build_object(parent=root)

    # Animated Child 1: Illuminated Stainless 5-Axis Spindle Head + BT40 Collet + Carbide Endmill
    sp = IndustrialMeshBuilder("cnc_spindle", mats)
    sp.add_cyl(0.0, 0.22, 0.0, 0.105, 0.115, 0.22, "cast_iron", segs=18, bevel=0.008)
    sp.add_cyl(0.0, 0.06, 0.0, 0.078, 0.095, 0.12, "stainless", segs=18, bevel=0.006)
    sp.add_cyl(0.0, -0.05, 0.0, 0.044, 0.060, 0.11, "chrome", segs=16, bevel=0.004)
    sp.add_cyl(0.0, -0.14, 0.0, 0.022, 0.034, 0.08, "brass", segs=14, bevel=0.003)
    sp.add_cyl(0.0, -0.22, 0.0, 0.011, 0.011, 0.11, "chrome", segs=10, bevel=0.002)
    # Visual flutes/lugs so high-speed spin is clearly readable!
    for a_idx in range(4):
        ang = a_idx * math.pi * 0.5
        sp.add_box(math.cos(ang) * 0.052, -0.04, math.sin(ang) * 0.052, 0.018, 0.06, 0.018, "fanuc_orange", bevel=0.002)
    sp.build_object(parent=root, loc_gltf=(0.0, 1.44, 0.18))

    # Animated Child 2: 20-Tool Side ATC Rotary Carousel visible inside left chamber
    car = IndustrialMeshBuilder("cnc_carousel", mats)
    car.add_cyl(0.0, 0.0, 0.0, 0.14, 0.14, 0.04, "cast_iron", segs=18, bevel=0.005)
    car.add_cyl(0.0, 0.03, 0.0, 0.05, 0.05, 0.06, "stainless", segs=14, bevel=0.004)
    for ti in range(10):
        ang = 2.0 * math.pi * ti / 10.0
        tx = math.cos(ang) * 0.12
        tz = math.sin(ang) * 0.12
        tmat = "brass" if ti % 3 == 0 else ("chrome" if ti % 3 == 1 else "fanuc_orange")
        car.add_cyl(tx, -0.045, tz, 0.012, 0.018, 0.09, tmat, segs=8, bevel=0.002)
    car.build_object(parent=root, loc_gltf=(-0.22, 1.56, 0.12))

    return root


# ---------------------------------------------------------------------------
# 2. mach_swiss: Swiss-32 Bar-Fed Turning Center
# ---------------------------------------------------------------------------
def build_mach_swiss(mats):
    root = make_empty("mach_swiss")
    b = IndustrialMeshBuilder("mach_swiss_body", mats)

    # Heavy beveled cast-iron bed & coolant sump pan
    for sx in (-0.40, 0.40):
        for sz in (-0.36, 0.36):
            b.add_cyl(sx, 0.025, sz, 0.045, 0.040, 0.05, "cast_iron", segs=10, bevel=0.003)
    b.add_box(0.0, 0.44, 0.0, 0.94, 0.78, 0.88, "cast_iron", bevel=0.022, segments=2)
    b.add_box(0.0, 0.09, 0.0, 0.96, 0.07, 0.90, "sheet_charcoal", bevel=0.008)

    # Gunmetal angled precision machining enclosure (sloped front/back top fascia)
    b.add_box(0.0, 1.28, -0.22, 0.90, 0.92, 0.38, "sheet_charcoal", bevel=0.024, segments=2)
    for sx in (-0.39, 0.39):
        b.add_box(sx, 1.26, 0.16, 0.13, 0.88, 0.44, "sheet_charcoal", bevel=0.018, segments=2)
    # Angled upper hood crown + brass/gold accent stripe + twin SWISS-32 header badges (+Z and -Z!)
    b.add_tapered_prism(0.0, 1.74, -0.02, 0.92, 0.84, 0.84, 0.72, 0.24, "sheet_charcoal", bevel=0.020, segments=2)
    b.add_box(0.0, 1.61, 0.0, 0.93, 0.030, 0.85, "brass", bevel=0.005)
    b.add_box(0.0, 1.73, 0.398, 0.82, 0.18, 0.014, "badge_swiss", bevel=0.0, rx=-0.20, uv_mode="panel_z")
    b.add_box(0.0, 1.73, -0.436, 0.82, 0.18, 0.014, "badge_swiss", bevel=0.0, rx=0.20, uv_mode="panel_z")

    # Illuminated stainless turning chamber + twin sliding tinted glass doors
    b.add_box(0.0, 1.24, -0.02, 0.64, 0.74, 0.04, "stainless", bevel=0.005)
    b.add_box(0.0, 1.56, 0.16, 0.58, 0.04, 0.18, "led_worklight", bevel=0.004)
    # Gang-type vertical tool post turret block inside chamber
    b.add_box(0.14, 1.24, 0.16, 0.14, 0.28, 0.16, "cast_iron", bevel=0.008)
    for ty in (1.16, 1.24, 1.32):
        b.add_box(0.05, ty, 0.16, 0.08, 0.028, 0.028, "chrome", bevel=0.003)

    # Twin sliding glass doors with brushed central mullion & vertical handles
    b.add_box(-0.155, 1.24, 0.375, 0.30, 0.68, 0.020, "glass_tinted", bevel=0.003, segments=1)
    b.add_box( 0.155, 1.24, 0.375, 0.30, 0.68, 0.020, "glass_tinted", bevel=0.003, segments=1)
    b.add_box(0.0, 1.24, 0.382, 0.024, 0.70, 0.028, "stainless", bevel=0.003)
    b.add_cyl(-0.045, 1.24, 0.405, 0.010, 0.010, 0.24, "chrome", segs=8)
    b.add_cyl( 0.045, 1.24, 0.405, 0.010, 0.010, 0.24, "chrome", segs=8)

    # Multi-Tube Steel Bar-Feeder Magazine Rack mounted cleanly along upper-rear (-Z/-X) with support bracket stands
    b.add_box(-0.22, 1.18, -0.44, 0.78, 0.16, 0.18, "sheet_charcoal", bevel=0.014)
    for bi in range(4):
        bz = -0.48 + bi * 0.028
        b.add_cyl(-0.24, 1.20 + (bi % 2) * 0.032, bz, 0.016, 0.016, 0.84, "stainless", segs=10, rz=math.pi * 0.5)
    # Support stands under bar-feeder magazine
    for sx in (-0.52, -0.10):
        b.add_box(sx, 0.60, -0.44, 0.055, 1.12, 0.075, "cast_iron", bevel=0.006)
        b.add_box(sx, 0.03, -0.44, 0.14, 0.04, 0.14, "cast_iron", bevel=0.005)

    # Oil-Mist Collector Cylindrical Filter Stack on top-left + Pressure Manifold Gauges on front-left
    b.add_cyl(-0.24, 2.04, -0.12, 0.14, 0.14, 0.36, "stainless", segs=18, bevel=0.010)
    b.add_cyl(-0.24, 2.24, -0.12, 0.155, 0.155, 0.05, "cast_iron", segs=18, bevel=0.006)
    b.add_cyl(-0.24, 2.34, -0.12, 0.07, 0.07, 0.18, "sheet_charcoal", segs=14, bevel=0.006)
    b.add_tube_path([(-0.24, 1.88, -0.12), (-0.12, 1.82, -0.02)], 0.042, "stainless", segs=10)

    # Pressure manifold block + dual crisp analog gauges
    b.add_box(-0.38, 1.38, 0.40, 0.11, 0.22, 0.07, "brass", bevel=0.006)
    for gy in (1.43, 1.33):
        b.add_cyl(-0.38, gy, 0.44, 0.036, 0.036, 0.024, "stainless", segs=14, rx=math.pi * 0.5)
        b.add_box(-0.38, gy, 0.454, 0.060, 0.060, 0.006, "gauge_analog", bevel=0.0, uv_mode="panel_z")

    # Right-side Precision CNC Control Console with SWISS-32 G-code LCD Screen
    b.add_box(0.40, 1.32, 0.44, 0.28, 0.36, 0.07, "sheet_charcoal", bevel=0.012, ry=-0.26)
    b.add_box(0.39, 1.37, 0.476, 0.23, 0.17, 0.010, "gcode_swiss", bevel=0.0, ry=-0.26, uv_mode="panel_z")
    b.add_cyl(0.45, 1.21, 0.488, 0.018, 0.022, 0.024, "led_red", segs=12, rx=math.pi * 0.5, ry=-0.26)

    add_stack_light_tower(b, root, mats, "swiss_beacon", 0.34, 1.86, -0.30)
    b.build_object(parent=root)

    # Animated Child: High-Speed Rotating Brass/Stainless Swiss Collet Chuck & Guide Bushing (rotates around X!)
    sp = IndustrialMeshBuilder("swiss_spindle", mats)
    sp.add_cyl(-0.08, 0.0, 0.0, 0.092, 0.092, 0.14, "cast_iron", segs=18, rz=math.pi * 0.5, bevel=0.006)
    sp.add_cyl( 0.03, 0.0, 0.0, 0.068, 0.056, 0.11, "brass", segs=16, rz=math.pi * 0.5, bevel=0.004)
    sp.add_cyl( 0.12, 0.0, 0.0, 0.024, 0.024, 0.12, "chrome", segs=12, rz=math.pi * 0.5, bevel=0.003)
    # 3 chuck jaws so spin is unmistakably visible
    for ji in range(3):
        ang = 2.0 * math.pi * ji / 3.0
        sp.add_box(0.06, math.cos(ang) * 0.055, math.sin(ang) * 0.055, 0.045, 0.024, 0.024, "stainless", bevel=0.003)
    sp.build_object(parent=root, loc_gltf=(-0.10, 1.22, 0.16))

    return root


# ---------------------------------------------------------------------------
# 3. mach_robot: FANUC/KUKA-Style 6-Axis Articulated Industrial Robot + Safety Cell
# ---------------------------------------------------------------------------
def build_mach_robot(mats):
    root = make_empty("mach_robot")
    b = IndustrialMeshBuilder("mach_robot_cell", mats)

    # Heavy beveled cast-iron pass-through assembly cell bed + hazard safety perimeter rim
    b.add_box(0.0, 0.015, 0.0, 1.02, 0.03, 1.02, "hazard", bevel=0.005, segments=1, uv_scale=2.0)
    b.add_box(0.0, 0.43, 0.0, 0.94, 0.80, 0.92, "cast_iron", bevel=0.022, segments=2)
    # Conveyor pass-through deck + brushed stainless guide rails at y = 0.86
    b.add_box(0.0, 0.85, 0.06, 0.96, 0.045, 0.48, "rubber", bevel=0.005)
    for sz in (-0.20, 0.32):
        b.add_box(0.0, 0.89, sz, 0.96, 0.055, 0.036, "stainless", bevel=0.005)

    # Heavy bolted cast-iron robot pedestal baseplate + hex-bolt flange ring at z = -0.32
    b.add_cyl(0.0, 0.86, -0.32, 0.185, 0.175, 0.055, "stainless", segs=18, bevel=0.005)
    b.add_cyl(0.0, 0.98, -0.32, 0.145, 0.132, 0.19, "cast_iron", segs=18, bevel=0.008)
    for bi in range(8):
        ang = 2.0 * math.pi * bi / 8.0
        b.add_cyl(math.cos(ang) * 0.155, 0.895, -0.32 + math.sin(ang) * 0.155, 0.012, 0.012, 0.022, "chrome", segs=6)

    # Yellow Structural Safety Posts & Interlock Light Curtain on rear corners
    for sx in (-0.45, 0.45):
        b.add_box(sx, 0.92, -0.45, 0.068, 1.78, 0.068, "safety_yellow", bevel=0.009)
        b.add_box(sx, 0.04, -0.45, 0.14, 0.04, 0.14, "cast_iron", bevel=0.005)
        # Optical interlock light-curtain transmitter/receiver bar facing inward
        b.add_box(sx * 0.89, 1.32, -0.45, 0.026, 0.92, 0.034, "sheet_charcoal", bevel=0.004)
        b.add_box(sx * 0.86, 1.70, -0.45, 0.012, 0.06, 0.022, "led_cyan", bevel=0.002)
    # Rear safety crossbar & caution decal
    b.add_box(0.0, 1.76, -0.45, 0.94, 0.058, 0.058, "safety_yellow", bevel=0.008)
    b.add_box(0.0, 0.48, 0.466, 0.20, 0.20, 0.010, "decal_warning", bevel=0.0, uv_mode="panel_z")

    add_stack_light_tower(b, root, mats, "robot_beacon", 0.40, 1.80, -0.45)
    b.build_object(parent=root)

    # Articulated Hierarchy: robot_waist -> robot_shoulder -> robot_elbow
    waist = IndustrialMeshBuilder("robot_waist", mats)
    # Sculpted curved cast-aluminum rotating turret + harmonic-drive housing + side counterbalance cylinder
    waist.add_cyl(0.0, 0.06, 0.0, 0.135, 0.125, 0.12, "fanuc_orange", segs=18, bevel=0.010)
    waist.add_tapered_prism(0.0, 0.17, 0.02, 0.22, 0.22, 0.17, 0.18, 0.18, "fanuc_orange", bevel=0.022, segments=3)
    waist.add_cyl(-0.12, 0.18, -0.04, 0.052, 0.052, 0.18, "cast_iron", segs=14, rx=math.pi * 0.5, bevel=0.006)
    waist_obj = waist.build_object(parent=root, loc_gltf=(0.0, 1.07, -0.32))

    # Shoulder Pivot (rotates around X!)
    shoulder = IndustrialMeshBuilder("robot_shoulder", mats)
    # Cylindrical black harmonic-drive servo housing + machined stainless motor end-cap
    shoulder.add_cyl(0.0, 0.0, 0.0, 0.095, 0.095, 0.26, "cast_iron", segs=18, rz=math.pi * 0.5, bevel=0.008)
    shoulder.add_cyl(0.145, 0.0, 0.0, 0.068, 0.068, 0.04, "stainless", segs=16, rz=math.pi * 0.5, bevel=0.005)
    shoulder.add_cyl(-0.145, 0.0, 0.0, 0.060, 0.060, 0.06, "sheet_charcoal", segs=14, rz=math.pi * 0.5, bevel=0.005)
    # Sculpted curved/tapered cast-aluminum lower arm casting with structural recessed pocket & twin ribs
    shoulder.add_tapered_prism(0.0, 0.27, 0.02, 0.145, 0.165, 0.115, 0.130, 0.54, "fanuc_orange", bevel=0.020, segments=3)
    for sx in (-0.072, 0.072):
        shoulder.add_box(sx, 0.27, 0.02, 0.018, 0.42, 0.045, "cast_iron", bevel=0.004)
    # Corrugated flexible black cable dress-pack conduit looping gracefully up rear of lower arm
    shoulder.add_tube_path([(-0.08, -0.02, -0.08), (-0.11, 0.16, -0.11), (-0.10, 0.36, -0.09), (-0.07, 0.52, -0.05)], 0.024, "rubber", segs=10)
    shoulder_obj = shoulder.build_object(parent=waist_obj, loc_gltf=(0.0, 0.21, 0.0))

    # Elbow Pivot (rotates around X!)
    elbow = IndustrialMeshBuilder("robot_elbow", mats)
    # Black harmonic-drive elbow servo joint + rear counterbalance motor canister
    elbow.add_cyl(0.0, 0.0, 0.0, 0.084, 0.084, 0.22, "cast_iron", segs=18, rz=math.pi * 0.5, bevel=0.007)
    elbow.add_cyl(0.125, 0.0, 0.0, 0.056, 0.056, 0.035, "stainless", segs=14, rz=math.pi * 0.5, bevel=0.004)
    elbow.add_cyl(0.0, 0.03, -0.14, 0.064, 0.056, 0.18, "cast_iron", segs=14, rx=math.pi * 0.5, bevel=0.007)
    # Sculpted tapered cast-aluminum forearm extending forward (+Z toward assembly conveyor!)
    elbow.add_tapered_prism(0.0, 0.0, 0.23, 0.118, 0.118, 0.078, 0.078, 0.44, "fanuc_orange", bevel=0.016, segments=3, rx=math.pi * 0.5)
    # Corrugated dress-pack conduit arching over forearm + braided copper pneumatic line
    elbow.add_tube_path([(-0.06, 0.06, -0.02), (-0.07, 0.11, 0.16), (-0.04, 0.07, 0.36), (0.0, 0.02, 0.44)], 0.020, "rubber", segs=10)
    elbow.add_tube_path([(0.05, 0.05, 0.02), (0.06, 0.09, 0.20), (0.04, 0.04, 0.40)], 0.009, "copper", segs=8)
    # 6-Axis Wrist Flange + Precision Pneumatic Parallel-Jaw Gripper & Servo Nutrunner Tooling!
    elbow.add_cyl(0.0, 0.0, 0.46, 0.052, 0.046, 0.07, "cast_iron", segs=16, rx=math.pi * 0.5, bevel=0.005)
    elbow.add_box(0.0, -0.055, 0.48, 0.11, 0.085, 0.095, "stainless", bevel=0.010)
    # Parallel gripper fingers + twin chrome nutrunner sockets pointing downward (-Y)
    for gx in (-0.042, 0.042):
        elbow.add_box(gx, -0.135, 0.48, 0.022, 0.095, 0.034, "chrome", bevel=0.004)
        elbow.add_box(gx * 0.78, -0.175, 0.48, 0.016, 0.032, 0.036, "rubber", bevel=0.003)
    elbow.add_cyl(0.0, -0.135, 0.48, 0.014, 0.014, 0.085, "brass", segs=10, bevel=0.002)
    elbow.build_object(parent=shoulder_obj, loc_gltf=(0.0, 0.54, 0.0))

    return root


# ---------------------------------------------------------------------------
# 4. mach_wash: Ultrasonic Wash & Hard-Anodize Tunnel
# ---------------------------------------------------------------------------
def build_mach_wash(mats):
    root = make_empty("mach_wash")
    b = IndustrialMeshBuilder("mach_wash_body", mats)

    # Heavy brushed 316 stainless-steel insulated lower wash tank + cast-iron leveling feet
    for sx in (-0.40, 0.40):
        for sz in (-0.36, 0.36):
            b.add_cyl(sx, 0.025, sz, 0.045, 0.040, 0.05, "cast_iron", segs=10, bevel=0.003)
    b.add_box(0.0, 0.44, 0.0, 0.94, 0.80, 0.88, "stainless", bevel=0.022, segments=2)
    # Dark corner bumper trim rails + glowing cyan ultrasonic bath level
    b.add_box(0.0, 0.86, 0.0, 0.84, 0.06, 0.72, "led_cyan", bevel=0.006)
    # Brushed stainless tunnel hood canopy supported on 4 heavy flanged legs
    for sx in (-0.42, 0.42):
        for sz in (-0.39, 0.39):
            b.add_box(sx, 1.32, sz, 0.068, 0.94, 0.068, "sheet_charcoal", bevel=0.008)
    # Sloped beveled stainless extraction canopy hood
    b.add_box(0.0, 1.66, 0.0, 0.96, 0.14, 0.90, "stainless", bevel=0.016, segments=2)
    b.add_tapered_prism(0.0, 1.85, 0.0, 0.94, 0.88, 0.62, 0.58, 0.26, "stainless", bevel=0.020, segments=2)
    # Rubber pass-through splash curtains at inlet (-X) and outlet (+X)
    for sx in (-0.45, 0.45):
        b.add_box(sx, 1.24, 0.0, 0.024, 0.52, 0.66, "rubber", bevel=0.004)
    # Front (+Z) & Rear (-Z) inspection porthole windows with stainless bezel rings
    for sz in (0.445, -0.445):
        b.add_cyl(0.0, 1.24, sz, 0.19, 0.19, 0.04, "sheet_charcoal", segs=20, rx=math.pi * 0.5, bevel=0.005)
        b.add_cyl(0.0, 1.24, sz * 1.01, 0.15, 0.15, 0.022, "glass_tinted", segs=18, rx=math.pi * 0.5, bevel=0.002)

    # Overhead Copper & Brushed Stainless Extraction Ducts + Bolted Flange + Vertical Steam Vent Stack
    b.add_cyl(0.0, 2.04, 0.0, 0.20, 0.20, 0.05, "cast_iron", segs=18, bevel=0.005)
    b.add_cyl(0.0, 2.34, 0.0, 0.15, 0.15, 0.56, "stainless", segs=18, bevel=0.008)
    b.add_cyl(0.0, 2.62, 0.0, 0.175, 0.175, 0.045, "cast_iron", segs=18, bevel=0.005)
    b.add_tube_path([(-0.30, 1.88, -0.22), (-0.30, 2.26, -0.22), (-0.12, 2.34, -0.06)], 0.052, "copper", segs=12)

    # Front Chemical Piping Manifold + Pressure Gauges
    b.add_tube_path([(-0.36, 0.18, 0.47), (-0.36, 0.82, 0.47), (-0.18, 0.82, 0.47)], 0.028, "rack_blue", segs=10)
    b.add_tube_path([( 0.36, 0.18, 0.47), ( 0.36, 0.72, 0.47), ( 0.20, 0.72, 0.47)], 0.024, "copper", segs=10)
    for gx in (-0.28, 0.28):
        b.add_cyl(gx, 0.58, 0.46, 0.052, 0.052, 0.032, "stainless", segs=14, rx=math.pi * 0.5)
        b.add_box(gx, 0.58, 0.478, 0.088, 0.088, 0.006, "gauge_analog", bevel=0.0, uv_mode="panel_z")

    add_stack_light_tower(b, root, mats, "wash_beacon", 0.36, 1.74, -0.34)
    b.build_object(parent=root)
    return root


# ---------------------------------------------------------------------------
# 5. mach_leak: Helium Mass-Spec Leak Tester
# ---------------------------------------------------------------------------
def build_mach_leak(mats):
    root = make_empty("mach_leak")
    b = IndustrialMeshBuilder("mach_leak_body", mats)

    # Heavy charcoal instrument cabinet base + brushed stainless service doors
    b.add_box(0.0, 0.44, 0.0, 0.92, 0.82, 0.88, "sheet_charcoal", bevel=0.022, segments=2)
    b.add_box(0.0, 0.42, 0.448, 0.72, 0.62, 0.022, "stainless", bevel=0.008)

    # Vertical Hydraulic Clamping Bridge (4 machined chrome tie-rods + heavy beveled cast-aluminum top yoke)
    for sx in (-0.32, 0.32):
        for sz in (-0.28, 0.28):
            b.add_cyl(sx, 1.32, sz, 0.030, 0.030, 0.94, "chrome", segs=14, bevel=0.003)
    b.add_box(0.0, 1.80, 0.0, 0.76, 0.16, 0.68, "stainless", bevel=0.018, segments=2)
    b.add_cyl(0.0, 1.98, 0.0, 0.095, 0.095, 0.24, "cast_iron", segs=16, bevel=0.008)

    # Recessed Precision Stainless & Tinted Polycarbonate Pneumatic Test Chamber
    b.add_box(0.0, 1.24, -0.22, 0.60, 0.74, 0.10, "stainless", bevel=0.010)
    b.add_box(0.0, 0.88, 0.04, 0.58, 0.06, 0.52, "cast_iron", bevel=0.008)
    b.add_box(0.0, 1.26, 0.06, 0.56, 0.68, 0.48, "glass_tinted", bevel=0.006, segments=1)

    # Rear Pressurized Helium Supply Cylinder + Braided Copper & Stainless Vacuum Hoses
    b.add_cyl(-0.34, 1.18, -0.36, 0.088, 0.088, 0.72, "rack_blue", segs=16, bevel=0.012)
    b.add_cyl(-0.34, 1.58, -0.36, 0.036, 0.024, 0.09, "brass", segs=12, bevel=0.004)
    b.add_tube_path([(-0.34, 1.62, -0.36), (-0.28, 1.72, -0.26), (-0.14, 1.66, -0.18), (-0.08, 1.48, -0.14)], 0.016, "copper", segs=10)
    b.add_tube_path([( 0.28, 0.86, -0.34), ( 0.30, 1.32, -0.34), ( 0.18, 1.54, -0.20)], 0.018, "stainless", segs=10)

    # Front Instrument Bridge Panel: Digital Helium Mass-Spec Screen + Dual Analog Vacuum Gauges
    b.add_box(0.0, 1.78, 0.36, 0.64, 0.24, 0.07, "sheet_charcoal", bevel=0.012, rx=-0.16)
    b.add_box(0.0, 1.78, 0.398, 0.32, 0.19, 0.010, "hmi_leak", bevel=0.0, rx=-0.16, uv_mode="panel_z")
    for gx in (-0.23, 0.23):
        b.add_cyl(gx, 1.78, 0.398, 0.056, 0.056, 0.026, "stainless", segs=14, rx=math.pi * 0.5 - 0.16)
        b.add_box(gx, 1.78, 0.413, 0.092, 0.092, 0.006, "gauge_analog", bevel=0.0, rx=-0.16, uv_mode="panel_z")

    # Quarantine Red Reject Scrap Bin with Hazard Rim on front-right apron
    b.add_box(0.0, 0.25, 0.60, 0.44, 0.48, 0.34, "scrap_red", bevel=0.014, segments=2)
    b.add_box(0.0, 0.51, 0.60, 0.46, 0.06, 0.36, "hazard", bevel=0.006, uv_scale=2.2)

    # Dual Pass/Fail Stack Beacon (primary live beacon + secondary fail indicator lamp)
    add_stack_light_tower(b, root, mats, "leak_beacon", 0.30, 1.88, -0.28)
    b.add_cyl(-0.30, 1.96, -0.28, 0.014, 0.014, 0.16, "stainless", segs=10)
    b.add_cyl(-0.30, 2.08, -0.28, 0.032, 0.032, 0.08, "led_cyan", segs=14, bevel=0.004)
    b.build_object(parent=root)

    # Animated Child: Vertical Hydraulic Clamping Ram & Brass Sealing Bell
    ram = IndustrialMeshBuilder("leak_ram", mats)
    ram.add_cyl(0.0, 0.12, 0.0, 0.044, 0.044, 0.30, "chrome", segs=16, bevel=0.004)
    ram.add_cyl(0.0, -0.06, 0.0, 0.105, 0.115, 0.11, "brass", segs=18, bevel=0.008)
    ram.add_cyl(0.0, -0.13, 0.0, 0.120, 0.120, 0.035, "rubber", segs=18, bevel=0.005)
    ram.build_object(parent=root, loc_gltf=(0.0, 1.44, 0.04))

    return root


# ---------------------------------------------------------------------------
# 6. mach_feeder: Heavy-Duty Billet Destacker Magazine
# ---------------------------------------------------------------------------
def build_mach_feeder(mats):
    root = make_empty("mach_feeder")
    b = IndustrialMeshBuilder("mach_feeder_body", mats)

    # Heavy beveled cast-iron & charcoal base cabinet + leveling pads
    b.add_box(0.0, 0.42, 0.0, 0.92, 0.80, 0.88, "sheet_charcoal", bevel=0.022, segments=2)
    b.add_box(0.0, 0.06, 0.0, 0.95, 0.07, 0.90, "cast_iron", bevel=0.008)
    b.add_box(0.0, 0.44, 0.448, 0.22, 0.22, 0.010, "decal_warning", bevel=0.0, uv_mode="panel_z")

    # Angled brushed stainless steel discharge chute aligning with conveyor at +X, y=0.87
    b.add_box(0.32, 0.86, 0.0, 0.36, 0.08, 0.68, "stainless", bevel=0.010)
    for sz in (-0.34, 0.34):
        b.add_box(0.32, 0.93, sz, 0.36, 0.09, 0.035, "safety_yellow", bevel=0.005)

    # Vertical Heavy-Duty Billet Destacker Magazine Cage + Stacked 6061-T6 Aluminum Billets
    for sx in (-0.38, 0.02):
        for sz in (-0.32, 0.32):
            b.add_box(sx, 1.24, sz, 0.06, 0.86, 0.06, "safety_yellow", bevel=0.008)
    b.add_box(-0.18, 1.66, 0.0, 0.48, 0.06, 0.72, "cast_iron", bevel=0.008)
    b.add_box(-0.18, 0.85, 0.0, 0.48, 0.06, 0.70, "hazard", bevel=0.006, uv_scale=2.2)

    # 5 Stacked gleaming extruded aluminum billets inside the magazine
    for bi in range(5):
        b.add_box(-0.18, 0.96 + bi * 0.135, 0.0, 0.32, 0.095, 0.52, "chrome", bevel=0.009, segments=2)

    # Rear hydraulic cylinder housing driving the pusher
    b.add_cyl(-0.46, 0.94, 0.0, 0.055, 0.055, 0.24, "cast_iron", segs=14, rz=math.pi * 0.5, bevel=0.006)
    b.add_tube_path([(-0.46, 0.94, 0.06), (-0.46, 0.56, 0.16), (-0.38, 0.44, 0.22)], 0.014, "copper", segs=8)

    add_stack_light_tower(b, root, mats, "feeder_beacon", -0.36, 1.68, -0.32)
    b.build_object(parent=root)

    # Animated Child: Hydraulic Pusher Chrome Rod & Safety-Orange Billet Pusher Shoe
    push = IndustrialMeshBuilder("feeder_pusher", mats)
    push.add_cyl(-0.16, 0.0, 0.0, 0.024, 0.024, 0.32, "chrome", segs=12, rz=math.pi * 0.5, bevel=0.003)
    push.add_box(0.02, 0.0, 0.0, 0.08, 0.12, 0.26, "fanuc_orange", bevel=0.010, segments=2)
    push.build_object(parent=root, loc_gltf=(0.08, 0.95, 0.0))

    return root


# ---------------------------------------------------------------------------
# 7. mach_palletizer: Heavy Gantry Robotic Palletizer Frame + Vacuum Suction Head
# ---------------------------------------------------------------------------
def build_mach_palletizer(mats):
    root = make_empty("mach_palletizer")
    b = IndustrialMeshBuilder("mach_palletizer_body", mats)

    # Heavy bolted cast-iron roller baseplate + hazard perimeter
    b.add_box(0.0, 0.12, 0.0, 0.96, 0.24, 0.96, "cast_iron", bevel=0.018, segments=2)
    b.add_box(0.0, 0.02, 0.0, 1.00, 0.03, 1.00, "hazard", bevel=0.004, uv_scale=2.2)

    # Realistic Slatted Wooden Euro-Pallet sitting on palletizer deck
    px, py, pz = 0.06, 0.24, 0.04
    for rz in (-0.30, 0.0, 0.30):
        b.add_box(px, py + 0.016, pz + rz, 0.78, 0.026, 0.10, "wood_pallet", bevel=0.003)
        for bx in (-0.32, 0.0, 0.32):
            b.add_box(px + bx, py + 0.056, pz + rz, 0.10, 0.055, 0.10, "wood_pallet", bevel=0.004)
    for si in range(5):
        sz = -0.32 + si * 0.16
        b.add_box(px, py + 0.095, pz + sz, 0.78, 0.024, 0.11, "wood_pallet", bevel=0.003)

    # Stacked strapped corrugated Meridian Auto shipping cartons (2x2x2)
    for cy in range(2):
        for cx in (-0.18, 0.18):
            for cz in (-0.17, 0.17):
                b.add_box(px + cx, py + 0.23 + cy * 0.25, pz + cz, 0.33, 0.23, 0.31, "carton", bevel=0.006, segments=1, uv_mode="carton")

    # Heavy Chamfered Structural Gantry Frame (4 columns + upper bridge rails + servo drive box)
    for sx in (-0.43, 0.43):
        for sz in (-0.42, 0.42):
            b.add_box(sx, 1.04, sz, 0.09, 1.76, 0.09, "fanuc_orange", bevel=0.012, segments=2)
    for sz in (-0.42, 0.42):
        b.add_box(0.0, 1.90, sz, 0.96, 0.11, 0.10, "sheet_charcoal", bevel=0.012)
    for sx in (-0.43, 0.43):
        b.add_box(sx, 1.90, 0.0, 0.09, 0.10, 0.94, "stainless", bevel=0.010)
    # Gantry servo motor & cable drag-chain
    b.add_box(-0.34, 2.02, -0.42, 0.22, 0.14, 0.16, "cast_iron", bevel=0.012)

    add_stack_light_tower(b, root, mats, "pallet_beacon", -0.42, 1.96, -0.42)
    b.build_object(parent=root)

    # Animated Child: Motorized Gantry Carriage + Vacuum Suction Plenum Head with 4 Rubber Cups
    hd = IndustrialMeshBuilder("pallet_head", mats)
    hd.add_box(0.0, 0.22, 0.0, 0.26, 0.12, 0.86, "fanuc_orange", bevel=0.012, segments=2)
    hd.add_cyl(0.0, 0.06, 0.0, 0.042, 0.042, 0.28, "chrome", segs=14, bevel=0.004)
    hd.add_box(0.0, -0.09, 0.0, 0.42, 0.065, 0.36, "stainless", bevel=0.008)
    for vx in (-0.14, 0.14):
        for vz in (-0.11, 0.11):
            hd.add_cyl(vx, -0.145, vz, 0.036, 0.020, 0.055, "rubber", segs=12, bevel=0.003)
    hd.build_object(parent=root, loc_gltf=(0.04, 1.56, 0.04))

    return root


# ---------------------------------------------------------------------------
# 8. mach_buffer: Multi-Tier Rotary WIP Accumulator Rack
# ---------------------------------------------------------------------------
def build_mach_buffer(mats):
    root = make_empty("mach_buffer")
    b = IndustrialMeshBuilder("mach_buffer_body", mats)

    # Heavy industrial rack-blue & charcoal structural base + 4 corner upright stanchions + yellow bumper guards
    b.add_box(0.0, 0.10, 0.0, 0.94, 0.18, 0.92, "cast_iron", bevel=0.018, segments=2)
    for sx in (-0.42, 0.42):
        for sz in (-0.40, 0.40):
            b.add_box(sx, 0.86, sz, 0.072, 1.56, 0.072, "rack_blue", bevel=0.009)
            b.add_box(sx, 0.22, sz, 0.088, 0.20, 0.088, "safety_yellow", bevel=0.006)
    # Top crown ring + side optical WIP sensor bar
    b.add_box(0.0, 1.64, 0.0, 0.92, 0.075, 0.90, "rack_blue", bevel=0.012)
    b.add_box(0.45, 0.96, 0.0, 0.045, 0.88, 0.06, "sheet_charcoal", bevel=0.006)
    b.add_box(0.475, 1.24, 0.0, 0.012, 0.18, 0.032, "led_cyan", bevel=0.002)

    add_stack_light_tower(b, root, mats, "buffer_beacon", 0.38, 1.68, -0.36)
    b.build_object(parent=root)

    # Animated Child: Multi-Tier Rotary WIP Accumulator Platters with Machined Parts
    rot = IndustrialMeshBuilder("buffer_rotor", mats)
    rot.add_cyl(0.0, 0.86, 0.0, 0.065, 0.065, 1.46, "stainless", segs=16, bevel=0.005)
    for lvl in range(3):
        ly = 0.48 + lvl * 0.42
        rot.add_cyl(0.0, ly, 0.0, 0.38, 0.38, 0.038, "stainless", segs=24, bevel=0.005)
        rot.add_cyl(0.0, ly + 0.025, 0.0, 0.39, 0.39, 0.016, "safety_yellow", segs=24, bevel=0.003)
        # 6 precision machined WIP housings resting on each rotary platter
        for pi in range(6):
            ang = 2.0 * math.pi * pi / 6.0 + lvl * 0.45
            px = math.cos(ang) * 0.24
            pz = math.sin(ang) * 0.24
            pmat = "chrome" if lvl == 0 else ("brass" if lvl == 1 else "stainless")
            rot.add_cyl(px, ly + 0.065, pz, 0.048, 0.044, 0.075, pmat, segs=12, bevel=0.004)
    rot.build_object(parent=root, loc_gltf=(0.0, 0.0, 0.0))

    return root


# ---------------------------------------------------------------------------
# 9. agv_tug: Industrial Autonomous Mobile Robot / AGV Pallet-Tug
# ---------------------------------------------------------------------------
def build_agv_tug(mats):
    root = make_empty("agv_tug")
    b = IndustrialMeshBuilder("agv_chassis_body", mats)

    # Sleek Chamfered Safety-Yellow & Matte-Charcoal Steel Chassis (local +X is forward!)
    # Lower matte-charcoal armored skirt + recessed wheel wells
    b.add_box(0.0, 0.145, 0.0, 1.18, 0.11, 0.78, "sheet_charcoal", bevel=0.022, segments=2)
    # Sculpted safety-yellow upper fairing shell with sloped nose & tail chamfers
    b.add_tapered_prism(0.0, 0.255, 0.0, 1.18, 0.78, 1.06, 0.70, 0.13, "safety_yellow", bevel=0.024, segments=3)
    # Brushed stainless side scuff rails & glowing cyan autonomous status strips
    for sz in (-0.395, 0.395):
        b.add_box(0.0, 0.21, sz, 0.88, 0.042, 0.022, "stainless", bevel=0.004)
        b.add_box(0.0, 0.265, sz * 0.96, 0.62, 0.020, 0.018, "led_cyan", bevel=0.002)

    # Crisp Hazard-Chevron Bumper Guards on Front (+X) & Rear (-X)
    b.add_box( 0.595, 0.145, 0.0, 0.055, 0.105, 0.72, "hazard", bevel=0.010, uv_scale=2.6)
    b.add_box(-0.595, 0.145, 0.0, 0.055, 0.105, 0.72, "hazard", bevel=0.010, uv_scale=2.6)
    # Recessed Nose/Tail LiDAR Sensor Cove Frames
    b.add_box( 0.535, 0.245, 0.0, 0.11, 0.095, 0.26, "cast_iron", bevel=0.010)
    b.add_box(-0.535, 0.245, 0.0, 0.11, 0.095, 0.26, "cast_iron", bevel=0.010)
    # Front LED Headlight & Rear Taillight Bars
    b.add_box( 0.595, 0.245, -0.24, 0.022, 0.032, 0.14, "led_worklight", bevel=0.003)
    b.add_box( 0.595, 0.245,  0.24, 0.022, 0.032, 0.14, "led_worklight", bevel=0.003)
    b.add_box(-0.595, 0.245, -0.24, 0.022, 0.032, 0.14, "led_red", bevel=0.003)
    b.add_box(-0.595, 0.245,  0.24, 0.022, 0.032, 0.14, "led_red", bevel=0.003)

    # Lifting Scissor Deck (crossed brushed-steel scissor linkages + brushed aluminum top lift platform)
    for sz in (-0.26, 0.26):
        b.add_box(0.0, 0.34, sz, 0.62, 0.030, 0.026, "cast_iron", bevel=0.004, rz=0.18)
        b.add_box(0.0, 0.34, sz, 0.62, 0.030, 0.026, "stainless", bevel=0.004, rz=-0.18)
    b.add_box(0.02, 0.385, 0.0, 0.90, 0.038, 0.68, "stainless", bevel=0.008, segments=2)

    # Rear Safety Mast, E-Stop Button & Translucent Amber Beacon Dome
    b.add_box(-0.50, 0.58, 0.0, 0.068, 0.58, 0.072, "sheet_charcoal", bevel=0.009)
    b.add_cyl(-0.50, 0.89, 0.0, 0.056, 0.050, 0.11, "led_amber", segs=16, bevel=0.006)
    b.add_cyl(-0.50, 0.955, 0.0, 0.058, 0.052, 0.022, "cast_iron", segs=16, bevel=0.003)
    b.add_cyl(-0.54, 0.62, 0.0, 0.020, 0.024, 0.028, "led_red", segs=12, rz=math.pi * 0.5)
    b.build_object(parent=root)

    # Animated Children 1..4: 4 Heavy Vulcanized Rubber Drive Wheels with Chamfered Steel Rims (rotate around Z!)
    wheel_specs = [
        ("agv_wheel_fl", ( 0.36, 0.095, -0.35)),
        ("agv_wheel_fr", ( 0.36, 0.095,  0.35)),
        ("agv_wheel_rl", (-0.36, 0.095, -0.35)),
        ("agv_wheel_rr", (-0.36, 0.095,  0.35)),
    ]
    for wname, wpos in wheel_specs:
        wb = IndustrialMeshBuilder(wname, mats)
        # Main rubber tire (axis along glTF Z -> rotate cylinder X by 90 deg!)
        wb.add_cyl(0.0, 0.0, 0.0, 0.095, 0.095, 0.078, "rubber", segs=20, rx=math.pi * 0.5, bevel=0.012)
        # Recessed brushed steel wheel rim + hub bolts
        wb.add_cyl(0.0, 0.0, 0.0, 0.056, 0.056, 0.084, "stainless", segs=14, rx=math.pi * 0.5, bevel=0.005)
        wb.add_cyl(0.0, 0.0, 0.0, 0.024, 0.024, 0.090, "cast_iron", segs=10, rx=math.pi * 0.5, bevel=0.003)
        # 4 wheel spokes so rotation is visually unmistakable!
        for sp_i in range(4):
            ang = sp_i * math.pi * 0.5
            wb.add_box(math.cos(ang) * 0.036, math.sin(ang) * 0.036, 0.0, 0.014, 0.014, 0.088, "safety_yellow", bevel=0.002)
        wb.build_object(parent=root, loc_gltf=wpos)

    # Animated Children 5..6: Front & Rear Spinning LiDAR Scanner Domes
    for lname, lx in (("agv_lidar_f", 0.565), ("agv_lidar_r", -0.565)):
        lb = IndustrialMeshBuilder(lname, mats)
        lb.add_cyl(0.0, 0.0, 0.0, 0.056, 0.054, 0.072, "glass_lidar", segs=18, bevel=0.006)
        lb.add_cyl(0.0, 0.0, 0.0, 0.032, 0.032, 0.044, "cast_iron", segs=14, bevel=0.003)
        lb.add_box(0.022, 0.0, 0.0, 0.024, 0.026, 0.018, "led_cyan", bevel=0.002)
        lb.build_object(parent=root, loc_gltf=(lx, 0.245, 0.0))

    # Animated Child 7: Spinning Beacon Reflector Bar
    bs = IndustrialMeshBuilder("agv_beacon_spin", mats)
    bs.add_box(0.0, 0.0, 0.0, 0.072, 0.068, 0.018, "led_worklight", bevel=0.003)
    bs.build_object(parent=root, loc_gltf=(-0.50, 0.89, 0.0))

    # Swappable Cargo A: Slatted Wooden Euro-Pallet + Strapped Corrugated Meridian Auto Shipping Cartons
    pal = IndustrialMeshBuilder("agv_cargo_pallet", mats)
    # 3 bottom runners + 9 Euro-pallet stringer blocks + 5 top slatted deck boards
    for rz in (-0.25, 0.0, 0.25):
        pal.add_box(0.02, 0.014, rz, 0.82, 0.024, 0.09, "wood_pallet", bevel=0.003)
        for bx in (-0.33, 0.02, 0.37):
            pal.add_box(bx, 0.052, rz, 0.095, 0.052, 0.09, "wood_pallet", bevel=0.004)
    for si in range(5):
        sz = -0.26 + si * 0.13
        pal.add_box(0.02, 0.090, sz, 0.82, 0.022, 0.095, "wood_pallet", bevel=0.003)
    # 2x2x2 Strapped Meridian Auto Shipping Cartons
    for cy in range(2):
        for cx in (-0.17, 0.21):
            for cz in (-0.145, 0.145):
                pal.add_box(cx, 0.22 + cy * 0.245, cz, 0.35, 0.235, 0.275, "carton", bevel=0.007, segments=1, uv_mode="carton")
    pal.build_object(parent=root, loc_gltf=(0.0, 0.404, 0.0))

    # Swappable Cargo B: Heavy Steel Transport Crate with Gleaming 6061 Aluminum Billets
    bil = IndustrialMeshBuilder("agv_cargo_billet", mats)
    bil.add_box(0.02, 0.03, 0.0, 0.82, 0.05, 0.62, "sheet_charcoal", bevel=0.008)
    for sx in (-0.37, 0.41):
        for sz in (-0.28, 0.28):
            bil.add_box(sx, 0.20, sz, 0.045, 0.34, 0.045, "safety_yellow", bevel=0.006)
    for sz in (-0.28, 0.28):
        bil.add_box(0.02, 0.35, sz, 0.82, 0.04, 0.04, "sheet_charcoal", bevel=0.005)
    # Neatly stacked machined 6061-T6 aluminum billet bars
    for ry in range(3):
        for rz in (-0.15, 0.0, 0.15):
            bil.add_box(0.02, 0.105 + ry * 0.095, rz, 0.70, 0.075, 0.125, "chrome", bevel=0.007)
    bil.build_object(parent=root, loc_gltf=(0.0, 0.404, 0.0))

    return root


# ---------------------------------------------------------------------------
# Export GLB with Draco Compression & Budget Gate
# ---------------------------------------------------------------------------
def export_glb():
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_image_format="JPEG",
        export_image_quality=86,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14,
        export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=12,
    )
    sz_mb = os.path.getsize(OUT_GLB) / (1024.0 * 1024.0)
    mesh_count = len(bpy.data.meshes)
    mat_count = len(bpy.data.materials)
    tri_count = sum(len(m.polygons) for m in bpy.data.meshes)
    print(f"[factory_machines] Exported {OUT_GLB} ({sz_mb:.2f} MB, {mesh_count} meshes, {mat_count} materials, {tri_count} polys)")
    if sz_mb > 5.5:
        raise RuntimeError(f"factory_machines.glb exceeded 5.5 MB limit: {sz_mb:.2f} MB")


def main():
    reset_scene()
    mats = build_materials()

    build_mach_cnc(mats)
    build_mach_swiss(mats)
    build_mach_robot(mats)
    build_mach_wash(mats)
    build_mach_leak(mats)
    build_mach_feeder(mats)
    build_mach_palletizer(mats)
    build_mach_buffer(mats)
    build_agv_tug(mats)

    export_glb()


if __name__ == "__main__":
    main()
