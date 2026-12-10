#!/usr/bin/env python3
"""
Epiphany Act 2: Sculpted Realistic Human Day-Laborer Crew, Executive Investors & Prop Pack (Blender 5.2 LTS)

Exports (relative to repo root):
  - assets/crew_workers.glb (Draco-compressed, <= 2.5 MB)
  - Optional Cycles lineup render when EPIPHANY_RENDER_CREW_PREVIEW=1

Top-level glTF hierarchy (Y-up meters, facing +Z):
  - worker_machinist  (Carlos / Marek, 1.78m)  -> body, head, arm_l (-> forearm_l), arm_r (-> forearm_r)
  - worker_mechanic   (Devon / Jules, 1.81m)   -> body, head, arm_l (-> forearm_l), arm_r (-> forearm_r)
  - worker_carpenter  (Hector / Elena, 1.74m)  -> body, head, arm_l (-> forearm_l), arm_r (-> forearm_r)
  - worker_packer     (Big Ray / Toby, 1.83m)  -> body, head, arm_l (-> forearm_l), arm_r (-> forearm_r)
  - investor_exec_m   (Seated Male Partner)    -> legs, torso -> head, arm_l (-> forearm_l), arm_r (-> forearm_r)
  - investor_exec_f   (Seated Female Partner)  -> legs, torso -> head, arm_l (-> forearm_l), arm_r (-> forearm_r)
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
# Procedural NumPy PBR Texture Generators (Calibrated Matte Fabrics & Skin)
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

    # Shared fine cloth weave normal map
    diag = np.sin((x_idx + y_idx) * (2.0 * math.pi * 24.0 / sz)) * 0.5 + 0.5
    cross = np.sin((x_idx - y_idx) * (2.0 * math.pi * 24.0 / sz)) * 0.5 + 0.5
    grit = _fbm(sz, [4, 8, 16, 32], seed=101)
    cloth_h = diag * 0.45 + cross * 0.20 + grit * 0.35
    cloth_norm = _np_to_image("tex_cloth_norm", _height_to_normal(cloth_h, 1.6), "Non-Color")

    # Fine tailored worsted wool normal map for business suits
    wool_weave = (np.sin(x_idx * (2.0 * math.pi * 38.0 / sz)) * 0.35 +
                  np.sin(y_idx * (2.0 * math.pi * 38.0 / sz)) * 0.35 + 0.5)
    wool_h = wool_weave * 0.60 + _fbm(sz, [8, 24], seed=105) * 0.40
    wool_norm = _np_to_image("tex_wool_norm", _height_to_normal(wool_h, 1.15), "Non-Color")

    # Shared ribbed knit normal map (beanies & cuffs)
    rib = np.sin(x_idx * (2.0 * math.pi * 28.0 / sz)) * 0.5 + 0.5
    knit_h = rib * 0.72 + _fbm(sz, [8, 16], seed=102) * 0.28
    knit_norm = _np_to_image("tex_knit_norm", _height_to_normal(knit_h, 2.0), "Non-Color")

    # Shared grained leather normal map
    l_grain = _fbm(sz, [6, 14, 28, 56], seed=103)
    leather_norm = _np_to_image("tex_leather_norm", _height_to_normal(l_grain, 2.2), "Non-Color")

    # Subtle human skin pore normal map
    skin_pore = _fbm(sz, [8, 24, 48], seed=104)
    skin_norm = _np_to_image("tex_skin_norm", _height_to_normal(skin_pore, 0.55), "Non-Color")

    def cloth_tex(name, base_rgb, grit_tint, seed, seam_stripe=False):
        n1 = _fbm(sz, [4, 8, 16], seed=seed)
        n2 = _fbm(sz, [16, 32], seed=seed + 19)
        w_pat = 0.89 + 0.12 * diag + (n1 - 0.5) * 0.20 + (n2 - 0.5) * 0.08
        img = np.zeros((sz, sz, 3), dtype=np.float32)
        for c in range(3):
            img[:, :, c] = base_rgb[c] * w_pat + grit_tint[c] * np.clip(n1 - 0.58, 0.0, 1.0) * 0.30
        if seam_stripe:
            seam = (np.abs(x_idx - sz * 0.5) < 2.0).astype(np.float32)
            img = img * (1.0 - seam[:, :, None] * 0.20)
        return _np_to_image(name, img, "sRGB")

    # 1. Weathered Slate-Blue Dickies Work Shirt (Machinist)
    mats["shirt_dickies"] = make_pbr_mat(
        "mat_shirt_dickies",
        albedo_img=cloth_tex("tex_dickies", (0.20, 0.27, 0.35), (0.09, 0.08, 0.07), 201, True),
        normal_img=cloth_norm, roughness=0.84, specular=0.18, normal_strength=0.38
    )

    # 2. Dark Indigo Work Denim (Machinist)
    denim_n = _fbm(sz, [4, 12, 32], seed=202)
    slub = np.sin(y_idx * (2.0 * math.pi * 40.0 / sz) + denim_n * 4.0) * 0.04
    denim_img = np.zeros((sz, sz, 3), dtype=np.float32)
    base_d = (0.11, 0.16, 0.25)
    for c in range(3):
        denim_img[:, :, c] = base_d[c] * (0.86 + 0.26 * denim_n + slub)
    mats["denim_indigo"] = make_pbr_mat(
        "mat_denim_indigo",
        albedo_img=_np_to_image("tex_denim", denim_img, "sRGB"),
        normal_img=cloth_norm, roughness=0.86, specular=0.16, normal_strength=0.46
    )

    # 3. Heavy Brown Leather Tool Apron (Machinist)
    mats["leather_apron"] = make_pbr_mat(
        "mat_leather_apron",
        albedo_img=cloth_tex("tex_leather_apron", (0.26, 0.16, 0.10), (0.12, 0.08, 0.05), 203),
        normal_img=leather_norm, roughness=0.76, specular=0.26, normal_strength=0.50
    )

    # 4. Charcoal Auto-Shop Zip Hoodie & Grease-Smudged Trousers (Mechanic)
    mats["hoodie_charcoal"] = make_pbr_mat(
        "mat_hoodie_charcoal",
        albedo_img=cloth_tex("tex_hoodie_char", (0.15, 0.16, 0.18), (0.06, 0.06, 0.06), 204),
        normal_img=cloth_norm, roughness=0.88, specular=0.14, normal_strength=0.42
    )
    mats["tee_heather"] = make_pbr_mat(
        "mat_tee_heather",
        albedo_img=cloth_tex("tex_tee_gray", (0.38, 0.40, 0.43), (0.20, 0.20, 0.20), 205),
        normal_img=cloth_norm, roughness=0.87, specular=0.15, normal_strength=0.28
    )
    mats["pants_mechanic"] = make_pbr_mat(
        "mat_pants_mechanic",
        albedo_img=cloth_tex("tex_pants_mech", (0.12, 0.13, 0.15), (0.04, 0.04, 0.04), 206),
        normal_img=cloth_norm, roughness=0.85, specular=0.18, normal_strength=0.44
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
        plaid[:, :, c] = (base_c * (1.0 - accent) + warm[c] * accent) * (0.90 + 0.18 * fl_n)
    mats["flannel_rust"] = make_pbr_mat(
        "mat_flannel_rust",
        albedo_img=_np_to_image("tex_flannel_rust", plaid, "sRGB"),
        normal_img=cloth_norm, roughness=0.88, specular=0.14, normal_strength=0.38
    )

    # 6. Canvas Duck Utility Pants & Tan Carpenter Tool Belt (Carpenter)
    mats["canvas_duck"] = make_pbr_mat(
        "mat_canvas_duck",
        albedo_img=cloth_tex("tex_canvas_duck", (0.43, 0.33, 0.21), (0.22, 0.17, 0.11), 208),
        normal_img=cloth_norm, roughness=0.86, specular=0.16, normal_strength=0.44
    )
    mats["leather_tan"] = make_pbr_mat(
        "mat_leather_tan",
        albedo_img=cloth_tex("tex_leather_tan", (0.44, 0.27, 0.14), (0.18, 0.11, 0.06), 209),
        normal_img=leather_norm, roughness=0.76, specular=0.26, normal_strength=0.48
    )

    # 7. Hi-Vis Safety-Lime Vest + Navy Thermal Hoodie + Cargo Pants (Packer)
    mats["hivis_lime"] = make_pbr_mat(
        "mat_hivis_lime",
        albedo_img=cloth_tex("tex_hivis_lime", (0.42, 0.52, 0.14), (0.18, 0.22, 0.08), 210),
        normal_img=cloth_norm, roughness=0.82, specular=0.18, normal_strength=0.34
    )
    mats["hivis_stripe"] = make_pbr_mat(
        "mat_hivis_stripe", albedo_rgb=(0.56, 0.59, 0.62), roughness=0.46, metallic=0.18, specular=0.38
    )
    mats["hoodie_navy"] = make_pbr_mat(
        "mat_hoodie_navy",
        albedo_img=cloth_tex("tex_hoodie_navy", (0.12, 0.17, 0.26), (0.06, 0.08, 0.11), 211),
        normal_img=cloth_norm, roughness=0.88, specular=0.14, normal_strength=0.40
    )
    mats["cargo_dark"] = make_pbr_mat(
        "mat_cargo_dark",
        albedo_img=cloth_tex("tex_cargo_dark", (0.17, 0.18, 0.17), (0.08, 0.08, 0.07), 212),
        normal_img=cloth_norm, roughness=0.86, specular=0.16, normal_strength=0.42
    )

    # 8. Executive Investor Business Attire Materials
    mats["suit_charcoal"] = make_pbr_mat(
        "mat_suit_charcoal",
        albedo_img=cloth_tex("tex_suit_charcoal", (0.11, 0.12, 0.14), (0.04, 0.04, 0.05), 221),
        normal_img=wool_norm, roughness=0.82, specular=0.20, normal_strength=0.30
    )
    mats["suit_navy"] = make_pbr_mat(
        "mat_suit_navy",
        albedo_img=cloth_tex("tex_suit_navy", (0.09, 0.12, 0.20), (0.03, 0.05, 0.09), 222),
        normal_img=wool_norm, roughness=0.81, specular=0.22, normal_strength=0.30
    )
    mats["shirt_crisp_white"] = make_pbr_mat(
        "mat_shirt_crisp_white", albedo_rgb=(0.76, 0.77, 0.79), normal_img=wool_norm,
        roughness=0.78, specular=0.22, normal_strength=0.18
    )
    mats["blouse_ivory"] = make_pbr_mat(
        "mat_blouse_ivory", albedo_rgb=(0.75, 0.71, 0.66), normal_img=wool_norm,
        roughness=0.70, specular=0.28, normal_strength=0.16
    )
    mats["tie_burgundy"] = make_pbr_mat(
        "mat_tie_burgundy", albedo_rgb=(0.36, 0.09, 0.11), normal_img=wool_norm,
        roughness=0.58, specular=0.34, normal_strength=0.20
    )
    mats["dress_shoe_black"] = make_pbr_mat(
        "mat_dress_shoe_black", albedo_rgb=(0.06, 0.06, 0.07), normal_img=leather_norm,
        roughness=0.36, specular=0.46, normal_strength=0.18
    )
    mats["gold_accent"] = make_pbr_mat(
        "mat_gold_accent", albedo_rgb=(0.78, 0.62, 0.28), roughness=0.28, metallic=0.90
    )

    # 9. Natural Calibrated Skin Tones & Lips
    def skin_mat(name, base_rgb, seed):
        sn = _fbm(sz, [4, 10, 24], seed=seed)
        img = np.zeros((sz, sz, 3), dtype=np.float32)
        for c in range(3):
            img[:, :, c] = base_rgb[c] * (0.93 + 0.13 * sn)
        return make_pbr_mat(
            name,
            albedo_img=_np_to_image("tex_" + name, img, "sRGB"),
            normal_img=skin_norm, roughness=0.79, specular=0.23, normal_strength=0.20
        )

    mats["skin_olive"] = skin_mat("mat_skin_olive", (0.56, 0.39, 0.29), 301)
    mats["skin_deep"] = skin_mat("mat_skin_deep", (0.28, 0.18, 0.13), 302)
    mats["skin_bronze"] = skin_mat("mat_skin_bronze", (0.48, 0.32, 0.23), 303)
    mats["skin_fair"] = skin_mat("mat_skin_fair", (0.61, 0.44, 0.35), 304)
    mats["skin_warm"] = skin_mat("mat_skin_warm", (0.58, 0.42, 0.32), 305)
    mats["lip_natural"] = make_pbr_mat("mat_lip_natural", albedo_rgb=(0.40, 0.23, 0.20), roughness=0.68, specular=0.28)
    mats["lip_deep"] = make_pbr_mat("mat_lip_deep", albedo_rgb=(0.24, 0.14, 0.12), roughness=0.68, specular=0.28)

    # 10. Hair, Headwear, Gloves, Boots, Glasses, Hardware
    mats["hair_saltpepper"] = make_pbr_mat("mat_hair_saltpepper", albedo_rgb=(0.24, 0.24, 0.26), normal_img=knit_norm, roughness=0.84, normal_strength=0.35)
    mats["hair_dark"] = make_pbr_mat("mat_hair_dark", albedo_rgb=(0.07, 0.06, 0.05), normal_img=knit_norm, roughness=0.82, normal_strength=0.32)
    mats["hair_brown"] = make_pbr_mat("mat_hair_brown", albedo_rgb=(0.16, 0.11, 0.07), normal_img=knit_norm, roughness=0.82, normal_strength=0.32)
    mats["hair_chestnut"] = make_pbr_mat("mat_hair_chestnut", albedo_rgb=(0.21, 0.12, 0.08), normal_img=knit_norm, roughness=0.78, normal_strength=0.28)

    mats["beanie_dark"] = make_pbr_mat("mat_beanie_dark", albedo_rgb=(0.11, 0.12, 0.14), normal_img=knit_norm, roughness=0.90, specular=0.12, normal_strength=0.60)
    mats["beanie_olive"] = make_pbr_mat("mat_beanie_olive", albedo_rgb=(0.19, 0.21, 0.16), normal_img=knit_norm, roughness=0.90, specular=0.12, normal_strength=0.60)
    mats["cap_charcoal"] = make_pbr_mat("mat_cap_charcoal", albedo_rgb=(0.13, 0.15, 0.19), normal_img=cloth_norm, roughness=0.84, specular=0.16, normal_strength=0.42)

    mats["glove_nitrile"] = make_pbr_mat("mat_glove_nitrile", albedo_rgb=(0.11, 0.30, 0.52), roughness=0.58, specular=0.34)
    mats["glove_leather"] = make_pbr_mat("mat_glove_leather", albedo_rgb=(0.45, 0.32, 0.17), normal_img=leather_norm, roughness=0.80, normal_strength=0.42)

    mats["boot_brown"] = make_pbr_mat("mat_boot_brown", albedo_rgb=(0.22, 0.14, 0.09), normal_img=leather_norm, roughness=0.76, specular=0.25, normal_strength=0.42)
    mats["boot_black"] = make_pbr_mat("mat_boot_black", albedo_rgb=(0.10, 0.10, 0.11), normal_img=leather_norm, roughness=0.74, specular=0.28, normal_strength=0.40)
    mats["rubber_sole"] = make_pbr_mat("mat_rubber_sole", albedo_rgb=(0.08, 0.08, 0.08), roughness=0.88, specular=0.16)

    mats["eye_white"] = make_pbr_mat("mat_eye_white", albedo_rgb=(0.72, 0.70, 0.68), roughness=0.32, specular=0.42)
    mats["eye_iris"] = make_pbr_mat("mat_eye_iris", albedo_rgb=(0.14, 0.10, 0.07), roughness=0.20, specular=0.58)
    mats["eye_dark"] = make_pbr_mat("mat_eye_dark", albedo_rgb=(0.04, 0.03, 0.03), roughness=0.18, specular=0.62)
    mats["glasses_frame"] = make_pbr_mat("mat_glasses_frame", albedo_rgb=(0.09, 0.10, 0.12), roughness=0.36, metallic=0.35)
    mats["glasses_clear"] = make_pbr_mat("mat_glasses_clear", albedo_rgb=(0.64, 0.72, 0.76), roughness=0.18, metallic=0.12, specular=0.65)
    mats["glasses_amber"] = make_pbr_mat("mat_glasses_amber", albedo_rgb=(0.68, 0.42, 0.12), roughness=0.22, metallic=0.10, specular=0.58)

    mats["steel_tool"] = make_pbr_mat("mat_steel_tool", albedo_rgb=(0.56, 0.60, 0.64), roughness=0.30, metallic=0.88)
    mats["dark_metal"] = make_pbr_mat("mat_dark_metal", albedo_rgb=(0.16, 0.18, 0.21), roughness=0.42, metallic=0.78)
    mats["brass_buckle"] = make_pbr_mat("mat_brass_buckle", albedo_rgb=(0.68, 0.50, 0.20), roughness=0.32, metallic=0.88)
    mats["tool_red"] = make_pbr_mat("mat_tool_red", albedo_rgb=(0.48, 0.14, 0.12), roughness=0.52, metallic=0.08)
    mats["tool_amber"] = make_pbr_mat("mat_tool_amber", albedo_rgb=(0.64, 0.42, 0.12), roughness=0.54, metallic=0.06)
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
    uv_layer = bm.loops.layers.uv.verify()
    n_rings = len(rings)
    n_seg = len(rings[0])
    v_rings = []
    for ring in rings:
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
        y1 = ly * cx_r - lz * sx_r
        z1 = ly * sx_r + lz * cx_r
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
# Refined Sculpted Human Head (Crisp Jawline, Nose Bridge, Brows, Eyelids)
# ---------------------------------------------------------------------------
def build_sculpted_head(bm, skin_idx, lip_idx, eye_w_idx, eye_iris_idx, eye_d_idx, hair_idx,
                        head_scale=1.0, feminine=False,
                        has_mustache=False, has_beard=False, has_ponytail=False,
                        hair_style="short_under"):
    """
    Realistic sculpted human head with neck pivot at (0, 0, 0), facing +Z in glTF Y-up space.
    Features sharp mandibular jawline, integrated nose bridge, recessed orbital sockets with
    eyelid contours, natural brow arches, proportional lips, and tailored hair/facial hair.
    """
    s = head_scale
    segs = 32
    jaw_w = 0.90 if feminine else 1.00
    brow_str = 0.62 if feminine else 1.00
    neck_w = 0.86 if feminine else 1.00

    # (y, z_off, rx, rz, jaw_sharp, nose_b, brow_b, cheek_b, lip_b, sock_d)
    profile = [
        (-0.068, -0.008, 0.052 * neck_w, 0.050 * neck_w, 0.00, 0.000, 0.000, 0.000, 0.000, 0.000),  # lower neck seated in collar
        (-0.022, -0.005, 0.048 * neck_w, 0.047 * neck_w, 0.00, 0.000, 0.000, 0.000, 0.000, 0.000),  # mid neck
        (0.014,   0.002, 0.051 * jaw_w,  0.056,          0.18, 0.000, 0.000, 0.000, 0.000, 0.000),  # submental / under-chin
        (0.036,   0.015, 0.061 * jaw_w,  0.080,          0.62, 0.000, 0.000, 0.000, 0.000, 0.000),  # sharp chin point
        (0.056,   0.015, 0.068 * jaw_w,  0.086,          0.44, 0.000, 0.000, 0.002, 0.011, 0.000),  # lower lip / jaw angle
        (0.066,   0.013, 0.071 * jaw_w,  0.085,          0.32, 0.000, 0.000, 0.005, -0.003, 0.000), # mouth cleft
        (0.075,   0.014, 0.073 * jaw_w,  0.088,          0.22, 0.005, 0.000, 0.008, 0.012, 0.000),  # upper lip / philtrum
        (0.094,   0.013, 0.077,          0.092,          0.08, 0.028, 0.000, 0.013, 0.000, 0.000),  # nose tip & ala
        (0.114,   0.011, 0.079,          0.093,          0.02, 0.021, 0.000, 0.015, 0.000, 0.008),  # nose bridge & zygomatic arch
        (0.132,   0.009, 0.078,          0.094,          0.00, 0.014, 0.000, 0.005, 0.000, 0.020),  # recessed orbital sockets
        (0.150,   0.009, 0.079,          0.097,          0.00, 0.006, 0.013 * brow_str, 0.000, 0.000, 0.003), # supraorbital brow ridge
        (0.174,   0.005, 0.080,          0.099,          0.00, 0.000, 0.003 * brow_str, 0.000, 0.000, 0.000), # forehead
        (0.200,  -0.003, 0.077,          0.097,          0.00, 0.000, 0.000, 0.000, 0.000, 0.000),  # upper forehead
        (0.222,  -0.009, 0.068,          0.086,          0.00, 0.000, 0.000, 0.000, 0.000, 0.000),  # upper cranium
        (0.238,  -0.011, 0.048,          0.062,          0.00, 0.000, 0.000, 0.000, 0.000, 0.000),  # crown
        (0.247,  -0.011, 0.018,          0.024,          0.00, 0.000, 0.000, 0.000, 0.000, 0.000),  # apex
    ]

    rings = []
    beard_base_rings = []
    for r_i, (y, z0, rx, rz, jaw_s, nose_b, brow_b, cheek_b, lip_b, sock_d) in enumerate(profile):
        def deform(th, lx, ly, lz, jaw_s=jaw_s, nose_b=nose_b, brow_b=brow_b,
                   cheek_b=cheek_b, lip_b=lip_b, sock_d=sock_d):
            front = max(0.0, math.sin(th))
            side = abs(math.cos(th))
            ang_from_front = abs(math.atan2(math.cos(th), math.sin(th)))

            # Crisp tapered jawline & defined chin point
            if jaw_s > 0.0 and front > 0.0:
                taper = 1.0 - jaw_s * (0.28 if feminine else 0.22) * (front ** 1.45)
                lx *= taper
                # Mandibular corner definition at +/- 0.95 rad
                if not feminine:
                    mandible = math.exp(-(((ang_from_front - 0.95) / 0.24) ** 2))
                    lx += math.copysign(jaw_s * 0.007, lx) * mandible
                lz += jaw_s * 0.013 * math.exp(-((ang_from_front / 0.30) ** 2))

            # Clean straight nose bridge & tip
            if nose_b > 0.0 and front > 0.45:
                lz += nose_b * math.exp(-((ang_from_front / 0.145) ** 2))
                if nose_b > 0.022:
                    lx += math.copysign(0.0045, lx) * math.exp(-(((ang_from_front - 0.15) / 0.075) ** 2))

            # Recessed orbital eye sockets
            if sock_d > 0.0 and front > 0.4:
                eye_gauss = math.exp(-(((ang_from_front - 0.34) / 0.14) ** 2))
                lz -= sock_d * eye_gauss

            # Planar cheekbones (zygomatic highlight)
            if cheek_b > 0.0 and front > 0.15:
                chk = math.exp(-(((ang_from_front - 0.58) / 0.22) ** 2))
                lx += math.copysign(cheek_b * 0.55, lx) * chk
                lz += cheek_b * 0.48 * chk

            # Brow ridge
            if brow_b > 0.0 and front > 0.4:
                br = math.exp(-((ang_from_front / 0.56) ** 2))
                lz += brow_b * br

            # Subtle natural lips
            if lip_b != 0.0 and front > 0.55:
                lp = math.exp(-((ang_from_front / 0.23) ** 2))
                lz += lip_b * lp

            # Occipital cranium fullness in back
            if math.sin(th) < -0.2:
                lz -= 0.005 * abs(math.sin(th)) * (1.0 - side * 0.5)

            return lx * s, ly * s, lz * s

        ring = ellipse_ring(0.0, y * s, z0 * s, rx, rz, segs=segs, deform_fn=deform)
        rings.append(ring)
        if r_i in (2, 3, 4, 5, 6):
            beard_base_rings.append((r_i, ring))

    bm_add_loft(bm, rings, mat_idx=skin_idx, cap_start=True, cap_end=True, uv_u_scale=1.0, uv_v_scale=1.0)

    # Sculpted ears neatly tucked against temples
    for side_sign in (-1.0, 1.0):
        ear_rings = []
        for ey, er_z, er_x in [
            (0.094, 0.011, 0.005),
            (0.112, 0.016, 0.010),
            (0.130, 0.017, 0.011),
            (0.144, 0.011, 0.006),
        ]:
            ear_rings.append(ellipse_ring(
                side_sign * (0.075 + er_x * 0.42) * s,
                ey * s,
                -0.005 * s,
                er_x * s,
                er_z * s,
                segs=10
            ))
        bm_add_loft(bm, ear_rings, mat_idx=skin_idx, cap_start=True, cap_end=True)

    # Realistic eyes seated in sockets with upper/lower eyelid rims & sculpted brows
    for side_sign in (-1.0, 1.0):
        ex = side_sign * 0.0285 * s
        ey = 0.132 * s
        ez = 0.0885 * s

        # Sclera almond
        ret = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.0112 * s)
        bmesh.ops.transform(
            bm,
            matrix=Matrix.Translation(g2b(ex, ey, ez)) @ Matrix.Diagonal((1.12, 0.72, 0.64, 1.0)),
            verts=ret["verts"]
        )
        for v in ret["verts"]:
            for f in v.link_faces:
                f.material_index = eye_w_idx
                f.smooth = True

        # Iris ring
        ret_i = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=8, radius=0.0064 * s)
        bmesh.ops.transform(
            bm,
            matrix=Matrix.Translation(g2b(ex, ey, ez + 0.0060 * s)) @ Matrix.Diagonal((1.0, 0.55, 1.0, 1.0)),
            verts=ret_i["verts"]
        )
        for v in ret_i["verts"]:
            for f in v.link_faces:
                f.material_index = eye_iris_idx
                f.smooth = True

        # Pupil center
        ret_p = bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=0.0034 * s)
        bmesh.ops.transform(
            bm,
            matrix=Matrix.Translation(g2b(ex, ey, ez + 0.0080 * s)) @ Matrix.Diagonal((1.0, 0.48, 1.0, 1.0)),
            verts=ret_p["verts"]
        )
        for v in ret_p["verts"]:
            for f in v.link_faces:
                f.material_index = eye_d_idx
                f.smooth = True

        # Upper eyelid rim framing top of eye naturally
        lid_pts = [
            (side_sign * 0.015 * s, 0.133 * s, 0.095 * s),
            (side_sign * 0.0285 * s, 0.139 * s, 0.098 * s),
            (side_sign * 0.042 * s, 0.134 * s, 0.091 * s),
        ]
        bm_cyl_g(bm, lid_pts[0], lid_pts[1], 0.0028 * s, 0.0032 * s, segs=6, mat_idx=skin_idx)
        bm_cyl_g(bm, lid_pts[1], lid_pts[2], 0.0032 * s, 0.0024 * s, segs=6, mat_idx=skin_idx)

        # Crisp seated eyebrow hugging supraorbital ridge
        brow_thick = 0.0032 if feminine else 0.0044
        brow_pts = [
            (side_sign * 0.011 * s, 0.148 * s, 0.1045 * s),
            (side_sign * 0.029 * s, (0.153 if feminine else 0.151) * s, 0.1025 * s),
            (side_sign * 0.048 * s, 0.147 * s, 0.090 * s),
        ]
        bm_cyl_g(bm, brow_pts[0], brow_pts[1], brow_thick * s, (brow_thick * 0.95) * s, segs=6, mat_idx=hair_idx)
        bm_cyl_g(bm, brow_pts[1], brow_pts[2], (brow_thick * 0.95) * s, (brow_thick * 0.58) * s, segs=6, mat_idx=hair_idx)

    # Refined integrated nose bridge & tip
    nose_rings = [
        ellipse_ring(0.0, 0.136 * s, 0.101 * s, 0.0068 * s, 0.0068 * s, segs=10),
        ellipse_ring(0.0, 0.115 * s, 0.111 * s, 0.0092 * s, 0.0105 * s, segs=10),
        ellipse_ring(0.0, 0.097 * s, 0.117 * s, 0.0132 * s, 0.0118 * s, segs=10),
        ellipse_ring(0.0, 0.089 * s, 0.107 * s, 0.0115 * s, 0.0075 * s, segs=10),
    ]
    bm_add_loft(bm, nose_rings, mat_idx=skin_idx, cap_start=True, cap_end=True)

    # Natural upper & lower lip contour (subtle lip material, zero black bar!)
    lip_w = 0.0225 * s
    bm_cyl_g(bm, (-lip_w, 0.070 * s, 0.0985 * s), (0.0, 0.072 * s, 0.1035 * s), 0.0024 * s, 0.0038 * s, segs=6, mat_idx=lip_idx)
    bm_cyl_g(bm, (0.0, 0.072 * s, 0.1035 * s), (+lip_w, 0.070 * s, 0.0985 * s), 0.0038 * s, 0.0024 * s, segs=6, mat_idx=lip_idx)
    bm_cyl_g(bm, (-lip_w * 0.85, 0.064 * s, 0.0975 * s), (0.0, 0.062 * s, 0.1025 * s), 0.0026 * s, 0.0040 * s, segs=6, mat_idx=lip_idx)
    bm_cyl_g(bm, (0.0, 0.062 * s, 0.1025 * s), (+lip_w * 0.85, 0.064 * s, 0.0975 * s), 0.0040 * s, 0.0026 * s, segs=6, mat_idx=lip_idx)

    # Optional clean sculpted mustache hugging upper lip
    if has_mustache:
        for side_sign in (-1.0, 1.0):
            bm_cyl_g(
                bm,
                (0.0, 0.080 * s, 0.103 * s),
                (side_sign * 0.027 * s, 0.073 * s, 0.094 * s),
                0.0058 * s, 0.0036 * s, segs=8, mat_idx=hair_idx
            )

    # Optional close-cropped contoured jaw beard (derived directly from face rings so zero cheek/mouth pinching!)
    if has_beard:
        beard_arc_rings = []
        # Use front half of jaw/chin rings (indices 2..4 = under-chin, chin, lower jaw) offset cleanly by +2.5mm
        for r_i, base_r in beard_base_rings[:3]:
            arc_r = []
            # Front jaw arc: indices where sin(th) > 0.05
            n = len(base_r)
            front_pts = []
            for k in range(n):
                th = 2.0 * math.pi * k / n
                if math.sin(th) >= 0.0:
                    px, py, pz = base_r[k]
                    # Keep lip center clear on top beard ring
                    rad_xy = math.hypot(px, pz) + 1e-6
                    ox = px + (px / rad_xy) * 0.0028 * s
                    oz = pz + (pz / rad_xy) * 0.0032 * s
                    oy = py - (0.004 * s if r_i == 4 and abs(px) < 0.025 * s else 0.0)
                    front_pts.append((ox, oy, oz))
            # Close ribbon cleanly on inner surface so loft is solid & slim
            inner_pts = [(p[0] * 0.90, p[1], p[2] * 0.90) for p in reversed(front_pts)]
            beard_arc_rings.append(front_pts + inner_pts)
        bm_add_loft(bm, beard_arc_rings, mat_idx=hair_idx, cap_start=True, cap_end=True)

    # Hair Styles
    if hair_style == "short_under":
        # Neat sideburns & back hair beneath worker cap/beanie
        hair_rings = [
            ellipse_ring(0.0, 0.112 * s, -0.018 * s, 0.072 * s, 0.079 * s, segs=18),
            ellipse_ring(0.0, 0.150 * s, -0.014 * s, 0.081 * s, 0.094 * s, segs=18),
            ellipse_ring(0.0, 0.194 * s, -0.008 * s, 0.080 * s, 0.098 * s, segs=18),
            ellipse_ring(0.0, 0.232 * s, -0.010 * s, 0.052 * s, 0.065 * s, segs=18),
        ]
        for r_i, ring in enumerate(hair_rings):
            for k in range(len(ring)):
                px, py, pz = ring[k]
                if pz > 0.028 * s and r_i < 2:
                    ring[k] = (px * 0.95, py, 0.026 * s)
        bm_add_loft(bm, hair_rings, mat_idx=hair_idx, cap_start=True, cap_end=True)
    elif hair_style == "exec_sidepart":
        # Tailored executive men's haircut with clean tapered sides and fuller crown
        hair_rings = [
            ellipse_ring(0.0, 0.112 * s, -0.022 * s, 0.074 * s, 0.082 * s, segs=22),
            ellipse_ring(0.0, 0.158 * s, -0.016 * s, 0.083 * s, 0.098 * s, segs=22),
            ellipse_ring(0.004 * s, 0.194 * s, -0.006 * s, 0.085 * s, 0.104 * s, segs=22),
            ellipse_ring(0.006 * s, 0.228 * s, -0.004 * s, 0.074 * s, 0.094 * s, segs=22),
            ellipse_ring(0.004 * s, 0.250 * s, -0.008 * s, 0.046 * s, 0.062 * s, segs=22),
            ellipse_ring(0.002 * s, 0.258 * s, -0.010 * s, 0.016 * s, 0.022 * s, segs=22),
        ]
        for r_i, ring in enumerate(hair_rings):
            for k in range(len(ring)):
                px, py, pz = ring[k]
                if r_i == 0 and pz > 0.018 * s:
                    ring[k] = (px * 0.94, py, 0.016 * s)
                elif r_i == 1 and pz > 0.030 * s:
                    ring[k] = (px * 0.96, py, 0.028 * s)
                elif r_i == 2 and pz > 0.082 * s:
                    # Slight side-part sweep across upper forehead
                    lift = 0.012 * s if px > -0.01 * s else -0.002 * s
                    ring[k] = (px, py + lift, pz)
        bm_add_loft(bm, hair_rings, mat_idx=hair_idx, cap_start=True, cap_end=True)
    elif hair_style == "exec_bob":
        # Sleek executive women's shoulder-grazing bob framing face cleanly
        hair_rings = [
            ellipse_ring(0.0, 0.022 * s, -0.028 * s, 0.084 * s, 0.086 * s, segs=24),
            ellipse_ring(0.0, 0.078 * s, -0.022 * s, 0.088 * s, 0.094 * s, segs=24),
            ellipse_ring(0.0, 0.138 * s, -0.014 * s, 0.088 * s, 0.100 * s, segs=24),
            ellipse_ring(0.0, 0.194 * s, -0.006 * s, 0.086 * s, 0.104 * s, segs=24),
            ellipse_ring(0.0, 0.232 * s, -0.008 * s, 0.068 * s, 0.086 * s, segs=24),
            ellipse_ring(0.0, 0.252 * s, -0.010 * s, 0.036 * s, 0.048 * s, segs=24),
            ellipse_ring(0.0, 0.258 * s, -0.010 * s, 0.012 * s, 0.016 * s, segs=24),
        ]
        for r_i, ring in enumerate(hair_rings):
            for k in range(len(ring)):
                px, py, pz = ring[k]
                # Open face window cleanly in front (+Z) while framing cheeks
                if r_i <= 2 and pz > 0.024 * s:
                    ring[k] = (px * 0.98, py, 0.024 * s - abs(px) * 0.12)
                elif r_i == 3 and pz > 0.072 * s:
                    ring[k] = (px, py, 0.072 * s)
        bm_add_loft(bm, hair_rings, mat_idx=hair_idx, cap_start=True, cap_end=True)

    if has_ponytail:
        tail_rings = [
            ellipse_ring(0.0, 0.120 * s, -0.100 * s, 0.020 * s, 0.020 * s, segs=10),
            ellipse_ring(0.0, 0.086 * s, -0.126 * s, 0.024 * s, 0.022 * s, segs=10),
            ellipse_ring(0.0, 0.040 * s, -0.130 * s, 0.019 * s, 0.018 * s, segs=10),
            ellipse_ring(0.0, 0.002 * s, -0.124 * s, 0.009 * s, 0.009 * s, segs=10),
        ]
        bm_add_loft(bm, tail_rings, mat_idx=hair_idx, cap_start=True, cap_end=True)


def add_knit_beanie(bm, mat_idx, s=1.0):
    cuff = [
        ellipse_ring(0.0, 0.162 * s, -0.004 * s, 0.086 * s, 0.105 * s, segs=22, rot_x=-0.14),
        ellipse_ring(0.0, 0.184 * s, -0.006 * s, 0.088 * s, 0.107 * s, segs=22, rot_x=-0.14),
        ellipse_ring(0.0, 0.200 * s, -0.008 * s, 0.085 * s, 0.103 * s, segs=22, rot_x=-0.14),
    ]
    bm_add_loft(bm, cuff, mat_idx=mat_idx, cap_start=True, cap_end=True, uv_u_scale=2.0, uv_v_scale=0.5)
    crown = [
        ellipse_ring(0.0, 0.194 * s, -0.008 * s, 0.083 * s, 0.101 * s, segs=22, rot_x=-0.12),
        ellipse_ring(0.0, 0.224 * s, -0.012 * s, 0.074 * s, 0.090 * s, segs=22, rot_x=-0.10),
        ellipse_ring(0.0, 0.246 * s, -0.014 * s, 0.052 * s, 0.064 * s, segs=22, rot_x=-0.06),
        ellipse_ring(0.0, 0.258 * s, -0.014 * s, 0.020 * s, 0.024 * s, segs=22),
    ]
    bm_add_loft(bm, crown, mat_idx=mat_idx, cap_start=False, cap_end=True, uv_u_scale=2.0, uv_v_scale=1.0)


def add_baseball_cap(bm, cap_idx, s=1.0, backward=False):
    dir_z = -1.0 if backward else 1.0
    crown = [
        ellipse_ring(0.0, 0.164 * s, -0.004 * s, 0.084 * s, 0.103 * s, segs=22, rot_x=-0.08 * dir_z),
        ellipse_ring(0.0, 0.194 * s, -0.006 * s, 0.083 * s, 0.102 * s, segs=22, rot_x=-0.06 * dir_z),
        ellipse_ring(0.0, 0.224 * s, -0.009 * s, 0.071 * s, 0.086 * s, segs=22),
        ellipse_ring(0.0, 0.244 * s, -0.010 * s, 0.042 * s, 0.052 * s, segs=22),
        ellipse_ring(0.0, 0.251 * s, -0.010 * s, 0.012 * s, 0.014 * s, segs=22),
    ]
    bm_add_loft(bm, crown, mat_idx=cap_idx, cap_start=True, cap_end=True)
    bm_box_g(bm, (0.0, 0.254 * s, -0.010 * s), (0.013 * s, 0.006 * s, 0.013 * s), mat_idx=cap_idx, bevel=0.0025)
    brim_rings = []
    for d_fwd, half_w, drop_y, thick in [
        (0.072, 0.078, 0.166, 0.007),
        (0.114, 0.074, 0.160, 0.006),
        (0.152, 0.058, 0.152, 0.005),
        (0.170, 0.034, 0.148, 0.0035),
    ]:
        ring = []
        n_b = 12
        for i in range(n_b):
            th = 2.0 * math.pi * i / n_b
            bx = half_w * math.cos(th)
            arch = -0.013 * ((bx / max(half_w, 1e-4)) ** 2)
            by = drop_y + arch + (thick * 0.5) * math.sin(th)
            bz = dir_z * (d_fwd + 0.013 * (1.0 - (bx / max(half_w, 1e-4)) ** 2))
            ring.append((bx * s, by * s, bz * s))
        brim_rings.append(ring)
    bm_add_loft(bm, brim_rings, mat_idx=cap_idx, cap_start=True, cap_end=True)


def add_safety_glasses(bm, frame_idx, lens_idx, s=1.0, dress=False):
    """Sleek open-frame eyewear / safety glasses so eyes remain crisp and unobstructed."""
    lw = 0.034 if dress else 0.039
    lh = 0.020 if dress else 0.024
    bar_t = 0.0032 if dress else 0.0044
    for side_sign in (-1.0, 1.0):
        yaw = -side_sign * (0.14 if dress else 0.20)
        cx = side_sign * 0.030 * s
        cz = 0.107 * s
        # Top brow rim
        bm_box_g(bm, (cx, (0.132 + lh * 0.5) * s, cz), (lw * s, bar_t * s, bar_t * s), rot_euler_g=(0.0, yaw, 0.0), mat_idx=frame_idx, bevel=0.0008)
        # Bottom rim
        bm_box_g(bm, (cx, (0.132 - lh * 0.5) * s, cz), (lw * s, (bar_t * 0.78) * s, (bar_t * 0.85) * s), rot_euler_g=(0.0, yaw, 0.0), mat_idx=frame_idx, bevel=0.0008)
        # Outer & inner vertical frame struts
        bm_box_g(bm, (cx + side_sign * (lw * 0.48) * s, 0.132 * s, cz - 0.003 * s), (bar_t * s, lh * s, bar_t * s), rot_euler_g=(0.0, yaw, 0.0), mat_idx=frame_idx, bevel=0.0008)
        bm_box_g(bm, (cx - side_sign * (lw * 0.48) * s, 0.132 * s, cz + 0.002 * s), ((bar_t * 0.8) * s, lh * s, (bar_t * 0.8) * s), rot_euler_g=(0.0, yaw, 0.0), mat_idx=frame_idx, bevel=0.0008)
        # Temple arm back over ear
        bm_cyl_g(
            bm,
            (side_sign * 0.050 * s, 0.139 * s, 0.098 * s),
            (side_sign * 0.076 * s, 0.138 * s, -0.006 * s),
            0.0024 * s, 0.0020 * s, segs=6, mat_idx=frame_idx
        )
    bm_box_g(bm, (0.0, 0.138 * s, 0.110 * s), (0.017 * s, bar_t * s, bar_t * s), mat_idx=frame_idx, bevel=0.0008)


def build_work_boot(bm, side_x, toe_yaw, boot_idx, sole_idx, metal_idx, dress_shoe=False):
    c_y, s_y = math.cos(toe_yaw), math.sin(toe_yaw)

    def xform(lx, ly, lz):
        wx = side_x + lx * c_y + lz * s_y
        wz = -lx * s_y + lz * c_y
        return (wx, ly, wz)

    w_base = 0.046 if dress_shoe else 0.052
    top_y = 0.095 if dress_shoe else 0.165

    sole_rings = []
    for y_s, w_sc, l_sc in [(0.000, 0.96, 0.98), (0.010, 1.00, 1.00), (0.020 if dress_shoe else 0.025, 0.98, 0.99)]:
        ring = []
        for i in range(16):
            th = 2.0 * math.pi * i / 16
            lx = w_base * w_sc * math.cos(th)
            lz = (0.146 * l_sc if math.sin(th) > 0 else 0.100 * l_sc) * math.sin(th) + 0.030
            if math.sin(th) < -0.1:
                lx *= 0.80
            ring.append(xform(lx, y_s, lz))
        sole_rings.append(ring)
    bm_add_loft(bm, sole_rings, mat_idx=sole_idx, cap_start=True, cap_end=True)

    upper_prof = (
        [
            (0.018, 0.044, 0.140, 0.094, 0.028),
            (0.044, 0.042, 0.122, 0.088, 0.022),
            (0.072, 0.040, 0.068, 0.072, 0.006),
            (top_y, 0.042, 0.048, 0.050, 0.000),
        ]
        if dress_shoe else
        [
            (0.024, 0.050, 0.138, 0.094, 0.028),
            (0.052, 0.048, 0.126, 0.090, 0.024),
            (0.084, 0.045, 0.082, 0.082, 0.010),
            (0.120, 0.046, 0.058, 0.062, 0.002),
            (top_y, 0.049, 0.054, 0.056, 0.000),
        ]
    )
    upper_rings = []
    for y_u, rx, z_front, z_back, z_off in upper_prof:
        ring = []
        for i in range(16):
            th = 2.0 * math.pi * i / 16
            lx = rx * math.cos(th)
            lz = (z_front if math.sin(th) > 0 else z_back) * math.sin(th) + z_off
            ring.append(xform(lx, y_u, lz))
        upper_rings.append(ring)
    bm_add_loft(bm, upper_rings, mat_idx=boot_idx, cap_start=True, cap_end=True)

    if not dress_shoe:
        for k in range(3):
            ey = 0.094 + k * 0.021
            ez = 0.068 - k * 0.008
            for s_e in (-1.0, 1.0):
                p = xform(s_e * 0.021, ey, ez)
                bm_box_g(bm, p, (0.006, 0.006, 0.006), rot_euler_g=(0, toe_yaw, 0), mat_idx=metal_idx)


# ---------------------------------------------------------------------------
# Refined Athletic Human Body Builder (Natural Clavicles, Slim Waist, Flat Chest Taper)
# ---------------------------------------------------------------------------
def build_anatomical_body(bm, cfg, mat_idx_map):
    """
    Build grounded lower body + lean athletic sculpted torso + tailored workwear.
    Eliminates barrel-chest bulge, bulbous collar pillows, and thick hip spheres.
    """
    h = cfg["height_scale"]   # ~0.96 - 1.03
    w = cfg["build_scale"]    # ~0.95 - 1.04 (natural athletic spread)

    pants_i = mat_idx_map[cfg["pants_mat"]]
    shirt_i = mat_idx_map[cfg["shirt_mat"]]
    boot_i = mat_idx_map[cfg["boot_mat"]]
    sole_i = mat_idx_map["rubber_sole"]
    belt_i = mat_idx_map["leather_apron"]
    buckle_i = mat_idx_map["brass_buckle"]
    metal_i = mat_idx_map["dark_metal"]

    # 1. Work Boots planted firmly on y=0.0
    stance_x = 0.102 * w
    build_work_boot(bm, +stance_x, +0.09, boot_i, sole_i, buckle_i)
    build_work_boot(bm, -stance_x, -0.09, boot_i, sole_i, buckle_i)

    # 2. Natural Athletic Work Trousers / Jeans
    for side_sign in (-1.0, 1.0):
        leg_rings = []
        leg_prof = [
            (0.115 * h, 1.00,  0.002, 0.058 * w, 0.062 * w),
            (0.245 * h, 0.99, -0.005, 0.062 * w, 0.066 * w),
            (0.385 * h, 0.97, -0.006, 0.068 * w, 0.072 * w),
            (0.505 * h, 0.96,  0.007, 0.066 * w, 0.070 * w),
            (0.655 * h, 0.93,  0.004, 0.077 * w, 0.082 * w),
            (0.805 * h, 0.86,  0.000, 0.085 * w, 0.090 * w),
            (0.905 * h, 0.72, -0.003, 0.084 * w, 0.088 * w),
        ]
        for (ly, cxr, cz, rx, rz) in leg_prof:
            leg_rings.append(ellipse_ring(side_sign * stance_x * cxr, ly, cz, rx, rz, segs=16))
        bm_add_loft(bm, leg_rings, mat_idx=pants_i, cap_start=True, cap_end=True, uv_u_scale=1.5, uv_v_scale=2.2)

        # Flat-lying cargo pockets hugging outer thighs (no wing fins!)
        if cfg.get("cargo_pockets"):
            bm_box_g(
                bm,
                (side_sign * (stance_x * 0.93 + 0.076 * w), 0.63 * h, 0.004),
                (0.014 * w, 0.140 * h, 0.092 * w),
                rot_euler_g=(0.0, 0.0, side_sign * 0.04),
                mat_idx=pants_i, bevel=0.004
            )

    # 3. Natural Slim Pelvis & Waistband (flatter front-to-back depth!)
    pelvis_rings = [
        ellipse_ring(0.0, 0.855 * h, -0.004, 0.150 * w, 0.094 * w, segs=22),
        ellipse_ring(0.0, 0.920 * h, -0.004, 0.158 * w, 0.098 * w, segs=22),
        ellipse_ring(0.0, 0.985 * h,  0.000, 0.153 * w, 0.095 * w, segs=22),
    ]
    bm_add_loft(bm, pelvis_rings, mat_idx=pants_i, cap_start=True, cap_end=True, uv_u_scale=2.0, uv_v_scale=0.6)

    # Work Belt + Brass Buckle
    belt_rings = [
        ellipse_ring(0.0, 0.964 * h, 0.001, 0.157 * w, 0.099 * w, segs=22),
        ellipse_ring(0.0, 1.000 * h, 0.001, 0.157 * w, 0.099 * w, segs=22),
    ]
    bm_add_loft(bm, belt_rings, mat_idx=belt_i, cap_start=True, cap_end=True)
    bm_box_g(bm, (0.0, 0.982 * h, 0.102 * w), (0.048 * w, 0.036 * h, 0.012), mat_idx=buckle_i, bevel=0.0025)

    # 4. Athletic Natural Torso (Slim Waist -> Tapered Ribcage -> Broad Square Clavicles -> Crisp Neck Base)
    torso_prof = [
        (0.962 * h, 0.000, 0.152 * w, 0.095 * w, 0.000, 0.000, 0.000),  # tucked hem
        (1.045 * h, 0.002, 0.148 * w, 0.094 * w, 0.002, 0.003, 0.000),  # athletic slim waist
        (1.155 * h, 0.005, 0.168 * w, 0.103 * w, 0.007, 0.005, 0.000),  # ribcage taper
        (1.275 * h, 0.006, 0.194 * w, 0.110 * w, 0.012, 0.006, 0.000),  # natural chest / pectorals
        (1.372 * h, 0.002, 0.206 * w, 0.098 * w, 0.008, 0.005, 0.008),  # upper chest / deltoid root
        (1.416 * h, -0.002, 0.198 * w, 0.088 * w, 0.002, 0.004, 0.012), # square athletic clavicle shelf!
        (1.452 * h, -0.005, 0.112 * w, 0.070 * w, 0.000, 0.002, 0.000), # compact trapezius transition
        (1.482 * h, -0.006, 0.064 * w, 0.060 * w, 0.000, 0.000, 0.000), # clean collar opening
    ]
    torso_rings = []
    for (ty, tz, rx, rz, pec, spine, clav) in torso_prof:
        def t_deform(th, lx, ly, lz, pec=pec, spine=spine, clav=clav):
            sin_t = math.sin(th)
            cos_t = math.cos(th)
            # Flatten front abdomen/chest slightly for natural human cross-section
            if sin_t > 0.35:
                lz *= 0.94
            if sin_t > 0.25 and pec > 0.0:
                ang = abs(math.atan2(cos_t, sin_t))
                p_bump = math.exp(-(((ang - 0.52) / 0.32) ** 2))
                lz += pec * p_bump
            if sin_t > 0.20 and clav > 0.0:
                # Subtle horizontal clavicle contour
                lz += clav * 0.45 * math.exp(-(((abs(cos_t) - 0.45) / 0.30) ** 2))
            if sin_t < -0.5 and spine > 0.0:
                ang_b = abs(math.atan2(cos_t, -sin_t))
                lz += spine * math.exp(-((ang_b / 0.22) ** 2))
            return lx, ly, lz
        torso_rings.append(ellipse_ring(0.0, ty, tz, rx, rz, segs=26, deform_fn=t_deform))
    bm_add_loft(bm, torso_rings, mat_idx=shirt_i, cap_start=True, cap_end=True, uv_u_scale=2.2, uv_v_scale=1.6)

    # Cleanly Seated Collar or Low-Draped Hoodie Hood (never a giant pillow behind the neck!)
    if cfg.get("has_hood"):
        # Clean snug crew neckline ring around neck base
        neck_ring = [
            ellipse_ring(0.0, 1.464 * h, -0.005, 0.072 * w, 0.066 * w, segs=20),
            ellipse_ring(0.0, 1.488 * h, -0.006, 0.066 * w, 0.062 * w, segs=20),
        ]
        bm_add_loft(bm, neck_ring, mat_idx=shirt_i, cap_start=True, cap_end=True)
        # Flat folded fabric hood resting low across upper back/shoulders
        hood_back = [
            ellipse_ring(0.0, 1.385 * h, -0.098 * w, 0.096 * w, 0.032 * w, segs=16, rot_x=0.15),
            ellipse_ring(0.0, 1.435 * h, -0.096 * w, 0.102 * w, 0.034 * w, segs=16, rot_x=0.22),
            ellipse_ring(0.0, 1.472 * h, -0.076 * w, 0.086 * w, 0.028 * w, segs=16, rot_x=0.30),
        ]
        bm_add_loft(bm, hood_back, mat_idx=shirt_i, cap_start=True, cap_end=True)
        if cfg.get("inner_tee_mat"):
            tee_i = mat_idx_map[cfg["inner_tee_mat"]]
            tee_rings = [
                ellipse_ring(0.0, 1.35 * h, 0.034 * w, 0.044 * w, 0.070 * w, segs=14),
                ellipse_ring(0.0, 1.43 * h, 0.014 * w, 0.056 * w, 0.068 * w, segs=14),
                ellipse_ring(0.0, 1.470 * h, -0.004, 0.058 * w, 0.058 * w, segs=14),
            ]
            bm_add_loft(bm, tee_rings, mat_idx=tee_i, cap_start=True, cap_end=True)
            bm_box_g(bm, (0.0, 1.155 * h, 0.111 * w), (0.009, 0.34 * h, 0.008), mat_idx=metal_i)
            for side_sign in (-1.0, 1.0):
                bm_box_g(
                    bm,
                    (side_sign * 0.074 * w, 1.055 * h, 0.096 * w),
                    (0.088 * w, 0.095 * h, 0.012),
                    rot_euler_g=(0.0, -side_sign * 0.24, 0.0),
                    mat_idx=shirt_i, bevel=0.005
                )
    else:
        col_rings = [
            ellipse_ring(0.0, 1.466 * h, -0.005, 0.074 * w, 0.068 * w, segs=20),
            ellipse_ring(0.0, 1.494 * h, -0.007, 0.070 * w, 0.064 * w, segs=20),
        ]
        bm_add_loft(bm, col_rings, mat_idx=shirt_i, cap_start=True, cap_end=True)
        bm_box_g(bm, (0.0, 1.22 * h, 0.112 * w), (0.020, 0.40 * h, 0.008), mat_idx=shirt_i, bevel=0.002)
        for side_sign in (-1.0, 1.0):
            bm_box_g(
                bm,
                (side_sign * 0.084 * w, 1.285 * h, 0.112 * w),
                (0.068 * w, 0.082 * h, 0.010),
                rot_euler_g=(0.0, -side_sign * 0.24, 0.0),
                mat_idx=shirt_i, bevel=0.004
            )

    # 5. Archetype-Specific Layered Gear
    if cfg.get("has_leather_apron"):
        apron_i = mat_idx_map["leather_apron"]
        bib_specs = [
            (0.76 * h, 0.158 * w, 0.112 * w, 0.012),
            (0.96 * h, 0.152 * w, 0.112 * w, 0.012),
            (1.14 * h, 0.128 * w, 0.120 * w, 0.011),
            (1.29 * h, 0.106 * w, 0.124 * w, 0.010),
        ]
        bib_rings = []
        for (by, hw, z_ctr, thick) in bib_specs:
            ring = []
            n_arc = 10
            for i in range(n_arc):
                u = (i / (n_arc - 1)) * 2.0 - 1.0
                px = u * hw
                curve_z = z_ctr - (u * u) * (hw * 0.30)
                ring.append((px, by, curve_z + thick * 0.5))
            for i in range(n_arc - 1, -1, -1):
                u = (i / (n_arc - 1)) * 2.0 - 1.0
                px = u * hw
                curve_z = z_ctr - (u * u) * (hw * 0.30)
                ring.append((px, by, curve_z - thick * 0.5))
            bib_rings.append(ring)
        bm_add_loft(bm, bib_rings, mat_idx=apron_i, cap_start=True, cap_end=True, uv_u_scale=1.4, uv_v_scale=1.4)
        bm_box_g(bm, (0.0, 0.94 * h, 0.121 * w), (0.168 * w, 0.105 * h, 0.016), mat_idx=apron_i, bevel=0.005)
        bm_box_g(bm, (0.0, 1.21 * h, 0.129 * w), (0.090 * w, 0.068 * h, 0.012), mat_idx=apron_i, bevel=0.004)
        for side_sign in (-1.0, 1.0):
            bm_cyl_g(
                bm,
                (side_sign * 0.086 * w, 1.285 * h, 0.114 * w),
                (side_sign * 0.090 * w, 1.435 * h, 0.018 * w),
                0.010, 0.010, segs=8, mat_idx=apron_i
            )
            bm_cyl_g(
                bm,
                (side_sign * 0.090 * w, 1.435 * h, 0.018 * w),
                (side_sign * 0.084 * w, 1.12 * h, -0.106 * w),
                0.010, 0.010, segs=8, mat_idx=apron_i
            )
            bm_box_g(bm, (side_sign * 0.085 * w, 1.275 * h, 0.124 * w), (0.012, 0.012, 0.008), mat_idx=buckle_i)

    if cfg.get("has_tool_pouch"):
        tan_i = mat_idx_map["leather_tan"]
        for side_sign in (-1.0, 1.0):
            bm_box_g(
                bm,
                (side_sign * 0.166 * w, 0.92 * h, 0.036 * w),
                (0.054 * w, 0.155 * h, 0.112 * w),
                rot_euler_g=(0.0, -side_sign * 0.18, side_sign * 0.06),
                mat_idx=tan_i, bevel=0.008
            )
            bm_box_g(
                bm,
                (side_sign * 0.190 * w, 0.90 * h, 0.044 * w),
                (0.032 * w, 0.100 * h, 0.082 * w),
                rot_euler_g=(0.0, -side_sign * 0.18, side_sign * 0.06),
                mat_idx=tan_i, bevel=0.006
            )
        bm_box_g(bm, (-0.135 * w, 0.94 * h, -0.095 * w), (0.044, 0.048, 0.026), mat_idx=metal_i, bevel=0.004)

    # Slim Tailored Hi-Vis Utility Vest hugging torso cleanly (zero barrel bloat!)
    if cfg.get("has_hivis_vest"):
        vest_i = mat_idx_map["hivis_lime"]
        stripe_i = mat_idx_map["hivis_stripe"]
        vest_rings = [
            ellipse_ring(0.0, 0.992 * h, 0.002, 0.162 * w, 0.105 * w, segs=26),
            ellipse_ring(0.0, 1.135 * h, 0.005, 0.175 * w, 0.114 * w, segs=26),
            ellipse_ring(0.0, 1.275 * h, 0.006, 0.200 * w, 0.120 * w, segs=26),
            ellipse_ring(0.0, 1.356 * h, 0.002, 0.192 * w, 0.108 * w, segs=26),
        ]
        bm_add_loft(bm, vest_rings, mat_idx=vest_i, cap_start=True, cap_end=True, uv_u_scale=2.0, uv_v_scale=1.2)
        band_rings = [
            ellipse_ring(0.0, 1.065 * h, 0.004, 0.172 * w, 0.113 * w, segs=26),
            ellipse_ring(0.0, 1.106 * h, 0.005, 0.177 * w, 0.116 * w, segs=26),
        ]
        bm_add_loft(bm, band_rings, mat_idx=stripe_i, cap_start=False, cap_end=False)
        band2_rings = [
            ellipse_ring(0.0, 1.238 * h, 0.006, 0.198 * w, 0.121 * w, segs=26),
            ellipse_ring(0.0, 1.276 * h, 0.006, 0.203 * w, 0.122 * w, segs=26),
        ]
        bm_add_loft(bm, band2_rings, mat_idx=stripe_i, cap_start=False, cap_end=False)
        bm_box_g(bm, (0.0, 1.175 * h, 0.122 * w), (0.010, 0.33 * h, 0.005), mat_idx=metal_i)
        bm_box_g(
            bm,
            (0.078 * w, 1.175 * h, 0.119 * w),
            (0.048 * w, 0.056 * h, 0.006),
            rot_euler_g=(0.0, -0.24, 0.0),
            mat_idx=metal_i, bevel=0.002
        )

    anchors = {
        "head": (0.0, 1.494 * h, -0.005),
        "arm_l": (+0.194 * w, 1.392 * h, 0.000),
        "arm_r": (-0.194 * w, 1.392 * h, 0.000),
    }
    return anchors


# ---------------------------------------------------------------------------
# Refined Articulated Arms & Proportional Hands
# ---------------------------------------------------------------------------
def build_arm_meshes(parent_node, side_sign, shoulder_pos, cfg, mat_list, mat_idx_map, seated_pose=False):
    h = cfg["height_scale"]
    w = cfg["build_scale"]
    tag = "l" if side_sign > 0 else "r"

    arm_pivot = make_empty("arm_" + tag, parent=parent_node, loc_g=shoulder_pos)

    sleeve_i = mat_idx_map[cfg["shirt_mat"]]
    skin_i = mat_idx_map[cfg["skin_mat"]]
    hand_i = mat_idx_map[cfg["glove_mat"]] if cfg.get("glove_mat") else skin_i
    rolled = bool(cfg.get("rolled_sleeves"))
    cuff_shirt = mat_idx_map.get(cfg.get("cuff_mat")) if cfg.get("cuff_mat") else None

    # Natural lean arm proportions hanging cleanly beside torso
    arm_slim = 0.86 if cfg.get("feminine") else 1.0
    elbow_local = (
        (side_sign * 0.036 * w, -0.270 * h, 0.048 * h)
        if seated_pose else
        (side_sign * 0.042 * w, -0.275 * h, 0.008)
    )
    bm_up = bmesh.new()
    up_prof = [
        (-side_sign * 0.036 * w,  0.030 * h, 0.000, 0.034 * w * arm_slim, 0.044 * w * arm_slim),
        ( side_sign * 0.006 * w,  0.010 * h, 0.002, 0.047 * w * arm_slim, 0.051 * w * arm_slim),
        ( side_sign * 0.025 * w, -0.042 * h, 0.006, 0.046 * w * arm_slim, 0.048 * w * arm_slim),
        ( side_sign * 0.032 * w, -0.125 * h, elbow_local[2] * 0.35, 0.043 * w * arm_slim, 0.044 * w * arm_slim),
        ( side_sign * 0.036 * w, -0.205 * h, elbow_local[2] * 0.70, 0.040 * w * arm_slim, 0.041 * w * arm_slim),
        (elbow_local[0], elbow_local[1] - 0.018 * h, elbow_local[2], 0.038 * w * arm_slim, 0.039 * w * arm_slim),
    ]
    up_rings = [ellipse_ring(px, py, pz, rx, rz, segs=14) for (px, py, pz, rx, rz) in up_prof]
    bm_add_loft(bm_up, up_rings, mat_idx=sleeve_i, cap_start=True, cap_end=True, uv_u_scale=1.2, uv_v_scale=1.2)
    if rolled:
        cuff_rings = [
            ellipse_ring(elbow_local[0] * 0.94, -0.220 * h, 0.006, 0.046 * w * arm_slim, 0.047 * w * arm_slim, segs=14),
            ellipse_ring(elbow_local[0] * 0.98, -0.264 * h, 0.008, 0.045 * w * arm_slim, 0.046 * w * arm_slim, segs=14),
        ]
        bm_add_loft(bm_up, cuff_rings, mat_idx=sleeve_i, cap_start=True, cap_end=True)

    finalize_mesh_obj(f"{cfg['name']}_upper_{tag}", bm_up, mat_list, parent=arm_pivot, subsurf=1)

    forearm_pivot = make_empty("forearm_" + tag, parent=arm_pivot, loc_g=elbow_local)
    bm_fa = bmesh.new()
    fa_mat = skin_i if rolled else sleeve_i

    if seated_pose:
        # Forearms extend forward comfortably to rest near conference tabletop
        wrist_pos = (-side_sign * 0.048 * w, -0.055 * h, 0.245 * h)
        fa_prof = [
            (0.0,  0.020 * h, -0.014, 0.038 * w * arm_slim, 0.039 * w * arm_slim),
            (0.0,  0.002 * h,  0.018, 0.039 * w * arm_slim, 0.040 * w * arm_slim),
            (-side_sign * 0.016 * w, -0.020 * h, 0.095 * h, 0.036 * w * arm_slim, 0.037 * w * arm_slim),
            (-side_sign * 0.034 * w, -0.040 * h, 0.175 * h, 0.031 * w * arm_slim, 0.032 * w * arm_slim),
            (wrist_pos[0], wrist_pos[1], wrist_pos[2], 0.027 * w * arm_slim, 0.028 * w * arm_slim),
        ]
        fa_rings = [ellipse_ring(px, py, pz, rx, rz, segs=14, rot_x=1.25) for (px, py, pz, rx, rz) in fa_prof]
        bm_add_loft(bm_fa, fa_rings, mat_idx=fa_mat, cap_start=True, cap_end=True, uv_u_scale=1.0, uv_v_scale=1.0)
        if cuff_shirt is not None:
            cuff_r = [
                ellipse_ring(wrist_pos[0], wrist_pos[1], wrist_pos[2] - 0.008, 0.026 * w * arm_slim, 0.027 * w * arm_slim, segs=12, rot_x=1.25),
                ellipse_ring(wrist_pos[0], wrist_pos[1] - 0.003, wrist_pos[2] + 0.016, 0.025 * w * arm_slim, 0.026 * w * arm_slim, segs=12, rot_x=1.25),
            ]
            bm_add_loft(bm_fa, cuff_r, mat_idx=cuff_shirt, cap_start=True, cap_end=True)

        wx, wy, wz = wrist_pos[0], wrist_pos[1] - 0.004, wrist_pos[2] + 0.014
        palm_rings = [
            ellipse_ring(wx, wy, wz, 0.024 * w * arm_slim, 0.018 * w * arm_slim, segs=12, rot_x=1.42),
            ellipse_ring(wx - side_sign * 0.004, wy - 0.006, wz + 0.046 * h, 0.030 * w * arm_slim, 0.013 * w * arm_slim, segs=12, rot_x=1.45),
            ellipse_ring(wx - side_sign * 0.006, wy - 0.009, wz + 0.084 * h, 0.027 * w * arm_slim, 0.010 * w * arm_slim, segs=12, rot_x=1.48),
        ]
        bm_add_loft(bm_fa, palm_rings, mat_idx=hand_i, cap_start=True, cap_end=True)
        for fi in range(4):
            fx_off = (fi - 1.5) * 0.014 * w * arm_slim
            bm_cyl_g(
                bm_fa,
                (wx + fx_off, wy - 0.009, wz + 0.080 * h),
                (wx + fx_off, wy - 0.016, wz + 0.132 * h),
                0.0062 * w * arm_slim, 0.0048 * w * arm_slim, segs=6, mat_idx=hand_i
            )
        bm_cyl_g(
            bm_fa,
            (wx - side_sign * 0.022 * w, wy - 0.007, wz + 0.034 * h),
            (wx - side_sign * 0.044 * w, wy - 0.010, wz + 0.072 * h),
            0.0072 * w * arm_slim, 0.0056 * w * arm_slim, segs=6, mat_idx=hand_i
        )
    else:
        wrist_pos = (-side_sign * 0.010, -0.242 * h, 0.074 * h)
        fa_prof = [
            (0.0,  0.024 * h, -0.006, 0.039 * w * arm_slim, 0.040 * w * arm_slim),
            (0.0, -0.008 * h,  0.004, 0.040 * w * arm_slim, 0.041 * w * arm_slim),
            (-side_sign * 0.003, -0.078 * h, 0.026 * h, 0.037 * w * arm_slim, 0.038 * w * arm_slim),
            (-side_sign * 0.007, -0.165 * h, 0.052 * h, 0.031 * w * arm_slim, 0.032 * w * arm_slim),
            (wrist_pos[0], wrist_pos[1], wrist_pos[2], 0.026 * w * arm_slim, 0.027 * w * arm_slim),
        ]
        fa_rings = [ellipse_ring(px, py, pz, rx, rz, segs=14, rot_x=0.28) for (px, py, pz, rx, rz) in fa_prof]
        bm_add_loft(bm_fa, fa_rings, mat_idx=fa_mat, cap_start=True, cap_end=True, uv_u_scale=1.0, uv_v_scale=1.0)

        wx, wy, wz = wrist_pos
        palm_rings = [
            ellipse_ring(wx, wy, wz, 0.023 * w * arm_slim, 0.026 * w * arm_slim, segs=12, rot_x=0.32),
            ellipse_ring(wx, wy - 0.042 * h, wz + 0.018 * h, 0.016 * w * arm_slim, 0.034 * w * arm_slim, segs=12, rot_x=0.32),
            ellipse_ring(wx, wy - 0.078 * h, wz + 0.032 * h, 0.014 * w * arm_slim, 0.030 * w * arm_slim, segs=12, rot_x=0.32),
        ]
        bm_add_loft(bm_fa, palm_rings, mat_idx=hand_i, cap_start=True, cap_end=True)

        bm_cyl_g(
            bm_fa,
            (wx - side_sign * 0.010, wy - 0.028 * h, wz + 0.028 * h),
            (wx - side_sign * 0.024, wy - 0.058 * h, wz + 0.050 * h),
            0.0085 * w * arm_slim, 0.0068 * w * arm_slim, segs=8, mat_idx=hand_i
        )
        for fi in range(4):
            fz_off = (fi - 1.5) * 0.013 * w * arm_slim
            p_knuckle = (wx, wy - 0.074 * h, wz + 0.032 * h + fz_off)
            p_mid = (wx - side_sign * 0.012, wy - 0.104 * h, wz + 0.042 * h + fz_off)
            p_tip = (wx - side_sign * 0.022, wy - 0.098 * h, wz + 0.036 * h + fz_off)
            bm_cyl_g(bm_fa, p_knuckle, p_mid, 0.0068 * w * arm_slim, 0.0058 * w * arm_slim, segs=6, mat_idx=hand_i)
            bm_cyl_g(bm_fa, p_mid, p_tip, 0.0058 * w * arm_slim, 0.0048 * w * arm_slim, segs=6, mat_idx=hand_i)

        # Cleanly gripped held tools in right hand (positioned neatly below fingers so zero wrist clipping)
        if side_sign < 0:
            tool = cfg.get("held_tool")
            steel_i = mat_idx_map["steel_tool"]
            dark_i = mat_idx_map["dark_metal"]
            red_i = mat_idx_map["tool_red"]
            amber_i = mat_idx_map["tool_amber"]
            tape_i = mat_idx_map["tape_tan"]
            hx = wx + 0.020
            hy = wy - 0.088 * h
            hz = wz + 0.048 * h

            if tool == "caliper":
                bm_box_g(bm_fa, (hx, hy, hz + 0.05), (0.010, 0.018, 0.20), mat_idx=steel_i, bevel=0.002)
                bm_box_g(bm_fa, (hx, hy + 0.020, hz + 0.12), (0.010, 0.048, 0.018), mat_idx=steel_i, bevel=0.002)
                bm_box_g(bm_fa, (hx, hy + 0.018, hz + 0.06), (0.012, 0.042, 0.020), mat_idx=dark_i, bevel=0.002)
            elif tool == "driver":
                bm_box_g(bm_fa, (hx, hy, hz), (0.026, 0.100, 0.036), rot_euler_g=(0.22, 0, 0), mat_idx=red_i, bevel=0.005)
                bm_box_g(bm_fa, (hx, hy - 0.058, hz - 0.01), (0.044, 0.036, 0.068), mat_idx=dark_i, bevel=0.005)
                bm_cyl_g(bm_fa, (hx, hy + 0.044, hz - 0.035), (hx, hy + 0.044, hz + 0.092), 0.022, 0.020, segs=12, mat_idx=red_i)
                bm_cyl_g(bm_fa, (hx, hy + 0.044, hz + 0.092), (hx, hy + 0.044, hz + 0.138), 0.013, 0.009, segs=10, mat_idx=steel_i)
            elif tool == "deburr":
                bm_cyl_g(bm_fa, (hx, hy, hz - 0.035), (hx, hy, hz + 0.068), 0.014, 0.012, segs=10, mat_idx=amber_i)
                bm_cyl_g(bm_fa, (hx, hy, hz + 0.068), (hx, hy, hz + 0.155), 0.0045, 0.0028, segs=8, mat_idx=steel_i)
            elif tool == "tape_gun":
                # Compact industrial dark-metal carton tape dispenser held cleanly forward
                bm_box_g(bm_fa, (hx, hy, hz + 0.01), (0.022, 0.088, 0.030), rot_euler_g=(0.20, 0, 0), mat_idx=dark_i, bevel=0.004)
                bm_box_g(bm_fa, (hx, hy + 0.042, hz + 0.065), (0.048, 0.072, 0.088), mat_idx=dark_i, bevel=0.004)
                bm_cyl_g(bm_fa, (hx - 0.021, hy + 0.048, hz + 0.052), (hx + 0.021, hy + 0.048, hz + 0.052), 0.042, 0.042, segs=16, mat_idx=tape_i)
                bm_box_g(bm_fa, (hx, hy + 0.026, hz + 0.112), (0.046, 0.018, 0.010), mat_idx=steel_i)

    finalize_mesh_obj(f"{cfg['name']}_forearm_{tag}", bm_fa, mat_list, parent=forearm_pivot, subsurf=1)
    return arm_pivot


def build_worker(cfg, mats):
    mat_names = list(mats.keys())
    mat_list = [mats[k] for k in mat_names]
    mat_idx_map = {k: i for i, k in enumerate(mat_names)}

    root = make_empty(cfg["name"], loc_g=(0.0, 0.0, 0.0))

    bm_body = bmesh.new()
    anchors = build_anatomical_body(bm_body, cfg, mat_idx_map)
    finalize_mesh_obj(cfg["name"] + "_body", bm_body, mat_list, parent=root, subsurf=1)

    head_pivot = make_empty("head", parent=root, loc_g=anchors["head"])
    bm_head = bmesh.new()
    lip_key = "lip_deep" if cfg["skin_mat"] == "skin_deep" else "lip_natural"
    build_sculpted_head(
        bm_head,
        skin_idx=mat_idx_map[cfg["skin_mat"]],
        lip_idx=mat_idx_map[lip_key],
        eye_w_idx=mat_idx_map["eye_white"],
        eye_iris_idx=mat_idx_map["eye_iris"],
        eye_d_idx=mat_idx_map["eye_dark"],
        hair_idx=mat_idx_map[cfg["hair_mat"]],
        head_scale=cfg.get("head_scale", 1.0),
        feminine=cfg.get("feminine", False),
        has_mustache=cfg.get("has_mustache", False),
        has_beard=cfg.get("has_beard", False),
        has_ponytail=cfg.get("has_ponytail", False),
        hair_style="short_under",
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

    build_arm_meshes(root, +1.0, anchors["arm_l"], cfg, mat_list, mat_idx_map, seated_pose=False)
    build_arm_meshes(root, -1.0, anchors["arm_r"], cfg, mat_list, mat_idx_map, seated_pose=False)

    return root


# ---------------------------------------------------------------------------
# Seated Executive Investor Archetypes (Tailored Suit Blazer, Shirt/Blouse, Tie/Lapels)
# ---------------------------------------------------------------------------
def build_investor(cfg, mats):
    """
    Build seated-ready executive investor facing +Z with:
      - Lower body seated cleanly at chair cushion height (y ~ 0.46m), feet on y = 0.0
      - Articulated 'torso' pivot at waist so investors physically lean forward / lean back!
      - Tailored blazer with crisp notched lapels, inner shirt/blouse, optional silk tie
      - Articulated 'head', 'arm_l' (-> 'forearm_l'), 'arm_r' (-> 'forearm_r') pivots
    """
    mat_names = list(mats.keys())
    mat_list = [mats[k] for k in mat_names]
    mi = {k: i for i, k in enumerate(mat_names)}

    h = cfg["height_scale"]
    w = cfg["build_scale"]
    fem = bool(cfg.get("feminine"))
    suit_i = mi[cfg["shirt_mat"]]
    inner_i = mi[cfg["inner_shirt_mat"]]
    tie_i = mi.get(cfg.get("tie_mat")) if cfg.get("tie_mat") else None
    shoe_i = mi["dress_shoe_black"]
    sole_i = mi["rubber_sole"]
    metal_i = mi["gold_accent"]

    root = make_empty(cfg["name"], loc_g=(0.0, 0.0, 0.0))

    # 1. Seated Lower Body (Pelvis on seat cushion y=0.46, thighs forward +Z, calves down to oxfords on y=0.0)
    bm_legs = bmesh.new()
    seat_y = 0.47 * h
    stance_x = (0.094 if fem else 0.106) * w

    # Seated pelvis
    pelvis_r = [
        ellipse_ring(0.0, seat_y - 0.06, -0.02, 0.166 * w, 0.118 * w, segs=22),
        ellipse_ring(0.0, seat_y + 0.02, -0.01, 0.168 * w, 0.116 * w, segs=22),
        ellipse_ring(0.0, seat_y + 0.09,  0.00, 0.152 * w, 0.100 * w, segs=22),
    ]
    bm_add_loft(bm_legs, pelvis_r, mat_idx=suit_i, cap_start=True, cap_end=True)

    # Seated thighs (+Z) + calves (down to y=0.08) + polished dress shoes
    for side_sign in (-1.0, 1.0):
        knee_x = side_sign * stance_x * (1.02 if fem else 1.12)
        knee_y = seat_y - 0.01
        knee_z = 0.40 * h

        thigh_rings = [
            ellipse_ring(side_sign * stance_x * 0.78, seat_y + 0.01, 0.02, 0.080 * w, 0.078 * w, segs=14, rot_x=1.48),
            ellipse_ring(side_sign * stance_x * 0.90, seat_y,        0.16 * h, 0.078 * w, 0.075 * w, segs=14, rot_x=1.54),
            ellipse_ring(side_sign * stance_x * 1.00, seat_y - 0.01, 0.30 * h, 0.070 * w, 0.068 * w, segs=14, rot_x=1.56),
            ellipse_ring(knee_x,                      knee_y - 0.02, knee_z,   0.063 * w, 0.064 * w, segs=14, rot_x=1.20),
        ]
        bm_add_loft(bm_legs, thigh_rings, mat_idx=suit_i, cap_start=True, cap_end=True)

        foot_x = side_sign * stance_x * (0.98 if fem else 1.08)
        foot_z = 0.41 * h
        calf_rings = [
            ellipse_ring(knee_x, knee_y - 0.01, knee_z, 0.063 * w, 0.064 * w, segs=14),
            ellipse_ring(foot_x, 0.30 * h,      foot_z, 0.060 * w, 0.062 * w, segs=14),
            ellipse_ring(foot_x, 0.17 * h,      foot_z, 0.054 * w, 0.056 * w, segs=14),
            ellipse_ring(foot_x, 0.08 * h,      foot_z, 0.050 * w, 0.052 * w, segs=14),
        ]
        bm_add_loft(bm_legs, calf_rings, mat_idx=suit_i, cap_start=True, cap_end=True)

        # Dress shoe planted on boardroom floor at z = foot_z
        bm_shoe = bmesh.new()
        build_work_boot(bm_shoe, 0.0, side_sign * 0.06, shoe_i, sole_i, metal_i, dress_shoe=True)
        bmesh.ops.transform(bm_shoe, matrix=Matrix.Translation(g2b(foot_x, 0.0, foot_z)), verts=bm_shoe.verts)
        # Copy shoe verts into bm_legs via mesh merge cleanly
        mesh_tmp = bpy.data.meshes.new("_tmp_shoe")
        bm_shoe.to_mesh(mesh_tmp)
        bm_shoe.free()
        bm_legs.from_mesh(mesh_tmp)
        bpy.data.meshes.remove(mesh_tmp)

    finalize_mesh_obj(cfg["name"] + "_legs", bm_legs, mat_list, parent=root, subsurf=1)

    # 2. Articulated Torso Pivot at Waist (so investor can lean forward/back during pitch!)
    torso_pivot_y = seat_y + 0.06
    torso_pivot = make_empty("torso", parent=root, loc_g=(0.0, torso_pivot_y, 0.0))

    bm_torso = bmesh.new()
    # Local Y inside torso_pivot runs from -0.04 (hips) up to +0.52 (collar)
    sh_rx = (0.184 if fem else 0.208) * w
    chest_rx = (0.174 if fem else 0.196) * w
    waist_rx = (0.132 if fem else 0.152) * w
    hip_rx = (0.154 if fem else 0.158) * w

    jacket_prof = [
        (-0.075 * h, 0.002, hip_rx,          0.102 * w, 0.000),
        ( 0.040 * h, 0.003, waist_rx,        0.094 * w, 0.002),
        ( 0.160 * h, 0.006, chest_rx * 0.92, 0.104 * w, 0.008),
        ( 0.280 * h, 0.008, chest_rx,        0.111 * w, 0.011 if not fem else 0.015),
        ( 0.376 * h, 0.002, sh_rx,           0.098 * w, 0.004),
        ( 0.422 * h, -0.002, sh_rx * 0.96,   0.086 * w, 0.000),  # crisp tailored blazer shoulder shelf!
        ( 0.458 * h, -0.005, 0.106 * w,      0.068 * w, 0.000),
        ( 0.486 * h, -0.006, 0.060 * w,      0.058 * w, 0.000),
    ]
    j_rings = []
    for (ty, tz, rx, rz, bust) in jacket_prof:
        def j_def(th, lx, ly, lz, bust=bust):
            sin_t = math.sin(th)
            cos_t = math.cos(th)
            if sin_t > 0.35:
                lz *= 0.93
            if sin_t > 0.25 and bust > 0.0:
                ang = abs(math.atan2(cos_t, sin_t))
                lz += bust * math.exp(-(((ang - 0.50) / 0.30) ** 2))
            return lx, ly, lz
        j_rings.append(ellipse_ring(0.0, ty, tz, rx, rz, segs=26, deform_fn=j_def))
    bm_add_loft(bm_torso, j_rings, mat_idx=suit_i, cap_start=True, cap_end=True, uv_u_scale=2.0, uv_v_scale=1.6)

    # Crisp Inner Dress Shirt / Ivory Blouse V-Plastron cleanly proud inside blazer V-opening
    v_specs = [
        (0.200 * h, 0.018 * w, 0.112 * w),
        (0.280 * h, 0.044 * w, 0.120 * w),
        (0.365 * h, 0.062 * w, 0.114 * w),
        (0.432 * h, 0.066 * w, 0.094 * w),
        (0.478 * h, 0.056 * w, 0.064 * w),
    ]
    v_rings = []
    for (vy, hw, vz_front) in v_specs:
        ring = []
        n_arc = 8
        for i in range(n_arc):
            u = (i / (n_arc - 1)) * 2.0 - 1.0
            px = u * hw
            pz = vz_front - (u * u) * 0.018
            ring.append((px, vy, pz))
        for i in range(n_arc - 1, -1, -1):
            u = (i / (n_arc - 1)) * 2.0 - 1.0
            px = u * hw
            pz = vz_front - 0.016 - (u * u) * 0.014
            ring.append((px, vy, pz))
        v_rings.append(ring)
    bm_add_loft(bm_torso, v_rings, mat_idx=inner_i, cap_start=True, cap_end=True)

    # Tailored Notched Blazer Lapels framing the crisp white/ivory V-plastron
    for side_sign in (-1.0, 1.0):
        bm_box_g(
            bm_torso,
            (side_sign * 0.054 * w, 0.325 * h, 0.118 * w),
            (0.036 * w, 0.235 * h, 0.014),
            rot_euler_g=(0.06, -side_sign * 0.28, -side_sign * 0.22),
            mat_idx=suit_i, bevel=0.003
        )
        bm_box_g(
            bm_torso,
            (side_sign * 0.088 * w, 0.085 * h, 0.098 * w),
            (0.062 * w, 0.012, 0.008),
            rot_euler_g=(0.0, -side_sign * 0.28, 0.0),
            mat_idx=suit_i, bevel=0.002
        )

    # Suit jacket collar around back of neck
    col_r = [
        ellipse_ring(0.0, 0.464 * h, -0.006, 0.072 * w, 0.066 * w, segs=20),
        ellipse_ring(0.0, 0.494 * h, -0.008, 0.068 * w, 0.062 * w, segs=20),
    ]
    bm_add_loft(bm_torso, col_r, mat_idx=suit_i, cap_start=True, cap_end=True)

    # Silk Tie & Pocket Square (Male Exec) or Gold Lapel Pin (Female Exec)
    if tie_i is not None:
        bm_box_g(bm_torso, (0.0, 0.452 * h, 0.086 * w), (0.022, 0.024, 0.016), mat_idx=tie_i, bevel=0.004)
        bm_box_g(bm_torso, (0.0, 0.328 * h, 0.119 * w), (0.026, 0.225 * h, 0.010), rot_euler_g=(-0.12, 0.0, 0.0), mat_idx=tie_i, bevel=0.003)
        bm_box_g(bm_torso, (0.092 * w, 0.305 * h, 0.114 * w), (0.036, 0.012, 0.006), rot_euler_g=(0.0, -0.26, 0.08), mat_idx=inner_i, bevel=0.001)
    else:
        bm_box_g(bm_torso, (0.066 * w, 0.345 * h, 0.122 * w), (0.012, 0.012, 0.006), mat_idx=metal_i, bevel=0.003)

    # Suit buttons down front centerline
    for by in (0.140 * h, 0.060 * h):
        bm_box_g(bm_torso, (0.0, by, 0.104 * w), (0.013, 0.013, 0.006), mat_idx=mi["dark_metal"], bevel=0.002)

    finalize_mesh_obj(cfg["name"] + "_torso", bm_torso, mat_list, parent=torso_pivot, subsurf=1)

    # 3. Articulated Head Pivot nested under torso_pivot
    head_pivot = make_empty("head", parent=torso_pivot, loc_g=(0.0, 0.494 * h, -0.005))
    bm_head = bmesh.new()
    build_sculpted_head(
        bm_head,
        skin_idx=mi[cfg["skin_mat"]],
        lip_idx=mi["lip_natural"],
        eye_w_idx=mi["eye_white"],
        eye_iris_idx=mi["eye_iris"],
        eye_d_idx=mi["eye_dark"],
        hair_idx=mi[cfg["hair_mat"]],
        head_scale=cfg.get("head_scale", 1.0),
        feminine=fem,
        hair_style=cfg.get("hair_style", "exec_sidepart"),
    )
    if cfg.get("glasses") == "dress":
        add_safety_glasses(bm_head, mi["glasses_frame"], mi["glasses_clear"], s=cfg.get("head_scale", 1.0), dress=True)
    if fem:
        for side_sign in (-1.0, 1.0):
            bm_box_g(bm_head, (side_sign * 0.078, 0.094, -0.002), (0.008, 0.008, 0.008), mat_idx=metal_i, bevel=0.003)

    finalize_mesh_obj(cfg["name"] + "_head_mesh", bm_head, mat_list, parent=head_pivot, subsurf=1)

    # 4. Seated Articulated Arms nested under torso_pivot
    arm_x = (0.176 if fem else 0.196) * w
    build_arm_meshes(torso_pivot, +1.0, (+arm_x, 0.395 * h, 0.002), cfg, mat_list, mi, seated_pose=True)
    build_arm_meshes(torso_pivot, -1.0, (-arm_x, 0.395 * h, 0.002), cfg, mat_list, mi, seated_pose=True)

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


def render_preview_lineup(characters):
    """Optional Cycles quick studio proof render of all 6 sculpted human archetypes side-by-side."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 20
    scene.render.resolution_x = 1440
    scene.render.resolution_y = 640
    scene.render.filepath = PREVIEW_PNG

    orig_locs = [c.location.copy() for c in characters]
    n = len(characters)
    for idx, c in enumerate(characters):
        c.location = g2b((idx - (n - 1) * 0.5) * 0.86, 0.0, 0.0)

    world = bpy.data.worlds.new("PreviewWorld")
    scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.09, 0.11, 0.15, 1.0)
        bg.inputs["Strength"].default_value = 0.75

    key_d = bpy.data.lights.new("Key", "AREA")
    key_d.energy = 240.0
    key_d.color = (1.0, 0.90, 0.76)
    key_d.size = 3.2
    key_o = bpy.data.objects.new("Key", key_d)
    bpy.context.collection.objects.link(key_o)
    key_o.location = g2b(2.6, 2.6, 3.8)
    key_o.rotation_euler = (g2b(0.0, 1.05, 0.0) - key_o.location).to_track_quat("-Z", "Y").to_euler()

    rim_d = bpy.data.lights.new("Rim", "AREA")
    rim_d.energy = 140.0
    rim_d.color = (0.68, 0.82, 1.0)
    rim_d.size = 2.6
    rim_o = bpy.data.objects.new("Rim", rim_d)
    bpy.context.collection.objects.link(rim_o)
    rim_o.location = g2b(-2.8, 2.2, -2.2)
    rim_o.rotation_euler = (g2b(0.0, 1.05, 0.0) - rim_o.location).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("PreviewCam")
    cam_d.lens = 38.0
    cam_o = bpy.data.objects.new("PreviewCam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    cam_o.location = g2b(0.0, 1.12, 6.1)
    cam_o.rotation_euler = (g2b(0.0, 0.96, 0.0) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_o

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
            "height_scale": 0.99,
            "build_scale": 0.99,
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
            "height_scale": 1.01,
            "build_scale": 0.97,
            "head_scale": 1.00,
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
            "height_scale": 0.96,
            "build_scale": 0.94,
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
            "height_scale": 1.02,
            "build_scale": 1.02,
            "head_scale": 1.02,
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

    investor_specs = [
        {
            "name": "investor_exec_m",
            "height_scale": 1.01,
            "build_scale": 0.98,
            "head_scale": 1.01,
            "feminine": False,
            "shirt_mat": "suit_charcoal",
            "inner_shirt_mat": "shirt_crisp_white",
            "cuff_mat": "shirt_crisp_white",
            "tie_mat": "tie_burgundy",
            "skin_mat": "skin_warm",
            "hair_mat": "hair_saltpepper",
            "hair_style": "exec_sidepart",
            "glasses": "dress",
        },
        {
            "name": "investor_exec_f",
            "height_scale": 0.95,
            "build_scale": 0.92,
            "head_scale": 0.96,
            "feminine": True,
            "shirt_mat": "suit_navy",
            "inner_shirt_mat": "blouse_ivory",
            "cuff_mat": "blouse_ivory",
            "skin_mat": "skin_olive",
            "hair_mat": "hair_chestnut",
            "hair_style": "exec_bob",
        },
    ]

    workers = [build_worker(spec, mats) for spec in worker_specs]
    investors = [build_investor(spec, mats) for spec in investor_specs]
    props = build_prop_pack(mats)

    if os.environ.get("EPIPHANY_RENDER_CREW_PREVIEW") == "1":
        for p in props:
            p.hide_render = True
            for ch in p.children_recursive:
                ch.hide_render = True
        render_preview_lineup(workers + investors)
        for p in props:
            p.hide_render = False
            for ch in p.children_recursive:
                ch.hide_render = False

    export_glb()


if __name__ == "__main__":
    main()
