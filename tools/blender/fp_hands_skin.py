"""
Skin detail for the first-person hands, painted in the hands' own atlas from the 3D surface.

Pure numpy, no bpy. Every atlas texel is mapped back to its 3D bind-pose position and normal, and
each detail is a function of that position in a per-hand anatomical frame built from the finger,
metacarpal, wrist and forearm bones. Details therefore stay continuous across UV seams.

Large relief (veins, extensor tendons, knuckle heads) displaces the mesh. Everything finer (joint
creases, palm lines, crosshatch, pores, nail anatomy) goes into the normal map, together with the
part of the large relief that the mesh is too coarse to hold. All lengths are meters.
"""
import numpy as np

MM = 0.001
GRIME = np.array((0.15, 0.13, 0.115), np.float32)
DRY = np.array((0.86, 0.81, 0.77), np.float32)

# ---------------------------------------------------------------------------
# Noise
# ---------------------------------------------------------------------------
_TABLE = np.random.default_rng(1234).random(128 ** 3).astype(np.float32)


def vnoise(p, scale, seed=0):
    """Smooth value noise in [0, 1] at feature size `scale` (meters); p is (N, 3)."""
    out = np.empty(len(p), np.float32)
    off = np.array([seed * 17.31, seed * 5.77, seed * 11.13], np.float64)
    for c0 in range(0, len(p), 1 << 21):
        q = p[c0:c0 + (1 << 21)].astype(np.float64) / scale + off
        i = np.floor(q)
        f = (q - i).astype(np.float32)
        w = f * f * (3.0 - 2.0 * f)
        i = i.astype(np.int64)
        acc = np.zeros(len(q), np.float32)
        for dx in (0, 1):
            wx = w[:, 0] if dx else 1.0 - w[:, 0]
            ix = ((i[:, 0] + dx) & 127) << 14
            for dy in (0, 1):
                wy = w[:, 1] if dy else 1.0 - w[:, 1]
                iy = ((i[:, 1] + dy) & 127) << 7
                for dz in (0, 1):
                    wz = w[:, 2] if dz else 1.0 - w[:, 2]
                    acc += wx * wy * wz * _TABLE[ix | iy | ((i[:, 2] + dz) & 127)]
        out[c0:c0 + len(q)] = acc
    return out


def fbm(p, scale, seed=0, octaves=3):
    tot, amp, norm = np.zeros(len(p), np.float32), 1.0, 0.0
    for o in range(octaves):
        tot += amp * vnoise(p, scale / (2.0 ** o), seed + 31 * o)
        norm += amp
        amp *= 0.5
    return tot / norm


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def gauss(d, w):
    return np.exp(-(d / w) ** 2)


def lines(phase, width):
    """Thin periodic lines: 1 on the line, 0 between; width is a fraction of the period."""
    return np.exp(-(((phase % 1.0) - 0.5) / width) ** 2)


def _norm(v):
    return v / max(float(np.linalg.norm(v)), 1e-9)


def _rows_norm(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


# ---------------------------------------------------------------------------
# Anatomical frame
# ---------------------------------------------------------------------------
def hand_model(bones, side, pos, nails):
    """Bones as {name: (head, tail)}; side "L" or "R". Builds segments, joints and nail extents."""
    g = lambda n: bones[f"{n}.{side}"]
    sel = (pos[:, 0] > 0) == (side == "L")
    W, E = g("wrist")[0], g("lowerarm01")[0]
    I, M3, Pk = g("finger2-1")[0], g("finger3-1")[0], g("finger5-1")[0]
    along = _norm(M3 - W)
    lat = _norm((I - Pk) - along * np.dot(I - Pk, along))
    dorsal = _norm(np.cross(along, lat))
    nail_v = pos[sel & (nails > 0.5)]

    def finger_hinge(f):
        """Flexion axis of a finger, from the side of its distal bone that carries the nail."""
        h3, t3 = g(f"finger{f}-3")
        a3 = _norm(t3 - h3)
        dists = []
        for ff in range(1, 6):
            hh, tt = g(f"finger{ff}-3")
            aa = _norm(tt - hh)
            s = np.clip((nail_v - hh) @ aa, 0, np.linalg.norm(tt - hh))
            dists.append(np.linalg.norm(nail_v - hh - s[:, None] * aa, axis=1))
        mine = nail_v[np.argmin(np.array(dists), axis=0) == f - 1]
        c = mine.mean(axis=0) - h3
        d3 = _norm(c - a3 * np.dot(c, a3))
        return _norm(np.cross(a3, d3)), d3, mine

    # The proximal phalanges are close to the plane of the hand; their nail-side direction fixes
    # which side of the hand is the back.
    prox_d = np.mean([np.cross(finger_hinge(f)[0], _norm(g(f"finger{f}-1")[1] - g(f"finger{f}-1")[0]))
                      for f in range(2, 6)], axis=0)
    if np.dot(prox_d, dorsal) < 0:
        dorsal = -dorsal
    m = {"W": W, "E": E, "L_fa": float(np.linalg.norm(W - E)), "side": side, "along": along, "lat": lat, "dorsal": dorsal,
         "hw": float(np.linalg.norm(I - Pk)), "hl": float(np.linalg.norm(M3 - W)),
         "c": float(np.dot(0.5 * (I + Pk) - W, lat)), "segs": [], "fingers": {}, "joints": []}

    def seg(h, t, d, n, f, k, kind):
        a = t - h
        L = float(np.linalg.norm(a))
        a = a / L
        d = _norm(d - a * np.dot(d, a))
        m["segs"].append({"h": h, "a": a, "L": L, "d": d, "n": _norm(np.cross(a, d)) if n is None else n,
                          "f": f, "k": k, "kind": kind})

    fa = _norm(W - E)
    seg(E, W, dorsal, None, 0, 0, "forearm")
    seg(W, g("wrist")[1], dorsal, None, 0, 0, "wrist")
    for i in range(1, 5):
        h, t = g(f"metacarpal{i}")
        seg(h, t, dorsal, None, i + 1, 0, "meta")
    side_v = pos[sel]
    for f in range(1, 6):
        h3, t3 = g(f"finger{f}-3")
        a3 = _norm(t3 - h3)
        hinge, d3, mine = finger_hinge(f)
        for k in (1, 2, 3):
            h, t = g(f"finger{f}-{k}")
            a = _norm(t - h)
            seg(h, t, np.cross(hinge, a), hinge, f, k, "finger")
        x = (mine - h3) @ hinge
        s = (mine - h3) @ a3
        near = side_v[np.linalg.norm(np.cross(side_v - h3, a3), axis=1) < 0.012]
        s_tip = float(((near - h3) @ a3).max())
        lo_x, hi_x = np.percentile(x, 3), np.percentile(x, 97)
        m["fingers"][f] = {"h3": h3, "a3": a3, "d3": d3, "n": hinge, "x0": 0.5 * (lo_x + hi_x),
                           "hw": 0.5 * (hi_x - lo_x), "s0": float(np.percentile(s, 2)),
                           "s1": float(np.percentile(s, 99.5)), "tip": s_tip}
    segs = m["segs"]
    idx = lambda f, k: next(i for i, s in enumerate(segs) if s["f"] == f and s["k"] == k and s["kind"] == "finger")
    meta = lambda f: next(i for i, s in enumerate(segs) if s["f"] == f and s["kind"] == "meta")
    for f in range(2, 6):
        m["joints"].append({"kind": "mcp", "f": f, "segs": (meta(f), idx(f, 1))})
        m["joints"].append({"kind": "pip", "f": f, "segs": (idx(f, 1), idx(f, 2))})
        m["joints"].append({"kind": "dip", "f": f, "segs": (idx(f, 2), idx(f, 3))})
    m["joints"].append({"kind": "tmcp", "f": 1, "segs": (idx(1, 1), idx(1, 2))})
    m["joints"].append({"kind": "tip_ip", "f": 1, "segs": (idx(1, 2), idx(1, 3))})
    for j in m["joints"]:
        sa, sb = segs[j["segs"][0]], segs[j["segs"][1]]
        j["J"] = sb["h"]
        j["a"] = _norm(sa["a"] + sb["a"])
        j["d"] = _norm(sa["d"] + sb["d"])
        j["n"] = sb["n"]
        j["L"] = sb["L"]
    m["fa"] = fa
    return m


def frame(P, N, m):
    """Per-point coordinates in a hand model: nearest bone segment and hand-plane coordinates."""
    best = np.full(len(P), np.inf, np.float32)
    sid = np.zeros(len(P), np.int32)
    for i, s in enumerate(m["segs"]):
        t = np.clip((P - s["h"]) @ s["a"], 0.0, s["L"])
        d = np.linalg.norm(P - s["h"] - t[:, None] * s["a"], axis=1)
        if s["kind"] == "forearm":
            d = d + 0.004  # prefer hand bones at the wrist
        better = d < best
        best[better] = d[better]
        sid[better] = i
    A = np.array([s["a"] for s in m["segs"]], np.float32)[sid]
    Hh = np.array([s["h"] for s in m["segs"]], np.float32)[sid]
    D = np.array([s["d"] for s in m["segs"]], np.float32)[sid]
    Nn = np.array([s["n"] for s in m["segs"]], np.float32)[sid]
    rel = P - Hh
    s_ax = np.einsum("ij,ij->i", rel, A)
    r = _rows_norm(rel - s_ax[:, None] * A)
    rel_w = P - m["W"]
    return {
        "sid": sid, "s": s_ax, "cosd": np.einsum("ij,ij->i", r, D), "sinl": np.einsum("ij,ij->i", r, Nn),
        "fd": np.einsum("ij,ij->i", N, D),
        "kind": np.array([{"forearm": 0, "wrist": 1, "meta": 2, "finger": 3}[s["kind"]] for s in m["segs"]])[sid],
        "f": np.array([s["f"] for s in m["segs"]])[sid], "k": np.array([s["k"] for s in m["segs"]])[sid],
        "x": rel_w @ m["lat"], "y": rel_w @ m["along"], "hd": N @ m["dorsal"],
    }


def _polyline_dist(x, y, pts):
    best = np.full(len(x), np.inf, np.float32)
    tpos = np.zeros(len(x), np.float32)
    acc = 0.0
    total = sum(float(np.hypot(*(pts[i + 1] - pts[i]))) for i in range(len(pts) - 1))
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        ab = b - a
        L2 = float(ab @ ab)
        t = np.clip(((x - a[0]) * ab[0] + (y - a[1]) * ab[1]) / L2, 0.0, 1.0)
        d = np.hypot(x - a[0] - t * ab[0], y - a[1] - t * ab[1])
        better = d < best
        best[better] = d[better]
        tpos[better] = (acc + t[better] * np.sqrt(L2)) / total
        acc += np.sqrt(L2)
    return best, tpos


def _spline(pts, rng, jitter, n=12):
    """Jitter control points, then Catmull-Rom them into a dense polyline."""
    p = np.array(pts, np.float64)
    p[1:-1] += rng.normal(0.0, jitter, p[1:-1].shape)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(p) - 2):
        for t in np.linspace(0, 1, n, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p[i]) + (-p[i - 1] + p[i + 1]) * t + (2 * p[i - 1] - 5 * p[i] + 4 * p[i + 1] - p[i + 2]) * t2
                              + (-p[i - 1] + 3 * p[i] - 3 * p[i + 1] + p[i + 2]) * t3))
    out.append(p[-2])
    return np.array(out)


