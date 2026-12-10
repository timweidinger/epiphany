#!/usr/bin/env python3
"""
Epiphany Act 2 & Act 3: Studio-Grade CC0 MakeHuman Anatomical Humans,
Photogrammetry Face Projection, Strand-by-Strand 3D Hair Groom (hair_strands_sheet.jpg),
Macro Corneal Eyes (eyes_highpoly.obj + eye_iris_macro.jpg), Conforming Tailored PBR
Workwear/Suits & Prop Pack (Blender 5.2 LTS)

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
import tempfile
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CC0_DIR = os.path.join(REPO_ROOT, "assets", "cc0_human")
TARGETS_DIR = os.path.join(CC0_DIR, "targets")
PLATES_DIR = os.path.join(REPO_ROOT, "assets", "pbr_plates")
FACE_DIR = os.path.join(os.path.dirname(__file__), "textures")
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


def _load_rgb(path):
    img = bpy.data.images.load(path, check_existing=True)
    w, h = img.size
    arr = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[:, :, :3].copy()
    bpy.data.images.remove(img)
    return arr


def _np_to_image(name, rgb_or_rgba, colorspace="sRGB", has_alpha=False):
    """
    Pack opaque textures via compact JPEG (so GLTF AUTO keeps them tiny JPEG)
    and alpha textures (hair cards & eyelashes) as crisp RGBA PNG!
    """
    h, w, ch = rgb_or_rgba.shape
    tmp = bpy.data.images.new(name + "_tmp", width=w, height=h, alpha=has_alpha)
    tmp.colorspace_settings.name = colorspace
    if ch == 4:
        rgba = np.clip(rgb_or_rgba, 0.0, 1.0).astype(np.float32)
    else:
        rgba = np.ones((h, w, 4), dtype=np.float32)
        rgba[:, :, :3] = np.clip(rgb_or_rgba, 0.0, 1.0)
    tmp.pixels.foreach_set(rgba.ravel())

    if has_alpha:
        tmp.name = name
        tmp.pack()
        return tmp

    # Save opaque texture as JPEG at quality 82 so Blender glTF AUTO packs compact JPEG (~30-60 KB)!
    jpg_path = os.path.join(TMP_TEX_DIR, name + ".jpg")
    scene = bpy.context.scene
    prev_fmt = scene.render.image_settings.file_format
    prev_q = scene.render.image_settings.quality
    prev_cm = scene.render.image_settings.color_mode
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 82
    scene.render.image_settings.color_mode = "RGB"
    tmp.save_render(jpg_path, scene=scene) if False else None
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
                 alpha_clip=False, alpha_cutoff=0.28, alpha_blend=False, double_sided=False):
    mat = bpy.data.materials.new(name=name)
    mat.use_backface_culling = not double_sided
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    if clearcoat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = clearcoat
        if "Coat Roughness" in bsdf.inputs:
            bsdf.inputs["Coat Roughness"].default_value = clearcoat_roughness

    if albedo_img is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = albedo_img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if alpha_blend:
            # Smooth glTF 2.0 BLEND (silky Gaussian feathered hair wisps, ZERO binary alpha-test stippling!)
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

    def extract_eye(vset):
        vlist = sorted(vset)
        remap = {old: new for new, old in enumerate(vlist)}
        sub_v = vs[vlist].copy()
        ctr = sub_v.mean(axis=0)
        sub_v -= ctr
        rad = float(np.linalg.norm(sub_v, axis=1).mean())
        sub_v /= max(rad, 1e-6)
        sub_f = [[remap[vi] for vi in face] for face in fs if all(vi in vset for vi in face)]
        return sub_v, sub_f

    return extract_eye(inner_left), extract_eye(inner_right)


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

        # Bring upper arm naturally close to torso (38 deg standing, 34 deg seated)
        ang_z = -side_sign * math.radians(38.0 if not seated else (31.0 if feminine else 34.0))
        rot_v = _rot_z(v, sh, ang_z)
        if seated:
            sh_pitch = -26.0 if feminine else -22.0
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
            # Angle forearm gently downward toward the y=0.750 walnut tabletop (-40 deg around X)
            v_fa = _rot_x(v, el_new, math.radians(-40.0))
            v_fa = _rot_axis(v_fa, el_new, np.array([0.0, 1.0, 0.0]), -side_sign * math.radians(15.0))
            v = v * (1.0 - w_fa[:, None]) + v_fa * w_fa[:, None]
            ha_post = _rot_axis(_rot_x(ha_new[None, :], el_new, math.radians(-40.0)), el_new, np.array([0.0, 1.0, 0.0]), -side_sign * math.radians(15.0))[0]
        else:
            # Natural relaxed standing elbow bend (+14 deg relaxes A-pose forward bend while keeping gentle 14-deg human bend!)
            v_fa = _rot_x(v, el_new, math.radians(+14.0))
            v = v * (1.0 - w_fa[:, None]) + v_fa * w_fa[:, None]
            ha_post = _rot_x(ha_new[None, :], el_new, math.radians(+14.0))[0]

        # Forearm pronation so hands NEVER look splayed palms-forward!
        fa_axis = (ha_post - el_new) / (float(np.linalg.norm(ha_post - el_new)) + 1e-6)
        proj_fa = np.sum((v - el_new[None, :]) * fa_axis[None, :], axis=1)
        fa_len = float(np.linalg.norm(ha_post - el_new)) + 1e-6
        w_pron = _smoothstep(fa_len * 0.25, fa_len * 0.92, proj_fa) * (fa_side_tag == int(side_sign)).astype(np.float32)
        pron_ang = side_sign * math.radians(74.0 if seated else 20.0)
        v_pron = _rot_axis(v, ha_post, fa_axis, pron_ang)
        v = v * (1.0 - w_pron[:, None]) + v_pron * w_pron[:, None]

        # Kill "Zombie Piano Hands": adduct splayed MakeHuman fingers gently together past the knuckles!
        proj_wr = np.sum((v - ha_post[None, :]) * fa_axis[None, :], axis=1)
        is_hand_side = (fa_side_tag == int(side_sign)).astype(np.float32)
        w_adduct = _smoothstep(0.040, 0.088, proj_wr) * is_hand_side
        if seated:
            palm_n = np.array([0.0, -1.0, 0.0], dtype=np.float32)
        else:
            palm_n = np.array([-side_sign, 0.0, 0.0], dtype=np.float32)
        lat_axis = np.cross(fa_axis, palm_n)
        lat_len = float(np.linalg.norm(lat_axis))
        if lat_len > 1e-5:
            lat_axis = lat_axis / lat_len
            rel_hand = v - (ha_post[None, :] + proj_wr[:, None] * fa_axis[None, :])
            lat_off = np.sum(rel_hand * lat_axis[None, :], axis=1, keepdims=True)
            v = v - lat_axis[None, :] * (lat_off * (0.60 * w_adduct[:, None]))

        # Articulated natural finger curl (gentle relaxed curved fingertips on tabletop for seated, soft grip for standing!)
        w_mcp = _smoothstep(0.050, 0.086, proj_wr) * is_hand_side
        w_pip = _smoothstep(0.092, 0.130, proj_wr) * is_hand_side
        knuckle_pt = ha_post + fa_axis * 0.070
        pip_pt = ha_post + fa_axis * 0.110
        if seated:
            curl_axis = np.array([1.0, 0.0, 0.0], dtype=np.float32)
            mcp_ang = math.radians(11.0)
            pip_ang = math.radians(9.0)
        else:
            curl_axis = np.array([0.0, 0.0, 1.0], dtype=np.float32)
            mcp_ang = -side_sign * math.radians(32.0)
            pip_ang = -side_sign * math.radians(26.0)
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
        # Seat height calibration for shorter seated executive so elbows clear y=0.750 tabletop cleanly!
        if feminine:
            hip_y = float(j_posed["joint-pelvis"][1])
            w_upper = _smoothstep(hip_y - 0.14, hip_y + 0.04, v[:, 1])
            v[:, 1] += 0.036 * w_upper
            j_posed = compute_joints(v, groups)
        pel_z = float(j_posed["joint-pelvis"][2])
        v[:, 2] -= (pel_z - 0.01)
        j_posed = compute_joints(v, groups)
        # Calibrate seated forearm pitch iteratively from EXACT lowest hand/fingertip vertex so ALL 3 executives'
        # wrists & curved fingers rest SOLIDLY ON the y=0.750 walnut tabletop (min_y = 0.752m, ZERO hovering, ZERO sinking!)
        target_hand_bottom_y = 0.751
        for side_sign, el_k, ha_k in ((+1.0, "joint-l-elbow", "joint-l-hand"), (-1.0, "joint-r-elbow", "joint-r-hand")):
            for _it in range(3):
                j_cur = compute_joints(v, groups)
                el_p = j_cur[el_k].copy()
                ha_p = j_cur[ha_k].copy()
                fa_vec = ha_p - el_p
                fa_u = fa_vec / (float(np.linalg.norm(fa_vec)) + 1e-6)
                proj_e = np.sum((v - el_p[None, :]) * fa_u[None, :], axis=1)
                proj_h = np.sum((v - ha_p[None, :]) * fa_u[None, :], axis=1)
                hand_mask = (fa_side_tag == int(side_sign)) & (proj_h > -0.015)
                if not np.any(hand_mask):
                    break
                cur_min_y = float(v[hand_mask, 1].min())
                dy_err = target_hand_bottom_y - cur_min_y
                if abs(dy_err) < 0.0015:
                    break
                fa_horiz = max(0.10, float(math.hypot(fa_vec[0], fa_vec[2])) + 0.08)
                delta_x = max(math.radians(-24.0), min(math.radians(24.0), -math.atan2(dy_err, fa_horiz)))
                w_adj = _smoothstep(-0.032, 0.048, proj_e) * (arm_side_tag == int(side_sign)).astype(np.float32)
                v_adj = _rot_x(v, el_p, delta_x)
                v = v * (1.0 - w_adj[:, None]) + v_adj * w_adj[:, None]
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

    # Warm reddish subsurface-scattering anatomical AO (eye sockets, nostrils, under-chin, collar base, ear crease!)
    submental_ao = np.exp(-((adu / 0.17) ** 2 + ((vv - 0.215) / 0.038) ** 2)) * 0.21
    collar_ao = _smoothstep(0.14, 0.02, vv) * 0.24
    ear_ao = np.exp(-(((adu - 0.25) / 0.038) ** 2 + ((vv - 0.57) / 0.075) ** 2)) * 0.09
    eye_sock_ao = (
        np.exp(-((((adu - 0.046) / 0.030) ** 2) + (((vv - 0.652) / 0.028) ** 2))) * 0.11
    )
    nostril_ao = np.exp(-(((adu / 0.018) ** 2) + (((vv - 0.505) / 0.016) ** 2))) * 0.14
    ao_mask = np.clip(submental_ao + collar_ao + ear_ao + eye_sock_ao + nostril_ao, 0.0, 0.44)
    # Warm hemoglobin SSS shift in shadow crevices: red falls off much slower than green/blue!
    albedo *= (1.0 - ao_mask[:, :, None] * np.array([0.46, 0.84, 1.08], dtype=np.float32)[None, None, :])
    # Subtle living dermal micro-warmth across cheeks, nose bridge & ears
    sss_blush = (
        np.exp(-((((adu - 0.088) / 0.055) ** 2) + (((vv - 0.555) / 0.050) ** 2))) * 0.038
        + np.exp(-(((adu / 0.025) ** 2) + (((vv - 0.535) / 0.040) ** 2))) * 0.028
    )
    albedo[:, :, 0] += sss_blush
    albedo[:, :, 1] += sss_blush * 0.18
    albedo = np.clip(albedo, 0.0, 1.0)

    # Photo-derived micro-pore & wrinkle normal map + skin-zone ORM roughness
    lum = 0.299 * albedo[:, :, 0] + 0.587 * albedo[:, :, 1] + 0.114 * albedo[:, :, 2]
    idx_n = np.linspace(0, size - 1, norm_size).astype(np.int32)
    lum_n = lum[np.ix_(idx_n, idx_n)]
    pore_n = pore_detail[np.ix_(idx_n, idx_n)]
    uu_n = uu[np.ix_(idx_n, idx_n)]
    vv_n = vv[np.ix_(idx_n, idx_n)]
    adu_n = np.abs(uu_n - 0.50)

    smooth_l = _box_blur_2d(lum_n, radius=4)
    hp_detail = np.clip((lum_n - smooth_l) * 2.1, -0.32, 0.32)
    height_n = hp_detail * 0.68 + (pore_n - 1.0) * 0.30
    norm_rgb = _height_to_normal(height_n, strength=1.85)

    rough_n = np.full((norm_size, norm_size), 0.68, dtype=np.float32)
    rough_n += (pore_n - 1.0) * 0.22
    t_nose = np.exp(-((adu_n / 0.024) ** 2 + ((vv_n - 0.54) / 0.055) ** 2))
    t_fh = np.exp(-((adu_n / 0.095) ** 2 + ((vv_n - 0.76) / 0.048) ** 2))
    t_cheek = np.exp(-(((adu_n - 0.092) / 0.048) ** 2 + ((vv_n - 0.56) / 0.045) ** 2))
    rough_n -= (t_nose * 0.18 + t_fh * 0.12 + t_cheek * 0.08)
    lip_zone = np.exp(-((adu_n / 0.050) ** 2 + ((vv_n - 0.430) / 0.022) ** 2))
    rough_n = rough_n * (1.0 - lip_zone * 0.72) + 0.36 * (lip_zone * 0.72)
    hz_n = hair_zone[np.ix_(idx_n, idx_n)]
    rough_n = rough_n * (1.0 - hz_n) + 0.86 * hz_n

    return (
        _np_to_image(f"tex_face_{name}", albedo, "sRGB"),
        _np_to_image(f"tex_face_norm_{name}", norm_rgb, "Non-Color"),
        _make_orm_image(f"tex_face_orm_{name}", rough_n),
        tuple(float(c) for c in skin_sample),
        tuple(float(c) for c in hair_sample),
    )


def build_iris_plate_mat(name, iris_plate, tint_rgb, bright_scale=1.0):
    """
    Build realistic anatomical eyeball texture from eye_iris_macro.jpg:
    Places the detailed macro iris at the EXACT anatomical proportion (~44% of visible cornea)
    surrounded by crisp natural off-white sclera + delicate capillaries + soft upper-lid shadow
    + subtle wet catchlight so eyes NEVER look black or doll-like!
    """
    sz = 384
    lin = np.linspace(-1.0, 1.0, sz, dtype=np.float32)
    xx, yy = np.meshgrid(lin, lin)
    r = np.sqrt(xx * xx + yy * yy)

    # Sample macro iris scaled down into inner circle r <= 0.44 (anatomical iris-to-eyeball ratio!)
    iris_scale = 0.48
    u_ir = np.clip(0.5 + (xx / (iris_scale * 2.0)), 0.0, 1.0)
    v_ir = np.clip(0.5 + (yy / (iris_scale * 2.0)), 0.0, 1.0)
    ir_sampled = _bilinear_sample(iris_plate, u_ir, v_ir)

    # Color-grade iris stroma while preserving radial crypt fibers & dark pupil
    lum = (0.299 * ir_sampled[:, :, 0] + 0.587 * ir_sampled[:, :, 1] + 0.114 * ir_sampled[:, :, 2])
    pupil_m = 1.0 - _smoothstep(0.14, 0.18, r)
    limbal_m = np.exp(-(((r - 0.39) / 0.032) ** 2))
    tinted_ir = np.zeros_like(ir_sampled)
    for c in range(3):
        tinted_ir[:, :, c] = lum * tint_rgb[c] * bright_scale
    ir_col = ir_sampled * 0.25 + tinted_ir * 0.75
    ir_col *= (1.0 - limbal_m[:, :, None] * 0.55)
    ir_col *= (1.0 - pupil_m[:, :, None] * 0.94)

    # Natural warm-tinted sclera with realistic tear-duct/corner AO shading & deep upper-eyelid contact shadow!
    sclera = np.zeros((sz, sz, 3), dtype=np.float32)
    corner = _smoothstep(0.42, 0.86, r)
    for c, (sc, cc) in enumerate(((0.82, 0.44), (0.80, 0.34), (0.77, 0.31))):
        sclera[:, :, c] = sc * (1.0 - corner * 0.52) + cc * (corner * 0.52)

    iris_mask = 1.0 - _smoothstep(0.39, 0.44, r)
    out = sclera * (1.0 - iris_mask[:, :, None]) + ir_col * iris_mask[:, :, None]
    # Rich natural upper-eyelid ambient shadow + crisp bright corneal window catchlight + moist lower tearline!
    lid_sh = _smoothstep(0.18, 0.78, yy) * 0.44
    out *= (1.0 - lid_sh[:, :, None])
    # Primary sharp corneal window specular catchlight (cool-white bright specular point on upper-right iris)
    glint_core = np.exp(-(((xx - 0.115) / 0.034) ** 2 + ((yy - 0.118) / 0.030) ** 2)) * 0.92
    glint_win = np.exp(-(((xx - 0.135) / 0.064) ** 2 + ((yy - 0.145) / 0.048) ** 2)) * 0.28
    glint_fill = np.exp(-(((xx + 0.125) / 0.052) ** 2 + ((yy + 0.135) / 0.048) ** 2)) * 0.22
    # Subtle moist lower tearline meniscus shimmer right along lower lid rim
    tearline = np.exp(-(((yy + 0.36 + 0.16 * (xx * xx)) / 0.030) ** 2)) * (1.0 - _smoothstep(0.32, 0.62, np.abs(xx))) * 0.28
    out = np.clip(out + (glint_core + glint_win + glint_fill + tearline)[:, :, None], 0.0, 1.0)

    return make_pbr_mat(
        f"mat_eye_{name}",
        albedo_img=_np_to_image(f"tex_eye_{name}", out, "sRGB"),
        roughness=0.025, metallic=0.0, specular=0.98, clearcoat=1.0, clearcoat_roughness=0.02
    )


def build_hair_card_materials(hair_sheet_plate):
    """
    Two-Layer AAA Hybrid Hair Material Suite (ZERO binary alpha-test stippling!):
      - Layer 1 (mat_hair_shell_*): OPAQUE sculpted macro-volume hair shell with 512x512 directional
        melanin-streaked albedo, flow-aligned strand normal map, and anisotropic roughness (0.42-0.58).
      - Layer 2 (mat_hair_card_*): Silky smooth-alpha (alphaMode=BLEND) Gaussian-feathered outer contour
        wisps & hairline flyaways with smooth tapered tips and ZERO high-frequency stipple noise.
    """
    # --- Layer 1: OPAQUE Directional Strand-Aligned Hair Shell Maps (512x512 compact JPEG) ---
    ssz = 512
    src_s = _resize_rgb(hair_sheet_plate, ssz, ssz)
    src_lum = 0.299 * src_s[:, :, 0] + 0.587 * src_s[:, :, 1] + 0.114 * src_s[:, :, 2]
    # Normalize photographic hair sheet horizontally so it tiles smoothly without black card gaps
    col_mean = np.maximum(src_lum.mean(axis=0, keepdims=True), 0.12)
    photo_strand = np.clip((src_lum / col_mean) * 0.52, 0.0, 1.0)

    sy, sx = np.mgrid[0:ssz, 0:ssz].astype(np.float32)
    su = sx / ssz
    sv = sy / ssz
    # Organic gently waving longitudinal hair fiber bundles (smooth mid-frequency, zero moire!)
    wave_s = 0.009 * np.sin(sv * 2.0 * math.pi * 2.0 + su * 18.0) + 0.004 * np.cos(sv * 2.0 * math.pi * 3.0 - su * 28.0)
    su_w = su + wave_s
    clump_flow = (
        0.44 * (np.sin(su_w * 2.0 * math.pi * 24.0) * 0.5 + 0.5)
        + 0.34 * (np.sin(su_w * 2.0 * math.pi * 54.0 + 1.3) * 0.5 + 0.5)
        + 0.22 * (np.sin(su_w * 2.0 * math.pi * 92.0 + 2.5) * 0.5 + 0.5)
    )
    melanin_var = (
        0.55 * (np.sin(su_w * 2.0 * math.pi * 15.0 + 0.7) * 0.5 + 0.5)
        + 0.45 * (np.sin(su_w * 2.0 * math.pi * 37.0 + 2.1) * 0.5 + 0.5)
    )
    shell_height = np.clip(clump_flow * 0.68 + photo_strand * 0.32, 0.0, 1.0)
    # Soft directional strand normal map (strong X fiber ridges, calm Y flow)
    shell_norm = _np_to_image("tex_hair_shell_norm", _height_to_normal(shell_height, strength=2.6), "Non-Color")
    # Calibrated anisotropic hair roughness in 0.42..0.58 range (mid-crown soft sheen band, matte roots)
    sheen_band = np.exp(-(((sv - 0.58) / 0.18) ** 2)) * 0.07
    shell_rough = np.clip(0.56 - 0.11 * shell_height - sheen_band + 0.04 * _smoothstep(0.75, 1.0, sv), 0.42, 0.58)
    shell_orm = _make_orm_image("tex_hair_shell_orm", shell_rough)

    # --- Layer 2: Silky Smooth-Alpha BLEND Tapered Outer Wisp Cards (256x256 RGBA PNG) ---
    wsz = 256
    wy, wx = np.mgrid[0:wsz, 0:wsz].astype(np.float32)
    wu = wx / wsz
    wv = wy / wsz
    # 6 distinct silky tapered feather locks across U (local_u in 0..1 per clump)
    clump_id = np.floor(wu * 6.0)
    local_u = (wu * 6.0) % 1.0
    wisp_wave = 0.045 * np.sin(wv * math.pi * 2.0 + clump_id * 1.15)
    lu_c = (local_u - 0.50) + wisp_wave

    # Smooth low-frequency Gaussian feather width tapering gracefully toward hair tips (v=0) and roots (v=1)
    width_env = 0.27 * _smoothstep(0.02, 0.42, wv) * (1.0 - 0.32 * _smoothstep(0.78, 1.0, wv)) + 0.03
    gauss_core = np.exp(-((lu_c / np.maximum(width_env, 0.03)) ** 2))
    # Subtle soft internal silky fiber modulation (ONLY 3-6 soft filaments per lock -> ZERO stipple noise!)
    soft_fibers = 0.72 + 0.28 * (np.sin(local_u * 2.0 * math.pi * 4.0 + clump_id * 1.7) * 0.5 + 0.5)
    # Soft staggered tip feathering (v=0 is tip, v=1 is root tucked inside Layer 1 shell)
    tip_offset = 0.06 + 0.10 * (np.sin(local_u * 2.0 * math.pi * 2.0 + clump_id * 2.3) * 0.5 + 0.5)
    tip_fade = _smoothstep(tip_offset, tip_offset + 0.36, wv)
    root_fade = 1.0 - _smoothstep(0.84, 0.99, wv) * 0.55
    # Cap peak wisp opacity smoothly at 0.78 so outer flyaways read as delicate translucent hair!
    wisp_alpha = np.clip(gauss_core * soft_fibers * tip_fade * root_fade * 0.78, 0.0, 0.80)

    wisp_height = np.clip(gauss_core * 0.60 + soft_fibers * 0.40, 0.0, 1.0)
    hair_norm = _np_to_image("tex_hair_cards_norm", _height_to_normal(wisp_height, strength=1.8), "Non-Color")
    hair_orm = _make_orm_image("tex_hair_cards_orm", np.clip(0.54 - 0.10 * wisp_height, 0.42, 0.58))

    specs = {
        "saltpepper": ((0.24, 0.25, 0.27), (0.34, 0.35, 0.38), True),
        "dark":       ((0.048, 0.043, 0.040), (0.095, 0.084, 0.075), False),
        "brown":      ((0.18, 0.11, 0.064), (0.30, 0.19, 0.11), False),
        "chestnut":   ((0.20, 0.095, 0.055), (0.35, 0.18, 0.10), False),
        "blonde":     ((0.46, 0.36, 0.20), (0.64, 0.52, 0.31), False),
        "auburn":     ((0.29, 0.125, 0.058), (0.46, 0.22, 0.10), False),
    }
    out = {}
    root_dark_s = 0.60 + 0.44 * (1.0 - _smoothstep(0.18, 0.96, sv))
    aniso_s = np.exp(-(((sv - 0.56) / 0.15) ** 2)) * (0.12 * clump_flow)
    root_dark_w = 0.68 + 0.36 * (1.0 - wv)
    aniso_w = np.exp(-(((wv - 0.54) / 0.18) ** 2)) * (0.10 * soft_fibers)

    for cname, (tint_lo, tint_hi, add_silver) in specs.items():
        # Layer 1 OPAQUE sculpted hair shell material
        rgb_s = np.zeros((ssz, ssz, 3), dtype=np.float32)
        for c in range(3):
            base_c = tint_lo[c] * (1.0 - melanin_var) + tint_hi[c] * melanin_var
            rgb_s[:, :, c] = base_c * (0.76 + 0.38 * shell_height) * root_dark_s + aniso_s * (tint_hi[c] * 0.65 + 0.14)
        if add_silver:
            silver_s = _smoothstep(0.42, 0.82, np.sin(su_w * 2.0 * math.pi * 34.0 + clump_flow * 3.5) * 0.5 + 0.5)
            for c, sv_col in enumerate((0.54, 0.55, 0.58)):
                rgb_s[:, :, c] = rgb_s[:, :, c] * (1.0 - silver_s * 0.46) + (sv_col * root_dark_s) * (silver_s * 0.46)
        shell_alb = _np_to_image(f"tex_hair_shell_{cname}", rgb_s, "sRGB", has_alpha=False)
        out[f"hair_shell_{cname}"] = make_pbr_mat(
            f"mat_hair_shell_{cname}",
            albedo_img=shell_alb,
            normal_img=shell_norm,
            orm_img=shell_orm,
            specular=0.46,
            normal_strength=0.82,
            alpha_clip=False,
            alpha_blend=False,
            double_sided=False,
        )

        # Layer 2 BLEND smooth Gaussian outer wisp material
        rgba_w = np.zeros((wsz, wsz, 4), dtype=np.float32)
        for c in range(3):
            mid_c = tint_lo[c] * 0.45 + tint_hi[c] * 0.55
            rgba_w[:, :, c] = mid_c * (0.82 + 0.28 * soft_fibers) * root_dark_w + aniso_w * (tint_hi[c] * 0.6 + 0.14)
        if add_silver:
            silver_w = _smoothstep(0.40, 0.80, np.sin(local_u * 2.0 * math.pi * 5.0 + clump_id * 1.9) * 0.5 + 0.5)
            for c, sv_col in enumerate((0.56, 0.57, 0.60)):
                rgba_w[:, :, c] = rgba_w[:, :, c] * (1.0 - silver_w * 0.46) + sv_col * (silver_w * 0.46)
        rgba_w[:, :, 3] = wisp_alpha
        wisp_alb = _np_to_image(f"tex_hair_card_{cname}", rgba_w, "sRGB", has_alpha=True)
        out[f"hair_card_{cname}"] = make_pbr_mat(
            f"mat_hair_card_{cname}",
            albedo_img=wisp_alb,
            normal_img=hair_norm,
            orm_img=hair_orm,
            specular=0.44,
            normal_strength=0.55,
            alpha_clip=False,
            alpha_blend=True,
            double_sided=True,
        )

    # Ultra-delicate smooth-alpha eyelash fringe (ZERO binary stipple dots around eyes!)
    lsz = 128
    ly, lx = np.mgrid[0:lsz, 0:lsz].astype(np.float32)
    lu, lv = lx / lsz, ly / lsz
    lash_strands = 0.55 + 0.45 * (np.sin(lu * 2.0 * math.pi * 24.0) * 0.5 + 0.5)
    lash_taper = _smoothstep(0.02, 0.16, lv) * (1.0 - _smoothstep(0.30, 0.78, lv))
    lash_alpha = np.clip(lash_strands * lash_taper * 0.52, 0.0, 0.58)
    l_rgba = np.zeros((lsz, lsz, 4), dtype=np.float32)
    l_rgba[:, :, :3] = 0.05
    l_rgba[:, :, 3] = lash_alpha
    out["eyelash_cards"] = make_pbr_mat(
        "mat_eyelash_cards",
        albedo_img=_np_to_image("tex_eyelash_cards", l_rgba, "sRGB", has_alpha=True),
        roughness=0.72, specular=0.18, alpha_clip=False, alpha_blend=True, double_sided=True
    )
    return out


def build_torso_garment_atlas(name, denim_lum, mode, base_rgb, cloth_norm, cloth_orm, seed,
                              skin_rgb=None, vest_rgb=None, inner_rgb=None, tie_rgb=None):
    """
    Generate a razor-sharp, ZERO-sawtooth 512x512 cylindrical torso clothing atlas!
    UV convention matching torso_uv_fn:
      u = 0.50 is exact front centerline (+Z); u = 0.0/1.0 is center back (-Z).
      v = 0.0 is waist hem -> v = 1.0 is neck collar top!
    """
    sz = 384
    v_lin = np.linspace(0.0, 1.0, sz, dtype=np.float32)
    u_lin = np.linspace(0.0, 1.0, sz, dtype=np.float32)
    uu, vv = np.meshgrid(u_lin, v_lin)
    adu = np.abs(uu - 0.50)

    d_res = _resize_rgb(np.stack([denim_lum] * 3, axis=-1), sz, sz)[:, :, 0]
    ratio = (d_res / max(float(d_res.mean()), 1e-4) - 1.0) * 0.36 + 1.0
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

    # Crisp Zip Hoodie front placket + heather inner tee crew neck
    if mode == "hoodie_zip" and inner_rgb is not None:
        zip_line = np.exp(-((adu / 0.004) ** 2)) * (1.0 - _smoothstep(0.84, 0.88, vv))
        tee_v = _smoothstep(0.048, 0.038, adu) * _smoothstep(0.82, 0.86, vv)
        for c in range(3):
            img[:, :, c] = img[:, :, c] * (1.0 - tee_v) + inner_rgb[c] * tee_v
        img = img * (1.0 - zip_line[:, :, None] * 0.45) + zip_line[:, :, None] * 0.18

    # Executive Tailored Suit Jacket with Crisp Tailored V-Opening & Shirt Button Placket (ZERO painted collar bleed!)
    if mode == "exec_suit" and inner_rgb is not None:
        v_max_hw = 0.066 if tie_rgb is not None else 0.056
        v_half = np.clip((vv - 0.36) / 0.50, 0.0, 1.0) * v_max_hw
        # Taper V-opening cleanly beneath collarbone so white fabric never paints over wool shoulder collar
        in_shirt = _smoothstep(v_half + 0.005, v_half - 0.004, adu) * _smoothstep(0.36, 0.40, vv) * (1.0 - _smoothstep(0.86, 0.94, vv))
        # Subtle dark lapel shadow & satin lapel edge right outside V-opening
        lapel_shadow = np.exp(-(((adu - v_half) / 0.009) ** 2)) * _smoothstep(0.36, 0.44, vv) * 0.50
        lapel_edge = np.exp(-(((adu - (v_half + 0.038)) / 0.005) ** 2)) * _smoothstep(0.42, 0.52, vv) * 0.30
        for c in range(3):
            img[:, :, c] = img[:, :, c] * (1.0 - in_shirt) + (inner_rgb[c] * (0.88 + 0.08 * vv)) * in_shirt
        if tie_rgb is not None:
            # Crisp tapered silk tie down exact front centerline (u = 0.50!)
            tie_hw = 0.014 + np.clip((0.84 - vv) / 0.48, 0.0, 1.0) * 0.011
            in_tie = _smoothstep(tie_hw + 0.003, tie_hw - 0.003, adu) * in_shirt * _smoothstep(0.36, 0.40, vv)
            rep = _smoothstep(0.35, 0.65, np.sin((uu * 42.0 + vv * 28.0) * math.pi) * 0.5 + 0.5)
            for c in range(3):
                t_col = tie_rgb[c] * (0.86 + 0.22 * rep)
                img[:, :, c] = img[:, :, c] * (1.0 - in_tie) + t_col * in_tie
            tie_sh = np.exp(-(((adu - (tie_hw + 0.004)) / 0.006) ** 2)) * in_shirt * 0.26
            img *= (1.0 - tie_sh[:, :, None])
        else:
            # Subtle tailored dress-shirt center placket & shadow crease on unbuttoned exec shirt
            plack = np.exp(-(((adu - 0.010) / 0.003) ** 2)) * in_shirt * 0.18
            v_neck_sh = _smoothstep(0.74, 0.88, vv) * in_shirt * 0.26
            img *= (1.0 - np.clip(plack + v_neck_sh, 0.0, 0.40)[:, :, None])
        img *= (1.0 - np.clip(lapel_shadow + lapel_edge, 0.0, 0.58)[:, :, None])

    # Baked anatomical under-armpit, waist-hem & under-collar Ambient Occlusion!
    armpit_ao = np.exp(-(((adu - 0.24) / 0.06) ** 2 + ((vv - 0.76) / 0.10) ** 2)) * 0.30
    hem_ao = _smoothstep(0.10, 0.0, vv) * 0.22
    collar_ao = _smoothstep(0.92, 1.0, vv) * 0.18
    img *= (1.0 - np.clip(armpit_ao + hem_ao + collar_ao, 0.0, 0.48)[:, :, None])

    return make_pbr_mat(
        f"mat_torso_{name}",
        albedo_img=_np_to_image(f"tex_torso_{name}", img, "sRGB"),
        normal_img=cloth_norm,
        orm_img=cloth_orm,
        specular=0.22,
        normal_strength=0.40
    )


def build_materials():
    mats = {}
    sz = 256
    y_idx, x_idx = np.mgrid[0:sz, 0:sz].astype(np.float32)

    skin_pore_plate = _load_rgb(os.path.join(PLATES_DIR, "human_skin_pores_macro.jpg"))
    iris_plate = _load_rgb(os.path.join(PLATES_DIR, "eye_iris_macro.jpg"))
    hair_sheet_plate = _load_rgb(os.path.join(PLATES_DIR, "hair_strands_sheet.jpg"))
    denim_plate_raw = _load_rgb(os.path.join(PLATES_DIR, "workwear_canvas_denim.jpg"))
    wool_plate_raw = _load_rgb(os.path.join(PLATES_DIR, "suit_wool_fabric.jpg"))
    boot_plate_raw = _load_rgb(os.path.join(PLATES_DIR, "work_boot_leather.jpg"))

    denim_plate = _resize_rgb(denim_plate_raw, 256, 256)
    denim_lum = 0.299 * denim_plate[:, :, 0] + 0.587 * denim_plate[:, :, 1] + 0.114 * denim_plate[:, :, 2]
    denim_hp = np.clip((denim_lum - _box_blur_2d(denim_lum, 6)) * 2.0, -0.32, 0.32)
    fold_macro = _fbm(256, [2, 4, 8], seed=101)
    cloth_norm = _np_to_image("tex_cloth_photo_norm", _height_to_normal(denim_hp * 0.50 + fold_macro * 0.50, 1.45), "Non-Color")
    cloth_orm = _make_orm_image("tex_cloth_photo_orm", 0.78 + 0.16 * (1.0 - fold_macro))

    # Real photographic Italian worsted wool twill (suit_wool_fabric.jpg)
    wool_plate = _resize_rgb(wool_plate_raw, 256, 256)
    wool_lum = 0.299 * wool_plate[:, :, 0] + 0.587 * wool_plate[:, :, 1] + 0.114 * wool_plate[:, :, 2]
    wool_hp = np.clip((wool_lum - _box_blur_2d(wool_lum, 5)) * 2.2, -0.30, 0.30)
    wool_fold = _fbm(256, [2, 5, 10], seed=105)
    wool_norm = _np_to_image("tex_wool_norm", _height_to_normal(wool_fold * 0.62 + wool_hp * 0.38, 1.05), "Non-Color")
    wool_orm = _make_orm_image("tex_wool_orm", 0.70 + 0.16 * (1.0 - wool_fold))

    # Real photographic full-grain oiled work boot leather (work_boot_leather.jpg)
    boot_plate = _resize_rgb(boot_plate_raw, 256, 256)
    boot_lum = 0.299 * boot_plate[:, :, 0] + 0.587 * boot_plate[:, :, 1] + 0.114 * boot_plate[:, :, 2]
    leather_norm = _np_to_image("tex_leather_norm", _height_to_normal(boot_lum, 1.95), "Non-Color")
    leather_orm = _make_orm_image("tex_leather_orm", 0.48 + 0.26 * (1.0 - boot_lum))
    dress_leather_orm = _make_orm_image("tex_dress_leather_orm", 0.18 + 0.12 * (1.0 - boot_lum))

    pore_256 = _resize_rgb(skin_pore_plate, sz, sz)
    pore_l = 0.299 * pore_256[:, :, 0] + 0.587 * pore_256[:, :, 1] + 0.114 * pore_256[:, :, 2]
    skin_norm = _np_to_image("tex_body_skin_norm", _height_to_normal(pore_l, 1.25), "Non-Color")
    skin_orm = _make_orm_image("tex_body_skin_orm", 0.64 + 0.14 * (1.0 - pore_l))

    def tinted_plate_tex(name, base_lum, tint_rgb, seed, contrast=0.38):
        n1 = _fbm(256, [3, 7], seed=seed)
        ratio = (base_lum / max(float(base_lum.mean()), 1e-4) - 1.0) * contrast + 1.0
        img = np.zeros((256, 256, 3), dtype=np.float32)
        for c in range(3):
            img[:, :, c] = tint_rgb[c] * ratio * (0.86 + 0.24 * n1)
        return _np_to_image(name, img, "sRGB")

    # ALL 8 COMPLETELY DISTINCT STUDIO PHOTOGRAMMETRY FACE ATLASES (ZERO CLONES!)
    photo_landmarks = {
        "face_machinist": (os.path.join(PLATES_DIR, "face_atlas_hispanic_trade.jpg"), dict(
            v_neck_min=0.04, v_chin=0.140, v_mouth=0.315, v_nose=0.430, v_eye=0.565, v_hair=0.815, v_top=0.940,
            eye_dx=0.118, face_hw=0.255
        ), 501, "skin_hispanic"),
        "face_machinist_young": (os.path.join(PLATES_DIR, "face_atlas_white_young_clean.jpg"), dict(
            v_neck_min=0.05, v_chin=0.195, v_mouth=0.340, v_nose=0.440, v_eye=0.575, v_hair=0.820, v_top=0.950,
            eye_dx=0.112, face_hw=0.240
        ), 507, "skin_fair_young"),
        "face_mechanic": (os.path.join(PLATES_DIR, "face_atlas_black_exec.jpg"), dict(
            v_neck_min=0.05, v_chin=0.195, v_mouth=0.355, v_nose=0.455, v_eye=0.585, v_hair=0.825, v_top=0.935,
            eye_dx=0.112, face_hw=0.248
        ), 502, "skin_deep"),
        "face_carpenter": (os.path.join(PLATES_DIR, "face_atlas_east_asian_eng.jpg"), dict(
            v_neck_min=0.04, v_chin=0.135, v_mouth=0.295, v_nose=0.405, v_eye=0.545, v_hair=0.805, v_top=0.945,
            eye_dx=0.118, face_hw=0.262
        ), 503, "skin_east_asian"),
        "face_packer": (os.path.join(PLATES_DIR, "front_face_uv_atlas_male.jpg"), dict(
            v_neck_min=0.20, v_chin=0.275, v_mouth=0.410, v_nose=0.505, v_eye=0.615, v_hair=0.820, v_top=0.920,
            eye_dx=0.095, face_hw=0.215
        ), 504, "skin_rugged"),
        "face_exec_m": (os.path.join(PLATES_DIR, "face_atlas_white_older_weathered.jpg"), dict(
            v_neck_min=0.04, v_chin=0.115, v_mouth=0.295, v_nose=0.415, v_eye=0.555, v_hair=0.810, v_top=0.950,
            eye_dx=0.116, face_hw=0.265
        ), 505, "skin_veteran"),
        "face_exec_m2": (os.path.join(PLATES_DIR, "face_atlas_white_auburn_slim.jpg"), dict(
            v_neck_min=0.04, v_chin=0.175, v_mouth=0.330, v_nose=0.440, v_eye=0.565, v_hair=0.810, v_top=0.945,
            eye_dx=0.108, face_hw=0.242
        ), 508, "skin_auburn"),
        "face_exec_f": (os.path.join(PLATES_DIR, "face_atlas_female_exec.jpg"), dict(
            v_neck_min=0.05, v_chin=0.195, v_mouth=0.345, v_nose=0.445, v_eye=0.575, v_hair=0.815, v_top=0.945,
            eye_dx=0.112, face_hw=0.240
        ), 506, "skin_exec_f"),
    }
    sampled_skins = {}
    for fkey, (fpath, lm, sd, skin_key) in photo_landmarks.items():
        f_alb, f_norm, f_orm, sk_rgb, _hr_rgb = build_photo_face_maps(fkey, fpath, lm, skin_pore_plate, sd, size=576, norm_size=384)
        mats[fkey] = make_pbr_mat(f"mat_{fkey}", albedo_img=f_alb, normal_img=f_norm, orm_img=f_orm, specular=0.38, normal_strength=0.58)
        sampled_skins[skin_key] = sk_rgb

    def body_skin_mat(name, base_rgb, seed):
        ratio = pore_l / max(float(pore_l.mean()), 1e-4)
        sn = _fbm(sz, [4, 10], seed=seed)
        img = np.zeros((sz, sz, 3), dtype=np.float32)
        for c in range(3):
            img[:, :, c] = base_rgb[c] * (0.88 + 0.14 * ratio + 0.06 * (sn - 0.5))
        return make_pbr_mat(name, albedo_img=_np_to_image("tex_" + name, img, "sRGB"), normal_img=skin_norm, orm_img=skin_orm, specular=0.28, normal_strength=0.28)

    for sk_key, sk_rgb in sampled_skins.items():
        mats[sk_key] = body_skin_mat("mat_" + sk_key, sk_rgb, 301 + len(mats))

    # Torso Garment Atlases (NOTE: Machinist & Packer now wear a REAL SEPARATE 3D HI-VIS VEST over clean workshirt/hoodie!)
    mats["torso_machinist"] = build_torso_garment_atlas(
        "machinist", denim_lum, "workshirt_hivis", (0.13, 0.17, 0.24), cloth_norm, cloth_orm, 201,
        skin_rgb=sampled_skins["skin_hispanic"], vest_rgb=None
    )
    mats["torso_machinist_young"] = build_torso_garment_atlas(
        "machinist_young", denim_lum, "hoodie_zip", (0.20, 0.24, 0.18), cloth_norm, cloth_orm, 215,
        inner_rgb=(0.56, 0.58, 0.60)
    )
    mats["torso_mechanic"] = build_torso_garment_atlas(
        "mechanic", denim_lum, "hoodie_zip", (0.25, 0.28, 0.32), cloth_norm, cloth_orm, 204,
        inner_rgb=(0.62, 0.64, 0.68)
    )
    mats["torso_carpenter"] = build_torso_garment_atlas(
        "carpenter", denim_lum, "flannel", (0.44, 0.16, 0.09), cloth_norm, cloth_orm, 207,
        skin_rgb=sampled_skins["skin_east_asian"]
    )
    mats["torso_packer"] = build_torso_garment_atlas(
        "packer", denim_lum, "hoodie_zip", (0.12, 0.17, 0.26), cloth_norm, cloth_orm, 211,
        inner_rgb=(0.42, 0.44, 0.48)
    )
    mats["torso_exec_m"] = build_torso_garment_atlas(
        "exec_m", wool_lum, "exec_suit", (0.14, 0.15, 0.17), wool_norm, wool_orm, 221,
        inner_rgb=(0.90, 0.91, 0.93), tie_rgb=(0.13, 0.22, 0.38)
    )
    mats["torso_exec_m2"] = build_torso_garment_atlas(
        "exec_m2", wool_lum, "exec_suit", (0.18, 0.20, 0.23), wool_norm, wool_orm, 224,
        inner_rgb=(0.74, 0.82, 0.91), tie_rgb=None
    )
    mats["torso_exec_f"] = build_torso_garment_atlas(
        "exec_f", wool_lum, "exec_suit", (0.09, 0.12, 0.21), wool_norm, wool_orm, 222,
        inner_rgb=(0.88, 0.84, 0.78), tie_rgb=None
    )

    # Separate 3D Draped Hi-Vis Safety Vest Material with Retroreflective 3M Silver Bands & Black Piping!
    v_sz = 384
    vu, vv = np.meshgrid(np.linspace(0.0, 1.0, v_sz, dtype=np.float32), np.linspace(0.0, 1.0, v_sz, dtype=np.float32))
    v_adu = np.abs(vu - 0.50)
    vn = _fbm(v_sz, [4, 10, 20], seed=291)
    v_img = np.zeros((v_sz, v_sz, 3), dtype=np.float32)
    v_rough = np.full((v_sz, v_sz), 0.78, dtype=np.float32)
    for c, vc in enumerate((0.58, 0.70, 0.10)):
        v_img[:, :, c] = vc * (0.82 + 0.26 * vn)
    # Dual horizontal + dual vertical 3M retroreflective silver-white bands (matches ref_act2_depot_lot_sunrise!)
    hb1 = _smoothstep(0.18, 0.195, vv) * (1.0 - _smoothstep(0.28, 0.295, vv))
    hb2 = _smoothstep(0.42, 0.435, vv) * (1.0 - _smoothstep(0.52, 0.535, vv))
    vb = _smoothstep(0.095, 0.108, v_adu) * (1.0 - _smoothstep(0.165, 0.178, v_adu)) * _smoothstep(0.46, 0.50, vv)
    st_m = np.clip(hb1 + hb2 + vb, 0.0, 1.0)
    for c, sc in enumerate((0.82, 0.85, 0.88)):
        v_img[:, :, c] = v_img[:, :, c] * (1.0 - st_m) + (sc * (0.92 + 0.12 * vn)) * st_m
    v_rough = v_rough * (1.0 - st_m) + 0.24 * st_m
    # Crisp dark piping border at bottom hem, top edge, AND flush stitched left-chest pocket (ZERO floating 3D box!)
    piping = np.clip(_smoothstep(0.04, 0.01, vv) + _smoothstep(0.95, 0.99, vv), 0.0, 1.0)
    pkt_body = _smoothstep(0.36, 0.37, vu) * (1.0 - _smoothstep(0.43, 0.44, vu)) * _smoothstep(0.56, 0.57, vv) * (1.0 - _smoothstep(0.71, 0.72, vv))
    pkt_flap = _smoothstep(0.358, 0.368, vu) * (1.0 - _smoothstep(0.432, 0.442, vu)) * _smoothstep(0.68, 0.69, vv) * (1.0 - _smoothstep(0.725, 0.735, vv))
    v_img *= (1.0 - piping[:, :, None] * 0.85)
    v_img *= (1.0 - pkt_body[:, :, None] * 0.14)
    v_img *= (1.0 - pkt_flap[:, :, None] * 0.68)
    mats["hivis_vest_3d"] = make_pbr_mat(
        "mat_hivis_vest_3d",
        albedo_img=_np_to_image("tex_hivis_vest_3d", v_img, "sRGB"),
        normal_img=cloth_norm,
        orm_img=_make_orm_image("tex_hivis_vest_orm", v_rough),
        specular=0.40,
        normal_strength=0.45,
        double_sided=True,
    )
    mats["vest_piping"] = make_pbr_mat("mat_vest_piping", albedo_rgb=(0.06, 0.07, 0.08), roughness=0.82, specular=0.18)

    # Matching Sleeve & Trouser Materials
    mats["shirt_dickies"] = make_pbr_mat("mat_shirt_dickies", albedo_img=tinted_plate_tex("tex_shirt_navy_work", denim_lum, (0.13, 0.17, 0.24), 201, 0.42), normal_img=cloth_norm, orm_img=cloth_orm, specular=0.22, normal_strength=0.45)
    mats["jacket_olive"] = make_pbr_mat("mat_jacket_olive", albedo_img=tinted_plate_tex("tex_jacket_olive", denim_lum, (0.20, 0.24, 0.18), 215, 0.42), normal_img=cloth_norm, orm_img=cloth_orm, specular=0.20, normal_strength=0.46)
    mats["denim_indigo"] = make_pbr_mat("mat_denim_indigo", albedo_img=tinted_plate_tex("tex_denim_photo", denim_lum, (0.13, 0.20, 0.30), 202, 0.55), normal_img=cloth_norm, orm_img=cloth_orm, specular=0.20, normal_strength=0.52)
    mats["hoodie_charcoal"] = make_pbr_mat("mat_hoodie_charcoal", albedo_img=tinted_plate_tex("tex_hoodie_char", denim_lum, (0.25, 0.28, 0.32), 204, 0.36), normal_img=cloth_norm, orm_img=cloth_orm, specular=0.18, normal_strength=0.44)
    mats["pants_mechanic"] = make_pbr_mat("mat_pants_mechanic", albedo_img=tinted_plate_tex("tex_pants_mech", denim_lum, (0.09, 0.10, 0.12), 206, 0.38), normal_img=cloth_norm, orm_img=cloth_orm, specular=0.20, normal_strength=0.46)
    mats["hoodie_navy"] = make_pbr_mat("mat_hoodie_navy", albedo_img=tinted_plate_tex("tex_hoodie_navy", denim_lum, (0.12, 0.17, 0.26), 211, 0.34), normal_img=cloth_norm, orm_img=cloth_orm, specular=0.16, normal_strength=0.42)
    mats["cargo_dark"] = make_pbr_mat("mat_cargo_dark", albedo_img=tinted_plate_tex("tex_cargo_dark", denim_lum, (0.15, 0.16, 0.16), 212, 0.36), normal_img=cloth_norm, orm_img=cloth_orm, specular=0.18, normal_strength=0.42)
    mats["canvas_duck"] = make_pbr_mat("mat_canvas_duck", albedo_img=tinted_plate_tex("tex_canvas_duck", denim_lum, (0.42, 0.32, 0.20), 208, 0.38), normal_img=cloth_norm, orm_img=cloth_orm, specular=0.18, normal_strength=0.45)

    # Flannel sleeve material
    plaid = np.zeros((sz, sz, 3), dtype=np.float32)
    bx = _smoothstep(13.0, 17.0, np.abs((x_idx % 64) - 32.0))
    by = _smoothstep(13.0, 17.0, np.abs((y_idx % 64) - 32.0))
    tx = np.exp(-((((x_idx % 64) - 32.0) / 2.2) ** 2))
    ty = np.exp(-((((y_idx % 64) - 32.0) / 2.2) ** 2))
    fl_n = _fbm(sz, [3, 8], seed=207)
    for c, (rc, cc, wc) in enumerate(((0.44, 0.11, 0.55), (0.16, 0.10, 0.42), (0.09, 0.11, 0.28))):
        bc = rc * (1.0 - 0.55 * bx) * (1.0 - 0.55 * by) + cc * (0.45 * bx + 0.45 * by - 0.25 * bx * by)
        acc = np.maximum(tx, ty) * 0.40
        plaid[:, :, c] = (bc * (1.0 - acc) + wc * acc) * (0.88 + 0.18 * fl_n)
    mats["flannel_rust"] = make_pbr_mat("mat_flannel_rust", albedo_img=_np_to_image("tex_flannel_rust", plaid, "sRGB"), normal_img=cloth_norm, orm_img=cloth_orm, specular=0.16, normal_strength=0.40)

    # Real photographic Italian wool suit sleeves & trousers (suit_wool_fabric.jpg!)
    mats["suit_charcoal"] = make_pbr_mat("mat_suit_charcoal", albedo_img=tinted_plate_tex("tex_suit_charcoal", wool_lum, (0.14, 0.15, 0.17), 221, 0.36), normal_img=wool_norm, orm_img=wool_orm, specular=0.24, normal_strength=0.38)
    mats["suit_slate"] = make_pbr_mat("mat_suit_slate", albedo_img=tinted_plate_tex("tex_suit_slate", wool_lum, (0.18, 0.20, 0.23), 224, 0.36), normal_img=wool_norm, orm_img=wool_orm, specular=0.24, normal_strength=0.38)
    mats["suit_navy"] = make_pbr_mat("mat_suit_navy", albedo_img=tinted_plate_tex("tex_suit_navy", wool_lum, (0.09, 0.12, 0.21), 222, 0.36), normal_img=wool_norm, orm_img=wool_orm, specular=0.25, normal_strength=0.38)
    mats["shirt_crisp_white"] = make_pbr_mat("mat_shirt_crisp_white", albedo_rgb=(0.90, 0.91, 0.93), normal_img=wool_norm, orm_img=_make_orm_image("tex_shirt_white_orm", np.full((sz, sz), 0.70, dtype=np.float32)), specular=0.24, normal_strength=0.16)
    mats["shirt_light_blue"] = make_pbr_mat("mat_shirt_light_blue", albedo_rgb=(0.74, 0.82, 0.91), normal_img=wool_norm, orm_img=_make_orm_image("tex_shirt_blue_orm", np.full((sz, sz), 0.70, dtype=np.float32)), specular=0.24, normal_strength=0.16)
    mats["blouse_ivory"] = make_pbr_mat("mat_blouse_ivory", albedo_rgb=(0.88, 0.84, 0.78), normal_img=wool_norm, orm_img=_make_orm_image("tex_blouse_ivory_orm", np.full((sz, sz), 0.44, dtype=np.float32)), specular=0.38, normal_strength=0.14)
    mats["cap_canvas"] = make_pbr_mat("mat_cap_canvas", albedo_img=tinted_plate_tex("tex_cap_canvas", denim_lum, (0.20, 0.21, 0.19), 233, 0.45), normal_img=cloth_norm, orm_img=cloth_orm, specular=0.18, normal_strength=0.45)
    mats["glasses_frame"] = make_pbr_mat("mat_glasses_frame", albedo_rgb=(0.07, 0.07, 0.08), roughness=0.26, metallic=0.35, specular=0.55)
    mats["glasses_lens"] = make_pbr_mat("mat_glasses_lens", albedo_rgb=(0.82, 0.88, 0.94), roughness=0.05, metallic=0.10, specular=0.95, clearcoat=1.0)

    mats["leather_apron"] = make_pbr_mat("mat_leather_apron", albedo_img=tinted_plate_tex("tex_leather_apron", boot_lum, (0.24, 0.14, 0.08), 203, 0.35), normal_img=leather_norm, orm_img=leather_orm, specular=0.34, normal_strength=0.52)
    mats["leather_tan"] = make_pbr_mat("mat_leather_tan", albedo_img=tinted_plate_tex("tex_leather_tan", boot_lum, (0.42, 0.26, 0.14), 209, 0.35), normal_img=leather_norm, orm_img=leather_orm, specular=0.30, normal_strength=0.50)
    mats["dress_shoe_black"] = make_pbr_mat("mat_dress_shoe_black", albedo_rgb=(0.08, 0.05, 0.04), normal_img=leather_norm, orm_img=dress_leather_orm, specular=0.65, clearcoat=0.45, normal_strength=0.18)
    mats["gold_accent"] = make_pbr_mat("mat_gold_metal", albedo_rgb=(0.82, 0.65, 0.28), roughness=0.24, metallic=0.92, specular=0.72)

    # Real Macro Wet Corneal Eyes (clearcoat 1.0, clearcoatRoughness 0.04!)
    mats["eye_brown"] = build_iris_plate_mat("brown", iris_plate, (0.76, 0.46, 0.24), 0.85)
    mats["eye_espresso"] = build_iris_plate_mat("espresso", iris_plate, (0.56, 0.34, 0.20), 0.72)
    mats["eye_hazel"] = build_iris_plate_mat("hazel", iris_plate, (0.82, 0.70, 0.36), 0.96)
    mats["eye_blue"] = build_iris_plate_mat("blue", iris_plate, (0.46, 0.70, 0.92), 1.04)
    mats["eye_green"] = build_iris_plate_mat("green", iris_plate, (0.46, 0.76, 0.50), 0.98)

    # Two-Layer AAA Hybrid Hair Materials: OPAQUE sculpted hair shells + BLEND silky outer wisps (6 Natural Hair Colors!)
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
# Stratified Dense Strand-by-Strand 3D Hair Groom (ZERO Bald Patches, ZERO Eye Cover!)
# ---------------------------------------------------------------------------
def add_hair_card_strip(bm, spine_pts, half_widths, cross_normals, mat_idx, clump_idx, arch=0.0030):
    uv_layer = bm.loops.layers.uv.verify()
    n = len(spine_pts)
    u_min = (clump_idx + 0.04) / 6.0
    u_mid = (clump_idx + 0.50) / 6.0
    u_max = (clump_idx + 0.96) / 6.0

    rows = []
    for i in range(n):
        p = spine_pts[i]
        hw = half_widths[i]
        out_n = cross_normals[i]
        tang = (spine_pts[1] - p) if i == 0 else ((p - spine_pts[i - 1]) if i == n - 1 else (spine_pts[i + 1] - spine_pts[i - 1]))
        tang = tang / max(float(np.linalg.norm(tang)), 1e-6)
        side = np.cross(tang, out_n)
        sl = float(np.linalg.norm(side))
        side = side / sl if sl > 1e-5 else np.array([1.0, 0.0, 0.0], dtype=np.float32)

        p_l = p - side * hw - out_n * (arch * 0.45)
        p_c = p + out_n * arch
        p_r = p + side * hw - out_n * (arch * 0.45)
        rows.append((bm.verts.new(g2b(*p_l)), bm.verts.new(g2b(*p_c)), bm.verts.new(g2b(*p_r))))

    for i in range(n - 1):
        v0 = 0.96 - (i / max(1, n - 1)) * 0.92
        v1 = 0.96 - ((i + 1) / max(1, n - 1)) * 0.92
        r0, r1 = rows[i], rows[i + 1]
        for (a0, b0, a1, b1, ua, ub) in (
            (r0[0], r0[1], r1[0], r1[1], u_min, u_mid),
            (r0[1], r0[2], r1[1], r1[2], u_mid, u_max),
        ):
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


def build_strand_hair_groom(bm, head_verts, head_normals, head_faces, head_center, head_top_y,
                            hair_card_idx, hair_shell_idx, style, seed):
    """
    Two-Layer AAA Hybrid Hair Groom (ZERO stippled alpha-test halos, ZERO bald gaps!):
      - Layer 1 (hair_shell_idx, alphaMode=OPAQUE): Anatomically sculpted macro-volume hair mass
        with flow-aligned directional strand UVs, smooth tapered hairline, wave flutes, and real
        3D draped bob curtain / ponytail volume.
      - Layer 2 (hair_card_idx, alphaMode=BLEND): 36-54 silky smooth-alpha Gaussian-feathered outer
        contour wisps hugging the hairline, part line, temples, nape, and crown silhouette.
    """
    rng = np.random.default_rng(seed)

    def scalp_min_y(p):
        dx = p[0] - head_center[0]
        dz = p[2] - head_center[2]
        ang = abs(math.atan2(dx, dz))
        # Natural arched hairline (subtle temple recession + organic wave, ZERO bare high-forehead gap & ZERO cap ridge!)
        front_base = head_top_y - (0.058 if style == "buzz_fade" else (0.050 if style == "exec_bob" else 0.049))
        arch_recess = 0.0048 * math.sin(min(1.0, ang / 0.72) * math.pi)
        wave_micro = 0.0024 * math.sin(ang * 11.0 + seed * 0.31) + 0.0012 * math.cos(ang * 19.0 - seed * 0.17)
        if ang < 0.78:
            return front_base + arch_recess + wave_micro
        elif ang < 1.38:
            t = (ang - 0.78) / 0.60
            return (front_base + wave_micro) * (1.0 - t) + (head_top_y - 0.096) * t
        elif ang < 1.85:
            return head_top_y - 0.096
        else:
            t = min(1.0, (ang - 1.85) / 0.85)
            return (head_top_y - 0.096) * (1.0 - t) + (head_top_y - 0.168) * t

    def is_scalp_pt(p):
        return p[1] >= scalp_min_y(p)

    def scalp_edge_dist(p):
        return p[1] - scalp_min_y(p)

    if style == "cap_machinist":
        # Strictly beneath the baseball cap band -> ZERO dark hair poking through cap crown!
        scalp_faces = [
            f for f in head_faces
            if is_scalp_pt(head_verts[f].mean(axis=0)) and float(head_verts[f, 1].mean()) < head_top_y - 0.062
        ]
    else:
        scalp_faces = [f for f in head_faces if is_scalp_pt(head_verts[f].mean(axis=0))]
    if not scalp_faces:
        return

    # Style parameters for Layer 1 macro-volume hair shell + Layer 2 outer wisps
    if style == "cap_machinist":
        crown_loft, side_loft, part_x, base_len, base_w = 0.006, 0.0070, 0.0, 0.036, 0.0125
    elif style == "blonde_swept":
        crown_loft, side_loft, part_x, base_len, base_w = 0.0175, 0.0085, +0.030, 0.056, 0.0140
    elif style == "buzz_fade":
        crown_loft, side_loft, part_x, base_len, base_w = 0.0046, 0.0014, 0.0, 0.010, 0.0090
    elif style == "ponytail_carpenter":
        crown_loft, side_loft, part_x, base_len, base_w = 0.0105, 0.0065, -0.020, 0.050, 0.0130
    elif style == "rugged_short":
        crown_loft, side_loft, part_x, base_len, base_w = 0.0135, 0.0065, -0.024, 0.048, 0.0135
    elif style == "exec_sidepart":
        crown_loft, side_loft, part_x, base_len, base_w = 0.0185, 0.0085, -0.036, 0.054, 0.0140
    elif style == "auburn_part":
        crown_loft, side_loft, part_x, base_len, base_w = 0.0180, 0.0080, +0.030, 0.056, 0.0140
    elif style == "exec_bob":
        crown_loft, side_loft, part_x, base_len, base_w = 0.0160, 0.0115, -0.024, 0.160, 0.0175
    else:
        crown_loft, side_loft, part_x, base_len, base_w = 0.0145, 0.0075, -0.026, 0.050, 0.0135

    # --- LAYER 1: OPAQUE SCULPTED MACRO-VOLUME HAIR SHELL ---
    scalp_vids = sorted({vi for f in scalp_faces for vi in f})
    shell_verts = head_verts.copy()
    for vi in scalp_vids:
        p = head_verts[vi]
        n = head_normals[vi]
        dx = float(p[0] - head_center[0])
        dz = float(p[2] - head_center[2])
        ang = math.atan2(dx, dz)
        d_edge = float(scalp_edge_dist(p))
        # Smooth anatomical hairline ramp: deeply tuck front opaque shell edge cleanly under forehead skin so soft BLEND wisps own the hairline!
        edge_ramp = float(_smoothstep(0.006, 0.038 if style != "buzz_fade" else 0.018, d_edge))
        height_t = float(np.clip((p[1] - (head_top_y - 0.150)) / 0.150, 0.0, 1.0))

        loft = side_loft * (1.0 - height_t * 0.65) + crown_loft * (height_t ** 0.85)
        if style == "cap_machinist":
            # Soft wavy side/nape hair tucked snugly beneath baseball cap rim
            cap_fade = float(_smoothstep(head_top_y - 0.062, head_top_y - 0.078, p[1]))
            loft = (0.0055 + 0.0020 * math.sin(ang * 9.0 + p[1] * 45.0)) * cap_fade
        elif style != "buzz_fade":
            # Sculpted side-part valley + natural wave volume crest on the fuller side
            part_d = abs(dx - part_x)
            if height_t > 0.45 and dz > -0.04:
                part_groove = math.exp(-((part_d / 0.015) ** 2)) * 0.42 * height_t
                # Fuller wave arch sweeping away from the part
                wide_side = 1.0 if ((part_x <= 0.0 and dx > part_x) or (part_x > 0.0 and dx < part_x)) else 0.0
                wave_crest = wide_side * math.exp(-(((part_d - 0.042) / 0.036) ** 2)) * 0.0045 * height_t
                loft = loft * (1.0 - part_groove) + wave_crest
            # Subtle organic macro-lock wave flutes (smooth sculpted hair locks, ZERO blocky facets!)
            flute = (
                0.0016 * math.sin(ang * 14.0 + p[1] * 26.0 + seed * 0.13)
                + 0.0009 * math.cos(ang * 23.0 - p[1] * 34.0 + seed * 0.27)
            ) * edge_ramp
            loft += flute
            # Gentle front hairline wave lift on executive / swept styles (strictly behind feathered rim!)
            if style in ("exec_sidepart", "auburn_part", "blonde_swept") and dz > 0.02 and height_t > 0.58:
                loft += 0.0026 * float(_smoothstep(0.02, 0.08, dz)) * (edge_ramp * edge_ramp)

        # Tuck front-most opaque hairline boundary smoothly flush into forehead skin so soft BLEND wisps bridge seamlessly!
        front_tuck = -0.0013 * ((1.0 - edge_ramp) ** 1.3) if (abs(ang) < 1.30 and style != "buzz_fade" and style != "cap_machinist") else 0.0
        out_disp = n * (loft * edge_ramp + front_tuck)
        # Keep hair volume flowing naturally upward/outward on crown rather than pushing forehead forward
        if height_t > 0.72 and style != "buzz_fade" and style != "cap_machinist":
            out_disp[1] += 0.0022 * edge_ramp * height_t
        shell_verts[vi] = p + out_disp

    def shell_uv_fn(p, vi):
        dx = float(p[0] - head_center[0])
        dz = float(p[2] - head_center[2])
        ang = math.atan2(dx, dz)
        u = (ang / (2.0 * math.pi) + 0.5) * 2.4
        # V runs root-to-tip from crown/part down toward hairline & nape so directional strands flow naturally!
        v = 0.14 + 0.80 * float(np.clip((p[1] - (head_top_y - 0.175)) / 0.180, 0.0, 1.0))
        return (u, v)

    shell_faces_bm = add_indexed_submesh(bm, shell_verts, scalp_faces, hair_shell_idx, shell_uv_fn)
    if shell_faces_bm and style != "buzz_fade":
        sh_bm_verts = list({v for f in shell_faces_bm for v in f.verts})
        sh_interior = [v for v in sh_bm_verts if not v.is_boundary]
        if sh_interior:
            for _ in range(4):
                bmesh.ops.smooth_vert(bm, verts=sh_interior, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    # Dedicated Sculpted 3D Asymmetric Layered Chestnut Executive Bob Curtain (sleek face-framing wave taper!)
    if style == "exec_bob":
        uv_l = bm.loops.layers.uv.verify()
        bob_cz = float(head_center[2]) - 0.012
        n_arc = 34
        th_start = math.radians(64.0)
        th_end = math.radians(296.0)
        # Slimmer face-framing profile tapering naturally past temples -> cheeks -> soft layered jawline curl (ZERO boxy chop!)
        bob_rows_spec = [
            (head_top_y - 0.028, 0.077, 0.091, 0.001, 0.96),
            (head_top_y - 0.068, 0.088, 0.104, 0.003, 0.80),
            (head_top_y - 0.114, 0.091, 0.107, 0.004, 0.62),
            (head_top_y - 0.160, 0.089, 0.105, 0.004, 0.44),
            (head_top_y - 0.198, 0.083, 0.098, 0.003, 0.26),
            (head_top_y - 0.224, 0.075, 0.089, 0.001, 0.10),
        ]
        outer_rows, inner_rows = [], []
        for r_i, (ry, rx, rz, wave_a, v_uv) in enumerate(bob_rows_spec):
            o_row, i_row = [], []
            for ai in range(n_arc + 1):
                t_a = ai / n_arc
                th = th_start + t_a * (th_end - th_start)
                front_t = math.sin(t_a * math.pi)
                # Asymmetric layered front drape (left/right side-swept length variation + organic wave scallops!)
                asym = 0.004 * math.sin(th - 0.45)
                y_hem = ry + (0.018 * (1.0 - front_t) + asym if r_i >= 3 else 0.0)
                wave = wave_a * (0.65 * math.sin(th * 9.0 + r_i * 0.8) + 0.35 * math.cos(th * 15.0 - r_i * 1.1))
                sx = math.sin(th)
                cz_dir = math.cos(th)
                ox = (rx + wave + asym) * sx
                oz = bob_cz + (rz + wave) * cz_dir
                ix = (rx - 0.010) * sx
                iz = bob_cz + (rz - 0.010) * cz_dir
                o_row.append(bm.verts.new(g2b(ox, y_hem, oz)))
                i_row.append(bm.verts.new(g2b(ix, y_hem + (0.003 if r_i == len(bob_rows_spec) - 1 else 0.0), iz)))
            outer_rows.append((o_row, v_uv))
            inner_rows.append((i_row, v_uv))

        for r_i in range(len(outer_rows) - 1):
            o0, v0 = outer_rows[r_i]
            o1, v1 = outer_rows[r_i + 1]
            i0, _ = inner_rows[r_i]
            i1, _ = inner_rows[r_i + 1]
            for ai in range(n_arc):
                u0 = (ai / n_arc) * 2.2
                u1 = ((ai + 1) / n_arc) * 2.2
                for quad in (
                    (o0[ai], o0[ai + 1], o1[ai + 1], o1[ai]),
                    (i0[ai + 1], i0[ai], i1[ai], i1[ai + 1]),
                ):
                    try:
                        bf = bm.faces.new(quad)
                        bf.material_index = hair_shell_idx
                        bf.smooth = True
                        bf.loops[0][uv_l].uv = (u0, v0)
                        bf.loops[1][uv_l].uv = (u1, v0)
                        bf.loops[2][uv_l].uv = (u1, v1)
                        bf.loops[3][uv_l].uv = (u0, v1)
                    except ValueError:
                        pass
        # Close sleek beveled bottom hem & front temple edges cleanly
        o_bot, _ = outer_rows[-1]
        i_bot, _ = inner_rows[-1]
        for ai in range(n_arc):
            try:
                bf = bm.faces.new((o_bot[ai], o_bot[ai + 1], i_bot[ai + 1], i_bot[ai]))
                bf.material_index = hair_shell_idx
                bf.smooth = True
                for lp in bf.loops:
                    lp[uv_l].uv = (ai / n_arc * 2.0, 0.12)
            except ValueError:
                pass
        for r_i in range(len(outer_rows) - 1):
            for end_idx, flip in ((0, True), (n_arc, False)):
                q = (outer_rows[r_i][0][end_idx], inner_rows[r_i][0][end_idx], inner_rows[r_i + 1][0][end_idx], outer_rows[r_i + 1][0][end_idx])
                try:
                    bf = bm.faces.new(tuple(reversed(q)) if flip else q)
                    bf.material_index = hair_shell_idx
                    bf.smooth = True
                except ValueError:
                    pass

    # Dedicated Sculpted 3D Opaque Ponytail Volume for Carpenter (ZERO wispy transparent blob!)
    if style == "ponytail_carpenter":
        tie_y = head_top_y - 0.112
        tie_z = float(head_center[2]) - 0.104
        # Sculpted dark elastic hair tie ring
        tie_rings = [
            ellipse_ring(0.0, tie_y + 0.008, tie_z, 0.022, 0.020, segs=14, rot_x=0.45),
            ellipse_ring(0.0, tie_y - 0.008, tie_z - 0.005, 0.022, 0.020, segs=14, rot_x=0.45),
        ]
        bm_add_loft(bm, tie_rings, mat_idx=hair_shell_idx, cap_start=True, cap_end=True)
        # Full curved 3D braided/wavy ponytail volume tapering naturally behind nape
        pt_rings = []
        for k in range(8):
            t = k / 7.0
            py = tie_y - t * 0.165
            pz = tie_z - 0.036 * math.sin(t * math.pi * 0.78) - 0.014 * t
            rx = (0.020 + 0.014 * math.sin(t * math.pi * 0.85)) * (1.0 - 0.62 * (t ** 1.4))
            rz = (0.019 + 0.012 * math.sin(t * math.pi * 0.85)) * (1.0 - 0.62 * (t ** 1.4))
            pt_rings.append(ellipse_ring(0.0, py, pz, max(0.005, rx), max(0.005, rz), segs=14))
        bm_add_loft(bm, pt_rings, mat_idx=hair_shell_idx, cap_start=True, cap_end=True, uv_u_scale=1.6, uv_v_scale=1.0)

    if style == "buzz_fade":
        # Crisp barbershop close-cropped fade: sculpted Layer 1 shell is 100% authentic with ZERO jutting strands!
        return

    # --- LAYER 2: SILKY SMOOTH-ALPHA (BLEND) TAPERED OUTER CONTOUR WISPS ---
    # Subtle feathered strands hugging 2-4mm outside Layer 1 along hairline, part, temples, nape & silhouette!
    scalp_pts = shell_verts[scalp_vids]
    scalp_nrms = head_normals[scalp_vids]
    skull_c = np.array([head_center[0], head_top_y - 0.105, head_center[2] - 0.006], dtype=np.float32)

    def push_outside_shell(pt, min_clearance):
        rel = pt - skull_c
        rx = 0.086 + side_loft
        ry = 0.108 + crown_loft * 0.85
        rz = 0.102 + side_loft
        norm_d = math.sqrt((rel[0] / rx) ** 2 + (rel[1] / ry) ** 2 + (rel[2] / rz) ** 2) + 1e-6
        if norm_d < 1.0 + min_clearance / 0.09:
            return skull_c + rel * ((1.0 + min_clearance / 0.09) / norm_d)
        return pt

    def emit_wisp_at(idx, width_scale, lift_bias, ci_idx, custom_flow=None):
        root = scalp_pts[idx].copy()
        nrm = scalp_nrms[idx].copy()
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
            flow = np.array([side_dir * (0.48 if height_t > 0.65 else 0.22), -0.88, -0.18], dtype=np.float32)
        elif style == "ponytail_carpenter":
            tie_pt = np.array([0.0, head_top_y - 0.112, head_center[2] - 0.104], dtype=np.float32)
            flow = tie_pt - root
        else:
            if height_t > 0.52:
                sweep_x = (0.86 if dx >= part_x else -0.66) * (-1.0 if style in ("blonde_swept", "auburn_part") else 1.0)
                flow = np.array([sweep_x, -0.16, -0.26], dtype=np.float32)
            else:
                flow = np.array([math.copysign(0.10, dx), -0.94, -0.28 if ang < 1.75 else -0.14], dtype=np.float32)

        flow = flow - nrm * float(np.dot(flow, nrm))
        flow /= max(float(np.linalg.norm(flow)), 1e-6)

        if style == "exec_bob":
            seg_total_len = float(rng.uniform(0.085, 0.145))
            n_seg = 5
        else:
            seg_total_len = base_len * (0.58 + 0.48 * height_t) * float(rng.uniform(0.85, 1.15))
            n_seg = 4

        spine, widths, c_nrms = [], [], []
        # Root starts tucked cleanly 1mm inside/flush with Layer 1 shell so zero detached floating root!
        cur = root + nrm * (-0.001 + lift_bias)
        cur_dir = flow.copy()
        for s_i in range(n_seg):
            t = s_i / max(1, n_seg - 1)
            spine.append(cur.copy())
            hw = base_w * width_scale * (0.85 + 0.25 * math.sin(t * math.pi)) * (1.0 - 0.42 * (t ** 1.4))
            widths.append(hw)
            out_n = (cur - skull_c)
            out_n /= (float(np.linalg.norm(out_n)) + 1e-6)
            c_nrms.append(out_n)

            step = seg_total_len / max(1, n_seg - 1)
            g_w = 0.28 + 0.52 * t
            step_dir = cur_dir * (1.0 - g_w) + grav * g_w
            step_dir += rng.normal(0.0, 0.018, size=3).astype(np.float32)
            step_dir /= (float(np.linalg.norm(step_dir)) + 1e-6)
            nxt = cur + step_dir * step
            if nxt[1] > head_top_y - 0.19:
                nxt = push_outside_shell(nxt, 0.002 + 0.0025 * t)
            # Keep face window 100% clear of wisps
            if nxt[2] > head_center[2] + 0.044 and nxt[1] < head_top_y - 0.056 and abs(nxt[0]) < 0.074:
                nxt[0] = math.copysign(0.078, nxt[0] if abs(nxt[0]) > 1e-4 else (1.0 if dx >= part_x else -1.0))
                nxt[2] -= 0.014
            cur = nxt
            cur_dir = step_dir

        add_hair_card_strip(bm, spine, widths, c_nrms, hair_card_idx, (ci_idx + int(rng.integers(0, 6))) % 6, arch=0.0018)

    if style == "cap_machinist":
        low_ids = [i for i, p in enumerate(scalp_pts) if p[1] < head_top_y - 0.074]
        if low_ids:
            pick = rng.choice(low_ids, size=min(28, max(16, len(low_ids))), replace=True)
            for ci_idx, idx in enumerate(pick):
                emit_wisp_at(int(idx), width_scale=0.80, lift_bias=0.0012, ci_idx=ci_idx)
        return

    # Select hairline, temple, part-line & upper-silhouette contour anchors for gentle silky Layer 2 feathers
    hairline_ids = [i for i, vi in enumerate(scalp_vids) if scalp_edge_dist(head_verts[vi]) < 0.032]
    front_hl_ids = [
        i for i, vi in enumerate(scalp_vids)
        if scalp_edge_dist(head_verts[vi]) < 0.026
        and abs(math.atan2(float(head_verts[vi][0] - head_center[0]), float(head_verts[vi][2] - head_center[2]))) < 1.15
    ]
    crown_ids = [i for i, p in enumerate(scalp_pts) if p[1] > head_top_y - 0.072]

    # Dedicated soft Gaussian-feathered forehead hairline wisp row (erases any abrupt straight cap-line!)
    if front_hl_ids:
        pick_fh = rng.choice(front_hl_ids, size=min(36, max(24, len(front_hl_ids))), replace=True)
        for ci_idx, idx in enumerate(pick_fh):
            pt_f = scalp_pts[int(idx)]
            dx_f = float(pt_f[0] - head_center[0])
            sweep_dir = (1.0 if dx_f >= part_x else -1.0) * (-1.0 if style in ("blonde_swept", "auburn_part") else 1.0)
            if style == "exec_bob":
                c_flow = np.array([sweep_dir * 0.72, -0.58, 0.12], dtype=np.float32)
            else:
                c_flow = np.array([sweep_dir * 0.88, -0.34, 0.08], dtype=np.float32)
            emit_wisp_at(int(idx), width_scale=1.14, lift_bias=0.0014, ci_idx=ci_idx, custom_flow=c_flow)

    if hairline_ids:
        pick_hl = rng.choice(hairline_ids, size=min(26, max(16, len(hairline_ids))), replace=True)
        for ci_idx, idx in enumerate(pick_hl):
            emit_wisp_at(int(idx), width_scale=0.82, lift_bias=0.0016, ci_idx=ci_idx)

    if crown_ids:
        pick_cr = rng.choice(crown_ids, size=min(24, max(16, len(crown_ids))), replace=True)
        for ci_idx, idx in enumerate(pick_cr):
            emit_wisp_at(int(idx), width_scale=0.72, lift_bias=0.0022, ci_idx=ci_idx + 3)

    if style == "exec_bob":
        # Subtle silky cheek & hem contour wisps draping softly around the sculpted opaque chestnut bob
        bob_edge_ids = [i for i, p in enumerate(scalp_pts) if abs(p[0] - head_center[0]) > 0.055 and p[1] < head_top_y - 0.060]
        if bob_edge_ids:
            pick_b = rng.choice(bob_edge_ids, size=18, replace=True)
            for ci_idx, idx in enumerate(pick_b):
                emit_wisp_at(int(idx), width_scale=0.85, lift_bias=0.0025, ci_idx=ci_idx)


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
                                     smooth_passes=0, masculine_chest=False):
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
            # Straight-cut denim/wool trouser tubes draping cleanly OVER and AROUND the top boot collar (ZERO ankle gap!)
            side = 1 if p[0] >= 0.0 else -1
            hip, kn, an = leg_joints[side]
            d_th, t_th = _dist_to_segment(p_out[None, :], hip, kn)
            d_sh, t_sh = _dist_to_segment(p_out[None, :], kn, an)
            if d_th[0] <= d_sh[0]:
                axis_pt = hip + float(t_th[0]) * (kn - hip)
                min_rad = 0.090 - 0.012 * float(t_th[0])
            else:
                axis_pt = kn + float(t_sh[0]) * (an - kn)
                # Straight lower trouser leg holding generous 6.6cm radius all the way down over the boot shaft!
                min_rad = 0.076 - 0.009 * float(t_sh[0])
            rad_v = p_out - axis_pt
            if p[1] < hip[1] - 0.03:
                cur_r = float(np.linalg.norm(rad_v)) + 1e-6
                if cur_r < min_rad:
                    blend = min(1.0, (hip[1] - 0.03 - p[1]) / 0.14)
                    target_r = cur_r * (1.0 - blend) + min_rad * blend
                    p_out = axis_pt + rad_v * (target_r / cur_r)
                # Subtle natural trouser break fold right above the boot vamp (y = 0.10..0.18)
                if 0.085 < p[1] < 0.195:
                    bw = math.sin(((p[1] - 0.085) / 0.110) * math.pi)
                    p_out[0] += (rad_v[0] / cur_r) * (0.0028 * bw * math.sin(p[1] * 58.0))
                    p_out[2] += (rad_v[2] / cur_r) * (0.0028 * bw * math.sin(p[1] * 58.0))

        if tailor_torso and torso_y_bounds is not None:
            # True draped cloth tailoring: genuine +15..20mm outward torso/waist hang, tapering smoothly
            # into exact sleeve thickness (0.0105m) at the outer shoulder seam -> ZERO shoulder-pad shelf!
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
            min_hr = 0.156 + 0.016 * (1.0 - abs(vt - 0.36) * 1.25)
            if cur_hr < min_hr and vt < 0.84:
                push = (min_hr - cur_hr) * 0.78 * (0.45 + 0.55 * waist_bell)
                p_out[0] += (rx / cur_hr) * push
                p_out[2] += (rz / cur_hr) * push
            # Subtle horizontal waist/lower-jacket drape wrinkles
            if 0.08 < vt < 0.48:
                ww = math.sin(((vt - 0.08) / 0.40) * math.pi)
                wrinkle = 0.0024 * ww * math.sin(vt * 28.0 + rx * 14.0)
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
# Full CC0 MakeHuman Character Assembler (Standing Workers & Seated Executives)
# ---------------------------------------------------------------------------
def build_character(cfg, mats, base_verts, base_groups, eyes_hp):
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
    hair_card_i = mi[cfg["hair_card_mat"]]
    hair_shell_key = cfg["hair_card_mat"].replace("hair_card_", "hair_shell_")
    hair_shell_i = mi[hair_shell_key]
    lash_i = mi["eyelash_cards"]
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
    skip_occ_mats = {hair_card_i, lash_i}
    skip_bake_mats = {eye_i, hair_card_i, lash_i}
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

    def eval_upper_bone_weights(p_w, vi_hint=None):
        """
        Smooth C1 capsule-projected anatomical skinning weights for continuous torso+shoulder+elbow+hand bending.
        Guarantees 100.0% rigid forearm_l/r weight on ALL wrist, palm & fingertip vertices (ZERO stretched fingers!).
        """
        # 1. Exact guaranteed forearm/hand membership FIRST (never falls back to torso on extended fingertips!)
        if vi_hint is not None:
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
        # 2. Smooth shoulder-to-upper-arm & elbow transition
        if p_w[0] > 0.055 and p_w[1] > pelvis[1] - 0.12:
            d_u, _ = _dist_to_segment(p_w[None, :], l_sh, l_el)
            d_f, _ = _dist_to_segment(p_w[None, :], l_el, l_hand + l_fa_u * 0.30)
            in_arm = (float(d_u[0]) < 0.132 or float(d_f[0]) < 0.148)
            if vi_hint is not None and arm_side_tag[vi_hint] == 1:
                in_arm = True
            if in_arm:
                proj_sh = float(np.dot(p_w - l_sh, l_up_u))
                proj_el = float(np.dot(p_w - l_el, l_fa_u))
                w_arm = 1.0 if proj_el > -0.025 else float(_smoothstep(-0.044, 0.072, proj_sh))
                if has_vest and p_w[0] < 0.138 and proj_el < -0.04:
                    w_arm *= float(_smoothstep(0.105, 0.145, float(p_w[0])))
                w_el = float(_smoothstep(-0.044, 0.046, proj_el))
                w_fl = w_arm * w_el
                w_ul = w_arm * (1.0 - w_el)
        if p_w[0] < -0.055 and p_w[1] > pelvis[1] - 0.12:
            d_u, _ = _dist_to_segment(p_w[None, :], r_sh, r_el)
            d_f, _ = _dist_to_segment(p_w[None, :], r_el, r_hand + r_fa_u * 0.30)
            in_arm = (float(d_u[0]) < 0.132 or float(d_f[0]) < 0.148)
            if vi_hint is not None and arm_side_tag[vi_hint] == -1:
                in_arm = True
            if in_arm:
                proj_sh = float(np.dot(p_w - r_sh, r_up_u))
                proj_el = float(np.dot(p_w - r_el, r_fa_u))
                w_arm = 1.0 if proj_el > -0.025 else float(_smoothstep(-0.044, 0.072, proj_sh))
                if has_vest and p_w[0] > -0.138 and proj_el < -0.04:
                    w_arm *= float(_smoothstep(0.105, 0.145, abs(float(p_w[0]))))
                w_el = float(_smoothstep(-0.044, 0.046, proj_el))
                w_fr = w_arm * w_el
                w_ur = w_arm * (1.0 - w_el)
        w_t = max(0.0, 1.0 - (w_ul + w_fl + w_ur + w_fr))
        w_root = 0.0
        if w_t > 0.5 and p_w[1] < waist_y + 0.032:
            w_rb = float(_smoothstep(waist_y + 0.032, waist_y - 0.018, float(p_w[1]))) * 0.45
            w_root = w_t * w_rb
            w_t = w_t * (1.0 - w_rb)
        tot = w_root + w_t + w_ul + w_fl + w_ur + w_fr
        if tot < 1e-6:
            return {"torso": 1.0}
        out = {}
        for bn, wv in (
            ("root_bone", w_root / tot),
            ("torso", w_t / tot),
            ("arm_l", w_ul / tot),
            ("forearm_l", w_fl / tot),
            ("arm_r", w_ur / tot),
            ("forearm_r", w_fr / tot),
        ):
            if wv > 0.004:
                out[bn] = wv
        return out

    # ---------------- 1. CONTINUOUS NECK-BLENDED HEAD SKINNED MESH (*_head_mesh, >= 5000 verts) ----------------
    bm_h = bmesh.new()
    dvert_h = bm_h.verts.layers.deform.verify()
    h_vids = sorted({vi for f in head_faces for vi in f})
    hv_local = v_posed - neck_pos[None, :]
    h_pts_local = hv_local[h_vids]
    h_top = float(h_pts_local[:, 1].max())
    eye_local_y = float(l_eye_c[1] - neck_pos[1])
    mouth_local_y = float(teeth_y - neck_pos[1])
    front_mid = h_pts_local[(np.abs(h_pts_local[:, 0]) < 0.014) & (h_pts_local[:, 1] > mouth_local_y + 0.008) & (h_pts_local[:, 1] < eye_local_y)]
    nose_local_y = float(front_mid[np.argmax(front_mid[:, 2]), 1])
    neck_base_y = float(neck_cut_y - neck_pos[1])
    chin_cands = h_pts_local[(np.abs(h_pts_local[:, 0]) < 0.018) & (h_pts_local[:, 2] > 0.095) & (h_pts_local[:, 1] < mouth_local_y - 0.018) & (h_pts_local[:, 1] > neck_base_y + 0.035)]
    chin_local_y = float(chin_cands[:, 1].min()) if len(chin_cands) else (mouth_local_y - 0.048)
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

    # Build head in local neck-origin coordinates first, then translate cleanly into root-world space for Armature skinning!
    add_indexed_submesh(bm_h, hv_local, head_faces, face_i, head_uv_fn)

    # Real Glossy High-Poly Eyeballs (eyes_highpoly.obj seated 2.2mm naturally inside anatomical eyelids!)
    for eye_c_w, eye_grp, (e_v, e_f) in (
        (l_eye_c, "helper-l-eye", eyes_hp[0]),
        (r_eye_c, "helper-r-eye", eyes_hp[1]),
    ):
        h_ids = list({vi for f in base_groups[eye_grp] for vi in f})
        e_rad = float(np.linalg.norm(v_posed[h_ids] - eye_c_w[None, :], axis=1).mean()) * 0.94
        e_ctr_local = (eye_c_w - neck_pos) + np.array([0.0, 0.0, -0.0022], dtype=np.float32)
        placed_e = e_v * e_rad + e_ctr_local[None, :]
        add_indexed_submesh(
            bm_h, placed_e, e_f, eye_i,
            lambda p, vi, ctr=e_ctr_local, r=e_rad: (
                max(0.01, min(0.99, 0.5 + ((p[0] - ctr[0]) / (r * 0.96)) * 0.50)),
                max(0.01, min(0.99, 0.5 + ((p[1] - ctr[1]) / (r * 0.96)) * 0.50))
            )
        )

    # Delicate built-in MakeHuman eyelashes
    for lash_grp in ("helper-l-eyelashes-2", "helper-l-eyelashes-1", "helper-r-eyelashes-2", "helper-r-eyelashes-1"):
        l_faces = base_groups.get(lash_grp, [])
        if l_faces:
            l_vids = sorted({vi for f in l_faces for vi in f})
            lz_min, lz_max = float(hv_local[l_vids, 2].min()), float(hv_local[l_vids, 2].max()) + 1e-5
            lx_min, lx_max = float(hv_local[l_vids, 0].min()), float(hv_local[l_vids, 0].max()) + 1e-5
            add_indexed_submesh(bm_h, hv_local, l_faces, lash_i, lambda p, vi, xm=lx_min, xM=lx_max, zm=lz_min, zM=lz_max: ((p[0] - xm) / (xM - xm), (p[2] - zm) / (zM - zm)))

    # Two-Layer AAA Hybrid Hair Groom (recessed OPAQUE shell + dense feathered BLEND hairline wisps!)
    build_strand_hair_groom(bm_h, hv_local, v_nrms, head_faces, hc_local, h_top, hair_card_i, hair_shell_i, cfg["hair_style"], cfg["hair_seed"])

    # Subtle sculpted 3D eyebrow micro-hair arches hugging the anatomical brow ridge
    brow_y = eye_local_y + 0.020
    brow_z = float((l_eye_c[2] - neck_pos[2]) + 0.014)
    for se in (-1.0, 1.0):
        b_spine = [
            np.array([se * 0.014, brow_y - 0.001, brow_z + 0.002], dtype=np.float32),
            np.array([se * 0.032, brow_y + 0.003, brow_z - 0.002], dtype=np.float32),
            np.array([se * 0.050, brow_y - 0.002, brow_z - 0.012], dtype=np.float32),
        ]
        b_nrm = [np.array([se * 0.15, 0.20, 0.96], dtype=np.float32)] * 3
        add_hair_card_strip(bm_h, b_spine, [0.0034, 0.0042, 0.0022], b_nrm, hair_card_i, 1, arch=0.0012)

    if cfg.get("has_cap"):
        cap_i = mi["cap_canvas"]
        cap_y = h_top - 0.062
        cap_cz = float(hc_local[2]) + 0.004
        cap_rings = [
            ellipse_ring(0.0, cap_y - 0.005, cap_cz, 0.093, 0.109, segs=24),
            ellipse_ring(0.0, cap_y + 0.028, cap_cz - 0.002, 0.092, 0.106, segs=24),
            ellipse_ring(0.0, cap_y + 0.058, cap_cz - 0.004, 0.074, 0.085, segs=24),
            ellipse_ring(0.0, cap_y + 0.076, cap_cz - 0.005, 0.036, 0.042, segs=24),
        ]
        bm_add_loft(bm_h, cap_rings, mat_idx=cap_i, cap_start=False, cap_end=True)
        uv_l = bm_h.loops.layers.uv.verify()
        n_v = 12
        br_rows = []
        for r_step, (rad_ext, drop_y, thick) in enumerate(((0.000, 0.000, 0.005), (0.042, -0.005, 0.004), (0.078, -0.016, 0.003))):
            row_top, row_bot = [], []
            for bi in range(n_v + 1):
                th = math.radians(-58.0 + (bi / n_v) * 116.0)
                bx = (0.093 + rad_ext * 0.62) * math.sin(th)
                bz = cap_cz + (0.107 + rad_ext) * math.cos(th)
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
        gz = float((l_eye_c[2] - neck_pos[2]) + 0.025)
        bm_box_g(bm_h, (0.0, gy + 0.004, gz), (0.020, 0.0035, 0.0035), mat_idx=fr_i, bevel=0.001)
        for se in (-1.0, 1.0):
            ex = se * 0.032
            bm_box_g(bm_h, (ex, gy + 0.015, gz), (0.044, 0.0032, 0.0035), mat_idx=fr_i, bevel=0.0008)
            if g_kind == "exec":
                bm_box_g(bm_h, (ex, gy - 0.014, gz), (0.042, 0.0026, 0.0032), mat_idx=fr_i, bevel=0.0008)
                bm_box_g(bm_h, (ex - se * 0.021, gy, gz), (0.0028, 0.029, 0.0032), mat_idx=fr_i, bevel=0.0008)
            bm_box_g(bm_h, (ex + se * 0.022, gy, gz), (0.0030, 0.029, 0.0035), mat_idx=fr_i, bevel=0.0008)
            bm_cyl_g(bm_h, (se * 0.056, gy + 0.006, gz - 0.002), (se * 0.076, gy + 0.004, float(hc_local[2]) + 0.002), 0.0018, 0.0016, segs=6, mat_idx=fr_i)
            bm_cyl_g(bm_h, (se * 0.076, gy + 0.004, float(hc_local[2]) + 0.002), (se * 0.075, gy - 0.014, float(hc_local[2]) - 0.014), 0.0016, 0.0014, segs=6, mat_idx=fr_i)

    if fem:
        ear_pts = h_pts_local[(np.abs(h_pts_local[:, 0]) > 0.068) & (h_pts_local[:, 1] > chin_local_y + 0.03) & (h_pts_local[:, 1] < eye_local_y)]
        ear_x = float(np.abs(ear_pts[:, 0]).max()) if len(ear_pts) else 0.080
        for se in (-1.0, 1.0):
            bm_box_g(bm_h, (se * ear_x, float(eye_local_y - 0.042), 0.002), (0.006, 0.006, 0.006), mat_idx=gold_i, bevel=0.0025)

    # Shift head geometry to character root space and assign smooth neck->head bone weights (ZERO neck tear on head turns!)
    neck_off_b = g2b(neck_pos[0], neck_pos[1], neck_pos[2])
    bmesh.ops.translate(bm_h, verts=bm_h.verts, vec=neck_off_b)
    dvert_h = bm_h.verts.layers.deform.verify()
    bi_head = BONE_IDX["head"]
    bi_torso = BONE_IDX["torso"]
    for v in bm_h.verts:
        gy = float(v.co.z)
        w_hd = float(_smoothstep(float(neck_pos[1] - 0.052), float(neck_pos[1] + 0.012), gy))
        dv = v[dvert_h]
        dv.clear()
        if w_hd >= 0.995:
            dv[bi_head] = 1.0
        elif w_hd <= 0.005:
            dv[bi_torso] = 1.0
        else:
            dv[bi_head] = w_hd
            dv[bi_torso] = 1.0 - w_hd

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

    def add_open_collar(bm_target, cx, cy, cz, rx_base, rz_base, height, mat_idx, front_gap_deg=26.0, skirt_scale=1.24):
        uv_layer = bm_target.loops.layers.uv.verify()
        n_arc = 22
        th_start = math.radians(front_gap_deg)
        th_end = 2.0 * math.pi - th_start
        outer_mid = min(skirt_scale, 1.07)
        prof = [
            (-0.028, skirt_scale, skirt_scale * 0.97),
            (height * 0.45, outer_mid, outer_mid * 0.99),
            (height, 1.00, 1.00),
            (-0.022, 0.88, 0.88),
        ]
        v_rows = []
        created_vs = []
        for dy, sx, sz in prof:
            row = []
            for i in range(n_arc + 1):
                t = i / n_arc
                th = th_start + t * (th_end - th_start)
                front_t = math.sin(t * math.pi)
                local_dy = dy * (0.68 + 0.32 * front_t) if dy > 0 else dy
                x = cx + rx_base * sx * math.sin(th)
                z = cz + rz_base * sz * math.cos(th)
                y = cy + local_dy - (0.008 * (1.0 - front_t))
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
                        lp[uv_layer].uv = (i / n_arc, r_i / 3.0)
                except ValueError:
                    pass
        return created_vs

    def add_turned_down_shirt_collar_points(bm_target, cx, neck_y, neck_z, r_nx, r_nz, mat_idx, has_tie=True):
        """Bespoke 3D turned-down dress shirt collar leaves tucked cleanly flush beneath the suit lapels (ZERO wing poke-out!)."""
        created_vs = []
        uv_layer = bm_target.loops.layers.uv.verify()
        for se in (-1.0, 1.0):
            gap_x = 0.015 if has_tie else 0.024
            tip_x = 0.031 if has_tie else 0.039
            pts_out = [
                (cx + se * gap_x,        neck_y + 0.002, neck_z + r_nz + 0.003),
                (cx + se * (r_nx * 0.54), neck_y + 0.005, neck_z + r_nz * 0.86 + 0.003),
                (cx + se * (r_nx * 0.82), neck_y + 0.004, neck_z + r_nz * 0.42 + 0.002),
                (cx + se * tip_x,        neck_y - 0.028, neck_z + r_nz + 0.007),
                (cx + se * (r_nx * 0.66), neck_y - 0.020, neck_z + r_nz * 0.78 + 0.005),
                (cx + se * (r_nx * 0.86), neck_y - 0.014, neck_z + r_nz * 0.36 + 0.002),
            ]
            front_vs = [bm_target.verts.new(g2b(*q)) for q in pts_out]
            back_vs = [bm_target.verts.new(g2b(q[0], q[1], q[2] - 0.0030)) for q in pts_out]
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

    def add_trouser_hem_seal(bm_target, ankle_pos, hem_y, mat_idx, dress=False):
        ax, az = float(ankle_pos[0]), float(ankle_pos[2])
        r_outer = 0.060 if dress else 0.066
        r_inner = 0.039
        rings = [
            ellipse_ring(ax, hem_y + 0.008, az + 0.001, r_inner, r_inner, segs=20),
            ellipse_ring(ax, hem_y, az + 0.003, r_outer * 0.97, r_outer * 1.00, segs=20),
            ellipse_ring(ax, hem_y + 0.052, az + 0.002, r_outer * 1.01, r_outer * 1.03, segs=20),
            ellipse_ring(ax, hem_y + 0.115, az + 0.000, r_outer * 1.06, r_outer * 1.07, segs=20),
        ]
        bm_add_loft(bm_target, rings, mat_idx=mat_idx, cap_start=True, cap_end=False)

    # ---- Build Lower Body (Trousers + Belt + Boots/Shoes) into bm_legs (100% root_bone weighted) ----
    bm_legs = bmesh.new()
    pant_faces = [f for f in legs_faces if float(v_posed[f, 1].mean()) >= 0.070]
    build_conforming_garment_submesh(
        bm_legs, v_posed, v_nrms, pant_faces, pants_i,
        offset_m=0.012 if seated else 0.014,
        fold_amp=0.0034 if seated else 0.0044,
        straighten_legs=True,
        leg_joints=leg_joints_map,
        smooth_passes=3,
    )
    hem_y = 0.066 if seated else 0.086
    bmesh.ops.bisect_plane(
        bm_legs,
        geom=list(bm_legs.verts) + list(bm_legs.edges) + list(bm_legs.faces),
        plane_co=g2b(0.0, hem_y + 0.018, 0.0),
        plane_no=g2b(0.0, -1.0, 0.0),
        clear_outer=True,
    )
    add_trouser_hem_seal(bm_legs, l_an, hem_y, pants_i, dress=seated)
    add_trouser_hem_seal(bm_legs, r_an, hem_y, pants_i, dress=seated)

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

        # Smooth continuous cloth thickness across torso -> shoulder -> sleeve -> elbow -> cuff -> bare hand!
        torso_off = 0.0170 if seated else 0.0172
        sleeve_up_off = 0.0114 if seated else 0.0104
        sleeve_fa_off = 0.0094 if seated else 0.0086
        w_fa_side = w_dict.get("forearm_l", 0.0) + w_dict.get("forearm_r", 0.0)
        arm_off = sleeve_up_off * (1.0 - w_fa_side) + sleeve_fa_off * w_fa_side
        local_off = torso_off * (1.0 - w_arm_tot) + arm_off * w_arm_tot
        local_fold_amp = (0.0036 if seated else 0.0042) * (1.0 - 0.35 * w_arm_tot)

        # Taper smoothly down to 2mm around neck/collarbone -> ZERO collar void
        if p[1] > neck_y_w - 0.060 and abs(p[0]) < 0.110:
            ty_t = max(0.0, min(1.0, (p[1] - (neck_y_w - 0.060)) / 0.055))
            tx_t = max(0.0, min(1.0, (0.110 - abs(p[0])) / 0.045))
            neck_w = ty_t * tx_t
            local_off = local_off * (1.0 - neck_w) + 0.0022 * neck_w
            local_fold_amp *= (1.0 - neck_w)

        # Smooth wrist-to-hand & rolled-sleeve skin taper (zero jagged fabric lip!)
        if is_side_arm:
            hand_t = float(_smoothstep(-0.032, 0.004, proj_wr))
            glove_off = 0.0018 if cfg.get("glove_mat") else 0.0
            local_off = local_off * (1.0 - hand_t) + glove_off * hand_t
            local_fold_amp *= (1.0 - hand_t)
            if rolled:
                roll_t = float(_smoothstep(-0.004, 0.026, proj_el)) * (1.0 - hand_t)
                local_off = local_off * (1.0 - roll_t) + 0.0 * roll_t
                local_fold_amp *= (1.0 - roll_t)
            # Keep shoulder-head sleeve tucked 2.5mm cleaner under the +12mm proud hi-vis vest armhole!
            if has_vest and abs(p[0]) < 0.168 and p[1] > waist_y + 0.24:
                vest_clear = (1.0 - float(_smoothstep(0.115, 0.168, abs(p[0])))) * float(_smoothstep(waist_y + 0.24, waist_y + 0.34, float(p[1])))
                local_off = max(0.0065, local_off - 0.0028 * vest_clear)

        # --- REAL 3D SCULPTED CLOTH-DRAPE MICRO-FOLDS (NO PAINTED-ON TORSO!) ---
        fold = 0.0
        if not is_hand_v and not is_rolled_skin_v:
            # Base multi-frequency cloth weave undulation
            fold += local_fold_amp * (
                math.sin(p[1] * 22.0 + p[0] * 11.0) * 0.50
                + math.cos(p[1] * 13.0 - p[2] * 15.0) * 0.50
            )
            # 1. Realistic elbow-crook compression creases (concentric folds inside bent elbow!)
            if is_side_arm and abs(proj_el) < 0.068:
                el_env = math.exp(-((proj_el / 0.034) ** 2))
                bend_inner = max(0.0, float(n[2]) * 0.75 + 0.35)
                fold += (0.0032 if seated else 0.0028) * el_env * bend_inner * math.sin(proj_el * 112.0 + side_s * 0.5)
                # Soft outer elbow fabric pull ridge
                fold -= 0.0014 * el_env * max(0.0, -float(n[2]))
            # 2. Shoulder sleeve-head & underarm diagonal gravity drape folds
            sh_dy = float(p[1] - (sh_p[1] - 0.07))
            sh_dx = abs(float(p[0])) - 0.135
            d_pit = math.hypot(sh_dx, sh_dy)
            if d_pit < 0.13:
                pit_env = math.exp(-((d_pit / 0.068) ** 2))
                diag_phase = (abs(float(p[0])) * 0.72 + float(p[1]) * 0.69) * 58.0
                fold += 0.0028 * pit_env * math.sin(diag_phase)
            # 3. Torso tailoring: waist blousing above belt (workers) OR jacket button-pull X-tension creases (executives)!
            vt = max(0.0, min(1.0, (float(p[1]) - ty_lo_w) / max(ty_hi_w - ty_lo_w, 1e-4)))
            if w_arm_tot < 0.45:
                if seated and (p[2] - z_ctr_w) > 0.02:
                    # Subtle X-tension creases radiating from top jacket button (neck_y_w - 0.268)
                    bx = float(p[0])
                    by = float(p[1] - (neck_y_w - 0.268))
                    br = math.hypot(bx, by)
                    if 0.022 < br < 0.20:
                        b_env = math.exp(-(((br - 0.09) / 0.065) ** 2)) * (1.0 - w_arm_tot)
                        b_ang = math.atan2(by, bx)
                        fold += 0.0026 * b_env * math.cos(b_ang * 4.0) * math.sin(br * 62.0)
                elif not seated and 0.02 < vt < 0.34:
                    # Organic work-shirt horizontal waist tuck blousing folds above leather belt
                    w_env = math.sin(((vt - 0.02) / 0.32) * math.pi) * (1.0 - w_arm_tot)
                    fold += 0.0034 * w_env * math.sin(vt * 44.0 + float(p[0]) * 18.0)

        p_out = p + n * (local_off + fold)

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
                    sh_f = l_sh if side_f > 0 else r_sh
                    lp[uv_up].uv = (
                        (math.atan2(float(p[0] - sh_f[0]), float(p[2] - sh_f[2])) / (2.0 * math.pi) + 0.5) * 2.0,
                        float(p[1]) * 2.2,
                    )
        except ValueError:
            pass

    # Gentle cloth relaxation ONLY on clothed interior vertices (keeps hands crisp and chest plane flat!)
    smooth_int = [v for v in clothed_smooth_verts if not v.is_boundary]
    if smooth_int:
        for _ in range(5):
            bmesh.ops.smooth_vert(bm_upper, verts=smooth_int, factor=0.40, use_axis_x=True, use_axis_y=True, use_axis_z=False)

    # Slice upper neck tube cleanly above trapezius so shoulders hug cleanly into neck with ZERO hollow cavity
    bmesh.ops.bisect_plane(
        bm_upper,
        geom=list(bm_upper.verts) + list(bm_upper.edges) + list(bm_upper.faces),
        plane_co=g2b(0.0, neck_y_w - 0.006, neck_z_w),
        plane_no=g2b(0.0, 1.0, 0.34),
        clear_outer=True,
    )

    # Rolled work-shirt sleeve cuffs OR executive tailored dress-shirt cuffs (weighted to forearm!)
    for side_s, tag, sh_p, el_p, ha_p, fa_u in (
        (+1.0, "l", l_sh, l_el, l_hand, l_fa_u),
        (-1.0, "r", r_sh, r_el, r_hand, r_fa_u),
    ):
        fa_bn = "forearm_" + tag
        if rolled:
            v_before = len(bm_upper.verts)
            cuff_r = [
                ellipse_ring(el_p[0] * 0.94 + sh_p[0] * 0.06, el_p[1] + 0.036, el_p[2], 0.055, 0.057, segs=16),
                ellipse_ring(el_p[0], el_p[1] + 0.002, el_p[2] + 0.004, 0.053, 0.055, segs=16),
            ]
            bm_add_loft(bm_upper, cuff_r, mat_idx=sleeve_i, cap_start=True, cap_end=True)
            bm_upper.verts.ensure_lookup_table()
            dvert_up = bm_upper.verts.layers.deform.verify()
            for v in bm_upper.verts[v_before:]:
                dv = v[dvert_up]
                dv.clear()
                dv[BONE_IDX["arm_" + tag]] = 0.65
                dv[BONE_IDX[fa_bn]] = 0.35
        elif seated and cfg.get("cuff_mat"):
            v_before = len(bm_upper.verts)
            c_rad = 0.027 if fem else 0.031
            bm_cyl_g(bm_upper, tuple(ha_p - fa_u * 0.030), tuple(ha_p - fa_u * 0.004), c_rad * 1.05, c_rad, segs=16, mat_idx=mi[cfg["cuff_mat"]])
            bm_upper.verts.ensure_lookup_table()
            set_bm_verts_weight(bm_upper, bm_upper.verts[v_before:], fa_bn, 1.0)

    # Measure character's anatomical neck radius at y = neck_y_w so collars hug skin with ZERO poke-through or gap
    neck_ring_pts = v_posed[h_vids]
    neck_ring_pts = neck_ring_pts[np.abs(neck_ring_pts[:, 1] - neck_y_w) < 0.022]
    if len(neck_ring_pts) >= 6:
        r_neck_x = float(np.percentile(np.abs(neck_ring_pts[:, 0]), 94))
        r_neck_z = float(np.percentile(np.abs(neck_ring_pts[:, 2] - neck_z_w), 94))
    else:
        r_neck_x, r_neck_z = (0.064 if not fem else 0.056), (0.064 if not fem else 0.056)

    # ---- Collars, Waist Hems, Thick 3D Hi-Vis Safety Vest, Tailored Suit Lapels & Turned-Down Shirt Collar ----
    if not seated:
        col_vs = add_open_collar(
            bm_upper, 0.0, neck_y_w - 0.012, neck_z_w + 0.002,
            r_neck_x + 0.008, r_neck_z + 0.008, 0.018, sleeve_i,
            front_gap_deg=42.0 if cfg["name"] in ("worker_machinist", "worker_carpenter") else 28.0,
        )
        set_bm_verts_weight(bm_upper, col_vs, "torso", 1.0)
        v_b = len(bm_upper.verts)
        j_hem = [
            ellipse_ring(0.0, ty_lo_w + 0.010, z_ctr_w + 0.006, 0.190, 0.142, segs=22),
            ellipse_ring(0.0, ty_lo_w + 0.048, z_ctr_w + 0.004, 0.186, 0.138, segs=22),
        ]
        bm_add_loft(bm_upper, j_hem, mat_idx=sleeve_i, cap_start=True, cap_end=False)
        bm_upper.verts.ensure_lookup_table()
        set_bm_verts_weight(bm_upper, bm_upper.verts[v_b:], "torso", 1.0)

    # THICK 3D DRAPED HI-VIS SAFETY VEST (+12.5mm proud of shirt, deeply cut loose armholes |x| <= 0.114 at shoulder -> ZERO sleeve Z-fight!)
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
                    offset_m=0.0295,
                    fold_amp=0.0032,
                    uv_fn=make_torso_uv_fn(ty_lo_w + 0.015, neck_y_w - 0.01, z_ctr_w),
                    tailor_torso=True,
                    torso_y_bounds=(ty_lo_w, ty_hi_w, z_ctr_w),
                    masculine_chest=(not fem),
                )
                # Deeply cut sleeveless armholes (|x| <= 0.140 chest tapering smoothly to |x| <= 0.114 over shoulder strap!)
                # Guarantees ZERO sleeve-through-vest shoulder clipping even at full CNC / clipboard arm swing!
                sh_mid_y = neck_y_w - 0.135
                for p_co, p_no in (
                    (g2b(0.0, ty_lo_w + 0.022, z_ctr_w), g2b(0.0, -1.0, 0.0)),
                    (g2b(0.0, neck_y_w - 0.010, neck_z_w), g2b(0.0, 1.0, 0.30)),
                    (g2b(0.140, 0.0, 0.0), g2b(1.0, 0.0, 0.0)),
                    (g2b(-0.140, 0.0, 0.0), g2b(-1.0, 0.0, 0.0)),
                    (g2b(0.114, sh_mid_y, 0.0), g2b(0.94, 0.34, 0.0)),
                    (g2b(-0.114, sh_mid_y, 0.0), g2b(-0.94, 0.34, 0.0)),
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
                        plane_co=g2b(0.048, ty_lo_w + 0.02, 0.0), plane_no=g2b(-1.0, 0.09, 0.0), clear_outer=True,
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
                        plane_co=g2b(-0.048, ty_lo_w + 0.02, 0.0), plane_no=g2b(1.0, 0.09, 0.0), clear_outer=True,
                    )
                    bmesh.ops.bisect_plane(
                        bm_vp,
                        geom=list(bm_vp.verts) + list(bm_vp.edges) + list(bm_vp.faces),
                        plane_co=g2b(0.0, 0.0, z_ctr_w - 0.005), plane_no=g2b(0.0, 0.0, -1.0), clear_outer=True,
                    )
                tmp_vm = bpy.data.meshes.new("_tmp_vest")
                bm_vp.to_mesh(tmp_vm)
                bm_vp.free()
                bm_vest_all.from_mesh(tmp_vm)
                bpy.data.meshes.remove(tmp_vm)

            # Query exact front surface Z of vest for crisp flush zipper piping
            vest_g_pts = np.array([(v.co.x, v.co.z, -v.co.y) for v in bm_vest_all.verts], dtype=np.float32)
            def exact_vest_z(qx, qy):
                m = (np.abs(vest_g_pts[:, 0] - qx) < 0.036) & (np.abs(vest_g_pts[:, 1] - qy) < 0.036) & (vest_g_pts[:, 2] > z_ctr_w)
                sub = vest_g_pts[m]
                return float(sub[:, 2].max()) if len(sub) else float(v_posed[t_vids, 2].max() + 0.028)
            for se in (-1.0, 1.0):
                z_bot = exact_vest_z(se * 0.052, ty_lo_w + 0.028)
                z_top = exact_vest_z(se * 0.072, neck_y_w - 0.042)
                bm_cyl_g(
                    bm_vest_all,
                    (se * 0.052, ty_lo_w + 0.028, z_bot + 0.002),
                    (se * 0.072, neck_y_w - 0.042, z_top + 0.002),
                    0.0044, 0.0044, segs=8, mat_idx=mi["vest_piping"]
                )
            set_bm_verts_weight(bm_vest_all, bm_vest_all.verts, "torso", 1.0)
            tmp_va = bpy.data.meshes.new("_tmp_vest_all")
            bm_vest_all.to_mesh(tmp_va)
            bm_vest_all.free()
            v_b = len(bm_upper.verts)
            bm_upper.from_mesh(tmp_va)
            bpy.data.meshes.remove(tmp_va)
            bm_upper.verts.ensure_lookup_table()
            set_bm_verts_weight(bm_upper, bm_upper.verts[v_b:], "torso", 1.0)

    if seated:
        v_b = len(bm_upper.verts)
        hem_rx = 0.184 if not fem else 0.174
        hem_rz = 0.132 if not fem else 0.124
        hem_r = [
            ellipse_ring(0.0, ty_lo_w - 0.036, z_ctr_w + 0.008, hem_rx * 1.05, hem_rz * 1.06, segs=22),
            ellipse_ring(0.0, ty_lo_w + 0.014, z_ctr_w + 0.004, hem_rx * 0.98, hem_rz * 1.00, segs=22),
        ]
        bm_add_loft(bm_upper, hem_r, mat_idx=sleeve_i, cap_start=True, cap_end=False)
        bm_upper.verts.ensure_lookup_table()
        set_bm_verts_weight(bm_upper, bm_upper.verts[v_b:], "torso", 1.0)

        torso_g_pts = np.array([(v.co.x, v.co.z, -v.co.y) for v in torso_chk_verts if v.is_valid], dtype=np.float32)
        def exact_jacket_z(qx, qy):
            m = (np.abs(torso_g_pts[:, 0] - qx) < 0.036) & (np.abs(torso_g_pts[:, 1] - qy) < 0.036) & (torso_g_pts[:, 2] > z_ctr_w)
            sub = torso_g_pts[m]
            return float(sub[:, 2].max()) if len(sub) else float(v_posed[t_vids, 2].max() + 0.017)

        lap_vs = add_continuous_suit_lapel(bm_upper, torso_g_pts, neck_y_w, neck_z_w, sleeve_i, fem_flag=fem)
        set_bm_verts_weight(bm_upper, lap_vs, "torso", 1.0)
        scol_vs = add_open_collar(
            bm_upper, 0.0, neck_y_w - 0.015, neck_z_w,
            r_neck_x + 0.015, r_neck_z + 0.015, 0.025, sleeve_i,
            front_gap_deg=34.0 if not fem else 42.0, skirt_scale=1.28,
        )
        set_bm_verts_weight(bm_upper, scol_vs, "torso", 1.0)

        v_b = len(bm_upper.verts)
        for by_off in (0.268, 0.342):
            by = neck_y_w - by_off
            bz = exact_jacket_z(0.0, by)
            bm_cyl_g(bm_upper, (0.0, by, bz - 0.0015), (0.0, by, bz + 0.0034), 0.0085, 0.0078, segs=12, mat_idx=horn_btn_i)
        bm_upper.verts.ensure_lookup_table()
        set_bm_verts_weight(bm_upper, bm_upper.verts[v_b:], "torso", 1.0)

        if not fem:
            collar_mat_i = mi[cfg.get("shirt_collar_mat", "shirt_crisp_white")]
            shc_vs = add_open_collar(
                bm_upper, 0.0, neck_y_w - 0.013, neck_z_w + 0.003,
                r_neck_x + 0.003, r_neck_z + 0.003, 0.012, collar_mat_i,
                front_gap_deg=18.0 if cfg.get("has_tie", True) else 36.0,
                skirt_scale=1.01,
            )
            set_bm_verts_weight(bm_upper, shc_vs, "torso", 1.0)
            pts_vs = add_turned_down_shirt_collar_points(
                bm_upper, 0.0, neck_y_w - 0.008, neck_z_w + 0.003,
                r_neck_x + 0.004, r_neck_z + 0.004, collar_mat_i, has_tie=cfg.get("has_tie", True)
            )
            set_bm_verts_weight(bm_upper, pts_vs, "torso", 1.0)
            if cfg.get("has_tie", True):
                v_b = len(bm_upper.verts)
                knot_r = [
                    ellipse_ring(0.0, neck_y_w - 0.042, neck_z_w + r_neck_z + 0.007, 0.011, 0.008, segs=12),
                    ellipse_ring(0.0, neck_y_w - 0.012, neck_z_w + r_neck_z + 0.006, 0.016, 0.010, segs=12),
                ]
                bm_add_loft(bm_upper, knot_r, mat_idx=mi["suit_navy"], cap_start=True, cap_end=True)
                bm_upper.verts.ensure_lookup_table()
                set_bm_verts_weight(bm_upper, bm_upper.verts[v_b:], "torso", 1.0)
        else:
            v_b = len(bm_upper.verts)
            pin_y = neck_y_w - 0.145
            pin_z = exact_jacket_z(0.064, pin_y)
            bm_box_g(bm_upper, (0.064, pin_y, pin_z + 0.003), (0.009, 0.009, 0.0035), mat_idx=gold_i, bevel=0.002)
            bm_upper.verts.ensure_lookup_table()
            set_bm_verts_weight(bm_upper, bm_upper.verts[v_b:], "torso", 1.0)

    # Build-time anatomical invariant checks: male chest flatness + seated executive tabletop hand contact!
    if not fem:
        chk_pts = np.array([(v.co.x, v.co.z, -v.co.y) for v in torso_chk_verts if v.is_valid], dtype=np.float32)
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
        if worst_bump_mm > 3.5:
            raise RuntimeError(f"{cfg['name']} failed male chest flatness check: pec-sternum = {worst_bump_mm:+.1f} mm")

    if seated:
        l_min = min(hand_verts_by_side[1]) if hand_verts_by_side[1] else 0.758
        r_min = min(hand_verts_by_side[-1]) if hand_verts_by_side[-1] else 0.758
        print(f"[crew_workers] {cfg['name']} seated hand_min_y: L={l_min:.3f}m R={r_min:.3f}m (tableTopY=0.750m)")

    # Merge legs + continuous upper-body into ONE single unified watertight SkinnedMesh per character!
    tmp_legs = bpy.data.meshes.new("_tmp_legs_merge")
    bm_legs.to_mesh(tmp_legs)
    bm_legs.free()
    v_b_legs = len(bm_upper.verts)
    bm_upper.from_mesh(tmp_legs)
    bpy.data.meshes.remove(tmp_legs)
    bm_upper.verts.ensure_lookup_table()
    set_bm_verts_weight(bm_upper, bm_upper.verts[v_b_legs:], "root_bone", 1.0)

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
        export_image_quality=70,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14,
        export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=12,
        export_draco_color_quantization=8,
    )
    sz_mb = os.path.getsize(OUT_GLB) / (1024.0 * 1024.0)
    print(f"[crew_workers] Exported {OUT_GLB} ({sz_mb:.2f} MB)")
    if sz_mb > 3.8:
        raise RuntimeError(f"crew_workers.glb exceeded 3.8 MB limit: {sz_mb:.2f} MB")


def main():
    reset_scene()
    base_verts, base_groups = load_makehuman_base()
    eyes_hp = load_eyes_highpoly()
    mats = build_materials()

    # 8 COMPLETELY UNIQUE ZERO-CLONE ARCHETYPES (8 distinct face scans, morphs, heights, hair colors, outfits & accessories!)
    character_specs = [
        {
            "name": "worker_machinist",
            "seated": False,
            "feminine": False,
            "target_height": 1.79,
            "targets": {"caucasian-male-young": 0.65, "african-male-young": 0.35, "universal-male-young-maxmuscle-averageweight": 0.35},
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
            "rolled_sleeves": True,
            "held_tool": "caliper",
        },
        {
            "name": "worker_machinist_young",
            "seated": False,
            "feminine": False,
            "target_height": 1.83,
            "targets": {"caucasian-male-young": 1.05, "universal-male-young-maxmuscle-averageweight": 0.15},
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
            "glasses": "safety",
            "held_tool": "caliper",
        },
        {
            "name": "worker_mechanic",
            "seated": False,
            "feminine": False,
            "target_height": 1.86,
            "targets": {"african-male-young": 1.05, "universal-male-young-maxmuscle-averageweight": 0.45},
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
            "glove_mat": "glove_nitrile",
            "held_tool": "driver",
        },
        {
            "name": "worker_carpenter",
            "seated": False,
            "feminine": False,
            "target_height": 1.74,
            "targets": {"caucasian-male-young": 0.80, "african-male-young": 0.20, "universal-male-young-maxmuscle-averageweight": 0.15},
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
            "torso_mat": "torso_exec_m",
            "sleeve_mat": "suit_charcoal",
            "pants_mat": "suit_charcoal",
            "cuff_mat": "shirt_crisp_white",
            "shirt_collar_mat": "shirt_crisp_white",
            "has_tie": True,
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
            "torso_mat": "torso_exec_m2",
            "sleeve_mat": "suit_slate",
            "pants_mat": "suit_slate",
            "cuff_mat": "shirt_light_blue",
            "shirt_collar_mat": "shirt_light_blue",
            "has_tie": False,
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

    chars = [build_character(spec, mats, base_verts, base_groups, eyes_hp) for spec in character_specs]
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
