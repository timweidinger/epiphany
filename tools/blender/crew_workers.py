#!/usr/bin/env python3
"""
Epiphany Act 2: Sculpted Photorealistic Human Day-Laborer Crew & Folding-Table Prop Pack (Blender 5.2 LTS)

Exports (relative to repo root):
  - assets/crew_workers.glb (Draco-compressed, <= 2.5 MB)
  - Optional Cycles lineup render when EPIPHANY_RENDER_CREW_PREVIEW=1

Top-level glTF hierarchy (Y-up meters, facing +Z):
  - worker_machinist  (Carlos / Marek, 1.78m)  -> body, head, arm_l (-> forearm_l), arm_r (-> forearm_r)
  - worker_mechanic   (Devon / Jules, 1.81m)   -> body, head, arm_l (-> forearm_l), arm_r (-> forearm_r)
  - worker_carpenter  (Hector / Elena, 1.74m)  -> body, head, arm_l (-> forearm_l), arm_r (-> forearm_r)
  - worker_packer     (Big Ray / Toby, 1.84m)  -> body, head, arm_l (-> forearm_l), arm_r (-> forearm_r)
  - prop_folding_table
  - prop_tool_bin
  - prop_torque_driver
"""

import math
import os
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_GLB = os.path.join(REPO_ROOT, "assets", "crew_workers.glb")
PREVIEW_PNG = "/tmp/epiphany_crew_lineup.png"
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
# Procedural NumPy PBR Texture Generators (Calibrated Matte Workwear, No Blowout)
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


