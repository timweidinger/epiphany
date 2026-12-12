"""
Sedan body skin for the Act 1 car (Blender 5.2). Builds the outer skin from a structured cage, subdivides it,
splits it into panels along the cage's own lines, rolls every panel edge into the shut line, and cuts the
wheel openings as true circles.

The cage has two parts that share their boundary:
- the top patch: rows along z (hood, cowl, windshield, roof, rear window, trunk), columns across the car
  (shoulder S, mid glass G, outer pillar edge Eo, inner pillar edge Ei, three crown lines, center);
- the band: one station per boundary vertex of the top patch, running down the sides and both ends to the
  bottom edge (rocker, bumpers).
Every panel boundary (hood, fenders, doors, glass, lamps, bumpers, trunk) lies on a cage line, so it is a smooth
curve on the subdivided surface. Car-local glTF coordinates, see car_frame.py.
"""

import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector

import car_frame as cf
import gw_common as gw

# ---------------------------------------------------------------------------
# Profiles (all functions of z, car-local)
# ---------------------------------------------------------------------------


def _pchip(xs, ys):
    """Monotone cubic interpolation (Fritsch-Carlson); returns f(x)."""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    h = np.diff(xs)
    d = np.diff(ys) / h
    m = np.zeros_like(ys)
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(xs) - 1):
        if d[i - 1] * d[i] <= 0:
            m[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])

    def f(x):
        x = float(np.clip(x, xs[0], xs[-1]))
        i = int(np.clip(np.searchsorted(xs, x) - 1, 0, len(xs) - 2))
        t = (x - xs[i]) / h[i]
        h00, h10, h01, h11 = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t, -2 * t**3 + 3 * t**2, t**3 - t**2
        return h00 * ys[i] + h10 * h[i] * m[i] + h01 * ys[i + 1] + h11 * h[i] * m[i + 1]

    return f


# Center top line: hood crown, cowl, windshield, roof, rear window, trunk
_TOP = [(-2.02, 0.745), (-1.70, 0.805), (-1.35, 0.858), (-1.10, 0.890), (-0.95, 0.912),
        (-0.90, 0.958), (-0.60, 1.110), (-0.30, 1.262), (-0.08, 1.352), (0.10, 1.380), (0.30, 1.385),
        (0.55, 1.378), (0.78, 1.352), (0.95, 1.275), (1.10, 1.185), (1.25, 1.085), (1.40, 0.992),
        (1.60, 0.998), (1.85, 0.993), (2.12, 0.962)]
y_top = _pchip(*zip(*_TOP))

# Shoulder: fender tops, belt line, rear quarter tops
_SHY = [(-2.02, 0.722), (-1.70, 0.785), (-1.35, 0.842), (-1.05, 0.880), (-0.93, 0.902), (-0.86, 0.935),
        (-0.60, 0.962), (0.00, 0.982), (0.60, 0.995), (1.06, 1.004), (1.25, 0.995), (1.40, 0.975),
        (1.80, 0.968), (2.12, 0.942)]
y_sh = _pchip(*zip(*_SHY))


def x_sh(z):
    """Half width of the shoulder line in plan view, rounded at both ends."""
    x = 0.806
    if z < -1.80:
        t = (z + 1.80) / (-2.02 + 1.80)  # 0 at -1.80, 1 at the front row
        x = 0.806 - 0.082 * t**1.8
    elif z > 1.90:
        t = (z - 1.90) / (2.12 - 1.90)
        x = 0.806 - 0.058 * t**1.8
    return x


