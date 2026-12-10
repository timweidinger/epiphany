#!/usr/bin/env python3
"""
Engine bay of the Act 1 sedan (Blender 5.2): a transverse 1.8 L inline-4, front-wheel drive, late 1990s.

build_engine_bay(parent) adds every bay object under 'parent' (an empty at the car origin, car-local glTF
meters, see car_frame.py). garage_car.py calls it; the body, hood and wheels are built there.

Layout, seen from the driver's side front corner: radiator across the front with the battery behind its left
tank; the engine's accessory drive faces the right fender; the stock plastic thermostat valve sits on a strap
bracket off the left end of the cylinder head, in the 19 mm bypass circuit, with three hoses: one to the head,
one to the radiator's left tank and one back along the front of the engine to the water pump's bypass pipe.

Standalone: blender --background --python tools/blender/car_engine.py
renders previews of the bay (with gray stand-ins for the fenders, cowl and open hood) to /tmp/claude-1000.
"""

import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_frame as F  # noqa: E402
import gw_common as gw  # noqa: E402

ENGINE_NODES = [
    "car_engine_bay", "splash_shield", "radiator", "radiator_cap", "radiator_drain_cock", "upper_radiator_hose",
    "lower_radiator_hose", "stock_valve", "stock_valve_hose_inlet", "stock_valve_hose_bypass", "stock_valve_hose_radiator",
    "stock_valve_clamp_0", "stock_valve_clamp_1", "stock_valve_clamp_2",
    "stock_valve_clamp_screw_0", "stock_valve_clamp_screw_1", "stock_valve_clamp_screw_2",
    "stock_valve_bolt_0", "stock_valve_bolt_1", "coolant_reservoir", "coolant_reservoir_level", "coolant_reservoir_cap",
    "battery", "engine_belt", "engine_pulley_crank", "engine_pulley_alternator", "engine_pulley_water_pump",
    "engine_pulley_power_steering", "hood_prop_rod_pivot",
]

# Key positions (car-local glTF meters)
VALVE_C = (-0.43, 0.745, -1.58)          # center of the stock valve body
BELT_X = 0.372                            # plane of the accessory drive
PULLEYS = {                               # name: (z, y, groove radius)
    "crank": (-1.42, 0.355, 0.070),
    "alternator": (-1.615, 0.620, 0.031),
    "water_pump": (-1.425, 0.622, 0.056),
    "power_steering": (-1.205, 0.618, 0.060),
}
RES_BOX = (0.452, 0.600, 0.480, 0.700, -1.860, -1.700)   # coolant reservoir x0, x1, y0, y1, z0, z1
RES_MIN_Y, RES_MAX_Y, RES_LEVEL_Y = 0.540, 0.620, 0.518


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------
def _grimy(name, base_srgb, rough, metal=0.0, size=512, seed=1, grime=0.3, grain=0.0004, grain_cells=120,
           grime_srgb=(0.10, 0.085, 0.07), height_extra=None, **kw):
    n_lo = gw.fbm((size, size), 4, seed, 4, periodic=True)
    n_mid = gw.fbm((size, size), 22, seed + 5, 3, periodic=True)
    n_hi = gw.fbm((size, size), grain_cells, seed + 9, 2, periodic=True)
    mask = np.clip((n_lo - 0.45) * 2.4, 0, 1) * grime + np.clip((n_mid - 0.55) * 2.0, 0, 1) * grime * 0.5
    mask = np.clip(mask, 0, 0.9)[:, :, None]
    col = np.asarray(base_srgb, np.float32) * (0.94 + 0.12 * n_mid[:, :, None])
    col = col * (1 - mask) + np.asarray(grime_srgb, np.float32) * mask
    orm = np.ones((size, size, 3), np.float32)
    orm[:, :, 1] = np.clip(rough + 0.22 * mask[:, :, 0] + 0.10 * (n_hi - 0.5), 0.04, 1.0)
    orm[:, :, 2] = metal * (1.0 - 0.7 * mask[:, :, 0])
    h = n_hi * grain
    if height_extra is not None:
        h = h + height_extra
    nrm = gw.height_to_normal(h, 1.0)
    return gw.pbr_material(name, color=gw.np_image(name + "_color", col), normal=gw.np_image(name + "_normal", nrm, "Non-Color"),
                           orm=gw.np_image(name + "_orm", orm, "Non-Color"), **kw)


def _radiator_core(name, size=1024):
    """Crossflow core, one tile = 50 mm: flat tubes run across (x), louvered fins stand between them."""
    yy, xx = np.meshgrid(np.arange(size, dtype=np.float32) / size, np.arange(size, dtype=np.float32) / size, indexing="ij")
    tube_pitch = 1 / 5.0       # 10 mm
    fin_pitch = 1 / 34.0       # about 1.5 mm
    ty = (yy % tube_pitch) / tube_pitch
    tube = (ty < 0.20).astype(np.float32)
    fx = (xx % fin_pitch) / fin_pitch
    fin = np.clip(1.0 - np.abs(fx - 0.5) * 7.0, 0, 1)
    louver = 0.5 + 0.5 * np.sin(ty * math.pi * 12)
    dirt = gw.fbm((size, size), 3, 41, 4, periodic=True)
    height = tube * 0.0012 + (1 - tube) * (fin * 0.0009 - 0.0012 + louver * 0.00012)
    gap = (1 - tube) * (1 - fin)
    v = 0.55 * tube + 0.48 * fin * (1 - tube) + 0.04 * gap
    v = v * (0.75 + 0.35 * dirt)
    col = np.stack([v * 0.97, v * 0.96, v * 0.93], -1) * (1 - 0.35 * np.clip(dirt - 0.4, 0, 1)[:, :, None])
    orm = np.ones((size, size, 3), np.float32)
    orm[:, :, 0] = 1.0 - 0.85 * gap
    orm[:, :, 1] = 0.45 + 0.2 * dirt
    orm[:, :, 2] = 0.85 * (1 - gap)
    nrm = gw.height_to_normal(height, 1.0)
    return gw.pbr_material(name, color=gw.np_image(name + "_color", col), normal=gw.np_image(name + "_normal", nrm, "Non-Color"),
                           orm=gw.np_image(name + "_orm", orm, "Non-Color"))


def _stripes_h(size, cells, depth, axis=0):
    """Periodic ridges (a corrugation or rib) as a height array; axis 0 runs the ridges across v."""
    t = np.arange(size, dtype=np.float32) / size
    prof = (0.5 + 0.5 * np.cos(t * 2 * math.pi * cells)) * depth
    return np.tile(prof[:, None], (1, size)) if axis == 0 else np.tile(prof[None, :], (size, 1))


def build_materials():
    m = {}
    m["paint"] = _grimy("gw_eng_body_paint", (0.20, 0.22, 0.25), 0.34, metal=0.25, seed=3, grime=0.32, grain=0.0002, grain_cells=200)
    m["black_pp"] = _grimy("gw_eng_black_plastic", (0.045, 0.045, 0.048), 0.62, seed=5, grime=0.35, grain=0.0006, grain_cells=260,
                           grime_srgb=(0.16, 0.14, 0.12))
    m["valve_pa"] = _grimy("gw_eng_valve_plastic", (0.075, 0.072, 0.068), 0.46, seed=7, grime=0.45, grain=0.0003, grain_cells=180,
                           grime_srgb=(0.30, 0.29, 0.24))
    m["alu"] = _grimy("gw_eng_cast_aluminum", (0.56, 0.56, 0.54), 0.55, metal=1.0, seed=11, grime=0.42, grain=0.0012,
                      grain_cells=320, grime_srgb=(0.16, 0.14, 0.11))
    m["iron"] = _grimy("gw_eng_cast_iron", (0.17, 0.165, 0.16), 0.70, metal=0.6, seed=13, grime=0.4, grain=0.001, grain_cells=300,
                       grime_srgb=(0.20, 0.11, 0.06))
    m["steel"] = gw.galvanized_material("gw_eng_zinc_steel", size=512, seed=17, cells=24, base=0.62)
    m["stainless"] = _grimy("gw_eng_stainless", (0.72, 0.72, 0.71), 0.24, metal=1.0, seed=19, grime=0.12, grain=0.00015, grain_cells=400)
    m["rubber"] = _grimy("gw_eng_hose_rubber", (0.050, 0.050, 0.052), 0.78, seed=23, grime=0.35, grain=0.0005, grain_cells=220,
                         grime_srgb=(0.20, 0.19, 0.17))
    m["belt"] = _grimy("gw_eng_belt", (0.035, 0.035, 0.037), 0.72, seed=29, grime=0.2, grain=0.0003, grain_cells=260)
    m["core"] = _radiator_core("gw_eng_radiator_core")
    m["loom"] = _grimy("gw_eng_loom", (0.035, 0.035, 0.038), 0.50, seed=31, grime=0.25, grain=0.0002,
                       height_extra=_stripes_h(512, 32, 0.0018))
    m["felt"] = _grimy("gw_eng_firewall_pad", (0.06, 0.06, 0.06), 0.95, seed=37, grime=0.15, grain=0.0025, grain_cells=400)
    m["shield"] = _grimy("gw_eng_heat_shield", (0.62, 0.60, 0.57), 0.40, metal=1.0, seed=41, grime=0.22, grain=0.0003,
                         grime_srgb=(0.42, 0.33, 0.24))
    m["lead"] = _grimy("gw_eng_battery_lead", (0.42, 0.42, 0.44), 0.55, metal=0.8, seed=43, grime=0.5, grime_srgb=(0.55, 0.58, 0.50))
    m["batt"] = _grimy("gw_eng_battery_case", (0.06, 0.06, 0.065), 0.50, seed=47, grime=0.3, grain=0.0003, grime_srgb=(0.22, 0.21, 0.18))
    m["batt_top"] = _grimy("gw_eng_battery_top", (0.30, 0.31, 0.32), 0.55, seed=53, grime=0.4, grain=0.0003)
    m["red"] = _grimy("gw_eng_red_rubber", (0.48, 0.05, 0.04), 0.55, seed=59, grime=0.3)
    m["yellow"] = _grimy("gw_eng_yellow_plastic", (0.85, 0.62, 0.05), 0.45, seed=61, grime=0.35)
    m["blue"] = _grimy("gw_eng_blue_plastic", (0.08, 0.20, 0.55), 0.45, seed=67, grime=0.3)
    m["crust"] = _grimy("gw_eng_coolant_crust", (0.58, 0.62, 0.47), 0.92, seed=71, grime=0.55, grain=0.0015, grain_cells=380,
                        grime_srgb=(0.48, 0.66, 0.30))
    m["crack"] = gw.pbr_material("gw_eng_crack", base=(0.01, 0.012, 0.01), roughness=0.3)
    m["res"] = gw.pbr_material("gw_eng_reservoir_plastic", base=(0.86, 0.80, 0.62), roughness=0.38, transmission=0.55, ior=1.49)
    m["coolant"] = gw.pbr_material("gw_eng_coolant", base=(0.30, 0.78, 0.12), roughness=0.05, transmission=0.75, ior=1.38)
    m["copper"] = _grimy("gw_eng_copper", (0.70, 0.42, 0.28), 0.35, metal=1.0, seed=73, grime=0.4)
    return m