def _to_m(m, pts):
    """Normalized hand-plane points (pinky -1 .. index +1, wrist 0 .. knuckles 1) to meters."""
    pts = np.array(pts, np.float64)
    return np.stack([m["c"] + pts[:, 0] * m["hw"] * 0.5, pts[:, 1] * m["hl"]], axis=1)


def _veins(m, rng):
    """Dorsal venous network as (polyline_m, sigma, height) in hand-plane meters."""
    J = lambda pts, j=0.02: _spline(_to_m(m, pts), rng, j * m["hl"])
    arch_y = 0.40 + rng.uniform(-0.05, 0.05)
    out = [
        (J([(0.85, 0.58), (0.35, arch_y + 0.02), (-0.15, arch_y - 0.03), (-0.65, arch_y + 0.06), (-1.0, 0.40)]), 3.1 * MM, 1.8 * MM),
        (J([(0.85, 0.58), (1.0, 0.28), (1.02, -0.05), (0.92, -0.6), (0.85, -1.2), (0.70, -2.2)]), 3.3 * MM, 1.9 * MM),
        (J([(-1.0, 0.40), (-1.02, 0.05), (-0.85, -0.6), (-0.95, -1.3), (-0.80, -2.2)]), 3.1 * MM, 1.6 * MM),
        (J([(0.05, arch_y - 0.02), (0.15, 0.12), (0.30, -0.25), (0.20, -0.8), (0.35, -1.4), (0.15, -2.2)]), 3.2 * MM, 1.8 * MM),
        (J([(0.30, -0.25), (0.65, -0.55), (0.88, -0.9)]), 2.3 * MM, 1.0 * MM),
        (J([(0.20, -0.8), (-0.25, -1.1), (-0.55, -1.6), (-0.85, -1.9)]), 2.4 * MM, 1.0 * MM),
    ]
    for u0, u1 in ((0.48, 0.52), (0.0, -0.05), (-0.48, -0.55)):
        y0 = arch_y + 0.02
        out.append((J([(u0, y0), (0.5 * (u0 + u1) + rng.uniform(-0.06, 0.06), 0.62), (u1, 0.84)], 0.02), 2.3 * MM, 0.85 * MM))
    return out


# ---------------------------------------------------------------------------
# Relief and paint
# ---------------------------------------------------------------------------
def big_relief(P, N, fr, m, veins):
    """Veins, extensor tendons and knuckle heads (meters, outward). Returns (height, vein_mask)."""
    h = np.zeros(len(P), np.float32)
    on_hand = (fr["kind"] < 3) | ((fr["kind"] == 3) & (fr["k"] == 1) & (fr["s"] < 0.006))
    face_up = smooth(0.05, 0.55, fr["hd"])
    x, y = fr["x"], fr["y"]
    vm = np.zeros(len(P), np.float32)
    for k, (pts, sig, amp) in enumerate(veins):
        d, t = _polyline_dist(x, y, pts)
        near = d < 4 * sig
        if not near.any():
            continue
        wob = 0.55 + 0.45 * vnoise(P[near], 9 * MM, 50 + k)
        taper = smooth(0.0, 0.08, t[near]) * smooth(1.0, 0.85, t[near]) if k >= 6 else 1.0
        prof = gauss(d[near], sig) * wob * taper
        vm[near] = np.maximum(vm[near], prof)
        h[near] += amp * prof
    # Soft union, so crossing veins merge instead of cutting a crease where they meet.
    h = 2.4 * MM * np.tanh(1.25 * h / (2.4 * MM))
    hl, hw = m["hl"], m["hw"]
    tendon = np.zeros(len(P), np.float32)
    lines_t = []
    for f, sc in ((2, 0.8), (3, 1.0), (4, 0.85), (5, 0.6)):
        Jt = next(s["h"] for s in m["segs"] if s["f"] == f and s["k"] == 1 and s["kind"] == "finger") - m["W"]
        mx, my = float(Jt @ m["lat"]), float(Jt @ m["along"])
        wx = m["c"] + 0.35 * (mx - m["c"])
        lines_t.append(np.array([(wx, 0.08 * hl), (mx, my - 0.01)]))
        d, t = _polyline_dist(x, y, lines_t[-1])
        tendon = np.maximum(tendon, sc * gauss(d, 3.4 * MM) * smooth(0.0, 0.6, t) * smooth(1.0, 0.92, t))
    # Soft tissue (the interosseous muscles) fills the valleys between the metacarpals, so the back of
    # the hand is a gently domed surface rather than four grooves.
    fill = np.zeros(len(P), np.float32)
    for a, b in zip(lines_t[:-1], lines_t[1:]):
        mid = 0.5 * (a + b)
        gap = float(np.linalg.norm(a[1] - b[1]))
        d, t = _polyline_dist(x, y, mid)
        fill = np.maximum(fill, gauss(d, 0.32 * gap) * smooth(0.05, 0.35, t) * smooth(1.0, 0.8, t))
    Jt = next(s["h"] for s in m["segs"] if s["f"] == 1 and s["k"] == 2) - m["W"]
    d, t = _polyline_dist(x, y, np.array([(m["c"] + 0.42 * hw, -0.05 * hl), (float(Jt @ m["lat"]), float(Jt @ m["along"]))]))
    tendon = np.maximum(tendon, 0.9 * gauss(d, 2.0 * MM) * smooth(0.0, 0.4, t) * smooth(1.0, 0.85, t))
    h += 1.08 * MM * tendon * on_hand  # sculpted extensor tendon relief when gripping
    h += 0.28 * MM * fill * on_hand
    knuck = np.zeros(len(P), np.float32)
    for j in m["joints"]:
        if j["kind"] not in ("mcp", "pip"):
            continue
        rel = P - j["J"]
        dist = np.linalg.norm(rel, axis=1)
        up = smooth(0.1, 0.6, _rows_norm(rel) @ j["d"])
        sig, amp = (8.5 * MM, 0.68 * MM) if j["kind"] == "mcp" else (6.0 * MM, 0.24 * MM)
        knuck = np.maximum(knuck, amp * gauss(dist, sig) * up)
    h += knuck
    h *= face_up * 0.35 + 0.65 * smooth(-0.1, 0.4, fr["hd"])
    vm *= face_up
    return 0.72 * h * (fr["kind"] != 3) + knuck * (fr["kind"] == 3), vm


FOLD_DEPTH = {"mcp": 0.28, "pip": 0.36, "dip": 0.18, "tmcp": 0.22, "tip_ip": 0.22}  # mm, crisp dorsal folds without lumpy pinching under flexion
CREASE_OFFS = lambda j: {"mcp": [0.30 * j["L"]], "pip": [-0.9 * MM, 0.8 * MM], "dip": [-0.4 * MM], "tmcp": [0.0, 1.4 * MM],
                         "tip_ip": [0.0]}[j["kind"]]


def _knuckle_field(p, j, ji, seed):
    """Coordinates of points around a joint: along the bone (u), around it (wlat), ring radius (ell) and masks."""
    rel = p - j["J"]
    sj = rel @ j["a"]
    r = _rows_norm(rel - sj[:, None] * j["a"])
    cd, sl = r @ j["d"], r @ j["n"]
    kind = j["kind"]
    ext = {"mcp": 9.5, "pip": 7.5, "dip": 4.8, "tmcp": 6.5, "tip_ip": 6.0}[kind] * MM
    lam = {"mcp": 1.45, "pip": 1.0, "dip": 0.85, "tmcp": 1.25, "tip_ip": 0.95}[kind] * MM
    center = {"mcp": 1.0, "pip": 0.5, "dip": 0.3, "tmcp": 0.5, "tip_ip": 0.4}[kind] * MM
    # Every joint differs: ring spacing, extent (so the ring count) and depth.
    jr = np.random.default_rng(seed * 101 + ji)
    lam, ext, dv = lam * jr.uniform(0.85, 1.25), ext * jr.uniform(0.85, 1.15), jr.uniform(0.75, 1.15)
    rad = np.linalg.norm(rel - sj[:, None] * j["a"], axis=1)
    u = sj - center
    wlat = np.arcsin(np.clip(sl, -1.0, 1.0)) * rad
    ell = np.sqrt(u * u + (0.5 * wlat) ** 2)
    warp = 1.1 * vnoise(p, 2.4 * MM, seed + ji) + 0.4 * vnoise(p, 0.9 * MM, seed + 40 + ji)
    side = smooth(0.0, 0.45, cd) * smooth(0.98, 0.75, np.abs(sl))
    env = smooth(ext, 0.55 * ext, ell) * smooth(0.8 * MM, 3.2 * MM, ell) * side
    # Deep folds: every second fine ring, sharp valleys between rounded bunches of skin.
    ph = 0.5 * (ell / lam + warp)
    valley = (1.0 - np.abs(np.sin(np.pi * ph))) ** 2
    genv = smooth(1.05 * ext, 0.6 * ext, ell) * smooth(1.2 * MM, 3.0 * MM, ell) * side
    genv = genv * (0.35 + 0.95 * vnoise(p, 2.2 * MM, seed + 170 + ji)) * smooth(0.15, 0.42, vnoise(p, 2.8 * MM, seed + 180 + ji))
    return {"rel": rel, "sj": sj, "cd": cd, "sl": sl, "u": u, "wlat": wlat, "ell": ell, "lam": lam, "warp": warp,
            "amp": 0.35 + 0.9 * vnoise(p, 1.3 * MM, seed + 60 + ji), "brk": smooth(0.22, 0.48, vnoise(p, 2.2 * MM, seed + 80 + ji)),
            "env": env, "valley": valley, "genv": genv, "dv": dv}


def fold_relief(P, fr, m, seed):
    """Deep knuckle folds, knuckle pads and the main finger flexion creases, for the mesh (meters, outward)."""
    h = np.zeros(len(P), np.float32)
    for ji, j in enumerate(m["joints"]):
        on = np.isin(fr["sid"], j["segs"])
        if not on.any():
            continue
        idx = np.nonzero(on)[0]
        p = P[idx]
        kf = _knuckle_field(p, j, ji, seed)
        hh = -FOLD_DEPTH[j["kind"]] * MM * kf["dv"] * kf["genv"] * (kf["valley"] - 0.3)
        if j["kind"] != "mcp":
            hh += 0.12 * MM * gauss(kf["ell"], 2.4 * MM) * smooth(0.0, 0.45, kf["cd"])
        pal = smooth(0.0, 0.35, -kf["cd"]) * smooth(0.92, 0.55, np.abs(kf["sl"]))
        for oi, o in enumerate(CREASE_OFFS(j)):
            wig = 0.7 * MM * (vnoise(p, 3.5 * MM, seed + 120 + ji * 3 + oi) - 0.5)
            d = kf["sj"] - o - 0.9 * MM * kf["sl"] ** 2 - wig
            hh -= 0.18 * MM * pal * (gauss(d, 0.55 * MM) - 0.35 * gauss(d, 1.6 * MM))
        h[idx] += hh
    # Subtle transverse folds along the backs of the first two finger segments.
    fz, val, env = _finger_folds(P, fr, m, seed)
    h[fz] -= 0.08 * MM * env * (val - 0.3)
    return h