def edges(z):
    """(x_Eo, y_Eo, x_Ei, y_Ei): outer and inner pillar edge lines (hood and trunk shut lines at the ends)."""
    xs, ys, yt = x_sh(z), y_sh(z), y_top(z)
    if z < -0.95 or z > 1.40:
        x_ei = 0.655 if z < 0 else 0.668
        if z < -1.85:  # hood corners round off toward the grille
            x_ei -= 0.045 * ((z + 1.85) / (-2.02 + 1.85)) ** 2
        if z > 1.98:
            x_ei -= 0.03 * ((z - 1.98) / (2.12 - 1.98)) ** 2
        y_ei = yt - 0.020 * (x_ei / 0.66) ** 2
        x_eo = 0.5 * (xs + x_ei)
        y_eo = 0.5 * (ys + y_ei) + 0.004
        return x_eo, y_eo, x_ei, y_ei
    crown = 0.034
    y_eo = max(ys + 0.006, yt - crown - 0.010)
    h = y_eo - ys
    x_eo = max(0.590, xs - h * math.tan(math.radians(29.0)))
    x_ei = x_eo - 0.040
    y_ei = max(y_eo + 0.010, yt - crown)
    return x_eo, y_eo, x_ei, y_ei


def top_y_at(x, z):
    """Outer skin height at (x, z) inside the greenhouse or over the hood and trunk (crown between the Ei lines)."""
    cols = top_columns(z)
    half = sorted((abs(px), py) for px, py in cols[7:])
    ax = abs(x)
    for (x0, y0), (x1, y1) in zip(half[:-1], half[1:]):
        if x0 <= ax <= x1:
            return y0 + (y1 - y0) * (ax - x0) / max(1e-9, x1 - x0)
    return half[-1][1]


def inner_top_y(x, z, inset=0.045):
    """Underside of the roof structure: the headliner and pillar trims hang from here."""
    return top_y_at(x, z) - inset


Z_ROWS = [-2.02, -1.97, -1.86, -1.70, -1.52, -1.34, -1.17, -1.05, -0.95, -0.90, -0.86, -0.74, -0.58, -0.40,
          -0.22, -0.08, 0.04, 0.15, 0.21, 0.25, 0.40, 0.55, 0.68, 0.78, 0.88, 0.95, 1.06, 1.18, 1.30, 1.40,
          1.50, 1.64, 1.80, 1.95, 2.05, 2.12]
CROWN_F = (0.60, 0.46, 0.24)  # crown columns as fractions of x_Ei (the hood's c4 and c5 land on the lamp edges)


def top_columns(z):
    """15 points (x, y) across the top at row z, left shoulder to right shoulder."""
    xs, ys = x_sh(z), y_sh(z)
    x_eo, y_eo, x_ei, y_ei = edges(z)
    yt = y_top(z)
    hg = y_eo - ys
    xg = 0.5 * (xs + x_eo) + 0.010 * min(1.0, hg / 0.3)  # side glass bows out a little
    yg = 0.5 * (ys + y_eo)
    half = [(xs, ys), (xg, yg), (x_eo, y_eo), (x_ei, y_ei)]
    yt_c = yt
    if z < -0.96 and z > -2.01:
        hz = _smooth((z - (-2.01)) / 0.16) * _smooth(((-0.96) - z) / 0.14)
        yt_c = yt + 0.0145 * hz
    else:
        hz = 0.0
    for f in CROWN_F:
        x = f * x_ei
        yc = y_ei + (yt - y_ei) * (1.0 - f**2.2)
        if hz > 0.0:
            # 1990s stamped Detroit sedan hood: twin longitudinal power-bulge creases framing a subtle center ridge.
            if abs(f - 0.60) < 0.02:
                yc -= 0.0028 * hz
            elif abs(f - 0.46) < 0.02:
                yc += 0.0042 * hz
            elif abs(f - 0.24) < 0.02:
                yc += 0.0110 * hz
        half.append((x, yc))
    left = [(-x, y) for x, y in half]
    right = [(x, y) for x, y in reversed(half)]
    return left + [(0.0, yt_c)] + right


# Band rows below the shoulder: (y target, outward offset) for the sides, the front face and the rear face
SIDE_ROWS = [(None, 0.0), (-0.030, 0.015), (0.760, 0.040), (0.620, 0.047), (0.520, 0.047), (0.464, 0.046),
             (0.418, 0.043), (0.300, 0.026), (0.205, 0.000), (0.168, -0.040)]