class Group:
    """One bmesh with a growing material list; becomes one object."""

    def __init__(self, mats):
        self.bm = gw.new_bm()
        self.mats = mats
        self.list = []

    def i(self, key):
        mat = self.mats[key]
        if mat not in self.list:
            self.list.append(mat)
        return self.list.index(mat)

    def done(self, name, parent, loc=(0, 0, 0), smooth_angle=35.0):
        return gw.obj_from_bm(name, self.bm, self.list, parent=parent, loc_gltf=loc, smooth_angle=smooth_angle)


# ---------------------------------------------------------------------------
# Geometry helpers (glTF coords)
# ---------------------------------------------------------------------------
def v3(p):
    return Vector(p)


def spline(ctrl, per_m=160, min_n=6):
    """Catmull-Rom through glTF points, resampled."""
    c = [Vector(p) for p in ctrl]
    out = []
    for i in range(len(c) - 1):
        p0, p1, p2, p3 = c[max(i - 1, 0)], c[i], c[i + 1], c[min(i + 2, len(c) - 1)]
        n = max(min_n, int((p2 - p1).length * per_m))
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            q = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
            out.append(tuple(q))
    out.append(tuple(c[-1]))
    return out


def rel(pts, o):
    return [(p[0] - o[0], p[1] - o[1], p[2] - o[2]) for p in pts]


def basis_rot(ex, ey, ez):
    """Blender 3x3 rotation taking a bm_box's local axes (glTF x, z, y sizes) to glTF directions ex, ey, ez.
    bm_box scales Blender (x, y, z) by (sx, sz, sy): Blender x -> ex, Blender y -> ez, Blender z -> ey."""
    cx, cy, cz = Vector(gw.g2b(*ex)), Vector(gw.g2b(*ez)), Vector(gw.g2b(*ey))
    return Matrix((cx, cy, cz)).transposed()


def box(g, key, center, size, bevel=0.0, segs=2, rot=None, uv=4.0):
    return gw.bm_box(g.bm, center, size, mat=g.i(key), bevel=bevel, segs=segs, rot=rot, uv_scale=uv)


def cyl(g, key, p0, p1, r, segs=16, r2=None, uv=4.0, cap=True):
    return gw.bm_cyl(g.bm, p0, p1, r, mat=g.i(key), segs=segs, radius2=r2, uv_scale=uv, cap=cap)


def tube(g, key, pts, r, segs=12, uv=4.0):
    return gw.bm_tube(g.bm, pts, r, mat=g.i(key), segs=segs, uv_scale=uv)


def lathe(g, key, base, axis, profile, segs=24, uv=4.0):
    return gw.bm_lathe(g.bm, base, axis, profile, mat=g.i(key), segs=segs, uv_scale=uv)


def hexbolt(g, key, top, axis, af=0.012, h=0.006, washer=True):
    """Hex flange bolt head whose top face center is 'top', axis pointing out of the part."""
    a = Vector(axis).normalized()
    t = Vector(top)
    r = af / math.sqrt(3)
    if washer:
        cyl(g, key, tuple(t - a * h), tuple(t - a * (h - 0.0012)), r * 1.25, segs=20)
    cyl(g, key, tuple(t - a * (h - 0.0012)), tuple(t), r, segs=6)


def frame_at(p, t):
    """Orthonormal (t, u, w) around a direction t."""
    t = Vector(t).normalized()
    up = Vector((0, 1, 0)) if abs(t.y) < 0.9 else Vector((1, 0, 0))
    u = t.cross(up).normalized()
    w = t.cross(u).normalized()
    return t, u, w


def ring_pts(c, t, r, n=28, a0=0.0, a1=2 * math.pi):
    t, u, w = frame_at(c, t)
    c = Vector(c)
    return [tuple(c + (u * math.cos(a0 + (a1 - a0) * k / n) + w * math.sin(a0 + (a1 - a0) * k / n)) * r) for k in range(n + 1)]


def band(g, key, c, t, r, width, thick, n=32):
    """Flat clamp band around a hose: center c, hose axis t, inner radius r."""
    pts = ring_pts(c, t, r, n)
    prof = [(0, -width / 2), (thick, -width / 2), (thick, width / 2), (0, width / 2)]
    return gw.bm_sweep(g.bm, pts, prof, tuple(Vector(t).normalized()), mat=g.i(key), closed_profile=True, uv_scale=40)


def spring_clamp(g, key, c, t, r):
    """Factory constant-tension clamp: a 12 mm spring-steel band with two tangs."""
    band(g, key, c, t, r + 0.0004, 0.012, 0.0014)
    tt, u, w = frame_at(c, t)
    c = Vector(c)
    for k, a in enumerate((0.35, 0.80)):
        d = u * math.cos(a) + w * math.sin(a)
        p0 = c + d * (r + 0.001)
        p1 = c + d * (r + 0.014) + tt * (0.003 if k else -0.003)
        tube(g, key, [tuple(p0), tuple(p1)], 0.0016, segs=6)
        cyl(g, key, tuple(p1 - tt * 0.005), tuple(p1 + tt * 0.005), 0.0022, segs=8)


def hose(g, key, pts, r, flare=True):
    """A molded hose; slightly swollen where it slides over a nipple at each end."""
    tube(g, key, pts, r, segs=14)
    if flare:
        for a, b in ((pts[0], pts[min(3, len(pts) - 1)]), (pts[-1], pts[max(-4, -len(pts))])):
            d = (Vector(b) - Vector(a)).normalized()
            cyl(g, key, a, tuple(Vector(a) + d * 0.022), r * 1.07, segs=14)


def nipple(g, key, base, axis, r=0.0095, length=0.032, boss=0.013):
    """Barbed hose nipple from 'base' along 'axis'."""
    prof = [(0.0, -0.004), (boss, -0.004), (boss, 0.006), (r, 0.006), (r, length * 0.45), (r * 1.13, length * 0.55),
            (r, length * 0.56), (r, length * 0.82), (r * 1.13, length * 0.92), (r * 0.9, length), (0.0, length)]
    lathe(g, key, base, axis, prof, segs=20)