def _height_to_normal(height, strength=2.2):
    gy = np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)
    gx = np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([(nx * inv) * 0.5 + 0.5, (ny * inv) * 0.5 + 0.5, (nz * inv) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb, 0.0, 1.0)


def _np_to_image(name, rgb_float, colorspace="sRGB"):
    h, w, _ = rgb_float.shape
    img = bpy.data.images.new(name, width=w, height=h, alpha=False)
    img.colorspace_settings.name = colorspace
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(rgb_float, 0.0, 1.0)
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img


def make_pbr_mat(name, albedo_rgb=None, albedo_img=None, normal_img=None,
                 roughness=0.84, metallic=0.0, normal_strength=0.45,
                 specular=0.22):
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular

    if albedo_img is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = albedo_img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    elif albedo_rgb is not None:
        bsdf.inputs["Base Color"].default_value = (*albedo_rgb, 1.0)

    if normal_img is not None:
        ntex = nt.nodes.new("ShaderNodeTexImage")
        ntex.image = normal_img
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength
        nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def build_materials():
    mats = {}
    sz = 256
    y_idx, x_idx = np.mgrid[0:sz, 0:sz].astype(np.float32)

    # Shared fine cloth weave normal map (diagonal twill / canvas micro-relief)
    diag = np.sin((x_idx + y_idx) * (2.0 * math.pi * 24.0 / sz)) * 0.5 + 0.5
    cross = np.sin((x_idx - y_idx) * (2.0 * math.pi * 24.0 / sz)) * 0.5 + 0.5
    grit = _fbm(sz, [4, 8, 16, 32], seed=101)
    cloth_h = diag * 0.45 + cross * 0.20 + grit * 0.35
    cloth_norm = _np_to_image("tex_cloth_norm", _height_to_normal(cloth_h, 1.8), "Non-Color")

    # Shared ribbed knit normal map (beanies & cuffs)
    rib = np.sin(x_idx * (2.0 * math.pi * 28.0 / sz)) * 0.5 + 0.5
    knit_h = rib * 0.72 + _fbm(sz, [8, 16], seed=102) * 0.28
    knit_norm = _np_to_image("tex_knit_norm", _height_to_normal(knit_h, 2.2), "Non-Color")

    # Shared grained leather normal map
    l_grain = _fbm(sz, [6, 14, 28, 56], seed=103)
    leather_norm = _np_to_image("tex_leather_norm", _height_to_normal(l_grain, 2.4), "Non-Color")

    # Shared subtle human skin pore normal map
    skin_pore = _fbm(sz, [8, 24, 48], seed=104)
    skin_norm = _np_to_image("tex_skin_norm", _height_to_normal(skin_pore, 0.75), "Non-Color")

    # Helper to bake a weathered fabric color image
    def cloth_tex(name, base_rgb, grit_tint, seed, seam_stripe=False):
        n1 = _fbm(sz, [4, 8, 16], seed=seed)
        n2 = _fbm(sz, [16, 32], seed=seed + 19)
        w_pat = 0.88 + 0.14 * diag + (n1 - 0.5) * 0.22 + (n2 - 0.5) * 0.10
        img = np.zeros((sz, sz, 3), dtype=np.float32)
        for c in range(3):
            img[:, :, c] = base_rgb[c] * w_pat + grit_tint[c] * np.clip(n1 - 0.58, 0.0, 1.0) * 0.35
        if seam_stripe:
            seam = (np.abs(x_idx - sz * 0.5) < 2.0).astype(np.float32)
            img = img * (1.0 - seam[:, :, None] * 0.22)
        return _np_to_image(name, img, "sRGB")

    # 1. Weathered Slate-Blue Dickies Work Shirt (Machinist)
    mats["shirt_dickies"] = make_pbr_mat(
        "mat_shirt_dickies",
        albedo_img=cloth_tex("tex_dickies", (0.20, 0.27, 0.35), (0.09, 0.08, 0.07), 201, True),
        normal_img=cloth_norm, roughness=0.84, specular=0.18, normal_strength=0.42
    )

    # 2. Dark Indigo Work Denim (Machinist)
    denim_n = _fbm(sz, [4, 12, 32], seed=202)
    slub = np.sin(y_idx * (2.0 * math.pi * 40.0 / sz) + denim_n * 4.0) * 0.04
    denim_img = np.zeros((sz, sz, 3), dtype=np.float32)
    base_d = (0.11, 0.16, 0.25)
    for c in range(3):
        denim_img[:, :, c] = base_d[c] * (0.86 + 0.28 * denim_n + slub)
    mats["denim_indigo"] = make_pbr_mat(
        "mat_denim_indigo",
        albedo_img=_np_to_image("tex_denim", denim_img, "sRGB"),
        normal_img=cloth_norm, roughness=0.86, specular=0.16, normal_strength=0.52
    )

    # 3. Heavy Brown Leather Tool Apron (Machinist)
    mats["leather_apron"] = make_pbr_mat(
        "mat_leather_apron",
        albedo_img=cloth_tex("tex_leather_apron", (0.26, 0.16, 0.10), (0.12, 0.08, 0.05), 203),
        normal_img=leather_norm, roughness=0.76, specular=0.28, normal_strength=0.55
    )

    # 4. Charcoal Auto-Shop Zip Hoodie & Grease-Smudged Trousers (Mechanic)
    mats["hoodie_charcoal"] = make_pbr_mat(
        "mat_hoodie_charcoal",
        albedo_img=cloth_tex("tex_hoodie_char", (0.15, 0.16, 0.18), (0.06, 0.06, 0.06), 204),
        normal_img=cloth_norm, roughness=0.88, specular=0.14, normal_strength=0.45
    )
    mats["tee_heather"] = make_pbr_mat(
        "mat_tee_heather",
        albedo_img=cloth_tex("tex_tee_gray", (0.38, 0.40, 0.43), (0.20, 0.20, 0.20), 205),
        normal_img=cloth_norm, roughness=0.87, specular=0.15, normal_strength=0.30
    )
    mats["pants_mechanic"] = make_pbr_mat(
        "mat_pants_mechanic",
        albedo_img=cloth_tex("tex_pants_mech", (0.12, 0.13, 0.15), (0.04, 0.04, 0.04), 206),
        normal_img=cloth_norm, roughness=0.85, specular=0.18, normal_strength=0.48
    )

    # 5. Rust-Plaid Flannel Work Shirt (Carpenter)
    plaid = np.zeros((sz, sz, 3), dtype=np.float32)
    bx = ((x_idx % 48) < 16).astype(np.float32)
    by = ((y_idx % 48) < 16).astype(np.float32)
    thin_x = (np.abs((x_idx % 48) - 32) < 2.2).astype(np.float32)
    thin_y = (np.abs((y_idx % 48) - 32) < 2.2).astype(np.float32)
    fl_n = _fbm(sz, [4, 12], seed=207)
    rust = np.array([0.46, 0.19, 0.11], dtype=np.float32)
    char = np.array([0.13, 0.12, 0.12], dtype=np.float32)
    warm = np.array([0.56, 0.44, 0.30], dtype=np.float32)
    for c in range(3):
        base_c = rust[c] * (1.0 - 0.55 * bx) * (1.0 - 0.55 * by) + char[c] * (0.45 * bx + 0.45 * by - 0.25 * bx * by)
        accent = np.maximum(thin_x, thin_y) * 0.45
        plaid[:, :, c] = (base_c * (1.0 - accent) + warm[c] * accent) * (0.90 + 0.20 * fl_n)
    mats["flannel_rust"] = make_pbr_mat(
        "mat_flannel_rust",
        albedo_img=_np_to_image("tex_flannel_rust", plaid, "sRGB"),
        normal_img=cloth_norm, roughness=0.88, specular=0.14, normal_strength=0.42
    )

    # 6. Canvas Duck Utility Pants & Tan Carpenter Tool Belt (Carpenter)
    mats["canvas_duck"] = make_pbr_mat(
        "mat_canvas_duck",
        albedo_img=cloth_tex("tex_canvas_duck", (0.43, 0.33, 0.21), (0.22, 0.17, 0.11), 208),
        normal_img=cloth_norm, roughness=0.86, specular=0.16, normal_strength=0.48
    )
    mats["leather_tan"] = make_pbr_mat(
        "mat_leather_tan",
        albedo_img=cloth_tex("tex_leather_tan", (0.44, 0.27, 0.14), (0.18, 0.11, 0.06), 209),
        normal_img=leather_norm, roughness=0.76, specular=0.26, normal_strength=0.52
    )

    # 7. Hi-Vis Safety-Lime Vest + Navy Thermal Hoodie + Cargo Pants (Packer)
    # Calibrated saturation & matte roughness so zero bloom blowout under morning sun!
    mats["hivis_lime"] = make_pbr_mat(
        "mat_hivis_lime",
        albedo_img=cloth_tex("tex_hivis_lime", (0.44, 0.54, 0.14), (0.20, 0.24, 0.08), 210),
        normal_img=cloth_norm, roughness=0.82, specular=0.18, normal_strength=0.38
    )
    mats["hivis_stripe"] = make_pbr_mat(
        "mat_hivis_stripe", albedo_rgb=(0.56, 0.59, 0.62), roughness=0.46, metallic=0.18, specular=0.38
    )
    mats["hoodie_navy"] = make_pbr_mat(
        "mat_hoodie_navy",
        albedo_img=cloth_tex("tex_hoodie_navy", (0.12, 0.17, 0.26), (0.06, 0.08, 0.11), 211),
        normal_img=cloth_norm, roughness=0.88, specular=0.14, normal_strength=0.44
    )
    mats["cargo_dark"] = make_pbr_mat(
        "mat_cargo_dark",
        albedo_img=cloth_tex("tex_cargo_dark", (0.17, 0.18, 0.17), (0.08, 0.08, 0.07), 212),
        normal_img=cloth_norm, roughness=0.86, specular=0.16, normal_strength=0.46
    )

    # 8. Natural Calibrated Skin Tones (matte 0.78-0.82, warm natural variation)
    def skin_mat(name, base_rgb, seed):
        sn = _fbm(sz, [4, 10, 24], seed=seed)
        img = np.zeros((sz, sz, 3), dtype=np.float32)
        for c in range(3):
            img[:, :, c] = base_rgb[c] * (0.91 + 0.16 * sn)
        return make_pbr_mat(
            name,
            albedo_img=_np_to_image("tex_" + name, img, "sRGB"),
            normal_img=skin_norm, roughness=0.79, specular=0.24, normal_strength=0.25
        )

    mats["skin_olive"] = skin_mat("mat_skin_olive", (0.56, 0.39, 0.29), 301)      # Carlos / Marek
    mats["skin_deep"] = skin_mat("mat_skin_deep", (0.28, 0.18, 0.13), 302)        # Devon / Jules
    mats["skin_bronze"] = skin_mat("mat_skin_bronze", (0.48, 0.32, 0.23), 303)    # Hector / Elena
    mats["skin_fair"] = skin_mat("mat_skin_fair", (0.62, 0.45, 0.36), 304)        # Big Ray / Toby

    # 9. Hair, Headwear, Gloves, Boots, Safety Glasses, Hardware
    mats["hair_saltpepper"] = make_pbr_mat("mat_hair_saltpepper", albedo_rgb=(0.24, 0.24, 0.25), normal_img=knit_norm, roughness=0.86, normal_strength=0.4)
    mats["hair_dark"] = make_pbr_mat("mat_hair_dark", albedo_rgb=(0.07, 0.06, 0.05), normal_img=knit_norm, roughness=0.84, normal_strength=0.35)
    mats["hair_brown"] = make_pbr_mat("mat_hair_brown", albedo_rgb=(0.17, 0.12, 0.08), normal_img=knit_norm, roughness=0.84, normal_strength=0.35)

    mats["beanie_dark"] = make_pbr_mat("mat_beanie_dark", albedo_rgb=(0.11, 0.12, 0.14), normal_img=knit_norm, roughness=0.90, specular=0.12, normal_strength=0.65)
    mats["beanie_olive"] = make_pbr_mat("mat_beanie_olive", albedo_rgb=(0.19, 0.21, 0.16), normal_img=knit_norm, roughness=0.90, specular=0.12, normal_strength=0.65)
    mats["cap_charcoal"] = make_pbr_mat("mat_cap_charcoal", albedo_rgb=(0.13, 0.15, 0.19), normal_img=cloth_norm, roughness=0.84, specular=0.16, normal_strength=0.45)

    mats["glove_nitrile"] = make_pbr_mat("mat_glove_nitrile", albedo_rgb=(0.11, 0.30, 0.52), roughness=0.58, specular=0.34)
    mats["glove_leather"] = make_pbr_mat("mat_glove_leather", albedo_rgb=(0.45, 0.32, 0.17), normal_img=leather_norm, roughness=0.80, normal_strength=0.45)

    mats["boot_brown"] = make_pbr_mat("mat_boot_brown", albedo_rgb=(0.22, 0.14, 0.09), normal_img=leather_norm, roughness=0.76, specular=0.25, normal_strength=0.45)
    mats["boot_black"] = make_pbr_mat("mat_boot_black", albedo_rgb=(0.10, 0.10, 0.11), normal_img=leather_norm, roughness=0.74, specular=0.28, normal_strength=0.42)
    mats["rubber_sole"] = make_pbr_mat("mat_rubber_sole", albedo_rgb=(0.08, 0.08, 0.08), roughness=0.88, specular=0.16)

    mats["eye_white"] = make_pbr_mat("mat_eye_white", albedo_rgb=(0.68, 0.65, 0.62), roughness=0.36, specular=0.40)
    mats["eye_dark"] = make_pbr_mat("mat_eye_dark", albedo_rgb=(0.05, 0.04, 0.04), roughness=0.22, specular=0.55)
    mats["glasses_frame"] = make_pbr_mat("mat_glasses_frame", albedo_rgb=(0.09, 0.10, 0.12), roughness=0.42, metallic=0.15)
    mats["glasses_clear"] = make_pbr_mat("mat_glasses_clear", albedo_rgb=(0.64, 0.72, 0.76), roughness=0.18, metallic=0.12, specular=0.65)
    mats["glasses_amber"] = make_pbr_mat("mat_glasses_amber", albedo_rgb=(0.68, 0.42, 0.12), roughness=0.22, metallic=0.10, specular=0.58)

    mats["steel_tool"] = make_pbr_mat("mat_steel_tool", albedo_rgb=(0.56, 0.60, 0.64), roughness=0.30, metallic=0.88)
    mats["dark_metal"] = make_pbr_mat("mat_dark_metal", albedo_rgb=(0.16, 0.18, 0.21), roughness=0.42, metallic=0.78)
    mats["brass_buckle"] = make_pbr_mat("mat_brass_buckle", albedo_rgb=(0.68, 0.50, 0.20), roughness=0.32, metallic=0.88)
    mats["tool_red"] = make_pbr_mat("mat_tool_red", albedo_rgb=(0.58, 0.14, 0.12), roughness=0.52, metallic=0.08)
    mats["tool_amber"] = make_pbr_mat("mat_tool_amber", albedo_rgb=(0.66, 0.42, 0.12), roughness=0.54, metallic=0.06)
    mats["tape_tan"] = make_pbr_mat("mat_tape_tan", albedo_rgb=(0.56, 0.44, 0.26), roughness=0.56, metallic=0.04)

    # Prop pack materials (folding table, ESD mat, tool bin)
    hdpe_n = _fbm(sz, [6, 18, 48], seed=401)
    hdpe_img = np.zeros((sz, sz, 3), dtype=np.float32)
    for c, base_v in enumerate((0.40, 0.43, 0.46)):
        hdpe_img[:, :, c] = base_v * (0.92 + 0.16 * hdpe_n)
    mats["table_hdpe"] = make_pbr_mat(
        "mat_table_hdpe",
        albedo_img=_np_to_image("tex_table_hdpe", hdpe_img, "sRGB"),
        normal_img=_np_to_image("tex_hdpe_norm", _height_to_normal(hdpe_n, 1.1), "Non-Color"),
        roughness=0.74, specular=0.22, normal_strength=0.24
    )
    mats["esd_mat"] = make_pbr_mat("mat_esd_mat", albedo_rgb=(0.12, 0.15, 0.19), roughness=0.86, specular=0.16)
    mats["bin_blue"] = make_pbr_mat("mat_bin_blue", albedo_rgb=(0.12, 0.26, 0.44), roughness=0.60, specular=0.24)
    mats["bin_label"] = make_pbr_mat("mat_bin_label", albedo_rgb=(0.66, 0.64, 0.58), roughness=0.82, specular=0.15)

    return mats


# ---------------------------------------------------------------------------
# Anatomical BMesh Lofting & Sculpted Part Primitives (glTF Y-up inputs)
# ---------------------------------------------------------------------------
def bm_add_loft(bm, rings, mat_idx=0, cap_start=True, cap_end=True, uv_u_scale=1.0, uv_v_scale=1.0):
    """
    rings: list of lists of glTF Vector/tuples [(gx, gy, gz), ...], each ring same length >= 3.
    Creates smooth manifold quad mesh with clean cylindrical UVs.
    """
    uv_layer = bm.loops.layers.uv.verify()
    n_rings = len(rings)
    n_seg = len(rings[0])
    v_rings = []
    for r_idx, ring in enumerate(rings):
        vr = [bm.verts.new(g2b(p[0], p[1], p[2])) for p in ring]
        v_rings.append(vr)

    for r_idx in range(n_rings - 1):
        r0 = v_rings[r_idx]
        r1 = v_rings[r_idx + 1]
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
        center = sum((v.co for v in v_rings[0]), Vector((0, 0, 0))) / n_seg
        vc = bm.verts.new(center)
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            try:
                f = bm.faces.new((vc, v_rings[0][sn], v_rings[0][s]))
                f.material_index = mat_idx
                f.smooth = True
            except ValueError:
                pass

    if cap_end and n_seg >= 3:
        center = sum((v.co for v in v_rings[-1]), Vector((0, 0, 0))) / n_seg
        vc = bm.verts.new(center)
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            try:
                f = bm.faces.new((vc, v_rings[-1][s], v_rings[-1][sn]))
                f.material_index = mat_idx
                f.smooth = True
            except ValueError:
                pass


def ellipse_ring(cx, cy, cz, rx, rz, segs=18, rot_y=0.0, rot_x=0.0, deform_fn=None):
    """Build a ring of glTF points around (cx, cy, cz), angle 0 = +X, pi/2 = +Z (front)."""
    pts = []
    cy_r, sy_r = math.cos(rot_y), math.sin(rot_y)
    cx_r, sx_r = math.cos(rot_x), math.sin(rot_x)
    for i in range(segs):
        th = 2.0 * math.pi * i / segs
        lx = rx * math.cos(th)
        ly = 0.0
        lz = rz * math.sin(th)
        if deform_fn is not None:
            lx, ly, lz = deform_fn(th, lx, ly, lz)
        # Rotate around X then Y
        y1 = ly * cx_r - lz * sx_r
        z1 = ly * sx_r + lz * cx_r
        x2 = lx * cy_r + z1 * sy_r
        z2 = -lx * sy_r + z1 * cy_r
        pts.append((cx + x2, cy + y1, cz + z2))
    return pts


def bm_box_g(bm, center_g, size_g, rot_euler_g=(0.0, 0.0, 0.0), mat_idx=0, bevel=0.0):
    """Create a clean box positioned in glTF Y-up coords without touching existing faces."""
    prev_faces = set(bm.faces)
    ret = bmesh.ops.create_cube(bm, size=1.0)
    verts = ret["verts"]
    sx, sy, sz = size_g
    m_scale = Matrix.Diagonal((sx, sz, sy, 1.0))
    ex, ey, ez = rot_euler_g
    m_rot = Euler((ex, -ez, ey), "XYZ").to_matrix().to_4x4()
    m_trans = Matrix.Translation(g2b(*center_g))
    bmesh.ops.transform(bm, matrix=m_trans @ m_rot @ m_scale, verts=verts)

    edges = list({e for v in verts for e in v.link_edges})
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    new_faces = [f for f in bm.faces if f not in prev_faces]
    uv_layer = bm.loops.layers.uv.verify()
    for f in new_faces:
        f.material_index = mat_idx
        f.smooth = True if bevel > 0.0 else False
        for lp in f.loops:
            co = lp.vert.co
            lp[uv_layer].uv = (co.x * 2.5 + co.y * 1.5, co.z * 2.5)


def bm_cyl_g(bm, p0_g, p1_g, r0, r1=None, segs=12, mat_idx=0):
    if r1 is None:
        r1 = r0
    v0 = Vector(p0_g)
    v1 = Vector(p1_g)
    axis = v1 - v0
    length = axis.length
    if length < 1e-5:
        return
    z_dir = axis.normalized()
    up = Vector((0, 1, 0)) if abs(z_dir.y) < 0.9 else Vector((1, 0, 0))
    x_dir = up.cross(z_dir).normalized()
    y_dir = z_dir.cross(x_dir).normalized()
    rings = []
    for t, rad in ((0.0, r0), (1.0, r1)):
        c = v0.lerp(v1, t)
        ring = []
        for i in range(segs):
            th = 2.0 * math.pi * i / segs
            p = c + x_dir * (rad * math.cos(th)) + y_dir * (rad * math.sin(th))
            ring.append((p.x, p.y, p.z))
        rings.append(ring)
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


def make_empty(name, parent=None, loc_g=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.location = g2b(*loc_g)
    if parent is not None:
        obj.parent = parent
    return obj


# ---------------------------------------------------------------------------
# Sculpted Human Anatomy Builders
# ---------------------------------------------------------------------------
def build_sculpted_head(bm, skin_idx, eye_w_idx, eye_d_idx, hair_idx, head_scale=1.0,
                        has_mustache=False, has_beard=False, has_ponytail=False):
    """
    Build a realistic anatomical human head centered with neck pivot at (0, 0, 0),
    facing +Z in glTF Y-up space. Includes jaw, chin, cheekbones, recessed eye sockets,
    sculpted nose bridge/nostrils, lips, brow ridge, ears, eyes, and eyebrows.
    """
    s = head_scale
    segs = 28
    # (y, z_offset, rx, rz, jaw_sharp, nose_bump, brow_bump, cheek_bump, lip_bump, socket_depth)
    profile = [
        (-0.055, -0.006, 0.058, 0.056, 0.00, 0.000, 0.000, 0.000, 0.000, 0.000),  # neck base
        (-0.015, -0.004, 0.053, 0.052, 0.00, 0.000, 0.000, 0.000, 0.000, 0.000),  # mid neck
        (0.018,  0.002, 0.056, 0.059, 0.18, 0.000, 0.000, 0.000, 0.000, 0.000),  # under jaw
        (0.042,  0.014, 0.064, 0.080, 0.50, 0.000, 0.000, 0.000, 0.000, 0.000),  # chin
        (0.062,  0.014, 0.072, 0.085, 0.35, 0.000, 0.000, 0.000, 0.015, 0.000),  # lower lip
        (0.071,  0.012, 0.074, 0.084, 0.28, 0.000, 0.000, 0.003, -0.005, 0.000), # mouth cleft
        (0.080,  0.013, 0.077, 0.087, 0.22, 0.004, 0.000, 0.006, 0.015, 0.000),  # upper lip
        (0.095,  0.012, 0.081, 0.090, 0.10, 0.036, 0.000, 0.012, 0.000, 0.000),  # nose tip / nostrils
        (0.114,  0.010, 0.083, 0.092, 0.04, 0.026, 0.000, 0.013, 0.000, 0.010),  # nose bridge / cheekbones
        (0.132,  0.008, 0.082, 0.093, 0.00, 0.016, 0.000, 0.004, 0.000, 0.022),  # deep eye sockets
        (0.149,  0.008, 0.083, 0.097, 0.00, 0.006, 0.015, 0.000, 0.000, 0.003),  # brow ridge
        (0.170,  0.004, 0.084, 0.099, 0.00, 0.000, 0.004, 0.000, 0.000, 0.000),  # forehead
        (0.194, -0.003, 0.082, 0.098, 0.00, 0.000, 0.000, 0.000, 0.000, 0.000),  # upper forehead
        (0.216, -0.008, 0.073, 0.088, 0.00, 0.000, 0.000, 0.000, 0.000, 0.000),  # upper cranium
        (0.234, -0.010, 0.052, 0.064, 0.00, 0.000, 0.000, 0.000, 0.000, 0.000),  # crown
        (0.244, -0.010, 0.022, 0.028, 0.00, 0.000, 0.000, 0.000, 0.000, 0.000),  # apex
    ]

    rings = []
    for (y, z0, rx, rz, jaw_s, nose_b, brow_b, cheek_b, lip_b, sock_d) in profile:
        def deform(th, lx, ly, lz, jaw_s=jaw_s, nose_b=nose_b, brow_b=brow_b,
                   cheek_b=cheek_b, lip_b=lip_b, sock_d=sock_d):
            # Front is th = pi/2 (sin(th) = +1, cos(th) = 0)
            front = max(0.0, math.sin(th))
            side = abs(math.cos(th))
            ang_from_front = abs(math.atan2(math.cos(th), math.sin(th)))  # 0 at front centerline

            # Narrow the front lower jaw/chin slightly for realistic male/female face taper
            if jaw_s > 0.0 and front > 0.0:
                taper = 1.0 - jaw_s * 0.22 * (front ** 1.6)
                lx *= taper
                # Chin protrusion right on centerline
                lz += jaw_s * 0.012 * math.exp(-((ang_from_front / 0.36) ** 2))

            # Sculpted nose ridge and tip
            if nose_b > 0.0 and front > 0.4:
                lz += nose_b * math.exp(-((ang_from_front / 0.16) ** 2))
                # Subtle nostril flare at nose tip
                if nose_b > 0.018:
                    lx += math.copysign(0.005, lx) * math.exp(-(((ang_from_front - 0.16) / 0.08) ** 2))

            # Recessed eye sockets at +/- 0.34 rad from front center
            if sock_d > 0.0 and front > 0.4:
                eye_gauss = math.exp(-(((ang_from_front - 0.35) / 0.15) ** 2))
                lz -= sock_d * eye_gauss

            # Cheekbones
            if cheek_b > 0.0 and front > 0.15:
                chk = math.exp(-(((ang_from_front - 0.56) / 0.24) ** 2))
                lx += math.copysign(cheek_b * 0.65, lx) * chk
                lz += cheek_b * 0.55 * chk

            # Brow ridge
            if brow_b > 0.0 and front > 0.4:
                br = math.exp(-((ang_from_front / 0.58) ** 2))
                lz += brow_b * br

            # Lips
            if lip_b > 0.0 and front > 0.5:
                lp = math.exp(-((ang_from_front / 0.26) ** 2))
                lz += lip_b * lp

            # Back of skull fullness (occiput)
            if math.sin(th) < -0.2:
                lz -= 0.005 * abs(math.sin(th)) * (1.0 - side * 0.5)

            return lx * s, ly * s, lz * s

        rings.append(ellipse_ring(0.0, y * s, z0 * s, rx, rz, segs=segs, deform_fn=deform))

    bm_add_loft(bm, rings, mat_idx=skin_idx, cap_start=True, cap_end=True, uv_u_scale=1.0, uv_v_scale=1.0)

    # Sculpted outer ears (left +X, right -X)
    for side_sign in (-1.0, 1.0):
        ear_rings = []
        for i, (ey, er_z, er_x) in enumerate([
            (0.095, 0.012, 0.006),
            (0.112, 0.017, 0.012),
            (0.132, 0.019, 0.013),
            (0.146, 0.013, 0.008),
        ]):
            ear_rings.append(ellipse_ring(
                side_sign * (0.080 + er_x * 0.45) * s,
                ey * s,
                -0.004 * s,
                er_x * s,
                er_z * s,
                segs=10
            ))
        bm_add_loft(bm, ear_rings, mat_idx=skin_idx, cap_start=True, cap_end=True)

    # Eyes (sclera + dark iris/pupil) & sculpted eyebrows seated cleanly inside orbital sockets
    for side_sign in (-1.0, 1.0):
        ex = side_sign * 0.029 * s
        ey = 0.132 * s
        ez = 0.088 * s
        # Sclera almond sphere protruding neatly out of recessed socket
        ret = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.0128 * s)
        bmesh.ops.transform(
            bm,
            matrix=Matrix.Translation(g2b(ex, ey, ez)) @ Matrix.Diagonal((1.12, 0.86, 0.66, 1.0)),
            verts=ret["verts"]
        )
        for v in ret["verts"]:
            for f in v.link_faces:
                f.material_index = eye_w_idx
                f.smooth = True
        # Iris/pupil clearly centered on sclera
        ret_p = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=8, radius=0.0066 * s)
        bmesh.ops.transform(
            bm,
            matrix=Matrix.Translation(g2b(ex, ey, ez + 0.0084 * s)) @ Matrix.Diagonal((1.0, 0.62, 1.0, 1.0)),
            verts=ret_p["verts"]
        )
        for v in ret_p["verts"]:
            for f in v.link_faces:
                f.material_index = eye_d_idx
                f.smooth = True

        # Defined sculpted eyebrow arch right over the brow ridge
        brow_pts = [
            (side_sign * 0.011 * s, 0.150 * s, 0.110 * s),
            (side_sign * 0.030 * s, 0.154 * s, 0.107 * s),
            (side_sign * 0.050 * s, 0.148 * s, 0.092 * s),
        ]
        bm_cyl_g(bm, brow_pts[0], brow_pts[1], 0.0052 * s, 0.0055 * s, segs=6, mat_idx=hair_idx)
        bm_cyl_g(bm, brow_pts[1], brow_pts[2], 0.0055 * s, 0.0038 * s, segs=6, mat_idx=hair_idx)

    # Sculpted nose tip & bridge reinforcement for crisp front & 3/4 profile
    nose_rings = [
        ellipse_ring(0.0, 0.138 * s, 0.104 * s, 0.008 * s, 0.008 * s, segs=10),
        ellipse_ring(0.0, 0.116 * s, 0.114 * s, 0.011 * s, 0.012 * s, segs=10),
        ellipse_ring(0.0, 0.098 * s, 0.120 * s, 0.016 * s, 0.014 * s, segs=10),
        ellipse_ring(0.0, 0.089 * s, 0.110 * s, 0.014 * s, 0.009 * s, segs=10),
    ]
    bm_add_loft(bm, nose_rings, mat_idx=skin_idx, cap_start=True, cap_end=True)

    # Subtle mouth line contour for human expression
    bm_cyl_g(
        bm,
        (-0.022 * s, 0.070 * s, 0.098 * s),
        (+0.022 * s, 0.070 * s, 0.098 * s),
        0.0030 * s, 0.0030 * s, segs=6, mat_idx=eye_d_idx
    )

    # Optional sculpted mustache (Machinist)
    if has_mustache:
        for side_sign in (-1.0, 1.0):
            bm_cyl_g(
                bm,
                (0.0, 0.084 * s, 0.104 * s),
                (side_sign * 0.032 * s, 0.075 * s, 0.094 * s),
                0.0088 * s, 0.0056 * s, segs=8, mat_idx=hair_idx
            )

    # Optional trimmed work beard (Packer)
    if has_beard:
        beard_rings = [
            ellipse_ring(0.0, 0.036 * s, 0.016 * s, 0.058 * s, 0.076 * s, segs=18),
            ellipse_ring(0.0, 0.056 * s, 0.020 * s, 0.072 * s, 0.089 * s, segs=18),
            ellipse_ring(0.0, 0.072 * s, 0.015 * s, 0.077 * s, 0.090 * s, segs=18),
        ]
        for ring in beard_rings:
            for k in range(len(ring)):
                px, py, pz = ring[k]
                if pz < 0.012 * s:
                    ring[k] = (px * 0.85, py, pz * 0.35)
        bm_add_loft(bm, beard_rings, mat_idx=hair_idx, cap_start=True, cap_end=True)

    # Sideburn & back hair mass beneath cap/beanie
    hair_rings = [
        ellipse_ring(0.0, 0.112 * s, -0.018 * s, 0.076 * s, 0.082 * s, segs=18),
        ellipse_ring(0.0, 0.148 * s, -0.014 * s, 0.085 * s, 0.096 * s, segs=18),
        ellipse_ring(0.0, 0.192 * s, -0.008 * s, 0.084 * s, 0.100 * s, segs=18),
        ellipse_ring(0.0, 0.230 * s, -0.010 * s, 0.056 * s, 0.068 * s, segs=18),
    ]
    for r_i, ring in enumerate(hair_rings):
        for k in range(len(ring)):
            px, py, pz = ring[k]
            # Keep face clear on front (+Z)
            if pz > 0.032 * s and r_i < 2:
                ring[k] = (px * 0.96, py, 0.030 * s)
    bm_add_loft(bm, hair_rings, mat_idx=hair_idx, cap_start=True, cap_end=True)

    if has_ponytail:
        tail_rings = [
            ellipse_ring(0.0, 0.120 * s, -0.105 * s, 0.022 * s, 0.022 * s, segs=10),
            ellipse_ring(0.0, 0.090 * s, -0.132 * s, 0.028 * s, 0.025 * s, segs=10),
            ellipse_ring(0.0, 0.045 * s, -0.138 * s, 0.022 * s, 0.020 * s, segs=10),
            ellipse_ring(0.0, 0.005 * s, -0.132 * s, 0.010 * s, 0.010 * s, segs=10),
        ]
        bm_add_loft(bm, tail_rings, mat_idx=hair_idx, cap_start=True, cap_end=True)