def _finger_folds(P, fr, m, seed):
    """Transverse folds on the backs of the first two finger segments, strongest at the joints."""
    fz = (fr["kind"] == 3) & (fr["k"] <= 2)
    L = np.array([sg["L"] for sg in m["segs"]], np.float32)[fr["sid"][fz]]
    s_ax, k1 = fr["s"][fz], fr["k"][fz] == 1
    # Segment 1 runs from the big knuckle to the middle joint, segment 2 from the middle to the end joint.
    near = np.where(k1, np.maximum(gauss(L - s_ax, 5.0 * MM), 0.5 * gauss(s_ax, 4.0 * MM)),
                    np.maximum(gauss(s_ax, 5.0 * MM), 0.7 * gauss(L - s_ax, 3.5 * MM)))
    p, sl = P[fz], fr["sinl"][fz]
    ph = fr["s"][fz] / (1.9 * MM) + 1.1 * vnoise(p, 3.2 * MM, seed + 190) + 0.6 * sl * sl
    val = (1.0 - np.abs(np.sin(np.pi * ph))) ** 2
    env = smooth(0.1, 0.5, fr["cosd"][fz]) * smooth(0.95, 0.7, np.abs(sl))
    env = env * near * smooth(0.15, 0.45, vnoise(p, 3.0 * MM, seed + 191)) * (0.5 + 0.7 * vnoise(p, 2.0 * MM, seed + 192))
    return fz, val, env


def blunt_tips(fr, m):
    """Worker fingertips: subtly fuller pads and natural nail bed without lateral lumps (meters, outward)."""
    L = np.array([sg["L"] for sg in m["segs"]], np.float32)[fr["sid"]]
    tip = ((fr["kind"] == 3) & (fr["k"] == 3)).astype(np.float32) * smooth(0.25, 0.75, fr["s"] / L)
    side = smooth(0.35, 0.92, np.abs(fr["sinl"]))
    return tip * (0.24 * MM * side - 0.10 * MM * smooth(0.6, 0.95, fr["cosd"]))


def fold_zone(c, m):
    """True for points near a joint or on the first two finger segments, where the mesh carries folds."""
    near = np.zeros(len(c), bool)
    for s in m["segs"]:
        if s["kind"] == "finger" and s["k"] <= 2:
            t = np.clip((c - s["h"]) @ s["a"], 0.0, s["L"])
            near |= np.linalg.norm(c - s["h"] - t[:, None] * s["a"], axis=1) < 12.0 * MM
    for j in m["joints"]:
        R = {"mcp": 12.0, "pip": 10.0, "dip": 7.0, "tmcp": 9.0, "tip_ip": 8.0}[j["kind"]] * MM
        near |= np.linalg.norm(c - j["J"], axis=1) < R
    return near


def refine(part, mark, alpha=0.75):
    """
    Split marked triangles into four (red-green refinement: neighbors are split in two, so there are no
    cracks). New vertices sit on a Phong-curved surface; weights, UVs and normals are interpolated.
    """
    pos, tri = part["pos"], part["tri"]
    V, T = len(pos), len(tri)
    vn = vertex_normals(pos, tri, part["keep"], part["nrm"])
    e = np.stack([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]], 1)
    es = np.sort(e, axis=2).astype(np.int64)
    uniq, inv = np.unique(es[..., 0] * V + es[..., 1], return_inverse=True)
    eid = inv.reshape(T, 3)
    split = np.zeros(len(uniq), bool)
    split[eid[mark].ravel()] = True
    while True:
        full = split[eid].sum(axis=1) >= 2
        before = split.sum()
        split[eid[full].ravel()] = True
        if split.sum() == before:
            break
    se = np.nonzero(split)[0]
    a, b = uniq[se] // V, uniq[se] % V
    mid = 0.5 * (pos[a] + pos[b])
    qa = mid - np.einsum("ij,ij->i", mid - pos[a], vn[a])[:, None] * vn[a]
    qb = mid - np.einsum("ij,ij->i", mid - pos[b], vn[b])[:, None] * vn[b]
    newv = np.full(len(uniq), -1, np.int64)
    newv[se] = V + np.arange(len(se))
    part["pos"] = np.concatenate([pos, ((1 - alpha) * mid + alpha * 0.5 * (qa + qb)).astype(np.float32)])
    for k in ("w", "mw"):
        part[k] = np.concatenate([part[k], (0.5 * (part[k][a] + part[k][b])).astype(part[k].dtype)])
    for g, vals in part.get("extra", {}).items():
        part["extra"][g] = np.concatenate([vals, (0.5 * (vals[a] + vals[b])).astype(vals.dtype)])
    cnt = split[eid].sum(axis=1)
    uv, nrm = part["uv"], part["nrm"]
    out_t, out_uv, out_n, out_src = [tri[cnt == 0]], [uv[cnt == 0]], [nrm[cnt == 0]], [np.nonzero(cnt == 0)[0]]
    # Corners 0..2 are the triangle's vertices, 3..5 the midpoints of edges (0,1), (1,2), (2,0).
    ids = np.nonzero(cnt == 3)[0]
    if len(ids):
        V6 = np.concatenate([tri[ids], newv[eid[ids]]], axis=1)
        U6 = np.concatenate([uv[ids], 0.5 * (uv[ids] + uv[ids][:, [1, 2, 0]])], axis=1)
        N6 = np.concatenate([nrm[ids], _rows_norm((nrm[ids] + nrm[ids][:, [1, 2, 0]]).reshape(-1, 3)).reshape(-1, 3, 3)], axis=1)
        for c in ((0, 3, 5), (3, 1, 4), (5, 4, 2), (3, 4, 5)):
            out_t.append(V6[:, c]); out_uv.append(U6[:, c]); out_n.append(N6[:, c]); out_src.append(ids)
    for k in range(3):
        ids = np.nonzero((cnt == 1) & split[eid[:, k]])[0]
        if not len(ids):
            continue
        i0, i1, i2 = k, (k + 1) % 3, (k + 2) % 3
        mv = newv[eid[ids, k]]
        muv = 0.5 * (uv[ids, i0] + uv[ids, i1])
        mn = _rows_norm(nrm[ids, i0] + nrm[ids, i1])
        out_t.append(np.stack([tri[ids, i0], mv, tri[ids, i2]], 1))
        out_uv.append(np.stack([uv[ids, i0], muv, uv[ids, i2]], 1))
        out_n.append(np.stack([nrm[ids, i0], mn, nrm[ids, i2]], 1))
        out_t.append(np.stack([mv, tri[ids, i1], tri[ids, i2]], 1))
        out_uv.append(np.stack([muv, uv[ids, i1], uv[ids, i2]], 1))
        out_n.append(np.stack([mn, nrm[ids, i1], nrm[ids, i2]], 1))
        out_src += [ids, ids]
    src = np.concatenate(out_src)
    part["tri"] = np.concatenate(out_t).astype(np.int32)
    part["uv"] = np.concatenate(out_uv).astype(np.float32)
    part["nrm"] = np.concatenate(out_n).astype(np.float32)
    part["keep"] = part["keep"][src]
    part["mat"] = part["mat"][src]
    return src


def wrist_contour(P, fr, m):
    """Smooth anatomical flexor/ulnar contour bridge across the wrist-to-hypothenar junction (meters, outward)."""
    y = fr["y"]
    x = fr["x"]
    # Centered on the slightly concave wrist waist just proximal to the heel of the palm (-30 mm .. +16 mm).
    y_env = gauss(y + 4.0 * MM, 16.0 * MM) * smooth(-44.0 * MM, -18.0 * MM, y) * smooth(28.0 * MM, 8.0 * MM, y)
    # Stronger on the ulnar/hypothenar edge (x < m["c"]) and palmar-side tendons so the wrist never pinches into a narrow wedge.
    ulnar = smooth(m["c"] + 8.0 * MM, m["c"] - 22.0 * MM, x)
    palmar_side = smooth(0.55, -0.25, fr["hd"])
    full = (fr["kind"] < 3).astype(np.float32) * y_env
    return full * (0.85 * MM + 1.15 * MM * np.maximum(ulnar, 0.72 * palmar_side))