# ---------------------------------------------------------------------------
# Bay structure
# ---------------------------------------------------------------------------
def build_structure(mats, parent):
    g = Group(mats)
    z0, z1 = F.BAY_Z
    hw = F.BAY_HALF_W
    top = F.RADIATOR_SUPPORT_TOP_Y
    # Radiator core support: upper tie bar (a hat section), side posts, lower crossmember
    box(g, "paint", (0, top - 0.018, z0 + 0.035), (2 * hw - 0.04, 0.036, 0.07), bevel=0.004)
    box(g, "paint", (0, top - 0.002, z0 + 0.035), (2 * hw - 0.08, 0.004, 0.05), bevel=0.0015)
    for x in np.linspace(-0.48, 0.48, 7):
        if abs(x) > 0.05:
            cyl(g, "black_pp", (x, top + 0.0002, z0 + 0.035), (x, top - 0.003, z0 + 0.035), 0.011, segs=16)
    for s in (-1, 1):
        box(g, "paint", (s * (hw - 0.04), 0.46, z0 + 0.03), (0.07, 0.46, 0.06), bevel=0.004)
        # headlamp connector behind the housing (the housings are garage_car.py's)
        cyl(g, "black_pp", (s * 0.50, 0.62, z0 + 0.0), (s * 0.50, 0.62, z0 + 0.04), 0.022, segs=20)
    box(g, "paint", (0, 0.25, z0 + 0.04), (2 * hw - 0.04, 0.05, 0.08), bevel=0.004)
    # Hood latch on the tie bar's center
    box(g, "steel", (0, top + 0.012, z0 + 0.03), (0.07, 0.02, 0.04), bevel=0.002)
    box(g, "steel", (0, top + 0.03, z0 + 0.02), (0.012, 0.02, 0.014), bevel=0.001)
    for s in (-1, 1):
        hexbolt(g, "steel", (s * 0.026, top + 0.0225, z0 + 0.045), (0, 1, 0))
    # Inner fender aprons: a sloped sheet from the bay floor up to the fender rail, with stamped ribs
    for s in (-1, 1):
        x_rail = s * (hw + 0.01)
        box(g, "paint", (x_rail, 0.705, (z0 + z1) / 2), (0.05, 0.03, z1 - z0), bevel=0.006)
        us = list(np.linspace(z0 + 0.04, z1, 40))
        vs = list(np.linspace(0.30, 0.69, 18))
        org = (s * hw, 0, 0)
        hfn = lambda u, v: 0.006 * math.sin((u + 2.0) * 22.0) * max(0.0, math.sin((v - 0.30) / 0.39 * math.pi)) * 0.3
        faces = gw.bm_sheet(g.bm, org, (0, 0, 1), (0, 1, 0), us, vs, hfn, mat=g.i("paint"), uv_scale=3.0, flip=(s > 0))
        # Strut tower: a stamped dome with the top mount, three studs and the center nut under a dust cap
        tz = F.STRUT_TOWER_Z
        tx = s * 0.565
        lathe(g, "paint", (tx, 0.36, tz), (0, 1, 0), [(0.105, 0.0), (0.104, 0.30), (0.092, 0.345), (0.060, 0.357), (0.0, 0.357)], segs=40)
        lathe(g, "rubber", (tx, 0.716, tz), (0, 1, 0), [(0.0, 0.0), (0.040, 0.0), (0.038, 0.010), (0.024, 0.016), (0.0, 0.017)], segs=28)
        for k in range(3):
            a = math.pi / 2 + k * 2 * math.pi / 3
            px, pz = tx + 0.07 * math.cos(a), tz + 0.07 * math.sin(a)
            hexbolt(g, "steel", (px, 0.7245, pz), (0, 1, 0), af=0.014, h=0.008)
            cyl(g, "steel", (px, 0.7245, pz), (px, 0.738, pz), 0.004, segs=8)
        cyl(g, "black_pp", (tx, 0.733, tz), (tx, 0.752, tz), 0.018, segs=20)
    # Firewall with its sound pad, the cowl panel above it, and the brake lines crossing it
    box(g, "paint", (0, 0.52, z1 + 0.01), (2 * hw, 0.62, 0.02))
    box(g, "felt", (0, 0.62, z1 - 0.008), (2 * hw - 0.18, 0.30, 0.018), bevel=0.006)
    us = list(np.linspace(-hw, hw, 50))
    vs = list(np.linspace(0.0, 0.07, 6))
    gw.bm_sheet(g.bm, (0, 0.86, -0.995), (1, 0, 0), (0, 0.45, 0.89), us, vs,
                lambda u, v: -0.004 if (0.02 < v < 0.05 and (u * 40) % 1.0 < 0.55 and abs(u) < 0.55) else 0.0,
                mat=g.i("black_pp"), uv_scale=4.0, flip=True)
    box(g, "black_pp", (0, 0.85, z1 + 0.03), (2 * hw, 0.012, 0.03), bevel=0.003)
    # Subframe crossmember, steering rack, drive shafts with CV boots
    box(g, "iron", (0, 0.205, -1.17), (1.0, 0.06, 0.09), bevel=0.01)
    cyl(g, "alu", (-0.42, 0.30, -1.13), (0.42, 0.30, -1.13), 0.026, segs=18)
    for s in (-1, 1):
        lathe(g, "rubber", (s * 0.42, 0.30, -1.13), (s, 0, 0), [(0.026, 0.0)] + [(0.034 if k % 2 else 0.026, 0.008 * k) for k in range(1, 9)] + [(0.010, 0.07)], segs=20)
        cyl(g, "iron", (s * 0.28, F.WHEEL_Y, F.FRONT_AXLE_Z), (s * 0.70, F.WHEEL_Y, F.FRONT_AXLE_Z), 0.013, segs=14)
        for x0 in (0.30, 0.62):
            lathe(g, "rubber", (s * x0, F.WHEEL_Y, F.FRONT_AXLE_Z), (s, 0, 0),
                  [(0.02, 0.0)] + [(0.045 - 0.0025 * k - (0.005 if k % 2 else 0.0), 0.009 * k) for k in range(1, 9)] + [(0.015, 0.085)], segs=22)
    # Brake lines from the master cylinder along the left apron
    pts = spline([(-0.37, 0.60, -1.21), (-0.45, 0.60, -1.25), (-0.60, 0.64, -1.40), (-0.62, 0.60, -1.60), (-0.63, 0.40, -1.62)])
    for k in range(2):
        tube(g, "steel", [(p[0], p[1] - 0.008 * k, p[2] + 0.006 * k) for p in pts], 0.0024, segs=6)
    obj = g.done("car_bay_structure", parent)
    # Splash shield under the engine: black polypropylene sheet with molded ribs and drain slots
    s = Group(mats)
    us = list(np.linspace(-0.60, 0.60, 48))
    vs = list(np.linspace(-1.98, -1.10, 36))
    gw.bm_sheet(s.bm, (0, 0.195, 0), (1, 0, 0), (0, 0, 1), us, vs,
                lambda u, v: 0.006 * (1 if (abs((u * 6) % 1 - 0.5) < 0.06) else 0) + 0.02 * max(0.0, abs(u) - 0.5) * 8,
                mat=s.i("black_pp"), uv_scale=3.0)
    s.done("splash_shield", parent)
    return obj


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------
def build_engine(mats, parent):
    g = Group(mats)
    # Block (iron), head (aluminum), oil pan; the transaxle bolts to the left end
    box(g, "iron", (-0.01, 0.40, -1.405), (0.56, 0.40, 0.26), bevel=0.02, segs=2)
    for x in np.linspace(-0.25, 0.23, 9):  # ribs cast on the block's front face
        box(g, "iron", (x, 0.40, -1.538), (0.012, 0.34, 0.012), bevel=0.003)
    box(g, "alu", (-0.01, 0.655, -1.405), (0.56, 0.11, 0.27), bevel=0.012, segs=2)
    box(g, "alu", (-0.01, 0.19, -1.40), (0.50, 0.04, 0.24), bevel=0.01)
    box(g, "alu", (-0.47, 0.37, -1.34), (0.34, 0.33, 0.30), bevel=0.06, segs=3)
    lathe(g, "alu", (-0.62, 0.30, -1.31), (1, 0, 0), [(0.0, 0.0), (0.09, 0.0), (0.11, 0.05), (0.10, 0.12), (0.0, 0.12)], segs=32)
    # Valve cover: ribbed casting with a center channel for the coils, perimeter bolts, filler cap, PCV valve
    vc_y0, vc_y1 = 0.710, 0.785
    box(g, "alu", (-0.01, vc_y0 + 0.006, -1.405), (0.54, 0.012, 0.25), bevel=0.004)
    box(g, "alu", (-0.01, (vc_y0 + vc_y1) / 2 + 0.004, -1.405), (0.52, vc_y1 - vc_y0 - 0.008, 0.23), bevel=0.022, segs=4)
    for zz in (-1.50, -1.31):
        for x in np.linspace(-0.24, 0.20, 10):
            box(g, "alu", (x + 0.022, vc_y1 - 0.004, zz), (0.008, 0.012, 0.045), bevel=0.003)
    box(g, "alu", (-0.01, vc_y1 - 0.018, -1.405), (0.48, 0.006, 0.07), bevel=0.002)
    cyl_x = [-0.20, -0.07, 0.06, 0.19]
    bolt_pts = [(x, -1.523) for x in (-0.24, -0.08, 0.08, 0.23)] + [(x, -1.287) for x in (-0.24, -0.08, 0.08, 0.23)] + [(-0.27, -1.405), (0.25, -1.405)]
    for x, z in bolt_pts:
        hexbolt(g, "steel", (x, vc_y0 + 0.024, z), (0, 1, 0), af=0.010, h=0.007)
    for x in cyl_x:  # coil-on-plug units with their connectors
        cyl(g, "black_pp", (x, vc_y1 - 0.025, -1.405), (x, vc_y1 + 0.012, -1.405), 0.016, segs=18)
        box(g, "black_pp", (x, vc_y1 + 0.022, -1.400), (0.046, 0.022, 0.034), bevel=0.004)
        box(g, "black_pp", (x - 0.015, vc_y1 + 0.022, -1.378), (0.018, 0.016, 0.016), bevel=0.002)
        hexbolt(g, "steel", (x + 0.018, vc_y1 + 0.0335, -1.413), (0, 1, 0), af=0.008, h=0.004, washer=False)
    harness = spline([(0.21, vc_y1 + 0.02, -1.372), (0.0, vc_y1 + 0.024, -1.372), (-0.22, vc_y1 + 0.02, -1.372), (-0.30, vc_y1 - 0.01, -1.36),
                      (-0.40, 0.725, -1.33), (-0.50, 0.72, -1.40), (-0.58, 0.70, -1.44)])
    tube(g, "loom", harness, 0.007, segs=10, uv=100.0)
    lathe(g, "black_pp", (0.13, vc_y1 - 0.004, -1.315), (0, 1, 0),
          [(0.0, 0.0), (0.024, 0.0), (0.024, 0.004)] + [(0.031 if k % 2 else 0.029, 0.004 + 0.0025 * k) for k in range(1, 9)] + [(0.024, 0.026), (0.0, 0.027)], segs=36)
    cyl(g, "black_pp", (-0.16, vc_y1 - 0.01, -1.300), (-0.16, vc_y1 + 0.012, -1.290), 0.009, segs=12)
    tube(g, "rubber", spline([(-0.16, vc_y1 + 0.012, -1.29), (-0.16, vc_y1 + 0.02, -1.25), (-0.12, 0.74, -1.17), (-0.10, 0.70, -1.11)]), 0.008, segs=10)
    # Timing belt cover on the right end (ribbed plastic), dipstick tube with its yellow loop
    box(g, "black_pp", (0.305, 0.53, -1.405), (0.05, 0.47, 0.30), bevel=0.02, segs=3)
    for y in np.linspace(0.36, 0.72, 8):
        box(g, "black_pp", (0.332, y, -1.405), (0.006, 0.008, 0.26), bevel=0.002)
    dip = spline([(-0.05, 0.42, -1.600), (-0.055, 0.62, -1.605), (-0.06, 0.73, -1.61), (-0.06, 0.765, -1.612)])
    tube(g, "steel", dip, 0.0045, segs=8)
    loop = ring_pts((-0.06, 0.792, -1.612), (0, 0, 1), 0.019, n=24)
    tube(g, "yellow", loop, 0.0035, segs=8)
    cyl(g, "yellow", (-0.06, 0.765, -1.612), (-0.06, 0.776, -1.612), 0.007, segs=12)
    # Exhaust heat shield (embossed aluminized steel) and the downpipe flange below it
    us = list(np.linspace(-0.24, 0.10, 70))
    vs = list(np.linspace(0.40, 0.64, 48))
    hs = lambda u, v: 0.0012 * (math.sin(u * 420) * math.sin(v * 420)) + 0.01 * math.sin((v - 0.40) / 0.24 * math.pi)
    gw.bm_sheet(g.bm, (0, 0, -1.585), (1, 0, 0), (0, 1, 0), us, vs, hs, mat=g.i("shield"), uv_scale=4.0, flip=True)
    for x, y in ((-0.22, 0.62), (0.08, 0.62), (-0.08, 0.42)):
        hexbolt(g, "steel", (x, y, -1.60), (0, 0, -1), af=0.010, h=0.006)
    cyl(g, "iron", (-0.08, 0.38, -1.60), (-0.06, 0.22, -1.66), 0.028, segs=16)
    # Intake: four runners from the head's rear to a plenum, throttle body on its right end
    for x in cyl_x:
        tube(g, "alu", spline([(x, 0.64, -1.27), (x, 0.70, -1.22), (x, 0.70, -1.16), (x, 0.66, -1.12)]), 0.021, segs=14)
    lathe(g, "alu", (-0.25, 0.655, -1.075), (1, 0, 0), [(0.0, 0.0), (0.048, 0.0), (0.052, 0.02), (0.052, 0.43), (0.048, 0.45), (0.0, 0.45)], segs=28)
    lathe(g, "alu", (0.20, 0.660, -1.080), (1, 0, 0), [(0.0, 0.0), (0.038, 0.0), (0.038, 0.035), (0.042, 0.04), (0.042, 0.05), (0.0, 0.05)], segs=28)
    box(g, "alu", (0.225, 0.715, -1.08), (0.03, 0.03, 0.05), bevel=0.004)
    cyl(g, "steel", (0.24, 0.72, -1.08), (0.24, 0.72, -1.03), 0.009, segs=14)
    # Engine mounts: right mount over the timing cover to the apron, rear torque rod
    box(g, "iron", (0.47, 0.745, -1.47), (0.34, 0.03, 0.06), bevel=0.006)
    box(g, "rubber", (0.58, 0.725, -1.47), (0.08, 0.05, 0.07), bevel=0.008)
    for x in (0.38, 0.45, 0.56):
        hexbolt(g, "steel", (x, 0.7625, -1.47), (0, 1, 0), af=0.014, h=0.008)
    # Alternator (front top, behind its pulley) and power steering pump (rear top)
    lathe(g, "alu", (0.200, 0.620, -1.615), (1, 0, 0),
          [(0.0, 0.0), (0.050, 0.0), (0.064, 0.015), (0.066, 0.06), (0.062, 0.11), (0.040, 0.125), (0.0, 0.13)], segs=32)
    for k in range(10):
        a = k * 2 * math.pi / 10
        c = Vector((0.0, 0.62, -1.615)) + Vector((0, math.cos(a), math.sin(a))) * 0.050
        box(g, "iron", (0.318, c.y, c.z), (0.004, 0.006, 0.020), bevel=0.001)
    lathe(g, "iron", (0.24, 0.618, -1.205), (1, 0, 0), [(0.0, 0.0), (0.046, 0.0), (0.050, 0.02), (0.050, 0.10), (0.03, 0.12), (0.0, 0.12)], segs=28)
    tube(g, "rubber", spline([(0.27, 0.665, -1.205), (0.30, 0.72, -1.18), (0.42, 0.74, -1.13), (0.53, 0.72, -1.10)]), 0.0085, segs=10)
    # Brake booster and master cylinder on the left of the firewall, fluid reservoir on top
    lathe(g, "paint", (-0.40, 0.58, F.BAY_Z[1] - 0.002), (0, 0, -1), [(0.0, 0.0), (0.115, 0.0), (0.118, 0.04), (0.112, 0.085), (0.05, 0.10), (0.0, 0.10)], segs=40)
    cyl(g, "alu", (-0.40, 0.60, -1.06), (-0.40, 0.60, -1.21), 0.034, segs=22)
    box(g, "res", (-0.40, 0.672, -1.15), (0.08, 0.05, 0.07), bevel=0.01, segs=3)
    cyl(g, "black_pp", (-0.40, 0.697, -1.15), (-0.40, 0.716, -1.15), 0.022, segs=22)
    # Heater hoses from the head's rear to the firewall
    for k, x in enumerate((-0.12, -0.04)):
        tube(g, "rubber", spline([(-0.27 + 0.03 * k, 0.60, -1.27), (-0.24, 0.55, -1.15), (x, 0.52, -1.05), (x, 0.52, F.BAY_Z[1] - 0.01)]), 0.0115, segs=12)
    # Steel bypass pipe from the hose nipple into the block's front, behind the alternator
    pipe = spline([(0.126, 0.56, -1.645), (0.16, 0.56, -1.645), (0.19, 0.555, -1.62), (0.20, 0.55, -1.56)])
    tube(g, "steel", pipe, 0.008, segs=12)
    nipple(g, "steel", (0.126, 0.56, -1.645), (-1, 0, 0), r=0.0092, length=0.028, boss=0.010)
    # Engine coolant outlet neck on the head's left end (upper radiator hose) and the inlet nipple for the valve hose
    lathe(g, "alu", (-0.29, 0.625, -1.505), (-1, 0, 0), [(0.0, 0.0), (0.030, 0.0), (0.030, 0.008), (0.020, 0.010), (0.020, 0.040),
                                                       (0.0225, 0.046), (0.020, 0.050), (0.0, 0.050)], segs=24)
    for dz in (-0.024, 0.024):
        hexbolt(g, "steel", (-0.300, 0.625, -1.505 + dz), (-1, 0, 0), af=0.010, h=0.006)
    nipple(g, "alu", (-0.29, 0.68, -1.57), (-1, 0, 0), r=0.0092, length=0.030, boss=0.012)
    # Transaxle top details: shift cables, a breather, ground strap to the body
    tube(g, "black_pp", spline([(-0.40, 0.56, -1.20), (-0.30, 0.58, -1.10), (-0.20, 0.50, -1.00)]), 0.006, segs=8)
    tube(g, "black_pp", spline([(-0.46, 0.55, -1.22), (-0.36, 0.585, -1.10), (-0.26, 0.50, -1.00)]), 0.006, segs=8)
    return g.done("car_engine", parent)


