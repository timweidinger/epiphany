#!/usr/bin/env python3
"""
Epiphany Act 3+: Photorealistic Industrial Factory Equipment, Galvanized Roller Conveyors,
6-Axis Robotics, AGV Suite & Shop-Floor Environment Props (Blender 5.2 LTS)

Exports (relative to repo root):
  - assets/factory_machines.glb (Draco-compressed, <= 3.5 MB)

Coordinate convention (glTF Y-up meters):
  - Floor rests at y = 0.0.
  - Local +X is forward (conveyor/flow direction East = rotY 0; AGV driving forward along +X).
  - Local +Z faces the main center aisle on Line A (viewing windows, HMI pendants, gauges).

Top-level glTF hierarchy:
  - mach_cnc          (Haas-Style VF-3 5-Axis CNC Machining Center) -> cnc_spindle_z -> cnc_spindle, cnc_trunnion, cnc_carousel, cnc_beacon
  - mach_swiss        (Swiss-32 Bar-Fed Turning Center)             -> swiss_spindle, swiss_beacon
  - mach_robot        (FANUC/KUKA 6-Axis Industrial Robot + Cell)   -> robot_waist -> robot_shoulder -> robot_elbow -> robot_jaw_l/r, robot_beacon
  - mach_wash         (Brushed Stainless Wash & Anodize Tunnel)     -> wash_beacon
  - mach_leak         (Helium Mass-Spec Leak Tester + Drag Chains)  -> leak_ram, leak_beacon
  - mach_feeder       (Heavy-Duty Billet Destacker Magazine)        -> feeder_pusher, feeder_beacon
  - mach_palletizer   (Heavy Gantry Robotic Palletizer)             -> pallet_head, pallet_beacon
  - mach_buffer       (Multi-Tier Rotary WIP Accumulator Rack)      -> buffer_rotor, buffer_beacon
  - agv_tug           (Industrial Autonomous Mobile Robot / AGV)    -> agv_wheel_fl/fr/rl/rr, agv_lidar_f/r, agv_beacon_spin, agv_lift_deck -> agv_cargo_pallet, agv_cargo_billet
  - mach_conveyor     (Galvanized Steel C-Channel Roller Conveyor Frame + Bolted H-Legs)
  - conv_roller       (Brushed-Steel Cylindrical Conveyor Roller for GPU-Instanced Spinning)
  - prop_estop_sensor (Conveyor Yellow Mushroom E-Stop Box + Flex Conduit + Photoelectric Sensor)
  - prop_dock_leveler (Recessed Diamond-Plate Dock Leveler + Laminated Rubber Bumpers)
  - prop_dock_door    (Weathered Ribbed Galvanized Sectional Roll-Up Dock Door + Tracks + Vision Lites)
  - prop_bollard      (Scuffed Safety-Yellow Steel Pipe Bollard + Bolted Baseplate)
  - prop_tool_cabinet (Scuffed Red Rolling Mechanic Tool Cabinet + Steel Utility Cart)
  - prop_mesh_cage    (Galvanized Wire-Mesh Industrial Parts Cage Holding Machined Manifolds)
  - prop_pallet_stack (Stacked Slatted Euro-Pallets with Strapped Kraft Shipping Cartons)
  - prop_pallet_jack  (Parked Safety-Yellow Manual Hydraulic Pallet Jack)
  - prop_hvac_unit    (Overhead Industrial Ceiling HVAC / Air-Handler Unit)
  - prop_safety_fence (Yellow Steel-Post Wire-Mesh Perimeter Safety Fencing Panel)
  - prop_switchgear   (Wall-Mounted NEMA-12 Electrical Switchgear Cabinet + Conduit Drops)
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

    # 1. Fine Horizontal Satin-Brushed 316 Stainless Steel (512x512, zero vertical zebra striping!)
    s5 = 512
    steel_plate = _load_plate_rgb("cnc_brushed_steel.jpg", s5)
    rng_st = np.random.default_rng(101)
    # Fine subtle horizontal brush micro-streaks (along X / U axis -> varies gently across rows Y / V!)
    horiz_brush = rng_st.normal(0.0, 0.018, (s5, 1)).astype(np.float32)
    fine_grain = _tile_noise(s5, 64, 102) * 0.45 + _tile_noise(s5, 128, 103) * 0.55
    macro_mottle = _fbm(s5, [4, 10, 22], 109)
    if steel_plate is not None:
        # Keep original photographic horizontal orientation and blend softly so satin metal looks crisp & clean
        lum_st = steel_plate[:, :, 0] * 0.299 + steel_plate[:, :, 1] * 0.587 + steel_plate[:, :, 2] * 0.114
        lum_centered = (lum_st - float(np.mean(lum_st))) * 0.42
        lum_st_n = np.clip(0.54 + lum_centered + horiz_brush + (fine_grain - 0.5) * 0.08 + (macro_mottle - 0.5) * 0.14, 0.0, 1.0)
        st_alb = np.stack([
            np.clip(0.54 + (lum_st_n - 0.5) * 0.18, 0.36, 0.72),
            np.clip(0.55 + (lum_st_n - 0.5) * 0.18, 0.37, 0.73),
            np.clip(0.56 + (lum_st_n - 0.5) * 0.18, 0.38, 0.74),
        ], axis=-1)
        st_orm = np.stack([
            np.ones((s5, s5), dtype=np.float32),
            np.clip(0.30 + (1.0 - lum_st_n) * 0.14, 0.22, 0.44),
            np.full((s5, s5), 0.88, dtype=np.float32),
        ], axis=-1)
        st_nrm_img = _make_image("tex_stainless_norm", _height_to_normal(lum_st_n, 1.05), "Non-Color")
    else:
        brush_h = np.clip(0.5 + horiz_brush * 1.8 + (fine_grain - 0.5) * 0.16, 0.0, 1.0)
        st_alb = np.stack([
            np.clip(0.54 + (brush_h - 0.5) * 0.14, 0.38, 0.72),
            np.clip(0.55 + (brush_h - 0.5) * 0.14, 0.39, 0.73),
            np.clip(0.56 + (brush_h - 0.5) * 0.14, 0.40, 0.74),
        ], axis=-1)
        st_orm = np.stack([
            np.ones((s5, s5), dtype=np.float32),
            np.clip(0.30 + (1.0 - brush_h) * 0.12, 0.22, 0.42),
            np.full((s5, s5), 0.88, dtype=np.float32),
        ], axis=-1)
        st_nrm_img = _make_image("tex_stainless_norm", _height_to_normal(brush_h, 1.1), "Non-Color")

    mats["stainless"] = make_pbr_mat(
        "mat_stainless_brushed",
        base_img=_make_image("tex_stainless_alb", st_alb, "sRGB"),
        orm_img=_make_image("tex_stainless_orm", st_orm, "Non-Color"),
        normal_img=st_nrm_img,
        normal_strength=0.22,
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

    # 5. Authentic KUKA / FANUC Industrial Safety-Orange Cast Aluminum Powder Coat (matches DSLR robot ref!)
    fo_alb = np.stack([
        np.clip(0.88 + (pc_wear - 0.5) * 0.08 - pc_smudge * 0.08, 0.66, 0.95),
        np.clip(0.32 + (pc_wear - 0.5) * 0.06 - pc_smudge * 0.05, 0.20, 0.42),
        np.clip(0.04 + (pc_wear - 0.5) * 0.03, 0.01, 0.10),
    ], axis=-1)
    fo_orm = np.stack([
        np.ones((s2, s2), dtype=np.float32),
        np.clip(0.32 + (pc_wear - 0.5) * 0.14, 0.24, 0.48),
        np.full((s2, s2), 0.18, dtype=np.float32),
    ], axis=-1)
    mats["fanuc_orange"] = make_pbr_mat(
        "mat_fanuc_orange",
        base_img=_make_image("tex_fanuc_alb", fo_alb, "sRGB"),
        orm_img=_make_image("tex_fanuc_orm", fo_orm, "Non-Color"),
        normal_img=pc_norm_img,
        normal_strength=0.28,
        clearcoat=0.35,
        coat_roughness=0.26,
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

    # 13. Hot-Dip Galvanized Spangled Steel (Conveyor C-Channel Frames, H-Legs, Wire Cages, HVAC)
    s_galv = 512
    spangle = _fbm(s_galv, [16, 36, 72], 612)
    galv_grime = np.clip((_fbm(s_galv, [6, 14, 28], 619) - 0.54) * 2.2, 0.0, 1.0)
    if steel_plate is not None:
        gv_lum = steel_plate[:, :, 0] * 0.299 + steel_plate[:, :, 1] * 0.587 + steel_plate[:, :, 2] * 0.114
        gv_h = np.clip((gv_lum - float(np.mean(gv_lum))) * 1.1 + spangle * 0.55 + 0.22, 0.0, 1.0)
    else:
        gv_h = spangle
    gv_alb = np.stack([
        np.clip(0.46 + (gv_h - 0.5) * 0.20 - galv_grime * 0.14, 0.24, 0.68),
        np.clip(0.47 + (gv_h - 0.5) * 0.20 - galv_grime * 0.14, 0.25, 0.69),
        np.clip(0.48 + (gv_h - 0.5) * 0.20 - galv_grime * 0.13, 0.26, 0.70),
    ], axis=-1)
    gv_orm = np.stack([
        np.ones((s_galv, s_galv), dtype=np.float32),
        np.clip(0.38 + (1.0 - gv_h) * 0.18 + galv_grime * 0.20, 0.26, 0.72),
        np.clip(0.82 - galv_grime * 0.22, 0.54, 0.88),
    ], axis=-1)
    mats["galv_steel"] = make_pbr_mat(
        "mat_galv_steel",
        base_img=_make_image("tex_galv_alb", gv_alb, "sRGB"),
        orm_img=_make_image("tex_galv_orm", gv_orm, "Non-Color"),
        normal_img=_make_image("tex_galv_norm", _height_to_normal(gv_h, 2.0), "Non-Color"),
        normal_strength=0.44,
    )

    # 14. Bright CNC-Milled 6061-T6 Machined Aluminum (Conveyor Rollers, Robot Jaws, Machined Manifolds)
    mats["machined_alum"] = make_pbr_mat(
        "mat_machined_alum",
        base_rgb=(0.76, 0.78, 0.81),
        normal_img=st_nrm_img,
        roughness=0.20,
        metallic=0.95,
        normal_strength=0.26,
    )

    # 15. Metallic Treaded Steel Diamond-Plate (Shipping Bay Recessed Dock Levelers - catches overhead LED specular!)
    s_dp = 256
    yy_d, xx_d = np.mgrid[0:s_dp, 0:s_dp].astype(np.float32)
    cell = 16.0
    cx_d = np.mod(xx_d, cell) / cell - 0.5
    cy_d = np.mod(yy_d, cell) / cell - 0.5
    parity = (np.floor(xx_d / cell).astype(np.int32) + np.floor(yy_d / cell).astype(np.int32)) & 1
    u_rot = np.where(parity == 0, (cx_d + cy_d) * 0.707, (cx_d - cy_d) * 0.707)
    v_rot = np.where(parity == 0, (-cx_d + cy_d) * 0.707, (cx_d + cy_d) * 0.707)
    lug = np.clip(1.0 - (np.abs(u_rot) / 0.34 + np.abs(v_rot) / 0.11), 0.0, 1.0)
    dp_wear = _fbm(s_dp, [4, 12, 24], 711)
    dp_h = np.clip(0.14 + lug * 0.78 + (dp_wear - 0.5) * 0.12, 0.0, 1.0)
    # Weathered steel-gray #3d4248 base with brighter burnished lug peaks (zero matte black slab!)
    dp_alb = np.stack([
        np.clip(0.24 + lug * 0.24 + (dp_wear - 0.5) * 0.10, 0.14, 0.54),
        np.clip(0.25 + lug * 0.24 + (dp_wear - 0.5) * 0.10, 0.15, 0.55),
        np.clip(0.27 + lug * 0.25 + (dp_wear - 0.5) * 0.10, 0.16, 0.57),
    ], axis=-1)
    dp_orm = np.stack([
        np.ones((s_dp, s_dp), dtype=np.float32),
        np.clip(0.42 - lug * 0.20 + (dp_wear - 0.5) * 0.10, 0.18, 0.52),
        np.clip(0.74 + lug * 0.18, 0.68, 0.94),
    ], axis=-1)
    mats["diamond_plate"] = make_pbr_mat(
        "mat_diamond_plate",
        base_img=_make_image("tex_diamond_alb", dp_alb, "sRGB"),
        orm_img=_make_image("tex_diamond_orm", dp_orm, "Non-Color"),
        normal_img=_make_image("tex_diamond_norm", _height_to_normal(dp_h, 4.4), "Non-Color"),
        normal_strength=0.92,
    )

    # 16. Scuffed Mechanic Crimson-Red Tool Cabinet Enamel
    tr_wear = _fbm(s2, [6, 16, 36], 742)
    tr_scuff = np.clip((tr_wear - 0.66) * 2.8, 0.0, 1.0)
    tr_alb = np.stack([
        np.clip(0.58 - tr_scuff * 0.24 + (pc_wear - 0.5) * 0.06, 0.24, 0.66),
        np.clip(0.06 + tr_scuff * 0.08, 0.03, 0.18),
        np.clip(0.05 + tr_scuff * 0.08, 0.03, 0.18),
    ], axis=-1)
    mats["tool_red"] = make_pbr_mat(
        "mat_tool_red",
        base_img=_make_image("tex_tool_red_alb", tr_alb, "sRGB"),
        normal_img=pc_norm_img,
        roughness=0.32,
        metallic=0.22,
        normal_strength=0.28,
        clearcoat=0.45,
        coat_roughness=0.22,
    )

    # 17. NEMA-12 ANSI-61 Industrial Electrical Switchgear Gray & Wire Mesh / Drag Chain
    mats["switchgear_gray"] = make_pbr_mat(
        "mat_switchgear_gray",
        base_rgb=(0.36, 0.39, 0.41),
        normal_img=pc_norm_img,
        roughness=0.44,
        metallic=0.24,
        normal_strength=0.24,
    )
    mats["drag_chain_black"] = make_pbr_mat(
        "mat_drag_chain_black",
        base_rgb=(0.055, 0.060, 0.068),
        normal_img=mats["rubber"].node_tree.nodes["Image Texture"].image,
        roughness=0.66,
        metallic=0.08,
        normal_strength=0.62,
    )

    # 18. Weathered Ribbed Galvanized Sectional Roll-Up Dock Door (dirtier industrial weathering matching DSLR ref!)
    s_dd = 512
    dd_img = np.zeros((s_dd, s_dd, 3), dtype=np.float32)
    dd_h = np.full((s_dd, s_dd), 0.5, dtype=np.float32)
    dd_grime = _fbm(s_dd, [6, 16, 36], 883)
    dd_streaks = _tile_noise(s_dd, 32, 889) * 0.6 + _tile_noise(s_dd, 64, 891) * 0.4
    yy_dd, xx_dd = np.mgrid[0:s_dd, 0:s_dd].astype(np.float32)
    sec_h = s_dd / 9.0
    sec_phase = np.mod(yy_dd, sec_h) / sec_h
    rib_wave = np.sin(sec_phase * math.pi * 6.0) * 0.032
    seam = (sec_phase < 0.055) | (sec_phase > 0.955)
    # Gritty grime accumulation on lower 45% + vertical rain/oil streaks along panel stiles
    bottom_dirt = np.clip((1.0 - yy_dd / (s_dd * 0.48)), 0.0, 1.0) ** 1.45 * 0.28
    scuff_dirt = np.clip((dd_grime - 0.46) * 1.9, 0.0, 1.0) * 0.16 + (dd_streaks - 0.5) * 0.08
    base_val = np.clip(0.55 + rib_wave - bottom_dirt - scuff_dirt, 0.18, 0.68)
    base_val = np.where(seam, base_val * 0.28, base_val)
    dd_img[:, :, 0] = base_val * 0.99
    dd_img[:, :, 1] = base_val * 0.97
    dd_img[:, :, 2] = base_val * 0.93
    dd_h = np.where(seam, 0.08, np.clip(0.55 + rib_wave * 4.8, 0.15, 0.90))
    for vx in (int(s_dd * 0.33), int(s_dd * 0.67)):
        dd_img[:, max(0, vx - 3):min(s_dd, vx + 3), :] *= 0.44
        dd_h[:, max(0, vx - 3):min(s_dd, vx + 3)] = 0.22
    dd_em = np.zeros((s_dd, s_dd, 3), dtype=np.float32)
    for wx0, wx1 in ((128, 224), (288, 384)):
        _draw_rect(dd_img, wx0 - 6, 250, wx1 + 6, 294, (0.14, 0.15, 0.17))
        _draw_rect(dd_img, wx0, 256, wx1, 288, (0.82, 0.86, 0.90))
        _draw_rect(dd_em, wx0, 256, wx1, 288, (0.62, 0.68, 0.74))
    mats["dock_door_galv"] = make_pbr_mat(
        "mat_dock_door_galv",
        base_img=_make_image("tex_dock_door_alb", dd_img, "sRGB"),
        normal_img=_make_image("tex_dock_door_norm", _height_to_normal(dd_h, 2.6), "Non-Color"),
        emissive_img=_make_image("tex_dock_door_em", dd_em, "sRGB"),
        emissive_strength=0.82,
        roughness=0.56,
        metallic=0.42,
        normal_strength=0.52,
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
        # Use sharp flat shading on beveled boxes (auto-smooth crisp machined sheet-metal look, ZERO pillow-shading!)
        slot = self._slot(mat_key)
        self._merge_tmp(tmp, slot, rot_m, loc_v, uv_mode, uv_scale, (0.0, 0.0, 0.0, sx, sz, sy), smooth=False)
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
    """Adds authentic 3-tier industrial Andon stack light tower (red / amber / live green) matching DSLR ref."""
    builder.add_cyl(gx, gy + 0.015, gz, 0.036, 0.032, 0.03, "cast_iron", segs=12, bevel=0.003)
    builder.add_cyl(gx, gy + 0.14, gz, 0.013, 0.013, 0.24, "stainless", segs=12, bevel=0.002)
    # Dark base collar + Red top tier + Amber middle tier + dark separator rings (matches DSLR ref!)
    builder.add_cyl(gx, gy + 0.27, gz, 0.035, 0.035, 0.032, "cast_iron", segs=14, bevel=0.003)
    builder.add_cyl(gx, gy + 0.45, gz, 0.034, 0.034, 0.065, "led_amber", segs=14, bevel=0.003)
    builder.add_cyl(gx, gy + 0.525, gz, 0.034, 0.034, 0.065, "led_red", segs=14, bevel=0.003)
    builder.add_cyl(gx, gy + 0.57, gz, 0.037, 0.034, 0.025, "cast_iron", segs=14, bevel=0.004)

    # Separate live green/status lens mesh so factory_3d.js swaps status cleanly at zero cost!
    b = IndustrialMeshBuilder(beacon_name, mats)
    b.add_cyl(0.0, 0.0, 0.0, 0.034, 0.034, 0.085, "led_green", segs=16, bevel=0.003)
    b.build_object(parent=parent, loc_gltf=(gx, gy + 0.35, gz))


# ---------------------------------------------------------------------------
# 1. mach_cnc: Haas-Style VF-3 5-Axis CNC Machining Center (matches DSLR ref)
# ---------------------------------------------------------------------------
def build_mach_cnc(mats):
    root = make_empty("mach_cnc")
    b = IndustrialMeshBuilder("mach_cnc_body", mats)

    # Heavy dark charcoal lower skirt & cast-iron leveling feet (matches Haas DSLR ref!)
    for sx in (-0.42, 0.42):
        for sz in (-0.38, 0.38):
            b.add_cyl(sx, 0.025, sz, 0.048, 0.042, 0.05, "cast_iron", segs=10, bevel=0.003)
    b.add_box(0.0, 0.06, 0.0, 0.96, 0.06, 0.94, "cast_iron", bevel=0.008, segments=1)
    b.add_box(0.0, 0.44, 0.0, 0.94, 0.70, 0.92, "sheet_charcoal", bevel=0.020, segments=2)

    # Lower front recessed service access panel seams + stainless latches
    b.add_box(-0.22, 0.44, 0.466, 0.38, 0.52, 0.020, "cast_iron", bevel=0.008, segments=2)
    b.add_box( 0.22, 0.44, 0.466, 0.38, 0.52, 0.020, "cast_iron", bevel=0.008, segments=2)
    b.add_box(-0.07, 0.52, 0.480, 0.020, 0.08, 0.016, "chrome", bevel=0.003)
    b.add_box( 0.07, 0.52, 0.480, 0.020, 0.08, 0.016, "chrome", bevel=0.003)

    # Sculpted Haas warm off-white upper sheet-metal enclosure (back + wide side shrouds)
    b.add_box(0.0, 1.42, -0.27, 0.94, 1.28, 0.38, "sheet_ivory", bevel=0.024, segments=3)
    for sx in (-0.40, 0.40):
        b.add_box(sx, 1.36, 0.20, 0.14, 1.18, 0.52, "sheet_ivory", bevel=0.018, segments=2)
        for lv in range(5):
            b.add_box(sx + (0.074 if sx > 0 else -0.074), 1.16 + lv * 0.085, -0.24, 0.014, 0.032, 0.26, "sheet_charcoal", bevel=0.003)

    # Side frosted observation window on left flank (matching Haas DSLR ref!)
    b.add_box(-0.474, 1.38, 0.16, 0.012, 0.64, 0.34, "glass_tinted", bevel=0.003, segments=1)

    # Illuminated brushed-stainless interior machining chamber
    b.add_box(0.0, 1.34, -0.06, 0.68, 1.06, 0.04, "stainless", bevel=0.006)
    b.add_box(-0.33, 1.34, 0.18, 0.03, 1.06, 0.46, "sheet_charcoal", bevel=0.004)
    b.add_box( 0.33, 1.34, 0.18, 0.03, 1.06, 0.46, "sheet_charcoal", bevel=0.004)
    # Bright crisp overhead LED worklight bar inside chamber
    b.add_box(0.0, 1.84, 0.16, 0.58, 0.040, 0.18, "led_worklight", bevel=0.005)
    b.add_box(0.0, 1.56, -0.03, 0.52, 0.028, 0.020, "led_worklight", bevel=0.004)

    # Fixed 5-axis trunnion base & side support stanchions on the machining bed
    b.add_box(0.0, 0.83, 0.18, 0.60, 0.06, 0.36, "cast_iron", bevel=0.008)
    for tz in (0.09, 0.18, 0.27):
        b.add_box(0.0, 0.865, tz, 0.56, 0.010, 0.014, "chrome", bevel=0.002)
    for sx in (-0.23, 0.23):
        b.add_box(sx, 0.96, 0.18, 0.075, 0.20, 0.16, "cast_iron", bevel=0.008)
        b.add_cyl(sx, 1.02, 0.18, 0.048, 0.048, 0.082, "stainless", segs=14, rz=math.pi * 0.5, bevel=0.004)

    # Twin articulated blue flexible coolant nozzles aimed at spindle tip
    b.add_tube_path([(-0.18, 1.58, 0.06), (-0.16, 1.36, 0.14), (-0.09, 1.18, 0.18)], 0.013, "nozzle_blue", segs=8)
    b.add_tube_path([( 0.18, 1.58, 0.06), ( 0.16, 1.36, 0.14), ( 0.09, 1.18, 0.18)], 0.013, "nozzle_blue", segs=8)

    # Upper dark charcoal spindle head column tower & roof canopy (matches Haas DSLR silhouette!)
    b.add_box(0.0, 2.02, 0.0, 0.98, 0.24, 0.96, "sheet_charcoal", bevel=0.022, segments=2)
    b.add_box(0.0, 2.02, 0.486, 0.88, 0.20, 0.014, "badge_haas", bevel=0.0, uv_mode="panel_z")
    b.add_box(0.0, 2.02, -0.486, 0.88, 0.20, 0.014, "badge_haas", bevel=0.0, uv_mode="panel_z")
    b.add_box(-0.496, 2.02, 0.0, 0.014, 0.20, 0.86, "badge_haas", bevel=0.0, uv_mode="panel_x")
    # Tall central Z-column shroud & side cylindrical tool-magazine drum atop roof
    b.add_box(0.02, 2.34, -0.10, 0.30, 0.44, 0.32, "sheet_charcoal", bevel=0.018)
    b.add_cyl(-0.22, 2.26, -0.06, 0.16, 0.16, 0.22, "cast_iron", segs=18, rz=math.pi * 0.5, bevel=0.012)
    # Black drag chain curving over top of Z-column
    b.add_tube_path([(-0.02, 2.54, -0.10), (-0.12, 2.60, -0.16), (-0.22, 2.48, -0.22), (-0.22, 2.18, -0.24)], 0.032, "drag_chain_black", segs=8)

    # Sliding tinted safety-glass doors + dark frames + twin curved stainless door handles
    b.add_box(0.0, 1.34, 0.445, 0.64, 0.98, 0.022, "glass_tinted", bevel=0.004, segments=1)
    for sx in (-0.31, 0.31):
        b.add_box(sx, 1.34, 0.452, 0.042, 1.00, 0.036, "sheet_charcoal", bevel=0.004)
    b.add_box(0.0, 1.83, 0.455, 0.66, 0.04, 0.04, "sheet_charcoal", bevel=0.005)
    for hx in (-0.24, 0.24):
        b.add_cyl(hx, 1.30, 0.488, 0.011, 0.011, 0.32, "chrome", segs=10, bevel=0.002)
        b.add_box(hx, 1.45, 0.470, 0.018, 0.022, 0.04, "chrome", bevel=0.002)
        b.add_box(hx, 1.15, 0.470, 0.018, 0.022, 0.04, "chrome", bevel=0.002)

    # Articulated Stainless Operator Control Pendant with G-Code LCD, Keypad, E-Stop, MPG Handwheel & Air-Gun Hose
    b.add_tube_path([(0.44, 1.42, 0.32), (0.50, 1.42, 0.48), (0.43, 1.40, 0.54)], 0.022, "stainless", segs=10)
    px, py, pz = 0.44, 1.38, 0.56
    pry = -0.34
    b.add_box(px, py, pz, 0.34, 0.42, 0.075, "sheet_ivory", bevel=0.014, segments=2, ry=pry)
    b.add_box(px - 0.014, py + 0.075, pz + 0.038, 0.28, 0.20, 0.012, "gcode_cnc", bevel=0.0, ry=pry, uv_mode="panel_z")
    b.add_box(px - 0.03, py - 0.11, pz + 0.036, 0.18, 0.12, 0.014, "cast_iron", bevel=0.003, ry=pry)
    b.add_cyl(px + 0.08, py - 0.07, pz + 0.055, 0.020, 0.024, 0.028, "led_red", segs=12, rx=math.pi * 0.5, ry=pry)
    b.add_cyl(px + 0.08, py - 0.14, pz + 0.052, 0.034, 0.034, 0.024, "chrome", segs=14, rx=math.pi * 0.5, ry=pry)
    # Coiled black air-gun hose looping beneath pendant
    b.add_tube_path([(px + 0.02, py - 0.22, pz), (px + 0.06, 0.86, pz + 0.04), (px - 0.04, 0.72, pz - 0.04), (px - 0.10, 0.96, pz - 0.08)], 0.010, "rubber", segs=8)

    # Authentic Angled Stainless/Charcoal Cylindrical Chip Auger Chute + Discharge Collector Box (matches Haas DSLR ref!)
    b.add_tube_path([(-0.44, 0.20, 0.16), (-0.58, 0.34, 0.16), (-0.72, 0.52, 0.16)], 0.056, "stainless", segs=14)
    b.add_cyl(-0.46, 0.20, 0.16, 0.072, 0.072, 0.08, "cast_iron", segs=14, rz=math.pi * 0.5, bevel=0.005)
    b.add_box(-0.74, 0.56, 0.16, 0.16, 0.18, 0.22, "sheet_charcoal", bevel=0.010, segments=2)
    b.add_box(0.476, 1.06, -0.10, 0.010, 0.16, 0.16, "decal_warning", bevel=0.0, uv_mode="panel_x")

    add_stack_light_tower(b, root, mats, "cnc_beacon", 0.38, 2.14, -0.34)
    b.build_object(parent=root)

    # Animated Child 1: Internal 5-Axis Tilting Trunnion Rotary Table + Machined 6061 Aluminum Manifold Workpiece!
    tr = IndustrialMeshBuilder("cnc_trunnion", mats)
    tr.add_box(0.0, 0.0, 0.0, 0.38, 0.045, 0.22, "cast_iron", bevel=0.008)
    tr.add_cyl(0.0, 0.036, 0.0, 0.105, 0.112, 0.032, "stainless", segs=20, bevel=0.004)
    # Detailed CNC-machined 6061 aluminum manifold housing clamped on the trunnion rotary platter
    tr.add_box(0.0, 0.095, 0.0, 0.18, 0.088, 0.125, "machined_alum", bevel=0.007, segments=2)
    tr.add_box(0.0, 0.145, 0.0, 0.12, 0.022, 0.085, "machined_alum", bevel=0.004)
    for bx in (-0.055, 0.0, 0.055):
        tr.add_cyl(bx, 0.095, 0.064, 0.018, 0.018, 0.014, "cast_iron", segs=12, rx=math.pi * 0.5)
    for sx in (-0.115, 0.115):
        tr.add_box(sx, 0.075, 0.0, 0.032, 0.055, 0.045, "sheet_charcoal", bevel=0.004)
    tr.build_object(parent=root, loc_gltf=(0.0, 1.00, 0.18))

    # Animated Child 2: Z-Axis Plunging Spindle Head Carriage (cnc_spindle_z) -> Rotating BT40 Spindle (cnc_spindle)
    spz = IndustrialMeshBuilder("cnc_spindle_z", mats)
    spz.add_box(0.0, 0.16, -0.06, 0.20, 0.26, 0.16, "sheet_charcoal", bevel=0.012, segments=2)
    spz.add_cyl(0.0, 0.06, 0.0, 0.105, 0.115, 0.20, "cast_iron", segs=18, bevel=0.008)
    spz_obj = spz.build_object(parent=root, loc_gltf=(0.0, 1.54, 0.18))

    sp = IndustrialMeshBuilder("cnc_spindle", mats)
    sp.add_cyl(0.0, 0.04, 0.0, 0.076, 0.092, 0.10, "stainless", segs=18, bevel=0.006)
    sp.add_cyl(0.0, -0.05, 0.0, 0.044, 0.060, 0.10, "chrome", segs=16, bevel=0.004)
    sp.add_cyl(0.0, -0.13, 0.0, 0.022, 0.034, 0.075, "brass", segs=14, bevel=0.003)
    sp.add_cyl(0.0, -0.21, 0.0, 0.010, 0.010, 0.11, "chrome", segs=10, bevel=0.002)
    for a_idx in range(4):
        ang = a_idx * math.pi * 0.5
        sp.add_box(math.cos(ang) * 0.050, -0.04, math.sin(ang) * 0.050, 0.016, 0.055, 0.016, "fanuc_orange", bevel=0.002)
    sp.build_object(parent=spz_obj, loc_gltf=(0.0, -0.08, 0.0))

    # Animated Child 3: 20-Tool Side ATC Rotary Carousel visible inside left chamber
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
# 3. mach_robot: FANUC/KUKA-Style 6-Axis Articulated Industrial Robot + Cell (matches DSLR ref)
# ---------------------------------------------------------------------------
def build_mach_robot(mats):
    root = make_empty("mach_robot")
    b = IndustrialMeshBuilder("mach_robot_cell", mats)

    # Heavy Welded Gusseted Dark-Steel Floor Pedestal at z = -0.30 (matches ref_machine_6axis_robot_agv!)
    pz = -0.30
    b.add_box(0.0, 0.022, pz, 0.56, 0.044, 0.50, "cast_iron", bevel=0.006)
    for bx in (-0.23, 0.0, 0.23):
        for bz in (-0.20, 0.20):
            if bx == 0.0 and bz == 0.0:
                continue
            b.add_cyl(bx, 0.052, pz + bz, 0.014, 0.014, 0.022, "chrome", segs=6)
    # Welded steel pedestal column + top mounting flange plate
    b.add_box(0.0, 0.44, pz, 0.34, 0.80, 0.34, "cast_iron", bevel=0.010)
    b.add_box(0.0, 0.86, pz, 0.46, 0.045, 0.44, "cast_iron", bevel=0.008)
    # 8 Heavy triangular welded steel gusset plates around pedestal base & upper riser
    for gx in (-0.19, 0.19):
        b.add_tapered_prism(gx, 0.22, pz, 0.09, 0.028, 0.025, 0.028, 0.36, "cast_iron", bevel=0.003)
    for gz in (-0.18, 0.18):
        b.add_tapered_prism(0.0, 0.22, pz + gz, 0.028, 0.09, 0.028, 0.025, 0.36, "cast_iron", bevel=0.003)
    # Circular machined steel mounting flange ring + 8 hex bolts directly under robot turret
    b.add_cyl(0.0, 0.90, pz, 0.185, 0.175, 0.045, "stainless", segs=18, bevel=0.005)
    b.add_cyl(0.0, 1.00, pz, 0.145, 0.132, 0.16, "cast_iron", segs=18, bevel=0.008)
    for bi in range(8):
        ang = 2.0 * math.pi * bi / 8.0
        b.add_cyl(math.cos(ang) * 0.155, 0.928, pz + math.sin(ang) * 0.155, 0.012, 0.012, 0.022, "chrome", segs=6)

    # Pass-through Galvanized C-Channel Steel Roller Conveyor Bed at front half (z = +0.16, y = 0.855)
    for sz in (-0.12, 0.42):
        b.add_box(0.0, 0.855, sz, 0.99, 0.095, 0.036, "galv_steel", bevel=0.004)
        b.add_box(0.0, 0.902, sz, 0.99, 0.016, 0.056, "galv_steel", bevel=0.002)
        b.add_box(0.0, 0.808, sz, 0.99, 0.016, 0.056, "galv_steel", bevel=0.002)
    for rx in (-0.40, -0.24, -0.08, 0.08, 0.24, 0.40):
        b.add_cyl(rx, 0.855, 0.15, 0.028, 0.028, 0.50, "machined_alum", segs=12, rx=math.pi * 0.5, bevel=0.003)
    # Bolted galvanized H-frame support legs for pass-through conveyor
    for lx in (-0.38, 0.38):
        for lz in (-0.10, 0.40):
            b.add_box(lx, 0.42, lz, 0.048, 0.80, 0.048, "galv_steel", bevel=0.004)
            b.add_cyl(lx, 0.016, lz, 0.042, 0.042, 0.028, "cast_iron", segs=10)
        b.add_box(lx, 0.28, 0.15, 0.036, 0.038, 0.48, "galv_steel", bevel=0.003)

    # Yellow Structural Safety Perimeter Fence Posts + Wire-Mesh Back Panel (matches DSLR background!)
    for sx in (-0.46, 0.46):
        b.add_box(sx, 0.92, -0.46, 0.058, 1.78, 0.058, "safety_yellow", bevel=0.008)
        b.add_box(sx, 0.025, -0.46, 0.14, 0.036, 0.14, "cast_iron", bevel=0.004)
    for ry in (0.14, 0.94, 1.76):
        b.add_box(0.0, ry, -0.46, 0.94, 0.046, 0.042, "safety_yellow", bevel=0.006)
    # Welded dark steel wire-mesh grid bars in rear safety fence
    for wx in (-0.32, -0.16, 0.0, 0.16, 0.32):
        b.add_box(wx, 0.95, -0.46, 0.010, 1.58, 0.010, "cast_iron", bevel=0.0)
    for wy in (0.34, 0.54, 0.74, 1.14, 1.34, 1.54):
        b.add_box(0.0, wy, -0.46, 0.86, 0.010, 0.010, "cast_iron", bevel=0.0)
    # Floor cable conduit entering pedestal base
    b.add_tube_path([(-0.44, 0.03, -0.32), (-0.28, 0.04, -0.30), (-0.16, 0.18, -0.30)], 0.026, "rubber", segs=8)

    add_stack_light_tower(b, root, mats, "robot_beacon", 0.42, 1.80, -0.46)
    b.build_object(parent=root)

    # Articulated Hierarchy: robot_waist -> robot_shoulder -> robot_elbow -> robot_jaw_l & robot_jaw_r
    waist = IndustrialMeshBuilder("robot_waist", mats)
    waist.add_cyl(0.0, 0.06, 0.0, 0.138, 0.128, 0.12, "fanuc_orange", segs=18, bevel=0.010)
    waist.add_tapered_prism(0.0, 0.17, 0.02, 0.23, 0.23, 0.18, 0.19, 0.18, "fanuc_orange", bevel=0.022, segments=3)
    # Large rear black servo motor & counterbalance cylinder (matches KUKA DSLR ref!)
    waist.add_cyl(-0.13, 0.18, -0.05, 0.062, 0.058, 0.22, "cast_iron", segs=16, rx=math.pi * 0.5, bevel=0.008)
    waist.add_cyl(0.12, 0.17, -0.04, 0.050, 0.050, 0.16, "sheet_charcoal", segs=14, rx=math.pi * 0.5, bevel=0.006)
    waist_obj = waist.build_object(parent=root, loc_gltf=(0.0, 1.07, pz))

    # Shoulder Pivot (rotates around X!)
    shoulder = IndustrialMeshBuilder("robot_shoulder", mats)
    shoulder.add_cyl(0.0, 0.0, 0.0, 0.102, 0.102, 0.28, "cast_iron", segs=18, rz=math.pi * 0.5, bevel=0.008)
    shoulder.add_cyl(0.155, 0.0, 0.0, 0.072, 0.072, 0.042, "stainless", segs=16, rz=math.pi * 0.5, bevel=0.005)
    shoulder.add_cyl(-0.155, 0.0, 0.0, 0.064, 0.064, 0.065, "sheet_charcoal", segs=14, rz=math.pi * 0.5, bevel=0.005)
    # Sculpted curved cast-orange lower arm casting + structural black cable clamps
    shoulder.add_tapered_prism(0.0, 0.27, 0.02, 0.150, 0.170, 0.118, 0.135, 0.54, "fanuc_orange", bevel=0.020, segments=3)
    for sx in (-0.076, 0.076):
        shoulder.add_box(sx, 0.27, 0.02, 0.018, 0.42, 0.046, "cast_iron", bevel=0.004)
    # Thick Black Corrugated Dress-Pack Cable Loop + Clamp Collars (matches ref_machine_6axis_robot_agv!)
    shoulder.add_tube_path([(-0.08, -0.04, -0.10), (-0.13, 0.14, -0.14), (-0.12, 0.36, -0.11), (-0.08, 0.53, -0.04)], 0.032, "drag_chain_black", segs=10)
    shoulder.add_tube_path([( 0.09, -0.02, -0.08), ( 0.12, 0.18, -0.11), ( 0.10, 0.40, -0.08), ( 0.06, 0.54, -0.03)], 0.020, "rubber", segs=8)
    for cy in (0.14, 0.36):
        shoulder.add_box(-0.105, cy, -0.09, 0.055, 0.036, 0.068, "cast_iron", bevel=0.004)
    shoulder_obj = shoulder.build_object(parent=waist_obj, loc_gltf=(0.0, 0.21, 0.0))

    # Elbow Pivot (rotates around X!)
    elbow = IndustrialMeshBuilder("robot_elbow", mats)
    elbow.add_cyl(0.0, 0.0, 0.0, 0.088, 0.088, 0.24, "cast_iron", segs=18, rz=math.pi * 0.5, bevel=0.007)
    elbow.add_cyl(0.130, 0.0, 0.0, 0.058, 0.058, 0.036, "stainless", segs=14, rz=math.pi * 0.5, bevel=0.004)
    # Triple stacked rear black servo motor pack on elbow (exact KUKA DSLR detail!)
    for mz in (-0.14, -0.19):
        elbow.add_cyl(0.0, 0.04, mz, 0.058, 0.052, 0.12, "cast_iron", segs=14, rx=math.pi * 0.5, bevel=0.006)
    # Sculpted tapered cast-orange forearm extending forward (+Z toward pass-through conveyor!)
    elbow.add_tapered_prism(0.0, 0.0, 0.23, 0.122, 0.122, 0.082, 0.082, 0.44, "fanuc_orange", bevel=0.016, segments=3, rx=math.pi * 0.5)
    # Upper black dress-pack guide box + arching corrugated dress-pack cable loop down to wrist!
    elbow.add_box(0.0, 0.12, 0.04, 0.085, 0.068, 0.20, "sheet_charcoal", bevel=0.008)
    elbow.add_tube_path([(-0.04, 0.12, -0.02), (-0.06, 0.16, 0.18), (-0.04, 0.10, 0.36), (0.0, 0.02, 0.46)], 0.028, "drag_chain_black", segs=10)
    elbow.add_tube_path([( 0.05, 0.07, 0.02), ( 0.06, 0.11, 0.22), ( 0.04, 0.04, 0.44)], 0.010, "copper", segs=8)
    # 6-Axis Wrist Flange + Machined Brushed-Aluminum Parallel-Jaw Gripper Actuator Block
    elbow.add_cyl(0.0, 0.0, 0.46, 0.054, 0.048, 0.072, "cast_iron", segs=16, rx=math.pi * 0.5, bevel=0.005)
    elbow.add_box(0.0, -0.062, 0.48, 0.155, 0.088, 0.098, "machined_alum", bevel=0.008, segments=2)
    elbow.add_box(0.0, -0.022, 0.48, 0.110, 0.026, 0.084, "cast_iron", bevel=0.004)
    # Center brass servo torque driver spindle between the jaws
    elbow.add_cyl(0.0, -0.125, 0.48, 0.013, 0.013, 0.075, "brass", segs=10, bevel=0.002)
    elbow_obj = elbow.build_object(parent=shoulder_obj, loc_gltf=(0.0, 0.54, 0.0))

    # Animated Pneumatic Parallel-Jaw Gripper Fingers (robot_jaw_l, robot_jaw_r) - slide along local X!
    for jname, jsign in (("robot_jaw_l", -1.0), ("robot_jaw_r", 1.0)):
        jb = IndustrialMeshBuilder(jname, mats)
        # Machined brushed-aluminum L-jaw body with cutout step & rubber friction pad (matches DSLR ref!)
        jb.add_box(0.0, -0.045, 0.0, 0.026, 0.105, 0.044, "machined_alum", bevel=0.004, segments=2)
        jb.add_box(-jsign * 0.012, -0.095, 0.0, 0.036, 0.032, 0.044, "machined_alum", bevel=0.004)
        jb.add_box(-jsign * 0.026, -0.095, 0.0, 0.012, 0.030, 0.040, "rubber", bevel=0.002)
        jb.build_object(parent=elbow_obj, loc_gltf=(jsign * 0.050, -0.106, 0.48))

    return root


# ---------------------------------------------------------------------------
# 4. mach_wash: Brushed Stainless Wash Tunnel + Copper Manifold & Bourdon Gauges (matches DSLR ref!)
# ---------------------------------------------------------------------------
def build_mach_wash(mats):
    root = make_empty("mach_wash")
    b = IndustrialMeshBuilder("mach_wash_body", mats)

    # Heavy brushed 316 stainless steel wash cabinet on bolted floor feet (ZERO neon cyan slab!)
    for sx in (-0.42, 0.42):
        for sz in (-0.38, 0.38):
            b.add_cyl(sx, 0.025, sz, 0.044, 0.038, 0.05, "cast_iron", segs=10, bevel=0.003)
    b.add_box(0.0, 0.94, 0.0, 0.92, 1.78, 0.88, "stainless", bevel=0.018, segments=2)

    # Recessed stainless inlet (-X) and outlet (+X) conveyor pass-through tunnel shrouds (matches DSLR ref!)
    for sx in (-0.49, 0.49):
        b.add_box(sx, 1.06, 0.0, 0.14, 0.48, 0.54, "stainless", bevel=0.010)
        b.add_box(sx * 1.04, 1.06, 0.0, 0.08, 0.36, 0.44, "cast_iron", bevel=0.004)
        b.add_box(sx * 0.96, 1.06, 0.0, 0.024, 0.34, 0.42, "rubber", bevel=0.003)

    # Flush hinged double stainless maintenance doors on front (+Z) and left (-X) with dark compression latches (matches DSLR ref!)
    b.add_box(-0.22, 1.06, 0.446, 0.38, 1.24, 0.018, "stainless", bevel=0.006)
    b.add_box( 0.22, 1.06, 0.446, 0.38, 1.24, 0.018, "stainless", bevel=0.006)
    for ly in (0.64, 1.48):
        b.add_box(-0.06, ly, 0.460, 0.024, 0.065, 0.018, "cast_iron", bevel=0.003)
        b.add_box( 0.06, ly, 0.460, 0.024, 0.065, 0.018, "cast_iron", bevel=0.003)
    # Recessed black door-panel seam & compression latches on left side wall (-X) visible from conveyor approach!
    b.add_box(-0.464, 1.28, -0.02, 0.012, 1.12, 0.012, "cast_iron", bevel=0.0)
    for ly in (0.82, 1.56):
        b.add_box(-0.468, ly, -0.08, 0.016, 0.062, 0.028, "cast_iron", bevel=0.003)
        b.add_box(-0.468, ly,  0.34, 0.016, 0.062, 0.028, "cast_iron", bevel=0.003)

    # Extensive Copper Manifold Plumbing + Brass Ball Valves + Twin Bourdon Gauges on Front-Right (matches DSLR ref!)
    b.add_tube_path([(0.20, 0.18, 0.47), (0.20, 1.88, 0.47), (0.20, 1.94, 0.20), (0.20, 1.84, 0.05)], 0.018, "copper", segs=10)
    b.add_tube_path([(0.32, 0.18, 0.47), (0.32, 1.84, 0.47), (0.32, 1.90, 0.22), (0.32, 1.82, 0.08)], 0.016, "copper", segs=10)
    b.add_tube_path([(0.10, 1.24, 0.47), (0.38, 1.24, 0.47)], 0.015, "copper", segs=10)
    b.add_tube_path([(0.10, 0.72, 0.47), (0.38, 0.72, 0.47)], 0.015, "copper", segs=10)
    # Brass pipe unions & shutoff valve blocks
    for vx, vy in ((0.20, 1.24), (0.32, 1.24), (0.20, 0.72), (0.32, 0.72), (0.20, 1.54), (0.32, 1.54)):
        b.add_cyl(vx, vy, 0.47, 0.028, 0.028, 0.048, "brass", segs=10, bevel=0.003)
    # Twin Circular Bourdon Pressure Gauges mounted prominently on front-right manifold!
    for gx in (0.16, 0.30):
        b.add_cyl(gx, 1.56, 0.475, 0.048, 0.048, 0.030, "stainless", segs=16, rx=math.pi * 0.5)
        b.add_box(gx, 1.56, 0.492, 0.084, 0.084, 0.006, "gauge_analog", bevel=0.0, uv_mode="panel_z")
    # Blue pneumatic FRL filter-regulator solenoid block mounted below copper manifold
    b.add_box(0.24, 0.96, 0.475, 0.16, 0.14, 0.065, "nozzle_blue", bevel=0.006)
    b.add_cyl(0.20, 0.84, 0.475, 0.024, 0.020, 0.10, "cast_iron", segs=12)
    b.add_cyl(0.28, 0.84, 0.475, 0.024, 0.020, 0.10, "cast_iron", segs=12)

    # Overhead Brushed Stainless Steam Extraction Duct Stack
    b.add_cyl(-0.18, 1.88, -0.14, 0.16, 0.16, 0.06, "cast_iron", segs=16, bevel=0.005)
    b.add_cyl(-0.18, 2.22, -0.14, 0.13, 0.13, 0.62, "stainless", segs=16, bevel=0.006)

    add_stack_light_tower(b, root, mats, "wash_beacon", 0.0, 1.84, 0.34)
    b.build_object(parent=root)
    return root


# ---------------------------------------------------------------------------
# 5. mach_leak: Helium Mass-Spec Leak Tester + Twin Corrugated Drag Chains (matches DSLR ref!)
# ---------------------------------------------------------------------------
def build_mach_leak(mats):
    root = make_empty("mach_leak")
    b = IndustrialMeshBuilder("mach_leak_body", mats)

    # Heavy brushed-stainless & galvanized structural frame base (matches DSLR right-side station!)
    for sx in (-0.42, 0.42):
        for sz in (-0.38, 0.38):
            b.add_box(sx, 0.42, sz, 0.068, 0.84, 0.068, "galv_steel", bevel=0.006)
    b.add_box(0.0, 0.44, -0.04, 0.86, 0.78, 0.78, "sheet_charcoal", bevel=0.018, segments=2)
    b.add_box(0.0, 0.86, 0.0, 0.94, 0.065, 0.86, "stainless", bevel=0.008)

    # Twin Vertical Brushed-Aluminum Pneumatic Clamping Cylinders + 4 Chrome Guide Tie-Rods
    for sx in (-0.30, 0.30):
        for sz in (-0.24, 0.24):
            b.add_cyl(sx, 1.32, sz, 0.026, 0.026, 0.92, "chrome", segs=14, bevel=0.003)
        b.add_cyl(sx, 1.62, 0.0, 0.052, 0.052, 0.34, "machined_alum", segs=16, bevel=0.005)
    b.add_box(0.0, 1.80, 0.0, 0.78, 0.12, 0.62, "stainless", bevel=0.014, segments=2)
    b.add_cyl(0.0, 1.96, 0.0, 0.088, 0.088, 0.22, "cast_iron", segs=16, bevel=0.008)

    # Twin Black Corrugated Energy Drag Chains curving smoothly over linear guide rails (exact DSLR ref detail!)
    b.add_tube_path([(-0.34, 1.06, 0.32), (0.04, 1.06, 0.32), (0.24, 1.18, 0.32), (0.22, 1.34, 0.32), (-0.06, 1.38, 0.32), (-0.28, 1.38, 0.32)], 0.032, "drag_chain_black", segs=8)
    b.add_tube_path([(-0.24, 1.46, 0.26), (0.08, 1.46, 0.26), (0.28, 1.56, 0.26), (0.26, 1.68, 0.26), (0.02, 1.72, 0.26)], 0.026, "drag_chain_black", segs=8)
    # Brushed stainless linear guide rails supporting the drag chains
    b.add_box(0.0, 1.02, 0.32, 0.84, 0.045, 0.055, "stainless", bevel=0.004)
    b.add_box(0.0, 1.40, 0.26, 0.78, 0.040, 0.048, "stainless", bevel=0.004)

    # Recessed Stainless & Polycarbonate Pneumatic Test Chamber
    b.add_box(0.0, 1.24, -0.22, 0.60, 0.72, 0.08, "stainless", bevel=0.010)
    b.add_box(0.0, 1.24, 0.04, 0.54, 0.64, 0.44, "glass_tinted", bevel=0.005, segments=1)

    # Copper Manifold Plumbing + Pressurized Helium Cylinder + Blue Pneumatic Solenoid Block
    b.add_cyl(-0.36, 1.16, -0.34, 0.082, 0.082, 0.68, "rack_blue", segs=16, bevel=0.012)
    b.add_cyl(-0.36, 1.54, -0.34, 0.034, 0.022, 0.085, "brass", segs=12, bevel=0.004)
    b.add_tube_path([(-0.36, 1.58, -0.34), (-0.30, 1.68, -0.24), (-0.14, 1.64, -0.16), (-0.08, 1.48, -0.12)], 0.016, "copper", segs=10)
    b.add_tube_path([( 0.32, 0.90, -0.32), ( 0.32, 1.48, -0.32), ( 0.18, 1.56, -0.18)], 0.016, "copper", segs=10)
    b.add_box(-0.34, 1.10, 0.34, 0.12, 0.11, 0.06, "nozzle_blue", bevel=0.005)

    # Front Instrument Bridge Panel: Digital Helium Mass-Spec Screen + Twin Circular Bourdon Gauges
    b.add_box(0.0, 1.82, 0.34, 0.64, 0.24, 0.07, "sheet_charcoal", bevel=0.012, rx=-0.16)
    b.add_box(0.0, 1.82, 0.378, 0.32, 0.19, 0.010, "hmi_leak", bevel=0.0, rx=-0.16, uv_mode="panel_z")
    for gx in (-0.23, 0.23):
        b.add_cyl(gx, 1.82, 0.378, 0.054, 0.054, 0.026, "stainless", segs=14, rx=math.pi * 0.5 - 0.16)
        b.add_box(gx, 1.82, 0.393, 0.088, 0.088, 0.006, "gauge_analog", bevel=0.0, rx=-0.16, uv_mode="panel_z")

    # Quarantine Red Reject Scrap Bin on front apron
    b.add_box(0.0, 0.24, 0.58, 0.42, 0.46, 0.32, "scrap_red", bevel=0.014, segments=2)
    b.add_box(0.0, 0.49, 0.58, 0.44, 0.055, 0.34, "hazard", bevel=0.006, uv_scale=2.2)

    add_stack_light_tower(b, root, mats, "leak_beacon", 0.30, 1.88, -0.28)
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
# 9. agv_tug: Industrial Autonomous Mobile Robot / AGV Pallet-Tug (matches DSLR ref!)
# ---------------------------------------------------------------------------
def build_agv_tug(mats):
    root = make_empty("agv_tug")
    b = IndustrialMeshBuilder("agv_chassis_body", mats)

    # Low-profile Safety-Yellow & Matte-Charcoal Heavy Industrial AGV (local +X is forward, matches DSLR ref!)
    b.add_box(0.0, 0.140, 0.0, 1.18, 0.12, 0.78, "sheet_charcoal", bevel=0.022, segments=2)
    b.add_tapered_prism(0.0, 0.260, 0.0, 1.18, 0.78, 1.08, 0.72, 0.14, "safety_yellow", bevel=0.024, segments=3)
    # Recessed side control panel + E-stop mushroom + status LCD (NO glowing neon cyan side strips!)
    for sz in (-0.394, 0.394):
        b.add_box(0.0, 0.255, sz, 0.42, 0.088, 0.018, "sheet_charcoal", bevel=0.005)
        b.add_box(0.0, 0.210, sz, 0.90, 0.036, 0.020, "cast_iron", bevel=0.004)
        b.add_cyl(0.14, 0.258, sz + (0.016 if sz > 0 else -0.016), 0.018, 0.020, 0.020, "led_red", segs=12, rx=math.pi * 0.5)

    # Heavy Black Vulcanized Rubber Bumpers & Corner LiDAR Scanner Coves on Front (+X) & Rear (-X)
    b.add_box( 0.595, 0.135, 0.0, 0.055, 0.105, 0.74, "rubber", bevel=0.010)
    b.add_box(-0.595, 0.135, 0.0, 0.055, 0.105, 0.74, "rubber", bevel=0.010)
    b.add_box( 0.535, 0.245, 0.0, 0.11, 0.095, 0.26, "cast_iron", bevel=0.010)
    b.add_box(-0.535, 0.245, 0.0, 0.11, 0.095, 0.26, "cast_iron", bevel=0.010)
    # Restrained industrial amber marker lights & red rear brake LEDs
    b.add_box( 0.595, 0.248, -0.24, 0.020, 0.026, 0.12, "led_amber", bevel=0.003)
    b.add_box( 0.595, 0.248,  0.24, 0.020, 0.026, 0.12, "led_amber", bevel=0.003)
    b.add_box(-0.595, 0.248, -0.24, 0.020, 0.026, 0.12, "led_red", bevel=0.003)
    b.add_box(-0.595, 0.248,  0.24, 0.020, 0.026, 0.12, "led_red", bevel=0.003)

    # Lower Scissor Lift Frame Base inside chassis recess
    for sz in (-0.26, 0.26):
        b.add_box(0.0, 0.345, sz, 0.62, 0.028, 0.024, "cast_iron", bevel=0.004, rz=0.18)
        b.add_box(0.0, 0.345, sz, 0.62, 0.028, 0.024, "galv_steel", bevel=0.004, rz=-0.18)

    # Rear Safety Mast, E-Stop Button & Amber Beacon Dome
    b.add_box(-0.50, 0.58, 0.0, 0.064, 0.56, 0.068, "sheet_charcoal", bevel=0.009)
    b.add_cyl(-0.50, 0.88, 0.0, 0.052, 0.048, 0.10, "led_amber", segs=16, bevel=0.006)
    b.add_cyl(-0.50, 0.945, 0.0, 0.056, 0.050, 0.022, "cast_iron", segs=16, bevel=0.003)
    b.add_cyl(-0.54, 0.62, 0.0, 0.020, 0.024, 0.028, "led_red", segs=12, rz=math.pi * 0.5)
    b.build_object(parent=root)

    # Animated Children 1..4: 4 Heavy Vulcanized Rubber Drive Wheels with Chamfered Steel Rims (radius = 0.095m!)
    wheel_specs = [
        ("agv_wheel_fl", ( 0.36, 0.095, -0.35)),
        ("agv_wheel_fr", ( 0.36, 0.095,  0.35)),
        ("agv_wheel_rl", (-0.36, 0.095, -0.35)),
        ("agv_wheel_rr", (-0.36, 0.095,  0.35)),
    ]
    for wname, wpos in wheel_specs:
        wb = IndustrialMeshBuilder(wname, mats)
        wb.add_cyl(0.0, 0.0, 0.0, 0.095, 0.095, 0.078, "rubber", segs=20, rx=math.pi * 0.5, bevel=0.012)
        wb.add_cyl(0.0, 0.0, 0.0, 0.056, 0.056, 0.084, "stainless", segs=14, rx=math.pi * 0.5, bevel=0.005)
        wb.add_cyl(0.0, 0.0, 0.0, 0.024, 0.024, 0.090, "cast_iron", segs=10, rx=math.pi * 0.5, bevel=0.003)
        for sp_i in range(4):
            ang = sp_i * math.pi * 0.5
            wb.add_box(math.cos(ang) * 0.036, math.sin(ang) * 0.036, 0.0, 0.014, 0.014, 0.088, "safety_yellow", bevel=0.002)
        wb.build_object(parent=root, loc_gltf=wpos)

    # Animated Children 5..6: Front & Rear Spinning LiDAR Scanner Domes
    for lname, lx in (("agv_lidar_f", 0.565), ("agv_lidar_r", -0.565)):
        lb = IndustrialMeshBuilder(lname, mats)
        lb.add_cyl(0.0, 0.0, 0.0, 0.054, 0.052, 0.068, "glass_lidar", segs=16, bevel=0.005)
        lb.add_cyl(0.0, 0.0, 0.0, 0.030, 0.030, 0.042, "cast_iron", segs=12, bevel=0.003)
        lb.build_object(parent=root, loc_gltf=(lx, 0.245, 0.0))

    # Animated Child 7: Spinning Beacon Reflector Bar
    bs = IndustrialMeshBuilder("agv_beacon_spin", mats)
    bs.add_box(0.0, 0.0, 0.0, 0.070, 0.064, 0.018, "led_worklight", bevel=0.003)
    bs.build_object(parent=root, loc_gltf=(-0.50, 0.88, 0.0))

    # Animated Child 8: Hydraulic Scissor Lift Deck (rises/lowers smoothly during feeder/dock transfer!)
    ld = IndustrialMeshBuilder("agv_lift_deck", mats)
    ld.add_box(0.02, 0.0, 0.0, 0.94, 0.042, 0.70, "cast_iron", bevel=0.008, segments=2)
    for sz in (-0.26, 0.26):
        ld.add_box(0.02, -0.045, sz, 0.56, 0.026, 0.024, "galv_steel", bevel=0.003, rz=0.16)
        ld.add_box(0.02, -0.045, sz, 0.56, 0.026, 0.024, "cast_iron", bevel=0.003, rz=-0.16)
    lift_obj = ld.build_object(parent=root, loc_gltf=(0.0, 0.388, 0.0))

    # Swappable Cargo A (parented to agv_lift_deck): Slatted Wooden Euro-Pallet + Strapped Kraft Cartons
    pal = IndustrialMeshBuilder("agv_cargo_pallet", mats)
    for rz in (-0.25, 0.0, 0.25):
        pal.add_box(0.02, 0.014, rz, 0.84, 0.024, 0.09, "wood_pallet", bevel=0.003)
        for bx in (-0.34, 0.02, 0.38):
            pal.add_box(bx, 0.052, rz, 0.095, 0.052, 0.09, "wood_pallet", bevel=0.004)
    for si in range(5):
        sz = -0.26 + si * 0.13
        pal.add_box(0.02, 0.090, sz, 0.84, 0.022, 0.095, "wood_pallet", bevel=0.003)
    for cy in range(2):
        for cx in (-0.17, 0.21):
            for cz in (-0.145, 0.145):
                pal.add_box(cx, 0.22 + cy * 0.245, cz, 0.35, 0.235, 0.275, "carton", bevel=0.006, segments=1, uv_mode="carton")
    pal.build_object(parent=lift_obj, loc_gltf=(0.0, 0.021, 0.0))

    # Swappable Cargo B (parented to agv_lift_deck): Steel Transport Crate with 6061 Aluminum Billets
    bil = IndustrialMeshBuilder("agv_cargo_billet", mats)
    bil.add_box(0.02, 0.03, 0.0, 0.84, 0.05, 0.62, "sheet_charcoal", bevel=0.008)
    for sx in (-0.37, 0.41):
        for sz in (-0.28, 0.28):
            bil.add_box(sx, 0.20, sz, 0.045, 0.34, 0.045, "safety_yellow", bevel=0.006)
    for sz in (-0.28, 0.28):
        bil.add_box(0.02, 0.35, sz, 0.84, 0.04, 0.04, "sheet_charcoal", bevel=0.005)
    for ry in range(3):
        for rz in (-0.15, 0.0, 0.15):
            bil.add_box(0.02, 0.105 + ry * 0.095, rz, 0.70, 0.075, 0.125, "machined_alum", bevel=0.006)
    bil.build_object(parent=lift_obj, loc_gltf=(0.0, 0.021, 0.0))

    return root


# ---------------------------------------------------------------------------
# 10. mach_conveyor & conv_roller: DSLR-Accurate Galvanized Steel Roller Conveyor Kit
# ---------------------------------------------------------------------------
def build_mach_conveyor(mats):
    """1.0m pitch galvanized steel C-channel roller conveyor frame with bolted H-legs & leveling pads."""
    root = make_empty("mach_conveyor")
    b = IndustrialMeshBuilder("mach_conveyor_frame", mats)

    # Heavy galvanized C-channel side rails (z = -0.425 and z = +0.425, zero neon cyan!)
    for sz in (-0.425, 0.425):
        # Vertical web + top & bottom C-channel flanges
        b.add_box(0.0, 0.855, sz, 1.00, 0.102, 0.024, "galv_steel", bevel=0.003, segments=1)
        b.add_box(0.0, 0.908, sz + (0.012 if sz > 0 else -0.012), 1.00, 0.016, 0.054, "galv_steel", bevel=0.002, segments=1)
        b.add_box(0.0, 0.802, sz + (0.012 if sz > 0 else -0.012), 1.00, 0.016, 0.054, "galv_steel", bevel=0.002, segments=1)
        # Side mounting gusset bracket plates at leg junctions
        for gx in (-0.38, 0.38):
            b.add_box(gx, 0.775, sz + (0.018 if sz > 0 else -0.018), 0.14, 0.095, 0.014, "galv_steel", bevel=0.002, segments=1)
        # Dark hex bolt heads along top flange (6 bolts per side matching DSLR ref!)
        for bi in range(6):
            bx = -0.415 + bi * (1.0 / 6.0)
            b.add_cyl(bx, 0.920, sz + (0.016 if sz > 0 else -0.016), 0.009, 0.009, 0.010, "cast_iron", segs=6, bevel=0.0)

    # Cross-frame tie channels under rollers
    for cx in (-0.38, 0.38):
        b.add_box(cx, 0.785, 0.0, 0.048, 0.044, 0.82, "galv_steel", bevel=0.003, segments=1)

    # Bolted H-frame galvanized steel legs with cross-brace & threaded floor leveling pads at y = 0.0!
    for lx in (-0.38, 0.38):
        for lz in (-0.405, 0.405):
            b.add_box(lx, 0.435, lz, 0.050, 0.71, 0.050, "galv_steel", bevel=0.004, segments=1)
            # Threaded steel leveling spindle + bolted circular floor foot pad
            b.add_cyl(lx, 0.055, lz, 0.012, 0.012, 0.08, "chrome", segs=8, bevel=0.0)
            b.add_cyl(lx, 0.012, lz, 0.048, 0.046, 0.024, "galv_steel", segs=12, bevel=0.002)
        # Horizontal H-frame lower crossbar + diagonal corner gussets
        b.add_box(lx, 0.24, 0.0, 0.036, 0.042, 0.80, "galv_steel", bevel=0.003, segments=1)

    b.build_object(parent=root)
    return root


def build_conv_roller(mats):
    """Single brushed-steel cylindrical roller (r = 0.032m, axis along Z) for instanced spinning at omega = v / r."""
    root = make_empty("conv_roller")
    b = IndustrialMeshBuilder("conv_roller_cyl", mats)
    # Brushed machined steel roller barrel (length 0.79m spanning between C-channels)
    b.add_cyl(0.0, 0.0, 0.0, 0.032, 0.032, 0.79, "machined_alum", segs=16, rx=math.pi * 0.5, bevel=0.004)
    # Dark bearing end collars & steel axle stub pins
    for ez in (-0.402, 0.402):
        b.add_cyl(0.0, 0.0, ez, 0.022, 0.022, 0.018, "cast_iron", segs=12, rx=math.pi * 0.5, bevel=0.002)
    # Subtle longitudinal machined witness keyway seam so live spinning is unmistakably visible close-up!
    b.add_box(0.030, 0.0, 0.0, 0.004, 0.007, 0.76, "stainless", bevel=0.0)
    b.build_object(parent=root)
    return root


def build_prop_estop_sensor(mats):
    """Bolted yellow E-stop mushroom box with armored flex conduit + stainless photoelectric part sensor."""
    root = make_empty("prop_estop_sensor")
    b = IndustrialMeshBuilder("prop_estop_sensor_body", mats)

    # Bolted galvanized side mounting bracket + yellow E-stop switch box + red mushroom button (matches DSLR ref!)
    b.add_box(0.0, 0.81, 0.47, 0.13, 0.095, 0.10, "safety_yellow", bevel=0.007, segments=2)
    b.add_box(0.0, 0.76, 0.47, 0.132, 0.022, 0.102, "cast_iron", bevel=0.003)
    b.add_cyl(0.0, 0.875, 0.47, 0.020, 0.022, 0.025, "cast_iron", segs=12)
    b.add_cyl(0.0, 0.896, 0.47, 0.030, 0.032, 0.024, "led_red", segs=14, bevel=0.004)
    # Curved black armored flex conduit looping underneath conveyor rail
    b.add_tube_path([(0.0, 0.75, 0.47), (0.04, 0.67, 0.49), (0.14, 0.64, 0.44), (0.22, 0.72, 0.38)], 0.014, "drag_chain_black", segs=8)

    # Stainless upright photoelectric part sensor bracket + cylindrical sensor barrel + tiny green LED!
    b.add_box(0.24, 0.94, 0.445, 0.028, 0.18, 0.018, "stainless", bevel=0.002)
    b.add_cyl(0.24, 0.97, 0.415, 0.014, 0.014, 0.072, "stainless", segs=12, rx=math.pi * 0.5, bevel=0.002)
    b.add_cyl(0.24, 0.97, 0.455, 0.011, 0.011, 0.014, "led_green", segs=10, rx=math.pi * 0.5)
    # Matching retro-reflector bracket on opposite side rail
    b.add_box(0.24, 0.94, -0.445, 0.028, 0.17, 0.018, "stainless", bevel=0.002)
    b.add_box(0.24, 0.97, -0.425, 0.032, 0.044, 0.012, "chrome", bevel=0.002)

    b.build_object(parent=root)
    return root


# ---------------------------------------------------------------------------
# 11. Hyper-Detailed Shipping Bay & Shop-Floor Environment Props (match ref_factory_docks_and_props_v2!)
# ---------------------------------------------------------------------------
def build_prop_dock_leveler(mats):
    """Recessed metallic diamond-plate steel dock leveler pit + steel curb frame + hinged lip + rubber dock bumpers."""
    root = make_empty("prop_dock_leveler")
    b = IndustrialMeshBuilder("prop_dock_leveler_body", mats)

    # Outer beveled galvanized/brushed-steel pit curb frame catching overhead high-bay specular highlights!
    b.add_box(0.0, 0.008, 0.0, 2.44, 0.016, 2.58, "galv_steel", bevel=0.005, segments=1)
    b.add_box(0.0, 0.014, 0.0, 2.34, 0.010, 2.46, "cast_iron", bevel=0.002, segments=1)
    # Recessed treaded diamond-plate hydraulic leveler deck + hinged lip bar catching bright specular reflections!
    b.add_box(0.0, 0.020, 0.0, 2.24, 0.014, 2.36, "diamond_plate", bevel=0.003, segments=1, uv_scale=2.4)
    b.add_box(1.06, 0.024, 0.0, 0.24, 0.014, 2.32, "diamond_plate", bevel=0.003, segments=1, uv_scale=2.4)
    b.add_box(0.93, 0.026, 0.0, 0.036, 0.014, 2.32, "stainless", bevel=0.002, segments=1)
    # Flanking heavy laminated black rubber dock bumpers with yellow top warning caps against East wall!
    for sz in (-1.56, 1.56):
        b.add_box(1.42, 0.56, sz, 0.22, 1.06, 0.26, "rubber", bevel=0.012, segments=2)
        b.add_box(1.42, 1.11, sz, 0.23, 0.075, 0.27, "safety_yellow", bevel=0.006)
        b.add_box(1.50, 0.56, sz, 0.06, 1.14, 0.30, "cast_iron", bevel=0.004)

    b.build_object(parent=root)
    return root


def build_prop_dock_door(mats):
    """Weathered ribbed galvanized sectional overhead roll-up dock door with tracks & vision lites."""
    root = make_empty("prop_dock_door")
    b = IndustrialMeshBuilder("prop_dock_door_body", mats)

    # Sectional ribbed galvanized overhead door leaf (facing local -X into the factory!)
    b.add_box(0.0, 1.825, 0.0, 0.075, 3.65, 3.24, "dock_door_galv", bevel=0.006, segments=1, uv_mode="panel_x")
    # Heavy vertical galvanized steel roller tracks + horizontal top drum hood
    for sz in (-1.68, 1.68):
        b.add_box(-0.08, 1.92, sz, 0.14, 3.84, 0.11, "galv_steel", bevel=0.006)
        # Overhead curved track rail returning back into warehouse ceiling
        b.add_box(-0.82, 3.86, sz, 1.54, 0.09, 0.08, "galv_steel", bevel=0.004)
    # Upper galvanized spring shaft & steel header lintel
    b.add_cyl(-0.14, 3.82, 0.0, 0.036, 0.036, 3.50, "cast_iron", segs=10, rx=math.pi * 0.5)
    b.add_box(-0.10, 3.74, 0.0, 0.18, 0.14, 3.48, "cast_iron", bevel=0.008)
    # Bottom black rubber weather-seal astragal strip
    b.add_box(-0.02, 0.035, 0.0, 0.09, 0.07, 3.26, "rubber", bevel=0.004)

    b.build_object(parent=root)
    return root


def build_prop_bollard(mats):
    """Scuffed safety-yellow steel pipe bollard with domed cap & bolted square baseplate."""
    root = make_empty("prop_bollard")
    b = IndustrialMeshBuilder("prop_bollard_body", mats)
    b.add_box(0.0, 0.016, 0.0, 0.30, 0.032, 0.30, "cast_iron", bevel=0.005)
    for bx in (-0.11, 0.11):
        for bz in (-0.11, 0.11):
            b.add_cyl(bx, 0.036, bz, 0.012, 0.012, 0.016, "chrome", segs=6)
    b.add_cyl(0.0, 0.54, 0.0, 0.088, 0.088, 1.02, "safety_yellow", segs=18, bevel=0.010)
    b.add_cyl(0.0, 1.07, 0.0, 0.088, 0.062, 0.055, "safety_yellow", segs=18, bevel=0.010)
    b.build_object(parent=root)
    return root


def build_prop_tool_cabinet(mats):
    """Scuffed red steel rolling mechanic tool cabinet + companion steel utility cart (matches DSLR ref!)."""
    root = make_empty("prop_tool_cabinet")
    b = IndustrialMeshBuilder("prop_tool_cabinet_body", mats)

    # 4 heavy swivel caster wheels under red rolling tool cabinet
    for cx in (-0.38, 0.38):
        for cz in (-0.20, 0.20):
            b.add_cyl(cx, 0.055, cz, 0.055, 0.055, 0.042, "rubber", segs=14, rx=math.pi * 0.5, bevel=0.006)
            b.add_box(cx, 0.095, cz, 0.06, 0.045, 0.06, "galv_steel", bevel=0.004)
    # Main crimson-red powder-coated lower rolling chest
    b.add_box(0.0, 0.54, 0.0, 0.90, 0.84, 0.50, "tool_red", bevel=0.012, segments=2)
    # Top flip-lid upper tool chest
    b.add_box(0.0, 1.14, -0.02, 0.86, 0.36, 0.44, "tool_red", bevel=0.010, segments=2)
    # 6 recessed brushed-aluminum drawer handles across front (+Z)
    for dy in (0.22, 0.36, 0.50, 0.64, 0.78, 0.88):
        b.add_box(0.0, dy, 0.256, 0.78, 0.022, 0.018, "chrome", bevel=0.003)
    for dy in (1.04, 1.14, 1.24):
        b.add_box(0.0, dy, 0.206, 0.74, 0.018, 0.015, "chrome", bevel=0.002)
    # Side tubular chrome push handle
    b.add_tube_path([(0.45, 0.84, -0.18), (0.53, 0.84, -0.18), (0.53, 0.84, 0.18), (0.45, 0.84, 0.18)], 0.014, "chrome", segs=8)

    # Companion dark-steel 2-tier rolling shop utility cart parked beside tool cabinet
    ux = 1.02
    for cx in (-0.30, 0.30):
        for cz in (-0.18, 0.18):
            b.add_cyl(ux + cx, 0.045, cz, 0.045, 0.045, 0.036, "rubber", segs=12, rx=math.pi * 0.5)
            b.add_box(ux + cx, 0.44, cz, 0.032, 0.72, 0.032, "cast_iron", bevel=0.003)
    b.add_box(ux, 0.18, 0.0, 0.70, 0.055, 0.44, "sheet_charcoal", bevel=0.005)
    b.add_box(ux, 0.78, 0.0, 0.70, 0.065, 0.44, "sheet_charcoal", bevel=0.006)
    # Machined aluminum manifold & tools resting on top tray of utility cart
    b.add_box(ux - 0.12, 0.855, 0.02, 0.20, 0.085, 0.14, "machined_alum", bevel=0.005)
    b.add_box(ux + 0.15, 0.84, -0.05, 0.18, 0.05, 0.10, "tool_red", bevel=0.004)

    b.build_object(parent=root)
    return root


def build_prop_mesh_cage(mats):
    """Stackable galvanized wire-mesh industrial parts cage holding machined 6061 aluminum housings."""
    root = make_empty("prop_mesh_cage")
    b = IndustrialMeshBuilder("prop_mesh_cage_body", mats)

    def add_single_cage(y_base):
        w, h, d = 1.08, 0.82, 0.84
        # Corner stacking feet + tubular steel posts
        for sx in (-w * 0.5, w * 0.5):
            for sz in (-d * 0.5, d * 0.5):
                b.add_box(sx, y_base + 0.05, sz, 0.075, 0.10, 0.075, "galv_steel", bevel=0.004, segments=1)
                b.add_box(sx, y_base + 0.08 + h * 0.5, sz, 0.042, h, 0.042, "galv_steel", bevel=0.003, segments=1)
        # Floor deck plate + top/bottom perimeter angle-iron frame
        b.add_box(0.0, y_base + 0.11, 0.0, w, 0.036, d, "galv_steel", bevel=0.003, segments=1)
        for fy in (y_base + 0.12, y_base + 0.10 + h):
            for sz in (-d * 0.5, d * 0.5):
                b.add_box(0.0, fy, sz, w, 0.034, 0.034, "galv_steel", bevel=0.002, segments=1)
            for sx in (-w * 0.5, w * 0.5):
                b.add_box(sx, fy, 0.0, 0.034, 0.034, d, "galv_steel", bevel=0.002, segments=1)
        # Welded galvanized wire-mesh bars on front/back and left/right walls (crisp, low poly!)
        for wy in (0.28, 0.44, 0.60, 0.76):
            for sz in (-d * 0.5, d * 0.5):
                b.add_box(0.0, y_base + wy, sz, w - 0.04, 0.009, 0.009, "galv_steel", bevel=0.0)
            for sx in (-w * 0.5, w * 0.5):
                b.add_box(sx, y_base + wy, 0.0, 0.009, 0.009, d - 0.04, "galv_steel", bevel=0.0)
        for wx in (-0.36, -0.18, 0.0, 0.18, 0.36):
            for sz in (-d * 0.5, d * 0.5):
                b.add_box(wx, y_base + 0.50, sz, 0.009, h - 0.04, 0.009, "galv_steel", bevel=0.0)
        for wz in (-0.24, 0.0, 0.24):
            for sx in (-w * 0.5, w * 0.5):
                b.add_box(sx, y_base + 0.50, wz, 0.009, h - 0.04, 0.009, "galv_steel", bevel=0.0)
        # Pile of gleaming CNC-machined 6061 aluminum manifolds resting inside the wire cage!
        parts_coords = [
            (-0.24, 0.20, -0.14, 0.12, 0.25),
            ( 0.06, 0.20, -0.12, -0.08, -0.18),
            ( 0.26, 0.21,  0.10, 0.18, 0.42),
            (-0.18, 0.21,  0.16, -0.14, 0.15),
            ( 0.02, 0.32,  0.04, 0.24, -0.35),
            (-0.20, 0.34, -0.02, -0.22, 0.52),
            ( 0.18, 0.33, -0.08, 0.15, 0.22),
        ]
        for px, py, pz, rx, ry in parts_coords:
            b.add_box(px, y_base + py, pz, 0.24, 0.10, 0.16, "machined_alum", bevel=0.006, segments=1, rx=rx, ry=ry)
            b.add_cyl(px, y_base + py + 0.055, pz, 0.042, 0.042, 0.05, "stainless", segs=10, rx=rx, ry=ry)

    # Two stacked wire-mesh cages (exact match to ref_factory_docks_and_props_v2!)
    add_single_cage(0.0)
    add_single_cage(0.92)
    b.build_object(parent=root)
    return root


def build_prop_pallet_stack(mats):
    """Stacked slatted wooden Euro-pallets topped with strapped Meridian Auto kraft shipping cartons."""
    root = make_empty("prop_pallet_stack")
    b = IndustrialMeshBuilder("prop_pallet_stack_body", mats)

    def add_euro_pallet(y_base):
        for rz in (-0.36, 0.0, 0.36):
            b.add_box(0.0, y_base + 0.015, rz, 1.16, 0.026, 0.11, "wood_pallet", bevel=0.003, segments=1)
            for bx in (-0.48, 0.0, 0.48):
                b.add_box(bx, y_base + 0.062, rz, 0.11, 0.068, 0.11, "wood_pallet", bevel=0.003, segments=1)
        for si in range(6):
            sz = -0.38 + si * 0.152
            b.add_box(0.0, y_base + 0.108, sz, 1.16, 0.024, 0.11, "wood_pallet", bevel=0.003, segments=1)

    # 4 stacked slatted wooden Euro-pallets + top layer of strapped kraft shipping cartons (matches DSLR ref!)
    for idx in range(4):
        add_euro_pallet(idx * 0.124)
    y_cart = 4 * 0.124 + 0.15
    for cx in (-0.34, 0.0, 0.34):
        for cz in (-0.22, 0.22):
            b.add_box(cx, y_cart, cz, 0.32, 0.29, 0.40, "carton", bevel=0.006, segments=1, uv_mode="carton")
    b.add_box(-0.14, y_cart + 0.295, 0.02, 0.42, 0.28, 0.38, "carton", bevel=0.006, segments=1, ry=0.06, uv_mode="carton")

    b.build_object(parent=root)
    return root


def build_prop_pallet_jack(mats):
    """Parked safety-yellow manual hydraulic pallet jack with twin forks, rollers & upright handle."""
    root = make_empty("prop_pallet_jack")
    b = IndustrialMeshBuilder("prop_pallet_jack_body", mats)

    # Twin tapered safety-yellow steel forks + dark polyurethane tandem load rollers
    for fz in (-0.21, 0.21):
        b.add_box(0.28, 0.075, fz, 1.06, 0.052, 0.155, "safety_yellow", bevel=0.006, segments=1)
        b.add_cyl(0.68, 0.042, fz, 0.040, 0.040, 0.085, "rubber", segs=12, rx=math.pi * 0.5)
    # Hydraulic pump housing, yoke & twin rear steer wheels
    b.add_box(-0.34, 0.20, 0.0, 0.24, 0.28, 0.56, "safety_yellow", bevel=0.012, segments=2)
    b.add_cyl(-0.38, 0.28, 0.0, 0.065, 0.062, 0.30, "cast_iron", segs=14, bevel=0.005)
    for wz in (-0.11, 0.11):
        b.add_cyl(-0.42, 0.085, wz, 0.082, 0.082, 0.052, "rubber", segs=14, rx=math.pi * 0.5, bevel=0.006)
    # Upright black ergonomic tubular drawbar & loop steer handle
    b.add_cyl(-0.44, 0.72, 0.0, 0.022, 0.020, 0.78, "cast_iron", segs=10, rz=0.10)
    b.add_tube_path([(-0.48, 1.08, -0.14), (-0.50, 1.18, -0.12), (-0.50, 1.22, 0.0), (-0.50, 1.18, 0.12), (-0.48, 1.08, 0.14)], 0.018, "rubber", segs=8)

    b.build_object(parent=root)
    return root


def build_prop_hvac_unit(mats):
    """Overhead galvanized industrial ceiling HVAC / air-handler unit anchored solidly into roof trusses."""
    root = make_empty("prop_hvac_unit")
    b = IndustrialMeshBuilder("prop_hvac_unit_body", mats)

    # Galvanized sheet-metal air-handler cabinet with bolted perimeter flange seams & corner brackets
    b.add_box(0.0, 0.0, 0.0, 1.42, 0.68, 1.16, "galv_steel", bevel=0.012, segments=1, uv_scale=1.6)
    for fy in (-0.34, 0.34):
        b.add_box(0.0, fy, 0.0, 1.48, 0.036, 1.22, "cast_iron", bevel=0.004, segments=1)
    # Front (+Z) & bottom louvered dark-steel intake/exhaust supply grilles
    b.add_box(0.0, -0.02, 0.59, 1.18, 0.44, 0.04, "cast_iron", bevel=0.004, segments=1)
    for ly in (-0.16, -0.07, 0.02, 0.11):
        b.add_box(0.0, ly, 0.61, 1.14, 0.022, 0.028, "galv_steel", bevel=0.002, rx=0.35)
    b.add_box(0.0, -0.355, 0.0, 1.06, 0.03, 0.82, "cast_iron", bevel=0.003, segments=1)
    for lx in (-0.36, -0.18, 0.0, 0.18, 0.36):
        b.add_box(lx, -0.37, 0.0, 0.028, 0.022, 0.78, "galv_steel", bevel=0.002)
    # Tall galvanized vertical steel riser duct + 4 heavy threaded hanger rods anchored directly into ceiling trusses!
    b.add_box(0.0, 0.96, -0.06, 0.76, 1.32, 0.68, "galv_steel", bevel=0.008, segments=1, uv_scale=1.5)
    b.add_box(0.0, 0.38, -0.06, 0.84, 0.048, 0.76, "cast_iron", bevel=0.004, segments=1)
    b.add_box(0.0, 1.02, -0.06, 0.82, 0.040, 0.74, "cast_iron", bevel=0.004, segments=1)
    for rx in (-0.66, 0.66):
        for rz in (-0.52, 0.52):
            b.add_cyl(rx, 0.98, rz, 0.015, 0.015, 1.38, "stainless", segs=8)
            b.add_box(rx, 0.35, rz, 0.065, 0.028, 0.065, "cast_iron", bevel=0.003)

    b.build_object(parent=root)
    return root


def build_prop_safety_fence(mats):
    """Modular yellow steel-post industrial wire-mesh perimeter safety fence panel (1.8m wide x 1.85m high)."""
    root = make_empty("prop_safety_fence")
    b = IndustrialMeshBuilder("prop_safety_fence_body", mats)

    for sx in (-0.88, 0.88):
        b.add_box(sx, 0.92, 0.0, 0.062, 1.84, 0.062, "safety_yellow", bevel=0.007, segments=1)
        b.add_box(sx, 0.016, 0.0, 0.16, 0.032, 0.16, "cast_iron", bevel=0.004, segments=1)
    for fy in (0.14, 0.96, 1.78):
        b.add_box(0.0, fy, 0.0, 1.74, 0.042, 0.038, "safety_yellow", bevel=0.005, segments=1)
    # Welded dark steel wire-mesh grid bars
    for wx in (-0.66, -0.44, -0.22, 0.0, 0.22, 0.44, 0.66):
        b.add_box(wx, 0.96, 0.0, 0.010, 1.62, 0.010, "cast_iron", bevel=0.0)
    for wy in (0.34, 0.54, 0.74, 1.16, 1.36, 1.56):
        b.add_box(0.0, wy, 0.0, 1.70, 0.010, 0.010, "cast_iron", bevel=0.0)

    b.build_object(parent=root)
    return root


def build_prop_switchgear(mats):
    """Wall-mounted NEMA-12 industrial electrical switchgear cabinet with disconnect handle & conduit drops."""
    root = make_empty("prop_switchgear")
    b = IndustrialMeshBuilder("prop_switchgear_body", mats)

    # Heavy ANSI-61 gray NEMA-12 wall enclosure + hinged door bezel
    b.add_box(0.0, 1.48, 0.0, 0.76, 1.12, 0.28, "switchgear_gray", bevel=0.012, segments=2)
    b.add_box(0.0, 1.48, 0.145, 0.70, 1.04, 0.018, "switchgear_gray", bevel=0.005)
    # Red/yellow rotary safety disconnect switch handle + caution high-voltage decal
    b.add_box(0.24, 1.62, 0.165, 0.08, 0.14, 0.035, "cast_iron", bevel=0.004)
    b.add_box(0.24, 1.66, 0.195, 0.032, 0.12, 0.024, "led_red", bevel=0.003)
    b.add_box(-0.08, 1.66, 0.158, 0.22, 0.22, 0.008, "decal_warning", bevel=0.0, uv_mode="panel_z")
    # Green power-on pilot lamp + twin vertical galvanized EMT steel conduit drops running up to wall tray
    b.add_cyl(-0.18, 1.36, 0.162, 0.016, 0.016, 0.020, "led_green", segs=10, rx=math.pi * 0.5)
    for cx in (-0.22, -0.08, 0.18):
        b.add_cyl(cx, 3.22, -0.02, 0.022, 0.022, 2.40, "galv_steel", segs=10)
    b.add_cyl(0.0, 0.46, -0.02, 0.020, 0.020, 0.92, "galv_steel", segs=10)

    b.build_object(parent=root)
    return root


# ---------------------------------------------------------------------------
# Export GLB with Draco Compression & Budget Gate (<= 3.5 MB)
# ---------------------------------------------------------------------------
def export_glb():
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_image_format="JPEG",
        export_image_quality=84,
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
    if sz_mb > 3.5:
        raise RuntimeError(f"factory_machines.glb exceeded 3.5 MB limit: {sz_mb:.2f} MB")


def main():
    reset_scene()
    mats = build_materials()

    # Core 9 Industrial Machines & AGV Fleet
    build_mach_cnc(mats)
    build_mach_swiss(mats)
    build_mach_robot(mats)
    build_mach_wash(mats)
    build_mach_leak(mats)
    build_mach_feeder(mats)
    build_mach_palletizer(mats)
    build_mach_buffer(mats)
    build_agv_tug(mats)

    # Galvanized Steel Roller Conveyor Kit + E-Stop / Photoelectric Sensor
    build_mach_conveyor(mats)
    build_conv_roller(mats)
    build_prop_estop_sensor(mats)

    # Shipping Bay & Shop-Floor Environment Props
    build_prop_dock_leveler(mats)
    build_prop_dock_door(mats)
    build_prop_bollard(mats)
    build_prop_tool_cabinet(mats)
    build_prop_mesh_cage(mats)
    build_prop_pallet_stack(mats)
    build_prop_pallet_jack(mats)
    build_prop_hvac_unit(mats)
    build_prop_safety_fence(mats)
    build_prop_switchgear(mats)

    export_glb()


if __name__ == "__main__":
    main()