def add_knit_beanie(bm, mat_idx, s=1.0):
    """Sculpted folded-cuff knit work beanie sitting naturally over upper cranium."""
    # Thick folded cuff band
    cuff = [
        ellipse_ring(0.0, 0.158 * s, -0.004 * s, 0.091 * s, 0.109 * s, segs=22, rot_x=-0.16),
        ellipse_ring(0.0, 0.180 * s, -0.006 * s, 0.093 * s, 0.111 * s, segs=22, rot_x=-0.16),
        ellipse_ring(0.0, 0.198 * s, -0.008 * s, 0.090 * s, 0.107 * s, segs=22, rot_x=-0.16),
    ]
    bm_add_loft(bm, cuff, mat_idx=mat_idx, cap_start=True, cap_end=True, uv_u_scale=2.0, uv_v_scale=0.5)
    # Rounded dome crown
    crown = [
        ellipse_ring(0.0, 0.192 * s, -0.008 * s, 0.088 * s, 0.105 * s, segs=22, rot_x=-0.14),
        ellipse_ring(0.0, 0.222 * s, -0.012 * s, 0.079 * s, 0.094 * s, segs=22, rot_x=-0.12),
        ellipse_ring(0.0, 0.246 * s, -0.014 * s, 0.056 * s, 0.068 * s, segs=22, rot_x=-0.08),
        ellipse_ring(0.0, 0.258 * s, -0.014 * s, 0.022 * s, 0.026 * s, segs=22),
    ]
    bm_add_loft(bm, crown, mat_idx=mat_idx, cap_start=False, cap_end=True, uv_u_scale=2.0, uv_v_scale=1.0)


