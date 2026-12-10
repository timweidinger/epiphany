# Contact fitter for the first-person hand grips: adjusts finger and thumb angles so the contact regions touch
# an analytic prop (gap at most 1.2 mm) without passing through it (at most 0.2 mm). FIT_BEFORE_MM reports the
# contact of the current tools/blender/fp_hand_poses.py poses, so a run with no changes is also a contact check.
# Usage, from the repo root (env FP_HANDS_GLB overrides assets/fp_hands.glb):
#   nice blender -b --factory-startup -P tools/proofs/fp_hands/fit.py -- handle,pinch,... /path/out.json
import sys, json, math, copy
import bpy, numpy as np
from mathutils import Vector
import os
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools", "blender"))
import fp_hand_poses as F
F.GLB = os.environ.get("FP_HANDS_GLB", os.path.join(REPO, "assets", "fp_hands.glb"))
argv = sys.argv[sys.argv.index("--") + 1:]
GRIPS, OUTP = argv[0].split(","), argv[1]
SIDE = "r"
arm, body = F.load()
h = F.Hand(arm, body, SIDE)
N, AL, LT, MID, W = [np.array(v) for v in (h.N, h.ALONG, h.LAT, h.MID, h.W)]

# vertex regions from the dominant weight, skin only, this hand only
hair_mats = {i for i, m in enumerate(body.data.materials) if m and "hair" in m.name}
hair_v = set()
for poly in body.data.polygons:
    if poly.material_index in hair_mats:
        hair_v.update(poly.vertices)
gname = {g.index: g.name for g in body.vertex_groups}
rest = np.array([v.co[:] for v in body.data.vertices], np.float32)
REG = {}
for v in body.data.vertices:
    if v.index in hair_v or not v.groups:
        continue
    g = max(v.groups, key=lambda g: g.weight)
    n = gname[g.group]
    if not n.endswith("_" + SIDE):
        continue
    n = n[:-2]
    if n.startswith("finger"):
        key = n  # finger{f}_{seg}
    elif n.startswith(("metacarpal", "wrist")) and np.dot(rest[v.index] - W, N) > 0:
        key = "palm"
    else:
        key = "other"
    REG.setdefault(key, []).append(v.index)
REG = {k: np.array(v) for k, v in REG.items()}
ALLHAND = np.concatenate([v for k, v in REG.items() if k != "other"])


def evaluate_blender():
    dg = bpy.context.evaluated_depsgraph_get()
    me = body.evaluated_get(dg).data
    a = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


# Fast path: linear blend skinning of the hand vertices only, in numpy, with Blender's armature modifier switched
# off so each bone rotation in Hand.apply no longer re-skins the whole mesh. Checked against Blender's skinning below.
BONES = [b.name for b in arm.data.bones]
BIDX = {n: i for i, n in enumerate(BONES)}
WT = np.zeros((len(ALLHAND), len(BONES)), np.float32)
for row, vi in enumerate(ALLHAND):
    for g in body.data.vertices[vi].groups:
        bi = BIDX.get(gname[g.group])
        if bi is not None:
            WT[row, bi] = g.weight
WT /= np.maximum(WT.sum(axis=1, keepdims=True), 1e-9)
TO_ARM = np.array(arm.matrix_world.inverted() @ body.matrix_world, np.float64)
TO_MESH = np.linalg.inv(TO_ARM)
REST_H = np.c_[rest[ALLHAND].astype(np.float64), np.ones(len(ALLHAND))] @ TO_ARM.T
INV_REST = [np.linalg.inv(np.array(b.matrix_local)) for b in arm.data.bones]
P_OUT = rest.astype(np.float64).copy()


def evaluate():
    S = np.stack([np.array(arm.pose.bones[n].matrix) @ INV_REST[i] for i, n in enumerate(BONES)])[:, :3, :]
    blend = (WT @ S.reshape(len(BONES), 12)).reshape(-1, 3, 4)
    posed = np.einsum("vij,vj->vi", blend, REST_H)
    P_OUT[ALLHAND] = np.c_[posed, np.ones(len(posed))] @ TO_MESH.T[:, :3]
    return P_OUT


def _check_fast_skinning():
    h.apply(F.POSES["handle"])
    ref = evaluate_blender()[ALLHAND]
    err = float(np.abs(evaluate()[ALLHAND] - ref).max())
    print("SKIN_CHECK max error mm", round(err * 1000, 4))
    if err > 1e-4:
        raise RuntimeError("fast skinning disagrees with Blender by %.3f mm" % (err * 1000))
    for m in body.modifiers:
        if m.type == "ARMATURE":
            m.show_viewport = False


def hf(v):  # hand-frame offset -> armature
    return MID + N * v[0] + AL * v[1] + LT * v[2]