def fine_detail(P, N, fr, m, seed):
    """Fine height (meters) and paint masks for the normal, albedo and roughness maps."""
    n = len(P)
    h = np.zeros(n, np.float32)
    crease = np.zeros(n, np.float32)
    wrinkle = np.zeros(n, np.float32)
    knuckle_red = np.zeros(n, np.float32)
    knuckle_pad = np.zeros(n, np.float32)
    nail = np.zeros(n, np.float32)
    lunula = np.zeros(n, np.float32)
    free_edge = np.zeros(n, np.float32)
    fold = np.zeros(n, np.float32)
    sulcus = np.zeros(n, np.float32)
    nail_ridge = np.zeros(n, np.float32)
    under = np.zeros(n, np.float32)
    callus = np.zeros(n, np.float32)
    dry = np.zeros(n, np.float32)
    prox_fold = np.zeros(n, np.float32)
    segs = m["segs"]
    palmar = smooth(0.05, 0.45, -fr["hd"])
    dors = smooth(-0.05, 0.45, fr["hd"])

    # Dorsal extensor tendon ridges, explicit inter-metacarpal shadow valleys, and inter-MCP knuckle dimples
    # so overcast cockpit (Drive Home) and overhead garage (Phone PO) lighting read unmistakable living anatomy.
    tendon_mask = np.zeros(n, np.float32)
    tendon_valley = np.zeros(n, np.float32)
    inter_knuck = np.zeros(n, np.float32)
    dors_hand = dors * ((fr["kind"] == 1) | (fr["kind"] == 2) | ((fr["kind"] == 3) & (fr["k"] == 1) & (fr["s"] < 0.016))).astype(np.float32)
    if (dors_hand > 0.01).any():
        dh = dors_hand > 0.01
        xh, yh = fr["x"][dh], fr["y"][dh]
        hl, hw = m["hl"], m["hw"]
        crest = np.zeros(dh.sum(), np.float32)
        valley = np.zeros(dh.sum(), np.float32)
        mcp_xy = []
        lines_t = []
        for f, sc in ((2, 1.04), (3, 1.22), (4, 1.10), (5, 0.88)):
            Jt = next(s["h"] for s in m["segs"] if s["f"] == f and s["k"] == 1 and s["kind"] == "finger") - m["W"]
            mx, my = float(Jt @ m["lat"]), float(Jt @ m["along"])
            mcp_xy.append((mx, my))
            wx = m["c"] + 0.34 * (mx - m["c"])
            ln = np.array([(wx, 0.02 * hl), (mx, my - 0.002)])
            lines_t.append(ln)
            d_t, t_t = _polyline_dist(xh, yh, ln)
            crest = np.maximum(crest, sc * gauss(d_t, 2.45 * MM) * smooth(0.0, 0.26, t_t) * smooth(1.0, 0.90, t_t))
        # Explicit inter-metacarpal troughs centered strictly on the midlines between adjacent extensor tendons
        # (never cancelling the tendon crests!).
        for a, b in zip(lines_t[:-1], lines_t[1:]):
            mid = 0.5 * (a + b)
            d_v, t_v = _polyline_dist(xh, yh, mid)
            valley = np.maximum(valley, gauss(d_v, 5.4 * MM) * smooth(0.03, 0.30, t_v) * smooth(1.0, 0.84, t_v))
        # Thumb extensor pollicis longus tendon + adjacent first-web / anatomical snuffbox hollow.
        Jt1 = next(s["h"] for s in m["segs"] if s["f"] == 1 and s["k"] == 2) - m["W"]
        ln1 = np.array([(m["c"] + 0.38 * hw, -0.05 * hl), (float(Jt1 @ m["lat"]), float(Jt1 @ m["along"]))])
        d_t1, t_t1 = _polyline_dist(xh, yh, ln1)
        crest = np.maximum(crest, 1.14 * gauss(d_t1, 2.4 * MM) * smooth(0.0, 0.26, t_t1) * smooth(1.0, 0.88, t_t1))
        # Soft hollow between thumb extensor tendon and index metacarpal (reads strongly in Phone PO three-quarter dorsal view).
        mid_web = 0.5 * (ln1 + lines_t[0])
        d_w, t_w = _polyline_dist(xh, yh, mid_web)
        valley = np.maximum(valley, 0.95 * gauss(d_w, 6.4 * MM) * smooth(0.06, 0.34, t_w) * smooth(1.0, 0.82, t_w))
        # Subtle shadowed dimples between adjacent MCP knuckle heads (index/middle, middle/ring, ring/pinky).
        ik = np.zeros(dh.sum(), np.float32)
        for (ax, ay), (bx, by) in zip(mcp_xy[:-1], mcp_xy[1:]):
            vx, vy = 0.5 * (ax + bx), 0.5 * (ay + by) - 2.0 * MM
            d_ik = np.hypot((xh - vx) / (6.2 * MM), (yh - vy) / (8.8 * MM))
            ik = np.maximum(ik, np.exp(-(d_ik ** 2)))
        # Subtle ulnar styloid bone prominence at the pinky-side dorsal wrist.
        ux, uy = m["c"] - 0.48 * hw, -0.02 * hl
        ulnar_bump = np.exp(-(((xh - ux) / (7.5 * MM)) ** 2 + ((yh - uy) / (8.5 * MM)) ** 2))
        crest = np.maximum(crest, 0.82 * ulnar_bump)
        h[dh] += (1.52 * MM * crest - 1.15 * MM * valley - 0.65 * MM * ik) * dors_hand[dh]
        tendon_mask[dh] = np.clip(crest - 0.90 * valley, -1.0, 1.30) * dors_hand[dh]
        tendon_valley[dh] = np.clip(valley, 0.0, 1.0) * dors_hand[dh]
        inter_knuck[dh] = ik * dors_hand[dh]

    # Joint creases: dorsal wrinkle fields and palmar flexion creases.
    for ji, j in enumerate(m["joints"]):
        on = np.isin(fr["sid"], j["segs"])
        if not on.any():
            continue
        idx = np.nonzero(on)[0]
        p = P[idx]
        kf = _knuckle_field(p, j, ji, seed)
        rel, sj, cd, sl, u, wlat, ell, lam = kf["rel"], kf["sj"], kf["cd"], kf["sl"], kf["u"], kf["wlat"], kf["ell"], kf["lam"]
        kind = j["kind"]
        # Dorsal knuckle wrinkles: nested, irregular oval rings plus crisp transverse arcing folds across MCP/PIP/DIP.
        depth = {"mcp": 0.72, "pip": 0.92, "dip": 0.56, "tmcp": 0.54, "tip_ip": 0.54}[kind] * MM
        fold_h = {"mcp": 0.46, "pip": 0.58, "dip": 0.34, "tmcp": 0.34, "tip_ip": 0.34}[kind] * MM
        rings = lines(ell / lam + kf["warp"], 0.16)
        amp, brk, env = kf["amp"], kf["brk"], kf["env"]
        trans_ext = {"mcp": 6.8, "pip": 5.6, "dip": 3.8, "tmcp": 4.8, "tip_ip": 4.5}[kind] * MM
        trans_ph = (u + 0.15 * (wlat * wlat) / (11.0 * MM)) / (1.28 * lam) + 0.42 * kf["warp"]
        trans_env = gauss(u, trans_ext) * smooth(0.05, 0.48, cd) * smooth(0.95, 0.66, np.abs(sl))
        trans = lines(trans_ph, 0.14) * trans_env * (0.45 + 0.75 * vnoise(p, 2.0 * MM, seed + 105 + ji))
        diag = np.zeros(len(idx), np.float32)
        for k2, ang in enumerate((0.6, -0.6)):
            ph = (u * np.cos(ang) + wlat * np.sin(ang)) / (1.7 * lam) + 0.6 * vnoise(p, 2.0 * MM, seed + 90 + ji * 2 + k2)
            diag += lines(ph, 0.12) * smooth(0.45, 0.7, vnoise(p, 1.6 * MM, seed + 95 + ji * 2 + k2))
        wl = rings * brk * amp * env
        h[idx] -= depth * kf["dv"] * (wl + 0.55 * trans + 0.38 * diag * env) + fold_h * kf["dv"] * kf["valley"] * kf["genv"]
        wrinkle[idx] = np.maximum(wrinkle[idx], np.clip(wl + 0.58 * trans + 0.40 * diag * env + 0.96 * kf["valley"] * kf["genv"], 0.0, 1.0))
        knuckle_pad[idx] = np.maximum(knuckle_pad[idx], gauss(ell, 3.6 * MM) * smooth(0.15, 0.65, cd))
        red_w = {"mcp": 7.0, "pip": 5.0, "dip": 3.5, "tmcp": 4.0, "tip_ip": 4.0}[kind] * MM
        knuckle_red[idx] = np.maximum(knuckle_red[idx], gauss(np.linalg.norm(rel - (2.0 * MM) * j["d"], axis=1), red_w) * smooth(0.0, 0.5, cd))
        # Palmar flexion creases.
        offs = {"mcp": [0.30 * j["L"]], "pip": [-0.9 * MM, 0.8 * MM], "dip": [-0.4 * MM], "tmcp": [0.0, 1.4 * MM],
                "tip_ip": [0.0]}[kind]
        pal = smooth(0.0, 0.35, -cd) * smooth(0.92, 0.55, np.abs(sl))
        for oi, o in enumerate(offs):
            wig = 0.7 * MM * (vnoise(p, 3.5 * MM, seed + 120 + ji * 3 + oi) - 0.5)
            d = sj - o - 0.9 * MM * sl * sl - wig
            c = gauss(d, 0.92 * MM) * pal * (0.55 + 0.65 * vnoise(p, 2.2 * MM, seed + 150 + ji * 3 + oi))
            h[idx] -= 0.42 * MM * (0.84 * c + 0.36 * gauss(d, 2.1 * MM) * pal)
            crease[idx] = np.maximum(crease[idx], np.clip(c, 0.0, 1.0))
            # Shallow skin folds either side of the main crease.
            h[idx] -= 0.055 * MM * lines(d / (0.9 * MM), 0.14) * gauss(d, 2.3 * MM) * pal

    # Palm lines: distal palmar (heart), proximal palmar (head), thenar (life) and central creases.
    # Wrist flexion creases stay on a separate gentle mask so they read as subtle warm-taupe skin folds, never orange stripes.
    rng = np.random.default_rng(seed)
    wrist_crease = np.zeros(n, np.float32)
    palm_hollow = np.zeros(n, np.float32)
    thenar_heel = np.zeros(n, np.float32)
    palm_zone = palmar * ((fr["kind"] < 3) | ((fr["f"] == 1) & (fr["k"] == 1))) * (fr["y"] > -0.28 * m["hl"])
    pz = palm_zone > 0.01
    if pz.any():
        x, y = fr["x"][pz], fr["y"][pz]
        pl = np.zeros(pz.sum(), np.float32)
        wl_wrist = np.zeros(pz.sum(), np.float32)
        # Soft anatomical central palmar concavity framed by the thenar and hypothenar mounds.
        hx = (x - (m["c"] - 0.04 * m["hw"])) / (0.36 * m["hw"])
        hy = (y - 0.46 * m["hl"]) / (0.28 * m["hl"])
        palm_hollow[pz] = np.exp(-(hx * hx + hy * hy)) * palm_zone[pz]
        h[pz] -= 0.26 * MM * palm_hollow[pz]
        # Lower palm heel / thenar-base highlight roll-off mask so bright bench lamps never flatten Roger's lower palm.
        thx = (x - (m["c"] + 0.16 * m["hw"])) / (0.58 * m["hw"])
        thy = (y - 0.18 * m["hl"]) / (0.26 * m["hl"])
        thenar_heel[pz] = np.clip(np.exp(-(thx * thx + thy * thy)) * (0.72 + 0.28 * vnoise(P[pz], 7.0 * MM, seed + 618)), 0.0, 1.0) * palm_zone[pz]
        h[pz] -= 0.14 * MM * thenar_heel[pz]
        majors = [
            ([(-1.15, 0.80), (-0.6, 0.77), (-0.1, 0.80), (0.38, 0.91)], 0.26),
            ([(1.02, 0.70), (0.55, 0.62), (0.05, 0.56), (-0.55, 0.50)], 0.26),
            ([(1.02, 0.70), (0.72, 0.58), (0.52, 0.40), (0.44, 0.22), (0.42, 0.04)], 0.34),
            ([(-0.05, 0.12), (-0.1, 0.40), (-0.12, 0.62)], 0.14),
        ]
        wrist_lines = [
            ([(-0.82, 0.0), (0.0, -0.01), (0.82, 0.02)], 0.095),
            ([(-0.72, -0.09), (0.0, -0.10), (0.72, -0.08)], 0.065),
        ]
        for pts, dep in majors:
            d, t = _polyline_dist(x, y, _spline(_to_m(m, pts), rng, 0.04 * m["hl"]))
            wid = (0.62 + 0.24 * vnoise(P[pz], 5 * MM, seed + 7)) * MM
            fade = smooth(0.0, 0.08, t) * smooth(1.0, 0.9, t) * (0.58 + 0.58 * vnoise(P[pz], 4.0 * MM, seed + 8))
            core = gauss(d, 1.15 * wid) * fade
            soft = gauss(d, 2.95 * wid) * fade
            pl = np.maximum(pl, (0.68 * core + 0.62 * soft) * dep / 0.24)
            # A natural anatomical fold with soft valley walls, never an ink-cut groove.
            h[pz] -= 3.10 * dep * MM * (0.85 * soft + 0.45 * gauss(d, 5.2 * wid) * fade) * palm_zone[pz]
        for pts, dep in wrist_lines:
            d, t = _polyline_dist(x, y, _spline(_to_m(m, pts), rng, 0.03 * m["hl"]))
            wid = (0.78 + 0.26 * vnoise(P[pz], 6 * MM, seed + 19)) * MM
            fade = smooth(0.0, 0.14, t) * smooth(1.0, 0.86, t) * (0.52 + 0.48 * vnoise(P[pz], 4.5 * MM, seed + 20))
            core = gauss(d, 1.45 * wid) * fade
            soft = gauss(d, 3.20 * wid) * fade
            wl_wrist = np.maximum(wl_wrist, (0.45 * core + 0.45 * soft) * dep / 0.12)
            h[pz] -= 1.65 * dep * MM * (0.75 * soft + 0.35 * gauss(d, 5.4 * wid) * fade) * palm_zone[pz]
        wrist_crease[pz] = np.clip(wl_wrist, 0.0, 1.0) * palm_zone[pz]
        # Secondary creases: short, shallow, curved lines, mostly following the main lines' directions,
        # plus a fan of short creases around the ball of the thumb.
        minors = []
        for _ in range(20):
            u0, v0 = rng.uniform(-0.9, 0.85), rng.uniform(0.1, 0.85)
            ang = rng.choice([rng.normal(0.15, 0.35), rng.normal(1.3, 0.35)])
            ln = rng.uniform(0.12, 0.32)
            bend = rng.normal(0, 0.05)
            pts = [(u0, v0), (u0 + 0.5 * ln * np.cos(ang) - bend * np.sin(ang), v0 + 0.5 * ln * np.sin(ang) + bend * np.cos(ang)),
                   (u0 + ln * np.cos(ang), v0 + ln * np.sin(ang))]
            minors.append((pts, rng.uniform(0.045, 0.11)))
        for _ in range(9):
            a0 = rng.uniform(-2.4, -0.9)
            c0 = np.array([0.95, 0.28])
            r0, r1 = rng.uniform(0.12, 0.2), rng.uniform(0.3, 0.42)
            minors.append(([tuple(c0 + r0 * np.array([np.cos(a0), np.sin(a0)])), tuple(c0 + r1 * np.array([np.cos(a0 + 0.1), np.sin(a0 + 0.1)]))],
                           rng.uniform(0.045, 0.09)))
        for pts, dep in minors:
            d, t = _polyline_dist(x, y, _spline(_to_m(m, pts), rng, 0.01 * m["hl"], n=6))
            c = gauss(d, 0.85 * MM) * smooth(0.0, 0.2, t) * smooth(1.0, 0.8, t) * (0.45 + 0.75 * vnoise(P[pz], 3.0 * MM, seed + 15))
            pl = np.maximum(pl, c * dep / 0.24)
            h[pz] -= 0.95 * dep * MM * c * palm_zone[pz]
        crease[pz] = np.maximum(crease[pz], np.clip(pl, 0.0, 1.0) * palm_zone[pz])
    # Fine random palm creases and finger palm lines.
    pz = palmar > 0.01
    if pz.any():
        p = P[pz]
        r1 = 1.0 - np.abs(2.0 * vnoise(p, 1.6 * MM, seed + 9) - 1.0)
        r2 = 1.0 - np.abs(2.0 * vnoise(p, 0.8 * MM, seed + 10) - 1.0)
        fl = (smooth(0.90, 0.98, r1) + 0.6 * smooth(0.92, 0.99, r2)) * smooth(0.4, 0.7, vnoise(p, 4 * MM, seed + 11))
        h[pz] -= 0.022 * MM * fl * palmar[pz]
        crease[pz] = np.maximum(crease[pz], 0.05 * fl * palmar[pz])
        # Dermal ridges: flowing parallel lines about half a millimeter apart, as on real palms and pads.
        ridge_dir = _norm(m["lat"] + 0.3 * m["along"])
        ph = (p @ ridge_dir) / (0.5 * MM) + 3.0 * vnoise(p, 4.0 * MM, seed + 12) + 1.5 * vnoise(p, 1.6 * MM, seed + 13)
        h[pz] -= 0.010 * MM * lines(ph, 0.25) * palmar[pz]

    # Dorsal crosshatch microrelief and pores.
    dors_micro = np.zeros(n, np.float32)
    dz = dors > 0.01
    if dz.any():
        p = P[dz]
        fz = fr["kind"][dz] == 3
        cross = np.zeros(dz.sum(), np.float32)
        lat, alg = m["lat"], m["along"]
        # Rhomboid skin lines over the whole back of the hand and forearm, cells about 0.5 mm.
        for k, (dvec, lam, w) in enumerate(((lat * 0.9 + alg * 0.45, 0.48, 1.0), (lat * 0.9 - alg * 0.45, 0.52, 1.0),
                                             (alg + lat * 0.15, 0.9, 0.5),
                                             (lat * 0.8 + alg * 0.6, 1.15, 0.8), (lat * 0.8 - alg * 0.6, 1.25, 0.8))):
            dv = _norm(dvec)
            ph = (p @ dv) / (lam * MM) + 0.7 * vnoise(p, 2.2 * MM, seed + 200 + k)
            cross += w * lines(ph, 0.11) * smooth(0.35, 0.65, vnoise(p, 1.4 * MM, seed + 210 + k))
        # Fingers: transverse lines between the joints.
        segA = np.array([s["a"] for s in segs], np.float32)[fr["sid"][dz]]
        ph = np.einsum("ij,ij->i", p, segA) / (0.65 * MM) + 0.5 * vnoise(p, 1.5 * MM, seed + 230)
        cross = np.where(fz, 0.6 * cross + lines(ph, 0.12) * smooth(0.3, 0.6, vnoise(p, 1.2 * MM, seed + 231)), cross)
        h[dz] -= 0.185 * MM * cross * dors[dz]
        pores = smooth(0.65, 0.88, vnoise(p, 0.30 * MM, seed + 300))
        h[dz] -= 0.142 * MM * pores * dors[dz] * np.where(fz, 0.84, 1.0)
        dors_micro[dz] = np.clip(0.52 * cross + 0.68 * pores, 0.0, 1.0) * dors[dz]
        # Dry skin: the crosshatch lifts into pale flecks in patches.
        dry[dz] = np.clip(cross, 0, 1) * smooth(0.5, 0.8, vnoise(p, 5.0 * MM, seed + 320)) * dors[dz]
        h[dz] += 0.015 * MM * dry[dz]
    # Subtle fine forearm hair micro-texture on the lower dorsal forearm just above the cuff (fading softly onto wrist/ulnar dorsum).
    forearm_hair = np.zeros(n, np.float32)
    sg = 1.0 if m.get("side", "L") == "L" else -1.0
    fa_zone = smooth(-0.12, 0.42, fr["hd"]) * smooth(0.32 * m["hl"], -0.04 * m["hl"], fr["y"]) * (fr["kind"] < 3).astype(np.float32)
    # Also softly cover ulnar outer-edge of the proximal dorsum where mechanic arm hair continues past the wrist.
    ulnar_ext = smooth(m["c"] + 0.10 * m["hw"], m["c"] - 0.38 * m["hw"], fr["x"]) * smooth(0.58 * m["hl"], 0.10 * m["hl"], fr["y"]) * smooth(0.05, 0.45, fr["hd"]) * (fr["kind"] == 2).astype(np.float32)
    hair_env = np.clip(fa_zone + 0.52 * ulnar_ext, 0.0, 1.0)
    hz = hair_env > 0.01
    if hz.any():
        ph_p = P[hz]
        flow_dir = _norm(-m["along"] - 0.32 * sg * m["lat"])
        flow_perp = _norm(np.cross(m["dorsal"], flow_dir))
        u_par = ph_p @ flow_dir
        u_prp = ph_p @ flow_perp
        # Fine directional micro-strands stretched ~8:1 along natural forearm hair flow.
        q_hair = np.stack([u_par * 0.13, u_prp * 1.15, (ph_p @ m["dorsal"]) * 0.8], axis=1)
        strand_n = smooth(0.58, 0.86, vnoise(q_hair, 0.72 * MM, seed + 340))
        fine_l = lines(u_prp / (0.68 * MM) + 0.85 * vnoise(ph_p, 4.2 * MM, seed + 341), 0.14)
        patch = smooth(0.28, 0.72, vnoise(ph_p, 8.5 * MM, seed + 342))
        follicle = smooth(0.76, 0.93, vnoise(ph_p, 0.45 * MM, seed + 343))
        ht = np.clip((0.55 * strand_n * fine_l + 0.30 * strand_n + 0.25 * follicle) * (0.50 + 0.50 * patch), 0.0, 1.0) * hair_env[hz]
        forearm_hair[hz] = ht
        h[hz] += (0.042 * MM * strand_n * fine_l - 0.038 * MM * follicle) * hair_env[hz]
    # Soft wrist-under-cuff ambient occlusion transition on the lower forearm skin emerging from the sleeve hem.
    s_fa = (P - m["E"]) @ m["fa"]
    s_lip_approx = 0.49 * m["L_fa"] + 0.060
    d_cuff = s_fa - s_lip_approx
    cuff_wob = 3.5 * MM * (vnoise(P, 18.0 * MM, seed + 355) - 0.5)
    cuff_ao = smooth(0.026, -0.004, d_cuff + cuff_wob) * (0.88 + 0.22 * palmar) * (fr["kind"] < 3).astype(np.float32)
    cuff_ao = np.clip(cuff_ao, 0.0, 1.0)
    h += 0.03 * MM * (fbm(P, 3.0 * MM, seed + 310, 2) - 0.5)
    fz, val, env = _finger_folds(P, fr, m, seed)
    wrinkle[fz] = np.maximum(wrinkle[fz], np.clip(val * env, 0.0, 1.0))

    # Calluses: palm pads at the knuckles, the inner thumb and the index finger's thumb side.
    for j in m["joints"]:
        if j["kind"] in ("mcp", "tip_ip"):
            c = gauss(np.linalg.norm(P - j["J"] + (4.0 * MM) * j["a"], axis=1), 9.0 * MM) * palmar
            callus = np.maximum(callus, c * smooth(0.25, 0.55, vnoise(P, 6 * MM, seed + 400)))
    for f in (2, 3):
        nf = m["fingers"][f]
        tip = nf["h3"] + nf["a3"] * (0.5 * nf["tip"]) - nf["d3"] * 0.004
        callus = np.maximum(callus, 0.7 * gauss(np.linalg.norm(P - tip, axis=1), 6.0 * MM) * palmar)
    # A worker's knuckles: thickened, slightly rough skin over the big knuckle heads.
    for j in m["joints"]:
        if j["kind"] == "mcp":
            rel = P - j["J"] - (3.0 * MM) * j["d"]
            up = smooth(0.2, 0.6, _rows_norm(P - j["J"]) @ j["d"])
            callus = np.maximum(callus, 0.45 * gauss(np.linalg.norm(rel, axis=1), 4.5 * MM) * up
                                * smooth(0.3, 0.6, vnoise(P, 3 * MM, seed + 420)))
    callus = np.clip(callus * 1.2, 0, 1)
    # Small healed nicks on the back of the hand and the base of the fingers.
    rng2 = np.random.default_rng(seed + 900)
    scar = np.zeros(n, np.float32)
    for _ in range(9):
        cx, cy = m["c"] + rng2.uniform(-0.45, 0.45) * m["hw"], rng2.uniform(0.1, 1.0) * m["hl"]
        ang, ln = rng2.uniform(0, np.pi), rng2.uniform(1.5, 4.5) * MM
        dx, dy = 0.5 * ln * np.cos(ang), 0.5 * ln * np.sin(ang)
        d, t = _polyline_dist(fr["x"], fr["y"], np.array([(cx - dx, cy - dy), (cx + dx, cy + dy)]))
        scar = np.maximum(scar, gauss(d, rng2.uniform(0.15, 0.3) * MM) * smooth(0.0, 0.15, t) * smooth(1.0, 0.85, t))
    scar *= dors
    h += 0.015 * MM * scar
    # Thick skin: a raised, flattened pad with fewer fine lines and a few dry cracks.
    cracks = lines(vnoise(P, 3.0 * MM, seed + 410) * 6.0, 0.08) * smooth(0.5, 0.8, vnoise(P, 2.0 * MM, seed + 411))
    h = h * (1.0 - 0.6 * callus) + callus * (0.16 * MM - 0.06 * MM * cracks)

    # Nails: plate, lunula, free edge, cuticle and nail folds, longitudinal ridges, grime underneath.
    for f, nf in m["fingers"].items():
        on = (fr["kind"] == 3) & (fr["f"] == f) & (fr["k"] == 3)
        if not on.any():
            continue
        idx = np.nonzero(on)[0]
        p = P[idx]
        rel = p - nf["h3"]
        x = rel @ nf["n"] - nf["x0"]
        y = rel @ nf["a3"]
        up = rel @ nf["d3"]
        ln = nf["s1"] - nf["s0"]
        # Rounded-rectangle plate: a superellipse that is rounder at the cuticle than at the sides.
        hw, hl = nf["hw"] * 1.04, 0.5 * ln
        yc = nf["s0"] + hl
        yn = (y - yc) / hl
        ex = np.where(yn < 0, 2.4, 3.2)
        q = (np.abs(x) / hw) ** ex + np.abs(yn) ** ex
        rad = q ** (1.0 / ex)
        out_d = (rad - 1.0) * min(hw, hl)  # meters outside the plate edge (negative inside)
        e = 0.09 * MM
        inside = smooth(e, -e, out_d) * smooth(0.0, 0.002, up)
        nail[idx] = inside
        y_prox = yc - hl * np.clip(1.0 - (np.abs(x) / hw) ** 2.4, 0.0, 1.0) ** (1 / 2.4)
        lun = {1: 0.25, 2: 0.17, 3: 0.15, 4: 0.11, 5: 0.06}[f] * ln
        lunula[idx] = inside * smooth(lun, 0.42 * lun, y - y_prox) * smooth(0.86, 0.52, np.abs(x) / hw)
        fe = nf["s1"] - 1.15 * MM
        free_edge[idx] = inside * smooth(fe - 0.30 * MM, fe + 0.28 * MM, y)
        under[idx] = inside * gauss(y - fe, 0.28 * MM) * (0.3 + 0.7 * vnoise(p, 1.5 * MM, seed + 500 + f))
        ring = (out_d > 0) & (up > -0.002)
        fold[idx] = np.where(ring, gauss(out_d - 0.32 * MM, 0.48 * MM), 0.0) * smooth(0.0, 0.002, up) * (y < nf["s1"] - 0.45 * MM)
        sulcus[idx] = np.where(ring, gauss(out_d - 0.10 * MM, 0.25 * MM), 0.0) * smooth(0.0, 0.002, up) * (y < nf["s1"] - 0.32 * MM)
        prox_fold[idx] = smooth(yc + 0.1 * hl, yc - 0.4 * hl, y)
        h[idx] -= 0.062 * MM * np.where(ring, gauss(out_d - 0.09 * MM, 0.22 * MM), 0.0)
        h[idx] += 0.020 * MM * fold[idx] * (vnoise(p, 1.2 * MM, seed + 520 + f) - 0.3)
        ridges = np.sin(2 * np.pi * (x / (0.42 * MM) + 0.6 * vnoise(p, 3 * MM, seed + 540 + f)))
        nail_ridge[idx] = inside * ridges
        h[idx] = h[idx] * (1 - inside) + inside * (0.020 * MM * ridges + 0.036 * MM - 0.024 * MM * free_edge[idx])
    dry *= 1.0 - nail
    seg_L = np.array([sg["L"] for sg in segs], np.float32)[fr["sid"]]
    tip_zone = ((fr["kind"] == 3) & (fr["k"] == 3)).astype(np.float32) * smooth(0.22, 0.78, fr["s"] / np.maximum(seg_L, 1e-4))
    finger_side = (fr["kind"] == 3).astype(np.float32) * smooth(0.55, 0.94, np.abs(fr["sinl"])) * smooth(0.45, -0.15, fr["cosd"])
    return {"h": h, "prox_fold": prox_fold, "crease": crease, "wrist_crease": wrist_crease, "wrinkle": wrinkle,
            "knuckle_red": knuckle_red, "knuckle_pad": knuckle_pad, "nail": nail, "lunula": lunula, "free_edge": free_edge,
            "fold": fold, "sulcus": sulcus, "nail_ridge": nail_ridge, "under": under, "callus": callus,
            "palmar": palmar, "dors": dors, "dry": dry, "scar": scar, "tendon": tendon_mask,
            "tendon_valley": tendon_valley, "inter_knuck": inter_knuck, "palm_hollow": palm_hollow, "thenar_heel": thenar_heel,
            "finger_side": finger_side, "dors_micro": dors_micro, "tip_zone": tip_zone,
            "forearm_hair": forearm_hair, "cuff_ao": cuff_ao}