def add_baseball_cap(bm, cap_idx, s=1.0, backward=False):
    """Structured 6-panel baseball cap with realistic curved visor."""
    dir_z = -1.0 if backward else 1.0
    crown = [
        ellipse_ring(0.0, 0.162 * s, -0.004 * s, 0.088 * s, 0.106 * s, segs=22, rot_x=-0.08 * dir_z),
        ellipse_ring(0.0, 0.192 * s, -0.006 * s, 0.087 * s, 0.105 * s, segs=22, rot_x=-0.06 * dir_z),
        ellipse_ring(0.0, 0.224 * s, -0.009 * s, 0.075 * s, 0.090 * s, segs=22),
        ellipse_ring(0.0, 0.244 * s, -0.010 * s, 0.044 * s, 0.054 * s, segs=22),
        ellipse_ring(0.0, 0.251 * s, -0.010 * s, 0.012 * s, 0.014 * s, segs=22),
    ]
    bm_add_loft(bm, crown, mat_idx=cap_idx, cap_start=True, cap_end=True)
    # Top button
    bm_box_g(bm, (0.0, 0.254 * s, -0.010 * s), (0.014 * s, 0.007 * s, 0.014 * s), mat_idx=cap_idx, bevel=0.003)
    # Curved visor brim (lofted arc)
    brim_rings = []
    for k, (d_fwd, half_w, drop_y, thick) in enumerate([
        (0.075, 0.082, 0.165, 0.008),
        (0.118, 0.078, 0.158, 0.007),
        (0.158, 0.062, 0.150, 0.0055),
        (0.176, 0.036, 0.146, 0.004),
    ]):
        ring = []
        n_b = 12
        for i in range(n_b):
            th = 2.0 * math.pi * i / n_b
            bx = half_w * math.cos(th)
            # Downward curve across width (classic curved bill)
            arch = -0.014 * ((bx / max(half_w, 1e-4)) ** 2)
            by = drop_y + arch + (thick * 0.5) * math.sin(th)
            bz = dir_z * (d_fwd + 0.014 * (1.0 - (bx / max(half_w, 1e-4)) ** 2))
            ring.append((bx * s, by * s, bz * s))
        brim_rings.append(ring)
    bm_add_loft(bm, brim_rings, mat_idx=cap_idx, cap_start=True, cap_end=True)


def add_safety_glasses(bm, frame_idx, lens_idx, s=1.0):
    """Wraparound industrial safety glasses resting cleanly on nose bridge and temples."""
    # Lenses (left and right slight wrap curve)
    for side_sign in (-1.0, 1.0):
        bm_box_g(
            bm,
            (side_sign * 0.033 * s, 0.132 * s, 0.109 * s),
            (0.044 * s, 0.028 * s, 0.005 * s),
            rot_euler_g=(0.0, -side_sign * 0.24, 0.0),
            mat_idx=lens_idx, bevel=0.002
        )
        # Top brow frame bar
        bm_box_g(
            bm,
            (side_sign * 0.033 * s, 0.146 * s, 0.110 * s),
            (0.048 * s, 0.006 * s, 0.007 * s),
            rot_euler_g=(0.0, -side_sign * 0.24, 0.0),
            mat_idx=frame_idx, bevel=0.0015
        )
        # Temple arms back over ears
        bm_cyl_g(
            bm,
            (side_sign * 0.058 * s, 0.141 * s, 0.098 * s),
            (side_sign * 0.083 * s, 0.140 * s, -0.008 * s),
            0.0038 * s, 0.0032 * s, segs=6, mat_idx=frame_idx
        )
    # Nose bridge
    bm_box_g(bm, (0.0, 0.143 * s, 0.114 * s), (0.022 * s, 0.006 * s, 0.007 * s), mat_idx=frame_idx, bevel=0.001)


