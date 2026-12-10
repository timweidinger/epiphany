#!/usr/bin/env python3
"""
Epiphany Act 1: GTA-6 Hyper-Realism Home Garage Environment Builder (Blender 5.2 LTS)

Dimensions (glTF Y-up meters):
  - Interior Width  (X): 6.8m  [-3.4, +3.4]
  - Interior Depth  (Z): 6.4m  [-3.2, +3.2] (back CMU wall z=-3.15, roll-up door z=+3.15)
  - Interior Height (Y): 3.0m  [0.0, 3.0]   (concrete floor exact y=0.0, workbench top exact y=0.90)

Exports (relative to repo root):
  - assets/garage.glb
  - assets/garage_manifest.json
  - /home/tim/dirac/docs/epiphany/proofs/gta6_realism/cycles_garage.png
"""

import json
import math
import os
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_GLB = os.path.join(REPO_ROOT, "assets", "garage.glb")
OUT_JSON = os.path.join(REPO_ROOT, "assets", "garage_manifest.json")
PBR_PLATE_DIR = os.path.join(REPO_ROOT, "assets", "pbr_plates")
PROOF_DIR = "/home/tim/dirac/docs/epiphany/proofs/act1_garage_photoreal"

os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
os.makedirs(PROOF_DIR, exist_ok=True)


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
# Compact 5x7 Pixel Font & Procedural Branded Label Rasterizer (Pure NumPy)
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
    "+": ["00000", "00100", "00100", "11111", "00100", "00100", "00000"],
    "=": ["00000", "00000", "11111", "00000", "11111", "00000", "00000"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def _draw_rect(img, x0, y0, x1, y1, color):
    """Draw a filled rectangle in top-down pixel coordinates (y=0 is top of image in UV space)."""
    h, w, _ = img.shape
    ix0, ix1 = max(0, int(x0)), min(w, int(x1))
    # Blender image row 0 is bottom (v=0), so top-down y maps to h-1-y
    by0 = max(0, h - int(y1))
    by1 = min(h, h - int(y0))
    if ix1 > ix0 and by1 > by0:
        img[by0:by1, ix0:ix1, :] = color


def _draw_text(img, x, y, text, scale, color, center_w=None):
    """Draw crisp bitmap text in top-down pixel coords onto Blender-oriented (bottom-up) array."""
    text = text.upper()
    char_w = 6 * scale
    total_w = len(text) * char_w - scale
    start_x = int(x if center_w is None else x + (center_w - total_w) * 0.5)
    h, w, _ = img.shape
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
# Vectorized NumPy Procedural Multi-Channel PBR Texture Generator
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
        out += amp * _tile_noise(size, freq, seed + i * 131)
        tot += amp
        amp *= 0.52
    return out / max(tot, 1e-6)


def _box_blur(arr, radius=4):
    """Fast periodic-wrap 2-pass separable box blur for multi-scale photographic PBR frequency split."""
    if radius <= 0:
        return arr.copy()
    k = 2 * radius + 1
    out_x = np.zeros_like(arr, dtype=np.float32)
    for d in range(-radius, radius + 1):
        out_x += np.roll(arr, d, axis=1)
    out_x /= float(k)
    out = np.zeros_like(arr, dtype=np.float32)
    for d in range(-radius, radius + 1):
        out += np.roll(out_x, d, axis=0)
    return out / float(k)


def _sobel_normal(height, strength=3.0):
    """Derive crisp OpenGL tangent-space normal map from a heightfield via 3x3 periodic Sobel operator."""
    h = height.astype(np.float32)
    # Blender image axis=0 runs bottom (v=0) -> top (v=1), so roll(-1, axis=0) samples v+1 (top)
    t_row = np.roll(h, -1, axis=0)
    b_row = np.roll(h, 1, axis=0)
    tl = np.roll(t_row, 1, axis=1)
    tc = t_row
    tr = np.roll(t_row, -1, axis=1)
    ml = np.roll(h, 1, axis=1)
    mr = np.roll(h, -1, axis=1)
    bl = np.roll(b_row, 1, axis=1)
    bc = b_row
    br = np.roll(b_row, -1, axis=1)
    # Normalized Sobel gradients (divided by 4.0 to keep strength scale intuitive)
    gx = ((tr + 2.0 * mr + br) - (tl + 2.0 * ml + bl)) * 0.25
    gy = ((tl + 2.0 * tc + tr) - (bl + 2.0 * bc + br)) * 0.25
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)
    return np.clip(rgb, 0.0, 1.0)


def _height_to_normal(height, strength=2.5):
    return _sobel_normal(height, strength=strength)


def _load_plate_rgb(filename, rot90=0):
    """Load a real photographic 1024x1024 PBR plate from assets/pbr_plates/ into a float32 (H,W,3) sRGB array."""
    full_path = os.path.join(PBR_PLATE_DIR, filename)
    if not os.path.exists(full_path):
        raise FileNotFoundError(f"Missing required photographic PBR plate: {full_path}")
    img = bpy.data.images.load(full_path, check_existing=False)
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    rgb = buf.reshape((h, w, 4))[:, :, :3].copy()
    if rot90 % 4 != 0:
        rgb = np.rot90(rgb, k=rot90 % 4).copy()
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


