#!/usr/bin/env python3
"""
Epiphany Act 2 & Act 3: Studio-Grade CC0 MakeHuman Anatomical Humans,
Photogrammetry Face Projection, Strand-by-Strand 3D Hair Groom (hair_strands_sheet.jpg),
Macro Corneal Eyes (eyes_highpoly.obj + eye_iris_macro.jpg), Conforming Tailored PBR
Workwear/Suits & Prop Pack (Blender 5.2 LTS)

The 8 human archetypes are built by mpfb2_humans.py from MPFB2 (MakeHuman, CC0) bodies and
garments. Run with BLENDER_USER_RESOURCES=/tmp/mpfb2_studio/blender_user so Blender finds the MPFB2
extension and the staged asset packs. The procedural character builder below is the fallback
(EPIPHANY_PROCEDURAL_CREW=1). This file also builds the prop pack and exports the GLB.

Exports (relative to repo root):
  - assets/crew_workers.glb (Draco-compressed, <= 6.5 MB)
  - Optional Cycles macro/closeup/lineup critique renders when EPIPHANY_RENDER_CREW_PREVIEW=1

Top-level glTF hierarchy (Y-up meters, facing +Z):
  - worker_machinist  (Carlos / Marek, 1.78m)  -> body, head, arm_l (-> forearm_l), arm_r (-> forearm_r)
  - worker_mechanic   (Devon / Jules, 1.81m)   -> body, head, arm_l (-> forearm_l), arm_r (-> forearm_r)
  - worker_carpenter  (Hector / Elena, 1.75m)  -> body, head, arm_l (-> forearm_l), arm_r (-> forearm_r)
  - worker_packer     (Big Ray / Toby, 1.83m)  -> body, head, arm_l (-> forearm_l), arm_r (-> forearm_r)
  - investor_exec_m   (Seated Male Partner)    -> legs, torso -> head, arm_l (-> forearm_l), arm_r (-> forearm_r)
  - investor_exec_f   (Seated Female Partner)  -> legs, torso -> head, arm_l (-> forearm_l), arm_r (-> forearm_r)
  - prop_folding_table
  - prop_tool_bin
  - prop_torque_driver
"""

import math
import os
import struct
import sys
import tempfile
import zlib
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CC0_DIR = os.path.join(REPO_ROOT, "assets", "cc0_human")
TARGETS_DIR = os.path.join(CC0_DIR, "targets")
PLATES_DIR = os.path.join(REPO_ROOT, "assets", "pbr_plates")
POLYHAVEN_TEX_DIR = (
    "/home/tim/projects/epiphany/assets/cc0_polyhaven_tex"
    if os.path.isdir("/home/tim/projects/epiphany/assets/cc0_polyhaven_tex")
    else os.path.join(REPO_ROOT, "assets", "cc0_polyhaven_tex")
)
FACE_DIR = os.path.join(os.path.dirname(__file__), "textures")
LPS_HEAD_DIR = "/tmp/epiphany_cc0_scout/models/LeePerrySmith"
LPS_HEAD_GLB = os.path.join(LPS_HEAD_DIR, "LeePerrySmith.glb")
LPS_NORMAL_JPG = os.path.join(LPS_HEAD_DIR, "Infinite-Level_02_Tangent_SmoothUV.jpg")
OUT_GLB = os.path.join(REPO_ROOT, "assets", "crew_workers.glb")
TMP_TEX_DIR = os.path.join(tempfile.gettempdir(), "epiphany_crew_tex_cache")
PREVIEW_LINEUP_PNG = "/tmp/epiphany_crew_lineup.png"
PREVIEW_FACES_PNG = "/tmp/epiphany_crew_faces_closeup.png"
PREVIEW_MACRO_PNG = "/tmp/epiphany_crew_macro_pair.png"
os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
os.makedirs(TMP_TEX_DIR, exist_ok=True)


def g2b(gx, gy, gz):
    return Vector((float(gx), float(-gz), float(gy)))


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


# ---------------------------------------------------------------------------
# NumPy Image, Filtering, PBR Plate & Compact JPEG/PNG Packing Helpers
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
        out += amp * _tile_noise(size, freq, seed + i * 97)
        tot += amp
        amp *= 0.52
    return out / max(tot, 1e-6)


def _box_blur_2d(arr, radius=3):
    out = arr.astype(np.float32)
    k = 2 * radius + 1
    for axis in (0, 1):
        pad_w = [(0, 0), (0, 0)]
        pad_w[axis] = (radius, radius)
        padded = np.pad(out, pad_w, mode="edge")
        cs = np.cumsum(padded, axis=axis)
        if axis == 0:
            out = (cs[k - 1:, :] - np.vstack([np.zeros((1, out.shape[1]), dtype=np.float32), cs[:-k, :]])) / k
        else:
            out = (cs[:, k - 1:] - np.hstack([np.zeros((out.shape[0], 1), dtype=np.float32), cs[:, :-k]])) / k
    return out


def _height_to_normal(height, strength=2.0):
    gy = np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)
    gx = np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([(nx * inv) * 0.5 + 0.5, (ny * inv) * 0.5 + 0.5, (nz * inv) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb, 0.0, 1.0)


def _smoothstep(edge0, edge1, x):
    denom = edge1 - edge0
    denom = np.where(np.abs(denom) < 1e-6, 1e-6, denom)
    t = np.clip((x - edge0) / denom, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _bilinear_sample(src_rgb, u_grid, v_grid):
    sh, sw, _ = src_rgb.shape
    fx = np.clip(u_grid, 0.0, 1.0) * (sw - 1.001)
    fy = np.clip(v_grid, 0.0, 1.0) * (sh - 1.001)
    x0 = np.floor(fx).astype(np.int32)
    y0 = np.floor(fy).astype(np.int32)
    x1 = np.minimum(x0 + 1, sw - 1)
    y1 = np.minimum(y0 + 1, sh - 1)
    wx = (fx - x0)[:, :, None]
    wy = (fy - y0)[:, :, None]
    return (
        (src_rgb[y0, x0] * (1.0 - wx) + src_rgb[y0, x1] * wx) * (1.0 - wy)
        + (src_rgb[y1, x0] * (1.0 - wx) + src_rgb[y1, x1] * wx) * wy
    )


def _resize_rgb(arr, out_h, out_w):
    u = np.linspace(0.0, 1.0, out_w, dtype=np.float32)
    v = np.linspace(0.0, 1.0, out_h, dtype=np.float32)
    uu, vv = np.meshgrid(u, v)
    return _bilinear_sample(arr, uu, vv)


def _load_rgb(path, colorspace=None):
    img = bpy.data.images.load(path, check_existing=False)
    if colorspace is not None:
        img.colorspace_settings.name = colorspace
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    return buf.reshape((h, w, 4))[:, :, :3].copy()


def _load_ph_rgb(asset_name, filename, colorspace="sRGB"):
    """Load a cached CC0 Poly Haven 1K fabric/leather texture with exact colorspace before pixel readout."""
    full = os.path.join(POLYHAVEN_TEX_DIR, asset_name, filename)
    if not os.path.exists(full):
        raise FileNotFoundError(f"Missing CC0 Poly Haven texture: {full}")
    return _load_rgb(full, colorspace=colorspace)


def _combine_normals(nrm_a, nrm_b, wa=1.0, wb=1.0):
    """Combine two OpenGL tangent-space normal maps cleanly and renormalize."""
    ax = (nrm_a[:, :, 0] * 2.0 - 1.0) * wa
    ay = (nrm_a[:, :, 1] * 2.0 - 1.0) * wa
    az = np.maximum(0.08, nrm_a[:, :, 2] * 2.0 - 1.0)
    bx = (nrm_b[:, :, 0] * 2.0 - 1.0) * wb
    by = (nrm_b[:, :, 1] * 2.0 - 1.0) * wb
    nx = ax + bx
    ny = ay + by
    nz = az
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.clip(np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1), 0.0, 1.0)


def _crop_seamless_leather(arr):
    """Crop the unseamed right-hand aged leather grain region of fabric_leather_01 and mirror-blend edges seamlessly."""
    h, w, c = arr.shape
    x0 = int(round(w * 0.32))
    x1 = int(round(w * 0.96))
    sub = arr[:, x0:x1, :].copy()
    sh, sw, _ = sub.shape
    fade = min(40, sw // 6)
    alpha = np.linspace(0.0, 1.0, fade, dtype=np.float32)[None, :, None]
    left_edge = sub[:, :fade, :].copy()
    right_edge = sub[:, sw - fade:, :].copy()
    sub[:, :fade, :] = left_edge * alpha + right_edge[:, ::-1, :] * (1.0 - alpha)
    return sub


def _seamless_subcrop(arr, crop_sz, fade=24):
    """Extract a native-texel (crop_sz x crop_sz) weave sub-tile with smooth periodic wrap crossfade."""
    h, w, _ = arr.shape
    sz = min(crop_sz, h - fade, w - fade)
    sub = arr[:sz, :sz, :].copy()
    if fade > 0 and sz + fade <= min(h, w):
        ax = np.linspace(0.0, 1.0, fade, dtype=np.float32)[None, :, None]
        ay = np.linspace(0.0, 1.0, fade, dtype=np.float32)[:, None, None]
        sub[:, :fade, :] = sub[:, :fade, :] * ax + arr[:sz, sz:sz + fade, :] * (1.0 - ax)
        sub[:fade, :, :] = sub[:fade, :, :] * ay + arr[sz:sz + fade, :sz, :] * (1.0 - ay)
    return sub


def _write_compact_rgba_png(path, rgba_f32, quant_step=4):
    """Write a compact 8-bit RGBA PNG using vertical Up-filter (ideal for hair strands!) and zlib level 9."""
    # Flip Y so PNG top row matches Blender's bottom-up image pixel order
    u8 = np.clip(np.round(rgba_f32[::-1, :, :] * 255.0), 0, 255).astype(np.uint8)
    if quant_step > 1:
        u8 = ((u8.astype(np.uint16) // quant_step) * quant_step).astype(np.uint8)
    # Zero RGB on fully transparent pixels for dramatically smaller PNG streams
    trans = u8[:, :, 3] < max(2, quant_step)
    u8[trans, 0] = 0
    u8[trans, 1] = 0
    u8[trans, 2] = 0
    u8[trans, 3] = 0
    h, w, _ = u8.shape
    raw = bytearray()
    prev = np.zeros((w, 4), dtype=np.uint8)
    for y in range(h):
        row = u8[y]
        # PNG filter type 2 (Up): exploits strong vertical continuity of hair strands!
        diff = ((row.astype(np.int16) - prev.astype(np.int16)) & 0xFF).astype(np.uint8)
        raw.append(2)
        raw.extend(diff.tobytes())
        prev = row

    def png_chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=9)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(png_chunk(b"IHDR", ihdr))
        f.write(png_chunk(b"IDAT", idat))
        f.write(png_chunk(b"IEND", b""))


def _np_to_image(name, rgb_or_rgba, colorspace="sRGB", has_alpha=False, jpeg_quality=76):
    """
    Pack opaque textures via compact JPEG (so GLTF AUTO keeps them tiny JPEG)
    and alpha textures (hair strands, cornea & eyelashes) via compact Up-filtered zlib-9 RGBA PNG!
    """
    h, w, ch = rgb_or_rgba.shape
    if ch == 4:
        rgba = np.clip(rgb_or_rgba, 0.0, 1.0).astype(np.float32)
    else:
        rgba = np.ones((h, w, 4), dtype=np.float32)
        rgba[:, :, :3] = np.clip(rgb_or_rgba, 0.0, 1.0)

    if has_alpha:
        png_path = os.path.join(TMP_TEX_DIR, name + ".png")
        _write_compact_rgba_png(png_path, rgba)
        loaded = bpy.data.images.load(png_path, check_existing=False)
        loaded.name = name
        loaded.colorspace_settings.name = colorspace
        loaded.pack()
        return loaded

    tmp = bpy.data.images.new(name + "_tmp", width=w, height=h, alpha=False)
    tmp.colorspace_settings.name = colorspace
    tmp.pixels.foreach_set(rgba.ravel())

    # Save opaque texture as JPEG at quality 78 so Blender glTF AUTO packs compact JPEG (~20-50 KB)!
    jpg_path = os.path.join(TMP_TEX_DIR, name + ".jpg")
    scene = bpy.context.scene
    prev_fmt = scene.render.image_settings.file_format
    prev_q = scene.render.image_settings.quality
    prev_cm = scene.render.image_settings.color_mode
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = int(jpeg_quality)
    scene.render.image_settings.color_mode = "RGB"
    tmp.filepath_raw = jpg_path
    tmp.file_format = "JPEG"
    tmp.save()
    bpy.data.images.remove(tmp)
    scene.render.image_settings.file_format = prev_fmt
    scene.render.image_settings.quality = prev_q
    scene.render.image_settings.color_mode = prev_cm

    loaded = bpy.data.images.load(jpg_path, check_existing=False)
    loaded.name = name
    loaded.colorspace_settings.name = colorspace
    loaded.pack()
    return loaded


def _make_orm_image(name, rough_2d, metal_2d=None):
    h, w = rough_2d.shape
    rgb = np.ones((h, w, 3), dtype=np.float32)
    rgb[:, :, 0] = 1.0
    rgb[:, :, 1] = np.clip(rough_2d, 0.04, 1.0)
    rgb[:, :, 2] = np.clip(metal_2d, 0.0, 1.0) if metal_2d is not None else 0.0
    return _np_to_image(name, rgb, "Non-Color", has_alpha=False)


def make_pbr_mat(name, albedo_rgb=None, albedo_img=None, normal_img=None,
                 orm_img=None, roughness=0.84, metallic=0.0, normal_strength=0.45,
                 specular=0.28, clearcoat=0.0, clearcoat_roughness=0.04,
                 alpha_clip=False, alpha_cutoff=0.28, alpha_blend=False, double_sided=False,
                 albedo_tint=None, ior=None):
    mat = bpy.data.materials.new(name=name)
    mat.use_backface_culling = not double_sided
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    if ior is not None and "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = float(ior)
    if clearcoat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = clearcoat
        if "Coat Roughness" in bsdf.inputs:
            bsdf.inputs["Coat Roughness"].default_value = clearcoat_roughness

    if albedo_img is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = albedo_img
        if albedo_tint is not None:
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs[7].default_value = (float(albedo_tint[0]), float(albedo_tint[1]), float(albedo_tint[2]), 1.0)
            nt.links.new(tex.outputs["Color"], mix.inputs[6])
            nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        else:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if alpha_blend:
            # Smooth glTF 2.0 BLEND (silky feathered hair strands & cornea dome, ZERO binary alpha-test stippling!)
            nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
            if hasattr(mat, "blend_method"):
                mat.blend_method = "BLEND"
        elif alpha_clip:
            m_node = nt.nodes.new("ShaderNodeMath")
            m_node.operation = "GREATER_THAN"
            m_node.inputs[1].default_value = alpha_cutoff
            nt.links.new(tex.outputs["Alpha"], m_node.inputs[0])
            nt.links.new(m_node.outputs["Value"], bsdf.inputs["Alpha"])
            if hasattr(mat, "blend_method"):
                mat.blend_method = "CLIP"
            if hasattr(mat, "alpha_threshold"):
                mat.alpha_threshold = alpha_cutoff
    elif albedo_rgb is not None:
        bsdf.inputs["Base Color"].default_value = (*albedo_rgb, 1.0)

    if orm_img is not None:
        otex = nt.nodes.new("ShaderNodeTexImage")
        otex.image = orm_img
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(otex.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    else:
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic

    if normal_img is not None:
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.image = normal_img
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


# ---------------------------------------------------------------------------
# CC0 MakeHuman Loader, Morph Target Engine & Clean Topological Bone Posing
# ---------------------------------------------------------------------------
def load_makehuman_base():
    vs = []
    groups = {}
    cur_g = None
    with open(os.path.join(CC0_DIR, "base.obj"), "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("v "):
                parts = line.split()
                vs.append((float(parts[1]), float(parts[2]), float(parts[3])))
            elif line.startswith("g "):
                cur_g = line.strip()[2:]
                groups.setdefault(cur_g, [])
            elif line.startswith("f "):
                toks = line.split()[1:]
                groups.setdefault(cur_g, []).append([int(t.split("/")[0]) - 1 for t in toks])
    return np.array(vs, dtype=np.float32), groups


def load_eyes_highpoly():
    vs, fs = [], []
    with open(os.path.join(CC0_DIR, "eyes_highpoly.obj"), "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("v "):
                parts = line.split()
                vs.append((float(parts[1]), float(parts[2]), float(parts[3])))
            elif line.startswith("f "):
                fs.append([int(t.split("/")[0]) - 1 for t in line.split()[1:]])
    vs = np.array(vs, dtype=np.float32)

    adj = [set() for _ in range(len(vs))]
    for face in fs:
        for a in face:
            for b in face:
                if a != b:
                    adj[a].add(b)
    seen = set()
    comps = []
    for i in range(len(vs)):
        if i in seen:
            continue
        stack = [i]
        comp = []
        while stack:
            u = stack.pop()
            if u in seen:
                continue
            seen.add(u)
            comp.append(u)
            stack.extend(adj[u] - seen)
        comps.append(set(comp))

    inner_left = next((c for c in comps if len(c) >= 270 and vs[list(c), 0].mean() > 0), None)
    inner_right = next((c for c in comps if len(c) >= 270 and vs[list(c), 0].mean() < 0), None)
    cornea_left = next((c for c in comps if 200 <= len(c) < 270 and vs[list(c), 0].mean() > 0), None)
    cornea_right = next((c for c in comps if 200 <= len(c) < 270 and vs[list(c), 0].mean() < 0), None)

    def extract_eye_pair(inner_set, cornea_set):
        vlist = sorted(inner_set)
        remap = {old: new for new, old in enumerate(vlist)}
        sub_v = vs[vlist].copy()
        ctr = sub_v.mean(axis=0)
        sub_v -= ctr
        rad = float(np.linalg.norm(sub_v, axis=1).mean())
        sub_v /= max(rad, 1e-6)
        sub_f = [[remap[vi] for vi in face] for face in fs if all(vi in inner_set for vi in face)]

        # Extract matching protruding front corneal dome normalized to the exact same center & radius!
        cornea_v, cornea_f = None, []
        if cornea_set is not None:
            c_all_f = [face for face in fs if all(vi in cornea_set for vi in face)]
            # Keep front corneal dome + anterior scleral meniscus (z > 0.14 on normalized eyeball)
            front_f = [
                face for face in c_all_f
                if float(((vs[face, 2] - ctr[2]) / max(rad, 1e-6)).mean()) > 0.14
            ]
            c_used = sorted({vi for face in front_f for vi in face})
            if c_used:
                c_remap = {old: new for new, old in enumerate(c_used)}
                cornea_v = (vs[c_used].copy() - ctr) / max(rad, 1e-6)
                cornea_f = [[c_remap[vi] for vi in face] for face in front_f]
        return (sub_v, sub_f, cornea_v, cornea_f)

    return extract_eye_pair(inner_left, cornea_left), extract_eye_pair(inner_right, cornea_right)


def apply_morph_targets(base_verts, target_weights):
    v = base_verts.copy()
    for tname, weight in target_weights.items():
        if abs(weight) < 1e-5:
            continue
        tpath = os.path.join(TARGETS_DIR, tname + ".target")
        if not os.path.exists(tpath):
            continue
        with open(tpath, "r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith("#"):
                    continue
                parts = s.split()
                if len(parts) < 4:
                    continue
                idx = int(parts[0])
                if 0 <= idx < len(v):
                    v[idx, 0] += float(parts[1]) * weight
                    v[idx, 1] += float(parts[2]) * weight
                    v[idx, 2] += float(parts[3]) * weight
    return v


def compute_joints(verts, groups):
    joints = {}
    for gname, faces in groups.items():
        if (gname.startswith("joint-") or gname.startswith("helper-l-eye") or
                gname.startswith("helper-r-eye") or "teeth" in gname):
            vids = list({vi for f in faces for vi in f})
            if vids:
                joints[gname] = verts[vids].mean(axis=0)
    return joints


def _rot_x(pts, pivot, angle):
    c, s = math.cos(angle), math.sin(angle)
    d = pts - pivot[None, :]
    out = d.copy()
    out[:, 1] = d[:, 1] * c - d[:, 2] * s
    out[:, 2] = d[:, 1] * s + d[:, 2] * c
    return out + pivot[None, :]


def _rot_z(pts, pivot, angle):
    c, s = math.cos(angle), math.sin(angle)
    d = pts - pivot[None, :]
    out = d.copy()
    out[:, 0] = d[:, 0] * c - d[:, 1] * s
    out[:, 1] = d[:, 0] * s + d[:, 1] * c
    return out + pivot[None, :]


def _dist_to_segment(pts, a, b):
    ab = b - a
    ab_len2 = float(np.dot(ab, ab)) + 1e-8
    t = np.clip(np.sum((pts - a[None, :]) * ab[None, :], axis=1) / ab_len2, 0.0, 1.0)
    proj = a[None, :] + t[:, None] * ab[None, :]
    return np.linalg.norm(pts - proj, axis=1), t


def _rot_axis(pts, pivot, axis, angle):
    """Rodrigues rotation of Nx3 points around an arbitrary unit axis through pivot."""
    u = np.asarray(axis, dtype=np.float32)
    u = u / (float(np.linalg.norm(u)) + 1e-8)
    c, s = math.cos(angle), math.sin(angle)
    d = pts - pivot[None, :]
    uxd = np.cross(u[None, :], d)
    udotd = np.sum(d * u[None, :], axis=1, keepdims=True)
    return pivot[None, :] + d * c + uxd * s + u[None, :] * (udotd * (1.0 - c))


def pose_makehuman_verts(verts_m, groups, seated=False, feminine=False):
    """
    100% Clean Capsule-Weighted Anatomical Posing of MakeHuman A-pose:
      - Natural relaxed arm hang, soft elbow bend (14-18 deg), forearm pronation (palms inward / tabletop-down)
      - Articulated relaxed finger curl at MCP & PIP joints (ZERO stiff splayed A-pose hands!)
      - Subtle contrapposto standing weight shift (natural relaxed stance, feet planted flat)
      - Clean 86-deg seated boardroom posture with forearms resting gently onto conference table
    """
    v = verts_m.copy()
    j = compute_joints(v, groups)

    l_sh, r_sh = j["joint-l-shoulder"].copy(), j["joint-r-shoulder"].copy()
    l_el, r_el = j["joint-l-elbow"].copy(), j["joint-r-elbow"].copy()
    l_ha, r_ha = j["joint-l-hand"].copy(), j["joint-r-hand"].copy()
    l_hip, r_hip = j["joint-l-upper-leg"].copy(), j["joint-r-upper-leg"].copy()
    l_kn, r_kn = j["joint-l-knee"].copy(), j["joint-r-knee"].copy()
    l_an, r_an = j["joint-l-ankle"].copy(), j["joint-r-ankle"].copy()
    pelvis = j["joint-pelvis"].copy()

    # 1. Pose Left & Right Arms using strict upper-arm & forearm bone-capsule membership!
    v_orig = verts_m.copy()
    arm_side_tag = np.zeros(len(v), dtype=np.int8)  # +1 left arm, -1 right arm, 0 torso/head/legs
    fa_side_tag = np.zeros(len(v), dtype=np.int8)

    for side_sign, sh, el, ha in ((+1.0, l_sh, l_el, l_ha), (-1.0, r_sh, r_el, r_ha)):
        ha_tip = ha + (ha - el) * 1.18
        d_up, t_up = _dist_to_segment(v, sh, el)
        d_fa, t_fa = _dist_to_segment(v, el, ha_tip)
        in_up = (d_up < 0.115) & ((v[:, 0] * side_sign) > abs(sh[0]) * 0.72) & (v[:, 1] > pelvis[1] + 0.04)
        in_fa = (d_fa < 0.125) & ((v[:, 0] * side_sign) > abs(sh[0]) * 0.95)
        in_arm_cap = in_up | in_fa

        arm_u = (el - sh) / (float(np.linalg.norm(el - sh)) + 1e-6)
        proj_sh = np.sum((v - sh[None, :]) * arm_u[None, :], axis=1)
        # Smooth generous deltoid weight transition -> ZERO pinched crease or bulbous football shoulder pad!
        w_arm = np.where(in_fa, 1.0, _smoothstep(-0.036, 0.094, proj_sh) * in_up.astype(np.float32))

        arm_side_tag[in_arm_cap & ((proj_sh > -0.005) | in_fa)] = int(side_sign)
        fa_side_tag[in_fa & (d_fa <= d_up + 0.015) & (t_fa > 0.03)] = int(side_sign)

        # Bring upper arm naturally close to torso (38 deg standing, 31-34 deg seated)
        ang_z = -side_sign * math.radians(38.0 if not seated else (31.0 if feminine else 34.0))
        rot_v = _rot_z(v, sh, ang_z)
        if seated:
            sh_pitch = -20.0 if feminine else -18.0
            rot_v = _rot_x(rot_v, sh, math.radians(sh_pitch))
        else:
            rot_v = _rot_x(rot_v, sh, math.radians(4.0))
        v = v * (1.0 - w_arm[:, None]) + rot_v * w_arm[:, None]

        el_new = _rot_z(el[None, :], sh, ang_z)[0]
        ha_new = _rot_z(ha[None, :], sh, ang_z)[0]
        if seated:
            el_new = _rot_x(el_new[None, :], sh, math.radians(sh_pitch))[0]
            ha_new = _rot_x(ha_new[None, :], sh, math.radians(sh_pitch))[0]
        else:
            el_new = _rot_x(el_new[None, :], sh, math.radians(4.0))[0]
            ha_new = _rot_x(ha_new[None, :], sh, math.radians(4.0))[0]

        fa_u = (ha_new - el_new) / (float(np.linalg.norm(ha_new - el_new)) + 1e-6)
        proj_el = np.sum((v - el_new[None, :]) * fa_u[None, :], axis=1)
        w_fa = _smoothstep(-0.025, 0.045, proj_el) * (arm_side_tag == int(side_sign)).astype(np.float32)

        if seated:
            # Bend forearm forward nearly horizontal along the walnut tabletop (-54 deg around X) + gentle inward angle
            fa_pitch = -54.0 if feminine else -56.0
            v_fa = _rot_x(v, el_new, math.radians(fa_pitch))
            v_fa = _rot_axis(v_fa, el_new, np.array([0.0, 1.0, 0.0]), -side_sign * math.radians(14.0))
            v = v * (1.0 - w_fa[:, None]) + v_fa * w_fa[:, None]
            ha_post = _rot_axis(_rot_x(ha_new[None, :], el_new, math.radians(fa_pitch)), el_new, np.array([0.0, 1.0, 0.0]), -side_sign * math.radians(14.0))[0]
        else:
            # Natural relaxed standing elbow bend (+14 deg relaxes A-pose forward bend while keeping gentle 14-deg human bend!)
            v_fa = _rot_x(v, el_new, math.radians(+14.0))
            v = v * (1.0 - w_fa[:, None]) + v_fa * w_fa[:, None]
            ha_post = _rot_x(ha_new[None, :], el_new, math.radians(+14.0))[0]

        # Forearm pronation: natural ~54 deg resting angle on seated tabletop (relaxed thumb-inward palm rest, ZERO flat spider palms!)
        fa_axis = (ha_post - el_new) / (float(np.linalg.norm(ha_post - el_new)) + 1e-6)
        proj_fa = np.sum((v - el_new[None, :]) * fa_axis[None, :], axis=1)
        fa_len = float(np.linalg.norm(ha_post - el_new)) + 1e-6
        w_pron = _smoothstep(fa_len * 0.25, fa_len * 0.92, proj_fa) * (fa_side_tag == int(side_sign)).astype(np.float32)
        pron_ang = side_sign * math.radians(54.0 if seated else 20.0)
        v_pron = _rot_axis(v, ha_post, fa_axis, pron_ang)
        v = v * (1.0 - w_pron[:, None]) + v_pron * w_pron[:, None]

        # Gentle finger adduction (0.28x ONLY so fingers stay full natural human width instead of squashing into thin prongs!)
        proj_wr = np.sum((v - ha_post[None, :]) * fa_axis[None, :], axis=1)
        is_hand_side = (fa_side_tag == int(side_sign)).astype(np.float32)
        w_adduct = _smoothstep(0.042, 0.095, proj_wr) * is_hand_side
        if seated:
            # Anatomical palm normal after 54 deg pronation (tilted ~36 deg inward toward table center!)
            palm_n = np.array([-side_sign * 0.56, -0.83, 0.0], dtype=np.float32)
        else:
            palm_n = np.array([-side_sign, 0.0, 0.0], dtype=np.float32)
        palm_n = palm_n / (float(np.linalg.norm(palm_n)) + 1e-6)
        lat_axis = np.cross(fa_axis, palm_n)
        lat_len = float(np.linalg.norm(lat_axis))
        if lat_len > 1e-5:
            lat_axis = lat_axis / lat_len
            rel_hand = v - (ha_post[None, :] + proj_wr[:, None] * fa_axis[None, :])
            lat_off = np.sum(rel_hand * lat_axis[None, :], axis=1, keepdims=True)
            v = v - lat_axis[None, :] * (lat_off * (0.28 * w_adduct[:, None]))
        else:
            lat_axis = np.array([1.0, 0.0, 0.0], dtype=np.float32)

        # Level seated palm cleanly parallel to tabletop before applying soft natural inward finger curl!
        if seated:
            # Ensure curl_axis flexes fingers INWARD toward the palm (cross(fa_axis, -palm_n))
            flex_axis = np.cross(fa_axis, palm_n)
            fl_n = float(np.linalg.norm(flex_axis))
            flex_axis = (flex_axis / fl_n) if fl_n > 1e-5 else np.array([1.0, 0.0, 0.0], dtype=np.float32)
            # Check flexion direction: rotating +fa_axis by +angle around flex_axis moves toward palm_n!
            test_dir = np.cross(flex_axis, fa_axis)
            if float(np.dot(test_dir, palm_n)) < 0.0:
                flex_axis = -flex_axis

            # Level wrist gently upward around world X so wrist & heel of palm rest flat on y=0.750 table
            fa_slope = math.asin(max(-0.95, min(0.95, float(fa_axis[1]))))
            wr_ext = fa_slope - math.radians(3.0)
            w_wr = _smoothstep(-0.015, 0.032, proj_wr) * is_hand_side
            v_wr = _rot_x(v, ha_post, wr_ext)
            v = v * (1.0 - w_wr[:, None]) + v_wr * w_wr[:, None]
            hand_fwd = _rot_x((ha_post + fa_axis * 0.10)[None, :], ha_post, wr_ext)[0] - ha_post
            hand_fwd = hand_fwd / (float(np.linalg.norm(hand_fwd)) + 1e-6)
            proj_h_lvl = np.sum((v - ha_post[None, :]) * hand_fwd[None, :], axis=1)

            # Soft natural relaxed human finger curl at MCP, PIP & DIP joints (curved relaxed hand rest, ZERO spider prongs!)
            w_mcp = _smoothstep(0.048, 0.082, proj_h_lvl) * is_hand_side
            w_pip = _smoothstep(0.086, 0.118, proj_h_lvl) * is_hand_side
            w_dip = _smoothstep(0.116, 0.145, proj_h_lvl) * is_hand_side
            knuckle_pt = ha_post + hand_fwd * 0.068
            pip_pt = ha_post + hand_fwd * 0.104
            dip_pt = ha_post + hand_fwd * 0.130
            v_c1 = _rot_axis(v, knuckle_pt, flex_axis, math.radians(26.0))
            v = v * (1.0 - w_mcp[:, None]) + v_c1 * w_mcp[:, None]
            v_c2 = _rot_axis(v, pip_pt, flex_axis, math.radians(34.0))
            v = v * (1.0 - w_pip[:, None]) + v_c2 * w_pip[:, None]
            v_c3 = _rot_axis(v, dip_pt, flex_axis, math.radians(20.0))
            v = v * (1.0 - w_dip[:, None]) + v_c3 * w_dip[:, None]
        else:
            curl_axis = np.array([0.0, 0.0, 1.0], dtype=np.float32)
            w_mcp = _smoothstep(0.048, 0.086, proj_wr) * is_hand_side
            w_pip = _smoothstep(0.090, 0.128, proj_wr) * is_hand_side
            knuckle_pt = ha_post + fa_axis * 0.070
            pip_pt = ha_post + fa_axis * 0.110
            mcp_ang = -side_sign * math.radians(36.0)
            pip_ang = -side_sign * math.radians(34.0)
            v_c1 = _rot_axis(v, knuckle_pt, curl_axis, mcp_ang)
            v = v * (1.0 - w_mcp[:, None]) + v_c1 * w_mcp[:, None]
            v_c2 = _rot_axis(v, pip_pt, curl_axis, pip_ang)
            v = v * (1.0 - w_pip[:, None]) + v_c2 * w_pip[:, None]

    # 2. Pose Legs cleanly (strictly below pelvis, NEVER touching torso!)
    if not seated:
        for side_sign, hip, an in ((+1.0, l_hip, l_an), (-1.0, r_hip, r_an)):
            is_leg = (arm_side_tag == 0) & ((v[:, 0] * side_sign) > 0.002) & (v[:, 1] < hip[1] + 0.03)
            w_leg = _smoothstep(hip[1] + 0.02, hip[1] - 0.10, v[:, 1]) * is_leg.astype(np.float32)
            # Natural shoulder-width stance + subtle contrapposto (left leg 2.5 deg forward)
            ang_in = -side_sign * math.radians(3.8)
            v_rot = _rot_z(v, hip, ang_in)
            if side_sign > 0:
                v_rot = _rot_x(v_rot, hip, math.radians(-2.4))
            v = v * (1.0 - w_leg[:, None]) + v_rot * w_leg[:, None]
            an_new = _rot_z(an[None, :], hip, ang_in)[0]
            if side_sign > 0:
                an_new = _rot_x(an_new[None, :], hip, math.radians(-2.4))[0]
            w_foot = _smoothstep(an_new[1] + 0.025, an_new[1] - 0.015, v[:, 1]) * is_leg.astype(np.float32)
            v_f = _rot_z(v, an_new, -ang_in)
            if side_sign > 0:
                v_f = _rot_x(v_f, an_new, math.radians(+2.4))
            v = v * (1.0 - w_foot[:, None]) + v_f * w_foot[:, None]
    else:
        for side_sign, hip, kn in ((+1.0, l_hip, l_kn), (-1.0, r_hip, r_kn)):
            is_leg = (arm_side_tag == 0) & ((v_orig[:, 0] * side_sign) > 0.002) & (v_orig[:, 1] < hip[1] + 0.05)
            w_thigh = _smoothstep(hip[1] + 0.04, hip[1] - 0.09, v_orig[:, 1]) * is_leg.astype(np.float32)
            v_rot = _rot_z(v, hip, -side_sign * math.radians(3.5))
            v_rot = _rot_x(v_rot, hip, math.radians(-86.0))
            v = v * (1.0 - w_thigh[:, None]) + v_rot * w_thigh[:, None]

            kn_new = _rot_x(_rot_z(kn[None, :], hip, -side_sign * math.radians(3.5)), hip, math.radians(-86.0))[0]
            w_calf = _smoothstep(kn[1] + 0.045, kn[1] - 0.045, v_orig[:, 1]) * is_leg.astype(np.float32)
            v_calf = _rot_x(v, kn_new, math.radians(+86.0))
            v = v * (1.0 - w_calf[:, None]) + v_calf * w_calf[:, None]

    # Ground feet cleanly at y = 0.022 (inside boot/shoe sole thickness)
    body_ids = list({vi for f in groups["body"] for vi in f})
    min_y = float(v[body_ids, 1].min())
    v[:, 1] += (0.022 - min_y)

    j_posed = compute_joints(v, groups)
    if seated:
        # Ergonomic boardroom chair height calibration so ALL 3 executives' elbows sit naturally just above y=0.750 tabletop!
        hip_y = float(j_posed["joint-pelvis"][1])
        el_y_avg = 0.5 * float(j_posed["joint-l-elbow"][1] + j_posed["joint-r-elbow"][1])
        if feminine:
            w_upper = _smoothstep(hip_y - 0.14, hip_y + 0.04, v[:, 1])
            v[:, 1] += 0.036 * w_upper
            j_posed = compute_joints(v, groups)
        elif el_y_avg > 0.812:
            # Tall male executives adjust office chair height slightly lower so forearms rest flat instead of pitching steeply down!
            chair_drop = min(0.042, el_y_avg - 0.804)
            w_upper = _smoothstep(hip_y - 0.18, hip_y + 0.02, v[:, 1])
            v[:, 1] -= chair_drop * w_upper
            j_posed = compute_joints(v, groups)
        pel_z = float(j_posed["joint-pelvis"][2])
        v[:, 2] -= (pel_z - 0.01)
        j_posed = compute_joints(v, groups)
        # Calibrate seated forearm pitch AND wrist level iteratively so BOTH wrists/forearms AND soft curved
        # fingertips rest FLUSH ON the y=0.750 walnut tabletop (wrist_minY ~0.754m, tip_minY ~0.751m, ZERO hovering!)
        target_wrist_y = 0.755
        target_tip_y = 0.751
        for side_sign, el_k, ha_k in ((+1.0, "joint-l-elbow", "joint-l-hand"), (-1.0, "joint-r-elbow", "joint-r-hand")):
            for _it in range(5):
                j_cur = compute_joints(v, groups)
                el_p = j_cur[el_k].copy()
                ha_p = j_cur[ha_k].copy()
                fa_vec = ha_p - el_p
                fa_u = fa_vec / (float(np.linalg.norm(fa_vec)) + 1e-6)
                proj_e = np.sum((v - el_p[None, :]) * fa_u[None, :], axis=1)
                proj_h = np.sum((v - ha_p[None, :]) * fa_u[None, :], axis=1)
                wrist_mask = (fa_side_tag == int(side_sign)) & (proj_h > -0.042) & (proj_h < 0.015)
                if not np.any(wrist_mask):
                    break
                cur_wr_y = float(v[wrist_mask, 1].min())
                dy_err = target_wrist_y - cur_wr_y
                if abs(dy_err) < 0.0015:
                    break
                fa_horiz = max(0.12, float(math.hypot(fa_vec[0], fa_vec[2])))
                delta_x = max(math.radians(-24.0), min(math.radians(24.0), -math.atan2(dy_err, fa_horiz)))
                # Strictly restrict forearm pitch calibration to forearm/elbow vertices (NEVER touch deltoid/shoulder above elbow!)
                is_fa_region = (fa_side_tag == int(side_sign)) | ((arm_side_tag == int(side_sign)) & (v[:, 1] < el_p[1] + 0.065))
                w_adj = _smoothstep(-0.032, 0.048, proj_e) * is_fa_region.astype(np.float32)
                v_adj = _rot_x(v, el_p, delta_x)
                v = v * (1.0 - w_adj[:, None]) + v_adj * w_adj[:, None]
            # Secondary wrist leveling pass so fingertips rest gently flush on y=0.751 (ZERO downward spider claws!)
            for _it2 in range(5):
                j_cur = compute_joints(v, groups)
                el_p = j_cur[el_k].copy()
                ha_p = j_cur[ha_k].copy()
                fa_vec = ha_p - el_p
                fa_u = fa_vec / (float(np.linalg.norm(fa_vec)) + 1e-6)
                proj_h = np.sum((v - ha_p[None, :]) * fa_u[None, :], axis=1)
                tip_mask = (fa_side_tag == int(side_sign)) & (proj_h > 0.065)
                if not np.any(tip_mask):
                    break
                cur_tip_y = float(v[tip_mask, 1].min())
                dy_tip = target_tip_y - cur_tip_y
                if abs(dy_tip) < 0.0015:
                    break
                w_wr = _smoothstep(-0.022, 0.024, proj_h) * (fa_side_tag == int(side_sign)).astype(np.float32)
                delta_wr = max(math.radians(-22.0), min(math.radians(22.0), -math.atan2(dy_tip, 0.125)))
                v_wr = _rot_x(v, ha_p, delta_wr)
                v = v * (1.0 - w_wr[:, None]) + v_wr * w_wr[:, None]
        j_posed = compute_joints(v, groups)

    return v, j_posed, arm_side_tag, fa_side_tag


def sculpt_masculine_chest(v_posed, joints, body_faces, arm_side_tag):
    """
    Explicitly sculpt-flatten MakeHuman's neutral/androgynous twin breast mounds on ALL male bodies
    so the front torso forms a broad, straight, masculine barrel/pectoral plane with ZERO female bust
    contours under any lighting angle. Runs BEFORE vertex-normal computation and garment tailoring!
    """
    v = v_posed.copy()
    pelvis = joints["joint-pelvis"]
    neck_pos = joints["joint-neck"]
    l_sh = joints["joint-l-shoulder"]
    r_sh = joints["joint-r-shoulder"]

    y_lo = float(pelvis[1] + 0.055)
    y_hi = float(neck_pos[1] - 0.012)
    y_span = max(y_hi - y_lo, 0.10)
    z_ctr = float(pelvis[2])
    x_half = max(0.165, 0.5 * (abs(float(l_sh[0])) + abs(float(r_sh[0]))) * 0.94)

    body_vids = sorted({vi for f in body_faces for vi in f})
    bv = v[body_vids]

    # Measure smooth centerline sternum/ribcage front depth profile across vertical slices
    n_bins = 12
    vt_bins = np.linspace(0.0, 1.0, n_bins, dtype=np.float32)
    z_prof = np.zeros(n_bins, dtype=np.float32)
    for bi, vt_c in enumerate(vt_bins):
        yc = y_lo + vt_c * y_span
        mid = bv[(np.abs(bv[:, 1] - yc) < 0.026) & (np.abs(bv[:, 0]) < 0.032) & (bv[:, 2] > z_ctr + 0.02)]
        if len(mid) > 0:
            z_prof[bi] = float(np.percentile(mid[:, 2], 70)) - z_ctr
        else:
            z_prof[bi] = z_prof[bi - 1] if bi > 0 else 0.135

    # Build a clean monotonic masculine sternum/ribcage depth curve (broad upper pec barrel, flat lower chest/abs, zero under-bust crease!)
    mid_depth = float(np.percentile(z_prof[2:8], 65))
    upper_depth = max(mid_depth, float(z_prof[5:9].max()))
    clav_depth = float(z_prof[-1])
    belly_depth = float(z_prof[1])
    clean_prof = np.zeros(n_bins, dtype=np.float32)
    for bi, vt_c in enumerate(vt_bins):
        if vt_c < 0.55:
            t = vt_c / 0.55
            st = t * t * (3.0 - 2.0 * t)
            clean_prof[bi] = belly_depth * (1.0 - st) + upper_depth * st
        elif vt_c < 0.78:
            # Flat broad masculine pectoral plane across mid/upper chest
            t = (vt_c - 0.55) / 0.23
            clean_prof[bi] = upper_depth * (1.0 - 0.04 * t)
        else:
            t = (vt_c - 0.78) / 0.22
            st = t * t * (3.0 - 2.0 * t)
            clean_prof[bi] = (upper_depth * 0.96) * (1.0 - st) + clav_depth * st

    # Sculpt every front torso vertex smoothly onto the convex masculine barrel plane (clamping BOTH breast mounds IN and sternum hollows OUT!)
    chest_mask_idx = []
    for vi in body_vids:
        if arm_side_tag[vi] != 0:
            continue
        p = v[vi]
        rz = float(p[2] - z_ctr)
        if rz <= 0.018:
            continue
        vt = (float(p[1]) - y_lo) / y_span
        if vt < 0.08 or vt > 0.96:
            continue
        ax = abs(float(p[0]))
        if ax > x_half * 1.06:
            continue

        # Smooth vertical & lateral blend masks
        wy = float(_smoothstep(0.10, 0.28, vt)) * (1.0 - float(_smoothstep(0.84, 0.96, vt)))
        wx = 1.0 - float(_smoothstep(x_half * 0.74, x_half * 1.04, ax))
        w = wy * wx
        if w <= 1e-4:
            continue

        center_d = float(np.interp(vt, vt_bins, clean_prof))
        # Broad gently-convex masculine chest cross-section: strictly non-increasing with |x| -> ZERO twin breast lobes!
        xn = min(1.0, ax / max(x_half, 1e-4))
        barrel_z = z_ctr + center_d * (1.0 - 0.34 * (xn * xn))

        if p[2] > barrel_z:
            # Firmly flatten protruding female breast mounds inward to masculine pectoral plane
            v[vi, 2] = p[2] * (1.0 - 0.97 * w) + barrel_z * (0.97 * w)
        else:
            # Gently bridge sternum cleavage / under-bust valley forward to masculine ribcage plane
            v[vi, 2] = p[2] * (1.0 - 0.88 * w) + barrel_z * (0.88 * w)
        chest_mask_idx.append(vi)

    # 4-pass neighbor Laplacian Z-relaxation over sculpted male chest vertices so normals are glass-smooth
    if chest_mask_idx:
        cset = set(chest_mask_idx)
        adj = {vi: set() for vi in chest_mask_idx}
        for f in body_faces:
            for a in f:
                if a in cset:
                    for b in f:
                        if b != a:
                            adj[a].add(b)
        for _ in range(4):
            z_new = {}
            for vi in chest_mask_idx:
                nbs = adj[vi]
                if not nbs:
                    continue
                avg_z = sum(float(v[b, 2]) for b in nbs) / len(nbs)
                z_new[vi] = float(v[vi, 2]) * 0.55 + avg_z * 0.45
            for vi, zv in z_new.items():
                v[vi, 2] = zv

    return v


# ---------------------------------------------------------------------------
# CC-BY 3.0 Laser-Scanned Head Template (LeePerrySmith.glb), Anatomical Morphs
# & Real Pore/Wrinkle Micro-Normal Pipeline
# ---------------------------------------------------------------------------
def _rasterize_lps_uv_xyz(verts_g, faces, face_uvs, size=576):
    """Barycentric rasterization of template 3D (X, Y, Z) coordinates into LPS native UV space."""
    xyz = np.zeros((size, size, 3), dtype=np.float32)
    valid = np.zeros((size, size), dtype=np.float32)
    for f, fuv in zip(faces, face_uvs):
        if len(f) != 3:
            continue
        p0, p1, p2 = verts_g[f[0]], verts_g[f[1]], verts_g[f[2]]
        (u0, v0), (u1, v1), (u2, v2) = fuv[0], fuv[1], fuv[2]
        x0, y0 = u0 * (size - 1), v0 * (size - 1)
        x1, y1 = u1 * (size - 1), v1 * (size - 1)
        x2, y2 = u2 * (size - 1), v2 * (size - 1)
        ix_min = max(0, int(math.floor(min(x0, x1, x2))))
        ix_max = min(size - 1, int(math.ceil(max(x0, x1, x2))))
        iy_min = max(0, int(math.floor(min(y0, y1, y2))))
        iy_max = min(size - 1, int(math.ceil(max(y0, y1, y2))))
        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(denom) < 1e-8:
            continue
        inv_d = 1.0 / denom
        xs = np.arange(ix_min, ix_max + 1, dtype=np.float32)[None, :]
        ys = np.arange(iy_min, iy_max + 1, dtype=np.float32)[:, None]
        w0 = ((y1 - y2) * (xs - x2) + (x2 - x1) * (ys - y2)) * inv_d
        w1 = ((y2 - y0) * (xs - x2) + (x0 - x2) * (ys - y2)) * inv_d
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -0.015) & (w1 >= -0.015) & (w2 >= -0.015)
        if np.any(inside):
            sub_xyz = xyz[iy_min:iy_max + 1, ix_min:ix_max + 1]
            sub_val = valid[iy_min:iy_max + 1, ix_min:ix_max + 1]
            for c in range(3):
                sub_xyz[:, :, c][inside] = (w0 * p0[c] + w1 * p1[c] + w2 * p2[c])[inside]
            sub_val[inside] = 1.0
    # Dilate 4px across UV seam gutters so linear texture sampling never hits black!
    for _ in range(4):
        miss = valid < 0.5
        if not np.any(miss):
            break
        acc = np.zeros_like(xyz)
        cnt = np.zeros_like(valid)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            sv = np.roll(np.roll(valid, dy, axis=0), dx, axis=1)
            sx = np.roll(np.roll(xyz, dy, axis=0), dx, axis=1)
            acc += sx * sv[:, :, None]
            cnt += sv
        fill = miss & (cnt > 0.5)
        xyz[fill] = acc[fill] / cnt[fill, None]
        valid[fill] = 1.0
    return xyz


def load_laserscan_head_template():
    """
    Import real CC-BY 3.0 laser-scanned human head (LeePerrySmith.glb), flip UV V to OpenGL/Blender
    orientation, remove hidden back-socket caps & shoulder bust, center/level eyes, mechanically open
    the real 3D upper/lower eyelids over the hollow orbital sockets, and feature-protect decimate to
    ~4,500 crisp tris preserving 100% of eyelid, nostril, philtrum, lip & ear cartilage detail!
    """
    if not os.path.exists(LPS_HEAD_GLB):
        raise FileNotFoundError(f"Missing laser-scanned head GLB: {LPS_HEAD_GLB}")

    pre_objs = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=LPS_HEAD_GLB)
    new_objs = [o for o in bpy.data.objects if o not in pre_objs]
    src_obj = next((o for o in new_objs if o.type == "MESH"), None)
    if src_obj is None:
        raise RuntimeError("LeePerrySmith.glb contained no mesh object")

    me = src_obj.data
    mw = src_obj.matrix_world
    bm = bmesh.new()
    bm.from_mesh(me)
    uv_l = bm.loops.layers.uv.active

    # Flip UV V -> 1.0 - v so native UVs align 1:1 with Infinite-Level_02_Tangent_SmoothUV.jpg (OpenGL +Y up)!
    for f in bm.faces:
        for lp in f.loops:
            lp[uv_l].uv.y = 1.0 - lp[uv_l].uv.y

    # Remove hidden back-of-socket caps (corner UV circles) & shoulder bust below lower neck (gy < -1.72)
    del_faces = []
    for f in bm.faces:
        us = [lp[uv_l].uv.x for lp in f.loops]
        vs = [lp[uv_l].uv.y for lp in f.loops]
        if min(vs) > 0.91 and (max(us) < 0.10 or min(us) > 0.90):
            del_faces.append(f)
            continue
        pts_g = [((mw @ v.co).x + 0.088, (mw @ v.co).z, -(mw @ v.co).y) for v in f.verts]
        if (sum(p[1] for p in pts_g) / len(pts_g)) < -1.72:
            del_faces.append(f)
    bmesh.ops.delete(bm, geom=del_faces, context="FACES")
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)

    # Center X (+0.088) and remove raw scan's ~0.75 deg roll so both eyes & ears sit dead-level
    roll = math.radians(+0.75)
    cr, sr = math.cos(roll), math.sin(roll)
    bm.verts.ensure_lookup_table()
    v_uv = np.zeros((len(bm.verts), 2), dtype=np.float32)
    v_g = np.zeros((len(bm.verts), 3), dtype=np.float32)
    for i, v in enumerate(bm.verts):
        p = mw @ v.co
        gx = p.x + 0.088
        gy = p.z
        gz = -p.y
        dx = gx
        dy = gy - 1.68
        v_g[i] = (dx * cr - dy * sr, 1.68 + dx * sr + dy * cr, gz)
        if v.link_loops:
            uvs = [(lp[uv_l].uv.x, lp[uv_l].uv.y) for lp in v.link_loops]
            v_uv[i] = np.mean(uvs, axis=0)

    # Symmetrical anatomical eyeball centers inside the real hollow laser-scanned sockets
    eye_r_lps = 0.258
    eye_centers = np.array([
        [-0.632, 1.685, 1.662],  # Right eye (-X)
        [+0.632, 1.685, 1.662],  # Left eye (+X)
    ], dtype=np.float32)

    # Mechanically open the real topologically separated upper & lower eyelids like a natural blink rig!
    for side_idx, (side_s, u_in, u_out) in enumerate(((-1.0, 0.4526, 0.398), (+1.0, 0.5464, 0.602))):
        ec = eye_centers[side_idx]
        i_in = int(np.argmin((v_uv[:, 0] - u_in) ** 2 + (v_uv[:, 1] - 0.703) ** 2))
        i_out = int(np.argmin((v_uv[:, 0] - u_out) ** 2 + (v_uv[:, 1] - 0.703) ** 2))
        # Inset outer corner by 0.024 so outer canthus stays 100% sealed with ZERO dark corner wedge!
        x_in = float(v_g[i_in, 0])
        x_out = float(v_g[i_out, 0]) - side_s * 0.024
        t_x = (v_g[:, 0] - x_in) / (x_out - x_in)
        t_c = np.clip(t_x, 0.0, 1.0)
        arch_up = np.sin(np.power(t_c, 0.86) * math.pi)
        arch_up = np.where((t_x > -0.02) & (t_x < 1.00), np.power(np.clip(arch_up, 0.0, 1.0), 0.78), 0.0)
        arch_lo = np.sin(t_c * math.pi)
        arch_lo = np.where((t_x > 0.04) & (t_x < 0.96), np.power(np.clip(arch_lo, 0.0, 1.0), 0.90), 0.0)

        u_lo = min(u_in, u_out) - 0.010
        u_hi = max(u_in, u_out) + 0.010
        in_u = (v_uv[:, 0] >= u_lo) & (v_uv[:, 0] <= u_hi)

        # Upper lid opens smoothly ~36.5 deg around eyeball center; lower lid opens gently ~4.5 deg
        is_up = in_u & (v_uv[:, 1] > 0.7042) & (v_uv[:, 1] < 0.742) & (v_g[:, 2] > 1.44)
        w_up_v = 1.0 - _smoothstep(0.719, 0.740, v_uv[:, 1])
        ang_up = np.radians(-36.5) * arch_up * w_up_v * is_up.astype(np.float32)

        is_lo = in_u & (v_uv[:, 1] > 0.678) & (v_uv[:, 1] <= 0.7042) & (v_g[:, 2] > 1.44)
        w_lo_v = _smoothstep(0.680, 0.695, v_uv[:, 1])
        ang_lo = np.radians(+4.5) * arch_lo * w_lo_v * is_lo.astype(np.float32)

        ang = ang_up + ang_lo
        mask = np.abs(ang) > 1e-4
        if np.any(mask):
            d = v_g[mask] - ec[None, :]
            c = np.cos(ang[mask])
            s = np.sin(ang[mask])
            v_g[mask, 1] = ec[1] + d[:, 1] * c - d[:, 2] * s
            v_g[mask, 2] = ec[2] + d[:, 1] * s + d[:, 2] * c

            # Subtle upper eyelid fold crease tuck
            crease_m = is_up & (v_uv[:, 1] > 0.721) & (v_uv[:, 1] < 0.732) & (v_g[:, 2] > ec[2] + 0.14)
            if np.any(crease_m):
                c_bell = np.exp(-(((v_uv[crease_m, 1] - 0.726) / 0.0038) ** 2)) * arch_up[crease_m]
                v_g[crease_m, 2] -= 0.028 * c_bell

            # Tuck inner socket lining cleanly behind front eyeball surface so lower waterline is razor-smooth!
            inner_wall = mask & (v_uv[:, 1] >= 0.6975) & (v_uv[:, 1] <= 0.7075)
            if np.any(inner_wall):
                v_g[inner_wall, 2] = np.minimum(v_g[inner_wall, 2], ec[2] + 0.135)

            # Glide outer eyelid skin cleanly around eyeball sphere (zero sclera poke-through!)
            outer_lid = mask & ((v_uv[:, 1] < 0.6975) | (v_uv[:, 1] > 0.7075)) & (v_g[:, 2] > ec[2] + 0.03)
            rel = v_g[outer_lid] - ec[None, :]
            dist = np.linalg.norm(rel, axis=1)
            min_r = eye_r_lps + 0.011
            too_close = dist < min_r
            if np.any(too_close):
                idx_fc = np.where(outer_lid)[0][too_close]
                rel_c = v_g[idx_fc] - ec[None, :]
                d_c = np.linalg.norm(rel_c, axis=1, keepdims=True) + 1e-6
                v_g[idx_fc] = ec[None, :] + rel_c * (min_r / d_c)

    for i, v in enumerate(bm.verts):
        v.co = g2b(v_g[i, 0], v_g[i, 1], v_g[i, 2])

    # Silky smooth upper & lower eyelid rims (3 gentle passes strictly on the lid bands)
    lid_bm_verts = [
        bm.verts[i] for i in range(len(bm.verts))
        if (0.394 <= v_uv[i, 0] <= 0.456 or 0.544 <= v_uv[i, 0] <= 0.606)
        and 0.688 <= v_uv[i, 1] <= 0.734 and not bm.verts[i].is_boundary
    ]
    if lid_bm_verts:
        for _ in range(3):
            bmesh.ops.smooth_vert(bm, verts=lid_bm_verts, factor=0.38, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    # Re-enforce eyeball clearance & inner-wall tuck after smoothing
    bm.verts.ensure_lookup_table()
    for i, v in enumerate(bm.verts):
        if not (0.394 <= v_uv[i, 0] <= 0.456 or 0.544 <= v_uv[i, 0] <= 0.606):
            continue
        if not (0.688 <= v_uv[i, 1] <= 0.734):
            continue
        pg = np.array([v.co.x, v.co.z, -v.co.y], dtype=np.float32)
        ec = eye_centers[0] if pg[0] < 0 else eye_centers[1]
        if 0.6975 <= v_uv[i, 1] <= 0.7075:
            if pg[2] > ec[2] + 0.135:
                pg[2] = ec[2] + 0.135
                v.co = g2b(float(pg[0]), float(pg[1]), float(pg[2]))
            continue
        if pg[2] > ec[2] + 0.03:
            rel = pg - ec
            d = float(np.linalg.norm(rel))
            min_r = eye_r_lps + 0.011
            if d < min_r and d > 1e-5:
                pg2 = ec + rel * (min_r / d)
                v.co = g2b(float(pg2[0]), float(pg2[1]), float(pg2[2]))

    dec_me = bpy.data.meshes.new("lps_dec_tmp")
    bm.to_mesh(dec_me)
    bm.free()
    dec_obj = bpy.data.objects.new("lps_dec_tmp", dec_me)
    bpy.context.collection.objects.link(dec_obj)

    # Smooth Gaussian vertex-group protection so eyes/nostrils/lips/ears stay ultra-crisp!
    vg_dec = dec_obj.vertex_groups.new(name="decimate_allow")
    dec_uv = [[] for _ in range(len(dec_me.vertices))]
    uv_data = dec_me.uv_layers.active.data
    for poly in dec_me.polygons:
        for li in poly.loop_indices:
            vi = dec_me.loops[li].vertex_index
            u = uv_data[li].uv
            dec_uv[vi].append((u.x, u.y))
    for vi, ulist in enumerate(dec_uv):
        if not ulist:
            vg_dec.add([vi], 1.0, "REPLACE")
            continue
        um = sum(p[0] for p in ulist) / len(ulist)
        vm = sum(p[1] for p in ulist) / len(ulist)
        au = abs(um - 0.5)
        p_eye = math.exp(-(((au - 0.075) / 0.048) ** 2 + ((vm - 0.706) / 0.036) ** 2))
        p_nose = math.exp(-((au / 0.068) ** 2 + ((vm - 0.618) / 0.055) ** 2))
        p_lip = math.exp(-((au / 0.078) ** 2 + ((vm - 0.542) / 0.040) ** 2))
        p_ear = math.exp(-(((au - 0.258) / 0.058) ** 2 + ((vm - 0.642) / 0.082) ** 2))
        p_face = math.exp(-((au / 0.165) ** 2 + ((vm - 0.625) / 0.165) ** 2)) * 0.45
        # Protect upper forehead & cranium scalp density so 3-layer hair under-cap & ribbons blanket smoothly!
        p_scalp = 0.62 if vm > 0.78 else 0.0
        protect = min(0.98, max(p_eye * 0.98, p_nose * 0.84, p_lip * 0.84, p_ear * 0.78, p_face, p_scalp))
        vg_dec.add([vi], max(0.02, 1.0 - protect), "REPLACE")

    mod = dec_obj.modifiers.new("Decimate", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = 0.315
    mod.use_collapse_triangulate = True
    mod.delimit = {"UV"}
    mod.vertex_group = "decimate_allow"
    mod.vertex_group_factor = 1.0

    deps = bpy.context.evaluated_depsgraph_get()
    eval_me = bpy.data.meshes.new_from_object(dec_obj.evaluated_get(deps))
    eval_me.calc_loop_triangles()

    n_v = len(eval_me.vertices)
    out_v = np.zeros((n_v, 3), dtype=np.float32)
    for i, v in enumerate(eval_me.vertices):
        out_v[i] = (v.co.x, v.co.z, -v.co.y)
    uv_d = eval_me.uv_layers.active.data
    out_f = []
    out_fuv = []
    v_uv_acc = [[] for _ in range(n_v)]
    for p in eval_me.polygons:
        vs_p = list(p.vertices)
        uvs_p = [(uv_d[li].uv.x, uv_d[li].uv.y) for li in p.loop_indices]
        out_f.append(vs_p)
        out_fuv.append(uvs_p)
        for vi, uv in zip(vs_p, uvs_p):
            v_uv_acc[vi].append(uv)
    out_v_uv = np.array([np.mean(u, axis=0) if u else (0.5, 0.5) for u in v_uv_acc], dtype=np.float32)

    # Extract ordered open neck-bottom boundary loop (for seamless under-collar neck skirt!)
    bm_chk = bmesh.new()
    bm_chk.from_mesh(eval_me)
    bm_chk.verts.ensure_lookup_table()
    neck_b_edges = [
        e for e in bm_chk.edges
        if e.is_boundary and all(v.co.z < -1.15 for v in e.verts)
    ]
    n_adj = {}
    for e in neck_b_edges:
        a, b = e.verts[0].index, e.verts[1].index
        n_adj.setdefault(a, []).append(b)
        n_adj.setdefault(b, []).append(a)
    neck_loop = []
    if n_adj:
        start = min(n_adj.keys())
        cur, prev = start, -1
        for _ in range(len(n_adj) + 2):
            neck_loop.append(cur)
            nxts = [nb for nb in n_adj.get(cur, []) if nb != prev]
            if not nxts or nxts[0] == start:
                break
            prev, cur = cur, nxts[0]
    bm_chk.free()

    # Clean up all temporary imported objects & meshes
    for o in new_objs:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.objects.remove(dec_obj, do_unlink=True)
    bpy.data.meshes.remove(dec_me)
    bpy.data.meshes.remove(eval_me)

    xyz_map = _rasterize_lps_uv_xyz(out_v, out_f, out_fuv, size=576)
    print(f"[crew_workers] Laser-scanned head template ready: verts={n_v}, tris={len(out_f)}, neck_loop={len(neck_loop)}")
    return {
        "verts": out_v,
        "faces": out_f,
        "face_uvs": out_fuv,
        "v_uv": out_v_uv,
        "eye_centers": eye_centers,
        "eye_r": eye_r_lps,
        "neck_loop": neck_loop,
        "xyz_map": xyz_map,
    }


def morph_laserscan_head(verts_g, profile):
    """
    Smooth C-infinity anatomical skeletal & soft-tissue morph engine for LeePerrySmith.glb.
    Produces unmistakable, zero-clone facial bone structure across all 8 archetypes
    (female delicate V-jaw/flat brow, young lean, older weathered, slim auburn, broad rugged,
    Hispanic, Black, and East Asian zygomatic/nasal/mandibular proportions).
    """
    v = verts_g.copy()
    x, y, z = v[:, 0], v[:, 1], v[:, 2]
    ax = np.abs(x)

    # 1. Global face width & vertical mid/lower face length
    v[:, 0] *= profile.get("face_width", 1.0)
    f_len = profile.get("face_length", 1.0)
    if abs(f_len - 1.0) > 1e-4:
        w_face_y = _smoothstep(-1.5, -0.3, y) * (1.0 - _smoothstep(2.2, 3.6, y))
        v[:, 1] = 1.68 + (v[:, 1] - 1.68) * (1.0 + (f_len - 1.0) * w_face_y)

    # 2. Submental / double-chin trim (removes Lee Perry-Smith's heavy throat pad on lean/young/female heads!)
    sub_trim = profile.get("submental_trim", 0.0)
    if abs(sub_trim) > 1e-4:
        w_sub = np.exp(-((x / 0.88) ** 2 + ((y - (-0.68)) / 0.42) ** 2 + ((z - 1.55) / 0.72) ** 2))
        v[:, 1] += sub_trim * 0.22 * w_sub
        v[:, 2] -= sub_trim * 0.34 * w_sub

    # 3. Mandibular / gonial jaw width
    jaw_w = profile.get("jaw_width", 0.0)
    if abs(jaw_w) > 1e-4:
        w_jaw = np.exp(-(((ax - 1.02) / 0.46) ** 2 + ((y - 0.08) / 0.58) ** 2)) * _smoothstep(-0.6, 0.8, z)
        v[:, 0] += np.sign(x) * jaw_w * 0.24 * w_jaw

    # 4. Chin taper & forward projection
    chin_w = profile.get("chin_width", 0.0)
    chin_p = profile.get("chin_proj", 0.0)
    w_chin = np.exp(-((x / 0.62) ** 2 + ((y - (-0.25)) / 0.42) ** 2)) * _smoothstep(1.1, 1.9, z)
    if abs(chin_w) > 1e-4:
        v[:, 0] *= (1.0 + chin_w * 0.22 * w_chin)
    if abs(chin_p) > 1e-4:
        v[:, 2] += chin_p * 0.18 * w_chin
        v[:, 1] -= chin_p * 0.08 * w_chin

    # 5. Zygomatic cheekbone width & prominence
    cheek_w = profile.get("cheekbone_width", 0.0)
    if abs(cheek_w) > 1e-4:
        w_zyg = np.exp(-(((ax - 1.12) / 0.42) ** 2 + ((y - 1.24) / 0.42) ** 2 + ((z - 1.32) / 0.62) ** 2))
        v[:, 0] += np.sign(x) * cheek_w * 0.18 * w_zyg
        v[:, 2] += cheek_w * 0.09 * w_zyg

    # 6. Buccal cheek fullness vs hollow lean cheekbones
    cheek_f = profile.get("cheek_fullness", 0.0)
    if abs(cheek_f) > 1e-4:
        w_buc = np.exp(-(((ax - 0.86) / 0.36) ** 2 + ((y - 0.56) / 0.42) ** 2 + ((z - 1.55) / 0.55) ** 2))
        v[:, 0] += np.sign(x) * cheek_f * 0.14 * w_buc
        v[:, 2] += cheek_f * 0.10 * w_buc

    # 7. Supraorbital brow ridge prominence & forehead slope
    brow_p = profile.get("brow_ridge", 0.0)
    if abs(brow_p) > 1e-4:
        w_brow = np.exp(-((x / 1.05) ** 2 + ((y - 2.04) / 0.26) ** 2)) * _smoothstep(1.3, 1.95, z)
        v[:, 2] += brow_p * 0.16 * w_brow

    # 8. Nasal alar width, nasal bridge height & tip projection
    nose_w = profile.get("nose_width", 0.0)
    nose_p = profile.get("nose_proj", 0.0)
    nose_b = profile.get("nose_bridge", 0.0)
    w_n_alar = np.exp(-((x / 0.38) ** 2 + ((y - 1.04) / 0.26) ** 2)) * _smoothstep(1.75, 2.30, z)
    w_n_tip = np.exp(-((x / 0.30) ** 2 + ((y - 1.12) / 0.24) ** 2)) * _smoothstep(1.90, 2.45, z)
    w_n_br = np.exp(-((x / 0.26) ** 2 + ((y - 1.56) / 0.28) ** 2)) * _smoothstep(1.70, 2.15, z)
    if abs(nose_w) > 1e-4:
        v[:, 0] *= (1.0 + nose_w * 0.28 * w_n_alar)
    if abs(nose_p) > 1e-4:
        v[:, 2] += nose_p * 0.18 * w_n_tip
        v[:, 1] += nose_p * 0.04 * w_n_tip
    if abs(nose_b) > 1e-4:
        v[:, 2] += nose_b * 0.14 * w_n_br

    # 9. Lip fullness
    lip_f = profile.get("lip_fullness", 0.0)
    if abs(lip_f) > 1e-4:
        w_lip = np.exp(-((x / 0.52) ** 2 + ((y - 0.53) / 0.20) ** 2)) * _smoothstep(1.85, 2.25, z)
        v[:, 2] += lip_f * 0.11 * w_lip
        v[:, 1] += np.sign(y - 0.53) * lip_f * 0.045 * w_lip

    # 10. Subtle almond outer-canthus tilt (female exec & East Asian proportions)
    eye_tilt = profile.get("eye_tilt", 0.0)
    if abs(eye_tilt) > 1e-4:
        w_et = np.exp(-(((ax - 0.88) / 0.24) ** 2 + ((y - 1.66) / 0.26) ** 2)) * _smoothstep(1.35, 1.80, z)
        v[:, 1] += eye_tilt * 0.065 * w_et

    # 11. Neck girth & subtle cranium aspect ratio
    neck_g = profile.get("neck_girth", 0.0)
    if abs(neck_g) > 1e-4:
        w_nk = _smoothstep(-0.25, -1.05, y)
        v[:, 0] *= (1.0 + neck_g * 0.22 * w_nk)
        v[:, 2] = -0.15 + (v[:, 2] + 0.15) * (1.0 + neck_g * 0.18 * w_nk)

    cran_z = profile.get("cranium_depth", 0.0)
    if abs(cran_z) > 1e-4:
        w_cr = _smoothstep(1.6, 2.7, y) * (1.0 - _smoothstep(0.6, 1.5, z))
        v[:, 2] -= cran_z * 0.22 * w_cr

    return v


def build_lps_shared_skin_maps(lps_norm_path, xyz_map, skin_pore_plate, norm_size=768, orm_size=512):
    """
    Build calibrated real laser-scanned tangent-space skin micro-normal maps directly from
    Infinite-Level_02_Tangent_SmoothUV.jpg (smooth / standard / weathered tiers) plus
    physically grounded T-zone vs cheek/jaw subsurface-like roughness ORM maps!
    """
    raw_n = _load_rgb(lps_norm_path, colorspace="Non-Color")
    base_n = _resize_rgb(raw_n, norm_size, norm_size)
    nx0 = base_n[:, :, 0] * 2.0 - 1.0
    ny0 = base_n[:, :, 1] * 2.0 - 1.0
    nz0 = np.maximum(0.12, base_n[:, :, 2] * 2.0 - 1.0)

    # Sample 3D (X, Y, Z) at normal & ORM resolutions for exact anatomical region modulation
    idx_n = np.linspace(0, xyz_map.shape[0] - 1, norm_size).astype(np.int32)
    Xn = xyz_map[np.ix_(idx_n, idx_n, [0])][:, :, 0]
    Yn = xyz_map[np.ix_(idx_n, idx_n, [1])][:, :, 0]
    Zn = xyz_map[np.ix_(idx_n, idx_n, [2])][:, :, 0]
    aXn = np.abs(Xn)

    # Fine macro dermal pore micro-detail blended gently (keeps real pores crisp even on softened tiers)
    p_tile = _resize_rgb(skin_pore_plate, norm_size // 3, norm_size // 3)
    p_lum = 0.299 * p_tile[:, :, 0] + 0.587 * p_tile[:, :, 1] + 0.114 * p_tile[:, :, 2]
    p_lum = p_lum / max(float(p_lum.mean()), 1e-4) - 1.0
    p_tiled = np.tile(p_lum, (4, 4))[:norm_size, :norm_size]
    pore_nrm = _height_to_normal(p_tiled * 0.25, strength=1.45)

    def make_norm_tier(tname, neck_w, fh_w, face_w, wrinkle_boost):
        # Modulate LeePerrySmith raw scan creases by anatomical zone while keeping ears, nostrils, lids & pores crisp!
        neck_m = _smoothstep(-0.20, -0.95, Yn)
        fh_m = _smoothstep(1.90, 2.55, Yn) * _smoothstep(1.10, 1.85, Zn)
        ear_m = _smoothstep(1.20, 1.48, aXn) * _smoothstep(0.60, 0.95, Yn) * (1.0 - _smoothstep(1.90, 2.25, Yn))
        gain = np.full((norm_size, norm_size), face_w, dtype=np.float32)
        gain = gain * (1.0 - neck_m) + neck_w * neck_m
        gain = gain * (1.0 - fh_m) + fh_w * fh_m
        if wrinkle_boost > 0.0:
            # Emphasize real forehead, crow's-feet & nasolabial creases on weathered mature faces
            cf_m = np.exp(-(((aXn - 1.06) / 0.30) ** 2 + ((Yn - 1.62) / 0.24) ** 2)) * _smoothstep(1.1, 1.65, Zn)
            nl_m = np.exp(-(((aXn - 0.56) / 0.22) ** 2 + ((Yn - 0.78) / 0.34) ** 2)) * _smoothstep(1.5, 2.0, Zn)
            gain += wrinkle_boost * np.clip(fh_m * 0.85 + cf_m + nl_m, 0.0, 1.0)
        gain = np.maximum(gain, ear_m * 0.95)
        nx = nx0 * gain
        ny = ny0 * gain
        nz = nz0
        inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
        tier_n = np.clip(np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1), 0.0, 1.0)
        blended = _combine_normals(tier_n, pore_nrm, wa=1.0, wb=0.22)
        return _np_to_image(f"tex_lps_skin_norm_{tname}", blended, "Non-Color", jpeg_quality=80)

    norms = {
        "smooth": make_norm_tier("smooth", neck_w=0.16, fh_w=0.40, face_w=0.76, wrinkle_boost=0.0),
        "standard": make_norm_tier("standard", neck_w=0.52, fh_w=0.78, face_w=0.94, wrinkle_boost=0.08),
        "weathered": make_norm_tier("weathered", neck_w=0.82, fh_w=1.08, face_w=1.05, wrinkle_boost=0.34),
    }

    # Physically grounded T-zone roughness ORM maps in exact LPS UV space!
    idx_o = np.linspace(0, xyz_map.shape[0] - 1, orm_size).astype(np.int32)
    Xo = xyz_map[np.ix_(idx_o, idx_o, [0])][:, :, 0]
    Yo = xyz_map[np.ix_(idx_o, idx_o, [1])][:, :, 0]
    Zo = xyz_map[np.ix_(idx_o, idx_o, [2])][:, :, 0]
    aXo = np.abs(Xo)
    front_o = _smoothstep(0.65, 1.45, Zo)

    t_nose = np.exp(-((aXo / 0.34) ** 2 + ((Yo - 1.18) / 0.45) ** 2)) * front_o
    t_fh = np.exp(-((aXo / 1.05) ** 2 + ((Yo - 2.48) / 0.42) ** 2)) * front_o
    t_cheek = np.exp(-(((aXo - 0.88) / 0.42) ** 2 + ((Yo - 1.18) / 0.38) ** 2)) * front_o
    t_chin = np.exp(-((aXo / 0.42) ** 2 + ((Yo - (-0.22)) / 0.30) ** 2)) * front_o
    lip_o = np.exp(-((aXo / 0.48) ** 2 + ((Yo - 0.53) / 0.16) ** 2)) * front_o

    ang_o = np.abs(np.arctan2(Xo, Zo))
    ear_o = _smoothstep(1.22, 1.48, aXo) * _smoothstep(0.60, 0.95, Yo) * (1.0 - _smoothstep(1.90, 2.25, Yo))
    hl_o = np.where(
        ang_o < 0.90, 2.86 - 0.35 * _smoothstep(0.55, 0.90, ang_o),
        np.where(ang_o < 1.85, 2.51 - 0.30 * _smoothstep(0.90, 1.85, ang_o),
                 2.21 - 1.85 * _smoothstep(1.85, 2.75, ang_o))
    )
    scalp_o = _smoothstep(hl_o - 0.12, hl_o + 0.25, Yo) * (1.0 - ear_o)
    pore_o = _resize_rgb(skin_pore_plate, orm_size, orm_size)
    pore_ol = 0.299 * pore_o[:, :, 0] + 0.587 * pore_o[:, :, 1] + 0.114 * pore_o[:, :, 2]
    pore_ol = pore_ol / max(float(pore_ol.mean()), 1e-4) - 1.0

    def make_orm_tier(oname, base_r, t_drop):
        r = np.full((orm_size, orm_size), base_r, dtype=np.float32)
        r += np.clip(-pore_ol * 0.06, -0.04, 0.05)
        r -= (t_nose * (t_drop * 1.00) + t_fh * (t_drop * 0.85) + t_cheek * (t_drop * 0.65) + t_chin * (t_drop * 0.50))
        r = np.clip(r, 0.36, 0.60)
        r = r * (1.0 - lip_o * 0.72) + 0.33 * (lip_o * 0.72)
        r = r * (1.0 - scalp_o) + 0.84 * scalp_o
        return _make_orm_image(f"tex_lps_skin_orm_{oname}", r)

    orms = {
        "soft": make_orm_tier("soft", base_r=0.52, t_drop=0.12),
        "tactile": make_orm_tier("tactile", base_r=0.56, t_drop=0.16),
    }
    return norms, orms


def build_lps_photo_face_albedo(name, photo_path, lm, xyz_map, skin_pore_plate, seed, size=576):
    """
    Exact UV-to-3D photographic face projection onto the laser-scanned LeePerrySmith UV layout.
    Aligns portrait pupils, nostrils, lip parting line, brows & chin sub-millimeter onto the real 3D
    sculpted laser-scan anatomy, cleans sclera/iris bleed off the opened 3D eyelids, and blends
    seamlessly onto real laser-scanned ears (with ear_clear hairline protection) & root-shadowed scalp!
    """
    src = _load_rgb(photo_path)
    sh, sw, _ = src.shape

    cheek_y = int((lm["v_nose"] * 0.50 + lm["v_eye"] * 0.50) * sh)
    cheek_x = int((0.50 + lm["eye_dx"] * 1.15) * sw)
    skin_sample = src[cheek_y - 16:cheek_y + 16, cheek_x - 16:cheek_x + 16].mean(axis=(0, 1))
    ulid_y = int(min(0.95, lm["v_eye"] + 0.036) * sh)
    ulid_x = int((0.50 + lm["eye_dx"]) * sw)
    ulid_col = src[ulid_y - 6:ulid_y + 6, ulid_x - 12:ulid_x + 12].mean(axis=(0, 1))
    llid_y = int(max(0.05, lm["v_eye"] - 0.036) * sh)
    llid_col = src[llid_y - 6:llid_y + 6, ulid_x - 12:ulid_x + 12].mean(axis=(0, 1))
    neck_y = int(max(lm["v_neck_min"] + 0.02, lm["v_chin"] - 0.07) * sh)
    neck_sample = src[neck_y - 12:neck_y + 12, sw // 2 - 20:sw // 2 + 20].mean(axis=(0, 1))
    hair_y = int(min(0.98, lm["v_hair"] + (lm["v_top"] - lm["v_hair"]) * 0.45) * sh)
    hair_sample = src[hair_y - 12:hair_y + 12, sw // 2 - 24:sw // 2 + 24].mean(axis=(0, 1))
    bg_col = src[sh - 12, 12]

    X = xyz_map[:, :, 0]
    Y = xyz_map[:, :, 1]
    Z = xyz_map[:, :, 2]

    # Exact calibrated LPS 3D landmarks: neck_base=-1.65, chin=-0.26, mouth=0.525, nostrils=0.960, eye=1.685, hair=2.92
    lps_y_pts = np.array([-1.65, -0.95, -0.26, 0.525, 0.960, 1.685, 2.92, 3.95], dtype=np.float32)
    src_v_pts = np.array([
        lm["v_neck_min"],
        0.5 * (lm["v_neck_min"] + lm["v_chin"]),
        lm["v_chin"],
        lm["v_mouth"],
        lm["v_nose"],
        lm["v_eye"],
        lm["v_hair"],
        min(0.99, lm["v_top"] - 0.015),
    ], dtype=np.float32)
    v_src = np.interp(Y, lps_y_pts, src_v_pts).astype(np.float32)

    jaw_taper = 1.0 - 0.22 * _smoothstep(0.20, -0.80, Y)
    safe_hw = lm["face_hw"] * 0.88 * jaw_taper
    raw_u_off = (X / 0.632) * lm["eye_dx"]
    u_src = 0.50 + np.clip(raw_u_off, -safe_hw, safe_hw)
    sampled = _bilinear_sample(src, u_src, v_src)

    # Zero-bleed eyelid rim cleanup: replace portrait's painted eyeball/sclera right at the 3D eyelid margins
    # with the portrait's own warm eyelid skin + subtle anatomical lashline shadow!
    v_lin = np.linspace(0.0, 1.0, size, dtype=np.float32)
    u_lin = np.linspace(0.0, 1.0, size, dtype=np.float32)
    uu, vv = np.meshgrid(u_lin, v_lin)
    adu = np.abs(uu - 0.50)
    in_lid_band = np.exp(-(((adu - 0.074) / 0.034) ** 2 + ((vv - 0.703) / 0.0155) ** 2))
    lid_skin_w = np.clip(in_lid_band * 1.50, 0.0, 1.0)
    is_upper_uv = _smoothstep(0.702, 0.707, vv)
    for c in range(3):
        l_tone = llid_col[c] * (1.0 - is_upper_uv) + ulid_col[c] * is_upper_uv
        sampled[:, :, c] = sampled[:, :, c] * (1.0 - lid_skin_w) + l_tone * lid_skin_w
    rim_ao = np.exp(-(((adu - 0.074) / 0.028) ** 2 + ((vv - 0.704) / 0.0055) ** 2)) * 0.42
    sampled *= (1.0 - rim_ao[:, :, None] * np.array([0.65, 0.86, 1.00], dtype=np.float32)[None, None, :])

    # Seamless skin base across sides of head, real laser-scanned ears & neck
    outer_y = int((lm["v_nose"] * 0.45 + lm["v_eye"] * 0.55) * sh)
    outer_x = int((0.50 + lm["eye_dx"] * 1.42) * sw)
    outer_cheek = src[outer_y - 14:outer_y + 14, outer_x - 14:outer_x + 14].mean(axis=(0, 1))
    side_tone = skin_sample * 0.50 + outer_cheek * 0.50

    pore_resized = _resize_rgb(skin_pore_plate, size, size)
    pore_lum = 0.299 * pore_resized[:, :, 0] + 0.587 * pore_resized[:, :, 1] + 0.114 * pore_resized[:, :, 2]
    pore_detail = pore_lum / max(float(pore_lum.mean()), 1e-4)
    macro_n = _fbm(size, [4, 10], seed=seed + 23)

    neck_mix = _smoothstep(-0.10, -1.25, Y)
    base_skin = np.zeros((size, size, 3), dtype=np.float32)
    for c in range(3):
        tone = side_tone[c] * (1.0 - neck_mix) + neck_sample[c] * neck_mix
        base_skin[:, :, c] = tone * (0.92 + 0.08 * pore_detail + 0.04 * (macro_n - 0.5))

    # Subtle warm hemoglobin translucency & concha AO on real laser-scanned 3D ears
    ear_clear = _smoothstep(1.22, 1.48, np.abs(X)) * _smoothstep(0.60, 0.95, Y) * (1.0 - _smoothstep(1.92, 2.28, Y))
    base_skin[:, :, 0] += ear_clear * 0.038
    base_skin[:, :, 1] += ear_clear * 0.005

    edge_ratio = np.abs(raw_u_off) / np.maximum(safe_hw, 1e-4)
    u_fade = 1.0 - _smoothstep(0.60, 0.95, edge_ratio)
    z_fade = _smoothstep(0.55, 1.35, Z)
    crown_fade = 1.0 - _smoothstep(2.62, 3.12, Y)
    neck_fade = _smoothstep(-1.35, -0.50, Y)
    bg_dist = np.abs(sampled - bg_col[None, None, :]).max(axis=2)
    not_bg = _smoothstep(0.055, 0.13, bg_dist)
    samp_lum = 0.299 * sampled[:, :, 0] + 0.587 * sampled[:, :, 1] + 0.114 * sampled[:, :, 2]
    skin_lum = float(0.299 * skin_sample[0] + 0.587 * skin_sample[1] + 0.114 * skin_sample[2])
    # Reject dark studio shoulder hair beside lower jawline (e.g. female portrait)
    side_lower_m = _smoothstep(0.72, 1.15, np.abs(X)) * (1.0 - _smoothstep(0.10, 0.95, Y))
    hair_spill_reject = 1.0 - side_lower_m * (1.0 - _smoothstep(skin_lum * 0.45, skin_lum * 0.72, samp_lum))
    photo_w = np.clip(u_fade * z_fade * crown_fade * neck_fade * not_bg * hair_spill_reject, 0.0, 1.0)
    photo_w = _box_blur_2d(_box_blur_2d(photo_w, radius=8), radius=8)

    albedo = base_skin * (1.0 - photo_w[:, :, None]) + sampled * photo_w[:, :, None]

    # Soft feathered follicle-broken scalp root transition across cranium & nape (strictly clearing ears!)
    ang = np.abs(np.arctan2(X, Z))
    follicle_wave = 0.055 * np.sin(uu * 2.0 * math.pi * 22.0 + seed * 0.37) + 0.08 * (macro_n - 0.5)
    hl_y = np.where(
        ang < 0.90, 2.66 - 0.36 * _smoothstep(0.50, 0.90, ang),
        np.where(ang < 1.85, 2.30 - 0.28 * _smoothstep(0.90, 1.85, ang),
                 2.02 - 1.75 * _smoothstep(1.85, 2.75, ang))
    ) + follicle_wave
    scalp_w = _smoothstep(hl_y - 0.20, hl_y + 0.24, Y) * (1.0 - ear_clear)
    for c in range(3):
        albedo[:, :, c] = albedo[:, :, c] * (1.0 - scalp_w) + (hair_sample[c] * (0.86 + 0.16 * macro_n)) * scalp_w

    # Warm hemoglobin SSS crevice AO (nostril shadow, under-chin, collar fade, ear cavity, caruncle warmth)
    nostril_ao = np.exp(-((np.abs(X) / 0.34) ** 2 + ((Y - 0.94) / 0.12) ** 2)) * _smoothstep(1.8, 2.3, Z) * 0.18
    submental_ao = np.exp(-((np.abs(X) / 1.15) ** 2 + ((Y - (-0.62)) / 0.32) ** 2)) * _smoothstep(0.7, 1.5, Z) * 0.18
    collar_ao = _smoothstep(-1.15, -1.68, Y) * 0.22
    ear_ao = np.exp(-(((adu - 0.258) / 0.036) ** 2 + ((vv - 0.642) / 0.068) ** 2)) * 0.11
    ao_m = np.clip(nostril_ao + submental_ao + collar_ao + ear_ao, 0.0, 0.42)
    albedo *= (1.0 - ao_m[:, :, None] * np.array([0.46, 0.84, 1.08], dtype=np.float32)[None, None, :])
    caruncle_w = np.exp(-(((adu - 0.047) / 0.0085) ** 2 + ((vv - 0.703) / 0.0075) ** 2)) * 0.11
    albedo[:, :, 0] += caruncle_w
    albedo[:, :, 1] += caruncle_w * 0.22
    albedo[:, :, 2] += caruncle_w * 0.16
    albedo = np.clip(albedo, 0.0, 1.0)

    return (
        _np_to_image(f"tex_face_{name}", albedo, "sRGB", jpeg_quality=78),
        tuple(float(c) for c in skin_sample),
        tuple(float(c) for c in hair_sample),
    )


def add_lps_upper_lashline_rim(bm, lps_verts_local, lps_v_uv, lashline_idx):
    """
    Build a subtle dark anatomical upper-eyelid lash-root shadow rim right along the opened
    laser-scanned upper eyelid margins (ZERO floating MakeHuman eyelashes!).
    """
    created_vs = []
    for side_s, u_lo, u_hi in ((-1.0, 0.402, 0.451), (+1.0, 0.549, 0.598)):
        m = (
            (lps_v_uv[:, 0] >= u_lo) & (lps_v_uv[:, 0] <= u_hi)
            & (lps_v_uv[:, 1] >= 0.7085) & (lps_v_uv[:, 1] <= 0.7175)
        )
        idx = np.where(m)[0]
        if len(idx) < 4:
            continue
        pts = lps_verts_local[idx]
        order = np.argsort(pts[:, 0])
        chunks = np.array_split(order, 7)
        st_pts = []
        for ch in chunks:
            if len(ch) == 0:
                continue
            sub = pts[ch]
            # Pick lowest-Y (lower lip of upper eyelid margin) front-most rim vertex
            best = sub[np.argmin(sub[:, 1])]
            st_pts.append((float(best[0]), float(best[1]) - 0.0003, float(best[2]) + 0.0007))
        if len(st_pts) >= 3:
            v_pre = len(bm.verts)
            for i in range(len(st_pts) - 1):
                r_mid = 0.00115 * (0.65 + 0.50 * math.sin((i + 0.5) / max(1, len(st_pts) - 1) * math.pi))
                bm_cyl_g(bm, st_pts[i], st_pts[i + 1], r_mid, r_mid, segs=6, mat_idx=lashline_idx)
            bm.verts.ensure_lookup_table()
            created_vs.extend(bm.verts[v_pre:])
    return created_vs


# ---------------------------------------------------------------------------
# Photogrammetry Face Projection + Photographic PBR Plates (Skin, Eyes, Hair, Garments)
# ---------------------------------------------------------------------------
def build_photo_face_maps(name, photo_path, lm, skin_pore_plate, seed, size=768, norm_size=512):
    src = _load_rgb(photo_path)
    sh, sw, _ = src.shape

    cheek_y = int((lm["v_nose"] * 0.50 + lm["v_eye"] * 0.50) * sh)
    cheek_x = int((0.50 + lm["eye_dx"] * 1.15) * sw)
    skin_sample = src[cheek_y - 16:cheek_y + 16, cheek_x - 16:cheek_x + 16].mean(axis=(0, 1))
    neck_y = int(max(lm["v_neck_min"] + 0.02, lm["v_chin"] - 0.07) * sh)
    neck_sample = src[neck_y - 12:neck_y + 12, sw // 2 - 20:sw // 2 + 20].mean(axis=(0, 1))
    hair_y = int(min(0.98, lm["v_hair"] + (lm["v_top"] - lm["v_hair"]) * 0.45) * sh)
    hair_sample = src[hair_y - 12:hair_y + 12, sw // 2 - 24:sw // 2 + 24].mean(axis=(0, 1))
    bg_col = src[sh - 12, 12]

    v_lin = np.linspace(0.0, 1.0, size, dtype=np.float32)
    u_lin = np.linspace(0.0, 1.0, size, dtype=np.float32)
    uu, vv = np.meshgrid(u_lin, v_lin)

    du = uu - 0.50
    adu = np.abs(du)
    ang = du * (2.0 * math.pi)
    abs_ang = np.abs(ang)

    # Canonical UV landmarks matching exact MakeHuman head measurement!
    dst_v_pts = np.array([0.000, 0.080, 0.275, 0.430, 0.525, 0.645, 0.835, 1.000], dtype=np.float32)
    src_v_pts = np.array([
        lm["v_neck_min"],
        lm["v_neck_min"],
        lm["v_chin"],
        lm["v_mouth"],
        lm["v_nose"],
        lm["v_eye"],
        lm["v_hair"],
        min(0.99, lm["v_top"] - 0.015),
    ], dtype=np.float32)
    v_src = np.interp(vv, dst_v_pts, src_v_pts).astype(np.float32)

    # MakeHuman eye angle from head center (0, eye_y, 0.016) to (0.0308, eye_y, 0.1245) is atan2(0.0308, 0.1085) = 0.276 rad!
    sin_eye = math.sin(0.276)
    # Taper allowed face width smoothly down at jaw/neck AND forehead temples so we NEVER sample studio hair or background!
    jaw_taper = 1.0 - 0.42 * _smoothstep(0.32, 0.12, vv)
    temple_taper = 1.0 - 0.14 * _smoothstep(0.68, 0.84, vv)
    safe_hw = lm["face_hw"] * 0.86 * jaw_taper * temple_taper
    raw_u_off = -(np.sin(ang) / sin_eye) * lm["eye_dx"] * (1.0 - 0.18 * _smoothstep(0.28, 0.10, vv))
    u_src = 0.50 + np.clip(raw_u_off, -safe_hw, safe_hw)
    sampled = _bilinear_sample(src, u_src, v_src)

    # Blend macro photographic skin pore plate smoothly across sides of face, ears & neck!
    # Sample per-row outer face boundary color directly from the portrait so cheek/jaw/neck cross-fade is 100% invisible!
    outer_y = int((lm["v_nose"] * 0.45 + lm["v_eye"] * 0.55) * sh)
    outer_x = int((0.50 + lm["eye_dx"] * 1.42) * sw)
    outer_cheek = src[outer_y - 14:outer_y + 14, outer_x - 14:outer_x + 14].mean(axis=(0, 1))
    side_tone = skin_sample * 0.50 + outer_cheek * 0.50

    pore_resized = _resize_rgb(skin_pore_plate, size, size)
    pore_lum = 0.299 * pore_resized[:, :, 0] + 0.587 * pore_resized[:, :, 1] + 0.114 * pore_resized[:, :, 2]
    pore_detail = pore_lum / max(float(pore_lum.mean()), 1e-4)
    macro_n = _fbm(size, [4, 10], seed=seed + 23)

    # Compute smooth per-row boundary skin color along the face edge (0.48 <= edge_ratio <= 0.72) to erase jaw/cheek seams!
    edge_ratio = np.abs(raw_u_off) / np.maximum(safe_hw, 1e-4)
    bg_dist = np.abs(sampled - bg_col[None, None, :]).max(axis=2)
    not_bg = _smoothstep(0.055, 0.13, bg_dist)
    samp_lum = 0.299 * sampled[:, :, 0] + 0.587 * sampled[:, :, 1] + 0.114 * sampled[:, :, 2]
    skin_lum = float(0.299 * skin_sample[0] + 0.587 * skin_sample[1] + 0.114 * skin_sample[2])
    valid_skin_band = (
        (edge_ratio > 0.40) & (edge_ratio < 0.72) & (abs_ang < 0.92)
        & (bg_dist > 0.10) & (samp_lum > skin_lum * 0.52) & (samp_lum < skin_lum * 1.45)
    )
    row_tone = np.zeros((size, 3), dtype=np.float32)
    neck_mix_1d = _smoothstep(0.28, 0.08, v_lin)
    for r_i in range(size):
        fallback_c = side_tone * (1.0 - neck_mix_1d[r_i]) + neck_sample * neck_mix_1d[r_i]
        m_row = valid_skin_band[r_i]
        if int(m_row.sum()) >= 6 and 0.16 <= v_lin[r_i] <= 0.78:
            row_mean = sampled[r_i, m_row].mean(axis=0)
            row_tone[r_i] = row_mean * 0.65 + fallback_c * 0.35
        else:
            row_tone[r_i] = fallback_c
    # Smooth row_tone vertically so there are zero horizontal bands on neck/jaw/temples
    k_v = 29
    pad_v = k_v // 2
    for c in range(3):
        p_col = np.pad(row_tone[:, c], (pad_v, pad_v), mode="edge")
        cs_v = np.cumsum(p_col)
        row_tone[:, c] = (cs_v[k_v - 1:] - np.concatenate(([0.0], cs_v[:-k_v]))) / k_v

    side_skin = np.zeros((size, size, 3), dtype=np.float32)
    for c in range(3):
        base_s = row_tone[:, c][:, None]
        side_skin[:, :, c] = base_s * (0.91 + 0.09 * pore_detail + 0.04 * (macro_n - 0.5))

    # Soft feathered follicle-broken hairline root transition across top & back of cranium ONLY
    # (strictly lifted ABOVE both ears at adu ~= 0.25 -> ZERO black ears & ZERO horizontal hair-cap line!)
    back_drop = _smoothstep(0.27, 0.42, adu) * 0.36
    temple_dip = np.exp(-(((adu - 0.175) / 0.042) ** 2)) * 0.075
    ear_clear = np.exp(-(((adu - 0.252) / 0.068) ** 2)) * 0.17
    follicle_wave = (
        0.014 * np.sin(uu * 2.0 * math.pi * 22.0 + seed * 0.37)
        + 0.009 * np.cos(uu * 2.0 * math.pi * 47.0 - seed * 0.71)
        + 0.018 * (macro_n - 0.5)
    )
    hl_v = 0.822 - back_drop - temple_dip + ear_clear + follicle_wave
    hair_zone = _smoothstep(hl_v - 0.052, hl_v + 0.058, vv)
    for c in range(3):
        side_skin[:, :, c] = side_skin[:, :, c] * (1.0 - hair_zone) + (hair_sample[c] * (0.86 + 0.18 * macro_n)) * hair_zone

    # CRITICAL ZERO-SEAM FIX: wide soft feathering + Gaussian-like blur on photo_w erases ALL jaw/cheek/temple/forehead borders!
    u_edge_fade = 1.0 - _smoothstep(0.50, 0.88, edge_ratio)
    front_cone = 1.0 - _smoothstep(0.58, 0.96, abs_ang)
    # Reject dark hair hanging beside jawline/neck in studio portrait (e.g. female shoulder hair!)
    side_lower_mask = _smoothstep(0.060, 0.115, adu) * (1.0 - _smoothstep(0.38, 0.54, vv))
    hair_spill_reject = 1.0 - side_lower_mask * (1.0 - _smoothstep(skin_lum * 0.45, skin_lum * 0.72, samp_lum))
    crown_fade = 1.0 - _smoothstep(0.78, 0.90, vv)
    neck_bot_fade = _smoothstep(0.10, 0.24, vv)
    photo_w = np.clip(u_edge_fade * front_cone * not_bg * crown_fade * neck_bot_fade * hair_spill_reject, 0.0, 1.0)
    photo_w = _box_blur_2d(_box_blur_2d(photo_w, radius=10), radius=10)

    albedo = side_skin * (1.0 - photo_w[:, :, None]) + sampled * photo_w[:, :, None]

    # Round 13: Soft dark root-shadow & fine vertical follicle blend right under the forehead/temple/nape hairline
    # Eliminates any stark black-hair-on-bare-skin cutout edge across front forehead, temples & behind ears!
    follicle_str = 0.52 + 0.48 * (0.5 + 0.5 * np.sin(uu * 2.0 * math.pi * 168.0 + macro_n * 9.5 + seed * 0.41))
    root_grad = _smoothstep(hl_v - 0.068, hl_v + 0.022, vv) * (1.0 - _smoothstep(hl_v + 0.030, hl_v + 0.105, vv))
    # Keep ears strictly clean of root darkening
    ear_protect = 1.0 - np.exp(-(((adu - 0.252) / 0.044) ** 2 + ((vv - 0.565) / 0.088) ** 2))
    root_shadow_w = np.clip(root_grad * (0.28 + 0.34 * follicle_str) * ear_protect, 0.0, 0.58)
    for c in range(3):
        root_col = hair_sample[c] * 0.62 + albedo[:, :, c] * 0.38
        albedo[:, :, c] = albedo[:, :, c] * (1.0 - root_shadow_w) + root_col * root_shadow_w

    # Warm reddish subsurface-scattering anatomical AO (eye sockets, eyelid crease, brow-bone, nostrils, nasolabial, under-chin, collar, ear crease!)
    submental_ao = np.exp(-((adu / 0.17) ** 2 + ((vv - 0.215) / 0.038) ** 2)) * 0.22
    collar_ao = _smoothstep(0.14, 0.02, vv) * 0.24
    ear_ao = np.exp(-(((adu - 0.25) / 0.038) ** 2 + ((vv - 0.57) / 0.075) ** 2)) * 0.10
    eye_sock_ao = np.exp(-((((adu - 0.046) / 0.032) ** 2) + (((vv - 0.652) / 0.028) ** 2))) * 0.17
    # Deeper upper eyelid hood crease AO + soft lower lashline shadow pocket (eliminates harsh staring sclera-lid edge!)
    eyelid_upper_ao = np.exp(-((((adu - 0.046) / 0.025) ** 2) + (((vv - 0.666) / 0.0095) ** 2))) * 0.26
    eyelid_lower_ao = np.exp(-((((adu - 0.046) / 0.022) ** 2) + (((vv - 0.624) / 0.0080) ** 2))) * 0.12
    # Soft brow-bone / orbital roof contact shading
    brow_ao = np.exp(-((((adu - 0.048) / 0.034) ** 2) + (((vv - 0.686) / 0.015) ** 2))) * 0.12
    # Deeper nostril alar crease & under-nose contact shading
    nostril_ao = (
        np.exp(-(((adu / 0.017) ** 2) + (((vv - 0.504) / 0.014) ** 2))) * 0.20
        + np.exp(-((((adu - 0.020) / 0.0085) ** 2) + (((vv - 0.518) / 0.011) ** 2))) * 0.13
    )
    # Subtle nasolabial fold & oral-commissure contact shading
    nl_u_target = 0.024 + np.clip((0.525 - vv) / 0.105, 0.0, 1.0) * 0.036
    nasolabial_ao = (
        np.exp(-(((adu - nl_u_target) / 0.009) ** 2))
        * _smoothstep(0.415, 0.445, vv) * (1.0 - _smoothstep(0.510, 0.538, vv)) * 0.085
    )
    mouth_corner_ao = np.exp(-((((adu - 0.048) / 0.011) ** 2) + (((vv - 0.430) / 0.010) ** 2))) * 0.11
    ao_mask = np.clip(
        submental_ao + collar_ao + ear_ao + eye_sock_ao + eyelid_upper_ao + eyelid_lower_ao
        + brow_ao + nostril_ao + nasolabial_ao + mouth_corner_ao,
        0.0, 0.52,
    )
    # Warm hemoglobin SSS shift in shadow crevices: red falls off much slower than green/blue!
    albedo *= (1.0 - ao_mask[:, :, None] * np.array([0.46, 0.84, 1.08], dtype=np.float32)[None, None, :])
    # Inner tear-duct (caruncle) pink-red dermal warmth + subtle living cheek/nose/ear micro-blush
    tear_duct_warm = np.exp(-((((adu - 0.024) / 0.0085) ** 2) + (((vv - 0.642) / 0.0075) ** 2))) * 0.115
    sss_blush = (
        np.exp(-((((adu - 0.088) / 0.055) ** 2) + (((vv - 0.555) / 0.050) ** 2))) * 0.040
        + np.exp(-(((adu / 0.025) ** 2) + (((vv - 0.535) / 0.040) ** 2))) * 0.030
    )
    albedo[:, :, 0] += sss_blush + tear_duct_warm
    albedo[:, :, 1] += sss_blush * 0.18 + tear_duct_warm * 0.24
    albedo[:, :, 2] += tear_duct_warm * 0.18
    albedo = np.clip(albedo, 0.0, 1.0)

    # High-Frequency Photographic Skin Pores + Forehead / Crow's-Feet / Nasolabial Micro-Wrinkle Normal Map
    # + Realistic T-Zone (roughness 0.36) vs Matte Cheek/Jaw (roughness 0.58) ORM Map!
    lum = 0.299 * albedo[:, :, 0] + 0.587 * albedo[:, :, 1] + 0.114 * albedo[:, :, 2]
    idx_n = np.linspace(0, size - 1, norm_size).astype(np.int32)
    lum_n = lum[np.ix_(idx_n, idx_n)]
    uu_n = uu[np.ix_(idx_n, idx_n)]
    vv_n = vv[np.ix_(idx_n, idx_n)]
    adu_n = np.abs(uu_n - 0.50)

    # Tile real macro skin pore plate 3x3 across head UV so individual dermal pores resolve crisply in closeups!
    tile_sz = max(64, norm_size // 3)
    pore_tile_rgb = _resize_rgb(skin_pore_plate, tile_sz, tile_sz)
    pore_tile_l = 0.299 * pore_tile_rgb[:, :, 0] + 0.587 * pore_tile_rgb[:, :, 1] + 0.114 * pore_tile_rgb[:, :, 2]
    pore_tile_l = pore_tile_l / max(float(pore_tile_l.mean()), 1e-4) - 1.0
    pore_tiled = np.tile(pore_tile_l, (4, 4))[:norm_size, :norm_size]
    # Add fine dermal micro-pore pitting (strongest on nose, inner cheeks & forehead; softer on temples)
    pore_hf = (_fbm(norm_size, [42, 96, 168], seed=seed + 71) - 0.5) * 2.0
    pore_pits = -np.clip((pore_hf - 0.28) * 1.9, 0.0, 1.0) * 0.45
    pore_zone = (
        0.55
        + 0.45 * np.exp(-((adu_n / 0.115) ** 2 + ((vv_n - 0.56) / 0.16) ** 2))
        + 0.35 * np.exp(-((adu_n / 0.032) ** 2 + ((vv_n - 0.54) / 0.055) ** 2))
    )
    dermal_pores = (pore_tiled * 0.65 + pore_hf * 0.28 + pore_pits * 0.55) * pore_zone

    # Anatomical facial micro-wrinkles (forehead horizontal expression lines, crow's-feet, nasolabial & eyelid creases, lip lines!)
    fh_env = np.exp(-((adu_n / 0.095) ** 2 + ((vv_n - 0.758) / 0.044) ** 2))
    fh_wave = np.sin((vv_n * 170.0 + 1.8 * np.sin(uu_n * 24.0 + seed * 0.3)))
    fh_wrinkles = -np.clip(fh_wave, 0.0, 1.0) ** 2.0 * fh_env * 0.26

    # Crow's-feet radiating subtly outward from outer eye corners (adu ~ 0.082..0.130, vv ~ 0.62..0.67)
    cf_du = adu_n - 0.078
    cf_dv = vv_n - 0.644
    cf_r = np.sqrt(cf_du * cf_du + cf_dv * cf_dv) + 1e-5
    cf_ang = np.arctan2(cf_dv, np.maximum(cf_du, 1e-4))
    cf_env = _smoothstep(0.008, 0.022, cf_du) * np.exp(-((cf_r / 0.042) ** 2)) * np.exp(-((cf_ang / 0.72) ** 2))
    cf_wrinkles = -np.clip(np.cos(cf_ang * 14.0), 0.0, 1.0) ** 2.2 * cf_env * 0.22

    # Nasolabial fold crease + upper/lower eyelid creases + fine lip vermilion vertical micro-lines
    nl_u_n = 0.024 + np.clip((0.525 - vv_n) / 0.105, 0.0, 1.0) * 0.036
    nl_groove = -np.exp(-(((adu_n - nl_u_n) / 0.0065) ** 2)) * _smoothstep(0.415, 0.445, vv_n) * (1.0 - _smoothstep(0.510, 0.538, vv_n)) * 0.30
    lid_groove = (
        -np.exp(-((((adu_n - 0.046) / 0.022) ** 2) + (((vv_n - 0.668) / 0.0055) ** 2))) * 0.34
        - np.exp(-((((adu_n - 0.046) / 0.020) ** 2) + (((vv_n - 0.624) / 0.0055) ** 2))) * 0.16
    )
    lip_zone = np.exp(-((adu_n / 0.048) ** 2 + ((vv_n - 0.430) / 0.020) ** 2))
    lip_lines = -np.clip(np.sin(uu_n * 2.0 * math.pi * 195.0 + seed), 0.0, 1.0) ** 2.0 * lip_zone * 0.18

    smooth_l = _box_blur_2d(lum_n, radius=4)
    hp_detail = np.clip((lum_n - smooth_l) * 2.35, -0.34, 0.34)
    hz_n = hair_zone[np.ix_(idx_n, idx_n)]
    height_n = (
        hp_detail * 0.52
        + dermal_pores * 0.42 * (1.0 - hz_n * 0.75)
        + (fh_wrinkles + cf_wrinkles + nl_groove + lid_groove + lip_lines) * (1.0 - hz_n)
    )
    norm_rgb = _height_to_normal(height_n, strength=2.65)

    # Physically grounded skin roughness map: drier matte cheeks/jaw (0.58), oilier T-zone (0.36 nose, 0.38 forehead, 0.40 cheekbones)!
    rough_n = np.full((norm_size, norm_size), 0.58, dtype=np.float32)
    rough_n += np.clip(-dermal_pores * 0.08, -0.05, 0.06)
    t_nose = np.exp(-((adu_n / 0.026) ** 2 + ((vv_n - 0.545) / 0.058) ** 2))
    t_fh = np.exp(-((adu_n / 0.098) ** 2 + ((vv_n - 0.760) / 0.050) ** 2))
    t_cheek = np.exp(-(((adu_n - 0.088) / 0.048) ** 2 + ((vv_n - 0.565) / 0.044) ** 2))
    t_chin = np.exp(-((adu_n / 0.036) ** 2 + ((vv_n - 0.315) / 0.034) ** 2))
    rough_n -= (t_nose * 0.22 + t_fh * 0.20 + t_cheek * 0.16 + t_chin * 0.12)
    rough_n = np.clip(rough_n, 0.34, 0.64)
    rough_n = rough_n * (1.0 - lip_zone * 0.76) + 0.32 * (lip_zone * 0.76)
    rough_n = rough_n * (1.0 - hz_n) + 0.84 * hz_n

    return (
        _np_to_image(f"tex_face_{name}", albedo, "sRGB"),
        _np_to_image(f"tex_face_norm_{name}", norm_rgb, "Non-Color"),
        _make_orm_image(f"tex_face_orm_{name}", rough_n),
        tuple(float(c) for c in skin_sample),
        tuple(float(c) for c in hair_sample),
    )


def build_iris_plate_mat(name, iris_plate, tint_rgb, bright_scale=1.0, eye_norm=None, eye_orm=None):
    """
    Build realistic anatomical inner eyeball texture from eye_iris_macro.jpg:
    Places the detailed macro iris at the exact anatomical proportion (~44% of visible cornea)
    with recessed fibrous iris stroma (roughness 0.25 via eye_orm), dark limbal ring, deep pupil,
    natural warm sclera with subtle vascular corners, upper-lid shadow, and moist lower tearline.
    """
    sz = 384
    lin = np.linspace(-1.0, 1.0, sz, dtype=np.float32)
    xx, yy = np.meshgrid(lin, lin)
    r = np.sqrt(xx * xx + yy * yy)

    # Sample macro iris scaled down into inner circle r <= 0.44 (anatomical iris-to-eyeball ratio)
    iris_scale = 0.48
    u_ir = np.clip(0.5 + (xx / (iris_scale * 2.0)), 0.0, 1.0)
    v_ir = np.clip(0.5 + (yy / (iris_scale * 2.0)), 0.0, 1.0)
    ir_sampled = _bilinear_sample(iris_plate, u_ir, v_ir)

    # Color-grade iris stroma while preserving radial crypt fibers, warm collarette, rich dark limbal ring & deep black pupil
    ang = np.arctan2(yy, xx)
    lum = (0.299 * ir_sampled[:, :, 0] + 0.587 * ir_sampled[:, :, 1] + 0.114 * ir_sampled[:, :, 2])
    pupil_m = 1.0 - _smoothstep(0.140, 0.178, r)
    collarette_m = np.exp(-(((r - 0.235) / 0.044) ** 2))
    limbal_m = np.exp(-(((r - 0.398) / 0.032) ** 2))
    # Radial stroma crypt fibers for warm, focused, living eye depth (never flat painted discs!)
    stroma_fib = (
        0.55 * np.cos(ang * 54.0 + np.sin(r * 26.0) * 1.35)
        + 0.45 * np.sin(ang * 88.0 - r * 34.0)
    ) * _smoothstep(0.16, 0.24, r) * (1.0 - _smoothstep(0.35, 0.42, r))
    tinted_ir = np.zeros_like(ir_sampled)
    for c in range(3):
        tinted_ir[:, :, c] = lum * tint_rgb[c] * bright_scale * (1.0 + 0.16 * stroma_fib)
    ir_col = ir_sampled * 0.24 + tinted_ir * 0.76
    # Warm amber-hazel collarette fibers around pupil for organic iris warmth
    for c, wc in enumerate((0.12, 0.072, 0.024)):
        ir_col[:, :, c] = ir_col[:, :, c] + collarette_m * wc * (0.75 + 0.35 * lum)
    ir_col *= (1.0 - limbal_m[:, :, None] * 0.78)
    ir_col *= (1.0 - pupil_m[:, :, None] * 0.97)

    # Natural warm-tinted sclera with soft vascular corners & orbital shadow rim (ZERO glowing chalk-white stare!)
    sclera = np.zeros((sz, sz, 3), dtype=np.float32)
    corner = _smoothstep(0.42, 0.84, r)
    for c, (sc, cc) in enumerate(((0.75, 0.44), (0.72, 0.31), (0.68, 0.27))):
        sclera[:, :, c] = sc * (1.0 - corner * 0.54) + cc * (corner * 0.54)

    iris_mask = 1.0 - _smoothstep(0.388, 0.438, r)
    out = sclera * (1.0 - iris_mask[:, :, None]) + ir_col * iris_mask[:, :, None]
    # Deeper natural upper-eyelid overhang shadow + soft sclera-to-lid ambient rim (focused & alive, never glassy!)
    lid_sh = _smoothstep(0.02, 0.60, yy) * 0.62
    lid_rim = _smoothstep(0.48, 0.90, r) * 0.34
    out *= (1.0 - np.clip(lid_sh + lid_rim, 0.0, 0.76)[:, :, None])
    # Focused, restrained corneal window catchlight right on upper-right iris/pupil edge (cornea dome provides real IBL!)
    glint_core = np.exp(-(((xx - 0.102) / 0.015) ** 2 + ((yy - 0.108) / 0.014) ** 2)) * 0.42
    glint_fill = np.exp(-(((xx + 0.112) / 0.032) ** 2 + ((yy + 0.118) / 0.028) ** 2)) * 0.09
    tearline = np.exp(-(((yy + 0.35 + 0.16 * (xx * xx)) / 0.022) ** 2)) * (1.0 - _smoothstep(0.30, 0.60, np.abs(xx))) * 0.14
    out = np.clip(out + (glint_core + glint_fill + tearline)[:, :, None], 0.0, 1.0)

    return make_pbr_mat(
        f"mat_eye_{name}",
        albedo_img=_np_to_image(f"tex_eye_{name}", out, "sRGB"),
        normal_img=eye_norm,
        orm_img=eye_orm,
        roughness=0.22,
        metallic=0.0,
        normal_strength=0.34,
        specular=0.95,
        clearcoat=1.0,
        clearcoat_roughness=0.02,
    )


def build_cornea_mat():
    """
    Separate curved glossy wet cornea shell sitting cleanly over the recessed iris/pupil backing.
    Pure black diffuse base color (ZERO milky haze over pupil/iris!) + ultra-low roughness=0.015
    + clearcoat=1.0 + IOR 1.376 so HDRI IBL reflects a razor-sharp wet photographic eye catchlight!
    Named mat_eye_cornea (contains 'eye') so runtime preserves glossy roughness & envMapIntensity.
    """
    csz = 64
    lin = np.linspace(-1.0, 1.0, csz, dtype=np.float32)
    xx, yy = np.meshgrid(lin, lin)
    r = np.sqrt(xx * xx + yy * yy)

    # Ultra-clear corneal center (alpha=0.03 -> zero pupil washout!), subtle grazing rim meniscus
    alpha = np.clip(0.03 + 0.07 * (_smoothstep(0.45, 0.95, r) ** 1.8), 0.02, 0.12)

    rgba = np.zeros((csz, csz, 4), dtype=np.float32)
    rgba[:, :, 0] = 0.01
    rgba[:, :, 1] = 0.01
    rgba[:, :, 2] = 0.015
    rgba[:, :, 3] = alpha
    return make_pbr_mat(
        "mat_eye_cornea",
        albedo_img=_np_to_image("tex_eye_cornea", rgba, "sRGB", has_alpha=True),
        roughness=0.015,
        metallic=0.0,
        specular=1.0,
        clearcoat=1.0,
        clearcoat_roughness=0.01,
        ior=1.376,
        alpha_blend=True,
        double_sided=False,
    )


def build_hair_card_materials(hair_sheet_plate):
    """
    Round 6 High-Density Multi-Strand Hair Material Suite (512x512 multi-strand texture pack):
      - Base Under-Cap (mat_hair_shell_*): OPAQUE tight scalp-hugging dark-rooted backing so scalp never glows bald.
      - Primary Ribbons (mat_hair_strand_*): Identifiable 'hair_strand' BLEND + doubleSided + roughness ~0.42
        with 512x512 multi-strand albedo/alpha, vertical-strand normal map, and anisotropic roughness ORM
        ready for Three.js r147 alphaToCoverage + sheen!
      - Flyaway Wisps & Brows (mat_hair_card_*): BLEND + doubleSided sharing the exact same 512x512 strand atlas
        (zero duplicate PNG weight!) for fine hairline wisps and 3D eyebrow strand tufts.
    """
    ssz = 512
    src_s = _resize_rgb(hair_sheet_plate, ssz, ssz)
    src_lum = 0.299 * src_s[:, :, 0] + 0.587 * src_s[:, :, 1] + 0.114 * src_s[:, :, 2]
    col_mean = np.maximum(src_lum.mean(axis=0, keepdims=True), 0.12)
    photo_strand = np.clip((src_lum / col_mean) * 0.55, 0.0, 1.0)

    sy, sx = np.mgrid[0:ssz, 0:ssz].astype(np.float32)
    su = sx / ssz
    sv = sy / ssz  # v=0 is tapered feathered tip, v=1 is root tucked into scalp

    # --- 1. High-Resolution 512x512 8-Lane Multi-Strand Ribbon Atlas (shared via glTF baseColorFactor!) ---
    n_lanes = 8.0
    lane_id = np.floor(su * n_lanes)
    local_u = (su * n_lanes) % 1.0

    # Organic flowing wave per clump lane
    lane_wave = (
        0.042 * np.sin(sv * math.pi * 2.0 + lane_id * 1.37)
        + 0.018 * np.cos(sv * math.pi * 3.0 - lane_id * 2.13)
    )
    lu_w = (local_u - 0.50) + lane_wave * (1.0 - 0.55 * sv)

    # Fine individual hair fibers (20-32 filaments per clump lane with varied melanin & phase)
    fiber_freq = 22.0 + (lane_id % 4.0) * 3.0
    u_fiber = local_u + lane_wave * 0.65
    f1 = np.sin(u_fiber * 2.0 * math.pi * fiber_freq + lane_id * 1.9) * 0.5 + 0.5
    f2 = np.sin(u_fiber * 2.0 * math.pi * (fiber_freq * 1.65) + sv * 2.4 + lane_id * 0.7) * 0.5 + 0.5
    f3 = np.sin(u_fiber * 2.0 * math.pi * 7.0 + lane_id * 2.3) * 0.5 + 0.5
    strand_ridges = np.clip(0.52 * f1 + 0.30 * f2 + 0.18 * photo_strand, 0.0, 1.0)
    melanin_var = np.clip(0.55 * f3 + 0.45 * f1, 0.0, 1.0)

    # Staggered per-strand tip length & feathered individual strand gaps (razor-sharp for alphaToCoverage!)
    tip_stagger = (
        0.04
        + 0.14 * (np.sin(local_u * 2.0 * math.pi * 5.0 + lane_id * 1.7) * 0.5 + 0.5)
        + 0.09 * f1
        + 0.10 * ((np.abs(lu_w) * 2.2) ** 1.6)
    )
    tip_fade = _smoothstep(tip_stagger, tip_stagger + 0.18, sv)
    root_fade = 1.0 - _smoothstep(0.88, 0.995, sv) * 0.35

    # Cross-width strand envelope: dense silky core (0.98) + fine individual hair-fiber edge gaps
    width_env = 0.38 * _smoothstep(0.02, 0.28, sv) * (1.0 - 0.16 * _smoothstep(0.84, 1.0, sv)) + 0.07
    core_gauss = np.exp(-((np.abs(lu_w) / np.maximum(width_env, 0.05)) ** 2.2))
    edge_zone = _smoothstep(0.22, 0.74, np.abs(lu_w) / np.maximum(width_env, 0.08))
    fiber_cut = 1.0 - edge_zone * (1.0 - _smoothstep(0.22, 0.68, strand_ridges)) * 0.74
    strand_alpha = np.clip(core_gauss * fiber_cut * tip_fade * root_fade * 1.24, 0.0, 0.98)
    # Crisp clean 0.0 margins right at lane borders so neighboring lanes never bleed into each other
    lane_guard = _smoothstep(0.015, 0.055, local_u) * (1.0 - _smoothstep(0.945, 0.985, local_u))
    strand_alpha = np.clip(strand_alpha * lane_guard, 0.0, 0.98)

    # Rich natural root-to-tip tonal curve (deeper roots near v=1.0, soft mid-shaft depth, gentle matte-silky sheen)
    root_to_tip = 0.50 + 0.50 * (1.0 - _smoothstep(0.18, 0.96, sv))
    aniso_sheen = np.exp(-(((sv - 0.54) / 0.18) ** 2)) * (0.045 * strand_ridges)
    base_lum = np.clip((0.70 + 0.28 * strand_ridges + 0.09 * (melanin_var - 0.5)) * root_to_tip + aniso_sheen, 0.14, 0.94)

    # Vertical-strand 256x256 normal map & natural matte-silky roughness ORM map (roughness 0.64-0.74, ZERO plastic glare!)
    strand_height = np.clip(strand_ridges * 0.72 + core_gauss * 0.28, 0.0, 1.0)
    idx_sn = np.linspace(0, ssz - 1, 256).astype(np.int32)
    strand_norm = _np_to_image("tex_hair_strand_norm", _height_to_normal(strand_height[np.ix_(idx_sn, idx_sn)], strength=1.9), "Non-Color")
    sheen_band = np.exp(-(((sv - 0.54) / 0.18) ** 2)) * 0.035
    strand_rough = np.clip(0.72 - 0.05 * strand_ridges - sheen_band + 0.03 * _smoothstep(0.76, 1.0, sv), 0.64, 0.74)
    strand_orm = _make_orm_image("tex_hair_strand_orm", strand_rough[np.ix_(idx_sn, idx_sn)])

    # Shared neutral-warm 512x512 multi-strand RGBA PNG (used by 5 hair colors via glTF baseColorFactor!)
    rgba_base = np.zeros((ssz, ssz, 4), dtype=np.float32)
    rgba_base[:, :, 0] = base_lum
    rgba_base[:, :, 1] = base_lum * 0.985
    rgba_base[:, :, 2] = base_lum * 0.965
    rgba_base[:, :, 3] = strand_alpha
    strand_atlas_base = _np_to_image("tex_hair_strand_atlas", rgba_base, "sRGB", has_alpha=True)

    # Dedicated 512x512 salt-and-pepper RGBA PNG with natural matte silver-gray individual strands (ZERO metallic shine!)
    silver_mask = _smoothstep(0.52, 0.80, np.sin(u_fiber * 2.0 * math.pi * 17.0 + lane_id * 2.1) * 0.5 + 0.5)
    rgba_sp = np.zeros((ssz, ssz, 4), dtype=np.float32)
    for c, (dk_c, sv_c) in enumerate(((0.20, 0.58), (0.21, 0.59), (0.23, 0.62))):
        col_sp = (dk_c * (1.0 - silver_mask * 0.56) + sv_c * (silver_mask * 0.56)) * (0.76 + 0.30 * strand_ridges) * root_to_tip
        rgba_sp[:, :, c] = np.clip(col_sp + aniso_sheen * 0.08, 0.0, 0.90)
    rgba_sp[:, :, 3] = strand_alpha
    strand_atlas_sp = _np_to_image("tex_hair_strand_saltpepper", rgba_sp, "sRGB", has_alpha=True)

    # Shared compact 256x256 OPAQUE dark-rooted scalp under-cap base texture (hidden beneath 300+ crisp 512x512 ribbons!)
    wave_s = 0.008 * np.sin(sv * 2.0 * math.pi * 2.0 + su * 18.0) + 0.004 * np.cos(sv * 2.0 * math.pi * 3.0 - su * 28.0)
    su_w = su + wave_s
    clump_flow = (
        0.46 * (np.sin(su_w * 2.0 * math.pi * 26.0) * 0.5 + 0.5)
        + 0.32 * (np.sin(su_w * 2.0 * math.pi * 58.0 + 1.3) * 0.5 + 0.5)
        + 0.22 * photo_strand
    )
    shell_lum = np.clip((0.64 + 0.30 * clump_flow) * (0.56 + 0.44 * (1.0 - _smoothstep(0.20, 0.95, sv))), 0.14, 0.92)
    shell_base_rgb = _resize_rgb(np.stack([shell_lum, shell_lum * 0.985, shell_lum * 0.965], axis=-1), 256, 256)
    shell_base_img = _np_to_image("tex_hair_shell_base", shell_base_rgb, "sRGB", has_alpha=False)

    shell_sp_rgb = np.zeros((ssz, ssz, 3), dtype=np.float32)
    silver_s = _smoothstep(0.48, 0.84, np.sin(su_w * 2.0 * math.pi * 34.0 + clump_flow * 3.2) * 0.5 + 0.5)
    for c, (dk_c, sv_c) in enumerate(((0.15, 0.42), (0.16, 0.43), (0.18, 0.46))):
        shell_sp_rgb[:, :, c] = np.clip((dk_c * (1.0 - silver_s * 0.42) + sv_c * (silver_s * 0.42)) * shell_lum * 1.10, 0.0, 0.86)
    shell_sp_img = _np_to_image("tex_hair_shell_saltpepper", _resize_rgb(shell_sp_rgb, 256, 256), "sRGB", has_alpha=False)

    # Linear tint multipliers (converted cleanly from target sRGB hair shades so baseColorFactor matches photoreal tones!)
    def srgb_to_lin_tint(rgb_srgb, gain=1.22):
        return tuple(min(1.0, max(0.003, (float(c) ** 2.2) * gain)) for c in rgb_srgb)

    specs = {
        "saltpepper": (None, None, True),
        "dark":       ((0.115, 0.084, 0.064), (0.092, 0.068, 0.052), False),
        "brown":      ((0.255, 0.160, 0.094), (0.188, 0.116, 0.068), False),
        "chestnut":   ((0.300, 0.148, 0.086), (0.218, 0.106, 0.060), False),
        "blonde":     ((0.600, 0.485, 0.285), (0.465, 0.365, 0.205), False),
        "auburn":     ((0.395, 0.175, 0.082), (0.288, 0.124, 0.058), False),
    }

    out = {}
    for cname, (strand_srgb, shell_srgb, is_sp) in specs.items():
        s_img = shell_sp_img if is_sp else shell_base_img
        s_tint = None if is_sp else srgb_to_lin_tint(shell_srgb, gain=1.26)
        is_dark = (cname == "dark")
        out[f"hair_shell_{cname}"] = make_pbr_mat(
            f"mat_hair_shell_{cname}",
            albedo_img=s_img,
            albedo_tint=s_tint,
            normal_img=strand_norm,
            orm_img=strand_orm,
            roughness=0.72 if is_dark else 0.70,
            specular=0.16 if is_dark else 0.18,
            normal_strength=0.26 if is_dark else 0.42,
            alpha_clip=False,
            alpha_blend=False,
            double_sided=False,
        )

        r_img = strand_atlas_sp if is_sp else strand_atlas_base
        r_tint = None if is_sp else srgb_to_lin_tint(strand_srgb, gain=1.18 if is_dark else 1.32)
        # Primary multi-segment strand ribbons (matte-silky natural hair shader, roughness 0.64-0.72, specular 0.16-0.20!)
        out[f"hair_strand_{cname}"] = make_pbr_mat(
            f"mat_hair_strand_{cname}",
            albedo_img=r_img,
            albedo_tint=r_tint,
            normal_img=strand_norm,
            orm_img=strand_orm,
            roughness=0.72 if is_dark else 0.66,
            specular=0.16 if is_dark else 0.20,
            normal_strength=0.24 if is_dark else 0.46,
            alpha_clip=False,
            alpha_blend=True,
            double_sided=True,
        )
        # Fine outer flyaways & 3D eyebrow tufts (shares exact same 512x512 strand atlas -> zero extra PNG bytes!)
        out[f"hair_card_{cname}"] = make_pbr_mat(
            f"mat_hair_card_{cname}",
            albedo_img=r_img,
            albedo_tint=r_tint,
            normal_img=strand_norm,
            orm_img=strand_orm,
            roughness=0.72 if is_dark else 0.68,
            specular=0.16 if is_dark else 0.18,
            normal_strength=0.22 if is_dark else 0.38,
            alpha_clip=False,
            alpha_blend=True,
            double_sided=True,
        )

    # Ultra-delicate smooth-alpha eyelash fringe + dark upper lashline root rim
    lsz = 128
    ly, lx = np.mgrid[0:lsz, 0:lsz].astype(np.float32)
    lu, lv = lx / lsz, ly / lsz
    lash_strands = 0.55 + 0.45 * (np.sin(lu * 2.0 * math.pi * 28.0) * 0.5 + 0.5)
    lash_taper = _smoothstep(0.02, 0.14, lv) * (1.0 - _smoothstep(0.32, 0.80, lv))
    lash_alpha = np.clip(lash_strands * lash_taper * 0.68, 0.0, 0.74)
    l_rgba = np.zeros((lsz, lsz, 4), dtype=np.float32)
    l_rgba[:, :, :3] = 0.035
    l_rgba[:, :, 3] = lash_alpha
    out["eyelash_cards"] = make_pbr_mat(
        "mat_eyelash_cards",
        albedo_img=_np_to_image("tex_eyelash_cards", l_rgba, "sRGB", has_alpha=True),
        roughness=0.68, specular=0.18, alpha_clip=False, alpha_blend=True, double_sided=True
    )
    out["lashline_dark"] = make_pbr_mat(
        "mat_lashline_dark",
        albedo_rgb=(0.042, 0.032, 0.028),
        roughness=0.72,
        metallic=0.0,
        specular=0.16,
    )
    return out


def build_torso_garment_atlas(name, denim_lum, mode, base_rgb, cloth_norm, cloth_orm, seed,
                              skin_rgb=None, vest_rgb=None, inner_rgb=None, tie_rgb=None,
                              normal_strength_override=None, poplin_lum=None):
    """
    Generate a razor-sharp, ZERO-sawtooth cylindrical torso clothing atlas!
    UV convention matching torso_uv_fn:
      u = 0.50 is exact front centerline (+Z); u = 0.0/1.0 is center back (-Z).
      v = 0.0 is waist hem -> v = 1.0 is neck collar top!
    """
    sz = 320
    v_lin = np.linspace(0.0, 1.0, sz, dtype=np.float32)
    u_lin = np.linspace(0.0, 1.0, sz, dtype=np.float32)
    uu, vv = np.meshgrid(u_lin, v_lin)
    adu = np.abs(uu - 0.50)

    d_res = _resize_rgb(np.stack([denim_lum] * 3, axis=-1), sz, sz)[:, :, 0]
    ratio = (d_res / max(float(d_res.mean()), 1e-4) - 1.0) * (0.48 if mode == "exec_suit" else 0.34) + 1.0
    n1 = _fbm(sz, [3, 8, 16], seed=seed)

    img = np.zeros((sz, sz, 3), dtype=np.float32)
    if mode == "flannel":
        bx = _smoothstep(0.03, 0.045, np.abs(((uu * 6.0) % 1.0) - 0.5) * 0.14)
        by = _smoothstep(0.03, 0.045, np.abs(((vv * 6.0) % 1.0) - 0.5) * 0.14)
        tx = np.exp(-((((uu * 6.0) % 1.0 - 0.5) / 0.04) ** 2))
        ty = np.exp(-((((vv * 6.0) % 1.0 - 0.5) / 0.04) ** 2))
        rust = np.array([0.44, 0.16, 0.09], dtype=np.float32)
        char = np.array([0.11, 0.10, 0.11], dtype=np.float32)
        warm = np.array([0.55, 0.42, 0.28], dtype=np.float32)
        for c in range(3):
            bc = rust[c] * (1.0 - 0.55 * bx) * (1.0 - 0.55 * by) + char[c] * (0.45 * bx + 0.45 * by - 0.25 * bx * by)
            acc = np.maximum(tx, ty) * 0.40
            img[:, :, c] = (bc * (1.0 - acc) + warm[c] * acc) * (0.88 + 0.18 * n1)
    else:
        for c in range(3):
            img[:, :, c] = base_rgb[c] * ratio * (0.86 + 0.22 * n1)

    # Center button placket & chest pockets for work shirts
    if mode in ("workshirt_hivis", "flannel"):
        placket = _smoothstep(0.018, 0.014, adu)
        placket_edge = np.exp(-(((adu - 0.016) / 0.003) ** 2)) * 0.35
        img *= (1.0 - placket_edge[:, :, None])
        # Subtle buttons along front centerline
        for bv in (0.22, 0.38, 0.54, 0.70):
            btn = np.exp(-(((adu / 0.006) ** 2) + (((vv - bv) / 0.012) ** 2)))
            img *= (1.0 - btn[:, :, None] * 0.55)
        # Open collar V-neck exposing natural skin at very top front (matches ref_human_machinist!)
        if skin_rgb is not None:
            v_open = np.clip((vv - 0.76) / 0.22, 0.0, 1.0) * 0.068
            v_mask = _smoothstep(v_open + 0.008, v_open - 0.004, adu) * _smoothstep(0.76, 0.80, vv)
            for c in range(3):
                img[:, :, c] = img[:, :, c] * (1.0 - v_mask) + (skin_rgb[c] * (0.84 + 0.12 * vv)) * v_mask
            # Dark crisp collar shadow rim around V-opening
            v_rim = np.exp(-(((adu - v_open) / 0.006) ** 2)) * _smoothstep(0.76, 0.82, vv) * 0.38
            img *= (1.0 - v_rim[:, :, None])

    # Crisp Anti-Aliased Open Hi-Vis Safety Vest with Horizontal & Vertical Reflective Silver Bands!
    if mode in ("workshirt_hivis", "hoodie_hivis") and vest_rgb is not None:
        # Open front zip gap along center (adu > 0.042 in front, full coverage on sides & back!)
        vest_open = 0.044 + np.clip((vv - 0.72) / 0.28, 0.0, 1.0) * 0.036
        in_vest = _smoothstep(vest_open - 0.005, vest_open + 0.005, adu) * _smoothstep(0.05, 0.07, vv) * (1.0 - _smoothstep(0.92, 0.96, vv))
        # Black piping trim right along open vest edge & bottom hem
        edge_trim = (
            np.exp(-(((adu - vest_open) / 0.006) ** 2)) * _smoothstep(0.05, 0.08, vv)
            + np.exp(-(((vv - 0.06) / 0.008) ** 2)) * _smoothstep(vest_open, vest_open + 0.01, adu)
        )
        # Weathered dirt/crease shading on hi-vis yellow-lime fabric
        hv_pat = 0.82 + 0.28 * n1
        for c in range(3):
            img[:, :, c] = img[:, :, c] * (1.0 - in_vest) + (vest_rgb[c] * hv_pat) * in_vest

        # Dual crisp horizontal retroreflective silver bands + vertical shoulder stripes (matches ref_human_machinist!)
        h_band1 = _smoothstep(0.20, 0.212, vv) * (1.0 - _smoothstep(0.30, 0.312, vv))
        h_band2 = _smoothstep(0.42, 0.432, vv) * (1.0 - _smoothstep(0.52, 0.532, vv))
        v_band = _smoothstep(0.085, 0.095, adu) * (1.0 - _smoothstep(0.145, 0.155, adu)) * _smoothstep(0.48, 0.52, vv)
        stripe_m = np.clip((h_band1 + h_band2 + v_band) * in_vest, 0.0, 1.0)
        silver_col = np.array([0.74, 0.77, 0.80], dtype=np.float32) * (0.90 + 0.14 * n1)[:, :, None]
        for c in range(3):
            img[:, :, c] = img[:, :, c] * (1.0 - stripe_m) + silver_col[:, :, c] * stripe_m
        # Crisp dark piping border
        trim_m = np.clip(edge_trim, 0.0, 1.0)
        img = img * (1.0 - trim_m[:, :, None] * 0.82)

    # Crisp Zip Hoodie / Canvas Jacket recessed inner heather tee (ONLY inside upper open collar/placket V!)
    if mode == "hoodie_zip" and inner_rgb is not None:
        v_open = 0.036 + np.clip((vv - 0.72) / 0.24, 0.0, 1.0) * 0.032
        tee_v = _smoothstep(v_open + 0.008, v_open - 0.005, adu) * _smoothstep(0.68, 0.74, vv)
        rib = 0.94 + 0.06 * (np.sin(uu * 2.0 * math.pi * 64.0) * 0.5 + 0.5)
        for c in range(3):
            img[:, :, c] = img[:, :, c] * (1.0 - tee_v) + (inner_rgb[c] * rib * (0.86 + 0.14 * n1)) * tee_v
        collar_rib = np.exp(-(((vv - 0.89) / 0.016) ** 2)) * tee_v * 0.22
        img *= (1.0 - collar_rib[:, :, None])

    # Recessed 3D Collared Dress Shirt / Tailored Silk Blouse under separate 3D Suit Jacket Shell
    # Tightly bounded inside front V-opening (adu <= 0.072) so white shirt NEVER peeks out at jacket armholes!
    if mode == "exec_suit" and inner_rgb is not None:
        v_max_hw = 0.074
        v_half = 0.022 + np.clip((vv - 0.30) / 0.52, 0.0, 1.0) * (v_max_hw - 0.022)
        in_shirt = _smoothstep(v_half + 0.006, v_half - 0.005, adu) * _smoothstep(0.28, 0.34, vv) * (1.0 - _smoothstep(0.90, 0.96, vv))
        # Real CC0 Poly Haven stretch_poplin cotton weave + tailored front button placket seam (recessed behind 3D necktie / lapels)
        if poplin_lum is not None:
            p_res = _resize_rgb(np.stack([poplin_lum] * 3, axis=-1), sz, sz)[:, :, 0]
            poplin = 0.94 + 0.12 * (p_res / max(float(p_res.mean()), 1e-4) - 0.5)
        else:
            poplin = 0.96 + 0.04 * (np.sin(uu * 2.0 * math.pi * 90.0) * 0.5 + 0.5)
        for c in range(3):
            img[:, :, c] = img[:, :, c] * (1.0 - in_shirt) + (inner_rgb[c] * poplin * (0.90 + 0.08 * vv)) * in_shirt
        plack_edge = np.exp(-(((adu - 0.013) / 0.003) ** 2)) * in_shirt * 0.16
        img *= (1.0 - plack_edge[:, :, None])
        if tie_rgb is None:
            # Subtle pearl shirt buttons along center placket when open-collar
            for bv in (0.48, 0.62, 0.76):
                btn = np.exp(-(((adu / 0.0055) ** 2) + (((vv - bv) / 0.010) ** 2))) * in_shirt
                img *= (1.0 - btn[:, :, None] * 0.24)

    # Baked anatomical under-armpit, waist-hem, waistband bunching folds, chest pocket welt & lapel roll Cavity AO!
    armpit_ao = np.exp(-(((adu - 0.24) / 0.06) ** 2 + ((vv - 0.76) / 0.10) ** 2)) * 0.30
    hem_ao = _smoothstep(0.10, 0.0, vv) * 0.22
    collar_ao = _smoothstep(0.92, 1.0, vv) * 0.18
    if mode == "exec_suit":
        # Subtle organic tailored drape & lapel-edge cavity AO (zero regular sine stripes!)
        bx_t = (uu - 0.50) * 5.0
        by_t = (vv - 0.34) * 3.2
        br_t = np.sqrt(bx_t * bx_t + by_t * by_t) + 1e-4
        fold_trough = np.exp(-(((br_t - 0.55) / 0.42) ** 2)) * np.clip(n1 - 0.42, 0.0, 1.0) * 0.12
    else:
        # Subtle organic waistband bunching fold shadow + chest pocket welt seam shadow (zero periodic zebra stripes!)
        wb_env = _smoothstep(0.03, 0.10, vv) * (1.0 - _smoothstep(0.22, 0.34, vv))
        wb_line1 = np.exp(-(((vv - (0.09 + 0.025 * np.sin(uu * 2.0 * math.pi * 2.0 + seed))) / 0.016) ** 2))
        wb_line2 = np.exp(-(((vv - (0.17 + 0.022 * np.cos(uu * 2.0 * math.pi * 3.0 - seed))) / 0.018) ** 2))
        fold_trough = (wb_line1 * 0.13 + wb_line2 * 0.10) * wb_env
        pock_welt = np.exp(-(((vv - 0.66) / 0.008) ** 2)) * _smoothstep(0.055, 0.068, adu) * (1.0 - _smoothstep(0.145, 0.158, adu)) * 0.20
        fold_trough = fold_trough + pock_welt
    img *= (1.0 - np.clip(armpit_ao + hem_ao + collar_ao + fold_trough, 0.0, 0.52)[:, :, None])

    n_str = normal_strength_override if normal_strength_override is not None else (0.62 if mode != "exec_suit" else 0.68)
    return make_pbr_mat(
        f"mat_torso_{name}",
        albedo_img=_np_to_image(f"tex_torso_{name}", img, "sRGB"),
        normal_img=cloth_norm,
        orm_img=cloth_orm,
        specular=0.22,
        normal_strength=n_str,
    )


def build_materials(lps_tpl=None):
    mats = {}
    sz = 256
    y_idx, x_idx = np.mgrid[0:sz, 0:sz].astype(np.float32)

    skin_pore_plate = _load_rgb(os.path.join(PLATES_DIR, "human_skin_pores_macro.jpg"))
    iris_plate = _load_rgb(os.path.join(PLATES_DIR, "eye_iris_macro.jpg"))
    hair_sheet_plate = _load_rgb(os.path.join(PLATES_DIR, "hair_strands_sheet.jpg"))

    # Real CC0 Poly Haven 1K photographic fabric & leather texture sets!
    ph_wool_diff = _load_ph_rgb("poly_wool_herringbone", "poly_wool_herringbone_diff_1k.jpg", "sRGB")
    ph_wool_nrm = _load_ph_rgb("poly_wool_herringbone", "poly_wool_herringbone_nor_gl_1k.png", "Non-Color")
    ph_wool_arm = _load_ph_rgb("poly_wool_herringbone", "poly_wool_herringbone_arm_1k.jpg", "Non-Color")

    ph_denim_diff = _load_ph_rgb("denim_fabric_05", "denim_fabric_05_diff_1k.jpg", "sRGB")
    ph_denim_nrm = _load_ph_rgb("denim_fabric_05", "denim_fabric_05_nor_gl_1k.png", "Non-Color")
    ph_denim_arm = _load_ph_rgb("denim_fabric_05", "denim_fabric_05_arm_1k.jpg", "Non-Color")

    ph_poplin_diff = _load_ph_rgb("stretch_poplin", "stretch_poplin_diff_1k.jpg", "sRGB")
    ph_poplin_nrm = _load_ph_rgb("stretch_poplin", "stretch_poplin_nor_gl_1k.png", "Non-Color")
    ph_poplin_arm = _load_ph_rgb("stretch_poplin", "stretch_poplin_arm_1k.jpg", "Non-Color")

    ph_leather_diff = _crop_seamless_leather(_load_ph_rgb("fabric_leather_01", "fabric_leather_01_diff_1k.jpg", "sRGB"))
    ph_leather_nrm_raw = _crop_seamless_leather(_load_ph_rgb("fabric_leather_01", "fabric_leather_01_nor_gl_1k.png", "Non-Color"))
    ph_leather_arm = _crop_seamless_leather(_load_ph_rgb("fabric_leather_01", "fabric_leather_01_arm_1k.jpg", "Non-Color"))

    # --- ORGANIC SCULPTED DIRECTIONAL CLOTH-FOLD NORMAL + CC0 POLY HAVEN MICRO-WEAVE MAPS ---
    csz = 256
    cv_g, cu_g = np.meshgrid(np.linspace(0.0, 1.0, csz, dtype=np.float32), np.linspace(0.0, 1.0, csz, dtype=np.float32), indexing="ij")
    c_adu = np.abs(cu_g - 0.50)

    def pinched_crease(grid_v, v_center, width_v, amp, warp_field, u_mask=1.0):
        d = (grid_v - (v_center + warp_field)) / width_v
        return (-np.exp(-(d * d)) + 0.36 * np.exp(-((d - 1.35) ** 2)) + 0.36 * np.exp(-((d + 1.35) ** 2))) * amp * u_mask

    # 1. Real CC0 Poly Haven Dark Twill Denim (denim_fabric_05) for Worker Jeans & Heavy Workwear Trousers
    # Native 512px seamless weave sub-crop resized cleanly to 384px preserves crisp diagonal twill threads!
    dsz = 384
    denim_plate_384 = _resize_rgb(_seamless_subcrop(ph_denim_diff, 512, fade=24), dsz, dsz)
    denim_lum_384 = 0.299 * denim_plate_384[:, :, 0] + 0.587 * denim_plate_384[:, :, 1] + 0.114 * denim_plate_384[:, :, 2]
    denim_plate = _resize_rgb(denim_plate_384, csz, csz)
    denim_lum = 0.299 * denim_plate[:, :, 0] + 0.587 * denim_plate[:, :, 1] + 0.114 * denim_plate[:, :, 2]
    denim_nrm_384 = _resize_rgb(_seamless_subcrop(ph_denim_nrm, 512, fade=24), dsz, dsz)
    denim_nrm_ph = _resize_rgb(denim_nrm_384, csz, csz)
    denim_arm_ph = _resize_rgb(_seamless_subcrop(ph_denim_arm, 512, fade=24), csz, csz)
    fold_macro = _fbm(csz, [2, 5, 11], seed=101)
    fold_macro_384 = _fbm(dsz, [2, 5, 11], seed=101)
    warp_w = (_fbm(csz, [2, 4], seed=117) - 0.5) * 0.055
    pants_drape_nrm = _height_to_normal((fold_macro_384 - 0.5) * 0.30, 1.35)
    pants_norm = _np_to_image("tex_pants_weave_norm", _combine_normals(denim_nrm_384, pants_drape_nrm, wa=1.35, wb=0.80), "Non-Color", jpeg_quality=76)
    denim_rough = np.clip(0.74 + 0.24 * (denim_arm_ph[:, :, 1] - 0.5) + 0.08 * (1.0 - fold_macro), 0.68, 0.94)
    denim_orm = _make_orm_image("tex_denim_photo_orm", denim_rough)

    # 1b. Heavy Work Jacket / Flannel Cloth Fold Normal & ORM (denim_fabric_05 + localized elbow & waist creases, zero harsh corduroy ribs!)
    inner_u = np.exp(-(((cu_g - 0.50) / 0.28) ** 2))
    diag_tilt = (c_adu - 0.14) * 0.22
    w_elbow_creases = (
        pinched_crease(cv_g, 0.455 + diag_tilt, 0.024, 0.22, warp_w, inner_u)
        + pinched_crease(cv_g, 0.510 - diag_tilt * 0.6, 0.026, 0.25, warp_w * 0.8, inner_u)
        + pinched_crease(cv_g, 0.565 + diag_tilt * 0.5, 0.023, 0.19, -warp_w * 0.7, inner_u)
    )
    w_waist_creases = (
        pinched_crease(cv_g, 0.11, 0.026, 0.20, warp_w * 1.1)
        + pinched_crease(cv_g, 0.20, 0.029, 0.16, -warp_w * 0.9)
    )
    w_seam_groove = -np.exp(-(((c_adu - 0.018) / 0.005) ** 2)) * 0.12
    cloth_fold_h = (fold_macro - 0.5) * 0.28 + w_elbow_creases + w_waist_creases + w_seam_groove
    cloth_cavity_ao = np.clip(1.0 - np.clip(-(w_elbow_creases + w_waist_creases) * 0.24, 0.0, 0.09), 0.91, 1.02)
    cloth_norm = _np_to_image(
        "tex_cloth_photo_norm",
        _combine_normals(denim_nrm_ph, _height_to_normal(cloth_fold_h, 1.55), wa=0.82, wb=0.88),
        "Non-Color",
    )
    cloth_orm = _make_orm_image(
        "tex_cloth_photo_orm",
        np.clip(0.78 + 0.18 * (denim_arm_ph[:, :, 1] - 0.5) + 0.10 * (1.0 - fold_macro) + np.clip(-cloth_fold_h * 0.08, -0.04, 0.06), 0.70, 0.95),
    )

    # 1c. Smooth Fine Cotton Poplin & Soft Jersey (CC0 Poly Haven stretch_poplin -> executive dress shirts & smooth navy worker sleeves!)
    poplin_plate = _resize_rgb(ph_poplin_diff, csz, csz)
    poplin_lum = 0.299 * poplin_plate[:, :, 0] + 0.587 * poplin_plate[:, :, 1] + 0.114 * poplin_plate[:, :, 2]
    poplin_nrm_ph = _resize_rgb(ph_poplin_nrm, csz, csz)
    poplin_arm_ph = _resize_rgb(ph_poplin_arm, csz, csz)
    # Crisp fine cotton poplin normal & ORM for executive white/blue dress shirts & ivory blouse
    poplin_drape = _height_to_normal((fold_macro - 0.5) * 0.14, 0.85)
    poplin_norm = _np_to_image("tex_poplin_norm", _combine_normals(poplin_nrm_ph, poplin_drape, wa=0.95, wb=0.45), "Non-Color")
    poplin_rough = np.clip(0.68 + 0.22 * (poplin_arm_ph[:, :, 1] - 0.80) + 0.06 * (1.0 - fold_macro), 0.58, 0.82)
    poplin_orm = _make_orm_image("tex_poplin_orm", poplin_rough)
    blouse_orm = _make_orm_image("tex_blouse_ivory_orm", np.clip(0.42 + 0.14 * (poplin_arm_ph[:, :, 1] - 0.80), 0.34, 0.54))
    # Smooth soft cotton jersey/workshirt sleeve normal (stretch_poplin micro-weave + gentle elbow creases, ZERO vertical corduroy ribs!)
    j_elbow_creases = (
        pinched_crease(cv_g, 0.455 + diag_tilt, 0.028, 0.15, warp_w, inner_u)
        + pinched_crease(cv_g, 0.512 - diag_tilt * 0.6, 0.030, 0.17, warp_w * 0.8, inner_u)
        + pinched_crease(cv_g, 0.568 + diag_tilt * 0.5, 0.027, 0.12, -warp_w * 0.7, inner_u)
    )
    j_waist_creases = pinched_crease(cv_g, 0.13, 0.032, 0.12, warp_w * 0.9)
    jersey_fold_h = (fold_macro - 0.5) * 0.20 + j_elbow_creases + j_waist_creases
    jersey_cavity_ao = np.clip(1.0 - np.clip(-(j_elbow_creases + j_waist_creases) * 0.20, 0.0, 0.07), 0.93, 1.02)
    jersey_norm = _np_to_image(
        "tex_cotton_jersey_norm",
        _combine_normals(poplin_nrm_ph, _height_to_normal(jersey_fold_h, 1.15), wa=0.72, wb=0.78),
        "Non-Color",
    )
    jersey_orm = _make_orm_image(
        "tex_cotton_jersey_orm",
        np.clip(0.80 + 0.16 * (poplin_arm_ph[:, :, 1] - 0.80) + 0.08 * (1.0 - fold_macro), 0.72, 0.92),
    )

    # 2. Executive Worsted-Wool Herringbone Suit Jackets & Blazers (CC0 Poly Haven poly_wool_herringbone at native 512px -> razor-sharp 16x herringbone!)
    #    Combined cleanly with localized tailored inner-elbow compression creases, lapel roll & subtle shoulder-cap drape!
    wsz = 512
    wv_g, wu_g = np.meshgrid(np.linspace(0.0, 1.0, wsz, dtype=np.float32), np.linspace(0.0, 1.0, wsz, dtype=np.float32), indexing="ij")
    w_adu = np.abs(wu_g - 0.50)
    w_inner_u = np.exp(-(((wu_g - 0.50) / 0.28) ** 2))
    # Native-texel 512x512 seamless sub-tile of 1024px poly_wool_herringbone (~16 herringbone chevron periods across jacket circumference -> crisp 1:1 thread weave!)
    wool_plate = _seamless_subcrop(ph_wool_diff, wsz, fade=24)
    if wool_plate.shape[0] != wsz:
        wool_plate = _resize_rgb(wool_plate, wsz, wsz)
    wool_lum = 0.299 * wool_plate[:, :, 0] + 0.587 * wool_plate[:, :, 1] + 0.114 * wool_plate[:, :, 2]
    wool_nrm_ph = _seamless_subcrop(ph_wool_nrm, wsz, fade=24)
    if wool_nrm_ph.shape[0] != wsz:
        wool_nrm_ph = _resize_rgb(wool_nrm_ph, wsz, wsz)
    wool_arm_ph = _resize_rgb(_seamless_subcrop(ph_wool_arm, wsz, fade=24), 256, 256)
    wool_fold = _fbm(wsz, [2, 5, 10], seed=105)
    warp_s = (_fbm(wsz, [2, 4], seed=129) - 0.5) * 0.048
    s_el_diag = (w_adu - 0.12) * 0.26
    s_el_creases = (
        pinched_crease(wv_g, 0.445 + s_el_diag, 0.021, 0.25, warp_s, w_inner_u)
        + pinched_crease(wv_g, 0.502 - s_el_diag * 0.45, 0.023, 0.28, warp_s * 0.7, w_inner_u)
        + pinched_crease(wv_g, 0.558 + s_el_diag * 0.65, 0.020, 0.20, -warp_s * 0.8, w_inner_u)
    )
    s_sh_env = _smoothstep(0.86, 0.93, wv_g) * (1.0 - _smoothstep(0.97, 1.00, wv_g))
    s_sh_pucker = np.sin(wu_g * math.pi * 16.0 + warp_s * 16.0) * s_sh_env * 0.06
    lapel_u = 0.034 + np.clip((wv_g - 0.32) / 0.54, 0.0, 1.0) * 0.068
    s_lapel_roll = np.exp(-(((w_adu - lapel_u) / 0.011) ** 2)) * _smoothstep(0.30, 0.38, wv_g) * 0.20
    s_hem_fold = pinched_crease(wv_g, 0.16, 0.030, 0.13, warp_s * 0.9, w_inner_u)
    wool_fold_h = (wool_fold - 0.5) * 0.24 + s_el_creases + s_sh_pucker + s_lapel_roll + s_hem_fold
    wool_cavity_ao = np.clip(1.0 - np.clip(-(s_el_creases + s_hem_fold) * 0.22, 0.0, 0.09), 0.91, 1.02)
    wool_norm = _np_to_image(
        "tex_wool_norm",
        _combine_normals(wool_nrm_ph, _height_to_normal(wool_fold_h, 1.45), wa=1.55, wb=0.85),
        "Non-Color",
        jpeg_quality=76,
    )
    wool_fold_256 = _resize_rgb(np.stack([wool_fold] * 3, axis=-1), 256, 256)[:, :, 0]
    wool_rough = np.clip(
        0.74 + 0.34 * (wool_arm_ph[:, :, 1] - 0.62) + 0.08 * (1.0 - wool_fold_256),
        0.62, 0.88,
    )
    wool_orm = _make_orm_image("tex_wool_orm", wool_rough)

    # 3. Real CC0 Poly Haven Aged Full-Grain Leather (fabric_leather_01) for Worker Boots, Dress Oxfords & Belts!
    boot_plate = _resize_rgb(ph_leather_diff, 256, 256)
    boot_lum = 0.299 * boot_plate[:, :, 0] + 0.587 * boot_plate[:, :, 1] + 0.114 * boot_plate[:, :, 2]
    l_nrm_res = _resize_rgb(ph_leather_nrm_raw, 256, 256)
    # Re-center tangent XY mean to exact neutral (0.5, 0.5) and renormalize so leather grain never tilts shading!
    lnx = (l_nrm_res[:, :, 0] - float(l_nrm_res[:, :, 0].mean())) * 2.4
    lny = (l_nrm_res[:, :, 1] - float(l_nrm_res[:, :, 1].mean())) * 2.4
    lnz = np.ones_like(lnx)
    linv = 1.0 / np.sqrt(lnx * lnx + lny * lny + lnz * lnz + 1e-8)
    leather_nrm_clean = np.clip(np.stack([lnx * linv * 0.5 + 0.5, lny * linv * 0.5 + 0.5, lnz * linv * 0.5 + 0.5], axis=-1), 0.0, 1.0)
    leather_arm_res = _resize_rgb(ph_leather_arm, 256, 256)
    leather_norm = _np_to_image("tex_leather_norm", leather_nrm_clean, "Non-Color")
    leather_orm = _make_orm_image("tex_leather_orm", np.clip(0.46 + 0.42 * (leather_arm_res[:, :, 1] - 0.45), 0.38, 0.78))
    dress_leather_orm = _make_orm_image("tex_dress_leather_orm", np.clip(0.18 + 0.18 * (leather_arm_res[:, :, 1] - 0.45), 0.14, 0.34))

    # High-Frequency Body/Hand/Neck Skin Pore Normal (256x256, 2x2 tiled dermal pores!) & Realistic Skin Roughness Variation (0.42..0.58)
    bsz = 256
    b_tile = bsz // 2
    p_tile = _resize_rgb(skin_pore_plate, b_tile, b_tile)
    p_tile_l = 0.299 * p_tile[:, :, 0] + 0.587 * p_tile[:, :, 1] + 0.114 * p_tile[:, :, 2]
    pore_l = np.tile(p_tile_l, (2, 2))
    body_hf = (_fbm(bsz, [24, 56], seed=333) - 0.5) * 2.0
    body_h = (pore_l / max(float(pore_l.mean()), 1e-4) - 1.0) * 0.72 + body_hf * 0.28
    skin_norm = _np_to_image("tex_body_skin_norm", _height_to_normal(body_h, 2.25), "Non-Color")
    body_rough_var = _fbm(bsz, [4, 10], seed=339)
    skin_orm = _make_orm_image("tex_body_skin_orm", np.clip(0.46 + 0.14 * body_rough_var - body_h * 0.08, 0.38, 0.62))

    def tinted_plate_tex(name, base_lum, tint_rgb, seed, contrast=0.38, cavity_ao=None, out_size=256, jpeg_quality=76):
        h_s, w_s = base_lum.shape
        n1 = _fbm(h_s, [3, 7], seed=seed)
        ratio = (base_lum / max(float(base_lum.mean()), 1e-4) - 1.0) * contrast + 1.0
        img = np.zeros((h_s, w_s, 3), dtype=np.float32)
        for c in range(3):
            img[:, :, c] = tint_rgb[c] * ratio * (0.86 + 0.24 * n1)
        if cavity_ao is not None:
            img *= cavity_ao[:, :, None]
        if h_s != out_size:
            img = _resize_rgb(np.clip(img, 0.0, 1.0), out_size, out_size)
        return _np_to_image(name, np.clip(img, 0.0, 1.0), "sRGB", jpeg_quality=jpeg_quality)

    # ALL 8 COMPLETELY DISTINCT STUDIO PHOTOGRAMMETRY FACE ATLASES PROJECTED ONTO LASER-SCANNED HEAD UVs (ZERO CLONES!)
    # Measured exact portrait landmarks: v_eye (pupils), v_nose (nostril base), v_mouth (lip parting line), eye_dx!
    photo_landmarks = {
        "face_machinist": (os.path.join(PLATES_DIR, "face_atlas_hispanic_trade.jpg"), dict(
            v_neck_min=0.04, v_chin=0.145, v_mouth=0.315, v_nose=0.418, v_eye=0.559, v_hair=0.815, v_top=0.940,
            eye_dx=0.108, face_hw=0.255
        ), 501, "skin_hispanic", "standard", "tactile", 0.66),
        "face_machinist_young": (os.path.join(PLATES_DIR, "face_atlas_white_young_clean.jpg"), dict(
            v_neck_min=0.05, v_chin=0.195, v_mouth=0.329, v_nose=0.421, v_eye=0.562, v_hair=0.820, v_top=0.950,
            eye_dx=0.109, face_hw=0.240
        ), 507, "skin_fair_young", "smooth", "soft", 0.56),
        "face_mechanic": (os.path.join(PLATES_DIR, "face_atlas_black_exec.jpg"), dict(
            v_neck_min=0.05, v_chin=0.200, v_mouth=0.350, v_nose=0.456, v_eye=0.593, v_hair=0.825, v_top=0.935,
            eye_dx=0.110, face_hw=0.248
        ), 502, "skin_deep", "standard", "tactile", 0.64),
        "face_carpenter": (os.path.join(PLATES_DIR, "face_atlas_east_asian_eng.jpg"), dict(
            v_neck_min=0.04, v_chin=0.140, v_mouth=0.288, v_nose=0.390, v_eye=0.553, v_hair=0.805, v_top=0.945,
            eye_dx=0.106, face_hw=0.262
        ), 503, "skin_east_asian", "smooth", "soft", 0.56),
        "face_packer": (os.path.join(PLATES_DIR, "front_face_uv_atlas_male.jpg"), dict(
            v_neck_min=0.20, v_chin=0.285, v_mouth=0.418, v_nose=0.496, v_eye=0.612, v_hair=0.820, v_top=0.920,
            eye_dx=0.088, face_hw=0.215
        ), 504, "skin_rugged", "weathered", "tactile", 0.72),
        "face_exec_m": (os.path.join(PLATES_DIR, "face_atlas_white_older_weathered.jpg"), dict(
            v_neck_min=0.04, v_chin=0.125, v_mouth=0.299, v_nose=0.402, v_eye=0.539, v_hair=0.810, v_top=0.950,
            eye_dx=0.109, face_hw=0.265
        ), 505, "skin_veteran", "weathered", "tactile", 0.76),
        "face_exec_m2": (os.path.join(PLATES_DIR, "face_atlas_white_auburn_slim.jpg"), dict(
            v_neck_min=0.04, v_chin=0.175, v_mouth=0.323, v_nose=0.416, v_eye=0.567, v_hair=0.810, v_top=0.945,
            eye_dx=0.101, face_hw=0.242
        ), 508, "skin_auburn", "standard", "tactile", 0.66),
        "face_exec_f": (os.path.join(PLATES_DIR, "face_atlas_female_exec.jpg"), dict(
            v_neck_min=0.05, v_chin=0.195, v_mouth=0.335, v_nose=0.429, v_eye=0.565, v_hair=0.815, v_top=0.945,
            eye_dx=0.104, face_hw=0.240
        ), 506, "skin_exec_f", "smooth", "soft", 0.55),
    }
    sampled_skins = {}
    if lps_tpl is not None:
        lps_norms, lps_orms = build_lps_shared_skin_maps(LPS_NORMAL_JPG, lps_tpl["xyz_map"], skin_pore_plate)
        for fkey, (fpath, lm, sd, skin_key, norm_tier, orm_tier, n_str) in photo_landmarks.items():
            f_alb, sk_rgb, _hr_rgb = build_lps_photo_face_albedo(fkey, fpath, lm, lps_tpl["xyz_map"], skin_pore_plate, sd, size=576)
            mats[fkey] = make_pbr_mat(
                f"mat_{fkey}",
                albedo_img=f_alb,
                normal_img=lps_norms[norm_tier],
                orm_img=lps_orms[orm_tier],
                specular=0.40,
                normal_strength=n_str,
            )
            sampled_skins[skin_key] = sk_rgb
    else:
        for fkey, (fpath, lm, sd, skin_key, _nt, _ot, _ns) in photo_landmarks.items():
            f_alb, f_norm, f_orm, sk_rgb, _hr_rgb = build_photo_face_maps(fkey, fpath, lm, skin_pore_plate, sd, size=576, norm_size=416)
            mats[fkey] = make_pbr_mat(f"mat_{fkey}", albedo_img=f_alb, normal_img=f_norm, orm_img=f_orm, specular=0.42, normal_strength=0.88)
            sampled_skins[skin_key] = sk_rgb

    def body_skin_mat(name, base_rgb, seed):
        ratio = pore_l / max(float(pore_l.mean()), 1e-4)
        sn = _fbm(sz, [4, 10], seed=seed)
        img = np.zeros((sz, sz, 3), dtype=np.float32)
        for c in range(3):
            img[:, :, c] = base_rgb[c] * (0.88 + 0.14 * ratio + 0.06 * (sn - 0.5))
        return make_pbr_mat(name, albedo_img=_np_to_image("tex_" + name, img, "sRGB"), normal_img=skin_norm, orm_img=skin_orm, specular=0.36, normal_strength=0.68)

    for sk_key, sk_rgb in sampled_skins.items():
        mats[sk_key] = body_skin_mat("mat_" + sk_key, sk_rgb, 301 + len(mats))

    # Torso Garment Atlases (Machinist & Packer use smooth fine cotton jersey weave; Execs use poly_wool_herringbone + stretch_poplin!)
    mats["torso_machinist"] = build_torso_garment_atlas(
        "machinist", poplin_lum, "workshirt_hivis", (0.13, 0.17, 0.24), jersey_norm, jersey_orm, 201,
        skin_rgb=sampled_skins["skin_hispanic"], vest_rgb=None, normal_strength_override=0.46
    )
    mats["torso_machinist_young"] = build_torso_garment_atlas(
        "machinist_young", denim_lum, "hoodie_zip", (0.20, 0.24, 0.18), cloth_norm, cloth_orm, 215,
        inner_rgb=(0.56, 0.58, 0.60)
    )
    mats["torso_mechanic"] = build_torso_garment_atlas(
        "mechanic", poplin_lum, "hoodie_zip", (0.25, 0.28, 0.32), jersey_norm, jersey_orm, 204,
        inner_rgb=(0.62, 0.64, 0.68), normal_strength_override=0.48
    )
    mats["torso_carpenter"] = build_torso_garment_atlas(
        "carpenter", denim_lum, "flannel", (0.44, 0.16, 0.09), cloth_norm, cloth_orm, 207,
        skin_rgb=sampled_skins["skin_east_asian"]
    )
    mats["torso_packer"] = build_torso_garment_atlas(
        "packer", poplin_lum, "hoodie_zip", (0.12, 0.17, 0.26), jersey_norm, jersey_orm, 211,
        inner_rgb=(0.42, 0.44, 0.48), normal_strength_override=0.46
    )
    mats["torso_exec_m"] = build_torso_garment_atlas(
        "exec_m", wool_lum, "exec_suit", (0.14, 0.15, 0.17), wool_norm, wool_orm, 221,
        inner_rgb=(0.90, 0.91, 0.93), tie_rgb=(0.13, 0.22, 0.38), poplin_lum=poplin_lum
    )
    mats["torso_exec_m2"] = build_torso_garment_atlas(
        "exec_m2", wool_lum, "exec_suit", (0.18, 0.20, 0.23), wool_norm, wool_orm, 224,
        inner_rgb=(0.74, 0.82, 0.91), tie_rgb=None, poplin_lum=poplin_lum
    )
    mats["torso_exec_f"] = build_torso_garment_atlas(
        "exec_f", wool_lum, "exec_suit", (0.09, 0.12, 0.21), wool_norm, wool_orm, 222,
        inner_rgb=(0.88, 0.84, 0.78), tie_rgb=None, poplin_lum=poplin_lum
    )

    # Separate 3D Draped Hi-Vis Safety Vest Material with Organic Waistband Bunching Folds, Pocket Welt Stitching,
    # Heavy Twill Weave, Reflective Tape Edge Seams & Subtle Cavity AO!
    v_sz = 256
    vu, vv = np.meshgrid(np.linspace(0.0, 1.0, v_sz, dtype=np.float32), np.linspace(0.0, 1.0, v_sz, dtype=np.float32))
    v_adu = np.abs(vu - 0.50)
    vn = _fbm(v_sz, [3, 8, 16], seed=291)
    v_warp = (_fbm(v_sz, [2, 4], seed=297) - 0.5) * 0.045
    v_twill = np.sin((vu * 56.0 + vv * 66.0) * math.pi) * 0.048
    # 2 natural horizontal waistband bunching creases (organic, zero periodic stripes!)
    v_wb_folds = (
        (-np.exp(-(((vv - (0.10 + v_warp)) / 0.022) ** 2)) + 0.35 * np.exp(-(((vv - (0.13 + v_warp)) / 0.022) ** 2))) * 0.26
        + (-np.exp(-(((vv - (0.19 - v_warp * 0.8)) / 0.024) ** 2)) + 0.35 * np.exp(-(((vv - (0.22 - v_warp * 0.8)) / 0.024) ** 2))) * 0.20
    )
    # Reflective 3M tape stitched edge seam grooves at both horizontal bands & vertical shoulder strips
    v_tape_seams = (
        np.exp(-(((vv - 0.186) / 0.005) ** 2)) + np.exp(-(((vv - 0.274) / 0.005) ** 2))
        + np.exp(-(((vv - 0.426) / 0.005) ** 2)) + np.exp(-(((vv - 0.514) / 0.005) ** 2))
        + np.exp(-(((v_adu - 0.085) / 0.005) ** 2)) * _smoothstep(0.48, 0.54, vv)
        + np.exp(-(((v_adu - 0.145) / 0.005) ** 2)) * _smoothstep(0.48, 0.54, vv)
    ) * 0.26
    # Pocket welt stitching seams (chest ID pocket & lower dual utility pockets)
    v_pock_seams = (
        np.exp(-(((vv - 0.30) / 0.006) ** 2)) * _smoothstep(0.06, 0.07, v_adu) * (1.0 - _smoothstep(0.14, 0.15, v_adu))
        + np.exp(-(((vv - 0.66) / 0.006) ** 2)) * _smoothstep(0.05, 0.06, v_adu) * (1.0 - _smoothstep(0.12, 0.13, v_adu))
    ) * 0.28
    v_zip_pucker = np.sin(vv * 48.0) * np.exp(-(((v_adu - 0.056) / 0.012) ** 2)) * 0.11
    v_height = (vn - 0.5) * 0.34 + v_twill + v_wb_folds + v_zip_pucker - v_tape_seams - v_pock_seams
    v_cavity_ao = np.clip(1.0 - np.clip(-v_height * 0.26, 0.0, 0.15), 0.85, 1.03)
    vest_norm = _np_to_image("tex_hivis_vest_norm", _height_to_normal(v_height, 1.95), "Non-Color")

    v_img = np.zeros((v_sz, v_sz, 3), dtype=np.float32)
    v_rough = np.clip(0.76 + 0.14 * (1.0 - vn) + np.clip(-v_height * 0.12, -0.05, 0.08), 0.66, 0.94)
    for c, vc in enumerate((0.64, 0.78, 0.10)):
        v_img[:, :, c] = np.clip(vc * (0.86 + 0.20 * vn) * v_cavity_ao, 0.0, 1.0)
    # Clean hi-vis ANSI yellow-lime fabric (real 3D raised 3M silver reflective strips & 3D pockets sit cleanly outside!)
    piping = np.clip(_smoothstep(0.035, 0.008, vv) + _smoothstep(0.955, 0.992, vv), 0.0, 1.0)
    v_img *= (1.0 - piping[:, :, None] * 0.85)
    mats["hivis_vest_3d"] = make_pbr_mat(
        "mat_hivis_vest_3d",
        albedo_img=_np_to_image("tex_hivis_vest_3d", v_img, "sRGB"),
        normal_img=vest_norm,
        orm_img=_make_orm_image("tex_hivis_vest_orm", v_rough),
        specular=0.36,
        normal_strength=0.72,
        double_sided=True,
    )
    mats["vest_piping"] = make_pbr_mat("mat_vest_piping", albedo_rgb=(0.06, 0.07, 0.08), roughness=0.82, specular=0.18)

    # Matching Sleeve & Trouser Materials (machinist & packer use smooth stretch_poplin cotton jersey; trousers use denim_fabric_05 twill!)
    mats["shirt_dickies"] = make_pbr_mat("mat_shirt_dickies", albedo_img=tinted_plate_tex("tex_shirt_navy_work", poplin_lum, (0.13, 0.17, 0.24), 201, 0.30, cavity_ao=jersey_cavity_ao), normal_img=jersey_norm, orm_img=jersey_orm, specular=0.20, normal_strength=0.46)
    mats["jacket_olive"] = make_pbr_mat("mat_jacket_olive", albedo_img=tinted_plate_tex("tex_jacket_olive", denim_lum, (0.20, 0.24, 0.18), 215, 0.42, cavity_ao=cloth_cavity_ao), normal_img=cloth_norm, orm_img=cloth_orm, specular=0.20, normal_strength=0.60)
    mats["denim_indigo"] = make_pbr_mat("mat_denim_indigo", albedo_img=tinted_plate_tex("tex_denim_photo", denim_lum_384, (0.13, 0.20, 0.30), 202, 0.82, out_size=384, jpeg_quality=74), normal_img=pants_norm, orm_img=denim_orm, specular=0.20, normal_strength=0.72)
    mats["hoodie_charcoal"] = make_pbr_mat("mat_hoodie_charcoal", albedo_img=tinted_plate_tex("tex_hoodie_char", poplin_lum, (0.25, 0.28, 0.32), 204, 0.28, cavity_ao=jersey_cavity_ao), normal_img=jersey_norm, orm_img=jersey_orm, specular=0.18, normal_strength=0.48)
    mats["pants_mechanic"] = make_pbr_mat("mat_pants_mechanic", albedo_img=tinted_plate_tex("tex_pants_mech", denim_lum, (0.09, 0.10, 0.12), 206, 0.42), normal_img=pants_norm, orm_img=denim_orm, specular=0.20, normal_strength=0.58)
    mats["hoodie_navy"] = make_pbr_mat("mat_hoodie_navy", albedo_img=tinted_plate_tex("tex_hoodie_navy", poplin_lum, (0.12, 0.17, 0.26), 211, 0.28, cavity_ao=jersey_cavity_ao), normal_img=jersey_norm, orm_img=jersey_orm, specular=0.16, normal_strength=0.46)
    mats["cargo_dark"] = make_pbr_mat("mat_cargo_dark", albedo_img=tinted_plate_tex("tex_cargo_dark", denim_lum, (0.15, 0.16, 0.16), 212, 0.40), normal_img=pants_norm, orm_img=denim_orm, specular=0.18, normal_strength=0.58)
    mats["canvas_duck"] = make_pbr_mat("mat_canvas_duck", albedo_img=tinted_plate_tex("tex_canvas_duck", denim_lum, (0.42, 0.32, 0.20), 208, 0.42), normal_img=pants_norm, orm_img=denim_orm, specular=0.18, normal_strength=0.58)

    # Flannel sleeve material
    plaid = np.zeros((sz, sz, 3), dtype=np.float32)
    bx = _smoothstep(13.0, 17.0, np.abs((x_idx % 64) - 32.0))
    by = _smoothstep(13.0, 17.0, np.abs((y_idx % 64) - 32.0))
    tx = np.exp(-((((x_idx % 64) - 32.0) / 2.2) ** 2))
    ty = np.exp(-((((y_idx % 64) - 32.0) / 2.2) ** 2))
    fl_n = _fbm(sz, [3, 8], seed=207)
    fl_ao = _resize_rgb(np.stack([cloth_cavity_ao] * 3, axis=-1), sz, sz)[:, :, 0]
    for c, (rc, cc, wc) in enumerate(((0.44, 0.11, 0.55), (0.16, 0.10, 0.42), (0.09, 0.11, 0.28))):
        bc = rc * (1.0 - 0.55 * bx) * (1.0 - 0.55 * by) + cc * (0.45 * bx + 0.45 * by - 0.25 * bx * by)
        acc = np.maximum(tx, ty) * 0.40
        plaid[:, :, c] = np.clip((bc * (1.0 - acc) + wc * acc) * (0.88 + 0.18 * fl_n) * fl_ao, 0.0, 1.0)
    mats["flannel_rust"] = make_pbr_mat("mat_flannel_rust", albedo_img=_np_to_image("tex_flannel_rust", plaid, "sRGB"), normal_img=cloth_norm, orm_img=cloth_orm, specular=0.16, normal_strength=0.64)

    # Real CC0 Poly Haven Worsted-Wool Herringbone Suit Jackets, Lapels, Sleeves & Trousers + Stretch Poplin Shirts/Blouses!
    mats["suit_charcoal"] = make_pbr_mat("mat_suit_charcoal", albedo_img=tinted_plate_tex("tex_suit_charcoal", wool_lum, (0.14, 0.15, 0.17), 221, 0.92, cavity_ao=wool_cavity_ao, out_size=512, jpeg_quality=74), normal_img=wool_norm, orm_img=wool_orm, specular=0.24, normal_strength=0.92)
    mats["suit_slate"] = make_pbr_mat("mat_suit_slate", albedo_img=tinted_plate_tex("tex_suit_slate", wool_lum, (0.18, 0.20, 0.23), 224, 0.92, cavity_ao=wool_cavity_ao, out_size=512, jpeg_quality=74), normal_img=wool_norm, orm_img=wool_orm, specular=0.24, normal_strength=0.92)
    mats["suit_navy"] = make_pbr_mat("mat_suit_navy", albedo_img=tinted_plate_tex("tex_suit_navy", wool_lum, (0.09, 0.12, 0.21), 222, 0.92, cavity_ao=wool_cavity_ao, out_size=512, jpeg_quality=74), normal_img=wool_norm, orm_img=wool_orm, specular=0.25, normal_strength=0.92)
    mats["shirt_crisp_white"] = make_pbr_mat("mat_shirt_crisp_white", albedo_rgb=(0.90, 0.91, 0.93), normal_img=poplin_norm, orm_img=poplin_orm, specular=0.24, normal_strength=0.34)
    mats["shirt_light_blue"] = make_pbr_mat("mat_shirt_light_blue", albedo_rgb=(0.74, 0.82, 0.91), normal_img=poplin_norm, orm_img=poplin_orm, specular=0.24, normal_strength=0.34)
    mats["blouse_ivory"] = make_pbr_mat("mat_blouse_ivory", albedo_rgb=(0.88, 0.84, 0.78), normal_img=poplin_norm, orm_img=blouse_orm, specular=0.38, normal_strength=0.28)
    mats["cap_canvas"] = make_pbr_mat("mat_cap_canvas", albedo_img=tinted_plate_tex("tex_cap_canvas", denim_lum, (0.20, 0.21, 0.19), 233, 0.45), normal_img=pants_norm, orm_img=denim_orm, specular=0.18, normal_strength=0.45)
    mats["glasses_frame"] = make_pbr_mat("mat_glasses_frame", albedo_rgb=(0.07, 0.07, 0.08), roughness=0.26, metallic=0.35, specular=0.55)
    mats["glasses_lens"] = make_pbr_mat("mat_glasses_lens", albedo_rgb=(0.82, 0.88, 0.94), roughness=0.05, metallic=0.10, specular=0.95, clearcoat=1.0)

    mats["leather_apron"] = make_pbr_mat("mat_leather_apron", albedo_img=tinted_plate_tex("tex_leather_apron", boot_lum, (0.24, 0.14, 0.08), 203, 0.35), normal_img=leather_norm, orm_img=leather_orm, specular=0.34, normal_strength=0.52)
    mats["leather_tan"] = make_pbr_mat("mat_leather_tan", albedo_img=tinted_plate_tex("tex_leather_tan", boot_lum, (0.42, 0.26, 0.14), 209, 0.35), normal_img=leather_norm, orm_img=leather_orm, specular=0.30, normal_strength=0.50)
    mats["dress_shoe_black"] = make_pbr_mat("mat_dress_shoe_black", albedo_rgb=(0.08, 0.05, 0.04), normal_img=leather_norm, orm_img=dress_leather_orm, specular=0.65, clearcoat=0.45, normal_strength=0.18)
    mats["gold_accent"] = make_pbr_mat("mat_gold_metal", albedo_rgb=(0.82, 0.65, 0.28), roughness=0.24, metallic=0.92, specular=0.72)

    # Real Macro Wet Corneal Eyes: recessed fibrous iris (roughness 0.25) + wet sclera (0.11) + glossy protruding cornea dome!
    e_sz = 256
    e_lin = np.linspace(-1.0, 1.0, e_sz, dtype=np.float32)
    exx, eyy = np.meshgrid(e_lin, e_lin)
    er = np.sqrt(exx * exx + eyy * eyy)
    eang = np.arctan2(eyy, exx)
    iris_m = 1.0 - _smoothstep(0.39, 0.44, er)
    iris_fib = (0.5 + 0.5 * np.sin(eang * 44.0 + er * 18.0)) * iris_m * _smoothstep(0.14, 0.22, er)
    eye_norm = _np_to_image("tex_eye_iris_norm", _height_to_normal(iris_fib * 0.45, strength=1.4), "Non-Color")
    eye_rough = 0.11 * (1.0 - iris_m) + 0.25 * iris_m
    eye_orm = _make_orm_image("tex_eye_iris_orm", eye_rough)

    mats["eye_brown"] = build_iris_plate_mat("brown", iris_plate, (0.72, 0.42, 0.22), 0.78, eye_norm=eye_norm, eye_orm=eye_orm)
    mats["eye_espresso"] = build_iris_plate_mat("espresso", iris_plate, (0.52, 0.31, 0.18), 0.68, eye_norm=eye_norm, eye_orm=eye_orm)
    mats["eye_hazel"] = build_iris_plate_mat("hazel", iris_plate, (0.74, 0.58, 0.30), 0.80, eye_norm=eye_norm, eye_orm=eye_orm)
    mats["eye_blue"] = build_iris_plate_mat("blue", iris_plate, (0.42, 0.64, 0.86), 0.90, eye_norm=eye_norm, eye_orm=eye_orm)
    mats["eye_green"] = build_iris_plate_mat("green", iris_plate, (0.42, 0.64, 0.42), 0.82, eye_norm=eye_norm, eye_orm=eye_orm)
    mats["eye_cornea"] = build_cornea_mat()

    # Sculpted 3D Silk Neckties (diagonal woven rep-stripe silk twill with satin sheen!)
    t_sz = 256
    ty_g, tx_g = np.mgrid[0:t_sz, 0:t_sz].astype(np.float32)
    tu_g, tv_g = tx_g / t_sz, ty_g / t_sz
    rep_rib = 0.5 + 0.5 * np.sin((tu_g * 52.0 + tv_g * 36.0) * math.pi)
    tie_norm = _np_to_image("tex_silk_tie_norm", _height_to_normal(rep_rib * 0.35, strength=1.1), "Non-Color")
    tie_orm = _make_orm_image("tex_silk_tie_orm", 0.35 + 0.12 * (1.0 - rep_rib))

    def make_silk_tie_mat(key, base_col, stripe_col):
        stripe = _smoothstep(0.68, 0.76, np.sin((tu_g * 7.0 + tv_g * 12.0) * math.pi) * 0.5 + 0.5)
        t_img = np.zeros((t_sz, t_sz, 3), dtype=np.float32)
        for c in range(3):
            t_img[:, :, c] = (base_col[c] * (1.0 - stripe * 0.65) + stripe_col[c] * (stripe * 0.65)) * (0.88 + 0.22 * rep_rib)
        return make_pbr_mat(
            f"mat_{key}",
            albedo_img=_np_to_image(f"tex_{key}", t_img, "sRGB"),
            normal_img=tie_norm,
            orm_img=tie_orm,
            specular=0.58,
            normal_strength=0.35,
        )

    mats["silk_tie_navy"] = make_silk_tie_mat("silk_tie_navy", (0.075, 0.135, 0.275), (0.34, 0.42, 0.56))
    mats["silk_tie_burgundy"] = make_silk_tie_mat("silk_tie_burgundy", (0.28, 0.065, 0.095), (0.48, 0.38, 0.34))
    mats["pocket_square_linen"] = make_pbr_mat("mat_pocket_square_linen", albedo_rgb=(0.92, 0.92, 0.93), normal_img=poplin_norm, roughness=0.78, specular=0.20, normal_strength=0.22)
    mats["reflective_3m"] = make_pbr_mat("mat_reflective_3m", albedo_rgb=(0.82, 0.85, 0.88), normal_img=cloth_norm, roughness=0.20, metallic=0.45, specular=0.88, normal_strength=0.22)
    mats["zipper_brass"] = make_pbr_mat("mat_zipper_brass", albedo_rgb=(0.64, 0.50, 0.26), roughness=0.30, metallic=0.88, specular=0.72)
    mats["hoodie_rib_charcoal"] = make_pbr_mat("mat_hoodie_rib_charcoal", albedo_rgb=(0.18, 0.20, 0.23), normal_img=jersey_norm, roughness=0.84, specular=0.16, normal_strength=0.42)
    mats["hoodie_rib_navy"] = make_pbr_mat("mat_hoodie_rib_navy", albedo_rgb=(0.09, 0.13, 0.20), normal_img=jersey_norm, roughness=0.84, specular=0.16, normal_strength=0.42)

    # High-Density 512x512 Multi-Strand Hair Materials: base under-cap + primary 'hair_strand' ribbons + flyaway cards!
    mats.update(build_hair_card_materials(hair_sheet_plate))

    # Gloves, Photographic Oiled Leather Boots & Tools
    mats["glove_nitrile"] = make_pbr_mat("mat_glove_nitrile", albedo_rgb=(0.11, 0.31, 0.54), orm_img=_make_orm_image("tex_nitrile_orm", np.full((sz, sz), 0.44, dtype=np.float32)), specular=0.42)
    mats["glove_leather"] = make_pbr_mat("mat_glove_leather", albedo_img=tinted_plate_tex("tex_glove_leather", boot_lum, (0.45, 0.31, 0.17), 241, 0.30), normal_img=leather_norm, orm_img=leather_orm, specular=0.28, normal_strength=0.46)
    mats["boot_brown"] = make_pbr_mat("mat_boot_brown", albedo_img=_np_to_image("tex_boot_brown_photo", boot_plate, "sRGB"), normal_img=leather_norm, orm_img=leather_orm, specular=0.28, normal_strength=0.58)
    mats["boot_black"] = make_pbr_mat("mat_boot_black", albedo_img=tinted_plate_tex("tex_boot_black_photo", boot_lum, (0.09, 0.09, 0.10), 242, 0.32), normal_img=leather_norm, orm_img=leather_orm, specular=0.36, normal_strength=0.48)
    mats["rubber_sole"] = make_pbr_mat("mat_rubber_sole", albedo_rgb=(0.07, 0.07, 0.07), roughness=0.88, specular=0.16)
    mats["horn_button"] = make_pbr_mat("mat_horn_button", albedo_rgb=(0.065, 0.058, 0.052), roughness=0.50, metallic=0.0, specular=0.22)
    mats["steel_tool"] = make_pbr_mat("mat_steel_tool", albedo_rgb=(0.58, 0.62, 0.66), roughness=0.26, metallic=0.90)
    mats["dark_metal"] = make_pbr_mat("mat_dark_metal", albedo_rgb=(0.16, 0.18, 0.21), roughness=0.38, metallic=0.82)
    mats["brass_buckle"] = make_pbr_mat("mat_brass_buckle", albedo_rgb=(0.70, 0.52, 0.22), roughness=0.28, metallic=0.90)
    mats["tool_red"] = make_pbr_mat("mat_tool_red", albedo_rgb=(0.48, 0.14, 0.12), roughness=0.46, metallic=0.08)
    mats["tool_amber"] = make_pbr_mat("mat_tool_amber", albedo_rgb=(0.64, 0.42, 0.12), roughness=0.48, metallic=0.06)
    mats["tape_tan"] = make_pbr_mat("mat_tape_tan", albedo_rgb=(0.56, 0.44, 0.26), roughness=0.52, metallic=0.04)

    # Prop pack materials
    hdpe_n = _fbm(sz, [6, 16, 36], seed=401)
    hdpe_img = np.zeros((sz, sz, 3), dtype=np.float32)
    for c, base_v in enumerate((0.40, 0.43, 0.46)):
        hdpe_img[:, :, c] = base_v * (0.92 + 0.16 * hdpe_n)
    mats["table_hdpe"] = make_pbr_mat("mat_table_hdpe", albedo_img=_np_to_image("tex_table_hdpe", hdpe_img, "sRGB"), normal_img=_np_to_image("tex_hdpe_norm", _height_to_normal(hdpe_n, 0.9), "Non-Color"), roughness=0.74, specular=0.22, normal_strength=0.22)
    mats["esd_mat"] = make_pbr_mat("mat_esd_mat", albedo_rgb=(0.12, 0.15, 0.19), roughness=0.86, specular=0.16)
    mats["bin_blue"] = make_pbr_mat("mat_bin_blue", albedo_rgb=(0.12, 0.26, 0.44), roughness=0.58, specular=0.26)
    mats["bin_label"] = make_pbr_mat("mat_bin_label", albedo_rgb=(0.66, 0.64, 0.58), roughness=0.82, specular=0.15)
    return mats


# ---------------------------------------------------------------------------
# Mesh Building Helpers
# ---------------------------------------------------------------------------
def compute_vertex_normals(verts, faces):
    normals = np.zeros_like(verts)
    for f in faces:
        if len(f) < 3:
            continue
        p0, p1, p2 = verts[f[0]], verts[f[1]], verts[f[2]]
        n = np.cross(p1 - p0, p2 - p0)
        for vi in f:
            normals[vi] += n
    lens = np.linalg.norm(normals, axis=1, keepdims=True) + 1e-8
    return normals / lens


def add_indexed_submesh(bm, verts_local, faces_list, mat_idx, uv_fn):
    uv_layer = bm.loops.layers.uv.verify()
    used = sorted({vi for f in faces_list for vi in f})
    vmap = {vi: bm.verts.new(g2b(*verts_local[vi])) for vi in used}
    added = []
    for f in faces_list:
        try:
            bf = bm.faces.new([vmap[vi] for vi in f])
            bf.material_index = mat_idx
            bf.smooth = True
            for lp, vi in zip(bf.loops, f):
                lp[uv_layer].uv = uv_fn(verts_local[vi], vi)
            added.append(bf)
        except ValueError:
            pass
    return added


def bm_add_loft(bm, rings, mat_idx=0, cap_start=True, cap_end=True, uv_u_scale=1.0, uv_v_scale=1.0):
    uv_layer = bm.loops.layers.uv.verify()
    n_rings = len(rings)
    n_seg = len(rings[0])
    v_rings = [[bm.verts.new(g2b(p[0], p[1], p[2])) for p in ring] for ring in rings]
    for r_idx in range(n_rings - 1):
        r0, r1 = v_rings[r_idx], v_rings[r_idx + 1]
        v0 = (r_idx / max(1, n_rings - 1)) * uv_v_scale
        v1 = ((r_idx + 1) / max(1, n_rings - 1)) * uv_v_scale
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            u0 = (s / n_seg) * uv_u_scale
            u1 = ((s + 1) / n_seg) * uv_u_scale
            try:
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.material_index = mat_idx
                f.smooth = True
                f.loops[0][uv_layer].uv = (u0, v0)
                f.loops[1][uv_layer].uv = (u1, v0)
                f.loops[2][uv_layer].uv = (u1, v1)
                f.loops[3][uv_layer].uv = (u0, v1)
            except ValueError:
                pass
    if cap_start and n_seg >= 3:
        vc = bm.verts.new(sum((v.co for v in v_rings[0]), Vector((0, 0, 0))) / n_seg)
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            try:
                f = bm.faces.new((vc, v_rings[0][sn], v_rings[0][s]))
                f.material_index = mat_idx
                f.smooth = True
            except ValueError:
                pass
    if cap_end and n_seg >= 3:
        vc = bm.verts.new(sum((v.co for v in v_rings[-1]), Vector((0, 0, 0))) / n_seg)
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            try:
                f = bm.faces.new((vc, v_rings[-1][s], v_rings[-1][sn]))
                f.material_index = mat_idx
                f.smooth = True
            except ValueError:
                pass


def ellipse_ring(cx, cy, cz, rx, rz, segs=16, rot_y=0.0, rot_x=0.0):
    pts = []
    cy_r, sy_r = math.cos(rot_y), math.sin(rot_y)
    cx_r, sx_r = math.cos(rot_x), math.sin(rot_x)
    for i in range(segs):
        th = 2.0 * math.pi * i / segs
        lx = rx * math.cos(th)
        lz = rz * math.sin(th)
        y1 = -lz * sx_r
        z1 = lz * cx_r
        x2 = lx * cy_r + z1 * sy_r
        z2 = -lx * sy_r + z1 * cy_r
        pts.append((cx + x2, cy + y1, cz + z2))
    return pts


def bm_box_g(bm, center_g, size_g, rot_euler_g=(0.0, 0.0, 0.0), mat_idx=0, bevel=0.0):
    prev_faces = set(bm.faces)
    ret = bmesh.ops.create_cube(bm, size=1.0)
    verts = ret["verts"]
    sx, sy, sz = size_g
    m_scale = Matrix.Diagonal((sx, sz, sy, 1.0))
    ex, ey, ez = rot_euler_g
    m_rot = Euler((ex, -ez, ey), "XYZ").to_matrix().to_4x4()
    m_trans = Matrix.Translation(g2b(*center_g))
    bmesh.ops.transform(bm, matrix=m_trans @ m_rot @ m_scale, verts=verts)
    if bevel > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        if f not in prev_faces:
            f.material_index = mat_idx
            f.smooth = True if bevel > 0.0 else False
            for lp in f.loops:
                co = lp.vert.co
                lp[uv_layer].uv = (co.x * 2.0 + co.y * 1.2, co.z * 2.0)


def bm_cyl_g(bm, p0_g, p1_g, r0, r1=None, segs=10, mat_idx=0):
    if r1 is None:
        r1 = r0
    v0, v1 = Vector(p0_g), Vector(p1_g)
    axis = v1 - v0
    if axis.length < 1e-5:
        return
    z_dir = axis.normalized()
    up = Vector((0, 1, 0)) if abs(z_dir.y) < 0.9 else Vector((1, 0, 0))
    x_dir = up.cross(z_dir).normalized()
    y_dir = z_dir.cross(x_dir).normalized()
    rings = []
    for t, rad in ((0.0, r0), (1.0, r1)):
        c = v0.lerp(v1, t)
        rings.append([(c + x_dir * (rad * math.cos(2 * math.pi * i / segs)) + y_dir * (rad * math.sin(2 * math.pi * i / segs))) for i in range(segs)])
    bm_add_loft(bm, rings, mat_idx=mat_idx, cap_start=True, cap_end=True)


def finalize_mesh_obj(name, bm, mat_list, parent=None, loc_g=(0, 0, 0), subsurf=0):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    for m in mat_list:
        mesh.materials.append(m)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = g2b(*loc_g)
    if parent is not None:
        obj.parent = parent
    if subsurf > 0:
        mod = obj.modifiers.new("Subsurf", "SUBSURF")
        mod.levels = subsurf
        mod.render_levels = subsurf
    return obj


BONE_NAMES = ("root_bone", "torso", "head", "arm_l", "forearm_l", "arm_r", "forearm_r")
BONE_IDX = {bn: i for i, bn in enumerate(BONE_NAMES)}


def build_character_armature(char_name, parent_root, torso_origin, neck_pos, l_sh, l_el, r_sh, r_el):
    """
    Build a clean 7-bone glTF-identity Armature (every bone points +Y up with roll=0 -> exact [0,0,0,1]
    identity orientation in glTF Y-up space, 100% drop-in compatible with runtime pivot rotations!).
    """
    arm_data = bpy.data.armatures.new(char_name + "_armature")
    arm_obj = bpy.data.objects.new(char_name + "_armature", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    arm_obj.parent = parent_root
    arm_obj.location = (0.0, 0.0, 0.0)

    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bone_specs = [
        ("root_bone", None, (0.0, 0.0, 0.0)),
        ("torso", "root_bone", tuple(torso_origin)),
        ("head", "torso", tuple(neck_pos)),
        ("arm_l", "torso", tuple(l_sh)),
        ("forearm_l", "arm_l", tuple(l_el)),
        ("arm_r", "torso", tuple(r_sh)),
        ("forearm_r", "arm_r", tuple(r_el)),
    ]
    created = {}
    for bname, parent_name, pos_g in bone_specs:
        eb = arm_data.edit_bones.new(bname)
        eb.head = g2b(pos_g[0], pos_g[1], pos_g[2])
        eb.tail = g2b(pos_g[0], pos_g[1] + 0.12, pos_g[2])
        eb.roll = 0.0
        if parent_name is not None:
            eb.parent = created[parent_name]
            eb.use_connect = False
        created[bname] = eb
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def set_bm_verts_weight(bm, verts, bone_name, weight=1.0):
    dvert = bm.verts.layers.deform.verify()
    bi = BONE_IDX[bone_name]
    for v in verts:
        dv = v[dvert]
        dv.clear()
        dv[bi] = float(weight)


def new_bm_verts_since(bm, prev_verts):
    """Return every newly created BMVert since prev_verts snapshot (immune to BMesh mempool slot reuse after deletions!)."""
    return [v for v in bm.verts if v not in prev_verts]


def prune_stray_micro_islands(bm, min_faces=3):
    """Delete tiny detached 1-2 face bisect shards that could float unattached during deformation."""
    if not bm.faces:
        return 0
    seen_f = set()
    to_del_f = []
    for f in bm.faces:
        if f in seen_f:
            continue
        comp = []
        stack = [f]
        seen_f.add(f)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                for nb in e.link_faces:
                    if nb not in seen_f:
                        seen_f.add(nb)
                        stack.append(nb)
        if len(comp) < min_faces:
            # Keep intentional small accessories (e.g., buttons have >= 10 faces); only prune 1-2 face sliver shards!
            to_del_f.extend(comp)
    if to_del_f:
        bmesh.ops.delete(bm, geom=to_del_f, context="FACES")
        loose_v = [v for v in bm.verts if not v.link_faces]
        if loose_v:
            bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
    return len(to_del_f)


def audit_skinned_bmesh(char_name, part_name, bm, joints, waist_y, seated=False, is_body=False):
    """
    Mandatory Round 7 programmatic skinning integrity check:
      1. Every vertex must have valid bone weights summing strictly to 1.0 (ZERO neutral_bone!).
      2. For body meshes, ZERO faces may span torso/root_bone and forearm_l/forearm_r simultaneously!
      3. Every wrist/hand vertex must belong strictly to forearm_l or forearm_r (NEVER torso or neutral_bone).
    """
    dvert = bm.verts.layers.deform.verify()
    unweighted = 0
    max_err = 0.0
    for v in bm.verts:
        dv = v[dvert]
        items = [(bi, float(w)) for bi, w in dv.items() if float(w) > 1e-5]
        if not items:
            unweighted += 1
            continue
        tot = sum(w for _, w in items)
        max_err = max(max_err, abs(tot - 1.0))
        if abs(tot - 1.0) > 1e-4:
            dv.clear()
            for bi, w in items:
                dv[bi] = w / tot
    if unweighted > 0:
        raise RuntimeError(f"[SKIN AUDIT FAIL] {char_name}_{part_name}: found {unweighted} unweighted vertices (would create neutral_bone!)")

    stretched = 0
    bad_wrist = 0
    if is_body:
        bi_to_name = {i: bn for i, bn in enumerate(BONE_NAMES)}
        l_hand = joints["joint-l-hand"]
        r_hand = joints["joint-r-hand"]
        for f in bm.faces:
            bset = set()
            for v in f.verts:
                dv = v[dvert]
                if dv:
                    top_bi = max(dv.items(), key=lambda kv: kv[1])[0]
                    bset.add(bi_to_name.get(top_bi, "?"))
            if ("torso" in bset or "root_bone" in bset) and ("forearm_l" in bset or "forearm_r" in bset):
                stretched += 1
        for v in bm.verts:
            dv = v[dvert]
            # Skip rigid lower-body root_bone vertices (e.g. carpenter's hip tool pouch sitting beside the resting wrist)
            if float(dv.get(BONE_IDX["root_bone"], 0.0)) >= 0.99:
                continue
            p_g = np.array([float(v.co.x), float(v.co.z), float(-v.co.y)], dtype=np.float32)
            for h_pos, fa_name in ((l_hand, "forearm_l"), (r_hand, "forearm_r")):
                if float(np.linalg.norm(p_g - h_pos)) < 0.052:
                    if float(dv.get(BONE_IDX[fa_name], 0.0)) < 0.90:
                        bad_wrist += 1
        if stretched > 0:
            raise RuntimeError(f"[SKIN AUDIT FAIL] {char_name}_{part_name}: {stretched} faces span torso/root_bone and forearm_l/r!")
        if bad_wrist > 0:
            raise RuntimeError(f"[SKIN AUDIT FAIL] {char_name}_{part_name}: {bad_wrist} wrist/cuff vertices lack >=0.90 forearm weight!")
    print(f"[crew_workers] SKIN AUDIT PASS {char_name}_{part_name}: verts={len(bm.verts)} unweighted=0 stretched_torso_fa={stretched} bad_wrist={bad_wrist} max_w_err={max_err:.5f}")


def bake_hemisphere_ao_sss(bm, skin_mats, skip_occluder_mats, skip_bake_mats, hair_shell_mats, samples=24):
    """
    Fast C-accelerated BVHTree cosine-weighted hemisphere raycast Ambient Occlusion + Warm Subsurface
    Scattering tint baked directly into vertex color layer COLOR_0 ("Color").
    Gives Cycles-grade eye-socket, nostril, collar, lapel, vest-seam & elbow-crook depth at 0 FPS cost!
    """
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # Build occlusion BVH excluding translucent hair wisps & eyelashes so they never speckle forehead skin
    bm_occ = bmesh.new()
    v_copy = {}
    for f in bm.faces:
        if f.material_index in skip_occluder_mats:
            continue
        f_verts = []
        for v in f.verts:
            nv = v_copy.get(v.index)
            if nv is None:
                nv = bm_occ.verts.new(v.co)
                v_copy[v.index] = nv
            f_verts.append(nv)
        try:
            bm_occ.faces.new(f_verts)
        except ValueError:
            pass
    bvh = BVHTree.FromBMesh(bm_occ)
    bm_occ.free()

    # Deterministic golden-angle cosine-weighted hemisphere sample directions in local tangent space (+Z = normal)
    golden = math.pi * (3.0 - math.sqrt(5.0))
    local_dirs = []
    for k in range(samples):
        u = (k + 0.5) / samples
        r = math.sqrt(u)
        theta = k * golden
        z = math.sqrt(max(0.0, 1.0 - u))
        local_dirs.append((r * math.cos(theta), r * math.sin(theta), z))

    max_dist = 0.140
    ao_vals = [1.0] * len(bm.verts)
    for v in bm.verts:
        n = v.normal
        if n.length_squared < 1e-10:
            ao_vals[v.index] = 1.0
            continue
        n = n.normalized()
        up_ref = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        t1 = n.cross(up_ref).normalized()
        t2 = n.cross(t1)
        # Generous 5mm normal bias + 4.5mm min-hit rejection eliminates ALL curved-surface self-intersection speckles!
        orig = v.co + n * 0.0050
        occ = 0.0
        for lx, ly, lz in local_dirs:
            d_vec = t1 * lx + t2 * ly + n * lz
            hit_loc, _hit_n, _hit_i, hit_d = bvh.ray_cast(orig, d_vec, max_dist)
            if hit_loc is not None and hit_d > 0.0045:
                occ += (1.0 - hit_d / max_dist) ** 1.35
        ao_vals[v.index] = max(0.0, min(1.0, 1.0 - (occ / samples) * 1.05))

    # 3-pass neighbor Laplacian smoothing keeps baked AO velvety-smooth with ZERO dark cheek/ear speckles!
    ao_smooth = list(ao_vals)
    adj_idx = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]
    for _ in range(3):
        nxt = [1.0] * len(bm.verts)
        for vi_a, nbs in enumerate(adj_idx):
            if nbs:
                avg_nb = sum(ao_smooth[ni] for ni in nbs) / len(nbs)
                nxt[vi_a] = ao_smooth[vi_a] * 0.50 + avg_nb * 0.50
            else:
                nxt[vi_a] = ao_smooth[vi_a]
        ao_smooth = nxt

    # Remove any redundant secondary vertex-color layers so ONLY a single clean COLOR_0 attribute is exported
    while len(bm.loops.layers.color) > 0:
        bm.loops.layers.color.remove(bm.loops.layers.color[0])
    col_layer = bm.loops.layers.color.new("Color")
    for f in bm.faces:
        mi_f = f.material_index
        for lp in f.loops:
            ao = ao_smooth[lp.vert.index]
            if mi_f in skip_bake_mats:
                lp[col_layer] = (1.0, 1.0, 1.0, 1.0)
            elif mi_f in skin_mats:
                # Warm Cycles hemoglobin Subsurface Scattering crevice shift with clean soft floor (zero dirty cheek blotches!)
                ao_s = max(0.45, ao)
                mid = ao_s * (1.0 - ao_s) * 4.0
                r = min(1.0, 0.78 + 0.22 * ao_s + 0.036 * mid)
                g = min(1.0, 0.67 + 0.33 * ao_s + 0.008 * mid)
                b = min(1.0, 0.61 + 0.39 * ao_s)
                lp[col_layer] = (r, g, b, 1.0)
            elif mi_f in hair_shell_mats:
                h_ao = 0.78 + 0.22 * ao
                lp[col_layer] = (h_ao, h_ao, h_ao, 1.0)
            else:
                # Crisp garment & leather crevice occlusion (elbow folds, collar under-shadow, vest seam, lapels!)
                c_ao = 0.60 + 0.40 * ao
                lp[col_layer] = (c_ao * 0.985, c_ao * 0.995, min(1.0, c_ao * 1.015), 1.0)


def finalize_skinned_mesh_obj(name, bm, mat_list, arm_obj):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    for m in mat_list:
        mesh.materials.append(m)
    if mesh.color_attributes:
        mesh.color_attributes.active_color_index = 0
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.parent = arm_obj
    obj.location = (0.0, 0.0, 0.0)
    for bname in BONE_NAMES:
        obj.vertex_groups.new(name=bname)
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    return obj


def make_empty(name, parent=None, loc_g=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.location = g2b(*loc_g)
    if parent is not None:
        obj.parent = parent
    return obj


# ---------------------------------------------------------------------------
# High-Density 3-Layer Strand-by-Strand 3D Hair Groom (260-380 Ribbons/Head!)
# ---------------------------------------------------------------------------
def add_hair_card_strip(bm, spine_pts, half_widths, cross_normals, mat_idx, clump_idx,
                        arch=0.0024, n_clumps=8, arched=True):
    uv_layer = bm.loops.layers.uv.verify()
    n = len(spine_pts)
    ci = int(clump_idx) % n_clumps
    u_min = (ci + 0.03) / float(n_clumps)
    u_mid = (ci + 0.50) / float(n_clumps)
    u_max = (ci + 0.97) / float(n_clumps)

    rows = []
    created_vs = []
    for i in range(n):
        p = spine_pts[i]
        hw = half_widths[i]
        out_n = cross_normals[i]
        tang = (spine_pts[1] - p) if i == 0 else ((p - spine_pts[i - 1]) if i == n - 1 else (spine_pts[i + 1] - spine_pts[i - 1]))
        tang = tang / max(float(np.linalg.norm(tang)), 1e-6)
        side = np.cross(tang, out_n)
        sl = float(np.linalg.norm(side))
        side = side / sl if sl > 1e-5 else np.array([1.0, 0.0, 0.0], dtype=np.float32)

        if arched:
            p_l = p - side * hw - out_n * (arch * 0.42)
            p_c = p + out_n * arch
            p_r = p + side * hw - out_n * (arch * 0.42)
            vl = bm.verts.new(g2b(*p_l))
            vc = bm.verts.new(g2b(*p_c))
            vr = bm.verts.new(g2b(*p_r))
            rows.append((vl, vc, vr))
            created_vs.extend((vl, vc, vr))
        else:
            p_l = p - side * hw
            p_r = p + side * hw
            vl = bm.verts.new(g2b(*p_l))
            vr = bm.verts.new(g2b(*p_r))
            rows.append((vl, vr))
            created_vs.extend((vl, vr))

    for i in range(n - 1):
        v0 = 0.96 - (i / max(1, n - 1)) * 0.92
        v1 = 0.96 - ((i + 1) / max(1, n - 1)) * 0.92
        r0, r1 = rows[i], rows[i + 1]
        if arched:
            quads = (
                (r0[0], r0[1], r1[0], r1[1], u_min, u_mid),
                (r0[1], r0[2], r1[1], r1[2], u_mid, u_max),
            )
        else:
            quads = ((r0[0], r0[1], r1[0], r1[1], u_min, u_max),)
        for (a0, b0, a1, b1, ua, ub) in quads:
            try:
                f = bm.faces.new((a0, b0, b1, a1))
                f.material_index = mat_idx
                f.smooth = True
                f.loops[0][uv_layer].uv = (ua, v0)
                f.loops[1][uv_layer].uv = (ub, v0)
                f.loops[2][uv_layer].uv = (ub, v1)
                f.loops[3][uv_layer].uv = (ua, v1)
            except ValueError:
                pass
    return created_vs


def build_strand_hair_groom(bm, head_verts, head_normals, head_faces, head_center, head_top_y,
                            hair_card_idx, hair_shell_idx, style, seed, hair_strand_idx=None):
    """
    Round 6 Three-Layer Photorealistic Hair Strand Ribbon Groom (260-380 ribbons/head!):
      - Base Under-Cap (hair_shell_idx, OPAQUE): Tight dark-rooted scalp-hugging under-cap so scalp never glows bald.
      - Layer 1 (hair_strand_idx, BLEND/alphaToCoverage): 145-195 arched volume/body ribbons following scalp flow & parting.
      - Layer 2 (hair_strand_idx, BLEND/alphaToCoverage): 80-115 mid-detail breaking clumps across hairline, temples & nape.
      - Layer 3 (hair_card_idx, BLEND): 45-65 fine wispy flyaways softening the hairline, part line, crown & temples.
    Returns all created ribbon BMVerts so build_character assigns 100% Head bone weight to every strand!
    """
    if hair_strand_idx is None:
        hair_strand_idx = hair_card_idx
    rng = np.random.default_rng(seed)
    ribbon_verts = []

    def scalp_min_y(p):
        dx = p[0] - head_center[0]
        dz = p[2] - head_center[2]
        ang = abs(math.atan2(dx, dz))
        front_base = head_top_y - (0.066 if style == "buzz_fade" else (0.062 if style in ("exec_sidepart", "auburn_part", "exec_bob") else 0.059))
        arch_recess = 0.0038 * math.sin(min(1.0, ang / 0.72) * math.pi)
        wave_micro = 0.0020 * math.sin(ang * 11.0 + seed * 0.31) + 0.0010 * math.cos(ang * 19.0 - seed * 0.17)
        if ang < 0.78:
            return front_base + arch_recess + wave_micro
        elif ang < 1.38:
            t = (ang - 0.78) / 0.60
            return (front_base + wave_micro) * (1.0 - t) + (head_top_y - 0.102) * t
        elif ang < 1.85:
            return head_top_y - 0.102
        else:
            t = min(1.0, (ang - 1.85) / 0.85)
            return (head_top_y - 0.102) * (1.0 - t) + (head_top_y - 0.170) * t

    def is_scalp_pt(p):
        return p[1] >= scalp_min_y(p)

    def scalp_edge_dist(p):
        return p[1] - scalp_min_y(p)

    if style == "cap_machinist":
        # Let clean nape fade reach smoothly UP UNDER the rear cap rim (ZERO bald skin band & ZERO temple specks!),
        # while clamp_cap_machinist_pt pulls every vertex >= 3.5 mm radially INSIDE the cap crown & headband!
        cap_rim_y = head_top_y - 0.072
        scalp_faces = [
            f for f in head_faces
            if is_scalp_pt(head_verts[f].mean(axis=0))
            and float(head_verts[f, 1].mean()) < cap_rim_y + 0.006
            and float(head_verts[f, 2].mean()) < float(head_center[2]) - 0.022
        ]
    else:
        scalp_faces = [f for f in head_faces if is_scalp_pt(head_verts[f].mean(axis=0))]
    if not scalp_faces:
        return ribbon_verts

    # Exact baseball cap inner-clearance clamp for cap_machinist (pulls every hair vertex >= 3.6 mm INSIDE cap crown & headband perimeter!)
    cap_cz_ref = float(head_center[2]) - 0.004
    cap_rim_y_ref = head_top_y - 0.072

    def clamp_cap_machinist_pt(pt, margin_m=0.0038):
        if style != "cap_machinist":
            return pt
        out = pt.copy()
        # Allow hair to tuck 6mm cleanly inside the underside of the cap rim (eliminating any skin gap!), never higher
        if out[1] > cap_rim_y_ref + 0.006:
            out[1] = cap_rim_y_ref + 0.006
        # Strict radial inward tuck across the upper 20mm approaching & entering the cap headband perimeter
        if out[1] > cap_rim_y_ref - 0.018:
            t_band = float(_smoothstep(cap_rim_y_ref - 0.018, cap_rim_y_ref - 0.011, float(out[1])))
            max_rx = 0.0925 - margin_m
            max_rz = 0.1145 - margin_m
            dx_c = float(out[0])
            dz_c = float(out[2] - cap_cz_ref)
            nr = math.sqrt((dx_c / max_rx) ** 2 + (dz_c / max_rz) ** 2) + 1e-6
            if nr > 1.0:
                scale_in = 1.0 - (1.0 - 1.0 / nr) * (0.80 + 0.20 * t_band)
                out[0] = dx_c * scale_in
                out[2] = cap_cz_ref + dz_c * scale_in
        return out

    # Natural scalp-hugging under-cap lofts (solid depth backing for DoF + zero bald forehead gap; ribbons own outer silhouette!)
    if style == "cap_machinist":
        crown_loft, side_loft, part_x, base_len, base_w = 0.0048, 0.0048, 0.0, 0.022, 0.0105
    elif style == "blonde_swept":
        crown_loft, side_loft, part_x, base_len, base_w = 0.0110, 0.0056, +0.028, 0.064, 0.0130
    elif style == "buzz_fade":
        crown_loft, side_loft, part_x, base_len, base_w = 0.0040, 0.0014, 0.0, 0.006, 0.0036
    elif style == "ponytail_carpenter":
        crown_loft, side_loft, part_x, base_len, base_w = 0.0078, 0.0048, -0.020, 0.058, 0.0120
    elif style == "rugged_short":
        crown_loft, side_loft, part_x, base_len, base_w = 0.0098, 0.0052, -0.022, 0.052, 0.0125
    elif style == "exec_sidepart":
        crown_loft, side_loft, part_x, base_len, base_w = 0.0114, 0.0052, -0.036, 0.048, 0.0108
    elif style == "auburn_part":
        crown_loft, side_loft, part_x, base_len, base_w = 0.0114, 0.0056, +0.030, 0.064, 0.0112
    elif style == "exec_bob":
        crown_loft, side_loft, part_x, base_len, base_w = 0.0108, 0.0068, -0.024, 0.175, 0.0124
    else:
        crown_loft, side_loft, part_x, base_len, base_w = 0.0096, 0.0052, -0.026, 0.056, 0.0128

    # --- BASE UNDER-CAP (Layer 0: Tight dark-rooted scalp backing recessed cleanly INSIDE hairline -> ZERO blocky cutout!) ---
    scalp_vids = sorted({vi for f in scalp_faces for vi in f})
    # Inset the OPAQUE under-cap boundary 7-9mm behind the visible forehead/temple hairline so feathered BLEND strands own the edge!
    if style == "cap_machinist":
        shell_faces = [
            f for f in scalp_faces
            if scalp_edge_dist(head_verts[f].mean(axis=0)) > 0.011
            and float(head_verts[f, 1].mean()) < cap_rim_y_ref + 0.004
        ]
    elif style == "buzz_fade":
        shell_faces = scalp_faces
    else:
        shell_faces = [
            f for f in scalp_faces
            if scalp_edge_dist(head_verts[f].mean(axis=0)) > (
                0.0040 if abs(math.atan2(float(head_verts[f, 0].mean() - head_center[0]), float(head_verts[f, 2].mean() - head_center[2]))) < 1.55 else 0.0025
            )
        ]
    if not shell_faces:
        shell_faces = scalp_faces
    shell_vids = sorted({vi for f in shell_faces for vi in f})
    shell_verts = head_verts.copy()
    for vi in scalp_vids:
        p = head_verts[vi]
        n = head_normals[vi]
        dx = float(p[0] - head_center[0])
        dz = float(p[2] - head_center[2])
        ang = math.atan2(dx, dz)
        d_edge = float(scalp_edge_dist(p))
        edge_ramp = float(_smoothstep(0.006, 0.018, d_edge)) if style == "cap_machinist" else float(_smoothstep(0.002, 0.015 if style != "buzz_fade" else 0.012, d_edge))
        height_t = float(np.clip((p[1] - (head_top_y - 0.150)) / 0.150, 0.0, 1.0))

        loft = side_loft * (1.0 - height_t * 0.52) + crown_loft * (height_t ** 0.85)
        if style == "cap_machinist":
            # Pull under-cap hair shell snugly inward approaching cap rim AND lower temple edge (ZERO jagged black patch!)
            cap_fade = float(_smoothstep(cap_rim_y_ref - 0.004, cap_rim_y_ref - 0.018, p[1]))
            loft = 0.0018 * cap_fade - 0.0024 * (1.0 - cap_fade)
        elif style != "buzz_fade":
            part_d = abs(dx - part_x)
            if height_t > 0.45 and dz > -0.04:
                part_groove = math.exp(-((part_d / 0.014) ** 2)) * 0.30 * height_t
                loft = loft * (1.0 - part_groove)
        # Smoothly tuck hairline rim flush INTO forehead/temple skin (eliminates hard polygon step while preventing crown skin poke-through!)
        front_tuck = -0.0005 * ((1.0 - edge_ramp) ** 1.35) if (abs(ang) < 1.85) else (-0.0004 * ((1.0 - edge_ramp) ** 1.4))
        shell_verts[vi] = clamp_cap_machinist_pt(p + n * (loft * edge_ramp + front_tuck))

    def shell_uv_fn(p, vi):
        dx = float(p[0] - head_center[0])
        dz = float(p[2] - head_center[2])
        ang = math.atan2(dx, dz)
        u = (ang / (2.0 * math.pi) + 0.5) * 2.4
        v = 0.18 + 0.78 * float(np.clip((p[1] - (head_top_y - 0.175)) / 0.180, 0.0, 1.0))
        return (u, v)

    shell_faces_bm = add_indexed_submesh(bm, shell_verts, shell_faces, hair_shell_idx, shell_uv_fn)
    if shell_faces_bm and style not in ("buzz_fade", "cap_machinist"):
        sh_bm_verts = list({v for f in shell_faces_bm for v in f.verts})
        sh_interior = [v for v in sh_bm_verts if not v.is_boundary]
        if sh_interior:
            for _ in range(3):
                bmesh.ops.smooth_vert(bm, verts=sh_interior, factor=0.42, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    # Sleek inner shadow-backing drape for female shoulder-grazing bob (prevents DoF skyline bleed, wrapped by 370 ribbons!)
    if style == "exec_bob":
        uv_l = bm.loops.layers.uv.verify()
        bob_cz = float(head_center[2]) - 0.014
        n_arc = 24
        th_start = math.radians(66.0)
        th_end = math.radians(294.0)
        bob_rows_spec = [
            (head_top_y - 0.032, 0.077, 0.090, 0.95),
            (head_top_y - 0.078, 0.085, 0.099, 0.75),
            (head_top_y - 0.128, 0.087, 0.100, 0.52),
            (head_top_y - 0.174, 0.083, 0.095, 0.30),
            (head_top_y - 0.208, 0.074, 0.086, 0.12),
        ]
        b_rows = []
        for r_i, (ry, rx, rz, v_uv) in enumerate(bob_rows_spec):
            row = []
            for ai in range(n_arc + 1):
                t_a = ai / n_arc
                th = th_start + t_a * (th_end - th_start)
                sx_d, cz_d = math.sin(th), math.cos(th)
                ox = rx * sx_d
                oz = bob_cz + rz * cz_d
                nv = bm.verts.new(g2b(ox, ry, oz))
                row.append(nv)
                ribbon_verts.append(nv)
            b_rows.append((row, v_uv))
        for r_i in range(len(b_rows) - 1):
            r0, v0 = b_rows[r_i]
            r1, v1 = b_rows[r_i + 1]
            for ai in range(n_arc):
                u0, u1 = (ai / n_arc) * 2.0, ((ai + 1) / n_arc) * 2.0
                try:
                    bf = bm.faces.new((r0[ai], r0[ai + 1], r1[ai + 1], r1[ai]))
                    bf.material_index = hair_shell_idx
                    bf.smooth = True
                    bf.loops[0][uv_l].uv = (u0, v0)
                    bf.loops[1][uv_l].uv = (u1, v0)
                    bf.loops[2][uv_l].uv = (u1, v1)
                    bf.loops[3][uv_l].uv = (u0, v1)
                except ValueError:
                    pass

    # Slim inner ponytail core + hair tie band for carpenter (wrapped in 55 cascading strand ribbons!)
    if style == "ponytail_carpenter":
        tie_y = head_top_y - 0.112
        tie_z = float(head_center[2]) - 0.104
        prev_pt_vs = set(bm.verts)
        tie_rings = [
            ellipse_ring(0.0, tie_y + 0.008, tie_z, 0.020, 0.018, segs=12, rot_x=0.45),
            ellipse_ring(0.0, tie_y - 0.008, tie_z - 0.005, 0.020, 0.018, segs=12, rot_x=0.45),
        ]
        bm_add_loft(bm, tie_rings, mat_idx=hair_shell_idx, cap_start=True, cap_end=True)
        pt_rings = []
        for k in range(6):
            t = k / 5.0
            py = tie_y - t * 0.155
            pz = tie_z - 0.034 * math.sin(t * math.pi * 0.78) - 0.014 * t
            rx = (0.015 + 0.009 * math.sin(t * math.pi * 0.85)) * (1.0 - 0.68 * (t ** 1.4))
            rz = (0.014 + 0.008 * math.sin(t * math.pi * 0.85)) * (1.0 - 0.68 * (t ** 1.4))
            pt_rings.append(ellipse_ring(0.0, py, pz, max(0.004, rx), max(0.004, rz), segs=10))
        bm_add_loft(bm, pt_rings, mat_idx=hair_shell_idx, cap_start=True, cap_end=True, uv_u_scale=1.6, uv_v_scale=1.0)
        ribbon_verts.extend(new_bm_verts_since(bm, prev_pt_vs))

    # --- LAYERS 1, 2, 3: 265-370 MULTI-SEGMENT CURVED TAPERED HAIR STRAND RIBBONS ---
    scalp_pts = shell_verts[scalp_vids]
    scalp_nrms = head_normals[scalp_vids]
    skull_c = np.array([head_center[0], head_top_y - 0.105, head_center[2] - 0.006], dtype=np.float32)
    # Fit ellipsoid dynamically strictly from upper-cranium scalp vertices (ABOVE ears) so hair hugs narrow & broad skulls!
    upper_scalp = scalp_pts[scalp_pts[:, 1] > head_top_y - 0.095]
    ref_scalp = upper_scalp if len(upper_scalp) >= 12 else scalp_pts
    skull_rx = float(np.clip(np.percentile(np.abs(ref_scalp[:, 0] - skull_c[0]), 95), 0.068, 0.090))
    skull_rz = float(np.clip(np.percentile(np.abs(ref_scalp[:, 2] - skull_c[2]), 95), 0.086, 0.108))

    def push_outside_shell(pt, min_clearance, max_clearance=None):
        rel = pt - skull_c
        rx = skull_rx + side_loft
        ry = 0.107 + crown_loft
        rz = skull_rz + side_loft
        norm_d = math.sqrt((rel[0] / rx) ** 2 + (rel[1] / ry) ** 2 + (rel[2] / rz) ** 2) + 1e-6
        target_min = 1.0 + min_clearance / 0.092
        if norm_d < target_min:
            return skull_c + rel * (target_min / norm_d)
        if max_clearance is not None:
            target_max = 1.0 + max_clearance / 0.092
            if norm_d > target_max:
                return skull_c + rel * (target_max / norm_d)
        return pt

    def emit_ribbon(root_pt, nrm_in, mat_idx, width_scale, len_scale, lift_m, ci_idx,
                    n_seg=4, arched=True, custom_flow=None, wave_amp=0.0018, grav_scale=1.0,
                    cap_y_limit=None):
        root = root_pt.copy()
        nrm = nrm_in.copy()
        nrm /= (float(np.linalg.norm(nrm)) + 1e-6)
        dx = float(root[0] - head_center[0])
        dz = float(root[2] - head_center[2])
        ang = abs(math.atan2(dx, dz))
        height_t = float(np.clip((root[1] - (head_top_y - 0.155)) / 0.155, 0.0, 1.0))
        grav = np.array([0.0, -1.0, 0.0], dtype=np.float32)

        if custom_flow is not None:
            flow = custom_flow.copy()
        elif style == "exec_bob":
            side_dir = 1.0 if dx >= part_x else -1.0
            if height_t > 0.72:
                flow = np.array([side_dir * 0.42, -0.88, -0.14 if dz > 0.0 else -0.22], dtype=np.float32)
            else:
                flow = np.array([-math.copysign(0.06, dx), -0.98, -0.06], dtype=np.float32)
        elif style == "ponytail_carpenter":
            tie_pt = np.array([0.0, head_top_y - 0.112, head_center[2] - 0.104], dtype=np.float32)
            flow = tie_pt - root
        elif style == "buzz_fade":
            flow = np.array([math.copysign(0.10, dx), 0.25 if dz > 0.0 else -0.65, -0.35 if dz > 0.0 else -0.25], dtype=np.float32)
        elif style == "exec_sidepart":
            if height_t > 0.56 and abs(dx) < 0.050:
                if dx >= part_x:
                    flow = np.array([0.80, -0.26, -0.44], dtype=np.float32)
                else:
                    flow = np.array([-0.46, -0.84, -0.28], dtype=np.float32)
            else:
                # Hug temples & sides cleanly downward/backward -> ZERO sticking-out right-temple spike!
                flow = np.array([math.copysign(0.05, dx), -0.90, -0.42 if ang < 1.8 else -0.18], dtype=np.float32)
        elif style in ("auburn_part", "blonde_swept"):
            if height_t > 0.54 and abs(dx) < 0.050:
                if dx <= part_x:
                    flow = np.array([-0.78, -0.24, -0.44], dtype=np.float32)
                else:
                    flow = np.array([0.46, -0.84, -0.26], dtype=np.float32)
            else:
                flow = np.array([math.copysign(0.05, dx), -0.90, -0.38 if ang < 1.8 else -0.16], dtype=np.float32)
        elif style == "rugged_short":
            if height_t > 0.52:
                flow = np.array([0.42 if dx >= part_x else -0.34, -0.36, 0.30 if dz > -0.02 else -0.72], dtype=np.float32)
            else:
                flow = np.array([math.copysign(0.06, dx), -0.96, -0.16], dtype=np.float32)
        else:
            flow = np.array([math.copysign(0.10, dx), -0.95, -0.22 if ang < 1.7 else -0.10], dtype=np.float32)

        flow = flow - nrm * float(np.dot(flow, nrm))
        flow /= max(float(np.linalg.norm(flow)), 1e-6)

        if style == "exec_bob":
            seg_total_len = float(rng.uniform(0.125, 0.195)) * len_scale * (0.72 + 0.34 * height_t)
        elif style == "buzz_fade":
            seg_total_len = 0.0038 * len_scale * (0.60 + 0.45 * height_t) * float(rng.uniform(0.85, 1.15))
        else:
            seg_total_len = base_len * len_scale * (0.56 + 0.50 * height_t) * float(rng.uniform(0.82, 1.16))

        spine, widths, c_nrms = [], [], []
        # Root tucked cleanly flush/inside under-cap, hugging smoothly along scalp silhouette
        cur = root + nrm * (lift_m if style == "cap_machinist" else (-0.0008 + lift_m * 0.18))
        cur_dir = flow.copy()
        wave_phase = float(rng.uniform(0.0, 2.0 * math.pi))
        for s_i in range(n_seg):
            t = s_i / max(1, n_seg - 1)
            spine.append(cur.copy())
            hw = base_w * width_scale * (0.84 + 0.20 * math.sin(t * math.pi)) * (1.0 - 0.74 * (t ** 1.15))
            widths.append(max(0.0014, hw))
            out_n = (cur - skull_c)
            out_n /= (float(np.linalg.norm(out_n)) + 1e-6)
            c_nrms.append(out_n)

            step = seg_total_len / max(1, n_seg - 1)
            g_w = min(0.92, (0.28 + 0.58 * t) * grav_scale)
            step_dir = cur_dir * (1.0 - g_w) + grav * g_w
            if wave_amp > 0.0 and s_i >= 1:
                sw_lat = math.sin(t * math.pi * 2.0 + wave_phase) * wave_amp * 5.0
                step_dir[0] += sw_lat * (1.0 if dx >= 0.0 else -1.0)
                if style == "exec_bob":
                    # Sleek salon-draped inward cheek/jaw hug (ZERO outward flare!)
                    step_dir[0] -= math.copysign(0.18 + 0.14 * t, dx)
                    if t > 0.55:
                        step_dir[2] += 0.06
            step_dir += rng.normal(0.0, 0.014, size=3).astype(np.float32)
            step_dir /= (float(np.linalg.norm(step_dir)) + 1e-6)
            nxt = cur + step_dir * step
            # Keep crown/side ribbons smoothly buoyed just outside under-cap AND clamped cleanly inside outer contour!
            # Skip ellipsoid push on buzz_fade & cap_machinist so nape ribbons hug the real concave nape instead of popping out like shingles!
            if nxt[1] > head_top_y - 0.185 and style not in ("buzz_fade", "cap_machinist"):
                if style == "exec_bob":
                    max_c = lift_m + 0.0080
                elif style == "exec_sidepart":
                    max_c = lift_m + 0.0016
                else:
                    max_c = lift_m + 0.0036
                nxt = push_outside_shell(nxt, lift_m * (0.55 + 0.55 * math.sin(t * math.pi * 0.85)), max_clearance=max_c)
            if style == "exec_bob":
                # Keep bob side curtain sleekly hugging cheekbones/jawline (max |x| <= 0.102m!)
                if abs(nxt[0]) > 0.102:
                    nxt[0] = math.copysign(0.102, nxt[0])
                # Strict face-window guard on female bob: ZERO front bangs clipping forehead or cheeks!
                if nxt[2] > head_center[2] + 0.026 and nxt[1] < head_top_y - 0.044 and abs(nxt[0]) < 0.080:
                    nxt[0] = math.copysign(0.084, nxt[0] if abs(nxt[0]) > 1e-4 else (1.0 if dx >= part_x else -1.0))
                    nxt[2] -= 0.018
            if cap_y_limit is not None and nxt[1] > cap_y_limit:
                nxt[1] = cap_y_limit
            # Strict face-window guard: ZERO hair ribbons blocking eyes, nose, cheeks, or glasses!
            if nxt[2] > head_center[2] + 0.036 and nxt[1] < head_top_y - 0.050 and abs(nxt[0]) < 0.076:
                nxt[0] = math.copysign(0.080, nxt[0] if abs(nxt[0]) > 1e-4 else (1.0 if dx >= part_x else -1.0))
                nxt[2] -= 0.016
            cur = nxt
            cur_dir = step_dir

        if cap_y_limit is not None:
            for si_c in range(len(spine)):
                if spine[si_c][1] > cap_y_limit:
                    spine[si_c][1] = cap_y_limit
                if style == "cap_machinist":
                    spine[si_c] = clamp_cap_machinist_pt(spine[si_c], margin_m=0.0042)
        vs = add_hair_card_strip(
            bm, spine, widths, c_nrms, mat_idx,
            ci_idx + int(rng.integers(0, 8)),
            arch=0.0022 if arched else 0.0,
            n_clumps=8,
            arched=arched,
        )
        if style == "cap_machinist":
            # Enforce strict >= 3.2 mm cap clearance on EVERY generated ribbon corner vertex (not just spine centers!)
            for rv in vs:
                pt_g = np.array([float(rv.co.x), float(rv.co.z), float(-rv.co.y)], dtype=np.float32)
                clamped_g = clamp_cap_machinist_pt(pt_g, margin_m=0.0038)
                rv.co = g2b(float(clamped_g[0]), float(clamped_g[1]), float(clamped_g[2]))
        ribbon_verts.extend(vs)

    # ---- CAP MACHINIST: 160 neat dark-espresso nape/behind-ear fade strands tucking cleanly under cap rim (ZERO temple blotches & ZERO cap-hair clipping!) ----
    if style == "cap_machinist":
        low_ids = [
            i for i, p in enumerate(scalp_pts)
            if p[1] < cap_rim_y_ref + 0.002
            and float(p[2]) < float(head_center[2]) - 0.028
            and scalp_edge_dist(head_verts[scalp_vids[i]]) > 0.004
        ]
        if low_ids:
            for ci_idx, idx in enumerate(rng.choice(low_ids, size=90, replace=True)):
                emit_ribbon(scalp_pts[int(idx)], scalp_nrms[int(idx)], hair_strand_idx,
                            width_scale=0.76, len_scale=0.76, lift_m=0.0007, ci_idx=ci_idx,
                            n_seg=3, arched=False, wave_amp=0.0002, cap_y_limit=cap_rim_y_ref + 0.002)
            for ci_idx, idx in enumerate(rng.choice(low_ids, size=48, replace=True)):
                emit_ribbon(scalp_pts[int(idx)], scalp_nrms[int(idx)], hair_strand_idx,
                            width_scale=0.54, len_scale=0.80, lift_m=0.0010, ci_idx=ci_idx + 2,
                            n_seg=3, arched=False, wave_amp=0.0002, cap_y_limit=cap_rim_y_ref + 0.002)
            for ci_idx, idx in enumerate(rng.choice(low_ids, size=44, replace=True)):
                emit_ribbon(scalp_pts[int(idx)], scalp_nrms[int(idx)], hair_card_idx,
                            width_scale=0.40, len_scale=0.70, lift_m=0.0012, ci_idx=ci_idx + 5,
                            n_seg=3, arched=False, wave_amp=0.0003, cap_y_limit=cap_rim_y_ref + 0.002)
        return ribbon_verts

    # ---- BUZZ FADE: 265 ultra-short tight-hugging textured clumps (ZERO floating halo or stray brow speck!) ----
    if style == "buzz_fade":
        top_ids = [
            i for i, p in enumerate(scalp_pts)
            if p[1] > head_top_y - 0.068 and scalp_edge_dist(head_verts[scalp_vids[i]]) > 0.010
        ]
        fade_ids = [
            i for i, p in enumerate(scalp_pts)
            if head_top_y - 0.112 < p[1] <= head_top_y - 0.064
            and scalp_edge_dist(head_verts[scalp_vids[i]]) > 0.010
            and float(p[2] - head_center[2]) < 0.042
        ]
        if top_ids:
            for ci_idx, idx in enumerate(rng.choice(top_ids, size=165, replace=True)):
                emit_ribbon(scalp_pts[int(idx)], scalp_nrms[int(idx)], hair_strand_idx,
                            width_scale=0.78, len_scale=0.82, lift_m=0.0007, ci_idx=ci_idx,
                            n_seg=3, arched=False, wave_amp=0.0003, grav_scale=0.55)
            for ci_idx, idx in enumerate(rng.choice(top_ids, size=55, replace=True)):
                emit_ribbon(scalp_pts[int(idx)], scalp_nrms[int(idx)], hair_card_idx,
                            width_scale=0.52, len_scale=0.86, lift_m=0.0011, ci_idx=ci_idx + 3,
                            n_seg=3, arched=False, wave_amp=0.0004, grav_scale=0.50)
        if fade_ids:
            for ci_idx, idx in enumerate(rng.choice(fade_ids, size=45, replace=True)):
                emit_ribbon(scalp_pts[int(idx)], scalp_nrms[int(idx)], hair_strand_idx,
                            width_scale=0.60, len_scale=0.60, lift_m=0.0005, ci_idx=ci_idx + 1,
                            n_seg=3, arched=False, wave_amp=0.0003, grav_scale=0.65)
        return ribbon_verts

    # ---- FULL-HAIRED STYLES: 3-Layer High-Density Stratified Coverage (280-370 Ribbons/Head!) ----
    all_ids = list(range(len(scalp_pts)))
    hairline_ids = [i for i, vi in enumerate(scalp_vids) if scalp_edge_dist(head_verts[vi]) < 0.034]
    front_hl_ids = [
        i for i, vi in enumerate(scalp_vids)
        if scalp_edge_dist(head_verts[vi]) < 0.028
        and abs(math.atan2(float(head_verts[vi][0] - head_center[0]), float(head_verts[vi][2] - head_center[2]))) < 1.18
    ]
    part_ids = [
        i for i, p in enumerate(scalp_pts)
        if abs(float(p[0] - head_center[0]) - part_x) < 0.024 and p[1] > head_top_y - 0.072
    ]
    crown_ids = [i for i, p in enumerate(scalp_pts) if p[1] > head_top_y - 0.078]
    temple_nape_ids = [
        i for i, p in enumerate(scalp_pts)
        if p[1] < head_top_y - 0.068
    ]

    # Per-style ribbon budgets across Layers 1 / 2 / 3 (target 270-370 total ribbons!)
    if style == "exec_bob":
        n_l1, n_l2, n_l3, l1_seg, l2_seg = 190, 115, 65, 5, 4
    elif style == "exec_sidepart":
        n_l1, n_l2, n_l3, l1_seg, l2_seg = 185, 100, 55, 4, 3
    elif style == "auburn_part":
        n_l1, n_l2, n_l3, l1_seg, l2_seg = 180, 95, 55, 4, 3
    elif style == "blonde_swept":
        n_l1, n_l2, n_l3, l1_seg, l2_seg = 170, 90, 50, 4, 3
    elif style == "ponytail_carpenter":
        n_l1, n_l2, n_l3, l1_seg, l2_seg = 145, 70, 45, 4, 3
    else:
        n_l1, n_l2, n_l3, l1_seg, l2_seg = 165, 90, 50, 4, 3

    # LAYER 1 (Volume / Body Ribbons): Stratified uniform coverage over entire scalp + part crest!
    l1_picks = rng.choice(all_ids, size=n_l1, replace=True)
    for ci_idx, idx in enumerate(l1_picks):
        p_r = scalp_pts[int(idx)]
        ht = float(np.clip((p_r[1] - (head_top_y - 0.155)) / 0.155, 0.0, 1.0))
        lift = 0.0024 + 0.0034 * ht
        emit_ribbon(p_r, scalp_nrms[int(idx)], hair_strand_idx,
                    width_scale=1.10, len_scale=1.00, lift_m=lift, ci_idx=ci_idx,
                    n_seg=l1_seg, arched=True,
                    wave_amp=0.0011 if style == "exec_bob" else 0.0008,
                    grav_scale=0.95 if style == "exec_bob" else 0.78)

    # Carpenter ponytail cascading strand ribbons wrapping the nape ponytail volume (55 ribbons!)
    if style == "ponytail_carpenter":
        tie_y = head_top_y - 0.112
        tie_z = float(head_center[2]) - 0.104
        for ci_idx in range(55):
            th = (ci_idx / 55.0) * 2.0 * math.pi + float(rng.uniform(-0.12, 0.12))
            rad_off = float(rng.uniform(0.012, 0.022))
            root_pt = np.array([rad_off * math.sin(th), tie_y - 0.004, tie_z + rad_off * math.cos(th)], dtype=np.float32)
            out_n = np.array([math.sin(th), 0.12, math.cos(th)], dtype=np.float32)
            out_n /= (float(np.linalg.norm(out_n)) + 1e-6)
            pt_len = float(rng.uniform(0.135, 0.195))
            spine, widths, c_nrms = [], [], []
            for s_i in range(5):
                t = s_i / 4.0
                spread = 1.0 + 0.55 * math.sin(t * math.pi * 0.80) - 0.35 * (t ** 1.5)
                px = rad_off * spread * math.sin(th + t * 0.25)
                py = tie_y - t * pt_len
                pz = tie_z - 0.036 * math.sin(t * math.pi * 0.78) - 0.016 * t + rad_off * spread * math.cos(th)
                spine.append(np.array([px, py, pz], dtype=np.float32))
                widths.append(0.0105 * (1.0 - 0.55 * t))
                c_nrms.append(out_n)
            mat_pt = hair_strand_idx if ci_idx < 40 else hair_card_idx
            ribbon_verts.extend(add_hair_card_strip(bm, spine, widths, c_nrms, mat_pt, ci_idx, arch=0.0016, n_clumps=8, arched=(ci_idx < 30)))

    # LAYER 2 (Mid-Detail Breaking Clumps): Hairline feathering, temples, sideburns, part line & nape!
    l2_pool = []
    if front_hl_ids:
        l2_pool.extend([(int(i), "front_hl") for i in rng.choice(front_hl_ids, size=int(n_l2 * 0.36), replace=True)])
    if temple_nape_ids:
        l2_pool.extend([(int(i), "temple") for i in rng.choice(temple_nape_ids, size=int(n_l2 * 0.32), replace=True)])
    if part_ids:
        l2_pool.extend([(int(i), "part") for i in rng.choice(part_ids, size=int(n_l2 * 0.18), replace=True)])
    if crown_ids:
        l2_pool.extend([(int(i), "crown") for i in rng.choice(crown_ids, size=max(8, n_l2 - len(l2_pool)), replace=True)])

    for ci_idx, (idx, zone) in enumerate(l2_pool):
        pt_f = scalp_pts[idx]
        dx_f = float(pt_f[0] - head_center[0])
        c_flow = None
        if zone == "front_hl":
            sweep_dir = (1.0 if dx_f >= part_x else -1.0) * (-1.0 if style in ("blonde_swept", "auburn_part") else 1.0)
            if style == "exec_bob":
                c_flow = np.array([sweep_dir * 0.80, -0.34, -0.44], dtype=np.float32)
            else:
                c_flow = np.array([sweep_dir * 0.78, -0.28, -0.38], dtype=np.float32)
        l2_lift = 0.0018 if (zone == "front_hl" and style in ("exec_sidepart", "auburn_part", "blonde_swept")) else (0.0030 if zone == "temple" else 0.0040)
        emit_ribbon(pt_f, scalp_nrms[idx], hair_strand_idx,
                    width_scale=0.78, len_scale=0.96, lift_m=l2_lift,
                    ci_idx=ci_idx + 1, n_seg=l2_seg, arched=False, custom_flow=c_flow,
                    wave_amp=0.0010 if style == "exec_bob" else 0.0008,
                    grav_scale=0.95 if style == "exec_bob" else 0.78)

    # LAYER 3 (Fine Wispy Flyaways): Delicate stray feathers breaking silhouette along hairline, part & crown!
    l3_sources = (front_hl_ids if front_hl_ids else []) + (hairline_ids if hairline_ids else []) + (crown_ids if crown_ids else [])
    if not l3_sources:
        l3_sources = all_ids
    l3_lift = 0.0020 if style in ("exec_sidepart", "auburn_part") else 0.0042
    for ci_idx, idx in enumerate(rng.choice(l3_sources, size=n_l3, replace=True)):
        pt_w = scalp_pts[int(idx)]
        emit_ribbon(pt_w, scalp_nrms[int(idx)], hair_card_idx,
                    width_scale=0.50, len_scale=0.86 if style == "exec_sidepart" else 0.90, lift_m=l3_lift,
                    ci_idx=ci_idx + 4, n_seg=3, arched=False, wave_amp=0.0008,
                    grav_scale=0.92 if style == "exec_bob" else 0.78)

    # LAYER 3b (Round 13 Fine Baby-Hair Overlap): Feathered narrow wisps hugging forehead hairline, temples & nape!
    baby_pool = (front_hl_ids if front_hl_ids else []) + (temple_nape_ids if temple_nape_ids else [])
    if baby_pool:
        n_baby = 46 if style in ("exec_sidepart", "auburn_part", "exec_bob") else 36
        for ci_idx, idx in enumerate(rng.choice(baby_pool, size=n_baby, replace=True)):
            pt_b = head_verts[scalp_vids[int(idx)]]
            nrm_b = scalp_nrms[int(idx)]
            dx_b = float(pt_b[0] - head_center[0])
            dz_b = float(pt_b[2] - head_center[2])
            ang_b = abs(math.atan2(dx_b, dz_b))
            sweep_b = (1.0 if dx_b >= part_x else -1.0) * (-1.0 if style in ("blonde_swept", "auburn_part") else 1.0)
            # On forehead hairline (ang < 1.1), sweep cleanly SIDEWAYS & slightly UP into the hair mass (ZERO dark blobs dropping onto forehead!)
            if ang_b < 1.15 and style in ("exec_sidepart", "auburn_part", "blonde_swept"):
                c_flow_b = np.array([sweep_b * 0.86, 0.14, -0.48], dtype=np.float32)
                g_sc = 0.24
            else:
                c_flow_b = np.array([sweep_b * 0.65, -0.52, -0.35], dtype=np.float32)
                g_sc = 0.68
            emit_ribbon(pt_b, nrm_b, hair_card_idx,
                        width_scale=0.34, len_scale=0.52 if style != "exec_bob" else 0.40, lift_m=0.0012,
                        ci_idx=ci_idx + 7, n_seg=3, arched=False, custom_flow=c_flow_b,
                        wave_amp=0.0004, grav_scale=g_sc)

    return ribbon_verts


def build_eyebrow_tufts(bm, head_verts, head_normals, head_faces, eye_local_y, eye_local_z,
                        hair_card_idx, fem=False, seed=42):
    """
    Build smoothly overlapping continuous curved 3D eyebrow hair ribbons per brow
    conformed cleanly (+0.45 mm) directly onto the photographic brow line on the laser-scanned brow ridge!
    """
    created_vs = []
    brow_y_base = eye_local_y + (0.0165 if fem else 0.0148)
    front_mask = (head_verts[:, 2] > eye_local_z - 0.032) & (np.abs(head_verts[:, 1] - brow_y_base) < 0.025) & (np.abs(head_verts[:, 0]) < 0.072)
    cand_pts = head_verts[front_mask]
    cand_nrms = head_normals[front_mask]
    if len(cand_pts) < 12:
        return created_vs

    def smooth_brow_pt(px, py):
        d2 = (cand_pts[:, 0] - px) ** 2 + (cand_pts[:, 1] - py) ** 2
        k_idx = np.argpartition(d2, min(5, len(d2) - 1))[:5]
        z_surf = float(np.max(cand_pts[k_idx, 2]))
        n_avg = cand_nrms[k_idx].mean(axis=0)
        n_avg /= (float(np.linalg.norm(n_avg)) + 1e-6)
        p_out = np.array([px, py, z_surf], dtype=np.float32) + n_avg * 0.00045
        return p_out, n_avg

    for se in (-1.0, 1.0):
        spine, widths, nrms = [], [], []
        n_st = 6
        for k in range(n_st):
            t = k / float(n_st - 1)
            px = se * (0.013 + t * 0.035)
            arch = (0.0036 if fem else 0.0022) * math.sin((t ** 0.82) * math.pi)
            py = brow_y_base - 0.0006 + arch
            pt, nrm = smooth_brow_pt(px, py)
            spine.append(pt)
            nrms.append(nrm)
            wb = (0.0016 if fem else 0.0022) * (0.68 + 0.38 * math.sin(t * math.pi)) * (1.0 - 0.52 * (t ** 1.4))
            widths.append(wb)
        vs = add_hair_card_strip(bm, spine, widths, nrms, hair_card_idx, 1 if se > 0 else 3, arch=0.0, n_clumps=8, arched=False)
        created_vs.extend(vs)
    return created_vs


def add_upper_lashline_rim(bm, hv_local, base_groups, lashline_idx):
    """
    Build a subtle dark anatomical upper-eyelid lash-root shadow rim right along the upper eyelid crease
    so eyeballs sit naturally inside recessed shadowed sockets!
    """
    created_vs = []
    for grp_name in ("helper-l-eyelashes-1", "helper-r-eyelashes-1"):
        l_faces = base_groups.get(grp_name, [])
        if not l_faces:
            continue
        l_vids = sorted({vi for f in l_faces for vi in f})
        pts = hv_local[l_vids]
        # Order vertices from inner canthus to outer canthus along X and build a thin dark root tube
        order = np.argsort(pts[:, 0])
        # Group into ~7 smooth stations along X taking the highest-Z (front lash root) points
        n_st = 7
        chunks = np.array_split(order, n_st)
        st_pts = []
        for ch in chunks:
            if len(ch) == 0:
                continue
            sub = pts[ch]
            # Pick root line slightly forward & downward for a natural ~1.5mm upper eyelid hood shadow overhang!
            best = sub[np.argmin(sub[:, 2])]
            st_pts.append((float(best[0]), float(best[1]) - 0.0002, float(best[2]) + 0.0004))
        if len(st_pts) >= 3:
            v_pre = len(bm.verts)
            for i in range(len(st_pts) - 1):
                r_mid = 0.00175 * (0.68 + 0.52 * math.sin((i + 0.5) / max(1, len(st_pts) - 1) * math.pi))
                bm_cyl_g(bm, st_pts[i], st_pts[i + 1], r_mid, r_mid, segs=6, mat_idx=lashline_idx)
            bm.verts.ensure_lookup_table()
            created_vs.extend(bm.verts[v_pre:])
    return created_vs


# ---------------------------------------------------------------------------
# Detailed Realistic Work Boots & Polished Executive Leather Oxfords
# ---------------------------------------------------------------------------
def build_realistic_shoe(bm, ankle_pos, side_sign, boot_idx, sole_idx, metal_idx, dress_shoe=False):
    cx, cz = float(ankle_pos[0]), float(ankle_pos[2])
    toe_yaw = side_sign * (0.07 if dress_shoe else 0.10)
    c_y, s_y = math.cos(toe_yaw), math.sin(toe_yaw)

    def xf(lx, ly, lz):
        return (cx + lx * c_y + lz * s_y, ly, cz - lx * s_y + lz * c_y)

    w_b = 0.047 if dress_shoe else 0.056
    # Work boot collar rises cleanly to y=0.128 INSIDE the trouser cuff (trouser hem drops to y=0.086 -> +4.2cm solid overlap!)
    top_y = 0.098 if dress_shoe else 0.128

    sole_rings = []
    for ys, ws, ls in ((0.000, 0.96, 0.98), (0.012, 1.02, 1.01), (0.020 if dress_shoe else 0.028, 0.98, 0.99)):
        ring = []
        for i in range(18):
            th = 2.0 * math.pi * i / 18
            lx = w_b * ws * math.cos(th)
            lz = (0.158 * ls if math.sin(th) > 0 else 0.095 * ls) * math.sin(th) + 0.044
            if math.sin(th) < -0.1:
                lx *= 0.80
            ring.append(xf(lx, ys, lz))
        sole_rings.append(ring)
    bm_add_loft(bm, sole_rings, mat_idx=sole_idx, cap_start=True, cap_end=True)

    upper_prof = (
        [
            (0.018, 0.044, 0.152, 0.090, 0.042),
            (0.045, 0.042, 0.128, 0.082, 0.032),
            (0.072, 0.039, 0.068, 0.064, 0.008),
            (top_y, 0.040, 0.046, 0.046, 0.000),
        ]
        if dress_shoe else
        [
            (0.026, 0.052, 0.150, 0.090, 0.042),
            (0.052, 0.048, 0.130, 0.082, 0.032),
            (0.078, 0.042, 0.066, 0.062, 0.006),
            (0.104, 0.039, 0.045, 0.046, 0.000),
            (top_y, 0.040, 0.042, 0.044, -0.002),
        ]
    )
    upper_rings = []
    for yu, rx, zf, zb, zo in upper_prof:
        ring = []
        for i in range(18):
            th = 2.0 * math.pi * i / 18
            lx = rx * math.cos(th)
            lz = (zf if math.sin(th) > 0 else zb) * math.sin(th) + zo
            ring.append(xf(lx, yu, lz))
        upper_rings.append(ring)
    bm_add_loft(bm, upper_rings, mat_idx=boot_idx, cap_start=True, cap_end=True)

    if not dress_shoe:
        # Brass speed-hooks seated flush on the exposed lower vamp strictly BELOW the trouser cuff hem (y <= 0.078!)
        for k in range(3):
            ey = 0.054 + k * 0.011
            ez = 0.106 - k * 0.012
            for se in (-1.0, 1.0):
                bm_box_g(bm, xf(se * 0.020, ey, ez), (0.0045, 0.0045, 0.0045), rot_euler_g=(0, toe_yaw, 0), mat_idx=metal_idx)


def build_conforming_garment_submesh(bm, verts_local, normals_local, faces_list, mat_idx,
                                     offset_m, fold_amp=0.003, uv_fn=None, straighten_legs=False,
                                     tailor_torso=False, leg_joints=None, torso_y_bounds=None,
                                     neck_taper_y=None, shoulder_taper=False, elbow_wrinkle_y=None,
                                     smooth_passes=0, masculine_chest=False, hem_flare=0.0):
    used = sorted({vi for f in faces_list for vi in f})
    if not used:
        return
    uv_layer = bm.loops.layers.uv.verify()
    vmap = {}
    for vi in used:
        p = verts_local[vi].copy()
        n = normals_local[vi].copy()
        local_off = offset_m
        local_fold = fold_amp
        # Taper garment offset smoothly down to 2mm right around the neck/collarbone -> ZERO dark cavity behind collar!
        if neck_taper_y is not None and p[1] > neck_taper_y - 0.060 and abs(p[0]) < 0.110:
            ty_t = max(0.0, min(1.0, (p[1] - (neck_taper_y - 0.060)) / 0.055))
            tx_t = max(0.0, min(1.0, (0.110 - abs(p[0])) / 0.045))
            neck_w = ty_t * tx_t
            local_off = offset_m * (1.0 - neck_w) + 0.0022 * neck_w
            local_fold = fold_amp * (1.0 - neck_w)
        # Smooth upper-sleeve shoulder blend matching torso shoulder offset (0.0105m -> ZERO cap/shelf step!)
        if shoulder_taper:
            dist_sh = float(np.linalg.norm(p))
            sh_w = float(_smoothstep(0.025, 0.110, dist_sh))
            local_off = offset_m * (0.86 + 0.14 * sh_w)
            local_fold = fold_amp * sh_w
        fold = local_fold * (math.sin(p[1] * 24.0 + p[0] * 12.0) * 0.55 + math.cos(p[1] * 14.0 - p[2] * 16.0) * 0.45)
        # Subtle horizontal elbow-bend fabric crease folds
        if elbow_wrinkle_y is not None:
            de = abs(p[1] - elbow_wrinkle_y)
            if de < 0.065:
                ew = math.exp(-((de / 0.032) ** 2))
                fold += 0.0026 * ew * math.sin((p[1] - elbow_wrinkle_y) * 95.0)
        p_out = p + n * (local_off + fold)

        if straighten_legs and leg_joints is not None:
            # Round 13: Slack-draped straight-cut work/wool trousers (NEVER painted-on leggings & ZERO crotch pinch!)
            side = 1 if p[0] >= 0.0 else -1
            hip, kn, an = leg_joints[side]
            # Gentle smooth trouser fly bridge across upper inner thigh without pinching crotch vertices
            if abs(p[0]) < 0.078 and (hip[1] - 0.14) < p[1] < (hip[1] + 0.04):
                c_x = 1.0 - float(_smoothstep(0.022, 0.078, abs(p[0])))
                c_y = math.sin(max(0.0, min(1.0, (p[1] - (hip[1] - 0.14)) / 0.18)) * math.pi)
                c_w = c_x * c_y
                p_out[1] -= 0.005 * c_w
                if p[2] > hip[2] - 0.02:
                    p_out[2] += 0.006 * c_w
            d_th, t_th = _dist_to_segment(p_out[None, :], hip, kn)
            d_sh, t_sh = _dist_to_segment(p_out[None, :], kn, an)
            if d_th[0] <= d_sh[0]:
                axis_pt = hip + float(t_th[0]) * (kn - hip)
                min_rad = 0.098 - 0.010 * float(t_th[0])
            else:
                axis_pt = kn + float(t_sh[0]) * (an - kn)
                # Straight-cut relaxed trouser drape holding generous 7.8-8.6cm radius all the way over the boot shaft!
                min_rad = 0.086 - 0.008 * float(t_sh[0])
            rad_v = p_out - axis_pt
            if p[1] < hip[1] - 0.02:
                cur_r = float(np.linalg.norm(rad_v)) + 1e-6
                if cur_r < min_rad:
                    blend = min(1.0, (hip[1] - 0.02 - p[1]) / 0.13)
                    target_r = cur_r * (1.0 - blend) + min_rad * blend
                    p_out = axis_pt + rad_v * (target_r / cur_r)
                    rad_v = p_out - axis_pt
                    cur_r = float(np.linalg.norm(rad_v)) + 1e-6
                # Real 3D back-of-knee & front-knee horizontal slack drape folds
                d_kn = abs(p[1] - float(kn[1]))
                if d_kn < 0.090:
                    kw = math.exp(-((d_kn / 0.046) ** 2))
                    k_back = 0.55 + 0.45 * max(0.0, -float(n[2]))
                    k_fold = 0.0050 * kw * k_back * math.sin((p[1] - float(kn[1])) * 72.0 + side * 0.7)
                    p_out[0] += (rad_v[0] / cur_r) * k_fold
                    p_out[2] += (rad_v[2] / cur_r) * k_fold
                # Natural trouser fabric pooling & break folds stacked right above the boot vamp (y = 0.09..0.24)
                if 0.085 < p[1] < 0.240:
                    bw = math.sin(((p[1] - 0.085) / 0.155) * math.pi)
                    b_pool = 0.0058 * bw * (0.65 * math.sin(p[1] * 58.0 + side * 0.9) + 0.35 * math.cos(p[0] * 34.0 + p[1] * 42.0))
                    p_out[0] += (rad_v[0] / cur_r) * b_pool
                    p_out[2] += (rad_v[2] / cur_r) * b_pool

        if tailor_torso and torso_y_bounds is not None:
            # True draped cloth tailoring: genuine +15..22mm outward torso/waist hang & optional hem flare,
            # tapering smoothly into sleeve thickness at the outer shoulder seam -> ZERO shoulder-pad shelf!
            y_lo, y_hi, z_ctr = torso_y_bounds
            vt = max(0.0, min(1.0, (p[1] - y_lo) / max(y_hi - y_lo, 1e-4)))
            # Smooth shoulder seam taper so torso cloth merges seamlessly into upper-arm sleeve with ZERO overhang cap!
            if vt > 0.56 and abs(p[0]) > 0.125:
                sh_t = float(_smoothstep(0.56, 0.78, vt)) * float(_smoothstep(0.125, 0.175, abs(p[0])))
                p_out = p_out - n * ((local_off - 0.0096) * sh_t)
            waist_bell = math.sin(vt * math.pi)
            rx = p_out[0]
            rz = p_out[2] - z_ctr
            cur_hr = math.hypot(rx, rz) + 1e-6
            # Generous draped waist/torso hang (prevents painted-on skin-tight torso!)
            min_hr = 0.158 + 0.017 * (1.0 - abs(vt - 0.36) * 1.25)
            if cur_hr < min_hr and vt < 0.84:
                push = (min_hr - cur_hr) * 0.80 * (0.45 + 0.55 * waist_bell)
                p_out[0] += (rx / cur_hr) * push
                p_out[2] += (rz / cur_hr) * push
            # Open-hem waist/skirt flare standing 12-22mm clear of hips/trousers with gentle gravity ripples
            if hem_flare > 0.0 and vt < 0.48:
                hf_t = (1.0 - float(_smoothstep(0.02, 0.48, vt))) ** 1.35
                ang_h = math.atan2(rx, rz)
                ripple = 1.0 + 0.24 * math.sin(ang_h * 5.0 + vt * 12.0) + 0.14 * math.cos(ang_h * 9.0 - vt * 8.0)
                f_push = hem_flare * hf_t * ripple
                p_out[0] += (rx / cur_hr) * f_push
                p_out[2] += (rz / cur_hr) * f_push
            # Natural horizontal waist/lower-jacket drape wrinkles
            if 0.06 < vt < 0.50:
                ww = math.sin(((vt - 0.06) / 0.44) * math.pi)
                wrinkle = 0.0036 * ww * (0.65 * math.sin(vt * 30.0 + rx * 16.0) + 0.35 * math.cos(vt * 19.0 - rz * 14.0))
                p_out[0] += (rx / cur_hr) * wrinkle
                p_out[2] += (rz / cur_hr) * wrinkle
            # Convex tailored front-chest bridge across sternum & lower pecs
            if rz > 0.015 and 0.14 < vt < 0.90 and abs(rx) < 0.165:
                if masculine_chest:
                    # Strict broad masculine tailored barrel/pectoral plane: clamps protruding breast mounds IN
                    # AND bridges sternum hollows OUT so ZERO twin bust bumps can appear under ANY lighting!
                    xn = min(1.0, abs(rx) / 0.168)
                    arch_m = 1.0 - 0.34 * (xn * xn)
                    # Smooth masculine chest profile peaking cleanly across upper-mid chest (vt ~ 0.62)
                    depth_base = 0.132 + offset_m + 0.016 * math.sin(((vt - 0.14) / 0.76) * math.pi)
                    chest_env_z = depth_base * arch_m
                    wy_m = float(_smoothstep(0.14, 0.28, vt)) * (1.0 - float(_smoothstep(0.78, 0.90, vt)))
                    wx_m = 1.0 - float(_smoothstep(0.125, 0.165, abs(rx)))
                    w_m = wy_m * wx_m
                    if rz > chest_env_z:
                        p_out[2] = z_ctr + rz * (1.0 - 0.96 * w_m) + chest_env_z * (0.96 * w_m)
                    else:
                        p_out[2] = z_ctr + rz * (1.0 - 0.84 * w_m) + chest_env_z * (0.84 * w_m)
                elif 0.20 < vt < 0.86 and abs(rx) < 0.148:
                    arch_w = math.cos((rx / 0.158) * math.pi * 0.5)
                    chest_env_z = (0.130 + 0.022 * math.sin(((vt - 0.20) / 0.66) * math.pi)) * (0.72 + 0.28 * arch_w)
                    if rz < chest_env_z:
                        blend_c = math.sin(((vt - 0.20) / 0.66) * math.pi) * (0.65 + 0.35 * arch_w)
                        p_out[2] = z_ctr + rz * (1.0 - blend_c * 0.85) + chest_env_z * (blend_c * 0.85)

        vmap[vi] = bm.verts.new(g2b(*p_out))
    new_faces = []
    for f in faces_list:
        try:
            bf = bm.faces.new([vmap[vi] for vi in f])
            bf.material_index = mat_idx
            bf.smooth = True
            new_faces.append(bf)
            for lp, vi in zip(bf.loops, f):
                p = verts_local[vi]
                if uv_fn is not None:
                    lp[uv_layer].uv = uv_fn(p, vi)
                else:
                    u = (math.atan2(p[0], p[2]) / (2.0 * math.pi) + 0.5) * 2.0
                    lp[uv_layer].uv = (u, p[1] * 2.0)
        except ValueError:
            pass

    # Laplacian cloth relaxation on interior cloth vertices -> erases ALL sharp underlying anatomical creases!
    n_smooth = 10 if tailor_torso else smooth_passes
    if n_smooth > 0 and new_faces:
        sub_verts = list({v for f in new_faces for v in f.verts})
        interior = [v for v in sub_verts if not v.is_boundary]
        if interior:
            for _ in range(n_smooth):
                bmesh.ops.smooth_vert(bm, verts=interior, factor=0.50, use_axis_x=True, use_axis_y=True, use_axis_z=not tailor_torso)


# ---------------------------------------------------------------------------
# Round 13: Real Blender 5.2 Physics CLOTH Simulation + Body COLLISION Solver
# ---------------------------------------------------------------------------
CLOTH_FABRIC_PRESETS = {
    "wool":   {"mass": 0.34, "tension": 22.0, "compression": 18.0, "shear": 16.0, "bending": 0.72, "damping": 1.6, "dist_min": 0.0040},
    "cotton": {"mass": 0.28, "tension": 18.0, "compression": 14.0, "shear": 12.0, "bending": 0.45, "damping": 1.8, "dist_min": 0.0040},
    "denim":  {"mass": 0.46, "tension": 30.0, "compression": 22.0, "shear": 20.0, "bending": 1.25, "damping": 1.5, "dist_min": 0.0040},
    "canvas": {"mass": 0.44, "tension": 28.0, "compression": 20.0, "shear": 18.0, "bending": 1.10, "damping": 1.6, "dist_min": 0.0042},
    "vest":   {"mass": 0.24, "tension": 18.0, "compression": 14.0, "shear": 12.0, "bending": 0.38, "damping": 1.7, "dist_min": 0.0048},
}


def simulate_cloth_on_bmesh(bm_cloth, collider_verts_g, collider_faces, pin_weight_fn,
                            fabric="wool", frames=12, blend_factor=1.0, max_disp=0.034,
                            collision_thickness=0.0045, label="garment"):
    """
    Run true Blender 5.2 CLOTH modifier physics simulation on a bmesh garment against a posed body
    COLLISION mesh under gravity, stepping 1..frames and baking the naturally gravity-draped,
    folded cloth vertex positions cleanly back onto bm_cloth (preserving 100% UVs & skinning weights!).
    """
    if len(bm_cloth.verts) < 8 or len(bm_cloth.faces) < 4:
        return 0.0
    bm_cloth.verts.ensure_lookup_table()
    bm_cloth.normal_update()
    orig_cos = [v.co.copy() for v in bm_cloth.verts]
    orig_nrms = [v.normal.copy() for v in bm_cloth.verts]

    # 1. Temporary cloth mesh & object
    cloth_mesh = bpy.data.meshes.new("_tmp_cloth_sim_m")
    bm_cloth.to_mesh(cloth_mesh)
    cloth_obj = bpy.data.objects.new("_tmp_cloth_sim_o", cloth_mesh)
    bpy.context.collection.objects.link(cloth_obj)

    vg = cloth_obj.vertex_groups.new(name="pin")
    for idx, (co_b, nrm_b) in enumerate(zip(orig_cos, orig_nrms)):
        co_g = (float(co_b.x), float(co_b.z), float(-co_b.y))
        nrm_g = (float(nrm_b.x), float(nrm_b.z), float(-nrm_b.y))
        w = float(max(0.0, min(1.0, pin_weight_fn(idx, co_g, nrm_g))))
        if w > 1e-4:
            vg.add([idx], w, "REPLACE")

    preset = CLOTH_FABRIC_PRESETS.get(fabric, CLOTH_FABRIC_PRESETS["wool"])
    cmod = cloth_obj.modifiers.new("ClothSim", "CLOTH")
    cs = cmod.settings
    cs.quality = 5
    cs.mass = preset["mass"]
    cs.tension_stiffness = preset["tension"]
    cs.compression_stiffness = preset["compression"]
    cs.shear_stiffness = preset["shear"]
    cs.bending_stiffness = preset["bending"]
    cs.air_damping = preset["damping"]
    cs.vertex_group_mass = "pin"
    cs.pin_stiffness = 1.0
    cc = cmod.collision_settings
    cc.use_collision = True
    cc.collision_quality = 3
    cc.distance_min = preset["dist_min"]
    cc.use_self_collision = False

    # 2. Temporary body COLLISION mesh & object
    col_obj = None
    col_mesh = None
    if collider_verts_g is not None and collider_faces:
        col_bm = bmesh.new()
        used_c = sorted({vi for f in collider_faces for vi in f})
        cmap = {vi: col_bm.verts.new(g2b(*collider_verts_g[vi])) for vi in used_c}
        for f in collider_faces:
            try:
                col_bm.faces.new([cmap[vi] for vi in f])
            except ValueError:
                pass
        bmesh.ops.recalc_face_normals(col_bm, faces=col_bm.faces)
        col_mesh = bpy.data.meshes.new("_tmp_cloth_col_m")
        col_bm.to_mesh(col_mesh)
        col_bm.free()
        col_obj = bpy.data.objects.new("_tmp_cloth_col_o", col_mesh)
        bpy.context.collection.objects.link(col_obj)
        col_obj.modifiers.new("BodyCol", "COLLISION")
        col_obj.collision.thickness_outer = collision_thickness
        col_obj.collision.thickness_inner = 0.014
        col_obj.collision.cloth_friction = 14.0
        col_obj.collision.damping = 0.35

    # 3. Step Blender 5.2 physics solver across frames 1..frames under real gravity
    scene = bpy.context.scene
    prev_start, prev_end, prev_cur = scene.frame_start, scene.frame_end, scene.frame_current
    scene.frame_start = 1
    scene.frame_end = max(2, int(frames))
    for fr in range(1, int(frames) + 1):
        scene.frame_set(fr)

    deps = bpy.context.evaluated_depsgraph_get()
    ev_obj = cloth_obj.evaluated_get(deps)
    ev_mesh = ev_obj.to_mesh()

    max_moved = 0.0
    if len(ev_mesh.vertices) == len(bm_cloth.verts):
        for idx, bmv in enumerate(bm_cloth.verts):
            delta = ev_mesh.vertices[idx].co - orig_cos[idx]
            dlen = float(delta.length)
            if dlen > max_disp:
                delta = delta * (max_disp / dlen)
                dlen = max_disp
            bmv.co = orig_cos[idx] + delta * float(blend_factor)
            if dlen * blend_factor > max_moved:
                max_moved = dlen * blend_factor

    ev_obj.to_mesh_clear()
    scene.frame_set(1)
    scene.frame_start = prev_start
    scene.frame_end = prev_end
    scene.frame_current = prev_cur

    bpy.data.objects.remove(cloth_obj, do_unlink=True)
    bpy.data.meshes.remove(cloth_mesh)
    if col_obj is not None:
        bpy.data.objects.remove(col_obj, do_unlink=True)
    if col_mesh is not None:
        bpy.data.meshes.remove(col_mesh)

    bm_cloth.normal_update()
    return max_moved


# ---------------------------------------------------------------------------
# Full CC0 MakeHuman Character Assembler (Standing Workers & Seated Executives)
# ---------------------------------------------------------------------------
def build_character(cfg, mats, base_verts, base_groups, eyes_hp, lps_tpl=None):
    mat_names = list(mats.keys())
    mat_list = [mats[k] for k in mat_names]
    mi = {k: i for i, k in enumerate(mat_names)}

    seated = bool(cfg.get("seated", False))
    fem = bool(cfg.get("feminine", False))

    morphed = apply_morph_targets(base_verts, cfg["targets"])
    body_faces = base_groups["body"]
    body_vids = sorted({vi for f in body_faces for vi in f})
    cur_h = float(morphed[body_vids, 1].max() - morphed[body_vids, 1].min())
    verts_m = morphed * (cfg["target_height"] / max(cur_h, 1e-4))

    v_posed, joints, arm_side_tag, fa_side_tag = pose_makehuman_verts(verts_m, base_groups, seated=seated, feminine=fem)
    if not fem:
        v_posed = sculpt_masculine_chest(v_posed, joints, body_faces, arm_side_tag)
    v_nrms = compute_vertex_normals(v_posed, body_faces)

    neck_pos = joints["joint-neck"]
    l_sh, r_sh = joints["joint-l-shoulder"], joints["joint-r-shoulder"]
    l_el, r_el = joints["joint-l-elbow"], joints["joint-r-elbow"]
    l_hand, r_hand = joints["joint-l-hand"], joints["joint-r-hand"]
    pelvis = joints["joint-pelvis"]
    l_an, r_an = joints["joint-l-ankle"], joints["joint-r-ankle"]
    l_eye_c, r_eye_c = joints["joint-l-eye"], joints["joint-r-eye"]
    head_c = joints["joint-head"]
    teeth_y = 0.5 * float(joints["helper-upper-teeth"][1] + joints["helper-lower-teeth"][1])

    # Clean anatomical partition:
    #   - head_faces: continuous head + under-collar neck skin (skinned smoothly across torso -> head)
    #   - upper_body_faces: ONE SINGLE CONTINUOUS SHARED-VERTEX torso + shoulders + sleeves + elbows + forearms + wrists + hands mesh!
    #   - legs_faces: continuous draped trousers + realistic boots/dress shoes (skinned to root_bone)
    neck_cut_y = float(neck_pos[1] - 0.036)
    neck_overlap_y = float(neck_pos[1] - 0.082)
    waist_y = float(pelvis[1] + 0.065)

    head_faces, upper_body_faces, torso_only_faces, legs_faces = [], [], [], []
    for f in body_faces:
        c = v_posed[f].mean(axis=0)
        cy = float(c[1])
        ax = abs(float(c[0]))
        a_tags = arm_side_tag[f]
        is_arm_face = bool(np.sum(a_tags != 0) >= 2)
        if cy >= float(neck_pos[1] + 0.014) or (cy >= neck_cut_y and ax < 0.074):
            head_faces.append(f)
            # Extend upper garment slightly above collarbone so bisect_plane creates a razor-smooth elliptical neckline
            if cy < float(neck_pos[1] + 0.018):
                upper_body_faces.append(f)
                torso_only_faces.append(f)
        elif is_arm_face:
            upper_body_faces.append(f)
        elif cy >= waist_y:
            upper_body_faces.append(f)
            torso_only_faces.append(f)
            if cy >= neck_overlap_y and ax < 0.095:
                head_faces.append(f)
        else:
            legs_faces.append(f)

    root = make_empty(cfg["name"], loc_g=(0.0, 0.0, 0.0))
    torso_origin = np.array([0.0, waist_y, float(pelvis[2])], dtype=np.float32)

    # True GLTF SkinnedMesh Armature (identity-oriented Y-up bones: root_bone -> torso -> head / arm_l -> forearm_l / arm_r -> forearm_r)
    arm_obj = build_character_armature(cfg["name"], root, torso_origin, neck_pos, l_sh, l_el, r_sh, r_el)

    torso_mat_i = mi[cfg["torso_mat"]]
    sleeve_i = mi[cfg["sleeve_mat"]]
    pants_i = mi[cfg["pants_mat"]]
    skin_i = mi[cfg["skin_mat"]]
    face_i = mi[cfg["face_mat"]]
    eye_i = mi[cfg["eye_mat"]]
    eye_cornea_i = mi["eye_cornea"]
    hair_card_i = mi[cfg["hair_card_mat"]]
    hair_shell_key = cfg["hair_card_mat"].replace("hair_card_", "hair_shell_")
    hair_shell_i = mi[hair_shell_key]
    hair_strand_key = cfg["hair_card_mat"].replace("hair_card_", "hair_strand_")
    hair_strand_i = mi[hair_strand_key]
    lash_i = mi["eyelash_cards"]
    lashline_i = mi["lashline_dark"]
    boot_i = mi[cfg["boot_mat"]]
    sole_i = mi["rubber_sole"]
    metal_i = mi["dark_metal"]
    horn_btn_i = mi["horn_button"]
    buckle_i = mi["brass_buckle"]
    gold_i = mi["gold_accent"]
    rolled = bool(cfg.get("rolled_sleeves", False))
    has_vest = bool(cfg.get("has_hivis_vest", False))
    hand_mat_i = mi[cfg["glove_mat"]] if cfg.get("glove_mat") else skin_i

    skin_bake_mats = {face_i, skin_i}
    skip_occ_mats = {hair_card_i, hair_strand_i, lash_i, eye_cornea_i}
    skip_bake_mats = {eye_i, eye_cornea_i, hair_card_i, hair_strand_i, lash_i}
    hair_shell_bake_mats = {hair_shell_i}

    # Precompute arm bone axes for smooth anatomical vertex weights & continuous cloth-fold sculpting
    l_up_vec = l_el - l_sh
    l_up_len = float(np.linalg.norm(l_up_vec)) + 1e-6
    l_up_u = l_up_vec / l_up_len
    l_fa_vec = l_hand - l_el
    l_fa_len = float(np.linalg.norm(l_fa_vec)) + 1e-6
    l_fa_u = l_fa_vec / l_fa_len

    r_up_vec = r_el - r_sh
    r_up_len = float(np.linalg.norm(r_up_vec)) + 1e-6
    r_up_u = r_up_vec / r_up_len
    r_fa_vec = r_hand - r_el
    r_fa_len = float(np.linalg.norm(r_fa_vec)) + 1e-6
    r_fa_u = r_fa_vec / r_fa_len

    def eval_upper_bone_weights(p_w, vi_hint=None, torso_shell_only=False):
        """
        Smooth C1 capsule-projected anatomical skinning weights for continuous torso+shoulder+elbow+hand bending.
        Guarantees:
          - 100.0% rigid forearm_l/r weight on ALL wrist, palm & fingertip vertices (ZERO stretched fingers!).
          - ZERO forearm_l/r weight on ANY torso, chest, waist, back, or outerwear torso-shell vertex!
        """
        # 1. Exact guaranteed forearm/hand membership FIRST (never falls back to torso on extended fingertips!)
        if vi_hint is not None and not torso_shell_only:
            fa_t = int(fa_side_tag[vi_hint])
            if fa_t == 1:
                proj_el = float(np.dot(p_w - l_el, l_fa_u))
                w_el = float(_smoothstep(-0.044, 0.046, proj_el))
                if w_el >= 0.996:
                    return {"forearm_l": 1.0}
                if w_el <= 0.004:
                    return {"arm_l": 1.0}
                return {"arm_l": 1.0 - w_el, "forearm_l": w_el}
            elif fa_t == -1:
                proj_el = float(np.dot(p_w - r_el, r_fa_u))
                w_el = float(_smoothstep(-0.044, 0.046, proj_el))
                if w_el >= 0.996:
                    return {"forearm_r": 1.0}
                if w_el <= 0.004:
                    return {"arm_r": 1.0}
                return {"arm_r": 1.0 - w_el, "forearm_r": w_el}

        w_ul, w_fl, w_ur, w_fr = 0.0, 0.0, 0.0, 0.0
        is_known_torso = torso_shell_only or (vi_hint is not None and int(arm_side_tag[vi_hint]) == 0)

        if is_known_torso:
            # Torso & outerwear shells NEVER get forearm weights; only a gentle upper-deltoid cap blend near the shoulder joint!
            for side_s, sh_p, el_p, up_u in ((+1.0, l_sh, l_el, l_up_u), (-1.0, r_sh, r_el, r_up_u)):
                sx = float(p_w[0]) * side_s
                if sx > 0.116 and float(p_w[1]) > float(sh_p[1]) - 0.088:
                    d_u, _ = _dist_to_segment(p_w[None, :], sh_p, el_p)
                    proj_sh = float(np.dot(p_w - sh_p, up_u))
                    if float(d_u[0]) < 0.108 and proj_sh > -0.036:
                        cap_w = (
                            float(_smoothstep(0.116, 0.168, sx))
                            * float(_smoothstep(float(sh_p[1]) - 0.088, float(sh_p[1]) - 0.012, float(p_w[1])))
                            * float(_smoothstep(-0.036, 0.068, proj_sh))
                        )
                        if has_vest and sx < 0.145:
                            cap_w *= float(_smoothstep(0.118, 0.148, sx))
                        cap_w *= (0.38 if torso_shell_only else 0.72)
                        if side_s > 0:
                            w_ul = cap_w
                        else:
                            w_ur = cap_w
        elif vi_hint is not None:
            # Known upper-arm vertex (arm_side_tag != 0, fa_side_tag == 0): smooth shoulder & elbow blend!
            a_t = int(arm_side_tag[vi_hint])
            if a_t == 1:
                proj_sh = float(np.dot(p_w - l_sh, l_up_u))
                proj_el = float(np.dot(p_w - l_el, l_fa_u))
                d_f, _ = _dist_to_segment(p_w[None, :], l_el, l_hand + l_fa_u * 0.30)
                w_arm = 1.0 if proj_el > -0.025 else float(_smoothstep(-0.044, 0.072, proj_sh))
                w_el = float(_smoothstep(-0.044, 0.046, proj_el)) if float(d_f[0]) < 0.110 else 0.0
                w_fl = w_arm * w_el
                w_ul = w_arm * (1.0 - w_el)
            elif a_t == -1:
                proj_sh = float(np.dot(p_w - r_sh, r_up_u))
                proj_el = float(np.dot(p_w - r_el, r_fa_u))
                d_f, _ = _dist_to_segment(p_w[None, :], r_el, r_hand + r_fa_u * 0.30)
                w_arm = 1.0 if proj_el > -0.025 else float(_smoothstep(-0.044, 0.072, proj_sh))
                w_el = float(_smoothstep(-0.044, 0.046, proj_el)) if float(d_f[0]) < 0.110 else 0.0
                w_fr = w_arm * w_el
                w_ur = w_arm * (1.0 - w_el)
        else:
            # Spatial fallback (strict tight arm capsules so torso ribs are NEVER pulled by adjacent forearms!)
            for side_s, sh_p, el_p, ha_p, up_u, fa_u in (
                (+1.0, l_sh, l_el, l_hand, l_up_u, l_fa_u),
                (-1.0, r_sh, r_el, r_hand, r_up_u, r_fa_u),
            ):
                sx = float(p_w[0]) * side_s
                if sx > 0.132 and float(p_w[1]) > pelvis[1] - 0.12:
                    d_u, _ = _dist_to_segment(p_w[None, :], sh_p, el_p)
                    d_f, _ = _dist_to_segment(p_w[None, :], el_p, ha_p + fa_u * 0.25)
                    if float(d_u[0]) < 0.095 or float(d_f[0]) < 0.090:
                        proj_sh = float(np.dot(p_w - sh_p, up_u))
                        proj_el = float(np.dot(p_w - el_p, fa_u))
                        w_arm = 1.0 if (float(d_f[0]) < 0.088 and proj_el > -0.025) else float(_smoothstep(-0.044, 0.072, proj_sh))
                        w_el = float(_smoothstep(-0.044, 0.046, proj_el)) if (float(d_f[0]) < 0.090 and float(d_f[0]) <= float(d_u[0]) + 0.015) else 0.0
                        if side_s > 0:
                            w_fl = w_arm * w_el
                            w_ul = w_arm * (1.0 - w_el)
                        else:
                            w_fr = w_arm * w_el
                            w_ur = w_arm * (1.0 - w_el)

        w_t = max(0.0, 1.0 - (w_ul + w_fl + w_ur + w_fr))
        w_root = 0.0
        if w_t > 0.5 and float(p_w[1]) < waist_y + 0.032:
            w_rb = float(_smoothstep(waist_y + 0.032, waist_y - 0.018, float(p_w[1]))) * 0.45
            w_root = w_t * w_rb
            w_t = w_t * (1.0 - w_rb)
        tot = w_root + w_t + w_ul + w_fl + w_ur + w_fr
        if tot < 1e-6:
            return {"torso": 1.0}
        raw = [
            (bn, wv / tot)
            for bn, wv in (
                ("root_bone", w_root),
                ("torso", w_t),
                ("arm_l", w_ul),
                ("forearm_l", w_fl),
                ("arm_r", w_ur),
                ("forearm_r", w_fr),
            )
            if (wv / tot) > 0.004
        ]
        if not raw:
            return {"torso": 1.0}
        rtot = sum(wv for _, wv in raw)
        return {bn: wv / rtot for bn, wv in raw}

    # ---------------- 1. LASER-SCANNED ANATOMICAL NECK-BLENDED HEAD SKINNED MESH (*_head_mesh, >= 5000 verts) ----------------
    bm_h = bmesh.new()
    dvert_h = bm_h.verts.layers.deform.verify()
    h_vids = sorted({vi for f in head_faces for vi in f})
    hv_local = v_posed - neck_pos[None, :]
    h_pts_local = hv_local[h_vids]
    h_top_mh = float(h_pts_local[:, 1].max())
    eye_local_y_mh = float(l_eye_c[1] - neck_pos[1])
    eye_local_z_mh = float(l_eye_c[2] - neck_pos[2])
    mouth_local_y = float(teeth_y - neck_pos[1])
    neck_base_y = float(neck_cut_y - neck_pos[1])
    chin_cands = h_pts_local[(np.abs(h_pts_local[:, 0]) < 0.018) & (h_pts_local[:, 2] > 0.095) & (h_pts_local[:, 1] < mouth_local_y - 0.018) & (h_pts_local[:, 1] > neck_base_y + 0.035)]
    chin_local_y_mh = float(chin_cands[:, 1].min()) if len(chin_cands) else (mouth_local_y - 0.048)

    rigid_head_verts = set()
    if lps_tpl is not None:
        lps_prof = cfg.get("lps_morph", {})
        v_lps_m = morph_laserscan_head(lps_tpl["verts"], lps_prof)
        ec_lps_m = morph_laserscan_head(lps_tpl["eye_centers"], lps_prof)
        lps_v_uv = lps_tpl["v_uv"]
        lps_faces = lps_tpl["faces"]
        lps_fuvs = lps_tpl["face_uvs"]

        # Scale morphed laser-scanned head to match each character's exact MakeHuman stature & gender proportion!
        lps_chin_to_crown = 4.23
        s_head = ((h_top_mh - chin_local_y_mh) / lps_chin_to_crown) * (0.955 if fem else 1.00)
        ec_mid_lps = 0.5 * (ec_lps_m[0] + ec_lps_m[1])
        # Anchor LPS eye midpoint directly to MakeHuman eye plane (keeps posture, collars & camera framing 100% intact!)
        anchor_eye_local = np.array([0.0, eye_local_y_mh, eye_local_z_mh - 0.012], dtype=np.float32)
        lps_verts_local = (v_lps_m - ec_mid_lps[None, :]) * s_head + anchor_eye_local[None, :]
        ec_local = (ec_lps_m - ec_mid_lps[None, :]) * s_head + anchor_eye_local[None, :]

        # Smoothly tuck lower collarbone flare (Y_lps < -0.92) strictly inside MakeHuman's shirt/hoodie/suit collar!
        neck_axis_z = float(np.median(lps_verts_local[(v_lps_m[:, 1] > -1.0) & (v_lps_m[:, 1] < -0.4), 2]))
        nk_rx_max = 0.043 if fem else 0.053
        nk_rz_max = 0.043 if fem else 0.053
        for vi in range(len(lps_verts_local)):
            yl = float(v_lps_m[vi, 1])
            if yl < -0.88:
                t_nk = float(_smoothstep(-0.88, -1.52, yl))
                dx = float(lps_verts_local[vi, 0])
                dz = float(lps_verts_local[vi, 2] - neck_axis_z)
                nr = math.sqrt((dx / nk_rx_max) ** 2 + (dz / nk_rz_max) ** 2) + 1e-6
                if nr > 1.0:
                    sc = 1.0 - (1.0 - 1.0 / nr) * t_nk
                    lps_verts_local[vi, 0] = dx * sc
                    lps_verts_local[vi, 2] = neck_axis_z + dz * sc
                # Blend neck axis smoothly toward MakeHuman's (0, 0) center below collar line
                lps_verts_local[vi, 2] = lps_verts_local[vi, 2] * (1.0 - 0.35 * t_nk) + (0.008) * (0.35 * t_nk)

        # Post-morph eyeball clearance guard on opened front eyelids (guarantees zero poke-through even on narrow faces!)
        fw_sc = float(lps_prof.get("face_width", 1.0))
        er_local = float(lps_tpl["eye_r"]) * s_head * min(1.0, 0.94 + 0.06 * fw_sc)
        for vi in range(len(lps_verts_local)):
            u_v, v_v = float(lps_v_uv[vi, 0]), float(lps_v_uv[vi, 1])
            if not (0.394 <= u_v <= 0.456 or 0.544 <= u_v <= 0.606):
                continue
            if not (0.688 <= v_v <= 0.734):
                continue
            ec_i = ec_local[0] if lps_verts_local[vi, 0] < 0 else ec_local[1]
            if 0.6975 <= v_v <= 0.7075:
                lps_verts_local[vi, 2] = min(float(lps_verts_local[vi, 2]), float(ec_i[2]) + er_local * 0.52)
                continue
            if lps_verts_local[vi, 2] > ec_i[2] + er_local * 0.12:
                rel = lps_verts_local[vi] - ec_i
                d = float(np.linalg.norm(rel))
                min_r = er_local + 0.00075
                if d < min_r and d > 1e-6:
                    lps_verts_local[vi] = ec_i + rel * (min_r / d)

        # Add laser-scanned head mesh with exact native UV coordinates
        uv_l_h = bm_h.loops.layers.uv.verify()
        lps_bm_vs = [bm_h.verts.new(g2b(float(p[0]), float(p[1]), float(p[2]))) for p in lps_verts_local]
        for f, fuv in zip(lps_faces, lps_fuvs):
            try:
                bf = bm_h.faces.new([lps_bm_vs[vi] for vi in f])
                bf.material_index = face_i
                bf.smooth = True
                for lp, uv in zip(bf.loops, fuv):
                    lp[uv_l_h].uv = uv
            except ValueError:
                pass

        # Extend 2 clean under-collar neck skirt rings down to y_local = -0.080 so ZERO neck gap appears on head turns!
        nk_loop = lps_tpl.get("neck_loop", [])
        if len(nk_loop) >= 8:
            ring0 = [lps_bm_vs[vi] for vi in nk_loop]
            ring0_uv = [tuple(float(x) for x in lps_v_uv[vi]) for vi in nk_loop]
            r_prev = ring0
            for y_tgt, rad_s, v_sk in ((-0.056, 0.96, 0.24), (-0.080, 0.94, 0.18)):
                r_cur = []
                for vi in nk_loop:
                    p0 = lps_verts_local[vi]
                    px = float(p0[0]) * rad_s
                    pz = 0.008 + (float(p0[2]) - 0.008) * rad_s
                    py = min(float(p0[1]) - 0.004, y_tgt)
                    r_cur.append(bm_h.verts.new(g2b(px, py, pz)))
                n_nl = len(nk_loop)
                for k in range(n_nl):
                    kn = (k + 1) % n_nl
                    try:
                        sf = bm_h.faces.new((r_prev[k], r_prev[kn], r_cur[kn], r_cur[k]))
                        sf.material_index = face_i
                        sf.smooth = True
                        u0, u1 = ring0_uv[k][0], ring0_uv[kn][0]
                        sf.loops[0][uv_l_h].uv = (u0, ring0_uv[k][1])
                        sf.loops[1][uv_l_h].uv = (u1, ring0_uv[kn][1])
                        sf.loops[2][uv_l_h].uv = (u1, v_sk)
                        sf.loops[3][uv_l_h].uv = (u0, v_sk)
                    except ValueError:
                        pass
                r_prev = r_cur

        # Compute exact metrics & smooth normals on the registered laser-scanned head for hair, brows, cap & glasses!
        lps_nrms = compute_vertex_normals(lps_verts_local, lps_faces)
        h_pts_local = lps_verts_local
        h_top = float(lps_verts_local[:, 1].max())
        eye_local_y = float(0.5 * (ec_local[0, 1] + ec_local[1, 1]))
        eye_local_z = float(0.5 * (ec_local[0, 2] + ec_local[1, 2]) + er_local * 0.65)
        chin_m = (np.abs(lps_verts_local[:, 0]) < 0.015) & (lps_verts_local[:, 2] > eye_local_z - 0.045) & (lps_verts_local[:, 1] < eye_local_y - 0.075)
        chin_local_y = float(lps_verts_local[chin_m, 1].min()) if np.any(chin_m) else chin_local_y_mh
        cran_m = lps_verts_local[:, 1] > eye_local_y - 0.02
        hc_local = np.array([
            0.0,
            eye_local_y - 0.015,
            float(0.5 * (lps_verts_local[cran_m, 2].min() + lps_verts_local[cran_m, 2].max())),
        ], dtype=np.float32)

        # Photorealistic Layered Eyes: Recessed Macro Iris Inner Eyeball + Curved Glossy Cornea Dome inside LPS sockets!
        for ec_i, (e_v, e_f, c_v, c_f) in ((ec_local[1], eyes_hp[0]), (ec_local[0], eyes_hp[1])):
            placed_e = e_v * er_local + ec_i[None, :]
            eye_uv = lambda p, vi, ctr=ec_i, r=er_local: (
                max(0.01, min(0.99, 0.5 + ((p[0] - ctr[0]) / (r * 0.96)) * 0.50)),
                max(0.01, min(0.99, 0.5 + ((p[1] - ctr[1]) / (r * 0.96)) * 0.50)),
            )
            e_faces_bm = add_indexed_submesh(bm_h, placed_e, e_f, eye_i, eye_uv)
            for ef in e_faces_bm:
                for ev in ef.verts:
                    rigid_head_verts.add(ev)
            if c_v is not None and c_f:
                placed_c = c_v * (er_local * 1.015) + ec_i[None, :]
                c_faces_bm = add_indexed_submesh(bm_h, placed_c, c_f, eye_cornea_i, eye_uv)
                for cf in c_faces_bm:
                    for cv in cf.verts:
                        rigid_head_verts.add(cv)

        # Delicate dark anatomical upper-eyelid lashline shadow rim along the REAL opened laser-scanned upper eyelids
        for v_ll in add_lps_upper_lashline_rim(bm_h, lps_verts_local, lps_v_uv, lashline_i):
            rigid_head_verts.add(v_ll)

        # Three-Layer Photorealistic Hair Strand Ribbons fitted to exact morphed laser-scanned cranium & hairline!
        hair_rib_vs = build_strand_hair_groom(
            bm_h, lps_verts_local, lps_nrms, lps_faces, hc_local, h_top,
            hair_card_i, hair_shell_i, cfg["hair_style"], cfg["hair_seed"],
            hair_strand_idx=hair_strand_i,
        )
        for v_hr in hair_rib_vs:
            rigid_head_verts.add(v_hr)

        # Note: Real photographic portrait eyebrows projected directly onto the 3D laser-scanned brow ridge
        # with Infinite-Level_02_Tangent_SmoothUV.jpg brow micro-normals render with crisp natural hair relief
        # without any double-eyebrow ribbon line!
    else:
        h_top = h_top_mh
        eye_local_y = eye_local_y_mh
        eye_local_z = eye_local_z_mh
        chin_local_y = chin_local_y_mh
        front_mid = h_pts_local[(np.abs(h_pts_local[:, 0]) < 0.014) & (h_pts_local[:, 1] > mouth_local_y + 0.008) & (h_pts_local[:, 1] < eye_local_y)]
        nose_local_y = float(front_mid[np.argmax(front_mid[:, 2]), 1])
        hair_local_y = eye_local_y + (h_top - eye_local_y) * 0.54
        src_y_pts = np.array([neck_base_y, neck_base_y + 0.018, chin_local_y, mouth_local_y, nose_local_y, eye_local_y, hair_local_y, h_top], dtype=np.float32)
        dst_v_pts = np.array([0.000, 0.080, 0.275, 0.430, 0.525, 0.645, 0.835, 1.000], dtype=np.float32)
        hc_local = head_c - neck_pos

        def head_uv_fn(p, vi):
            dx = p[0] - hc_local[0]
            dz = p[2] - hc_local[2]
            ang = math.atan2(dx, dz)
            u = 0.5 - ang / (2.0 * math.pi)
            v = float(np.interp(p[1], src_y_pts, dst_v_pts))
            return (max(0.002, min(0.998, u)), max(0.002, min(0.998, v)))

        add_indexed_submesh(bm_h, hv_local, head_faces, face_i, head_uv_fn)
        for eye_c_w, eye_grp, (e_v, e_f, c_v, c_f) in (
            (l_eye_c, "helper-l-eye", eyes_hp[0]),
            (r_eye_c, "helper-r-eye", eyes_hp[1]),
        ):
            h_ids = list({vi for f in base_groups[eye_grp] for vi in f})
            e_rad = float(np.linalg.norm(v_posed[h_ids] - eye_c_w[None, :], axis=1).mean()) * 0.94
            e_ctr_local = (eye_c_w - neck_pos) + np.array([0.0, 0.0, -0.0022], dtype=np.float32)
            placed_e = e_v * e_rad + e_ctr_local[None, :]
            eye_uv = lambda p, vi, ctr=e_ctr_local, r=e_rad: (
                max(0.01, min(0.99, 0.5 + ((p[0] - ctr[0]) / (r * 0.96)) * 0.50)),
                max(0.01, min(0.99, 0.5 + ((p[1] - ctr[1]) / (r * 0.96)) * 0.50)),
            )
            add_indexed_submesh(bm_h, placed_e, e_f, eye_i, eye_uv)
            if c_v is not None and c_f:
                placed_c = c_v * (e_rad * 1.015) + e_ctr_local[None, :]
                c_faces = add_indexed_submesh(bm_h, placed_c, c_f, eye_cornea_i, eye_uv)
                for cf in c_faces:
                    for cv in cf.verts:
                        rigid_head_verts.add(cv)
        for lash_grp in ("helper-l-eyelashes-2", "helper-l-eyelashes-1", "helper-r-eyelashes-2", "helper-r-eyelashes-1"):
            l_faces = base_groups.get(lash_grp, [])
            if l_faces:
                l_vids = sorted({vi for f in l_faces for vi in f})
                lz_min, lz_max = float(hv_local[l_vids, 2].min()), float(hv_local[l_vids, 2].max()) + 1e-5
                lx_min, lx_max = float(hv_local[l_vids, 0].min()), float(hv_local[l_vids, 0].max()) + 1e-5
                add_indexed_submesh(bm_h, hv_local, l_faces, lash_i, lambda p, vi, xm=lx_min, xM=lx_max, zm=lz_min, zM=lz_max: ((p[0] - xm) / (xM - xm), (p[2] - zm) / (zM - zm)))
        for v_ll in add_upper_lashline_rim(bm_h, hv_local, base_groups, lashline_i):
            rigid_head_verts.add(v_ll)
        hair_rib_vs = build_strand_hair_groom(
            bm_h, hv_local, v_nrms, head_faces, hc_local, h_top,
            hair_card_i, hair_shell_i, cfg["hair_style"], cfg["hair_seed"],
            hair_strand_idx=hair_strand_i,
        )
        for v_hr in hair_rib_vs:
            rigid_head_verts.add(v_hr)
        for v_br in build_eyebrow_tufts(bm_h, hv_local, v_nrms, head_faces, eye_local_y, eye_local_z,
                                        hair_card_i, fem=fem, seed=cfg["hair_seed"] + 31):
            rigid_head_verts.add(v_br)

    if cfg.get("has_cap"):
        cap_i = mi["cap_canvas"]
        # Structured canvas baseball cap seated cleanly over laser-scanned cranium (covers rear occiput 100%, ZERO skull poke-out!)
        cap_y = h_top - 0.072
        cap_cz = float(hc_local[2]) - 0.004
        cap_rings = [
            ellipse_ring(0.0, cap_y - 0.007, cap_cz, 0.091, 0.112, segs=24, rot_x=-0.08),
            ellipse_ring(0.0, cap_y - 0.008, cap_cz, 0.096, 0.118, segs=24, rot_x=-0.08),
            ellipse_ring(0.0, cap_y + 0.028, cap_cz - 0.002, 0.095, 0.115, segs=24, rot_x=-0.06),
            ellipse_ring(0.0, cap_y + 0.062, cap_cz - 0.003, 0.077, 0.094, segs=24, rot_x=-0.03),
            ellipse_ring(0.0, cap_y + 0.083, cap_cz - 0.004, 0.038, 0.046, segs=24),
        ]
        bm_add_loft(bm_h, cap_rings, mat_idx=cap_i, cap_start=False, cap_end=True)
        # Programmatic cap-hair clearance audit: assert ZERO hair vertices poke outside (rx - 3mm, rz - 3mm) near/above cap rim!
        cap_hair_mats = {hair_shell_i, hair_strand_i, hair_card_i}
        cap_rim_chk = cap_y - 0.005
        cap_clip_count = 0
        for fv in bm_h.faces:
            if fv.material_index not in cap_hair_mats:
                continue
            for vv_h in fv.verts:
                gy_h = float(vv_h.co.z)
                if gy_h >= cap_rim_chk - 0.006:
                    gx_h = float(vv_h.co.x)
                    gz_h = float(-vv_h.co.y)
                    nr_h = math.sqrt((gx_h / 0.093) ** 2 + ((gz_h - cap_cz) / 0.115) ** 2)
                    if nr_h > 1.0:
                        cap_clip_count += 1
        if cap_clip_count > 0:
            raise RuntimeError(f"[CAP AUDIT FAIL] {cfg['name']}: {cap_clip_count} hair vertices clip within 3mm of cap rim/crown!")
        print(f"[crew_workers] CAP CLEARANCE AUDIT PASS {cfg['name']}: cap_hair_clips=0 (strict >=3mm inward margin)")
        uv_l = bm_h.loops.layers.uv.verify()
        n_v = 12
        br_rows = []
        for r_step, (rad_ext, drop_y, thick) in enumerate(((0.000, 0.000, 0.005), (0.042, -0.005, 0.004), (0.078, -0.016, 0.003))):
            row_top, row_bot = [], []
            for bi in range(n_v + 1):
                th = math.radians(-58.0 + (bi / n_v) * 116.0)
                bx = (0.096 + rad_ext * 0.62) * math.sin(th)
                bz = cap_cz + (0.116 + rad_ext) * math.cos(th)
                by = cap_y + drop_y - 0.008 * (1.0 - math.cos(th))
                row_top.append(bm_h.verts.new(g2b(bx, by + thick, bz)))
                row_bot.append(bm_h.verts.new(g2b(bx, by, bz)))
            br_rows.append((row_top, row_bot))
        for ri in range(2):
            t0, b0 = br_rows[ri]
            t1, b1 = br_rows[ri + 1]
            for bi in range(n_v):
                for quad in ((t0[bi], t0[bi + 1], t1[bi + 1], t1[bi]), (b0[bi + 1], b0[bi], b1[bi], b1[bi + 1])):
                    try:
                        bf = bm_h.faces.new(quad)
                        bf.material_index = cap_i
                        bf.smooth = True
                        for lp in bf.loops:
                            lp[uv_l].uv = (bi / n_v, ri * 0.5)
                    except ValueError:
                        pass

    if cfg.get("glasses"):
        g_kind = cfg["glasses"]
        fr_i = mi["glasses_frame"]
        gy = eye_local_y - 0.001
        gz = float(eye_local_z + 0.017)
        bm_box_g(bm_h, (0.0, gy + 0.004, gz), (0.020, 0.0035, 0.0035), mat_idx=fr_i, bevel=0.001)
        for se in (-1.0, 1.0):
            ex = se * 0.032
            bm_box_g(bm_h, (ex, gy + 0.015, gz), (0.044, 0.0032, 0.0035), mat_idx=fr_i, bevel=0.0008)
            if g_kind == "exec":
                bm_box_g(bm_h, (ex, gy - 0.014, gz), (0.042, 0.0026, 0.0032), mat_idx=fr_i, bevel=0.0008)
                bm_box_g(bm_h, (ex - se * 0.021, gy, gz), (0.0028, 0.029, 0.0032), mat_idx=fr_i, bevel=0.0008)
            bm_box_g(bm_h, (ex + se * 0.022, gy, gz), (0.0030, 0.029, 0.0035), mat_idx=fr_i, bevel=0.0008)
            bm_cyl_g(bm_h, (se * 0.056, gy + 0.006, gz - 0.002), (se * 0.076, gy + 0.004, float(hc_local[2]) + 0.014), 0.0018, 0.0016, segs=6, mat_idx=fr_i)
            bm_cyl_g(bm_h, (se * 0.076, gy + 0.004, float(hc_local[2]) + 0.014), (se * 0.075, gy - 0.014, float(hc_local[2]) - 0.004), 0.0016, 0.0014, segs=6, mat_idx=fr_i)

    if fem:
        ear_pts = h_pts_local[(np.abs(h_pts_local[:, 0]) > 0.068) & (h_pts_local[:, 1] > chin_local_y + 0.03) & (h_pts_local[:, 1] < eye_local_y)]
        ear_x = float(np.abs(ear_pts[:, 0]).max()) if len(ear_pts) else 0.080
        ear_z = float(ear_pts[:, 2].mean()) if len(ear_pts) else float(hc_local[2]) + 0.012
        for se in (-1.0, 1.0):
            bm_box_g(bm_h, (se * (ear_x - 0.002), float(eye_local_y - 0.038), ear_z), (0.0055, 0.0055, 0.0055), mat_idx=gold_i, bevel=0.0022)

    # Shift head geometry to character root space and assign smooth neck->head bone weights (ZERO neck tear on head turns!)
    neck_off_b = g2b(neck_pos[0], neck_pos[1], neck_pos[2])
    bmesh.ops.translate(bm_h, verts=bm_h.verts, vec=neck_off_b)
    dvert_h = bm_h.verts.layers.deform.verify()
    bi_head = BONE_IDX["head"]
    bi_torso = BONE_IDX["torso"]
    for v in bm_h.verts:
        dv = v[dvert_h]
        dv.clear()
        if v in rigid_head_verts:
            dv[bi_head] = 1.0
            continue
        gy = float(v.co.z)
        w_hd = float(_smoothstep(float(neck_pos[1] - 0.052), float(neck_pos[1] + 0.012), gy))
        if w_hd >= 0.995:
            dv[bi_head] = 1.0
        elif w_hd <= 0.005:
            dv[bi_torso] = 1.0
        else:
            dv[bi_head] = w_hd
            dv[bi_torso] = 1.0 - w_hd

    audit_skinned_bmesh(cfg["name"], "head", bm_h, joints, waist_y, seated=seated, is_body=False)
    bake_hemisphere_ao_sss(bm_h, skin_bake_mats, skip_occ_mats, skip_bake_mats, hair_shell_bake_mats, samples=24)
    finalize_skinned_mesh_obj(cfg["name"] + "_head_mesh", bm_h, mat_list, arm_obj)

    # ---------------- 2. SINGLE WATERTIGHT CONTINUOUS BODY + SLEEVES + ELBOWS + HANDS + TROUSERS SKINNED MESH ----------------
    def make_torso_uv_fn(y_lo, y_hi, z_ctr):
        span = max(y_hi - y_lo, 1e-4)
        def _uv(p, vi):
            ang = math.atan2(p[0], p[2] - z_ctr)
            u = 0.5 - ang / (2.0 * math.pi)
            v = (p[1] - y_lo) / span
            return (max(0.002, min(0.998, u)), max(0.002, min(0.998, v)))
        return _uv

    leg_joints_map = {
        +1: (joints["joint-l-upper-leg"], joints["joint-l-knee"], l_an),
        -1: (joints["joint-r-upper-leg"], joints["joint-r-knee"], r_an),
    }

    def add_open_collar(bm_target, cx, cy, cz, rx_base, rz_base, height, mat_idx, front_gap_deg=26.0,
                        skirt_scale=1.24, inner_scale=0.90, skirt_drop=-0.036):
        uv_layer = bm_target.loops.layers.uv.verify()
        n_arc = 22
        th_start = math.radians(front_gap_deg)
        th_end = 2.0 * math.pi - th_start
        outer_mid = min(skirt_scale, 1.05)
        prof = [
            (skirt_drop, skirt_scale, skirt_scale * 0.98),
            (height * 0.45, outer_mid, outer_mid * 0.99),
            (height, 1.00, 1.00),
            (height * 0.92, inner_scale, inner_scale),
            (skirt_drop * 0.85, inner_scale * 0.96, inner_scale * 0.96),
        ]
        v_rows = []
        created_vs = []
        for dy, sx, sz in prof:
            row = []
            for i in range(n_arc + 1):
                t = i / n_arc
                th = th_start + t * (th_end - th_start)
                front_t = math.sin(t * math.pi)
                local_dy = dy * (0.76 + 0.24 * front_t) if dy > 0 else dy
                x = cx + rx_base * sx * math.sin(th)
                z = cz + rz_base * sz * math.cos(th)
                y = cy + local_dy - (0.006 * (1.0 - front_t))
                nv = bm_target.verts.new(g2b(x, y, z))
                row.append(nv)
                created_vs.append(nv)
            v_rows.append(row)
        for r_i in range(len(v_rows) - 1):
            r0, r1 = v_rows[r_i], v_rows[r_i + 1]
            for i in range(n_arc):
                try:
                    f = bm_target.faces.new((r0[i], r0[i + 1], r1[i + 1], r1[i]))
                    f.material_index = mat_idx
                    f.smooth = True
                    for lp in f.loops:
                        lp[uv_layer].uv = (i / n_arc, r_i / max(1, len(v_rows) - 1))
                except ValueError:
                    pass
        return created_vs

    def add_turned_down_shirt_collar_points(bm_target, cx, neck_y, neck_z, r_nx, r_nz, mat_idx, has_tie=True):
        """Bespoke 3D turned-down dress shirt collar leaves tucked cleanly flush beneath the suit lapels (ZERO wing poke-out!)."""
        created_vs = []
        uv_layer = bm_target.loops.layers.uv.verify()
        for se in (-1.0, 1.0):
            gap_x = 0.016 if has_tie else 0.025
            tip_x = 0.038 if has_tie else 0.044
            pts_out = [
                (cx + se * gap_x,        neck_y + 0.001, neck_z + r_nz + 0.0015),
                (cx + se * (r_nx * 0.54), neck_y + 0.003, neck_z + r_nz * 0.85 + 0.0015),
                (cx + se * (r_nx * 0.82), neck_y + 0.002, neck_z + r_nz * 0.42 + 0.0010),
                (cx + se * tip_x,        neck_y - 0.024, neck_z + r_nz * 0.94 + 0.0025),
                (cx + se * (r_nx * 0.72), neck_y - 0.018, neck_z + r_nz * 0.72 + 0.0015),
                (cx + se * (r_nx * 0.88), neck_y - 0.012, neck_z + r_nz * 0.34 + 0.0005),
            ]
            front_vs = [bm_target.verts.new(g2b(*q)) for q in pts_out]
            back_vs = [bm_target.verts.new(g2b(q[0], q[1], q[2] - 0.0026)) for q in pts_out]
            created_vs.extend(front_vs)
            created_vs.extend(back_vs)
            quads = [
                (front_vs[0], front_vs[1], front_vs[4], front_vs[3]),
                (front_vs[1], front_vs[2], front_vs[5], front_vs[4]),
                (back_vs[1], back_vs[0], back_vs[3], back_vs[4]),
                (back_vs[2], back_vs[1], back_vs[4], back_vs[5]),
                (front_vs[0], front_vs[3], back_vs[3], back_vs[0]),
                (front_vs[3], front_vs[4], back_vs[4], back_vs[3]),
                (front_vs[4], front_vs[5], back_vs[5], back_vs[4]),
            ]
            for q in quads:
                try:
                    f = bm_target.faces.new(q if se > 0 else tuple(reversed(q)))
                    f.material_index = mat_idx
                    f.smooth = True
                    for lp in f.loops:
                        lp[uv_layer].uv = (0.5, 0.5)
                except ValueError:
                    pass
        return created_vs

    def add_continuous_suit_lapel(bm_target, torso_pts, neck_y, neck_z, mat_idx, fem_flag=False):
        uv_layer = bm_target.loops.layers.uv.verify()
        s = 0.92 if fem_flag else 1.00

        def surf_z(px, py, is_back=False):
            m = (np.abs(torso_pts[:, 0] - px) < 0.036) & (np.abs(torso_pts[:, 1] - py) < 0.036)
            if is_back:
                sub = torso_pts[m & (torso_pts[:, 2] < neck_z + 0.01)]
                if len(sub):
                    return float(sub[:, 2].min()) - 0.002
                return neck_z - 0.068
            sub = torso_pts[m & (torso_pts[:, 2] > neck_z - 0.01)]
            if len(sub):
                return float(sub[:, 2].max()) + 0.002
            return neck_z + 0.095

        half_xy = [
            (0.012 * s, neck_y - 0.255, False,  1.00,  0.00, -0.10, 0.016 * s, 0.0060),
            (0.028 * s, neck_y - 0.205, False,  0.96, -0.04, -0.20, 0.031 * s, 0.0068),
            (0.048 * s, neck_y - 0.145, False,  0.90, -0.06, -0.32, 0.041 * s, 0.0074),
            (0.062 * s, neck_y - 0.082, False,  0.84, -0.08, -0.45, 0.035 * s, 0.0070),
            (0.066 * s, neck_y - 0.018, False,  0.88, -0.14, -0.42, 0.025 * s, 0.0064),
            (0.068 * s, neck_y + 0.010, True,   0.92, -0.18,  0.15, 0.024 * s, 0.0060),
            (0.048 * s, neck_y + 0.018, True,   0.60, -0.22, -0.76, 0.024 * s, 0.0058),
        ]
        half_pts = []
        for (px, py, is_b, odx, ody, odz, w, thk) in half_xy:
            if py > neck_y - 0.020:
                ang_r = math.sqrt(max(0.0, (0.072 * s) ** 2 - px * px))
                pz = (neck_z - ang_r) if is_b else max(surf_z(px, py, is_back=False), neck_z + ang_r * 0.96)
            else:
                pz = surf_z(px, py, is_back=is_b)
            half_pts.append((px, py, pz, odx, ody, odz, w, thk, is_b))
        back_ctr = (0.0, neck_y + 0.016, neck_z - 0.072 * s, 0.0, -0.24, -0.96, 0.024 * s, 0.0058, True)

        path = list(half_pts) + [back_ctr] + [
            (-p[0], p[1], p[2], -p[3], p[4], p[5], p[6], p[7], p[8]) for p in reversed(half_pts)
        ]

        v_rings = []
        created_vs = []
        for (px, py, pz, odx, ody, odz, w, thk, is_b) in path:
            ov = Vector((odx, ody, odz)).normalized()
            nv = Vector((px * 0.45, 0.14, -0.88 if is_b else 0.88)).normalized()
            p0 = (px - ov.x * 0.003, py - ov.y * 0.003, pz - ov.z * 0.003)
            p1 = (px + nv.x * thk, py + nv.y * thk, pz + nv.z * thk)
            p2 = (px + ov.x * w + nv.x * (thk * 0.55), py + ov.y * w + nv.y * (thk * 0.55), pz + ov.z * w + nv.z * (thk * 0.55))
            p3 = (px + ov.x * w - nv.x * 0.004, py + ov.y * w - nv.y * 0.004, pz + ov.z * w - nv.z * 0.004)
            ring = [bm_target.verts.new(g2b(*q)) for q in (p0, p1, p2, p3)]
            v_rings.append(ring)
            created_vs.extend(ring)

        n_st = len(v_rings)
        for i in range(n_st - 1):
            r0, r1 = v_rings[i], v_rings[i + 1]
            v0, v1 = i / max(1, n_st - 1), (i + 1) / max(1, n_st - 1)
            for k in range(4):
                kn = (k + 1) % 4
                try:
                    f = bm_target.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
                    f.material_index = mat_idx
                    f.smooth = True
                    f.loops[0][uv_layer].uv = (k * 0.25, v0 * 3.0)
                    f.loops[1][uv_layer].uv = (kn * 0.25, v0 * 3.0)
                    f.loops[2][uv_layer].uv = (kn * 0.25, v1 * 3.0)
                    f.loops[3][uv_layer].uv = (k * 0.25, v1 * 3.0)
                except ValueError:
                    pass
        for r_end, flip in ((v_rings[0], True), (v_rings[-1], False)):
            try:
                f = bm_target.faces.new(tuple(reversed(r_end)) if flip else tuple(r_end))
                f.material_index = mat_idx
                f.smooth = True
            except ValueError:
                pass
        return created_vs

    def add_trouser_hem_seal(bm_target, ankle_pos, hem_y, mat_idx, dress=False, match_rad=None):
        ax, az = float(ankle_pos[0]), float(ankle_pos[2])
        r_outer = float(match_rad) if match_rad is not None else (0.062 if dress else 0.072)
        r_inner = 0.039
        rings = [
            ellipse_ring(ax, hem_y + 0.006, az + 0.001, r_inner, r_inner, segs=20),
            ellipse_ring(ax, hem_y, az + 0.002, r_outer * 0.98, r_outer * 1.00, segs=20),
            ellipse_ring(ax, hem_y + 0.044, az + 0.001, r_outer * 1.01, r_outer * 1.03, segs=20),
            ellipse_ring(ax, hem_y + 0.105, az + 0.000, r_outer * 1.03, r_outer * 1.04, segs=20),
        ]
        bm_add_loft(bm_target, rings, mat_idx=mat_idx, cap_start=True, cap_end=False)

    # ---- Build Lower Body (Physics-Draped Trousers + Belt + Boots/Shoes) into bm_legs (100% root_bone weighted) ----
    bm_legs = bmesh.new()
    pant_faces = [f for f in legs_faces if float(v_posed[f, 1].mean()) >= 0.070]
    build_conforming_garment_submesh(
        bm_legs, v_posed, v_nrms, pant_faces, pants_i,
        offset_m=0.015 if seated else 0.019,
        fold_amp=0.0044 if seated else 0.0056,
        straighten_legs=True,
        leg_joints=leg_joints_map,
        smooth_passes=4,
    )
    hem_y = 0.066 if seated else 0.086
    bmesh.ops.bisect_plane(
        bm_legs,
        geom=list(bm_legs.verts) + list(bm_legs.edges) + list(bm_legs.faces),
        plane_co=g2b(0.0, hem_y + 0.004, 0.0),
        plane_no=g2b(0.0, -1.0, 0.0),
        clear_outer=True,
    )
    # Round 13: Real Blender 5.2 CLOTH physics simulation on trousers with generous collision standoff (keeps relaxed straight-leg slack!)
    bm_legs.verts.ensure_lookup_table()
    leg_bndry = {i for i, v in enumerate(bm_legs.verts) if v.is_boundary}
    def _trouser_pin(v_idx, co_g, nrm_g):
        gy = co_g[1]
        if v_idx in leg_bndry:
            return 0.96
        if gy >= waist_y - 0.075:
            return 1.0
        # Keep crotch/upper-pelvis softly supported so cloth never pinches into a dark inner-thigh V!
        if abs(co_g[0]) < 0.085 and gy > float(pelvis[1]) - 0.14:
            return 0.82
        if gy <= hem_y + 0.060:
            return 0.90
        if seated:
            return 0.42
        # Standing workers: natural gravity drape & vertical folds with generous straight-leg volume!
        hip_w = float(_smoothstep(waist_y - 0.24, waist_y - 0.08, gy)) * 0.48
        return max(0.14, hip_w)
    leg_disp = simulate_cloth_on_bmesh(
        bm_legs,
        collider_verts_g=v_posed,
        collider_faces=pant_faces,
        pin_weight_fn=_trouser_pin,
        fabric="wool" if seated else "denim",
        frames=10,
        blend_factor=0.68 if not seated else 0.60,
        max_disp=0.018,
        collision_thickness=0.016,
        label=f"{cfg['name']}_trousers",
    )
    # Smooth ONLY the pelvis/crotch seam slightly after cloth sim so there is ZERO sharp crotch crease!
    bm_legs.verts.ensure_lookup_table()
    crotch_vs = [
        v for v in bm_legs.verts
        if (not v.is_boundary) and abs(float(v.co.x)) < 0.095 and (float(pelvis[1]) - 0.16) < float(v.co.z) < (float(pelvis[1]) + 0.02)
    ]
    if crotch_vs:
        for _ in range(4):
            bmesh.ops.smooth_vert(bm_legs, verts=crotch_vs, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    # Measure exact post-cloth-sim lower trouser hem radius per ankle so hem seal merges 100% seamlessly (ZERO separate gaiter cuff!)
    hem_pts = np.array([(v.co.x, v.co.z, -v.co.y) for v in bm_legs.verts if hem_y <= float(v.co.z) <= hem_y + 0.085], dtype=np.float32)
    def _meas_hem_rad(an_p, side_s):
        if len(hem_pts) == 0:
            return 0.062 if seated else 0.072
        sub = hem_pts[(hem_pts[:, 0] * side_s) > 0.01]
        if len(sub) < 6:
            return 0.062 if seated else 0.072
        rs = np.hypot(sub[:, 0] - float(an_p[0]), sub[:, 2] - float(an_p[2]))
        return float(np.clip(np.percentile(rs, 65), 0.056, 0.078))
    add_trouser_hem_seal(bm_legs, l_an, hem_y, pants_i, dress=seated, match_rad=_meas_hem_rad(l_an, +1.0))
    add_trouser_hem_seal(bm_legs, r_an, hem_y, pants_i, dress=seated, match_rad=_meas_hem_rad(r_an, -1.0))

    if not seated:
        belt_r = [
            ellipse_ring(0.0, waist_y - 0.032, float(pelvis[2]) + 0.006, 0.194, 0.146, segs=24),
            ellipse_ring(0.0, waist_y + 0.010, float(pelvis[2]) + 0.006, 0.194, 0.146, segs=24),
        ]
        bm_add_loft(bm_legs, belt_r, mat_idx=mi["leather_apron"], cap_start=True, cap_end=True)
        bm_box_g(bm_legs, (0.0, waist_y - 0.011, float(pelvis[2]) + 0.153), (0.050, 0.036, 0.014), mat_idx=buckle_i, bevel=0.003)
        if cfg.get("has_tool_pouch"):
            tan_i = mi["leather_tan"]
            for se in (-1.0, 1.0):
                bm_box_g(bm_legs, (se * 0.195, waist_y - 0.05, float(pelvis[2]) + 0.024), (0.052, 0.145, 0.105), rot_euler_g=(0, -se * 0.18, se * 0.06), mat_idx=tan_i, bevel=0.007)
                bm_box_g(bm_legs, (se * 0.218, waist_y - 0.06, float(pelvis[2]) + 0.034), (0.030, 0.092, 0.078), rot_euler_g=(0, -se * 0.18, se * 0.06), mat_idx=tan_i, bevel=0.005)
        build_realistic_shoe(bm_legs, l_an, +1.0, boot_i, sole_i, buckle_i, dress_shoe=False)
        build_realistic_shoe(bm_legs, r_an, -1.0, boot_i, sole_i, buckle_i, dress_shoe=False)
    else:
        build_realistic_shoe(bm_legs, l_an, +1.0, boot_i, sole_i, gold_i, dress_shoe=True)
        build_realistic_shoe(bm_legs, r_an, -1.0, boot_i, sole_i, gold_i, dress_shoe=True)

    set_bm_verts_weight(bm_legs, bm_legs.verts, "root_bone", 1.0)

    # ---- Build SINGLE CONTINUOUS WATERTIGHT UPPER BODY + SHOULDERS + SLEEVES + ELBOWS + FOREARMS + WRISTS + HANDS ----
    bm_upper = bmesh.new()
    uv_up = bm_upper.loops.layers.uv.verify()
    dvert_up = bm_upper.verts.layers.deform.verify()

    t_vids = sorted({vi for f in torso_only_faces for vi in f})
    ty_lo_w = float(v_posed[t_vids, 1].min())
    ty_hi_w = float(v_posed[t_vids, 1].max())
    z_ctr_w = float(pelvis[2])
    neck_y_w = float(neck_pos[1])
    neck_z_w = float(neck_pos[2])
    torso_uv_fn = make_torso_uv_fn(ty_lo_w, ty_hi_w, z_ctr_w)

    upper_vids = sorted({vi for f in upper_body_faces for vi in f})
    vmap_up = {}
    clothed_smooth_verts = []
    torso_chk_verts = []
    hand_verts_by_side = {1: [], -1: []}

    for vi in upper_vids:
        p = v_posed[vi].copy()
        n = v_nrms[vi].copy()
        w_dict = eval_upper_bone_weights(p, vi_hint=vi)
        w_arm_tot = w_dict.get("arm_l", 0.0) + w_dict.get("forearm_l", 0.0) + w_dict.get("arm_r", 0.0) + w_dict.get("forearm_r", 0.0)
        side_s = 1.0 if p[0] >= 0.0 else -1.0
        sh_p = l_sh if side_s > 0 else r_sh
        el_p = l_el if side_s > 0 else r_el
        ha_p = l_hand if side_s > 0 else r_hand
        up_u = l_up_u if side_s > 0 else r_up_u
        fa_u = l_fa_u if side_s > 0 else r_fa_u

        proj_sh = float(np.dot(p - sh_p, up_u))
        proj_el = float(np.dot(p - el_p, fa_u))
        proj_wr = float(np.dot(p - ha_p, fa_u))
        is_side_arm = (arm_side_tag[vi] == int(side_s)) or (w_arm_tot > 0.15)
        is_hand_v = is_side_arm and (proj_wr > -0.022 if seated else proj_wr > -0.018)
        is_rolled_skin_v = rolled and is_side_arm and (proj_el > 0.016) and not is_hand_v

        # Round 13: Generous draped cloth allowance across torso -> shoulder -> sleeve -> elbow -> cuff (NO skin-tight tubes!)
        torso_off = 0.0176 if seated else 0.0182
        sleeve_up_off = 0.0156 if seated else 0.0150
        sleeve_fa_off = 0.0132 if seated else 0.0126
        w_fa_side = w_dict.get("forearm_l", 0.0) + w_dict.get("forearm_r", 0.0)
        arm_off = sleeve_up_off * (1.0 - w_fa_side) + sleeve_fa_off * w_fa_side
        local_off = torso_off * (1.0 - w_arm_tot) + arm_off * w_arm_tot
        local_fold_amp = (0.0044 if seated else 0.0050) * (1.0 - 0.25 * w_arm_tot)

        # Taper smoothly down to 2mm around neck/collarbone -> ZERO collar void
        if p[1] > neck_y_w - 0.060 and abs(p[0]) < 0.110:
            ty_t = max(0.0, min(1.0, (p[1] - (neck_y_w - 0.060)) / 0.055))
            tx_t = max(0.0, min(1.0, (0.110 - abs(p[0])) / 0.045))
            neck_w = ty_t * tx_t
            local_off = local_off * (1.0 - neck_w) + 0.0022 * neck_w
            local_fold_amp *= (1.0 - neck_w)

        # Smooth wrist-to-hand & rolled-sleeve skin taper + natural sleeve fabric bunching above wrist cuff!
        if is_side_arm:
            hand_t = float(_smoothstep(-0.032, 0.004, proj_wr))
            glove_off = 0.0018 if cfg.get("glove_mat") else 0.0
            # Soft cloth blousing just above the wrist cuff (-0.085 .. -0.032 along forearm)
            if not rolled:
                cuff_blouse = 0.0038 * math.exp(-(((proj_wr + 0.054) / 0.022) ** 2)) * (1.0 - hand_t)
                local_off += cuff_blouse
            local_off = local_off * (1.0 - hand_t) + glove_off * hand_t
            local_fold_amp *= (1.0 - hand_t)
            if rolled:
                roll_t = float(_smoothstep(-0.004, 0.026, proj_el)) * (1.0 - hand_t)
                # Subtle continuous sculpted rolled-sleeve hem ridge right at elbow cuff (bends seamlessly at any angle!)
                cuff_ridge = 0.0042 * math.exp(-(((proj_el + 0.004) / 0.016) ** 2)) * (1.0 - hand_t)
                local_off = local_off * (1.0 - roll_t) + cuff_ridge
                local_fold_amp *= (1.0 - roll_t)
            # Keep shoulder-head sleeve tucked 2.5mm cleaner under the +14mm proud hi-vis vest armhole!
            if has_vest and abs(p[0]) < 0.168 and p[1] > waist_y + 0.24:
                vest_clear = (1.0 - float(_smoothstep(0.115, 0.168, abs(p[0])))) * float(_smoothstep(waist_y + 0.24, waist_y + 0.34, float(p[1])))
                local_off = max(0.0075, local_off - 0.0028 * vest_clear)

        # --- REAL 3D SCULPTED CLOTH-DRAPE FOLDS (BEFORE BLENDER CLOTH PHYSICS PASS!) ---
        fold = 0.0
        grav_sag_y = 0.0
        if not is_hand_v and not is_rolled_skin_v:
            # Base multi-frequency cloth drape undulation
            fold += local_fold_amp * (
                math.sin(p[1] * 20.0 + p[0] * 11.0) * 0.50
                + math.cos(p[1] * 12.0 - p[2] * 14.0) * 0.50
            )
            # Natural gravity hang off the underside of arms & bent forearms (breaks cylindrical tube silhouette!)
            if is_side_arm:
                under_arm = max(0.0, -float(n[1]))
                arm_free = (1.0 - float(_smoothstep(-0.036, -0.004, proj_wr))) * float(_smoothstep(-0.02, 0.06, proj_sh))
                if rolled:
                    arm_free *= (1.0 - float(_smoothstep(-0.015, 0.016, proj_el)))
                grav_sag_y = -0.0085 * under_arm * arm_free
            # 1. Protruding diagonal elbow-crook compression creases (4-5mm real 3D folds inside bent elbow!)
            if is_side_arm and abs(proj_el) < 0.088:
                el_env = math.exp(-((proj_el / 0.044) ** 2))
                bend_inner = max(0.18, float(n[2]) * 0.78 + 0.38)
                fold += (0.0048 if seated else 0.0042) * el_env * bend_inner * math.sin(proj_el * 104.0 + float(p[0]) * side_s * 22.0)
                # Soft outer elbow fabric pull tension
                fold -= 0.0018 * el_env * max(0.0, -float(n[2]))
            # 2. Shoulder sleeve-head & underarm diagonal gravity drape folds
            sh_dy = float(p[1] - (sh_p[1] - 0.07))
            sh_dx = abs(float(p[0])) - 0.135
            d_pit = math.hypot(sh_dx, sh_dy)
            if d_pit < 0.14:
                pit_env = math.exp(-((d_pit / 0.072) ** 2))
                diag_phase = (abs(float(p[0])) * 0.72 + float(p[1]) * 0.69) * 56.0
                fold += 0.0038 * pit_env * math.sin(diag_phase)
            # 3. Torso tailoring: waist blousing above belt (workers) OR jacket button-pull X-tension creases (executives)!
            vt = max(0.0, min(1.0, (float(p[1]) - ty_lo_w) / max(ty_hi_w - ty_lo_w, 1e-4)))
            if w_arm_tot < 0.45:
                if seated and (p[2] - z_ctr_w) > 0.02:
                    bx = float(p[0])
                    by = float(p[1] - (neck_y_w - 0.268))
                    br = math.hypot(bx, by)
                    if 0.022 < br < 0.21:
                        b_env = math.exp(-(((br - 0.09) / 0.070) ** 2)) * (1.0 - w_arm_tot)
                        b_ang = math.atan2(by, bx)
                        fold += 0.0034 * b_env * math.cos(b_ang * 4.0) * math.sin(br * 58.0)
                elif not seated and 0.02 < vt < 0.38:
                    # Organic work-shirt horizontal waist tuck blousing folds above leather belt
                    w_env = math.sin(((vt - 0.02) / 0.36) * math.pi) * (1.0 - w_arm_tot)
                    fold += 0.0052 * w_env * (0.65 * math.sin(vt * 42.0 + float(p[0]) * 18.0) + 0.35)

        p_out = p + n * (local_off + fold)
        if grav_sag_y != 0.0:
            p_out[1] += grav_sag_y

        # Draped torso tailoring + masculine chest barrel plane on torso region (blended smoothly out into arms!)
        w_torso_tailor = 1.0 - w_arm_tot
        if w_torso_tailor > 0.05:
            vt = max(0.0, min(1.0, (float(p[1]) - ty_lo_w) / max(ty_hi_w - ty_lo_w, 1e-4)))
            waist_bell = math.sin(vt * math.pi)
            rx = float(p_out[0])
            rz = float(p_out[2] - z_ctr_w)
            cur_hr = math.hypot(rx, rz) + 1e-6
            min_hr = 0.156 + 0.016 * (1.0 - abs(vt - 0.36) * 1.25)
            if cur_hr < min_hr and vt < 0.84:
                push = (min_hr - cur_hr) * 0.78 * (0.45 + 0.55 * waist_bell) * w_torso_tailor
                p_out[0] += (rx / cur_hr) * push
                p_out[2] += (rz / cur_hr) * push
            if rz > 0.015 and 0.14 < vt < 0.90 and abs(rx) < 0.165:
                if not fem:
                    xn = min(1.0, abs(rx) / 0.168)
                    arch_m = 1.0 - 0.34 * (xn * xn)
                    depth_base = 0.132 + torso_off + 0.016 * math.sin(((vt - 0.14) / 0.76) * math.pi)
                    chest_env_z = depth_base * arch_m
                    wy_m = float(_smoothstep(0.14, 0.28, vt)) * (1.0 - float(_smoothstep(0.78, 0.90, vt)))
                    wx_m = 1.0 - float(_smoothstep(0.125, 0.165, abs(rx)))
                    w_m = wy_m * wx_m * w_torso_tailor
                    if rz > chest_env_z:
                        p_out[2] = z_ctr_w + rz * (1.0 - 0.96 * w_m) + chest_env_z * (0.96 * w_m)
                    else:
                        p_out[2] = z_ctr_w + rz * (1.0 - 0.84 * w_m) + chest_env_z * (0.84 * w_m)
                elif 0.20 < vt < 0.86 and abs(rx) < 0.148:
                    arch_w = math.cos((rx / 0.158) * math.pi * 0.5)
                    chest_env_z = (0.130 + 0.022 * math.sin(((vt - 0.20) / 0.66) * math.pi)) * (0.72 + 0.28 * arch_w)
                    if rz < chest_env_z:
                        blend_c = math.sin(((vt - 0.20) / 0.66) * math.pi) * (0.65 + 0.35 * arch_w) * w_torso_tailor
                        p_out[2] = z_ctr_w + rz * (1.0 - blend_c * 0.85) + chest_env_z * (blend_c * 0.85)

        bmv = bm_upper.verts.new(g2b(*p_out))
        dv = bmv[dvert_up]
        for bn, wv in w_dict.items():
            dv[BONE_IDX[bn]] = float(wv)
        vmap_up[vi] = bmv
        if not is_hand_v and not is_rolled_skin_v and p[1] > ty_lo_w + 0.015:
            clothed_smooth_verts.append(bmv)
        if w_arm_tot < 0.10:
            torso_chk_verts.append(bmv)
        if is_hand_v and proj_wr > 0.005:
            hand_verts_by_side[int(side_s)].append(float(p_out[1]))

    # Create ALL faces of the continuous torso+sleeve+elbow+forearm+hand mesh sharing exact vmap_up vertices!
    for f in upper_body_faces:
        c = v_posed[f].mean(axis=0)
        a_tags = arm_side_tag[f]
        if np.sum(a_tags == 1) >= 2:
            side_f = 1
        elif np.sum(a_tags == -1) >= 2:
            side_f = -1
        else:
            side_f = 0

        if side_f == 0:
            f_mat = torso_mat_i
            uv_mode = "torso"
        else:
            el_f = l_el if side_f > 0 else r_el
            ha_f = l_hand if side_f > 0 else r_hand
            fa_dir_f = l_fa_u if side_f > 0 else r_fa_u
            proj_el_f = float(np.dot(c - el_f, fa_dir_f))
            proj_wr_f = float(np.dot(c - ha_f, fa_dir_f))
            dist_h_f = float(np.linalg.norm(c - ha_f))
            is_hand_f = (proj_wr_f > -0.022 if seated else proj_wr_f > -0.018) or dist_h_f < 0.046
            if is_hand_f:
                f_mat = hand_mat_i
                uv_mode = "hand"
            elif rolled and proj_el_f > 0.016:
                f_mat = skin_i
                uv_mode = "skin"
            else:
                f_mat = sleeve_i
                uv_mode = "sleeve"

        try:
            bf = bm_upper.faces.new([vmap_up[vi] for vi in f])
            bf.material_index = f_mat
            bf.smooth = True
            for lp, vi in zip(bf.loops, f):
                p = v_posed[vi]
                if uv_mode == "torso":
                    lp[uv_up].uv = torso_uv_fn(p, vi)
                elif uv_mode == "hand":
                    lp[uv_up].uv = (float(p[0]) * 5.0 + 0.5, float(p[1]) * 5.0 + 0.5)
                elif uv_mode == "skin":
                    lp[uv_up].uv = (float(p[0]) * 4.0 + 0.5, float(p[1]) * 4.0 + 0.5)
                else:
                    # Normalized arm-space sleeve UV: u=azimuth around sleeve [0..1], v=0.0 at wrist -> 0.50 at elbow -> 1.0 at shoulder!
                    # Aligns directional elbow-bend compression creases & shoulder-cap seam puckering directly onto every sleeve!
                    sh_f = l_sh if side_f > 0 else r_sh
                    el_f = l_el if side_f > 0 else r_el
                    ha_f = l_hand if side_f > 0 else r_hand
                    up_dir_f = l_up_u if side_f > 0 else r_up_u
                    fa_dir_f = l_fa_u if side_f > 0 else r_fa_u
                    up_len = max(float(np.linalg.norm(el_f - sh_f)), 0.15)
                    fa_len = max(float(np.linalg.norm(ha_f - el_f)), 0.15)
                    proj_el_v = float(np.dot(p - el_f, fa_dir_f))
                    if proj_el_v <= 0.0:
                        proj_sh_v = float(np.dot(p - sh_f, up_dir_f))
                        v_arm = 0.50 + 0.50 * max(0.0, min(1.0, 1.0 - proj_sh_v / up_len))
                        axis_pt = sh_f + up_dir_f * max(0.0, min(up_len, proj_sh_v))
                    else:
                        v_arm = 0.50 * max(0.0, min(1.0, 1.0 - proj_el_v / fa_len))
                        axis_pt = el_f + fa_dir_f * max(0.0, min(fa_len, proj_el_v))
                    rad_v = p - axis_pt
                    u_arm = (math.atan2(float(rad_v[0]) * side_f, float(rad_v[2])) / (2.0 * math.pi) + 0.5)
                    lp[uv_up].uv = (u_arm, v_arm)
        except ValueError:
            pass

    # Gentle cloth relaxation ONLY on clothed interior vertices (keeps hands crisp and chest plane flat!)
    smooth_int = [v for v in clothed_smooth_verts if not v.is_boundary]
    if smooth_int:
        for _ in range(4):
            bmesh.ops.smooth_vert(bm_upper, verts=smooth_int, factor=0.38, use_axis_x=True, use_axis_y=True, use_axis_z=False)

    # Round 13: 1-level subdivision on clothed sleeves (full sleeves on seated execs; elbow/forearm bend zone on standing workers) + real Blender 5.2 CLOTH physics drape!
    sleeve_faces_sub = [f for f in bm_upper.faces if f.material_index == sleeve_i]
    if seated:
        sleeve_edges_sub = list({e for f in sleeve_faces_sub for e in f.edges if all(lf.material_index == sleeve_i for lf in e.link_faces)})
    elif not rolled:
        sleeve_edges_sub = []
        for e in {e for f in sleeve_faces_sub for e in f.edges if all(lf.material_index == sleeve_i for lf in e.link_faces)}:
            mc = 0.5 * (e.verts[0].co + e.verts[1].co)
            pg = np.array([float(mc.x), float(mc.z), float(-mc.y)], dtype=np.float32)
            el_e = l_el if pg[0] >= 0.0 else r_el
            fa_e = l_fa_u if pg[0] >= 0.0 else r_fa_u
            if abs(float(np.dot(pg - el_e, fa_e))) < 0.135:
                sleeve_edges_sub.append(e)
    else:
        sleeve_edges_sub = []
    if sleeve_edges_sub:
        bmesh.ops.subdivide_edges(
            bm_upper,
            edges=sleeve_edges_sub,
            cuts=1,
            use_grid_fill=True,
            smooth=0.0,
        )
        bm_upper.verts.ensure_lookup_table()
        for f in bm_upper.faces:
            if f.material_index == sleeve_i:
                f.smooth = True
        sl_int = [v for v in bm_upper.verts if (not v.is_boundary) and v.link_faces and all(lf.material_index == sleeve_i for lf in v.link_faces)]
        if sl_int:
            for _ in range(2):
                bmesh.ops.smooth_vert(bm_upper, verts=sl_int, factor=0.34, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    # Real Blender 5.2 CLOTH physics simulation on bm_upper clothed sleeves & standing waist blousing!
    # Hands, bare rolled forearms, neck rim, and upper masculine chest are pinned at 1.0 (zero hand height drift!)
    bm_upper.verts.ensure_lookup_table()
    up_is_sleeve = [
        (not v.is_boundary) and bool(v.link_faces) and all(lf.material_index == sleeve_i for lf in v.link_faces)
        for v in bm_upper.verts
    ]
    up_is_torso = [
        (not v.is_boundary) and bool(v.link_faces) and all(lf.material_index == torso_mat_i for lf in v.link_faces)
        for v in bm_upper.verts
    ]
    def _upper_cloth_pin(v_idx, co_g, nrm_g):
        if up_is_sleeve[v_idx]:
            side_sv = 1.0 if co_g[0] >= 0.0 else -1.0
            sh_sv = l_sh if side_sv > 0 else r_sh
            ha_sv = l_hand if side_sv > 0 else r_hand
            fa_sv = l_fa_u if side_sv > 0 else r_fa_u
            d_sh = math.sqrt((co_g[0] - float(sh_sv[0])) ** 2 + (co_g[1] - float(sh_sv[1])) ** 2 + (co_g[2] - float(sh_sv[2])) ** 2)
            p_wr = (co_g[0] - float(ha_sv[0])) * float(fa_sv[0]) + (co_g[1] - float(ha_sv[1])) * float(fa_sv[1]) + (co_g[2] - float(ha_sv[2])) * float(fa_sv[2])
            if d_sh < 0.068 or p_wr > -0.072:
                return 0.98
            # Top of arm softly tethered (0.36), underside & elbow crook free (0.06) to hang & crease under gravity!
            top_w = max(0.0, float(nrm_g[1])) * 0.34
            return max(0.06, 0.10 + top_w)
        if (not seated) and up_is_torso[v_idx]:
            vt_u = (co_g[1] - ty_lo_w) / max(ty_hi_w - ty_lo_w, 1e-4)
            # Allow lower work-shirt waist (0.04 < vt < 0.32) to blouse organically above belt while locking chest!
            if 0.04 < vt_u < 0.32:
                return 0.24
            return 1.0
        return 1.0

    sleeve_disp = simulate_cloth_on_bmesh(
        bm_upper,
        collider_verts_g=v_posed,
        collider_faces=upper_body_faces,
        pin_weight_fn=_upper_cloth_pin,
        fabric="wool" if seated else "cotton",
        frames=10,
        blend_factor=0.82,
        max_disp=0.022,
        collision_thickness=0.0042,
        label=f"{cfg['name']}_sleeves",
    )

    # Post-cloth-sim crisp 3D diagonal elbow-bend compression creases & shoulder-cap drape pleats on subdivided sleeves!
    bm_upper.verts.ensure_lookup_table()
    bm_upper.normal_update()
    sl_int_post = [v for v in bm_upper.verts if (not v.is_boundary) and v.link_faces and all(lf.material_index == sleeve_i for lf in v.link_faces)]
    for sv in sl_int_post:
        pg = np.array([float(sv.co.x), float(sv.co.z), float(-sv.co.y)], dtype=np.float32)
        side_sv = 1.0 if pg[0] >= 0.0 else -1.0
        sh_sv = l_sh if side_sv > 0 else r_sh
        el_sv = l_el if side_sv > 0 else r_el
        ha_sv = l_hand if side_sv > 0 else r_hand
        fa_sv = l_fa_u if side_sv > 0 else r_fa_u
        pe_sv = float(np.dot(pg - el_sv, fa_sv))
        pw_sv = float(np.dot(pg - ha_sv, fa_sv))
        ng = np.array([float(sv.normal.x), float(sv.normal.z), float(-sv.normal.y)], dtype=np.float32)
        disp = 0.0
        # Real protruding 3D diagonal elbow-crook compression pleats (breaks smooth cylinder silhouette!)
        if abs(pe_sv) < 0.105:
            env_e = math.exp(-((pe_sv / 0.052) ** 2))
            inner_w = max(0.28, float(ng[2]) * 0.72 + 0.44)
            disp += (0.0044 if seated else 0.0038) * env_e * inner_w * math.sin(pe_sv * 94.0 + float(pg[0]) * side_sv * 28.0)
        # Soft fabric bunching crease right above wrist cuff
        if (not rolled) and -0.095 < pw_sv < -0.028:
            env_w = math.sin(((pw_sv + 0.095) / 0.067) * math.pi)
            disp += 0.0026 * env_w * math.sin(pw_sv * 115.0 + float(pg[1]) * 26.0)
        # Subtle upper-arm shoulder-cap drape ripples
        d_sh_sv = float(np.linalg.norm(pg - sh_sv))
        if d_sh_sv < 0.13:
            env_s = math.exp(-(((d_sh_sv - 0.055) / 0.044) ** 2))
            disp += 0.0024 * env_s * math.sin(float(pg[2]) * 52.0 + float(pg[1]) * 36.0)
        if abs(disp) > 1e-5:
            sv.co += sv.normal * disp

    # Measure character's anatomical neck geometry at BOTH collarbone base & mid-neck (eliminates ALL neck collar gaps!)
    neck_ring_pts = v_posed[h_vids]
    neck_ring_pts = neck_ring_pts[np.abs(neck_ring_pts[:, 1] - neck_y_w) < 0.022]
    if len(neck_ring_pts) >= 6:
        r_neck_x = float(np.percentile(np.abs(neck_ring_pts[:, 0]), 94))
        r_neck_z = float(np.percentile(np.abs(neck_ring_pts[:, 2] - neck_z_w), 94))
    else:
        r_neck_x, r_neck_z = (0.064 if not fem else 0.056), (0.064 if not fem else 0.056)
    mid_neck_pts = v_posed[h_vids]
    mid_neck_pts = mid_neck_pts[np.abs(mid_neck_pts[:, 1] - (neck_y_w + 0.008)) < 0.016]
    if len(mid_neck_pts) >= 6:
        neck_z_actual = float(np.median(mid_neck_pts[:, 2]))
        r_neck_mid_x = float(np.percentile(np.abs(mid_neck_pts[:, 0]), 82))
        r_neck_mid_z = float(np.percentile(np.abs(mid_neck_pts[:, 2] - neck_z_actual), 82))
    else:
        neck_z_actual = neck_z_w
        r_neck_mid_x = r_neck_x * 0.88
        r_neck_mid_z = r_neck_z * 0.88

    # Slice ONLY the inner neck cylinder cleanly above collarbone so shoulder tops stay 100% solid (ZERO dark shoulder holes!)
    neck_cut_rad = r_neck_x + 0.022
    neck_cut_faces = [
        f for f in bm_upper.faces
        if f.calc_center_median().z > neck_y_w - 0.055 and abs(f.calc_center_median().x) < neck_cut_rad
    ]
    if neck_cut_faces:
        nc_edges = list({e for f in neck_cut_faces for e in f.edges})
        nc_verts = list({v for f in neck_cut_faces for v in f.verts})
        bmesh.ops.bisect_plane(
            bm_upper,
            geom=nc_verts + nc_edges + neck_cut_faces,
            plane_co=g2b(0.0, neck_y_w + (0.002 if seated else -0.004), neck_z_actual),
            plane_no=g2b(0.0, 1.0, 0.20 if seated else 0.30),
            clear_outer=True,
        )

    # Rolled work-shirt folded cuff bands, structured trades jacket cuffs, OR tailored executive sleeve + dress-shirt cuffs!
    for side_s, tag, sh_p, el_p, ha_p, fa_u in (
        (+1.0, "l", l_sh, l_el, l_hand, l_fa_u),
        (-1.0, "r", r_sh, r_el, r_hand, r_fa_u),
    ):
        fa_bn = "forearm_" + tag
        ar_bn = "arm_" + tag
        if rolled:
            # Round 13: Clean folded 3D rolled-sleeve cuff band covering MakeHuman's diagonal face cutoff cleanly!
            prev_vs = set(bm_upper.verts)
            # Build orthonormal frame around forearm axis fa_u
            up_ref = np.array([0.0, 1.0, 0.0], dtype=np.float32)
            u_ax = np.cross(fa_u, up_ref)
            if float(np.linalg.norm(u_ax)) < 1e-4:
                u_ax = np.array([1.0, 0.0, 0.0], dtype=np.float32)
            u_ax = u_ax / float(np.linalg.norm(u_ax))
            v_ax = np.cross(fa_u, u_ax)
            v_ax = v_ax / max(float(np.linalg.norm(v_ax)), 1e-6)
            # Measure local forearm radius right at proj_el = 0.015
            fa_pts = v_posed[(arm_side_tag == int(side_s))]
            fa_pe = np.dot(fa_pts - el_p[None, :], fa_u)
            ring_sub = fa_pts[(fa_pe > -0.010) & (fa_pe < 0.036)]
            if len(ring_sub) >= 6:
                rel_r = ring_sub - (el_p[None, :] + fa_pe[(fa_pe > -0.010) & (fa_pe < 0.036)][:, None] * fa_u[None, :])
                r_fa_loc = float(np.percentile(np.linalg.norm(rel_r, axis=1), 85))
            else:
                r_fa_loc = 0.044
            roll_rings = []
            for s_off, rad_sc, wrinkle_a in (
                (-0.008, 1.04, 0.0012),
                ( 0.006, 1.18, 0.0022),
                ( 0.022, 1.20, 0.0020),
                ( 0.034, 1.16, 0.0014),
                ( 0.036, 0.96, 0.0000),
            ):
                ctr_r = el_p + fa_u * s_off
                ring = []
                for k_i in range(20):
                    th = 2.0 * math.pi * k_i / 20.0
                    rr = (r_fa_loc + 0.003) * rad_sc + wrinkle_a * math.sin(th * 5.0 + s_off * 60.0)
                    pt_r = ctr_r + (u_ax * math.cos(th) + v_ax * math.sin(th)) * rr
                    ring.append((float(pt_r[0]), float(pt_r[1]), float(pt_r[2])))
                roll_rings.append(ring)
            bm_add_loft(bm_upper, roll_rings, mat_idx=sleeve_i, cap_start=False, cap_end=False, uv_u_scale=1.4, uv_v_scale=0.35)
            dvert_r = bm_upper.verts.layers.deform.verify()
            for rv in new_bm_verts_since(bm_upper, prev_vs):
                pg_r = np.array([float(rv.co.x), float(rv.co.z), float(-rv.co.y)], dtype=np.float32)
                pe_r = float(np.dot(pg_r - el_p, fa_u))
                w_el = float(_smoothstep(-0.044, 0.046, pe_r))
                dv = rv[dvert_r]
                dv.clear()
                if w_el >= 0.995:
                    dv[BONE_IDX[fa_bn]] = 1.0
                elif w_el <= 0.005:
                    dv[BONE_IDX[ar_bn]] = 1.0
                else:
                    dv[BONE_IDX[fa_bn]] = w_el
                    dv[BONE_IDX[ar_bn]] = 1.0 - w_el
        elif seated and cfg.get("cuff_mat"):
            prev_vs = set(bm_upper.verts)
            c_rad = 0.028 if fem else 0.032
            # 1. Seamless tailored wool jacket sleeve cuff overlapping cleanly into forearm sleeve (ZERO wrist skin or shirt bleed!)
            bm_cyl_g(bm_upper, tuple(ha_p - fa_u * 0.062), tuple(ha_p - fa_u * 0.022), c_rad * 1.24, c_rad * 1.26, segs=24, mat_idx=sleeve_i)
            out_dir = np.cross(fa_u, np.array([0.0, 1.0, 0.0], dtype=np.float32))
            ol = float(np.linalg.norm(out_dir))
            out_dir = (out_dir / ol) if ol > 1e-5 else np.array([side_s, 0.0, 0.0], dtype=np.float32)
            if float(out_dir[0]) * side_s < 0.0:
                out_dir = -out_dir
            for b_off in (0.030, 0.042):
                bp = ha_p - fa_u * b_off + out_dir * (c_rad * 1.26)
                bm_cyl_g(bm_upper, tuple(bp - out_dir * 0.001), tuple(bp + out_dir * 0.0024), 0.0040, 0.0036, segs=10, mat_idx=horn_btn_i)
            # 2. Crisp tailored 3D white/blue/ivory dress-shirt cuff peeking 1.1cm cleanly beyond jacket sleeve hem!
            bm_cyl_g(bm_upper, tuple(ha_p - fa_u * 0.028), tuple(ha_p - fa_u * 0.011), c_rad * 1.05, c_rad * 1.02, segs=24, mat_idx=mi[cfg["cuff_mat"]])
            set_bm_verts_weight(bm_upper, new_bm_verts_since(bm_upper, prev_vs), fa_bn, 1.0)
        elif not seated:
            # Crisp 3D ribbed or hemmed work-jacket/hoodie wrist cuffs on long-sleeved workers (100% forearm-skinned, zero skin poke!)
            prev_vs = set(bm_upper.verts)
            cuff_m = mi["hoodie_rib_charcoal"] if cfg["name"] == "worker_mechanic" else (
                mi["hoodie_rib_navy"] if cfg["name"] == "worker_packer" else sleeve_i
            )
            bm_cyl_g(bm_upper, tuple(ha_p - fa_u * 0.052), tuple(ha_p - fa_u * 0.014), 0.039, 0.034, segs=20, mat_idx=cuff_m)
            set_bm_verts_weight(bm_upper, new_bm_verts_since(bm_upper, prev_vs), fa_bn, 1.0)

    # ---- Round 6/7 Sculpted 3D Outerwear Helpers (Physical Thickness, Shadow Crevices & Zero-Tear Weight Transfer!) ----
    def transfer_bm_upper_weights(bm_target, verts_slice, prefer_torso_inside_x=None, torso_shell_only=True):
        dvert_t = bm_target.verts.layers.deform.verify()
        for v in verts_slice:
            p_g = np.array([float(v.co.x), float(v.co.z), float(-v.co.y)], dtype=np.float32)
            dv = v[dvert_t]
            dv.clear()
            if prefer_torso_inside_x is not None and abs(float(p_g[0])) < prefer_torso_inside_x:
                dv[BONE_IDX["torso"]] = 1.0
                continue
            w_d = eval_upper_bone_weights(p_g, vi_hint=None, torso_shell_only=torso_shell_only)
            for bn, wv in w_d.items():
                dv[BONE_IDX[bn]] = float(wv)

    def extrude_shell_rim(bm_shell, depth_m=0.0060, rim_mat_idx=None, z_center=0.0, smooth_rim=False):
        """Extrude open boundary edges inward toward the torso by depth_m to create real physical cloth edge thickness!"""
        b_edges = [e for e in bm_shell.edges if e.is_boundary]
        if not b_edges:
            return
        uv_l = bm_shell.loops.layers.uv.verify()
        v_in_map = {}
        for e in b_edges:
            for v in e.verts:
                if v not in v_in_map:
                    # Blender space: x=gx, y=-gz, z=gy -> inward horizontal direction points to (0, -z_center, v.co.z)
                    in_v = Vector((-float(v.co.x), -float(z_center) - float(v.co.y), 0.0))
                    il = in_v.length
                    if il > 1e-5:
                        in_v = in_v / il
                    else:
                        in_v = Vector((0.0, 1.0, 0.0))
                    v_in_map[v] = bm_shell.verts.new(v.co + in_v * depth_m)
        for e in b_edges:
            v0, v1 = e.verts[0], e.verts[1]
            # Match parent face winding so rim face normal faces outward cleanly
            src_mat = e.link_faces[0].material_index if e.link_faces else 0
            m_use = rim_mat_idx if rim_mat_idx is not None else src_mat
            try:
                f = bm_shell.faces.new((v0, v1, v_in_map[v1], v_in_map[v0]))
                f.material_index = m_use
                f.smooth = smooth_rim
                for lp in f.loops:
                    lp[uv_l].uv = (0.5, 0.5)
            except ValueError:
                pass
        bmesh.ops.recalc_face_normals(bm_shell, faces=bm_shell.faces)

    def query_front_z(pts_g, qx, qy, z_ctr_ref, fallback_z, win=0.036):
        if pts_g is None or len(pts_g) == 0:
            return fallback_z
        m = (np.abs(pts_g[:, 0] - qx) < win) & (np.abs(pts_g[:, 1] - qy) < win) & (pts_g[:, 2] > z_ctr_ref)
        sub = pts_g[m]
        if len(sub):
            return float(np.percentile(sub[:, 2], 90))
        return fallback_z

    def add_conformed_3d_pocket(bm_target, surf_pts, z_ctr_ref, cx, cy, w, h, thick, mat_idx,
                                flap_mat_idx=None, flap_h=0.0, btn_mat_idx=None, tilt_rad=0.0,
                                welt_only=False, pocket_square_idx=None):
        """Sculpt a curved 3D pocket / welt / beveled flap conformed flush onto the outer jacket or vest front surface."""
        uv_l = bm_target.loops.layers.uv.verify()
        fb_z = float(v_posed[t_vids, 2].max() + 0.022)
        nx_st = 4
        ny_st = 2 if welt_only else 3
        hw, hh = w * 0.5, h * 0.5
        c_t, s_t = math.cos(tilt_rad), math.sin(tilt_rad)

        def build_curved_slab(y_center, slab_h, slab_w, z_base_off, slab_thick, m_idx):
            shw, shh = slab_w * 0.5, slab_h * 0.5
            f_grid, b_grid = [], []
            created = []
            for iy in range(ny_st):
                vy = (iy / max(1, ny_st - 1) - 0.5) * 2.0 * shh
                f_row, b_row = [], []
                for ix in range(nx_st):
                    vx = (ix / max(1, nx_st - 1) - 0.5) * 2.0 * shw
                    px = cx + vx * c_t - vy * s_t
                    py = y_center + vx * s_t + vy * c_t
                    pz = query_front_z(surf_pts, px, py, z_ctr_ref, fb_z, win=0.032) + z_base_off
                    vf = bm_target.verts.new(g2b(px, py, pz + slab_thick))
                    vb = bm_target.verts.new(g2b(px, py, pz - 0.0025))
                    f_row.append(vf)
                    b_row.append(vb)
                    created.extend((vf, vb))
                f_grid.append(f_row)
                b_grid.append(b_row)
            # Front face
            for iy in range(ny_st - 1):
                for ix in range(nx_st - 1):
                    try:
                        f = bm_target.faces.new((f_grid[iy][ix], f_grid[iy][ix + 1], f_grid[iy + 1][ix + 1], f_grid[iy + 1][ix]))
                        f.material_index = m_idx
                        f.smooth = True
                        for lp in f.loops:
                            lp[uv_l].uv = (0.5, 0.5)
                    except ValueError:
                        pass
            # Perimeter beveled edge walls (top, bottom, left, right)
            for ix in range(nx_st - 1):
                for q in (
                    (f_grid[0][ix + 1], f_grid[0][ix], b_grid[0][ix], b_grid[0][ix + 1]),
                    (f_grid[-1][ix], f_grid[-1][ix + 1], b_grid[-1][ix + 1], b_grid[-1][ix]),
                ):
                    try:
                        f = bm_target.faces.new(q)
                        f.material_index = m_idx
                        f.smooth = False
                        for lp in f.loops:
                            lp[uv_l].uv = (0.5, 0.5)
                    except ValueError:
                        pass
            for iy in range(ny_st - 1):
                for q in (
                    (f_grid[iy][0], f_grid[iy + 1][0], b_grid[iy + 1][0], b_grid[iy][0]),
                    (f_grid[iy + 1][-1], f_grid[iy][-1], b_grid[iy][-1], b_grid[iy + 1][-1]),
                ):
                    try:
                        f = bm_target.faces.new(q)
                        f.material_index = m_idx
                        f.smooth = False
                        for lp in f.loops:
                            lp[uv_l].uv = (0.5, 0.5)
                    except ValueError:
                        pass
            return created

        all_vs = []
        if welt_only:
            all_vs.extend(build_curved_slab(cy, h, w, 0.0005, thick, mat_idx))
            if pocket_square_idx is not None:
                # Crisp folded linen pocket square peeking 6mm cleanly above the angled breast welt!
                all_vs.extend(build_curved_slab(cy + h * 0.72, 0.011, w * 0.76, -0.0006, 0.0032, pocket_square_idx))
            return all_vs

        all_vs.extend(build_curved_slab(cy, h, w, 0.0005, thick, mat_idx))
        if flap_h > 0.0:
            fm = flap_mat_idx if flap_mat_idx is not None else mat_idx
            all_vs.extend(build_curved_slab(cy + hh - flap_h * 0.42, flap_h, w * 1.04, thick * 0.65, 0.0038, fm))
            if btn_mat_idx is not None:
                prev_b = set(bm_target.verts)
                bz = query_front_z(surf_pts, cx, cy + hh - flap_h * 0.52, z_ctr_ref, fb_z, win=0.030) + thick + 0.0042
                bm_cyl_g(bm_target, (cx, cy + hh - flap_h * 0.52, bz - 0.001), (cx, cy + hh - flap_h * 0.52, bz + 0.0024), 0.0048, 0.0042, segs=10, mat_idx=btn_mat_idx)
                all_vs.extend(new_bm_verts_since(bm_target, prev_b))
        return all_vs

    def add_notched_suit_lapels(bm_target, surf_pts, neck_y, neck_z, z_ctr_ref, mat_idx, fem_flag=False):
        """
        Sleek rolled 3D notched suit lapels with crisp tailored gorge V-notch smoothly merging into jacket collar!
        """
        uv_l = bm_target.loops.layers.uv.verify()
        s = 0.88 if fem_flag else 1.00
        fb_z = float(v_posed[t_vids, 2].max() + 0.025)
        created_vs = []

        def emit_rolled_strip(stations, side_sign):
            rings = []
            for (px_a, py, is_b, odx_a, ody, odz, w, thk) in stations:
                px = side_sign * px_a
                odx = side_sign * odx_a
                if is_b:
                    ang_r = math.sqrt(max(0.0, (r_neck_x + 0.015) ** 2 - min((r_neck_x + 0.014) ** 2, px * px)))
                    pz = neck_z - ang_r
                else:
                    pz = query_front_z(surf_pts, px, py, z_ctr_ref, fb_z, win=0.036) + 0.0008
                ov = Vector((odx, ody, odz)).normalized()
                nv = Vector((px * 0.42, 0.12, -0.90 if is_b else 0.90)).normalized()
                p0 = (px - ov.x * 0.003, py - ov.y * 0.003, pz - nv.z * 0.004)
                p1 = (px + nv.x * thk, py + nv.y * thk, pz + nv.z * thk)
                p2 = (px + ov.x * (w * 0.55) + nv.x * (thk * 0.84), py + ov.y * (w * 0.55) + nv.y * (thk * 0.84), pz + ov.z * (w * 0.55) + nv.z * (thk * 0.84))
                p3 = (px + ov.x * w + nv.x * (thk * 0.30), py + ov.y * w + nv.y * (thk * 0.30), pz + ov.z * w + nv.z * (thk * 0.30))
                p4 = (px + ov.x * w - nv.x * 0.003, py + ov.y * w - nv.y * 0.003, pz + ov.z * w - nv.z * 0.003)
                ring = [bm_target.verts.new(g2b(*q)) for q in (p0, p1, p2, p3, p4)]
                rings.append(ring)
                created_vs.extend(ring)
            n_st = len(rings)
            for i in range(n_st - 1):
                r0, r1 = rings[i], rings[i + 1]
                v0, v1 = i / max(1, n_st - 1), (i + 1) / max(1, n_st - 1)
                for k in range(5):
                    kn = (k + 1) % 5
                    q = (r0[k], r0[kn], r1[kn], r1[k])
                    try:
                        f = bm_target.faces.new(q if side_sign > 0 else tuple(reversed(q)))
                        f.material_index = mat_idx
                        f.smooth = True
                        f.loops[0][uv_l].uv = (k * 0.2, v0 * 2.5)
                        f.loops[1][uv_l].uv = (kn * 0.2, v0 * 2.5)
                        f.loops[2][uv_l].uv = (kn * 0.2, v1 * 2.5)
                        f.loops[3][uv_l].uv = (k * 0.2, v1 * 2.5)
                    except ValueError:
                        pass
            for r_end, flip in ((rings[0], side_sign > 0), (rings[-1], side_sign < 0)):
                try:
                    f = bm_target.faces.new(tuple(reversed(r_end)) if flip else tuple(r_end))
                    f.material_index = mat_idx
                    f.smooth = True
                except ValueError:
                    pass

        # Continuous sleek notched lapel (button stance -> wide tailored peak -> crisp V-notch -> snug collar merge!)
        top_x = (r_neck_mid_x + 0.003) if not fem_flag else (r_neck_mid_x + 0.002)
        lapel_stations = [
            (0.007 * s, neck_y - 0.258, False, 1.00,  0.00, -0.08, 0.012 * s, 0.0052),
            (0.025 * s, neck_y - 0.205, False, 0.96, -0.04, -0.18, 0.028 * s, 0.0064),
            (0.044 * s, neck_y - 0.145, False, 0.91, -0.06, -0.28, 0.041 * s, 0.0070),
            (0.054 * s, neck_y - 0.095, False, 0.87, -0.08, -0.35, 0.043 * s, 0.0068),
            # Sharp tailored gorge V-notch step!
            (min(0.058 * s, top_x), neck_y - 0.072, False, 0.86, -0.06, -0.38, 0.020 * s, 0.0054),
            # Sleek tapered collar melting seamlessly into wrapped snug jacket collar (ZERO daylight gap!)
            (min(0.060 * s, top_x + 0.002), neck_y - 0.046, False, 0.88, -0.08, -0.40, 0.020 * s, 0.0038),
            (top_x + 0.001, neck_y - 0.020, False, 0.88, -0.12, -0.44, 0.011 * s, 0.0022),
        ]
        for se in (-1.0, 1.0):
            emit_rolled_strip(lapel_stations, se)
        return created_vs

    def add_3d_silk_necktie(bm_target, shirt_pts, neck_y, neck_z, z_ctr_ref, tie_mat_idx):
        """
        Sculpted 3D silk necktie: trapezoidal Windsor knot nestled tightly between the folded shirt collar wings
        + real 3D center tie dimple + 10-station tapered hanging blade conforming cleanly over the recessed shirt placket!
        """
        uv_l = bm_target.loops.layers.uv.verify()
        fb_z = float(v_posed[t_vids, 2].max() + 0.018)
        created_vs = []

        # 1. Sculpted 3D Windsor Knot (tucked snugly inside shirt collar opening -> ZERO top-edge poke-out!)
        knot_z0 = neck_z + r_neck_z + 0.0035
        knot_rings = []
        for y_off, hw, dz, dimple in (
            (-0.013, 0.0155, 0.0082, 0.0000),
            (-0.023, 0.0148, 0.0096, 0.0008),
            (-0.035, 0.0120, 0.0088, 0.0020),
            (-0.046, 0.0106, 0.0076, 0.0026),
        ):
            py = neck_y + y_off
            pz = max(knot_z0, query_front_z(shirt_pts, 0.0, py, z_ctr_ref, fb_z, win=0.028) + 0.002)
            # 8-point rounded cross-section with a real recessed front center dimple!
            ring_pts = [
                (0.0,         py, pz + dz - dimple),
                (hw * 0.55,   py, pz + dz * 0.96),
                (hw,          py, pz + dz * 0.42),
                (hw * 0.85,   py, pz - 0.0020),
                (0.0,         py, pz - 0.0025),
                (-hw * 0.85,  py, pz - 0.0020),
                (-hw,         py, pz + dz * 0.42),
                (-hw * 0.55,  py, pz + dz * 0.96),
            ]
            r_vs = [bm_target.verts.new(g2b(*q)) for q in ring_pts]
            knot_rings.append(r_vs)
            created_vs.extend(r_vs)

        # 2. Contoured 10-Station Tapered Hanging Tie Blade (tucking cleanly BEHIND the buttoned jacket V-closure!)
        blade_rings = [knot_rings[-1]]
        n_blade = 9
        for k in range(1, n_blade + 1):
            t = k / float(n_blade)
            py = (neck_y - 0.046) - t * 0.214
            hw = (0.0115 + 0.0180 * (t ** 0.82)) * (1.0 - 0.35 * float(_smoothstep(0.75, 1.0, t)))
            dimple = 0.0024 * math.exp(-((t / 0.34) ** 2))
            # Smoothly recede tie thickness & Z inside the buttoned jacket at bottom 25% (ZERO poke-through at button!)
            tuck_t = float(_smoothstep(0.70, 1.0, t))
            dz = 0.0050 * (1.0 - 0.45 * tuck_t)
            tuck_z = -0.0055 * tuck_t
            pz = query_front_z(shirt_pts, 0.0, py, z_ctr_ref, fb_z, win=0.032) + 0.0020 + tuck_z
            pz_l = query_front_z(shirt_pts, hw * 0.75, py, z_ctr_ref, pz, win=0.030) + 0.0014 + tuck_z
            pz_r = query_front_z(shirt_pts, -hw * 0.75, py, z_ctr_ref, pz, win=0.030) + 0.0014 + tuck_z
            pz_c = max(pz, 0.5 * (pz_l + pz_r) + 0.0008)
            ring_pts = [
                (0.0,        py, pz_c + dz - dimple),
                (hw * 0.52,  py, pz_c + dz * 0.94),
                (hw,         py, pz_l + dz * 0.32),
                (hw * 0.88,  py, pz_l - 0.0016),
                (0.0,        py, pz_c - 0.0020),
                (-hw * 0.88, py, pz_r - 0.0016),
                (-hw,        py, pz_r + dz * 0.32),
                (-hw * 0.52, py, pz_c + dz * 0.94),
            ]
            r_vs = [bm_target.verts.new(g2b(*q)) for q in ring_pts]
            blade_rings.append(r_vs)
            created_vs.extend(r_vs)

        all_rings = knot_rings + blade_rings[1:]
        n_r = len(all_rings)
        for i in range(n_r - 1):
            r0, r1 = all_rings[i], all_rings[i + 1]
            v0, v1 = i / max(1, n_r - 1), (i + 1) / max(1, n_r - 1)
            for k in range(8):
                kn = (k + 1) % 8
                try:
                    f = bm_target.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
                    f.material_index = tie_mat_idx
                    f.smooth = True
                    f.loops[0][uv_l].uv = (k / 8.0, v0 * 3.0)
                    f.loops[1][uv_l].uv = (kn / 8.0, v0 * 3.0)
                    f.loops[2][uv_l].uv = (kn / 8.0, v1 * 3.0)
                    f.loops[3][uv_l].uv = (k / 8.0, v1 * 3.0)
                except ValueError:
                    pass
        for r_end, flip in ((all_rings[0], True), (all_rings[-1], False)):
            try:
                f = bm_target.faces.new(tuple(reversed(r_end)) if flip else tuple(r_end))
                f.material_index = tie_mat_idx
                f.smooth = True
            except ValueError:
                pass
        return created_vs

    def add_draped_blouse_collar(bm_target, shirt_pts, neck_y, neck_z, z_ctr_ref, mat_idx):
        """Snug recessed silk blouse inner collar band closing any neck-to-blazer gap cleanly on female executives."""
        return add_open_collar(
            bm_target, 0.0, neck_y - 0.014, neck_z,
            r_neck_mid_x + 0.0018, r_neck_mid_z + 0.0018, 0.009, mat_idx,
            front_gap_deg=44.0, skirt_scale=1.08, inner_scale=0.92, skirt_drop=-0.036,
        )

    def add_3d_hoodie_hood(bm_target, neck_y, neck_z, z_ctr_ref, mat_idx, string_mat_idx):
        """Sculpted 3D draped hoodie hood resting naturally behind the neck/shoulders + front drawstring cords."""
        uv_l = bm_target.loops.layers.uv.verify()
        created_vs = []
        n_arc = 18
        # Draped hood folded down over upper back behind the neck (110 deg..250 deg behind neck!)
        rows_spec = [
            (neck_y - 0.006, r_neck_x + 0.022, r_neck_z + 0.024, -0.004),
            (neck_y - 0.026, r_neck_x + 0.048, r_neck_z + 0.056, -0.020),
            (neck_y - 0.068, r_neck_x + 0.056, r_neck_z + 0.070, -0.030),
            (neck_y - 0.105, r_neck_x + 0.040, r_neck_z + 0.052, -0.024),
            (neck_y - 0.088, r_neck_x + 0.024, r_neck_z + 0.032, -0.012),
        ]
        th0, th1 = math.radians(78.0), math.radians(282.0)
        h_rows = []
        for (ry, rx, rz, z_off) in rows_spec:
            row = []
            for ai in range(n_arc + 1):
                t = ai / float(n_arc)
                th = th0 + t * (th1 - th0)
                back_bell = math.sin(t * math.pi)
                x = rx * math.sin(th)
                z = neck_z + z_off * back_bell + rz * math.cos(th)
                y = ry - 0.022 * back_bell
                nv = bm_target.verts.new(g2b(x, y, z))
                row.append(nv)
                created_vs.append(nv)
            h_rows.append(row)
        for ri in range(len(h_rows) - 1):
            r0, r1 = h_rows[ri], h_rows[ri + 1]
            for ai in range(n_arc):
                try:
                    f = bm_target.faces.new((r0[ai], r0[ai + 1], r1[ai + 1], r1[ai]))
                    f.material_index = mat_idx
                    f.smooth = True
                    for lp in f.loops:
                        lp[uv_l].uv = (ai / float(n_arc), ri / 4.0)
                except ValueError:
                    pass
        # Pair of subtle hanging hoodie drawstring cords on either side of front collar
        fb_z = float(v_posed[t_vids, 2].max() + 0.026)
        prev_ds = set(bm_target.verts)
        for se in (-1.0, 1.0):
            p_top = (se * 0.028, neck_y - 0.035, neck_z + r_neck_z + 0.016)
            p_bot = (se * 0.034, neck_y - 0.145, fb_z + 0.008)
            bm_cyl_g(bm_target, p_top, p_bot, 0.0028, 0.0026, segs=6, mat_idx=string_mat_idx)
        created_vs.extend(new_bm_verts_since(bm_target, prev_ds))
        return created_vs

    def add_3d_reflective_strips(bm_target, vest_pts, z_ctr_ref, y_lo_v, y_hi_v, strip_mat_idx):
        """Raised 3D silver 3M retroreflective tape bands (+2.2mm proud of vest!) horizontally & over shoulders."""
        uv_l = bm_target.loops.layers.uv.verify()
        span = max(y_hi_v - y_lo_v, 0.1)
        created_vs = []

        # 1. Dual horizontal 3M silver bands wrapping front & back of the vest (skipping front open zip gap!)
        for vt_mid in (0.23, 0.47):
            yb = y_lo_v + (vt_mid - 0.044) * span
            yt = y_lo_v + (vt_mid + 0.044) * span
            n_seg_h = 26
            for panel_range in ((0.20, 0.45), (0.55, 0.80), (0.80, 1.20)):
                # Sample angles around torso for each continuous strip segment
                u0, u1 = panel_range
                n_s = 10
                bot_f, top_f, bot_b, top_b = [], [], [], []
                for k in range(n_s + 1):
                    uk = u0 + (k / float(n_s)) * (u1 - u0)
                    # Convert u in [0..1] back to angle (u=0.5 is front +Z, u=0/1 is back -Z)
                    ang = (0.5 - uk) * 2.0 * math.pi
                    dx_u, dz_u = math.sin(ang), math.cos(ang)
                    # Find outer vest surface points along this azimuth
                    pts_b = vest_pts[(np.abs(vest_pts[:, 1] - yb) < 0.032)]
                    pts_t = vest_pts[(np.abs(vest_pts[:, 1] - yt) < 0.032)]
                    def best_r(pts_arr, y_val):
                        if len(pts_arr) == 0:
                            return 0.165
                        px_a = pts_arr[:, 0]
                        pz_a = pts_arr[:, 2] - z_ctr_ref
                        ang_a = np.arctan2(px_a, pz_a)
                        diff = np.abs(np.arctan2(np.sin(ang_a - ang), np.cos(ang_a - ang)))
                        sub = pts_arr[diff < 0.24]
                        if len(sub) == 0:
                            return 0.165
                        rs = np.hypot(sub[:, 0], sub[:, 2] - z_ctr_ref)
                        return float(np.percentile(rs, 92))
                    rb = best_r(pts_b, yb)
                    rt = best_r(pts_t, yt)
                    # Clamp to vest front/side/armhole bounds so strips span the full draped vest cleanly!
                    xb = max(-0.150, min(0.150, dx_u * (rb + 0.0024)))
                    xt = max(-0.150, min(0.150, dx_u * (rt + 0.0024)))
                    zb = z_ctr_ref + dz_u * (rb + 0.0024)
                    zt = z_ctr_ref + dz_u * (rt + 0.0024)
                    # Keep front gap open (|x| >= 0.042 on front)
                    if dz_u > 0.2 and abs(xb) < 0.042:
                        xb = math.copysign(0.042, xb if abs(xb) > 1e-4 else dx_u)
                    if dz_u > 0.2 and abs(xt) < 0.042:
                        xt = math.copysign(0.042, xt if abs(xt) > 1e-4 else dx_u)
                    vf_b = bm_target.verts.new(g2b(xb, yb, zb))
                    vf_t = bm_target.verts.new(g2b(xt, yt, zt))
                    vb_b = bm_target.verts.new(g2b(xb - dx_u * 0.004, yb, zb - dz_u * 0.004))
                    vb_t = bm_target.verts.new(g2b(xt - dx_u * 0.004, yt, zt - dz_u * 0.004))
                    bot_f.append(vf_b); top_f.append(vf_t)
                    bot_b.append(vb_b); top_b.append(vb_t)
                    created_vs.extend((vf_b, vf_t, vb_b, vb_t))
                for k in range(n_s):
                    for q in (
                        (bot_f[k], bot_f[k + 1], top_f[k + 1], top_f[k]),
                        (top_f[k], top_f[k + 1], top_b[k + 1], top_b[k]),
                        (bot_f[k + 1], bot_f[k], bot_b[k], bot_b[k + 1]),
                    ):
                        try:
                            f = bm_target.faces.new(q)
                            f.material_index = strip_mat_idx
                            f.smooth = True
                            for lp in f.loops:
                                lp[uv_l].uv = (0.5, 0.5)
                        except ValueError:
                            pass

        # 2. Sleek flat sewn 3M reflective vertical chest/shoulder tape strips (crisp 2.2cm ANSI width!)
        front_vest = vest_pts[vest_pts[:, 2] > z_ctr_ref + 0.02]
        if len(front_vest) > 8:
            y_v_top = min(float(np.percentile(front_vest[:, 1], 92)), neck_y_w - 0.092)
            y_v_bot = y_lo_v + 0.49 * span
            for se in (-1.0, 1.0):
                s_cx = se * 0.098
                sw = 0.022
                rows_v = []
                for iy in range(6):
                    t = iy / 5.0
                    py = y_v_bot + t * max(0.06, y_v_top - y_v_bot)
                    px_l = s_cx - sw * 0.5
                    px_r = s_cx + sw * 0.5
                    # Nearest real front-vest surface lookup (ZERO shooting out into empty air!)
                    def exact_fv_z(qx, qy):
                        d2 = (front_vest[:, 0] - qx) ** 2 + (front_vest[:, 1] - qy) ** 2
                        k_i = np.argpartition(d2, min(5, len(d2) - 1))[:5]
                        return float(np.percentile(front_vest[k_i, 2], 80))
                    pzl = exact_fv_z(px_l, py) + 0.0015
                    pzr = exact_fv_z(px_r, py) + 0.0015
                    vl = bm_target.verts.new(g2b(px_l, py, pzl))
                    vr = bm_target.verts.new(g2b(px_r, py, pzr))
                    vlb = bm_target.verts.new(g2b(px_l, py, pzl - 0.0022))
                    vrb = bm_target.verts.new(g2b(px_r, py, pzr - 0.0022))
                    rows_v.append((vl, vr, vlb, vrb))
                    created_vs.extend((vl, vr, vlb, vrb))
                for iy in range(5):
                    a = rows_v[iy]
                    b = rows_v[iy + 1]
                    for q in (
                        (a[0], a[1], b[1], b[0]),
                        (a[0], b[0], b[2], a[2]),
                        (b[1], a[1], a[3], b[3]),
                    ):
                        try:
                            f = bm_target.faces.new(q)
                            f.material_index = strip_mat_idx
                            f.smooth = True
                            for lp in f.loops:
                                lp[uv_l].uv = (0.5, 0.5)
                        except ValueError:
                            pass
        return created_vs

    torso_g_pts = np.array(
        [(v.co.x, v.co.z, -v.co.y) for v in bm_upper.verts
         if v.is_valid and any(f.material_index == torso_mat_i for f in v.link_faces)],
        dtype=np.float32,
    )
    outer_shell_chk_pts = []

    # ---- STANDING WORKERS / TRADES: Real Separate 3D Physics-Draped Outerwear (Skinned Cleanly to Torso/Arms!) ----
    if not seated:
        ow_mode = cfg.get("outerwear_mode", "flannel_overshirt")
        col_vs = add_open_collar(
            bm_upper, 0.0, neck_y_w - 0.012, neck_z_actual,
            r_neck_mid_x + 0.0038, r_neck_mid_z + 0.0038, 0.015, sleeve_i,
            front_gap_deg=40.0 if cfg["name"] in ("worker_machinist", "worker_carpenter") else 26.0,
            skirt_scale=1.12, inner_scale=0.90, skirt_drop=-0.036,
        )
        set_bm_verts_weight(bm_upper, col_vs, "torso", 1.0)
        # Folded 3D shirt/jacket collar points for collared trades garments (machinist, carpenter, canvas chore jacket)
        if ow_mode in ("hivis_shirt", "flannel_overshirt", "canvas_jacket"):
            c_pts = add_turned_down_shirt_collar_points(
                bm_upper, 0.0, neck_y_w - 0.010, neck_z_actual,
                r_neck_mid_x + 0.0042, r_neck_mid_z + 0.0042, sleeve_i, has_tie=False,
            )
            set_bm_verts_weight(bm_upper, c_pts, "torso", 1.0)

        prev_vs = set(bm_upper.verts)
        hem_mat = mi["hoodie_rib_charcoal"] if cfg["name"] == "worker_mechanic" else (
            mi["hoodie_rib_navy"] if cfg["name"] == "worker_packer" else sleeve_i
        )
        j_hem = [
            ellipse_ring(0.0, ty_lo_w + 0.010, z_ctr_w + 0.006, 0.193, 0.146, segs=22),
            ellipse_ring(0.0, ty_lo_w + 0.050, z_ctr_w + 0.004, 0.189, 0.141, segs=22),
        ]
        bm_add_loft(bm_upper, j_hem, mat_idx=hem_mat, cap_start=True, cap_end=False)
        set_bm_verts_weight(bm_upper, new_bm_verts_since(bm_upper, prev_vs), "torso", 1.0)

        # 3D Draped Hoodie Hood + Drawstrings for mechanic & packer
        if ow_mode in ("zip_hoodie", "hivis_hoodie"):
            h_vs = add_3d_hoodie_hood(bm_upper, neck_y_w, neck_z_actual, z_ctr_w, sleeve_i, mi["vest_piping"])
            set_bm_verts_weight(bm_upper, h_vs, "torso", 1.0)

        # Separate 3D Physics-Draped Work Jacket / Utility Zip Hoodie Shell (open flared hem + real Blender CLOTH sim!)
        if ow_mode in ("canvas_jacket", "zip_hoodie"):
            shell_faces = [f for f in torso_only_faces if float(v_posed[f, 1].mean()) >= ty_lo_w + 0.005]
            if shell_faces:
                bm_jk = bmesh.new()
                for panel_mode in ("left", "right", "back"):
                    bm_jp = bmesh.new()
                    if panel_mode == "back":
                        p_faces = [f for f in shell_faces if float(v_posed[f, 2].mean()) <= z_ctr_w + 0.02]
                    elif panel_mode == "left":
                        p_faces = [f for f in shell_faces if float(v_posed[f, 0].mean()) >= 0.005]
                    else:
                        p_faces = [f for f in shell_faces if float(v_posed[f, 0].mean()) <= -0.005]
                    if not p_faces:
                        bm_jp.free()
                        continue
                    build_conforming_garment_submesh(
                        bm_jp, v_posed, v_nrms, p_faces, sleeve_i,
                        offset_m=0.0268 if ow_mode == "zip_hoodie" else 0.0258,
                        fold_amp=0.0032,
                        uv_fn=make_torso_uv_fn(ty_lo_w + 0.012, neck_y_w - 0.01, z_ctr_w),
                        tailor_torso=True,
                        torso_y_bounds=(ty_lo_w, ty_hi_w, z_ctr_w),
                        masculine_chest=(not fem),
                        hem_flare=0.014,
                    )
                    if bm_jp.edges and panel_mode != "back":
                        bmesh.ops.subdivide_edges(bm_jp, edges=list(bm_jp.edges), cuts=1, use_grid_fill=True, smooth=0.0)
                        for f in bm_jp.faces:
                            f.smooth = True
                    # Gentle taper ONLY at outer armhole/collarbone edge so outer hoodie never clips inner torso chest!
                    for v in bm_jp.verts:
                        gy = float(v.co.z)
                        gx = abs(float(v.co.x))
                        sh_blend = float(_smoothstep(0.122, 0.148, gx))
                        nk_blend = float(_smoothstep(neck_y_w - 0.044, neck_y_w - 0.012, gy))
                        taper = max(sh_blend, nk_blend)
                        if taper > 0.01:
                            in_v = Vector((-float(v.co.x), -z_ctr_w - float(v.co.y), 0.0))
                            if in_v.length > 1e-5:
                                v.co += in_v.normalized() * (0.0028 * taper)
                    sh_mid_y = neck_y_w - 0.130
                    for p_co, p_no in (
                        (g2b(0.0, ty_lo_w + 0.016, z_ctr_w), g2b(0.0, -1.0, 0.0)),
                        (g2b(0.0, neck_y_w - 0.010, neck_z_actual), g2b(0.0, 1.0, 0.24)),
                        (g2b(0.148, 0.0, 0.0), g2b(1.0, 0.0, 0.0)),
                        (g2b(-0.148, 0.0, 0.0), g2b(-1.0, 0.0, 0.0)),
                        (g2b(0.128, sh_mid_y, 0.0), g2b(0.92, 0.36, 0.0)),
                        (g2b(-0.128, sh_mid_y, 0.0), g2b(-0.92, 0.36, 0.0)),
                    ):
                        bmesh.ops.bisect_plane(
                            bm_jp,
                            geom=list(bm_jp.verts) + list(bm_jp.edges) + list(bm_jp.faces),
                            plane_co=p_co, plane_no=p_no, clear_outer=True,
                        )
                    if panel_mode == "back":
                        bmesh.ops.bisect_plane(
                            bm_jp,
                            geom=list(bm_jp.verts) + list(bm_jp.edges) + list(bm_jp.faces),
                            plane_co=g2b(0.0, 0.0, z_ctr_w + 0.006), plane_no=g2b(0.0, 0.0, 1.0), clear_outer=True,
                        )
                    elif panel_mode == "left":
                        gap_x = 0.018 if ow_mode == "canvas_jacket" else 0.011
                        bmesh.ops.bisect_plane(
                            bm_jp,
                            geom=list(bm_jp.verts) + list(bm_jp.edges) + list(bm_jp.faces),
                            plane_co=g2b(gap_x, ty_lo_w + 0.02, 0.0), plane_no=g2b(-1.0, 0.08, 0.0), clear_outer=True,
                        )
                        bmesh.ops.bisect_plane(
                            bm_jp,
                            geom=list(bm_jp.verts) + list(bm_jp.edges) + list(bm_jp.faces),
                            plane_co=g2b(0.0, 0.0, z_ctr_w - 0.006), plane_no=g2b(0.0, 0.0, -1.0), clear_outer=True,
                        )
                    else:
                        gap_x = 0.018 if ow_mode == "canvas_jacket" else 0.011
                        bmesh.ops.bisect_plane(
                            bm_jp,
                            geom=list(bm_jp.verts) + list(bm_jp.edges) + list(bm_jp.faces),
                            plane_co=g2b(-gap_x, ty_lo_w + 0.02, 0.0), plane_no=g2b(1.0, 0.08, 0.0), clear_outer=True,
                        )
                        bmesh.ops.bisect_plane(
                            bm_jp,
                            geom=list(bm_jp.verts) + list(bm_jp.edges) + list(bm_jp.faces),
                            plane_co=g2b(0.0, 0.0, z_ctr_w - 0.006), plane_no=g2b(0.0, 0.0, -1.0), clear_outer=True,
                        )
                    # Round 13: Real Blender 5.2 CLOTH gravity simulation on jacket/hoodie panel BEFORE rim extrusion!
                    def _jk_pin(v_idx, co_g, nrm_g):
                        vt_j = (co_g[1] - ty_lo_w) / max(ty_hi_w - ty_lo_w, 1e-4)
                        if vt_j >= 0.74:
                            return 1.0
                        if abs(co_g[0]) > 0.128 and vt_j > 0.45:
                            return 0.75
                        return max(0.06, float(_smoothstep(0.45, 0.76, vt_j)) * 0.55)
                    simulate_cloth_on_bmesh(
                        bm_jp,
                        collider_verts_g=v_posed,
                        collider_faces=torso_only_faces,
                        pin_weight_fn=_jk_pin,
                        fabric="canvas",
                        frames=12,
                        blend_factor=0.80,
                        max_disp=0.024,
                        collision_thickness=0.021,
                        label=f"{cfg['name']}_jacket_{panel_mode}",
                    )
                    extrude_shell_rim(bm_jp, depth_m=0.0062, rim_mat_idx=sleeve_i, z_center=z_ctr_w, smooth_rim=True)
                    tmp_jm = bpy.data.meshes.new("_tmp_jk_p")
                    bm_jp.to_mesh(tmp_jm)
                    bm_jp.free()
                    bm_jk.from_mesh(tmp_jm)
                    bpy.data.meshes.remove(tmp_jm)

                jk_pts = np.array([(v.co.x, v.co.z, -v.co.y) for v in bm_jk.verts], dtype=np.float32)
                outer_shell_chk_pts.append(jk_pts)
                # Merge outer shell panels first & assign strictly torso-shell weights (ZERO forearm weight!)
                tmp_ja = bpy.data.meshes.new("_tmp_jk_all")
                bm_jk.to_mesh(tmp_ja)
                bm_jk.free()
                prev_vs = set(bm_upper.verts)
                bm_upper.from_mesh(tmp_ja)
                bpy.data.meshes.remove(tmp_ja)
                transfer_bm_upper_weights(bm_upper, new_bm_verts_since(bm_upper, prev_vs), prefer_torso_inside_x=0.122, torso_shell_only=True)

                # Add 3D zipper rails, pull & conformed pockets directly to bm_upper weighted 100% to torso (ZERO arm tearing!)
                prev_acc = set(bm_upper.verts)
                fb_jz = float(v_posed[t_vids, 2].max() + 0.025)
                zip_mat = mi["zipper_brass"] if ow_mode == "canvas_jacket" else metal_i
                gap_x = 0.020 if ow_mode == "canvas_jacket" else 0.013
                for se in (-1.0, 1.0):
                    zb = query_front_z(jk_pts, se * gap_x, ty_lo_w + 0.032, z_ctr_w, fb_jz) + 0.0020
                    zt = query_front_z(jk_pts, se * (gap_x + 0.022), neck_y_w - 0.058, z_ctr_w, fb_jz) + 0.0020
                    bm_cyl_g(bm_upper, (se * gap_x, ty_lo_w + 0.032, zb), (se * (gap_x + 0.022), neck_y_w - 0.058, zt), 0.0036, 0.0036, segs=8, mat_idx=zip_mat)
                z_pull = query_front_z(jk_pts, 0.0, neck_y_w - 0.105, z_ctr_w, fb_jz) + 0.0045
                bm_box_g(bm_upper, (0.0, neck_y_w - 0.105, z_pull), (0.010, 0.018, 0.005), mat_idx=zip_mat, bevel=0.0012)

                if ow_mode == "canvas_jacket":
                    for se in (-1.0, 1.0):
                        add_conformed_3d_pocket(
                            bm_upper, jk_pts, z_ctr_w, se * 0.086, neck_y_w - 0.178,
                            w=0.068, h=0.080, thick=0.0034, mat_idx=sleeve_i,
                            flap_h=0.022, btn_mat_idx=mi["zipper_brass"],
                        )
                        add_conformed_3d_pocket(
                            bm_upper, jk_pts, z_ctr_w, se * 0.094, ty_lo_w + 0.112,
                            w=0.078, h=0.016, thick=0.0032, mat_idx=sleeve_i,
                            tilt_rad=-se * 0.24, welt_only=True,
                        )
                else:
                    for se in (-1.0, 1.0):
                        add_conformed_3d_pocket(
                            bm_upper, jk_pts, z_ctr_w, se * 0.080, ty_lo_w + 0.112,
                            w=0.082, h=0.092, thick=0.0030, mat_idx=sleeve_i,
                            flap_mat_idx=mi["hoodie_rib_charcoal"], flap_h=0.014, tilt_rad=-se * 0.14,
                        )
                set_bm_verts_weight(bm_upper, new_bm_verts_since(bm_upper, prev_acc), "torso", 1.0)

        # Flannel overshirt: 3D raised front button placket strip + 3D work buttons + dual 3D buttoned chest pockets!
        if ow_mode == "flannel_overshirt":
            prev_vs = set(bm_upper.verts)
            add_conformed_3d_pocket(
                bm_upper, torso_g_pts, z_ctr_w, 0.0, 0.5 * (ty_lo_w + 0.06 + neck_y_w - 0.08),
                w=0.028, h=max(0.24, (neck_y_w - 0.08) - (ty_lo_w + 0.06)),
                thick=0.0042, mat_idx=sleeve_i, welt_only=True,
            )
            fb_fz = float(v_posed[t_vids, 2].max() + 0.018)
            for k in range(5):
                by = ty_lo_w + 0.085 + k * 0.072
                if by < neck_y_w - 0.082:
                    bz = query_front_z(torso_g_pts, 0.0, by, z_ctr_w, fb_fz) + 0.0052
                    bm_cyl_g(bm_upper, (0.0, by, bz - 0.001), (0.0, by, bz + 0.0026), 0.0052, 0.0046, segs=10, mat_idx=horn_btn_i)
            for se in (-1.0, 1.0):
                add_conformed_3d_pocket(
                    bm_upper, torso_g_pts, z_ctr_w, se * 0.086, neck_y_w - 0.175,
                    w=0.074, h=0.086, thick=0.0055, mat_idx=sleeve_i,
                    flap_h=0.026, btn_mat_idx=horn_btn_i,
                )
            set_bm_verts_weight(bm_upper, new_bm_verts_since(bm_upper, prev_vs), "torso", 1.0)

    # SOLID-EDGED 3D PHYSICS-DRAPED HI-VIS ANSI SAFETY VEST (+14..16mm proud of shirt, flared loose armholes & hem,
    # real Blender 5.2 CLOTH gravity drape, 6mm physical dark-piped edge thickness & raised 3D silver 3M reflective strips!)
    if has_vest:
        vest_all = [f for f in torso_only_faces if float(v_posed[f, 1].mean()) >= ty_lo_w + 0.005]
        if vest_all:
            bm_vest_all = bmesh.new()
            for panel_mode in ("left", "right", "back"):
                bm_vp = bmesh.new()
                if panel_mode == "back":
                    p_faces = [f for f in vest_all if float(v_posed[f, 2].mean()) <= z_ctr_w + 0.02]
                elif panel_mode == "left":
                    p_faces = [f for f in vest_all if float(v_posed[f, 0].mean()) >= 0.015]
                else:
                    p_faces = [f for f in vest_all if float(v_posed[f, 0].mean()) <= -0.015]
                if not p_faces:
                    bm_vp.free()
                    continue
                build_conforming_garment_submesh(
                    bm_vp, v_posed, v_nrms, p_faces, mi["hivis_vest_3d"],
                    offset_m=0.0360 if panel_mode == "back" else 0.0338,
                    fold_amp=0.0036,
                    uv_fn=make_torso_uv_fn(ty_lo_w + 0.015, neck_y_w - 0.01, z_ctr_w),
                    tailor_torso=True,
                    torso_y_bounds=(ty_lo_w, ty_hi_w, z_ctr_w),
                    masculine_chest=(not fem),
                    hem_flare=0.014,
                )
                if bm_vp.edges and panel_mode != "back":
                    bmesh.ops.subdivide_edges(bm_vp, edges=list(bm_vp.edges), cuts=1, use_grid_fill=True, smooth=0.0)
                    for f in bm_vp.faces:
                        f.smooth = True
                # Stand vest armhole lip slightly proud (+6mm) so loose vest visibly hangs clear of the work shirt!
                for v in bm_vp.verts:
                    gx = abs(float(v.co.x))
                    if gx > 0.112:
                        arm_lift = float(_smoothstep(0.112, 0.148, gx)) * 0.0060
                        out_v = Vector((float(v.co.x), float(v.co.y) + z_ctr_w, 0.0))
                        if out_v.length > 1e-5:
                            v.co += out_v.normalized() * arm_lift
                # Generous sleeveless armholes (|x| <= 0.156 chest tapering cleanly to |x| <= 0.122 over shoulder!)
                sh_mid_y = neck_y_w - 0.135
                for p_co, p_no in (
                    (g2b(0.0, ty_lo_w + 0.016, z_ctr_w), g2b(0.0, -1.0, 0.0)),
                    (g2b(0.0, neck_y_w - 0.010, neck_z_actual), g2b(0.0, 1.0, 0.30)),
                    (g2b(0.156, 0.0, 0.0), g2b(1.0, 0.0, 0.0)),
                    (g2b(-0.156, 0.0, 0.0), g2b(-1.0, 0.0, 0.0)),
                    (g2b(0.122, sh_mid_y, 0.0), g2b(0.94, 0.34, 0.0)),
                    (g2b(-0.122, sh_mid_y, 0.0), g2b(-0.94, 0.34, 0.0)),
                ):
                    bmesh.ops.bisect_plane(
                        bm_vp,
                        geom=list(bm_vp.verts) + list(bm_vp.edges) + list(bm_vp.faces),
                        plane_co=p_co, plane_no=p_no, clear_outer=True,
                    )
                if panel_mode == "back":
                    bmesh.ops.bisect_plane(
                        bm_vp,
                        geom=list(bm_vp.verts) + list(bm_vp.edges) + list(bm_vp.faces),
                        plane_co=g2b(0.0, 0.0, z_ctr_w + 0.005), plane_no=g2b(0.0, 0.0, 1.0), clear_outer=True,
                    )
                elif panel_mode == "left":
                    bmesh.ops.bisect_plane(
                        bm_vp,
                        geom=list(bm_vp.verts) + list(bm_vp.edges) + list(bm_vp.faces),
                        plane_co=g2b(0.036, ty_lo_w + 0.02, 0.0), plane_no=g2b(-1.0, 0.09, 0.0), clear_outer=True,
                    )
                    bmesh.ops.bisect_plane(
                        bm_vp,
                        geom=list(bm_vp.verts) + list(bm_vp.edges) + list(bm_vp.faces),
                        plane_co=g2b(0.0, 0.0, z_ctr_w - 0.005), plane_no=g2b(0.0, 0.0, -1.0), clear_outer=True,
                    )
                else:
                    bmesh.ops.bisect_plane(
                        bm_vp,
                        geom=list(bm_vp.verts) + list(bm_vp.edges) + list(bm_vp.faces),
                        plane_co=g2b(-0.036, ty_lo_w + 0.02, 0.0), plane_no=g2b(1.0, 0.09, 0.0), clear_outer=True,
                    )
                    bmesh.ops.bisect_plane(
                        bm_vp,
                        geom=list(bm_vp.verts) + list(bm_vp.edges) + list(bm_vp.faces),
                        plane_co=g2b(0.0, 0.0, z_ctr_w - 0.005), plane_no=g2b(0.0, 0.0, -1.0), clear_outer=True,
                    )
                # Round 13: Real Blender 5.2 CLOTH gravity simulation on hi-vis vest panel BEFORE rim extrusion!
                def _vest_pin(v_idx, co_g, nrm_g):
                    vt_v = (co_g[1] - ty_lo_w) / max(ty_hi_w - ty_lo_w, 1e-4)
                    if vt_v >= 0.78:
                        return 1.0
                    return max(0.06, float(_smoothstep(0.50, 0.80, vt_v)) * 0.55)
                simulate_cloth_on_bmesh(
                    bm_vp,
                    collider_verts_g=v_posed,
                    collider_faces=torso_only_faces,
                    pin_weight_fn=_vest_pin,
                    fabric="vest",
                    frames=12,
                    blend_factor=0.78,
                    max_disp=0.020,
                    collision_thickness=0.030,
                    label=f"{cfg['name']}_vest_{panel_mode}",
                )
                # Real physical 6mm solid edge rim wrapped in dark piping around front opening, hem & armholes!
                extrude_shell_rim(bm_vp, depth_m=0.0062, rim_mat_idx=mi["vest_piping"], z_center=z_ctr_w)
                tmp_vm = bpy.data.meshes.new("_tmp_vest")
                bm_vp.to_mesh(tmp_vm)
                bm_vp.free()
                bm_vest_all.from_mesh(tmp_vm)
                bpy.data.meshes.remove(tmp_vm)

            vest_g_pts = np.array([(v.co.x, v.co.z, -v.co.y) for v in bm_vest_all.verts], dtype=np.float32)
            outer_shell_chk_pts.append(vest_g_pts)
            fb_vz = float(v_posed[t_vids, 2].max() + 0.028)
            # Crisp 3D front zipper piping rails aligned to widened front vest opening
            for se in (-1.0, 1.0):
                z_bot = query_front_z(vest_g_pts, se * 0.040, ty_lo_w + 0.028, z_ctr_w, fb_vz)
                z_top = query_front_z(vest_g_pts, se * 0.062, neck_y_w - 0.042, z_ctr_w, fb_vz)
                bm_cyl_g(
                    bm_vest_all,
                    (se * 0.040, ty_lo_w + 0.028, z_bot + 0.0022),
                    (se * 0.062, neck_y_w - 0.042, z_top + 0.0022),
                    0.0046, 0.0046, segs=8, mat_idx=mi["vest_piping"],
                )
            # Raised 3D silver 3M retroreflective tape bands (+2.2mm physical relief!)
            add_3d_reflective_strips(bm_vest_all, vest_g_pts, z_ctr_w, ty_lo_w + 0.015, neck_y_w - 0.01, mi["reflective_3m"])
            # Sleek sewn 3D chest radio/ID pocket & lower dual utility pockets with thin dark piping flaps!
            add_conformed_3d_pocket(
                bm_vest_all, vest_g_pts, z_ctr_w, 0.072, neck_y_w - 0.172,
                w=0.044, h=0.064, thick=0.0030, mat_idx=mi["hivis_vest_3d"],
                flap_mat_idx=mi["vest_piping"], flap_h=0.014,
            )
            for se in (-1.0, 1.0):
                add_conformed_3d_pocket(
                    bm_vest_all, vest_g_pts, z_ctr_w, se * 0.090, ty_lo_w + 0.105,
                    w=0.064, h=0.070, thick=0.0030, mat_idx=mi["hivis_vest_3d"],
                    flap_mat_idx=mi["vest_piping"], flap_h=0.015,
                )

            tmp_va = bpy.data.meshes.new("_tmp_vest_all")
            bm_vest_all.to_mesh(tmp_va)
            bm_vest_all.free()
            prev_vs = set(bm_upper.verts)
            bm_upper.from_mesh(tmp_va)
            bpy.data.meshes.remove(tmp_va)
            set_bm_verts_weight(bm_upper, new_bm_verts_since(bm_upper, prev_vs), "torso", 1.0)

    # ---- EXECUTIVES / BOARDROOM: Real Separate 3D Physics-Draped Suit Jacket / Blazer Shell + Notched Lapels + Zero-Gap Collars! ----
    if seated:
        # 1. Separate 3D Open-Front Tailored Suit Jacket / Blazer Shell with natural waist/hem flare + Blender 5.2 CLOTH sim!
        suit_all = [f for f in torso_only_faces if float(v_posed[f, 1].mean()) >= ty_lo_w + 0.004]
        bm_suit_all = bmesh.new()
        s_f = 0.88 if fem else 1.00
        sh_x_ref = abs(float(l_sh[0]))
        armhole_x = min(0.158, sh_x_ref * 0.90)
        for panel_mode in ("left", "right", "back"):
            bm_sp = bmesh.new()
            if panel_mode == "back":
                p_faces = [f for f in suit_all if float(v_posed[f, 2].mean()) <= z_ctr_w + 0.025]
            elif panel_mode == "left":
                p_faces = [f for f in suit_all if float(v_posed[f, 0].mean()) >= -0.015]
            else:
                p_faces = [f for f in suit_all if float(v_posed[f, 0].mean()) <= 0.015]
            if not p_faces:
                bm_sp.free()
                continue
            build_conforming_garment_submesh(
                bm_sp, v_posed, v_nrms, p_faces, sleeve_i,
                offset_m=0.0258,
                fold_amp=0.0028,
                uv_fn=make_torso_uv_fn(ty_lo_w, ty_hi_w, z_ctr_w),
                tailor_torso=True,
                torso_y_bounds=(ty_lo_w, ty_hi_w, z_ctr_w),
                masculine_chest=(not fem),
                hem_flare=0.016,
            )
            # Linear 1-level subdivision + gentle Laplacian cloth relaxation (silky tailored wool, ZERO football shoulder ballooning!)
            if bm_sp.edges:
                bmesh.ops.subdivide_edges(
                    bm_sp,
                    edges=list(bm_sp.edges),
                    cuts=1,
                    use_grid_fill=True,
                    smooth=0.0,
                )
                for f in bm_sp.faces:
                    f.smooth = True
                sp_int = [v for v in bm_sp.verts if not v.is_boundary]
                if sp_int:
                    for _ in range(3):
                        bmesh.ops.smooth_vert(bm_sp, verts=sp_int, factor=0.38, use_axis_x=True, use_axis_y=True, use_axis_z=fem)
            # Smooth shoulder & collarbone blend so 3D suit jacket stays cleanly proud of inner shirt (ZERO inner bleed!)
            for v in bm_sp.verts:
                gy = float(v.co.z)
                gx = abs(float(v.co.x))
                sh_blend = float(_smoothstep(armhole_x - 0.022, armhole_x + 0.004, gx))
                nk_blend = float(_smoothstep(neck_y_w - 0.040, neck_y_w - 0.008, gy))
                taper = max(sh_blend, nk_blend)
                if taper > 0.01:
                    in_v = Vector((-float(v.co.x), -z_ctr_w - float(v.co.y), 0.0))
                    if in_v.length > 1e-5:
                        v.co += in_v.normalized() * (0.0018 * taper)
                elif gy > neck_y_w - 0.075 and 0.088 < gx < armhole_x - 0.008:
                    pad_w = float(_smoothstep(neck_y_w - 0.075, neck_y_w - 0.025, gy)) * float(_smoothstep(0.088, 0.118, gx))
                    v.co.z += 0.0016 * pad_w
            # Cleanly trim waist & outer armhole (scaled to character's shoulder width so female collarbone NEVER gets chopped!)
            sh_mid_y = float(l_sh[1]) - 0.045
            for p_co, p_no in (
                (g2b(0.0, ty_lo_w + 0.034, z_ctr_w), g2b(0.0, -1.0, 0.0)),
                (g2b(armhole_x, 0.0, 0.0), g2b(1.0, 0.0, 0.0)),
                (g2b(-armhole_x, 0.0, 0.0), g2b(-1.0, 0.0, 0.0)),
                (g2b(armhole_x - 0.014, sh_mid_y, 0.0), g2b(0.95, 0.30, 0.0)),
                (g2b(-(armhole_x - 0.014), sh_mid_y, 0.0), g2b(-0.95, 0.30, 0.0)),
            ):
                bmesh.ops.bisect_plane(
                    bm_sp,
                    geom=list(bm_sp.verts) + list(bm_sp.edges) + list(bm_sp.faces),
                    plane_co=p_co, plane_no=p_no, clear_outer=True,
                )
            # Trim ONLY the inner neck opening (|x| < r_neck_x + 0.024) so shoulder tops wrap solidly around collarbone!
            sp_nk_faces = [
                f for f in bm_sp.faces
                if f.calc_center_median().z > neck_y_w - 0.055 and abs(f.calc_center_median().x) < r_neck_x + 0.024
            ]
            if sp_nk_faces:
                bmesh.ops.bisect_plane(
                    bm_sp,
                    geom=list({v for f in sp_nk_faces for v in f.verts}) + list({e for f in sp_nk_faces for e in f.edges}) + sp_nk_faces,
                    plane_co=g2b(0.0, neck_y_w - 0.002, neck_z_actual),
                    plane_no=g2b(0.0, 1.0, 0.22),
                    clear_outer=True,
                )
            if panel_mode == "back":
                bmesh.ops.bisect_plane(
                    bm_sp,
                    geom=list(bm_sp.verts) + list(bm_sp.edges) + list(bm_sp.faces),
                    plane_co=g2b(0.0, 0.0, z_ctr_w + 0.008), plane_no=g2b(0.0, 0.0, 1.0), clear_outer=True,
                )
            elif panel_mode == "left":
                bmesh.ops.bisect_plane(
                    bm_sp,
                    geom=list(bm_sp.verts) + list(bm_sp.edges) + list(bm_sp.faces),
                    plane_co=g2b(0.004, neck_y_w - 0.258, 0.0), plane_no=g2b(-1.0, 0.255 * s_f, 0.0), clear_outer=True,
                )
                bmesh.ops.bisect_plane(
                    bm_sp,
                    geom=list(bm_sp.verts) + list(bm_sp.edges) + list(bm_sp.faces),
                    plane_co=g2b(0.0, 0.0, z_ctr_w - 0.008), plane_no=g2b(0.0, 0.0, -1.0), clear_outer=True,
                )
            else:
                bmesh.ops.bisect_plane(
                    bm_sp,
                    geom=list(bm_sp.verts) + list(bm_sp.edges) + list(bm_sp.faces),
                    plane_co=g2b(-0.004, neck_y_w - 0.258, 0.0), plane_no=g2b(1.0, 0.255 * s_f, 0.0), clear_outer=True,
                )
                bmesh.ops.bisect_plane(
                    bm_sp,
                    geom=list(bm_sp.verts) + list(bm_sp.edges) + list(bm_sp.faces),
                    plane_co=g2b(0.0, 0.0, z_ctr_w - 0.008), plane_no=g2b(0.0, 0.0, -1.0), clear_outer=True,
                )
            # Round 13: Real Blender 5.2 CLOTH gravity simulation on tailored suit/blazer panel BEFORE rim extrusion!
            btn_y_ref = neck_y_w - (0.275 if fem else 0.268)
            def _suit_pin(v_idx, co_g, nrm_g):
                vt_s = (co_g[1] - ty_lo_w) / max(ty_hi_w - ty_lo_w, 1e-4)
                if vt_s >= 0.72:
                    return 1.0
                if abs(co_g[0]) < 0.042 and abs(co_g[1] - btn_y_ref) < 0.048:
                    return 0.86
                if abs(co_g[0]) > armhole_x - 0.025 and vt_s > 0.45:
                    return 0.80
                return max(0.06, float(_smoothstep(0.46, 0.74, vt_s)) * 0.58)
            simulate_cloth_on_bmesh(
                bm_sp,
                collider_verts_g=v_posed,
                collider_faces=torso_only_faces,
                pin_weight_fn=_suit_pin,
                fabric="wool",
                frames=12,
                blend_factor=0.80,
                max_disp=0.022,
                collision_thickness=0.021,
                label=f"{cfg['name']}_suit_{panel_mode}",
            )
            # Smooth physical 6.5mm extruded jacket front & hem thickness (casts crisp shadow crevice onto shirt!)
            extrude_shell_rim(bm_sp, depth_m=0.0065, rim_mat_idx=sleeve_i, z_center=z_ctr_w, smooth_rim=True)
            tmp_sm = bpy.data.meshes.new("_tmp_suit_p")
            bm_sp.to_mesh(tmp_sm)
            bm_sp.free()
            bm_suit_all.from_mesh(tmp_sm)
            bpy.data.meshes.remove(tmp_sm)

        suit_g_pts = np.array([(v.co.x, v.co.z, -v.co.y) for v in bm_suit_all.verts], dtype=np.float32)
        outer_shell_chk_pts.append(suit_g_pts)

        # Merge separate 3D jacket shell into bm_upper with strictly torso-shell bone weights (ZERO forearm weight!)
        tmp_sa = bpy.data.meshes.new("_tmp_suit_all")
        bm_suit_all.to_mesh(tmp_sa)
        bm_suit_all.free()
        prev_vs = set(bm_upper.verts)
        bm_upper.from_mesh(tmp_sa)
        bpy.data.meshes.remove(tmp_sa)
        transfer_bm_upper_weights(bm_upper, new_bm_verts_since(bm_upper, prev_vs), prefer_torso_inside_x=0.120, torso_shell_only=True)

        # Draped flared lower jacket skirt hem sealing cleanly above seated thighs (stands 14mm clear of hips!)
        prev_vs = set(bm_upper.verts)
        hem_rx = 0.192 if not fem else 0.178
        hem_rz = 0.138 if not fem else 0.128
        hem_r = [
            ellipse_ring(0.0, ty_lo_w + 0.018, z_ctr_w + 0.003, hem_rx * 1.03, hem_rz * 1.03, segs=26),
            ellipse_ring(0.0, ty_lo_w + 0.048, z_ctr_w + 0.002, hem_rx * 0.97, hem_rz * 0.98, segs=26),
        ]
        bm_add_loft(bm_upper, hem_r, mat_idx=sleeve_i, cap_start=True, cap_end=False)
        set_bm_verts_weight(bm_upper, new_bm_verts_since(bm_upper, prev_vs), "torso", 1.0)

        fb_sz = float(v_posed[t_vids, 2].max() + 0.025)
        def exact_jacket_z(qx, qy):
            return query_front_z(suit_g_pts, qx, qy, z_ctr_w, fb_sz, win=0.036)

        # 2. Real Rolled 3D Notched Lapels + Zero-Gap Snug 3D Jacket Collar wrapping tightly over the dress shirt collar!
        lap_vs = add_notched_suit_lapels(bm_upper, suit_g_pts, neck_y_w, neck_z_actual, z_ctr_w, sleeve_i, fem_flag=fem)
        set_bm_verts_weight(bm_upper, lap_vs, "torso", 1.0)
        scol_vs = add_open_collar(
            bm_upper, 0.0, neck_y_w - (0.013 if fem else 0.014), neck_z_actual,
            r_neck_mid_x + (0.0048 if fem else 0.0056), r_neck_mid_z + (0.0048 if fem else 0.0056),
            0.016 if fem else 0.015, sleeve_i,
            front_gap_deg=30.0 if fem else 32.0, skirt_scale=1.18 if fem else 1.14,
            inner_scale=0.95, skirt_drop=-0.040,
        )
        set_bm_verts_weight(bm_upper, scol_vs, "torso", 1.0)

        # 3. Real 3D Horn Front Suit Buttons + Sculpted Buttonhole Welts!
        prev_vs = set(bm_upper.verts)
        btn_offs = (0.268, 0.342) if not fem else (0.275,)
        for by_off in btn_offs:
            by = neck_y_w - by_off
            bz = exact_jacket_z(0.0, by)
            bm_cyl_g(bm_upper, (0.0, by, bz - 0.0012), (0.0, by, bz + 0.0038), 0.0088, 0.0080, segs=12, mat_idx=horn_btn_i)
            bm_box_g(bm_upper, (0.015, by, bz + 0.0016), (0.016, 0.0034, 0.0024), mat_idx=mi["vest_piping"], bevel=0.0006)
        # 4. Real 3D Breast Welt Pocket (+ crisp folded white linen pocket square on senior VP!) & Dual 3D Hip Pocket Flaps!
        add_conformed_3d_pocket(
            bm_upper, suit_g_pts, z_ctr_w, 0.090 * s_f, neck_y_w - 0.148,
            w=0.068 * s_f, h=0.014, thick=0.0052, mat_idx=sleeve_i,
            tilt_rad=0.14, welt_only=True,
            pocket_square_idx=mi["pocket_square_linen"] if cfg.get("has_pocket_square") else None,
        )
        for se in (-1.0, 1.0):
            add_conformed_3d_pocket(
                bm_upper, suit_g_pts, z_ctr_w, se * 0.104 * s_f, neck_y_w - 0.322,
                w=0.076 * s_f, h=0.026, thick=0.0055, mat_idx=sleeve_i,
                tilt_rad=-se * 0.06, welt_only=True,
            )
        set_bm_verts_weight(bm_upper, new_bm_verts_since(bm_upper, prev_vs), "torso", 1.0)

        # 5. Snug Zero-Gap 3D Collared Dress Shirt (1.5mm neck clearance!) + Sculpted 3D Silk Necktie / Draped Ivory Blouse Collar
        if not fem:
            collar_mat_i = mi[cfg.get("shirt_collar_mat", "shirt_crisp_white")]
            shc_vs = add_open_collar(
                bm_upper, 0.0, neck_y_w - 0.013, neck_z_actual,
                r_neck_mid_x + 0.0015, r_neck_mid_z + 0.0015, 0.018, collar_mat_i,
                front_gap_deg=15.0 if cfg.get("has_tie", True) else 32.0,
                skirt_scale=1.01, inner_scale=0.92, skirt_drop=-0.042,
            )
            set_bm_verts_weight(bm_upper, shc_vs, "torso", 1.0)
            pts_vs = add_turned_down_shirt_collar_points(
                bm_upper, 0.0, neck_y_w - 0.008, neck_z_actual,
                r_neck_mid_x + 0.0028, r_neck_mid_z + 0.0028, collar_mat_i, has_tie=cfg.get("has_tie", True)
            )
            set_bm_verts_weight(bm_upper, pts_vs, "torso", 1.0)
            if cfg.get("has_tie", True):
                tie_m = mi[cfg.get("tie_mat", "silk_tie_navy")]
                tie_vs = add_3d_silk_necktie(bm_upper, torso_g_pts, neck_y_w, neck_z_actual, z_ctr_w, tie_m)
                set_bm_verts_weight(bm_upper, tie_vs, "torso", 1.0)
        else:
            bl_vs = add_draped_blouse_collar(bm_upper, torso_g_pts, neck_y_w, neck_z_actual, z_ctr_w, mi["blouse_ivory"])
            set_bm_verts_weight(bm_upper, bl_vs, "torso", 1.0)
            prev_vs = set(bm_upper.verts)
            pin_y = neck_y_w - 0.140
            pin_z = exact_jacket_z(0.068, pin_y)
            bm_box_g(bm_upper, (0.068, pin_y, pin_z + 0.0065), (0.009, 0.009, 0.0035), mat_idx=gold_i, bevel=0.002)
            set_bm_verts_weight(bm_upper, new_bm_verts_since(bm_upper, prev_vs), "torso", 1.0)

    # Build-time anatomical invariant checks: male chest flatness (BOTH inner torso & outer jacket/vest!) + tabletop hand contact!
    if not fem:
        chk_pts = torso_g_pts
        t_span = max(ty_hi_w - ty_lo_w, 0.1)
        worst_bump_mm = -999.0
        for vt_s in (0.44, 0.52, 0.60, 0.68, 0.76):
            ys = ty_lo_w + vt_s * t_span
            band = chk_pts[(np.abs(chk_pts[:, 1] - ys) < 0.018) & (chk_pts[:, 2] > z_ctr_w + 0.02)]
            mid = band[np.abs(band[:, 0]) < 0.032]
            pec = band[(np.abs(band[:, 0]) > 0.055) & (np.abs(band[:, 0]) < 0.125)]
            if len(mid) and len(pec):
                bump_mm = (float(np.percentile(pec[:, 2], 92)) - float(np.percentile(mid[:, 2], 92))) * 1000.0
                worst_bump_mm = max(worst_bump_mm, bump_mm)
        print(f"[crew_workers] {cfg['name']} male chest check: max(pec - sternum) = {worst_bump_mm:+.1f} mm")
        if worst_bump_mm > -0.6:
            raise RuntimeError(f"{cfg['name']} failed male chest flatness check: pec-sternum = {worst_bump_mm:+.1f} mm (must be <= -0.6 mm)")

    if seated:
        l_min = min(hand_verts_by_side[1]) if hand_verts_by_side[1] else 0.758
        r_min = min(hand_verts_by_side[-1]) if hand_verts_by_side[-1] else 0.758
        print(f"[crew_workers] {cfg['name']} seated hand_min_y: L={l_min:.3f}m R={r_min:.3f}m (tableTopY=0.750m)")

    # Merge legs + continuous upper-body into ONE single unified watertight SkinnedMesh per character!
    tmp_legs = bpy.data.meshes.new("_tmp_legs_merge")
    bm_legs.to_mesh(tmp_legs)
    bm_legs.free()
    prev_legs_vs = set(bm_upper.verts)
    bm_upper.from_mesh(tmp_legs)
    bpy.data.meshes.remove(tmp_legs)
    set_bm_verts_weight(bm_upper, new_bm_verts_since(bm_upper, prev_legs_vs), "root_bone", 1.0)

    # Prune any stray 1-2 face bisect sliver shards & run mandatory skinning weight integrity audit!
    pruned_f = prune_stray_micro_islands(bm_upper, min_faces=3)
    if pruned_f > 0:
        print(f"[crew_workers] {cfg['name']}: pruned {pruned_f} stray bisect sliver faces")
    audit_skinned_bmesh(cfg["name"], "body", bm_upper, joints, waist_y, seated=seated, is_body=True)

    # Bake BVH Hemisphere Ambient Occlusion + Warm Subsurface Scattering into COLOR_0 on unified body mesh!
    bake_hemisphere_ao_sss(bm_upper, skin_bake_mats, skip_occ_mats, skip_bake_mats, hair_shell_bake_mats, samples=24)
    finalize_skinned_mesh_obj(cfg["name"] + "_body", bm_upper, mat_list, arm_obj)

    return root


# ---------------------------------------------------------------------------
# Detailed Folding Worktable + Tool Bin + Handheld Torque Driver Prop Pack
# ---------------------------------------------------------------------------
def build_prop_pack(mats):
    mat_names = list(mats.keys())
    mat_list = [mats[k] for k in mat_names]
    mi = {k: i for i, k in enumerate(mat_names)}

    tbl_root = make_empty("prop_folding_table", loc_g=(0.0, 0.0, 0.0))
    bm_t = bmesh.new()
    bm_box_g(bm_t, (0.0, 0.742, 0.0), (1.08, 0.042, 0.56), mat_idx=mi["table_hdpe"], bevel=0.010)
    bm_box_g(bm_t, (0.0, 0.708, 0.0), (1.01, 0.030, 0.49), mat_idx=mi["dark_metal"], bevel=0.004)
    bm_box_g(bm_t, (0.0, 0.744, 0.0), (0.006, 0.044, 0.562), mat_idx=mi["dark_metal"])
    bm_box_g(bm_t, (0.0, 0.766, 0.03), (0.60, 0.008, 0.36), mat_idx=mi["esd_mat"], bevel=0.002)
    for sx in (-0.47, 0.47):
        for sz in (-0.21, 0.21):
            bm_cyl_g(bm_t, (sx, 0.018, sz), (sx * 0.96, 0.705, sz * 0.95), 0.013, 0.013, segs=10, mat_idx=mi["dark_metal"])
            bm_cyl_g(bm_t, (sx, 0.000, sz), (sx, 0.024, sz), 0.016, 0.015, segs=10, mat_idx=mi["rubber_sole"])
        bm_cyl_g(bm_t, (sx, 0.22, -0.21), (sx, 0.22, 0.21), 0.010, 0.010, segs=8, mat_idx=mi["dark_metal"])
        bm_cyl_g(bm_t, (sx, 0.22, 0.0), (sx * 0.52, 0.70, 0.0), 0.009, 0.009, segs=8, mat_idx=mi["dark_metal"])
    bm_cyl_g(bm_t, (-0.46, 0.22, 0.0), (0.46, 0.22, 0.0), 0.008, 0.008, segs=8, mat_idx=mi["dark_metal"])
    finalize_mesh_obj("prop_folding_table_mesh", bm_t, mat_list, parent=tbl_root, subsurf=0)

    bin_root = make_empty("prop_tool_bin", loc_g=(0.0, 0.0, 0.0))
    bm_b = bmesh.new()
    bm_box_g(bm_b, (0.0, 0.048, -0.015), (0.21, 0.096, 0.14), mat_idx=mi["bin_blue"], bevel=0.006)
    bm_box_g(bm_b, (0.0, 0.028, 0.068), (0.20, 0.054, 0.045), rot_euler_g=(0.35, 0, 0), mat_idx=mi["bin_blue"], bevel=0.005)
    bm_box_g(bm_b, (0.0, 0.032, 0.092), (0.11, 0.030, 0.004), rot_euler_g=(0.35, 0, 0), mat_idx=mi["bin_label"])
    for bx in (-0.055, 0.0, 0.055):
        bm_cyl_g(bm_b, (bx, 0.06, -0.02), (bx, 0.115, -0.02), 0.020, 0.020, segs=12, mat_idx=mi["steel_tool"])
    finalize_mesh_obj("prop_tool_bin_mesh", bm_b, mat_list, parent=bin_root, subsurf=0)

    drv_root = make_empty("prop_torque_driver", loc_g=(0.0, 0.0, 0.0))
    bm_d = bmesh.new()
    bm_box_g(bm_d, (0.0, 0.065, 0.0), (0.034, 0.12, 0.044), rot_euler_g=(0.18, 0, 0), mat_idx=mi["tool_amber"], bevel=0.006)
    bm_box_g(bm_d, (0.0, 0.018, -0.008), (0.054, 0.036, 0.082), mat_idx=mi["dark_metal"], bevel=0.005)
    bm_cyl_g(bm_d, (0.0, 0.128, -0.045), (0.0, 0.128, 0.095), 0.026, 0.023, segs=12, mat_idx=mi["tool_amber"])
    bm_cyl_g(bm_d, (0.0, 0.128, 0.095), (0.0, 0.128, 0.155), 0.015, 0.010, segs=12, mat_idx=mi["steel_tool"])
    finalize_mesh_obj("prop_torque_driver_mesh", bm_d, mat_list, parent=drv_root, subsurf=0)

    return [tbl_root, bin_root, drv_root]


def render_preview_suite(characters):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.transparent_max_bounces = 12

    orig_locs = [c.location.copy() for c in characters]
    n = len(characters)

    world = bpy.data.worlds.new("PreviewWorld")
    scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.06, 0.07, 0.09, 1.0)
        bg.inputs["Strength"].default_value = 0.34

    key_d = bpy.data.lights.new("Key", "AREA")
    key_d.energy = 380.0
    key_d.color = (1.0, 0.92, 0.82)
    key_d.size = 2.2
    key_o = bpy.data.objects.new("Key", key_d)
    bpy.context.collection.objects.link(key_o)
    key_o.location = g2b(2.8, 2.4, 3.0)
    key_o.rotation_euler = (g2b(0.0, 1.35, 0.0) - key_o.location).to_track_quat("-Z", "Y").to_euler()

    rim_d = bpy.data.lights.new("Rim", "AREA")
    rim_d.energy = 240.0
    rim_d.color = (0.68, 0.84, 1.0)
    rim_d.size = 2.4
    rim_o = bpy.data.objects.new("Rim", rim_d)
    bpy.context.collection.objects.link(rim_o)
    rim_o.location = g2b(-3.0, 2.2, -1.8)
    rim_o.rotation_euler = (g2b(0.0, 1.35, 0.0) - rim_o.location).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("PreviewCam")
    cam_o = bpy.data.objects.new("PreviewCam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    scene.camera = cam_o

    # 1. Full 8-Character Cast Variety Lineup Close-Up (ZERO clone faces - all 8 framed cleanly side-by-side!)
    for idx, c in enumerate(characters):
        y_lift = 0.42 if idx >= 5 else 0.0
        c.location = g2b((idx - (n - 1) * 0.5) * 0.42, y_lift, 0.0)
    scene.render.resolution_x = 2000
    scene.render.resolution_y = 640
    scene.render.filepath = "/tmp/epiphany_cast_variety_lineup_v3.png"
    cam_d.lens = 50.0
    cam_o.location = g2b(0.0, 1.56, 4.75)
    cam_o.rotation_euler = (g2b(0.0, 1.50, 0.0) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.render.render(write_still=True)

    # 2. Full-Body Tailoring Inspection (Carlos M. + Devon R. + both male executives!)
    for c in characters:
        c.location = g2b(12.0, 0.0, 0.0)
    characters[0].location = g2b(-0.96, 0.0, 0.0)   # worker_machinist (cap + 3D hi-vis vest + straight denim over boots)
    characters[2].location = g2b(-0.32, 0.0, 0.0)   # worker_mechanic (Devon R. slate zip jacket over belt & dark pants)
    characters[5].location = g2b( 0.32, 0.0, 0.0)   # investor_exec_m (continuous wrapped suit lapels + hands)
    characters[6].location = g2b( 0.96, 0.0, 0.0)   # investor_exec_m2 (auburn beard + glasses + slate suit)
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 920
    scene.render.filepath = "/tmp/epiphany_fullbody_tailoring_v3.png"
    cam_d.lens = 38.0
    cam_o.location = g2b(0.0, 0.98, 4.35)
    cam_o.rotation_euler = (g2b(0.0, 0.92, 0.0) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.render.render(write_still=True)

    # 3. Brutal 1:1 Macro Face + Collar + Hair Strand Inspection (all 4 framed cleanly!)
    for c in characters:
        c.location = g2b(12.0, 0.0, 0.0)
    characters[0].location = g2b(-0.54, 0.00, 0.0)
    characters[5].location = g2b(-0.18, 0.42, 0.0)
    characters[6].location = g2b( 0.18, 0.43, 0.0)
    characters[7].location = g2b( 0.54, 0.48, 0.0)
    scene.render.resolution_x = 1800
    scene.render.resolution_y = 660
    scene.render.filepath = "/tmp/epiphany_crew_macro_pair_v3.png"
    cam_d.lens = 72.0
    cam_o.location = g2b(0.0, 1.61, 2.38)
    cam_o.rotation_euler = (g2b(0.0, 1.59, 0.0) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    bpy.ops.render.render(write_still=True)

    for c, loc in zip(characters, orig_locs):
        c.location = loc
    for o in (key_o, rim_o, cam_o):
        bpy.data.objects.remove(o, do_unlink=True)


def export_glb():
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_skins=True,
        export_vertex_color="ACTIVE",
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_image_quality=45,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=10,
        export_draco_position_quantization=12,
        export_draco_normal_quantization=9,
        export_draco_texcoord_quantization=10,
        export_draco_color_quantization=8,
    )
    sz_mb = os.path.getsize(OUT_GLB) / (1024.0 * 1024.0)
    sz_dec_mb = os.path.getsize(OUT_GLB) / 1e6
    print(f"[crew_workers] Exported {OUT_GLB} ({sz_dec_mb:.3f} MB / {sz_mb:.3f} MiB)")
    if sz_mb > 4.15:
        raise RuntimeError(f"crew_workers.glb exceeded 4.15 MiB limit: {sz_mb:.3f} MiB")


def build_studio_humans():
    """Build the 8 archetypes from MPFB2 (MakeHuman CC0) bodies and garments. See mpfb2_humans.py."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import mpfb2_humans
    return [ch["root"] for ch in mpfb2_humans.build_all(sys.modules[__name__])]


def main():
    reset_scene()
    # Studio MPFB2 humans are the default. EPIPHANY_PROCEDURAL_CREW=1 builds the older procedural
    # bodies instead, for machines where the MakeHuman asset packs are not staged.
    procedural = os.environ.get("EPIPHANY_PROCEDURAL_CREW") == "1"
    studio_chars = None if procedural else build_studio_humans()
    base_verts, base_groups = load_makehuman_base()
    eyes_hp = load_eyes_highpoly()
    lps_tpl = load_laserscan_head_template() if procedural else None
    mats = build_materials(lps_tpl=lps_tpl)

    # 8 COMPLETELY UNIQUE ZERO-CLONE ARCHETYPES (8 distinct laser-scanned head morphs, face projections, hair, outfits & props!)
    character_specs = [
        {
            "name": "worker_machinist",
            "seated": False,
            "feminine": False,
            "target_height": 1.79,
            "targets": {"caucasian-male-young": 0.65, "african-male-young": 0.35, "universal-male-young-maxmuscle-averageweight": 0.35},
            "lps_morph": dict(
                face_width=1.00, face_length=0.99, submental_trim=0.90, jaw_width=0.25, chin_width=0.15,
                chin_proj=0.16, cheekbone_width=0.42, cheek_fullness=-0.05, brow_ridge=0.30,
                nose_width=0.36, nose_proj=0.10, nose_bridge=0.10, lip_fullness=0.42, neck_girth=0.12, cranium_depth=0.05
            ),
            "torso_mat": "torso_machinist",
            "sleeve_mat": "shirt_dickies",
            "pants_mat": "denim_indigo",
            "boot_mat": "boot_brown",
            "skin_mat": "skin_hispanic",
            "face_mat": "face_machinist",
            "eye_mat": "eye_brown",
            "hair_card_mat": "hair_card_dark",
            "scalp_mat": "scalp_dark",
            "hair_style": "cap_machinist",
            "hair_seed": 901,
            "has_cap": True,
            "has_hivis_vest": True,
            "outerwear_mode": "hivis_shirt",
            "rolled_sleeves": True,
            "held_tool": "caliper",
        },
        {
            "name": "worker_machinist_young",
            "seated": False,
            "feminine": False,
            "target_height": 1.83,
            "targets": {"caucasian-male-young": 1.05, "universal-male-young-maxmuscle-averageweight": 0.15},
            "lps_morph": dict(
                face_width=0.92, face_length=0.98, submental_trim=1.18, jaw_width=-0.46, chin_width=-0.30,
                chin_proj=0.06, cheekbone_width=0.26, cheek_fullness=-0.42, brow_ridge=-0.48,
                nose_width=-0.32, nose_proj=0.05, nose_bridge=0.16, lip_fullness=0.10, neck_girth=-0.34, cranium_depth=-0.08
            ),
            "torso_mat": "torso_machinist_young",
            "sleeve_mat": "jacket_olive",
            "pants_mat": "cargo_dark",
            "boot_mat": "boot_brown",
            "skin_mat": "skin_fair_young",
            "face_mat": "face_machinist_young",
            "eye_mat": "eye_blue",
            "hair_card_mat": "hair_card_blonde",
            "scalp_mat": "scalp_blonde",
            "hair_style": "blonde_swept",
            "hair_seed": 907,
            "outerwear_mode": "canvas_jacket",
            "glasses": "safety",
            "held_tool": "caliper",
        },
        {
            "name": "worker_mechanic",
            "seated": False,
            "feminine": False,
            "target_height": 1.86,
            "targets": {"african-male-young": 1.05, "universal-male-young-maxmuscle-averageweight": 0.45},
            "lps_morph": dict(
                face_width=1.01, face_length=1.00, submental_trim=0.90, jaw_width=0.38, chin_width=0.22,
                chin_proj=0.16, cheekbone_width=0.52, cheek_fullness=-0.10, brow_ridge=0.26,
                nose_width=0.86, nose_proj=-0.16, nose_bridge=-0.46, lip_fullness=0.86, neck_girth=0.20, cranium_depth=0.14
            ),
            "torso_mat": "torso_mechanic",
            "sleeve_mat": "hoodie_charcoal",
            "pants_mat": "pants_mechanic",
            "boot_mat": "boot_black",
            "skin_mat": "skin_deep",
            "face_mat": "face_mechanic",
            "eye_mat": "eye_espresso",
            "hair_card_mat": "hair_card_dark",
            "scalp_mat": "scalp_dark",
            "hair_style": "buzz_fade",
            "hair_seed": 902,
            "outerwear_mode": "zip_hoodie",
            "glove_mat": "glove_nitrile",
            "held_tool": "driver",
        },
        {
            "name": "worker_carpenter",
            "seated": False,
            "feminine": False,
            "target_height": 1.74,
            "targets": {"caucasian-male-young": 0.80, "african-male-young": 0.20, "universal-male-young-maxmuscle-averageweight": 0.15},
            "lps_morph": dict(
                face_width=0.98, face_length=0.96, submental_trim=1.08, jaw_width=-0.26, chin_width=-0.30,
                chin_proj=-0.10, cheekbone_width=0.70, cheek_fullness=-0.22, brow_ridge=-0.52,
                nose_width=0.22, nose_proj=-0.36, nose_bridge=-0.58, lip_fullness=0.26, eye_tilt=0.45,
                neck_girth=-0.22, cranium_depth=-0.16
            ),
            "torso_mat": "torso_carpenter",
            "sleeve_mat": "flannel_rust",
            "pants_mat": "canvas_duck",
            "boot_mat": "boot_brown",
            "skin_mat": "skin_east_asian",
            "face_mat": "face_carpenter",
            "eye_mat": "eye_espresso",
            "hair_card_mat": "hair_card_dark",
            "scalp_mat": "scalp_dark",
            "hair_style": "ponytail_carpenter",
            "hair_seed": 903,
            "outerwear_mode": "flannel_overshirt",
            "glasses": "safety",
            "rolled_sleeves": True,
            "has_tool_pouch": True,
            "held_tool": "deburr",
        },
        {
            "name": "worker_packer",
            "seated": False,
            "feminine": False,
            "target_height": 1.89,
            "targets": {"caucasian-male-young": 0.72, "caucasian-male-old": 0.30, "universal-male-young-maxmuscle-averageweight": 0.55},
            "lps_morph": dict(
                face_width=1.06, face_length=1.00, submental_trim=0.48, jaw_width=0.62, chin_width=0.42,
                chin_proj=0.24, cheekbone_width=0.24, cheek_fullness=0.26, brow_ridge=0.62,
                nose_width=0.36, nose_proj=0.14, nose_bridge=0.20, lip_fullness=0.04, neck_girth=0.38, cranium_depth=0.10
            ),
            "torso_mat": "torso_packer",
            "sleeve_mat": "hoodie_navy",
            "pants_mat": "cargo_dark",
            "boot_mat": "boot_black",
            "skin_mat": "skin_rugged",
            "face_mat": "face_packer",
            "eye_mat": "eye_hazel",
            "hair_card_mat": "hair_card_brown",
            "scalp_mat": "scalp_brown",
            "hair_style": "rugged_short",
            "hair_seed": 904,
            "outerwear_mode": "hivis_hoodie",
            "has_hivis_vest": True,
            "glove_mat": "glove_leather",
            "held_tool": "tape_gun",
        },
        {
            "name": "investor_exec_m",
            "seated": True,
            "feminine": False,
            "target_height": 1.84,
            "targets": {"caucasian-male-old": 1.02, "universal-male-young-maxmuscle-averageweight": 0.15},
            "lps_morph": dict(
                face_width=1.04, face_length=1.03, submental_trim=0.32, jaw_width=0.58, chin_width=0.36,
                chin_proj=0.30, cheekbone_width=0.16, cheek_fullness=0.36, brow_ridge=0.56,
                nose_width=0.16, nose_proj=0.26, nose_bridge=0.32, lip_fullness=-0.22, neck_girth=0.26, cranium_depth=0.06
            ),
            "torso_mat": "torso_exec_m",
            "sleeve_mat": "suit_charcoal",
            "pants_mat": "suit_charcoal",
            "cuff_mat": "shirt_crisp_white",
            "shirt_collar_mat": "shirt_crisp_white",
            "has_tie": True,
            "tie_mat": "silk_tie_navy",
            "has_pocket_square": True,
            "boot_mat": "dress_shoe_black",
            "skin_mat": "skin_veteran",
            "face_mat": "face_exec_m",
            "eye_mat": "eye_hazel",
            "hair_card_mat": "hair_card_saltpepper",
            "scalp_mat": "scalp_saltpepper",
            "hair_style": "exec_sidepart",
            "hair_seed": 905,
        },
        {
            "name": "investor_exec_m2",
            "seated": True,
            "feminine": False,
            "target_height": 1.81,
            "targets": {"caucasian-male-young": 0.85, "caucasian-male-old": 0.20},
            "lps_morph": dict(
                face_width=0.92, face_length=1.05, submental_trim=1.08, jaw_width=-0.46, chin_width=-0.34,
                chin_proj=0.30, cheekbone_width=0.36, cheek_fullness=-0.36, brow_ridge=0.18,
                nose_width=-0.40, nose_proj=0.36, nose_bridge=0.44, lip_fullness=-0.08, neck_girth=-0.34, cranium_depth=-0.04
            ),
            "torso_mat": "torso_exec_m2",
            "sleeve_mat": "suit_slate",
            "pants_mat": "suit_slate",
            "cuff_mat": "shirt_light_blue",
            "shirt_collar_mat": "shirt_light_blue",
            "has_tie": True,
            "tie_mat": "silk_tie_burgundy",
            "has_pocket_square": False,
            "glasses": "exec",
            "boot_mat": "dress_shoe_black",
            "skin_mat": "skin_auburn",
            "face_mat": "face_exec_m2",
            "eye_mat": "eye_green",
            "hair_card_mat": "hair_card_auburn",
            "scalp_mat": "scalp_auburn",
            "hair_style": "auburn_part",
            "hair_seed": 908,
        },
        {
            "name": "investor_exec_f",
            "seated": True,
            "feminine": True,
            "target_height": 1.69,
            "targets": {"caucasian-female-young": 0.85, "asian-female-young": 0.15},
            "lps_morph": dict(
                face_width=0.91, face_length=0.94, submental_trim=0.98, jaw_width=-0.62, chin_width=-0.42,
                chin_proj=-0.06, cheekbone_width=0.46, cheek_fullness=-0.16, brow_ridge=-0.82,
                nose_width=-0.48, nose_proj=-0.28, nose_bridge=-0.28, lip_fullness=0.38, eye_tilt=0.45,
                neck_girth=-0.56, cranium_depth=-0.10
            ),
            "torso_mat": "torso_exec_f",
            "sleeve_mat": "suit_navy",
            "pants_mat": "suit_navy",
            "cuff_mat": "blouse_ivory",
            "boot_mat": "dress_shoe_black",
            "skin_mat": "skin_exec_f",
            "face_mat": "face_exec_f",
            "eye_mat": "eye_brown",
            "hair_card_mat": "hair_card_chestnut",
            "scalp_mat": "scalp_chestnut",
            "hair_style": "exec_bob",
            "hair_seed": 906,
        },
    ]

    if procedural:
        chars = [build_character(spec, mats, base_verts, base_groups, eyes_hp, lps_tpl=lps_tpl) for spec in character_specs]
    else:
        chars = studio_chars
    props = build_prop_pack(mats)

    if os.environ.get("EPIPHANY_RENDER_CREW_PREVIEW") == "1":
        for p in props:
            p.hide_render = True
            for ch in p.children_recursive:
                ch.hide_render = True
        render_preview_suite(chars)
        for p in props:
            p.hide_render = False
            for ch in p.children_recursive:
                ch.hide_render = False

    export_glb()


if __name__ == "__main__":
    main()