def paint_albedo(base, P, N, fr, fd, vein, cav, seed):
    A = base.copy()
    palmar, dors = fd["palmar"], fd["dors"]
    tone = fbm(P, 16 * MM, seed + 600, 3)
    A *= (1.0 + 0.11 * (tone - 0.5) + 0.065 * (vnoise(P, 5 * MM, seed + 601) - 0.5))[:, None]
    # Warm variation only: yellow-tan to pink-tan, never toward gray or purple.
    A *= 1.0 + (fbm(P, 12 * MM, seed + 615, 2) - 0.5)[:, None] * np.array([0.04, 0.0, -0.06], np.float32)
    # Subtle natural vascular warmth over knuckles and fingers (never crusty red blotches).
    redzone = np.clip(fd["knuckle_red"] + 0.58 * dors * (fr["kind"] == 3), 0.0, 1.0)
    red = smooth(0.42, 0.80, fbm(P, 8 * MM, seed + 610, 2)) * redzone
    A *= 1.0 + red[:, None] * np.array([0.020, -0.024, -0.028], np.float32)
    cap = smooth(0.60, 0.85, vnoise(P, 4.0 * MM, seed + 612)) * smooth(0.4, 0.7, vnoise(P, 15 * MM, seed + 613)) * redzone
    A *= 1.0 + cap[:, None] * np.array([0.010, -0.016, -0.016], np.float32)
    # Weathered warm sun tan on the back of the hand and forearm with living working-man richness; calm natural palms.
    A *= 1.0 - dors[:, None] * np.array([0.110, 0.128, 0.142], np.float32)
    # Coarser weathered skin-tone patchiness on the dorsum so back-of-hand lighting never looks flat or chalky.
    dors_mott = (fbm(P, 11.0 * MM, seed + 608, 3) - 0.5) * dors
    A *= 1.0 + dors_mott[:, None] * np.array([0.16, 0.14, 0.11], np.float32)
    # Slightly lighter where the sun does not reach: finger sides and webs.
    shade = smooth(0.35, 0.0, np.abs(fr["hd"])) + smooth(0.6, 0.95, np.abs(fr["sinl"])) * (fr["kind"] == 3)
    A *= 1.0 + np.clip(shade, 0, 1)[:, None] * np.array([0.028, 0.026, 0.022], np.float32)
    mott = (vnoise(P, 6.0 * MM, seed + 605) - 0.5)[:, None] * np.array([0.026, -0.020, -0.018], np.float32)
    A = A * (1 - 0.44 * palmar[:, None]) + palmar[:, None] * 0.44 * A * (np.array([0.99, 0.95, 0.91], np.float32) + mott)
    # Working-hand rosy-brown knuckle variation, taut bone highlight on pads, and natural distal fingertips.
    kr = fd["knuckle_red"] * (0.68 + 0.32 * vnoise(P, 3.0 * MM, seed + 620))
    A *= 1.0 + np.clip(kr, 0, 1)[:, None] * np.array([0.042, -0.098, -0.112], np.float32)
    A *= 1.0 + fd["knuckle_pad"][:, None] * np.array([0.145, 0.126, 0.102], np.float32)
    tip_all = fd["tip_zone"] * (1.0 - fd["nail"]) * (0.72 + 0.28 * vnoise(P, 3.5 * MM, seed + 622))
    A *= 1.0 + np.clip(tip_all, 0, 1)[:, None] * np.array([0.024, -0.040, -0.042], np.float32)
    tipm = ((fr["kind"] == 3) & (fr["k"] == 3)).astype(np.float32) * smooth(0.0, 0.4, -fr["cosd"])
    A *= 1.0 + tipm[:, None] * np.array([0.016, -0.030, -0.028], np.float32)
    # Sculpted dorsal extensor tendon ridge catchlight, warm-umber inter-metacarpal shadow valleys, and inter-MCP knuckle dimples.
    t_crest = np.maximum(fd["tendon"], 0.0)
    t_valley = np.maximum(fd["tendon_valley"], np.maximum(-fd["tendon"], 0.0))
    A *= 1.0 + t_crest[:, None] * np.array([0.165, 0.145, 0.118], np.float32)
    A *= 1.0 - t_valley[:, None] * np.array([0.300, 0.340, 0.380], np.float32)
    A *= 1.0 - (0.34 * fd["inter_knuck"])[:, None] * np.array([0.85, 0.94, 1.04], np.float32)
    # Pore and micro-grain tonal breakup across weathered dorsal working skin.
    A *= 1.0 - (0.215 * fd["dors_micro"])[:, None] * np.array([0.85, 0.94, 1.03], np.float32)
    # Weathered freckles and sun mottling on the back of a 45-year-old machinist's hand and forearm.
    spots = smooth(0.78, 0.92, vnoise(P, 1.0 * MM, seed + 630)) * smooth(0.36, 0.66, vnoise(P, 14 * MM, seed + 631)) * dors
    A *= 1.0 - spots[:, None] * np.array([0.185, 0.210, 0.230], np.float32)
    # Subtle cool slate-blue / cool-olive subcutaneous dorsal veins (authentic anatomy, never garish blue).
    A *= 1.0 - vein[:, None] * np.array([0.360, 0.195, 0.110], np.float32)
    slate_vein = np.clip(vein ** 1.35, 0.0, 1.0) * dors * (1.0 - fd["nail"])
    A *= 1.0 - slate_vein[:, None] * np.array([0.220, 0.110, 0.025], np.float32)
    # Subtle fine forearm hair micro-texture above the cuff.
    fh = fd["forearm_hair"][:, None]
    A = A * (1.0 - 0.27 * fh) + 0.27 * fh * np.array([0.26, 0.19, 0.135], np.float32)
    # Soft warm-umber wrist-under-cuff ambient occlusion transition so the wrist enters the cuff organically.
    A *= 1.0 - (0.34 * fd["cuff_ao"])[:, None] * np.array([0.84, 0.92, 1.00], np.float32)
    # Calluses: subtle warm keratin thickening on palm pads and knuckle caps.
    A *= 1.0 + fd["callus"][:, None] * np.array([0.048, 0.028, -0.072], np.float32)
    A = A * (1 - 0.11 * fd["dry"][:, None]) + 0.11 * fd["dry"][:, None] * DRY
    # Small healed nicks: pale, slightly shiny lines.
    A = A * (1 - 0.28 * fd["scar"][:, None]) + 0.28 * fd["scar"][:, None] * np.array([0.74, 0.62, 0.56], np.float32)
    # Natural warm-taupe shading in palm creases, central palmar hollow, lower palm thenar heel roll-off, wrist flexion folds, dorsal MCP/PIP/DIP knuckle folds, and joint cavities.
    A *= 1.0 - (0.24 * cav * (1.0 - 0.20 * palmar))[:, None] * np.array([0.86, 0.95, 1.02], np.float32)
    A *= 1.0 - (fd["crease"] * (0.24 + 0.30 * palmar))[:, None] * np.array([0.88, 0.94, 1.00], np.float32)
    A *= 1.0 - (0.14 * fd["palm_hollow"])[:, None] * np.array([0.90, 0.94, 0.98], np.float32)
    A *= 1.0 - (0.15 * fd["thenar_heel"])[:, None] * np.array([0.89, 0.94, 0.99], np.float32)
    A *= 1.0 - (0.14 * fd["wrist_crease"])[:, None] * np.array([0.92, 0.96, 1.00], np.float32)
    A *= 1.0 - (0.68 * fd["wrinkle"])[:, None] * np.array([0.82, 0.92, 1.01], np.float32)
    # Crisp, photographic fingernails: warm-pink nail bed, milky lunula, translucent free edge, defined cuticle sulcus.
    nail = fd["nail"][:, None]
    bed = A * np.array([1.14, 0.96, 0.94], np.float32) + np.array([0.042, 0.020, 0.018], np.float32)
    bed *= (1.0 + 0.022 * fd["nail_ridge"])[:, None]
    plate = bed * (1 - fd["lunula"][:, None] * 0.44) + fd["lunula"][:, None] * 0.44 * np.array([0.90, 0.86, 0.82], np.float32)
    plate = plate * (1 - 0.62 * fd["free_edge"][:, None]) + 0.62 * fd["free_edge"][:, None] * np.array([0.90, 0.86, 0.79], np.float32)
    A = A * (1 - nail) + nail * plate
    A *= 1.0 - (0.32 * fd["sulcus"])[:, None] * np.array([0.82, 0.94, 1.04], np.float32)
    A *= 1.0 + fd["fold"][:, None] * np.array([0.018, -0.022, -0.022], np.float32)
    flake = fd["fold"] * fd["prox_fold"] * smooth(0.60, 0.82, vnoise(P, 0.5 * MM, seed + 670)) * smooth(0.35, 0.65, vnoise(P, 2.5 * MM, seed + 671))
    A = A * (1 - 0.20 * flake[:, None]) + 0.20 * flake[:, None] * DRY
    # Authentic shop wear tucked strictly inside dorsal knuckle folds, nail cuticles, and deep creases (never muddy open skin).
    gn = 0.55 + 0.45 * vnoise(P, 3.0 * MM, seed + 650)
    smudge = smooth(0.66, 0.88, fbm(P, 7 * MM, seed + 660, 2)) * (tipm * 0.045)
    g = np.clip((0.050 * fd["crease"] * (1.0 - 0.68 * palmar) + 0.095 * fd["wrinkle"] + 0.075 * fd["fold"]) * gn + 0.18 * fd["under"] + smudge, 0.0, 0.42)
    A = A * (1 - g[:, None]) + g[:, None] * GRIME
    # Grounded living working-hand diffuse calibration (~11% lower luminance than baseline, natural warm-tan without neon orange).
    A = A * np.array([0.81, 0.80, 0.77], np.float32)
    lum = (A @ np.array([0.2126, 0.7152, 0.0722], np.float32))[:, None]
    A = lum + (A - lum) * 0.85
    return np.clip(A, 0.0, 1.0)


