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


def cuff_side(pos, used, bones, side, dorsal, rng, cut_frac=0.42):
    E = bones[f"lowerarm01.{side}"][0]
    W = bones[f"wrist.{side}"][0]
    L = float(np.linalg.norm(W - E))
    a = _norm(W - E)
    d = _norm(dorsal - a * np.dot(dorsal, a))
    l = np.cross(a, d)
    s_cut = cut_frac * L
    r_skin = _skin_radius(pos, used, E, a, d, l, s_cut, s_cut + 0.07)
    th = np.linspace(-np.pi, np.pi, N_THETA, endpoint=False) + np.pi / N_THETA
    droop = rng.uniform(0, 2 * np.pi)
    clear = 3.0 * MM + 3.5 * MM * (0.5 + 0.5 * np.cos(th - droop))
    tilt = 0.009 * np.sin(th + rng.uniform(0, 2 * np.pi))
    s_low = s_cut + 0.012 + tilt  # wrist-side lip of the roll
    H = 0.058
    base = r_skin + clear
    # Irregular fold ridges and pinch creases where the roll bunches.
    ring_n = np.stack([np.cos(th), np.sin(th), np.zeros_like(th)], 1).astype(np.float32) * 0.05
    rid = [0.6 + 0.8 * vnoise(ring_n, 0.02, 30 + k) for k in range(3)]
    pinch = np.zeros_like(th)
    for _ in range(4):
        c = rng.uniform(-np.pi, np.pi)
        dth = np.angle(np.exp(1j * (th - c)))
        pinch -= rng.uniform(0.4, 1.2) * MM * gauss(dth, rng.uniform(0.10, 0.20))
    # Soft cotton: the sleeve drapes and buckles in folds that wander around the arm and along it.
    def drape(s_val, amp):
        q = np.stack([np.cos(th) * 0.05, np.sin(th) * 0.05, np.full_like(th, float(np.mean(s_val)) * 0.8)], 1)
        return amp * MM * (fbm(q, 0.016, 91, 3) - 0.5) * 2.0

    # Profile in (s, r) per angle: recessed interior back cap, extended elbow/upper-arm sleeve tube,
    # roll top, outer band with folds, lip, and wrist-side inner face.
    r_elbow = _skin_radius(pos, used, E, a, d, l, 0.06 * L, 0.14 * L)
    r_elbow_base = np.maximum(base, r_elbow + clear)
    s_back = -1.18 * L
    r_back = r_elbow_base + 11.0 * MM + np.maximum(drape(s_back, 3.0), -2.0 * MM)
    prof_s, prof_r = [], []
    # Recessed interior cap closing the upper sleeve end so a hollow tube can never show through.
    cap_rings = [
        (s_back + 0.024, 0.42 * r_back),
        (s_back + 0.018, 0.84 * r_back),
        (s_back + 0.004, 0.97 * r_back),
    ]
    for sc, rc in cap_rings:
        prof_s.append(np.full_like(th, sc))
        prof_r.append(rc)
    n_cap = len(cap_rings)
    tube_s = np.linspace(s_back, s_low + H - 0.004, 24)
    for s in tube_s:
        t = (s - s_back) / max(s_low.mean() + H - s_back, 1e-3)
        prof_s.append(np.full_like(th, s) if np.ndim(s) == 0 else s)
        # The arm widens toward the elbow; past the forearm skin cut, hold the measured elbow radius.
        sm = float(np.mean(s))
        if sm >= 0.08 * L:
            r_loc = _skin_radius(pos, used, E, a, d, l, sm - 0.015, sm + 0.015)
            r_ref = np.maximum(base, r_loc + clear)
        else:
            r_ref = r_elbow_base
        prof_r.append(r_ref + (11.0 - 7.0 * t) * MM + np.maximum(drape(s, 3.8), -2.0 * MM))
    band = np.linspace(1.0, 0.0, 22)
    for u in band:
        s = s_low + H * u
        thick = 5.0 * MM + 1.5 * MM * rid[0] * gauss(u - 0.97, 0.05) * 1.6
        for k, c in enumerate((0.36, 0.68)):
            c_th = c + 0.10 * (rid[(k + 2) % 3] - 1.0)
            thick = thick + 2.6 * MM * rid[k + 1] * gauss(u - c_th, 0.05 + 0.03 * rid[k])
        thick = thick - 1.2 * MM * gauss(u - 0.52, 0.06) + pinch + np.maximum(drape(s, 2.0), -1.0 * MM)
        prof_s.append(s)
        prof_r.append(base + thick)
    for ang in np.linspace(0.0, np.pi, 7)[1:]:
        rad = 3.0 * MM
        prof_s.append(s_low - rad * np.sin(ang) * 0.9)
        prof_r.append(base + 2.5 * MM + pinch * 0.5 + rad * np.cos(ang) - 0.5 * MM)
    for u in np.linspace(0.08, 0.35, 4):
        prof_s.append(s_low + H * u)
        prof_r.append(np.maximum(base - 1.5 * MM, r_skin + 1.0 * MM))
    S = np.stack(prof_s, 0)  # (P, T)
    R = np.stack(prof_r, 0)
    # Under the rolled band the sleeve tube must stay inside it, or it shows through as dark patches.
    n_tube, n_band = len(tube_s), len(band)
    band_start = n_cap + n_tube
    lim = R[band_start:band_start + n_band].min(axis=0) - 1.5 * MM
    under = S[n_cap:band_start] > S[band_start + n_band - 1][None, :] - 0.004
    R[n_cap:band_start] = np.where(under, np.minimum(R[n_cap:band_start], lim[None, :]), R[n_cap:band_start])
    P_n, T_n = S.shape
    ct, st = np.cos(th), np.sin(th)
    pts = (E[None, None, :] + S[..., None] * a + (R * ct[None, :])[..., None] * d + (R * st[None, :])[..., None] * l)
    # Fine wrinkles so the cloth is not a turned solid (skip the interior cap rings).
    flat = pts.reshape(-1, 3)
    radial = (ct[None, :, None] * d + st[None, :, None] * l) * np.ones((P_n, 1, 1))
    wr = 0.5 * MM * (fbm(flat, 0.012, 77, 3) - 0.5)
    wr[:n_cap * T_n] = 0.0
    flat = flat + radial.reshape(-1, 3) * wr[:, None]
    # UVs: around the arm and along the profile, in meters of fabric.
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=-1)
    v_m = np.vstack([np.zeros((1, T_n)), np.cumsum(seg, axis=0)]).mean(axis=1)
    circ = float(np.mean(R[-12:]) * 2 * np.pi)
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
    # Shade weight per vertex: 1.0 outside, down to 0.12 inside the closed dark back cap.
    cap_shade = np.ones(len(flat_g), np.float32)
    cap_shade[pole_idx] = 0.10
    cap_shade[idx[0].ravel()] = 0.12
    cap_shade[idx[1].ravel()] = 0.18
    cap_shade[idx[2].ravel()] = 0.45
    folds_v = [float(v_m[band_start + int(round((1 - c) * (n_band - 1)))]) / UV_SPAN for c in (0.97, 0.68, 0.36)] + [float(v_m[band_start + n_band - 1]) / UV_SPAN]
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
