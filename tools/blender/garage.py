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
import struct
import tempfile
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_GLB = os.path.join(REPO_ROOT, "assets", "garage.glb")
OUT_JSON = os.path.join(REPO_ROOT, "assets", "garage_manifest.json")
OUT_LIGHTMAP = os.path.join(REPO_ROOT, "assets", "garage_lightmap.webp")
PBR_PLATE_DIR = os.path.join(REPO_ROOT, "assets", "pbr_plates")
POLYHAVEN_DIR = (
    "/home/tim/projects/epiphany/assets/cc0_polyhaven"
    if os.path.isdir("/home/tim/projects/epiphany/assets/cc0_polyhaven")
    else os.path.join(REPO_ROOT, "assets", "cc0_polyhaven")
)
POLYHAVEN_TEX_DIR = (
    "/home/tim/projects/epiphany/assets/cc0_polyhaven_tex"
    if os.path.isdir("/home/tim/projects/epiphany/assets/cc0_polyhaven_tex")
    else os.path.join(REPO_ROOT, "assets", "cc0_polyhaven_tex")
)
PROOF_DIR = "/home/tim/dirac/docs/epiphany/proofs/act1_garage_photoreal"

_POLYHAVEN_RAW_CACHE = {}

os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
os.makedirs(PROOF_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Coordinate Helpers: glTF Y-up (gx, gy, gz) -> Blender Z-up (bx, by, bz)
# ---------------------------------------------------------------------------
def g2b(gx, gy, gz):
    return Vector((gx, -gz, gy))


_LAYOUT_MOVES = None


def layout_moves():
    """garage_world.js LAYOUT as {node name: column-major glTF 4x4}, read through tools/blender/shell_lightmap_layout.mjs
    so the contact AO is baked where the game places the props (needs node on PATH)."""
    global _LAYOUT_MOVES
    if _LAYOUT_MOVES is None:
        import shutil
        import subprocess
        node = shutil.which("node")
        if node is None:
            raise RuntimeError("node must be on PATH: the contact AO bake reads the room LAYOUT from garage_world.js")
        with tempfile.TemporaryDirectory() as td:
            out = os.path.join(td, "layout.json")
            subprocess.run([node, os.path.join(REPO_ROOT, "tools", "blender", "shell_lightmap_layout.mjs"), out], check=True)
            with open(out) as f:
                data = json.load(f)
        _LAYOUT_MOVES = {n: mv["matrix"] for mv in data["moves"] for n in mv["nodes"]}
    return _LAYOUT_MOVES


def layout_place(node, cx, cz, yaw_deg=0.0):
    """A ground-plane point and yaw that belong to garage.glb node 'node', moved by its LAYOUT entry."""
    m = layout_moves().get(node)
    if m is None:
        return cx, cz, yaw_deg
    return (m[0] * cx + m[8] * cz + m[12], m[2] * cx + m[10] * cz + m[14],
            yaw_deg + math.degrees(math.atan2(m[8], m[0])))


def reset_scene():
    _POLYHAVEN_RAW_CACHE.clear()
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


def _load_polyhaven_tex_rgb(asset_name, filename, colorspace="sRGB", rot90=0):
    """Load a cached CC0 Poly Haven 1K texture map with exact colorspace before reading float pixels."""
    full_path = os.path.join(POLYHAVEN_TEX_DIR, asset_name, filename)
    if not os.path.exists(full_path):
        raise FileNotFoundError(f"Missing CC0 Poly Haven texture: {full_path}")
    img = bpy.data.images.load(full_path, check_existing=False)
    img.colorspace_settings.name = colorspace
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    rgb = buf.reshape((h, w, 4))[:, :, :3].copy()
    if rot90 % 4 != 0:
        rgb = np.rot90(rgb, k=rot90 % 4).copy()
    return np.clip(rgb, 0.0, 1.0)


def _blend_normals(nrm_a, nrm_b, wa=1.0, wb=0.35):
    """Blend two OpenGL tangent-space normal maps cleanly in tangent space and renormalize."""
    ax = (nrm_a[:, :, 0] * 2.0 - 1.0) * wa
    ay = (nrm_a[:, :, 1] * 2.0 - 1.0) * wa
    az = np.maximum(0.05, nrm_a[:, :, 2] * 2.0 - 1.0)
    bx = (nrm_b[:, :, 0] * 2.0 - 1.0) * wb
    by = (nrm_b[:, :, 1] * 2.0 - 1.0) * wb
    nx = ax + bx
    ny = ay + by
    nz = az
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    out = np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)
    return np.clip(out, 0.0, 1.0)


def _make_image(name, rgb, colorspace="sRGB"):
    h, w, _ = rgb.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(rgb, 0.0, 1.0)
    img = bpy.data.images.new(name, width=w, height=h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img


def _resize_nearest(a, h, w):
    if a.shape == (h, w):
        return a
    ys = (np.arange(h) * a.shape[0] // h).clip(0, a.shape[0] - 1)
    xs = (np.arange(w) * a.shape[1] // w).clip(0, a.shape[1] - 1)
    return a[ys][:, xs]


def _vise_grease_mask(objs, res=1024):
    """UV mask of where a bench vise carries grease: the hub the T-bar turns in, where the spindle enters, and a band
    on the movable jaw's beam at each mouth of the body, where it slides in and out. The scan's spindle sits inside the
    beam out of sight, and the rest of its beam is painted, so the band fades out within a few centimeters."""
    import bmesh
    mask = np.zeros((res, res), dtype=np.float32)
    mouths = (-0.104, 0.098)  # the body's front and rear faces along the beam (scan space, meters)
    for o in objs:
        if o.type != "MESH":
            continue
        base = o.name.split(".")[0]
        if base not in ("bench_vice_dial", "bench_vice_clamp"):
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.verts.ensure_lookup_table()
        uv = bm.loops.layers.uv.active
        mw = o.matrix_world
        for f in bm.faces:
            c = mw @ f.calc_center_median()
            # The beam: inside the jaw's width (|x| <= 24.5 mm) and below the jaw (z < 127 mm)
            if base == "bench_vice_clamp" and not (abs(c.x) < 0.0245 and c.z < 0.127):
                continue
            pts = [(l[uv].uv.x * res, l[uv].uv.y * res, (mw @ l.vert.co).y) for l in f.loops]
            for i in range(1, len(pts) - 1):
                (x0, y0, w0), (x1, y1, w1), (x2, y2, w2) = pts[0], pts[i], pts[i + 1]
                # Sliver triangles that cross the atlas in UV space would paint other islands
                if max(abs(x0 - x1), abs(x1 - x2), abs(x0 - x2), abs(y0 - y1), abs(y1 - y2), abs(y0 - y2)) > 0.2 * res:
                    continue
                xa, xb = int(max(0, min(x0, x1, x2))), int(min(res - 1, max(x0, x1, x2) + 1))
                ya, yb = int(max(0, min(y0, y1, y2))), int(min(res - 1, max(y0, y1, y2) + 1))
                if xb < xa or yb < ya:
                    continue
                gx, gy = np.meshgrid(np.arange(xa, xb + 1) + 0.5, np.arange(ya, yb + 1) + 0.5)
                d = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
                if abs(d) < 1e-9:
                    continue
                a = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) / d
                b = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) / d
                inside = ((a >= -0.02) & (b >= -0.02) & (a + b <= 1.02)).astype(np.float32)
                if base == "bench_vice_clamp":
                    wy = a * w0 + b * w1 + (1.0 - a - b) * w2
                    inside *= np.maximum.reduce([np.exp(-((wy - m) / 0.022) ** 2) for m in mouths])
                mask[ya:yb + 1, xa:xb + 1] = np.maximum(mask[ya:yb + 1, xa:xb + 1], inside)
        bm.free()
    blotch = np.clip((_fbm(res, [6, 16, 40], 4471) - 0.30) * 2.4, 0.25, 1.0)
    return np.clip(_box_blur(mask, radius=2), 0.0, 1.0) * blotch


def _make_image_rgba(name, rgba, colorspace="sRGB"):
    h, w, _ = rgba.shape
    img = bpy.data.images.new(name, width=w, height=h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(np.clip(rgba, 0.0, 1.0).astype(np.float32).ravel())
    img.pack()
    return img


# ---------------------------------------------------------------------------
# Vector Label Art (tools/label_art): Crisp Dials, Charts, Drawings & Product Labels
# ---------------------------------------------------------------------------
LABEL_ART_DIR = os.path.join(REPO_ROOT, "tools", "label_art", "out")
# glTF image name -> art file. export_glb() embeds these files byte for byte, because Blender's
# exporter would re-encode them at the scene-wide JPEG quality and smear the print.
_LABEL_ART_EMBEDS = {}
# glTF image names that export_glb() re-encodes from Blender at high JPEG quality (stamped lettering).
_HQ_JPEG_IMAGES = set()


def _load_label_art(name, embed_as=None):
    """Load tools/label_art/out/<name>.webp as a bottom-up float32 sRGB array (Blender image row order)."""
    path = os.path.join(LABEL_ART_DIR, name + ".webp")
    img = bpy.data.images.load(path)
    w, h = img.size[0], img.size[1]
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    if embed_as:
        _LABEL_ART_EMBEDS[embed_as] = path
    return buf.reshape((h, w, 4))[:, :, :3].copy()


def _load_label_mask(name, w, h):
    """Load a white-on-black lettering mask and box-filter it down to w x h (bottom-up, 0..1)."""
    art = _load_label_art(name)[:, :, 0]
    fy, fx = art.shape[0] // h, art.shape[1] // w
    return art[:h * fy, :w * fx].reshape(h, fy, w, fx).mean(axis=(1, 3))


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


def make_floor_patina_mat():
    """Build subtle satin-matte weathered concrete oil-drip and damp-ring patina decal for the shop floor."""
    S = 256
    coords = np.linspace(-1.0, 1.0, S, dtype=np.float32)
    yy, xx = np.meshgrid(coords, coords, indexing="ij")
    n1 = _fbm(S, [3, 8, 18, 38], 911)
    n2 = _fbm(S, [4, 12, 24], 919)
    dx = xx / 0.68 + (n1 - 0.5) * 0.36
    dy = yy / 0.62 + (n2 - 0.5) * 0.36
    r = np.sqrt(dx * dx + dy * dy)
    puddle = _box_blur(np.clip(1.0 - r, 0.0, 1.0), radius=5)
    # Soft organic feathered concrete darkening (max alpha 0.28 so it reads as authentic aged shop concrete, never a dark sticker)
    alpha = np.clip((np.clip(puddle, 0.0, 1.0) ** 1.45) * 0.30 * (0.76 + 0.28 * n1), 0.0, 0.28)
    rgba = np.zeros((S, S, 4), dtype=np.float32)
    rgba[:, :, 0] = 0.036 + 0.016 * (1.0 - puddle)
    rgba[:, :, 1] = 0.032 + 0.014 * (1.0 - puddle)
    rgba[:, :, 2] = 0.026 + 0.012 * (1.0 - puddle)
    rgba[:, :, 3] = alpha

    mat = bpy.data.materials.new("Mat_Floor_Oil_Stain_Patina")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.56
    bsdf.inputs["Metallic"].default_value = 0.02
    t_pat = nt.nodes.new("ShaderNodeTexImage")
    t_pat.image = _make_image_rgba("Mat_Floor_Patina_rgba", rgba, "sRGB")
    nt.links.new(t_pat.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_pat.outputs["Alpha"], bsdf.inputs["Alpha"])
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
    # Shared subtle paper-wear normal map for branded shelf containers (192px keeps GLB texture footprint tiny!)
    S = 192
    shared_lbl_nrm = _make_image("Shared_LabelWear_192_normal", _height_to_normal(_fbm(S, [6, 16, 48], 201), 0.9), "Non-Color")
    # Wall phone key caps and number card (tools/label_art phone_keypad, 768 x 512)
    img = _load_label_art("phone_keypad", embed_as="Mat_Phone_Keypad_albedo")
    n_wear = _fbm(S, [6, 16, 48], 214)
    orm = np.stack([
        np.clip(0.86 + 0.14 * n_wear, 0.70, 1.0),
        np.clip(0.46 + 0.18 * (1.0 - n_wear), 0.36, 0.70),
        np.full((S, S), 0.0, dtype=np.float32),
    ], axis=-1)
    mats["phone_keypad"] = make_pbr_mat("Mat_Phone_Keypad", img, orm, shared_lbl_nrm, normal_strength=0.15)

    # Fire extinguisher wrap label and its gauge face (tools/label_art extinguisher_label, 512 x 768)
    img = _load_label_art("extinguisher_label", embed_as="Mat_Extinguisher_Label_albedo")
    n_wear = _fbm(S, [6, 16, 48], 215)
    orm = np.stack([
        np.clip(0.86 + 0.14 * n_wear, 0.70, 1.0),
        np.clip(0.40 + 0.20 * (1.0 - n_wear), 0.30, 0.66),
        np.full((S, S), 0.0, dtype=np.float32),
    ], axis=-1)
    mats["extinguisher_label"] = make_pbr_mat("Mat_Extinguisher_Label", img, orm, shared_lbl_nrm, normal_strength=0.15)

    # A. 5W-30 SYNTHETIC MOTOR OIL jug wrap (vector art from tools/label_art, 768px)
    n_wear = _fbm(S, [6, 16, 48], 201)
    img = _load_label_art("label_motor_oil", embed_as="Mat_Label_MotorOil_albedo")
    orm = np.stack([
        np.clip(0.84 + 0.16 * n_wear, 0.62, 1.0),
        np.clip(0.38 + 0.24 * (1.0 - n_wear), 0.24, 0.72),
        np.full((S, S), 0.04, dtype=np.float32),
    ], axis=-1)
    mats["label_motor_oil"] = make_pbr_mat(
        "Mat_Label_MotorOil", img, orm, shared_lbl_nrm, normal_strength=0.22, clearcoat=0.25
    )

    # B. BRAKE CLEANER aerosol can wrap (vector art from tools/label_art, 768px)
    n_wear = _fbm(S, [6, 16, 48], 202)
    img = _load_label_art("label_brake_cleaner", embed_as="Mat_Label_BrakeCleaner_albedo")
    orm = np.stack([
        np.clip(0.84 + 0.16 * n_wear, 0.62, 1.0),
        np.clip(0.32 + 0.24 * (1.0 - n_wear), 0.20, 0.68),
        np.full((S, S), 0.26, dtype=np.float32),
    ], axis=-1)
    mats["label_brake_cleaner"] = make_pbr_mat(
        "Mat_Label_BrakeCleaner", img, orm, shared_lbl_nrm, normal_strength=0.20, clearcoat=0.30
    )

    # C. COOLANT 50/50 weathered dark-green jug wrap
    n_wear = _fbm(S, [6, 16, 48], 203)
    img = np.zeros((S, S, 3), dtype=np.float32)
    img[:, :, :] = (0.06, 0.19, 0.11)
    _draw_rect(img, 14, 28, 178, 164, (0.09, 0.12, 0.10))
    _draw_rect(img, 14, 28, 178, 52, (0.12, 0.38, 0.20))
    _draw_rect(img, 14, 52, 178, 58, (0.64, 0.54, 0.12))
    _draw_text(img, 14, 34, "EXT LIFE", 2, (0.78, 0.80, 0.74), center_w=164)
    _draw_text(img, 14, 70, "COOLANT", 3, (0.76, 0.78, 0.72), center_w=164)
    _draw_text(img, 14, 102, "50/50", 4, (0.26, 0.66, 0.36), center_w=164)
    _draw_text(img, 14, 138, "GLYCOL", 2, (0.66, 0.62, 0.34), center_w=164)
    img = _weather_label_img(img, n_wear, grime_strength=0.40, desat=0.26)
    orm = np.stack([
        np.clip(0.84 + 0.16 * n_wear, 0.62, 1.0),
        np.clip(0.36 + 0.22 * (1.0 - n_wear), 0.22, 0.68),
        np.full((S, S), 0.02, dtype=np.float32),
    ], axis=-1)
    mats["label_coolant"] = make_pbr_mat(
        "Mat_Label_Coolant", img, orm, shared_lbl_nrm, normal_strength=0.20, clearcoat=0.25
    )

    # D. PENETRATING OIL navy-and-yellow aerosol wrap (vector art from tools/label_art, 768px)
    n_wear = _fbm(S, [6, 16, 48], 204)
    img = _load_label_art("label_wd_lube", embed_as="Mat_Label_PenetratingOil_albedo")
    orm = np.stack([
        np.clip(0.84 + 0.16 * n_wear, 0.62, 1.0),
        np.clip(0.30 + 0.22 * (1.0 - n_wear), 0.18, 0.64),
        np.full((S, S), 0.30, dtype=np.float32),
    ], axis=-1)
    mats["label_wd_lube"] = make_pbr_mat(
        "Mat_Label_PenetratingOil", img, orm, shared_lbl_nrm, normal_strength=0.18, clearcoat=0.30
    )
    S = 256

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

    # F. Aged Shop Wall Charts Atlas (2048x1024 vector print; 1024x512 paper-wear roughness & normal)
    W, H = 1024, 512
    n_p = _fbm(512, [6, 18, 48, 128], 206)
    n_p_w = np.repeat(n_p, 2, axis=1)
    yy_w = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    xx_w = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    # Torque chart (left half) and flow schematic (right half): vector art from tools/label_art at 2048x1024.
    # The roughness, AO and normal maps below keep the paper wear at the original 1024x512.
    img = _load_label_art("wall_charts", embed_as="Mat_Wall_Charts_albedo")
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
    orm = np.stack([
        np.clip(0.86 + 0.14 * paper_vig - 0.18 * smudge, 0.58, 1.0),
        np.clip(0.84 + 0.10 * (1.0 - n_p_w) - 0.24 * smudge, 0.48, 0.96),
        np.zeros((H, W), dtype=np.float32),
    ], axis=-1)
    mats["wall_charts"] = make_pbr_mat(
        "Mat_Wall_Charts", img, orm, _height_to_normal(0.75 * n_p_w - 0.45 * crease, 1.2), normal_strength=0.28
    )

    # G. Dark Oil-Stained Burgundy Mechanic Cotton Shop Rags (256px woven cotton twill, matte roughness 0.92+, zero bright pink!)
    S = 256
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    warp = 0.5 + 0.5 * np.sin(x * 180.0 * math.pi)
    weft = 0.5 + 0.5 * np.sin(y * 180.0 * math.pi)
    twill_diag = 0.5 + 0.5 * np.sin((x + y) * 96.0 * math.pi)
    weave = 0.42 * warp + 0.42 * weft + 0.16 * twill_diag
    fiber_n = _fbm(S, [16, 48, 96], 209)
    crease_n = _fbm(S, [4, 10, 24], 211)
    wrinkle_ridge = np.abs(np.sin((x * 3.4 + y * 2.6 + 0.85 * crease_n) * math.pi * 2.0)) ** 0.45
    edge_d = np.minimum(np.minimum(x, 1.0 - x), np.minimum(y, 1.0 - y))
    hem_band = np.exp(-((edge_d - 0.035) / 0.012) ** 2)
    stitch_tick = (0.5 + 0.5 * np.sin((x + y) * 120.0 * math.pi)) * hem_band
    stain = _fbm(S, [5, 14, 40], 207)
    grease = np.clip((0.46 - stain) * 2.9, 0.0, 1.0)
    crease_dark = np.clip((0.48 - wrinkle_ridge) * 1.4, 0.0, 0.55)
    rv = (0.64 + 0.24 * (stain - 0.5) + 0.14 * (weave - 0.5) + 0.10 * (fiber_n - 0.5)) * (1.0 - 0.45 * crease_dark)
    rag_red_base = np.stack([
        np.clip(0.24 * rv * (1.0 - 0.62 * grease) + 0.03 * grease + 0.05 * stitch_tick, 0.020, 0.34),
        np.clip(0.042 * rv * (1.0 - 0.55 * grease) + 0.022 * grease + 0.015 * stitch_tick, 0.010, 0.09),
        np.clip(0.038 * rv * (1.0 - 0.55 * grease) + 0.020 * grease + 0.014 * stitch_tick, 0.008, 0.08),
    ], axis=-1)
    rag_red_orm = np.stack([
        np.clip(0.74 + 0.20 * weave - 0.28 * crease_dark - 0.18 * grease, 0.36, 1.0),
        np.clip(0.92 + 0.06 * (1.0 - weave) - 0.10 * grease, 0.78, 0.98),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    h_rag = 0.46 * weave + 0.28 * wrinkle_ridge + 0.16 * fiber_n + 0.22 * stitch_tick
    mats["red_shop_rag"] = make_pbr_mat(
        "Mat_Red_Shop_Rag", rag_red_base, rag_red_orm, _sobel_normal(h_rag, 3.8), normal_strength=0.95
    )

    # G2. Softly Rumpled Cream Terry Shop Rag (placed beside dyno bypass barb; warm unbleached terry weave + subtle grease smudges)
    terry_loop = _fbm(S, [32, 64, 128], 223)
    wt_weave = 0.34 * warp + 0.34 * weft + 0.12 * twill_diag + 0.20 * terry_loop
    # Subtle workshop grease/oil wipe smudges near one corner and along a fold crease (authentic used rag, never sterile white!)
    rag_smudge_a = np.exp(-(((x - 0.76) / 0.20) ** 2 + ((y - 0.28) / 0.16) ** 2)) * (0.45 + 0.55 * stain)
    rag_smudge_b = np.exp(-(((x - 0.24) / 0.16) ** 2 + ((y - 0.74) / 0.18) ** 2)) * (0.40 + 0.60 * fiber_n)
    rag_grease = np.clip(0.52 * rag_smudge_a + 0.34 * rag_smudge_b + 0.16 * np.clip((0.42 - stain) * 2.2, 0.0, 1.0), 0.0, 0.65)
    wt_v = (0.64 + 0.08 * (wt_weave - 0.5) + 0.05 * (fiber_n - 0.5)) * (1.0 - 0.26 * crease_dark)
    wt_base = np.stack([
        np.clip(wt_v * 0.98 * (1.0 - 0.56 * rag_grease) + 0.16 * rag_grease - 0.03 * stitch_tick, 0.16, 0.72),
        np.clip(wt_v * 0.90 * (1.0 - 0.58 * rag_grease) + 0.13 * rag_grease - 0.03 * stitch_tick, 0.14, 0.66),
        np.clip(wt_v * 0.76 * (1.0 - 0.60 * rag_grease) + 0.09 * rag_grease - 0.025 * stitch_tick, 0.11, 0.56),
    ], axis=-1)
    wt_orm = np.stack([
        np.clip(0.76 + 0.16 * wt_weave - 0.24 * crease_dark - 0.16 * rag_grease, 0.42, 0.96),
        np.clip(0.94 + 0.05 * (1.0 - wt_weave) - 0.06 * rag_grease, 0.86, 0.99),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    h_wt = 0.44 * wt_weave + 0.26 * terry_loop + 0.24 * wrinkle_ridge + 0.16 * fiber_n + 0.22 * stitch_tick
    mats["witness_towel"] = make_pbr_mat(
        "Mat_Witness_Towel", wt_base, wt_orm, _sobel_normal(h_wt, 4.2), normal_strength=0.95
    )


def bake_3d_braided_hose_maps(width=512, height=512):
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

    # Derive crisp high-contrast stainless wire albedo, per-strand roughness variation (0.16..0.34),
    # and sharp un-flattened 3D tangent normals so the cross-hatch weave pops cleanly even through 96-spp PT denoising!
    nrm_s = np.empty_like(nrm_rgb)
    for c in range(3):
        nrm_s[:, :, c] = _box_blur(nrm_rgb[:, :, c], radius=1)
    nrm_mix = 0.86 * nrm_rgb + 0.14 * nrm_s
    nx_b = np.clip((nrm_mix[:, :, 0] - 0.5) * 1.18, -0.49, 0.49)
    ny_b = np.clip((nrm_mix[:, :, 1] - 0.5) * 1.18, -0.49, 0.49)
    nz_b = np.sqrt(np.clip(1.0 - (nx_b * nx_b + ny_b * ny_b) * 4.0, 0.10, 1.0)) * 0.5
    nrm_clean = np.clip(np.stack([0.5 + nx_b, 0.5 + ny_b, 0.5 + nz_b], axis=-1), 0.0, 1.0)

    nz = np.clip((nrm_rgb[:, :, 2] - 0.5) * 2.0, 0.0, 1.0)
    crown = np.clip((ao_lum - 0.22) / 0.66, 0.0, 1.0) ** 1.18
    wire_sheen = np.clip(0.56 * crown + 0.44 * (nz ** 1.75), 0.0, 1.0)
    # Strong diamond-valley crevice darkening between crossing stainless steel ribbon carriers!
    gap_mask = np.clip((0.44 - ao_lum) * 3.8, 0.0, 1.0)
    # Organic per-strand brightness & roughness breakup along crossing helices + crisp over-under diamond weave accent
    yy_b = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    xx_b = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :]
    carrier_r = np.sin(2.0 * math.pi * (8.0 * xx_b - 2.0 * yy_b))
    carrier_l = np.sin(2.0 * math.pi * (8.0 * xx_b + 2.0 * yy_b))
    diamond_ridge = np.clip(np.maximum(np.abs(carrier_r), np.abs(carrier_l)), 0.0, 1.0)
    cross_notch = np.clip(1.0 - np.abs(carrier_r * carrier_l) * 1.8, 0.0, 1.0)
    strand_r = 0.5 + 0.5 * np.sin(2.0 * math.pi * (8.0 * xx_b - 2.0 * yy_b) * 4.0 + 0.7)
    strand_l = 0.5 + 0.5 * np.sin(2.0 * math.pi * (8.0 * xx_b + 2.0 * yy_b) * 4.0 + 2.1)
    strand_var = 0.5 * strand_r + 0.5 * strand_l
    grain_s = _fbm(256, [8, 24, 64], 715)
    grain = np.repeat(np.repeat(grain_s, max(1, height // 256), axis=0), max(1, width // 256), axis=1)[:height, :width]
    patina_s = _fbm(256, [4, 10], 719)
    patina = np.repeat(np.repeat(patina_s, max(1, height // 256), axis=0), max(1, width // 256), axis=1)[:height, :width]
    t_m = np.clip(
        wire_sheen * (0.76 + 0.24 * diamond_ridge) * (0.84 + 0.22 * strand_var)
        - 0.14 * cross_notch
        + 0.09 * (grain - 0.5)
        - 0.07 * (1.0 - patina),
        0.0, 1.0
    )
    # High-contrast satin-silver 304 stainless wire crowns (#aeb6be..#e2e8ee) vs deep dark-iron interstitial valleys!
    braid_base = np.stack([
        np.clip((0.06 + 0.78 * t_m) * (1.0 - 0.88 * gap_mask), 0.015, 0.86),
        np.clip((0.065 + 0.80 * t_m) * (1.0 - 0.88 * gap_mask), 0.016, 0.88),
        np.clip((0.072 + 0.83 * t_m) * (1.0 - 0.88 * gap_mask), 0.018, 0.90),
    ], axis=-1)
    # Crisp wire-crown specular (0.16..0.30) contrasting against rough dark interstitial troughs (0.64..0.82)!
    crown_rough = 0.16 + 0.10 * (1.0 - strand_var) + 0.06 * (1.0 - grain) + 0.05 * (1.0 - patina)
    braid_orm = np.stack([
        np.clip(0.08 + 0.92 * (ao_lum ** 1.35), 0.06, 1.0),
        np.clip(crown_rough + 0.28 * (1.0 - crown) + 0.42 * gap_mask + 0.12 * cross_notch, 0.16, 0.82),
        np.clip(0.95 - 0.74 * gap_mask, 0.18, 0.96),
    ], axis=-1)
    print(f"[garage] 3D Braided Wire Cycles bake complete! AO range [{ao_lum.min():.2f}, {ao_lum.max():.2f}]")
    return braid_base, braid_orm, nrm_clean


def build_materials():
    """Build photorealistic PBR materials from real 1024x1024 photographic plates + Sobel normal/roughness maps."""
    mats = {}

    # 1. REAL LASER-SCANNED SCUFFED INDUSTRIAL CONCRETE FLOOR (CC0 Poly Haven concrete_floor_worn_001 + hairline cracks & oil stains!)
    floor_rgb = _load_polyhaven_tex_rgb("concrete_floor_worn_001", "concrete_floor_worn_001_diff_1k.jpg", "sRGB")
    floor_nrm_ph = _load_polyhaven_tex_rgb("concrete_floor_worn_001", "concrete_floor_worn_001_nor_gl_1k.png", "Non-Color")
    floor_arm_ph = _load_polyhaven_tex_rgb("concrete_floor_worn_001", "concrete_floor_worn_001_arm_1k.jpg", "Non-Color")
    S_fl = floor_rgb.shape[0]
    floor_lum = 0.299 * floor_rgb[:, :, 0] + 0.587 * floor_rgb[:, :, 1] + 0.114 * floor_rgb[:, :, 2]
    floor_macro = _box_blur(floor_lum, radius=18)
    floor_mid = _box_blur(floor_lum, radius=4)
    # Procedural branching concrete shrinkage hairline cracks (random-walk polylines across 1024px slab!)
    crack_mask = np.zeros((S_fl, S_fl), dtype=np.float32)
    rng_c = np.random.default_rng(701)
    for start_x, start_y, ang0, steps, width_px in (
        (120.0, 90.0, 0.42, 440, 2.2),
        (680.0, 140.0, 2.15, 400, 1.9),
        (340.0, 520.0, 0.95, 340, 1.6),
        (820.0, 660.0, 3.65, 320, 1.5),
        (510.0, 240.0, 1.48, 280, 1.3),
        (190.0, 780.0, 5.20, 260, 1.2),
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
    fl_dust = _fbm(S_fl, [4, 12, 32], 702)
    fl_stain = np.clip((0.39 - _fbm(S_fl, [4, 10, 24], 703)) * 3.5, 0.0, 1.0)
    floor_oil = np.clip(np.clip((0.31 - floor_macro) * 4.5, 0.0, 1.0) + 0.62 * fl_stain, 0.0, 1.0)
    floor_pits = np.clip((floor_mid - floor_lum) * 7.0, 0.0, 1.0)
    # Warm-balanced scuffed industrial concrete slab preserving laser-scanned drag scuffs & aggregate chips
    conc_base = floor_rgb * np.array([1.06, 1.03, 0.97], dtype=np.float32) * (0.86 + 0.28 * fl_dust[:, :, None])
    conc_base = conc_base * (1.0 - 0.50 * fl_stain[:, :, None]) + np.array([0.04, 0.036, 0.030], dtype=np.float32) * (0.32 * fl_stain[:, :, None])
    conc_base = conc_base * (1.0 - 0.68 * crack_mask[:, :, None] - 0.14 * crack_halo[:, :, None])
    conc_base = np.clip(conc_base, 0.015, 0.86)
    conc_rough = np.clip(
        floor_arm_ph[:, :, 1] * 1.18 + 0.12 * floor_pits + 0.18 * crack_mask - 0.36 * floor_oil + 0.08 * (fl_dust - 0.5),
        0.16, 0.94
    )
    conc_ao = np.clip(floor_arm_ph[:, :, 0] * (1.0 - 0.68 * crack_mask - 0.18 * fl_stain), 0.22, 1.0)
    conc_orm = np.stack([conc_ao, conc_rough, np.clip(0.05 * floor_oil, 0.0, 0.06)], axis=-1)
    crack_nrm = _sobel_normal(_box_blur(-0.95 * crack_mask, radius=1), 5.2)
    conc_nrm = _blend_normals(floor_nrm_ph, crack_nrm, wa=1.15, wb=0.85)
    mats["concrete_slab"] = make_pbr_mat(
        "Mat_Concrete_Slab", conc_base, conc_orm, conc_nrm, normal_strength=0.98
    )

    # 2. REAL LASER-SCANNED WEATHERED GRAY MASONRY WALL (CC0 Poly Haven brick_wall_08 + real 3D physical wall displacement!)
    cmu_rgb = _load_polyhaven_tex_rgb("brick_wall_08", "brick_wall_08_diff_1k.jpg", "sRGB")
    cmu_nrm_ph = _load_polyhaven_tex_rgb("brick_wall_08", "brick_wall_08_nor_gl_1k.png", "Non-Color")
    cmu_arm_ph = _load_polyhaven_tex_rgb("brick_wall_08", "brick_wall_08_arm_1k.jpg", "Non-Color")
    cmu_disp_ph = _load_polyhaven_tex_rgb("brick_wall_08", "brick_wall_08_disp_1k.png", "Non-Color")[:, :, 0]
    S_cmu = cmu_rgb.shape[0]
    cmu_lum = 0.299 * cmu_rgb[:, :, 0] + 0.587 * cmu_rgb[:, :, 1] + 0.114 * cmu_rgb[:, :, 2]
    # Mortar mask directly from laser-scanned displacement troughs (accurate physical recessed joints!)
    mortar_mask = np.clip((0.70 - cmu_disp_ph) * 2.8, 0.0, 1.0)
    # Subtle garage age patina: faint lime dust/wash + vertical moisture drip streaks (never erasing photographic brick texture!)
    cmu_dust_n = _fbm(S_cmu, [4, 12, 32], 704)
    streak_raw = _fbm(256, [16, 48], 705)
    streak_v = np.repeat(streak_raw[::4, :], 16, axis=0)
    streak_v = np.repeat(streak_v, 4, axis=1)[:S_cmu, :S_cmu]
    damp_mask = np.clip((0.46 - streak_v) * 3.0, 0.0, 1.0) * (0.40 + 0.60 * _fbm(S_cmu, [4, 8], 706))
    # Keep authentic neutral weathered gray masonry from brick_wall_08 with gentle tonal lift so raking tungsten reads crisply
    cmu_desat = cmu_lum[:, :, None] + (cmu_rgb - cmu_lum[:, :, None]) * 0.55
    cmu_mix = cmu_desat * np.array([1.12, 1.10, 1.06], dtype=np.float32) * (0.90 + 0.20 * cmu_dust_n[:, :, None])
    cmu_mix = cmu_mix * (1.0 - 0.26 * mortar_mask[:, :, None])
    cmu_mix = cmu_mix * (1.0 - 0.28 * damp_mask[:, :, None]) + np.array([0.22, 0.18, 0.13], dtype=np.float32) * (0.20 * damp_mask[:, :, None])
    cmu_base = np.clip(cmu_mix, 0.03, 0.82)
    cmu_rough = np.clip(cmu_arm_ph[:, :, 1] * 1.02 + 0.06 * mortar_mask - 0.06 * damp_mask, 0.72, 0.98)
    cmu_ao = np.clip(cmu_arm_ph[:, :, 0] * (1.0 - 0.22 * mortar_mask - 0.08 * damp_mask), 0.28, 1.0)
    cmu_orm = np.stack([cmu_ao, cmu_rough, np.zeros_like(cmu_lum)], axis=-1)
    cmu_sobel_detail = _sobel_normal(_box_blur(cmu_disp_ph, radius=1), 2.4)
    cmu_nrm = _blend_normals(cmu_nrm_ph, cmu_sobel_detail, wa=1.0, wb=0.22)
    mats["cmu_wall"] = make_pbr_mat(
        "Mat_CMU_Cinderblock", cmu_base, cmu_orm, cmu_nrm, normal_strength=1.18
    )

    # 3. REAL LASER-SCANNED DEEPLY SCARRED WORKSHOP OAK WORKBENCH (CC0 Poly Haven wood_table_worn + oil rings, grain pores & heavy tool scars!)
    oak_rgb = _load_polyhaven_tex_rgb("wood_table_worn", "wood_table_worn_diff_1k.jpg", "sRGB")
    oak_nrm_ph = _load_polyhaven_tex_rgb("wood_table_worn", "wood_table_worn_nor_gl_1k.png", "Non-Color")
    oak_arm_ph = _load_polyhaven_tex_rgb("wood_table_worn", "wood_table_worn_arm_1k.jpg", "Non-Color")
    S_oak = oak_rgb.shape[0]
    oak_lum = 0.299 * oak_rgb[:, :, 0] + 0.587 * oak_rgb[:, :, 1] + 0.114 * oak_rgb[:, :, 2]
    # Deep multi-scale soaking oil & grease patches + distinct circular oil-can / coffee-mug ring stains!
    oak_oil_patch = np.clip((0.43 - _fbm(S_oak, [4, 10, 24], 731)) * 3.3, 0.0, 1.0)
    yy_o, xx_o = np.meshgrid(np.linspace(0.0, 1.0, S_oak, dtype=np.float32), np.linspace(0.0, 1.0, S_oak, dtype=np.float32), indexing="ij")
    ring_noise = _fbm(S_oak, [12, 32], 733)
    oak_rings = np.zeros((S_oak, S_oak), dtype=np.float32)
    for rx_c, ry_c, r_rad, r_w, r_str in (
        (0.24, 0.36, 0.056, 0.0085, 0.78),
        (0.29, 0.42, 0.042, 0.0065, 0.62),
        (0.68, 0.28, 0.064, 0.0095, 0.84),
        (0.52, 0.72, 0.048, 0.0072, 0.70),
        (0.84, 0.64, 0.036, 0.0060, 0.65),
        (0.14, 0.78, 0.052, 0.0080, 0.72),
    ):
        dx_r = np.minimum(np.abs(xx_o - rx_c), 1.0 - np.abs(xx_o - rx_c))
        dy_r = np.minimum(np.abs(yy_o - ry_c), 1.0 - np.abs(yy_o - ry_c))
        dist_r = np.sqrt(dx_r * dx_r + dy_r * dy_r)
        ring_band = np.exp(-((dist_r - r_rad) / r_w) ** 2) * (0.62 + 0.55 * ring_noise)
        inner_soak = np.clip(1.0 - dist_r / (r_rad * 1.15), 0.0, 1.0) * 0.28 * (0.5 + 0.5 * ring_noise)
        oak_rings = np.maximum(oak_rings, np.clip((ring_band + inner_soak) * r_str, 0.0, 1.0))

    # High-contrast directional wood-pore grain fissures (darkens deep oak pores & amplifies micro-normal/roughness contrast!)
    oak_lum_blur = _box_blur(oak_lum, radius=5)
    oak_pores = np.clip((oak_lum_blur - oak_lum) * 5.2, 0.0, 1.0)
    # Dense multi-scale workshop chisel gouges, wrench scrapes & vise-zone micro-scratches across oiled oak!
    oak_scratch = np.zeros((S_oak, S_oak), dtype=np.float32)
    oak_gouge = np.zeros((S_oak, S_oak), dtype=np.float32)
    rng_sc = np.random.default_rng(732)
    for idx_s in range(88):
        sx0 = float(rng_sc.uniform(0, S_oak))
        sy0 = float(rng_sc.uniform(0, S_oak))
        is_deep = idx_s < 24
        ang_s = float(rng_sc.normal(0.0, 0.28 if is_deep else 0.55))
        slen = int(rng_sc.uniform(32, 155) if is_deep else rng_sc.uniform(14, 72))
        sw = float(rng_sc.uniform(1.1, 2.2) if is_deep else rng_sc.uniform(0.5, 1.2))
        curv = float(rng_sc.uniform(-0.004, 0.004))
        for st in range(slen):
            a_loc = ang_s + curv * st
            px_s = int((sx0 + math.cos(a_loc) * st) % S_oak)
            py_s = int((sy0 + math.sin(a_loc) * st) % S_oak)
            taper = math.sin(math.pi * (st + 0.5) / float(slen)) ** 0.35
            val_s = (0.85 if is_deep else 0.52) * taper
            oak_scratch[py_s, px_s] = max(oak_scratch[py_s, px_s], val_s)
            if is_deep:
                oak_gouge[py_s, px_s] = max(oak_gouge[py_s, px_s], val_s)
            if sw > 1.05:
                oak_scratch[(py_s + 1) % S_oak, px_s] = max(oak_scratch[(py_s + 1) % S_oak, px_s], val_s * 0.62)
                if is_deep:
                    oak_gouge[(py_s + 1) % S_oak, px_s] = max(oak_gouge[(py_s + 1) % S_oak, px_s], val_s * 0.50)
            if sw > 1.75:
                oak_scratch[(py_s - 1) % S_oak, px_s] = max(oak_scratch[(py_s - 1) % S_oak, px_s], val_s * 0.42)
    # Fine metallic filing/vise-jaw micro-nicks & punch dimples
    for _ in range(120):
        px_n = int(rng_sc.uniform(0, S_oak))
        py_n = int(rng_sc.uniform(0, S_oak))
        oak_scratch[py_n, px_n] = max(oak_scratch[py_n, px_n], 0.58)
        oak_scratch[(py_n + 1) % S_oak, (px_n + 1) % S_oak] = max(oak_scratch[(py_n + 1) % S_oak, (px_n + 1) % S_oak], 0.35)

    # Rich warm weathered workshop oak with crisp dark pores, grease rings, oil soak & scarred tool tracks!
    oak_desat = oak_lum[:, :, None] + (oak_rgb - oak_lum[:, :, None]) * 0.80
    oak_tinted = oak_desat * np.array([1.40, 1.54, 1.86], dtype=np.float32)
    # Darken deep wood pores for tactile grain relief
    oak_tinted = oak_tinted * (1.0 - 0.36 * oak_pores[:, :, None])
    # Layer dark amber-brown motor-oil patches & circular grease ring stains
    oil_comb = np.clip(0.75 * oak_oil_patch + 0.95 * oak_rings, 0.0, 1.0)
    oak_tinted = oak_tinted * (1.0 - 0.44 * oil_comb[:, :, None]) + np.array([0.075, 0.055, 0.036], dtype=np.float32) * (0.24 * oil_comb[:, :, None])
    # Darken grime-filled deep gouges & expose lighter raw-wood lips on fresh hairline scratches
    oak_tinted = oak_tinted * (1.0 - 0.48 * oak_gouge[:, :, None]) * (1.0 - 0.24 * oak_scratch[:, :, None])
    oak_base = np.clip(oak_tinted, 0.025, 0.74)
    # Strong multi-scale roughness contrast: oily patches glossy-satin (0.26..0.38), wood pores & raw scratches matte (0.68..0.84)!
    oak_rough = np.clip(
        oak_arm_ph[:, :, 1] * 0.82 + 0.20 * oak_pores + 0.22 * oak_scratch - 0.22 * oil_comb,
        0.26, 0.84
    )
    oak_ao = np.clip(oak_arm_ph[:, :, 0] * (1.0 - 0.36 * oak_gouge - 0.24 * oak_pores - 0.16 * oak_rings), 0.30, 1.0)
    oak_orm = np.stack([oak_ao, oak_rough, np.zeros_like(oak_lum)], axis=-1)
    scar_height = _box_blur(-0.62 * oak_gouge - 0.36 * oak_scratch - 0.30 * oak_pores, radius=1)
    scratch_nrm = _sobel_normal(scar_height, 4.6)
    oak_nrm = _blend_normals(oak_nrm_ph, scratch_nrm, wa=1.32, wb=0.62)
    mats["oak_bench"] = make_pbr_mat(
        "Mat_Oak_ButcherBlock", oak_base, oak_orm, oak_nrm, normal_strength=1.12, clearcoat=0.14, coat_roughness=0.34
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

    # 7B. MACHINED BRUSHED 6061 ALUMINUM (512px directional mill grain + subtle machining scratches & 0.20..0.34 roughness wear!)
    ss_grain_raw = _fbm(512, [16, 48, 128], 721)
    # Stretch fine grain horizontally along X for authentic silky lathe/mill directional brush hairlines
    ss_streak = _box_blur(np.repeat(ss_grain_raw[:, ::8], 8, axis=1), radius=1)
    ss_macro_s = _fbm(512, [4, 12], 722)
    # Subtle workshop machining micro-scratches & handling smudges across brushed 6061 aluminum
    alum_scratch = np.zeros((512, 512), dtype=np.float32)
    rng_as = np.random.default_rng(728)
    for _ in range(44):
        ax0 = float(rng_as.uniform(0, 512))
        ay0 = float(rng_as.uniform(0, 512))
        a_ang = float(rng_as.normal(0.0, 0.24))
        a_len = int(rng_as.uniform(18, 86))
        for ast in range(a_len):
            apx = int((ax0 + math.cos(a_ang) * ast) % 512)
            apy = int((ay0 + math.sin(a_ang) * ast) % 512)
            alum_scratch[apy, apx] = max(alum_scratch[apy, apx], 0.72)
    alum_smudge = np.clip((0.42 - _fbm(512, [4, 10, 24], 729)) * 2.6, 0.0, 1.0)
    ss_silky_nrm_img = _make_image(
        "Shared_SilkySteel_512_normal",
        _sobel_normal(0.55 * ss_streak + 0.35 * ss_macro_s - 0.18 * alum_scratch, 0.95),
        "Non-Color",
    )

    alum_val = np.clip(
        0.74 + 0.075 * (ss_streak - 0.5) + 0.065 * (ss_macro_s - 0.5) + 0.03 * (stl512 - 0.5)
        + 0.045 * alum_scratch - 0.085 * alum_smudge,
        0.58, 0.85
    )
    alum_base = np.stack([alum_val * 0.97, alum_val * 0.99, alum_val * 1.02], axis=-1)
    alum_orm = np.stack([
        np.clip(0.88 + 0.12 * ss_macro_s - 0.12 * alum_smudge, 0.74, 1.0),
        np.clip(0.21 + 0.075 * (1.0 - ss_streak) + 0.055 * (1.0 - ss_macro_s) + 0.045 * alum_smudge - 0.03 * alum_scratch, 0.20, 0.34),
        np.clip(0.91 - 0.08 * alum_smudge, 0.82, 0.92),
    ], axis=-1)
    mats["brushed_alum"] = make_pbr_mat(
        "Mat_Brushed_Aluminum", np.clip(alum_base, 0.0, 0.90), alum_orm, ss_silky_nrm_img, normal_strength=0.24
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

    # 7E. BRIGHT BRUSHED 316 STAINLESS STEEL (512px authentic #ccd3da directional hairline grain, roughness ~0.24!)
    ss_val = np.clip(0.81 + 0.06 * (ss_streak - 0.5) + 0.045 * (ss_macro_s - 0.5) + 0.025 * (stl512 - 0.5), 0.72, 0.90)
    ss_base = np.stack([ss_val * 0.97, ss_val * 0.99, ss_val * 1.02], axis=-1)
    ss_orm = np.stack([
        np.clip(0.92 + 0.08 * ss_macro_s, 0.84, 1.0),
        np.clip(0.22 + 0.06 * (1.0 - ss_streak) + 0.03 * (1.0 - ss_macro_s), 0.20, 0.30),
        np.full_like(stl512, 0.92),
    ], axis=-1)
    mats["brushed_stainless"] = make_pbr_mat(
        "Mat_Brushed_Stainless_316", np.clip(ss_base, 0.0, 0.95), ss_orm, ss_silky_nrm_img, normal_strength=0.16
    )

    # 7E2. BRUSHED ALUMINUM LOWER DYNO MANIFOLD CAP TOP FACE WITH TRANSMITTED EMERALD CAUSTIC LIGHT POOL (256px radial UV!)
    # Outer vertical rim stays pure bright 6061 brushed aluminum; emerald caustic concentrates strictly under the borosilicate liquid column (r <= 0.82)!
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
    cc_alum = 0.83 + 0.05 * (lathe_g - 0.5)
    cc_base = np.stack([
        np.clip(cc_alum * (1.0 - 0.62 * caustic_pool) + 0.05 * caustic_pool, 0.08, 0.90),
        np.clip(cc_alum * (1.0 - 0.08 * caustic_pool) + 0.52 * caustic_pool, 0.14, 0.96),
        np.clip(cc_alum * (1.0 - 0.64 * caustic_pool) + 0.06 * caustic_pool, 0.08, 0.90),
    ], axis=-1)
    cc_orm = np.stack([
        np.full((S_cc, S_cc), 0.96, dtype=np.float32),
        np.clip(0.22 + 0.05 * (1.0 - lathe_g), 0.18, 0.30),
        np.clip(0.90 - 0.26 * caustic_pool, 0.58, 0.92),
    ], axis=-1)
    mats["dyno_alum_caustic"] = make_pbr_mat(
        "Mat_Dyno_Alum_Caustic", cc_base, cc_orm, _sobel_normal(lathe_g * 0.15, 0.8), normal_strength=0.14
    )
    cc_bsdf = mats["dyno_alum_caustic"].node_tree.nodes["Principled BSDF"]
    if "Emission Color" in cc_bsdf.inputs:
        cc_emit_rgb = np.stack([
            0.025 * caustic_pool,
            0.34 * caustic_pool,
            0.035 * caustic_pool,
        ], axis=-1)
        cc_emit_img = _make_image("Mat_Dyno_Alum_Caustic_emit", cc_emit_rgb, "sRGB")
        tn_ce = mats["dyno_alum_caustic"].node_tree.nodes.new("ShaderNodeTexImage")
        tn_ce.image = cc_emit_img
        mats["dyno_alum_caustic"].node_tree.links.new(tn_ce.outputs["Color"], cc_bsdf.inputs["Emission Color"])
        cc_bsdf.inputs["Emission Strength"].default_value = 0.85

    # 7F. REAL HIGH-POLY 3D WOVEN 64-WIRE STAINLESS STEEL BRAID (CYCLES-BAKED 512x512 TANGENT NORMAL + CAVITY AO!)
    braid_base, braid_orm, braid_nrm = bake_3d_braided_hose_maps(width=512, height=512)
    mats["braided_hose"] = make_pbr_mat(
        "Mat_Braided_Steel_Hose", braid_base, braid_orm, braid_nrm, normal_strength=0.96
    )

    # 7G. AGED SOLID BRASS (512px: warm antique brushed/tarnished brass patina!)
    br_tarnish = _fbm(512, [6, 18, 48], 712)
    # A metal's albedo is its reflectance color: near-uniform brass, slightly darker where tarnished.
    # Brushing and wear live in roughness and the normal map, not in albedo streaks.
    brass_base = np.clip(
        np.array([0.78, 0.62, 0.32], dtype=np.float32)
        * (0.88 + 0.12 * br_tarnish[:, :, None]) * (0.94 + 0.06 * stl512[:, :, None]),
        0.05, 0.84
    )
    brass_orm = np.stack([
        np.clip(0.76 + 0.24 * br_tarnish, 0.54, 1.0),
        np.clip(0.24 + 0.26 * (1.0 - br_tarnish) + 0.08 * (1.0 - stl512), 0.18, 0.58),
        np.clip(0.88 + 0.08 * stl512, 0.80, 0.96),
    ], axis=-1)
    mats["aged_brass"] = make_pbr_mat(
        "Mat_Aged_Brass", brass_base, brass_orm, _sobel_normal(0.55 * stl512 + 0.45 * enl512, 3.4), normal_strength=0.45
    )
    # The gauge bezel has hung on a shop bench for years: browner, duller brass with mottled brown tarnish and
    # handling grime; the lathe recesses darken further through the baked crevice AO in its vertex colors.
    gb_tarnish = np.clip(0.35 + 0.9 * (_fbm(512, [4, 12, 40], 733) - 0.5) + 0.25 * br_tarnish, 0.0, 1.0)
    gauge_brass_base = np.clip(
        np.array([0.64, 0.50, 0.29], dtype=np.float32) * (1.0 - 0.38 * gb_tarnish[:, :, None])
        * np.array([1.0, 0.97, 0.92], dtype=np.float32) ** (gb_tarnish[:, :, None] * 3.0),
        0.05, 0.80
    )
    gauge_brass_orm = np.stack([
        np.clip(0.82 - 0.10 * gb_tarnish, 0.54, 1.0),
        np.clip(0.36 + 0.26 * gb_tarnish + 0.06 * (1.0 - stl512), 0.30, 0.70),
        np.clip(0.90 - 0.10 * gb_tarnish, 0.74, 0.96),
    ], axis=-1)
    mats["gauge_brass"] = make_pbr_mat(
        "Mat_Aged_Brass_Gauge", gauge_brass_base, gauge_brass_orm, _sobel_normal(0.55 * stl512 + 0.45 * enl512, 3.4), normal_strength=0.45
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

    # 7I. DIGITAL VERNIER CALIPER: SATIN MACHINED STAINLESS (#8e969e, metalness 0.90, roughness 0.28) + DEEP MATTE LCD BEZEL & ENGRAVED MILLIMETER SCALE!
    cal_str256 = ss_streak[::2, ::2]
    cal_mac256 = ss_macro_s[::2, ::2]
    cal_smu256 = alum_smudge[::2, ::2]
    cal_body_v = np.clip(0.58 + 0.055 * (cal_str256 - 0.5) + 0.045 * (cal_mac256 - 0.5) - 0.05 * cal_smu256, 0.46, 0.66)
    cal_body_base = np.stack([
        np.clip(cal_body_v * 0.96, 0.44, 0.64),
        np.clip(cal_body_v * 1.01, 0.46, 0.66),
        np.clip(cal_body_v * 1.06, 0.48, 0.69),
    ], axis=-1)
    cal_body_orm = np.stack([
        np.clip(0.90 + 0.10 * cal_mac256, 0.78, 1.0),
        np.clip(0.26 + 0.06 * (1.0 - cal_str256) + 0.04 * (1.0 - cal_mac256), 0.24, 0.34),
        np.full((256, 256), 0.90, dtype=np.float32),
    ], axis=-1)
    mats["caliper_stainless"] = make_pbr_mat(
        "Mat_Caliper_Stainless", cal_body_base, cal_body_orm, ss_silky_nrm_img, normal_strength=0.22
    )
    mats["caliper_bezel"] = make_simple_mat("Mat_Caliper_Bezel", (0.024, 0.026, 0.030), roughness=0.62, metallic=0.08)

    # Caliper atlas: vector art from tools/label_art at 2048x1024. Top half (v 0.5..1): LCD faceplate
    # with seven-segment readout and button legends. Bottom half (v 0..0.5): beam with true-to-size
    # millimeter and inch graduations.
    S = 512
    cal_img = _load_label_art("caliper_lcd", embed_as="Mat_Caliper_LCD_albedo")
    cal_orm = np.stack([
        np.full((S, S), 0.94, dtype=np.float32),
        np.vstack([np.full((256, S), 0.28, dtype=np.float32), np.full((256, S), 0.24, dtype=np.float32)]),
        np.vstack([np.full((256, S), 0.90, dtype=np.float32), np.full((256, S), 0.05, dtype=np.float32)]),
    ], axis=-1)
    mats["caliper_lcd"] = make_pbr_mat(
        "Mat_Caliper_LCD", cal_img, cal_orm, ss_silky_nrm_img, normal_strength=0.16, clearcoat=0.16, coat_roughness=0.16
    )

    # 7J. CRISP FINE-GRAIN BEAD-BLASTED SAND-CAST ENGINE ALUMINUM (512px tight millimeter-scale sand-cast micro-grain, ZERO wavy blotches!)
    eng_patina = _fbm(512, [16, 48], 713)
    eng_fine = _fbm(512, [64, 144, 256], 723)
    eng_pit = _fbm(512, [128, 256], 729)
    eng_oil_seam = np.clip((0.30 - eng_patina) * 1.4, 0.0, 1.0)
    eng_v = np.clip(
        0.55 + 0.032 * (eng_patina - 0.5) + 0.052 * (eng_fine - 0.5) - 0.038 * (eng_pit - 0.5),
        0.44, 0.64
    ) * (1.0 - 0.14 * eng_oil_seam)
    eng_base = np.stack([
        np.clip(eng_v * 0.98, 0.38, 0.66),
        np.clip(eng_v * 0.99, 0.39, 0.67),
        np.clip(eng_v * 1.00, 0.40, 0.68),
    ], axis=-1)
    eng_orm = np.stack([
        np.clip(0.82 + 0.18 * eng_fine - 0.10 * eng_oil_seam, 0.64, 1.0),
        np.clip(0.38 + 0.10 * (1.0 - eng_fine) + 0.08 * (1.0 - eng_pit) - 0.06 * eng_oil_seam, 0.32, 0.58),
        np.clip(0.84 - 0.12 * eng_oil_seam, 0.68, 0.88),
    ], axis=-1)
    eng_nrm = _sobel_normal(0.06 * eng_patina + 0.50 * eng_fine + 0.44 * eng_pit, 2.2)
    mats["cast_alum_engine"] = make_pbr_mat(
        "Mat_Cast_Alum_Engine", eng_base, eng_orm, eng_nrm, normal_strength=0.40
    )
    mats["rusty_bolt"] = make_simple_mat("Mat_Rusty_Bolt", (0.24, 0.10, 0.045), roughness=0.78, metallic=0.34)
    mats["wire_yellow"] = make_simple_mat("Mat_Wire_Yellow", (0.42, 0.32, 0.07), roughness=0.58, metallic=0.0)
    mats["wire_blue"] = make_simple_mat("Mat_Wire_Blue", (0.06, 0.14, 0.30), roughness=0.58, metallic=0.0)
    mats["wire_green"] = make_simple_mat("Mat_Wire_Green", (0.07, 0.20, 0.10), roughness=0.58, metallic=0.0)

    # 7J2. WEATHERED FINNED ALUMINUM CROSS-FLOW RADIATOR CORE (256px crisp horizontal tubes + louvered fins + road-grime & bent-fin wear!)
    S = 256
    yy_r = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None]
    xx_r = np.linspace(0.0, 1.0, S, dtype=np.float32)[None, :]
    rad_grime = _fbm(S, [4, 14, 38], 716)
    rad_bend_n = _fbm(S, [10, 26], 717)
    # Subtle localized bent-fin patches & horizontal road-grime bands across lower/mid core
    bent_mask = np.clip((rad_bend_n - 0.72) * 8.0, 0.0, 1.0)
    grime_band = np.clip((0.46 - rad_grime) * 2.8, 0.0, 1.0) * (0.55 + 0.45 * (1.0 - yy_r))
    rad_tube = (np.abs(((yy_r * 38.0) % 1.0) - 0.5) < 0.18).astype(np.float32)
    fin_phase = xx_r * 2.0 * math.pi * 108.0 + bent_mask * 2.6 * np.sin(yy_r * 24.0)
    rad_fin = np.clip(0.5 + 0.5 * np.sin(fin_phase), 0.0, 1.0) ** 1.4
    # Deep recessed louvers between horizontal cooling tubes (high-contrast fin troughs!)
    h_rad = 0.78 * rad_tube + (1.0 - rad_tube) * (0.12 + 0.62 * rad_fin * (1.0 - 0.55 * bent_mask))
    rad_v = np.clip((0.08 + 0.48 * h_rad) * (0.88 - 0.42 * grime_band) + 0.08 * bent_mask, 0.04, 0.66)
    rad_base = np.stack([rad_v * 0.96, rad_v * 0.98, rad_v * 1.01], axis=-1)
    rad_orm = np.stack([
        np.clip(0.18 + 0.72 * h_rad - 0.16 * grime_band, 0.12, 0.94),
        np.clip(0.32 + 0.38 * (1.0 - h_rad) + 0.18 * grime_band, 0.26, 0.88),
        np.clip(0.86 - 0.34 * grime_band - 0.18 * (1.0 - h_rad), 0.38, 0.90),
    ], axis=-1)
    mats["radiator_fins"] = make_pbr_mat(
        "Mat_Radiator_Alum_Fins", rad_base, rad_orm, _sobel_normal(h_rad, 4.2), normal_strength=0.82
    )

    # 7J3. SEMI-TRANSLUCENT YELLOWED-POLYETHYLENE COOLANT OVERFLOW RESERVOIR (192px milky amber HDPE + crisp horizontal emerald coolant level + MIN/MAX ribs!)
    S = 192
    yy_ov = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None]
    xx_ov = np.linspace(0.0, 1.0, S, dtype=np.float32)[None, :]
    ov_n = _fbm(S, [6, 18, 48], 717)
    ov_grime = np.clip((0.42 - _fbm(S, [5, 16, 42], 718)) * 2.2, 0.0, 1.0)
    # Subtle neck/bottom oil-dust accumulation + faint horizontal emerald coolant level line at v=0.60 (visible above steel bracket!)
    ov_edge_dust = (np.clip((0.18 - yy_ov) * 5.0, 0.0, 1.0) + np.clip((yy_ov - 0.86) * 5.0, 0.0, 1.0)) * (0.45 + 0.55 * ov_grime)
    ov_fill = np.clip((0.60 - yy_ov) * 28.0, 0.0, 1.0)
    ov_meniscus = np.exp(-((yy_ov - 0.60) / 0.014) ** 2)
    ov_rib = (np.exp(-((yy_ov - 0.36) / 0.010) ** 2) + np.exp(-((yy_ov - 0.70) / 0.010) ** 2)).astype(np.float32)
    # Warm yellowed translucent HDPE above fluid; subtle muted emerald glow seen through frosted polyethylene below fluid line
    ov_poly = np.array([0.58, 0.52, 0.37], dtype=np.float32)[None, None, :] * (0.88 + 0.16 * (ov_n[:, :, None] - 0.5))
    ov_coolant = np.array([0.07, 0.27, 0.13], dtype=np.float32)[None, None, :] * (0.86 + 0.20 * (ov_n[:, :, None] - 0.5))
    ov_base = ov_poly * (1.0 - 0.46 * ov_fill[:, :, None]) + ov_coolant * (0.46 * ov_fill[:, :, None])
    ov_base = ov_base * (1.0 - 0.16 * ov_meniscus[:, :, None]) + np.array([0.05, 0.32, 0.14], dtype=np.float32) * (0.16 * ov_meniscus[:, :, None])
    ov_base = ov_base * (1.0 - 0.34 * ov_edge_dust[:, :, None]) + np.array([0.11, 0.10, 0.08], dtype=np.float32) * (0.24 * ov_edge_dust[:, :, None])
    ov_orm = np.stack([
        np.clip(0.84 + 0.16 * ov_n - 0.20 * ov_edge_dust, 0.56, 1.0),
        np.clip(0.36 + 0.16 * (1.0 - ov_n) + 0.18 * ov_edge_dust, 0.28, 0.66),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["overflow_tank"] = make_pbr_mat(
        "Mat_Overflow_Tank", np.clip(ov_base, 0.04, 0.68), ov_orm, _sobel_normal(0.62 * ov_n + 0.38 * ov_rib, 1.8), normal_strength=0.34, clearcoat=0.22, coat_roughness=0.28
    )

    # 7J4. MOLDED CHARCOAL FIBERGLASS UNDER-HOOD INSULATION BLANKET (192px matted acoustic fibers, lifted dark-charcoal tone!)
    S = 192
    hi_n1 = _fbm(S, [8, 24, 64, 128], 725)
    hi_n2 = _fbm(S, [4, 12, 32], 726)
    hi_soot = np.clip((0.42 - hi_n2) * 2.2, 0.0, 1.0)
    hi_v = np.clip((0.155 + 0.042 * (hi_n1 - 0.5)) * (1.0 - 0.30 * hi_soot), 0.105, 0.215)
    hi_base = np.stack([hi_v * 1.00, hi_v * 0.99, hi_v * 0.97], axis=-1)
    hi_orm = np.stack([
        np.clip(0.78 + 0.22 * hi_n1 - 0.16 * hi_soot, 0.50, 1.0),
        np.clip(0.88 + 0.08 * (1.0 - hi_n1) - 0.08 * hi_soot, 0.78, 0.97),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["hood_insulation"] = make_pbr_mat(
        "Mat_Hood_Insulation", hi_base, hi_orm, _sobel_normal(0.65 * hi_n1 + 0.35 * hi_n2, 2.6), normal_strength=0.56
    )

    # 7J5. GLASS-FILLED MOLDED CHARCOAL NYLON (128px radiator end tank, cooling-fan shroud, timing cover, strut dust bellows)
    S = 128
    ny_micro = _fbm(S, [12, 32, 64], 731)
    ny_dust = np.clip((_fbm(S, [4, 12, 28], 732) - 0.42) * 2.2, 0.0, 1.0)
    ny_oil = np.clip((0.36 - _fbm(S, [4, 10], 733)) * 2.4, 0.0, 1.0)
    ny_v = np.clip(0.095 + 0.020 * (ny_micro - 0.5) + 0.042 * ny_dust - 0.020 * ny_oil, 0.068, 0.155)
    ny_base = np.stack([ny_v * 0.98, ny_v * 0.99, ny_v * 1.02], axis=-1)
    ny_orm = np.stack([
        np.clip(0.82 + 0.18 * ny_micro - 0.16 * ny_oil, 0.56, 1.0),
        np.clip(0.56 + 0.14 * ny_dust + 0.08 * (1.0 - ny_micro) - 0.14 * ny_oil, 0.42, 0.78),
        np.full((S, S), 0.04, dtype=np.float32),
    ], axis=-1)
    mats["molded_nylon"] = make_pbr_mat(
        "Mat_Molded_Black_Nylon", ny_base, ny_orm, _sobel_normal(0.70 * ny_micro + 0.30 * ny_dust, 2.2), normal_strength=0.46
    )

    # 7J6. MANDREL-WRAPPED BRAIDED EPDM RUBBER COOLANT & INTAKE HOSE (128px matte-satin roughness 0.62-0.78 + dusty charcoal!)
    S = 128
    yy_ep = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None]
    xx_ep = np.linspace(0.0, 1.0, S, dtype=np.float32)[None, :]
    ep_grain = _fbm(S, [10, 28, 64], 735)
    ep_dust = np.clip((_fbm(S, [3, 9, 24], 736) - 0.40) * 2.2, 0.0, 1.0)
    # Subtle mandrel cloth-wrap diagonal impression & fine braided reinforcement weave beneath EPDM jacket
    ep_braid = 0.5 + 0.26 * np.sin((xx_ep * 18.0 + yy_ep * 18.0) * 2.0 * math.pi) + 0.24 * np.sin((xx_ep * 18.0 - yy_ep * 18.0) * 2.0 * math.pi)
    ep_wrap = 0.5 + 0.5 * np.sin(yy_ep * 28.0 * 2.0 * math.pi + 0.6 * ep_grain)
    ep_h = 0.42 * ep_braid + 0.28 * ep_wrap + 0.30 * ep_grain
    ep_v = np.clip(0.082 + 0.018 * (ep_h - 0.5) + 0.044 * ep_dust, 0.058, 0.145)
    ep_base = np.stack([ep_v * 1.01, ep_v * 1.00, ep_v * 0.97], axis=-1)
    ep_orm = np.stack([
        np.clip(0.78 + 0.22 * ep_h, 0.56, 1.0),
        np.clip(0.64 + 0.12 * ep_dust + 0.06 * (1.0 - ep_h), 0.62, 0.80),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["epdm_hose"] = make_pbr_mat(
        "Mat_EPDM_Rubber_Hose", ep_base, ep_orm, _sobel_normal(ep_h, 2.6), normal_strength=0.58
    )

    # 7J7. WEATHERED STAMPED STAINLESS 16-PSI RADIATOR PRESSURE CAP CROWN (256px brushed steel + stamped ring + vector warning lettering!)
    S = 256
    yy_rc, xx_rc = np.meshgrid(np.linspace(-1.0, 1.0, S, dtype=np.float32), np.linspace(-1.0, 1.0, S, dtype=np.float32), indexing="ij")
    rr_rc = np.sqrt(xx_rc * xx_rc + yy_rc * yy_rc)
    rc_n = _fbm(S, [8, 24, 56], 742)
    rc_grime = np.clip((0.46 - _fbm(S, [4, 14], 743)) * 2.6, 0.0, 1.0)
    rc_groove = np.exp(-((rr_rc - 0.72) / 0.045) ** 2) + 0.6 * np.exp(-((rr_rc - 0.88) / 0.035) ** 2)
    rc_radial = 0.5 + 0.5 * np.sin(rr_rc * 68.0 + 1.8 * rc_n)
    rc_v = np.clip((0.46 + 0.14 * (rc_radial - 0.5) + 0.10 * (rc_n - 0.5)) * (1.0 - 0.42 * rc_grime) - 0.16 * rc_groove, 0.10, 0.68)
    rc_base = np.stack([rc_v * 0.99, rc_v * 0.97, rc_v * 0.92], axis=-1)
    # Subtle weathered red caution band & dark stamped "16 PSI / 1.1 BAR" text
    red_ring = ((rr_rc > 0.56) & (rr_rc < 0.66)).astype(np.float32) * (0.55 + 0.45 * rc_n)
    rc_base = rc_base * (1.0 - 0.62 * red_ring[:, :, None]) + np.array([0.38, 0.06, 0.04], dtype=np.float32) * (0.62 * red_ring[:, :, None])
    # The crown UV runs v toward +Z (seen from above, image-up points at the viewer), so flip the rows.
    rc_tm = _load_label_mask("mask_rad_cap", S, S)[::-1] * 0.75
    _HQ_JPEG_IMAGES.update(("Mat_Radiator_Cap_16PSI_albedo", "Mat_Radiator_Cap_16PSI_normal"))
    rc_base = rc_base * (1.0 - 0.68 * rc_tm[:, :, None]) + np.array([0.07, 0.07, 0.07], dtype=np.float32) * (0.68 * rc_tm[:, :, None])
    rc_h = np.clip(0.55 + 0.12 * rc_n - 0.42 * rc_groove - 0.24 * rc_tm, 0.0, 1.0)
    rc_orm = np.stack([
        np.clip(0.86 - 0.36 * rc_groove - 0.20 * rc_grime, 0.34, 1.0),
        np.clip(0.32 + 0.24 * rc_grime + 0.18 * red_ring + 0.14 * (1.0 - rc_n), 0.24, 0.76),
        np.clip(0.86 - 0.58 * red_ring - 0.30 * rc_grime, 0.18, 0.90),
    ], axis=-1)
    mats["rad_cap_16psi"] = make_pbr_mat(
        "Mat_Radiator_Cap_16PSI", np.clip(rc_base, 0.04, 0.72), rc_orm, _sobel_normal(rc_h, 2.8), normal_strength=0.58
    )

    # 7J8. WEATHERED TRANSLUCENT-BLUE KNURLED COOLANT RESERVOIR CAP (128px satin polypropylene + dusty knurl valleys!)
    S = 128
    yy_cb = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None]
    xx_cb = np.linspace(0.0, 1.0, S, dtype=np.float32)[None, :]
    cb_n = _fbm(S, [8, 24, 56], 746)
    cb_dust = np.clip((_fbm(S, [4, 12], 747) - 0.48) * 2.2, 0.0, 1.0)
    cb_knurl = 0.5 + 0.5 * np.sin(xx_cb * 24.0 * 2.0 * math.pi)
    cb_ring = np.exp(-((yy_cb - 0.82) / 0.06) ** 2)
    # Desaturated translucent-blue automotive cap (no cartoon neon cyan!) with dusty matte recesses
    cb_base = np.stack([
        np.clip(0.036 + 0.016 * cb_knurl + 0.048 * cb_dust + 0.010 * (cb_n - 0.5), 0.018, 0.14),
        np.clip(0.118 + 0.032 * cb_knurl + 0.044 * cb_dust + 0.014 * (cb_n - 0.5), 0.055, 0.24),
        np.clip(0.245 + 0.055 * cb_knurl + 0.030 * cb_dust + 0.022 * (cb_n - 0.5), 0.120, 0.38),
    ], axis=-1)
    cb_orm = np.stack([
        np.clip(0.74 + 0.26 * cb_knurl - 0.14 * cb_dust, 0.48, 1.0),
        np.clip(0.36 + 0.18 * (1.0 - cb_knurl) + 0.16 * cb_dust, 0.30, 0.68),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["coolant_cap_blue"] = make_pbr_mat(
        "Mat_Coolant_Cap_Blue", cb_base, cb_orm, _sobel_normal(0.55 * cb_knurl + 0.25 * cb_ring + 0.20 * cb_n, 2.2), normal_strength=0.46, clearcoat=0.30, coat_roughness=0.26
    )

    # 7J9. MATTE RIBBED EPDM SERPENTINE BELT WITH FADED WHITE PRINTED PART-NUMBER WEAR (512x128px!)
    Sw, Sh = 512, 128
    yy_sb = np.linspace(0.0, 1.0, Sh, dtype=np.float32)[:, None]
    xx_sb = np.linspace(0.0, 1.0, Sw, dtype=np.float32)[None, :]
    sb_n = _fbm(Sw, [8, 24, 64], 750)[:Sh, :]
    sb_weave = 0.5 + 0.25 * np.sin(xx_sb * 140.0 * math.pi) + 0.25 * np.sin(yy_sb * 44.0 * math.pi)
    sb_ribs = np.broadcast_to(0.5 + 0.5 * np.sin(yy_sb * 6.0 * 2.0 * math.pi), (Sh, Sw))
    sb_v = np.clip(0.018 + 0.008 * (sb_weave - 0.5) + 0.009 * (sb_n - 0.5) + 0.008 * sb_ribs, 0.010, 0.048)
    sb_base = np.stack([sb_v * 1.00, sb_v * 0.99, sb_v * 0.96], axis=-1)
    # Faded worn off-white printed part-number stencil along outer back of belt
    sb_wear = np.clip(0.28 + 0.55 * sb_n, 0.0, 0.72)
    sb_tm = _load_label_mask("mask_belt", Sw, Sh) * sb_wear
    _HQ_JPEG_IMAGES.add("Mat_Serpentine_Belt_albedo")
    sb_base = np.clip(sb_base + sb_tm[:, :, None] * np.array([0.28, 0.27, 0.24], dtype=np.float32), 0.010, 0.36)
    sb_orm = np.stack([
        np.clip(0.76 + 0.24 * sb_ribs, 0.54, 1.0),
        np.clip(0.74 + 0.10 * (1.0 - sb_weave) + 0.06 * sb_tm, 0.68, 0.88),
        np.zeros((Sh, Sw), dtype=np.float32),
    ], axis=-1)
    mats["serpentine_belt"] = make_pbr_mat(
        "Mat_Serpentine_Belt", sb_base, sb_orm, _sobel_normal(0.55 * sb_ribs + 0.30 * sb_weave + 0.15 * sb_n, 2.6), normal_strength=0.58
    )

    # 7J10. SATIN DUST-COATED DARK-CHARCOAL/SLATE-GRAY UNDER-HOOD STAMPED PAINT (#3b4048 under shop exposure, roughness 0.48-0.62, metalness 0.35!)
    S = 128
    uh_n = _fbm(S, [8, 24, 56], 756)
    uh_dust = np.clip((_fbm(S, [3, 10, 26], 757) - 0.38) * 2.1, 0.0, 1.0)
    # Rich dark charcoal-slate painted steel (#3b4048 appearance under exposure, warm neutral dust film, NEVER washed pale blue!)
    uh_base = np.stack([
        np.clip(0.155 + 0.018 * (uh_n - 0.5) + 0.036 * uh_dust, 0.130, 0.220),
        np.clip(0.164 + 0.020 * (uh_n - 0.5) + 0.034 * uh_dust, 0.138, 0.228),
        np.clip(0.178 + 0.022 * (uh_n - 0.5) + 0.030 * uh_dust, 0.150, 0.240),
    ], axis=-1)
    uh_orm = np.stack([
        np.clip(0.84 + 0.16 * uh_n - 0.12 * uh_dust, 0.62, 1.0),
        np.clip(0.50 + 0.09 * uh_dust + 0.04 * (1.0 - uh_n), 0.48, 0.62),
        np.clip(0.35 - 0.07 * uh_dust, 0.28, 0.38),
    ], axis=-1)
    mats["car_hood_under"] = make_pbr_mat(
        "Mat_Car_Hood_Underside", uh_base, uh_orm, _sobel_normal(0.65 * uh_n + 0.35 * uh_dust, 1.2), normal_strength=0.22, clearcoat=0.0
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

    # 7L. CRYSTAL-CLEAR FLUTED AUTOMOTIVE HEADLIGHT GLASS LENS (256px optical prismatic flutes over 3D chrome reflector bowls!)
    S = 256
    yy = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, S, dtype=np.float32)[None, :]
    flute_hl = 0.5 + 0.34 * np.sin(xx * 2.0 * math.pi * 24.0) + 0.12 * np.sin(yy * 2.0 * math.pi * 10.0)
    rim_mask = np.clip(np.minimum(np.minimum(xx, 1.0 - xx), np.minimum(yy, 1.0 - yy)) * 12.0, 0.0, 1.0)
    hl_v = np.clip(0.76 + 0.16 * flute_hl * rim_mask, 0.66, 0.94)
    hl_base = np.stack([hl_v * 0.94, hl_v * 0.97, hl_v * 1.02], axis=-1)
    hl_orm = np.stack([
        np.full((S, S), 0.98, dtype=np.float32),
        np.clip(0.04 + 0.05 * (1.0 - rim_mask), 0.03, 0.12),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["headlight_multi"] = make_pbr_mat(
        "Mat_Headlight_Multi", hl_base, hl_orm, _sobel_normal(flute_hl, 2.8), normal_strength=0.48, clearcoat=1.0, coat_roughness=0.02
    )
    hl_bsdf = mats["headlight_multi"].node_tree.nodes["Principled BSDF"]
    hl_bsdf.inputs["Alpha"].default_value = 0.30
    if hasattr(mats["headlight_multi"], "blend_method"):
        mats["headlight_multi"].blend_method = "BLEND"
    if "Transmission Weight" in hl_bsdf.inputs:
        hl_bsdf.inputs["Transmission Weight"].default_value = 0.92
        hl_bsdf.inputs["IOR"].default_value = 1.52

    # Grounded Cycles-baked Contact AO + Wet Oil Stain Puddle Decal Materials
    mats["contact_ao"] = make_contact_ao_mat()
    mats["oil_stain"] = make_oil_stain_mat()
    mats["floor_patina"] = make_floor_patina_mat()
    mats["drain_sump"] = make_simple_mat("Mat_Floor_Drain_Sump", (0.008, 0.008, 0.009), roughness=0.96, metallic=0.0)

    # 8. CHARCOAL-SLATE SILICONE MAGNETIC ASSEMBLY MAT (1024px with lighter O-ring pockets & crisp top-row slot tags)
    S = 1024
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    gx_m = -0.43 + x * 0.86
    gz_m = -2.23 - y * 0.50
    m_grain = _fbm(S, [24, 64, 128], 81)
    gx = np.abs(((x * 20.0) % 1.0) - 0.5)
    gy = np.abs(((y * 12.0) % 1.0) - 0.5)
    grid_line = ((gx > 0.484) | (gy > 0.484)).astype(np.float32) * ((gx_m > -0.340) & (gx_m < 0.295) & (gz_m > -2.565) & (gz_m < -2.265))
    comp_l = (gx_m > -0.420) & (gx_m < -0.356) & (gz_m > -2.715) & (gz_m < -2.245)
    comp_r = (gx_m > 0.309) & (gx_m < 0.420) & (gz_m > -2.715) & (gz_m < -2.245)
    comp_div = np.zeros((S, S), dtype=bool)
    for dz_d in (-2.585, -2.495, -2.405, -2.330):
        comp_div |= (np.abs(gz_m - dz_d) < 0.004) & (comp_l | comp_r)
    comp_well = (comp_l | comp_r) & (~comp_div)
    b_x = np.minimum(x, 1.0 - x)
    b_y = np.minimum(y, 1.0 - y)
    border = ((np.abs(b_x - 0.020) < 0.004) | (np.abs(b_y - 0.028) < 0.004)).astype(np.float32)

    # Subtle lighter charcoal circular molded pocket recesses under O-ring slots 11 & 15 so black rubber rings pop crisply
    oring_pocket = np.zeros((S, S), dtype=np.float32)
    oring_rim = np.zeros((S, S), dtype=np.float32)
    for or_cx, or_cz, or_rad in ((0.012, -2.650, 0.033), (0.360, -2.650, 0.041)):
        rn = np.sqrt(((gx_m - or_cx) / or_rad) ** 2 + ((gz_m - or_cz) / or_rad) ** 2)
        oring_pocket = np.maximum(oring_pocket, np.clip((0.96 - rn) / 0.10, 0.0, 1.0))
        oring_rim = np.maximum(oring_rim, np.exp(-((rn - 0.99) / 0.045) ** 2))
    comp_well = comp_well & (oring_pocket < 0.15)

    # Crisp high-contrast silkscreened top-row bay separator ticks & slot index tags (5..15)
    tag_bg = np.zeros((S, S), dtype=np.float32)
    tag_frame = np.zeros((S, S), dtype=np.float32)
    tag_ink = np.zeros((S, S), dtype=np.float32)
    top_slots = [
        ("5", -0.3905), ("6", -0.3265), ("7", -0.2585), ("8", -0.1870), ("9", -0.1360),
        ("10", -0.0740), ("11", 0.0120), ("12", 0.0935), ("13", 0.1740), ("14", 0.2515), ("15", 0.3600),
    ]
    # Subtle top-row index rule and bay dividers separating slots 5..15
    bay_rule = ((np.abs(gz_m - (-2.593)) < 0.0009) & (gx_m > -0.415) & (gx_m < 0.415)).astype(np.float32)
    for ti in range(len(top_slots) - 1):
        mid_x = 0.5 * (top_slots[ti][1] + top_slots[ti + 1][1])
        bay_rule = np.maximum(bay_rule, ((np.abs(gx_m - mid_x) < 0.0009) & (gz_m > -2.712) & (gz_m < -2.593)).astype(np.float32))

    _GLYPHS = {
        "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
        "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
        "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
        "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
        "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
        "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
        "6": ("01110", "10000", "11110", "10001", "10001", "10001", "01110"),
        "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
        "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
        "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    }
    tag_cz = -2.576
    for lbl, sx_t in top_slots:
        hw = 0.0145 if len(lbl) == 1 else 0.0175
        hh = 0.0102
        dx_t = np.abs(gx_m - sx_t)
        dz_t = np.abs(gz_m - tag_cz)
        in_pill = (dx_t <= hw) & (dz_t <= hh)
        in_inner = (dx_t <= hw - 0.0014) & (dz_t <= hh - 0.0013)
        tag_bg[in_pill] = 1.0
        tag_frame[in_pill & (~in_inner)] = 1.0
        # Render bold crisp silkscreen digits centered in the tag pill (gr=0 is top = more negative gz = higher row!)
        cell_w = 0.0022
        cell_h = 0.0020
        char_step = 6.2 * cell_w
        total_w = len(lbl) * 5.0 * cell_w + (len(lbl) - 1) * 1.2 * cell_w
        x_start = sx_t - 0.5 * total_w
        for ci, ch in enumerate(lbl):
            glyph = _GLYPHS[ch]
            ch_x0 = x_start + ci * char_step
            for gr in range(7):
                # gr=0 is top of glyph -> most negative gz; gr=6 is bottom -> least negative gz
                gy_c = tag_cz + (gr - 3.0) * cell_h
                for gc in range(5):
                    if glyph[gr][gc] == "1":
                        gx_c = ch_x0 + (gc + 0.5) * cell_w
                        px_hit = (np.abs(gx_m - gx_c) <= cell_w * 0.58) & (np.abs(gz_m - gy_c) <= cell_h * 0.58)
                        tag_ink[px_hit] = 1.0
    # Slight smooth anti-aliasing on silkscreen ink for crisp mipmap readability
    tag_ink = np.clip(_box_blur(tag_ink, radius=1) * 1.15, 0.0, 1.0)

    mat_v = (
        0.016 + 0.005 * (m_grain - 0.5)
        + 0.016 * grid_line
        + 0.024 * border
        - 0.005 * comp_well.astype(np.float32)
        + 0.148 * oring_pocket
        + 0.040 * oring_rim
        + 0.085 * bay_rule
    )
    mat_r = mat_v * 0.94
    mat_g = mat_v * 0.98
    mat_b = mat_v * 1.08
    # Apply dark recessed tag badge, crisp slate outline, and bright warm-white silkscreened numerals
    mat_r = np.where(tag_bg > 0.5, 0.022, mat_r)
    mat_g = np.where(tag_bg > 0.5, 0.024, mat_g)
    mat_b = np.where(tag_bg > 0.5, 0.028, mat_b)
    mat_r = np.where(tag_frame > 0.5, 0.34, mat_r)
    mat_g = np.where(tag_frame > 0.5, 0.36, mat_g)
    mat_b = np.where(tag_frame > 0.5, 0.40, mat_b)
    mat_r = mat_r * (1.0 - tag_ink) + 0.86 * tag_ink
    mat_g = mat_g * (1.0 - tag_ink) + 0.85 * tag_ink
    mat_b = mat_b * (1.0 - tag_ink) + 0.80 * tag_ink
    mat_base = np.stack([np.clip(mat_r, 0.0, 1.0), np.clip(mat_g, 0.0, 1.0), np.clip(mat_b, 0.0, 1.0)], axis=-1)
    mat_orm = np.stack([
        np.clip(0.95 - 0.22 * comp_well.astype(np.float32) - 0.06 * oring_rim, 0.68, 1.0),
        np.clip(0.86 + 0.07 * (1.0 - m_grain) - 0.08 * border + 0.04 * oring_pocket - 0.08 * tag_ink, 0.70, 0.96),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    h_mat = 0.5 * m_grain - 0.40 * comp_well.astype(np.float32) + 0.28 * border - 0.35 * oring_pocket + 0.24 * oring_rim - 0.14 * tag_bg + 0.16 * tag_ink
    mats["assembly_mat"] = make_pbr_mat(
        "Mat_Magnetic_Assembly_Mat", mat_base, mat_orm, _height_to_normal(h_mat, 2.2), normal_strength=0.45
    )
    _HQ_JPEG_IMAGES.add("Mat_Magnetic_Assembly_Mat_albedo")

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

    # 9b. Kraft board (_kraft_maps): the tiled liner, the shipping box's printed long wall, and the fluted cut edges
    kb, ko, kh, _ = _kraft_maps(512, 512, KRAFT_TILE, KRAFT_TILE, 301)
    mats["kraft"] = make_pbr_mat("Mat_Kraft_Board", kb, ko, _height_to_normal(kh, 1.6), normal_strength=0.40)
    art = _load_label_art("box_print")[:, :, 0]  # 768 x 1536, black ink on white
    ink = 1.0 - art.repeat(2, 0).repeat(2, 1).reshape(512, 3, 1024, 3).mean(axis=(1, 3))
    pb, po, ph, pm = _kraft_maps(512, 1024, SHIP_BOX[0], SHIP_BOX[2] - BOARD_T, 302)
    ink = np.clip(ink * (0.78 + 0.30 * pm), 0.0, 1.0)  # flexo ink sits unevenly on the rough liner
    pb = pb * (1.0 - 0.86 * ink[:, :, None])
    po[:, :, 1] -= 0.10 * ink
    mats["kraft_print"] = make_pbr_mat("Mat_Kraft_Board_Print", pb, po, _height_to_normal(ph, 1.6), normal_strength=0.40)
    _HQ_JPEG_IMAGES.add("Mat_Kraft_Board_Print_albedo")
    eu = (np.arange(256, dtype=np.float32)[None, :] + 0.5) / 256 * 4.0
    ev = (np.arange(32, dtype=np.float32)[:, None] + 0.5) / 32
    solid = ((ev < 0.11) | (ev > 0.89) | (np.abs(ev - (0.5 + 0.36 * np.sin(2.0 * math.pi * eu))) < 0.05)).astype(np.float32)
    eb = np.stack([0.20 + 0.52 * solid, 0.14 + 0.48 * solid, 0.09 + 0.36 * solid], axis=-1)
    eo = np.stack([0.55 + 0.45 * solid, np.full_like(solid, 0.95), np.zeros_like(solid)], axis=-1)
    mats["kraft_edge"] = make_pbr_mat("Mat_Kraft_Board_Edge", eb, eo, _height_to_normal(solid, 1.2), normal_strength=0.5)
    mats["packing_tape"] = make_simple_mat("Mat_Packing_Tape", (0.42, 0.22, 0.075), roughness=0.14, metallic=0.0,
                                           alpha=0.82, clearcoat=0.45, coat_roughness=0.08)
    sheet_n = _height_to_normal(_fbm(64, [4, 12], 305), 0.3)
    for key, art_name, rough in (("ship_label", "ship_label", 0.55), ("ship_card", "ship_card", 0.78)):
        mat_name = "Mat_" + "".join(w.capitalize() for w in key.split("_"))
        img = _load_label_art(art_name, embed_as=mat_name + "_albedo")
        orm = np.stack([np.ones((64, 64)), np.full((64, 64), rough), np.zeros((64, 64))], axis=-1).astype(np.float32)
        mats[key] = make_pbr_mat(mat_name, img, orm, sheet_n, normal_strength=0.1)

    # 10. STAINED ENGINEERING DRAWING: THERMOLOCK-82 CROSS-SECTION (1536px vector print, 512px paper normal)
    S = 512
    p_tex = _fbm(S, [6, 16, 48], 101)
    bp_base = _load_label_art("blueprint_paper", embed_as="Mat_Blueprint_Paper_albedo")
    bp_orm = np.stack([
        np.full((S, S), 0.95, dtype=np.float32),
        np.full((S, S), 0.88, dtype=np.float32),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["blueprint_paper"] = make_pbr_mat(
        "Mat_Blueprint_Paper", bp_base, bp_orm, _height_to_normal(p_tex, 0.9), normal_strength=0.28
    )

    # 11. BOURDON PRESSURE GAUGE DIAL FACE (2048px vector print from tools/label_art: dual psi/bar scale,
    #     maker's mark, serial number and accuracy class; 512px matte-enamel roughness & normal)
    S = 512
    yy = np.linspace(-1.0, 1.0, S, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, S, dtype=np.float32)[None, :]
    rr = np.sqrt(xx * xx + yy * yy)
    g_n = _fbm(S, [6, 18, 48, 128], 111)
    rim_vig = np.clip(1.0 - np.maximum(0.0, rr - 0.80) * 1.25, 0.72, 1.0)
    dial_img = _load_label_art("dyno_dial", embed_as="Mat_Dyno_Gauge_Dial_albedo")
    dg_orm = np.stack([
        np.clip(0.90 + 0.10 * rim_vig, 0.72, 1.0),
        np.clip(0.52 + 0.10 * (1.0 - g_n), 0.46, 0.66),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["dyno_dial"] = make_pbr_mat(
        "Mat_Dyno_Gauge_Dial", dial_img, dg_orm, _height_to_normal(g_n, 0.30), normal_strength=0.10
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

    # 13. METALLIC DARK GRAPHITE-SLATE GARAGE-DUSTED SEDAN PAINT (256px, rich dark charcoal-slate with natural fluorescent sheen!)
    S = 256
    cp_n = _fbm(S, [16, 48, 128], 131)
    cp_dust = _fbm(S, [4, 12, 32], 132)
    cp_base = np.stack([
        np.clip(0.112 + 0.016 * (cp_n - 0.5) + 0.020 * cp_dust, 0.090, 0.165),
        np.clip(0.122 + 0.018 * (cp_n - 0.5) + 0.020 * cp_dust, 0.098, 0.175),
        np.clip(0.138 + 0.020 * (cp_n - 0.5) + 0.018 * cp_dust, 0.112, 0.192),
    ], axis=-1)
    cp_orm = np.stack([
        np.ones((S, S), dtype=np.float32),
        np.clip(0.24 + 0.09 * (1.0 - cp_n) + 0.07 * cp_dust, 0.22, 0.38),
        np.full((S, S), 0.40, dtype=np.float32),
    ], axis=-1)
    mats["car_paint"] = make_pbr_mat(
        "Mat_Car_Charcoal_Paint", cp_base, cp_orm, _height_to_normal(cp_n, 0.22), normal_strength=0.05, clearcoat=0.76, coat_roughness=0.14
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
    mats["chrome"] = make_simple_mat("Mat_Chrome_Steel", (0.82, 0.84, 0.88), roughness=0.14, metallic=0.96)
    # 16B. Satin Anisotropic Brushed & Crescent-Rippled 6061 Aluminum TIG Weld Bead PBR (matched to 6061 aluminum tone, subtle warm HAZ!)
    S_tw = 128
    yy_tw = np.linspace(0.0, 1.0, S_tw, dtype=np.float32)[:, None]
    xx_tw = np.linspace(0.0, 1.0, S_tw, dtype=np.float32)[None, :]
    tw_n = _fbm(S_tw, [8, 24, 64], 766)
    tw_crescent = 0.5 + 0.5 * np.sin((yy_tw * 12.0 + 0.55 * np.cos(xx_tw * math.pi * 2.0)) * 2.0 * math.pi)
    tw_brush = 0.5 + 0.5 * np.sin(xx_tw * 68.0 * math.pi + 1.8 * tw_n)
    tw_h = 0.62 * tw_crescent + 0.24 * tw_brush + 0.14 * tw_n
    tw_v = np.clip(0.58 + 0.11 * (tw_crescent - 0.5) + 0.05 * (tw_brush - 0.5), 0.46, 0.72)
    tw_base = np.stack([tw_v * 1.00, tw_v * 0.99, tw_v * 0.96], axis=-1)
    tw_orm = np.stack([
        np.clip(0.74 + 0.26 * tw_crescent, 0.52, 1.0),
        np.clip(0.28 + 0.14 * (1.0 - tw_crescent) + 0.06 * (1.0 - tw_brush), 0.25, 0.46),
        np.full((S_tw, S_tw), 0.88, dtype=np.float32),
    ], axis=-1)
    mats["tig_weld"] = make_pbr_mat(
        "Mat_TIG_Weld_Steel", tw_base, tw_orm, _sobel_normal(tw_h, 3.4), normal_strength=0.62
    )
    # Upgraded 256x256 diamond-quilted embossed Scott blue shop-towel crepe PBR texture (used on shelf rolls & wall dispenser!)
    S_st = 256
    yy_st, xx_st = np.meshgrid(np.linspace(0.0, 1.0, S_st, dtype=np.float32), np.linspace(0.0, 1.0, S_st, dtype=np.float32), indexing="ij")
    st_f1 = _fbm(S_st, [6, 18, 48], 767)
    # Diamond-quilted embossed dimple pattern + subtle vertical perforation tear seams
    d_a = np.abs(np.sin((xx_st + yy_st) * 28.0 * math.pi))
    d_b = np.abs(np.sin((xx_st - yy_st) * 28.0 * math.pi))
    st_quilt = 0.55 * (d_a * d_b) + 0.45 * _fbm(S_st, [16, 48], 768)
    perf_line = (np.abs((xx_st * 2.0) % 1.0 - 0.5) < 0.008).astype(np.float32) * (np.sin(yy_st * 64.0 * math.pi) > 0.1).astype(np.float32)
    st_smudge = np.clip((0.36 - _fbm(S_st, [3, 8], 769)) * 2.8, 0.0, 1.0)
    st_v = (0.86 + 0.16 * (st_quilt - 0.5) + 0.08 * (st_f1 - 0.5)) * (1.0 - 0.24 * st_smudge) * (1.0 - 0.35 * perf_line)
    st_base = np.stack([
        np.clip(0.105 * st_v + 0.015 * st_smudge, 0.03, 0.22),
        np.clip(0.320 * st_v + 0.012 * st_smudge, 0.10, 0.48),
        np.clip(0.565 * st_v + 0.008 * st_smudge, 0.20, 0.72),
    ], axis=-1)
    st_orm = np.stack([
        np.clip(0.84 + 0.16 * st_quilt - 0.20 * perf_line, 0.54, 1.0),
        np.clip(0.89 + 0.08 * (1.0 - st_quilt), 0.82, 0.98),
        np.zeros((S_st, S_st), dtype=np.float32),
    ], axis=-1)
    mats["shop_towel_blue"] = make_pbr_mat(
        "Mat_ShopTowel_Blue", st_base, st_orm, _sobel_normal(0.70 * st_quilt + 0.30 * st_f1 - 0.40 * perf_line, 2.2), normal_strength=0.45
    )
    mats["vise_blue"] = mats["cast_iron_vise"]
    mats["brass"] = mats["aged_brass"]
    mats["copper"] = make_simple_mat("Mat_Copper", (0.50, 0.21, 0.08), roughness=0.34, metallic=0.88)
    # Weathered translucent-looking beige/amber crepe-paper masking tape (#b8a682 toned low-contrast over dark frame!)
    S_mt = 128
    yy_mt = np.linspace(0.0, 1.0, S_mt, dtype=np.float32)[:, None]
    xx_mt = np.linspace(0.0, 1.0, S_mt, dtype=np.float32)[None, :]
    mt_crepe = 0.5 + 0.35 * np.sin(xx_mt * 78.0 * math.pi + 1.4 * _fbm(S_mt, [4, 12], 761))
    mt_wear = _fbm(S_mt, [4, 12, 32], 762)
    # Darken ends & edges slightly to emulate semi-translucent amber masking tape showing dark wall/frame underneath!
    edge_x = np.minimum(xx_mt, 1.0 - xx_mt)
    edge_y = np.minimum(yy_mt, 1.0 - yy_mt)
    trans_dark = 0.62 + 0.38 * np.clip(edge_x * 4.5, 0.0, 1.0) * np.clip(edge_y * 5.0, 0.0, 1.0)
    mt_v = (0.76 + 0.14 * (mt_wear - 0.5) + 0.05 * (mt_crepe - 0.5)) * trans_dark
    # sRGB #b8a682 = (0.722, 0.651, 0.510), weathered down to subtle low-contrast amber-tan so zero stark white pops!
    mt_base = np.stack([
        np.clip(0.58 * mt_v, 0.22, 0.62),
        np.clip(0.51 * mt_v, 0.19, 0.55),
        np.clip(0.39 * mt_v, 0.14, 0.43),
    ], axis=-1)
    mt_orm = np.stack([
        np.clip(0.84 + 0.16 * mt_crepe, 0.70, 1.0),
        np.clip(0.88 + 0.08 * (1.0 - mt_wear), 0.82, 0.96),
        np.zeros((S_mt, S_mt), dtype=np.float32),
    ], axis=-1)
    mats["masking_tape"] = make_pbr_mat(
        "Mat_Masking_Tape", mt_base, mt_orm, _sobel_normal(0.65 * mt_crepe + 0.35 * mt_wear, 1.6), normal_strength=0.32
    )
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
    # Cream ABS that has yellowed for decades: mottled toward ochre, with handling grime and a soft satin sheen
    pc_n = _fbm(256, [3, 9, 28], 1907)
    pc_g = _fbm(256, [12, 36], 1908)
    pc_base = np.clip(
        np.array([0.71, 0.67, 0.57], dtype=np.float32)
        * (1.0 - 0.08 * pc_n[:, :, None] * np.array([0.0, 0.4, 1.0], dtype=np.float32))
        * (0.94 + 0.06 * pc_g[:, :, None]),
        0.05, 0.85
    )
    pc_orm = np.stack([
        np.clip(0.90 + 0.10 * pc_g, 0.80, 1.0),
        np.clip(0.38 + 0.16 * pc_n + 0.08 * pc_g, 0.32, 0.62),
        np.zeros((256, 256), dtype=np.float32),
    ], axis=-1)
    mats["phone_cream"] = make_pbr_mat("Mat_Vintage_Cream", pc_base, pc_orm, _sobel_normal(pc_g, 0.6), normal_strength=0.12)
    # Satin-worn vintage bakelite for the wall telephone handset: warmer grip polish, subtle mold micro-grain, soft clearcoat
    hb_n = _fbm(256, [4, 14, 42], 1911)
    hb_w = _fbm(256, [10, 32], 1912)
    hb_base = np.clip(
        np.array([0.70, 0.65, 0.54], dtype=np.float32)
        * (1.0 - 0.10 * hb_n[:, :, None] * np.array([0.04, 0.42, 0.96], dtype=np.float32))
        * (0.93 + 0.07 * hb_w[:, :, None]),
        0.05, 0.84
    )
    hb_orm = np.stack([
        np.clip(0.88 + 0.12 * hb_w, 0.76, 1.0),
        np.clip(0.24 + 0.16 * hb_n + 0.06 * hb_w, 0.22, 0.46),
        np.zeros((256, 256), dtype=np.float32),
    ], axis=-1)
    mats["phone_handset_bakelite"] = make_pbr_mat(
        "Mat_Phone_Handset_Bakelite", hb_base, hb_orm, _sobel_normal(hb_w, 0.75), normal_strength=0.14,
        clearcoat=0.38, coat_roughness=0.22
    )
    mats["phone_acoustic_cavity"] = make_simple_mat("Mat_Phone_Acoustic_Cavity", (0.010, 0.010, 0.012), roughness=0.94, metallic=0.0)
    mats["rubber_black"] = make_simple_mat("Mat_Rubber_Black", (0.068, 0.072, 0.078), roughness=0.72, metallic=0.0)
    mats["tire_rubber"] = make_simple_mat("Mat_Tire_Rubber", (0.056, 0.060, 0.066), roughness=0.74, metallic=0.0)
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
    mats["ext_cord_orange"] = make_simple_mat("Mat_Orange_Cord", (0.64, 0.145, 0.018), roughness=0.38, metallic=0.0, clearcoat=0.14)
    mats["romex_white"] = make_simple_mat("Mat_Romex_White", (0.66, 0.64, 0.59), roughness=0.64, metallic=0.0)
    mats["romex_yellow"] = make_simple_mat("Mat_Romex_Yellow", (0.64, 0.48, 0.065), roughness=0.58, metallic=0.0)
    mats["opener_housing"] = make_simple_mat("Mat_Opener_Housing", (0.14, 0.15, 0.17), roughness=0.44, metallic=0.56, clearcoat=0.18)
    mats["opener_lens"] = make_simple_mat("Mat_Opener_Lens", (0.72, 0.70, 0.64), roughness=0.36, metallic=0.0, clearcoat=0.32)
    mats["needle_red"] = make_simple_mat("Mat_Gauge_Needle", (0.06, 0.06, 0.07), roughness=0.34, metallic=0.35)

    # Photoreal Diner-Stoneware Shop Coffee Mug (512x256 cylindrical wrap: warm speckled stoneware glaze,
    # unglazed raw-clay foot ring, faded vintage navy/rust shop print "HALVORSEN / 10 YRS / DETROIT MI"!)
    mw, mh = 512, 256
    mg_n1 = _fbm(256, [6, 18, 48], 781)
    mg_n1_w = np.concatenate([mg_n1, mg_n1[:, ::-1]], axis=1)
    rng_mg = np.random.default_rng(782)
    speck = (rng_mg.random((mh, mw), dtype=np.float32) > 0.986).astype(np.float32)
    speck_soft = _box_blur(speck, radius=1)
    yy_mg = np.linspace(0.0, 1.0, mh, dtype=np.float32)[:, None]  # v=0 bottom, v=1 top rim
    foot_mask = np.clip((0.095 - yy_mg) / 0.035, 0.0, 1.0)
    rim_glaze = np.exp(-((yy_mg - 0.94) / 0.055) ** 2) * 0.12
    mg_img = np.zeros((mh, mw, 3), dtype=np.float32)
    # Warm speckled diner stoneware ceramic base (#d2c5b0 in sRGB -> balanced linear/sRGB stoneware)
    mg_var = 0.93 + 0.11 * (mg_n1_w - 0.5) - 0.18 * speck_soft - 0.10 * speck
    mg_img[:, :, 0] = np.clip((0.72 * mg_var - 0.14 * foot_mask - 0.05 * rim_glaze), 0.12, 0.84)
    mg_img[:, :, 1] = np.clip((0.66 * mg_var - 0.16 * foot_mask - 0.06 * rim_glaze), 0.10, 0.78)
    mg_img[:, :, 2] = np.clip((0.55 * mg_var - 0.18 * foot_mask - 0.08 * rim_glaze), 0.08, 0.68)
    # Vintage faded shop print centered squarely on front-facing arc (u = 0.50 -> x = 256)
    ink_navy = (0.10, 0.16, 0.28)
    ink_rust = (0.48, 0.14, 0.08)
    _draw_rect(mg_img, 168, 68, 344, 73, ink_navy)
    _draw_rect(mg_img, 168, 78, 344, 81, ink_rust)
    _draw_text(mg_img, 168, 94, "HALVORSEN", 3, ink_navy, center_w=176)
    _draw_text(mg_img, 168, 128, "10 YRS", 3, ink_rust, center_w=176)
    _draw_text(mg_img, 168, 160, "DETROIT MI", 2, ink_navy, center_w=176)
    _draw_rect(mg_img, 168, 184, 344, 187, ink_rust)
    _draw_rect(mg_img, 168, 191, 344, 196, ink_navy)
    # Subtle dishwasher wear & warm thumb smudge across ceramic print
    mg_wear = np.clip((mg_n1_w - 0.58) * 1.4, 0.0, 0.34)
    mg_base_tone = np.array([0.70, 0.64, 0.54], dtype=np.float32)
    mg_img = mg_img * (1.0 - mg_wear[:, :, None]) + mg_base_tone * mg_wear[:, :, None]
    mg_orm = np.stack([
        np.clip(0.90 + 0.10 * mg_n1_w - 0.10 * foot_mask, 0.68, 1.0),
        np.clip(0.16 + 0.06 * (1.0 - mg_n1_w) + 0.62 * foot_mask, 0.14, 0.84),
        np.zeros((mh, mw), dtype=np.float32),
    ], axis=-1)
    mats["coffee_mug"] = make_pbr_mat(
        "Mat_Coffee_Mug", np.clip(mg_img, 0.04, 0.85), mg_orm,
        _sobel_normal(0.55 * mg_n1_w + 0.45 * speck_soft, 1.2), normal_strength=0.18, clearcoat=0.86, coat_roughness=0.06
    )
    _HQ_JPEG_IMAGES.add("Mat_Coffee_Mug_albedo")

    # Recessed ceramic mug interior with authentic tan-brown coffee-stain ring & waterline streaks
    S_mi = 256
    yy_mi = np.linspace(0.0, 1.0, S_mi, dtype=np.float32)[:, None]  # v=0 deep interior, v=1 inner lip
    mi_n = _fbm(S_mi, [6, 18, 48], 783)
    stain_band = np.exp(-((yy_mi - 0.44) / 0.13) ** 2) * (0.65 + 0.55 * mi_n)
    stain_low = np.clip((0.46 - yy_mi) / 0.25, 0.0, 1.0) * (0.55 + 0.45 * mi_n)
    stain_tot = np.clip(stain_band * 0.85 + stain_low * 0.72, 0.0, 0.92)
    mi_base = np.stack([
        np.clip(0.68 * (1.0 - 0.52 * stain_tot) + 0.18 * stain_tot, 0.08, 0.76),
        np.clip(0.62 * (1.0 - 0.64 * stain_tot) + 0.11 * stain_tot, 0.05, 0.70),
        np.clip(0.52 * (1.0 - 0.76 * stain_tot) + 0.05 * stain_tot, 0.03, 0.60),
    ], axis=-1)
    mi_orm = np.stack([
        np.clip(0.80 + 0.20 * yy_mi - 0.18 * stain_tot, 0.48, 1.0),
        np.clip(0.18 + 0.24 * stain_tot + 0.06 * (1.0 - mi_n), 0.16, 0.52),
        np.zeros((S_mi, S_mi), dtype=np.float32),
    ], axis=-1)
    mats["coffee_mug_inside"] = make_pbr_mat(
        "Mat_Coffee_Mug_Inside", mi_base, mi_orm, _sobel_normal(mi_n, 0.9), normal_strength=0.14, clearcoat=0.72, coat_roughness=0.09
    )
    mats["coffee_liquid"] = make_simple_mat("Mat_Coffee_Liquid", (0.018, 0.008, 0.003), roughness=0.035, metallic=0.02, clearcoat=1.0, coat_roughness=0.02)

    # Sharpie-Labeled Cardboard Auto-Parts Boxes Atlas (512x512: 3 bands -> WATER PUMP, GASKETS, SHOP RAGS!)
    S_pb = 512
    pb_n = _fbm(S_pb, [6, 18, 48], 784)
    yy_pb = np.linspace(0.0, 1.0, S_pb, dtype=np.float32)[:, None]
    pb_flute = 0.5 + 0.5 * np.sin(yy_pb * 140.0 * math.pi)
    pb_img = np.zeros((S_pb, S_pb, 3), dtype=np.float32)
    pb_v = 0.90 + 0.16 * (pb_n - 0.5) + 0.04 * (pb_flute - 0.5)
    pb_img[:, :, 0] = np.clip(0.66 * pb_v, 0.28, 0.78)
    pb_img[:, :, 1] = np.clip(0.54 * pb_v, 0.22, 0.66)
    pb_img[:, :, 2] = np.clip(0.36 * pb_v, 0.14, 0.48)
    sharpie = (0.038, 0.038, 0.045)
    tape_col = (0.56, 0.44, 0.26)
    # Band 0 (top-down y 0..170 -> v 0.67..1.00): WATER PUMP
    _draw_rect(pb_img, 0, 0, 512, 22, tape_col)
    _draw_text(pb_img, 24, 48, "WATER PUMP", 7, sharpie, center_w=464)
    _draw_text(pb_img, 24, 114, "3.8L + SEALS", 3, (0.12, 0.12, 0.13), center_w=464)
    # Band 1 (top-down y 171..340 -> v 0.33..0.67): GASKETS
    _draw_rect(pb_img, 0, 172, 512, 194, tape_col)
    _draw_text(pb_img, 24, 218, "GASKETS", 8, sharpie, center_w=464)
    _draw_text(pb_img, 24, 288, "THERMO + INTAKE", 3, (0.12, 0.12, 0.13), center_w=464)
    # Band 2 (top-down y 341..512 -> v 0.00..0.33): SHOP RAGS
    _draw_rect(pb_img, 0, 342, 512, 364, tape_col)
    _draw_text(pb_img, 24, 388, "SHOP RAGS", 7, sharpie, center_w=464)
    _draw_text(pb_img, 24, 454, "CLEAN COTTON", 3, (0.12, 0.12, 0.13), center_w=464)
    pb_img = _weather_label_img(pb_img, pb_n, grime_strength=0.28, desat=0.14)
    pb_orm = np.stack([
        np.clip(0.84 + 0.16 * pb_n, 0.64, 1.0),
        np.clip(0.86 + 0.08 * (1.0 - pb_n), 0.76, 0.96),
        np.zeros((S_pb, S_pb), dtype=np.float32),
    ], axis=-1)
    mats["parts_box_labels"] = make_pbr_mat(
        "Mat_PartsBox_Sharpie", pb_img, pb_orm, _sobel_normal(0.60 * pb_n + 0.40 * pb_flute, 1.6), normal_strength=0.30
    )
    _HQ_JPEG_IMAGES.add("Mat_PartsBox_Sharpie_albedo")

    # Pennzoil-Style Yellow 10W-30 & Valvoline-Style Blue 5W-30 Retro Quart Oil Labels (256x256)
    S_ol = 256
    ol_n = _fbm(S_ol, [6, 18, 48], 785)
    # Pennzoil-style bright yellow + black/red vintage quart label
    pz_img = np.zeros((S_ol, S_ol, 3), dtype=np.float32)
    pz_img[:, :, :] = (0.76, 0.56, 0.04)
    _draw_rect(pz_img, 12, 16, 244, 240, (0.08, 0.08, 0.09))
    _draw_rect(pz_img, 18, 22, 238, 92, (0.78, 0.58, 0.05))
    _draw_rect(pz_img, 18, 92, 238, 108, (0.56, 0.07, 0.05))
    _draw_text(pz_img, 18, 38, "PENN-STAR", 4, (0.07, 0.07, 0.08), center_w=220)
    _draw_text(pz_img, 18, 124, "10W-30", 5, (0.86, 0.74, 0.18), center_w=220)
    _draw_text(pz_img, 18, 174, "MOTOR OIL", 3, (0.84, 0.82, 0.76), center_w=220)
    _draw_text(pz_img, 18, 208, "1 QUART", 2, (0.72, 0.54, 0.08), center_w=220)
    pz_img = _weather_label_img(pz_img, ol_n, grime_strength=0.34, desat=0.16)
    pz_orm = np.stack([
        np.clip(0.84 + 0.16 * ol_n, 0.62, 1.0),
        np.clip(0.32 + 0.22 * (1.0 - ol_n), 0.20, 0.64),
        np.full((S_ol, S_ol), 0.04, dtype=np.float32),
    ], axis=-1)
    mats["label_pennzoil"] = make_pbr_mat(
        "Mat_Label_Pennzoil", pz_img, pz_orm, _height_to_normal(ol_n, 0.8), normal_strength=0.16, clearcoat=0.32
    )
    # Valvoline-style royal-blue & white racing-stripe quart label
    vl_img = np.zeros((S_ol, S_ol, 3), dtype=np.float32)
    vl_img[:, :, :] = (0.04, 0.12, 0.34)
    _draw_rect(vl_img, 14, 18, 242, 238, (0.80, 0.80, 0.78))
    _draw_rect(vl_img, 14, 18, 242, 86, (0.06, 0.16, 0.42))
    _draw_rect(vl_img, 14, 86, 242, 104, (0.58, 0.07, 0.07))
    _draw_text(vl_img, 14, 36, "VALVO-MAX", 4, (0.88, 0.88, 0.86), center_w=228)
    _draw_text(vl_img, 14, 122, "5W-30", 5, (0.07, 0.14, 0.36), center_w=228)
    _draw_text(vl_img, 14, 174, "ALL-CLIMATE", 3, (0.52, 0.08, 0.08), center_w=228)
    _draw_text(vl_img, 14, 208, "1 QT SAE", 2, (0.14, 0.16, 0.20), center_w=228)
    vl_img = _weather_label_img(vl_img, ol_n, grime_strength=0.34, desat=0.18)
    mats["label_valvoline"] = make_pbr_mat(
        "Mat_Label_Valvoline", vl_img, pz_orm, _height_to_normal(ol_n, 0.8), normal_strength=0.16, clearcoat=0.32
    )

    # Distinct 1995 Detroit home-garage shelf containers replacing duplicate pink retail bottles:
    # 1) Vintage lithographed metal Mineral Spirits solvent tin
    sv_n = _fbm(S_ol, [6, 20, 56], 791)
    sv_img = np.zeros((S_ol, S_ol, 3), dtype=np.float32)
    sv_img[:, :, :] = (0.74, 0.70, 0.58)
    _draw_rect(sv_img, 10, 12, 246, 244, (0.12, 0.16, 0.24))
    _draw_rect(sv_img, 16, 18, 240, 238, (0.78, 0.73, 0.60))
    _draw_rect(sv_img, 16, 18, 240, 96, (0.58, 0.11, 0.08))
    _draw_rect(sv_img, 16, 96, 240, 112, (0.12, 0.16, 0.26))
    _draw_text(sv_img, 16, 32, "MINERAL", 4, (0.90, 0.88, 0.80), center_w=224)
    _draw_text(sv_img, 16, 62, "SPIRITS", 4, (0.90, 0.88, 0.80), center_w=224)
    _draw_text(sv_img, 16, 130, "PAINT THINNER", 2, (0.14, 0.16, 0.22), center_w=224)
    _draw_text(sv_img, 16, 162, "SOLVENT", 4, (0.54, 0.10, 0.08), center_w=224)
    _draw_text(sv_img, 16, 206, "1 QT  FLAMMABLE", 2, (0.16, 0.16, 0.18), center_w=224)
    sv_img = _weather_label_img(sv_img, sv_n, grime_strength=0.36, desat=0.16)
    sv_orm = np.stack([
        np.clip(0.82 + 0.18 * sv_n, 0.60, 1.0),
        np.clip(0.36 + 0.20 * (1.0 - sv_n), 0.26, 0.62),
        np.clip(0.38 + 0.24 * sv_n, 0.25, 0.68),
    ], axis=-1)
    mats["label_solvent_tin"] = make_pbr_mat(
        "Mat_Label_SolventTin", sv_img, sv_orm, _sobel_normal(sv_n, 1.2), normal_strength=0.22, clearcoat=0.18
    )

    # 2) Amber-gold 80W-90 hypoid gear oil bottle with tapered pour spout
    go_n = _fbm(S_ol, [5, 16, 44], 792)
    go_img = np.zeros((S_ol, S_ol, 3), dtype=np.float32)
    go_img[:, :, :] = (0.10, 0.09, 0.08)
    _draw_rect(go_img, 12, 16, 244, 240, (0.64, 0.36, 0.06))
    _draw_rect(go_img, 18, 22, 238, 234, (0.11, 0.10, 0.09))
    _draw_rect(go_img, 18, 22, 238, 86, (0.68, 0.38, 0.06))
    _draw_text(go_img, 18, 38, "HYPOID", 4, (0.08, 0.07, 0.06), center_w=220)
    _draw_text(go_img, 18, 108, "80W-90", 5, (0.86, 0.62, 0.16), center_w=220)
    _draw_text(go_img, 18, 164, "GEAR LUBE", 3, (0.84, 0.80, 0.70), center_w=220)
    _draw_text(go_img, 18, 204, "GL-5  32 FL OZ", 2, (0.68, 0.44, 0.12), center_w=220)
    go_img = _weather_label_img(go_img, go_n, grime_strength=0.32, desat=0.14)
    go_orm = np.stack([
        np.clip(0.84 + 0.16 * go_n, 0.64, 1.0),
        np.clip(0.36 + 0.22 * (1.0 - go_n), 0.24, 0.64),
        np.full((S_ol, S_ol), 0.04, dtype=np.float32),
    ], axis=-1)
    mats["label_gear_oil"] = make_pbr_mat(
        "Mat_Label_GearOil", go_img, go_orm, _height_to_normal(go_n, 0.9), normal_strength=0.16, clearcoat=0.22
    )
    mats["gear_oil_amber"] = make_simple_mat("Mat_GearOil_Amber", (0.50, 0.25, 0.032), roughness=0.42, metallic=0.0, clearcoat=0.18)

    # 3) Dark charcoal-forest 1-gallon ethylene glycol antifreeze jug
    af_n = _fbm(S_ol, [6, 18, 52], 793)
    af_img = np.zeros((S_ol, S_ol, 3), dtype=np.float32)
    af_img[:, :, :] = (0.05, 0.18, 0.10)
    _draw_rect(af_img, 12, 16, 244, 240, (0.78, 0.64, 0.08))
    _draw_rect(af_img, 18, 22, 238, 234, (0.06, 0.16, 0.10))
    _draw_rect(af_img, 18, 22, 238, 92, (0.78, 0.62, 0.08))
    _draw_text(af_img, 18, 38, "ALL-SEASON", 3, (0.06, 0.10, 0.07), center_w=220)
    _draw_text(af_img, 18, 114, "ANTIFREEZE", 3, (0.86, 0.86, 0.80), center_w=220)
    _draw_text(af_img, 18, 158, "COOLANT", 4, (0.76, 0.64, 0.14), center_w=220)
    _draw_text(af_img, 18, 204, "1 U.S. GALLON", 2, (0.78, 0.78, 0.72), center_w=220)
    af_img = _weather_label_img(af_img, af_n, grime_strength=0.38, desat=0.16)
    af_orm = np.stack([
        np.clip(0.82 + 0.18 * af_n, 0.60, 1.0),
        np.clip(0.46 + 0.22 * (1.0 - af_n), 0.34, 0.74),
        np.zeros((S_ol, S_ol), dtype=np.float32),
    ], axis=-1)
    mats["label_antifreeze"] = make_pbr_mat(
        "Mat_Label_Antifreeze", af_img, af_orm, _height_to_normal(af_n, 0.9), normal_strength=0.18
    )
    mats["antifreeze_dark"] = make_simple_mat("Mat_Antifreeze_Dark", (0.032, 0.072, 0.052), roughness=0.54, metallic=0.0)

    # Brushed/Blued Steel Carpenter's Framing Square with Stamped White-Chalked Inch Graduations (256x256)
    S_fs = 256
    fs_n = _fbm(S_fs, [8, 24, 64], 786)
    fs_img = np.zeros((S_fs, S_fs, 3), dtype=np.float32)
    fs_v = 0.44 + 0.14 * (fs_n - 0.5)
    fs_img[:, :, 0] = np.clip(fs_v * 0.92, 0.24, 0.62)
    fs_img[:, :, 1] = np.clip(fs_v * 0.96, 0.26, 0.66)
    fs_img[:, :, 2] = np.clip(fs_v * 1.04, 0.30, 0.72)
    for ti in range(0, 256, 8):
        t_len = 28 if (ti % 32 == 0) else (18 if (ti % 16 == 0) else 10)
        _draw_rect(fs_img, ti, 0, ti + 2, t_len, (0.82, 0.80, 0.74))
        _draw_rect(fs_img, ti, 256 - t_len, ti + 2, 256, (0.82, 0.80, 0.74))
    fs_orm = np.stack([
        np.clip(0.84 + 0.16 * fs_n, 0.66, 1.0),
        np.clip(0.32 + 0.16 * (1.0 - fs_n), 0.22, 0.52),
        np.full((S_fs, S_fs), 0.86, dtype=np.float32),
    ], axis=-1)
    mats["framing_square"] = make_pbr_mat(
        "Mat_Framing_Square", fs_img, fs_orm, _sobel_normal(fs_n, 1.4), normal_strength=0.26
    )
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

    # OPAQUE Clean Deep-Emerald Ethylene Glycol Base (ZERO painted vertical streaks or fake UV specular stripes!
    # Real view-dependent Beer-Lambert exponential absorption, luminous core, bottom caustic & internal dip-tube
    # parallax shadow are computed physically at runtime by game.html's onBeforeCompile Beer-Lambert cylinder shader!)
    S = 256
    f_turb = _fbm(S, [6, 18, 48], 718)
    f_micro = _fbm(S, [24, 64], 719)
    em_var = 0.94 + 0.09 * (f_turb - 0.5) + 0.05 * (f_micro - 0.5)
    # Clean organic micro-varied deep emerald (#0e8820 = sRGB 0.055, 0.533, 0.125)
    fl_base = np.stack([
        np.clip(0.055 * em_var, 0.035, 0.085),
        np.clip(0.533 * em_var, 0.440, 0.610),
        np.clip(0.125 * em_var, 0.090, 0.165),
    ], axis=-1)
    fl_orm = np.stack([
        np.full((S, S), 0.96, dtype=np.float32),
        np.clip(0.30 + 0.04 * (1.0 - f_turb), 0.26, 0.36),
        np.full((S, S), 0.00, dtype=np.float32),
    ], axis=-1)
    mats["dyno_fluid"] = make_pbr_mat(
        "Mat_Dyno_Fluid", fl_base, fl_orm, _sobel_normal(0.65 * f_turb + 0.35 * f_micro, 0.32), normal_strength=0.03, clearcoat=0.0, coat_roughness=0.12
    )
    df_bsdf = mats["dyno_fluid"].node_tree.nodes["Principled BSDF"]
    df_bsdf.inputs["Alpha"].default_value = 1.0
    if hasattr(mats["dyno_fluid"], "blend_method"):
        mats["dyno_fluid"].blend_method = "OPAQUE"
    if "Transmission Weight" in df_bsdf.inputs:
        df_bsdf.inputs["Transmission Weight"].default_value = 0.0

    # OPAQUE Glossy Concave Capillary Emerald Meniscus (deep wet emerald bowl + crisp glossy capillary rim via real clearcoat specular!)
    S_mn = 64
    yy_mn, xx_mn = np.meshgrid(np.linspace(-1.0, 1.0, S_mn, dtype=np.float32), np.linspace(-1.0, 1.0, S_mn, dtype=np.float32), indexing="ij")
    rr_mn = np.clip(np.sqrt(xx_mn * xx_mn + yy_mn * yy_mn), 0.0, 1.0)
    mn_rim = np.exp(-((rr_mn - 0.93) / 0.075) ** 2)
    mn_t = 0.72 + 0.22 * (1.0 - rr_mn ** 1.4) + 0.24 * mn_rim
    mn_base = np.stack([
        np.clip(0.048 * mn_t + 0.045 * mn_rim, 0.020, 0.14),
        np.clip(0.560 * mn_t + 0.160 * mn_rim, 0.280, 0.80),
        np.clip(0.110 * mn_t + 0.045 * mn_rim, 0.045, 0.20),
    ], axis=-1)
    mn_orm = np.stack([
        np.full((S_mn, S_mn), 0.98, dtype=np.float32),
        np.full((S_mn, S_mn), 0.025, dtype=np.float32),
        np.full((S_mn, S_mn), 0.02, dtype=np.float32),
    ], axis=-1)
    mats["dyno_meniscus"] = make_pbr_mat(
        "Mat_Dyno_Meniscus", mn_base, mn_orm, _sobel_normal(rr_mn * 0.12, 0.30), normal_strength=0.06, clearcoat=1.0, coat_roughness=0.015
    )
    mn_bsdf = mats["dyno_meniscus"].node_tree.nodes["Principled BSDF"]
    mn_bsdf.inputs["Alpha"].default_value = 1.0
    if hasattr(mats["dyno_meniscus"], "blend_method"):
        mats["dyno_meniscus"].blend_method = "OPAQUE"

    # Satin brushed-316 stainless steel for submerged dyno return dip-tube (subtle industrial sheen under emerald glycol, zero neon glare!)
    mats["submerged_stainless_316"] = make_simple_mat("Mat_Submerged_Stainless_316", (0.52, 0.55, 0.58), roughness=0.40, metallic=0.86)

    # Molded Dark Black Engine Oil Filler Cap Crown with Raised "ENGINE OIL / SAE 5W-30" Lettering & Oil-Can Pictogram (256px)
    S_oc = 256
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
    txt_m = _load_label_mask("mask_oil_cap", S_oc, S_oc)[::-1]
    _HQ_JPEG_IMAGES.update(("Mat_Oil_Cap_5W30_albedo", "Mat_Oil_Cap_5W30_normal"))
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


def bm_beveled_cyl(bm, center_gltf, r1, r2, height, axis="Y", segs=36, rot_euler_gltf=(0, 0, 0), bevel_w=0.0016, bevel_segs=3, mat_idx=0):
    """Create a CNC-machined cylinder with real physical 3D beveled top and bottom rims catching rolled metallic highlights."""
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
    prev_faces = set(bm.faces)
    ret = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=height, matrix=m
    )
    vset = set(ret["verts"])
    # Bevel only the circular end-cap rim edges (faces with > 4 verts are the top/bottom N-gon caps)
    rim_edges = set()
    for f in bm.faces:
        if f not in prev_faces and len(f.verts) > 4 and all(v in vset for v in f.verts):
            for e in f.edges:
                rim_edges.add(e)
    if bevel_w > 0.0 and rim_edges:
        bmesh.ops.bevel(bm, geom=list(rim_edges), offset=bevel_w, segments=bevel_segs, affect="EDGES", clamp_overlap=True)
    new_faces = [f for f in bm.faces if f not in prev_faces]
    for f in new_faces:
        f.material_index = mat_idx
    return new_faces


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


def bm_beveled_cyl(bm, center_gltf, r1, r2, height, axis="Y", segs=36, rot_euler_gltf=(0, 0, 0), bevel_w=0.0016, bevel_segs=3, mat_idx=0):
    """Create a CNC-machined cylinder with real physical 3D beveled top and bottom rims catching rolled metallic highlights."""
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
    prev_faces = set(bm.faces)
    ret = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=height, matrix=m
    )
    vset = set(ret["verts"])
    # Bevel only the circular end-cap rim edges (faces with > 4 verts are the top/bottom N-gon caps)
    rim_edges = set()
    for f in bm.faces:
        if f not in prev_faces and len(f.verts) > 4 and all(v in vset for v in f.verts):
            for e in f.edges:
                rim_edges.add(e)
    if bevel_w > 0.0 and rim_edges:
        bmesh.ops.bevel(bm, geom=list(rim_edges), offset=bevel_w, segments=bevel_segs, affect="EDGES", clamp_overlap=True)
    new_faces = [f for f in bm.faces if f not in prev_faces]
    for f in new_faces:
        f.material_index = mat_idx
    return new_faces


def bm_chamfered_hex_gltf(bm, center_gltf, radius, height, axis="Y", mat_idx=0, chamfer=0.0014, rot_euler_gltf=(0, 0, 0)):
    """Create a realistic machined AN-coupling / hex nut with smooth chamfered hex edges catching rich HDRI highlights!"""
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


def _resample_arc_length(pts_vec, target_rings):
    """Uniformly resample a dense 3D polyline by arc length into exactly target_rings smooth evenly spaced rings."""
    if len(pts_vec) < 2 or target_rings < 2:
        return pts_vec
    cum = [0.0]
    for i in range(1, len(pts_vec)):
        cum.append(cum[-1] + (pts_vec[i] - pts_vec[i - 1]).length)
    total = cum[-1]
    if total < 1e-6:
        return pts_vec
    out = [pts_vec[0].copy()]
    seg_idx = 0
    for k in range(1, target_rings - 1):
        target_s = total * (k / float(target_rings - 1))
        while seg_idx < len(cum) - 2 and cum[seg_idx + 1] < target_s:
            seg_idx += 1
        s0, s1 = cum[seg_idx], cum[seg_idx + 1]
        frac = (target_s - s0) / max(s1 - s0, 1e-8)
        out.append(pts_vec[seg_idx].lerp(pts_vec[seg_idx + 1], frac))
    out.append(pts_vec[-1].copy())
    return out


def bm_braided_hose_gltf(bm, ctrl_pts_gltf, radius, segs=28, mat_idx=0, subdiv=8, u_reps=2.0, v_per_m=18.0, weave_amp=0.0, target_rings=None):
    """Sweep a zero-segmentation Catmull-Rom braided hose with uniform arc-length resampling & rotation-minimizing parallel-transport frames."""
    dense_subdiv = max(subdiv, 28) if target_rings is not None else subdiv
    pts_gltf = _catmull_rom_chain(ctrl_pts_gltf, subdiv=dense_subdiv)
    pts = [g2b(*p) for p in pts_gltf]
    if target_rings is not None:
        pts = _resample_arc_length(pts, int(target_rings))
    n = len(pts)
    uv_l = bm.loops.layers.uv.verify()
    rings = []
    arc_s = [0.0]
    for i in range(1, n):
        arc_s.append(arc_s[-1] + (pts[i] - pts[i - 1]).length)

    # Compute smooth tangents + rotation-minimizing (Bishop) parallel-transport normal frame so tight bends never twist or kink!
    tangents = []
    for i in range(n):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        tangents.append(t)

    t0 = tangents[0]
    ref_v = Vector((0, 0, 1)) if abs(t0.z) < 0.90 else Vector((1, 0, 0))
    nrm = (ref_v - t0 * ref_v.dot(t0)).normalized()
    for i, p in enumerate(pts):
        t = tangents[i]
        if i > 0:
            t_prev = tangents[i - 1]
            axis_rot = t_prev.cross(t)
            sin_a = axis_rot.length
            if sin_a > 1e-6:
                cos_a = max(-1.0, min(1.0, t_prev.dot(t)))
                ang = math.atan2(sin_a, cos_a)
                nrm = (Matrix.Rotation(ang, 3, axis_rot.normalized()) @ nrm)
            nrm = (nrm - t * nrm.dot(t)).normalized()
        b = t.cross(nrm).normalized()
        v_coord = arc_s[i] * v_per_m
        end_fade = min(1.0, min(i, n - 1 - i) / 4.0)
        ring = []
        for s in range(segs):
            th = (2.0 * math.pi * s) / segs
            u_coord = (s / float(segs)) * u_reps
            r_loc = radius
            if weave_amp > 0.0:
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


def bm_tig_weld_bead_gltf(bm, p0_gltf, p1_gltf, radius=0.0034, n_dimes=7, mat_idx=9, fillet_dir_gltf=(0.0, 1.0, 0.0)):
    """Sculpt a continuous watertight crescent-rippled stacked-dime aluminum TIG weld bead fillet (Draco-friendly quad strip!)."""
    a = g2b(*p0_gltf)
    b = g2b(*p1_gltf)
    span = b - a
    length = span.length
    if length < 1e-5:
        return
    t = span.normalized()
    fd = g2b(*fillet_dir_gltf)
    if fd.length < 1e-5:
        fd = Vector((0.0, 0.0, 1.0))
    fd.normalize()
    n_ax = (fd - t * fd.dot(t))
    if n_ax.length < 1e-4:
        ref = Vector((0.0, 0.0, 1.0)) if abs(t.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        n_ax = (ref - t * ref.dot(t)).normalized()
    else:
        n_ax.normalize()
    b_ax = t.cross(n_ax).normalized()
    uv_l = bm.loops.layers.uv.verify()

    # Sweep one continuous rippled weld bead with 2 rings per dime (crest + valley) x 6 radial segs -> crisp dimes & 10x smaller Draco!
    n_dimes = max(3, int(n_dimes))
    n_rings = n_dimes * 2 + 1
    segs = 6
    rings = []
    for i in range(n_rings):
        u_t = i / float(n_rings - 1)
        center = a.lerp(b, u_t)
        end_taper = 0.45 if (i == 0 or i == n_rings - 1) else 1.0
        # Alternating dime crest (odd) vs recessed ripple trough (even) -> authentic stacked-dime silhouette!
        ripple = 1.20 if (i % 2 == 1) else 0.84
        r_loc = radius * end_taper * ripple
        ring = []
        for s in range(segs):
            th = (2.0 * math.pi * s) / segs
            # Slightly crescent-swept along weld travel on top face (+n_ax)
            c_th, s_th = math.cos(th), math.sin(th)
            p_v = center + n_ax * (r_loc * 0.95 * c_th) + b_ax * (r_loc * 1.15 * s_th) + t * (r_loc * 0.35 * max(0.0, c_th))
            ring.append(bm.verts.new(p_v))
        rings.append(ring)
    for i in range(n_rings - 1):
        r0, r1 = rings[i], rings[i + 1]
        v0 = (i / float(n_rings - 1)) * (n_dimes * 0.5)
        v1 = ((i + 1) / float(n_rings - 1)) * (n_dimes * 0.5)
        for s in range(segs):
            s2 = (s + 1) % segs
            try:
                f = bm.faces.new((r0[s], r0[s2], r1[s2], r1[s]))
                f.material_index = mat_idx
                f.loops[0][uv_l].uv = (s / float(segs), v0)
                f.loops[1][uv_l].uv = ((s + 1) / float(segs), v0)
                f.loops[2][uv_l].uv = ((s + 1) / float(segs), v1)
                f.loops[3][uv_l].uv = (s / float(segs), v1)
            except ValueError:
                pass
    try:
        f0 = bm.faces.new(list(reversed(rings[0])))
        f0.material_index = mat_idx
        f1 = bm.faces.new(rings[-1])
        f1.material_index = mat_idx
    except ValueError:
        pass


def bm_worm_clamp_gltf(bm, center_gltf, radius, axis="X", band_mat_idx=0, screw_mat_idx=1, slot_mat_idx=None, housing_angle_deg=32.0):
    """Build a crisp realistic stainless worm-gear hose clamp (rolled-edge band + 12 perforated slots + angled worm-screw housing + slotted hex drive screw!)."""
    cx, cy, cz = center_gltf
    r_band = radius + 0.0022
    band_w = 0.0145
    s_mat = screw_mat_idx if slot_mat_idx is None else slot_mat_idx
    # Main smooth stainless clamp band + subtle curled protective edge lips at both sides
    bm_cyl(bm, (cx, cy, cz), r_band, r_band, band_w, axis=axis, segs=22, mat_idx=band_mat_idx)
    for side_off in (-band_w * 0.46, +band_w * 0.46):
        if axis == "X":
            bm_cyl(bm, (cx + side_off, cy, cz), r_band + 0.00055, r_band + 0.00055, 0.0016, axis="X", segs=22, mat_idx=band_mat_idx)
        elif axis == "Y":
            bm_cyl(bm, (cx, cy + side_off, cz), r_band + 0.00055, r_band + 0.00055, 0.0016, axis="Y", segs=22, mat_idx=band_mat_idx)
        else:
            bm_cyl(bm, (cx, cy, cz + side_off), r_band + 0.00055, r_band + 0.00055, 0.0016, axis="Z", segs=22, mat_idx=band_mat_idx)

    # 12 crisp high-contrast perforated rectangular worm-gear band slots tightly hugging the steel band
    for k in range(12):
        th = (2.0 * math.pi * k) / 12.0
        r_sl = r_band + 0.00038
        if axis == "X":
            bm_box(bm, (cx, cy + r_sl * math.cos(th), cz + r_sl * math.sin(th)), (0.0086, 0.0008, 0.0023), rot_euler_gltf=(th, 0, 0), mat_idx=s_mat)
        elif axis == "Y":
            bm_box(bm, (cx + r_sl * math.cos(th), cy, cz + r_sl * math.sin(th)), (0.0008, 0.0086, 0.0023), rot_euler_gltf=(0, th, 0), mat_idx=s_mat)
        else:
            bm_box(bm, (cx + r_sl * math.cos(th), cy + r_sl * math.sin(th), cz), (0.0008, 0.0023, 0.0086), rot_euler_gltf=(0, 0, th), mat_idx=s_mat)

    # Stamped worm-screw saddle housing + prominent chamfered slotted hex-head drive screw + threaded worm barrel + bent band tail!
    if axis == "X":
        # Position housing on top-front (+Y/+Z) so both the slotted steel band & hex-head worm screw read crisply from workbench camera!
        ang_h = math.radians(housing_angle_deg)
        c_h, s_h = math.cos(ang_h), math.sin(ang_h)
        r_h = radius + 0.0052
        hy = cy + r_h * c_h
        hz = cz + r_h * s_h
        # Tangent along circumference at housing angle (for screw axis)
        ty_h, tz_h = -s_h, c_h
        bm_beveled_box(bm, (cx, hy + ty_h * 0.0015, hz + tz_h * 0.0015), (0.0128, 0.0102, 0.0175), rot_euler_gltf=(-ang_h, 0, 0), bevel_w=0.0018, segs=2, mat_idx=band_mat_idx)
        # Threaded worm barrel + collar peeking out front of saddle housing
        bm_cyl(bm, (cx, hy + ty_h * 0.0108, hz + tz_h * 0.0108), 0.0038, 0.0038, 0.0052, axis="Z", rot_euler_gltf=(-ang_h, 0, 0), segs=14, mat_idx=screw_mat_idx)
        # Prominent 6-sided chamfered hex-head worm drive screw + dark recessed screwdriver slot!
        bm_chamfered_hex_gltf(bm, (cx, hy + ty_h * 0.0155, hz + tz_h * 0.0155), 0.0054, 0.0066, axis="Z", rot_euler_gltf=(-ang_h, 0, 0), mat_idx=screw_mat_idx, chamfer=0.0009)
        bm_box(bm, (cx, hy + ty_h * 0.0190, hz + tz_h * 0.0190), (0.0078, 0.0014, 0.0014), rot_euler_gltf=(-ang_h, 0, 0), mat_idx=s_mat)
        # Rear threaded worm tail + protruding folded stainless band tail
        bm_cyl(bm, (cx, hy - ty_h * 0.0082, hz - tz_h * 0.0082), 0.0030, 0.0030, 0.0046, axis="Z", rot_euler_gltf=(-ang_h, 0, 0), segs=10, mat_idx=screw_mat_idx)
        bm_box(bm, (cx, cy + (radius + 0.0024) * c_h - ty_h * 0.0125, cz + (radius + 0.0024) * s_h - tz_h * 0.0125), (0.0122, 0.0015, 0.0110), rot_euler_gltf=(-ang_h - 0.24, 0, 0), mat_idx=band_mat_idx)
    elif axis == "Y":
        hx = cx + radius + 0.0062
        bm_beveled_box(bm, (hx, cy, cz + 0.0020), (0.0102, 0.0128, 0.0175), bevel_w=0.0018, segs=2, mat_idx=band_mat_idx)
        bm_cyl(bm, (hx, cy, cz + 0.0118), 0.0038, 0.0038, 0.0052, axis="Z", segs=14, mat_idx=screw_mat_idx)
        bm_chamfered_hex_gltf(bm, (hx, cy, cz + 0.0165), 0.0054, 0.0066, axis="Z", mat_idx=screw_mat_idx, chamfer=0.0009)
        bm_box(bm, (hx, cy, cz + 0.0200), (0.0014, 0.0078, 0.0014), mat_idx=s_mat)
    else:
        hy = cy + radius + 0.0062
        bm_beveled_box(bm, (cx, hy, cz), (0.0175, 0.0102, 0.0128), bevel_w=0.0018, segs=2, mat_idx=band_mat_idx)
        bm_cyl(bm, (cx + 0.0102, hy, cz), 0.0038, 0.0038, 0.0052, axis="X", segs=14, mat_idx=screw_mat_idx)
        bm_chamfered_hex_gltf(bm, (cx + 0.0148, hy, cz), 0.0054, 0.0066, axis="X", mat_idx=screw_mat_idx, chamfer=0.0009)
        bm_box(bm, (cx + 0.0182, hy, cz), (0.0014, 0.0014, 0.0078), mat_idx=s_mat)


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


def _add_sculpted_folded_rag(dst_bm, cx, base_y, cz, rx, rz, seed, midx=3, yaw_deg=0.0, thickness=0.0042, nx=18, nz=14):
    """Build a realistic folded woven cotton mechanic shop rag with crisp cloth pinch creases, stitched hem edges & clean 0..1 cloth UVs!"""
    rag_bm = bmesh.new()
    rag_uv = rag_bm.loops.layers.uv.verify()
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


def bm_lathe_gltf(bm, center_gltf, profile_rz, segs=72, mat_idx=0):
    """Revolve a closed (radius, z) profile around the glTF Z axis through center_gltf (quads, watertight)."""
    cx, cy, cz = center_gltf
    rings = []
    for r, z in profile_rz:
        rings.append([
            bm.verts.new(g2b(cx + r * math.cos(2.0 * math.pi * s / segs), cy + r * math.sin(2.0 * math.pi * s / segs), cz + z))
            for s in range(segs)
        ])
    faces = []
    for i in range(len(rings)):
        ring_a, ring_b = rings[i], rings[(i + 1) % len(rings)]
        for s in range(segs):
            s2 = (s + 1) % segs
            f = bm.faces.new((ring_a[s], ring_a[s2], ring_b[s2], ring_b[s]))
            f.material_index = mat_idx
            faces.append(f)
    return faces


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


def bm_lathe_y_uv(bm, uv_layer, center_gltf, profile_ryv, segs=36, mat_idx=0, yaw_offset=0.0):
    """Revolve an open (radius, y_local, v_uv) profile around glTF +Y with left-to-right cylindrical UVs facing +Z."""
    cx, cy, cz = center_gltf
    rings = []
    for r, y_loc, v_uv in profile_ryv:
        ring = []
        for s in range(segs):
            u = s / float(segs)
            th = yaw_offset + (u - 0.5) * 2.0 * math.pi
            ring.append(bm.verts.new(g2b(cx + r * math.sin(th), cy + y_loc, cz + r * math.cos(th))))
        rings.append((ring, v_uv))
    created = set()
    for i in range(len(rings) - 1):
        r0, v0 = rings[i]
        r1, v1 = rings[i + 1]
        for s in range(segs):
            s2 = (s + 1) % segs
            u0 = s / float(segs)
            u1 = (s + 1) / float(segs)
            try:
                f = bm.faces.new((r0[s], r0[s2], r1[s2], r1[s]))
                f.material_index = mat_idx
                for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    lp[uv_layer].uv = uv
                created.add(f)
            except ValueError:
                pass
    return created


def bm_tapered_tube_gltf(bm, pts_rx_ry_gltf, segs=12, mat_idx=0):
    """Sweep a smooth tube with per-point elliptical radii (x, y, z, rx, ry) in glTF coords."""
    pts = [g2b(p[0], p[1], p[2]) for p in pts_rx_ry_gltf]
    rxs = [p[3] for p in pts_rx_ry_gltf]
    rys = [p[4] for p in pts_rx_ry_gltf]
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
            ring.append(bm.verts.new(p + nrm * (rxs[i] * math.cos(th)) + b * (rys[i] * math.sin(th))))
        rings.append(ring)
    created = set()
    for i in range(n - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            s2 = (s + 1) % segs
            try:
                f = bm.faces.new((r0[s], r0[s2], r1[s2], r1[s]))
                f.material_index = mat_idx
                created.add(f)
            except ValueError:
                pass
    try:
        f0 = bm.faces.new(list(reversed(rings[0])))
        f0.material_index = mat_idx
        created.add(f0)
        f1 = bm.faces.new(rings[-1])
        f1.material_index = mat_idx
        created.add(f1)
    except ValueError:
        pass
    return created


def bm_sharpie_parts_box(bm, uv_layer, base_center_gltf, size_gltf, band_idx, yaw_deg=0.0, box_mat=0, label_mat=1):
    """Build a folded corrugated cardboard auto-parts box grounded at base_center_gltf.y with crisp Sharpie front/back labels."""
    cx, by, cz = base_center_gltf
    w, h, d = size_gltf
    hw, hd = w * 0.5, d * 0.5
    v_bands = ((344.0 / 512.0, 506.0 / 512.0), (174.0 / 512.0, 336.0 / 512.0), (6.0 / 512.0, 166.0 / 512.0))
    v_lo, v_hi = v_bands[band_idx % 3]
    c_y, s_y = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))

    def _xf(lx, ly, lz):
        return g2b(cx + lx * c_y + lz * s_y, by + ly, cz - lx * s_y + lz * c_y)

    prev_f = set(bm.faces)
    # Main corrugated box body + subtle top flap overlap seam & brown packing-tape center strip
    bm_beveled_box(bm, (cx, by + h * 0.5, cz), (w, h, d), rot_euler_gltf=(0.0, math.radians(yaw_deg), 0.0), bevel_w=0.004, segs=1, mat_idx=box_mat)
    # Top folded flaps (slight 2mm gap ridge along center)
    bm_box(bm, (cx + (-hd * 0.48) * s_y, by + h + 0.0018, cz + (-hd * 0.48) * c_y), (w - 0.004, 0.0032, hd * 0.94),
           rot_euler_gltf=(0.0, math.radians(yaw_deg), 0.0), mat_idx=box_mat)
    bm_box(bm, (cx + (+hd * 0.48) * s_y, by + h + 0.0018, cz + (+hd * 0.48) * c_y), (w - 0.004, 0.0032, hd * 0.94),
           rot_euler_gltf=(0.0, math.radians(yaw_deg), 0.0), mat_idx=box_mat)
    created_custom = set()
    # Crisp Sharpie-labeled kraft panels on +Z (front) and -Z (back) faces so text reads cleanly from either side
    for sgn_z in (+1.0, -1.0):
        lz = sgn_z * (hd + 0.0008)
        x_l, x_r = (-hw * 0.92, +hw * 0.92) if sgn_z > 0 else (+hw * 0.92, -hw * 0.92)
        y_b, y_t = h * 0.10, h * 0.92
        vs = [bm.verts.new(_xf(x_l, y_b, lz)), bm.verts.new(_xf(x_r, y_b, lz)),
              bm.verts.new(_xf(x_r, y_t, lz)), bm.verts.new(_xf(x_l, y_t, lz))]
        f = bm.faces.new(vs)
        f.material_index = label_mat
        for lp, uv in zip(f.loops, ((0.03, v_lo), (0.97, v_lo), (0.97, v_hi), (0.03, v_hi))):
            lp[uv_layer].uv = uv
        created_custom.add(f)
    return created_custom


def bm_oil_quart_bottle(bm, uv_layer, base_pos_gltf, body_mat, cap_mat, label_mat, yaw_deg=0.0):
    """Build a sculpted 1-quart automotive motor oil jug (Pennzoil/Valvoline style) with proper UV-mapped front/back labels."""
    ox, oy, oz = base_pos_gltf
    c_y, s_y = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))

    def _xf(lx, ly, lz):
        return g2b(ox + lx * c_y + lz * s_y, oy + ly, oz - lx * s_y + lz * c_y)

    q_bm = bmesh.new()
    bm_beveled_box(q_bm, (0.0, 0.082, 0.0), (0.094, 0.164, 0.056), bevel_w=0.012, segs=1, mat_idx=body_mat)
    bm_box(q_bm, (0.016, 0.172, 0.0), (0.052, 0.028, 0.044), rot_euler_gltf=(0.0, 0.0, -0.22), mat_idx=body_mat)
    bm_cyl(q_bm, (0.026, 0.194, 0.0), 0.013, 0.012, 0.024, axis="Y", segs=10, mat_idx=body_mat)
    bm_cyl(q_bm, (0.026, 0.210, 0.0), 0.0148, 0.0148, 0.016, axis="Y", segs=10, mat_idx=cap_mat)
    m_q = Matrix.Translation(g2b(ox, oy, oz)) @ Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
    bmesh.ops.transform(q_bm, matrix=m_q, verts=q_bm.verts)
    me_q = bpy.data.meshes.new("_tmp_oil_qt_uv")
    q_bm.to_mesh(me_q)
    q_bm.free()
    bm.from_mesh(me_q)
    bpy.data.meshes.remove(me_q)
    created_custom = set()
    for sgn_z in (+1.0, -1.0):
        lz = sgn_z * 0.0288
        x_l, x_r = (-0.035, +0.035) if sgn_z > 0 else (+0.035, -0.035)
        vs = [bm.verts.new(_xf(x_l, 0.030, lz)), bm.verts.new(_xf(x_r, 0.030, lz)),
              bm.verts.new(_xf(x_r, 0.146, lz)), bm.verts.new(_xf(x_l, 0.146, lz))]
        f = bm.faces.new(vs)
        f.material_index = label_mat
        for lp, uv in zip(f.loops, ((0.02, 0.02), (0.98, 0.02), (0.98, 0.98), (0.02, 0.98))):
            lp[uv_layer].uv = uv
        created_custom.add(f)
    return created_custom


def bm_solvent_tin(bm, uv_layer, base_pos_gltf, metal_mat, cap_mat, label_mat, yaw_deg=0.0):
    """Build a vintage rectangular F-style metal mineral-spirits solvent tin with rolled seams, spout, wire bail, and labels."""
    ox, oy, oz = base_pos_gltf
    c_y, s_y = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))

    def _xf(lx, ly, lz):
        return g2b(ox + lx * c_y + lz * s_y, oy + ly, oz - lx * s_y + lz * c_y)

    t_bm = bmesh.new()
    w, h, d = 0.114, 0.194, 0.068
    bm_beveled_box(t_bm, (0.0, h * 0.5, 0.0), (w, h, d), bevel_w=0.004, segs=1, mat_idx=metal_mat)
    # Rolled galvanized top & bottom chime rims
    bm_beveled_box(t_bm, (0.0, h + 0.002, 0.0), (w + 0.004, 0.005, d + 0.004), bevel_w=0.0012, segs=1, mat_idx=metal_mat)
    bm_beveled_box(t_bm, (0.0, 0.003, 0.0), (w + 0.004, 0.005, d + 0.004), bevel_w=0.0012, segs=1, mat_idx=metal_mat)
    # Offset raised screw-neck pour spout + crimson knurled metal cap
    bm_cyl(t_bm, (0.030, h + 0.012, 0.0), 0.0135, 0.0135, 0.018, axis="Y", segs=14, mat_idx=metal_mat)
    bm_cyl(t_bm, (0.030, h + 0.023, 0.0), 0.0155, 0.0150, 0.012, axis="Y", segs=14, mat_idx=cap_mat)
    # Top wire carry bail resting neatly toward the opposite end
    bail_pts = [(-0.036, h + 0.004, -0.016), (-0.036, h + 0.018, -0.014), (-0.010, h + 0.020, 0.0),
                (-0.036, h + 0.018, +0.014), (-0.036, h + 0.004, +0.016)]
    bm_tube_gltf(t_bm, bail_pts, 0.0020, segs=6, mat_idx=metal_mat)
    m_t = Matrix.Translation(g2b(ox, oy, oz)) @ Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
    bmesh.ops.transform(t_bm, matrix=m_t, verts=t_bm.verts)
    me_t = bpy.data.meshes.new("_tmp_solvent_tin")
    t_bm.to_mesh(me_t)
    t_bm.free()
    bm.from_mesh(me_t)
    bpy.data.meshes.remove(me_t)

    created_custom = set()
    for sgn_z in (+1.0, -1.0):
        lz = sgn_z * (d * 0.5 + 0.0008)
        x_l, x_r = (-w * 0.45, +w * 0.45) if sgn_z > 0 else (+w * 0.45, -w * 0.45)
        vs = [bm.verts.new(_xf(x_l, 0.018, lz)), bm.verts.new(_xf(x_r, 0.018, lz)),
              bm.verts.new(_xf(x_r, h - 0.016, lz)), bm.verts.new(_xf(x_l, h - 0.016, lz))]
        f = bm.faces.new(vs)
        f.material_index = label_mat
        for lp, uv in zip(f.loops, ((0.02, 0.02), (0.98, 0.02), (0.98, 0.98), (0.02, 0.98))):
            lp[uv_layer].uv = uv
        created_custom.add(f)
    return created_custom


def bm_gear_oil_bottle(bm, uv_layer, base_pos_gltf, body_mat, cap_mat, label_mat, yaw_deg=0.0):
    """Build an amber 80W-90 hypoid gear-oil quart bottle with tapered conical pour spout and grip ribs."""
    ox, oy, oz = base_pos_gltf
    c_y, s_y = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))

    def _xf(lx, ly, lz):
        return g2b(ox + lx * c_y + lz * s_y, oy + ly, oz - lx * s_y + lz * c_y)

    g_bm = bmesh.new()
    bm_beveled_box(g_bm, (0.0, 0.074, 0.0), (0.088, 0.148, 0.056), bevel_w=0.011, segs=1, mat_idx=body_mat)
    # Tapered shoulder neck + tall conical dispensing spout + ribbed dark cap
    bm_cyl(g_bm, (0.0, 0.156, 0.0), 0.036, 0.017, 0.024, axis="Y", segs=14, mat_idx=body_mat)
    bm_cyl(g_bm, (0.0, 0.174, 0.0), 0.0175, 0.0175, 0.014, axis="Y", segs=14, mat_idx=cap_mat)
    bm_cyl(g_bm, (0.0, 0.210, 0.0), 0.0155, 0.0042, 0.060, axis="Y", segs=14, mat_idx=body_mat)
    bm_cyl(g_bm, (0.0, 0.242, 0.0), 0.0052, 0.0046, 0.010, axis="Y", segs=10, mat_idx=cap_mat)
    # Molded grip ribs along side edges
    for ry in (0.042, 0.068, 0.094, 0.120):
        bm_box(g_bm, (0.0, ry, 0.0), (0.091, 0.004, 0.028), mat_idx=body_mat)
    m_g = Matrix.Translation(g2b(ox, oy, oz)) @ Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
    bmesh.ops.transform(g_bm, matrix=m_g, verts=g_bm.verts)
    me_g = bpy.data.meshes.new("_tmp_gear_oil")
    g_bm.to_mesh(me_g)
    g_bm.free()
    bm.from_mesh(me_g)
    bpy.data.meshes.remove(me_g)

    created_custom = set()
    for sgn_z in (+1.0, -1.0):
        lz = sgn_z * 0.0288
        x_l, x_r = (-0.034, +0.034) if sgn_z > 0 else (+0.034, -0.034)
        vs = [bm.verts.new(_xf(x_l, 0.022, lz)), bm.verts.new(_xf(x_r, 0.022, lz)),
              bm.verts.new(_xf(x_r, 0.132, lz)), bm.verts.new(_xf(x_l, 0.132, lz))]
        f = bm.faces.new(vs)
        f.material_index = label_mat
        for lp, uv in zip(f.loops, ((0.02, 0.02), (0.98, 0.02), (0.98, 0.98), (0.02, 0.98))):
            lp[uv_layer].uv = uv
        created_custom.add(f)
    return created_custom


def bm_antifreeze_jug(bm, uv_layer, base_pos_gltf, body_mat, cap_mat, label_mat, yaw_deg=0.0):
    """Build a heavy-duty 1-gallon dark charcoal-green antifreeze jug with molded side handle loop and yellow safety cap."""
    ox, oy, oz = base_pos_gltf
    c_y, s_y = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))

    def _xf(lx, ly, lz):
        return g2b(ox + lx * c_y + lz * s_y, oy + ly, oz - lx * s_y + lz * c_y)

    a_bm = bmesh.new()
    # Main lower tank + offset shoulder + molded hollow side carry handle on -X
    bm_beveled_box(a_bm, (0.012, 0.098, 0.0), (0.128, 0.196, 0.102), bevel_w=0.014, segs=1, mat_idx=body_mat)
    bm_beveled_box(a_bm, (0.026, 0.214, 0.0), (0.098, 0.056, 0.088), bevel_w=0.012, segs=1, mat_idx=body_mat)
    # Recessed side handle bar + top/bottom bridge struts on -X side
    bm_beveled_box(a_bm, (-0.064, 0.148, 0.0), (0.022, 0.118, 0.032), bevel_w=0.005, segs=1, mat_idx=body_mat)
    bm_beveled_box(a_bm, (-0.042, 0.205, 0.0), (0.056, 0.024, 0.034), bevel_w=0.005, segs=1, mat_idx=body_mat)
    bm_beveled_box(a_bm, (-0.042, 0.088, 0.0), (0.056, 0.024, 0.034), bevel_w=0.005, segs=1, mat_idx=body_mat)
    # Offset threaded spout & safety-yellow cap on +X shoulder
    bm_cyl(a_bm, (0.044, 0.252, 0.0), 0.019, 0.018, 0.028, axis="Y", segs=14, mat_idx=body_mat)
    bm_cyl(a_bm, (0.044, 0.270, 0.0), 0.0215, 0.0215, 0.018, axis="Y", segs=14, mat_idx=cap_mat)
    m_a = Matrix.Translation(g2b(ox, oy, oz)) @ Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
    bmesh.ops.transform(a_bm, matrix=m_a, verts=a_bm.verts)
    me_a = bpy.data.meshes.new("_tmp_antifreeze_jug")
    a_bm.to_mesh(me_a)
    a_bm.free()
    bm.from_mesh(me_a)
    bpy.data.meshes.remove(me_a)

    created_custom = set()
    for sgn_z in (+1.0, -1.0):
        lz = sgn_z * 0.0518
        x_l, x_r = (-0.040, +0.066) if sgn_z > 0 else (+0.066, -0.040)
        vs = [bm.verts.new(_xf(x_l, 0.036, lz)), bm.verts.new(_xf(x_r, 0.036, lz)),
              bm.verts.new(_xf(x_r, 0.176, lz)), bm.verts.new(_xf(x_l, 0.176, lz))]
        f = bm.faces.new(vs)
        f.material_index = label_mat
        for lp, uv in zip(f.loops, ((0.02, 0.02), (0.98, 0.02), (0.98, 0.98), (0.02, 0.98))):
            lp[uv_layer].uv = uv
        created_custom.add(f)
    return created_custom


def bm_steel_oil_funnel(bm, uv_layer, base_pos_gltf, body_mat, inside_mat, yaw_deg=0.0):
    """Build an old galvanized/tinned steel oil-drain spout funnel resting inverted or upright on a shelf (rolled lip, oily interior, side loop handle)."""
    fx, fy, fz = base_pos_gltf
    # Rest inverted on its wide rolled mouth (y=0.0) so the tapered steel pouring spout points cleanly up (iconic shop shelf silhouette!)
    prof_out = [
        (0.068, 0.000, 0.00),
        (0.071, 0.004, 0.06),
        (0.068, 0.009, 0.12),
        (0.065, 0.020, 0.22),
        (0.056, 0.048, 0.38),
        (0.024, 0.095, 0.62),
        (0.015, 0.115, 0.72),
        (0.011, 0.185, 0.96),
        (0.0085, 0.190, 1.00),
    ]
    created = bm_lathe_y_uv(bm, uv_layer, (fx, fy, fz), prof_out, segs=24, mat_idx=body_mat, yaw_offset=math.radians(yaw_deg))
    # Dark oil-stained inner throat cap inside the spout tip
    prof_tip = [(0.0085, 0.190, 0.95), (0.0065, 0.188, 0.70), (0.001, 0.175, 0.10)]
    created.update(bm_lathe_y_uv(bm, uv_layer, (fx, fy, fz), prof_tip, segs=12, mat_idx=inside_mat, yaw_offset=math.radians(yaw_deg)))
    # Stamped curved finger-loop handle riveted near the rolled funnel rim
    c_y, s_y = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
    h_pts = [
        (fx + r_l * c_y, fy + y_l, fz - r_l * s_y)
        for r_l, y_l in ((0.066, 0.014), (0.088, 0.018), (0.094, 0.036), (0.084, 0.054), (0.058, 0.050))
    ]
    bm_tube_gltf(bm, h_pts, 0.0036, segs=8, mat_idx=body_mat)
    return created


def finish_obj(name, bm, mat_list, loc_gltf=(0, 0, 0), uv_scale=1.0, smooth_angle=35.0, custom_uv=False, weighted_normals=False):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if not custom_uv:
        uv_box_project(bm, scale=uv_scale)
    if weighted_normals and smooth_angle is not None:
        sharp_rad = math.radians(smooth_angle)
        for e in bm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0.0) >= sharp_rad:
                e.smooth = False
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

    if weighted_normals:
        mod_wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
        mod_wn.mode = "FACE_AREA"
        mod_wn.weight = 50
        mod_wn.keep_sharp = True
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=mod_wn.name)
        obj.select_set(False)
    elif smooth_angle is not None:
        mod = obj.modifiers.new("EdgeSplit", "EDGE_SPLIT")
        mod.split_angle = math.radians(smooth_angle)
        mod.use_edge_angle = True
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.select_set(False)
    return obj


def _ground_obj_to_y(obj, target_y_gltf):
    """Shift a rotated Blender object vertically so its exact world-space minimum Z (= glTF Y) rests flush on target_y_gltf."""
    bpy.context.view_layer.update()
    mw = obj.matrix_world
    min_z = min((mw @ v.co).z for v in obj.data.vertices)
    obj.location.z += float(target_y_gltf) - min_z
    bpy.context.view_layer.update()
    return obj


# ---------------------------------------------------------------------------
# CC0 Poly Haven Laser-Scanned Studio Photogrammetry Loader & Deduplicator
# ---------------------------------------------------------------------------
def _load_polyhaven_raw(name, max_tex_res=512, exclude_substrings=("icosphere",)):
    """
    Import a CC0 Poly Haven glTF asset ONCE, downscale oversized textures cleanly,
    wire packed ARM occlusion into glTF Material Output, cache normalized submesh
    datablocks, and reuse shared materials across every placement so each texture set
    is packed ONLY ONCE in assets/garage.glb.
    """
    if name in _POLYHAVEN_RAW_CACHE:
        return _POLYHAVEN_RAW_CACHE[name]

    gltf_path = os.path.join(POLYHAVEN_DIR, name, f"{name}.gltf")
    if not os.path.exists(gltf_path):
        raise FileNotFoundError(f"Missing CC0 Poly Haven photogrammetry glTF: {gltf_path}")

    before_objs = set(bpy.data.objects)
    before_mats = set(bpy.data.materials)
    before_imgs = set(bpy.data.images)

    bpy.ops.import_scene.gltf(filepath=gltf_path)
    bpy.context.view_layer.update()

    new_objs = [o for o in bpy.data.objects if o not in before_objs]
    new_mats = [m for m in bpy.data.materials if m not in before_mats]
    new_imgs = [im for im in bpy.data.images if im not in before_imgs]

    # Downscale & cleanly repack ALL imported textures so Blender encodes compact JPEGs
    # (never copying raw 800KB+ disk JPEGs verbatim!) keeping assets/garage.glb <= 5.45 MB.
    img_remap = {}
    lamp_arm_mask_uv = None
    vise_grease = _vise_grease_mask(new_objs) if name == "bench_vice_01" else None
    for im in new_imgs:
        w, h = im.size[0], im.size[1]
        if w <= 0 or h <= 0:
            continue
        is_color = im.colorspace_settings.name == "sRGB"
        lname_pre = im.name.lower()
        is_vice_hero_nrm = (name == "bench_vice_01" and ("nor" in lname_pre or "bump" in lname_pre))
        target_res = max_tex_res if (is_color or is_vice_hero_nrm) else min(512, max(256, int(round(max_tex_res * 0.55))))
        if max(w, h) > target_res:
            scale_f = target_res / float(max(w, h))
            nw = max(64, int(round(w * scale_f)))
            nh = max(64, int(round(h * scale_f)))
            im.scale(nw, nh)
            w, h = nw, nh

        buf = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(buf)
        arr = buf.reshape((h, w, 4))
        lname_im = im.name.lower()

        # Reference-matched industrial re-tinting of CC0 Poly Haven photogrammetry maps
        if name == "bench_vice_01":
            # The scan's own surface: worn green paint over cream primer, rust in the recesses and bare iron where hands
            # and work rub it (blind round 3 named the old charcoal re-tint "uniform dark material"). Only a light
            # unsharp mask for close-up crispness; colors and the scan's dielectric paint versus bare metal stay.
            g_m = _resize_nearest(vise_grease, h, w) if vise_grease is not None else None
            if is_color:
                rgb_c = arr[:, :, :3]
                blur_c = np.stack([_box_blur(rgb_c[:, :, c], radius=1) for c in range(3)], axis=-1)
                arr[:, :, :3] = np.clip(rgb_c + 0.35 * (rgb_c - blur_c), 0.0, 1.0)
                if g_m is not None:
                    grease_rgb = np.array([0.105, 0.085, 0.058], dtype=np.float32)
                    arr[:, :, :3] = arr[:, :, :3] * (1.0 - 0.72 * g_m[:, :, None]) + grease_rgb * 0.72 * g_m[:, :, None]
            elif "arm" in lname_im or "rough" in lname_im:
                arr[:, :, 0] = np.clip(arr[:, :, 0], 0.22, 1.0)
                if g_m is not None:
                    arr[:, :, 1] = arr[:, :, 1] * (1.0 - 0.8 * g_m) + 0.30 * 0.8 * g_m
            elif "nor" in lname_im or "bump" in lname_im:
                # Preserve crisp 1024px photogrammetry normal map + blend subtle high-frequency cast-iron sand-casting micro-grain!
                if w == h:
                    grain_h = _fbm(w, [96, 224, 384], 913)
                    grain_n = _sobel_normal(grain_h, 1.65)
                    nx = (arr[:, :, 0] * 2.0 - 1.0) * 1.12 + (grain_n[:, :, 0] * 2.0 - 1.0) * 0.28
                    ny = (arr[:, :, 1] * 2.0 - 1.0) * 1.12 + (grain_n[:, :, 1] * 2.0 - 1.0) * 0.28
                    nz = np.maximum(0.18, arr[:, :, 2] * 2.0 - 1.0)
                    inv_n = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
                    arr[:, :, 0] = np.clip(nx * inv_n * 0.5 + 0.5, 0.0, 1.0)
                    arr[:, :, 1] = np.clip(ny * inv_n * 0.5 + 0.5, 0.0, 1.0)
                    arr[:, :, 2] = np.clip(nz * inv_n * 0.5 + 0.5, 0.0, 1.0)
        elif name == "desk_lamp_arm_01":
            vv = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
            uu = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
            is_arm_uv = (vv > 0.72) | (uu > 0.87)
            if is_color:
                r_c, g_c, b_c = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
                lum_c = 0.299 * r_c + 0.587 * g_c + 0.114 * b_c
                is_orange = np.clip(((r_c - b_c) - 0.10) * 6.5, 0.0, 1.0) * np.clip((r_c - 0.18) * 5.0, 0.0, 1.0)
                arm_m = is_orange * is_arm_uv.astype(np.float32)
                shade_m = is_orange * (1.0 - is_arm_uv.astype(np.float32))
                # Articulated arms -> authentic brushed aluminum/steel (#b0b7be), preserving dark scratch patina!
                v_arm = np.clip(0.46 + 0.42 * lum_c, 0.24, 0.82)
                arm_rgb = np.stack([v_arm * 0.96, v_arm * 0.99, v_arm * 1.03], axis=-1)
                # Outer shade & mounting yoke -> muted dark industrial charcoal-slate (#2b3036), preserving white reflector!
                v_sh = np.clip(0.11 + 0.15 * lum_c, 0.06, 0.26)
                sh_rgb = np.stack([v_sh * 0.94, v_sh * 0.98, v_sh * 1.05], axis=-1)
                rgb_out = (
                    arr[:, :, :3] * (1.0 - np.clip(arm_m + shade_m, 0.0, 1.0)[:, :, None])
                    + arm_rgb * arm_m[:, :, None]
                    + sh_rgb * shade_m[:, :, None]
                )
                arr[:, :, :3] = np.clip(rgb_out, 0.0, 1.0)
            elif "arm" in lname_im or "rough" in lname_im:
                # ARM: R=AO, G=Roughness, B=Metalness -> brushed steel arms + satin charcoal enamel shade
                arm_f = is_arm_uv.astype(np.float32)
                arr[:, :, 1] = np.clip(arr[:, :, 1] * (1.0 - 0.45 * arm_f) + 0.28 * 0.45 * arm_f, 0.20, 0.85)
                arr[:, :, 2] = np.clip(np.maximum(arr[:, :, 2], 0.84 * arm_f), 0.0, 0.94)
        elif name == "power_box_01" and is_color:
            # Darken bright white electrical box to weathered industrial slate-gray (#767d84) so it sits quietly on CMU wall!
            arr[:, :, 0] = np.clip(arr[:, :, 0] * 0.54, 0.02, 0.68)
            arr[:, :, 1] = np.clip(arr[:, :, 1] * 0.57, 0.02, 0.72)
            arr[:, :, 2] = np.clip(arr[:, :, 2] * 0.61, 0.02, 0.76)
        elif name == "worn_metal_rack" and is_color:
            # Neutralize olive-green tint into weathered dark industrial steel-gray matching workshop shelving
            r_c, g_c, b_c = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
            lum_c = 0.299 * r_c + 0.587 * g_c + 0.114 * b_c
            desat_r = lum_c[:, :, None] + (arr[:, :, :3] - lum_c[:, :, None]) * 0.32
            arr[:, :, :3] = np.clip(desat_r * np.array([0.84, 0.86, 0.90], dtype=np.float32), 0.02, 0.72)
        elif name in ("all_purpose_cleaner", "bleach_bottle") and is_color:
            # Weather loud neon pink/purple retail bottles into gritty, muted automotive workshop chemical jugs!
            r_c, g_c, b_c = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
            lum_c = 0.299 * r_c + 0.587 * g_c + 0.114 * b_c
            sat_k = 0.30 if name == "all_purpose_cleaner" else 0.24
            muted = lum_c[:, :, None] + (arr[:, :, :3] - lum_c[:, :, None]) * sat_k
            tint = np.array([0.78, 0.76, 0.72], dtype=np.float32) if name == "all_purpose_cleaner" else np.array([0.72, 0.75, 0.76], dtype=np.float32)
            arr[:, :, :3] = np.clip(muted * tint, 0.03, 0.74)
        elif name == "Drill_01":
            # Tone down bright neon-lime cordless drill into a scuffed 1990s ochre/mustard DeWalt-style shop drill
            # with dark oil grime rubbed into the grip and lower housing.
            if is_color:
                r_c, g_c, b_c = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
                lum_c = 0.299 * r_c + 0.587 * g_c + 0.114 * b_c
                is_neon = np.clip((((r_c + g_c) * 0.5 - b_c) - 0.12) * 5.0, 0.0, 1.0) * np.clip((g_c - 0.22) * 4.5, 0.0, 1.0)
                scuff = _fbm(max(w, h), [8, 24, 64], 613)[:h, :w]
                grime = _fbm(max(w, h), [5, 16, 40], 619)[:h, :w]
                oil_blot = np.clip((grime - 0.42) * 2.2, 0.0, 1.0)
                # Classic weathered 1990s mustard/ochre shell (deep golden-ochre, zero lime-green cast)
                ochre = np.stack([
                    np.clip(lum_c * 0.58 + 0.04, 0.06, 0.48),
                    np.clip(lum_c * 0.36 + 0.02, 0.04, 0.30),
                    np.clip(lum_c * 0.09, 0.01, 0.09),
                ], axis=-1) * (0.72 + 0.32 * scuff[:, :, None])
                oil_rgb = np.array([0.055, 0.048, 0.038], dtype=np.float32)
                ochre = ochre * (1.0 - 0.52 * oil_blot[:, :, None]) + oil_rgb * (0.52 * oil_blot[:, :, None])
                # Darken grip & rubberized trim with shop grease patina
                dark_m = (1.0 - is_neon)
                dark_rgb = arr[:, :, :3] * (0.78 - 0.22 * oil_blot[:, :, None]) + oil_rgb * (0.14 * oil_blot[:, :, None])
                arr[:, :, :3] = np.clip(ochre * is_neon[:, :, None] + dark_rgb * dark_m[:, :, None], 0.015, 0.54)
            elif "arm" in lname_im or "rough" in lname_im:
                arr[:, :, 1] = np.clip(arr[:, :, 1] * 0.65 + 0.32, 0.46, 0.84)

        fresh = bpy.data.images.new(f"PH_{im.name}", width=w, height=h, alpha=False, float_buffer=False)
        fresh.colorspace_settings.name = im.colorspace_settings.name
        fresh.pixels.foreach_set(arr.ravel())
        fresh.pack()
        img_remap[im] = fresh

    # Standardize material naming (Mat_PH_*) and wire ARM Red-channel AO for glTF export
    occ_group = _get_gltf_occlusion_group()
    for m in new_mats:
        if not m.name.startswith("Mat_PH_"):
            m.name = f"Mat_PH_{m.name}"
        m.use_fake_user = True
        if m.use_nodes and m.node_tree is not None:
            nt = m.node_tree
            for node in nt.nodes:
                if node.type == "TEX_IMAGE" and node.image in img_remap:
                    node.image = img_remap[node.image]
            sep_node = next((n for n in nt.nodes if n.type == "SEPARATE_COLOR"), None)
            has_occ = any(
                n.type == "GROUP" and n.node_tree and n.node_tree.name == "glTF Material Output"
                for n in nt.nodes
            )
            if sep_node is not None and not has_occ:
                g_out = nt.nodes.new("ShaderNodeGroup")
                g_out.node_tree = occ_group
                nt.links.new(sep_node.outputs["Red"], g_out.inputs["Occlusion"])
            if "desk_lamp_arm_01_light" in m.name.lower():
                bsdf = nt.nodes.get("Principled BSDF")
                if bsdf is not None:
                    bsdf.inputs["Base Color"].default_value = (1.0, 0.94, 0.78, 1.0)
                    if "Emission Color" in bsdf.inputs:
                        bsdf.inputs["Emission Color"].default_value = (1.0, 0.86, 0.56, 1.0)
                    if "Emission Strength" in bsdf.inputs:
                        bsdf.inputs["Emission Strength"].default_value = 4.2
    for old_im in img_remap:
        if old_im.users == 0:
            bpy.data.images.remove(old_im)

    submeshes = {}
    for o in new_objs:
        lname = o.name.lower()
        if o.type == "MESH" and not any(sub in lname for sub in exclude_substrings):
            me_copy = o.data.copy()
            me_copy.transform(o.matrix_world)
            if len(me_copy.uv_layers) > 0:
                me_copy.uv_layers[0].name = "UVMap"
            while len(me_copy.color_attributes) > 0:
                me_copy.color_attributes.remove(me_copy.color_attributes[0])
            me_copy.use_fake_user = True
            submeshes[o.name] = me_copy

    for o in new_objs:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)

    entry = {"submeshes": submeshes, "mats": new_mats}
    _POLYHAVEN_RAW_CACHE[name] = entry
    return entry


def import_polyhaven_asset(
    name,
    target_parent_or_name=None,
    target_bbox_size_or_scale=1.0,
    location=(0.0, 0.0, 0.0),
    rotation_euler=(0.0, 0.0, 0.0),
    decimate_ratio=1.0,
    max_tex_res=512,
    include_submeshes=None,
    pivot_z_override=None,
    submesh_rotations=None,
):
    """
    Instantiate a cached CC0 Poly Haven laser-scanned photogrammetry asset with
    normalized bottom-center pivot (min_z = 0), optional clean decimation, exact
    scale/size, and placement at glTF Y-up `location` with Blender Z-up `rotation_euler`.
    """
    raw = _load_polyhaven_raw(name, max_tex_res=max_tex_res)
    selected_names = list(raw["submeshes"].keys())
    if include_submeshes is not None:
        inc_set = set(include_submeshes)
        selected_names = [sn for sn in selected_names if sn in inc_set]
    if not selected_names:
        raise RuntimeError(f"No matching submeshes for Poly Haven asset {name} ({include_submeshes})")

    tmp_objs = []
    for sn in selected_names:
        me_inst = raw["submeshes"][sn].copy()
        if submesh_rotations and sn in submesh_rotations:
            pivot_pt, rot_vec = submesh_rotations[sn]
            p_vec = Vector(pivot_pt)
            rot_m = Euler(rot_vec, "XYZ").to_matrix().to_4x4()
            xf = Matrix.Translation(p_vec) @ rot_m @ Matrix.Translation(-p_vec)
            me_inst.transform(xf)
        o_tmp = bpy.data.objects.new(f"_ph_tmp_{sn}", me_inst)
        bpy.context.collection.objects.link(o_tmp)
        tmp_objs.append(o_tmp)

    bpy.ops.object.select_all(action="DESELECT")
    for o_tmp in tmp_objs:
        o_tmp.select_set(True)
    bpy.context.view_layer.objects.active = tmp_objs[0]
    if len(tmp_objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = target_parent_or_name or name
    obj.data.name = obj.name

    tri_count = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    if decimate_ratio < 0.999 and tri_count > 1200:
        mod = obj.modifiers.new("PHDecimate", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = float(decimate_ratio)
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)

    me = obj.data
    verts = me.vertices
    xs = [v.co.x for v in verts]
    ys = [v.co.y for v in verts]
    zs = [v.co.z for v in verts]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    pz = min(zs) if pivot_z_override is None else float(pivot_z_override)
    me.transform(Matrix.Translation(Vector((-cx, -cy, -pz))))

    sx = max(xs) - min(xs)
    sy = max(ys) - min(ys)
    sz = max(zs) - min(zs)
    if isinstance(target_bbox_size_or_scale, (int, float)):
        s_vec = (float(target_bbox_size_or_scale),) * 3
    elif isinstance(target_bbox_size_or_scale, (tuple, list)) and len(target_bbox_size_or_scale) == 3:
        s_vec = tuple(float(v) for v in target_bbox_size_or_scale)
    elif isinstance(target_bbox_size_or_scale, dict):
        if "height" in target_bbox_size_or_scale:
            sf = float(target_bbox_size_or_scale["height"]) / max(sz, 1e-4)
        elif "width" in target_bbox_size_or_scale:
            sf = float(target_bbox_size_or_scale["width"]) / max(sx, 1e-4)
        else:
            sf = float(target_bbox_size_or_scale.get("max_dim", 1.0)) / max(sx, sy, sz, 1e-4)
        s_vec = (sf, sf, sf)
    else:
        s_vec = (1.0, 1.0, 1.0)

    if s_vec != (1.0, 1.0, 1.0):
        me.transform(Matrix.Diagonal((s_vec[0], s_vec[1], s_vec[2], 1.0)))

    if len(me.uv_layers) > 0:
        me.uv_layers[0].name = "UVMap"
    for p in me.polygons:
        p.use_smooth = True

    obj.location = g2b(*location)
    obj.rotation_euler = rotation_euler
    return obj


def _join_objects_into(target_name, parts, loc_gltf=(0.0, 0.0, 0.0), rot_euler=(0.0, 0.0, 0.0)):
    """
    Bake each part's local transform into its mesh, unify UV0 name to 'UVMap', join
    all parts cleanly into one mesh object named `target_name` at `loc_gltf` / `rot_euler`.
    """
    valid = [o for o in parts if o is not None and o.type == "MESH"]
    if not valid:
        raise RuntimeError(f"_join_objects_into({target_name}) received zero mesh parts")

    for o in valid:
        me = o.data
        if len(me.uv_layers) == 0:
            me.uv_layers.new(name="UVMap")
        else:
            me.uv_layers[0].name = "UVMap"
        while len(me.color_attributes) > 0:
            me.color_attributes.remove(me.color_attributes[0])
        xf = o.matrix_basis.copy()
        if xf != Matrix.Identity(4):
            me.transform(xf)
            o.location = (0.0, 0.0, 0.0)
            o.rotation_euler = (0.0, 0.0, 0.0)
            o.scale = (1.0, 1.0, 1.0)

    bpy.ops.object.select_all(action="DESELECT")
    for o in valid:
        o.select_set(True)
    bpy.context.view_layer.objects.active = valid[0]
    if len(valid) > 1:
        bpy.ops.object.join()
    merged = bpy.context.view_layer.objects.active
    merged.name = target_name
    merged.data.name = target_name
    merged.location = g2b(*loc_gltf)
    merged.rotation_euler = rot_euler
    return merged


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

    # Back & Left Full-Height Masonry Walls + Right Lower Curb with REAL 3D PHYSICAL DISPLACEMENT on Back Wall!
    # 1 tile = 1.62m (real brick_wall_08 masonry scale -> uv_scale = 0.617!)
    bm = bmesh.new()
    # Structural light-tight backing behind the displaced interior back wall (front face at z=-3.168, clear of deepest mortar!)
    bm_box(bm, (0.0, 1.50, -3.238), (6.95, 3.04, 0.14), mat_idx=0)
    # Full-height Left Wall framing the West garage window cleanly (z=-0.36..+1.26, y=1.26..2.04)
    bm_box(bm, (-3.47, 0.63, 0.0), (0.14, 1.26, 6.50), mat_idx=0)
    bm_box(bm, (-3.47, 2.13, -1.78), (0.14, 1.80, 2.86), mat_idx=0)
    bm_box(bm, (-3.47, 2.13, +2.23), (0.14, 1.80, 1.94), mat_idx=0)
    bm_box(bm, (-3.47, 2.53, +0.45), (0.14, 0.98, 1.62), mat_idx=0)
    # Right lower curb + front garage door piers
    bm_box(bm, (+3.47, 0.60, -1.55), (0.14, 1.20, 3.30), mat_idx=0)
    bm_box(bm, (+3.47, 0.60, +2.35), (0.14, 1.20, 1.75), mat_idx=0)
    bm_box(bm, (-3.00, 1.50, +3.22), (0.90, 3.04, 0.14), mat_idx=0)
    bm_box(bm, (+3.00, 1.50, +3.22), (0.90, 3.04, 0.14), mat_idx=0)
    bm_box(bm, (0.0, 2.66, +3.22), (5.20, 0.76, 0.14), mat_idx=0)
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=6, use_grid_fill=True)
    cmu_shell_obj = finish_obj("_cmu_shell_walls", bm, [mats["cmu_wall"]], uv_scale=0.617, smooth_angle=30.0)

    # Real 3D Physically Displaced Back Masonry Wall (subdivided grid + Blender Displace modifier driven by brick_wall_08_disp_1k!)
    # Mortar joints recess 9-11mm inward behind z=-3.15 so raking tungsten lamp & overhead tubes cast real physical micro-shadows!
    bm_bw = bmesh.new()
    bw_uv = bm_bw.loops.layers.uv.verify()
    nx_bw, ny_bw = 160, 96
    xs_bw = np.linspace(-3.40, +3.40, nx_bw + 1, dtype=np.float32)
    ys_bw = np.linspace(0.0, 3.00, ny_bw + 1, dtype=np.float32)
    grid_v = [[bm_bw.verts.new(g2b(float(gx), float(gy), -3.150)) for gx in xs_bw] for gy in ys_bw]
    for iy in range(ny_bw):
        for ix in range(nx_bw):
            f = bm_bw.faces.new((grid_v[iy][ix], grid_v[iy][ix + 1], grid_v[iy + 1][ix + 1], grid_v[iy + 1][ix]))
            f.material_index = 0
            f.smooth = True
            for lp in f.loops:
                vco = lp.vert.co
                lp[bw_uv].uv = (vco.x * 0.617, vco.z * 0.617)
    back_disp_obj = finish_obj("_cmu_back_displaced", bm_bw, [mats["cmu_wall"]], smooth_angle=55.0, custom_uv=True)
    disp_img_path = os.path.join(POLYHAVEN_TEX_DIR, "brick_wall_08", "brick_wall_08_disp_1k.png")
    disp_img = bpy.data.images.load(disp_img_path, check_existing=False)
    disp_img.colorspace_settings.name = "Non-Color"
    disp_tex = bpy.data.textures.new("_BrickWallDispTex", type="IMAGE")
    disp_tex.image = disp_img
    disp_tex.extension = "REPEAT"
    dmod = back_disp_obj.modifiers.new("BrickWallDisplace", "DISPLACE")
    dmod.texture = disp_tex
    dmod.texture_coords = "UV"
    dmod.uv_layer = "UVMap"
    dmod.direction = "NORMAL"
    dmod.mid_level = 0.80
    dmod.strength = 0.013
    bpy.ops.object.select_all(action="DESELECT")
    back_disp_obj.select_set(True)
    bpy.context.view_layer.objects.active = back_disp_obj
    bpy.ops.object.modifier_apply(modifier=dmod.name)
    bpy.data.textures.remove(disp_tex)
    bpy.data.images.remove(disp_img)
    objs.append(_join_objects_into("garage_cmu_walls", [cmu_shell_obj, back_disp_obj], loc_gltf=(0.0, 0.0, 0.0)))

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

    # Galvanized EMT Electrical Conduit + Real CC0 Poly Haven power_box_01 Industrial Breaker Junction Box!
    # Shifted cleanly left to x=-1.96 on back CMU wall (21cm clear of torque wall chart and outside hero dyno frame!)
    bm = bmesh.new()
    bm_cyl(bm, (-1.96, 2.24, -3.125), 0.012, 0.012, 1.44, axis="Y", segs=12, mat_idx=0)
    for sy in (1.76, 2.24, 2.75):
        bm_box(bm, (-1.96, sy, -3.125), (0.045, 0.022, 0.028), mat_idx=0)
    bm_cyl(bm, (-0.27, 2.78, -3.125), 0.011, 0.011, 3.42, axis="X", segs=12, mat_idx=0)
    # Left wall EMT conduit + metal duplex outlet between shelving & red tool chest
    bm_cyl(bm, (-3.37, 2.12, -1.74), 0.011, 0.011, 1.66, axis="Y", segs=12, mat_idx=0)
    for sy in (1.62, 2.25, 2.75):
        bm_box(bm, (-3.37, sy, -1.74), (0.028, 0.022, 0.044), mat_idx=0)
    bm_beveled_box(bm, (-3.36, 1.28, -1.74), (0.052, 0.120, 0.084), bevel_w=0.005, segs=1, mat_idx=0)
    bm_box(bm, (-3.332, 1.28, -1.74), (0.008, 0.085, 0.052), mat_idx=1)
    cord_pts = [
        (-1.86, 1.25, -3.10),
        (-1.68, 1.04, -3.05),
        (-1.32, 0.94, -2.96),
        (-0.92, 0.91, -2.86),
        (-0.58, 0.91, -2.72),
    ]
    bm_tube_gltf(bm, cord_pts, 0.0045, segs=8, mat_idx=1)
    conduit_base = finish_obj("garage_conduit_pipes", bm, [mats["galv_steel"], mats["rubber_black"]], uv_scale=2.0, smooth_angle=35.0)
    # Real laser-scanned Poly Haven power_box_01 mounted flush on back CMU wall (weathered slate-gray, clear of wall chart & dyno!)
    power_box_obj = import_polyhaven_asset(
        "power_box_01",
        target_parent_or_name="_ph_power_box",
        target_bbox_size_or_scale=0.60,
        location=(-1.96, 1.24, -3.118),
        rotation_euler=(0.0, 0.0, 0.0),
        decimate_ratio=0.20,
        max_tex_res=384,
        submesh_rotations={
            "power_box_01_door": ((-0.168, -0.046, 0.0), (0.0, 0.0, math.radians(96.0))),
        },
    )
    objs.append(_join_objects_into("garage_conduit", [conduit_base, power_box_obj], loc_gltf=(0.0, 0.0, 0.0)))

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

    # Left of pegboard on back CMU wall: Weathered Torque Conversion Chart with subtle torn translucent-amber masking tape corners!
    _add_wall_poster(-1.42, 1.64, -3.12, 0.44, 0.56, 0.0, 0.5, frame_mat=1)
    # 4 wafer-thin irregular torn-end weathered masking-tape strips holding the poster corners (zero stark white boxes!)
    tape_specs = [
        (-1.628, 1.908, +0.68, 0.056, 0.015, 0),
        (-1.212, 1.906, -0.74, 0.052, 0.016, 1),
        (-1.626, 1.372, -0.70, 0.054, 0.015, 2),
        (-1.214, 1.374, +0.65, 0.050, 0.014, 3),
    ]
    for tx_t, ty_t, tang, t_len, t_wid, t_seed in tape_specs:
        c_t, s_t = math.cos(tang), math.sin(tang)
        hw, hh = t_len * 0.5, t_wid * 0.5
        # Slightly irregular torn paper ends at x = -hw and x = +hw (5 ribs across width)
        n_ribs = 5
        left_jag = [((-0.0022 if (i % 2 == 0) else 0.0018) * (1.0 if (t_seed % 2 == 0) else -0.8)) for i in range(n_ribs)]
        right_jag = [((0.0020 if ((i + t_seed) % 2 == 0) else -0.0017)) for i in range(n_ribs)]
        front_grid = []
        back_grid = []
        for ix, u_x in enumerate((0.0, 0.25, 0.5, 0.75, 1.0)):
            f_row, b_row = [], []
            for iy in range(n_ribs):
                v_y = iy / float(n_ribs - 1)
                lx = (u_x - 0.5) * t_len
                if ix == 0:
                    lx += left_jag[iy]
                elif ix == 4:
                    lx += right_jag[iy]
                ly = (v_y - 0.5) * t_wid
                # Subtle organic 0.25mm paper ripple across the poster frame step
                lz_off = 0.00055 + 0.00022 * math.sin(u_x * math.pi + t_seed * 1.1)
                wx = tx_t + lx * c_t - ly * s_t
                wy = ty_t + lx * s_t + ly * c_t
                f_row.append((ch_bm.verts.new(g2b(wx, wy, -3.1165 + lz_off)), (u_x, v_y)))
                b_row.append((ch_bm.verts.new(g2b(wx, wy, -3.1172)), (u_x, v_y)))
            front_grid.append(f_row)
            back_grid.append(b_row)
        for ix in range(4):
            for iy in range(n_ribs - 1):
                v00, uv00 = front_grid[ix][iy]
                v10, uv10 = front_grid[ix + 1][iy]
                v11, uv11 = front_grid[ix + 1][iy + 1]
                v01, uv01 = front_grid[ix][iy + 1]
                ft = ch_bm.faces.new((v00, v10, v11, v01))
                ft.material_index = 2
                for lp, uvc in zip(ft.loops, (uv00, uv10, uv11, uv01)):
                    lp[uv_l].uv = uvc
        # Thin side edges closing the wafer-thin tape strip
        for ix in range(4):
            for row_idx, rev in ((0, False), (n_ribs - 1, True)):
                a0, a1 = front_grid[ix][row_idx][0], front_grid[ix + 1][row_idx][0]
                b0, b1 = back_grid[ix][row_idx][0], back_grid[ix + 1][row_idx][0]
                verts_e = (b0, b1, a1, a0) if not rev else (a0, a1, b1, b0)
                fe = ch_bm.faces.new(verts_e)
                fe.material_index = 2
                for lp in fe.loops:
                    lp[uv_l].uv = (0.5, 0.05)
    # Each chart is its own top-level node, left to right, so garage_world.js LAYOUT can move them separately
    chart_mats = [mats["wall_charts"], mats["dark_iron"], mats["masking_tape"]]
    objs.append(finish_obj("wall_chart_0", ch_bm, chart_mats, smooth_angle=30.0, custom_uv=True))
    ch_bm = bmesh.new()
    uv_l = ch_bm.loops.layers.uv.verify()
    # Above/left of phone on back CMU wall: Framed ThermoLock-82 Flow Schematic (+1.48, 2.24, -3.12)
    _add_wall_poster(1.48, 2.24, -3.12, 0.56, 0.42, 0.5, 1.0, frame_mat=1)
    objs.append(finish_obj("wall_chart_1", ch_bm, chart_mats, smooth_angle=30.0, custom_uv=True))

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
    # Constructed from 5 real physical longitudinal timber planks with 2.5mm deep 3D plank grooves
    # and a worn rounded bullnose front edge where wood grain wraps seamlessly over the lip!
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()
    oak_custom_uv = set()

    # Build 5 glued longitudinal solid-oak planks spanning z = -2.975..-2.125 (total 0.850m)
    # Seam Z positions: -2.810, -2.635, -2.460, -2.280 (dyno feet at -2.422/-2.298 & calipers at -2.17 rest on solid plank flats!)
    plank_z_edges = [-2.975, -2.810, -2.635, -2.460, -2.280, -2.125]
    plank_u_offsets = [0.08, 0.37, 0.64, 0.16, 0.49]
    y_top = 0.900
    y_bot = 0.845
    groove_d = 0.0028   # real physical 2.8mm deep beveled plank groove!
    groove_hw = 0.0023  # 4.6mm total groove width between adjacent plank chamfers
    nx_bench = 24       # subtle organic hand-worn front bullnose undulation along 2.40m length!
    xs_bench = np.linspace(-1.20, +1.20, nx_bench)

    for pi in range(5):
        z0 = plank_z_edges[pi]
        z1 = plank_z_edges[pi + 1]
        is_back = (pi == 0)
        is_front = (pi == 4)
        # Build closed 2D cross-section profile (y, z) around this plank in CCW order in YZ (extruded along X)
        prof_yz = []
        # Back-top corner (either outer back bevel or 2.5mm plank groove shoulder)
        if is_back:
            prof_yz.append((y_bot + 0.004, z0))
            prof_yz.append((y_top - 0.004, z0))
            prof_yz.append((y_top, z0 + 0.004))
        else:
            prof_yz.append((y_bot, z0))
            prof_yz.append((y_top - groove_d, z0))
            prof_yz.append((y_top - groove_d * 0.45, z0 + groove_hw * 0.55))
            prof_yz.append((y_top, z0 + groove_hw))
        # Mid-top vertex for clean shading across plank flat
        prof_yz.append((y_top, 0.5 * (z0 + z1)))
        # Front-top corner: either 2.5mm plank groove OR generous 10mm 5-segment worn rounded bullnose!
        if is_front:
            r_top = 0.0105  # 10.5mm worn rounded bullnose top radius
            r_bot = 0.0060  # 6mm bottom bullnose edge radius
            # 5 smooth segments around the top bullnose arc (angle 90 deg -> 0 deg)
            for k_arc in range(6):
                ang = (math.pi * 0.5) * (1.0 - k_arc / 5.0)
                prof_yz.append((y_top - r_top + r_top * math.sin(ang), z1 - r_top + r_top * math.cos(ang)))
            # Mid vertical front apron face of the thick 55mm oak slab
            prof_yz.append((0.5 * (y_top - r_top + y_bot + r_bot), z1))
            # 3 smooth segments around the lower front lip (angle 0 deg -> -90 deg)
            for k_arc in range(4):
                ang = -(math.pi * 0.5) * (k_arc / 3.0)
                prof_yz.append((y_bot + r_bot + r_bot * math.sin(ang), z1 - r_bot + r_bot * math.cos(ang)))
        else:
            prof_yz.append((y_top, z1 - groove_hw))
            prof_yz.append((y_top - groove_d * 0.45, z1 - groove_hw * 0.55))
            prof_yz.append((y_top - groove_d, z1))
            prof_yz.append((y_bot, z1))

        # Compute cumulative arc-length V coordinate around the plank cross-section so wood grain wraps seamlessly over bullnose!
        prof_v = [0.0]
        for k_p in range(1, len(prof_yz)):
            dy_p = prof_yz[k_p][0] - prof_yz[k_p - 1][0]
            dz_p = prof_yz[k_p][1] - prof_yz[k_p - 1][1]
            prof_v.append(prof_v[-1] + math.hypot(dy_p, dz_p))

        # Extrude plank along X with subtle hand-worn edge softening on the front bullnose
        rings_p = []
        for ix_b, xb in enumerate(xs_bench):
            # Subtle organic workshop wear dip along the front bullnose lip (heaviest near vise & work mat, +-0.6mm!)
            wear_dip = (
                0.00055 * math.sin(xb * 4.3 + 0.7)
                + 0.00035 * math.cos(xb * 9.7 - 1.2)
                - 0.00070 * math.exp(-((xb + 0.76) / 0.35) ** 2)
            )
            ring_v = []
            for py_loc, pz_loc in prof_yz:
                wy_loc = py_loc
                wz_loc = pz_loc
                if is_front and pz_loc > z1 - 0.015 and py_loc > y_top - 0.018:
                    # Only gently wear the rounded front bullnose edge, keeping main flat top at exact y=0.900!
                    edge_w = max(0.0, min(1.0, (pz_loc - (z1 - 0.015)) / 0.015))
                    wy_loc += wear_dip * edge_w
                    wz_loc += 0.35 * wear_dip * edge_w
                ring_v.append(bm.verts.new(g2b(float(xb), wy_loc, wz_loc)))
            rings_p.append(ring_v)

        u_off = plank_u_offsets[pi]
        v_base = (z0 + 2.975) / 0.85
        n_prof = len(prof_yz)
        for ix_b in range(nx_bench - 1):
            r0 = rings_p[ix_b]
            r1 = rings_p[ix_b + 1]
            u0 = (float(xs_bench[ix_b]) + 1.20) / 0.85 + u_off
            u1 = (float(xs_bench[ix_b + 1]) + 1.20) / 0.85 + u_off
            for k_p in range(n_prof):
                k_n = (k_p + 1) % n_prof
                f = bm.faces.new((r0[k_p], r1[k_p], r1[k_n], r0[k_n]))
                f.material_index = 0
                oak_custom_uv.add(f)
                v0_c = v_base + prof_v[k_p] / 0.85
                v1_c = v_base + (prof_v[k_n] if k_n > k_p else prof_v[-1] + 0.16) / 0.85
                f.loops[0][uv_l].uv = (u0, v0_c)
                f.loops[1][uv_l].uv = (u1, v0_c)
                f.loops[2][uv_l].uv = (u1, v1_c)
                f.loops[3][uv_l].uv = (u0, v1_c)
        # End caps at x=-1.20 and x=+1.20
        for end_ring, flip in ((rings_p[0], True), (rings_p[-1], False)):
            verts_c = list(reversed(end_ring)) if flip else list(end_ring)
            fc = bm.faces.new(verts_c)
            fc.material_index = 0
            oak_custom_uv.add(fc)
            for lp in fc.loops:
                v_co = lp.vert.co
                lp[uv_l].uv = ((v_co.y - 2.125) / 0.85, v_co.z / 0.85)

    # Recessed dark steel apron & structural leg frame cleanly underneath the overhanging solid oak bullnose!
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
    # Recessed carriage bolts along the steel under-apron (cleanly below the solid timber bullnose!)
    for bx in np.linspace(-1.02, 1.02, 8):
        bm_cyl(bm, (float(bx), 0.80, -2.164), 0.0060, 0.0060, 0.006, axis="Z", segs=6, mat_idx=1)
    bm_beveled_box(bm, (0.0, 0.80, -2.91), (2.24, 0.065, 0.045), bevel_w=0.003, segs=1, mat_idx=2)
    bm_beveled_box(bm, (0.0, 0.25, -2.55), (2.20, 0.032, 0.72), bevel_w=0.004, segs=2, mat_idx=3)
    # Under-bench glossy crimson steel toolbox + oak crate
    bm_beveled_box(bm, (-0.55, 0.37, -2.48), (0.48, 0.21, 0.24), bevel_w=0.008, segs=2, mat_idx=4)
    bm_cyl(bm, (-0.55, 0.49, -2.48), 0.008, 0.008, 0.18, axis="X", segs=10, mat_idx=5)
    bm_box(bm, (-0.55, 0.37, -2.356), (0.05, 0.038, 0.012), mat_idx=5)  # chrome clasp
    # Slatted wooden crate on the lower shelf: corner posts, side slats with gaps, a handhold gap at the ends
    # and a slatted bottom, so it reads as a crate (a solid timber block read as nothing in particular)
    cr_x, cr_y0, cr_z, cr_w, cr_h, cr_d = 0.48, 0.266, -2.52, 0.44, 0.25, 0.34
    for sx_c in (-1, 1):
        for sz_c in (-1, 1):
            bm_box(bm, (cr_x + sx_c * (cr_w / 2 - 0.011), cr_y0 + cr_h / 2, cr_z + sz_c * (cr_d / 2 - 0.011)), (0.022, cr_h, 0.022), mat_idx=3)
    for k_s, (y_lo, y_hi) in enumerate(((0.012, 0.072), (0.092, 0.152), (0.176, 0.236))):
        yc, hs = cr_y0 + (y_lo + y_hi) / 2, y_hi - y_lo
        for sz_c in (-1, 1):
            bm_box(bm, (cr_x, yc, cr_z + sz_c * (cr_d / 2 - 0.006)), (cr_w - 0.004, hs, 0.012), mat_idx=3)
        if k_s < 2:  # the ends leave the top gap open as a handhold
            for sx_c in (-1, 1):
                bm_box(bm, (cr_x + sx_c * (cr_w / 2 - 0.006), yc, cr_z), (0.012, hs, cr_d - 0.004), mat_idx=3)
    for sx_c in (-1, 1):  # short top rail over the handhold
        bm_box(bm, (cr_x + sx_c * (cr_w / 2 - 0.006), cr_y0 + cr_h - 0.008, cr_z), (0.012, 0.016, cr_d - 0.004), mat_idx=3)
    for k_b in range(4):
        bm_box(bm, (cr_x, cr_y0 + 0.006, cr_z - cr_d / 2 + 0.045 + k_b * (cr_d - 0.09) / 3), (cr_w - 0.03, 0.010, 0.060), mat_idx=3)
    # Box-project non-oak steel frame faces while preserving continuous wrapped bullnose UVs on the 5 oak planks!
    for f in bm.faces:
        if f not in oak_custom_uv:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                v = lp.vert.co
                if ax >= ay and ax >= az:
                    lp[uv_l].uv = (v.y * 1.18, v.z * 1.18)
                elif ay >= ax and ay >= az:
                    lp[uv_l].uv = (v.x * 1.18, v.z * 1.18)
                else:
                    lp[uv_l].uv = (v.x * 1.18, v.y * 1.18)
    objs.append(finish_obj("workbench", bm, [mats["oak_bench"], mats["galv_steel"], mats["dark_iron"], mats["timber"], mats["tool_red"], mats["brushed_alum"]], smooth_angle=48.0, custom_uv=True, weighted_normals=True))

    # Matte Dark Silicone Magnetic Assembly Mat (center x=0.0, y=0.900..0.904, z=-2.48)
    bm = bmesh.new()
    bm_beveled_box(bm, (0.0, 0.902, -2.48), (0.86, 0.004, 0.50), bevel_w=0.0015, segs=1, mat_idx=0)
    # Perimeter retention lip & molded fastener compartment dividers
    bm_beveled_box(bm, (0.0, 0.905, -2.726), (0.86, 0.004, 0.008), bevel_w=0.0012, segs=1, mat_idx=0)
    bm_beveled_box(bm, (0.0, 0.905, -2.234), (0.86, 0.004, 0.008), bevel_w=0.0012, segs=1, mat_idx=0)
    bm_beveled_box(bm, (-0.426, 0.905, -2.48), (0.008, 0.004, 0.50), bevel_w=0.0012, segs=1, mat_idx=0)
    bm_beveled_box(bm, (+0.426, 0.905, -2.48), (0.008, 0.004, 0.50), bevel_w=0.0012, segs=1, mat_idx=0)
    # Molded fastener compartment dividers kept strictly below y=0.9055 (top=0.9050) and shifted clear of slots 1, 3, and O-ring 15
    bm_box(bm, (-0.352, 0.9045, -2.48), (0.005, 0.0010, 0.48), mat_idx=0)
    bm_box(bm, (+0.305, 0.9045, -2.48), (0.005, 0.0010, 0.48), mat_idx=0)
    for dz in (-2.585, -2.495, -2.405, -2.330):
        bm_box(bm, (-0.387, 0.9045, dz), (0.068, 0.0010, 0.004), mat_idx=0)
        bm_box(bm, (+0.365, 0.9045, dz), (0.115, 0.0010, 0.004), mat_idx=0)
    uv_planar_top(bm, -0.43, 0.43, 2.23, 2.73)
    objs.append(finish_obj("assembly_mat", bm, [mats["assembly_mat"]], smooth_angle=35.0, custom_uv=True))

    # Real CC0 Poly Haven Articulated Swing-Arm Desk Lamp (prop_lamp <- desk_lamp_arm_01 at -0.56, 0.90, -2.68)
    # Mounted cleanly into a weighted dark-iron desk puck flush at y=0.900; shade aims warm light over mat & dyno!
    lamp_base_bm = bmesh.new()
    bm_cyl(lamp_base_bm, (0.0, 0.010, 0.0), 0.082, 0.074, 0.020, axis="Y", segs=28, mat_idx=0)
    bm_cyl(lamp_base_bm, (0.0, 0.025, 0.0), 0.024, 0.018, 0.016, axis="Y", segs=20, mat_idx=0)
    lamp_base_obj = finish_obj("_ph_lamp_base", lamp_base_bm, [mats["dark_iron"]], loc_gltf=(0.0, 0.0, 0.0), uv_scale=4.0, smooth_angle=35.0)
    lamp_arm_obj = import_polyhaven_asset(
        "desk_lamp_arm_01",
        target_parent_or_name="_ph_lamp_arm",
        target_bbox_size_or_scale=0.72,
        location=(0.0, 0.010, 0.0),
        rotation_euler=(0.0, 0.0, 0.0),
        decimate_ratio=0.28,
        max_tex_res=512,
    )
    objs.append(
        _join_objects_into(
            "prop_lamp",
            [lamp_base_obj, lamp_arm_obj],
            loc_gltf=(-0.50, 0.900, -2.72),
            rot_euler=(0.0, 0.0, math.radians(-118.0)),
        )
    )

    # Real CC0 Poly Haven Laser-Scanned Cast-Iron Bench Vise (bench_vise <- bench_vice_01, hero 1024px, full detail!)
    # Pivot Z pinned to frame base z=0.0 so vise seats flush on oak tabletop while T-handle hangs cleanly off front edge!
    obj_vise = import_polyhaven_asset(
        "bench_vice_01",
        target_parent_or_name="bench_vise",
        target_bbox_size_or_scale=1.08,
        location=(-1.05, 0.900, -2.235),
        rotation_euler=(0.0, 0.0, math.radians(-24.0)),
        decimate_ratio=1.0,
        max_tex_res=1024,
        pivot_z_override=0.0,
    )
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

    # 1. Four Rubber Isolator Feet + Welded Bright Brushed 6061 Aluminum Square-Tube Rectangular Base Frame!
    tube_w = 0.018
    for fx_s in (-0.118, +0.118):
        for fz_s in (-0.062, +0.062):
            bm_cyl(bm, (fx_s, 0.005, fz_s), 0.0115, 0.0105, 0.010, axis="Y", segs=16, mat_idx=5)
            # Bright stainless socket-head cap screw + washer on each base corner
            bm_cyl(bm, (fx_s, 0.0285, fz_s), 0.0066, 0.0066, 0.0018, axis="Y", segs=14, mat_idx=0)
            bm_cyl(bm, (fx_s, 0.0320, fz_s), 0.0046, 0.0046, 0.0056, axis="Y", segs=14, mat_idx=0)
            bm_cyl(bm, (fx_s, 0.0346, fz_s), 0.0024, 0.0024, 0.0014, axis="Y", segs=6, mat_idx=8)
    # Base perimeter square tubes in machined 6061 aluminum with physical 1.6mm 3-segment smooth-weighted bevels!
    bm_beveled_box(bm, (0.0, 0.019, +0.062), (0.256, tube_w, tube_w), bevel_w=0.0016, segs=3, mat_idx=1)
    bm_beveled_box(bm, (0.0, 0.019, -0.062), (0.256, tube_w, tube_w), bevel_w=0.0016, segs=3, mat_idx=1)
    bm_beveled_box(bm, (-0.118, 0.019, 0.0), (tube_w, tube_w, 0.142), bevel_w=0.0016, segs=3, mat_idx=1)
    bm_beveled_box(bm, (+0.118, 0.019, 0.0), (tube_w, tube_w, 0.142), bevel_w=0.0016, segs=3, mat_idx=1)
    # Sculpted crescent-rippled aluminum TIG weld bead fillets tucked cleanly into ALL 4 base perimeter corner joints!
    for sx_c in (-1.0, +1.0):
        for sz_c in (-1.0, +1.0):
            cx_j = sx_c * 0.109
            cz_j = sz_c * 0.053
            # Top horizontal corner fillet bead & vertical inner-corner fillet bead
            bm_tig_weld_bead_gltf(bm, (cx_j, 0.0278, cz_j + sz_c * 0.014), (cx_j, 0.0278, cz_j - sz_c * 0.001), radius=0.0028, n_dimes=6, mat_idx=9, fillet_dir_gltf=(0.0, 1.0, 0.0))
            bm_tig_weld_bead_gltf(bm, (cx_j - sx_c * 0.0005, 0.011, cz_j - sz_c * 0.0005), (cx_j - sx_c * 0.0005, 0.026, cz_j - sz_c * 0.0005), radius=0.0028, n_dimes=6, mat_idx=9, fillet_dir_gltf=(-sx_c, 0.0, -sz_c))
            # Subtle flush front miter weld bead along front base bar corner seam
            if sz_c > 0.0:
                bm_tig_weld_bead_gltf(bm, (cx_j, 0.012, +0.0695), (cx_j, 0.026, +0.0695), radius=0.0024, n_dimes=5, mat_idx=9, fillet_dir_gltf=(0.0, 0.0, 1.0))

    # 2. Vertical Machined 6061 Aluminum Square-Tube Uprights + Black Top End-Plugs + Crossbars + Beveled Gussets + Sculpted TIG Weld Beads!
    post_z = -0.022
    for px_s in (-0.118, +0.118):
        inw = -1.0 if px_s > 0 else 1.0
        bm_beveled_box(bm, (px_s, 0.154, post_z), (tube_w, 0.256, tube_w), bevel_w=0.0016, segs=3, mat_idx=1)
        # Black plastic square end-cap plugs on top of uprights
        bm_beveled_box(bm, (px_s, 0.285, post_z), (tube_w + 0.001, 0.006, tube_w + 0.001), bevel_w=0.0016, segs=3, mat_idx=5)
        # Welded base corner gusset plates + crisp overlapped crescent-ripple aluminum TIG weld fillets around upright base & gussets!
        bm_beveled_box(bm, (px_s, 0.038, post_z + 0.014), (0.022, 0.024, 0.010), bevel_w=0.0016, segs=3, mat_idx=1)
        bm_tig_weld_bead_gltf(bm, (px_s - 0.009, 0.0290, post_z + 0.0102), (px_s + 0.009, 0.0290, post_z + 0.0102), radius=0.0030, n_dimes=7, mat_idx=9, fillet_dir_gltf=(0.0, 0.7, 0.7))
        bm_tig_weld_bead_gltf(bm, (px_s - 0.009, 0.0290, post_z - 0.0102), (px_s + 0.009, 0.0290, post_z - 0.0102), radius=0.0028, n_dimes=6, mat_idx=9, fillet_dir_gltf=(0.0, 0.7, -0.7))
        bm_tig_weld_bead_gltf(bm, (px_s + inw * 0.0098, 0.0290, post_z - 0.008), (px_s + inw * 0.0098, 0.0290, post_z + 0.017), radius=0.0029, n_dimes=7, mat_idx=9, fillet_dir_gltf=(inw, 0.7, 0.0))
        # Vertical gusset-to-upright TIG fillet bead facing front
        bm_tig_weld_bead_gltf(bm, (px_s + inw * 0.0096, 0.030, post_z + 0.0098), (px_s + inw * 0.0096, 0.049, post_z + 0.0098), radius=0.0027, n_dimes=6, mat_idx=9, fillet_dir_gltf=(inw, 0.0, 0.7))
        # Corner mounting angle brackets (1.6mm 3-seg bevels!) + bright stainless socket-head cap screws + sculpted crescent TIG weld fillets!
        for bar_y in (0.068, 0.262):
            bm_beveled_box(bm, (px_s, bar_y, post_z + 0.010), (0.022, 0.024, 0.007), bevel_w=0.0016, segs=3, mat_idx=1)
            bm_cyl(bm, (px_s, bar_y, post_z + 0.0142), 0.0060, 0.0060, 0.0016, axis="Z", segs=16, mat_idx=0)
            bm_cyl(bm, (px_s, bar_y, post_z + 0.0172), 0.0042, 0.0042, 0.0052, axis="Z", segs=16, mat_idx=0)
            bm_cyl(bm, (px_s, bar_y, post_z + 0.0196), 0.0021, 0.0021, 0.0014, axis="Z", segs=6, mat_idx=8)
            # Crisp overlapped crescent-ripple TIG fillets along front, top, and bottom of every crossbar-to-upright T-joint!
            jx = px_s + inw * 0.0094
            bm_tig_weld_bead_gltf(bm, (jx, bar_y - 0.009, post_z + 0.0092), (jx, bar_y + 0.009, post_z + 0.0092), radius=0.0029, n_dimes=6, mat_idx=9, fillet_dir_gltf=(inw, 0.0, 1.0))
            bm_tig_weld_bead_gltf(bm, (jx, bar_y + 0.0092, post_z - 0.008), (jx, bar_y + 0.0092, post_z + 0.008), radius=0.0027, n_dimes=5, mat_idx=9, fillet_dir_gltf=(inw, 1.0, 0.0))
            bm_tig_weld_bead_gltf(bm, (jx, bar_y - 0.0092, post_z - 0.008), (jx, bar_y - 0.0092, post_z + 0.008), radius=0.0027, n_dimes=5, mat_idx=9, fillet_dir_gltf=(inw, -1.0, 0.0))
    # Lower & Upper horizontal machined 6061 aluminum cross-bars spanning between uprights (1.6mm 3-seg smooth-weighted bevels!)
    bm_beveled_box(bm, (0.0, 0.068, post_z), (0.218, tube_w, tube_w), bevel_w=0.0016, segs=3, mat_idx=1)
    bm_beveled_box(bm, (0.0, 0.262, post_z), (0.218, tube_w, tube_w), bevel_w=0.0016, segs=3, mat_idx=1)

    # 3. Double-Walled Thick Borosilicate Sight Cylinder + Beveled CNC Aluminum Manifold Caps (1.6mm 3-seg rims!) + 4 Tie-Rods!
    cyl_x = -0.044
    cyl_z = +0.004
    bm_beveled_cyl(bm, (cyl_x, 0.078, cyl_z), 0.0385, 0.0385, 0.056, axis="Y", segs=40, bevel_w=0.0016, bevel_segs=3, mat_idx=1)
    # Beveled CNC brushed-aluminum collar perimeter wall (silver metallic outer rim with smooth 1.6mm chamfer!)
    bm_beveled_cyl(bm, (cyl_x, 0.1065, cyl_z), 0.0415, 0.0402, 0.0085, axis="Y", segs=40, bevel_w=0.0016, bevel_segs=3, mat_idx=1)
    # Dedicated horizontal top face directly beneath borosilicate liquid column receiving transmitted emerald caustic light pool (mat_idx=12)!
    caustic_faces = bm_cyl(bm, (cyl_x, 0.1108, cyl_z), 0.0384, 0.0384, 0.0008, axis="Y", segs=40, mat_idx=12)
    for f in caustic_faces:
        custom_uv_faces.add(f)
        for lp in f.loops:
            v = lp.vert.co  # Blender X=gx, Y=-gz
            u_c = np.clip((v.x - cyl_x) / 0.0768 + 0.5, 0.0, 1.0)
            v_c = np.clip((-v.y - cyl_z) / 0.0768 + 0.5, 0.0, 1.0)
            lp[uv_l].uv = (u_c, v_c)
    bm_beveled_box(bm, (cyl_x, 0.068, -0.008), (0.098, 0.024, 0.022), bevel_w=0.0016, segs=3, mat_idx=1)
    for bx_c in (cyl_x - 0.041, cyl_x + 0.041):
        bm_chamfered_hex_gltf(bm, (bx_c, 0.068, +0.005), 0.0044, 0.006, axis="Z", mat_idx=0, chamfer=0.0007)
    bm_beveled_cyl(bm, (cyl_x, 0.262, cyl_z), 0.0415, 0.0415, 0.020, axis="Y", segs=40, bevel_w=0.0016, bevel_segs=3, mat_idx=1)
    bm_beveled_cyl(bm, (cyl_x, 0.274, cyl_z), 0.022, 0.020, 0.008, axis="Y", segs=28, bevel_w=0.0014, bevel_segs=3, mat_idx=1)
    bm_beveled_box(bm, (cyl_x, 0.262, -0.008), (0.098, 0.020, 0.022), bevel_w=0.0016, segs=3, mat_idx=1)
    for bx_c in (cyl_x - 0.041, cyl_x + 0.041):
        bm_chamfered_hex_gltf(bm, (bx_c, 0.262, +0.005), 0.0044, 0.006, axis="Z", mat_idx=0, chamfer=0.0007)
    # Black EPDM rubber compression O-ring gaskets seating double-walled borosilicate glass against machined aluminum caps
    for or_y in (0.1112, 0.2512):
        or_pts = [(cyl_x + 0.0308 * math.cos(2 * math.pi * k / 48), or_y, cyl_z + 0.0308 * math.sin(2 * math.pi * k / 48)) for k in range(49)]
        bm_tube_gltf(bm, or_pts, 0.0024, segs=10, mat_idx=5)
    # REAL DOUBLE-WALLED BOROSILICATE GLASS SIGHT TUBE (outer r=0.0322m cleanly 4.8mm outside fluid r=0.0274m + inner r=0.0286m!)
    bm_cyl(bm, (cyl_x, 0.181, cyl_z), 0.0322, 0.0322, 0.144, axis="Y", segs=56, mat_idx=2, cap=False)
    bm_cyl(bm, (cyl_x, 0.181, cyl_z), 0.0286, 0.0286, 0.142, axis="Y", segs=56, mat_idx=11, cap=False)
    # Thick chamfered refractive borosilicate glass wall rim rings catching crisp double-edge glass refraction highlights!
    for gr_y in (0.1135, 0.2490):
        gr_pts = [(cyl_x + 0.0304 * math.cos(2 * math.pi * k / 48), gr_y, cyl_z + 0.0304 * math.sin(2 * math.pi * k / 48)) for k in range(49)]
        bm_tube_gltf(bm, gr_pts, 0.0020, segs=12, mat_idx=2)
    # Organic varied-size clustered clear condensation beads + short vertical gravity trickle inside the upper borosilicate headspace
    for cd_ang, cd_y, cd_r, cd_sy in (
        (0.22, 0.236, 0.0012, 1.45), (0.24, 0.241, 0.0007, 1.15), (0.21, 0.245, 0.0005, 1.10),
        (0.74, 0.240, 0.0010, 1.25), (0.86, 0.243, 0.0006, 1.10),
        (-0.46, 0.235, 0.0013, 1.65), (-0.44, 0.240, 0.0007, 1.20), (-0.47, 0.244, 0.0005, 1.10),
        (-0.92, 0.238, 0.0009, 1.20), (1.12, 0.242, 0.0008, 1.15),
    ):
        cd_mat = Matrix.Translation(g2b(cyl_x + 0.0277 * math.sin(cd_ang), cd_y, cyl_z + 0.0277 * math.cos(cd_ang))) @ Matrix.Diagonal((1.0, 1.0, cd_sy, 1.0))
        ret_cd = bmesh.ops.create_uvsphere(
            bm, u_segments=8, v_segments=6, radius=cd_r,
            matrix=cd_mat,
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

    # 4. Top Stainless Chamfered Hex AN-Coupling + 90-deg Elbow + Top Brass Bleed Vent + Bottom Brass Elbow + Side Brass Tee-Fitting!
    # Top chamfered hex AN-coupling & 90-deg elbow pointing RIGHT (+X)
    bm_chamfered_hex_gltf(bm, (cyl_x, 0.289, cyl_z), 0.0118, 0.018, axis="Y", mat_idx=0, chamfer=0.0016)
    bm_cyl(bm, (cyl_x, 0.305, cyl_z), 0.0095, 0.0095, 0.018, axis="Y", segs=18, mat_idx=0)
    bm_cyl(bm, (cyl_x + 0.016, 0.312, cyl_z), 0.0095, 0.0095, 0.026, axis="X", segs=18, mat_idx=0)
    # Compact machined brass steam bleed vent nipple crowning the top elbow
    bm_chamfered_hex_gltf(bm, (cyl_x, 0.318, cyl_z), 0.0052, 0.006, axis="Y", mat_idx=3, chamfer=0.0008)
    bm_cyl(bm, (cyl_x, 0.3235, cyl_z), 0.0032, 0.0026, 0.006, axis="Y", segs=14, mat_idx=3)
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

    # 5. Aged Solid Brass Bourdon Pressure Gauge: Back Housing + Lathe-Turned Bayonet Bezel With Coin-Edge Grip
    #    + Dark Dial Well + Flat 1.2mm Glass Lens Seated Behind the Bezel Lip (dial sits 3.5mm behind the glass).
    gx, gy, gz = +0.062, 0.168, +0.015
    faces_before_gauge = set(bm.faces)
    # Solid brass back housing terminates at gz + 0.0140; the dial face sits at gz + 0.0165.
    bm_cyl(bm, (gx, gy, gz - 0.004), 0.0495, 0.0495, 0.036, axis="Z", segs=72, mat_idx=3)
    bm_cyl(bm, (gx, gy, gz - 0.022), 0.046, 0.0495, 0.006, axis="Z", segs=72, mat_idx=3)
    # Bezel ring cross-section (radius, z): flange step, grip wall, rolled front crown, chamfered inner lip,
    # lens seat and dial well. Closed profile, so every bevel catches its own highlight.
    bezel_profile = [
        (0.0495, 0.0128), (0.0512, 0.0128), (0.0518, 0.0136), (0.0518, 0.0208),
        (0.0514, 0.0222), (0.0504, 0.0233), (0.0490, 0.0240), (0.0474, 0.0242),
        (0.0460, 0.0239), (0.0448, 0.0231), (0.0440, 0.0222), (0.0440, 0.0214),
        (0.0452, 0.0214), (0.0452, 0.0128),
    ]
    bm_lathe_gltf(bm, (gx, gy, gz), bezel_profile, segs=96, mat_idx=3)
    # Dark dial well wall behind the lens
    bm_cyl(bm, (gx, gy, gz + 0.0182), 0.0447, 0.0447, 0.0034, axis="Z", segs=72, mat_idx=8, cap=False)
    # Coin-edge grip: 72 fine ridges around the bezel wall
    for kn in range(72):
        th_k = 2.0 * math.pi * kn / 72.0
        bm_box(bm, (gx + 0.0520 * math.cos(th_k), gy + 0.0520 * math.sin(th_k), gz + 0.0172), (0.0008, 0.0011, 0.0054), rot_euler_gltf=(0, 0, th_k), mat_idx=3)
    # Watertight glass lens (Mat_Gauge_Glass, mat_idx=10) seated under the bezel lip: flat back, front crowned
    # by 1.1mm so it catches one clean lamp reflection instead of mirroring the whole room evenly.
    lens_segs, lens_r, lens_zb, lens_zf, lens_sag = 72, 0.0450, gz + 0.0201, gz + 0.0213, 0.0011
    lens_rings = []
    for r_l in (lens_r, 0.0400, 0.0330, 0.0250, 0.0160, 0.0080):
        z_l = lens_zf + lens_sag * (1.0 - (r_l / lens_r) ** 2)
        lens_rings.append([
            bm.verts.new(g2b(gx + r_l * math.cos(2.0 * math.pi * s / lens_segs), gy + r_l * math.sin(2.0 * math.pi * s / lens_segs), z_l))
            for s in range(lens_segs)
        ])
    lens_back = [
        bm.verts.new(g2b(gx + lens_r * math.cos(2.0 * math.pi * s / lens_segs), gy + lens_r * math.sin(2.0 * math.pi * s / lens_segs), lens_zb))
        for s in range(lens_segs)
    ]
    lens_apex = bm.verts.new(g2b(gx, gy, lens_zf + lens_sag))
    lens_faces = [bm.faces.new(list(reversed(lens_back)))]
    for s in range(lens_segs):
        s2 = (s + 1) % lens_segs
        lens_faces.append(bm.faces.new((lens_back[s], lens_back[s2], lens_rings[0][s2], lens_rings[0][s])))
        for ri in range(len(lens_rings) - 1):
            lens_faces.append(bm.faces.new((lens_rings[ri][s], lens_rings[ri][s2], lens_rings[ri + 1][s2], lens_rings[ri + 1][s])))
        lens_faces.append(bm.faces.new((lens_rings[-1][s], lens_rings[-1][s2], lens_apex)))
    for f_l in lens_faces:
        f_l.material_index = 10
    # Brass zero stop pin just below the 0 mark (scale runs -135 deg to +135 deg from 12 o'clock)
    stop_a = math.radians(-141.5)
    bm_cyl(bm, (gx + math.sin(stop_a) * 0.0352, gy + math.cos(stop_a) * 0.0352, gz + 0.0180), 0.00075, 0.00075, 0.0030, axis="Z", segs=12, mat_idx=3)
    gauge_faces = set(bm.faces) - faces_before_gauge

    # 6. Zero-Segmentation Sweeping Braided Stainless-Steel AN-8 Hoses (120 smooth rings x 28 radial segs!) + Crisp Worm-Gear Clamps!
    # A. Main braided hose: top elbow -> right arc down past the right upright -> the valve under test's far port.
    #    The valve (dynoReplicaHolder in game.html) sits in line with the tee's right port at x 0.135..0.287,
    #    joined to the tee by a short brass nipple, so the hose runs beside the valve, never in front of it.
    valve_x0, valve_x1 = 0.135, 0.287
    hose_main = [
        (cyl_x + 0.026, 0.312, cyl_z),
        (+0.055, 0.316, +0.002),
        (+0.150, 0.294, +0.000),
        (+0.245, 0.242, +0.004),
        (+0.318, 0.160, +0.008),
        (+0.334, 0.098, +0.010),
        (+0.318, 0.072, tee_z),
        (valve_x1 + 0.004, tee_y, tee_z),
    ]
    custom_uv_faces.update(bm_braided_hose_gltf(bm, hose_main, 0.0112, segs=28, mat_idx=4, subdiv=28, u_reps=1.25, v_per_m=15.0, weave_amp=0.0, target_rings=108))
    bm_worm_clamp_gltf(bm, (cyl_x + 0.034, 0.312, cyl_z), 0.0112, axis="X", band_mat_idx=0, screw_mat_idx=1, slot_mat_idx=8, housing_angle_deg=24.0)
    bm_worm_clamp_gltf(bm, (valve_x1 + 0.012, tee_y, tee_z), 0.0112, axis="X", band_mat_idx=0, screw_mat_idx=1, slot_mat_idx=8, housing_angle_deg=36.0)
    # Brass close nipple from the tee's right port to the valve's near port, with a hex union nut at the valve
    nip_x0 = tee_x + 0.024
    bm_cyl(bm, ((nip_x0 + valve_x0) * 0.5, tee_y, tee_z), 0.0085, 0.0085, valve_x0 - nip_x0, axis="X", segs=18, mat_idx=3)
    bm_chamfered_hex_gltf(bm, (valve_x0 - 0.006, tee_y, tee_z), 0.0130, 0.012, axis="X", mat_idx=3, chamfer=0.0015)

    # B. Lower return braided stainless hose (bottom manifold elbow -> under frame -> rear of brass tee)
    hose_bot = [
        (cyl_x + 0.022, 0.030, cyl_z - 0.004),
        (+0.010, 0.032, -0.022),
        (+0.044, 0.042, -0.024),
        (tee_x, tee_y - 0.006, tee_z - 0.014),
    ]
    custom_uv_faces.update(bm_braided_hose_gltf(bm, hose_bot, 0.0098, segs=20, mat_idx=4, subdiv=20, u_reps=1.25, v_per_m=15.0, weave_amp=0.0, target_rings=44))
    bm_worm_clamp_gltf(bm, (cyl_x + 0.025, 0.030, cyl_z - 0.004), 0.0098, axis="X", band_mat_idx=0, screw_mat_idx=1, slot_mat_idx=8, housing_angle_deg=35.0)
    bm_worm_clamp_gltf(bm, (tee_x - 0.004, tee_y - 0.012, tee_z - 0.016), 0.0098, axis="X", band_mat_idx=0, screw_mat_idx=1, slot_mat_idx=8, housing_angle_deg=35.0)

    # C. Left loop braided stainless hose (left manifold port -> outward graceful loop around left upright -> rear manifold barb!)
    hose_left = [
        (cyl_x - 0.050, 0.068, cyl_z),
        (-0.142, 0.074, +0.004),
        (-0.172, 0.100, -0.026),
        (-0.145, 0.122, -0.054),
        (-0.082, 0.118, -0.048),
        (cyl_x, 0.088, -0.028),
    ]
    custom_uv_faces.update(bm_braided_hose_gltf(bm, hose_left, 0.0102, segs=24, mat_idx=4, subdiv=20, u_reps=1.25, v_per_m=15.0, weave_amp=0.0, target_rings=72))
    bm_worm_clamp_gltf(bm, (cyl_x - 0.054, 0.068, cyl_z), 0.0102, axis="X", band_mat_idx=0, screw_mat_idx=1, slot_mat_idx=8, housing_angle_deg=34.0)
    bm_worm_clamp_gltf(bm, (cyl_x - 0.016, 0.096, -0.034), 0.0102, axis="X", band_mat_idx=0, screw_mat_idx=1, slot_mat_idx=8, housing_angle_deg=28.0)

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
    # The pressure gauge (housing, bezel, grip ridges, dial well, lens, stop pin) is its own top-level node,
    # prop_dyno_gauge, so the rig's frame and plumbing can be replaced without it
    bm.faces.index_update()
    gauge_idx = {f.index for f in gauge_faces}
    gauge_bm = bm.copy()
    gauge_bm.faces.index_update()
    bmesh.ops.delete(gauge_bm, geom=[f for f in gauge_bm.faces if f.index not in gauge_idx], context="FACES")
    bmesh.ops.delete(bm, geom=list(gauge_faces), context="FACES")
    obj_dyno = finish_obj("prop_dyno_rig", bm, dyno_mats, loc_gltf=dyno_origin, smooth_angle=52.0, custom_uv=True, weighted_normals=True)
    objs.append(obj_dyno)

    # Softly Rumpled Cream Terry Shop Rag resting on oak bench beside ThermoLock-82's open brass bypass barb
    # Child of prop_dyno_rig (local coords relative to dyno_origin) so it moves automatically with the bench layout shift!
    wt_bm = bmesh.new()
    wt_uv = wt_bm.loops.layers.uv.verify()
    wt_cx, wt_cz = +0.200, +0.026  # world (-0.560, 0.900, -2.334), resting organically beside dyno bypass barb
    wt_rx, wt_rz = 0.058, 0.047
    wt_yaw = math.radians(-11.0)
    wt_cy, wt_sy = math.cos(wt_yaw), math.sin(wt_yaw)
    wt_nx, wt_nz = 18, 16
    wt_thick = 0.0036
    # Asymmetric loosely-folded 2-layer shop rag: bottom layer slightly askew, top layer softly bunched with natural corner lift
    layer_specs = (
        (1.02, 1.00, 0.0, 0.0, math.radians(0.0)),
        (0.92, 0.90, -0.0045, +0.0030, math.radians(9.5)),
    )
    for layer_idx, (lx_sc, lz_sc, ox, oz, l_rot) in enumerate(layer_specs):
        l_cr, l_sr = math.cos(l_rot), math.sin(l_rot)
        top_g, bot_g, uv_g = [], [], []
        for iz in range(wt_nz):
            t_r, b_r, u_r = [], [], []
            uz = iz / float(wt_nz - 1)
            vz = (uz - 0.5) * 2.0
            for ix in range(wt_nx):
                ux = ix / float(wt_nx - 1)
                vx = (ux - 0.5) * 2.0
                r_sq = math.sqrt(vx * vx + vz * vz)
                pull = 1.0 / (0.86 + 0.14 * r_sq) if r_sq > 0.92 else 1.0
                vx_p, vz_p = vx * pull, vz * pull
                # Organic wavy rag perimeter + loose cloth sag (breaks any rigid napkin rectangle!)
                lx0 = vx_p * wt_rx * lx_sc + 0.0045 * math.sin(vz_p * 3.1 + 0.8 + layer_idx) * (0.4 + 0.6 * abs(vx_p))
                lz0 = vz_p * wt_rz * lz_sc + 0.0038 * math.cos(vx_p * 2.9 - 0.5 + layer_idx) * (0.4 + 0.6 * abs(vz_p))
                lx = ox + lx0 * l_cr - lz0 * l_sr
                lz = oz + lx0 * l_sr + lz0 * l_cr
                wx = wt_cx + lx * wt_cy - lz * wt_sy
                wz = wt_cz + lx * wt_sy + lz * wt_cy
                r_edge = max(abs(vx_p), abs(vz_p))
                droop = 0.0022 * max(0.0, 1.0 - (r_edge ** 2.0))
                # Soft organic rumpled cloth folds across the terry fabric
                rumple = (
                    0.0032 * (0.5 + 0.5 * math.sin(vx_p * 3.4 - vz_p * 2.6 + 0.7 + layer_idx * 1.4))
                    + 0.0018 * math.cos(vx_p * 5.8 + vz_p * 4.4 - 0.4)
                    + 0.0011 * math.sin(vx_p * 8.2 - vz_p * 6.5)
                )
                # Subtle curled corner lift on the top layer's front-right corner
                corner_curl = 0.0042 * math.exp(-(((vx_p - 0.82) / 0.34) ** 2 + ((vz_p - 0.76) / 0.34) ** 2)) if layer_idx == 1 else 0.0
                if layer_idx == 1:
                    spine = 0.0034 * math.exp(-(((vx_p + 0.80) / 0.34) ** 2))
                    h_bot = max(wt_thick * 0.98, wt_thick * 1.15 + droop + spine + rumple + corner_curl)
                else:
                    h_bot = max(0.0, droop * 0.55 + rumple * 0.45)
                is_hem = 1.0 if (ix in (0, wt_nx - 1) or iz in (0, wt_nz - 1)) else 0.0
                h_top = h_bot + wt_thick * (1.16 if is_hem else 0.92)
                b_r.append(wt_bm.verts.new(g2b(wx, 0.0004 + h_bot, wz)))
                t_r.append(wt_bm.verts.new(g2b(wx, 0.0004 + h_top, wz)))
                u_r.append((ux, uz))
            top_g.append(t_r)
            bot_g.append(b_r)
            uv_g.append(u_r)
        for iz in range(wt_nz - 1):
            for ix in range(wt_nx - 1):
                f_t = wt_bm.faces.new((top_g[iz][ix], top_g[iz][ix + 1], top_g[iz + 1][ix + 1], top_g[iz + 1][ix]))
                f_t.material_index = 0
                for lp, uvc in zip(f_t.loops, (uv_g[iz][ix], uv_g[iz][ix + 1], uv_g[iz + 1][ix + 1], uv_g[iz + 1][ix])):
                    lp[wt_uv].uv = uvc
                f_b = wt_bm.faces.new((bot_g[iz][ix], bot_g[iz + 1][ix], bot_g[iz + 1][ix + 1], bot_g[iz][ix + 1]))
                f_b.material_index = 0
                for lp, uvc in zip(f_b.loops, (uv_g[iz][ix], uv_g[iz + 1][ix], uv_g[iz + 1][ix + 1], uv_g[iz][ix + 1])):
                    lp[wt_uv].uv = uvc
        for ix in range(wt_nx - 1):
            for z_edge, flip in ((0, False), (wt_nz - 1, True)):
                verts_e = (bot_g[z_edge][ix], bot_g[z_edge][ix + 1], top_g[z_edge][ix + 1], top_g[z_edge][ix])
                if flip:
                    verts_e = tuple(reversed(verts_e))
                fe = wt_bm.faces.new(verts_e)
                fe.material_index = 0
                for lp in fe.loops:
                    lp[wt_uv].uv = (ix / float(wt_nx - 1), 0.02 if not flip else 0.98)
        for iz in range(wt_nz - 1):
            for x_edge, flip in ((0, True), (wt_nx - 1, False)):
                verts_e = (bot_g[iz][x_edge], bot_g[iz + 1][x_edge], top_g[iz + 1][x_edge], top_g[iz][x_edge])
                if flip:
                    verts_e = tuple(reversed(verts_e))
                fe = wt_bm.faces.new(verts_e)
                fe.material_index = 0
                for lp in fe.loops:
                    lp[wt_uv].uv = (0.02 if flip else 0.98, iz / float(wt_nz - 1))
    bmesh.ops.recalc_face_normals(wt_bm, faces=list(wt_bm.faces))
    obj_witness_towel = finish_obj(
        "prop_dyno_witness_towel", wt_bm, [mats["witness_towel"]],
        loc_gltf=dyno_origin, smooth_angle=48.0, custom_uv=True
    )
    obj_witness_towel.parent = obj_dyno
    obj_witness_towel.location = (0.0, 0.0, 0.0)
    objs.append(obj_witness_towel)
    for f in gauge_bm.faces:
        if f.material_index == 3:
            f.material_index = len(dyno_mats)
    obj_gauge = finish_obj("prop_dyno_gauge", gauge_bm, dyno_mats + [mats["gauge_brass"]], loc_gltf=dyno_origin, smooth_angle=52.0, custom_uv=True, weighted_normals=True)
    objs.append(obj_gauge)

    # Recessed Printed Bourdon Gauge Dial Face (3.5mm behind the flat glass lens for true optical parallax!)
    dial_bm = bmesh.new()
    bm_cyl(dial_bm, (gx, gy, gz + 0.0155), 0.0442, 0.0442, 0.0020, axis="Z", segs=72, mat_idx=6)
    uv_d = dial_bm.loops.layers.uv.verify()
    for f in dial_bm.faces:
        for lp in f.loops:
            v = lp.vert.co
            u = (v.x - gx) / 0.0884 + 0.5
            w = (v.z - gy) / 0.0884 + 0.5
            lp[uv_d].uv = (u, w)
    dial_obj = finish_obj("prop_dyno_dial", dial_bm, dyno_mats, loc_gltf=dyno_origin, smooth_angle=None, custom_uv=True)
    dial_obj.parent = obj_gauge
    dial_obj.location = (0, 0, 0)
    objs.append(dial_obj)

    # Separate Animated OPAQUE Beer-Lambert Emerald Glycol Column (r=0.0272m -> cleanly 5.0mm inside 0.0322m outer borosilicate glass + concave meniscus!)
    fluid_origin = (dyno_origin[0] + cyl_x, dyno_origin[1] + 0.108, dyno_origin[2] + cyl_z)
    fl_bm = bmesh.new()
    fl_uv = fl_bm.loops.layers.uv.verify()
    fl_h = 0.1190
    fl_r = 0.0272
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

    # True Physical Curved Concave Capillary Meniscus Bowl clinging +2.5mm up inner borosilicate wall (7 concentric rings x 56 segs!)
    men_profile = [
        (0.02735, fl_h + 0.0000),  # seamless join with outer fluid column cylinder
        (0.02765, fl_h + 0.0025),  # crisp +2.5mm capillary meniscus clinging up inner borosilicate glass wall
        (0.02695, fl_h + 0.0014),
        (0.02460, fl_h + 0.0001),
        (0.02020, fl_h - 0.0009),
        (0.01380, fl_h - 0.0015),
        (0.00660, fl_h - 0.0018),
    ]
    men_rings = []
    for r_m, y_m in men_profile:
        men_rings.append([fl_bm.verts.new(g2b(r_m * math.cos(2.0 * math.pi * s / 56), y_m, r_m * math.sin(2.0 * math.pi * s / 56))) for s in range(56)])
    v_men_center = fl_bm.verts.new(g2b(0.0, fl_h - 0.0019, 0.0))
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

    # Straight Vertical Brushed-316 Stainless Steel Internal Return Dip-Tube with Machined Bottom Inlet Ports (ZERO neon spiral!)
    dip_x, dip_z = -0.006, -0.005
    # Main straight vertical 316 stainless return standpipe rising cleanly from lower manifold to just below meniscus
    bm_cyl(fl_bm, (dip_x, 0.058, dip_z), 0.0036, 0.0036, 0.112, axis="Y", segs=24, mat_idx=2)
    # Chamfered top open-tube collar + dark recessed interior bore
    bm_beveled_cyl(fl_bm, (dip_x, 0.1132, dip_z), 0.0040, 0.0038, 0.0024, axis="Y", segs=24, bevel_w=0.0005, bevel_segs=2, mat_idx=2)
    bm_cyl(fl_bm, (dip_x, 0.1142, dip_z), 0.0025, 0.0025, 0.0010, axis="Y", segs=18, mat_idx=3)
    # Machined lower manifold mounting flange collar + inlet diffuser sleeve
    bm_beveled_cyl(fl_bm, (dip_x, 0.0055, dip_z), 0.0062, 0.0056, 0.0090, axis="Y", segs=24, bevel_w=0.0006, bevel_segs=2, mat_idx=2)
    bm_beveled_cyl(fl_bm, (dip_x, 0.0175, dip_z), 0.0044, 0.0044, 0.0150, axis="Y", segs=24, bevel_w=0.0005, bevel_segs=2, mat_idx=2)
    # 8 staggered machined radial bottom inlet ports around the lower diffuser sleeve (2 tiers x 4 radial orientations)
    for tier_idx, py_port in enumerate((0.0135, 0.0205)):
        ang_off = math.pi * 0.25 if tier_idx == 1 else 0.0
        for p_k in range(4):
            p_ang = ang_off + p_k * (math.pi * 0.5)
            px_p = dip_x + math.cos(p_ang) * 0.0042
            pz_p = dip_z - math.sin(p_ang) * 0.0042
            bm_cyl(fl_bm, (px_p, py_port, pz_p), 0.0013, 0.0013, 0.0014, axis="X", segs=12, rot_euler_gltf=(0.0, p_ang, 0.0), mat_idx=3)

    objs.append(finish_obj(
        "dyno_fluid", fl_bm,
        [mats["dyno_fluid"], mats["dyno_meniscus"], mats["submerged_stainless_316"], mats["dark_iron"]],
        loc_gltf=fluid_origin, smooth_angle=52.0, custom_uv=True
    ))

    # Separate Animated Bourdon Pressure Gauge Needle Pivot (between the dial face and the glass lens)
    needle_origin = (dyno_origin[0] + gx, dyno_origin[1] + gy, dyno_origin[2] + gz + 0.0168)
    nd_bm = bmesh.new()
    # Chamfered black hub cap + brass pivot pin
    bm_beveled_cyl(nd_bm, (0.0, 0.0, 0.0013), 0.0046, 0.0046, 0.0022, axis="Z", segs=32, bevel_w=0.0005, bevel_segs=2, mat_idx=0)
    bm_cyl(nd_bm, (0.0, 0.0, 0.0025), 0.0013, 0.0013, 0.0006, axis="Z", segs=16, mat_idx=2)
    # One-piece stamped pointer (pointing +Y at rotation.z = 0): blade tapering from 2.6mm to a 0.9mm tip
    # that reaches the minor graduations, plus a short flared counterweight tail.
    nd_outline = [
        (-0.0011, -0.0040), (-0.0019, -0.0100), (-0.0016, -0.0122), (-0.0008, -0.0130), (0.0008, -0.0130),
        (0.0016, -0.0122), (0.0019, -0.0100), (0.0011, -0.0040), (0.0013, 0.0040), (0.00045, 0.0366),
        (0.0, 0.0386), (-0.00045, 0.0366), (-0.0013, 0.0040),
    ]
    nd_bot = [nd_bm.verts.new(g2b(px, py, 0.0007)) for px, py in nd_outline]
    nd_top = [nd_bm.verts.new(g2b(px, py, 0.0013)) for px, py in nd_outline]
    nd_faces = [nd_bm.faces.new(nd_top), nd_bm.faces.new(list(reversed(nd_bot)))]
    for k_n in range(len(nd_outline)):
        k_m = (k_n + 1) % len(nd_outline)
        nd_faces.append(nd_bm.faces.new((nd_bot[k_n], nd_bot[k_m], nd_top[k_m], nd_top[k_n])))
    for f_n in nd_faces:
        f_n.material_index = 1
    objs.append(finish_obj(
        "dyno_gauge_needle", nd_bm,
        [mats["dark_iron"], mats["needle_red"], mats["aged_brass"]],
        loc_gltf=needle_origin, uv_scale=12.0, smooth_angle=35.0
    ))

    # The sample's shipping box, open, with its foam, card, label and tape gun beside it (build_ship_box)
    objs.extend(build_ship_box(mats))

    # Precision Satin Machined Stainless Digital Vernier Calipers (#8e969e, metalness 0.90, roughness 0.28!)
    # Beveled tapered stainless jaws, crisp dark millimeter beam ticks, deep matte LCD bezel ("82.00 MM"), knurled thumb roller!
    # Mat indices: 0=caliper_stainless, 1=caliper_lcd, 2=caliper_bezel, 3=rubber_black, 4=aged_brass, 5=dark_iron
    cal_bm = bmesh.new()
    cal_uv = cal_bm.loops.layers.uv.verify()
    cal_custom = set()
    # Main flat graduated satin-stainless ruler beam with crisp 3-segment beveled edges!
    beam_faces = bm_beveled_box(cal_bm, (0.002, 0.0022, 0.0), (0.236, 0.0040, 0.0168), bevel_w=0.0010, segs=3, mat_idx=1)
    for f in beam_faces:
        cal_custom.add(f)
        for lp in f.loops:
            v = lp.vert.co  # Blender X=gx, Y=-gz
            u = np.clip((v.x + 0.116) / 0.236, 0.0, 1.0)
            # Bottom half of Mat_Caliper_LCD texture (v: 0.0..0.48) is the high-contrast etched millimeter scale!
            v_tex = np.clip(((-v.y) + 0.0084) / 0.0168, 0.0, 1.0) * 0.48
            lp[cal_uv].uv = (u, v_tex)

    # Helper for authentic tapered beveled caliper jaw prisms (clean milled stainless profile, ZERO blocky boxes!)
    def _add_beveled_jaw_prism(poly_xz, y_bot_j=0.0002, y_top_j=0.0042, bevel_j=0.0009, midx_j=0):
        prev_f = set(cal_bm.faces)
        bot_v = [cal_bm.verts.new(g2b(px, y_bot_j, pz)) for px, pz in poly_xz]
        top_v = [cal_bm.verts.new(g2b(px, y_top_j, pz)) for px, pz in poly_xz]
        n_p = len(poly_xz)
        cal_bm.faces.new(list(reversed(bot_v)))
        cal_bm.faces.new(top_v)
        for k_j in range(n_p):
            k_n = (k_j + 1) % n_p
            cal_bm.faces.new((bot_v[k_j], bot_v[k_n], top_v[k_n], top_v[k_j]))
        new_f = [f for f in cal_bm.faces if f not in prev_f]
        bmesh.ops.recalc_face_normals(cal_bm, faces=new_f)
        j_edges = list({e for f in new_f for e in f.edges})
        bmesh.ops.bevel(cal_bm, geom=j_edges, offset=bevel_j, segments=3, affect="EDGES", clamp_overlap=True)
        for f in cal_bm.faces:
            if f not in prev_f:
                f.material_index = midx_j

    # Fixed outside measuring jaw (left end, tapered caliper profile) + fixed inside knife jaw
    _add_beveled_jaw_prism([
        (-0.116, +0.008), (-0.098, +0.008), (-0.098, +0.030),
        (-0.105, +0.044), (-0.112, +0.050), (-0.116, +0.050),
    ], y_bot_j=0.0002, y_top_j=0.0042, bevel_j=0.0009, midx_j=0)
    _add_beveled_jaw_prism([
        (-0.116, -0.008), (-0.114, -0.025), (-0.107, -0.022), (-0.100, -0.008),
    ], y_bot_j=0.0002, y_top_j=0.0040, bevel_j=0.0008, midx_j=0)

    # Movable outside & inside measuring jaws slid open ~22mm (x = -0.078)
    _add_beveled_jaw_prism([
        (-0.084, +0.008), (-0.066, +0.008), (-0.066, +0.050),
        (-0.070, +0.050), (-0.077, +0.044), (-0.084, +0.030),
    ], y_bot_j=0.0003, y_top_j=0.0043, bevel_j=0.0009, midx_j=0)
    _add_beveled_jaw_prism([
        (-0.082, -0.008), (-0.075, -0.022), (-0.068, -0.025), (-0.066, -0.008),
    ], y_bot_j=0.0003, y_top_j=0.0041, bevel_j=0.0008, midx_j=0)

    # Machined stainless carriage base + deep dark matte charcoal LCD slider housing shell
    bm_beveled_box(cal_bm, (-0.044, 0.0044, +0.002), (0.076, 0.0064, 0.036), bevel_w=0.0014, segs=3, mat_idx=0)
    bm_beveled_box(cal_bm, (-0.044, 0.0084, +0.002), (0.073, 0.0068, 0.034), bevel_w=0.0018, segs=3, mat_idx=2)
    # Raised dark matte perimeter LCD bezel wall rails creating a crisp 1.8mm recessed shadow pocket around "82.00 MM"!
    bm_beveled_box(cal_bm, (-0.044, 0.0124, -0.0126), (0.066, 0.0024, 0.0038), bevel_w=0.0007, segs=2, mat_idx=2)
    bm_beveled_box(cal_bm, (-0.044, 0.0124, +0.0166), (0.066, 0.0024, 0.0038), bevel_w=0.0007, segs=2, mat_idx=2)
    bm_beveled_box(cal_bm, (-0.0755, 0.0124, +0.002), (0.0038, 0.0024, 0.031), bevel_w=0.0007, segs=2, mat_idx=2)
    bm_beveled_box(cal_bm, (-0.0125, 0.0124, +0.002), (0.0038, 0.0024, 0.031), bevel_w=0.0007, segs=2, mat_idx=2)
    # Recessed LCD readout faceplate ("82.00 MM") seated 1.6mm inside dark matte charcoal bezel frame
    lcd_faces = bm_box(cal_bm, (-0.044, 0.0116, +0.002), (0.061, 0.0008, 0.026), mat_idx=1)
    for f in lcd_faces:
        cal_custom.add(f)
        for lp in f.loops:
            v = lp.vert.co
            u = np.clip((v.x - (-0.0745)) / 0.061, 0.0, 1.0)
            v_tex = 0.51 + np.clip((v.y - (-0.015)) / 0.026, 0.0, 1.0) * 0.48
            lp[cal_uv].uv = (u, v_tex)
    # 3 crisp tactile buttons (dark IN/MM & OFF/ON + amber/brass ZERO) + 24-flute knurled stainless thumb-roller wheel!
    for bx_btn, btn_m in ((-0.062, 3), (-0.044, 3), (-0.026, 4)):
        bm_cyl(cal_bm, (bx_btn, 0.0136, +0.0132), 0.0028, 0.0025, 0.0022, axis="Y", segs=14, mat_idx=btn_m)
    # Knurled stainless thumb-roller wheel + bracket cheek + central axle pin
    bm_beveled_box(cal_bm, (-0.012, 0.0056, +0.0170), (0.014, 0.0036, 0.008), bevel_w=0.0008, segs=2, mat_idx=0)
    bm_beveled_cyl(cal_bm, (-0.009, 0.0056, +0.0204), 0.0072, 0.0072, 0.0064, axis="Y", segs=24, bevel_w=0.0008, bevel_segs=2, mat_idx=0)
    for kf in range(24):
        th_kf = 2.0 * math.pi * kf / 24.0
        bm_box(cal_bm, (-0.009 + 0.0073 * math.cos(th_kf), 0.0056, +0.0204 + 0.0073 * math.sin(th_kf)), (0.0008, 0.0054, 0.0008), rot_euler_gltf=(0, -th_kf, 0), mat_idx=5)
    bm_cyl(cal_bm, (-0.009, 0.0056, +0.0204), 0.0030, 0.0030, 0.0072, axis="Y", segs=14, mat_idx=5)
    # Knurled upper locking thumbscrew
    bm_beveled_cyl(cal_bm, (-0.042, 0.0064, -0.0205), 0.0038, 0.0038, 0.010, axis="Z", segs=18, bevel_w=0.0006, bevel_segs=2, mat_idx=0)
    # Slim beveled depth gauge rod extending slightly from right tail
    bm_beveled_box(cal_bm, (+0.128, 0.0020, 0.0), (0.022, 0.0018, 0.0026), bevel_w=0.0004, segs=2, mat_idx=0)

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
        [mats["caliper_stainless"], mats["caliper_lcd"], mats["caliper_bezel"], mats["rubber_black"], mats["aged_brass"], mats["dark_iron"]],
        loc_gltf=(-0.72, 0.8998, -2.175), smooth_angle=52.0, custom_uv=True, weighted_normals=True
    )
    obj_cal.rotation_euler = (0.0, 0.0, math.radians(-11.0))
    objs.append(obj_cal)

    # Benchtop Precision Tools: Laser-Scanned Forged Wrenches, Scattered M6 Hardware, Socket Rail, Coffee Mug & Akro Bins!
    # Mat indices: 0=brushed_stainless, 1=rubber_black, 2=dark_iron, 3=rag_cloth, 4=tool_red, 5=akro_blue, 6=aged_brass, 7=coffee_mug, 8=used_oil
    bm = bmesh.new()
    # Precision C-Frame Vernier Micrometer parked neatly on the right bench side (+0.66, 0.909, -2.42)
    mic_pts = [(+0.63, 0.909, -2.40), (+0.61, 0.909, -2.44), (+0.63, 0.909, -2.48), (+0.67, 0.909, -2.47)]
    bm_tube_gltf(bm, mic_pts, 0.007, segs=10, mat_idx=2)
    bm_cyl(bm, (+0.70, 0.909, -2.44), 0.009, 0.008, 0.085, axis="X", segs=18, rot_euler_gltf=(0, 0.25, 0), mat_idx=0)
    bm_cyl(bm, (+0.66, 0.909, -2.45), 0.004, 0.004, 0.025, axis="X", segs=12, rot_euler_gltf=(0, 0.25, 0), mat_idx=6)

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

    # Crisp Chamfered Brushed-Stainless M6 Hex Bolts with Threaded Stainless Washers directly under each hex head!
    # Every bolt assembly is tilted naturally onto its washer rim & threaded tip and grounded at exact min_y = 0.9000 (ZERO loose dark flat discs!).
    # Placed in clean open oak bench pockets clear of the Poly Haven combination wrench, ratchet, calipers, witness towel, and silicone work mat.
    spilled = [
        (-0.57, -2.15, 0.52), (-0.43, -2.25, -0.74), (-0.41, -2.32, 0.18),
        (-0.63, -2.19, 1.38),
        (0.45, -2.38, 0.90), (0.48, -2.41, 2.10), (0.43, -2.55, -0.40),
    ]
    for bx, bz, yaw in spilled:
        bolt_prev_verts = set(bm.verts)
        # Build coaxial M6 shank + threaded brushed-stainless washer right under chamfered hex head along local +X
        bm_cyl(bm, (-0.0010, 0.0, 0.0), 0.0030, 0.0030, 0.0210, axis="X", segs=12, mat_idx=0)
        bm_beveled_cyl(bm, (+0.0086, 0.0, 0.0), 0.0058, 0.0058, 0.0018, axis="X", segs=18, bevel_w=0.00035, bevel_segs=2, mat_idx=0)
        bm_chamfered_hex_gltf(bm, (+0.0122, 0.0, 0.0), 0.0054, 0.0054, axis="X", mat_idx=0, chamfer=0.0008)
        bolt_verts = [v for v in bm.verts if v not in bolt_prev_verts]
        # Slight natural gravity pitch (~7.5 deg) so both the threaded tip and stainless washer rim sit flush on oak plank (y = 0.9000)
        m_bolt = Matrix.Translation(g2b(bx, 0.9058, bz)) @ Euler((0.0, -0.130, yaw), "XYZ").to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=m_bolt, verts=bolt_verts)
        min_z_b = min(v.co.z for v in bolt_verts)
        bmesh.ops.translate(bm, vec=Vector((0.0, 0.0, 0.9000 - min_z_b)), verts=bolt_verts)

    # Photoreal Diner-Stoneware Shop Coffee Mug (0.32, 0.900, -2.845), clear of shipping box & foam insert:
    # Hollow revolved stoneware wall with unglazed clay foot, beveled ceramic drinking lip, recessed coffee-stained
    # interior, concave glossy espresso meniscus 19mm below rim, faded "HALVORSEN / 10 YRS" print & tapered D-handle!
    # Extended bench_tools_base mat indices:
    # 7=coffee_mug, 8=used_oil, 9=coffee_mug_inside, 10=coffee_liquid, 11=cardboard,
    # 12=parts_box_labels, 13=oil_yellow, 14=oil_blue, 15=label_pennzoil, 16=label_valvoline
    bt_uv = bm.loops.layers.uv.verify()
    bt_custom_uv = set()
    mug_x, mug_z = 0.32, -2.845
    mug_outer_profile = [
        (0.001, 0.0012, 0.00),
        (0.032, 0.0012, 0.01),
        (0.0365, 0.0000, 0.02),
        (0.0385, 0.0000, 0.04),
        (0.0398, 0.0045, 0.07),
        (0.0414, 0.0140, 0.14),
        (0.0422, 0.0480, 0.48),
        (0.0428, 0.0885, 0.88),
        (0.0432, 0.0942, 0.94),
        (0.0418, 0.0972, 0.97),
        (0.0392, 0.0980, 0.99),
        (0.0368, 0.0964, 1.00),
    ]
    bt_custom_uv.update(bm_lathe_y_uv(bm, bt_uv, (mug_x, 0.900, mug_z), mug_outer_profile, segs=36, mat_idx=7, yaw_offset=math.radians(-1.5)))
    mug_inner_profile = [
        (0.0368, 0.0964, 1.00),
        (0.0360, 0.0920, 0.86),
        (0.0354, 0.0820, 0.52),
        (0.0348, 0.0750, 0.30),
        (0.0340, 0.0680, 0.08),
    ]
    bt_custom_uv.update(bm_lathe_y_uv(bm, bt_uv, (mug_x, 0.900, mug_z), mug_inner_profile, segs=36, mat_idx=9, yaw_offset=math.radians(-1.5)))
    # Recessed dark glossy coffee surface with gentle concave capillary meniscus meeting the stained stoneware wall
    coffee_profile = [
        (0.001, 0.0772, 0.00),
        (0.016, 0.0773, 0.45),
        (0.029, 0.0776, 0.82),
        (0.0338, 0.0785, 0.94),
        (0.0354, 0.0802, 1.00),
    ]
    bt_custom_uv.update(bm_lathe_y_uv(bm, bt_uv, (mug_x, 0.900, mug_z), coffee_profile, segs=36, mat_idx=10, yaw_offset=0.0))
    # Tapered ergonomic ceramic D-handle angled at +38 deg (clearly visible in close-up workbench hero shot!)
    ha_ang = math.radians(38.0)
    ha_c, ha_s = math.cos(ha_ang), math.sin(ha_ang)
    mug_handle_taper = [
        (mug_x + r_h * ha_c, 0.900 + y_h, mug_z + r_h * ha_s, rx_h, ry_h)
        for r_h, y_h, rx_h, ry_h in (
            (0.039, 0.079, 0.0072, 0.0092),
            (0.052, 0.078, 0.0056, 0.0076),
            (0.064, 0.068, 0.0048, 0.0068),
            (0.068, 0.052, 0.0046, 0.0066),
            (0.064, 0.034, 0.0048, 0.0068),
            (0.052, 0.022, 0.0056, 0.0078),
            (0.039, 0.020, 0.0072, 0.0090),
        )
    ]
    handle_faces = bm_tapered_tube_gltf(bm, mug_handle_taper, segs=12, mat_idx=7)
    for f in handle_faces:
        for lp in f.loops:
            # Map handle to clean speckled ceramic strip away from front print (u near 0.06)
            lp[bt_uv].uv = (0.06, 0.45)
    bt_custom_uv.update(handle_faces)

    # Under-bench lower shelf (y=0.266): Sharpie-labeled "GASKETS" parts box + steel oil-drain funnel on open right pocket
    # + Pennzoil-yellow & Valvoline-blue 1-quart motor oil jugs on open left pocket beside the red toolbox!
    bt_custom_uv.update(
        bm_sharpie_parts_box(bm, bt_uv, (+0.89, 0.266, -2.56), (0.25, 0.165, 0.21), band_idx=1, yaw_deg=-11.0, box_mat=11, label_mat=12)
    )
    bt_custom_uv.update(
        bm_steel_oil_funnel(bm, bt_uv, (+0.82, 0.266, -2.32), body_mat=0, inside_mat=8, yaw_deg=24.0)
    )
    bt_custom_uv.update(
        bm_oil_quart_bottle(bm, bt_uv, (-0.93, 0.266, -2.42), body_mat=13, cap_mat=2, label_mat=15, yaw_deg=16.0)
    )
    bt_custom_uv.update(
        bm_oil_quart_bottle(bm, bt_uv, (-0.84, 0.266, -2.58), body_mat=14, cap_mat=13, label_mat=16, yaw_deg=-12.0)
    )

    # Keep only the subtle dark oil-stained canvas rag on the right rear bench (+0.53, -2.63), cleanly clear of shipping box flaps
    rag_pre_faces = set(bm.faces)
    _add_sculpted_folded_rag(bm, +0.53, 0.900, -2.63, 0.088, 0.070, 4.2, midx=3, yaw_deg=-24.0, thickness=0.0042, nx=12, nz=10)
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
        if f not in rag_faces and f not in bt_custom_uv:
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
    bench_tools_base = finish_obj(
        "bench_tools_base", bm,
        [mats["brushed_stainless"], mats["rubber_black"], mats["dark_iron"], mats["rag_cloth"],
         mats["tool_red"], mats["akro_blue"], mats["aged_brass"], mats["coffee_mug"], mats["used_oil"],
         mats["coffee_mug_inside"], mats["coffee_liquid"], mats["cardboard"], mats["parts_box_labels"],
         mats["oil_yellow"], mats["oil_blue"], mats["label_pennzoil"], mats["label_valvoline"]],
        uv_scale=4.0, smooth_angle=44.0, custom_uv=True
    )
    # Real CC0 Poly Haven laser-scanned forged steel wrenches resting cleanly on the oak workbench beside the black silicone mat!
    wb_combo_wrench = _ground_obj_to_y(
        import_polyhaven_asset(
            "combination_wrench",
            target_parent_or_name="_ph_wb_combo_wrench",
            target_bbox_size_or_scale=0.50,
            location=(-0.505, 0.900, -2.180),
            rotation_euler=(0.0, 0.0, math.radians(14.0)),
            decimate_ratio=0.30,
            max_tex_res=384,
        ),
        0.900,
    )
    wb_ratchet_wrench = _ground_obj_to_y(
        import_polyhaven_asset(
            "ratchet_wrench",
            target_parent_or_name="_ph_wb_ratchet_wrench",
            target_bbox_size_or_scale=0.66,
            location=(-0.05, 0.900, -2.845),  # cleanly behind the assembly mat, clear of Part 2 and the dyno hose loop
            rotation_euler=(math.radians(90.0), 0.0, math.radians(84.0)),
            decimate_ratio=0.18,
            max_tex_res=384,
        ),
        0.900,
    )
    wb_wrench = _ground_obj_to_y(
        import_polyhaven_asset(
            "adjustable_wrench",
            target_parent_or_name="_ph_wb_adj_wrench",
            target_bbox_size_or_scale=0.88,
            location=(0.54, 0.900, -2.18),
            rotation_euler=(math.radians(90.0), 0.0, math.radians(-38.0)),
            decimate_ratio=0.35,
            max_tex_res=256,
        ),
        0.900,
    )
    wb_drill = import_polyhaven_asset(
        "Drill_01",
        target_parent_or_name="_ph_wb_drill",
        target_bbox_size_or_scale=0.98,
        location=(-0.06, 0.266, -2.40),
        rotation_euler=(0.0, 0.0, math.radians(32.0)),
        decimate_ratio=0.55,
        max_tex_res=256,
    )
    wb_hammer = import_polyhaven_asset(
        "cross_pein_hammer",
        target_parent_or_name="_ph_wb_hammer",
        target_bbox_size_or_scale=0.92,
        location=(0.14, 0.266 + 0.0112, -2.38),
        rotation_euler=(math.radians(90.0), 0.0, math.radians(52.0)),
        decimate_ratio=0.45,
        max_tex_res=256,
    )
    objs.append(_join_objects_into(
        "bench_tools",
        [bench_tools_base, wb_combo_wrench, wb_ratchet_wrench, wb_wrench, wb_drill, wb_hammer],
        loc_gltf=(0.0, 0.0, 0.0),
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

    # Pegboard Frame, Bright Galvanized Steel 3D J-Hooks, Framing Square, Screwdriver Rack Bar + Real CC0 Poly Haven Scanned Tools!
    # Mat indices: 0=dark_iron (outer trim frame), 1=galv_steel (bright steel pegboard hooks & rack bar), 2=framing_square
    bm = bmesh.new()
    bm_beveled_box(bm, (0.0, 2.045, -3.10), (1.67, 0.024, 0.032), bevel_w=0.003, segs=1, mat_idx=0)
    bm_beveled_box(bm, (0.0, 1.195, -3.10), (1.67, 0.024, 0.032), bevel_w=0.003, segs=1, mat_idx=0)
    bm_beveled_box(bm, (-0.825, 1.62, -3.10), (0.024, 0.87, 0.032), bevel_w=0.003, segs=1, mat_idx=0)
    bm_beveled_box(bm, (+0.825, 1.62, -3.10), (0.024, 0.87, 0.032), bevel_w=0.003, segs=1, mat_idx=0)

    peg_front_z = -3.101
    peg_parts = []

    # Dedicated pair of bright galvanized steel J-hooks on upper-left pegboard cradling the interactive hacksaw from act1_stage2.js
    # (saw rests at local x=-0.62, y=1.82, z=-3.085; top spine runs x=-0.766..-0.474 at y=1.906, clear of wrenches).
    for hx_saw in (-0.71, -0.52):
        hy_saw = 1.900
        bm_beveled_box(bm, (hx_saw, hy_saw + 0.008, peg_front_z + 0.003), (0.012, 0.024, 0.005), bevel_w=0.001, segs=1, mat_idx=1)
        bm_tube_gltf(bm, [
            (hx_saw, hy_saw, peg_front_z + 0.001),
            (hx_saw, hy_saw, peg_front_z + 0.020),
            (hx_saw, hy_saw + 0.009, peg_front_z + 0.027),
        ], 0.0028, segs=8, mat_idx=1)

    # Top Row Mid-to-Right: 7 Graduated Real Scanned Combination Wrenches seated tightly on bright steel J-hooks!
    wrench_scales = [0.92, 0.85, 0.78, 0.72, 0.66, 0.60, 0.54]
    for i, sc_w in enumerate(wrench_scales):
        wx = -0.32 + i * 0.108
        wy_top = 1.94
        bm_beveled_box(bm, (wx, wy_top + 0.010, peg_front_z + 0.003), (0.014, 0.028, 0.005), bevel_w=0.001, segs=1, mat_idx=1)
        bm_tube_gltf(bm, [
            (wx, wy_top + 0.002, peg_front_z + 0.001),
            (wx, wy_top + 0.002, peg_front_z + 0.024),
            (wx, wy_top + 0.006, peg_front_z + 0.032),
            (wx, wy_top + 0.017, peg_front_z + 0.035),
        ], 0.0030, segs=8, mat_idx=1)
        wlen_sc = 0.337 * sc_w
        # combination_wrench lies along Y with box-end at -Y; Rx=-90 stands it vertically with box-end cradled on hook!
        peg_parts.append(
            import_polyhaven_asset(
                "combination_wrench",
                target_parent_or_name=f"_ph_peg_wrench_{i}",
                target_bbox_size_or_scale=sc_w,
                location=(wx, wy_top - wlen_sc * 0.50 + 0.014, peg_front_z + 0.024),
                rotation_euler=(math.radians(-90.0), 0.0, 0.0),
                decimate_ratio=0.24,
                max_tex_res=384,
                pivot_z_override=0.0,
            )
        )

    # Top Row Right: 2 Real Scanned Forged Ratchet Wrenches (ratchet_wrench, 1/2" & 3/8" drives) on bright twin J-hooks!
    for idx_r, (rx_p, sc_r) in enumerate(((+0.50, 1.06), (+0.68, 0.86))):
        wy_top = 1.93
        for hx_off in (-0.018, +0.018):
            bm_beveled_box(bm, (rx_p + hx_off, wy_top + 0.008, peg_front_z + 0.003), (0.010, 0.022, 0.005), bevel_w=0.001, segs=1, mat_idx=1)
            bm_tube_gltf(bm, [
                (rx_p + hx_off, wy_top, peg_front_z + 0.001),
                (rx_p + hx_off, wy_top, peg_front_z + 0.026),
                (rx_p + hx_off, wy_top + 0.010, peg_front_z + 0.035),
            ], 0.0028, segs=8, mat_idx=1)
        r_h = 0.246 * sc_r
        peg_parts.append(
            import_polyhaven_asset(
                "ratchet_wrench",
                target_parent_or_name=f"_ph_peg_ratchet_{idx_r}",
                target_bbox_size_or_scale=sc_r,
                location=(rx_p, wy_top - r_h + 0.022, peg_front_z + 0.026),
                rotation_euler=(0.0, 0.0, math.radians(-90.0)),
                decimate_ratio=0.15,
                max_tex_res=384,
            )
        )

    # Lower Row Left: Left = Real Scanned Insulated-Grip Combination Pliers (Mat_PH_pliers),
    # Right = Distinct Long Needle-Nose Pliers / Cobalt-Blue-Handled Wire Strippers on Twin 3D Steel J-Hooks!
    for px_p in (-0.56, -0.36):
        for hx_off in (-0.018, +0.018):
            bm_beveled_box(bm, (px_p + hx_off, 1.495, peg_front_z + 0.003), (0.010, 0.022, 0.005), bevel_w=0.001, segs=1, mat_idx=1)
            bm_tube_gltf(bm, [
                (px_p + hx_off, 1.490, peg_front_z + 0.001),
                (px_p + hx_off, 1.490, peg_front_z + 0.027),
                (px_p + hx_off, 1.496, peg_front_z + 0.036),
                (px_p + hx_off, 1.508, peg_front_z + 0.039),
            ], 0.0028, segs=8, mat_idx=1)
    p_h = 0.180 * 1.08
    peg_parts.append(
        import_polyhaven_asset(
            "pliers",
            target_parent_or_name="_ph_peg_pliers_0",
            target_bbox_size_or_scale=1.08,
            location=(-0.56, 1.515 - p_h * 0.72, peg_front_z + 0.025),
            rotation_euler=(0.0, math.radians(-2.5), 0.0),
            decimate_ratio=0.22,
            max_tex_res=384,
        )
    )
    # Sculpted Long Needle-Nose Pliers / Blue-Handled Wire Strippers hanging at x=-0.36 (clear silhouette contrast!)
    nn_x, nn_y, nn_z = -0.36, 1.505, peg_front_z + 0.028
    # Forged circular box-joint pivot boss + raised brass/steel pivot rivet pin
    bm_cyl(bm, (nn_x, nn_y, nn_z), 0.0115, 0.0115, 0.0105, axis="Z", segs=16, mat_idx=0)
    bm_cyl(bm, (nn_x, nn_y, nn_z + 0.0012), 0.0046, 0.0046, 0.0125, axis="Z", segs=12, mat_idx=1)
    # Twin long slender tapered needle-nose jaws (extending ~8.5 cm above pivot) with wire-stripper cutouts & crimp jaws
    for sgn in (-1.0, +1.0):
        jaw_segs = [
            (0.000, 0.0075, 0.0052, 0.0095),
            (0.018, 0.0062, 0.0046, 0.0085),
            (0.036, 0.0048, 0.0038, 0.0074),
            (0.056, 0.0034, 0.0030, 0.0060),
            (0.074, 0.0022, 0.0022, 0.0046),
            (0.088, 0.0014, 0.0015, 0.0034),
        ]
        for (dy0, ox0, w0, d0), (dy1, ox1, w1, d1) in zip(jaw_segs[:-1], jaw_segs[1:]):
            ym = nn_y + 0.008 + 0.5 * (dy0 + dy1)
            xm = nn_x + sgn * 0.5 * (ox0 + ox1)
            bm_beveled_box(bm, (xm, ym, nn_z), (0.5 * (w0 + w1), (dy1 - dy0) + 0.0015, 0.5 * (d0 + d1)),
                           bevel_w=0.0006, segs=1, mat_idx=1)
        # Wire-stripper gauge notch ridges along the lower-mid jaw inner throat
        for ny_off in (0.016, 0.025, 0.034):
            bm_beveled_box(bm, (nn_x + sgn * 0.0024, nn_y + 0.008 + ny_off, nn_z), (0.0020, 0.0026, 0.0072),
                           bevel_w=0.0004, segs=1, mat_idx=0)
        # Forged steel handle shank + molded cobalt-blue plastisol cushion grip sweeping smoothly downward (~13 cm)
        bm_tube_gltf(bm, [
            (nn_x + sgn * 0.0055, nn_y - 0.006, nn_z),
            (nn_x + sgn * 0.0135, nn_y - 0.026, nn_z),
        ], 0.0042, segs=10, mat_idx=1)
        # Molded blue thumb-stop flange collar at top of cushion grip
        bm_beveled_box(bm, (nn_x + sgn * 0.0155, nn_y - 0.025, nn_z), (0.014, 0.008, 0.0125),
                       bevel_w=0.0018, segs=1, mat_idx=3)
        # Curved ergonomic cobalt-blue plastisol-dipped handle grip
        bm_tube_gltf(bm, [
            (nn_x + sgn * 0.0145, nn_y - 0.026, nn_z),
            (nn_x + sgn * 0.0235, nn_y - 0.056, nn_z + 0.001),
            (nn_x + sgn * 0.0265, nn_y - 0.092, nn_z + 0.002),
            (nn_x + sgn * 0.0235, nn_y - 0.126, nn_z + 0.002),
            (nn_x + sgn * 0.0175, nn_y - 0.148, nn_z + 0.001),
        ], 0.0068, segs=12, mat_idx=3)
        # Internal flat leaf return spring curving neatly between the handle shanks
        bm_tube_gltf(bm, [
            (nn_x + sgn * 0.016, nn_y - 0.048, nn_z),
            (nn_x + sgn * 0.007, nn_y - 0.032, nn_z),
            (nn_x + sgn * 0.001, nn_y - 0.024, nn_z),
        ], 0.0014, segs=6, mat_idx=1)

    # Lower Row Center-Left: 12" x 8" Brushed/Blued Steel Framing Square hanging cleanly on a galvanized pegboard hook!
    # Placed in the clean open pegboard pocket x=-0.22..-0.02, y=1.25..1.57 (clear of wrenches above, pliers left, rack right!)
    fs_x0, fs_y0, fs_z = -0.22, 1.56, peg_front_z + 0.014
    bm_beveled_box(bm, (fs_x0 + 0.016, fs_y0 + 0.006, peg_front_z + 0.003), (0.012, 0.024, 0.005), bevel_w=0.001, segs=1, mat_idx=1)
    bm_tube_gltf(bm, [
        (fs_x0 + 0.016, fs_y0 - 0.002, peg_front_z + 0.001),
        (fs_x0 + 0.016, fs_y0 - 0.002, peg_front_z + 0.022),
        (fs_x0 + 0.016, fs_y0 + 0.007, peg_front_z + 0.028),
    ], 0.0028, segs=8, mat_idx=1)
    # Long vertical blade (31 cm tall x 3.8 cm wide) + horizontal tongue (19 cm wide x 3.2 cm tall) with oriented ruler UVs!
    peg_uv = bm.loops.layers.uv.verify()
    prev_fs_v = set(bm.faces)
    bm_beveled_box(bm, (fs_x0 + 0.019, fs_y0 - 0.145, fs_z), (0.038, 0.310, 0.0030), bevel_w=0.0006, segs=1, mat_idx=2)
    fs_vert_faces = set(bm.faces) - prev_fs_v
    prev_fs_h = set(bm.faces)
    bm_beveled_box(bm, (fs_x0 + 0.112, fs_y0 - 0.006, fs_z), (0.165, 0.032, 0.0030), bevel_w=0.0006, segs=1, mat_idx=2)
    fs_horiz_faces = set(bm.faces) - prev_fs_h
    for f in fs_vert_faces:
        for lp in f.loops:
            v = lp.vert.co  # Blender x=gx, z=gy -> map blade height along u so inch ticks run cleanly down both vertical edges!
            u_b = (v.z - (fs_y0 - 0.300)) / 0.310 * 2.0
            v_b = np.clip((v.x - fs_x0) / 0.038, 0.0, 1.0)
            lp[peg_uv].uv = (u_b, v_b)
    for f in fs_horiz_faces:
        for lp in f.loops:
            v = lp.vert.co
            u_b = (v.x - (fs_x0 + 0.030)) / 0.165 * 1.2
            v_b = np.clip((v.z - (fs_y0 - 0.022)) / 0.032, 0.0, 1.0)
            lp[peg_uv].uv = (u_b, v_b)
    fs_custom_faces = fs_vert_faces | fs_horiz_faces

    # Lower Row Right: Galvanized Steel Screwdriver Rack Bar + 5 Real Scanned Screwdrivers (screwdrivers_02_a & screwdrivers_02_b)!
    rack_z = peg_front_z + 0.032
    bm_beveled_box(bm, (0.36, 1.495, rack_z), (0.68, 0.018, 0.040), bevel_w=0.0025, segs=1, mat_idx=1)
    for br_x in (+0.04, +0.36, +0.68):
        bm_beveled_box(bm, (br_x, 1.505, peg_front_z + 0.016), (0.014, 0.036, 0.032), bevel_w=0.002, segs=1, mat_idx=1)
    sd_specs = [
        ("screwdrivers_02_a", 0.10, 1.06, 0.270),
        ("screwdrivers_02_b", 0.23, 1.04, 0.220),
        ("screwdrivers_02_a", 0.36, 0.96, 0.270),
        ("screwdrivers_02_b", 0.49, 0.94, 0.220),
        ("screwdrivers_02_a", 0.62, 0.86, 0.270),
    ]
    for k, (sub_sd, sx_sd, sc_sd, base_len) in enumerate(sd_specs):
        bm_cyl(bm, (sx_sd, 1.495, rack_z + 0.002), 0.0115, 0.0115, 0.014, axis="Y", segs=12, mat_idx=1)
        # screwdrivers_02 lies along Y with handle at +Y; Rx=+90 stands handle resting solidly on rack bar!
        peg_parts.append(
            import_polyhaven_asset(
                "screwdrivers_02",
                target_parent_or_name=f"_ph_peg_sd_{k}",
                target_bbox_size_or_scale=sc_sd,
                location=(sx_sd, 1.508, rack_z + 0.002),
                rotation_euler=(math.radians(90.0), 0.0, 0.0),
                decimate_ratio=0.26,
                max_tex_res=384,
                include_submeshes=[sub_sd],
                pivot_z_override=0.0,
            )
        )

    for f in bm.faces:
        if f not in fs_custom_faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                v = lp.vert.co
                if ax >= ay and ax >= az:
                    lp[peg_uv].uv = (v.y * 4.5, v.z * 4.5)
                elif ay >= ax and ay >= az:
                    lp[peg_uv].uv = (v.x * 4.5, v.z * 4.5)
                else:
                    lp[peg_uv].uv = (v.x * 4.5, v.y * 4.5)
    # Cobalt-blue dipped plastisol rubber grip material for the needle-nose wire strippers on the pegboard
    bp_gr = _fbm(128, [8, 28, 64], 823)
    bp_base = np.stack([
        np.clip(0.048 + 0.026 * bp_gr, 0.02, 0.12),
        np.clip(0.145 + 0.055 * bp_gr, 0.08, 0.26),
        np.clip(0.360 + 0.100 * bp_gr, 0.22, 0.54),
    ], axis=-1).astype(np.float32)
    bp_orm = np.stack([
        np.clip(0.86 + 0.14 * bp_gr, 0.75, 1.0),
        np.clip(0.56 + 0.14 * (1.0 - bp_gr), 0.44, 0.74),
        np.zeros_like(bp_gr),
    ], axis=-1).astype(np.float32)
    bp_nrm = _sobel_normal(bp_gr, 1.6)
    mat_blue_grip = make_pbr_mat("Mat_Blue_Plier_Grip", bp_base, bp_orm, bp_nrm, normal_strength=0.45)
    peg_frame_obj = finish_obj("pegboard_frame_hooks", bm, [mats["dark_iron"], mats["brushed_stainless"], mats["framing_square"], mat_blue_grip], uv_scale=4.5, smooth_angle=35.0, custom_uv=True)
    objs.append(_join_objects_into("pegboard_tools", [peg_frame_obj] + peg_parts, loc_gltf=(0.0, 0.0, 0.0)))

    # Interactive wall telephone (prop_phone + prop_phone_handset). Local frame: x right, y up, z out of the wall.
    # A rounded molded base with a raised faceplate (front at z 0.085), the keypad on the right, a hook switch
    # and a cradle ledge on the left, where the handset rests with its grille faces against the faceplate.
    bm = bmesh.new()
    bm_beveled_box(bm, (0.0, 0.0, 0.035), (0.175, 0.235, 0.070), bevel_w=0.018, segs=4, mat_idx=0)
    bm_beveled_box(bm, (0.0, -0.005, 0.0765), (0.158, 0.212, 0.017), bevel_w=0.007, segs=3, mat_idx=0)
    bm_box(bm, (+0.032, -0.02, 0.088), (0.082, 0.115, 0.008), mat_idx=1)
    for r in range(4):
        for c in range(3):
            bm_beveled_box(bm, (+0.009 + c * 0.023, +0.015 - r * 0.024, 0.094), (0.016, 0.016, 0.008), bevel_w=0.0015, segs=2, mat_idx=2)
    # Hook switch above the earpiece and the cradle ledge under the mouthpiece
    bm_beveled_box(bm, (-0.048, 0.113, 0.094), (0.026, 0.008, 0.018), bevel_w=0.002, segs=2, mat_idx=0)
    bm_beveled_box(bm, (-0.048, -0.1145, 0.0845), (0.042, 0.006, 0.029), bevel_w=0.002, segs=2, mat_idx=0)
    # Two chrome faceplate screws with slots
    for sy in (0.090, -0.097):
        bm_cyl(bm, (0.060, sy, 0.0858), 0.0032, 0.0029, 0.0016, axis="Z", segs=16, mat_idx=3)
        bm_box(bm, (0.060, sy, 0.0868), (0.0045, 0.0006, 0.0006), rot_euler_gltf=(0, 0, 0.6 if sy > 0 else -0.3), mat_idx=1)

    # Coiled handset cord: a true helix wound along a sagging U from the handset's base to the jack under the phone,
    # coils packed tight near the ends and pulled apart by their own weight at the bottom of the loop
    cord_path = [(-0.048, -0.113, 0.100), (-0.050, -0.122, 0.099), (-0.062, -0.165, 0.096), (-0.068, -0.262, 0.088),
                 (-0.046, -0.336, 0.070), (-0.022, -0.262, 0.052), (-0.020, -0.172, 0.040), (-0.026, -0.130, 0.035),
                 (-0.028, -0.120, 0.035)]
    def _cr(p0, p1, p2, p3, t):
        t2, t3 = t * t, t * t * t
        return tuple(0.5 * ((2 * p1[i]) + (-p0[i] + p2[i]) * t + (2 * p0[i] - 5 * p1[i] + 4 * p2[i] - p3[i]) * t2 + (-p0[i] + 3 * p1[i] - 3 * p2[i] + p3[i]) * t3) for i in range(3))
    ext = [cord_path[0]] + cord_path + [cord_path[-1]]
    axis_pts = []
    for k in range(1, len(ext) - 2):
        for j in range(40):
            axis_pts.append(Vector(_cr(ext[k - 1], ext[k], ext[k + 1], ext[k + 2], j / 40.0)))
    axis_pts.append(Vector(cord_path[-1]))
    cum = [0.0]
    for k in range(1, len(axis_pts)):
        cum.append(cum[-1] + (axis_pts[k] - axis_pts[k - 1]).length)
    total = cum[-1]
    coil_r, wire_r = 0.0062, 0.0021
    # Parallel-transport frame along the axis
    t0 = (axis_pts[1] - axis_pts[0]).normalized()
    n0 = t0.cross(Vector((0.0, 0.0, 1.0)))
    if n0.length < 1e-4:
        n0 = t0.cross(Vector((1.0, 0.0, 0.0)))
    n0.normalize()
    helix = []
    theta = 0.0
    s_prev = 0.0
    n_cur, t_cur = n0, t0
    step = 0.0009
    sk, k = 0.0, 0
    while sk <= total:
        while k < len(cum) - 2 and cum[k + 1] < sk:
            k += 1
        f = (sk - cum[k]) / max(cum[k + 1] - cum[k], 1e-9)
        p = axis_pts[k].lerp(axis_pts[k + 1], f)
        t_new = (axis_pts[k + 1] - axis_pts[k]).normalized()
        rot = t_cur.rotation_difference(t_new)
        n_cur = (rot @ n_cur).normalized()
        t_cur = t_new
        b_cur = t_cur.cross(n_cur)
        u = sk / total
        pitch = 0.0046 + 0.0034 * math.sin(math.pi * u) ** 2
        theta += 2.0 * math.pi * (sk - s_prev) / pitch
        s_prev = sk
        # Ends run straight into their strain reliefs
        r_here = coil_r * min(1.0, u / 0.015, (1.0 - u) / 0.015)
        q = p + (n_cur * math.cos(theta) + b_cur * math.sin(theta)) * r_here
        helix.append((q.x, q.y, q.z))
        sk += step
    bm_cyl(bm, (-0.028, -0.1195, 0.035), 0.0045, 0.0040, 0.006, axis="Y", segs=12, mat_idx=0)
    phone_obj = finish_obj("prop_phone", bm, [mats["phone_cream"], mats["dark_iron"], mats["rubber_black"], mats["chrome"]], loc_gltf=(1.48, 1.56, -3.10), uv_scale=4.0, smooth_angle=35.0)
    objs.append(phone_obj)

    # Separate resting coiled handset cord child so runtime hides it cleanly whenever the handset lifts off the cradle
    cord_bm = bmesh.new()
    bm_tube_gltf(cord_bm, helix, wire_r, segs=6, mat_idx=0)
    rest_cord_obj = finish_obj("prop_phone_rest_cord", cord_bm, [mats["phone_cream"]], loc_gltf=(1.48, 1.56, -3.10), uv_scale=4.0, smooth_angle=35.0)
    rest_cord_obj.parent = phone_obj
    rest_cord_obj.location = (0, 0, 0)
    objs.append(rest_cord_obj)

    # Printed key caps on the twelve keys and the typed number card above the keypad, as thin decals
    kp_bm = bmesh.new()
    kp_uv = kp_bm.loops.layers.uv.verify()

    def kp_quad(cx, cy, cz, hw, hh, u0, v0, u1, v1):
        vs = [kp_bm.verts.new(g2b(cx + dx, cy + dy, cz)) for dx, dy in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))]
        f = kp_bm.faces.new(vs)
        for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            lp[kp_uv].uv = uv
    for r in range(4):
        for c in range(3):
            kp_quad(+0.009 + c * 0.023, +0.015 - r * 0.024, 0.0982, 0.0078, 0.0078,
                    c * 128 / 768 + 0.004, 1 - (r + 1) * 0.25 + 0.006, (c + 1) * 128 / 768 - 0.004, 1 - r * 0.25 - 0.006)
    kp_quad(+0.032, +0.066, 0.0853, 0.030, 0.020, 0.5, 0.5, 1.0, 1.0)
    keypad_obj = finish_obj("prop_phone_keypad", kp_bm, [mats["phone_keypad"]], loc_gltf=(1.48, 1.56, -3.10), smooth_angle=None, custom_uv=True)
    # Out from the wall is glTF +z, Blender -y: flip any quad the normal recalculation turned toward the wall
    for poly in keypad_obj.data.polygons:
        if poly.normal.y > 0:
            poly.flip()
    keypad_obj.data.update()
    keypad_obj.parent = phone_obj
    keypad_obj.location = (0, 0, 0)
    objs.append(keypad_obj)

    # Molded Western Electric G-type handset: ergonomic bowed bakelite grip between two lathe-turned
    # screw-cap cups with stepped cap parting-line collars, dished acoustic faces, and concentric dark micro-hole grids.
    bm = bmesh.new()
    # Profile (radius, local_z relative to cz=-0.002): rounded back dome (+z), stepped threaded cap collar seam,
    # rounded acoustic rim, and subtly dished concave acoustic face (-z) so micro-perforations sit recessed inside.
    cup_ear = [
        (0.0008, 0.0124), (0.0110, 0.0118), (0.0205, 0.0086), (0.0262, 0.0024),
        (0.0282, -0.0036), (0.0279, -0.0056), (0.0266, -0.0062), (0.0280, -0.0070),
        (0.0276, -0.0124), (0.0252, -0.0148), (0.0218, -0.0150), (0.0188, -0.0136),
        (0.0120, -0.0126), (0.0012, -0.0122),
    ]
    cup_mouth = [
        (0.0008, 0.0120), (0.0105, 0.0114), (0.0195, 0.0084), (0.0254, 0.0022),
        (0.0272, -0.0038), (0.0269, -0.0058), (0.0256, -0.0064), (0.0270, -0.0072),
        (0.0264, -0.0128), (0.0238, -0.0154), (0.0196, -0.0154), (0.0156, -0.0132),
        (0.0092, -0.0118), (0.0012, -0.0114),
    ]
    def _add_acoustic_grid(cyy, rings, dish_z_center, dish_z_edge, dish_r_edge):
        # Concentric acoustic perforation holes with subtle chamfered rim collars and deep dark inner cavities
        for ring_r, count, hole_r in rings:
            for hi in range(count):
                ang = (2.0 * math.pi * hi / count) if count > 1 else 0.0
                hx = math.cos(ang) * ring_r
                hy = cyy + math.sin(ang) * ring_r
                t_dish = min(1.0, (ring_r / max(dish_r_edge, 1e-4)) ** 1.6)
                hz = -0.002 + dish_z_center + (dish_z_edge - dish_z_center) * t_dish
                # Outer subtle dimple bezel collar (bakelite) + recessed deep matte-black acoustic hole bore
                bm_cyl(bm, (hx, hy, hz - 0.00035), hole_r * 1.24, hole_r * 1.06, 0.0007, axis="Z", segs=12, mat_idx=0)
                bm_cyl(bm, (hx, hy, hz - 0.00065), hole_r, hole_r * 0.92, 0.0014, axis="Z", segs=12, mat_idx=1)

    # Earpiece (+0.080): 1 center + 6 inner + 12 middle + 18 outer = 37 concentric acoustic holes
    bm_lathe_gltf(bm, (0.0, 0.080, -0.002), cup_ear, segs=44, mat_idx=0)
    _add_acoustic_grid(0.080, [(0.0, 1, 0.00145), (0.0054, 6, 0.00130), (0.0108, 12, 0.00122), (0.0158, 18, 0.00112)], -0.0122, -0.0138, 0.0190)

    # Mouthpiece (-0.080): 1 center + 6 inner + 12 outer = 19 concentric acoustic holes in deeper mouthpiece cup
    bm_lathe_gltf(bm, (0.0, -0.080, -0.002), cup_mouth, segs=44, mat_idx=0)
    _add_acoustic_grid(-0.080, [(0.0, 1, 0.00158), (0.0056, 6, 0.00142), (0.0114, 12, 0.00132)], -0.0114, -0.0134, 0.0160)

    # Bowed ergonomic bakelite grip handle + flared transition collars + bottom coiled-cord strain-relief boss
    bm_tube_gltf(bm, [(0.0, 0.076, 0.003), (0.0, 0.045, 0.010), (0.0, 0.0, 0.0122), (0.0, -0.045, 0.010), (0.0, -0.076, 0.003)], 0.0116, segs=20, mat_idx=0)
    bm_cyl(bm, (0.0, -0.099, -0.002), 0.0052, 0.0044, 0.0085, axis="Y", segs=12, mat_idx=0)
    handset_obj = finish_obj("prop_phone_handset", bm, [mats["phone_handset_bakelite"], mats["phone_acoustic_cavity"]], loc_gltf=(1.432, 1.558, -3.000), uv_scale=4.0, smooth_angle=40.0)
    handset_obj["dynamic"] = True
    objs.append(handset_obj)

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

    # Flush Horizontal-Slat Front Grille with Brushed-Chrome Perimeter Surround, Satin-Aluminum Accent Bars, Center Emblem & Hood Latch!
    bm_beveled_box(bm, (0.0, 0.642, -1.965), (0.60, 0.112, 0.048), bevel_w=0.008, segs=2, mat_idx=6)
    # Brushed-chrome outer grille trim surround (top, bottom, left, right rails)
    bm_beveled_box(bm, (0.0, 0.696, -1.988), (0.608, 0.010, 0.014), bevel_w=0.0025, segs=1, mat_idx=18)
    bm_beveled_box(bm, (0.0, 0.588, -1.988), (0.608, 0.010, 0.014), bevel_w=0.0025, segs=1, mat_idx=18)
    for gs_x in (-0.298, +0.298):
        bm_beveled_box(bm, (gs_x, 0.642, -1.988), (0.012, 0.116, 0.014), bevel_w=0.0025, segs=1, mat_idx=18)
    # 3 crisp recessed dark slats with satin-aluminum leading edges + center chrome oval grille badge
    for gy in (0.610, 0.642, 0.674):
        bm_box(bm, (0.0, gy, -1.990), (0.57, 0.010, 0.014), mat_idx=26)
        bm_box(bm, (0.0, gy, -1.997), (0.56, 0.0045, 0.0045), mat_idx=10)
    bm_cyl(bm, (0.0, 0.642, -1.997), 0.024, 0.024, 0.006, axis="Z", segs=18, mat_idx=6)
    em_pts = [(0.022 * math.cos(2 * math.pi * k / 18), 0.642 + 0.015 * math.sin(2 * math.pi * k / 18), -2.000) for k in range(19)]
    bm_tube_gltf(bm, em_pts, 0.0028, segs=8, mat_idx=18)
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
    # Assign satin road-dusted under-hood paint (roughness ~0.36, zero wet clearcoat!) to downward-facing underside faces
    for f_hs in hood_bm.faces:
        if f_hs.normal.z < -0.20:
            f_hs.material_index = 31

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
    # Sculpt a continuous 21x19 curved sheet-metal inner pan hugging the outer hood dome with 6 organic rounded stamped pockets!
    inner_bm = bmesh.new()
    nx_h, nz_h = 21, 19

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
            # Underside stamped face uses satin dusty under-hood charcoal paint (mat_idx=31, roughness ~0.36, zero wet clearcoat!)
            inner_bm.faces.new((in_grid_b[iz][ix], in_grid_b[iz + 1][ix], in_grid_b[iz + 1][ix + 1], in_grid_b[iz][ix + 1])).material_index = 31
            inner_bm.faces.new((in_grid_t[iz][ix], in_grid_t[iz][ix + 1], in_grid_t[iz + 1][ix + 1], in_grid_t[iz + 1][ix])).material_index = 31
    _merge_subsurf_bmesh(hood_bm, inner_bm, levels=1)

    # 7B. Sculpted Stamped Structural X/H Inner-Hood Reinforcement Ribs & Circular Weight-Relief Cutouts (mat_idx=31 satin slate-gray steel!)
    # Clean unified OEM stamped perimeter frame + H-crossmember + converging X-ribs hugging inner hood pan (NO jagged stick intersections!)
    _add_stamped_hood_rib(-0.56, -0.10, -0.49, -1.04, width_base=0.076, width_crown=0.048, depth=0.030, segs=8, mat_idx=31)
    _add_stamped_hood_rib(+0.56, -0.10, +0.49, -1.04, width_base=0.076, width_crown=0.048, depth=0.030, segs=8, mat_idx=31)
    _add_stamped_hood_rib(-0.55, -0.12, +0.55, -0.12, width_base=0.072, width_crown=0.044, depth=0.029, segs=8, mat_idx=31)
    _add_stamped_hood_rib(-0.48, -1.02, +0.48, -1.02, width_base=0.072, width_crown=0.044, depth=0.029, segs=8, mat_idx=31)
    # Central H-crossbar & flush stamped X-bracing diagonals matching the exact 0.029m rib height (clean unified die-stamped skeleton!)
    _add_stamped_hood_rib(-0.52, -0.56, +0.52, -0.56, width_base=0.068, width_crown=0.042, depth=0.029, segs=8, mat_idx=31)
    _add_stamped_hood_rib(-0.52, -0.14, +0.44, -0.98, width_base=0.064, width_crown=0.038, depth=0.029, segs=8, mat_idx=31)
    _add_stamped_hood_rib(+0.52, -0.14, -0.44, -0.98, width_base=0.064, width_crown=0.038, depth=0.029, segs=8, mat_idx=31)
    _add_stamped_hood_rib(0.00, -0.14, 0.00, -1.02, width_base=0.056, width_crown=0.034, depth=0.029, segs=8, mat_idx=31)

    # 10 Sculpted Circular Stamped Weight-Relief Cutouts seated cleanly along perimeter channels & H-crossbars!
    cutout_specs = [
        (-0.54, -0.34, 0.020), (+0.54, -0.34, 0.020),
        (-0.52, -0.78, 0.019), (+0.52, -0.78, 0.019),
        (-0.24, -0.12, 0.020), (+0.24, -0.12, 0.020),
        (-0.22, -1.02, 0.018), (+0.22, -1.02, 0.018),
        (-0.28, -0.56, 0.019), (+0.28, -0.56, 0.019),
    ]
    for cx_h, cz_h, cr_h in cutout_specs:
        cy_h = _hood_under_y(cx_h, cz_h) - 0.0285
        bm_cyl(hood_bm, (cx_h, cy_h + 0.0032, cz_h), cr_h * 0.86, cr_h * 0.86, 0.006, axis="Y", segs=10, mat_idx=6)
        fl_pts = [(cx_h + cr_h * math.cos(2 * math.pi * k / 12), cy_h - 0.0010, cz_h + cr_h * math.sin(2 * math.pi * k / 12)) for k in range(13)]
        bm_tube_gltf(hood_bm, fl_pts, 0.0038, segs=5, mat_idx=31)

    # 7B2. Subtle recessed acoustic pad tucked neatly behind stamped inner skin (y_base - 0.006) so stamped X/H bracing & cutouts stay 100% crisp!
    ins_grid_t = []
    ins_grid_b = []
    nx_i, nz_i = 7, 7
    for iz in range(nz_i):
        tz = iz / float(nz_i - 1)
        hz = -0.20 - tz * 0.72
        hw_loc = (0.44 - 0.08 * (tz ** 1.6))
        row_t, row_b = [], []
        for ix in range(nx_i):
            tx = (ix / float(nx_i - 1) - 0.5) * 2.0
            hx = tx * hw_loc
            y_base = _hood_under_y(hx, hz)
            row_t.append(hood_bm.verts.new(g2b(hx, y_base - 0.001, hz)))
            row_b.append(hood_bm.verts.new(g2b(hx, y_base - 0.006, hz)))
        ins_grid_t.append(row_t)
        ins_grid_b.append(row_b)
    for iz in range(nz_i - 1):
        for ix in range(nx_i - 1):
            hood_bm.faces.new((ins_grid_b[iz][ix], ins_grid_b[iz + 1][ix], ins_grid_b[iz + 1][ix + 1], ins_grid_b[iz][ix + 1])).material_index = 20
            hood_bm.faces.new((ins_grid_t[iz][ix], ins_grid_t[iz][ix + 1], ins_grid_t[iz + 1][ix + 1], ins_grid_t[iz + 1][ix])).material_index = 20

    # 7C. Molded Push-Pin Retainer Clips securing acoustic mat
    for clx, clz in (
        (-0.24, -0.32), (0.0, -0.32), (+0.24, -0.32),
        (-0.22, -0.72), (0.0, -0.72), (+0.22, -0.72),
    ):
        cly = _hood_under_y(clx, clz) - 0.008
        bm_cyl(hood_bm, (clx, cly, clz), 0.0105, 0.0090, 0.0040, axis="Y", segs=10, mat_idx=26)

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

    # 8. HYPER-DETAILED PHOTOREAL ENGINE BAY (ribbed cast-aluminum DOHC 16V valve cover, dark weathered firewall,
    # heat-oxidized exhaust heatshield, crisp 512px cross-flow radiator, detailed 12V battery with red boot & cables,
    # translucent coolant/washer bottle with blue flip cap, tangent-aligned corrugated accordion air-intake duct!)
    bm_box(bm, (0.0, 0.44, -1.38), (1.26, 0.06, 1.14), mat_idx=6)
    bm_box(bm, (0.0, 0.68, -0.82), (1.26, 0.46, 0.05), mat_idx=6)
    # Dark stamped steel upper radiator core support beam + central hood latch striker + rubber hood bump-stops!
    bm_beveled_box(bm, (0.0, 0.768, -1.878), (1.26, 0.036, 0.064), bevel_w=0.005, segs=2, mat_idx=6)
    bm_beveled_box(bm, (0.0, 0.774, -1.896), (0.11, 0.056, 0.034), bevel_w=0.004, segs=1, mat_idx=6)  # hood latch mechanism
    bm_cyl(bm, (0.0, 0.790, -1.894), 0.009, 0.009, 0.022, axis="X", segs=10, mat_idx=2)  # latch release spring pin
    for bs_x in (-0.54, +0.54):
        bm_cyl(bm, (bs_x, 0.795, -1.878), 0.015, 0.013, 0.022, axis="Y", segs=14, mat_idx=1)  # rubber hood bump stops

    # Transverse Cylinder Block + Cast-Aluminum DOHC 16V Valve Cover (crisp ribs, oil-seepage gasket seam, cam-gear cover & recessed bolts!)
    bm_beveled_box(bm, (+0.06, 0.615, -1.34), (0.58, 0.30, 0.42), bevel_w=0.014, segs=2, mat_idx=6)
    # Dark oil-seepage perimeter rubber valve-cover gasket & wet oil rim sitting right below the cast-aluminum head flange!
    bm_beveled_box(bm, (+0.06, 0.758, -1.34), (0.556, 0.014, 0.264), bevel_w=0.004, segs=1, mat_idx=1)
    bm_beveled_box(bm, (+0.06, 0.768, -1.34), (0.550, 0.016, 0.258), bevel_w=0.005, segs=1, mat_idx=6)
    # Crisp sand-cast aluminum DOHC valve cover body with stepped twin cam housings (NOT a smooth featureless pillow!)
    bm_beveled_box(bm, (+0.06, 0.804, -1.34), (0.535, 0.064, 0.246), bevel_w=0.010, segs=2, mat_idx=12)
    bm_beveled_box(bm, (+0.06, 0.844, -1.414), (0.495, 0.032, 0.068), bevel_w=0.006, segs=2, mat_idx=12)
    bm_beveled_box(bm, (+0.06, 0.844, -1.266), (0.495, 0.032, 0.068), bevel_w=0.006, segs=2, mat_idx=12)
    # Deep recessed spark-plug valley + sharp cast-aluminum longitudinal & transverse cooling fins on both DOHC cam banks!
    bm_box(bm, (+0.06, 0.838, -1.34), (0.45, 0.012, 0.068), mat_idx=6)
    for rib_z in (-1.442, -1.425, -1.408, -1.391, -1.289, -1.272, -1.255, -1.238):
        bm_box(bm, (+0.04, 0.864, rib_z), (0.45, 0.011, 0.0065), mat_idx=12)
        bm_box(bm, (+0.04, 0.870, rib_z), (0.445, 0.0018, 0.0040), mat_idx=10)
    for rx_r in np.linspace(-0.16, +0.24, 11):
        bm_box(bm, (float(rx_r), 0.863, -1.414), (0.0065, 0.010, 0.060), mat_idx=12)
        bm_box(bm, (float(rx_r), 0.863, -1.266), (0.0065, 0.009, 0.058), mat_idx=12)
    # Molded Glass-Filled Black Nylon Twin Cam-Gear Timing Belt Cover (+X) with molded reinforcing ribs & 6 flanged M6 cover bolts!
    bm_beveled_box(bm, (+0.345, 0.772, -1.34), (0.064, 0.192, 0.228), bevel_w=0.011, segs=2, mat_idx=26)
    bm_beveled_box(bm, (+0.376, 0.818, -1.34), (0.016, 0.088, 0.132), bevel_w=0.005, segs=2, mat_idx=26)
    for cg_z in (-1.402, -1.278):
        bm_cyl(bm, (+0.354, 0.822, cg_z), 0.056, 0.050, 0.058, axis="X", segs=22, mat_idx=26)
        # Raised molded concentric inspection boss & radial stiffening ribs (NO flat smooth gray disc!)
        bm_cyl(bm, (+0.384, 0.822, cg_z), 0.036, 0.032, 0.006, axis="X", segs=18, mat_idx=26)
        bm_cyl(bm, (+0.388, 0.822, cg_z), 0.011, 0.011, 0.006, axis="X", segs=12, mat_idx=6)
        bm_cyl(bm, (+0.391, 0.822, cg_z), 0.0065, 0.0065, 0.005, axis="X", segs=6, mat_idx=2)
    for rib_y_tc in (0.768, 0.794, 0.820, 0.846):
        bm_beveled_box(bm, (+0.382, rib_y_tc, -1.34), (0.007, 0.006, 0.082), bevel_w=0.0015, segs=1, mat_idx=26)
    for tb_y, tb_z in ((0.862, -1.435), (0.862, -1.245), (0.770, -1.448), (0.770, -1.232), (0.815, -1.340), (0.715, -1.340)):
        bm_cyl(bm, (+0.381, tb_y, tb_z), 0.010, 0.010, 0.004, axis="X", segs=12, mat_idx=10)
        bm_cyl(bm, (+0.385, tb_y, tb_z), 0.0068, 0.0068, 0.008, axis="X", segs=6, mat_idx=2)
    # 12 crisp hex-flange perimeter valve-cover bolts with rubber grommet washers & stainless flanges!
    for b_side in (-1.456, -1.224):
        for bx_v in (-0.19, -0.095, 0.0, +0.095, +0.19, +0.29):
            bm_cyl(bm, (bx_v, 0.842, b_side), 0.013, 0.013, 0.005, axis="Y", segs=10, mat_idx=26)
            bm_cyl(bm, (bx_v, 0.848, b_side), 0.0105, 0.0105, 0.004, axis="Y", segs=10, mat_idx=10)
            bm_cyl(bm, (bx_v, 0.855, b_side), 0.0072, 0.0068, 0.0095, axis="Y", segs=6, mat_idx=2)
    # 3D Cast-Aluminum & Ribbed Black Oil Filler Cap with Dark Oil-Seepage Collar + "710 / 5W-30" Embossed Crown Relief!
    oc_x, oc_y, oc_z = +0.24, 0.868, -1.412
    bm_cyl(bm, (oc_x, oc_y - 0.011, oc_z), 0.036, 0.034, 0.007, axis="Y", segs=24, mat_idx=1)   # dark oil-seepage gasket collar
    bm_cyl(bm, (oc_x, oc_y - 0.005, oc_z), 0.031, 0.031, 0.010, axis="Y", segs=24, mat_idx=12)  # cast-aluminum flanged filler neck collar
    bm_cyl(bm, (oc_x, oc_y + 0.006, oc_z), 0.030, 0.0285, 0.020, axis="Y", segs=24, mat_idx=1)  # molded ribbed cap body
    for oc_i in range(18):
        th_oc = 2.0 * math.pi * oc_i / 18.0
        bm_box(bm, (oc_x + 0.0298 * math.cos(th_oc), oc_y + 0.006, oc_z + 0.0298 * math.sin(th_oc)), (0.0028, 0.018, 0.0036), rot_euler_gltf=(0, -th_oc, 0), mat_idx=1)
    # Raised ergonomic twist-grip wing bar flanking the embossed 710 / 5W-30 crown disc
    bm_beveled_box(bm, (oc_x, oc_y + 0.0175, oc_z), (0.056, 0.009, 0.009), rot_euler_gltf=(0, 0.35, 0), bevel_w=0.0022, segs=1, mat_idx=1)
    oc_crown_faces = bm_cyl(bm, (oc_x, oc_y + 0.0165, oc_z), 0.0265, 0.0265, 0.0024, axis="Y", segs=24, mat_idx=21)
    for f in oc_crown_faces:
        car_custom_uv_faces.add(f)
        for lp in f.loops:
            v = lp.vert.co  # Blender X=gx, Y=-gz, Z=gy
            u = np.clip((v.x - oc_x) / 0.053 + 0.5, 0.0, 1.0)
            w = np.clip((-v.y - oc_z) / 0.053 + 0.5, 0.0, 1.0)
            lp[car_uv].uv = (u, w)
    # 4 Sculpted Coil-On-Plug (COP) Ignition Packs + Stainless M6 Hold-Down Bolts + Weatherpack Plugs + Corrugated Split-Loom Harness!
    bm_cyl(bm, (-0.25, 0.81, -1.34), 0.044, 0.038, 0.074, axis="X", segs=18, mat_idx=6)
    for sp_i in range(4):
        spx = -0.10 + sp_i * 0.105
        # Molded COP ignition coil head + mounting ear + bright M6 hold-down bolt + angled electrical plug connector!
        bm_cyl(bm, (spx, 0.854, -1.34), 0.017, 0.014, 0.028, axis="Y", segs=16, mat_idx=1)
        bm_beveled_box(bm, (spx, 0.870, -1.334), (0.034, 0.018, 0.036), bevel_w=0.0035, segs=2, mat_idx=1)
        bm_beveled_box(bm, (spx + 0.020, 0.864, -1.346), (0.016, 0.007, 0.016), bevel_w=0.0018, segs=1, mat_idx=6)
        bm_cyl(bm, (spx + 0.022, 0.871, -1.346), 0.0052, 0.0052, 0.008, axis="Y", segs=6, mat_idx=2)  # stainless M6 coil bolt
        bm_beveled_box(bm, (spx, 0.871, -1.306), (0.020, 0.014, 0.022), bevel_w=0.0025, segs=1, mat_idx=6)  # weatherpack plug
        # Short multi-color breakout leads from each COP plug into the corrugated black split-loom ignition trunk
        bm_tube_gltf(bm, [(spx, 0.871, -1.294), (spx - 0.008, 0.872, -1.268), (spx - 0.022, 0.868, -1.252)], 0.0032, segs=6, mat_idx=23 + (sp_i % 3))
        bm_tube_gltf(bm, [(spx + 0.005, 0.869, -1.294), (spx - 0.004, 0.870, -1.268), (spx - 0.018, 0.867, -1.252)], 0.0030, segs=6, mat_idx=1)
    # Corrugated black split-loom ignition trunk running neatly along the rear valve-cover edge to firewall loom!
    cop_loom_pts = _catmull_rom_chain([(+0.22, 0.867, -1.252), (+0.04, 0.868, -1.250), (-0.14, 0.866, -1.254), (-0.24, 0.840, -1.22), (-0.22, 0.810, -1.04)], subdiv=5)
    bm_tube_gltf(bm, cop_loom_pts, 0.0088, segs=10, mat_idx=1)
    for cl_i in range(1, len(cop_loom_pts) - 1, 2):
        p0, p1, p2 = Vector(cop_loom_pts[cl_i - 1]), Vector(cop_loom_pts[cl_i]), Vector(cop_loom_pts[cl_i + 1])
        dv = (p2 - p0).normalized()
        bm_cyl(bm, (p1.x, p1.y, p1.z), 0.0104, 0.0104, 0.0040, axis="Z", segs=10, rot_euler_gltf=(-math.asin(max(-0.99, min(0.99, dv.y))), math.atan2(dv.x, dv.z), 0.0), mat_idx=1)
    # Heat-Oxidized Stamped Exhaust Manifold Heatshield (dark weathered cast metal, deep stamped flutes, exhaust runner pipes & O2 sensor!)
    for ex_i in range(4):
        ex_x = -0.10 + ex_i * 0.095
        bm_tube_gltf(bm, [(ex_x, 0.72, -1.48), (ex_x, 0.68, -1.58), (ex_x * 0.55, 0.56, -1.62)], 0.024, segs=10, mat_idx=22)
    bm_beveled_box(bm, (+0.04, 0.675, -1.565), (0.40, 0.14, 0.085), rot_euler_gltf=(0.34, 0, 0), bevel_w=0.014, segs=2, mat_idx=6)
    bm_beveled_box(bm, (+0.04, 0.692, -1.585), (0.37, 0.11, 0.022), rot_euler_gltf=(0.34, 0, 0), bevel_w=0.006, segs=2, mat_idx=12)
    for rib_x in np.linspace(-0.11, +0.19, 6):
        bm_beveled_box(bm, (float(rib_x), 0.695, -1.602), (0.014, 0.105, 0.014), rot_euler_gltf=(0.34, 0, 0), bevel_w=0.003, segs=1, mat_idx=6)
    for rb_x, rb_y, rb_z in ((-0.12, 0.742, -1.588), (+0.04, 0.746, -1.588), (+0.20, 0.742, -1.588), (+0.04, 0.628, -1.624)):
        bm_cyl(bm, (rb_x, rb_y, rb_z), 0.010, 0.010, 0.005, axis="Z", segs=12, mat_idx=22)
        bm_cyl(bm, (rb_x, rb_y, rb_z - 0.006), 0.0070, 0.0070, 0.010, axis="Z", segs=6, mat_idx=22)
    # Oxygen (O2) sensor threaded into front exhaust manifold collector with braided fiberglass heat-sleeve lead
    bm_cyl(bm, (+0.12, 0.71, -1.625), 0.011, 0.009, 0.046, axis="Z", rot_euler_gltf=(0.45, 0.15, 0), segs=10, mat_idx=2)
    bm_tube_gltf(bm, _catmull_rom_chain([(+0.13, 0.725, -1.65), (+0.22, 0.74, -1.62), (+0.32, 0.75, -1.54)], subdiv=4), 0.0045, segs=6, mat_idx=6)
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

    # Helper: tangent-aligned 3D stainless worm-gear & constant-tension spring hose clamps + UV-mapped EPDM rubber hoses!
    def _add_local_box(origin_b, u_ax, v_ax, w_ax, sx, sy, sz, mat_idx):
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        corners = [
            origin_b + u_ax * (dx * hx) + v_ax * (dy * hy) + w_ax * (dz * hz)
            for dz in (-1, 1) for dy in (-1, 1) for dx in (-1, 1)
        ]
        vs = [bm.verts.new(c) for c in corners]
        for idxs in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
            try:
                bm.faces.new([vs[i] for i in idxs]).material_index = mat_idx
            except ValueError:
                pass

    def _add_tangent_clamp(pos_b, tang_b, radius, kind="worm", band_mat=2, screw_mat=10, slot_mat=6):
        """Build a 3D stainless worm-gear or constant-tension spring clamp cleanly aligned perpendicular to hose tangent."""
        t = tang_b.normalized()
        up_ref = Vector((0.0, 0.0, 1.0))  # Blender +Z = glTF +Y (upward toward camera!)
        if abs(t.dot(up_ref)) > 0.90:
            up_ref = Vector((1.0, 0.0, 0.0))
        b_ax = t.cross(up_ref).normalized()
        n_ax = b_ax.cross(t).normalized()
        if n_ax.z < 0.0:
            n_ax = -n_ax
            b_ax = -b_ax
        r_in = radius + 0.0005
        r_out = radius + (0.0022 if kind == "worm" else 0.0019)
        bw = (0.0115 if radius >= 0.016 else 0.0085) if kind == "worm" else (0.0088 if radius >= 0.011 else 0.0062)
        hw = bw * 0.5
        segs_c = 14 if radius >= 0.016 else 10
        r0_out, r1_out, r0_in, r1_in = [], [], [], []
        for si in range(segs_c):
            th = (2.0 * math.pi * si) / segs_c
            dir_r = n_ax * math.cos(th) + b_ax * math.sin(th)
            r0_out.append(bm.verts.new(pos_b - t * hw + dir_r * r_out))
            r1_out.append(bm.verts.new(pos_b + t * hw + dir_r * r_out))
            r0_in.append(bm.verts.new(pos_b - t * hw + dir_r * r_in))
            r1_in.append(bm.verts.new(pos_b + t * hw + dir_r * r_in))
        for si in range(segs_c):
            s2 = (si + 1) % segs_c
            try:
                bm.faces.new((r0_out[si], r0_out[s2], r1_out[s2], r1_out[si])).material_index = band_mat
                bm.faces.new((r0_in[si], r0_out[si], r0_out[s2], r0_in[s2])).material_index = band_mat
                bm.faces.new((r1_out[si], r1_in[si], r1_in[s2], r1_out[s2])).material_index = band_mat
            except ValueError:
                pass
        if kind == "worm":
            # Dark perforated band slots hugging outer band + top stamped worm housing + slotted hex drive screw!
            n_slots = 6 if radius >= 0.016 else 4
            for ki in range(n_slots):
                th = (2.0 * math.pi * ki) / n_slots + 0.35
                dir_r = n_ax * math.cos(th) + b_ax * math.sin(th)
                dir_t = -n_ax * math.sin(th) + b_ax * math.cos(th)
                _add_local_box(pos_b + dir_r * (r_out + 0.00035), t, dir_t, dir_r, bw * 0.56, 0.0022, 0.0008, slot_mat)
            # Saddle housing + hex screw + band tail positioned on top-outer crest (n_ax)
            h_pos = pos_b + n_ax * (r_out + 0.0036)
            _add_local_box(h_pos, t, b_ax, n_ax, bw * 0.96, 0.0145, 0.0086, band_mat)
            _add_local_box(h_pos + b_ax * 0.0102, t, b_ax, n_ax, 0.0068, 0.0065, 0.0068, screw_mat)
            _add_local_box(h_pos + b_ax * 0.0138, t, b_ax, n_ax, 0.0058, 0.0012, 0.0014, slot_mat)
            _add_local_box(pos_b + n_ax * (r_out + 0.0010) - b_ax * 0.0105, t, b_ax, n_ax, bw * 0.92, 0.0095, 0.0014, band_mat)
        else:
            # Constant-tension spring band clamp: iconic twin pinched outward ear tabs with gap!
            ear_h = 0.0085 if radius >= 0.011 else 0.0058
            ear_t = 0.0020 if radius >= 0.011 else 0.0015
            for sgn in (-1.0, +1.0):
                _add_local_box(
                    pos_b + n_ax * (r_out + ear_h * 0.45) + b_ax * (sgn * (ear_t * 1.15)),
                    t, b_ax, n_ax, bw * 0.72, ear_t, ear_h, band_mat,
                )

    def _add_epdm_hose(ctrl_pts_gltf, radius, segs=14, subdiv=5, mat_idx=27, clamps=None):
        """Sweep a UV-mapped braided/mandrel EPDM rubber hose along a smooth Catmull-Rom curve with tangent-aligned clamps."""
        pts_g = _catmull_rom_chain(ctrl_pts_gltf, subdiv=subdiv) if len(ctrl_pts_gltf) >= 3 else ctrl_pts_gltf
        pts_b = [g2b(*p) for p in pts_g]
        n = len(pts_b)
        rings = []
        tangs = []
        arc_lens = [0.0]
        for i in range(1, n):
            arc_lens.append(arc_lens[-1] + (pts_b[i] - pts_b[i - 1]).length)
        prev_n = Vector((0.0, 0.0, 1.0))
        for i, p in enumerate(pts_b):
            if i == 0:
                t = (pts_b[1] - pts_b[0]).normalized()
            elif i == n - 1:
                t = (pts_b[-1] - pts_b[-2]).normalized()
            else:
                t = (pts_b[i + 1] - pts_b[i - 1]).normalized()
            tangs.append(t)
            if abs(t.dot(prev_n)) > 0.94:
                prev_n = Vector((1.0, 0.0, 0.0)) if abs(t.x) < 0.8 else Vector((0.0, 1.0, 0.0))
            b_v = t.cross(prev_n).normalized()
            nrm = b_v.cross(t).normalized()
            prev_n = nrm
            rings.append([
                bm.verts.new(p + nrm * (radius * math.cos(2.0 * math.pi * s / segs)) + b_v * (radius * math.sin(2.0 * math.pi * s / segs)))
                for s in range(segs)
            ])
        v_scale = 1.0 / max(0.06, 2.0 * math.pi * radius)
        for i in range(n - 1):
            r0, r1 = rings[i], rings[i + 1]
            v0, v1 = arc_lens[i] * v_scale, arc_lens[i + 1] * v_scale
            for s in range(segs):
                s2 = (s + 1) % segs
                u0, u1 = s / float(segs), (s + 1) / float(segs)
                try:
                    f = bm.faces.new((r0[s], r0[s2], r1[s2], r1[s]))
                    f.material_index = mat_idx
                    car_custom_uv_faces.add(f)
                    for lp, uv_c in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                        lp[car_uv].uv = uv_c
                except ValueError:
                    pass
        try:
            bm.faces.new(list(reversed(rings[0]))).material_index = mat_idx
            bm.faces.new(rings[-1]).material_index = mat_idx
        except ValueError:
            pass
        if clamps:
            for t_norm, c_kind in clamps:
                ci = max(1, min(n - 2, int(round(t_norm * (n - 1)))))
                _add_tangent_clamp(pts_b[ci], tangs[ci], radius, kind=c_kind, band_mat=2, screw_mat=10, slot_mat=6)

    # 3D FINNED ALUMINUM CROSS-FLOW RADIATOR + CONTINUOUS MOLDED BLACK-NYLON END TANK + 20-TAB CRIMP FLANGE + SCALLOPED 16-PSI CAP + OPEN FAN SHROUD!
    # High-contrast 512px finned aluminum core (Mat_Radiator_Alum_Fins, mat_idx=16!) visibly exposed behind upper support!
    bm_box(bm, (+0.04, 0.625, -1.805), (0.84, 0.295, 0.042), mat_idx=16)
    # Continuous stamped aluminum core header plate + dark rubber gasket seam + 20-tab stamped aluminum crimp flange!
    bm_beveled_box(bm, (+0.04, 0.777, -1.805), (0.848, 0.011, 0.056), bevel_w=0.0025, segs=2, mat_idx=10)
    bm_box(bm, (+0.04, 0.7835, -1.805), (0.842, 0.003, 0.053), mat_idx=1)
    for ct_x in np.linspace(-0.365, +0.445, 20):
        # 20 stamped folded aluminum clincher tabs gripping front & rear lips of molded black-nylon end tank
        bm_box(bm, (float(ct_x), 0.7865, -1.8325), (0.013, 0.009, 0.0045), rot_euler_gltf=(+0.14, 0, 0), mat_idx=10)
        bm_box(bm, (float(ct_x), 0.7865, -1.7775), (0.013, 0.009, 0.0045), rot_euler_gltf=(-0.14, 0, 0), mat_idx=10)
    # Continuous smooth beveled molded glass-filled black-nylon upper end tank (ZERO brick-like divider stripes!)
    bm_beveled_box(bm, (+0.04, 0.7965, -1.805), (0.832, 0.023, 0.048), bevel_w=0.007, segs=2, mat_idx=26)
    bm_beveled_box(bm, (+0.04, 0.8078, -1.805), (0.740, 0.003, 0.022), bevel_w=0.001, segs=1, mat_idx=26)
    # Molded black-nylon upper hose outlet spigot boss cleanly receiving the upper EPDM radiator hose!
    bm_cyl(bm, (-0.175, 0.790, -1.774), 0.0245, 0.0225, 0.032, axis="Z", segs=16, mat_idx=26)
    # Molded lower black-nylon end tank
    bm_beveled_box(bm, (+0.04, 0.468, -1.805), (0.846, 0.030, 0.058), bevel_w=0.007, segs=2, mat_idx=26)
    # Stamped steel radiator upper stay brackets with rubber isolator bushings & M6 flange bolts!
    for br_x in (-0.28, +0.36):
        bm_beveled_box(bm, (br_x, 0.811, -1.842), (0.034, 0.007, 0.092), bevel_w=0.002, segs=1, mat_idx=6)
        bm_cyl(bm, (br_x, 0.808, -1.805), 0.015, 0.015, 0.010, axis="Y", segs=14, mat_idx=27)
        bm_cyl(bm, (br_x, 0.817, -1.878), 0.0095, 0.0095, 0.0025, axis="Y", segs=12, mat_idx=10)
        bm_cyl(bm, (br_x, 0.821, -1.878), 0.0065, 0.0065, 0.007, axis="Y", segs=6, mat_idx=2)

    # Molded Black Fiberglass Cooling-Fan Shroud with True Open Circular Apertures, Stator Struts & 5 Curved Fan Blades!
    bm_beveled_box(bm, (+0.04, 0.761, -1.752), (0.80, 0.024, 0.030), bevel_w=0.004, segs=1, mat_idx=26)   # upper shroud rail
    bm_beveled_box(bm, (+0.04, 0.506, -1.752), (0.80, 0.024, 0.030), bevel_w=0.004, segs=1, mat_idx=26)   # lower shroud rail
    for sx_sh in (-0.355, +0.040, +0.435):
        bm_beveled_box(bm, (sx_sh, 0.634, -1.752), (0.022, 0.256, 0.030), bevel_w=0.003, segs=1, mat_idx=26)
    for fx_s in (-0.155, +0.235):
        fy_c, fz_c = 0.674, -1.742
        r_sh_out, r_sh_in, sh_d = 0.118, 0.105, 0.030
        segs_sh = 18
        # Hollow circular shroud aperture ring (open interior so blades are genuinely visible!)
        sh_f_out, sh_b_out, sh_f_in, sh_b_in = [], [], [], []
        for si in range(segs_sh):
            th = (2.0 * math.pi * si) / segs_sh
            ct, st = math.cos(th), math.sin(th)
            sh_f_out.append(bm.verts.new(g2b(fx_s + r_sh_out * ct, fy_c + r_sh_out * st, fz_c - sh_d * 0.5)))
            sh_b_out.append(bm.verts.new(g2b(fx_s + r_sh_out * ct, fy_c + r_sh_out * st, fz_c + sh_d * 0.5)))
            sh_f_in.append(bm.verts.new(g2b(fx_s + r_sh_in * ct, fy_c + r_sh_in * st, fz_c - sh_d * 0.5)))
            sh_b_in.append(bm.verts.new(g2b(fx_s + r_sh_in * ct, fy_c + r_sh_in * st, fz_c + sh_d * 0.5)))
        for si in range(segs_sh):
            s2 = (si + 1) % segs_sh
            try:
                bm.faces.new((sh_f_out[si], sh_f_out[s2], sh_b_out[s2], sh_b_out[si])).material_index = 26
                bm.faces.new((sh_b_in[si], sh_b_in[s2], sh_f_in[s2], sh_f_in[si])).material_index = 26
                bm.faces.new((sh_b_out[si], sh_b_out[s2], sh_b_in[s2], sh_b_in[si])).material_index = 26
                bm.faces.new((sh_f_in[si], sh_f_in[s2], sh_f_out[s2], sh_f_out[si])).material_index = 26
            except ValueError:
                pass
        # Central fan motor housing + stainless shaft nut + 4 radial stator support arms
        bm_cyl(bm, (fx_s, fy_c, fz_c + 0.004), 0.034, 0.032, 0.026, axis="Z", segs=16, mat_idx=6)
        bm_cyl(bm, (fx_s, fy_c, fz_c + 0.019), 0.007, 0.007, 0.006, axis="Z", segs=6, mat_idx=2)
        for st_i in range(4):
            sa = st_i * (math.pi * 0.5) + 0.45
            rm_st = 0.073
            bm_box(bm, (fx_s + rm_st * math.cos(sa), fy_c + rm_st * math.sin(sa), fz_c + 0.010), (0.078, 0.011, 0.007), rot_euler_gltf=(0, 0, sa), mat_idx=26)
        # 5 curved, pitched molded cooling fan blades inside the circular aperture!
        for bl_i in range(5):
            ba0 = (2.0 * math.pi * bl_i) / 5.0 + 0.28
            bl_r_steps = (0.032, 0.068, 0.106)
            bl_chords = (0.022, 0.034, 0.038)
            bl_sweeps = (0.00, 0.14, 0.30)
            bl_rings = []
            for rr_b, ch_b, sw_b in zip(bl_r_steps, bl_chords, bl_sweeps):
                ang_b = ba0 + sw_b
                ux_b, uy_b = math.cos(ang_b), math.sin(ang_b)
                tx_b, ty_b = -uy_b, ux_b
                pitch_z = 0.54
                pitch_t = 0.84
                hc = ch_b * 0.5
                ht = 0.0018
                cx_b, cy_b, cz_b = fx_s + rr_b * ux_b, fy_c + rr_b * uy_b, fz_c - 0.003
                # 4-corner airfoil cross-section pitched 33 deg around radial axis
                p_le = Vector((cx_b - tx_b * hc * pitch_t, cy_b - ty_b * hc * pitch_t, cz_b - hc * pitch_z))
                p_te = Vector((cx_b + tx_b * hc * pitch_t, cy_b + ty_b * hc * pitch_t, cz_b + hc * pitch_z))
                n_bl = Vector((-tx_b * pitch_z, -ty_b * pitch_z, pitch_t)) * ht
                bl_rings.append([
                    bm.verts.new(g2b(*(p_le + n_bl))),
                    bm.verts.new(g2b(*(p_te + n_bl))),
                    bm.verts.new(g2b(*(p_te - n_bl))),
                    bm.verts.new(g2b(*(p_le - n_bl))),
                ])
            for rk in range(len(bl_rings) - 1):
                r0, r1 = bl_rings[rk], bl_rings[rk + 1]
                for q in range(4):
                    q2 = (q + 1) % 4
                    try:
                        bm.faces.new((r0[q], r0[q2], r1[q2], r1[q])).material_index = 26
                    except ValueError:
                        pass
            try:
                bm.faces.new(bl_rings[-1]).material_index = 26
            except ValueError:
                pass

    # Detailed Scalloped-Ear Stamped Stainless 16-PSI Radiator Pressure Cap + Fill Neck + Brass Siphon Barb!
    rc_x, rc_z = +0.02, -1.805
    bm_cyl(bm, (rc_x, 0.809, rc_z), 0.0275, 0.0255, 0.009, axis="Y", segs=20, mat_idx=26)   # molded nylon neck turret
    bm_cyl(bm, (rc_x, 0.8165, rc_z), 0.0230, 0.0230, 0.011, axis="Y", segs=20, mat_idx=12)  # cast-aluminum filler neck
    # Brass overflow siphon barb protruding cleanly toward overflow tank
    bm_cyl(bm, (rc_x + 0.025, 0.816, rc_z), 0.0042, 0.0038, 0.018, axis="X", segs=10, mat_idx=7)
    # Stamped stainless rolled outer skirt collar + stepped lip
    bm_cyl(bm, (rc_x, 0.8225, rc_z), 0.0298, 0.0292, 0.0032, axis="Y", segs=24, mat_idx=2)
    bm_cyl(bm, (rc_x, 0.8260, rc_z), 0.0282, 0.0272, 0.0072, axis="Y", segs=24, mat_idx=2)
    # 2 sculpted scalloped grip ears with rounded wing lobes & downturned lock tangs!
    ear_yaw = 0.34
    c_e, s_e = math.cos(ear_yaw), math.sin(ear_yaw)
    bm_beveled_box(bm, (rc_x, 0.8275, rc_z), (0.066, 0.0046, 0.016), rot_euler_gltf=(0, ear_yaw, 0), bevel_w=0.0018, segs=1, mat_idx=2)
    for sgn_e in (-1.0, +1.0):
        ex_l = rc_x + sgn_e * 0.0315 * c_e
        ez_l = rc_z - sgn_e * 0.0315 * s_e
        bm_cyl(bm, (ex_l, 0.8272, ez_l), 0.0092, 0.0086, 0.0052, axis="Y", segs=14, mat_idx=2)
        bm_beveled_box(bm, (rc_x + sgn_e * 0.0365 * c_e, 0.8235, rc_z - sgn_e * 0.0365 * s_e), (0.0045, 0.0082, 0.0125), rot_euler_gltf=(0, ear_yaw, 0), bevel_w=0.001, segs=1, mat_idx=2)
    # Weathered stamped 16-PSI stainless crown disc with exact planar 0..1 UV mapping!
    rc_crown_faces = bm_cyl(bm, (rc_x, 0.8304, rc_z), 0.0235, 0.0225, 0.0022, axis="Y", segs=24, mat_idx=28)
    for f in rc_crown_faces:
        car_custom_uv_faces.add(f)
        for lp in f.loops:
            v = lp.vert.co
            u = np.clip((v.x - rc_x) / 0.047 + 0.5, 0.0, 1.0)
            w = np.clip((-v.y - rc_z) / 0.047 + 0.5, 0.0, 1.0)
            lp[car_uv].uv = (u, w)

    # Cast-Aluminum Thermostat Water-Neck Outlet Housing + 2 M6 Bolts (clean junction for upper radiator hose!)
    bm_beveled_box(bm, (-0.175, 0.785, -1.430), (0.056, 0.044, 0.034), bevel_w=0.006, segs=1, mat_idx=12)
    bm_cyl(bm, (-0.175, 0.786, -1.452), 0.023, 0.021, 0.024, axis="Z", segs=16, mat_idx=12)
    for th_bx in (-0.198, -0.152):
        bm_cyl(bm, (th_bx, 0.808, -1.430), 0.0062, 0.0062, 0.008, axis="Y", segs=6, mat_idx=2)

    # Organic Curved Braided/Mandrel EPDM Rubber Upper & Lower Radiator Hoses + 3D Stainless Worm-Gear Clamps!
    _add_epdm_hose(
        [(-0.175, 0.786, -1.450), (-0.232, 0.804, -1.555), (-0.222, 0.795, -1.685), (-0.175, 0.790, -1.780)],
        radius=0.0235, segs=12, subdiv=4, mat_idx=27,
        clamps=[(0.08, "worm"), (0.91, "worm")],
    )
    _add_epdm_hose(
        [(+0.26, 0.66, -1.44), (+0.34, 0.66, -1.62), (+0.32, 0.68, -1.78)],
        radius=0.0215, segs=10, subdiv=3, mat_idx=27,
        clamps=[(0.12, "worm"), (0.88, "worm")],
    )
    # Black EPDM Rubber Overflow Siphon Hose cleanly routed from radiator cap brass barb -> steel clips -> overflow cap barb!
    _add_epdm_hose(
        [(+0.044, 0.816, -1.805), (+0.18, 0.812, -1.816), (+0.35, 0.807, -1.810), (+0.465, 0.805, -1.765), (+0.502, 0.804, -1.680)],
        radius=0.0052, segs=8, subdiv=4, mat_idx=27,
        clamps=[(0.04, "spring"), (0.95, "spring")],
    )
    for ov_clx in (+0.18, +0.35):
        bm_beveled_box(bm, (ov_clx, 0.811, -1.815), (0.010, 0.013, 0.015), bevel_w=0.0015, segs=1, mat_idx=6)

    # Two-Piece Finned Cast-Aluminum Alternator with Open Radial Cooling Slots Revealing Bright Copper Stator Windings + Rear Rectifier & B+ Boot!
    alt_x, alt_y, alt_z = +0.34, 0.715, -1.56
    # Front & Rear cast-aluminum clamshell shells separated by an open central radial stator window band!
    bm_cyl(bm, (alt_x - 0.036, alt_y, alt_z), 0.068, 0.065, 0.034, axis="X", segs=20, mat_idx=12)
    bm_cyl(bm, (alt_x + 0.036, alt_y, alt_z), 0.068, 0.065, 0.034, axis="X", segs=20, mat_idx=12)
    # Visible laminated dark-iron stator core & varnished copper magnet-wire coil bundles seen through open radial cooling slots!
    bm_cyl(bm, (alt_x, alt_y, alt_z), 0.058, 0.058, 0.044, axis="X", segs=18, mat_idx=6)
    bm_cyl(bm, (alt_x, alt_y, alt_z), 0.0615, 0.0615, 0.022, axis="X", segs=18, mat_idx=19)
    for wc in range(12):
        wa = 2.0 * math.pi * wc / 12.0
        bm_cyl(bm, (alt_x, alt_y + 0.059 * math.cos(wa), alt_z + 0.059 * math.sin(wa)), 0.0064, 0.0064, 0.042, axis="X", segs=6, mat_idx=19)
    # 12 cast-aluminum outer radial housing ribs bridging front & rear shells with open air gaps revealing the copper stator between every rib!
    for af in range(12):
        fa = 2.0 * math.pi * af / 12.0
        bm_box(bm, (alt_x, alt_y + 0.0675 * math.cos(fa), alt_z + 0.0675 * math.sin(fa)), (0.098, 0.0085, 0.0070), rot_euler_gltf=(fa, 0, 0), mat_idx=12)
        bm_box(bm, (alt_x + 0.053, alt_y + 0.048 * math.cos(fa), alt_z + 0.048 * math.sin(fa)), (0.006, 0.022, 0.005), rot_euler_gltf=(fa, 0, 0), mat_idx=10)
    # Molded rear rectifier cover + B+ positive battery stud with red rubber insulator boot!
    bm_cyl(bm, (alt_x - 0.058, alt_y, alt_z), 0.056, 0.050, 0.018, axis="X", segs=16, mat_idx=26)
    bm_box(bm, (alt_x - 0.056, alt_y + 0.048, alt_z - 0.018), (0.024, 0.022, 0.022), mat_idx=8)
    # 4 cast-aluminum clamshell through-bolt ears + top slotted tensioner bracket
    for ab in range(4):
        ba = ab * (math.pi * 0.5) + 0.40
        bm_cyl(bm, (alt_x, alt_y + 0.072 * math.cos(ba), alt_z + 0.072 * math.sin(ba)), 0.0070, 0.0070, 0.118, axis="X", segs=8, mat_idx=2)
    bm_beveled_box(bm, (alt_x - 0.02, alt_y + 0.078, alt_z + 0.01), (0.088, 0.016, 0.024), bevel_w=0.003, segs=1, mat_idx=6)
    bm_cyl(bm, (alt_x - 0.055, alt_y + 0.078, alt_z + 0.01), 0.008, 0.008, 0.032, axis="Z", segs=6, mat_idx=2)

    def _add_multigroove_pulley(px, py, pz, r_out, width=0.026, n_grooves=6, spoked=False):
        """Revolve a high-contrast 3D multi-grooved serpentine pulley with machined groove crests, spokes & flanged hex bolt!"""
        hw = width * 0.5
        r_flange = r_out + 0.0042
        r_dish = r_out * 0.76
        r_hub = min(0.017, r_out * 0.38)
        # (local_x, radius, mat_idx_to_next) -> bright brushed-alum machined groove crests vs dark anodized troughs/dish!
        prof = [
            (-hw, 0.003, 6),
            (-hw, r_flange, 10),
            (-hw + 0.0026, r_flange, 10),
        ]
        g_span = width - 0.0052
        for gi in range(n_grooves):
            gx0 = -g_span * 0.5 + (gi / float(n_grooves)) * g_span
            gxm = gx0 + (0.5 / float(n_grooves)) * g_span
            gx1 = gx0 + (1.0 / float(n_grooves)) * g_span
            prof.append((gx0, r_out, 10))
            prof.append((gxm, r_out - 0.0038, 6))
            prof.append((gx1, r_out, 10))
        prof.extend([
            (+hw - 0.0026, r_flange, 10),
            (+hw, r_flange, 10),
            (+hw, r_dish, 6),
            (+hw - 0.0105, r_dish * 0.90, 6),
            (+hw - 0.0105, r_hub, 6),
            (+hw - 0.0018, r_hub, 10),
            (+hw - 0.0018, 0.003, 6),
        ])
        segs_p = 20
        rings = []
        for lx, rad, _m in prof:
            rings.append([bm.verts.new(g2b(px + lx, py + rad * math.cos(2 * math.pi * s / segs_p), pz + rad * math.sin(2 * math.pi * s / segs_p))) for s in range(segs_p)])
        for k in range(len(rings) - 1):
            r0, r1 = rings[k], rings[k + 1]
            m_k = prof[k][2]
            for s in range(segs_p):
                s2 = (s + 1) % segs_p
                try:
                    bm.faces.new((r0[s], r0[s2], r1[s2], r1[s])).material_index = m_k
                except ValueError:
                    pass
        try:
            bm.faces.new(list(reversed(rings[0]))).material_index = 6
            bm.faces.new(rings[-1]).material_index = 6
        except ValueError:
            pass
        # Optional 5 machined radial stiffening spokes inside crank & water-pump/PS pulleys!
        if spoked:
            for sp_i in range(5):
                sa = sp_i * (2.0 * math.pi / 5.0) + 0.25
                rm = (r_hub + r_dish) * 0.50
                bm_beveled_box(bm, (px + hw - 0.0055, py + rm * math.cos(sa), pz + rm * math.sin(sa)), (0.0065, r_dish - r_hub, 0.0085), rot_euler_gltf=(sa, 0, 0), bevel_w=0.0015, segs=1, mat_idx=10)
        # Flanged steel washer + prominent 6-sided stainless retaining hex bolt + flange collar!
        bm_cyl(bm, (px + hw - 0.001, py, pz), r_hub * 0.84, r_hub * 0.84, 0.0038, axis="X", segs=16, mat_idx=10)
        bm_cyl(bm, (px + hw + 0.0022, py, pz), min(0.0115, r_hub * 0.68), min(0.0115, r_hub * 0.68), 0.0028, axis="X", segs=16, mat_idx=2)
        bm_cyl(bm, (px + hw + 0.0060, py, pz), min(0.0095, r_hub * 0.55), min(0.0095, r_hub * 0.55), 0.0088, axis="X", segs=6, mat_idx=2)

    # Alternator, Crankshaft Harmonic Balancer, Water-Pump/PS, and Idler/Tensioner 3D Multi-Groove Pulleys!
    _add_multigroove_pulley(+0.415, alt_y, alt_z, 0.032, width=0.025, n_grooves=6, spoked=False)
    _add_multigroove_pulley(+0.415, 0.595, -1.36, 0.058, width=0.028, n_grooves=6, spoked=True)
    _add_multigroove_pulley(+0.415, 0.785, -1.34, 0.045, width=0.026, n_grooves=6, spoked=True)
    _add_multigroove_pulley(+0.415, 0.675, -1.46, 0.025, width=0.024, n_grooves=5, spoked=False)

    # Matte Ribbed Black EPDM Serpentine Belt with Faded White Printed Part-Number Wear (UV-mapped along belt length!)
    belt_ctrl = [
        (alt_y + 0.0335, alt_z),
        (0.8315, -1.34),
        (0.785, -1.2935),
        (0.595, -1.2995),
        (0.5355, -1.36),
        (0.648, -1.46),
        (alt_y - 0.0335, alt_z),
        (alt_y + 0.0335, alt_z),
    ]
    belt_pts_3d = _catmull_rom_chain([(+0.415, by, bz) for by, bz in belt_ctrl], subdiv=4)
    belt_rings = []
    belt_arc = [0.0]
    for bi in range(1, len(belt_pts_3d)):
        belt_arc.append(belt_arc[-1] + (Vector(belt_pts_3d[bi]) - Vector(belt_pts_3d[bi - 1])).length)
    bw_h, bt_h = 0.0102, 0.0028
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
        u0, u1 = belt_arc[bi] / 0.24, belt_arc[bi + 1] / 0.24
        for k in range(4):
            k2 = (k + 1) % 4
            v_lo, v_hi = (0.05, 0.95) if k in (0, 2) else (0.0, 0.22)
            try:
                f = bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
                f.material_index = 30
                car_custom_uv_faces.add(f)
                for lp, uv_b in zip(f.loops, ((u0, v_lo), (u0, v_hi), (u1, v_hi), (u1, v_lo))):
                    lp[car_uv].uv = uv_b
            except ValueError:
                pass

    # 12V Automotive Battery with Ribbed Case, Twin 3-Cell Vent Strips, J-Bolt Hold-Down, Lead Posts, Brass Clamps,
    # Molded Red Positive Rubber Boot + Thick Braided Red/Copper Positive & Black Ground Cables Snaking Into Firewall!
    bat_x, bat_y, bat_z = -0.44, 0.67, -1.58
    bm_beveled_box(bm, (bat_x, bat_y, bat_z), (0.245, 0.215, 0.182), bevel_w=0.010, segs=2, mat_idx=1)
    bm_beveled_box(bm, (bat_x, bat_y + 0.112, bat_z), (0.252, 0.020, 0.188), bevel_w=0.004, segs=1, mat_idx=6)
    # Molded twin 3-cell battery vent cap strips + top yellow/white spec warning sticker
    for row_z in (-0.042, +0.006):
        bm_beveled_box(bm, (bat_x - 0.005, bat_y + 0.125, bat_z + row_z), (0.145, 0.008, 0.028), bevel_w=0.002, segs=1, mat_idx=1)
        for ci in range(3):
            bm_cyl(bm, (bat_x - 0.052 + ci * 0.048, bat_y + 0.130, bat_z + row_z), 0.011, 0.011, 0.005, axis="Y", segs=10, mat_idx=6)
    bm_box(bm, (bat_x + 0.008, bat_y + 0.123, bat_z - 0.072), (0.092, 0.002, 0.032), mat_idx=14)
    # Galvanized steel J-bolt hold-down crossbar + twin threaded J-rods & wing nuts
    bm_beveled_box(bm, (bat_x, bat_y + 0.128, bat_z + 0.018), (0.262, 0.008, 0.022), bevel_w=0.002, segs=1, mat_idx=2)
    for jx_s in (-0.125, +0.125):
        bm_cyl(bm, (bat_x + jx_s, bat_y + 0.055, bat_z + 0.018), 0.0038, 0.0038, 0.165, axis="Y", segs=8, mat_idx=2)
        bm_cyl(bm, (bat_x + jx_s, bat_y + 0.136, bat_z + 0.018), 0.0075, 0.0075, 0.008, axis="Y", segs=6, mat_idx=2)
    # Positive lead terminal post + brass clamp + prominent molded RED rubber positive terminal boot + thick positive cables!
    pos_p = (bat_x + 0.078, bat_y + 0.130, bat_z + 0.052)
    bm_cyl(bm, pos_p, 0.011, 0.0095, 0.026, axis="Y", segs=14, mat_idx=2)
    bm_cyl(bm, (pos_p[0], pos_p[1] - 0.003, pos_p[2]), 0.016, 0.016, 0.012, axis="Y", segs=14, mat_idx=7)
    bm_beveled_box(bm, (pos_p[0] + 0.006, pos_p[1] + 0.006, pos_p[2] + 0.004), (0.054, 0.036, 0.052), bevel_w=0.008, segs=2, mat_idx=8)
    bm_tube_gltf(bm, _catmull_rom_chain([
        (pos_p[0] + 0.022, pos_p[1] + 0.002, pos_p[2] + 0.008),
        (-0.29, 0.80, -1.46),
        (-0.20, 0.77, -1.32),
        (-0.24, 0.78, -1.12),
        (-0.32, 0.77, -0.88),
    ], subdiv=5), 0.0095, segs=10, mat_idx=8)
    # Secondary copper/red starter & fuse-box feeder branch from positive clamp
    bm_tube_gltf(bm, _catmull_rom_chain([
        (pos_p[0] + 0.015, pos_p[1] - 0.002, pos_p[2] + 0.012),
        (-0.38, 0.79, -1.36),
        (-0.46, 0.77, -1.12),
    ], subdiv=4), 0.0072, segs=8, mat_idx=19)
    # Negative lead terminal post + brass clamp + thick braided black ground cables to chassis & engine block!
    neg_p = (bat_x - 0.078, bat_y + 0.130, bat_z + 0.052)
    bm_cyl(bm, neg_p, 0.011, 0.0095, 0.026, axis="Y", segs=14, mat_idx=2)
    bm_cyl(bm, (neg_p[0], neg_p[1] - 0.003, neg_p[2]), 0.016, 0.016, 0.012, axis="Y", segs=14, mat_idx=7)
    bm_tube_gltf(bm, _catmull_rom_chain([
        (neg_p[0] - 0.010, neg_p[1] + 0.002, neg_p[2]),
        (-0.56, 0.79, -1.48),
        (-0.58, 0.76, -1.24),
        (-0.52, 0.75, -0.90),
    ], subdiv=4), 0.0090, segs=10, mat_idx=1)

    # Molded Black Air Filter Box with Steel Spring Clips + Cast-Aluminum MAF Housing + 14-Rib Tangent-Aligned EPDM Accordion Duct!
    bm_beveled_box(bm, (-0.44, 0.725, -1.24), (0.255, 0.185, 0.245), bevel_w=0.014, segs=2, mat_idx=26)
    for cl_z in (-1.31, -1.17):
        bm_box(bm, (-0.310, 0.765, cl_z), (0.008, 0.036, 0.014), mat_idx=2)
    # Cast-aluminum MAF sensor barrel exiting airbox
    bm_cyl(bm, (-0.315, 0.792, -1.215), 0.038, 0.038, 0.046, axis="X", segs=18, mat_idx=12)
    bm_beveled_box(bm, (-0.315, 0.832, -1.215), (0.032, 0.022, 0.026), bevel_w=0.003, segs=1, mat_idx=26)
    intake_ctrl = [(-0.292, 0.794, -1.212), (-0.245, 0.822, -1.160), (-0.195, 0.832, -1.105), (-0.145, 0.820, -1.060)]
    intake_pts = _catmull_rom_chain(intake_ctrl, subdiv=7)
    _add_epdm_hose(intake_ctrl, radius=0.0325, segs=16, subdiv=7, mat_idx=27, clamps=[(0.05, "worm"), (0.94, "worm")])
    # 16 deep, crisp spline-tangent-aligned annular corrugated EPDM accordion pleats!
    n_ip = len(intake_pts)
    for ck in range(16):
        idx_f = 2 + int(round((n_ip - 5) * (ck / 15.0)))
        idx_f = max(1, min(n_ip - 2, idx_f))
        p_prev = Vector(intake_pts[idx_f - 1])
        p_cur = Vector(intake_pts[idx_f])
        p_next = Vector(intake_pts[idx_f + 1])
        dv = (p_next - p_prev).normalized()
        yaw_a = math.atan2(dv.x, dv.z)
        pitch_a = -math.asin(max(-0.99, min(0.99, dv.y)))
        bm_cyl(bm, (p_cur.x, p_cur.y, p_cur.z), 0.0435, 0.0435, 0.0056, axis="Z", segs=12, rot_euler_gltf=(pitch_a, yaw_a, 0.0), mat_idx=27)

    # Weathered Dark Charcoal Acoustic Firewall Insulation Mat + Stamped Emboss Ribs + Rubber Bulkhead Grommets (NO glaring bright white panel!)
    bm_beveled_box(bm, (0.02, 0.68, -0.848), (0.92, 0.34, 0.014), bevel_w=0.005, segs=1, mat_idx=20)
    for hs_x in np.linspace(-0.34, +0.36, 9):
        bm_box(bm, (float(hs_x), 0.68, -0.856), (0.008, 0.29, 0.005), mat_idx=6)
    for wr_x, wr_y in ((-0.28, 0.80), (+0.32, 0.80), (-0.28, 0.56), (+0.32, 0.56)):
        bm_cyl(bm, (wr_x, wr_y, -0.858), 0.014, 0.014, 0.005, axis="Z", segs=12, mat_idx=26)
    # Black rubber wiper-cowl weatherstrip sealing the top of the firewall
    bm_beveled_box(bm, (0.0, 0.865, -0.842), (1.24, 0.022, 0.028), bevel_w=0.006, segs=1, mat_idx=27)

    # Detailed Stamped 3-Bolt Domed Strut Towers + Threaded Central Strut Shaft Nut + Rubber Dust Bellows + Brake-Line/ABS Clips!
    for sx in (-0.56, +0.56):
        sgn_s = 1.0 if sx > 0.0 else -1.0
        # Spot-welded apron flange + tapered stamped steel strut tower dome
        bm_cyl(bm, (sx, 0.736, -1.10), 0.112, 0.106, 0.010, axis="Y", segs=22, mat_idx=6)
        bm_cyl(bm, (sx, 0.790, -1.10), 0.103, 0.085, 0.104, axis="Y", segs=24, mat_idx=6)
        # Raised stamped steel outer top-plate lip ring (hollow dish) + dark stamped inner cup
        segs_st = 22
        r_lo, r_li = 0.085, 0.068
        st_bo, st_to, st_bi, st_ti = [], [], [], []
        for si in range(segs_st):
            th = (2.0 * math.pi * si) / segs_st
            ct, st = math.cos(th), math.sin(th)
            st_bo.append(bm.verts.new(g2b(sx + r_lo * ct, 0.842, -1.10 + r_lo * st)))
            st_to.append(bm.verts.new(g2b(sx + r_lo * ct, 0.852, -1.10 + r_lo * st)))
            st_bi.append(bm.verts.new(g2b(sx + r_li * ct, 0.843, -1.10 + r_li * st)))
            st_ti.append(bm.verts.new(g2b(sx + r_li * ct, 0.852, -1.10 + r_li * st)))
        for si in range(segs_st):
            s2 = (si + 1) % segs_st
            try:
                bm.faces.new((st_bo[si], st_bo[s2], st_to[s2], st_to[si])).material_index = 6
                bm.faces.new((st_to[si], st_to[s2], st_ti[s2], st_ti[si])).material_index = 6
                bm.faces.new((st_ti[si], st_ti[s2], st_bi[s2], st_bi[si])).material_index = 6
            except ValueError:
                pass
        # Domed stamped strut-mount top plate recessed inside outer ring
        bm_cyl(bm, (sx, 0.844, -1.10), 0.069, 0.066, 0.008, axis="Y", segs=22, mat_idx=6)
        # Molded black rubber isolator collar & 3-fold corrugated rubber dust bellows inside central aperture!
        for b_i, (by_b, br_b) in enumerate(((0.847, 0.038), (0.852, 0.032), (0.856, 0.027))):
            bm_cyl(bm, (sx, by_b, -1.10), br_b, br_b * 0.90, 0.0055, axis="Y", segs=18, mat_idx=26)
        # Central thick galvanized strut washer + 19mm flanged hex shaft nut + proud oxidized threaded strut piston tip!
        bm_cyl(bm, (sx, 0.860, -1.10), 0.022, 0.022, 0.004, axis="Y", segs=16, mat_idx=10)
        bm_cyl(bm, (sx, 0.8655, -1.10), 0.0145, 0.0145, 0.003, axis="Y", segs=14, mat_idx=2)
        bm_cyl(bm, (sx, 0.8705, -1.10), 0.0125, 0.0125, 0.0095, axis="Y", segs=6, mat_idx=2)
        bm_cyl(bm, (sx, 0.8785, -1.10), 0.0068, 0.0065, 0.0085, axis="Y", segs=10, mat_idx=22)
        # 3 stamped top-mount studs with steel washers, flanged stainless hex lock nuts & proud oxidized thread tips!
        for sn in range(3):
            sa = sn * (2.0 * math.pi / 3.0) + 0.45
            nx_s = sx + 0.055 * math.cos(sa)
            nz_s = -1.10 + 0.055 * math.sin(sa)
            bm_cyl(bm, (nx_s, 0.850, nz_s), 0.0115, 0.0115, 0.0032, axis="Y", segs=12, mat_idx=10)
            bm_cyl(bm, (nx_s, 0.8555, nz_s), 0.0082, 0.0082, 0.0085, axis="Y", segs=6, mat_idx=2)
            bm_cyl(bm, (nx_s, 0.8620, nz_s), 0.0046, 0.0046, 0.0065, axis="Y", segs=8, mat_idx=22)
        # Realistic brake-line & ABS wheel-speed sensor harness clips bolted along strut tower shoulder!
        abs_pts = _catmull_rom_chain([
            (sx + sgn_s * 0.068, 0.775, -0.96),
            (sx + sgn_s * 0.095, 0.805, -1.06),
            (sx + sgn_s * 0.092, 0.802, -1.16),
            (sx + sgn_s * 0.064, 0.745, -1.24),
        ], subdiv=4)
        bm_tube_gltf(bm, abs_pts, 0.0058, segs=8, mat_idx=26)  # ABS wheel-speed harness loom
        brk_pts = [(p[0] - sgn_s * 0.011, p[1] + 0.004, p[2]) for p in abs_pts]
        bm_tube_gltf(bm, brk_pts, 0.0030, segs=8, mat_idx=10)  # curved steel brake hardline
        for cl_z in (-1.04, -1.16):
            bm_beveled_box(bm, (sx + sgn_s * 0.088, 0.806, cl_z), (0.022, 0.012, 0.014), bevel_w=0.002, segs=1, mat_idx=6)
            bm_cyl(bm, (sx + sgn_s * 0.080, 0.814, cl_z), 0.0052, 0.0052, 0.006, axis="Y", segs=6, mat_idx=2)

    bm_cyl(bm, (+0.42, 0.77, -0.92), 0.105, 0.105, 0.075, axis="Z", segs=22, mat_idx=6)
    bm_cyl(bm, (+0.42, 0.77, -1.02), 0.028, 0.028, 0.11, axis="Z", segs=16, mat_idx=12)
    bm_beveled_box(bm, (+0.42, 0.84, -1.00), (0.068, 0.055, 0.088), bevel_w=0.010, segs=2, mat_idx=17)
    bm_cyl(bm, (+0.42, 0.872, -1.00), 0.019, 0.019, 0.012, axis="Y", segs=14, mat_idx=26)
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

    # SCULPTED TRANSLUCENT YELLOWED-POLYETHYLENE COOLANT OVERFLOW TANK (HORIZONTAL EMERALD LEVEL UV!) + STEEL BRACKET & BOLTS + KNURLED BLUE CAP!
    ov_pre_faces = set(bm.faces)
    ov_bm = bmesh.new()
    bm_beveled_box(ov_bm, (+0.52, 0.685, -1.68), (0.115, 0.155, 0.125), bevel_w=0.026, segs=2, mat_idx=17)
    bm_cyl(ov_bm, (+0.52, 0.768, -1.68), 0.027, 0.023, 0.028, axis="Y", segs=16, mat_idx=17)
    _merge_subsurf_bmesh(bm, ov_bm, levels=1)
    for rb_ang in (-0.4, +0.4, 2.74, 3.54):
        bm_box(bm, (+0.52 + 0.056 * math.cos(rb_ang), 0.685, -1.68 + 0.060 * math.sin(rb_ang)), (0.006, 0.095, 0.006), mat_idx=17)
    # Assign exact cylindrical vertical-height UVs so the faint emerald coolant level sits dead-level horizontally inside the bottle!
    for f in (set(bm.faces) - ov_pre_faces):
        car_custom_uv_faces.add(f)
        for lp in f.loops:
            v = lp.vert.co  # Blender: x=gx, y=-gz, z=gy
            u_ov = (math.atan2(-v.y - (-1.68), v.x - 0.52) / (2.0 * math.pi)) % 1.0
            v_ov = np.clip((v.z - 0.608) / 0.162, 0.0, 1.0)
            lp[car_uv].uv = (u_ov, v_ov)
    # Stamped dark-steel wrap-around mounting bracket strap + side mounting flange & 2 stainless M6 apron bolts!
    bm_beveled_box(bm, (+0.52, 0.695, -1.68), (0.125, 0.020, 0.133), bevel_w=0.003, segs=1, mat_idx=6)
    bm_beveled_box(bm, (+0.588, 0.695, -1.68), (0.024, 0.022, 0.154), bevel_w=0.003, segs=1, mat_idx=6)
    for ov_bz in (-1.735, -1.625):
        bm_cyl(bm, (+0.594, 0.708, ov_bz), 0.0095, 0.0095, 0.0025, axis="Y", segs=12, mat_idx=10)
        bm_cyl(bm, (+0.594, 0.712, ov_bz), 0.0062, 0.0062, 0.007, axis="Y", segs=6, mat_idx=2)
    # Ridged/knurled weathered translucent-blue automotive coolant cap (mat_idx=29!) + 24 crisp vertical grip ribs + siphon barb!
    bm_cyl(bm, (+0.52, 0.779, -1.68), 0.0268, 0.0262, 0.0042, axis="Y", segs=24, mat_idx=29)
    bm_cyl(bm, (+0.52, 0.789, -1.68), 0.0252, 0.0244, 0.0175, axis="Y", segs=24, mat_idx=29)
    bm_cyl(bm, (+0.52, 0.7985, -1.68), 0.0228, 0.0205, 0.0038, axis="Y", segs=22, mat_idx=29)
    bm_cyl(bm, (+0.52, 0.8005, -1.68), 0.0145, 0.0145, 0.0020, axis="Y", segs=18, mat_idx=29)
    for kn_c in range(24):
        th_c = 2.0 * math.pi * kn_c / 24.0
        bm_box(bm, (+0.52 + 0.0253 * math.cos(th_c), 0.789, -1.68 + 0.0253 * math.sin(th_c)), (0.0020, 0.0155, 0.0024), rot_euler_gltf=(0, -th_c, 0), mat_idx=29)
    bm_cyl(bm, (+0.52, 0.803, -1.68), 0.0064, 0.0056, 0.010, axis="Y", segs=12, mat_idx=26)
    bm_cyl(bm, (+0.508, 0.804, -1.68), 0.0050, 0.0050, 0.016, axis="X", segs=10, mat_idx=26)
    # Subtle dark-steel oil dipstick guide tube & small recessed pull ring tucked low beside block (ZERO flat yellow circle on valve cover!)
    bm_tube_gltf(bm, [(+0.25, 0.56, -1.50), (+0.27, 0.72, -1.495), (+0.28, 0.785, -1.485)], 0.0042, segs=8, mat_idx=6)
    ds_ring = [(+0.28 + 0.010 * math.cos(2 * math.pi * k / 12), 0.800 + 0.010 * math.sin(2 * math.pi * k / 12), -1.485) for k in range(13)]
    bm_tube_gltf(bm, ds_ring, 0.0022, segs=6, mat_idx=6)

    # Corrugated Black Split-Loom Wiring Harnesses (3D annular corrugation ribs + connectors!) & Aluminum A/C Hardlines!
    def _add_corrugated_loom(ctrl_pts, radius=0.011, n_ribs=26, mat_idx=26):
        smooth_pts = _catmull_rom_chain(ctrl_pts, subdiv=5)
        bm_tube_gltf(bm, smooth_pts, radius, segs=10, mat_idx=mat_idx)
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
    bm_cyl(bm, (+0.60, 0.794, -1.42), 0.008, 0.008, 0.016, axis="Y", segs=12, mat_idx=29)
    # 1. Right fender apron corrugated split-loom wiring harness + weatherpack connector
    _add_corrugated_loom([(+0.55, 0.75, -0.92), (+0.57, 0.76, -1.26), (+0.56, 0.74, -1.56), (+0.48, 0.74, -1.82)], radius=0.0105, n_ribs=22, mat_idx=26)
    bm_beveled_box(bm, (+0.57, 0.765, -1.26), (0.026, 0.024, 0.040), bevel_w=0.004, segs=1, mat_idx=6)
    # 2. Left fender apron corrugated split-loom wiring harness from battery & relay box to headlamps
    _add_corrugated_loom([(-0.58, 0.76, -0.96), (-0.58, 0.76, -1.42), (-0.54, 0.74, -1.80)], radius=0.0115, n_ribs=20, mat_idx=26)
    # 3. Main upper firewall & injector corrugated split-loom harness across rear of engine bay + molded mounting clips!
    _add_corrugated_loom([(-0.46, 0.80, -0.88), (-0.18, 0.81, -0.92), (+0.12, 0.81, -0.94), (+0.42, 0.79, -0.90)], radius=0.0110, n_ribs=24, mat_idx=26)
    _add_corrugated_loom([(-0.22, 0.80, -0.92), (-0.16, 0.81, -1.08), (-0.08, 0.82, -1.20)], radius=0.0090, n_ribs=10, mat_idx=26)
    for clip_x, clip_z in ((-0.36, -0.89), (-0.06, -0.93), (+0.26, -0.92)):
        bm_beveled_box(bm, (clip_x, 0.812, clip_z), (0.018, 0.024, 0.022), bevel_w=0.002, segs=1, mat_idx=6)

    # 4. DENSE REALISTIC ENGINE-BAY MICRO-CLUTTER: EPDM Vacuum/Heater Hoses + Constant-Tension Spring Clamps + Fuse Box!
    # A. Brake booster vacuum hose with inline check valve + PCV breather hoses with stainless spring clamps
    _add_epdm_hose([(+0.38, 0.81, -0.96), (+0.30, 0.84, -1.01), (+0.18, 0.83, -1.04)], radius=0.0085, segs=8, subdiv=3, mat_idx=27, clamps=[(0.12, "spring"), (0.88, "spring")])
    bm_cyl(bm, (+0.31, 0.84, -1.005), 0.0115, 0.0115, 0.026, axis="X", segs=10, mat_idx=15)  # inline white check valve
    _add_epdm_hose([(-0.04, 0.845, -1.27), (-0.06, 0.875, -1.16), (-0.08, 0.84, -1.07)], radius=0.0078, segs=8, subdiv=3, mat_idx=27, clamps=[(0.14, "spring"), (0.86, "spring")])
    _add_epdm_hose([(+0.22, 0.852, -1.27), (+0.28, 0.850, -1.18), (+0.24, 0.835, -1.08)], radius=0.0064, segs=8, subdiv=3, mat_idx=27, clamps=[(0.15, "spring"), (0.85, "spring")])
    # B. Dual heater-core braided EPDM rubber coolant hoses looping from firewall bulkhead into rear of engine block + stainless spring clamps!
    for hc_off in (-0.045, +0.045):
        _add_epdm_hose(
            [(-0.18 + hc_off, 0.72, -0.84), (-0.16 + hc_off, 0.75, -0.96), (-0.14 + hc_off, 0.76, -1.12)],
            radius=0.0135, segs=10, subdiv=3, mat_idx=27,
            clamps=[(0.12, "spring"), (0.86, "spring")],
        )
    # C. Muted oil-stained multi-color wire harness leads tucked tightly along taped loom near alternator & left fender!
    bm_tube_gltf(bm, _catmull_rom_chain([(+0.38, 0.75, -1.52), (+0.48, 0.75, -1.48), (+0.56, 0.75, -1.40)], subdiv=3), 0.0030, segs=6, mat_idx=8)
    bm_tube_gltf(bm, _catmull_rom_chain([(+0.37, 0.74, -1.53), (+0.47, 0.745, -1.47), (+0.56, 0.745, -1.38)], subdiv=3), 0.0028, segs=6, mat_idx=23)
    bm_tube_gltf(bm, _catmull_rom_chain([(-0.46, 0.73, -1.46), (-0.54, 0.74, -1.38), (-0.58, 0.75, -1.26)], subdiv=3), 0.0030, segs=6, mat_idx=24)
    bm_tube_gltf(bm, _catmull_rom_chain([(-0.45, 0.73, -1.47), (-0.53, 0.74, -1.36), (-0.57, 0.75, -1.24)], subdiv=3), 0.0028, segs=6, mat_idx=25)
    # D. Windshield washer fluid tubing routing from blue-capped overflow/washer tank up along right fender cowl!
    _add_epdm_hose([(+0.53, 0.79, -1.66), (+0.61, 0.795, -1.48), (+0.62, 0.81, -1.18), (+0.58, 0.83, -0.88)], radius=0.0038, segs=8, subdiv=4, mat_idx=27)
    # E. Under-hood black molded fuse & relay box beside left fender apron with embossed lid & clipped side harness!
    bm_beveled_box(bm, (-0.52, 0.73, -1.04), (0.145, 0.092, 0.115), bevel_w=0.008, segs=2, mat_idx=26)
    bm_beveled_box(bm, (-0.52, 0.778, -1.04), (0.150, 0.014, 0.120), bevel_w=0.004, segs=1, mat_idx=6)
    bm_beveled_box(bm, (-0.52, 0.786, -1.04), (0.110, 0.004, 0.075), bevel_w=0.002, segs=1, mat_idx=26)

    # Box-project all non-custom faces while preserving exact UVs on headlights, EPDM hoses, rad cap, overflow bottle & serpentine belt!
    for f in bm.faces:
        if f not in car_custom_uv_faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            if f.material_index == 16:
                scale_c = 1.6
            elif f.material_index == 12:
                scale_c = 2.8
            elif f.material_index in (6, 20, 26, 31):
                scale_c = 2.4
            elif f.material_index == 29:
                scale_c = 6.5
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
         mats["wire_yellow"], mats["wire_blue"], mats["wire_green"],
         mats["molded_nylon"], mats["epdm_hose"], mats["rad_cap_16psi"],
         mats["coolant_cap_blue"], mats["serpentine_belt"], mats["car_hood_under"]],
        loc_gltf=(-1.85, 0.0, 0.35),
        smooth_angle=48.0,
        custom_uv=True,
    )
    obj.rotation_euler = (0.0, 0.0, math.radians(-16.0))
    return obj


# ---------------------------------------------------------------------------
# 4. Rich Garage Dressing: Slotted Steel Shelving, Red Rolling Tool Chest (Ajar Drawer!), Billet Bars
# ---------------------------------------------------------------------------
# ---- Corrugated kraft board: the sample's shipping box and the knocked-down cartons on the shelving ----
KRAFT_TILE = 0.25               # meters covered by one repeat of the tiled kraft texture
FLUTE_PITCH = KRAFT_TILE / 31   # C flute, about 8 mm: a whole number of flutes per tile
EDGE_TILE = 4 * FLUTE_PITCH     # the cut-edge texture holds four flutes
BOARD_T = 0.004                 # single-wall C flute board
SHIP_BOX = (0.305, 0.254, 0.152)  # 12 x 10 x 6 in regular slotted carton, outside size
SHIP_BOX_ROOT = (0.88, 0.90, -2.45)
# Shipping box parts the story shows, hides or moves: kept out of the AO and GI bakes so no baked shadow stays behind
SHIP_BOX_TRANSIENT = ["prop_ship_box", "prop_flat_ship_box", "flap_end_a", "flap_end_b", "flap_long_a", "flap_long_b",
                      "tape_strip", "foam_insert", "card", "label", "tape_gun"]
# The ThermoLock-82's top silhouette in its own frame (x along the bore, z across), sampled every 6.8 mm from
# assets/thermolock82.glb as (x, z min, z max); the foam's die-cut pocket follows it with 3 mm clearance
TL82_TOP = [(-0.1256, -0.017, 0.0171), (-0.1188, -0.017, 0.0171), (-0.112, -0.0175, 0.0177), (-0.1052, -0.0181, 0.0177),
            (-0.0984, -0.0225, 0.0221), (-0.078, -0.0225, 0.0221), (-0.0712, -0.0291, 0.0292), (-0.0576, -0.0291, 0.0292),
            (-0.0508, -0.0434, 0.0435), (-0.044, -0.0439, 0.0524), (-0.0372, -0.0494, 0.1013), (-0.0032, -0.0494, 0.1013),
            (0.0036, -0.0494, 0.0524), (0.0104, -0.0494, 0.0496), (0.024, -0.0494, 0.0496), (0.0308, -0.0505, 0.0507),
            (0.0376, -0.0593, 0.0595), (0.0648, -0.0593, 0.0595), (0.0716, -0.0571, 0.0573), (0.0784, -0.0549, 0.0551),
            (0.0852, -0.0439, 0.0441), (0.0988, -0.0439, 0.0441), (0.1056, -0.0357, 0.0358), (0.1124, -0.0203, 0.0199),
            (0.126, -0.0203, 0.0199), (0.1328, -0.0225, 0.0226), (0.1464, -0.023, 0.0226)]
TL82_HALF_BIN = 0.0034
TL82_BOTTOM = -0.052            # the valve's lowest point below its origin
_G2B = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))  # g2b as a matrix: (x, y, z) -> (x, -z, y)


def _gltf_rot(axis, deg):
    """A glTF-space rotation about axis "X", "Y" or "Z", as a Blender-space 3x3 matrix."""
    return _G2B @ Matrix.Rotation(math.radians(deg), 3, axis) @ _G2B.transposed()


def _aniso_noise(h, w, fy, fx, seed):
    """Tileable value noise with fy x fx cells over an h x w image (rows, columns), smoothstep-interpolated."""
    g = np.random.default_rng(seed).random((fy, fx), dtype=np.float32)
    ys = np.arange(h, dtype=np.float32) * fy / h
    xs = np.arange(w, dtype=np.float32) * fx / w
    y0, x0 = ys.astype(int), xs.astype(int)
    ty, tx = (ys - y0)[:, None], (xs - x0)[None, :]
    ty, tx = ty * ty * (3 - 2 * ty), tx * tx * (3 - 2 * tx)
    y1, x1 = (y0 + 1) % fy, (x0 + 1) % fx
    top = g[y0][:, x0] * (1 - tx) + g[y0][:, x1] * tx
    bot = g[y1][:, x0] * (1 - tx) + g[y1][:, x1] * tx
    return top * (1 - ty) + bot * ty


def _kraft_maps(h, w, span_u, span_v, seed):
    """Unbleached kraft liner over a span_u x span_v meter patch (h x w px): sRGB albedo, ORM, height, mottle.
    Feature sizes are set in meters, so the printed wall and the tiled board read as the same paper."""
    def n(cu, cv, s):  # cells per meter along u (columns) and v (rows)
        return _aniso_noise(h, w, max(1, round(cv * span_v)), max(1, round(cu * span_u)), seed + s)
    mottle = 0.6 * n(10, 10, 1) + 0.4 * n(36, 36, 2)
    fiber = 0.5 * n(220, 700, 3) + 0.5 * n(600, 1600, 4)  # short fibers, slightly aligned across the flutes
    speck = np.clip((n(1400, 1400, 5) - 0.86) * 9.0, 0.0, 1.0)
    scuff = np.clip((n(12, 12, 6) - 0.68) * 5.0, 0.0, 1.0) * (0.5 + 0.5 * n(60, 240, 7))
    u = np.arange(w, dtype=np.float32)[None, :] * span_u / w
    flute = (0.5 + 0.5 * np.cos(2.0 * math.pi * u / FLUTE_PITCH)) * np.ones((h, 1), np.float32)
    v = 1.0 + 0.10 * (mottle - 0.5) + 0.04 * (fiber - 0.5) - 0.004 * flute - 0.05 * scuff - 0.28 * speck
    # Color matched to Poly Haven's photo-scanned cardboard_box_01 (median face albedo about sRGB 0.65, 0.56, 0.38)
    base = np.stack([0.67 * v, 0.565 * v * (1.0 + 0.03 * (mottle - 0.5)), 0.385 * v], axis=-1)
    orm = np.stack([1.0 - 0.015 * flute, np.clip(0.88 + 0.05 * (fiber - 0.5) - 0.04 * scuff, 0.76, 0.95), np.zeros_like(v)], axis=-1)
    height = 0.03 * flute + 0.25 * fiber + 0.72 * mottle
    return base.astype(np.float32), orm.astype(np.float32), height.astype(np.float32), mottle


def _kraft_panel(bm, uvl, o, eu, ev, a, b, t, nu=1, nv=1, disp=None, mats=(0, 0, 2), printed=False, crush=0.0, seed=0):
    """One corrugated board panel. o is a corner, eu x ev the outer normal, a x b the size, t the thickness, and the
    flutes run along ev. mats = (outer face, inner face, cut edges). A printed outer face maps the print 0..1 over the
    panel; other faces tile the kraft texture in meters. disp(s, r) bows the panel along its normal (s, r in 0..1) and
    crush dents each corner by up to that many meters."""
    o, eu, ev = Vector(o), Vector(eu).normalized(), Vector(ev).normalized()
    nrm = eu.cross(ev)
    rnd = np.random.default_rng(seed)
    dent = {c: crush * float(rnd.random()) for c in ((0, 0), (nu, 0), (0, nv), (nu, nv))}
    off = rnd.random(4) * KRAFT_TILE
    layers = []
    for w in (0.0, t):
        g = {}
        for i in range(nu + 1):
            for j in range(nv + 1):
                u, v, ww = a * i / nu, b * j / nv, w
                c = dent.get((i, j), 0.0)
                if c:  # a crushed corner: pulled in and squeezed thinner
                    u += c if i == 0 else -c
                    v += c if j == 0 else -c
                    ww = t * 0.5 + (w - t * 0.5) * 0.4
                p = o + eu * u + ev * v + nrm * ((disp(i / nu, j / nv) if disp else 0.0) + ww)
                g[i, j] = (bm.verts.new(g2b(p.x, p.y, p.z)), u, v)
        layers.append(g)
    bot, top = layers

    def face(vs, mat, uvs):
        f = bm.faces.new(vs)
        f.material_index = mat
        for lp, uv in zip(f.loops, uvs):
            lp[uvl].uv = uv

    for i in range(nu):
        for j in range(nv):
            ids = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
            if printed:
                uvs = [(top[k][1] / a, top[k][2] / b) for k in ids]
            else:
                uvs = [((top[k][1] + off[0]) / KRAFT_TILE, (top[k][2] + off[1]) / KRAFT_TILE) for k in ids]
            face([top[k][0] for k in ids], mats[0], uvs)
            rid = ids[::-1]
            face([bot[k][0] for k in rid], mats[1], [((bot[k][1] + off[2]) / KRAFT_TILE, (bot[k][2] + off[3]) / KRAFT_TILE) for k in rid])
    # Cut edges: across the flutes they show the fluting, along the flutes a straight slice of liner and medium
    ring = [(i, 0) for i in range(nu)] + [(nu, j) for j in range(nv)] + [(i, nv) for i in range(nu, 0, -1)] + [(0, j) for j in range(nv, 0, -1)]
    for k, p in enumerate(ring):
        q = ring[(k + 1) % len(ring)]
        if p[1] == q[1]:
            s0, s1 = top[p][1], top[q][1]
            ua = (s0 / EDGE_TILE) % 1.0
            ub = ua + (s1 - s0) / EDGE_TILE
        else:
            ua, ub = 0.11, 0.11 + 0.002
        face((bot[p][0], bot[q][0], top[q][0], top[p][0]), mats[2], ((ua, 0.0), (ub, 0.0), (ub, 1.0), (ua, 1.0)))


def _flat_carton_bm(L, W, H, seed=0, printed=True):
    """A knocked-down regular slotted carton lying flat, centered on x and z and resting on y = 0: two layers, each a
    long and a short side panel with their flaps, slots between the flaps, crease gaps at the scores. The flaps spring
    up a little at their creases, the panels dome slightly, the corners are worn, and the whole carton curls up toward
    its ends the way a stored knocked-down box does. The top layer's long panel carries the maker's print.
    Materials: 0 kraft, 1 printed kraft, 2 cut edges."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    t, gap, slot = BOARD_T, 0.0015, 0.003
    X, Z = L + W + slot, H + W
    dome = lambda s, r: 0.0010 * math.sin(math.pi * s) * math.sin(math.pi * r)
    for layer in range(2):
        y = layer * t
        x0 = -X / 2
        widths = (L, W) if layer else (W, L)
        for k, wd in enumerate(widths):
            sd = seed * 10 + layer * 4 + k
            pr = printed and layer == 1 and wd == L
            # Body panel, then the two flaps beyond its scores; ev runs -z so the flutes run across the scores
            _kraft_panel(bm, uvl, (x0, y, H / 2 - gap), (1, 0, 0), (0, 0, -1), wd, H - 2 * gap, t, 6, 4, dome,
                         mats=(1 if pr else 0, 0, 2), printed=pr, crush=0.003, seed=sd)
            hump = lambda s, r: 0.0018 * math.sin(math.pi * min(r / 0.45, 1.0))
            _kraft_panel(bm, uvl, (x0 + slot / 2, y, H / 2 + W / 2), (1, 0, 0), (0, 0, -1), wd - slot, W / 2 - gap, t, 4, 4,
                         lambda s, r: hump(s, 1.0 - r), crush=0.004, seed=sd + 100)
            _kraft_panel(bm, uvl, (x0 + slot / 2, y, -H / 2 - gap), (1, 0, 0), (0, 0, -1), wd - slot, W / 2 - gap, t, 4, 4,
                         hump, crush=0.004, seed=sd + 200)
            x0 += wd + slot
    # The stack's curl: lowest in the middle, ends lifted a few millimeters
    for v in bm.verts:
        gx, gz = v.co.x / (X / 2), -v.co.y / (Z / 2)
        v.co.z += 0.0035 * (0.6 * gx ** 4 + 0.4 * gz * gz) + 0.0006 * math.sin(7.0 * gx + seed)
    return bm


def _empty(name, parent, loc, rot=None):
    """An empty at glTF loc (in its parent's space) with an optional Blender-space 3x3 rotation."""
    e = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(e)
    e.empty_display_size = 0.03
    if parent is not None:
        e.parent = parent
        e.matrix_parent_inverse.identity()
    e.matrix_basis = Matrix.Translation(g2b(*loc)) @ (rot.to_4x4() if rot is not None else Matrix.Identity(4))
    return e


def _child(obj, parent, rot=None):
    """Parent obj under parent without moving its glTF location (now read in the parent's space)."""
    obj.parent = parent
    obj.matrix_parent_inverse.identity()
    if rot is not None:
        obj.matrix_basis = Matrix.Translation(obj.location) @ rot.to_4x4()
    return obj


def _sheet_slab(bm, uvl, sx, sz, t, mat=0, rect=(0.0, 0.0, 1.0, 1.0)):
    """A thin sheet (card, label) lying on y = 0..t, centered on x and z, its top face mapped 0..1 with the art's top
    edge toward -z; the other faces sample the art's blank corner."""
    xs, zs = (-sx / 2, sx / 2), (-sz / 2, sz / 2)
    vb = {(i, j): bm.verts.new(g2b(xs[i], 0.0, zs[j])) for i in (0, 1) for j in (0, 1)}
    vt = {(i, j): bm.verts.new(g2b(xs[i], t, zs[j])) for i in (0, 1) for j in (0, 1)}
    u0, v0, u1, v1 = rect
    blank = (u0 + 0.015 * (u1 - u0), v0 + 0.015 * (v1 - v0))
    faces = [([vt[0, 1], vt[1, 1], vt[1, 0], vt[0, 0]], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]),
             ([vb[0, 0], vb[1, 0], vb[1, 1], vb[0, 1]], None)]
    for a, b in (((0, 0), (1, 0)), ((1, 0), (1, 1)), ((1, 1), (0, 1)), ((0, 1), (0, 0))):
        faces.append(([vb[a], vb[b], vt[b], vt[a]], None))
    for vs, uvs in faces:
        f = bm.faces.new(vs)
        f.material_index = mat
        for k, lp in enumerate(f.loops):
            lp[uvl].uv = uvs[k] if uvs else blank


def _prism_with_holes(bm, loops, y0, y1, mat=0):
    """Extrude a 2D outline (glTF x, z) with holes from y0 to y1: loops[0] is the outline, the rest are holes."""
    from mathutils.geometry import tessellate_polygon
    tris = tessellate_polygon([[Vector((x, z, 0.0)) for x, z in lp] for lp in loops])
    flat = [p for lp in loops for p in lp]
    vb = [bm.verts.new(g2b(x, y0, z)) for x, z in flat]
    vt = [bm.verts.new(g2b(x, y1, z)) for x, z in flat]
    for a, b, c in tris:
        bm.faces.new((vt[a], vt[b], vt[c])).material_index = mat
        bm.faces.new((vb[c], vb[b], vb[a])).material_index = mat
    k = 0
    for lp in loops:
        for i in range(len(lp)):
            j = (i + 1) % len(lp)
            bm.faces.new((vb[k + i], vb[k + j], vt[k + j], vt[k + i])).material_index = mat
        k += len(lp)


def _sheet_mat(name, art, rough):
    """A printed paper material from tools/label_art art (embedded as its WebP)."""
    img = _load_label_art(art, embed_as=name + "_albedo")
    orm = np.stack([np.ones((64, 64)), np.full((64, 64), rough), np.zeros((64, 64))], axis=-1).astype(np.float32)
    return make_pbr_mat(name, img, orm, _height_to_normal(_fbm(64, [4, 12], 307), 0.3), normal_strength=0.1)


def _moved(bm, start, rot=None, offset=(0.0, 0.0, 0.0)):
    """Rotate (Blender 3x3) and then shift (glTF) the verts added to bm since index start."""
    bm.verts.ensure_lookup_table()
    off = Vector(g2b(*offset))
    for v in bm.verts[start:]:
        v.co = (rot @ v.co if rot is not None else v.co) + off


def _bills_paper_mat(name="Mat_Bench_Bills"):
    """Warm off-white cotton-bond paper material for the PAST DUE utility envelopes (toned paper grain, matte finish)."""
    raw = _load_label_art("bench_bills")  # loaded without embed_as so toned paper texture exports cleanly
    bh, bw = raw.shape[0], raw.shape[1]
    # Procedural paper fiber grain + gentle age-yellowing edge patina while keeping red PAST DUE ink crisp
    g_lo = _fbm(128, [6, 18, 48], 313)
    # Resize 128x128 fiber noise cleanly to match bill atlas aspect
    yy = np.linspace(0, 127, bh).astype(np.int32)
    xx = np.linspace(0, 127, bw).astype(np.int32)
    grain = g_lo[yy[:, None], xx[None, :]]
    # Detect bright paper background vs printed ink so red stamp & dark text stay sharp while paper warms to cream-ivory
    paper_mask = np.clip((raw.min(axis=-1) - 0.55) / 0.35, 0.0, 1.0)
    warm_paper = np.array([0.84, 0.79, 0.70], dtype=np.float32) * (0.94 + 0.11 * grain[..., None])
    tinted = raw * (1.0 - 0.85 * paper_mask[..., None]) + (raw * warm_paper) * (0.85 * paper_mask[..., None])
    # Subtle warm overall ink-on-bond attenuation so envelopes never glow bright white under the bench lamp
    tinted = np.clip(tinted * np.array([0.96, 0.93, 0.87], dtype=np.float32), 0.02, 0.88)
    orm = np.stack([
        np.clip(0.88 + 0.10 * g_lo, 0.76, 1.0),
        np.clip(0.87 + 0.07 * (1.0 - g_lo), 0.82, 0.95),
        np.zeros((128, 128), dtype=np.float32),
    ], axis=-1).astype(np.float32)
    return make_pbr_mat(name, tinted, orm, _height_to_normal(g_lo, 0.65), normal_strength=0.22)


def build_story_props(mats):
    """Look-at props for epi-story: unopened bills on the bench's right end and the October calendar near the phone.
    Both are top-level nodes that move with the bench group in garage_world.js."""
    out = []
    # Three #10 window envelopes, the power bill on top with its PAST DUE stamp, squared up loosely
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    for k, (dx, dz, yaw) in enumerate(((0.004, -0.003, 2.0), (-0.006, 0.004, -4.0), (0.0, 0.0, 0.0))):
        start = len(bm.verts)
        _sheet_slab(bm, uvl, 0.241, 0.105, 0.0011, rect=(0.0, 1.0 - (k + 1) / 3.0, 1.0, 1.0 - k / 3.0))
        _moved(bm, start, _gltf_rot("Y", yaw), (dx, 0.0012 * (2 - k), dz))
    bills = finish_obj("bench_bills", bm, [_bills_paper_mat("Mat_Bench_Bills")],
                       loc_gltf=(1.135, 0.9002, -2.445), custom_uv=True, smooth_angle=None)
    bills.rotation_euler = (0.0, 0.0, math.radians(-92.0))  # the stamped end toward the bench front
    out.append(bills)
    # Parts-store wall calendar on a nail, October up, on the bare brick left of the torque chart (it moves with the
    # bench group, like the chart); the phone's other side has no room before the pegboard
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    _sheet_slab(bm, uvl, 0.20, 0.32, 0.003)
    _moved(bm, 0, _gltf_rot("X", 90.0), (0.0, -0.16 - 0.006, 0.0))
    bm_cyl(bm, (0.0, -0.006, 0.0), 0.0016, 0.0016, 0.012, axis="Z", segs=8, mat_idx=1)
    out.append(finish_obj("wall_calendar", bm, [_sheet_mat("Mat_Wall_Calendar", "wall_calendar", 0.75), mats["dark_iron"]],
                          loc_gltf=(-1.83, 1.795, -3.1165), custom_uv=True, smooth_angle=None))
    return out


def _family_photo_bm():
    """A 5 x 7 snapshot in a dark wood frame with an easel back, standing and leaning back 12 degrees; origin at the
    bottom front center. Materials: 0 frame, 1 photo, 2 backing."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    W, H, b, d = 0.201, 0.154, 0.018, 0.014
    for cx, cy, sx, sy in ((0, b / 2, W, b), (0, H - b / 2, W, b), (-W / 2 + b / 2, H / 2, b, H - 2 * b), (W / 2 - b / 2, H / 2, b, H - 2 * b)):
        bm_box(bm, (cx, cy, 0.0), (sx, sy, d), mat_idx=0)
    uv_box_project(bm, scale=6.0)
    start = len(bm.verts)
    _sheet_slab(bm, uvl, W - 2 * b + 0.004, H - 2 * b + 0.004, 0.001, mat=1)
    _moved(bm, start, _gltf_rot("X", 90.0), (0.0, H / 2, -0.002))
    bm_box(bm, (0.0, H / 2, -d / 2 + 0.0015), (W - 0.004, H - 0.004, 0.003), mat_idx=2)
    bm_box(bm, (0.0, H * 0.42, -0.045), (0.03, H * 0.80, 0.003), rot_euler_gltf=(math.radians(-24), 0, 0), mat_idx=2)
    rot = _gltf_rot("X", -12.0)
    for v in bm.verts:
        v.co = rot @ v.co
    return bm


def build_ship_box(mats):
    """The sample's 12 x 10 x 6 in shipping box on the bench, open, with what goes in it laid out beside it.

    Node contract for game.html and epi-assembly (glTF Y-up; box space is box_root's frame, origin at the box's
    bottom center, +x along its length, +z toward the bench front):
      box_root                      the box's spot on the bench (garage_world.js LAYOUT moves it with the bench)
        prop_ship_box               body: four walls and the closed bottom (material 0 is the kraft)
        prop_ship_lid               identity group of the four top flaps (game.html hides it once the box is sealed)
          flap_end_a, flap_end_b    +x and -x end flaps: origin on the crease, close by extras.closedDeg about local z
          flap_long_a, flap_long_b  +z and -z long flaps: origin on the crease, close by extras.closedDeg about local x
                                    (end flaps close first, the long flaps lie over them)
        tape_strip                  the sealing tape as it lies on the closed box, origin at tape_start, laid out along +x so scaling x
                                    0..1 grows it; UV u also runs 0..1 from tape_start
        foam_seat, valve_seat, card_seat, label_seat, tape_start, tape_end   empties
      foam_insert, card, tape_gun, label   loose, each at its bench rest spot, with a <name>_rest empty there.
                                    Each one's origin is its own seat point: put its node on the matching seat.
    """
    L, W, H = SHIP_BOX
    t = BOARD_T
    kraft = [mats["kraft"], mats["kraft_print"], mats["kraft_edge"]]
    out = []
    root = _empty("box_root", None, SHIP_BOX_ROOT)

    # Body: long walls printed outside, end walls between them, two layers of closed bottom flaps, the glued joint
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    bulge = lambda s, r: 0.0018 * math.sin(math.pi * s) * math.sin(math.pi * min(r * 1.15, 1.0))
    _kraft_panel(bm, uvl, (-L / 2, 0, W / 2 - t), (1, 0, 0), (0, 1, 0), L, H - t, t, 10, 5, bulge, (1, 0, 2), True, 0.003, 11)
    _kraft_panel(bm, uvl, (L / 2, 0, -W / 2 + t), (-1, 0, 0), (0, 1, 0), L, H - t, t, 10, 5, bulge, (1, 0, 2), True, 0.003, 12)
    _kraft_panel(bm, uvl, (L / 2 - t, 0, W / 2 - t), (0, 0, -1), (0, 1, 0), W - 2 * t, H - 1.5 * t, t, 8, 5, bulge, seed=13)
    _kraft_panel(bm, uvl, (-L / 2 + t, 0, -W / 2 + t), (0, 0, 1), (0, 1, 0), W - 2 * t, H - 1.5 * t, t, 8, 5, bulge, seed=14)
    _kraft_panel(bm, uvl, (-L / 2 + t, 0, W / 2 - t), (1, 0, 0), (0, 0, -1), L - 2 * t, W - 2 * t, 2 * t, seed=15)
    _kraft_panel(bm, uvl, (-L / 2 + t, 2 * t, -W / 2 + t), (1, 0, 0), (0, 1, 0), 0.032, H - 3 * t, 0.003, seed=16)
    body = finish_obj("prop_ship_box", bm, kraft, custom_uv=True, smooth_angle=30.0)
    out.append(_child(body, root))

    # Top flaps, modeled standing open and leaning out; each closes about its crease by closedDeg
    lid = _empty("prop_ship_lid", root, (0.0, 0.0, 0.0))
    sag = lambda s, r: -0.0012 * math.sin(math.pi * s) * math.sin(math.pi * r)
    flaps = (
        # name, closed panel (corner, eu, ev, a, b), hinge (box space), axis, closedDeg
        ("flap_long_a", ((-L / 2 + 0.0015, H - t, W / 2), (1, 0, 0), (0, 0, -1), L - 0.003, W / 2 - 0.0008), (0.0, H - t / 2, W / 2 - t / 2), "X", -108.0),
        ("flap_long_b", ((L / 2 - 0.0015, H - t, -W / 2), (-1, 0, 0), (0, 0, 1), L - 0.003, W / 2 - 0.0008), (0.0, H - t / 2, -W / 2 + t / 2), "X", 114.0),
        ("flap_end_a", ((L / 2, H - 2 * t, W / 2 - t - 0.001), (0, 0, -1), (-1, 0, 0), W - 2 * t - 0.002, W / 2), (L / 2 - t / 2, H - 1.5 * t, 0.0), "Z", 125.0),
        ("flap_end_b", ((-L / 2, H - 2 * t, -W / 2 + t + 0.001), (0, 0, 1), (1, 0, 0), W - 2 * t - 0.002, W / 2), (-L / 2 + t / 2, H - 1.5 * t, 0.0), "Z", -118.0),
    )
    for k, (name, (o, eu, ev, a, b), hinge, axis, closed_deg) in enumerate(flaps):
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.verify()
        _kraft_panel(bm, uvl, o, eu, ev, a, b, t, 6, 4, sag, crush=0.004, seed=21 + k)
        h = Vector(g2b(*hinge))
        rot = _gltf_rot(axis, -closed_deg)
        for v in bm.verts:
            v.co = rot @ (v.co - h)
        flap = finish_obj(name, bm, kraft, loc_gltf=hinge, custom_uv=True, smooth_angle=30.0)
        flap["closedDeg"] = closed_deg
        flap["hingeAxis"] = axis.lower()
        out.append(_child(flap, lid))

    # Sealing tape over the closed long flaps' seam and 55 mm cleanly down both vertical end walls, 48 mm wide,
    # contoured 0.9 mm proud of the bulging corrugated end walls so the vertical wraps never clip inside the board.
    lift_top, lift_side, drop, hw = 0.0008, 0.0009, 0.055, 0.024
    wall_h = H - 1.5 * t
    def _end_x(py):
        r = max(0.0, min(1.0, py / wall_h))
        return L / 2 + bulge(0.5, r) + lift_side

    rad_c = 0.0045
    y_bend = H - rad_c
    x_end_top = _end_x(y_bend)
    left_leg = [(-_end_x(H - drop + (drop - rad_c) * k / 5), H - drop + (drop - rad_c) * k / 5) for k in range(5)]
    left_arc = [(-(x_end_top - rad_c) + rad_c * math.cos(math.radians(d)),
                 y_bend + (rad_c + lift_top) * math.sin(math.radians(d))) for d in (180, 150, 120, 90)]
    right_arc = [((x_end_top - rad_c) + rad_c * math.cos(math.radians(d)),
                  y_bend + (rad_c + lift_top) * math.sin(math.radians(d))) for d in (90, 60, 30, 0)]
    right_leg = [(_end_x(y_bend - (drop - rad_c) * k / 5), y_bend - (drop - rad_c) * k / 5) for k in range(1, 6)]
    path = left_leg + left_arc + right_arc + right_leg
    seg = [0.0] + [math.dist(path[i], path[i + 1]) for i in range(len(path) - 1)]
    cum = np.cumsum(seg) / sum(seg)
    # Origin at tape_start, so epi-assembly can grow the strip by scaling local x from 0 to 1 as the gun runs
    x0, y0 = path[0]
    zs = np.linspace(-hw, hw, 13)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    rows = []
    last = len(path) - 1
    for i, ((px, py), u) in enumerate(zip(path, cum)):
        (ax, ay), (bx, by) = path[max(i - 1, 0)], path[min(i + 1, last)]
        nx, ny = by - ay, ax - bx
        if nx * px + ny * (py - H / 2) < 0:
            nx, ny = -nx, -ny
        k = 0.00018 / math.hypot(nx, ny)  # the tape's back face, toward the board
        outer, inner = [], []
        for j, z in enumerate(zs):
            # The dispenser's serrated blade leaves a zigzag at both cut ends
            dy = (0.0025 if j % 2 else 0.0) * (1 if i == 0 else -1 if i == last else 0)
            outer.append(bm.verts.new(g2b(px - x0, py - y0 + dy, z)))
            inner.append(bm.verts.new(g2b(px - nx * k - x0, py - ny * k - y0 + dy, z)))
        rows.append((outer, inner, u))

    def face(vs, uvs):
        f = bm.faces.new(vs)
        for lp, uv in zip(f.loops, uvs):
            lp[uvl].uv = uv

    nz = len(zs)
    for i in range(len(rows) - 1):
        (o0, i0, u0), (o1, i1, u1) = rows[i], rows[i + 1]
        for j in range(nz - 1):
            va, vb = j / (nz - 1), (j + 1) / (nz - 1)
            face((o0[j], o1[j], o1[j + 1], o0[j + 1]), ((u0, va), (u1, va), (u1, vb), (u0, vb)))
            face((i0[j + 1], i1[j + 1], i1[j], i0[j]), ((u0, vb), (u1, vb), (u1, va), (u0, va)))
        face((o0[0], i0[0], i1[0], o1[0]), ((u0, 0), (u0, 0), (u1, 0), (u1, 0)))
        face((o1[-1], i1[-1], i0[-1], o0[-1]), ((u1, 1), (u1, 1), (u0, 1), (u0, 1)))
    for o_, i_, u_ in (rows[0], rows[-1]):
        for j in range(nz - 1):
            face((o_[j], o_[j + 1], i_[j + 1], i_[j]), ((u_, 0),) * 4)
    tape = finish_obj("tape_strip", bm, [mats["packing_tape"]], loc_gltf=(x0, y0, 0.0), custom_uv=True, smooth_angle=50.0)
    out.append(_child(tape, root))

    # Seats in box space
    foam_y = 2 * t
    valve_seat = (-0.0104, foam_y + 0.010 - TL82_BOTTOM, -0.021)  # centers the valve's silhouette, bottom on the pocket floor
    card_y = foam_y + 0.042 + 0.0907 / 2  # standing on edge in the foam's slot
    _empty("foam_seat", root, (0.0, foam_y, 0.0))
    _empty("valve_seat", root, valve_seat)
    _empty("card_seat", root, (0.0, card_y, -0.105), _gltf_rot("X", 90.0))
    _empty("label_seat", root, (0.06, H + 0.0004, 0.0), _gltf_rot("Y", 3.0))
    _empty("tape_start", root, (path[0][0], path[0][1], 0.0))
    _empty("tape_end", root, (path[-1][0], path[-1][1], 0.0))

    # Rest spots on the bench (garage space, before LAYOUT): foam laid lengthwise at back right with generous
    # clearance from the open box flaps, card and label neatly spaced at front right, tape gun back mid-right
    rests = {"foam_insert": ((0.99, 0.90, -2.835), 0.0), "card": ((1.11, 0.9002, -2.20), -8.0),
             "label": ((0.92, 0.9002, -2.20), 5.0), "tape_gun": ((0.55, 0.90, -2.86), 12.0)}

    # Foam insert: charcoal polyethylene, die-cut pocket for the valve and a slot that holds the card on edge
    c = 0.003
    up = [(TL82_TOP[0][0] - TL82_HALF_BIN - c, TL82_TOP[0][2] + c)] + [(x, z1 + c) for x, z0, z1 in TL82_TOP] + [(TL82_TOP[-1][0] + TL82_HALF_BIN + c, TL82_TOP[-1][2] + c)]
    lo = [(TL82_TOP[-1][0] + TL82_HALF_BIN + c, TL82_TOP[-1][1] - c)] + [(x, z0 - c) for x, z0, z1 in reversed(TL82_TOP)] + [(TL82_TOP[0][0] - TL82_HALF_BIN - c, TL82_TOP[0][1] - c)]
    pocket = [(x + valve_seat[0], z + valve_seat[2]) for x, z in up + lo]
    fx, fz = L / 2 - t - 0.002, W / 2 - t - 0.0015
    rect = [(-fx, -fz), (fx, -fz), (fx, fz), (-fx, fz)]
    slot = [(-0.066, -0.1068), (0.066, -0.1068), (0.066, -0.1032), (-0.066, -0.1032)]
    bm = bmesh.new()
    _prism_with_holes(bm, [rect], 0.0, 0.010)
    _prism_with_holes(bm, [rect, pocket], 0.010, 0.042)
    _prism_with_holes(bm, [rect, pocket, slot], 0.042, 0.085)
    foam = finish_obj("foam_insert", bm, [mats["foam_charcoal"]], loc_gltf=rests["foam_insert"][0], uv_scale=3.0, smooth_angle=None)
    out.append(foam)

    # Sample card (5 x 3.6 in) and the 4 x 6 in thermal shipping label
    bm = bmesh.new()
    _sheet_slab(bm, bm.loops.layers.uv.verify(), 0.127, 0.0907, 0.0004)
    out.append(finish_obj("card", bm, [mats["ship_card"]], loc_gltf=rests["card"][0], custom_uv=True, smooth_angle=None))
    bm = bmesh.new()
    _sheet_slab(bm, bm.loops.layers.uv.verify(), 0.1016, 0.1524, 0.00025)
    out.append(finish_obj("label", bm, [mats["ship_label"]], loc_gltf=rests["label"][0], custom_uv=True, smooth_angle=None))

    # Hand tape gun: origin where the roller meets the box, +x the way it travels, the roll's tape running along z
    bm = bmesh.new()
    RUB, CHR, RED, TAPE, KRA = range(5)
    pz = -0.029
    bm_cyl(bm, (0.0, 0.011, 0.0), 0.011, 0.011, 0.052, axis="Z", segs=24, mat_idx=RUB)          # pressure roller
    bm_cyl(bm, (0.0, 0.011, 0.0), 0.0032, 0.0032, 0.060, axis="Z", segs=12, mat_idx=CHR)        # full-width axle pin
    # Smooth beveled brushed-steel cutter shield + fine chamfered serrated cutter bar cleanly aligned with roller
    bm_beveled_box(bm, (-0.0155, 0.0155, 0.0), (0.0024, 0.014, 0.054), rot_euler_gltf=(0, 0, math.radians(-22)), bevel_w=0.0006, segs=2, mat_idx=CHR)
    bm_beveled_box(bm, (-0.0185, 0.0095, 0.0), (0.0016, 0.0032, 0.052), rot_euler_gltf=(0, 0, math.radians(-22)), bevel_w=0.0004, segs=1, mat_idx=CHR)
    # Smooth flexible spring-steel tape wiper flap resting neatly behind the cutter shield
    bm_beveled_box(bm, (-0.0095, 0.024, 0.0), (0.0018, 0.018, 0.050), rot_euler_gltf=(0, 0, math.radians(-10)), bevel_w=0.0005, segs=1, mat_idx=RUB)
    # Smooth beveled stamped-steel side cheeks framing both ends of the roller & cutter, seated flush at y=0.000
    for side_z in (-0.0285, +0.0285):
        bm_beveled_box(bm, (-0.004, 0.011, side_z), (0.026, 0.022, 0.0036), bevel_w=0.0010, segs=2, mat_idx=RED)
    bm_beveled_box(bm, (0.0175, 0.053, pz), (0.090, 0.022, 0.0036), rot_euler_gltf=(0, 0, math.radians(67.4)), bevel_w=0.0010, segs=2, mat_idx=RED)  # frame arm
    bm_beveled_box(bm, (0.070, 0.0835, pz), (0.074, 0.020, 0.0036), rot_euler_gltf=(0, 0, math.radians(-18.2)), bevel_w=0.0010, segs=2, mat_idx=RED)
    bm_beveled_box(bm, (0.104, 0.073, -0.015), (0.020, 0.013, 0.032), bevel_w=0.0012, segs=2, mat_idx=RED)  # handle bracket
    bm_cyl(bm, (0.035, 0.095, pz), 0.032, 0.032, 0.0035, axis="Z", segs=32, mat_idx=RED)        # hub plate
    bm_cyl(bm, (0.035, 0.095, -0.036), 0.014, 0.012, 0.011, axis="Z", segs=20, mat_idx=RUB)     # tension knob
    bm_cyl(bm, (0.035, 0.095, 0.0), 0.058, 0.058, 0.048, axis="Z", segs=48, mat_idx=TAPE)       # the roll
    bm_cyl(bm, (0.035, 0.095, 0.0), 0.0385, 0.0385, 0.0494, axis="Z", segs=36, mat_idx=KRA)     # its core
    bm_cyl(bm, (0.035, 0.095, 0.0), 0.030, 0.030, 0.052, axis="Z", segs=24, mat_idx=RED)        # hub
    bm_box(bm, (-0.010, 0.036, 0.0), (0.0006, 0.042, 0.048), rot_euler_gltf=(0, 0, math.radians(6)), mat_idx=TAPE)  # web to the roller
    bm_cyl(bm, (0.134, 0.041, 0.0), 0.015, 0.016, 0.080, axis="Y", segs=20, rot_euler_gltf=(0, 0, math.radians(48)), mat_idx=RUB)  # grip
    # Molded flat rubber heel foot on the pistol-grip base, resting dead-flush at y=0.000 on the oak workbench
    bm_beveled_box(bm, (0.160, 0.007, 0.0), (0.028, 0.014, 0.030), bevel_w=0.0016, segs=2, mat_idx=RUB)
    gun = finish_obj("tape_gun", bm, [mats["rubber_black"], mats["chrome"], mats["tool_red"], mats["packing_tape"], mats["kraft"]],
                     loc_gltf=rests["tape_gun"][0], uv_scale=8.0, smooth_angle=45.0)
    out.append(gun)

    for name, (loc, yaw) in rests.items():
        obj = next(o for o in out if o.name == name)
        obj.rotation_euler = (0.0, 0.0, math.radians(yaw))
        _empty(name + "_rest", None, loc, _gltf_rot("Y", yaw))
    return out


def _build_slotted_shelving_unit(name, loc_gltf, yaw_deg, mats, bay_variant=False):
    """
    Build an authentic weathered steel garage shelving unit from real CC0 Poly Haven
    laser-scanned `worn_metal_rack` stocked on every tier with real scanned
    `lubricant_spray`, `spray_paint_bottles`, `oil_tin`, `plastic_bottle_gallon`,
    `cardboard_box_01`, 6061 aluminum billet stock, and folded shop rags.
    Exact shelf deck heights (glTF Y): floor=0.000, S1=0.430, S2=0.920, S3=1.410, S4=1.900.
    """
    parts = []
    # Real laser-scanned weathered industrial shelving rack (scaled to 1.025m W x 0.480m D x 1.900m H)
    rack_obj = import_polyhaven_asset(
        "worn_metal_rack",
        target_parent_or_name=f"_ph_rack_{name}",
        target_bbox_size_or_scale=(1.12, 0.80, 1.00),
        location=(0.0, 0.0, 0.0),
        rotation_euler=(0.0, 0.0, 0.0),
        decimate_ratio=0.38,
        max_tex_res=512,
    )
    parts.append(rack_obj)

    def _add_ph(asset_name, tag, scale, pos_gltf, yaw_d=0.0, rx_d=0.0, ry_d=0.0, decimate=1.0, submeshes=None, max_res=320):
        parts.append(
            import_polyhaven_asset(
                asset_name,
                target_parent_or_name=f"_ph_{name}_{tag}",
                target_bbox_size_or_scale=scale,
                location=pos_gltf,
                rotation_euler=(math.radians(rx_d), math.radians(ry_d), math.radians(yaw_d)),
                decimate_ratio=decimate,
                max_tex_res=max_res,
                include_submeshes=submeshes,
            )
        )

    # 6061 Aluminum Billet Stock & Folded Shop Rags on Shelf 1 (y=0.430) + Rags on Shelves 2/3
    bm = bmesh.new()
    s1_y = 0.430
    if bay_variant:  # the bench unit's bottom shelf holds the flattened cartons instead
        bm_beveled_box(bm, (-0.16, s1_y + 0.024, +0.09), (0.62, 0.048, 0.062), rot_euler_gltf=(0, 0.06, 0), bevel_w=0.003, segs=1, mat_idx=0)
        bm_beveled_box(bm, (-0.10, s1_y + 0.026, -0.02), (0.70, 0.052, 0.068), rot_euler_gltf=(0, -0.04, 0), bevel_w=0.003, segs=1, mat_idx=0)
        bm_beveled_box(bm, (-0.18, s1_y + 0.022, -0.11), (0.56, 0.044, 0.056), rot_euler_gltf=(0, 0.05, 0), bevel_w=0.003, segs=1, mat_idx=0)
        bm_beveled_box(bm, (-0.12, s1_y + 0.072, +0.03), (0.58, 0.044, 0.058), rot_euler_gltf=(0, -0.08, 0), bevel_w=0.003, segs=1, mat_idx=0)
        bm_cyl(bm, (-0.18, s1_y + 0.070, -0.09), 0.025, 0.025, 0.50, axis="X", segs=18, rot_euler_gltf=(0, 0.10, 0), mat_idx=0)
    rag_pre_faces = set(bm.faces)
    if bay_variant:
        _add_sculpted_folded_rag(bm, +0.16, 0.920, +0.03, 0.095, 0.082, 6.2, midx=1, yaw_deg=-15.0, thickness=0.0085, nx=10, nz=8)
        _add_sculpted_folded_rag(bm, +0.07, 1.410, +0.05, 0.088, 0.072, 2.7, midx=2, yaw_deg=14.0, thickness=0.0075, nx=10, nz=8)
    else:
        _add_sculpted_folded_rag(bm, +0.34, s1_y, +0.12, 0.095, 0.080, 3.1, midx=2, yaw_deg=18.0, thickness=0.009, nx=10, nz=8)
    rag_faces = set(bm.faces) - rag_pre_faces
    # Enrich automotive garage shelves with varied realistic shop clutter:
    # Pennzoil-yellow & Valvoline-blue 1-quart motor oil bottles, Sharpie-labeled cardboard auto-parts boxes
    # (WATER PUMP, GASKETS, SHOP RAGS), old galvanized steel oil-drain spout funnel, aerosol cans & shop towels!
    # Additional mat indices appended to billets mesh:
    # 3=oil_yellow, 4=oil_blue, 5=tool_red, 6=oil_white, 7=chrome, 8=shop_towel_blue,
    # 9=cardboard, 10=label_brake_cleaner, 11=label_wd_lube, 12=label_motor_oil, 13=dark_iron,
    # 14=parts_box_labels, 15=label_pennzoil, 16=label_valvoline, 17=galv_steel, 18=used_oil,
    # 19=gear_oil_amber, 20=antifreeze_dark, 21=label_solvent_tin, 22=label_gear_oil, 23=label_antifreeze
    uv_l = bm.loops.layers.uv.verify()
    clutter_custom_uv = set()
    if bay_variant:
        # Floor under Shelf 1 (y=0.000): Heavy-duty 1-gallon dark charcoal-forest antifreeze jug (replaces duplicate pink jug)
        clutter_custom_uv.update(bm_antifreeze_jug(bm, uv_l, (+0.07, 0.000, +0.05), body_mat=20, cap_mat=3, label_mat=23, yaw_deg=18.0))
        # Shelf 2 (y=0.920): Pennzoil-yellow 10W-30 & Valvoline-blue 5W-30 1-qt oil jugs + amber 80W-90 gear oil bottle + chrome socket rail!
        clutter_custom_uv.update(bm_oil_quart_bottle(bm, uv_l, (-0.42, 0.920, -0.09), body_mat=3, cap_mat=13, label_mat=15, yaw_deg=14.0))
        clutter_custom_uv.update(bm_oil_quart_bottle(bm, uv_l, (-0.31, 0.920, -0.10), body_mat=4, cap_mat=3, label_mat=16, yaw_deg=-8.0))
        clutter_custom_uv.update(bm_gear_oil_bottle(bm, uv_l, (-0.11, 0.920, -0.06), body_mat=19, cap_mat=13, label_mat=22, yaw_deg=16.0))
        # Crimson socket organizer rail with 8 gleaming graduated chrome sockets on front-right of Shelf 2!
        bm_box(bm, (+0.08, 0.925, +0.135), (0.22, 0.010, 0.024), rot_euler_gltf=(0.0, -0.10, 0.0), mat_idx=5)
        for sk_i in range(8):
            r_sk = 0.0072 + sk_i * 0.00085
            sx_k = -0.015 + sk_i * 0.0265
            sz_k = +0.135 + (sx_k - 0.08) * 0.10
            bm_cyl(bm, (sx_k, 0.943, sz_k), r_sk, r_sk, 0.028, axis="Y", segs=12, mat_idx=7)
            bm_cyl(bm, (sx_k, 0.935, sz_k), r_sk + 0.0006, r_sk + 0.0006, 0.0035, axis="Y", segs=12, mat_idx=13)
        # Branded Brake Cleaner aerosol can seated flush ON TOP of Shelf 2 (cy = 0.920 + h/2!)
        prev_cf = set(bm.faces)
        bm_labeled_can(bm, (+0.29, 0.920 + 0.1075, -0.10), 0.032, 0.215, mat_idx=10, cap_mat_idx=5, segs=14, yaw_deg=18.0)
        clutter_custom_uv.update(set(bm.faces) - prev_cf)

        # Shelf 3 (y=1.410): Blue embossed shop-towel roll + Pennzoil & Valvoline quart jugs + Brake Cleaner & WD cans!
        bm_cyl(bm, (-0.25, 1.410 + 0.138, +0.06), 0.066, 0.066, 0.276, axis="Y", segs=18, mat_idx=8)
        bm_cyl(bm, (-0.25, 1.410 + 0.278, +0.06), 0.022, 0.022, 0.006, axis="Y", segs=12, mat_idx=9)
        bm_cyl(bm, (-0.25, 1.410 + 0.280, +0.06), 0.017, 0.017, 0.004, axis="Y", segs=10, mat_idx=13)
        clutter_custom_uv.update(bm_oil_quart_bottle(bm, uv_l, (-0.04, 1.410, +0.08), body_mat=5, cap_mat=6, label_mat=12, yaw_deg=-18.0))
        clutter_custom_uv.update(bm_oil_quart_bottle(bm, uv_l, (+0.16, 1.410, -0.09), body_mat=3, cap_mat=5, label_mat=15, yaw_deg=22.0))
        prev_cf = set(bm.faces)
        bm_labeled_can(bm, (+0.32, 1.410 + 0.1025, +0.08), 0.031, 0.205, mat_idx=10, cap_mat_idx=6, segs=14, yaw_deg=-24.0)
        bm_labeled_can(bm, (+0.15, 1.410 + 0.0925, +0.09), 0.028, 0.185, mat_idx=11, cap_mat_idx=5, segs=14, yaw_deg=32.0)
        clutter_custom_uv.update(set(bm.faces) - prev_cf)

        # Shelf 1 (y=0.430): Old galvanized steel oil-drain spout funnel resting beside aluminum billets
        clutter_custom_uv.update(bm_steel_oil_funnel(bm, uv_l, (+0.24, 0.430, -0.08), body_mat=17, inside_mat=18, yaw_deg=-28.0))
        # Shelf 4 (y=1.900): Sharpie-labeled "GASKETS" auto-parts box in clean center pocket
        clutter_custom_uv.update(bm_sharpie_parts_box(bm, uv_l, (+0.04, 1.900, -0.04), (0.21, 0.155, 0.19), band_idx=1, yaw_deg=-8.0, box_mat=9, label_mat=14))
    else:
        # Back-right HERO shelving: Sharpie-labeled "WATER PUMP" & "SHOP RAGS" boxes, vintage metal mineral-spirits tin,
        # Pennzoil/Valvoline quarts, old galvanized steel oil-drain spout funnel, brake-cleaner & penetrant cans, blue shop-towel roll!
        # Placed cleanly clear of prop_family_photo (S2 x=0.03, z=0.15), prop_shop_radio (S3 x=+0.21, z=+0.045) & flat cartons!
        clutter_custom_uv.update(bm_solvent_tin(bm, uv_l, (-0.11, 0.920, -0.06), metal_mat=17, cap_mat=5, label_mat=21, yaw_deg=-22.0))
        prev_cf = set(bm.faces)
        bm_labeled_can(bm, (+0.25, 0.920 + 0.1075, -0.06), 0.032, 0.215, mat_idx=10, cap_mat_idx=5, segs=14, yaw_deg=-18.0)
        bm_labeled_can(bm, (+0.34, 1.900 + 0.095, -0.11), 0.029, 0.190, mat_idx=11, cap_mat_idx=5, segs=14, yaw_deg=26.0)
        clutter_custom_uv.update(set(bm.faces) - prev_cf)
        bm_cyl(bm, (-0.23, 1.410 + 0.138, -0.09), 0.064, 0.064, 0.276, axis="Y", segs=16, mat_idx=8)
        # Shelf 1 (y=0.430): Sharpie-labeled "SHOP RAGS" box tucked behind folded red rag, clear of flat shipping cartons
        clutter_custom_uv.update(bm_sharpie_parts_box(bm, uv_l, (+0.30, 0.430, -0.07), (0.21, 0.145, 0.18), band_idx=2, yaw_deg=-9.0, box_mat=9, label_mat=14))
        # Shelf 3 (y=1.410): Pennzoil-yellow 10W-30 & Valvoline-blue 5W-30 quart jugs + old steel oil-drain spout funnel front-left!
        clutter_custom_uv.update(bm_oil_quart_bottle(bm, uv_l, (-0.01, 1.410, +0.10), body_mat=3, cap_mat=13, label_mat=15, yaw_deg=14.0))
        clutter_custom_uv.update(bm_oil_quart_bottle(bm, uv_l, (+0.08, 1.410, +0.11), body_mat=4, cap_mat=3, label_mat=16, yaw_deg=-16.0))
        clutter_custom_uv.update(bm_steel_oil_funnel(bm, uv_l, (-0.22, 1.410, +0.13), body_mat=17, inside_mat=18, yaw_deg=-25.0))
        # Shelf 4 (y=1.900): Sharpie-labeled "WATER PUMP" auto-parts box cleanly visible on top tier!
        clutter_custom_uv.update(bm_sharpie_parts_box(bm, uv_l, (+0.08, 1.900, +0.05), (0.22, 0.165, 0.20), band_idx=0, yaw_deg=7.0, box_mat=9, label_mat=14))

    uv_l = bm.loops.layers.uv.verify()
    for f in bm.faces:
        if f not in rag_faces and f not in clutter_custom_uv:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                v = lp.vert.co
                if ax >= ay and ax >= az:
                    lp[uv_l].uv = (v.y * 1.8, v.z * 1.8)
                elif ay >= ax and ay >= az:
                    lp[uv_l].uv = (v.x * 1.8, v.z * 1.8)
                else:
                    lp[uv_l].uv = (v.x * 1.8, v.y * 1.8)
    parts.append(finish_obj(
        f"_ph_{name}_billets", bm,
        [mats["brushed_alum"], mats["rag_cloth"], mats["red_shop_rag"],
         mats["oil_yellow"], mats["oil_blue"], mats["tool_red"], mats["oil_white"],
         mats["chrome"], mats["shop_towel_blue"], mats["cardboard"],
         mats["label_brake_cleaner"], mats["label_wd_lube"], mats["label_motor_oil"], mats["dark_iron"],
         mats["parts_box_labels"], mats["label_pennzoil"], mats["label_valvoline"], mats["galv_steel"], mats["used_oil"],
         mats["gear_oil_amber"], mats["antifreeze_dark"], mats["label_solvent_tin"], mats["label_gear_oil"], mats["label_antifreeze"]],
        smooth_angle=35.0, custom_uv=True
    ))

    if bay_variant:
        # Floor under Shelf 1 (y=0.000): Real scanned cardboard carton + dark 1-gal antifreeze jug (above) + 1-gallon shop bottle!
        _add_ph("cardboard_box_01", "fl_box", 0.78, (-0.22, 0.000, 0.01), yaw_d=-10.0, decimate=0.05)
        _add_ph("plastic_bottle_gallon", "fl_jug", 1.00, (+0.30, 0.000, 0.03), yaw_d=-32.0, decimate=0.06)

        # Shelf 1 (y=0.430): 6061 aluminum billet stock + cross-pein hammer + weathered metal oil tin!
        _add_ph("cross_pein_hammer", "s1_hammer", 0.94, (+0.14, 0.430 + 0.0115, +0.10), yaw_d=68.0, rx_d=90.0, decimate=0.25, max_res=256)
        _add_ph("oil_tin", "s1_oil", 0.96, (+0.34, 0.430, 0.00), yaw_d=22.0, decimate=0.20)

        # Shelf 2 (y=0.920): PH-40 lubricant spray, spray cans, amber gear oil bottle (above), cordless drill, adjustable wrench, rag, oil tin!
        _add_ph("lubricant_spray", "s2_lube", 1.06, (-0.36, 0.920, 0.08), yaw_d=28.0, decimate=0.14)
        _add_ph("spray_paint_bottles", "s2_sp1", 1.00, (-0.24, 0.920, -0.05), yaw_d=-48.0, decimate=0.18, submeshes=["spray_paint_bottles"])
        _add_ph("spray_paint_bottles", "s2_sp2_side", 0.96, (-0.02, 0.953, 0.09), yaw_d=26.0, rx_d=90.0, decimate=0.18, submeshes=["spray_paint_bottles_dirty"])
        _add_ph("Drill_01", "s2_drill", 1.00, (+0.15, 0.920, -0.05), yaw_d=-34.0, decimate=0.30, max_res=256)
        _add_ph("adjustable_wrench", "s2_wrench", 0.90, (+0.26, 0.920 + 0.0138, +0.11), yaw_d=76.0, rx_d=90.0, decimate=0.20, max_res=256)
        _add_ph("oil_tin", "s2_oil", 0.90, (+0.37, 0.920, -0.03), yaw_d=-18.0, decimate=0.20)

        # Shelf 3 (y=1.410): 1-gallon jug, oil tin, bleach bottle, red rag, PH-40 lubricant spray, dirty spray paint can!
        _add_ph("plastic_bottle_gallon", "s3_jug", 0.96, (-0.35, 1.410, 0.02), yaw_d=24.0, decimate=0.06)
        _add_ph("oil_tin", "s3_oil", 1.02, (-0.15, 1.410, -0.03), yaw_d=-35.0, decimate=0.20)
        _add_ph("bleach_bottle", "s3_bleach", 0.96, (+0.04, 1.410, -0.05), yaw_d=16.0, decimate=0.20, max_res=256)
        _add_ph("lubricant_spray", "s3_lube", 0.98, (+0.25, 1.410, 0.05), yaw_d=52.0, decimate=0.14)
        _add_ph("spray_paint_bottles", "s3_sp", 1.02, (+0.39, 1.410, -0.02), yaw_d=-15.0, decimate=0.18, submeshes=["spray_paint_bottles_dirty"])

        # Top Shelf 4 (y=1.900): Taped cardboard parts carton + Sharpie GASKETS box + bleach bottle + spare 1-gallon jug!
        _add_ph("cardboard_box_01", "s4_box", 0.74, (-0.29, 1.900, 0.01), yaw_d=8.0, decimate=0.05)
        _add_ph("bleach_bottle", "s4_bleach", 0.92, (+0.23, 1.900, 0.09), yaw_d=-22.0, decimate=0.20, max_res=256)
        _add_ph("plastic_bottle_gallon", "s4_jug", 0.90, (+0.37, 1.900, -0.03), yaw_d=-44.0, decimate=0.06)
    else:
        # Back-Right Garage Shelving (visible in Hero FP shot!)
        # Bottom shelf (S1): flattened cartons kept for reuse, built in build_garage_dressing as their own node so the
        # shelving's small lightmap tile does not land on them

        _add_ph("cardboard_box_01", "fl_box", 0.82, (-0.16, 0.000, 0.02), yaw_d=6.0, decimate=0.05)
        _add_ph("oil_tin", "fl_oil", 1.05, (+0.28, 0.000, 0.03), yaw_d=-24.0, decimate=0.20)

        _add_ph("spray_paint_bottles", "s2_sp1", 1.00, (-0.36, 0.920, 0.05), yaw_d=-18.0, decimate=0.18, submeshes=["spray_paint_bottles"])
        _add_ph("lubricant_spray", "s2_lube1", 1.04, (-0.23, 0.920, -0.04), yaw_d=40.0, decimate=0.14)
        _add_ph("oil_tin", "s2_oil", 0.94, (+0.16, 0.920, -0.08), yaw_d=14.0, decimate=0.20)
        _add_ph("lubricant_spray", "s2_lube2", 0.96, (+0.36, 0.920, 0.03), yaw_d=110.0, decimate=0.14)

        _add_ph("plastic_bottle_gallon", "s3_jug1", 1.00, (-0.34, 1.410, 0.03), yaw_d=16.0, decimate=0.06)
        _add_ph("bleach_bottle", "s3_bleach", 0.96, (-0.12, 1.410, 0.02), yaw_d=-18.0, decimate=0.20, max_res=256)

        _add_ph("cardboard_box_01", "s4_box", 0.84, (-0.16, 1.900, 0.01), yaw_d=-6.0, decimate=0.05)
        _add_ph("oil_tin", "s4_oil", 0.96, (+0.26, 1.900, 0.01), yaw_d=30.0, decimate=0.20)
        _add_ph("spray_paint_bottles", "s4_sp", 1.00, (+0.39, 1.900, 0.04), yaw_d=42.0, decimate=0.18, submeshes=["spray_paint_bottles"])

    return _join_objects_into(name, parts, loc_gltf=loc_gltf, rot_euler=(0.0, 0.0, math.radians(yaw_deg)))


def _make_radio_dial_material():
    """Procedural 512x128 backlit warm-amber 1980s AM/FM shop radio tuning dial with red needle."""
    w, h = 512, 128
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / float(w)
    v = yy / float(h)

    # Warm incandescent backlit amber scale gradient with twin side filament pilot-lamp hotspots
    edge_x = np.clip(np.minimum(u, 1.0 - u) / 0.06, 0.0, 1.0)
    edge_y = np.clip(np.minimum(v, 1.0 - v) / 0.12, 0.0, 1.0)
    vig = 0.48 + 0.52 * (edge_x * edge_y) ** 0.55
    lamp_l = np.exp(-((u - 0.16) / 0.24) ** 2) * np.exp(-((v - 0.50) / 0.52) ** 2)
    lamp_r = np.exp(-((u - 0.84) / 0.24) ** 2) * np.exp(-((v - 0.50) / 0.52) ** 2)
    lamp_glow = 0.80 + 0.34 * np.maximum(lamp_l, lamp_r)
    base = np.zeros((h, w, 3), dtype=np.float32)
    base[..., 0] = np.clip(1.00 * vig * lamp_glow, 0.0, 1.0)
    base[..., 1] = np.clip(0.50 * vig * lamp_glow, 0.0, 1.0)
    base[..., 2] = np.clip(0.09 * vig * lamp_glow, 0.0, 1.0)

    # Dark anodized top & bottom bezel borders
    dark = np.array([0.07, 0.06, 0.05], dtype=np.float32)
    ink = np.array([0.14, 0.09, 0.05], dtype=np.float32)
    base[(v < 0.09) | (v > 0.91) | (u < 0.02) | (u > 0.98)] = dark

    # Horizontal FM (upper) and AM (lower) frequency rule lines
    base[(np.abs(v - 0.62) < 0.012) & (u > 0.07) & (u < 0.93)] = ink
    base[(np.abs(v - 0.34) < 0.012) & (u > 0.07) & (u < 0.93)] = ink

    # Major and minor frequency graduation ticks across FM and AM bands
    for k in range(25):
        tu = 0.09 + 0.82 * (k / 24.0)
        is_maj = (k % 4 == 0)
        hw = 0.0032 if is_maj else 0.0018
        fm_hi = 0.77 if is_maj else 0.71
        am_lo = 0.19 if is_maj else 0.25
        m_u = np.abs(u - tu) < hw
        base[m_u & (v >= 0.62) & (v <= fm_hi)] = ink
        base[m_u & (v >= am_lo) & (v <= 0.34)] = ink
        # Crisp numeric block callouts above major FM ticks and below major AM ticks
        if is_maj:
            base[(np.abs(u - tu) < 0.018) & (v >= 0.80) & (v <= 0.86)] = ink
            base[(np.abs(u - tu) < 0.016) & (v >= 0.12) & (v <= 0.16)] = ink

    # Left-side FM / AM band badges
    base[(u >= 0.032) & (u <= 0.064) & (v >= 0.60) & (v <= 0.74)] = ink
    base[(u >= 0.032) & (u <= 0.064) & (v >= 0.24) & (v <= 0.38)] = ink

    # Bright orange-red mechanical tuning pointer needle at 101.1 FM (~62% across dial)
    needle_u = 0.62
    m_ndl = (np.abs(u - needle_u) < 0.0055) & (v >= 0.12) & (v <= 0.88)
    base[m_ndl] = np.array([0.96, 0.22, 0.08], dtype=np.float32)

    img = _make_image("Mat_Radio_Dial_albedo", base, "sRGB")
    _HQ_JPEG_IMAGES.add("Mat_Radio_Dial_albedo")

    mat = bpy.data.materials.new("Mat_Radio_Dial")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    t_col = nt.nodes.new("ShaderNodeTexImage")
    t_col.image = img
    nt.links.new(t_col.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_col.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.95
    bsdf.inputs["Roughness"].default_value = 0.16
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.85
        bsdf.inputs["Coat Roughness"].default_value = 0.06
    return mat


def _build_shop_radio_obj(mats):
    """Vintage 1980s/90s portable AM/FM shop radio (prop_shop_radio), front facing +Z in local glTF space."""
    dial_mat = _make_radio_dial_material()
    led_mat = make_simple_mat("Mat_Radio_Power_LED", (0.95, 0.12, 0.08), roughness=0.20, metallic=0.0)
    led_bsdf = led_mat.node_tree.nodes.get("Principled BSDF")
    if led_bsdf is not None:
        led_bsdf.inputs["Emission Color"].default_value = (1.0, 0.16, 0.08, 1.0)
        led_bsdf.inputs["Emission Strength"].default_value = 2.4

    # Material indices: 0=dark_iron (charcoal housing), 1=brushed_stainless (silver trim),
    # 2=rubber_black (feet, recessed grille backing, grip bands), 3=chrome (antenna, knob rings, badge),
    # 4=dial_mat (backlit amber AM/FM scale), 5=led_mat (power LED)
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()

    # 4 rubber anti-vibration feet seated flush at y = 0.000..0.006
    for fx_r in (-0.104, +0.104):
        for fz_r in (-0.032, +0.032):
            bm_cyl(bm, (fx_r, 0.003, fz_r), 0.011, 0.010, 0.006, axis="Y", segs=12, mat_idx=2)

    # Main brushed-charcoal ABS/aluminum cabinet (width 0.256, height 0.144, depth 0.090; bottom at y=0.006)
    bm_beveled_box(bm, (0.0, 0.078, 0.0), (0.256, 0.144, 0.090), bevel_w=0.006, segs=2, mat_idx=0)
    # Brushed silver anodized front fascia rim framing speaker + dial + controls
    bm_beveled_box(bm, (0.0, 0.078, +0.044), (0.246, 0.132, 0.006), bevel_w=0.002, segs=1, mat_idx=1)
    # Recessed dark charcoal front face panel inside the silver rim
    bm_box(bm, (0.0, 0.078, +0.0462), (0.236, 0.122, 0.003), mat_idx=0)

    # Left speaker grille cavity + dark acoustic cloth backing + 11 brushed silver horizontal louver bars
    bm_box(bm, (-0.044, 0.068, +0.0472), (0.132, 0.094, 0.0025), mat_idx=2)
    for k in range(11):
        ly = 0.025 + k * 0.0086
        bm_box(bm, (-0.044, ly, +0.0488), (0.130, 0.0024, 0.0026), mat_idx=1)
    # Vertical speaker center stiffener + brushed chrome emblem plate
    bm_box(bm, (-0.044, 0.068, +0.0482), (0.004, 0.094, 0.0020), mat_idx=0)
    bm_beveled_box(bm, (-0.088, 0.106, +0.0502), (0.032, 0.010, 0.0022), bevel_w=0.0006, segs=1, mat_idx=3)

    # Recessed backlit amber AM/FM tuning dial window (upper right + top strip above speaker)
    dial_cx, dial_cy, dial_z = +0.022, 0.123, +0.0485
    dial_w, dial_h = 0.180, 0.024
    # Recessed dark bezel frame around tuning window
    bm_beveled_box(bm, (dial_cx, dial_cy, dial_z - 0.0006), (dial_w + 0.008, dial_h + 0.006, 0.0035), bevel_w=0.001, segs=1, mat_idx=2)
    # UV-mapped backlit dial quad facing +Z
    v0 = bm.verts.new(g2b(dial_cx - dial_w * 0.5, dial_cy - dial_h * 0.5, dial_z + 0.0014))
    v1 = bm.verts.new(g2b(dial_cx + dial_w * 0.5, dial_cy - dial_h * 0.5, dial_z + 0.0014))
    v2 = bm.verts.new(g2b(dial_cx + dial_w * 0.5, dial_cy + dial_h * 0.5, dial_z + 0.0014))
    v3 = bm.verts.new(g2b(dial_cx - dial_w * 0.5, dial_cy + dial_h * 0.5, dial_z + 0.0014))
    dial_face = bm.faces.new((v0, v1, v2, v3))
    dial_face.material_index = 4
    for lp, uv in zip(dial_face.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
        lp[uv_l].uv = uv

    # Tiny glowing red power LED beside the dial window
    bm_cyl(bm, (-0.092, 0.123, +0.0492), 0.0028, 0.0028, 0.0035, axis="Z", segs=12, mat_idx=5)

    # Right-side rotary controls: Tuning knob (upper, larger) and Volume knob (lower) with chrome collars
    for ky, kr in ((0.082, 0.0175), (0.039, 0.0145)):
        kx = +0.072
        bm_cyl(bm, (kx, ky, +0.050), kr + 0.0025, kr + 0.0025, 0.004, axis="Z", segs=24, mat_idx=3)
        bm_cyl(bm, (kx, ky, +0.056), kr, kr * 0.94, 0.012, axis="Z", segs=24, mat_idx=2)
        bm_cyl(bm, (kx, ky, +0.0622), kr * 0.78, kr * 0.78, 0.0018, axis="Z", segs=24, mat_idx=1)
        # Indicator notch on knob face
        bm_box(bm, (kx + kr * 0.42, ky + kr * 0.25, +0.0634), (kr * 0.45, 0.0022, 0.0014),
               rot_euler_gltf=(0.0, 0.0, 0.52), mat_idx=0)

    # Band selector slide switch (AM / FM / OFF) + recessed 3.5mm headphone jack
    bm_box(bm, (+0.104, 0.082, +0.0480), (0.010, 0.026, 0.003), mat_idx=2)
    bm_beveled_box(bm, (+0.104, 0.088, +0.0510), (0.008, 0.009, 0.006), bevel_w=0.001, segs=1, mat_idx=3)
    bm_cyl(bm, (+0.104, 0.039, +0.0485), 0.0052, 0.0052, 0.003, axis="Z", segs=14, mat_idx=3)
    bm_cyl(bm, (+0.104, 0.039, +0.0498), 0.0026, 0.0026, 0.002, axis="Z", segs=10, mat_idx=2)

    # Hinged top carry bail handle tilted neatly back above the cabinet top
    for sx in (-0.129, +0.129):
        bm_cyl(bm, (sx, 0.120, -0.002), 0.009, 0.009, 0.006, axis="X", segs=14, mat_idx=3)
    h_pts = [
        (-0.129, 0.120, -0.002),
        (-0.129, 0.168, -0.020),
        (-0.118, 0.178, -0.024),
        (+0.118, 0.178, -0.024),
        (+0.129, 0.168, -0.020),
        (+0.129, 0.120, -0.002),
    ]
    bm_tube_gltf(bm, h_pts, 0.0046, segs=10, mat_idx=1)
    # Molded rubber grip sleeve along top bar of handle
    bm_beveled_box(bm, (0.0, 0.178, -0.024), (0.110, 0.012, 0.013), bevel_w=0.003, segs=2, mat_idx=2)

    # Extended 4-stage chrome telescopic whip antenna rising diagonally from rear-left corner
    # Max tip height = 0.40m in local space (clears Shelf 4 underside at 0.48m with 8cm margin).
    ant_base = Vector((-0.100, 0.150, -0.030))
    bm_cyl(bm, (ant_base.x, ant_base.y + 0.004, ant_base.z), 0.0065, 0.0055, 0.010, axis="Y", segs=12, mat_idx=3)
    ant_dir = Vector((0.36, 0.93, -0.05)).normalized()
    seg_lens = [(0.00, 0.085, 0.0033), (0.082, 0.160, 0.0027), (0.157, 0.228, 0.0021), (0.225, 0.285, 0.0016)]
    for s0, s1, rad in seg_lens:
        p0 = ant_base + ant_dir * s0
        p1 = ant_base + ant_dir * s1
        bm_tube_gltf(bm, [(p0.x, p0.y, p0.z), (p1.x, p1.y, p1.z)], rad, segs=10, mat_idx=3)
    tip = ant_base + ant_dir * 0.288
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=8, radius=0.0036, matrix=Matrix.Translation(g2b(tip.x, tip.y, tip.z)))
    for f in bm.faces:
        if f != dial_face and f.material_index == 0 and all((v.co - Vector(g2b(tip.x, tip.y, tip.z))).length < 0.005 for v in f.verts):
            f.material_index = 3

    # Box-project UVs on all non-dial faces while preserving exact [0, 1] UVs on dial_face
    for f in bm.faces:
        if f == dial_face:
            continue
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

    radio_obj = finish_obj(
        "prop_shop_radio",
        bm,
        [mats["dark_iron"], mats["brushed_stainless"], mats["rubber_black"], mats["chrome"], dial_mat, led_mat],
        custom_uv=True,
        smooth_angle=35.0,
    )
    radio_obj["dynamic"] = True
    return radio_obj


def _extract_top_drawer_and_build(chest_body, mats):
    """Split the top full-width drawer out of Poly Haven metal_tool_chest into articulated node
    red_tool_chest_drawer_0 (slides cleanly along local +Z) with a recessed inner steel drawer box,
    ball-bearing glides, ribbed rubber liner, chrome socket rail + sockets, screwdrivers & wrenches.
    Also returns a dark steel interior bay liner for chest_body so opening the drawer shows a crisp cavity."""
    me = chest_body.data
    bm_src = bmesh.new()
    bm_src.from_mesh(me)
    bm_src.verts.ensure_lookup_table()
    bm_src.faces.ensure_lookup_table()

    # Group faces by spatial-position connectivity (preserving UV/sharp seam split vertices intact).
    def _pos_key(co):
        return (int(round(co.x * 2000)), int(round(co.y * 2000)), int(round(co.z * 2000)))

    key_to_faces = {}
    for f in bm_src.faces:
        for v in f.verts:
            key_to_faces.setdefault(_pos_key(v.co), []).append(f)

    visited = set()
    drawer_faces = None
    drawer_bbox = None
    for f in bm_src.faces:
        if f.index in visited:
            continue
        stack = [f]
        comp = []
        visited.add(f.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for v in cur.verts:
                for nb in key_to_faces[_pos_key(v.co)]:
                    if nb.index not in visited:
                        visited.add(nb.index)
                        stack.append(nb)
        xs = [v.co.x for cf in comp for v in cf.verts]
        ys = [v.co.y for cf in comp for v in cf.verts]
        zs = [v.co.z for cf in comp for v in cf.verts]
        w_x = max(xs) - min(xs)
        h_z = max(zs) - min(zs)
        # Match the top full-width drawer island (scaled 1.40: width ~0.85m, height ~0.069m, z_bl ~0.221..0.290, front y_bl < -0.14)
        if w_x > 0.72 and 0.045 < h_z < 0.095 and min(zs) >= 0.200 and max(zs) <= 0.312 and max(ys) < -0.12:
            drawer_faces = comp
            drawer_bbox = (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))
            break

    if not drawer_faces:
        bm_src.free()
        raise RuntimeError("Could not locate top full-width drawer island in metal_tool_chest")

    x0, x1, y0_bl, y1_bl, z0_bl, z1_bl = drawer_bbox
    d_cx = 0.5 * (x0 + x1)
    d_cy_gltf = 0.5 * (z0_bl + z1_bl)
    d_front_z_gltf = -y0_bl  # frontmost face in glTF +Z
    d_w = x1 - x0
    d_h = z1_bl - z0_bl
    pivot_bl = Vector(g2b(d_cx, d_cy_gltf, d_front_z_gltf))

    # Build drawer front mesh keeping exact Poly Haven UVs & material, centered at drawer local pivot
    drawer_set = set(drawer_faces)
    bm_front = bmesh.new()
    src_uv = bm_src.loops.layers.uv.active
    dst_uv = bm_front.loops.layers.uv.verify()
    vmap = {}
    for f in drawer_faces:
        nverts = []
        for v in f.verts:
            nv = vmap.get(v.index)
            if nv is None:
                nv = bm_front.verts.new(v.co - pivot_bl)
                vmap[v.index] = nv
            nverts.append(nv)
        nf = bm_front.faces.new(nverts)
        nf.material_index = f.material_index
        nf.smooth = f.smooth
        if src_uv is not None:
            for slp, dlp in zip(f.loops, nf.loops):
                dlp[dst_uv].uv = slp[src_uv].uv.copy()

    me_front = bpy.data.meshes.new("_ph_drawer_front")
    bm_front.to_mesh(me_front)
    bm_front.free()
    for m in me.materials:
        me_front.materials.append(m)
    drawer_front_obj = bpy.data.objects.new("_ph_drawer_front", me_front)
    bpy.context.collection.objects.link(drawer_front_obj)

    # Delete extracted drawer faces from chest_body and write back
    bmesh.ops.delete(bm_src, geom=list(drawer_set), context="FACES")
    bm_src.to_mesh(me)
    bm_src.free()
    me.update()

    # Dark charcoal interior cabinet bay liner inside chest_body behind the extracted drawer opening
    bay_bm = bmesh.new()
    bay_w = d_w + 0.014
    bay_h = d_h + 0.006
    bay_depth = 0.35
    bay_z_front = d_front_z_gltf - 0.032
    bay_z_mid = bay_z_front - bay_depth * 0.5
    t_bay = 0.004
    bm_box(bay_bm, (d_cx, d_cy_gltf - bay_h * 0.5, bay_z_mid), (bay_w, t_bay, bay_depth), mat_idx=0)  # cavity floor
    bm_box(bay_bm, (d_cx, d_cy_gltf + bay_h * 0.5, bay_z_mid), (bay_w, t_bay, bay_depth), mat_idx=0)  # cavity ceiling
    bm_box(bay_bm, (d_cx - bay_w * 0.5, d_cy_gltf, bay_z_mid), (t_bay, bay_h, bay_depth), mat_idx=0)  # left wall
    bm_box(bay_bm, (d_cx + bay_w * 0.5, d_cy_gltf, bay_z_mid), (t_bay, bay_h, bay_depth), mat_idx=0)  # right wall
    bm_box(bay_bm, (d_cx, d_cy_gltf, bay_z_front - bay_depth), (bay_w, bay_h, t_bay), mat_idx=0)      # back wall
    chest_bay_liner = finish_obj("_ph_chest_bay_liner", bay_bm, [mats["dark_iron"]], uv_scale=3.0, smooth_angle=35.0)

    # Recessed inner steel drawer box, side ball-bearing glides, rubber mat & laid-in mechanic's tools
    # Material indices: 0=tool_red, 1=dark_iron, 2=rubber_black, 3=brushed_stainless, 4=chrome, 5=oil_yellow, 6=aged_brass
    in_bm = bmesh.new()
    box_w = d_w - 0.036  # ~0.817m inner width
    box_d = 0.330        # extends backward into cabinet from z=-0.018 to z=-0.348
    box_h = d_h - 0.012  # ~0.057m wall height
    wall_t = 0.0045
    y_bot = -d_h * 0.5 + 0.004
    z_rear = -0.018 - box_d
    z_mid = -0.018 - box_d * 0.5

    # Sheet-steel drawer pan (bottom, left/right walls, rear wall)
    bm_box(in_bm, (0.0, y_bot, z_mid), (box_w, wall_t, box_d), mat_idx=1)
    bm_box(in_bm, (-box_w * 0.5, y_bot + box_h * 0.5, z_mid), (wall_t, box_h, box_d), mat_idx=0)
    bm_box(in_bm, (+box_w * 0.5, y_bot + box_h * 0.5, z_mid), (wall_t, box_h, box_d), mat_idx=0)
    bm_box(in_bm, (0.0, y_bot + box_h * 0.5, z_rear), (box_w, box_h, wall_t), mat_idx=0)
    # Brushed steel telescoping ball-bearing slide tracks along both exterior drawer sides
    for sx in (-box_w * 0.5 - 0.0055, +box_w * 0.5 + 0.0055):
        bm_box(in_bm, (sx, y_bot + box_h * 0.45, z_mid), (0.007, 0.022, box_d - 0.015), mat_idx=3)
        bm_box(in_bm, (sx + (0.003 if sx > 0 else -0.003), y_bot + box_h * 0.45, z_mid), (0.003, 0.010, box_d - 0.030), mat_idx=4)

    # Anti-slip ribbed black rubber drawer liner mat
    mat_y = y_bot + wall_t * 0.5 + 0.002
    bm_box(in_bm, (0.0, mat_y, z_mid), (box_w - 0.012, 0.003, box_d - 0.012), mat_idx=2)
    floor_y = mat_y + 0.0018

    # Left half: Red socket organizer rail + 10 graduated chrome metric sockets (8mm..19mm)
    rail_z = -0.105
    bm_box(in_bm, (-0.21, floor_y + 0.004, rail_z), (0.31, 0.008, 0.022), mat_idx=0)
    for si in range(10):
        sx = -0.345 + si * 0.030
        r_sk = 0.0072 + si * 0.00072
        h_sk = 0.024 + si * 0.0014
        bm_cyl(in_bm, (sx, floor_y + 0.007 + h_sk * 0.5, rail_z), r_sk, r_sk, h_sk, axis="Y", segs=14, mat_idx=4)
        bm_cyl(in_bm, (sx, floor_y + 0.007 + h_sk * 0.22, rail_z), r_sk + 0.0007, r_sk + 0.0007, 0.0035, axis="Y", segs=14, mat_idx=1)

    # 3/8" chrome drive extension bar + deep spark plug socket lying parallel behind socket rail
    bm_cyl(in_bm, (-0.24, floor_y + 0.007, -0.185), 0.0055, 0.0055, 0.175, axis="X", segs=12, mat_idx=4)
    bm_cyl(in_bm, (-0.332, floor_y + 0.0085, -0.185), 0.0095, 0.0095, 0.022, axis="X", segs=12, mat_idx=4)
    bm_box(in_bm, (-0.148, floor_y + 0.007, -0.185), (0.012, 0.0095, 0.0095), mat_idx=4)
    bm_cyl(in_bm, (-0.09, floor_y + 0.0115, -0.185), 0.0115, 0.0115, 0.056, axis="X", segs=14, mat_idx=4)
    bm_cyl(in_bm, (-0.09, floor_y + 0.0115, -0.185), 0.0122, 0.0122, 0.006, axis="X", segs=14, mat_idx=2)

    # Center: 2 flat brushed-steel combination wrenches + folded brass feeler gauge set
    for wy_i, (wx_c, wz_c, wlen, wyaw) in enumerate(((+0.01, -0.095, 0.17, 0.14), (+0.05, -0.145, 0.145, -0.10))):
        bm_box(in_bm, (wx_c, floor_y + 0.004, wz_c), (0.013, 0.0055, wlen), rot_euler_gltf=(0.0, wyaw, 0.0), mat_idx=3)
        sx_e, sz_e = math.sin(wyaw) * wlen * 0.52, math.cos(wyaw) * wlen * 0.52
        bm_cyl(in_bm, (wx_c + sx_e, floor_y + 0.0045, wz_c + sz_e), 0.013, 0.013, 0.007, axis="Y", segs=12, mat_idx=3)
        bm_cyl(in_bm, (wx_c - sx_e, floor_y + 0.0045, wz_c - sz_e), 0.011, 0.011, 0.007, axis="Y", segs=12, mat_idx=3)
    # Brass feeler gauge pack near front center
    bm_beveled_box(in_bm, (-0.03, floor_y + 0.006, -0.052), (0.088, 0.010, 0.016), bevel_w=0.002, segs=1, rot_euler_gltf=(0.0, 0.22, 0.0), mat_idx=6)

    # Right half: 3 detailed mechanic's screwdrivers (red, yellow, charcoal handles) laid along Z so they show immediately on pull
    sd_specs = [
        (+0.165, -0.145, 0.092, 0.125, 0, 0.04),   # red handle Phillips
        (+0.235, -0.140, 0.086, 0.105, 5, -0.05),  # amber-yellow handle slotted
        (+0.305, -0.135, 0.078, 0.088, 1, 0.08),   # charcoal handle stubby
    ]
    for sx_d, sz_d, h_len, s_len, h_mat, yaw_sd in sd_specs:
        # Handle sits toward front (+Z) so grabbing/seeing handles happens even at half-open pull
        ux_s, uz_s = math.sin(yaw_sd), math.cos(yaw_sd)
        hc_x, hc_z = sx_d + ux_s * (s_len * 0.5), sz_d + uz_s * (s_len * 0.5)
        sc_x, sc_z = sx_d - ux_s * (h_len * 0.5), sz_d - uz_s * (h_len * 0.5)
        bm_cyl(in_bm, (hc_x, floor_y + 0.013, hc_z), 0.013, 0.011, h_len, axis="Z", segs=8, rot_euler_gltf=(0.0, yaw_sd, 0.0), mat_idx=h_mat)
        # Chrome bolster ring between handle and steel blade
        bx_c = sx_d + ux_s * (s_len * 0.5 - h_len * 0.5 - 0.005)
        bz_c = sz_d + uz_s * (s_len * 0.5 - h_len * 0.5 - 0.005)
        bm_cyl(in_bm, (bx_c, floor_y + 0.011, bz_c), 0.0075, 0.0075, 0.012, axis="Z", segs=12, rot_euler_gltf=(0.0, yaw_sd, 0.0), mat_idx=4)
        # Brushed steel shaft
        bm_cyl(in_bm, (sc_x, floor_y + 0.009, sc_z), 0.0034, 0.0034, s_len, axis="Z", segs=10, rot_euler_gltf=(0.0, yaw_sd, 0.0), mat_idx=3)

    drawer_inner_obj = finish_obj(
        "_ph_drawer_inner",
        in_bm,
        [mats["tool_red"], mats["dark_iron"], mats["rubber_black"], mats["brushed_stainless"], mats["chrome"], mats["oil_yellow"], mats["aged_brass"]],
        uv_scale=4.0,
        smooth_angle=35.0,
    )
    drawer_obj = _join_objects_into(
        "red_tool_chest_drawer_0",
        [drawer_front_obj, drawer_inner_obj],
        loc_gltf=(d_cx, d_cy_gltf, d_front_z_gltf),
        rot_euler=(0.0, 0.0, 0.0),
    )
    drawer_obj["dynamic"] = True
    drawer_obj["pullAxis"] = "z"
    drawer_obj["pullMax"] = 0.24
    return drawer_obj, chest_bay_liner


def _build_articulated_pedestal_fan(mats):
    """Articulated pedestal fan by the right-wall shelving, split into 3 clean runtime-animatable nodes:
      - prop_fan_base: floor base, telescoping stand pole, neck collar at (2.55, 0.0, -0.82)
      - prop_fan_head: child of prop_fan_base at neck pivot (0.0, 0.88, 0.0), oscillates around local +Y (rotation.y)
      - prop_fan_blades: child of prop_fan_head at hub center (0.095, 0.10, 0.0), spins around local +X (rotation.x)
    """
    fx, fz = 2.55, -0.82
    neck_y = 0.88
    hub_local = (0.095, 0.10, 0.0)
    fdir = Vector((-0.95, 0.0, -0.30)).normalized()
    fan_yaw = math.atan2(-fdir.z, fdir.x)
    fan_mats = [mats["dark_iron"], mats["brushed_stainless"], mats["rubber_black"], mats["chrome"]]

    # 1. prop_fan_base: grounded weighted base, telescoping chrome stand, height collar, neck swivel collar & power cord
    bm_base = bmesh.new()
    bm_cyl(bm_base, (0.0, 0.003, 0.0), 0.178, 0.178, 0.006, axis="Y", segs=32, mat_idx=2)     # rubber anti-slip base pad
    bm_cyl(bm_base, (0.0, 0.020, 0.0), 0.175, 0.162, 0.030, axis="Y", segs=32, mat_idx=0)     # weighted cast-iron base
    bm_cyl(bm_base, (0.0, 0.044, 0.0), 0.042, 0.030, 0.022, axis="Y", segs=16, mat_idx=0)     # base column flange
    bm_cyl(bm_base, (0.0, 0.370, 0.0), 0.0185, 0.0185, 0.660, axis="Y", segs=16, mat_idx=1)   # lower outer stand tube
    bm_cyl(bm_base, (0.0, 0.700, 0.0), 0.024, 0.024, 0.038, axis="Y", segs=16, mat_idx=0)     # height adjustment collar
    bm_cyl(bm_base, (0.0, 0.790, 0.0), 0.0145, 0.0145, 0.180, axis="Y", segs=14, mat_idx=3)   # telescoping inner chrome pole
    bm_cyl(bm_base, (0.0, 0.874, 0.0), 0.021, 0.019, 0.022, axis="Y", segs=16, mat_idx=0)     # neck pivot collar
    # Short grounded rubber power cord exiting rear of base toward east wall
    cord_pts = [(0.165, 0.009, 0.045), (0.28, 0.006, 0.08), (0.45, 0.005, 0.04), (0.62, 0.005, -0.02)]
    bm_tube_gltf(bm_base, cord_pts, 0.0042, segs=8, mat_idx=2)
    base_obj = finish_obj("prop_fan_base", bm_base, fan_mats, loc_gltf=(fx, 0.0, fz), uv_scale=3.0, smooth_angle=35.0)
    base_obj["dynamic"] = True

    # 2. prop_fan_head: neck swivel cup, tilt yoke, motor housing, oscillation pull-knob, front/rear wire guards & badge.
    #    Local frame: +X forward (airstream), +Y up (oscillation axis), +Z lateral right.
    bm_head = bmesh.new()
    hx, hy, hz = hub_local
    bm_cyl(bm_head, (0.0, 0.014, 0.0), 0.020, 0.020, 0.028, axis="Y", segs=16, mat_idx=0)            # neck swivel sleeve
    bm_box(bm_head, (0.0, 0.052, 0.0), (0.034, 0.068, 0.024), mat_idx=0)                              # tilt yoke
    bm_cyl(bm_head, (0.0, 0.042, 0.019), 0.011, 0.011, 0.014, axis="Z", segs=14, mat_idx=2)           # tilt lock thumbscrew
    bm_cyl(bm_head, (-0.018, hy, 0.0), 0.072, 0.060, 0.124, axis="X", segs=24, mat_idx=0)             # motor housing
    bm_cyl(bm_head, (-0.090, hy, 0.0), 0.058, 0.040, 0.030, axis="X", segs=24, mat_idx=0)             # rear motor cap
    bm_cyl(bm_head, (+0.046, hy, 0.0), 0.046, 0.046, 0.010, axis="X", segs=20, mat_idx=0)             # front motor collar
    # Oscillation pull-knob rising cleanly out of top-rear motor housing
    bm_cyl(bm_head, (-0.056, hy + 0.072, 0.0), 0.0042, 0.0042, 0.024, axis="Y", segs=10, mat_idx=3)
    bm_cyl(bm_head, (-0.056, hy + 0.086, 0.0), 0.0105, 0.0095, 0.014, axis="Y", segs=14, mat_idx=2)

    # Rear & front domed chrome wire cages centered around hub_local = (0.095, 0.10, 0.0)
    R_G = 0.225
    for front in (True, False):
        base_u = hx + (0.045 if front else -0.050)
        dome = 0.035 if front else 0.012

        def g_u(r):
            return base_u + (dome if front else -dome) * (1.0 - (r / R_G) ** 2)

        for r_ring in (0.225, 0.185, 0.145, 0.105, 0.065):
            pts = [(g_u(r_ring), hy + r_ring * math.sin(2 * math.pi * i / 40), r_ring * math.cos(2 * math.pi * i / 40)) for i in range(41)]
            bm_tube_gltf(bm_head, pts, 0.0019, segs=4, mat_idx=1)
        for k_w in range(28):
            th = 2 * math.pi * k_w / 28
            pts = [(g_u(r), hy + r * math.sin(th), r * math.cos(th)) for r in (0.045, 0.10, 0.16, 0.225)]
            bm_tube_gltf(bm_head, pts, 0.0015, segs=4, mat_idx=1)

    rim = [(hx, hy + 0.229 * math.sin(2 * math.pi * i / 48), 0.229 * math.cos(2 * math.pi * i / 48)) for i in range(49)]
    bm_tube_gltf(bm_head, rim, 0.0045, segs=6, mat_idx=1)                                             # outer rim clip
    bm_cyl(bm_head, (hx + 0.083, hy, 0.0), 0.042, 0.042, 0.006, axis="X", segs=24, mat_idx=3)         # center chrome badge

    head_obj = finish_obj("prop_fan_head", bm_head, fan_mats, loc_gltf=(0.0, neck_y, 0.0), uv_scale=3.0, smooth_angle=35.0)
    head_obj.rotation_euler = (0.0, 0.0, fan_yaw)
    head_obj.parent = base_obj
    head_obj.matrix_parent_inverse.identity()
    head_obj["dynamic"] = True
    head_obj["oscillateAxis"] = "y"
    head_obj["baseYawRad"] = float(round(fan_yaw, 5))

    # 3. prop_fan_blades: motor shaft stub, spinner hub & 3 pitched swept blades centered at (0, 0, 0).
    #    EXACT SPIN AXIS: local +X (Three.js prop_fan_blades.rotation.x += dt * omega).
    bm_blades = bmesh.new()
    bm_cyl(bm_blades, (-0.032, 0.0, 0.0), 0.0065, 0.0065, 0.046, axis="X", segs=12, mat_idx=3)        # motor shaft stub
    bm_cyl(bm_blades, (+0.002, 0.0, 0.0), 0.032, 0.025, 0.038, axis="X", segs=18, mat_idx=0)          # central blade hub
    bm_cyl(bm_blades, (+0.024, 0.0, 0.0), 0.024, 0.012, 0.010, axis="X", segs=18, mat_idx=3)          # spinner nose cap
    for k_b in range(3):
        a0 = 2 * math.pi * k_b / 3 + 0.4
        grid = []
        for r in (0.032, 0.078, 0.128, 0.172, 0.198):
            half = 0.22 + 0.42 * (r - 0.032) / 0.166
            row = []
            for t in (-1.0, -0.33, 0.33, 1.0):
                th = a0 + t * half
                row.append((-0.006 + 0.021 * t, r * math.sin(th), r * math.cos(th)))
            grid.append(row)
        for side in (0.0, 0.0025):
            vs = [[bm_blades.verts.new(g2b(p[0] + side, p[1], p[2])) for p in row] for row in grid]
            for i in range(len(vs) - 1):
                for j in range(len(vs[0]) - 1):
                    quad = (vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j])
                    f = bm_blades.faces.new(quad if side == 0.0 else tuple(reversed(quad)))
                    f.material_index = 1

    blades_obj = finish_obj("prop_fan_blades", bm_blades, fan_mats, loc_gltf=hub_local, uv_scale=3.0, smooth_angle=35.0)
    blades_obj.parent = head_obj
    blades_obj.matrix_parent_inverse.identity()
    blades_obj["dynamic"] = True
    blades_obj["spinAxis"] = "x"

    return [base_obj, head_obj, blades_obj]


def _build_garage_door_opener(mats):
    """Build a 1990s chain-drive garage door opener motor unit hung from the ceiling joists, galvanized steel T-rail
    bolted to the door header above the torsion springs, drive chain + front idler pulley + trolley carriage +
    curved J-arm (strictly above y=2.28 so dynamic garage_door_panel_0..3 stay 100% clear!), red emergency release
    pull-cord & T-handle (y>=1.98, strictly above BAND_MAX_Y=1.90), lower track safety photo-eyes & wall push-button."""
    # Mat indices: 0=galv_steel, 1=opener_housing, 2=opener_lens, 3=dark_iron, 4=tool_red,
    #              5=rubber_black, 6=romex_white, 7=aged_brass, 8=coolant_bottle (green photo-eye LED)
    bm = bmesh.new()
    joist_y = 2.765
    motor_y = 2.500
    motor_z = -0.105

    # 1. 1990s Chain-Drive Opener Motor Chassis + Side Cooling Louvers + Front Frosted Polycarbonate Light Cover
    bm_beveled_box(bm, (0.0, motor_y, motor_z), (0.340, 0.165, 0.360), bevel_w=0.010, segs=2, mat_idx=1)
    # Recessed dark steel top drive-motor bezel & stamped side louver vents
    bm_beveled_box(bm, (0.0, motor_y + 0.086, motor_z + 0.015), (0.280, 0.014, 0.300), bevel_w=0.003, segs=1, mat_idx=3)
    for sx in (-1, 1):
        for kz in range(5):
            bm_box(bm, (sx * 0.171, motor_y + 0.008, motor_z - 0.11 + kz * 0.044), (0.004, 0.068, 0.014), mat_idx=3)
    # Frosted milky-white polycarbonate front light diffuser lens (+Z face toward garage door)
    bm_beveled_box(bm, (0.0, motor_y - 0.004, motor_z + 0.205), (0.312, 0.138, 0.056), bevel_w=0.012, segs=2, mat_idx=2)
    # Top drive sprocket spindle & galvanized chain-guard hood
    bm_cyl(bm, (0.0, motor_y + 0.106, motor_z + 0.115), 0.036, 0.036, 0.032, axis="Y", segs=18, mat_idx=3)
    bm_beveled_box(bm, (0.0, motor_y + 0.118, motor_z + 0.115), (0.110, 0.012, 0.115), bevel_w=0.003, segs=1, mat_idx=0)
    # Rear white low-voltage terminal strip + force adjustment dials
    bm_box(bm, (0.0, motor_y + 0.018, motor_z - 0.182), (0.120, 0.034, 0.008), mat_idx=6)
    for dx_adj in (-0.085, +0.085):
        bm_cyl(bm, (dx_adj, motor_y - 0.025, motor_z - 0.182), 0.010, 0.010, 0.008, axis="Z", segs=12, mat_idx=7)

    # 2. Punched Galvanized Steel Angle-Iron Ceiling Hanger Kit anchored cleanly to joists (y=2.765)
    for sx in (-1, 1):
        hx = sx * 0.182
        # Vertical L-angle drop straps at rear joist (z=-0.105) & front brace to joist (z=+0.3012)
        bm_box(bm, (hx, (motor_y + joist_y) * 0.5, motor_z - 0.015), (0.004, joist_y - motor_y + 0.02, 0.032), mat_idx=0)
        bm_box(bm, (hx - sx * 0.014, (motor_y + joist_y) * 0.5, motor_z - 0.030), (0.030, joist_y - motor_y + 0.02, 0.004), mat_idx=0)
        # Top lag-bolt flange flat against joist bottom
        bm_box(bm, (hx, joist_y - 0.003, motor_z - 0.015), (0.044, 0.006, 0.044), mat_idx=0)
        # Diagonal 45-deg sway brace up to joist at x = sx * 0.44
        sway_pts = [(hx, motor_y + 0.055, motor_z - 0.015), (sx * 0.44, joist_y - 0.004, motor_z - 0.015)]
        bm_tube_gltf(bm, sway_pts, 0.0065, segs=6, mat_idx=0)
        # Front angled hanger strap from front motor corner up to next joist (+0.3012)
        f_pts = [(hx, motor_y + 0.065, motor_z + 0.150), (hx, joist_y - 0.004, +0.3012)]
        bm_tube_gltf(bm, f_pts, 0.0065, segs=6, mat_idx=0)
    # Cross-spreader bar across top of motor housing
    bm_box(bm, (0.0, motor_y + 0.088, motor_z - 0.015), (0.388, 0.005, 0.032), mat_idx=0)

    # Ceiling duplex power outlet box on joist + black 3-prong power cord looping smoothly from opener motor!
    out_x, out_y, out_z = +0.28, joist_y - 0.032, -0.105
    bm_beveled_box(bm, (out_x, out_y, out_z), (0.072, 0.064, 0.048), bevel_w=0.003, segs=1, mat_idx=0)
    bm_box(bm, (out_x, out_y - 0.033, out_z), (0.064, 0.004, 0.042), mat_idx=6)  # ivory outlet faceplate
    bm_cyl(bm, (out_x - 0.014, out_y - 0.046, out_z), 0.012, 0.011, 0.022, axis="Y", segs=10, mat_idx=5)  # molded plug
    cord_pts = [
        (+0.095, motor_y + 0.085, motor_z - 0.06),
        (+0.165, motor_y + 0.145, motor_z - 0.08),
        (+0.225, motor_y + 0.115, motor_z - 0.11),
        (out_x - 0.014, out_y - 0.056, out_z),
    ]
    bm_tube_gltf(bm, cord_pts, 0.0048, segs=8, mat_idx=5)

    # 3. Galvanized Steel Inverted-T Rail (x=0.0, y=2.548, z=+0.06..+3.105), Header Wall Bracket, Roller Chain,
    #    Front Idler Pulley, Trolley Carriage, Curved J-Arm & Red Emergency Release Pull-Cord!
    rail_y = 2.548
    rail_z0, rail_z1 = motor_z + 0.14, 3.106
    rail_len = rail_z1 - rail_z0
    rail_zc = (rail_z0 + rail_z1) * 0.5
    # Inverted-T cross section: wide bottom flange + tall center web + rolled top rib
    bm_box(bm, (0.0, rail_y - 0.020, rail_zc), (0.046, 0.005, rail_len), mat_idx=0)
    bm_box(bm, (0.0, rail_y, rail_zc), (0.007, 0.040, rail_len), mat_idx=0)
    bm_box(bm, (0.0, rail_y + 0.020, rail_zc), (0.018, 0.005, rail_len), mat_idx=0)
    # Mid-span rail stiffening hanger clip up to joist at z = +1.5204
    bm_box(bm, (0.0, (rail_y + joist_y) * 0.5, +1.5204), (0.026, joist_y - rail_y, 0.004), mat_idx=0)

    # Heavy galvanized steel Header Wall Bracket bolted flush onto wood header pad above torsion springs (z=3.110)
    bm_beveled_box(bm, (0.0, rail_y, 3.108), (0.145, 0.125, 0.008), bevel_w=0.002, segs=1, mat_idx=0)
    for sx in (-1, 1):
        bm_box(bm, (sx * 0.032, rail_y, 3.076), (0.005, 0.062, 0.064), mat_idx=0)
        for dy_b in (-0.042, +0.042):
            bm_cyl(bm, (sx * 0.052, rail_y + dy_b, 3.102), 0.0065, 0.0065, 0.008, axis="Z", segs=6, mat_idx=3)
    bm_cyl(bm, (0.0, rail_y, 3.062), 0.0055, 0.0055, 0.078, axis="X", segs=10, mat_idx=3)  # clevis pin

    # Front Idler Pulley Wheel + Twin Roller-Chain Return Strands along T-rail
    bm_cyl(bm, (0.0, rail_y, 3.038), 0.029, 0.029, 0.012, axis="Y", segs=20, mat_idx=3)
    bm_cyl(bm, (0.0, rail_y, 3.038), 0.008, 0.008, 0.024, axis="Y", segs=10, mat_idx=0)
    for sx_c in (-0.026, +0.026):
        bm_tube_gltf(bm, [(sx_c, rail_y + 0.002, motor_z + 0.12), (sx_c, rail_y + 0.002, 3.038)], 0.0036, segs=6, mat_idx=3)

    # Cast-Iron & Galvanized Trolley Carriage + Brass Chain Turnbuckle + Curved J-Arm (clear above y=2.28!)
    tr_z = 2.76
    bm_beveled_box(bm, (0.0, rail_y - 0.024, tr_z), (0.072, 0.044, 0.155), bevel_w=0.004, segs=1, mat_idx=3)
    bm_box(bm, (0.0, rail_y - 0.006, tr_z), (0.064, 0.024, 0.120), mat_idx=0)
    bm_cyl(bm, (+0.026, rail_y + 0.002, tr_z - 0.12), 0.0065, 0.0065, 0.055, axis="Z", segs=8, mat_idx=7)  # brass turnbuckle
    # Curved steel drawbar J-arm curving cleanly from trolley down toward top door reinforcement bracket (stops at y=2.295!)
    j_arm_pts = [
        (0.0, rail_y - 0.044, tr_z + 0.03),
        (0.0, rail_y - 0.110, tr_z + 0.11),
        (0.0, rail_y - 0.190, tr_z + 0.21),
        (0.0, 2.295, 3.015),
    ]
    bm_tube_gltf(bm, j_arm_pts, 0.0085, segs=8, mat_idx=0)
    # Emergency Release Lever + Red Nylon Pull-Cord + Iconic Molded Red Plastic T-Handle (y=1.99, strictly > BAND_MAX_Y=1.90!)
    bm_box(bm, (0.0, rail_y - 0.052, tr_z - 0.02), (0.012, 0.046, 0.016), rot_euler_gltf=(0.25, 0.0, 0.0), mat_idx=0)
    pull_pts = [
        (0.0, rail_y - 0.072, tr_z - 0.025),
        (0.006, 2.34, tr_z - 0.020),
        (-0.004, 2.18, tr_z - 0.028),
        (0.0, 2.005, tr_z - 0.024),
    ]
    bm_tube_gltf(bm, pull_pts, 0.0024, segs=6, mat_idx=4)
    bm_beveled_box(bm, (0.0, 1.992, tr_z - 0.024), (0.078, 0.020, 0.015), bevel_w=0.004, segs=1, mat_idx=4)
    bm_cyl(bm, (0.0, 2.006, tr_z - 0.024), 0.007, 0.009, 0.018, axis="Y", segs=10, mat_idx=4)

    # 4. Lower-Track Safety Photo-Eye Infrared Sensors (y=0.155 < BAND_MIN_Y=0.22!) + Stapled Bell-Wire to Motor
    for sx in (-1, 1):
        px = sx * 2.470
        bm_box(bm, (px + sx * 0.022, 0.155, 3.020), (0.044, 0.024, 0.004), mat_idx=0)  # L-bracket clamped to track
        bm_beveled_box(bm, (px, 0.155, 3.005), (0.026, 0.036, 0.044), bevel_w=0.003, segs=1, mat_idx=5)  # sensor body
        bm_cyl(bm, (px - sx * 0.014, 0.155, 3.005), 0.0085, 0.0085, 0.006, axis="X", segs=12, mat_idx=3)  # IR lens
        bm_cyl(bm, (px, 0.175, 3.005), 0.0035, 0.0035, 0.004, axis="Y", segs=8, mat_idx=8 if sx > 0 else 7)  # green/amber LED
        # Thin white twisted bell-wire stapled cleanly up wood jamb to header & across to T-rail
        bw_pts = [
            (px, 0.175, 3.025),
            (sx * 2.535, 0.22, 3.098),
            (sx * 2.535, 2.54, 3.098),
            (sx * 0.04, 2.56, 3.098),
        ]
        bm_tube_gltf(bm, bw_pts, 0.0018, segs=5, mat_idx=6)

    # 5. Wall-Mounted Garage Door Opener Push-Button on East Wall beside House Door Switch + Bell-Wire
    sw_x, sw_y, sw_z = 3.388, 1.44, +0.18
    bm_beveled_box(bm, (sw_x, sw_y, sw_z), (0.020, 0.095, 0.052), bevel_w=0.003, segs=1, mat_idx=6)
    bm_beveled_box(bm, (sw_x - 0.011, sw_y + 0.014, sw_z), (0.008, 0.034, 0.028), bevel_w=0.002, segs=1, mat_idx=2)  # lit button
    bm_box(bm, (sw_x - 0.010, sw_y - 0.024, sw_z), (0.006, 0.014, 0.018), mat_idx=3)  # light/lock slide button
    sw_wire = [
        (sw_x, sw_y + 0.048, sw_z),
        (3.392, joist_y - 0.006, sw_z),
        (3.392, joist_y - 0.006, +0.3012),
        (0.18, joist_y - 0.006, +0.3012),
        (0.06, motor_y + 0.04, motor_z - 0.16),
    ]
    bm_tube_gltf(bm, sw_wire, 0.0020, segs=5, mat_idx=6)

    opener_mats = [
        mats["brushed_stainless"], mats["opener_housing"], mats["opener_lens"], mats["dark_iron"],
        mats["tool_red"], mats["rubber_black"], mats["romex_white"], mats["aged_brass"], mats["coolant_bottle"],
    ]
    return finish_obj("garage_door_opener", bm, opener_mats, uv_scale=2.5, smooth_angle=35.0)


def _build_garage_floor_jack_and_stands(mats):
    """Build a heavy red 3-ton hydraulic floor jack + pair of 3-ton cast-iron/red steel jack stands parked neatly
    against the North brick wall between the car nose and workbench (x=-1.68..-0.52, z=-3.09..-2.80), strictly clear
    of the sedan bumper (z=-2.226), under_car_front camera eye (-2.20, -2.74), workbench (-0.20), and all walk paths."""
    # Mat indices: 0=tool_red, 1=dark_iron, 2=chrome, 3=rubber_black, 4=galv_steel, 5=tig_weld
    bm = bmesh.new()

    # 1. Heavy Red Hydraulic Floor Jack at (-0.96, 0.0, -2.93), aligned along X (front saddle -X, handle leaning near North wall!)
    jx0, jz0 = -0.96, -2.93
    # Twin flanged stamped crimson side chassis plates (front low nose -> tall rear cylinder bay)
    for sz_s in (-0.102, +0.102):
        bm_beveled_box(bm, (jx0 - 0.14, 0.056, jz0 + sz_s), (0.32, 0.072, 0.014), bevel_w=0.003, segs=1, mat_idx=0)
        bm_beveled_box(bm, (jx0 + 0.13, 0.088, jz0 + sz_s), (0.30, 0.128, 0.016), bevel_w=0.003, segs=1, mat_idx=0)
        # Rolled top flange lip along side plates
        bm_box(bm, (jx0 + 0.13, 0.153, jz0 + sz_s), (0.29, 0.006, 0.026), mat_idx=0)
        bm_box(bm, (jx0 - 0.14, 0.094, jz0 + sz_s), (0.31, 0.006, 0.024), mat_idx=0)
        # Exposed steel cross-tie hex bolt heads along outer side plates
        for bx_f, by_f in ((-0.26, 0.040), (-0.08, 0.068), (+0.10, 0.122), (+0.23, 0.072)):
            bm_cyl(bm, (jx0 + bx_f, by_f, jz0 + sz_s + (0.010 if sz_s > 0 else -0.010)), 0.009, 0.009, 0.008, axis="Z", segs=6, mat_idx=4)
    # Heavy solid steel front wide load wheels (r=0.036) on full-width front axle
    bm_cyl(bm, (jx0 - 0.24, 0.036, jz0), 0.010, 0.010, 0.305, axis="Z", segs=12, mat_idx=4)
    for sz_w in (-0.130, +0.130):
        bm_cyl(bm, (jx0 - 0.24, 0.036, jz0 + sz_w), 0.036, 0.036, 0.034, axis="Z", segs=20, mat_idx=1)
        bm_cyl(bm, (jx0 - 0.24, 0.036, jz0 + sz_w + (0.018 if sz_w > 0 else -0.018)), 0.015, 0.015, 0.004, axis="Z", segs=14, mat_idx=2)
    # Rear 360-deg swivel caster brackets + cast-iron caster wheels (r=0.024)
    for sz_c in (-0.098, +0.098):
        bm_box(bm, (jx0 + 0.25, 0.056, jz0 + sz_c), (0.036, 0.036, 0.034), mat_idx=4)
        bm_cyl(bm, (jx0 + 0.27, 0.024, jz0 + sz_c), 0.024, 0.024, 0.022, axis="Z", segs=16, mat_idx=1)
    # Cross-tie steel rods bracing the frame
    for bx_t, by_t in ((-0.08, 0.068), (+0.18, 0.058)):
        bm_cyl(bm, (jx0 + bx_t, by_t, jz0), 0.011, 0.011, 0.215, axis="Z", segs=10, mat_idx=4)
    # Dark cast-iron hydraulic pump power-unit cylinder + chrome ram piston + dual return springs
    bm_cyl(bm, (jx0 + 0.14, 0.072, jz0), 0.034, 0.034, 0.195, axis="X", segs=18, mat_idx=1)
    bm_cyl(bm, (jx0 + 0.01, 0.072, jz0), 0.016, 0.016, 0.115, axis="X", segs=14, mat_idx=2)
    for sz_sp in (-0.056, +0.056):
        bm_cyl(bm, (jx0 + 0.04, 0.095, jz0 + sz_sp), 0.009, 0.009, 0.145, axis="X", segs=10, mat_idx=4)
    # Articulated crimson steel lifting arm + twin parallel leveling linkage rods + cast-iron notched circular saddle!
    bm_beveled_box(bm, (jx0 - 0.05, 0.112, jz0), (0.34, 0.042, 0.072), rot_euler_gltf=(0.0, 0.0, -0.10), bevel_w=0.005, segs=1, mat_idx=0)
    for sz_lk in (-0.052, +0.052):
        bm_box(bm, (jx0 - 0.08, 0.082, jz0 + sz_lk), (0.30, 0.014, 0.006), rot_euler_gltf=(0.0, 0.0, -0.06), mat_idx=4)
    # Circular cast-iron notched lifting saddle (r=0.056) with ribbed black rubber pad
    sad_x, sad_y = jx0 - 0.21, 0.136
    bm_cyl(bm, (sad_x, sad_y - 0.014, jz0), 0.022, 0.022, 0.026, axis="Y", segs=14, mat_idx=1)
    bm_cyl(bm, (sad_x, sad_y, jz0), 0.056, 0.058, 0.016, axis="Y", segs=22, mat_idx=1)
    bm_cyl(bm, (sad_x, sad_y + 0.009, jz0), 0.048, 0.048, 0.006, axis="Y", segs=20, mat_idx=3)
    for k_n in range(4):
        na = k_n * math.pi * 0.5 + 0.4
        bm_box(bm, (sad_x + 0.052 * math.cos(na), sad_y + 0.011, jz0 + 0.052 * math.sin(na)),
               (0.014, 0.010, 0.018), rot_euler_gltf=(0.0, na, 0.0), mat_idx=1)
    # Rear pump yoke socket + 2-piece tubular steel handle leaning steeply upright near the North brick wall!
    bm_cyl(bm, (jx0 + 0.26, 0.138, jz0 - 0.015), 0.021, 0.019, 0.105, axis="Y", segs=14, rot_euler_gltf=(-0.12, 0.0, -0.18), mat_idx=1)
    # Lower crimson handle tube + upper chrome tube + black knurled rubber grip (resting cleanly near North wall z=-3.07)
    h_base = (jx0 + 0.27, 0.165, jz0 - 0.022)
    h_mid = (jx0 + 0.36, 0.640, jz0 - 0.088)
    h_grip0 = (jx0 + 0.415, 0.940, jz0 - 0.128)
    h_top = (jx0 + 0.445, 1.120, jz0 - 0.150)
    bm_tube_gltf(bm, [h_base, h_mid], 0.0145, segs=12, mat_idx=0)
    bm_tube_gltf(bm, [h_mid, h_grip0], 0.0135, segs=12, mat_idx=2)
    bm_tube_gltf(bm, [h_grip0, h_top], 0.0165, segs=12, mat_idx=3)
    # Chrome handle collar coupler at mid-joint
    bm_cyl(bm, h_mid, 0.0175, 0.0175, 0.036, axis="Y", segs=12, rot_euler_gltf=(-0.14, 0.0, -0.18), mat_idx=4)

    # 2. Pair of Heavy 3-Ton Cast-Iron/Red Steel Ratchet Jack Stands parked neatly beside the floor jack on North wall!
    for jx, jz, jyaw in ((-1.74, -2.96, 0.32), (-1.50, -2.98, -0.42)):
        js_bm = bmesh.new()
        for sx_l in (-1.0, +1.0):
            for sz_l in (-1.0, +1.0):
                fx_b, fz_b = sx_l * 0.088, sz_l * 0.088
                fx_t, fz_t = sx_l * 0.035, sz_l * 0.035
                bm_beveled_box(js_bm, (fx_b, 0.0045, fz_b), (0.042, 0.009, 0.042), bevel_w=0.002, segs=1, mat_idx=0)
                bm_box(js_bm, (fx_b, 0.0012, fz_b), (0.044, 0.0024, 0.044), mat_idx=1)
                bm_tube_gltf(js_bm, [(fx_b, 0.009, fz_b), (fx_t, 0.258, fz_t)], 0.0130, segs=6, mat_idx=0)
                bm_tube_gltf(js_bm, [(fx_b * 0.97, 0.024, fz_b * 0.97), (fx_t * 0.99, 0.252, fz_t * 0.99)], 0.0028, segs=5, mat_idx=5)
        side_defs = (
            ((-0.086, -0.086), (+0.086, -0.086), (+0.034, -0.034), (-0.034, -0.034)),
            ((+0.086, -0.086), (+0.086, +0.086), (+0.034, +0.034), (+0.034, -0.034)),
            ((+0.086, +0.086), (-0.086, +0.086), (-0.034, +0.034), (+0.034, +0.034)),
            ((-0.086, +0.086), (-0.086, -0.086), (-0.034, -0.034), (-0.034, +0.034)),
        )
        for (bx0, bz0), (bx1, bz1), (tx1, tz1), (tx0, tz0) in side_defs:
            t_lo = 0.24
            lx0, lz0 = bx0 + (tx0 - bx0) * t_lo, bz0 + (tz0 - bz0) * t_lo
            lx1, lz1 = bx1 + (tx1 - bx1) * t_lo, bz1 + (tz1 - bz1) * t_lo
            v_out = [js_bm.verts.new(g2b(lx0, 0.068, lz0)), js_bm.verts.new(g2b(lx1, 0.068, lz1)),
                     js_bm.verts.new(g2b(tx1, 0.258, tz1)), js_bm.verts.new(g2b(tx0, 0.258, tz0))]
            v_in = [js_bm.verts.new(g2b(lx0 * 0.90, 0.068, lz0 * 0.90)), js_bm.verts.new(g2b(lx1 * 0.90, 0.068, lz1 * 0.90)),
                    js_bm.verts.new(g2b(tx1 * 0.86, 0.258, tz1 * 0.86)), js_bm.verts.new(g2b(tx0 * 0.86, 0.258, tz0 * 0.86))]
            try:
                js_bm.faces.new(v_out).material_index = 0
                js_bm.faces.new(list(reversed(v_in))).material_index = 0
                js_bm.faces.new((v_out[0], v_in[0], v_in[1], v_out[1])).material_index = 0
            except ValueError:
                pass
        bm_beveled_box(js_bm, (0.0, 0.266, 0.0), (0.066, 0.028, 0.066), bevel_w=0.003, segs=1, mat_idx=0)
        bm_box(js_bm, (-0.004, 0.300, 0.0), (0.025, 0.156, 0.030), mat_idx=1)  # cast-iron ratchet post
        for ti in range(7):
            bm_box(js_bm, (+0.012, 0.266 + ti * 0.014, 0.0), (0.012, 0.007, 0.026), mat_idx=1)
        bm_box(js_bm, (+0.072, 0.262, 0.0), (0.068, 0.011, 0.013), rot_euler_gltf=(0.0, 0.0, -0.14), mat_idx=0)  # pawl lever
        bm_beveled_box(js_bm, (+0.106, 0.254, 0.0), (0.024, 0.020, 0.020), rot_euler_gltf=(0.0, 0.0, -0.14), bevel_w=0.003, segs=1, mat_idx=1)
        # Curved U-shaped cast-iron load saddle with bare-steel contact crests
        bm_beveled_box(js_bm, (0.0, 0.380, 0.0), (0.092, 0.014, 0.044), bevel_w=0.003, segs=1, mat_idx=1)
        for sx_j in (-0.039, +0.039):
            bm_beveled_box(js_bm, (sx_j, 0.392, 0.0), (0.014, 0.018, 0.044), rot_euler_gltf=(0.0, 0.0, -sx_j * 3.8), bevel_w=0.002, segs=1, mat_idx=1)
            bm_box(js_bm, (sx_j * 1.03, 0.401, 0.0), (0.008, 0.0025, 0.040), rot_euler_gltf=(0.0, 0.0, -sx_j * 3.8), mat_idx=5)
        m_js = Matrix.Translation(g2b(jx, 0.0, jz)) @ Matrix.Rotation(jyaw, 4, "Z")
        bmesh.ops.transform(js_bm, matrix=m_js, verts=js_bm.verts)
        me_js = bpy.data.meshes.new("_tmp_north_jack_stand")
        js_bm.to_mesh(me_js)
        js_bm.free()
        bm.from_mesh(me_js)
        bpy.data.meshes.remove(me_js)

    jack_mats = [mats["tool_red"], mats["dark_iron"], mats["chrome"], mats["rubber_black"], mats["galv_steel"], mats["tig_weld"]]
    return finish_obj("garage_floor_jack", bm, jack_mats, uv_scale=3.0, smooth_angle=35.0)


def _build_garage_wall_props(mats):
    """Build wall-mounted galvanized shop paper-towel holder + textured embossed blue Scott shop-towel roll
    right beside the pegboard edge (x=+2.03, y=1.48, z=-3.148, clear of phone, torque chart & shelving!),
    AND a coiled orange heavy-duty 12-gauge extension cord hanging on a galvanized J-hook on the bare brick wall
    between the breaker panel and wall calendar (x=-1.68, y=1.62, z=-3.145)."""
    # Mat indices: 0=galv_steel, 1=shop_towel_blue, 2=cardboard, 3=dark_iron,
    #              4=ext_cord_orange, 5=rubber_black, 6=tool_red, 7=aged_brass
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()
    custom_uv = set()

    # 1. Wall-Mounted Galvanized Shop Paper-Towel Holder + Blue Scott Shop-Towel Roll (+2.03, 1.48, -3.148)
    tx, ty, tz = +2.03, 1.48, -3.146
    roll_w = 0.275
    roll_r = 0.064
    roll_z = tz + 0.090
    # Galvanized steel wall backplate + 2 hex masonry mounting bolts
    bm_beveled_box(bm, (tx, ty, tz + 0.003), (0.312, 0.056, 0.005), bevel_w=0.0015, segs=1, mat_idx=0)
    for sx in (-0.132, +0.132):
        bm_cyl(bm, (tx + sx, ty, tz + 0.008), 0.0055, 0.0055, 0.006, axis="Z", segs=6, mat_idx=3)
    # Twin stamped galvanized L-arms holding the spring-loaded steel spindle rod + top serrated tear bar
    for sx in (-1, 1):
        ax = tx + sx * (roll_w * 0.5 + 0.010)
        bm_beveled_box(bm, (ax, ty, tz + 0.048), (0.005, 0.038, 0.096), bevel_w=0.001, segs=1, mat_idx=0)
        bm_cyl(bm, (ax, ty, roll_z), 0.011, 0.011, 0.010, axis="X", segs=12, mat_idx=3)  # end spindle cap
    bm_cyl(bm, (tx, ty, roll_z), 0.0065, 0.0065, roll_w + 0.022, axis="X", segs=12, mat_idx=0)
    # Angled galvanized tear-off lip across top-front of dispenser
    bm_box(bm, (tx, ty + roll_r + 0.010, roll_z + 0.012), (roll_w + 0.018, 0.003, 0.026), rot_euler_gltf=(0.45, 0.0, 0.0), mat_idx=0)

    # Textured Embossed Blue Scott Shop-Towel Roll (cylindrical UV wrap along X so diamond quilting wraps cleanly!)
    n_seg = 28
    ring_l, ring_r = [], []
    for s in range(n_seg):
        th = 2.0 * math.pi * s / float(n_seg)
        py = ty + roll_r * math.sin(th)
        pz = roll_z + roll_r * math.cos(th)
        ring_l.append(bm.verts.new(g2b(tx - roll_w * 0.5, py, pz)))
        ring_r.append(bm.verts.new(g2b(tx + roll_w * 0.5, py, pz)))
    for s in range(n_seg):
        s2 = (s + 1) % n_seg
        f = bm.faces.new((ring_l[s], ring_r[s], ring_r[s2], ring_l[s2]))
        f.material_index = 1
        v0, v1 = s / float(n_seg) * 2.0, (s + 1) / float(n_seg) * 2.0
        for lp, uv in zip(f.loops, ((0.0, v0), (1.0, v0), (1.0, v1), (0.0, v1))):
            lp[uv_l].uv = uv
        custom_uv.add(f)
    # Roll end-caps showing concentric paper spiral + hollow kraft cardboard inner core!
    for sx_e, r_verts, rev in ((-1, ring_l, True), (+1, ring_r, False)):
        ex = tx + sx_e * (roll_w * 0.5)
        inner_core = [bm.verts.new(g2b(ex, ty + 0.022 * math.sin(2.0 * math.pi * s / n_seg), roll_z + 0.022 * math.cos(2.0 * math.pi * s / n_seg))) for s in range(n_seg)]
        for s in range(n_seg):
            s2 = (s + 1) % n_seg
            quad = (r_verts[s], r_verts[s2], inner_core[s2], inner_core[s]) if not rev else (inner_core[s], inner_core[s2], r_verts[s2], r_verts[s])
            f = bm.faces.new(quad)
            f.material_index = 1
            for lp in f.loops:
                lp[uv_l].uv = (0.5, 0.5)
            custom_uv.add(f)
        # Exposed cardboard tube core rim + dark recessed core interior
        bm_cyl(bm, (ex + sx_e * 0.001, ty, roll_z), 0.022, 0.022, 0.005, axis="X", segs=16, mat_idx=2)
        bm_cyl(bm, (ex + sx_e * 0.0025, ty, roll_z), 0.017, 0.017, 0.004, axis="X", segs=14, mat_idx=3)

    # Draped loose blue Scott towel sheet hanging naturally off the front of the roll (with slight curled bottom edge!)
    n_u, n_v = 10, 10
    sheet_grid_f, sheet_grid_b = [], []
    for iv in range(n_v):
        tv = iv / float(n_v - 1)
        row_f, row_b = [], []
        # Starts tangent on front of roll (ty, roll_z + roll_r) and drapes 15.5cm downward with gentle S-curl
        sy = ty - 0.005 - tv * 0.160
        sz_base = roll_z + roll_r + 0.001 - 0.010 * math.sin(tv * math.pi) + 0.012 * (tv ** 2.2)
        for iu in range(n_u):
            tu = iu / float(n_u - 1)
            sx_s = tx + (tu - 0.5) * (roll_w - 0.004)
            curl_z = 0.0045 * math.sin(tu * math.pi * 2.2 + 0.4) * (tv ** 1.4)
            row_f.append((bm.verts.new(g2b(sx_s, sy, sz_base + curl_z + 0.0010)), (tu, 1.0 - tv * 0.72)))
            row_b.append((bm.verts.new(g2b(sx_s, sy, sz_base + curl_z - 0.0010)), (tu, 1.0 - tv * 0.72)))
        sheet_grid_f.append(row_f)
        sheet_grid_b.append(row_b)
    for iv in range(n_v - 1):
        for iu in range(n_u - 1):
            a0, uv0 = sheet_grid_f[iv][iu]
            a1, uv1 = sheet_grid_f[iv][iu + 1]
            a2, uv2 = sheet_grid_f[iv + 1][iu + 1]
            a3, uv3 = sheet_grid_f[iv + 1][iu]
            ff = bm.faces.new((a0, a3, a2, a1))
            ff.material_index = 1
            for lp, uv in zip(ff.loops, (uv0, uv3, uv2, uv1)):
                lp[uv_l].uv = uv
            custom_uv.add(ff)
            b0, _ = sheet_grid_b[iv][iu]
            b1, _ = sheet_grid_b[iv][iu + 1]
            b2, _ = sheet_grid_b[iv + 1][iu + 1]
            b3, _ = sheet_grid_b[iv + 1][iu]
            fb = bm.faces.new((b0, b1, b2, b3))
            fb.material_index = 1
            for lp, uv in zip(fb.loops, (uv0, uv1, uv2, uv3)):
                lp[uv_l].uv = uv
            custom_uv.add(fb)

    # 2. Coiled Orange Heavy-Duty 12-Gauge Extension Cord on Galvanized Wall J-Hook (-1.68, 1.62, -3.145)
    hx, hy, hz = -1.68, 1.62, -3.145
    # Galvanized wall-mount J-hook backplate + 2 hex lag screws + curved hook arm with red vinyl safety cap!
    bm_beveled_box(bm, (hx, hy + 0.015, hz + 0.003), (0.036, 0.095, 0.005), bevel_w=0.001, segs=1, mat_idx=0)
    for dy_s in (-0.014, +0.044):
        bm_cyl(bm, (hx, hy + dy_s, hz + 0.008), 0.005, 0.005, 0.006, axis="Z", segs=6, mat_idx=3)
    hook_pts = [
        (hx, hy - 0.006, hz + 0.004),
        (hx, hy - 0.006, hz + 0.082),
        (hx, hy + 0.010, hz + 0.096),
        (hx, hy + 0.034, hz + 0.098),
    ]
    bm_tube_gltf(bm, hook_pts, 0.0055, segs=10, mat_idx=0)
    bm_cyl(bm, (hx, hy + 0.040, hz + 0.098), 0.0072, 0.0072, 0.022, axis="Y", segs=10, mat_idx=6)  # red dipped vinyl tip

    # 5 overlapping gravity-draped teardrop loops of heavy-duty orange extension cord hanging cleanly off the hook!
    cord_r = 0.0068
    loop_specs = (
        # (z_off, rx, ry, x_tilt, phase)
        (0.022, 0.132, 0.215, -0.012, 0.1),
        (0.036, 0.145, 0.232, +0.008, 0.6),
        (0.050, 0.138, 0.224, -0.005, 1.2),
        (0.064, 0.150, 0.238, +0.014, 1.9),
        (0.077, 0.136, 0.218, -0.006, 2.5),
    )
    for z_off, rx_l, ry_l, x_off, ph in loop_specs:
        pts_l = []
        n_lp = 36
        for i in range(n_lp + 1):
            t = 2.0 * math.pi * i / float(n_lp)
            # Teardrop gravity-hung shape: pinched gently over the hook at top (sin(t)=+1), fuller weighted belly at bottom
            pinch = 0.72 + 0.28 * (1.0 - 0.5 * (1.0 + math.sin(t)))
            px = hx + x_off + rx_l * pinch * math.cos(t) + 0.005 * math.sin(2.0 * t + ph)
            py = (hy - 0.012 - ry_l) + ry_l * math.sin(t)
            pz = hz + z_off + 0.006 * math.cos(t + ph) * (0.5 - 0.5 * math.sin(t))
            pts_l.append((px, py, pz))
        bm_tube_gltf(bm, pts_l, cord_r, segs=10, mat_idx=4)
    # Dangling male 3-prong plug & molded female triple-tap receptacle hanging near the bottom of the coil
    tail_m = [(hx - 0.115, hy - 0.36, hz + 0.068), (hx - 0.142, hy - 0.44, hz + 0.072), (hx - 0.148, hy - 0.51, hz + 0.074)]
    bm_tube_gltf(bm, tail_m, cord_r, segs=8, mat_idx=4)
    bm_cyl(bm, (hx - 0.148, hy - 0.535, hz + 0.074), 0.013, 0.011, 0.046, axis="Y", segs=12, mat_idx=5)  # black male plug
    for dx_p in (-0.004, +0.004):
        bm_box(bm, (hx - 0.148 + dx_p, hy - 0.566, hz + 0.074), (0.002, 0.016, 0.005), mat_idx=7)  # brass prongs
    tail_f = [(hx + 0.125, hy - 0.38, hz + 0.056), (hx + 0.148, hy - 0.45, hz + 0.064), (hx + 0.144, hy - 0.51, hz + 0.068)]
    bm_tube_gltf(bm, tail_f, cord_r, segs=8, mat_idx=4)
    bm_beveled_box(bm, (hx + 0.144, hy - 0.542, hz + 0.068), (0.044, 0.064, 0.026), bevel_w=0.005, segs=1, mat_idx=4)  # triple-tap
    bm_box(bm, (hx + 0.144, hy - 0.542, hz + 0.082), (0.032, 0.046, 0.003), mat_idx=5)  # outlet face

    for f in bm.faces:
        if f not in custom_uv:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                v = lp.vert.co
                if ax >= ay and ax >= az:
                    lp[uv_l].uv = (v.y * 3.0, v.z * 3.0)
                elif ay >= ax and ay >= az:
                    lp[uv_l].uv = (v.x * 3.0, v.z * 3.0)
                else:
                    lp[uv_l].uv = (v.x * 3.0, v.y * 3.0)
    wall_mats = [
        mats["galv_steel"], mats["shop_towel_blue"], mats["cardboard"], mats["dark_iron"],
        mats["ext_cord_orange"], mats["rubber_black"], mats["tool_red"], mats["aged_brass"],
    ]
    return finish_obj("garage_wall_props", bm, wall_mats, uv_scale=3.0, smooth_angle=35.0, custom_uv=True)


def _build_garage_ceiling_wiring(mats):
    """Build clean stapled 12/2 yellow & 14/2 white Romex NM-B electrical cable runs along the timber joists
    feeding the three fluorescent shop lights and opener ceiling receptacle, PLUS a rubberized hanging retractable
    drop-light cord reel bolted to the ceiling joist at (+0.92, 2.765, -0.918) with caged trouble-light at y>=2.02."""
    # Mat indices: 0=romex_yellow, 1=romex_white, 2=galv_steel, 3=rubber_black, 4=tool_red, 5=oil_yellow, 6=opener_lens
    bm = bmesh.new()
    joist_y = 2.765
    ry = joist_y - 0.007  # flush along underside edge of timber joists

    def _add_romex_run(waypoints, mat_idx, radius=0.0052):
        full_pts = []
        for a, b in zip(waypoints[:-1], waypoints[1:]):
            dist = math.dist(a, b)
            steps = max(4, int(dist / 0.14))
            sag = min(0.018, dist * 0.022)
            for k in range(steps + 1):
                if full_pts and k == 0:
                    continue
                t = k / float(steps)
                px = a[0] + (b[0] - a[0]) * t
                py = a[1] + (b[1] - a[1]) * t - sag * 4.0 * t * (1.0 - t)
                pz = a[2] + (b[2] - a[2]) * t
                full_pts.append((px, py, pz))
            # Galvanized Romex cable staple at each joist anchor point
            bm_box(bm, (b[0], b[1] + 0.003, b[2]), (0.015, 0.003, 0.008), mat_idx=2)
        bm_tube_gltf(bm, full_pts, radius, segs=7, mat_idx=mat_idx)

    # Run 1: Yellow 12/2 Romex from above breaker panel (-3.02, -2.95) across joists to car shop light & opener outlet
    ry_hdr = 2.751  # stapled cleanly under the matte dark-timber north wall header beam (bottom y=2.758)
    _add_romex_run([
        (-3.02, ry_hdr, -2.95),
        (-2.35, ry_hdr, -2.95),
        (-1.65, ry_hdr, -2.95),
        (-1.65, ry, -2.1372),
        (-1.65, ry, -1.3244),
        (-1.65, ry, -0.5116),
        (-0.83, ry, -0.5116),
        (+0.28, ry, -0.5116),
        (+0.28, ry, -0.1052),
    ], mat_idx=0)
    # Run 2: White 14/2 Romex from above breaker panel (-2.96, -2.95) to main bench shop light & right-bay shop light
    _add_romex_run([
        (-2.96, ry_hdr, -2.95),
        (-1.80, ry_hdr, -2.95),
        (-0.42, ry_hdr, -2.95),
        (-0.42, ry, -2.1372),
        (-0.42, ry, -1.3244),
        (0.00, ry, -1.3244),
        (+0.92, ry, -1.3244),
        (+1.75, ry, -1.3244),
        (+1.75, ry, -0.5116),
        (+1.75, ry, +0.3012),
    ], mat_idx=1)

    # Galvanized octagonal ceiling junction boxes feeding the bench & car shop lights
    for jx, jz in ((0.00, -1.3244), (-0.83, -0.5116), (+1.75, +0.3012)):
        bm_cyl(bm, (jx, joist_y - 0.022, jz), 0.048, 0.048, 0.040, axis="Y", segs=8, mat_idx=2)
    # Short rubber drop-cord pigtail from center junction box down to main bench fluorescent light
    bm_tube_gltf(bm, [(0.04, joist_y - 0.042, -1.3244), (0.12, 2.66, -1.34), (0.24, 2.585, -1.35)], 0.0042, segs=7, mat_idx=3)

    # Rubberized Hanging Drop-Light Retractable Cord Reel mounted cleanly on ceiling joist (+0.92, 2.765, -0.918)!
    rx, rz = +0.92, -0.918
    # Feed Romex spur from (-1.3244) joist to reel ceiling receptacle
    _add_romex_run([(+0.92, ry, -1.3244), (+0.92, ry, rz)], mat_idx=1)
    # Galvanized swivel ceiling bracket bolted to joist bottom
    bm_beveled_box(bm, (rx, joist_y - 0.005, rz), (0.110, 0.008, 0.056), bevel_w=0.002, segs=1, mat_idx=2)
    for sz_b in (-0.048, +0.048):
        bm_box(bm, (rx, joist_y - 0.080, rz + sz_b), (0.024, 0.145, 0.005), mat_idx=2)
    bm_cyl(bm, (rx, joist_y - 0.148, rz), 0.008, 0.008, 0.106, axis="Z", segs=10, mat_idx=2)  # center reel axle
    # Classic red stamped-steel retractable cord-reel drum housing (r=0.120, w=0.078) + coiled black SJOOW cord inside!
    drum_y = joist_y - 0.148
    for sz_d in (-0.036, +0.036):
        bm_cyl(bm, (rx, drum_y, rz + sz_d), 0.120, 0.120, 0.008, axis="Z", segs=24, mat_idx=4)
        bm_cyl(bm, (rx, drum_y, rz + sz_d + (0.005 if sz_d > 0 else -0.005)), 0.048, 0.048, 0.008, axis="Z", segs=16, mat_idx=3)
    bm_cyl(bm, (rx, drum_y, rz), 0.102, 0.102, 0.064, axis="Z", segs=22, mat_idx=3)  # coiled black rubber cord bulk
    # Yellow guide-roller fairlead frame at bottom of reel + black rubber cord-stop ball
    bm_beveled_box(bm, (rx, drum_y - 0.124, rz), (0.048, 0.020, 0.044), bevel_w=0.003, segs=1, mat_idx=5)
    bm_cyl(bm, (rx, drum_y - 0.165, rz), 0.017, 0.015, 0.028, axis="Y", segs=12, mat_idx=3)  # rubber cord-stop ball
    # Hanging black rubber drop cord down to classic 1990s caged incandescent shop trouble-light (bottom y=2.03 > 1.90!)
    drop_pts = [
        (rx, drum_y - 0.130, rz),
        (rx + 0.004, drum_y - 0.240, rz + 0.003),
        (rx - 0.003, drum_y - 0.340, rz - 0.002),
        (rx, 2.245, rz),
    ]
    bm_tube_gltf(bm, drop_pts, 0.0052, segs=8, mat_idx=3)
    # Ergonomic black rubber trouble-light handle + side rocker switch + galvanized half-dome reflector & wire bulb cage!
    bm_cyl(bm, (rx, 2.195, rz), 0.016, 0.020, 0.105, axis="Y", segs=14, mat_idx=3)  # rubberized handle
    bm_box(bm, (rx + 0.019, 2.195, rz), (0.008, 0.022, 0.012), mat_idx=4)  # red rocker switch
    bm_cyl(bm, (rx, 2.138, rz), 0.024, 0.020, 0.016, axis="Y", segs=14, mat_idx=2)  # cage collar ring
    # Warm frosted incandescent shop bulb inside wire guard
    bm_cyl(bm, (rx, 2.092, rz), 0.022, 0.014, 0.062, axis="Y", segs=14, mat_idx=6)
    # Galvanized wire bulb cage (6 vertical curved ribs + bottom ring + side half-reflector + hanging hook)
    for k_r in range(6):
        ra = 2.0 * math.pi * k_r / 6.0
        rib_pts = [
            (rx + 0.024 * math.cos(ra), 2.136, rz + 0.024 * math.sin(ra)),
            (rx + 0.044 * math.cos(ra), 2.096, rz + 0.044 * math.sin(ra)),
            (rx + 0.036 * math.cos(ra), 2.044, rz + 0.036 * math.sin(ra)),
            (rx + 0.008 * math.cos(ra), 2.028, rz + 0.008 * math.sin(ra)),
        ]
        bm_tube_gltf(bm, rib_pts, 0.0018, segs=5, mat_idx=2)
    ring_pts = [(rx + 0.042 * math.cos(2.0 * math.pi * i / 18), 2.088, rz + 0.042 * math.sin(2.0 * math.pi * i / 18)) for i in range(19)]
    bm_tube_gltf(bm, ring_pts, 0.0018, segs=5, mat_idx=2)

    wire_mats = [
        mats["romex_yellow"], mats["romex_white"], mats["galv_steel"],
        mats["rubber_black"], mats["tool_red"], mats["oil_yellow"], mats["opener_lens"],
    ]
    return finish_obj("garage_ceiling_wiring", bm, wire_mats, uv_scale=3.0, smooth_angle=35.0)


def _build_garage_rear_left_corner_props(mats):
    """Build authentic lived-in Detroit home-mechanic gear in the dark rear-left corner behind the sedan's driver-side
    rear quarter (x in [-3.37, -2.53], z in [+1.42, +3.07]): stacked pair of 15-inch steel winter wheels, pair of red
    3-ton ratchet jack stands, red 2.5-gal steel safety gas can with brass spout, and a leaning hardwood-handle 18-inch
    shop push broom. Strictly grounded at y=0.0 and 100% clear of the sedan, west window, garage door track, and walk path."""
    # Mat indices: 0=tool_red, 1=dark_iron, 2=rubber_black, 3=galv_steel, 4=oak_bench, 5=aged_brass, 6=tig_weld, 7=rusty_bolt
    bm = bmesh.new()

    # 1. Stacked Pair of 15-inch Steel Winter Wheels / Tires at (-3.05, 0.0, +2.78)
    for idx_w, (wx, wy0, wz) in enumerate(((-3.05, 0.0, 2.78), (-3.036, 0.206, 2.768))):
        r_out = 0.285
        r_sh = 0.270
        r_rim = 0.190
        w_h = 0.205
        # Lower & upper sidewall shoulders + wide grooved winter tread band (grounded dead-flat at wy0)
        bm_cyl(bm, (wx, wy0 + 0.018, wz), r_sh, r_out, 0.036, axis="Y", segs=32, mat_idx=2)
        bm_cyl(bm, (wx, wy0 + w_h * 0.5, wz), r_out, r_out, w_h - 0.072, axis="Y", segs=32, mat_idx=2)
        bm_cyl(bm, (wx, wy0 + w_h - 0.018, wz), r_out, r_sh, 0.036, axis="Y", segs=32, mat_idx=2)
        # Subtle stepped winter tread shoulder rings
        for ry_t in (0.048, 0.102, 0.156):
            bm_cyl(bm, (wx, wy0 + ry_t, wz), r_out + 0.0035, r_out + 0.0035, 0.014, axis="Y", segs=32, mat_idx=2)
        # Stamped 15-inch silver-steel winter wheel rim (bead lip, recessed drop-center barrel, domed center web)
        bm_cyl(bm, (wx, wy0 + w_h - 0.016, wz), r_rim, r_rim + 0.006, 0.022, axis="Y", segs=28, mat_idx=3)
        bm_cyl(bm, (wx, wy0 + w_h - 0.038, wz), r_rim - 0.018, r_rim - 0.006, 0.028, axis="Y", segs=28, mat_idx=3)
        bm_cyl(bm, (wx, wy0 + w_h - 0.052, wz), r_rim - 0.035, r_rim - 0.025, 0.014, axis="Y", segs=24, mat_idx=1)
        # Domed stamped lug hub dish + center bore rust ring + 5 lug holes + 8 perimeter cooling slots
        bm_cyl(bm, (wx, wy0 + w_h - 0.032, wz), 0.095, 0.082, 0.026, axis="Y", segs=24, mat_idx=3)
        bm_cyl(bm, (wx, wy0 + w_h - 0.018, wz), 0.032, 0.032, 0.008, axis="Y", segs=18, mat_idx=7)
        bm_cyl(bm, (wx, wy0 + w_h - 0.016, wz), 0.022, 0.022, 0.010, axis="Y", segs=16, mat_idx=1)
        for k_lug in range(5):
            la = 2.0 * math.pi * k_lug / 5.0 + idx_w * 0.45
            bm_cyl(bm, (wx + 0.058 * math.cos(la), wy0 + w_h - 0.018, wz + 0.058 * math.sin(la)),
                   0.0085, 0.0085, 0.008, axis="Y", segs=10, mat_idx=1)
        for k_slot in range(8):
            sa = 2.0 * math.pi * k_slot / 8.0 + idx_w * 0.25
            bm_beveled_box(bm, (wx + 0.132 * math.cos(sa), wy0 + w_h - 0.034, wz + 0.132 * math.sin(sa)),
                           (0.024, 0.008, 0.042), rot_euler_gltf=(0.0, -sa, 0.0), bevel_w=0.002, segs=1, mat_idx=1)

    # 2. Pair of Grounded Red 3-Ton Automotive Ratchet Jack Stands tucked visibly behind the sedan rear bumper
    for jx, jz, jyaw in ((-2.52, 2.74, 0.42), (-2.74, 2.50, -0.36)):
        js_bm = bmesh.new()
        for sx_l in (-1.0, +1.0):
            for sz_l in (-1.0, +1.0):
                fx_b, fz_b = sx_l * 0.090, sz_l * 0.090
                fx_t, fz_t = sx_l * 0.035, sz_l * 0.035
                bm_beveled_box(js_bm, (fx_b, 0.0045, fz_b), (0.042, 0.009, 0.042), bevel_w=0.002, segs=1, mat_idx=0)
                bm_box(js_bm, (fx_b, 0.0012, fz_b), (0.044, 0.0024, 0.044), mat_idx=1)
                bm_tube_gltf(js_bm, [(fx_b, 0.009, fz_b), (fx_t, 0.258, fz_t)], 0.0130, segs=6, mat_idx=0)
                bm_cyl(js_bm, (fx_b * 0.96, 0.011, fz_b * 0.96), 0.0155, 0.0135, 0.005, axis="Y", segs=10, mat_idx=6)
        side_defs = (
            ((-0.088, -0.088), (+0.088, -0.088), (+0.034, -0.034), (-0.034, -0.034)),
            ((+0.088, -0.088), (+0.088, +0.088), (+0.034, +0.034), (+0.034, -0.034)),
            ((+0.088, +0.088), (-0.088, +0.088), (-0.034, +0.034), (+0.034, +0.034)),
            ((-0.088, +0.088), (-0.088, -0.088), (-0.034, -0.034), (-0.034, +0.034)),
        )
        for (bx0, bz0), (bx1, bz1), (tx1, tz1), (tx0, tz0) in side_defs:
            t_lo = 0.24
            lx0, lz0 = bx0 + (tx0 - bx0) * t_lo, bz0 + (tz0 - bz0) * t_lo
            lx1, lz1 = bx1 + (tx1 - bx1) * t_lo, bz1 + (tz1 - bz1) * t_lo
            v_out = [
                js_bm.verts.new(g2b(lx0, 0.068, lz0)),
                js_bm.verts.new(g2b(lx1, 0.068, lz1)),
                js_bm.verts.new(g2b(tx1, 0.258, tz1)),
                js_bm.verts.new(g2b(tx0, 0.258, tz0)),
            ]
            v_in = [
                js_bm.verts.new(g2b(lx0 * 0.90, 0.068, lz0 * 0.90)),
                js_bm.verts.new(g2b(lx1 * 0.90, 0.068, lz1 * 0.90)),
                js_bm.verts.new(g2b(tx1 * 0.86, 0.258, tz1 * 0.86)),
                js_bm.verts.new(g2b(tx0 * 0.86, 0.258, tz0 * 0.86)),
            ]
            try:
                js_bm.faces.new(v_out).material_index = 0
                js_bm.faces.new(list(reversed(v_in))).material_index = 0
                js_bm.faces.new((v_out[0], v_in[0], v_in[1], v_out[1])).material_index = 0
            except ValueError:
                pass
            t_tie = 0.14
            bm_tube_gltf(js_bm, [(bx0 + (tx0 - bx0) * t_tie, 0.042, bz0 + (tz0 - bz0) * t_tie),
                                 (bx1 + (tx1 - bx1) * t_tie, 0.042, bz1 + (tz1 - bz1) * t_tie)], 0.0052, segs=6, mat_idx=0)
        bm_beveled_box(js_bm, (0.0, 0.266, 0.0), (0.066, 0.028, 0.066), bevel_w=0.003, segs=1, mat_idx=0)
        bm_box(js_bm, (0.0, 0.252, 0.0), (0.070, 0.005, 0.070), mat_idx=6)
        bm_box(js_bm, (-0.004, 0.300, 0.0), (0.025, 0.156, 0.031), mat_idx=1)
        for ti in range(8):
            ty = 0.260 + ti * 0.0132
            bm_box(js_bm, (+0.012, ty, 0.0), (0.011, 0.006, 0.026), mat_idx=1)
            bm_box(js_bm, (+0.013, ty + 0.0035, 0.0), (0.010, 0.0018, 0.024), mat_idx=6)
        # Locking pawl lever + curved cast-iron U-saddle
        bm_box(js_bm, (+0.076, 0.260, 0.0), (0.068, 0.011, 0.013), rot_euler_gltf=(0, 0, -0.14), mat_idx=0)
        bm_beveled_box(js_bm, (+0.110, 0.253, 0.0), (0.024, 0.020, 0.020), rot_euler_gltf=(0, 0, -0.14), bevel_w=0.003, segs=1, mat_idx=1)
        bm_beveled_box(js_bm, (0.0, 0.382, 0.0), (0.094, 0.014, 0.044), bevel_w=0.003, segs=1, mat_idx=1)
        for sx_j in (-0.040, +0.040):
            bm_beveled_box(js_bm, (sx_j, 0.394, 0.0), (0.014, 0.018, 0.044), rot_euler_gltf=(0, 0, -sx_j * 3.8), bevel_w=0.002, segs=1, mat_idx=1)
            bm_box(js_bm, (sx_j * 1.03, 0.403, 0.0), (0.007, 0.0024, 0.040), rot_euler_gltf=(0, 0, -sx_j * 3.8), mat_idx=6)
        bmesh.ops.transform(js_bm, matrix=Matrix.Translation(g2b(jx, 0.0, jz)) @ Matrix.Rotation(jyaw, 4, "Z"), verts=js_bm.verts)
        me_js = bpy.data.meshes.new("_tmp_rl_jack_stand")
        js_bm.to_mesh(me_js)
        js_bm.free()
        bm.from_mesh(me_js)
        bpy.data.meshes.remove(me_js)

    # 3. Classic Red Steel 2.5-Gallon Eagle-Style Safety Gas Can with Brass Spout seated securely atop the winter wheel stack
    cx_g, cy_g, cz_g = -3.036, 0.410, 2.768
    r_can = 0.115
    bm_cyl(bm, (cx_g, cy_g + 0.006, cz_g), r_can + 0.003, r_can + 0.003, 0.012, axis="Y", segs=24, mat_idx=1)  # bottom chime rim
    bm_cyl(bm, (cx_g, cy_g + 0.128, cz_g), r_can, r_can, 0.232, axis="Y", segs=24, mat_idx=0)  # cylindrical red steel body
    for rib_y in (0.068, 0.186):
        bm_cyl(bm, (cx_g, cy_g + rib_y, cz_g), r_can + 0.004, r_can + 0.004, 0.009, axis="Y", segs=24, mat_idx=0)  # stiffening ribs
    bm_cyl(bm, (cx_g, cy_g + 0.256, cz_g), r_can, r_can * 0.86, 0.026, axis="Y", segs=24, mat_idx=0)  # domed top shoulder
    bm_cyl(bm, (cx_g, cy_g + 0.268, cz_g), r_can * 0.86, r_can * 0.86, 0.004, axis="Y", segs=24, mat_idx=0)
    # Brass spring-cap pour spout + galvanized squeeze trigger + curved tubular carry bail
    bm_cyl(bm, (cx_g + 0.036, cy_g + 0.292, cz_g - 0.012), 0.018, 0.016, 0.048, axis="Y", segs=16, mat_idx=5)
    bm_cyl(bm, (cx_g + 0.036, cy_g + 0.318, cz_g - 0.012), 0.021, 0.021, 0.008, axis="Y", segs=16, mat_idx=5)
    bm_box(bm, (cx_g + 0.005, cy_g + 0.328, cz_g - 0.012), (0.072, 0.008, 0.018), rot_euler_gltf=(0.0, 0.0, 0.15), mat_idx=3)
    bail_pts = [
        (cx_g - 0.062, cy_g + 0.268, cz_g),
        (cx_g - 0.060, cy_g + 0.342, cz_g),
        (cx_g + 0.004, cy_g + 0.354, cz_g),
        (cx_g + 0.064, cy_g + 0.336, cz_g),
        (cx_g + 0.064, cy_g + 0.268, cz_g),
    ]
    bm_tube_gltf(bm, bail_pts, 0.0072, segs=8, mat_idx=0)

    # 4. Leaning Hardwood-Handle 18-inch Wide Shop Push Broom against West Brick Wall at (-3.31, 0.0, +2.22),
    #    well south of the west window (z=+1.26) and cleanly visible beside the winter wheels and jack stands
    bx_m, bz_m = -3.31, 2.22
    # Dense dark bristle skirt resting dead-flat on concrete (y=0.0..0.068)
    bm_beveled_box(bm, (bx_m, 0.034, bz_m), (0.078, 0.068, 0.440), bevel_w=0.005, segs=1, mat_idx=2)
    # Beveled hardwood broom head block (y=0.068..0.096)
    bm_beveled_box(bm, (bx_m, 0.082, bz_m), (0.066, 0.028, 0.452), bevel_w=0.004, segs=1, mat_idx=4)
    # Stamped galvanized steel V-brace + handle socket collar
    bm_cyl(bm, (bx_m - 0.002, 0.112, bz_m), 0.0155, 0.014, 0.044, axis="Y", segs=12, mat_idx=3)
    for sz_br in (-0.115, +0.115):
        bm_tube_gltf(bm, [(bx_m, 0.096, bz_m + sz_br), (bx_m - 0.008, 0.225, bz_m)], 0.0042, segs=6, mat_idx=3)
    # 1.38 m lacquered wood handle leaning cleanly up against the west brick wall (-3.372, 1.44, +1.64)
    bm_tube_gltf(bm, [(bx_m, 0.094, bz_m), (-3.372, 1.41, bz_m)], 0.0125, segs=10, mat_idx=4)
    # Dipped red rubber handle end-cap & hanging eyelet resting against brick wall
    bm_tube_gltf(bm, [(-3.370, 1.38, bz_m), (-3.374, 1.46, bz_m)], 0.0138, segs=10, mat_idx=0)

    corner_mats = [
        mats["tool_red"], mats["dark_iron"], mats["rubber_black"], mats["galv_steel"],
        mats["oak_bench"], mats["aged_brass"], mats["tig_weld"], mats["rusty_bolt"],
    ]
    return finish_obj("garage_rear_left_corner_props", bm, corner_mats, uv_scale=2.5, smooth_angle=35.0)


def _build_garage_floor_drain_and_patina(mats):
    """Build recessed cast-iron shop floor drain grate and subtle concrete oil-drip patina near the red shop stool and bay."""
    dx, dz = 1.08, -0.86
    r_out = 0.114
    r_mid = 0.104
    r_in = 0.090
    segs = 32

    # 1. Recessed 9-inch cast-iron floor drain grate (mat 0: dark_iron, mat 1: drain_sump, mat 2: aged_brass)
    bm = bmesh.new()
    # Dark recessed sump cavity floor seated cleanly above garage_contact_ao (y=0.0014)
    bm_cyl(bm, (dx, 0.0021, dz), r_in + 0.002, r_in + 0.002, 0.0012, axis="Y", segs=segs, mat_idx=1)

    # Outer beveled cast-iron collar ring (open center so the dark sump cavity reads between the grate bars)
    ring_bot_out, ring_top_out, ring_top_in, ring_bot_in = [], [], [], []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs
        ca, sa = math.cos(a), math.sin(a)
        ring_bot_out.append(bm.verts.new(g2b(dx + r_out * ca, 0.0018, dz + r_out * sa)))
        ring_top_out.append(bm.verts.new(g2b(dx + r_mid * ca, 0.0058, dz + r_mid * sa)))
        ring_top_in.append(bm.verts.new(g2b(dx + r_in * ca, 0.0056, dz + r_in * sa)))
        ring_bot_in.append(bm.verts.new(g2b(dx + r_in * ca, 0.0024, dz + r_in * sa)))
    for i in range(segs):
        j = (i + 1) % segs
        for quad in (
            (ring_bot_out[i], ring_bot_out[j], ring_top_out[j], ring_top_out[i]),
            (ring_top_out[i], ring_top_out[j], ring_top_in[j], ring_top_in[i]),
            (ring_top_in[i], ring_top_in[j], ring_bot_in[j], ring_bot_in[i]),
        ):
            f = bm.faces.new(quad)
            f.material_index = 0

    # 7 parallel beveled cast-iron drainage grate bars spanning the inner circle + center cross rib
    for bi in range(-3, 4):
        oz = bi * 0.024
        chord_half = math.sqrt(max(0.0, (r_in + 0.002) ** 2 - oz * oz))
        if chord_half < 0.015:
            continue
        bm_beveled_box(bm, (dx, 0.0046, dz + oz), (chord_half * 2.0, 0.0036, 0.0105), bevel_w=0.0012, segs=1, mat_idx=0)
    bm_beveled_box(bm, (dx, 0.0045, dz), (0.013, 0.0034, (r_in + 0.002) * 2.0), bevel_w=0.0012, segs=1, mat_idx=0)

    # Two countersunk brass/bronze retaining screws seated on opposite rim tabs
    for sx in (-0.098, +0.098):
        bm_cyl(bm, (dx + sx, 0.0058, dz), 0.0052, 0.0052, 0.0018, axis="Y", segs=12, mat_idx=2)

    drain_obj = finish_obj("garage_floor_drain", bm, [mats["dark_iron"], mats["drain_sump"], mats["aged_brass"]], uv_scale=4.0, smooth_angle=32.0)

    # 2. Subtle weathered concrete oil-drip and damp-ring floor patina decals (collision-free y=0.0020)
    pat_bm = bmesh.new()
    pat_uv = pat_bm.loops.layers.uv.verify()
    for ox, oz, sx, sz, yaw in (
        (dx, dz, 0.58, 0.56, 12.0),       # faint damp/silt ring around the recessed cast-iron floor drain
        (1.26, -1.62, 0.86, 0.72, -18.0), # subtle oil-drip and work-boot patina around the red shop stool
        (-0.76, -1.24, 0.80, 0.64, 24.0), # faint motor-oil soak darkening along the passenger car-bay work edge
    ):
        hw, hd = sx * 0.5, sz * 0.5
        rad = math.radians(yaw)
        c_y, s_y = math.cos(rad), math.sin(rad)
        verts = []
        for lx, lz in ((-hw, -hd), (+hw, -hd), (+hw, +hd), (-hw, +hd)):
            verts.append(pat_bm.verts.new(g2b(ox + lx * c_y - lz * s_y, 0.0020, oz + lx * s_y + lz * c_y)))
        f = pat_bm.faces.new(verts)
        f.material_index = 0
        for lp, uv in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            lp[pat_uv].uv = uv
    patina_obj = finish_obj("garage_floor_patina", pat_bm, [mats["floor_patina"]], smooth_angle=None, custom_uv=True)
    return [drain_obj, patina_obj]


def build_garage_dressing(mats):
    objs = []

    # 1A. Back-Right Real Scanned Weathered Steel Shelving Unit (visible in Hero FP opening shot!)
    shelving_main = _build_slotted_shelving_unit("metal_shelving", (2.48, 0.0, -2.52), -24.0, mats, bay_variant=False)
    objs.append(shelving_main)
    # The sample's shipping box, knocked flat and laid on the other cartons on the bottom shelf; game.html shows it
    # only while the story says it is on the shelf (beat 37)
    flat = finish_obj("prop_flat_ship_box", _flat_carton_bm(*SHIP_BOX, seed=7),
                      [mats["kraft"], mats["kraft_print"], mats["kraft_edge"]],
                      loc_gltf=(-0.07, 0.430 + 0.022, 0.006), custom_uv=True, smooth_angle=30.0)
    flat.rotation_euler = (0.0, 0.0, math.radians(7.0))
    flat.parent = shelving_main
    flat.matrix_parent_inverse.identity()
    # The other knocked-down cartons under it, one node in the shelving's space, lit live like prop_flat_ship_box
    cartons = []
    for k, ((L, W, H), (px, pz), yaw) in enumerate((((0.41, 0.26, 0.20), (-0.13, 0.004), 4.0),
                                                     ((0.36, 0.25, 0.175), (-0.09, -0.012), -3.0))):
        o = finish_obj(f"_shelf_flat_carton_{k}", _flat_carton_bm(L, W, H, seed=k + 1),
                       [mats["kraft"], mats["kraft_print"], mats["kraft_edge"]],
                       loc_gltf=(px, 0.430 + 0.011 * k, pz), custom_uv=True, smooth_angle=30.0)
        o.rotation_euler = (0.0, 0.0, math.radians(yaw))
        cartons.append(o)
    stack = _join_objects_into("shelf_flat_cartons", cartons)
    stack.parent = shelving_main
    stack.matrix_parent_inverse.identity()
    # Family snapshot standing at the front of Shelf 2 (keeps 91b1085 non-clipping placement).
    # Parent empty shelf_family_photo keeps act1_story.js look-at lookup working while exposing prop_family_photo mesh.
    photo_anchor = bpy.data.objects.new("shelf_family_photo", None)
    bpy.context.collection.objects.link(photo_anchor)
    photo_anchor.location = g2b(0.03, 0.9205, 0.15)
    photo_anchor.rotation_euler = (0.0, 0.0, math.radians(-6.0))
    photo_anchor.parent = shelving_main
    photo_anchor.matrix_parent_inverse.identity()
    photo_anchor["dynamic"] = True
    photo = finish_obj("prop_family_photo", _family_photo_bm(),
                       [mats["timber"], _sheet_mat("Mat_Family_Photo", "family_photo", 0.32), mats["kraft"]],
                       loc_gltf=(0.0, 0.0, 0.0), custom_uv=True, smooth_angle=30.0)
    photo.parent = photo_anchor
    photo.matrix_parent_inverse.identity()
    photo["dynamic"] = True
    objs.append(photo)

    # Vintage 1980s/90s portable AM/FM shop radio sitting on Shelf 3 of NE shelving (eye-level, clear of bench packing).
    radio = _build_shop_radio_obj(mats)
    radio.location = g2b(0.21, 1.410, 0.045)
    radio.rotation_euler = (0.0, 0.0, math.radians(-10.0))
    radio.parent = shelving_main
    radio.matrix_parent_inverse.identity()
    radio["dynamic"] = True
    objs.append(radio)

    # 1B. Car-Bay Left-Wall Real Scanned Weathered Steel Shelving Unit (beside Open-Hood Sedan & Red Tool Chest!)
    objs.append(_build_slotted_shelving_unit("metal_shelving_bay", (-3.14, 0.0, -1.16), 90.0, mats, bay_variant=True))

    # 2. Real CC0 Poly Haven Red Mechanic's Tool Chest (red_tool_chest <- metal_tool_chest, hero 1024px!)
    # Seated flush on concrete floor (y=0.0) beside car-bay shelving, with scanned combination_wrench,
    # ratchet_wrench & folded red shop rag resting cleanly inside the open top tray (tray floor y=0.362m)!
    # Top full-width drawer is split into articulated child node red_tool_chest_drawer_0 (slides out along local +Z).
    chest_scale = 1.40
    tray_y = 0.274 * chest_scale  # exact top tray interior deck height = 0.3836m
    chest_body = import_polyhaven_asset(
        "metal_tool_chest",
        target_parent_or_name="_ph_tool_chest_body",
        target_bbox_size_or_scale=chest_scale,
        location=(0.0, 0.0, 0.0),
        rotation_euler=(0.0, 0.0, 0.0),
        decimate_ratio=0.34,
        max_tex_res=1024,
    )
    drawer_obj, chest_bay_liner = _extract_top_drawer_and_build(chest_body, mats)
    chest_wrench = import_polyhaven_asset(
        "combination_wrench",
        target_parent_or_name="_ph_chest_wrench",
        target_bbox_size_or_scale=0.95,
        location=(-0.16, tray_y + 0.002, 0.04),
        rotation_euler=(0.0, 0.0, math.radians(72.0)),
        decimate_ratio=0.24,
        max_tex_res=384,
    )
    chest_ratchet = import_polyhaven_asset(
        "ratchet_wrench",
        target_parent_or_name="_ph_chest_ratchet",
        target_bbox_size_or_scale=1.00,
        location=(+0.06, tray_y + 0.022, 0.02),
        rotation_euler=(math.radians(90.0), 0.0, math.radians(-105.0)),
        decimate_ratio=0.15,
        max_tex_res=320,
    )
    chest_hammer = import_polyhaven_asset(
        "cross_pein_hammer",
        target_parent_or_name="_ph_chest_hammer",
        target_bbox_size_or_scale=0.90,
        location=(-0.02, tray_y + 0.0115, -0.06),
        rotation_euler=(math.radians(90.0), 0.0, math.radians(14.0)),
        decimate_ratio=0.45,
        max_tex_res=256,
    )
    rag_bm = bmesh.new()
    _add_sculpted_folded_rag(rag_bm, +0.22, tray_y + 0.001, 0.03, 0.115, 0.090, 5.4, midx=0, yaw_deg=14.0, thickness=0.0085, nx=10, nz=8)
    chest_rag = finish_obj("_ph_chest_rag", rag_bm, [mats["red_shop_rag"]], smooth_angle=42.0, custom_uv=True)
    chest_obj = _join_objects_into(
        "red_tool_chest",
        [chest_body, chest_bay_liner, chest_wrench, chest_ratchet, chest_hammer, chest_rag],
        loc_gltf=(-2.98, 0.0, -2.14),
        rot_euler=(0.0, 0.0, math.radians(78.0)),
    )
    chest_obj["dynamic"] = True
    drawer_obj.parent = chest_obj
    drawer_obj.matrix_parent_inverse.identity()
    objs.append(chest_obj)
    objs.append(drawer_obj)

    # 3. Extra Authentic Garage Storytelling Props:
    # Jack Stands (pair), Oil Drain Pan under car, Floor Coiled Yellow Extension Cord, Oscillating Metal Floor Fan,
    # Wall Fire Extinguisher + Real CC0 Poly Haven old_tyre & metal_jerrycan beside shelves & car bay!
    # Mat indices: 0=tool_red, 1=dark_iron, 2=ext_cord, 3=oil_yellow, 4=used_oil, 5=brushed_stainless, 6=rubber_black
    bm = bmesh.new()

    # 3B. Wall-mounted 10 lb ABC fire extinguisher beside the house door, on a strap bracket: shouldered steel
    #     cylinder, valve head with carry handle, squeeze lever, pull pin and gauge, hose down the side to a nozzle
    #     held in a clip, and a wrap label (fire_extinguisher_label carries the printed label and gauge face).
    ex_x, ex_z, ex_y0, ex_r = 3.325, -0.30, 1.00, 0.065  # clear of the shell conduit that runs down the wall at z 0.05
    bm_cyl(bm, (ex_x, ex_y0 + 0.010, ex_z), ex_r - 0.008, ex_r, 0.020, axis="Y", segs=32, mat_idx=0)
    bm_cyl(bm, (ex_x, ex_y0 + 0.195, ex_z), ex_r, ex_r, 0.350, axis="Y", segs=32, mat_idx=0)
    bm_cyl(bm, (ex_x, ex_y0 + 0.395, ex_z), ex_r, 0.030, 0.050, axis="Y", segs=32, mat_idx=0)
    bm_cyl(bm, (ex_x, ex_y0 + 0.432, ex_z), 0.021, 0.021, 0.026, axis="Y", segs=16, mat_idx=5)  # brass-steel collar
    bm_beveled_box(bm, (ex_x, ex_y0 + 0.468, ex_z), (0.050, 0.046, 0.036), bevel_w=0.004, segs=1, mat_idx=1)  # valve body
    bm_box(bm, (ex_x + 0.030, ex_y0 + 0.484, ex_z), (0.110, 0.009, 0.026), rot_euler_gltf=(0, 0, -0.06), mat_idx=1)  # carry handle
    bm_box(bm, (ex_x + 0.026, ex_y0 + 0.512, ex_z), (0.108, 0.008, 0.024), rot_euler_gltf=(0, 0, 0.16), mat_idx=5)  # squeeze lever
    pin_pts = [(ex_x - 0.004, ex_y0 + 0.497 + 0.014 * math.sin(2 * math.pi * i / 12), ex_z + 0.030 + 0.014 * math.cos(2 * math.pi * i / 12)) for i in range(13)]
    bm_tube_gltf(bm, pin_pts, 0.0018, segs=5, mat_idx=5)  # pull-pin ring
    bm_cyl(bm, (ex_x, ex_y0 + 0.497, ex_z + 0.018), 0.0022, 0.0022, 0.030, axis="Z", segs=6, mat_idx=5)
    bm_cyl(bm, (ex_x - 0.030, ex_y0 + 0.470, ex_z), 0.016, 0.016, 0.010, axis="X", segs=20, mat_idx=5)  # gauge bezel
    hose_pts = [(ex_x - 0.012, ex_y0 + 0.455, ex_z + 0.026), (ex_x - 0.020, ex_y0 + 0.44, ex_z + 0.062), (ex_x - 0.030, ex_y0 + 0.36, ex_z + 0.076),
                (ex_x - 0.036, ex_y0 + 0.22, ex_z + 0.074), (ex_x - 0.040, ex_y0 + 0.14, ex_z + 0.070)]
    bm_tube_gltf(bm, hose_pts, 0.0065, segs=10, mat_idx=6)
    bm_cyl(bm, (ex_x - 0.041, ex_y0 + 0.115, ex_z + 0.069), 0.0055, 0.0085, 0.050, axis="Y", segs=12, mat_idx=6)  # horn nozzle
    bm_box(bm, (ex_x - 0.050, ex_y0 + 0.150, ex_z + 0.062), (0.012, 0.016, 0.022), mat_idx=1)  # nozzle clip
    band_pts = [(ex_x + (ex_r + 0.002) * math.cos(2 * math.pi * i / 32), ex_y0 + 0.30, ex_z + (ex_r + 0.002) * math.sin(2 * math.pi * i / 32)) for i in range(33)]
    bm_tube_gltf(bm, band_pts, 0.004, segs=6, mat_idx=1)  # bracket strap
    bm_box(bm, (3.398, ex_y0 + 0.30, ex_z), (0.010, 0.22, 0.050), mat_idx=1)  # bracket back plate on the wall
    bm_box(bm, (ex_x + ex_r + 0.008, ex_y0 + 0.30, ex_z), (0.018, 0.030, 0.030), mat_idx=1)  # strap to plate
    for y_sc in (ex_y0 + 0.21, ex_y0 + 0.39):
        bm_cyl(bm, (3.392, y_sc, ex_z), 0.006, 0.006, 0.006, axis="X", segs=10, mat_idx=5)  # wall screws

    # 3C. Pair of Grounded 3-Ton Automotive Ratchet Jack Stands (stamped pyramid base, welded feet & corner seams,
    #     9-tooth notched cast-iron ratchet bar, horizontal locking pawl handle with counterweight tab & bare-steel chipped saddle jaws!)
    jacks_bm = bmesh.new()
    for jx, jz, jyaw in ((-2.52, -2.18, 0.28), (-2.28, -2.42, -0.34)):
        js_bm = bmesh.new()
        # 4 stamped steel anti-sink pyramid foot pads + TIG weld bead fillets at foot-to-leg joints
        for sx_l in (-1.0, +1.0):
            for sz_l in (-1.0, +1.0):
                fx_b, fz_b = sx_l * 0.092, sz_l * 0.092
                fx_t, fz_t = sx_l * 0.036, sz_l * 0.036
                bm_beveled_box(js_bm, (fx_b, 0.0045, fz_b), (0.044, 0.009, 0.044), bevel_w=0.002, segs=1, mat_idx=0)
                bm_box(js_bm, (fx_b, 0.0012, fz_b), (0.046, 0.0024, 0.046), mat_idx=1)  # dark grounded foot sole rim
                # Folded stamped angle-iron corner leg + bare-steel TIG weld seam bead along leg & foot fillet!
                bm_tube_gltf(js_bm, [(fx_b, 0.009, fz_b), (fx_t, 0.262, fz_t)], 0.0135, segs=6, mat_idx=0)
                bm_cyl(js_bm, (fx_b * 0.96, 0.011, fz_b * 0.96), 0.0165, 0.0145, 0.0055, axis="Y", segs=10, mat_idx=7)
                # Visible bare-steel vertical weld seam beads tucked cleanly along outer pyramid leg seam
                bm_tube_gltf(js_bm, [(fx_b * 0.97, 0.024, fz_b * 0.97), (fx_t * 0.99, 0.256, fz_t * 0.99)], 0.0030, segs=6, mat_idx=7)
        # 4 tapered stamped steel pyramid side panels (open arched clearance below y=0.068!) + lower horizontal tie-bar gussets
        side_defs = (
            ((-0.090, -0.090), (+0.090, -0.090), (+0.035, -0.035), (-0.035, -0.035)),
            ((+0.090, -0.090), (+0.090, +0.090), (+0.035, +0.035), (+0.035, -0.035)),
            ((+0.090, +0.090), (-0.090, +0.090), (-0.035, +0.035), (+0.035, +0.035)),
            ((-0.090, +0.090), (-0.090, -0.090), (-0.035, -0.035), (-0.035, +0.035)),
        )
        for (bx0, bz0), (bx1, bz1), (tx1, tz1), (tx0, tz0) in side_defs:
            # Interpolate arched cutout lower edge at t_y = 0.24 (y=0.070) -> top collar at y=0.262
            t_lo = 0.24
            lx0, lz0 = bx0 + (tx0 - bx0) * t_lo, bz0 + (tz0 - bz0) * t_lo
            lx1, lz1 = bx1 + (tx1 - bx1) * t_lo, bz1 + (tz1 - bz1) * t_lo
            # Thickened stamped sheet-metal pyramid wall (outer & inner skin so zero back-face holes!)
            v_out = [
                js_bm.verts.new(g2b(lx0, 0.070, lz0)),
                js_bm.verts.new(g2b(lx1, 0.070, lz1)),
                js_bm.verts.new(g2b(tx1, 0.262, tz1)),
                js_bm.verts.new(g2b(tx0, 0.262, tz0)),
            ]
            v_in = [
                js_bm.verts.new(g2b(lx0 * 0.90, 0.070, lz0 * 0.90)),
                js_bm.verts.new(g2b(lx1 * 0.90, 0.070, lz1 * 0.90)),
                js_bm.verts.new(g2b(tx1 * 0.86, 0.262, tz1 * 0.86)),
                js_bm.verts.new(g2b(tx0 * 0.86, 0.262, tz0 * 0.86)),
            ]
            try:
                js_bm.faces.new(v_out).material_index = 0
                js_bm.faces.new(list(reversed(v_in))).material_index = 0
                js_bm.faces.new((v_out[0], v_in[0], v_in[1], v_out[1])).material_index = 0
            except ValueError:
                pass
            # Welded lower perimeter tie-bar gusset strut between legs at y=0.044
            t_tie = 0.14
            px0, pz0 = bx0 + (tx0 - bx0) * t_tie, bz0 + (tz0 - bz0) * t_tie
            px1, pz1 = bx1 + (tx1 - bx1) * t_tie, bz1 + (tz1 - bz1) * t_tie
            bm_tube_gltf(js_bm, [(px0, 0.044, pz0), (px1, 0.044, pz1)], 0.0055, segs=6, mat_idx=0)
        # Heavy stamped square top collar housing + welded collar seam fillet + dark recessed inner sleeve pocket!
        bm_beveled_box(js_bm, (0.0, 0.270, 0.0), (0.068, 0.028, 0.068), bevel_w=0.0035, segs=1, mat_idx=0)
        bm_box(js_bm, (0.0, 0.256, 0.0), (0.072, 0.005, 0.072), mat_idx=7)  # collar TIG weld seam
        bm_box(js_bm, (0.0, 0.285, 0.0), (0.044, 0.004, 0.044), mat_idx=1)  # dark seam AO pocket rim

        # Notched Ductile Cast-Iron Ratchet Saddle Bar with 9 Crisp Sawtooth Ratchet Teeth facing +X!
        bm_box(js_bm, (-0.004, 0.305, 0.0), (0.026, 0.162, 0.032), mat_idx=1)
        for ti in range(9):
            ty = 0.262 + ti * 0.0132
            # 3D sawtooth cast-iron ratchet tooth: crisp horizontal locking ledge on top + sloped underside ramp!
            tw_z = 0.0135
            tooth_vs = [
                js_bm.verts.new(g2b(+0.008, ty - 0.008, -tw_z)),
                js_bm.verts.new(g2b(+0.008, ty - 0.008, +tw_z)),
                js_bm.verts.new(g2b(+0.020, ty + 0.002, +tw_z)),
                js_bm.verts.new(g2b(+0.020, ty + 0.002, -tw_z)),
                js_bm.verts.new(g2b(+0.008, ty + 0.003, -tw_z)),
                js_bm.verts.new(g2b(+0.008, ty + 0.003, +tw_z)),
            ]
            for f_idx, m_t in (
                ((0, 1, 2, 3), 1),  # sloped tooth ramp
                ((3, 2, 5, 4), 7),  # bright bare-steel worn horizontal locking ledge!
                ((0, 3, 4), 1),     # side cheek -Z
                ((1, 5, 2), 1),     # side cheek +Z
            ):
                try:
                    js_bm.faces.new([tooth_vs[k] for k in f_idx]).material_index = m_t
                except ValueError:
                    pass

        # Horizontal Locking Pawl Handle with Welded Clevis Bracket, Pivot Pin & Cast Counterweight Tab (+X side)!
        for cz_p in (-0.019, +0.019):
            bm_box(js_bm, (+0.044, 0.270, cz_p), (0.026, 0.024, 0.006), mat_idx=0)
        bm_box(js_bm, (+0.035, 0.270, 0.0), (0.006, 0.026, 0.042), mat_idx=7)  # clevis weld bead
        bm_cyl(js_bm, (+0.048, 0.270, 0.0), 0.0052, 0.0052, 0.046, axis="Z", segs=10, mat_idx=5)  # bare steel pivot rivet pin
        bm_box(js_bm, (+0.032, 0.270, 0.0), (0.028, 0.012, 0.022), mat_idx=1)  # internal pawl dog
        # Horizontal release lever arm + cast counterweight tab at grip end
        bm_box(js_bm, (+0.082, 0.264, 0.0), (0.072, 0.011, 0.013), rot_euler_gltf=(0, 0, -0.14), mat_idx=0)
        bm_beveled_box(js_bm, (+0.118, 0.256, 0.0), (0.026, 0.022, 0.022), rot_euler_gltf=(0, 0, -0.14), bevel_w=0.003, segs=1, mat_idx=1)
        bm_box(js_bm, (+0.118, 0.267, 0.0), (0.022, 0.002, 0.018), rot_euler_gltf=(0, 0, -0.14), mat_idx=7)  # scuffed top edge on counterweight

        # Curved U-Shaped Cast-Iron Load Saddle with Recessed Pinch-Weld V-Notch & Bare-Steel Chipped Jaw Edges!
        bm_beveled_box(js_bm, (0.0, 0.386, 0.0), (0.096, 0.014, 0.046), bevel_w=0.003, segs=1, mat_idx=1)
        bm_box(js_bm, (0.0, 0.376, 0.0), (0.064, 0.012, 0.036), mat_idx=1)  # underside reinforcing web
        for sx_j in (-0.041, +0.041):
            bm_beveled_box(js_bm, (sx_j, 0.398, 0.0), (0.015, 0.018, 0.046), rot_euler_gltf=(0, 0, -sx_j * 3.8), bevel_w=0.0025, segs=1, mat_idx=1)
            # Subtle bare-steel edge paint chips along top contact crests of saddle jaws!
            bm_box(js_bm, (sx_j * 1.03, 0.4075, 0.0), (0.008, 0.0026, 0.042), rot_euler_gltf=(0, 0, -sx_j * 3.8), mat_idx=7)
        # Subtle worn bare-steel pinch-weld groove edge across saddle center
        bm_box(js_bm, (0.0, 0.3935, 0.0), (0.052, 0.002, 0.012), mat_idx=7)

        m_js = Matrix.Translation(g2b(jx, 0.0, jz)) @ Matrix.Rotation(jyaw, 4, "Z")
        bmesh.ops.transform(js_bm, matrix=m_js, verts=js_bm.verts)
        me_js = bpy.data.meshes.new("_tmp_jack_stand")
        js_bm.to_mesh(me_js)
        js_bm.free()
        jacks_bm.from_mesh(me_js)
        bpy.data.meshes.remove(me_js)

    # 3D. Oil Drain Pan tucked under the Sedan's Engine Bay (-1.52, 0.0, -0.78) with Glossy Used Oil Sheen!
    pan_bm = bmesh.new()
    bm_cyl(pan_bm, (-1.52, 0.055, -0.78), 0.21, 0.24, 0.11, axis="Y", segs=24, mat_idx=6)
    bm_cyl(pan_bm, (-1.52, 0.092, -0.78), 0.205, 0.205, 0.012, axis="Y", segs=24, mat_idx=4)

    # 3E. Heavy-Duty Yellow Rubber Extension Cord Coiled Flat on Concrete Floor (+0.72, 0.0072, -1.42)
    # Placed cleanly clear of the red shop stool (+1.30, -1.62) and antifreeze jug (+0.58, -1.96); tail sweeps
    # lazily laterally along the floor (never straight along -Z where foreshortening mimics a vertical wire!).
    cord_r = 0.0072
    cx_c, cz_c = 0.72, -1.42
    n_turns = 4.15
    n_pts = 220
    coil_pts = []
    for i in range(n_pts + 1):
        t = i / n_pts
        ang = t * n_turns * 2.0 * math.pi
        r_base = 0.135 + 0.096 * t + 0.008 * math.sin(ang * 2.0 + 0.6)
        rx = r_base * (1.03 + 0.04 * math.cos(ang + 1.1))
        rz = r_base * (0.88 + 0.04 * math.sin(ang - 0.5))
        # Subtle natural cable overlap strictly resting flat on concrete (max +3.5 mm over neighboring loop)
        lift = 0.0035 * max(0.0, math.sin(ang * 1.5 + t * 5.0)) * (1.0 - 0.70 * t)
        coil_pts.append((cx_c + rx * math.cos(ang), cord_r + lift, cz_c + rz * math.sin(ang)))
    # Lazy horizontal floor-resting S-curve tail curving outward to the right (+X) across the concrete slab
    end_x, end_y, end_z = coil_pts[-1]
    prev_x, _, prev_z = coil_pts[-2]
    t_len = max(1e-6, math.hypot(end_x - prev_x, end_z - prev_z))
    tx_d, tz_d = (end_x - prev_x) / t_len, (end_z - prev_z) / t_len
    p0 = (end_x, cord_r, end_z)
    p1 = (end_x + tx_d * 0.12, cord_r, end_z + tz_d * 0.12)
    p2 = (0.96, cord_r, -1.24)
    p3 = (1.16, cord_r, -1.36)
    for s_idx in range(1, 29):
        u = s_idx / 28.0
        om = 1.0 - u
        tx = om**3 * p0[0] + 3 * om**2 * u * p1[0] + 3 * om * u**2 * p2[0] + u**3 * p3[0]
        tz = om**3 * p0[2] + 3 * om**2 * u * p1[2] + 3 * om * u**2 * p2[2] + u**3 * p3[2]
        coil_pts.append((tx, cord_r, tz))
    bm_tube_gltf(bm, coil_pts, cord_r, segs=14, mat_idx=2)
    # Machined C36000 brass 1/4" NPT quick-disconnect air couplers capping both ends of the coiled yellow air hose
    # (mat 8=aged_brass, mat 5=brushed_stainless, mat 6=rubber_black strain boot, mat 1=dark_iron inner air bore)
    for is_outer, (p_end, p_prev) in ((False, (coil_pts[0], coil_pts[2])), (True, (coil_pts[-1], coil_pts[-3]))):
        dx_p, dz_p = p_end[0] - p_prev[0], p_end[2] - p_prev[2]
        yaw_p = math.atan2(-dz_p, dx_p)
        ux_p, uz_p = math.cos(yaw_p), -math.sin(yaw_p)
        rot_p = (0.0, yaw_p, 0.0)
        # Molded black rubber bend-restrictor strain boot gripping the yellow hose
        bm_cyl(bm, (p_end[0] + ux_p * 0.011, 0.010, p_end[2] + uz_p * 0.011), 0.0102, 0.0086, 0.022,
               axis="X", segs=14, rot_euler_gltf=rot_p, mat_idx=6)
        # Crimped brass ferrule collar
        bm_cyl(bm, (p_end[0] + ux_p * 0.028, 0.0115, p_end[2] + uz_p * 0.028), 0.0108, 0.0108, 0.014,
               axis="X", segs=16, rot_euler_gltf=rot_p, mat_idx=8)
        if is_outer:
            # Prominent outer tail: machined brass 6-point hex body nut + knurled quick-release collar + nose bore
            bm_cyl(bm, (p_end[0] + ux_p * 0.042, 0.0138, p_end[2] + uz_p * 0.042), 0.0138, 0.0138, 0.015,
                   axis="X", segs=6, rot_euler_gltf=rot_p, mat_idx=8)
            # Knurled quick-disconnect sliding sleeve resting dead-flat on concrete (y=0.0148, r=0.0148)
            bm_cyl(bm, (p_end[0] + ux_p * 0.061, 0.0148, p_end[2] + uz_p * 0.061), 0.0148, 0.0148, 0.024,
                   axis="X", segs=20, rot_euler_gltf=rot_p, mat_idx=8)
            # Three machined knurl-groove grip bands along the brass release collar
            for g_off in (0.053, 0.061, 0.069):
                bm_cyl(bm, (p_end[0] + ux_p * g_off, 0.0148, p_end[2] + uz_p * g_off), 0.0154, 0.0154, 0.0032,
                       axis="X", segs=20, rot_euler_gltf=rot_p, mat_idx=8)
            # Machined brass nose lip + stainless ball-lock ring + dark recessed coupler bore cavity
            bm_cyl(bm, (p_end[0] + ux_p * 0.077, 0.0142, p_end[2] + uz_p * 0.077), 0.0124, 0.0112, 0.009,
                   axis="X", segs=18, rot_euler_gltf=rot_p, mat_idx=8)
            bm_cyl(bm, (p_end[0] + ux_p * 0.0825, 0.0142, p_end[2] + uz_p * 0.0825), 0.0072, 0.0072, 0.0025,
                   axis="X", segs=14, rot_euler_gltf=rot_p, mat_idx=1)
        else:
            # Inner coil end: brass 6-point hex nut + stepped industrial M-style stainless male quick-connect plug
            bm_cyl(bm, (p_end[0] + ux_p * 0.041, 0.0125, p_end[2] + uz_p * 0.041), 0.0125, 0.0125, 0.013,
                   axis="X", segs=6, rot_euler_gltf=rot_p, mat_idx=8)
            bm_cyl(bm, (p_end[0] + ux_p * 0.055, 0.0125, p_end[2] + uz_p * 0.055), 0.0062, 0.0056, 0.016,
                   axis="X", segs=14, rot_euler_gltf=rot_p, mat_idx=5)
            bm_cyl(bm, (p_end[0] + ux_p * 0.060, 0.0125, p_end[2] + uz_p * 0.060), 0.0074, 0.0074, 0.0035,
                   axis="X", segs=14, rot_euler_gltf=rot_p, mat_idx=5)
            bm_cyl(bm, (p_end[0] + ux_p * 0.064, 0.0125, p_end[2] + uz_p * 0.064), 0.0040, 0.0040, 0.002,
                   axis="X", segs=12, rot_euler_gltf=rot_p, mat_idx=1)

    extras_mats = [mats["tool_red"], mats["dark_iron"], mats["ext_cord"], mats["oil_yellow"], mats["used_oil"], mats["brushed_stainless"], mats["rubber_black"], mats["tig_weld"], mats["aged_brass"]]
    objs.append(finish_obj("garage_extras", bm, extras_mats, uv_scale=3.0, smooth_angle=35.0))

    # 3F. Articulated Pedestal Fan split into prop_fan_base -> prop_fan_head -> prop_fan_blades:
    #     - prop_fan_base: weighted base, telescoping stand pole, neck collar at (2.55, 0.0, -0.82)
    #     - prop_fan_head: child at neck pivot (0.0, 0.88, 0.0), oscillates smoothly around local +Y (rotation.y)
    #     - prop_fan_blades: child of prop_fan_head at blade hub (0.095, 0.10, 0.0), spins smoothly around local +X (rotation.x)
    objs.extend(_build_articulated_pedestal_fan(mats))

    # The extinguisher's printed wrap label (front 120 degrees of the cylinder) and its gauge face, mapped onto
    # tools/label_art extinguisher_label: label in the top 640 px, gauge face in the bottom-left 128 px cell.
    lb_bm = bmesh.new()
    lb_uv = lb_bm.loops.layers.uv.verify()
    lr, ly0, ly1, n_seg = ex_r + 0.0008, ex_y0 + 0.11, ex_y0 + 0.28, 16
    cols = []
    for i in range(n_seg + 1):
        t = i / n_seg
        th = math.pi + 1.05 - 2.10 * t
        cols.append((t, lb_bm.verts.new(g2b(ex_x + lr * math.cos(th), ly0, ex_z + lr * math.sin(th))),
                     lb_bm.verts.new(g2b(ex_x + lr * math.cos(th), ly1, ex_z + lr * math.sin(th)))))
    v_lo, v_hi = 128.0 / 768.0, 1.0
    for (t0, b0, t0v), (t1, b1, t1v) in zip(cols, cols[1:]):
        f = lb_bm.faces.new((b0, b1, t1v, t0v))
        for lp, uv in zip(f.loops, ((t0, v_lo), (t1, v_lo), (t1, v_hi), (t0, v_hi))):
            lp[lb_uv].uv = uv
    g_c = (ex_x - 0.0356, ex_y0 + 0.470, ex_z)
    ring = []
    for i in range(24):
        th = 2 * math.pi * i / 24
        ring.append((th, lb_bm.verts.new(g2b(g_c[0], g_c[1] + 0.0135 * math.sin(th), g_c[2] - 0.0135 * math.cos(th)))))
    ctr = lb_bm.verts.new(g2b(*g_c))
    for (th0, v0), (th1, v1) in zip(ring, ring[1:] + ring[:1]):
        f = lb_bm.faces.new((ctr, v0, v1))
        for lp, (du, dv) in zip(f.loops, ((0, 0), (math.cos(th0), math.sin(th0)), (math.cos(th1), math.sin(th1)))):
            lp[lb_uv].uv = (0.125 + 0.109 * du, 64.0 / 768.0 + 0.0729 * dv)
    objs.append(finish_obj("fire_extinguisher_label", lb_bm, [mats["extinguisher_label"]], smooth_angle=None, custom_uv=True))
    # Jack stands and the drain pan are separate nodes so garage_world.js can place them around the car
    objs.append(finish_obj("jack_stands", jacks_bm, extras_mats, uv_scale=3.0, smooth_angle=35.0))
    objs.append(finish_obj("drain_pan", pan_bm, extras_mats, uv_scale=3.0, smooth_angle=35.0))

    # 3G. Real CC0 Poly Haven laser-scanned old_tyre & metal_jerrycan grounded in car-bay corner & beside shelves!
    ph_corner_parts = []
    if os.path.exists(os.path.join(POLYHAVEN_DIR, "old_tyre", "old_tyre.gltf")):
        ph_corner_parts.append(
            import_polyhaven_asset(
                "old_tyre",
                target_parent_or_name="_ph_old_tyre",
                target_bbox_size_or_scale={"max_dim": 0.62},
                location=(-3.02, 0.0, -2.76),
                rotation_euler=(0.0, 0.0, math.radians(18.0)),
                decimate_ratio=0.28,
                max_tex_res=256,
            )
        )
    if os.path.exists(os.path.join(POLYHAVEN_DIR, "metal_jerrycan", "metal_jerrycan.gltf")):
        ph_corner_parts.append(
            import_polyhaven_asset(
                "metal_jerrycan",
                target_parent_or_name="_ph_metal_jerrycan",
                target_bbox_size_or_scale={"height": 0.46},
                location=(-2.48, 0.0, -2.86),
                rotation_euler=(0.0, 0.0, math.radians(-26.0)),
                decimate_ratio=0.30,
                max_tex_res=256,
            )
        )
    if ph_corner_parts:
        objs.append(_join_objects_into("garage_bay_props", ph_corner_parts, loc_gltf=(0.0, 0.0, 0.0)))

    # 3H. Blind-Photo Photorealism Tells Upgrades (non-superseded world-coord nodes aligned to garage_shell.glb):
    #     - garage_door_opener: 1990s chain-drive opener motor, galvanized T-rail, chain, trolley, J-arm, emergency pull cord, photo-eyes & wall switch
    #     - garage_floor_jack: heavy red hydraulic floor jack + pair of 3-ton jack stands parked along North brick wall
    #     - garage_wall_props: wall-mounted galvanized shop paper-towel holder w/ embossed blue Scott roll + coiled orange cord on J-hook
    #     - garage_ceiling_wiring: stapled yellow/white Romex runs along timber joists + hanging drop-light cord reel
    objs.append(_build_garage_door_opener(mats))
    objs.append(_build_garage_floor_jack_and_stands(mats))
    objs.append(_build_garage_wall_props(mats))
    objs.append(_build_garage_ceiling_wiring(mats))
    objs.append(_build_garage_rear_left_corner_props(mats))
    objs.extend(_build_garage_floor_drain_and_patina(mats))

    # 4. Cycles Ray-Traced Contact AO Receiver Mesh (garage_contact_ao: 1024x1024 RGBA atlas covering:
    #    - Bottom-left  (u: 0.0..0.5, v: 0.0..0.5): Concrete Garage Floor
    #    - Top half     (u: 0.0..1.0, v: 0.5..1.0): High-res 1024x512 Oak Workbench Top (calipers, dyno feet, vise, rag!)
    #    - Bottom-right (u: 0.5..1.0, v: 0.0..0.5): All 8 Metal Shelving Decks (S1..S4 on metal_shelving_bay & metal_shelving!)
    ao_bm = bmesh.new()
    ao_uv = ao_bm.loops.layers.uv.verify()

    def _add_baked_ao_plane(cx, cy, cz, sx, sz, u0, u1, v0, v1, yaw_deg=0.0):
        hw, hd = sx * 0.5, sz * 0.5
        c_y, s_y = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
        # Local corners (+X right, +Z front -> rotated cleanly in glTF XZ plane by yaw_deg matching Blender Z-rot!)
        # Note: Blender Z rotation by +theta maps (bx, by) -> (bx*c - by*s, bx*s + by*c); since bx=gx, by=-gz,
        # gx' = gx*c + gz*s, gz' = -gx*s + gz*c!
        local_corners = [(-hw, +hd), (+hw, +hd), (+hw, -hd), (-hw, -hd)]
        uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        verts = []
        for lx, lz in local_corners:
            wx = cx + (lx * c_y + lz * s_y)
            wz = cz + (-lx * s_y + lz * c_y)
            verts.append(ao_bm.verts.new(g2b(wx, cy, wz)))
        f = ao_bm.faces.new(verts)
        f.material_index = 0
        for lp, uv in zip(f.loops, uvs):
            lp[ao_uv].uv = uv

    # Bottom-left (512x512): Full Garage Concrete Floor Cycles AO (6.80m x 6.40m at y=0.0014)
    _add_baked_ao_plane(0.0, 0.0014, 0.0, 6.80, 6.40, 0.00, 0.50, 0.00, 0.50)
    # Top half (1024x512 -> 2.3mm x 1.6mm/px!): Oak Workbench Top Cycles Contact AO (y=0.9003 sits cleanly below caliper bottom!)
    # Receivers sit where garage_world.js LAYOUT puts their props (garage_contact_ao itself is not moved at run time)
    bx, bz, byaw = layout_place("workbench", 0.0, -2.55)
    _add_baked_ao_plane(bx, 0.9003, bz, 2.39, 0.84, 0.00, 1.00, 0.50, 1.00, yaw_deg=byaw)
    # Bottom-right (512x512 -> 8 x 256x128 tiles!): All 4 Metal Shelving Decks of metal_shelving_bay & metal_shelving!
    shelf_deck_ys = (0.4312, 0.9212, 1.4112, 1.9012)
    for si, sy in enumerate(shelf_deck_ys):
        v_lo = si * 0.125
        v_hi = (si + 1) * 0.125
        # Column 0 (u: 0.50..0.75): metal_shelving_bay at (-3.14, 0.0, -1.16), yaw=90.0 deg
        px, pz, pyaw = layout_place("metal_shelving_bay", -3.14, -1.16, 90.0)
        _add_baked_ao_plane(px, sy, pz, 0.96, 0.43, 0.50, 0.75, v_lo, v_hi, yaw_deg=pyaw)
        # Column 1 (u: 0.75..1.00): metal_shelving at (2.48, 0.0, -2.52), yaw=-24.0 deg
        px, pz, pyaw = layout_place("metal_shelving", 2.48, -2.52, -24.0)
        _add_baked_ao_plane(px, sy, pz, 0.96, 0.43, 0.75, 1.00, v_lo, v_hi, yaw_deg=pyaw)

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
    always_hidden = ["garage_contact_ao", "floor_oil_stains", "garage_floor_patina", "dyno_fluid"] + SHIP_BOX_TRANSIENT
    for nm in always_hidden:
        if nm in obj_by_name:
            obj_by_name[nm].hide_render = True
            obj_by_name[nm].hide_viewport = True

    def _bake_planar_ao(tag, cx, cy, cz, sx, sz, res_w, res_h, ao_dist, samples, extra_hide, yaw_deg=0.0):
        for nm in extra_hide:
            if nm in obj_by_name:
                obj_by_name[nm].hide_render = True
        bm_p = bmesh.new()
        uv_p = bm_p.loops.layers.uv.verify()
        hw, hd = sx * 0.5, sz * 0.5
        c_y, s_y = math.cos(math.radians(yaw_deg)), math.sin(math.radians(yaw_deg))
        corners = [(-hw, +hd), (+hw, +hd), (+hw, -hd), (-hw, -hd)]
        uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
        verts = []
        for lx, lz in corners:
            wx = cx + (lx * c_y + lz * s_y)
            wz = cz + (-lx * s_y + lz * c_y)
            verts.append(bm_p.verts.new(g2b(wx, cy, wz)))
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

    # 1. Bake Garage Concrete Floor Cycles AO (512x256, 48 samples, 0.90m ray radius -> compact & crisp!)
    # The contact AO receivers are baked in the room LAYOUT: occluders move there for these bakes and move back
    # afterward (the export keeps garage.glb's own placement; garage_world.js moves them at run time). The sedan
    # is garage_car.glb's now, so it casts no contact AO here.
    g2b_m = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    layout_saved = []
    for nm, m in layout_moves().items():
        o = obj_by_name.get(nm)
        if o is None:
            continue
        layout_saved.append((o, o.location.copy(), o.rotation_euler.copy(), o.scale.copy()))
        mm = Matrix([[m[c * 4 + r] for c in range(4)] for r in range(4)])
        o.matrix_world = g2b_m @ mm @ g2b_m.inverted() @ o.matrix_world
    car_hidden = []
    if "prop_car" in obj_by_name:
        for o in [obj_by_name["prop_car"]] + list(obj_by_name["prop_car"].children_recursive):
            car_hidden.append((o, o.hide_render))
            o.hide_render = True
    bpy.context.view_layer.update()

    print("[garage] Baking Cycles ray-traced Garage Floor Contact AO (512x256, 48 spp)...")
    floor_ao = _bake_planar_ao("floor", 0.0, 0.0014, 0.0, 6.80, 6.40, 512, 256, 0.90, 48, ["garage_floor"])

    # 2. Dual-Radius High-Res Oak Workbench Top Cycles Contact AO (1024x256 -> 2.3mm x 3.2mm/px!)
    #    Pass A: razor-sharp 0.024m contact crevice AO (96 spp, ZERO washout blur -> locks calipers, M6 bolts/washers, wrenches, 4 dyno feet & Wilton vise base!)
    #    Pass B: soft 0.24m ambient penumbra AO (48 spp -> realistic overhang darkening under vise, dyno rails & shipping box!)
    print("[garage] Baking Dual-Radius Cycles Oak Workbench Contact AO (1024x256, 96+48 spp)...")
    bx, bz, byaw = layout_place("workbench", 0.0, -2.55)
    bench_tight = _bake_planar_ao("bench_tight", bx, 0.9002, bz, 2.39, 0.84, 1024, 256, 0.024, 96, ["workbench", "garage_floor"], yaw_deg=byaw)
    bench_med = _bake_planar_ao("bench_med", bx, 0.9002, bz, 2.39, 0.84, 1024, 256, 0.24, 48, ["workbench", "garage_floor"], yaw_deg=byaw)

    # Gentle denoising blur + despeckling on concrete floor while keeping workbench 0mm contact crease razor sharp!
    fl_s = _box_blur(_box_blur(floor_ao, radius=2), radius=1)
    fl_alpha = np.clip(((1.0 - np.clip((fl_s - 0.02) / 0.88, 0.0, 1.0)) ** 1.24) * 0.90, 0.0, 0.90)
    fl_nbr = _box_blur(fl_alpha, radius=4)
    fl_alpha = np.where((fl_alpha < 0.20) & (fl_nbr < 0.045), 0.0, fl_alpha)

    bn_med_s = _box_blur(bench_med, radius=2)
    # Subtle banker-lamp directional penumbra shift (lamp at -0.34, 1.32, -2.42 casts soft shadow ~2px forward-left!)
    bn_shift = np.ones_like(bench_tight)
    bn_shift[:-1, :-2] = bench_tight[1:, 2:]
    bn_shift = _box_blur(bn_shift, radius=1)
    bn_tight_alpha = np.clip(((1.0 - np.clip((bench_tight - 0.01) / 0.92, 0.0, 1.0)) ** 0.96) * 0.97, 0.0, 0.97)
    bn_shift_alpha = np.clip(((1.0 - np.clip((bn_shift - 0.02) / 0.90, 0.0, 1.0)) ** 1.10) * 0.68, 0.0, 0.68)
    bn_med_alpha = np.clip(((1.0 - np.clip((bn_med_s - 0.02) / 0.88, 0.0, 1.0)) ** 1.12) * 0.88, 0.0, 0.88)
    bn_alpha = np.clip(np.maximum(np.maximum(bn_tight_alpha, bn_shift_alpha), bn_med_alpha), 0.0, 0.97)
    # Feather outer 6px edge of workbench AO decal so zero hard seam appears at oak slab bevel
    fe_y = np.minimum(np.linspace(0, 1, 256, dtype=np.float32), np.linspace(1, 0, 256, dtype=np.float32))
    fe_x = np.minimum(np.linspace(0, 1, 1024, dtype=np.float32), np.linspace(1, 0, 1024, dtype=np.float32))
    bn_edge = np.clip(fe_y[:, None] * 32.0, 0.0, 1.0) * np.clip(fe_x[None, :] * 48.0, 0.0, 1.0)
    bn_alpha = bn_alpha * bn_edge

    # 2A. Bake Dual-Radius Cycles Contact Shadows for ALL 8 Metal Shelving Decks (S1..S4 on metal_shelving_bay & metal_shelving!)
    #     Locks every bottle, gallon jug, spray can, bleach bottle, cordless drill, oil tin, cardboard box, billet & rag onto the steel!
    print("[garage] Baking Dual-Radius Cycles Contact AO on all 8 Metal Shelving Decks (256x64 each, 48 spp)...")
    shelf_quad = np.zeros((256, 512), dtype=np.float32)
    shelf_deck_ys = (0.4312, 0.9212, 1.4112, 1.9012)
    fe_sy = np.minimum(np.linspace(0, 1, 64, dtype=np.float32), np.linspace(1, 0, 64, dtype=np.float32))
    fe_sx = np.minimum(np.linspace(0, 1, 256, dtype=np.float32), np.linspace(1, 0, 256, dtype=np.float32))
    sh_edge = np.clip(fe_sy[:, None] * 14.0, 0.0, 1.0) * np.clip(fe_sx[None, :] * 24.0, 0.0, 1.0)
    shelf_units = [
        ("bay",) + layout_place("metal_shelving_bay", -3.14, -1.16, 90.0) + (0,),
        ("back",) + layout_place("metal_shelving", 2.48, -2.52, -24.0) + (256,),
    ]
    for u_tag, ux, uz, uyaw, col_off in shelf_units:
        for si, sy in enumerate(shelf_deck_ys):
            sh_tight = _bake_planar_ao(f"sh_{u_tag}_t{si}", ux, sy, uz, 0.96, 0.43, 256, 64, 0.048, 48, [], yaw_deg=uyaw)
            sh_med = _bake_planar_ao(f"sh_{u_tag}_m{si}", ux, sy, uz, 0.96, 0.43, 256, 64, 0.24, 32, [], yaw_deg=uyaw)
            sh_med_s = _box_blur(sh_med, radius=1)
            a_tight = np.clip(((1.0 - np.clip((sh_tight - 0.01) / 0.90, 0.0, 1.0)) ** 1.00) * 0.95, 0.0, 0.95)
            a_med = np.clip(((1.0 - np.clip((sh_med_s - 0.02) / 0.86, 0.0, 1.0)) ** 1.18) * 0.74, 0.0, 0.74)
            a_comb = np.clip(np.maximum(a_tight, a_med), 0.0, 0.95) * sh_edge
            r0 = si * 64
            shelf_quad[r0:r0 + 64, col_off:col_off + 256] = a_comb

    for o, loc, rot, scl in layout_saved:
        o.location, o.rotation_euler, o.scale = loc, rot, scl
    for o, hr in car_hidden:
        o.hide_render = hr
    bpy.context.view_layer.update()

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

    # Pack compact 1024x512 Mat_Contact_AO RGBA shadow atlas (clean noise-clamped alpha compresses to ~85 KB PNG!):
    #   bottom-left  (rows 0..256,   cols 0..512):   Concrete garage floor
    #   bottom-right (rows 0..256,   cols 512..1024): All 8 metal shelving decks (S1..S4 bay + back)
    #   top half     (rows 256..512, cols 0..1024): High-res 1024x256 oak workbench top!
    atlas_rgba = np.zeros((512, 1024, 4), dtype=np.float32)
    atlas_rgba[:, :, 0] = 0.012
    atlas_rgba[:, :, 1] = 0.010
    atlas_rgba[:, :, 2] = 0.008
    raw_a = np.zeros((512, 1024), dtype=np.float32)
    raw_a[0:256, 0:512] = fl_alpha
    raw_a[0:256, 512:1024] = shelf_quad
    raw_a[256:512, 0:1024] = bn_alpha
    # Clean zero-floor & 64-level quantization removes open-surface Monte Carlo alpha noise -> 4x smaller PNG with zero visual loss!
    raw_a = np.where(raw_a < 0.032, 0.0, np.round(raw_a * 64.0) / 64.0)
    atlas_rgba[:, :, 3] = np.clip(raw_a, 0.0, 0.97)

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
        ("prop_dyno_rig", 0.14, 32, 0.26, 1.32),
        ("prop_dyno_gauge", 0.14, 32, 0.26, 1.32),
        ("bench_vise", 0.20, 24, 0.26, 1.18),
        ("pegboard_tools", 0.16, 20, 0.32, 1.12),
        ("red_tool_chest", 0.32, 20, 0.26, 1.15),
        ("bench_tools", 0.16, 20, 0.32, 1.15),
        ("metal_shelving", 0.36, 16, 0.34, 1.12),
        ("metal_shelving_bay", 0.36, 16, 0.34, 1.12),
        ("garage_extras", 0.18, 20, 0.38, 1.02),
        ("prop_phone", 0.05, 24, 0.38, 1.02),
        ("prop_phone_rest_cord", 0.05, 20, 0.42, 1.02),
        ("prop_phone_handset", 0.05, 24, 0.38, 1.02),
        ("jack_stands", 0.18, 20, 0.38, 1.02),
        ("drain_pan", 0.18, 20, 0.38, 1.02),
        ("garage_door_opener", 0.22, 16, 0.44, 1.02),
        ("garage_floor_jack", 0.20, 20, 0.38, 1.02),
        ("garage_wall_props", 0.16, 18, 0.40, 1.02),
        ("garage_ceiling_wiring", 0.18, 14, 0.46, 1.02),
    ]
    exempt_mat_substrings = ("borosilicate", "gauge_glass", "dyno_gauge_dial", "headlight", "amber_lens", "taillight", "car_glass", "edison", "shop_tube", "moonlight")
    # Localized oil/threadlock crevice grime hotspots in prop_dyno_rig local glTF coords (upright base welds, bracket bolts, manifold bolt collars)
    dyno_grime_pts = [
        (-0.118, 0.030, -0.022), (+0.118, 0.030, -0.022),
        (-0.118, 0.068, -0.012), (+0.118, 0.068, -0.012),
        (-0.118, 0.262, -0.012), (+0.118, 0.262, -0.012),
        (-0.118, 0.029, +0.062), (+0.118, 0.029, +0.062),
        (-0.118, 0.029, -0.062), (+0.118, 0.029, -0.062),
        (-0.044, 0.068, +0.004), (-0.044, 0.262, +0.004),
    ]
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
            is_car_paint = ("car_charcoal" in mn or "car_hood_underside" in mn)
            is_braid = ("braided_steel" in mn)
            for li in poly.loop_indices:
                if is_exempt:
                    ca.data[li].color = (1.0, 1.0, 1.0, 1.0)
                else:
                    raw = float(ca.data[li].color[0])
                    if is_car_paint:
                        # Keep metallic car paint & satin under-hood stamped ribs luminous while grounding crevices
                        v = 0.64 + 0.36 * (max(0.0, min(1.0, raw)) ** 0.85)
                        ca.data[li].color = (v, v, v, 1.0)
                    elif is_braid:
                        # Preserve crisp stainless braid contrast without over-darkening hose ends
                        v = 0.62 + 0.38 * (max(0.0, min(1.0, raw)) ** 0.85)
                        ca.data[li].color = (v, v, v, 1.0)
                    else:
                        v = min_ao + (1.0 - min_ao) * (max(0.0, min(1.0, raw)) ** gamma)
                        if nm == "prop_dyno_rig" and ("brushed_aluminum" in mn or "tig_weld" in mn):
                            v_co = me.vertices[me.loops[li].vertex_index].co
                            lx_g, ly_g, lz_g = v_co.x, v_co.z, -v_co.y
                            grime_acc = 0.0
                            for gx_p, gy_p, gz_p in dyno_grime_pts:
                                d2 = (lx_g - gx_p) ** 2 + (ly_g - gy_p) ** 2 + (lz_g - gz_p) ** 2
                                if d2 < 0.00055:
                                    grime_acc = max(grime_acc, math.exp(-d2 / 0.00016))
                            # Subtle dark oil/threadlock crevice grime strictly around bolt heads, gussets & TIG welds!
                            v *= (1.0 - 0.32 * grime_acc * (1.0 - 0.55 * raw))
                        # Subtle warm oily grime bias in deep crevices
                        ca.data[li].color = (min(1.0, v * 1.01), min(1.0, v * 0.992), min(1.0, v * 0.968), 1.0)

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
                # Subtle recessed mortar crevice darkening on the physically 3D-displaced back masonry wall (gz < -3.151)
                mortar_recess = max(0.0, min(1.0, (-3.1505 - gz) / 0.0085)) if gz < -3.140 else 0.0
                recess_k = 1.0 - 0.16 * mortar_recess
                # Warm yellowed moisture tint vs cool raw-concrete peel vs dark oil smudge
                r_c = (0.94 - 0.22 * peel - 0.08 * water_stain - 0.32 * (bench_smudge + chest_smudge) - 0.18 * floor_splash + 0.08 * (macro_p - 0.5)) * recess_k
                g_c = (0.93 - 0.23 * peel - 0.14 * water_stain - 0.34 * (bench_smudge + chest_smudge) - 0.20 * floor_splash + 0.06 * (macro_p - 0.5)) * recess_k
                b_c = (0.90 - 0.20 * peel - 0.22 * water_stain - 0.36 * (bench_smudge + chest_smudge) - 0.22 * floor_splash + 0.04 * (mid_p - 0.5)) * recess_k
                ca_w.data[li].color = (
                    max(0.38, min(1.0, r_c)),
                    max(0.36, min(1.0, g_c)),
                    max(0.34, min(1.0, b_c)),
                    1.0,
                )

    # 3C. Workbench Plank Seam Patina + Burnished Front-Edge Wear + Wilton Vise Jaw-Zone Oil/Filing Halo (works in BOTH Raster AND 96-spp GPU PT!)
    wb_obj = obj_by_name.get("workbench")
    if wb_obj is not None and wb_obj.type == "MESH":
        me_wb = wb_obj.data
        ca_wb = me_wb.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
        me_wb.color_attributes.active_color = ca_wb
        seam_zs = (-2.810, -2.635, -2.460, -2.280)
        for poly in me_wb.polygons:
            is_oak = poly.material_index == 0
            for li in poly.loop_indices:
                if not is_oak:
                    ca_wb.data[li].color = (1.0, 1.0, 1.0, 1.0)
                    continue
                co = me_wb.vertices[me_wb.loops[li].vertex_index].co
                gx_w, gy_w, gz_w = co.x, co.z, -co.y
                # 1. Darken strictly inside the 2.8mm recessed plank grooves
                near_seam = min(abs(gz_w - sz) for sz in seam_zs)
                s_k = 1.0
                if gy_w > 0.892 and gy_w < 0.8996 and near_seam < 0.0045:
                    depth_t = max(0.0, min(1.0, (0.8998 - gy_w) / 0.0028))
                    s_k *= (1.0 - 0.56 * depth_t)
                # 2. Realistic burnished darkened hand-and-sleeve wear along front bullnose work edge (gz > -2.22)!
                if gz_w > -2.24:
                    front_t = max(0.0, min(1.0, (gz_w - (-2.24)) / 0.115))
                    # Stronger wear in active working zone (-1.10 < gx < +0.55)
                    work_span = math.exp(-((gx_w + 0.35) / 0.95) ** 2)
                    s_k *= (1.0 - 0.22 * (front_t ** 1.35) * (0.45 + 0.55 * work_span))
                # 3. Concentrated oil/iron-filing patina & tight grounded darkening under & around the Wilton vise base (-1.05, -2.235) and dyno rig footprint (-0.76, -2.36)!
                d_vise = math.hypot(gx_w - (-1.05), gz_w - (-2.235))
                if d_vise < 0.28 and gy_w > 0.890:
                    vise_wear = math.exp(-(d_vise / 0.155) ** 2)
                    s_k *= (1.0 - 0.30 * vise_wear)
                d_dyno = math.hypot((gx_w - (-0.76)) * 0.85, (gz_w - (-2.36)) * 1.15)
                if d_dyno < 0.20 and gy_w > 0.890:
                    dyno_wear = math.exp(-(d_dyno / 0.125) ** 2)
                    s_k *= (1.0 - 0.16 * dyno_wear)
                # Subtle organic wood-aging modulation so no two planks look identical
                plank_mod = 0.97 + 0.04 * math.sin(gx_w * 2.1 + gz_w * 5.7)
                s_k = max(0.32, min(1.0, s_k * plank_mod))
                ca_wb.data[li].color = (s_k * 0.98, s_k * 0.95, s_k * 0.90, 1.0)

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
    # to the oak workbench top, metal shelving decks, dyno rig, vise, calipers, shop rag, engine bay & CMU walls!
    atlas_layout = [
        # The shell's world GLB (garage_shell.json "supersedesInGarageGlb") replaces the walls, floor, rafters,
        # doors and conduit, so they get no tiles here; the freed space goes to the bench, dyno and vise.
        # Row 0 (v: 0.00..0.34): Car (left) & HERO Oak Workbench (right)
        ("prop_car",           0.000, 0.000, 0.440, 0.340),
        ("workbench",          0.440, 0.000, 1.000, 0.340),
        # Row 1 (v: 0.34..0.68): Dyno Rig, its Pressure Gauge, Vise, Calipers, Assembly Mat
        ("prop_dyno_rig",      0.000, 0.340, 0.260, 0.680),
        ("prop_dyno_gauge",    0.260, 0.340, 0.420, 0.680),
        ("bench_vise",         0.420, 0.340, 0.640, 0.680),
        ("bench_calipers",     0.640, 0.340, 0.800, 0.680),
        ("assembly_mat",       0.800, 0.340, 1.000, 0.680),
        # Row 2 (v: 0.68..0.90): Bench Tools (red rag!), Tool Chest, HERO Metal Shelving Bay & Back, Pegboard
        ("bench_tools",        0.000, 0.680, 0.180, 0.900),
        ("red_tool_chest",     0.180, 0.680, 0.360, 0.900),
        ("metal_shelving_bay", 0.360, 0.680, 0.660, 0.900),
        ("metal_shelving",     0.660, 0.680, 0.860, 0.900),
        ("pegboard_panel",     0.860, 0.680, 0.930, 0.900),
        ("pegboard_tools",     0.930, 0.680, 1.000, 0.900),
        # Row 3 (v: 0.90..1.00): Shipping box (crisp thin paper wall_charts & bench_blueprints excluded)
    ]

    print(f"[garage] Packing non-overlapping UVMap_GI (TEXCOORD_1) across {len(atlas_layout)} hero garage meshes...")
    pad = 0.005  # ~5px gutter between object atlas tiles so mipmapping never bleeds across objects!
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
            island_margin=0.020,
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
        n_loops = len(me.loops)
        uv_flat = np.empty(n_loops * 2, dtype=np.float32)
        uv_gi.data.foreach_get("uv", uv_flat)
        uv_2d = np.nan_to_num(uv_flat.reshape((n_loops, 2)), nan=0.0, posinf=1.0, neginf=0.0)
        u_min, u_max = float(np.percentile(uv_2d[:, 0], 0.2)), float(np.percentile(uv_2d[:, 0], 99.8))
        v_min, v_max = float(np.percentile(uv_2d[:, 1], 0.2)), float(np.percentile(uv_2d[:, 1], 99.8))
        u_span = max(u_max - u_min, 1e-4)
        v_span = max(v_max - v_min, 1e-4)
        u_norm = np.clip((uv_2d[:, 0] - u_min) / u_span, 0.0, 1.0)
        v_norm = np.clip((uv_2d[:, 1] - v_min) / v_span, 0.0, 1.0)

        if nm == "garage_cmu_walls":
            # Give the 3D displaced back masonry wall a clean continuous orthographic UV2 region in the upper 52%
            # so Cycles 96-spp 6-bounce GI bakes razor-sharp mortar relief & shadow contact with zero Smart-UV fragmentation!
            uv_2d[:, 0] = uu0 + u_norm * du
            uv_2d[:, 1] = vv0 + v_norm * (dv * 0.45)
            bw_v0 = vv0 + dv * 0.48
            bw_dv = dv * 0.52
            for poly in me.polygons:
                if poly.normal.y < -0.25 and poly.center.y > 3.12:
                    for li in poly.loop_indices:
                        co = me.vertices[me.loops[li].vertex_index].co
                        tu = max(0.0, min(1.0, (co.x + 3.40) / 6.80))
                        tv = max(0.0, min(1.0, co.z / 3.00))
                        uv_2d[li, 0] = uu0 + tu * du
                        uv_2d[li, 1] = bw_v0 + tv * bw_dv
        elif nm == "workbench":
            # Give the hero Oak Workbench Top surface (>12x texels!) the entire upper 64% of workbench's UV2 tile!
            # Legs, frame & underside pack cleanly into the lower 34% (with 2% internal gutter).
            uv_2d[:, 0] = uu0 + u_norm * du
            uv_2d[:, 1] = vv0 + v_norm * (dv * 0.34)
            top_v0 = vv0 + dv * 0.36
            top_dv = dv * 0.64
            for poly in me.polygons:
                if poly.normal.z > 0.78 and poly.center.z > 0.892:
                    for li in poly.loop_indices:
                        co = me.vertices[me.loops[li].vertex_index].co
                        # Blender X in [-1.20, +1.20], Blender Y = -glTF Z in [+2.125, +2.975]
                        tu = max(0.0, min(1.0, (co.x + 1.20) / 2.40))
                        tv = max(0.0, min(1.0, (co.y - 2.125) / 0.85))
                        uv_2d[li, 0] = uu0 + tu * du
                        uv_2d[li, 1] = top_v0 + tv * top_dv
        elif nm in ("metal_shelving_bay", "metal_shelving"):
            # Give all 4 horizontal Metal Shelving Planks (S1..S4) dedicated orthographic UV2 strips in the upper 60%
            # so every single bottle, gallon jug, spray can, bleach bottle, drill & oil tin bakes crisp Cycles shadows!
            uv_2d[:, 0] = uu0 + u_norm * du
            uv_2d[:, 1] = vv0 + v_norm * (dv * 0.38)
            deck_zs = (0.430, 0.920, 1.410, 1.900)
            strip_v0 = vv0 + dv * 0.40
            strip_dv = dv * 0.60
            sub_pad = 0.004
            for poly in me.polygons:
                if poly.normal.z > 0.88 and poly.area > 0.0015:
                    cz = poly.center.z
                    matched_i = -1
                    for di, dz in enumerate(deck_zs):
                        if abs(cz - dz) < 0.018:
                            matched_i = di
                            break
                    if matched_i >= 0:
                        col_i = matched_i % 2
                        row_i = matched_i // 2
                        cu0 = uu0 + col_i * (du * 0.5) + sub_pad
                        cu_w = du * 0.5 - 2.0 * sub_pad
                        cv0 = strip_v0 + row_i * (strip_dv * 0.5) + sub_pad
                        cv_h = strip_dv * 0.5 - 2.0 * sub_pad
                        for li in poly.loop_indices:
                            co = me.vertices[me.loops[li].vertex_index].co
                            tu = max(0.0, min(1.0, (co.x + 0.52) / 1.04))
                            tv = max(0.0, min(1.0, (co.y + 0.25) / 0.50))
                            uv_2d[li, 0] = cu0 + tu * cu_w
                            uv_2d[li, 1] = cv0 + tv * cv_h
        else:
            uv_2d[:, 0] = uu0 + u_norm * du
            uv_2d[:, 1] = vv0 + v_norm * dv

        uv_gi.data.foreach_set("uv", uv_2d.ravel())

        # Restore primary PBR UV as active_render so TEXCOORD_0 stays intact and TEXCOORD_1 is UVMap_GI!
        uv0_layer.active_render = True
        me.uv_layers.active = uv0_layer
        packed_objs.append(o)

    # Create temporary world-space unified bake proxy joining all packed meshes so Cycles builds 1 BVH,
    # traces true multi-bounce room GI across every surface (with ALL workbench & shelf props casting shadows!),
    # and OpenImageDenoise cleans the entire 1024x1024 atlas at 96 samples!
    print("[garage] Setting up Blender 5.2 Cycles 6-bounce GI lightmap scene (96 spp, OpenImageDenoise)...")
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 96
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.sample_clamp_direct = 10.0
    scene.cycles.sample_clamp_indirect = 4.5

    # Hide decals & original lightmapped meshes during bake (originals replaced by unified proxy; lamp/window/fluid remain visible!)
    hide_during_bake = [o.name for o in packed_objs] + ["garage_contact_ao", "floor_oil_stains", "garage_floor_patina", "dyno_fluid"] + SHIP_BOX_TRANSIENT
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
    # 1. Warm 3000K Banker's Desk Lamp Area Emitter inside shade over oak workbench, dyno rig, vise & calipers (crisper contact penumbra!)
    gi_lights.append(add_light("GI_BankerLamp", "AREA", (-0.34, 1.32, -2.42), 92.0, (1.0, 0.72, 0.38), target_gltf=(-0.22, 0.90, -2.38), size_x=0.14, size_y=0.12))
    # 2. Warm overhead 4-foot fluorescent shop tube over the car bay, open hood, engine bay, shelving & red tool chest!
    gi_lights.append(add_light("GI_BayShopTube", "AREA", (-1.42, 2.58, -1.12), 190.0, (1.0, 0.89, 0.72), target_gltf=(-1.88, 0.75, -1.10), size_x=0.96, size_y=0.12))
    # 3. Warm-neutral 4-foot overhead fluorescent shop tube over center garage & workbench!
    gi_lights.append(add_light("GI_CenterShopTube", "AREA", (0.0, 2.49, -1.35), 140.0, (1.0, 0.92, 0.78), target_gltf=(0.15, 0.90, -2.15), size_x=1.05, size_y=0.14))
    # 4. Soft warm fill tube over right shelving & wall phone
    gi_lights.append(add_light("GI_ShelfFillArea", "AREA", (1.85, 2.38, -1.75), 68.0, (1.0, 0.84, 0.60), target_gltf=(2.35, 1.25, -1.90), size_x=0.55, size_y=0.18))
    # 5. Subtle cool night skylight area portal at West garage window
    gi_lights.append(add_light("GI_WestWindowNight", "AREA", (-3.22, 1.66, 0.45), 52.0, (0.58, 0.74, 1.0), target_gltf=(-1.10, 0.78, -0.75), size_x=1.45, size_y=0.66))
    # 6. Soft overhead fluorescent indirect bounce fill lifting open hood underside bracing, valve cover, alternator & front grille!
    gi_lights.append(add_light("GI_EngineBayBounce", "AREA", (-1.12, 1.88, -1.78), 46.0, (0.98, 0.95, 0.90), target_gltf=(-1.40, 0.78, -1.12), size_x=0.95, size_y=0.55))
    gi_lights.append(add_light("GI_HoodUnderBounce", "AREA", (-1.18, 1.04, -1.76), 62.0, (0.95, 0.96, 1.0), target_gltf=(-1.54, 1.38, -0.73), size_x=1.15, size_y=0.72))
    # 7. Physical backlit emerald-green transmitted caustic emitter right at base of borosilicate sight cylinder!
    gi_lights.append(add_light("GI_DynoEmeraldCaustic", "POINT", (-0.804, 1.125, -2.356), 2.4, (0.14, 1.0, 0.22), radius=0.024))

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
    print("[garage] Running Blender 5.2 Cycles 6-bounce path-traced GI bake (1024x1024, 96 spp, OIDN)...")
    bpy.ops.object.bake(type="DIFFUSE")

    # Post-process linear Cycles irradiance: gentle 2px blur cleans any low-texel polygon seams on car hood while keeping contact shadows crisp!
    raw_buf = np.empty(LM_RES * LM_RES * 4, dtype=np.float32)
    lm_img.pixels.foreach_get(raw_buf)
    lm_arr = raw_buf.reshape((LM_RES, LM_RES, 4))
    rgb_lin = np.maximum(lm_arr[:, :, :3], 0.0)
    rgb_sm = np.stack([_box_blur(rgb_lin[:, :, c], radius=1) for c in range(3)], axis=-1)
    rgb_clean = 0.72 * rgb_lin + 0.28 * rgb_sm
    # Calibrated Reinhard headroom roll-off preserving rich warm oak color bleed & dark contact shadows without clipping!
    rgb_scaled = (rgb_clean * 0.74) / (1.0 + 0.54 * rgb_clean)
    rgb_final = np.clip(rgb_scaled * 0.95 + np.array([0.036, 0.033, 0.028], dtype=np.float32), 0.0, 0.96)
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
# ---------------------------------------------------------------------------
# American flag on the back wall, above the pegboard
# ---------------------------------------------------------------------------
# Field to Executive Order 10834 proportions (hoist 0.50 m, fly 0.95 m) with a 35 mm canvas heading at the hoist.
# Hung flat with the canton at the top left from three nails level along the top edge (through the top heading
# grommet, the middle of the top hem and the top hem near the fly), so the top edge scallops between them.
FLAG_HOIST = 0.50
FLAG_FLY = 0.95
FLAG_HEADING = 0.035
FLAG_LEFT_X = -(FLAG_FLY + FLAG_HEADING) * 0.5
FLAG_TOP_Y = 2.66
# Front-most brick of garage_shell.glb's back wall (garage_wall_back bounds); nails stand 6 mm proud of it.
FLAG_WALL_Z = -3.143
FLAG_NAIL_Z = FLAG_WALL_Z + 0.006


def _build_flag_material():
    art = _load_label_art("us_flag", embed_as="gw_Flag_US_Bunting_albedo")
    relief = _load_label_art("mask_flag_relief")
    h, w = art.shape[0], art.shape[1]
    stars, seams, hems = relief[:, :, 0], relief[:, :, 1], relief[:, :, 2]
    heading_w = int(round(w * FLAG_HEADING / (FLAG_FLY + FLAG_HEADING)))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Plain weave about 2 mm per thread pair on the field, coarser duck on the heading
    pitch = np.where(xx < heading_w, 6.0, 4.0)
    weave = np.sin(xx * 2.0 * math.pi / pitch) * np.sin(yy * 2.0 * math.pi / pitch)
    # Satin-stitched stars stand proud with a soft shoulder; seams are folded double; hems and heading thicker
    height = (0.20 * weave + 2.2 * _box_blur(stars, 2) + 1.3 * _box_blur(seams, 2) + 0.9 * _box_blur(hems, 3))
    normal = _height_to_normal(height, 0.9)
    # ORM at half resolution: thread shading in seams, polyester-cotton roughness, glossier rayon stars
    s2 = lambda a: a[: h - h % 2, : w - w % 2].reshape(h // 2, 2, w // 2, 2).mean(axis=(1, 3))
    orm = np.stack([
        np.clip(1.0 - 0.10 * s2(seams) - 0.06 * s2(hems), 0.0, 1.0),
        np.clip(0.80 - 0.22 * s2(stars) + 0.08 * s2(hems), 0.0, 1.0),
        np.zeros((h // 2, w // 2), dtype=np.float32),
    ], axis=-1)
    _HQ_JPEG_IMAGES.add("gw_Flag_US_Bunting_normal")
    mat = make_pbr_mat("gw_Flag_US_Bunting", art, orm, normal, normal_strength=0.55)
    mat.use_backface_culling = False
    return mat


def _build_flag_contact_material(alpha):
    """Soft contact shadow on the brick around the flag: black with the given alpha (bottom-up), blended."""
    rgba = np.zeros(alpha.shape + (4,), dtype=np.float32)
    rgba[:, :, 3] = alpha
    mat = bpy.data.materials.new("gw_Flag_Contact_AO")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    bsdf.inputs["Roughness"].default_value = 1.0
    t_ao = nt.nodes.new("ShaderNodeTexImage")
    t_ao.image = _make_image_rgba("gw_Flag_Contact_AO_alpha", rgba, "Non-Color")
    nt.links.new(t_ao.outputs["Alpha"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    return mat


def _simulate_flag_drape(obj, pins_gltf, frames=90):
    """Cloth-simulate the flag against a collision plane at the brick face, held at the pins."""
    grp = obj.vertex_groups.new(name="pin")
    pins_b = [g2b(*p) for p in pins_gltf]
    idx = [v.index for v in obj.data.vertices if any((v.co - p).length < 0.011 for p in pins_b)]
    grp.add(idx, 1.0, "REPLACE")

    wall_bm = bmesh.new()
    corners = [wall_bm.verts.new(g2b(x, y, FLAG_WALL_Z)) for x, y in ((-1.2, 1.6), (1.2, 1.6), (1.2, 3.0), (-1.2, 3.0))]
    wall_bm.faces.new(corners)
    wall_me = bpy.data.meshes.new("flag_sim_wall")
    wall_bm.to_mesh(wall_me)
    wall_bm.free()
    wall = bpy.data.objects.new("flag_sim_wall", wall_me)
    bpy.context.collection.objects.link(wall)
    wall.modifiers.new("Collision", "COLLISION")
    wall.collision.thickness_outer = 0.0015
    wall.collision.cloth_friction = 12.0

    scene = bpy.context.scene
    prev_gravity = tuple(scene.gravity)
    # Gravity only: the cloth hangs straight down from its nails, the brick behind it stopping any fold that swings back
    scene.gravity = (0.0, 0.0, -9.81)
    mod = obj.modifiers.new("Cloth", "CLOTH")
    st = mod.settings
    st.quality = 10
    st.mass = 0.12
    st.tension_stiffness = 40.0
    st.compression_stiffness = 40.0
    st.shear_stiffness = 12.0
    st.bending_stiffness = 0.15
    st.air_damping = 2.0
    st.vertex_group_mass = "pin"
    # 1.5% of slack between the nails: shallow scallops along the top edge and soft folds below them
    st.shrink_min = -0.015
    cs = mod.collision_settings
    cs.use_collision = True
    cs.distance_min = 0.0012
    cs.use_self_collision = False
    mod.point_cache.frame_start = 1
    mod.point_cache.frame_end = frames
    for f in range(1, frames + 1):
        scene.frame_set(f)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)
    scene.frame_set(1)
    scene.gravity = prev_gravity
    bpy.data.objects.remove(wall, do_unlink=True)
    bpy.data.meshes.remove(wall_me)


def build_wall_flag(mats, frames=90):
    nx, ny = 96, 50
    width = FLAG_FLY + FLAG_HEADING
    bottom_y = FLAG_TOP_Y - FLAG_HOIST
    start_z = FLAG_NAIL_Z
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()
    grid = [[bm.verts.new(g2b(FLAG_LEFT_X + width * i / nx, bottom_y + FLAG_HOIST * j / ny, start_z)) for j in range(ny + 1)] for i in range(nx + 1)]
    for i in range(nx):
        for j in range(ny):
            f = bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
            for lp, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[uv_l].uv = (a / nx, b / ny)
    flag = finish_obj("wall_flag", bm, [_build_flag_material()], smooth_angle=None, custom_uv=True)
    # The front must face the room (Blender -Y): the depth pre-pass and shadow maps draw front faces only, and an
    # open grid's recalculated normals can point into the wall, which lets SSAO print the brick through the cloth
    if sum(p.normal.y for p in flag.data.polygons) > 0.0:
        flag.data.flip_normals()

    grommet_x = FLAG_LEFT_X + FLAG_HEADING * 0.5
    # Three nails level along the top edge: through the top heading grommet, the middle of the top hem and the
    # top hem 25 mm in from the fly, so the fly corner droops a little below the nail line. The bottom grommet
    # has no nail and rides on the cloth.
    nail_y = FLAG_TOP_Y - 0.014
    pins = [
        (grommet_x, nail_y, start_z),
        (FLAG_LEFT_X + width * 0.5, nail_y, start_z),
        (FLAG_LEFT_X + width - 0.025, nail_y, start_z),
    ]
    bottom_grommet = Vector(g2b(grommet_x, bottom_y + 0.014, start_z))
    bottom_vi = min(range(len(flag.data.vertices)), key=lambda vi: (flag.data.vertices[vi].co - bottom_grommet).length)
    _simulate_flag_drape(flag, pins, frames)
    bg = flag.data.vertices[bottom_vi].co
    bottom_grommet_gltf = (bg.x, bg.z, -bg.y)

    # Fold shading from the draped shape: cloth lying in a valley against the brick is darker than a raised fold
    me = flag.data
    dist = np.array([v.co.y for v in me.vertices], dtype=np.float32).reshape(nx + 1, ny + 1)
    lift = (g2b(0, 0, FLAG_WALL_Z).y - dist)
    near = _box_blur(lift, 3)
    ao = np.clip(1.0 - 9.0 * np.maximum(near - lift, 0.0) - 1.5 * np.maximum(0.004 - lift, 0.0), 0.72, 1.0)
    col = me.color_attributes.new("Col", "BYTE_COLOR", "POINT")
    flat = ao.reshape(-1)
    for vi in range(len(me.vertices)):
        a = float(flat[vi])
        col.data[vi].color = (a, a, a, 1.0)
    me.color_attributes.active_color = col

    # Brass grommets on the heading and three nail heads
    hw_bm = bmesh.new()
    bm_lathe_gltf(hw_bm, (bottom_grommet_gltf[0], bottom_grommet_gltf[1], bottom_grommet_gltf[2] - 0.0004), [(0.0042, 0.0), (0.0092, 0.0), (0.0094, 0.0010), (0.0080, 0.0021), (0.0052, 0.0021), (0.0040, 0.0010)], segs=28, mat_idx=0)
    grommet = [(0.0042, 0.0), (0.0092, 0.0), (0.0094, 0.0010), (0.0080, 0.0021), (0.0052, 0.0021), (0.0040, 0.0010)]
    nail = [(0.0, 0.0032), (0.0018, 0.0030), (0.0029, 0.0022), (0.0031, 0.0010), (0.0012, 0.0010), (0.0012, -0.006), (0.0, -0.006)]
    for k, (px, py, pz) in enumerate(pins):
        if k == 0:
            bm_lathe_gltf(hw_bm, (px, py, pz - 0.0004), grommet, segs=28, mat_idx=0)
        bm_lathe_gltf(hw_bm, (px, py, pz + (0.0016 if k == 0 else 0.0008)), nail, segs=20, mat_idx=1)
    hardware = finish_obj("wall_flag_hardware", hw_bm, [mats["aged_brass"], mats["dark_iron"]], smooth_angle=40.0, custom_uv=False)

    # Contact shadow: a soft band on the brick around the outline, wider where the cloth stands off the wall
    S_W, S_H, margin = 512, 288, 0.045
    x0, x1 = FLAG_LEFT_X - margin, FLAG_LEFT_X + width + margin
    y0, y1 = bottom_y - 0.06 - margin, FLAG_TOP_Y + margin
    mask = np.zeros((S_H, S_W), dtype=np.float32)
    lift_img = np.zeros((S_H, S_W), dtype=np.float32)
    lift_flat = lift.reshape(-1)
    for vi, v in enumerate(me.vertices):
        gx, gy = v.co.x, v.co.z
        px = int((gx - x0) / (x1 - x0) * (S_W - 1))
        py = int((gy - y0) / (y1 - y0) * (S_H - 1))
        if 0 <= px < S_W and 0 <= py < S_H:
            mask[py, px] = 1.0
            lift_img[py, px] = max(lift_img[py, px], float(lift_flat[vi]))
    mask = np.clip(_box_blur(mask, 2) * 4.0, 0.0, 1.0)
    alpha = np.clip(0.42 * _box_blur(mask, 4) + 30.0 * _box_blur(lift_img, 10), 0.0, 0.55) * (1.0 - mask)
    dec_bm = bmesh.new()
    uv_d = dec_bm.loops.layers.uv.verify()
    dz = FLAG_WALL_Z + 0.0004
    dv = [dec_bm.verts.new(g2b(x, y, dz)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    df = dec_bm.faces.new(dv)
    for lp, uvc in zip(df.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        lp[uv_d].uv = uvc
    contact = finish_obj("wall_flag_contact_ao", dec_bm, [_build_flag_contact_material(alpha)], smooth_angle=None, custom_uv=True)

    for child in (hardware, contact):
        child.parent = flag
    return [flag, hardware, contact]


def write_manifest(all_objs):
    total_tris = 0
    nodes_info = {}
    for o in all_objs:
        if o is None or o.type != "MESH" or o.data is None:
            continue
        tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
        total_tris += tris
        gx, gy, gz = o.location.x, o.location.z, -o.location.y
        nodes_info[o.name] = {
            "positionGltf": [round(gx, 4), round(gy, 4), round(gz, 4)],
            "triangles": tris,
            "materials": len(o.data.materials),
        }
    fan_dir = Vector((-0.95, 0.0, -0.30)).normalized()
    fan_base_yaw = round(math.atan2(-fan_dir.z, fan_dir.x), 5)
    manifest = {
        "scene": "Epiphany_Act1_Garage",
        "units": "meters_gltf_yup",
        "bounds": {"x": [-3.4, 3.4], "y": [0.0, 3.0], "z": [-3.2, 3.2]},
        "floorY": 0.0,
        "workbenchTopY": 0.90,
        "assemblyMatTopY": 0.904,
        "interactiveProps": {
            "prop_lamp": {"pos": [-0.50, 0.90, -2.72], "role": "Articulated CC0 Poly Haven swing-arm workbench desk lamp"},
            "prop_phone": {"pos": [1.48, 1.56, -3.10], "role": "Vintage cream wall telephone for OEM pilot orders"},
            "prop_phone_handset": {"pos": [1.432, 1.558, -3.000], "role": "Removable phone handset (jiggles/lifts on ring)"},
            "prop_dyno_rig": {"pos": [-0.76, 0.90, -2.36], "role": "Benchtop 316 stainless & borosilicate thermal-flow dyno test rig"},
            "prop_dyno_witness_towel": {
                "parent": "prop_dyno_rig",
                "pos": [-0.560, 0.90, -2.336],
                "role": "Clean folded off-white cotton shop witness towel directly beneath dyno bypass barb",
            },
            "dyno_fluid": {"pos": [-0.804, 1.006, -2.356], "role": "Translucent emerald glycol fluid column with meniscus (scale Y for thermal expansion)"},
            "dyno_gauge_needle": {"pos": [-0.698, 1.068, -2.3265], "role": "Animated Bourdon pressure gauge needle pivot (second-order spring-mass Z sweep)"},
            "prop_dyno_needle": {"pos": [-0.698, 1.068, -2.3265], "role": "Alias coordinates for Bourdon pressure gauge needle pivot"},
            "prop_ship_box": {"pos": [0.88, 0.90, -2.45], "role": "12 x 10 x 6 in single-wall kraft shipping box body, under box_root"},
            "prop_ship_lid": {"pos": [0.88, 0.90, -2.45], "role": "Group of the box's four top flaps (flap_end_a/b, flap_long_a/b; extras.closedDeg)"},
            "prop_house_door": {"pos": [3.35, 0.0, 0.80], "role": "Interior house door (click to sleep & advance day)"},
            "prop_car": {"pos": [-1.85, 0.0, 0.35], "role": "Subdivision-smooth late-90s metallic sedan with stamped open hood & detailed DOHC engine bay"},
            "prop_fan_base": {"pos": [2.55, 0.0, -0.82], "role": "Articulated pedestal fan weighted base, telescoping stand pole and neck collar"},
            "prop_fan_head": {
                "parent": "prop_fan_base",
                "localPos": [0.0, 0.88, 0.0],
                "worldPos": [2.55, 0.88, -0.82],
                "oscillateAxis": "y",
                "baseYawRad": fan_base_yaw,
                "role": "Oscillating pedestal fan head (yoke, motor, wire cages, badge, oscillation knob; rotate around local Y)",
            },
            "prop_fan_blades": {
                "parent": "prop_fan_head",
                "localPos": [0.095, 0.10, 0.0],
                "spinAxis": "x",
                "role": "Pedestal fan 3-blade rotor pivoted at exact blade hub center (spin around local +X via rotation.x)",
            },
            "red_tool_chest_drawer_0": {
                "parent": "red_tool_chest",
                "pullAxis": "z",
                "pullMax": 0.24,
                "role": "Articulated top full-width drawer of red_tool_chest with inner box, socket rail, sockets, screwdrivers and wrenches (slide along local +Z)",
            },
            "prop_family_photo": {
                "parent": "shelf_family_photo",
                "shelfParent": "metal_shelving",
                "shelfLocalPos": [0.03, 0.9205, 0.15],
                "role": "Framed family photo standing on NE shelving middle shelf (shelf_family_photo anchor preserved)",
            },
            "prop_shop_radio": {
                "parent": "metal_shelving",
                "shelfLocalPos": [0.21, 1.41, 0.045],
                "role": "Vintage 1980s/90s portable AM/FM shop radio with backlit amber tuning dial, speaker grille, knobs and extended chrome antenna",
            },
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
            "cyclesGiSamples": 96,
            "polyhavenPhotogrammetry": True,
            "polyhavenAssets": sorted(_POLYHAVEN_RAW_CACHE.keys()),
            "polyhavenPbrSurfaces": [
                "brick_wall_08",
                "wood_table_worn",
                "concrete_floor_worn_001",
            ],
            "displaced3dBackWall": True,
            "displaced3dReliefMm": 10.0,
        },
        "totalTriangles": total_tris,
        "objectCount": len(all_objs),
        "objects": nodes_info,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"[garage] Wrote manifest {OUT_JSON} ({len(all_objs)} objects, {total_tris} tris)")


def _remove_world_glb_superseded():
    """Drop the nodes a world GLB (assets/*.json with "supersedesInGarageGlb") now builds, so players do not
    download them twice. They stay in the scene until here because the AO and lightmap bakes need their bounce
    and shadow on the objects garage.glb keeps."""
    names = set()
    assets_dir = os.path.join(REPO_ROOT, "assets")
    for fn in sorted(os.listdir(assets_dir)):
        if not fn.endswith(".json"):
            continue
        try:
            with open(os.path.join(assets_dir, fn)) as f:
                spec = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(spec, dict) and isinstance(spec.get("supersedesInGarageGlb"), list):
            names.update(spec["supersedesInGarageGlb"])
    removed = []
    for name in sorted(names):
        obj = bpy.data.objects.get(name)
        if obj is None:
            continue
        for o in list(obj.children_recursive) + [obj]:
            bpy.data.objects.remove(o, do_unlink=True)
        removed.append(name)
    print(f"[garage] Not exported (built by world GLBs): {', '.join(removed) or 'none'}")


def export_glb():
    _remove_world_glb_superseded()
    # Release fake-user template meshes so only live scene meshes & shared materials export
    for entry in _POLYHAVEN_RAW_CACHE.values():
        for me_tmpl in entry["submeshes"].values():
            me_tmpl.use_fake_user = False
        for m_tmpl in entry["mats"]:
            m_tmpl.use_fake_user = False
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_vertex_color="ACTIVE",
        export_image_format="JPEG",
        export_image_quality=41,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=10,
        export_draco_position_quantization=12,
        export_draco_normal_quantization=9,
        export_draco_texcoord_quantization=10,
        export_extras=True,
    )
    _swap_glb_images(OUT_GLB)
    sz = os.path.getsize(OUT_GLB)
    print(f"[garage] Exported {OUT_GLB} ({sz / (1024 * 1024):.2f} MB)")


def _swap_glb_images(glb_path, hq_quality=88):
    """Replace the exporter's low-quality JPEGs of readable surfaces inside the GLB.

    Label art (_LABEL_ART_EMBEDS) goes in as its original WebP bytes (EXT_texture_webp). Images in
    _HQ_JPEG_IMAGES are re-encoded from Blender at hq_quality. Everything else is untouched.
    """
    # Only images an exported mesh still uses: nodes a world GLB supersedes (the sedan's engine labels) are gone
    exported = {n.image.name for o in bpy.data.objects if o.type == "MESH" for m in o.data.materials
                if m and m.use_nodes for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image}
    swaps = {}
    for img_name, art_path in _LABEL_ART_EMBEDS.items():
        if img_name not in exported:
            continue
        with open(art_path, "rb") as f:
            swaps[img_name] = (f.read(), "image/webp")
    with tempfile.TemporaryDirectory() as tmp_dir:
        for img_name in sorted(_HQ_JPEG_IMAGES & exported):
            img = bpy.data.images.get(img_name)
            if img is None:
                raise KeyError(f"HQ image {img_name} is not in the scene")
            tmp_path = os.path.join(tmp_dir, img_name + ".jpg")
            img.file_format = "JPEG"
            img.save(filepath=tmp_path, quality=hq_quality, save_copy=True)
            with open(tmp_path, "rb") as f:
                swaps[img_name] = (f.read(), "image/jpeg")

    with open(glb_path, "rb") as f:
        data = f.read()
    json_len = struct.unpack_from("<I", data, 12)[0]
    gltf = json.loads(data[20:20 + json_len])
    bin_start = 20 + json_len + 8
    blob = data[bin_start:bin_start + struct.unpack_from("<I", data, 20 + json_len)[0]]

    payload_by_view = {}
    webp_images = set()
    found = set()
    for idx, im in enumerate(gltf.get("images", [])):
        if im.get("name") in swaps:
            payload, mime = swaps[im["name"]]
            payload_by_view[im["bufferView"]] = payload
            im["mimeType"] = mime
            found.add(im["name"])
            if mime == "image/webp":
                webp_images.add(idx)
    missing = set(swaps) - found
    if missing:
        raise KeyError(f"GLB has no image named {sorted(missing)}")

    out = bytearray()
    for vi, bv in enumerate(gltf["bufferViews"]):
        start = bv.get("byteOffset", 0)
        chunk = payload_by_view.get(vi, blob[start:start + bv["byteLength"]])
        out.extend(b"\x00" * (-len(out) % 4))
        bv["byteOffset"] = len(out)
        bv["byteLength"] = len(chunk)
        out.extend(chunk)
    out.extend(b"\x00" * (-len(out) % 4))
    gltf["buffers"][0]["byteLength"] = len(out)

    if webp_images:
        for tex in gltf.get("textures", []):
            if tex.get("source") in webp_images:
                tex.setdefault("extensions", {})["EXT_texture_webp"] = {"source": tex.pop("source")}
        for key in ("extensionsUsed", "extensionsRequired"):
            if "EXT_texture_webp" not in gltf.setdefault(key, []):
                gltf[key].append("EXT_texture_webp")

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_bytes += b" " * (-len(json_bytes) % 4)
    with open(glb_path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(json_bytes) + 8 + len(out)))
        f.write(struct.pack("<I4s", len(json_bytes), b"JSON"))
        f.write(json_bytes)
        f.write(struct.pack("<I4s", len(out), b"BIN\x00"))
        f.write(out)
    print(f"[garage] Embedded {len(webp_images)} label-art WebP and {len(swaps) - len(webp_images)} HQ JPEG images")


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
    all_objs.extend(build_story_props(mats))
    bake_cycles_ao_maps_and_vcols(all_objs, mats)
    bake_cycles_gi_lightmap(all_objs, mats)
    # After the bakes: garage.py's own back wall stands 23 mm in front of garage_shell.glb's brick, where the
    # flag hangs, so the flag carries its own fold shading and contact shadow instead
    all_objs.extend(build_wall_flag(mats))
    write_manifest(all_objs)
    export_glb()
    if os.environ.get("EPIPHANY_SKIP_CYCLES") != "1":
        render_first_person_proof()


if __name__ == "__main__":
    main()