def hd(v):
    d = N * v[0] + AL * v[1] + LT * v[2]
    return d / np.linalg.norm(d)


def make_shape(sh):
    if sh["kind"] == "cyl":
        c, a, r, L = sh["c"], sh["a"], sh["r"], sh["len"] / 2
        def dist(P):
            q = P - c
            t = q @ a
            rad = np.linalg.norm(q - np.outer(t, a), axis=1) - r
            return np.where(np.abs(t) <= L, rad, 1.0)
        return dist
    if sh["kind"] == "slab":
        c, n, e, t = sh["c"], sh["n"], sh["e"], sh["t"] / 2
        def dist(P):
            q = P - c
            u = np.abs(q @ n) - t
            v = q @ e
            return np.where(v >= 0, u, np.sqrt(v * v + np.maximum(u, 0) ** 2) * np.where(u > 0, 1, 1) - np.minimum(u, 0) * 0 + np.where(u < 0, 0, 0))
        return dist
    if sh["kind"] == "plane":
        c, n = sh["c"], sh["n"]  # n points from the surface toward the hand
        return lambda P: (P - c) @ n


def region_min(P, dist, key):
    idx = REG.get(key)
    if idx is None:
        return 1.0
    return float(dist(P[idx]).min())


OVERHANG = ()


def cost(pose, dist, contacts, seed):
    h.apply(pose)
    P = evaluate()
    c = 0.0
    rep = {}
    for k in contacts:
        d = region_min(P, dist, k)
        rep[k] = d
        if d > 0.5 and k in OVERHANG:  # allowed to hang past the end of the part
            continue
        d = min(d, 0.03)
        c += 60 * max(0.0, d - 0.0012) * 1000 + 300 * max(0.0, -d - 0.0002) * 1000
    dall = float(dist(P[ALLHAND]).min())
    rep["all"] = dall
    if dall < -0.0002:  # name the deepest region, for the report
        rep["deepest"] = min((k for k in REG if k != "other"), key=lambda k: region_min(P, dist, k))
    c += 300 * max(0.0, -dall - 0.0002) * 1000
    # joint limits and the tendon coupling of the end joint to the middle joint
    for name in F.FINGERS:
        m, pp, d = pose["fingers"][name]
        over = max(0, m - 90) + max(0, -5 - m) + max(0, pp - 105) + max(0, -2 - pp) + max(0, d - 75) + max(0, -5 - d)
        c += 50 * over
        if pp > 20:
            c += 3 * (max(0, 0.4 * pp - 5 - d) + max(0, d - 0.85 * pp - 5))
    # stay near the seed angles
    for name in F.FINGERS:
        c += 0.02 * sum(abs(a - b) for a, b in zip(pose["fingers"][name], seed["fingers"][name]))
    c += 0.02 * sum(abs(pose["thumb"].get(k, 0) - seed["thumb"].get(k, 0)) for k in ("abd", "opp", "mcp", "ip"))
    return c, rep


# Hard joint limits in degrees (MCP, PIP, DIP): the start pose is clamped into them and no move may leave them, so a
# gap can never be closed by bending a joint past what a real finger does.
LIMITS = ((-5, 90), (-2, 105), (-5, 75))


def clamp_limits(pose):
    for name in F.FINGERS:
        pose["fingers"][name] = [min(max(a, lo), hi) for a, (lo, hi) in zip(pose["fingers"][name], LIMITS)]


def within_limits(pose):
    return all(lo <= a <= hi for name in F.FINGERS for a, (lo, hi) in zip(pose["fingers"][name], LIMITS))


def descend(pose, params, dist, contacts, seed):
    """Coordinate descent on (path, index) parameters of the pose dict."""
    best, rep = cost(pose, dist, contacts, seed)
    for step in (8, 4, 2, 1):
        for _ in range(2):
            improved = False
            moves = [[p_] for p_ in params]
            moves += [[("fingers", n_, 1, 1), ("fingers", n_, 2, -1)] for n_ in F.FINGERS]
            moves += [[("fingers", n_, 0, -1), ("fingers", n_, 1, 1)] for n_ in F.FINGERS]
            for mv in moves:
                for sgn in (1, -1):
                    cand = copy.deepcopy(pose)
                    for path in mv:
                        k = sgn * step * (path[3] if len(path) > 3 else 1)
                        if path[0] == "fingers":
                            lst = list(cand["fingers"][path[1]]); lst[path[2]] += k; cand["fingers"][path[1]] = lst
                        else:
                            cand["thumb"][path[1]] = cand["thumb"].get(path[1], 0) + k
                    if not within_limits(cand):
                        continue
                    cc, rr = cost(cand, dist, contacts, seed)
                    if cc < best - 1e-6:
                        best, rep, pose, improved = cc, rr, cand, True
            if not improved:
                break
    return pose, best, rep


