"""
Anatomical Human Appendages Realism Module for Epiphany (crew_workers.glb).

Provides high-resolution anatomical posing, sculpting, UV mapping, material helpers,
elliptical garment cuffs, wristwatches, draped straight-cut/tailored trousers, and
multi-part Goodyear-welted work boots & executive cap-toe Oxfords for all 8 archetypes.

Strictly modular so tools/blender/crew_workers.py calls into this module cleanly
without colliding with head/face/hair work.
"""

import math
import numpy as np
import bmesh
from mathutils import Vector


def g2b(gx, gy, gz):
    return Vector((float(gx), -float(gz), float(gy)))


def b2g(co):
    return np.array([float(co.x), float(co.z), -float(co.y)], dtype=np.float32)


def _smoothstep(edge0, edge1, x):
    if edge1 < edge0:
        t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    else:
        t = np.clip((x - edge0) / max(edge1 - edge0, 1e-6), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _dist_to_segment(pts, a, b):
    ab = b - a
    ab_len2 = float(np.dot(ab, ab)) + 1e-8
    t = np.clip(np.sum((pts - a[None, :]) * ab[None, :], axis=1) / ab_len2, 0.0, 1.0)
    proj = a[None, :] + t[:, None] * ab[None, :]
    return np.linalg.norm(pts - proj, axis=1), t


def rot_axis_weighted(pts, pivot, axis, angles):
    """Exact volume-preserving Rodrigues rotation of Nx3 points by per-vertex angles (radians)."""
    u = np.asarray(axis, dtype=np.float32)
    u = u / (float(np.linalg.norm(u)) + 1e-8)
    ang = np.asarray(angles, dtype=np.float32)
    c = np.cos(ang)[:, None]
    s = np.sin(ang)[:, None]
    d = pts - pivot[None, :]
    uxd = np.cross(u[None, :], d)
    udotd = np.sum(d * u[None, :], axis=1, keepdims=True)
    return pivot[None, :] + d * c + uxd * s + u[None, :] * (udotd * (1.0 - c))


def _rot_single(pt, pivot, axis, angle):
    return rot_axis_weighted(pt[None, :], pivot, axis, np.array([angle], dtype=np.float32))[0]


def _normalize(v):
    n = float(np.linalg.norm(v))
    return (v / n) if n > 1e-7 else np.array([0.0, 1.0, 0.0], dtype=np.float32)


# ---------------------------------------------------------------------------
# 1. Appendage Materials (Only 2 Ultra-Lean Keratin Nail Materials; Reuse Existing Leather/Metal!)
# ---------------------------------------------------------------------------
def build_appendage_materials(mats, make_pbr_mat, leather_norm=None, leather_orm=None):
    """
    Register one compact glossy translucent keratin fingernail PBR material (contrasting
    against matte 0.48 pore-textured skin, tinted per skin tone via COLOR_0 vertex shading)
    while reusing existing leather/metal mats to keep glTF primitive count & Draco GLB lean!
    """
    mats["fingernail_keratin"] = make_pbr_mat(
        "mat_fingernail_keratin",
        albedo_rgb=(0.74, 0.52, 0.46),
        roughness=0.22,
        specular=0.60,
        clearcoat=0.45,
        clearcoat_roughness=0.16,
    )


# ---------------------------------------------------------------------------
# 2. Rest-Space Anatomical Hand + Forearm Sculpting & 20-Joint Finger Rigging
# ---------------------------------------------------------------------------
def _hand_basis_from_joints(j, side_sign):
    tag = "l" if side_sign > 0 else "r"
    wr = j[f"joint-{tag}-hand"].copy()
    f2 = j[f"joint-{tag}-finger-2-1"].copy()
    f3 = j[f"joint-{tag}-finger-3-1"].copy()
    f5 = j[f"joint-{tag}-finger-5-1"].copy()
    palm_fwd = _normalize(f3 - wr)
    palm_rad = _normalize(f2 - f5)
    palm_rad = _normalize(palm_rad - float(np.dot(palm_rad, palm_fwd)) * palm_fwd)
    palm_nrm = _normalize(np.cross(palm_fwd, palm_rad) * side_sign)
    if palm_nrm[0] * side_sign > 0.0:
        palm_nrm = -palm_nrm
    dorsal_nrm = -palm_nrm
    return wr, palm_fwd, palm_rad, palm_nrm, dorsal_nrm


def _detect_nail_faces_and_finger_map(v, body_faces, j):
    """
    In MakeHuman rest pose, cleanly classify:
      - nail_face_set: indices into body_faces representing exact dorsal fingernail beds
      - finger_id_arr: per-vertex exact digit ownership (+1..+5 left, -1..-5 right)
      - hand_zone_tag: anatomical shading metadata (palm / dorsal / knuckle / tip)
    """
    n_verts = len(v)
    nrms = np.zeros((n_verts, 3), dtype=np.float32)
    for f in body_faces:
        p0, p1, p2 = v[f[0]], v[f[1]], v[f[2]]
        fn = np.cross(p1 - p0, p2 - p0)
        for vi in f:
            nrms[vi] += fn
    nrms /= np.maximum(np.linalg.norm(nrms, axis=1, keepdims=True), 1e-6)

    nail_face_set = set()
    finger_id_arr = np.zeros(n_verts, dtype=np.int8)
    hand_zone_tag = np.zeros(n_verts, dtype=np.int8)

    for side_sign in (+1.0, -1.0):
        tag = "l" if side_sign > 0 else "r"
        wr, palm_fwd, palm_rad, palm_nrm, dorsal_nrm = _hand_basis_from_joints(j, side_sign)
        el = j[f"joint-{tag}-elbow"]
        fa_u = _normalize(wr - el)

        chains = {}
        for fi in range(1, 6):
            chains[fi] = [j[f"joint-{tag}-finger-{fi}-{k}"].copy() for k in (1, 2, 3, 4)]

        d_wr = np.linalg.norm(v - wr[None, :], axis=1)
        proj_wr = np.sum((v - wr[None, :]) * fa_u[None, :], axis=1)
        cand_mask = (d_wr < 0.235) & (proj_wr > -0.025) & ((v[:, 0] * side_sign) > abs(float(el[0])) * 0.72)
        cand_vids = np.where(cand_mask)[0]
        if len(cand_vids) == 0:
            continue

        pts_c = v[cand_vids]
        best_d = np.full(len(cand_vids), 999.0, dtype=np.float32)
        best_fi = np.zeros(len(cand_vids), dtype=np.int8)

        for fi in range(1, 6):
            pts = chains[fi]
            tip_ext = pts[3] + _normalize(pts[3] - pts[2]) * 0.016
            seg_list = [(pts[0], pts[1]), (pts[1], pts[2]), (pts[2], tip_ext)]
            if fi == 1:
                base_ext = pts[0] - _normalize(pts[1] - pts[0]) * 0.008
                seg_list[0] = (base_ext, pts[1])
            for a, b in seg_list:
                d_s, _ = _dist_to_segment(pts_c, a, b)
                better = d_s < best_d
                best_d = np.where(better, d_s, best_d)
                best_fi = np.where(better, fi, best_fi)

        for idx_local, vi in enumerate(cand_vids):
            fi = int(best_fi[idx_local])
            lim = 0.022 if fi == 1 else 0.0165
            if best_d[idx_local] < lim:
                p0 = chains[fi][0]
                f_dir = _normalize(chains[fi][1] - p0)
                along_0 = float(np.dot(v[vi] - p0, f_dir))
                if along_0 > (-0.010 if fi == 1 else -0.008):
                    finger_id_arr[vi] = int(side_sign) * fi

            ndot_p = float(np.dot(nrms[vi], palm_nrm))
            if ndot_p > 0.35:
                hand_zone_tag[vi] = 1
            elif ndot_p < -0.35:
                hand_zone_tag[vi] = 2

            if ndot_p < -0.15:
                for kfi in range(2, 6):
                    for kj in (0, 1, 2):
                        if float(np.linalg.norm(v[vi] - chains[kfi][kj])) < 0.0135:
                            hand_zone_tag[vi] = 3
                            break
                if float(np.linalg.norm(v[vi] - chains[1][1])) < 0.015:
                    hand_zone_tag[vi] = 3

        for fi in range(1, 6):
            p2 = chains[fi][2]
            p3 = chains[fi][3]
            d_vec = p3 - p2
            d_len = float(np.linalg.norm(d_vec)) + 1e-6
            d_u = d_vec / d_len
            if fi == 1:
                nail_up = _normalize(dorsal_nrm * 0.58 + palm_rad * 0.81)
                nail_up = _normalize(nail_up - float(np.dot(nail_up, d_u)) * d_u)
                r_lat_lim = 0.0068
                proj_lo, proj_hi = d_len * 0.22, d_len * 0.96
            else:
                nail_up = _normalize(dorsal_nrm - float(np.dot(dorsal_nrm, d_u)) * d_u)
                r_lat_lim = 0.0046 if fi == 5 else 0.0056
                proj_lo, proj_hi = d_len * 0.28, d_len * 0.96
            nail_lat = _normalize(np.cross(d_u, nail_up))

            for f_idx, f in enumerate(body_faces):
                if abs(int(finger_id_arr[f[0]])) != fi or (int(finger_id_arr[f[0]]) * side_sign <= 0):
                    continue
                fc = v[f].mean(axis=0)
                rel = fc - p2
                pr = float(np.dot(rel, d_u))
                if pr < proj_lo or pr > proj_hi:
                    continue
                rad_v = rel - pr * d_u
                up_h = float(np.dot(rad_v, nail_up))
                lat_h = abs(float(np.dot(rad_v, nail_lat)))
                if up_h < 0.0022 or lat_h > r_lat_lim:
                    continue
                fn = nrms[f].mean(axis=0)
                fn_l = float(np.linalg.norm(fn)) + 1e-6
                if float(np.dot(fn / fn_l, nail_up)) > 0.56:
                    nail_face_set.add(f_idx)
                    for vi in f:
                        hand_zone_tag[vi] = 4

    return nail_face_set, finger_id_arr, hand_zone_tag


def sculpt_hand_and_forearm_anatomy(v, body_faces, j, feminine=False):
    """
    Sculpt real human musculoskeletal anatomy onto MakeHuman's rest-pose forearms,
    wrists, palms, dorsal extensor tendons, MCP/PIP/DIP knuckles, and fingertips BEFORE posing.
    """
    v_out = v.copy()
    n_verts = len(v_out)
    nrms = np.zeros((n_verts, 3), dtype=np.float32)
    for f in body_faces:
        p0, p1, p2 = v_out[f[0]], v_out[f[1]], v_out[f[2]]
        fn = np.cross(p1 - p0, p2 - p0)
        for vi in f:
            nrms[vi] += fn
    nrms /= np.maximum(np.linalg.norm(nrms, axis=1, keepdims=True), 1e-6)

    scale_m = 0.65 if feminine else 1.00

    for side_sign in (+1.0, -1.0):
        tag = "l" if side_sign > 0 else "r"
        el = j[f"joint-{tag}-elbow"]
        wr, palm_fwd, palm_rad, palm_nrm, dorsal_nrm = _hand_basis_from_joints(j, side_sign)

        fa_vec = wr - el
        fa_len = float(np.linalg.norm(fa_vec)) + 1e-6
        fa_u = fa_vec / fa_len
        fa_rad = _normalize(palm_rad - float(np.dot(palm_rad, fa_u)) * fa_u)
        fa_dor = _normalize(dorsal_nrm - float(np.dot(dorsal_nrm, fa_u)) * fa_u)

        # ---- A. Forearm musculoskeletal relief (brachioradialis, flexors, elliptical wrist, ulnar styloid) ----
        d_fa, t_fa = _dist_to_segment(v_out, el, wr)
        fa_mask = (d_fa < 0.088) & ((v_out[:, 0] * side_sign) > abs(float(el[0])) * 0.72)
        fa_vids = np.where(fa_mask)[0]
        for vi in fa_vids:
            p = v_out[vi]
            t = float(t_fa[vi])
            axis_pt = el + t * fa_vec
            rad_v = p - axis_pt
            r_rad = float(np.dot(rad_v, fa_rad))
            r_dor = float(np.dot(rad_v, fa_dor))

            # 1. Brachioradialis muscle swell near elbow tapering cleanly toward wrist
            brachio_env = math.exp(-(((t - 0.22) / 0.19) ** 2))
            rad_pos = max(0.0, r_rad / (abs(r_rad) + 0.015))
            dor_pos = max(0.0, (r_dor + 0.012) / (abs(r_dor) + 0.025))
            v_out[vi] += fa_rad * (0.0046 * scale_m * brachio_env * rad_pos)
            v_out[vi] += fa_dor * (0.0026 * scale_m * brachio_env * dor_pos)

            # 2. Flexor carpi muscle belly on upper-mid volar-ulnar forearm
            flex_env = math.exp(-(((t - 0.28) / 0.20) ** 2))
            volar_pos = max(0.0, -r_dor / (abs(r_dor) + 0.015))
            ulnar_pos = max(0.0, -r_rad / (abs(r_rad) + 0.015))
            v_out[vi] -= fa_dor * (0.0032 * scale_m * flex_env * volar_pos)
            v_out[vi] -= fa_rad * (0.0024 * scale_m * flex_env * ulnar_pos)

            # 3. Elliptical anatomical wrist cross-section (width > thickness, NOT a circular pipe!)
            if t > 0.70:
                wr_env = float(_smoothstep(0.70, 0.96, t))
                v_out[vi] -= fa_dor * (r_dor * 0.12 * wr_env)
                v_out[vi] += fa_rad * (r_rad * 0.06 * wr_env)

            # 4. Crisp ulnar styloid bone prominence on dorsal-ulnar wrist
            ulnar_t = math.exp(-(((t - 0.94) / 0.055) ** 2))
            if ulnar_t > 0.05 and r_rad < -0.008 and r_dor > 0.002:
                ub = ulnar_t * min(1.0, (-r_rad - 0.008) / 0.018) * min(1.0, r_dor / 0.015)
                v_out[vi] += (fa_dor * 0.65 - fa_rad * 0.76) * (0.0028 * ub)

            # 5. Anterior wrist flexor tendon hollow
            if t > 0.80 and r_dor < -0.010 and abs(r_rad) < 0.012:
                hl = math.exp(-(((t - 0.91) / 0.08) ** 2)) * (1.0 - abs(r_rad) / 0.012)
                v_out[vi] += fa_dor * (0.0013 * hl)

            # 6. Olecranon posterior elbow tip + inner cubital fossa crease
            if t < 0.14:
                el_env = math.exp(-((t / 0.08) ** 2))
                if r_dor > 0.015 and abs(r_rad) < 0.022:
                    v_out[vi] += fa_dor * (0.0024 * scale_m * el_env * (1.0 - abs(r_rad) / 0.022))
                elif r_dor < -0.015 and abs(r_rad) < 0.020:
                    v_out[vi] += fa_dor * (0.0020 * el_env * (1.0 - abs(r_rad) / 0.020))

        # ---- B. Palm Pads, Dorsal Extensor Tendons & MCP/PIP/DIP Knuckle Relief ----
        f_mcp = [j[f"joint-{tag}-finger-{fi}-1"] for fi in range(1, 6)]
        f_pip = [j[f"joint-{tag}-finger-{fi}-2"] for fi in range(1, 6)]
        f_dip = [j[f"joint-{tag}-finger-{fi}-3"] for fi in range(1, 6)]

        palm_ctr = wr + palm_fwd * 0.044
        thenar_ctr = wr + palm_fwd * 0.032 + palm_rad * 0.026 + palm_nrm * 0.010
        hypothenar_ctr = wr + palm_fwd * 0.036 - palm_rad * 0.028 + palm_nrm * 0.008

        d_h = np.linalg.norm(v_out - palm_ctr[None, :], axis=1)
        h_vids = np.where((d_h < 0.165) & ((v_out[:, 0] * side_sign) > abs(float(el[0])) * 0.72))[0]

        for vi in h_vids:
            p = v_out[vi]
            n = nrms[vi]
            nd_dor = float(np.dot(n, dorsal_nrm))
            nd_pal = -nd_dor

            if nd_pal > 0.25:
                d_th = float(np.linalg.norm(p - thenar_ctr))
                if d_th < 0.038:
                    v_out[vi] += palm_nrm * (0.0024 * scale_m * math.exp(-((d_th / 0.022) ** 2)) * nd_pal)
                d_hy = float(np.linalg.norm(p - hypothenar_ctr))
                if d_hy < 0.036:
                    v_out[vi] += palm_nrm * (0.0020 * scale_m * math.exp(-((d_hy / 0.020) ** 2)) * nd_pal)
                d_pc = float(np.linalg.norm(p - (palm_ctr + palm_nrm * 0.010)))
                if d_pc < 0.028:
                    v_out[vi] -= palm_nrm * (0.0016 * math.exp(-((d_pc / 0.018) ** 2)) * nd_pal)

            if nd_dor > 0.25:
                for k_i in range(1, 5):
                    kn = f_mcp[k_i]
                    t_start = wr + palm_fwd * 0.012 + (kn - wr - palm_fwd * float(np.dot(kn - wr, palm_fwd))) * 0.35
                    d_seg, t_s = _dist_to_segment(p[None, :], t_start, kn)
                    ds = float(d_seg[0])
                    ts = float(t_s[0])
                    if ds < 0.010 and 0.08 < ts < 0.96:
                        tendon_w = math.exp(-((ds / 0.0044) ** 2)) * math.sin(ts * math.pi)
                        v_out[vi] += dorsal_nrm * (0.0014 * scale_m * tendon_w * nd_dor)
                    d_kn = float(np.linalg.norm(p - kn))
                    if d_kn < 0.015:
                        kw = math.exp(-((d_kn / 0.0085) ** 2))
                        v_out[vi] += dorsal_nrm * (0.0019 * scale_m * kw * nd_dor)

            for k_i in range(1, 5):
                for j_pt, amp in ((f_pip[k_i], 0.00095), (f_dip[k_i], 0.00060)):
                    dj = float(np.linalg.norm(p - j_pt))
                    if dj < 0.012:
                        jw = math.exp(-((dj / 0.0055) ** 2))
                        v_out[vi] += n * (amp * scale_m * jw)

    return v_out


def pose_anatomical_hands_rest_space(v, j, finger_id_arr, seated=False, feminine=False, char_name=""):
    """
    Articulate all 10 fingers independently around their EXACT MakeHuman MCP, PIP, DIP
    and thumb CMC/MCP/IP joints in rest pose with natural finger grouping & progressive curl!
    """
    v_out = v.copy()

    # Format: (thumb: (cmc_opp, cmc_add, mcp, ip), fingers 2..5: [(adduct, mcp, pip, dip), ...])
    # Strong clean adduction closes MakeHuman's wide A-pose V-gaps WITHOUT squashing finger width!
    def get_hand_pose(side_sign):
        is_left = side_sign > 0
        if seated:
            if char_name == "investor_exec_f":
                if is_left:
                    return (
                        (24.0, 14.0, 10.0, 8.0),
                        [(-6.5, 7.0, 14.0, 8.0), (-0.5, 10.0, 17.0, 10.0), (6.0, 13.0, 21.0, 12.0), (12.0, 17.0, 25.0, 14.0)],
                    )
                else:
                    return (
                        (28.0, 16.0, 14.0, 10.0),
                        [(-7.0, 11.0, 18.0, 10.0), (-0.5, 14.0, 22.0, 12.0), (6.5, 18.0, 27.0, 14.0), (12.5, 22.0, 31.0, 16.0)],
                    )
            elif char_name == "investor_exec_m2":
                if is_left:
                    return (
                        (22.0, 14.0, 11.0, 9.0),
                        [(-6.5, 8.0, 15.0, 9.0), (-0.5, 11.0, 19.0, 11.0), (6.0, 15.0, 24.0, 13.0), (12.0, 19.0, 28.0, 15.0)],
                    )
                else:
                    return (
                        (28.0, 18.0, 16.0, 12.0),
                        [(-7.5, 13.0, 22.0, 12.0), (-0.5, 17.0, 27.0, 14.0), (6.5, 21.0, 32.0, 16.0), (13.0, 26.0, 36.0, 18.0)],
                    )
            else:
                # investor_exec_m (center veteran): calm graceful low tabletop arches
                if is_left:
                    return (
                        (24.0, 15.0, 12.0, 9.0),
                        [(-8.0, 9.0, 16.0, 9.0), (-0.5, 12.0, 20.0, 11.0), (6.5, 16.0, 25.0, 13.0), (13.0, 20.0, 30.0, 15.0)],
                    )
                else:
                    return (
                        (26.0, 16.0, 14.0, 10.0),
                        [(-8.0, 11.0, 19.0, 10.0), (-0.5, 14.0, 23.0, 12.0), (6.5, 18.0, 28.0, 14.0), (13.5, 23.0, 33.0, 16.0)],
                    )
        else:
            if char_name == "worker_packer":
                if is_left:
                    return (
                        (32.0, 18.0, 16.0, 14.0),
                        [(-7.0, 22.0, 28.0, 14.0), (-0.5, 26.0, 34.0, 16.0), (6.5, 32.0, 40.0, 18.0), (12.5, 38.0, 46.0, 20.0)],
                    )
                else:
                    return (
                        (28.0, 16.0, 15.0, 12.0),
                        [(-7.5, 18.0, 26.0, 14.0), (-0.5, 24.0, 33.0, 17.0), (7.0, 31.0, 40.0, 20.0), (13.0, 38.0, 46.0, 23.0)],
                    )
            elif char_name == "worker_mechanic":
                if is_left:
                    return (
                        (30.0, 18.0, 16.0, 14.0),
                        [(-8.0, 20.0, 28.0, 15.0), (-0.5, 26.0, 35.0, 18.0), (7.5, 33.0, 42.0, 21.0), (13.5, 40.0, 48.0, 24.0)],
                    )
                else:
                    return (
                        (34.0, 20.0, 18.0, 15.0),
                        [(-8.0, 24.0, 32.0, 17.0), (-0.5, 30.0, 39.0, 20.0), (7.5, 36.0, 45.0, 22.0), (13.5, 42.0, 50.0, 25.0)],
                    )
            else:
                asym = 0.0 if is_left else 4.0
                return (
                    (28.0 + asym * 0.5, 16.0, 15.0, 12.0),
                    [
                        (-7.5, 17.0 + asym, 24.0 + asym, 13.0),
                        (-0.5, 23.0 + asym, 31.0 + asym, 16.0),
                        ( 7.0, 30.0 + asym, 38.0 + asym, 19.0),
                        (13.0, 37.0 + asym, 44.0 + asym, 22.0),
                    ],
                )

    for side_sign in (+1.0, -1.0):
        tag = "l" if side_sign > 0 else "r"
        wr, palm_fwd, palm_rad, palm_nrm, dorsal_nrm = _hand_basis_from_joints(j, side_sign)
        thumb_pose, fingers_pose = get_hand_pose(side_sign)

        for fi_idx, fi in enumerate((2, 3, 4, 5)):
            adduct_deg, mcp_deg, pip_deg, dip_deg = fingers_pose[fi_idx]
            p_mcp = j[f"joint-{tag}-finger-{fi}-1"].copy()
            p_pip = j[f"joint-{tag}-finger-{fi}-2"].copy()
            p_dip = j[f"joint-{tag}-finger-{fi}-3"].copy()
            p_tip = j[f"joint-{tag}-finger-{fi}-4"].copy()

            f_mask = (finger_id_arr == int(side_sign) * fi)
            f_vids = np.where(f_mask)[0]
            if len(f_vids) == 0:
                continue

            pts_f = v_out[f_vids]
            f_dir = _normalize(p_pip - p_mcp)
            test_add = np.cross(palm_nrm, f_dir)
            add_axis = palm_nrm if float(np.dot(test_add, palm_rad)) >= 0.0 else -palm_nrm
            proj_mcp = np.sum((pts_f - p_mcp[None, :]) * f_dir[None, :], axis=1)
            w_mcp = _smoothstep(-0.008, 0.012, proj_mcp)

            if abs(adduct_deg) > 0.1:
                ang_add = math.radians(adduct_deg)
                pts_f = rot_axis_weighted(pts_f, p_mcp, add_axis, w_mcp * ang_add)
                p_pip = _rot_single(p_pip, p_mcp, add_axis, ang_add)
                p_dip = _rot_single(p_dip, p_mcp, add_axis, ang_add)
                p_tip = _rot_single(p_tip, p_mcp, add_axis, ang_add)
                f_dir = _normalize(p_pip - p_mcp)

            flex_ax = _normalize(np.cross(f_dir, palm_nrm))
            if float(np.dot(np.cross(flex_ax, f_dir), palm_nrm)) < 0.0:
                flex_ax = -flex_ax

            ang_mcp = math.radians(mcp_deg)
            proj_mcp = np.sum((pts_f - p_mcp[None, :]) * f_dir[None, :], axis=1)
            w_mcp = _smoothstep(-0.007, 0.012, proj_mcp)
            pts_f = rot_axis_weighted(pts_f, p_mcp, flex_ax, w_mcp * ang_mcp)
            p_pip = _rot_single(p_pip, p_mcp, flex_ax, ang_mcp)
            p_dip = _rot_single(p_dip, p_mcp, flex_ax, ang_mcp)
            p_tip = _rot_single(p_tip, p_mcp, flex_ax, ang_mcp)

            mid_dir = _normalize(p_dip - p_pip)
            proj_pip = np.sum((pts_f - p_pip[None, :]) * mid_dir[None, :], axis=1)
            w_pip = _smoothstep(-0.006, 0.009, proj_pip)
            ang_pip = math.radians(pip_deg)
            pts_f = rot_axis_weighted(pts_f, p_pip, flex_ax, w_pip * ang_pip)
            p_dip = _rot_single(p_dip, p_pip, flex_ax, ang_pip)
            p_tip = _rot_single(p_tip, p_pip, flex_ax, ang_pip)

            dist_dir = _normalize(p_tip - p_dip)
            proj_dip = np.sum((pts_f - p_dip[None, :]) * dist_dir[None, :], axis=1)
            w_dip = _smoothstep(-0.005, 0.007, proj_dip)
            ang_dip = math.radians(dip_deg)
            pts_f = rot_axis_weighted(pts_f, p_dip, flex_ax, w_dip * ang_dip)

            v_out[f_vids] = pts_f

        # Thumb CMC opposition + adduction + MCP + IP
        cmc_opp_deg, cmc_add_deg, t_mcp_deg, t_ip_deg = thumb_pose
        t1 = j[f"joint-{tag}-finger-1-1"].copy()
        t2 = j[f"joint-{tag}-finger-1-2"].copy()
        t3 = j[f"joint-{tag}-finger-1-3"].copy()
        t4 = j[f"joint-{tag}-finger-1-4"].copy()

        t_mask = (finger_id_arr == int(side_sign) * 1)
        t_vids = np.where(t_mask)[0]
        if len(t_vids) > 0:
            pts_t = v_out[t_vids]
            t_dir = _normalize(t2 - t1)
            proj_t1 = np.sum((pts_t - t1[None, :]) * t_dir[None, :], axis=1)
            w_t1 = _smoothstep(-0.012, 0.016, proj_t1)

            opp_ax = _normalize(np.cross(t_dir, palm_nrm))
            if float(np.dot(np.cross(opp_ax, t_dir), palm_nrm)) < 0.0:
                opp_ax = -opp_ax
            ang_opp = math.radians(cmc_opp_deg)
            pts_t = rot_axis_weighted(pts_t, t1, opp_ax, w_t1 * ang_opp)
            t2 = _rot_single(t2, t1, opp_ax, ang_opp)
            t3 = _rot_single(t3, t1, opp_ax, ang_opp)
            t4 = _rot_single(t4, t1, opp_ax, ang_opp)

            t_dir = _normalize(t2 - t1)
            t_add_ax = _normalize(np.cross(t_dir, -palm_rad))
            if float(np.dot(np.cross(t_add_ax, t_dir), -palm_rad)) < 0.0:
                t_add_ax = -t_add_ax
            ang_tadd = math.radians(cmc_add_deg)
            pts_t = rot_axis_weighted(pts_t, t1, t_add_ax, w_t1 * ang_tadd)
            t2 = _rot_single(t2, t1, t_add_ax, ang_tadd)
            t3 = _rot_single(t3, t1, t_add_ax, ang_tadd)
            t4 = _rot_single(t4, t1, t_add_ax, ang_tadd)

            t_dir2 = _normalize(t3 - t2)
            t_inward = _normalize(palm_nrm * 0.60 - palm_rad * 0.80)
            t_flex_ax = _normalize(np.cross(t_dir2, t_inward))
            if float(np.dot(np.cross(t_flex_ax, t_dir2), t_inward)) < 0.0:
                t_flex_ax = -t_flex_ax
            proj_t2 = np.sum((pts_t - t2[None, :]) * t_dir2[None, :], axis=1)
            w_t2 = _smoothstep(-0.008, 0.012, proj_t2)
            ang_tmcp = math.radians(t_mcp_deg)
            pts_t = rot_axis_weighted(pts_t, t2, t_flex_ax, w_t2 * ang_tmcp)
            t3 = _rot_single(t3, t2, t_flex_ax, ang_tmcp)
            t4 = _rot_single(t4, t2, t_flex_ax, ang_tmcp)

            t_dir3 = _normalize(t4 - t3)
            proj_t3 = np.sum((pts_t - t3[None, :]) * t_dir3[None, :], axis=1)
            w_t3 = _smoothstep(-0.006, 0.009, proj_t3)
            ang_tip = math.radians(t_ip_deg)
            pts_t = rot_axis_weighted(pts_t, t3, t_flex_ax, w_t3 * ang_tip)

            v_out[t_vids] = pts_t

    return v_out


# ---------------------------------------------------------------------------
# 3. Volume-Preserving Full-Body Limb Posing (Arms, Wrists, Contrapposto Legs)
# ---------------------------------------------------------------------------
def pose_human_body_anatomical(verts_m, groups, compute_joints_fn, seated=False, feminine=False, char_name=""):
    """
    Volume-preserving anatomical posing for all 8 Epiphany humans:
      1. Sculpt musculoskeletal hand & forearm anatomy in rest space.
      2. Detect exact MakeHuman fingernail beds & per-finger vertex ownership.
      3. Articulate all 10 individual fingers (MCP/PIP/DIP + thumb CMC opposition).
      4. Volume-preserving spherical shoulder/elbow/forearm pronation & wrist posture
         with guaranteed coffee-mug clearance in the Detroit Boardroom!
      5. Natural asymmetric contrapposto standing leg stance OR ergonomic seated posture.
    """
    v = verts_m.copy()
    body_faces = groups["body"]
    j = compute_joints_fn(v, groups)

    nail_face_set, finger_id_arr, hand_zone_tag = _detect_nail_faces_and_finger_map(v, body_faces, j)
    v = sculpt_hand_and_forearm_anatomy(v, body_faces, j, feminine=feminine)
    v = pose_anatomical_hands_rest_space(v, j, finger_id_arr, seated=seated, feminine=feminine, char_name=char_name)

    j = compute_joints_fn(v, groups)
    v_orig = v.copy()

    l_sh, r_sh = j["joint-l-shoulder"].copy(), j["joint-r-shoulder"].copy()
    l_el, r_el = j["joint-l-elbow"].copy(), j["joint-r-elbow"].copy()
    l_ha, r_ha = j["joint-l-hand"].copy(), j["joint-r-hand"].copy()
    l_hip, r_hip = j["joint-l-upper-leg"].copy(), j["joint-r-upper-leg"].copy()
    l_kn, r_kn = j["joint-l-knee"].copy(), j["joint-r-knee"].copy()
    l_an, r_an = j["joint-l-ankle"].copy(), j["joint-r-ankle"].copy()
    pelvis = j["joint-pelvis"].copy()

    arm_side_tag = np.zeros(len(v), dtype=np.int8)
    fa_side_tag = np.zeros(len(v), dtype=np.int8)

    X_AX = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    Y_AX = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    Z_AX = np.array([0.0, 0.0, 1.0], dtype=np.float32)

    # Archetype-specific asymmetric arm posing (keeps ALL executive hands >= 6cm clear of boardroom mugs!)
    def _arm_asym(side_sign):
        is_l = side_sign > 0
        if seated:
            if char_name == "investor_exec_f":
                # Mug is on her RIGHT (-0.23m) -> angle right forearm slightly more inward (22 deg)
                return (31.0 if is_l else 32.0, -20.0 if is_l else -19.5, -53.5 if is_l else -55.0, 13.5 if is_l else 22.0, 0.14 if is_l else 0.22)
            elif char_name == "investor_exec_m2":
                # Mug is on his LEFT (+0.23m) -> angle left forearm inward (25 deg) beside notepad!
                return (34.5 if is_l else 34.0, -18.5 if is_l else -17.5, -55.5 if is_l else -56.5, 25.0 if is_l else 15.0, 0.14 if is_l else 0.24)
            else:
                # investor_exec_m (center): mug is on his LEFT (+0.23m) -> angle left forearm inward (27 deg) beside yellow pad!
                return (35.0 if is_l else 33.5, -18.0 if is_l else -18.5, -55.5 if is_l else -55.0, 27.0 if is_l else 13.0, 0.16 if is_l else 0.20)
        else:
            if char_name == "worker_mechanic":
                return (37.5 if is_l else 36.5, 4.5 if is_l else 3.0, 13.0 if is_l else 16.0, 0.0, 0.0)
            elif char_name == "worker_carpenter":
                return (37.0 if is_l else 38.0, 3.5 if is_l else 5.0, 15.0 if is_l else 12.0, 0.0, 0.0)
            else:
                return (37.5 if is_l else 37.0, 4.0 if is_l else 4.5, 14.0 if is_l else 15.5, 0.0, 0.0)

    for side_sign, sh, el, ha in ((+1.0, l_sh, l_el, l_ha), (-1.0, r_sh, r_el, r_ha)):
        tag = "l" if side_sign > 0 else "r"
        sh_add_deg, sh_pitch_deg, fa_pitch_deg, fa_yaw_deg, palm_inward_tilt = _arm_asym(side_sign)

        ha_tip = ha + (ha - el) * 1.25
        d_up, t_up = _dist_to_segment(v, sh, el)
        d_fa, t_fa = _dist_to_segment(v, el, ha_tip)
        in_up = (d_up < 0.118) & ((v[:, 0] * side_sign) > abs(float(sh[0])) * 0.72) & (v[:, 1] > float(pelvis[1]) + 0.04)
        in_fa = (d_fa < 0.132) & ((v[:, 0] * side_sign) > abs(float(sh[0])) * 0.92)
        in_arm_cap = in_up | in_fa

        arm_u = _normalize(el - sh)
        proj_sh = np.sum((v - sh[None, :]) * arm_u[None, :], axis=1)
        w_arm = np.where(in_fa, 1.0, _smoothstep(-0.036, 0.096, proj_sh) * in_up.astype(np.float32))

        arm_side_tag[in_arm_cap & ((proj_sh > -0.005) | in_fa)] = int(side_sign)
        fa_side_tag[in_fa & (d_fa <= d_up + 0.015) & (t_fa > 0.03)] = int(side_sign)

        p_f2 = j[f"joint-{tag}-finger-2-1"].copy()
        p_f3 = j[f"joint-{tag}-finger-3-1"].copy()
        p_f5 = j[f"joint-{tag}-finger-5-1"].copy()

        ang_z = -side_sign * math.radians(sh_add_deg)
        ang_x = math.radians(sh_pitch_deg)
        v = rot_axis_weighted(v, sh, Z_AX, w_arm * ang_z)
        v = rot_axis_weighted(v, sh, X_AX, w_arm * ang_x)

        def _xf_sh(pt):
            return _rot_single(_rot_single(pt, sh, Z_AX, ang_z), sh, X_AX, ang_x)

        el_new = _xf_sh(el)
        ha_new = _xf_sh(ha)
        p_f2, p_f3, p_f5 = _xf_sh(p_f2), _xf_sh(p_f3), _xf_sh(p_f5)

        fa_u = _normalize(ha_new - el_new)
        proj_el = np.sum((v - el_new[None, :]) * fa_u[None, :], axis=1)
        w_fa = _smoothstep(-0.028, 0.048, proj_el) * (arm_side_tag == int(side_sign)).astype(np.float32)

        ang_el_x = math.radians(fa_pitch_deg)
        v = rot_axis_weighted(v, el_new, X_AX, w_fa * ang_el_x)
        ha_post = _rot_single(ha_new, el_new, X_AX, ang_el_x)
        p_f2 = _rot_single(p_f2, el_new, X_AX, ang_el_x)
        p_f3 = _rot_single(p_f3, el_new, X_AX, ang_el_x)
        p_f5 = _rot_single(p_f5, el_new, X_AX, ang_el_x)

        if seated and abs(fa_yaw_deg) > 0.1:
            ang_el_y = -side_sign * math.radians(fa_yaw_deg)
            v = rot_axis_weighted(v, el_new, Y_AX, w_fa * ang_el_y)
            ha_post = _rot_single(ha_post, el_new, Y_AX, ang_el_y)
            p_f2 = _rot_single(p_f2, el_new, Y_AX, ang_el_y)
            p_f3 = _rot_single(p_f3, el_new, Y_AX, ang_el_y)
            p_f5 = _rot_single(p_f5, el_new, Y_AX, ang_el_y)

        fa_axis = _normalize(ha_post - el_new)
        fa_len = float(np.linalg.norm(ha_post - el_new)) + 1e-6
        proj_fa = np.sum((v - el_new[None, :]) * fa_axis[None, :], axis=1)
        w_pron = _smoothstep(fa_len * 0.18, fa_len * 0.94, proj_fa) * (fa_side_tag == int(side_sign)).astype(np.float32)

        pf_cur = _normalize(p_f3 - ha_post)
        pr_cur = _normalize(p_f2 - p_f5)
        pn_cur = _normalize(np.cross(pf_cur, pr_cur) * side_sign)
        if float(np.dot(pn_cur, np.array([-side_sign, -0.35, 0.0], dtype=np.float32))) < 0.0:
            pn_cur = -pn_cur

        if seated:
            pn_tgt = _normalize(np.array([-side_sign * palm_inward_tilt, -1.0, 0.0], dtype=np.float32))
        else:
            pn_tgt = _normalize(np.array([-side_sign * 0.92, 0.0, -0.39], dtype=np.float32))

        n1 = _normalize(pn_cur - float(np.dot(pn_cur, fa_axis)) * fa_axis)
        n2 = _normalize(pn_tgt - float(np.dot(pn_tgt, fa_axis)) * fa_axis)
        cos_a = max(-1.0, min(1.0, float(np.dot(n1, n2))))
        sin_a = float(np.dot(fa_axis, np.cross(n1, n2)))
        pron_ang = max(math.radians(-95.0), min(math.radians(95.0), math.atan2(sin_a, cos_a)))

        v = rot_axis_weighted(v, ha_post, fa_axis, w_pron * pron_ang)

        proj_wr = np.sum((v - ha_post[None, :]) * fa_axis[None, :], axis=1)
        is_hand_side = (fa_side_tag == int(side_sign)).astype(np.float32)
        if seated:
            # Gentle dorsal wrist extension so back of hand & fingers glide gracefully forward along the table!
            fa_slope = math.asin(max(-0.95, min(0.95, float(fa_axis[1]))))
            wr_ext = fa_slope + math.radians(6.5)
            w_wr = _smoothstep(-0.020, 0.028, proj_wr) * is_hand_side
            v = rot_axis_weighted(v, ha_post, X_AX, w_wr * wr_ext)
            wr_yaw = -side_sign * math.radians(6.5 if side_sign > 0 else 8.5)
            v = rot_axis_weighted(v, ha_post, Y_AX, w_wr * wr_yaw)

    # ---- Step 5: Natural Asymmetric Contrapposto Standing Legs OR Ergonomic Seated Legs ----
    foot_yaw_map = {+1: 0.12, -1: -0.12}
    if not seated:
        contrapposto_presets = {
            "worker_machinist":       (+1.0, 5.5, 12.0, 4.8, 2.2),
            "worker_machinist_young": (-1.0, 6.0, 12.5, 5.2, 2.2),
            "worker_mechanic":        (+1.0, 6.5, 13.5, 5.2, 2.5),
            "worker_carpenter":       (-1.0, 5.0, 11.0, 4.5, 2.0),
            "worker_packer":          (+1.0, 5.5, 11.5, 4.8, 2.2),
        }
        unload_side, load_yaw_deg, unload_yaw_deg, unload_hip_deg, unload_knee_deg = contrapposto_presets.get(
            char_name, (+1.0, 5.5, 11.5, 4.5, 2.0)
        )

        for side_sign, hip, kn, an in ((+1.0, l_hip, l_kn, l_an), (-1.0, r_hip, r_kn, r_an)):
            is_unloaded = (side_sign * unload_side) > 0
            is_leg = (arm_side_tag == 0) & ((v_orig[:, 0] * side_sign) > 0.002) & (v_orig[:, 1] < float(hip[1]) + 0.035)
            w_leg = _smoothstep(float(hip[1]) + 0.025, float(hip[1]) - 0.105, v_orig[:, 1]) * is_leg.astype(np.float32)

            ang_in = -side_sign * math.radians(3.4 if is_unloaded else 4.2)
            v = rot_axis_weighted(v, hip, Z_AX, w_leg * ang_in)
            kn_new = _rot_single(kn, hip, Z_AX, ang_in)
            an_new = _rot_single(an, hip, Z_AX, ang_in)

            turn_deg = unload_yaw_deg if is_unloaded else load_yaw_deg
            ang_turn = side_sign * math.radians(turn_deg)
            v = rot_axis_weighted(v, hip, Y_AX, w_leg * ang_turn * 0.55)
            kn_new = _rot_single(kn_new, hip, Y_AX, ang_turn * 0.55)
            an_new = _rot_single(an_new, hip, Y_AX, ang_turn * 0.55)
            foot_yaw_map[int(side_sign)] = side_sign * math.radians(turn_deg)

            if is_unloaded:
                hip_f = math.radians(-unload_hip_deg)
                v = rot_axis_weighted(v, hip, X_AX, w_leg * hip_f)
                kn_new = _rot_single(kn_new, hip, X_AX, hip_f)
                an_new = _rot_single(an_new, hip, X_AX, hip_f)

                w_knee = _smoothstep(float(kn[1]) + 0.055, float(kn[1]) - 0.055, v_orig[:, 1]) * is_leg.astype(np.float32)
                kn_b = math.radians(unload_hip_deg + unload_knee_deg)
                v = rot_axis_weighted(v, kn_new, X_AX, w_knee * kn_b)
                an_new = _rot_single(an_new, kn_new, X_AX, kn_b)

                w_foot = _smoothstep(float(an_new[1]) + 0.025, float(an_new[1]) - 0.015, v[:, 1]) * is_leg.astype(np.float32)
                v = rot_axis_weighted(v, an_new, Z_AX, w_foot * (-ang_in))
                v = rot_axis_weighted(v, an_new, X_AX, w_foot * (-unload_knee_deg * math.pi / 180.0))
            else:
                hip_f = math.radians(-1.2)
                v = rot_axis_weighted(v, hip, X_AX, w_leg * hip_f)
                kn_new = _rot_single(kn_new, hip, X_AX, hip_f)
                an_new = _rot_single(an_new, hip, X_AX, hip_f)

                w_knee = _smoothstep(float(kn[1]) + 0.050, float(kn[1]) - 0.050, v_orig[:, 1]) * is_leg.astype(np.float32)
                kn_b = math.radians(1.8)
                v = rot_axis_weighted(v, kn_new, X_AX, w_knee * kn_b)
                an_new = _rot_single(an_new, kn_new, X_AX, kn_b)

                w_foot = _smoothstep(float(an_new[1]) + 0.025, float(an_new[1]) - 0.015, v[:, 1]) * is_leg.astype(np.float32)
                v = rot_axis_weighted(v, an_new, Z_AX, w_foot * (-ang_in))
                v = rot_axis_weighted(v, an_new, X_AX, w_foot * math.radians(-0.6))
    else:
        foot_yaw_map = {+1: math.radians(6.0), -1: math.radians(-8.0)}
        for side_sign, hip, kn in ((+1.0, l_hip, l_kn), (-1.0, r_hip, r_kn)):
            is_leg = (arm_side_tag == 0) & ((v_orig[:, 0] * side_sign) > 0.002) & (v_orig[:, 1] < float(hip[1]) + 0.05)
            w_thigh = _smoothstep(float(hip[1]) + 0.04, float(hip[1]) - 0.09, v_orig[:, 1]) * is_leg.astype(np.float32)
            v = rot_axis_weighted(v, hip, Z_AX, w_thigh * (-side_sign * math.radians(3.5)))
            v = rot_axis_weighted(v, hip, X_AX, w_thigh * math.radians(-86.0))

            kn_new = _rot_single(_rot_single(kn, hip, Z_AX, -side_sign * math.radians(3.5)), hip, X_AX, math.radians(-86.0))
            w_calf = _smoothstep(float(kn[1]) + 0.045, float(kn[1]) - 0.045, v_orig[:, 1]) * is_leg.astype(np.float32)
            v = rot_axis_weighted(v, kn_new, X_AX, w_calf * math.radians(+86.0))

    body_ids = list({vi for f in groups["body"] for vi in f})
    min_y = float(v[body_ids, 1].min())
    v[:, 1] += (0.022 - min_y)

    j_posed = compute_joints_fn(v, groups)
    if seated:
        hip_y = float(j_posed["joint-pelvis"][1])
        el_y_avg = 0.5 * float(j_posed["joint-l-elbow"][1] + j_posed["joint-r-elbow"][1])
        if feminine:
            w_upper = _smoothstep(hip_y - 0.14, hip_y + 0.04, v[:, 1])
            v[:, 1] += 0.036 * w_upper
            j_posed = compute_joints_fn(v, groups)
        elif el_y_avg > 0.812:
            chair_drop = min(0.042, el_y_avg - 0.804)
            w_upper = _smoothstep(hip_y - 0.18, hip_y + 0.02, v[:, 1])
            v[:, 1] -= chair_drop * w_upper
            j_posed = compute_joints_fn(v, groups)
        pel_z = float(j_posed["joint-pelvis"][2])
        v[:, 2] -= (pel_z - 0.01)
        j_posed = compute_joints_fn(v, groups)

        target_wrist_y = 0.754
        target_tip_y = 0.7515
        for side_sign, el_k, ha_k in ((+1.0, "joint-l-elbow", "joint-l-hand"), (-1.0, "joint-r-elbow", "joint-r-hand")):
            for _it in range(6):
                j_cur = compute_joints_fn(v, groups)
                el_p = j_cur[el_k].copy()
                ha_p = j_cur[ha_k].copy()
                fa_vec = ha_p - el_p
                fa_u = _normalize(fa_vec)
                proj_e = np.sum((v - el_p[None, :]) * fa_u[None, :], axis=1)
                proj_h = np.sum((v - ha_p[None, :]) * fa_u[None, :], axis=1)
                wrist_mask = (fa_side_tag == int(side_sign)) & (proj_h > -0.038) & (proj_h < 0.028)
                if not np.any(wrist_mask):
                    break
                cur_wr_y = float(v[wrist_mask, 1].min())
                dy_err = target_wrist_y - cur_wr_y
                if abs(dy_err) < 0.0012:
                    break
                fa_horiz = max(0.12, float(math.hypot(fa_vec[0], fa_vec[2])))
                delta_x = max(math.radians(-22.0), min(math.radians(22.0), -math.atan2(dy_err, fa_horiz)))
                is_fa_region = (fa_side_tag == int(side_sign)) | ((arm_side_tag == int(side_sign)) & (v[:, 1] < float(el_p[1]) + 0.065))
                w_adj = _smoothstep(-0.032, 0.048, proj_e) * is_fa_region.astype(np.float32)
                v = rot_axis_weighted(v, el_p, X_AX, w_adj * delta_x)

            for _it2 in range(6):
                j_cur = compute_joints_fn(v, groups)
                el_p = j_cur[el_k].copy()
                ha_p = j_cur[ha_k].copy()
                fa_u = _normalize(ha_p - el_p)
                proj_h = np.sum((v - ha_p[None, :]) * fa_u[None, :], axis=1)
                tip_mask = (fa_side_tag == int(side_sign)) & (proj_h > 0.060)
                if not np.any(tip_mask):
                    break
                cur_tip_y = float(v[tip_mask, 1].min())
                dy_tip = target_tip_y - cur_tip_y
                if abs(dy_tip) < 0.0012:
                    break
                w_wr = _smoothstep(-0.020, 0.025, proj_h) * (fa_side_tag == int(side_sign)).astype(np.float32)
                delta_wr = max(math.radians(-20.0), min(math.radians(20.0), -math.atan2(dy_tip, 0.120)))
                v = rot_axis_weighted(v, ha_p, X_AX, w_wr * delta_wr)

            j_cur = compute_joints_fn(v, groups)
            ha_p = j_cur[ha_k].copy()
            el_p = j_cur[el_k].copy()
            fa_u = _normalize(ha_p - el_p)
            proj_h = np.sum((v - ha_p[None, :]) * fa_u[None, :], axis=1)
            pen_mask = (fa_side_tag == int(side_sign)) & (proj_h > -0.045) & (v[:, 1] < 0.7505)
            if np.any(pen_mask):
                v[pen_mask, 1] = 0.7505 + (v[pen_mask, 1] - float(v[pen_mask, 1].min())) * 0.25

        j_posed = compute_joints_fn(v, groups)

    appendage_meta = {
        "nail_face_set": nail_face_set,
        "finger_id_arr": finger_id_arr,
        "hand_zone_tag": hand_zone_tag,
        "foot_yaw_map": foot_yaw_map,
    }
    return v, j_posed, arm_side_tag, fa_side_tag, appendage_meta


# ---------------------------------------------------------------------------
# 4. Anatomical Hand & Bare Forearm UV Mapping + Bare Forearm Subdivision
# ---------------------------------------------------------------------------
def compute_arm_hand_uv(p, sh_p, el_p, ha_p, fa_u, side_s, is_hand=False):
    """Continuous cylindrical arm-space UV for bare forearms & hands (zero planar normal streaking)."""
    up_ref = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    u_ax = np.cross(fa_u, up_ref)
    if float(np.linalg.norm(u_ax)) < 1e-4:
        u_ax = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    u_ax = _normalize(u_ax)
    v_ax = _normalize(np.cross(fa_u, u_ax))

    rel = p - (ha_p if is_hand else el_p)
    along = float(np.dot(rel, fa_u))
    rad_v = rel - along * fa_u
    rx = float(np.dot(rad_v, u_ax)) * side_s
    ry = float(np.dot(rad_v, v_ax))
    u = (math.atan2(rx, ry) / (2.0 * math.pi) + 0.5) * (1.8 if is_hand else 1.5)
    v = along * (4.5 if is_hand else 3.8) + 0.5
    return (u, v)


def refine_bare_forearms_and_hands(bm_upper, skin_i, nail_i, hand_mat_i, rolled, l_el, r_el, l_fa_u, r_fa_u):
    """Ensure smooth shading on all anatomical hand, bare forearm & fingernail faces."""
    for f in bm_upper.faces:
        if f.material_index in (skin_i, nail_i, hand_mat_i):
            f.smooth = True


def apply_anatomical_hand_vertex_shading(bm_upper, skin_mats, nail_mats, joints, l_fa_u, r_fa_u, is_gloved=False, warm_skin=False):
    """Layer subtle physiological hemoglobin warmth over knuckles & fingertips + per-skin-tone nail tint on COLOR_0."""
    if is_gloved:
        return
    col_layer = bm_upper.loops.layers.color.get("Color")
    if col_layer is None:
        return
    bm_upper.verts.ensure_lookup_table()
    bm_upper.faces.ensure_lookup_table()

    l_ha, r_ha = joints["joint-l-hand"], joints["joint-r-hand"]
    knuckle_pts = []
    tip_pts = []
    for tag in ("l", "r"):
        for fi in range(2, 6):
            for k in (1, 2):
                key = f"joint-{tag}-finger-{fi}-{k}"
                if key in joints:
                    knuckle_pts.append(joints[key])
            tkey = f"joint-{tag}-finger-{fi}-4"
            if tkey in joints:
                tip_pts.append(joints[tkey])
    knuckle_arr = np.array(knuckle_pts, dtype=np.float32) if knuckle_pts else None
    tip_arr = np.array(tip_pts, dtype=np.float32) if tip_pts else None

    for f in bm_upper.faces:
        if f.material_index not in skin_mats and f.material_index not in nail_mats:
            continue
        is_nail = f.material_index in nail_mats
        for lp in f.loops:
            pg = b2g(lp.vert.co)
            c = lp[col_layer]
            r, g, b, a = float(c[0]), float(c[1]), float(c[2]), float(c[3])
            if is_nail:
                if warm_skin:
                    lp[col_layer] = (r * 0.80, g * 0.74, b * 0.72, a)
                else:
                    lp[col_layer] = (min(1.0, r * 1.06), min(1.0, g * 1.04), min(1.0, b * 1.03), a)
                continue
            if min(float(np.linalg.norm(pg - l_ha)), float(np.linalg.norm(pg - r_ha))) > 0.24:
                continue
            blush = 0.0
            if knuckle_arr is not None:
                dk = float(np.min(np.linalg.norm(knuckle_arr - pg[None, :], axis=1)))
                if dk < 0.019:
                    blush = max(blush, math.exp(-((dk / 0.0105) ** 2)) * 0.090)
            if tip_arr is not None:
                dt = float(np.min(np.linalg.norm(tip_arr - pg[None, :], axis=1)))
                if dt < 0.016:
                    blush = max(blush, math.exp(-((dt / 0.009) ** 2)) * 0.075)
            if blush > 0.002:
                r = min(1.0, r * (1.0 + blush * 0.45))
                g = max(0.0, g * (1.0 - blush * 0.58))
                b = max(0.0, b * (1.0 - blush * 0.68))
                lp[col_layer] = (r, g, b, a)


# ---------------------------------------------------------------------------
# 5. Elliptical Tailored Cuffs, Rolled Sleeves, Glove Gauntlets & Wristwatch
# ---------------------------------------------------------------------------
def _forearm_frame(fa_u, side_s):
    up_ref = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    u_ax = np.cross(fa_u, up_ref)
    if float(np.linalg.norm(u_ax)) < 1e-4:
        u_ax = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    u_ax = _normalize(u_ax)
    if float(u_ax[0]) * side_s < 0.0:
        u_ax = -u_ax
    v_ax = _normalize(np.cross(u_ax, fa_u))
    if float(v_ax[1]) < 0.0:
        v_ax = -v_ax
    return u_ax, v_ax


def _measure_limb_ellipse(pts, origin, axis_u, u_ax, v_ax, s_lo, s_hi, fallback_ru, fallback_rv):
    proj = np.sum((pts - origin[None, :]) * axis_u[None, :], axis=1)
    sub = pts[(proj >= s_lo) & (proj <= s_hi)]
    if len(sub) < 6:
        return origin.copy(), fallback_ru, fallback_rv
    p_sub = proj[(proj >= s_lo) & (proj <= s_hi)]
    rel = sub - (origin[None, :] + p_sub[:, None] * axis_u[None, :])
    us = np.sum(rel * u_ax[None, :], axis=1)
    vs = np.sum(rel * v_ax[None, :], axis=1)
    u_mid = 0.5 * (float(np.percentile(us, 92)) + float(np.percentile(us, 8)))
    v_mid = 0.5 * (float(np.percentile(vs, 92)) + float(np.percentile(vs, 8)))
    ru = max(fallback_ru * 0.78, min(fallback_ru * 1.35, 0.5 * (float(np.percentile(us, 95)) - float(np.percentile(us, 5)))))
    rv = max(fallback_rv * 0.78, min(fallback_rv * 1.35, 0.5 * (float(np.percentile(vs, 95)) - float(np.percentile(vs, 5)))))
    return origin + u_ax * u_mid + v_ax * v_mid, ru, rv


def _add_elliptical_sleeve_loft(bm, origin, axis_u, u_ax, v_ax, stations, mat_idx,
                                bm_add_loft_fn, segs=20, uv_u=1.5, uv_v=0.45):
    rings = []
    for s_off, ru, rv, w_amp, w_freq in stations:
        ctr = origin + axis_u * s_off
        ring = []
        for k in range(segs):
            th = 2.0 * math.pi * k / segs
            wr = 1.0 + (w_amp * math.sin(th * w_freq + s_off * 48.0) if w_amp > 0 else 0.0)
            pt = ctr + u_ax * (ru * wr * math.cos(th)) + v_ax * (rv * wr * math.sin(th))
            ring.append((float(pt[0]), float(pt[1]), float(pt[2])))
        rings.append(ring)
    bm_add_loft_fn(bm, rings, mat_idx=mat_idx, cap_start=False, cap_end=False, uv_u_scale=uv_u, uv_v_scale=uv_v)


def _limb_radius_profile(pts, origin, axis_u, u_ax, v_ax, s_lo, s_hi, segs, fallback):
    """Largest limb radius per angular sector between two stations, so a cuff can enclose the limb."""
    proj = np.sum((pts - origin[None, :]) * axis_u[None, :], axis=1)
    m = (proj >= s_lo) & (proj <= s_hi)
    if int(m.sum()) < 8:
        return [fallback] * segs
    rel = pts[m] - (origin[None, :] + proj[m][:, None] * axis_u[None, :])
    us = np.sum(rel * u_ax[None, :], axis=1)
    vs = np.sum(rel * v_ax[None, :], axis=1)
    ang = np.arctan2(vs, us)
    rad = np.hypot(us, vs)
    half = 2.0 * math.pi / segs * 1.6
    prof = []
    for k in range(segs):
        th = 2.0 * math.pi * k / segs
        d = np.abs(np.arctan2(np.sin(ang - th), np.cos(ang - th)))
        sel = rad[d < half]
        prof.append(float(sel.max()) if len(sel) else fallback)
    smooth = [0.25 * prof[(k - 1) % segs] + 0.5 * prof[k] + 0.25 * prof[(k + 1) % segs] for k in range(segs)]
    return [max(a, b) for a, b in zip(prof, smooth)]


def _add_fitted_cuff_loft(bm, origin, axis_u, u_ax, v_ax, prof, stations, mat_idx, bm_add_loft_fn,
                          uv_u=1.5, uv_v=0.45):
    """Loft a cuff from (station, margin) pairs; each ring is the limb profile plus its margin."""
    segs = len(prof)
    rings = []
    for s_off, margin in stations:
        ctr = origin + axis_u * s_off
        ring = []
        for k in range(segs):
            th = 2.0 * math.pi * k / segs
            r = prof[k] + margin
            pt = ctr + u_ax * (r * math.cos(th)) + v_ax * (r * math.sin(th))
            ring.append((float(pt[0]), float(pt[1]), float(pt[2])))
        rings.append(ring)
    bm_add_loft_fn(bm, rings, mat_idx=mat_idx, cap_start=False, cap_end=False, uv_u_scale=uv_u, uv_v_scale=uv_v)


def _add_wristwatch(bm, wr_ctr, fa_u, u_ax, v_ax, ru, rv, band_mat, case_mat, dial_mat,
                    bm_add_loft_fn, bm_cyl_fn, dress=True):
    """Lean sculpted wristwatch hugging the real elliptical wrist contour with bezel & recessed dial."""
    s_watch = -0.005 if dress else -0.022
    band_w = 0.0075 if dress else 0.0095
    band_thk = 0.0022 if dress else 0.0030
    stations = [
        (s_watch - band_w, ru + 0.0005, rv + 0.0005, 0.0, 0.0),
        (s_watch - band_w, ru + band_thk, rv + band_thk, 0.0, 0.0),
        (s_watch + band_w, ru + band_thk, rv + band_thk, 0.0, 0.0),
        (s_watch + band_w, ru + 0.0005, rv + 0.0005, 0.0, 0.0),
    ]
    _add_elliptical_sleeve_loft(bm, wr_ctr, fa_u, u_ax, v_ax, stations, band_mat, bm_add_loft_fn, segs=12)

    case_r = 0.0155 if dress else 0.0185
    case_h = 0.0050 if dress else 0.0068
    case_base = wr_ctr + fa_u * s_watch + v_ax * (rv + 0.0005)
    case_top = case_base + v_ax * case_h
    bm_cyl_fn(bm, tuple(case_base), tuple(case_top), case_r, case_r * 0.96, segs=10, mat_idx=case_mat)
    bm_cyl_fn(bm, tuple(case_top - v_ax * 0.0004), tuple(case_top + v_ax * 0.0008), case_r * 0.80, case_r * 0.80, segs=10, mat_idx=dial_mat)


def build_anatomical_cuffs_and_watch(bm_upper, cfg, mi, v_posed, arm_side_tag,
                                     l_sh, l_el, l_hand, l_fa_u, r_sh, r_el, r_hand, r_fa_u,
                                     bm_add_loft_fn, bm_cyl_fn, new_bm_verts_since_fn, set_bm_verts_weight_fn,
                                     bone_idx_map):
    """
    Zero-clip elliptical cuffs, double-rolled shirt cuffs, ribbed hoodie cuffs,
    glove wrist beads & executive/field wristwatches (100% forearm-weighted, ZERO wrist gaps!).
    """
    seated = bool(cfg.get("seated", False))
    fem = bool(cfg.get("feminine", False))
    rolled = bool(cfg.get("rolled_sleeves", False))
    sleeve_i = mi[cfg["sleeve_mat"]]
    horn_btn_i = mi["horn_button"]
    watch_steel_i = mi["steel_tool"]
    watch_gold_i = mi["gold_accent"]
    watch_dial_i = mi["dark_metal"]
    watch_band_i = mi["leather_apron"]

    for side_s, tag, sh_p, el_p, ha_p, fa_u in (
        (+1.0, "l", l_sh, l_el, l_hand, l_fa_u),
        (-1.0, "r", r_sh, r_el, r_hand, r_fa_u),
    ):
        fa_bn = "forearm_" + tag
        ar_bn = "arm_" + tag
        u_ax, v_ax = _forearm_frame(fa_u, side_s)
        arm_pts = v_posed[(arm_side_tag == int(side_s))]

        if rolled:
            prev_vs = set(bm_upper.verts)
            c_el, ru_e, rv_e = _measure_limb_ellipse(arm_pts, el_p, fa_u, u_ax, v_ax, -0.012, 0.042, 0.045, 0.042)
            # Rolled cuff fitted around the elbow: clears the sleeve above the cut and hugs the bare forearm below
            prof_e = _limb_radius_profile(arm_pts, c_el, fa_u, u_ax, v_ax, -0.022, 0.046, 16, max(ru_e, rv_e))
            stations = [
                (-0.018, 0.0215), (-0.006, 0.0265), (0.008, 0.0235), (0.012, 0.0270),
                (0.026, 0.0250), (0.038, 0.0190), (0.042, 0.0008),
            ]
            _add_fitted_cuff_loft(bm_upper, c_el, fa_u, u_ax, v_ax, prof_e, stations, sleeve_i, bm_add_loft_fn)

            dvert_r = bm_upper.verts.layers.deform.verify()
            for rv in new_bm_verts_since_fn(bm_upper, prev_vs):
                pg_r = b2g(rv.co)
                pe_r = float(np.dot(pg_r - el_p, fa_u))
                w_el = float(_smoothstep(-0.044, 0.046, pe_r))
                dv = rv[dvert_r]
                dv.clear()
                if w_el >= 0.995:
                    dv[bone_idx_map[fa_bn]] = 1.0
                elif w_el <= 0.005:
                    dv[bone_idx_map[ar_bn]] = 1.0
                else:
                    dv[bone_idx_map[fa_bn]] = w_el
                    dv[bone_idx_map[ar_bn]] = 1.0 - w_el

            if side_s > 0:
                prev_w = set(bm_upper.verts)
                c_wr, ru_w, rv_w = _measure_limb_ellipse(arm_pts, ha_p, fa_u, u_ax, v_ax, -0.045, -0.005, 0.032, 0.024)
                _add_wristwatch(
                    bm_upper, c_wr, fa_u, u_ax, v_ax, ru_w, rv_w,
                    band_mat=watch_band_i, case_mat=watch_steel_i, dial_mat=watch_dial_i,
                    bm_add_loft_fn=bm_add_loft_fn, bm_cyl_fn=bm_cyl_fn, dress=False,
                )
                set_bm_verts_weight_fn(bm_upper, new_bm_verts_since_fn(bm_upper, prev_w), fa_bn, 1.0)

        elif seated and cfg.get("cuff_mat"):
            # Crisp ZERO-CLIP layered elliptical wool suit sleeve + dress-shirt cuff + kissing buttons + watch!
            prev_vs = set(bm_upper.verts)
            c_wr, ru_w, rv_w = _measure_limb_ellipse(
                arm_pts, ha_p, fa_u, u_ax, v_ax, -0.055, -0.004,
                0.030 if fem else 0.035, 0.023 if fem else 0.027,
            )
            ru_w = max(ru_w, rv_w * 1.15)
            # Dress shirt cuff sits cleanly +8.5mm proud of bare wrist skin (ZERO skin poke-through!)
            s_ru, s_rv = ru_w + 0.0085, rv_w + 0.0080
            # Tailored wool jacket sleeve sits cleanly +8.5mm proud of shirt cuff & blends into forearm wool!
            j_ru, j_rv = s_ru + 0.0085, s_rv + 0.0080

            # 1. Double-walled elliptical wool suit sleeve end (-0.095 .. -0.026)
            j_stations = [
                (-0.096, j_ru * 1.08, j_rv * 1.08, 0.016, 4.0),
                (-0.058, j_ru * 1.03, j_rv * 1.03, 0.014, 5.0),
                (-0.028, j_ru * 1.00, j_rv * 1.00, 0.008, 4.0),
                (-0.026, j_ru * 0.90, j_rv * 0.90, 0.000, 0.0),  # crisp 4mm folded wool hem edge
                (-0.042, j_ru * 0.86, j_rv * 0.86, 0.000, 0.0),
            ]
            _add_elliptical_sleeve_loft(bm_upper, c_wr, fa_u, u_ax, v_ax, j_stations, sleeve_i, bm_add_loft_fn, segs=15)

            # 3 kissing 3D horn cuff buttons neatly spaced along outer sleeve vent (+u_ax)
            for b_off in (0.033, 0.043, 0.053):
                bp = c_wr - fa_u * b_off + u_ax * (j_ru * 1.005)
                bm_cyl_fn(bm_upper, tuple(bp - u_ax * 0.001), tuple(bp + u_ax * 0.0022), 0.0038, 0.0034, segs=6, mat_idx=horn_btn_i)

            # 2. Crisp elliptical dress-shirt cuff peeking 1.6cm cleanly beyond wool jacket hem (-0.044 .. -0.010)!
            cuff_m = mi[cfg["cuff_mat"]]
            s_stations = [
                (-0.044, s_ru * 0.98, s_rv * 0.98, 0.000, 0.0),
                (-0.025, s_ru * 1.02, s_rv * 1.02, 0.010, 4.0),
                (-0.011, s_ru * 1.00, s_rv * 1.00, 0.008, 4.0),
                (-0.010, ru_w * 0.96, rv_w * 0.96, 0.000, 0.0),
            ]
            _add_elliptical_sleeve_loft(bm_upper, c_wr, fa_u, u_ax, v_ax, s_stations, cuff_m, bm_add_loft_fn, segs=15)

            # 3. Slim executive wristwatch peeking right at left wrist cuff edge (s_watch = -0.005)!
            if side_s > 0:
                case_m = watch_gold_i if fem else watch_steel_i
                _add_wristwatch(
                    bm_upper, c_wr, fa_u, u_ax, v_ax, ru_w + 0.0012, rv_w + 0.0012,
                    band_mat=watch_gold_i if fem else watch_band_i,
                    case_mat=case_m, dial_mat=watch_dial_i,
                    bm_add_loft_fn=bm_add_loft_fn, bm_cyl_fn=bm_cyl_fn, dress=True,
                )

            set_bm_verts_weight_fn(bm_upper, new_bm_verts_since_fn(bm_upper, prev_vs), fa_bn, 1.0)

        elif not seated:
            prev_vs = set(bm_upper.verts)
            c_wr, ru_w, rv_w = _measure_limb_ellipse(arm_pts, ha_p, fa_u, u_ax, v_ax, -0.060, -0.005, 0.035, 0.028)
            ru_w = max(ru_w, rv_w * 1.12)
            is_hoodie = cfg["name"] in ("worker_mechanic", "worker_packer")
            cuff_m = mi["hoodie_rib_charcoal"] if cfg["name"] == "worker_mechanic" else (
                mi["hoodie_rib_navy"] if cfg["name"] == "worker_packer" else sleeve_i
            )
            # Cuff fitted to the wrist profile: wide enough to swallow the sleeve end, closed onto the wrist
            prof_w = _limb_radius_profile(arm_pts, c_wr, fa_u, u_ax, v_ax, -0.085, -0.012 if is_hoodie else -0.004, 16, max(ru_w, rv_w))
            if is_hoodie:
                # Knit rib cuff: gathers the sleeve, then hugs the wrist
                stations = [(-0.088, 0.0205), (-0.074, 0.0140), (-0.064, 0.0080), (-0.022, 0.0066), (-0.016, 0.0056), (-0.014, 0.0008)]
            else:
                # Buttoned shirt / jacket cuff band with a turned edge
                stations = [(-0.082, 0.0215), (-0.058, 0.0190), (-0.056, 0.0165), (-0.012, 0.0140), (-0.008, 0.0125), (-0.006, 0.0008)]
            _add_fitted_cuff_loft(bm_upper, c_wr, fa_u, u_ax, v_ax, prof_w, stations, cuff_m, bm_add_loft_fn)

            if not is_hoodie:
                bp = c_wr - fa_u * 0.030 + u_ax * (prof_w[0] + 0.0150)
                bm_cyl_fn(bm_upper, tuple(bp - u_ax * 0.001), tuple(bp + u_ax * 0.0024), 0.0040, 0.0036, segs=6, mat_idx=mi["brass_buckle"])

            if cfg.get("glove_mat"):
                g_m = mi[cfg["glove_mat"]]
                if cfg["glove_mat"] == "glove_nitrile":
                    g_st = [
                        (-0.022, ru_w + 0.0010, rv_w + 0.0010, 0.0, 0.0),
                        (-0.014, ru_w + 0.0034, rv_w + 0.0032, 0.0, 0.0),
                        (-0.006, ru_w + 0.0014, rv_w + 0.0014, 0.0, 0.0),
                    ]
                else:
                    g_st = [
                        (-0.028, ru_w + 0.0026, rv_w + 0.0024, 0.018, 8.0),
                        (-0.012, ru_w + 0.0044, rv_w + 0.0040, 0.020, 8.0),
                        ( 0.002, ru_w + 0.0018, rv_w + 0.0018, 0.010, 6.0),
                    ]
                _add_elliptical_sleeve_loft(bm_upper, c_wr, fa_u, u_ax, v_ax, g_st, g_m, bm_add_loft_fn, segs=14)

            set_bm_verts_weight_fn(bm_upper, new_bm_verts_since_fn(bm_upper, prev_vs), fa_bn, 1.0)


# ---------------------------------------------------------------------------
# 6. Relaxed Straight-Cut Denim / Tailored Wool Trousers & Clean Inward Hem
# ---------------------------------------------------------------------------
def shape_anatomical_trouser_vertex(p, n, p_out, leg_joints, seated=False):
    """
    Authentic relaxed straight-cut denim / Carhartt work pants (standing) and tailored
    worsted wool slacks (seated) - NEVER skin-tight leggings and NEVER concrete stovepipes!
    """
    side = 1 if p[0] >= 0.0 else -1
    hip, kn, an = leg_joints[side]

    # Soft smooth trouser seat/fly drape (eliminates BOTH front crotch pinch AND tight rear gluteal crease!)
    if abs(p[0]) < 0.095 and (float(hip[1]) - 0.16) < float(p[1]) < (float(hip[1]) + 0.06):
        c_x = 1.0 - float(_smoothstep(0.024, 0.095, abs(float(p[0]))))
        c_y = math.sin(max(0.0, min(1.0, (float(p[1]) - (float(hip[1]) - 0.16)) / 0.22)) * math.pi)
        c_w = c_x * c_y
        p_out[1] -= 0.007 * c_w
        if float(p[2]) > float(hip[2]) - 0.02:
            p_out[2] += 0.008 * c_w
        else:
            # Bridge rear seat smoothly across center seam so denim hangs naturally over glutes!
            p_out[2] -= 0.012 * c_w

    d_th, t_th = _dist_to_segment(p_out[None, :], hip, kn)
    d_sh, t_sh = _dist_to_segment(p_out[None, :], kn, an)
    if float(d_th[0]) <= float(d_sh[0]):
        tt = float(t_th[0])
        axis_pt = hip + tt * (kn - hip)
        # Generous relaxed work-trouser thigh (0.106m -> 0.089m at knee) vs tailored wool (0.098m -> 0.080m)
        base_r = (0.098 - 0.018 * tt) if seated else (0.106 - 0.017 * tt)
    else:
        ts = float(t_sh[0])
        axis_pt = kn + ts * (an - kn)
        # Straight-cut work trouser hanging cleanly over work boot collar (0.089m knee -> 0.084m calf -> 0.075m hem!)
        calf_drape = 0.0045 * math.exp(-(((ts - 0.30) / 0.26) ** 2))
        base_r = ((0.078 if seated else 0.087) + calf_drape - (0.012 if seated else 0.012) * ts)

    rad_v = p_out - axis_pt
    if float(p[1]) < float(hip[1]) - 0.015:
        cur_r = float(np.linalg.norm(rad_v)) + 1e-6
        ang_l = math.atan2(float(rad_v[0]), float(rad_v[2]))
        ell_factor = 1.0 + 0.06 * math.cos(2.0 * ang_l)  # slightly deeper front-to-back over boot instep!
        min_rad = base_r * ell_factor
        if cur_r < min_rad:
            blend = min(1.0, (float(hip[1]) - 0.015 - float(p[1])) / 0.12)
            target_r = cur_r * (1.0 - blend) + min_rad * blend
            p_out = axis_pt + rad_v * (target_r / cur_r)
            rad_v = p_out - axis_pt
            cur_r = float(np.linalg.norm(rad_v)) + 1e-6

        # 1. Crisp horizontal behind-knee denim/wool tension creases
        d_kn = abs(float(p[1]) - float(kn[1]))
        if d_kn < 0.095:
            kw = math.exp(-((d_kn / 0.046) ** 2))
            back_w = max(0.0, -float(n[2]))
            front_w = max(0.0, float(n[2]))
            k_fold = (0.0072 * back_w + 0.0024 * front_w) * kw * math.sin((float(p[1]) - float(kn[1])) * 82.0 + side * 0.6)
            p_out[0] += (rad_v[0] / cur_r) * k_fold
            p_out[2] += (rad_v[2] / cur_r) * k_fold

        # 2. Natural stacked denim break & drape resting cleanly over the top of the boot vamp!
        if (not seated) and 0.070 < float(p[1]) < 0.255:
            bw = math.sin(((float(p[1]) - 0.070) / 0.185) * math.pi)
            front_bias = 0.52 + 0.48 * max(0.0, float(n[2]))
            b_pool = 0.0068 * bw * front_bias * (
                0.62 * math.sin(float(p[1]) * 64.0 + side * 0.85)
                + 0.38 * math.cos(float(p[0]) * 34.0 + float(p[1]) * 44.0)
            )
            p_out[0] += (rad_v[0] / cur_r) * b_pool
            p_out[2] += (rad_v[2] / cur_r) * b_pool
            if float(p[1]) < 0.155 and float(n[2]) > 0.18:
                hem_flare_z = 0.0115 * (1.0 - (float(p[1]) - 0.070) / 0.085) * float(n[2])
                p_out[2] += hem_flare_z

    return p_out


# ---------------------------------------------------------------------------
# 7. Lean Sculpted Multi-Part Footwear (Goodyear-Welted Work Boots & Cap-Toe Oxfords)
# ---------------------------------------------------------------------------
def _foot_contour_pt(th, w_fore, w_heel, l_fore, l_heel, z_off, side_sign, arch_pinch=0.16, toe_round=1.0):
    ct = math.cos(th)
    st = math.sin(th)
    is_medial = (ct * (-side_sign)) > 0.0
    if st >= 0.0:
        # toe_round < 1 squares the toe toward a broad round work-boot toe box
        lz = l_fore * (st ** (0.88 * toe_round)) + z_off
        ball_w = w_fore * (0.94 + 0.10 * math.sin(st * math.pi))
        lx = ball_w * math.copysign(abs(ct) ** toe_round, ct)
        if not is_medial and st > 0.45:
            lx *= (1.0 - 0.10 * ((st - 0.45) / 0.55))
    else:
        ast = -st
        lz = -l_heel * (ast ** 0.92) + z_off
        w_blend = w_fore * (1.0 - ast) + w_heel * ast
        if is_medial:
            arch = math.sin(min(1.0, ast * 1.45) * math.pi)
            w_blend *= (1.0 - arch_pinch * arch)
        else:
            arch = math.sin(min(1.0, ast * 1.35) * math.pi)
            w_blend *= (1.0 - arch_pinch * 0.35 * arch)
        lx = w_blend * ct
    return lx, lz


def _add_lace_rows(bm, xf, lace_rows, half_w, lace_idx, metal_idx, bm_cyl_fn):
    """Horizontal lace bars, crossed laces between rows and small metal eyelets at each end."""
    for lz, ly in lace_rows:
        bm_cyl_fn(bm, xf(-half_w, ly, lz), xf(half_w, ly, lz), 0.0021, 0.0021, segs=5, mat_idx=lace_idx)
        for se in (-1.0, 1.0):
            bm_cyl_fn(bm, xf(se * half_w, ly - 0.001, lz), xf(se * (half_w + 0.002), ly + 0.0015, lz), 0.0032, 0.0030, segs=6, mat_idx=metal_idx)
    for k in range(len(lace_rows) - 1):
        z0, y0 = lace_rows[k]
        z1, y1 = lace_rows[k + 1]
        bm_cyl_fn(bm, xf(-half_w, y0 + 0.001, z0), xf(half_w, y1 + 0.001, z1), 0.0018, 0.0018, segs=4, mat_idx=lace_idx)
        bm_cyl_fn(bm, xf(half_w, y0 + 0.001, z0), xf(-half_w, y1 + 0.001, z1), 0.0018, 0.0018, segs=4, mat_idx=lace_idx)


def build_sculpted_footwear(bm, ankle_pos, side_sign, boot_idx, sole_idx, metal_idx,
                            welt_idx, lace_idx, collar_idx, bm_add_loft_fn, bm_box_fn, bm_cyl_fn,
                            dress_shoe=False, foot_yaw=None):
    """
    Full-size footwear grounded flat at y = 0: a 29.5 cm work boot with a 3 cm heeled rubber sole,
    domed toe box, rising laced vamp and ankle shaft, or a slim 29.5 cm leather Oxford with a low
    stacked heel. Every part is a stack of smooth foot-contour rings, so the silhouette stays clean.
    """
    cx, cz = float(ankle_pos[0]), float(ankle_pos[2])
    toe_yaw = float(foot_yaw) if foot_yaw is not None else (side_sign * (0.09 if dress_shoe else 0.14))
    c_y, s_y = math.cos(toe_yaw), math.sin(toe_yaw)

    def xf(lx, ly, lz):
        return (cx + lx * c_y + lz * s_y, ly, cz - lx * s_y + lz * c_y)

    toe_round = 0.90 if dress_shoe else 0.74

    def contour_rings(prof, segs, ground=False, arch_lift=0.0, toe_spring=0.0):
        rings = []
        for yu, wf, wh, lf, lh, zo, ap in prof:
            ring = []
            for i in range(segs):
                th = 2.0 * math.pi * i / segs
                lx, lz = _foot_contour_pt(th, wf, wh, lf, lh, zo, side_sign, arch_pinch=ap, toe_round=toe_round)
                y_loc = yu
                if ground and yu < 0.008:
                    # Raised shank between heel block and forefoot, and a slight toe spring
                    shank = float(_smoothstep(-0.018, 0.004, lz)) * (1.0 - float(_smoothstep(0.048, 0.078, lz)))
                    y_loc += arch_lift * shank + toe_spring * float(_smoothstep(0.150, 0.240, lz))
                ring.append(xf(lx, y_loc, lz))
            rings.append(ring)
        return rings

    if not dress_shoe:
        # Heeled rubber outsole (0 to 3.0 cm) with a dark welt ledge
        sole_prof = [
            (0.000, 0.0565, 0.0440, 0.190, 0.101, 0.045, 0.10),
            (0.006, 0.0585, 0.0455, 0.193, 0.103, 0.045, 0.10),
            (0.026, 0.0585, 0.0455, 0.193, 0.103, 0.045, 0.10),
            (0.030, 0.0600, 0.0468, 0.195, 0.104, 0.045, 0.10),
            (0.034, 0.0600, 0.0468, 0.195, 0.104, 0.045, 0.10),
            (0.036, 0.0560, 0.0440, 0.189, 0.100, 0.045, 0.10),
        ]
        bm_add_loft_fn(bm, contour_rings(sole_prof, 28, ground=True, arch_lift=0.011, toe_spring=0.007),
                       mat_idx=sole_idx, cap_start=True, cap_end=False)
        # Leather upper: domed toe box, vamp rising to the ankle, shaft hidden inside the trouser leg
        upper_prof = [
            (0.035, 0.0560, 0.0438, 0.188, 0.100, 0.045, 0.12),
            (0.054, 0.0570, 0.0440, 0.190, 0.101, 0.045, 0.12),
            (0.068, 0.0545, 0.0430, 0.184, 0.099, 0.045, 0.10),
            (0.078, 0.0490, 0.0425, 0.164, 0.096, 0.045, 0.08),
            (0.084, 0.0440, 0.0420, 0.095, 0.092, 0.035, 0.05),
            (0.095, 0.0420, 0.0420, 0.075, 0.078, 0.025, 0.03),
            (0.110, 0.0420, 0.0420, 0.060, 0.066, 0.015, 0.00),
            (0.130, 0.0430, 0.0430, 0.052, 0.054, 0.005, 0.00),
            (0.172, 0.0450, 0.0450, 0.050, 0.050, 0.000, 0.00),
        ]
        bm_add_loft_fn(bm, contour_rings(upper_prof, 20), mat_idx=boot_idx, cap_start=False, cap_end=True)
        _add_lace_rows(bm, xf, [(0.122, 0.0890), (0.106, 0.0950), (0.090, 0.1040), (0.074, 0.1150)],
                       0.019, lace_idx, metal_idx, bm_cyl_fn)
    else:
        sole_prof = [
            (0.000, 0.0480, 0.0355, 0.194, 0.098, 0.045, 0.20),
            (0.004, 0.0500, 0.0370, 0.197, 0.100, 0.045, 0.20),
            (0.012, 0.0500, 0.0370, 0.197, 0.100, 0.045, 0.20),
            (0.014, 0.0480, 0.0355, 0.193, 0.098, 0.045, 0.20),
        ]
        bm_add_loft_fn(bm, contour_rings(sole_prof, 24, ground=True, arch_lift=0.007, toe_spring=0.004),
                       mat_idx=sole_idx, cap_start=True, cap_end=False)
        upper_prof = [
            (0.013, 0.0482, 0.0358, 0.193, 0.098, 0.045, 0.20),
            (0.028, 0.0488, 0.0362, 0.192, 0.098, 0.045, 0.18),
            (0.040, 0.0460, 0.0358, 0.180, 0.096, 0.045, 0.16),
            (0.048, 0.0410, 0.0355, 0.150, 0.094, 0.045, 0.12),
            (0.054, 0.0380, 0.0360, 0.095, 0.088, 0.035, 0.06),
            (0.064, 0.0370, 0.0370, 0.078, 0.074, 0.022, 0.02),
            (0.078, 0.0370, 0.0370, 0.062, 0.060, 0.010, 0.00),
            (0.100, 0.0380, 0.0380, 0.046, 0.046, 0.000, 0.00),
        ]
        bm_add_loft_fn(bm, contour_rings(upper_prof, 18), mat_idx=boot_idx, cap_start=False, cap_end=True)
        _add_lace_rows(bm, xf, [(0.118, 0.0600), (0.104, 0.0655), (0.090, 0.0720)],
                       0.013, lace_idx, lace_idx, bm_cyl_fn)


# ---------------------------------------------------------------------------
# 8. Trouser Leg Volume, Knee / Calf Shape and Clean Hem With a Break Over the Shoe
# ---------------------------------------------------------------------------
def enforce_trouser_volume(bm_legs, leg_joints):
    """
    Restore straight-cut trouser volume after the cloth pass, which shrinks the legs back onto the
    body. Sets a per-height minimum radius around each leg axis, with a knee cap, a calf swell,
    a hollow behind the knee, and soft low-frequency folds at the knee and above the hem.
    """
    moved = []
    for v in bm_legs.verts:
        p = b2g(v.co)
        side = 1 if p[0] >= 0.0 else -1
        hip, kn, an = leg_joints[side]
        top_y = float(hip[1]) - 0.035
        if float(p[1]) > top_y:
            continue
        d_th, t_th = _dist_to_segment(p[None, :], hip, kn)
        d_sh, t_sh = _dist_to_segment(p[None, :], kn, an)
        thigh = float(d_th[0]) <= float(d_sh[0])
        a_pt, b_pt, t = (hip, kn, float(t_th[0])) if thigh else (kn, an, float(t_sh[0]))
        axis = _normalize(b_pt - a_pt)
        rad_v = p - (a_pt + t * (b_pt - a_pt))
        rad_v = rad_v - axis * float(np.dot(rad_v, axis))
        cur_r = float(np.linalg.norm(rad_v)) + 1e-6
        d = rad_v / cur_r
        front = max(0.0, float(d[2]))
        back = max(0.0, -float(d[2]))
        dy_kn = float(p[1]) - float(kn[1])
        knee_w = math.exp(-((dy_kn / 0.055) ** 2))
        if thigh:
            target = 0.112 - 0.019 * (t ** 0.9) + 0.006 * front * (1.0 - t)
        else:
            calf = math.exp(-(((t - 0.30) / 0.22) ** 2))
            target = 0.093 - 0.010 * t + 0.010 * calf * back + 0.003 * calf
        target += knee_w * (0.005 * front - 0.007 * back)
        # Soft cloth folds: horizontal creases behind the knee, stacking above the hem
        target += 0.0045 * knee_w * back * math.sin(dy_kn * 70.0 + side * 0.6)
        if not thigh and t > 0.45:
            stack_w = float(_smoothstep(0.45, 0.80, t))
            target += 0.0040 * stack_w * math.sin(float(p[1]) * 55.0 + float(d[0]) * 2.2 + side)
        blend = float(_smoothstep(top_y, top_y - 0.11, float(p[1])))
        new_r = cur_r + (target - cur_r) * blend
        if new_r <= cur_r and blend < 0.999:
            continue
        p_new = p + d * (new_r - cur_r)
        if p_new[0] * side < 0.005:
            p_new[0] = 0.005 * side
        v.co = g2b(p_new[0], p_new[1], p_new[2])
        moved.append(v)
    inner = [v for v in moved if not v.is_boundary]
    if inner:
        bmesh.ops.smooth_vert(bm_legs, verts=inner, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=False)


def build_clean_trouser_hem(bm_legs, cut_y, pants_i, ankles, foot_yaws, seated=False):
    """
    Rebuild each trouser leg below the cut as a clean loft: round the cut ring, drop it to a hem
    that sits low at the heel and breaks over the shoe vamp in front, then turn the hem inward.
    """
    uv_l = bm_legs.loops.layers.uv.verify()
    hem_edges = [
        e for e in bm_legs.edges
        if e.is_boundary and all(float(v.co.z) <= cut_y + 0.030 for v in e.verts)
    ]
    if seated:
        rx_t, rz_f, rz_b, y_back, y_front = 0.064, 0.082, 0.066, 0.046, 0.082
    else:
        rx_t, rz_f, rz_b, y_back, y_front = 0.080, 0.090, 0.080, 0.030, 0.106
    for side in (1, -1):
        es = [e for e in hem_edges if (float(e.verts[0].co.x) + float(e.verts[1].co.x)) * side > 0.0]
        vs = list({v for e in es for v in e.verts})
        if len(vs) < 6:
            continue
        mx = sum(float(v.co.x) for v in vs) / len(vs)
        mz = sum(-float(v.co.y) for v in vs) / len(vs)
        ang = {v: math.atan2(float(v.co.x) - mx, -float(v.co.y) - mz) for v in vs}
        rad = {v: math.hypot(float(v.co.x) - mx, -float(v.co.y) - mz) for v in vs}
        order = sorted(vs, key=lambda q: ang[q])
        n = len(order)
        rs = [rad[q] for q in order]
        for _ in range(6):
            rs = [0.25 * rs[(i - 1) % n] + 0.5 * rs[i] + 0.25 * rs[(i + 1) % n] for i in range(n)]
        r_mean = sum(rs) / n
        r0 = {}
        for q, r_s in zip(order, rs):
            r0[q] = 0.5 * (r_s + r_mean)
            q.co = g2b(mx + r0[q] * math.sin(ang[q]), cut_y, mz + r0[q] * math.cos(ang[q]))
        yaw = float(foot_yaws[side])
        an = ankles[side]
        tcx = float(an[0]) + math.sin(yaw) * 0.012
        tcz = float(an[2]) + math.cos(yaw) * 0.012

        def hem_pt(q, f, r_shrink=0.0, y_add=0.0):
            a = ang[q]
            ca = math.cos(a - yaw)
            sa = math.sin(a - yaw)
            front = max(0.0, ca)
            rz_t = rz_f if ca >= 0.0 else rz_b
            r_t = 1.0 / math.sqrt((sa / rx_t) ** 2 + (ca / rz_t) ** 2)
            fs = f * f * (3.0 - 2.0 * f)
            r = r0[q] + (r_t - r0[q]) * fs + 0.007 * math.sin(math.pi * f) * (front ** 2) - r_shrink
            ccx = mx + (tcx - mx) * fs
            ccz = mz + (tcz - mz) * fs
            y_h = y_back + (y_front - y_back) * (front ** 1.5)
            y = cut_y + (y_h - cut_y) * f + y_add
            return bm_legs.verts.new(g2b(ccx + r * math.sin(a), y, ccz + r * math.cos(a)))

        rows = [{q: q for q in vs}]
        for f in (0.30, 0.62, 0.86, 1.0):
            rows.append({q: hem_pt(q, f) for q in vs})
        rows.append({q: hem_pt(q, 1.0, r_shrink=0.004, y_add=-0.003) for q in vs})
        rows.append({q: hem_pt(q, 1.0, r_shrink=0.020, y_add=0.020) for q in vs})
        for e in es:
            v0, v1 = e.verts[0], e.verts[1]
            for k in range(len(rows) - 1):
                try:
                    f_new = bm_legs.faces.new((rows[k][v0], rows[k][v1], rows[k + 1][v1], rows[k + 1][v0]))
                except ValueError:
                    continue
                f_new.material_index = pants_i
                f_new.smooth = True
                for lp in f_new.loops:
                    lp[uv_l].uv = (0.5 + 0.4 * math.sin(ang.get(v0, 0.0)), 0.04 * k)
    bmesh.ops.recalc_face_normals(bm_legs, faces=bm_legs.faces)


# ---------------------------------------------------------------------------
# 9. Fold-Over Collars and Rib Neckbands
# ---------------------------------------------------------------------------
def build_foldover_collar(bm, cx, cy, cz, rx, rz, mat_idx, stand_h=0.026, leaf_back=0.040,
                          leaf_front=0.066, gap_deg=8.0, spread=0.30, lay=0.0, n_arc=30, thick=0.0035,
                          end_taper=False):
    """
    One clean fold-over collar around the neck ellipse (center cx/cz, radii rx/rz, base height cy):
    an inner stand, a fold line that dips toward the front, and a leaf with real thickness that lies
    on the shoulders and ends in two collar points. gap_deg is the half-opening at the front,
    spread pushes the points apart, lay flattens the leaf onto the shoulders. Returns the new verts.
    """
    uv_l = bm.loops.layers.uv.verify()
    th0 = math.radians(gap_deg)
    th1 = 2.0 * math.pi - th0
    rows = [[] for _ in range(8)]
    created = []
    for i in range(n_arc + 1):
        t = i / float(n_arc)
        th = th0 + t * (th1 - th0)
        sx, cs = math.sin(th), math.cos(th)
        af = (abs(th - math.pi) / math.pi) ** 2.2
        side = 1.0 if sx >= 0.0 else -1.0
        nl = math.hypot(sx * rz, cs * rx) + 1e-8
        nx, nz = sx * rz / nl, cs * rx / nl
        tl = math.hypot(cs * rx, sx * rz) + 1e-8
        ax, az = side * cs * rx / tl, -side * sx * rz / tl
        bx, bz = cx + rx * sx, cz + rz * cs
        fold_y = cy + stand_h * (1.0 - 0.45 * af)
        leaf = leaf_back + (leaf_front - leaf_back) * af
        if end_taper:
            # Jacket collar: sink the stand and shorten the leaf where it meets the lapels
            e_t = float(_smoothstep(0.0, 0.16, min(t, 1.0 - t)))
            fold_y = cy - 0.010 + (fold_y - cy + 0.010) * e_t
            leaf *= 0.45 + 0.55 * e_t
        out = min(0.94, (0.44 + 0.26 * abs(sx)) * (1.0 + lay))
        down = math.sqrt(1.0 - out * out)
        o0 = thick + 0.002

        def pt(r_off, y, tang=0.0):
            nv = bm.verts.new(g2b(bx + nx * r_off + ax * tang, y, bz + nz * r_off + az * tang))
            created.append(nv)
            return nv

        tg = spread * leaf * af
        prof = (
            pt(0.0, cy - 0.014),
            pt(0.0, fold_y),
            pt(o0, fold_y + 0.001),
            pt(o0 + 0.5 * leaf * out, fold_y - 0.5 * leaf * down, 0.5 * tg),
            pt(o0 + leaf * out, fold_y - leaf * down, tg),
            pt(o0 + leaf * out - 0.0030, fold_y - leaf * down - 0.0022, tg),
            pt(o0 + 0.5 * leaf * out - 0.0040, fold_y - 0.5 * leaf * down - 0.0032, 0.5 * tg),
            pt(thick * 0.5, cy - 0.014),
        )
        for k in range(8):
            rows[k].append(prof[k])
    new_faces = []
    for k in range(7):
        for i in range(n_arc):
            try:
                f = bm.faces.new((rows[k][i], rows[k][i + 1], rows[k + 1][i + 1], rows[k + 1][i]))
            except ValueError:
                continue
            f.material_index = mat_idx
            f.smooth = True
            for lp_i, (uu, vv) in enumerate(((i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1))):
                f.loops[lp_i][uv_l].uv = (uu / float(n_arc) * 3.0, vv / 7.0)
            new_faces.append(f)
    for i_end in (0, n_arc):
        try:
            f = bm.faces.new(tuple(rows[k][i_end] for k in range(8)))
        except ValueError:
            continue
        f.material_index = mat_idx
        f.smooth = True
        for lp in f.loops:
            lp[uv_l].uv = (0.5, 0.5)
        new_faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)
    return created


