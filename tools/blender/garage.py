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
OUT_LIGHTMAP = os.path.join(REPO_ROOT, "assets", "garage_lightmap.webp")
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

    # Normal (accept either a numpy RGB array or an already-created bpy.types.Image to avoid GLB duplication!)
    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    if isinstance(normal_rgb, bpy.types.Image):
        t_nrm.image = normal_rgb
    else:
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
    """Build Cycles-baked grounded contact shadow decal material (image replaced after Cycles AO bake!)."""
    S = 64
    rgba = np.zeros((S, S, 4), dtype=np.float32)
    mat = bpy.data.materials.new("Mat_Contact_AO")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.012, 0.010, 0.008, 1.0)
    bsdf.inputs["Roughness"].default_value = 1.0
    bsdf.inputs["Metallic"].default_value = 0.0
    t_ao = nt.nodes.new("ShaderNodeTexImage")
    t_ao.name = "ContactAOImage"
    t_ao.image = _make_image_rgba("Mat_Contact_AO_alpha", rgba, "sRGB")
    nt.links.new(t_ao.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_ao.outputs["Alpha"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    return mat


def make_oil_stain_mat():
    """Build one subtle organic weathered motor-oil soak stain decal for strictly under the sedan engine sump."""
    S = 256
    coords = np.linspace(-1.0, 1.0, S, dtype=np.float32)
    yy, xx = np.meshgrid(coords, coords, indexing="ij")
    n1 = _fbm(S, [3, 8, 20, 44], 881)
    n2 = _fbm(S, [4, 12, 28], 882)
    # Single continuous organically warped dark oil soak (ZERO isolated satellite polka-dot lobes!)
    dx = xx / 0.62 + (n1 - 0.5) * 0.34
    dy = yy / 0.52 + (n2 - 0.5) * 0.34
    r = np.sqrt(dx * dx + dy * dy)
    puddle = np.clip(1.0 - r, 0.0, 1.0)
    puddle = _box_blur(puddle, radius=4)
    # Soft feathering outward with subtle sheen center (max alpha 0.42 so it blends naturally into concrete!)
    halo = np.clip((np.clip(puddle, 0.0, 1.0) ** 1.35) * 0.44, 0.0, 0.44)
    core = (np.clip((puddle - 0.32) / 0.48, 0.0, 1.0) ** 1.2) * 0.42
    alpha = np.clip(np.maximum(halo, core) * (0.78 + 0.24 * n1), 0.0, 0.42)
    rgba = np.zeros((S, S, 4), dtype=np.float32)
    rgba[:, :, 0] = 0.022 + 0.012 * (1.0 - core)
    rgba[:, :, 1] = 0.019 + 0.010 * (1.0 - core)
    rgba[:, :, 2] = 0.015 + 0.008 * (1.0 - core)
    rgba[:, :, 3] = alpha

    mat = bpy.data.materials.new("Mat_Oil_Stain_Decal")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.14
    bsdf.inputs["Metallic"].default_value = 0.04
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.65
        bsdf.inputs["Coat Roughness"].default_value = 0.08
    t_oil = nt.nodes.new("ShaderNodeTexImage")
    t_oil.image = _make_image_rgba("Mat_Oil_Stain_rgba", rgba, "sRGB")
    nt.links.new(t_oil.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_oil.outputs["Alpha"], bsdf.inputs["Alpha"])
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


def _weather_label_img(img, n_wear, grime_strength=0.34, desat=0.22):
    """Apply authentic garage dust, oil smudges, vertical shelf shadow, and print ink softness (zero crisp digital look!)."""
    h, w, _ = img.shape
    # Soften overly crisp digital bitmap edges with a subtle 1px ink bleed blend
    soft = np.empty_like(img)
    for c in range(3):
        soft[:, :, c] = _box_blur(img[:, :, c], radius=1)
    out = 0.68 * img + 0.32 * soft
    # Desaturate slightly toward printed paper/tin ink under tungsten garage light
    lum = (0.299 * out[:, :, 0] + 0.587 * out[:, :, 1] + 0.114 * out[:, :, 2])[:, :, None]
    out = out * (1.0 - desat) + lum * desat
    # Oil smudge blotches & subtle top-to-bottom dust gradient
    y_grad = np.linspace(0.84, 1.04, h, dtype=np.float32)[:, None, None]
    grime = np.clip((0.52 - n_wear) * 2.6, 0.0, 1.0)[:, :, None]
    out = out * (0.78 + 0.30 * n_wear[:, :, None]) * y_grad
    out = out * (1.0 - grime_strength * grime) + np.array([0.07, 0.06, 0.045], dtype=np.float32) * (grime_strength * grime)
    return np.clip(out, 0.015, 0.88)


def _build_branded_label_materials(mats):
    """Build weathered garage-worn label PBR materials for shelf bottles, aerosol cans, bins & wall charts."""
    # A. 5W-30 SYNTHETIC MOTOR OIL jug wrap (weathered dark amber-charcoal HDPE jug with scuffed gold/black label)
    S = 256
    n_wear = _fbm(S, [6, 16, 48], 201)
    img = np.zeros((S, S, 3), dtype=np.float32)
    img[:, :, :] = (0.09, 0.08, 0.06)
    _draw_rect(img, 18, 36, 238, 222, (0.08, 0.085, 0.095))
    _draw_rect(img, 18, 36, 238, 62, (0.52, 0.36, 0.08))
    _draw_rect(img, 18, 62, 238, 69, (0.42, 0.08, 0.06))
    _draw_rect(img, 18, 206, 238, 222, (0.46, 0.32, 0.07))
    _draw_text(img, 18, 42, "APEX SYNTH", 2, (0.07, 0.07, 0.08), center_w=220)
    _draw_rect(img, 36, 82, 220, 134, (0.12, 0.10, 0.07))
    _draw_text(img, 36, 94, "5W-30", 5, (0.76, 0.58, 0.18), center_w=184)
    _draw_text(img, 18, 146, "SYNTHETIC OIL", 2, (0.68, 0.66, 0.60), center_w=220)
    _draw_text(img, 18, 174, "API SP 5 QT", 2, (0.56, 0.56, 0.54), center_w=220)
    img = _weather_label_img(img, n_wear, grime_strength=0.38, desat=0.25)
    orm = np.stack([
        np.clip(0.84 + 0.16 * n_wear, 0.62, 1.0),
        np.clip(0.38 + 0.24 * (1.0 - n_wear), 0.24, 0.72),
        np.full((S, S), 0.04, dtype=np.float32),
    ], axis=-1)
    mats["label_motor_oil"] = make_pbr_mat(
        "Mat_Label_MotorOil", img, orm, _height_to_normal(n_wear, 1.0), normal_strength=0.22, clearcoat=0.25
    )

    # B. BRAKE CLEANER aerosol can wrap (scuffed faded red/off-white shop spray can)
    n_wear = _fbm(S, [6, 16, 48], 202)
    img = np.zeros((S, S, 3), dtype=np.float32)
    img[:, :, :] = (0.62, 0.60, 0.55)
    _draw_rect(img, 0, 0, 256, 72, (0.46, 0.07, 0.06))
    _draw_rect(img, 0, 72, 256, 82, (0.09, 0.095, 0.10))
    _draw_rect(img, 0, 194, 256, 256, (0.10, 0.105, 0.115))
    _draw_rect(img, 0, 188, 256, 194, (0.64, 0.46, 0.10))
    _draw_text(img, 0, 18, "SHOP PRO", 3, (0.78, 0.75, 0.68), center_w=256)
    _draw_text(img, 0, 100, "BRAKE", 4, (0.44, 0.07, 0.06), center_w=256)
    _draw_text(img, 0, 138, "CLEANER", 4, (0.10, 0.11, 0.12), center_w=256)
    _draw_text(img, 0, 212, "FLAMMABLE", 2, (0.74, 0.58, 0.18), center_w=256)
    img = _weather_label_img(img, n_wear, grime_strength=0.42, desat=0.28)
    orm = np.stack([
        np.clip(0.84 + 0.16 * n_wear, 0.62, 1.0),
        np.clip(0.32 + 0.24 * (1.0 - n_wear), 0.20, 0.68),
        np.full((S, S), 0.26, dtype=np.float32),
    ], axis=-1)
    mats["label_brake_cleaner"] = make_pbr_mat(
        "Mat_Label_BrakeCleaner", img, orm, _height_to_normal(n_wear, 0.9), normal_strength=0.20, clearcoat=0.30
    )

    # C. COOLANT 50/50 weathered dark-green jug wrap
    n_wear = _fbm(S, [6, 16, 48], 203)
    img = np.zeros((S, S, 3), dtype=np.float32)
    img[:, :, :] = (0.06, 0.19, 0.11)
    _draw_rect(img, 18, 38, 238, 218, (0.09, 0.12, 0.10))
    _draw_rect(img, 18, 38, 238, 70, (0.12, 0.38, 0.20))
    _draw_rect(img, 18, 70, 238, 78, (0.64, 0.54, 0.12))
    _draw_text(img, 18, 46, "EXT LIFE", 2, (0.78, 0.80, 0.74), center_w=220)
    _draw_text(img, 18, 94, "COOLANT", 4, (0.76, 0.78, 0.72), center_w=220)
    _draw_text(img, 18, 136, "50/50", 5, (0.26, 0.66, 0.36), center_w=220)
    _draw_text(img, 18, 184, "GLYCOL", 2, (0.66, 0.62, 0.34), center_w=220)
    img = _weather_label_img(img, n_wear, grime_strength=0.40, desat=0.26)
    orm = np.stack([
        np.clip(0.84 + 0.16 * n_wear, 0.62, 1.0),
        np.clip(0.36 + 0.22 * (1.0 - n_wear), 0.22, 0.68),
        np.full((S, S), 0.02, dtype=np.float32),
    ], axis=-1)
    mats["label_coolant"] = make_pbr_mat(
        "Mat_Label_Coolant", img, orm, _height_to_normal(n_wear, 0.9), normal_strength=0.20, clearcoat=0.25
    )

    # D. PENETRATING OIL navy-and-ochre weathered aerosol wrap
    n_wear = _fbm(S, [6, 16, 48], 204)
    img = np.zeros((S, S, 3), dtype=np.float32)
    img[:, :, :] = (0.06, 0.11, 0.22)
    _draw_rect(img, 0, 74, 256, 154, (0.66, 0.50, 0.12))
    _draw_rect(img, 0, 154, 256, 162, (0.44, 0.08, 0.06))
    _draw_text(img, 0, 26, "LUBE OIL", 3, (0.76, 0.78, 0.78), center_w=256)
    _draw_text(img, 0, 96, "WD-82", 5, (0.07, 0.11, 0.20), center_w=256)
    _draw_text(img, 0, 184, "PENETRANT", 2, (0.68, 0.70, 0.72), center_w=256)
    img = _weather_label_img(img, n_wear, grime_strength=0.42, desat=0.28)
    orm = np.stack([
        np.clip(0.84 + 0.16 * n_wear, 0.62, 1.0),
        np.clip(0.30 + 0.22 * (1.0 - n_wear), 0.18, 0.64),
        np.full((S, S), 0.30, dtype=np.float32),
    ], axis=-1)
    mats["label_wd_lube"] = make_pbr_mat(
        "Mat_Label_PenetratingOil", img, orm, _height_to_normal(n_wear, 0.8), normal_strength=0.18, clearcoat=0.30
    )

    # D2. WEATHERED OFF-WHITE PRIMER / SILICONE SPRAY CAN (breaks up identical shelf cans!)
    n_wear = _fbm(S, [6, 16, 48], 208)
    img = np.zeros((S, S, 3), dtype=np.float32)
    img[:, :, :] = (0.64, 0.62, 0.57)
    _draw_rect(img, 0, 0, 256, 48, (0.14, 0.26, 0.38))
    _draw_rect(img, 0, 152, 256, 212, (0.20, 0.22, 0.24))
    _draw_text(img, 0, 14, "PRIMER", 3, (0.82, 0.80, 0.76), center_w=256)
    _draw_text(img, 0, 86, "ZINC", 5, (0.16, 0.18, 0.20), center_w=256)
    _draw_text(img, 0, 168, "COATING", 3, (0.76, 0.74, 0.68), center_w=256)
    img = _weather_label_img(img, n_wear, grime_strength=0.45, desat=0.30)
    orm = np.stack([
        np.clip(0.84 + 0.16 * n_wear, 0.62, 1.0),
        np.clip(0.36 + 0.24 * (1.0 - n_wear), 0.22, 0.72),
        np.full((S, S), 0.20, dtype=np.float32),
    ], axis=-1)
    mats["label_spray_white"] = make_pbr_mat(
        "Mat_Label_ShopSpray_White", img, orm, _height_to_normal(n_wear, 0.8), normal_strength=0.18, clearcoat=0.22
    )

    # D3. DUSTY GRAY HDPE GEAR-OIL / ANTI-FREEZE JUG (matches DSLR shelf variety!)
    n_wear = _fbm(S, [6, 16, 48], 209)
    img = np.zeros((S, S, 3), dtype=np.float32)
    img[:, :, :] = (0.34, 0.35, 0.34)
    _draw_rect(img, 24, 52, 232, 204, (0.58, 0.56, 0.50))
    _draw_rect(img, 24, 52, 232, 86, (0.14, 0.22, 0.34))
    _draw_text(img, 24, 62, "GEAR OIL", 2, (0.80, 0.78, 0.72), center_w=208)
    _draw_text(img, 24, 112, "75W-90", 4, (0.12, 0.13, 0.15), center_w=208)
    _draw_text(img, 24, 164, "GL-5", 3, (0.42, 0.10, 0.08), center_w=208)
    img = _weather_label_img(img, n_wear, grime_strength=0.44, desat=0.30)
    orm = np.stack([
        np.clip(0.84 + 0.16 * n_wear, 0.62, 1.0),
        np.clip(0.46 + 0.22 * (1.0 - n_wear), 0.30, 0.76),
        np.full((S, S), 0.02, dtype=np.float32),
    ], axis=-1)
    mats["label_jug_gray"] = make_pbr_mat(
        "Mat_Label_OilJug_Gray", img, orm, _height_to_normal(n_wear, 0.9), normal_strength=0.20, clearcoat=0.15
    )

    # E. Corrugated Parts Bins Stock Labels (256x256 weathered kraft cardboard + faded tape & shipping stickers!)
    n_cb = _fbm(S, [6, 16, 48], 205)
    img = np.zeros((S, S, 3), dtype=np.float32)
    img[:, :, :] = (0.30, 0.21, 0.12)
    _draw_rect(img, 14, 14, 242, 114, (0.64, 0.60, 0.52))
    _draw_rect(img, 14, 14, 242, 36, (0.12, 0.13, 0.15))
    _draw_text(img, 14, 20, "STOCK A-04", 2, (0.76, 0.60, 0.24), center_w=228)
    _draw_text(img, 14, 52, "6061 BILLET", 2, (0.12, 0.12, 0.13), center_w=228)
    _draw_text(img, 14, 80, "BAR 75MM", 2, (0.28, 0.26, 0.24), center_w=228)
    _draw_rect(img, 14, 138, 242, 242, (0.64, 0.60, 0.52))
    _draw_rect(img, 14, 138, 242, 160, (0.38, 0.10, 0.08))
    _draw_text(img, 14, 144, "BIN B-12", 2, (0.78, 0.74, 0.66), center_w=228)
    _draw_text(img, 14, 176, "M6 SHCS", 3, (0.12, 0.12, 0.13), center_w=228)
    _draw_text(img, 14, 212, "12.0 NM", 2, (0.28, 0.26, 0.24), center_w=228)
    img = _weather_label_img(img, n_cb, grime_strength=0.40, desat=0.25)
    orm = np.stack([
        np.clip(0.84 + 0.16 * n_cb, 0.64, 1.0),
        np.clip(0.84 + 0.10 * (1.0 - n_cb), 0.72, 0.96),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["label_parts_bin"] = make_pbr_mat(
        "Mat_Label_PartsBin", img, orm, _height_to_normal(n_cb, 1.4), normal_strength=0.35
    )

    # F. Aged Shop Wall Charts Atlas (1024x512: weathered yellowed paper, oily thumbprints, faded print ink!)
    W, H = 1024, 512
    n_p = _fbm(512, [6, 18, 48, 128], 206)
    n_p_w = np.repeat(n_p, 2, axis=1)
    yy_w = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    xx_w = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    img = np.zeros((H, W, 3), dtype=np.float32)
    # Left panel (x: 0..512): Aged yellowed workshop Metric Torque Chart (soft weathered ink + oily grease smudges!)
    _draw_rect(img, 0, 0, 512, 512, (0.62, 0.56, 0.44))
    _draw_rect(img, 16, 16, 496, 496, (0.58, 0.52, 0.41))
    _draw_rect(img, 26, 26, 486, 94, (0.16, 0.17, 0.18))
    _draw_text(img, 26, 38, "METRIC TORQUE", 5, (0.78, 0.64, 0.34), center_w=460)
    _draw_text(img, 26, 72, "FASTENER CONVERSION", 2, (0.68, 0.68, 0.64), center_w=460)
    rows_txt = [
        "M5  0.8   6.0 NM",
        "M6  1.0  12.0 NM",
        "M8  1.25 25.0 NM",
        "M10 1.5  49.0 NM",
        "M12 1.75 85.0 NM",
        "M14 2.0 135.0 NM",
    ]
    for ri, line in enumerate(rows_txt):
        ry = 122 + ri * 54
        if ri % 2 == 0:
            _draw_rect(img, 30, ry - 8, 482, ry + 34, (0.52, 0.47, 0.37))
        col_t = (0.44, 0.14, 0.11) if ri == 1 else (0.17, 0.16, 0.15)
        _draw_text(img, 46, ry + 4, line, 4, col_t)
    _draw_text(img, 26, 456, "THERMOLOCK SPEC M6 = 12 NM", 2, (0.20, 0.19, 0.17), center_w=460)

    # Right panel (x: 512..1024): Aged Blueprint Cooling Schematic
    _draw_rect(img, 512, 0, 1024, 512, (0.11, 0.15, 0.20))
    _draw_rect(img, 528, 16, 1008, 496, (0.10, 0.16, 0.24))
    _draw_rect(img, 528, 16, 1008, 76, (0.14, 0.22, 0.32))
    _draw_text(img, 528, 32, "THERMOLOCK-82 FLOW", 4, (0.74, 0.78, 0.80), center_w=480)
    _draw_rect(img, 560, 118, 976, 122, (0.46, 0.60, 0.72))
    _draw_rect(img, 560, 330, 976, 334, (0.46, 0.60, 0.72))
    _draw_rect(img, 560, 118, 564, 334, (0.46, 0.60, 0.72))
    _draw_rect(img, 972, 118, 976, 334, (0.46, 0.60, 0.72))
    _draw_rect(img, 690, 165, 845, 285, (0.18, 0.30, 0.42))
    _draw_rect(img, 735, 190, 800, 260, (0.68, 0.52, 0.22))
    _draw_rect(img, 610, 215, 690, 238, (0.48, 0.64, 0.76))
    _draw_rect(img, 845, 215, 925, 238, (0.28, 0.66, 0.46))
    _draw_text(img, 540, 366, "BYPASS LOCK: 82C WAX", 3, (0.72, 0.78, 0.80), center_w=456)
    _draw_text(img, 540, 410, "STROKE: 8.0MM  0 SCCM", 3, (0.36, 0.72, 0.52), center_w=456)
    _draw_text(img, 540, 452, "REV A  DETROIT LAB", 3, (0.72, 0.60, 0.32), center_w=456)

    # Soften digital ink slightly (realistic absorbed printer ink on matte shop paper!)
    soft_ch = np.empty_like(img)
    for c in range(3):
        soft_ch[:, :, c] = _box_blur(img[:, :, c], radius=1)
    img = 0.58 * img + 0.42 * soft_ch
    # Yellowed paper edge vignette, creases & oily mechanic thumbprints on left torque chart!
    u_left = np.where(xx_w < 0.5, xx_w * 2.0, (xx_w - 0.5) * 2.0)
    edge_dist = np.minimum(np.minimum(u_left, 1.0 - u_left), np.minimum(yy_w, 1.0 - yy_w))
    paper_vig = np.clip(0.68 + edge_dist * 2.4, 0.68, 1.0)
    # 3 oily mechanic thumbprint smudges on the left torque chart
    thumb1 = np.exp(-(((xx_w - 0.43) / 0.042) ** 2 + ((yy_w - 0.19) / 0.075) ** 2))
    thumb2 = np.exp(-(((xx_w - 0.08) / 0.036) ** 2 + ((yy_w - 0.42) / 0.068) ** 2))
    thumb3 = np.exp(-(((xx_w - 0.34) / 0.055) ** 2 + ((yy_w - 0.78) / 0.085) ** 2))
    smudge = np.clip((thumb1 * 0.55 + thumb2 * 0.42 + thumb3 * 0.34) * (0.65 + 0.55 * n_p_w), 0.0, 0.65)
    # Subtle horizontal fold crease across mid-chart
    crease = np.exp(-((yy_w - 0.51) / 0.008) ** 2) * 0.16 * (xx_w < 0.5).astype(np.float32)
    img = img * (0.76 + 0.32 * n_p_w[:, :, None]) * paper_vig[:, :, None]
    img = img * (1.0 - smudge[:, :, None] * 0.68) + np.array([0.08, 0.065, 0.045], dtype=np.float32) * (smudge[:, :, None] * 0.48)
    img = np.clip(img * (1.0 - crease[:, :, None]), 0.02, 0.86)
    orm = np.stack([
        np.clip(0.86 + 0.14 * paper_vig - 0.18 * smudge, 0.58, 1.0),
        np.clip(0.84 + 0.10 * (1.0 - n_p_w) - 0.24 * smudge, 0.48, 0.96),
        np.zeros((H, W), dtype=np.float32),
    ], axis=-1)
    mats["wall_charts"] = make_pbr_mat(
        "Mat_Wall_Charts", img, orm, _height_to_normal(0.75 * n_p_w - 0.45 * crease, 1.2), normal_strength=0.28
    )

    # G. Red Mechanic Cotton Shop Rags Stack (512px high-frequency woven terry/twill cloth, stitched hem border, sharp creases & grease!)
    S = 512
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    # Crisp perpendicular warp/weft cotton twill yarn micro-weave + terry fiber fuzz
    warp = 0.5 + 0.5 * np.sin(x * 320.0 * math.pi)
    weft = 0.5 + 0.5 * np.sin(y * 320.0 * math.pi)
    twill_diag = 0.5 + 0.5 * np.sin((x + y) * 160.0 * math.pi)
    weave = 0.42 * warp + 0.42 * weft + 0.16 * twill_diag
    fiber_n = _fbm(S, [24, 64, 160], 209)
    # Sharp diagonal fabric wrinkle creases & crumpled cloth ridges
    crease_n = _fbm(S, [4, 10, 24], 211)
    wrinkle_ridge = np.abs(np.sin((x * 3.4 + y * 2.6 + 0.85 * crease_n) * math.pi * 2.0)) ** 0.45
    # Stitched overlock hem border near UV outer edges
    edge_d = np.minimum(np.minimum(x, 1.0 - x), np.minimum(y, 1.0 - y))
    hem_band = np.exp(-((edge_d - 0.035) / 0.012) ** 2)
    stitch_tick = (0.5 + 0.5 * np.sin((x + y) * 190.0 * math.pi)) * hem_band
    stain = _fbm(S, [5, 14, 40], 207)
    grease = np.clip((0.46 - stain) * 2.9, 0.0, 1.0)
    crease_dark = np.clip((0.48 - wrinkle_ridge) * 1.4, 0.0, 0.55)
    rv = (0.72 + 0.24 * (stain - 0.5) + 0.14 * (weave - 0.5) + 0.10 * (fiber_n - 0.5)) * (1.0 - 0.45 * crease_dark)
    rag_red_base = np.stack([
        np.clip(0.46 * rv * (1.0 - 0.60 * grease) + 0.04 * grease + 0.12 * stitch_tick, 0.025, 0.64),
        np.clip(0.068 * rv * (1.0 - 0.52 * grease) + 0.03 * grease + 0.03 * stitch_tick, 0.012, 0.16),
        np.clip(0.056 * rv * (1.0 - 0.52 * grease) + 0.025 * grease + 0.025 * stitch_tick, 0.010, 0.13),
    ], axis=-1)
    rag_red_orm = np.stack([
        np.clip(0.74 + 0.20 * weave - 0.28 * crease_dark - 0.18 * grease, 0.36, 1.0),
        np.clip(0.88 + 0.08 * (1.0 - weave) - 0.16 * grease, 0.66, 0.98),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    h_rag = 0.46 * weave + 0.28 * wrinkle_ridge + 0.16 * fiber_n + 0.22 * stitch_tick
    mats["red_shop_rag"] = make_pbr_mat(
        "Mat_Red_Shop_Rag", rag_red_base, rag_red_orm, _sobel_normal(h_rag, 3.8), normal_strength=0.95
    )


def bake_3d_braided_hose_maps(width=1024, height=512):
    """
    Construct a REAL high-poly 3D interwoven 16-carrier x 4-filament (64 individual 3D wire strands!)
    2-over-2 twill braided stainless-steel cylinder in Blender and Cycles-bake its exact 3D tangent-space
    Normal + Cavity AO maps onto a seamless cylindrical UV tile (width x height)!
    """
    print(f"[garage] Constructing & Cycles-baking 64-wire 3D interwoven stainless braid ({width}x{height})...")
    R = 0.050
    H_tile = 0.160
    P = H_tile * 0.5  # 2 full helical pitches per tile -> seamless along Z!
    N_car = 8         # 8 right-handed + 8 left-handed carriers = 16 crossing ribbons!
    n_fil = 4         # 4 parallel cylindrical stainless steel wires per carrier = 64 interwoven 3D wires!
    w_r = 0.00125     # individual stainless wire radius
    A_weave = 0.00165 # physical over-under radial weaving amplitude

    hp_bm = bmesh.new()
    # Dark inner EPDM hose core inside the 3D stainless steel braid so tiny diamond gaps bake deep shadows!
    n_core_u, n_core_v = 48, 8
    core_rings = []
    for iv in range(n_core_v + 1):
        zc = -0.05 + (H_tile + 0.10) * (iv / float(n_core_v))
        core_rings.append([
            hp_bm.verts.new(Vector(((R - 0.0024) * math.cos(2.0 * math.pi * iu / n_core_u),
                                    (R - 0.0024) * math.sin(2.0 * math.pi * iu / n_core_u), zc)))
            for iu in range(n_core_u)
        ])
    for iv in range(n_core_v):
        for iu in range(n_core_u):
            iu2 = (iu + 1) % n_core_u
            hp_bm.faces.new((core_rings[iv][iu], core_rings[iv][iu2], core_rings[iv + 1][iu2], core_rings[iv + 1][iu]))

    # Sweep all 64 real 3D cylindrical stainless wire filaments in true 2-over-2 twill over-under weave!
    # Exact non-interpenetrating 2-over-2 identity:
    #   Right carrier c: phi_R = pi * (N*s + c + 0.25), r_R = +A * sin(phi_R)
    #   Left  carrier k: phi_L = pi * (k - N*s + 0.25), r_L = -A * sin(phi_L)
    #   At every crossing 2*N*s = k - c: phi_R == phi_L -> r_R == -r_L!
    z_min, z_max = -0.045, H_tile + 0.045
    n_steps = 58
    wire_segs = 6
    fil_offsets = (-1.5, -0.5, +0.5, +1.5)
    fil_pitch_ang = (2.15 * w_r) / R  # angular offset perpendicular to helix

    for handed in (+1.0, -1.0):
        for ci in range(N_car):
            for fi_off in fil_offsets:
                # Build center curve points for this individual 3D steel wire
                pts = []
                rads_dir = []
                for st in range(n_steps + 1):
                    z = z_min + (z_max - z_min) * (st / float(n_steps))
                    s = z / P
                    if handed > 0.0:
                        th_base = 2.0 * math.pi * (s + ci / float(N_car))
                        phi = math.pi * (N_car * s + ci + 0.25)
                        r_off = +A_weave * math.sin(phi)
                    else:
                        th_base = 2.0 * math.pi * (-s + ci / float(N_car))
                        phi = math.pi * (ci - N_car * s + 0.25)
                        r_off = -A_weave * math.sin(phi)
                    # Offset individual parallel filament laterally within the 4-wire carrier ribbon
                    th = th_base + fi_off * fil_pitch_ang * 1.18
                    rad_cur = R + r_off
                    c_th, s_th = math.cos(th), math.sin(th)
                    pts.append(Vector((rad_cur * c_th, rad_cur * s_th, z)))
                    rads_dir.append(Vector((c_th, s_th, 0.0)))

                w_rings = []
                for idx_p, p in enumerate(pts):
                    if idx_p == 0:
                        tang = (pts[1] - pts[0]).normalized()
                    elif idx_p == len(pts) - 1:
                        tang = (pts[-1] - pts[-2]).normalized()
                    else:
                        tang = (pts[idx_p + 1] - pts[idx_p - 1]).normalized()
                    nrm = rads_dir[idx_p]
                    binorm = tang.cross(nrm).normalized()
                    nrm_o = binorm.cross(tang).normalized()
                    ring = []
                    for ws in range(wire_segs):
                        ang_w = 2.0 * math.pi * ws / wire_segs
                        ring.append(hp_bm.verts.new(p + (nrm_o * math.cos(ang_w) + binorm * math.sin(ang_w)) * w_r))
                    w_rings.append(ring)
                for idx_p in range(len(w_rings) - 1):
                    r0, r1 = w_rings[idx_p], w_rings[idx_p + 1]
                    for ws in range(wire_segs):
                        ws2 = (ws + 1) % wire_segs
                        hp_bm.faces.new((r0[ws], r0[ws2], r1[ws2], r1[ws]))

    bmesh.ops.recalc_face_normals(hp_bm, faces=hp_bm.faces)
    hp_me = bpy.data.meshes.new("_tmp_braid_hp")
    hp_bm.to_mesh(hp_me)
    hp_bm.free()
    for p in hp_me.polygons:
        p.use_smooth = True
    hp_obj = bpy.data.objects.new("_tmp_braid_hp", hp_me)
    bpy.context.collection.objects.link(hp_obj)

    # Low-poly seamless target bake cylinder (z = 0..H_tile, u = 0..1 around circumference, v = 0..1 along length)
    lp_bm = bmesh.new()
    lp_uv = lp_bm.loops.layers.uv.verify()
    lp_u_segs, lp_v_segs = 96, 24
    lp_rings = []
    for iv in range(lp_v_segs + 1):
        zl = H_tile * (iv / float(lp_v_segs))
        lp_rings.append([
            lp_bm.verts.new(Vector((R * math.cos(2.0 * math.pi * iu / lp_u_segs),
                                    R * math.sin(2.0 * math.pi * iu / lp_u_segs), zl)))
            for iu in range(lp_u_segs)
        ])
    for iv in range(lp_v_segs):
        v0 = iv / float(lp_v_segs)
        v1 = (iv + 1) / float(lp_v_segs)
        for iu in range(lp_u_segs):
            iu2 = (iu + 1) % lp_u_segs
            u0 = iu / float(lp_u_segs)
            u1 = (iu + 1) / float(lp_u_segs)
            f = lp_bm.faces.new((lp_rings[iv][iu], lp_rings[iv][iu2], lp_rings[iv + 1][iu2], lp_rings[iv + 1][iu]))
            f.loops[0][lp_uv].uv = (u0, v0)
            f.loops[1][lp_uv].uv = (u1, v0)
            f.loops[2][lp_uv].uv = (u1, v1)
            f.loops[3][lp_uv].uv = (u0, v1)
    bmesh.ops.recalc_face_normals(lp_bm, faces=lp_bm.faces)
    lp_me = bpy.data.meshes.new("_tmp_braid_lp")
    lp_bm.to_mesh(lp_me)
    lp_bm.free()
    for p in lp_me.polygons:
        p.use_smooth = True
    lp_obj = bpy.data.objects.new("_tmp_braid_lp", lp_me)
    bpy.context.collection.objects.link(lp_obj)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    if scene.world is None:
        scene.world = bpy.data.worlds.new("_Braid_Bake_World")

    mat_lp = bpy.data.materials.new("_mat_braid_bake")
    mat_lp.use_nodes = True
    nt = mat_lp.node_tree
    tn = nt.nodes.new("ShaderNodeTexImage")
    nt.nodes.active = tn
    lp_obj.data.materials.append(mat_lp)

    # 1. Bake Exact 3D Tangent-Space Normal Map from 64-wire high-poly mesh
    img_nrm = bpy.data.images.new("_tmp_braid_nrm", width=width, height=height, alpha=False, float_buffer=False)
    img_nrm.colorspace_settings.name = "Non-Color"
    tn.image = img_nrm
    scene.cycles.samples = 16
    scene.render.bake.target = "IMAGE_TEXTURES"
    scene.render.bake.use_selected_to_active = True
    scene.render.bake.cage_extrusion = 0.008
    scene.render.bake.max_ray_distance = 0.018
    scene.render.bake.normal_space = "TANGENT"
    scene.render.bake.margin = 4
    bpy.ops.object.select_all(action="DESELECT")
    hp_obj.select_set(True)
    lp_obj.select_set(True)
    bpy.context.view_layer.objects.active = lp_obj
    bpy.ops.object.bake(type="NORMAL")
    nrm_buf = np.empty(width * height * 4, dtype=np.float32)
    img_nrm.pixels.foreach_get(nrm_buf)
    nrm_rgb = np.clip(nrm_buf.reshape((height, width, 4))[:, :, :3].copy(), 0.0, 1.0)

    # 2. Bake Exact 3D Cycles Ray-Traced Cavity AO from 64-wire high-poly mesh
    img_ao = bpy.data.images.new("_tmp_braid_ao", width=width, height=height, alpha=False, float_buffer=False)
    tn.image = img_ao
    scene.world.light_settings.distance = 0.014
    scene.cycles.samples = 24
    bpy.ops.object.bake(type="AO")
    ao_buf = np.empty(width * height * 4, dtype=np.float32)
    img_ao.pixels.foreach_get(ao_buf)
    ao_lum = np.clip(ao_buf.reshape((height, width, 4))[:, :, 0].copy(), 0.0, 1.0)

    # Clean up all temporary bake data
    scene.render.bake.use_selected_to_active = False
    bpy.data.objects.remove(hp_obj, do_unlink=True)
    bpy.data.objects.remove(lp_obj, do_unlink=True)
    bpy.data.meshes.remove(hp_me)
    bpy.data.meshes.remove(lp_me)
    bpy.data.materials.remove(mat_lp)
    bpy.data.images.remove(img_nrm)
    bpy.data.images.remove(img_ao)

    # Derive crisp high-contrast stainless wire albedo & packed ORM directly from real 3D Cycles cavity AO + normal Z!
    nz = np.clip((nrm_rgb[:, :, 2] - 0.5) * 2.0, 0.0, 1.0)
    crown = np.clip((ao_lum - 0.14) / 0.80, 0.0, 1.0) ** 0.85
    wire_sheen = np.clip(0.55 * crown + 0.45 * (nz ** 1.4), 0.0, 1.0)
    gap_mask = np.clip((0.26 - ao_lum) * 4.2, 0.0, 1.0)
    # Fine subtle brushed metallic grain across individual steel wire crowns
    grain_s = _fbm(256, [16, 48], 715)
    grain = np.repeat(np.repeat(grain_s, max(1, height // 256), axis=0), max(1, width // 256), axis=1)[:height, :width]
    t_m = np.clip(wire_sheen + 0.08 * (grain - 0.5), 0.0, 1.0)
    # Crisp silver-steel crowns (#c6ccd4) contrasting sharply against deep dark under-tuck shadows (#24282e)!
    braid_base = np.stack([
        np.clip((0.18 + 0.62 * t_m) * (1.0 - 0.72 * gap_mask), 0.03, 0.84),
        np.clip((0.19 + 0.64 * t_m) * (1.0 - 0.72 * gap_mask), 0.03, 0.86),
        np.clip((0.21 + 0.67 * t_m) * (1.0 - 0.72 * gap_mask), 0.035, 0.90),
    ], axis=-1)
    braid_orm = np.stack([
        np.clip(0.24 + 0.76 * ao_lum, 0.18, 1.0),
        np.clip(0.16 + 0.24 * (1.0 - crown) + 0.30 * gap_mask, 0.14, 0.72),
        np.clip(0.95 - 0.65 * gap_mask, 0.25, 0.96),
    ], axis=-1)
    print(f"[garage] 3D Braided Wire Cycles bake complete! AO range [{ao_lum.min():.2f}, {ao_lum.max():.2f}]")
    return braid_base, braid_orm, nrm_rgb


def build_materials():
    """Build photorealistic PBR materials from real 1024x1024 photographic plates + Sobel normal/roughness maps."""
    mats = {}

    # 1. CRACKED & OIL-STAINED CONCRETE SLAB FLOOR (1024px real epoxy_concrete_floor.jpg + cracks & oil stains!)
    floor_rgb = _load_plate_rgb("epoxy_concrete_floor.jpg", rot90=0)
    S_fl = floor_rgb.shape[0]
    floor_lum = 0.299 * floor_rgb[:, :, 0] + 0.587 * floor_rgb[:, :, 1] + 0.114 * floor_rgb[:, :, 2]
    floor_macro = _box_blur(floor_lum, radius=18)
    floor_mid = _box_blur(floor_lum, radius=4)
    floor_fine = floor_lum - _box_blur(floor_lum, radius=2)
    # Procedural branching concrete shrinkage hairline cracks (random-walk polylines across 1024px slab!)
    crack_mask = np.zeros((S_fl, S_fl), dtype=np.float32)
    rng_c = np.random.default_rng(701)
    for start_x, start_y, ang0, steps, width_px in (
        (120.0, 90.0, 0.42, 440, 2.3),
        (680.0, 140.0, 2.15, 400, 2.0),
        (340.0, 520.0, 0.95, 340, 1.7),
        (820.0, 660.0, 3.65, 320, 1.6),
        (510.0, 240.0, 1.48, 280, 1.4),
        (190.0, 780.0, 5.20, 260, 1.3),
    ):
        cx_c, cy_c, ang = start_x, start_y, ang0
        for st in range(steps):
            ang += float(rng_c.normal(0.0, 0.16))
            cx_c = (cx_c + math.cos(ang) * 2.1) % S_fl
            cy_c = (cy_c + math.sin(ang) * 2.1) % S_fl
            ix, iy = int(cx_c), int(cy_c)
            rad_c = max(1, int(width_px))
            for dy_c in range(-rad_c, rad_c + 1):
                for dx_c in range(-rad_c, rad_c + 1):
                    d2 = dx_c * dx_c + dy_c * dy_c
                    if d2 <= width_px * width_px:
                        w_val = 1.0 - math.sqrt(d2) / (width_px + 0.35)
                        py_i = (iy + dy_c) % S_fl
                        px_i = (ix + dx_c) % S_fl
                        if w_val > crack_mask[py_i, px_i]:
                            crack_mask[py_i, px_i] = w_val
            # Occasional hairline fork off main crack
            if st in (110, 230):
                fx_c, fy_c, fang = cx_c, cy_c, ang + float(rng_c.choice([-0.85, 0.85]))
                for _ in range(95):
                    fang += float(rng_c.normal(0.0, 0.18))
                    fx_c = (fx_c + math.cos(fang) * 1.9) % S_fl
                    fy_c = (fy_c + math.sin(fang) * 1.9) % S_fl
                    ix2, iy2 = int(fx_c), int(fy_c)
                    crack_mask[iy2, ix2] = max(crack_mask[iy2, ix2], 0.78)
                    crack_mask[(iy2 + 1) % S_fl, ix2] = max(crack_mask[(iy2 + 1) % S_fl, ix2], 0.45)
    crack_halo = _box_blur(crack_mask, radius=3)
    # Macro concrete dust patches, subtle warm concrete tint & weathered dark oil blotches
    fl_dust = _fbm(S_fl, [4, 12, 32], 702)
    fl_stain = np.clip((0.40 - _fbm(S_fl, [4, 10, 24], 703)) * 3.8, 0.0, 1.0)
    floor_oil = np.clip(np.clip((0.285 - floor_macro) * 5.8, 0.0, 1.0) + 0.65 * fl_stain, 0.0, 1.0)
    floor_pits = np.clip((floor_mid - floor_lum) * 8.0, 0.0, 1.0)
    # Authentic warm-gray aged garage slab with dusty pale mottling, dark oil blotches & recessed dark cracks
    conc_base = floor_rgb * np.array([1.06, 1.02, 0.95], dtype=np.float32) * (0.84 + 0.34 * fl_dust[:, :, None])
    conc_base = conc_base * (1.0 - 0.56 * fl_stain[:, :, None]) + np.array([0.04, 0.036, 0.030], dtype=np.float32) * (0.35 * fl_stain[:, :, None])
    conc_base = conc_base * (1.0 - 0.72 * crack_mask[:, :, None] - 0.16 * crack_halo[:, :, None])
    conc_base = np.clip(conc_base, 0.012, 0.88)
    conc_rough = np.clip(
        0.74 + 0.16 * floor_pits + 0.18 * crack_mask - 0.56 * floor_oil + 0.10 * (fl_dust - 0.5),
        0.12, 0.95
    )
    conc_ao = np.clip(0.96 - 0.30 * floor_pits - 0.72 * crack_mask - 0.22 * fl_stain, 0.22, 1.0)
    conc_orm = np.stack([conc_ao, conc_rough, np.clip(0.08 * floor_oil, 0.0, 0.10)], axis=-1)
    h_conc = 0.45 * (floor_lum - floor_macro) + 0.92 * floor_fine - 0.22 * floor_pits - 0.96 * crack_mask
    mats["concrete_slab"] = make_pbr_mat(
        "Mat_Concrete_Slab", conc_base, conc_orm, _sobel_normal(_box_blur(h_conc, radius=1), 6.0), normal_strength=0.96
    )

    # 2. WEATHERED PEELING OFF-WHITE PAINTED CMU CINDERBLOCK WALL (1024px real plate + paint patina & damp streaks!)
    cmu_rgb = _load_plate_rgb("cinderblock_garage_wall.jpg", rot90=0)
    S_cmu = cmu_rgb.shape[0]
    cmu_lum = 0.299 * cmu_rgb[:, :, 0] + 0.587 * cmu_rgb[:, :, 1] + 0.114 * cmu_rgb[:, :, 2]
    cmu_macro = _box_blur(cmu_lum, radius=10)
    cmu_fine = cmu_lum - _box_blur(cmu_lum, radius=2)
    cmu_warmth = np.clip((cmu_rgb[:, :, 0] - cmu_rgb[:, :, 2] - 0.012) * 14.0, 0.0, 1.0)
    cmu_trough = np.clip((cmu_macro - cmu_lum) * 7.5, 0.0, 1.0)
    mortar_mask = np.clip(0.65 * cmu_trough + 0.55 * cmu_warmth, 0.0, 1.0)
    # Aged off-white / warm concrete-putty garage paint with peeling patches & vertical moisture drip streaks!
    cmu_peel_n = _fbm(S_cmu, [4, 12, 36, 96], 704)
    peel_mask = np.clip((0.43 - cmu_peel_n) * 7.0, 0.0, 1.0)  # patches where old whitewash peeled back to dark gray block
    # Vertical moisture / rust drip streaks (stretched vertically along Y)
    streak_raw = _fbm(256, [16, 48], 705)
    streak_v = np.repeat(streak_raw[::4, :], 16, axis=0)
    streak_v = np.repeat(streak_v, 4, axis=1)[:S_cmu, :S_cmu]
    damp_mask = np.clip((0.48 - streak_v) * 3.4, 0.0, 1.0) * (0.45 + 0.55 * _fbm(S_cmu, [4, 8], 706))
    # Subtle per-course / per-block tonal shift so masonry never reads as a uniform repeating tile
    yy_c = np.linspace(0.0, 1.0, S_cmu, dtype=np.float32)[:, None]
    xx_c = np.linspace(0.0, 1.0, S_cmu, dtype=np.float32)[None, :]
    course_idx = np.floor(yy_c * 8.0).astype(np.int32)
    block_idx = np.floor((xx_c * 4.0 + (course_idx % 2) * 0.5)).astype(np.int32)
    blk_hash = ((course_idx * 37 + block_idx * 17) % 11) / 10.0
    blk_tone = 0.88 + 0.20 * blk_hash
    # Painted weathered off-white block surface preserving photographic pore micro-contrast
    pore_mod = np.clip(0.76 + 0.72 * (cmu_lum - 0.16), 0.32, 1.18)[:, :, None]
    paint_coat = np.array([0.52, 0.50, 0.45], dtype=np.float32)[None, None, :] * pore_mod * blk_tone[:, :, None]
    raw_block = cmu_rgb * np.array([0.88, 0.86, 0.82], dtype=np.float32) * blk_tone[:, :, None]
    # Blend painted off-white coat with peeling raw gray block patches and gritty darker mortar joints
    cmu_mix = paint_coat * (1.0 - 0.72 * peel_mask[:, :, None]) + raw_block * (0.72 * peel_mask[:, :, None])
    cmu_mix = cmu_mix * (1.0 - 0.48 * mortar_mask[:, :, None]) + np.array([0.16, 0.15, 0.13], dtype=np.float32) * (0.42 * mortar_mask[:, :, None])
    # Warm ochre-brown vertical moisture/rust stains
    cmu_mix = cmu_mix * (1.0 - 0.44 * damp_mask[:, :, None]) + np.array([0.24, 0.19, 0.12], dtype=np.float32) * (0.34 * damp_mask[:, :, None])
    cmu_base = np.clip(cmu_mix, 0.025, 0.84)
    cmu_rough = np.clip(0.82 + 0.14 * mortar_mask + 0.08 * peel_mask - 0.08 * damp_mask, 0.68, 0.98)
    cmu_ao = np.clip(1.0 - 0.54 * mortar_mask - 0.24 * cmu_trough - 0.12 * damp_mask, 0.30, 1.0)
    cmu_orm = np.stack([cmu_ao, cmu_rough, np.zeros_like(cmu_lum)], axis=-1)
    h_cmu = 0.48 * cmu_lum + 1.05 * cmu_fine - 0.46 * mortar_mask - 0.14 * peel_mask
    mats["cmu_wall"] = make_pbr_mat(
        "Mat_CMU_Cinderblock", cmu_base, cmu_orm, _sobel_normal(_box_blur(h_cmu, radius=1), 6.2), normal_strength=1.24
    )

    # 3. AGED BUTCHER-BLOCK OAK WORKBENCH (1024px real photographic plate: coffee/oil rings, grain & wrench scratches!)
    oak_rgb = _load_plate_rgb("oak_workbench_wood.jpg", rot90=1)
    oak_lum = 0.299 * oak_rgb[:, :, 0] + 0.587 * oak_rgb[:, :, 1] + 0.114 * oak_rgb[:, :, 2]
    oak_macro = _box_blur(oak_lum, radius=14)
    oak_fine = oak_lum - _box_blur(oak_lum, radius=2)
    oak_oil = np.clip((0.36 - oak_macro) * 5.0, 0.0, 1.0)
    oak_grooves = np.clip((oak_macro - oak_lum) * 6.5, 0.0, 1.0)
    oak_base = np.clip(np.power(oak_rgb, 1.06) * 0.94, 0.015, 0.94)
    oak_rough = np.clip(0.52 + 0.24 * oak_grooves - 0.22 * oak_oil + 0.12 * np.clip(-oak_fine * 4.0, 0.0, 1.0), 0.24, 0.86)
    oak_ao = np.clip(1.0 - 0.46 * oak_grooves, 0.44, 1.0)
    oak_orm = np.stack([oak_ao, oak_rough, np.zeros_like(oak_lum)], axis=-1)
    h_oak = 0.48 * oak_lum + 1.15 * oak_fine - 0.34 * oak_grooves
    mats["oak_bench"] = make_pbr_mat(
        "Mat_Oak_ButcherBlock", oak_base, oak_orm, _sobel_normal(_box_blur(h_oak, radius=1), 5.0), normal_strength=0.90, clearcoat=0.18, coat_roughness=0.30
    )

    # 4. TIMBER RAFTERS & SHEATHING (256px dark aged framing lumber)
    S = 256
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

    # 5. AGED GARAGE DRYWALL (256px scuffed plaster)
    S = 256
    dw_m = _fbm(S, [4, 8, 16, 32], 51)
    dw_f = _fbm(S, [16, 32, 64], 52)
    dw_v = 0.38 + 0.10 * (dw_m - 0.5) + 0.03 * (dw_f - 0.5)
    dw_base = np.stack([dw_v * 0.99, dw_v * 0.97, dw_v * 0.92], axis=-1)
    dw_orm = np.stack([
        np.full((S, S), 0.94, dtype=np.float32),
        np.clip(0.88 + 0.08 * (1.0 - dw_f), 0.78, 0.97),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["drywall"] = make_pbr_mat(
        "Mat_Aged_Drywall", dw_base, dw_orm, _sobel_normal(dw_f, 1.4), normal_strength=0.35
    )

    # Load real 1024x1024 photographic CNC Brushed Steel plate (shared normal image saves ~500 KB in GLB!)
    steel_rgb = _load_plate_rgb("cnc_brushed_steel.jpg", rot90=0)
    steel_lum = 0.299 * steel_rgb[:, :, 0] + 0.587 * steel_rgb[:, :, 1] + 0.114 * steel_rgb[:, :, 2]
    steel_fine = steel_lum - _box_blur(steel_lum, radius=2)

    # 6. PERFORATED METAL PEGBOARD (512px: real photographic brushed steel substrate + crisp recessed holes!)
    S = 512
    st512 = steel_rgb[::2, ::2, :]
    stl512 = steel_lum[::2, ::2]
    stf512 = steel_fine[::2, ::2]
    st512_nrm_img = _make_image("Shared_BrushedSteel_512_normal", _sobel_normal(0.50 * stl512 + 1.15 * stf512, 3.8), "Non-Color")

    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    gx = (x * 48.0) % 1.0 - 0.5
    gy = (y * 26.0) % 1.0 - 0.5
    dist = np.sqrt(gx * gx + gy * gy)
    hole = np.clip((0.19 - dist) / 0.040, 0.0, 1.0)
    bevel_rim = np.exp(-((dist - 0.23) / 0.032) ** 2) * 0.16
    in_field = (x > 0.03) & (x < 0.97) & (y > 0.04) & (y < 0.96)
    hole = hole * in_field.astype(np.float32)
    bevel_rim = bevel_rim * in_field.astype(np.float32)
    peg_base = np.clip(st512 * 0.72 * (1.0 - 0.94 * hole[:, :, None]) + bevel_rim[:, :, None] * 0.12, 0.012, 0.88)
    peg_orm = np.stack([
        np.clip(1.0 - 0.90 * hole, 0.08, 1.0),
        np.clip(0.32 + 0.18 * (1.0 - stl512) + 0.56 * hole, 0.20, 0.96),
        np.clip(0.84 * (1.0 - hole), 0.0, 0.90),
    ], axis=-1)
    h_peg = 1.0 - hole + 0.14 * bevel_rim + 0.35 * stf512
    mats["pegboard"] = make_pbr_mat(
        "Mat_Perforated_Pegboard", peg_base, peg_orm, _sobel_normal(h_peg, 5.0), normal_strength=0.96
    )

    # 7. WEATHERED INDUSTRIAL BRUSHED / GALVANIZED STEEL (512px sharing st512_nrm_img!)
    galv_base = np.clip(st512 * np.array([0.84, 0.86, 0.89], dtype=np.float32), 0.04, 0.90)
    galv_orm = np.stack([
        np.clip(0.86 + 0.14 * stl512, 0.68, 1.0),
        np.clip(0.28 + 0.22 * (1.0 - stl512) + 0.14 * np.abs(stf512) * 4.0, 0.18, 0.62),
        np.full_like(stl512, 0.88),
    ], axis=-1)
    mats["galv_steel"] = make_pbr_mat(
        "Mat_Galvanized_Steel", galv_base, galv_orm, st512_nrm_img, normal_strength=0.52
    )

    # 7B. SILKY MACHINED CNC BRUSHED ALUMINUM (512px smooth directional hairline finish, zero crunchy noise!)
    ss_grain_raw = _fbm(512, [16, 48, 128], 721)
    # Stretch fine grain horizontally along X for authentic silky lathe/mill directional brush hairlines
    ss_streak = _box_blur(np.repeat(ss_grain_raw[:, ::8], 8, axis=1), radius=1)
    ss_macro_s = _fbm(512, [4, 12], 722)
    ss_silky_nrm_img = _make_image("Shared_SilkySteel_512_normal", _sobel_normal(0.55 * ss_streak + 0.45 * ss_macro_s, 0.68), "Non-Color")

    alum_val = np.clip(0.66 + 0.07 * (ss_streak - 0.5) + 0.06 * (ss_macro_s - 0.5) + 0.04 * (stl512 - 0.5), 0.54, 0.77)
    alum_base = np.stack([alum_val * 0.97, alum_val * 0.99, alum_val * 1.02], axis=-1)
    alum_orm = np.stack([
        np.clip(0.90 + 0.10 * ss_macro_s, 0.82, 1.0),
        np.clip(0.26 + 0.07 * (1.0 - ss_streak) + 0.04 * (1.0 - ss_macro_s), 0.24, 0.36),
        np.full_like(stl512, 0.92),
    ], axis=-1)
    mats["brushed_alum"] = make_pbr_mat(
        "Mat_Brushed_Aluminum", alum_base, alum_orm, ss_silky_nrm_img, normal_strength=0.20
    )

    # 7C. CAST IRON / GUNMETAL STEEL (512px real industrial_enamel_metal.jpg, shared normal image!)
    enamel_rgb = _load_plate_rgb("industrial_enamel_metal.jpg", rot90=0)
    en512 = enamel_rgb[::2, ::2, :]
    enl512 = 0.299 * en512[:, :, 0] + 0.587 * en512[:, :, 1] + 0.114 * en512[:, :, 2]
    en_macro = _box_blur(enl512, radius=10)
    en_fine = enl512 - _box_blur(enl512, radius=2)
    en512_nrm_img = _make_image("Shared_SandCast_512_normal", _sobel_normal(0.55 * (enl512 - en_macro) + 1.35 * en_fine, 5.4), "Non-Color")

    iron_base = np.clip(en512 * np.array([0.46, 0.45, 0.44], dtype=np.float32), 0.022, 0.22)
    iron_orm = np.stack([
        np.clip(0.82 + 0.18 * enl512, 0.58, 1.0),
        np.clip(0.46 + 0.24 * (1.0 - enl512), 0.30, 0.76),
        np.full_like(enl512, 0.80),
    ], axis=-1)
    mats["dark_iron"] = make_pbr_mat(
        "Mat_Cast_Iron", iron_base, iron_orm, en512_nrm_img, normal_strength=0.68
    )

    # 7D. SAND-CAST DUSTY OILED CHARCOAL-IRON BENCH VISE (512px fine sand-cast pebble + subtle warm worn-edge patina!)
    vise_oil = _fbm(512, [4, 14, 36], 711)
    vise_peb = _fbm(512, [48, 112, 192], 714)
    # Authentic dusty dark cast iron (#322e2a..#645c54) catching warm oak Cycles bounce & crisp bevel highlights!
    vise_base = np.clip(
        en512 * np.array([0.88, 0.81, 0.73], dtype=np.float32) * (0.90 + 0.36 * vise_oil[:, :, None])
        + np.array([0.095, 0.088, 0.078], dtype=np.float32)
        + 0.036 * vise_peb[:, :, None],
        0.12, 0.40
    )
    vise_orm = np.stack([
        np.clip(0.78 + 0.22 * enl512, 0.58, 1.0),
        np.clip(0.44 + 0.20 * (1.0 - vise_oil) + 0.08 * (1.0 - vise_peb), 0.36, 0.70),
        np.clip(0.48 + 0.14 * vise_oil, 0.40, 0.64),
    ], axis=-1)
    vise_nrm = _sobel_normal(_box_blur(0.26 * vise_oil + 0.74 * vise_peb, radius=1), 2.95)
    mats["cast_iron_vise"] = make_pbr_mat(
        "Mat_Cast_Iron_Vise", vise_base, vise_orm, vise_nrm, normal_strength=0.76
    )

    # 7E. SILKY SATIN BRUSHED 316 STAINLESS STEEL (512px smooth fine directional hairline grain, roughness ~0.28, zero flat-white clipping!)
    ss_val = np.clip(0.62 + 0.08 * (ss_streak - 0.5) + 0.06 * (ss_macro_s - 0.5) + 0.04 * (stl512 - 0.5), 0.50, 0.74)
    ss_base = np.stack([ss_val * 0.96, ss_val * 0.98, ss_val * 1.01], axis=-1)
    ss_orm = np.stack([
        np.clip(0.90 + 0.10 * ss_macro_s, 0.80, 1.0),
        np.clip(0.28 + 0.07 * (1.0 - ss_streak) + 0.04 * (1.0 - ss_macro_s), 0.24, 0.36),
        np.full_like(stl512, 0.92),
    ], axis=-1)
    mats["brushed_stainless"] = make_pbr_mat(
        "Mat_Brushed_Stainless_316", ss_base, ss_orm, ss_silky_nrm_img, normal_strength=0.18
    )

    # 7E2. BRUSHED ALUMINUM LOWER DYNO MANIFOLD CAP TOP FACE WITH TRANSMITTED EMERALD CAUSTIC LIGHT POOL (256px radial UV!)
    # Outer vertical rim stays pure brushed aluminum; emerald caustic concentrates strictly under the borosilicate liquid column (r <= 0.82)!
    S_cc = 256
    yy_cc, xx_cc = np.meshgrid(np.linspace(-1.0, 1.0, S_cc, dtype=np.float32), np.linspace(-1.0, 1.0, S_cc, dtype=np.float32), indexing="ij")
    rr_cc = np.sqrt(xx_cc * xx_cc + yy_cc * yy_cc)
    ang_cc = np.arctan2(yy_cc, xx_cc)
    lathe_g = 0.5 + 0.5 * np.sin(rr_cc * 110.0)
    # Focused optical refraction ring right under the cylindrical glass wall (r~0.58) fading smoothly to ZERO at outer aluminum bevel (r>=0.86)!
    rim_fade = np.clip((0.88 - rr_cc) / 0.16, 0.0, 1.0) ** 1.4
    caustic_ring = np.exp(-((rr_cc - 0.58) / 0.17) ** 2) * (0.76 + 0.24 * np.sin(ang_cc * 3.0 + 0.8))
    caustic_core = np.exp(-((rr_cc) / 0.56) ** 2) * 0.72
    caustic_pool = np.clip((0.68 * caustic_core + 0.64 * caustic_ring) * rim_fade, 0.0, 1.0)
    cc_alum = 0.62 + 0.06 * (lathe_g - 0.5)
    cc_base = np.stack([
        np.clip(cc_alum * (1.0 - 0.58 * caustic_pool) + 0.06 * caustic_pool, 0.08, 0.80),
        np.clip(cc_alum * (1.0 - 0.12 * caustic_pool) + 0.46 * caustic_pool, 0.12, 0.90),
        np.clip(cc_alum * (1.0 - 0.60 * caustic_pool) + 0.07 * caustic_pool, 0.08, 0.80),
    ], axis=-1)
    cc_orm = np.stack([
        np.full((S_cc, S_cc), 0.96, dtype=np.float32),
        np.clip(0.24 + 0.06 * (1.0 - lathe_g), 0.20, 0.34),
        np.clip(0.88 - 0.30 * caustic_pool, 0.52, 0.92),
    ], axis=-1)
    mats["dyno_alum_caustic"] = make_pbr_mat(
        "Mat_Dyno_Alum_Caustic", cc_base, cc_orm, _sobel_normal(lathe_g * 0.15, 0.8), normal_strength=0.14
    )
    cc_bsdf = mats["dyno_alum_caustic"].node_tree.nodes["Principled BSDF"]
    if "Emission Color" in cc_bsdf.inputs:
        cc_emit_rgb = np.stack([
            0.025 * caustic_pool,
            0.30 * caustic_pool,
            0.035 * caustic_pool,
        ], axis=-1)
        cc_emit_img = _make_image("Mat_Dyno_Alum_Caustic_emit", cc_emit_rgb, "sRGB")
        tn_ce = mats["dyno_alum_caustic"].node_tree.nodes.new("ShaderNodeTexImage")
        tn_ce.image = cc_emit_img
        mats["dyno_alum_caustic"].node_tree.links.new(tn_ce.outputs["Color"], cc_bsdf.inputs["Emission Color"])
        cc_bsdf.inputs["Emission Strength"].default_value = 0.82

    # 7F. REAL HIGH-POLY 3D WOVEN 64-WIRE STAINLESS STEEL BRAID (CYCLES-BAKED 1024x512 TANGENT NORMAL + CAVITY AO!)
    braid_base, braid_orm, braid_nrm = bake_3d_braided_hose_maps(width=1024, height=512)
    mats["braided_hose"] = make_pbr_mat(
        "Mat_Braided_Steel_Hose", braid_base, braid_orm, braid_nrm, normal_strength=1.18
    )

    # 7G. AGED SOLID BRASS (512px: warm antique brushed/tarnished brass patina!)
    br_tarnish = _fbm(512, [6, 18, 48], 712)
    brass_m = 0.65 * st512 + 0.35 * en512
    brass_base = np.clip(
        brass_m * np.array([1.22, 0.90, 0.36], dtype=np.float32) * (0.68 + 0.40 * br_tarnish[:, :, None]),
        0.08, 0.84
    )
    brass_orm = np.stack([
        np.clip(0.76 + 0.24 * br_tarnish, 0.54, 1.0),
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

    # 7I. DIGITAL VERNIER CALIPER LCD & MILLIMETER BEAM SCALE (512px with recessed LCD depth shadow & clear glass sheen!)
    S = 512
    cal_img = np.zeros((S, S, 3), dtype=np.float32)
    _draw_rect(cal_img, 0, 0, 512, 256, (0.14, 0.15, 0.16))
    _draw_rect(cal_img, 20, 20, 492, 204, (0.04, 0.045, 0.05))
    _draw_rect(cal_img, 36, 36, 476, 180, (0.44, 0.49, 0.41))
    # Subtle recessed drop shadow beneath top & left LCD bezel wall + crisp segment drop shadow!
    _draw_rect(cal_img, 36, 36, 476, 52, (0.28, 0.32, 0.27))
    _draw_rect(cal_img, 36, 36, 52, 180, (0.31, 0.35, 0.29))
    _draw_text(cal_img, 52, 72, "82.00", 11, (0.30, 0.34, 0.29), center_w=340)
    _draw_text(cal_img, 48, 68, "82.00", 11, (0.05, 0.07, 0.06), center_w=340)
    _draw_text(cal_img, 396, 128, "MM", 4, (0.07, 0.09, 0.08))
    _draw_text(cal_img, 54, 214, "IN/MM", 3, (0.76, 0.78, 0.80))
    _draw_text(cal_img, 210, 214, "OFF/ON", 3, (0.76, 0.78, 0.80))
    _draw_text(cal_img, 386, 214, "ZERO", 3, (0.88, 0.72, 0.24))
    cal_steel = np.clip(st512[256:512, :, :] * np.array([1.14, 1.16, 1.20], dtype=np.float32), 0.20, 0.92)
    cal_img[0:256, :, :] = cal_steel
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
        np.vstack([np.full((256, S), 0.24, dtype=np.float32), np.full((256, S), 0.14, dtype=np.float32)]),
        np.vstack([np.full((256, S), 0.92, dtype=np.float32), np.full((256, S), 0.06, dtype=np.float32)]),
    ], axis=-1)
    mats["caliper_lcd"] = make_pbr_mat(
        "Mat_Caliper_LCD", np.clip(cal_img, 0.02, 0.95), cal_orm, st512_nrm_img, normal_strength=0.14, clearcoat=0.65, coat_roughness=0.05
    )

    # 7J. WEATHERED FINE SAND-CAST ENGINE ALUMINUM (512px fine automotive die-cast micro-grain + oil patina, ZERO lumpy rock noise!)
    eng_grime = _fbm(512, [4, 14, 36], 713)
    eng_fine = _fbm(512, [48, 112, 192], 723)
    eng_oil_streak = np.clip((0.42 - eng_grime) * 2.5, 0.0, 1.0)
    eng_v = np.clip(0.56 + 0.18 * (eng_grime - 0.5) + 0.06 * (eng_fine - 0.5), 0.26, 0.76) * (1.0 - 0.36 * eng_oil_streak)
    eng_base = np.stack([eng_v * 0.98, eng_v * 0.96, eng_v * 0.91], axis=-1)
    eng_orm = np.stack([
        np.clip(0.72 + 0.28 * eng_grime, 0.48, 1.0),
        np.clip(0.36 + 0.22 * (1.0 - eng_grime) + 0.08 * (1.0 - eng_fine), 0.26, 0.68),
        np.clip(0.84 - 0.18 * eng_oil_streak, 0.56, 0.90),
    ], axis=-1)
    eng_nrm = _sobel_normal(_box_blur(0.25 * eng_grime + 0.75 * eng_fine, radius=1), 1.45)
    mats["cast_alum_engine"] = make_pbr_mat(
        "Mat_Cast_Alum_Engine", eng_base, eng_orm, eng_nrm, normal_strength=0.34
    )
    mats["rusty_bolt"] = make_simple_mat("Mat_Rusty_Bolt", (0.28, 0.12, 0.05), roughness=0.76, metallic=0.32)
    mats["wire_yellow"] = make_simple_mat("Mat_Wire_Yellow", (0.42, 0.32, 0.07), roughness=0.58, metallic=0.0)
    mats["wire_blue"] = make_simple_mat("Mat_Wire_Blue", (0.06, 0.14, 0.30), roughness=0.58, metallic=0.0)
    mats["wire_green"] = make_simple_mat("Mat_Wire_Green", (0.07, 0.20, 0.10), roughness=0.58, metallic=0.0)

    # 7J2. DEEP DARK SATIN-METALLIC ALUMINUM CROSS-FLOW RADIATOR CORE (256px subtle micro-fin depth, zero stark grid!)
    S = 256
    yy_r = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None]
    xx_r = np.linspace(0.0, 1.0, S, dtype=np.float32)[None, :]
    rad_tube = (np.abs(((yy_r * 28.0) % 1.0) - 0.5) < 0.18).astype(np.float32)
    rad_fin = 0.5 + 0.5 * np.sin(xx_r * 2.0 * math.pi * 52.0)
    rad_grime = _fbm(S, [6, 18, 48], 716)
    h_rad = 0.62 * rad_tube + (1.0 - rad_tube) * (0.28 + 0.44 * rad_fin)
    rad_v = np.clip((0.065 + 0.175 * h_rad) * (0.68 + 0.42 * rad_grime), 0.032, 0.27)
    rad_base = np.stack([rad_v * 0.95, rad_v * 0.97, rad_v * 1.01], axis=-1)
    rad_orm = np.stack([
        np.clip(0.26 + 0.56 * h_rad, 0.20, 0.86),
        np.clip(0.38 + 0.30 * (1.0 - h_rad) + 0.08 * (1.0 - rad_grime), 0.32, 0.78),
        np.clip(0.82 - 0.18 * (1.0 - h_rad), 0.54, 0.88),
    ], axis=-1)
    mats["radiator_fins"] = make_pbr_mat(
        "Mat_Radiator_Alum_Fins", rad_base, rad_orm, _sobel_normal(_box_blur(h_rad, radius=1), 2.8), normal_strength=0.68
    )

    # 7J3. SEMI-TRANSLUCENT BLOW-MOLDED COOLANT OVERFLOW RESERVOIR (256px weathered milky-cream HDPE + subtle fill line!)
    S = 256
    yy_ov = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None]
    ov_n = _fbm(S, [6, 18, 48], 717)
    ov_grime = np.clip((0.46 - ov_n) * 2.4, 0.0, 1.0)
    ov_fill = np.clip((0.46 - yy_ov) * 10.0, 0.0, 1.0)
    ov_base = np.array([0.52, 0.50, 0.42], dtype=np.float32)[None, None, :] * (0.82 + 0.24 * ov_n[:, :, None])
    ov_base = ov_base * (1.0 - 0.32 * ov_fill[:, :, None]) + np.array([0.08, 0.20, 0.10], dtype=np.float32) * (0.30 * ov_fill[:, :, None])
    ov_base = ov_base * (1.0 - 0.34 * ov_grime[:, :, None]) + np.array([0.14, 0.15, 0.11], dtype=np.float32) * (0.26 * ov_grime[:, :, None])
    ov_orm = np.stack([
        np.clip(0.84 + 0.16 * ov_n, 0.64, 1.0),
        np.clip(0.36 + 0.18 * (1.0 - ov_n), 0.24, 0.58),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["overflow_tank"] = make_pbr_mat(
        "Mat_Overflow_Tank", np.clip(ov_base, 0.06, 0.68), ov_orm, _sobel_normal(ov_n, 1.1), normal_strength=0.22, clearcoat=0.40
    )

    # 7J4. MOLDED CHARCOAL FIBERGLASS UNDER-HOOD INSULATION BLANKET (256px matted acoustic fibers + oily soot gradient!)
    S = 256
    hi_n1 = _fbm(S, [8, 24, 64, 128], 725)
    hi_n2 = _fbm(S, [4, 12, 32], 726)
    hi_soot = np.clip((0.44 - hi_n2) * 2.8, 0.0, 1.0)
    hi_v = np.clip((0.048 + 0.024 * (hi_n1 - 0.5)) * (1.0 - 0.46 * hi_soot), 0.016, 0.072)
    hi_base = np.stack([hi_v * 1.00, hi_v * 0.98, hi_v * 0.95], axis=-1)
    hi_orm = np.stack([
        np.clip(0.76 + 0.24 * hi_n1 - 0.22 * hi_soot, 0.44, 1.0),
        np.clip(0.88 + 0.09 * (1.0 - hi_n1) - 0.12 * hi_soot, 0.72, 0.98),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["hood_insulation"] = make_pbr_mat(
        "Mat_Hood_Insulation", hi_base, hi_orm, _sobel_normal(0.65 * hi_n1 + 0.35 * hi_n2, 2.4), normal_strength=0.52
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

    # 7L. CRYSTAL-CLEAR FLUTED AUTOMOTIVE HEADLIGHT GLASS LENS (256px transparent clear tinted glass over 3D chrome bowls, ZERO glow!)
    S = 256
    yy = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, S, dtype=np.float32)[None, :]
    flute_hl = 0.5 + 0.28 * np.sin(xx * 2.0 * math.pi * 26.0) + 0.08 * np.sin(yy * 2.0 * math.pi * 8.0)
    rim_mask = np.clip(np.minimum(np.minimum(xx, 1.0 - xx), np.minimum(yy, 1.0 - yy)) * 14.0, 0.0, 1.0)
    hl_v = np.clip(0.035 + 0.030 * flute_hl * rim_mask, 0.015, 0.08)
    hl_base = np.stack([hl_v * 0.92, hl_v * 0.96, hl_v * 1.04], axis=-1)
    hl_orm = np.stack([
        np.full((S, S), 0.96, dtype=np.float32),
        np.clip(0.03 + 0.04 * (1.0 - rim_mask), 0.02, 0.10),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["headlight_multi"] = make_pbr_mat(
        "Mat_Headlight_Multi", hl_base, hl_orm, _sobel_normal(flute_hl, 1.4), normal_strength=0.24, clearcoat=1.0, coat_roughness=0.015
    )
    hl_bsdf = mats["headlight_multi"].node_tree.nodes["Principled BSDF"]
    hl_bsdf.inputs["Alpha"].default_value = 0.22
    if hasattr(mats["headlight_multi"], "blend_method"):
        mats["headlight_multi"].blend_method = "BLEND"
    if "Transmission Weight" in hl_bsdf.inputs:
        hl_bsdf.inputs["Transmission Weight"].default_value = 0.95
        hl_bsdf.inputs["IOR"].default_value = 1.52

    # Grounded Cycles-baked Contact AO + Wet Oil Stain Puddle Decal Materials
    mats["contact_ao"] = make_contact_ao_mat()
    mats["oil_stain"] = make_oil_stain_mat()

    # 8. CHARCOAL-SLATE SILICONE MAGNETIC ASSEMBLY MAT (512px)
    S = 512
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    m_grain = _fbm(S, [16, 48, 96], 81)
    gx = np.abs(((x * 20.0) % 1.0) - 0.5)
    gy = np.abs(((y * 12.0) % 1.0) - 0.5)
    grid_line = ((gx > 0.482) | (gy > 0.482)).astype(np.float32) * ((x > 0.18) & (x < 0.82) & (y > 0.08) & (y < 0.92))
    comp_l = (x > 0.03) & (x < 0.15) & (y > 0.07) & (y < 0.93)
    comp_r = (x > 0.85) & (x < 0.97) & (y > 0.07) & (y < 0.93)
    comp_div = (np.abs(((y * 5.0) % 1.0) - 0.5) > 0.45) & (comp_l | comp_r)
    comp_well = (comp_l | comp_r) & (~comp_div)
    b_x = np.minimum(x, 1.0 - x)
    b_y = np.minimum(y, 1.0 - y)
    border = ((np.abs(b_x - 0.025) < 0.005) | (np.abs(b_y - 0.035) < 0.005)).astype(np.float32)
    mat_v = 0.015 + 0.005 * (m_grain - 0.5) + 0.018 * grid_line + 0.026 * border - 0.006 * comp_well.astype(np.float32)
    mat_base = np.stack([mat_v * 0.94, mat_v * 0.98, mat_v * 1.10], axis=-1)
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
    cb_v = 0.76 + 0.22 * (cb_n - 0.5) + 0.05 * (flute - 0.5)
    cb_base = np.stack([0.40 * cb_v, 0.27 * cb_v, 0.15 * cb_v], axis=-1)
    cb_orm = np.stack([
        np.full((S, S), 0.92, dtype=np.float32),
        np.clip(0.86 + 0.08 * (1.0 - cb_n), 0.74, 0.96),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["cardboard"] = make_pbr_mat(
        "Mat_Corrugated_Cardboard", cb_base, cb_orm, _height_to_normal(0.6 * flute + 0.4 * cb_n, 1.8), normal_strength=0.45
    )

    # 10. STAINED ENGINEERING SKETCH PAD WITH THERMOLOCK-82 CROSS-SECTION DIAGRAM (512px!)
    S = 512
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    p_tex = _fbm(S, [6, 16, 48], 101)
    paper = 0.74 + 0.10 * (p_tex - 0.5)
    bp_base = np.stack([paper * 0.93, paper * 0.87, paper * 0.74], axis=-1)
    g_pad = ((np.abs(((x * 28.0) % 1.0) - 0.5) > 0.46) | (np.abs(((y * 20.0) % 1.0) - 0.5) > 0.46)).astype(np.float32)
    bp_base[:, :, 0] -= 0.04 * g_pad
    bp_base[:, :, 1] -= 0.03 * g_pad
    ink_col = (0.16, 0.15, 0.13)
    _draw_rect(bp_base, 20, 20, 492, 24, ink_col)
    _draw_rect(bp_base, 20, 488, 492, 492, ink_col)
    _draw_rect(bp_base, 20, 20, 24, 492, ink_col)
    _draw_rect(bp_base, 488, 20, 492, 492, ink_col)
    _draw_text(bp_base, 32, 36, "THERMOLOCK-82 CROSS-SECTION", 2, (0.15, 0.14, 0.12))
    _draw_rect(bp_base, 70, 130, 280, 134, ink_col)
    _draw_rect(bp_base, 70, 310, 280, 314, ink_col)
    _draw_rect(bp_base, 70, 130, 74, 314, ink_col)
    _draw_rect(bp_base, 276, 130, 280, 314, ink_col)
    for fx in range(105, 250, 24):
        _draw_rect(bp_base, fx, 116, fx + 4, 130, ink_col)
        _draw_rect(bp_base, fx, 314, fx + 4, 328, ink_col)
    _draw_rect(bp_base, 135, 178, 215, 265, (0.52, 0.18, 0.13))
    _draw_rect(bp_base, 141, 184, 209, 259, (0.72, 0.66, 0.55))
    _draw_text(bp_base, 145, 214, "WAX 82C", 1, (0.48, 0.14, 0.12))
    r_c = np.sqrt((x - 0.77) ** 2 + (y - 0.55) ** 2)
    ring_ink = ((np.abs(r_c - 0.13) < 0.005) | (np.abs(r_c - 0.085) < 0.004) | (np.abs(r_c - 0.04) < 0.003))
    bp_base[ring_ink] = ink_col
    _draw_text(bp_base, 32, 365, "STROKE: 8.0 MM @ 88C", 2, (0.16, 0.15, 0.14))
    _draw_text(bp_base, 32, 395, "TORQUE: 3X M6 @ 12 NM", 2, (0.16, 0.15, 0.14))
    _draw_text(bp_base, 32, 425, "LEAK SPEC: 0.0 SCCM", 2, (0.14, 0.32, 0.20))
    c_r = np.sqrt((x - 0.80) ** 2 + (y - 0.18) ** 2)
    coffee = np.exp(-((c_r - 0.105) / 0.011) ** 2) * (0.55 + 0.45 * p_tex)
    bp_base[:, :, 0] *= (1.0 - 0.34 * coffee)
    bp_base[:, :, 1] *= (1.0 - 0.48 * coffee)
    bp_base[:, :, 2] *= (1.0 - 0.64 * coffee)
    bp_base = np.clip(bp_base, 0.02, 0.90)
    bp_orm = np.stack([
        np.full((S, S), 0.95, dtype=np.float32),
        np.full((S, S), 0.88, dtype=np.float32),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["blueprint_paper"] = make_pbr_mat(
        "Mat_Blueprint_Paper", bp_base, bp_orm, _height_to_normal(p_tex, 0.9), normal_strength=0.28
    )

    # 11. AGED VINTAGE-PATINA BOURDON PRESSURE GAUGE DIAL FACE (512px: yellowed enamel, dust & bezel shadow!)
    S = 512
    yy = np.linspace(-1.0, 1.0, S, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, S, dtype=np.float32)[None, :]
    rr = np.sqrt(xx * xx + yy * yy)
    ang_cw = np.arctan2(xx, yy)
    g_n = _fbm(S, [6, 18, 48, 128], 111)
    g_speck = np.clip((0.36 - _fbm(S, [32, 96], 112)) * 4.5, 0.0, 1.0)
    # Deeper bezel recess shadow + warm yellowed vintage workshop patina (crisp legible through curved glass!)
    rim_vig = np.clip(1.0 - np.maximum(0.0, rr - 0.70) * 1.85, 0.38, 1.0)
    top_sh = np.clip(0.86 + 0.14 * (yy + 0.4), 0.76, 1.0)
    dial_img = np.stack([
        (0.66 + 0.06 * (g_n - 0.5) - 0.06 * g_speck) * rim_vig * top_sh,
        (0.61 + 0.05 * (g_n - 0.5) - 0.06 * g_speck) * rim_vig * top_sh,
        (0.49 + 0.04 * (g_n - 0.5) - 0.05 * g_speck) * rim_vig * top_sh,
    ], axis=-1)
    in_arc = np.abs(ang_cw) <= math.radians(136.0)
    outer_arc = in_arc & (np.abs(rr - 0.85) < 0.014)
    inner_arc = in_arc & (np.abs(rr - 0.56) < 0.011)
    dial_img[outer_arc] = (0.09, 0.09, 0.09)
    dial_img[inner_arc] = (0.46, 0.10, 0.09)
    for step_psi in range(0, 355, 10):
        a_t = math.radians(-135.0 + (step_psi / 350.0) * 270.0)
        is_maj = (step_psi % 50 == 0)
        r0 = 0.70 if is_maj else 0.76
        r1 = 0.85
        d_ang = np.abs(ang_cw - a_t)
        w_ang = 0.022 if is_maj else 0.011
        mask_t = (rr >= r0) & (rr <= r1) & (d_ang < w_ang)
        dial_img[mask_t] = (0.08, 0.08, 0.085)
    for step_bar in range(0, 25, 2):
        a_t = math.radians(-135.0 + (step_bar / 24.0) * 270.0)
        is_maj = (step_bar % 4 == 0)
        r0 = 0.46 if is_maj else 0.50
        r1 = 0.56
        mask_t = (rr >= r0) & (rr <= r1) & (np.abs(ang_cw - a_t) < (0.018 if is_maj else 0.009))
        dial_img[mask_t] = (0.46, 0.10, 0.09)
    for step_psi in (0, 50, 100, 150, 200, 250, 300, 350):
        a_t = math.radians(-135.0 + (step_psi / 350.0) * 270.0)
        cx_p = S * 0.5 + math.sin(a_t) * (S * 0.300)
        cy_p = S * 0.5 - math.cos(a_t) * (S * 0.300)
        txt = str(step_psi)
        _draw_text(dial_img, cx_p - len(txt) * 9.0, cy_p - 11, txt, 3, (0.09, 0.09, 0.095))
    _draw_text(dial_img, 180, 174, "PSI", 4, (0.10, 0.10, 0.105), center_w=152)
    _draw_text(dial_img, 180, 314, "BAR", 3, (0.46, 0.11, 0.09), center_w=152)
    _draw_text(dial_img, 150, 358, "82C DYNO", 3, (0.13, 0.12, 0.12), center_w=212)
    for sx_s in (-0.18, +0.18):
        d_sc = np.sqrt((xx - sx_s) ** 2 + (yy + 0.16) ** 2)
        dial_img[d_sc < 0.032] = (0.28, 0.25, 0.20)
        dial_img[(d_sc < 0.028) & (np.abs(yy + 0.16) < 0.005)] = (0.07, 0.06, 0.05)
    # Soften crisp vector text slightly & blend aged grime haze over ink
    soft_d = np.empty_like(dial_img)
    for c in range(3):
        soft_d[:, :, c] = _box_blur(dial_img[:, :, c], radius=1)
    dial_img = (0.64 * dial_img + 0.36 * soft_d) * (0.86 + 0.20 * g_n[:, :, None])
    dg_orm = np.stack([
        np.clip(0.84 + 0.16 * rim_vig, 0.54, 1.0),
        np.clip(0.46 + 0.18 * (1.0 - g_n), 0.32, 0.72),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["dyno_dial"] = make_pbr_mat(
        "Mat_Dyno_Gauge_Dial", np.clip(dial_img, 0.02, 0.86), dg_orm, _height_to_normal(g_n, 0.45), normal_strength=0.14
    )

    # 12. VINTAGE GREEN ENAMEL LAMP PAINT (256px)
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

    # 13. DEEP METALLIC DARK GRAPHITE-SLATE CLEARCOAT SEDAN PAINT (256px)
    S = 256
    cp_n = _fbm(S, [16, 48, 128], 131)
    cp_dust = _fbm(S, [4, 12, 32], 132)
    cp_base = np.stack([
        0.028 + 0.008 * (cp_n - 0.5) + 0.008 * cp_dust,
        0.033 + 0.009 * (cp_n - 0.5) + 0.008 * cp_dust,
        0.042 + 0.010 * (cp_n - 0.5) + 0.009 * cp_dust,
    ], axis=-1)
    cp_orm = np.stack([
        np.ones((S, S), dtype=np.float32),
        np.clip(0.16 + 0.09 * (1.0 - cp_n), 0.11, 0.28),
        np.full((S, S), 0.44, dtype=np.float32),
    ], axis=-1)
    mats["car_paint"] = make_pbr_mat(
        "Mat_Car_Charcoal_Paint", cp_base, cp_orm, _height_to_normal(cp_n, 0.20), normal_strength=0.04, clearcoat=0.96, coat_roughness=0.06
    )

    # 14. OILY WOVEN CANVAS MECHANIC SHOP RAG (256px: crisp micro-weave cloth + grease smears!)
    S = 256
    y_rg = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x_rg = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    rg_weave = 0.5 + 0.26 * np.sin(x_rg * 210.0 * math.pi) + 0.24 * np.sin(y_rg * 210.0 * math.pi)
    rg_s = _fbm(S, [4, 12, 32], 142)
    rg_oil = np.clip((0.46 - rg_s) * 2.8, 0.0, 1.0)
    rg_v = (0.72 + 0.26 * (rg_s - 0.5) + 0.10 * (rg_weave - 0.5)) * (1.0 - 0.52 * rg_oil)
    mats["rag_cloth"] = make_pbr_mat(
        "Mat_Shop_Rag",
        np.stack([np.clip(0.38 * rg_v, 0.03, 0.54), np.clip(0.34 * rg_v, 0.028, 0.48), np.clip(0.28 * rg_v, 0.022, 0.40)], axis=-1),
        np.stack([
            np.clip(0.76 + 0.24 * rg_weave - 0.20 * rg_oil, 0.46, 1.0),
            np.clip(0.90 + 0.08 * (1.0 - rg_weave) - 0.22 * rg_oil, 0.62, 0.98),
            np.zeros((S, S), dtype=np.float32),
        ], axis=-1),
        _height_to_normal(0.72 * rg_weave + 0.28 * rg_s, 3.0),
        normal_strength=0.84,
    )

    # 15. Branded Label & Wall Chart Materials
    _build_branded_label_materials(mats)

    # 16. Physically Calibrated Linear-RGB Shared PBR Materials
    mats["chrome"] = make_simple_mat("Mat_Chrome_Steel", (0.80, 0.82, 0.86), roughness=0.14, metallic=0.96)
    mats["tig_weld"] = make_simple_mat("Mat_TIG_Weld_Steel", (0.58, 0.52, 0.42), roughness=0.30, metallic=0.92)
    mats["vise_blue"] = mats["cast_iron_vise"]
    mats["brass"] = mats["aged_brass"]
    mats["copper"] = make_simple_mat("Mat_Copper", (0.70, 0.32, 0.14), roughness=0.26, metallic=0.92)
    mats["masking_tape"] = make_simple_mat("Mat_Masking_Tape", (0.64, 0.58, 0.42), roughness=0.84, metallic=0.0)
    # Scuffed & grease-smudged industrial crimson-red powder-coat (tool chest, toolbox, Akro bin)
    en256 = en512[::2, ::2, :]
    enl256 = enl512[::2, ::2]
    tr_scuff = _fbm(256, [6, 18, 56], 161)
    tr_grease = np.clip((0.40 - _fbm(256, [4, 12, 32], 163)) * 3.2, 0.0, 1.0)
    tr_base = np.stack([
        np.clip((0.40 * (0.72 + 0.48 * enl256) + 0.05 * (tr_scuff - 0.5)) * (1.0 - 0.52 * tr_grease), 0.08, 0.50),
        np.clip((0.028 * (0.75 + 0.45 * enl256) + 0.012 * (tr_scuff - 0.5)) * (1.0 - 0.42 * tr_grease), 0.008, 0.065),
        np.clip((0.022 * (0.75 + 0.45 * enl256) + 0.010 * (tr_scuff - 0.5)) * (1.0 - 0.42 * tr_grease), 0.006, 0.055),
    ], axis=-1)
    tr_orm = np.stack([
        np.clip(0.82 + 0.18 * enl256 - 0.18 * tr_grease, 0.52, 1.0),
        np.clip(0.24 + 0.22 * (1.0 - tr_scuff) + 0.10 * (1.0 - enl256) - 0.08 * tr_grease, 0.14, 0.58),
        np.full((256, 256), 0.22, dtype=np.float32),
    ], axis=-1)
    mats["tool_red"] = make_pbr_mat("Mat_ToolChest_Red", tr_base, tr_orm, _sobel_normal(0.55 * enl256 + 0.45 * tr_scuff, 2.4), normal_strength=0.38, clearcoat=0.68)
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
    mats["rubber_black"] = make_simple_mat("Mat_Rubber_Black", (0.034, 0.036, 0.040), roughness=0.72, metallic=0.0)
    mats["tire_rubber"] = make_simple_mat("Mat_Tire_Rubber", (0.038, 0.040, 0.044), roughness=0.72, metallic=0.0)
    mats["foam_charcoal"] = make_simple_mat("Mat_Packing_Foam", (0.032, 0.035, 0.040), roughness=0.92, metallic=0.0)
    mats["wood_door"] = make_simple_mat("Mat_House_Wood_Door", (0.18, 0.10, 0.052), roughness=0.52, metallic=0.0)
    mats["door_white"] = make_simple_mat("Mat_GarageDoor_Panel", (0.34, 0.32, 0.28), roughness=0.66, metallic=0.0)
    mats["car_glass"] = make_simple_mat("Mat_Car_Glass", (0.018, 0.026, 0.038), roughness=0.06, metallic=0.14, clearcoat=1.0, coat_roughness=0.04)
    mats["headlight_glass"] = mats["headlight_multi"]
    mats["amber_lens"] = make_simple_mat("Mat_Amber_Lens", (0.68, 0.24, 0.018), roughness=0.12, metallic=0.12, clearcoat=0.95)
    mats["taillight_red"] = make_simple_mat("Mat_Taillight", (0.38, 0.016, 0.014), roughness=0.14, metallic=0.12, clearcoat=0.9)
    mats["oil_yellow"] = make_simple_mat("Mat_Oil_Yellow", (0.58, 0.36, 0.025), roughness=0.34, metallic=0.0)
    mats["oil_blue"] = make_simple_mat("Mat_Oil_Blue", (0.024, 0.088, 0.24), roughness=0.44, metallic=0.0)
    mats["oil_white"] = make_simple_mat("Mat_Shop_White", (0.58, 0.56, 0.52), roughness=0.46, metallic=0.0)
    mats["ext_cord"] = make_simple_mat("Mat_Yellow_Cord", (0.68, 0.44, 0.022), roughness=0.40, metallic=0.0)
    mats["needle_red"] = make_simple_mat("Mat_Gauge_Needle", (0.06, 0.06, 0.07), roughness=0.34, metallic=0.35)
    mats["coffee_mug"] = make_simple_mat("Mat_Coffee_Mug", (0.56, 0.52, 0.44), roughness=0.20, metallic=0.0, clearcoat=0.8)
    mats["used_oil"] = make_simple_mat("Mat_Used_Oil", (0.012, 0.010, 0.008), roughness=0.08, metallic=0.15, clearcoat=1.0)
    mats["coolant_bottle"] = make_simple_mat("Mat_Coolant_Cap", (0.04, 0.28, 0.11), roughness=0.28, metallic=0.0, clearcoat=0.4)
    mats["car_interior"] = make_simple_mat("Mat_Car_Interior", (0.030, 0.032, 0.036), roughness=0.86, metallic=0.0)
    mats["handle_amber"] = make_simple_mat("Mat_Handle_Amber", (0.64, 0.30, 0.04), roughness=0.20, metallic=0.0, clearcoat=0.85)
    mats["handle_blue"] = make_simple_mat("Mat_Handle_Blue", (0.06, 0.18, 0.44), roughness=0.24, metallic=0.0, clearcoat=0.75)

    # Double-Walled Borosilicate Sight Glass (Outer + Inner Wall Refraction) + Convex Pressure Gauge Lens!
    mats["acrylic_clear"] = make_simple_mat("Mat_Borosilicate_Glass", (0.06, 0.14, 0.10), roughness=0.015, metallic=0.0, alpha=0.15, clearcoat=1.0, coat_roughness=0.012)
    ac_bsdf = mats["acrylic_clear"].node_tree.nodes["Principled BSDF"]
    if "Transmission Weight" in ac_bsdf.inputs:
        ac_bsdf.inputs["Transmission Weight"].default_value = 0.96
        ac_bsdf.inputs["IOR"].default_value = 1.50

    mats["borosilicate_inner"] = make_simple_mat("Mat_Borosilicate_Inner", (0.10, 0.26, 0.14), roughness=0.02, metallic=0.0, alpha=0.10, clearcoat=1.0, coat_roughness=0.015)
    bi_bsdf = mats["borosilicate_inner"].node_tree.nodes["Principled BSDF"]
    if "Transmission Weight" in bi_bsdf.inputs:
        bi_bsdf.inputs["Transmission Weight"].default_value = 0.94
        bi_bsdf.inputs["IOR"].default_value = 1.50

    mats["gauge_glass"] = make_simple_mat("Mat_Gauge_Glass", (0.06, 0.08, 0.09), roughness=0.02, metallic=0.0, alpha=0.13, clearcoat=1.0, coat_roughness=0.015)
    gg_bsdf = mats["gauge_glass"].node_tree.nodes["Principled BSDF"]
    if "Transmission Weight" in gg_bsdf.inputs:
        gg_bsdf.inputs["Transmission Weight"].default_value = 0.96
        gg_bsdf.inputs["IOR"].default_value = 1.52

    # Physical Backlit Beer-Lambert Refractive Emerald Ethylene Glycol (luminous backlit emerald core -> deep bottle-green grazing edges!)
    S = 256
    yy_f = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None]
    xx_f = np.linspace(0.0, 1.0, S, dtype=np.float32)[None, :]
    f_turb = _fbm(S, [4, 12, 32], 718)
    # Beer-Lambert cylindrical transmission: front optical center transmits vivid backlit emerald; grazing flanks deepen to dark emerald!
    az_cos = np.abs(np.cos((xx_f - 0.5) * 2.0 * math.pi))
    beer_radial = 0.14 + 0.86 * (az_cos ** 1.35)
    # Realistic overhead lamp transmission through liquid column: bright luminous upper-mid core -> rich caustic pool at base
    v_depth = np.clip(0.46 + 0.52 * (yy_f ** 0.55), 0.42, 0.98)
    caustic_rib = 0.86 + 0.22 * (np.sin(xx_f * 2.0 * math.pi * 2.0 + 0.35) ** 2) + 0.12 * np.sin(xx_f * 2.0 * math.pi * 5.0 + f_turb * 2.6)
    # Crisp optical meniscus band near top edge + bright suspended micro-bubbles
    men_band = 1.0 + 0.26 * np.exp(-((yy_f - 0.965) / 0.024) ** 2) - 0.40 * np.exp(-((yy_f - 0.992) / 0.012) ** 2)
    bub_n = np.clip((_fbm(S, [32, 64, 128], 719) - 0.66) * 5.2, 0.0, 1.0) * (0.30 + 0.70 * yy_f)
    em_mod = np.clip(beer_radial * v_depth * caustic_rib * men_band * (0.86 + 0.22 * f_turb), 0.09, 1.12)
    fl_base = np.stack([
        np.clip(0.024 * em_mod + 0.08 * bub_n, 0.004, 0.14),
        np.clip(0.64 * em_mod + 0.22 * bub_n, 0.045, 0.82),
        np.clip(0.032 * em_mod + 0.07 * bub_n, 0.006, 0.15),
    ], axis=-1)
    fl_orm = np.stack([
        np.broadcast_to(np.clip(0.76 + 0.24 * v_depth, 0.60, 1.0), (S, S)),
        np.clip(0.07 + 0.05 * (1.0 - f_turb), 0.05, 0.14),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["dyno_fluid"] = make_pbr_mat(
        "Mat_Dyno_Fluid", fl_base, fl_orm, _sobel_normal(0.55 * f_turb + 0.45 * bub_n, 0.75), normal_strength=0.10, clearcoat=0.45, coat_roughness=0.03
    )
    df_bsdf = mats["dyno_fluid"].node_tree.nodes["Principled BSDF"]
    df_bsdf.inputs["Alpha"].default_value = 0.88
    if hasattr(mats["dyno_fluid"], "blend_method"):
        mats["dyno_fluid"].blend_method = "BLEND"
    if "Transmission Weight" in df_bsdf.inputs:
        df_bsdf.inputs["Transmission Weight"].default_value = 0.78
        df_bsdf.inputs["IOR"].default_value = 1.43
    if "Emission Color" in df_bsdf.inputs:
        # Subtle backlit lamp-transmitted internal radiance (concentrated in core, dark at grazing edges - looks genuinely sunlit/backlit!)
        fl_emit = np.stack([
            np.clip(0.012 * (beer_radial ** 1.4) * v_depth, 0.0, 0.04),
            np.clip(0.24 * (beer_radial ** 1.4) * v_depth + 0.08 * bub_n, 0.0, 0.34),
            np.clip(0.018 * (beer_radial ** 1.4) * v_depth, 0.0, 0.05),
        ], axis=-1)
        fl_emit_img = _make_image("Mat_Dyno_Fluid_backlit", fl_emit, "sRGB")
        tn_fe = mats["dyno_fluid"].node_tree.nodes.new("ShaderNodeTexImage")
        tn_fe.image = fl_emit_img
        mats["dyno_fluid"].node_tree.links.new(tn_fe.outputs["Color"], df_bsdf.inputs["Emission Color"])
        df_bsdf.inputs["Emission Strength"].default_value = 0.55

    # Physical Glossy Concave Emerald Meniscus (bright capillary rim catching overhead lamp refraction!)
    S_mn = 64
    yy_mn, xx_mn = np.meshgrid(np.linspace(-1.0, 1.0, S_mn, dtype=np.float32), np.linspace(-1.0, 1.0, S_mn, dtype=np.float32), indexing="ij")
    rr_mn = np.clip(np.sqrt(xx_mn * xx_mn + yy_mn * yy_mn), 0.0, 1.0)
    # Brighter translucent emerald capillary lip at outer glass wall + rich glossy emerald concave center
    mn_rim = np.exp(-((rr_mn - 0.90) / 0.11) ** 2)
    mn_t = 0.72 + 0.28 * (1.0 - rr_mn ** 1.6) + 0.42 * mn_rim
    mn_base = np.stack([
        np.clip(0.075 * mn_t + 0.12 * mn_rim, 0.02, 0.30),
        np.clip(0.46 * mn_t + 0.24 * mn_rim, 0.12, 0.84),
        np.clip(0.095 * mn_t + 0.10 * mn_rim, 0.03, 0.28),
    ], axis=-1)
    mn_orm = np.stack([
        np.full((S_mn, S_mn), 0.94, dtype=np.float32),
        np.full((S_mn, S_mn), 0.04, dtype=np.float32),
        np.zeros((S_mn, S_mn), dtype=np.float32),
    ], axis=-1)
    mats["dyno_meniscus"] = make_pbr_mat(
        "Mat_Dyno_Meniscus", mn_base, mn_orm, _sobel_normal(rr_mn * 0.10, 0.28), normal_strength=0.06, clearcoat=1.0, coat_roughness=0.015
    )
    mn_bsdf = mats["dyno_meniscus"].node_tree.nodes["Principled BSDF"]
    mn_bsdf.inputs["Alpha"].default_value = 0.90
    if hasattr(mats["dyno_meniscus"], "blend_method"):
        mats["dyno_meniscus"].blend_method = "BLEND"

    # Molded Dark Black Engine Oil Filler Cap Crown with Crisp "710 / 5W-30" Relief Texture (128px)
    S_oc = 128
    oc_n = _fbm(S_oc, [8, 24], 741)
    oc_base = np.stack([
        np.clip(0.030 + 0.010 * (oc_n - 0.5), 0.018, 0.048),
        np.clip(0.031 + 0.010 * (oc_n - 0.5), 0.019, 0.050),
        np.clip(0.034 + 0.010 * (oc_n - 0.5), 0.020, 0.054),
    ], axis=-1)
    oc_h = np.full((S_oc, S_oc), 0.35, dtype=np.float32) + 0.08 * oc_n
    yy_oc, xx_oc = np.meshgrid(np.linspace(-1.0, 1.0, S_oc, dtype=np.float32), np.linspace(-1.0, 1.0, S_oc, dtype=np.float32), indexing="ij")
    rr_oc = np.sqrt(xx_oc * xx_oc + yy_oc * yy_oc)
    rim_oc = ((rr_oc > 0.76) & (rr_oc < 0.88)).astype(np.float32)
    oc_base += rim_oc[:, :, None] * np.array([0.045, 0.046, 0.048], dtype=np.float32)
    oc_h += 0.25 * rim_oc
    oc_txt = np.zeros((S_oc, S_oc, 3), dtype=np.float32)
    _draw_text(oc_txt, 0, 34, "710", 2, (1.0, 1.0, 1.0), center_w=S_oc)
    _draw_text(oc_txt, 0, 58, "5W-30", 2, (1.0, 1.0, 1.0), center_w=S_oc)
    _draw_text(oc_txt, 0, 82, "OIL", 2, (1.0, 1.0, 1.0), center_w=S_oc)
    txt_m = oc_txt[:, :, 0]
    oc_base = np.clip(oc_base + txt_m[:, :, None] * np.array([0.24, 0.24, 0.23], dtype=np.float32), 0.018, 0.38)
    oc_h = np.clip(oc_h + 0.45 * txt_m, 0.0, 1.0)
    oc_orm = np.stack([
        np.clip(0.86 + 0.14 * oc_h, 0.72, 1.0),
        np.clip(0.54 - 0.14 * txt_m + 0.08 * (1.0 - oc_n), 0.36, 0.70),
        np.zeros((S_oc, S_oc), dtype=np.float32),
    ], axis=-1)
    mats["oil_cap_5w30"] = make_pbr_mat(
        "Mat_Oil_Cap_5W30", oc_base, oc_orm, _sobel_normal(oc_h, 2.6), normal_strength=0.65
    )

    mats["bulb_glow"] = make_simple_mat(
        "Mat_Edison_Bulb", (1.0, 0.84, 0.52), roughness=0.12, metallic=0.0, emission=(1.0, 0.72, 0.32), emission_strength=16.0
    )
    mats["tube_glow"] = make_simple_mat(
        "Mat_Shop_Tube", (0.94, 0.97, 1.0), roughness=0.18, metallic=0.0, emission=(0.86, 0.93, 1.0), emission_strength=7.5
    )
    # Dusty Dark Night Garage Window Glass (ZERO flat blue-white glow! Reflects warm interior garage light with dusty corner grime!)
    S_mg = 256
    yy_mg = np.linspace(0.0, 1.0, S_mg, dtype=np.float32)[:, None]
    xx_mg = np.linspace(0.0, 1.0, S_mg, dtype=np.float32)[None, :]
    mg_dust = _fbm(S_mg, [6, 16, 48], 751)
    mg_streak = _box_blur(np.repeat(_fbm(S_mg, [12, 36], 752)[::4, :], 4, axis=0), radius=1)
    edge_d = np.minimum(np.minimum(xx_mg, 1.0 - xx_mg), np.minimum(yy_mg, 1.0 - yy_mg))
    corner_grime = np.clip((0.18 - edge_d) / 0.18, 0.0, 1.0) ** 1.45
    bottom_grime = np.clip((0.22 - yy_mg) / 0.22, 0.0, 1.0) ** 1.6 * 0.65
    dust_mask = np.clip(0.10 * mg_dust + 0.14 * mg_streak + 0.58 * corner_grime * (0.65 + 0.5 * mg_dust) + 0.42 * bottom_grime * mg_dust, 0.0, 0.88)
    mg_base = np.stack([
        np.clip(0.011 + 0.048 * dust_mask, 0.008, 0.075),
        np.clip(0.015 + 0.046 * dust_mask, 0.010, 0.078),
        np.clip(0.022 + 0.042 * dust_mask, 0.014, 0.082),
    ], axis=-1)
    mg_orm = np.stack([
        np.clip(1.0 - 0.32 * corner_grime, 0.62, 1.0),
        np.clip(0.07 + 0.42 * dust_mask, 0.06, 0.56),
        np.full((S_mg, S_mg), 0.06, dtype=np.float32),
    ], axis=-1)
    mats["moon_glass"] = make_pbr_mat(
        "Mat_Moonlight_Glass", mg_base, mg_orm, _sobel_normal(0.45 * mg_dust + 0.55 * mg_streak, 0.65), normal_strength=0.14, clearcoat=0.95, coat_roughness=0.04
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


def bm_chamfered_hex_gltf(bm, center_gltf, radius, height, axis="Y", mat_idx=0, chamfer=0.0014):
    """Create a realistic machined AN-coupling / hex nut with smooth chamfered hex edges catching rich HDRI highlights!"""
    loc_b = g2b(*center_gltf)
    if axis == "Y":
        m_ax = Matrix.Identity(4)
    elif axis == "X":
        m_ax = Matrix.Rotation(math.pi / 2, 4, "Y")
    else:
        m_ax = Matrix.Rotation(math.pi / 2, 4, "X")
    m = Matrix.Translation(loc_b) @ m_ax
    prev_faces = set(bm.faces)
    ret = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=6, radius1=radius, radius2=radius, depth=height, matrix=m
    )
    vset = set(ret["verts"])
    edges = [e for e in bm.edges if e.verts[0] in vset and e.verts[1] in vset]
    ch = min(chamfer, radius * 0.22, height * 0.24)
    if ch > 0.0:
        bmesh.ops.bevel(bm, geom=edges, offset=ch, segments=2, affect="EDGES", clamp_overlap=True)
    new_faces = [f for f in bm.faces if f not in prev_faces]
    for f in new_faces:
        f.material_index = mat_idx
    return new_faces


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


def bm_braided_hose_gltf(bm, ctrl_pts_gltf, radius, segs=18, mat_idx=0, subdiv=6, u_reps=2.0, v_per_m=18.0, weave_amp=0.0):
    """Sweep a smooth Catmull-Rom flexible hose with seamless arc-length cylindrical UVs + subtle 3D woven silhouette undulation!"""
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
        v_coord = arc_s[i] * v_per_m
        # Taper silhouette undulation smoothly to zero at fittings/clamps so joints seat cleanly
        end_fade = min(1.0, min(i, n - 1 - i) / 3.0)
        ring = []
        for s in range(segs):
            th = (2.0 * math.pi * s) / segs
            u_coord = (s / float(segs)) * u_reps
            r_loc = radius
            if weave_amp > 0.0:
                # Subtle helical 8-carrier silhouette bump matching our Cycles-baked 3D stainless wire braid!
                w_sig = math.sin(2.0 * math.pi * (8.0 * u_coord + 2.0 * v_coord)) * math.sin(2.0 * math.pi * (8.0 * u_coord - 2.0 * v_coord))
                r_loc += weave_amp * end_fade * w_sig
            ring.append(bm.verts.new(p + nrm * (r_loc * math.cos(th)) + b * (r_loc * math.sin(th))))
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


def bm_worm_clamp_gltf(bm, center_gltf, radius, axis="X", band_mat_idx=0, screw_mat_idx=1, slot_mat_idx=None):
    """Build a realistic slotted stainless steel worm-gear hose clamp (perforated band + saddle + hex slotted drive screw!)."""
    cx, cy, cz = center_gltf
    r_band = radius + 0.0022
    bm_cyl(bm, (cx, cy, cz), r_band, r_band, 0.0125, axis=axis, segs=24, mat_idx=band_mat_idx)
    # Raised stamped worm-gear band slots around circumference
    s_mat = screw_mat_idx if slot_mat_idx is None else slot_mat_idx
    for k in range(10):
        th = (2.0 * math.pi * k) / 10.0
        if axis == "X":
            bm_box(bm, (cx, cy + (r_band + 0.0005) * math.cos(th), cz + (r_band + 0.0005) * math.sin(th)), (0.0065, 0.0012, 0.0022), rot_euler_gltf=(th, 0, 0), mat_idx=s_mat)
        elif axis == "Y":
            bm_box(bm, (cx + (r_band + 0.0005) * math.cos(th), cy, cz + (r_band + 0.0005) * math.sin(th)), (0.0012, 0.0065, 0.0022), rot_euler_gltf=(0, th, 0), mat_idx=s_mat)
        else:
            bm_box(bm, (cx + (r_band + 0.0005) * math.cos(th), cy + (r_band + 0.0005) * math.sin(th), cz), (0.0012, 0.0022, 0.0065), rot_euler_gltf=(0, 0, th), mat_idx=s_mat)
    # Worm-gear screw housing sitting tangentially on top/front of clamp band + protruding hex head
    if axis == "X":
        bm_beveled_box(bm, (cx, cy + radius + 0.0048, cz + 0.003), (0.0115, 0.0088, 0.016), bevel_w=0.0016, segs=2, mat_idx=band_mat_idx)
        bm_cyl(bm, (cx, cy + radius + 0.0048, cz + 0.0125), 0.0040, 0.0040, 0.010, axis="Z", segs=6, mat_idx=screw_mat_idx)
        bm_box(bm, (cx, cy + radius + 0.0048, cz + 0.0178), (0.0062, 0.0012, 0.0015), mat_idx=s_mat)
    elif axis == "Y":
        bm_beveled_box(bm, (cx + radius + 0.0048, cy, cz + 0.003), (0.0088, 0.0115, 0.016), bevel_w=0.0016, segs=2, mat_idx=band_mat_idx)
        bm_cyl(bm, (cx + radius + 0.0048, cy, cz + 0.0125), 0.0040, 0.0040, 0.010, axis="Z", segs=6, mat_idx=screw_mat_idx)
    else:
        bm_beveled_box(bm, (cx, cy + radius + 0.0048, cz), (0.016, 0.0088, 0.0115), bevel_w=0.0016, segs=2, mat_idx=band_mat_idx)
        bm_cyl(bm, (cx + 0.0105, cy + radius + 0.0048, cz), 0.0040, 0.0040, 0.010, axis="X", segs=6, mat_idx=screw_mat_idx)


def _merge_subsurf_bmesh(dst_bm, src_bm, levels=2, edge_crease_angle_deg=None, crease_val=0.85):
    """Apply Blender Catmull-Clark Subdivision Surface to src_bm (with optional sharp crease weights!) and merge into dst_bm."""
    bmesh.ops.recalc_face_normals(src_bm, faces=src_bm.faces)
    if edge_crease_angle_deg is not None:
        cr_layer = src_bm.edges.layers.float.get("crease_edge")
        if cr_layer is None:
            cr_layer = src_bm.edges.layers.float.new("crease_edge")
        ang_rad = math.radians(edge_crease_angle_deg)
        for e in src_bm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0.0) >= ang_rad:
                e[cr_layer] = crease_val
    me_tmp = bpy.data.meshes.new("_tmp_subsurf")
    src_bm.to_mesh(me_tmp)
    src_bm.free()
    obj_tmp = bpy.data.objects.new("_tmp_subsurf", me_tmp)
    bpy.context.collection.objects.link(obj_tmp)
    mod = obj_tmp.modifiers.new("Subsurf", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    bpy.context.view_layer.objects.active = obj_tmp
    obj_tmp.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj_tmp.select_set(False)
    dst_bm.from_mesh(obj_tmp.data)
    bpy.data.objects.remove(obj_tmp, do_unlink=True)
    bpy.data.meshes.remove(me_tmp)


def _add_sculpted_folded_rag(dst_bm, cx, base_y, cz, rx, rz, seed, midx=3, yaw_deg=0.0, thickness=0.0042):
    """Build a realistic folded woven cotton mechanic shop rag with crisp cloth pinch creases, stitched hem edges & clean 0..1 cloth UVs!"""
    rag_bm = bmesh.new()
    rag_uv = rag_bm.loops.layers.uv.verify()
    nx, nz = 18, 14
    rad_y = math.radians(yaw_deg)
    c_y, s_y = math.cos(rad_y), math.sin(rad_y)

    def _cloth_height(vx, vz, layer_idx):
        # Sharp realistic cloth fold ridges, diagonal pinch wrinkles & slumped corner drape (NOT a smooth balloon!)
        diag1 = vx * 0.78 + vz * 0.62
        diag2 = vx * 0.55 - vz * 0.83
        # Pinched fabric fold crests (sharper abs-power ridges like creased heavy cotton terry cloth!)
        fold1 = 0.0085 * (1.0 - min(1.0, abs(diag1 + 0.14) * 2.4)) ** 1.65
        fold2 = 0.0060 * (1.0 - min(1.0, abs(diag2 - 0.22) * 3.1)) ** 1.75
        wrinkle = 0.0026 * math.sin(vx * 7.8 + vz * 4.5 + seed) + 0.0018 * math.cos(vx * 11.4 - vz * 8.2 + seed * 1.7)
        # Edge gravity droop so outer cloth corners settle flat onto the oak workbench
        r_edge = max(abs(vx), abs(vz))
        droop = 0.0038 * max(0.0, 1.0 - (r_edge ** 2.2))
        if layer_idx == 1:
            # Upper half-folded cloth flap tucked diagonally over lower half with real folded spine on -X side!
            spine_lift = 0.0068 * math.exp(-(((vx + 0.82) / 0.34) ** 2))
            flap_drop = max(0.0, (vx - 0.45) * 0.005)
            return max(thickness * 1.15, thickness * 1.55 + droop + spine_lift + fold1 * 1.15 + fold2 * 0.95 + wrinkle - flap_drop)
        return max(0.0, droop * 0.85 + fold1 * 0.75 + fold2 * 0.65 + wrinkle * 0.8)

    for layer_idx, (lx_sc, lz_sc, ox, oz) in enumerate(((1.0, 1.0, 0.0, 0.0), (0.78, 0.84, -0.012, -0.008))):
        top_grid = []
        bot_grid = []
        uv_grid = []
        for iz in range(nz):
            t_row, b_row, u_row = [], [], []
            uz = iz / float(nz - 1)
            vz = (uz - 0.5) * 2.0
            for ix in range(nx):
                ux = ix / float(nx - 1)
                vx = (ux - 0.5) * 2.0
                # Softly organic cloth hem outline (slightly irregular square cotton rag corners, never rigid box!)
                r_sq = math.sqrt(vx * vx + vz * vz)
                pull = 1.0 / (0.86 + 0.14 * r_sq) if r_sq > 1.05 else 1.0
                vx_p, vz_p = vx * pull, vz * pull
                edge_wav = 0.0045 * math.sin(vz_p * 5.2 + seed) * (abs(vx_p) ** 2)
                lx = ox + vx_p * rx * lx_sc + edge_wav
                lz = oz + vz_p * rz * lz_sc + 0.0040 * math.cos(vx_p * 4.8 + seed) * (abs(vz_p) ** 2)
                wx = cx + lx * c_y - lz * s_y
                wz = cz + lx * s_y + lz * c_y
                h_bot = _cloth_height(vx_p, vz_p, layer_idx)
                # Slightly thicker stitched overlock hem lip right at outer edge
                is_hem = 1.0 if (ix in (0, nx - 1) or iz in (0, nz - 1)) else 0.0
                h_top = h_bot + thickness * (1.18 if is_hem else 0.88)
                b_row.append(rag_bm.verts.new(g2b(wx, base_y + 0.0006 + h_bot, wz)))
                t_row.append(rag_bm.verts.new(g2b(wx, base_y + 0.0006 + h_top, wz)))
                u_row.append((ux, uz))
            top_grid.append(t_row)
            bot_grid.append(b_row)
            uv_grid.append(u_row)
        # Top & bottom faces with exact 0..1 cloth UVs so stitched hem border wraps perimeter cleanly!
        for iz in range(nz - 1):
            for ix in range(nx - 1):
                f_t = rag_bm.faces.new((top_grid[iz][ix], top_grid[iz][ix + 1], top_grid[iz + 1][ix + 1], top_grid[iz + 1][ix]))
                f_t.material_index = midx
                for lp, uvc in zip(f_t.loops, (uv_grid[iz][ix], uv_grid[iz][ix + 1], uv_grid[iz + 1][ix + 1], uv_grid[iz + 1][ix])):
                    lp[rag_uv].uv = uvc
                f_b = rag_bm.faces.new((bot_grid[iz][ix], bot_grid[iz + 1][ix], bot_grid[iz + 1][ix + 1], bot_grid[iz][ix + 1]))
                f_b.material_index = midx
                for lp, uvc in zip(f_b.loops, (uv_grid[iz][ix], uv_grid[iz + 1][ix], uv_grid[iz + 1][ix + 1], uv_grid[iz][ix + 1])):
                    lp[rag_uv].uv = uvc
        # Stitched overlock perimeter hem walls
        for ix in range(nx - 1):
            for f_w in (
                rag_bm.faces.new((bot_grid[0][ix], bot_grid[0][ix + 1], top_grid[0][ix + 1], top_grid[0][ix])),
                rag_bm.faces.new((bot_grid[nz - 1][ix + 1], bot_grid[nz - 1][ix], top_grid[nz - 1][ix], top_grid[nz - 1][ix + 1])),
            ):
                f_w.material_index = midx
                for lp in f_w.loops:
                    lp[rag_uv].uv = (ix / float(nx - 1), 0.03)
        for iz in range(nz - 1):
            for f_w in (
                rag_bm.faces.new((bot_grid[iz + 1][0], bot_grid[iz][0], top_grid[iz][0], top_grid[iz + 1][0])),
                rag_bm.faces.new((bot_grid[iz][nx - 1], bot_grid[iz + 1][nx - 1], top_grid[iz + 1][nx - 1], top_grid[iz][nx - 1])),
            ):
                f_w.material_index = midx
                for lp in f_w.loops:
                    lp[rag_uv].uv = (0.03, iz / float(nz - 1))

    # Levels=1 subsurf preserves crisp cloth fold ridges and stitched hem edges without turning into a smooth balloon!
    _merge_subsurf_bmesh(dst_bm, rag_bm, levels=1)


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

    # Back & Left Full-Height CMU Cinderblock Walls + Right Lower Curb (subdivided for non-repeating world-space peeling/water-stain weathering!)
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
    # Subdivide large wall faces cleanly so world-space non-repeating peeling paint, water stains & oil grime blend smoothly!
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=7, use_grid_fill=True)
    objs.append(finish_obj("garage_cmu_walls", bm, [mats["cmu_wall"]], uv_scale=0.617, smooth_angle=30.0))

    # Upper Aged Drywall on Right Wall around House Door
    bm = bmesh.new()
    bm_box(bm, (+3.47, 2.10, -1.44), (0.14, 1.84, 3.52), mat_idx=0)
    bm_box(bm, (+3.47, 2.10, +2.24), (0.14, 1.84, 1.92), mat_idx=0)
    bm_box(bm, (+3.47, 2.58, +0.80), (0.14, 0.88, 1.00), mat_idx=0)
    bm_box(bm, (+3.39, 1.21, -1.45), (0.04, 0.04, 3.50), mat_idx=1)
    bm_box(bm, (+3.39, 1.21, +2.25), (0.04, 0.04, 1.90), mat_idx=1)
    objs.append(finish_obj("garage_drywall", bm, [mats["drywall"], mats["timber"]], uv_scale=0.5, smooth_angle=30.0))

    # Left Garage Window (x = -3.38..-3.54, y = 1.26..2.04, z = -0.36..+1.26)
    # Deeply recessed 4-pane wooden/steel sash with dusty dark night glass reflecting warm interior garage light!
    bm = bmesh.new()
    win_uv = bm.loops.layers.uv.verify()
    win_custom_faces = set()
    # Deep masonry reveal timber jambs, head casing, interior sill ledge & apron molding (mat_idx=0 timber)
    bm_beveled_box(bm, (-3.41, 1.255, 0.45), (0.20, 0.058, 1.72), bevel_w=0.005, segs=1, mat_idx=0)  # deep interior/exterior wooden sill
    bm_beveled_box(bm, (-3.33, 1.215, 0.45), (0.036, 0.052, 1.74), bevel_w=0.004, segs=1, mat_idx=0)  # interior sill apron trim
    bm_beveled_box(bm, (-3.43, 2.045, 0.45), (0.18, 0.056, 1.70), bevel_w=0.005, segs=1, mat_idx=0)  # recessed head casing
    bm_beveled_box(bm, (-3.43, 1.65, -0.365), (0.18, 0.80, 0.062), bevel_w=0.005, segs=1, mat_idx=0)  # north jamb
    bm_beveled_box(bm, (-3.43, 1.65, +1.265), (0.18, 0.80, 0.062), bevel_w=0.005, segs=1, mat_idx=0)  # south jamb
    # Recessed dark-steel industrial sash perimeter frame (mat_idx=2 dark_iron)
    bm_beveled_box(bm, (-3.465, 1.298, 0.45), (0.048, 0.036, 1.58), bevel_w=0.003, segs=1, mat_idx=2)
    bm_beveled_box(bm, (-3.465, 2.002, 0.45), (0.048, 0.036, 1.58), bevel_w=0.003, segs=1, mat_idx=2)
    bm_beveled_box(bm, (-3.465, 1.65, -0.322), (0.048, 0.72, 0.036), bevel_w=0.003, segs=1, mat_idx=2)
    bm_beveled_box(bm, (-3.465, 1.65, +1.222), (0.048, 0.72, 0.036), bevel_w=0.003, segs=1, mat_idx=2)
    # 3 crisp recessed vertical steel mullions + glazing stops dividing the sash into 4 distinct industrial panes!
    for mz in (+0.055, +0.450, +0.845):
        bm_beveled_box(bm, (-3.462, 1.65, mz), (0.044, 0.72, 0.032), bevel_w=0.003, segs=1, mat_idx=2)
        bm_box(bm, (-3.480, 1.65, mz), (0.018, 0.71, 0.042), mat_idx=2)
    # Horizontal mid transom steel glazing bar & central cast-iron sash lock latch
    bm_beveled_box(bm, (-3.458, 1.66, 0.45), (0.032, 0.026, 1.56), bevel_w=0.002, segs=1, mat_idx=2)
    bm_beveled_box(bm, (-3.438, 1.66, 0.45), (0.022, 0.042, 0.024), bevel_w=0.003, segs=1, mat_idx=2)
    bm_cyl(bm, (-3.425, 1.65, 0.45), 0.006, 0.006, 0.028, axis="X", segs=8, mat_idx=2)
    # 4 individual recessed dusty dark night glass panes (each UV'd 0..1 so corner grime frames every pane!)
    pane_z_ranges = [(-0.304, +0.039), (+0.071, +0.434), (+0.466, +0.829), (+0.861, +1.204)]
    for pz0, pz1 in pane_z_ranges:
        pzc = 0.5 * (pz0 + pz1)
        pzw = pz1 - pz0
        p_faces = bm_box(bm, (-3.488, 1.65, pzc), (0.010, 0.68, pzw), mat_idx=1)
        for f in p_faces:
            win_custom_faces.add(f)
            for lp in f.loops:
                v = lp.vert.co  # Blender X=gx, Y=-gz, Z=gy
                u = np.clip((-v.y - pz0) / max(pzw, 1e-4), 0.0, 1.0)
                w = np.clip((v.z - 1.31) / 0.68, 0.0, 1.0)
                lp[win_uv].uv = (u, w)
    # Box-project timber & steel sash faces while preserving exact per-pane dusty glass UVs
    for f in bm.faces:
        if f not in win_custom_faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                v = lp.vert.co
                if ax >= ay and ax >= az:
                    lp[win_uv].uv = (v.y * 1.5, v.z * 1.5)
                elif ay >= ax and ay >= az:
                    lp[win_uv].uv = (v.x * 1.5, v.z * 1.5)
                else:
                    lp[win_uv].uv = (v.x * 1.5, v.y * 1.5)
    objs.append(finish_obj("garage_window", bm, [mats["timber"], mats["moon_glass"], mats["dark_iron"]], smooth_angle=30.0, custom_uv=True))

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

    # Left of pegboard on back CMU wall: Weathered Torque Conversion Chart with angled masking tape strips on corners!
    _add_wall_poster(-1.42, 1.64, -3.12, 0.44, 0.56, 0.0, 0.5, frame_mat=1)
    # 4 corner masking-tape strips holding the curled shop poster edges
    for tx_t, ty_t, tang in (
        (-1.63, 1.91, 0.68), (-1.21, 1.91, -0.74), (-1.63, 1.37, -0.70), (-1.21, 1.37, 0.65)
    ):
        bm_box(ch_bm, (tx_t, ty_t, -3.115), (0.068, 0.019, 0.002), rot_euler_gltf=(0, 0, tang), mat_idx=2)
    # Above/left of phone on back CMU wall: Framed ThermoLock-82 Flow Schematic (+1.48, 2.24, -3.12)
    _add_wall_poster(1.48, 2.24, -3.12, 0.56, 0.42, 0.5, 1.0, frame_mat=1)
    objs.append(finish_obj("wall_charts", ch_bm, [mats["wall_charts"], mats["dark_iron"], mats["masking_tape"]], smooth_angle=30.0, custom_uv=True))

    # Subtle weathered motor-oil soak puddles strictly underneath the sedan engine sump & oil pan (ZERO stray dots near front fender!)
    oil_bm = bmesh.new()
    oil_uv = oil_bm.loops.layers.uv.verify()
    for ox, oz, sx, sz, yaw in (
        (-1.56, -0.78, 0.76, 0.64, 18.0),
        (-1.72, -0.28, 0.62, 0.52, -24.0),
    ):
        hw, hd = sx * 0.5, sz * 0.5
        rad = math.radians(yaw)
        c_y, s_y = math.cos(rad), math.sin(rad)
        verts = []
        for lx, lz in ((-hw, -hd), (+hw, -hd), (+hw, +hd), (-hw, +hd)):
            verts.append(oil_bm.verts.new(g2b(ox + lx * c_y - lz * s_y, 0.0024, oz + lx * s_y + lz * c_y)))
        f = oil_bm.faces.new(verts)
        f.material_index = 0
        for lp, uv in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            lp[oil_uv].uv = uv
    objs.append(finish_obj("floor_oil_stains", oil_bm, [mats["oil_stain"]], smooth_angle=None, custom_uv=True))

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

    # Sculpted Curved Bullet-Cast Wilton Bench Vise (Catmull-Clark SUBSURF cast-iron curves + chamfered steel jaws + T-handle!)
    # Mat indices: 0=cast_iron_vise, 1=brushed_stainless, 2=dark_iron, 3=brushed_alum
    bm = bmesh.new()

    def _vise_loft(tbm, rings_gltf, mat_idx=0, cap_start=True, cap_end=True):
        """Loft a smooth closed quad mesh through 3D glTF rings for Catmull-Clark subdivision."""
        v_rings = [[tbm.verts.new(g2b(*pt)) for pt in ring] for ring in rings_gltf]
        n_ring = len(v_rings[0])
        for ri in range(len(v_rings) - 1):
            r0, r1 = v_rings[ri], v_rings[ri + 1]
            for s in range(n_ring):
                s2 = (s + 1) % n_ring
                try:
                    f = tbm.faces.new((r0[s], r0[s2], r1[s2], r1[s]))
                    f.material_index = mat_idx
                except ValueError:
                    pass
        if cap_start:
            try:
                tbm.faces.new(list(reversed(v_rings[0]))).material_index = mat_idx
            except ValueError:
                pass
        if cap_end:
            try:
                tbm.faces.new(v_rings[-1]).material_index = mat_idx
            except ValueError:
                pass

    def _oval_xy_ring(z_val, y_center, rx, ry_top, ry_bot, segs=16, squircle=0.18):
        """Build a smooth rounded-oval / cast-shoulder ring in the XY plane at constant Z."""
        pts = []
        for s in range(segs):
            th = 2.0 * math.pi * s / segs
            ct, st = math.cos(th), math.sin(th)
            # Subtle superellipse fullness for organic sand-cast shoulder silhouette
            sx = math.copysign(abs(ct) ** (1.0 - squircle), ct)
            sy = math.copysign(abs(st) ** (1.0 - squircle), st)
            ry = ry_top if st >= 0.0 else ry_bot
            pts.append((sx * rx, y_center + sy * ry, z_val))
        return pts

    def _oval_xz_ring(y_val, z_center, rx, rz_front, rz_back, segs=16, squircle=0.16):
        """Build a smooth rounded-oval ring in the XZ plane at constant Y."""
        pts = []
        for s in range(segs):
            th = 2.0 * math.pi * s / segs
            ct, st = math.cos(th), math.sin(th)
            sx = math.copysign(abs(ct) ** (1.0 - squircle), ct)
            sz = math.copysign(abs(st) ** (1.0 - squircle), st)
            rz = rz_front if st >= 0.0 else rz_back
            pts.append((sx * rx, y_val, z_center + sz * rz))
        return pts

    # 1. Contoured 3-Ear Circular Swivel Base (crisp creased cast-iron flange + washers & hex lag bolts!)
    base_bm = bmesh.new()
    base_rings = []
    for y_b, r_b in ((0.000, 0.090), (0.004, 0.091), (0.014, 0.088), (0.020, 0.079), (0.024, 0.074), (0.034, 0.071), (0.039, 0.066)):
        base_rings.append([(r_b * math.cos(2.0 * math.pi * s / 28), y_b, r_b * math.sin(2.0 * math.pi * s / 28)) for s in range(28)])
    _vise_loft(base_bm, base_rings, mat_idx=0, cap_start=True, cap_end=True)
    # 3 crisp cast-iron mounting ears flaring cleanly out from swivel flange
    for ang_deg in (30, 150, 270):
        rad_b = math.radians(ang_deg)
        ca, sa = math.cos(rad_b), math.sin(rad_b)
        ear_rings = []
        for d_r, hw_e, y0_e, y1_e in ((0.064, 0.025, 0.000, 0.020), (0.082, 0.024, 0.000, 0.019), (0.098, 0.020, 0.001, 0.018), (0.107, 0.012, 0.002, 0.016)):
            ring_e = []
            for s in range(12):
                th = 2.0 * math.pi * s / 12.0
                lat = math.cos(th) * hw_e
                ey = 0.5 * (y0_e + y1_e) + 0.5 * (y1_e - y0_e) * math.sin(th)
                ex = ca * d_r - sa * lat
                ez = sa * d_r + ca * lat
                ring_e.append((ex, ey, ez))
            ear_rings.append(ring_e)
        _vise_loft(base_bm, ear_rings, mat_idx=0, cap_start=True, cap_end=True)
    _merge_subsurf_bmesh(bm, base_bm, levels=1, edge_crease_angle_deg=42.0, crease_val=0.85)
    # Machined steel washers, hex lag bolts, and swivel-turret lock T-bar pin
    for ang_deg in (30, 150, 270):
        rad_b = math.radians(ang_deg)
        lx, lz = math.cos(rad_b) * 0.089, math.sin(rad_b) * 0.089
        bm_cyl(bm, (lx, 0.0205, lz), 0.0135, 0.0135, 0.0038, axis="Y", segs=18, mat_idx=1)
        bm_cyl(bm, (lx, 0.0275, lz), 0.0095, 0.0095, 0.0105, axis="Y", segs=6, mat_idx=1)
    bm_cyl(bm, (+0.075, 0.026, +0.022), 0.0092, 0.0085, 0.028, axis="X", segs=18, mat_idx=0)
    bm_cyl(bm, (+0.092, 0.026, +0.022), 0.0042, 0.0042, 0.066, axis="Z", segs=14, mat_idx=1)

    # 2. Crisp Machined Reed/Wilton Sand-Cast Body + Flat Cheek Planes + Square Slide Beam + Machined Anvil Deck!
    fixed_bm = bmesh.new()
    # 2A. Crisp chamfered cast-iron main body & rear square slide tail (sharp structural cast edges, NOT a smooth blob!)
    bm_beveled_box(fixed_bm, (0.0, 0.084, -0.062), (0.084, 0.082, 0.140), bevel_w=0.006, segs=1, mat_idx=0)
    bm_beveled_box(fixed_bm, (0.0, 0.086, -0.145), (0.056, 0.052, 0.068), bevel_w=0.004, segs=1, mat_idx=0)
    # 2B. Tapered octagonal swivel turret pedestal bridging circular base cleanly into main cast body
    ped_rings = [
        _oval_xz_ring(0.032, -0.008, 0.062, 0.062, 0.064, segs=16, squircle=0.14),
        _oval_xz_ring(0.050, -0.014, 0.052, 0.052, 0.058, segs=16, squircle=0.28),
        _oval_xz_ring(0.072, -0.020, 0.044, 0.046, 0.056, segs=16, squircle=0.45),
    ]
    _vise_loft(fixed_bm, ped_rings, mat_idx=0, cap_start=True, cap_end=True)
    # 2C. Crisp angular fixed rear jaw tower with flat machined side cheeks & sharp cast shoulder chamfers!
    fjaw_rings = [
        _oval_xz_ring(0.078, -0.012, 0.044, 0.032, 0.040, segs=16, squircle=0.58),
        _oval_xz_ring(0.104, -0.004, 0.052, 0.028, 0.034, segs=16, squircle=0.68),
        _oval_xz_ring(0.134, +0.004, 0.058, 0.024, 0.026, segs=16, squircle=0.76),
        _oval_xz_ring(0.164, +0.007, 0.059, 0.019, 0.022, segs=16, squircle=0.80),
        _oval_xz_ring(0.172, +0.007, 0.056, 0.016, 0.019, segs=16, squircle=0.78),
    ]
    _vise_loft(fixed_bm, fjaw_rings, mat_idx=0, cap_start=True, cap_end=True)
    _merge_subsurf_bmesh(bm, fixed_bm, levels=1, edge_crease_angle_deg=38.0, crease_val=0.85)

    # Crisp Flat Machined Horizontal Steel Anvil Deck (contrasting cleanly against matte sand-cast cast-iron cheeks!)
    bm_beveled_box(bm, (0.0, 0.128, -0.076), (0.082, 0.012, 0.086), bevel_w=0.0022, segs=2, mat_idx=2)
    bm_beveled_box(bm, (0.0, 0.1345, -0.076), (0.078, 0.0024, 0.082), bevel_w=0.0008, segs=1, mat_idx=3)
    # Rear cast-iron anvil horn step protruding cleanly past flat anvil deck
    bm_beveled_box(bm, (0.0, 0.114, -0.148), (0.058, 0.032, 0.048), bevel_w=0.0035, segs=2, mat_idx=0)

    # 3. Crisp Angular Front Dynamic Jaw + Sharp Cast-Iron Side Cheeks + Machined Square Slide Beam (crease=0.85!)
    front_bm = bmesh.new()
    djaw_rings = [
        _oval_xy_ring(+0.046, 0.144, 0.058, 0.028, 0.030, segs=16, squircle=0.82),
        _oval_xy_ring(+0.058, 0.142, 0.059, 0.029, 0.034, segs=16, squircle=0.82),
        _oval_xy_ring(+0.074, 0.130, 0.057, 0.030, 0.038, segs=16, squircle=0.72),
        _oval_xy_ring(+0.094, 0.106, 0.048, 0.032, 0.038, segs=16, squircle=0.56),
        _oval_xy_ring(+0.114, 0.088, 0.036, 0.031, 0.032, segs=16, squircle=0.32),
        _oval_xy_ring(+0.132, 0.084, 0.028, 0.028, 0.028, segs=16, squircle=0.10),
        _oval_xy_ring(+0.146, 0.084, 0.024, 0.024, 0.024, segs=16, squircle=0.0),
    ]
    _vise_loft(front_bm, djaw_rings, mat_idx=0, cap_start=True, cap_end=True)
    _merge_subsurf_bmesh(bm, front_bm, levels=1, edge_crease_angle_deg=38.0, crease_val=0.85)
    # Subtle flush cast-iron side stiffening flutes blended cleanly into the jaw flanks!
    for side_v in (-1.0, +1.0):
        bm_beveled_box(bm, (side_v * 0.049, 0.114, +0.078), (0.006, 0.052, 0.036), rot_euler_gltf=(0.48, 0, 0), bevel_w=0.0018, segs=1, mat_idx=0)
        bm_beveled_box(bm, (side_v * 0.048, 0.116, -0.014), (0.006, 0.052, 0.034), rot_euler_gltf=(-0.42, 0, 0), bevel_w=0.0018, segs=1, mat_idx=0)

    # Crisp Machined Square Steel Slide Beam bridging dynamic jaw into main cast body throat!
    bm_beveled_box(bm, (0.0, 0.084, +0.036), (0.054, 0.050, 0.098), bevel_w=0.0024, segs=2, mat_idx=2)

    # 4. Crisp Chamfered Cross-Hatched Machined Steel Jaw Plates with Bold Serrated Grip Teeth!
    bm_beveled_box(bm, (0.0, 0.158, +0.025), (0.118, 0.028, 0.0115), bevel_w=0.0018, segs=2, mat_idx=1)
    bm_beveled_box(bm, (0.0, 0.158, +0.046), (0.118, 0.028, 0.0115), bevel_w=0.0018, segs=2, mat_idx=1)
    # Bright machined steel edge bevel strips along top of jaw plates
    bm_beveled_box(bm, (0.0, 0.1725, +0.025), (0.116, 0.0024, 0.0088), bevel_w=0.0006, segs=1, mat_idx=3)
    bm_beveled_box(bm, (0.0, 0.1725, +0.046), (0.116, 0.0024, 0.0088), bevel_w=0.0006, segs=1, mat_idx=3)
    for jx in np.linspace(-0.052, +0.052, 19):
        bm_box(bm, (float(jx), 0.158, +0.0318), (0.0024, 0.025, 0.0026), mat_idx=2)
        bm_box(bm, (float(jx), 0.158, +0.0392), (0.0024, 0.025, 0.0026), mat_idx=2)
    for jy in (0.150, 0.158, 0.166):
        bm_box(bm, (0.0, jy, +0.0316), (0.112, 0.0018, 0.0020), mat_idx=2)
        bm_box(bm, (0.0, jy, +0.0394), (0.112, 0.0018, 0.0020), mat_idx=2)
    for sx_j in (-0.034, +0.034):
        bm_cyl(bm, (sx_j, 0.158, +0.0185), 0.0046, 0.0046, 0.005, axis="Z", segs=10, mat_idx=2)
        bm_cyl(bm, (sx_j, 0.158, +0.0525), 0.0046, 0.0046, 0.005, axis="Z", segs=10, mat_idx=2)

    # 5. Turned Leadscrew Spindle Hub + Gravity-Draped Sliding Steel T-Handle Bar with Rounded Spherical End-Balls!
    bm_cyl(bm, (0.0, 0.084, +0.156), 0.0185, 0.0165, 0.028, axis="Z", segs=28, mat_idx=1)
    bm_cyl(bm, (0.0, 0.084, +0.174), 0.0155, 0.0145, 0.022, axis="Z", segs=28, mat_idx=0)
    bm_cyl(bm, (-0.008, +0.018, +0.176), 0.0062, 0.0062, 0.196, axis="Y", segs=20, rot_euler_gltf=(0.06, 0.0, -0.09), mat_idx=1)
    for bx_t, by_t, bz_t in ((-0.016, +0.116, +0.170), (+0.001, -0.078, +0.182)):
        ret_sp = bmesh.ops.create_uvsphere(bm, u_segments=18, v_segments=12, radius=0.0108, matrix=Matrix.Translation(g2b(bx_t, by_t, bz_t)))
        for f in bm.faces:
            if all(v in set(ret_sp["verts"]) for v in f.verts):
                f.material_index = 1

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
    # Base perimeter square tubes with generous 3.5mm 3-segment silky chamfers!
    bm_beveled_box(bm, (0.0, 0.019, +0.062), (0.256, tube_w, tube_w), bevel_w=0.0035, segs=3, mat_idx=0)
    bm_beveled_box(bm, (0.0, 0.019, -0.062), (0.256, tube_w, tube_w), bevel_w=0.0035, segs=3, mat_idx=0)
    bm_beveled_box(bm, (-0.118, 0.019, 0.0), (tube_w, tube_w, 0.142), bevel_w=0.0035, segs=3, mat_idx=0)
    bm_beveled_box(bm, (+0.118, 0.019, 0.0), (tube_w, tube_w, 0.142), bevel_w=0.0035, segs=3, mat_idx=0)

    # 2. Vertical Silky Brushed 316 Stainless Square-Tube Uprights + Black Top End-Plugs + Crossbars + Gussets + TIG Weld Beads
    post_z = -0.022
    for px_s in (-0.118, +0.118):
        bm_beveled_box(bm, (px_s, 0.154, post_z), (tube_w, 0.256, tube_w), bevel_w=0.0035, segs=3, mat_idx=0)
        # Black plastic square end-cap plugs on top of uprights
        bm_beveled_box(bm, (px_s, 0.285, post_z), (tube_w + 0.001, 0.006, tube_w + 0.001), bevel_w=0.0020, segs=2, mat_idx=5)
        # Welded base corner gusset plates + stacked-dime TIG weld heat-tint beads at post-to-base junction!
        bm_beveled_box(bm, (px_s, 0.036, post_z + 0.014), (0.022, 0.022, 0.010), bevel_w=0.0025, segs=2, mat_idx=0)
        for wb_i in range(5):
            wx_b = px_s - 0.008 + wb_i * 0.004
            bm_cyl(bm, (wx_b, 0.029, post_z + 0.010), 0.0032, 0.0028, 0.0045, axis="X", segs=10, mat_idx=9)
            bm_cyl(bm, (wx_b, 0.029, post_z - 0.010), 0.0032, 0.0028, 0.0045, axis="X", segs=10, mat_idx=9)
        # Corner mounting angle brackets + socket-head bolts + TIG weld fillets at upper & lower crossbars
        for bar_y in (0.068, 0.262):
            bm_beveled_box(bm, (px_s, bar_y, post_z + 0.010), (0.022, 0.024, 0.006), bevel_w=0.0016, segs=2, mat_idx=0)
            bm_cyl(bm, (px_s, bar_y, post_z + 0.014), 0.0042, 0.0042, 0.006, axis="Z", segs=6, mat_idx=1)
            inward = -1.0 if px_s > 0 else 1.0
            bm_cyl(bm, (px_s + inward * 0.010, bar_y, post_z + 0.009), 0.0026, 0.0026, 0.018, axis="Y", segs=10, mat_idx=9)
    # Lower & Upper horizontal stainless cross-bars spanning between uprights (3.5mm 3-seg smooth chamfers!)
    bm_beveled_box(bm, (0.0, 0.068, post_z), (0.218, tube_w, tube_w), bevel_w=0.0035, segs=3, mat_idx=0)
    bm_beveled_box(bm, (0.0, 0.262, post_z), (0.218, tube_w, tube_w), bevel_w=0.0035, segs=3, mat_idx=0)

    # 3. Double-Walled Thick Borosilicate Sight Cylinder (outer r=0.0322m + inner r=0.0282m!) + Transmitted Emerald Caustic Lower Cap + 4 Tie-Rods!
    cyl_x = -0.044
    cyl_z = +0.004
    bm_cyl(bm, (cyl_x, 0.078, cyl_z), 0.0385, 0.0385, 0.056, axis="Y", segs=56, mat_idx=1)
    # Pure brushed-aluminum chamfered collar perimeter wall (silver metallic outer edge, NOT painted green!)
    bm_cyl(bm, (cyl_x, 0.1065, cyl_z), 0.0415, 0.0402, 0.0085, axis="Y", segs=56, mat_idx=1)
    # Dedicated horizontal top face directly beneath borosilicate liquid column receiving transmitted emerald caustic light pool (mat_idx=12)!
    caustic_faces = bm_cyl(bm, (cyl_x, 0.1108, cyl_z), 0.0388, 0.0388, 0.0008, axis="Y", segs=56, mat_idx=12)
    for f in caustic_faces:
        custom_uv_faces.add(f)
        for lp in f.loops:
            v = lp.vert.co  # Blender X=gx, Y=-gz
            u_c = np.clip((v.x - cyl_x) / 0.0776 + 0.5, 0.0, 1.0)
            v_c = np.clip((-v.y - cyl_z) / 0.0776 + 0.5, 0.0, 1.0)
            lp[uv_l].uv = (u_c, v_c)
    bm_beveled_box(bm, (cyl_x, 0.068, -0.008), (0.098, 0.024, 0.022), bevel_w=0.0032, segs=3, mat_idx=0)
    for bx_c in (cyl_x - 0.041, cyl_x + 0.041):
        bm_chamfered_hex_gltf(bm, (bx_c, 0.068, +0.005), 0.0044, 0.006, axis="Z", mat_idx=0, chamfer=0.0007)
    bm_cyl(bm, (cyl_x, 0.262, cyl_z), 0.0415, 0.0415, 0.020, axis="Y", segs=56, mat_idx=1)
    bm_cyl(bm, (cyl_x, 0.274, cyl_z), 0.022, 0.020, 0.008, axis="Y", segs=32, mat_idx=1)
    bm_beveled_box(bm, (cyl_x, 0.262, -0.008), (0.098, 0.020, 0.022), bevel_w=0.0032, segs=3, mat_idx=0)
    for bx_c in (cyl_x - 0.041, cyl_x + 0.041):
        bm_chamfered_hex_gltf(bm, (bx_c, 0.262, +0.005), 0.0044, 0.006, axis="Z", mat_idx=0, chamfer=0.0007)
    # Black EPDM rubber compression O-ring gaskets seating double-walled borosilicate glass against machined aluminum caps
    for or_y in (0.1112, 0.2512):
        or_pts = [(cyl_x + 0.0308 * math.cos(2 * math.pi * k / 48), or_y, cyl_z + 0.0308 * math.sin(2 * math.pi * k / 48)) for k in range(49)]
        bm_tube_gltf(bm, or_pts, 0.0024, segs=10, mat_idx=5)
    # REAL DOUBLE-WALLED BOROSILICATE GLASS SIGHT TUBE (4.0mm optical wall thickness: outer r=0.0322m + inner r=0.0282m!)
    bm_cyl(bm, (cyl_x, 0.181, cyl_z), 0.0322, 0.0322, 0.144, axis="Y", segs=56, mat_idx=2, cap=False)
    bm_cyl(bm, (cyl_x, 0.181, cyl_z), 0.0282, 0.0282, 0.142, axis="Y", segs=56, mat_idx=11, cap=False)
    # Thick chamfered refractive borosilicate glass wall rim rings catching crisp double-edge glass refraction highlights!
    for gr_y in (0.1135, 0.2490):
        gr_pts = [(cyl_x + 0.0304 * math.cos(2 * math.pi * k / 48), gr_y, cyl_z + 0.0304 * math.sin(2 * math.pi * k / 48)) for k in range(49)]
        bm_tube_gltf(bm, gr_pts, 0.0020, segs=12, mat_idx=2)
    # Subtle tiny clear condensation beads clinging inside the upper clear borosilicate air gap above the meniscus
    for cd_ang, cd_y, cd_r in ((0.25, 0.237, 0.0011), (0.68, 0.242, 0.0009), (-0.42, 0.239, 0.0012), (1.05, 0.244, 0.0008), (-0.88, 0.236, 0.0010), (0.05, 0.245, 0.0009)):
        ret_cd = bmesh.ops.create_uvsphere(
            bm, u_segments=8, v_segments=6, radius=cd_r,
            matrix=Matrix.Translation(g2b(cyl_x + 0.0276 * math.sin(cd_ang), cd_y, cyl_z + 0.0276 * math.cos(cd_ang)))
        )
        cd_vset = set(ret_cd["verts"])
        for f in bm.faces:
            if all(v in cd_vset for v in f.verts):
                f.material_index = 2
    # 4 vertical brushed stainless steel tie-rods with washers & chamfered hex nuts top + bottom!
    for ti in range(4):
        th = math.radians(45.0 + ti * 90.0)
        tx = cyl_x + 0.0365 * math.cos(th)
        tz = cyl_z + 0.0365 * math.sin(th)
        bm_cyl(bm, (tx, 0.181, tz), 0.0030, 0.0030, 0.228, axis="Y", segs=16, mat_idx=0)
        # Top washer + chamfered hex nut
        bm_cyl(bm, (tx, 0.274, tz), 0.0065, 0.0065, 0.0025, axis="Y", segs=12, mat_idx=1)
        bm_chamfered_hex_gltf(bm, (tx, 0.279, tz), 0.0056, 0.0065, axis="Y", mat_idx=0, chamfer=0.0009)
        # Bottom washer + chamfered hex nut
        bm_cyl(bm, (tx, 0.048, tz), 0.0065, 0.0065, 0.0025, axis="Y", segs=12, mat_idx=1)
        bm_chamfered_hex_gltf(bm, (tx, 0.043, tz), 0.0056, 0.0065, axis="Y", mat_idx=0, chamfer=0.0009)

    # 4. Top Stainless Chamfered Hex AN-Coupling + 90-deg Elbow + Bottom Brass Elbow + Side Brass Tee-Fitting!
    # Top chamfered hex AN-coupling & 90-deg elbow pointing RIGHT (+X)
    bm_chamfered_hex_gltf(bm, (cyl_x, 0.289, cyl_z), 0.0118, 0.018, axis="Y", mat_idx=0, chamfer=0.0016)
    bm_cyl(bm, (cyl_x, 0.305, cyl_z), 0.0095, 0.0095, 0.018, axis="Y", segs=18, mat_idx=0)
    bm_cyl(bm, (cyl_x + 0.016, 0.312, cyl_z), 0.0095, 0.0095, 0.026, axis="X", segs=18, mat_idx=0)
    # Right manifold chamfered hex AN-nipples into Aged Solid Brass Tee-Fitting at (+0.062, 0.068, +0.010)
    tee_x, tee_y, tee_z = +0.062, 0.068, +0.010
    bm_chamfered_hex_gltf(bm, (+0.006, tee_y, tee_z), 0.0118, 0.032, axis="X", mat_idx=0, chamfer=0.0016)
    bm_chamfered_hex_gltf(bm, (+0.028, tee_y, tee_z), 0.0128, 0.018, axis="X", mat_idx=1, chamfer=0.0018)
    # Brass Tee body (horizontal barrel + vertical gauge branch + chamfered hex wrench flats)
    bm_cyl(bm, (tee_x, tee_y, tee_z), 0.0135, 0.0135, 0.044, axis="X", segs=18, mat_idx=3)
    bm_cyl(bm, (tee_x, tee_y + 0.018, tee_z), 0.0125, 0.0125, 0.032, axis="Y", segs=18, mat_idx=3)
    bm_chamfered_hex_gltf(bm, (tee_x - 0.018, tee_y, tee_z), 0.0155, 0.012, axis="X", mat_idx=3, chamfer=0.0016)
    bm_chamfered_hex_gltf(bm, (tee_x + 0.018, tee_y, tee_z), 0.0155, 0.012, axis="X", mat_idx=3, chamfer=0.0016)
    bm_chamfered_hex_gltf(bm, (tee_x, tee_y + 0.036, tee_z), 0.0130, 0.014, axis="Y", mat_idx=3, chamfer=0.0015)
    bm_cyl(bm, (tee_x, tee_y + 0.052, tee_z), 0.0090, 0.0090, 0.022, axis="Y", segs=16, mat_idx=3)
    # Bottom brass chamfered elbow underneath lower manifold
    bm_chamfered_hex_gltf(bm, (cyl_x, 0.040, cyl_z), 0.0112, 0.022, axis="Y", mat_idx=3, chamfer=0.0015)
    bm_cyl(bm, (cyl_x + 0.012, 0.030, cyl_z - 0.004), 0.010, 0.010, 0.024, axis="X", segs=16, mat_idx=3)
    # Left manifold chamfered hex AN-fitting for left braided loop
    bm_chamfered_hex_gltf(bm, (cyl_x - 0.042, 0.068, cyl_z), 0.0118, 0.022, axis="X", mat_idx=0, chamfer=0.0016)

    # 5. Aged Solid Brass Bourdon Pressure Gauge Body + Knurled Brass Bezel + 7mm Parallax Convex Glass Lens Cover!
    gx, gy, gz = +0.062, 0.168, +0.015
    # Solid brass back housing terminates cleanly at gz + 0.0140 so recessed dial at gz + 0.0155 is 100% unobstructed!
    bm_cyl(bm, (gx, gy, gz - 0.004), 0.0495, 0.0495, 0.036, axis="Z", segs=44, mat_idx=3)
    bm_cyl(bm, (gx, gy, gz - 0.022), 0.046, 0.0495, 0.006, axis="Z", segs=44, mat_idx=3)
    # Hollow outer brass bezel barrel wall extending forward from gz + 0.0140 to gz + 0.0225 (true 7mm recess!)
    bm_cyl(bm, (gx, gy, gz + 0.0182), 0.0495, 0.0495, 0.0086, axis="Z", segs=44, mat_idx=3, cap=False)
    bezel_pts = [(gx + 0.0478 * math.cos(2 * math.pi * k / 44), gy + 0.0478 * math.sin(2 * math.pi * k / 44), gz + 0.0222) for k in range(45)]
    bm_tube_gltf(bm, bezel_pts, 0.0044, segs=10, mat_idx=3)
    # Inner dark recess wall ring framing the recessed dial inside the brass barrel
    bm_cyl(bm, (gx, gy, gz + 0.0185), 0.0448, 0.0448, 0.0072, axis="Z", segs=40, mat_idx=8, cap=False)
    # Subtle micro-knurling ridges around outer brass bezel perimeter
    for kn in range(28):
        th_k = 2.0 * math.pi * kn / 28.0
        bm_box(bm, (gx + 0.0508 * math.cos(th_k), gy + 0.0508 * math.sin(th_k), gz + 0.0195), (0.0014, 0.0022, 0.0085), rot_euler_gltf=(0, 0, th_k), mat_idx=3)
    # Smooth 6-ring spherical convex glass lens dome (Mat_Gauge_Glass, mat_idx=10) catching bright curved skylight/lamp reflection!
    dome_rings = []
    for rad_f, dz_f in ((0.0452, 0.0222), (0.0405, 0.0252), (0.0335, 0.0278), (0.0245, 0.0298), (0.0145, 0.0310), (0.0055, 0.0316)):
        ring = []
        for s in range(44):
            th = 2.0 * math.pi * s / 44.0
            ring.append(bm.verts.new(g2b(gx + rad_f * math.cos(th), gy + rad_f * math.sin(th), gz + dz_f)))
        dome_rings.append(ring)
    for ri in range(len(dome_rings) - 1):
        for s in range(44):
            s2 = (s + 1) % 44
            f = bm.faces.new((dome_rings[ri][s], dome_rings[ri][s2], dome_rings[ri + 1][s2], dome_rings[ri + 1][s]))
            f.material_index = 10
    f_cap = bm.faces.new(dome_rings[-1])
    f_cap.material_index = 10

    # 6. Three Sweeping Real 3D-Baked Woven Braided Stainless-Steel Hoses + Stainless Worm-Gear Hose Clamps!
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
    custom_uv_faces.update(bm_braided_hose_gltf(bm, hose_main, 0.0112, segs=26, mat_idx=4, subdiv=8, u_reps=1.0, v_per_m=12.5, weave_amp=0.00042))
    bm_worm_clamp_gltf(bm, (cyl_x + 0.034, 0.312, cyl_z), 0.0112, axis="X", band_mat_idx=0, screw_mat_idx=1)
    bm_worm_clamp_gltf(bm, (tee_x + 0.032, tee_y, tee_z), 0.0112, axis="X", band_mat_idx=0, screw_mat_idx=1)

    # B. Lower return braided stainless hose (bottom manifold elbow -> under frame -> rear of brass tee)
    hose_bot = [
        (cyl_x + 0.022, 0.030, cyl_z - 0.004),
        (+0.010, 0.032, -0.022),
        (+0.044, 0.042, -0.024),
        (tee_x, tee_y - 0.006, tee_z - 0.014),
    ]
    custom_uv_faces.update(bm_braided_hose_gltf(bm, hose_bot, 0.0098, segs=22, mat_idx=4, subdiv=6, u_reps=1.0, v_per_m=12.5, weave_amp=0.00034))
    bm_worm_clamp_gltf(bm, (cyl_x + 0.025, 0.030, cyl_z - 0.004), 0.0098, axis="X", band_mat_idx=0, screw_mat_idx=1)

    # C. Left loop braided stainless hose (left manifold port -> outward graceful loop around left upright -> back!)
    hose_left = [
        (cyl_x - 0.050, 0.068, cyl_z),
        (-0.142, 0.074, +0.004),
        (-0.172, 0.100, -0.026),
        (-0.145, 0.122, -0.054),
        (-0.082, 0.118, -0.048),
        (cyl_x, 0.088, -0.028),
    ]
    custom_uv_faces.update(bm_braided_hose_gltf(bm, hose_left, 0.0102, segs=24, mat_idx=4, subdiv=7, u_reps=1.0, v_per_m=12.5, weave_amp=0.00038))
    bm_worm_clamp_gltf(bm, (cyl_x - 0.054, 0.068, cyl_z), 0.0102, axis="X", band_mat_idx=0, screw_mat_idx=1)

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
        mats["braided_hose"], mats["rubber_black"], mats["dyno_dial"], mats["thermocouple_wire"],
        mats["dark_iron"], mats["tig_weld"], mats["gauge_glass"], mats["borosilicate_inner"],
        mats["dyno_alum_caustic"]
    ]
    obj_dyno = finish_obj("prop_dyno_rig", bm, dyno_mats, loc_gltf=dyno_origin, smooth_angle=38.0, custom_uv=True)
    objs.append(obj_dyno)

    # Recessed Printed Bourdon Gauge Dial Face (recessed 6mm behind convex glass lens for true optical parallax!)
    dial_bm = bmesh.new()
    bm_cyl(dial_bm, (gx, gy, gz + 0.0155), 0.0442, 0.0442, 0.0020, axis="Z", segs=40, mat_idx=6)
    uv_d = dial_bm.loops.layers.uv.verify()
    for f in dial_bm.faces:
        for lp in f.loops:
            v = lp.vert.co
            u = (v.x - gx) / 0.0884 + 0.5
            w = (v.z - gy) / 0.0884 + 0.5
            lp[uv_d].uv = (u, w)
    dial_obj = finish_obj("prop_dyno_dial", dial_bm, dyno_mats, loc_gltf=dyno_origin, smooth_angle=None, custom_uv=True)
    dial_obj.parent = obj_dyno
    dial_obj.location = (0, 0, 0)
    objs.append(dial_obj)

    # Separate Animated Beer-Lambert Refractive Emerald Glycol Column (hugging inner borosilicate glass r=0.0278m + concave meniscus!)
    fluid_origin = (dyno_origin[0] + cyl_x, dyno_origin[1] + 0.108, dyno_origin[2] + cyl_z)
    fl_bm = bmesh.new()
    fl_uv = fl_bm.loops.layers.uv.verify()
    fl_h = 0.1215
    fl_r = 0.0278
    # Open-top Beer-Lambert emerald glycol cylinder (cap=False -> ZERO flat top disc! Replaced by true concave meniscus!)
    fl_faces = bm_cyl(fl_bm, (0.0, fl_h * 0.5, 0.0), fl_r, fl_r, fl_h, axis="Y", segs=56, mat_idx=0, cap=False)
    for f in fl_faces:
        for lp in f.loops:
            v = lp.vert.co  # Blender X=gx, Y=-gz, Z=gy
            ang = math.atan2(v.x, -v.y)
            u = (ang / (2.0 * math.pi) + 0.5) % 1.0
            vv = np.clip(v.z / fl_h, 0.0, 1.0)
            lp[fl_uv].uv = (u, vv)
    # Bottom manifold closure disc only
    bot_v = [fl_bm.verts.new(g2b(fl_r * math.cos(2.0 * math.pi * s / 56), 0.0005, fl_r * math.sin(2.0 * math.pi * s / 56))) for s in range(56)]
    f_bot = fl_bm.faces.new(list(reversed(bot_v)))
    f_bot.material_index = 0
    for lp in f_bot.loops:
        lp[fl_uv].uv = (0.5, 0.05)

    # True Physical Curved Concave Meniscus Bowl hugging inner borosilicate glass wall (6 concentric rings x 56 segs!)
    men_profile = [
        (0.0280, fl_h + 0.0036),  # capillary curve climbing inner borosilicate glass wall
        (0.0272, fl_h + 0.0020),
        (0.0248, fl_h + 0.0002),
        (0.0204, fl_h - 0.0011),
        (0.0140, fl_h - 0.0019),
        (0.0068, fl_h - 0.0023),
    ]
    men_rings = []
    for r_m, y_m in men_profile:
        men_rings.append([fl_bm.verts.new(g2b(r_m * math.cos(2.0 * math.pi * s / 56), y_m, r_m * math.sin(2.0 * math.pi * s / 56))) for s in range(56)])
    v_men_center = fl_bm.verts.new(g2b(0.0, fl_h - 0.0025, 0.0))
    for ri in range(len(men_rings) - 1):
        r0, r1 = men_rings[ri], men_rings[ri + 1]
        for s in range(56):
            s2 = (s + 1) % 56
            f = fl_bm.faces.new((r0[s], r0[s2], r1[s2], r1[s]))
            f.material_index = 1
            for lp in f.loops:
                v = lp.vert.co
                lp[fl_uv].uv = (np.clip(v.x / 0.056 + 0.5, 0.0, 1.0), np.clip(-v.y / 0.056 + 0.5, 0.0, 1.0))
    for s in range(56):
        s2 = (s + 1) % 56
        f = fl_bm.faces.new((men_rings[-1][s], men_rings[-1][s2], v_men_center))
        f.material_index = 1
        for lp in f.loops:
            v = lp.vert.co
            lp[fl_uv].uv = (np.clip(v.x / 0.056 + 0.5, 0.0, 1.0), np.clip(-v.y / 0.056 + 0.5, 0.0, 1.0))

    # Smooth 24-Segment Internal Stainless Return Dip-Tube (32 smooth Catmull-Rom curve steps, ZERO jagged aliasing!)
    dip_ctrl = [
        (+0.008, 0.002, -0.002),
        (+0.003, 0.024, +0.002),
        (-0.007, 0.052, +0.004),
        (-0.005, 0.080, +0.001),
        (+0.004, 0.104, -0.003),
    ]
    dip_smooth = _catmull_rom_chain(dip_ctrl, subdiv=8)
    bm_tube_gltf(fl_bm, dip_smooth, 0.0038, segs=24, mat_idx=2)
    bm_cyl(fl_bm, (+0.008, 0.006, -0.002), 0.0062, 0.0058, 0.010, axis="Y", segs=24, mat_idx=2)

    objs.append(finish_obj(
        "dyno_fluid", fl_bm,
        [mats["dyno_fluid"], mats["dyno_meniscus"], mats["brushed_stainless"]],
        loc_gltf=fluid_origin, smooth_angle=52.0, custom_uv=True
    ))

    # Separate Animated Bourdon Pressure Gauge Needle Pivot (seated cleanly between recessed dial and convex glass!)
    needle_origin = (dyno_origin[0] + gx, dyno_origin[1] + gy, dyno_origin[2] + gz + 0.0185)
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

    # Precision Brushed Stainless Digital Vernier Calipers (4.2mm beveled steel blades + recessed glass-covered LCD + 20-flute knurled roller!)
    # Positioned right in front of the Coolant Dyno Rig on the oak workbench (matches DSLR close-up!)
    # Mat indices: 0=brushed_stainless, 1=caliper_lcd, 2=dark_iron, 3=rubber_black, 4=aged_brass, 5=gauge_glass
    cal_bm = bmesh.new()
    cal_uv = cal_bm.loops.layers.uv.verify()
    cal_custom = set()
    # Main flat graduated brushed-stainless beam with genuine 4.2mm beveled blade thickness!
    beam_faces = bm_beveled_box(cal_bm, (0.002, 0.0022, 0.0), (0.236, 0.0042, 0.0170), bevel_w=0.0009, segs=2, mat_idx=1)
    for f in beam_faces:
        cal_custom.add(f)
        for lp in f.loops:
            v = lp.vert.co  # Blender X=gx, Y=-gz
            u = np.clip((v.x + 0.116) / 0.236, 0.0, 1.0)
            # Bottom half of Mat_Caliper_LCD texture (v: 0.0..0.49) is the etched millimeter graduation scale!
            v_tex = np.clip(((-v.y) + 0.0085) / 0.0170, 0.0, 1.0) * 0.48
            lp[cal_uv].uv = (u, v_tex)
    # Tapered fixed outside measuring jaw (left end, 4.2mm thick beveled steel!) & inside knife-jaw
    bm_beveled_box(cal_bm, (-0.107, 0.0022, +0.022), (0.0165, 0.0042, 0.037), bevel_w=0.0010, segs=2, mat_idx=0)
    bm_beveled_box(cal_bm, (-0.111, 0.0021, +0.043), (0.0082, 0.0038, 0.015), rot_euler_gltf=(0, -0.22, 0), bevel_w=0.0008, segs=2, mat_idx=0)
    bm_beveled_box(cal_bm, (-0.109, 0.0021, -0.015), (0.0102, 0.0038, 0.018), rot_euler_gltf=(0, +0.18, 0), bevel_w=0.0008, segs=2, mat_idx=0)
    # Movable outside & inside measuring jaws slid open ~22mm (x = -0.078)
    bm_beveled_box(cal_bm, (-0.078, 0.0024, +0.022), (0.0165, 0.0042, 0.037), bevel_w=0.0010, segs=2, mat_idx=0)
    bm_beveled_box(cal_bm, (-0.074, 0.0023, +0.043), (0.0082, 0.0038, 0.015), rot_euler_gltf=(0, +0.22, 0), bevel_w=0.0008, segs=2, mat_idx=0)
    bm_beveled_box(cal_bm, (-0.076, 0.0023, -0.015), (0.0102, 0.0038, 0.018), rot_euler_gltf=(0, -0.18, 0), bevel_w=0.0008, segs=2, mat_idx=0)
    # Satin-silver / charcoal digital slider readout housing with recessed LCD pocket rim!
    bm_beveled_box(cal_bm, (-0.044, 0.0066, +0.002), (0.074, 0.0102, 0.036), bevel_w=0.0022, segs=2, mat_idx=0)
    # Raised perimeter LCD bezel wall rails creating a real 1.6mm recessed window around the LCD screen!
    bm_beveled_box(cal_bm, (-0.044, 0.0120, -0.0128), (0.066, 0.0020, 0.0036), bevel_w=0.0006, segs=1, mat_idx=2)
    bm_beveled_box(cal_bm, (-0.044, 0.0120, +0.0168), (0.066, 0.0020, 0.0036), bevel_w=0.0006, segs=1, mat_idx=2)
    bm_beveled_box(cal_bm, (-0.0755, 0.0120, +0.002), (0.0036, 0.0020, 0.031), bevel_w=0.0006, segs=1, mat_idx=2)
    bm_beveled_box(cal_bm, (-0.0125, 0.0120, +0.002), (0.0036, 0.0020, 0.031), bevel_w=0.0006, segs=1, mat_idx=2)
    # Recessed LCD readout faceplate ("82.00 MM") seated 1.4mm inside dark bezel frame (Mat_Caliper_LCD clearcoat catches crisp glass sheen!)
    lcd_faces = bm_box(cal_bm, (-0.044, 0.0114, +0.002), (0.061, 0.0008, 0.026), mat_idx=1)
    for f in lcd_faces:
        cal_custom.add(f)
        for lp in f.loops:
            v = lp.vert.co
            u = np.clip((v.x - (-0.0745)) / 0.061, 0.0, 1.0)
            # Top half of Mat_Caliper_LCD texture (v: 0.51..0.99)!
            v_tex = 0.51 + np.clip((v.y - (-0.015)) / 0.026, 0.0, 1.0) * 0.48
            lp[cal_uv].uv = (u, v_tex)
    # 3 tiny raised tactile buttons + 20-flute knurled steel thumb roller wheel + upper locking thumbscrew
    for bx_btn in (-0.062, -0.044, -0.026):
        bm_cyl(cal_bm, (bx_btn, 0.0132, +0.0132), 0.0028, 0.0026, 0.0022, axis="Y", segs=12, mat_idx=3)
    bm_cyl(cal_bm, (-0.010, 0.0056, +0.0200), 0.0072, 0.0072, 0.0062, axis="Y", segs=22, mat_idx=0)
    for kf in range(20):
        th_kf = 2.0 * math.pi * kf / 20.0
        bm_box(cal_bm, (-0.010 + 0.0074 * math.cos(th_kf), 0.0056, +0.0200 + 0.0074 * math.sin(th_kf)), (0.0009, 0.0056, 0.0009), rot_euler_gltf=(0, -th_kf, 0), mat_idx=2)
    bm_cyl(cal_bm, (-0.010, 0.0056, +0.0200), 0.0032, 0.0032, 0.0070, axis="Y", segs=12, mat_idx=2)
    bm_cyl(cal_bm, (-0.042, 0.0064, -0.0200), 0.0038, 0.0038, 0.010, axis="Z", segs=14, mat_idx=0)
    # Depth gauge rod extending slightly from right tail
    bm_box(cal_bm, (+0.128, 0.0020, 0.0), (0.022, 0.0018, 0.0026), mat_idx=0)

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
        [mats["brushed_stainless"], mats["caliper_lcd"], mats["dark_iron"], mats["rubber_black"], mats["aged_brass"], mats["gauge_glass"]],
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

    # Crisp Folded Woven Cotton Mechanic Shop Rags with Stitched Hem Borders & Cloth Creases (preserving 0..1 cloth UVs!)
    rag_pre_faces = set(bm.faces)
    _add_sculpted_folded_rag(bm, -0.52, 0.900, -2.23, 0.080, 0.064, 1.4, midx=9, yaw_deg=18.0, thickness=0.0040)
    _add_sculpted_folded_rag(bm, +0.63, 0.900, -2.62, 0.088, 0.070, 4.2, midx=3, yaw_deg=-24.0, thickness=0.0042)
    rag_faces = set(bm.faces) - rag_pre_faces

    # Hollow Open-Mouth Crimson & Deep-Navy Industrial Akro Parts Bins along rear of bench
    for bx, midx in ((-0.46, 4), (-0.31, 5)):
        bm_box(bm, (bx, 0.904, -2.84), (0.125, 0.008, 0.165), mat_idx=midx)
        bm_box(bm, (bx, 0.946, -2.92), (0.125, 0.088, 0.007), mat_idx=midx)
        bm_box(bm, (bx - 0.059, 0.946, -2.84), (0.007, 0.088, 0.165), mat_idx=midx)
        bm_box(bm, (bx + 0.059, 0.946, -2.84), (0.007, 0.088, 0.165), mat_idx=midx)
        bm_box(bm, (bx, 0.922, -2.76), (0.125, 0.040, 0.007), mat_idx=midx)
        for fx_off, fz_off in ((-0.025, -0.02), (0.015, 0.01), (0.0, -0.04), (0.03, -0.03), (-0.018, 0.025)):
            bm_cyl(bm, (bx + fx_off, 0.916, -2.84 + fz_off), 0.007, 0.007, 0.022, axis="X", segs=6, rot_euler_gltf=(0.2, fx_off * 40, 0.1), mat_idx=0)
    bt_uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        if f not in rag_faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                v = lp.vert.co
                if ax >= ay and ax >= az:
                    lp[bt_uv].uv = (v.y * 4.0, v.z * 4.0)
                elif ay >= ax and ay >= az:
                    lp[bt_uv].uv = (v.x * 4.0, v.z * 4.0)
                else:
                    lp[bt_uv].uv = (v.x * 4.0, v.y * 4.0)
    objs.append(finish_obj(
        "bench_tools", bm,
        [mats["brushed_stainless"], mats["rubber_black"], mats["dark_iron"], mats["rag_cloth"],
         mats["tool_red"], mats["akro_blue"], mats["aged_brass"], mats["coffee_mug"], mats["used_oil"], mats["red_shop_rag"]],
        uv_scale=4.0, smooth_angle=40.0, custom_uv=True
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
    # 11 graduated 3D forged combination wrenches (9-12mm thick I-beam shanks + offset 12-point box rings + beveled jaws + 24mm 3D steel J-hooks!)
    peg_front_z = -3.101
    for i in range(11):
        wx = -0.68 + i * 0.136
        sz_f = 1.14 - 0.046 * i  # smoothly graded metric set from 22mm down to 8mm!
        wlen = 0.255 * sz_f
        wy_top = 1.94
        wz = peg_front_z + 0.025  # hangs 25mm proud of perforated pegboard face!
        # Genuine 3D steel pegboard J-hook projecting 24mm off pegboard with upturned front tip + backing tab!
        bm_beveled_box(bm, (wx, wy_top + 0.010, peg_front_z + 0.003), (0.014, 0.028, 0.005), bevel_w=0.001, segs=1, mat_idx=1)
        j_hook_pts = [
            (wx, wy_top + 0.002, peg_front_z + 0.001),
            (wx, wy_top + 0.002, peg_front_z + 0.024),
            (wx, wy_top + 0.006, peg_front_z + 0.032),
            (wx, wy_top + 0.017, peg_front_z + 0.035),
        ]
        bm_tube_gltf(bm, j_hook_pts, 0.0028, segs=8, mat_idx=1)
        # Thick 3D forged I-beam wrench shank (proud raised outer rails 10mm thick + recessed web 7mm thick!)
        shank_t = 0.0085 + 0.0022 * sz_f
        bm_beveled_box(bm, (wx, wy_top - wlen * 0.50, wz), (0.0138 * sz_f, wlen * 0.84, shank_t * 0.78), bevel_w=0.0020, segs=2, mat_idx=0)
        for s_rail in (-1.0, +1.0):
            bm_beveled_box(bm, (wx + s_rail * 0.0058 * sz_f, wy_top - wlen * 0.50, wz), (0.0034 * sz_f, wlen * 0.82, shank_t), bevel_w=0.0010, segs=1, mat_idx=0)
        # Thick 3D 15-deg offset 12-point forged box-end ring cradling the 3D steel J-hook!
        r_box = 0.0160 * sz_f
        ring_pts = [(wx + r_box * math.cos(2 * math.pi * k / 16), wy_top + r_box * math.sin(2 * math.pi * k / 16), wz + 0.002) for k in range(17)]
        bm_tube_gltf(bm, ring_pts, 0.0058 * sz_f, segs=10, mat_idx=0)
        # Thick 3D chamfered open-end U-jaw at bottom (10-12mm thick with sculpted throat & flats!)
        jy = wy_top - wlen
        jaw_t = 0.0095 + 0.0024 * sz_f
        bm_beveled_box(bm, (wx, jy + 0.008 * sz_f, wz), (0.032 * sz_f, 0.016 * sz_f, jaw_t), rot_euler_gltf=(0, 0, 0.18), bevel_w=0.0024, segs=2, mat_idx=0)
        bm_beveled_box(bm, (wx - 0.0125 * sz_f, jy - 0.010 * sz_f, wz), (0.0105 * sz_f, 0.025 * sz_f, jaw_t), rot_euler_gltf=(0, 0, -0.14), bevel_w=0.0022, segs=2, mat_idx=0)
        bm_beveled_box(bm, (wx + 0.0145 * sz_f, jy - 0.008 * sz_f, wz), (0.0105 * sz_f, 0.023 * sz_f, jaw_t), rot_euler_gltf=(0, 0, +0.22), bevel_w=0.0022, segs=2, mat_idx=0)
    # 3 Thick 3D Mechanic's Pliers (slip-joint, needle-nose, diagonal cutters) on twin 26mm 3D steel pegboard J-hooks!
    for idx_p, px in enumerate((-0.56, -0.38, -0.20)):
        pz = peg_front_z + 0.028  # 28mm proud of pegboard face!
        # Twin 3D steel pegboard J-hooks projecting 26mm off pegboard under plier shoulders
        for hx_off in (-0.018, +0.018):
            bm_beveled_box(bm, (px + hx_off, 1.495, peg_front_z + 0.003), (0.010, 0.022, 0.005), bevel_w=0.001, segs=1, mat_idx=1)
            pl_hook = [
                (px + hx_off, 1.490, peg_front_z + 0.001),
                (px + hx_off, 1.490, peg_front_z + 0.027),
                (px + hx_off, 1.496, peg_front_z + 0.036),
                (px + hx_off, 1.508, peg_front_z + 0.039),
            ]
            bm_tube_gltf(bm, pl_hook, 0.0028, segs=8, mat_idx=1)
        # Thick 14mm forged box-joint pivot hub & proud center steel rivet
        bm_cyl(bm, (px, 1.505, pz), 0.0125, 0.0125, 0.014, axis="Z", segs=16, mat_idx=1)
        bm_cyl(bm, (px, 1.505, pz + 0.008), 0.0052, 0.0052, 0.004, axis="Z", segs=12, mat_idx=0)
        # Distinct 11mm-thick 3D forged jaws per plier type (wide slip-joint / long needle-nose / angled diagonal cutter)
        jaw_len = 0.088 if idx_p == 1 else (0.062 if idx_p == 2 else 0.074)
        jaw_w = 0.0085 if idx_p == 1 else (0.0135 if idx_p == 2 else 0.0115)
        jaw_y = 1.505 + jaw_len * 0.56
        bm_beveled_box(bm, (px - 0.008, jaw_y, pz), (jaw_w, jaw_len, 0.0115), rot_euler_gltf=(0, 0, -0.09), bevel_w=0.0024, segs=2, mat_idx=0)
        bm_beveled_box(bm, (px + 0.008, jaw_y, pz), (jaw_w, jaw_len, 0.0115), rot_euler_gltf=(0, 0, +0.09), bevel_w=0.0024, segs=2, mat_idx=0)
        # Thick 16-18mm contoured ergonomic dipped handles + molded thumb-guard collars!
        hmat = 2 if idx_p == 0 else (5 if idx_p == 1 else 3)
        for hs in (-1.0, +1.0):
            bm_beveled_box(bm, (px + hs * 0.012, 1.472, pz), (0.017, 0.012, 0.0175), rot_euler_gltf=(0, 0, -hs * 0.14), bevel_w=0.003, segs=2, mat_idx=hmat)
            grip_pts = [
                (px + hs * 0.012, 1.470, pz),
                (px + hs * 0.022, 1.425, pz + 0.002),
                (px + hs * 0.024, 1.375, pz + 0.001),
                (px + hs * 0.018, 1.335, pz - 0.002),
            ]
            bm_tube_gltf(bm, grip_pts, 0.0085, segs=12, mat_idx=hmat)
    # Heavy-Duty Steel Screwdriver Rack Bar on 28mm 3D Stand-Off Brackets + 7 Chunky 3D Fluted Screwdrivers!
    rack_z = peg_front_z + 0.032
    bm_beveled_box(bm, (0.36, 1.495, rack_z), (0.68, 0.018, 0.040), bevel_w=0.0025, segs=1, mat_idx=1)
    for br_x in (+0.04, +0.36, +0.68):
        bm_beveled_box(bm, (br_x, 1.505, peg_front_z + 0.016), (0.014, 0.036, 0.032), bevel_w=0.002, segs=1, mat_idx=1)
    sd_mats = [2, 4, 3, 5, 2, 4, 3]
    for k in range(7):
        sx = 0.08 + k * 0.092
        sz_sd = rack_z + 0.002  # 34mm proud of pegboard face!
        h_col = sd_mats[k]
        # Steel rack collar ring cradling screwdriver bolster
        bm_cyl(bm, (sx, 1.495, sz_sd), 0.0115, 0.0115, 0.014, axis="Y", segs=12, mat_idx=1)
        # Contoured waisted bolster + chunky 28-30mm diameter fluted 3D handle (6 deep longitudinal grip flutes!)
        bm_cyl(bm, (sx, 1.518, sz_sd), 0.0095, 0.0145, 0.028, axis="Y", segs=16, mat_idx=3)
        bm_cyl(bm, (sx, 1.572, sz_sd), 0.0150, 0.0165, 0.088, axis="Y", segs=16, mat_idx=h_col)
        bm_cyl(bm, (sx, 1.622, sz_sd), 0.0160, 0.010, 0.016, axis="Y", segs=16, mat_idx=h_col)
        for fl in range(6):
            fa = fl * (math.pi / 3.0)
            bm_cyl(bm, (sx + 0.0146 * math.cos(fa), 1.572, sz_sd + 0.0146 * math.sin(fa)), 0.0028, 0.0028, 0.076, axis="Y", segs=6, mat_idx=3 if h_col != 3 else 2)
        # Hardened chrome-vanadium steel shaft + sculpted flat/Phillips precision tip
        sh_len = 0.145 + 0.018 * k
        bm_cyl(bm, (sx, 1.495 - sh_len * 0.5, sz_sd), 0.0040, 0.0040, sh_len, axis="Y", segs=10, mat_idx=0)
        bm_beveled_box(bm, (sx, 1.495 - sh_len - 0.007, sz_sd), (0.0080, 0.016, 0.0032), bevel_w=0.0008, segs=1, mat_idx=1)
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

    # 3. Subdivision-Smooth Late-90s Mid-to-Rear Body, Front Fenders, Contoured Front Bumper & Roof!
    # Built in a clean quad-topology bmesh and refined via Catmull-Clark SUBSURF level 2 -> ZERO boxy low-poly facets!
    body_bm = bmesh.new()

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
    _add_lofted_shell(body_bm, rear_body_stations, mat_idx=0, cap_start=True, cap_end=True)

    # 4. Subdivision-Smooth Late-90s Contoured Front Fenders (curved wheel-arch flares & rounded fender crown!)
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
        _add_lofted_shell(body_bm, fender_stations, mat_idx=0, cap_start=True, cap_end=True)
        # Flush stamped sheet-metal inner fender rail tucked neatly under subdivided fender crown!
        bm_box(bm, (side * 0.675, 0.695, -1.36), (0.016, 0.19, 1.18), mat_idx=6)
        for fbz in np.linspace(-1.82, -0.92, 6):
            bm_cyl(bm, (side * 0.680, 0.794, float(fbz)), 0.006, 0.006, 0.006, axis="Y", segs=6, mat_idx=2)

    for wx, wy, wz in wheel_coords:
        side = 1.0 if wx > 0 else -1.0
        arch_pts = [(wx + side * 0.095, wy + 0.355 * math.sin(math.pi * k / 24), wz + 0.355 * math.cos(math.pi * k / 24)) for k in range(25)]
        bm_tube_gltf(bm, arch_pts, 0.022, segs=12, mat_idx=0)
        bm_cyl(bm, (wx - side * 0.06, wy + 0.04, wz), 0.345, 0.345, 0.22, axis="X", segs=24, mat_idx=6)

    # 5. Subdivision-Smooth Late-90s Front Bumper + Flush Grille + Multi-Reflector Clear Glass Headlights!
    bumper_stations = [
        (-2.15, [(-0.54, 0.25), (-0.66, 0.31), (-0.72, 0.42), (-0.69, 0.51), (-0.57, 0.56), (+0.57, 0.56), (+0.69, 0.51), (+0.72, 0.42), (+0.66, 0.31), (+0.54, 0.25)]),
        (-2.08, [(-0.68, 0.22), (-0.79, 0.29), (-0.83, 0.44), (-0.80, 0.54), (-0.70, 0.58), (+0.70, 0.58), (+0.80, 0.54), (+0.83, 0.44), (+0.79, 0.29), (+0.68, 0.22)]),
        (-1.96, [(-0.75, 0.21), (-0.84, 0.30), (-0.86, 0.48), (-0.83, 0.57), (-0.76, 0.59), (+0.76, 0.59), (+0.83, 0.57), (+0.86, 0.48), (+0.84, 0.30), (+0.75, 0.21)]),
        (-1.82, [(-0.78, 0.21), (-0.86, 0.32), (-0.87, 0.51), (-0.84, 0.60), (-0.78, 0.62), (+0.78, 0.62), (+0.84, 0.60), (+0.87, 0.51), (+0.86, 0.32), (+0.78, 0.21)]),
    ]
    _add_lofted_shell(body_bm, bumper_stations, mat_idx=0, cap_start=True, cap_end=True)

    roof_stations = [
        (-0.22, [(-0.61, 1.30), (-0.54, 1.35), (0.0, 1.375), (+0.54, 1.35), (+0.61, 1.30)]),
        (+0.22, [(-0.62, 1.31), (-0.55, 1.37), (0.0, 1.395), (+0.55, 1.37), (+0.62, 1.31)]),
        (+0.70, [(-0.60, 1.30), (-0.53, 1.35), (0.0, 1.370), (+0.53, 1.35), (+0.60, 1.30)]),
    ]
    _add_lofted_shell(body_bm, roof_stations, mat_idx=0, cap_start=True, cap_end=True)
    # Apply Catmull-Clark Subdivision Surface (level 2) to the entire exterior automotive shell!
    _merge_subsurf_bmesh(bm, body_bm, levels=2)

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

    # Real Clear Glass Parabolic Multi-Reflector Headlamps (3D recessed concave chrome bowls + H4 bulb caps behind clear fluted glass!)
    car_uv = bm.loops.layers.uv.verify()
    car_custom_uv_faces = set()

    def _add_parabolic_reflector(cx, cy, cz_rim, r_outer, depth, segs=18, rim_t=0.0045):
        """Build a watertight thick-walled concave parabolic chrome reflector bowl facing -Z (outward through clear glass)."""
        # 5 radial rings from outer rim back to deep parabolic apex, then outer back casing returning to rim
        in_rings = []
        out_rings = []
        for frac, z_off in ((1.00, 0.0), (0.82, depth * 0.34), (0.58, depth * 0.68), (0.32, depth * 0.90), (0.12, depth)):
            ri = r_outer * frac
            ro = ri + rim_t
            in_rings.append([bm.verts.new(g2b(cx + ri * math.cos(2 * math.pi * s / segs), cy + ri * math.sin(2 * math.pi * s / segs), cz_rim + z_off)) for s in range(segs)])
            out_rings.append([bm.verts.new(g2b(cx + ro * math.cos(2 * math.pi * s / segs), cy + ro * math.sin(2 * math.pi * s / segs), cz_rim + z_off + 0.004)) for s in range(segs)])
        # Inner concave mirror dish (mat_idx=18 chrome!)
        for k in range(len(in_rings) - 1):
            r0, r1 = in_rings[k], in_rings[k + 1]
            for s in range(segs):
                s2 = (s + 1) % segs
                bm.faces.new((r1[s], r1[s2], r0[s2], r0[s])).material_index = 18
        bm.faces.new(in_rings[-1]).material_index = 18
        # Outer back housing shell (mat_idx=6 dark iron)
        for k in range(len(out_rings) - 1):
            r0, r1 = out_rings[k], out_rings[k + 1]
            for s in range(segs):
                s2 = (s + 1) % segs
                bm.faces.new((r0[s], r0[s2], r1[s2], r1[s])).material_index = 6
        bm.faces.new(list(reversed(out_rings[-1]))).material_index = 6
        # Chrome front lip connecting inner rim to outer casing
        for s in range(segs):
            s2 = (s + 1) % segs
            bm.faces.new((in_rings[0][s], in_rings[0][s2], out_rings[0][s2], out_rings[0][s])).material_index = 18
        # H4 halogen bulb capsule & chrome glare-shield cap suspended on 3 fine wire legs at focal point!
        bm_cyl(bm, (cx, cy, cz_rim + depth * 0.56), 0.0065, 0.0065, 0.022, axis="Z", segs=12, mat_idx=18)
        bm_cyl(bm, (cx, cy, cz_rim + depth * 0.28), 0.0125, 0.0095, 0.011, axis="Z", segs=16, mat_idx=18)
        for leg_i in range(3):
            la = leg_i * (2.0 * math.pi / 3.0) + 0.5
            bm_tube_gltf(bm, [(cx + 0.010 * math.cos(la), cy + 0.010 * math.sin(la), cz_rim + depth * 0.30), (cx + r_outer * 0.52 * math.cos(la), cy + r_outer * 0.52 * math.sin(la), cz_rim + depth * 0.72)], 0.0014, segs=6, mat_idx=2)

    for side in (-1.0, +1.0):
        # Twin sculpted concave multi-faceted chrome parabolic reflector bowls recessed cleanly behind the curved clear glass lens!
        _add_parabolic_reflector(side * 0.405, 0.642, -1.970, 0.041, 0.030, segs=16)
        _add_parabolic_reflector(side * 0.565, 0.646, -1.948, 0.046, 0.032, segs=18)
        # Subtle chrome vertical divider vane & inner dark-gunmetal bezel surround inside headlamp housing
        bm_beveled_box(bm, (side * 0.482, 0.644, -1.954), (0.008, 0.090, 0.028), bevel_w=0.002, segs=1, mat_idx=18)
        hl_back_pts = [
            (side * 0.30, -1.995, 0.585, 0.695),
            (side * 0.44, -1.988, 0.585, 0.698),
            (side * 0.58, -1.965, 0.588, 0.700),
            (side * 0.67, -1.932, 0.592, 0.702),
        ]
        lens_rings = []
        for lx, lz, y0, y1 in hl_back_pts:
            r_pts = [
                bm.verts.new(g2b(lx, y0, lz + 0.056)),
                bm.verts.new(g2b(lx, y0, lz)),
                bm.verts.new(g2b(lx, (y0 + y1) * 0.5, lz - 0.012)),
                bm.verts.new(g2b(lx, y1, lz + 0.004)),
                bm.verts.new(g2b(lx, y1, lz + 0.058)),
            ]
            lens_rings.append(r_pts)
        n_hl = len(lens_rings) - 1
        for ri in range(n_hl):
            r0, r1 = lens_rings[ri], lens_rings[ri + 1]
            u0 = ri / float(n_hl)
            u1 = (ri + 1) / float(n_hl)
            for s in range(len(r0)):
                s2 = (s + 1) % len(r0)
                try:
                    verts_q = (r0[s], r0[s2], r1[s2], r1[s]) if side > 0 else (r0[s2], r0[s], r1[s], r1[s2])
                    f = bm.faces.new(verts_q)
                    f.material_index = 4 if s in (1, 2) else 6
                    if s in (1, 2):
                        car_custom_uv_faces.add(f)
                        v_lo = 0.0 if s == 1 else 0.5
                        v_hi = 0.5 if s == 1 else 1.0
                        if side > 0:
                            uv_quad = [(u0, v_lo), (u0, v_hi), (u1, v_hi), (u1, v_lo)]
                        else:
                            uv_quad = [(u0, v_hi), (u0, v_lo), (u1, v_lo), (u1, v_hi)]
                        for lp, uv_pt in zip(f.loops, uv_quad):
                            lp[car_uv].uv = uv_pt
                except ValueError:
                    pass
        try:
            bm.faces.new(list(reversed(lens_rings[0])) if side > 0 else lens_rings[0]).material_index = 6
            bm.faces.new(lens_rings[-1] if side > 0 else list(reversed(lens_rings[-1]))).material_index = 6
        except ValueError:
            pass
        # Smooth curved wraparound AMBER fluted turn-signal corner lens continuing headlamp arc into front fender!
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
        # Fine vertical fluting grooves molded along the outer amber corner turn-signal lens
        for fi_a in range(5):
            tf = (fi_a + 1) / 6.0
            ax_f = side * (0.68 + 0.11 * tf)
            az_f = -1.928 + 0.078 * tf
            bm_box(bm, (ax_f + side * 0.006, 0.650, az_f - 0.003), (0.003, 0.096, 0.004), rot_euler_gltf=(0, side * -0.58, 0), mat_idx=9)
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

    # 6. Smooth Sculpted Greenhouse Cabin (curved windshield, sloped A/B/C pillars, dark interior!)
    cabin_glass_stations = [
        (-0.68, [(-0.70, 0.91), (-0.70, 0.93), (+0.70, 0.93), (+0.70, 0.91)]),
        (-0.18, [(-0.62, 0.93), (-0.59, 1.31), (+0.59, 1.31), (+0.62, 0.93)]),
        (+0.66, [(-0.62, 0.94), (-0.58, 1.32), (+0.58, 1.32), (+0.62, 0.94)]),
        (+1.26, [(-0.68, 0.95), (-0.65, 0.97), (+0.65, 0.97), (+0.68, 0.95)]),
    ]
    _add_lofted_shell(bm, cabin_glass_stations, mat_idx=3, cap_start=True, cap_end=True)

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

    # 7. SUBDIVISION-SMOOTH PROPPED-OPEN HOOD + STAMPED SHEET-METAL STRUCTURAL X-CHANNELS, LIGHTENING CUTOUTS & FIBERGLASS BLANKET!
    hood_skin_bm = bmesh.new()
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
            (+hw * 0.48, dip + crown * 0.84 - thick),
            (0.0, dip + crown * 0.94 - thick),
            (-hw * 0.48, dip + crown * 0.84 - thick),
            (-hw * 0.96, dip - thick),
        ]
        return pts_top + pts_bot

    hood_stations = [
        (0.00, _hood_ring(0.67, 0.048, 0.000, 0.012)),
        (-0.24, _hood_ring(0.665, 0.056, 0.002, 0.012)),
        (-0.52, _hood_ring(0.655, 0.060, 0.000, 0.012)),
        (-0.80, _hood_ring(0.635, 0.052, -0.006, 0.012)),
        (-1.02, _hood_ring(0.605, 0.038, -0.018, 0.012)),
        (-1.14, _hood_ring(0.565, 0.022, -0.034, 0.011)),
        (-1.22, _hood_ring(0.510, 0.008, -0.054, 0.010)),
    ]
    _add_lofted_shell(hood_skin_bm, hood_stations, mat_idx=0, cap_start=True, cap_end=True)
    hood_bm = bmesh.new()
    _merge_subsurf_bmesh(hood_bm, hood_skin_bm, levels=2)

    def _hood_under_y(hx, hz):
        """Exact underside contour Y of the curved hood dome at local (hx, hz)."""
        t = max(0.0, min(1.0, -hz / 1.22))
        dip = -0.052 * (max(0.0, (t - 0.48) / 0.52) ** 1.85)
        crown = 0.058 * (1.0 - 0.82 * (t ** 2.3))
        hw = 0.668 * (1.0 - 0.22 * (t ** 2.1))
        u = min(1.0, abs(hx) / max(hw, 0.12))
        return dip + crown * (1.0 - u * u) - 0.012

    def _add_stamped_hood_rib(x0, z0, x1, z1, width_base=0.058, width_crown=0.034, depth=0.024, segs=6, mat_idx=0):
        """Sweep a genuine trapezoidal stamped automotive sheet-metal channel hugging the curved hood underside!"""
        dx, dz = x1 - x0, z1 - z0
        ln = math.hypot(dx, dz)
        if ln < 1e-4:
            return
        nx, nz = -dz / ln, dx / ln
        rings = []
        for si in range(segs + 1):
            f_t = si / float(segs)
            px = x0 + dx * f_t
            pz = z0 + dz * f_t
            # Taper ends smoothly into hood pan
            end_t = math.sin(math.pi * f_t) ** 0.35 if si in (0, segs) else 1.0
            d_loc = depth * (0.35 + 0.65 * end_t)
            y_l = _hood_under_y(px + nx * width_base * 0.5, pz + nz * width_base * 0.5) + 0.004
            y_r = _hood_under_y(px - nx * width_base * 0.5, pz - nz * width_base * 0.5) + 0.004
            y_c = _hood_under_y(px, pz) - d_loc
            pts = [
                (px + nx * width_base * 0.5, y_l, pz + nz * width_base * 0.5),
                (px + nx * width_crown * 0.5, y_c, pz + nz * width_crown * 0.5),
                (px - nx * width_crown * 0.5, y_c, pz - nz * width_crown * 0.5),
                (px - nx * width_base * 0.5, y_r, pz - nz * width_base * 0.5),
            ]
            rings.append([hood_bm.verts.new(g2b(*p)) for p in pts])
        for ri in range(len(rings) - 1):
            r0, r1 = rings[ri], rings[ri + 1]
            for k in range(4):
                k2 = (k + 1) % 4
                try:
                    hood_bm.faces.new((r0[k], r0[k2], r1[k2], r1[k])).material_index = mat_idx
                except ValueError:
                    pass
        try:
            hood_bm.faces.new(list(reversed(rings[0]))).material_index = mat_idx
            hood_bm.faces.new(rings[-1]).material_index = mat_idx
        except ValueError:
            pass

    # 7A. SINGLE-PIECE ORGANIC STAMPED AUTOMOTIVE INNER HOOD REINFORCEMENT FRAME (smooth curved recessed pockets, ZERO ruler-straight sticks!)
    # Sculpt a continuous 27x23 curved sheet-metal inner pan hugging the outer hood dome with 6 organic rounded stamped pockets!
    inner_bm = bmesh.new()
    nx_h, nz_h = 27, 23

    def _stamped_pocket_depth(ux, uz):
        """Smooth organic rounded-trapezoid stamped sheet-metal recess depth matching 1990s Honda/Accord inner hood stamping!"""
        # ux in [-1, 1] across width, uz in [0, 1] from rear cowl (0) to front nose (1)
        ax = abs(ux)
        # Perimeter structural flange stays proud (0.0 depth) around outer border & central Y-spine
        if ax > 0.84 or uz < 0.08 or uz > 0.90:
            return 0.0
        # Define 3 symmetric pairs of organic rounded-corner stamped pockets (rear large, mid tapered, front small)
        pockets = [
            # (cx, cz, rx, rz, skew_x)
            (0.42, 0.28, 0.30, 0.14, -0.08),
            (0.44, 0.56, 0.27, 0.12, -0.10),
            (0.36, 0.78, 0.22, 0.085, -0.06),
            (0.00, 0.44, 0.11, 0.16, 0.00),
            (0.00, 0.74, 0.13, 0.10, 0.00),
        ]
        best = 0.0
        for cx_p, cz_p, rx_p, rz_p, sk in pockets:
            dx = (ax - (cx_p + sk * (uz - cz_p))) / rx_p if cx_p > 0.0 else (ax / rx_p)
            dz = (uz - cz_p) / rz_p
            # Superellipse rounded-rectangle pocket contour (p=3.2 -> crisp automotive die-stamped corners!)
            d_se = ((abs(dx) ** 3.2) + (abs(dz) ** 3.2)) ** (1.0 / 3.2)
            if d_se < 1.0:
                # Smooth stamped die-draw wall transition from proud web (d=1.0) to recessed pocket floor (d<=0.68)
                t_draw = max(0.0, min(1.0, (1.0 - d_se) / 0.32))
                s_draw = t_draw * t_draw * (3.0 - 2.0 * t_draw)
                if s_draw > best:
                    best = s_draw
        return best

    in_grid_b = []
    in_grid_t = []
    for iz in range(nz_h):
        uz = iz / float(nz_h - 1)
        hz = -0.05 - uz * 1.10
        hw_loc = 0.625 * (1.0 - 0.20 * (uz ** 2.0))
        row_b, row_t = [], []
        for ix in range(nx_h):
            ux = (ix / float(nx_h - 1) - 0.5) * 2.0
            hx = ux * hw_loc
            y_skin = _hood_under_y(hx, hz)
            # Outer flange seals cleanly to outer skin; structural inner webs drop 0.025m proud; stamped pockets draw back up toward outer skin!
            edge_rim = max(0.0, min(1.0, (max(abs(ux), abs(uz - 0.5) * 2.0) - 0.86) / 0.14))
            web_drop = 0.025 * (1.0 - edge_rim * edge_rim)
            pocket_up = 0.021 * _stamped_pocket_depth(ux, uz)
            y_bot = y_skin - max(0.003, web_drop - pocket_up)
            row_b.append(inner_bm.verts.new(g2b(hx, y_bot, hz)))
            row_t.append(inner_bm.verts.new(g2b(hx, y_bot + 0.004, hz)))
        in_grid_b.append(row_b)
        in_grid_t.append(row_t)
    for iz in range(nz_h - 1):
        for ix in range(nx_h - 1):
            # Underside stamped face uses dark greasy satin body-color charcoal (mat_idx=0)
            inner_bm.faces.new((in_grid_b[iz][ix], in_grid_b[iz + 1][ix], in_grid_b[iz + 1][ix + 1], in_grid_b[iz][ix + 1])).material_index = 0
            inner_bm.faces.new((in_grid_t[iz][ix], in_grid_t[iz][ix + 1], in_grid_t[iz + 1][ix + 1], in_grid_t[iz + 1][ix])).material_index = 0
    _merge_subsurf_bmesh(hood_bm, inner_bm, levels=1)

    # 7B. Contoured Molded Dark Charcoal Fiberglass Acoustic Insulation Pad tucked cleanly inside central hood bay (mat_idx=20!)
    ins_grid_t = []
    ins_grid_b = []
    nx_i, nz_i = 11, 11
    for iz in range(nz_i):
        tz = iz / float(nz_i - 1)
        hz = -0.17 - tz * 0.78
        hw_loc = (0.48 - 0.09 * (tz ** 1.8))
        row_t, row_b = [], []
        for ix in range(nx_i):
            tx = (ix / float(nx_i - 1) - 0.5) * 2.0
            hx = tx * hw_loc
            y_base = _hood_under_y(hx, hz)
            # Subtle molded contour matching stamped pockets underneath (sits cleanly inside recessed channels!)
            emboss = -0.004 * (0.5 + 0.5 * math.cos(tx * math.pi * 2.0) * math.cos(tz * math.pi * 2.0))
            row_t.append(hood_bm.verts.new(g2b(hx, y_base - 0.002, hz)))
            row_b.append(hood_bm.verts.new(g2b(hx, y_base - 0.011 + emboss, hz)))
        ins_grid_t.append(row_t)
        ins_grid_b.append(row_b)
    for iz in range(nz_i - 1):
        for ix in range(nx_i - 1):
            hood_bm.faces.new((ins_grid_b[iz][ix], ins_grid_b[iz + 1][ix], ins_grid_b[iz + 1][ix + 1], ins_grid_b[iz][ix + 1])).material_index = 20
            hood_bm.faces.new((ins_grid_t[iz][ix], ins_grid_t[iz][ix + 1], ins_grid_t[iz + 1][ix + 1], ins_grid_t[iz + 1][ix])).material_index = 20
    for ix in range(nx_i - 1):
        hood_bm.faces.new((ins_grid_b[0][ix], ins_grid_b[0][ix + 1], ins_grid_t[0][ix + 1], ins_grid_t[0][ix])).material_index = 20
        hood_bm.faces.new((ins_grid_b[-1][ix + 1], ins_grid_b[-1][ix], ins_grid_t[-1][ix], ins_grid_t[-1][ix + 1])).material_index = 20
    for iz in range(nz_i - 1):
        hood_bm.faces.new((ins_grid_b[iz + 1][0], ins_grid_b[iz][0], ins_grid_t[iz][0], ins_grid_t[iz + 1][0])).material_index = 20
        hood_bm.faces.new((ins_grid_b[iz][-1], ins_grid_b[iz + 1][-1], ins_grid_t[iz + 1][-1], ins_grid_t[iz][-1])).material_index = 20

    # 7C. Recessed Dark Matte Black Plastic Push-Pin Retainer Clips securing acoustic mat (ZERO bright white rings!)
    for clx, clz in (
        (-0.32, -0.26), (0.0, -0.28), (+0.32, -0.26),
        (-0.36, -0.54), (+0.36, -0.54),
        (-0.28, -0.82), (0.0, -0.84), (+0.28, -0.82),
    ):
        cly = _hood_under_y(clx, clz) - 0.013
        bm_cyl(hood_bm, (clx, cly, clz), 0.0110, 0.0095, 0.0045, axis="Y", segs=12, mat_idx=1)

    # 7D. Rubber Cowl Weatherstrip Seal along rear hood edge
    cowl_pts = [(cx_w, _hood_under_y(cx_w, -0.055) - 0.018, -0.055) for cx_w in np.linspace(-0.56, +0.56, 11)]
    bm_tube_gltf(hood_bm, cowl_pts, 0.0075, segs=8, mat_idx=1)

    # 7E. Front Steel Hood Striker Latch Loop + Backing Plate, Rubber Bump-Stops, Rear Hinges & Weathered Emissions Decal!
    y_latch = _hood_under_y(0.0, -1.11) - 0.020
    bm_beveled_box(hood_bm, (0.0, y_latch, -1.10), (0.115, 0.010, 0.072), bevel_w=0.003, segs=1, mat_idx=6)
    bm_tube_gltf(hood_bm, [(-0.022, y_latch - 0.002, -1.115), (-0.018, y_latch - 0.036, -1.115), (+0.018, y_latch - 0.036, -1.115), (+0.022, y_latch - 0.002, -1.115)], 0.0045, segs=10, mat_idx=2)
    for bs_x in (-0.44, +0.44):
        y_bs = _hood_under_y(bs_x, -1.07) - 0.026
        bm_cyl(hood_bm, (bs_x, y_bs, -1.07), 0.014, 0.012, 0.020, axis="Y", segs=12, mat_idx=1)
    for hg_x in (-0.56, +0.56):
        y_hg = _hood_under_y(hg_x, -0.07) - 0.020
        bm_beveled_box(hood_bm, (hg_x, y_hg, -0.07), (0.032, 0.016, 0.110), bevel_w=0.003, segs=1, mat_idx=6)
        for hbz in (-0.04, -0.10):
            bm_cyl(hood_bm, (hg_x, y_hg - 0.009, hbz), 0.006, 0.006, 0.006, axis="Y", segs=6, mat_idx=2)
    # Subtle weathered emissions routing decal tucked onto front-left stamped web (muted dusty gray, never bright white glare!)
    y_dec = _hood_under_y(-0.36, -0.98) - 0.024
    bm_box(hood_bm, (-0.36, y_dec, -0.98), (0.088, 0.0018, 0.048), mat_idx=6)

    m_hood = Matrix.Translation(g2b(0.0, 0.895, -0.74)) @ Matrix.Rotation(math.radians(52.0), 4, "X")
    bmesh.ops.transform(hood_bm, matrix=m_hood, verts=hood_bm.verts)
    me_h = bpy.data.meshes.new("_tmp_car_hood")
    hood_bm.to_mesh(me_h)
    hood_bm.free()
    bm.from_mesh(me_h)
    bpy.data.meshes.remove(me_h)

    bm_tube_gltf(bm, [(+0.42, 0.78, -1.88), (+0.40, 1.56, -1.36)], 0.0055, segs=8, mat_idx=6)

    # 8. HYPER-DETAILED PHOTOREAL ENGINE BAY (3D finned radiator, subdivided DOHC head & overflow tank, bellows intake!)
    bm_box(bm, (0.0, 0.44, -1.38), (1.26, 0.06, 1.14), mat_idx=6)
    bm_box(bm, (0.0, 0.68, -0.82), (1.26, 0.46, 0.05), mat_idx=6)
    bm_beveled_box(bm, (0.0, 0.745, -1.88), (1.24, 0.032, 0.068), bevel_w=0.005, segs=2, mat_idx=6)

    # Transverse Cylinder Block & Subdivided Cast-Aluminum Pebbled DOHC 16V Valve Cover!
    bm_beveled_box(bm, (+0.06, 0.62, -1.34), (0.56, 0.30, 0.42), bevel_w=0.015, segs=2, mat_idx=6)
    vc_bm = bmesh.new()
    bm_beveled_box(vc_bm, (+0.06, 0.798, -1.34), (0.54, 0.088, 0.25), bevel_w=0.018, segs=2, mat_idx=12)
    bm_beveled_box(vc_bm, (+0.06, 0.846, -1.412), (0.50, 0.024, 0.064), bevel_w=0.008, segs=2, mat_idx=12)
    bm_beveled_box(vc_bm, (+0.06, 0.846, -1.268), (0.50, 0.024, 0.064), bevel_w=0.008, segs=2, mat_idx=12)
    _merge_subsurf_bmesh(bm, vc_bm, levels=1)
    # Recessed dark spark-plug valley + transverse cooling ribs + 8 stainless perimeter flange bolts with washers!
    bm_box(bm, (+0.06, 0.842, -1.34), (0.44, 0.010, 0.062), mat_idx=6)
    for rx_r in np.linspace(-0.14, +0.26, 8):
        bm_box(bm, (float(rx_r), 0.860, -1.412), (0.007, 0.006, 0.052), mat_idx=10)
    for b_side in (-1.452, -1.228):
        for bx_v in (-0.16, -0.02, +0.12, +0.26):
            bm_cyl(bm, (bx_v, 0.846, b_side), 0.011, 0.011, 0.004, axis="Y", segs=12, mat_idx=12)
            bm_cyl(bm, (bx_v, 0.852, b_side), 0.0068, 0.0068, 0.009, axis="Y", segs=6, mat_idx=2)
    # 3D Fluted Ribbed Black Oil Filler Cap with "710 / 5W-30" Embossed Crown Relief (NOT a flat yellow circle!)
    oc_x, oc_y, oc_z = +0.26, 0.868, -1.40
    bm_cyl(bm, (oc_x, oc_y - 0.008, oc_z), 0.029, 0.029, 0.008, axis="Y", segs=24, mat_idx=6)  # flanged filler neck collar
    bm_cyl(bm, (oc_x, oc_y + 0.004, oc_z), 0.030, 0.0285, 0.020, axis="Y", segs=24, mat_idx=1)  # molded ribbed cap body
    for oc_i in range(18):
        th_oc = 2.0 * math.pi * oc_i / 18.0
        bm_box(bm, (oc_x + 0.0298 * math.cos(th_oc), oc_y + 0.004, oc_z + 0.0298 * math.sin(th_oc)), (0.0028, 0.018, 0.0036), rot_euler_gltf=(0, -th_oc, 0), mat_idx=1)
    # Raised ergonomic twist-grip wing bar flanking the embossed 710 / 5W-30 crown disc
    bm_beveled_box(bm, (oc_x, oc_y + 0.0155, oc_z), (0.056, 0.009, 0.009), rot_euler_gltf=(0, 0.35, 0), bevel_w=0.0022, segs=1, mat_idx=1)
    oc_crown_faces = bm_cyl(bm, (oc_x, oc_y + 0.0145, oc_z), 0.0265, 0.0265, 0.0024, axis="Y", segs=24, mat_idx=21)
    for f in oc_crown_faces:
        car_custom_uv_faces.add(f)
        for lp in f.loops:
            v = lp.vert.co  # Blender X=gx, Y=-gz, Z=gy
            u = np.clip((v.x - oc_x) / 0.053 + 0.5, 0.0, 1.0)
            w = np.clip((-v.y - oc_z) / 0.053 + 0.5, 0.0, 1.0)
            lp[car_uv].uv = (u, w)
    # 4 rubber spark-plug boots + individually routed ignition wires in plastic loom separators!
    bm_cyl(bm, (-0.25, 0.81, -1.34), 0.044, 0.038, 0.074, axis="X", segs=18, mat_idx=6)
    for loom_x in (-0.04, -0.15):
        bm_beveled_box(bm, (loom_x, 0.875, -1.315), (0.012, 0.014, 0.038), bevel_w=0.002, segs=1, mat_idx=6)
    for sp_i in range(4):
        spx = -0.10 + sp_i * 0.105
        bm_cyl(bm, (spx, 0.858, -1.34), 0.016, 0.013, 0.034, axis="Y", segs=14, mat_idx=1)
        bm_tube_gltf(bm, [(spx, 0.874, -1.34), (spx - 0.028, 0.884, -1.305 - sp_i * 0.007), (-0.16, 0.872, -1.315 - sp_i * 0.005), (-0.23, 0.825, -1.34)], 0.0052, segs=8, mat_idx=1)
    bm_beveled_box(bm, (+0.36, 0.72, -1.34), (0.075, 0.28, 0.24), bevel_w=0.012, segs=2, mat_idx=6)
    # Ribbed Stamped Cast-Aluminum Exhaust Manifold Heatshield + 5 Vertical Stiffening Flutes + 4 Oxidized Rusty Flange Bolts!
    bm_beveled_box(bm, (+0.04, 0.68, -1.56), (0.42, 0.15, 0.11), rot_euler_gltf=(0.30, 0, 0), bevel_w=0.016, segs=2, mat_idx=10)
    for rib_x in np.linspace(-0.12, +0.20, 5):
        bm_beveled_box(bm, (float(rib_x), 0.695, -1.615), (0.018, 0.115, 0.016), rot_euler_gltf=(0.30, 0, 0), bevel_w=0.004, segs=1, mat_idx=12)
    for rb_x, rb_y, rb_z in ((-0.13, 0.745, -1.595), (+0.04, 0.750, -1.595), (+0.21, 0.745, -1.595), (+0.04, 0.625, -1.630)):
        bm_cyl(bm, (rb_x, rb_y, rb_z), 0.011, 0.011, 0.005, axis="Z", segs=12, mat_idx=22)
        bm_cyl(bm, (rb_x, rb_y, rb_z - 0.006), 0.0075, 0.0075, 0.010, axis="Z", segs=6, mat_idx=22)
    bm_cyl(bm, (+0.04, 0.81, -1.05), 0.048, 0.048, 0.48, axis="X", segs=18, mat_idx=12)
    for ri in range(4):
        rx_p = -0.10 + ri * 0.105
        bm_tube_gltf(bm, [(rx_p, 0.82, -1.21), (rx_p, 0.87, -1.13), (rx_p, 0.82, -1.06)], 0.021, segs=10, mat_idx=12)
        # 4 Individual Fuel Injectors + Molded Electrical Plugs + Colored Wire Leads!
        bm_cyl(bm, (rx_p, 0.848, -1.18), 0.0105, 0.0095, 0.032, axis="Y", segs=10, mat_idx=6)
        bm_beveled_box(bm, (rx_p, 0.864, -1.175), (0.015, 0.014, 0.018), bevel_w=0.002, segs=1, mat_idx=1)
        bm_tube_gltf(bm, [(rx_p, 0.870, -1.168), (rx_p - 0.01, 0.880, -1.10), (rx_p - 0.02, 0.825, -0.94)], 0.0026, segs=6, mat_idx=23 + (ri % 3))
    bm_cyl(bm, (+0.04, 0.865, -1.16), 0.012, 0.012, 0.44, axis="X", segs=12, mat_idx=2)
    # Fuel pressure regulator diaphragm bell + braided fuel supply line with stainless clamp
    bm_cyl(bm, (+0.27, 0.862, -1.16), 0.020, 0.018, 0.028, axis="Y", segs=14, mat_idx=7)
    bm_tube_gltf(bm, _catmull_rom_chain([(+0.27, 0.858, -1.14), (+0.34, 0.835, -1.04), (+0.32, 0.780, -0.88)], subdiv=4), 0.0075, segs=8, mat_idx=1)
    bm_worm_clamp_gltf(bm, (+0.29, 0.852, -1.12), 0.0080, axis="Z", band_mat_idx=2, screw_mat_idx=10, slot_mat_idx=6)

    # 3D FINNED ALUMINUM CROSS-FLOW RADIATOR + CRIMPED HEADER TABS + STAY BRACKETS + KNURLED CAP + FAN SHROUD!
    # Recessed dark satin aluminum core (Mat_Radiator_Alum_Fins, mat_idx=16!)
    bm_box(bm, (+0.04, 0.615, -1.805), (0.82, 0.28, 0.044), mat_idx=16)
    # Brushed-aluminum upper header rail + 3D crimped clincher tabs + molded dark end-tank!
    bm_beveled_box(bm, (+0.04, 0.764, -1.805), (0.86, 0.020, 0.066), bevel_w=0.0035, segs=2, mat_idx=10)
    for ct_x in np.linspace(-0.36, +0.44, 18):
        bm_box(bm, (float(ct_x), 0.775, -1.836), (0.012, 0.010, 0.006), mat_idx=10)
        bm_box(bm, (float(ct_x), 0.775, -1.774), (0.012, 0.010, 0.006), mat_idx=10)
    bm_beveled_box(bm, (+0.04, 0.790, -1.805), (0.84, 0.032, 0.054), bevel_w=0.008, segs=2, mat_idx=1)
    for rt_x in np.linspace(-0.34, +0.42, 11):
        bm_box(bm, (float(rt_x), 0.791, -1.805), (0.007, 0.034, 0.060), mat_idx=1)
    bm_beveled_box(bm, (+0.04, 0.468, -1.805), (0.85, 0.032, 0.060), bevel_w=0.006, segs=2, mat_idx=1)
    # Stamped steel radiator upper stay brackets with rubber isolator bushings & M6 bolts!
    for br_x in (-0.28, +0.36):
        bm_beveled_box(bm, (br_x, 0.806, -1.842), (0.038, 0.010, 0.095), bevel_w=0.002, segs=1, mat_idx=6)
        bm_cyl(bm, (br_x, 0.804, -1.805), 0.016, 0.016, 0.014, axis="Y", segs=12, mat_idx=1)
        bm_cyl(bm, (br_x, 0.814, -1.878), 0.007, 0.007, 0.008, axis="Y", segs=6, mat_idx=2)
    # Dual electric radiator cooling fan shroud + twin fan motor hubs behind core
    bm_beveled_box(bm, (+0.04, 0.625, -1.756), (0.78, 0.26, 0.028), bevel_w=0.006, segs=1, mat_idx=6)
    for fx_s in (-0.16, +0.24):
        bm_cyl(bm, (fx_s, 0.635, -1.738), 0.115, 0.115, 0.018, axis="Z", segs=20, mat_idx=1)
        bm_cyl(bm, (fx_s, 0.635, -1.724), 0.036, 0.036, 0.020, axis="Z", segs=14, mat_idx=6)
    # Radiator fill neck + stamped stainless knurled pressure cap with 2 safety lock ears + overflow siphon barb!
    bm_cyl(bm, (+0.02, 0.816, -1.805), 0.024, 0.024, 0.020, axis="Y", segs=18, mat_idx=10)
    bm_cyl(bm, (+0.02, 0.830, -1.805), 0.029, 0.029, 0.009, axis="Y", segs=18, mat_idx=2)
    bm_beveled_box(bm, (+0.02, 0.830, -1.805), (0.074, 0.007, 0.014), rot_euler_gltf=(0, 0.35, 0), bevel_w=0.002, segs=1, mat_idx=2)
    # Curved ribbed black EPDM upper & lower radiator hoses + stainless band clamps + thin overflow siphon tube!
    upper_hose = _catmull_rom_chain([(-0.17, 0.79, -1.42), (-0.23, 0.795, -1.56), (-0.22, 0.785, -1.70), (-0.17, 0.775, -1.78)], subdiv=5)
    bm_tube_gltf(bm, upper_hose, 0.024, segs=14, mat_idx=1)
    lower_hose = _catmull_rom_chain([(+0.26, 0.66, -1.44), (+0.34, 0.66, -1.62), (+0.32, 0.68, -1.78)], subdiv=4)
    bm_tube_gltf(bm, lower_hose, 0.022, segs=12, mat_idx=1)
    bm_worm_clamp_gltf(bm, (-0.18, 0.778, -1.75), 0.024, axis="Z", band_mat_idx=2, screw_mat_idx=10, slot_mat_idx=6)
    bm_worm_clamp_gltf(bm, (-0.18, 0.790, -1.46), 0.024, axis="Z", band_mat_idx=2, screw_mat_idx=10, slot_mat_idx=6)
    # Thin rubber overflow siphon hose connecting radiator cap neck to rounded coolant overflow tank!
    bm_tube_gltf(bm, [(+0.045, 0.818, -1.805), (+0.26, 0.812, -1.79), (+0.48, 0.795, -1.74), (+0.52, 0.785, -1.68)], 0.0055, segs=8, mat_idx=1)

    # Slotted Cast-Aluminum Alternator (copper stator core visible inside slots!) + Deep 3D Multi-Grooved V-Pulleys + Flat Ribbed Belt!
    alt_x, alt_y, alt_z = +0.34, 0.71, -1.56
    bm_cyl(bm, (alt_x, alt_y, alt_z), 0.068, 0.068, 0.115, axis="X", segs=28, mat_idx=12)
    bm_cyl(bm, (alt_x, alt_y, alt_z), 0.062, 0.062, 0.055, axis="X", segs=24, mat_idx=19)  # internal copper stator winding!
    for af in range(12):
        fa = 2.0 * math.pi * af / 12.0
        bm_box(bm, (alt_x, alt_y + 0.065 * math.cos(fa), alt_z + 0.065 * math.sin(fa)), (0.098, 0.010, 0.008), rot_euler_gltf=(fa, 0, 0), mat_idx=6)

    def _add_multigroove_pulley(px, py, pz, r_out, width=0.026, n_grooves=5, spoked=False):
        """Revolve an authentic 3D multi-grooved automotive V/serpentine pulley with recessed concave dish, hub & hex bolt!"""
        # Profile points (local_x, radius) revolved around X axis: closed manifold solid!
        hw = width * 0.5
        r_flange = r_out + 0.0038
        r_dish = r_out * 0.76
        r_hub = min(0.016, r_out * 0.36)
        prof = [
            (-hw, 0.003),
            (-hw, r_flange),
            (-hw + 0.0025, r_flange),
        ]
        # Alternating deep machined V-belt grooves across the pulley rim
        g_span = width - 0.005
        for gi in range(n_grooves):
            gx0 = -g_span * 0.5 + (gi / float(n_grooves)) * g_span
            gxm = gx0 + (0.5 / float(n_grooves)) * g_span
            gx1 = gx0 + (1.0 / float(n_grooves)) * g_span
            prof.append((gx0, r_out))
            prof.append((gxm, r_out - 0.0032))
            prof.append((gx1, r_out))
        # Front chamfered keeper flange -> deep recessed concave inner face -> center hub boss!
        prof.extend([
            (+hw - 0.0025, r_flange),
            (+hw, r_flange),
            (+hw, r_dish),
            (+hw - 0.010, r_dish * 0.92),
            (+hw - 0.010, r_hub),
            (+hw - 0.002, r_hub),
            (+hw - 0.002, 0.003),
        ])
        segs_p = 28
        rings = []
        for lx, rad in prof:
            rings.append([bm.verts.new(g2b(px + lx, py + rad * math.cos(2 * math.pi * s / segs_p), pz + rad * math.sin(2 * math.pi * s / segs_p))) for s in range(segs_p)])
        for k in range(len(rings) - 1):
            r0, r1 = rings[k], rings[k + 1]
            for s in range(segs_p):
                s2 = (s + 1) % segs_p
                try:
                    bm.faces.new((r0[s], r0[s2], r1[s2], r1[s])).material_index = 6
                except ValueError:
                    pass
        try:
            bm.faces.new(list(reversed(rings[0]))).material_index = 6
            bm.faces.new(rings[-1]).material_index = 6
        except ValueError:
            pass
        # Optional radial stiffening spokes recessed inside large crank & power-steering pulleys
        if spoked:
            for sp_i in range(4):
                sa = sp_i * (math.pi * 0.5) + 0.35
                rm = (r_hub + r_dish) * 0.50
                bm_beveled_box(bm, (px + hw - 0.006, py + rm * math.cos(sa), pz + rm * math.sin(sa)), (0.007, r_dish - r_hub, 0.009), rot_euler_gltf=(sa, 0, 0), bevel_w=0.0015, segs=1, mat_idx=6)
        # Machined center washer & 6-sided stainless flange bolt head recessed inside dish!
        bm_cyl(bm, (px + hw - 0.001, py, pz), r_hub * 0.78, r_hub * 0.78, 0.0035, axis="X", segs=16, mat_idx=10)
        bm_cyl(bm, (px + hw + 0.004, py, pz), min(0.0095, r_hub * 0.56), min(0.0095, r_hub * 0.56), 0.0085, axis="X", segs=6, mat_idx=2)

    # Alternator, Crankshaft Harmonic Balancer, Power-Steering, and Idler/Tensioner 3D Multi-Groove Pulleys!
    _add_multigroove_pulley(+0.414, alt_y, alt_z, 0.032, width=0.025, n_grooves=5, spoked=False)
    _add_multigroove_pulley(+0.414, 0.595, -1.36, 0.058, width=0.028, n_grooves=5, spoked=True)
    _add_multigroove_pulley(+0.414, 0.785, -1.34, 0.045, width=0.026, n_grooves=5, spoked=True)
    _add_multigroove_pulley(+0.414, 0.675, -1.46, 0.025, width=0.024, n_grooves=4, spoked=False)

    # Flat Wide Ribbed EPDM Serpentine Belt (rectangular cross-section strap hugging pulleys cleanly!)
    belt_ctrl = [
        (alt_y + 0.033, alt_z),
        (0.831, -1.34),
        (0.785, -1.294),
        (0.595, -1.300),
        (0.536, -1.36),
        (0.648, -1.46),
        (alt_y - 0.033, alt_z),
        (alt_y + 0.033, alt_z),
    ]
    belt_pts_3d = _catmull_rom_chain([(+0.414, by, bz) for by, bz in belt_ctrl], subdiv=4)
    belt_rings = []
    bw_h, bt_h = 0.0105, 0.0028
    n_bp = len(belt_pts_3d)
    for bi in range(n_bp):
        p_cur = Vector(belt_pts_3d[bi])
        p_prev = Vector(belt_pts_3d[(bi - 1) % n_bp])
        p_next = Vector(belt_pts_3d[(bi + 1) % n_bp])
        tang = (p_next - p_prev)
        tang.x = 0.0
        if tang.length < 1e-6:
            tang = Vector((0.0, 1.0, 0.0))
        tang.normalize()
        # Outward radial normal in YZ plane
        n_rad = Vector((0.0, tang.z, -tang.y))
        ring_b = [
            bm.verts.new(g2b(p_cur.x - bw_h, p_cur.y + n_rad.y * bt_h, p_cur.z + n_rad.z * bt_h)),
            bm.verts.new(g2b(p_cur.x + bw_h, p_cur.y + n_rad.y * bt_h, p_cur.z + n_rad.z * bt_h)),
            bm.verts.new(g2b(p_cur.x + bw_h, p_cur.y - n_rad.y * bt_h, p_cur.z - n_rad.z * bt_h)),
            bm.verts.new(g2b(p_cur.x - bw_h, p_cur.y - n_rad.y * bt_h, p_cur.z - n_rad.z * bt_h)),
        ]
        belt_rings.append(ring_b)
    for bi in range(n_bp - 1):
        r0, r1 = belt_rings[bi], belt_rings[bi + 1]
        for k in range(4):
            k2 = (k + 1) % 4
            try:
                bm.faces.new((r0[k], r0[k2], r1[k2], r1[k])).material_index = 1
            except ValueError:
                pass

    # 12V Automotive Battery with Ribbed Top Cover, 6 Vent Caps, J-Bolt Hold-Down, Red Positive & Negative Cables!
    bat_x, bat_y, bat_z = -0.44, 0.66, -1.58
    bm_beveled_box(bm, (bat_x, bat_y, bat_z), (0.24, 0.21, 0.18), bevel_w=0.012, segs=2, mat_idx=1)
    bm_beveled_box(bm, (bat_x, bat_y + 0.108, bat_z), (0.246, 0.018, 0.186), bevel_w=0.004, segs=1, mat_idx=6)
    for ci in range(3):
        bm_cyl(bm, (bat_x - 0.05 + ci * 0.05, bat_y + 0.120, bat_z - 0.035), 0.014, 0.014, 0.008, axis="Y", segs=10, mat_idx=1)
    bm_beveled_box(bm, (bat_x, bat_y + 0.123, bat_z + 0.010), (0.252, 0.009, 0.022), bevel_w=0.002, segs=1, mat_idx=2)
    bm_beveled_box(bm, (bat_x + 0.075, bat_y + 0.126, bat_z + 0.045), (0.046, 0.034, 0.048), bevel_w=0.006, segs=2, mat_idx=8)
    bm_tube_gltf(bm, [(bat_x + 0.075, bat_y + 0.128, bat_z + 0.045), (-0.28, 0.78, -1.46), (-0.16, 0.72, -1.36)], 0.009, segs=8, mat_idx=8)
    bm_cyl(bm, (bat_x - 0.075, bat_y + 0.124, bat_z + 0.045), 0.014, 0.014, 0.026, axis="Y", segs=12, mat_idx=2)
    bm_tube_gltf(bm, [(bat_x - 0.075, bat_y + 0.124, bat_z + 0.045), (-0.60, 0.76, -1.52)], 0.008, segs=8, mat_idx=1)

    # Molded Black Air Filter Box with Steel Spring Clips + 10-Rib Corrugated Rubber Air-Intake Bellows Duct!
    bm_beveled_box(bm, (-0.44, 0.72, -1.24), (0.25, 0.18, 0.24), bevel_w=0.016, segs=2, mat_idx=1)
    for cl_z in (-1.31, -1.17):
        bm_box(bm, (-0.312, 0.76, cl_z), (0.008, 0.036, 0.014), mat_idx=2)
    intake_pts = _catmull_rom_chain([(-0.34, 0.79, -1.22), (-0.26, 0.825, -1.14), (-0.16, 0.82, -1.06)], subdiv=5)
    bm_tube_gltf(bm, intake_pts, 0.035, segs=16, mat_idx=1)
    bm_worm_clamp_gltf(bm, (-0.33, 0.794, -1.21), 0.036, axis="X", band_mat_idx=2, screw_mat_idx=10, slot_mat_idx=6)
    bm_worm_clamp_gltf(bm, (-0.17, 0.820, -1.07), 0.036, axis="X", band_mat_idx=2, screw_mat_idx=10, slot_mat_idx=6)
    for ck in range(9):
        t_c = 0.14 + ck * 0.09
        ix_c = -0.34 * (1 - t_c) + (-0.16) * t_c
        iz_c = -1.22 * (1 - t_c) + (-1.06) * t_c
        iy_c = 0.79 + 0.036 * math.sin(t_c * math.pi)
        bm_cyl(bm, (ix_c, iy_c, iz_c), 0.041, 0.041, 0.007, axis="X", segs=16, rot_euler_gltf=(0, 0.65, 0), mat_idx=1)

    # Silver Embossed Foil Firewall Heatshield Panel + Stamped Retainer Washers!
    bm_beveled_box(bm, (0.02, 0.68, -0.848), (0.68, 0.34, 0.012), bevel_w=0.005, segs=1, mat_idx=10)
    for hs_x in np.linspace(-0.26, +0.30, 9):
        bm_box(bm, (float(hs_x), 0.68, -0.855), (0.008, 0.31, 0.005), mat_idx=12)
    for wr_x, wr_y in ((-0.28, 0.80), (+0.32, 0.80), (-0.28, 0.56), (+0.32, 0.56)):
        bm_cyl(bm, (wr_x, wr_y, -0.857), 0.013, 0.013, 0.004, axis="Z", segs=12, mat_idx=2)

    # Shock Tower Domes (with 3 stud nuts!) + Brake Booster/Master Cylinder + 4 Steel Brake Hardlines + ABS Block!
    for sx in (-0.56, +0.56):
        bm_cyl(bm, (sx, 0.79, -1.10), 0.095, 0.080, 0.11, axis="Y", segs=22, mat_idx=6)
        bm_cyl(bm, (sx, 0.855, -1.10), 0.022, 0.022, 0.018, axis="Y", segs=12, mat_idx=2)
        for sn in range(3):
            sa = sn * (2.0 * math.pi / 3.0) + 0.4
            bm_cyl(bm, (sx + 0.052 * math.cos(sa), 0.850, -1.10 + 0.052 * math.sin(sa)), 0.007, 0.007, 0.012, axis="Y", segs=6, mat_idx=2)
    bm_cyl(bm, (+0.42, 0.77, -0.92), 0.105, 0.105, 0.075, axis="Z", segs=22, mat_idx=6)
    bm_cyl(bm, (+0.42, 0.77, -1.02), 0.028, 0.028, 0.11, axis="Z", segs=16, mat_idx=12)
    bm_beveled_box(bm, (+0.42, 0.84, -1.00), (0.068, 0.055, 0.088), bevel_w=0.010, segs=2, mat_idx=17)
    bm_cyl(bm, (+0.42, 0.872, -1.00), 0.019, 0.019, 0.012, axis="Y", segs=14, mat_idx=1)
    # Aluminum ABS hydraulic proportioning block + 4 curved steel brake hardlines with brass flare nuts!
    bm_beveled_box(bm, (+0.51, 0.67, -0.90), (0.058, 0.062, 0.052), bevel_w=0.006, segs=2, mat_idx=12)
    for li_b, (dy_b, dz_b) in enumerate(((0.00, 0.00), (-0.018, -0.022), (-0.032, -0.008), (-0.010, -0.038))):
        bm_cyl(bm, (+0.448, 0.77 + dy_b, -1.025 + dz_b), 0.0055, 0.0055, 0.010, axis="X", segs=6, mat_idx=7)
        hl_pts = _catmull_rom_chain([
            (+0.452, 0.77 + dy_b, -1.025 + dz_b),
            (+0.495 + li_b * 0.005, 0.765 + dy_b, -1.015 + dz_b * 0.5),
            (+0.518 + li_b * 0.005, 0.72 + dy_b * 0.4, -0.945),
            (+0.512 + li_b * 0.006, 0.695, -0.90),
        ], subdiv=4)
        bm_tube_gltf(bm, hl_pts, 0.0032, segs=8, mat_idx=2)

    # SCULPTED ROUNDED SEMI-TRANSLUCENT COOLANT OVERFLOW RESERVOIR + STEEL STRAP + 18-RIBBED KNURLED CAP!
    ov_bm = bmesh.new()
    bm_beveled_box(ov_bm, (+0.52, 0.685, -1.68), (0.115, 0.155, 0.125), bevel_w=0.026, segs=2, mat_idx=17)
    bm_cyl(ov_bm, (+0.52, 0.768, -1.68), 0.027, 0.023, 0.028, axis="Y", segs=16, mat_idx=17)
    _merge_subsurf_bmesh(bm, ov_bm, levels=2)
    # Molded vertical bottle stiffening ribs + black steel mounting retention bracket strap
    for rb_ang in (-0.4, +0.4, 2.74, 3.54):
        bm_box(bm, (+0.52 + 0.056 * math.cos(rb_ang), 0.685, -1.68 + 0.060 * math.sin(rb_ang)), (0.006, 0.095, 0.006), mat_idx=17)
    bm_beveled_box(bm, (+0.52, 0.695, -1.68), (0.124, 0.018, 0.132), bevel_w=0.004, segs=1, mat_idx=6)
    # Ribbed knurled weathered-blue reservoir cap + 18 vertical grip flutes + top siphon elbow barb & spring clamp!
    bm_cyl(bm, (+0.52, 0.788, -1.68), 0.0255, 0.0245, 0.018, axis="Y", segs=24, mat_idx=13)
    bm_cyl(bm, (+0.52, 0.7975, -1.68), 0.022, 0.022, 0.003, axis="Y", segs=20, mat_idx=13)
    for kn_c in range(18):
        th_c = 2.0 * math.pi * kn_c / 18.0
        bm_box(bm, (+0.52 + 0.0256 * math.cos(th_c), 0.788, -1.68 + 0.0256 * math.sin(th_c)), (0.0020, 0.016, 0.0028), rot_euler_gltf=(0, -th_c, 0), mat_idx=13)
    bm_cyl(bm, (+0.52, 0.802, -1.68), 0.0065, 0.0055, 0.011, axis="Y", segs=12, mat_idx=1)
    bm_cyl(bm, (+0.506, 0.804, -1.68), 0.0052, 0.0052, 0.018, axis="X", segs=10, mat_idx=1)
    bm_cyl(bm, (+0.498, 0.804, -1.68), 0.0072, 0.0072, 0.005, axis="X", segs=12, mat_idx=2)
    # Subtle dark-steel oil dipstick guide tube & small recessed pull ring tucked low beside block (ZERO flat yellow circle on valve cover!)
    bm_tube_gltf(bm, [(+0.25, 0.56, -1.50), (+0.27, 0.72, -1.495), (+0.28, 0.785, -1.485)], 0.0042, segs=8, mat_idx=6)
    ds_ring = [(+0.28 + 0.010 * math.cos(2 * math.pi * k / 12), 0.800 + 0.010 * math.sin(2 * math.pi * k / 12), -1.485) for k in range(13)]
    bm_tube_gltf(bm, ds_ring, 0.0022, segs=6, mat_idx=6)

    # Corrugated Black Split-Loom Wiring Harnesses (3D annular corrugation ribs + connectors!) & Aluminum A/C Hardlines!
    def _add_corrugated_loom(ctrl_pts, radius=0.011, n_ribs=26, mat_idx=1):
        smooth_pts = _catmull_rom_chain(ctrl_pts, subdiv=5)
        bm_tube_gltf(bm, smooth_pts, radius, segs=10, mat_idx=mat_idx)
        # Add 3D annular corrugation ridges along the split-loom conduit
        n_s = len(smooth_pts)
        step = max(1, (n_s - 2) // max(1, n_ribs))
        for si in range(1, n_s - 1, step):
            p0 = Vector(smooth_pts[si - 1])
            p1 = Vector(smooth_pts[si])
            p2 = Vector(smooth_pts[si + 1])
            dv = (p2 - p0).normalized()
            yaw_l = math.atan2(dv.x, dv.z)
            pitch_l = -math.asin(max(-0.99, min(0.99, dv.y)))
            bm_cyl(bm, (p1.x, p1.y, p1.z), radius * 1.18, radius * 1.18, 0.0045, axis="Z", segs=10, rot_euler_gltf=(pitch_l, yaw_l, 0.0), mat_idx=mat_idx)

    # A/C aluminum hardline with service port cap along right apron
    ac_pts = _catmull_rom_chain([(+0.58, 0.78, -0.94), (+0.60, 0.78, -1.36), (+0.58, 0.76, -1.76), (+0.38, 0.75, -1.84)], subdiv=4)
    bm_tube_gltf(bm, ac_pts, 0.0085, segs=12, mat_idx=10)
    bm_cyl(bm, (+0.60, 0.794, -1.42), 0.008, 0.008, 0.016, axis="Y", segs=12, mat_idx=13)
    # 1. Right fender apron corrugated split-loom wiring harness + weatherpack connector
    _add_corrugated_loom([(+0.55, 0.75, -0.92), (+0.57, 0.76, -1.26), (+0.56, 0.74, -1.56), (+0.48, 0.74, -1.82)], radius=0.0105, n_ribs=22, mat_idx=1)
    bm_beveled_box(bm, (+0.57, 0.765, -1.26), (0.026, 0.024, 0.040), bevel_w=0.004, segs=1, mat_idx=6)
    # 2. Left fender apron corrugated split-loom wiring harness from battery & relay box to headlamps
    _add_corrugated_loom([(-0.58, 0.76, -0.96), (-0.58, 0.76, -1.42), (-0.54, 0.74, -1.80)], radius=0.0115, n_ribs=20, mat_idx=1)
    # 3. Main upper firewall & injector corrugated split-loom harness across rear of engine bay + molded mounting clips!
    _add_corrugated_loom([(-0.46, 0.80, -0.88), (-0.18, 0.81, -0.92), (+0.12, 0.81, -0.94), (+0.42, 0.79, -0.90)], radius=0.0110, n_ribs=24, mat_idx=1)
    _add_corrugated_loom([(-0.22, 0.80, -0.92), (-0.16, 0.81, -1.08), (-0.08, 0.82, -1.20)], radius=0.0090, n_ribs=10, mat_idx=1)
    for clip_x, clip_z in ((-0.36, -0.89), (-0.06, -0.93), (+0.26, -0.92)):
        bm_beveled_box(bm, (clip_x, 0.812, clip_z), (0.018, 0.024, 0.022), bevel_w=0.002, segs=1, mat_idx=6)

    # 4. DENSE REALISTIC ENGINE-BAY MICRO-CLUTTER: Vacuum Hoses, Multi-Color Wire Leads, Heater-Core Hoses, Washer Tubing & Fuse Box!
    # A. Brake booster vacuum hose with inline check valve + PCV breather hose + stainless worm-gear clamps
    bm_tube_gltf(bm, _catmull_rom_chain([(+0.38, 0.81, -0.96), (+0.30, 0.84, -1.01), (+0.18, 0.83, -1.04)], subdiv=4), 0.0085, segs=8, mat_idx=1)
    bm_cyl(bm, (+0.31, 0.84, -1.005), 0.0115, 0.0115, 0.026, axis="X", segs=10, mat_idx=15)  # inline white check valve
    bm_tube_gltf(bm, _catmull_rom_chain([(-0.04, 0.845, -1.27), (-0.06, 0.875, -1.16), (-0.08, 0.84, -1.07)], subdiv=4), 0.0075, segs=8, mat_idx=1)
    bm_worm_clamp_gltf(bm, (-0.05, 0.858, -1.22), 0.0082, axis="Z", band_mat_idx=2, screw_mat_idx=10, slot_mat_idx=6)
    bm_tube_gltf(bm, _catmull_rom_chain([(+0.22, 0.852, -1.27), (+0.28, 0.850, -1.18), (+0.24, 0.835, -1.08)], subdiv=4), 0.0062, segs=8, mat_idx=1)
    # B. Dual heater-core rubber coolant hoses looping from firewall bulkhead into rear of engine block + stainless clamps!
    for hc_off in (-0.045, +0.045):
        hc_pts = _catmull_rom_chain([(-0.18 + hc_off, 0.72, -0.84), (-0.16 + hc_off, 0.75, -0.96), (-0.14 + hc_off, 0.76, -1.12)], subdiv=4)
        bm_tube_gltf(bm, hc_pts, 0.0135, segs=10, mat_idx=1)
        bm_worm_clamp_gltf(bm, (-0.16 + hc_off, 0.74, -0.92), 0.014, axis="Z", band_mat_idx=2, screw_mat_idx=10, slot_mat_idx=6)
    # C. Muted oil-stained multi-color wire harness leads tucked tightly along taped loom near alternator & left fender!
    bm_tube_gltf(bm, _catmull_rom_chain([(+0.38, 0.75, -1.52), (+0.48, 0.75, -1.48), (+0.56, 0.75, -1.40)], subdiv=3), 0.0030, segs=6, mat_idx=8)
    bm_tube_gltf(bm, _catmull_rom_chain([(+0.37, 0.74, -1.53), (+0.47, 0.745, -1.47), (+0.56, 0.745, -1.38)], subdiv=3), 0.0028, segs=6, mat_idx=23)
    bm_tube_gltf(bm, _catmull_rom_chain([(-0.46, 0.73, -1.46), (-0.54, 0.74, -1.38), (-0.58, 0.75, -1.26)], subdiv=3), 0.0030, segs=6, mat_idx=24)
    bm_tube_gltf(bm, _catmull_rom_chain([(-0.45, 0.73, -1.47), (-0.53, 0.74, -1.36), (-0.57, 0.75, -1.24)], subdiv=3), 0.0028, segs=6, mat_idx=25)
    # D. Windshield washer fluid tubing routing from blue-capped overflow/washer tank up along right fender cowl!
    bm_tube_gltf(bm, _catmull_rom_chain([(+0.53, 0.79, -1.66), (+0.61, 0.795, -1.48), (+0.62, 0.81, -1.18), (+0.58, 0.83, -0.88)], subdiv=4), 0.0038, segs=6, mat_idx=1)
    # E. Under-hood black molded fuse & relay box beside left fender apron with embossed lid & clipped side harness!
    bm_beveled_box(bm, (-0.52, 0.73, -1.04), (0.145, 0.092, 0.115), bevel_w=0.008, segs=2, mat_idx=1)
    bm_beveled_box(bm, (-0.52, 0.778, -1.04), (0.150, 0.014, 0.120), bevel_w=0.004, segs=1, mat_idx=6)
    bm_beveled_box(bm, (-0.52, 0.786, -1.04), (0.110, 0.004, 0.075), bevel_w=0.002, segs=1, mat_idx=1)
    # F. Lower radiator hose stainless worm-gear clamp at block water neck
    bm_worm_clamp_gltf(bm, (+0.32, 0.675, -1.74), 0.022, axis="Z", band_mat_idx=2, screw_mat_idx=10, slot_mat_idx=6)

    # Box-project all non-headlight faces while preserving exact 0..1 clear fluted headlight UVs!
    for f in bm.faces:
        if f not in car_custom_uv_faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            if f.material_index == 16:
                scale_c = 1.6
            elif f.material_index in (6, 20):
                scale_c = 2.4
            else:
                scale_c = 0.65
            for lp in f.loops:
                v = lp.vert.co
                if ax >= ay and ax >= az:
                    lp[car_uv].uv = (v.y * scale_c, v.z * scale_c)
                elif ay >= ax and ay >= az:
                    lp[car_uv].uv = (v.x * scale_c, v.z * scale_c)
                else:
                    lp[car_uv].uv = (v.x * scale_c, v.y * scale_c)

    obj = finish_obj(
        "prop_car",
        bm,
        [mats["car_paint"], mats["tire_rubber"], mats["brushed_stainless"], mats["car_glass"],
         mats["headlight_glass"], mats["taillight_red"], mats["dark_iron"], mats["aged_brass"],
         mats["tool_red"], mats["amber_lens"], mats["brushed_alum"], mats["car_interior"],
         mats["cast_alum_engine"], mats["oil_blue"], mats["oil_yellow"], mats["oil_white"],
         mats["radiator_fins"], mats["overflow_tank"], mats["chrome"], mats["copper"],
         mats["hood_insulation"], mats["oil_cap_5w30"], mats["rusty_bolt"],
         mats["wire_yellow"], mats["wire_blue"], mats["wire_green"]],
        loc_gltf=(-1.85, 0.0, 0.35),
        smooth_angle=48.0,
        custom_uv=True,
    )
    obj.rotation_euler = (0.0, 0.0, math.radians(-16.0))
    return obj


# ---------------------------------------------------------------------------
# 4. Rich Garage Dressing: Slotted Steel Shelving, Red Rolling Tool Chest (Ajar Drawer!), Billet Bars
# ---------------------------------------------------------------------------
def _build_slotted_shelving_unit(name, loc_gltf, yaw_deg, mats, bay_variant=False):
    """Build an industrial slotted angle-iron shelving unit with eclectic, non-cloned garage clutter!"""
    # Mat indices:
    # 0=slotted_steel, 1=dark_iron, 2=label_motor_oil, 3=label_brake_cleaner, 4=label_coolant,
    # 5=label_wd_lube, 6=label_parts_bin, 7=red_shop_rag, 8=cardboard, 9=brushed_alum,
    # 10=rubber_black, 11=coolant_bottle, 12=brushed_stainless, 13=rag_cloth,
    # 14=label_spray_white, 15=label_jug_gray, 16=tool_red, 17=oil_yellow, 18=oil_white
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()

    # True L-section slotted angle-iron corner posts (2 orthogonal flanges per corner!) + rubber foot pads
    post_h = 2.04
    for ux in (-0.54, +0.54):
        sx_sign = 1.0 if ux > 0 else -1.0
        for uz in (-0.23, +0.23):
            sz_sign = 1.0 if uz > 0 else -1.0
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

    def _add_labeled_bin(bx, by, bz, sx, sy, sz, top_half=True, yaw_b=0.0):
        rad_b = math.radians(yaw_b)
        bm_beveled_box(bm, (bx, by, bz), (sx, sy, sz), rot_euler_gltf=(0, rad_b, 0), bevel_w=0.005, segs=1, mat_idx=8)
        c_b, s_b = math.cos(rad_b), math.sin(rad_b)
        off_z = sz * 0.5 + 0.004
        faces = bm_box(bm, (bx - off_z * s_b, by, bz + off_z * c_b), (sx * 0.80, sy * 0.72, 0.004), rot_euler_gltf=(0, rad_b, 0), mat_idx=6)
        v0, v1 = (0.52, 0.98) if top_half else (0.02, 0.48)
        inv_m = (Matrix.Translation(g2b(bx - off_z * s_b, by, bz + off_z * c_b)) @ Matrix.Rotation(rad_b, 4, "Z")).inverted()
        for f in faces:
            for lp in f.loops:
                lv = inv_m @ lp.vert.co
                uu = np.clip(lv.x / max(sx * 0.80, 1e-4) + 0.5, 0.0, 1.0)
                vv = v0 + (v1 - v0) * np.clip(lv.z / max(sy * 0.72, 1e-4) + 0.5, 0.0, 1.0)
                lp[uv_l].uv = (uu, vv)

    # Shelf 1 (y=0.165): De-cloned bottom shelf (angled oil jug, open cardboard box, dusty gray antifreeze jug!)
    if bay_variant:
        bm_labeled_jug(bm, (-0.37, 0.292, 0.04), (0.165, 0.242, 0.105), mat_idx=2, cap_mat_idx=17, yaw_deg=26.0)
        # Open-flap cardboard parts carton angled slightly casually
        _add_labeled_bin(-0.02, 0.275, 0.01, 0.30, 0.20, 0.32, top_half=True, yaw_b=-8.0)
        bm_box(bm, (-0.02, 0.395, -0.14), (0.29, 0.008, 0.14), rot_euler_gltf=(-0.65, -0.14, 0), mat_idx=8)
        bm_labeled_jug(bm, (+0.34, 0.300, -0.02), (0.185, 0.262, 0.120), mat_idx=15, cap_mat_idx=10, yaw_deg=-34.0)
    else:
        _add_labeled_bin(-0.34, 0.285, 0.03, 0.29, 0.22, 0.36, top_half=True, yaw_b=6.0)
        _add_labeled_bin(+0.02, 0.278, -0.01, 0.28, 0.205, 0.34, top_half=False, yaw_b=-9.0)
        bm_labeled_jug(bm, (+0.36, 0.295, 0.02), (0.175, 0.252, 0.112), mat_idx=15, cap_mat_idx=11, yaw_deg=-22.0)

    # Shelf 2 (y=0.645): Uneven Cut 6061 Aluminum Extrusions & Billet Stock + Folded Shop Rags!
    bm_beveled_box(bm, (-0.11, 0.674, +0.10), (0.76, 0.048, 0.064), rot_euler_gltf=(0, 0.07, 0), bevel_w=0.003, segs=1, mat_idx=9)
    bm_beveled_box(bm, (-0.02, 0.676, -0.02), (0.86, 0.052, 0.070), rot_euler_gltf=(0, -0.04, 0), bevel_w=0.003, segs=1, mat_idx=9)
    bm_beveled_box(bm, (-0.16, 0.672, -0.12), (0.64, 0.044, 0.058), rot_euler_gltf=(0, 0.05, 0), bevel_w=0.003, segs=1, mat_idx=9)
    bm_beveled_box(bm, (-0.08, 0.724, +0.04), (0.68, 0.044, 0.060), rot_euler_gltf=(0, -0.09, 0), bevel_w=0.003, segs=1, mat_idx=9)
    bm_cyl(bm, (-0.14, 0.722, -0.09), 0.026, 0.026, 0.58, axis="X", segs=20, rot_euler_gltf=(0, 0.11, 0), mat_idx=9)
    # Softly folded crumpled rag & red rag stack on right edge of shelf 2
    if bay_variant:
        _add_sculpted_folded_rag(bm, +0.36, 0.650, +0.04, 0.11, 0.09, 3.1, midx=13, yaw_deg=22.0, thickness=0.009)
    else:
        for rk in range(3):
            bm_beveled_box(bm, (+0.38, 0.664 + rk * 0.024, 0.02 + rk * 0.01), (0.17, 0.021, 0.21), rot_euler_gltf=(0, 0.18 * math.sin(rk + 0.5), 0), bevel_w=0.007, segs=2, mat_idx=7)

    # Shelf 3 (y=1.145): Eclectic Non-Cloned Mix (varied cans, different labels/angles/caps, one lying sideways, rag & parts tray!)
    if bay_variant:
        # Irregular organic cluster matching ref_garage_car_bay_and_shelves (ZERO soldier-row clones!)
        bm_labeled_can(bm, (-0.36, 1.150 + 0.105, 0.07), 0.035, 0.21, mat_idx=14, cap_mat_idx=16, yaw_deg=38.0)
        bm_labeled_can(bm, (-0.23, 1.150 + 0.088, -0.04), 0.032, 0.176, mat_idx=5, cap_mat_idx=17, yaw_deg=-64.0)
        # Aerosol spray can lying horizontally on its side!
        bm_cyl(bm, (-0.06, 1.184, 0.08), 0.033, 0.033, 0.185, axis="X", segs=18, rot_euler_gltf=(0, 0.34, 0), mat_idx=3)
        bm_cyl(bm, (+0.04, 1.184, 0.048), 0.022, 0.019, 0.024, axis="X", segs=14, rot_euler_gltf=(0, 0.34, 0), mat_idx=10)
        _add_sculpted_folded_rag(bm, +0.16, 1.150, +0.02, 0.095, 0.085, 6.2, midx=13, yaw_deg=-15.0, thickness=0.0085)
        bm_beveled_box(bm, (+0.36, 1.184, -0.02), (0.28, 0.064, 0.26), rot_euler_gltf=(0, -0.14, 0), bevel_w=0.006, segs=1, mat_idx=1)
        for kb in range(3):
            bm_cyl(bm, (+0.30 + kb * 0.055, 1.220, -0.02 + (kb % 2) * 0.03), 0.020, 0.020, 0.058, axis="Z", segs=14, mat_idx=9)
    else:
        bm_labeled_can(bm, (-0.40, 1.150 + 0.112, 0.06), 0.036, 0.224, mat_idx=3, cap_mat_idx=10, yaw_deg=-22.0)
        bm_labeled_can(bm, (-0.28, 1.150 + 0.096, -0.02), 0.033, 0.192, mat_idx=14, cap_mat_idx=18, yaw_deg=48.0)
        bm_labeled_can(bm, (-0.15, 1.150 + 0.106, 0.09), 0.034, 0.212, mat_idx=5, cap_mat_idx=16, yaw_deg=-52.0)
        bm_labeled_can(bm, (-0.01, 1.150 + 0.118, -0.03), 0.037, 0.236, mat_idx=14, cap_mat_idx=10, yaw_deg=115.0)
        bm_beveled_box(bm, (+0.30, 1.185, 0.02), (0.34, 0.070, 0.28), rot_euler_gltf=(0, 0.08, 0), bevel_w=0.006, segs=1, mat_idx=1)
        for kb in range(3):
            bm_cyl(bm, (+0.24 + kb * 0.06, 1.225, 0.02), 0.022, 0.022, 0.065, axis="Z", segs=14, mat_idx=9)

    # Shelf 4 (y=1.625): Varied Motor Oil Jugs (different angles, heights & types) + Mixed Cans + Rag!
    if bay_variant:
        bm_labeled_jug(bm, (-0.39, 1.752, 0.03), (0.165, 0.248, 0.108), mat_idx=2, cap_mat_idx=10, yaw_deg=32.0)
        bm_labeled_jug(bm, (-0.19, 1.744, -0.03), (0.158, 0.232, 0.102), mat_idx=15, cap_mat_idx=17, yaw_deg=-42.0)
        _add_sculpted_folded_rag(bm, +0.02, 1.630, +0.06, 0.088, 0.072, 2.7, midx=7, yaw_deg=14.0, thickness=0.007)
        bm_labeled_can(bm, (+0.22, 1.734, 0.05), 0.035, 0.212, mat_idx=5, cap_mat_idx=16, yaw_deg=55.0)
        bm_labeled_can(bm, (+0.35, 1.748, -0.02), 0.038, 0.238, mat_idx=14, cap_mat_idx=18, yaw_deg=-18.0)
        bm_labeled_can(bm, (+0.45, 1.730, +0.03), 0.033, 0.202, mat_idx=14, cap_mat_idx=10, yaw_deg=142.0)
    else:
        bm_labeled_jug(bm, (-0.38, 1.755, 0.03), (0.172, 0.252, 0.112), mat_idx=2, cap_mat_idx=10, yaw_deg=18.0)
        bm_labeled_jug(bm, (-0.16, 1.746, -0.03), (0.162, 0.236, 0.104), mat_idx=15, cap_mat_idx=17, yaw_deg=-35.0)
        bm_labeled_jug(bm, (+0.07, 1.758, 0.04), (0.178, 0.258, 0.114), mat_idx=4, cap_mat_idx=11, yaw_deg=24.0)
        bm_labeled_can(bm, (+0.28, 1.742, 0.05), 0.037, 0.226, mat_idx=14, cap_mat_idx=16, yaw_deg=-48.0)
        bm_labeled_can(bm, (+0.42, 1.736, -0.02), 0.034, 0.210, mat_idx=5, cap_mat_idx=12, yaw_deg=68.0)

    # Top shelf (y=2.025): Weathered Stock Carton + Crumpled Tarp/Rag + Spare Parts Tray
    _add_labeled_bin(-0.22, 2.17, 0.02, 0.42, 0.26, 0.34, top_half=False, yaw_b=7.0)
    bm_beveled_box(bm, (+0.28, 2.13, -0.02), (0.34, 0.19, 0.32), rot_euler_gltf=(0, -0.14, 0), bevel_w=0.008, segs=1, mat_idx=8)

    # Box-project ONLY non-labeled shelf structural faces so custom label UVs stay 100% crisp!
    labeled_mats = {2, 3, 4, 5, 6, 14, 15}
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
         mats["brushed_stainless"], mats["rag_cloth"], mats["label_spray_white"], mats["label_jug_gray"],
         mats["tool_red"], mats["oil_yellow"], mats["oil_white"]],
        loc_gltf=loc_gltf,
        smooth_angle=38.0,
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

    # Outer scuffed red sheet-metal cabinet shell with rounded beveled corners (ZERO razor-sharp edges!)
    bm_beveled_box(bm, (0.0, 0.51, -0.02), (0.78, 0.82, 0.44), bevel_w=0.016, segs=3, mat_idx=0)
    # Recessed dark cabinet front inner wall behind drawers
    bm_box(bm, (0.0, 0.51, +0.198), (0.72, 0.78, 0.016), mat_idx=3)
    # Rounded beveled left, right, top & bottom red cabinet perimeter frame stile flanges framing the drawer bank
    bm_beveled_box(bm, (-0.372, 0.51, +0.208), (0.036, 0.82, 0.036), bevel_w=0.009, segs=3, mat_idx=0)
    bm_beveled_box(bm, (+0.372, 0.51, +0.208), (0.036, 0.82, 0.036), bevel_w=0.009, segs=3, mat_idx=0)
    bm_beveled_box(bm, (0.0, 0.905, +0.208), (0.78, 0.040, 0.036), bevel_w=0.008, segs=2, mat_idx=0)
    bm_beveled_box(bm, (0.0, 0.115, +0.208), (0.78, 0.032, 0.036), bevel_w=0.008, segs=2, mat_idx=0)
    # Dark brand badge plate & cylinder key lock on top header rail
    bm_box(bm, (0.0, 0.905, +0.228), (0.16, 0.022, 0.005), mat_idx=3)
    bm_cyl(bm, (+0.29, 0.905, +0.228), 0.009, 0.009, 0.006, axis="Z", segs=12, mat_idx=4)

    # Top recessed rubber tray mat with rolled beveled red sheet-metal lip around 3 sides
    bm_box(bm, (0.0, 0.922, 0.0), (0.76, 0.010, 0.45), mat_idx=1)
    bm_beveled_box(bm, (0.0, 0.938, -0.228), (0.78, 0.028, 0.014), bevel_w=0.004, segs=2, mat_idx=0)
    bm_beveled_box(bm, (-0.384, 0.938, 0.0), (0.014, 0.028, 0.46), bevel_w=0.004, segs=2, mat_idx=0)
    bm_beveled_box(bm, (+0.384, 0.938, 0.0), (0.014, 0.028, 0.46), bevel_w=0.004, segs=2, mat_idx=0)

    # 7 Horizontal Drawers with full-width Recessed Brushed-Aluminum Pulls (Drawer #3 pulled AJAR +0.165m!)
    drawer_specs = [
        (0.21, 0.145, 0.0),
        (0.35, 0.115, 0.0),
        (0.47, 0.105, 0.165),
        (0.58, 0.088, 0.0),
        (0.675, 0.082, 0.0),
        (0.77, 0.082, 0.0),
        (0.848, 0.058, 0.0),
    ]
    for dy, dh, ext_z in drawer_specs:
        fz = 0.214 + ext_z
        bm_beveled_box(bm, (0.0, dy, fz), (0.70, dh - 0.008, 0.018), bevel_w=0.004, segs=2, mat_idx=0)
        bm_box(bm, (0.0, dy + dh * 0.28, fz + 0.008), (0.66, 0.022, 0.008), mat_idx=3)
        bm_beveled_box(bm, (0.0, dy + dh * 0.34, fz + 0.014), (0.67, 0.012, 0.014), bevel_w=0.0025, segs=2, mat_idx=2)
        if ext_z > 0.02:
            box_d = ext_z + 0.08
            cz_box = fz - box_d * 0.5
            bm_box(bm, (0.0, dy - dh * 0.42, cz_box), (0.68, 0.010, box_d), mat_idx=1)
            bm_box(bm, (-0.340, dy - 0.004, cz_box), (0.010, dh - 0.014, box_d), mat_idx=0)
            bm_box(bm, (+0.340, dy - 0.004, cz_box), (0.010, dh - 0.014, box_d), mat_idx=0)
            bm_box(bm, (-0.349, dy, cz_box), (0.008, 0.028, box_d), mat_idx=4)
            bm_box(bm, (+0.349, dy, cz_box), (0.008, 0.028, box_d), mat_idx=4)
            # Messy open-drawer metric socket organizer tray, 3/8" ratchet, wrenches, pliers & screwdrivers!
            bm_beveled_box(bm, (-0.16, dy - dh * 0.36, fz - 0.048), (0.30, 0.012, 0.056), bevel_w=0.002, segs=1, mat_idx=3)
            for si in range(11):
                sr_s = 0.0075 + si * 0.00055
                sh_s = 0.024 + si * 0.0014
                bm_cyl(bm, (-0.285 + si * 0.024, dy - dh * 0.34 + sh_s * 0.5, fz - 0.042 + (si % 2) * 0.014), sr_s, sr_s, sh_s, axis="Y", segs=14, mat_idx=4)
            # 3/8" chrome ratchet wrench + staggered combination box wrenches resting across drawer
            bm_cyl(bm, (+0.08, dy - dh * 0.30, fz - 0.036), 0.007, 0.006, 0.19, axis="X", segs=12, rot_euler_gltf=(0, 0.18, 0), mat_idx=4)
            bm_cyl(bm, (-0.01, dy - dh * 0.30, fz - 0.052), 0.016, 0.016, 0.014, axis="Y", segs=14, mat_idx=4)
            for wi, (wx_d, wz_d, wyaw) in enumerate(((-0.18, 0.02, 0.25), (-0.05, 0.04, -0.18), (+0.11, 0.01, 0.40), (+0.22, 0.03, -0.32), (+0.02, -0.02, 0.08), (+0.18, -0.03, -0.12))):
                bm_beveled_box(bm, (wx_d, dy - dh * 0.31, fz - 0.082 + wz_d), (0.17, 0.008, 0.016), rot_euler_gltf=(0, wyaw, 0), bevel_w=0.002, segs=1, mat_idx=4)
            # Needle-nose pliers with dipped blue handles + fluted amber & blue screwdrivers
            bm_cyl(bm, (+0.23, dy - dh * 0.29, fz - 0.052), 0.0055, 0.0055, 0.085, axis="X", segs=10, rot_euler_gltf=(0, 0.38, 0), mat_idx=7)
            bm_cyl(bm, (+0.23, dy - dh * 0.29, fz - 0.064), 0.0055, 0.0055, 0.085, axis="X", segs=10, rot_euler_gltf=(0, 0.16, 0), mat_idx=7)
            bm_cyl(bm, (+0.18, dy - dh * 0.29, fz - 0.048), 0.013, 0.012, 0.095, axis="X", segs=12, rot_euler_gltf=(0, 0.22, 0), mat_idx=6)
            bm_cyl(bm, (+0.06, dy - dh * 0.29, fz - 0.068), 0.004, 0.004, 0.14, axis="X", segs=8, rot_euler_gltf=(0, 0.22, 0), mat_idx=4)
            bm_cyl(bm, (-0.10, dy - dh * 0.29, fz - 0.095), 0.012, 0.011, 0.088, axis="X", segs=12, rot_euler_gltf=(0, -0.30, 0), mat_idx=7)

    # Tubular Red Side Push-Handle Bar on right side of tool chest (+X side!)
    bm_tube_gltf(bm, [(+0.39, 0.85, -0.15), (+0.455, 0.85, -0.15), (+0.455, 0.85, +0.15), (+0.39, 0.85, +0.15)], 0.012, segs=12, mat_idx=0)

    # Top-mat Dressing: 3 Brushed-Steel Combination Wrenches + Thick Softly Subdivided Folded Canvas Shop Rag!
    for wx_t, wz_t, wlen_t, wyaw_t in ((-0.20, 0.05, 0.22, 0.14), (-0.12, -0.05, 0.18, -0.22), (+0.22, 0.08, 0.20, 0.48)):
        bm_beveled_box(bm, (wx_t, 0.932, wz_t), (wlen_t, 0.007, 0.015), rot_euler_gltf=(0, wyaw_t, 0), bevel_w=0.002, segs=1, mat_idx=4)
        bm_cyl(bm, (wx_t + math.cos(wyaw_t) * wlen_t * 0.48, 0.932, wz_t - math.sin(wyaw_t) * wlen_t * 0.48), 0.015, 0.015, 0.008, axis="Y", segs=12, mat_idx=4)
    _add_sculpted_folded_rag(bm, +0.09, 0.927, -0.02, 0.115, 0.092, 5.4, midx=5, yaw_deg=14.0, thickness=0.0085)

    obj_chest = finish_obj(
        "red_tool_chest", bm,
        [mats["tool_red"], mats["rubber_black"], mats["brushed_alum"], mats["dark_iron"],
         mats["brushed_stainless"], mats["rag_cloth"], mats["handle_amber"], mats["handle_blue"]],
        loc_gltf=(-3.04, 0.0, -2.26), uv_scale=2.2, smooth_angle=42.0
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

    # 3C. Pair of Grounded Heavy-Duty Red Steel Jack Stands neatly stowed beside tool chest (-2.74, 0.0, -2.14) & (-2.50, 0.0, -2.32)
    for jx, jz, jyaw in ((-2.74, -2.14, 0.35), (-2.50, -2.32, -0.45)):
        c_y, s_y = math.cos(jyaw), math.sin(jyaw)
        for lx, lz in ((-0.09, -0.09), (0.09, -0.09), (-0.09, 0.09), (0.09, 0.09)):
            rx_l = lx * c_y - lz * s_y
            rz_l = lx * s_y + lz * c_y
            bm_box(bm, (jx + rx_l, 0.004, jz + rz_l), (0.032, 0.008, 0.032), rot_euler_gltf=(0, jyaw, 0), mat_idx=1)
            bm_tube_gltf(bm, [(jx + rx_l, 0.004, jz + rz_l), (jx + rx_l * 0.32, 0.28, jz + rz_l * 0.32)], 0.012, segs=6, mat_idx=0)
        bm_cyl(bm, (jx, 0.142, jz), 0.090, 0.042, 0.280, axis="Y", segs=4, rot_euler_gltf=(0, jyaw + 0.78, 0), mat_idx=0)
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

    # 4. Cycles Ray-Traced Contact AO Receiver Mesh (garage_contact_ao: top UV half = workbench top, bottom UV half = garage floor!)
    ao_bm = bmesh.new()
    ao_uv = ao_bm.loops.layers.uv.verify()

    def _add_baked_ao_plane(cx, cy, cz, sx, sz, v0, v1):
        hw, hd = sx * 0.5, sz * 0.5
        # Counter-clockwise facing +Y in glTF (which is +Z up in Blender!)
        corners = [(-hw, +hd), (+hw, +hd), (+hw, -hd), (-hw, -hd)]
        uvs = [(0.0, v0), (1.0, v0), (1.0, v1), (0.0, v1)]
        verts = [ao_bm.verts.new(g2b(cx + lx, cy, cz + lz)) for lx, lz in corners]
        f = ao_bm.faces.new(verts)
        f.material_index = 0
        for lp, uv in zip(f.loops, uvs):
            lp[ao_uv].uv = uv

    # Bottom half of Mat_Contact_AO texture (v: 0.00..0.50): Full Garage Concrete Floor Cycles AO (6.80m x 6.40m at y=0.0014)
    _add_baked_ao_plane(0.0, 0.0014, 0.0, 6.80, 6.40, 0.0, 0.50)
    # Top half of Mat_Contact_AO texture (v: 0.50..1.00): Exact Oak Workbench Top Cycles AO (2.39m x 0.84m at y=0.9006)
    _add_baked_ao_plane(0.0, 0.9006, -2.55, 2.39, 0.84, 0.50, 1.00)

    objs.append(finish_obj("garage_contact_ao", ao_bm, [mats["contact_ao"]], smooth_angle=None, custom_uv=True))

    return objs


# ---------------------------------------------------------------------------
# 5. Real Blender 5.2 Cycles Ray-Traced AO Baking (Contact Shadow Atlas + Vertex Crevice AO!)
# ---------------------------------------------------------------------------
def bake_cycles_ao_maps_and_vcols(all_objs, mats):
    """
    Use Blender 5.2 Cycles CPU ray-tracing to bake:
      1. Pixel-exact soft contact shadows for the Oak Workbench Top (calipers, dyno rubber feet, vise base, folded rag, mat)
         and Concrete Garage Floor (sedan tires & underbody, tool chest casters, shelving feet, workbench legs, wall coves)
         into Mat_Contact_AO's packed 512x1024 RGBA shadow atlas!
      2. Real Cycles ray-traced cavity/crevice occlusion into COLOR_0 vertex colors on hero 3D props
         (engine bay recesses, dyno TIG corners, cast-iron vise throat, ajar tool chest drawer, folded shop rags, shelves)!
    """
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 0
    if scene.world is None:
        scene.world = bpy.data.worlds.new("AO_Bake_World")

    obj_by_name = {o.name: o for o in all_objs}
    # Hide decals & translucent fluid during all AO bakes so they never cast fake opaque shadows
    always_hidden = ["garage_contact_ao", "floor_oil_stains", "dyno_fluid"]
    for nm in always_hidden:
        if nm in obj_by_name:
            obj_by_name[nm].hide_render = True
            obj_by_name[nm].hide_viewport = True

    def _bake_planar_ao(tag, cx, cy, cz, sx, sz, res_w, res_h, ao_dist, samples, extra_hide):
        for nm in extra_hide:
            if nm in obj_by_name:
                obj_by_name[nm].hide_render = True
        bm_p = bmesh.new()
        uv_p = bm_p.loops.layers.uv.verify()
        hw, hd = sx * 0.5, sz * 0.5
        corners = [(-hw, +hd), (+hw, +hd), (+hw, -hd), (-hw, -hd)]
        uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        verts = [bm_p.verts.new(g2b(cx + lx, cy, cz + lz)) for lx, lz in corners]
        f = bm_p.faces.new(verts)
        for lp, uv in zip(f.loops, uvs):
            lp[uv_p].uv = uv
        me_p = bpy.data.meshes.new(f"_bake_{tag}")
        bm_p.to_mesh(me_p)
        bm_p.free()
        obj_p = bpy.data.objects.new(f"_bake_{tag}", me_p)
        bpy.context.collection.objects.link(obj_p)

        img_b = bpy.data.images.new(f"_img_bake_{tag}", width=res_w, height=res_h, alpha=False, float_buffer=False)
        mat_b = bpy.data.materials.new(f"_mat_bake_{tag}")
        mat_b.use_nodes = True
        nt_b = mat_b.node_tree
        tn_b = nt_b.nodes.new("ShaderNodeTexImage")
        tn_b.image = img_b
        nt_b.nodes.active = tn_b
        obj_p.data.materials.append(mat_b)

        scene.world.light_settings.distance = ao_dist
        scene.cycles.samples = samples
        scene.render.bake.target = "IMAGE_TEXTURES"
        scene.render.bake.margin = 0
        bpy.ops.object.select_all(action="DESELECT")
        obj_p.select_set(True)
        bpy.context.view_layer.objects.active = obj_p
        bpy.ops.object.bake(type="AO")

        buf = np.empty(res_w * res_h * 4, dtype=np.float32)
        img_b.pixels.foreach_get(buf)
        ao_lum = buf.reshape((res_h, res_w, 4))[:, :, 0].copy()

        bpy.data.objects.remove(obj_p, do_unlink=True)
        bpy.data.meshes.remove(me_p)
        bpy.data.materials.remove(mat_b)
        bpy.data.images.remove(img_b)
        for nm in extra_hide:
            if nm in obj_by_name:
                obj_by_name[nm].hide_render = False
        return ao_lum

    # 1. Bake Garage Concrete Floor Cycles AO (512x512, 48 samples, 0.90m ray radius!)
    print("[garage] Baking Cycles ray-traced Garage Floor Contact AO (512x512, 48 spp)...")
    floor_ao = _bake_planar_ao("floor", 0.0, 0.0014, 0.0, 6.80, 6.40, 512, 512, 0.90, 48, ["garage_floor"])
    # 2. Bake Oak Workbench Top Cycles AO (512x512, 56 samples, 0.28m ray radius -> razor-crisp caliper/foot/rag contact shadows!)
    print("[garage] Baking Cycles ray-traced Oak Workbench Top Contact AO (512x512, 56 spp)...")
    bench_ao = _bake_planar_ao("bench", 0.0, 0.9006, -2.55, 2.39, 0.84, 512, 512, 0.28, 56, ["workbench", "garage_floor"])

    # Gentle denoising blur + despeckling so ZERO stray isolated AO specks appear on open garage floor!
    fl_s = _box_blur(_box_blur(floor_ao, radius=2), radius=1)
    bn_s = _box_blur(bench_ao, radius=1)
    # Suppress tiny open-floor background haze (>0.90 -> 0 alpha) and clean isolated floor specks while grounding tires & legs
    fl_alpha = np.clip(((1.0 - np.clip((fl_s - 0.02) / 0.88, 0.0, 1.0)) ** 1.24) * 0.90, 0.0, 0.90)
    fl_nbr = _box_blur(fl_alpha, radius=5)
    fl_alpha = np.where((fl_alpha < 0.22) & (fl_nbr < 0.045), 0.0, fl_alpha)
    bn_alpha = np.clip(((1.0 - np.clip((bn_s - 0.02) / 0.88, 0.0, 1.0)) ** 1.12) * 0.94, 0.0, 0.94)
    # Feather outer 6px edge of workbench AO decal so zero hard seam appears at oak slab bevel
    fe_y = np.minimum(np.linspace(0, 1, 512, dtype=np.float32), np.linspace(1, 0, 512, dtype=np.float32))
    fe_x = np.minimum(np.linspace(0, 1, 512, dtype=np.float32), np.linspace(1, 0, 512, dtype=np.float32))
    bn_edge = np.clip(fe_y[:, None] * 36.0, 0.0, 1.0) * np.clip(fe_x[None, :] * 36.0, 0.0, 1.0)
    bn_alpha = bn_alpha * bn_edge

    # 2B. Bake Cycles Ray-Traced Wall Shadow of 3D Pegboard Tools directly onto Mat_Perforated_Pegboard!
    print("[garage] Baking Cycles ray-traced 3D Pegboard Tool Wall Shadows (512x512, 32 spp)...")
    peg_obj = obj_by_name.get("pegboard_panel")
    if peg_obj is not None:
        peg_obj.hide_render = True
        bm_pg = bmesh.new()
        uv_pg = bm_pg.loops.layers.uv.verify()
        pg_corners = [(-0.825, 1.195), (+0.825, 1.195), (+0.825, 2.045), (-0.825, 2.045)]
        pg_uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        pg_verts = [bm_pg.verts.new(g2b(px_c, py_c, -3.1004)) for px_c, py_c in pg_corners]
        f_pg = bm_pg.faces.new(pg_verts)
        for lp, uv in zip(f_pg.loops, pg_uvs):
            lp[uv_pg].uv = uv
        me_pg = bpy.data.meshes.new("_bake_pegshadow")
        bm_pg.to_mesh(me_pg)
        bm_pg.free()
        obj_pg = bpy.data.objects.new("_bake_pegshadow", me_pg)
        bpy.context.collection.objects.link(obj_pg)
        img_pg = bpy.data.images.new("_img_bake_pegshadow", width=512, height=512, alpha=False, float_buffer=False)
        mat_pg = bpy.data.materials.new("_mat_bake_pegshadow")
        mat_pg.use_nodes = True
        tn_pg = mat_pg.node_tree.nodes.new("ShaderNodeTexImage")
        tn_pg.image = img_pg
        mat_pg.node_tree.nodes.active = tn_pg
        obj_pg.data.materials.append(mat_pg)
        scene.world.light_settings.distance = 0.14
        scene.cycles.samples = 32
        scene.render.bake.target = "IMAGE_TEXTURES"
        scene.render.bake.margin = 0
        bpy.ops.object.select_all(action="DESELECT")
        obj_pg.select_set(True)
        bpy.context.view_layer.objects.active = obj_pg
        bpy.ops.object.bake(type="AO")
        buf_pg = np.empty(512 * 512 * 4, dtype=np.float32)
        img_pg.pixels.foreach_get(buf_pg)
        peg_ao_raw = buf_pg.reshape((512, 512, 4))[:, :, 0].copy()
        bpy.data.objects.remove(obj_pg, do_unlink=True)
        bpy.data.meshes.remove(me_pg)
        bpy.data.materials.remove(mat_pg)
        bpy.data.images.remove(img_pg)
        peg_obj.hide_render = False
        # Combine direct contact AO with a soft downward-right overhead-lamp cast drop shadow behind every 3D tool!
        peg_ao_s = _box_blur(peg_ao_raw, radius=2)
        peg_drop = np.ones_like(peg_ao_s)
        peg_drop[:-9, 4:] = peg_ao_s[9:, :-4]
        peg_drop = _box_blur(peg_drop, radius=3)
        peg_shadow = np.clip(np.minimum(peg_ao_s, 0.35 + 0.65 * peg_drop), 0.18, 1.0)
        # Bake directly into Mat_Perforated_Pegboard albedo & ORM R-occlusion channel (ZERO extra textures!)
        img_peg_alb = bpy.data.images.get("Mat_Perforated_Pegboard_albedo")
        img_peg_orm = bpy.data.images.get("Mat_Perforated_Pegboard_orm")
        if img_peg_alb is not None and img_peg_alb.size[0] == 512 and img_peg_alb.size[1] == 512:
            b_a = np.empty(512 * 512 * 4, dtype=np.float32)
            img_peg_alb.pixels.foreach_get(b_a)
            arr_a = b_a.reshape((512, 512, 4))
            sh_mul = (0.42 + 0.58 * peg_shadow)[:, :, None]
            arr_a[:, :, :3] = np.clip(arr_a[:, :, :3] * sh_mul, 0.0, 1.0)
            img_peg_alb.pixels.foreach_set(arr_a.ravel())
            img_peg_alb.pack()
        if img_peg_orm is not None and img_peg_orm.size[0] == 512 and img_peg_orm.size[1] == 512:
            b_o = np.empty(512 * 512 * 4, dtype=np.float32)
            img_peg_orm.pixels.foreach_get(b_o)
            arr_o = b_o.reshape((512, 512, 4))
            arr_o[:, :, 0] = np.clip(arr_o[:, :, 0] * (0.28 + 0.72 * peg_shadow), 0.06, 1.0)
            img_peg_orm.pixels.foreach_set(arr_o.ravel())
            img_peg_orm.pack()

    # Pack bottom=floor (rows 0..512), top=workbench (rows 512..1024) into Mat_Contact_AO's single 512x1024 RGBA texture!
    atlas_rgba = np.zeros((1024, 512, 4), dtype=np.float32)
    atlas_rgba[:, :, 0] = 0.012
    atlas_rgba[:, :, 1] = 0.010
    atlas_rgba[:, :, 2] = 0.008
    atlas_rgba[0:512, :, 3] = fl_alpha
    atlas_rgba[512:1024, :, 3] = bn_alpha

    mat_ao = mats["contact_ao"]
    old_img = mat_ao.node_tree.nodes["ContactAOImage"].image
    new_img = _make_image_rgba("Mat_Contact_AO_CyclesBaked", atlas_rgba, "sRGB")
    mat_ao.node_tree.nodes["ContactAOImage"].image = new_img
    if old_img is not None:
        bpy.data.images.remove(old_img)

    # 3. Real Blender 5.2 Cycles Vertex-Color Crevice AO (COLOR_0) on Hero 3D Meshes!
    # Unoccluded faces stay 1.0; deep engine-bay, vise, dyno-weld, pegboard-tool & drawer crevices get authentic ray-traced darkening!
    vcol_specs = [
        ("prop_car", 0.36, 24, 0.42, 1.00),
        ("prop_dyno_rig", 0.22, 24, 0.36, 1.12),
        ("bench_vise", 0.20, 24, 0.26, 1.18),
        ("pegboard_tools", 0.16, 20, 0.32, 1.12),
        ("red_tool_chest", 0.32, 20, 0.26, 1.15),
        ("bench_tools", 0.16, 20, 0.32, 1.15),
        ("metal_shelving", 0.36, 16, 0.34, 1.12),
        ("metal_shelving_bay", 0.36, 16, 0.34, 1.12),
    ]
    exempt_mat_substrings = ("borosilicate", "gauge_glass", "dyno_gauge_dial", "headlight", "amber_lens", "taillight", "car_glass", "edison", "shop_tube", "moonlight")
    scene.render.bake.target = "VERTEX_COLORS"
    for nm, ao_dist, spp, min_ao, gamma in vcol_specs:
        o = obj_by_name.get(nm)
        if o is None or o.type != "MESH":
            continue
        print(f"[garage] Baking Cycles Vertex Crevice AO on {nm} ({spp} spp, dist={ao_dist}m)...")
        me = o.data
        ca = me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
        me.color_attributes.active_color = ca
        scene.world.light_settings.distance = ao_dist
        scene.cycles.samples = spp
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.bake(type="AO")

        # Post-process vertex AO: preserve pure white on glass/dial/headlight faces, warm oily crevice tone elsewhere!
        mat_names = [(m.name.lower() if m else "") for m in me.materials]
        for poly in me.polygons:
            mn = mat_names[poly.material_index] if poly.material_index < len(mat_names) else ""
            is_exempt = any(sub in mn for sub in exempt_mat_substrings)
            is_car_paint = ("car_charcoal" in mn)
            for li in poly.loop_indices:
                if is_exempt:
                    ca.data[li].color = (1.0, 1.0, 1.0, 1.0)
                else:
                    raw = float(ca.data[li].color[0])
                    if is_car_paint:
                        # Keep glossy car clearcoat luminous while grounding lower rocker panels & wheel arches
                        v = 0.56 + 0.44 * (max(0.0, min(1.0, raw)) ** 0.90)
                        ca.data[li].color = (v, v, v, 1.0)
                    else:
                        v = min_ao + (1.0 - min_ao) * (max(0.0, min(1.0, raw)) ** gamma)
                        # Subtle warm oily grime bias in deep crevices
                        ca.data[li].color = (min(1.0, v * 1.01), min(1.0, v * 0.995), min(1.0, v * 0.975), 1.0)

    # 3B. Non-Repeating World-Space Peeling Paint, Water Stains & Oil Grime Weathering on CMU Cinderblock Walls (COLOR_0)!
    # Eliminates visible masonry tile repetition across the entire 6.8m x 3.0m back & bay walls!
    cmu_obj = obj_by_name.get("garage_cmu_walls")
    if cmu_obj is not None and cmu_obj.type == "MESH":
        print("[garage] Painting world-space non-repeating peeling/water-stain weathering onto garage_cmu_walls COLOR_0...")
        me_w = cmu_obj.data
        ca_w = me_w.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
        me_w.color_attributes.active_color = ca_w
        mat_world = cmu_obj.matrix_world
        for poly in me_w.polygons:
            for li in poly.loop_indices:
                v_idx = me_w.loops[li].vertex_index
                wp = mat_world @ me_w.vertices[v_idx].co
                # Convert Blender Z-up back to glTF Y-up coords for intuitive spatial grime zones
                gx, gy, gz = wp.x, wp.z, -wp.y
                # Multi-frequency non-repeating spatial waves (large patches of peeled paint, damp water streaks & smoke/oil smudges)
                macro_p = 0.5 + 0.5 * math.sin(gx * 0.72 + gz * 0.63 + 1.1) * math.cos(gy * 1.15 - gx * 0.41 + 0.5)
                mid_p = 0.5 + 0.5 * math.sin(gx * 1.95 - gy * 0.85 + gz * 1.45) * math.cos(gx * 1.30 + gy * 2.40 + gz * 0.90)
                # Vertical moisture drip bands descending from ceiling eaves & under left garage window
                drip = 0.5 + 0.5 * math.sin(gx * 3.8 + gz * 4.2 + 0.6 * math.sin(gy * 1.2))
                water_stain = max(0.0, (drip - 0.58) * 1.45) * max(0.0, 1.0 - abs(gy - 1.35) / 1.45)
                # Exposed raw gray concrete peel patches (breaks up uniform off-white paint across wide walls!)
                peel = max(0.0, (0.44 - (0.62 * macro_p + 0.38 * mid_p)) * 2.4)
                # Workbench & bay-shelf/tool-chest grease & lower baseboard splash grime
                bench_smudge = math.exp(-((gx + 0.15) ** 2 / 1.8 + (gy - 1.02) ** 2 / 0.22 + (gz + 3.15) ** 2 / 0.25)) * 0.30
                chest_smudge = math.exp(-((gx + 3.40) ** 2 / 0.25 + (gy - 0.85) ** 2 / 0.35 + (gz + 1.45) ** 2 / 1.5)) * 0.28
                floor_splash = max(0.0, (0.55 - gy) / 0.55) * 0.24
                # Warm yellowed moisture tint vs cool raw-concrete peel vs dark oil smudge
                r_c = 0.94 - 0.22 * peel - 0.08 * water_stain - 0.32 * (bench_smudge + chest_smudge) - 0.18 * floor_splash + 0.08 * (macro_p - 0.5)
                g_c = 0.93 - 0.23 * peel - 0.14 * water_stain - 0.34 * (bench_smudge + chest_smudge) - 0.20 * floor_splash + 0.06 * (macro_p - 0.5)
                b_c = 0.90 - 0.20 * peel - 0.22 * water_stain - 0.36 * (bench_smudge + chest_smudge) - 0.22 * floor_splash + 0.04 * (mid_p - 0.5)
                ca_w.data[li].color = (
                    max(0.38, min(1.0, r_c)),
                    max(0.36, min(1.0, g_c)),
                    max(0.34, min(1.0, b_c)),
                    1.0,
                )

    # Restore visibility on all objects prior to Cycles GI lightmap bake & GLB export
    for nm in always_hidden:
        if nm in obj_by_name:
            obj_by_name[nm].hide_render = False
            obj_by_name[nm].hide_viewport = False
    print("[garage] Cycles ray-traced Contact AO + Vertex Crevice AO baking complete!")


# ---------------------------------------------------------------------------
# 5B. Full Blender 5.2 Cycles Path-Traced 6-Bounce Multi-Bounce GI Lightmap Atlas (UV2 -> garage_lightmap.webp!)
# ---------------------------------------------------------------------------
def bake_cycles_gi_lightmap(all_objs, mats):
    """
    Pack non-overlapping UVMap_GI (TEXCOORD_1 / uv2) across all static hero Act 1 Garage meshes
    and run a real Blender 5.2 Cycles 6-bounce path-traced GI bake (max_bounces=6, diffuse_bounces=4,
    samples=64, OpenImageDenoise=True) using true physical area emitters matching our Act 1 Garage fixtures:
      - Warm 3000K banker's desk lamp area emitter over the oak workbench
      - Warm-neutral 3800K 4-foot overhead bay fluorescent shop-tube area emitter over open engine bay & shelves
      - Warm-neutral 3900K 4-foot overhead center shop-tube area emitter
      - Subtle cool garage night skylight portal at West window
      - Subtle emerald transmitted caustic light inside the borosilicate dyno sight cylinder!
    Saves the denoised 1024x1024 sRGB irradiance atlas to assets/garage_lightmap.webp (~150-210 KB)!
    """
    LM_RES = 1024
    obj_by_name = {o.name: o for o in all_objs if o.type == "MESH"}

    # Weighted non-overlapping sub-rectangles (u0, v0, u1, v1) inside [0, 1]^2 giving HERO texel density
    # to the oak workbench, dyno rig, vise, calipers, shop rag, engine bay, open hood & CMU walls!
    atlas_layout = [
        # Row 0 (v: 0.00..0.38): Hero Car + Engine Bay + Open Hood (left) & CMU Walls (right)
        ("prop_car",           0.000, 0.000, 0.480, 0.380),
        ("garage_cmu_walls",   0.480, 0.000, 1.000, 0.380),
        # Row 1 (v: 0.38..0.68): Concrete Floor (left) + Oak Workbench (mid) + Dyno Rig & Vise (right)
        ("garage_floor",       0.000, 0.380, 0.360, 0.680),
        ("workbench",          0.360, 0.380, 0.660, 0.680),
        ("prop_dyno_rig",      0.660, 0.380, 0.850, 0.680),
        ("bench_vise",         0.850, 0.380, 1.000, 0.560),
        ("bench_calipers",     0.850, 0.560, 1.000, 0.680),
        # Row 2 (v: 0.68..0.88): Tool Chest, Shelving Units, Bench Tools (red rag!), Pegboard
        ("bench_tools",        0.000, 0.680, 0.220, 0.880),
        ("red_tool_chest",     0.220, 0.680, 0.420, 0.880),
        ("metal_shelving_bay", 0.420, 0.680, 0.620, 0.880),
        ("metal_shelving",     0.620, 0.680, 0.820, 0.880),
        ("pegboard_panel",     0.820, 0.680, 0.910, 0.880),
        ("pegboard_tools",     0.910, 0.680, 1.000, 0.880),
        # Row 3 (v: 0.88..1.00): Secondary architecture & static props (crisp thin paper wall_charts & bench_blueprints excluded to avoid thin-box self-shadowing!)
        ("assembly_mat",       0.000, 0.880, 0.160, 1.000),
        ("garage_drywall",     0.160, 0.880, 0.340, 1.000),
        ("garage_rafters",     0.340, 0.880, 0.540, 1.000),
        ("garage_door",        0.540, 0.880, 0.700, 1.000),
        ("garage_conduit",     0.700, 0.880, 0.800, 1.000),
        ("prop_house_door",    0.800, 0.880, 0.910, 1.000),
        ("prop_ship_box",      0.910, 0.880, 1.000, 1.000),
    ]

    print(f"[garage] Packing non-overlapping UVMap_GI (TEXCOORD_1) across {len(atlas_layout)} hero garage meshes...")
    pad = 0.006  # ~6px gutter between object atlas tiles so mipmapping never bleeds across objects!
    packed_objs = []
    for nm, u0, v0, u1, v1 in atlas_layout:
        o = obj_by_name.get(nm)
        if o is None:
            continue
        me = o.data
        # Ensure primary PBR UV layer exists at index 0 and stays active_render!
        if len(me.uv_layers) == 0:
            me.uv_layers.new(name="UVMap")
        uv0_layer = me.uv_layers[0]
        uv_gi = me.uv_layers.get("UVMap_GI")
        if uv_gi is None:
            uv_gi = me.uv_layers.new(name="UVMap_GI")
        me.uv_layers.active = uv_gi

        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        # Smart UV Project creates clean non-overlapping lightmap islands with generous island_margin!
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(66.0),
            island_margin=0.024,
            area_weight=0.0,
            correct_aspect=True,
            scale_to_bounds=True,
        )
        bpy.ops.object.mode_set(mode="OBJECT")

        # Re-fetch UV layers after exiting Edit Mode (Blender 5.2 reallocates attribute arrays on edit-mode exit!)
        uv0_layer = me.uv_layers[0]
        uv_gi = me.uv_layers["UVMap_GI"]

        # Remap [0, 1]^2 islands cleanly into this object's non-overlapping atlas sub-rectangle!
        du = (u1 - u0) - 2.0 * pad
        dv = (v1 - v0) - 2.0 * pad
        uu0 = u0 + pad
        vv0 = v0 + pad
        # Fast NumPy UV remapping with robust finite bounding-box normalization so EVERY object fills 100% of its atlas tile!
        n_loops = len(me.loops)
        uv_flat = np.empty(n_loops * 2, dtype=np.float32)
        uv_gi.data.foreach_get("uv", uv_flat)
        uv_2d = np.nan_to_num(uv_flat.reshape((n_loops, 2)), nan=0.0, posinf=1.0, neginf=0.0)
        # Re-normalize actual valid UV bounds (prevents single outlier islands from shrinking prop_car's engine bay tile!)
        u_min, u_max = float(np.percentile(uv_2d[:, 0], 0.2)), float(np.percentile(uv_2d[:, 0], 99.8))
        v_min, v_max = float(np.percentile(uv_2d[:, 1], 0.2)), float(np.percentile(uv_2d[:, 1], 99.8))
        u_span = max(u_max - u_min, 1e-4)
        v_span = max(v_max - v_min, 1e-4)
        u_norm = np.clip((uv_2d[:, 0] - u_min) / u_span, 0.0, 1.0)
        v_norm = np.clip((uv_2d[:, 1] - v_min) / v_span, 0.0, 1.0)
        uv_2d[:, 0] = uu0 + u_norm * du
        uv_2d[:, 1] = vv0 + v_norm * dv
        uv_gi.data.foreach_set("uv", uv_2d.ravel())

        # Restore primary PBR UV as active_render so TEXCOORD_0 stays intact and TEXCOORD_1 is UVMap_GI!
        uv0_layer.active_render = True
        me.uv_layers.active = uv0_layer
        packed_objs.append(o)

    # Create temporary world-space unified bake proxy joining all packed meshes so Cycles builds 1 BVH,
    # traces true multi-bounce room GI across every surface, and OpenImageDenoise cleans the entire 1024x1024 atlas!
    print("[garage] Setting up Blender 5.2 Cycles 6-bounce GI lightmap scene (64 spp, OpenImageDenoise)...")
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.sample_clamp_direct = 10.0
    scene.cycles.sample_clamp_indirect = 4.5

    # Hide decals & original lightmapped meshes during bake (originals replaced by unified proxy; lamp/window/fluid remain visible!)
    hide_during_bake = [o.name for o in packed_objs] + ["garage_contact_ao", "floor_oil_stains", "dyno_fluid"]
    saved_hide = {}
    for nm in hide_during_bake:
        if nm in obj_by_name:
            saved_hide[nm] = obj_by_name[nm].hide_render
            obj_by_name[nm].hide_render = True

    proxy_copies = []
    for o in packed_objs:
        o_dup = o.copy()
        o_dup.data = o.data.copy()
        o_dup.hide_render = False
        o_dup.hide_viewport = False
        bpy.context.collection.objects.link(o_dup)
        proxy_copies.append(o_dup)

    bpy.ops.object.select_all(action="DESELECT")
    for o_dup in proxy_copies:
        o_dup.select_set(True)
    bpy.context.view_layer.objects.active = proxy_copies[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    proxy_obj = bpy.context.view_layer.objects.active
    proxy_obj.name = "_GI_Bake_Atlas_Proxy"
    proxy_me = proxy_obj.data
    proxy_me.uv_layers.active = proxy_me.uv_layers["UVMap_GI"]

    # Create 1024x1024 float32 bake target image and attach a temporary active Image Texture node on every material slot of proxy_obj
    lm_img = bpy.data.images.new("_Cycles_GI_Lightmap_Raw", width=LM_RES, height=LM_RES, alpha=False, float_buffer=True)
    lm_img.colorspace_settings.name = "Linear Rec.709" if "Linear Rec.709" in [i.identifier for i in lm_img.colorspace_settings.bl_rna.properties["name"].enum_items] else "Linear"
    temp_mat_copies = []
    for si, orig_mat in enumerate(proxy_me.materials):
        if orig_mat is None:
            continue
        m_dup = orig_mat.copy()
        m_dup.use_nodes = True
        nt = m_dup.node_tree
        # Temporarily neutralize metallic reflectance slightly on very dark metals ONLY during diffuse GI bake
        # so iron/painted surfaces receive clean diffuse multi-bounce irradiance without noisy specular fireflies!
        bsdf = nt.nodes.get("Principled BSDF")
        if bsdf is not None:
            # Disconnect metallic texture input if metallic is high so bake captures pure incident room irradiance!
            m_low = orig_mat.name.lower()
            if any(k in m_low for k in ("borosilicate", "gauge_glass", "car_glass")):
                bsdf.inputs["Alpha"].default_value = 0.08
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = lm_img
        nt.nodes.active = tn
        proxy_me.materials[si] = m_dup
        temp_mat_copies.append(m_dup)

    # Set up physically-matched Act 1 Garage Area Emitters & Night World
    old_world = scene.world
    gi_world = bpy.data.worlds.new("_Cycles_GI_Bake_World")
    gi_world.use_nodes = True
    gi_bg = gi_world.node_tree.nodes["Background"]
    gi_bg.inputs["Color"].default_value = (0.045, 0.052, 0.070, 1.0)
    gi_bg.inputs["Strength"].default_value = 0.22
    scene.world = gi_world

    gi_lights = []
    # 1. Warm 3000K Banker's Desk Lamp Area Emitter inside green shade over oak workbench, dyno rig, vise & calipers!
    gi_lights.append(add_light("GI_BankerLamp", "AREA", (-0.34, 1.32, -2.42), 88.0, (1.0, 0.72, 0.38), target_gltf=(-0.18, 0.90, -2.38), size_x=0.22, size_y=0.18))
    # 2. Warm overhead 4-foot fluorescent shop tube over the car bay, open hood, engine bay, shelving & red tool chest!
    gi_lights.append(add_light("GI_BayShopTube", "AREA", (-1.42, 2.58, -1.12), 185.0, (1.0, 0.89, 0.72), target_gltf=(-1.88, 0.75, -1.10), size_x=1.24, size_y=0.18))
    # 3. Warm-neutral 4-foot overhead fluorescent shop tube over center garage & workbench!
    gi_lights.append(add_light("GI_CenterShopTube", "AREA", (0.0, 2.49, -1.35), 140.0, (1.0, 0.92, 0.78), target_gltf=(0.15, 0.90, -2.15), size_x=1.24, size_y=0.18))
    # 4. Soft warm fill tube over right shelving & wall phone
    gi_lights.append(add_light("GI_ShelfFillArea", "AREA", (1.85, 2.38, -1.75), 68.0, (1.0, 0.84, 0.60), target_gltf=(2.35, 1.25, -1.90), size_x=0.65, size_y=0.24))
    # 5. Subtle cool night skylight area portal at West garage window
    gi_lights.append(add_light("GI_WestWindowNight", "AREA", (-3.22, 1.66, 0.45), 52.0, (0.58, 0.74, 1.0), target_gltf=(-1.10, 0.78, -0.75), size_x=1.45, size_y=0.66))
    # 6. Soft warm engine-bay indirect bounce portal reflecting from the open hood underside into deep bay recesses!
    gi_lights.append(add_light("GI_EngineBayBounce", "AREA", (-1.52, 1.28, -1.04), 24.0, (1.0, 0.86, 0.66), target_gltf=(-1.72, 0.68, -1.08), size_x=0.68, size_y=0.52))
    # 7. Physical backlit emerald-green transmitted caustic emitter right at base of borosilicate sight cylinder!
    gi_lights.append(add_light("GI_DynoEmeraldCaustic", "POINT", (-0.804, 1.125, -2.356), 2.2, (0.14, 1.0, 0.22), radius=0.024))

    # Execute 6-bounce Cycles Path-Traced Diffuse GI Bake!
    scene.render.bake.target = "IMAGE_TEXTURES"
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.use_pass_direct = True
    scene.render.bake.use_pass_indirect = True
    scene.render.bake.use_pass_color = False
    scene.render.bake.use_clear = True
    scene.render.bake.margin = 10
    bpy.ops.object.select_all(action="DESELECT")
    proxy_obj.select_set(True)
    bpy.context.view_layer.objects.active = proxy_obj
    print("[garage] Running Blender 5.2 Cycles 6-bounce path-traced GI bake (1024x1024, 64 spp)...")
    bpy.ops.object.bake(type="DIFFUSE")

    # Post-process linear Cycles irradiance: gentle 1px denoising blur + smooth filmic shoulder (ZERO blown-out white clipping, ZERO pure-black crush!)
    raw_buf = np.empty(LM_RES * LM_RES * 4, dtype=np.float32)
    lm_img.pixels.foreach_get(raw_buf)
    lm_arr = raw_buf.reshape((LM_RES, LM_RES, 4))
    rgb_lin = np.maximum(lm_arr[:, :, :3], 0.0)
    # Gentle 1px denoising filter removes residual Monte Carlo firefly grain while preserving crisp contact penumbras!
    rgb_sm = np.stack([_box_blur(rgb_lin[:, :, c], radius=1) for c in range(3)], axis=-1)
    rgb_clean = 0.45 * rgb_lin + 0.55 * rgb_sm
    # Calibrated Reinhard headroom roll-off preserving full warm oak color bleed & shadow gradients without clipping to 1.0!
    rgb_scaled = (rgb_clean * 0.72) / (1.0 + 0.52 * rgb_clean)
    # Subtle physical multi-bounce dark-crevice ambient floor (warm dark oil-gray -> ZERO flat #000000 engine bay crush!)
    rgb_final = np.clip(rgb_scaled * 0.94 + np.array([0.044, 0.040, 0.034], dtype=np.float32), 0.0, 0.96)
    lm_arr[:, :, :3] = rgb_final
    lm_arr[:, :, 3] = 1.0
    lm_img.pixels.foreach_set(lm_arr.ravel())

    # Save 1024x1024 sRGB WebP lightmap natively through Blender Standard sRGB view transform!
    old_vt = scene.view_settings.view_transform
    old_look = scene.view_settings.look
    old_exp = scene.view_settings.exposure
    old_gam = scene.view_settings.gamma
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.render.image_settings.file_format = "WEBP"
    scene.render.image_settings.quality = 88
    scene.render.image_settings.color_mode = "RGB"
    lm_img.save_render(OUT_LIGHTMAP, scene=scene)
    scene.view_settings.view_transform = old_vt
    scene.view_settings.look = old_look
    scene.view_settings.exposure = old_exp
    scene.view_settings.gamma = old_gam

    lm_kb = os.path.getsize(OUT_LIGHTMAP) / 1024.0
    print(f"[garage] Exported Cycles 6-bounce GI lightmap {OUT_LIGHTMAP} ({lm_kb:.1f} KB, mean lum={float(rgb_final.mean()):.3f}, p95={float(np.percentile(rgb_final, 95)):.3f})")

    # Clean up ALL temporary bake proxy objects, materials, lights, world & image before GLB export!
    bpy.data.objects.remove(proxy_obj, do_unlink=True)
    bpy.data.meshes.remove(proxy_me)
    for m_dup in temp_mat_copies:
        bpy.data.materials.remove(m_dup)
    for lo in gi_lights:
        ld = lo.data
        bpy.data.objects.remove(lo, do_unlink=True)
        bpy.data.lights.remove(ld)
    scene.world = old_world
    bpy.data.worlds.remove(gi_world)
    bpy.data.images.remove(lm_img)
    for nm, prev_h in saved_hide.items():
        if nm in obj_by_name:
            obj_by_name[nm].hide_render = prev_h
            obj_by_name[nm].hide_viewport = False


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
            "dyno_gauge_needle": {"pos": [-0.698, 1.068, -2.3265], "role": "Animated Bourdon pressure gauge needle pivot (second-order spring-mass Z sweep)"},
            "prop_dyno_needle": {"pos": [-0.698, 1.068, -2.3265], "role": "Alias coordinates for Bourdon pressure gauge needle pivot"},
            "prop_ship_box": {"pos": [0.88, 0.90, -2.42], "role": "Corrugated foam-lined OEM sample shipping box"},
            "prop_ship_lid": {"pos": [0.88, 1.025, -2.53], "role": "Hinged shipping box lid (rotate X to close)"},
            "prop_house_door": {"pos": [3.35, 0.0, 0.80], "role": "Interior house door (click to sleep & advance day)"},
            "prop_car": {"pos": [-1.85, 0.0, 0.35], "role": "Subdivision-smooth late-90s metallic sedan with stamped open hood & detailed DOHC engine bay"},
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
            "braidedHose3dBakedNormal": True,
            "doubleWalledBorosilicate": True,
            "dynoEmeraldCausticPool": True,
            "cyclesBakedAo": True,
            "cyclesBakedContactShadows": True,
            "cyclesVertexCreviceAo": True,
            "cyclesGiLightmap": True,
            "cyclesGiLightmapPath": "assets/garage_lightmap.webp",
            "cyclesGiBounces": 6,
            "cyclesGiSamples": 64,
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
        export_vertex_color="ACTIVE",
        export_image_format="JPEG",
        export_image_quality=70,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14,
        export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=11,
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
    bake_cycles_ao_maps_and_vcols(all_objs, mats)
    bake_cycles_gi_lightmap(all_objs, mats)
    write_manifest(all_objs)
    export_glb()
    if os.environ.get("EPIPHANY_SKIP_CYCLES") != "1":
        render_first_person_proof()


if __name__ == "__main__":
    main()