# ---------------------------------------------------------------------------
# Atlas plumbing
# ---------------------------------------------------------------------------
def rasterize_ids(R, uv, tris):
    tid = np.full((R, R), -1, np.int32)
    bary = np.zeros((R, R, 3), np.float32)
    for t in tris:
        p = uv[t] * R
        x0, x1 = int(max(0, np.floor(p[:, 0].min()))), int(min(R - 1, np.ceil(p[:, 0].max())))
        y0, y1 = int(max(0, np.floor(p[:, 1].min()))), int(min(R - 1, np.ceil(p[:, 1].max())))
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (p[1, 1] - p[2, 1]) * (p[0, 0] - p[2, 0]) + (p[2, 0] - p[1, 0]) * (p[0, 1] - p[2, 1])
        if abs(d) < 1e-12:
            continue
        a = ((p[1, 1] - p[2, 1]) * (xs - p[2, 0]) + (p[2, 0] - p[1, 0]) * (ys - p[2, 1])) / d
        b = ((p[2, 1] - p[0, 1]) * (xs - p[2, 0]) + (p[0, 0] - p[2, 0]) * (ys - p[2, 1])) / d
        c = 1 - a - b
        m = (a >= -1e-4) & (b >= -1e-4) & (c >= -1e-4)
        sub_t = tid[y0:y1 + 1, x0:x1 + 1]
        sub_b = bary[y0:y1 + 1, x0:x1 + 1]
        sub_t[m] = t
        sub_b[m] = np.stack([a[m], b[m], c[m]], axis=-1)
    return tid, bary