FRONT_ROWS = [(None, 0.0), (-0.020, 0.018), (0.668, 0.048), (0.602, 0.075), (0.552, 0.100), (0.470, 0.160),
              (0.410, 0.170), (0.312, 0.158), (0.232, 0.110), (0.212, 0.060)]
REAR_ROWS = [(None, 0.0), (-0.032, 0.030), (0.800, 0.058), (0.665, 0.072), (0.560, 0.075), (0.478, 0.093),
             (0.426, 0.097), (0.330, 0.090), (0.262, 0.052), (0.242, 0.000)]
STRIP_K = 5  # band row between the two strip lines: bumper rub strips and door moldings
N_BAND = len(SIDE_ROWS)


def _rows_y(rows, ys):
    out, prev = [], ys
    for i, (yt, d) in enumerate(rows):
        if i == 0:
            y = ys
        elif yt < 0:
            y = ys + yt
        else:
            y = min(yt, prev - 0.022)
        out.append((y, d))
        prev = y
    return out


def _smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------------------
# Panel classification of cage faces
# ---------------------------------------------------------------------------
PANELS = ["body", "hood", "trunk", "cowl", "fender_l", "fender_r", "door_fl", "door_fr", "door_rl", "door_rr",
          "glass_windshield", "glass_rear", "glass_fl", "glass_fr", "glass_rl", "glass_rr", "pillar_b_l",
          "pillar_b_r", "bumper_f", "bumper_r", "headlamp_l", "headlamp_r", "taillamp_l", "taillamp_r", "grille",
          "grille_surround", "trunk_face", "strip_f", "strip_r", "molding_fl", "molding_fr", "molding_rl",
          "molding_rr", "intake"]


def _side(x):
    return "l" if x < 0 else "r"


def classify_top(zm, c):
    outer = c in (0, 1, 12, 13)
    rail = c in (2, 11)
    s = "l" if c < 7 else "r"
    if zm < -0.95:
        return "hood" if not (outer or rail) else "fender_" + s
    if zm < -0.90:
        return "cowl" if not (outer or rail) else "fender_" + s
    if zm < -0.86:
        return "glass_windshield" if not (outer or rail) else ("body" if rail else "fender_" + s)
    if rail:
        return "body" if zm < 1.40 else "body"
    if not outer:
        if zm < -0.08:
            return "glass_windshield"
        if zm < 0.78:
            return "body"
        if zm < 1.40:
            return "glass_rear"
        return "trunk"
    if zm < 0.15:
        return "glass_f" + s
    if zm < 0.25:
        return "pillar_b_" + s
    if zm < 0.95:
        return "glass_r" + s
    return "body"


def classify_band(xm, zm, k, w_end):
    s = _side(xm)
    ax = abs(xm)
    if w_end > 0.6 and zm < 0:
        if k == STRIP_K:
            return "strip_f"
        if k == 7 and ax < 0.46:
            return "intake"
        if k >= 4:
            return "bumper_f"
        if ax > 0.345:
            return "headlamp_" + s
        if ax < 0.285:
            return "grille"
        return "grille_surround"
    if w_end > 0.6 and zm > 0:
        if k == STRIP_K:
            return "strip_r"
        if k >= 4:
            return "bumper_r"
        if k == 0:
            return "trunk" if ax < 0.66 else "body"
        if k in (1, 2):
            return "taillamp_" + s if ax > 0.38 else "trunk"
        return "body"
    if zm < -0.86:
        if k >= 4 and zm < -1.62:
            return "strip_f" if k == STRIP_K else "bumper_f"
        return "fender_" + s
    if zm < 0.21:
        return ("molding_f" + s if k == STRIP_K else "door_f" + s) if k < 7 else "body"
    if zm < 1.06:
        return ("molding_r" + s if k == STRIP_K else "door_r" + s) if k < 7 else "body"
    if k >= 4 and zm > 1.70:
        return "strip_r" if k == STRIP_K else "bumper_r"
    if 1 <= k <= 2 and zm > 2.02 and ax > 0.6:
        return "taillamp_" + s
    return "body"