def build_work_boot(bm, side_x, toe_yaw, boot_idx, sole_idx, metal_idx):
    """Detailed steel-toe work boot with lugged outsole, vamp, toe cap, and ankle shaft."""
    c_y, s_y = math.cos(toe_yaw), math.sin(toe_yaw)

    def xform(lx, ly, lz):
        wx = side_x + lx * c_y + lz * s_y
        wz = -lx * s_y + lz * c_y
        return (wx, ly, wz)

    # 1. Lugged rubber outsole (y = 0.000 to 0.026)
    sole_rings = []
    for y_s, w_sc, l_sc in [(0.000, 0.96, 0.98), (0.012, 1.02, 1.01), (0.026, 0.98, 0.99)]:
        ring = []
        for i in range(16):
            th = 2.0 * math.pi * i / 16
            lx = 0.056 * w_sc * math.cos(th)
            # Wider forefoot, narrower heel
            lz = (0.148 * l_sc if math.sin(th) > 0 else 0.105 * l_sc) * math.sin(th) + 0.032
            if math.sin(th) < -0.1:
                lx *= 0.82
            ring.append(xform(lx, y_s, lz))
        sole_rings.append(ring)
    bm_add_loft(bm, sole_rings, mat_idx=sole_idx, cap_start=True, cap_end=True)

    # 2. Leather upper (toe cap -> vamp -> ankle shaft, y = 0.024 to 0.175)
    upper_rings = []
    for y_u, rx, z_front, z_back, z_off in [
        (0.024, 0.054, 0.142, 0.098, 0.030),
        (0.055, 0.052, 0.132, 0.094, 0.026),
        (0.088, 0.049, 0.088, 0.088, 0.012),
        (0.125, 0.050, 0.062, 0.066, 0.002),
        (0.172, 0.054, 0.058, 0.060, 0.000),
    ]:
        ring = []
        for i in range(16):
            th = 2.0 * math.pi * i / 16
            lx = rx * math.cos(th)
            lz = (z_front if math.sin(th) > 0 else z_back) * math.sin(th) + z_off
            ring.append(xform(lx, y_u, lz))
        upper_rings.append(ring)
    bm_add_loft(bm, upper_rings, mat_idx=boot_idx, cap_start=True, cap_end=True)

    # Brass lace eyelets along instep
    for k in range(3):
        ey = 0.098 + k * 0.022
        ez = 0.072 - k * 0.008
        for s_e in (-1.0, 1.0):
            p = xform(s_e * 0.024, ey, ez)
            bm_box_g(bm, p, (0.007, 0.007, 0.007), rot_euler_g=(0, toe_yaw, 0), mat_idx=metal_idx)