# ---------------------------------------------------------------------------
# Accessory drive
# ---------------------------------------------------------------------------
def _pulley(mats, parent, name, z, y, r, ribbed=True, back_flange=True):
    g = Group(mats)
    prof = [(0.0, -0.016), (r + 0.004, -0.016), (r + 0.004, -0.0125)]
    if ribbed:
        n = 6
        for k in range(n * 2 + 1):
            t = -0.0105 + 0.021 * k / (n * 2)
            prof.append((r if k % 2 == 0 else r - 0.0019, t))
    else:
        prof += [(r, -0.0105), (r, 0.0105)]
    prof += [(r + 0.004, 0.0125), (r + 0.004, 0.016), (max(0.016, r * 0.55), 0.016), (max(0.016, r * 0.55), 0.010), (0.012, 0.012), (0.0, 0.012)]
    lathe(g, "steel" if name != "crank" else "iron", (0, 0, 0), (1, 0, 0), prof, segs=48)
    # Bolt and, on the bigger pulleys, lightening holes that show the pulley turning
    hexbolt(g, "steel", (0.018, 0, 0), (1, 0, 0), af=0.014 if r > 0.05 else 0.010, h=0.008)
    if r > 0.05:
        for k in range(4 if name != "crank" else 6):
            a = k * 2 * math.pi / (4 if name != "crank" else 6)
            c = (0.0165, math.cos(a) * r * 0.62, math.sin(a) * r * 0.62)
            cyl(g, "iron", c, (0.0172, c[1], c[2]), r * 0.13, segs=12)
    if name == "alternator":  # the fan behind the pulley
        for k in range(12):
            a = k * 2 * math.pi / 12
            d = Vector((0, math.cos(a), math.sin(a)))
            box(g, "steel", tuple(Vector((-0.024, 0, 0)) + d * 0.042), (0.008, 0.002, 0.030),
                rot=basis_rot((1, 0, 0), tuple(d), tuple(Vector((1, 0, 0)).cross(d))), bevel=0.0004, segs=1)
    return g.done(f"engine_pulley_{name}", parent, loc=(BELT_X, y, z))