def build_rib_neckband(bm, cx, cy, cz, rx, rz, mat_idx, r_minor=0.010, back_bulk=0.0, n_arc=28, n_minor=7):
    """Closed soft rolled neckband (crew neck or hoodie collar); back_bulk thickens it behind the neck."""
    uv_l = bm.loops.layers.uv.verify()
    created = []
    rings = []
    for i in range(n_arc):
        th = 2.0 * math.pi * i / n_arc
        sx, cs = math.sin(th), math.cos(th)
        nl = math.hypot(sx * rz, cs * rx) + 1e-8
        nx, nz = sx * rz / nl, cs * rx / nl
        rm = r_minor + back_bulk * max(0.0, -cs) ** 1.5
        ring = []
        for k in range(n_minor):
            ph = 2.0 * math.pi * k / n_minor
            r_off = rm * 0.9 + rm * math.cos(ph)
            nv = bm.verts.new(g2b(cx + rx * sx + nx * r_off, cy + rm * 0.6 + rm * 1.15 * math.sin(ph), cz + rz * cs + nz * r_off))
            ring.append(nv)
            created.append(nv)
        rings.append(ring)
    new_faces = []
    for i in range(n_arc):
        r0, r1 = rings[i], rings[(i + 1) % n_arc]
        for k in range(n_minor):
            kn = (k + 1) % n_minor
            try:
                f = bm.faces.new((r0[k], r1[k], r1[kn], r0[kn]))
            except ValueError:
                continue
            f.material_index = mat_idx
            f.smooth = True
            f.loops[0][uv_l].uv = (i / float(n_arc) * 4.0, k / float(n_minor))
            f.loops[1][uv_l].uv = ((i + 1) / float(n_arc) * 4.0, k / float(n_minor))
            f.loops[2][uv_l].uv = ((i + 1) / float(n_arc) * 4.0, (k + 1) / float(n_minor))
            f.loops[3][uv_l].uv = (i / float(n_arc) * 4.0, (k + 1) / float(n_minor))
            new_faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)
    return created