SPEC = {
    "handle": {"shape": "cyl", "r": 0.013, "len": 0.11, "contacts_f": (1, 2, 3), "thumb": ("finger1_3",), "palm": True,
               "grid": ("middle",)},
    "handle_small": {"shape": "cyl", "r": 0.011, "len": 0.11, "contacts_f": (1, 2, 3), "thumb": ("finger1_3",), "palm": True,
                     "seed": "handle"},
    "cylinder": {"shape": "cyl", "r": 0.033, "len": 0.074, "overhang": ("finger5_2", "finger5_3"), "contacts_f": (1, 2, 3), "thumb": ("finger1_2", "finger1_3"), "palm": True},
    "bottle": {"shape": "cyl", "r": 0.024, "len": 0.12, "contacts_f": (1, 2, 3), "thumb": ("finger1_2", "finger1_3"), "palm": True,
               "seed": "cylinder"},
    "pinch": {"shape": "cyl", "r": 0.005, "len": 0.03, "pads": True, "axis": (1.0, 0.0, 0.0), "seed_pose": "fit_pinch", "contacts": ("finger2_3", "finger1_3")},
    "pen": {"shape": "cyl", "r": 0.0035, "len": 0.17, "pads": True, "contacts": ("finger2_3", "finger1_3", "finger3_3")},
    "can": {"shape": "cyl", "r": 0.05, "len": 0.15, "contacts_f": (2, 3), "thumb": ("finger1_3",), "palm": True,
            "seed": "cylinder"},
    "book": {"shape": "slab", "t": 0.015, "edge_along": -0.035, "seed_inline": {
                 "fingers": {"index": (12, 14, 6), "middle": (12, 14, 6), "ring": (13, 15, 6), "pinky": (14, 16, 6)},
                 "spread": {"index": 6, "ring": 4, "pinky": 9}, "cup": 0,
                 "thumb": {"abd": 35, "opp": 25, "roll": 0, "mcp": 15, "ip": 10}},
             "contacts": ("finger2_3", "finger3_3", "finger4_3", "finger5_3", "finger2_2", "finger3_2", "finger1_3")},
    "flat": {"shape": "plane", "contacts": ("palm", "finger2_3", "finger3_3", "finger4_3", "finger5_3", "finger1_3")},
}

results = {}
_check_fast_skinning()
import time


def contact_regions(sp):
    if "contacts" in sp:
        return list(sp["contacts"])
    return ([f"finger{f}_{s}" for f in (2, 3, 4, 5) for s in sp["contacts_f"]] + list(sp["thumb"])
            + (["palm"] if sp.get("palm") else []))


# Check mode (env FIT_CHECK=1): measure the shipped poses of tools/blender/fp_hand_poses.py exactly as stored, with the
# part placed from the pose's own socket, and change nothing. Prints CHECK_MM <grip> {region: mm from the part}.
if os.environ.get("FIT_CHECK"):
    for grip in GRIPS:
        sp, pose = SPEC[grip], F.POSES[grip]
        OVERHANG = sp.get("overhang", ())
        at, axis = pose["socket"]["at"], pose["socket"]["axis"]
        if sp["shape"] == "cyl":
            shape = {"kind": "cyl", "c": hf(at), "a": hd(axis), "r": pose.get("radius", sp["r"]), "len": sp["len"]}
        elif sp["shape"] == "slab":
            shape = {"kind": "slab", "c": hf(at), "n": N, "e": AL, "t": sp["t"]}
        else:
            shape = {"kind": "plane", "c": hf(at), "n": -N}
        h.apply(pose)
        P = evaluate()
        dist = make_shape(shape)
        rep = {k: round(region_min(P, dist, k) * 1000, 1) for k in contact_regions(sp)}
        allr = {k: region_min(P, dist, k) for k in REG if k != "other"}
        worst = min(allr, key=allr.get)
        rep["all"], rep["deepest"] = round(allr[worst] * 1000, 1), worst
        print("CHECK_MM", grip, json.dumps(rep))
    sys.exit(0)
