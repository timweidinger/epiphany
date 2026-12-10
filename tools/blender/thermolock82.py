#!/usr/bin/env python3
"""
ThermoLock-82: Passive Wax-Actuated 3-Way Split-Cooling Thermostatic Bypass Valve
AAA 20-Part Precision-Machined Mechanical Asset Builder (Blender 5.2 LTS)

Exports:
  - /home/tim/projects/epiphany/assets/thermolock82.glb  (Draco-compressed PBR GLB, Y-up)
  - /home/tim/projects/epiphany/assets/thermolock82.json (Exact assembly/exploded/tray manifest)
  - /home/tim/dirac/docs/epiphany/proofs/blender/blender_thermolock82_assembled.png
  - /home/tim/dirac/docs/epiphany/proofs/blender/blender_thermolock82_exploded.png
"""

import json
import math
import os
import sys
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_GLB = os.path.join(REPO_ROOT, "assets", "thermolock82.glb")
OUT_JSON = os.path.join(REPO_ROOT, "assets", "thermolock82.json")
PBR_PLATE_DIR = os.path.join(REPO_ROOT, "assets", "pbr_plates")
PROOF_DIR = "/home/tim/dirac/docs/epiphany/proofs/blender"

os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
os.makedirs(PROOF_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Coordinate conversion: glTF (Y-up: X right, Y up, Z forward) <-> Blender (Z-up)
# Blender's glTF exporter (export_yup=True) maps:
#   X_gltf =  X_b
#   Y_gltf =  Z_b
#   Z_gltf = -Y_b
# Therefore:
#   g2b(gx, gy, gz) = (gx, -gz, gy)
# ---------------------------------------------------------------------------
def g2b(gx, gy, gz):
    return Vector((gx, -gz, gy))


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


# ---------------------------------------------------------------------------
# Procedural High-Resolution PBR Texture Generator (Vectorized NumPy)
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


def _height_to_normal(height, strength=2.0):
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


def make_pbr_material(name, base_rgb, orm_rgb, normal_rgb, normal_strength=0.45, clearcoat=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    nt.links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])

    # BaseColor
    img_col = _make_image(f"{name}_albedo", base_rgb, "sRGB")
    t_col = nt.nodes.new("ShaderNodeTexImage")
    t_col.image = img_col
    nt.links.new(mapping.outputs["Vector"], t_col.inputs["Vector"])
    nt.links.new(t_col.outputs["Color"], bsdf.inputs["Base Color"])

    # ORM (R=AO, G=Roughness, B=Metallic)
    img_orm = _make_image(f"{name}_orm", orm_rgb, "Non-Color")
    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = img_orm
    nt.links.new(mapping.outputs["Vector"], t_orm.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    sep.mode = "RGB"
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    # Normal
    img_nrm = _make_image(f"{name}_normal", normal_rgb, "Non-Color")
    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    t_nrm.image = img_nrm
    nt.links.new(mapping.outputs["Vector"], t_nrm.inputs["Vector"])
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.inputs["Strength"].default_value = normal_strength
    nt.links.new(t_nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])

    if clearcoat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = clearcoat
        bsdf.inputs["Coat Roughness"].default_value = 0.15

    return mat


def _load_plate_rgb(filename, size=512):
    """Load photographic PBR plate from assets/pbr_plates/ and downsample cleanly to (size, size, 3)."""
    full_path = os.path.join(PBR_PLATE_DIR, filename)
    if not os.path.exists(full_path):
        return None
    img = bpy.data.images.load(full_path, check_existing=False)
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    rgb = buf.reshape((h, w, 4))[:, :, :3].copy()
    if h != size or w != size:
        ys = np.linspace(0, h - 1, size).astype(np.int32)
        xs = np.linspace(0, w - 1, size).astype(np.int32)
        rgb = rgb[np.ix_(ys, xs)]
    return np.clip(rgb, 0.0, 1.0)