def _hull(points):
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def build_belt(mats, parent):
    """Serpentine belt: the convex hull around the four pulleys, ribs on the inside, flat back."""
    samples = []
    for z, y, r in PULLEYS.values():
        for k in range(360):
            a = 2 * math.pi * k / 360
            samples.append((round(z + r * math.cos(a), 6), round(y + r * math.sin(a), 6)))
    hull = _hull(samples)
    # resample evenly
    seg = [math.dist(hull[i], hull[(i + 1) % len(hull)]) for i in range(len(hull))]
    total = sum(seg)
    n = int(total / 0.003)
    pts, acc, i = [], 0.0, 0
    for k in range(n):
        d = total * k / n
        while acc + seg[i] < d:
            acc += seg[i]
            i += 1
        t = (d - acc) / seg[i]
        a, b = hull[i], hull[(i + 1) % len(hull)]
        pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    # smooth a little to round the hull's corners
    for _ in range(3):
        pts = [((pts[k - 1][0] + 2 * pts[k][0] + pts[(k + 1) % n][0]) / 4, (pts[k - 1][1] + 2 * pts[k][1] + pts[(k + 1) % n][1]) / 4) for k in range(n)]
    cz = sum(p[0] for p in pts) / n
    cy = sum(p[1] for p in pts) / n
    # profile across the belt: (outward offset, x offset); ribs (2 mm) on the inside, 4.5 mm overall
    w, ribs = 0.0214, 6
    prof = [(0.0045, -w / 2), (0.0045, w / 2), (0.0020, w / 2)]
    for k in range(ribs * 2, -1, -1):
        x = -w / 2 + w * k / (ribs * 2)
        prof.append((0.0 if k % 2 else 0.0020, x))
    prof.append((0.0020, -w / 2))
    g = Group(mats)
    bm = g.bm
    uvl = bm.loops.layers.uv.verify()
    rings = []
    for k, (z, y) in enumerate(pts):
        zn, yn = pts[(k + 1) % n]
        zp, yp = pts[k - 1]
        tz, ty = zn - zp, yn - yp
        ln = math.hypot(tz, ty)
        nz, ny = ty / ln, -tz / ln
        if (z - cz) * nz + (y - cy) * ny < 0:
            nz, ny = -nz, -ny
        rings.append([bm.verts.new(gw.g2b(BELT_X + xo, y + ny * o, z + nz * o)) for o, xo in prof])
    mi = g.i("belt")
    for k in range(n):
        r0, r1 = rings[k], rings[(k + 1) % n]
        for j in range(len(prof)):
            j1 = (j + 1) % len(prof)
            f = bm.faces.new((r0[j], r0[j1], r1[j1], r1[j]))
            f.material_index = mi
            for lp, (u, v) in zip(f.loops, ((j, k), (j1, k), (j1, k + 1), (j, k + 1))):
                lp[uvl].uv = (u * 0.05, v * 0.003 * 4)
    return g.done("engine_belt", parent, smooth_angle=60.0)


# ---------------------------------------------------------------------------
# Cooling system
# ---------------------------------------------------------------------------
RAD_Z = -1.895          # core center plane
RAD_X = (-0.52, 0.45)   # core
RAD_Y = (0.30, 0.64)


def build_radiator(mats, parent):
    g = Group(mats)
    x0, x1 = RAD_X
    y0, y1 = RAD_Y
    box(g, "core", ((x0 + x1) / 2, (y0 + y1) / 2, RAD_Z), (x1 - x0, y1 - y0, 0.026), uv=20.0)
    for y in (y0 - 0.006, y1 + 0.006):  # side plates
        box(g, "alu", ((x0 + x1) / 2, y, RAD_Z), (x1 - x0, 0.012, 0.03), bevel=0.002)
    for s, xa in ((-1, x0), (1, x1)):  # molded black nylon end tanks with crimped header tabs
        xc = xa + s * 0.032
        box(g, "black_pp", (xc, (y0 + y1) / 2 + 0.005, RAD_Z), (0.058, y1 - y0 + 0.05, 0.045), bevel=0.012, segs=3)
        for y in np.linspace(y0 + 0.01, y1 - 0.01, 14):
            box(g, "alu", (xa + s * 0.003, y, RAD_Z), (0.006, 0.010, 0.050), bevel=0.001)
        for zz in (-0.012, 0.012):  # molded ribs
            box(g, "black_pp", (xc, (y0 + y1) / 2, RAD_Z + zz), (0.060, y1 - y0, 0.004), bevel=0.001)
        box(g, "black_pp", (xc, y1 + 0.03, RAD_Z), (0.03, 0.02, 0.012), bevel=0.003)  # mounting pin pad
        cyl(g, "rubber", (xc, y1 + 0.04, RAD_Z), (xc, y1 + 0.058, RAD_Z), 0.008, segs=12)
    # Left tank: upper hose inlet (pointing back) and the 19 mm nipple on top for the valve's radiator hose
    lx = x0 - 0.032
    nipple(g, "black_pp", (lx, 0.600, RAD_Z + 0.022), (0, 0, 1), r=0.0165, length=0.045, boss=0.021)
    nipple(g, "black_pp", (lx, y1 + 0.025, RAD_Z), (0, 1, 0), r=0.0092, length=0.028, boss=0.012)
    # Right tank: filler neck (cap is its own node), overflow nipple, lower hose outlet
    rx = x1 + 0.032
    cyl(g, "black_pp", (rx, y1 + 0.02, RAD_Z + 0.01), (rx, y1 + 0.045, RAD_Z + 0.01), 0.019, segs=24)
    nipple(g, "black_pp", (rx + 0.015, y1 + 0.035, RAD_Z + 0.01), (1, 0, 0), r=0.0035, length=0.014, boss=0.005)
    nipple(g, "black_pp", (rx, 0.345, RAD_Z + 0.022), (0, 0, 1), r=0.0165, length=0.04, boss=0.021)
    # Fan shroud and electric fan behind the core
    sz = RAD_Z + 0.045
    fx, fy, fr = 0.07, 0.47, 0.165
    box(g, "black_pp", (0.07, 0.47, sz), (0.76, 0.33, 0.012), bevel=0.004)
    lathe(g, "black_pp", (fx, fy, sz), (0, 0, 1), [(fr + 0.01, 0.0), (fr + 0.01, 0.035), (fr + 0.004, 0.04), (fr, 0.0)], segs=48)
    lathe(g, "iron", (fx, fy, sz + 0.03), (0, 0, 1), [(0.0, 0.0), (0.045, 0.0), (0.048, 0.01), (0.048, 0.07), (0.0, 0.075)], segs=32)
    for k in range(4):  # motor struts
        a = math.pi / 4 + k * math.pi / 2
        p1 = (fx + math.cos(a) * fr, fy + math.sin(a) * fr, sz + 0.035)
        box(g, "black_pp", ((fx + p1[0]) / 2, (fy + p1[1]) / 2, sz + 0.04), (0.012, 0.008, 0.008),
            rot=basis_rot((math.cos(a), math.sin(a), 0), (-math.sin(a), math.cos(a), 0), (0, 0, 1)))
        tube(g, "black_pp", [(fx + math.cos(a) * 0.045, fy + math.sin(a) * 0.045, sz + 0.045), p1], 0.005, segs=6)
    for k in range(7):  # swept blades
        a0 = k * 2 * math.pi / 7
        for j in range(6):
            rr = 0.05 + 0.105 * j / 5
            a = a0 + 0.35 * j / 5
            box(g, "black_pp", (fx + math.cos(a) * rr, fy + math.sin(a) * rr, sz + 0.018), (0.02, 0.05 - 0.004 * j, 0.0025),
                rot=basis_rot((math.cos(a), math.sin(a), 0), (-math.sin(a) * 0.9, math.cos(a) * 0.9, 0.42), (0, -0.42, 0.9)))
    tube(g, "loom", spline([(fx - 0.04, fy - 0.05, sz + 0.1), (fx - 0.2, fy - 0.12, sz + 0.12), (-0.42, 0.50, sz + 0.13), (-0.56, 0.58, -1.70)]), 0.006, segs=8, uv=100.0)
    rad = g.done("radiator", parent)
    # Cap and drain cock are their own nodes
    c = Group(mats)
    lathe(c, "steel", (0, 0, 0), (0, 1, 0), [(0.0, 0.0), (0.024, 0.0), (0.026, 0.004)] + [(0.0275 if k % 2 else 0.026, 0.004 + 0.0018 * k) for k in range(1, 7)]
          + [(0.022, 0.016), (0.0, 0.018)], segs=40)
    box(c, "steel", (0, 0.02, 0), (0.036, 0.006, 0.008), bevel=0.002)
    c.done("radiator_cap", parent, loc=(rx, y1 + 0.045, RAD_Z + 0.01))
    d = Group(mats)
    lathe(d, "black_pp", (0, 0, 0), (0, 0, 1), [(0.0, 0.0), (0.009, 0.0), (0.009, 0.012), (0.006, 0.014), (0.006, 0.022), (0.0, 0.022)], segs=16)
    box(d, "black_pp", (0, 0, 0.024), (0.030, 0.008, 0.006), bevel=0.002)
    d.done("radiator_drain_cock", parent, loc=(rx, y0 + 0.02, RAD_Z + 0.023))
    return rad


