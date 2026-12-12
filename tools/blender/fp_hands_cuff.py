"""
Rolled work-shirt cuff for the first-person hands (pure numpy, no bpy).

Per arm: a loose sleeve tube from the forearm cut near the elbow down into a band rolled up on the
forearm. The surface follows the measured skin cross-section with a clearance, station by station,
so it never intersects the arm. The texture is a chambray twill in world-scaled UVs.
"""
import numpy as np

from fp_hands_skin import MM, _norm, fbm, gauss, lines, smooth, vnoise

UV_SPAN = 0.36  # meters of fabric per UV unit
N_THETA = 96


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


def cuff_side(pos, used, bones, side, dorsal, rng, cut_frac=0.49):
    E = bones[f"lowerarm01.{side}"][0]
    W = bones[f"wrist.{side}"][0]
    L = float(np.linalg.norm(W - E))
    a = _norm(W - E)
    d = _norm(dorsal - a * np.dot(dorsal, a))
    l = np.cross(a, d)
    s_band0 = cut_frac * L  # elbow-side base of the rolled cuff band
    H = 0.060  # axial length of the rolled cuff band toward the wrist
    th = np.linspace(-np.pi, np.pi, N_THETA, endpoint=False) + np.pi / N_THETA
    # Deterministic gravity-downward drape (palmar side, th = pi) so the dorsal cuff opening sits snugly
    # against both left and right wrists without an asymmetric top-edge shadow gap.
    droop = np.pi
    clear = 0.85 * MM + 0.95 * MM * (0.5 + 0.5 * np.cos(th - droop))
    tilt = 0.0035 * np.sin(th + (0.4 if side == "L" else -0.4))
    s_lip = s_band0 + H + tilt  # true wrist-side cuff opening (~0.72 * L)
    # Sample local forearm/wrist skin radius continuously along s so the cuff tapers cleanly into the wrist.
    def skin_at(s_val):
        sm = float(np.mean(s_val))
        return _skin_radius(pos, used, E, a, d, l, sm - 0.014, sm + 0.014)

    r_elbow = _skin_radius(pos, used, E, a, d, l, 0.06 * L, 0.14 * L)
    r_elbow_base = r_elbow + clear
    r_lip_skin = skin_at(s_lip)
    # Irregular subtle fold ridges and gentle pinch creases where the rolled band bunches.
    ring_n = np.stack([np.cos(th), np.sin(th), np.zeros_like(th)], 1).astype(np.float32) * 0.05
    rid = [0.6 + 0.6 * vnoise(ring_n, 0.022, 30 + k) for k in range(3)]
    pinch = np.zeros_like(th)
    for _ in range(4):
        c = rng.uniform(-np.pi, np.pi)
        dth = np.angle(np.exp(1j * (th - c)))
        pinch -= rng.uniform(0.25, 0.70) * MM * gauss(dth, rng.uniform(0.14, 0.24))
    # Soft cotton: gentle drape folds that wander around the sleeve without bulky steps.
    def drape(s_val, amp):
        q = np.stack([np.cos(th) * 0.05, np.sin(th) * 0.05, np.full_like(th, float(np.mean(s_val)) * 0.8)], 1)
        return amp * MM * (fbm(q, 0.018, 91, 3) - 0.5) * 2.0

    # Profile in (s, r) monotonically from upper-arm back cap -> sleeve tube -> rolled band ->
    # rounded wrist-side hem lip -> tucked inner lining so normals face outward everywhere.
    s_back = -1.18 * L
    r_back = r_elbow_base + 10.0 * MM + np.maximum(drape(s_back, 2.5), -1.5 * MM)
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
        prof_shade.append(sh)
    n_cap = len(cap_rings)
    # Upper sleeve tube from elbow/upper arm down to the elbow-side crease of the rolled cuff.
    tube_s = np.linspace(s_back, s_band0 + 0.002, 22)
    for s in tube_s:
        t = (s - s_back) / max(s_band0 - s_back, 1e-3)
        prof_s.append(np.full_like(th, s))
        sm = float(s)
        if sm >= 0.08 * L:
            r_ref = skin_at(sm) + clear
        else:
            r_ref = r_elbow_base
        extra = (10.0 * (1.0 - t) + 2.4 * t) * MM
        prof_r.append(r_ref + extra + np.maximum(drape(s, 3.0), -1.2 * MM))
        prof_shade.append(1.0)
    n_tube = len(tube_s)
    # Rolled cuff band rising smoothly from elbow-side fold (u=0) toward the wrist-side lip (u=1),
    # tapering cleanly with the forearm/wrist skin radius.
    band = np.linspace(0.0, 1.0, 22)
    band_start = n_cap + n_tube
    for u in band:
        s = s_band0 + H * u + tilt * u
        r_loc = skin_at(s) + clear
        # Smooth rise at elbow-side tuck (u near 0), subtle mid-band cloth ripples, clean tapered hug into wrist lip (u=1).
        rise = smooth(0.0, 0.14, u)
        thick = (1.6 + 1.25 * rise) * MM
        for k, c in enumerate((0.28, 0.62)):
            c_th = c + 0.08 * (rid[(k + 2) % 3] - 0.9)
            thick = thick + 0.95 * MM * rid[k + 1] * gauss(u - c_th, 0.07 + 0.03 * rid[k])
        thick = thick - 0.45 * MM * gauss(u - 0.45, 0.08) + pinch * (0.4 + 0.6 * rise) + np.maximum(drape(s, 1.0), -0.5 * MM)
        # Gently cinch the last 38% toward the wrist lip so flannel and chambray cuffs hug cleanly into the wrist.
        cinch = 1.0 - 0.46 * smooth(0.62, 1.0, u)
        prof_s.append(s)
        prof_r.append(r_loc + thick * cinch)
        prof_shade.append(1.0)
    n_band = len(band)
    # Rounded wrist-side hem lip curving smoothly over a ~1.1 mm radius and seating snugly against the skin with zero shadow seam.
    r_outer_lip = prof_r[-1].copy()
    r_inner_lip = np.maximum(r_lip_skin + 0.25 * MM, r_outer_lip - 2.4 * MM)
    r_mid_lip = 0.5 * (r_outer_lip + r_inner_lip)
    rad_lip = np.maximum(0.5 * (r_outer_lip - r_inner_lip), 0.85 * MM)
    lip_angs = np.linspace(0.0, np.pi, 7)[1:]
    for ang in lip_angs:
        prof_s.append(s_lip + rad_lip * np.sin(ang) * 0.90)
        prof_r.append(r_mid_lip + rad_lip * np.cos(ang))
        # Very soft warm turn-in shading so the cuff edge reads as fabric wrapping onto skin without a cool grey seam.
        prof_shade.append(float(1.0 - 0.12 * (ang / np.pi) ** 1.6))
    # Tucked inner cuff lining extending back inside the sleeve toward the elbow.
    tuck_fracs = np.linspace(0.10, 0.48, 4)
    for idx_t, u in enumerate(tuck_fracs):
        s_t = s_lip - H * u
        r_t_skin = skin_at(s_t)
        prof_s.append(s_t)
        prof_r.append(np.maximum(r_t_skin + 0.20 * MM, r_inner_lip - 0.35 * MM * u))
        prof_shade.append(float(0.80 - 0.10 * idx_t))
    S = np.stack(prof_s, 0)  # (P, T)
    R = np.stack(prof_r, 0)
    P_n, T_n = S.shape
    ct, st = np.cos(th), np.sin(th)
    pts = (E[None, None, :] + S[..., None] * a + (R * ct[None, :])[..., None] * d + (R * st[None, :])[..., None] * l)
    # Fine wrinkles so the cloth is not a turned solid (skip the interior cap and inner lip rings).
    flat = pts.reshape(-1, 3)
    radial = (ct[None, :, None] * d + st[None, :, None] * l) * np.ones((P_n, 1, 1))
    wr = 0.35 * MM * (fbm(flat, 0.012, 77, 3) - 0.5)
    wr[:n_cap * T_n] = 0.0
    wr[(band_start + n_band) * T_n:] = 0.0
    flat = flat + radial.reshape(-1, 3) * wr[:, None]
    # UVs: around the arm and along the profile, in meters of fabric.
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
    # Shade weight per vertex: 1.0 outside, smooth shadow inside the tucked wrist hem and closed back cap.
    cap_shade = np.ones(len(flat_g), np.float32)
    cap_shade[pole_idx] = 0.10
    for i, sh in enumerate(prof_shade):
        cap_shade[idx[i].ravel()] = sh
    folds_v = [float(v_m[band_start + int(round(c * (n_band - 1)))]) / UV_SPAN for c in (0.04, 0.32, 0.66, 0.98)]
    return flat_g.astype(np.float32), tri, uv_g.astype(np.float32), folds_v, cap_shade


