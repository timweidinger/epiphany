#!/usr/bin/env python3
"""
Epiphany Act 1: Hyper-Realistic American Home Garage Environment Builder (Blender 5.2 LTS)

Dimensions (glTF Y-up meters):
  - Interior Width  (X): 6.8m  [-3.4, +3.4]
  - Interior Depth  (Z): 6.4m  [-3.2, +3.2] (back CMU wall z=-3.15, roll-up door z=+3.15)
  - Interior Height (Y): 3.0m  [0.0, 3.0]   (concrete floor exact y=0.0, workbench top exact y=0.90)

Exports:
  - /home/tim/projects/epiphany/assets/garage.glb
  - /home/tim/projects/epiphany/assets/garage_manifest.json
  - /home/tim/dirac/docs/epiphany/proofs/blender/blender_garage_first_person.png
"""

import json
import math
import os
import random
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

OUT_GLB = "/home/tim/projects/epiphany/assets/garage.glb"
OUT_JSON = "/home/tim/projects/epiphany/assets/garage_manifest.json"
PROOF_DIR = "/home/tim/dirac/docs/epiphany/proofs/blender"

os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
os.makedirs(PROOF_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Coordinate Helpers: glTF Y-up (gx, gy, gz) -> Blender Z-up (bx, by, bz)
# ---------------------------------------------------------------------------
def g2b(gx, gy, gz):
    return Vector((gx, -gz, gy))


def rot_y_gltf(deg):
    """Rotation around glTF Y-up axis corresponds to rotation around Blender Z-up axis."""
    return Matrix.Rotation(math.radians(deg), 4, "Z")


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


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


def _height_to_normal(height, strength=2.5):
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


def make_pbr_mat(name, base_rgb, orm_rgb, normal_rgb, normal_strength=0.65, clearcoat=0.0):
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

    # ORM (R=AO, G=Roughness, B=Metallic)
    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = _make_image(f"{name}_orm", orm_rgb, "Non-Color")
    nt.links.new(mp.outputs["Vector"], t_orm.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    sep.mode = "RGB"
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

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
        bsdf.inputs["Coat Roughness"].default_value = 0.10

    return mat


def make_simple_mat(name, color, roughness=0.5, metallic=0.0, emission=None, emission_strength=0.0, alpha=1.0, clearcoat=0.0):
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
        bsdf.inputs["Coat Roughness"].default_value = 0.08
    return mat


def build_materials():
    """Generate rich procedural PBR textures (1024px-2048px) for authentic GTA-6 garage materiality."""
    mats = {}

    # 1. CONCRETE SLAB FLOOR (2048px: troweled grain, expansion joints, cracks, oil drips near car bay)
    S = 2048
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    n_macro = _fbm(S, [4, 8, 16, 32], 11)
    n_fine = _fbm(S, [32, 64, 128, 256], 12)
    jx = np.minimum(np.abs(x - 0.5), np.minimum(x, 1.0 - x))
    jy = np.minimum(np.abs(y - 0.5), np.minimum(y, 1.0 - y))
    joint_mask = np.clip(1.0 - np.minimum(jx, jy) / 0.0040, 0.0, 1.0)
    crack_warp = _fbm(S, [6, 12, 24], 13) * 0.06
    crack_d = np.abs((y - 0.34) - 0.25 * (x - 0.5) + crack_warp)
    crack_mask = np.clip(1.0 - crack_d / 0.0018, 0.0, 1.0) * (x > 0.15) * (x < 0.85)
    oil1 = np.exp(-(((x - 0.28) / 0.10) ** 2 + ((y - 0.55) / 0.13) ** 2))
    oil2 = np.exp(-(((x - 0.36) / 0.07) ** 2 + ((y - 0.44) / 0.08) ** 2))
    oil = np.clip((oil1 + 0.8 * oil2) * (0.6 + 0.7 * n_macro), 0.0, 1.0)

    c_lum = 0.25 + 0.14 * n_macro + 0.07 * (n_fine - 0.5)
    c_lum = c_lum * (1.0 - 0.52 * joint_mask) * (1.0 - 0.48 * crack_mask) * (1.0 - 0.52 * oil)
    conc_base = np.stack([c_lum * 0.98, c_lum * 0.99, c_lum * 1.02], axis=-1)
    conc_rough = np.clip(0.84 + 0.12 * (1.0 - n_fine) - 0.38 * oil + 0.12 * joint_mask, 0.40, 0.96)
    conc_orm = np.stack([
        np.clip(1.0 - 0.5 * joint_mask - 0.3 * crack_mask, 0.4, 1.0),
        conc_rough,
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    h_conc = 0.65 * n_fine + 0.35 * n_macro - 0.65 * joint_mask - 0.45 * crack_mask
    mats["concrete_slab"] = make_pbr_mat(
        "Mat_Concrete_Slab", conc_base, conc_orm, _height_to_normal(h_conc, 4.2), normal_strength=0.90
    )

    # 2. CMU CINDERBLOCK WALL (2048px: weathered gritty gray blocks, uneven chipped mortar, soot/dust mottling!)
    S = 2048
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    rows = 10.0
    cols = 5.0
    warp = (_fbm(S, [16, 32, 64], 24) - 0.5) * 0.012
    ry = (y + warp * 0.5) * rows
    row_idx = np.floor(ry).astype(np.int32)
    fy = ry - np.floor(ry)
    rx = (x + warp * 0.3) * cols + 0.5 * (row_idx % 2)
    col_idx = np.floor(rx).astype(np.int32)
    fx = rx - np.floor(rx)
    mh = np.clip((0.048 - np.minimum(fy, 1.0 - fy)) / 0.022, 0.0, 1.0)
    mv = np.clip((0.028 - np.minimum(fx, 1.0 - fx)) / 0.014, 0.0, 1.0)
    mortar = np.maximum(mh, mv)
    block_hash = np.sin(row_idx * 12.9898 + col_idx * 78.233) * 43758.5453
    block_var = block_hash - np.floor(block_hash)
    porosity = _fbm(S, [32, 64, 128, 256], 21)
    pits = np.clip((_fbm(S, [64, 128, 256], 25) - 0.62) * 3.5, 0.0, 1.0)
    weather = _fbm(S, [3, 6, 12, 24], 22)
    streaks = _tile_noise(S, 18, 23) * (1.0 - y * 0.45)
    cmu_v = (0.28 + 0.09 * (block_var - 0.5) + 0.11 * (weather - 0.5) + 0.06 * (porosity - 0.5) - 0.07 * streaks - 0.09 * pits)
    cmu_v = cmu_v * (1.0 - mortar) + (0.22 + 0.05 * porosity - 0.04 * weather) * mortar
    cmu_base = np.stack([cmu_v * 1.01, cmu_v * 1.00, cmu_v * 0.97], axis=-1)
    cmu_orm = np.stack([
        np.clip(1.0 - 0.45 * mortar - 0.25 * pits - 0.15 * (1.0 - porosity), 0.30, 1.0),
        np.clip(0.88 + 0.10 * (1.0 - porosity) + 0.05 * mortar, 0.74, 0.98),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    h_cmu = (0.58 + 0.34 * porosity - 0.28 * pits + 0.08 * block_var) * (1.0 - mortar) + 0.16 * mortar
    mats["cmu_wall"] = make_pbr_mat(
        "Mat_CMU_Cinderblock", cmu_base, cmu_orm, _height_to_normal(h_cmu, 6.2), normal_strength=1.05
    )

    # 3. SCARRED OAK BUTCHER-BLOCK WORKBENCH (2048px: aged oak grain, oil stains, deep gouges & workshop patina!)
    S = 2048
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    planks = 12.0
    py = y * planks
    p_idx = np.floor(py).astype(np.int32)
    pfy = py - np.floor(py)
    p_seam = np.clip((0.028 - np.minimum(pfy, 1.0 - pfy)) / 0.014, 0.0, 1.0)
    p_var = (np.sin(p_idx * 41.3 + 1.7) * 0.5 + 0.5)
    n_grain_x = _fbm(S, [4, 8, 16, 32], 31)
    grain_phase = y * 54.0 + 4.2 * n_grain_x + p_idx * 2.7
    grain = 0.5 + 0.5 * np.sin(grain_phase * 2.0 * np.pi)
    fine_fibers = _fbm(S, [16, 64, 128, 256], 32)
    oil_work = np.exp(-(((x - 0.5) / 0.36) ** 2 + ((y - 0.52) / 0.32) ** 2))
    oil_ring = np.exp(-((np.sqrt((x - 0.72) ** 2 + (y - 0.38) ** 2) - 0.05) / 0.008) ** 2) * 0.45
    scratches = np.clip((_fbm(S, [32, 64, 128], 33) - 0.64) * 5.0, 0.0, 1.0) * (np.sin((x * 23.0 + y * 9.0) * 6.28) > 0.65)
    w_tone = 0.70 + 0.30 * p_var - 0.25 * oil_work - 0.22 * oil_ring - 0.16 * grain * 0.45 + 0.12 * (fine_fibers - 0.5) - 0.38 * p_seam + 0.20 * scratches
    oak_base = np.stack([
        np.clip(0.35 * w_tone, 0.03, 0.70),
        np.clip(0.20 * w_tone, 0.018, 0.45),
        np.clip(0.095 * w_tone, 0.008, 0.24),
    ], axis=-1)
    oak_rough = np.clip(0.54 + 0.20 * (1.0 - grain) - 0.18 * oil_work + 0.18 * scratches, 0.30, 0.86)
    oak_orm = np.stack([
        np.broadcast_to(np.clip(1.0 - 0.45 * p_seam, 0.5, 1.0), (S, S)),
        oak_rough,
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    h_oak = 0.55 + 0.22 * grain + 0.18 * fine_fibers - 0.52 * p_seam - 0.32 * scratches
    mats["oak_bench"] = make_pbr_mat(
        "Mat_Oak_ButcherBlock", oak_base, oak_orm, _height_to_normal(h_oak, 3.8), normal_strength=0.82
    )

    # 4. TIMBER RAFTERS & SHEATHING (512px dark aged framing lumber)
    S = 512
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    t_n = _fbm(S, [4, 8, 24], 41)
    t_grain = 0.5 + 0.5 * np.sin((y * 28.0 + 3.0 * t_n) * 6.283)
    t_v = 0.65 + 0.25 * t_grain + 0.15 * (t_n - 0.5)
    timb_base = np.stack([0.26 * t_v, 0.16 * t_v, 0.085 * t_v], axis=-1)
    timb_orm = np.stack([
        np.full((S, S), 0.9, dtype=np.float32),
        np.clip(0.80 + 0.12 * (1.0 - t_grain), 0.68, 0.94),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["timber"] = make_pbr_mat(
        "Mat_Aged_Timber", timb_base, timb_orm, _height_to_normal(0.5 * t_grain + 0.5 * t_n, 2.8), normal_strength=0.65
    )

    # 5. AGED GARAGE DRYWALL (512px off-white/gray scuffed plaster)
    S = 512
    dw_m = _fbm(S, [4, 8, 16, 32], 51)
    dw_f = _fbm(S, [32, 64, 128], 52)
    dw_v = 0.42 + 0.08 * (dw_m - 0.5) + 0.03 * (dw_f - 0.5)
    dw_base = np.stack([dw_v * 0.98, dw_v * 0.97, dw_v * 0.94], axis=-1)
    dw_orm = np.stack([
        np.full((S, S), 0.95, dtype=np.float32),
        np.clip(0.86 + 0.08 * (1.0 - dw_f), 0.75, 0.96),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["drywall"] = make_pbr_mat(
        "Mat_Aged_Drywall", dw_base, dw_orm, _height_to_normal(dw_f, 1.4), normal_strength=0.35
    )

    # 6. PERFORATED METAL PEGBOARD (1024px: crisp metallic grid of dark recessed peg holes!)
    S = 1024
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    gx = (x * 48.0) % 1.0 - 0.5
    gy = (y * 26.0) % 1.0 - 0.5
    dist = np.sqrt(gx * gx + gy * gy)
    hole = np.clip((0.20 - dist) / 0.04, 0.0, 1.0)
    # Border margin without holes
    in_field = (x > 0.03) & (x < 0.97) & (y > 0.04) & (y < 0.96)
    hole = hole * in_field.astype(np.float32)
    p_m = _fbm(S, [8, 16, 32], 61)
    pv = (0.36 + 0.07 * (p_m - 0.5)) * (1.0 - 0.92 * hole)
    peg_base = np.stack([pv * 0.96, pv * 0.98, pv * 1.02], axis=-1)
    peg_orm = np.stack([
        1.0 - 0.85 * hole,
        np.clip(0.46 + 0.14 * (1.0 - p_m) + 0.45 * hole, 0.30, 0.95),
        np.clip(0.72 * (1.0 - hole), 0.0, 0.85),
    ], axis=-1)
    mats["pegboard"] = make_pbr_mat(
        "Mat_Perforated_Pegboard", peg_base, peg_orm, _height_to_normal(1.0 - hole + 0.08 * p_m, 4.5), normal_strength=0.95
    )

    # 7. GALVANIZED / INDUSTRIAL STEEL (512px: conduit, shelf uprights, door tracks, bench legs)
    S = 512
    spangle = _fbm(S, [16, 32, 64, 128], 71)
    g_m = _fbm(S, [4, 8, 16], 72)
    gv = 0.48 + 0.12 * (spangle - 0.5) + 0.08 * (g_m - 0.5)
    galv_base = np.stack([gv * 0.96, gv * 0.98, gv * 1.02], axis=-1)
    galv_orm = np.stack([
        np.clip(0.86 + 0.14 * g_m, 0.7, 1.0),
        np.clip(0.36 + 0.18 * (1.0 - spangle), 0.22, 0.62),
        np.full((S, S), 0.85, dtype=np.float32),
    ], axis=-1)
    mats["galv_steel"] = make_pbr_mat(
        "Mat_Galvanized_Steel", galv_base, galv_orm, _height_to_normal(spangle, 1.8), normal_strength=0.35
    )

    # 8. BLACK MAGNETIC ASSEMBLY MAT (1024px: subtle technical grid + recessed compartment lines!)
    S = 1024
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    m_grain = _fbm(S, [32, 64, 128], 81)
    # Fine grid markings
    gx = np.abs(((x * 20.0) % 1.0) - 0.5)
    gy = np.abs(((y * 12.0) % 1.0) - 0.5)
    grid_line = ((gx > 0.482) | (gy > 0.482)).astype(np.float32) * ((x > 0.04) & (x < 0.96) & (y > 0.06) & (y < 0.94))
    # Outer technical border frame
    b_x = np.minimum(x, 1.0 - x)
    b_y = np.minimum(y, 1.0 - y)
    border = ((np.abs(b_x - 0.03) < 0.004) | (np.abs(b_y - 0.04) < 0.004)).astype(np.float32)
    mat_v = 0.042 + 0.012 * (m_grain - 0.5) + 0.035 * grid_line + 0.08 * border
    mat_base = np.stack([mat_v, mat_v * 1.02, mat_v * 1.06], axis=-1)
    mat_orm = np.stack([
        np.full((S, S), 0.95, dtype=np.float32),
        np.clip(0.76 + 0.10 * (1.0 - m_grain) - 0.12 * border, 0.55, 0.90),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["assembly_mat"] = make_pbr_mat(
        "Mat_Magnetic_Assembly_Mat", mat_base, mat_orm, _height_to_normal(0.5 * m_grain - 0.25 * border, 1.6), normal_strength=0.35
    )

    # 9. CORRUGATED KRAFT CARDBOARD (512px: fine flute ribs + kraft fiber mottling)
    S = 512
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    flute = 0.5 + 0.5 * np.sin(y * 2.0 * np.pi * 88.0)
    cb_n = _fbm(S, [8, 24, 64], 91)
    cb_v = 0.85 + 0.18 * (cb_n - 0.5) + 0.05 * (flute - 0.5)
    cb_base = np.stack([0.52 * cb_v, 0.37 * cb_v, 0.22 * cb_v], axis=-1)
    cb_orm = np.stack([
        np.full((S, S), 0.92, dtype=np.float32),
        np.clip(0.84 + 0.08 * (1.0 - cb_n), 0.72, 0.95),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["cardboard"] = make_pbr_mat(
        "Mat_Corrugated_Cardboard", cb_base, cb_orm, _height_to_normal(0.6 * flute + 0.4 * cb_n, 1.8), normal_strength=0.45
    )

    # 10. HAND-DRAWN MECHANICAL BLUEPRINT PAPER (512px: real technical valve lines on aged drafting paper!)
    S = 512
    y = np.linspace(0, 1, S, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, S, dtype=np.float32)[None, :]
    p_tex = _fbm(S, [8, 16, 48], 101)
    ink = np.zeros((S, S), dtype=np.float32)
    # Border & title block
    ink = np.maximum(ink, ((np.abs(x - 0.05) < 0.004) | (np.abs(x - 0.95) < 0.004)) & (y > 0.05) & (y < 0.95))
    ink = np.maximum(ink, ((np.abs(y - 0.05) < 0.004) | (np.abs(y - 0.95) < 0.004)) & (x > 0.05) & (x < 0.95))
    ink = np.maximum(ink, (np.abs(y - 0.20) < 0.003) & (x > 0.58) & (x < 0.95))
    ink = np.maximum(ink, (np.abs(x - 0.58) < 0.003) & (y > 0.05) & (y < 0.20))
    # Valve orthographic schematic (center circle + crosshairs + cooling ribs + flanges!)
    r_c = np.sqrt((x - 0.30) ** 2 + (y - 0.58) ** 2)
    ink = np.maximum(ink, (np.abs(r_c - 0.16) < 0.004) | (np.abs(r_c - 0.10) < 0.003) | (np.abs(r_c - 0.05) < 0.0025))
    # Side view rectangle + cooling ribs
    ink = np.maximum(ink, ((np.abs(y - 0.72) < 0.0035) | (np.abs(y - 0.44) < 0.0035)) & (x > 0.55) & (x < 0.86))
    for rx in np.linspace(0.57, 0.84, 8):
        ink = np.maximum(ink, (np.abs(x - rx) < 0.0025) & (y > 0.43) & (y < 0.73))
    # Centerline dashed axis
    ink = np.maximum(ink, (np.abs(y - 0.58) < 0.002) & ((x * 40.0) % 1.0 < 0.55) & (x > 0.10) & (x < 0.90))
    # Notes lines bottom left
    for ly in [0.12, 0.16, 0.20, 0.24]:
        ink = np.maximum(ink, (np.abs(y - ly) < 0.0025) & (x > 0.10) & (x < 0.48))
    paper = 0.82 + 0.09 * (p_tex - 0.5)
    bp_base = np.stack([
        paper * 0.96 * (1.0 - 0.72 * ink),
        paper * 0.90 * (1.0 - 0.68 * ink),
        paper * 0.76 * (1.0 - 0.55 * ink),
    ], axis=-1)
    bp_orm = np.stack([
        np.full((S, S), 0.95, dtype=np.float32),
        np.full((S, S), 0.88, dtype=np.float32),
        np.zeros((S, S), dtype=np.float32),
    ], axis=-1)
    mats["blueprint_paper"] = make_pbr_mat(
        "Mat_Blueprint_Paper", bp_base, bp_orm, _height_to_normal(p_tex, 0.8), normal_strength=0.25
    )

    # 11. DYNO PRESSURE / FLOW DIAL GAUGE FACE (512px: cream dial + crisp ticks + GREEN EUREKA ZONE!)
    S = 512
    yy = np.linspace(-1, 1, S, dtype=np.float32)[:, None]
    xx = np.linspace(-1, 1, S, dtype=np.float32)[None, :]
    rr = np.sqrt(xx * xx + yy * yy)
    ang = np.arctan2(yy, xx)  # -pi..pi (top is +pi/2)
    g_n = _fbm(S, [8, 16], 111)
    dial_r = np.full((S, S), 0.86, dtype=np.float32) + 0.04 * (g_n - 0.5)
    dial_g = np.full((S, S), 0.83, dtype=np.float32) + 0.04 * (g_n - 0.5)
    dial_b = np.full((S, S), 0.74, dtype=np.float32) + 0.03 * (g_n - 0.5)
    # Green Eureka optimal flow/temp zone wedge at top (ang from 45 deg to 135 deg, radius 0.45..0.80)
    green_zone = (rr > 0.42) & (rr < 0.80) & (ang > math.radians(48)) & (ang < math.radians(132))
    dial_r[green_zone] = 0.16
    dial_g[green_zone] = 0.62
    dial_b[green_zone] = 0.24
    # Red overheat warning arc on right (ang from -25 deg to +25 deg)
    red_zone = (rr > 0.68) & (rr < 0.80) & (ang > math.radians(-22)) & (ang < math.radians(28))
    dial_r[red_zone] = 0.78
    dial_g[red_zone] = 0.16
    dial_b[red_zone] = 0.14
    # Outer scale ring & radial tick marks
    ring_tick = (np.abs(rr - 0.81) < 0.015) | (np.abs(rr - 0.41) < 0.010)
    tick_ang = (ang + math.pi) * (24.0 / (2.0 * math.pi))
    ink_g = ring_tick | ((rr > 0.70) & (rr < 0.82) & (np.abs((tick_ang % 1.0) - 0.5) < 0.055))
    dial_r[ink_g] = 0.08
    dial_g[ink_g] = 0.08
    dial_b[ink_g] = 0.09
    dg_base = np.stack([dial_r, dial_g, dial_b], axis=-1)
    dg_orm = np.stack([np.ones((S, S), dtype=np.float32), np.full((S, S), 0.35, dtype=np.float32), np.zeros((S, S), dtype=np.float32)], axis=-1)
    mats["dyno_dial"] = make_pbr_mat(
        "Mat_Dyno_Gauge_Dial", dg_base, dg_orm, _height_to_normal(g_n, 0.3), normal_strength=0.10
    )

    # 12. VINTAGE GREEN ENAMEL LAMP PAINT (512px: rich glossy dark forest enamel with subtle wear)
    S = 512
    en_n = _fbm(S, [6, 16, 48], 121)
    en_base = np.stack([
        0.13 + 0.04 * (en_n - 0.5),
        0.27 + 0.06 * (en_n - 0.5),
        0.16 + 0.04 * (en_n - 0.5),
    ], axis=-1)
    en_orm = np.stack([
        np.ones((S, S), dtype=np.float32),
        np.clip(0.24 + 0.14 * (1.0 - en_n), 0.16, 0.42),
        np.full((S, S), 0.25, dtype=np.float32),
    ], axis=-1)
    mats["lamp_green"] = make_pbr_mat(
        "Mat_Enamel_Green", en_base, en_orm, _height_to_normal(en_n, 1.0), normal_strength=0.22, clearcoat=0.7
    )

    # 13. METALLIC DARK CHARCOAL CAR PAINT (512px: GTA-6 clearcoated late-90s sedan paint!)
    S = 512
    cp_n = _fbm(S, [8, 24, 64], 131)
    cp_base = np.stack([
        0.095 + 0.025 * (cp_n - 0.5),
        0.105 + 0.025 * (cp_n - 0.5),
        0.125 + 0.030 * (cp_n - 0.5),
    ], axis=-1)
    cp_orm = np.stack([
        np.ones((S, S), dtype=np.float32),
        np.clip(0.20 + 0.09 * (1.0 - cp_n), 0.14, 0.32),
        np.full((S, S), 0.72, dtype=np.float32),
    ], axis=-1)
    mats["car_paint"] = make_pbr_mat(
        "Mat_Car_Charcoal_Paint", cp_base, cp_orm, _height_to_normal(cp_n, 0.5), normal_strength=0.12, clearcoat=1.0
    )

    # 14. Clean shared PBR materials (zero bloat, instant VRAM)
    mats["chrome"] = make_simple_mat("Mat_Chrome_Steel", (0.82, 0.84, 0.87), roughness=0.16, metallic=0.96)
    mats["dark_iron"] = make_simple_mat("Mat_Cast_Iron", (0.14, 0.15, 0.17), roughness=0.58, metallic=0.78)
    mats["vise_blue"] = make_simple_mat("Mat_Vise_Enamel", (0.14, 0.24, 0.32), roughness=0.45, metallic=0.35)
    mats["brass"] = make_simple_mat("Mat_Machined_Brass", (0.82, 0.62, 0.22), roughness=0.24, metallic=0.94)
    mats["copper"] = make_simple_mat("Mat_Copper", (0.78, 0.40, 0.22), roughness=0.28, metallic=0.92)
    mats["tool_red"] = make_simple_mat("Mat_ToolChest_Red", (0.62, 0.075, 0.070), roughness=0.24, metallic=0.22, clearcoat=0.7)
    mats["akro_blue"] = make_simple_mat("Mat_Akro_Blue", (0.10, 0.24, 0.44), roughness=0.42, metallic=0.0)
    mats["phone_cream"] = make_simple_mat("Mat_Vintage_Cream", (0.78, 0.72, 0.58), roughness=0.32, metallic=0.0, clearcoat=0.35)
    mats["rubber_black"] = make_simple_mat("Mat_Rubber_Black", (0.045, 0.048, 0.052), roughness=0.78, metallic=0.0)
    mats["foam_charcoal"] = make_simple_mat("Mat_Packing_Foam", (0.07, 0.075, 0.082), roughness=0.92, metallic=0.0)
    mats["rag_cloth"] = make_simple_mat("Mat_Shop_Rag", (0.42, 0.38, 0.31), roughness=0.92, metallic=0.0)
    mats["wood_door"] = make_simple_mat("Mat_House_Wood_Door", (0.34, 0.23, 0.14), roughness=0.52, metallic=0.0)
    mats["door_white"] = make_simple_mat("Mat_GarageDoor_Panel", (0.58, 0.56, 0.51), roughness=0.64, metallic=0.0)
    mats["car_glass"] = make_simple_mat("Mat_Car_Glass", (0.06, 0.09, 0.12), roughness=0.08, metallic=0.10, clearcoat=1.0)
    mats["headlight_glass"] = make_simple_mat("Mat_Headlight", (0.85, 0.88, 0.90), roughness=0.12, metallic=0.25)
    mats["taillight_red"] = make_simple_mat("Mat_Taillight", (0.55, 0.04, 0.04), roughness=0.18, metallic=0.10)
    mats["oil_yellow"] = make_simple_mat("Mat_Oil_Yellow", (0.76, 0.54, 0.08), roughness=0.34, metallic=0.0)
    mats["oil_blue"] = make_simple_mat("Mat_Oil_Blue", (0.10, 0.24, 0.56), roughness=0.32, metallic=0.0)
    mats["oil_white"] = make_simple_mat("Mat_Shop_White", (0.82, 0.80, 0.76), roughness=0.45, metallic=0.0)
    mats["ext_cord"] = make_simple_mat("Mat_Orange_Cord", (0.85, 0.28, 0.04), roughness=0.42, metallic=0.0)
    mats["needle_red"] = make_simple_mat("Mat_Gauge_Needle", (0.85, 0.10, 0.08), roughness=0.30, metallic=0.15)
    # Acrylic coolant cylinder & emissives (crystal-clear glass/acrylic transmission in Cycles + alpha in WebGL!)
    mats["acrylic_clear"] = make_simple_mat("Mat_Acrylic_Tube", (0.88, 0.94, 0.98), roughness=0.05, metallic=0.0, alpha=0.28, clearcoat=1.0)
    ac_bsdf = mats["acrylic_clear"].node_tree.nodes["Principled BSDF"]
    if "Transmission Weight" in ac_bsdf.inputs:
        ac_bsdf.inputs["Transmission Weight"].default_value = 0.92
        ac_bsdf.inputs["IOR"].default_value = 1.49
    # Grimy canvas cloth shop rag procedural material (oil-stained weave!)
    S = 512
    rg_w = _fbm(S, [32, 64, 128], 141)
    rg_s = _fbm(S, [4, 8, 16], 142)
    rg_v = 0.72 + 0.25 * (rg_s - 0.5) + 0.08 * (rg_w - 0.5)
    mats["rag_cloth"] = make_pbr_mat(
        "Mat_Shop_Rag",
        np.stack([0.34 * rg_v, 0.30 * rg_v, 0.24 * rg_v], axis=-1),
        np.stack([np.ones((S, S), dtype=np.float32), np.clip(0.90 + 0.08 * (1.0 - rg_w), 0.78, 0.98), np.zeros((S, S), dtype=np.float32)], axis=-1),
        _height_to_normal(0.7 * rg_w + 0.3 * rg_s, 2.2),
        normal_strength=0.65,
    )
    mats["bulb_glow"] = make_simple_mat(
        "Mat_Edison_Bulb", (1.0, 0.86, 0.58), roughness=0.15, metallic=0.0, emission=(1.0, 0.76, 0.38), emission_strength=14.0
    )
    mats["tube_glow"] = make_simple_mat(
        "Mat_Shop_Tube", (0.95, 0.97, 1.0), roughness=0.20, metallic=0.0, emission=(0.88, 0.93, 1.0), emission_strength=6.5
    )
    mats["moon_glass"] = make_simple_mat(
        "Mat_Moonlight_Glass", (0.45, 0.62, 0.85), roughness=0.22, metallic=0.0, emission=(0.35, 0.55, 0.85), emission_strength=2.8
    )
    mats["lamp_inner_white"] = make_simple_mat("Mat_Lamp_Reflector", (0.92, 0.88, 0.78), roughness=0.30, metallic=0.10)

    return mats


# ---------------------------------------------------------------------------
# BMesh Modeling Helpers (World-Space Box UV & Clean Grouping)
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
    """Add a box specified in glTF coordinates (cx,cy,cz) & dimensions (sx,sy,sz)."""
    cx, cy, cz = center_gltf
    sx, sy, sz = size_gltf
    # Convert glTF box dimensions (X, Y-up, Z-depth) to Blender (X, Y-depth, Z-up)
    loc_b = g2b(cx, cy, cz)
    # Euler conversion for simple rotations (rx around X, ry around glTF Y=Blender Z, rz around glTF Z=-Blender Y)
    rx, ry, rz = rot_euler_gltf
    m_rot = Euler((rx, -rz, ry), "XYZ").to_matrix().to_4x4()
    m = Matrix.Translation(loc_b) @ m_rot @ Matrix.Diagonal((sx, sz, sy, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    vset = set(ret["verts"])
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx


def bm_cyl(bm, center_gltf, r1, r2, height, axis="Y", segs=24, rot_euler_gltf=(0, 0, 0), mat_idx=0, cap=True):
    """Add a cylinder/cone in glTF coordinates. axis='Y' (vertical), 'X' (left-right), 'Z' (front-back)."""
    loc_b = g2b(*center_gltf)
    rx, ry, rz = rot_euler_gltf
    m_rot = Euler((rx, -rz, ry), "XYZ").to_matrix().to_4x4()
    if axis == "Y":
        m_ax = Matrix.Identity(4)  # Blender cylinder is already Z-up (= glTF Y-up)
    elif axis == "X":
        m_ax = Matrix.Rotation(math.pi / 2, 4, "Y")
    else:  # axis == "Z" (glTF Z = Blender -Y)
        m_ax = Matrix.Rotation(math.pi / 2, 4, "X")
    m = Matrix.Translation(loc_b) @ m_rot @ m_ax
    ret = bmesh.ops.create_cone(
        bm, cap_ends=cap, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=height, matrix=m
    )
    vset = set(ret["verts"])
    for f in bm.faces:
        if all(v in vset for v in f.verts):
            f.material_index = mat_idx


def bm_tube_gltf(bm, pts_gltf, radius, segs=12, mat_idx=0):
    """Sweep a circular hose/pipe/cord along a list of glTF (x,y,z) points."""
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

    # Concrete Slab Floor (exact top at y = 0.0!)
    bm = bmesh.new()
    bm_box(bm, (0.0, -0.04, 0.0), (7.0, 0.08, 6.6), mat_idx=0)
    uv_planar_top(bm, -3.5, 3.5, -3.3, 3.3)
    objs.append(finish_obj("garage_floor", bm, [mats["concrete_slab"]], uv_scale=0.35, smooth_angle=None, custom_uv=True))

    # Back CMU Cinderblock Wall (z = -3.15) + Lower Cinderblock Curb around side walls
    bm = bmesh.new()
    # Full back wall behind workbench (matching hero_garage.jpg!)
    bm_box(bm, (0.0, 1.50, -3.22), (6.95, 3.04, 0.14), mat_idx=0)
    # Left wall lower CMU dado (x = -3.40) + right wall lower CMU dado (x = +3.40)
    bm_box(bm, (-3.47, 0.60, 0.0), (0.14, 1.20, 6.50), mat_idx=0)
    bm_box(bm, (+3.47, 0.60, -1.55), (0.14, 1.20, 3.30), mat_idx=0)
    bm_box(bm, (+3.47, 0.60, +2.35), (0.14, 1.20, 1.75), mat_idx=0)
    # Front wall pillars flanking the roll-up garage door (z = +3.15, door opening X in [-2.55, +2.55], Y in [0, 2.28])
    bm_box(bm, (-3.00, 1.50, +3.22), (0.90, 3.04, 0.14), mat_idx=0)
    bm_box(bm, (+3.00, 1.50, +3.22), (0.90, 3.04, 0.14), mat_idx=0)
    bm_box(bm, (0.0, 2.66, +3.22), (5.20, 0.76, 0.14), mat_idx=0)
    objs.append(finish_obj("garage_cmu_walls", bm, [mats["cmu_wall"]], uv_scale=0.55, smooth_angle=30.0))

    # Upper Aged Drywall Walls with REAL cutouts for Left Window & Right House Door!
    bm = bmesh.new()
    # Left wall upper drywall around window (window opening: z in [-0.35, +1.25], y in [1.26, 2.04])
    bm_box(bm, (-3.47, 2.10, -1.775), (0.14, 1.84, 2.85), mat_idx=0)  # back of window
    bm_box(bm, (-3.47, 2.10, +2.225), (0.14, 1.84, 1.95), mat_idx=0)  # front of window
    bm_box(bm, (-3.47, 2.53, +0.45), (0.14, 0.98, 1.62), mat_idx=0)   # above window
    # Right wall upper drywall around house door (door opening: z in [+0.32, +1.28], y in [0.0, 2.14])
    bm_box(bm, (+3.47, 2.10, -1.44), (0.14, 1.84, 3.52), mat_idx=0)
    bm_box(bm, (+3.47, 2.10, +2.24), (0.14, 1.84, 1.92), mat_idx=0)
    bm_box(bm, (+3.47, 2.58, +0.80), (0.14, 0.88, 1.00), mat_idx=0)
    # Wood dado trim cap along side walls
    bm_box(bm, (-3.39, 1.21, 0.0), (0.04, 0.04, 6.40), mat_idx=1)
    bm_box(bm, (+3.39, 1.21, -1.45), (0.04, 0.04, 3.50), mat_idx=1)
    bm_box(bm, (+3.39, 1.21, +2.25), (0.04, 0.04, 1.90), mat_idx=1)
    # Exposed vertical structural wood studs along left corner for gritty garage framing
    for sz in (-2.9, -2.1, -1.3, 1.8, 2.7):
        bm_box(bm, (-3.37, 2.08, sz), (0.06, 1.72, 0.09), mat_idx=1)
    objs.append(finish_obj("garage_drywall", bm, [mats["drywall"], mats["timber"]], uv_scale=0.5, smooth_angle=30.0))

    # Left Garage Window (x = -3.35, y = 1.65, z = 0.45) — recessed wood frame + moonlight glass!
    bm = bmesh.new()
    # Outer frame & deep sill
    bm_box(bm, (-3.38, 1.26, 0.45), (0.18, 0.055, 1.68), mat_idx=0)  # bottom sill
    bm_box(bm, (-3.40, 2.04, 0.45), (0.14, 0.055, 1.68), mat_idx=0)  # top header
    bm_box(bm, (-3.40, 1.65, -0.36), (0.14, 0.80, 0.06), mat_idx=0)  # left jamb
    bm_box(bm, (-3.40, 1.65, +1.26), (0.14, 0.80, 0.06), mat_idx=0)  # right jamb
    bm_box(bm, (-3.41, 1.65, 0.45), (0.06, 0.76, 0.05), mat_idx=0)   # center vertical mullion
    bm_box(bm, (-3.41, 1.65, 0.45), (0.04, 0.035, 1.60), mat_idx=0)  # horizontal muntin
    # Frosted moonlight window glass pane (emissive cool evening glow!)
    bm_box(bm, (-3.44, 1.65, 0.45), (0.02, 0.74, 1.58), mat_idx=1)
    objs.append(finish_obj("garage_window", bm, [mats["timber"], mats["moon_glass"]], uv_scale=1.5, smooth_angle=30.0))

    # Exposed Timber Ceiling Rafters, Joists, Sheathing & Hanging Twin-Tube Shop Light
    bm = bmesh.new()
    # Roof sheathing deck above joists (y = 3.02)
    bm_box(bm, (0.0, 3.04, 0.0), (7.0, 0.06, 6.6), mat_idx=0)
    # Cross-ceiling structural joists spanning X every 0.65m at y = 2.86
    for jz in np.linspace(-3.0, 3.0, 10):
        bm_box(bm, (0.0, 2.86, float(jz)), (6.8, 0.16, 0.055), mat_idx=0)
    # Longitudinal purlins / girder beams running Z
    for gx in (-2.2, 0.0, 2.2):
        bm_box(bm, (gx, 2.95, 0.0), (0.09, 0.12, 6.4), mat_idx=0)
    objs.append(finish_obj("garage_rafters", bm, [mats["timber"]], uv_scale=0.8, smooth_angle=30.0))

    # Hanging Twin-Tube Industrial Shop Light Fixture (centered at x=0.0, y=2.55, z=-1.35)
    bm = bmesh.new()
    # Metal reflector hood
    bm_box(bm, (0.0, 2.60, -1.35), (1.32, 0.04, 0.24), mat_idx=0)
    bm_box(bm, (0.0, 2.55, -1.49), (1.32, 0.10, 0.015), rot_euler_gltf=(0.45, 0, 0), mat_idx=0)
    bm_box(bm, (0.0, 2.55, -1.21), (1.32, 0.10, 0.015), rot_euler_gltf=(-0.45, 0, 0), mat_idx=0)
    # Suspension steel chains up to rafters
    for cx in (-0.54, +0.54):
        bm_cyl(bm, (cx, 2.74, -1.35), 0.005, 0.005, 0.28, axis="Y", segs=8, mat_idx=0)
    # Twin glowing fluorescent tubes
    for tz in (-1.40, -1.30):
        bm_cyl(bm, (0.0, 2.54, tz), 0.016, 0.016, 1.24, axis="X", segs=16, mat_idx=1)
    objs.append(finish_obj("garage_shop_light", bm, [mats["galv_steel"], mats["tube_glow"]], uv_scale=2.0, smooth_angle=35.0))

    # Galvanized EMT Electrical Conduit + Junction Box + Duplex Outlet on Back Wall (hero_garage.jpg!)
    bm = bmesh.new()
    # Vertical conduit pipe on left side of pegboard (x = -0.94, z = -3.12)
    bm_cyl(bm, (-0.94, 2.16, -3.12), 0.012, 0.012, 1.72, axis="Y", segs=12, mat_idx=0)
    # Conduit straps
    for sy in (1.55, 2.15, 2.75):
        bm_box(bm, (-0.94, sy, -3.12), (0.045, 0.022, 0.028), mat_idx=0)
    # Metal junction box & duplex outlet at (-0.94, 1.26, -3.11)
    bm_box(bm, (-0.94, 1.26, -3.11), (0.085, 0.125, 0.055), mat_idx=0)
    # Horizontal conduit branch to wall phone / ceiling
    bm_cyl(bm, (0.25, 2.78, -3.12), 0.011, 0.011, 2.40, axis="X", segs=12, mat_idx=0)
    # Lamp power cord curving from the duplex outlet to the articulated lamp base!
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
    # 4 horizontal hinged sections
    for i in range(4):
        sy = 0.285 + i * 0.57
        bm_box(bm, (0.0, sy, 3.16), (5.08, 0.555, 0.048), mat_idx=0)
        # Horizontal galvanized reinforcement strut behind each panel
        bm_box(bm, (0.0, sy, 3.11), (5.04, 0.045, 0.045), mat_idx=1)
        if i < 3:
            # Raised colonial panel frames (4 across)
            for px in (-1.85, -0.62, +0.62, +1.85):
                bm_box(bm, (px, sy, 3.135), (1.02, 0.36, 0.018), mat_idx=0)
        else:
            # Top row: 4 frosted moonlight glass windows!
            for px in (-1.85, -0.62, +0.62, +1.85):
                bm_box(bm, (px, sy, 3.135), (1.02, 0.34, 0.024), mat_idx=2)
                bm_box(bm, (px, sy, 3.128), (1.06, 0.38, 0.014), mat_idx=1)
    # Galvanized steel vertical J-tracks + overhead curved horizontal tracks
    for tx in (-2.57, +2.57):
        bm_box(bm, (tx, 1.20, 3.06), (0.055, 2.40, 0.065), mat_idx=1)
        bm_box(bm, (tx, 2.42, 1.45), (0.055, 0.065, 3.20), mat_idx=1)
        # Track ceiling hanger brackets
        for hz in (0.1, 1.5, 2.7):
            bm_box(bm, (tx, 2.66, hz), (0.03, 0.44, 0.03), mat_idx=1)
    # Overhead torsion spring shaft & twin wound springs above door
    bm_cyl(bm, (0.0, 2.40, 3.08), 0.014, 0.014, 5.20, axis="X", segs=12, mat_idx=1)
    for sx in (-0.45, +0.45):
        bm_cyl(bm, (sx, 2.40, 3.08), 0.034, 0.034, 0.52, axis="X", segs=16, mat_idx=3)
    # Central chain-drive opener rail & motor box
    bm_box(bm, (0.0, 2.52, 1.35), (0.06, 0.04, 3.55), mat_idx=1)
    bm_box(bm, (0.0, 2.54, -0.45), (0.32, 0.20, 0.42), mat_idx=3)
    objs.append(finish_obj("garage_door", bm, [mats["door_white"], mats["galv_steel"], mats["moon_glass"], mats["dark_iron"]], uv_scale=0.8, smooth_angle=30.0))

    # Interactive Side House Exit Door (prop_house_door at x = +3.35, y = 0.0, z = +0.80)
    bm = bmesh.new()
    # Local origin at (3.35, 0.0, 0.80) so clicking/highlighting centers cleanly on door!
    # Concrete threshold step (y = 0..0.14)
    bm_box(bm, (-0.18, 0.07, 0.0), (0.42, 0.14, 1.12), mat_idx=3)
    # Wood door jamb & casing
    bm_box(bm, (0.0, 1.07, -0.49), (0.14, 2.14, 0.07), mat_idx=0)
    bm_box(bm, (0.0, 1.07, +0.49), (0.14, 2.14, 0.07), mat_idx=0)
    bm_box(bm, (0.0, 2.14, 0.0), (0.14, 0.08, 1.06), mat_idx=0)
    # Solid 6-panel wood door slab
    bm_box(bm, (0.03, 1.12, 0.0), (0.055, 1.98, 0.90), mat_idx=0)
    # 6 recessed panel trim moldings
    for py in (0.45, 1.08, 1.72):
        for pz in (-0.21, +0.21):
            bm_box(bm, (0.0, py, pz), (0.018, 0.44, 0.30), mat_idx=1)
    # Brass lever handle, rose plate & deadbolt
    bm_cyl(bm, (-0.01, 1.04, -0.34), 0.034, 0.034, 0.016, axis="X", segs=18, mat_idx=2)
    bm_cyl(bm, (-0.05, 1.04, -0.34), 0.012, 0.012, 0.07, axis="X", segs=12, mat_idx=2)
    bm_cyl(bm, (-0.075, 1.04, -0.28), 0.010, 0.010, 0.12, axis="Z", segs=12, mat_idx=2)
    bm_cyl(bm, (-0.01, 1.18, -0.34), 0.026, 0.026, 0.024, axis="X", segs=16, mat_idx=2)
    objs.append(finish_obj("prop_house_door", bm, [mats["wood_door"], mats["timber"], mats["brass"], mats["concrete_slab"]], loc_gltf=(3.35, 0.0, 0.80), uv_scale=1.2, smooth_angle=35.0))

    return objs


# ---------------------------------------------------------------------------
# 2. Hero Workbench Zone: Oak Bench, Assembly Mat, Lamp, Vise, Dyno, Ship Box, Tools, Pegboard, Phone
# ---------------------------------------------------------------------------
def build_workbench_zone(mats):
    objs = []

    # Scarred Oak Butcher-Block Workbench (center x=0.0, z=-2.55, exact top surface y=0.900!)
    bm = bmesh.new()
    # Thick laminated oak slab (y = 0.845..0.900 -> top EXACT 0.900!)
    bm_box(bm, (0.0, 0.8725, -2.55), (2.40, 0.055, 0.85), mat_idx=0)
    # Brushed steel front edge reinforcement angle trim (iconic detail in hero_garage.jpg!)
    bm_box(bm, (0.0, 0.8725, -2.122), (2.406, 0.058, 0.012), mat_idx=1)
    # Heavy welded steel legs (4 corners) + lower crossbars
    for lx in (-1.12, +1.12):
        for lz in (-2.91, -2.19):
            bm_box(bm, (lx, 0.422, lz), (0.068, 0.844, 0.068), mat_idx=2)
            bm_box(bm, (lx, 0.010, lz), (0.105, 0.020, 0.105), mat_idx=2)  # floor pad
        # Side brace bars
        bm_box(bm, (lx, 0.24, -2.55), (0.045, 0.045, 0.72), mat_idx=2)
        bm_box(bm, (lx, 0.80, -2.55), (0.045, 0.055, 0.72), mat_idx=2)
    # Front/back apron beams + lower shelf planks at y=0.25
    bm_box(bm, (0.0, 0.80, -2.19), (2.24, 0.065, 0.045), mat_idx=2)
    bm_box(bm, (0.0, 0.80, -2.91), (2.24, 0.065, 0.045), mat_idx=2)
    bm_box(bm, (0.0, 0.25, -2.55), (2.20, 0.032, 0.72), mat_idx=3)
    # Under-bench red metal toolbox & wooden crate on lower shelf
    bm_box(bm, (-0.55, 0.37, -2.48), (0.48, 0.21, 0.24), mat_idx=4)
    bm_cyl(bm, (-0.55, 0.49, -2.48), 0.008, 0.008, 0.18, axis="X", segs=10, mat_idx=1)
    bm_box(bm, (+0.48, 0.39, -2.52), (0.44, 0.25, 0.34), mat_idx=3)
    objs.append(finish_obj("workbench", bm, [mats["oak_bench"], mats["galv_steel"], mats["dark_iron"], mats["timber"], mats["tool_red"]], uv_scale=0.85, smooth_angle=32.0))

    # Black Magnetic Assembly Mat (center x=0.0, y=0.900..0.904 -> top exact y=0.904, z=-2.48)
    bm = bmesh.new()
    bm_box(bm, (0.0, 0.902, -2.48), (0.86, 0.004, 0.50), mat_idx=0)
    # Raised perimeter retention lip so small fasteners never roll off
    bm_box(bm, (0.0, 0.905, -2.726), (0.86, 0.004, 0.008), mat_idx=0)
    bm_box(bm, (0.0, 0.905, -2.234), (0.86, 0.004, 0.008), mat_idx=0)
    bm_box(bm, (-0.426, 0.905, -2.48), (0.008, 0.004, 0.50), mat_idx=0)
    bm_box(bm, (+0.426, 0.905, -2.48), (0.008, 0.004, 0.50), mat_idx=0)
    uv_planar_top(bm, -0.43, 0.43, 2.23, 2.73)
    objs.append(finish_obj("assembly_mat", bm, [mats["assembly_mat"]], smooth_angle=35.0, custom_uv=True))

    # Interactive Articulated Green-Enamel & Brass Industrial Shop Lamp (prop_lamp at -0.62, 0.90, -2.65)
    bm = bmesh.new()
    # Heavy stepped cast base
    bm_cyl(bm, (0.0, 0.014, 0.0), 0.098, 0.090, 0.028, axis="Y", segs=32, mat_idx=0)
    bm_cyl(bm, (0.0, 0.036, 0.0), 0.044, 0.026, 0.020, axis="Y", segs=24, mat_idx=0)
    bm_cyl(bm, (0.0, 0.058, 0.0), 0.015, 0.015, 0.036, axis="Y", segs=16, mat_idx=1)
    # Lower parallel scissor arm reaching up & left-back to elbow (-0.10, 0.38, -0.05)
    for off in (-0.014, +0.014):
        bm_tube_gltf(bm, [(off, 0.068, 0.0), (-0.10 + off, 0.38, -0.05)], 0.0068, segs=10, mat_idx=0)
    bm_cyl(bm, (-0.10, 0.38, -0.05), 0.018, 0.018, 0.044, axis="Z", segs=16, mat_idx=1)
    bm_tube_gltf(bm, [(-0.02, 0.14, 0.01), (-0.09, 0.34, -0.03)], 0.0052, segs=8, mat_idx=2)
    # Upper arm reaching forward-right over assembly mat to wrist (+0.16, 0.59, +0.09)
    for off in (-0.012, +0.012):
        bm_tube_gltf(bm, [(-0.10, 0.38 + off, -0.05), (0.16, 0.59 + off, 0.09)], 0.0064, segs=10, mat_idx=0)
    bm_cyl(bm, (0.16, 0.59, 0.09), 0.016, 0.016, 0.038, axis="Z", segs=16, mat_idx=1)

    # Cleanly aligned Lamp Head Assembly (built in local head Z-down frame, then transformed as ONE rigid piece -> ZERO clipping!)
    head_bm = bmesh.new()
    # Profile revolved around local Z (0 = top cap, negative Z = toward mouth of shade)
    def _revolve_z(tbm, prof, segs=36, midx=0):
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
    # Outer green enamel vented cap + spun cone bell + rolled bottom rim
    _revolve_z(head_bm, [
        (+0.058, 0.001), (+0.058, 0.030), (+0.050, 0.034), (+0.008, 0.038),
        (-0.006, 0.056), (-0.045, 0.088), (-0.095, 0.114), (-0.125, 0.122),
        (-0.130, 0.120), (-0.126, 0.115),
    ], segs=36, midx=0)
    # Inner white enamel reflector cone cleanly nested inside!
    _revolve_z(head_bm, [
        (-0.125, 0.115), (-0.092, 0.108), (-0.042, 0.082), (-0.004, 0.048), (+0.004, 0.024),
    ], segs=36, midx=3)
    # Brass socket collar + glowing Edison filament bulb cleanly centered inside shade!
    _revolve_z(head_bm, [(+0.002, 0.018), (-0.025, 0.018)], segs=20, midx=1)
    ret_b = bmesh.ops.create_uvsphere(head_bm, u_segments=20, v_segments=14, radius=0.034, matrix=Matrix.Translation((0.0, 0.0, -0.062)))
    for f in head_bm.faces:
        if all(v in set(ret_b["verts"]) for v in f.verts):
            f.material_index = 4
    # Transform head_bm onto wrist joint (+0.16, 0.59, +0.09 in glTF) aimed toward ThermoLock-82!
    wrist_b = g2b(0.18, 0.58, 0.10)
    aim_b = (g2b(0.58, 0.04, 0.18) - wrist_b).normalized()  # point down & right toward mat center
    q_head = aim_b.to_track_quat("-Z", "Y").to_matrix().to_4x4()
    bmesh.ops.transform(head_bm, matrix=Matrix.Translation(wrist_b) @ q_head, verts=head_bm.verts)
    # Copy head_bm into bm
    me_tmp = bpy.data.meshes.new("_tmp_lamp_head")
    head_bm.to_mesh(me_tmp)
    head_bm.free()
    bm.from_mesh(me_tmp)
    bpy.data.meshes.remove(me_tmp)
    objs.append(finish_obj("prop_lamp", bm, [mats["lamp_green"], mats["brass"], mats["chrome"], mats["lamp_inner_white"], mats["bulb_glow"]], loc_gltf=(-0.62, 0.90, -2.65), uv_scale=3.0, smooth_angle=42.0))

    # Sculpted Mounted Cast-Iron Bench Vise (-1.08, 0.90, -2.20)
    bm = bmesh.new()
    bm_cyl(bm, (-1.08, 0.912, -2.20), 0.086, 0.092, 0.024, axis="Y", segs=28, mat_idx=0)  # swivel base
    for bx_off in (-0.068, +0.068):
        bm_cyl(bm, (-1.08 + bx_off, 0.928, -2.20), 0.011, 0.011, 0.014, axis="Y", segs=6, mat_idx=1)  # mounting hex bolts
    bm_cyl(bm, (-1.08, 0.955, -2.23), 0.056, 0.052, 0.125, axis="Z", segs=20, mat_idx=0)  # rounded main body barrel
    bm_box(bm, (-1.08, 0.985, -2.255), (0.095, 0.055, 0.075), mat_idx=0)  # rear anvil horn
    bm_box(bm, (-1.08, 1.015, -2.255), (0.072, 0.008, 0.055), mat_idx=1)  # machined steel anvil pad
    bm_box(bm, (-1.08, 0.995, -2.185), (0.115, 0.085, 0.048), mat_idx=0)  # fixed jaw tower
    bm_box(bm, (-1.08, 0.995, -2.115), (0.115, 0.085, 0.042), mat_idx=0)  # sliding front jaw
    bm_box(bm, (-1.08, 0.942, -2.16), (0.052, 0.042, 0.145), mat_idx=2)   # square slide beam
    bm_box(bm, (-1.08, 1.022, -2.159), (0.118, 0.028, 0.010), mat_idx=1)  # serrated jaw insert 1
    bm_box(bm, (-1.08, 1.022, -2.138), (0.118, 0.028, 0.010), mat_idx=1)  # serrated jaw insert 2
    bm_cyl(bm, (-1.08, 0.955, -2.065), 0.016, 0.016, 0.065, axis="Z", segs=16, mat_idx=1)  # lead screw collar
    bm_cyl(bm, (-1.08, 0.955, -2.042), 0.006, 0.006, 0.22, axis="X", segs=12, mat_idx=1)  # chrome T-bar handle
    for hx in (-1.19, -0.97):
        bm_cyl(bm, (hx, 0.955, -2.042), 0.012, 0.012, 0.016, axis="X", segs=12, mat_idx=1)
    objs.append(finish_obj("bench_vise", bm, [mats["vise_blue"], mats["chrome"], mats["dark_iron"]], uv_scale=4.0, smooth_angle=38.0))

    # Interactive Benchtop Thermal-Flow Dyno Test Rig (prop_dyno_rig at -0.78, 0.90, -2.35)
    # Matching dyno_and_shipping.jpg: acrylic sight tube, brass manifold, braided hoses, ball valves, dial gauge!
    bm = bmesh.new()
    # Aluminum mounting baseplate
    bm_box(bm, (0.0, 0.008, 0.0), (0.24, 0.016, 0.15), mat_idx=1)
    # Machined brass dual-chamber manifold block
    bm_box(bm, (-0.04, 0.052, 0.0), (0.105, 0.072, 0.085), mat_idx=0)
    bm_box(bm, (+0.05, 0.044, 0.0), (0.075, 0.056, 0.072), mat_idx=0)
    # Vertical Clear Acrylic Coolant Reservoir Tube + brass bottom/top end caps
    bm_cyl(bm, (-0.04, 0.095, 0.0), 0.036, 0.036, 0.018, axis="Y", segs=28, mat_idx=0)
    bm_cyl(bm, (-0.04, 0.225, 0.0), 0.032, 0.032, 0.245, axis="Y", segs=32, mat_idx=2)
    bm_cyl(bm, (-0.04, 0.352, 0.0), 0.036, 0.036, 0.022, axis="Y", segs=28, mat_idx=0)
    bm_cyl(bm, (-0.04, 0.376, 0.0), 0.014, 0.014, 0.032, axis="Y", segs=6, mat_idx=0)  # top hex elbow
    # Internal vertical standpipe inside clear acrylic tube
    bm_cyl(bm, (-0.04, 0.18, 0.0), 0.009, 0.009, 0.16, axis="Y", segs=16, mat_idx=1)
    # Brass ball valves (left & right ports) with lever handles
    for vx in (-0.115, +0.115):
        bm_cyl(bm, (vx, 0.045, 0.0), 0.016, 0.016, 0.048, axis="X", segs=12, mat_idx=0)
        bm_cyl(bm, (vx, 0.068, 0.0), 0.006, 0.006, 0.022, axis="Y", segs=8, mat_idx=1)
        bm_box(bm, (vx, 0.082, 0.018), (0.010, 0.005, 0.048), mat_idx=1)
    # Braided stainless steel flexible hoses curling out of top & front manifold
    bm_tube_gltf(bm, [(-0.04, 0.39, 0.0), (-0.09, 0.40, -0.02), (-0.15, 0.30, -0.04), (-0.17, 0.12, -0.03), (-0.14, 0.02, 0.05), (-0.06, 0.045, 0.065)], 0.0085, segs=10, mat_idx=1)
    bm_tube_gltf(bm, [(+0.05, 0.044, 0.04), (+0.07, 0.02, 0.11), (+0.02, 0.012, 0.14), (-0.08, 0.012, 0.12)], 0.008, segs=10, mat_idx=3)
    # Large Brass-Bezel Analog Pressure / Thermal-Flow Dial Gauge (centered at local +0.05, 0.165, 0.02)
    bm_cyl(bm, (+0.05, 0.092, 0.01), 0.011, 0.011, 0.045, axis="Y", segs=6, mat_idx=0)  # brass stem
    bm_cyl(bm, (+0.05, 0.165, 0.01), 0.058, 0.058, 0.034, axis="Z", segs=36, mat_idx=0)  # brass case
    # Gauge dial face disc (with custom planar UV so green Eureka zone maps cleanly!)
    dial_bm = bmesh.new()
    bm_cyl(dial_bm, (+0.05, 0.165, 0.028), 0.052, 0.052, 0.003, axis="Z", segs=36, mat_idx=4)
    uv_l = dial_bm.loops.layers.uv.verify()
    for f in dial_bm.faces:
        for lp in f.loops:
            v = lp.vert.co  # Blender space: x=gx, z=gy
            u = (v.x - 0.05) / 0.104 + 0.5
            w = (v.z - 0.165) / 0.104 + 0.5
            lp[uv_l].uv = (u, w)
    # Merge dial_bm into bm via separate object so UVs stay pristine!
    objs.append(finish_obj("prop_dyno_rig", bm, [mats["brass"], mats["chrome"], mats["acrylic_clear"], mats["rubber_black"], mats["dyno_dial"]], loc_gltf=(-0.78, 0.90, -2.35), uv_scale=4.0, smooth_angle=35.0))
    dial_obj = finish_obj("prop_dyno_dial", dial_bm, [mats["brass"], mats["chrome"], mats["acrylic_clear"], mats["rubber_black"], mats["dyno_dial"]], loc_gltf=(-0.78, 0.90, -2.35), smooth_angle=None, custom_uv=True)
    dial_obj.parent = objs[-1]
    dial_obj.location = (0, 0, 0)
    objs.append(dial_obj)

    # Separate Animated Dyno Gauge Needle (prop_dyno_needle — centered on exact dial pivot!)
    # Three.js sweeps prop_dyno_needle.rotation.z from +1.6 rad (cold/zero) to 0.0 rad (top center GREEN EUREKA ZONE!)
    bm = bmesh.new()
    bm_cyl(bm, (0.0, 0.0, 0.003), 0.0065, 0.0065, 0.006, axis="Z", segs=16, mat_idx=0)  # center pin
    bm_box(bm, (0.0, 0.018, 0.004), (0.0032, 0.042, 0.002), mat_idx=1)  # red pointer pointing UP into green zone!
    objs.append(finish_obj("prop_dyno_needle", bm, [mats["dark_iron"], mats["needle_red"]], loc_gltf=(-0.73, 1.065, -2.32), uv_scale=10.0, smooth_angle=35.0))

    # Interactive Corrugated Foam-Lined Shipping Box (prop_ship_box + separate hinged prop_ship_lid at 0.88, 0.90, -2.42)
    bm = bmesh.new()
    # Outer cardboard walls (0.30m W x 0.125m H x 0.22m D, local y=0..0.125)
    t = 0.007
    bm_box(bm, (0.0, 0.004, 0.0), (0.30, 0.008, 0.22), mat_idx=0)       # bottom
    bm_box(bm, (0.0, 0.0625, +0.1065), (0.30, 0.125, t), mat_idx=0)     # front wall
    bm_box(bm, (0.0, 0.0625, -0.1065), (0.30, 0.125, t), mat_idx=0)     # back wall
    bm_box(bm, (-0.1465, 0.0625, 0.0), (t, 0.125, 0.22), mat_idx=0)     # left wall
    bm_box(bm, (+0.1465, 0.0625, 0.0), (t, 0.125, 0.22), mat_idx=0)     # right wall
    # Recessed charcoal die-cut foam cradle inside box (with central cavity for ThermoLock-82!)
    bm_box(bm, (0.0, 0.022, 0.0), (0.282, 0.028, 0.202), mat_idx=1)      # lower foam pad
    bm_box(bm, (0.0, 0.068, -0.078), (0.282, 0.064, 0.046), mat_idx=1)   # back foam cushion
    bm_box(bm, (0.0, 0.068, +0.078), (0.282, 0.064, 0.046), mat_idx=1)   # front foam cushion
    bm_box(bm, (-0.118, 0.068, 0.0), (0.046, 0.064, 0.110), mat_idx=1)   # left foam cushion
    bm_box(bm, (+0.118, 0.068, 0.0), (0.046, 0.064, 0.110), mat_idx=1)   # right foam cushion
    objs.append(finish_obj("prop_ship_box", bm, [mats["cardboard"], mats["foam_charcoal"]], loc_gltf=(0.88, 0.90, -2.42), uv_scale=3.0, smooth_angle=30.0))

    # Hinged Corrugated Lid (prop_ship_lid: origin right on the back top crease so rotating X closes it!)
    bm = bmesh.new()
    # Built angled open ~105 deg backward/upward (matching dyno_and_shipping.jpg!)
    lid_ang = math.radians(-105.0)
    bm_box(bm, (0.0, 0.112, -0.028), (0.30, 0.22, 0.008), rot_euler_gltf=(-0.24, 0, 0), mat_idx=0)
    bm_box(bm, (0.0, 0.232, +0.012), (0.30, 0.036, 0.055), rot_euler_gltf=(0.15, 0, 0), mat_idx=0)  # tuck flap
    objs.append(finish_obj("prop_ship_lid", bm, [mats["cardboard"]], loc_gltf=(0.88, 1.025, -2.53), uv_scale=3.0, smooth_angle=30.0))

    # Benchtop Precision Tools, Blueprint Sheets, Shop Rags & Akro Bins (hero_garage.jpg!)
    bm = bmesh.new()
    # Digital Vernier Calipers at (0.49, 0.904, -2.30)
    bm_box(bm, (0.49, 0.905, -2.30), (0.22, 0.004, 0.016), rot_euler_gltf=(0, 0.42, 0), mat_idx=0)
    bm_box(bm, (0.41, 0.905, -2.26), (0.014, 0.004, 0.055), rot_euler_gltf=(0, 0.42, 0), mat_idx=0)  # fixed jaw
    bm_box(bm, (0.46, 0.905, -2.28), (0.014, 0.004, 0.055), rot_euler_gltf=(0, 0.42, 0), mat_idx=0)  # slider jaw
    bm_box(bm, (0.48, 0.909, -2.29), (0.058, 0.009, 0.032), rot_euler_gltf=(0, 0.42, 0), mat_idx=1)  # digital LCD box
    # Chrome Click Torque Wrench at (0.62, 0.912, -2.28)
    bm_cyl(bm, (0.62, 0.912, -2.28), 0.010, 0.010, 0.30, axis="X", segs=16, rot_euler_gltf=(0, -0.48, 0), mat_idx=0)
    bm_cyl(bm, (0.49, 0.914, -2.35), 0.018, 0.018, 0.018, axis="Y", segs=18, mat_idx=0)  # ratchet head
    bm_cyl(bm, (0.72, 0.912, -2.22), 0.013, 0.013, 0.11, axis="X", segs=16, rot_euler_gltf=(0, -0.48, 0), mat_idx=1)  # black knurled handle
    # Chrome Socket Rail + loose sockets
    bm_box(bm, (0.55, 0.904, -2.46), (0.18, 0.006, 0.022), rot_euler_gltf=(0, 0.12, 0), mat_idx=0)
    for k in range(6):
        bm_cyl(bm, (0.48 + k * 0.026, 0.919, -2.46 - k * 0.003), 0.009 + k * 0.0008, 0.009 + k * 0.0008, 0.028, axis="Y", segs=14, mat_idx=0)
    # L-shaped Hex Allen Key near front right
    bm_tube_gltf(bm, [(0.42, 0.904, -2.18), (0.50, 0.904, -2.20), (0.51, 0.904, -2.23)], 0.003, segs=6, mat_idx=2)
    # Sculpted Rumpled Canvas Shop Rags (organic multi-fold draped cloth — NOT flat bricks!)
    def _add_crumpled_rag(tbm, cx, cz, rx, rz, seed, midx=3):
        nx, nz = 12, 10
        verts_grid = []
        for iz in range(nz):
            row = []
            v_z = (iz / (nz - 1) - 0.5) * 2.0
            for ix in range(nx):
                v_x = (ix / (nx - 1) - 0.5) * 2.0
                # Organic irregular edge contour + pinched cloth folds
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

    # Hollow Open-Mouth Red & Blue Akro Parts Bins along rear of bench (with loose steel fasteners inside!)
    for bx, midx in ((-0.46, 4), (-0.31, 5)):
        # Bottom, back, left & right thin bin walls + low scooped front lip!
        bm_box(bm, (bx, 0.904, -2.84), (0.125, 0.008, 0.165), mat_idx=midx)        # floor
        bm_box(bm, (bx, 0.946, -2.92), (0.125, 0.088, 0.007), mat_idx=midx)        # back wall
        bm_box(bm, (bx - 0.059, 0.946, -2.84), (0.007, 0.088, 0.165), mat_idx=midx)  # left wall
        bm_box(bm, (bx + 0.059, 0.946, -2.84), (0.007, 0.088, 0.165), mat_idx=midx)  # right wall
        bm_box(bm, (bx, 0.922, -2.76), (0.125, 0.040, 0.007), mat_idx=midx)        # scooped front mouth lip
        # Loose bolts & nuts glinting inside each open Akro bin
        for fx_off, fz_off in ((-0.025, -0.02), (0.015, 0.01), (0.0, -0.04), (0.03, -0.03), (-0.018, 0.025)):
            bm_cyl(bm, (bx + fx_off, 0.916, -2.84 + fz_off), 0.007, 0.007, 0.022, axis="X", segs=6, rot_euler_gltf=(0.2, fx_off * 40, 0.1), mat_idx=0)
    objs.append(finish_obj("bench_tools", bm, [mats["chrome"], mats["rubber_black"], mats["dark_iron"], mats["rag_cloth"], mats["tool_red"], mats["akro_blue"]], uv_scale=4.0, smooth_angle=35.0))

    # Hand-Drawn Mechanical Blueprint Sheets fanned on right workbench!
    bp_bm = bmesh.new()
    for rot_deg, dy, ox, oz in ((8.0, 0.001, 0.68, -2.25), (-14.0, 0.003, 0.71, -2.22)):
        m = Matrix.Translation(g2b(ox, 0.900 + dy, oz)) @ Matrix.Rotation(math.radians(rot_deg), 4, "Z") @ Matrix.Diagonal((0.24, 0.18, 0.001, 1.0))
        ret = bmesh.ops.create_cube(bp_bm, size=1.0, matrix=m)
        uv_l = bp_bm.loops.layers.uv.verify()
        for f in bp_bm.faces:
            if all(v in set(ret["verts"]) for v in f.verts):
                f.material_index = 0
                for lp in f.loops:
                    inv = m.inverted() @ lp.vert.co
                    lp[uv_l].uv = (inv.x + 0.5, inv.y + 0.5)
    objs.append(finish_obj("bench_blueprints", bp_bm, [mats["blueprint_paper"]], smooth_angle=None, custom_uv=True))

    # Perforated Metal Pegboard (0.0, 1.62, -3.10, width 1.65m x height 0.85m) + Full 3D Tool Array!
    peg_bm = bmesh.new()
    bm_box(peg_bm, (0.0, 1.62, -3.11), (1.65, 0.85, 0.018), mat_idx=0)
    uv_l = peg_bm.loops.layers.uv.verify()
    for f in peg_bm.faces:
        for lp in f.loops:
            v = lp.vert.co
            lp[uv_l].uv = ((v.x + 0.825) / 1.65, (v.z - 1.195) / 0.85)
    objs.append(finish_obj("pegboard_panel", peg_bm, [mats["pegboard"]], smooth_angle=30.0, custom_uv=True))

    # 3D Pegboard Tools: 11 graduated combination wrenches, 3 pliers, 6 screwdrivers + hooks!
    bm = bmesh.new()
    # Frame border trim around pegboard
    bm_box(bm, (0.0, 2.045, -3.10), (1.67, 0.024, 0.032), mat_idx=1)
    bm_box(bm, (0.0, 1.195, -3.10), (1.67, 0.024, 0.032), mat_idx=1)
    bm_box(bm, (-0.825, 1.62, -3.10), (0.024, 0.87, 0.032), mat_idx=1)
    bm_box(bm, (+0.825, 1.62, -3.10), (0.024, 0.87, 0.032), mat_idx=1)
    # Upper row: 11 graduated chrome combination wrenches with REAL open-end U-jaws & pierced box-end rings!
    for i in range(11):
        wx = -0.68 + i * 0.136
        sz_f = 0.72 + 0.45 * (abs(i - 5) / 5.0)
        wlen = 0.24 * sz_f
        wy_top = 1.93
        # Steel peg hook
        bm_cyl(bm, (wx, wy_top, -3.08), 0.004, 0.004, 0.04, axis="Z", segs=6, mat_idx=1)
        # Tapered forged wrench shank
        bm_box(bm, (wx, wy_top - wlen * 0.5, -3.07), (0.013 * sz_f, wlen * 0.88, 0.006), mat_idx=0)
        # Top pierced box-end ring (true open ring swept around hook!)
        r_box = 0.015 * sz_f
        ring_pts = [(wx + r_box * math.cos(2 * math.pi * k / 12), wy_top + r_box * math.sin(2 * math.pi * k / 12), -3.07) for k in range(13)]
        bm_tube_gltf(bm, ring_pts, 0.0045 * sz_f, segs=6, mat_idx=0)
        # Bottom authentic open-end C-jaw (angled twin prongs!)
        jy = wy_top - wlen
        bm_box(bm, (wx, jy + 0.006 * sz_f, -3.07), (0.028 * sz_f, 0.014 * sz_f, 0.007), mat_idx=0)
        bm_box(bm, (wx - 0.013 * sz_f, jy - 0.009 * sz_f, -3.07), (0.009 * sz_f, 0.022 * sz_f, 0.007), rot_euler_gltf=(0, 0, -0.18), mat_idx=0)
        bm_box(bm, (wx + 0.013 * sz_f, jy - 0.009 * sz_f, -3.07), (0.009 * sz_f, 0.022 * sz_f, 0.007), rot_euler_gltf=(0, 0, +0.18), mat_idx=0)
    # Lower left: 3 hanging pliers (slip-joint, needle-nose, channel-lock) with dipped grips
    for idx_p, px in enumerate((-0.56, -0.38, -0.20)):
        bm_cyl(bm, (px, 1.50, -3.075), 0.010, 0.010, 0.012, axis="Z", segs=12, mat_idx=1)
        # Twin jaws up
        bm_box(bm, (px - 0.008, 1.545, -3.075), (0.010, 0.07, 0.009), rot_euler_gltf=(0, 0, -0.10), mat_idx=0)
        bm_box(bm, (px + 0.008, 1.545, -3.075), (0.010, 0.07, 0.009), rot_euler_gltf=(0, 0, +0.10), mat_idx=0)
        # Twin dipped handles down
        hmat = 2 if idx_p != 1 else 3
        bm_box(bm, (px - 0.016, 1.41, -3.075), (0.012, 0.13, 0.012), rot_euler_gltf=(0, 0, +0.14), mat_idx=hmat)
        bm_box(bm, (px + 0.016, 1.41, -3.075), (0.012, 0.13, 0.012), rot_euler_gltf=(0, 0, -0.14), mat_idx=hmat)
    # Lower right: 6 graduated screwdrivers in rack bar
    bm_box(bm, (0.36, 1.48, -3.075), (0.58, 0.014, 0.032), mat_idx=1)
    for k in range(6):
        sx = 0.12 + k * 0.096
        h_col = 2 if k % 2 == 0 else 3
        bm_cyl(bm, (sx, 1.54, -3.07), 0.014, 0.012, 0.105, axis="Y", segs=12, mat_idx=h_col)  # handle
        bm_cyl(bm, (sx, 1.40, -3.07), 0.0035, 0.0035, 0.16 + 0.015 * k, axis="Y", segs=8, mat_idx=0)  # chrome shaft
    objs.append(finish_obj("pegboard_tools", bm, [mats["chrome"], mats["dark_iron"], mats["tool_red"], mats["rubber_black"]], uv_scale=4.0, smooth_angle=35.0))

    # Interactive Classic Cream Wall-Mounted Garage Telephone (prop_phone + separate prop_phone_handset at 1.48, 1.56, -3.10)
    bm = bmesh.new()
    # Sculpted vintage cream wall housing body
    bm_box(bm, (0.0, 0.0, 0.035), (0.175, 0.235, 0.070), mat_idx=0)
    bm_box(bm, (0.0, -0.01, 0.072), (0.155, 0.210, 0.026), mat_idx=0)
    # Dark recessed push-button keypad faceplate (right side of wall phone, matching hero_garage.jpg!)
    bm_box(bm, (+0.032, -0.02, 0.088), (0.082, 0.115, 0.008), mat_idx=1)
    # 12 individual dark push buttons (4 rows x 3 cols)
    for r in range(4):
        for c in range(3):
            bm_box(bm, (+0.009 + c * 0.023, +0.015 - r * 0.024, 0.094), (0.016, 0.016, 0.008), mat_idx=2)
    # Chrome hook switch cradle forks (left side where handset hangs)
    bm_box(bm, (-0.048, +0.068, 0.095), (0.038, 0.016, 0.038), mat_idx=3)
    bm_box(bm, (-0.048, -0.065, 0.095), (0.038, 0.016, 0.038), mat_idx=3)
    # Coiled black handset cord hanging gracefully below phone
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

    # Separate Removable Phone Handset (prop_phone_handset — rests on hook cradle, vibrates/lifts when ringing!)
    bm = bmesh.new()
    bm_box(bm, (0.0, 0.0, 0.0), (0.036, 0.155, 0.026), mat_idx=0)  # grip handle
    bm_cyl(bm, (0.0, +0.088, -0.014), 0.034, 0.028, 0.042, axis="Z", segs=20, mat_idx=0)  # earpiece cup
    bm_cyl(bm, (0.0, -0.088, -0.014), 0.034, 0.028, 0.042, axis="Z", segs=20, mat_idx=0)  # mouthpiece cup
    objs.append(finish_obj("prop_phone_handset", bm, [mats["phone_cream"]], loc_gltf=(1.432, 1.56, -2.978), uv_scale=4.0, smooth_angle=40.0))

    return objs


# ---------------------------------------------------------------------------
# 3. Parked Commuter Sedan with Propped-Open Hood & Detailed Cooling Engine Bay (prop_car)
# ---------------------------------------------------------------------------
def build_parked_car(mats):
    """
    Sculpted late-90s/2000s 4-door commuter sedan at (-1.85, 0.0, 0.35), angled toward the workbench
    with beveled fenders, 5-spoke alloy wheels + brake rotors, crowned propped-open hood & detailed engine bay!
    Built in local car space: front = -Z, rear = +Z, wheels touch exact y = 0.0!
    """
    bm = bmesh.new()
    # Material indices:
    # 0=car_paint, 1=rubber_black, 2=chrome, 3=car_glass, 4=headlight_glass,
    # 5=taillight_red, 6=dark_iron, 7=brass, 8=tool_red, 9=oil_yellow (amber turn signals)

    def _add_beveled_box(tbm, center_gltf, size_gltf, rot_euler_gltf=(0, 0, 0), bevel_w=0.035, segs=2, mat_idx=0):
        cx, cy, cz = center_gltf
        sx, sy, sz = size_gltf
        loc_b = g2b(cx, cy, cz)
        rx, ry, rz = rot_euler_gltf
        m_rot = Euler((rx, -rz, ry), "XYZ").to_matrix().to_4x4()
        m = Matrix.Translation(loc_b) @ m_rot @ Matrix.Diagonal((sx, sz, sy, 1.0))
        ret = bmesh.ops.create_cube(tbm, size=1.0, matrix=m)
        verts = ret["verts"]
        vset = set(verts)
        edges = [e for e in tbm.edges if e.verts[0] in vset and e.verts[1] in vset]
        if bevel_w > 0:
            res = bmesh.ops.bevel(tbm, geom=edges, offset=bevel_w, segments=segs, affect="EDGES", clamp_overlap=True)
            for f in res["faces"]:
                f.material_index = mat_idx
        for f in tbm.faces:
            if all(v in vset for v in f.verts):
                f.material_index = mat_idx

    # 4 Sculpted Wheels: Rounded Tire Profile + Recessed 5-Spoke Alloy Rim + Brake Rotor & Red Caliper!
    wheel_coords = [(-0.78, 0.31, -1.28), (+0.78, 0.31, -1.28), (-0.78, 0.31, +1.22), (+0.78, 0.31, +1.22)]
    for wx, wy, wz in wheel_coords:
        side = 1.0 if wx > 0 else -1.0
        # Rounded rubber tire via beveled cylinder (outer tread + sidewall shoulders)
        bm_cyl(bm, (wx, wy, wz), 0.312, 0.312, 0.165, axis="X", segs=32, mat_idx=1)
        bm_cyl(bm, (wx + side * 0.095, wy, wz), 0.312, 0.275, 0.032, axis="X", segs=32, mat_idx=1)
        bm_cyl(bm, (wx - side * 0.095, wy, wz), 0.275, 0.312, 0.032, axis="X", segs=32, mat_idx=1)
        # Outer alloy rim lip ring
        r_lip = 0.205
        lip_pts = [(wx + side * 0.108, wy + r_lip * math.cos(2 * math.pi * k / 24), wz + r_lip * math.sin(2 * math.pi * k / 24)) for k in range(25)]
        bm_tube_gltf(bm, lip_pts, 0.014, segs=8, mat_idx=2)
        # Dark recessed inner wheel barrel + steel brake rotor disc behind spokes
        bm_cyl(bm, (wx + side * 0.04, wy, wz), 0.195, 0.195, 0.12, axis="X", segs=24, mat_idx=6)
        bm_cyl(bm, (wx + side * 0.065, wy, wz), 0.145, 0.145, 0.018, axis="X", segs=24, mat_idx=2)
        # Red brake caliper
        bm_box(bm, (wx + side * 0.072, wy + 0.02, wz + 0.11), (0.038, 0.095, 0.055), mat_idx=8)
        # 5 sculptural alloy spokes radiating from center lug hub!
        bm_cyl(bm, (wx + side * 0.092, wy, wz), 0.052, 0.048, 0.034, axis="X", segs=18, mat_idx=2)
        for sp in range(5):
            ang = 2.0 * math.pi * sp / 5.0
            sy = wy + 0.12 * math.cos(ang)
            sz = wz + 0.12 * math.sin(ang)
            bm_box(bm, (wx + side * 0.098, sy, sz), (0.018, 0.155, 0.034), rot_euler_gltf=(ang, 0, 0), mat_idx=2)

    # Lower Chassis / Rocker Panels & Undercarriage
    bm_box(bm, (0.0, 0.38, 0.0), (1.58, 0.28, 3.92), mat_idx=6)
    # Contoured Wraparound Front & Rear Molded Bumpers (beveled, late-90s sedan!)
    _add_beveled_box(bm, (0.0, 0.37, -2.01), (1.72, 0.22, 0.24), bevel_w=0.045, segs=3, mat_idx=1)
    _add_beveled_box(bm, (0.0, 0.39, +2.01), (1.72, 0.24, 0.22), bevel_w=0.045, segs=3, mat_idx=1)
    # Front Lower Air Dam & License Plate
    bm_box(bm, (0.0, 0.25, -2.06), (1.42, 0.06, 0.08), mat_idx=6)
    bm_box(bm, (0.0, 0.36, -2.135), (0.31, 0.15, 0.012), mat_idx=4)

    # Beveled Sculpted Front Fenders (flanking open engine bay cavity!) + Wheel Arch Lip Flares
    _add_beveled_box(bm, (-0.75, 0.65, -1.35), (0.24, 0.42, 1.32), bevel_w=0.04, segs=3, mat_idx=0)
    _add_beveled_box(bm, (+0.75, 0.65, -1.35), (0.24, 0.42, 1.32), bevel_w=0.04, segs=3, mat_idx=0)
    for wx, wy, wz in wheel_coords:
        side = 1.0 if wx > 0 else -1.0
        arch_pts = [(wx + side * 0.095, wy + 0.355 * math.sin(math.pi * k / 12), wz + 0.355 * math.cos(math.pi * k / 12)) for k in range(13)]
        bm_tube_gltf(bm, arch_pts, 0.022, segs=8, mat_idx=0)

    # Front Radiator Core Support Nose, Chrome-Trimmed Slatted Grille, Recessed Glass Headlights & Amber Corners
    _add_beveled_box(bm, (0.0, 0.64, -1.94), (1.68, 0.30, 0.16), bevel_w=0.035, segs=2, mat_idx=0)
    bm_box(bm, (0.0, 0.63, -2.025), (0.72, 0.15, 0.035), mat_idx=6)
    for gy in (0.59, 0.63, 0.67):
        bm_box(bm, (0.0, gy, -2.042), (0.70, 0.012, 0.018), mat_idx=2)
    bm_cyl(bm, (0.0, 0.63, -2.048), 0.034, 0.034, 0.012, axis="Z", segs=16, mat_idx=2)  # front emblem badge
    for hx in (-0.54, +0.54):
        _add_beveled_box(bm, (hx, 0.63, -2.028), (0.31, 0.145, 0.035), bevel_w=0.012, segs=2, mat_idx=4)  # glass headlight
    for ax in (-0.75, +0.75):
        _add_beveled_box(bm, (ax, 0.63, -2.005), (0.11, 0.135, 0.065), bevel_w=0.012, segs=2, mat_idx=9)  # amber corner marker

    # Beveled Mid & Rear Sedan Body (Doors + Rear Quarter Panels + Trunk Deck)
    _add_beveled_box(bm, (0.0, 0.66, +0.62), (1.72, 0.48, 2.74), bevel_w=0.055, segs=3, mat_idx=0)
    for sx in (-0.865, +0.865):
        bm_box(bm, (sx, 0.56, +0.05), (0.02, 0.042, 2.55), mat_idx=1)
        for dz in (-0.18, +0.62):
            bm_box(bm, (sx, 0.78, dz), (0.028, 0.026, 0.11), mat_idx=1)
        _add_beveled_box(bm, (sx + (0.075 if sx > 0 else -0.075), 0.94, -0.58), (0.14, 0.085, 0.07), bevel_w=0.018, segs=2, mat_idx=0)

    for tx in (-0.60, +0.60):
        _add_beveled_box(bm, (tx, 0.72, +2.00), (0.38, 0.15, 0.035), bevel_w=0.012, segs=2, mat_idx=5)

    # Sculpted Greenhouse Cabin (beveled roof, sloped pillars, dark tinted glass!)
    _add_beveled_box(bm, (0.0, 1.32, +0.28), (1.42, 0.08, 1.56), bevel_w=0.032, segs=3, mat_idx=0)
    bm_box(bm, (0.0, 1.10, -0.66), (1.40, 0.48, 0.03), rot_euler_gltf=(-0.62, 0, 0), mat_idx=3)
    bm_box(bm, (0.0, 1.10, +1.18), (1.38, 0.46, 0.03), rot_euler_gltf=(+0.64, 0, 0), mat_idx=3)
    bm_box(bm, (0.0, 1.10, +0.26), (1.44, 0.40, 1.52), mat_idx=3)
    for sx in (-0.72, +0.72):
        bm_box(bm, (sx, 1.10, -0.64), (0.06, 0.50, 0.07), rot_euler_gltf=(-0.62, 0, 0), mat_idx=0)
        bm_box(bm, (sx, 1.10, +0.28), (0.06, 0.44, 0.08), mat_idx=0)
        bm_box(bm, (sx, 1.10, +1.16), (0.06, 0.48, 0.09), rot_euler_gltf=(+0.64, 0, 0), mat_idx=0)

    # PROPPED-OPEN CROWNED HOOD (beveled edges + under-hood stamped stiffening frame + steel prop rod!)
    _add_beveled_box(bm, (0.0, 1.24, -1.32), (1.46, 0.048, 1.18), rot_euler_gltf=(+0.68, 0, 0), bevel_w=0.018, segs=2, mat_idx=0)
    bm_box(bm, (0.0, 1.215, -1.30), (1.34, 0.022, 1.04), rot_euler_gltf=(+0.68, 0, 0), mat_idx=6)
    bm_tube_gltf(bm, [(+0.58, 0.80, -1.78), (+0.52, 1.44, -1.58)], 0.007, segs=8, mat_idx=2)

    # DETAILED OPEN ENGINE BAY (ribbed aluminum valve cover, intake plenum, radiator, coolant hoses, battery, alternator!)
    bm_box(bm, (0.0, 0.48, -1.38), (1.26, 0.06, 1.05), mat_idx=6)
    bm_box(bm, (-0.06, 0.66, -1.32), (0.58, 0.34, 0.42), mat_idx=6)
    _add_beveled_box(bm, (-0.06, 0.84, -1.30), (0.52, 0.095, 0.26), bevel_w=0.015, segs=2, mat_idx=2)
    for ry in range(4):
        bm_cyl(bm, (-0.24 + ry * 0.12, 0.895, -1.30), 0.022, 0.022, 0.032, axis="Y", segs=14, mat_idx=1)
    bm_cyl(bm, (+0.16, 0.898, -1.34), 0.026, 0.026, 0.024, axis="Y", segs=16, mat_idx=9)  # yellow oil filler cap
    bm_cyl(bm, (-0.06, 0.81, -1.06), 0.052, 0.052, 0.48, axis="X", segs=16, mat_idx=2)   # intake plenum
    # Chrome strut tower cross-brace across engine bay
    bm_tube_gltf(bm, [(-0.62, 0.87, -1.16), (-0.42, 0.92, -1.12), (+0.42, 0.92, -1.12), (+0.62, 0.87, -1.16)], 0.014, segs=10, mat_idx=2)
    # Front Radiator Core + Top Aluminum Tank + Brass Pressure Cap
    bm_box(bm, (0.0, 0.64, -1.84), (0.96, 0.34, 0.075), mat_idx=6)
    bm_box(bm, (0.0, 0.82, -1.84), (0.96, 0.045, 0.085), mat_idx=2)
    bm_cyl(bm, (+0.28, 0.855, -1.84), 0.032, 0.032, 0.022, axis="Y", segs=16, mat_idx=7)
    # Upper & Lower Black Rubber Coolant Hoses + Brass Hose Clamps
    bm_tube_gltf(bm, [(+0.18, 0.82, -1.38), (+0.26, 0.83, -1.58), (+0.20, 0.81, -1.80)], 0.024, segs=12, mat_idx=1)
    bm_tube_gltf(bm, [(-0.28, 0.72, -1.42), (-0.36, 0.74, -1.64), (-0.32, 0.78, -1.80)], 0.022, segs=12, mat_idx=1)
    # 12V Battery + Red Positive Terminal & Coolant Expansion Bottle
    _add_beveled_box(bm, (+0.44, 0.68, -1.52), (0.24, 0.22, 0.18), bevel_w=0.012, segs=2, mat_idx=1)
    bm_box(bm, (+0.48, 0.80, -1.48), (0.045, 0.035, 0.045), mat_idx=8)
    _add_beveled_box(bm, (-0.45, 0.70, -1.56), (0.26, 0.22, 0.26), bevel_w=0.015, segs=2, mat_idx=1)
    bm_tube_gltf(bm, [(-0.44, 0.78, -1.42), (-0.42, 0.82, -1.20), (-0.28, 0.81, -1.08)], 0.038, segs=12, mat_idx=1)
    bm_cyl(bm, (+0.26, 0.73, -1.26), 0.072, 0.072, 0.11, axis="X", segs=16, mat_idx=2)

    obj = finish_obj(
        "prop_car",
        bm,
        [mats["car_paint"], mats["rubber_black"], mats["chrome"], mats["car_glass"],
         mats["headlight_glass"], mats["taillight_red"], mats["dark_iron"], mats["brass"], mats["tool_red"], mats["oil_yellow"]],
        loc_gltf=(-1.85, 0.0, 0.35),
        uv_scale=0.6,
        smooth_angle=42.0,
    )
    obj.rotation_euler = (0.0, 0.0, math.radians(-16.0))
    return obj


# ---------------------------------------------------------------------------
# 4. Rich Garage Dressing: Metal Shelving with Oils/Cans, Red Tool Chest, Extras
# ---------------------------------------------------------------------------
def build_garage_dressing(mats):
    objs = []

    # Industrial Metal Shelving Unit (2.65, 0.0, -2.35 — right side of hero_garage.jpg!)
    bm = bmesh.new()
    # 4 slotted-angle galvanized uprights (1.10m W x 0.48m D x 2.05m H)
    for ux in (-0.54, +0.54):
        for uz in (-0.23, +0.23):
            bm_box(bm, (ux, 1.025, uz), (0.042, 2.05, 0.042), mat_idx=0)
    # 5 shelf decks
    shelf_ys = [0.16, 0.64, 1.14, 1.62, 2.02]
    for sy in shelf_ys:
        bm_box(bm, (0.0, sy, 0.0), (1.12, 0.032, 0.48), mat_idx=0)
    # Shelf 1 (y=0.18): Stacked gray/blue industrial parts bins
    for bx in (-0.34, 0.0, +0.34):
        bm_box(bm, (bx, 0.28, 0.02), (0.28, 0.18, 0.36), mat_idx=1)
        bm_box(bm, (bx, 0.46, 0.02), (0.28, 0.16, 0.36), mat_idx=2)
    # Shelf 2 (y=0.66): Tall Aerosol Spray Cans (WD-40 blue/yellow, Brake Cleaner red/white, solvent tins)
    cans = [
        (-0.40, 0.08, 0.034, 0.22, 3), (-0.30, 0.04, 0.036, 0.24, 4), (-0.18, 0.10, 0.032, 0.20, 5),
        (-0.06, 0.02, 0.045, 0.18, 6), (+0.08, 0.06, 0.035, 0.23, 3), (+0.22, -0.02, 0.055, 0.15, 7),
        (+0.38, 0.04, 0.048, 0.24, 4),
    ]
    for cx, cz, r, h, midx in cans:
        bm_cyl(bm, (cx, 0.66 + h * 0.5, cz), r, r, h, axis="Y", segs=16, mat_idx=midx)
        bm_cyl(bm, (cx, 0.66 + h + 0.018, cz), r * 0.62, r * 0.55, 0.036, axis="Y", segs=14, mat_idx=7)  # cap
    # Shelf 3 (y=1.16): 5-Quart Motor Oil Jugs (amber/yellow, blue, red) + blue shop towel rolls
    jugs = [(-0.36, 0.02, 5), (-0.12, -0.02, 3), (+0.12, 0.04, 4)]
    for jx, jz, midx in jugs:
        bm_box(bm, (jx, 1.29, jz), (0.17, 0.24, 0.11), mat_idx=midx)
        bm_cyl(bm, (jx + 0.04, 1.43, jz), 0.020, 0.020, 0.04, axis="Y", segs=12, mat_idx=1)
    bm_cyl(bm, (+0.38, 1.30, 0.0), 0.075, 0.075, 0.26, axis="Y", segs=18, mat_idx=4)  # shop towel roll
    # Shelf 4 (y=1.64): Metal paint/oil cans + cardboard archive boxes
    bm_box(bm, (-0.22, 1.79, 0.0), (0.42, 0.28, 0.36), mat_idx=8)
    for cx, midx in ((+0.15, 6), (+0.34, 5)):
        bm_cyl(bm, (cx, 1.74, 0.02), 0.072, 0.072, 0.19, axis="Y", segs=18, mat_idx=midx)
    # Top shelf (y=2.04): Stacked shipping cartons
    bm_box(bm, (-0.18, 2.22, 0.0), (0.48, 0.34, 0.40), mat_idx=8)
    bm_box(bm, (+0.30, 2.18, 0.0), (0.36, 0.26, 0.36), mat_idx=8)
    obj_shelf = finish_obj(
        "metal_shelving",
        bm,
        [mats["galv_steel"], mats["dark_iron"], mats["akro_blue"], mats["tool_red"],
         mats["oil_blue"], mats["oil_yellow"], mats["chrome"], mats["oil_white"], mats["cardboard"]],
        loc_gltf=(2.48, 0.0, -2.52),
        uv_scale=1.5,
        smooth_angle=35.0,
    )
    obj_shelf.rotation_euler = (0.0, 0.0, math.radians(-24.0))
    objs.append(obj_shelf)

    # Red Rolling Steel Mechanics Tool Chest (-2.85, 0.0, -1.95 — far left matching hero_garage.jpg!)
    bm = bmesh.new()
    # 4 rubber swivel casters (y = 0.0..0.095)
    for cx in (-0.34, +0.34):
        for cz in (-0.18, +0.18):
            bm_cyl(bm, (cx, 0.045, cz), 0.045, 0.045, 0.032, axis="X", segs=14, mat_idx=1)
            bm_box(bm, (cx, 0.075, cz), (0.045, 0.04, 0.045), mat_idx=2)
    # Main glossy crimson steel cabinet (y = 0.095..0.98)
    bm_box(bm, (0.0, 0.538, 0.0), (0.86, 0.885, 0.48), mat_idx=0)
    # Black rubber top work liner
    bm_box(bm, (0.0, 0.985, 0.0), (0.85, 0.012, 0.47), mat_idx=1)
    # 6 recessed drawer faces + gleaming full-width chrome pulls on front (+Z)
    drawer_ys = [0.20, 0.34, 0.47, 0.60, 0.72, 0.84]
    drawer_hs = [0.14, 0.11, 0.10, 0.09, 0.085, 0.085]
    for dy, dh in zip(drawer_ys, drawer_hs):
        bm_box(bm, (0.0, dy, +0.244), (0.78, dh - 0.012, 0.014), mat_idx=0)
        bm_box(bm, (0.0, dy + dh * 0.25, +0.254), (0.74, 0.016, 0.012), mat_idx=2)  # chrome pull
    # Side chrome push handle
    bm_tube_gltf(bm, [(+0.43, 0.88, -0.14), (+0.50, 0.88, -0.14), (+0.50, 0.88, +0.14), (+0.43, 0.88, +0.14)], 0.011, segs=10, mat_idx=2)
    # Upper top chest box sitting on the rolling cabinet
    bm_box(bm, (0.0, 1.18, -0.04), (0.76, 0.38, 0.36), mat_idx=0)
    for ty in (1.06, 1.16, 1.26):
        bm_box(bm, (0.0, ty, +0.145), (0.68, 0.075, 0.012), mat_idx=0)
        bm_box(bm, (0.0, ty + 0.015, +0.155), (0.64, 0.014, 0.010), mat_idx=2)
    obj_chest = finish_obj("red_tool_chest", bm, [mats["tool_red"], mats["rubber_black"], mats["chrome"]], loc_gltf=(-2.85, 0.0, -1.95), uv_scale=2.0, smooth_angle=35.0)
    # Face drawers & chrome pulls inward toward the garage workbench!
    obj_chest.rotation_euler = (0.0, 0.0, math.radians(52.0))
    objs.append(obj_chest)

    # Extra Authentic Garage Clutter: Red Gas Jerrycan, Fire Extinguisher, Coiled Orange Extension Cord
    bm = bmesh.new()
    # Red 5-gallon gasoline jerrycan near tool chest (-3.05, 0.0, -1.25)
    bm_box(bm, (-3.05, 0.22, -1.25), (0.30, 0.44, 0.18), rot_euler_gltf=(0, 0.35, 0), mat_idx=0)
    bm_cyl(bm, (-3.02, 0.47, -1.21), 0.022, 0.018, 0.09, axis="Y", segs=12, rot_euler_gltf=(0.25, 0, 0), mat_idx=3)
    # Wall-mounted Red Fire Extinguisher beside the house door (+3.26, 1.25, +0.05)
    bm_cyl(bm, (3.26, 1.22, 0.05), 0.068, 0.068, 0.42, axis="Y", segs=18, mat_idx=0)
    bm_cyl(bm, (3.26, 1.46, 0.05), 0.022, 0.022, 0.06, axis="Y", segs=12, mat_idx=1)
    bm_box(bm, (3.26, 1.48, 0.10), (0.02, 0.015, 0.10), mat_idx=1)
    # Coiled Orange Extension Cord hanging on back right wall (+1.92, 1.38, -3.11)
    for k in range(5):
        r_loop = 0.12 + k * 0.008
        pts = [(1.92 + r_loop * math.cos(2 * math.pi * i / 20), 1.38 + r_loop * 1.25 * math.sin(2 * math.pi * i / 20), -3.09 + k * 0.011) for i in range(21)]
        bm_tube_gltf(bm, pts, 0.006, segs=6, mat_idx=2)
    objs.append(finish_obj("garage_extras", bm, [mats["tool_red"], mats["dark_iron"], mats["ext_cord"], mats["oil_yellow"]], uv_scale=3.0, smooth_angle=35.0))

    return objs


# ---------------------------------------------------------------------------
# Export GLB + Manifest + First-Person Cycles Beauty Proof Render
# ---------------------------------------------------------------------------
def write_manifest(all_objs):
    total_tris = 0
    nodes_info = {}
    for o in all_objs:
        tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
        total_tris += tris
        # Convert Blender loc back to glTF Y-up: (bx, bz, -by)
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
        export_image_quality=88,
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
    """Import ThermoLock-82 right onto the black magnetic assembly mat & render Cycles first-person hero shot!"""
    # Temporarily bring in our freshly exported thermolock82.glb onto the mat so Tim sees the full Act 1 scene!
    tl_glb = "/home/tim/projects/epiphany/assets/thermolock82.glb"
    if os.path.exists(tl_glb):
        bpy.ops.import_scene.gltf(filepath=tl_glb)
        for obj in bpy.context.selected_objects:
            if obj.parent is None:
                obj.location += g2b(0.0, 0.958, -2.48)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 56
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

    # Cool night-sky exterior world
    world = bpy.data.worlds.new("NightGarageWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.04, 0.07, 0.13, 1.0)
    bg.inputs["Strength"].default_value = 0.35

    # Lighting matching hero_garage.jpg's jaw-dropping warm-vs-cool contrast!
    # 1. Warm incandescent spotlight inside the articulated green-enamel lamp pooling onto workbench & ThermoLock-82!
    add_light("LampSpot", "SPOT", (-0.36, 1.38, -2.51), 240.0, (1.0, 0.72, 0.36), radius=0.05, target_gltf=(0.02, 0.90, -2.44), spot_deg=84.0)
    add_light("LampBounce", "POINT", (-0.28, 1.28, -2.42), 34.0, (1.0, 0.75, 0.42), radius=0.14)
    # 2. Cool evening moonlight streaming through the left garage window across the propped-open car hood!
    add_light("WindowMoon", "AREA", (-3.22, 1.65, 0.45), 380.0, (0.42, 0.68, 1.0), target_gltf=(-1.20, 0.68, -0.85), size_x=1.45, size_y=0.70)
    # 3. Overhead industrial fluorescent shop light soft wash (restrained so warm lamp & cool moonlight stay dramatic!)
    add_light("ShopTubeFill", "AREA", (0.0, 2.48, -1.35), 72.0, (0.86, 0.91, 1.0), target_gltf=(0.25, 0.90, -2.25), size_x=1.20, size_y=0.22)
    # 4. Subtle accent light grazing the cream wall phone & industrial metal shelving on right
    add_light("ShelfAccent", "POINT", (1.85, 2.05, -1.75), 55.0, (1.0, 0.82, 0.56), radius=0.25)

    # First-Person Camera framing the ENTIRE iconic hero_garage.jpg vista:
    # Foreground: scarred oak workbench, black magnetic mat with ThermoLock-82, articulated green lamp, dyno rig, shipping box, tools & blueprints;
    # Midground back: CMU cinderblock wall, perforated pegboard with tools, vintage cream wall phone & right metal oil shelving;
    # Midground left: propped-open dark charcoal sedan with visible engine bay bathed in cool blue moonlight from the left garage window!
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

    scene.render.filepath = os.path.join(PROOF_DIR, "blender_garage_first_person.png")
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
    render_first_person_proof()


if __name__ == "__main__":
    main()