def dilate(img, valid, n):
    """Grow valid texels into the gutter so mipmaps and filtering never pull in empty texels."""
    img = img.copy()
    valid = valid.copy()
    for _ in range(n):
        acc = np.zeros_like(img)
        cnt = np.zeros(valid.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            v = np.roll(valid, (dy, dx), axis=(0, 1))
            acc += np.roll(img, (dy, dx), axis=(0, 1)) * v.reshape(v.shape + (1,) * (img.ndim - 2))
            cnt += v
        grow = (~valid) & (cnt > 0)
        img[grow] = acc[grow] / cnt[grow].reshape(-1, *([1] * (img.ndim - 2)))
        valid |= grow
    return img


def box_blur(img, r):
    out = img
    for ax in (0, 1):
        c = np.cumsum(np.pad(out, [(r + 1, r) if a == ax else (0, 0) for a in range(out.ndim)], mode="edge"), axis=ax)
        sl_hi = [slice(None)] * out.ndim
        sl_lo = [slice(None)] * out.ndim
        sl_hi[ax] = slice(2 * r + 1, None)
        sl_lo[ax] = slice(0, -2 * r - 1)
        out = (c[tuple(sl_hi)] - c[tuple(sl_lo)]) / (2 * r + 1)
    return out


def vertex_normals(pos, tri, keep, corner_nrm):
    """Area-weighted vertex normals, oriented like the captured corner normals (not the winding)."""
    t = tri[keep]
    fn = np.cross(pos[t[:, 1]] - pos[t[:, 0]], pos[t[:, 2]] - pos[t[:, 0]])
    fn *= np.sign(np.einsum("ij,ij->i", fn, corner_nrm[keep].sum(axis=1)))[:, None]
    # Copies split at UV seams share one normal, so displacement cannot tear the seam open.
    _, wid = np.unique(np.round(pos / 1e-5).astype(np.int64), axis=0, return_inverse=True)
    wid = wid.ravel()
    vn = np.zeros((wid.max() + 1, 3), pos.dtype)
    for j in range(3):
        np.add.at(vn, wid[t[:, j]], fn)
    return _rows_norm(vn)[wid]


def paint(pos, tri, uv, nrm, keep, nails, base, bones, seed=7):
    """Return painted albedo, normal and ORM atlases at the base atlas size, and vertex displacement."""
    R = base.shape[0]
    models = {s: hand_model(bones, s, pos, nails) for s in ("L", "R")}
    rngs = {"L": np.random.default_rng(seed + 1), "R": np.random.default_rng(seed + 2)}
    veins = {s: _veins(models[s], rngs[s]) for s in models}

    # Vertex displacement (large relief).
    vn = vertex_normals(pos, tri, keep, nrm)
    disp = np.zeros(len(pos), np.float32)
    for side, m in models.items():
        sel = (pos[:, 0] > 0) == (side == "L")
        fr = frame(pos[sel], vn[sel], m)
        disp[sel] = big_relief(pos[sel], vn[sel], fr, m, veins[side])[0]
        disp[sel] += fold_relief(pos[sel], fr, m, seed + (0 if side == "L" else 1000))
        disp[sel] += blunt_tips(fr, m)
        disp[sel] += wrist_contour(pos[sel], fr, m)

    tid, bary = rasterize_ids(R, uv, np.nonzero(keep)[0])
    act = tid >= 0
    T, B = tid[act], bary[act]
    corners = tri[T]
    P = np.einsum("ij,ijk->ik", B, pos[corners]).astype(np.float32)
    N = _rows_norm(np.einsum("ij,ijk->ik", B, nrm[T])).astype(np.float32)
    # Texel size in meters, from each triangle's 3D area over its pixel area.
    a3 = np.linalg.norm(np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]]), axis=1)
    up = uv * R
    a2 = np.abs((up[:, 1, 0] - up[:, 0, 0]) * (up[:, 2, 1] - up[:, 0, 1]) - (up[:, 2, 0] - up[:, 0, 0]) * (up[:, 1, 1] - up[:, 0, 1]))
    ts_t = np.sqrt(a3 / np.maximum(a2, 1e-9))

    height = np.zeros(len(P), np.float32)
    cavity = np.ones(len(P), np.float32)
    # One base tone: the MakeHuman islands differ in tone at their seams (the wrist line showed), and
    # they carry no detail at this size. All variation comes from the 3D fields below.
    albedo = np.repeat(np.median(base[act], axis=0)[None, :].astype(np.float32), len(T), axis=0)
    rough = np.zeros(len(P), np.float32)
    ao_map = np.ones(len(P), np.float32)
    for side, m in models.items():
        sel = (P[:, 0] > 0) == (side == "L")
        p, nn = P[sel], N[sel]
        fr = frame(p, nn, m)
        vein = big_relief(p, nn, fr, m, veins[side])[1]
        fd = fine_detail(p, nn, fr, m, seed + (0 if side == "L" else 1000))
        height[sel] = fd["h"] + 0.60 * MM * vein
        # Cavity: crease and wrinkle depth relative to the local mean, from the fine height only.
        cav = np.clip(-fd["h"] / ((0.10 + 0.20 * fd["palmar"]) * MM), 0.0, 1.0) * (1 - fd["nail"])  # palm folds shade softly
        cavity[sel] = 1.0 - cav
        albedo[sel] = paint_albedo(albedo[sel], p, nn, fr, fd, vein, cav, seed + (0 if side == "L" else 1000))
        # Multi-scale pore, shop-grit, forearm-hair, tendon, thenar-heel and knuckle roughness breakup so light grazes organically.
        pore_r = (vnoise(p, 0.55 * MM, seed + 701) - 0.5) * 0.22 + (vnoise(p, 2.0 * MM, seed + 702) - 0.5) * 0.16
        grit_r = 0.18 * fd["dors_micro"] + 0.14 * fd["forearm_hair"] + 0.10 * fd["thenar_heel"]
        r = 0.64 + 0.05 * fd["palmar"] + 0.04 * (fr["kind"] == 0) + 0.16 * fd["crease"] + 0.05 * fd["wrist_crease"] + 0.20 * fd["wrinkle"] + grit_r
        r += 0.12 * fd["callus"] + 0.10 * fd["fold"] + 0.08 * (vnoise(p, 5 * MM, seed + 700) - 0.5) + pore_r
        r += 0.11 * fd["dry"] - 0.06 * fd["scar"] - 0.12 * fd["knuckle_pad"] - 0.10 * np.maximum(fd["tendon"], 0.0)
        r = np.clip(r, 0.42, 0.97)
        # Fingernails carry distinct satin-gloss roughness (0.22 bed .. 0.38 free edge), cleanly separated from skin.
        r = r * (1 - fd["nail"]) + fd["nail"] * (0.22 + 0.16 * fd["free_edge"])
        rough[sel] = r
        t_val_ao = (0.46 * fd["tendon_valley"] + 0.44 * fd["inter_knuck"] + 0.22 * fd["dors_micro"]
                    + 0.24 * vein + 0.18 * fd["palm_hollow"] + 0.20 * fd["thenar_heel"]
                    + 0.18 * fd["finger_side"] + 0.14 * fd["forearm_hair"] + 0.44 * fd["cuff_ao"])
        ao_map[sel] = 1.0 - np.clip(0.38 * fd["crease"] + 0.09 * fd["wrist_crease"] + 0.62 * fd["wrinkle"]
                                    + 0.36 * fd["sulcus"] + 0.18 * cav + t_val_ao, 0.0, 0.78)

    def to_img(vals, ch):
        img = np.zeros((R, R, ch), np.float32) if ch > 1 else np.zeros((R, R), np.float32)
        img[act] = vals
        return dilate(img, act, 16)

    H = to_img(height, 1)
    TS = to_img(ts_t[T], 1)
    TS[TS <= 0] = float(np.median(ts_t[T]))
    gx = (np.roll(H, -1, axis=1) - np.roll(H, 1, axis=1)) / (2.0 * TS)
    gy = (np.roll(H, -1, axis=0) - np.roll(H, 1, axis=0)) / (2.0 * TS)
    nmap = np.stack([-gx, -gy, np.ones_like(H)], axis=-1)
    nmap = nmap / np.linalg.norm(nmap, axis=-1, keepdims=True) * 0.5 + 0.5
    rimg = to_img(rough, 1)
    aoimg = to_img(ao_map, 1)
    orm = np.stack([np.clip(aoimg, 0.0, 1.0), np.clip(rimg, 0.0, 1.0), np.zeros_like(rimg)], axis=-1)
    return {"albedo": to_img(albedo, 3), "normal": nmap.astype(np.float32), "orm": orm.astype(np.float32),
            "disp": disp, "height": H, "cavity": to_img(cavity, 1), "models": models, "texel_mm": float(np.median(ts_t[T])) / MM}