def _make_image_rgba(name, rgba, colorspace="sRGB"):
    h, w, _ = rgba.shape
    img = bpy.data.images.new(name, width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(np.clip(rgba, 0.0, 1.0).astype(np.float32).ravel())
    img.pack()
    return img


def _get_gltf_occlusion_group():
    """Return or create Blender's standard glTF Material Output node group so ORM Red exports as occlusionTexture."""
    grp_name = "glTF Material Output"
    if grp_name in bpy.data.node_groups:
        return bpy.data.node_groups[grp_name]
    grp = bpy.data.node_groups.new(grp_name, "ShaderNodeTree")
    if hasattr(grp, "interface"):
        grp.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    else:
        grp.inputs.new("NodeSocketFloat", "Occlusion")
    return grp


def make_pbr_mat(name, base_rgb, orm_rgb, normal_rgb, normal_strength=0.65, clearcoat=0.0, coat_roughness=0.08):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    # BaseColor
    t_col = nt.nodes.new("ShaderNodeTexImage")
    t_col.image = _make_image(f"{name}_albedo", base_rgb, "sRGB")
    nt.links.new(mp.outputs["Vector"], t_col.inputs["Vector"])
    nt.links.new(t_col.outputs["Color"], bsdf.inputs["Base Color"])

    # ORM (R=AO, G=Roughness, B=Metallic) - single packed texture shared with glTF Occlusion!
    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = _make_image(f"{name}_orm", orm_rgb, "Non-Color")
    nt.links.new(mp.outputs["Vector"], t_orm.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    sep.mode = "RGB"
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    # Wire R channel to glTF Material Output -> Occlusion so glTF 2.0 exports occlusionTexture cleanly
    gltf_node = nt.nodes.new("ShaderNodeGroup")
    gltf_node.node_tree = _get_gltf_occlusion_group()
    nt.links.new(sep.outputs["Red"], gltf_node.inputs["Occlusion"])

    # Normal
    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    t_nrm.image = _make_image(f"{name}_normal", normal_rgb, "Non-Color")
    nt.links.new(mp.outputs["Vector"], t_nrm.inputs["Vector"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = normal_strength
    nt.links.new(t_nrm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    if clearcoat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = clearcoat
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness

    return mat


def make_contact_ao_mat():
    """Build soft radial/rounded-box Gaussian contact shadow decal material for grounded prop weight."""
    S = 256
    coords = np.linspace(-1.0, 1.0, S, dtype=np.float32)
    yy, xx = np.meshgrid(coords, coords, indexing="ij")
    # Smooth super-elliptical box falloff (n=2.6) so rectangular bases and circular bases both ground naturally
    r = (np.abs(xx) ** 2.6 + np.abs(yy) ** 2.6) ** (1.0 / 2.6)
    alpha = np.clip(np.exp(-((r / 0.56) ** 2.4)) * 0.78, 0.0, 0.78)
    alpha = alpha * np.clip((1.0 - r) / 0.18, 0.0, 1.0)
    rgba = np.zeros((S, S, 4), dtype=np.float32)
    rgba[:, :, 3] = alpha

    mat = bpy.data.materials.new("Mat_Contact_AO")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.01, 0.01, 0.012, 1.0)
    bsdf.inputs["Roughness"].default_value = 1.0
    bsdf.inputs["Metallic"].default_value = 0.0
    t_ao = nt.nodes.new("ShaderNodeTexImage")
    t_ao.image = _make_image_rgba("Mat_Contact_AO_alpha", rgba, "sRGB")
    nt.links.new(t_ao.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_ao.outputs["Alpha"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    return mat


def make_simple_mat(name, color, roughness=0.5, metallic=0.0, emission=None, emission_strength=0.0, alpha=1.0, clearcoat=0.0, coat_roughness=0.08):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 0.999:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
    if clearcoat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = clearcoat
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    return mat


def _build_branded_label_materials(mats):
    """Build crisp procedural branded label PBR materials for shelf bottles, aerosol cans, bins & wall charts."""
    # A. 5W-30 SYNTHETIC MOTOR OIL jug wrap (dark amber-gold bottle with charcoal/gold/crimson label)
    S = 512
    n_wear = _fbm(S, [8, 24, 64], 201)
    img = np.zeros((S, S, 3), dtype=np.float32)
    img[:, :, :] = (0.14, 0.11, 0.06)  # dark amber-charcoal HDPE jug body
    # Glossy metallic gold & black front label panel
    _draw_rect(img, 36, 70, 476, 442, (0.09, 0.095, 0.11))
    _draw_rect(img, 36, 70, 476, 120, (0.72, 0.48, 0.07))   # gold top banner
    _draw_rect(img, 36, 120, 476, 134, (0.58, 0.08, 0.06))  # crimson racing stripe
    _draw_rect(img, 36, 412, 476, 442, (0.64, 0.42, 0.06))  # gold bottom trim
    _draw_text(img, 36, 82, "APEX SYNTHETIC", 4, (0.07, 0.07, 0.08), center_w=440)
    _draw_rect(img, 72, 160, 440, 265, (0.14, 0.12, 0.08))
    _draw_text(img, 72, 184, "5W-30", 11, (0.94, 0.72, 0.16), center_w=368)
    _draw_text(img, 36, 286, "FULL SYNTHETIC", 4, (0.86, 0.85, 0.80), center_w=440)
    _draw_text(img, 36, 330, "MOTOR OIL", 5, (0.92, 0.70, 0.20), center_w=440)
    _draw_text(img, 36, 380, "API SP  5 QUARTS", 3, (0.68, 0.70, 0.74), center_w=440)
    # Oil smudges & workshop patina
    img = np.clip(img * (0.86 + 0.24 * n_wear[:, :, None]), 0.02, 0.96)
    orm = np.stack([
        np.full((S, S), 0.94, dtype=np.float32),
        np.clip(0.32 + 0.18 * (1.0 - n_wear), 0.20, 0.56),
        np.full((S, S), 0.04, dtype=np.float32),
    ], axis=-1)
    mats["label_motor_oil"] = make_pbr_mat(
        "Mat_Label_MotorOil", img, orm, _height_to_normal(n_wear, 0.8), normal_strength=0.18, clearcoat=0.35
    )

    # B. BRAKE CLEANER aerosol can wrap (classic crimson-red / off-white / black industrial spray can)
    n_wear = _fbm(S, [8, 24, 64], 202)
    img = np.zeros((S, S, 3), dtype=np.float32)
    img[:, :, :] = (0.76, 0.74, 0.69)  # off-white tin label
    _draw_rect(img, 0, 0, 512, 145, (0.58, 0.06, 0.05))     # deep red upper band
    _draw_rect(img, 0, 145, 512, 165, (0.08, 0.09, 0.10))   # black stripe
    _draw_rect(img, 0, 390, 512, 512, (0.09, 0.095, 0.11))  # dark lower warning band
    _draw_rect(img, 0, 378, 512, 390, (0.82, 0.58, 0.08))   # amber hazard rule
    _draw_text(img, 0, 34, "SHOP PRO", 5, (0.94, 0.90, 0.82), center_w=512)
    _draw_text(img, 0, 92, "NON-CHLORINATED", 3, (0.92, 0.76, 0.42), center_w=512)
    _draw_text(img, 0, 196, "BRAKE", 9, (0.58, 0.06, 0.05), center_w=512)
    _draw_text(img, 0, 276, "CLEANER", 8, (0.09, 0.10, 0.12), center_w=512)
    _draw_text(img, 0, 346, "FAST DRY DEGREASER", 3, (0.28, 0.28, 0.30), center_w=512)
    _draw_text(img, 0, 422, "DANGER FLAMMABLE", 3, (0.92, 0.72, 0.18), center_w=512)
    _draw_text(img, 0, 460, "NET WT 14 OZ", 3, (0.76, 0.76, 0.74), center_w=512)
    img = np.clip(img * (0.84 + 0.24 * n_wear[:, :, None]), 0.02, 0.95)
    orm = np.stack([
        np.full((S, S), 0.95, dtype=np.float32),
        np.clip(0.28 + 0.16 * (1.0 - n_wear), 0.18, 0.48),
        np.full((S, S), 0.28, dtype=np.float32),
    ], axis=-1)
    mats["label_brake_cleaner"] = make_pbr_mat(
        "Mat_Label_BrakeCleaner", img, orm, _height_to_normal(n_wear, 0.7), normal_strength=0.16, clearcoat=0.45
    )

    # C. COOLANT 50/50 emerald-green jug wrap
    n_wear = _fbm(S, [8, 24, 64], 203)
    img = np.zeros((S, S, 3), dtype=np.float32)
    img[:, :, :] = (0.06, 0.24, 0.13)  # deep emerald antifreeze HDPE jug
    _draw_rect(img, 36, 76, 476, 436, (0.10, 0.14, 0.12))
    _draw_rect(img, 36, 76, 476, 140, (0.12, 0.52, 0.26))
    _draw_rect(img, 36, 140, 476, 156, (0.86, 0.72, 0.10))
    _draw_text(img, 36, 92, "EXTENDED LIFE", 4, (0.94, 0.96, 0.92), center_w=440)
    _draw_text(img, 36, 184, "COOLANT", 8, (0.92, 0.94, 0.88), center_w=440)
    _draw_text(img, 36, 266, "50/50", 10, (0.28, 0.88, 0.46), center_w=440)
    _draw_text(img, 36, 358, "ETHYLENE GLYCOL", 3, (0.84, 0.78, 0.36), center_w=440)
    _draw_text(img, 36, 396, "-37C TO +129C", 3, (0.74, 0.80, 0.76), center_w=440)
    img = np.clip(img * (0.86 + 0.22 * n_wear[:, :, None]), 0.02, 0.95)
    orm = np.stack([
        np.full((S, S), 0.94, dtype=np.float32),
        np.clip(0.30 + 0.16 * (1.0 - n_wear), 0.20, 0.52),
        np.full((S, S), 0.02, dtype=np.float32),
    ], axis=-1)
    mats["label_coolant"] = make_pbr_mat(
        "Mat_Label_Coolant", img, orm, _height_to_normal(n_wear, 0.7), normal_strength=0.18, clearcoat=0.35
    )

    # D. PENETRATING OIL navy-and-gold aerosol wrap
    n_wear = _fbm(S, [8, 24, 64], 204)
    img = np.zeros((S, S, 3), dtype=np.float32)
    img[:, :, :] = (0.06, 0.13, 0.28)
    _draw_rect(img, 0, 145, 512, 310, (0.84, 0.64, 0.10))
    _draw_rect(img, 0, 310, 512, 326, (0.58, 0.07, 0.06))
    _draw_text(img, 0, 46, "PENETRATING", 5, (0.90, 0.92, 0.94), center_w=512)
    _draw_text(img, 0, 96, "MULTI-USE LUBE", 3, (0.82, 0.68, 0.28), center_w=512)
    _draw_text(img, 0, 186, "WD-82", 11, (0.06, 0.12, 0.26), center_w=512)
    _draw_text(img, 0, 360, "STOPS SQUEAKS", 3, (0.84, 0.86, 0.90), center_w=512)
    _draw_text(img, 0, 405, "LOOSENS RUST", 3, (0.84, 0.86, 0.90), center_w=512)
    img = np.clip(img * (0.85 + 0.24 * n_wear[:, :, None]), 0.02, 0.95)
    orm = np.stack([
        np.full((S, S), 0.95, dtype=np.float32),
        np.clip(0.26 + 0.15 * (1.0 - n_wear), 0.16, 0.45),
        np.full((S, S), 0.34, dtype=np.float32),
    ], axis=-1)
    mats["label_wd_lube"] = make_pbr_mat(
        "Mat_Label_PenetratingOil", img, orm, _height_to_normal(n_wear, 0.6), normal_strength=0.14, clearcoat=0.45
    )

    # E. Corrugated Parts Bins Stock Labels (512x512: top half 6061-T6 BILLET, bottom half M6 FASTENERS)
    n_cb = _fbm(S, [8, 24, 64], 205)
    img = np.zeros((S, S, 3), dtype=np.float32)
    img[:, :, :] = (0.34, 0.24, 0.14)  # rich weathered kraft corrugated cardboard
    # Top white inventory sticker (y=24..228)
    _draw_rect(img, 24, 24, 488, 228, (0.78, 0.75, 0.68))
    _draw_rect(img, 24, 24, 488, 72, (0.10, 0.11, 0.13))
    _draw_text(img, 24, 34, "RAW STOCK BIN A-04", 3, (0.88, 0.68, 0.22), center_w=464)
    _draw_text(img, 24, 96, "6061-T6 BILLET", 5, (0.09, 0.09, 0.10), center_w=464)
    _draw_text(img, 24, 154, "BAR 75MM  CNC READY", 3, (0.28, 0.26, 0.24), center_w=464)
    # Barcode stripes
    for bx in range(56, 456, 10):
        if (bx // 10) % 3 != 0:
            _draw_rect(img, bx, 190, bx + 4, 218, (0.10, 0.10, 0.10))
    # Bottom white inventory sticker (y=276..484)
    _draw_rect(img, 24, 276, 488, 484, (0.78, 0.75, 0.68))
    _draw_rect(img, 24, 276, 488, 324, (0.46, 0.08, 0.06))
    _draw_text(img, 24, 286, "HARDWARE BIN B-12", 3, (0.94, 0.90, 0.82), center_w=464)
    _draw_text(img, 24, 348, "M6 FASTENERS", 5, (0.09, 0.09, 0.10), center_w=464)
    _draw_text(img, 24, 406, "A4-80 SHCS  12.0 NM", 3, (0.28, 0.26, 0.24), center_w=464)
    for bx in range(56, 456, 12):
        if (bx // 12) % 2 == 0:
            _draw_rect(img, bx, 442, bx + 5, 472, (0.10, 0.10, 0.10))
    img = np.clip(img * (0.86 + 0.22 * n_cb[:, :, None]), 0.02, 0.94)
    orm = np.stack([
        np.full((S, S), 0.94, dtype=np.float32),
        np.clip(0.84 + 0.10 * (1.0 - n_cb), 0.72, 0.96),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["label_parts_bin"] = make_pbr_mat(
        "Mat_Label_PartsBin", img, orm, _height_to_normal(n_cb, 1.4), normal_strength=0.35
    )

    # F. Wall Charts & Shop Calendar Atlas (1024x512: left = TORQUE SPEC CHART, right = SHOP CALENDAR + SCHEMATIC)
    W, H = 1024, 512
    n_p = _fbm(512, [8, 24, 64], 206)
    n_p_w = np.repeat(n_p, 2, axis=1)
    img = np.zeros((H, W, 3), dtype=np.float32)
    # Left panel: Aged Industrial Torque Conversion Chart (x: 0..512)
    _draw_rect(img, 0, 0, 512, 512, (0.76, 0.71, 0.60))
    _draw_rect(img, 14, 14, 498, 498, (0.72, 0.67, 0.56))
    _draw_rect(img, 22, 22, 490, 94, (0.12, 0.14, 0.17))
    _draw_text(img, 22, 34, "METRIC TORQUE", 5, (0.92, 0.70, 0.24), center_w=468)
    _draw_text(img, 22, 70, "FASTENER CONVERSION", 2, (0.80, 0.82, 0.84), center_w=468)
    rows_txt = [
        "M5  0.8   6.0 NM",
        "M6  1.0  12.0 NM",
        "M8  1.25 25.0 NM",
        "M10 1.5  49.0 NM",
        "M12 1.75 85.0 NM",
        "M14 2.0 135.0 NM",
    ]
    for ri, line in enumerate(rows_txt):
        ry = 120 + ri * 54
        if ri % 2 == 0:
            _draw_rect(img, 28, ry - 8, 484, ry + 36, (0.65, 0.60, 0.50))
        col_t = (0.58, 0.08, 0.06) if ri == 1 else (0.12, 0.12, 0.13)
        _draw_text(img, 44, ry + 4, line, 4, col_t)
    _draw_text(img, 22, 456, "THERMOLOCK SPEC M6 = 12 NM", 2, (0.16, 0.15, 0.14), center_w=468)

    # Right panel: Framed Automotive Cooling Schematic + Shop Calendar (x: 512..1024)
    _draw_rect(img, 512, 0, 1024, 512, (0.10, 0.14, 0.20))  # blueprint navy
    _draw_rect(img, 528, 16, 1008, 496, (0.09, 0.16, 0.26))
    _draw_rect(img, 528, 16, 1008, 76, (0.14, 0.24, 0.38))
    _draw_text(img, 528, 32, "THERMOLOCK-82 FLOW", 4, (0.86, 0.92, 0.98), center_w=480)
    # Technical schematic lines on right half
    _draw_rect(img, 560, 118, 976, 122, (0.52, 0.72, 0.88))
    _draw_rect(img, 560, 330, 976, 334, (0.52, 0.72, 0.88))
    _draw_rect(img, 560, 118, 564, 334, (0.52, 0.72, 0.88))
    _draw_rect(img, 972, 118, 976, 334, (0.52, 0.72, 0.88))
    # Valve cross-section diagram inside frame
    _draw_rect(img, 690, 165, 845, 285, (0.20, 0.34, 0.48))
    _draw_rect(img, 735, 190, 800, 260, (0.82, 0.62, 0.20))  # brass wax core
    _draw_rect(img, 610, 215, 690, 238, (0.56, 0.78, 0.94))  # inlet
    _draw_rect(img, 845, 215, 925, 238, (0.28, 0.84, 0.56))  # radiator out
    _draw_text(img, 540, 366, "BYPASS LOCK: 82C WAX", 3, (0.82, 0.90, 0.96), center_w=456)
    _draw_text(img, 540, 410, "STROKE: 8.0MM  0 SCCM", 3, (0.36, 0.88, 0.60), center_w=456)
    _draw_text(img, 540, 452, "REV A  DETROIT LAB", 3, (0.86, 0.70, 0.32), center_w=456)

    img = np.clip(img * (0.86 + 0.22 * n_p_w[:, :, None]), 0.02, 0.95)
    orm = np.stack([
        np.full((H, W), 0.95, dtype=np.float32),
        np.clip(0.76 + 0.14 * (1.0 - n_p_w), 0.58, 0.92),
        np.zeros((H, W), dtype=np.float32),
    ], axis=-1)
    mats["wall_charts"] = make_pbr_mat(
        "Mat_Wall_Charts", img, orm, _height_to_normal(n_p_w, 0.8), normal_strength=0.18
    )

    # G. Red Mechanic Cotton Shop Rags Stack (256px woven crimson cloth)
    S = 256
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    weave = 0.5 + 0.25 * np.sin(x * 240.0 * math.pi) + 0.25 * np.sin(y * 240.0 * math.pi)
    stain = _fbm(S, [6, 16, 48], 207)
    rv = 0.72 + 0.24 * (stain - 0.5) + 0.08 * (weave - 0.5)
    rag_red_base = np.stack([
        np.clip(0.42 * rv, 0.04, 0.62),
        np.clip(0.065 * rv, 0.01, 0.14),
        np.clip(0.055 * rv, 0.01, 0.12),
    ], axis=-1)
    rag_red_orm = np.stack([
        np.full((S, S), 0.90, dtype=np.float32),
        np.clip(0.90 + 0.08 * (1.0 - weave), 0.80, 0.98),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["red_shop_rag"] = make_pbr_mat(
        "Mat_Red_Shop_Rag", rag_red_base, rag_red_orm, _height_to_normal(0.65 * weave + 0.35 * stain, 2.5), normal_strength=0.72
    )


def build_materials():
    """Build photorealistic PBR materials from real 1024x1024 photographic plates + Sobel normal/roughness maps."""
    mats = {}

    # 1. EPOXY CONCRETE SLAB FLOOR (1024px real photographic plate: trowel swirls, aggregate & oil sheen!)
    floor_rgb = _load_plate_rgb("epoxy_concrete_floor.jpg", rot90=0)
    floor_lum = 0.299 * floor_rgb[:, :, 0] + 0.587 * floor_rgb[:, :, 1] + 0.114 * floor_rgb[:, :, 2]
    floor_macro = _box_blur(floor_lum, radius=18)
    floor_mid = _box_blur(floor_lum, radius=4)
    floor_fine = floor_lum - _box_blur(floor_lum, radius=2)
    # Dark trowel-burnished / oil-stained patches gleam lower roughness (~0.24-0.38); dusty pores stay matte (~0.76)
    floor_oil = np.clip((0.285 - floor_macro) * 6.5, 0.0, 1.0)
    floor_pits = np.clip((floor_mid - floor_lum) * 8.0, 0.0, 1.0)
    conc_base = np.clip(floor_rgb * 0.94, 0.015, 0.92)
    conc_rough = np.clip(0.68 + 0.18 * floor_pits - 0.38 * floor_oil + 0.10 * (floor_lum - floor_macro), 0.22, 0.92)
    conc_ao = np.clip(0.96 - 0.34 * floor_pits - 0.12 * np.clip(floor_macro - floor_lum, 0.0, 1.0), 0.52, 1.0)
    conc_orm = np.stack([conc_ao, conc_rough, np.clip(0.08 * floor_oil, 0.0, 0.10)], axis=-1)
    h_conc = 0.55 * (floor_lum - floor_macro) + 1.10 * floor_fine - 0.22 * floor_pits
    mats["concrete_slab"] = make_pbr_mat(
        "Mat_Concrete_Slab", conc_base, conc_orm, _sobel_normal(h_conc, 5.2), normal_strength=0.84
    )

    # 2. CMU CINDERBLOCK GARAGE WALL (1024px real photographic plate: weathered dark-gray painted blocks & mortar!)
    cmu_rgb = _load_plate_rgb("cinderblock_garage_wall.jpg", rot90=0)
    cmu_lum = 0.299 * cmu_rgb[:, :, 0] + 0.587 * cmu_rgb[:, :, 1] + 0.114 * cmu_rgb[:, :, 2]
    cmu_macro = _box_blur(cmu_lum, radius=10)
    cmu_fine = cmu_lum - _box_blur(cmu_lum, radius=2)
    # Detect recessed gritty mortar joints via warm chroma shift (R - B) + local luminance trough
    cmu_warmth = np.clip((cmu_rgb[:, :, 0] - cmu_rgb[:, :, 2] - 0.012) * 14.0, 0.0, 1.0)
    cmu_trough = np.clip((cmu_macro - cmu_lum) * 7.5, 0.0, 1.0)
    mortar_mask = np.clip(0.65 * cmu_trough + 0.55 * cmu_warmth, 0.0, 1.0)
    cmu_base = np.clip(cmu_rgb * 0.90, 0.018, 0.90)
    cmu_rough = np.clip(0.80 + 0.14 * mortar_mask + 0.08 * np.clip(-cmu_fine * 5.0, 0.0, 1.0), 0.72, 0.98)
    cmu_ao = np.clip(1.0 - 0.52 * mortar_mask - 0.22 * cmu_trough, 0.36, 1.0)
    cmu_orm = np.stack([cmu_ao, cmu_rough, np.zeros_like(cmu_lum)], axis=-1)
    h_cmu = 0.50 * cmu_lum + 1.15 * cmu_fine - 0.42 * mortar_mask
    mats["cmu_wall"] = make_pbr_mat(
        "Mat_CMU_Cinderblock", cmu_base, cmu_orm, _sobel_normal(h_cmu, 6.4), normal_strength=1.22
    )

    # 3. AGED BUTCHER-BLOCK OAK WORKBENCH (1024px real photographic plate: coffee/oil rings, grain & wrench scratches!)
    # Rotate 90 deg so the ~20 butcher-block oak strips run horizontally along the 2.4m workbench length (X axis)
    oak_rgb = _load_plate_rgb("oak_workbench_wood.jpg", rot90=1)
    oak_lum = 0.299 * oak_rgb[:, :, 0] + 0.587 * oak_rgb[:, :, 1] + 0.114 * oak_rgb[:, :, 2]
    oak_macro = _box_blur(oak_lum, radius=14)
    oak_fine = oak_lum - _box_blur(oak_lum, radius=2)
    # Dark oil/coffee stain zones have satin-gloss oil sheen; dry scratches & plank joints are matte with deeper AO
    oak_oil = np.clip((0.36 - oak_macro) * 5.0, 0.0, 1.0)
    oak_grooves = np.clip((oak_macro - oak_lum) * 6.5, 0.0, 1.0)
    oak_base = np.clip(np.power(oak_rgb, 1.06) * 0.95, 0.015, 0.95)
    oak_rough = np.clip(0.52 + 0.24 * oak_grooves - 0.22 * oak_oil + 0.12 * np.clip(-oak_fine * 4.0, 0.0, 1.0), 0.24, 0.86)
    oak_ao = np.clip(1.0 - 0.46 * oak_grooves, 0.44, 1.0)
    oak_orm = np.stack([oak_ao, oak_rough, np.zeros_like(oak_lum)], axis=-1)
    h_oak = 0.48 * oak_lum + 1.25 * oak_fine - 0.34 * oak_grooves
    mats["oak_bench"] = make_pbr_mat(
        "Mat_Oak_ButcherBlock", oak_base, oak_orm, _sobel_normal(h_oak, 5.2), normal_strength=0.92, clearcoat=0.18, coat_roughness=0.30
    )

    # 4. TIMBER RAFTERS & SHEATHING (512px dark aged framing lumber derived from oak grain)
    S = 512
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    t_n = _fbm(S, [4, 8, 24], 41)
    t_grain = 0.5 + 0.5 * np.sin((y * 28.0 + 3.0 * t_n) * 6.283)
    t_v = 0.62 + 0.25 * t_grain + 0.15 * (t_n - 0.5)
    timb_base = np.stack([0.21 * t_v, 0.125 * t_v, 0.065 * t_v], axis=-1)
    timb_orm = np.stack([
        np.full((S, S), 0.90, dtype=np.float32),
        np.clip(0.82 + 0.12 * (1.0 - t_grain), 0.70, 0.95),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["timber"] = make_pbr_mat(
        "Mat_Aged_Timber", timb_base, timb_orm, _sobel_normal(0.5 * t_grain + 0.5 * t_n, 2.8), normal_strength=0.68
    )

    # 5. AGED GARAGE DRYWALL (512px dark-scuffed garage plaster)
    S = 512
    dw_m = _fbm(S, [4, 8, 16, 32], 51)
    dw_f = _fbm(S, [32, 64, 128], 52)
    dw_v = 0.32 + 0.08 * (dw_m - 0.5) + 0.03 * (dw_f - 0.5)
    dw_base = np.stack([dw_v * 0.98, dw_v * 0.97, dw_v * 0.94], axis=-1)
    dw_orm = np.stack([
        np.full((S, S), 0.95, dtype=np.float32),
        np.clip(0.88 + 0.08 * (1.0 - dw_f), 0.78, 0.97),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["drywall"] = make_pbr_mat(
        "Mat_Aged_Drywall", dw_base, dw_orm, _sobel_normal(dw_f, 1.4), normal_strength=0.35
    )

    # Load real 1024x1024 photographic CNC Brushed Steel plate (shared across machined steel, galvanized trim, pegboard & iron!)
    steel_rgb = _load_plate_rgb("cnc_brushed_steel.jpg", rot90=0)
    steel_lum = 0.299 * steel_rgb[:, :, 0] + 0.587 * steel_rgb[:, :, 1] + 0.114 * steel_rgb[:, :, 2]
    steel_macro = _box_blur(steel_lum, radius=10)
    steel_fine = steel_lum - _box_blur(steel_lum, radius=2)
    steel_nrm = _sobel_normal(0.45 * (steel_lum - steel_macro) + 1.20 * steel_fine, 4.2)

    # 6. PERFORATED METAL PEGBOARD (1024px: real photographic brushed steel substrate + crisp recessed holes!)
    S = steel_rgb.shape[0]
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    gx = (x * 48.0) % 1.0 - 0.5
    gy = (y * 26.0) % 1.0 - 0.5
    dist = np.sqrt(gx * gx + gy * gy)
    hole = np.clip((0.19 - dist) / 0.035, 0.0, 1.0)
    bevel_rim = np.exp(-((dist - 0.225) / 0.028) ** 2) * 0.16
    in_field = (x > 0.03) & (x < 0.97) & (y > 0.04) & (y < 0.96)
    hole = hole * in_field.astype(np.float32)
    bevel_rim = bevel_rim * in_field.astype(np.float32)
    peg_base = np.clip(steel_rgb * 0.72 * (1.0 - 0.94 * hole[:, :, None]) + bevel_rim[:, :, None] * 0.12, 0.012, 0.88)
    peg_orm = np.stack([
        np.clip(1.0 - 0.90 * hole, 0.08, 1.0),
        np.clip(0.32 + 0.18 * (1.0 - steel_lum) + 0.56 * hole, 0.20, 0.96),
        np.clip(0.84 * (1.0 - hole), 0.0, 0.90),
    ], axis=-1)
    h_peg = 1.0 - hole + 0.14 * bevel_rim + 0.35 * steel_fine
    mats["pegboard"] = make_pbr_mat(
        "Mat_Perforated_Pegboard", peg_base, peg_orm, _sobel_normal(h_peg, 5.2), normal_strength=0.96
    )

    # 7. WEATHERED INDUSTRIAL BRUSHED / GALVANIZED STEEL (512px from real cnc_brushed_steel.jpg plate!)
    st512 = steel_rgb[::2, ::2, :]
    stl512 = steel_lum[::2, ::2]
    stf512 = steel_fine[::2, ::2]
    st512_nrm = _sobel_normal(0.50 * stl512 + 1.15 * stf512, 3.8)
    galv_base = np.clip(st512 * np.array([0.84, 0.86, 0.89], dtype=np.float32), 0.04, 0.90)
    galv_orm = np.stack([
        np.clip(0.86 + 0.14 * stl512, 0.68, 1.0),
        np.clip(0.28 + 0.22 * (1.0 - stl512) + 0.14 * np.abs(stf512) * 4.0, 0.18, 0.62),
        np.full_like(stl512, 0.88),
    ], axis=-1)
    mats["galv_steel"] = make_pbr_mat(
        "Mat_Galvanized_Steel", galv_base, galv_orm, st512_nrm, normal_strength=0.52
    )

    # 7B. MACHINED CNC BRUSHED STAINLESS / ALUMINUM (1024px full-res from real cnc_brushed_steel.jpg plate!)
    alum_base = np.clip(steel_rgb * np.array([1.22, 1.25, 1.30], dtype=np.float32), 0.18, 0.96)
    alum_orm = np.stack([
        np.clip(0.90 + 0.10 * steel_lum, 0.78, 1.0),
        np.clip(0.18 + 0.18 * (1.0 - steel_lum), 0.12, 0.42),
        np.full_like(steel_lum, 0.94),
    ], axis=-1)
    mats["brushed_alum"] = make_pbr_mat(
        "Mat_Brushed_Aluminum", alum_base, alum_orm, steel_nrm, normal_strength=0.46
    )

    # 7C. CAST IRON / GUNMETAL STEEL (512px real industrial_enamel_metal.jpg sand-cast dark oiled iron!)
    enamel_rgb = _load_plate_rgb("industrial_enamel_metal.jpg", rot90=0)
    en512 = enamel_rgb[::2, ::2, :]
    enl512 = 0.299 * en512[:, :, 0] + 0.587 * en512[:, :, 1] + 0.114 * en512[:, :, 2]
    en_macro = _box_blur(enl512, radius=10)
    en_fine = enl512 - _box_blur(enl512, radius=2)
    en512_nrm = _sobel_normal(0.55 * (enl512 - en_macro) + 1.35 * en_fine, 5.4)

    iron_base = np.clip(en512 * np.array([0.46, 0.45, 0.44], dtype=np.float32), 0.022, 0.22)
    iron_orm = np.stack([
        np.clip(0.82 + 0.18 * enl512, 0.58, 1.0),
        np.clip(0.46 + 0.24 * (1.0 - enl512), 0.30, 0.76),
        np.full_like(enl512, 0.80),
    ], axis=-1)
    mats["dark_iron"] = make_pbr_mat(
        "Mat_Cast_Iron", iron_base, iron_orm, en512_nrm, normal_strength=0.68
    )

    # 7D. WEATHERED DARK OILED CAST-IRON BENCH VISE (512px: industrial_enamel_metal.jpg + oiled patina!)
    vise_oil = _fbm(512, [6, 16, 48], 711)
    vise_base = np.clip(
        en512 * np.array([1.05, 0.96, 0.86], dtype=np.float32) * (0.76 + 0.42 * vise_oil[:, :, None]),
        0.075, 0.38
    )
    vise_orm = np.stack([
        np.clip(0.78 + 0.22 * enl512, 0.52, 1.0),
        np.clip(0.36 + 0.26 * (1.0 - enl512) - 0.10 * vise_oil, 0.22, 0.72),
        np.clip(0.76 + 0.14 * vise_oil, 0.64, 0.92),
    ], axis=-1)
    mats["cast_iron_vise"] = make_pbr_mat(
        "Mat_Cast_Iron_Vise", vise_base, vise_orm, en512_nrm, normal_strength=0.96
    )

    # 7E. BRUSHED 316 STAINLESS STEEL (512px from cnc_brushed_steel.jpg: crisp satin stainless for dyno frame & calipers!)
    ss_base = np.clip(st512 * np.array([1.06, 1.08, 1.12], dtype=np.float32), 0.16, 0.92)
    ss_orm = np.stack([
        np.clip(0.88 + 0.12 * stl512, 0.74, 1.0),
        np.clip(0.20 + 0.16 * (1.0 - stl512), 0.14, 0.42),
        np.full_like(stl512, 0.96),
    ], axis=-1)
    mats["brushed_stainless"] = make_pbr_mat(
        "Mat_Brushed_Stainless_316", ss_base, ss_orm, st512_nrm, normal_strength=0.52
    )

    # 7F. PROCEDURAL WOVEN BRAIDED STAINLESS-STEEL HOSE (512px: true 45-deg over/under 4-strand metallic wire weave!)
    S = 512
    yy = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, S, dtype=np.float32)[None, :]
    # Rotated weave coordinates (12 diamond repeats per tile)
    u_d = (xx + yy) * 12.0
    v_d = (xx - yy) * 12.0
    # Bundle envelope + 4 parallel steel wire filaments per bundle
    bu = np.clip(np.sin(u_d * math.pi) ** 2, 0.0, 1.0)
    bv = np.clip(np.sin(v_d * math.pi) ** 2, 0.0, 1.0)
    fil_u = 0.65 + 0.35 * np.abs(np.sin(u_d * math.pi * 4.0))
    fil_v = 0.65 + 0.35 * np.abs(np.sin(v_d * math.pi * 4.0))
    # Checkerboard over/under alternation between diagonal strands
    parity = (np.floor(u_d).astype(np.int32) + np.floor(v_d).astype(np.int32)) & 1
    h_u = bu * fil_u * (1.0 - 0.38 * parity)
    h_v = bv * fil_v * (0.62 + 0.38 * parity)
    h_braid = np.maximum(h_u, h_v)
    crevice = np.clip((0.36 - h_braid) * 2.8, 0.0, 1.0)
    br_val = np.clip(0.24 + 0.68 * h_braid - 0.16 * crevice, 0.05, 0.95)
    braid_base = np.stack([br_val * 0.96, br_val * 0.98, br_val * 1.02], axis=-1)
    braid_orm = np.stack([
        np.clip(0.32 + 0.68 * h_braid, 0.24, 1.0),
        np.clip(0.18 + 0.42 * crevice + 0.08 * (1.0 - h_braid), 0.14, 0.72),
        np.clip(0.95 - 0.35 * crevice, 0.55, 0.98),
    ], axis=-1)
    mats["braided_hose"] = make_pbr_mat(
        "Mat_Braided_Steel_Hose", braid_base, braid_orm, _sobel_normal(h_braid, 6.8), normal_strength=1.22
    )

    # 7G. AGED SOLID BRASS (512px from industrial_enamel_metal + cnc_brushed_steel: warm antique brass patina!)
    br_tarnish = _fbm(512, [6, 18, 48], 712)
    brass_m = 0.65 * st512 + 0.35 * en512
    brass_base = np.clip(
        brass_m * np.array([1.28, 0.94, 0.36], dtype=np.float32) * (0.72 + 0.38 * br_tarnish[:, :, None]),
        0.08, 0.88
    )
    brass_orm = np.stack([
        np.clip(0.78 + 0.22 * br_tarnish, 0.58, 1.0),
        np.clip(0.24 + 0.26 * (1.0 - br_tarnish) + 0.08 * (1.0 - stl512), 0.18, 0.58),
        np.clip(0.88 + 0.08 * stl512, 0.80, 0.96),
    ], axis=-1)
    mats["aged_brass"] = make_pbr_mat(
        "Mat_Aged_Brass", brass_base, brass_orm, _sobel_normal(0.55 * stl512 + 0.45 * enl512, 3.4), normal_strength=0.45
    )

    # 7H. RED/BLACK BRAIDED THERMOCOUPLE SENSOR WIRE (256px diagonal woven jacket!)
    S = 256
    yy = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, S, dtype=np.float32)[None, :]
    tc_u = (xx * 6.0 + yy * 18.0) % 1.0
    tc_v = (xx * 6.0 - yy * 18.0) % 1.0
    is_red = ((tc_u < 0.48) ^ (tc_v < 0.24)).astype(np.float32)
    tc_h = 0.5 + 0.25 * np.sin(tc_u * 2.0 * math.pi) + 0.25 * np.sin(tc_v * 2.0 * math.pi)
    tc_base = np.stack([
        0.05 + 0.52 * is_red,
        0.03 + 0.04 * is_red,
        0.03 + 0.03 * is_red,
    ], axis=-1) * (0.78 + 0.28 * tc_h[:, :, None])
    tc_orm = np.stack([
        np.clip(0.70 + 0.30 * tc_h, 0.55, 1.0),
        np.full((S, S), 0.72, dtype=np.float32),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["thermocouple_wire"] = make_pbr_mat(
        "Mat_Thermocouple_Braid", np.clip(tc_base, 0.02, 0.85), tc_orm, _sobel_normal(tc_h, 3.6), normal_strength=0.72
    )

    # 7I. DIGITAL VERNIER CALIPER LCD & MILLIMETER BEAM SCALE (512px: top=LCD "82.00 MM", bottom=etched mm rule!)
    S = 512
    cal_img = np.zeros((S, S, 3), dtype=np.float32)
    # Top half (y=0..255 in top-down coords): dark satin plastic/metal bezel + sage-gray digital LCD screen
    _draw_rect(cal_img, 0, 0, 512, 256, (0.14, 0.15, 0.16))
    _draw_rect(cal_img, 24, 24, 488, 200, (0.06, 0.065, 0.07))
    _draw_rect(cal_img, 42, 42, 470, 174, (0.48, 0.52, 0.44))  # classic reflective monochrome LCD
    _draw_text(cal_img, 48, 68, "82.00", 11, (0.06, 0.08, 0.07), center_w=340)
    _draw_text(cal_img, 396, 128, "MM", 4, (0.08, 0.10, 0.09))
    _draw_text(cal_img, 54, 214, "IN/MM", 3, (0.76, 0.78, 0.80))
    _draw_text(cal_img, 210, 214, "OFF/ON", 3, (0.76, 0.78, 0.80))
    _draw_text(cal_img, 386, 214, "ZERO", 3, (0.88, 0.72, 0.24))
    # Bottom half (y=256..512): brushed stainless steel with crisp etched mm & 10mm graduation ticks
    cal_steel = np.clip(st512[256:512, :, :] * np.array([1.14, 1.16, 1.20], dtype=np.float32), 0.20, 0.92)
    cal_img[0:256, :, :] = cal_steel  # Blender bottom half = top-down y=256..512!
    for mm in range(0, 150):
        px = int(16 + (mm / 150.0) * 480)
        is_cm = (mm % 10 == 0)
        is_half = (mm % 5 == 0)
        tick_h = 56 if is_cm else (38 if is_half else 24)
        _draw_rect(cal_img, px, 260, px + (3 if is_cm else 2), 260 + tick_h, (0.06, 0.06, 0.07))
        _draw_rect(cal_img, px, 512 - tick_h, px + (3 if is_cm else 2), 512, (0.06, 0.06, 0.07))
        if is_cm and mm <= 140 and (mm % 20 == 0):
            _draw_text(cal_img, px - 12, 330, str(mm), 3, (0.08, 0.08, 0.09))
    cal_orm = np.stack([
        np.full((S, S), 0.94, dtype=np.float32),
        np.vstack([np.full((256, S), 0.24, dtype=np.float32), np.full((256, S), 0.22, dtype=np.float32)]),
        np.vstack([np.full((256, S), 0.92, dtype=np.float32), np.full((256, S), 0.08, dtype=np.float32)]),
    ], axis=-1)
    mats["caliper_lcd"] = make_pbr_mat(
        "Mat_Caliper_LCD", np.clip(cal_img, 0.02, 0.95), cal_orm, st512_nrm, normal_strength=0.18, clearcoat=0.40
    )

    # 7J. WEATHERED SAND-CAST ENGINE ALUMINUM (512px from industrial_enamel_metal: authentic grimy DOHC valve cover!)
    eng_grime = _fbm(512, [6, 18, 48], 713)
    eng_base = np.clip(
        (0.55 + 0.45 * en512) * np.array([0.74, 0.72, 0.69], dtype=np.float32) * (0.74 + 0.34 * eng_grime[:, :, None]),
        0.18, 0.84
    )
    eng_orm = np.stack([
        np.clip(0.72 + 0.28 * eng_grime, 0.52, 1.0),
        np.clip(0.32 + 0.24 * (1.0 - eng_grime), 0.22, 0.62),
        np.clip(0.86 - 0.14 * (1.0 - eng_grime), 0.66, 0.92),
    ], axis=-1)
    mats["cast_alum_engine"] = make_pbr_mat(
        "Mat_Cast_Alum_Engine", eng_base, eng_orm, en512_nrm, normal_strength=0.72
    )

    # 7K. SLOTTED ANGLE-IRON SHELVING STEEL (512px from industrial_enamel_metal + punched dark bolt slots!)
    yy = np.linspace(0.0, 1.0, 512, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, 512, dtype=np.float32)[None, :]
    slot_y = (yy * 16.0) % 1.0
    slot_x = np.abs(((xx * 4.0) % 1.0) - 0.5)
    is_slot = ((slot_y > 0.22) & (slot_y < 0.76) & (slot_x < 0.14)).astype(np.float32)
    sl_base = np.clip(
        en512 * np.array([0.74, 0.76, 0.78], dtype=np.float32) * (1.0 - 0.90 * is_slot[:, :, None]),
        0.015, 0.42
    )
    sl_orm = np.stack([
        np.clip(0.92 - 0.80 * is_slot, 0.12, 1.0),
        np.clip(0.42 + 0.24 * (1.0 - enl512) + 0.40 * is_slot, 0.28, 0.94),
        np.clip(0.82 * (1.0 - is_slot), 0.0, 0.86),
    ], axis=-1)
    mats["slotted_steel"] = make_pbr_mat(
        "Mat_Slotted_Steel", sl_base, sl_orm, _sobel_normal(0.5 * enl512 - 0.75 * is_slot, 5.2), normal_strength=0.88
    )

    # 7L. CLEAR MULTI-REFLECTOR AUTOMOTIVE HEADLIGHT GLASS LENS (256px subtle optical glass flutes over dark reflector!)
    S = 256
    yy = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, S, dtype=np.float32)[None, :]
    # Subtle glass micro-fluting + bright parabolic reflector zones behind clear automotive glass
    flute_hl = 0.5 + 0.14 * np.sin(xx * 2.0 * math.pi * 16.0) + 0.06 * np.sin(yy * 2.0 * math.pi * 6.0)
    bowl1 = np.exp(-(((xx - 0.34) / 0.20) ** 2 + ((yy - 0.50) / 0.34) ** 2))
    bowl2 = np.exp(-(((xx - 0.72) / 0.17) ** 2 + ((yy - 0.50) / 0.30) ** 2))
    refl = np.clip(0.14 + 0.34 * bowl1 + 0.28 * bowl2 + 0.06 * flute_hl, 0.08, 0.62)
    hl_base = np.stack([refl * 0.98, refl * 0.97, refl * 0.94], axis=-1)
    hl_orm = np.stack([
        np.clip(0.75 + 0.25 * (bowl1 + bowl2), 0.65, 1.0),
        np.clip(0.07 + 0.08 * (1.0 - refl), 0.04, 0.18),
        np.clip(0.45 + 0.35 * (bowl1 + bowl2), 0.35, 0.85),
    ], axis=-1)
    mats["headlight_multi"] = make_pbr_mat(
        "Mat_Headlight_Multi", hl_base, hl_orm, _sobel_normal(0.5 * flute_hl + 0.3 * (bowl1 + bowl2), 1.8), normal_strength=0.28, clearcoat=1.0, coat_roughness=0.03
    )

    # Grounded contact AO shadow decal material
    mats["contact_ao"] = make_contact_ao_mat()

    # 8. CHARCOAL-SLATE SILICONE MAGNETIC ASSEMBLY MAT (1024px: deep matte charcoal, recessed compartments & metric grid!)
    S = 1024
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    m_grain = _fbm(S, [32, 64, 128], 81)
    gx = np.abs(((x * 20.0) % 1.0) - 0.5)
    gy = np.abs(((y * 12.0) % 1.0) - 0.5)
    grid_line = ((gx > 0.486) | (gy > 0.486)).astype(np.float32) * ((x > 0.18) & (x < 0.82) & (y > 0.08) & (y < 0.92))
    # Recessed fastener compartment wells along left and right edges of magnetic silicone mat
    comp_l = (x > 0.03) & (x < 0.15) & (y > 0.07) & (y < 0.93)
    comp_r = (x > 0.85) & (x < 0.97) & (y > 0.07) & (y < 0.93)
    comp_div = (np.abs(((y * 5.0) % 1.0) - 0.5) > 0.45) & (comp_l | comp_r)
    comp_well = (comp_l | comp_r) & (~comp_div)
    b_x = np.minimum(x, 1.0 - x)
    b_y = np.minimum(y, 1.0 - y)
    border = ((np.abs(b_x - 0.025) < 0.004) | (np.abs(b_y - 0.035) < 0.004)).astype(np.float32)
    mat_v = 0.015 + 0.005 * (m_grain - 0.5) + 0.018 * grid_line + 0.028 * border - 0.006 * comp_well.astype(np.float32)
    mat_base = np.stack([mat_v * 0.94, mat_v * 0.98, mat_v * 1.10], axis=-1)  # deep matte charcoal-slate ESD silicone
    mat_orm = np.stack([
        np.clip(0.95 - 0.25 * comp_well.astype(np.float32), 0.65, 1.0),
        np.clip(0.86 + 0.08 * (1.0 - m_grain) - 0.08 * border, 0.72, 0.96),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    h_mat = 0.5 * m_grain - 0.45 * comp_well.astype(np.float32) + 0.30 * border
    mats["assembly_mat"] = make_pbr_mat(
        "Mat_Magnetic_Assembly_Mat", mat_base, mat_orm, _height_to_normal(h_mat, 2.2), normal_strength=0.45
    )

    # 9. CORRUGATED KRAFT CARDBOARD (256px)
    S = 256
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    flute = 0.5 + 0.5 * np.sin(y * 2.0 * math.pi * 88.0)
    cb_n = _fbm(S, [8, 24, 64], 91)
    cb_v = 0.80 + 0.18 * (cb_n - 0.5) + 0.05 * (flute - 0.5)
    cb_base = np.stack([0.44 * cb_v, 0.30 * cb_v, 0.17 * cb_v], axis=-1)
    cb_orm = np.stack([
        np.full((S, S), 0.92, dtype=np.float32),
        np.clip(0.86 + 0.08 * (1.0 - cb_n), 0.74, 0.96),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["cardboard"] = make_pbr_mat(
        "Mat_Corrugated_Cardboard", cb_base, cb_orm, _height_to_normal(0.6 * flute + 0.4 * cb_n, 1.8), normal_strength=0.45
    )

    # 10. STAINED ENGINEERING SKETCH PAD WITH THERMOLOCK-82 CROSS-SECTION DIAGRAM (1024px!)
    S = 1024
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    p_tex = _fbm(S, [8, 16, 48], 101)
    paper = 0.78 + 0.08 * (p_tex - 0.5)
    bp_base = np.stack([paper * 0.95, paper * 0.89, paper * 0.76], axis=-1)
    # Engineering graph-pad faint grid
    g_pad = ((np.abs(((x * 32.0) % 1.0) - 0.5) > 0.47) | (np.abs(((y * 24.0) % 1.0) - 0.5) > 0.47)).astype(np.float32)
    bp_base[:, :, 0] -= 0.05 * g_pad
    bp_base[:, :, 1] -= 0.03 * g_pad
    # Crisp dark ink technical drawing
    ink_col = (0.14, 0.13, 0.11)
    _draw_rect(bp_base, 42, 42, 982, 48, ink_col)
    _draw_rect(bp_base, 42, 976, 982, 982, ink_col)
    _draw_rect(bp_base, 42, 42, 48, 982, ink_col)
    _draw_rect(bp_base, 976, 42, 982, 982, ink_col)
    _draw_text(bp_base, 64, 72, "THERMOLOCK-82  CROSS-SECTION", 5, (0.12, 0.11, 0.10))
    _draw_text(bp_base, 64, 128, "6061-T6 HOUSING + 82C WAX CORE", 3, (0.28, 0.24, 0.18))
    # Cross-section valve housing outline + cooling fins + wax actuator
    _draw_rect(bp_base, 140, 260, 560, 268, ink_col)
    _draw_rect(bp_base, 140, 620, 560, 628, ink_col)
    _draw_rect(bp_base, 140, 260, 148, 628, ink_col)
    _draw_rect(bp_base, 552, 260, 560, 628, ink_col)
    # Cooling fin ribs
    for fx in range(210, 500, 48):
        _draw_rect(bp_base, fx, 232, fx + 8, 260, ink_col)
        _draw_rect(bp_base, fx, 628, fx + 8, 656, ink_col)
    # Wax core capsule cross-hatched in red pencil
    _draw_rect(bp_base, 270, 355, 430, 530, (0.58, 0.18, 0.12))
    _draw_rect(bp_base, 282, 367, 418, 518, (0.76, 0.70, 0.58))
    _draw_text(bp_base, 290, 428, "WAX 82C", 3, (0.52, 0.12, 0.10))
    # Concentric end-view flange right side
    r_c = np.sqrt((x - 0.77) ** 2 + (y - 0.55) ** 2)
    ring_ink = ((np.abs(r_c - 0.13) < 0.004) | (np.abs(r_c - 0.085) < 0.003) | (np.abs(r_c - 0.04) < 0.0025))
    bp_base[ring_ink] = (0.14, 0.13, 0.11)
    # Specs & handwritten margin notes
    _draw_text(bp_base, 64, 730, "STROKE: 8.0 MM @ 88C", 4, (0.14, 0.13, 0.12))
    _draw_text(bp_base, 64, 790, "TORQUE: 3X M6 @ 12.0 NM", 4, (0.14, 0.13, 0.12))
    _draw_text(bp_base, 64, 850, "LEAK SPEC: 0.0 SCCM", 4, (0.12, 0.34, 0.20))
    # Authentic coffee mug stain ring on bottom-right corner of sketch pad!
    c_r = np.sqrt((x - 0.80) ** 2 + (y - 0.18) ** 2)
    coffee = np.exp(-((c_r - 0.105) / 0.011) ** 2) * (0.55 + 0.45 * p_tex)
    bp_base[:, :, 0] *= (1.0 - 0.32 * coffee)
    bp_base[:, :, 1] *= (1.0 - 0.46 * coffee)
    bp_base[:, :, 2] *= (1.0 - 0.62 * coffee)
    bp_base = np.clip(bp_base, 0.02, 0.95)
    bp_orm = np.stack([
        np.full((S, S), 0.95, dtype=np.float32),
        np.full((S, S), 0.88, dtype=np.float32),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["blueprint_paper"] = make_pbr_mat(
        "Mat_Blueprint_Paper", bp_base, bp_orm, _height_to_normal(p_tex, 0.9), normal_strength=0.28
    )

    # 11. AGED SOLID-BRASS BOURDON PRESSURE GAUGE DIAL FACE (512px: crisp 0-350 PSI outer + red inner scale!)
    S = 512
    yy = np.linspace(-1.0, 1.0, S, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, S, dtype=np.float32)[None, :]
    rr = np.sqrt(xx * xx + yy * yy)
    # Angle clockwise from 12 o'clock: 0 at top (+y), +pi/2 at right (+x), -pi/2 at left (-x)
    ang_cw = np.arctan2(xx, yy)
    g_n = _fbm(S, [6, 18, 48], 111)
    # Aged warm ivory printed enamel dial with deeper exposure-safe value + rim vignette under brass bezel
    rim_vig = np.clip(1.0 - np.maximum(0.0, rr - 0.74) * 1.65, 0.46, 1.0)
    dial_img = np.stack([
        (0.64 + 0.05 * (g_n - 0.5)) * rim_vig,
        (0.60 + 0.05 * (g_n - 0.5)) * rim_vig,
        (0.51 + 0.04 * (g_n - 0.5)) * rim_vig,
    ], axis=-1)
    # Sweep range: -135 deg (0 PSI, bottom-left) clockwise to +135 deg (350 PSI, bottom-right)
    in_arc = np.abs(ang_cw) <= math.radians(136.0)
    outer_arc = in_arc & (np.abs(rr - 0.85) < 0.015)
    inner_arc = in_arc & (np.abs(rr - 0.56) < 0.012)
    dial_img[outer_arc] = (0.04, 0.04, 0.05)
    dial_img[inner_arc] = (0.54, 0.07, 0.06)
    # Major (every 50 PSI -> 8 ticks) and minor (every 10 PSI -> 36 ticks) bold black graduations
    for step_psi in range(0, 355, 10):
        a_t = math.radians(-135.0 + (step_psi / 350.0) * 270.0)
        is_maj = (step_psi % 50 == 0)
        r0 = 0.70 if is_maj else 0.76
        r1 = 0.85
        d_ang = np.abs(ang_cw - a_t)
        w_ang = 0.024 if is_maj else 0.012
        mask_t = (rr >= r0) & (rr <= r1) & (d_ang < w_ang)
        dial_img[mask_t] = (0.03, 0.03, 0.04)
    # Inner red BAR secondary ticks
    for step_bar in range(0, 25, 2):
        a_t = math.radians(-135.0 + (step_bar / 24.0) * 270.0)
        is_maj = (step_bar % 4 == 0)
        r0 = 0.46 if is_maj else 0.50
        r1 = 0.56
        mask_t = (rr >= r0) & (rr <= r1) & (np.abs(ang_cw - a_t) < (0.020 if is_maj else 0.010))
        dial_img[mask_t] = (0.54, 0.07, 0.06)
    # Bold printed PSI numbers around outer scale (scale=3 -> crisp legibility at 1:1 DSLR macro!)
    for step_psi in (0, 50, 100, 150, 200, 250, 300, 350):
        a_t = math.radians(-135.0 + (step_psi / 350.0) * 270.0)
        cx_p = S * 0.5 + math.sin(a_t) * (S * 0.300)
        cy_p = S * 0.5 - math.cos(a_t) * (S * 0.300)
        txt = str(step_psi)
        _draw_text(dial_img, cx_p - len(txt) * 9.0, cy_p - 11, txt, 3, (0.04, 0.04, 0.05))
    _draw_text(dial_img, 180, 174, "PSI", 4, (0.05, 0.05, 0.06), center_w=152)
    _draw_text(dial_img, 180, 314, "BAR", 3, (0.52, 0.07, 0.06), center_w=152)
    _draw_text(dial_img, 150, 358, "82C DYNO", 3, (0.08, 0.08, 0.09), center_w=212)
    # Two small brass/steel face mounting screws below center hub
    for sx_s in (-0.18, +0.18):
        d_sc = np.sqrt((xx - sx_s) ** 2 + (yy + 0.16) ** 2)
        dial_img[d_sc < 0.032] = (0.28, 0.27, 0.25)
        dial_img[(d_sc < 0.028) & (np.abs(yy + 0.16) < 0.005)] = (0.06, 0.06, 0.06)
    dg_orm = np.stack([
        np.clip(0.92 + 0.08 * rim_vig, 0.72, 1.0),
        np.clip(0.38 + 0.14 * (1.0 - g_n), 0.26, 0.56),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["dyno_dial"] = make_pbr_mat(
        "Mat_Dyno_Gauge_Dial", np.clip(dial_img, 0.02, 0.94), dg_orm, _height_to_normal(g_n, 0.35), normal_strength=0.10
    )

    # 12. VINTAGE GREEN ENAMEL LAMP PAINT (256px: rich glossy dark olive-forest enamel with subtle wear)
    S = 256
    en_n = _fbm(S, [6, 16, 48], 121)
    en_base = np.stack([
        0.095 + 0.030 * (en_n - 0.5),
        0.22 + 0.045 * (en_n - 0.5),
        0.12 + 0.030 * (en_n - 0.5),
    ], axis=-1)
    en_orm = np.stack([
        np.ones((S, S), dtype=np.float32),
        np.clip(0.22 + 0.14 * (1.0 - en_n), 0.14, 0.40),
        np.full((S, S), 0.28, dtype=np.float32),
    ], axis=-1)
    mats["lamp_green"] = make_pbr_mat(
        "Mat_Enamel_Green", en_base, en_orm, _height_to_normal(en_n, 1.0), normal_strength=0.22, clearcoat=0.75
    )

    # 13. DEEP METALLIC DARK GRAPHITE-SLATE CLEARCOAT SEDAN PAINT (256px: late-90s dark charcoal clearcoat!)
    S = 256
    cp_n = _fbm(S, [16, 48, 128], 131)
    cp_dust = _fbm(S, [4, 12, 32], 132)
    cp_base = np.stack([
        0.028 + 0.008 * (cp_n - 0.5) + 0.006 * cp_dust,
        0.032 + 0.009 * (cp_n - 0.5) + 0.006 * cp_dust,
        0.038 + 0.010 * (cp_n - 0.5) + 0.007 * cp_dust,
    ], axis=-1)
    cp_orm = np.stack([
        np.ones((S, S), dtype=np.float32),
        np.clip(0.18 + 0.08 * (1.0 - cp_n), 0.13, 0.28),
        np.full((S, S), 0.42, dtype=np.float32),
    ], axis=-1)
    mats["car_paint"] = make_pbr_mat(
        "Mat_Car_Charcoal_Paint", cp_base, cp_orm, _height_to_normal(cp_n, 0.22), normal_strength=0.05, clearcoat=0.92, coat_roughness=0.07
    )

    # 14. Grimy canvas cloth shop rag (256px)
    S = 256
    rg_w = _fbm(S, [32, 64, 128], 141)
    rg_s = _fbm(S, [4, 8, 16], 142)
    rg_v = 0.65 + 0.25 * (rg_s - 0.5) + 0.08 * (rg_w - 0.5)
    mats["rag_cloth"] = make_pbr_mat(
        "Mat_Shop_Rag",
        np.stack([0.28 * rg_v, 0.24 * rg_v, 0.19 * rg_v], axis=-1),
        np.stack([np.ones((S, S), dtype=np.float32), np.clip(0.90 + 0.08 * (1.0 - rg_w), 0.78, 0.98), np.zeros((S, S), dtype=np.float32)], axis=-1),
        _height_to_normal(0.7 * rg_w + 0.3 * rg_s, 2.4),
        normal_strength=0.68,
    )

    # 15. Branded Label & Wall Chart Materials
    _build_branded_label_materials(mats)

    # 16. Physically Calibrated Linear-RGB Shared PBR Materials (ZERO pastel wash!)
    mats["chrome"] = make_simple_mat("Mat_Chrome_Steel", (0.76, 0.78, 0.82), roughness=0.22, metallic=0.94)
    mats["vise_blue"] = mats["cast_iron_vise"]
    mats["brass"] = mats["aged_brass"]
    mats["copper"] = make_simple_mat("Mat_Copper", (0.70, 0.32, 0.14), roughness=0.26, metallic=0.92)
    # Scuffed industrial crimson-red powder-coat (tool chest, toolbox, Akro bin) derived from real enamel plate!
    en256 = en512[::2, ::2, :]
    enl256 = enl512[::2, ::2]
    tr_scuff = _fbm(256, [8, 24, 64], 161)
    tr_base = np.stack([
        np.clip(0.42 * (0.72 + 0.52 * enl256) + 0.06 * (tr_scuff - 0.5), 0.14, 0.54),
        np.clip(0.028 * (0.75 + 0.45 * enl256) + 0.014 * (tr_scuff - 0.5), 0.008, 0.07),
        np.clip(0.022 * (0.75 + 0.45 * enl256) + 0.012 * (tr_scuff - 0.5), 0.006, 0.06),
    ], axis=-1)
    tr_orm = np.stack([
        np.clip(0.84 + 0.16 * enl256, 0.64, 1.0),
        np.clip(0.24 + 0.20 * (1.0 - tr_scuff) + 0.10 * (1.0 - enl256), 0.16, 0.56),
        np.full((256, 256), 0.22, dtype=np.float32),
    ], axis=-1)
    mats["tool_red"] = make_pbr_mat("Mat_ToolChest_Red", tr_base, tr_orm, _sobel_normal(0.55 * enl256 + 0.45 * tr_scuff, 2.2), normal_strength=0.34, clearcoat=0.72)
    ab_n = _fbm(256, [12, 32, 64], 162)
    ab_base = np.stack([
        np.clip(0.016 + 0.005 * (ab_n - 0.5), 0.006, 0.04),
        np.clip(0.040 + 0.010 * (ab_n - 0.5), 0.015, 0.07),
        np.clip(0.082 + 0.016 * (ab_n - 0.5), 0.035, 0.13),
    ], axis=-1)
    ab_orm = np.stack([
        np.full((256, 256), 0.94, dtype=np.float32),
        np.clip(0.52 + 0.16 * (1.0 - ab_n), 0.38, 0.74),
        np.full((256, 256), 0.04, dtype=np.float32),
    ], axis=-1)
    mats["akro_blue"] = make_pbr_mat("Mat_Akro_Blue", ab_base, ab_orm, _sobel_normal(ab_n, 1.4), normal_strength=0.22)
    mats["phone_cream"] = make_simple_mat("Mat_Vintage_Cream", (0.52, 0.44, 0.31), roughness=0.36, metallic=0.0, clearcoat=0.30)
    mats["rubber_black"] = make_simple_mat("Mat_Rubber_Black", (0.020, 0.022, 0.025), roughness=0.78, metallic=0.0)
    mats["tire_rubber"] = make_simple_mat("Mat_Tire_Rubber", (0.016, 0.017, 0.020), roughness=0.82, metallic=0.0)
    mats["foam_charcoal"] = make_simple_mat("Mat_Packing_Foam", (0.032, 0.035, 0.040), roughness=0.92, metallic=0.0)
    mats["wood_door"] = make_simple_mat("Mat_House_Wood_Door", (0.18, 0.10, 0.052), roughness=0.52, metallic=0.0)
    mats["door_white"] = make_simple_mat("Mat_GarageDoor_Panel", (0.34, 0.32, 0.28), roughness=0.66, metallic=0.0)
    mats["car_glass"] = make_simple_mat("Mat_Car_Glass", (0.018, 0.026, 0.038), roughness=0.06, metallic=0.14, clearcoat=1.0, coat_roughness=0.04)
    mats["headlight_glass"] = mats["headlight_multi"]
    mats["amber_lens"] = make_simple_mat("Mat_Amber_Lens", (0.68, 0.24, 0.018), roughness=0.14, metallic=0.12, clearcoat=0.9)
    mats["taillight_red"] = make_simple_mat("Mat_Taillight", (0.38, 0.016, 0.014), roughness=0.14, metallic=0.12, clearcoat=0.9)
    mats["oil_yellow"] = make_simple_mat("Mat_Oil_Yellow", (0.58, 0.36, 0.025), roughness=0.34, metallic=0.0)
    mats["oil_blue"] = make_simple_mat("Mat_Oil_Blue", (0.035, 0.14, 0.42), roughness=0.32, metallic=0.0)
    mats["oil_white"] = make_simple_mat("Mat_Shop_White", (0.58, 0.56, 0.52), roughness=0.46, metallic=0.0)
    mats["ext_cord"] = make_simple_mat("Mat_Yellow_Cord", (0.68, 0.44, 0.022), roughness=0.40, metallic=0.0)
    mats["needle_red"] = make_simple_mat("Mat_Gauge_Needle", (0.06, 0.06, 0.07), roughness=0.34, metallic=0.35)
    mats["coffee_mug"] = make_simple_mat("Mat_Coffee_Mug", (0.56, 0.52, 0.44), roughness=0.20, metallic=0.0, clearcoat=0.8)
    mats["used_oil"] = make_simple_mat("Mat_Used_Oil", (0.012, 0.010, 0.008), roughness=0.08, metallic=0.15, clearcoat=1.0)
    mats["coolant_bottle"] = make_simple_mat("Mat_Coolant_Cap", (0.04, 0.28, 0.11), roughness=0.28, metallic=0.0, clearcoat=0.4)
    mats["car_interior"] = make_simple_mat("Mat_Car_Interior", (0.030, 0.032, 0.036), roughness=0.86, metallic=0.0)
    mats["handle_amber"] = make_simple_mat("Mat_Handle_Amber", (0.64, 0.30, 0.04), roughness=0.20, metallic=0.0, clearcoat=0.85)
    mats["handle_blue"] = make_simple_mat("Mat_Handle_Blue", (0.06, 0.18, 0.44), roughness=0.24, metallic=0.0, clearcoat=0.75)

    # Clear Borosilicate Glass (low diffuse dark-clear tint so only crisp glossy specular reflections appear, ZERO milky veil!)
    mats["acrylic_clear"] = make_simple_mat("Mat_Borosilicate_Glass", (0.06, 0.10, 0.08), roughness=0.03, metallic=0.0, alpha=0.14, clearcoat=1.0, coat_roughness=0.02)
    ac_bsdf = mats["acrylic_clear"].node_tree.nodes["Principled BSDF"]
    if "Transmission Weight" in ac_bsdf.inputs:
        ac_bsdf.inputs["Transmission Weight"].default_value = 0.96
        ac_bsdf.inputs["IOR"].default_value = 1.47

    # Translucent Dark-Emerald Ethylene Glycol Coolant Fluid (deep rich jewel green, ZERO neon/white washout!)
    mats["dyno_fluid"] = make_simple_mat("Mat_Dyno_Fluid", (0.018, 0.24, 0.032), roughness=0.08, metallic=0.0, alpha=0.88, clearcoat=0.85, coat_roughness=0.03)
    df_bsdf = mats["dyno_fluid"].node_tree.nodes["Principled BSDF"]
    if "Transmission Weight" in df_bsdf.inputs:
        df_bsdf.inputs["Transmission Weight"].default_value = 0.45
        df_bsdf.inputs["IOR"].default_value = 1.38

    mats["dyno_meniscus"] = make_simple_mat("Mat_Dyno_Meniscus", (0.06, 0.42, 0.08), roughness=0.04, metallic=0.04, alpha=0.92, clearcoat=1.0, coat_roughness=0.02)

    mats["bulb_glow"] = make_simple_mat(
        "Mat_Edison_Bulb", (1.0, 0.84, 0.52), roughness=0.12, metallic=0.0, emission=(1.0, 0.72, 0.32), emission_strength=16.0
    )
    mats["tube_glow"] = make_simple_mat(
        "Mat_Shop_Tube", (0.94, 0.97, 1.0), roughness=0.18, metallic=0.0, emission=(0.86, 0.93, 1.0), emission_strength=7.5
    )
    mats["moon_glass"] = make_simple_mat(
        "Mat_Moonlight_Glass", (0.36, 0.56, 0.84), roughness=0.22, metallic=0.0, emission=(0.28, 0.48, 0.82), emission_strength=3.2
    )
    mats["lamp_inner_white"] = make_simple_mat("Mat_Lamp_Reflector", (0.86, 0.80, 0.68), roughness=0.28, metallic=0.12)

    return mats


# ---------------------------------------------------------------------------
# BMesh Modeling Helpers (World-Space Box UV, Cylindrical Label UV, Beveled Primitives)
# ---------------------------------------------------------------------------
def uv_box_project(bm, scale=1.0):
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            v = loop.vert.co
            if ax >= ay and ax >= az:
                loop[uv_layer].uv = (v.y * scale, v.z * scale)
            elif ay >= ax and ay >= az:
                loop[uv_layer].uv = (v.x * scale, v.z * scale)
            else:
                loop[uv_layer].uv = (v.x * scale, v.y * scale)


def uv_planar_top(bm, min_x, max_x, min_y, max_y):
    uv_layer = bm.loops.layers.uv.verify()
    dx = max(max_x - min_x, 1e-6)
    dy = max(max_y - min_y, 1e-6)
    for f in bm.faces:
        for loop in f.loops:
            v = loop.vert.co
            loop[uv_layer].uv = ((v.x - min_x) / dx, (v.y - min_y) / dy)


def bm_box(bm, center_gltf, size_gltf, rot_euler_gltf=(0, 0, 0), mat_idx=0):
    cx, cy, cz = center_gltf
    sx, sy, sz = size_gltf
    loc_b = g2b(cx, cy, cz)
    rx, ry, rz = rot_euler_gltf
    m_rot = Euler((rx, -rz, ry), "XYZ").to_matrix().to_4x4()
    m = Matrix.Translation(loc_b) @ m_rot @ Matrix.Diagonal((sx, sz, sy, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    vset = set(ret["verts"])
    faces = []
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx
            faces.append(f)
    return faces


def bm_beveled_box(bm, center_gltf, size_gltf, rot_euler_gltf=(0, 0, 0), bevel_w=0.02, segs=2, mat_idx=0):
    cx, cy, cz = center_gltf
    sx, sy, sz = size_gltf
    loc_b = g2b(cx, cy, cz)
    rx, ry, rz = rot_euler_gltf
    m_rot = Euler((rx, -rz, ry), "XYZ").to_matrix().to_4x4()
    m = Matrix.Translation(loc_b) @ m_rot @ Matrix.Diagonal((sx, sz, sy, 1.0))
    prev_faces = set(bm.faces)
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    vset = set(ret["verts"])
    edges = [e for e in bm.edges if e.verts[0] in vset and e.verts[1] in vset]
    if bevel_w > 0:
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_w, segments=segs, affect="EDGES", clamp_overlap=True)
    new_faces = [f for f in bm.faces if f not in prev_faces]
    for f in new_faces:
        f.material_index = mat_idx
    return new_faces


def bm_cyl(bm, center_gltf, r1, r2, height, axis="Y", segs=24, rot_euler_gltf=(0, 0, 0), mat_idx=0, cap=True):
    loc_b = g2b(*center_gltf)
    rx, ry, rz = rot_euler_gltf
    m_rot = Euler((rx, -rz, ry), "XYZ").to_matrix().to_4x4()
    if axis == "Y":
        m_ax = Matrix.Identity(4)
    elif axis == "X":
        m_ax = Matrix.Rotation(math.pi / 2, 4, "Y")
    else:
        m_ax = Matrix.Rotation(math.pi / 2, 4, "X")
    m = Matrix.Translation(loc_b) @ m_rot @ m_ax
    ret = bmesh.ops.create_cone(
        bm, cap_ends=cap, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=height, matrix=m
    )
    vset = set(ret["verts"])
    faces = []
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx
            faces.append(f)
    return faces


def bm_labeled_can(bm, center_gltf, radius, height, mat_idx, cap_mat_idx, segs=20, yaw_deg=0.0):
    """Create a realistic aerosol spray can with wrapped cylindrical label UVs + stepped metal shoulder + nozzle."""
    cx, cy, cz = center_gltf
    # Main cylindrical body with exact 0..1 cylindrical UV so label text wraps cleanly around front (+Z facing viewer)
    loc_b = g2b(cx, cy, cz)
    rot_m = Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
    m = Matrix.Translation(loc_b) @ rot_m
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius, radius2=radius, depth=height, matrix=m)
    vset = set(ret["verts"])
    uv_l = bm.loops.layers.uv.verify()
    inv_m = m.inverted()
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx
            for lp in f.loops:
                lv = inv_m @ lp.vert.co
                ang = math.atan2(lv.x, -lv.y)  # 0 at -Y (which is glTF +Z facing room!)
                u = (ang / (2.0 * math.pi) + 0.5) % 1.0
                v = np.clip((lv.z / height) + 0.5, 0.0, 1.0)
                lp[uv_l].uv = (u, v)
    # Crimped dome shoulder + spray cap
    bm_cyl(bm, (cx, cy + height * 0.5 + 0.008, cz), radius * 0.96, radius * 0.65, 0.016, axis="Y", segs=segs, mat_idx=cap_mat_idx)
    bm_cyl(bm, (cx, cy + height * 0.5 + 0.028, cz), radius * 0.58, radius * 0.52, 0.026, axis="Y", segs=16, mat_idx=cap_mat_idx)


def bm_labeled_jug(bm, center_gltf, size_gltf, mat_idx, cap_mat_idx, yaw_deg=0.0):
    """Create a sculpted 5-quart motor oil or coolant jug with true open ergonomic handle, contoured shoulder & front label UV!"""
    cx, cy, cz = center_gltf
    sx, sy, sz = size_gltf
    rad = math.radians(yaw_deg)
    c_y, s_y = math.cos(rad), math.sin(rad)

    def _pt(lx, ly, lz):
        return (cx + lx * c_y - lz * s_y, cy + ly, cz + lx * s_y + lz * c_y)

    # Lower contoured main reservoir body (72% of height) with crisp front/back label UV
    body_h = sy * 0.72
    body_y = -sy * 0.14
    faces = bm_beveled_box(bm, _pt(0.0, body_y, 0.0), (sx, body_h, sz), rot_euler_gltf=(0, rad, 0), bevel_w=0.018, segs=2, mat_idx=mat_idx)
    uv_l = bm.loops.layers.uv.verify()
    loc_b = g2b(*_pt(0.0, body_y, 0.0))
    inv_m = (Matrix.Translation(loc_b) @ Matrix.Rotation(rad, 4, "Z")).inverted()
    for f in faces:
        for lp in f.loops:
            lv = inv_m @ lp.vert.co
            u = np.clip(lv.x / max(sx, 1e-4) + 0.5, 0.0, 1.0)
            v = np.clip(lv.z / max(body_h, 1e-4) + 0.5, 0.0, 1.0)
            lp[uv_l].uv = (u, v)

    # Tapered right-side upper shoulder leading to offset spout (leaves open void on left for ergonomic handle!)
    bm_beveled_box(bm, _pt(sx * 0.18, sy * 0.30, 0.0), (sx * 0.58, sy * 0.24, sz * 0.88), rot_euler_gltf=(0, rad, 0), bevel_w=0.014, segs=2, mat_idx=mat_idx)
    # True hollow pass-through ergonomic side grip handle (angled outer strut + top bridge!)
    h_pts = [
        _pt(-sx * 0.34, sy * 0.14, 0.0),
        _pt(-sx * 0.42, sy * 0.26, 0.0),
        _pt(-sx * 0.38, sy * 0.40, 0.0),
        _pt(-sx * 0.12, sy * 0.41, 0.0),
        _pt(+sx * 0.04, sy * 0.36, 0.0),
    ]
    bm_tube_gltf(bm, h_pts, min(sx, sz) * 0.13, segs=10, mat_idx=mat_idx)
    # Offset threaded pour neck + ribbed cap
    bm_cyl(bm, _pt(sx * 0.28, sy * 0.44, 0.0), 0.021, 0.017, 0.036, axis="Y", segs=14, mat_idx=mat_idx)
    bm_cyl(bm, _pt(sx * 0.28, sy * 0.468, 0.0), 0.020, 0.020, 0.020, axis="Y", segs=14, mat_idx=cap_mat_idx)


def _catmull_rom_chain(pts_gltf, subdiv=6):
    """Smooth Catmull-Rom spline interpolation through control points for realistic braided hoses & wires."""
    pts = [Vector(p) for p in pts_gltf]
    if len(pts) < 3:
        return pts_gltf
    out = []
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        steps = subdiv if i < n - 2 else subdiv + 1
        for k in range(steps):
            t = k / float(subdiv)
            t2 = t * t
            t3 = t2 * t
            pos = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append((pos.x, pos.y, pos.z))
    return out


def bm_braided_hose_gltf(bm, ctrl_pts_gltf, radius, segs=18, mat_idx=0, subdiv=6, u_reps=2.0, v_per_m=18.0):
    """Sweep a smooth Catmull-Rom flexible hose with seamless arc-length cylindrical UVs for woven braided steel!"""
    pts_gltf = _catmull_rom_chain(ctrl_pts_gltf, subdiv=subdiv)
    pts = [g2b(*p) for p in pts_gltf]
    n = len(pts)
    uv_l = bm.loops.layers.uv.verify()
    rings = []
    arc_s = [0.0]
    for i in range(1, n):
        arc_s.append(arc_s[-1] + (pts[i] - pts[i - 1]).length)
    prev_n = Vector((0, 0, 1))
    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        if abs(t.dot(prev_n)) > 0.94:
            prev_n = Vector((1, 0, 0)) if abs(t.x) < 0.8 else Vector((0, 1, 0))
        b = t.cross(prev_n).normalized()
        nrm = b.cross(t).normalized()
        prev_n = nrm
        ring = []
        for s in range(segs):
            th = (2.0 * math.pi * s) / segs
            ring.append(bm.verts.new(p + nrm * (radius * math.cos(th)) + b * (radius * math.sin(th))))
        rings.append(ring)
    faces = []
    for i in range(n - 1):
        r0, r1 = rings[i], rings[i + 1]
        v0 = arc_s[i] * v_per_m
        v1 = arc_s[i + 1] * v_per_m
        for s in range(segs):
            s2 = (s + 1) % segs
            u0 = (s / float(segs)) * u_reps
            u1 = ((s + 1) / float(segs)) * u_reps
            try:
                f = bm.faces.new((r0[s], r0[s2], r1[s2], r1[s]))
                f.material_index = mat_idx
                f.loops[0][uv_l].uv = (u0, v0)
                f.loops[1][uv_l].uv = (u1, v0)
                f.loops[2][uv_l].uv = (u1, v1)
                f.loops[3][uv_l].uv = (u0, v1)
                faces.append(f)
            except ValueError:
                pass
    try:
        bm.faces.new(list(reversed(rings[0]))).material_index = mat_idx
        bm.faces.new(rings[-1]).material_index = mat_idx
    except ValueError:
        pass
    return faces


def bm_worm_clamp_gltf(bm, center_gltf, radius, axis="X", band_mat_idx=0, screw_mat_idx=1):
    """Build a realistic stainless steel worm-gear hose clamp (band + housing saddle + hex slotted drive screw!)."""
    cx, cy, cz = center_gltf
    bm_cyl(bm, (cx, cy, cz), radius + 0.0022, radius + 0.0022, 0.012, axis=axis, segs=22, mat_idx=band_mat_idx)
    # Worm-gear screw housing sitting tangentially on top/front of clamp band
    if axis == "X":
        bm_beveled_box(bm, (cx, cy + radius + 0.004, cz + 0.003), (0.011, 0.008, 0.015), bevel_w=0.0015, segs=1, mat_idx=band_mat_idx)
        bm_cyl(bm, (cx, cy + radius + 0.004, cz + 0.012), 0.0038, 0.0038, 0.009, axis="Z", segs=6, mat_idx=screw_mat_idx)
    elif axis == "Y":
        bm_beveled_box(bm, (cx + radius + 0.004, cy, cz + 0.003), (0.008, 0.011, 0.015), bevel_w=0.0015, segs=1, mat_idx=band_mat_idx)
        bm_cyl(bm, (cx + radius + 0.004, cy, cz + 0.012), 0.0038, 0.0038, 0.009, axis="Z", segs=6, mat_idx=screw_mat_idx)
    else:
        bm_beveled_box(bm, (cx, cy + radius + 0.004, cz), (0.015, 0.008, 0.011), bevel_w=0.0015, segs=1, mat_idx=band_mat_idx)
        bm_cyl(bm, (cx + 0.010, cy + radius + 0.004, cz), 0.0038, 0.0038, 0.009, axis="X", segs=6, mat_idx=screw_mat_idx)


def bm_tube_gltf(bm, pts_gltf, radius, segs=12, mat_idx=0):
    pts = [g2b(*p) for p in pts_gltf]
    n = len(pts)
    rings = []
    prev_n = Vector((0, 0, 1))
    for i, p in enumerate(pts):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        if abs(t.dot(prev_n)) > 0.94:
            prev_n = Vector((1, 0, 0)) if abs(t.x) < 0.8 else Vector((0, 1, 0))
        b = t.cross(prev_n).normalized()
        nrm = b.cross(t).normalized()
        prev_n = nrm
        ring = []
        for s in range(segs):
            th = (2.0 * math.pi * s) / segs
            ring.append(bm.verts.new(p + nrm * (radius * math.cos(th)) + b * (radius * math.sin(th))))
        rings.append(ring)
    for i in range(n - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            s2 = (s + 1) % segs
            try:
                f = bm.faces.new((r0[s], r0[s2], r1[s2], r1[s]))
                f.material_index = mat_idx
            except ValueError:
                pass
    try:
        bm.faces.new(list(reversed(rings[0]))).material_index = mat_idx
        bm.faces.new(rings[-1]).material_index = mat_idx
    except ValueError:
        pass


def finish_obj(name, bm, mat_list, loc_gltf=(0, 0, 0), uv_scale=1.0, smooth_angle=35.0, custom_uv=False):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if not custom_uv:
        uv_box_project(bm, scale=uv_scale)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()

    for m in mat_list:
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    obj.location = g2b(*loc_gltf)

    if smooth_angle is not None:
        mod = obj.modifiers.new("EdgeSplit", "EDGE_SPLIT")
        mod.split_angle = math.radians(smooth_angle)
        mod.use_edge_angle = True
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.select_set(False)
    return obj


# ---------------------------------------------------------------------------
# 1. Architectural Shell: Concrete Floor, CMU & Drywall Walls, Window, Door, Rafters
# ---------------------------------------------------------------------------
def build_architecture(mats):
    objs = []

    # Concrete Slab Floor (exact top at y = 0.0!) with real 2.0m photographic tiling & saw-cut expansion joint seams!
    bm = bmesh.new()
    # 4 poured concrete slab quadrants separated by recessed 12mm expansion control joints (x=0.0, z=-0.35)
    bm_beveled_box(bm, (-1.756, -0.04, -1.831), (3.488, 0.08, 2.938), bevel_w=0.004, segs=1, mat_idx=0)
    bm_beveled_box(bm, (+1.756, -0.04, -1.831), (3.488, 0.08, 2.938), bevel_w=0.004, segs=1, mat_idx=0)
    bm_beveled_box(bm, (-1.756, -0.04, +1.481), (3.488, 0.08, 3.638), bevel_w=0.004, segs=1, mat_idx=0)
    bm_beveled_box(bm, (+1.756, -0.04, +1.481), (3.488, 0.08, 3.638), bevel_w=0.004, segs=1, mat_idx=0)
    # Dark recessed expansion joint caulk/shadow channels underneath the bevels
    bm_box(bm, (0.0, -0.008, 0.0), (0.028, 0.012, 6.60), mat_idx=1)
    bm_box(bm, (0.0, -0.008, -0.35), (7.00, 0.012, 0.028), mat_idx=1)
    uv_box_project(bm, scale=0.50)  # 1 tile = 2.0m x 2.0m crisp photographic epoxy concrete scale!
    objs.append(finish_obj("garage_floor", bm, [mats["concrete_slab"], mats["dark_iron"]], smooth_angle=35.0, custom_uv=True))

    # Back & Left Full-Height CMU Cinderblock Walls + Right Lower Curb (authentic gritty garage masonry!)
    # 1 tile = 1.62m (8 courses x 20.3cm architectural CMU masonry scale -> uv_scale = 0.617!)
    bm = bmesh.new()
    bm_box(bm, (0.0, 1.50, -3.22), (6.95, 3.04, 0.14), mat_idx=0)
    # Full-height Left CMU Wall framing the West garage window cleanly (z=-0.36..+1.26, y=1.26..2.04)
    bm_box(bm, (-3.47, 0.63, 0.0), (0.14, 1.26, 6.50), mat_idx=0)
    bm_box(bm, (-3.47, 2.13, -1.78), (0.14, 1.80, 2.86), mat_idx=0)
    bm_box(bm, (-3.47, 2.13, +2.23), (0.14, 1.80, 1.94), mat_idx=0)
    bm_box(bm, (-3.47, 2.53, +0.45), (0.14, 0.98, 1.62), mat_idx=0)
    # Right lower CMU curb + front garage door piers
    bm_box(bm, (+3.47, 0.60, -1.55), (0.14, 1.20, 3.30), mat_idx=0)
    bm_box(bm, (+3.47, 0.60, +2.35), (0.14, 1.20, 1.75), mat_idx=0)
    bm_box(bm, (-3.00, 1.50, +3.22), (0.90, 3.04, 0.14), mat_idx=0)
    bm_box(bm, (+3.00, 1.50, +3.22), (0.90, 3.04, 0.14), mat_idx=0)
    bm_box(bm, (0.0, 2.66, +3.22), (5.20, 0.76, 0.14), mat_idx=0)
    objs.append(finish_obj("garage_cmu_walls", bm, [mats["cmu_wall"]], uv_scale=0.617, smooth_angle=30.0))

    # Upper Aged Drywall on Right Wall around House Door
    bm = bmesh.new()
    bm_box(bm, (+3.47, 2.10, -1.44), (0.14, 1.84, 3.52), mat_idx=0)
    bm_box(bm, (+3.47, 2.10, +2.24), (0.14, 1.84, 1.92), mat_idx=0)
    bm_box(bm, (+3.47, 2.58, +0.80), (0.14, 0.88, 1.00), mat_idx=0)
    bm_box(bm, (+3.39, 1.21, -1.45), (0.04, 0.04, 3.50), mat_idx=1)
    bm_box(bm, (+3.39, 1.21, +2.25), (0.04, 0.04, 1.90), mat_idx=1)
    objs.append(finish_obj("garage_drywall", bm, [mats["drywall"], mats["timber"]], uv_scale=0.5, smooth_angle=30.0))

    # Left Garage Window (x = -3.35, y = 1.65, z = 0.45) - recessed wood frame + moonlight glass
    bm = bmesh.new()
    bm_box(bm, (-3.38, 1.26, 0.45), (0.18, 0.055, 1.68), mat_idx=0)
    bm_box(bm, (-3.40, 2.04, 0.45), (0.14, 0.055, 1.68), mat_idx=0)
    bm_box(bm, (-3.40, 1.65, -0.36), (0.14, 0.80, 0.06), mat_idx=0)
    bm_box(bm, (-3.40, 1.65, +1.26), (0.14, 0.80, 0.06), mat_idx=0)
    bm_box(bm, (-3.41, 1.65, 0.45), (0.06, 0.76, 0.05), mat_idx=0)
    bm_box(bm, (-3.41, 1.65, 0.45), (0.04, 0.035, 1.60), mat_idx=0)
    bm_box(bm, (-3.44, 1.65, 0.45), (0.02, 0.74, 1.58), mat_idx=1)
    objs.append(finish_obj("garage_window", bm, [mats["timber"], mats["moon_glass"]], uv_scale=1.5, smooth_angle=30.0))

    # Exposed Timber Ceiling Rafters, Joists & Roof Sheathing
    bm = bmesh.new()
    bm_box(bm, (0.0, 3.04, 0.0), (7.0, 0.06, 6.6), mat_idx=0)
    for jz in np.linspace(-3.0, 3.0, 10):
        bm_box(bm, (0.0, 2.86, float(jz)), (6.8, 0.16, 0.055), mat_idx=0)
    for gx in (-2.2, 0.0, 2.2):
        bm_box(bm, (gx, 2.95, 0.0), (0.09, 0.12, 6.4), mat_idx=0)
    objs.append(finish_obj("garage_rafters", bm, [mats["timber"]], uv_scale=0.8, smooth_angle=30.0))

    # Hanging Twin-Tube Industrial Fluorescent Shop Light Fixture (x=0.0, y=2.55, z=-1.35)
    bm = bmesh.new()
    bm_box(bm, (0.0, 2.60, -1.35), (1.32, 0.04, 0.24), mat_idx=0)
    bm_box(bm, (0.0, 2.55, -1.49), (1.32, 0.10, 0.015), rot_euler_gltf=(0.45, 0, 0), mat_idx=0)
    bm_box(bm, (0.0, 2.55, -1.21), (1.32, 0.10, 0.015), rot_euler_gltf=(-0.45, 0, 0), mat_idx=0)
    for cx in (-0.54, +0.54):
        bm_cyl(bm, (cx, 2.74, -1.35), 0.005, 0.005, 0.28, axis="Y", segs=8, mat_idx=0)
    for tz in (-1.40, -1.30):
        bm_cyl(bm, (0.0, 2.54, tz), 0.016, 0.016, 1.24, axis="X", segs=16, mat_idx=1)
    objs.append(finish_obj("garage_shop_light", bm, [mats["galv_steel"], mats["tube_glow"]], uv_scale=2.0, smooth_angle=35.0))

    # Galvanized EMT Electrical Conduit + Junction Boxes + Duplex Outlets on Back & Left CMU Walls
    bm = bmesh.new()
    bm_cyl(bm, (-0.94, 2.16, -3.12), 0.012, 0.012, 1.72, axis="Y", segs=12, mat_idx=0)
    for sy in (1.55, 2.15, 2.75):
        bm_box(bm, (-0.94, sy, -3.12), (0.045, 0.022, 0.028), mat_idx=0)
    bm_box(bm, (-0.94, 1.26, -3.11), (0.085, 0.125, 0.055), mat_idx=0)
    bm_cyl(bm, (0.25, 2.78, -3.12), 0.011, 0.011, 2.40, axis="X", segs=12, mat_idx=0)
    # Left wall EMT conduit + metal duplex outlet between shelving & red tool chest (matches DSLR car-bay wall!)
    bm_cyl(bm, (-3.37, 2.12, -1.74), 0.011, 0.011, 1.66, axis="Y", segs=12, mat_idx=0)
    for sy in (1.62, 2.25, 2.75):
        bm_box(bm, (-3.37, sy, -1.74), (0.028, 0.022, 0.044), mat_idx=0)
    bm_beveled_box(bm, (-3.36, 1.28, -1.74), (0.052, 0.120, 0.084), bevel_w=0.005, segs=1, mat_idx=0)
    bm_box(bm, (-3.332, 1.28, -1.74), (0.008, 0.085, 0.052), mat_idx=1)
    cord_pts = [
        (-0.94, 1.24, -3.08),
        (-0.92, 1.12, -3.02),
        (-0.84, 0.96, -2.90),
        (-0.74, 0.91, -2.78),
        (-0.65, 0.91, -2.69),
    ]
    bm_tube_gltf(bm, cord_pts, 0.0045, segs=8, mat_idx=1)
    objs.append(finish_obj("garage_conduit", bm, [mats["galv_steel"], mats["rubber_black"]], uv_scale=2.0, smooth_angle=35.0))

    # Sectional Roll-Up Garage Door (z = +3.15, width 5.10m, height 2.28m)
    bm = bmesh.new()
    for i in range(4):
        sy = 0.285 + i * 0.57
        bm_box(bm, (0.0, sy, 3.16), (5.08, 0.555, 0.048), mat_idx=0)
        bm_box(bm, (0.0, sy, 3.11), (5.04, 0.045, 0.045), mat_idx=1)
        if i < 3:
            for px in (-1.85, -0.62, +0.62, +1.85):
                bm_box(bm, (px, sy, 3.135), (1.02, 0.36, 0.018), mat_idx=0)
        else:
            for px in (-1.85, -0.62, +0.62, +1.85):
                bm_box(bm, (px, sy, 3.135), (1.02, 0.34, 0.024), mat_idx=2)
                bm_box(bm, (px, sy, 3.128), (1.06, 0.38, 0.014), mat_idx=1)
    for tx in (-2.57, +2.57):
        bm_box(bm, (tx, 1.20, 3.06), (0.055, 2.40, 0.065), mat_idx=1)
        bm_box(bm, (tx, 2.42, 1.45), (0.055, 0.065, 3.20), mat_idx=1)
        for hz in (0.1, 1.5, 2.7):
            bm_box(bm, (tx, 2.66, hz), (0.03, 0.44, 0.03), mat_idx=1)
    bm_cyl(bm, (0.0, 2.40, 3.08), 0.014, 0.014, 5.20, axis="X", segs=12, mat_idx=1)
    for sx in (-0.45, +0.45):
        bm_cyl(bm, (sx, 2.40, 3.08), 0.034, 0.034, 0.52, axis="X", segs=16, mat_idx=3)
    bm_box(bm, (0.0, 2.52, 1.35), (0.06, 0.04, 3.55), mat_idx=1)
    bm_box(bm, (0.0, 2.54, -0.45), (0.32, 0.20, 0.42), mat_idx=3)
    objs.append(finish_obj("garage_door", bm, [mats["door_white"], mats["galv_steel"], mats["moon_glass"], mats["dark_iron"]], uv_scale=0.8, smooth_angle=30.0))

    # Interactive Side House Exit Door (prop_house_door at x = +3.35, y = 0.0, z = +0.80)
    bm = bmesh.new()
    bm_box(bm, (-0.18, 0.07, 0.0), (0.42, 0.14, 1.12), mat_idx=3)
    bm_box(bm, (0.0, 1.07, -0.49), (0.14, 2.14, 0.07), mat_idx=0)
    bm_box(bm, (0.0, 1.07, +0.49), (0.14, 2.14, 0.07), mat_idx=0)
    bm_box(bm, (0.0, 2.14, 0.0), (0.14, 0.08, 1.06), mat_idx=0)
    bm_box(bm, (0.03, 1.12, 0.0), (0.055, 1.98, 0.90), mat_idx=0)
    for py in (0.45, 1.08, 1.72):
        for pz in (-0.21, +0.21):
            bm_box(bm, (0.0, py, pz), (0.018, 0.44, 0.30), mat_idx=1)
    bm_cyl(bm, (-0.01, 1.04, -0.34), 0.034, 0.034, 0.016, axis="X", segs=18, mat_idx=2)
    bm_cyl(bm, (-0.05, 1.04, -0.34), 0.012, 0.012, 0.07, axis="X", segs=12, mat_idx=2)
    bm_cyl(bm, (-0.075, 1.04, -0.28), 0.010, 0.010, 0.12, axis="Z", segs=12, mat_idx=2)
    bm_cyl(bm, (-0.01, 1.18, -0.34), 0.026, 0.026, 0.024, axis="X", segs=16, mat_idx=2)
    objs.append(finish_obj("prop_house_door", bm, [mats["wood_door"], mats["timber"], mats["brass"], mats["concrete_slab"]], loc_gltf=(3.35, 0.0, 0.80), uv_scale=1.2, smooth_angle=35.0))

    # Wall-Mounted Shop Charts: Torque Conversion Chart & Framed ThermoLock-82 Schematic (custom UVs!)
    ch_bm = bmesh.new()
    uv_l = ch_bm.loops.layers.uv.verify()

    def _add_wall_poster(cx, cy, cz, w, h, u0, u1, frame_mat=1):
        # Dark wooden/metal frame behind poster
        bm_box(ch_bm, (cx, cy, cz - 0.008), (w + 0.04, h + 0.04, 0.012), mat_idx=frame_mat)
        faces = bm_box(ch_bm, (cx, cy, cz), (w, h, 0.004), mat_idx=0)
        for f in faces:
            for lp in f.loops:
                v = lp.vert.co  # Blender x=gx, z=gy
                uu = u0 + (u1 - u0) * np.clip((v.x - (cx - w * 0.5)) / w, 0.0, 1.0)
                vv = np.clip((v.z - (cy - h * 0.5)) / h, 0.0, 1.0)
                lp[uv_l].uv = (uu, vv)

    # Left of pegboard on back CMU wall: Torque Conversion Chart (-1.42, 1.64, -3.12)
    _add_wall_poster(-1.42, 1.64, -3.12, 0.44, 0.56, 0.0, 0.5, frame_mat=1)
    # Above/left of phone on back CMU wall: Framed ThermoLock-82 Flow Schematic (+1.48, 2.24, -3.12)
    _add_wall_poster(1.48, 2.24, -3.12, 0.56, 0.42, 0.5, 1.0, frame_mat=1)
    objs.append(finish_obj("wall_charts", ch_bm, [mats["wall_charts"], mats["dark_iron"]], smooth_angle=30.0, custom_uv=True))

    return objs


# ---------------------------------------------------------------------------
# 2. Hero Workbench Zone: Oak Bench, Mat, Lamp, Vise, Dyno, Ship Box, Tools, Pegboard, Phone
# ---------------------------------------------------------------------------
def build_workbench_zone(mats):
    objs = []

    # Scarred Oiled Oak Butcher-Block Workbench (center x=0.0, z=-2.55, exact top surface y=0.900!)
    # Real photographic oak_workbench_wood.jpg tiled at 1 tile = 0.85m (~4.25cm strips running lengthwise along X!)
    bm = bmesh.new()
    oak_faces = bm_beveled_box(bm, (0.0, 0.8725, -2.55), (2.40, 0.055, 0.85), bevel_w=0.006, segs=3, mat_idx=0)
    # Brushed CNC stainless steel front angle-iron reinforcement trim with countersunk hex bolts
    bm_beveled_box(bm, (0.0, 0.8725, -2.121), (2.408, 0.058, 0.014), bevel_w=0.002, segs=2, mat_idx=5)
    for bx in np.linspace(-1.05, 1.05, 8):
        bm_cyl(bm, (float(bx), 0.8725, -2.112), 0.0065, 0.0065, 0.007, axis="Z", segs=6, mat_idx=1)
    for lx in (-1.12, +1.12):
        for lz in (-2.91, -2.19):
            bm_beveled_box(bm, (lx, 0.422, lz), (0.068, 0.844, 0.068), bevel_w=0.004, segs=2, mat_idx=2)
            bm_beveled_box(bm, (lx, 0.012, lz), (0.112, 0.024, 0.112), bevel_w=0.004, segs=2, mat_idx=2)
            # Corner gusset anchor bolts on leveling footplates
            for fx_o, fz_o in ((-0.038, -0.038), (0.038, -0.038), (-0.038, 0.038), (0.038, 0.038)):
                bm_cyl(bm, (lx + fx_o, 0.026, lz + fz_o), 0.006, 0.006, 0.008, axis="Y", segs=6, mat_idx=1)
        bm_beveled_box(bm, (lx, 0.24, -2.55), (0.045, 0.045, 0.72), bevel_w=0.003, segs=1, mat_idx=2)
        bm_beveled_box(bm, (lx, 0.80, -2.55), (0.045, 0.055, 0.72), bevel_w=0.003, segs=1, mat_idx=2)
        # Welded steel corner gusset brackets bracing upper frame
        bm_beveled_box(bm, (lx, 0.74, -2.26), (0.040, 0.095, 0.095), bevel_w=0.003, segs=1, mat_idx=2)
    bm_beveled_box(bm, (0.0, 0.80, -2.19), (2.24, 0.065, 0.045), bevel_w=0.003, segs=1, mat_idx=2)
    bm_beveled_box(bm, (0.0, 0.80, -2.91), (2.24, 0.065, 0.045), bevel_w=0.003, segs=1, mat_idx=2)
    bm_beveled_box(bm, (0.0, 0.25, -2.55), (2.20, 0.032, 0.72), bevel_w=0.004, segs=2, mat_idx=3)
    # Under-bench glossy crimson steel toolbox + oak crate
    bm_beveled_box(bm, (-0.55, 0.37, -2.48), (0.48, 0.21, 0.24), bevel_w=0.008, segs=2, mat_idx=4)
    bm_cyl(bm, (-0.55, 0.49, -2.48), 0.008, 0.008, 0.18, axis="X", segs=10, mat_idx=5)
    bm_box(bm, (-0.55, 0.37, -2.356), (0.05, 0.038, 0.012), mat_idx=5)  # chrome clasp
    bm_beveled_box(bm, (+0.48, 0.39, -2.52), (0.44, 0.25, 0.34), bevel_w=0.005, segs=1, mat_idx=3)
    # Exact physical UV scale: 1.1765 tiles/m on oak slab (1 tile = 0.85m -> ~4.25cm butcher-block strips!)
    uv_box_project(bm, scale=1.18)
    uv_l = bm.loops.layers.uv.verify()
    oak_set = set(oak_faces)
    for f in bm.faces:
        if f in oak_set:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                v = lp.vert.co
                if az >= ax and az >= ay:
                    # Top/bottom: offset U slightly so real coffee ring & oil grain land cleanly beside assembly mat!
                    lp[uv_l].uv = ((v.x + 1.20) / 0.85 + 0.12, (v.y - 2.125) / 0.85)
                elif ay >= ax and ay >= az:
                    lp[uv_l].uv = ((v.x + 1.20) / 0.85 + 0.12, v.z / 0.85)
                else:
                    lp[uv_l].uv = ((v.y - 2.125) / 0.85, v.z / 0.85)
    objs.append(finish_obj("workbench", bm, [mats["oak_bench"], mats["galv_steel"], mats["dark_iron"], mats["timber"], mats["tool_red"], mats["brushed_alum"]], smooth_angle=32.0, custom_uv=True))

    # Matte Dark Silicone Magnetic Assembly Mat (center x=0.0, y=0.900..0.904, z=-2.48)
    bm = bmesh.new()
    bm_beveled_box(bm, (0.0, 0.902, -2.48), (0.86, 0.004, 0.50), bevel_w=0.0015, segs=1, mat_idx=0)
    # Perimeter retention lip & molded fastener compartment dividers
    bm_beveled_box(bm, (0.0, 0.905, -2.726), (0.86, 0.004, 0.008), bevel_w=0.0012, segs=1, mat_idx=0)
    bm_beveled_box(bm, (0.0, 0.905, -2.234), (0.86, 0.004, 0.008), bevel_w=0.0012, segs=1, mat_idx=0)
    bm_beveled_box(bm, (-0.426, 0.905, -2.48), (0.008, 0.004, 0.50), bevel_w=0.0012, segs=1, mat_idx=0)
    bm_beveled_box(bm, (+0.426, 0.905, -2.48), (0.008, 0.004, 0.50), bevel_w=0.0012, segs=1, mat_idx=0)
    for sx in (-0.305, +0.305):
        bm_box(bm, (sx, 0.905, -2.48), (0.006, 0.0035, 0.48), mat_idx=0)
    for dz in (-2.63, -2.53, -2.43, -2.33):
        bm_box(bm, (-0.365, 0.905, dz), (0.115, 0.0035, 0.005), mat_idx=0)
        bm_box(bm, (+0.365, 0.905, dz), (0.115, 0.0035, 0.005), mat_idx=0)
    uv_planar_top(bm, -0.43, 0.43, 2.23, 2.73)
    objs.append(finish_obj("assembly_mat", bm, [mats["assembly_mat"]], smooth_angle=35.0, custom_uv=True))

    # Interactive Articulated Green-Enamel & Brass Industrial Shop Lamp (prop_lamp at -0.62, 0.90, -2.65)
    bm = bmesh.new()
    bm_cyl(bm, (0.0, 0.014, 0.0), 0.100, 0.090, 0.028, axis="Y", segs=36, mat_idx=0)
    bm_cyl(bm, (0.0, 0.036, 0.0), 0.044, 0.026, 0.020, axis="Y", segs=28, mat_idx=0)
    bm_cyl(bm, (0.0, 0.058, 0.0), 0.015, 0.015, 0.036, axis="Y", segs=18, mat_idx=1)
    for off in (-0.014, +0.014):
        bm_tube_gltf(bm, [(off, 0.068, 0.0), (-0.10 + off, 0.38, -0.05)], 0.0068, segs=12, mat_idx=0)
    bm_cyl(bm, (-0.10, 0.38, -0.05), 0.018, 0.018, 0.044, axis="Z", segs=18, mat_idx=1)
    # Brass wing-nut tension knob at articulated elbow
    bm_beveled_box(bm, (-0.10, 0.38, -0.018), (0.034, 0.010, 0.008), bevel_w=0.002, segs=1, mat_idx=1)
    bm_tube_gltf(bm, [(-0.02, 0.14, 0.01), (-0.09, 0.34, -0.03)], 0.0052, segs=10, mat_idx=2)
    for off in (-0.012, +0.012):
        bm_tube_gltf(bm, [(-0.10, 0.38 + off, -0.05), (0.16, 0.59 + off, 0.09)], 0.0064, segs=12, mat_idx=0)
    bm_cyl(bm, (0.16, 0.59, 0.09), 0.016, 0.016, 0.038, axis="Z", segs=18, mat_idx=1)
    bm_beveled_box(bm, (0.16, 0.59, 0.118), (0.028, 0.009, 0.007), bevel_w=0.002, segs=1, mat_idx=1)

    head_bm = bmesh.new()
    def _revolve_z(tbm, prof, segs=44, midx=0):
        rings = []
        for pz, pr in prof:
            r = max(pr, 1e-4)
            rings.append([tbm.verts.new((r * math.cos(2 * math.pi * s / segs), r * math.sin(2 * math.pi * s / segs), pz)) for s in range(segs)])
        for i in range(len(rings) - 1):
            for s in range(segs):
                s2 = (s + 1) % segs
                try:
                    tbm.faces.new((rings[i][s], rings[i][s2], rings[i + 1][s2], rings[i + 1][s])).material_index = midx
                except ValueError:
                    pass
    _revolve_z(head_bm, [
        (+0.058, 0.001), (+0.058, 0.030), (+0.050, 0.034), (+0.008, 0.038),
        (-0.006, 0.056), (-0.045, 0.088), (-0.095, 0.114), (-0.125, 0.122),
        (-0.130, 0.120), (-0.126, 0.115),
    ], segs=44, midx=0)
    # Rolled brass shade lip ring
    _revolve_z(head_bm, [(-0.124, 0.122), (-0.128, 0.124), (-0.132, 0.121), (-0.128, 0.116)], segs=44, midx=1)
    _revolve_z(head_bm, [
        (-0.125, 0.115), (-0.092, 0.108), (-0.042, 0.082), (-0.004, 0.048), (+0.004, 0.024),
    ], segs=44, midx=3)
    _revolve_z(head_bm, [(+0.002, 0.018), (-0.025, 0.018)], segs=22, midx=1)
    ret_b = bmesh.ops.create_uvsphere(head_bm, u_segments=24, v_segments=16, radius=0.034, matrix=Matrix.Translation((0.0, 0.0, -0.062)))
    for f in head_bm.faces:
        if all(v in set(ret_b["verts"]) for v in f.verts):
            f.material_index = 4
    wrist_b = g2b(0.18, 0.58, 0.10)
    aim_b = (g2b(0.58, 0.04, 0.18) - wrist_b).normalized()
    q_head = aim_b.to_track_quat("-Z", "Y").to_matrix().to_4x4()
    bmesh.ops.transform(head_bm, matrix=Matrix.Translation(wrist_b) @ q_head, verts=head_bm.verts)
    me_tmp = bpy.data.meshes.new("_tmp_lamp_head")
    head_bm.to_mesh(me_tmp)
    head_bm.free()
    bm.from_mesh(me_tmp)
    bpy.data.meshes.remove(me_tmp)
    objs.append(finish_obj("prop_lamp", bm, [mats["lamp_green"], mats["brass"], mats["chrome"], mats["lamp_inner_white"], mats["bulb_glow"]], loc_gltf=(-0.62, 0.90, -2.65), uv_scale=3.0, smooth_angle=44.0))

    # Heavy Cast-Iron Wilton-Style Bench Vise with Swivel Base, Serrated Steel Jaws, Anvil Horn & Hanging T-Handle!
    # Mat indices: 0=cast_iron_vise, 1=brushed_stainless, 2=dark_iron, 3=brushed_alum
    bm = bmesh.new()
    # Heavy circular swivel base with flared chamfer + 3 bolted mounting ears/lugs + washers + hex lag bolts
    bm_cyl(bm, (0.0, 0.011, 0.0), 0.088, 0.079, 0.022, axis="Y", segs=36, mat_idx=0)
    bm_cyl(bm, (0.0, 0.028, 0.0), 0.073, 0.068, 0.014, axis="Y", segs=36, mat_idx=0)
    for ang_deg in (30, 150, 270):
        rad_b = math.radians(ang_deg)
        lx = math.cos(rad_b) * 0.084
        lz = math.sin(rad_b) * 0.084
        bm_cyl(bm, (lx, 0.009, lz), 0.021, 0.019, 0.018, axis="Y", segs=18, mat_idx=0)
        bm_cyl(bm, (lx, 0.020, lz), 0.013, 0.013, 0.004, axis="Y", segs=16, mat_idx=1)
        bm_cyl(bm, (lx, 0.027, lz), 0.0095, 0.0095, 0.011, axis="Y", segs=6, mat_idx=1)
    # Swivel-base lock screw & horizontal chrome T-bar pin on right side of turret
    bm_cyl(bm, (+0.076, 0.028, +0.022), 0.0085, 0.0085, 0.026, axis="X", segs=14, mat_idx=0)
    bm_cyl(bm, (+0.092, 0.028, +0.022), 0.0042, 0.0042, 0.064, axis="Z", segs=10, mat_idx=1)

    # Sculpted fixed rear cast-iron body + tapered neck + flat rear anvil horn + heavy rectangular slide beam!
    bm_beveled_box(bm, (0.0, 0.072, -0.024), (0.096, 0.076, 0.128), bevel_w=0.012, segs=3, mat_idx=0)
    # Fixed rear jaw tower (sculpted curved C-cheek rising up to hardened steel jaw seat)
    bm_beveled_box(bm, (0.0, 0.132, +0.002), (0.114, 0.068, 0.048), bevel_w=0.010, segs=3, mat_idx=0)
    bm_beveled_box(bm, (0.0, 0.104, -0.036), (0.092, 0.038, 0.072), bevel_w=0.009, segs=3, mat_idx=0)
    # Flat machined rear anvil horn & rectangular slide bar protruding cleanly out the rear (-Z)
    bm_beveled_box(bm, (0.0, 0.125, -0.056), (0.072, 0.012, 0.058), bevel_w=0.0025, segs=2, mat_idx=2)
    bm_beveled_box(bm, (0.0, 0.088, -0.102), (0.054, 0.044, 0.108), bevel_w=0.004, segs=2, mat_idx=2)
    bm_beveled_box(bm, (0.0, 0.088, +0.028), (0.050, 0.040, 0.115), bevel_w=0.003, segs=2, mat_idx=2)

    # Movable front dynamic jaw (swept curved cast-iron C-body wrapping smoothly around the leadscrew hub!)
    bm_beveled_box(bm, (0.0, 0.132, +0.068), (0.114, 0.068, 0.044), bevel_w=0.010, segs=3, mat_idx=0)
    bm_beveled_box(bm, (0.0, 0.088, +0.090), (0.094, 0.074, 0.052), bevel_w=0.014, segs=3, mat_idx=0)
    bm_cyl(bm, (0.0, 0.082, +0.114), 0.030, 0.026, 0.034, axis="Z", segs=24, mat_idx=0)

    # Hardened Brushed-Steel Serrated Jaw Plates (bright edge contrast + horizontal/vertical serration teeth + 2 socket screws each)
    bm_beveled_box(bm, (0.0, 0.156, +0.028), (0.118, 0.026, 0.010), bevel_w=0.0018, segs=2, mat_idx=1)
    bm_beveled_box(bm, (0.0, 0.156, +0.044), (0.118, 0.026, 0.010), bevel_w=0.0018, segs=2, mat_idx=1)
    for jx in np.linspace(-0.052, +0.052, 11):
        bm_box(bm, (float(jx), 0.156, +0.0335), (0.0035, 0.022, 0.003), mat_idx=2)
        bm_box(bm, (float(jx), 0.156, +0.0385), (0.0035, 0.022, 0.003), mat_idx=2)
    for sx_j in (-0.034, +0.034):
        bm_cyl(bm, (sx_j, 0.156, +0.021), 0.0045, 0.0045, 0.005, axis="Z", segs=8, mat_idx=2)
        bm_cyl(bm, (sx_j, 0.156, +0.051), 0.0045, 0.0045, 0.005, axis="Z", segs=8, mat_idx=2)

    # Machined Leadscrew Spindle Hub + Hanging Vertical Sliding T-Handle Bar (gravity-draped downward just like DSLR photo!)
    bm_cyl(bm, (0.0, 0.082, +0.142), 0.018, 0.016, 0.036, axis="Z", segs=22, mat_idx=1)
    bm_cyl(bm, (0.0, 0.082, +0.164), 0.015, 0.015, 0.022, axis="Z", segs=22, mat_idx=0)
    # Sliding T-handle bar hanging nearly vertically downward (tilted slightly outward so ball clears bench!)
    bm_cyl(bm, (-0.008, +0.018, +0.166), 0.0062, 0.0062, 0.195, axis="Y", segs=16, rot_euler_gltf=(0.06, 0.0, -0.09), mat_idx=1)
    bm_cyl(bm, (-0.016, +0.116, +0.160), 0.0115, 0.0115, 0.015, axis="Y", segs=16, mat_idx=1)
    bm_cyl(bm, (+0.001, -0.078, +0.172), 0.0115, 0.0115, 0.015, axis="Y", segs=16, mat_idx=1)

    obj_vise = finish_obj(
        "bench_vise", bm,
        [mats["cast_iron_vise"], mats["brushed_stainless"], mats["dark_iron"], mats["brushed_alum"]],
        loc_gltf=(-1.08, 0.90, -2.26), uv_scale=4.2, smooth_angle=38.0
    )
    obj_vise.rotation_euler = (0.0, 0.0, math.radians(-26.0))
    objs.append(obj_vise)

    # =========================================================================
    # HERO BENCHTOP COOLANT THERMAL DYNO RIG (1:1 DSLR Reference Sculpt!)
    # Welded 316 Stainless Square-Tube Frame + Borosilicate Sight Glass + 4 Tie-Rods
    # + Aged Brass Bourdon Pressure Gauge + Sweeping Woven Braided Steel Hoses
    # + Worm-Gear Clamps + Red/Black Braided Thermocouple Leads & Terminal Blocks!
    # =========================================================================
    # Mat indices:
    # 0=brushed_stainless, 1=brushed_alum, 2=acrylic_clear (Borosilicate), 3=aged_brass,
    # 4=braided_hose, 5=rubber_black, 6=dyno_dial, 7=thermocouple_wire, 8=dark_iron
    dyno_origin = (-0.76, 0.90, -2.36)
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()
    custom_uv_faces = set()

    # 1. Four Rubber Isolator Feet + Welded Brushed 316 Stainless Square-Tube Rectangular Base Frame
    tube_w = 0.018
    for fx_s in (-0.118, +0.118):
        for fz_s in (-0.062, +0.062):
            bm_cyl(bm, (fx_s, 0.005, fz_s), 0.0115, 0.0105, 0.010, axis="Y", segs=16, mat_idx=5)
            # Stainless dome/hex corner bolts through base rail
            bm_cyl(bm, (fx_s, 0.030, fz_s), 0.0048, 0.0048, 0.005, axis="Y", segs=6, mat_idx=0)
    # Base perimeter square tubes (front, back, left, right)
    bm_beveled_box(bm, (0.0, 0.019, +0.062), (0.256, tube_w, tube_w), bevel_w=0.0022, segs=2, mat_idx=0)
    bm_beveled_box(bm, (0.0, 0.019, -0.062), (0.256, tube_w, tube_w), bevel_w=0.0022, segs=2, mat_idx=0)
    bm_beveled_box(bm, (-0.118, 0.019, 0.0), (tube_w, tube_w, 0.142), bevel_w=0.0022, segs=2, mat_idx=0)
    bm_beveled_box(bm, (+0.118, 0.019, 0.0), (tube_w, tube_w, 0.142), bevel_w=0.0022, segs=2, mat_idx=0)

    # 2. Vertical Brushed 316 Stainless Square-Tube Uprights + Black Top End-Plugs + Crossbars + Gussets + TIG Weld Beads
    post_z = -0.022
    for px_s in (-0.118, +0.118):
        bm_beveled_box(bm, (px_s, 0.154, post_z), (tube_w, 0.256, tube_w), bevel_w=0.0022, segs=2, mat_idx=0)
        # Black plastic square end-cap plugs on top of uprights
        bm_beveled_box(bm, (px_s, 0.285, post_z), (tube_w + 0.001, 0.006, tube_w + 0.001), bevel_w=0.0015, segs=1, mat_idx=5)
        # Welded base corner gusset plates + TIG weld bead fillets at post-to-base junction
        bm_beveled_box(bm, (px_s, 0.036, post_z + 0.014), (0.022, 0.022, 0.010), bevel_w=0.002, segs=1, mat_idx=0)
        bm_cyl(bm, (px_s, 0.029, post_z + 0.010), 0.0032, 0.0032, 0.022, axis="X", segs=8, mat_idx=1)
        bm_cyl(bm, (px_s, 0.029, post_z - 0.010), 0.0032, 0.0032, 0.022, axis="X", segs=8, mat_idx=1)
        # Corner mounting angle brackets + socket-head bolts at upper & lower crossbars
        for bar_y in (0.068, 0.262):
            bm_beveled_box(bm, (px_s, bar_y, post_z + 0.010), (0.022, 0.024, 0.006), bevel_w=0.0012, segs=1, mat_idx=0)
            bm_cyl(bm, (px_s, bar_y, post_z + 0.014), 0.0042, 0.0042, 0.006, axis="Z", segs=6, mat_idx=1)
    # Lower & Upper horizontal stainless cross-bars spanning between uprights
    bm_beveled_box(bm, (0.0, 0.068, post_z), (0.218, tube_w, tube_w), bevel_w=0.0022, segs=2, mat_idx=0)
    bm_beveled_box(bm, (0.0, 0.262, post_z), (0.218, tube_w, tube_w), bevel_w=0.0022, segs=2, mat_idx=0)

    # 3. Clear Borosilicate Sight Cylinder + Machined Brushed-Aluminum Endcaps + 4 Stainless Tie-Rods with Hex Nuts!
    cyl_x = -0.044
    cyl_z = +0.004
    # Tall machined aluminum lower manifold block (stepped flange + mounting saddle bolted to lower crossbar)
    bm_cyl(bm, (cyl_x, 0.078, cyl_z), 0.036, 0.036, 0.056, axis="Y", segs=40, mat_idx=1)
    bm_cyl(bm, (cyl_x, 0.106, cyl_z), 0.039, 0.038, 0.008, axis="Y", segs=40, mat_idx=1)
    bm_beveled_box(bm, (cyl_x, 0.068, -0.008), (0.096, 0.024, 0.022), bevel_w=0.002, segs=1, mat_idx=0)
    for bx_c in (cyl_x - 0.040, cyl_x + 0.040):
        bm_cyl(bm, (bx_c, 0.068, +0.005), 0.0042, 0.0042, 0.006, axis="Z", segs=6, mat_idx=0)
    # Machined aluminum upper endcap flange + crossbar clamp saddle
    bm_cyl(bm, (cyl_x, 0.262, cyl_z), 0.039, 0.039, 0.020, axis="Y", segs=40, mat_idx=1)
    bm_cyl(bm, (cyl_x, 0.274, cyl_z), 0.022, 0.020, 0.008, axis="Y", segs=28, mat_idx=1)
    bm_beveled_box(bm, (cyl_x, 0.262, -0.008), (0.096, 0.020, 0.022), bevel_w=0.002, segs=1, mat_idx=0)
    for bx_c in (cyl_x - 0.040, cyl_x + 0.040):
        bm_cyl(bm, (bx_c, 0.262, +0.005), 0.0042, 0.0042, 0.006, axis="Z", segs=6, mat_idx=0)
    # Clear Borosilicate Glass Sight Tube (smooth 40-seg outer cylinder between aluminum endcaps)
    bm_cyl(bm, (cyl_x, 0.181, cyl_z), 0.0285, 0.0285, 0.148, axis="Y", segs=40, mat_idx=2, cap=False)
    # 4 vertical brushed stainless steel tie-rods with washers & hex nuts top + bottom!
    for ti in range(4):
        th = math.radians(45.0 + ti * 90.0)
        tx = cyl_x + 0.0335 * math.cos(th)
        tz = cyl_z + 0.0335 * math.sin(th)
        bm_cyl(bm, (tx, 0.181, tz), 0.0030, 0.0030, 0.228, axis="Y", segs=12, mat_idx=0)
        # Top washer + hex nut
        bm_cyl(bm, (tx, 0.274, tz), 0.0065, 0.0065, 0.0025, axis="Y", segs=12, mat_idx=1)
        bm_cyl(bm, (tx, 0.279, tz), 0.0055, 0.0055, 0.0065, axis="Y", segs=6, mat_idx=0)
        # Bottom washer + hex nut
        bm_cyl(bm, (tx, 0.048, tz), 0.0065, 0.0065, 0.0025, axis="Y", segs=12, mat_idx=1)
        bm_cyl(bm, (tx, 0.043, tz), 0.0055, 0.0055, 0.0065, axis="Y", segs=6, mat_idx=0)

    # 4. Top Stainless Hex Fitting + 90-deg Elbow + Bottom Brass Elbow + Side Brass Tee-Fitting!
    # Top hex coupling & 90-deg elbow pointing RIGHT (+X)
    bm_cyl(bm, (cyl_x, 0.289, cyl_z), 0.0115, 0.0115, 0.018, axis="Y", segs=6, mat_idx=0)
    bm_cyl(bm, (cyl_x, 0.305, cyl_z), 0.0095, 0.0095, 0.018, axis="Y", segs=16, mat_idx=0)
    bm_cyl(bm, (cyl_x + 0.016, 0.312, cyl_z), 0.0095, 0.0095, 0.026, axis="X", segs=16, mat_idx=0)
    # Right manifold hex nipple into Aged Solid Brass Tee-Fitting at (+0.062, 0.068, +0.010)
    tee_x, tee_y, tee_z = +0.062, 0.068, +0.010
    bm_cyl(bm, (+0.006, tee_y, tee_z), 0.0115, 0.0115, 0.032, axis="X", segs=6, mat_idx=0)
    bm_cyl(bm, (+0.028, tee_y, tee_z), 0.0125, 0.0125, 0.018, axis="X", segs=6, mat_idx=1)
    # Brass Tee body (horizontal barrel + vertical gauge branch + hex wrench flats)
    bm_cyl(bm, (tee_x, tee_y, tee_z), 0.0135, 0.0135, 0.044, axis="X", segs=18, mat_idx=3)
    bm_cyl(bm, (tee_x, tee_y + 0.018, tee_z), 0.0125, 0.0125, 0.032, axis="Y", segs=18, mat_idx=3)
    bm_cyl(bm, (tee_x - 0.018, tee_y, tee_z), 0.0155, 0.0155, 0.012, axis="X", segs=6, mat_idx=3)
    bm_cyl(bm, (tee_x + 0.018, tee_y, tee_z), 0.0155, 0.0155, 0.012, axis="X", segs=6, mat_idx=3)
    bm_cyl(bm, (tee_x, tee_y + 0.036, tee_z), 0.0130, 0.0130, 0.014, axis="Y", segs=6, mat_idx=3)
    bm_cyl(bm, (tee_x, tee_y + 0.052, tee_z), 0.0090, 0.0090, 0.022, axis="Y", segs=16, mat_idx=3)
    # Bottom brass elbow underneath lower manifold
    bm_cyl(bm, (cyl_x, 0.040, cyl_z), 0.011, 0.011, 0.022, axis="Y", segs=6, mat_idx=3)
    bm_cyl(bm, (cyl_x + 0.012, 0.030, cyl_z - 0.004), 0.010, 0.010, 0.024, axis="X", segs=14, mat_idx=3)
    # Left manifold barb fitting for left braided loop
    bm_cyl(bm, (cyl_x - 0.042, 0.068, cyl_z), 0.0115, 0.0115, 0.022, axis="X", segs=6, mat_idx=0)

    # 5. Aged Solid Brass Bourdon Pressure Gauge Body + Knurled Brass Bezel + Convex Borosilicate Glass Lens Cover!
    gx, gy, gz = +0.062, 0.168, +0.015
    # Deep machined solid-brass cylindrical case
    bm_cyl(bm, (gx, gy, gz), 0.049, 0.049, 0.036, axis="Z", segs=44, mat_idx=3)
    bm_cyl(bm, (gx, gy, gz - 0.018), 0.046, 0.049, 0.006, axis="Z", segs=44, mat_idx=3)
    # Stepped front brass bezel rim framing dial face & convex glass cover
    bezel_pts = [(gx + 0.0475 * math.cos(2 * math.pi * k / 44), gy + 0.0475 * math.sin(2 * math.pi * k / 44), gz + 0.020) for k in range(45)]
    bm_tube_gltf(bm, bezel_pts, 0.0042, segs=10, mat_idx=3)
    # Domed convex borosilicate glass lens cover in front of needle (4-ring smooth spherical dome!)
    dome_rings = []
    for ri, (rad_f, dz_f) in enumerate(((0.0450, 0.0205), (0.0360, 0.0235), (0.0220, 0.0256), (0.0080, 0.0268))):
        ring = []
        for s in range(36):
            th = 2.0 * math.pi * s / 36.0
            ring.append(bm.verts.new(g2b(gx + rad_f * math.cos(th), gy + rad_f * math.sin(th), gz + dz_f)))
        dome_rings.append(ring)
    for ri in range(len(dome_rings) - 1):
        for s in range(36):
            s2 = (s + 1) % 36
            f = bm.faces.new((dome_rings[ri][s], dome_rings[ri][s2], dome_rings[ri + 1][s2], dome_rings[ri + 1][s]))
            f.material_index = 2
    f_cap = bm.faces.new(dome_rings[-1])
    f_cap.material_index = 2

    # 6. Three Sweeping Woven Braided Stainless-Steel Hoses + Stainless Worm-Gear Hose Clamps!
    # A. Hero sweeping right-arch braided stainless hose (top elbow -> wide graceful right arc -> brass tee right port!)
    hose_main = [
        (cyl_x + 0.026, 0.312, cyl_z),
        (+0.055, 0.316, +0.002),
        (+0.148, 0.288, -0.004),
        (+0.200, 0.212, -0.004),
        (+0.194, 0.122, +0.004),
        (+0.144, 0.072, +0.010),
        (tee_x + 0.026, tee_y, tee_z),
    ]
    custom_uv_faces.update(bm_braided_hose_gltf(bm, hose_main, 0.0105, segs=18, mat_idx=4, subdiv=7, u_reps=2.0, v_per_m=22.0))
    bm_worm_clamp_gltf(bm, (cyl_x + 0.034, 0.312, cyl_z), 0.0105, axis="X", band_mat_idx=0, screw_mat_idx=1)
    bm_worm_clamp_gltf(bm, (tee_x + 0.032, tee_y, tee_z), 0.0105, axis="X", band_mat_idx=0, screw_mat_idx=1)

    # B. Lower return braided stainless hose (bottom manifold elbow -> under frame -> rear of brass tee)
    hose_bot = [
        (cyl_x + 0.022, 0.030, cyl_z - 0.004),
        (+0.010, 0.032, -0.022),
        (+0.044, 0.042, -0.024),
        (tee_x, tee_y - 0.006, tee_z - 0.014),
    ]
    custom_uv_faces.update(bm_braided_hose_gltf(bm, hose_bot, 0.0092, segs=16, mat_idx=4, subdiv=5, u_reps=2.0, v_per_m=22.0))
    bm_worm_clamp_gltf(bm, (cyl_x + 0.025, 0.030, cyl_z - 0.004), 0.0092, axis="X", band_mat_idx=0, screw_mat_idx=1)

    # C. Left loop braided stainless hose (left manifold port -> outward graceful loop around left upright -> back!)
    hose_left = [
        (cyl_x - 0.050, 0.068, cyl_z),
        (-0.142, 0.074, +0.004),
        (-0.172, 0.100, -0.026),
        (-0.145, 0.122, -0.054),
        (-0.082, 0.118, -0.048),
        (cyl_x, 0.088, -0.028),
    ]
    custom_uv_faces.update(bm_braided_hose_gltf(bm, hose_left, 0.0095, segs=16, mat_idx=4, subdiv=6, u_reps=2.0, v_per_m=22.0))
    bm_worm_clamp_gltf(bm, (cyl_x - 0.054, 0.068, cyl_z), 0.0095, axis="X", band_mat_idx=0, screw_mat_idx=1)

    # 7. Clipped Red/Black Braided Thermocouple Leads + Black Phenolic Screw Terminal Blocks + Cable Ties!
    for side_s in (-1.0, +1.0):
        tx_b = side_s * 0.132
        bm_beveled_box(bm, (tx_b, 0.128, post_z + 0.004), (0.016, 0.030, 0.018), bevel_w=0.002, segs=1, mat_idx=5)
        for ty_sc in (0.121, 0.135):
            bm_cyl(bm, (tx_b + side_s * 0.008, ty_sc, post_z + 0.006), 0.0030, 0.0030, 0.004, axis="X", segs=10, mat_idx=3)
    # Left & Right red/black braided thermocouple wire routing along upper crossbar & vertical uprights
    tc_left = [
        (cyl_x - 0.012, 0.278, cyl_z - 0.010),
        (-0.095, 0.276, post_z + 0.002),
        (-0.126, 0.258, post_z + 0.004),
        (-0.130, 0.195, post_z + 0.005),
        (-0.132, 0.138, post_z + 0.005),
        (-0.132, 0.112, post_z + 0.005),
        (-0.118, 0.072, +0.002),
        (cyl_x - 0.034, 0.062, +0.004),
    ]
    tc_right = [
        (cyl_x + 0.012, 0.278, cyl_z - 0.010),
        (+0.035, 0.275, post_z + 0.004),
        (+0.112, 0.273, post_z + 0.004),
        (+0.128, 0.250, post_z + 0.005),
        (+0.132, 0.185, post_z + 0.005),
        (+0.132, 0.138, post_z + 0.005),
        (+0.132, 0.110, post_z + 0.006),
        (+0.106, 0.076, +0.012),
        (tee_x + 0.012, tee_y + 0.022, tee_z + 0.004),
    ]
    custom_uv_faces.update(bm_braided_hose_gltf(bm, tc_left, 0.0024, segs=8, mat_idx=7, subdiv=4, u_reps=1.0, v_per_m=28.0))
    custom_uv_faces.update(bm_braided_hose_gltf(bm, tc_right, 0.0024, segs=8, mat_idx=7, subdiv=4, u_reps=1.0, v_per_m=28.0))
    # Black nylon cable ties securing thermocouple leads to frame tubes
    for zt_x in (-0.095, +0.030, +0.095):
        bm_box(bm, (zt_x, 0.264, post_z), (0.005, 0.023, 0.023), mat_idx=5)
    for zt_y in (0.205, 0.165):
        bm_box(bm, (-0.120, zt_y, post_z), (0.023, 0.005, 0.023), mat_idx=5)
        bm_box(bm, (+0.120, zt_y, post_z), (0.023, 0.005, 0.023), mat_idx=5)

    # Box-project all non-hose faces cleanly while preserving custom arc-length braided hose UVs!
    for f in bm.faces:
        if f not in custom_uv_faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                v = lp.vert.co
                if ax >= ay and ax >= az:
                    lp[uv_l].uv = (v.y * 4.5, v.z * 4.5)
                elif ay >= ax and ay >= az:
                    lp[uv_l].uv = (v.x * 4.5, v.z * 4.5)
                else:
                    lp[uv_l].uv = (v.x * 4.5, v.y * 4.5)

    dyno_mats = [
        mats["brushed_stainless"], mats["brushed_alum"], mats["acrylic_clear"], mats["aged_brass"],
        mats["braided_hose"], mats["rubber_black"], mats["dyno_dial"], mats["thermocouple_wire"], mats["dark_iron"]
    ]
    obj_dyno = finish_obj("prop_dyno_rig", bm, dyno_mats, loc_gltf=dyno_origin, smooth_angle=38.0, custom_uv=True)
    objs.append(obj_dyno)

    # Recessed Printed Bourdon Gauge Dial Face (child of prop_dyno_rig with exact planar 0..1 UV!)
    dial_bm = bmesh.new()
    bm_cyl(dial_bm, (gx, gy, gz + 0.0185), 0.0445, 0.0445, 0.0025, axis="Z", segs=40, mat_idx=6)
    uv_d = dial_bm.loops.layers.uv.verify()
    for f in dial_bm.faces:
        for lp in f.loops:
            v = lp.vert.co
            u = (v.x - gx) / 0.089 + 0.5
            w = (v.z - gy) / 0.089 + 0.5
            lp[uv_d].uv = (u, w)
    dial_obj = finish_obj("prop_dyno_dial", dial_bm, dyno_mats, loc_gltf=dyno_origin, smooth_angle=None, custom_uv=True)
    dial_obj.parent = obj_dyno
    dial_obj.location = (0, 0, 0)
    objs.append(dial_obj)

    # Separate Animated Translucent Dark-Emerald Glycol Fluid Column (dyno_fluid, origin at bottom of glass tube!)
    fluid_origin = (dyno_origin[0] + cyl_x, dyno_origin[1] + 0.106, dyno_origin[2] + cyl_z)
    fl_bm = bmesh.new()
    fl_h = 0.124
    # Main emerald ethylene glycol column
    bm_cyl(fl_bm, (0.0, fl_h * 0.5, 0.0), 0.0252, 0.0252, fl_h, axis="Y", segs=36, mat_idx=0)
    # Bright glossy concave meniscus ring at top of liquid column
    men_pts = [(0.0245 * math.cos(2 * math.pi * k / 32), fl_h + 0.0012, 0.0245 * math.sin(2 * math.pi * k / 32)) for k in range(33)]
    bm_tube_gltf(fl_bm, men_pts, 0.0018, segs=8, mat_idx=1)
    # Subtle internal angled stainless return dip-tube visible inside the translucent green fluid!
    bm_tube_gltf(fl_bm, [(0.006, 0.004, -0.003), (-0.008, 0.048, 0.004), (0.002, 0.088, -0.004)], 0.0032, segs=10, mat_idx=2)
    objs.append(finish_obj(
        "dyno_fluid", fl_bm,
        [mats["dyno_fluid"], mats["dyno_meniscus"], mats["brushed_stainless"]],
        loc_gltf=fluid_origin, uv_scale=6.0, smooth_angle=44.0
    ))

    # Separate Animated Bourdon Pressure Gauge Needle Pivot (dyno_gauge_needle: tapered black pointer + counterweight tail!)
    needle_origin = (dyno_origin[0] + gx, dyno_origin[1] + gy, dyno_origin[2] + gz + 0.0218)
    nd_bm = bmesh.new()
    # Center machined pivot boss + brass pin
    bm_cyl(nd_bm, (0.0, 0.0, 0.0015), 0.0052, 0.0044, 0.0035, axis="Z", segs=18, mat_idx=0)
    bm_cyl(nd_bm, (0.0, 0.0, 0.0034), 0.0020, 0.0020, 0.0012, axis="Z", segs=12, mat_idx=2)
    # Tapered dark-steel pointer blade (pointing +Y at rotation.z = 0) + counterweight spade tail (-Y)
    bm_box(nd_bm, (0.0, +0.015, 0.0016), (0.0024, 0.032, 0.0010), mat_idx=1)
    bm_box(nd_bm, (0.0, +0.032, 0.0016), (0.0012, 0.009, 0.0010), mat_idx=1)
    bm_cyl(nd_bm, (0.0, -0.0095, 0.0016), 0.0036, 0.0036, 0.0012, axis="Z", segs=12, mat_idx=1)
    bm_box(nd_bm, (0.0, -0.005, 0.0016), (0.0028, 0.009, 0.0010), mat_idx=1)
    objs.append(finish_obj(
        "dyno_gauge_needle", nd_bm,
        [mats["dark_iron"], mats["needle_red"], mats["aged_brass"]],
        loc_gltf=needle_origin, uv_scale=12.0, smooth_angle=35.0
    ))

    # Interactive Corrugated Foam-Lined Shipping Box (prop_ship_box + prop_ship_lid)
    bm = bmesh.new()
    t = 0.007
    bm_box(bm, (0.0, 0.004, 0.0), (0.30, 0.008, 0.22), mat_idx=0)
    bm_box(bm, (0.0, 0.0625, +0.1065), (0.30, 0.125, t), mat_idx=0)
    bm_box(bm, (0.0, 0.0625, -0.1065), (0.30, 0.125, t), mat_idx=0)
    bm_box(bm, (-0.1465, 0.0625, 0.0), (t, 0.125, 0.22), mat_idx=0)
    bm_box(bm, (+0.1465, 0.0625, 0.0), (t, 0.125, 0.22), mat_idx=0)
    bm_box(bm, (0.0, 0.022, 0.0), (0.282, 0.028, 0.202), mat_idx=1)
    bm_box(bm, (0.0, 0.068, -0.078), (0.282, 0.064, 0.046), mat_idx=1)
    bm_box(bm, (0.0, 0.068, +0.078), (0.282, 0.064, 0.046), mat_idx=1)
    bm_box(bm, (-0.118, 0.068, 0.0), (0.046, 0.064, 0.110), mat_idx=1)
    bm_box(bm, (+0.118, 0.068, 0.0), (0.046, 0.064, 0.110), mat_idx=1)
    objs.append(finish_obj("prop_ship_box", bm, [mats["cardboard"], mats["foam_charcoal"]], loc_gltf=(0.88, 0.90, -2.42), uv_scale=3.0, smooth_angle=30.0))

    bm = bmesh.new()
    bm_box(bm, (0.0, 0.112, -0.028), (0.30, 0.22, 0.008), rot_euler_gltf=(-0.24, 0, 0), mat_idx=0)
    bm_box(bm, (0.0, 0.232, +0.012), (0.30, 0.036, 0.055), rot_euler_gltf=(0.15, 0, 0), mat_idx=0)
    objs.append(finish_obj("prop_ship_lid", bm, [mats["cardboard"]], loc_gltf=(0.88, 1.025, -2.53), uv_scale=3.0, smooth_angle=30.0))

    # Precision Brushed Stainless Digital Vernier Calipers with LCD Readout & Knurled Thumb Wheel!
    # Positioned right in front of the Coolant Dyno Rig on the oak workbench (matches DSLR close-up!)
    # Mat indices: 0=brushed_stainless, 1=caliper_lcd, 2=dark_iron, 3=rubber_black, 4=aged_brass
    cal_bm = bmesh.new()
    cal_uv = cal_bm.loops.layers.uv.verify()
    cal_custom = set()
    # Main flat graduated brushed-stainless beam (x: -0.115..+0.120, z: -0.008..+0.008)
    beam_faces = bm_beveled_box(cal_bm, (0.002, 0.0020, 0.0), (0.236, 0.0036, 0.0165), bevel_w=0.0006, segs=1, mat_idx=1)
    for f in beam_faces:
        cal_custom.add(f)
        for lp in f.loops:
            v = lp.vert.co  # Blender X=gx, Y=-gz
            u = np.clip((v.x + 0.116) / 0.236, 0.0, 1.0)
            # Bottom half of Mat_Caliper_LCD texture (v: 0.0..0.49) is the etched millimeter graduation scale!
            v_tex = np.clip(((-v.y) + 0.00825) / 0.0165, 0.0, 1.0) * 0.48
            lp[cal_uv].uv = (u, v_tex)
    # Tapered fixed outside measuring jaw (left end, extending forward +Z) & inside knife-jaw (extending back -Z)
    bm_beveled_box(cal_bm, (-0.107, 0.0020, +0.022), (0.016, 0.0036, 0.036), bevel_w=0.0008, segs=1, mat_idx=0)
    bm_beveled_box(cal_bm, (-0.111, 0.0020, +0.042), (0.008, 0.0032, 0.014), rot_euler_gltf=(0, -0.22, 0), bevel_w=0.0006, segs=1, mat_idx=0)
    bm_beveled_box(cal_bm, (-0.109, 0.0020, -0.015), (0.010, 0.0032, 0.018), rot_euler_gltf=(0, +0.18, 0), bevel_w=0.0006, segs=1, mat_idx=0)
    # Movable outside & inside measuring jaws slid open ~22mm (x = -0.082)
    bm_beveled_box(cal_bm, (-0.078, 0.0022, +0.022), (0.016, 0.0036, 0.036), bevel_w=0.0008, segs=1, mat_idx=0)
    bm_beveled_box(cal_bm, (-0.074, 0.0022, +0.042), (0.008, 0.0032, 0.014), rot_euler_gltf=(0, +0.22, 0), bevel_w=0.0006, segs=1, mat_idx=0)
    bm_beveled_box(cal_bm, (-0.076, 0.0022, -0.015), (0.010, 0.0032, 0.018), rot_euler_gltf=(0, -0.18, 0), bevel_w=0.0006, segs=1, mat_idx=0)
    # Satin-silver / charcoal digital slider readout housing
    bm_beveled_box(cal_bm, (-0.044, 0.0062, +0.002), (0.072, 0.0096, 0.035), bevel_w=0.0022, segs=2, mat_idx=0)
    # Top LCD readout faceplate ("82.00 MM" + IN/MM, OFF/ON, ZERO labels from top half of Mat_Caliper_LCD!)
    lcd_faces = bm_box(cal_bm, (-0.044, 0.0114, +0.002), (0.062, 0.0010, 0.027), mat_idx=1)
    for f in lcd_faces:
        cal_custom.add(f)
        for lp in f.loops:
            v = lp.vert.co
            u = np.clip((v.x - (-0.075)) / 0.062, 0.0, 1.0)
            # Top half of Mat_Caliper_LCD texture (v: 0.51..0.99)!
            v_tex = 0.51 + np.clip((v.y - (-0.0155)) / 0.027, 0.0, 1.0) * 0.48
            lp[cal_uv].uv = (u, v_tex)
    # 3 tiny raised tactile buttons + knurled thumb roller wheel + upper locking thumbscrew
    for bx_btn in (-0.062, -0.044, -0.026):
        bm_cyl(cal_bm, (bx_btn, 0.0124, +0.0125), 0.0028, 0.0026, 0.0022, axis="Y", segs=12, mat_idx=3)
    bm_cyl(cal_bm, (-0.010, 0.0052, +0.0195), 0.0072, 0.0072, 0.0058, axis="Y", segs=22, mat_idx=0)
    bm_cyl(cal_bm, (-0.010, 0.0052, +0.0195), 0.0032, 0.0032, 0.0066, axis="Y", segs=12, mat_idx=2)
    bm_cyl(cal_bm, (-0.042, 0.0060, -0.0195), 0.0038, 0.0038, 0.010, axis="Z", segs=14, mat_idx=0)
    # Depth gauge rod extending slightly from right tail
    bm_box(cal_bm, (+0.128, 0.0018, 0.0), (0.022, 0.0015, 0.0024), mat_idx=0)

    for f in cal_bm.faces:
        if f not in cal_custom:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                v = lp.vert.co
                if ax >= ay and ax >= az:
                    lp[cal_uv].uv = (v.y * 8.0, v.z * 8.0)
                elif ay >= ax and ay >= az:
                    lp[cal_uv].uv = (v.x * 8.0, v.z * 8.0)
                else:
                    lp[cal_uv].uv = (v.x * 8.0, v.y * 8.0)

    obj_cal = finish_obj(
        "bench_calipers", cal_bm,
        [mats["brushed_stainless"], mats["caliper_lcd"], mats["dark_iron"], mats["rubber_black"], mats["aged_brass"]],
        loc_gltf=(-0.72, 0.9005, -2.17), smooth_angle=35.0, custom_uv=True
    )
    obj_cal.rotation_euler = (0.0, 0.0, math.radians(-11.0))
    objs.append(obj_cal)

    # Benchtop Precision Tools: Vernier Micrometer, Torque Wrench, Spilled M6 Bolts, Coffee Mug, Rags & Akro Bins!
    # Mat indices: 0=brushed_stainless, 1=rubber_black, 2=dark_iron, 3=rag_cloth, 4=tool_red, 5=akro_blue, 6=aged_brass, 7=coffee_mug, 8=used_oil
    bm = bmesh.new()
    # Precision C-Frame Vernier Micrometer at (-0.49, 0.906, -2.42)
    mic_pts = [(-0.52, 0.909, -2.40), (-0.54, 0.909, -2.44), (-0.52, 0.909, -2.48), (-0.48, 0.909, -2.47)]
    bm_tube_gltf(bm, mic_pts, 0.007, segs=10, mat_idx=2)
    bm_cyl(bm, (-0.45, 0.909, -2.44), 0.009, 0.008, 0.085, axis="X", segs=18, rot_euler_gltf=(0, 0.25, 0), mat_idx=0)
    bm_cyl(bm, (-0.49, 0.909, -2.45), 0.004, 0.004, 0.025, axis="X", segs=12, rot_euler_gltf=(0, 0.25, 0), mat_idx=6)

    # Brushed-Steel Click Torque Wrench at (0.62, 0.912, -2.28)
    bm_cyl(bm, (0.62, 0.912, -2.28), 0.010, 0.010, 0.30, axis="X", segs=18, rot_euler_gltf=(0, -0.48, 0), mat_idx=0)
    bm_cyl(bm, (0.49, 0.914, -2.35), 0.018, 0.018, 0.018, axis="Y", segs=20, mat_idx=0)
    bm_cyl(bm, (0.72, 0.912, -2.22), 0.013, 0.013, 0.11, axis="X", segs=18, rot_euler_gltf=(0, -0.48, 0), mat_idx=1)

    # Brushed-Stainless Socket Rail + 6 graduated chamfered sockets
    bm_beveled_box(bm, (0.55, 0.904, -2.46), (0.18, 0.006, 0.022), rot_euler_gltf=(0, 0.12, 0), bevel_w=0.0015, segs=1, mat_idx=0)
    for k in range(6):
        r_s = 0.0085 + k * 0.0009
        sx_s = 0.48 + k * 0.026
        sz_s = -2.46 - k * 0.003
        bm_cyl(bm, (sx_s, 0.918, sz_s), r_s, r_s, 0.026, axis="Y", segs=16, mat_idx=0)
        bm_cyl(bm, (sx_s, 0.932, sz_s), r_s * 0.92, r_s * 0.72, 0.004, axis="Y", segs=16, mat_idx=0)
        bm_cyl(bm, (sx_s, 0.911, sz_s), r_s + 0.0006, r_s + 0.0006, 0.004, axis="Y", segs=16, mat_idx=2)

    # L-shaped Hex Allen Key
    bm_tube_gltf(bm, [(0.42, 0.904, -2.18), (0.50, 0.904, -2.20), (0.51, 0.904, -2.23)], 0.003, segs=6, mat_idx=2)

    # Spilled M6 Stainless Bolts & Brass Washers scattered naturally near mat edge
    spilled = [
        (-0.46, -2.33, 0.4), (-0.49, -2.30, 1.3), (-0.44, -2.26, -0.7),
        (0.45, -2.38, 0.9), (0.48, -2.41, 2.1), (0.43, -2.55, -0.4),
    ]
    for bx, bz, yaw in spilled:
        bm_cyl(bm, (bx, 0.905, bz), 0.0032, 0.0032, 0.022, axis="X", segs=8, rot_euler_gltf=(0, yaw, 0), mat_idx=0)
        bm_cyl(bm, (bx + math.cos(yaw) * 0.012, 0.906, bz - math.sin(yaw) * 0.012), 0.006, 0.006, 0.006, axis="X", segs=6, rot_euler_gltf=(0, yaw, 0), mat_idx=0)
    for wx, wz in ((-0.47, -2.28), (0.46, -2.36), (0.44, -2.52)):
        bm_cyl(bm, (wx, 0.902, wz), 0.0075, 0.0075, 0.002, axis="Y", segs=12, mat_idx=6)

    # Ceramic Shop Coffee Mug with Dark Coffee Inside (0.86, 0.90, -2.74)
    mug_x, mug_z = 0.86, -2.74
    bm_cyl(bm, (mug_x, 0.948, mug_z), 0.042, 0.040, 0.096, axis="Y", segs=24, mat_idx=7)
    bm_cyl(bm, (mug_x, 0.986, mug_z), 0.036, 0.036, 0.006, axis="Y", segs=22, mat_idx=8)  # dark coffee meniscus
    mug_handle = [
        (mug_x + 0.038, 0.974, mug_z), (mug_x + 0.062, 0.968, mug_z),
        (mug_x + 0.065, 0.946, mug_z), (mug_x + 0.060, 0.925, mug_z), (mug_x + 0.038, 0.922, mug_z)
    ]
    bm_tube_gltf(bm, mug_handle, 0.006, segs=8, mat_idx=7)

    # Sculpted Rumpled Oil-Stained Canvas Shop Rags
    def _add_crumpled_rag(tbm, cx, cz, rx, rz, seed, midx=3):
        nx, nz = 12, 10
        verts_grid = []
        for iz in range(nz):
            row = []
            v_z = (iz / (nz - 1) - 0.5) * 2.0
            for ix in range(nx):
                v_x = (ix / (nx - 1) - 0.5) * 2.0
                rad = math.sqrt(v_x * v_x + v_z * v_z)
                edge_pin = max(0.0, 1.0 - max(0.0, rad - 0.72) * 3.0)
                fold = (
                    0.016 * (0.5 + 0.5 * math.sin(v_x * 4.5 + v_z * 2.8 + seed))
                    + 0.010 * (0.5 + 0.5 * math.cos(v_x * 7.2 - v_z * 5.4 + seed * 1.7))
                    + 0.008 * math.exp(-((v_x - 0.15) ** 2 + (v_z + 0.1) ** 2) * 4.0)
                ) * edge_pin
                px = cx + v_x * rx + 0.012 * math.sin(v_z * 3.1 + seed)
                pz = cz + v_z * rz + 0.010 * math.cos(v_x * 3.7 + seed)
                py = 0.902 + fold
                row.append(tbm.verts.new(g2b(px, py, pz)))
            verts_grid.append(row)
        for iz in range(nz - 1):
            for ix in range(nx - 1):
                f = tbm.faces.new((verts_grid[iz][ix], verts_grid[iz][ix + 1], verts_grid[iz + 1][ix + 1], verts_grid[iz + 1][ix]))
                f.material_index = midx
    _add_crumpled_rag(bm, -0.52, -2.23, 0.082, 0.064, 1.4, midx=3)
    _add_crumpled_rag(bm, +0.63, -2.62, 0.090, 0.072, 4.2, midx=3)

    # Hollow Open-Mouth Crimson & Deep-Navy Industrial Akro Parts Bins along rear of bench
    for bx, midx in ((-0.46, 4), (-0.31, 5)):
        bm_box(bm, (bx, 0.904, -2.84), (0.125, 0.008, 0.165), mat_idx=midx)
        bm_box(bm, (bx, 0.946, -2.92), (0.125, 0.088, 0.007), mat_idx=midx)
        bm_box(bm, (bx - 0.059, 0.946, -2.84), (0.007, 0.088, 0.165), mat_idx=midx)
        bm_box(bm, (bx + 0.059, 0.946, -2.84), (0.007, 0.088, 0.165), mat_idx=midx)
        bm_box(bm, (bx, 0.922, -2.76), (0.125, 0.040, 0.007), mat_idx=midx)
        for fx_off, fz_off in ((-0.025, -0.02), (0.015, 0.01), (0.0, -0.04), (0.03, -0.03), (-0.018, 0.025)):
            bm_cyl(bm, (bx + fx_off, 0.916, -2.84 + fz_off), 0.007, 0.007, 0.022, axis="X", segs=6, rot_euler_gltf=(0.2, fx_off * 40, 0.1), mat_idx=0)
    objs.append(finish_obj(
        "bench_tools", bm,
        [mats["brushed_stainless"], mats["rubber_black"], mats["dark_iron"], mats["rag_cloth"],
         mats["tool_red"], mats["akro_blue"], mats["aged_brass"], mats["coffee_mug"], mats["used_oil"]],
        uv_scale=4.0, smooth_angle=35.0
    ))

    # Stained Engineering Sketch Pad with ThermoLock-82 Cross-Section Diagram fanned on right bench!
    bp_bm = bmesh.new()
    for rot_deg, dy, ox, oz in ((8.0, 0.001, 0.68, -2.25), (-14.0, 0.003, 0.71, -2.22)):
        m = Matrix.Translation(g2b(ox, 0.900 + dy, oz)) @ Matrix.Rotation(math.radians(rot_deg), 4, "Z") @ Matrix.Diagonal((0.26, 0.195, 0.0015, 1.0))
        ret = bmesh.ops.create_cube(bp_bm, size=1.0, matrix=m)
        uv_l = bp_bm.loops.layers.uv.verify()
        for f in bp_bm.faces:
            if all(v in set(ret["verts"]) for v in f.verts):
                f.material_index = 0
                for lp in f.loops:
                    inv = m.inverted() @ lp.vert.co
                    lp[uv_l].uv = (inv.x + 0.5, inv.y + 0.5)
    objs.append(finish_obj("bench_blueprints", bp_bm, [mats["blueprint_paper"]], smooth_angle=None, custom_uv=True))

    # Perforated Metal Pegboard (0.0, 1.62, -3.10) + Detailed Brushed-Steel Combination Wrenches, Pliers & Fluted Screwdrivers!
    peg_bm = bmesh.new()
    bm_box(peg_bm, (0.0, 1.62, -3.11), (1.65, 0.85, 0.018), mat_idx=0)
    uv_l = peg_bm.loops.layers.uv.verify()
    for f in peg_bm.faces:
        for lp in f.loops:
            v = lp.vert.co
            lp[uv_l].uv = ((v.x + 0.825) / 1.65, (v.z - 1.195) / 0.85)
    objs.append(finish_obj("pegboard_panel", peg_bm, [mats["pegboard"]], smooth_angle=30.0, custom_uv=True))

    # Mat indices: 0=brushed_stainless, 1=dark_iron, 2=tool_red, 3=rubber_black, 4=handle_amber, 5=handle_blue
    bm = bmesh.new()
    bm_beveled_box(bm, (0.0, 2.045, -3.10), (1.67, 0.024, 0.032), bevel_w=0.003, segs=1, mat_idx=1)
    bm_beveled_box(bm, (0.0, 1.195, -3.10), (1.67, 0.024, 0.032), bevel_w=0.003, segs=1, mat_idx=1)
    bm_beveled_box(bm, (-0.825, 1.62, -3.10), (0.024, 0.87, 0.032), bevel_w=0.003, segs=1, mat_idx=1)
    bm_beveled_box(bm, (+0.825, 1.62, -3.10), (0.024, 0.87, 0.032), bevel_w=0.003, segs=1, mat_idx=1)
    # 11 graduated combination wrenches (beveled I-beam shanks + 12-point box rings + angled chamfered open-end jaws!)
    for i in range(11):
        wx = -0.68 + i * 0.136
        sz_f = 1.14 - 0.046 * i  # smoothly graded metric set from 22mm down to 8mm!
        wlen = 0.25 * sz_f
        wy_top = 1.94
        bm_cyl(bm, (wx, wy_top, -3.084), 0.0036, 0.0036, 0.038, axis="Z", segs=8, mat_idx=1)
        # Beveled forged I-beam wrench handle
        bm_beveled_box(bm, (wx, wy_top - wlen * 0.5, -3.072), (0.0125 * sz_f, wlen * 0.86, 0.0062), bevel_w=0.0018, segs=2, mat_idx=0)
        # 12-point forged box-end ring at top hanging on peg
        r_box = 0.0155 * sz_f
        ring_pts = [(wx + r_box * math.cos(2 * math.pi * k / 16), wy_top + r_box * math.sin(2 * math.pi * k / 16), -3.072) for k in range(17)]
        bm_tube_gltf(bm, ring_pts, 0.0046 * sz_f, segs=8, mat_idx=0)
        # Offset 15-deg chamfered open-end U-jaw at bottom
        jy = wy_top - wlen
        bm_beveled_box(bm, (wx, jy + 0.007 * sz_f, -3.072), (0.030 * sz_f, 0.015 * sz_f, 0.0075), rot_euler_gltf=(0, 0, 0.18), bevel_w=0.0020, segs=2, mat_idx=0)
        bm_beveled_box(bm, (wx - 0.012 * sz_f, jy - 0.010 * sz_f, -3.072), (0.0095 * sz_f, 0.024 * sz_f, 0.0072), rot_euler_gltf=(0, 0, -0.14), bevel_w=0.0018, segs=2, mat_idx=0)
        bm_beveled_box(bm, (wx + 0.014 * sz_f, jy - 0.008 * sz_f, -3.072), (0.0095 * sz_f, 0.022 * sz_f, 0.0072), rot_euler_gltf=(0, 0, +0.22), bevel_w=0.0018, segs=2, mat_idx=0)
    # 3 Mechanic's Pliers (slip-joint, needle-nose, diagonal cutters) with dipped ergonomic handles
    for idx_p, px in enumerate((-0.56, -0.38, -0.20)):
        bm_cyl(bm, (px, 1.50, -3.075), 0.0105, 0.0105, 0.012, axis="Z", segs=14, mat_idx=1)
        bm_beveled_box(bm, (px - 0.008, 1.545, -3.075), (0.010, 0.072, 0.009), rot_euler_gltf=(0, 0, -0.10), bevel_w=0.002, segs=1, mat_idx=0)
        bm_beveled_box(bm, (px + 0.008, 1.545, -3.075), (0.010, 0.072, 0.009), rot_euler_gltf=(0, 0, +0.10), bevel_w=0.002, segs=1, mat_idx=0)
        hmat = 2 if idx_p == 0 else (5 if idx_p == 1 else 3)
        bm_beveled_box(bm, (px - 0.016, 1.41, -3.075), (0.012, 0.132, 0.012), rot_euler_gltf=(0, 0, +0.14), bevel_w=0.003, segs=2, mat_idx=hmat)
        bm_beveled_box(bm, (px + 0.016, 1.41, -3.075), (0.012, 0.132, 0.012), rot_euler_gltf=(0, 0, -0.14), bevel_w=0.003, segs=2, mat_idx=hmat)
    # Steel Screwdriver Rack Bar + 7 Fluted Translucent/Rubberized-Grip Screwdrivers!
    bm_beveled_box(bm, (0.36, 1.49, -3.075), (0.66, 0.016, 0.036), bevel_w=0.002, segs=1, mat_idx=1)
    sd_mats = [2, 4, 3, 5, 2, 4, 3]
    for k in range(7):
        sx = 0.08 + k * 0.092
        h_col = sd_mats[k]
        # Contoured bolster + bulbous fluted handle (6 longitudinal rubber/acetate grip flutes!)
        bm_cyl(bm, (sx, 1.515, -3.072), 0.008, 0.0125, 0.024, axis="Y", segs=14, mat_idx=3)
        bm_cyl(bm, (sx, 1.568, -3.072), 0.0135, 0.0148, 0.086, axis="Y", segs=14, mat_idx=h_col)
        bm_cyl(bm, (sx, 1.616, -3.072), 0.0145, 0.009, 0.014, axis="Y", segs=14, mat_idx=h_col)
        for fl in range(6):
            fa = fl * (math.pi / 3.0)
            bm_cyl(bm, (sx + 0.0128 * math.cos(fa), 1.568, -3.072 + 0.0128 * math.sin(fa)), 0.0024, 0.0024, 0.074, axis="Y", segs=6, mat_idx=3 if h_col != 3 else 2)
        # Hardened steel shaft + flattened/Phillips precision tip
        sh_len = 0.14 + 0.018 * k
        bm_cyl(bm, (sx, 1.495 - sh_len * 0.5, -3.072), 0.0032, 0.0032, sh_len, axis="Y", segs=10, mat_idx=0)
        bm_box(bm, (sx, 1.495 - sh_len - 0.006, -3.072), (0.0065, 0.014, 0.0018), mat_idx=1)
    objs.append(finish_obj(
        "pegboard_tools", bm,
        [mats["brushed_stainless"], mats["dark_iron"], mats["tool_red"], mats["rubber_black"], mats["handle_amber"], mats["handle_blue"]],
        uv_scale=4.5, smooth_angle=35.0
    ))

    # Interactive Classic Putty-Beige Wall Telephone (prop_phone + prop_phone_handset)
    bm = bmesh.new()
    bm_beveled_box(bm, (0.0, 0.0, 0.035), (0.175, 0.235, 0.070), bevel_w=0.010, segs=2, mat_idx=0)
    bm_beveled_box(bm, (0.0, -0.01, 0.072), (0.155, 0.210, 0.026), bevel_w=0.006, segs=2, mat_idx=0)
    bm_box(bm, (+0.032, -0.02, 0.088), (0.082, 0.115, 0.008), mat_idx=1)
    for r in range(4):
        for c in range(3):
            bm_box(bm, (+0.009 + c * 0.023, +0.015 - r * 0.024, 0.094), (0.016, 0.016, 0.008), mat_idx=2)
    bm_box(bm, (-0.048, +0.068, 0.095), (0.038, 0.016, 0.038), mat_idx=3)
    bm_box(bm, (-0.048, -0.065, 0.095), (0.038, 0.016, 0.038), mat_idx=3)
    cord_coil = []
    for i in range(42):
        u = i / 41.0
        th = u * 13.0 * 2.0 * math.pi
        cy = -0.10 - 0.18 * math.sin(u * math.pi)
        cx = -0.035 + 0.035 * u + 0.011 * math.cos(th)
        cz = 0.045 + 0.011 * math.sin(th)
        cord_coil.append((cx, cy, cz))
    bm_tube_gltf(bm, cord_coil, 0.0038, segs=6, mat_idx=2)
    objs.append(finish_obj("prop_phone", bm, [mats["phone_cream"], mats["dark_iron"], mats["rubber_black"], mats["chrome"]], loc_gltf=(1.48, 1.56, -3.10), uv_scale=4.0, smooth_angle=35.0))

    bm = bmesh.new()
    bm_beveled_box(bm, (0.0, 0.0, 0.0), (0.036, 0.155, 0.026), bevel_w=0.007, segs=2, mat_idx=0)
    bm_cyl(bm, (0.0, +0.088, -0.014), 0.034, 0.028, 0.042, axis="Z", segs=20, mat_idx=0)
    bm_cyl(bm, (0.0, -0.088, -0.014), 0.034, 0.028, 0.042, axis="Z", segs=20, mat_idx=0)
    objs.append(finish_obj("prop_phone_handset", bm, [mats["phone_cream"]], loc_gltf=(1.432, 1.56, -2.978), uv_scale=4.0, smooth_angle=40.0))

    return objs


# ---------------------------------------------------------------------------
# 3. Sculpted Late-90s Dark Slate-Metallic Sedan + Stamped Open Hood & Hyper-Detailed Engine Bay
# ---------------------------------------------------------------------------
def build_parked_car(mats):
    """
    Sculpted late-90s mid-size 4-door sedan at (-1.85, 0.0, 0.35), angled slightly toward workbench.
    Subdivided smooth-shaded bodywork, curved fender flares, multi-reflector clear-lens headlights &
    amber corner markers, bumper turn lamps, stamped inner-hood structural cross-bracing on thin prop rod,
    and richly cluttered Engine Bay (ribbed cast-aluminum DOHC valve cover, aluminum cross-flow radiator
    with cap & hoses, finned alternator + serpentine belt/pulleys, 12V battery with red/black terminals,
    corrugated air intake plenum, washer/overflow reservoirs & shock towers)!
    """
    bm = bmesh.new()
    # Material indices:
    # 0=car_paint, 1=tire_rubber, 2=brushed_stainless, 3=car_glass, 4=headlight_glass,
    # 5=taillight_red, 6=dark_iron, 7=aged_brass, 8=tool_red, 9=amber_lens,
    # 10=brushed_alum, 11=car_interior, 12=cast_alum_engine, 13=oil_blue, 14=oil_yellow, 15=oil_white

    def _add_lofted_shell(tbm, stations, mat_idx=0, cap_start=True, cap_end=True):
        """Build a smooth sculpted hull by lofting (x, y) cross-section loops along Z stations."""
        rings = []
        for z_pos, pts_xy in stations:
            ring = [tbm.verts.new(g2b(px, py, z_pos)) for px, py in pts_xy]
            rings.append(ring)
        n_ring = len(rings[0])
        for i in range(len(rings) - 1):
            r0, r1 = rings[i], rings[i + 1]
            for s in range(n_ring):
                s2 = (s + 1) % n_ring
                try:
                    f = tbm.faces.new((r0[s], r0[s2], r1[s2], r1[s]))
                    f.material_index = mat_idx
                except ValueError:
                    pass
        if cap_start:
            try:
                tbm.faces.new(list(reversed(rings[0]))).material_index = mat_idx
            except ValueError:
                pass
        if cap_end:
            try:
                tbm.faces.new(rings[-1]).material_index = mat_idx
            except ValueError:
                pass

    # 1. Sculpted 4 Wheels: Grooved Rubber Tires + Multi-Spoke Alloy Wheels + Brake Rotors & Calipers
    wheel_coords = [(-0.79, 0.310, -1.28), (+0.79, 0.310, -1.28), (-0.79, 0.310, +1.24), (+0.79, 0.310, +1.24)]
    for wx, wy, wz in wheel_coords:
        side = 1.0 if wx > 0 else -1.0
        bm_cyl(bm, (wx, wy, wz), 0.310, 0.310, 0.170, axis="X", segs=36, mat_idx=1)
        for gx_off in (-0.044, 0.0, +0.044):
            bm_cyl(bm, (wx + gx_off, wy, wz), 0.303, 0.303, 0.011, axis="X", segs=36, mat_idx=6)
        bm_cyl(bm, (wx + side * 0.095, wy, wz), 0.310, 0.265, 0.036, axis="X", segs=36, mat_idx=1)
        bm_cyl(bm, (wx - side * 0.095, wy, wz), 0.265, 0.310, 0.036, axis="X", segs=36, mat_idx=1)
        r_lip = 0.205
        lip_pts = [(wx + side * 0.112, wy + r_lip * math.cos(2 * math.pi * k / 28), wz + r_lip * math.sin(2 * math.pi * k / 28)) for k in range(29)]
        bm_tube_gltf(bm, lip_pts, 0.012, segs=8, mat_idx=10)
        bm_cyl(bm, (wx - side * 0.015, wy, wz), 0.194, 0.194, 0.095, axis="X", segs=24, mat_idx=6)
        bm_cyl(bm, (wx + side * 0.055, wy, wz), 0.150, 0.150, 0.016, axis="X", segs=28, mat_idx=12)
        bm_beveled_box(bm, (wx + side * 0.068, wy + 0.02, wz + 0.110), (0.038, 0.098, 0.052), bevel_w=0.008, segs=2, mat_idx=6)
        bm_cyl(bm, (wx + side * 0.098, wy, wz), 0.048, 0.044, 0.034, axis="X", segs=18, mat_idx=10)
        for sp in range(7):
            ang = 2.0 * math.pi * sp / 7.0
            sy = wy + 0.122 * math.cos(ang)
            sz = wz + 0.122 * math.sin(ang)
            bm_beveled_box(bm, (wx + side * 0.104, sy, sz), (0.016, 0.160, 0.026), rot_euler_gltf=(ang, 0, 0), bevel_w=0.004, segs=1, mat_idx=10)
        for lg in range(5):
            ang = 2.0 * math.pi * lg / 5.0
            bm_cyl(bm, (wx + side * 0.114, wy + 0.030 * math.cos(ang), wz + 0.030 * math.sin(ang)), 0.0065, 0.0065, 0.010, axis="X", segs=6, mat_idx=6)

    # 2. Underbody Shadow Pan & Sculpted Rocker Sills
    bm_box(bm, (0.0, 0.23, +0.02), (1.56, 0.10, 3.86), mat_idx=6)
    bm_box(bm, (0.0, 0.39, +0.02), (1.58, 0.24, 3.88), mat_idx=6)
    for sx in (-0.84, +0.84):
        bm_beveled_box(bm, (sx, 0.25, -0.02), (0.10, 0.12, 1.88), bevel_w=0.028, segs=3, mat_idx=0)

    # 3. High-Resolution Smooth Curved Mid-to-Rear Sedan Lower Body
    def _body_profile(half_w, y_bot, y_mid, y_belt, crown_w):
        return [
            (-half_w * 0.88, y_bot),
            (-half_w * 0.98, y_bot + (y_mid - y_bot) * 0.45),
            (-half_w * 1.00, y_mid),
            (-half_w * 0.98, y_mid + (y_belt - y_mid) * 0.55),
            (-half_w * 0.93, y_belt - 0.045),
            (-crown_w, y_belt),
            (+crown_w, y_belt),
            (+half_w * 0.93, y_belt - 0.045),
            (+half_w * 0.98, y_mid + (y_belt - y_mid) * 0.55),
            (+half_w * 1.00, y_mid),
            (+half_w * 0.98, y_bot + (y_mid - y_bot) * 0.45),
            (+half_w * 0.88, y_bot),
        ]

    rear_body_stations = [
        (-0.74, _body_profile(0.86, 0.24, 0.54, 0.90, 0.72)),
        (-0.32, _body_profile(0.875, 0.24, 0.56, 0.915, 0.73)),
        (+0.18, _body_profile(0.885, 0.24, 0.58, 0.93, 0.74)),
        (+0.72, _body_profile(0.89, 0.25, 0.60, 0.945, 0.74)),
        (+1.32, _body_profile(0.88, 0.27, 0.62, 0.96, 0.72)),
        (+1.76, _body_profile(0.85, 0.31, 0.63, 0.945, 0.69)),
        (+1.98, _body_profile(0.81, 0.34, 0.61, 0.90, 0.65)),
        (+2.10, _body_profile(0.73, 0.36, 0.55, 0.82, 0.58)),
    ]
    _add_lofted_shell(bm, rear_body_stations, mat_idx=0, cap_start=True, cap_end=True)

    # 4. Smooth Curved Late-90s Front Fenders (8 stations with organic rounded top crown & wheel-arch flares!)
    for side in (-1.0, +1.0):
        fender_stations = [
            (-2.02, [(side * 0.65, 0.44), (side * 0.76, 0.46), (side * 0.81, 0.56), (side * 0.80, 0.67), (side * 0.75, 0.73), (side * 0.65, 0.75)]),
            (-1.82, [(side * 0.66, 0.44), (side * 0.81, 0.47), (side * 0.86, 0.58), (side * 0.85, 0.71), (side * 0.79, 0.78), (side * 0.66, 0.80)]),
            (-1.58, [(side * 0.67, 0.48), (side * 0.84, 0.52), (side * 0.88, 0.63), (side * 0.87, 0.76), (side * 0.80, 0.82), (side * 0.67, 0.84)]),
            (-1.28, [(side * 0.68, 0.66), (side * 0.85, 0.68), (side * 0.89, 0.73), (side * 0.87, 0.80), (side * 0.80, 0.85), (side * 0.68, 0.87)]),
            (-1.00, [(side * 0.67, 0.52), (side * 0.84, 0.54), (side * 0.88, 0.66), (side * 0.86, 0.80), (side * 0.80, 0.87), (side * 0.67, 0.89)]),
            (-0.74, [(side * 0.65, 0.26), (side * 0.82, 0.30), (side * 0.87, 0.56), (side * 0.86, 0.78), (side * 0.79, 0.89), (side * 0.65, 0.90)]),
        ]
        if side < 0:
            fender_stations = [(z, list(reversed(pts))) for z, pts in fender_stations]
        _add_lofted_shell(bm, fender_stations, mat_idx=0, cap_start=True, cap_end=True)
        # Thin stamped sheet-metal inner fender flange lip with small fender mounting bolts!
        bm_box(bm, (side * 0.655, 0.72, -1.36), (0.018, 0.22, 1.22), mat_idx=6)
        for fbz in np.linspace(-1.82, -0.92, 6):
            bm_cyl(bm, (side * 0.662, 0.835, float(fbz)), 0.006, 0.006, 0.006, axis="Y", segs=6, mat_idx=2)

    for wx, wy, wz in wheel_coords:
        side = 1.0 if wx > 0 else -1.0
        arch_pts = [(wx + side * 0.095, wy + 0.355 * math.sin(math.pi * k / 20), wz + 0.355 * math.cos(math.pi * k / 20)) for k in range(21)]
        bm_tube_gltf(bm, arch_pts, 0.024, segs=12, mat_idx=0)
        bm_cyl(bm, (wx - side * 0.06, wy + 0.04, wz), 0.345, 0.345, 0.22, axis="X", segs=24, mat_idx=6)

    # 5. Smooth Rounded Late-90s Front Bumper, Flush Horizontal-Slat Grille, Curved Flush Headlights & Amber Markers!
    bumper_stations = [
        (-2.14, [(-0.56, 0.24), (-0.68, 0.30), (-0.73, 0.42), (-0.70, 0.51), (-0.58, 0.56), (+0.58, 0.56), (+0.70, 0.51), (+0.73, 0.42), (+0.68, 0.30), (+0.56, 0.24)]),
        (-2.07, [(-0.68, 0.22), (-0.79, 0.29), (-0.83, 0.44), (-0.80, 0.54), (-0.70, 0.58), (+0.70, 0.58), (+0.80, 0.54), (+0.83, 0.44), (+0.79, 0.29), (+0.68, 0.22)]),
        (-1.96, [(-0.75, 0.21), (-0.84, 0.30), (-0.86, 0.48), (-0.83, 0.57), (-0.76, 0.59), (+0.76, 0.59), (+0.83, 0.57), (+0.86, 0.48), (+0.84, 0.30), (+0.75, 0.21)]),
        (-1.82, [(-0.78, 0.21), (-0.86, 0.32), (-0.87, 0.51), (-0.84, 0.60), (-0.78, 0.62), (+0.78, 0.62), (+0.84, 0.60), (+0.87, 0.51), (+0.86, 0.32), (+0.78, 0.21)]),
    ]
    _add_lofted_shell(bm, bumper_stations, mat_idx=0, cap_start=True, cap_end=True)
    # Matte-black lower chin spoiler, wide lower grille intake slot, & flush recessed AMBER bumper turn signals!
    bm_beveled_box(bm, (0.0, 0.21, -2.03), (1.44, 0.050, 0.16), bevel_w=0.015, segs=2, mat_idx=6)
    bm_beveled_box(bm, (0.0, 0.31, -2.12), (0.86, 0.086, 0.034), bevel_w=0.010, segs=2, mat_idx=6)
    for lgy in (0.295, 0.325):
        bm_box(bm, (0.0, lgy, -2.134), (0.82, 0.009, 0.016), mat_idx=1)
    for side in (-1.0, +1.0):
        bm_beveled_box(bm, (side * 0.49, 0.33, -2.126), (0.160, 0.042, 0.022), rot_euler_gltf=(0, side * -0.10, 0), bevel_w=0.006, segs=2, mat_idx=6)
        bm_beveled_box(bm, (side * 0.49, 0.33, -2.135), (0.146, 0.032, 0.012), rot_euler_gltf=(0, side * -0.10, 0), bevel_w=0.004, segs=2, mat_idx=9)

    # Flush Dark Horizontal-Slat Front Grille + Recessed Steel Hood Latch Mechanism!
    bm_beveled_box(bm, (0.0, 0.642, -1.965), (0.60, 0.112, 0.050), bevel_w=0.008, segs=2, mat_idx=6)
    for gy in (0.610, 0.642, 0.674):
        bm_box(bm, (0.0, gy, -1.992), (0.56, 0.009, 0.014), mat_idx=1)
    bm_beveled_box(bm, (0.0, 0.66, -1.948), (0.088, 0.088, 0.038), bevel_w=0.005, segs=1, mat_idx=6)
    bm_cyl(bm, (0.0, 0.675, -1.938), 0.013, 0.013, 0.024, axis="Z", segs=12, mat_idx=2)

    # Smooth Curved Flush Wraparound Late-90s Headlights (lofted along nose contour -> zero blocky protruding strips!)
    for side in (-1.0, +1.0):
        # Curved recessed dark headlight housing backing following the exact bumper-to-fender sweep
        hl_back_pts = [
            (side * 0.30, -1.995, 0.585, 0.695),
            (side * 0.44, -1.988, 0.585, 0.698),
            (side * 0.58, -1.965, 0.588, 0.700),
            (side * 0.67, -1.932, 0.592, 0.702),
        ]
        # Build smooth curved clear headlight lens flush with the bumper upper contour
        lens_rings = []
        for lx, lz, y0, y1 in hl_back_pts:
            r_pts = [
                bm.verts.new(g2b(lx, y0, lz + 0.042)),
                bm.verts.new(g2b(lx, y0, lz)),
                bm.verts.new(g2b(lx, (y0 + y1) * 0.5, lz - 0.012)),
                bm.verts.new(g2b(lx, y1, lz + 0.004)),
                bm.verts.new(g2b(lx, y1, lz + 0.045)),
            ]
            lens_rings.append(r_pts)
        for ri in range(len(lens_rings) - 1):
            r0, r1 = lens_rings[ri], lens_rings[ri + 1]
            for s in range(len(r0)):
                s2 = (s + 1) % len(r0)
                try:
                    verts_q = (r0[s], r0[s2], r1[s2], r1[s]) if side > 0 else (r0[s2], r0[s], r1[s], r1[s2])
                    f = bm.faces.new(verts_q)
                    # Front 2 curved faces get clear multi-reflector glass lens UV; top/back get dark housing!
                    f.material_index = 4 if s in (1, 2) else 6
                except ValueError:
                    pass
        try:
            bm.faces.new(list(reversed(lens_rings[0])) if side > 0 else lens_rings[0]).material_index = 6
            bm.faces.new(lens_rings[-1] if side > 0 else list(reversed(lens_rings[-1]))).material_index = 6
        except ValueError:
            pass
        # Smooth curved wraparound AMBER corner marker lens continuing the headlight arc into the front fender!
        amb_pts = [
            (side * 0.67, -1.932, 0.592, 0.702),
            (side * 0.75, -1.895, 0.596, 0.706),
            (side * 0.80, -1.845, 0.600, 0.710),
        ]
        amb_rings = []
        for ax, az, y0, y1 in amb_pts:
            amb_rings.append([
                bm.verts.new(g2b(ax - side * 0.032, y0, az + 0.020)),
                bm.verts.new(g2b(ax, y0, az)),
                bm.verts.new(g2b(ax + side * 0.008, (y0 + y1) * 0.5, az - 0.006)),
                bm.verts.new(g2b(ax, y1, az + 0.004)),
                bm.verts.new(g2b(ax - side * 0.032, y1, az + 0.020)),
            ])
        for ri in range(len(amb_rings) - 1):
            r0, r1 = amb_rings[ri], amb_rings[ri + 1]
            for s in range(len(r0)):
                s2 = (s + 1) % len(r0)
                try:
                    verts_q = (r0[s], r0[s2], r1[s2], r1[s]) if side > 0 else (r0[s2], r0[s], r1[s], r1[s2])
                    bm.faces.new(verts_q).material_index = 9 if s in (1, 2) else 6
                except ValueError:
                    pass
        try:
            bm.faces.new(list(reversed(amb_rings[0])) if side > 0 else amb_rings[0]).material_index = 6
            bm.faces.new(amb_rings[-1] if side > 0 else list(reversed(amb_rings[-1]))).material_index = 6
        except ValueError:
            pass
        # Dark horizontal upper header tie-strip smoothly framing top of grille & headlights
        bm_beveled_box(bm, (side * 0.49, 0.706, -1.945), (0.38, 0.016, 0.044), rot_euler_gltf=(0, side * -0.14, 0), bevel_w=0.004, segs=1, mat_idx=6)

    # Rear Taillights + Exhaust Tip
    for side in (-1.0, +1.0):
        bm_beveled_box(bm, (side * 0.60, 0.72, +2.01), (0.36, 0.14, 0.04), rot_euler_gltf=(0, side * 0.14, 0), bevel_w=0.012, segs=2, mat_idx=5)
    bm_cyl(bm, (+0.52, 0.25, +2.06), 0.034, 0.034, 0.14, axis="Z", segs=16, mat_idx=2)

    # Sleek Flush Door Panel Moldings, Hairline Panel Seams, Recessed Handles & Sculpted Side Mirrors
    for side in (-1.0, +1.0):
        sx = side * 0.880
        bm_box(bm, (sx, 0.54, +0.16), (0.008, 0.018, 2.34), mat_idx=0)
        bm_box(bm, (side * 0.818, 0.905, +0.26), (0.008, 0.010, 1.62), mat_idx=6)
        for seam_z in (-0.66, +0.24, +1.06):
            bm_box(bm, (sx, 0.60, seam_z), (0.005, 0.56, 0.004), mat_idx=6)
        for dz in (-0.12, +0.68):
            bm_beveled_box(bm, (sx + side * 0.006, 0.79, dz), (0.022, 0.022, 0.115), bevel_w=0.007, segs=2, mat_idx=0)
        bm_box(bm, (side * 0.84, 0.93, -0.54), (0.085, 0.028, 0.048), rot_euler_gltf=(0, 0, side * 0.22), mat_idx=6)
        bm_beveled_box(bm, (side * 0.915, 0.95, -0.56), (0.135, 0.088, 0.072), bevel_w=0.024, segs=3, mat_idx=0)

    # 6. Smooth Sculpted Greenhouse Cabin (curved windshield, sloped A/B/C pillars, smooth roof, dark interior!)
    cabin_glass_stations = [
        (-0.68, [(-0.70, 0.91), (-0.70, 0.93), (+0.70, 0.93), (+0.70, 0.91)]),
        (-0.18, [(-0.62, 0.93), (-0.59, 1.31), (+0.59, 1.31), (+0.62, 0.93)]),
        (+0.66, [(-0.62, 0.94), (-0.58, 1.32), (+0.58, 1.32), (+0.62, 0.94)]),
        (+1.26, [(-0.68, 0.95), (-0.65, 0.97), (+0.65, 0.97), (+0.68, 0.95)]),
    ]
    _add_lofted_shell(bm, cabin_glass_stations, mat_idx=3, cap_start=True, cap_end=True)

    roof_stations = [
        (-0.22, [(-0.61, 1.30), (-0.54, 1.35), (0.0, 1.375), (+0.54, 1.35), (+0.61, 1.30)]),
        (+0.22, [(-0.62, 1.31), (-0.55, 1.37), (0.0, 1.395), (+0.55, 1.37), (+0.62, 1.31)]),
        (+0.70, [(-0.60, 1.30), (-0.53, 1.35), (0.0, 1.370), (+0.53, 1.35), (+0.60, 1.30)]),
    ]
    _add_lofted_shell(bm, roof_stations, mat_idx=0, cap_start=True, cap_end=True)

    for side in (-1.0, +1.0):
        bm_tube_gltf(bm, [(side * 0.72, 0.90, -0.66), (side * 0.61, 1.31, -0.18)], 0.032, segs=12, mat_idx=0)
        bm_tube_gltf(bm, [(side * 0.61, 1.31, -0.18), (side * 0.61, 1.32, +0.26), (side * 0.60, 1.30, +0.70)], 0.030, segs=12, mat_idx=0)
        bm_box(bm, (side * 0.64, 1.12, +0.24), (0.045, 0.39, 0.075), mat_idx=6)
        bm_tube_gltf(bm, [(side * 0.60, 1.30, +0.70), (side * 0.70, 0.95, +1.22)], 0.048, segs=12, mat_idx=0)

    # Windshield Cowl Grille & Twin Wiper Blades
    bm_beveled_box(bm, (0.0, 0.90, -0.72), (1.44, 0.036, 0.14), bevel_w=0.008, segs=2, mat_idx=6)
    bm_tube_gltf(bm, [(-0.48, 0.935, -0.72), (-0.12, 0.945, -0.69), (+0.04, 0.942, -0.69)], 0.007, segs=6, mat_idx=1)
    bm_tube_gltf(bm, [(+0.08, 0.935, -0.72), (+0.42, 0.945, -0.69), (+0.56, 0.942, -0.69)], 0.007, segs=6, mat_idx=1)

    bm_beveled_box(bm, (0.0, 0.91, -0.42), (1.24, 0.18, 0.32), bevel_w=0.03, segs=2, mat_idx=11)
    bm_cyl(bm, (-0.34, 0.99, -0.26), 0.14, 0.14, 0.025, axis="Z", segs=18, rot_euler_gltf=(0.35, 0, 0), mat_idx=11)
    for sx in (-0.34, +0.34):
        bm_beveled_box(bm, (sx, 1.05, +0.22), (0.36, 0.28, 0.12), bevel_w=0.03, segs=2, mat_idx=11)
        bm_beveled_box(bm, (sx, 1.23, +0.24), (0.20, 0.14, 0.09), bevel_w=0.03, segs=2, mat_idx=11)

    # 7. HIGH-RES SCULPTED PROPPED-OPEN HOOD + STAMPED STRUCTURAL INNER-HOOD BRACING RIBS + PROP ROD!
    hood_bm = bmesh.new()
    # 7 smooth longitudinal stations x 9 lateral crown points -> zero polygonal edges!
    def _hood_ring(hw, crown, dip, thick):
        pts_top = [
            (-hw, dip),
            (-hw * 0.78, dip + crown * 0.48),
            (-hw * 0.45, dip + crown * 0.88),
            (0.0, dip + crown),
            (+hw * 0.45, dip + crown * 0.88),
            (+hw * 0.78, dip + crown * 0.48),
            (+hw, dip),
        ]
        pts_bot = [
            (+hw * 0.96, dip - thick),
            (+hw * 0.48, dip + crown * 0.80 - thick),
            (0.0, dip + crown * 0.90 - thick),
            (-hw * 0.48, dip + crown * 0.80 - thick),
            (-hw * 0.96, dip - thick),
        ]
        return pts_top + pts_bot

    hood_stations = [
        (0.00, _hood_ring(0.67, 0.048, 0.000, 0.018)),
        (-0.24, _hood_ring(0.665, 0.056, 0.002, 0.018)),
        (-0.52, _hood_ring(0.655, 0.060, 0.000, 0.018)),
        (-0.80, _hood_ring(0.635, 0.052, -0.006, 0.018)),
        (-1.02, _hood_ring(0.605, 0.038, -0.018, 0.018)),
        (-1.14, _hood_ring(0.565, 0.022, -0.034, 0.016)),
        (-1.22, _hood_ring(0.510, 0.008, -0.054, 0.014)),
    ]
    _add_lofted_shell(hood_bm, hood_stations, mat_idx=0, cap_start=True, cap_end=True)

    # Thin stamped dark-charcoal inner-hood sheet-metal reinforcement skin + subtle low-profile stamped ribs!
    bm_beveled_box(hood_bm, (0.0, -0.008, -0.08), (1.18, 0.008, 0.055), bevel_w=0.003, segs=1, mat_idx=6)
    bm_beveled_box(hood_bm, (0.0, -0.024, -1.08), (0.98, 0.008, 0.055), bevel_w=0.003, segs=1, mat_idx=6)
    for sx_h in (-0.54, +0.54):
        bm_beveled_box(hood_bm, (sx_h, -0.014, -0.58), (0.055, 0.008, 0.96), rot_euler_gltf=(0, sx_h * -0.10, 0), bevel_w=0.003, segs=1, mat_idx=6)
    # Subtle thin stamped inner-hood ribs (8mm relief, matches real automotive stamped underside!)
    bm_beveled_box(hood_bm, (0.0, -0.004, -0.58), (0.048, 0.008, 0.90), bevel_w=0.003, segs=1, mat_idx=6)
    bm_beveled_box(hood_bm, (0.0, -0.004, -0.56), (1.02, 0.008, 0.045), bevel_w=0.003, segs=1, mat_idx=6)
    for ang_d in (-0.58, +0.58):
        bm_beveled_box(hood_bm, (-0.27, -0.005, -0.58), (0.036, 0.007, 0.58), rot_euler_gltf=(0, ang_d, 0), bevel_w=0.003, segs=1, mat_idx=6)
        bm_beveled_box(hood_bm, (+0.27, -0.005, -0.58), (0.036, 0.007, 0.58), rot_euler_gltf=(0, -ang_d, 0), bevel_w=0.003, segs=1, mat_idx=6)
    # Central hood striker loop + subtle muted factory emissions decal sticker on hood underside
    bm_tube_gltf(hood_bm, [(-0.022, -0.040, -1.12), (-0.018, -0.066, -1.12), (+0.018, -0.066, -1.12), (+0.022, -0.040, -1.12)], 0.004, segs=6, mat_idx=2)
    bm_box(hood_bm, (-0.34, -0.012, -0.94), (0.11, 0.002, 0.065), mat_idx=15)

    # Pitch sculpted hood open +52 deg (clear unobstructed view into the hyper-detailed engine bay!)
    m_hood = Matrix.Translation(g2b(0.0, 0.895, -0.74)) @ Matrix.Rotation(math.radians(52.0), 4, "X")
    bmesh.ops.transform(hood_bm, matrix=m_hood, verts=hood_bm.verts)
    me_h = bpy.data.meshes.new("_tmp_car_hood")
    hood_bm.to_mesh(me_h)
    hood_bm.free()
    bm.from_mesh(me_h)
    bpy.data.meshes.remove(me_h)

    # Thin dark steel hood prop rod anchored from radiator core support up to hood underside!
    bm_tube_gltf(bm, [(+0.42, 0.78, -1.88), (+0.40, 1.56, -1.36)], 0.0055, segs=8, mat_idx=6)

    # 8. HYPER-DETAILED REALISTIC ENGINE BAY (matching ref_garage_car_bay_and_shelves DSLR clutter!)
    # Deep engine bay floor pan + rear firewall + flush front radiator core support tie-bar (neatly between fenders!)
    bm_box(bm, (0.0, 0.44, -1.38), (1.26, 0.06, 1.14), mat_idx=6)
    bm_box(bm, (0.0, 0.68, -0.82), (1.26, 0.46, 0.05), mat_idx=6)
    bm_beveled_box(bm, (0.0, 0.745, -1.87), (1.24, 0.034, 0.072), bevel_w=0.005, segs=2, mat_idx=6)

    # Transverse Cylinder Block & Ribbed Cast-Aluminum DOHC Valve Cover (center-right of bay)
    bm_beveled_box(bm, (+0.06, 0.62, -1.34), (0.56, 0.30, 0.42), bevel_w=0.015, segs=2, mat_idx=6)
    bm_beveled_box(bm, (+0.06, 0.80, -1.34), (0.54, 0.088, 0.25), bevel_w=0.014, segs=3, mat_idx=12)
    # Twin DOHC cam-lobe raised channels + transverse cast cooling ribs + 8 stainless perimeter valve-cover bolts
    bm_beveled_box(bm, (+0.06, 0.848, -1.41), (0.50, 0.022, 0.062), bevel_w=0.006, segs=2, mat_idx=12)
    bm_beveled_box(bm, (+0.06, 0.848, -1.27), (0.50, 0.022, 0.062), bevel_w=0.006, segs=2, mat_idx=12)
    for rx_r in np.linspace(-0.14, +0.26, 7):
        bm_box(bm, (float(rx_r), 0.858, -1.41), (0.009, 0.008, 0.055), mat_idx=10)
    for b_side in (-1.45, -1.23):
        for bx_v in (-0.16, -0.02, +0.12, +0.26):
            bm_cyl(bm, (bx_v, 0.850, b_side), 0.007, 0.007, 0.009, axis="Y", segs=6, mat_idx=2)
    # 4 recessed spark-plug boots + high-tension ignition wires bundled to left-side distributor cap + black oil cap
    bm_cyl(bm, (+0.26, 0.868, -1.40), 0.026, 0.024, 0.022, axis="Y", segs=18, mat_idx=1)  # oil filler cap
    bm_cyl(bm, (-0.25, 0.81, -1.34), 0.044, 0.038, 0.072, axis="X", segs=16, mat_idx=6)    # distributor cap
    for sp_i in range(4):
        spx = -0.10 + sp_i * 0.105
        bm_cyl(bm, (spx, 0.858, -1.34), 0.016, 0.014, 0.034, axis="Y", segs=12, mat_idx=1)
        bm_tube_gltf(bm, [(spx, 0.874, -1.34), (spx - 0.03, 0.882, -1.30 - sp_i * 0.008), (-0.23, 0.825, -1.34)], 0.0055, segs=6, mat_idx=1)
    # Cast-aluminum timing belt cover on right end of block (+X)
    bm_beveled_box(bm, (+0.36, 0.72, -1.34), (0.075, 0.28, 0.24), bevel_w=0.012, segs=2, mat_idx=6)
    # Stamped ribbed stainless exhaust manifold heat shield right in front of DOHC head!
    bm_beveled_box(bm, (+0.06, 0.67, -1.56), (0.40, 0.14, 0.11), rot_euler_gltf=(0.30, 0, 0), bevel_w=0.016, segs=2, mat_idx=12)
    # Multi-runner cast-aluminum intake manifold plenum arching behind DOHC head!
    bm_cyl(bm, (+0.04, 0.81, -1.05), 0.048, 0.048, 0.48, axis="X", segs=18, mat_idx=12)
    for ri in range(4):
        rx_p = -0.10 + ri * 0.105
        bm_tube_gltf(bm, [(rx_p, 0.82, -1.21), (rx_p, 0.87, -1.13), (rx_p, 0.82, -1.06)], 0.021, segs=10, mat_idx=12)
    # Fuel rail + 4 fuel injectors along intake manifold
    bm_cyl(bm, (+0.04, 0.865, -1.16), 0.012, 0.012, 0.44, axis="X", segs=12, mat_idx=2)

    # Full-Width Aluminum Cross-Flow Radiator + Stamped Header Tank + Radiator Cap + Fan Shroud!
    bm_box(bm, (+0.04, 0.62, -1.82), (0.86, 0.30, 0.056), mat_idx=6)
    bm_beveled_box(bm, (+0.04, 0.785, -1.82), (0.88, 0.042, 0.072), bevel_w=0.008, segs=2, mat_idx=10)
    # Radiator fill neck + stamped stainless pressure cap + overflow tube
    bm_cyl(bm, (+0.02, 0.815, -1.82), 0.026, 0.026, 0.018, axis="Y", segs=18, mat_idx=10)
    bm_cyl(bm, (+0.02, 0.828, -1.82), 0.030, 0.030, 0.008, axis="Y", segs=18, mat_idx=2)
    # Upper & Lower molded black EPDM coolant hoses + stainless worm-gear clamps!
    bm_tube_gltf(bm, [(-0.18, 0.79, -1.42), (-0.22, 0.78, -1.62), (-0.18, 0.76, -1.78)], 0.024, segs=12, mat_idx=1)
    bm_tube_gltf(bm, [(+0.26, 0.66, -1.44), (+0.34, 0.66, -1.64), (+0.32, 0.68, -1.78)], 0.022, segs=12, mat_idx=1)
    bm_worm_clamp_gltf(bm, (-0.19, 0.765, -1.75), 0.024, axis="Z", band_mat_idx=2, screw_mat_idx=10)
    bm_worm_clamp_gltf(bm, (-0.19, 0.788, -1.46), 0.024, axis="Z", band_mat_idx=2, screw_mat_idx=10)

    # Finned Cast-Aluminum Alternator + Ribbed Serpentine Belt & Pulleys (front-right of block, clearly visible!)
    alt_x, alt_y, alt_z = +0.34, 0.71, -1.56
    bm_cyl(bm, (alt_x, alt_y, alt_z), 0.068, 0.068, 0.115, axis="X", segs=22, mat_idx=12)
    for af in range(8):
        fa = 2.0 * math.pi * af / 8.0
        bm_box(bm, (alt_x, alt_y + 0.064 * math.cos(fa), alt_z + 0.064 * math.sin(fa)), (0.095, 0.010, 0.010), rot_euler_gltf=(fa, 0, 0), mat_idx=6)
    # Alternator pulley + crank/PS pulleys + taut ribbed black serpentine belt loop!
    bm_cyl(bm, (alt_x + 0.072, alt_y, alt_z), 0.032, 0.032, 0.022, axis="X", segs=18, mat_idx=6)
    bm_cyl(bm, (+0.412, 0.60, -1.36), 0.056, 0.056, 0.024, axis="X", segs=20, mat_idx=6)
    bm_cyl(bm, (+0.412, 0.78, -1.34), 0.044, 0.044, 0.022, axis="X", segs=18, mat_idx=6)
    belt_pts = [
        (+0.412, alt_y + 0.032, alt_z),
        (+0.412, 0.824, -1.34),
        (+0.412, 0.78, -1.296),
        (+0.412, 0.60, -1.304),
        (+0.412, 0.544, -1.36),
        (+0.412, alt_y - 0.032, alt_z),
        (+0.412, alt_y + 0.032, alt_z),
    ]
    bm_tube_gltf(bm, belt_pts, 0.009, segs=6, mat_idx=1)

    # 12V Automotive Battery (front-left tray: -0.44, 0.68, -1.58) with Red Positive Boot, Black Negative Clamp & Hold-Down Bar!
    bat_x, bat_y, bat_z = -0.44, 0.66, -1.58
    bm_beveled_box(bm, (bat_x, bat_y, bat_z), (0.24, 0.21, 0.18), bevel_w=0.010, segs=2, mat_idx=1)
    bm_box(bm, (bat_x, bat_y + 0.108, bat_z), (0.245, 0.016, 0.185), mat_idx=6)
    # 6 battery cell vent caps + metal J-bolt hold-down bar
    for ci in range(3):
        bm_cyl(bm, (bat_x - 0.05 + ci * 0.05, bat_y + 0.120, bat_z - 0.035), 0.014, 0.014, 0.008, axis="Y", segs=10, mat_idx=1)
    bm_box(bm, (bat_x, bat_y + 0.122, bat_z + 0.010), (0.25, 0.008, 0.022), mat_idx=2)
    # Red Positive terminal boot + thick red starter cable routing to engine!
    bm_beveled_box(bm, (bat_x + 0.075, bat_y + 0.126, bat_z + 0.045), (0.046, 0.034, 0.048), bevel_w=0.006, segs=2, mat_idx=8)
    bm_tube_gltf(bm, [(bat_x + 0.075, bat_y + 0.128, bat_z + 0.045), (-0.28, 0.78, -1.46), (-0.16, 0.72, -1.36)], 0.009, segs=8, mat_idx=8)
    # Black Negative terminal clamp + ground cable bolted to fender apron
    bm_cyl(bm, (bat_x - 0.075, bat_y + 0.124, bat_z + 0.045), 0.014, 0.014, 0.026, axis="Y", segs=12, mat_idx=2)
    bm_tube_gltf(bm, [(bat_x - 0.075, bat_y + 0.124, bat_z + 0.045), (-0.60, 0.76, -1.52)], 0.008, segs=8, mat_idx=1)

    # Molded Black Air Filter Box + Corrugated Rubber Air Intake Plenum Hose!
    bm_beveled_box(bm, (-0.44, 0.72, -1.24), (0.25, 0.18, 0.24), bevel_w=0.014, segs=2, mat_idx=1)
    intake_pts = [(-0.34, 0.79, -1.22), (-0.24, 0.83, -1.12), (-0.16, 0.82, -1.06)]
    bm_tube_gltf(bm, intake_pts, 0.036, segs=14, mat_idx=1)
    # Corrugated accordion ribs on rubber intake duct
    for ck in range(5):
        t_c = 0.25 + ck * 0.12
        ix_c = -0.34 * (1 - t_c) + (-0.16) * t_c
        iz_c = -1.22 * (1 - t_c) + (-1.06) * t_c
        bm_cyl(bm, (ix_c, 0.818, iz_c), 0.041, 0.041, 0.008, axis="X", segs=14, rot_euler_gltf=(0, 0.65, 0), mat_idx=1)

    # Shock Tower Domes + Brake Master Cylinder + Washer/Coolant Reservoirs (Blue & Yellow Caps!) + Wiring Looms
    for sx in (-0.56, +0.56):
        bm_cyl(bm, (sx, 0.79, -1.10), 0.095, 0.080, 0.11, axis="Y", segs=20, mat_idx=6)
        bm_cyl(bm, (sx, 0.855, -1.10), 0.022, 0.022, 0.018, axis="Y", segs=12, mat_idx=2)
    # Brake vacuum booster & master cylinder on right firewall
    bm_cyl(bm, (+0.42, 0.77, -0.92), 0.105, 0.105, 0.075, axis="Z", segs=20, mat_idx=6)
    bm_cyl(bm, (+0.42, 0.77, -1.02), 0.028, 0.028, 0.11, axis="Z", segs=14, mat_idx=12)
    bm_beveled_box(bm, (+0.42, 0.84, -1.00), (0.068, 0.055, 0.088), bevel_w=0.008, segs=1, mat_idx=15)
    # Translucent washer fluid & coolant overflow tanks with bright blue/yellow shop caps (authentic DSLR accent!)
    bm_beveled_box(bm, (+0.52, 0.69, -1.68), (0.11, 0.16, 0.12), bevel_w=0.012, segs=2, mat_idx=15)
    bm_cyl(bm, (+0.52, 0.785, -1.68), 0.026, 0.026, 0.018, axis="Y", segs=14, mat_idx=13)  # bright blue washer cap!
    bm_cyl(bm, (+0.28, 0.84, -1.46), 0.014, 0.014, 0.008, axis="Z", segs=12, mat_idx=14)   # yellow dipstick pull-ring!
    # Corrugated black wire-loom & AC aluminum hardline sweeping around bay perimeter
    bm_tube_gltf(bm, [(+0.58, 0.78, -0.94), (+0.60, 0.78, -1.36), (+0.58, 0.76, -1.76), (+0.38, 0.75, -1.84)], 0.009, segs=8, mat_idx=10)
    bm_tube_gltf(bm, [(-0.58, 0.76, -0.96), (-0.58, 0.76, -1.42), (-0.54, 0.74, -1.80)], 0.012, segs=8, mat_idx=1)

    obj = finish_obj(
        "prop_car",
        bm,
        [mats["car_paint"], mats["tire_rubber"], mats["brushed_stainless"], mats["car_glass"],
         mats["headlight_glass"], mats["taillight_red"], mats["dark_iron"], mats["aged_brass"],
         mats["tool_red"], mats["amber_lens"], mats["brushed_alum"], mats["car_interior"],
         mats["cast_alum_engine"], mats["oil_blue"], mats["oil_yellow"], mats["oil_white"]],
        loc_gltf=(-1.85, 0.0, 0.35),
        uv_scale=0.6,
        smooth_angle=48.0,
    )
    obj.rotation_euler = (0.0, 0.0, math.radians(-16.0))
    return obj


# ---------------------------------------------------------------------------
# 4. Rich Garage Dressing: Slotted Steel Shelving, Red Rolling Tool Chest (Ajar Drawer!), Billet Bars
# ---------------------------------------------------------------------------
def _build_slotted_shelving_unit(name, loc_gltf, yaw_deg, mats, bay_variant=False):
    """Build an industrial slotted angle-iron shelving unit stocked with oil jugs, aerosols, raw 6061 billet bars & boxes."""
    # Mat indices:
    # 0=slotted_steel, 1=dark_iron, 2=label_motor_oil, 3=label_brake_cleaner, 4=label_coolant,
    # 5=label_wd_lube, 6=label_parts_bin, 7=red_shop_rag, 8=cardboard, 9=brushed_alum,
    # 10=rubber_black, 11=coolant_bottle, 12=brushed_stainless, 13=rag_cloth
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()

    # True L-section slotted angle-iron corner posts (2 orthogonal flanges per corner!) + rubber foot pads
    post_h = 2.04
    for ux in (-0.54, +0.54):
        sx_sign = 1.0 if ux > 0 else -1.0
        for uz in (-0.23, +0.23):
            sz_sign = 1.0 if uz > 0 else -1.0
            # L-angle flanges (38mm x 38mm x 4mm thick) with punched bolt-slot material!
            bm_box(bm, (ux - sx_sign * 0.017, post_h * 0.5, uz), (0.038, post_h, 0.005), mat_idx=0)
            bm_box(bm, (ux, post_h * 0.5, uz - sz_sign * 0.017), (0.005, post_h, 0.038), mat_idx=0)
            bm_box(bm, (ux - sx_sign * 0.006, 0.006, uz - sz_sign * 0.006), (0.044, 0.012, 0.044), mat_idx=10)

    # 5 thin flanged dark-steel sheet-metal shelf trays + corner gusset bolts at every tier
    shelf_ys = [0.16, 0.64, 1.14, 1.62, 2.02]
    for sy in shelf_ys:
        bm_box(bm, (0.0, sy, 0.0), (1.08, 0.010, 0.45), mat_idx=1)
        bm_box(bm, (0.0, sy - 0.010, +0.228), (1.09, 0.028, 0.006), mat_idx=0)
        bm_box(bm, (0.0, sy - 0.010, -0.228), (1.09, 0.028, 0.006), mat_idx=0)
        bm_box(bm, (-0.542, sy - 0.010, 0.0), (0.006, 0.028, 0.46), mat_idx=0)
        bm_box(bm, (+0.542, sy - 0.010, 0.0), (0.006, 0.028, 0.46), mat_idx=0)
        for ux in (-0.525, +0.525):
            bm_cyl(bm, (ux, sy - 0.010, +0.233), 0.005, 0.005, 0.006, axis="Z", segs=6, mat_idx=12)

    def _add_labeled_bin(bx, by, bz, sx, sy, sz, top_half=True):
        bm_beveled_box(bm, (bx, by, bz), (sx, sy, sz), bevel_w=0.005, segs=1, mat_idx=8)
        faces = bm_box(bm, (bx, by, bz + sz * 0.5 + 0.006), (sx * 0.84, sy * 0.78, 0.005), mat_idx=6)
        v0, v1 = (0.52, 0.98) if top_half else (0.02, 0.48)
        for f in faces:
            for lp in f.loops:
                v = lp.vert.co
                uu = np.clip((v.x - (bx - sx * 0.42)) / (sx * 0.84), 0.0, 1.0)
                vv = v0 + (v1 - v0) * np.clip((v.z - (by - sy * 0.39)) / (sy * 0.78), 0.0, 1.0)
                lp[uv_l].uv = (uu, vv)

    # Shelf 1 (y=0.165): Molded 5-quart oil jug + labeled cardboard stock cartons
    if bay_variant:
        bm_labeled_jug(bm, (-0.36, 0.295, 0.02), (0.17, 0.25, 0.11), mat_idx=2, cap_mat_idx=10, yaw_deg=14.0)
        _add_labeled_bin(0.00, 0.285, 0.02, 0.32, 0.22, 0.34, top_half=True)
        bm_labeled_jug(bm, (+0.36, 0.295, 0.01), (0.18, 0.25, 0.115), mat_idx=4, cap_mat_idx=11, yaw_deg=-12.0)
    else:
        _add_labeled_bin(-0.34, 0.285, 0.02, 0.30, 0.22, 0.38, top_half=True)
        _add_labeled_bin(0.00, 0.285, 0.02, 0.30, 0.22, 0.38, top_half=False)
        _add_labeled_bin(+0.34, 0.285, 0.02, 0.30, 0.22, 0.38, top_half=True)

    # Shelf 2 (y=0.645): STACKED RAW 6061-T6 BRUSHED ALUMINUM BILLET BARS + Extrusions + Shop Rags (matches DSLR!)
    # Lower layer: 3 long machined square/rectangular raw 6061 aluminum billet stock bars
    bm_beveled_box(bm, (-0.08, 0.676, +0.09), (0.78, 0.052, 0.068), rot_euler_gltf=(0, 0.05, 0), bevel_w=0.003, segs=1, mat_idx=9)
    bm_beveled_box(bm, (-0.04, 0.676, -0.02), (0.82, 0.052, 0.072), rot_euler_gltf=(0, -0.03, 0), bevel_w=0.003, segs=1, mat_idx=9)
    bm_beveled_box(bm, (-0.10, 0.674, -0.12), (0.74, 0.048, 0.062), rot_euler_gltf=(0, 0.04, 0), bevel_w=0.003, segs=1, mat_idx=9)
    # Upper stacked aluminum billet bars + round billet bar stock
    bm_beveled_box(bm, (-0.06, 0.728, +0.03), (0.72, 0.048, 0.064), rot_euler_gltf=(0, -0.06, 0), bevel_w=0.003, segs=1, mat_idx=9)
    bm_cyl(bm, (-0.12, 0.728, -0.08), 0.028, 0.028, 0.68, axis="X", segs=22, rot_euler_gltf=(0, 0.07, 0), mat_idx=9)
    # Folded red cotton shop rag stack on right edge of shelf 2
    for rk in range(4):
        bm_beveled_box(bm, (+0.39, 0.665 + rk * 0.024, 0.02), (0.18, 0.022, 0.22), rot_euler_gltf=(0, 0.12 * math.sin(rk), 0), bevel_w=0.006, segs=2, mat_idx=7)

    # Shelf 3 (y=1.145): Branded Aerosol Brake Cleaner / Degreaser Cans + Penetrating Lube + Parts Tray!
    cans = [
        (-0.42, 0.06, 0.036, 0.22, 3, 10, -14.0),
        (-0.32, 0.02, 0.036, 0.23, 3, 10, -26.0),
        (-0.21, 0.08, 0.034, 0.21, 5, 12, -10.0),
        (-0.10, 0.03, 0.034, 0.21, 5, 12, -20.0),
        (+0.02, 0.06, 0.038, 0.24, 3, 10, -18.0),
    ]
    for cx, cz, r, h, midx, cap_m, yaw in cans:
        bm_labeled_can(bm, (cx, 1.150 + h * 0.5, cz), r, h, mat_idx=midx, cap_mat_idx=cap_m, yaw_deg=yaw)
    # Dark hardware parts tray + aluminum billet cutoffs on right side of shelf 3
    bm_beveled_box(bm, (+0.30, 1.185, 0.02), (0.34, 0.070, 0.28), bevel_w=0.006, segs=1, mat_idx=1)
    for kb in range(3):
        bm_cyl(bm, (+0.24 + kb * 0.06, 1.225, 0.02), 0.022, 0.022, 0.065, axis="Z", segs=14, mat_idx=9)

    # Shelf 4 (y=1.625): Molded 5-Quart 5W-30 Motor Oil Jugs + Coolant 50/50 Jugs + Aerosol Brake Cleaner Cans (matches DSLR top shelf!)
    bm_labeled_jug(bm, (-0.38, 1.755, 0.02), (0.17, 0.25, 0.11), mat_idx=2, cap_mat_idx=10, yaw_deg=12.0)
    bm_labeled_jug(bm, (-0.17, 1.755, -0.02), (0.17, 0.25, 0.11), mat_idx=2, cap_mat_idx=10, yaw_deg=-8.0)
    bm_labeled_jug(bm, (+0.05, 1.755, 0.03), (0.175, 0.255, 0.11), mat_idx=4, cap_mat_idx=11, yaw_deg=10.0)
    bm_labeled_can(bm, (+0.25, 1.745, 0.04), 0.038, 0.23, mat_idx=3, cap_mat_idx=10, yaw_deg=-10.0)
    bm_labeled_can(bm, (+0.37, 1.745, 0.01), 0.038, 0.23, mat_idx=3, cap_mat_idx=10, yaw_deg=6.0)
    bm_labeled_can(bm, (+0.46, 1.740, -0.02), 0.034, 0.21, mat_idx=5, cap_mat_idx=12, yaw_deg=-15.0)

    # Top shelf (y=2.025): Corrugated stock cartons & spare housing tray
    _add_labeled_bin(-0.20, 2.18, 0.0, 0.44, 0.28, 0.36, top_half=False)
    bm_beveled_box(bm, (+0.28, 2.15, 0.0), (0.36, 0.22, 0.34), bevel_w=0.008, segs=1, mat_idx=8)

    # Box-project ONLY non-labeled shelf structural faces so custom label UVs stay 100% crisp!
    labeled_mats = {2, 3, 4, 5, 6}
    for f in bm.faces:
        if f.material_index not in labeled_mats:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                v = lp.vert.co
                if ax >= ay and ax >= az:
                    lp[uv_l].uv = (v.y * 1.6, v.z * 1.6)
                elif ay >= ax and ay >= az:
                    lp[uv_l].uv = (v.x * 1.6, v.z * 1.6)
                else:
                    lp[uv_l].uv = (v.x * 1.6, v.y * 1.6)

    obj_shelf = finish_obj(
        name,
        bm,
        [mats["slotted_steel"], mats["dark_iron"], mats["label_motor_oil"], mats["label_brake_cleaner"],
         mats["label_coolant"], mats["label_wd_lube"], mats["label_parts_bin"], mats["red_shop_rag"],
         mats["cardboard"], mats["brushed_alum"], mats["rubber_black"], mats["coolant_bottle"],
         mats["brushed_stainless"], mats["rag_cloth"]],
        loc_gltf=loc_gltf,
        smooth_angle=35.0,
        custom_uv=True,
    )
    obj_shelf.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
    return obj_shelf


def build_garage_dressing(mats):
    objs = []

    # 1A. Back-Right Slotted Angle-Iron Steel Shelving Unit (visible in Hero FP opening shot!)
    objs.append(_build_slotted_shelving_unit("metal_shelving", (2.48, 0.0, -2.52), -24.0, mats, bay_variant=False))

    # 1B. Car-Bay Left-Wall Slotted Angle-Iron Steel Shelving Unit (beside Open-Hood Sedan & Red Tool Chest!)
    objs.append(_build_slotted_shelving_unit("metal_shelving_bay", (-3.12, 0.0, -1.16), 90.0, mats, bay_variant=True))

    # 2. Scuffed Dark-Red Rolling Mechanic's Tool Chest (-3.04, 0.0, -2.26) right beside the Car-Bay Shelving!
    # Features 4 swivel caster wheel assemblies, tubular red side handle, recessed brushed-aluminum drawer pulls,
    # a slightly AJAR middle drawer with steel wrenches/sockets inside, and oily crumpled shop rag + wrenches on top!
    # Mat indices: 0=tool_red, 1=rubber_black, 2=brushed_alum, 3=dark_iron, 4=brushed_stainless, 5=rag_cloth
    bm = bmesh.new()
    # 4 heavy swivel caster wheels (top mounting plates + steel caster forks + dark rubber wheels on axles)
    for cx in (-0.31, +0.31):
        for cz in (-0.17, +0.17):
            bm_box(bm, (cx, 0.095, cz), (0.072, 0.008, 0.072), mat_idx=3)
            bm_box(bm, (cx - 0.022, 0.062, cz), (0.007, 0.062, 0.034), mat_idx=3)
            bm_box(bm, (cx + 0.022, 0.062, cz), (0.007, 0.062, 0.034), mat_idx=3)
            bm_cyl(bm, (cx, 0.044, cz), 0.044, 0.044, 0.030, axis="X", segs=18, mat_idx=1)
            bm_cyl(bm, (cx, 0.044, cz), 0.014, 0.014, 0.036, axis="X", segs=12, mat_idx=2)

    # Outer scuffed red sheet-metal cabinet shell (recessed front face so drawers & shadow gaps read crisply!)
    bm_beveled_box(bm, (0.0, 0.51, -0.02), (0.78, 0.82, 0.44), bevel_w=0.010, segs=2, mat_idx=0)
    # Recessed dark cabinet front inner wall behind drawers
    bm_box(bm, (0.0, 0.51, +0.198), (0.72, 0.78, 0.016), mat_idx=3)
    # Left, right, top & bottom red cabinet perimeter frame stile flanges framing the drawer bank
    bm_beveled_box(bm, (-0.372, 0.51, +0.208), (0.036, 0.82, 0.036), bevel_w=0.005, segs=1, mat_idx=0)
    bm_beveled_box(bm, (+0.372, 0.51, +0.208), (0.036, 0.82, 0.036), bevel_w=0.005, segs=1, mat_idx=0)
    bm_beveled_box(bm, (0.0, 0.905, +0.208), (0.78, 0.040, 0.036), bevel_w=0.005, segs=1, mat_idx=0)
    bm_beveled_box(bm, (0.0, 0.115, +0.208), (0.78, 0.032, 0.036), bevel_w=0.005, segs=1, mat_idx=0)
    # Dark brand badge plate & cylinder key lock on top header rail
    bm_box(bm, (0.0, 0.905, +0.228), (0.16, 0.022, 0.005), mat_idx=3)
    bm_cyl(bm, (+0.29, 0.905, +0.228), 0.009, 0.009, 0.006, axis="Z", segs=12, mat_idx=4)

    # Top recessed rubber tray mat with raised red sheet-metal lip around 3 sides
    bm_box(bm, (0.0, 0.922, 0.0), (0.76, 0.010, 0.45), mat_idx=1)
    bm_box(bm, (0.0, 0.938, -0.228), (0.78, 0.028, 0.012), mat_idx=0)
    bm_box(bm, (-0.384, 0.938, 0.0), (0.012, 0.028, 0.46), mat_idx=0)
    bm_box(bm, (+0.384, 0.938, 0.0), (0.012, 0.028, 0.46), mat_idx=0)

    # 6 Horizontal Drawers with full-width Recessed Brushed-Aluminum Pulls (Drawer #3 pulled AJAR +0.165m!)
    drawer_specs = [
        (0.21, 0.145, 0.0),
        (0.35, 0.115, 0.0),
        (0.47, 0.105, 0.165),  # AJAR DRAWER matching DSLR reference!
        (0.58, 0.088, 0.0),
        (0.675, 0.082, 0.0),
        (0.77, 0.082, 0.0),
        (0.848, 0.058, 0.0),
    ]
    for dy, dh, ext_z in drawer_specs:
        fz = 0.214 + ext_z
        # Drawer front panel
        bm_beveled_box(bm, (0.0, dy, fz), (0.70, dh - 0.008, 0.018), bevel_w=0.003, segs=1, mat_idx=0)
        # Full-width recessed dark shadow groove + extruded brushed-aluminum pull handle bar
        bm_box(bm, (0.0, dy + dh * 0.28, fz + 0.008), (0.66, 0.022, 0.008), mat_idx=3)
        bm_beveled_box(bm, (0.0, dy + dh * 0.34, fz + 0.014), (0.67, 0.012, 0.014), bevel_w=0.002, segs=1, mat_idx=2)
        if ext_z > 0.02:
            # Hollow 4-walled open drawer box + black liner + scattered brushed-steel wrenches & sockets inside!
            box_d = ext_z + 0.08
            cz_box = fz - box_d * 0.5
            bm_box(bm, (0.0, dy - dh * 0.42, cz_box), (0.68, 0.010, box_d), mat_idx=1)  # rubber drawer liner
            bm_box(bm, (-0.340, dy - 0.004, cz_box), (0.010, dh - 0.014, box_d), mat_idx=0)
            bm_box(bm, (+0.340, dy - 0.004, cz_box), (0.010, dh - 0.014, box_d), mat_idx=0)
            # Ball-bearing steel drawer slides visible on outside of ajar drawer
            bm_box(bm, (-0.349, dy, cz_box), (0.008, 0.028, box_d), mat_idx=4)
            bm_box(bm, (+0.349, dy, cz_box), (0.008, 0.028, box_d), mat_idx=4)
            # Scattered steel wrenches & sockets visible inside the open drawer!
            for wi, (wx_d, wz_d, wyaw) in enumerate(((-0.18, 0.02, 0.25), (-0.05, 0.04, -0.18), (+0.11, 0.01, 0.40), (+0.22, 0.03, -0.32))):
                bm_beveled_box(bm, (wx_d, dy - dh * 0.32, fz - 0.075 + wz_d), (0.16, 0.008, 0.016), rot_euler_gltf=(0, wyaw, 0), bevel_w=0.002, segs=1, mat_idx=4)
            for si in range(5):
                bm_cyl(bm, (-0.26 + si * 0.032, dy - dh * 0.28, fz - 0.045), 0.010, 0.010, 0.026, axis="Y", segs=12, mat_idx=4)

    # Tubular Red Side Push-Handle Bar on right side of tool chest (+X side!)
    bm_tube_gltf(bm, [(+0.39, 0.85, -0.15), (+0.455, 0.85, -0.15), (+0.455, 0.85, +0.15), (+0.39, 0.85, +0.15)], 0.012, segs=10, mat_idx=0)

    # Top-mat Dressing: 3 Brushed-Steel Combination Wrenches + Sculpted Oily Crumpled Shop Rag (matches DSLR!)
    for wx_t, wz_t, wlen_t, wyaw_t in ((-0.20, 0.05, 0.22, 0.14), (-0.12, -0.05, 0.18, -0.22), (+0.22, 0.08, 0.20, 0.48)):
        bm_beveled_box(bm, (wx_t, 0.932, wz_t), (wlen_t, 0.007, 0.015), rot_euler_gltf=(0, wyaw_t, 0), bevel_w=0.002, segs=1, mat_idx=4)
        bm_cyl(bm, (wx_t + math.cos(wyaw_t) * wlen_t * 0.48, 0.932, wz_t - math.sin(wyaw_t) * wlen_t * 0.48), 0.015, 0.015, 0.008, axis="Y", segs=12, mat_idx=4)
    # Sculpted crumpled oily canvas rag draped on top-right of tool chest!
    nx_r, nz_r = 10, 8
    r_grid = []
    for iz in range(nz_r):
        row = []
        vz = (iz / (nz_r - 1) - 0.5) * 2.0
        for ix in range(nx_r):
            vx = (ix / (nx_r - 1) - 0.5) * 2.0
            rad_r = math.sqrt(vx * vx + vz * vz)
            pin = max(0.0, 1.0 - max(0.0, rad_r - 0.72) * 3.0)
            fold = (0.022 * (0.5 + 0.5 * math.sin(vx * 4.8 + vz * 3.1)) + 0.014 * (0.5 + 0.5 * math.cos(vx * 6.5 - vz * 4.9))) * pin
            row.append(bm.verts.new(g2b(+0.10 + vx * 0.12, 0.930 + fold, -0.03 + vz * 0.095)))
        r_grid.append(row)
    for iz in range(nz_r - 1):
        for ix in range(nx_r - 1):
            bm.faces.new((r_grid[iz][ix], r_grid[iz][ix + 1], r_grid[iz + 1][ix + 1], r_grid[iz + 1][ix])).material_index = 5

    obj_chest = finish_obj(
        "red_tool_chest", bm,
        [mats["tool_red"], mats["rubber_black"], mats["brushed_alum"], mats["dark_iron"], mats["brushed_stainless"], mats["rag_cloth"]],
        loc_gltf=(-3.04, 0.0, -2.26), uv_scale=2.2, smooth_angle=35.0
    )
    obj_chest.rotation_euler = (0.0, 0.0, math.radians(84.0))
    objs.append(obj_chest)

    # 3. Extra Authentic Garage Storytelling Props:
    # Jack Stands (pair), Oil Drain Pan under car, Floor Coiled Yellow Extension Cord, Oscillating Metal Floor Fan,
    # Red Gas Jerrycan, Wall Fire Extinguisher!
    # Mat indices: 0=tool_red, 1=dark_iron, 2=ext_cord, 3=oil_yellow, 4=used_oil, 5=brushed_stainless, 6=rubber_black
    bm = bmesh.new()

    # 3A. Red 5-gallon gasoline jerrycan near front-left corner (-3.05, 0.0, +2.35)
    bm_beveled_box(bm, (-3.05, 0.22, +2.35), (0.30, 0.44, 0.18), rot_euler_gltf=(0, 0.35, 0), bevel_w=0.018, segs=2, mat_idx=0)
    bm_cyl(bm, (-3.02, 0.47, +2.39), 0.022, 0.018, 0.09, axis="Y", segs=12, rot_euler_gltf=(0.25, 0, 0), mat_idx=3)

    # 3B. Wall-mounted Red Fire Extinguisher beside the house door (+3.26, 1.25, +0.05)
    bm_cyl(bm, (3.26, 1.22, 0.05), 0.068, 0.068, 0.42, axis="Y", segs=18, mat_idx=0)
    bm_cyl(bm, (3.26, 1.46, 0.05), 0.022, 0.022, 0.06, axis="Y", segs=12, mat_idx=1)
    bm_box(bm, (3.26, 1.48, 0.10), (0.02, 0.015, 0.10), mat_idx=1)

    # 3C. Pair of Heavy-Duty Red Steel Jack Stands near front fender (-0.86, 0.0, -1.25) & (-0.58, 0.0, -1.44)
    for jx, jz, jyaw in ((-0.86, -1.25, 0.3), (-0.58, -1.44, -0.5)):
        for lx, lz in ((-0.09, -0.09), (0.09, -0.09), (-0.09, 0.09), (0.09, 0.09)):
            c_y, s_y = math.cos(jyaw), math.sin(jyaw)
            rx_l = lx * c_y - lz * s_y
            rz_l = lx * s_y + lz * c_y
            bm_tube_gltf(bm, [(jx + rx_l, 0.01, jz + rz_l), (jx + rx_l * 0.32, 0.28, jz + rz_l * 0.32)], 0.012, segs=6, mat_idx=0)
        bm_cyl(bm, (jx, 0.15, jz), 0.088, 0.042, 0.28, axis="Y", segs=4, rot_euler_gltf=(0, jyaw + 0.78, 0), mat_idx=0)
        bm_box(bm, (jx, 0.31, jz), (0.036, 0.14, 0.036), rot_euler_gltf=(0, jyaw, 0), mat_idx=1)
        bm_box(bm, (jx, 0.38, jz), (0.095, 0.022, 0.048), rot_euler_gltf=(0, jyaw, 0), mat_idx=1)

    # 3D. Oil Drain Pan tucked under the Sedan's Engine Bay (-1.52, 0.0, -0.78) with Glossy Used Oil Sheen!
    bm_cyl(bm, (-1.52, 0.055, -0.78), 0.21, 0.24, 0.11, axis="Y", segs=24, mat_idx=6)
    bm_cyl(bm, (-1.52, 0.092, -0.78), 0.205, 0.205, 0.012, axis="Y", segs=24, mat_idx=4)

    # 3E. Heavy-Duty Yellow Extension Cord Coiled on Concrete Floor (+1.18, 0.012, -1.62)
    for k in range(5):
        r_fl = 0.16 + k * 0.022
        pts = [(1.18 + r_fl * math.cos(2 * math.pi * i / 24), 0.012 + (k % 2) * 0.008, -1.62 + r_fl * 0.88 * math.sin(2 * math.pi * i / 24)) for i in range(25)]
        bm_tube_gltf(bm, pts, 0.0075, segs=6, mat_idx=2)
    bm_tube_gltf(bm, [(1.02, 0.012, -1.72), (0.98, 0.012, -2.02), (1.08, 0.012, -2.26)], 0.0075, segs=6, mat_idx=2)

    # 3F. Oscillating Industrial Metal Floor Fan (+2.55, 0.0, -0.82, facing inward toward workbench)
    fx, fz = 2.55, -0.82
    bm_cyl(bm, (fx, 0.020, fz), 0.20, 0.16, 0.040, axis="Y", segs=24, mat_idx=1)
    bm_cyl(bm, (fx, 0.36, fz), 0.018, 0.016, 0.66, axis="Y", segs=12, mat_idx=5)
    bm_cyl(bm, (fx, 0.72, fz), 0.068, 0.056, 0.14, axis="X", segs=18, rot_euler_gltf=(0, 0.45, 0), mat_idx=1)
    c_f, s_f = math.cos(0.45), math.sin(0.45)
    fan_center = Vector((fx - 0.08 * c_f, 0.74, fz + 0.08 * s_f))
    for r_ring, off_n in ((0.22, -0.03), (0.22, +0.04), (0.14, +0.05), (0.06, +0.055)):
        ring_pts = []
        for i in range(25):
            th = 2.0 * math.pi * i / 24.0
            lx = off_n
            ly = r_ring * math.sin(th)
            lz = r_ring * math.cos(th)
            wx = fan_center.x + lx * c_f - lz * s_f
            wz = fan_center.z + lx * s_f + lz * c_f
            ring_pts.append((wx, fan_center.y + ly, wz))
        bm_tube_gltf(bm, ring_pts, 0.0045, segs=6, mat_idx=5)
    for b_i in range(4):
        ang = b_i * math.pi * 0.5 + 0.3
        bm_box(bm, (fan_center.x, fan_center.y + 0.09 * math.sin(ang), fan_center.z + 0.09 * math.cos(ang)), (0.012, 0.15, 0.065), rot_euler_gltf=(ang, 0.45, 0.25), mat_idx=1)

    objs.append(finish_obj(
        "garage_extras", bm,
        [mats["tool_red"], mats["dark_iron"], mats["ext_cord"], mats["oil_yellow"], mats["used_oil"], mats["brushed_stainless"], mats["rubber_black"]],
        uv_scale=3.0, smooth_angle=35.0
    ))

    # 4. Grounded Contact AO Shadow Decals (anchors bench legs, vise, dyno, calipers, lamp, chests, shelving, car & wall coves!)
    ao_bm = bmesh.new()
    ao_uv = ao_bm.loops.layers.uv.verify()

    def _add_ao_quad(cx, cy, cz, sx, sz, yaw_deg=0.0):
        hw, hd = sx * 0.5, sz * 0.5
        rad = math.radians(yaw_deg)
        c_y, s_y = math.cos(rad), math.sin(rad)
        corners = [(-hw, -hd), (+hw, -hd), (+hw, +hd), (-hw, +hd)]
        uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        verts = []
        for lx, lz in corners:
            wx = cx + lx * c_y - lz * s_y
            wz = cz + lx * s_y + lz * c_y
            verts.append(ao_bm.verts.new(g2b(wx, cy, wz)))
        f = ao_bm.faces.new(verts)
        f.material_index = 0
        for lp, uv in zip(f.loops, uvs):
            lp[ao_uv].uv = uv

    # Floor contact AO: workbench footprint + 4 heavy leg footplates
    _add_ao_quad(0.0, 0.0018, -2.55, 2.75, 1.15, 0.0)
    for lx in (-1.12, +1.12):
        for lz in (-2.91, -2.19):
            _add_ao_quad(lx, 0.0024, lz, 0.28, 0.28, 0.0)
    # Floor contact AO: red rolling mechanics tool chest, both slotted shelving units, parked sedan & tires
    _add_ao_quad(-3.04, 0.0020, -2.26, 1.08, 0.72, 84.0)
    _add_ao_quad(-3.12, 0.0020, -1.16, 1.38, 0.74, 90.0)
    _add_ao_quad(2.48, 0.0020, -2.52, 1.48, 0.82, -24.0)
    _add_ao_quad(-1.85, 0.0018, 0.35, 2.15, 4.45, -16.0)
    # Floor contact AO: jack stands, oil drain pan, gas jerrycan, floor fan, coiled extension cord
    _add_ao_quad(-0.86, 0.0022, -1.25, 0.36, 0.36, 18.0)
    _add_ao_quad(-0.58, 0.0022, -1.44, 0.36, 0.36, -28.0)
    _add_ao_quad(-1.52, 0.0022, -0.78, 0.62, 0.62, 0.0)
    _add_ao_quad(-3.05, 0.0022, +2.35, 0.48, 0.36, 20.0)
    _add_ao_quad(2.55, 0.0022, -0.82, 0.56, 0.56, 0.0)
    _add_ao_quad(1.18, 0.0022, -1.62, 0.68, 0.60, 0.0)
    # Floor-to-wall perimeter cove occlusion along back CMU wall and side walls
    _add_ao_quad(0.0, 0.0014, -3.02, 6.80, 0.42, 0.0)
    _add_ao_quad(-3.26, 0.0014, 0.0, 0.40, 6.30, 0.0)
    _add_ao_quad(+3.26, 0.0014, 0.0, 0.40, 6.30, 0.0)
    # Workbench tabletop contact AO: cast-iron vise, coolant dyno rig, digital calipers, lamp base, mat, ship box, mug, Akro bins
    _add_ao_quad(-1.08, 0.9012, -2.26, 0.32, 0.32, -26.0)
    _add_ao_quad(-0.76, 0.9012, -2.36, 0.38, 0.28, 0.0)
    _add_ao_quad(-0.72, 0.9009, -2.17, 0.30, 0.12, -11.0)
    _add_ao_quad(-0.62, 0.9012, -2.65, 0.30, 0.30, 0.0)
    _add_ao_quad(0.0, 0.9006, -2.48, 0.90, 0.54, 0.0)
    _add_ao_quad(0.88, 0.9012, -2.42, 0.42, 0.34, 0.0)
    _add_ao_quad(0.86, 0.9012, -2.74, 0.16, 0.16, 0.0)
    _add_ao_quad(-0.46, 0.9012, -2.84, 0.22, 0.26, 0.0)
    _add_ao_quad(-0.31, 0.9012, -2.84, 0.22, 0.26, 0.0)
    _add_ao_quad(0.55, 0.9010, -2.34, 0.34, 0.26, 12.0)

    objs.append(finish_obj("garage_contact_ao", ao_bm, [mats["contact_ao"]], smooth_angle=None, custom_uv=True))

    return objs


# ---------------------------------------------------------------------------
# Export GLB + Manifest + Cycles Sanity Proof Render
# ---------------------------------------------------------------------------
def write_manifest(all_objs):
    total_tris = 0
    nodes_info = {}
    for o in all_objs:
        tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
        total_tris += tris
        gx, gy, gz = o.location.x, o.location.z, -o.location.y
        nodes_info[o.name] = {
            "positionGltf": [round(gx, 4), round(gy, 4), round(gz, 4)],
            "triangles": tris,
            "materials": len(o.data.materials),
        }
    manifest = {
        "scene": "Epiphany_Act1_Garage",
        "units": "meters_gltf_yup",
        "bounds": {"x": [-3.4, 3.4], "y": [0.0, 3.0], "z": [-3.2, 3.2]},
        "floorY": 0.0,
        "workbenchTopY": 0.90,
        "assemblyMatTopY": 0.904,
        "interactiveProps": {
            "prop_lamp": {"pos": [-0.62, 0.90, -2.65], "role": "Articulated green-enamel workbench task lamp"},
            "prop_phone": {"pos": [1.48, 1.56, -3.10], "role": "Vintage cream wall telephone for OEM pilot orders"},
            "prop_phone_handset": {"pos": [1.432, 1.56, -2.978], "role": "Removable phone handset (jiggles/lifts on ring)"},
            "prop_dyno_rig": {"pos": [-0.76, 0.90, -2.36], "role": "Benchtop 316 stainless & borosilicate thermal-flow dyno test rig"},
            "dyno_fluid": {"pos": [-0.804, 1.006, -2.356], "role": "Translucent emerald glycol fluid column with meniscus (scale Y for thermal expansion)"},
            "dyno_gauge_needle": {"pos": [-0.698, 1.068, -2.3232], "role": "Animated Bourdon pressure gauge needle pivot (second-order spring-mass Z sweep)"},
            "prop_dyno_needle": {"pos": [-0.698, 1.068, -2.3232], "role": "Alias coordinates for Bourdon pressure gauge needle pivot"},
            "prop_ship_box": {"pos": [0.88, 0.90, -2.42], "role": "Corrugated foam-lined OEM sample shipping box"},
            "prop_ship_lid": {"pos": [0.88, 1.025, -2.53], "role": "Hinged shipping box lid (rotate X to close)"},
            "prop_house_door": {"pos": [3.35, 0.0, 0.80], "role": "Interior house door (click to sleep & advance day)"},
            "prop_car": {"pos": [-1.85, 0.0, 0.35], "role": "Late-90s dark metallic sedan with stamped open hood & DOHC engine bay"},
        },
        "pbrPhotographic": {
            "plates": [
                "oak_workbench_wood.jpg",
                "cinderblock_garage_wall.jpg",
                "epoxy_concrete_floor.jpg",
                "cnc_brushed_steel.jpg",
                "industrial_enamel_metal.jpg",
            ],
            "sobelNormalDerived": True,
            "contactAoGrounded": True,
            "braidedSteelHoseNormal": True,
        },
        "totalTriangles": total_tris,
        "objectCount": len(all_objs),
        "objects": nodes_info,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"[garage] Wrote manifest {OUT_JSON} ({len(all_objs)} objects, {total_tris} tris)")


def export_glb():
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_image_format="JPEG",
        export_image_quality=76,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14,
        export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=12,
    )
    sz = os.path.getsize(OUT_GLB)
    print(f"[garage] Exported {OUT_GLB} ({sz / (1024 * 1024):.2f} MB)")


def add_light(name, ltype, loc_gltf, energy, color, radius=0.1, target_gltf=None, spot_deg=70.0, size_x=0.5, size_y=0.5):
    ld = bpy.data.lights.new(name, type=ltype)
    ld.energy = energy
    ld.color = color
    if ltype == "POINT":
        ld.shadow_soft_size = radius
    elif ltype == "SPOT":
        ld.shadow_soft_size = radius
        ld.spot_size = math.radians(spot_deg)
        ld.spot_blend = 0.55
    elif ltype == "AREA":
        ld.shape = "RECTANGLE"
        ld.size = size_x
        ld.size_y = size_y
    lo = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(lo)
    lo.location = g2b(*loc_gltf)
    if target_gltf is not None:
        d = g2b(*target_gltf) - lo.location
        lo.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return lo


def render_first_person_proof():
    """Import ThermoLock-82 right onto the magnetic assembly mat & render Cycles sanity hero shot!"""
    tl_glb = os.path.join(REPO_ROOT, "assets", "thermolock82.glb")
    if os.path.exists(tl_glb):
        bpy.ops.import_scene.gltf(filepath=tl_glb)
        for obj in bpy.context.selected_objects:
            if obj.parent is None:
                obj.location += g2b(0.0, 0.958, -2.48)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.35

    world = bpy.data.worlds.new("NightGarageWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.03, 0.05, 0.11, 1.0)
    bg.inputs["Strength"].default_value = 0.25

    add_light("LampSpot", "SPOT", (-0.36, 1.38, -2.51), 260.0, (1.0, 0.70, 0.34), radius=0.05, target_gltf=(0.02, 0.90, -2.44), spot_deg=84.0)
    add_light("LampBounce", "POINT", (-0.28, 1.28, -2.42), 36.0, (1.0, 0.74, 0.40), radius=0.14)
    add_light("WindowMoon", "AREA", (-3.22, 1.65, 0.45), 420.0, (0.38, 0.64, 1.0), target_gltf=(-1.20, 0.68, -0.85), size_x=1.45, size_y=0.70)
    add_light("ShopTubeFill", "AREA", (0.0, 2.48, -1.35), 62.0, (0.86, 0.91, 1.0), target_gltf=(0.25, 0.90, -2.25), size_x=1.20, size_y=0.22)
    add_light("ShelfAccent", "POINT", (1.85, 2.05, -1.75), 52.0, (1.0, 0.80, 0.52), radius=0.25)

    cd = bpy.data.cameras.new("FP_Cam")
    cd.lens = 20.0
    cd.clip_start = 0.05
    cd.clip_end = 50.0
    co = bpy.data.objects.new("FP_Cam", cd)
    bpy.context.collection.objects.link(co)
    co.location = g2b(1.18, 1.56, 0.52)
    direction = g2b(-0.10, 1.08, -2.45) - co.location
    co.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = co

    scene.render.filepath = os.path.join(PROOF_DIR, "cycles_garage.png")
    bpy.ops.render.render(write_still=True)
    print(f"[garage] Rendered {scene.render.filepath}")


def main():
    reset_scene()
    mats = build_materials()
    all_objs = []
    all_objs.extend(build_architecture(mats))
    all_objs.extend(build_workbench_zone(mats))
    all_objs.append(build_parked_car(mats))
    all_objs.extend(build_garage_dressing(mats))
    write_manifest(all_objs)
    export_glb()
    if os.environ.get("EPIPHANY_SKIP_CYCLES") != "1":
        render_first_person_proof()


if __name__ == "__main__":
    main()