# ---------------------------------------------------------------------------
# Cage
# ---------------------------------------------------------------------------
def build_cage():
    """Returns (verts (V,3) glTF, quads [(a,b,c,d)], panel per quad, crease edge set {(a,b)})."""
    verts, quads, panel = [], [], []
    R, C = len(Z_ROWS), 15
    T = [[0] * C for _ in range(R)]
    for r, z in enumerate(Z_ROWS):
        for c, (x, y) in enumerate(top_columns(z)):
            T[r][c] = len(verts)
            verts.append((x, y, z))
    for r in range(R - 1):
        zm = 0.5 * (Z_ROWS[r] + Z_ROWS[r + 1])
        for c in range(C - 1):
            quads.append((T[r][c], T[r][c + 1], T[r + 1][c + 1], T[r + 1][c]))
            panel.append(classify_top(zm, c))

    loop = [T[0][c] for c in range(C)] + [T[r][C - 1] for r in range(1, R)] + \
           [T[R - 1][c] for c in range(C - 2, -1, -1)] + [T[r][0] for r in range(R - 2, 0, -1)]
    n = len(loop)
    P = np.array([verts[i] for i in loop])
    B = []
    w_ends = []
    for s in range(n):
        p0, p1 = P[(s - 1) % n], P[(s + 1) % n]
        t = np.array([p1[0] - p0[0], p1[2] - p0[2]])
        t /= np.linalg.norm(t)
        nrm = np.array([t[1], -t[0]])
        if nrm[0] * P[s][0] + nrm[1] * (P[s][2] - 0.0) * 0.4 < 0:
            nrm = -nrm
        w_end = abs(nrm[1])
        w_ends.append(w_end)
        x, ys, z = P[s]
        side = _rows_y(SIDE_ROWS, ys)
        end = _rows_y(FRONT_ROWS if z < 0 else REAR_ROWS, ys)
        wb = _smooth((w_end - 0.25) / 0.6)
        col = [loop[s]]
        for k in range(1, N_BAND):
            y = side[k][0] * (1 - wb) + end[k][0] * wb
            d = side[k][1] * (1 - wb) + end[k][1] * wb
            col.append(len(verts))
            verts.append((x + nrm[0] * d, y, z + nrm[1] * d))
        B.append(col)
    for s in range(n):
        s1 = (s + 1) % n
        wm = 0.5 * (w_ends[s] + w_ends[s1])
        for k in range(N_BAND - 1):
            q = (B[s][k], B[s1][k], B[s1][k + 1], B[s][k + 1])
            quads.append(q)
            cen = np.mean([verts[i] for i in q], axis=0)
            panel.append(classify_band(cen[0], cen[2], k, wm))
    # Wind every quad outward, away from the car's spine (a line along z at y = 0.55)
    V = np.array(verts)
    for i, q in enumerate(quads):
        p = V[list(q)]
        nrm = np.cross(p[1] - p[0], p[3] - p[0])
        c = p.mean(axis=0)
        out = c - np.array([0.0, 0.55, float(np.clip(c[2], -1.35, 1.35))])
        if np.dot(nrm, out) < 0:
            quads[i] = q[::-1]
    creases = {}
    for s in range(n):  # open bottom edge
        a, b = B[s][N_BAND - 1], B[(s + 1) % n][N_BAND - 1]
        creases[(min(a, b), max(a, b))] = 1.0
    # Subtle stamped longitudinal hood character creases (twin power-bulge shoulders at c=5,9 and soft center ridge at c=7)
    for r in range(R - 1):
        if Z_ROWS[r] >= -1.97 and Z_ROWS[r + 1] <= -0.95:
            for c_idx, weight in ((5, 0.36), (9, 0.36), (7, 0.24)):
                a, b = T[r][c_idx], T[r + 1][c_idx]
                creases[(min(a, b), max(a, b))] = weight
    return np.array(verts), quads, panel, creases