def build_cooling_hoses(mats, parent):
    """Upper and lower radiator hoses (32 mm, molded), with factory spring clamps at both ends."""
    up_pts = spline([(-0.552, 0.600, -1.828), (-0.552, 0.603, -1.79), (-0.535, 0.622, -1.72), (-0.49, 0.636, -1.64),
                     (-0.42, 0.636, -1.565), (-0.37, 0.628, -1.515), (-0.338, 0.625, -1.505)])
    g = Group(mats)
    hose(g, "rubber", rel(up_pts, up_pts[-1]), 0.021)
    o = Vector(up_pts[-1])
    spring_clamp(g, "steel", tuple(Vector(up_pts[-1]) - o + Vector((-0.014, 0, 0))), (1, 0, 0), 0.0215)
    spring_clamp(g, "steel", tuple(Vector(up_pts[0]) - o + Vector((0, 0, 0.016))), (0, 0, 1), 0.0215)
    g.done("upper_radiator_hose", parent, loc=up_pts[-1])
    lo_pts = spline([(0.482, 0.345, -1.833), (0.48, 0.34, -1.78), (0.40, 0.30, -1.70), (0.28, 0.29, -1.62), (0.20, 0.30, -1.57)])
    g = Group(mats)
    hose(g, "rubber", rel(lo_pts, lo_pts[0]), 0.021)
    spring_clamp(g, "steel", (0, 0, 0.016), (0, 0, 1), 0.0215)
    g.done("lower_radiator_hose", parent, loc=lo_pts[0])
    # Overflow line from the radiator neck to the reservoir, and the reservoir's breather
    s = Group(mats)
    tube(s, "rubber", spline([(RAD_X[1] + 0.061, RAD_Y[1] + 0.035, RAD_Z), (0.52, 0.69, -1.90), (0.50, 0.73, -1.84), (0.50, 0.712, -1.80)]), 0.0045, segs=8)
    return s.done("car_cooling_small_hoses", parent)


def build_reservoir(mats, parent):
    x0, x1, y0, y1, z0, z1 = RES_BOX
    g = Group(mats)
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    box(g, "res", (cx, (y0 + y1) / 2, cz), (x1 - x0, y1 - y0, z1 - z0), bevel=0.018, segs=4)
    box(g, "res", (cx, (y0 + y1) / 2, cz), (x1 - x0 + 0.004, 0.004, z1 - z0 + 0.004), bevel=0.0015)  # molding seam
    for x in (x0 + 0.03, x1 - 0.03):  # mounting tabs
        box(g, "res", (x, y0 + 0.02, z1 + 0.008), (0.02, 0.03, 0.016), bevel=0.003)
    cyl(g, "res", (0.53, y1 - 0.01, -1.80), (0.53, y1 + 0.012, -1.80), 0.022, segs=28)
    nipple(g, "res", (0.50, y1 - 0.01, -1.80), (0, 1, 0), r=0.0035, length=0.012, boss=0.005)
    # MIN and MAX: molded ridges and letters on the side facing the driver's side
    for y, label in ((RES_MIN_Y, "MIN"), (RES_MAX_Y, "MAX")):
        box(g, "res", (x0 - 0.0006, y, cz + 0.02), (0.0016, 0.0016, 0.05), bevel=0.0005, segs=1)
        _add_text(g, "res", label, (x0 - 0.0008, y + 0.004, cz - 0.03), 0.011)
    tank = g.done("coolant_reservoir", parent)
    # Liquid: origin at the inside bottom so the game can scale it in y
    lv = Group(mats)
    ib = y0 + 0.004
    h = RES_LEVEL_Y - ib
    box(lv, "coolant", (0, h / 2, 0), (x1 - x0 - 0.012, h, z1 - z0 - 0.012), bevel=0.008, segs=3)
    lv.done("coolant_reservoir_level", parent, loc=(cx, ib, cz))
    c = Group(mats)
    lathe(c, "black_pp", (0, 0, 0), (0, 1, 0), [(0.0, 0.0), (0.026, 0.0)] + [(0.028 if k % 2 else 0.026, 0.002 * k) for k in range(1, 9)] + [(0.024, 0.019), (0.0, 0.020)], segs=36)
    c.done("coolant_reservoir_cap", parent, loc=(0.53, y1 + 0.012, -1.80))
    return tank


