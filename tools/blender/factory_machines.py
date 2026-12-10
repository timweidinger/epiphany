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
  - prop_switchgear   (Wall-Mounted Real CC0 Poly Haven Electrical Switchgear Cabinet + Conduit Drops)
  - prop_hand_truck   (Real CC0 Poly Haven Warehouse Shipping Hand Truck)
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

POLYHAVEN_DIRS = [
    os.path.join(REPO_ROOT, "assets", "cc0_polyhaven"),
    "/home/tim/projects/epiphany/assets/cc0_polyhaven",
]
_POLYHAVEN_CARTON_TEMPLATES = {}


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
    img = np.ones((s, s, 3), dtype=np.float32) * 0.90
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    cx = cy = s * 0.5
    dx = xx - cx
    dy = yy - cy
    r = np.sqrt(dx * dx + dy * dy)
    # Subtle off-white aged dial vignette + soft inner shadow from deep bezel rim
    vign = np.clip((r / (s * 0.46)) ** 2.2 * 0.16, 0.0, 0.20)
    img[:, :, 0] = np.clip(0.93 - vign, 0.0, 1.0)
    img[:, :, 1] = np.clip(0.92 - vign, 0.0, 1.0)
    img[:, :, 2] = np.clip(0.88 - vign, 0.0, 1.0)
    # Dark steel bezel inner lip
    bezel = (r > s * 0.44) & (r <= s * 0.50)
    img[bezel] = (0.12, 0.14, 0.17)
    # Red overpressure arc on upper right
    ang = np.arctan2(dy, dx)
    red_arc = (r > s * 0.34) & (r < s * 0.40) & (ang > -0.35) & (ang < 0.75)
    img[red_arc] = (0.78, 0.16, 0.12)
    # Fine radial tick marks (major + minor)
    for k in range(21):
        a = -2.35 + k * (4.70 / 20.0)
        r_in = int(s * (0.30 if k % 2 == 0 else 0.35))
        for rad in range(r_in, int(s * 0.42)):
            px = int(cx + math.cos(a) * rad)
            py = int(cy + math.sin(a) * rad)
            if 1 <= px < s - 1 and 1 <= py < s - 1:
                if k % 2 == 0:
                    img[py - 1:py + 2, px - 1:px + 2] = (0.09, 0.11, 0.13)
                else:
                    img[py, px] = (0.20, 0.22, 0.25)
    # Needle pointing to nominal operating pressure
    na = 0.28
    for rad in range(-int(s * 0.08), int(s * 0.34)):
        px = int(cx + math.cos(na) * rad)
        py = int(cy + math.sin(na) * rad)
        if 2 <= px < s - 2 and 2 <= py < s - 2:
            img[py - 2:py + 3, px - 2:px + 3] = (0.78, 0.15, 0.10)
    # Center pivot cap
    img[r < s * 0.065] = (0.10, 0.12, 0.15)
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