def build_anatomical_body(bm, cfg, mat_idx_map):
    """
    Build grounded lower body + sculpted torso + layered workwear for one worker archetype.
    Returns exact anchor coords in glTF Y-up space: head_pivot, shoulder_l, shoulder_r.
    """
    h = cfg["height_scale"]   # ~0.96 - 1.04
    w = cfg["build_scale"]    # ~0.94 - 1.12 (broadness)

    pants_i = mat_idx_map[cfg["pants_mat"]]
    shirt_i = mat_idx_map[cfg["shirt_mat"]]
    boot_i = mat_idx_map[cfg["boot_mat"]]
    sole_i = mat_idx_map["rubber_sole"]
    belt_i = mat_idx_map["leather_apron"]
    buckle_i = mat_idx_map["brass_buckle"]
    metal_i = mat_idx_map["dark_metal"]

    # 1. Both Work Boots planted firmly on y=0.0
    stance_x = 0.115 * w
    build_work_boot(bm, +stance_x, +0.11, boot_i, sole_i, buckle_i)
    build_work_boot(bm, -stance_x, -0.11, boot_i, sole_i, buckle_i)

    # 2. Sculpted Work Trousers / Jeans (both legs with organic knee & calf drape)
    for side_sign in (-1.0, 1.0):
        leg_rings = []
        # (y, cx_ratio, cz, rx, rz)
        leg_prof = [
            (0.115 * h, 1.00, 0.002, 0.070 * w, 0.074 * w),  # cuffed hem over boot
            (0.240 * h, 0.98, -0.006, 0.076 * w, 0.080 * w), # lower calf
            (0.380 * h, 0.96, -0.008, 0.084 * w, 0.088 * w), # upper calf
            (0.500 * h, 0.94,  0.008, 0.082 * w, 0.086 * w), # slight forward knee bend
            (0.650 * h, 0.91,  0.004, 0.095 * w, 0.099 * w), # mid thigh
            (0.800 * h, 0.84,  0.000, 0.104 * w, 0.108 * w), # upper thigh
            (0.900 * h, 0.72, -0.004, 0.102 * w, 0.106 * w), # hip junction
        ]
        for (ly, cxr, cz, rx, rz) in leg_prof:
            leg_rings.append(ellipse_ring(side_sign * stance_x * cxr, ly, cz, rx, rz, segs=16))
        bm_add_loft(bm, leg_rings, mat_idx=pants_i, cap_start=True, cap_end=True, uv_u_scale=1.5, uv_v_scale=2.2)

        # Cargo pockets on thighs for packer
        if cfg.get("cargo_pockets"):
            bm_box_g(
                bm,
                (side_sign * (stance_x * 0.92 + 0.095 * w), 0.62 * h, 0.006),
                (0.028 * w, 0.155 * h, 0.115 * w),
                rot_euler_g=(0.0, 0.0, side_sign * 0.06),
                mat_idx=pants_i, bevel=0.008
            )

    # 3. Sculpted Pelvis & Waistband
    pelvis_rings = [
        ellipse_ring(0.0, 0.835 * h, -0.004, 0.168 * w, 0.114 * w, segs=22),
        ellipse_ring(0.0, 0.915 * h, -0.004, 0.184 * w, 0.124 * w, segs=22),
        ellipse_ring(0.0, 0.985 * h,  0.000, 0.178 * w, 0.122 * w, segs=22),
    ]
    bm_add_loft(bm, pelvis_rings, mat_idx=pants_i, cap_start=True, cap_end=True, uv_u_scale=2.0, uv_v_scale=0.6)

    # Work Belt + Brass Buckle
    belt_rings = [
        ellipse_ring(0.0, 0.962 * h, 0.001, 0.182 * w, 0.126 * w, segs=22),
        ellipse_ring(0.0, 1.002 * h, 0.001, 0.182 * w, 0.126 * w, segs=22),
    ]
    bm_add_loft(bm, belt_rings, mat_idx=belt_i, cap_start=True, cap_end=True)
    bm_box_g(bm, (0.0, 0.982 * h, 0.129 * w), (0.056 * w, 0.044 * h, 0.016), mat_idx=buckle_i, bevel=0.003)

    # 4. Sculpted Anatomical Torso (Waist -> Chest -> Broad Sloped Shoulders -> Trapezius -> Collar)
    torso_prof = [
        (0.955 * h, 0.000, 0.174 * w, 0.120 * w, 0.000, 0.000),  # shirt hem
        (1.045 * h, 0.004, 0.168 * w, 0.122 * w, 0.006, 0.004),  # waist taper
        (1.155 * h, 0.008, 0.188 * w, 0.130 * w, 0.014, 0.007),  # lower ribs
        (1.275 * h, 0.010, 0.214 * w, 0.136 * w, 0.020, 0.009),  # broad chest / pectorals
        (1.360 * h, 0.004, 0.224 * w, 0.126 * w, 0.012, 0.006),  # natural shoulder line
        (1.418 * h, -0.002, 0.176 * w, 0.104 * w, 0.000, 0.004), # sloped trapezius
        (1.460 * h, -0.005, 0.108 * w, 0.082 * w, 0.000, 0.002), # upper trapezius
        (1.486 * h, -0.006, 0.074 * w, 0.070 * w, 0.000, 0.000), # shirt collar opening
    ]
    torso_rings = []
    for (ty, tz, rx, rz, pec, spine) in torso_prof:
        def t_deform(th, lx, ly, lz, pec=pec, spine=spine):
            if math.sin(th) > 0.25 and pec > 0.0:
                ang = abs(math.atan2(math.cos(th), math.sin(th)))
                p_bump = math.exp(-(((ang - 0.52) / 0.34) ** 2))
                lz += pec * p_bump
            if math.sin(th) < -0.5 and spine > 0.0:
                ang_b = abs(math.atan2(math.cos(th), -math.sin(th)))
                lz += spine * math.exp(-((ang_b / 0.22) ** 2))
            return lx, ly, lz
        torso_rings.append(ellipse_ring(0.0, ty, tz, rx, rz, segs=24, deform_fn=t_deform))
    bm_add_loft(bm, torso_rings, mat_idx=shirt_i, cap_start=True, cap_end=True, uv_u_scale=2.2, uv_v_scale=1.6)

    # Folded collar or hoodie hood
    if cfg.get("has_hood"):
        hood_rings = [
            ellipse_ring(0.0, 1.445 * h, -0.036, 0.118 * w, 0.095 * w, segs=18, rot_x=0.35),
            ellipse_ring(0.0, 1.490 * h, -0.056, 0.122 * w, 0.096 * w, segs=18, rot_x=0.45),
            ellipse_ring(0.0, 1.522 * h, -0.076, 0.104 * w, 0.076 * w, segs=18, rot_x=0.55),
        ]
        bm_add_loft(bm, hood_rings, mat_idx=shirt_i, cap_start=True, cap_end=True)
        # Inner V-neck tee nestled cleanly inside unzipped collar
        if cfg.get("inner_tee_mat"):
            tee_i = mat_idx_map[cfg["inner_tee_mat"]]
            tee_rings = [
                ellipse_ring(0.0, 1.33 * h, 0.045 * w, 0.052 * w, 0.088 * w, segs=14),
                ellipse_ring(0.0, 1.43 * h, 0.020 * w, 0.068 * w, 0.084 * w, segs=14),
                ellipse_ring(0.0, 1.472 * h, -0.002, 0.070 * w, 0.070 * w, segs=14),
            ]
            bm_add_loft(bm, tee_rings, mat_idx=tee_i, cap_start=True, cap_end=True)
            # Center zipper strip cleanly down front chest
            bm_box_g(bm, (0.0, 1.155 * h, 0.146 * w), (0.011, 0.35 * h, 0.010), mat_idx=metal_i)
            # Front hoodie kangaroo pockets
            for side_sign in (-1.0, 1.0):
                bm_box_g(
                    bm,
                    (side_sign * 0.086 * w, 1.055 * h, 0.124 * w),
                    (0.105 * w, 0.105 * h, 0.018),
                    rot_euler_g=(0.0, -side_sign * 0.28, 0.0),
                    mat_idx=shirt_i, bevel=0.007
                )
    else:
        col_rings = [
            ellipse_ring(0.0, 1.468 * h, -0.004, 0.086 * w, 0.080 * w, segs=20),
            ellipse_ring(0.0, 1.500 * h, -0.008, 0.082 * w, 0.076 * w, segs=20),
        ]
        bm_add_loft(bm, col_rings, mat_idx=shirt_i, cap_start=True, cap_end=True)
        bm_box_g(bm, (0.0, 1.22 * h, 0.144 * w), (0.024, 0.42 * h, 0.010), mat_idx=shirt_i, bevel=0.003)
        for side_sign in (-1.0, 1.0):
            bm_box_g(
                bm,
                (side_sign * 0.096 * w, 1.285 * h, 0.142 * w),
                (0.080 * w, 0.092 * h, 0.014),
                rot_euler_g=(0.0, -side_sign * 0.28, 0.0),
                mat_idx=shirt_i, bevel=0.005
            )

    # 5. Archetype-Specific Layered Gear
    # A) Classic Front Leather Shop Bib Apron (leaves slate-blue Dickies shirt collar & shoulders clearly visible!)
    if cfg.get("has_leather_apron"):
        apron_i = mat_idx_map["leather_apron"]
        # Curved front bib sheet (open in back, strapped over shoulders)
        bib_specs = [
            (0.76 * h, 0.185 * w, 0.148 * w, 0.016),
            (0.96 * h, 0.175 * w, 0.146 * w, 0.016),
            (1.14 * h, 0.142 * w, 0.156 * w, 0.015),
            (1.29 * h, 0.118 * w, 0.158 * w, 0.014),
        ]
        bib_rings = []
        for (by, hw, z_ctr, thick) in bib_specs:
            # Flat curved ribbon cross-section across the front chest/waist
            ring = []
            n_arc = 10
            for i in range(n_arc):
                u = (i / (n_arc - 1)) * 2.0 - 1.0  # -1..+1
                px = u * hw
                curve_z = z_ctr - (u * u) * (hw * 0.34)
                ring.append((px, by, curve_z + thick * 0.5))
            for i in range(n_arc - 1, -1, -1):
                u = (i / (n_arc - 1)) * 2.0 - 1.0
                px = u * hw
                curve_z = z_ctr - (u * u) * (hw * 0.34)
                ring.append((px, by, curve_z - thick * 0.5))
            bib_rings.append(ring)
        bm_add_loft(bm, bib_rings, mat_idx=apron_i, cap_start=True, cap_end=True, uv_u_scale=1.4, uv_v_scale=1.4)
        # Front leather waist pouch + chest pocket + shoulder harness straps + brass grommets
        bm_box_g(bm, (0.0, 0.94 * h, 0.157 * w), (0.195 * w, 0.115 * h, 0.022), mat_idx=apron_i, bevel=0.006)
        bm_box_g(bm, (0.0, 1.21 * h, 0.165 * w), (0.102 * w, 0.075 * h, 0.016), mat_idx=apron_i, bevel=0.005)
        for side_sign in (-1.0, 1.0):
            bm_cyl_g(
                bm,
                (side_sign * 0.095 * w, 1.285 * h, 0.145 * w),
                (side_sign * 0.102 * w, 1.445 * h, 0.022 * w),
                0.012, 0.012, segs=8, mat_idx=apron_i
            )
            bm_cyl_g(
                bm,
                (side_sign * 0.102 * w, 1.445 * h, 0.022 * w),
                (side_sign * 0.096 * w, 1.12 * h, -0.128 * w),
                0.012, 0.012, segs=8, mat_idx=apron_i
            )
            bm_box_g(bm, (side_sign * 0.094 * w, 1.275 * h, 0.156 * w), (0.014, 0.014, 0.010), mat_idx=buckle_i)

    # B) Carpenter Multi-Pocket Leather Tool Pouch Belt
    if cfg.get("has_tool_pouch"):
        tan_i = mat_idx_map["leather_tan"]
        for side_sign in (-1.0, 1.0):
            bm_box_g(
                bm,
                (side_sign * 0.194 * w, 0.92 * h, 0.045 * w),
                (0.066 * w, 0.170 * h, 0.132 * w),
                rot_euler_g=(0.0, -side_sign * 0.18, side_sign * 0.08),
                mat_idx=tan_i, bevel=0.010
            )
            bm_box_g(
                bm,
                (side_sign * 0.222 * w, 0.90 * h, 0.055 * w),
                (0.040 * w, 0.112 * h, 0.095 * w),
                rot_euler_g=(0.0, -side_sign * 0.18, side_sign * 0.08),
                mat_idx=tan_i, bevel=0.008
            )
        bm_box_g(bm, (-0.16 * w, 0.94 * h, -0.115 * w), (0.048, 0.055, 0.032), mat_idx=metal_i, bevel=0.004)

    # C) Hi-Vis Safety-Lime Utility Vest cleanly proud of navy hoodie (ZERO clipping!)
    if cfg.get("has_hivis_vest"):
        vest_i = mat_idx_map["hivis_lime"]
        stripe_i = mat_idx_map["hivis_stripe"]
        vest_rings = [
            ellipse_ring(0.0, 0.985 * h, 0.004, 0.196 * w, 0.144 * w, segs=24),
            ellipse_ring(0.0, 1.135 * h, 0.010, 0.214 * w, 0.158 * w, segs=24),
            ellipse_ring(0.0, 1.275 * h, 0.012, 0.236 * w, 0.166 * w, segs=24),
            ellipse_ring(0.0, 1.365 * h, 0.006, 0.226 * w, 0.150 * w, segs=24),
        ]
        bm_add_loft(bm, vest_rings, mat_idx=vest_i, cap_start=True, cap_end=True, uv_u_scale=2.0, uv_v_scale=1.2)
        # Clean horizontal reflective safety stripe cleanly offset outside vest
        band_rings = [
            ellipse_ring(0.0, 1.068 * h, 0.007, 0.212 * w, 0.158 * w, segs=24),
            ellipse_ring(0.0, 1.118 * h, 0.009, 0.220 * w, 0.164 * w, segs=24),
        ]
        bm_add_loft(bm, band_rings, mat_idx=stripe_i, cap_start=False, cap_end=False)
        # Second upper chest horizontal safety stripe (classic ANSI Class-2 layout, hugs vest cleanly!)
        band2_rings = [
            ellipse_ring(0.0, 1.245 * h, 0.011, 0.236 * w, 0.168 * w, segs=24),
            ellipse_ring(0.0, 1.288 * h, 0.011, 0.240 * w, 0.168 * w, segs=24),
        ]
        bm_add_loft(bm, band2_rings, mat_idx=stripe_i, cap_start=False, cap_end=False)
        bm_box_g(bm, (0.0, 1.18 * h, 0.169 * w), (0.012, 0.34 * h, 0.006), mat_idx=metal_i)
        bm_box_g(
            bm,
            (0.095 * w, 1.18 * h, 0.165 * w),
            (0.056 * w, 0.062 * h, 0.008),
            rot_euler_g=(0.0, -0.28, 0.0),
            mat_idx=metal_i, bevel=0.002
        )

    anchors = {
        "head": (0.0, 1.495 * h, -0.004),
        "arm_l": (+0.192 * w, 1.372 * h, 0.002),
        "arm_r": (-0.192 * w, 1.372 * h, 0.002),
    }
    return anchors