def build_materials(tex_size=512):
    """Build 7 distinct high-craft mechanical PBR materials anchored on real photographic CNC steel & enamel plates."""
    mats = {}
    y = np.linspace(0, 1, tex_size, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, tex_size, dtype=np.float32)[None, :]
    steel_plate = _load_plate_rgb("cnc_brushed_steel.jpg", size=tex_size)
    enamel_plate = _load_plate_rgb("industrial_enamel_metal.jpg", size=tex_size)

    # 1. CNC-Milled 6061-T6 Billet Aluminum (photographic cnc_brushed_steel.jpg + micro-lathe turning bands!)
    rng = np.random.default_rng(101)
    stripes_1d = rng.normal(0.0, 1.0, (tex_size, 1)).astype(np.float32)
    stripes_1d = 0.5 * stripes_1d + 0.25 * np.roll(stripes_1d, 1, axis=0) + 0.25 * np.roll(stripes_1d, -1, axis=0)
    fine_sin = np.sin(y * 2.0 * np.pi * 160.0) * 0.35 + np.sin(y * 2.0 * np.pi * 42.0) * 0.2
    macro = _fbm(tex_size, [4, 8, 16, 32], 102)
    if steel_plate is not None:
        st_lum = 0.299 * steel_plate[:, :, 0] + 0.587 * steel_plate[:, :, 1] + 0.114 * steel_plate[:, :, 2]
        h_alu = 0.55 * st_lum + 0.16 * stripes_1d + 0.10 * fine_sin + 0.19 * macro
        alu_base = np.clip(steel_plate * np.array([1.28, 1.30, 1.33], dtype=np.float32) + 0.03 * stripes_1d[:, :, None], 0.22, 0.94)
        alu_orm = np.stack([
            np.clip(0.84 + 0.16 * st_lum, 0.68, 1.0),
            np.clip(0.18 + 0.18 * (1.0 - st_lum) + 0.03 * np.abs(stripes_1d), 0.13, 0.40),
            np.full((tex_size, tex_size), 0.95, dtype=np.float32),
        ], axis=-1)
    else:
        h_alu = 0.5 + 0.18 * stripes_1d + 0.12 * fine_sin + 0.22 * (macro - 0.5)
        alu_base = np.stack([
            0.74 + 0.08 * (macro - 0.5) + 0.03 * stripes_1d,
            0.76 + 0.08 * (macro - 0.5) + 0.03 * stripes_1d,
            0.79 + 0.08 * (macro - 0.5) + 0.03 * stripes_1d,
        ], axis=-1)
        alu_orm = np.stack([
            np.clip(0.88 + 0.12 * macro, 0.7, 1.0),
            np.clip(0.24 + 0.11 * (1.0 - macro) + 0.04 * np.abs(stripes_1d), 0.16, 0.42),
            np.full((tex_size, tex_size), 0.93, dtype=np.float32),
        ], axis=-1)
    mats["cnc_aluminum"] = make_pbr_material(
        "Mat_CNC_6061_Aluminum", alu_base, alu_orm, _height_to_normal(h_alu, 2.2), normal_strength=0.34
    )

    # 2. Turned C36000 / C26000 Golden Brass (photographic brushed micro-grain + warm antique lathe gold!)
    rng = np.random.default_rng(202)
    b_lines = rng.normal(0.0, 1.0, (tex_size, 1)).astype(np.float32)
    b_macro = _fbm(tex_size, [4, 8, 24, 48], 203)
    if steel_plate is not None:
        st_lum = 0.299 * steel_plate[:, :, 0] + 0.587 * steel_plate[:, :, 1] + 0.114 * steel_plate[:, :, 2]
        h_brass = 0.50 * st_lum + 0.18 * b_lines + 0.12 * np.sin(y * 2.0 * np.pi * 190.0) + 0.20 * b_macro
        brass_base = np.clip(steel_plate * np.array([1.48, 1.12, 0.42], dtype=np.float32) * (0.84 + 0.26 * b_macro[:, :, None]), 0.14, 0.92)
        brass_orm = np.stack([
            np.clip(0.86 + 0.14 * st_lum, 0.70, 1.0),
            np.clip(0.18 + 0.16 * (1.0 - st_lum) + 0.03 * np.abs(b_lines), 0.13, 0.38),
            np.full((tex_size, tex_size), 0.96, dtype=np.float32),
        ], axis=-1)
    else:
        h_brass = 0.5 + 0.22 * b_lines + 0.14 * np.sin(y * 2.0 * np.pi * 190.0) + 0.18 * (b_macro - 0.5)
        brass_base = np.stack([
            0.84 + 0.09 * (b_macro - 0.5) + 0.02 * b_lines,
            0.65 + 0.08 * (b_macro - 0.5) + 0.02 * b_lines,
            0.25 + 0.05 * (b_macro - 0.5),
        ], axis=-1)
        brass_orm = np.stack([
            np.clip(0.90 + 0.10 * b_macro, 0.75, 1.0),
            np.clip(0.20 + 0.12 * (1.0 - b_macro) + 0.03 * np.abs(b_lines), 0.14, 0.36),
            np.full((tex_size, tex_size), 0.96, dtype=np.float32),
        ], axis=-1)
    mats["brass_machined"] = make_pbr_material(
        "Mat_C36000_Brass", brass_base, brass_orm, _height_to_normal(h_brass, 1.8), normal_strength=0.30
    )

    # 3. Sintered SAE 841 PTFE-Bronze (porous granular metallic bronze)
    brz_grain = _fbm(tex_size, [16, 32, 64, 128], 303)
    brz_macro = _fbm(tex_size, [4, 8, 16], 304)
    h_brz = 0.65 * brz_grain + 0.35 * brz_macro
    brz_base = np.stack([
        0.72 + 0.10 * (brz_grain - 0.5) + 0.06 * (brz_macro - 0.5),
        0.47 + 0.08 * (brz_grain - 0.5) + 0.04 * (brz_macro - 0.5),
        0.22 + 0.05 * (brz_grain - 0.5),
    ], axis=-1)
    brz_orm = np.stack([
        np.clip(0.82 + 0.18 * brz_grain, 0.65, 1.0),
        np.clip(0.36 + 0.14 * (1.0 - brz_grain), 0.28, 0.54),
        np.full((tex_size, tex_size), 0.88, dtype=np.float32),
    ], axis=-1)
    mats["sintered_bronze"] = make_pbr_material(
        "Mat_SAE841_Bronze", brz_base, brz_orm, _height_to_normal(h_brz, 3.0), normal_strength=0.45
    )

    # 4. Precision-Turned 316L / 17-4PH Stainless Steel (photographic brushed steel!)
    rng = np.random.default_rng(404)
    st_lines = rng.normal(0.0, 1.0, (tex_size, 1)).astype(np.float32)
    st_macro = _fbm(tex_size, [4, 12, 32], 405)
    if steel_plate is not None:
        st_lum = 0.299 * steel_plate[:, :, 0] + 0.587 * steel_plate[:, :, 1] + 0.114 * steel_plate[:, :, 2]
        h_st = 0.60 * st_lum + 0.18 * st_lines + 0.22 * st_macro
        st_base = np.clip(steel_plate * np.array([1.22, 1.24, 1.28], dtype=np.float32), 0.24, 0.94)
        st_orm = np.stack([
            np.clip(0.88 + 0.12 * st_lum, 0.74, 1.0),
            np.clip(0.14 + 0.14 * (1.0 - st_lum), 0.10, 0.32),
            np.full((tex_size, tex_size), 0.97, dtype=np.float32),
        ], axis=-1)
    else:
        h_st = 0.5 + 0.14 * st_lines + 0.12 * (st_macro - 0.5)
        st_base = np.stack([
            0.82 + 0.06 * (st_macro - 0.5),
            0.84 + 0.06 * (st_macro - 0.5),
            0.87 + 0.06 * (st_macro - 0.5),
        ], axis=-1)
        st_orm = np.stack([
            np.clip(0.92 + 0.08 * st_macro, 0.8, 1.0),
            np.clip(0.16 + 0.09 * (1.0 - st_macro) + 0.02 * np.abs(st_lines), 0.11, 0.29),
            np.full((tex_size, tex_size), 0.97, dtype=np.float32),
        ], axis=-1)
    mats["stainless_bright"] = make_pbr_material(
        "Mat_316L_Stainless", st_base, st_orm, _height_to_normal(h_st, 2.0), normal_strength=0.30
    )

    # 5. Shot-Peened / Spring-Tempered Dark Steel (springs, circlip, bolts)
    sp_peen = _fbm(tex_size, [24, 48, 96], 505)
    sp_macro = _fbm(tex_size, [4, 8, 16], 506)
    if enamel_plate is not None:
        en_lum = 0.299 * enamel_plate[:, :, 0] + 0.587 * enamel_plate[:, :, 1] + 0.114 * enamel_plate[:, :, 2]
        h_sp = 0.55 * en_lum + 0.45 * sp_peen
        sp_base = np.clip(enamel_plate * np.array([1.28, 1.32, 1.40], dtype=np.float32), 0.18, 0.62)
    else:
        h_sp = 0.7 * sp_peen + 0.3 * sp_macro
        sp_base = np.stack([
            0.48 + 0.08 * (sp_peen - 0.5),
            0.51 + 0.08 * (sp_peen - 0.5),
            0.56 + 0.09 * (sp_peen - 0.5),
        ], axis=-1)
    sp_orm = np.stack([
        np.clip(0.84 + 0.16 * sp_peen, 0.7, 1.0),
        np.clip(0.28 + 0.12 * (1.0 - sp_peen), 0.20, 0.42),
        np.full((tex_size, tex_size), 0.94, dtype=np.float32),
    ], axis=-1)
    mats["spring_steel"] = make_pbr_material(
        "Mat_Spring_Steel", sp_base, sp_orm, _height_to_normal(h_sp, 2.2), normal_strength=0.35
    )

    # 6. Peroxide-Cured Matte Black EPDM Elastomer (O-rings, diaphragm boot, Dowty seal)
    ep_grain = _fbm(tex_size, [32, 64, 128], 606)
    ep_macro = _fbm(tex_size, [4, 8, 16], 607)
    h_ep = 0.75 * ep_grain + 0.25 * ep_macro
    ep_base = np.stack([
        0.045 + 0.015 * (ep_macro - 0.5),
        0.048 + 0.015 * (ep_macro - 0.5),
        0.054 + 0.016 * (ep_macro - 0.5),
    ], axis=-1)
    ep_orm = np.stack([
        np.clip(0.85 + 0.15 * ep_grain, 0.7, 1.0),
        np.clip(0.68 + 0.14 * (1.0 - ep_grain), 0.58, 0.86),
        np.zeros((tex_size, tex_size), dtype=np.float32),
    ], axis=-1)
    mats["epdm_rubber"] = make_pbr_material(
        "Mat_EPDM_Elastomer", ep_base, ep_orm, _height_to_normal(h_ep, 1.8), normal_strength=0.30
    )

    # 7. Burnished Copper Accent (seal washers & thermal highlights)
    cu_macro = _fbm(tex_size, [8, 16, 32], 707)
    h_cu = 0.5 + 0.2 * (cu_macro - 0.5) + 0.1 * np.sin(x * 2.0 * np.pi * 120.0)
    cu_base = np.stack([
        0.86 + 0.06 * (cu_macro - 0.5),
        0.44 + 0.05 * (cu_macro - 0.5),
        0.26 + 0.04 * (cu_macro - 0.5),
    ], axis=-1)
    cu_orm = np.stack([
        np.clip(0.88 + 0.12 * cu_macro, 0.75, 1.0),
        np.clip(0.22 + 0.10 * (1.0 - cu_macro), 0.15, 0.35),
        np.full((tex_size, tex_size), 0.95, dtype=np.float32),
    ], axis=-1)
    mats["copper_burnished"] = make_pbr_material(
        "Mat_Burnished_Copper", cu_base, cu_orm, _height_to_normal(h_cu, 1.4), normal_strength=0.28
    )

    return mats


# ---------------------------------------------------------------------------
# High-Precision Mechanical BMesh Modeling Primitives
# ---------------------------------------------------------------------------
def auto_uv_box(bm, scale=12.0):
    """Smooth cylindrical-X UV unwrap for radial machined parts so lathe lines wrap seamlessly."""
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        if abs(n.x) > 0.85:
            # Flat end faces: planar YZ
            for loop in f.loops:
                v = loop.vert.co
                loop[uv_layer].uv = (v.y * scale, v.z * scale)
        else:
            # Cylindrical lathe surfaces: u = circumferential arc, v = axial X (so horizontal texture lines become concentric lathe grooves!)
            for loop in f.loops:
                v = loop.vert.co
                ang = math.atan2(v.z, v.y) / (2.0 * math.pi)
                loop[uv_layer].uv = (ang * 2.0, v.x * scale * 1.4)


