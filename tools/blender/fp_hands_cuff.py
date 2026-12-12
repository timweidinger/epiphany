"""
Rolled work-shirt cuff for the first-person hands (pure numpy, no bpy).

Per arm: a loose sleeve tube from the forearm cut near the elbow down into a band rolled up on the
forearm. The surface follows the measured skin cross-section with a clearance, station by station,
so it never intersects the arm. The texture is a chambray twill in world-scaled UVs.
"""
import numpy as np

from fp_hands_skin import MM, _norm, fbm, gauss, lines, smooth, vnoise

UV_SPAN = 0.78  # meters of fabric per UV unit (> full extended sleeve profile length so cuff seams never wrap)
N_THETA = 96


def _cuff_button_mesh(center, normal, tang_a, tang_b, radius=5.6 * MM, thick=2.3 * MM, n_seg=20):
    """Small bevelled 4-hole shirt cuff button seated cleanly on the outer-ulnar cuff band."""
    ang = np.linspace(0.0, 2.0 * np.pi, n_seg, endpoint=False)
    ca, sa = np.cos(ang), np.sin(ang)
    # Profile rings: back seat -> outer rim -> bevel -> front rim -> inner dish -> center pole.
    rings = [
        (radius * 0.90, 0.05 * thick, 0.52),
        (radius * 1.00, 0.42 * thick, 0.88),
        (radius * 0.96, 0.88 * thick, 1.00),
        (radius * 0.74, 0.96 * thick, 0.96),
        (radius * 0.34, 0.72 * thick, 0.82),
    ]
    pts = []
    shades = []
    for r, h, sh in rings:
        ring = (center[None, :] + (r * ca)[:, None] * tang_a[None, :]
                + (r * sa)[:, None] * tang_b[None, :] + h * normal[None, :])
        pts.append(ring)
        shades.append(np.full(n_seg, sh, np.float32))
    center_pt = (center + 0.68 * thick * normal)[None, :]
    pts.append(center_pt)
    shades.append(np.array([0.62], np.float32))  # subtle thread cross-stitch shadow at button center
    pos = np.concatenate(pts, axis=0).astype(np.float32)
    shade = np.concatenate(shades, axis=0).astype(np.float32)
    pole = len(pos) - 1
    tris = []
    for ri in range(len(rings) - 1):
        b0, b1 = ri * n_seg, (ri + 1) * n_seg
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            tris.append((b0 + j, b0 + jn, b1 + jn))
            tris.append((b0 + j, b1 + jn, b1 + j))
    top_b = (len(rings) - 1) * n_seg
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        tris.append((top_b + j, top_b + jn, pole))
    tri = np.array(tris, np.int32)
    # Simple planar UV in [0.05, 0.95] so button shading stays clean.
    rel = pos - center[None, :]
    u = 0.5 + (rel @ tang_a) / (2.4 * radius)
    v = 0.5 + (rel @ tang_b) / (2.4 * radius)
    uv = np.stack([u, v], axis=-1).astype(np.float32)
    return pos, tri, uv, shade


def _skin_radius(pos, used, E, a, d, l, s_lo, s_hi):
    """Max skin radius per angle bin, measured over an axial window of the forearm."""
    rel = pos[used] - E
    s = rel @ a
    win = (s > s_lo) & (s < s_hi)
    rx, ry = rel[win] @ d, rel[win] @ l
    th = np.arctan2(ry, rx)
    r = np.hypot(rx, ry)
    bins = ((th + np.pi) / (2 * np.pi) * N_THETA).astype(int) % N_THETA
    out = np.zeros(N_THETA, np.float32)
    np.maximum.at(out, bins, r)
    # Fill empty bins and smooth around the ring.
    for _ in range(3):
        nb = 0.5 * (np.roll(out, 1) + np.roll(out, -1))
        out = np.where(out <= 0, nb, out)
    for _ in range(2):
        out = 0.25 * np.roll(out, 1) + 0.5 * out + 0.25 * np.roll(out, -1)
    return out