def _build_carton_variant_maps(variant_idx):
    """Builds 4 visually distinct weathered corrugated kraft cardboard carton PBR texture sets (albedo, ORM with tape sheen, normal)."""
    s = 256
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    seed_base = 812 + variant_idx * 97
    fiber = _fbm(s, [6, 18, 44], seed_base)
    wear = _fbm(s, [4, 10, 24], seed_base + 31)
    flute = np.sin(xx * (2.0 * math.pi * 32.0 / s)) * 0.5 + 0.5

    # Distinct kraft cardboard dye lots + organic handling smudges and corner crush wear
    palettes = [
        (0.57, 0.43, 0.27),  # Variant A: classic warm corrugated kraft
        (0.47, 0.35, 0.22),  # Variant B: darker recycled kraft with grime
        (0.62, 0.49, 0.33),  # Variant C: lighter natural tan kraft (shrink-wrapped)
        (0.52, 0.39, 0.25),  # Variant D: weathered medium kraft
    ]
    r0, g0, b0 = palettes[variant_idx % 4]
    smudge = np.clip((wear - 0.54) * 2.2, 0.0, 1.0) * (0.14 if variant_idx == 1 else 0.09)
    # Corner/edge crush darkening and handling creases for organic lived-in shipping box feel
    edge_dist = np.minimum(np.minimum(xx, s - 1 - xx), np.minimum(yy, s - 1 - yy)) / float(s)
    edge_wear = np.clip((0.095 - edge_dist) / 0.095, 0.0, 1.0) * 0.16
    corner_d = np.minimum(
        np.minimum(np.hypot(xx, yy), np.hypot(s - 1 - xx, yy)),
        np.minimum(np.hypot(xx, s - 1 - yy), np.hypot(s - 1 - xx, s - 1 - yy)),
    ) / float(s)
    corner_crush = np.clip((0.16 - corner_d) / 0.16, 0.0, 1.0) ** 1.5 * 0.14

    base = np.zeros((s, s, 3), dtype=np.float32)
    base[:, :, 0] = np.clip(r0 + (fiber - 0.5) * 0.11 + (flute - 0.5) * 0.022 - smudge - edge_wear - corner_crush, 0.14, 0.78)
    base[:, :, 1] = np.clip(g0 + (fiber - 0.5) * 0.09 + (flute - 0.5) * 0.018 - smudge * 0.85 - edge_wear * 0.85 - corner_crush * 0.85, 0.10, 0.66)
    base[:, :, 2] = np.clip(b0 + (fiber - 0.5) * 0.06 + (flute - 0.5) * 0.012 - smudge * 0.65 - edge_wear * 0.70 - corner_crush * 0.70, 0.06, 0.48)

    # Fold crease line + dark carton box flap borders
    _draw_rect(base, 0, 0, s, 5, (0.28, 0.20, 0.12))
    _draw_rect(base, 0, s - 5, s, s, (0.28, 0.20, 0.12))
    _draw_rect(base, 0, 0, 5, s, (0.28, 0.20, 0.12))
    _draw_rect(base, s - 5, 0, s, s, (0.28, 0.20, 0.12))

    # Matte fibrous cardboard roughness base (0.85..0.94); packing tape & straps carve distinct satin-glossy sheen!
    rough = np.clip(0.87 + (fiber - 0.5) * 0.09 + corner_crush * 0.14 - smudge * 0.06, 0.76, 0.95)
    crease_bump = -corner_crush * 1.45 - np.clip((0.045 - edge_dist) / 0.045, 0.0, 1.0) * 0.22
    rng = np.random.default_rng(771 + variant_idx * 53)

    def _set_rough_rect(x0, y0, x1, y1, r_val):
        ix0, ix1 = max(0, int(x0)), min(s, int(x1))
        by0, by1 = max(0, s - int(y1)), min(s, s - int(y0))
        if ix1 > ix0 and by1 > by0:
            rough[by0:by1, ix0:ix1] = r_val

    if variant_idx == 0:
        # Variant A: horizontal glossy-tan BOPP packing tape + twin black straps + modest upper-right manifest tag
        _draw_rect(base, 5, 10, s - 5, 34, (0.66, 0.54, 0.36))
        _set_rough_rect(5, 10, s - 5, 34, 0.30)
        _draw_rect(base, 44, 0, 53, s, (0.07, 0.08, 0.09))
        _draw_rect(base, s - 53, 0, s - 44, s, (0.07, 0.08, 0.09))
        _set_rough_rect(44, 0, 53, s, 0.36)
        _set_rough_rect(s - 53, 0, s - 44, s, 0.36)
        # Modest off-center thermal shipping label (NOT giant stamped poster!)
        _draw_rect(base, 118, 56, 204, 152, (0.90, 0.90, 0.88))
        _set_rough_rect(118, 56, 204, 152, 0.62)
        _draw_rect(base, 118, 56, 204, 74, (0.10, 0.12, 0.15))
        _draw_text(base, 122, 60, "TL-8204", 2, (0.94, 0.94, 0.92))
        _draw_text(base, 122, 82, "LOT 41A", 1, (0.14, 0.16, 0.18))
        _draw_text(base, 122, 98, "QTY 24", 1, (0.14, 0.16, 0.18))
        bx = 124
        while bx < 198:
            bw = int(rng.choice([2, 3, 4]))
            _draw_rect(base, bx, 116, bx + bw, 144, (0.08, 0.09, 0.10))
            bx += bw + int(rng.choice([2, 3]))
        crease_bump[s - 34:s - 10, :] += 0.22
        crease_bump += np.exp(-((yy - 68.0 + (xx - 64.0) * 0.22) ** 2) / 26.0) * 0.34
    elif variant_idx == 1:
        # Variant B: tan H-pattern packing tape with satin sheen + black ink industrial stencil (ZERO white sticker!)
        _draw_rect(base, 6, 8, s - 6, 26, (0.62, 0.50, 0.33))
        _draw_rect(base, 6, s - 26, s - 6, s - 8, (0.60, 0.48, 0.32))
        _draw_rect(base, s // 2 - 11, 26, s // 2 + 11, s - 26, (0.61, 0.49, 0.32))
        _set_rough_rect(6, 8, s - 6, 26, 0.34)
        _set_rough_rect(6, s - 26, s - 6, s - 8, 0.34)
        _set_rough_rect(s // 2 - 11, 26, s // 2 + 11, s - 26, 0.32)
        # Dark stencil ink markings (classic Tier-1 bulk corrugated carton)
        _draw_text(base, 26, 62, "6061-T6", 3, (0.16, 0.13, 0.10))
        _draw_text(base, 26, 102, "24 PCS / LOT", 2, (0.18, 0.14, 0.11))
        _draw_text(base, 26, 134, "BAY 04 SHIP", 2, (0.20, 0.16, 0.12))
        # Subtle shipping crease dent across lower panel + corner pinch
        crease_bump += np.exp(-((yy - 185.0 + (xx - 128.0) * 0.14) ** 2) / 28.0) * 0.48
        crease_bump -= np.exp(-((yy - 42.0 - (xx - 208.0) * 0.32) ** 2) / 36.0) * 0.36
    elif variant_idx == 2:
        # Variant C: twin black polypropylene straps + compact left barcode tag + glossy stretch-wrap over kraft
        _draw_rect(base, 54, 0, 62, s, (0.06, 0.07, 0.08))
        _draw_rect(base, s - 62, 0, s - 54, s, (0.06, 0.07, 0.08))
        _draw_rect(base, 6, 118, s - 6, 136, (0.69, 0.58, 0.40))
        _draw_rect(base, 72, 46, 152, 108, (0.91, 0.91, 0.89))
        _draw_text(base, 78, 54, "OEM-DET", 2, (0.10, 0.12, 0.15))
        bx = 78
        while bx < 146:
            bw = int(rng.choice([2, 3]))
            _draw_rect(base, bx, 76, bx + bw, 100, (0.07, 0.08, 0.09))
            bx += bw + int(rng.choice([2, 4]))
        # Small yellow QC pass inspection sticker
        q_dist = np.sqrt((xx - 178.0) ** 2 + (yy - 78.0) ** 2)
        base[q_dist < 14.0] = (0.86, 0.68, 0.14)
        # Taut polyethylene stretch-wrap sheen across entire carton with slight wrinkle waves
        wrap_wave = np.sin((xx * 0.4 + yy * 1.1) * (2.0 * math.pi * 5.0 / s)) * 0.5 + 0.5
        rough = np.clip(0.32 + wrap_wave * 0.12 + (fiber - 0.5) * 0.06, 0.26, 0.48)
        crease_bump[s - 136:s - 118, :] += 0.18
        crease_bump += (wrap_wave - 0.5) * 0.14
    else:
        # Variant D: single vertical clear-tan seam tape (glossy sheen!) + bottom-left thermal label + weight stencil
        _draw_rect(base, s // 2 - 12, 6, s // 2 + 12, s - 6, (0.65, 0.53, 0.36))
        _set_rough_rect(s // 2 - 12, 6, s // 2 + 12, s - 6, 0.28)
        _draw_rect(base, 24, 132, 114, 214, (0.89, 0.88, 0.85))
        _set_rough_rect(24, 132, 114, 214, 0.60)
        _draw_text(base, 30, 140, "SHIP-D05", 1, (0.12, 0.14, 0.16))
        _draw_text(base, 30, 156, "18.4 KG", 1, (0.16, 0.18, 0.20))
        bx = 30
        while bx < 108:
            bw = int(rng.choice([2, 4]))
            _draw_rect(base, bx, 174, bx + bw, 206, (0.07, 0.08, 0.09))
            bx += bw + int(rng.choice([2, 3]))
        _draw_text(base, 142, 64, "DRY", 3, (0.18, 0.14, 0.10))
        _draw_text(base, 142, 102, "18.4KG", 2, (0.20, 0.16, 0.12))
        crease_bump += np.exp(-((yy - 82.0 - (xx - 90.0) * 0.18) ** 2) / 34.0) * 0.42
        crease_bump[:, s // 2 - 12:s // 2 + 12] += 0.16

    orm = np.stack([
        np.clip(1.0 - corner_crush * 0.85 - edge_wear * 0.55, 0.65, 1.0),
        np.clip(rough, 0.24, 0.95),
        np.full((s, s), 0.02, dtype=np.float32),
    ], axis=-1)
    h_map = np.clip(flute * 0.30 + fiber * 0.40 + crease_bump * 0.45 + 0.12, 0.0, 1.0)
    nrm = _height_to_normal(h_map, strength=2.2)
    tag = chr(ord("a") + variant_idx)
    return (
        _make_image(f"tex_carton_{tag}_alb", base, "sRGB"),
        _make_image(f"tex_carton_{tag}_orm", orm, "Non-Color"),
        _make_image(f"tex_carton_{tag}_norm", nrm, "Non-Color"),
    )


def _build_cnc_keypad_image(name):
    """Builds a crisp tactile Haas NGC membrane keypad texture with Cycle Start, Feed Hold, Reset, Jog & numeric legends."""
    w, h = 256, 160
    img = np.zeros((h, w, 3), dtype=np.float32)
    img[:, :] = (0.09, 0.10, 0.12)
    _draw_rect(img, 3, 3, w - 3, h - 3, (0.14, 0.16, 0.19))
    _draw_rect(img, 6, 6, w - 6, h - 6, (0.08, 0.09, 0.11))

    # Top row: F1..F4 softkeys + RESET (amber) + POWER (red)
    top_labels = [
        ("F1", (0.24, 0.27, 0.31), (0.90, 0.92, 0.95)),
        ("F2", (0.24, 0.27, 0.31), (0.90, 0.92, 0.95)),
        ("F3", (0.24, 0.27, 0.31), (0.90, 0.92, 0.95)),
        ("F4", (0.24, 0.27, 0.31), (0.90, 0.92, 0.95)),
        ("RST", (0.76, 0.48, 0.08), (0.08, 0.09, 0.10)),
        ("PWR", (0.64, 0.12, 0.10), (0.95, 0.95, 0.95)),
    ]
    for idx, (lbl, bg, fg) in enumerate(top_labels):
        x0 = 10 + idx * 39
        _draw_rect(img, x0, 12, x0 + 34, 34, bg)
        _draw_text(img, x0 + 2, 18, lbl, 1, fg, center_w=30)

    # Left block: CYCLE START (green) & FEED HOLD (red) + COOLANT (blue) + SPINDLE (gray)
    _draw_rect(img, 10, 44, 62, 74, (0.12, 0.56, 0.26))
    _draw_text(img, 12, 54, "START", 1, (0.96, 0.98, 0.96), center_w=48)
    _draw_rect(img, 10, 82, 62, 112, (0.72, 0.14, 0.12))
    _draw_text(img, 12, 92, "HOLD", 1, (0.98, 0.95, 0.95), center_w=48)
    _draw_rect(img, 10, 120, 62, 146, (0.14, 0.34, 0.58))
    _draw_text(img, 12, 128, "COOL", 1, (0.94, 0.96, 0.98), center_w=48)

    # Center block: XYZ Jog Pad
    jog_keys = [
        (0, 0, "+Y"), (1, 0, "+Z"),
        (0, 1, "-X"), (1, 1, "+X"),
        (0, 2, "-Y"), (1, 2, "-Z"),
    ]
    for c_i, r_i, lbl in jog_keys:
        x0 = 72 + c_i * 34
        y0 = 44 + r_i * 35
        _draw_rect(img, x0, y0, x0 + 29, y0 + 29, (0.26, 0.29, 0.33))
        _draw_text(img, x0 + 2, y0 + 10, lbl, 1, (0.92, 0.94, 0.96), center_w=25)

    # Right block: Numeric & G-Code keypad grid
    num_rows = [
        ["7", "8", "9", "X"],
        ["4", "5", "6", "Y"],
        ["1", "2", "3", "Z"],
        ["0", ".", "-", "OK"],
    ]
    for r_i, row in enumerate(num_rows):
        for c_i, lbl in enumerate(row):
            x0 = 146 + c_i * 25
            y0 = 44 + r_i * 26
            bg = (0.78, 0.54, 0.12) if lbl == "OK" else ((0.20, 0.24, 0.28) if c_i == 3 else (0.34, 0.37, 0.41))
            fg = (0.08, 0.09, 0.10) if lbl == "OK" else (0.95, 0.96, 0.98)
            _draw_rect(img, x0, y0, x0 + 21, y0 + 21, bg)
            _draw_text(img, x0 + 1, y0 + 7, lbl, 1, fg, center_w=19)

    return _make_image(name, img, "sRGB")


def _resolve_polyhaven_gltf(asset_name):
    for root_dir in POLYHAVEN_DIRS:
        cand = os.path.join(root_dir, asset_name, f"{asset_name}.gltf")
        if os.path.exists(cand):
            return cand
    raise FileNotFoundError(f"Poly Haven CC0 asset not found: {asset_name}")


def _replace_with_downscaled_images(added_mats, added_imgs, max_size=512):
    """Replaces file-backed Poly Haven 1k images with fresh box-filtered 512px in-memory images so glTF exports compact JPEG q84."""
    remap = {}
    for img in added_imgs:
        w, h = int(img.size[0]), int(img.size[1])
        if w <= 0 or h <= 0:
            continue
        cs = img.colorspace_settings.name
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        arr = px.reshape((h, w, 4)).copy()
        while arr.shape[0] >= max_size * 2 and arr.shape[1] >= max_size * 2:
            nh, nw = arr.shape[0] // 2, arr.shape[1] // 2
            arr = arr[:nh * 2, :nw * 2, :].reshape((nh, 2, nw, 2, 4)).mean(axis=(1, 3))
        if arr.shape[0] > max_size or arr.shape[1] > max_size:
            nh = min(max_size, arr.shape[0])
            nw = min(max_size, arr.shape[1])
            yi = np.linspace(0, arr.shape[0] - 1, nh).astype(np.int32)
            xi = np.linspace(0, arr.shape[1] - 1, nw).astype(np.int32)
            arr = arr[np.ix_(yi, xi)]
        nh, nw = arr.shape[0], arr.shape[1]
        arr[:, :, 3] = 1.0
        clean_name = f"ph512_{img.name.replace('_1k', '')}"
        new_img = bpy.data.images.new(clean_name, width=nw, height=nh, alpha=False, float_buffer=False)
        new_img.colorspace_settings.name = cs
        new_img.pixels.foreach_set(np.clip(arr, 0.0, 1.0).astype(np.float32).ravel())
        new_img.pack()
        remap[img] = new_img

    for mat in added_mats:
        if not mat.use_nodes or mat.node_tree is None:
            continue
        for node in mat.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image in remap:
                node.image = remap[node.image]

    for old_img in list(remap.keys()):
        if old_img.users == 0:
            bpy.data.images.remove(old_img)


def _import_polyhaven_mesh(asset_name, mesh_name, mat_name, max_tex_size=512,
                           decimate_ratio=None, normalize_mode="ground_center",
                           close_door=False):
    """Imports a real CC0 Poly Haven glTF model, downscales textures to 512px, joins & decimates cleanly, and normalizes pivot."""
    path = _resolve_polyhaven_gltf(asset_name)
    before_objs = set(bpy.data.objects)
    before_mats = set(bpy.data.materials)
    before_imgs = set(bpy.data.images)

    bpy.ops.import_scene.gltf(filepath=path)

    added_objs = [o for o in bpy.data.objects if o not in before_objs]
    added_mats = [m for m in bpy.data.materials if m not in before_mats]
    added_imgs = [im for im in bpy.data.images if im not in before_imgs]

    _replace_with_downscaled_images(added_mats, added_imgs, max_size=max_tex_size)

    if close_door:
        for o in added_objs:
            if "door" in o.name.lower():
                o.rotation_mode = "XYZ"
                o.rotation_euler = (0.0, 0.0, 0.0)
        bpy.context.view_layer.update()

    mesh_objs = [o for o in added_objs if o.type == "MESH"]
    non_mesh_objs = [o for o in added_objs if o.type != "MESH"]
    if not mesh_objs:
        raise RuntimeError(f"Poly Haven asset {asset_name} imported no mesh objects")

    # Bake each sub-mesh's world matrix into its geometry so joining is exact
    for o in mesh_objs:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = Matrix.Identity(4)
        o.data.transform(mw)
        o.data.update()

    for o in non_mesh_objs:
        bpy.data.objects.remove(o, do_unlink=True)

    bpy.ops.object.select_all(action="DESELECT")
    primary = mesh_objs[0]
    for o in mesh_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = primary
    if len(mesh_objs) > 1:
        bpy.ops.object.join()

    if decimate_ratio is not None and 0.02 < decimate_ratio < 0.99:
        mod = primary.modifiers.new(name="DecimatePH", type="DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = decimate_ratio
        mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=mod.name)

    mesh = primary.data
    mesh.name = mesh_name
    for poly in mesh.polygons:
        poly.use_smooth = True

    verts = [v.co for v in mesh.vertices]
    min_x = min(v.x for v in verts)
    max_x = max(v.x for v in verts)
    min_y = min(v.y for v in verts)
    max_y = max(v.y for v in verts)
    min_z = min(v.z for v in verts)
    max_z = max(v.z for v in verts)
    dx = max(max_x - min_x, 1e-5)
    dy = max(max_y - min_y, 1e-5)
    dz = max(max_z - min_z, 1e-5)
    cx = (min_x + max_x) * 0.5
    cy = (min_y + max_y) * 0.5
    cz = (min_z + max_z) * 0.5

    if normalize_mode == "unit_center":
        for v in mesh.vertices:
            v.co.x = (v.co.x - cx) / dx
            v.co.y = (v.co.y - cy) / dy
            v.co.z = (v.co.z - cz) / dz
    elif normalize_mode == "ground_center":
        # Center X & Y (glTF X & Z), rest bottom strictly on Z=0 (glTF Y=0)
        for v in mesh.vertices:
            v.co.x -= cx
            v.co.y -= cy
            v.co.z -= min_z
    elif normalize_mode == "center_all":
        for v in mesh.vertices:
            v.co.x -= cx
            v.co.y -= cy
            v.co.z -= cz
    mesh.update()

    # Rename primary material cleanly for runtime calibration & verification
    primary_mat = None
    if added_mats:
        primary_mat = added_mats[0]
        primary_mat.name = mat_name
    elif len(mesh.materials) > 0 and mesh.materials[0] is not None:
        primary_mat = mesh.materials[0]
        primary_mat.name = mat_name

    # Unlink temporary import object (caller links clean named instances)
    bpy.data.objects.remove(primary, do_unlink=True)
    # Return mesh datablock, raw glTF (gx, gy, gz) dims = (dx, dz, dy), and material
    print(f"[factory_machines] Imported CC0 Poly Haven '{asset_name}' -> {len(mesh.polygons)} polys, raw glTF dims=({dx:.3f}, {dz:.3f}, {dy:.3f})m")
    return mesh, (dx, dz, dy), primary_mat


def _make_tinted_polyhaven_mat(base_mat, new_name, tint_rgb, clearcoat=0.0, coat_roughness=0.14):
    """Clones a Poly Haven PBR material sharing the exact same packed textures while applying a subtle baseColorFactor tint."""
    mat = base_mat.copy()
    mat.name = new_name
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        if bsdf.inputs["Base Color"].is_linked:
            src_sock = bsdf.inputs["Base Color"].links[0].from_socket
            nt.links.remove(bsdf.inputs["Base Color"].links[0])
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs["B"].default_value = (tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0)
            nt.links.new(src_sock, mix.inputs["A"])
            nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
        if clearcoat > 0.0 and "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = clearcoat
            bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    return mat


def add_polyhaven_carton(parent, name, variant_key, gx, gy, gz, cw, ch, cd, ry=0.0):
    """Instantiates a real CC0 Poly Haven scanned corrugated cardboard box (sharing 1 packed texture set)."""
    mesh = _POLYHAVEN_CARTON_TEMPLATES[variant_key]
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.location = g2b(gx, gy, gz)
    obj.rotation_euler = (0.0, 0.0, ry)
    # Unit Blender box (bx=X, by=-Z, bz=Y) -> scale (cw, cd, ch)
    obj.scale = (cw, cd, ch)
    return obj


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
    # 1b. Authentic Cool-Neutral Anisotropic Brushed 316 Stainless Steel Cabinet (#bfc6cc, metalness 0.90, roughness 0.28, ZERO olive-brown tint!)
    yy_sp, xx_sp = np.mgrid[0:s5, 0:s5].astype(np.float32)
    seam_ao_v = np.exp(-((yy_sp - 14.0) / 16.0) ** 2) + np.exp(-((yy_sp - (s5 - 14.0)) / 16.0) ** 2)
    seam_ao_h = np.exp(-((xx_sp - 14.0) / 16.0) ** 2) + np.exp(-((xx_sp - (s5 - 14.0)) / 16.0) ** 2)
    seam_ao = np.clip((seam_ao_v + seam_ao_h) * 0.16, 0.0, 0.20)
    # Crisp anisotropic horizontal brushed-316 stainless steel micro-grain (stretched along X, varied finely across Y!)
    rng_sp = np.random.default_rng(167)
    row_grain = rng_sp.normal(0.0, 0.032, (s5, 1)).astype(np.float32)
    row_grain_fine = rng_sp.normal(0.0, 0.018, (s5, s5 // 8)).astype(np.float32)
    row_grain_fine = np.repeat(row_grain_fine, 8, axis=1)
    st_smooth = np.zeros_like(st_alb[:, :, 0])
    for dx_s in range(-7, 8):
        st_smooth += np.roll(st_alb[:, :, 0] + row_grain_fine, dx_s, axis=1)
    st_smooth /= 15.0
    st_dev = (st_smooth - float(np.mean(st_smooth))) + row_grain
    panel_wave = _fbm(s5, [3, 7], 163)
    # Cool-neutral brushed 316 stainless steel target #bfc6cc (sRGB 0.749, 0.776, 0.800)
    sp_mod = st_dev * 0.68 + (panel_wave - 0.5) * 0.048
    sp_alb = np.stack([
        np.clip((0.749 + sp_mod) * (1.0 - seam_ao), 0.52, 0.88),
        np.clip((0.776 + sp_mod) * (1.0 - seam_ao), 0.54, 0.90),
        np.clip((0.800 + sp_mod) * (1.0 - seam_ao), 0.56, 0.92),
    ], axis=-1)
    sp_orm = np.stack([
        np.clip(1.0 - seam_ao * 0.78, 0.80, 1.0),
        np.clip(0.27 - st_dev * 0.55 + (0.5 - panel_wave) * 0.06 + seam_ao * 0.10, 0.21, 0.36),
        np.clip(0.90 - seam_ao * 0.06, 0.86, 0.92),
    ], axis=-1)
    sp_h = np.clip(0.5 + (panel_wave - 0.5) * 0.22 + st_dev * 1.15 - seam_ao * 0.14, 0.0, 1.0)
    mats["stainless_patina"] = make_pbr_mat(
        "mat_stainless_patina",
        base_img=_make_image("tex_stainless_patina_alb", sp_alb, "sRGB"),
        orm_img=_make_image("tex_stainless_patina_orm", sp_orm, "Non-Color"),
        normal_img=_make_image("tex_stainless_patina_norm", _height_to_normal(sp_h, 0.75), "Non-Color"),
        normal_strength=0.14,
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

    # Haas Automotive Warm Off-White / Satin Light Titanium Two-Tone Powder-Coat Enamel with shop-floor oil smudges & seam grime!
    yy_iv, xx_iv = np.mgrid[0:s2, 0:s2].astype(np.float32)
    iv_grime = np.clip((1.0 - yy_iv / (s2 * 0.26)), 0.0, 1.0) ** 1.5 * 0.16
    iv_oil = np.clip((_fbm(s2, [5, 14, 34], 217) - 0.52) * 2.6, 0.0, 1.0) * 0.12
    iv_alb = np.stack([
        np.clip(0.67 + (en_norm - 0.5) * 0.06 + (pc_wear - 0.5) * 0.07 - pc_smudge * 0.14 - iv_oil - iv_grime, 0.32, 0.76),
        np.clip(0.67 + (en_norm - 0.5) * 0.06 + (pc_wear - 0.5) * 0.07 - pc_smudge * 0.14 - iv_oil - iv_grime * 0.98, 0.32, 0.76),
        np.clip(0.64 + (en_norm - 0.5) * 0.06 + (pc_wear - 0.5) * 0.07 - pc_smudge * 0.13 - iv_oil * 0.90 - iv_grime * 0.92, 0.30, 0.74),
    ], axis=-1)
    iv_orm = np.stack([
        np.clip(1.0 - iv_grime * 1.4, 0.68, 1.0),
        np.clip(0.36 + (1.0 - en_norm) * 0.16 + pc_smudge * 0.20 + iv_grime * 0.32 - iv_oil * 0.12, 0.24, 0.74),
        np.full((s2, s2), 0.10, dtype=np.float32),
    ], axis=-1)
    mats["sheet_ivory"] = make_pbr_mat(
        "mat_sheet_ivory",
        base_img=_make_image("tex_ivory_alb", iv_alb, "sRGB"),
        orm_img=_make_image("tex_ivory_orm", iv_orm, "Non-Color"),
        normal_img=pc_norm_img,
        normal_strength=0.30,
        clearcoat=0.28,
        coat_roughness=0.30,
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

    # 4b. Scuffed Matte Safety-Yellow Powder-Coated Steel for Bollards & Racks (zero glossy plastic clearcoat; chipped dark primer & bare steel scrapes!)
    s_ys = 256
    yy_by, xx_by = np.mgrid[0:s_ys, 0:s_ys].astype(np.float32)
    v_by = yy_by / float(s_ys)  # 0.0 = floor base, 1.0 = top cap
    en_ys = en_norm[::2, ::2]
    scuff_n = _fbm(s_ys, [6, 16, 36], 273)
    # Horizontal forklift bumper gouges & chipped paint concentrated near base (v<0.20) & bumper height (v in 0.22..0.60)
    rng_sc = np.random.default_rng(279)
    horiz_raw = rng_sc.normal(0.0, 0.15, (s_ys, 1)).astype(np.float32)
    horiz_scrape = (np.roll(horiz_raw, -1, axis=0) + horiz_raw * 2.0 + np.roll(horiz_raw, 1, axis=0)) * 0.25
    scrape_h = _tile_noise(s_ys, 16, 281) * 0.58 + _tile_noise(s_ys, 40, 283) * 0.42 + horiz_scrape
    bumper_band = np.exp(-((v_by - 0.38) / 0.17) ** 2) * 0.92 + np.clip((0.18 - v_by) / 0.18, 0.0, 1.0) * 0.85
    chip_raw = scuff_n * 0.52 + scrape_h * 0.48 + bumper_band * 0.24
    primer_chip = np.clip((chip_raw - 0.66) * 4.2, 0.0, 1.0)
    bare_steel = np.clip((chip_raw - 0.79) * 5.8, 0.0, 1.0)
    rubber_rub = np.clip((_fbm(s_ys, [5, 14, 28], 291) + bumper_band * 0.18 - 0.66) * 3.2, 0.0, 1.0)
    grime_low = np.clip((1.0 - v_by / 0.28), 0.0, 1.0) ** 1.5 * 0.34
    # Base matte industrial safety-yellow powder coat -> dark steel primer (#24282e) -> bare steel chips (#5b626c)
    sy_r = 0.76 - grime_low * 0.24 - rubber_rub * 0.42
    sy_g = 0.53 - grime_low * 0.18 - rubber_rub * 0.32
    sy_b = 0.05 + grime_low * 0.10 - rubber_rub * 0.02
    sy_r = sy_r * (1.0 - primer_chip) + 0.14 * primer_chip
    sy_g = sy_g * (1.0 - primer_chip) + 0.16 * primer_chip
    sy_b = sy_b * (1.0 - primer_chip) + 0.18 * primer_chip
    sy_r = sy_r * (1.0 - bare_steel) + 0.42 * bare_steel
    sy_g = sy_g * (1.0 - bare_steel) + 0.45 * bare_steel
    sy_b = sy_b * (1.0 - bare_steel) + 0.48 * bare_steel
    sy_alb = np.stack([
        np.clip(sy_r, 0.09, 0.82),
        np.clip(sy_g, 0.09, 0.58),
        np.clip(sy_b, 0.03, 0.52),
    ], axis=-1)
    sy_orm = np.stack([
        np.clip(1.0 - grime_low * 0.55 - primer_chip * 0.15, 0.66, 1.0),
        np.clip(0.60 + (1.0 - en_ys) * 0.12 + grime_low * 0.22 + rubber_rub * 0.20 + primer_chip * 0.14 - bare_steel * 0.36, 0.34, 0.90),
        np.clip(0.10 + primer_chip * 0.18 + bare_steel * 0.68 - grime_low * 0.06, 0.04, 0.86),
    ], axis=-1)
    mats["safety_yellow_scuffed"] = make_pbr_mat(
        "mat_safety_yellow_scuffed",
        base_img=_make_image("tex_yellow_scuff_alb", sy_alb, "sRGB"),
        orm_img=_make_image("tex_yellow_scuff_orm", sy_orm, "Non-Color"),
        normal_img=_make_image("tex_yellow_scuff_norm", _height_to_normal(np.clip(en_ys - primer_chip * 0.42 - bare_steel * 0.22, 0.0, 1.0), 2.2), "Non-Color"),
        normal_strength=0.44,
        clearcoat=0.0,
        coat_roughness=0.50,
    )

    # 4c. Clean Industrial Powder-Coated Safety-Yellow Sheet Metal for AGV Chassis (roughness 0.36, crisp subtle edge wear, ZERO muddy grime!)
    s_agv = 128
    agv_grain = _fbm(s_agv, [12, 28, 56], 297)
    agv_wear = np.clip((_fbm(s_agv, [6, 16], 301) - 0.72) * 3.0, 0.0, 1.0)
    agv_alb = np.stack([
        np.clip(0.84 + (agv_grain - 0.5) * 0.035 - agv_wear * 0.18, 0.56, 0.90),
        np.clip(0.58 + (agv_grain - 0.5) * 0.030 - agv_wear * 0.14, 0.38, 0.65),
        np.clip(0.04 + (agv_grain - 0.5) * 0.015 + agv_wear * 0.12, 0.02, 0.24),
    ], axis=-1)
    agv_orm = np.stack([
        np.ones((s_agv, s_agv), dtype=np.float32),
        np.clip(0.36 + (0.5 - agv_grain) * 0.07 + agv_wear * 0.12, 0.30, 0.52),
        np.clip(0.14 + agv_wear * 0.46, 0.12, 0.68),
    ], axis=-1)
    mats["agv_yellow"] = make_pbr_mat(
        "mat_agv_yellow",
        base_img=_make_image("tex_agv_yellow_alb", agv_alb, "sRGB"),
        orm_img=_make_image("tex_agv_yellow_orm", agv_orm, "Non-Color"),
        normal_img=_make_image("tex_agv_yellow_norm", _height_to_normal(agv_grain, 1.1), "Non-Color"),
        normal_strength=0.20,
        clearcoat=0.16,
        coat_roughness=0.34,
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
    # 5b. Scuffed Industrial Safety-Orange Enamel for Heavy Gantry Palletizer Frame (edge chips & baseplate grease!)
    yy_fo, _ = np.mgrid[0:s2, 0:s2].astype(np.float32)
    fo_scuff = np.clip((_fbm(s2, [6, 16, 36], 337) - 0.60) * 3.2, 0.0, 1.0)
    fo_grime = np.clip((1.0 - yy_fo / (s2 * 0.32)), 0.0, 1.0) ** 1.4 * 0.32
    fos_alb = np.stack([
        np.clip(fo_alb[:, :, 0] * (1.0 - fo_grime * 0.55) - fo_scuff * 0.48, 0.18, 0.94),
        np.clip(fo_alb[:, :, 1] * (1.0 - fo_grime * 0.50) - fo_scuff * 0.08 + fo_scuff * 0.12, 0.12, 0.46),
        np.clip(fo_alb[:, :, 2] * (1.0 - fo_grime * 0.35) + fo_scuff * 0.24, 0.02, 0.36),
    ], axis=-1)
    fos_orm = np.stack([
        np.clip(1.0 - fo_grime * 0.55, 0.68, 1.0),
        np.clip(0.34 + fo_grime * 0.36 - fo_scuff * 0.10, 0.20, 0.76),
        np.clip(0.18 + fo_scuff * 0.60 - fo_grime * 0.08, 0.08, 0.80),
    ], axis=-1)
    mats["fanuc_orange_scuffed"] = make_pbr_mat(
        "mat_fanuc_orange_scuffed",
        base_img=_make_image("tex_fanuc_scuff_alb", fos_alb, "sRGB"),
        orm_img=_make_image("tex_fanuc_scuff_orm", fos_orm, "Non-Color"),
        normal_img=_make_image("tex_fanuc_scuff_norm", _height_to_normal(np.clip(en_norm - fo_scuff * 0.34, 0.0, 1.0), 2.1), "Non-Color"),
        normal_strength=0.36,
        clearcoat=0.22,
        coat_roughness=0.34,
    )

    # 6. Industrial Rack Blue, Muted Coolant Slate & Deep Crimson Scrap Bin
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
        base_rgb=(0.04, 0.14, 0.24),
        roughness=0.52,
        metallic=0.22,
    )
    # Realistic industrial muted SMC steel-blue FRL regulator housing (#2c5878 in sRGB -> linear 0.025, 0.098, 0.188)
    mats["frl_blue"] = make_pbr_mat(
        "mat_frl_blue",
        base_rgb=(0.025, 0.098, 0.188),
        normal_img=pc_norm_img,
        roughness=0.42,
        metallic=0.18,
        normal_strength=0.22,
    )
    # Wet dark industrial neoprene wash-tunnel drip seal gasket
    mats["rubber_wet"] = make_pbr_mat(
        "mat_rubber_wet",
        base_rgb=(0.028, 0.030, 0.034),
        roughness=0.28,
        metallic=0.04,
        clearcoat=0.65,
        coat_roughness=0.18,
    )
    # Clean solid-alpha translucent industrial ribbed PVC strip curtain (alphaMode BLEND, smooth straight hem, subtle glossy vertical ribs!)
    s_pvc = 256
    yy_pv, xx_pv = np.mgrid[0:s_pvc, 0:s_pvc].astype(np.float32)
    u_pv = xx_pv / float(s_pvc)
    v_pv = yy_pv / float(s_pvc)  # 0 = bottom hem, 1 = top header clamp
    pvc_ribs = np.sin(u_pv * 2.0 * math.pi * 6.0) * 0.5 + 0.5
    pvc_edge = np.clip((0.06 - np.minimum(u_pv, 1.0 - u_pv)) / 0.06, 0.0, 1.0)
    # Ultra-smooth uniform light mist gradient near lower wash splash zone (ZERO noisy stipple or alpha dithering!)
    pvc_mist = np.clip((0.28 - v_pv) / 0.28, 0.0, 1.0) ** 1.6 * 0.06
    pvc_alb = np.stack([
        np.clip(0.83 + pvc_mist - pvc_edge * 0.07 + (pvc_ribs - 0.5) * 0.035, 0.72, 0.92),
        np.clip(0.88 + pvc_mist - pvc_edge * 0.06 + (pvc_ribs - 0.5) * 0.035, 0.76, 0.95),
        np.clip(0.91 + pvc_mist - pvc_edge * 0.05 + (pvc_ribs - 0.5) * 0.035, 0.80, 0.97),
    ], axis=-1)
    pvc_h = np.clip(0.50 + (pvc_ribs - 0.5) * 0.44 + pvc_edge * 0.14, 0.0, 1.0)
    mats["pvc_curtain"] = make_pbr_mat(
        "mat_pvc_curtain",
        base_img=_make_image("tex_pvc_curtain_alb", pvc_alb, "sRGB"),
        normal_img=_make_image("tex_pvc_curtain_norm", _height_to_normal(pvc_h, 1.2), "Non-Color"),
        roughness=0.12,
        metallic=0.02,
        normal_strength=0.22,
        clearcoat=0.92,
        coat_roughness=0.06,
        alpha=0.38,
    )
    # Clear polycarbonate pneumatic FRL filter/lubricator bowl
    mats["glass_polycarb"] = make_pbr_mat(
        "mat_glass_polycarb",
        base_rgb=(0.76, 0.82, 0.86),
        roughness=0.08,
        metallic=0.06,
        alpha=0.32,
    )
    # Diffuse soft recessed stainless wash-chamber interior inspection strip (zero harsh spotlight hotspot!)
    mats["wash_chamber_light"] = make_pbr_mat(
        "mat_wash_chamber_light",
        base_rgb=(0.88, 0.90, 0.92),
        roughness=0.34,
        metallic=0.0,
        emissive_rgb=(0.82, 0.86, 0.90),
        emissive_strength=0.58,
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

    # 8. Molded Vulcanized Rubber / Corrugated Cable Dress-Pack Conduit + Scuffed AGV Bumper Rubber
    rib_h = (np.sin(yy2 * (2.0 * math.pi * 16.0 / s2)) * 0.5 + 0.5) * 0.70 + _fbm(s2, [12, 32], 404) * 0.30
    mats["rubber"] = make_pbr_mat(
        "mat_rubber_ribbed",
        base_rgb=(0.06, 0.07, 0.08),
        normal_img=_make_image("tex_rubber_norm", _height_to_normal(rib_h, 2.4), "Non-Color"),
        roughness=0.84,
        metallic=0.04,
        normal_strength=0.58,
    )
    rb_scuff = np.clip((_fbm(s2, [5, 14, 34], 419) - 0.55) * 2.8, 0.0, 1.0)
    rb_dust = np.clip((1.0 - yy2 / (s2 * 0.42)), 0.0, 1.0) ** 1.3 * 0.14
    rb_alb = np.stack([
        np.clip(0.055 + rb_scuff * 0.12 + rb_dust * 0.16, 0.03, 0.24),
        np.clip(0.060 + rb_scuff * 0.12 + rb_dust * 0.16, 0.03, 0.24),
        np.clip(0.065 + rb_scuff * 0.11 + rb_dust * 0.14, 0.03, 0.23),
    ], axis=-1)
    rb_orm = np.stack([
        np.clip(1.0 - rb_dust * 0.4, 0.78, 1.0),
        np.clip(0.84 - rb_scuff * 0.16 + rb_dust * 0.10, 0.62, 0.94),
        np.full((s2, s2), 0.03, dtype=np.float32),
    ], axis=-1)
    mats["rubber_bumper_scuffed"] = make_pbr_mat(
        "mat_rubber_bumper_scuffed",
        base_img=_make_image("tex_rubber_bumper_alb", rb_alb, "sRGB"),
        orm_img=_make_image("tex_rubber_bumper_orm", rb_orm, "Non-Color"),
        normal_img=_make_image("tex_rubber_bumper_norm", _height_to_normal(np.clip(rib_h * 0.45 + rb_scuff * 0.55, 0.0, 1.0), 1.8), "Non-Color"),
        normal_strength=0.38,
    )
    # 8b. Textured Laminated Black Recycled Crumb-Rubber Dock Bumper Material (matte deep charcoal-black with horizontal ply seams!)
    s_db = 128
    yy_db, xx_db = np.mgrid[0:s_db, 0:s_db].astype(np.float32)
    db_crumb = _fbm(s_db, [14, 32, 64], 427)
    db_scuff = np.clip((_fbm(s_db, [6, 16, 36], 433) - 0.58) * 2.4, 0.0, 1.0)
    db_ply = np.abs(np.sin(yy_db * (math.pi * 10.0 / float(s_db)))) ** 0.35
    db_alb = np.stack([
        np.clip((0.036 + (db_crumb - 0.5) * 0.028 + db_scuff * 0.055) * (0.62 + 0.38 * db_ply), 0.018, 0.14),
        np.clip((0.038 + (db_crumb - 0.5) * 0.028 + db_scuff * 0.055) * (0.62 + 0.38 * db_ply), 0.019, 0.14),
        np.clip((0.042 + (db_crumb - 0.5) * 0.028 + db_scuff * 0.052) * (0.62 + 0.38 * db_ply), 0.020, 0.15),
    ], axis=-1)
    db_orm = np.stack([
        np.clip(0.58 + 0.42 * db_ply, 0.55, 1.0),
        np.clip(0.86 + (0.5 - db_crumb) * 0.08 - db_scuff * 0.10, 0.74, 0.96),
        np.full((s_db, s_db), 0.02, dtype=np.float32),
    ], axis=-1)
    db_h = np.clip(db_crumb * 0.45 + db_ply * 0.55, 0.0, 1.0)
    mats["dock_bumper_rubber"] = make_pbr_mat(
        "mat_dock_bumper_rubber",
        base_img=_make_image("tex_dock_bumper_alb", db_alb, "sRGB"),
        orm_img=_make_image("tex_dock_bumper_orm", db_orm, "Non-Color"),
        normal_img=_make_image("tex_dock_bumper_norm", _height_to_normal(db_h, 2.8), "Non-Color"),
        normal_strength=0.68,
    )
    # 8c. Chamfered Industrial Polyurethane AGV Drive Wheel Tread
    mats["polyurethane_wheel"] = make_pbr_mat(
        "mat_polyurethane_wheel",
        base_rgb=(0.075, 0.082, 0.095),
        roughness=0.46,
        metallic=0.04,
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

    # 11. Real CC0 Poly Haven Photogrammetry Corrugated Cardboard Box (4 subtle kraft dye-lot variants sharing 1 packed 512px texture set!)
    ph_carton_base_mesh, _, ph_carton_base_mat = _import_polyhaven_mesh(
        "cardboard_box_01",
        mesh_name="mesh_ph_cardboard_box_a",
        mat_name="mat_carton_a",
        max_tex_size=512,
        decimate_ratio=0.085,
        normalize_mode="unit_center",
    )
    carton_tints = [
        ("carton_a", (1.00, 1.00, 1.00), 0.0),
        ("carton_b", (0.86, 0.82, 0.77), 0.0),
        ("carton_c", (1.06, 1.02, 0.95), 0.45),
        ("carton_d", (0.93, 0.90, 0.85), 0.0),
    ]
    _POLYHAVEN_CARTON_TEMPLATES.clear()
    for ci, (cname, tint, coat) in enumerate(carton_tints):
        if ci == 0:
            mats[cname] = ph_carton_base_mat
            _POLYHAVEN_CARTON_TEMPLATES[cname] = ph_carton_base_mesh
        else:
            cmat = _make_tinted_polyhaven_mat(ph_carton_base_mat, f"mat_{cname}", tint, clearcoat=coat, coat_roughness=0.15)
            mats[cname] = cmat
            cmesh = ph_carton_base_mesh.copy()
            cmesh.name = f"mesh_ph_cardboard_box_{chr(ord('a') + ci)}"
            if len(cmesh.materials) > 0:
                cmesh.materials[0] = cmat
            else:
                cmesh.materials.append(cmat)
            _POLYHAVEN_CARTON_TEMPLATES[cname] = cmesh
    mats["carton"] = mats["carton_a"]

    # 12. Tinted Safety Polycarbonate Glass, Coolant-Misted CNC Glaze, Screen Reflection Glass & LEDs
    mats["glass_tinted"] = make_pbr_mat(
        "mat_glass_tinted",
        base_rgb=(0.10, 0.14, 0.18),
        roughness=0.05,
        metallic=0.14,
        alpha=0.20,
    )
    # CNC polycarbonate safety window with visible coolant mist droplets, downward streaks & wiper-arc clarity!
    s_cw = 256
    yy_cw, xx_cw = np.mgrid[0:s_cw, 0:s_cw].astype(np.float32)
    cw_mist = np.clip((_fbm(s_cw, [6, 18, 44], 733) - 0.40) * 2.0, 0.0, 1.0)
    cw_r = np.sqrt((xx_cw - s_cw * 0.50) ** 2 + (yy_cw - s_cw * 0.46) ** 2) / (s_cw * 0.5)
    wiper_clear = np.clip((cw_r - 0.54) * 2.3, 0.0, 1.0)
    # Faint vertical coolant drip streaks running downward near edges & bottom sill
    cw_rng = np.random.default_rng(739)
    cw_streaks = np.zeros((s_cw, s_cw), dtype=np.float32)
    for _ in range(22):
        sx_d = cw_rng.uniform(8.0, s_cw - 8.0)
        sy_top = cw_rng.uniform(24.0, s_cw * 0.65)
        s_len = cw_rng.uniform(28.0, 96.0)
        s_w = cw_rng.uniform(1.2, 2.8)
        in_y = np.clip((yy_cw - sy_top) / 8.0, 0.0, 1.0) * np.clip((sy_top + s_len - yy_cw) / 14.0, 0.0, 1.0)
        streak = np.exp(-(((xx_cw - sx_d) / s_w) ** 2)) * in_y * 0.55
        cw_streaks = np.maximum(cw_streaks, streak)
        # Small coolant bead droplet at the tail of each drip streak
        dy_b = yy_cw - (sy_top + s_len - 4.0)
        dx_b = xx_cw - sx_d
        bead = np.exp(-((dx_b * dx_b + dy_b * dy_b) / (s_w * s_w * 2.6))) * 0.85
        cw_streaks = np.maximum(cw_streaks, bead)
    cw_sill = np.clip((yy_cw / float(s_cw) - 0.72) / 0.28, 0.0, 1.0) ** 1.4 * 0.45
    cw_haze = np.clip(cw_mist * (0.30 + wiper_clear * 0.70) + cw_streaks * 0.55 + cw_sill, 0.0, 1.0)
    cw_alb = np.stack([
        np.clip(0.14 + cw_haze * 0.34, 0.10, 0.54),
        np.clip(0.18 + cw_haze * 0.35, 0.14, 0.58),
        np.clip(0.21 + cw_haze * 0.33, 0.16, 0.60),
    ], axis=-1)
    cw_orm = np.stack([
        np.ones((s_cw, s_cw), dtype=np.float32),
        np.clip(0.05 + cw_haze * 0.34 - cw_streaks * 0.10, 0.04, 0.46),
        np.full((s_cw, s_cw), 0.12, dtype=np.float32),
    ], axis=-1)
    mats["glass_cnc_window"] = make_pbr_mat(
        "mat_glass_cnc_window",
        base_img=_make_image("tex_cnc_win_alb", cw_alb, "sRGB"),
        orm_img=_make_image("tex_cnc_win_orm", cw_orm, "Non-Color"),
        normal_img=_make_image("tex_cnc_win_norm", _height_to_normal(cw_haze + cw_streaks * 0.65, 1.35), "Non-Color"),
        normal_strength=0.24,
        alpha=0.28,
        clearcoat=0.92,
        coat_roughness=0.06,
    )
    # Protective clear glossy glass cover over G-Code HMI LCDs and curved Bourdon pressure gauges
    mats["glass_screen"] = make_pbr_mat(
        "mat_glass_screen",
        base_rgb=(0.14, 0.18, 0.22),
        roughness=0.04,
        metallic=0.10,
        alpha=0.15,
        clearcoat=1.0,
        coat_roughness=0.04,
    )
    mats["glass_gauge"] = make_pbr_mat(
        "mat_glass_gauge",
        base_rgb=(0.94, 0.96, 0.98),
        roughness=0.03,
        metallic=0.02,
        alpha=0.14,
        clearcoat=1.0,
        coat_roughness=0.03,
    )
    # Sparkly CNC 6061 Aluminum Swarf / Machining Chip Bed inside CNC trough
    s_sw = 256
    sw_n1 = _tile_noise(s_sw, 48, 911)
    sw_n2 = _tile_noise(s_sw, 96, 919)
    sw_h = np.clip(sw_n1 * 0.45 + sw_n2 * 0.55, 0.0, 1.0)
    sw_sparkle = np.clip((sw_n2 - 0.62) * 3.0, 0.0, 1.0)
    sw_alb = np.stack([
        np.clip(0.32 + sw_h * 0.28 + sw_sparkle * 0.28, 0.14, 0.86),
        np.clip(0.34 + sw_h * 0.28 + sw_sparkle * 0.28, 0.15, 0.88),
        np.clip(0.37 + sw_h * 0.28 + sw_sparkle * 0.28, 0.17, 0.90),
    ], axis=-1)
    sw_orm = np.stack([
        np.clip(0.55 + sw_h * 0.45, 0.40, 1.0),
        np.clip(0.38 - sw_sparkle * 0.22, 0.12, 0.48),
        np.full((s_sw, s_sw), 0.92, dtype=np.float32),
    ], axis=-1)
    mats["cnc_swarf"] = make_pbr_mat(
        "mat_cnc_swarf",
        base_img=_make_image("tex_cnc_swarf_alb", sw_alb, "sRGB"),
        orm_img=_make_image("tex_cnc_swarf_orm", sw_orm, "Non-Color"),
        normal_img=_make_image("tex_cnc_swarf_norm", _height_to_normal(sw_h, 1.4), "Non-Color"),
        normal_strength=0.26,
    )
    # Realistic frosted overcast Michigan sky dock vision lite: cool blue-gray sky top (#c8d6e4) -> misty horizon (#dde4ec) + gasket border grime
    s_df = 128
    yy_df, xx_df = np.mgrid[0:s_df, 0:s_df].astype(np.float32)
    u_df = xx_df / float(s_df - 1)
    v_df = yy_df / float(s_df - 1)  # Blender image row 0 = v=0 bottom sill, row s-1 = v=1 top header
    df_frost = _fbm(s_df, [6, 18, 42], 947)
    df_cloud = _fbm(s_df, [3, 8], 953)
    # Soft overcast vertical sky gradient: cool blue-gray top (#c8d6e4 = 0.784,0.839,0.894) -> warm misty horizon (#dde4ec = 0.867,0.894,0.925)
    sky_r = 0.867 * (1.0 - v_df) + 0.784 * v_df + (df_cloud - 0.5) * 0.045 + (df_frost - 0.5) * 0.032
    sky_g = 0.894 * (1.0 - v_df) + 0.839 * v_df + (df_cloud - 0.5) * 0.040 + (df_frost - 0.5) * 0.030
    sky_b = 0.925 * (1.0 - v_df) + 0.894 * v_df + (df_cloud - 0.5) * 0.035 + (df_frost - 0.5) * 0.028
    # Rubber gasket perimeter grime & lower sill dust roll-off so panes read as real industrial frosted glass, never blown-out flat white!
    edge_d = np.minimum(np.minimum(u_df, 1.0 - u_df), np.minimum(v_df, 1.0 - v_df))
    gasket_vign = np.clip(edge_d / 0.16, 0.0, 1.0) ** 0.75
    sill_grime = np.clip((0.26 - v_df) / 0.26, 0.0, 1.0) ** 1.6 * (0.14 + df_frost * 0.08)
    border_mult = (0.68 + 0.32 * gasket_vign) * (1.0 - sill_grime)
    df_alb = np.stack([
        np.clip(sky_r * border_mult, 0.44, 0.90),
        np.clip(sky_g * border_mult, 0.48, 0.92),
        np.clip(sky_b * border_mult, 0.52, 0.95),
    ], axis=-1)
    df_em = np.stack([
        np.clip(sky_r * border_mult * 0.76, 0.32, 0.72),
        np.clip(sky_g * border_mult * 0.78, 0.36, 0.74),
        np.clip(sky_b * border_mult * 0.82, 0.40, 0.78),
    ], axis=-1)
    mats["glass_dock_frosted"] = make_pbr_mat(
        "mat_glass_dock_frosted",
        base_img=_make_image("tex_dock_frosted_alb", df_alb, "sRGB"),
        emissive_img=_make_image("tex_dock_frosted_em", df_em, "sRGB"),
        emissive_strength=0.80,
        normal_img=_make_image("tex_dock_frosted_norm", _height_to_normal(df_frost, 1.2), "Non-Color"),
        roughness=0.34,
        metallic=0.04,
        normal_strength=0.20,
        clearcoat=0.38,
        coat_roughness=0.24,
    )
    mats["glass_lidar"] = make_pbr_mat(
        "mat_glass_lidar",
        base_rgb=(0.016, 0.022, 0.030),
        roughness=0.04,
        metallic=0.14,
        clearcoat=1.0,
        coat_roughness=0.03,
        alpha=0.86,
    )
    mats["led_worklight"] = make_pbr_mat(
        "mat_led_worklight",
        base_rgb=(0.98, 0.96, 0.91),
        roughness=0.22,
        metallic=0.0,
        emissive_rgb=(0.98, 0.93, 0.84),
        emissive_strength=1.65,
    )
    # Restrained translucent polycarbonate industrial stack-light & indicator LED domes (<= 1.05, zero neon bloom!)
    mats["led_cyan"] = make_pbr_mat(
        "mat_led_cyan",
        base_rgb=(0.14, 0.64, 0.74),
        roughness=0.18,
        clearcoat=0.85,
        coat_roughness=0.12,
        emissive_rgb=(0.10, 0.58, 0.68),
        emissive_strength=0.92,
    )
    mats["led_green"] = make_pbr_mat(
        "mat_led_green",
        base_rgb=(0.08, 0.58, 0.26),
        roughness=0.16,
        clearcoat=0.88,
        coat_roughness=0.10,
        emissive_rgb=(0.07, 0.62, 0.28),
        emissive_strength=0.95,
    )
    mats["led_amber"] = make_pbr_mat(
        "mat_led_amber",
        base_rgb=(0.78, 0.44, 0.06),
        roughness=0.16,
        clearcoat=0.88,
        coat_roughness=0.10,
        emissive_rgb=(0.82, 0.44, 0.05),
        emissive_strength=0.98,
    )
    mats["led_red"] = make_pbr_mat(
        "mat_led_red",
        base_rgb=(0.66, 0.08, 0.06),
        roughness=0.16,
        clearcoat=0.88,
        coat_roughness=0.10,
        emissive_rgb=(0.72, 0.08, 0.06),
        emissive_strength=0.96,
    )
    # Inactive upper polycarbonate stack-light tiers (authentic tinted translucent ruby/amber dome, zero pastel glow blowout!)
    mats["led_amber_off"] = make_pbr_mat(
        "mat_led_amber_off",
        base_rgb=(0.56, 0.30, 0.04),
        roughness=0.15,
        metallic=0.04,
        clearcoat=0.90,
        coat_roughness=0.10,
        emissive_rgb=(0.48, 0.24, 0.03),
        emissive_strength=0.16,
    )
    mats["led_red_off"] = make_pbr_mat(
        "mat_led_red_off",
        base_rgb=(0.46, 0.05, 0.04),
        roughness=0.15,
        metallic=0.04,
        clearcoat=0.90,
        coat_roughness=0.10,
        emissive_rgb=(0.38, 0.04, 0.03),
        emissive_strength=0.14,
    )
    # Subtle physical AGV bumper safety LEDs (<= 0.82 emissive, zero blown-out neon bloom!)
    mats["agv_led_amber"] = make_pbr_mat(
        "mat_agv_led_amber",
        base_rgb=(0.82, 0.48, 0.08),
        roughness=0.20,
        clearcoat=0.75,
        emissive_rgb=(0.84, 0.46, 0.06),
        emissive_strength=0.78,
    )
    mats["agv_led_red"] = make_pbr_mat(
        "mat_agv_led_red",
        base_rgb=(0.68, 0.09, 0.07),
        roughness=0.20,
        clearcoat=0.75,
        emissive_rgb=(0.70, 0.09, 0.07),
        emissive_strength=0.76,
    )
    # Tactile Haas CNC control pendant keypad legends
    mats["cnc_keypad"] = make_pbr_mat(
        "mat_cnc_keypad",
        base_img=_build_cnc_keypad_image("tex_cnc_keypad"),
        roughness=0.46,
        metallic=0.06,
    )
    # Flexible braided stainless pneumatic & coolant hose material
    s_bh = 256
    yy_bh, xx_bh = np.mgrid[0:s_bh, 0:s_bh].astype(np.float32)
    bh_weave = (np.sin((xx_bh + yy_bh) * (2.0 * math.pi * 16.0 / s_bh)) * 0.5 + 0.5) * 0.52 + \
               (np.sin((xx_bh - yy_bh) * (2.0 * math.pi * 16.0 / s_bh)) * 0.5 + 0.5) * 0.48
    bh_grime = _fbm(s_bh, [6, 16], 431)
    bh_alb = np.stack([
        np.clip(0.32 + (bh_weave - 0.5) * 0.24 - bh_grime * 0.08, 0.14, 0.58),
        np.clip(0.33 + (bh_weave - 0.5) * 0.24 - bh_grime * 0.08, 0.15, 0.59),
        np.clip(0.35 + (bh_weave - 0.5) * 0.24 - bh_grime * 0.08, 0.16, 0.61),
    ], axis=-1)
    mats["braided_hose"] = make_pbr_mat(
        "mat_braided_hose",
        base_img=_make_image("tex_braided_hose_alb", bh_alb, "sRGB"),
        normal_img=_make_image("tex_braided_hose_norm", _height_to_normal(bh_weave, 2.6), "Non-Color"),
        roughness=0.38,
        metallic=0.78,
        normal_strength=0.55,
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
        emissive_strength=1.08,
        roughness=0.14,
        clearcoat=0.55,
        coat_roughness=0.10,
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
        emissive_strength=1.05,
        roughness=0.14,
        clearcoat=0.55,
        coat_roughness=0.10,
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
        emissive_strength=1.05,
        roughness=0.14,
        clearcoat=0.55,
        coat_roughness=0.10,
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

    # 14. Bright CNC-Milled 6061-T6 Machined Aluminum with Authentic Overlapping Circular CNC Face-Mill Stepover Marks
    s_ma = 256
    yy_ma, xx_ma = np.mgrid[0:s_ma, 0:s_ma].astype(np.float32)
    u_ma = xx_ma / float(s_ma)
    v_ma = yy_ma / float(s_ma)
    # 3 overlapping linear shell-mill stepover lanes along U (period=1.0) with sweeping cycloidal cutter arcs!
    lane_centers = (0.1667, 0.5000, 0.8333)
    cutter_r = 0.255
    mill_h = np.full((s_ma, s_ma), 0.50, dtype=np.float32)
    mill_aniso = np.zeros((s_ma, s_ma), dtype=np.float32)
    for li, vc in enumerate(lane_centers):
        dv = ((v_ma - vc + 0.5) % 1.0) - 0.5
        in_lane = np.abs(dv) < cutter_r
        chord = np.sqrt(np.maximum(0.0, cutter_r * cutter_r - dv * dv))
        # Sweeping circular cutter exit/entry phase along feed direction U (periodic integer harmonic = 24 steps/tile)
        phase_fwd = (u_ma - chord) * (2.0 * math.pi * 24.0) + li * 1.15
        phase_back = (u_ma + chord) * (2.0 * math.pi * 24.0) + li * 2.05
        arc_ridge = np.sin(phase_fwd) * 0.62 + np.sin(phase_fwd * 2.0) * 0.14 + np.sin(phase_back) * 0.24
        # Soft lane overlap shoulder fade so adjacent CNC passes intersect cleanly like a real 63mm face mill
        edge_fade = np.clip((cutter_r - np.abs(dv)) / 0.032, 0.0, 1.0)
        # Later lane cleanly overwrites earlier pass in the overlap region (just like physical stepover milling!)
        w_lane = edge_fade * edge_fade * (3.0 - 2.0 * edge_fade)
        lane_val = 0.50 + arc_ridge * 0.14 + (0.015 if (li % 2 == 0) else -0.015)
        mill_h = np.where(in_lane, mill_h * (1.0 - w_lane) + lane_val * w_lane, mill_h)
        # Tangent orientation angle modulates anisotropic specular roughness across each swept arc
        arc_ang = np.arctan2(dv, np.maximum(chord, 1e-4))
        aniso_val = np.cos(arc_ang * 2.0) * 0.5 + 0.5
        mill_aniso = np.where(in_lane, mill_aniso * (1.0 - w_lane) + aniso_val * w_lane, mill_aniso)
    ma_orm = np.stack([
        np.ones((s_ma, s_ma), dtype=np.float32),
        np.clip(0.16 + (1.0 - mill_aniso) * 0.060 + (mill_h - 0.5) * 0.045, 0.13, 0.26),
        np.full((s_ma, s_ma), 0.94, dtype=np.float32),
    ], axis=-1)
    mats["machined_alum"] = make_pbr_mat(
        "mat_machined_alum",
        base_rgb=(0.79, 0.81, 0.84),
        orm_img=_make_image("tex_machined_alum_orm", ma_orm, "Non-Color"),
        normal_img=_make_image("tex_machined_alum_norm", _height_to_normal(mill_h, 1.25), "Non-Color"),
        normal_strength=0.22,
    )
    # 14a. Bead-Blasted Anodized Aluminum (robot parallel-jaw gripper finger pads & actuator housings)
    mats["anodized_alum"] = make_pbr_mat(
        "mat_anodized_alum",
        base_rgb=(0.54, 0.58, 0.63),
        normal_img=st_nrm_img,
        roughness=0.28,
        metallic=0.88,
        normal_strength=0.16,
    )
    # 14a2. Festo Pneumatic Blue Tubing, Loc-Line Segmented Coolant Nozzles (Blue/Orange) & Corrugated Polyamide Dress-Pack
    mats["festo_blue"] = make_pbr_mat(
        "mat_festo_blue",
        base_rgb=(0.03, 0.28, 0.72),
        roughness=0.28,
        metallic=0.04,
        clearcoat=0.40,
        coat_roughness=0.22,
    )
    mats["locline_blue"] = make_pbr_mat(
        "mat_locline_blue",
        base_rgb=(0.025, 0.20, 0.64),
        roughness=0.44,
        metallic=0.04,
        clearcoat=0.08,
        coat_roughness=0.38,
    )
    mats["locline_orange"] = make_pbr_mat(
        "mat_locline_orange",
        base_rgb=(0.90, 0.28, 0.025),
        roughness=0.42,
        metallic=0.04,
        clearcoat=0.08,
        coat_roughness=0.36,
    )
    mats["polyamide_corrugated"] = make_pbr_mat(
        "mat_polyamide_corrugated",
        base_rgb=(0.045, 0.048, 0.054),
        normal_img=mats["rubber"].node_tree.nodes["Image Texture"].image,
        roughness=0.52,
        metallic=0.06,
        normal_strength=0.52,
        clearcoat=0.18,
        coat_roughness=0.40,
    )

    # 14b. Dedicated UV-Mapped Bright Satin Galvanized/Stainless Conveyor Roller Steel (#b2bac2, subtle axial brush streaks & faint bearing-end darkening)
    s_cr = 256
    yy_cr, xx_cr = np.mgrid[0:s_cr, 0:s_cr].astype(np.float32)
    u_len = xx_cr / float(s_cr)  # 0.0 and 1.0 = roller bearing ends!
    v_circ = yy_cr / float(s_cr)
    # Faint bearing-oil darkening strictly confined to outer 8% roller ends (never darkening the barrel!)
    end_grime = np.clip((0.085 - np.minimum(u_len, 1.0 - u_len)) / 0.085, 0.0, 1.0) ** 1.5
    # Polished manifold slide band along the middle of the roller
    center_wear = np.exp(-(((u_len - 0.50) / 0.30) ** 2))
    # Subtle axial brush streaks + fine circumferential turning marks
    axial_streaks = (np.sin(v_circ * math.pi * 48.0) * 0.018 + (_tile_noise(s_cr, 32, 653) - 0.5) * 0.055)
    lathe_rings = np.sin(u_len * math.pi * 56.0) * 0.014
    patina_mottle = _fbm(s_cr, [4, 12, 24], 661)
    cr_alb = np.stack([
        np.clip(0.70 + center_wear * 0.11 + axial_streaks + lathe_rings + (patina_mottle - 0.5) * 0.07 - end_grime * 0.24, 0.40, 0.88),
        np.clip(0.73 + center_wear * 0.11 + axial_streaks + lathe_rings + (patina_mottle - 0.5) * 0.07 - end_grime * 0.25, 0.42, 0.90),
        np.clip(0.76 + center_wear * 0.10 + axial_streaks + lathe_rings + (patina_mottle - 0.5) * 0.06 - end_grime * 0.26, 0.44, 0.92),
    ], axis=-1)
    cr_orm = np.stack([
        np.clip(1.0 - end_grime * 0.22, 0.74, 1.0),
        np.clip(0.24 - center_wear * 0.04 + (patina_mottle - 0.5) * 0.08 + end_grime * 0.20, 0.18, 0.48),
        np.clip(0.88 - end_grime * 0.18 - (patina_mottle - 0.5) * 0.05, 0.66, 0.92),
    ], axis=-1)
    cr_h = np.clip(0.5 + axial_streaks * 2.4 + lathe_rings * 2.2 + (patina_mottle - 0.5) * 0.14 - end_grime * 0.12, 0.0, 1.0)
    mats["conv_roller"] = make_pbr_mat(
        "mat_conv_roller",
        base_img=_make_image("tex_conv_roller_alb", cr_alb, "sRGB"),
        orm_img=_make_image("tex_conv_roller_orm", cr_orm, "Non-Color"),
        normal_img=_make_image("tex_conv_roller_norm", _height_to_normal(cr_h, 1.25), "Non-Color"),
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

    # 18. Weathered Galvanized Painted Steel for Real 3D Stepped Dock Door Slats
    # Mapped across full door span (u=0..1 width z=[-1.61..+1.61], v=0..1 height y=[0.06..3.66]):
    # lower 3 panels carry road-splash grime + forklift/pallet scuffs; vertical roller-hinge columns carry grease streaks!
    s_dd = 512
    dd_img = np.zeros((s_dd, s_dd, 3), dtype=np.float32)
    dd_grime = _fbm(s_dd, [3, 8, 20, 42], 883)
    dd_streaks = _fbm(s_dd, [4, 12, 28], 889)
    dd_scratch_n = _fbm(s_dd, [10, 26, 64], 897)
    yy_dd, xx_dd = np.mgrid[0:s_dd, 0:s_dd].astype(np.float32)
    u_dd = xx_dd / float(s_dd)
    v_dd = yy_dd / float(s_dd)  # v=0 bottom of panel 1 -> v=1 top of panel 8

    # Base weathered painted galvanized sheet steel with subtle panel-to-panel oxidation variation
    panel_band = np.floor(np.clip(v_dd * 8.0, 0.0, 7.99))
    panel_tint = ((panel_band * 37.0) % 5.0 - 2.0) * 0.014
    scuff_dirt = np.clip((dd_grime - 0.42) * 1.65, 0.0, 1.0) * 0.14 + (dd_streaks - 0.5) * 0.055

    # Progressive lower-panel road-splash, soot & grime across bottom 3 panels (v in [0.0, 0.39])
    low3_mask = np.clip((0.40 - v_dd) / 0.40, 0.0, 1.0) ** 1.35
    bot_splash = np.clip((0.15 - v_dd) / 0.15, 0.0, 1.0) ** 1.5
    lower_grime = low3_mask * (0.14 + 0.18 * dd_grime) + bot_splash * (0.14 + 0.12 * dd_streaks)

    # Horizontal forklift tine scrapes & rubber bumper scuffs across bottom 3 panels (v in [0.04, 0.38])
    fork_dark = np.zeros((s_dd, s_dd), dtype=np.float32)
    fork_bare = np.zeros((s_dd, s_dd), dtype=np.float32)
    for (sv, sh_h, su0, su1, is_bare) in (
        (0.085, 0.018, 0.08, 0.44, False),
        (0.115, 0.010, 0.52, 0.88, True),
        (0.165, 0.022, 0.24, 0.72, False),
        (0.215, 0.008, 0.14, 0.58, True),
        (0.265, 0.019, 0.42, 0.86, False),
        (0.325, 0.014, 0.10, 0.46, False),
        (0.352, 0.009, 0.56, 0.90, True),
    ):
        band_v = np.exp(-(((v_dd - sv) / sh_h) ** 2))
        band_u = np.clip((u_dd - su0) / 0.04, 0.0, 1.0) * np.clip((su1 - u_dd) / 0.04, 0.0, 1.0)
        sc = band_v * band_u * np.clip((dd_scratch_n - 0.34) * 2.2, 0.0, 1.0)
        if is_bare:
            fork_bare = np.maximum(fork_bare, sc)
        else:
            fork_dark = np.maximum(fork_dark, sc)

    # Vertical dark grease/oil drip streaks under the 5 vertical roller-hinge stile columns & horizontal seam drip lines
    hinge_grease = np.zeros((s_dd, s_dd), dtype=np.float32)
    for hu in (0.024, 0.214, 0.500, 0.786, 0.976):
        col_w = np.exp(-(((u_dd - hu) / 0.015) ** 2))
        col_wide = np.exp(-(((u_dd - hu) / 0.036) ** 2))
        # Concentrated drips dripping downward just below each horizontal panel seam (pi/8)
        seam_drip = np.zeros((s_dd, s_dd), dtype=np.float32)
        for pi_s in range(1, 8):
            sv_s = pi_s / 8.0
            below = np.where(v_dd <= sv_s, np.exp(-((sv_s - v_dd) / 0.055)), 0.0)
            seam_drip = np.maximum(seam_drip, below)
        hinge_grease = np.maximum(
            hinge_grease,
            col_w * (0.28 + 0.58 * seam_drip) * (0.65 + 0.55 * dd_streaks)
            + col_wide * (0.14 + 0.24 * low3_mask) * dd_grime,
        )
    # Subtle horizontal seam dust traps at every panel joint
    seam_phase = np.abs((v_dd * 8.0) - np.round(v_dd * 8.0))
    seam_dust = np.exp(-((seam_phase / 0.055) ** 2)) * (0.08 + 0.14 * low3_mask)

    base_val = np.clip(0.67 + panel_tint - scuff_dirt * 0.78 - lower_grime * 1.15 - fork_dark * 0.28 - hinge_grease * 0.34 - seam_dust + fork_bare * 0.18, 0.14, 0.78)
    # Warm earthy grime tint on bottom panels + cool dark oil on hinge streaks
    warm_dirt = np.clip(lower_grime * 0.85 + seam_dust * 0.5, 0.0, 0.45)
    dd_img[:, :, 0] = np.clip(base_val * (0.99 + warm_dirt * 0.08) + fork_bare * 0.04, 0.10, 0.82)
    dd_img[:, :, 1] = np.clip(base_val * (0.97 + warm_dirt * 0.02) + fork_bare * 0.05, 0.10, 0.82)
    dd_img[:, :, 2] = np.clip(base_val * (0.93 - warm_dirt * 0.10) + fork_bare * 0.07, 0.09, 0.84)

    dd_h = np.clip(0.50 + (dd_grime - 0.5) * 0.22 + (dd_streaks - 0.5) * 0.12 - fork_dark * 0.18 - fork_bare * 0.28 - hinge_grease * 0.08, 0.16, 0.82)
    # Compact 256x256 ORM map: greasy drips satin (0.34), dusty lower grime matte (0.82), bare-metal forklift scrapes metallic (0.76)
    idx_dd2 = np.linspace(0, s_dd - 1, 256).astype(np.int32)
    lg_2 = lower_grime[np.ix_(idx_dd2, idx_dd2)]
    hg_2 = hinge_grease[np.ix_(idx_dd2, idx_dd2)]
    fd_2 = fork_dark[np.ix_(idx_dd2, idx_dd2)]
    fb_2 = fork_bare[np.ix_(idx_dd2, idx_dd2)]
    dd_orm = np.stack([
        np.clip(1.0 - lg_2 * 0.45 - hg_2 * 0.35, 0.62, 1.0),
        np.clip(0.54 + lg_2 * 0.32 + fd_2 * 0.24 - hg_2 * 0.22 - fb_2 * 0.28, 0.24, 0.88),
        np.clip(0.32 - lg_2 * 0.18 - fd_2 * 0.20 + fb_2 * 0.48, 0.08, 0.82),
    ], axis=-1)
    mats["dock_door_galv"] = make_pbr_mat(
        "mat_dock_door_galv",
        base_img=_make_image("tex_dock_door_alb", dd_img, "sRGB"),
        orm_img=_make_image("tex_dock_door_orm", dd_orm, "Non-Color"),
        normal_img=_make_image("tex_dock_door_norm", _height_to_normal(dd_h, 1.15), "Non-Color"),
        normal_strength=0.28,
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
                        if n.x < 0:
                            u = 1.0 - u
                    elif ay >= ax and ay >= az:
                        u = (co.x - (cx - sx * 0.5)) / max(sx, 1e-5)
                        v = (co.z - (cz - sz * 0.5)) / max(sz, 1e-5)
                        if n.y > 0:
                            u = 1.0 - u
                    else:
                        u = (co.x - (cx - sx * 0.5)) / max(sx, 1e-5)
                        v = (co.y - (cy - sy * 0.5)) / max(sy, 1e-5)
                        if n.z < 0:
                            u = 1.0 - u
                    loop[uv_layer].uv = (u, v)
                elif uv_mode == "dock_door":
                    # Full-door planar UVs (u across door width z=[-1.61..+1.61], v across height y=[0.06..3.66])
                    u = max(0.0, min(1.0, (-co.y + 1.61) / 3.22))
                    v = max(0.0, min(1.0, (co.z - 0.06) / 3.60))
                    loop[uv_layer].uv = (u, v)
                elif uv_mode == "cyl_len" and local_extents is not None:
                    # Cylindrical UV along local Z length (u in [0,1] from end to end, v around circumference)
                    cx, cy, cz, sx, sy, sz = local_extents
                    u = (co.z - (cz - sz * 0.5)) / max(sz, 1e-5)
                    v = (math.atan2(co.y - cy, co.x - cx) / (2.0 * math.pi)) + 0.5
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
                rx=0.0, ry=0.0, rz=0.0, uv_mode="box", uv_scale=1.25, z_cuts=0):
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
        if z_cuts > 0:
            # Horizontal bisect rings along Blender Z (height) for smooth Cycles vertex-color AO falloff
            for ci in range(1, z_cuts + 1):
                zt = -sy * 0.5 + sy * (ci / float(z_cuts + 1))
                bmesh.ops.bisect_plane(
                    tmp,
                    geom=list(tmp.verts) + list(tmp.edges) + list(tmp.faces),
                    plane_co=(0.0, 0.0, zt),
                    plane_no=(0.0, 0.0, 1.0),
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
                bevel=0.005, rx=0.0, ry=0.0, rz=0.0, uv_scale=1.5, uv_mode="box", rings=1):
        """Add a vertical (glTF Y-axis) cylinder/cone with beveled end-caps and optional axial rings for Cycles AO."""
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
        if rings > 1:
            for ri in range(1, rings):
                zt = -height * 0.5 + height * (ri / float(rings))
                bmesh.ops.bisect_plane(
                    tmp,
                    geom=list(tmp.verts) + list(tmp.edges) + list(tmp.faces),
                    plane_co=(0.0, 0.0, zt),
                    plane_no=(0.0, 0.0, 1.0),
                )
        rot_m = Euler((rx, -rz, ry), "XYZ").to_matrix().to_4x4()
        loc_v = g2b(gx, gy, gz)
        r_max = max(r_bot, r_top) * 2.0
        local_ext = (0.0, 0.0, 0.0, r_max, r_max, height) if uv_mode != "box" else None
        self._merge_tmp(tmp, self._slot(mat_key), rot_m, loc_v, uv_mode, uv_scale, local_ext, smooth=True)
        tmp.free()

    def add_pvc_strip(self, gx, y_top, gz, width_z, length_y, thickness_x=0.004,
                      bend_bottom_x=0.0, bend_zone=0.045, mat_key="pvc_curtain", segs_y=9):
        """Sculpts a clean single-sheet vertical gravity-hanging ribbed PVC curtain strip with smooth straight bottom hem."""
        tmp = bmesh.new()
        tmp_uv = tmp.loops.layers.uv.new("UVMap")
        hz = width_z * 0.5
        # Single smooth ribbon sheet (double-sided translucent vinyl, eliminating 4-layer transparent self-overdraw!)
        rows = []
        for i in range(segs_y + 1):
            frac = i / float(segs_y)  # 0 at top clamp, 1 at bottom hem
            dist_from_top = frac * length_y
            dist_from_bot = (1.0 - frac) * length_y
            # Strictly vertical under gravity until bottom bend_zone (~4cm), then subtle smooth catenary drape
            if dist_from_bot < bend_zone and abs(bend_bottom_x) > 1e-5:
                t = (bend_zone - dist_from_bot) / max(bend_zone, 1e-5)
                dx = bend_bottom_x * (t * t)
            else:
                dx = 0.0
            py = y_top - dist_from_top
            px = gx + dx
            v_l = tmp.verts.new(g2b(px, py, gz - hz))
            v_r = tmp.verts.new(g2b(px, py, gz + hz))
            rows.append((v_l, v_r, 1.0 - frac))

        for i in range(segs_y):
            fl0, fr0, v0 = rows[i]
            fl1, fr1, v1 = rows[i + 1]
            f1 = tmp.faces.new((fl0, fr0, fr1, fl1))
            for lp, uv in zip(f1.loops, ((0.0, v0), (1.0, v0), (1.0, v1), (0.0, v1))):
                lp[tmp_uv].uv = uv

        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
        slot = self._slot(mat_key)
        vmap = {v: self.bm.verts.new(v.co) for v in tmp.verts}
        for f in tmp.faces:
            try:
                nf = self.bm.faces.new([vmap[v] for v in f.verts])
            except ValueError:
                continue
            nf.material_index = slot
            nf.smooth = True
            for l_src, l_dst in zip(f.loops, nf.loops):
                l_dst[self.uv_layer].uv = l_src[tmp_uv].uv
        tmp.free()

    def add_swarf_curl(self, gx, gy, gz, radius=0.0085, pitch=0.011, turns=1.45,
                       ribbon_w=0.0042, yaw=0.0, tilt=0.0, roll=0.0, mat_key="machined_alum", segs=8):
        """Builds a real 3D discrete coiled/helical metallic aluminum machining swarf curl ribbon."""
        tmp = bmesh.new()
        rot_m = Euler((tilt, roll, yaw), "XYZ").to_matrix().to_4x4()
        loc_v = g2b(gx, gy, gz)
        rows = []
        total_ang = turns * 2.0 * math.pi
        for i in range(segs + 1):
            t = i / float(segs)
            ang = t * total_ang
            # Taper ribbon slightly at start/end like a real sheared milling chip
            w_loc = ribbon_w * (0.45 + 0.55 * math.sin(t * math.pi))
            r_loc = radius * (0.82 + 0.36 * t)
            x_c = (t - 0.5) * pitch * turns
            y_c = math.cos(ang) * r_loc
            z_c = math.sin(ang) * r_loc
            # Twist ribbon slightly so specular highlights glint at varied angles
            v_a = tmp.verts.new((x_c - w_loc * 0.5, y_c, z_c))
            v_b = tmp.verts.new((x_c + w_loc * 0.5, y_c * 0.90, z_c * 0.90 + w_loc * 0.35))
            rows.append((v_a, v_b))
        for i in range(segs):
            a0, b0 = rows[i]
            a1, b1 = rows[i + 1]
            # Double-sided tiny metallic curl ribbon so it catches light from every camera angle
            tmp.faces.new((a0, b0, b1, a1))
        bmesh.ops.transform(tmp, matrix=Matrix.Translation(loc_v) @ rot_m, verts=tmp.verts)
        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
        slot = self._slot(mat_key)
        vmap = {v: self.bm.verts.new(v.co) for v in tmp.verts}
        for f in tmp.faces:
            try:
                nf = self.bm.faces.new([vmap[v] for v in f.verts])
            except ValueError:
                continue
            nf.material_index = slot
            nf.smooth = False
            for l_dst in nf.loops:
                l_dst[self.uv_layer].uv = (0.5, 0.5)
        tmp.free()

    def add_pressure_gauge(self, gx, gy, gz, radius=0.048, tilt_rx=0.0):
        """Adds a realistic circular stainless Bourdon pressure gauge with crisp recessed white dial & clear curved glass dome facing +Z."""
        # Machined brushed-stainless cylindrical casing + recessed dark perimeter bezel collar (behind dial, zero occlusion!)
        self.add_cyl(gx, gy, gz, radius, radius, 0.030, "stainless", segs=20, bevel=0.004, rx=math.pi * 0.5 + tilt_rx)
        self.add_cyl(gx, gy, gz + 0.011, radius * 1.04, radius * 1.00, 0.010, "cast_iron", segs=20, bevel=0.002, rx=math.pi * 0.5 + tilt_rx)
        # Circular analog white dial face placed cleanly in front of casing with [0,1] disc UVs (NO square card, NO occlusion!)
        tmp = bmesh.new()
        bmesh.ops.create_cone(tmp, cap_ends=True, cap_tris=False, segments=20, radius1=radius * 0.89, radius2=radius * 0.89, depth=0.003)
        tmp.faces.ensure_lookup_table()
        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
        tmp_uv = tmp.loops.layers.uv.new("UVMap")
        for f in tmp.faces:
            for loop in f.loops:
                co = loop.vert.co
                u = (co.x / max(radius * 1.78, 1e-5)) + 0.5
                v = 1.0 - ((co.y / max(radius * 1.78, 1e-5)) + 0.5)
                loop[tmp_uv].uv = (u, v)
        rot_m = Euler((math.pi * 0.5 + tilt_rx, 0.0, 0.0), "XYZ").to_matrix().to_4x4()
        loc_v = g2b(gx, gy, gz + 0.018)
        bmesh.ops.transform(tmp, matrix=Matrix.Translation(loc_v) @ rot_m, verts=tmp.verts)
        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
        slot = self._slot("gauge_analog")
        vmap = {v: self.bm.verts.new(v.co) for v in tmp.verts}
        for f in tmp.faces:
            try:
                nf = self.bm.faces.new([vmap[v] for v in f.verts])
            except ValueError:
                continue
            nf.material_index = slot
            nf.smooth = False
            for l_src, l_dst in zip(f.loops, nf.loops):
                l_dst[self.uv_layer].uv = l_src[tmp_uv].uv
        tmp.free()
        # Subtle curved crystal-clear protective glass lens dome catching overhead specular reflection!
        self.add_cyl(gx, gy, gz + 0.022, radius * 0.88, radius * 0.54, 0.004, "glass_gauge", segs=16, bevel=0.001, rx=math.pi * 0.5 + tilt_rx)
        # Bottom brass NPT stem fitting threading into the copper manifold
        self.add_cyl(gx, gy - radius - 0.014, gz - 0.004, 0.013, 0.013, 0.032, "brass", segs=6, bevel=0.002)

    def add_compression_latch(self, gx, gy, gz, facing="z_pos"):
        """Sculpted 3D stainless Southco-style compression latch (micro-beveled stainless bezel + recessed dark grip lever + chrome lock barrel)."""
        if facing == "z_pos":
            self.add_box(gx, gy, gz, 0.036, 0.094, 0.014, "stainless", bevel=0.004, segments=2)
            self.add_box(gx, gy, gz + 0.008, 0.026, 0.078, 0.008, "cast_iron", bevel=0.002, segments=1)
            self.add_cyl(gx, gy + 0.020, gz + 0.013, 0.009, 0.009, 0.009, "chrome", segs=12, rx=math.pi * 0.5, bevel=0.002)
            self.add_box(gx, gy - 0.014, gz + 0.015, 0.017, 0.044, 0.011, "stainless", bevel=0.003, segments=2)
            self.add_box(gx, gy - 0.033, gz + 0.022, 0.024, 0.014, 0.012, "chrome", bevel=0.002, segments=1)
        elif facing == "x_neg":
            self.add_box(gx, gy, gz, 0.014, 0.094, 0.036, "stainless", bevel=0.004, segments=2)
            self.add_box(gx - 0.008, gy, gz, 0.008, 0.078, 0.026, "cast_iron", bevel=0.002, segments=1)
            self.add_cyl(gx - 0.013, gy + 0.020, gz, 0.009, 0.009, 0.009, "chrome", segs=12, rz=math.pi * 0.5, bevel=0.002)
            self.add_box(gx - 0.015, gy - 0.014, gz, 0.011, 0.044, 0.017, "stainless", bevel=0.003, segments=2)
            self.add_box(gx - 0.022, gy - 0.033, gz, 0.012, 0.014, 0.024, "chrome", bevel=0.002, segments=1)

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

    def add_corrugated_conduit(self, points_gltf, radius=0.018, rib_amp=0.0040, rib_pitch=0.022,
                               mat_key="polyamide_corrugated", segs=7, uv_scale=4.0):
        """Sweeps a realistic ribbed accordion corrugated polyamide robotic dress-pack conduit along 3D glTF points."""
        if len(points_gltf) < 2:
            return
        ctrl = [g2b(*p) for p in points_gltf]
        # Catmull-Rom smooth oversampling along control polyline for organic U-loops
        dense = []
        n_ctrl = len(ctrl)
        sub_per_seg = 6
        for i in range(n_ctrl - 1):
            p0 = ctrl[max(0, i - 1)]
            p1 = ctrl[i]
            p2 = ctrl[i + 1]
            p3 = ctrl[min(n_ctrl - 1, i + 2)]
            for s in range(sub_per_seg):
                t = s / float(sub_per_seg)
                t2 = t * t
                t3 = t2 * t
                pt = 0.5 * (
                    (2.0 * p1)
                    + (-p0 + p2) * t
                    + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                    + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
                )
                dense.append(pt)
        dense.append(ctrl[-1])

        # Arc-length resample at exact half-rib spacing so accordion ridges stay physically uniform
        cum = [0.0]
        for i in range(1, len(dense)):
            cum.append(cum[-1] + (dense[i] - dense[i - 1]).length)
        total_len = cum[-1]
        if total_len < 1e-4:
            return
        step = max(0.005, rib_pitch * 0.5)
        num_steps = max(4, int(round(total_len / step)))
        # Keep even count so ends sit cleanly at collars
        if num_steps % 2 != 0:
            num_steps += 1
        samples = []
        di = 0
        for k in range(num_steps + 1):
            target = (k / float(num_steps)) * total_len
            while di < len(cum) - 2 and cum[di + 1] < target:
                di += 1
            seg_len = max(cum[di + 1] - cum[di], 1e-6)
            frac = max(0.0, min(1.0, (target - cum[di]) / seg_len))
            samples.append(dense[di].lerp(dense[di + 1], frac))

        tmp = bmesh.new()
        rings = []
        prev_up = Vector((0, 0, 1))
        for i, p in enumerate(samples):
            if i == 0:
                tang = (samples[1] - samples[0]).normalized()
            elif i == len(samples) - 1:
                tang = (samples[-1] - samples[-2]).normalized()
            else:
                tang = (samples[i + 1] - samples[i - 1]).normalized()
            if abs(tang.dot(prev_up)) > 0.94:
                prev_up = Vector((1, 0, 0))
            side = tang.cross(prev_up).normalized()
            up = side.cross(tang).normalized()
            prev_up = up
            # Alternating corrugated accordion crest/trough radii
            if i == 0 or i == len(samples) - 1:
                r_loc = radius * 0.96
            elif i % 2 == 1:
                r_loc = radius + rib_amp
            else:
                r_loc = max(0.004, radius - rib_amp * 0.65)
            ring = []
            for k in range(segs):
                a = 2.0 * math.pi * k / segs
                v = p + (side * math.cos(a) + up * math.sin(a)) * r_loc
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

    def add_servo_endcap(self, gx, gy, gz, radius, depth=0.028, axis="x", side=1.0, bolt_count=8,
                         mat_cap="cast_iron", mat_ring="stainless", mat_bolt="chrome"):
        """Machined circular robot servo-motor end-cap with beveled housing seam groove and 8 hex socket-head flange bolts."""
        if axis == "x":
            rx, ry, rz = 0.0, 0.0, math.pi * 0.5
        elif axis == "z":
            rx, ry, rz = math.pi * 0.5, 0.0, 0.0
        else:
            rx, ry, rz = 0.0, 0.0, 0.0

        def _off(dist):
            if axis == "x":
                return (gx + side * dist, gy, gz)
            if axis == "z":
                return (gx, gy, gz + side * dist)
            return (gx, gy + side * dist, gz)

        # Outer beveled servo housing flange rim + dark recessed housing seam groove + raised machined cap plate
        ox, oy, oz = _off(depth * 0.12)
        self.add_cyl(ox, oy, oz, radius * 1.03, radius * 1.00, depth * 0.56, mat_cap, segs=12, bevel=min(0.004, radius * 0.06), rx=rx, ry=ry, rz=rz)
        sx, sy, sz = _off(depth * 0.44)
        self.add_cyl(sx, sy, sz, radius * 0.90, radius * 0.90, depth * 0.14, "sheet_charcoal", segs=12, bevel=0.0, rx=rx, ry=ry, rz=rz)
        cx, cy, cz = _off(depth * 0.62)
        self.add_cyl(cx, cy, cz, radius * 0.84, radius * 0.80, depth * 0.46, mat_ring, segs=12, bevel=min(0.0035, radius * 0.05), rx=rx, ry=ry, rz=rz)
        px, py, pz = _off(depth * 0.90)
        self.add_cyl(px, py, pz, radius * 0.28, radius * 0.25, depth * 0.24, mat_cap, segs=10, bevel=0.0, rx=rx, ry=ry, rz=rz)

        # 8 Hex socket-head flange bolts evenly spaced on the bolt circle
        bolt_r = radius * 0.68
        head_r = max(0.0038, min(0.0075, radius * 0.088))
        head_h = max(0.005, depth * 0.28)
        for bi in range(bolt_count):
            ang = 2.0 * math.pi * bi / float(bolt_count) + math.pi / float(bolt_count)
            ca, sa = math.cos(ang) * bolt_r, math.sin(ang) * bolt_r
            bx_o, by_o, bz_o = _off(depth * 0.92)
            if axis == "x":
                bx, by, bz = bx_o, gy + ca, gz + sa
            elif axis == "z":
                bx, by, bz = gx + ca, gy + sa, bz_o
            else:
                bx, by, bz = gx + ca, by_o, gz + sa
            self.add_cyl(bx, by, bz, head_r, head_r, head_h, mat_bolt, segs=6, bevel=0.0, rx=rx, ry=ry, rz=rz)

    def add_gusset_bracket(self, gx, gy, gz, leg_a, leg_b, thickness, plane="xy",
                           sign_a=1.0, sign_b=1.0, mat_key="safety_yellow", bevel=0.002):
        """Builds a welded 45-degree triangular corner gusset bracket plate in glTF coordinates."""
        tmp = bmesh.new()
        ht = thickness * 0.5
        if plane == "xy":
            pts2 = [(0.0, 0.0), (sign_a * leg_a, 0.0), (0.0, sign_b * leg_b)]
            front = [tmp.verts.new(g2b(gx + x, gy + y, gz + ht)) for x, y in pts2]
            back = [tmp.verts.new(g2b(gx + x, gy + y, gz - ht)) for x, y in pts2]
        elif plane == "yz":
            pts2 = [(0.0, 0.0), (sign_a * leg_a, 0.0), (0.0, sign_b * leg_b)]
            front = [tmp.verts.new(g2b(gx + ht, gy + y, gz + z)) for y, z in pts2]
            back = [tmp.verts.new(g2b(gx - ht, gy + y, gz + z)) for y, z in pts2]
        else:
            pts2 = [(0.0, 0.0), (sign_a * leg_a, 0.0), (0.0, sign_b * leg_b)]
            front = [tmp.verts.new(g2b(gx + x, gy + ht, gz + z)) for x, z in pts2]
            back = [tmp.verts.new(g2b(gx + x, gy - ht, gz + z)) for x, z in pts2]
        tmp.faces.new(front)
        tmp.faces.new(list(reversed(back)))
        for k in range(3):
            kn = (k + 1) % 3
            tmp.faces.new((front[k], front[kn], back[kn], back[k]))
        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
        if bevel > 0.0:
            b_amt = min(bevel, thickness * 0.30, leg_a * 0.14, leg_b * 0.14)
            if b_amt > 1e-4:
                bmesh.ops.bevel(tmp, geom=list(tmp.edges), offset=b_amt, segments=1, affect="EDGES", clamp_overlap=True)
        self._merge_tmp(tmp, self._slot(mat_key), Matrix.Identity(4), Vector((0, 0, 0)), "box", 1.5, None, smooth=False)
        tmp.free()

    def add_locline_nozzle(self, points_gltf, base_r=0.011, tip_r=0.0072):
        """Sculpts an articulated CNC Loc-Line segmented ball-and-socket blue coolant hose with brass NPT collar and orange jet tip."""
        if len(points_gltf) < 2:
            return
        pts = [Vector(p) for p in points_gltf]
        # Brass NPT swivel collar at manifold root
        d0 = (pts[1] - pts[0]).normalized()
        rot0 = Vector((0, 0, 1)).rotation_difference(Vector((d0.x, -d0.z, d0.y))).to_matrix().to_4x4()

        def _add_seg_cone(p_a, p_b, r1, r2, mat_k, segs=10):
            va = g2b(p_a.x, p_a.y, p_a.z)
            vb = g2b(p_b.x, p_b.y, p_b.z)
            vec = vb - va
            ln = vec.length
            if ln < 1e-4:
                return
            mid = (va + vb) * 0.5
            q = Vector((0, 0, 1)).rotation_difference(vec.normalized())
            tmp = bmesh.new()
            bmesh.ops.create_cone(tmp, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=ln)
            self._merge_tmp(tmp, self._slot(mat_k), q.to_matrix().to_4x4(), mid, "box", 3.0, None, smooth=True)
            tmp.free()

        # Brass hex mounting fitting
        p_brass_end = pts[0] + d0 * 0.018
        _add_seg_cone(pts[0], p_brass_end, base_r * 1.12, base_r * 1.12, "brass", segs=6)

        # Sample 6 articulated blue Loc-Line ball-and-socket segments + final orange flared nozzle tip
        seg_pts = [p_brass_end]
        for i in range(1, len(pts)):
            seg_pts.append(pts[i])
        # Interpolate evenly to 7 waypoints (6 blue links + 1 orange jet tip)
        cum = [0.0]
        for i in range(1, len(seg_pts)):
            cum.append(cum[-1] + (seg_pts[i] - seg_pts[i - 1]).length)
        tot = max(cum[-1], 1e-4)
        n_links = 7
        wp = []
        di = 0
        for k in range(n_links + 1):
            t_len = (k / float(n_links)) * tot
            while di < len(cum) - 2 and cum[di + 1] < t_len:
                di += 1
            frac = max(0.0, min(1.0, (t_len - cum[di]) / max(cum[di + 1] - cum[di], 1e-6)))
            wp.append(seg_pts[di].lerp(seg_pts[di + 1], frac))

        for k in range(n_links):
            pa, pb = wp[k], wp[k + 1]
            r_start = base_r * (1.0 - (k / float(n_links)) * 0.25)
            r_end = base_r * (1.0 - ((k + 1) / float(n_links)) * 0.25)
            if k < n_links - 1:
                # Blue Loc-Line ball-and-socket segment: flared socket bell -> narrow neck -> ball collar
                p_mid = pa.lerp(pb, 0.62)
                _add_seg_cone(pa, p_mid, r_start * 1.16, r_start * 0.78, "locline_blue", segs=10)
                _add_seg_cone(p_mid, pb, r_start * 0.78, r_end * 1.12, "locline_blue", segs=10)
            else:
                # Bright orange Loc-Line tapered coolant jet tip aimed squarely at cutting zone!
                p_tip = pa.lerp(pb, 0.45)
                _add_seg_cone(pa, p_tip, r_start * 1.14, tip_r * 1.05, "locline_orange", segs=10)
                _add_seg_cone(p_tip, pb, tip_r * 1.05, tip_r * 0.56, "locline_orange", segs=10)

    def add_safety_interlock_switch(self, gx, gy, gz, facing_z=1.0):
        """Yellow industrial door-interlock safety switch with stainless key tongue slot, M12 gland & red/green status LEDs."""
        s = 1.0 if facing_z >= 0 else -1.0
        # Mounting bracket plate + chamfered safety-yellow NEMA interlock body
        self.add_box(gx, gy, gz, 0.056, 0.135, 0.048, "safety_yellow", bevel=0.005, segments=2)
        # Black actuator head cap on top + stainless door tongue key slot
        self.add_box(gx, gy + 0.082, gz, 0.054, 0.038, 0.048, "sheet_charcoal", bevel=0.004, segments=1)
        self.add_box(gx - 0.028, gy + 0.082, gz, 0.022, 0.012, 0.026, "stainless", bevel=0.002, segments=1)
        # Front diagnostic face bezel with green (locked/safe) and red (interlock trip) status LED lenses!
        self.add_box(gx, gy + 0.006, gz + s * 0.026, 0.040, 0.068, 0.006, "cast_iron", bevel=0.002, segments=1)
        self.add_cyl(gx - 0.009, gy + 0.022, gz + s * 0.030, 0.0065, 0.0065, 0.006, "led_green", segs=10, rx=math.pi * 0.5)
        self.add_cyl(gx + 0.009, gy + 0.022, gz + s * 0.030, 0.0065, 0.0065, 0.006, "led_red_off", segs=10, rx=math.pi * 0.5)
        # 4 Tiny stainless cover screws + bottom chrome M12 cable gland + armored conduit drop
        for dx_s in (-0.018, 0.018):
            for dy_s in (-0.048, 0.046):
                self.add_cyl(gx + dx_s, gy + dy_s, gz + s * 0.026, 0.0032, 0.0032, 0.004, "chrome", segs=6, rx=math.pi * 0.5)
        self.add_cyl(gx, gy - 0.082, gz, 0.010, 0.010, 0.026, "chrome", segs=8)
        self.add_cyl(gx, gy - 0.140, gz, 0.007, 0.007, 0.095, "rubber", segs=8)

    def _merge_tmp(self, tmp, slot, rot_m, loc_v, uv_mode, uv_scale, local_extents, smooth):
        # Compute local UVs before moving if panel/carton
        tmp.faces.ensure_lookup_table()
        bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
        tmp_uv = tmp.loops.layers.uv.new("UVMap")
        if uv_mode in ("panel_z", "panel_x", "carton", "cyl_len") and local_extents is not None:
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
                    elif uv_mode == "cyl_len":
                        u = (co.z - (cz - sz * 0.5)) / max(sz, 1e-5)
                        v = (math.atan2(co.y - cy, co.x - cx) / (2.0 * math.pi)) + 0.5
                        loop[tmp_uv].uv = (u, v)
                    else:
                        if ax >= ay and ax >= az:
                            u = (co.y - (cy - sy * 0.5)) / max(sy, 1e-5)
                            v = (co.z - (cz - sz * 0.5)) / max(sz, 1e-5)
                            if n.x < 0:
                                u = 1.0 - u
                        elif ay >= ax and ay >= az:
                            u = (co.x - (cx - sx * 0.5)) / max(sx, 1e-5)
                            v = (co.z - (cz - sz * 0.5)) / max(sz, 1e-5)
                            if n.y > 0:
                                u = 1.0 - u
                        else:
                            u = (co.x - (cx - sx * 0.5)) / max(sx, 1e-5)
                            v = (co.y - (cy - sy * 0.5)) / max(sy, 1e-5)
                            if n.z < 0:
                                u = 1.0 - u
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
            if uv_mode in ("panel_z", "panel_x", "carton", "cyl_len"):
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
    """Adds authentic compact 3-tier industrial Andon stack light tower (translucent polycarbonate domes + dark gasket rings)."""
    builder.add_cyl(gx, gy + 0.015, gz, 0.032, 0.028, 0.03, "cast_iron", segs=12, bevel=0.003)
    builder.add_cyl(gx, gy + 0.13, gz, 0.011, 0.011, 0.22, "stainless", segs=12, bevel=0.002)
    # Dark base collar + dark rubber separator rings + dim translucent upper amber/red polycarbonate tiers (zero neon blowout!)
    builder.add_cyl(gx, gy + 0.255, gz, 0.030, 0.030, 0.026, "cast_iron", segs=14, bevel=0.003)
    builder.add_cyl(gx, gy + 0.378, gz, 0.029, 0.029, 0.010, "rubber", segs=14, bevel=0.001)
    builder.add_cyl(gx, gy + 0.415, gz, 0.027, 0.027, 0.058, "led_amber_off", segs=14, bevel=0.003)
    builder.add_cyl(gx, gy + 0.450, gz, 0.029, 0.029, 0.010, "rubber", segs=14, bevel=0.001)
    builder.add_cyl(gx, gy + 0.486, gz, 0.027, 0.027, 0.058, "led_red_off", segs=14, bevel=0.003)
    builder.add_cyl(gx, gy + 0.525, gz, 0.030, 0.026, 0.022, "cast_iron", segs=14, bevel=0.004)

    # Separate live green/status polycarbonate lens mesh so factory_3d.js swaps status cleanly at zero cost!
    b = IndustrialMeshBuilder(beacon_name, mats)
    b.add_cyl(0.0, 0.0, 0.0, 0.027, 0.027, 0.070, "led_green", segs=16, bevel=0.003)
    b.build_object(parent=parent, loc_gltf=(gx, gy + 0.320, gz))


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

    # Lower front recessed service access panel seams + stainless latches + corner hex bolt arrays & plinth oil drip lip!
    b.add_box(-0.22, 0.44, 0.466, 0.38, 0.52, 0.020, "cast_iron", bevel=0.008, segments=2)
    b.add_box( 0.22, 0.44, 0.466, 0.38, 0.52, 0.020, "cast_iron", bevel=0.008, segments=2)
    b.add_box(-0.07, 0.52, 0.480, 0.020, 0.08, 0.016, "chrome", bevel=0.003)
    b.add_box( 0.07, 0.52, 0.480, 0.020, 0.08, 0.016, "chrome", bevel=0.003)
    # Dark oil/coolant drip plinth pan rim around floor base
    b.add_box(0.0, 0.095, 0.0, 0.99, 0.034, 0.97, "rubber", bevel=0.004, segments=1)
    # Corner hex flange bolt arrays & stainless button-head screws on front lower panels & beveled upper front shrouds
    for bx_p in (-0.39, -0.05, 0.05, 0.39):
        for by_p in (0.21, 0.44, 0.67):
            b.add_cyl(bx_p, by_p, 0.478, 0.0075, 0.0055, 0.008, "chrome", segs=8, rx=math.pi * 0.5)
    # Beveled front enclosure panel reveal seams + gleaming stainless button-head screw rows on upper shrouds
    for sx_s in (-0.345, 0.345):
        b.add_box(sx_s, 1.36, 0.461, 0.009, 1.16, 0.008, "cast_iron", bevel=0.002, segments=1)
    for hy_s in (0.81, 1.88):
        b.add_box(0.0, hy_s, 0.462, 0.92, 0.010, 0.009, "cast_iron", bevel=0.002, segments=1)
    for bx_s in (-0.435, -0.358, 0.358, 0.435):
        for by_s in (0.86, 1.11, 1.36, 1.61, 1.84):
            b.add_cyl(bx_s, by_s, 0.464, 0.0075, 0.0052, 0.007, "chrome", segs=8, rx=math.pi * 0.5)
    # Stainless button-head screws framing the sliding polycarbonate door top/bottom/side mullions
    for dx_d in (-0.28, -0.10, 0.10, 0.28):
        b.add_cyl(dx_d, 1.83, 0.477, 0.0065, 0.0045, 0.006, "chrome", segs=8, rx=math.pi * 0.5)
        b.add_cyl(dx_d, 0.85, 0.476, 0.0065, 0.0045, 0.006, "chrome", segs=8, rx=math.pi * 0.5)
    # Flexible braided stainless pneumatic & coolant hoses + brass crimp ferrules routing along right/rear flank
    b.add_tube_path([(0.47, 0.34, -0.18), (0.53, 0.52, -0.26), (0.52, 0.92, -0.32), (0.47, 1.24, -0.24)], 0.012, "braided_hose", segs=8)
    b.add_tube_path([(0.47, 0.28, -0.24), (0.54, 0.44, -0.34), (0.53, 0.82, -0.38), (0.47, 1.12, -0.30)], 0.010, "rubber", segs=8)
    for hy_f in (0.34, 1.24):
        b.add_cyl(0.478, hy_f, -0.18 if hy_f < 0.5 else -0.24, 0.016, 0.016, 0.022, "brass", segs=6, rz=math.pi * 0.5)

    # Sculpted Haas warm off-white upper sheet-metal enclosure (back + wide side shrouds)
    b.add_box(0.0, 1.42, -0.27, 0.94, 1.28, 0.38, "sheet_ivory", bevel=0.024, segments=3)
    for sx in (-0.40, 0.40):
        b.add_box(sx, 1.36, 0.20, 0.14, 1.18, 0.52, "sheet_ivory", bevel=0.018, segments=2)
        for lv in range(5):
            b.add_box(sx + (0.074 if sx > 0 else -0.074), 1.16 + lv * 0.085, -0.24, 0.014, 0.032, 0.26, "sheet_charcoal", bevel=0.003)

    # Side frosted observation window on left flank + beveled sheet-metal seam channels & stainless button-head screws!
    b.add_box(-0.474, 1.38, 0.16, 0.014, 0.66, 0.36, "cast_iron", bevel=0.004, segments=1)
    b.add_box(-0.478, 1.38, 0.16, 0.010, 0.60, 0.30, "glass_cnc_window", bevel=0.002, segments=1)
    for wy_w in (1.07, 1.38, 1.69):
        for wz_w in (0.00, 0.32):
            b.add_cyl(-0.482, wy_w, wz_w, 0.006, 0.0042, 0.006, "chrome", segs=8, rz=math.pi * 0.5)
    # Recessed beveled sheet-metal vertical & horizontal panel seam channels + stainless button-head screws on side shrouds
    for sx in (-0.472, 0.472):
        sgn_s = 1.0 if sx > 0 else -1.0
        b.add_box(sx, 1.38, -0.06, 0.009, 1.18, 0.012, "cast_iron", bevel=0.002, segments=1)
        b.add_box(sx, 0.81,  0.00, 0.009, 0.012, 0.90, "cast_iron", bevel=0.002, segments=1)
        for by in (0.94, 1.24, 1.54, 1.82):
            b.add_cyl(sx + sgn_s * 0.006, by, -0.02, 0.007, 0.0048, 0.007, "chrome", segs=8, rz=math.pi * 0.5)
            b.add_cyl(sx + sgn_s * 0.006, by, -0.42, 0.007, 0.0048, 0.007, "chrome", segs=8, rz=math.pi * 0.5)

    # Illuminated brushed-stainless interior machining chamber + discrete 3D coiled aluminum swarf curls in chip trough!
    b.add_box(0.0, 1.34, -0.06, 0.68, 1.06, 0.04, "stainless_patina", bevel=0.006)
    b.add_box(-0.33, 1.34, 0.18, 0.03, 1.06, 0.46, "sheet_charcoal", bevel=0.004)
    b.add_box( 0.33, 1.34, 0.18, 0.03, 1.06, 0.46, "sheet_charcoal", bevel=0.004)
    # Recessed oil-wet dark steel chip trough pan + 68 real 3D discrete spiral/curved aluminum swarf curls (ZERO blob mound!)
    b.add_box(0.0, 0.852, 0.25, 0.62, 0.016, 0.30, "cast_iron", bevel=0.003, segments=1)
    swarf_rng = np.random.default_rng(5103)
    swarf_mats = ("machined_alum", "chrome", "cnc_swarf")
    for si in range(68):
        # Natural loose clusters flanking trunnion vise & along front chip pan trough
        cluster = si % 3
        if cluster == 0:
            sx_c = float(swarf_rng.uniform(-0.28, -0.08))
            sz_c = float(swarf_rng.uniform(0.11, 0.36))
            pile_h = max(0.0, 1.0 - math.hypot((sx_c + 0.19) / 0.12, (sz_c - 0.24) / 0.13)) * 0.026
        elif cluster == 1:
            sx_c = float(swarf_rng.uniform(0.08, 0.28))
            sz_c = float(swarf_rng.uniform(0.12, 0.36))
            pile_h = max(0.0, 1.0 - math.hypot((sx_c - 0.18) / 0.12, (sz_c - 0.25) / 0.13)) * 0.024
        else:
            sx_c = float(swarf_rng.uniform(-0.27, 0.27))
            sz_c = float(swarf_rng.uniform(0.30, 0.38))
            pile_h = float(swarf_rng.uniform(0.0, 0.014))
        sy_c = 0.864 + pile_h + float(swarf_rng.uniform(0.0, 0.008))
        b.add_swarf_curl(
            sx_c, sy_c, sz_c,
            radius=float(swarf_rng.uniform(0.0065, 0.0125)),
            pitch=float(swarf_rng.uniform(0.008, 0.015)),
            turns=float(swarf_rng.uniform(0.95, 1.85)),
            ribbon_w=float(swarf_rng.uniform(0.0035, 0.0058)),
            yaw=float(swarf_rng.uniform(0.0, 2.0 * math.pi)),
            tilt=float(swarf_rng.uniform(-0.65, 0.65)),
            roll=float(swarf_rng.uniform(-0.55, 0.55)),
            mat_key=swarf_mats[si % 3],
            segs=7,
        )
    # Warm-neutral white LED interior machining flood bar housed in anodized aluminum extrusion rail (ZERO cyan strips!)
    b.add_box(0.0, 1.852, 0.16, 0.60, 0.026, 0.20, "sheet_charcoal", bevel=0.004, segments=1)
    b.add_box(0.0, 1.836, 0.16, 0.56, 0.024, 0.16, "led_worklight", bevel=0.003, segments=1)
    b.add_box(0.0, 1.62, -0.032, 0.54, 0.036, 0.024, "cast_iron", bevel=0.003, segments=1)
    b.add_box(0.0, 1.62, -0.020, 0.50, 0.022, 0.012, "led_worklight", bevel=0.002, segments=1)

    # Fixed 5-axis trunnion base & side support stanchions on the machining bed
    b.add_box(0.0, 0.83, 0.18, 0.60, 0.06, 0.36, "cast_iron", bevel=0.008)
    for tz in (0.09, 0.18, 0.27):
        b.add_box(0.0, 0.865, tz, 0.56, 0.010, 0.014, "chrome", bevel=0.002)
    for sx in (-0.23, 0.23):
        b.add_box(sx, 0.96, 0.18, 0.075, 0.20, 0.16, "cast_iron", bevel=0.008)
        b.add_cyl(sx, 1.02, 0.18, 0.048, 0.048, 0.082, "stainless", segs=14, rz=math.pi * 0.5, bevel=0.004)

    # Chamber braided steel coolant supply lines feeding up to the Z-head Loc-Line manifold (ZERO glowing cyan!)
    b.add_tube_path([(-0.24, 1.72, -0.02), (-0.21, 1.56, 0.04), (-0.14, 1.50, 0.10)], 0.008, "braided_hose", segs=8)
    b.add_tube_path([( 0.24, 1.72, -0.02), ( 0.21, 1.56, 0.04), ( 0.14, 1.50, 0.10)], 0.008, "braided_hose", segs=8)
    b.add_cyl(-0.24, 1.72, -0.02, 0.012, 0.012, 0.020, "brass", segs=6, rx=math.pi * 0.5)
    b.add_cyl( 0.24, 1.72, -0.02, 0.012, 0.012, 0.020, "brass", segs=6, rx=math.pi * 0.5)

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

    # Sliding coolant-misted polycarbonate safety-glass doors + dark steel frames + rubber seals + twin handles
    b.add_box(0.0, 1.34, 0.445, 0.62, 0.96, 0.016, "glass_cnc_window", bevel=0.003, segments=1, uv_mode="panel_z")
    for sx in (-0.31, 0.31):
        b.add_box(sx, 1.34, 0.452, 0.044, 1.00, 0.038, "sheet_charcoal", bevel=0.005)
        b.add_box(sx + (0.024 if sx < 0 else -0.024), 1.34, 0.450, 0.010, 0.96, 0.024, "rubber", bevel=0.002)
    b.add_box(0.0, 1.83, 0.455, 0.66, 0.042, 0.042, "sheet_charcoal", bevel=0.005)
    b.add_box(0.0, 0.85, 0.455, 0.66, 0.038, 0.040, "sheet_charcoal", bevel=0.005)
    for hx in (-0.24, 0.24):
        b.add_cyl(hx, 1.30, 0.488, 0.011, 0.011, 0.32, "chrome", segs=10, bevel=0.002)
        b.add_box(hx, 1.45, 0.470, 0.018, 0.022, 0.04, "chrome", bevel=0.002)
        b.add_box(hx, 1.15, 0.470, 0.018, 0.022, 0.04, "chrome", bevel=0.002)

    # Articulated Stainless Operator Control Pendant with Recessed Dark Bezel, Glossy Glass Reflection, Tactile Keypad, E-Stop & MPG
    b.add_tube_path([(0.44, 1.42, 0.32), (0.50, 1.42, 0.48), (0.43, 1.40, 0.54)], 0.022, "stainless", segs=10)
    px, py, pz = 0.44, 1.38, 0.56
    pry = -0.34
    cos_p, sin_p = math.cos(pry), math.sin(pry)
    def _ppos(lx, ly, lz):
        return (px + lx * cos_p + lz * sin_p, py + ly, pz - lx * sin_p + lz * cos_p)
    b.add_box(px, py, pz, 0.35, 0.43, 0.078, "sheet_ivory", bevel=0.014, segments=2, ry=pry)
    # Recessed dark steel HMI monitor surround bezel (4 raised perimeter rim bars!)
    bx_m, by_m, bz_m = _ppos(-0.010, 0.076, 0.036)
    b.add_box(bx_m, by_m, bz_m, 0.295, 0.215, 0.012, "cast_iron", bevel=0.004, segments=1, ry=pry)
    # Recessed G-code LCD panel nested inside dark bezel + glossy protective glass reflection sheet in front!
    sx_m, sy_m, sz_m = _ppos(-0.010, 0.076, 0.042)
    b.add_box(sx_m, sy_m, sz_m, 0.258, 0.178, 0.004, "gcode_cnc", bevel=0.0, ry=pry, uv_mode="panel_z")
    gx_m, gy_m, gz_m = _ppos(-0.010, 0.076, 0.047)
    b.add_box(gx_m, gy_m, gz_m, 0.262, 0.182, 0.003, "glass_screen", bevel=0.001, segments=1, ry=pry)
    # 4 Protruding dark bezel lip rails framing the glass screen so it never floats as a flat sticker!
    for dy_lip in (-0.098, 0.098):
        lx_r, ly_r, lz_r = _ppos(-0.010, 0.076 + dy_lip, 0.046)
        b.add_box(lx_r, ly_r, lz_r, 0.295, 0.018, 0.016, "sheet_charcoal", bevel=0.003, segments=1, ry=pry)
    for dx_lip in (-0.138, 0.138):
        lx_r, ly_r, lz_r = _ppos(-0.010 + dx_lip, 0.076, 0.046)
        b.add_box(lx_r, ly_r, lz_r, 0.018, 0.215, 0.016, "sheet_charcoal", bevel=0.003, segments=1, ry=pry)
    # Tactile membrane keypad with printed Haas key legends (CYCLE START / FEED HOLD / Jog / Numeric) + E-stop + chrome MPG!
    kx_m, ky_m, kz_m = _ppos(-0.036, -0.106, 0.039)
    b.add_box(kx_m, ky_m, kz_m, 0.195, 0.132, 0.012, "cast_iron", bevel=0.003, ry=pry)
    kfx_m, kfy_m, kfz_m = _ppos(-0.036, -0.106, 0.046)
    b.add_box(kfx_m, kfy_m, kfz_m, 0.186, 0.122, 0.003, "cnc_keypad", bevel=0.0, segments=1, ry=pry, uv_mode="panel_z")
    # Tactile raised physical CYCLE START (green) & FEED HOLD (red) pushbuttons + key row emboss
    gx_b, gy_b, gz_b = _ppos(-0.106, -0.095, 0.050)
    b.add_box(gx_b, gy_b, gz_b, 0.028, 0.018, 0.007, "led_green", bevel=0.002, segments=1, ry=pry)
    rx_b, ry_b, rz_b = _ppos(-0.106, -0.122, 0.050)
    b.add_box(rx_b, ry_b, rz_b, 0.028, 0.018, 0.007, "led_red", bevel=0.002, segments=1, ry=pry)
    ex_m, ey_m, ez_m = _ppos(0.096, -0.068, 0.052)
    b.add_cyl(ex_m, ey_m, ez_m, 0.020, 0.024, 0.028, "led_red", segs=12, rx=math.pi * 0.5, ry=pry)
    mx_m, my_m, mz_m = _ppos(0.096, -0.140, 0.050)
    b.add_cyl(mx_m, my_m, mz_m, 0.034, 0.034, 0.024, "chrome", segs=14, rx=math.pi * 0.5, ry=pry)
    # Coiled black air-gun hose + braided electrical cable harness looping beneath pendant
    b.add_tube_path([(px + 0.02, py - 0.22, pz), (px + 0.06, 0.86, pz + 0.04), (px - 0.04, 0.72, pz - 0.04), (px - 0.10, 0.96, pz - 0.08)], 0.010, "rubber", segs=8)
    b.add_tube_path([(px - 0.06, py - 0.22, pz - 0.02), (px - 0.04, 1.02, pz - 0.06), (0.45, 1.06, 0.34)], 0.012, "drag_chain_black", segs=8)

    # Authentic Angled Stainless/Charcoal Cylindrical Chip Auger Chute + Discharge Collector Box (matches Haas DSLR ref!)
    b.add_tube_path([(-0.44, 0.20, 0.16), (-0.58, 0.34, 0.16), (-0.72, 0.52, 0.16)], 0.056, "stainless", segs=14)
    b.add_cyl(-0.46, 0.20, 0.16, 0.072, 0.072, 0.08, "cast_iron", segs=14, rz=math.pi * 0.5, bevel=0.005)
    b.add_box(-0.74, 0.56, 0.16, 0.16, 0.18, 0.22, "sheet_charcoal", bevel=0.010, segments=2)
    b.add_box(0.476, 1.06, -0.10, 0.010, 0.16, 0.16, "decal_warning", bevel=0.0, uv_mode="panel_x")

    add_stack_light_tower(b, root, mats, "cnc_beacon", 0.38, 2.14, -0.34)
    b.build_object(parent=root)

    # Animated Child 1: Internal 5-Axis Tilting Trunnion + Kurt-Style Machined Steel CNC Workholding Vise Clamping 6061 Billet!
    tr = IndustrialMeshBuilder("cnc_trunnion", mats)
    tr.add_box(0.0, 0.0, 0.0, 0.38, 0.042, 0.23, "cast_iron", bevel=0.006, segments=2)
    tr.add_cyl(0.0, 0.030, 0.0, 0.118, 0.122, 0.024, "stainless", segs=20, bevel=0.003)
    # Kurt D688-style precision-ground machined steel CNC workholding vise body + bright ground slide ways!
    tr.add_box(0.0, 0.058, 0.004, 0.242, 0.038, 0.172, "cast_iron", bevel=0.005, segments=2)
    for wx_v in (-0.104, 0.104):
        tr.add_box(wx_v, 0.079, 0.004, 0.026, 0.008, 0.168, "stainless", bevel=0.002, segments=1)
    # Twin side T-slot hold-down toe clamps + hex nuts bolting Kurt vise cleanly to trunnion platter
    for sx_c in (-0.136, 0.136):
        tr.add_box(sx_c, 0.056, 0.004, 0.036, 0.016, 0.052, "sheet_charcoal", bevel=0.003, segments=1)
        tr.add_cyl(sx_c, 0.072, 0.004, 0.010, 0.010, 0.018, "chrome", segs=6)
    # Fixed rear jaw tower (z = -0.068) & movable front jaw carrier (z = +0.068) with hardened serrated steel jaw plates!
    tr.add_box(0.0, 0.108, -0.074, 0.228, 0.062, 0.030, "cast_iron", bevel=0.004, segments=2)
    tr.add_box(0.0, 0.106,  0.074, 0.214, 0.058, 0.028, "cast_iron", bevel=0.004, segments=2)
    # Hardened steel jaw plates with crisp horizontal serration step ribs & twin socket-head jaw bolts each
    for jz_s, sgn_j in ((-0.055, 1.0), (0.055, -1.0)):
        tr.add_box(0.0, 0.114, jz_s, 0.218, 0.054, 0.012, "stainless", bevel=0.002, segments=1)
        # Serrated jaw grip ridges facing inward toward billet
        for ry_s in (0.096, 0.106, 0.116, 0.126, 0.135):
            tr.add_box(0.0, ry_s, jz_s + sgn_j * 0.006, 0.212, 0.004, 0.004, "chrome", bevel=0.0)
        # Twin recessed stainless socket-head jaw cap screws on outer jaw faces
        for bx_j in (-0.068, 0.068):
            tr.add_cyl(bx_j, 0.114, jz_s - sgn_j * 0.022, 0.009, 0.009, 0.010, "chrome", segs=6, rx=math.pi * 0.5)
    # Protruding Kurt vise machined brass hex leadscrew + thrust bearing collar on front (+Z) face!
    tr.add_cyl(0.0, 0.060, 0.096, 0.024, 0.024, 0.014, "stainless", segs=16, rx=math.pi * 0.5, bevel=0.002)
    tr.add_cyl(0.0, 0.060, 0.116, 0.012, 0.012, 0.036, "brass", segs=12, rx=math.pi * 0.5, bevel=0.002)
    tr.add_cyl(0.0, 0.060, 0.138, 0.018, 0.018, 0.024, "brass", segs=6, rx=math.pi * 0.5, bevel=0.003)
    # Gleaming CNC-machined 6061 aluminum manifold billet clamped cleanly in Kurt vise (top at local y = 0.158 -> world 1.158m!)
    tr.add_box(0.0, 0.114, 0.0, 0.186, 0.066, 0.098, "machined_alum", bevel=0.005, segments=2, uv_scale=3.8)
    tr.add_box(0.0, 0.151, 0.0, 0.156, 0.014, 0.082, "machined_alum", bevel=0.004, segments=2, uv_scale=3.8)
    # Counterbored M6 bolt bosses & threaded brass sensor port on clamped aluminum manifold top
    for mx_b in (-0.064, 0.064):
        for mz_b in (-0.028, 0.028):
            tr.add_cyl(mx_b, 0.157, mz_b, 0.0085, 0.0085, 0.004, "chrome", segs=10)
            tr.add_cyl(mx_b, 0.158, mz_b, 0.0052, 0.0052, 0.004, "cast_iron", segs=8)
    tr.add_cyl(0.0, 0.159, 0.028, 0.010, 0.010, 0.008, "brass", segs=6, bevel=0.001)
    for bx in (-0.056, 0.0, 0.056):
        tr.add_cyl(bx, 0.114, 0.050, 0.017, 0.017, 0.006, "chrome", segs=14, rx=math.pi * 0.5, bevel=0.001)
        tr.add_cyl(bx, 0.114, 0.052, 0.011, 0.011, 0.007, "cast_iron", segs=12, rx=math.pi * 0.5)
    tr.build_object(parent=root, loc_gltf=(0.0, 1.00, 0.18))

    # Animated Child 2: Z-Axis Plunging Spindle Head Carriage (cnc_spindle_z) + 4 Articulated Blue/Orange Loc-Line Nozzles -> Rotating CAT-40 Spindle!
    # Rests at y=1.56 so retracted endmill tip sits at y=1.215m (5.7cm cleanly above workpiece at 1.158m)
    spz = IndustrialMeshBuilder("cnc_spindle_z", mats)
    spz.add_box(0.0, 0.16, -0.06, 0.21, 0.26, 0.17, "sheet_charcoal", bevel=0.012, segments=2)
    spz.add_cyl(0.0, 0.06, 0.0, 0.106, 0.116, 0.20, "cast_iron", segs=18, bevel=0.008)
    # Bolted lower spindle nose housing flange + stainless coolant manifold ring feeding 4 articulated Loc-Line nozzles!
    spz.add_cyl(0.0, -0.044, 0.0, 0.108, 0.108, 0.024, "stainless", segs=18, bevel=0.004)
    for bi in range(8):
        ang = 2.0 * math.pi * bi / 8.0
        spz.add_cyl(math.cos(ang) * 0.094, -0.058, math.sin(ang) * 0.094, 0.0055, 0.0055, 0.008, "chrome", segs=6)
    # 4 Articulated Blue/Orange Loc-Line Segmented Coolant Nozzles aimed cleanly at the cutting zone (0, -0.34, 0)!
    locline_routes = [
        [(-0.088, -0.054,  0.056), (-0.118, -0.155,  0.072), (-0.092, -0.255,  0.048), (-0.036, -0.318,  0.018)],
        [( 0.088, -0.054,  0.056), ( 0.118, -0.155,  0.072), ( 0.092, -0.255,  0.048), ( 0.036, -0.318,  0.018)],
        [(-0.088, -0.054, -0.052), (-0.115, -0.155, -0.068), (-0.088, -0.252, -0.044), (-0.035, -0.316, -0.016)],
        [( 0.088, -0.054, -0.052), ( 0.115, -0.155, -0.068), ( 0.088, -0.252, -0.044), ( 0.035, -0.316, -0.016)],
    ]
    for lr in locline_routes:
        spz.add_locline_nozzle(lr, base_r=0.0105, tip_r=0.0070)
    spz_obj = spz.build_object(parent=root, loc_gltf=(0.0, 1.56, 0.18))

    # Rotating CAT-40 Spindle Taper Collar + Toolholder Retention V-Flange + ER-32 Collet Chuck + 4-Flute Carbide Endmill
    sp = IndustrialMeshBuilder("cnc_spindle", mats)
    # Brushed-stainless spindle nose housing + twin CAT-40 drive dogs + 6 nose cap bolts
    sp.add_cyl(0.0, 0.045, 0.0, 0.076, 0.086, 0.078, "stainless", segs=18, bevel=0.005)
    for sx_k in (-0.056, 0.056):
        sp.add_box(sx_k, 0.002, 0.0, 0.022, 0.022, 0.016, "cast_iron", bevel=0.002, segments=1)
    for bi in range(6):
        ang = 2.0 * math.pi * bi / 6.0
        sp.add_cyl(math.cos(ang) * 0.064, 0.004, math.sin(ang) * 0.064, 0.0048, 0.0048, 0.008, "chrome", segs=6)
    # CAT-40 Taper Collar + Dual-Disc Toolholder Retention Flange with Recessed ATC Gripper V-Groove!
    sp.add_cyl(0.0, -0.010, 0.0, 0.048, 0.058, 0.030, "chrome", segs=18, bevel=0.003)
    sp.add_cyl(0.0, -0.032, 0.0, 0.062, 0.062, 0.014, "stainless", segs=18, bevel=0.003)   # Upper retention flange disc
    sp.add_cyl(0.0, -0.046, 0.0, 0.046, 0.046, 0.016, "cast_iron", segs=16, bevel=0.002)   # Recessed V-groove ATC gripper neck
    sp.add_cyl(0.0, -0.060, 0.0, 0.062, 0.058, 0.014, "stainless", segs=18, bevel=0.003)   # Lower retention flange disc
    # Tapered ER-32 toolholder nose + blackened slotted ER-32 collet clamping nut
    sp.add_cyl(0.0, -0.095, 0.0, 0.032, 0.044, 0.058, "chrome", segs=16, bevel=0.003)
    sp.add_cyl(0.0, -0.138, 0.0, 0.028, 0.031, 0.036, "cast_iron", segs=12, bevel=0.003)
    for a_idx in range(6):
        ang = a_idx * math.pi / 3.0
        sp.add_box(math.cos(ang) * 0.029, -0.138, math.sin(ang) * 0.029, 0.005, 0.026, 0.006, "stainless", bevel=0.0)
    # 4-Flute Solid Carbide Endmill (chrome shank + TiAlN gold-brass flute cutting section; bottom tip at y = -0.265 -> world 1.215m!)
    sp.add_cyl(0.0, -0.180, 0.0, 0.011, 0.011, 0.055, "chrome", segs=10, bevel=0.001)
    sp.add_cyl(0.0, -0.236, 0.0, 0.010, 0.010, 0.058, "brass", segs=10, bevel=0.001)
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

    # Twin sliding coolant-misted glass doors with brushed central mullion & vertical handles + discrete 3D coiled swarf!
    b.add_box(0.0, 0.874, 0.20, 0.56, 0.016, 0.16, "cast_iron", bevel=0.003, segments=1)
    sw_rng = np.random.default_rng(6209)
    for si in range(24):
        b.add_swarf_curl(
            float(sw_rng.uniform(-0.24, 0.24)),
            0.888 + float(sw_rng.uniform(0.0, 0.014)),
            float(sw_rng.uniform(0.14, 0.26)),
            radius=float(sw_rng.uniform(0.006, 0.011)),
            pitch=float(sw_rng.uniform(0.008, 0.014)),
            turns=float(sw_rng.uniform(1.0, 1.7)),
            ribbon_w=float(sw_rng.uniform(0.0032, 0.0052)),
            yaw=float(sw_rng.uniform(0.0, 2.0 * math.pi)),
            tilt=float(sw_rng.uniform(-0.5, 0.5)),
            mat_key="machined_alum" if si % 2 == 0 else "chrome",
            segs=7,
        )
    b.add_box(-0.155, 1.24, 0.375, 0.30, 0.68, 0.018, "glass_cnc_window", bevel=0.003, segments=1, uv_mode="panel_z")
    b.add_box( 0.155, 1.24, 0.375, 0.30, 0.68, 0.018, "glass_cnc_window", bevel=0.003, segments=1, uv_mode="panel_z")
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

    # Pressure manifold block + dual circular curved-glass Bourdon gauges
    b.add_box(-0.38, 1.38, 0.40, 0.11, 0.22, 0.07, "brass", bevel=0.006)
    for gy in (1.44, 1.32):
        b.add_pressure_gauge(-0.38, gy, 0.442, radius=0.036)

    # Right-side Precision CNC Control Console with Recessed Dark Bezel + Reflective Glass Screen
    b.add_box(0.40, 1.32, 0.44, 0.29, 0.37, 0.074, "sheet_charcoal", bevel=0.012, ry=-0.26)
    b.add_box(0.39, 1.37, 0.474, 0.245, 0.185, 0.010, "cast_iron", bevel=0.003, ry=-0.26)
    b.add_box(0.388, 1.37, 0.478, 0.218, 0.158, 0.004, "gcode_swiss", bevel=0.0, ry=-0.26, uv_mode="panel_z")
    b.add_box(0.387, 1.37, 0.482, 0.222, 0.162, 0.003, "glass_screen", bevel=0.001, ry=-0.26)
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

    # Yellow Structural Safety Perimeter Cage: Chamfered Square Steel Posts, Bolted Floor Anchor Baseplates (4 Hex Lag Bolts Each), Corner Gussets & Door-Interlock Switch!
    for sx in (-0.46, 0.46):
        sgn_x = 1.0 if sx > 0 else -1.0
        # Chamfered square yellow steel post + matte black plastic post cap
        b.add_box(sx, 0.92, -0.46, 0.060, 1.78, 0.060, "safety_yellow", bevel=0.010, segments=2)
        b.add_box(sx, 1.820, -0.46, 0.064, 0.016, 0.064, "sheet_charcoal", bevel=0.003, segments=1)
        # Bolted cast-iron floor anchor baseplate + 4 chrome hex lag bolts & washers each!
        b.add_box(sx, 0.018, -0.46, 0.165, 0.032, 0.165, "cast_iron", bevel=0.004, segments=1)
        for bx_l in (-0.056, 0.056):
            for bz_l in (-0.056, 0.056):
                b.add_cyl(sx + bx_l, 0.036, -0.46 + bz_l, 0.013, 0.013, 0.005, "galv_steel", segs=10)
                b.add_cyl(sx + bx_l, 0.045, -0.46 + bz_l, 0.009, 0.009, 0.014, "chrome", segs=6)
        # Welded steel corner gusset brackets at post-to-rail corners & floor base
        b.add_gusset_bracket(sx - sgn_x * 0.030, 1.74, -0.46, 0.105, 0.105, 0.018, plane="xy", sign_a=-sgn_x, sign_b=-1.0, mat_key="safety_yellow")
        b.add_gusset_bracket(sx - sgn_x * 0.030, 0.96, -0.46, 0.085, 0.085, 0.016, plane="xy", sign_a=-sgn_x, sign_b=1.0, mat_key="safety_yellow")
        b.add_gusset_bracket(sx - sgn_x * 0.030, 0.16, -0.46, 0.095, 0.095, 0.018, plane="xy", sign_a=-sgn_x, sign_b=1.0, mat_key="safety_yellow")
        b.add_gusset_bracket(sx, 0.034, -0.430, 0.075, 0.075, 0.014, plane="yz", sign_a=1.0, sign_b=1.0, mat_key="cast_iron")
        # Short chamfered side-wing return cage posts/rails framing robot pedestal without blocking conveyor
        b.add_box(sx, 0.92, -0.18, 0.050, 1.74, 0.050, "safety_yellow", bevel=0.009, segments=2)
        b.add_box(sx, 0.018, -0.18, 0.145, 0.030, 0.145, "cast_iron", bevel=0.004, segments=1)
        for bx_l in (-0.048, 0.048):
            for bz_l in (-0.048, 0.048):
                b.add_cyl(sx + bx_l, 0.036, -0.18 + bz_l, 0.011, 0.011, 0.005, "galv_steel", segs=8)
                b.add_cyl(sx + bx_l, 0.044, -0.18 + bz_l, 0.008, 0.008, 0.012, "chrome", segs=6)
        for ry_w in (0.14, 0.94, 1.74):
            b.add_box(sx, ry_w, -0.32, 0.038, 0.042, 0.28, "safety_yellow", bevel=0.006, segments=2)
        b.add_gusset_bracket(sx, 1.72, -0.430, 0.085, 0.085, 0.016, plane="yz", sign_a=-1.0, sign_b=1.0, mat_key="safety_yellow")
        b.add_gusset_bracket(sx, 0.16, -0.430, 0.085, 0.085, 0.016, plane="yz", sign_a=1.0, sign_b=1.0, mat_key="safety_yellow")
    for ry in (0.14, 0.94, 1.76):
        b.add_box(0.0, ry, -0.46, 0.94, 0.046, 0.044, "safety_yellow", bevel=0.007, segments=2)
    # Yellow door-interlock safety switch with red/green status LEDs mounted on right front return post!
    b.add_safety_interlock_switch(0.46, 1.24, -0.145, facing_z=1.0)
    # Welded dark steel wire-mesh grid bars in rear safety fence
    for wx in (-0.32, -0.16, 0.0, 0.16, 0.32):
        b.add_box(wx, 0.95, -0.46, 0.010, 1.58, 0.010, "cast_iron", bevel=0.0)
    for wy in (0.34, 0.54, 0.74, 1.14, 1.34, 1.54):
        b.add_box(0.0, wy, -0.46, 0.86, 0.010, 0.010, "cast_iron", bevel=0.0)
    # Corrugated floor dress-pack feeder conduit + twin Festo air lines entering pedestal base
    b.add_corrugated_conduit([(-0.44, 0.032, -0.32), (-0.30, 0.045, -0.30), (-0.17, 0.18, -0.30)], radius=0.020, rib_amp=0.004, rib_pitch=0.020)
    b.add_tube_path([(-0.44, 0.026, -0.28), (-0.28, 0.036, -0.27), (-0.16, 0.16, -0.27)], 0.0065, "festo_blue", segs=8)

    add_stack_light_tower(b, root, mats, "robot_beacon", 0.42, 1.80, -0.46)
    b.build_object(parent=root)

    # Articulated Hierarchy: robot_waist (J1) -> robot_shoulder (J2) -> robot_elbow (J3/J4/J5) -> robot_jaw_l & robot_jaw_r
    waist = IndustrialMeshBuilder("robot_waist", mats)
    waist.add_cyl(0.0, 0.06, 0.0, 0.140, 0.130, 0.12, "fanuc_orange", segs=18, bevel=0.010)
    # Beveled J1 servo turret housing seam ring + 8 flange bolts
    waist.add_cyl(0.0, 0.012, 0.0, 0.144, 0.144, 0.016, "sheet_charcoal", segs=18, bevel=0.003)
    for bi in range(8):
        ang = 2.0 * math.pi * bi / 8.0
        waist.add_cyl(math.cos(ang) * 0.132, 0.024, math.sin(ang) * 0.132, 0.0055, 0.0055, 0.009, "chrome", segs=6)
    waist.add_tapered_prism(0.0, 0.17, 0.02, 0.23, 0.23, 0.18, 0.19, 0.18, "fanuc_orange", bevel=0.022, segments=3)
    # Rear J1 servo motor & counterbalance cylinder with circular machined end-caps + 8 hex socket-head flange bolts each!
    waist.add_cyl(-0.13, 0.18, -0.05, 0.062, 0.058, 0.20, "cast_iron", segs=16, rx=math.pi * 0.5, bevel=0.007)
    waist.add_servo_endcap(-0.13, 0.18, -0.155, 0.058, depth=0.024, axis="z", side=-1.0, bolt_count=8, mat_cap="cast_iron", mat_ring="anodized_alum")
    waist.add_cyl(0.12, 0.17, -0.04, 0.052, 0.050, 0.15, "sheet_charcoal", segs=14, rx=math.pi * 0.5, bevel=0.006)
    waist.add_servo_endcap(0.12, 0.17, -0.118, 0.048, depth=0.022, axis="z", side=-1.0, bolt_count=8, mat_cap="sheet_charcoal", mat_ring="stainless")
    # Base turret dress-pack strain-relief junction bracket + brass pneumatic bulkhead fittings
    waist.add_box(-0.118, 0.10, -0.125, 0.052, 0.056, 0.048, "anodized_alum", bevel=0.004, segments=1)
    waist.add_cyl(-0.135, 0.10, -0.135, 0.024, 0.024, 0.026, "cast_iron", segs=12, bevel=0.003)
    for dx_f in (-0.012, 0.012):
        waist.add_cyl(-0.108 + dx_f, 0.135, -0.125, 0.008, 0.008, 0.018, "brass", segs=6)
    waist_obj = waist.build_object(parent=root, loc_gltf=(0.0, 1.07, pz))

    # J2 Shoulder Pivot (rotates around X!) + Corrugated Polyamide Dress-Pack U-Loop & Twin Blue/Black Festo Pneumatic Lines!
    shoulder = IndustrialMeshBuilder("robot_shoulder", mats)
    shoulder.add_cyl(0.0, 0.0, 0.0, 0.104, 0.104, 0.27, "cast_iron", segs=18, rz=math.pi * 0.5, bevel=0.008)
    # Machined J2 circular servo-motor end-caps with 8 hex socket-head flange bolts & beveled seams on BOTH sides!
    shoulder.add_servo_endcap( 0.138, 0.0, 0.0, 0.094, depth=0.032, axis="x", side= 1.0, bolt_count=8, mat_cap="cast_iron", mat_ring="stainless")
    shoulder.add_servo_endcap(-0.138, 0.0, 0.0, 0.088, depth=0.036, axis="x", side=-1.0, bolt_count=8, mat_cap="sheet_charcoal", mat_ring="anodized_alum")
    # Sculpted curved cast-orange lower arm casting + machined side stiffening ribs + beveled seam plate
    shoulder.add_tapered_prism(0.0, 0.27, 0.02, 0.152, 0.170, 0.118, 0.135, 0.54, "fanuc_orange", bevel=0.020, segments=3)
    for sx in (-0.078, 0.078):
        shoulder.add_box(sx, 0.27, 0.02, 0.018, 0.42, 0.048, "cast_iron", bevel=0.004, segments=2)
    # Corrugated Black Polyamide Dress-Pack Conduit (r=18mm, ribbed accordion segments) sweeping in an organic strain-relieved U-loop!
    shoulder.add_corrugated_conduit(
        [
            (-0.118, -0.09, -0.115),
            (-0.168, -0.10, -0.165),
            (-0.188,  0.04, -0.175),
            (-0.168,  0.22, -0.145),
            (-0.135,  0.40, -0.095),
            (-0.092,  0.54, -0.030),
        ],
        radius=0.018,
        rib_amp=0.0042,
        rib_pitch=0.022,
        mat_key="polyamide_corrugated",
        segs=7,
    )
    # Twin Blue & Black Festo Pneumatic Air Lines routed cleanly alongside lower arm dress-pack U-loop!
    shoulder.add_tube_path(
        [
            (-0.095, -0.08, -0.115),
            (-0.142, -0.08, -0.158),
            (-0.162,  0.06, -0.166),
            (-0.145,  0.24, -0.134),
            (-0.112,  0.41, -0.084),
            (-0.072,  0.55, -0.024),
        ],
        0.0062, "festo_blue", segs=8,
    )
    shoulder.add_tube_path(
        [
            (-0.082, -0.08, -0.110),
            (-0.128, -0.07, -0.148),
            (-0.148,  0.07, -0.154),
            (-0.132,  0.25, -0.122),
            (-0.100,  0.42, -0.074),
            (-0.062,  0.55, -0.018),
        ],
        0.0056, "rubber", segs=8,
    )
    # Secondary right-side Festo blue pneumatic supply loop with strain-relief saddle clamps
    shoulder.add_tube_path(
        [(0.092, -0.04, -0.09), (0.128, 0.16, -0.115), (0.112, 0.38, -0.085), (0.068, 0.54, -0.025)],
        0.0062, "festo_blue", segs=8,
    )
    # 3 Snug Bolted Dress-Pack Stand-Off Clamp Collars physically gripping the corrugated conduit & Festo hoses against the cast lower arm!
    for cy_c, hx_c, hz_c, ax_c, az_c in (
        (0.10, -0.182, -0.168, -0.078, -0.032),
        (0.26, -0.162, -0.136, -0.074, -0.028),
        (0.42, -0.128, -0.088, -0.066, -0.022),
    ):
        # Anodized stand-off strut arm bridging cleanly from lower-arm side rib to the dress-pack bundle
        mx_s, mz_s = (hx_c + ax_c) * 0.5, (hz_c + az_c) * 0.5
        dx_s, dz_s = hx_c - ax_c, hz_c - az_c
        s_len = math.hypot(dx_s, dz_s)
        s_yaw = math.atan2(-dz_s, dx_s)
        shoulder.add_box(mx_s, cy_c, mz_s, s_len, 0.022, 0.018, "anodized_alum", bevel=0.003, segments=1, ry=s_yaw)
        # Circular cast-iron wrap-around dress-pack collar seated directly around the corrugated hose + chrome pinch bolt!
        shoulder.add_cyl(hx_c, cy_c, hz_c, 0.025, 0.025, 0.028, "cast_iron", segs=12, bevel=0.003)
        shoulder.add_cyl(hx_c - 0.018, cy_c, hz_c - 0.014, 0.0048, 0.0048, 0.012, "chrome", segs=6, rz=math.pi * 0.5)
    shoulder_obj = shoulder.build_object(parent=waist_obj, loc_gltf=(0.0, 0.21, 0.0))

    # J3 Elbow Pivot (rotates around X!) + Spring-Loaded Cable-Retractor Bracket + J4/J5 Bolted End-Caps + Forearm Dress-Pack!
    elbow = IndustrialMeshBuilder("robot_elbow", mats)
    elbow.add_cyl(0.0, 0.0, 0.0, 0.088, 0.088, 0.23, "cast_iron", segs=18, rz=math.pi * 0.5, bevel=0.007)
    # Machined J3 circular servo-motor end-caps with 8 hex socket-head flange bolts on BOTH sides!
    elbow.add_servo_endcap( 0.118, 0.0, 0.0, 0.082, depth=0.028, axis="x", side= 1.0, bolt_count=8, mat_cap="cast_iron", mat_ring="stainless")
    elbow.add_servo_endcap(-0.118, 0.0, 0.0, 0.078, depth=0.028, axis="x", side=-1.0, bolt_count=8, mat_cap="sheet_charcoal", mat_ring="anodized_alum")
    # Rear stacked servo motor pack on elbow with circular bolted end-cap!
    elbow.add_cyl(0.0, 0.035, -0.145, 0.058, 0.054, 0.14, "cast_iron", segs=16, rx=math.pi * 0.5, bevel=0.006)
    elbow.add_servo_endcap(0.0, 0.035, -0.218, 0.052, depth=0.022, axis="z", side=-1.0, bolt_count=8, mat_cap="cast_iron", mat_ring="anodized_alum")

    # Sculpted tapered cast-orange forearm extending forward (+Z toward pass-through conveyor!)
    elbow.add_tapered_prism(0.0, 0.0, 0.23, 0.122, 0.122, 0.082, 0.082, 0.44, "fanuc_orange", bevel=0.016, segments=3, rx=math.pi * 0.5)
    # J4 Forearm Rotary Drive Seam Collar + 8 Perimeter Flange Bolts (z = 0.24)
    elbow.add_cyl(0.0, 0.0, 0.24, 0.068, 0.068, 0.022, "sheet_charcoal", segs=18, rx=math.pi * 0.5, bevel=0.003)
    elbow.add_cyl(0.0, 0.0, 0.256, 0.062, 0.062, 0.014, "stainless", segs=18, rx=math.pi * 0.5, bevel=0.002)
    for bi in range(8):
        ang = 2.0 * math.pi * bi / 8.0
        elbow.add_cyl(math.cos(ang) * 0.056, math.sin(ang) * 0.056, 0.264, 0.0042, 0.0042, 0.007, "chrome", segs=6, rx=math.pi * 0.5)

    # Spring-Loaded Cable-Retractor Bracket Mounted Atop Elbow (anodized saddle + coiled stainless retractor spring barrel + swivel clamp!)
    elbow.add_box(0.0, 0.115, 0.02, 0.096, 0.058, 0.19, "sheet_charcoal", bevel=0.007, segments=2)
    elbow.add_box(-0.048, 0.158, 0.05, 0.038, 0.044, 0.095, "anodized_alum", bevel=0.004, segments=1)
    # Helical spring-retractor tube + coiled spring collar rings + sliding nylon dress-pack swivel bracket
    elbow.add_cyl(-0.052, 0.168, 0.04, 0.020, 0.020, 0.145, "stainless", segs=14, rx=math.pi * 0.5, bevel=0.003)
    for sp_z in (-0.018, 0.004, 0.026, 0.048, 0.070, 0.092):
        elbow.add_cyl(-0.052, 0.168, sp_z, 0.024, 0.024, 0.009, "chrome", segs=12, rx=math.pi * 0.5)
    elbow.add_cyl(-0.058, 0.168, 0.125, 0.027, 0.027, 0.030, "cast_iron", segs=14, rx=math.pi * 0.5, bevel=0.004)
    # Forearm P-clip support bracket + Festo pneumatic solenoid manifold block on right flank of elbow
    elbow.add_box(0.058, 0.105, 0.05, 0.044, 0.042, 0.092, "anodized_alum", bevel=0.004, segments=1)
    elbow.add_box(0.052, 0.088, 0.25, 0.028, 0.034, 0.028, "cast_iron", bevel=0.003, segments=1)

    # Corrugated Black Polyamide Forearm Dress-Pack Conduit (r=18mm) sweeping cleanly from elbow retractor to gripper!
    elbow.add_corrugated_conduit(
        [
            (-0.078, 0.04, -0.04),
            (-0.086, 0.155, -0.02),
            (-0.068, 0.195,  0.12),
            (-0.060, 0.168,  0.28),
            (-0.044, 0.088,  0.41),
            (-0.024, -0.005, 0.468),
        ],
        radius=0.018,
        rib_amp=0.0040,
        rib_pitch=0.022,
        mat_key="polyamide_corrugated",
        segs=7,
    )
    # Twin Blue & Black Festo Pneumatic Air Lines sweeping cleanly from elbow valve block into dual brass gripper fittings!
    elbow.add_tube_path(
        [
            (0.062, 0.105, 0.08),
            (0.076, 0.140, 0.22),
            (0.068, 0.102, 0.36),
            (0.048, 0.015, 0.455),
            (0.042, -0.018, 0.474),
        ],
        0.0058, "festo_blue", segs=8,
    )
    elbow.add_tube_path(
        [
            (0.048, 0.105, 0.08),
            (0.062, 0.132, 0.22),
            (0.054, 0.094, 0.36),
            (0.034, 0.012, 0.455),
            (0.024, -0.018, 0.474),
        ],
        0.0052, "rubber", segs=8,
    )
    # J5 Wrist Pitch Clevis with Twin Machined Circular Servo-Motor End-Caps (8 Hex Socket-Head Bolts Each!)
    elbow.add_cyl(0.0, 0.0, 0.445, 0.054, 0.050, 0.078, "cast_iron", segs=16, rx=math.pi * 0.5, bevel=0.005)
    elbow.add_servo_endcap( 0.056, 0.0, 0.445, 0.040, depth=0.018, axis="x", side= 1.0, bolt_count=8, mat_cap="cast_iron", mat_ring="stainless")
    elbow.add_servo_endcap(-0.056, 0.0, 0.445, 0.040, depth=0.018, axis="x", side=-1.0, bolt_count=8, mat_cap="cast_iron", mat_ring="stainless")

    # 6-Axis Pneumatic Parallel-Jaw Gripper Actuator Block + Dual Brass Push-to-Connect Festo Air Fittings!
    elbow.add_box(0.0, -0.062, 0.48, 0.162, 0.084, 0.098, "anodized_alum", bevel=0.007, segments=2)
    elbow.add_box(0.0, -0.022, 0.48, 0.118, 0.024, 0.086, "cast_iron", bevel=0.004, segments=1)
    elbow.add_box(0.0, -0.098, 0.48, 0.156, 0.016, 0.044, "stainless", bevel=0.002, segments=1)
    # Brass Festo push-to-connect pneumatic fittings + corrugated gland collar atop gripper actuator
    for fx_g in (0.024, 0.042):
        elbow.add_cyl(fx_g, -0.014, 0.474, 0.0085, 0.0085, 0.018, "brass", segs=6)
        elbow.add_cyl(fx_g, -0.002, 0.474, 0.0070, 0.0070, 0.008, "festo_blue", segs=8)
    elbow.add_cyl(-0.024, -0.010, 0.468, 0.020, 0.020, 0.020, "brass", segs=8)
    # 4 Stainless M4 socket-head screws on front face of gripper actuator block
    for gx_b in (-0.062, 0.062):
        for gy_b in (-0.042, -0.082):
            elbow.add_cyl(gx_b, gy_b, 0.531, 0.0048, 0.0048, 0.006, "chrome", segs=6, rx=math.pi * 0.5)
    # Center brass servo torque driver spindle between the jaws
    elbow.add_cyl(0.0, -0.125, 0.48, 0.013, 0.013, 0.075, "brass", segs=10, bevel=0.002)
    elbow_obj = elbow.build_object(parent=shoulder_obj, loc_gltf=(0.0, 0.54, 0.0))

    # Animated Pneumatic Parallel-Jaw Gripper Fingers (robot_jaw_l, robot_jaw_r) - Machined Anodized Aluminum Finger Pads!
    for jname, jsign in (("robot_jaw_l", -1.0), ("robot_jaw_r", 1.0)):
        jb = IndustrialMeshBuilder(jname, mats)
        # Anodized aluminum L-jaw carrier with chamfered cutout step
        jb.add_box(0.0, -0.045, 0.0, 0.026, 0.105, 0.046, "anodized_alum", bevel=0.004, segments=2)
        jb.add_box(-jsign * 0.011, -0.095, 0.0, 0.036, 0.034, 0.046, "anodized_alum", bevel=0.004, segments=2)
        # Replaceable machined anodized aluminum serrated gripper finger pad + 2 recessed stainless socket-head bolts!
        jb.add_box(-jsign * 0.026, -0.095, 0.0, 0.011, 0.032, 0.042, "machined_alum", bevel=0.002, segments=1)
        for py_s in (-0.104, -0.095, -0.086):
            jb.add_box(-jsign * 0.0315, py_s, 0.0, 0.003, 0.003, 0.038, "chrome", bevel=0.0)
        for pz_b in (-0.012, 0.012):
            jb.add_cyl(jsign * 0.015, -0.095, pz_b, 0.0045, 0.0045, 0.006, "chrome", segs=6, rz=math.pi * 0.5)
        jb.build_object(parent=elbow_obj, loc_gltf=(jsign * 0.050, -0.106, 0.48))

    return root


# ---------------------------------------------------------------------------
# 4. mach_wash: Brushed Stainless Wash Tunnel + Copper Manifold & Bourdon Gauges (matches DSLR ref!)
# ---------------------------------------------------------------------------
def build_mach_wash(mats):
    root = make_empty("mach_wash")
    b = IndustrialMeshBuilder("mach_wash_body", mats)

    # Heavy weathered brushed 316 stainless steel wash cabinet carved around a genuine open pass-through wash tunnel!
    for sx in (-0.42, 0.42):
        for sz in (-0.38, 0.38):
            b.add_cyl(sx, 0.022, sz, 0.048, 0.042, 0.044, "cast_iron", segs=12, bevel=0.003)
            b.add_cyl(sx, 0.060, sz, 0.018, 0.018, 0.042, "chrome", segs=8)
    # Split cabinet around open 3D recessed stainless wash chamber tunnel (y in [0.84, 1.33], z in [-0.25, +0.25], x in [-0.58, +0.58])
    b.add_box(0.0, 0.460,  0.000, 0.92, 0.76, 0.88, "stainless_patina", bevel=0.016, segments=2, uv_scale=1.15)  # Lower sump tank
    b.add_box(0.0, 1.585,  0.000, 0.92, 0.51, 0.88, "stainless_patina", bevel=0.016, segments=2, uv_scale=1.15)  # Upper spray plenum
    b.add_box(0.0, 1.085,  0.345, 0.92, 0.49, 0.19, "stainless_patina", bevel=0.010, segments=1, uv_scale=1.15)  # Front (+Z) wall
    b.add_box(0.0, 1.085, -0.345, 0.92, 0.49, 0.19, "stainless_patina", bevel=0.010, segments=1, uv_scale=1.15)  # Rear (-Z) wall
    # Welded stainless top crown lip & lower dark oil-patina sump drip rail catching specular bevel rim highlights
    b.add_box(0.0, 1.855, 0.0, 0.96, 0.036, 0.92, "stainless", bevel=0.008, segments=2)
    b.add_box(0.0, 0.105, 0.0, 0.96, 0.052, 0.92, "cast_iron", bevel=0.006, segments=1)
    b.add_box(0.0, 0.138, 0.0, 0.94, 0.022, 0.90, "rubber", bevel=0.003, segments=1)
    # Corner vertical stainless weld-seam trim strips + perimeter corner hex bolt arrays & subtle welded gusset fillets!
    for sx in (-0.455, 0.455):
        sgn_x = 1.0 if sx > 0 else -1.0
        for sz in (-0.435, 0.435):
            sgn_z = 1.0 if sz > 0 else -1.0
            b.add_box(sx, 0.96, sz, 0.022, 1.72, 0.022, "stainless", bevel=0.004, segments=1)
            for by_b in (0.24, 0.62, 1.00, 1.38, 1.74):
                b.add_cyl(sx, by_b, sz + sgn_z * 0.012, 0.0068, 0.0068, 0.008, "chrome", segs=6, rx=math.pi * 0.5)
            # Subtle welded stainless triangular gusset fillets at top crown, lower plinth & leveling-foot frame junctions
            b.add_gusset_bracket(sx, 1.836, sz + sgn_z * 0.006, 0.064, 0.064, 0.010, plane="xy", sign_a=-sgn_x, sign_b=-1.0, mat_key="stainless")
            b.add_gusset_bracket(sx, 0.148, sz + sgn_z * 0.006, 0.056, 0.056, 0.010, plane="xy", sign_a=-sgn_x, sign_b=1.0, mat_key="stainless")
            b.add_gusset_bracket(sx + sgn_x * 0.006, 1.836, sz, 0.060, 0.060, 0.010, plane="yz", sign_a=-1.0, sign_b=-sgn_z, mat_key="stainless")
            b.add_gusset_bracket(sx + sgn_x * 0.006, 0.148, sz, 0.052, 0.052, 0.010, plane="yz", sign_a=1.0, sign_b=-sgn_z, mat_key="stainless")
    # Welded stainless triangular brace fillets under inlet/outlet conveyor tunnel shroud hoods
    for sign_x in (-1.0, 1.0):
        for sz_g in (-0.255, 0.255):
            b.add_gusset_bracket(sign_x * 0.466, 0.816, sz_g, 0.072, 0.072, 0.012, plane="xy", sign_a=sign_x, sign_b=-1.0, mat_key="stainless")
            b.add_gusset_bracket(sign_x * 0.466, 1.356, sz_g, 0.068, 0.068, 0.012, plane="xy", sign_a=sign_x, sign_b=1.0, mat_key="stainless")
    # Top crown perimeter stainless hex flange bolts
    for bx_t in (-0.38, -0.14, 0.14, 0.38):
        b.add_cyl(bx_t, 1.855, 0.464, 0.007, 0.007, 0.008, "chrome", segs=6, rx=math.pi * 0.5)

    # Genuine Open 3D Recessed Brushed-316 Stainless Wash Chamber Interior (>0.55m deep pass-through!)
    # Bright brushed stainless interior side lining, ceiling reflector & sump drain deck so HDRI bounce illuminates chamber depth
    b.add_box(0.0, 1.085,  0.244, 1.08, 0.46, 0.012, "stainless", bevel=0.002, segments=1, uv_scale=1.4)
    b.add_box(0.0, 1.085, -0.244, 1.08, 0.46, 0.012, "stainless", bevel=0.002, segments=1, uv_scale=1.4)
    b.add_box(0.0, 1.320,  0.000, 1.08, 0.014, 0.48, "stainless", bevel=0.002, segments=1, uv_scale=1.4)
    b.add_box(0.0, 0.836,  0.000, 1.10, 0.018, 0.48, "stainless_patina", bevel=0.003, segments=1, uv_scale=1.4)
    # Internal stainless conveyor guide rails & 4 pass-through stainless rollers inside the open wash chamber
    for rz_g in (-0.215, 0.215):
        b.add_box(0.0, 0.868, rz_g, 1.06, 0.032, 0.018, "galv_steel", bevel=0.002, segments=1)
    for rx_in in (-0.36, -0.12, 0.12, 0.36):
        b.add_cyl(rx_in, 0.855, 0.0, 0.026, 0.026, 0.42, "conv_roller", segs=12, rx=math.pi * 0.5, bevel=0.003, uv_mode="cyl_len")
    # Internal overhead stainless steel wash spray header pipe + transverse spray arches + 3 turned brass mist spray nozzles!
    # Positioned at y=1.205 and x=-0.34/-0.12/+0.14 so the stainless header & brass nozzles are unmistakably visible from eye-level!
    b.add_cyl(0.0, 1.205, 0.0, 0.016, 0.016, 0.86, "stainless", segs=12, rz=math.pi * 0.5, bevel=0.002)
    b.add_cyl(0.0, 1.265, 0.0, 0.014, 0.014, 0.110, "stainless", segs=10)
    for hx_cl in (-0.34, 0.34):
        b.add_box(hx_cl, 1.262, 0.0, 0.024, 0.112, 0.036, "cast_iron", bevel=0.002, segments=1)
    for nx_spr in (-0.34, -0.12, 0.14):
        # Overhead downward-pointing brass mist nozzle (hex union collar + flared brass atomizing tip)
        b.add_cyl(nx_spr, 1.182, 0.0, 0.015, 0.015, 0.028, "brass", segs=6, bevel=0.002)
        b.add_cyl(nx_spr, 1.154, 0.0, 0.012, 0.007, 0.028, "brass", segs=10, bevel=0.002)
    # Transverse stainless mist arch near inlet (-0.32) with angled side brass nozzles clearly visible inside tunnel mouth!
    b.add_cyl(-0.32, 1.205, 0.0, 0.012, 0.012, 0.42, "stainless", segs=10, rx=math.pi * 0.5)
    for sz_n in (-0.20, 0.20):
        b.add_cyl(-0.32, 1.11, sz_n, 0.012, 0.012, 0.19, "stainless", segs=10)
        b.add_cyl(-0.32, 1.07, sz_n * 0.86, 0.012, 0.007, 0.028, "brass", segs=8, rx=(math.pi * 0.42 if sz_n > 0 else -math.pi * 0.42))
    # Subtle recessed overhead wash-chamber bounce light strip illuminating brushed stainless interior walls
    b.add_box(0.0, 1.310, -0.135, 0.84, 0.012, 0.052, "wash_chamber_light", bevel=0.002, segments=1)
    b.add_box(0.0, 1.310,  0.135, 0.84, 0.012, 0.052, "wash_chamber_light", bevel=0.002, segments=1)

    # Hollow 3D Brushed-Stainless Inlet (-X) and Outlet (+X) Conveyor Tunnel Shrouds + Split Wet Rubber Strip Curtains!
    for sign_x in (-1.0, 1.0):
        # 4-sided bolted stainless perimeter flange collar (open center, ZERO opaque flat-black block!)
        fx_col = sign_x * 0.468
        b.add_box(fx_col, 1.355,  0.000, 0.024, 0.056, 0.62, "stainless", bevel=0.004, segments=1)
        b.add_box(fx_col, 0.818,  0.000, 0.024, 0.046, 0.62, "stainless", bevel=0.004, segments=1)
        b.add_box(fx_col, 1.086,  0.282, 0.024, 0.490, 0.056, "stainless", bevel=0.004, segments=1)
        b.add_box(fx_col, 1.086, -0.282, 0.024, 0.490, 0.056, "stainless", bevel=0.004, segments=1)
        for rz in (-0.27, 0.0, 0.27):
            for ry in (0.818, 1.355):
                b.add_cyl(sign_x * 0.482, ry, rz, 0.007, 0.007, 0.010, "cast_iron", segs=6, rz=math.pi * 0.5)
        # 4-sided hollow stainless hood shroud extending 0.12m proud of cabinet wall (x from +-0.46 to +-0.58)
        sx_sh = sign_x * 0.525
        b.add_box(sx_sh, 1.342,  0.000, 0.125, 0.026, 0.54, "stainless_patina", bevel=0.005, segments=1)  # Top shroud hood
        b.add_box(sx_sh, 0.828,  0.000, 0.125, 0.022, 0.54, "stainless_patina", bevel=0.005, segments=1)  # Bottom drip lip
        b.add_box(sx_sh, 1.085,  0.262, 0.125, 0.490, 0.024, "stainless_patina", bevel=0.005, segments=1)  # Front shroud wall
        b.add_box(sx_sh, 1.085, -0.262, 0.125, 0.490, 0.024, "stainless_patina", bevel=0.005, segments=1)  # Rear shroud wall
        # Lower tunnel splash drip seal gasket (keeps mat_rubber_wet cleanly grounded on drip apron!)
        b.add_box(sx_sh, 0.840, 0.0, 0.022, 0.010, 0.50, "rubber_wet", bevel=0.002, segments=1)
        # Stainless top strip-curtain retainer bar + hex rivets + 8 overlapping vertical gravity-draped translucent PVC strips!
        cx_curt = sign_x * 0.538
        b.add_box(cx_curt, 1.320, 0.0, 0.020, 0.026, 0.50, "stainless", bevel=0.002, segments=1)
        for rz_rv in (-0.21, -0.15, -0.09, -0.03, 0.03, 0.09, 0.15, 0.21):
            b.add_cyl(cx_curt + sign_x * 0.011, 1.320, rz_rv, 0.004, 0.004, 0.005, "cast_iron", segs=6, rz=math.pi * 0.5)
        # (z_pos, strip_length_y, bottom_4cm_catenary_bend_x) - clean straight horizontal bottom hem with zero jagged staircase!
        strip_specs = [
            (-0.210, 0.402,  0.002),
            (-0.150, 0.402,  0.004),
            (-0.090, 0.402,  0.009),
            (-0.030, 0.402,  0.015),
            ( 0.030, 0.402,  0.015),
            ( 0.090, 0.402,  0.009),
            ( 0.150, 0.402,  0.004),
            ( 0.210, 0.402,  0.002),
        ]
        for idx_st, (sz_st, sh_st, bend_mag) in enumerate(strip_specs):
            # Subtle +/-2mm X stagger for authentic overlapping clear vinyl curtain strips without jagged alpha noise
            x_stag = cx_curt + (0.002 if (idx_st % 2 == 0) else -0.002)
            bend_x = bend_mag if sign_x > 0 else bend_mag * 0.65
            b.add_pvc_strip(
                x_stag,
                1.312,
                sz_st,
                width_z=0.064,
                length_y=sh_st,
                thickness_x=0.003,
                bend_bottom_x=bend_x,
                bend_zone=0.042,
                mat_key="pvc_curtain",
                segs_y=8,
            )

    # Real 3D Recessed Double Maintenance Doors on Front (+Z) with Micro-Beveled Frame Lip, Neoprene Gasket, Twin-Leaf Barrel Hinges & Stainless Compression Latches!
    b.add_box(-0.20, 1.08, 0.440, 0.40, 1.28, 0.016, "rubber", bevel=0.002, segments=1)
    # Outer micro-beveled 316 stainless perimeter door frame (4 beveled stiles & rails framing a stepped inner brushed skin!)
    b.add_box(-0.20, 1.08, 0.451, 0.368, 1.225, 0.018, "stainless_patina", bevel=0.007, segments=2, uv_scale=1.35)
    b.add_box(-0.20, 1.675, 0.461, 0.356, 0.030, 0.010, "stainless", bevel=0.004, segments=2)
    b.add_box(-0.20, 0.485, 0.461, 0.356, 0.030, 0.010, "stainless", bevel=0.004, segments=2)
    b.add_box(-0.368, 1.08, 0.461, 0.030, 1.215, 0.010, "stainless", bevel=0.004, segments=2)
    b.add_box(-0.032, 1.08, 0.461, 0.030, 1.215, 0.010, "stainless", bevel=0.004, segments=2)
    b.add_box(-0.20, 1.08, 0.462, 0.298, 1.135, 0.006, "stainless_patina", bevel=0.004, segments=2, uv_scale=1.55)
    # 3 Stainless barrel hinges with bolted hinge leaf plates along left door outer edge + 2 raised stainless compression latches
    for hy in (0.64, 1.08, 1.52):
        b.add_box(-0.382, hy, 0.459, 0.032, 0.062, 0.008, "stainless", bevel=0.002, segments=1)
        b.add_cyl(-0.395, hy, 0.463, 0.010, 0.010, 0.062, "chrome", segs=12, bevel=0.002)
    for ly in (0.72, 1.44):
        b.add_compression_latch(-0.056, ly, 0.467, facing="z_pos")

    # Left (-X) Service Access Hatches ABOVE & BELOW the open conveyor wash tunnel with Physical Micro-Beveled Door Frames, Barrel Hinges & Stainless Compression Latches!
    for dz_d in (-0.21, 0.21):
        # Dark neoprene perimeter weather gasket
        b.add_box(-0.461, 1.59, dz_d, 0.012, 0.39, 0.375, "rubber", bevel=0.002, segments=1)
        # Main micro-beveled brushed-316 stainless door slab
        b.add_box(-0.471, 1.59, dz_d, 0.016, 0.352, 0.342, "stainless_patina", bevel=0.006, segments=2, uv_scale=1.45)
        # Raised micro-beveled perimeter flange frame around each door (creates crisp 3D shadow reveal & rim glint, zero flat gray square!)
        b.add_box(-0.481, 1.752, dz_d, 0.009, 0.024, 0.336, "stainless", bevel=0.004, segments=2)
        b.add_box(-0.481, 1.428, dz_d, 0.009, 0.024, 0.336, "stainless", bevel=0.004, segments=2)
        b.add_box(-0.481, 1.590, dz_d - 0.156, 0.009, 0.342, 0.024, "stainless", bevel=0.004, segments=2)
        b.add_box(-0.481, 1.590, dz_d + 0.156, 0.009, 0.342, 0.024, "stainless", bevel=0.004, segments=2)
        # Stepped recessed brushed-316 inner skin catching anisotropic horizontal reflections
        b.add_box(-0.480, 1.59, dz_d, 0.005, 0.288, 0.278, "stainless_patina", bevel=0.004, segments=2, uv_scale=1.75)
        # Twin stainless barrel hinges + leaf mounting plates on outer door stile
        hz_edge = -0.386 if dz_d < 0 else 0.386
        hz_leaf = -0.372 if dz_d < 0 else 0.372
        for hy_u in (1.485, 1.695):
            b.add_box(-0.481, hy_u, hz_leaf, 0.008, 0.048, 0.026, "stainless", bevel=0.002, segments=1)
            b.add_cyl(-0.486, hy_u, hz_edge, 0.009, 0.009, 0.050, "chrome", segs=12, bevel=0.002)
    # Raised stainless Southco compression latches meeting cleanly at the center vertical seam
    b.add_compression_latch(-0.485, 1.59, -0.068, facing="x_neg")
    b.add_compression_latch(-0.485, 1.59,  0.068, facing="x_neg")
    # Lower sump inspection hatch cleanly below tunnel drip apron with micro-beveled frame, twin bottom hinges & stainless latches
    b.add_box(-0.461, 0.46, 0.0, 0.012, 0.565, 0.685, "rubber", bevel=0.002, segments=1)
    b.add_box(-0.471, 0.46, 0.0, 0.016, 0.520, 0.640, "stainless_patina", bevel=0.007, segments=2, uv_scale=1.35)
    b.add_box(-0.481, 0.706, 0.0, 0.009, 0.026, 0.630, "stainless", bevel=0.004, segments=2)
    b.add_box(-0.481, 0.214, 0.0, 0.009, 0.026, 0.630, "stainless", bevel=0.004, segments=2)
    b.add_box(-0.481, 0.460, -0.305, 0.009, 0.512, 0.026, "stainless", bevel=0.004, segments=2)
    b.add_box(-0.481, 0.460,  0.305, 0.009, 0.512, 0.026, "stainless", bevel=0.004, segments=2)
    b.add_box(-0.480, 0.460, 0.0, 0.005, 0.448, 0.568, "stainless_patina", bevel=0.004, segments=2, uv_scale=1.55)
    for hz_lo in (-0.22, 0.22):
        b.add_box(-0.481, 0.214, hz_lo, 0.008, 0.026, 0.056, "stainless", bevel=0.002, segments=1)
        b.add_cyl(-0.486, 0.200, hz_lo, 0.009, 0.009, 0.058, "chrome", segs=12, rx=math.pi * 0.5, bevel=0.002)
    b.add_compression_latch(-0.485, 0.59, -0.24, facing="x_neg")
    b.add_compression_latch(-0.485, 0.59,  0.24, facing="x_neg")

    # Extensive Flanged Copper Manifold Plumbing + Brass Hex Pipe Unions + Quarter-Turn Ball Valves + Wall Pipe Clamps (matches DSLR ref!)
    b.add_tube_path([(0.20, 0.16, 0.48), (0.20, 1.88, 0.48), (0.20, 1.94, 0.20), (0.20, 1.84, 0.05)], 0.018, "copper", segs=12)
    b.add_tube_path([(0.34, 0.16, 0.48), (0.34, 1.84, 0.48), (0.34, 1.90, 0.22), (0.34, 1.82, 0.08)], 0.016, "copper", segs=12)
    b.add_tube_path([(0.06, 1.26, 0.48), (0.40, 1.26, 0.48)], 0.015, "copper", segs=10)
    b.add_tube_path([(0.06, 0.72, 0.48), (0.40, 0.72, 0.48)], 0.015, "copper", segs=10)
    b.add_tube_path([(0.06, 1.44, 0.48), (0.38, 1.44, 0.48)], 0.013, "copper", segs=10)
    # Flanged hexagonal brass pipe unions, elbows & tee fittings + wall stand-off saddle clamps
    for vx, vy in ((0.20, 1.26), (0.34, 1.26), (0.20, 0.72), (0.34, 0.72), (0.20, 1.44), (0.34, 1.44), (0.20, 0.44), (0.34, 0.44)):
        b.add_cyl(vx, vy, 0.48, 0.028, 0.028, 0.044, "brass", segs=6, bevel=0.003)
        b.add_cyl(vx, vy + 0.028, 0.48, 0.024, 0.024, 0.014, "copper", segs=12, bevel=0.002)
        b.add_cyl(vx, vy - 0.028, 0.48, 0.024, 0.024, 0.014, "copper", segs=12, bevel=0.002)
    # Wall stand-off pipe bracket clamps anchoring copper risers cleanly to stainless cabinet
    for cy_cl in (0.42, 1.06, 1.72):
        b.add_box(0.27, cy_cl, 0.452, 0.24, 0.024, 0.036, "cast_iron", bevel=0.003, segments=1)
    # Quarter-turn red/yellow industrial ball-valve lever handles on copper manifold
    b.add_box(0.20, 1.14, 0.515, 0.014, 0.072, 0.018, "tool_red", bevel=0.003, segments=1)
    b.add_box(0.34, 1.14, 0.515, 0.014, 0.072, 0.018, "safety_yellow", bevel=0.003, segments=1)
    b.add_box(0.20, 0.62, 0.515, 0.014, 0.064, 0.018, "tool_red", bevel=0.003, segments=1)
    # Twin Circular Curved-Glass Bourdon Pressure Gauges mounted prominently on front-right manifold (matches DSLR ref!)
    b.add_pressure_gauge(0.15, 1.56, 0.482, radius=0.048)
    b.add_pressure_gauge(0.31, 1.56, 0.482, radius=0.048)
    # Industrial muted SMC steel-blue pneumatic FRL filter-regulator block (#2c5878) + threaded brass air fittings & clear polycarbonate bowls!
    b.add_box(0.23, 0.96, 0.482, 0.165, 0.118, 0.066, "frl_blue", bevel=0.006, segments=2)
    b.add_box(0.23, 0.96, 0.514, 0.112, 0.072, 0.008, "cast_iron", bevel=0.002, segments=1)
    # Threaded brass hex air inlet/outlet fittings flanking the FRL manifold
    for bx_f in (0.136, 0.324):
        b.add_cyl(bx_f, 0.96, 0.482, 0.017, 0.017, 0.026, "brass", segs=6, rz=math.pi * 0.5, bevel=0.002)
        b.add_cyl(bx_f + (-0.018 if bx_f < 0.23 else 0.018), 0.96, 0.482, 0.011, 0.011, 0.020, "brass", segs=10, rz=math.pi * 0.5)
    # Knurled black regulator pressure adjustment knobs on top
    b.add_cyl(0.19, 1.05, 0.482, 0.020, 0.022, 0.045, "cast_iron", segs=12, bevel=0.003)
    b.add_cyl(0.27, 1.05, 0.482, 0.020, 0.022, 0.045, "cast_iron", segs=12, bevel=0.003)
    # Twin clear polycarbonate filter/lubricator bowls + internal brass sintered filter elements + chrome guard rings
    for fx in (0.19, 0.27):
        b.add_cyl(fx, 0.85, 0.482, 0.024, 0.021, 0.105, "glass_polycarb", segs=14, bevel=0.002)
        b.add_cyl(fx, 0.855, 0.482, 0.014, 0.012, 0.082, "brass", segs=10)
        b.add_cyl(fx, 0.895, 0.482, 0.026, 0.026, 0.012, "stainless", segs=14, bevel=0.002)
        b.add_cyl(fx, 0.815, 0.482, 0.023, 0.023, 0.010, "stainless", segs=14, bevel=0.002)
        b.add_cyl(fx, 0.79, 0.482, 0.015, 0.011, 0.022, "brass", segs=8)
    # Curved braided stainless & muted steel-blue pneumatic hoses looping from FRL block & manifold into cabinet side!
    b.add_tube_path([(0.32, 0.94, 0.49), (0.43, 0.90, 0.47), (0.48, 0.98, 0.34), (0.46, 1.08, 0.24)], 0.011, "braided_hose", segs=8)
    b.add_tube_path([(0.32, 0.98, 0.49), (0.41, 1.05, 0.48), (0.47, 1.14, 0.36)], 0.009, "frl_blue", segs=8)
    b.add_tube_path([(0.12, 0.72, 0.48), (0.04, 0.56, 0.47), (0.06, 0.34, 0.46), (0.14, 0.24, 0.45)], 0.011, "braided_hose", segs=8)
    b.add_cyl(0.46, 1.08, 0.24, 0.016, 0.016, 0.020, "brass", segs=6, rz=math.pi * 0.5)
    # Articulated black corrugated cable drag chain (e-chain loop) + brushed guide trough on right flank (matches DSLR ref!)
    b.add_box(0.485, 1.28, 0.18, 0.036, 0.042, 0.52, "stainless", bevel=0.003, segments=1)
    b.add_tube_path([(0.49, 1.32, 0.38), (0.50, 1.32, 0.12), (0.51, 1.40, 0.04), (0.50, 1.48, 0.12), (0.48, 1.48, 0.36)], 0.020, "drag_chain_black", segs=8)
    # Subtle dark rubber wear/grime backing plates around front door latches
    for ly in (0.72, 1.44):
        b.add_box(-0.042, ly, 0.463, 0.064, 0.118, 0.004, "cast_iron", bevel=0.001, segments=1)

    # Overhead Brushed Stainless Steam Extraction Duct Stack + Bolted Circular Flange Collar
    b.add_cyl(-0.18, 1.88, -0.14, 0.165, 0.165, 0.055, "cast_iron", segs=18, bevel=0.005)
    b.add_cyl(-0.18, 2.22, -0.14, 0.132, 0.132, 0.62, "stainless_patina", segs=18, bevel=0.006)
    b.add_cyl(-0.18, 2.18, -0.14, 0.142, 0.142, 0.022, "stainless", segs=18, bevel=0.003)

    add_stack_light_tower(b, root, mats, "wash_beacon", 0.0, 1.86, 0.34)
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
            b.add_cyl(sx, 0.014, sz, 0.048, 0.048, 0.026, "cast_iron", segs=10)
    b.add_box(0.0, 0.44, -0.04, 0.86, 0.78, 0.78, "sheet_charcoal", bevel=0.018, segments=2)
    # Recessed gasketed lower service door + sculpted 3D latches on lower leak cabinet
    b.add_box(0.0, 0.44, 0.354, 0.68, 0.60, 0.012, "rubber", bevel=0.002, segments=1)
    b.add_box(0.0, 0.44, 0.364, 0.64, 0.56, 0.018, "stainless_patina", bevel=0.007, segments=2)
    b.add_compression_latch(-0.24, 0.44, 0.376, facing="z_pos")
    b.add_compression_latch( 0.24, 0.44, 0.376, facing="z_pos")
    b.add_box(0.0, 0.86, 0.0, 0.94, 0.065, 0.86, "stainless_patina", bevel=0.008, segments=2)

    # Twin Vertical Brushed-Aluminum Pneumatic Clamping Cylinders + 4 Chrome Guide Tie-Rods
    for sx in (-0.30, 0.30):
        for sz in (-0.24, 0.24):
            b.add_cyl(sx, 1.32, sz, 0.026, 0.026, 0.92, "chrome", segs=14, bevel=0.003)
        b.add_cyl(sx, 1.62, 0.0, 0.052, 0.052, 0.34, "machined_alum", segs=16, bevel=0.005)
        b.add_box(sx, 1.44, 0.0, 0.118, 0.024, 0.118, "cast_iron", bevel=0.003)
    b.add_box(0.0, 1.80, 0.0, 0.78, 0.12, 0.62, "stainless_patina", bevel=0.014, segments=2)
    b.add_cyl(0.0, 1.96, 0.0, 0.088, 0.088, 0.22, "cast_iron", segs=16, bevel=0.008)

    # Twin Black Corrugated Energy Drag Chains curving smoothly over linear guide rails (exact DSLR ref detail!)
    b.add_tube_path([(-0.34, 1.06, 0.32), (0.04, 1.06, 0.32), (0.24, 1.18, 0.32), (0.22, 1.34, 0.32), (-0.06, 1.38, 0.32), (-0.28, 1.38, 0.32)], 0.032, "drag_chain_black", segs=8)
    b.add_tube_path([(-0.24, 1.46, 0.26), (0.08, 1.46, 0.26), (0.28, 1.56, 0.26), (0.26, 1.68, 0.26), (0.02, 1.72, 0.26)], 0.026, "drag_chain_black", segs=8)
    # Brushed stainless linear guide rails supporting the drag chains
    b.add_box(0.0, 1.02, 0.32, 0.84, 0.045, 0.055, "stainless", bevel=0.004)
    b.add_box(0.0, 1.40, 0.26, 0.78, 0.040, 0.048, "stainless", bevel=0.004)

    # Recessed Stainless & Polycarbonate Pneumatic Test Chamber
    b.add_box(0.0, 1.24, -0.22, 0.60, 0.72, 0.08, "stainless_patina", bevel=0.010)
    b.add_box(0.0, 1.24, 0.04, 0.54, 0.64, 0.44, "glass_cnc_window", bevel=0.005, segments=1)

    # Flanged Copper Manifold Plumbing + Pressurized Helium Cylinder + Brass Unions + Blue Pneumatic Solenoid Block
    b.add_cyl(-0.36, 1.16, -0.34, 0.082, 0.082, 0.68, "rack_blue", segs=16, bevel=0.012)
    b.add_cyl(-0.36, 1.54, -0.34, 0.034, 0.022, 0.085, "brass", segs=12, bevel=0.004)
    b.add_tube_path([(-0.36, 1.58, -0.34), (-0.30, 1.68, -0.24), (-0.14, 1.64, -0.16), (-0.08, 1.48, -0.12)], 0.016, "copper", segs=10)
    b.add_tube_path([( 0.32, 0.90, -0.32), ( 0.32, 1.48, -0.32), ( 0.18, 1.56, -0.18)], 0.016, "copper", segs=10)
    b.add_cyl(0.32, 1.22, -0.32, 0.026, 0.026, 0.040, "brass", segs=6, bevel=0.003)
    b.add_box(-0.34, 1.10, 0.34, 0.12, 0.11, 0.06, "nozzle_blue", bevel=0.005)

    # Front Instrument Bridge Panel: Recessed Bezel Digital Helium Mass-Spec Screen + Reflective Glass + Circular Bourdon Gauges
    b.add_box(0.0, 1.82, 0.34, 0.66, 0.25, 0.074, "sheet_charcoal", bevel=0.012, rx=-0.16)
    b.add_box(0.0, 1.82, 0.376, 0.34, 0.205, 0.010, "cast_iron", bevel=0.003, rx=-0.16)
    b.add_box(0.0, 1.82, 0.380, 0.305, 0.175, 0.004, "hmi_leak", bevel=0.0, rx=-0.16, uv_mode="panel_z")
    b.add_box(0.0, 1.82, 0.384, 0.310, 0.180, 0.003, "glass_screen", bevel=0.001, rx=-0.16)
    for gx in (-0.24, 0.24):
        b.add_pressure_gauge(gx, 1.82, 0.378, radius=0.052, tilt_rx=-0.16)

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

    # Stacked real CC0 Poly Haven scanned corrugated shipping cartons (4 dye-lot variants with organic yaw jitter!)
    carton_mats_pal = ("carton_a", "carton_b", "carton_c", "carton_d")
    box_idx = 0
    for cy in range(2):
        for cx in (-0.18, 0.18):
            for cz in (-0.17, 0.17):
                cmat = carton_mats_pal[(box_idx + cy) % 4]
                qturn = (box_idx % 4) * (math.pi * 0.5)
                yaw_jit = qturn + ((box_idx * 17) % 7 - 3) * 0.015
                cw, cd = (0.31, 0.33) if (box_idx % 2 == 1) else (0.33, 0.31)
                add_polyhaven_carton(
                    root, f"palletizer_carton_{box_idx}", cmat,
                    px + cx, py + 0.224 + cy * 0.236, pz + cz,
                    cw, 0.232, cd, ry=yaw_jit,
                )
                box_idx += 1

    # Heavy Chamfered Structural Gantry Frame (4 scuffed orange columns with z_cuts for silky Cycles AO + baseplates + hex bolts)
    for sx in (-0.43, 0.43):
        for sz in (-0.42, 0.42):
            b.add_box(sx, 1.04, sz, 0.09, 1.76, 0.09, "fanuc_orange_scuffed", bevel=0.012, segments=2, z_cuts=5)
            b.add_box(sx, 0.255, sz, 0.15, 0.028, 0.15, "cast_iron", bevel=0.003, segments=1)
            for bx_a in (-0.052, 0.052):
                for bz_a in (-0.052, 0.052):
                    b.add_cyl(sx + bx_a, 0.276, sz + bz_a, 0.009, 0.009, 0.014, "chrome", segs=6)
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
    hd.add_box(0.0, 0.22, 0.0, 0.26, 0.12, 0.86, "fanuc_orange_scuffed", bevel=0.012, segments=2)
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
            b.add_box(sx, 0.22, sz, 0.092, 0.22, 0.092, "safety_yellow_scuffed", bevel=0.006)
            b.add_box(sx, 0.016, sz, 0.145, 0.028, 0.145, "cast_iron", bevel=0.003)
            for bx_a in (-0.05, 0.05):
                b.add_cyl(sx + bx_a, 0.036, sz, 0.009, 0.009, 0.014, "chrome", segs=6)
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

    # Clean Industrial Powder-Coated Safety-Yellow Sheet Metal & Matte-Charcoal Heavy Industrial AGV (local +X is forward)
    b.add_box(0.0, 0.145, 0.0, 1.16, 0.115, 0.76, "sheet_charcoal", bevel=0.020, segments=2, z_cuts=2)
    b.add_tapered_prism(0.0, 0.262, 0.0, 1.16, 0.77, 1.07, 0.71, 0.142, "agv_yellow", bevel=0.022, segments=3)
    # Recessed bolted side access panels + dark shadow seam + corner stainless hex screws + E-stop button (zero muddy grime!)
    for sz in (-0.388, 0.388):
        sgn_z = 1.0 if sz > 0 else -1.0
        # Recessed dark perimeter frame & flush beveled safety-yellow bolted access door
        b.add_box(-0.04, 0.260, sz, 0.46, 0.096, 0.014, "cast_iron", bevel=0.003, segments=1)
        b.add_box(-0.04, 0.260, sz + sgn_z * 0.007, 0.43, 0.082, 0.010, "agv_yellow", bevel=0.004, segments=2)
        for bx_p in (-0.235, 0.155):
            for by_p in (0.228, 0.292):
                b.add_cyl(bx_p, by_p, sz + sgn_z * 0.013, 0.0055, 0.0055, 0.006, "chrome", segs=6, rx=math.pi * 0.5)
        # Side dark cast-iron rub rail + recessed red E-stop mushroom
        b.add_box(0.0, 0.198, sz + sgn_z * 0.002, 0.94, 0.028, 0.018, "cast_iron", bevel=0.004, segments=1)
        b.add_cyl(0.28, 0.262, sz + sgn_z * 0.014, 0.017, 0.019, 0.018, "led_red", segs=12, rx=math.pi * 0.5)

    # Full Continuous Black Rubber Perimeter Bumper Skirt wrapping Front (+X), Rear (-X), and Lower Flanks (-Z/+Z)
    b.add_box( 0.596, 0.128, 0.0, 0.056, 0.092, 0.78, "rubber_bumper_scuffed", bevel=0.012, segments=2, z_cuts=2)
    b.add_box(-0.596, 0.128, 0.0, 0.056, 0.092, 0.78, "rubber_bumper_scuffed", bevel=0.012, segments=2, z_cuts=2)
    for sz_sk in (-0.394, 0.394):
        b.add_box(0.0, 0.126, sz_sk, 1.15, 0.072, 0.036, "rubber_bumper_scuffed", bevel=0.009, segments=2)
    # Recessed Cast-Iron LiDAR Sensor Coves with Protective Overhang Brows on Front (+X) & Rear (-X)
    b.add_box( 0.535, 0.246, 0.0, 0.118, 0.098, 0.27, "cast_iron", bevel=0.010, segments=2)
    b.add_box(-0.535, 0.246, 0.0, 0.118, 0.098, 0.27, "cast_iron", bevel=0.010, segments=2)
    b.add_box( 0.558, 0.296, 0.0, 0.096, 0.018, 0.25, "sheet_charcoal", bevel=0.004, segments=1)
    b.add_box(-0.558, 0.296, 0.0, 0.096, 0.018, 0.25, "sheet_charcoal", bevel=0.004, segments=1)
    # Restrained physical industrial amber front marker LEDs & red rear brake LEDs (<= 0.80 emissive, zero neon bloom!)
    b.add_box( 0.595, 0.248, -0.24, 0.020, 0.024, 0.11, "agv_led_amber", bevel=0.003)
    b.add_box( 0.595, 0.248,  0.24, 0.020, 0.024, 0.11, "agv_led_amber", bevel=0.003)
    b.add_box(-0.595, 0.248, -0.24, 0.020, 0.024, 0.11, "agv_led_red", bevel=0.003)
    b.add_box(-0.595, 0.248,  0.24, 0.020, 0.024, 0.11, "agv_led_red", bevel=0.003)

    # Lower Scissor Lift Frame Base inside chassis recess
    for sz in (-0.26, 0.26):
        b.add_box(0.0, 0.345, sz, 0.62, 0.028, 0.024, "cast_iron", bevel=0.004, rz=0.18)
        b.add_box(0.0, 0.345, sz, 0.62, 0.028, 0.024, "galv_steel", bevel=0.004, rz=-0.18)

    # Rear Safety Mast, E-Stop Button & Restrained Amber Beacon Dome
    b.add_box(-0.50, 0.58, 0.0, 0.064, 0.56, 0.068, "sheet_charcoal", bevel=0.009)
    b.add_cyl(-0.50, 0.88, 0.0, 0.044, 0.040, 0.088, "agv_led_amber", segs=16, bevel=0.006)
    b.add_cyl(-0.50, 0.935, 0.0, 0.048, 0.044, 0.020, "cast_iron", segs=16, bevel=0.003)
    b.add_cyl(-0.54, 0.62, 0.0, 0.020, 0.024, 0.028, "agv_led_red", segs=12, rz=math.pi * 0.5)
    b.build_object(parent=root)

    # Animated Children 1..4: 4 Crisp Chamfered Polyurethane Drive Wheels with Machined Aluminum Hubs & Lug Bolts (radius = 0.095m!)
    wheel_specs = [
        ("agv_wheel_fl", ( 0.36, 0.095, -0.35)),
        ("agv_wheel_fr", ( 0.36, 0.095,  0.35)),
        ("agv_wheel_rl", (-0.36, 0.095, -0.35)),
        ("agv_wheel_rr", (-0.36, 0.095,  0.35)),
    ]
    for wname, wpos in wheel_specs:
        wb = IndustrialMeshBuilder(wname, mats)
        wb.add_cyl(0.0, 0.0, 0.0, 0.095, 0.095, 0.078, "polyurethane_wheel", segs=22, rx=math.pi * 0.5, bevel=0.016)
        wb.add_cyl(0.0, 0.0, 0.0, 0.060, 0.060, 0.082, "cast_iron", segs=18, rx=math.pi * 0.5, bevel=0.005)
        wb.add_cyl(0.0, 0.0, 0.0, 0.050, 0.050, 0.086, "stainless", segs=16, rx=math.pi * 0.5, bevel=0.004)
        wb.add_cyl(0.0, 0.0, 0.0, 0.020, 0.020, 0.092, "cast_iron", segs=12, rx=math.pi * 0.5, bevel=0.003)
        for sp_i in range(4):
            ang = sp_i * math.pi * 0.5 + math.pi * 0.25
            wb.add_cyl(math.cos(ang) * 0.034, math.sin(ang) * 0.034, 0.0, 0.006, 0.006, 0.090, "chrome", segs=6, rx=math.pi * 0.5)
        wb.build_object(parent=root, loc_gltf=wpos)

    # Animated Children 5..6: Dark Recessed Front & Rear Spinning Optical LiDAR Sensor Lenses
    for lname, lx in (("agv_lidar_f", 0.556), ("agv_lidar_r", -0.556)):
        lb = IndustrialMeshBuilder(lname, mats)
        lb.add_cyl(0.0, 0.0, 0.0, 0.050, 0.048, 0.062, "glass_lidar", segs=18, bevel=0.005)
        lb.add_cyl(0.0, -0.034, 0.0, 0.053, 0.053, 0.012, "cast_iron", segs=18, bevel=0.002)
        lb.add_cyl(0.0, 0.034, 0.0, 0.052, 0.048, 0.012, "cast_iron", segs=18, bevel=0.002)
        lb.add_cyl(0.0, 0.0, 0.0, 0.024, 0.024, 0.044, "sheet_charcoal", segs=12, bevel=0.003)
        lb.build_object(parent=root, loc_gltf=(lx, 0.244, 0.0))

    # Animated Child 7: Spinning Beacon Reflector Bar (restrained amber highlight, zero blown-out neon!)
    bs = IndustrialMeshBuilder("agv_beacon_spin", mats)
    bs.add_box(0.0, 0.0, 0.0, 0.056, 0.052, 0.015, "agv_led_amber", bevel=0.003)
    bs.build_object(parent=root, loc_gltf=(-0.50, 0.88, 0.0))

    # Animated Child 8: Hydraulic Scissor Lift Deck (rises/lowers smoothly during feeder/dock transfer!)
    ld = IndustrialMeshBuilder("agv_lift_deck", mats)
    ld.add_box(0.02, 0.0, 0.0, 0.94, 0.042, 0.70, "cast_iron", bevel=0.008, segments=2)
    for sz in (-0.26, 0.26):
        ld.add_box(0.02, -0.045, sz, 0.56, 0.026, 0.024, "galv_steel", bevel=0.003, rz=0.16)
        ld.add_box(0.02, -0.045, sz, 0.56, 0.026, 0.024, "cast_iron", bevel=0.003, rz=-0.16)
    lift_obj = ld.build_object(parent=root, loc_gltf=(0.0, 0.388, 0.0))

    # Swappable Cargo A (parented to agv_lift_deck): Slatted Wooden Euro-Pallet + Real CC0 Poly Haven Scanned Cardboard Cartons!
    pal_root = make_empty("agv_cargo_pallet", parent=lift_obj, loc_gltf=(0.0, 0.021, 0.0))
    pal = IndustrialMeshBuilder("agv_cargo_pallet_base", mats)
    for rz in (-0.25, 0.0, 0.25):
        pal.add_box(0.02, 0.014, rz, 0.84, 0.024, 0.09, "wood_pallet", bevel=0.003)
        for bx in (-0.34, 0.02, 0.38):
            pal.add_box(bx, 0.052, rz, 0.095, 0.052, 0.09, "wood_pallet", bevel=0.004)
    for si in range(5):
        sz = -0.26 + si * 0.13
        pal.add_box(0.02, 0.090, sz, 0.84, 0.022, 0.095, "wood_pallet", bevel=0.003)
    # Twin full-load black polypropylene strapping bands binding the scanned cartons to the wooden pallet
    for sx_s in (-0.18, 0.20):
        pal.add_box(sx_s, 0.582, 0.0, 0.014, 0.005, 0.58, "rubber", bevel=0.0)
        pal.add_box(sx_s, 0.340, -0.288, 0.014, 0.49, 0.005, "rubber", bevel=0.0)
        pal.add_box(sx_s, 0.340,  0.288, 0.014, 0.49, 0.005, "rubber", bevel=0.0)
    pal.build_object(parent=pal_root)

    agv_carton_specs = [
        (-0.175, 0.218, -0.145, 0.352, 0.232, 0.270, "carton_a",  0.022),
        ( 0.205, 0.218, -0.142, 0.346, 0.234, 0.274, "carton_b",  math.pi - 0.028),
        (-0.172, 0.218,  0.146, 0.348, 0.230, 0.272, "carton_d", -0.018),
        ( 0.208, 0.218,  0.144, 0.350, 0.233, 0.270, "carton_c",  math.pi + 0.032),
        (-0.168, 0.456, -0.144, 0.344, 0.230, 0.268, "carton_c",  math.pi - 0.025),
        ( 0.206, 0.456, -0.148, 0.352, 0.232, 0.272, "carton_d",  0.035),
        (-0.174, 0.456,  0.142, 0.350, 0.234, 0.270, "carton_b",  math.pi + 0.020),
        ( 0.204, 0.456,  0.146, 0.346, 0.228, 0.268, "carton_a", -0.030),
    ]
    for ci, (cx, cy, cz, cw, ch, cd, cmat, cry) in enumerate(agv_carton_specs):
        add_polyhaven_carton(pal_root, f"agv_ph_carton_{ci}", cmat, cx, cy, cz, cw, ch, cd, ry=cry)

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
        sgn_z = 1.0 if sz > 0 else -1.0
        # Vertical web + top & bottom C-channel flanges
        b.add_box(0.0, 0.855, sz, 1.00, 0.102, 0.024, "galv_steel", bevel=0.003, segments=1)
        b.add_box(0.0, 0.908, sz + sgn_z * 0.012, 1.00, 0.016, 0.054, "galv_steel", bevel=0.002, segments=1)
        b.add_box(0.0, 0.802, sz + sgn_z * 0.012, 1.00, 0.016, 0.054, "galv_steel", bevel=0.002, segments=1)
        # Side mounting gusset bracket plates at leg junctions + stainless M8 hex flange bolts!
        for gx in (-0.38, 0.38):
            b.add_box(gx, 0.775, sz + sgn_z * 0.018, 0.14, 0.095, 0.014, "galv_steel", bevel=0.002, segments=1)
            for dx_g in (-0.044, 0.044):
                b.add_cyl(gx + dx_g, 0.775, sz + sgn_z * 0.029, 0.0090, 0.0068, 0.009, "chrome", segs=6, rx=math.pi * 0.5, bevel=0.0)
        # Crisp stainless M8 hex flange bolts (single tapered flange-to-hex mesh for 60 FPS 320-tile Mega-Line!)
        for bi in range(6):
            bx = -0.415 + bi * (1.0 / 6.0)
            b.add_cyl(bx, 0.921, sz + sgn_z * 0.016, 0.0102, 0.0074, 0.010, "chrome", segs=6, bevel=0.0)
            b.add_cyl(bx, 0.855, sz + sgn_z * 0.017, 0.0092, 0.0068, 0.009, "chrome", segs=6, rx=math.pi * 0.5, bevel=0.0)

    # Cross-frame tie channels under rollers
    for cx in (-0.38, 0.38):
        b.add_box(cx, 0.785, 0.0, 0.048, 0.044, 0.82, "galv_steel", bevel=0.003, segments=1)

    # Bolted H-frame galvanized steel legs with cross-brace & threaded floor leveling pads at y = 0.0!
    for lx in (-0.38, 0.38):
        for lz in (-0.405, 0.405):
            b.add_box(lx, 0.435, lz, 0.050, 0.71, 0.050, "galv_steel", bevel=0.004, segments=1)
            # Threaded steel leveling spindle + bolted circular floor foot pad
            b.add_cyl(lx, 0.055, lz, 0.012, 0.012, 0.08, "chrome", segs=6, bevel=0.0)
            b.add_cyl(lx, 0.012, lz, 0.048, 0.046, 0.024, "galv_steel", segs=10, bevel=0.002)
        # Horizontal H-frame lower crossbar + welded steel corner gussets
        b.add_box(lx, 0.24, 0.0, 0.036, 0.042, 0.80, "galv_steel", bevel=0.003, segments=1)

    b.build_object(parent=root)
    return root


def build_conv_roller(mats):
    """Single brushed-steel cylindrical roller (r = 0.032m, axis along Z) with bearing-oil end patina for instanced spinning."""
    root = make_empty("conv_roller")
    b = IndustrialMeshBuilder("conv_roller_cyl", mats)
    # UV-mapped brushed steel roller barrel (length 0.79m spanning between C-channels, bearing-oil grime near both ends!)
    b.add_cyl(0.0, 0.0, 0.0, 0.032, 0.032, 0.79, "conv_roller", segs=16, rx=math.pi * 0.5, bevel=0.004, uv_mode="cyl_len")
    # Dark bearing end collars & steel axle stub pins
    for ez in (-0.402, 0.402):
        b.add_cyl(0.0, 0.0, ez, 0.023, 0.023, 0.020, "cast_iron", segs=12, rx=math.pi * 0.5, bevel=0.002)
    # Subtle longitudinal machined witness keyway seam so live spinning is unmistakably visible close-up!
    b.add_box(0.030, 0.0, 0.0, 0.004, 0.007, 0.76, "stainless", bevel=0.0)
    b.build_object(parent=root)
    return root


def build_prop_estop_sensor(mats):
    """Bolted yellow E-stop mushroom box with armored flex conduit + L-bracket photoelectric through-beam part sensors with M12 threaded cable connectors."""
    root = make_empty("prop_estop_sensor")
    b = IndustrialMeshBuilder("prop_estop_sensor_body", mats)

    # Bolted galvanized side mounting bracket + yellow E-stop switch box + 4 stainless cover screws + red mushroom button!
    b.add_box(0.0, 0.81, 0.47, 0.13, 0.095, 0.10, "safety_yellow", bevel=0.007, segments=2)
    b.add_box(0.0, 0.76, 0.47, 0.132, 0.022, 0.102, "cast_iron", bevel=0.003)
    for dx_e in (-0.048, 0.048):
        for dz_e in (-0.034, 0.034):
            b.add_cyl(dx_e, 0.860, 0.47 + dz_e, 0.0042, 0.0042, 0.005, "chrome", segs=6)
    b.add_cyl(0.0, 0.875, 0.47, 0.020, 0.022, 0.025, "cast_iron", segs=12)
    b.add_cyl(0.0, 0.896, 0.47, 0.030, 0.032, 0.024, "led_red", segs=14, bevel=0.004)
    # Brass M20 conduit gland + curved black armored flex conduit looping underneath conveyor rail
    b.add_cyl(0.0, 0.742, 0.47, 0.017, 0.017, 0.018, "brass", segs=6)
    b.add_tube_path([(0.0, 0.735, 0.47), (0.04, 0.66, 0.49), (0.14, 0.64, 0.44), (0.22, 0.72, 0.38)], 0.014, "drag_chain_black", segs=8)

    # Twin Opposed L-Bracket Photoelectric Through-Beam Part Sensors with M12 Threaded Cable Connectors (+Z Emitter & -Z Receiver)!
    for sgn_z, led_mat in ((1.0, "led_green"), (-1.0, "led_amber")):
        # 90-degree bent stainless L-bracket (horizontal rail foot + vertical slotted sensor arm) + M6 stainless flange bolts
        b.add_box(0.24, 0.865, sgn_z * 0.456, 0.044, 0.056, 0.010, "stainless", bevel=0.0, segments=1)
        b.add_box(0.24, 0.908, sgn_z * 0.440, 0.034, 0.010, 0.044, "stainless", bevel=0.0, segments=1)
        b.add_box(0.24, 0.955, sgn_z * 0.458, 0.034, 0.095, 0.008, "stainless", bevel=0.0, segments=1)
        for dx_m in (-0.012, 0.012):
            b.add_cyl(0.24 + dx_m, 0.865, sgn_z * 0.464, 0.0052, 0.0052, 0.007, "chrome", segs=6, rx=math.pi * 0.5, bevel=0.0)
        # Cylindrical M18 photoelectric through-beam sensor body + stainless hex locknuts + recessed optical lens facing inward!
        b.add_cyl(0.24, 0.976, sgn_z * 0.432, 0.013, 0.013, 0.064, "sheet_charcoal", segs=10, rx=math.pi * 0.5, bevel=0.0)
        b.add_cyl(0.24, 0.976, sgn_z * 0.448, 0.017, 0.017, 0.008, "chrome", segs=6, rx=math.pi * 0.5, bevel=0.0)
        b.add_cyl(0.24, 0.976, sgn_z * 0.466, 0.017, 0.017, 0.008, "chrome", segs=6, rx=math.pi * 0.5, bevel=0.0)
        b.add_cyl(0.24, 0.976, sgn_z * 0.398, 0.0095, 0.0095, 0.006, "glass_lidar", segs=8, rx=math.pi * 0.5, bevel=0.0)
        # Status LED indicator ring on sensor tail
        b.add_cyl(0.24, 0.976, sgn_z * 0.474, 0.0115, 0.0115, 0.010, led_mat, segs=8, rx=math.pi * 0.5, bevel=0.0)
        # M12 Threaded Stainless Cable Connector (knurled chrome coupling nut + black strain-relief boot + looping sensor lead cable!)
        b.add_cyl(0.24, 0.976, sgn_z * 0.490, 0.0095, 0.0095, 0.022, "chrome", segs=6, rx=math.pi * 0.5, bevel=0.0)
        b.add_cyl(0.24, 0.976, sgn_z * 0.510, 0.0075, 0.0055, 0.020, "rubber", segs=6, rx=math.pi * 0.5, bevel=0.0)
        b.add_tube_path(
            [
                (0.24, 0.976, sgn_z * 0.518),
                (0.24, 0.935, sgn_z * 0.530),
                (0.24, 0.845, sgn_z * 0.495),
                (0.24, 0.775, sgn_z * 0.432),
            ],
            0.0045, "rubber", segs=5,
        )

    b.build_object(parent=root)
    return root


# ---------------------------------------------------------------------------
# 11. Hyper-Detailed Shipping Bay & Shop-Floor Environment Props (match ref_factory_docks_and_props_v2!)
# ---------------------------------------------------------------------------
def build_prop_dock_leveler(mats):
    """Recessed concrete pit curb frame + hydraulic diamond-plate deck + beveled hinged front bridge lip + folding safety-yellow toe-guard skirts + wall push-button control box + rubber dock bumpers."""
    root = make_empty("prop_dock_leveler")
    b = IndustrialMeshBuilder("prop_dock_leveler_body", mats)

    # 1. Recessed concrete pit perimeter steel curb angle frame + dark shadow recess trough around the hydraulic deck
    # Outer embedded galvanized angle-iron pit curb frame (flush with concrete floor edge!)
    b.add_box(0.02, 0.011, 0.0, 2.56, 0.022, 2.66, "galv_steel", bevel=0.005, segments=1)
    # Dark recessed pit trough interior floor & curb shadows
    b.add_box(0.02, 0.016, 0.0, 2.42, 0.014, 2.52, "cast_iron", bevel=0.002, segments=1)
    # Rear floor-to-leveler bolted steel hinge transition threshold bar (x = -1.16)
    b.add_box(-1.14, 0.024, 0.0, 0.14, 0.016, 2.44, "galv_steel", bevel=0.003, segments=1)
    for hz_r in (-1.02, -0.51, 0.0, 0.51, 1.02):
        b.add_cyl(-1.07, 0.030, hz_r, 0.014, 0.014, 0.24, "stainless", segs=8, rx=math.pi * 0.5)

    # 2. Hydraulic treaded diamond-plate steel leveler platform (slightly raised in working stance so folding toe-guards & bridge lip read crisply!)
    b.add_box(-0.04, 0.036, 0.0, 2.04, 0.022, 2.34, "diamond_plate", bevel=0.004, segments=1, uv_scale=2.4)
    # Heavy welded under-deck side steel beams flanking the hydraulic platform
    for sz_s in (-1.15, 1.15):
        b.add_box(-0.04, 0.024, sz_s, 2.06, 0.028, 0.045, "cast_iron", bevel=0.002, segments=1)

    # 3. Full-width multi-knuckle piano hinge + beveled hinged front steel bridge lip with scuffed safety-yellow leading edge!
    # Continuous hinge pin shaft + 9 alternating stainless/galv heavy hinge barrel knuckles at x = +0.985
    b.add_cyl(0.985, 0.042, 0.0, 0.012, 0.012, 2.34, "stainless", segs=10, rx=math.pi * 0.5)
    for ki in range(9):
        kz = -1.04 + ki * 0.26
        b.add_cyl(0.985, 0.042, kz, 0.021, 0.021, 0.13, "galv_steel" if ki % 2 == 0 else "stainless", segs=10, rx=math.pi * 0.5, bevel=0.002)
    # Hinged front bridge lip plate (diamond plate with beveled leading ramp edge & safety-yellow hazard lip band!)
    b.add_box(1.135, 0.036, 0.0, 0.27, 0.018, 2.30, "diamond_plate", bevel=0.004, segments=1, rz=-0.045, uv_scale=2.4)
    b.add_box(1.275, 0.027, 0.0, 0.055, 0.011, 2.30, "safety_yellow_scuffed", bevel=0.003, segments=1, rz=-0.16)
    # Center manual pull-ring recess pocket on the deck
    b.add_box(-0.74, 0.048, 0.0, 0.12, 0.006, 0.14, "cast_iron", bevel=0.002, segments=1)
    b.add_cyl(-0.74, 0.051, 0.0, 0.012, 0.012, 0.09, "stainless", segs=8, rx=math.pi * 0.5)

    # 4. Bright safety-yellow folding steel toe-guard side skirts along BOTH pit edges (unmistakable industrial detail!)
    for sz_t in (-1.195, 1.195):
        out_s = 1.0 if sz_t > 0 else -1.0
        # Recessed lower pit wall guard skirt (safety-yellow scuffed steel) + top folding safety skirt panel
        b.add_box(-0.02, 0.052, sz_t, 2.08, 0.072, 0.022, "safety_yellow_scuffed", bevel=0.003, segments=1, uv_scale=1.2)
        b.add_box(0.32, 0.078, sz_t - out_s * 0.010, 1.38, 0.052, 0.018, "safety_yellow_scuffed", bevel=0.003, segments=1, uv_scale=1.2)
        # Black steel top wear strip & vertical folding-leaf gusset rivets along the yellow toe-guard
        b.add_box(-0.02, 0.092, sz_t, 2.08, 0.012, 0.026, "cast_iron", bevel=0.002, segments=1)
        for rx_t in (-0.82, -0.28, 0.26, 0.80):
            b.add_box(rx_t, 0.055, sz_t + out_s * 0.012, 0.032, 0.068, 0.010, "cast_iron", bevel=0.001, segments=1)

    # 5. Wall-mounted NEMA-4X Hydraulic Dock Leveler Push-Button Control Box beside the right dock track (z = +1.96, y = 1.36)
    ctrl_x, ctrl_y, ctrl_z = 1.445, 1.36, 1.96
    b.add_box(ctrl_x + 0.045, ctrl_y, ctrl_z, 0.022, 0.34, 0.24, "galv_steel", bevel=0.003, segments=1)
    b.add_box(ctrl_x - 0.035, ctrl_y, ctrl_z, 0.145, 0.29, 0.21, "switchgear_gray", bevel=0.008, segments=2)
    # Recessed faceplate + safety-yellow instruction header strip
    b.add_box(ctrl_x - 0.110, ctrl_y + 0.092, ctrl_z, 0.010, 0.052, 0.17, "safety_yellow_scuffed", bevel=0.002, segments=1)
    # Green RAISE push-button, black LIP-EXTEND button, and red E-STOP mushroom button on yellow collar!
    b.add_cyl(ctrl_x - 0.118, ctrl_y + 0.020, ctrl_z - 0.042, 0.020, 0.020, 0.018, "cast_iron", segs=12, rz=math.pi * 0.5)
    b.add_cyl(ctrl_x - 0.128, ctrl_y + 0.020, ctrl_z - 0.042, 0.015, 0.015, 0.018, "led_green", segs=12, rz=math.pi * 0.5)
    b.add_cyl(ctrl_x - 0.118, ctrl_y + 0.020, ctrl_z + 0.042, 0.020, 0.020, 0.018, "cast_iron", segs=12, rz=math.pi * 0.5)
    b.add_cyl(ctrl_x - 0.128, ctrl_y + 0.020, ctrl_z + 0.042, 0.015, 0.015, 0.018, "galv_steel", segs=12, rz=math.pi * 0.5)
    b.add_box(ctrl_x - 0.112, ctrl_y - 0.062, ctrl_z, 0.012, 0.068, 0.068, "safety_yellow_scuffed", bevel=0.003, segments=1)
    b.add_cyl(ctrl_x - 0.132, ctrl_y - 0.062, ctrl_z, 0.024, 0.020, 0.024, "tool_red", segs=14, rz=math.pi * 0.5, bevel=0.004)
    # Galvanized EMT power conduit rising from top of control box up along East wall to header height
    b.add_cyl(ctrl_x + 0.005, ctrl_y + 1.38, ctrl_z, 0.014, 0.014, 2.50, "galv_steel", segs=10)
    for cy_cl in (1.78, 2.55, 3.35):
        b.add_box(ctrl_x + 0.016, cy_cl, ctrl_z, 0.036, 0.028, 0.052, "cast_iron", bevel=0.002, segments=1)

    # 6. Flanking Laminated Black Recycled-Rubber Dock Bumpers clamped between Recessed Galvanized Steel Side Mounting Channels & Hex Anchor Bolts!
    for sz in (-1.56, 1.56):
        # Heavy recessed galvanized steel wall-mount backing plate & vertical C-channel clamp angles
        b.add_box(1.505, 0.56, sz, 0.042, 1.14, 0.32, "galv_steel", bevel=0.004, segments=1)
        for ch_s in (-1.0, 1.0):
            cz_ch = sz + ch_s * 0.132
            # Galvanized steel side clamping channel flange gripping the laminated rubber stack
            b.add_box(1.425, 0.56, cz_ch, 0.155, 1.08, 0.026, "galv_steel", bevel=0.003, segments=1)
            # Outer wall-anchor steel mounting ear flange + 4 hex anchor bolts & washers per side!
            b.add_box(1.488, 0.56, sz + ch_s * 0.168, 0.024, 1.08, 0.052, "galv_steel", bevel=0.002, segments=1)
            for by_b in (0.14, 0.42, 0.70, 0.98):
                b.add_cyl(1.470, by_b, sz + ch_s * 0.172, 0.015, 0.015, 0.008, "cast_iron", segs=10, rz=math.pi * 0.5)
                b.add_cyl(1.460, by_b, sz + ch_s * 0.172, 0.011, 0.011, 0.014, "chrome", segs=6, rz=math.pi * 0.5)
            # Horizontal steel compression tie-rod nuts passing through the side channels
            for by_r in (0.20, 0.56, 0.92):
                b.add_cyl(1.405, by_r, sz + ch_s * 0.152, 0.012, 0.012, 0.016, "cast_iron", segs=6, rx=math.pi * 0.5)
        # 10 Stacked Beveled Laminated Black Recycled-Rubber Impact Pads (with crisp horizontal compression ply seams!)
        pad_count = 10
        for pi in range(pad_count):
            py_pad = 0.095 + pi * 0.101
            b.add_box(1.405, py_pad, sz, 0.215, 0.093, 0.236, "dock_bumper_rubber", bevel=0.009, segments=2, uv_scale=1.6)
        # Scuffed matte safety-yellow steel top header cap plate + bottom steel skid bracket
        b.add_box(1.428, 1.115, sz, 0.195, 0.048, 0.285, "safety_yellow_scuffed", bevel=0.005, segments=1)
        b.add_box(1.428, 0.024, sz, 0.195, 0.044, 0.285, "cast_iron", bevel=0.004, segments=1)

    b.build_object(parent=root)
    return root


def build_prop_dock_door(mats):
    """True 3D stepped horizontal ribbed galvanized sectional dock door with weathered lower-panel grime, 3D stiles, hinges, torsion spring assembly, cable drums, pull-chain hoist, vision lites & rubber seal."""
    root = make_empty("prop_dock_door")
    b = IndustrialMeshBuilder("prop_dock_door_body", mats)

    # Dark recessed backing plate inside door frame so real 3D horizontal slat joints cast deep shadow grooves!
    b.add_box(0.014, 1.84, 0.0, 0.028, 3.60, 3.24, "cast_iron", bevel=0.0, segments=1)

    # 8 True 3D Stacked Horizontal Sectional Steel Panels + Gently Beveled Wide Stamped Emboss Beads (full-door grime UVs!)
    panel_count = 8
    y_bot = 0.075
    y_top = 3.655
    pitch = (y_top - y_bot) / float(panel_count)
    panel_h = pitch - 0.008  # Soft 8mm beveled sectional reveal between panels (zero harsh 1px aliasing seams!)
    for pi in range(panel_count):
        py = y_bot + (pi + 0.5) * pitch
        # Main softly beveled steel sectional panel body mapped across full-door weathered atlas (lower 3 panels grimy & scuffed!)
        b.add_box(-0.012, py, 0.0, 0.044, panel_h, 3.22, "dock_door_galv", bevel=0.008, segments=2, uv_mode="dock_door")
        # 2 Gently beveled wide shallow stamped emboss beads per section (soft contrast so slats NEVER shimmer at distance!)
        for r_off in (-0.105, 0.105):
            ry_rib = py + r_off
            if pi == 3:
                # Section #4 holds twin 3D frosted vision lites at z = -0.54 and z = +0.54 -> split horizontal beads cleanly around windows!
                b.add_box(-0.036, ry_rib, -1.255, 0.009, 0.072, 0.69, "dock_door_galv", bevel=0.006, segments=2, uv_mode="dock_door")
                b.add_box(-0.036, ry_rib,  0.000, 0.009, 0.072, 0.36, "dock_door_galv", bevel=0.006, segments=2, uv_mode="dock_door")
                b.add_box(-0.036, ry_rib,  1.255, 0.009, 0.072, 0.69, "dock_door_galv", bevel=0.006, segments=2, uv_mode="dock_door")
            else:
                b.add_box(-0.036, ry_rib, 0.0, 0.009, 0.072, 3.20, "dock_door_galv", bevel=0.006, segments=2, uv_mode="dock_door")
        # Galvanized horizontal U-channel wind-strut reinforcement bar along every second panel top edge
        if pi in (1, 3, 5, 7):
            b.add_box(-0.045, py + panel_h * 0.42, 0.0, 0.014, 0.026, 3.16, "galv_steel", bevel=0.004, segments=1)

    # 5 Columns of Real 3D Vertical Steel Stiles & Sectional Roller Hinge Knuckles across the door face
    stile_zs = (-1.54, -0.92, 0.0, 0.92, 1.54)
    for sz in stile_zs:
        # Vertical galvanized steel stile strap
        b.add_box(-0.044, 1.86, sz, 0.014, 3.54, 0.046, "galv_steel", bevel=0.002, segments=1)
        # Real 3D sectional hinge plates + horizontal hinge barrel knuckles at every horizontal panel seam!
        for pi in range(1, panel_count):
            jy = y_bot + pi * pitch
            b.add_box(-0.056, jy, sz, 0.018, 0.115, 0.058, "galv_steel", bevel=0.002, segments=1)
            b.add_cyl(-0.066, jy, sz, 0.010, 0.010, 0.062, "cast_iron", segs=8, rx=math.pi * 0.5)

    # Real 3D Steel Lift Handles & Bottom Kickplate on Section #1 (y = 0.24)
    for hz in (-0.92, 0.92):
        b.add_box(-0.052, 0.24, hz, 0.012, 0.070, 0.18, "cast_iron", bevel=0.002, segments=1)
        b.add_cyl(-0.080, 0.24, hz, 0.009, 0.009, 0.14, "stainless", segs=8, rx=math.pi * 0.5)
        b.add_box(-0.066, 0.24, hz - 0.068, 0.032, 0.018, 0.016, "stainless", bevel=0.002, segments=1)
        b.add_box(-0.066, 0.24, hz + 0.068, 0.032, 0.018, 0.016, "stainless", bevel=0.002, segments=1)

    # Real 3D Recessed Dark Steel Window Frames + Frosted Wired-Glass Vision Lites on Section #4 (ZERO Z-fighting!)
    for vz in (-0.54, 0.54):
        vy = 1.62
        b.add_box(-0.042, vy, vz, 0.008, 0.220, 0.60, "glass_dock_frosted", bevel=0.0, segments=1, uv_mode="panel_x")
        b.add_box(-0.056, vy + 0.128, vz, 0.034, 0.038, 0.68, "sheet_charcoal", bevel=0.003, segments=1)
        b.add_box(-0.056, vy - 0.128, vz, 0.034, 0.038, 0.68, "sheet_charcoal", bevel=0.003, segments=1)
        b.add_box(-0.056, vy, vz - 0.320, 0.034, 0.294, 0.040, "sheet_charcoal", bevel=0.003, segments=1)
        b.add_box(-0.056, vy, vz + 0.320, 0.034, 0.294, 0.040, "sheet_charcoal", bevel=0.003, segments=1)
        b.add_box(-0.054, vy, vz, 0.012, 0.22, 0.014, "cast_iron", bevel=0.001, segments=1)

    # Heavy vertical galvanized steel roller tracks + track mounting angle brackets + overhead return tracks
    for sz in (-1.68, 1.68):
        b.add_box(-0.08, 1.92, sz, 0.14, 3.84, 0.11, "galv_steel", bevel=0.006)
        b.add_box(-0.82, 3.86, sz, 1.54, 0.09, 0.08, "galv_steel", bevel=0.004)
        # Wall track mounting gusset brackets
        for ty_b in (0.65, 1.45, 2.25, 3.05):
            b.add_box(-0.04, ty_b, sz + (0.075 if sz > 0 else -0.075), 0.09, 0.08, 0.05, "cast_iron", bevel=0.002, segments=1)

    # Heavy Steel Header Lintel + Full Visible Overhead Torsion Spring Assembly (in front of header at x = -0.22, y = 3.92!)
    b.add_box(-0.10, 3.74, 0.0, 0.18, 0.12, 3.48, "cast_iron", bevel=0.008)
    # Galvanized overhead torsion spring shaft extending cleanly past right track into pull-chain hoist sprocket!
    shaft_x, shaft_y = -0.22, 3.92
    b.add_cyl(shaft_x, shaft_y, 0.05, 0.028, 0.028, 3.68, "galv_steel", segs=12, rx=math.pi * 0.5)
    # Center wall-mounted steel anchor bearing bracket + twin end bearing plates
    b.add_box(-0.12, shaft_y - 0.01, 0.0, 0.24, 0.18, 0.048, "galv_steel", bevel=0.003, segments=1)
    b.add_cyl(shaft_x, shaft_y, 0.0, 0.052, 0.052, 0.068, "cast_iron", segs=12, rx=math.pi * 0.5)
    for eb_z in (-1.70, 1.70):
        b.add_box(-0.12, shaft_y - 0.01, eb_z, 0.24, 0.19, 0.032, "galv_steel", bevel=0.003, segments=1)
    # Twin coiled heavy-duty torsion springs with winding cones & ribbed helical coil rings!
    for sp_s in (-1.0, 1.0):
        sp_center = sp_s * 0.56
        # Inner dark oil-tempered spring core + cast-aluminum stationary & winding cones
        b.add_cyl(shaft_x, shaft_y, sp_center, 0.050, 0.050, 0.82, "cast_iron", segs=12, rx=math.pi * 0.5)
        b.add_cyl(shaft_x, shaft_y, sp_s * 0.12, 0.058, 0.058, 0.075, "galv_steel", segs=12, rx=math.pi * 0.5, bevel=0.003)
        b.add_cyl(shaft_x, shaft_y, sp_s * 1.00, 0.062, 0.054, 0.085, "galv_steel", segs=12, rx=math.pi * 0.5, bevel=0.003)
        # 10 Distinct coiled spring ring turns catching overhead specular light!
        for ci_s in range(10):
            cz_ring = sp_s * (0.19 + ci_s * 0.080)
            b.add_cyl(shaft_x, shaft_y, cz_ring, 0.058, 0.058, 0.028, "chrome" if ci_s == 5 else "cast_iron", segs=10, rx=math.pi * 0.5)
    # Grooved Cast-Aluminum Cable Drums at both ends + Vertical Galvanized Steel Lift Cables down to bottom brackets!
    for dr_z in (-1.58, 1.58):
        b.add_cyl(shaft_x, shaft_y, dr_z, 0.092, 0.092, 0.082, "galv_steel", segs=14, rx=math.pi * 0.5, bevel=0.004)
        b.add_cyl(shaft_x, shaft_y, dr_z - 0.036, 0.104, 0.104, 0.012, "stainless", segs=14, rx=math.pi * 0.5)
        b.add_cyl(shaft_x, shaft_y, dr_z + 0.036, 0.104, 0.104, 0.012, "stainless", segs=14, rx=math.pi * 0.5)
        # Vertical galvanized steel lift cable dropping cleanly from drum to bottom corner lift bracket
        b.add_cyl(-0.145, 2.02, dr_z, 0.0055, 0.0055, 3.76, "stainless", segs=6)
        b.add_box(-0.075, 0.14, dr_z, 0.095, 0.085, 0.048, "galv_steel", bevel=0.003, segments=1)
    # Vertical Galvanized Pull-Chain Hoist mounted on right end of torsion shaft (z = +1.82)!
    hoist_z = 1.82
    b.add_cyl(shaft_x, shaft_y, hoist_z, 0.105, 0.105, 0.044, "cast_iron", segs=14, rx=math.pi * 0.5, bevel=0.004)
    b.add_cyl(shaft_x, shaft_y, hoist_z, 0.068, 0.068, 0.056, "galv_steel", segs=12, rx=math.pi * 0.5)
    # Chain hoist sprocket guard hood + dual hanging galvanized pull-chain runs from y = 3.90 down to y = 1.15!
    b.add_box(shaft_x, shaft_y + 0.055, hoist_z, 0.24, 0.075, 0.062, "galv_steel", bevel=0.004, segments=1)
    for ch_off in (-0.052, 0.052):
        b.add_cyl(shaft_x + ch_off, 2.52, hoist_z, 0.0085, 0.0085, 2.74, "stainless", segs=6)
        # Periodic chain link bead accents so pull-chain reads as textured links, not a smooth wire!
        for lk_i in range(12):
            ly_lk = 1.24 + lk_i * 0.22
            b.add_box(shaft_x + ch_off, ly_lk, hoist_z, 0.018, 0.026, 0.014, "galv_steel", bevel=0.0, segments=1)
    # Bottom chain return loop + wall-mounted steel chain-keeper cleat at y = 1.22
    b.add_cyl(shaft_x, 1.15, hoist_z, 0.054, 0.054, 0.014, "stainless", segs=10, rx=math.pi * 0.5)
    b.add_box(-0.08, 1.24, hoist_z, 0.16, 0.055, 0.044, "cast_iron", bevel=0.003, segments=1)

    # Thick sculpted bottom black rubber weatherstrip astragal seal + aluminum retainer channel
    b.add_box(-0.028, 0.068, 0.0, 0.068, 0.024, 3.24, "galv_steel", bevel=0.002, segments=1)
    b.add_box(-0.026, 0.030, 0.0, 0.082, 0.060, 3.26, "rubber", bevel=0.006, segments=2)

    b.build_object(parent=root)
    return root


def build_prop_bollard(mats):
    """Scuffed safety-yellow steel pipe bollard with welded collar flange, hex anchor bolts & domed cap."""
    root = make_empty("prop_bollard")
    b = IndustrialMeshBuilder("prop_bollard_body", mats)
    # Heavy bolted steel square floor flange baseplate + welded circular gusset collar + 4 hex anchor bolts & washers
    b.add_box(0.0, 0.016, 0.0, 0.32, 0.032, 0.32, "cast_iron", bevel=0.005, segments=1)
    b.add_cyl(0.0, 0.042, 0.0, 0.112, 0.098, 0.026, "cast_iron", segs=18, bevel=0.004)
    for bx in (-0.115, 0.115):
        for bz in (-0.115, 0.115):
            b.add_cyl(bx, 0.034, bz, 0.019, 0.019, 0.006, "galv_steel", segs=10)
            b.add_cyl(bx, 0.044, bz, 0.013, 0.013, 0.016, "chrome", segs=6)
    # Scuffed matte safety-yellow powder-coated steel pipe body (uv_scale=0.92 aligns base dust & forklift bumper scrapes cleanly!)
    b.add_cyl(0.0, 0.54, 0.0, 0.088, 0.088, 1.00, "safety_yellow_scuffed", segs=18, bevel=0.010, uv_scale=0.92, rings=6)
    b.add_cyl(0.0, 0.90, 0.0, 0.090, 0.090, 0.042, "cast_iron", segs=18, bevel=0.002)
    b.add_cyl(0.0, 1.06, 0.0, 0.088, 0.062, 0.056, "safety_yellow_scuffed", segs=18, bevel=0.010, uv_scale=0.92, rings=2)
    b.build_object(parent=root)
    return root


def build_prop_tool_cabinet(mats):
    """Real CC0 Poly Haven scanned red mechanic tool chest on rolling base + scanned rolling steel utility cart."""
    root = make_empty("prop_tool_cabinet")

    # Compact rolling red lower mechanic cabinet base (x in [-0.40, +0.40], z in [-0.23, +0.23], y in [0.0, 0.72])
    b = IndustrialMeshBuilder("prop_tool_cabinet_body", mats)
    for cx in (-0.33, 0.33):
        for cz in (-0.17, 0.17):
            b.add_cyl(cx, 0.050, cz, 0.050, 0.050, 0.038, "rubber", segs=12, rx=math.pi * 0.5, bevel=0.005)
            b.add_box(cx, 0.088, cz, 0.056, 0.042, 0.056, "galv_steel", bevel=0.004)
    b.add_box(0.0, 0.41, 0.0, 0.80, 0.62, 0.46, "tool_red", bevel=0.010, segments=2)
    b.add_box(0.0, 0.725, 0.0, 0.82, 0.016, 0.48, "rubber", bevel=0.003, segments=1)
    for dy in (0.19, 0.32, 0.45, 0.58, 0.66):
        b.add_box(0.0, dy, 0.236, 0.70, 0.020, 0.015, "chrome", bevel=0.002)
    b.add_tube_path([(-0.40, 0.64, -0.15), (-0.46, 0.64, -0.15), (-0.46, 0.64, 0.15), (-0.40, 0.64, 0.15)], 0.012, "chrome", segs=8)
    b.build_object(parent=root)

    # Hero real CC0 Poly Haven laser-scanned red rolling-drawer metal tool chest seated cleanly atop the lower cabinet!
    chest_mesh, chest_dims, _ = _import_polyhaven_mesh(
        "metal_tool_chest",
        mesh_name="mesh_ph_metal_tool_chest",
        mat_name="mat_ph_metal_tool_chest",
        max_tex_size=512,
        decimate_ratio=0.26,
        normalize_mode="ground_center",
    )
    chest_obj = bpy.data.objects.new("prop_tool_cabinet_ph_chest", chest_mesh)
    bpy.context.collection.objects.link(chest_obj)
    chest_obj.parent = root
    chest_scale = 1.12  # ~0.77m wide x 0.73m tall (open lid) x 0.456m deep (strictly inside [-0.26, +0.26] Z!)
    chest_obj.location = g2b(0.0, 0.732, 0.0)
    chest_obj.scale = (chest_scale, chest_scale, chest_scale)

    # Companion real CC0 Poly Haven laser-scanned rolling steel shop utility cart parked cleanly beside the red chest!
    cart_mesh, cart_dims, _ = _import_polyhaven_mesh(
        "tool_cart",
        mesh_name="mesh_ph_tool_cart",
        mat_name="mat_ph_tool_cart",
        max_tex_size=512,
        decimate_ratio=0.18,
        normalize_mode="ground_center",
    )
    cart_obj = bpy.data.objects.new("prop_tool_cabinet_ph_cart", cart_mesh)
    bpy.context.collection.objects.link(cart_obj)
    cart_obj.parent = root
    # Target footprint beside chest: x in [+0.48, +1.36] (w=0.88m), z in [-0.255, +0.255] (d=0.51m), y in [0.0, 0.82m]
    sx_c = 0.88 / max(cart_dims[0], 1e-5)
    sy_c = 0.82 / max(cart_dims[1], 1e-5)
    sz_c = 0.51 / max(cart_dims[2], 1e-5)
    cart_obj.location = g2b(0.92, 0.0, 0.0)
    cart_obj.scale = (sx_c, sz_c, sy_c)  # Blender (X, Y=-glTF_Z, Z=glTF_Y)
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
    """Stacked slatted wooden Euro-pallets topped with real CC0 Poly Haven scanned corrugated cardboard shipping cartons."""
    root = make_empty("prop_pallet_stack")
    b = IndustrialMeshBuilder("prop_pallet_stack_body", mats)

    def add_euro_pallet(y_base, yaw_off=0.0):
        for rz in (-0.36, 0.0, 0.36):
            b.add_box(0.0, y_base + 0.015, rz, 1.16, 0.026, 0.11, "wood_pallet", bevel=0.003, segments=1, ry=yaw_off)
            for bx in (-0.48, 0.0, 0.48):
                b.add_box(bx, y_base + 0.062, rz, 0.11, 0.068, 0.11, "wood_pallet", bevel=0.003, segments=1, ry=yaw_off)
        for si in range(6):
            sz = -0.38 + si * 0.152
            b.add_box(0.0, y_base + 0.108, sz, 1.16, 0.024, 0.11, "wood_pallet", bevel=0.003, segments=1, ry=yaw_off)

    # 4 stacked slatted wooden Euro-pallets (subtle 0.5-1.5 deg natural forklift stack jitter!)
    pallet_yaws = (0.0, 0.018, -0.014, 0.010)
    for idx in range(4):
        add_euro_pallet(idx * 0.124, yaw_off=pallet_yaws[idx])
    y_cart = 4 * 0.124 + 0.142
    # Black polypropylene shipping strapping bands tying lower layer to top wooden pallet
    for sx_s in (-0.34, 0.34):
        b.add_box(sx_s, y_cart + 0.148, 0.0, 0.016, 0.005, 0.84, "rubber", bevel=0.0)
        b.add_box(sx_s, y_cart, -0.422, 0.016, 0.30, 0.005, "rubber", bevel=0.0)
        b.add_box(sx_s, y_cart,  0.422, 0.016, 0.30, 0.005, "rubber", bevel=0.0)
    b.build_object(parent=root)

    # Bottom layer (6) + upper hand-stacked cartons (2) using real CC0 Poly Haven scanned cardboard_box_01!
    carton_specs = [
        (-0.355, y_cart,       -0.215, 0.33, 0.285, 0.39, "carton_a",  0.032),
        ( 0.005, y_cart,       -0.225, 0.32, 0.295, 0.40, "carton_b",  math.pi - 0.048),
        ( 0.360, y_cart,       -0.210, 0.31, 0.280, 0.38, "carton_c",  0.024),
        (-0.345, y_cart,        0.220, 0.32, 0.290, 0.40, "carton_d",  math.pi - 0.038),
        ( 0.015, y_cart,        0.215, 0.33, 0.285, 0.39, "carton_c",  0.052),
        ( 0.350, y_cart,        0.225, 0.31, 0.292, 0.38, "carton_b",  math.pi - 0.026),
        # Upper hand-stacked cartons (rotated organically for genuine lived-in warehouse stack!)
        (-0.165, y_cart + 0.280,  0.015, 0.44, 0.275, 0.39, "carton_d",  math.pi * 0.5 + 0.068),
        ( 0.280, y_cart + 0.270, -0.040, 0.34, 0.255, 0.35, "carton_a", -0.054),
    ]
    for ci, (cx, cy, cz, cw, ch, cd, cmat, cry) in enumerate(carton_specs):
        add_polyhaven_carton(root, f"pallet_ph_carton_{ci}", cmat, cx, cy, cz, cw, ch, cd, ry=cry)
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
    """Modular chamfered yellow steel-post industrial wire-mesh perimeter safety fence panel with lag-bolted anchor plates, corner gussets & door-interlock switch."""
    root = make_empty("prop_safety_fence")
    b = IndustrialMeshBuilder("prop_safety_fence_body", mats)

    for sx in (-0.88, 0.88):
        sgn_x = 1.0 if sx > 0 else -1.0
        # Chamfered square yellow steel post + black end cap
        b.add_box(sx, 0.92, 0.0, 0.064, 1.84, 0.064, "safety_yellow_scuffed", bevel=0.010, segments=2)
        b.add_box(sx, 1.848, 0.0, 0.068, 0.016, 0.068, "sheet_charcoal", bevel=0.003, segments=1)
        # Bolted floor anchor baseplate + 4 hex lag bolts with washers each!
        b.add_box(sx, 0.016, 0.0, 0.185, 0.032, 0.185, "cast_iron", bevel=0.004, segments=1)
        for bx_a in (-0.064, 0.064):
            for bz_a in (-0.064, 0.064):
                b.add_cyl(sx + bx_a, 0.034, bz_a, 0.014, 0.014, 0.005, "galv_steel", segs=10)
                b.add_cyl(sx + bx_a, 0.044, bz_a, 0.0095, 0.0095, 0.015, "chrome", segs=6)
        # Crisp welded steel corner gusset brackets at post-to-rail junctions & baseplate!
        b.add_gusset_bracket(sx - sgn_x * 0.032, 1.76, 0.0, 0.115, 0.115, 0.018, plane="xy", sign_a=-sgn_x, sign_b=-1.0, mat_key="safety_yellow_scuffed")
        b.add_gusset_bracket(sx - sgn_x * 0.032, 0.98, 0.0, 0.090, 0.090, 0.016, plane="xy", sign_a=-sgn_x, sign_b=1.0, mat_key="safety_yellow_scuffed")
        b.add_gusset_bracket(sx - sgn_x * 0.032, 0.16, 0.0, 0.105, 0.105, 0.018, plane="xy", sign_a=-sgn_x, sign_b=1.0, mat_key="safety_yellow_scuffed")
        b.add_gusset_bracket(sx, 0.032, 0.032, 0.072, 0.072, 0.014, plane="yz", sign_a=1.0, sign_b=1.0, mat_key="cast_iron")
    for fy in (0.14, 0.96, 1.78):
        b.add_box(0.0, fy, 0.0, 1.74, 0.044, 0.040, "safety_yellow_scuffed", bevel=0.007, segments=2)
    # Yellow door-interlock safety switch with red/green status LEDs on right post
    b.add_safety_interlock_switch(0.84, 1.24, 0.042, facing_z=1.0)
    # Welded dark steel wire-mesh grid bars
    for wx in (-0.66, -0.44, -0.22, 0.0, 0.22, 0.44, 0.66):
        b.add_box(wx, 0.96, 0.0, 0.010, 1.62, 0.010, "cast_iron", bevel=0.0)
    for wy in (0.34, 0.54, 0.74, 1.16, 1.36, 1.56):
        b.add_box(0.0, wy, 0.0, 1.70, 0.010, 0.010, "cast_iron", bevel=0.0)

    b.build_object(parent=root)
    return root


def build_prop_switchgear(mats):
    """Wall-mounted real CC0 Poly Haven scanned electrical switchgear box (power_box_01) + galvanized EMT conduit drops."""
    root = make_empty("prop_switchgear")

    # Vertical galvanized EMT steel conduit drops running cleanly from power box up to wall cable tray & down to floor
    b = IndustrialMeshBuilder("prop_switchgear_conduit", mats)
    for cx in (-0.20, -0.06, 0.16):
        b.add_cyl(cx, 3.16, -0.02, 0.022, 0.022, 2.38, "galv_steel", segs=10)
    b.add_cyl(0.0, 0.50, -0.02, 0.020, 0.020, 1.00, "galv_steel", segs=10)
    b.build_object(parent=root)

    # Real CC0 Poly Haven laser-scanned industrial electrical switchgear cabinet (door closed flush facing +Z!)
    pb_mesh, pb_dims, _ = _import_polyhaven_mesh(
        "power_box_01",
        mesh_name="mesh_ph_power_box_01",
        mat_name="mat_ph_power_box_01",
        max_tex_size=512,
        decimate_ratio=0.22,
        normalize_mode="center_all",
        close_door=True,
    )
    pb_obj = bpy.data.objects.new("prop_switchgear_body", pb_mesh)
    bpy.context.collection.objects.link(pb_obj)
    pb_obj.parent = root
    # Scale to match NEMA-12 wall enclosure footprint (~0.68m wide x 0.98m tall x 0.21m deep) mounted at y = 1.48m
    pb_scale = 1.94
    pb_obj.location = g2b(0.0, 1.48, 0.02)
    pb_obj.scale = (pb_scale, pb_scale, pb_scale)
    return root


def build_prop_hand_truck(mats):
    """Real CC0 Poly Haven laser-scanned warehouse shipping hand truck parked beside dock bay walls."""
    root = make_empty("prop_hand_truck")
    ht_mesh, ht_dims, _ = _import_polyhaven_mesh(
        "hand_truck",
        mesh_name="mesh_ph_hand_truck",
        mat_name="mat_ph_hand_truck",
        max_tex_size=512,
        decimate_ratio=0.26,
        normalize_mode="ground_center",
    )
    ht_obj = bpy.data.objects.new("prop_hand_truck_body", ht_mesh)
    bpy.context.collection.objects.link(ht_obj)
    ht_obj.parent = root
    # Natural real-world warehouse hand truck scale (~0.59m wide x 1.40m tall x 0.69m deep, wheels resting at y=0.0)
    ht_obj.location = g2b(0.0, 0.0, 0.0)
    ht_obj.scale = (1.0, 1.0, 1.0)
    return root


def build_prop_steel_drum(mats):
    """Real CC0 Poly Haven weathered 55-gallon steel industrial drum for shipping bay & maintenance apron staging."""
    root = make_empty("prop_steel_drum")
    dr_mesh, dr_dims, _ = _import_polyhaven_mesh(
        "Barrel_01",
        mesh_name="mesh_ph_steel_drum",
        mat_name="mat_ph_steel_drum",
        max_tex_size=384,
        decimate_ratio=0.35,
        normalize_mode="ground_center",
    )
    dr_obj = bpy.data.objects.new("prop_steel_drum_body", dr_mesh)
    bpy.context.collection.objects.link(dr_obj)
    dr_obj.parent = root
    dr_obj.location = g2b(0.0, 0.0, 0.0)
    dr_obj.scale = (1.0, 1.0, 1.0)
    return root


# ---------------------------------------------------------------------------
# Cycles-Baked Ambient Occlusion to Mesh Vertex Colors (COLOR_0)
# ---------------------------------------------------------------------------
def bake_cycles_ao_vertex_colors(target_names, samples=24):
    """Bakes real Cycles raytraced Ambient Occlusion into vertex colors (COLOR_0) on hero props & machines."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    if scene.world is None:
        scene.world = bpy.data.worlds.new("AO_Bake_World")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    # Temporary infinite-feel matte concrete bounce plane at Blender Z=0 (glTF floor Y=0)
    g_bm = bmesh.new()
    bmesh.ops.create_grid(g_bm, x_segments=1, y_segments=1, size=4.0)
    g_mesh = bpy.data.meshes.new("_cycles_ao_ground_mesh")
    g_bm.to_mesh(g_mesh)
    g_bm.free()
    ground = bpy.data.objects.new("_cycles_ao_ground", g_mesh)
    bpy.context.collection.objects.link(ground)

    all_objs = list(bpy.data.objects)
    # Tokens for materials that must stay un-occluded (1,1,1,1) in COLOR_0
    unlit_tokens = ("glass", "pvc_curtain", "led", "light", "gcode", "hmi", "badge", "gauge")

    baked_count = 0
    for tname in target_names:
        obj = bpy.data.objects.get(tname)
        if obj is None or obj.type != "MESH" or obj.data is None:
            continue
        # Isolate this object's root assembly + floor ground plane so unrelated props at origin never cross-occlude!
        root = obj
        while root.parent is not None:
            root = root.parent
        allowed = {ground}
        stack = [root]
        while stack:
            cur = stack.pop()
            allowed.add(cur)
            stack.extend(cur.children)

        for o in all_objs:
            if o.type == "MESH":
                o.hide_render = (o not in allowed)

        mesh = obj.data
        ca = mesh.color_attributes.get("Color")
        if ca is None:
            ca = mesh.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")
        mesh.color_attributes.active_color = ca
        mesh.color_attributes.render_color_index = 0

        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        scene.render.bake.target = "VERTEX_COLORS"
        bpy.ops.object.bake(type="AO")

        # Remap raw Cycles AO cleanly to [0.46, 1.0] on opaque faces and force 1.0 on glass/PVC/emissive slots!
        mat_names = [(m.name.lower() if m else "") for m in mesh.materials]
        unlit_slots = {
            idx for idx, nm in enumerate(mat_names)
            if any(tok in nm for tok in unlit_tokens)
        }
        raw_min = 1.0
        raw_max = 0.0
        for poly in mesh.polygons:
            is_unlit = poly.material_index in unlit_slots
            for li in poly.loop_indices:
                if is_unlit:
                    ca.data[li].color = (1.0, 1.0, 1.0, 1.0)
                else:
                    r = float(ca.data[li].color[0])
                    if r < raw_min:
                        raw_min = r
                    if r > raw_max:
                        raw_max = r
                    ao = 0.46 + 0.54 * (max(0.0, min(1.0, r)) ** 0.72)
                    ca.data[li].color = (ao, ao, ao, 1.0)
        baked_count += 1
        print(f"[factory_machines] Cycles AO baked {tname} (raw {raw_min:.2f}..{raw_max:.2f} -> 0.46..1.00)")

    # Clean up temporary ground plane & restore render visibility on all scene objects
    bpy.data.objects.remove(ground, do_unlink=True)
    bpy.data.meshes.remove(g_mesh, do_unlink=True)
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = False
    print(f"[factory_machines] Cycles AO vertex-color bake complete on {baked_count} hero meshes.")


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
        export_vertex_color="ACTIVE",
        export_image_format="JPEG",
        export_image_quality=75,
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
    build_prop_hand_truck(mats)
    build_prop_steel_drum(mats)

    # Bake genuine Cycles raytraced Ambient Occlusion onto hero props & industrial equipment!
    bake_cycles_ao_vertex_colors([
        "prop_bollard_body",
        "prop_dock_leveler_body",
        "mach_palletizer_body",
        "pallet_head",
        "agv_chassis_body",
        "mach_wash_body",
        "mach_cnc_body",
        "prop_pallet_stack_body",
        "prop_dock_door_body",
    ], samples=24)

    export_glb()


if __name__ == "__main__":
    main()