def chambray_texture(res, folds_v, seed=5):
    """Albedo and normal (0..1 encoded) for a worn blue chambray twill; row 0 is v = 0."""
    y, x = np.mgrid[0:res, 0:res].astype(np.float32)
    px_m = UV_SPAN / res
    um, vm = x * px_m, y * px_m
    period = 0.9 * MM
    twill = lines((um + vm) / period, 0.28)
    rng = np.random.default_rng(seed)
    warp_rows = rng.random(int(res * px_m / (0.3 * MM)) + 2).astype(np.float32)
    weft = warp_rows[(vm / (0.3 * MM)).astype(int)]
    p3 = np.stack([um, vm, np.zeros_like(um)], -1).reshape(-1, 3)
    slub = vnoise(p3 * np.array([1.0, 6.0, 1.0], np.float32), 4 * MM, seed).reshape(res, res)
    mottle = fbm(p3, 20 * MM, seed + 1, 3).reshape(res, res)
    navy = np.array((0.16, 0.22, 0.33), np.float32)
    white = np.array((0.78, 0.79, 0.80), np.float32)
    mix = 0.17 + 0.20 * twill + 0.12 * (weft - 0.5) + 0.10 * (slub - 0.5)
    alb = navy[None, None] * (1 - mix[..., None]) + white[None, None] * mix[..., None]
    alb *= (0.92 + 0.16 * mottle)[..., None]
    wear = np.zeros((res, res), np.float32)
    for fv in folds_v:
        wear = np.maximum(wear, gauss((y / res) - (fv % 1.0), 0.004))
    alb = alb * (1 - 0.35 * wear[..., None]) + 0.35 * wear[..., None] * white[None, None]
    alb *= (1.0 - 0.10 * smooth(0.6, 0.85, fbm(p3, 12 * MM, seed + 2, 2).reshape(res, res)))[..., None]
    height = 0.05 * MM * twill + 0.02 * MM * weft + 0.03 * MM * slub
    gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * px_m)
    gy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / (2 * px_m)
    n = np.stack([-gx, -gy, np.ones_like(gx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return np.clip(alb, 0, 1), n * 0.5 + 0.5