def cuff_side(pos, used, bones, side, dorsal, rng, cut_frac=0.49, lat=None):
    E = bones[f"lowerarm01.{side}"][0]
    W = bones[f"wrist.{side}"][0]
    L = float(np.linalg.norm(W - E))
    a = _norm(W - E)
    d = _norm(dorsal - a * np.dot(dorsal, a))
    l = np.cross(a, d)
    # Determine ulnar (pinky/outer) side sign in the (d, l) frame so placket & cuff button sit on the outer wrist.
    if lat is not None:
        ulnar_sign = -1.0 if float(np.dot(l, lat)) >= 0.0 else 1.0
    else:
        ulnar_sign = -1.0 if side == "R" else 1.0
    th_placket = ulnar_sign * 0.24 * np.pi
    s_band0 = cut_frac * L  # elbow-side seam of the stitched cuff band
    H = 0.062  # axial length of the structured cuff band toward the wrist
    th = np.linspace(-np.pi, np.pi, N_THETA, endpoint=False) + np.pi / N_THETA
    dth_placket = np.angle(np.exp(1j * (th - th_placket)))
    # Deterministic gravity-downward drape (palmar side, th = pi) so the dorsal cuff opening sits snugly
    # against both left and right wrists without an asymmetric top-edge shadow gap.
    droop = np.pi
    clear = 0.90 * MM + 1.05 * MM * (0.5 + 0.5 * np.cos(th - droop))
    tilt = 0.0032 * np.sin(th + (0.4 if side == "L" else -0.4))
    s_lip = s_band0 + H + tilt  # true wrist-side cuff opening (~0.72 * L)
    # Sample local forearm/wrist skin radius continuously along s so the cuff tapers cleanly into the wrist.
    def skin_at(s_val):
        sm = float(np.mean(s_val))
        return _skin_radius(pos, used, E, a, d, l, sm - 0.014, sm + 0.014)

    r_elbow = _skin_radius(pos, used, E, a, d, l, 0.06 * L, 0.14 * L)
    r_elbow_base = r_elbow + clear
    r_lip_skin = skin_at(s_lip)
    # Irregular subtle fold ridges and gather pleats where the fuller sleeve tucks into the cuff band.
    ring_n = np.stack([np.cos(th), np.sin(th), np.zeros_like(th)], 1).astype(np.float32) * 0.05
    rid = [0.6 + 0.6 * vnoise(ring_n, 0.022, 30 + k) for k in range(3)]
    pinch = np.zeros_like(th)
    for _ in range(5):
        c = rng.uniform(-np.pi, np.pi)
        dth = np.angle(np.exp(1j * (th - c)))
        pinch -= rng.uniform(0.22, 0.58) * MM * gauss(dth, rng.uniform(0.14, 0.24))

    # Organic forearm cloth folds: broad oblique gravity-drape ridges + elbow-to-cuff tension creases
    # so the extended workbench Oxford sleeve and Drive Home flannel sleeve never read as straight cylinders.
    side_seed = 0 if side == "L" else 37
    oblique_folds = [
        (rng.uniform(-np.pi, np.pi), rng.uniform(1.8, 2.8) * (1.0 if k % 2 == 0 else -1.0),
         rng.uniform(2.4, 3.8) * MM, rng.uniform(0.25, 0.40))
        for k in range(5)
    ]

    def drape(s_val, amp):
        sm = float(np.mean(s_val))
        q = np.stack([np.cos(th) * 0.055, np.sin(th) * 0.055, np.full_like(th, sm * 0.72)], 1)
        return amp * MM * (fbm(q, 0.020, 91 + side_seed, 3) - 0.5) * 2.0

    def sleeve_folds(sm, t_frac):
        # Broad oblique cloth ridges wandering down the forearm, softening near the back cap and cuff seam.
        env = smooth(0.02, 0.16, t_frac) * smooth(1.0, 0.86, t_frac)
        acc = np.zeros_like(th)
        for th0, slope, f_amp, w in oblique_folds:
            dth = np.angle(np.exp(1j * (th - (th0 + slope * sm))))
            acc += f_amp * (gauss(dth, w) - 0.35 * gauss(dth, w * 1.9))
        # Subtle axial gather pleats just behind the cuff seam (last 22% of the sleeve tube).
        gather_env = smooth(0.76, 0.96, t_frac) * smooth(1.01, 0.985, t_frac)
        pleats = (1.35 * MM * np.sin(6.0 * th + 0.8 * (rid[0] - 0.9))
                  + 0.75 * MM * np.cos(10.0 * th - 0.6 * rid[1])) * gather_env
        # Gentle gravity fullness underneath the forearm (palmar droop) without ballooning over Part #16.
        underside = 2.6 * MM * (0.5 + 0.5 * np.cos(th - droop)) * (1.0 - 0.50 * t_frac)
        return acc * env + pleats + underside

    # Subtle sleeve placket overlap ridge on the ulnar outer wrist (extends 55 mm up behind the cuff seam).
    placket_overlap = smooth(-0.18, 0.04, dth_placket * ulnar_sign) * smooth(0.32, 0.10, dth_placket * ulnar_sign)
    placket_seam = gauss(dth_placket * ulnar_sign + 0.02, 0.055)

    # Profile in (s, r) monotonically from upper-arm back cap -> folded sleeve tube -> stitched cuff band ->
    # rounded wrist-side hem lip -> tucked inner lining so normals face outward everywhere.
    s_back = -1.58 * L
    r_back = r_elbow_base + 11.0 * MM + np.maximum(drape(s_back, 2.2), -1.4 * MM)
    prof_s, prof_r, prof_shade = [], [], []
    # Recessed interior cap closing the upper sleeve end so a hollow tube can never show through.
    cap_rings = [
        (s_back + 0.024, 0.42 * r_back, 0.12),
        (s_back + 0.018, 0.84 * r_back, 0.18),
        (s_back + 0.004, 0.97 * r_back, 0.45),
    ]
    for sc, rc, sh in cap_rings:
        prof_s.append(np.full_like(th, sc))
        prof_r.append(rc)
        prof_shade.append(np.full_like(th, sh))
    n_cap = len(cap_rings)
    # Upper sleeve tube from upper arm down to the gather seam of the cuff band (52 dense axial rings).
    tube_s = np.linspace(s_back, s_band0 + 0.001, 52)
    for s in tube_s:
        t = (s - s_back) / max(s_band0 - s_back, 1e-3)
        prof_s.append(np.full_like(th, s))
        sm = float(s)
        if sm >= 0.08 * L:
            r_ref = skin_at(sm) + clear
        else:
            r_ref = r_elbow_base
        extra = (11.0 * (1.0 - t) + 2.8 * t) * MM
        # Crisp tucked seam groove right where the gathered forearm fabric meets the structured cuff band.
        seam_tuck = -1.40 * MM * gauss(1.0 - t, 0.018)
        plk_env = smooth(s_band0 - 0.058, s_band0 - 0.012, sm)
        r_tube = (r_ref + extra + np.maximum(drape(s, 2.4), -1.2 * MM)
                  + sleeve_folds(sm, t) + seam_tuck + 1.05 * MM * placket_overlap * plk_env)
        # Keep clearance strictly positive over the forearm skin even in fold valleys.
        r_tube = np.maximum(r_tube, r_ref + 0.45 * MM)
        prof_r.append(r_tube)
        # Subtle fold-valley and cuff-gather seam shading baked smoothly into vertex colors.
        fold_val = sleeve_folds(sm, t)
        sh_ring = 1.0 - 0.13 * np.clip(-fold_val / (3.2 * MM), 0.0, 1.0) - 0.16 * gauss(1.0 - t, 0.016) - 0.12 * placket_seam * plk_env
        prof_shade.append(np.clip(sh_ring, 0.70, 1.0))
    n_tube = len(tube_s)
    # Structured stitched cuff band rising cleanly from the cuff seam (u=0) toward the wrist hem lip (u=1),
    # with tailored cuff thickness, subtle cloth tension, and placket overlap.
    band = np.linspace(0.0, 1.0, 26)
    band_start = n_cap + n_tube
    btn_u_idx = None
    for bi_u, u in enumerate(band):
        s = s_band0 + H * u + tilt * u
        r_loc = skin_at(s) + clear
        # Crisp double-layered cuff shoulder rise at u=0..0.10, clean structured band body, gentle taper to wrist lip.
        rise = smooth(0.0, 0.10, u)
        thick = (1.55 + 1.85 * rise) * MM
        # Subtle tailored cloth tension (gentle single mid-band ripple, never bumpy sausages).
        c_mid = 0.48 + 0.06 * (rid[2] - 0.9)
        thick = thick + 0.45 * MM * rid[1] * gauss(u - c_mid, 0.16)
        thick = thick + 0.55 * pinch * (0.3 + 0.7 * rise) + np.maximum(drape(s, 0.65), -0.35 * MM)
        # Placket overlap step on the outer-ulnar cuff band.
        thick = thick + 1.35 * MM * placket_overlap * rise
        # Taper cleanly toward the wrist lip while keeping realistic ~2.3 mm cuff hem thickness.
        cinch = 1.0 - 0.34 * smooth(0.58, 1.0, u)
        prof_s.append(s)
        prof_r.append(r_loc + thick * cinch)
        seam_ao = 0.13 * gauss(u, 0.055) + 0.12 * placket_seam * rise
        prof_shade.append(np.clip(1.0 - seam_ao, 0.76, 1.0))
        if btn_u_idx is None and u >= 0.48:
            btn_u_idx = band_start + bi_u
    n_band = len(band)
    # Rounded wrist-side hem lip curving over realistic ~1.2 mm hem radius and seating snugly against the wrist skin.
    r_outer_lip = prof_r[-1].copy()
    r_inner_lip = np.maximum(r_lip_skin + 0.25 * MM, r_outer_lip - 2.6 * MM)
    r_mid_lip = 0.5 * (r_outer_lip + r_inner_lip)
    rad_lip = np.maximum(0.5 * (r_outer_lip - r_inner_lip), 0.95 * MM)
    lip_angs = np.linspace(0.0, np.pi, 7)[1:]
    for ang in lip_angs:
        prof_s.append(s_lip + rad_lip * np.sin(ang) * 0.92)
        prof_r.append(r_mid_lip + rad_lip * np.cos(ang))
        # Natural soft turn-in shadow on the cuff hem bevel so the cuff edge reads with tangible cloth thickness.
        prof_shade.append(np.full_like(th, float(1.0 - 0.24 * (ang / np.pi) ** 1.45)))
    # Tucked inner cuff lining extending back inside the sleeve toward the elbow.
    tuck_fracs = np.linspace(0.10, 0.48, 4)
    for idx_t, u in enumerate(tuck_fracs):
        s_t = s_lip - H * u
        r_t_skin = skin_at(s_t)
        prof_s.append(s_t)
        prof_r.append(np.maximum(r_t_skin + 0.20 * MM, r_inner_lip - 0.35 * MM * u))
        prof_shade.append(np.full_like(th, float(0.68 - 0.11 * idx_t)))
    S = np.stack(prof_s, 0)  # (P, T)
    R = np.stack(prof_r, 0)
    P_n, T_n = S.shape
    ct, st = np.cos(th), np.sin(th)
    pts = (E[None, None, :] + S[..., None] * a + (R * ct[None, :])[..., None] * d + (R * st[None, :])[..., None] * l)
    # Fine wrinkles so the cloth is not a turned solid (skip the interior cap and inner lip rings).
    flat = pts.reshape(-1, 3)
    radial = (ct[None, :, None] * d + st[None, :, None] * l) * np.ones((P_n, 1, 1))
    wr = 0.38 * MM * (fbm(flat, 0.013, 77 + side_seed, 3) - 0.5)
    wr[:n_cap * T_n] = 0.0
    wr[(band_start + n_band) * T_n:] = 0.0
    flat = flat + radial.reshape(-1, 3) * wr[:, None]
    # UVs: around the arm and along the profile, in meters of fabric (non-wrapping along v since UV_SPAN = 0.64 m).
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=-1)
    v_m = np.vstack([np.zeros((1, T_n)), np.cumsum(seg, axis=0)]).mean(axis=1)
    circ = float(np.mean(R[band_start:band_start + n_band]) * 2 * np.pi)
    u_m = np.linspace(0, circ, T_n + 1)
    # Grid with a duplicated seam column so UVs do not wrap, plus a center pole closing the recessed cap.
    idx = np.arange(P_n)[:, None] * (T_n + 1) + np.arange(T_n + 1)[None, :]
    flat_g = np.concatenate([flat.reshape(P_n, T_n, 3), flat.reshape(P_n, T_n, 3)[:, :1]], axis=1).reshape(-1, 3)
    uv_g = np.stack(np.meshgrid(u_m, v_m), -1).reshape(-1, 2) / UV_SPAN
    pole_idx = len(flat_g)
    pole_pt = (E + (s_back + 0.026) * a).astype(np.float32)[None, :]
    pole_uv = np.array([[0.5 * circ / UV_SPAN, 0.0]], np.float32)
    flat_g = np.concatenate([flat_g, pole_pt], axis=0)
    uv_g = np.concatenate([uv_g, pole_uv], axis=0)
    quads = []
    for j in range(T_n):
        quads.append((pole_idx, int(idx[0, j + 1]), int(idx[0, j])))
    for i in range(P_n - 1):
        for j in range(T_n):
            q = (idx[i, j], idx[i, j + 1], idx[i + 1, j + 1], idx[i + 1, j])
            quads += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
    tri = np.array(quads, np.int32)
    # Shade weight per vertex: fold/seam AO outside, smooth shadow inside the tucked wrist hem and closed back cap.
    cap_shade = np.ones(len(flat_g), np.float32)
    cap_shade[pole_idx] = 0.10
    for i, sh in enumerate(prof_shade):
        sh_row = np.concatenate([sh, sh[:1]])
        cap_shade[idx[i].ravel()] = sh_row
    # Seat small 3D horn/pearl cuff button on the outer-dorsal/ulnar cuff band right over the placket overlap.
    th_btn = th_placket - ulnar_sign * 0.03
    j_btn = int(np.argmin(np.abs(np.angle(np.exp(1j * (th - th_btn))))))
    btn_s = float(S[btn_u_idx, j_btn])
    btn_r = float(R[btn_u_idx, j_btn])
    btn_nrm = _norm(np.cos(th[j_btn]) * d + np.sin(th[j_btn]) * l)
    btn_tan_b = _norm(np.cross(btn_nrm, a))
    btn_center = E + btn_s * a + (btn_r - 0.25 * MM) * btn_nrm
    btn_pos, btn_tri, btn_uv, btn_shade = _cuff_button_mesh(btn_center, btn_nrm, a, btn_tan_b)
    # Record exact normalized V coordinates of the cuff seam and hem lip (non-wrapping since v_m / UV_SPAN < 1.0).
    v_seam = float(v_m[band_start]) / UV_SPAN
    v_lip = float(v_m[band_start + n_band - 1]) / UV_SPAN
    u_placket = float(((th_placket + np.pi) / (2.0 * np.pi)) * circ) / UV_SPAN
    folds_v = [v_seam, v_seam + 0.008, v_lip - 0.009, v_lip]
    cuff_meta = {"folds_v": folds_v, "v_seam": v_seam, "v_lip": v_lip, "u_placket": u_placket, "circ_u": circ / UV_SPAN}
    button = {"pos": btn_pos, "tri": btn_tri, "uv": btn_uv, "shade": btn_shade}
    return flat_g.astype(np.float32), tri, uv_g.astype(np.float32), cuff_meta, cap_shade, button