def build_arm_meshes(parent_worker, side_sign, shoulder_pos, cfg, mat_list, mat_idx_map):
    """
    Build seamless articulated arm hierarchy:
      arm_l / arm_r (pivoted inside shoulder socket for organic silhouette)
        -> sculpted deltoid + upper_arm sleeve overlapping seamlessly into torso
        -> forearm_l / forearm_r (pivoted at elbow with smooth sleeve overlap)
             -> forearm + sculpted hand + curled fingers + optional held tool!
    """
    h = cfg["height_scale"]
    w = cfg["build_scale"]
    tag = "l" if side_sign > 0 else "r"

    arm_pivot = make_empty("arm_" + tag, parent=parent_worker, loc_g=shoulder_pos)

    sleeve_i = mat_idx_map[cfg["shirt_mat"]]
    skin_i = mat_idx_map[cfg["skin_mat"]]
    hand_i = mat_idx_map[cfg["glove_mat"]] if cfg.get("glove_mat") else skin_i
    rolled = bool(cfg.get("rolled_sleeves"))

    # Upper arm flows down diagonally out of trapezius with smooth rounded deltoid cap
    elbow_local = (side_sign * 0.072 * w, -0.278 * h, 0.014)
    bm_up = bmesh.new()
    up_prof = [
        (-side_sign * 0.042 * w,  0.042 * h, 0.000, 0.038 * w, 0.052 * w),  # blends seamlessly into trapezius
        ( side_sign * 0.008 * w,  0.018 * h, 0.002, 0.056 * w, 0.064 * w),  # smooth sloped shoulder
        ( side_sign * 0.040 * w, -0.034 * h, 0.004, 0.060 * w, 0.062 * w),  # rounded deltoid
        ( side_sign * 0.052 * w, -0.115 * h, 0.007, 0.056 * w, 0.057 * w),  # upper bicep
        ( side_sign * 0.062 * w, -0.200 * h, 0.010, 0.052 * w, 0.053 * w),  # lower bicep
        (elbow_local[0], elbow_local[1] - 0.024 * h, elbow_local[2], 0.047 * w, 0.048 * w),  # overlap elbow joint!
    ]
    up_rings = [ellipse_ring(px, py, pz, rx, rz, segs=14) for (px, py, pz, rx, rz) in up_prof]
    bm_add_loft(bm_up, up_rings, mat_idx=sleeve_i, cap_start=True, cap_end=True, uv_u_scale=1.2, uv_v_scale=1.2)
    if rolled:
        cuff_rings = [
            ellipse_ring(side_sign * 0.066 * w, -0.220 * h, 0.012, 0.059 * w, 0.060 * w, segs=14),
            ellipse_ring(side_sign * 0.070 * w, -0.268 * h, 0.014, 0.058 * w, 0.059 * w, segs=14),
        ]
        bm_add_loft(bm_up, cuff_rings, mat_idx=sleeve_i, cap_start=True, cap_end=True)

    finalize_mesh_obj(f"{cfg['name']}_upper_{tag}", bm_up, mat_list, parent=arm_pivot, subsurf=1)

    # Forearm pivot nested under arm_pivot at exact elbow joint (starts slightly above elbow for seamless bend!)
    forearm_pivot = make_empty("forearm_" + tag, parent=arm_pivot, loc_g=elbow_local)
    bm_fa = bmesh.new()
    fa_mat = skin_i if rolled else sleeve_i

    wrist_pos = (-side_sign * 0.014, -0.245 * h, 0.098 * h)
    fa_prof = [
        (0.0,  0.030 * h, -0.008, 0.049 * w, 0.050 * w),  # seamless overlap inside elbow sleeve
        (0.0, -0.010 * h,  0.006, 0.050 * w, 0.051 * w),  # elbow bulge
        (-side_sign * 0.004, -0.080 * h, 0.034 * h, 0.046 * w, 0.047 * w),
        (-side_sign * 0.009, -0.168 * h, 0.068 * h, 0.039 * w, 0.040 * w),
        (wrist_pos[0], wrist_pos[1], wrist_pos[2], 0.034 * w, 0.035 * w),
    ]
    fa_rings = [ellipse_ring(px, py, pz, rx, rz, segs=14, rot_x=0.35) for (px, py, pz, rx, rz) in fa_prof]
    bm_add_loft(bm_fa, fa_rings, mat_idx=fa_mat, cap_start=True, cap_end=True, uv_u_scale=1.0, uv_v_scale=1.0)

    # Sculpted Hand (palm + articulated thumb + 4 curled fingers gripping forward/inward)
    wx, wy, wz = wrist_pos
    palm_rings = [
        ellipse_ring(wx, wy, wz, 0.030 * w, 0.032 * w, segs=12, rot_x=0.45),
        ellipse_ring(wx, wy - 0.048 * h, wz + 0.028 * h, 0.022 * w, 0.042 * w, segs=12, rot_x=0.45),
        ellipse_ring(wx, wy - 0.088 * h, wz + 0.048 * h, 0.018 * w, 0.038 * w, segs=12, rot_x=0.45),
    ]
    bm_add_loft(bm_fa, palm_rings, mat_idx=hand_i, cap_start=True, cap_end=True)

    # Thumb + 4 articulated curled fingers
    bm_cyl_g(
        bm_fa,
        (wx - side_sign * 0.012, wy - 0.032 * h, wz + 0.038 * h),
        (wx - side_sign * 0.030, wy - 0.068 * h, wz + 0.068 * h),
        0.011 * w, 0.009 * w, segs=8, mat_idx=hand_i
    )
    for fi in range(4):
        fz_off = (fi - 1.5) * 0.016 * w
        p_knuckle = (wx, wy - 0.082 * h, wz + 0.046 * h + fz_off)
        p_mid = (wx - side_sign * 0.014, wy - 0.114 * h, wz + 0.060 * h + fz_off)
        p_tip = (wx - side_sign * 0.028, wy - 0.106 * h, wz + 0.052 * h + fz_off)
        bm_cyl_g(bm_fa, p_knuckle, p_mid, 0.0085 * w, 0.0075 * w, segs=6, mat_idx=hand_i)
        bm_cyl_g(bm_fa, p_mid, p_tip, 0.0075 * w, 0.0062 * w, segs=6, mat_idx=hand_i)

    # Archetype-specific held tool in right hand (side_sign < 0)
    if side_sign < 0:
        tool = cfg.get("held_tool")
        steel_i = mat_idx_map["steel_tool"]
        dark_i = mat_idx_map["dark_metal"]
        red_i = mat_idx_map["tool_red"]
        amber_i = mat_idx_map["tool_amber"]
        tape_i = mat_idx_map["tape_tan"]
        hx = wx + 0.018
        hy = wy - 0.095 * h
        hz = wz + 0.056 * h

        if tool == "caliper":
            # Stainless steel Vernier caliper / torque driver
            bm_box_g(bm_fa, (hx, hy, hz + 0.06), (0.012, 0.022, 0.22), mat_idx=steel_i, bevel=0.002)
            bm_box_g(bm_fa, (hx, hy + 0.025, hz + 0.14), (0.012, 0.058, 0.022), mat_idx=steel_i, bevel=0.002)
            bm_box_g(bm_fa, (hx, hy + 0.022, hz + 0.07), (0.014, 0.050, 0.024), mat_idx=dark_i, bevel=0.002)
        elif tool == "driver":
            # Cordless shop torque / impact driver
            bm_box_g(bm_fa, (hx, hy, hz), (0.032, 0.115, 0.042), rot_euler_g=(0.25, 0, 0), mat_idx=red_i, bevel=0.006)
            bm_box_g(bm_fa, (hx, hy - 0.068, hz - 0.01), (0.052, 0.042, 0.078), mat_idx=dark_i, bevel=0.006)
            bm_cyl_g(bm_fa, (hx, hy + 0.052, hz - 0.04), (hx, hy + 0.052, hz + 0.105), 0.026, 0.023, segs=12, mat_idx=red_i)
            bm_cyl_g(bm_fa, (hx, hy + 0.052, hz + 0.105), (hx, hy + 0.052, hz + 0.155), 0.016, 0.011, segs=10, mat_idx=steel_i)
        elif tool == "deburr":
            # Heavy carpenter deburring knife / hex driver
            bm_cyl_g(bm_fa, (hx, hy, hz - 0.04), (hx, hy, hz + 0.075), 0.016, 0.014, segs=10, mat_idx=amber_i)
            bm_cyl_g(bm_fa, (hx, hy, hz + 0.075), (hx, hy, hz + 0.175), 0.005, 0.003, segs=8, mat_idx=steel_i)
        elif tool == "tape_gun":
            # Packing tape dispenser with tan carton tape roll
            bm_box_g(bm_fa, (hx, hy, hz), (0.028, 0.10, 0.036), rot_euler_g=(0.2, 0, 0), mat_idx=red_i, bevel=0.005)
            bm_box_g(bm_fa, (hx, hy + 0.055, hz + 0.06), (0.058, 0.095, 0.11), mat_idx=red_i, bevel=0.005)
            bm_cyl_g(bm_fa, (hx - 0.026, hy + 0.065, hz + 0.045), (hx + 0.026, hy + 0.065, hz + 0.045), 0.052, 0.052, segs=16, mat_idx=tape_i)
            bm_box_g(bm_fa, (hx, hy + 0.035, hz + 0.12), (0.054, 0.024, 0.014), mat_idx=steel_i)

    finalize_mesh_obj(f"{cfg['name']}_forearm_{tag}", bm_fa, mat_list, parent=forearm_pivot, subsurf=1)
    return arm_pivot


def build_worker(cfg, mats):
    """Assemble one complete sculpted human day-laborer worker root."""
    mat_names = list(mats.keys())
    mat_list = [mats[k] for k in mat_names]
    mat_idx_map = {k: i for i, k in enumerate(mat_names)}

    root = make_empty(cfg["name"], loc_g=(0.0, 0.0, 0.0))

    # 1. Body (boots, sculpted pants, belt, sculpted torso, layered apron/vest/pouches)
    bm_body = bmesh.new()
    anchors = build_anatomical_body(bm_body, cfg, mat_idx_map)
    finalize_mesh_obj(cfg["name"] + "_body", bm_body, mat_list, parent=root, subsurf=1)

    # 2. Head Pivot (sculpted face/ears/eyes/hair + headwear + safety glasses)
    head_pivot = make_empty("head", parent=root, loc_g=anchors["head"])
    bm_head = bmesh.new()
    build_sculpted_head(
        bm_head,
        skin_idx=mat_idx_map[cfg["skin_mat"]],
        eye_w_idx=mat_idx_map["eye_white"],
        eye_d_idx=mat_idx_map["eye_dark"],
        hair_idx=mat_idx_map[cfg["hair_mat"]],
        head_scale=cfg.get("head_scale", 1.0),
        has_mustache=cfg.get("has_mustache", False),
        has_beard=cfg.get("has_beard", False),
        has_ponytail=cfg.get("has_ponytail", False),
    )
    hs = cfg.get("head_scale", 1.0)
    if cfg["headwear"] == "beanie":
        add_knit_beanie(bm_head, mat_idx_map[cfg["headwear_mat"]], s=hs)
    elif cfg["headwear"] == "cap":
        add_baseball_cap(bm_head, mat_idx_map[cfg["headwear_mat"]], s=hs, backward=cfg.get("cap_backward", False))

    if cfg.get("glasses") == "clear":
        add_safety_glasses(bm_head, mat_idx_map["glasses_frame"], mat_idx_map["glasses_clear"], s=hs)
    elif cfg.get("glasses") == "amber":
        add_safety_glasses(bm_head, mat_idx_map["glasses_frame"], mat_idx_map["glasses_amber"], s=hs)

    finalize_mesh_obj(cfg["name"] + "_head_mesh", bm_head, mat_list, parent=head_pivot, subsurf=1)

    # 3. Articulated Left & Right Arms (with nested forearm pivots)
    build_arm_meshes(root, +1.0, anchors["arm_l"], cfg, mat_list, mat_idx_map)
    build_arm_meshes(root, -1.0, anchors["arm_r"], cfg, mat_list, mat_idx_map)

    return root