def curvature(pos, tri, keep, nrm, iters=4):
    """Unsigned mean curvature per vertex (1/m), smoothed so only skin-scale curvature remains."""
    vn = vertex_normals(pos, tri, keep, nrm)
    _, wid = np.unique(np.round(pos / 1e-5).astype(np.int64), axis=0, return_inverse=True)
    wid = wid.ravel()
    t = wid[tri[keep]]
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    e = np.concatenate([e, e[:, ::-1]])
    nw = wid.max() + 1
    P = np.zeros((nw, 3)); P[wid] = pos
    Nn = np.zeros((nw, 3)); Nn[wid] = vn
    d = P[e[:, 1]] - P[e[:, 0]]
    k = -2.0 * np.einsum("ij,ij->i", Nn[e[:, 0]], d) / np.maximum(np.einsum("ij,ij->i", d, d), 1e-12)
    acc, cnt = np.zeros(nw), np.zeros(nw)
    np.add.at(acc, e[:, 0], k)
    np.add.at(cnt, e[:, 0], 1.0)
    c = acc / np.maximum(cnt, 1)
    # Open borders (the forearm cut) have one-sided neighborhoods and no meaningful curvature.
    und = np.sort(e[: len(e) // 2], axis=1)
    uk, ucount = np.unique(und[:, 0] * nw + und[:, 1], return_counts=True)
    border = np.zeros(nw, bool)
    border[uk[ucount == 1] // nw] = True
    border[uk[ucount == 1] % nw] = True
    c[border] = 0.0
    for _ in range(iters):
        acc[:] = 0
        np.add.at(acc, e[:, 0], c[e[:, 1]])
        c = 0.5 * c + 0.5 * acc / np.maximum(cnt, 1)
    return np.abs(c)[wid].astype(np.float32)


def bake_vertex_fields(R, uv, tri, keep, vals):
    """Interpolate per-vertex values (V, C) into a UV atlas of size R, with dilated gutters."""
    tid, bary = rasterize_ids(R, uv, np.nonzero(keep)[0])
    act = tid >= 0
    out = np.zeros((R, R, vals.shape[1]), np.float32)
    out[act] = np.einsum("ij,ijk->ik", bary[act], vals[tri[tid[act]]])
    return dilate(out, act, 8)


def displace(part, disp):
    """Move vertices along their normals by disp and give the corners the new smooth normals."""
    vn = vertex_normals(part["pos"], part["tri"], part["keep"], part["nrm"])
    part["pos"] = (part["pos"] + vn * disp[:, None]).astype(np.float32)
    vn = vertex_normals(part["pos"], part["tri"], part["keep"], part["nrm"])
    part["nrm"] = vn[part["tri"]].astype(np.float32)


# ---------------------------------------------------------------------------
# Forearm hair cards
# ---------------------------------------------------------------------------
def strand_texture(w=256, h=1024, seed=3):
    """RGBA strand clump for hair cards; row 0 is the root end. Transparent texels stay mid-gray."""
    rng = np.random.default_rng(seed)
    img = np.zeros((h, w, 4), np.float32)
    img[..., :3] = 0.5
    ys = np.arange(h, dtype=np.float32)[:, None]
    xs = np.arange(w, dtype=np.float32)[None, :]
    for i in range(7):
        x0 = (0.10 + 0.80 * (i + rng.uniform(0.2, 0.8)) / 7) * w
        length = rng.uniform(0.55, 1.0) * h
        bend = rng.uniform(-0.32, 0.32) * w
        t = ys / length
        cx = x0 + bend * t * t + 6.0 * np.sin(t * rng.uniform(3, 7) + rng.uniform(0, 6))
        width = (3.6 * (1.0 - 0.6 * np.clip(t, 0, 1))) * rng.uniform(0.7, 1.2)
        a = np.clip(1.0 - np.abs(xs - cx) / np.maximum(width, 0.5), 0.0, 1.0) * (t <= 1.0) * smooth(1.0, 0.85, t)
        # Strands differ in shade, and tips go lighter, as fine body hair does against the light.
        lum = rng.uniform(0.6, 1.45) * (1.0 + 0.7 * np.clip(t, 0, 1))
        new = a > img[..., 3]
        img[..., 3] = np.maximum(img[..., 3], a)
        img[..., :3] = np.where(new[..., None], 0.5 * lum[:, :, None], img[..., :3])
    return img


def hair_cards(pos, tri, keep, nrm, models, seed=11):
    """Cards lying almost flat on the forearm and, sparser, on the wrist end of the back of the hand."""
    rng = np.random.default_rng(seed)
    t = np.nonzero(keep)[0]
    v = pos[tri[t]]
    area = 0.5 * np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1)
    cen = v.mean(axis=1)
    cn = _rows_norm(nrm[t].sum(axis=1))
    dens = np.zeros(len(t), np.float32)
    flow = np.zeros((len(t), 3), np.float32)
    for side, m in models.items():
        sel = (cen[:, 0] > 0) == (side == "L")
        fr = frame(cen[sel], cn[sel], m)
        sg = 1.0 if side == "L" else -1.0
        fore = (fr["kind"] == 0) * 1.1e5 * smooth(-0.6, 0.1, fr["hd"])
        back = (fr["kind"] == 1) | (fr["kind"] == 2)
        # The back of the hand keeps a few strands near the wrist; finger hair read as scratches.
        hand = back * 0.5e4 * smooth(0.5, 0.12, fr["y"] / m["hl"]) * smooth(0.1, 0.5, fr["hd"])
        dens[sel] = fore + hand
        # Forearm hair streams toward the elbow and the little-finger side; on the hand, toward the fingers.
        f_dir = np.where((fr["kind"] == 0)[:, None], -m["along"] - 0.45 * sg * m["lat"], m["along"] - 0.3 * sg * m["lat"])
        flow[sel] = f_dir
    n_cards = rng.poisson(area * dens)
    idx = np.repeat(np.arange(len(t)), n_cards)
    k = len(idx)
    r1, r2 = rng.random(k), rng.random(k)
    flip = r1 + r2 > 1
    r1, r2 = np.where(flip, 1 - r1, r1), np.where(flip, 1 - r2, r2)
    vi = v[idx]
    p = vi[:, 0] + (vi[:, 1] - vi[:, 0]) * r1[:, None] + (vi[:, 2] - vi[:, 0]) * r2[:, None]
    n = cn[idx]
    d = flow[idx] - n * np.einsum("ij,ij->i", flow[idx], n)[:, None]
    d = _rows_norm(d)
    b = _rows_norm(np.cross(n, d))
    ang = rng.normal(0.0, 0.22, k)[:, None]  # hair lies in one flow, as on a real forearm
    d, b = _rows_norm(d * np.cos(ang) + b * np.sin(ang)), _rows_norm(b * np.cos(ang) - d * np.sin(ang))
    on_fore = dens[idx] > 6.0e4
    length = np.where(on_fore, rng.uniform(9, 15, k), rng.uniform(5, 8, k)) * MM
    width = rng.uniform(1.0, 1.5, k) * MM
    lift = rng.uniform(0.35, 0.9, k) * MM
    # Cards follow the skin: each of five rows is snapped to the nearest skin point and lifted by a
    # clearance that grows toward the tip, and the card curves gently, like a lying hair.
    used = np.unique(tri[t])
    vn = vertex_normals(pos, tri, keep, nrm)[used]
    sp = pos[used]

    def snap(q, clear):
        out = np.empty_like(q)
        for c0 in range(0, len(q), 1024):
            qq = q[c0:c0 + 1024]
            near = np.argmin(((qq[:, None, :] - sp[None, :, :]) ** 2).sum(-1), axis=1)
            h = np.einsum("ij,ij->i", qq - sp[near], vn[near])
            out[c0:c0 + 1024] = qq + vn[near] * (clear[c0:c0 + 1024] - h)[:, None]
        return out

    curve = rng.normal(0.0, 0.2, k)
    n_rows = 5
    rows = []
    c = p.copy()
    for r in range(n_rows):
        frac = r / (n_rows - 1)
        if r:
            ang = (curve * frac)[:, None]
            step = _rows_norm(d * np.cos(ang) + b * np.sin(ang))
            c = c + step * (length / (n_rows - 1))[:, None]
        c = snap(c, 0.18 * MM + lift * frac ** 1.5)
        rows.append(c)
    edges = []
    for r, c in enumerate(rows):
        half = (0.5 * width)[:, None] * b
        edges += [snap(c - half, np.full(k, 0.18 * MM) + lift * (r / (n_rows - 1)) ** 1.5),
                  snap(c + half, np.full(k, 0.18 * MM) + lift * (r / (n_rows - 1)) ** 1.5)]
    nv = 2 * n_rows
    cp = np.stack(edges, axis=1).reshape(-1, 3)
    quad = np.concatenate([[[2 * r, 2 * r + 1, 2 * r + 3], [2 * r, 2 * r + 3, 2 * r + 2]] for r in range(n_rows - 1)])
    ctri = (np.arange(k)[:, None, None] * nv + quad[None]).reshape(-1, 3)
    uvc = np.array([[u, r / (n_rows - 1)] for r in range(n_rows) for u in (0.0, 1.0)], np.float32)
    cuv = np.tile(uvc, (k, 1))[ctri]
    cn6 = np.repeat(n, nv, axis=0)
    src = tri[t[idx]][np.arange(k), np.argmax(np.stack([1 - r1 - r2, r1, r2], 1), axis=1)]
    return {"pos": cp.astype(np.float32), "tri": ctri.astype(np.int32), "uv": cuv.astype(np.float32),
            "nrm": cn6[ctri].astype(np.float32), "src": np.repeat(src, nv)}
