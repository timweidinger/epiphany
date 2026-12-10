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

    # 7C. CAST IRON / GUNMETAL STEEL (512px real brushed steel micro-grain for dark bench frame & vise!)
    iron_base = np.clip(st512 * np.array([0.16, 0.17, 0.19], dtype=np.float32), 0.025, 0.18)
    iron_orm = np.stack([
        np.clip(0.84 + 0.16 * stl512, 0.64, 1.0),
        np.clip(0.42 + 0.22 * (1.0 - stl512), 0.30, 0.72),
        np.full_like(stl512, 0.84),
    ], axis=-1)
    mats["dark_iron"] = make_pbr_mat(
        "Mat_Cast_Iron", iron_base, iron_orm, st512_nrm, normal_strength=0.44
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

    # 11. DYNO PRESSURE / FLOW DIAL GAUGE FACE (512px: vintage dial + crisp ticks + GREEN EUREKA ZONE!)
    S = 512
    yy = np.linspace(-1, 1, S, dtype=np.float32)[:, None]
    xx = np.linspace(-1, 1, S, dtype=np.float32)[None, :]
    rr = np.sqrt(xx * xx + yy * yy)
    ang = np.arctan2(yy, xx)
    g_n = _fbm(S, [8, 16], 111)
    dial_r = np.full((S, S), 0.80, dtype=np.float32) + 0.04 * (g_n - 0.5)
    dial_g = np.full((S, S), 0.76, dtype=np.float32) + 0.04 * (g_n - 0.5)
    dial_b = np.full((S, S), 0.66, dtype=np.float32) + 0.03 * (g_n - 0.5)
    green_zone = (rr > 0.42) & (rr < 0.80) & (ang > math.radians(48)) & (ang < math.radians(132))
    dial_r[green_zone] = 0.12
    dial_g[green_zone] = 0.66
    dial_b[green_zone] = 0.28
    red_zone = (rr > 0.68) & (rr < 0.80) & (ang > math.radians(-22)) & (ang < math.radians(28))
    dial_r[red_zone] = 0.72
    dial_g[red_zone] = 0.14
    dial_b[red_zone] = 0.12
    ring_tick = (np.abs(rr - 0.81) < 0.015) | (np.abs(rr - 0.41) < 0.010)
    tick_ang = (ang + math.pi) * (24.0 / (2.0 * math.pi))
    ink_g = ring_tick | ((rr > 0.70) & (rr < 0.82) & (np.abs((tick_ang % 1.0) - 0.5) < 0.055))
    dial_r[ink_g] = 0.07
    dial_g[ink_g] = 0.07
    dial_b[ink_g] = 0.08
    dg_base = np.stack([dial_r, dial_g, dial_b], axis=-1)
    dg_orm = np.stack([np.ones((S, S), dtype=np.float32), np.full((S, S), 0.34, dtype=np.float32), np.zeros((S, S), dtype=np.float32)], axis=-1)
    mats["dyno_dial"] = make_pbr_mat(
        "Mat_Dyno_Gauge_Dial", dg_base, dg_orm, _height_to_normal(g_n, 0.3), normal_strength=0.10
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

    # 13. DEEP METALLIC SLATE-NAVY CLEARCOAT CAR PAINT (256px: rich midnight sedan paint + micro flake!)
    S = 256
    cp_n = _fbm(S, [16, 48, 128], 131)
    cp_dust = _fbm(S, [4, 12, 32], 132)
    cp_base = np.stack([
        0.058 + 0.018 * (cp_n - 0.5) + 0.010 * cp_dust,
        0.082 + 0.022 * (cp_n - 0.5) + 0.010 * cp_dust,
        0.132 + 0.028 * (cp_n - 0.5) + 0.012 * cp_dust,
    ], axis=-1)
    cp_orm = np.stack([
        np.ones((S, S), dtype=np.float32),
        np.clip(0.16 + 0.06 * (1.0 - cp_n), 0.11, 0.24),
        np.full((S, S), 0.55, dtype=np.float32),
    ], axis=-1)
    mats["car_paint"] = make_pbr_mat(
        "Mat_Car_Charcoal_Paint", cp_base, cp_orm, _height_to_normal(cp_n, 0.35), normal_strength=0.08, clearcoat=1.0, coat_roughness=0.06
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
    mats["vise_blue"] = make_simple_mat("Mat_Vise_Enamel", (0.018, 0.042, 0.072), roughness=0.38, metallic=0.45, clearcoat=0.42)
    mats["brass"] = make_simple_mat("Mat_Machined_Brass", (0.76, 0.54, 0.15), roughness=0.24, metallic=0.95)
    mats["copper"] = make_simple_mat("Mat_Copper", (0.70, 0.32, 0.14), roughness=0.26, metallic=0.92)
    # Textured industrial powder-coat red (tool chest, toolbox, Akro bin) & navy shop plastic (Akro bin)
    tr_n = _fbm(256, [8, 24, 64], 161)
    tr_base = np.stack([
        np.clip(0.24 + 0.03 * (tr_n - 0.5), 0.08, 0.34),
        np.clip(0.014 + 0.004 * (tr_n - 0.5), 0.005, 0.03),
        np.clip(0.012 + 0.004 * (tr_n - 0.5), 0.005, 0.03),
    ], axis=-1)
    tr_orm = np.stack([
        np.full((256, 256), 0.94, dtype=np.float32),
        np.clip(0.26 + 0.14 * (1.0 - tr_n), 0.16, 0.48),
        np.full((256, 256), 0.24, dtype=np.float32),
    ], axis=-1)
    mats["tool_red"] = make_pbr_mat("Mat_ToolChest_Red", tr_base, tr_orm, _sobel_normal(tr_n, 1.2), normal_strength=0.18, clearcoat=0.78)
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
    mats["headlight_glass"] = make_simple_mat("Mat_Headlight", (0.78, 0.84, 0.90), roughness=0.08, metallic=0.32, clearcoat=1.0)
    mats["amber_lens"] = make_simple_mat("Mat_Amber_Lens", (0.68, 0.24, 0.018), roughness=0.14, metallic=0.12, clearcoat=0.9)
    mats["taillight_red"] = make_simple_mat("Mat_Taillight", (0.38, 0.016, 0.014), roughness=0.14, metallic=0.12, clearcoat=0.9)
    mats["oil_yellow"] = make_simple_mat("Mat_Oil_Yellow", (0.58, 0.36, 0.025), roughness=0.34, metallic=0.0)
    mats["oil_blue"] = make_simple_mat("Mat_Oil_Blue", (0.035, 0.09, 0.28), roughness=0.32, metallic=0.0)
    mats["oil_white"] = make_simple_mat("Mat_Shop_White", (0.58, 0.56, 0.52), roughness=0.46, metallic=0.0)
    mats["ext_cord"] = make_simple_mat("Mat_Yellow_Cord", (0.68, 0.44, 0.022), roughness=0.40, metallic=0.0)
    mats["needle_red"] = make_simple_mat("Mat_Gauge_Needle", (0.72, 0.04, 0.03), roughness=0.28, metallic=0.15)
    mats["coffee_mug"] = make_simple_mat("Mat_Coffee_Mug", (0.56, 0.52, 0.44), roughness=0.20, metallic=0.0, clearcoat=0.8)
    mats["used_oil"] = make_simple_mat("Mat_Used_Oil", (0.012, 0.010, 0.008), roughness=0.08, metallic=0.15, clearcoat=1.0)
    mats["coolant_bottle"] = make_simple_mat("Mat_Coolant_Cap", (0.04, 0.28, 0.11), roughness=0.28, metallic=0.0, clearcoat=0.4)
    mats["car_interior"] = make_simple_mat("Mat_Car_Interior", (0.030, 0.032, 0.036), roughness=0.86, metallic=0.0)

    mats["acrylic_clear"] = make_simple_mat("Mat_Acrylic_Tube", (0.86, 0.94, 0.98), roughness=0.05, metallic=0.0, alpha=0.26, clearcoat=1.0)
    ac_bsdf = mats["acrylic_clear"].node_tree.nodes["Principled BSDF"]
    if "Transmission Weight" in ac_bsdf.inputs:
        ac_bsdf.inputs["Transmission Weight"].default_value = 0.92
        ac_bsdf.inputs["IOR"].default_value = 1.49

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
    """Create a sculpted 5-quart motor oil or coolant jug with handle, angled spout & clean front/back label UV!"""
    cx, cy, cz = center_gltf
    sx, sy, sz = size_gltf
    # Contoured jug body (beveled box)
    faces = bm_beveled_box(bm, (cx, cy, cz), (sx, sy, sz), rot_euler_gltf=(0, math.radians(yaw_deg), 0), bevel_w=0.016, segs=2, mat_idx=mat_idx)
    uv_l = bm.loops.layers.uv.verify()
    loc_b = g2b(cx, cy, cz)
    inv_m = (Matrix.Translation(loc_b) @ Matrix.Rotation(math.radians(yaw_deg), 4, "Z")).inverted()
    for f in faces:
        for lp in f.loops:
            lv = inv_m @ lp.vert.co
            u = np.clip(lv.x / max(sx, 1e-4) + 0.5, 0.0, 1.0)
            v = np.clip(lv.z / max(sy, 1e-4) + 0.5, 0.0, 1.0)
            lp[uv_l].uv = (u, v)
    # Offset pour neck + ribbed cap
    rad = math.radians(yaw_deg)
    nx = cx + math.cos(rad) * (sx * 0.24)
    nz = cz - math.sin(rad) * (sx * 0.24)
    bm_cyl(bm, (nx, cy + sy * 0.5 + 0.016, nz), 0.022, 0.018, 0.032, axis="Y", segs=14, mat_idx=mat_idx)
    bm_cyl(bm, (nx, cy + sy * 0.5 + 0.038, nz), 0.021, 0.021, 0.018, axis="Y", segs=14, mat_idx=cap_mat_idx)
    # Top grip bridge handle
    hx = cx - math.cos(rad) * (sx * 0.20)
    hz = cz + math.sin(rad) * (sx * 0.20)
    bm_box(bm, (hx, cy + sy * 0.5 + 0.014, hz), (sx * 0.42, 0.022, sz * 0.42), rot_euler_gltf=(0, rad, 0), mat_idx=mat_idx)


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

    # Back CMU Cinderblock Wall (z = -3.15) + Lower Cinderblock Curb around side walls
    # 1 tile = 1.62m (8 courses x 20.3cm architectural CMU masonry scale -> uv_scale = 0.617!)
    bm = bmesh.new()
    bm_box(bm, (0.0, 1.50, -3.22), (6.95, 3.04, 0.14), mat_idx=0)
    bm_box(bm, (-3.47, 0.60, 0.0), (0.14, 1.20, 6.50), mat_idx=0)
    bm_box(bm, (+3.47, 0.60, -1.55), (0.14, 1.20, 3.30), mat_idx=0)
    bm_box(bm, (+3.47, 0.60, +2.35), (0.14, 1.20, 1.75), mat_idx=0)
    bm_box(bm, (-3.00, 1.50, +3.22), (0.90, 3.04, 0.14), mat_idx=0)
    bm_box(bm, (+3.00, 1.50, +3.22), (0.90, 3.04, 0.14), mat_idx=0)
    bm_box(bm, (0.0, 2.66, +3.22), (5.20, 0.76, 0.14), mat_idx=0)
    objs.append(finish_obj("garage_cmu_walls", bm, [mats["cmu_wall"]], uv_scale=0.617, smooth_angle=30.0))

    # Upper Aged Drywall Walls with REAL cutouts for Left Window & Right House Door
    bm = bmesh.new()
    bm_box(bm, (-3.47, 2.10, -1.775), (0.14, 1.84, 2.85), mat_idx=0)
    bm_box(bm, (-3.47, 2.10, +2.225), (0.14, 1.84, 1.95), mat_idx=0)
    bm_box(bm, (-3.47, 2.53, +0.45), (0.14, 0.98, 1.62), mat_idx=0)
    bm_box(bm, (+3.47, 2.10, -1.44), (0.14, 1.84, 3.52), mat_idx=0)
    bm_box(bm, (+3.47, 2.10, +2.24), (0.14, 1.84, 1.92), mat_idx=0)
    bm_box(bm, (+3.47, 2.58, +0.80), (0.14, 0.88, 1.00), mat_idx=0)
    bm_box(bm, (-3.39, 1.21, 0.0), (0.04, 0.04, 6.40), mat_idx=1)
    bm_box(bm, (+3.39, 1.21, -1.45), (0.04, 0.04, 3.50), mat_idx=1)
    bm_box(bm, (+3.39, 1.21, +2.25), (0.04, 0.04, 1.90), mat_idx=1)
    for sz in (-2.9, -2.1, -1.3, 1.8, 2.7):
        bm_box(bm, (-3.37, 2.08, sz), (0.06, 1.72, 0.09), mat_idx=1)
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

    # Galvanized EMT Electrical Conduit + Junction Box + Duplex Outlet on Back Wall
    bm = bmesh.new()
    bm_cyl(bm, (-0.94, 2.16, -3.12), 0.012, 0.012, 1.72, axis="Y", segs=12, mat_idx=0)
    for sy in (1.55, 2.15, 2.75):
        bm_box(bm, (-0.94, sy, -3.12), (0.045, 0.022, 0.028), mat_idx=0)
    bm_box(bm, (-0.94, 1.26, -3.11), (0.085, 0.125, 0.055), mat_idx=0)
    bm_cyl(bm, (0.25, 2.78, -3.12), 0.011, 0.011, 2.40, axis="X", segs=12, mat_idx=0)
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

    # Sculpted Cast-Iron Bench Vise with Knurled Steel Jaws & Machined Anvil (-1.08, 0.90, -2.20)
    bm = bmesh.new()
    bm_cyl(bm, (-1.08, 0.012 + 0.90, -2.20), 0.088, 0.094, 0.024, axis="Y", segs=32, mat_idx=0)
    # 3 heavy hex mounting lag bolts + washers bolting vise onto oak tabletop
    for ang_deg in (0, 120, 240):
        rad_b = math.radians(ang_deg)
        bx_o = math.cos(rad_b) * 0.072
        bz_o = math.sin(rad_b) * 0.072
        bm_cyl(bm, (-1.08 + bx_o, 0.925, -2.20 + bz_o), 0.015, 0.015, 0.004, axis="Y", segs=14, mat_idx=2)
        bm_cyl(bm, (-1.08 + bx_o, 0.931, -2.20 + bz_o), 0.010, 0.010, 0.012, axis="Y", segs=6, mat_idx=1)
    bm_cyl(bm, (-1.08, 0.955, -2.23), 0.056, 0.052, 0.125, axis="Z", segs=24, mat_idx=0)
    bm_beveled_box(bm, (-1.08, 0.985, -2.255), (0.095, 0.055, 0.075), bevel_w=0.008, segs=3, mat_idx=0)
    bm_beveled_box(bm, (-1.08, 1.016, -2.255), (0.074, 0.009, 0.058), bevel_w=0.002, segs=2, mat_idx=3)
    bm_beveled_box(bm, (-1.08, 0.995, -2.185), (0.115, 0.085, 0.048), bevel_w=0.008, segs=3, mat_idx=0)
    bm_beveled_box(bm, (-1.08, 0.995, -2.115), (0.115, 0.085, 0.042), bevel_w=0.008, segs=3, mat_idx=0)
    bm_beveled_box(bm, (-1.08, 0.942, -2.16), (0.052, 0.042, 0.145), bevel_w=0.003, segs=2, mat_idx=2)
    # Knurled serrated steel jaw inserts
    bm_beveled_box(bm, (-1.08, 1.022, -2.159), (0.118, 0.028, 0.010), bevel_w=0.0015, segs=1, mat_idx=3)
    bm_beveled_box(bm, (-1.08, 1.022, -2.138), (0.118, 0.028, 0.010), bevel_w=0.0015, segs=1, mat_idx=3)
    for jx in np.linspace(-1.13, -1.03, 9):
        bm_box(bm, (float(jx), 1.022, -2.153), (0.004, 0.024, 0.004), mat_idx=2)
        bm_box(bm, (float(jx), 1.022, -2.144), (0.004, 0.024, 0.004), mat_idx=2)
    bm_cyl(bm, (-1.08, 0.955, -2.065), 0.016, 0.016, 0.065, axis="Z", segs=18, mat_idx=1)
    bm_cyl(bm, (-1.08, 0.955, -2.042), 0.006, 0.006, 0.22, axis="X", segs=14, mat_idx=1)
    for hx in (-1.19, -0.97):
        bm_cyl(bm, (hx, 0.955, -2.042), 0.012, 0.012, 0.016, axis="X", segs=14, mat_idx=1)
    objs.append(finish_obj("bench_vise", bm, [mats["vise_blue"], mats["chrome"], mats["dark_iron"], mats["brushed_alum"]], uv_scale=4.0, smooth_angle=38.0))

    # Interactive Benchtop Thermal-Flow Dyno Test Rig (prop_dyno_rig at -0.78, 0.90, -2.35)
    bm = bmesh.new()
    # Rubber isolator feet + beveled CNC brushed aluminum baseplate + 4 corner socket-head bolts
    for rx_f in (-0.105, +0.105):
        for rz_f in (-0.060, +0.060):
            bm_cyl(bm, (rx_f, 0.004, rz_f), 0.012, 0.012, 0.008, axis="Y", segs=12, mat_idx=3)
            bm_cyl(bm, (rx_f, 0.023, rz_f), 0.0055, 0.0055, 0.006, axis="Y", segs=6, mat_idx=1)
    bm_beveled_box(bm, (0.0, 0.014, 0.0), (0.24, 0.016, 0.15), bevel_w=0.004, segs=2, mat_idx=5)
    bm_beveled_box(bm, (-0.04, 0.058, 0.0), (0.105, 0.072, 0.085), bevel_w=0.005, segs=2, mat_idx=0)
    bm_beveled_box(bm, (+0.05, 0.050, 0.0), (0.075, 0.056, 0.072), bevel_w=0.005, segs=2, mat_idx=0)
    bm_cyl(bm, (-0.04, 0.101, 0.0), 0.036, 0.036, 0.018, axis="Y", segs=32, mat_idx=0)
    bm_cyl(bm, (-0.04, 0.231, 0.0), 0.032, 0.032, 0.245, axis="Y", segs=36, mat_idx=2)
    bm_cyl(bm, (-0.04, 0.358, 0.0), 0.036, 0.036, 0.022, axis="Y", segs=32, mat_idx=0)
    bm_cyl(bm, (-0.04, 0.382, 0.0), 0.014, 0.014, 0.032, axis="Y", segs=6, mat_idx=0)
    bm_cyl(bm, (-0.04, 0.186, 0.0), 0.009, 0.009, 0.16, axis="Y", segs=18, mat_idx=1)
    for vx in (-0.115, +0.115):
        bm_cyl(bm, (vx, 0.051, 0.0), 0.016, 0.016, 0.048, axis="X", segs=14, mat_idx=0)
        bm_cyl(bm, (vx, 0.074, 0.0), 0.006, 0.006, 0.022, axis="Y", segs=8, mat_idx=1)
        bm_box(bm, (vx, 0.088, 0.018), (0.010, 0.005, 0.048), mat_idx=1)
    bm_tube_gltf(bm, [(-0.04, 0.396, 0.0), (-0.09, 0.406, -0.02), (-0.15, 0.306, -0.04), (-0.17, 0.126, -0.03), (-0.14, 0.026, 0.05), (-0.06, 0.051, 0.065)], 0.0085, segs=12, mat_idx=1)
    bm_tube_gltf(bm, [(+0.05, 0.050, 0.04), (+0.07, 0.026, 0.11), (+0.02, 0.018, 0.14), (-0.08, 0.018, 0.12)], 0.008, segs=12, mat_idx=3)
    bm_cyl(bm, (+0.05, 0.098, 0.01), 0.011, 0.011, 0.045, axis="Y", segs=6, mat_idx=0)
    bm_cyl(bm, (+0.05, 0.165, 0.01), 0.058, 0.058, 0.034, axis="Z", segs=40, mat_idx=0)
    # Beveled stainless steel dial bezel ring
    bezel_pts = [(+0.05 + 0.056 * math.cos(2 * math.pi * k / 36), 0.165 + 0.056 * math.sin(2 * math.pi * k / 36), 0.028) for k in range(37)]
    bm_tube_gltf(bm, bezel_pts, 0.0045, segs=8, mat_idx=1)

    dial_bm = bmesh.new()
    bm_cyl(dial_bm, (+0.05, 0.165, 0.028), 0.052, 0.052, 0.003, axis="Z", segs=36, mat_idx=4)
    uv_l = dial_bm.loops.layers.uv.verify()
    for f in dial_bm.faces:
        for lp in f.loops:
            v = lp.vert.co
            u = (v.x - 0.05) / 0.104 + 0.5
            w = (v.z - 0.165) / 0.104 + 0.5
            lp[uv_l].uv = (u, w)
    objs.append(finish_obj("prop_dyno_rig", bm, [mats["brass"], mats["chrome"], mats["acrylic_clear"], mats["rubber_black"], mats["dyno_dial"], mats["brushed_alum"]], loc_gltf=(-0.78, 0.90, -2.35), uv_scale=4.0, smooth_angle=35.0))
    dial_obj = finish_obj("prop_dyno_dial", dial_bm, [mats["brass"], mats["chrome"], mats["acrylic_clear"], mats["rubber_black"], mats["dyno_dial"], mats["brushed_alum"]], loc_gltf=(-0.78, 0.90, -2.35), smooth_angle=None, custom_uv=True)
    dial_obj.parent = objs[-1]
    dial_obj.location = (0, 0, 0)
    objs.append(dial_obj)

    # Animated Dyno Gauge Needle (prop_dyno_needle)
    bm = bmesh.new()
    bm_cyl(bm, (0.0, 0.0, 0.003), 0.0065, 0.0065, 0.006, axis="Z", segs=16, mat_idx=0)
    bm_box(bm, (0.0, 0.018, 0.004), (0.0032, 0.042, 0.002), mat_idx=1)
    objs.append(finish_obj("prop_dyno_needle", bm, [mats["dark_iron"], mats["needle_red"]], loc_gltf=(-0.73, 1.065, -2.32), uv_scale=10.0, smooth_angle=35.0))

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

    # Benchtop Precision Tools: Brass Calipers, Vernier Micrometer, Torque Wrench, Spilled M6 Bolts, Coffee Mug, Rags & Akro Bins!
    # Mat indices: 0=chrome, 1=rubber_black, 2=dark_iron, 3=rag_cloth, 4=tool_red, 5=akro_blue, 6=brass, 7=coffee_mug, 8=used_oil
    bm = bmesh.new()
    # Brass Vernier Calipers at (0.49, 0.904, -2.30)
    bm_box(bm, (0.49, 0.905, -2.30), (0.22, 0.004, 0.016), rot_euler_gltf=(0, 0.42, 0), mat_idx=6)
    bm_box(bm, (0.41, 0.905, -2.26), (0.014, 0.004, 0.055), rot_euler_gltf=(0, 0.42, 0), mat_idx=6)
    bm_box(bm, (0.46, 0.905, -2.28), (0.014, 0.004, 0.055), rot_euler_gltf=(0, 0.42, 0), mat_idx=6)
    bm_box(bm, (0.48, 0.909, -2.29), (0.052, 0.008, 0.028), rot_euler_gltf=(0, 0.42, 0), mat_idx=1)

    # Precision C-Frame Vernier Micrometer at (-0.49, 0.906, -2.42)
    mic_pts = [(-0.52, 0.909, -2.40), (-0.54, 0.909, -2.44), (-0.52, 0.909, -2.48), (-0.48, 0.909, -2.47)]
    bm_tube_gltf(bm, mic_pts, 0.007, segs=8, mat_idx=2)
    bm_cyl(bm, (-0.45, 0.909, -2.44), 0.009, 0.008, 0.085, axis="X", segs=16, rot_euler_gltf=(0, 0.25, 0), mat_idx=0)
    bm_cyl(bm, (-0.49, 0.909, -2.45), 0.004, 0.004, 0.025, axis="X", segs=10, rot_euler_gltf=(0, 0.25, 0), mat_idx=6)

    # Chrome Click Torque Wrench at (0.62, 0.912, -2.28)
    bm_cyl(bm, (0.62, 0.912, -2.28), 0.010, 0.010, 0.30, axis="X", segs=16, rot_euler_gltf=(0, -0.48, 0), mat_idx=0)
    bm_cyl(bm, (0.49, 0.914, -2.35), 0.018, 0.018, 0.018, axis="Y", segs=18, mat_idx=0)
    bm_cyl(bm, (0.72, 0.912, -2.22), 0.013, 0.013, 0.11, axis="X", segs=16, rot_euler_gltf=(0, -0.48, 0), mat_idx=1)

    # Chrome Socket Rail + 6 graduated sockets
    bm_box(bm, (0.55, 0.904, -2.46), (0.18, 0.006, 0.022), rot_euler_gltf=(0, 0.12, 0), mat_idx=0)
    for k in range(6):
        bm_cyl(bm, (0.48 + k * 0.026, 0.919, -2.46 - k * 0.003), 0.009 + k * 0.0008, 0.009 + k * 0.0008, 0.028, axis="Y", segs=14, mat_idx=0)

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
    bm_cyl(bm, (mug_x, 0.948, mug_z), 0.042, 0.040, 0.096, axis="Y", segs=22, mat_idx=7)
    bm_cyl(bm, (mug_x, 0.986, mug_z), 0.036, 0.036, 0.006, axis="Y", segs=20, mat_idx=8)  # dark coffee meniscus
    mug_handle = [
        (mug_x + 0.038, 0.974, mug_z), (mug_x + 0.062, 0.968, mug_z),
        (mug_x + 0.065, 0.946, mug_z), (mug_x + 0.060, 0.925, mug_z), (mug_x + 0.038, 0.922, mug_z)
    ]
    bm_tube_gltf(bm, mug_handle, 0.006, segs=8, mat_idx=7)

    # Sculpted Rumpled Canvas Shop Rags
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
    _add_crumpled_rag(bm, -0.54, -2.23, 0.085, 0.068, 1.4, midx=3)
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
        [mats["chrome"], mats["rubber_black"], mats["dark_iron"], mats["rag_cloth"],
         mats["tool_red"], mats["akro_blue"], mats["brass"], mats["coffee_mug"], mats["used_oil"]],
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

    # Perforated Metal Pegboard (0.0, 1.62, -3.10) + 3D Tool Array
    peg_bm = bmesh.new()
    bm_box(peg_bm, (0.0, 1.62, -3.11), (1.65, 0.85, 0.018), mat_idx=0)
    uv_l = peg_bm.loops.layers.uv.verify()
    for f in peg_bm.faces:
        for lp in f.loops:
            v = lp.vert.co
            lp[uv_l].uv = ((v.x + 0.825) / 1.65, (v.z - 1.195) / 0.85)
    objs.append(finish_obj("pegboard_panel", peg_bm, [mats["pegboard"]], smooth_angle=30.0, custom_uv=True))

    bm = bmesh.new()
    bm_box(bm, (0.0, 2.045, -3.10), (1.67, 0.024, 0.032), mat_idx=1)
    bm_box(bm, (0.0, 1.195, -3.10), (1.67, 0.024, 0.032), mat_idx=1)
    bm_box(bm, (-0.825, 1.62, -3.10), (0.024, 0.87, 0.032), mat_idx=1)
    bm_box(bm, (+0.825, 1.62, -3.10), (0.024, 0.87, 0.032), mat_idx=1)
    for i in range(11):
        wx = -0.68 + i * 0.136
        sz_f = 0.72 + 0.45 * (abs(i - 5) / 5.0)
        wlen = 0.24 * sz_f
        wy_top = 1.93
        bm_cyl(bm, (wx, wy_top, -3.08), 0.004, 0.004, 0.04, axis="Z", segs=6, mat_idx=1)
        bm_box(bm, (wx, wy_top - wlen * 0.5, -3.07), (0.013 * sz_f, wlen * 0.88, 0.006), mat_idx=0)
        r_box = 0.015 * sz_f
        ring_pts = [(wx + r_box * math.cos(2 * math.pi * k / 12), wy_top + r_box * math.sin(2 * math.pi * k / 12), -3.07) for k in range(13)]
        bm_tube_gltf(bm, ring_pts, 0.0045 * sz_f, segs=6, mat_idx=0)
        jy = wy_top - wlen
        bm_box(bm, (wx, jy + 0.006 * sz_f, -3.07), (0.028 * sz_f, 0.014 * sz_f, 0.007), mat_idx=0)
        bm_box(bm, (wx - 0.013 * sz_f, jy - 0.009 * sz_f, -3.07), (0.009 * sz_f, 0.022 * sz_f, 0.007), rot_euler_gltf=(0, 0, -0.18), mat_idx=0)
        bm_box(bm, (wx + 0.013 * sz_f, jy - 0.009 * sz_f, -3.07), (0.009 * sz_f, 0.022 * sz_f, 0.007), rot_euler_gltf=(0, 0, +0.18), mat_idx=0)
    for idx_p, px in enumerate((-0.56, -0.38, -0.20)):
        bm_cyl(bm, (px, 1.50, -3.075), 0.010, 0.010, 0.012, axis="Z", segs=12, mat_idx=1)
        bm_box(bm, (px - 0.008, 1.545, -3.075), (0.010, 0.07, 0.009), rot_euler_gltf=(0, 0, -0.10), mat_idx=0)
        bm_box(bm, (px + 0.008, 1.545, -3.075), (0.010, 0.07, 0.009), rot_euler_gltf=(0, 0, +0.10), mat_idx=0)
        hmat = 2 if idx_p != 1 else 3
        bm_box(bm, (px - 0.016, 1.41, -3.075), (0.012, 0.13, 0.012), rot_euler_gltf=(0, 0, +0.14), mat_idx=hmat)
        bm_box(bm, (px + 0.016, 1.41, -3.075), (0.012, 0.13, 0.012), rot_euler_gltf=(0, 0, -0.14), mat_idx=hmat)
    bm_box(bm, (0.36, 1.48, -3.075), (0.58, 0.014, 0.032), mat_idx=1)
    for k in range(6):
        sx = 0.12 + k * 0.096
        h_col = 2 if k % 2 == 0 else 3
        bm_cyl(bm, (sx, 1.54, -3.07), 0.014, 0.012, 0.105, axis="Y", segs=12, mat_idx=h_col)
        bm_cyl(bm, (sx, 1.40, -3.07), 0.0035, 0.0035, 0.16 + 0.015 * k, axis="Y", segs=8, mat_idx=0)
    objs.append(finish_obj("pegboard_tools", bm, [mats["chrome"], mats["dark_iron"], mats["tool_red"], mats["rubber_black"]], uv_scale=4.0, smooth_angle=35.0))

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
# 3. Sculpted Realistic 2010s Mid-Size Sedan with Curved Bodywork & Open Engine Bay (prop_car)
# ---------------------------------------------------------------------------
def build_parked_car(mats):
    """
    Sculpted 2010s mid-size 4-door sedan at (-1.85, 0.0, 0.35), angled toward the workbench.
    Features curved lofted bodywork, hood creases, sloped A/B/C pillars with dark tinted glass & interior,
    recessed 5-spoke alloys + brake rotors + grooved tires, chrome grille slats, multi-lens headlights + amber
    turn reflectors, side mirrors, door seams, wiper blades, underbody skirt, and dense open engine bay!
    """
    bm = bmesh.new()
    # Material indices:
    # 0=car_paint, 1=tire_rubber, 2=chrome, 3=car_glass, 4=headlight_glass,
    # 5=taillight_red, 6=dark_iron, 7=brass, 8=tool_red, 9=amber_lens,
    # 10=brushed_alum, 11=car_interior

    def _add_lofted_shell(tbm, stations, mat_idx=0, cap_start=True, cap_end=True):
        """Build a smooth sculpted hull by lofting symmetric (x, y) cross-section loops along Z stations."""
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

    # 1. Sculpted 4 Wheels: Grooved Rubber Tires + Recessed 5-Spoke Alloy Wheels + Brake Rotors & Calipers
    wheel_coords = [(-0.79, 0.315, -1.28), (+0.79, 0.315, -1.28), (-0.79, 0.315, +1.24), (+0.79, 0.315, +1.24)]
    for wx, wy, wz in wheel_coords:
        side = 1.0 if wx > 0 else -1.0
        # Grooved tire tread bands (3 circumferential tread ribs with recessed rain grooves!)
        bm_cyl(bm, (wx, wy, wz), 0.315, 0.315, 0.165, axis="X", segs=36, mat_idx=1)
        for gx_off in (-0.042, 0.0, +0.042):
            bm_cyl(bm, (wx + gx_off, wy, wz), 0.307, 0.307, 0.012, axis="X", segs=36, mat_idx=6)
        # Sculpted rounded tire sidewalls
        bm_cyl(bm, (wx + side * 0.095, wy, wz), 0.315, 0.270, 0.036, axis="X", segs=36, mat_idx=1)
        bm_cyl(bm, (wx - side * 0.095, wy, wz), 0.270, 0.315, 0.036, axis="X", segs=36, mat_idx=1)
        # Recessed alloy rim barrel + machined outer rim lip
        r_lip = 0.212
        lip_pts = [(wx + side * 0.112, wy + r_lip * math.cos(2 * math.pi * k / 28), wz + r_lip * math.sin(2 * math.pi * k / 28)) for k in range(29)]
        bm_tube_gltf(bm, lip_pts, 0.013, segs=8, mat_idx=2)
        bm_cyl(bm, (wx - side * 0.015, wy, wz), 0.200, 0.200, 0.095, axis="X", segs=24, mat_idx=6)
        # Ventilated steel brake rotor + red caliper
        bm_cyl(bm, (wx + side * 0.055, wy, wz), 0.155, 0.155, 0.018, axis="X", segs=28, mat_idx=10)
        bm_beveled_box(bm, (wx + side * 0.068, wy + 0.02, wz + 0.115), (0.040, 0.105, 0.058), bevel_w=0.008, segs=2, mat_idx=8)
        # 5 sculptural alloy spokes + center lug hub (proud of inner barrel so all 5 spokes read crisply!)
        bm_cyl(bm, (wx + side * 0.098, wy, wz), 0.050, 0.046, 0.036, axis="X", segs=18, mat_idx=2)
        for sp in range(5):
            ang = 2.0 * math.pi * sp / 5.0
            sy = wy + 0.125 * math.cos(ang)
            sz = wz + 0.125 * math.sin(ang)
            bm_beveled_box(bm, (wx + side * 0.104, sy, sz), (0.018, 0.168, 0.034), rot_euler_gltf=(ang, 0, 0), bevel_w=0.004, segs=1, mat_idx=2)
            ly = wy + 0.032 * math.cos(ang)
            lz = wz + 0.032 * math.sin(ang)
            bm_cyl(bm, (wx + side * 0.116, ly, lz), 0.007, 0.007, 0.010, axis="X", segs=6, mat_idx=6)

    # 2. Underbody Shadow Skirt & Rocker Sill Pan (grounds the sedan cleanly onto concrete!)
    bm_box(bm, (0.0, 0.24, +0.02), (1.56, 0.12, 3.84), mat_idx=6)
    bm_box(bm, (0.0, 0.40, +0.02), (1.58, 0.24, 3.88), mat_idx=6)
    for sx in (-0.84, +0.84):
        bm_beveled_box(bm, (sx, 0.26, -0.02), (0.10, 0.12, 1.85), bevel_w=0.025, segs=2, mat_idx=0)  # painted rocker skirts

    # 3. Sculpted Lofted Mid-to-Rear Sedan Lower Body (curved tumblehome doors, flared rear quarters, tapered trunk!)
    def _body_profile(half_w, y_bot, y_mid, y_belt, crown_w):
        return [
            (-half_w * 0.90, y_bot),
            (-half_w * 1.00, y_mid),
            (-half_w * 0.96, y_belt - 0.06),
            (-crown_w, y_belt),
            (+crown_w, y_belt),
            (+half_w * 0.96, y_belt - 0.06),
            (+half_w * 1.00, y_mid),
            (+half_w * 0.90, y_bot),
        ]

    rear_body_stations = [
        (-0.74, _body_profile(0.86, 0.24, 0.56, 0.91, 0.72)),   # firewall / A-pillar cowl base
        (-0.10, _body_profile(0.88, 0.24, 0.58, 0.93, 0.74)),   # front door shoulder
        (+0.68, _body_profile(0.89, 0.25, 0.60, 0.95, 0.74)),   # rear door / quarter flare
        (+1.38, _body_profile(0.88, 0.28, 0.63, 0.97, 0.72)),   # rear arch haunch
        (+1.94, _body_profile(0.84, 0.34, 0.64, 0.94, 0.68)),   # trunk rear edge
        (+2.08, _body_profile(0.76, 0.36, 0.58, 0.84, 0.60)),   # tapered rear bumper fascia
    ]
    _add_lofted_shell(bm, rear_body_stations, mat_idx=0, cap_start=True, cap_end=True)

    # 4. Sculpted Curved Front Fenders (flanking open engine bay!) with Wheel-Arch Cutout Flares
    for side in (-1.0, +1.0):
        fender_stations = [
            (-1.98, [(side * 0.64, 0.42), (side * 0.80, 0.44), (side * 0.83, 0.62), (side * 0.78, 0.78), (side * 0.64, 0.80)]),
            (-1.62, [(side * 0.66, 0.44), (side * 0.86, 0.48), (side * 0.88, 0.66), (side * 0.82, 0.84), (side * 0.66, 0.86)]),
            (-1.26, [(side * 0.68, 0.66), (side * 0.87, 0.68), (side * 0.88, 0.76), (side * 0.82, 0.88), (side * 0.68, 0.89)]),
            (-0.92, [(side * 0.66, 0.44), (side * 0.86, 0.46), (side * 0.88, 0.66), (side * 0.82, 0.90), (side * 0.66, 0.91)]),
            (-0.72, [(side * 0.65, 0.28), (side * 0.85, 0.32), (side * 0.87, 0.62), (side * 0.81, 0.91), (side * 0.65, 0.92)]),
        ]
        # Flip winding on left side so normals always point outward
        if side < 0:
            fender_stations = [(z, list(reversed(pts))) for z, pts in fender_stations]
        _add_lofted_shell(bm, fender_stations, mat_idx=0, cap_start=True, cap_end=True)

    # Sculpted Wheel-Arch Lip Flares & Dark Inner Fender Liners
    for wx, wy, wz in wheel_coords:
        side = 1.0 if wx > 0 else -1.0
        arch_pts = [(wx + side * 0.095, wy + 0.36 * math.sin(math.pi * k / 16), wz + 0.36 * math.cos(math.pi * k / 16)) for k in range(17)]
        bm_tube_gltf(bm, arch_pts, 0.024, segs=10, mat_idx=0)
        bm_cyl(bm, (wx - side * 0.06, wy + 0.04, wz), 0.35, 0.35, 0.22, axis="X", segs=24, mat_idx=6)

    # 5. Sculpted Contoured Front Fascia, Chrome-Slatted Grille, Multi-Lens Headlights & Amber Turn Reflectors
    bumper_stations = [
        (-2.14, [(-0.62, 0.24), (-0.74, 0.32), (-0.76, 0.46), (-0.70, 0.56), (+0.70, 0.56), (+0.76, 0.46), (+0.74, 0.32), (+0.62, 0.24)]),
        (-2.02, [(-0.74, 0.22), (-0.85, 0.32), (-0.87, 0.50), (-0.82, 0.68), (+0.82, 0.68), (+0.87, 0.50), (+0.85, 0.32), (+0.74, 0.22)]),
        (-1.86, [(-0.78, 0.22), (-0.87, 0.34), (-0.88, 0.54), (-0.82, 0.78), (+0.82, 0.78), (+0.88, 0.54), (+0.87, 0.34), (+0.78, 0.22)]),
    ]
    _add_lofted_shell(bm, bumper_stations, mat_idx=0, cap_start=True, cap_end=True)
    # Lower matte black air-dam lip, intake honeycomb & fog light pockets
    bm_beveled_box(bm, (0.0, 0.22, -2.06), (1.44, 0.065, 0.14), bevel_w=0.015, segs=2, mat_idx=6)
    bm_box(bm, (0.0, 0.36, -2.12), (0.88, 0.12, 0.04), mat_idx=6)
    bm_box(bm, (0.0, 0.35, -2.148), (0.31, 0.15, 0.012), mat_idx=4)  # front plate
    for fx in (-0.58, +0.58):
        bm_cyl(bm, (fx, 0.35, -2.11), 0.042, 0.036, 0.035, axis="Z", segs=16, mat_idx=6)
        bm_cyl(bm, (fx, 0.35, -2.125), 0.030, 0.030, 0.012, axis="Z", segs=16, mat_idx=4)

    # Upper Chrome-Trimmed Slatted Grille + Emblem
    bm_beveled_box(bm, (0.0, 0.62, -2.04), (0.76, 0.16, 0.05), bevel_w=0.012, segs=2, mat_idx=6)
    bm_box(bm, (0.0, 0.70, -2.055), (0.76, 0.016, 0.025), mat_idx=2)
    bm_box(bm, (0.0, 0.54, -2.055), (0.76, 0.016, 0.025), mat_idx=2)
    for gy in (0.58, 0.62, 0.66):
        bm_box(bm, (0.0, gy, -2.060), (0.72, 0.012, 0.020), mat_idx=2)
    bm_cyl(bm, (0.0, 0.62, -2.068), 0.036, 0.036, 0.014, axis="Z", segs=18, mat_idx=2)

    # Multi-Lens Recessed Glass Headlights (dark housing + dual chrome reflector bowls + amber turn corner!)
    for side in (-1.0, +1.0):
        hx = side * 0.57
        bm_beveled_box(bm, (hx, 0.63, -2.02), (0.32, 0.14, 0.06), rot_euler_gltf=(0, side * -0.14, 0), bevel_w=0.014, segs=2, mat_idx=6)
        # Dual projector chrome reflector bowls inside lens
        bm_cyl(bm, (hx - side * 0.06, 0.63, -2.035), 0.044, 0.032, 0.028, axis="Z", segs=18, mat_idx=2)
        bm_cyl(bm, (hx + side * 0.05, 0.63, -2.025), 0.036, 0.026, 0.026, axis="Z", segs=18, mat_idx=2)
        # Outer curved clear glass headlight lens cover
        bm_beveled_box(bm, (hx, 0.63, -2.048), (0.31, 0.132, 0.020), rot_euler_gltf=(0, side * -0.14, 0), bevel_w=0.010, segs=2, mat_idx=4)
        # Wraparound Amber Turn Signal Reflector
        bm_beveled_box(bm, (side * 0.77, 0.63, -1.98), (0.10, 0.125, 0.095), rot_euler_gltf=(0, side * -0.42, 0), bevel_w=0.012, segs=2, mat_idx=9)

    # Rear Taillights + Exhaust Tip
    for side in (-1.0, +1.0):
        bm_beveled_box(bm, (side * 0.60, 0.72, +2.01), (0.36, 0.14, 0.04), rot_euler_gltf=(0, side * 0.14, 0), bevel_w=0.012, segs=2, mat_idx=5)
    bm_cyl(bm, (+0.52, 0.25, +2.06), 0.034, 0.034, 0.14, axis="Z", segs=16, mat_idx=2)

    # Door Panel Seams, Moldings, Recessed Handles & Sculpted Side Mirrors
    for side in (-1.0, +1.0):
        sx = side * 0.885
        # Subtle lower chrome belt trim & protective molding
        bm_box(bm, (sx, 0.56, +0.16), (0.014, 0.028, 2.38), mat_idx=1)
        bm_box(bm, (side * 0.825, 0.92, +0.26), (0.012, 0.014, 1.66), mat_idx=2)  # chrome window beltline
        # Vertical door seam gap lines (front fender, B-pillar, rear door)
        for seam_z in (-0.66, +0.24, +1.06):
            bm_box(bm, (sx, 0.60, seam_z), (0.012, 0.60, 0.008), mat_idx=6)
        # Sculpted door pull handles
        for dz in (-0.12, +0.68):
            bm_beveled_box(bm, (sx + side * 0.008, 0.80, dz), (0.028, 0.026, 0.12), bevel_w=0.008, segs=2, mat_idx=0)
        # Side Wing Mirror on sculpted stalk
        bm_box(bm, (side * 0.84, 0.95, -0.54), (0.09, 0.032, 0.055), rot_euler_gltf=(0, 0, side * 0.22), mat_idx=6)
        bm_beveled_box(bm, (side * 0.92, 0.97, -0.56), (0.14, 0.095, 0.075), bevel_w=0.022, segs=3, mat_idx=0)

    # 6. Sculpted Greenhouse Cabin (curved sloped A/B/C pillars, smooth roof, dark tinted glass & visible cabin interior!)
    cabin_glass_stations = [
        (-0.68, [(-0.70, 0.92), (-0.70, 0.94), (+0.70, 0.94), (+0.70, 0.92)]),
        (-0.18, [(-0.62, 0.94), (-0.59, 1.32), (+0.59, 1.32), (+0.62, 0.94)]),
        (+0.66, [(-0.62, 0.95), (-0.58, 1.33), (+0.58, 1.33), (+0.62, 0.95)]),
        (+1.26, [(-0.68, 0.96), (-0.65, 0.98), (+0.65, 0.98), (+0.68, 0.96)]),
    ]
    _add_lofted_shell(bm, cabin_glass_stations, mat_idx=3, cap_start=True, cap_end=True)

    # Smooth crowned roof cap overlapping top of cabin glass
    roof_stations = [
        (-0.22, [(-0.61, 1.31), (-0.54, 1.36), (0.0, 1.385), (+0.54, 1.36), (+0.61, 1.31)]),
        (+0.22, [(-0.62, 1.32), (-0.55, 1.38), (0.0, 1.405), (+0.55, 1.38), (+0.62, 1.32)]),
        (+0.70, [(-0.60, 1.31), (-0.53, 1.36), (0.0, 1.380), (+0.53, 1.36), (+0.60, 1.31)]),
    ]
    _add_lofted_shell(bm, roof_stations, mat_idx=0, cap_start=True, cap_end=True)

    # Sculpted A / B / C Roof Pillars (paint-matched A & C, gloss-black B!)
    for side in (-1.0, +1.0):
        # Sloped A-pillar
        bm_tube_gltf(bm, [(side * 0.72, 0.91, -0.66), (side * 0.61, 1.32, -0.18)], 0.032, segs=10, mat_idx=0)
        # Roof rail arch
        bm_tube_gltf(bm, [(side * 0.61, 1.32, -0.18), (side * 0.61, 1.33, +0.26), (side * 0.60, 1.31, +0.70)], 0.030, segs=10, mat_idx=0)
        # Gloss-black B-pillar divider
        bm_box(bm, (side * 0.64, 1.13, +0.24), (0.045, 0.39, 0.075), mat_idx=6)
        # Swept C-pillar
        bm_tube_gltf(bm, [(side * 0.60, 1.31, +0.70), (side * 0.70, 0.96, +1.22)], 0.048, segs=10, mat_idx=0)

    # Windshield Cowl & Twin Wiper Blades
    bm_box(bm, (0.0, 0.92, -0.71), (1.42, 0.035, 0.12), mat_idx=6)
    bm_tube_gltf(bm, [(-0.48, 0.945, -0.72), (-0.12, 0.955, -0.69), (+0.04, 0.952, -0.69)], 0.007, segs=6, mat_idx=1)
    bm_tube_gltf(bm, [(+0.08, 0.945, -0.72), (+0.42, 0.955, -0.69), (+0.56, 0.952, -0.69)], 0.007, segs=6, mat_idx=1)

    # Subtle Interior Cabin Silhouettes (dashboard, steering wheel, front seat headrests)
    bm_beveled_box(bm, (0.0, 0.92, -0.42), (1.24, 0.18, 0.32), bevel_w=0.03, segs=2, mat_idx=11)
    bm_cyl(bm, (-0.34, 1.00, -0.26), 0.14, 0.14, 0.025, axis="Z", segs=18, rot_euler_gltf=(0.35, 0, 0), mat_idx=11)
    for sx in (-0.34, +0.34):
        bm_beveled_box(bm, (sx, 1.06, +0.22), (0.36, 0.28, 0.12), bevel_w=0.03, segs=2, mat_idx=11)
        bm_beveled_box(bm, (sx, 1.24, +0.24), (0.20, 0.14, 0.09), bevel_w=0.03, segs=2, mat_idx=11)

    # 7. PROPPED-OPEN SCULPTED HOOD (raised twin character creases + stamped underside X-ribs + prop rod!)
    hood_bm = bmesh.new()
    # Build sculpted hood in local space centered on rear hinge (0, 0, 0), extending forward (-Z) 1.18m
    hood_stations = [
        (0.00, [(-0.68, 0.00), (-0.42, 0.035), (0.0, 0.048), (+0.42, 0.035), (+0.68, 0.00), (+0.68, -0.022), (-0.68, -0.022)]),
        (-0.55, [(-0.66, 0.00), (-0.36, 0.042), (0.0, 0.056), (+0.36, 0.042), (+0.66, 0.00), (+0.66, -0.022), (-0.66, -0.022)]),
        (-1.05, [(-0.62, -0.01), (-0.32, 0.028), (0.0, 0.038), (+0.32, 0.028), (+0.62, -0.01), (+0.62, -0.030), (-0.62, -0.030)]),
        (-1.18, [(-0.56, -0.035), (-0.28, -0.005), (0.0, 0.004), (+0.28, -0.005), (+0.56, -0.035), (+0.56, -0.052), (-0.56, -0.052)]),
    ]
    _add_lofted_shell(hood_bm, hood_stations, mat_idx=0, cap_start=True, cap_end=True)
    # Underside stamped matte-dark structural reinforcement ribs
    bm_box(hood_bm, (0.0, -0.030, -0.58), (1.18, 0.018, 0.96), mat_idx=6)
    bm_box(hood_bm, (0.0, -0.038, -0.56), (0.08, 0.020, 0.90), mat_idx=6)
    bm_box(hood_bm, (0.0, -0.038, -0.56), (1.10, 0.020, 0.08), mat_idx=6)
    # Transform hood to hinge at (0, 0.91, -0.76) pitched open +40 deg!
    m_hood = Matrix.Translation(g2b(0.0, 0.91, -0.76)) @ Matrix.Rotation(math.radians(40.0), 4, "X")
    bmesh.ops.transform(hood_bm, matrix=m_hood, verts=hood_bm.verts)
    me_h = bpy.data.meshes.new("_tmp_car_hood")
    hood_bm.to_mesh(me_h)
    hood_bm.free()
    bm.from_mesh(me_h)
    bpy.data.meshes.remove(me_h)
    # Steel hood prop rod
    bm_tube_gltf(bm, [(+0.58, 0.80, -1.78), (+0.54, 1.48, -1.56)], 0.007, segs=8, mat_idx=2)

    # 8. DENSE HYPER-DETAILED OPEN ENGINE BAY (inline-4 valve cover, coils, intake runners, radiator, hoses, battery!)
    bm_box(bm, (0.0, 0.48, -1.38), (1.28, 0.06, 1.08), mat_idx=6)
    bm_box(bm, (-0.06, 0.66, -1.32), (0.58, 0.34, 0.44), mat_idx=6)
    bm_beveled_box(bm, (-0.06, 0.85, -1.30), (0.52, 0.095, 0.28), bevel_w=0.016, segs=2, mat_idx=10)
    # 4 individual coil-on-plug packs + oil cap
    for ry in range(4):
        bm_cyl(bm, (-0.24 + ry * 0.12, 0.905, -1.30), 0.022, 0.022, 0.032, axis="Y", segs=14, mat_idx=1)
        # 4 curved aluminum intake manifold runners arching behind valve cover
        rx_p = -0.24 + ry * 0.12
        bm_tube_gltf(bm, [(rx_p, 0.84, -1.18), (rx_p, 0.89, -1.10), (rx_p, 0.81, -1.04)], 0.018, segs=8, mat_idx=10)
    bm_cyl(bm, (+0.16, 0.908, -1.35), 0.026, 0.026, 0.024, axis="Y", segs=16, mat_idx=9)
    bm_cyl(bm, (-0.06, 0.81, -1.04), 0.052, 0.052, 0.50, axis="X", segs=16, mat_idx=10)
    # Strut tower domes & chrome strut brace
    for sx in (-0.60, +0.60):
        bm_cyl(bm, (sx, 0.82, -1.16), 0.09, 0.075, 0.10, axis="Y", segs=18, mat_idx=6)
    bm_tube_gltf(bm, [(-0.60, 0.88, -1.16), (-0.42, 0.93, -1.12), (+0.42, 0.93, -1.12), (+0.60, 0.88, -1.16)], 0.014, segs=10, mat_idx=2)
    # Front Radiator Core + Top Aluminum Tank + Brass Pressure Cap
    bm_box(bm, (0.0, 0.64, -1.84), (0.98, 0.34, 0.075), mat_idx=6)
    bm_box(bm, (0.0, 0.82, -1.84), (0.98, 0.045, 0.085), mat_idx=10)
    bm_cyl(bm, (+0.28, 0.855, -1.84), 0.032, 0.032, 0.022, axis="Y", segs=16, mat_idx=7)
    # Upper & Lower Rubber Coolant Hoses + Brass Hose Clamps
    bm_tube_gltf(bm, [(+0.18, 0.82, -1.38), (+0.26, 0.84, -1.58), (+0.20, 0.81, -1.80)], 0.024, segs=12, mat_idx=1)
    bm_tube_gltf(bm, [(-0.28, 0.72, -1.42), (-0.36, 0.74, -1.64), (-0.32, 0.78, -1.80)], 0.022, segs=12, mat_idx=1)
    bm_cyl(bm, (+0.22, 0.82, -1.76), 0.028, 0.028, 0.016, axis="Z", segs=14, mat_idx=7)
    # 12V Battery + Red Positive Terminal + Coolant Overflow Tank + Airbox + Alternator
    bm_beveled_box(bm, (+0.44, 0.68, -1.52), (0.24, 0.22, 0.18), bevel_w=0.012, segs=2, mat_idx=1)
    bm_box(bm, (+0.48, 0.80, -1.48), (0.045, 0.035, 0.045), mat_idx=8)
    bm_beveled_box(bm, (-0.45, 0.70, -1.56), (0.26, 0.22, 0.26), bevel_w=0.015, segs=2, mat_idx=1)
    bm_tube_gltf(bm, [(-0.44, 0.78, -1.42), (-0.42, 0.82, -1.20), (-0.28, 0.81, -1.08)], 0.038, segs=12, mat_idx=1)
    bm_cyl(bm, (+0.26, 0.73, -1.26), 0.072, 0.072, 0.11, axis="X", segs=16, mat_idx=10)

    obj = finish_obj(
        "prop_car",
        bm,
        [mats["car_paint"], mats["tire_rubber"], mats["chrome"], mats["car_glass"],
         mats["headlight_glass"], mats["taillight_red"], mats["dark_iron"], mats["brass"],
         mats["tool_red"], mats["amber_lens"], mats["brushed_alum"], mats["car_interior"]],
        loc_gltf=(-1.85, 0.0, 0.35),
        uv_scale=0.6,
        smooth_angle=44.0,
    )
    obj.rotation_euler = (0.0, 0.0, math.radians(-16.0))
    return obj


# ---------------------------------------------------------------------------
# 4. Rich Garage Dressing: Branded Shelving, Red Tool Chest, Jack Stands, Oil Pan, Fan, Cord
# ---------------------------------------------------------------------------
def build_garage_dressing(mats):
    objs = []

    # Industrial Steel Shelving Unit (2.48, 0.0, -2.52) with Branded Bottles, Aerosol Cans, Red Rags & Labeled Bins!
    # Mat indices:
    # 0=galv_steel, 1=dark_iron, 2=label_motor_oil, 3=label_brake_cleaner, 4=label_coolant,
    # 5=label_wd_lube, 6=label_parts_bin, 7=red_shop_rag, 8=cardboard, 9=chrome, 10=rubber_black, 11=coolant_bottle
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()

    for ux in (-0.54, +0.54):
        for uz in (-0.23, +0.23):
            bm_box(bm, (ux, 1.025, uz), (0.042, 2.05, 0.042), mat_idx=0)
    shelf_ys = [0.16, 0.64, 1.14, 1.62, 2.02]
    for sy in shelf_ys:
        bm_box(bm, (0.0, sy, 0.0), (1.12, 0.032, 0.48), mat_idx=0)

    # Shelf 1 (y=0.18): Corrugated Parts Bins with Printed Stock Labels ("6061-T6 BILLET" & "M6 FASTENERS")!
    def _add_labeled_bin(bx, by, bz, sx, sy, sz, top_half=True):
        bm_box(bm, (bx, by, bz), (sx, sy, sz), mat_idx=8)
        # Front printed stock label placard (8mm proud & 6mm thick so zero shadow acne!)
        faces = bm_box(bm, (bx, by, bz + sz * 0.5 + 0.008), (sx * 0.86, sy * 0.82, 0.006), mat_idx=6)
        v0, v1 = (0.52, 0.98) if top_half else (0.02, 0.48)
        for f in faces:
            for lp in f.loops:
                v = lp.vert.co
                uu = np.clip((v.x - (bx - sx * 0.43)) / (sx * 0.86), 0.0, 1.0)
                vv = v0 + (v1 - v0) * np.clip((v.z - (by - sy * 0.41)) / (sy * 0.82), 0.0, 1.0)
                lp[uv_l].uv = (uu, vv)

    _add_labeled_bin(-0.34, 0.29, 0.02, 0.30, 0.22, 0.38, top_half=True)
    _add_labeled_bin(0.00, 0.29, 0.02, 0.30, 0.22, 0.38, top_half=False)
    _add_labeled_bin(+0.34, 0.29, 0.02, 0.30, 0.22, 0.38, top_half=True)
    # Dark industrial plastic trays stacked above
    for bx in (-0.34, +0.34):
        bm_box(bm, (bx, 0.48, 0.02), (0.28, 0.14, 0.34), mat_idx=1)

    # Shelf 2 (y=0.66): Branded Aerosol Cans (BRAKE CLEANER red/white, WD-82 PENETRATING OIL navy/gold) + Red Shop Rags Stack!
    cans = [
        (-0.42, 0.06, 0.036, 0.22, 3, 10, -18.0),  # BRAKE CLEANER
        (-0.32, 0.02, 0.036, 0.23, 3, 10, -28.0),  # BRAKE CLEANER
        (-0.21, 0.08, 0.034, 0.21, 5, 9, -12.0),   # PENETRATING OIL
        (-0.11, 0.03, 0.034, 0.21, 5, 9, -24.0),   # PENETRATING OIL
        (+0.01, 0.06, 0.038, 0.24, 3, 10, -20.0),  # BRAKE CLEANER
    ]
    for cx, cz, r, h, midx, cap_m, yaw in cans:
        bm_labeled_can(bm, (cx, 0.66 + h * 0.5, cz), r, h, mat_idx=midx, cap_mat_idx=cap_m, yaw_deg=yaw)

    # Folded RED SHOP RAGS cloth stack on right half of Shelf 2!
    for rk in range(5):
        ry = 0.682 + rk * 0.026
        ox = 0.30 + 0.008 * math.sin(rk * 1.9)
        oz = 0.02 + 0.008 * math.cos(rk * 2.3)
        bm_beveled_box(bm, (ox, ry, oz), (0.28, 0.024, 0.24), rot_euler_gltf=(0, 0.08 * math.sin(rk), 0), bevel_w=0.007, segs=2, mat_idx=7)

    # Shelf 3 (y=1.16): Sculpted 5-Quart Branded 5W-30 MOTOR OIL Jugs + COOLANT 50/50 Emerald Jugs!
    bm_labeled_jug(bm, (-0.38, 1.29, 0.02), (0.17, 0.25, 0.11), mat_idx=2, cap_mat_idx=10, yaw_deg=10.0)
    bm_labeled_jug(bm, (-0.16, 1.29, -0.02), (0.17, 0.25, 0.11), mat_idx=2, cap_mat_idx=10, yaw_deg=-6.0)
    bm_labeled_jug(bm, (+0.08, 1.29, 0.03), (0.18, 0.26, 0.115), mat_idx=4, cap_mat_idx=11, yaw_deg=14.0)
    bm_labeled_jug(bm, (+0.32, 1.29, -0.01), (0.18, 0.26, 0.115), mat_idx=4, cap_mat_idx=11, yaw_deg=-10.0)

    # Shelf 4 (y=1.64): Labeled Fastener/Billet Carton + Aerosol Cans
    _add_labeled_bin(-0.24, 1.78, 0.0, 0.44, 0.28, 0.36, top_half=False)
    bm_labeled_can(bm, (+0.16, 1.75, 0.04), 0.044, 0.22, mat_idx=5, cap_mat_idx=9, yaw_deg=8.0)
    bm_labeled_can(bm, (+0.32, 1.75, -0.01), 0.042, 0.21, mat_idx=3, cap_mat_idx=10, yaw_deg=-12.0)

    # Top shelf (y=2.04): Stacked shipping cartons
    bm_box(bm, (-0.18, 2.22, 0.0), (0.48, 0.34, 0.40), mat_idx=8)
    bm_box(bm, (+0.30, 2.18, 0.0), (0.36, 0.26, 0.36), mat_idx=8)

    # Box-project ONLY non-labeled shelf structural faces so custom label UVs stay 100% crisp!
    labeled_mats = {2, 3, 4, 5, 6}
    for f in bm.faces:
        if f.material_index not in labeled_mats:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                v = lp.vert.co
                if ax >= ay and ax >= az:
                    lp[uv_l].uv = (v.y * 1.5, v.z * 1.5)
                elif ay >= ax and ay >= az:
                    lp[uv_l].uv = (v.x * 1.5, v.z * 1.5)
                else:
                    lp[uv_l].uv = (v.x * 1.5, v.y * 1.5)

    obj_shelf = finish_obj(
        "metal_shelving",
        bm,
        [mats["galv_steel"], mats["dark_iron"], mats["label_motor_oil"], mats["label_brake_cleaner"],
         mats["label_coolant"], mats["label_wd_lube"], mats["label_parts_bin"], mats["red_shop_rag"],
         mats["cardboard"], mats["chrome"], mats["rubber_black"], mats["coolant_bottle"]],
        loc_gltf=(2.48, 0.0, -2.52),
        smooth_angle=35.0,
        custom_uv=True,
    )
    obj_shelf.rotation_euler = (0.0, 0.0, math.radians(-24.0))
    objs.append(obj_shelf)

    # Red Rolling Steel Mechanics Tool Chest (-2.85, 0.0, -1.95) with Brushed Aluminum Drawer Pulls!
    bm = bmesh.new()
    for cx in (-0.34, +0.34):
        for cz in (-0.18, +0.18):
            bm_cyl(bm, (cx, 0.045, cz), 0.045, 0.045, 0.032, axis="X", segs=14, mat_idx=1)
            bm_box(bm, (cx, 0.075, cz), (0.045, 0.04, 0.045), mat_idx=2)
    bm_beveled_box(bm, (0.0, 0.538, 0.0), (0.86, 0.885, 0.48), bevel_w=0.012, segs=2, mat_idx=0)
    bm_box(bm, (0.0, 0.985, 0.0), (0.85, 0.012, 0.47), mat_idx=1)
    drawer_ys = [0.20, 0.34, 0.47, 0.60, 0.72, 0.84]
    drawer_hs = [0.14, 0.11, 0.10, 0.09, 0.085, 0.085]
    for dy, dh in zip(drawer_ys, drawer_hs):
        bm_box(bm, (0.0, dy, +0.244), (0.78, dh - 0.012, 0.014), mat_idx=0)
        bm_box(bm, (0.0, dy + dh * 0.25, +0.254), (0.74, 0.016, 0.012), mat_idx=2)
    bm_tube_gltf(bm, [(+0.43, 0.88, -0.14), (+0.50, 0.88, -0.14), (+0.50, 0.88, +0.14), (+0.43, 0.88, +0.14)], 0.011, segs=10, mat_idx=2)
    bm_beveled_box(bm, (0.0, 1.18, -0.04), (0.76, 0.38, 0.36), bevel_w=0.010, segs=2, mat_idx=0)
    for ty in (1.06, 1.16, 1.26):
        bm_box(bm, (0.0, ty, +0.145), (0.68, 0.075, 0.012), mat_idx=0)
        bm_box(bm, (0.0, ty + 0.015, +0.155), (0.64, 0.014, 0.010), mat_idx=2)
    obj_chest = finish_obj("red_tool_chest", bm, [mats["tool_red"], mats["rubber_black"], mats["brushed_alum"]], loc_gltf=(-2.85, 0.0, -1.95), uv_scale=2.0, smooth_angle=35.0)
    obj_chest.rotation_euler = (0.0, 0.0, math.radians(52.0))
    objs.append(obj_chest)

    # Extra Authentic Garage Storytelling Props:
    # Jack Stands (pair), Oil Drain Pan under car, Floor Coiled Yellow Extension Cord, Oscillating Metal Floor Fan,
    # Red Gas Jerrycan, Wall Fire Extinguisher!
    # Mat indices: 0=tool_red, 1=dark_iron, 2=ext_cord, 3=oil_yellow, 4=used_oil, 5=chrome, 6=rubber_black
    bm = bmesh.new()

    # 1. Red 5-gallon gasoline jerrycan near tool chest (-3.05, 0.0, -1.25)
    bm_beveled_box(bm, (-3.05, 0.22, -1.25), (0.30, 0.44, 0.18), rot_euler_gltf=(0, 0.35, 0), bevel_w=0.018, segs=2, mat_idx=0)
    bm_cyl(bm, (-3.02, 0.47, -1.21), 0.022, 0.018, 0.09, axis="Y", segs=12, rot_euler_gltf=(0.25, 0, 0), mat_idx=3)

    # 2. Wall-mounted Red Fire Extinguisher beside the house door (+3.26, 1.25, +0.05)
    bm_cyl(bm, (3.26, 1.22, 0.05), 0.068, 0.068, 0.42, axis="Y", segs=18, mat_idx=0)
    bm_cyl(bm, (3.26, 1.46, 0.05), 0.022, 0.022, 0.06, axis="Y", segs=12, mat_idx=1)
    bm_box(bm, (3.26, 1.48, 0.10), (0.02, 0.015, 0.10), mat_idx=1)

    # 3. Pair of Heavy-Duty Red Steel Jack Stands near front fender (-0.82, 0.0, -1.28) & (-0.54, 0.0, -1.48)
    for jx, jz, jyaw in ((-0.86, -1.25, 0.3), (-0.58, -1.44, -0.5)):
        # Pyramid steel base (4 angled legs + foot pads)
        for lx, lz in ((-0.09, -0.09), (0.09, -0.09), (-0.09, 0.09), (0.09, 0.09)):
            c_y, s_y = math.cos(jyaw), math.sin(jyaw)
            rx_l = lx * c_y - lz * s_y
            rz_l = lx * s_y + lz * c_y
            bm_tube_gltf(bm, [(jx + rx_l, 0.01, jz + rz_l), (jx + rx_l * 0.32, 0.28, jz + rz_l * 0.32)], 0.012, segs=6, mat_idx=0)
        bm_cyl(bm, (jx, 0.15, jz), 0.088, 0.042, 0.28, axis="Y", segs=4, rot_euler_gltf=(0, jyaw + 0.78, 0), mat_idx=0)
        # Cast-iron ratcheting saddle post
        bm_box(bm, (jx, 0.31, jz), (0.036, 0.14, 0.036), rot_euler_gltf=(0, jyaw, 0), mat_idx=1)
        bm_box(bm, (jx, 0.38, jz), (0.095, 0.022, 0.048), rot_euler_gltf=(0, jyaw, 0), mat_idx=1)

    # 4. Oil Drain Pan tucked under the Sedan's Engine Bay (-1.52, 0.0, -0.78) with Glossy Used Oil Sheen!
    bm_cyl(bm, (-1.52, 0.055, -0.78), 0.21, 0.24, 0.11, axis="Y", segs=24, mat_idx=6)
    bm_cyl(bm, (-1.52, 0.092, -0.78), 0.205, 0.205, 0.012, axis="Y", segs=24, mat_idx=4)  # glossy used oil pool

    # 5. Heavy-Duty Yellow Extension Cord Coiled on Concrete Floor (+1.18, 0.012, -1.62) + Hanging Coil on Wall!
    for k in range(5):
        r_fl = 0.16 + k * 0.022
        pts = [(1.18 + r_fl * math.cos(2 * math.pi * i / 24), 0.012 + (k % 2) * 0.008, -1.62 + r_fl * 0.88 * math.sin(2 * math.pi * i / 24)) for i in range(25)]
        bm_tube_gltf(bm, pts, 0.0075, segs=6, mat_idx=2)
    # Cord tail trailing toward workbench leg
    bm_tube_gltf(bm, [(1.02, 0.012, -1.72), (0.98, 0.012, -2.02), (1.08, 0.012, -2.26)], 0.0075, segs=6, mat_idx=2)

    # 6. Oscillating Industrial Metal Floor Fan (+2.55, 0.0, -0.82, facing inward toward workbench)
    fx, fz = 2.55, -0.82
    bm_cyl(bm, (fx, 0.020, fz), 0.20, 0.16, 0.040, axis="Y", segs=24, mat_idx=1)       # weighted cast base
    bm_cyl(bm, (fx, 0.36, fz), 0.018, 0.016, 0.66, axis="Y", segs=12, mat_idx=5)        # chrome pedestal pole
    bm_cyl(bm, (fx, 0.72, fz), 0.068, 0.056, 0.14, axis="X", segs=18, rot_euler_gltf=(0, 0.45, 0), mat_idx=1)  # motor housing
    # Wire safety cage rings & radial spokes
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
    # 4 metallic fan blades inside cage
    for b_i in range(4):
        ang = b_i * math.pi * 0.5 + 0.3
        bm_box(bm, (fan_center.x, fan_center.y + 0.09 * math.sin(ang), fan_center.z + 0.09 * math.cos(ang)), (0.012, 0.15, 0.065), rot_euler_gltf=(ang, 0.45, 0.25), mat_idx=1)

    objs.append(finish_obj(
        "garage_extras", bm,
        [mats["tool_red"], mats["dark_iron"], mats["ext_cord"], mats["oil_yellow"], mats["used_oil"], mats["chrome"], mats["rubber_black"]],
        uv_scale=3.0, smooth_angle=35.0
    ))

    # 7. Grounded Contact AO Shadow Decals (anchors bench legs, vise, dyno, lamp, chests, shelving, car & wall coves!)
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
    # Floor contact AO: red rolling mechanics tool chest, industrial shelving unit, parked sedan & tires
    _add_ao_quad(-2.85, 0.0020, -1.95, 1.18, 0.78, 52.0)
    _add_ao_quad(2.48, 0.0020, -2.52, 1.48, 0.82, -24.0)
    _add_ao_quad(-1.85, 0.0018, 0.35, 2.15, 4.45, -16.0)
    # Floor contact AO: jack stands, oil drain pan, gas jerrycan, floor fan, coiled extension cord
    _add_ao_quad(-0.86, 0.0022, -1.25, 0.36, 0.36, 18.0)
    _add_ao_quad(-0.58, 0.0022, -1.44, 0.36, 0.36, -28.0)
    _add_ao_quad(-1.52, 0.0022, -0.78, 0.62, 0.62, 0.0)
    _add_ao_quad(-3.05, 0.0022, -1.25, 0.48, 0.36, 20.0)
    _add_ao_quad(2.55, 0.0022, -0.82, 0.56, 0.56, 0.0)
    _add_ao_quad(1.18, 0.0022, -1.62, 0.68, 0.60, 0.0)
    # Floor-to-wall perimeter cove occlusion along back CMU wall and side walls
    _add_ao_quad(0.0, 0.0014, -3.02, 6.80, 0.42, 0.0)
    _add_ao_quad(-3.26, 0.0014, 0.0, 0.40, 6.30, 0.0)
    _add_ao_quad(+3.26, 0.0014, 0.0, 0.40, 6.30, 0.0)
    # Workbench tabletop contact AO: bench vise base, coolant dyno rig, banker's lamp base, mat, ship box, mug, Akro bins
    _add_ao_quad(-1.08, 0.9012, -2.20, 0.30, 0.30, 0.0)
    _add_ao_quad(-0.78, 0.9012, -2.35, 0.36, 0.28, 0.0)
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
            "prop_dyno_rig": {"pos": [-0.78, 0.90, -2.35], "role": "Benchtop thermal-flow dyno test rig"},
            "prop_dyno_needle": {"pos": [-0.73, 1.065, -2.32], "role": "Animated dial needle (rotate Z to sweep into green zone)"},
            "prop_ship_box": {"pos": [0.88, 0.90, -2.42], "role": "Corrugated foam-lined OEM sample shipping box"},
            "prop_ship_lid": {"pos": [0.88, 1.025, -2.53], "role": "Hinged shipping box lid (rotate X to close)"},
            "prop_house_door": {"pos": [3.35, 0.0, 0.80], "role": "Interior house door (click to sleep & advance day)"},
            "prop_car": {"pos": [-1.85, 0.0, 0.35], "role": "Commuter sedan with propped-open hood & cooling loop"},
        },
        "pbrPhotographic": {
            "plates": [
                "oak_workbench_wood.jpg",
                "cinderblock_garage_wall.jpg",
                "epoxy_concrete_floor.jpg",
                "cnc_brushed_steel.jpg",
            ],
            "sobelNormalDerived": True,
            "contactAoGrounded": True,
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
        export_image_quality=82,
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