def finalize_mesh(name, bm, mat, location_gltf=(0, 0, 0), smooth_angle=35.0, uv_scale=14.0):
    """Convert bmesh to a clean shaded object positioned at g2b(*location_gltf)."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    auto_uv_box(bm, scale=uv_scale)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()

    if isinstance(mat, list):
        for m in mat:
            me.materials.append(m)
    else:
        me.materials.append(mat)

    for p in me.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    obj.location = g2b(*location_gltf)

    # Machined parts are deburred: every sharp corner carries a small rounded chamfer that catches a thin line of
    # light. Razor-sharp CG edges show at hand distance, so bevel corners sharper than the split angle by 0.3 mm.
    bev = obj.modifiers.new("Deburr", "BEVEL")
    bev.width = 0.0003
    bev.segments = 2
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(smooth_angle)
    bev.use_clamp_overlap = True
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=bev.name)
    obj.select_set(False)

    # Edge-split sharp machined corners while keeping cylindrical turns silky smooth
    mod = obj.modifiers.new("EdgeSplit", "EDGE_SPLIT")
    mod.split_angle = math.radians(smooth_angle)
    mod.use_edge_angle = True
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)
    return obj


def bm_lathe_x(bm, profile, segments=48, mat_index=0, cap_ends=False, offset=(0, 0, 0)):
    """
    Revolve a 2D profile [(x, radius), ...] around the X axis (main valve axis).
    Closed profile wraps cleanly; open profile leaves bores open.
    """
    ox, oy, oz = offset
    rings = []
    for px, pr in profile:
        r = max(pr, 1e-5)
        ring = []
        for s in range(segments):
            th = (2.0 * math.pi * s) / segments
            v = bm.verts.new((ox + px, oy + r * math.cos(th), oz + r * math.sin(th)))
            ring.append(v)
        rings.append(ring)

    n = len(rings)
    for i in range(n - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segments):
            s2 = (s + 1) % segments
            try:
                f = bm.faces.new((r0[s], r0[s2], r1[s2], r1[s]))
                f.material_index = mat_index
            except ValueError:
                pass
    if cap_ends and n >= 2:
        try:
            f0 = bm.faces.new(list(reversed(rings[0])))
            f0.material_index = mat_index
        except ValueError:
            pass
        try:
            f1 = bm.faces.new(rings[-1])
            f1.material_index = mat_index
        except ValueError:
            pass
    return rings


def bm_lathe_axis(bm, profile, axis="X", segments=48, mat_index=0, offset=(0, 0, 0)):
    """Revolve [(axial_coord, radius), ...] around X, Y, or Z axis in Blender space."""
    ox, oy, oz = offset
    rings = []
    for pa, pr in profile:
        r = max(pr, 1e-5)
        ring = []
        for s in range(segments):
            th = (2.0 * math.pi * s) / segments
            c, sn = r * math.cos(th), r * math.sin(th)
            if axis == "X":
                v = bm.verts.new((ox + pa, oy + c, oz + sn))
            elif axis == "Y":
                v = bm.verts.new((ox + c, oy + pa, oz + sn))
            else:
                v = bm.verts.new((ox + c, oy + sn, oz + pa))
            ring.append(v)
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segments):
            s2 = (s + 1) % segments
            try:
                f = bm.faces.new((r0[s], r0[s2], r1[s2], r1[s]))
                f.material_index = mat_index
            except ValueError:
                pass
    return rings


def bm_add_cylinder_transformed(bm, radius, depth, segments, mat_transform, mat_index=0, cap=True):
    ret = bmesh.ops.create_cone(
        bm,
        cap_ends=cap,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=depth,
        matrix=mat_transform,
    )
    verts_set = set(ret["verts"])
    for f in bm.faces:
        if all(v in verts_set for v in f.verts):
            f.material_index = mat_index


def bm_add_box_transformed(bm, sx, sy, sz, mat_transform, mat_index=0):
    m = mat_transform @ Matrix.Diagonal((sx, sy, sz, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    verts_set = set(ret["verts"])
    for f in bm.faces:
        if all(v in verts_set for v in f.verts):
            f.material_index = mat_index


def bm_sweep_tube(bm, points, radius, tube_segs=16, closed=False, mat_index=0, ribbon_aspect=1.0):
    """Sweep a smooth circular or rectangular-ribbon tube along a 3D centerline curve."""
    n = len(points)
    rings = []
    prev_n = Vector((0, 0, 1))
    for i, p in enumerate(points):
        if closed:
            t = (points[(i + 1) % n] - points[(i - 1) % n]).normalized()
        elif i == 0:
            t = (points[1] - points[0]).normalized()
        elif i == n - 1:
            t = (points[-1] - points[-2]).normalized()
        else:
            t = (points[i + 1] - points[i - 1]).normalized()
        if abs(t.dot(prev_n)) > 0.95:
            prev_n = Vector((1, 0, 0)) if abs(t.x) < 0.8 else Vector((0, 1, 0))
        b = t.cross(prev_n).normalized()
        nrm = b.cross(t).normalized()
        prev_n = nrm
        ring = []
        for s in range(tube_segs):
            th = (2.0 * math.pi * s) / tube_segs
            co = p + nrm * (radius * math.cos(th)) + b * (radius * ribbon_aspect * math.sin(th))
            ring.append(bm.verts.new(co))
        rings.append(ring)

    end_i = n if closed else n - 1
    for i in range(end_i):
        r0 = rings[i]
        r1 = rings[(i + 1) % n]
        for s in range(tube_segs):
            s2 = (s + 1) % tube_segs
            try:
                f = bm.faces.new((r0[s], r0[s2], r1[s2], r1[s]))
                f.material_index = mat_index
            except ValueError:
                pass
    if not closed and len(rings) >= 2:
        try:
            f0 = bm.faces.new(list(reversed(rings[0])))
            f0.material_index = mat_index
            f1 = bm.faces.new(rings[-1])
            f1.material_index = mat_index
        except ValueError:
            pass


# ---------------------------------------------------------------------------
# All 20 Precision-Machined ThermoLock-82 Components
# Main valve axis = X, Y_gltf = Z_blender (Up), Z_gltf = -Y_blender (Front)
# ---------------------------------------------------------------------------
def build_part_01_housing(mats):
    """part_01: Main 3-Way CNC 6061-T6 Billet Valve Housing with cooling ribs, 3 ports & 3-ear flange."""
    bm = bmesh.new()

    # Outer & inner precision machined lathe profile (closed cross-section!)
    # Runs from x = -0.068 (inlet face) to x = +0.052 (flange mating face)
    profile = [
        # Inner bore starting at inlet (x=-0.068, bore r=0.015)
        (-0.068, 0.015),
        (-0.066, 0.017),
        (-0.044, 0.017),
        # Step out for bronze guide bushing & spool chamber
        (-0.044, 0.022),
        (-0.036, 0.022),
        (-0.036, 0.033),
        (+0.038, 0.033),
        # Recessed O-ring groove on right flange face
        (+0.038, 0.038),
        (+0.048, 0.038),
        (+0.048, 0.043),
        (+0.052, 0.043),
        # Outer flange rim at x=+0.052
        (+0.052, 0.048),
        (+0.042, 0.048),
        (+0.040, 0.044),
    ]
    # Add 6 crisp CNC cooling ribs along the main barrel from x=+0.036 down to x=-0.036
    rib_xs = [0.034, 0.021, 0.008, -0.005, -0.018, -0.031]
    for rx in rib_xs:
        profile.extend([
            (rx + 0.0042, 0.0435),
            (rx + 0.0028, 0.0492),
            (rx - 0.0028, 0.0492),
            (rx - 0.0042, 0.0435),
        ])
    # Taper down to left inlet boss
    profile.extend([
        (-0.042, 0.0435),
        (-0.048, 0.038),
        (-0.052, 0.029),
        (-0.066, 0.029),
        (-0.068, 0.0265),
        (-0.068, 0.015),
    ])
    bm_lathe_x(bm, profile, segments=56, mat_index=0)

    # Three triangular flange bolt ears at 0 deg (+Z_b = +Y_g), 120 deg, 240 deg on right face (x=+0.042..+0.052)
    for deg in (0.0, 120.0, 240.0):
        ang = math.radians(deg)
        # In glTF: y = R*cos(ang), z = R*sin(ang) -> in Blender: y_b = -R*sin(ang), z_b = R*cos(ang)
        r_ear = 0.054
        ey = -r_ear * math.sin(ang)
        ez = r_ear * math.cos(ang)
        # Ear boss cylinder (oriented along X)
        m_ear = Matrix.Translation((0.045, ey, ez)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
        bm_add_cylinder_transformed(bm, 0.0125, 0.014, 24, m_ear, mat_index=0)
        # Gusset web linking ear to main barrel
        wy = -0.044 * math.sin(ang)
        wz = 0.044 * math.cos(ang)
        m_web = (
            Matrix.Translation((0.045, wy, wz))
            @ Matrix.Rotation(ang, 4, "X")
        )
        bm_add_box_transformed(bm, 0.014, 0.018, 0.022, m_web, mat_index=0)
        # Recessed dark tapped hole visual cue on mating face
        m_hole = Matrix.Translation((0.0518, ey, ez)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
        bm_add_cylinder_transformed(bm, 0.0046, 0.002, 16, m_hole, mat_index=1)

    # Side Bypass Port Boss pointing along +Z_gltf (-Y_blender) at x = -0.020
    bypass_prof = [
        (-0.026, 0.015),
        (-0.050, 0.015),
        (-0.052, 0.017),
        (-0.052, 0.0245),
        (-0.048, 0.026),
        (-0.028, 0.026),
        (-0.026, 0.015),
    ]
    bm_lathe_axis(bm, bypass_prof, axis="Y", segments=36, mat_index=0, offset=(-0.020, 0.0, 0.0))

    # Top Diagnostic Temp-Sensor Port Boss pointing along +Y_gltf (+Z_blender) at x = +0.008
    sensor_prof = [
        (0.036, 0.009),
        (0.053, 0.009),
        (0.054, 0.011),
        (0.054, 0.0165),
        (0.051, 0.018),
        (0.036, 0.018),
        (0.036, 0.009),
    ]
    bm_lathe_axis(bm, sensor_prof, axis="Z", segments=32, mat_index=0, offset=(0.008, 0.0, 0.0))

    # Machined billet mounting feet at bottom (-Z_blender = -Y_gltf) so housing rests squarely on bench
    for fx in (-0.024, +0.020):
        m_foot = Matrix.Translation((fx, 0.0, -0.046))
        bm_add_box_transformed(bm, 0.020, 0.056, 0.012, m_foot, mat_index=0)
        for fy in (-0.020, +0.020):
            m_bolt_hole = Matrix.Translation((fx, fy, -0.046))
            bm_add_cylinder_transformed(bm, 0.0038, 0.0124, 14, m_bolt_hole, mat_index=1)

    return finalize_mesh("part_01", bm, [mats["cnc_aluminum"], mats["spring_steel"]], (0.0, 0.0, 0.0), smooth_angle=32.0)


def build_part_02_bushing(mats):
    """part_02: Sintered SAE 841 PTFE-Bronze Flanged Guide Bushing."""
    bm = bmesh.new()
    profile = [
        (-0.014, 0.0152),
        (-0.012, 0.0142),
        (+0.012, 0.0142),
        (+0.014, 0.0155),
        (+0.014, 0.0255),
        (+0.009, 0.0255),
        (+0.008, 0.0218),
        # Oil retention groove on OD
        (+0.002, 0.0218),
        (+0.001, 0.0204),
        (-0.003, 0.0204),
        (-0.004, 0.0218),
        (-0.012, 0.0218),
        (-0.014, 0.0200),
        (-0.014, 0.0152),
    ]
    bm_lathe_x(bm, profile, segments=44, mat_index=0)
    return finalize_mesh("part_02", bm, mats["sintered_bronze"], (-0.022, 0.0, 0.0), smooth_angle=34.0)


def _build_brass_barb_bmesh(axis="X", flip=False):
    """Reusable CNC-turned C36000 brass 3/4-NPT to 19mm multi-barb fitting."""
    bm = bmesh.new()
    s = -1.0 if flip else 1.0
    # Threaded NPT shank -> shoulder -> 3 crisp barbed ridges -> open fluid bore
    pts = [
        (0.028 * s, 0.0105),
        (0.027 * s, 0.0145),
        (0.024 * s, 0.0160),
        (0.022 * s, 0.0148),
        (0.020 * s, 0.0160),
        (0.018 * s, 0.0148),
        (0.016 * s, 0.0160),
        (0.014 * s, 0.0148),
        (0.011 * s, 0.0165),
        # Hex collar sits from 0.011 to -0.003 (built separately as true 6-sided hex!)
        (-0.003 * s, 0.0155),
        # Barb 1
        (-0.006 * s, 0.0138),
        (-0.010 * s, 0.0176),
        (-0.012 * s, 0.0176),
        (-0.013 * s, 0.0136),
        # Barb 2
        (-0.019 * s, 0.0174),
        (-0.021 * s, 0.0174),
        (-0.022 * s, 0.0135),
        # Barb 3
        (-0.028 * s, 0.0170),
        (-0.030 * s, 0.0165),
        (-0.033 * s, 0.0132),
        (-0.033 * s, 0.0105),
        (0.028 * s, 0.0105),
    ]
    bm_lathe_axis(bm, pts, axis=axis, segments=40, mat_index=0)

    # Crisp 24mm 6-sided machined hex nut collar
    if axis == "X":
        m_hex = Matrix.Translation((0.004 * s, 0.0, 0.0)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
    else:
        m_hex = Matrix.Translation((0.0, 0.004 * s, 0.0)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    bm_add_cylinder_transformed(bm, 0.022, 0.014, 6, m_hex, mat_index=0)
    return bm


def build_part_03_inlet_barb(mats):
    """part_03: Primary Coolant Inlet Barb Fitting (C36000 Brass, threads into -X inlet)."""
    bm = _build_brass_barb_bmesh(axis="X", flip=False)
    return finalize_mesh("part_03", bm, mats["brass_machined"], (-0.092, 0.0, 0.0), smooth_angle=35.0)


def build_part_04_bypass_barb(mats):
    """part_04: Bypass Recirculation Barb Fitting (C36000 Brass, threads into +Z_gltf = -Y_blender boss)."""
    bm = _build_brass_barb_bmesh(axis="Y", flip=False)
    return finalize_mesh("part_04", bm, mats["brass_machined"], (-0.020, 0.0, 0.068), smooth_angle=35.0)


def build_part_05_wax_cup(mats):
    """part_05: Deep-Drawn C26000 Brass Thermal Wax Element Cup (82C paraffin capsule)."""
    bm = bmesh.new()
    # Closed rounded sensing bulb on left (-X), stepped crimp shoulder & flange collar on right (+X)
    profile = []
    # Hemispherical bulb tip from -0.024 to -0.010
    for i in range(10):
        th = math.pi * 0.5 * (i / 9.0)
        profile.append((-0.010 - 0.014 * math.cos(th), max(0.0005, 0.0145 * math.sin(th))))
    profile.extend([
        (+0.006, 0.0155),
        (+0.008, 0.0208),  # seating flange shoulder
        (+0.013, 0.0208),
        (+0.014, 0.0170),
        (+0.021, 0.0170),
        (+0.022, 0.0150),
        (+0.022, 0.0095),
        (+0.014, 0.0095),
        (+0.012, 0.0055),
        (+0.012, 0.0005),
    ])
    bm_lathe_x(bm, profile, segments=48, mat_index=0)
    return finalize_mesh("part_05", bm, mats["brass_machined"], (-0.012, 0.0, 0.0), smooth_angle=35.0)


def build_part_06_diaphragm_boot(mats):
    """part_06: Peroxide-Cured Matte-Black EPDM Sculpted Corrugated Diaphragm Boot."""
    bm = bmesh.new()
    profile = [
        (-0.011, 0.0095),
        (-0.011, 0.0168),
        (-0.008, 0.0174),
        (-0.005, 0.0140),
        (-0.002, 0.0162),  # convolution 1
        (+0.001, 0.0124),
        (+0.004, 0.0144),  # convolution 2
        (+0.007, 0.0105),
        (+0.010, 0.0118),  # lip bead
        (+0.012, 0.0092),
        (+0.012, 0.0052),
        (+0.006, 0.0052),
        (-0.006, 0.0078),
        (-0.011, 0.0095),
    ]
    bm_lathe_x(bm, profile, segments=40, mat_index=0)
    return finalize_mesh("part_06", bm, mats["epdm_rubber"], (0.008, 0.0, 0.0), smooth_angle=45.0)


def build_part_07_thrust_pin(mats):
    """part_07: Centerless-Ground 17-4PH Hardened Stainless Steel Actuator Thrust Pin."""
    bm = bmesh.new()
    profile = [
        (-0.028, 0.0004),
        (-0.027, 0.0038),
        (-0.025, 0.0046),
        (+0.020, 0.0046),
        (+0.022, 0.0054),  # thrust reaction collar
        (+0.024, 0.0054),
        (+0.026, 0.0040),
        (+0.028, 0.0022),
        (+0.029, 0.0004),
    ]
    bm_lathe_x(bm, profile, segments=32, mat_index=0)
    return finalize_mesh("part_07", bm, mats["stainless_bright"], (0.032, 0.0, 0.0), smooth_angle=40.0)


def build_part_08_circlip(mats):
    """part_08: Spring-Tempered 301 Stainless Retention Circlip with dual plier eyelets."""
    bm = bmesh.new()
    # Open 300-degree C-ring in the Y-Z plane (perpendicular to X)
    n_arc = 36
    r_in = 0.0168
    r_out = 0.0218
    half_t = 0.0014
    a_start = math.radians(30.0)
    a_end = math.radians(330.0)

    ring_verts = []
    for i in range(n_arc + 1):
        u = i / n_arc
        th = a_start + (a_end - a_start) * u
        # Slightly thicker spine opposite the gap like real DIN 472 circlips
        taper = 0.72 + 0.28 * math.sin(math.pi * u)
        ri = r_in
        ro = r_in + (r_out - r_in) * taper
        c, s = math.cos(th), math.sin(th)
        v0 = bm.verts.new((-half_t, ri * c, ri * s))
        v1 = bm.verts.new((-half_t, ro * c, ro * s))
        v2 = bm.verts.new((+half_t, ro * c, ro * s))
        v3 = bm.verts.new((+half_t, ri * c, ri * s))
        ring_verts.append((v0, v1, v2, v3))

    for i in range(n_arc):
        a = ring_verts[i]
        b = ring_verts[i + 1]
        for k in range(4):
            k2 = (k + 1) % 4
            bm.faces.new((a[k], a[k2], b[k2], b[k]))
    bm.faces.new(list(reversed(ring_verts[0])))
    bm.faces.new(ring_verts[-1])

    # Dual plier lug ears with pierced eyelets near gap ends
    for th_deg in (24.0, 336.0):
        th = math.radians(th_deg)
        ly = 0.0175 * math.cos(th)
        lz = 0.0175 * math.sin(th)
        # Lug ring (torus-like collar around eyelet)
        m_lug = Matrix.Translation((0.0, ly, lz)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
        bm_add_cylinder_transformed(bm, 0.0042, 0.0028, 16, m_lug, mat_index=0)

    return finalize_mesh("part_08", bm, mats["spring_steel"], (0.004, 0.0, 0.0), smooth_angle=35.0)


def build_part_09_jiggle_pin(mats):
    """part_09: Stamped 304 Stainless Air-Bleed Jiggle-Pin Check Valve."""
    bm = bmesh.new()
    # Micro-machined conical seat flange + loose captive stem + spherical counter-weight
    profile = [
        (-0.0085, 0.0004),
        (-0.0075, 0.0038),
        (-0.0055, 0.0042),
        (-0.0045, 0.0018),
        (+0.0035, 0.0018),
        (+0.0045, 0.0052),  # captive top cap
        (+0.0062, 0.0052),
        (+0.0072, 0.0035),
        (+0.0078, 0.0004),
    ]
    bm_lathe_x(bm, profile, segments=28, mat_index=0)
    return finalize_mesh("part_09", bm, mats["stainless_bright"], (0.018, 0.024, 0.0), smooth_angle=38.0)


def build_part_10_valve_spool(mats):
    """part_10: Precision-Turned 316L Stainless Dual-Action Valve Spool with metering lands."""
    bm = bmesh.new()
    profile = [
        # Inner bore housing wax cup & flow passage
        (-0.020, 0.0165),
        (+0.016, 0.0165),
        (+0.018, 0.0205),
        (+0.021, 0.0205),
        # Right radiator sealing face & O-ring seat
        (+0.021, 0.0315),
        (+0.018, 0.0322),
        (+0.013, 0.0322),
        (+0.011, 0.0255),
        # Undercut metering waist (bypass flow zone)
        (-0.004, 0.0255),
        (-0.006, 0.0318),
        # Left bypass metering land with precision balancing groove
        (-0.010, 0.0318),
        (-0.011, 0.0298),
        (-0.013, 0.0298),
        (-0.014, 0.0318),
        (-0.019, 0.0318),
        (-0.020, 0.0295),
        (-0.020, 0.0165),
    ]
    bm_lathe_x(bm, profile, segments=52, mat_index=0)

    # 4 radial reinforcement ribs / flow vanes around the waist for rich silhouette
    for k in range(6):
        ang = (2.0 * math.pi * k) / 6.0
        wy = 0.0278 * math.cos(ang)
        wz = 0.0278 * math.sin(ang)
        m_rib = Matrix.Translation((0.0035, wy, wz)) @ Matrix.Rotation(ang, 4, "X")
        bm_add_box_transformed(bm, 0.014, 0.0052, 0.0032, m_rib, mat_index=0)

    return finalize_mesh("part_10", bm, mats["stainless_bright"], (0.014, 0.0, 0.0), smooth_angle=34.0)


def build_part_11_face_seal(mats):
    """part_11: Molded Peroxide-Cured EPDM Radiator Port Face Seal Ring."""
    bm = bmesh.new()
    n = 56
    r_maj = 0.0285
    pts = [Vector((0.0, r_maj * math.cos(2 * math.pi * i / n), r_maj * math.sin(2 * math.pi * i / n))) for i in range(n)]
    bm_sweep_tube(bm, pts, radius=0.0042, tube_segs=20, closed=True, mat_index=0, ribbon_aspect=0.82)
    return finalize_mesh("part_11", bm, mats["epdm_rubber"], (0.034, 0.0, 0.0), smooth_angle=50.0)


def build_part_12_return_spring(mats):
    """part_12: Shot-Peened 302 Stainless Calibrated Helical Return Spring (real 3D helix!)."""
    bm = bmesh.new()
    turns = 6.2
    samples = 220
    length = 0.048
    r_coil = 0.0215
    wire_r = 0.0022
    pts = []
    for i in range(samples + 1):
        u = i / samples
        th = 2.0 * math.pi * turns * u
        # Ground flat end coils (slower axial pitch at first and last 0.6 turns)
        if u < 0.08:
            ax = -length * 0.5 + (u / 0.08) * 0.0035
        elif u > 0.92:
            ax = length * 0.5 - ((1.0 - u) / 0.08) * 0.0035
        else:
            t_mid = (u - 0.08) / 0.84
            ax = -length * 0.5 + 0.0035 + t_mid * (length - 0.0070)
        pts.append(Vector((ax, r_coil * math.cos(th), r_coil * math.sin(th))))
    bm_sweep_tube(bm, pts, radius=wire_r, tube_segs=14, closed=False, mat_index=0)
    return finalize_mesh("part_12", bm, mats["spring_steel"], (0.048, 0.0, 0.0), smooth_angle=55.0)


def build_part_13_relief_disc(mats):
    """part_13: Stamped 304 Stainless Fail-Safe Over-Pressure Relief Disc with radial vents."""
    bm = bmesh.new()
    # Stepped annular saucer disc with seating lip
    profile = [
        (-0.0016, 0.0115),
        (-0.0016, 0.0240),
        (-0.0030, 0.0265),
        (-0.0030, 0.0310),
        (-0.0008, 0.0310),
        (+0.0014, 0.0255),
        (+0.0014, 0.0145),
        (+0.0030, 0.0135),
        (+0.0030, 0.0115),
        (-0.0016, 0.0115),
    ]
    bm_lathe_x(bm, profile, segments=48, mat_index=0)
    # 6 embossed relief bosses / vent rivets around mid-radius
    for k in range(6):
        ang = (2.0 * math.pi * k) / 6.0
        vy = 0.0195 * math.cos(ang)
        vz = 0.0195 * math.sin(ang)
        m_v = Matrix.Translation((0.0, vy, vz)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
        bm_add_cylinder_transformed(bm, 0.0024, 0.0036, 14, m_v, mat_index=1)
    return finalize_mesh("part_13", bm, [mats["stainless_bright"], mats["spring_steel"]], (0.036, 0.0, 0.0), smooth_angle=35.0)


def build_part_14_wave_spring(mats):
    """part_14: 17-7PH Stainless Steel Conical Sinusoidal Wave Spring (real 3D wave!)."""
    bm = bmesh.new()
    samples = 144
    waves = 4
    r_maj = 0.0210
    amp = 0.0046
    pts = []
    for i in range(samples):
        th = (2.0 * math.pi * i) / samples
        ax = amp * math.sin(waves * th)
        pts.append(Vector((ax, r_maj * math.cos(th), r_maj * math.sin(th))))
    # Flat ribbon cross-section via ribbon_aspect
    bm_sweep_tube(bm, pts, radius=0.0016, tube_segs=10, closed=True, mat_index=0, ribbon_aspect=2.2)
    return finalize_mesh("part_14", bm, mats["spring_steel"], (0.044, 0.0, 0.0), smooth_angle=45.0)


def build_part_15_cover_oring(mats):
    """part_15: Peroxide-Cured EPDM AS568-136 Main Cover Perimeter Static O-Ring."""
    bm = bmesh.new()
    n = 64
    r_maj = 0.0405
    pts = [Vector((0.0, r_maj * math.cos(2 * math.pi * i / n), r_maj * math.sin(2 * math.pi * i / n))) for i in range(n)]
    bm_sweep_tube(bm, pts, radius=0.0034, tube_segs=18, closed=True, mat_index=0)
    return finalize_mesh("part_15", bm, mats["epdm_rubber"], (0.052, 0.0, 0.0), smooth_angle=55.0)


def build_part_16_dome_cap(mats):
    """part_16: CNC 6061-T6 Anodized Radiator Outlet Dome End Cap with 3 bolt ears & beaded neck."""
    bm = bmesh.new()
    # Flange face at x=0.0, dome tapers smoothly out to x=+0.055, beaded 19mm radiator neck to x=+0.095
    profile = [
        # Inner cavity
        (0.000, 0.0355),
        (0.014, 0.0340),
        (0.030, 0.0255),
        (0.046, 0.0155),
        (0.092, 0.0155),
        # Outer hose neck end + retention bead
        (0.092, 0.0195),
        (0.088, 0.0226),  # hose retention bead
        (0.083, 0.0226),
        (0.080, 0.0198),
        (0.052, 0.0198),
        # Stepped CNC dome body
        (0.048, 0.0260),
        (0.036, 0.0355),
        (0.022, 0.0435),
        (0.012, 0.0470),
        (0.000, 0.0470),
        (0.000, 0.0355),
    ]
    bm_lathe_x(bm, profile, segments=56, mat_index=0)

    # Matching 3 triangular bolt ears at 0 deg, 120 deg, 240 deg
    for deg in (0.0, 120.0, 240.0):
        ang = math.radians(deg)
        r_ear = 0.054
        ey = -r_ear * math.sin(ang)
        ez = r_ear * math.cos(ang)
        m_ear = Matrix.Translation((0.006, ey, ez)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
        bm_add_cylinder_transformed(bm, 0.0125, 0.012, 24, m_ear, mat_index=0)
        wy = -0.044 * math.sin(ang)
        wz = 0.044 * math.cos(ang)
        m_web = Matrix.Translation((0.006, wy, wz)) @ Matrix.Rotation(ang, 4, "X")
        bm_add_box_transformed(bm, 0.012, 0.018, 0.022, m_web, mat_index=0)

    # 6 structural cooling ribs curving down the dome (proud CNC gussets)
    for k in range(6):
        ang = math.radians(k * 60.0 + 30.0)
        wy = 0.036 * math.cos(ang)
        wz = 0.036 * math.sin(ang)
        m_rib = (
            Matrix.Translation((0.029, wy, wz))
            @ Matrix.Rotation(ang, 4, "X")
            @ Matrix.Rotation(math.radians(-32.0), 4, "Z")
        )
        bm_add_box_transformed(bm, 0.036, 0.0085, 0.0052, m_rib, mat_index=0)

    return finalize_mesh("part_16", bm, mats["cnc_aluminum"], (0.055, 0.0, 0.0), smooth_angle=32.0)


def build_shcs_bolt(name, loc_gltf, mats):
    """A4-80 Stainless M6x25 Socket-Head Cap Screw + captive copper-accented washer."""
    bm = bmesh.new()
    # Bolt head at x = 0..+0.011, washer at x = -0.002..0, threaded shank x = -0.034..-0.002
    profile = [
        (-0.034, 0.0005),
        (-0.033, 0.0038),
    ]
    # Crisp machined thread ridges along shank
    for k in range(11):
        tx = -0.031 + k * 0.0022
        profile.append((tx, 0.0046))
        profile.append((tx + 0.0011, 0.0038))
    profile.extend([
        (-0.002, 0.0046),
        (0.000, 0.0046),
        (0.000, 0.0076),  # head base
        (0.001, 0.0080),
        (0.010, 0.0080),  # knurled head OD
        (0.011, 0.0070),
        (0.011, 0.0044),  # hex socket recess
        (0.004, 0.0044),
        (0.004, 0.0005),
    ])
    bm_lathe_x(bm, profile, segments=28, mat_index=0)

    # Captive burnished copper-stainless seal washer under head
    w_prof = [
        (-0.0024, 0.0050),
        (-0.0024, 0.0102),
        (-0.0002, 0.0102),
        (-0.0002, 0.0050),
        (-0.0024, 0.0050),
    ]
    bm_lathe_x(bm, w_prof, segments=28, mat_index=1)

    # Hex socket shadow cup inside head
    m_sock = Matrix.Translation((0.0098, 0.0, 0.0)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
    bm_add_cylinder_transformed(bm, 0.0040, 0.0032, 6, m_sock, mat_index=2)

    return finalize_mesh(
        name, bm, [mats["stainless_bright"], mats["copper_burnished"], mats["spring_steel"]], loc_gltf, smooth_angle=35.0
    )


def build_part_20_sensor_plug(mats):
    """part_20: C36000 Brass M12x1.5 Diagnostic Temp-Sensor Port Plug + bonded EPDM Dowty washer."""
    bm = bmesh.new()
    # Oriented vertically along +Y_gltf (+Z_blender)
    profile = [
        (-0.016, 0.0005),
        (-0.015, 0.0074),
    ]
    for k in range(5):
        tz = -0.013 + k * 0.0023
        profile.append((tz, 0.0088))
        profile.append((tz + 0.0011, 0.0076))
    profile.extend([
        (0.000, 0.0088),
        (0.000, 0.0128),  # brass flange shoulder
        (0.003, 0.0128),
        (0.0035, 0.0105),
        (0.0135, 0.0105),
        (0.0145, 0.0085),
        (0.0145, 0.0005),
    ])
    bm_lathe_axis(bm, profile, axis="Z", segments=32, mat_index=0)

    # Crisp 17mm brass hex head
    m_hex = Matrix.Translation((0.0, 0.0, 0.0082))
    bm_add_cylinder_transformed(bm, 0.0132, 0.0102, 6, m_hex, mat_index=0)

    # Bonded black EPDM + steel Dowty seal washer under flange
    d_prof = [
        (-0.0026, 0.0090),
        (-0.0026, 0.0136),
        (-0.0002, 0.0136),
        (-0.0002, 0.0090),
        (-0.0026, 0.0090),
    ]
    bm_lathe_axis(bm, d_prof, axis="Z", segments=32, mat_index=1)

    return finalize_mesh("part_20", bm, [mats["brass_machined"], mats["epdm_rubber"]], (0.008, 0.056, 0.0), smooth_angle=35.0)


# ---------------------------------------------------------------------------
# Manifest + Assembly/Exploded/Tray Specification for All 20 Parts
# ---------------------------------------------------------------------------
# Black Magnetic Assembly Mat sits on workbench at glTF (0.0, 0.904, -2.48)
# Mat dimensions: 0.86m wide (X: -0.43..+0.43) x 0.50m deep (Z: -2.73..-2.23)
MAT_CENTER = (0.0, 0.904, -2.48)

PARTS_SPEC = [
    # (id, idx, name, subassembly, material, tool, unitCostUsd, torqueNm, installedPos, explodedOffset, trayLocalXZ, trayRotDeg, restHalfH)
    ("part_01", 1, "Main 3-Way Valve Housing", "A: Housing & Ports", "CNC-milled 6061-T6 aluminum, Type III hard anodized", "Soft-jaw bench vise", 22.5, 0,
     [0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [-0.314, 0.0], [0, 12, 0], 0.052),
    ("part_02", 2, "PTFE-Bronze Guide Bushing", "A: Housing & Ports", "Sintered SAE 841 PTFE-impregnated bronze", "Manual arbor press + bushing driver", 2.4, 0,
     [-0.022, 0.0, 0.0], [0.095, 0.0, 0.0], [-0.39, 0.17], [0, 0, 90], 0.015),
    ("part_03", 3, "Primary Coolant Inlet Barb Fitting", "A: Housing & Ports", "CNC-turned C36000 free-machining brass", "24 mm open-end wrench + PTFE sealant", 3.2, 18,
     [-0.092, 0.0, 0.0], [-0.095, 0.0, 0.0], [-0.31, 0.17], [0, 18, 0], 0.021),
    ("part_04", 4, "Bypass Recirculation Barb Fitting", "A: Housing & Ports", "CNC-turned C36000 free-machining brass", "24 mm open-end wrench + PTFE sealant", 3.2, 18,
     [-0.020, 0.0, 0.068], [0.0, 0.0, 0.092], [-0.235, 0.17], [0, -15, 0], 0.021),
    ("part_05", 5, "Thermal Wax Element Cup", "B: Wax Thermal Cartridge", "Deep-drawn C26000 brass cup with 82C paraffin wax", "85C verification mug + gloved placement", 9.8, 0,
     [-0.012, 0.0, 0.0], [0.160, 0.0, 0.0], [-0.3905, -0.17], [0, 22, 0], 0.021),
    ("part_06", 6, "Actuator Diaphragm Boot", "B: Wax Thermal Cartridge", "Peroxide-cured EPDM elastomer (70 Shore A)", "Glycol assembly lube + nylon stylus", 1.6, 0,
     [0.008, 0.0, 0.0], [0.210, 0.0, 0.0], [-0.3265, -0.17], [0, 0, 90], 0.012),
    ("part_07", 7, "Hardened Actuator Thrust Pin", "B: Wax Thermal Cartridge", "Centerless-ground 17-4PH H900 stainless steel", "Digital vernier caliper + hand insert", 2.1, 0,
     [0.032, 0.0, 0.0], [0.245, 0.0, 0.0], [-0.2585, -0.17], [0, 8, 0], 0.006),
    ("part_08", 8, "Actuator Retention Circlip", "B: Wax Thermal Cartridge", "Spring-tempered 301 stainless steel", "Internal snap-ring pliers", 0.45, 0,
     [0.004, 0.0, 0.0], [0.225, 0.062, 0.0], [-0.187, -0.17], [0, 0, 90], 0.002),
    ("part_09", 9, "Air-Bleed Jiggle-Pin Check Valve", "B: Wax Thermal Cartridge", "Stamped 304 stainless steel", "Needle-nose tweezers + staking punch", 0.75, 0,
     [0.018, 0.024, 0.0], [0.335, 0.068, 0.0], [-0.136, -0.17], [0, 25, 0], 0.006),
    ("part_10", 10, "Primary Dual-Action Valve Spool", "C: Spool & Fail-Safe", "Precision-turned 316L stainless steel", "0.05 mm feeler gauge + hand slide", 8.6, 0,
     [0.014, 0.0, 0.0], [0.340, 0.0, 0.0], [-0.074, -0.17], [0, 0, 90], 0.021),
    ("part_11", 11, "Radiator Port Face Seal Ring", "C: Spool & Fail-Safe", "Molded peroxide-cured EPDM (70 Shore A)", "Non-marring nylon O-ring pick", 1.35, 0,
     [0.034, 0.0, 0.0], [0.390, 0.0, 0.0], [0.012, -0.17], [0, 0, 90], 0.005),
    ("part_12", 12, "Primary Calibrated Return Spring", "C: Spool & Fail-Safe", "Shot-peened 302 stainless steel helical spring", "Bench spring compressor fork", 2.25, 0,
     [0.048, 0.0, 0.0], [0.455, 0.0, 0.0], [0.0935, -0.17], [0, 12, 0], 0.024),
    ("part_13", 13, "Fail-Safe Over-Pressure Relief Disc", "C: Spool & Fail-Safe", "Stamped 304 stainless steel", "Alignment mandrel + hand placement", 1.9, 0,
     [0.036, 0.0, 0.0], [0.515, 0.0, 0.0], [0.174, -0.17], [0, 0, 90], 0.004),
    ("part_14", 14, "Fail-Safe Relief Wave Spring", "C: Spool & Fail-Safe", "17-7PH stainless steel conical wave spring", "Centering pin snap-fit", 1.4, 0,
     [0.044, 0.0, 0.0], [0.560, 0.0, 0.0], [0.2515, -0.17], [0, 0, 90], 0.007),
    ("part_15", 15, "Housing Main Cover O-Ring", "D: Cover & Fastening", "Peroxide-cured EPDM AS568-136 static O-ring", "Nylon O-ring pick + glycol lube", 1.1, 0,
     [0.052, 0.0, 0.0], [0.605, 0.0, 0.0], [0.36, -0.17], [0, 0, 90], 0.004),
    ("part_16", 16, "Radiator Outlet Dome End Cap", "D: Cover & Fastening", "CNC-milled 6061-T6 aluminum, 19 mm beaded neck", "Alignment dowel + hand seat", 12.4, 0,
     [0.055, 0.0, 0.0], [0.665, 0.0, 0.0], [0.136, 0.166], [0, -18, 0], 0.050),
    ("part_17", 17, "Cover Flange Bolt #1 (0-Deg Boss)", "D: Cover & Fastening", "A4-80 stainless steel M6x25 SHCS + captive washer", "1/4-inch click torque wrench (5 mm hex)", 0.65, 10,
     [0.068, 0.054, 0.0], [0.765, 0.024, 0.0], [0.27, 0.12], [0, 10, 0], 0.010),
    ("part_18", 18, "Cover Flange Bolt #2 (120-Deg Boss)", "D: Cover & Fastening", "A4-80 stainless steel M6x25 SHCS + captive washer", "1/4-inch click torque wrench (5 mm hex)", 0.65, 10,
     [0.068, -0.027, 0.04677], [0.765, -0.012, 0.022], [0.27, 0.16], [0, 10, 0], 0.010),
    ("part_19", 19, "Cover Flange Bolt #3 (240-Deg Boss)", "D: Cover & Fastening", "A4-80 stainless steel M6x25 SHCS + captive washer", "1/4-inch click torque wrench (5 mm hex)", 0.65, 10,
     [0.068, -0.027, -0.04677], [0.765, -0.012, -0.022], [0.27, 0.2], [0, 10, 0], 0.010),
    ("part_20", 20, "Diagnostic Temp-Sensor Port Plug", "D: Cover & Fastening", "C36000 brass M12x1.5 hex plug + EPDM Dowty seal", "17 mm crowfoot torque wrench", 1.85, 18,
     [0.008, 0.056, 0.0], [0.0, 0.115, 0.0], [0.36, 0.166], [0, 0, 0], 0.016),
]


def build_all_parts(mats):
    objs = {}
    objs["part_01"] = build_part_01_housing(mats)
    objs["part_02"] = build_part_02_bushing(mats)
    objs["part_03"] = build_part_03_inlet_barb(mats)
    objs["part_04"] = build_part_04_bypass_barb(mats)
    objs["part_05"] = build_part_05_wax_cup(mats)
    objs["part_06"] = build_part_06_diaphragm_boot(mats)
    objs["part_07"] = build_part_07_thrust_pin(mats)
    objs["part_08"] = build_part_08_circlip(mats)
    objs["part_09"] = build_part_09_jiggle_pin(mats)
    objs["part_10"] = build_part_10_valve_spool(mats)
    objs["part_11"] = build_part_11_face_seal(mats)
    objs["part_12"] = build_part_12_return_spring(mats)
    objs["part_13"] = build_part_13_relief_disc(mats)
    objs["part_14"] = build_part_14_wave_spring(mats)
    objs["part_15"] = build_part_15_cover_oring(mats)
    objs["part_16"] = build_part_16_dome_cap(mats)
    objs["part_17"] = build_shcs_bolt("part_17", (0.068, 0.054, 0.0), mats)
    objs["part_18"] = build_shcs_bolt("part_18", (0.068, -0.027, 0.04677), mats)
    objs["part_19"] = build_shcs_bolt("part_19", (0.068, -0.027, -0.04677), mats)
    objs["part_20"] = build_part_20_sensor_plug(mats)
    return objs


def write_manifest(objs):
    manifest = {
        "widget": "ThermoLock-82",
        "fullName": "ThermoLock-82: Passive Wax-Actuated 3-Way Split-Cooling Thermostatic Bypass Valve",
        "scale": 1.8,
        "units": "meters_gltf_yup",
        "assemblyCenterWorld": [0.0, 0.958, -2.48],
        "matCenterWorld": list(MAT_CENTER),
        "partCount": len(PARTS_SPEC),
        "totalUnitBomUsd": round(sum(p[6] for p in PARTS_SPEC), 2),
        "parts": {},
    }
    total_tris = 0
    for spec in PARTS_SPEC:
        pid, idx, name, sub, mat_desc, tool, cost, torque, inst_pos, exp_off, tray_xz, tray_rot_deg, rest_h = spec
        obj = objs[pid]
        tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
        total_tris += tris
        tray_world = [
            round(MAT_CENTER[0] + tray_xz[0], 4),
            round(MAT_CENTER[1] + rest_h, 4),
            round(MAT_CENTER[2] + tray_xz[1], 4),
        ]
        tray_rot_rad = [round(math.radians(a), 4) for a in tray_rot_deg]
        manifest["parts"][pid] = {
            "id": pid,
            "idx": idx,
            "name": name,
            "subassembly": sub,
            "material": mat_desc,
            "tool": tool,
            "unitCostUsd": cost,
            "torqueNm": torque,
            "installedPos": inst_pos,
            "installedRot": [0.0, 0.0, 0.0],
            "explodedOffset": exp_off,
            "trayPos": tray_world,
            "trayLocalPos": [tray_xz[0], rest_h, tray_xz[1]],
            "trayRot": tray_rot_rad,
            "triangles": tris,
        }
    manifest["totalTriangles"] = total_tris
    with open(OUT_JSON, "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"[thermolock82] Wrote manifest {OUT_JSON} ({len(PARTS_SPEC)} parts, {total_tris} tris)")


def export_glb():
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_image_format="JPEG",
        export_image_quality=90,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14,
        export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=12,
    )
    sz = os.path.getsize(OUT_GLB)
    print(f"[thermolock82] Exported {OUT_GLB} ({sz / 1024:.1f} KB)")


# ---------------------------------------------------------------------------
# Cycles Studio Macro Proof Renders (Assembled + Exploded)
# ---------------------------------------------------------------------------
def setup_studio_render(scene, width=1280, height=720, samples=48):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 4
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = 0.25

    # Moody dark industrial blueprint studio world with subtle metallic reflections
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    tex_c = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.010, 0.015, 0.022, 1.0)
    ramp.color_ramp.elements[1].position = 0.80
    ramp.color_ramp.elements[1].color = (0.055, 0.072, 0.095, 1.0)
    nt.links.new(tex_c.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.95
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def add_area_light(name, loc_gltf, target_gltf, energy, color, size_x, size_y):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.energy = energy
    ld.color = color
    ld.shape = "RECTANGLE"
    ld.size = size_x
    ld.size_y = size_y
    lo = bpy.data.objects.new(name, ld)
    bpy.context.collection.objects.link(lo)
    lo.location = g2b(*loc_gltf)
    direction = g2b(*target_gltf) - lo.location
    lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return lo


def add_camera(name, loc_gltf, target_gltf, lens=55.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.01
    cd.clip_end = 50.0
    co = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(co)
    co.location = g2b(*loc_gltf)
    direction = g2b(*target_gltf) - co.location
    co.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = co
    return co


def add_studio_backdrop():
    """Dark slate studio table sweep so machined metals gleam dramatically."""
    bpy.ops.mesh.primitive_plane_add(size=6.0, location=(0.25, 0.0, -0.056))
    plane = bpy.context.active_object
    plane.name = "_studio_floor"
    m = bpy.data.materials.new("_StudioTable")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.016, 0.022, 0.030, 1.0)
    b.inputs["Roughness"].default_value = 0.34
    b.inputs["Metallic"].default_value = 0.25
    plane.data.materials.append(m)
    return plane


def render_proofs(objs):
    scene = bpy.context.scene
    setup_studio_render(scene, width=1280, height=720, samples=44)
    floor = add_studio_backdrop()

    # 3-point warm-key / cool-rim / overhead-softbox studio lighting
    l_key = add_area_light("Key", (0.25, 0.55, 0.55), (0.02, 0.0, 0.0), 42.0, (1.0, 0.90, 0.76), 0.7, 0.45)
    l_rim = add_area_light("Rim", (-0.45, 0.45, -0.50), (0.02, 0.0, 0.0), 34.0, (0.68, 0.84, 1.0), 0.9, 0.35)
    l_top = add_area_light("Top", (0.20, 0.95, 0.05), (0.20, 0.0, 0.0), 26.0, (0.95, 0.97, 1.0), 1.4, 0.5)

    # 1. Assembled Hero Beauty Shot (full valve + all 3 ports cleanly framed!)
    cam = add_camera("CamAssembled", (0.15, 0.20, 0.43), (0.012, 0.005, 0.008), lens=54.0)
    scene.render.filepath = os.path.join(PROOF_DIR, "blender_thermolock82_assembled.png")
    bpy.ops.render.render(write_still=True)
    print(f"[thermolock82] Rendered {scene.render.filepath}")

    # 2. Exploded 20-Part Blueprint Macro Shot (ALL 20 parts framed end-to-end!)
    floor.location.z = -0.22
    for spec in PARTS_SPEC:
        pid = spec[0]
        inst = spec[8]
        exp = spec[9]
        pos = (inst[0] + exp[0], inst[1] + exp[1], inst[2] + exp[2])
        objs[pid].location = g2b(*pos)

    l_key.location = g2b(0.40, 1.05, 1.10)
    l_key.data.energy = 125.0
    l_key.data.size = 2.0
    l_rim.location = g2b(0.30, 0.85, -0.95)
    l_rim.data.energy = 90.0
    l_rim.data.size = 2.2
    l_top.location = g2b(0.35, 1.45, 0.15)
    l_top.data.energy = 60.0
    l_top.data.size = 2.4

    cam.location = g2b(0.34, 0.38, 1.48)
    direction = g2b(0.32, 0.025, 0.0) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 42.0

    scene.render.filepath = os.path.join(PROOF_DIR, "blender_thermolock82_exploded.png")
    bpy.ops.render.render(write_still=True)
    print(f"[thermolock82] Rendered {scene.render.filepath}")


def main():
    reset_scene()
    mats = build_materials(tex_size=512)
    objs = build_all_parts(mats)
    write_manifest(objs)
    export_glb()
    if os.environ.get("EPIPHANY_SKIP_CYCLES") != "1":
        render_proofs(objs)


if __name__ == "__main__":
    main()