def chambray_texture(res, cuff_meta, seed=5):
    """Albedo and normal (0..1 encoded) for a worn blue Oxford/chambray twill with stitched cuff seam & hem; row 0 is v = 0."""
    y, x = np.mgrid[0:res, 0:res].astype(np.float32)
    px_m = UV_SPAN / res
    um, vm = x * px_m, y * px_m
    vn = y / res
    un = x / res
    if isinstance(cuff_meta, dict):
        v_seam = cuff_meta["v_seam"]
        v_lip = cuff_meta["v_lip"]
        folds_v = cuff_meta["folds_v"]
    else:
        folds_v = list(cuff_meta)
        v_seam = folds_v[0]
        v_lip = folds_v[-1]
    period = 0.95 * MM
    twill = lines((um + vm) / period, 0.28)
    rng = np.random.default_rng(seed)
    warp_rows = rng.random(int(res * px_m / (0.32 * MM)) + 2).astype(np.float32)
    weft = warp_rows[(vm / (0.32 * MM)).astype(int)]
    p3 = np.stack([um, vm, np.zeros_like(um)], -1).reshape(-1, 3)
    slub = vnoise(p3 * np.array([1.0, 6.0, 1.0], np.float32), 4.5 * MM, seed).reshape(res, res)
    mottle = fbm(p3, 24 * MM, seed + 1, 3).reshape(res, res)
    # Subtle oblique cloth micro-drape creases in both albedo shadow and normal map.
    ob_crease = fbm(np.stack([um * 0.75 + vm * 0.45, vm * 0.35 - um * 0.55, np.zeros_like(um)], -1).reshape(-1, 3),
                    22 * MM, seed + 11, 3).reshape(res, res)
    navy = np.array((0.16, 0.22, 0.33), np.float32)
    white = np.array((0.78, 0.79, 0.80), np.float32)
    mix = 0.17 + 0.19 * twill + 0.11 * (weft - 0.5) + 0.10 * (slub - 0.5)
    alb = navy[None, None] * (1 - mix[..., None]) + white[None, None] * mix[..., None]
    alb *= (0.91 + 0.16 * mottle + 0.08 * (ob_crease - 0.5))[..., None]
    # Crisp stitched cuff seam shadow right at v_seam and subtle double-needle topstitching along the cuff band edges.
    seam_groove = gauss(vn - v_seam, 0.0028)
    lip_groove = gauss(vn - v_lip, 0.0032)
    stitch_dash = smooth(0.25, 0.45, np.sin(2.0 * np.pi * um / (3.4 * MM)))
    stitch_rows = (gauss(vn - (v_seam + 0.0065), 0.0011) + gauss(vn - (v_lip - 0.0075), 0.0011)) * stitch_dash
    # Subtle pale fabric fade ONLY right on the folded cuff lip and seam shoulder (zero wrap-around up the forearm!).
    wear = np.maximum(0.45 * gauss(vn - (v_seam + 0.003), 0.0035), 0.85 * gauss(vn - v_lip, 0.0038))
    alb = alb * (1 - 0.26 * wear[..., None]) + 0.26 * wear[..., None] * white[None, None]
    alb *= (1.0 - 0.26 * seam_groove - 0.10 * lip_groove)[..., None]
    # Lighter indigo-silver thread dashes along the cuff topstitching rows.
    alb = alb * (1.0 - 0.24 * stitch_rows[..., None]) + 0.24 * stitch_rows[..., None] * np.array((0.58, 0.64, 0.72), np.float32)[None, None]
    alb *= (1.0 - 0.10 * smooth(0.6, 0.85, fbm(p3, 14 * MM, seed + 2, 2).reshape(res, res)))[..., None]
    height = (0.055 * MM * twill + 0.022 * MM * weft + 0.032 * MM * slub
              + 0.34 * MM * (ob_crease - 0.5)
              - 0.42 * MM * seam_groove - 0.18 * MM * lip_groove + 0.16 * MM * stitch_rows)
    gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * px_m)
    gy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / (2 * px_m)
    n = np.stack([-gx, -gy, np.ones_like(gx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return np.clip(alb, 0, 1), n * 0.5 + 0.5