# ---------------------------------------------------------------------------
# Detailed Folding Worktable + Tool Bin + Handheld Torque Driver Prop Pack
# ---------------------------------------------------------------------------
def build_prop_pack(mats):
    mat_names = list(mats.keys())
    mat_list = [mats[k] for k in mat_names]
    mi = {k: i for i, k in enumerate(mat_names)}

    # 1. Folding Worktable (1.08m x 0.56m x 0.75m)
    tbl_root = make_empty("prop_folding_table", loc_g=(0.0, 0.0, 0.0))
    bm_t = bmesh.new()
    # Blow-molded textured HDPE tabletop with beveled perimeter + under-rib apron
    bm_box_g(bm_t, (0.0, 0.742, 0.0), (1.08, 0.042, 0.56), mat_idx=mi["table_hdpe"], bevel=0.010)
    bm_box_g(bm_t, (0.0, 0.708, 0.0), (1.01, 0.030, 0.49), mat_idx=mi["dark_metal"], bevel=0.004)
    # Center folding hinge seam groove + carry handle on side
    bm_box_g(bm_t, (0.0, 0.744, 0.0), (0.006, 0.044, 0.562), mat_idx=mi["dark_metal"])
    # Charcoal ESD rubber work mat on top
    bm_box_g(bm_t, (0.0, 0.766, 0.03), (0.60, 0.008, 0.36), mat_idx=mi["esd_mat"], bevel=0.002)
    # Tubular powder-coated steel folding legs, wishbone braces, and rubber feet
    for sx in (-0.47, 0.47):
        for sz in (-0.21, 0.21):
            bm_cyl_g(bm_t, (sx, 0.018, sz), (sx * 0.96, 0.705, sz * 0.95), 0.013, 0.013, segs=10, mat_idx=mi["dark_metal"])
            bm_cyl_g(bm_t, (sx, 0.000, sz), (sx, 0.024, sz), 0.016, 0.015, segs=10, mat_idx=mi["rubber_sole"])
        # Side crossbar + diagonal locking strut
        bm_cyl_g(bm_t, (sx, 0.22, -0.21), (sx, 0.22, 0.21), 0.010, 0.010, segs=8, mat_idx=mi["dark_metal"])
        bm_cyl_g(bm_t, (sx, 0.22, 0.0), (sx * 0.52, 0.70, 0.0), 0.009, 0.009, segs=8, mat_idx=mi["dark_metal"])
    # Center longitudinal stability bar
    bm_cyl_g(bm_t, (-0.46, 0.22, 0.0), (0.46, 0.22, 0.0), 0.008, 0.008, segs=8, mat_idx=mi["dark_metal"])
    finalize_mesh_obj("prop_folding_table_mesh", bm_t, mat_list, parent=tbl_root, subsurf=0)

    # 2. Akro-Mils Ribbed Parts Tool Bin
    bin_root = make_empty("prop_tool_bin", loc_g=(0.0, 0.0, 0.0))
    bm_b = bmesh.new()
    bm_box_g(bm_b, (0.0, 0.048, -0.015), (0.21, 0.096, 0.14), mat_idx=mi["bin_blue"], bevel=0.006)
    bm_box_g(bm_b, (0.0, 0.028, 0.068), (0.20, 0.054, 0.045), rot_euler_g=(0.35, 0, 0), mat_idx=mi["bin_blue"], bevel=0.005)
    bm_box_g(bm_b, (0.0, 0.032, 0.092), (0.11, 0.030, 0.004), rot_euler_g=(0.35, 0, 0), mat_idx=mi["bin_label"])
    # Stacked billet aluminum inserts inside bin
    for bx in (-0.055, 0.0, 0.055):
        bm_cyl_g(bm_b, (bx, 0.06, -0.02), (bx, 0.115, -0.02), 0.020, 0.020, segs=12, mat_idx=mi["steel_tool"])
    finalize_mesh_obj("prop_tool_bin_mesh", bm_b, mat_list, parent=bin_root, subsurf=0)

    # 3. Standalone Handheld Calibrated Torque Driver
    drv_root = make_empty("prop_torque_driver", loc_g=(0.0, 0.0, 0.0))
    bm_d = bmesh.new()
    bm_box_g(bm_d, (0.0, 0.065, 0.0), (0.034, 0.12, 0.044), rot_euler_g=(0.18, 0, 0), mat_idx=mi["tool_amber"], bevel=0.006)
    bm_box_g(bm_d, (0.0, 0.018, -0.008), (0.054, 0.036, 0.082), mat_idx=mi["dark_metal"], bevel=0.005)
    bm_cyl_g(bm_d, (0.0, 0.128, -0.045), (0.0, 0.128, 0.095), 0.026, 0.023, segs=12, mat_idx=mi["tool_amber"])
    bm_cyl_g(bm_d, (0.0, 0.128, 0.095), (0.0, 0.128, 0.155), 0.015, 0.010, segs=12, mat_idx=mi["steel_tool"])
    finalize_mesh_obj("prop_torque_driver_mesh", bm_d, mat_list, parent=drv_root, subsurf=0)

    return [tbl_root, bin_root, drv_root]


def render_preview_lineup(workers):
    """Optional Cycles quick studio proof render of all 4 sculpted workers side-by-side."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 640
    scene.render.filepath = PREVIEW_PNG

    # Spread workers along X temporarily for studio lineup shot
    orig_locs = [w.location.copy() for w in workers]
    for idx, w in enumerate(workers):
        w.location = g2b((idx - 1.5) * 0.92, 0.0, 0.0)

    # Studio backdrop & warm golden dawn key + cool fill
    world = bpy.data.worlds.new("PreviewWorld")
    scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.08, 0.10, 0.14, 1.0)
        bg.inputs["Strength"].default_value = 0.7

    key_d = bpy.data.lights.new("Key", "AREA")
    key_d.energy = 180.0
    key_d.color = (1.0, 0.88, 0.72)
    key_d.size = 2.4
    key_o = bpy.data.objects.new("Key", key_d)
    bpy.context.collection.objects.link(key_o)
    key_o.location = g2b(2.2, 2.5, 3.2)
    key_o.rotation_euler = (g2b(0.0, 1.1, 0.0) - key_o.location).to_track_quat("-Z", "Y").to_euler()

    rim_d = bpy.data.lights.new("Rim", "AREA")
    rim_d.energy = 110.0
    rim_d.color = (0.65, 0.80, 1.0)
    rim_d.size = 2.0
    rim_o = bpy.data.objects.new("Rim", rim_d)
    bpy.context.collection.objects.link(rim_o)
    rim_o.location = g2b(-2.4, 2.2, -2.0)
    rim_o.rotation_euler = (g2b(0.0, 1.1, 0.0) - rim_o.location).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("PreviewCam")
    cam_d.lens = 50.0
    cam_o = bpy.data.objects.new("PreviewCam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    cam_o.location = g2b(0.0, 1.18, 4.35)
    cam_o.rotation_euler = (g2b(0.0, 1.02, 0.0) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_o

    bpy.ops.render.render(write_still=True)

    # Restore exact (0,0,0) origins and remove temp studio lights/camera before GLB export
    for w, loc in zip(workers, orig_locs):
        w.location = loc
    for o in (key_o, rim_o, cam_o):
        bpy.data.objects.remove(o, do_unlink=True)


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
    sz_mb = os.path.getsize(OUT_GLB) / (1024.0 * 1024.0)
    print(f"[crew_workers] Exported {OUT_GLB} ({sz_mb:.2f} MB)")
    if sz_mb > 2.5:
        raise RuntimeError(f"crew_workers.glb exceeded 2.5 MB limit: {sz_mb:.2f} MB")


def main():
    reset_scene()
    mats = build_materials()

    worker_specs = [
        {
            "name": "worker_machinist",
            "height_scale": 0.99,     # ~1.78m (Carlos / Marek)
            "build_scale": 1.02,
            "head_scale": 1.00,
            "shirt_mat": "shirt_dickies",
            "pants_mat": "denim_indigo",
            "boot_mat": "boot_brown",
            "skin_mat": "skin_olive",
            "hair_mat": "hair_saltpepper",
            "headwear": "beanie",
            "headwear_mat": "beanie_dark",
            "glasses": "clear",
            "has_leather_apron": True,
            "has_mustache": True,
            "held_tool": "caliper",
        },
        {
            "name": "worker_mechanic",
            "height_scale": 1.01,     # ~1.81m (Devon / Jules)
            "build_scale": 0.99,
            "head_scale": 0.99,
            "shirt_mat": "hoodie_charcoal",
            "inner_tee_mat": "tee_heather",
            "pants_mat": "pants_mechanic",
            "boot_mat": "boot_black",
            "skin_mat": "skin_deep",
            "hair_mat": "hair_dark",
            "headwear": "cap",
            "headwear_mat": "cap_charcoal",
            "glove_mat": "glove_nitrile",
            "has_hood": True,
            "held_tool": "driver",
        },
        {
            "name": "worker_carpenter",
            "height_scale": 0.96,     # ~1.74m (Hector / Elena)
            "build_scale": 0.96,
            "head_scale": 0.98,
            "shirt_mat": "flannel_rust",
            "pants_mat": "canvas_duck",
            "boot_mat": "boot_brown",
            "skin_mat": "skin_bronze",
            "hair_mat": "hair_dark",
            "headwear": "beanie",
            "headwear_mat": "beanie_olive",
            "glasses": "amber",
            "rolled_sleeves": True,
            "has_tool_pouch": True,
            "has_ponytail": True,
            "held_tool": "deburr",
        },
        {
            "name": "worker_packer",
            "height_scale": 1.03,     # ~1.84m (Big Ray / Toby)
            "build_scale": 1.12,
            "head_scale": 1.03,
            "shirt_mat": "hoodie_navy",
            "pants_mat": "cargo_dark",
            "boot_mat": "boot_black",
            "skin_mat": "skin_fair",
            "hair_mat": "hair_brown",
            "headwear": "beanie",
            "headwear_mat": "beanie_dark",
            "glove_mat": "glove_leather",
            "has_hood": True,
            "has_hivis_vest": True,
            "cargo_pockets": True,
            "has_beard": True,
            "held_tool": "tape_gun",
        },
    ]

    workers = [build_worker(spec, mats) for spec in worker_specs]
    props = build_prop_pack(mats)

    if os.environ.get("EPIPHANY_RENDER_CREW_PREVIEW") == "1":
        for p in props:
            p.hide_render = True
            for ch in p.children_recursive:
                ch.hide_render = True
        render_preview_lineup(workers)
        for p in props:
            p.hide_render = False
            for ch in p.children_recursive:
                ch.hide_render = False

    export_glb()


if __name__ == "__main__":
    main()