# ---------------------------------------------------------------------------
# Subdivided skin split into panels
# ---------------------------------------------------------------------------
def subdivided_skin(levels=3):
    verts, quads, panel, creases = build_cage()
    me = bpy.data.meshes.new("car_skin_cage")
    bverts = [gw.g2b(*v) for v in verts]
    me.from_pydata(bverts, [], quads)
    me.update()
    attr = me.attributes.new("panel", "INT", "FACE")
    attr.data.foreach_set("value", np.array([PANELS.index(p) for p in panel], dtype=np.int32))
    # Hard lines: every panel boundary keeps its curve through subdivision
    ekey = {tuple(sorted(e.vertices)): e.index for e in me.edges}
    crease = me.attributes.new("crease_edge", "FLOAT", "EDGE")
    vals = np.zeros(len(me.edges), dtype=np.float32)
    for (a, b), w in creases.items():
        vals[ekey[(a, b)]] = w
    crease.data.foreach_set("value", vals)
    obj = bpy.data.objects.new("car_skin_tmp", me)
    gw.link(obj)
    mod = obj.modifiers.new("subd", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels
    mod.use_limit_surface = True
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier="subd")
    return obj


def split_panels(skin_obj, unions=None):
    """{panel name: bmesh} of the subdivided skin, one per panel, in Blender coords. unions maps an extra name to a
    list of panels whose faces it keeps together (for outlines that span several panels, such as a door opening)."""
    me = skin_obj.data
    pan = np.empty(len(me.polygons), dtype=np.int32)
    me.attributes["panel"].data.foreach_get("value", pan)
    groups = {PANELS[pid]: {int(pid)} for pid in np.unique(pan)}
    for name, members in (unions or {}).items():
        groups[name] = {PANELS.index(m) for m in members}
    out = {}
    for name, pids in groups.items():
        bm = bmesh.new()
        bm.from_mesh(me)
        layer = bm.faces.layers.int.get("panel")
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[layer] not in pids], context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        out[name] = bm
    bpy.data.objects.remove(skin_obj)
    bpy.data.meshes.remove(me)
    return out


def cut_arches(bm):
    """Remove the skin inside both wheel openings, snap the cut to a smooth circle and turn a clean flange inward."""
    from mathutils.bvhtree import BVHTree

    arch_layer = bm.verts.layers.int.verify()
    # Keep a BVH of the exact Catmull-Clark outer skin before cutting so snapped/relaxed arch vertices project back
    # onto the true C2-smooth fender surface with zero radial step or shading crease over the wheel well.
    orig_bvh = BVHTree.FromBMesh(bm)

    def project_x(side, y_b, z_b, fallback):
        hit = orig_bvh.ray_cast(Vector((side * 2.0, y_b, z_b)), Vector((-side, 0.0, 0.0)))
        if hit[0] is not None:
            return hit[0].x
        near = orig_bvh.find_nearest(Vector((fallback, y_b, z_b)))
        return near[0].x if near[0] is not None else fallback

    for az in (cf.FRONT_AXLE_Z, cf.REAR_AXLE_Z):
        cy, cz, R = cf.WHEEL_Y, az, cf.ARCH_RADIUS
        # skin coordinates are Blender: (x, -z, y)
        kill = []
        for f in bm.faces:
            c = f.calc_center_median()
            if abs(c.x) > 0.45 and math.hypot(-c.y - cz, c.z - cy) < R:
                kill.append(f)
        if not kill:
            continue
        # only the edge made by this cut moves onto the circle, never the panel's own bottom edge
        touched = {v for f in kill for v in f.verts if not v.is_boundary}
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        rim = [v for v in touched if v.is_valid and v.is_boundary]
        rim_set = set(rim)
        for v in rim:
            side = -1.0 if v.co.x < 0 else 1.0
            a = math.atan2(v.co.z - cy, -v.co.y - cz)
            ny = -(cz + R * math.cos(a))
            nz = cy + R * math.sin(a)
            v.co.y = ny
            v.co.z = nz
            v.co.x = project_x(side, ny, nz, v.co.x)
        # Gently relax the 1-ring and 2-ring interior vertices in (y, z) and project onto the exact original skin.
        ring1 = {e.other_vert(v) for v in rim for e in v.link_edges if e.other_vert(v) not in rim_set}
        ring2 = {e.other_vert(v) for v in ring1 for e in v.link_edges if e.other_vert(v) not in rim_set and e.other_vert(v) not in ring1}
        relax = [v for v in (ring1 | ring2) if v.is_valid and not v.is_boundary]
        for _ in range(5):
            next_pos = {}
            for v in relax:
                nbrs = [e.other_vert(v) for e in v.link_edges]
                if not nbrs:
                    continue
                ny = 0.65 * v.co.y + 0.35 * (sum(u.co.y for u in nbrs) / len(nbrs))
                nz = 0.65 * v.co.z + 0.35 * (sum(u.co.z for u in nbrs) / len(nbrs))
                dz = -ny - cz
                dy = nz - cy
                rr = math.hypot(dz, dy)
                if rr < R + 0.008:
                    sc = (R + 0.008) / max(rr, 1e-6)
                    ny = -(cz + dz * sc)
                    nz = cy + dy * sc
                side = -1.0 if v.co.x < 0 else 1.0
                nx = project_x(side, ny, nz, v.co.x)
                next_pos[v] = (nx, ny, nz)
            for v, (nx, ny, nz) in next_pos.items():
                v.co.x, v.co.y, v.co.z = nx, ny, nz

        edges = [e for e in bm.edges if e.is_boundary and all(v in rim_set for v in e.verts)]
        if edges:
            res = bmesh.ops.extrude_edge_only(bm, edges=edges)
            flange_verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
            for v in flange_verts:
                v.co.x -= math.copysign(0.030, v.co.x)
                a = math.atan2(v.co.z - cy, -v.co.y - cz)
                v.co.y = -(cz + (R + 0.004) * math.cos(a))
                v.co.z = cy + (R + 0.004) * math.sin(a)
                v[arch_layer] = 1
            for f in [g for g in res["geom"] if isinstance(g, bmesh.types.BMFace)]:
                f.material_index = 1