for grip in GRIPS:
    t_grip = time.time()
    sp = SPEC[grip]
    OVERHANG = sp.get("overhang", ())
    seed = copy.deepcopy(sp["seed_inline"]) if "seed_inline" in sp else copy.deepcopy(F.POSES[sp.get("seed", grip)])
    seed.setdefault("thumb", {})
    pose = copy.deepcopy(seed)
    clamp_limits(pose)
    if sp.get("axis"):
        seed.setdefault("socket", {})["axis"] = list(sp["axis"])
    sock = dict(seed.get("socket", {}))
    h.apply(pose)
    if sp["shape"] == "cyl":
        if sp.get("pads"):
            pads = (np.array(h.pad("finger1_3")) + np.array(h.pad("finger2_3"))) / 2
            at = [float(np.dot(pads - MID, N)), float(np.dot(pads - MID, AL)), float(np.dot(pads - MID, LT))]
        else:
            at = list(sock["at"])
        shape = {"kind": "cyl", "a": hd(sock["axis"]), "r": sp["r"], "len": sp["len"]}
        # palm contact first: slide the part along the palm normal until the palm touches it
        if sp.get("palm"):
            for _ in range(3):
                shape["c"] = hf(at)
                d = region_min(evaluate(), make_shape(shape), "palm")
                at[0] -= d - 0.0005
        shape["c"] = hf(at)
        sock = {"at": [round(x, 5) for x in at], "axis": list(sock["axis"])}
    elif sp["shape"] == "slab":
        off = 0.02
        def slab_at(off):
            return {"kind": "slab", "c": hf([off + sp["t"] / 2, sp["edge_along"], 0.0]), "n": N, "e": AL, "t": sp["t"]}
        for _ in range(3):
            shape = slab_at(off)
            P_ = evaluate()
            d = min(region_min(P_, make_shape(shape), k) for k in ("finger2_2", "finger3_2", "finger4_2"))
            off -= d - 0.0005
        shape = slab_at(off)
        sock = {"at": [round(off + sp["t"] / 2, 5), sp["edge_along"], 0.0], "axis": [0.0, 0.0, 1.0]}
    else:
        # board under the palm: plane offset so the palm touches it. The thumb's fleshy base (finger1_1) is part of
        # the palm surface here, and on a flat board it touches first.
        n = -N
        P = evaluate()
        dpal = (P[np.concatenate([REG["palm"], REG["finger1_1"]])] - MID) @ N
        c = MID + N * (float(dpal.max()) + 0.0005)
        shape = {"kind": "plane", "c": c, "n": n}
        sock = {"at": [round(float(dpal.max()) + 0.0005, 5), -0.03, 0.0], "axis": [0.0, 0.0, 1.0]}
    dist = make_shape(shape)
    if "contacts" in sp:
        contacts = list(sp["contacts"])
    else:
        contacts = [f"finger{f}_{s}" for f in (2, 3, 4, 5) for s in sp["contacts_f"]] + list(sp["thumb"]) + (["palm"] if sp.get("palm") else [])
    params = [("fingers", n_, i) for n_ in F.FINGERS for i in range(3)] + [("thumb", k, 0) for k in ("abd", "opp", "mcp", "ip")]
    before = cost(pose, dist, contacts, seed)[1]
    # Coarse grid over a finger's three joints first, for fingers where descent stalls between a bowed and a closed wrap.
    for name in sp.get("grid", ()):
        best_g = None
        for m in range(0, 91, 10):
            for pp in range(0, 106, 15):
                for d in sorted({int(0.4 * pp), int(0.7 * pp)}):
                    cand = copy.deepcopy(pose)
                    cand["fingers"][name] = [m, pp, d]
                    cc = cost(cand, dist, contacts, seed)[0]
                    if best_g is None or cc < best_g[0]:
                        best_g = (cc, [m, pp, d])
        pose["fingers"][name] = best_g[1]
        print("FIT_GRID", grip, name, best_g[1], round(best_g[0], 1))
    pose, best, rep = descend(pose, params, dist, contacts, seed)
    if sp.get("pads"):
        for _ in range(2):
            h.apply(pose)
            pt, pi = np.array(h.pad("finger1_3")), np.array(h.pad("finger2_3"))
            u = (pt - pi) / np.linalg.norm(pt - pi)
            shape["c"] = shape["c"] + u * (rep["finger1_3"] - rep["finger2_3"]) / 2
            dist = make_shape(shape)
            pose, best, rep = descend(pose, params, dist, contacts, seed)
    if sp.get("pads"):
        d = shape["c"] - MID
        sock = {"at": [round(float(d @ N), 5), round(float(d @ AL), 5), round(float(d @ LT), 5)], "axis": list(seed["socket"]["axis"])}
    pose["socket"] = sock
    if "radius" in seed or sp["shape"] == "cyl":
        pose["radius"] = sp.get("r")
    results[grip] = pose
    fmt = lambda r: {k: (round(v * 1000, 1) if isinstance(v, float) else v) for k, v in r.items()}
    print("FIT", grip, "cost", round(best, 2), "seconds", round(time.time() - t_grip, 1))
    print("FIT_BEFORE_MM", grip, json.dumps(fmt(before)))
    print("FIT_AFTER_MM", grip, json.dumps(fmt(rep)))
    print("FIT_POSE", grip, json.dumps({k: pose[k] for k in ("fingers", "thumb", "socket")}))
json.dump(results, open(OUTP, "w"), indent=1)