def _add_text(g, key, text, pos, size):
    """Molded letters on the -x face of a part, reading toward +z, raised 0.6 mm."""
    cu = bpy.data.curves.new("_txt", "FONT")
    cu.body = text
    cu.size = size
    cu.extrude = 0.0003
    cu.align_x = "CENTER"
    ob = bpy.data.objects.new("_txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    rot = Matrix(((0, 0, -1), (-1, 0, 0), (0, 1, 0)))  # columns: text x -> glTF +z, text y -> glTF +y, text z -> glTF -x
    m = Matrix.Translation(gw.g2b(*pos)) @ rot.to_4x4() @ Matrix.Translation((0, 0, 0.0003))
    me.transform(m)
    n0 = len(g.bm.faces)
    g.bm.from_mesh(me)
    g.bm.faces.ensure_lookup_table()
    mi = g.i(key)
    for f in g.bm.faces[n0:]:
        f.material_index = mi
    bpy.data.meshes.remove(me)


# ---------------------------------------------------------------------------
# The stock thermostat valve and its hoses, clamps and bolts
# ---------------------------------------------------------------------------
def _worm_clamp(mats, parent, k, c, t, r, screw_angle):
    """Worm-drive clamp around a hose at c (axis t). The screw is its own child node on its axis."""
    g = Group(mats)
    o = Vector(c)
    band(g, "stainless", (0, 0, 0), t, r + 0.0003, 0.012, 0.0007)
    tt, u, w = frame_at(c, t)
    d = u * math.cos(screw_angle) + w * math.sin(screw_angle)        # radial, toward the housing
    e = tt.cross(d).normalized()                                       # screw axis, tangent to the band
    hc = d * (r + 0.0045)
    box(g, "stainless", tuple(hc), (0.014, 0.007, 0.0125), rot=basis_rot(tuple(e), tuple(d), tuple(tt)), bevel=0.0012, segs=1)
    # The band's perforations, as a slotted strip over the outside
    for j in range(10):
        a = screw_angle + 0.5 + j * 0.42
        p = (u * math.cos(a) + w * math.sin(a)) * (r + 0.0011)
        box(g, "crack", tuple(p), (0.0012, 0.0002, 0.005), rot=basis_rot(tuple((u * -math.sin(a) + w * math.cos(a))), tuple(u * math.cos(a) + w * math.sin(a)), tuple(tt)), segs=1)
    clamp = g.done(f"stock_valve_clamp_{k}", parent, loc=tuple(o))
    s = Group(mats)
    cyl(s, "stainless", tuple(-e * 0.006), tuple(e * 0.007), 0.0026, segs=10)
    lathe(s, "stainless", tuple(e * 0.007), tuple(e), [(0.0, 0.0), (0.0055, 0.0), (0.0055, 0.0012), (0.0042, 0.0014), (0.0042, 0.0050), (0.0, 0.0050)], segs=6)
    box(s, "crack", tuple(e * 0.0121), (0.0012, 0.0084, 0.0008), rot=basis_rot(tuple(d), tuple(e), tuple(tt)), segs=1)
    screw = s.done(f"stock_valve_clamp_screw_{k}", clamp, loc=tuple(hc))
    return clamp


def build_stock_valve(mats, parent):
    cx, cy, cz = VALVE_C
    g = Group(mats)
    # Two molded halves joined on a horizontal seam with a lip; the upper half is domed
    box(g, "valve_pa", (cx, cy - 0.017, cz), (0.080, 0.034, 0.070), bevel=0.008, segs=3)
    box(g, "valve_pa", (cx, cy + 0.017, cz), (0.074, 0.034, 0.064), bevel=0.013, segs=4)
    box(g, "valve_pa", (cx, cy + 0.0005, cz), (0.087, 0.0045, 0.077), bevel=0.0016, segs=1)
    lathe(g, "valve_pa", (cx, cy + 0.032, cz), (0, 1, 0), [(0.0, 0.0), (0.022, 0.0), (0.020, 0.008), (0.0, 0.010)], segs=28)
    for a in (0, 1, 2, 3):  # molded gussets
        box(g, "valve_pa", (cx + (0.0395 if a < 2 else -0.0395), cy - 0.012, cz + (0.022 if a % 2 else -0.022)), (0.004, 0.026, 0.006), bevel=0.001, segs=1)
    # Mounting ears with molded-in steel sleeves on the back side; the bolts are their own nodes
    for s in (-1, 1):
        box(g, "valve_pa", (cx + s * 0.03, cy - 0.031, cz + 0.044), (0.022, 0.007, 0.026), bevel=0.003)
        cyl(g, "steel", (cx + s * 0.03, cy - 0.0345, cz + 0.05), (cx + s * 0.03, cy - 0.0272, cz + 0.05), 0.0058, segs=16)
    # Ports: inlet (+x, from the head), radiator (-z), bypass (-x)
    nipple(g, "valve_pa", (cx + 0.040, cy + 0.004, cz), (1, 0, 0))
    nipple(g, "valve_pa", (cx, cy + 0.004, cz - 0.035), (0, 0, -1))
    nipple(g, "valve_pa", (cx - 0.040, cy - 0.004, cz), (-1, 0, 0))
    # Molded part number pad (blank) and the hairline crack along the seam at the front left corner
    box(g, "valve_pa", (cx, cy + 0.020, cz - 0.0315), (0.03, 0.012, 0.0015), bevel=0.0005, segs=1)
    crack = [(cx - 0.044, cy + 0.0035, cz - 0.012), (cx - 0.0425, cy + 0.0042, cz - 0.028), (cx - 0.033, cy + 0.004, cz - 0.0395),
             (cx - 0.012, cy + 0.0037, cz - 0.0404)]
    tube(g, "crack", spline(crack, per_m=600), 0.0007, segs=5)
    # Dried coolant crust along the crack and a run down the lower half
    rng = np.random.default_rng(5)
    pts = spline(crack, per_m=500)
    for k in range(0, len(pts), 2):
        p = Vector(pts[k]) + Vector((rng.normal(0, 0.0012), -0.001 + rng.normal(0, 0.0008), rng.normal(0, 0.0012)))
        s = 0.0008 + rng.random() * 0.0014
        geom = bmesh.ops.create_icosphere(g.bm, subdivisions=1, radius=s)
        bmesh.ops.scale(g.bm, vec=(1.0, 1.0, 0.45), verts=geom["verts"])
        bmesh.ops.translate(g.bm, vec=gw.g2b(*p), verts=geom["verts"])
        mi = g.i("crust")
        for f in {f for v in geom["verts"] for f in v.link_faces}:
            f.material_index = mi
    run = spline([(cx - 0.036, cy + 0.001, cz - 0.0362), (cx - 0.0365, cy - 0.012, cz - 0.0366), (cx - 0.0375, cy - 0.028, cz - 0.0362)], per_m=600)
    for k in range(len(run) - 1):
        box(g, "crust", tuple((Vector(run[k]) + Vector(run[k + 1])) / 2), (0.006 - 0.0002 * k, abs(run[k + 1][1] - run[k][1]) + 0.001, 0.0008), segs=1)
    valve = g.done("stock_valve", parent)
    # Strap bracket: plate under the valve, a strap back and across to a leg bolted to the head's left end
    b = Group(mats)
    y = cy - 0.0365
    box(b, "paint", (cx, y, cz + 0.02), (0.085, 0.003, 0.09), bevel=0.001)
    box(b, "paint", (cx - 0.005, y, -1.485), (0.03, 0.003, 0.09), bevel=0.001)
    box(b, "paint", ((cx + -0.296) / 2 - 0.005, y, -1.455), (abs(-0.296 - cx) + 0.02, 0.003, 0.03), bevel=0.001)
    box(b, "paint", (-0.2975, y - 0.033, -1.455), (0.003, 0.066, 0.03), bevel=0.001)
    for s in (-1, 1):  # captive nuts under the plate for the valve's bolts
        cyl(b, "steel", (cx + s * 0.03, y - 0.0015, cz + 0.05), (cx + s * 0.03, y - 0.008, cz + 0.05), 0.0068, segs=6)
    for yy in (y - 0.012, y - 0.052):
        hexbolt(b, "steel", (-0.3010, yy, -1.455), (-1, 0, 0), af=0.010, h=0.006)
    b.done("stock_valve_bracket", parent)
    # Bolts: origin on the axis at the head's top face
    for k, s in enumerate((-1, 1)):
        bb = Group(mats)
        hexbolt(bb, "steel", (0, 0, 0), (0, 1, 0), af=0.010, h=0.0065)
        cyl(bb, "steel", (0, -0.0065, 0), (0, -0.026, 0), 0.0029, segs=10)
        bb.done(f"stock_valve_bolt_{k}", parent, loc=(cx + s * 0.03, cy - 0.0272 + 0.0065, cz + 0.05))
    # Hoses (19 mm ID), each origin at its valve end; worm clamps at the valve, spring clamps at the far ends
    r = 0.0145
    hoses = {
        "inlet": (spline([(cx + 0.046, cy + 0.004, cz), (cx + 0.062, cy + 0.004, cz), (cx + 0.085, cy - 0.006, cz + 0.004),
                          (cx + 0.085, cy - 0.040, cz + 0.008), (-0.335, 0.68, -1.57), (-0.300, 0.68, -1.57)], per_m=220),
                  (1, 0, 0), (-0.304, 0.68, -1.57), (-1, 0, 0)),
        "radiator": (spline([(cx, cy + 0.004, cz - 0.041), (cx, cy + 0.004, cz - 0.060), (cx - 0.025, cy + 0.002, cz - 0.12),
                             (-0.51, 0.74, -1.80), (-0.548, 0.725, -1.865), (-0.552, 0.700, -1.890), (-0.552, 0.676, -1.895)], per_m=200),
                     (0, 0, -1), (-0.552, 0.668, RAD_Z), (0, -1, 0)),
        "bypass": (spline([(cx - 0.046, cy - 0.004, cz), (cx - 0.060, cy - 0.004, cz), (cx - 0.078, cy - 0.025, cz - 0.012),
                           (-0.51, 0.66, -1.615), (-0.49, 0.60, -1.640), (-0.42, 0.572, -1.645), (-0.30, 0.563, -1.645), (-0.10, 0.56, -1.645),
                           (0.12, 0.56, -1.645)], per_m=200),
                   (-1, 0, 0), (0.104, 0.56, -1.645), (1, 0, 0)),
    }
    for k, (name, (pts, port_dir, far, far_dir)) in enumerate(hoses.items()):
        h = Group(mats)
        o = Vector(pts[0])
        hose(h, "rubber", rel(pts, pts[0]), r)
        spring_clamp(h, "steel", tuple(Vector(far) - o), far_dir, r + 0.0005)
        ho = h.done(f"stock_valve_hose_{name}", parent, loc=pts[0])
        cpos = tuple(Vector(pts[0]) + Vector(port_dir) * 0.012)
        _worm_clamp(mats, parent, k, cpos, port_dir, r + 0.0004, (1.2, 0.6, 2.4)[k])
    return valve


# ---------------------------------------------------------------------------
# Electrical and the rest
# ---------------------------------------------------------------------------
BATT = (-0.600, -0.380, 0.345, 0.565, -1.845, -1.670)


def build_battery(mats, parent):
    x0, x1, y0, y1, z0, z1 = BATT
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    g = Group(mats)
    box(g, "batt", (0, (y1 - y0) / 2 - 0.008, 0), (x1 - x0, y1 - y0 - 0.016, z1 - z0), bevel=0.004)
    box(g, "batt_top", (0, y1 - y0 - 0.008, 0), (x1 - x0 + 0.002, 0.016, z1 - z0 + 0.002), bevel=0.003)
    for k in range(6):  # vent cap strip and cell caps
        box(g, "batt_top", (-0.08 + 0.032 * k, y1 - y0 + 0.001, 0.01), (0.024, 0.003, 0.05), bevel=0.001, segs=1)
    for y in np.linspace(0.03, 0.18, 4):  # molded ribs on the case
        box(g, "batt", (0, y, -(z1 - z0) / 2 - 0.0012), (x1 - x0 - 0.02, 0.004, 0.003), bevel=0.001, segs=1)
    top = y1 - y0
    posts = {"pos": (x1 - cx - 0.03, -(z1 - z0) / 2 + 0.03), "neg": (x0 - cx + 0.03, -(z1 - z0) / 2 + 0.03)}
    for key, (px, pz) in posts.items():
        cyl(g, "lead", (px, top, pz), (px, top + 0.018, pz), 0.0085, r2=0.0075, segs=16)
        box(g, "lead", (px, top + 0.012, pz), (0.032, 0.014, 0.022), bevel=0.003)
        hexbolt(g, "steel", (px + 0.012, top + 0.012, pz + 0.011), (0, 0, 1), af=0.010, h=0.005)
    # Cables: red positive with a boot to the fuse box, black negative to the body
    pos = posts["pos"]
    box(g, "red", (pos[0], top + 0.016, pos[1]), (0.04, 0.026, 0.03), bevel=0.008)
    tube(g, "red", spline([(pos[0], top + 0.02, pos[1] - 0.01), (pos[0] + 0.004, top + 0.024, pos[1] + 0.03), (0.0, top + 0.012, 0.09),
                           (-0.07, top + 0.02, 0.15), (-0.598 - cx, 0.60 - y0, -1.53 - cz)]), 0.008, segs=10)
    neg = posts["neg"]
    tube(g, "batt", spline([(neg[0], top + 0.02, neg[1]), (neg[0] - 0.02, top + 0.03, neg[1] + 0.03), (x0 - cx - 0.02, top - 0.05, 0.02),
                            (x0 - cx - 0.035, top - 0.15, 0.06)]), 0.0075, segs=10)
    # Hold-down bar with J-bolts, and the tray under it
    box(g, "paint", (0, top + 0.004, 0.02), (x1 - x0 + 0.03, 0.006, 0.022), bevel=0.002)
    for sx in (-1, 1):
        x = sx * ((x1 - x0) / 2 + 0.012)
        cyl(g, "steel", (x, top + 0.007, 0.02), (x, -0.01, 0.02), 0.003, segs=8)
        hexbolt(g, "steel", (x, top + 0.0125, 0.02), (0, 1, 0), af=0.010, h=0.005)
    box(g, "black_pp", (0, -0.012, 0), (x1 - x0 + 0.04, 0.02, z1 - z0 + 0.04), bevel=0.004)
    return g.done("battery", parent, loc=(cx, y0, cz))


def build_misc(mats, parent):
    g = Group(mats)
    # Fuse and relay box on the left apron, lid clips and the harness leaving it
    box(g, "black_pp", (-0.598, 0.635, -1.475), (0.10, 0.09, 0.15), bevel=0.01, segs=3)
    box(g, "black_pp", (-0.598, 0.684, -1.475), (0.104, 0.012, 0.154), bevel=0.004)
    for z in (-1.53, -1.42):
        box(g, "black_pp", (-0.546, 0.672, z), (0.006, 0.016, 0.02), bevel=0.001)
    # Air box on the right behind the strut tower, its clips, and the accordion duct to the throttle body
    box(g, "black_pp", (0.53, 0.59, -1.07), (0.21, 0.20, 0.18), bevel=0.02, segs=3)
    box(g, "black_pp", (0.53, 0.66, -1.07), (0.216, 0.012, 0.186), bevel=0.004)
    for z in (-1.15, -0.99):
        box(g, "steel", (0.422, 0.65, z), (0.004, 0.03, 0.012), bevel=0.001)
    duct = spline([(0.425, 0.63, -1.08), (0.36, 0.665, -1.08), (0.30, 0.67, -1.08), (0.252, 0.66, -1.08)], per_m=400)
    seg = []
    dist = 0.0
    for k, p in enumerate(duct):
        if k:
            dist += math.dist(p, duct[k - 1])
        seg.append(dist)
    for k in range(len(duct) - 1):
        r0 = 0.040 + 0.004 * math.cos(seg[k] / 0.012 * 2 * math.pi)
        r1 = 0.040 + 0.004 * math.cos(seg[k + 1] / 0.012 * 2 * math.pi)
        cyl(g, "rubber", duct[k], duct[k + 1], r0, r2=r1, segs=24, cap=False)
    band(g, "steel", duct[-3], (-1, 0, 0), 0.041, 0.012, 0.001)
    # Washer fluid bottle (front right, low) with a blue cap on its neck; power steering reservoir
    box(g, "res", (0.575, 0.37, -1.82), (0.14, 0.18, 0.17), bevel=0.02, segs=3)
    cyl(g, "res", (0.625, 0.46, -1.88), (0.625, 0.66, -1.88), 0.016, segs=16)
    cyl(g, "blue", (0.625, 0.66, -1.88), (0.625, 0.68, -1.88), 0.021, segs=20)
    cyl(g, "res", (0.56, 0.66, -1.62), (0.56, 0.735, -1.62), 0.032, segs=24)
    cyl(g, "black_pp", (0.56, 0.735, -1.62), (0.56, 0.752, -1.62), 0.026, segs=24)
    tube(g, "rubber", spline([(0.56, 0.665, -1.60), (0.48, 0.64, -1.45), (0.36, 0.66, -1.24), (0.30, 0.62, -1.21)]), 0.0085, segs=10)
    # Wiring loom along the left apron in split corrugated conduit, with tie clips
    loom = spline([(-0.598, 0.69, -1.41), (-0.63, 0.715, -1.34), (-0.645, 0.724, -1.26), (-0.645, 0.72, -1.14), (-0.60, 0.70, -1.02), (-0.40, 0.75, -1.00), (-0.20, 0.75, -1.02),
                   (0.0, 0.76, -1.04), (0.15, 0.78, -1.06)])
    tube(g, "loom", loom, 0.009, segs=10, uv=100.0)
    for k in range(1, len(loom) - 1, 28):
        cyl(g, "black_pp", tuple(Vector(loom[k]) - Vector((0, 0.012, 0))), tuple(Vector(loom[k]) + Vector((0, 0.012, 0))), 0.0105, segs=10, cap=False)
    # Engine-to-body ground strap
    tube(g, "copper", spline([(-0.30, 0.66, -1.30), (-0.36, 0.69, -1.29), (-0.44, 0.70, -1.30), (-0.50, 0.70, -1.33)]), 0.004, segs=6)
    return g.done("car_bay_parts", parent)


def build_prop_pivot(mats, parent):
    """Pivot clip where the hood's prop rod hinges on the radiator support tie bar."""
    g = Group(mats)
    x, y, z = F.PROP_ROD_BASE
    box(g, "black_pp", (0, -0.004, 0), (0.03, 0.008, 0.026), bevel=0.002)
    for s in (-1, 1):
        box(g, "black_pp", (s * 0.009, 0.008, 0), (0.004, 0.018, 0.02), bevel=0.0015)
    cyl(g, "steel", (-0.012, 0.010, 0), (0.012, 0.010, 0), 0.0028, segs=10)
    return g.done("hood_prop_rod_pivot", parent, loc=(x, y, z))


def build_engine_bay(parent):
    mats = build_materials()
    root = gw.empty("car_engine_bay", (0, 0, 0), parent)
    build_structure(mats, root)
    build_engine(mats, root)
    for name, (z, y, r) in PULLEYS.items():
        _pulley(mats, root, name, z, y, r)
    build_belt(mats, root)
    build_radiator(mats, root)
    build_cooling_hoses(mats, root)
    build_reservoir(mats, root)
    build_stock_valve(mats, root)
    build_battery(mats, root)
    build_misc(mats, root)
    build_prop_pivot(mats, root)
    missing = [n for n in ENGINE_NODES if n not in bpy.data.objects]
    assert not missing, f"missing engine nodes: {missing}"


# ---------------------------------------------------------------------------
# Standalone preview
# ---------------------------------------------------------------------------
def _stand_ins():
    gray = gw.pbr_material("_standin", base=(0.30, 0.32, 0.35), roughness=0.4, metallic=0.3)
    floor = gw.pbr_material("_floor", base=(0.35, 0.34, 0.32), roughness=0.8)
    bm = gw.new_bm()
    for s in (-1, 1):  # fender tops
        gw.bm_box(bm, (s * 0.76, 0.60, -1.50), (0.20, 0.26, 1.10), mat=0, bevel=0.03)
    gw.bm_box(bm, (0, 0.40, -2.14), (1.66, 0.34, 0.20), mat=0, bevel=0.05)          # bumper and grille
    gw.bm_box(bm, (0, 0.90, -0.80), (1.40, 0.06, 0.30), mat=0)                       # cowl / windshield base
    hz, hy = F.HOOD_HINGE
    a = math.radians(F.HOOD_OPEN_DEG)
    L = hz - F.HOOD_FRONT[0]
    c = (0, hy + math.sin(a) * L / 2, hz - math.cos(a) * L / 2)
    rot = Matrix.Rotation(-a, 3, "X")
    gw.bm_box(bm, c, (1.36, 0.012, L), mat=0, rot=rot)
    gw.bm_box(bm, (0, -0.005, -1.0), (6.0, 0.01, 6.0), mat=1)
    gw.obj_from_bm("_standins", bm, [gray, floor])


if __name__ == "__main__":
    gw.reset_scene()
    root = gw.empty("_car_root")
    build_engine_bay(root)
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
    print(f"[engine] triangles {tris}")
    _stand_ins()
    lights = [((0.4, 2.5, -1.0), 700, (1.0, 0.95, 0.86), 0.4), ((-1.4, 1.8, -2.6), 220, (1.0, 0.96, 0.9), 0.5)]
    views = {
        "bay": ((-0.9, 1.6, -2.7), (0.0, 0.55, -1.45), 24),
        "valve": ((-0.75, 1.05, -2.05), (-0.43, 0.72, -1.60), 40),
        "drive": ((0.95, 1.15, -2.15), (0.37, 0.52, -1.42), 30),
    }
    only = os.environ.get("EPIPHANY_VIEWS")
    for name, (cam, look, lens) in views.items():
        if only and name not in only.split(","):
            continue
        gw.preview_render(f"/tmp/claude-1000/car_engine_{name}.png", cam, look, lights, lens=lens, size=(960, 640), samples=28)