def _extrude_ring(bm, edges):
    """Extrude boundary edges; returns {new vert: the vert it was extruded from}."""
    res = bmesh.ops.extrude_edge_only(bm, edges=edges)
    new = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
    newset = set(new)
    out = {}
    for v in new:
        for e in v.link_edges:
            o = e.other_vert(v)
            if o not in newset and (o.co - v.co).length < 1e-6:
                out[v] = o
                break
    return out


def roll_edges(bm, gap=0.0022, depth=0.022, roll=0.0035):
    """Pull the panel's boundary back by half the shut-line gap and turn a clean flange into the shut line."""
    bm.normal_update()
    arch_layer = bm.verts.layers.int.active
    def is_arch_flange(v):
        return arch_layer is not None and v[arch_layer] == 1

    moves = {}
    for v in [v for v in bm.verts if v.is_boundary and not is_arch_flange(v)]:
        n = v.normal.copy()
        inward = Vector((0, 0, 0))
        for f in v.link_faces:
            inward += f.calc_center_median() - v.co
        inward -= n * inward.dot(n)
        if inward.length > 1e-9:
            inward.normalize()
        moves[v] = (inward, n)
        v.co += inward * gap * 0.5
    # Drop ring1 straight along -n (no acute fold-back under the skin that pinches or inverts normals)
    roll_edges_1 = [e for e in bm.edges if e.is_boundary and all(v in moves for v in e.verts)]
    if not roll_edges_1:
        return bm
    ring1 = _extrude_ring(bm, roll_edges_1)
    for v, s in ring1.items():
        inward, n = moves[s]
        v.co -= n * roll
    ring2 = _extrude_ring(bm, [e for e in bm.edges if e.is_boundary and all(v in ring1 for v in e.verts)])
    for v, s in ring2.items():
        inward, n = moves[ring1[s]]
        v.co += inward * roll * 0.25 - n * (depth - roll)
    for f in {f for v in ring2 for f in v.link_faces}:
        f.material_index = 1
    return bm
