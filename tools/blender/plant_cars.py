#!/usr/bin/env python3
"""
Epiphany prologue: the background cars in the Halvorsen Stamping lot and on the road (Blender 5.2). Eight period
body types a Michigan plant lot held in the early 2010s, none of them a real model: a 2000s compact sedan, a 1990s
midsize sedan, an older full-size sedan, an extended-cab pickup, a minivan, a small SUV, a boxy 1990s SUV and a
cargo van.

Each body is a dense loft of smooth cross-sections (rolled rocker, side bulge, shoulder, greenhouse with tumblehome,
crowned hood and roof) along pchip-smoothed side profiles, with rounded plan corners and curved end fascias. The
wheel openings are cut into the sections as true arches over dark wheelhouse liners; the glass is inset into black
rubber frames; panel gaps, lamps, grille and plate are projected onto the skin; bumpers are swept along the plan
outline; wheels are lathed tires on hubcaps, steel or alloy wheels. Road dirt, salt spray and rust ride in the
paint's vertex colors (grime) and its UV x (rust, scaled per car by the game).

Run:   blender --background --python tools/blender/plant_cars.py
Writes assets/plant_cars.glb: one root per variant (pc_<variant>), origin on the ground at the middle of the car,
nose toward glTF -z. Children: <root>_body (paint, glass with the lamp lenses, parts) and <root>_panel (the
front-left door skin, paint only, so a car can wear a mismatched door). Three materials in all: pc_paint (white,
tinted per car through its vertex colors), pc_glass (vertex-colored; lenses are the bright ones) and pc_parts
(vertex color times a small pattern atlas: rubber, plastics, chrome, tires, wheels, grille, plate).
"""

import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gw_common as gw  # noqa: E402

OUT_GLB = os.path.join(gw.REPO_ROOT, "assets", "plant_cars.glb")

# Side profile keys: (t along the length from the front bumper 0 to the rear 1, top y, belt y, roof half-width
# factor), smoothed by pchip. glass: (t windshield base, roof front, roof rear, backlight base); side: the side
# glass's t range; bpillar and pillars: t of the pillars between the side windows; doors: t of the vertical door
# gaps; corner: plan-view corner radii (front, rear) in meters; rust: how far gone the variant's oldest copies are.
VARIANTS = {
    "compact": dict(L=4.45, W=1.72, bottom=0.27, wheel_r=0.31, axles=(0.17, 0.78), bumper="body", corner=(0.42, 0.32),
                    keys=[(0.0, 0.62, 0.62, 0.9), (0.04, 0.78, 0.78, 0.95), (0.30, 0.93, 0.93, 0.95), (0.36, 0.95, 0.95, 0.80),
                          (0.53, 1.42, 0.97, 0.74), (0.72, 1.40, 0.99, 0.74), (0.86, 1.06, 1.02, 0.85), (0.975, 1.0, 1.0, 0.92), (1.0, 0.90, 0.90, 0.9)],
                    glass=(0.36, 0.53, 0.72, 0.86), side=(0.39, 0.775), bpillar=0.62, doors=(0.355, 0.615, 0.755),
                    trunk=0.875, wheel="cover", rust=0.15, arch_gap=0.056, tail="wide"),
    "midsize90": dict(L=4.85, W=1.78, bottom=0.28, wheel_r=0.32, axles=(0.17, 0.78), bumper="gray", corner=(0.30, 0.24),
                      keys=[(0.0, 0.60, 0.60, 0.9), (0.03, 0.74, 0.74, 0.96), (0.28, 0.86, 0.86, 0.96), (0.34, 0.88, 0.88, 0.80),
                            (0.48, 1.38, 0.90, 0.76), (0.70, 1.37, 0.92, 0.76), (0.80, 0.99, 0.95, 0.88), (0.98, 0.96, 0.96, 0.93), (1.0, 0.86, 0.86, 0.9)],
                      glass=(0.34, 0.48, 0.70, 0.80), side=(0.37, 0.735), bpillar=0.59, doors=(0.335, 0.585, 0.725),
                      trunk=0.815, wheel="cover", rust=0.6, arch_gap=0.058, antenna=True, tail="wide"),
    "fullsize": dict(L=5.35, W=1.96, bottom=0.29, wheel_r=0.34, axles=(0.17, 0.75), bumper="chrome", corner=(0.24, 0.22),
                     keys=[(0.0, 0.62, 0.62, 0.92), (0.02, 0.80, 0.80, 0.97), (0.30, 0.90, 0.90, 0.97), (0.35, 0.92, 0.92, 0.80),
                           (0.47, 1.44, 0.94, 0.77), (0.67, 1.43, 0.95, 0.77), (0.76, 1.00, 0.98, 0.90), (0.985, 0.98, 0.98, 0.95), (1.0, 0.88, 0.88, 0.92)],
                     glass=(0.35, 0.47, 0.67, 0.76), side=(0.38, 0.695), bpillar=0.56, doors=(0.345, 0.555, 0.69),
                     trunk=0.775, wheel="cover", rust=0.85, arch_gap=0.058, pillar_paint=True, antenna=True, chrome_grille=True, tail="wide"),
    "pickup": dict(L=5.55, W=1.98, bottom=0.43, wheel_r=0.39, axles=(0.15, 0.77), bumper="chrome", corner=(0.28, 0.08),
                   keys=[(0.0, 0.85, 0.85, 0.95), (0.02, 1.08, 1.08, 0.98), (0.24, 1.18, 1.18, 0.98), (0.29, 1.20, 1.20, 0.82),
                         (0.38, 1.84, 1.22, 0.80), (0.56, 1.84, 1.22, 0.80), (0.575, 1.24, 1.22, 0.98), (0.995, 1.24, 1.22, 0.98), (1.0, 1.22, 1.20, 0.98)],
                   glass=(0.29, 0.38, 0.56, 0.575), side=(0.31, 0.545), bpillar=0.455, doors=(0.285, 0.45, 0.553, 0.581),
                   bed=True, wheel="steel", rust=0.9, antenna=True, chrome_grille=True, arch_gap=0.068, tire_w=0.25,
                   mirror=(0.20, 0.24), tail="tall", plate_y=0.86),
    "minivan": dict(L=5.05, W=1.93, bottom=0.28, wheel_r=0.33, axles=(0.17, 0.79), bumper="body", corner=(0.48, 0.18),
                    keys=[(0.0, 0.62, 0.62, 0.9), (0.04, 0.82, 0.82, 0.95), (0.16, 0.98, 0.98, 0.95), (0.20, 1.0, 1.0, 0.84),
                          (0.36, 1.74, 1.04, 0.80), (0.93, 1.76, 1.06, 0.80), (0.985, 1.62, 1.06, 0.84), (1.0, 0.70, 0.70, 0.9)],
                    glass=(0.20, 0.36, 0.93, 0.985), side=(0.22, 0.93), bpillar=0.43, pillars=(0.70,), doors=(0.215, 0.425, 0.69),
                    track=(0.69, 0.86), hatch=True, rails=True, wheel="cover", rust=0.35, arch_gap=0.058, tail="tall", plate_y=0.78),
    "suv_small": dict(L=4.40, W=1.80, bottom=0.36, wheel_r=0.35, axles=(0.16, 0.79), bumper="gray", corner=(0.38, 0.20),
                      keys=[(0.0, 0.70, 0.70, 0.92), (0.03, 0.90, 0.90, 0.96), (0.22, 1.02, 1.02, 0.96), (0.27, 1.04, 1.04, 0.84),
                            (0.40, 1.68, 1.08, 0.80), (0.93, 1.68, 1.10, 0.80), (0.98, 1.55, 1.10, 0.86), (1.0, 0.80, 0.80, 0.92)],
                      glass=(0.27, 0.40, 0.93, 0.98), side=(0.29, 0.925), bpillar=0.53, pillars=(0.775,), doors=(0.28, 0.525, 0.73),
                      hatch=True, rails=True, wheel="alloy", rust=0.3, arch_gap=0.062, tail="tall", plate_y=0.95),
    "suv_boxy": dict(L=4.80, W=1.86, bottom=0.39, wheel_r=0.37, axles=(0.17, 0.78), bumper="gray", corner=(0.20, 0.14),
                     keys=[(0.0, 0.74, 0.74, 0.94), (0.02, 0.98, 0.98, 0.98), (0.27, 1.08, 1.08, 0.98), (0.31, 1.10, 1.10, 0.86),
                           (0.40, 1.78, 1.12, 0.84), (0.97, 1.78, 1.12, 0.84), (0.995, 1.74, 1.12, 0.86), (1.0, 0.85, 0.85, 0.94)],
                     glass=(0.31, 0.40, 0.97, 0.995), side=(0.33, 0.96), bpillar=0.52, pillars=(0.79,), doors=(0.31, 0.515, 0.74),
                     hatch=True, rails=True, wheel="steel", rust=0.85, antenna=True, arch_gap=0.064, tail="tall", plate_y=0.98),
    "workvan": dict(L=5.40, W=2.01, bottom=0.35, wheel_r=0.36, axles=(0.14, 0.74), bumper="gray", corner=(0.34, 0.10),
                    keys=[(0.0, 0.80, 0.80, 0.94), (0.03, 1.02, 1.02, 0.97), (0.14, 1.16, 1.16, 0.97), (0.18, 1.18, 1.18, 0.90),
                          (0.30, 2.04, 1.20, 0.92), (0.99, 2.06, 1.20, 0.94), (1.0, 1.95, 1.20, 0.94)],
                    glass=(0.18, 0.30, 0.30, 0.30), side=(0.195, 0.325), bpillar=0.335, doors=(0.175, 0.33, 0.36, 0.62),
                    cab=(0.18, 1.0), track=(0.62, 0.80), van=True, wheel="steel", rust=0.7, arch_gap=0.064, tire_w=0.23,
                    mirror=(0.20, 0.26), tail="tall", plate_y=0.72),
}

# Face kinds: what a face is, so its material, atlas cell and vertex color follow.
(PAINT, GLASS, LINER, BLACK, GRAY, CHROME, TIRE, W_COVER, W_STEEL, W_ALLOY, GRILLE, PLATE, HEAD, TAIL, AMBER,
 REVERSE, BED, MIRROR) = range(18)
MAT_OF = {PAINT: 0, GLASS: 3, HEAD: 1, TAIL: 1, AMBER: 1, REVERSE: 1}
# Parts atlas: 4 x 4 cells; kind -> cell. Patterned cells are mapped per face, plain ones at the cell's center.
CELL = {LINER: 1, BLACK: 0, GRAY: 0, CHROME: 2, TIRE: 1, W_COVER: 4, W_STEEL: 5, W_ALLOY: 6, GRILLE: 7, PLATE: 8,
        BED: 1, MIRROR: 2}
PATTERNED = (W_COVER, W_STEEL, W_ALLOY, GRILLE, PLATE)
# Linear vertex colors for everything but paint. Dark tinted automotive glass stays dark under night sodium poles
# while catching crisp sky/lamp sheen (and stays strictly below the 0.15 runtime headlamp glow threshold).
# REVERSE stays low unlit smoked-clear (0.095) so parked pickups never show glowing white backup lamps!
KIND_RGB = {GLASS: (0.012, 0.020, 0.028), HEAD: (0.21, 0.22, 0.23), TAIL: (0.20, 0.010, 0.007), AMBER: (0.175, 0.048, 0.004),
            REVERSE: (0.095, 0.100, 0.106), LINER: (0.014, 0.014, 0.015), BLACK: (0.018, 0.018, 0.020), GRAY: (0.075, 0.075, 0.078),
            CHROME: (0.58, 0.59, 0.60), TIRE: (0.028, 0.028, 0.028), W_COVER: (0.80, 0.80, 0.80), W_STEEL: (0.50, 0.50, 0.50),
            W_ALLOY: (0.75, 0.75, 0.76), GRILLE: (0.20, 0.20, 0.22), PLATE: (1.0, 1.0, 1.0), BED: (0.040, 0.040, 0.042),
            MIRROR: (0.60, 0.62, 0.65)}
# Section point indices: 0 under center, 1..7 the side from the rocker up, 8 the belt (shoulder), 9..13 the
# greenhouse or hood, 14 the roof or hood center.
J_BELT = 8
SIDE_FR = (0.0, 0.0, 0.05, 0.17, 0.33, 0.50, 0.70, 0.90, 1.0)
SIDE_X = (0.0, 0.80, 0.95, 0.975, 0.99, 1.0, 1.0, 0.985, 0.955)


def pchip(xs, ys):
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
        x = min(max(x, xs[0]), xs[-1])
        i = int(min(max(np.searchsorted(xs, x) - 1, 0), len(xs) - 2))
        t = (x - xs[i]) / h[i]
        return float((2 * t ** 3 - 3 * t ** 2 + 1) * ys[i] + (t ** 3 - 2 * t ** 2 + t) * h[i] * m[i]
                     + (-2 * t ** 3 + 3 * t ** 2) * ys[i + 1] + (t ** 3 - t ** 2) * h[i] * m[i + 1])
    return f


def smooth(e0, e1, x):
    u = min(max((x - e0) / (e1 - e0), 0.0), 1.0)
    return u * u * (3 - 2 * u)


class Car:
    def __init__(self, key, v):
        self.key, self.v = key, v
        self.L, self.W, self.hw, self.b, self.r = v["L"], v["W"], v["W"] / 2, v["bottom"], v["wheel_r"]
        ts = [k[0] for k in v["keys"]]
        self.top = pchip(ts, [k[1] for k in v["keys"]])
        self.belt = pchip(ts, [k[2] for k in v["keys"]])
        self.roof = pchip(ts, [k[3] for k in v["keys"]])
        self.R = self.r + v.get("arch_gap", 0.065)
        self.axz = [self.z(a) for a in v["axles"]]
        self.cab = v.get("cab", (v["glass"][0], v["glass"][3]))

    def z(self, t):
        return -self.L / 2 + t * self.L

    def t_of(self, z):
        return (z + self.L / 2) / self.L

    def plan(self, t):
        """Half width in plan view: circular corners of the variant's radii at both ends."""
        rf, rr = self.v["corner"]
        w = self.hw
        for r, d in ((rf, t * self.L), (rr, (1 - t) * self.L)):
            if d < r:
                w = min(w, self.hw - r + math.sqrt(max(r * r - (r - d) ** 2, 0.0)))
        return w

    def arch_y(self, z):
        for za in self.axz:
            dz = z - za
            if abs(dz) <= self.R:
                return self.r + math.sqrt(self.R * self.R - dz * dz)
        return None

    def section(self, t):
        """Half cross-section [(x, y, state)] from the bottom center up the right side to the top center. state:
        0 skin, 1 wheelhouse liner, 2 the arch lip."""
        top, belt, rf = self.top(t), self.belt(t), self.roof(t)
        belt = min(belt, top)
        hw, b = self.plan(t), self.b
        sh = max(belt - b, 0.05)
        pts = [[hw * xf, b + sh * yf, 0] for xf, yf in zip(SIDE_X, SIDE_FR)]
        g0, g3 = self.cab
        k = smooth(g0 - 0.03, g0 + 0.01, t) * (1.0 - smooth(g3 - 0.01, g3 + 0.02, t))
        g = max(top - belt, 0.0)
        rw = hw * rf
        drip = (rw + 0.03, top - min(0.10, 0.45 * g))
        mid = ((hw * 0.955 + drip[0]) / 2 + 0.012 * smooth(0.1, 0.3, g), (belt + drip[1]) / 2)
        cabin = [mid, drip, (rw - 0.01, top - min(0.04, 0.2 * g)), (rw * 0.88, top - min(0.012, 0.06 * g)),
                 (rw * 0.48, top), (0.0, top + 0.004)]
        hood = [(hw * 0.92, top + 0.012), (hw * 0.84, top + 0.024), (hw * 0.74, top + 0.033), (hw * 0.55, top + 0.042),
                (hw * 0.28, top + 0.047), (0.0, top + 0.049)]
        for (hx, hy), (cx, cy) in zip(hood, cabin):
            pts.append([hx + (cx - hx) * k, hy + (cy - hy) * k, 0])
        ya = self.arch_y(self.z(t))
        if ya is not None and ya > b + 0.006:
            # Keep constant topology across the wheel arch: j=1 is inner liner, j=2 is the continuous
            # arch lip, and j=3..7 redistribute smoothly up to the belt so fender normals stay crease-free.
            y_lip = min(ya, belt - 0.04)
            u_lip = min(max((y_lip - b) / sh, SIDE_FR[2]), 0.96)
            x_lip = hw * float(np.interp(u_lip, SIDE_FR[2:], SIDE_X[2:]))
            flare = 0.012 if self.v.get("bed") or self.v.get("van") else 0.0
            pts[1] = [hw * 0.58, y_lip, 1]
            pts[2] = [x_lip + flare, y_lip, 2]
            for j in range(3, J_BELT):
                frac = (SIDE_FR[j] - SIDE_FR[2]) / (1.0 - SIDE_FR[2])
                yj = y_lip + (belt - y_lip) * frac
                uj = (yj - b) / sh
                xj = hw * float(np.interp(uj, SIDE_FR[2:], SIDE_X[2:]))
                pts[j] = [xj, yj, 0]
        return pts

    def stations(self):
        v = self.v
        g0, g1, g2, g3 = v["glass"]
        must = [0.0, 1.0, g0, g1, g2, g3, *v["side"]]
        for p in (v["bpillar"], *v.get("pillars", ())):
            must += [p - 0.012, p + 0.012]
        dy_cut = max(self.b - self.r, 0.0)
        dz_cut = math.sqrt(max(self.R * self.R - dy_cut * dy_cut, 1e-4))
        for za in self.axz:
            for f in (-1.02, -0.992, -0.94, -0.84, -0.68, -0.48, -0.24, 0.0, 0.24, 0.48, 0.68, 0.84, 0.94, 0.992, 1.02):
                must.append(self.t_of(za + f * dz_cut))
        rf, rr = v["corner"]
        for q in (0.03, 0.1, 0.22, 0.4, 0.65):
            must += [rf / self.L * q, 1 - rr / self.L * q]
        ts = sorted({round(t, 5) for t in must if 0.0 <= t <= 1.0})
        us = np.linspace(0, 1, 30)
        for t in 0.55 * us + 0.45 * (0.5 - 0.5 * np.cos(np.pi * us)):
            if min(abs(t - m) for m in ts) > 0.012:
                ts.append(float(t))
        return sorted(ts)


# ---------------------------------------------------------------------------
# Parts atlas
# ---------------------------------------------------------------------------
def atlas_images(size=512):
    n = size // 4
    col = np.ones((size, size, 3), np.float32)
    orm = np.zeros((size, size, 3), np.float32)
    orm[..., 0] = 1.0
    cell_rm = {0: (0.84, 0.0), 1: (0.94, 0.0), 2: (0.28, 0.86), 3: (0.35, 0.8), 4: (0.35, 0.65), 5: (0.5, 0.35),
               6: (0.32, 0.8), 7: (0.76, 0.12), 8: (0.4, 0.0)}
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    u, v = (xx + 0.5) / n, (yy + 0.5) / n
    # Pattern coordinates inside the cell's 6% margin.
    pu, pv = (u - 0.06) / 0.88, (v - 0.06) / 0.88
    rad = np.hypot(pu - 0.5, pv - 0.5) * 2.0
    ang = np.arctan2(pv - 0.5, pu - 0.5)

    def put(cell, rgb):
        cx, cy = cell % 4, cell // 4
        col[cy * n:(cy + 1) * n, cx * n:(cx + 1) * n] = rgb

    for cell, (rough, metal) in cell_rm.items():
        cx, cy = cell % 4, cell // 4
        orm[cy * n:(cy + 1) * n, cx * n:(cx + 1) * n, 1] = rough
        orm[cy * n:(cy + 1) * n, cx * n:(cx + 1) * n, 2] = metal
    # Hubcap: rim lip, silver face with eight dark vents, a dark center emblem.
    c = np.full((n, n), 0.85, np.float32)
    c[rad > 0.9] = 0.35
    vents = (rad > 0.55) & (rad < 0.8) & (np.cos(ang * 8) > 0.55)
    c[vents] = 0.06
    c[(rad > 0.3) & (rad < 0.35)] = 0.45
    c[rad < 0.17] = 0.3
    put(4, np.repeat(c[..., None], 3, 2))
    # Steel wheel: painted disc, six round holes, chrome center cap, five lug nuts.
    c = np.full((n, n), 0.55, np.float32)
    c[rad > 0.88] = 0.7
    for k in range(6):
        a = k * math.pi / 3
        c[np.hypot(pu - 0.5 - 0.31 * math.cos(a), pv - 0.5 - 0.31 * math.sin(a)) < 0.07] = 0.03
    c[rad < 0.24] = 0.9
    for k in range(5):
        a = k * 2 * math.pi / 5 + 0.3
        c[np.hypot(pu - 0.5 - 0.17 * math.cos(a), pv - 0.5 - 0.17 * math.sin(a)) < 0.025] = 0.35
    put(5, np.repeat(c[..., None], 3, 2))
    # Alloy: five spokes, dark between them.
    c = np.full((n, n), 0.8, np.float32)
    gaps = (rad > 0.3) & (rad < 0.86) & (np.cos(ang * 5) < 0.35)
    c[gaps] = 0.04
    c[rad > 0.86] = 0.7
    c[rad < 0.12] = 0.4
    put(6, np.repeat(c[..., None], 3, 2))
    # Grille: smooth anti-aliased recessed matte-dark horizontal louver slats over deep dark radiator mesh backing.
    slat_wave = 0.5 + 0.5 * np.cos(pv * math.pi * 8.0)
    slat_face = np.clip((slat_wave - 0.35) / 0.45, 0.0, 1.0)
    # Subtle dark honeycomb/mesh micro-variation behind the slats (no high-frequency binary aliasing).
    mesh_bg = 0.10 + 0.05 * (0.5 + 0.5 * np.cos(pu * math.pi * 16.0)) * (0.5 + 0.5 * np.cos(pv * math.pi * 16.0))
    c = (mesh_bg * (1.0 - slat_face) + 0.42 * slat_face).astype(np.float32)
    # Subtle vertical structural dividers inside the grille recess.
    v_rib = np.exp(-((np.abs((pu * 4.0) - np.round(pu * 4.0))) / 0.045) ** 2) * 0.18
    c = np.clip(c + v_rib * (1.0 - 0.5 * slat_face), 0.06, 0.58)
    # Soft recessed perimeter shadow + clean matte bezel border.
    inner_edge = np.minimum(np.minimum(pu, 1.0 - pu), np.minimum(pv, 1.0 - pv))
    c *= np.clip(0.45 + 0.55 * (inner_edge / 0.09), 0.45, 1.0)
    border = (pu < 0.045) | (pu > 0.955) | (pv < 0.075) | (pv > 0.925)
    c[border] = 0.46
    put(7, np.repeat(c[..., None], 3, 2))
    # Michigan plate: white, a blue band across the top, seven dark blue characters.
    plate = np.ones((n, n, 3), np.float32) * 0.92
    blue = np.array([0.03, 0.06, 0.25], np.float32)
    plate[(pv > 0.82) & (pv < 0.9)] = blue * 2
    # Characters: stroked glyph shapes (outlines with a bar), with a gap after the third.
    for k in range(7):
        x0 = 0.1 + k * 0.105 + (0.04 if k > 2 else 0.0)
        inside = (pu > x0) & (pu < x0 + 0.072) & (pv > 0.26) & (pv < 0.70)
        hollow = (pu > x0 + 0.018) & (pu < x0 + 0.054) & (pv > 0.31) & (pv < 0.65)
        glyph = inside & ~hollow
        if k % 3 == 1:
            glyph |= inside & (np.abs(pv - 0.48) < 0.025)
        if k % 2 == 0:
            glyph &= ~((pu > x0 + 0.054) & (pv > 0.31) & (pv < 0.47))
        plate[glyph] = blue
    plate[(pu < 0.03) | (pu > 0.97) | (pv < 0.05) | (pv > 0.95)] = 0.5
    put(8, plate)
    return (gw.np_image("pc_parts_color", col), gw.np_image("pc_parts_orm", orm, "Non-Color"))


def cell_uv(cell, fu, fv):
    cx, cy = cell % 4, cell // 4
    return ((cx + 0.06 + 0.88 * min(max(fu, 0.0), 1.0)) / 4.0, (cy + 0.06 + 0.88 * min(max(fv, 0.0), 1.0)) / 4.0)


# ---------------------------------------------------------------------------
# Building
# ---------------------------------------------------------------------------
class Builder:
    def __init__(self, car):
        self.c = car
        self.bm = gw.new_bm()
        self.uv = self.bm.loops.layers.uv.verify()
        self.kind = self.bm.faces.layers.int.new("kind")
        self.patterned = self.bm.faces.layers.int.new("patterned")

    def face(self, pts, kind, normal=None, uvs=None):
        """A face from glTF points; flipped to face along normal (glTF) when given."""
        vs = [self.bm.verts.new(gw.g2b(*p)) for p in pts]
        f = self.bm.faces.new(vs)
        self.tag(f, kind, normal)
        if uvs is not None:
            for lp, q in zip(f.loops, uvs):
                lp[self.uv].uv = q
            f[self.patterned] = 1
        return f

    def tag(self, f, kind, normal=None):
        f[self.kind] = kind
        f.material_index = MAT_OF.get(kind, 2)
        f.smooth = True
        if normal is not None:
            f.normal_update()
            if f.normal.dot(Vector(gw.g2b(*normal))) < 0:
                f.normal_flip()

    def tag_all(self, faces, kind):
        for f in faces:
            self.tag(f, kind)

    # --- the skin ---
    def skin(self):
        c, v, bm = self.c, self.c.v, self.bm
        g0, g1, g2, g3 = v["glass"]
        s0, s1 = v["side"]
        pillars = (v["bpillar"], *v.get("pillars", ()))
        ts = c.stations()
        rings = []
        for t in ts:
            sec = c.section(t)
            z = c.z(t)
            right = [bm.verts.new(gw.g2b(x, y, z)) for x, y, _ in sec]
            left = [right[0]] + [bm.verts.new(gw.g2b(-x, y, z)) for x, y, _ in sec[1:-1]] + [right[-1]]
            rings.append((t, z, sec, right, left))
        door0, door1 = v["doors"][0], v["doors"][1]
        self.panel_faces = []
        loft = []
        for (t0, z0, s_a, R0, L0), (t1, z1, s_b, R1, L1) in zip(rings[:-1], rings[1:]):
            tm = (t0 + t1) / 2
            for side, A, B in ((1, R0, R1), (-1, L0, L1)):
                for j in range(len(s_a) - 1):
                    if v.get("bed") and tm > g3 + 0.001 and j > J_BELT:
                        continue
                    quad = (A[j], A[j + 1], B[j + 1], B[j])
                    if len(set(quad)) < 3:
                        continue
                    states = (s_a[j][2], s_a[j + 1][2], s_b[j][2], s_b[j + 1][2])
                    if 1 in states:
                        kind = LINER
                    elif j in (J_BELT, J_BELT + 1) and s0 < tm < s1:
                        kind = GLASS
                        if any(abs(tm - p) < 0.015 for p in pillars):
                            kind = PAINT if v.get("pillar_paint") else BLACK
                    elif j >= J_BELT + 3 and (g0 < tm < g1 or (g2 < tm < g3 and g3 - g2 > 0.001)):
                        kind = GLASS
                    else:
                        kind = PAINT
                    try:
                        f = bm.faces.new(quad if len(set(quad)) == 4 else [q for i, q in enumerate(quad) if q not in quad[:i]])
                    except ValueError:
                        continue
                    self.tag(f, kind)
                    loft.append(f)
                    if side == -1 and kind == PAINT and 2 <= j < J_BELT and door0 < tm < door1:
                        self.panel_faces.append(f)
        # End fascias: smooth multi-column curved bands from the side to center line so front/rear decks stay crease-free.
        for (t, z, sec, R, L), s, bulge in ((rings[0][:5], -1, 0.048), (rings[-1][:5], 1, 0.026)):
            fracs = (0.76, 0.50, 0.24)
            C = [R[0]] + [bm.verts.new(gw.g2b(0.0, y, z + s * bulge)) for _, y, _ in sec[1:-1]] + [R[-1]]
            R_cols = [R] + [[bm.verts.new(gw.g2b(x * fr, y, z + s * bulge * (1.0 - fr * fr))) for x, y, _ in sec] for fr in fracs] + [C]
            L_cols = [L] + [[bm.verts.new(gw.g2b(-x * fr, y, z + s * bulge * (1.0 - fr * fr))) for x, y, _ in sec] for fr in fracs] + [C]
            for j in range(len(sec) - 1):
                if sec[j + 1][1] <= sec[j][1] + 1e-4:
                    continue
                for cols in (R_cols, L_cols):
                    for A_col, B_col in zip(cols[:-1], cols[1:]):
                        quad = (A_col[j], A_col[j + 1], B_col[j + 1], B_col[j])
                        q = [x for i, x in enumerate(quad) if x not in quad[:i]]
                        if len(q) < 3:
                            continue
                        try:
                            f = bm.faces.new(q)
                        except ValueError:
                            continue
                        self.tag(f, PAINT)
                        loft.append(f)
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-5)
        loft = [f for f in loft if f.is_valid]
        bmesh.ops.recalc_face_normals(bm, faces=loft)
        glass = [f for f in loft if f[self.kind] == GLASS]
        res = bmesh.ops.inset_region(bm, faces=glass, thickness=0.022, depth=-0.009, use_even_offset=True)
        self.tag_all(res["faces"], LINER)
        bm.faces.ensure_lookup_table()
        self.bvh = BVHTree.FromBMesh(bm)
        self.bvh_kind = [f[self.kind] for f in bm.faces]
        self.panel_faces = [f for f in self.panel_faces if f.is_valid]

    def hit(self, origin, direction, allow=(PAINT, BLACK, GRAY), facing=0.35):
        """The skin point a ray meets, if it is skin (not glass or liner) and faces the ray (no grazing hits)."""
        d = Vector(gw.g2b(*direction))
        loc, nrm, idx, _ = self.bvh.ray_cast(Vector(gw.g2b(*origin)), d)
        if loc is None or self.bvh_kind[idx] not in allow or -nrm.dot(d) < facing:
            return None
        return (loc.x, loc.z, -loc.y), (nrm.x, nrm.z, -nrm.y)

    def ray(self, axis, a, b):
        """Shoot at the skin along an axis: 'front'/'rear' (a = x, b = y), 'right'/'left' (a = z, b = y), 'top' (a = x, b = z)."""
        c = self.c
        far = c.L
        if axis == "front":
            return self.hit((a, b, -far), (0, 0, 1))
        if axis == "rear":
            return self.hit((a, b, far), (0, 0, -1))
        if axis == "right":
            return self.hit((far, b, a), (-1, 0, 0))
        if axis == "left":
            return self.hit((-far, b, a), (1, 0, 0))
        return self.hit((a, 4.0, b), (0, -1, 0))

    # --- projected details ---
    def patch(self, axis, a0, a1, b0, b1, kind, nu=5, nv=3, off=0.005):
        grid = []
        for iv in range(nv + 1):
            row = []
            for iu in range(nu + 1):
                fu, fv = iu / nu, iv / nv
                # Round the corners a little.
                cu, cv = fu - 0.5, fv - 0.5
                if abs(cu) > 0.4 and abs(cv) > 0.4:
                    cu, cv = cu * 0.9, cv * 0.85
                h = self.ray(axis, a0 + (a1 - a0) * (cu + 0.5), b0 + (b1 - b0) * (cv + 0.5))
                if h is None:
                    row.append(None)
                    continue
                p, n = h
                row.append(((p[0] + n[0] * off, p[1] + n[1] * off, p[2] + n[2] * off), n, (fu, fv)))
            grid.append(row)
        cell = CELL.get(kind)
        for iv in range(nv):
            for iu in range(nu):
                q = (grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu])
                if any(x is None for x in q):
                    continue
                nrm = tuple(sum(x[1][k] for x in q) for k in range(3))
                uvs = [cell_uv(cell, *x[2]) for x in q] if kind in PATTERNED else None
                self.face([x[0] for x in q], kind, nrm, uvs)

    def wrap_patch(self, end, s, x_start, theta_end, y0, y1, kind, nu=8, nv=4, off=0.0045, inset_u=0.0):
        """Smoothly project a flush patch along the front/rear fascia and continuously around the rounded corner arc."""
        c, v = self.c, self.c.v
        is_front = end == "front"
        sgn_z = -1.0 if is_front else 1.0
        rc = max(v["corner"][0 if is_front else 1], 0.06)
        x_arc = max(0.0, c.hw - rc)
        z_arc = (-c.L * 0.5 + rc) if is_front else (c.L * 0.5 - rc)
        # Convert x_start into continuous arc-coordinate starting point: flat length [0, flat_len] + curve [flat_len, total].
        if x_start <= x_arc:
            flat_start = x_start
            th_start = 0.0
        else:
            flat_start = x_arc
            sin_t = min(max((x_start - x_arc) / rc, 0.0), 0.995)
            th_start = math.asin(sin_t)
        flat_len = max(0.0, x_arc - flat_start)
        th_end = max(th_start + 0.04, theta_end)
        arc_len = rc * (th_end - th_start)
        total_len = max(flat_len + arc_len, 0.02)
        far = c.L
        grid = []
        for iv in range(nv + 1):
            row = []
            fv = iv / nv
            yv = y0 + (y1 - y0) * fv
            for iu in range(nu + 1):
                fu = iu / nu
                # Subtle corner rounding on the outer perimeter without dropping any quads.
                cu, cv = fu - 0.5, fv - 0.5
                du_r = 0.0
                if abs(cu) > 0.42 and abs(cv) > 0.42:
                    du_r = -math.copysign(0.015, cu)
                u_eff = min(max(fu + du_r, 0.0), 1.0)
                dist = inset_u + u_eff * max(total_len - 2.0 * inset_u, 0.01)
                if dist <= flat_len:
                    tx = s * (flat_start + dist)
                    tz = z_arc + sgn_z * rc
                    dx, dz = 0.0, -sgn_z
                else:
                    th = th_start + (dist - flat_len) / rc
                    ct, st = math.cos(th), math.sin(th)
                    tx = s * (x_arc + rc * st)
                    tz = z_arc + sgn_z * rc * ct
                    dx, dz = -s * st, -sgn_z * ct
                orig = (tx - dx * far, yv, tz - dz * far)
                h = self.hit(orig, (dx, 0.0, dz), facing=0.22)
                if h is None:
                    row.append(None)
                    continue
                p, n = h
                row.append(((p[0] + n[0] * off, p[1] + n[1] * off, p[2] + n[2] * off), n, (fu, fv)))
            grid.append(row)
        cell = CELL.get(kind)
        for iv in range(nv):
            for iu in range(nu):
                q = (grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu])
                if any(x is None for x in q):
                    continue
                nrm = tuple(sum(x[1][k] for x in q) for k in range(3))
                uvs = [cell_uv(cell, *x[2]) for x in q] if kind in PATTERNED else None
                self.face([x[0] for x in q], kind, nrm, uvs)

    def ribbon(self, hits, kind=BLACK, width=0.007, off=0.0018):
        """A thin strip along consecutive skin hits (panel gaps, trims)."""
        run = []
        for h in hits + [None]:
            if h is not None:
                run.append(h)
                continue
            for i in range(len(run) - 1):
                (p0, n0), (p1, n1) = run[i], run[i + 1]
                t = Vector(p1) - Vector(p0)
                if t.length < 1e-4 or t.length > 0.3:
                    continue
                pts = []
                for p, n in ((p0, n0), (p1, n1)):
                    s = Vector(n).cross(t).normalized() * (width / 2)
                    q = Vector(p) + Vector(n) * off
                    pts.append((q - s, q + s))
                (a0, b0), (a1, b1) = pts
                self.face([tuple(a0), tuple(b0), tuple(b1), tuple(a1)], kind, tuple(Vector(n0) + Vector(n1)))
            run = []

    def gaps(self):
        c, v = self.c, self.c.v
        b = c.b
        for t in v["doors"]:
            z = c.z(t)
            ys = np.linspace(c.belt(t) - 0.008, b + 0.025, 18)
            for axis in ("right", "left"):
                self.ribbon([self.ray(axis, z, y) for y in ys], kind=LINER, width=0.011, off=0.0022)
        # Crisp satin-black beltline window dew-wipe trim along the side-glass sill and subtle door rub strip.
        s0, s1 = v["side"]
        for axis in ("right", "left"):
            self.ribbon([self.ray(axis, c.z(t), c.belt(t) - 0.014) for t in np.linspace(s0 - 0.01, s1 + 0.01, 18)],
                        kind=BLACK, width=0.022, off=0.0032)
            # Crisp B-pillar and C-pillar vertical window-divider trim strips extending cleanly up the greenhouse.
            for p in (v["bpillar"], *v.get("pillars", ())):
                zp = c.z(p)
                yp0, yp1 = c.belt(p) - 0.012, c.top(p) - 0.055
                if yp1 > yp0 + 0.06:
                    self.ribbon([self.hit((c.L if axis == "right" else -c.L, y, zp), (-1 if axis == "right" else 1, 0, 0),
                                          allow=(PAINT, BLACK, GRAY, LINER, GLASS), facing=0.25)
                                 for y in np.linspace(yp0, yp1, 8)],
                                kind=BLACK, width=0.044, off=0.0042)
            if len(v["doors"]) >= 2:
                d0, d1 = v["doors"][0], v["doors"][-1]
                y_rub = b + (c.belt((d0 + d1) * 0.5) - b) * 0.36
                self.ribbon([self.ray(axis, c.z(t), y_rub) for t in np.linspace(d0 + 0.01, d1 - 0.01, 14)],
                            kind=BLACK, width=0.028, off=0.0038)
            # Wheel-arch fender flare moldings tracing front & rear wheel openings cleanly (stronger on workvan/SUV/pickup).
            flare_w = 0.036 if v.get("van") else (0.026 if (v.get("bed") or v.get("arch_gap", 0.065) > 0.07) else 0.018)
            flare_off = 0.0075 if v.get("van") else 0.0042
            for za in c.axz:
                arch_hits = []
                for ang in np.linspace(math.radians(16), math.radians(164), 15):
                    z_a = za + math.cos(ang) * (c.R + 0.024)
                    y_a = c.r + math.sin(ang) * (c.R + 0.024)
                    if y_a < c.b + 0.02 or y_a > c.belt(c.t_of(z_a)) - 0.03:
                        continue
                    h_a = self.ray(axis, z_a, y_a)
                    if h_a is not None:
                        arch_hits.append(h_a)
                if len(arch_hits) >= 4:
                    self.ribbon(arch_hits, kind=BLACK, width=flare_w, off=flare_off)
            # Cargo van body-side moldings, lower rocker guard, stamped cargo panel ribs, and roof drip rail!
            if v.get("van"):
                y_mld = b + (c.belt(0.60) - b) * 0.44
                self.ribbon([self.ray(axis, c.z(t), y_mld) for t in np.linspace(0.05, 0.96, 26)],
                            kind=BLACK, width=0.068, off=0.0115)
                self.ribbon([self.ray(axis, c.z(t), b + 0.085) for t in np.linspace(0.24, 0.64, 14)],
                            kind=GRAY, width=0.052, off=0.0085)
                # Stamped cargo-van upper belt crease and recessed panel framing ribs (breaks up flat white side panel).
                for y_rib in (c.belt(0.65) - 0.02, c.belt(0.65) + 0.34, c.top(0.65) - 0.14):
                    self.ribbon([self.ray(axis, c.z(t), y_rib) for t in np.linspace(0.36, 0.95, 18)],
                                kind=GRAY, width=0.014, off=0.0040)
                for t_seam in (0.58, 0.78):
                    zs = c.z(t_seam)
                    self.ribbon([self.ray(axis, zs, y) for y in np.linspace(c.belt(t_seam) - 0.01, c.top(t_seam) - 0.12, 10)],
                                kind=LINER, width=0.012, off=0.0032)
                # Roofline drip-rail molding along the full length of the van.
                self.ribbon([self.ray(axis, c.z(t), c.top(t) - 0.055) for t in np.linspace(0.29, 0.98, 20)],
                            kind=BLACK, width=0.020, off=0.0055)
        if "track" in v:
            t0, t1 = v["track"]
            y = c.belt((t0 + t1) / 2) - 0.07
            for axis in ("right", "left"):
                self.ribbon([self.ray(axis, c.z(t), y) for t in np.linspace(t0, t1, 10)], width=0.012)
        g0 = v["glass"][0]
        th = g0 - 0.03
        if not v.get("van"):
            # Hood: across the cowl and forward along both shoulders.
            self.ribbon([self.ray("top", x * c.plan(th) * 0.86, c.z(th)) for x in np.linspace(-1, 1, 14)])
            for s in (1, -1):
                self.ribbon([self.ray("top", s * c.plan(t) * 0.87, c.z(t)) for t in np.linspace(th, 0.02, 10)])
        if "trunk" in v:
            tk = v["trunk"]
            self.ribbon([self.ray("top", x * c.plan(tk) * 0.86, c.z(tk)) for x in np.linspace(-1, 1, 14)], kind=LINER, width=0.009, off=0.0022)
            for s in (1, -1):
                self.ribbon([self.ray("top", s * c.plan(t) * 0.87, c.z(t)) for t in np.linspace(tk, 0.988, 10)], kind=LINER, width=0.009, off=0.0022)
            # Crisp rear trunk-lid drop seam running down the rear fascia on both sides into the bumper deck cutout,
            # plus a subtle beveled decklid trailing crease matching Roger's hero sedan rear deck quality.
            hw_t = c.plan(0.985) * 0.82
            yt_top = c.top(0.992) - 0.015
            yt_bot = c.b + 0.19
            self.ribbon([self.ray("rear", x * hw_t, yt_top) for x in np.linspace(-1, 1, 14)], kind=LINER, width=0.008, off=0.0024)
            for s in (1, -1):
                self.ribbon([self.ray("rear", s * hw_t * 0.84, y) for y in np.linspace(yt_top, yt_bot, 10)], kind=LINER, width=0.009, off=0.0024)
            self.ribbon([self.ray("rear", x * hw_t * 0.84, yt_bot) for x in np.linspace(-1, 1, 12)], kind=LINER, width=0.009, off=0.0024)
        hw1 = c.plan(1.0)
        if v.get("hatch"):
            tr = v["glass"][2] - 0.012
            self.ribbon([self.ray("top", x * c.plan(tr) * 0.8, c.z(tr)) for x in np.linspace(-1, 1, 12)])
            y0, y1 = b + 0.28, c.top(0.99) - 0.06
            for s in (1, -1):
                self.ribbon([self.ray("rear", s * hw1 * 0.82, y) for y in np.linspace(y0, y1, 12)])
            self.ribbon([self.ray("rear", x * hw1 * 0.82, y0) for x in np.linspace(-1, 1, 10)])
        if v.get("bed"):
            for s in (1, -1):
                self.ribbon([self.ray("rear", s * (hw1 - 0.04), y) for y in np.linspace(b + 0.08, c.top(1.0) - 0.03, 10)])
        if v.get("van"):
            self.ribbon([self.ray("rear", 0.0, y) for y in np.linspace(b + 0.12, c.top(1.0) - 0.08, 14)])
        # Door handles near each door's rear gap.
        handles = [t for t in v["doors"][1:3]] if not v.get("bed") else [v["doors"][1]]
        for t in handles:
            y = c.belt(t) - 0.09
            for axis in ("right", "left"):
                self.patch(axis, c.z(t - 0.045), c.z(t - 0.02), y - 0.018, y + 0.018,
                           CHROME if v["bumper"] == "chrome" else BLACK, nu=2, nv=1, off=0.008)

    def lamps(self):
        c, v = self.c, self.c.v
        hwf = c.hw
        yh = c.top(0.015) - 0.09
        hh = 0.13 if v["bumper"] != "chrome" else 0.15
        x0 = hwf * 0.40
        # Split outer flush wrap-around amber corner turn-signal housing cleanly from twin-chamber main headlamp reflector.
        x_turn = hwf * 0.77
        x_div = 0.5 * (x0 + x_turn)
        th_front_wrap = math.radians(74.0)
        for s in (1, -1):
            # Continuous flush matte-black headlamp & corner-signal bucket bezel wrapping smoothly around the front corner.
            self.wrap_patch("front", s, x0 - 0.016, th_front_wrap + math.radians(4.0), yh - hh / 2 - 0.014, yh + hh / 2 + 0.014,
                            LINER, nu=12, nv=3, off=0.0028)
            # Twin-chamber recessed reflector headlamp (high-beam inboard, low-beam outboard), shaded per-chamber in color_object().
            self.wrap_patch("front", s, x0, math.asin(min(max((x_turn - 0.006 - max(0.0, hwf - max(v["corner"][0], 0.06))) / max(v["corner"][0], 0.06), 0.0), 0.92)) if x_turn - 0.006 > max(0.0, hwf - max(v["corner"][0], 0.06)) else 0.04,
                            yh - hh / 2 + 0.004, yh + hh / 2 - 0.004, HEAD, nu=8, nv=4, off=0.0052)
            # Vertical reflector divider rib between high-beam and low-beam bowls + crisp chrome inner bezel accent.
            self.patch("front", s * (x_div - 0.006), s * (x_div + 0.006), yh - hh / 2 + 0.002, yh + hh / 2 - 0.002, CHROME, nu=1, nv=2, off=0.0070)
            # Flush bevel-framed wrap-around amber corner turn-signal lens (inset cleanly inside the dark corner bezel; zero protrusion!).
            self.wrap_patch("front", s, x_turn + 0.006, th_front_wrap, yh - hh / 2 + 0.008, yh + hh / 2 - 0.008,
                            AMBER, nu=7, nv=4, off=0.0050, inset_u=0.004)
            # Crisp dark vertical partition rib separating main headlamp lens from flush amber corner lens.
            self.wrap_patch("front", s, x_turn - 0.008,
                            min(th_front_wrap * 0.4, math.asin(min(max((x_turn + 0.008 - max(0.0, hwf - max(v["corner"][0], 0.06))) / max(v["corner"][0], 0.06), 0.02), 0.92))) if x_turn > max(0.0, hwf - max(v["corner"][0], 0.06)) else 0.01,
                            yh - hh / 2 - 0.004, yh + hh / 2 + 0.004, LINER, nu=1, nv=2, off=0.0068)
            side = "right" if s > 0 else "left"
            self.patch(side, c.z(0.950), c.z(0.976), yh - 0.02, yh + 0.015, TAIL, nu=3, nv=1, off=0.0045)
        # Grille between the headlamps: recessed dark backing + subdivided anti-aliased slat texture + 3D louver bars.
        gx = x0 - 0.024
        gy0, gy1 = yh - hh / 2 + 0.004, yh + hh / 2 - 0.004
        if v.get("van"):
            # Commercial cargo van recessed matte-dark grille surround bezel + deep horizontal louver slats + recessed headlamp buckets.
            self.patch("front", -hwf * 0.86, hwf * 0.86, gy0 - 0.042, gy1 + 0.036, LINER, nu=16, nv=4, off=0.0042)
            # Raised dark perimeter molding framing the full commercial grille & headlamp fascia recess.
            for yb_f in (gy1 + 0.032, gy0 - 0.038):
                self.ribbon([self.ray("front", x, yb_f) for x in np.linspace(-hwf * 0.85, hwf * 0.85, 16)],
                            kind=BLACK, width=0.024, off=0.0155)
            for s_v in (-1, 1):
                for xb_v in (s_v * (gx + 0.016), s_v * (hwf * 0.84)):
                    self.ribbon([self.ray("front", xb_v, y) for y in np.linspace(gy0 - 0.036, gy1 + 0.032, 8)],
                                kind=BLACK, width=0.022, off=0.0145)
                # Dedicated lower amber parking/turn signal strip inset cleanly below each rectangular sealed-beam headlamp.
                self.patch("front", s_v * (x0 + 0.01), s_v * (x_turn + 0.03), gy0 - 0.036, gy0 - 0.004, AMBER, nu=5, nv=2, off=0.0085)
            # Bold recessed grille louver mesh + 4 physical horizontal bars + center vertical bar.
            self.patch("front", -gx, gx, gy0 - 0.022, gy1 + 0.018, GRILLE, nu=12, nv=4, off=0.0080)
            for frac in (0.18, 0.39, 0.61, 0.82):
                yb = (gy0 - 0.020) + (gy1 - gy0 + 0.036) * frac
                self.ribbon([self.ray("front", x, yb) for x in np.linspace(-gx + 0.008, gx - 0.008, 12)],
                            kind=GRAY, width=0.013, off=0.0135)
            self.ribbon([self.ray("front", 0.0, y) for y in np.linspace(gy0 - 0.022, gy1 + 0.018, 8)],
                        kind=BLACK, width=0.022, off=0.0145)
        else:
            # Outer dark recess bezel + anti-aliased recessed grille mesh with high horizontal subdivision so it never clips curved fascia.
            self.patch("front", -gx - 0.012, gx + 0.012, gy0 - 0.010, gy1 + 0.010, LINER, nu=12, nv=3, off=0.0038)
            self.patch("front", -gx, gx, gy0, gy1, GRILLE, nu=12, nv=4, off=0.0078)
            # 3 physical horizontal louver ribs across the recessed grille so depth & shading stay crisp without zebra aliasing.
            bar_kind = CHROME if v.get("chrome_grille") else BLACK
            for frac in (0.28, 0.50, 0.72):
                yb = gy0 + (gy1 - gy0) * frac
                self.ribbon([self.ray("front", x, yb) for x in np.linspace(-gx + 0.012, gx - 0.012, 12)],
                            kind=bar_kind, width=0.009, off=0.0105)
            # Top/bottom subtle perimeter grille trim molding.
            frame_kind = CHROME if v.get("chrome_grille") else GRAY
            self.ribbon([self.ray("front", x, gy1 + 0.006) for x in np.linspace(-gx - 0.010, gx + 0.010, 12)],
                        kind=frame_kind, width=0.013, off=0.0110)
            self.ribbon([self.ray("front", x, gy0 - 0.006) for x in np.linspace(-gx - 0.010, gx + 0.010, 12)],
                        kind=BLACK, width=0.011, off=0.0105)
        hw1 = c.plan(1.0)
        if v["tail"] == "wide":
            yt = c.top(0.99) - 0.115
            th_rear_wrap = math.radians(66.0)
            x_in_tail = c.hw * 0.24
            x_rev_end = c.hw * 0.37
            for s in (1, -1):
                # Continuous beveled matte-black tail-lamp housing wrapping cleanly around the rear corner.
                self.wrap_patch("rear", s, x_in_tail - 0.016, th_rear_wrap + math.radians(4.0), yt - 0.094, yt + 0.094,
                                LINER, nu=12, nv=3, off=0.0032)
                # Lower ruby-red brake/tail optics spanning full width around the rear corner.
                self.wrap_patch("rear", s, x_rev_end + 0.006, th_rear_wrap, yt - 0.078, yt + 0.016,
                                TAIL, nu=9, nv=3, off=0.0060, inset_u=0.003)
                # Upper flush amber turn-signal band wrapping cleanly around the corner above the ruby tail lens.
                self.wrap_patch("rear", s, x_rev_end + 0.006, th_rear_wrap, yt + 0.022, yt + 0.078,
                                AMBER, nu=9, nv=2, off=0.0060, inset_u=0.003)
                # Thin horizontal smoked divider rib separating ruby brake and upper amber turn bands.
                self.wrap_patch("rear", s, x_rev_end, th_rear_wrap + math.radians(2.0), yt + 0.015, yt + 0.023,
                                LINER, nu=8, nv=1, off=0.0068)
                # Inboard frosted white reverse lamp lens framed cleanly inside the housing.
                self.patch("rear", s * (x_in_tail + 0.004), s * (x_rev_end - 0.004), yt - 0.074, yt + 0.072,
                           REVERSE, nu=3, nv=2, off=0.0060)
            # Clean horizontal decklid garnish trim bar linking the rear lamp housings above the license pocket.
            trim_kind = CHROME if v["bumper"] == "chrome" else BLACK
            self.patch("rear", -x_in_tail - 0.012, x_in_tail + 0.012, yt + 0.048, yt + 0.084, trim_kind, nu=8, nv=1, off=0.0065)
            ply = yt - 0.255
        else:
            yt = c.belt(0.99)
            th_rear_wrap = math.radians(52.0)
            x_in_tall = max(c.hw - 0.22, hw1 - 0.16)
            for s in (1, -1):
                self.wrap_patch("rear", s, x_in_tall - 0.016, th_rear_wrap + math.radians(4.0), yt - 0.45, yt + 0.09,
                                LINER, nu=6, nv=6, off=0.0032)
                self.wrap_patch("rear", s, x_in_tall, th_rear_wrap, yt - 0.335, yt - 0.015,
                                TAIL, nu=5, nv=5, off=0.0060, inset_u=0.002)
                self.wrap_patch("rear", s, x_in_tall, th_rear_wrap, yt - 0.008, yt + 0.072,
                                AMBER, nu=5, nv=2, off=0.0060, inset_u=0.002)
                self.wrap_patch("rear", s, x_in_tall, th_rear_wrap, yt - 0.428, yt - 0.342,
                                REVERSE, nu=5, nv=1, off=0.0060, inset_u=0.002)
            ply = v.get("plate_y", c.b + 0.45)
        # Beveled dark recessed license-plate pocket + Michigan rear plate + overhead plate-lamp trim brow.
        self.patch("rear", -0.235, 0.235, ply - 0.112, ply + 0.112, LINER, nu=6, nv=2, off=0.0035)
        self.patch("rear", -0.195, 0.195, ply - 0.096, ply + 0.096, BLACK, nu=4, nv=2, off=0.0055)
        self.patch("rear", -0.1525, 0.1525, ply - 0.076, ply + 0.076, PLATE, nu=3, nv=2, off=0.0095)
        self.patch("rear", -0.205, 0.205, ply + 0.086, ply + 0.118, CHROME if v["bumper"] == "chrome" else GRAY, nu=6, nv=1, off=0.0135)

    # --- separate parts ---
    def sweep(self, pts, nrms, profile, kind):
        """Sweep a closed-front profile [(out, up)] along plan points with their outward normals (glTF)."""
        rings = []
        for p, n in zip(pts, nrms):
            rings.append([(p[0] + n[0] * a, p[1] + bb, p[2] + n[2] * a) for a, bb in profile])
        ca = sum(a for a, _ in profile) / len(profile)
        cb = sum(bb for _, bb in profile) / len(profile)
        for r0, r1, n0 in zip(rings[:-1], rings[1:], nrms):
            for k in range(len(profile) - 1):
                (a0, b0), (a1, b1) = profile[k], profile[k + 1]
                am, bm_ = (a0 + a1) / 2 - ca, (b0 + b1) / 2 - cb
                out = (n0[0] * am, bm_, n0[2] * am)
                self.face([r0[k], r0[k + 1], r1[k + 1], r1[k]], kind, out)
        for r, n in ((rings[0], nrms[0]), (rings[-1], nrms[-1])):
            tang = Vector((n[2], 0.0, -n[0]))
            self.face(r, kind, tuple(tang if (rings[0] is r) else -tang))

    def bumpers(self):
        c, v = self.c, self.c.v
        style = v["bumper"]
        kind = {"body": PAINT, "gray": GRAY, "chrome": CHROME}[style]
        is_van = bool(v.get("van"))
        h = 0.17 if style == "chrome" else (0.145 if is_van else 0.15)
        d = 0.068 if is_van else (0.075 if style == "body" else 0.09)
        prof = [(-0.04, -h / 2), (d * 0.6, -h / 2), (d, -h / 4), (d, h / 4), (d * 0.6, h / 2), (-0.04, h / 2)]
        yb = c.b + (0.06 if style == "chrome" else (0.068 if is_van else 0.10))
        dy_cut = max(c.b - c.r, 0.0)
        dz_cut = math.sqrt(max(c.R * c.R - dy_cut * dy_cut, 1e-4))
        for end, s in ((0.0, -1), (1.0, 1)):
            rad = v["corner"][0 if s < 0 else 1]
            # Keep every bumper's side return strictly clear of the front/rear wheel-arch opening and tire.
            if s < 0:
                arch_clear = 0.060 if is_van else 0.042
                arch_limit = max(c.t_of(c.axz[0] - dz_cut - arch_clear), 0.016)
            else:
                arch_limit = max(1.0 - c.t_of(c.axz[1] + dz_cut + 0.042), 0.016)
            tw = min(rad / c.L + 0.05, 0.12, arch_limit)
            qs = np.linspace(0, 1, 7)
            ts = [end + (-s) * tw * (1 - q) for q in qs]
            pts, nrms = [], []
            side_tuck_max = max(d - (0.018 if is_van else 0.024), 0.0)
            for q, t in zip(qs, ts):
                # Tuck the side return smoothly into the lower fender so the bumper never projects out like a floating bar.
                tuck = side_tuck_max * ((1.0 - float(q)) ** 1.35)
                hw = max(c.plan(t) * 0.99 - tuck, 0.25)
                pts.append((hw, yb, c.z(t)))
            # Across the fascia, following its bulge (rear bumper gets a sculpted center license/step recess).
            hw0 = c.plan(end) * 0.99
            bulge = 0.05 if s < 0 else 0.032
            xs = np.linspace(hw0, -hw0, 15)[1:-1]
            across = []
            for x in xs:
                recess = 0.0
                if s > 0:
                    ax = abs(x)
                    if ax < 0.30:
                        recess = 0.026 * (1.0 - smooth(0.20, 0.30, ax))
                across.append((x, yb, c.z(end) + s * (bulge * (1 - (x / max(hw0, 1e-3)) ** 2) * 0.95 - recess)))
            right = pts
            left = [(-p[0], p[1], p[2]) for p in reversed(pts)]
            path = right + across + left
            for i, p in enumerate(path):
                q0, q1 = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
                tx, tz = q1[0] - q0[0], q1[2] - q0[2]
                ln = math.hypot(tx, tz) or 1.0
                n = (tz / ln, 0.0, -tx / ln)
                # Outward: away from the car's middle.
                if n[0] * p[0] + n[2] * p[2] < 0:
                    n = (-n[0], 0.0, -n[2])
                nrms.append(n)
            self.sweep(path, nrms, prof, kind)
            if style == "chrome":
                rub = [(d - 0.004, -0.022), (d + 0.007, -0.018), (d + 0.007, 0.018), (d - 0.004, 0.022)]
                self.sweep(path[2:-2], nrms[2:-2], rub, BLACK)
            else:
                # Integrated flush satin-black bumper rub strip wrapping smoothly around both front and rear bumpers.
                rub_mid = [(d - 0.003, -0.017), (d + 0.005, -0.014), (d + 0.005, 0.014), (d - 0.003, 0.017)]
                self.sweep(path[2:-2], nrms[2:-2], rub_mid, BLACK)
                if s > 0:
                    # Clean upper trunk-load scuff pad recessed flush along the top rear bumper shelf.
                    step_pad = [(d * 0.12, h / 2 - 0.002), (d * 0.68, h / 2 - 0.002), (d * 0.68, h / 2 + 0.007), (d * 0.12, h / 2 + 0.007)]
                    self.sweep(path[6:-6], nrms[6:-6], step_pad, BLACK)
            if s > 0:
                # Clean passenger-side steel exhaust tailpipe tucked neatly under the rear valance.
                ex_x = hw0 * 0.56
                ex_z = c.z(end)
                self.tag_all(gw.bm_cyl(self.bm, (ex_x, yb - h * 0.64, ex_z - 0.18), (ex_x, yb - h * 0.64, ex_z + 0.055), 0.025, segs=12), GRAY)

    def underbody_and_wheelwells(self):
        """Opaque matte-black inner wheel-well liners, backing bulkheads, chassis belly pan, solid axles,
        differential pumpkin, muffler, and front/rear valance aprons so light never leaks through wheel arches
        or beneath raised van/pickup rear axles."""
        c, v, bm = self.c, self.c.v, self.bm
        r, R, b = c.r, c.R, c.b
        tw = v.get("tire_w", 0.20)
        is_heavy = bool(v.get("bed") or v.get("van") or v.get("arch_gap", 0.06) >= 0.062)

        # 1. Opaque matte-black inner wheelhouse tubs, vertical backing bulkheads, and front/rear mud baffles.
        for za in c.axz:
            hw_a = c.plan(c.t_of(za))
            x_out = hw_a - 0.022
            x_in = min(hw_a - tw - 0.095, c.hw * 0.44)
            y_lo = min(b - 0.04, r * 0.56)
            y_hi = min(r + R + 0.05, c.belt(c.t_of(za)) - 0.03)
            z_span = 2.0 * (R + 0.055)
            for s in (1, -1):
                # Solid vertical inboard wheelhouse backing bulkhead sealing off the entire arch interior.
                self.tag_all(
                    gw.bm_box(bm, (s * (x_in - 0.025), 0.5 * (y_lo + y_hi), za), (0.06, y_hi - y_lo, z_span)),
                    LINER
                )
                # Front & rear wheel-well splash-baffle walls closing both ends of the arch cavity cleanly.
                x_mid = 0.5 * (x_in + x_out - 0.015)
                x_w = max(0.08, (x_out - 0.015) - x_in)
                for dz_s in (-1.0, 1.0):
                    zb = za + dz_s * (R + 0.016)
                    yb_hi = min(r + R * 0.74, y_hi - 0.02)
                    self.tag_all(
                        gw.bm_box(bm, (s * x_mid, 0.5 * (y_lo + yb_hi), zb), (x_w, max(0.08, yb_hi - y_lo), 0.045)),
                        LINER
                    )
                # Curved inner wheelhouse arch liner barrel wrapping tightly over the top of the tire.
                n_arc = 12
                ang0, ang1 = math.radians(10.0), math.radians(170.0)
                r_lin = R - 0.008
                for k in range(n_arc):
                    a0 = ang0 + (ang1 - ang0) * (k / n_arc)
                    a1 = ang0 + (ang1 - ang0) * ((k + 1) / n_arc)
                    z0, y0 = za + math.cos(a0) * r_lin, min(r + math.sin(a0) * r_lin, y_hi - 0.01)
                    z1, y1 = za + math.cos(a1) * r_lin, min(r + math.sin(a1) * r_lin, y_hi - 0.01)
                    am = 0.5 * (a0 + a1)
                    nrm = (0.0, -math.sin(am), -math.cos(am))
                    pts_q = [
                        (s * x_in, y0, z0), (s * (x_out - 0.010), y0, z0),
                        (s * (x_out - 0.010), y1, z1), (s * x_in, y1, z1),
                    ]
                    self.face(pts_q if s > 0 else pts_q[::-1], LINER, nrm)

        # 2. Full-length dark matte chassis belly pan + twin steel frame rails + front chin air dam.
        z_pan0, z_pan1 = c.z(0.055), c.z(0.945)
        pan_h = 0.10 if is_heavy else 0.08
        pan_y = b - pan_h * 0.45
        self.tag_all(
            gw.bm_box(bm, (0.0, pan_y, 0.5 * (z_pan0 + z_pan1)), (c.hw * 1.46, pan_h, z_pan1 - z_pan0)),
            LINER
        )
        # Longitudinal boxed frame rails running front-to-rear between the wheel wells.
        rail_y = b - (0.075 if is_heavy else 0.050)
        for s in (-1, 1):
            self.tag_all(
                gw.bm_box(bm, (s * c.hw * 0.44, rail_y, 0.5 * (c.axz[0] + c.axz[1])),
                          (0.11, 0.11, (c.axz[1] - c.axz[0]) + 0.55)),
                LINER
            )
        # Front lower chin valance / splash air-dam closing the forward under-bumper void.
        z_front = c.z(0.055)
        y_dam_lo = max(0.16, b - (0.11 if is_heavy else 0.075))
        self.tag_all(
            gw.bm_box(bm, (0.0, 0.5 * (y_dam_lo + b + 0.02), z_front), (c.plan(0.06) * 1.62, b + 0.02 - y_dam_lo, 0.22)),
            LINER
        )

        # 3. Solid front & rear axle beams, rear cast-iron differential housing ("pumpkin"), shock perches,
        # fuel tank / under-bed spare tire tub, and exhaust muffler sealing the under-chassis silhouette.
        ax_r = 0.044 if is_heavy else 0.034
        for idx_a, za in enumerate(c.axz):
            x_hub = c.plan(c.t_of(za)) - tw * 0.62 - 0.03
            self.tag_all(gw.bm_cyl(bm, (-x_hub, r, za), (x_hub, r, za), ax_r, segs=10), LINER)
            # Lower spring / strut control arms tying axle ends up into the frame rails.
            for s in (-1, 1):
                self.tag_all(
                    gw.bm_box(bm, (s * (x_hub * 0.72), 0.5 * (r + b), za), (0.09, max(0.06, b - r + 0.06), 0.12)),
                    LINER
                )
            if idx_a == 1:
                # Rear differential housing ("pumpkin") + driveshaft running forward to center tunnel.
                diff_r = 0.115 if is_heavy else 0.082
                self.tag_all(gw.bm_box(bm, (0.0, r, za), (diff_r * 1.75, diff_r * 1.85, diff_r * 1.85), bevel=0.035, segs=1), LINER)
                self.tag_all(gw.bm_cyl(bm, (0.0, r + 0.02, za - 0.08), (0.0, b - 0.02, c.axz[0] + 0.45), 0.036, segs=8), LINER)

        # Rear underbody fuel tank / spare-tire tub & lower rear apron (eliminates bright sky/pavement gaps under vans & pickups).
        z_rear_mid = 0.5 * (c.axz[1] + c.z(0.96))
        z_rear_len = max(0.45, c.z(0.95) - c.axz[1] - 0.08)
        y_rear_lo = max(0.22, r * (0.68 if is_heavy else 0.74))
        self.tag_all(
            gw.bm_box(bm, (0.0, 0.5 * (y_rear_lo + b + 0.02), z_rear_mid),
                      (c.hw * 1.24, max(0.10, b + 0.02 - y_rear_lo), z_rear_len)),
            LINER
        )
        # Cylindrical rear muffler box & exhaust run tucked cleanly on passenger side under the rear overhang.
        muf_x = c.hw * 0.48
        self.tag_all(gw.bm_cyl(bm, (muf_x, y_rear_lo + 0.06, c.axz[1] - 0.45), (muf_x, y_rear_lo + 0.06, c.axz[1] + 0.25), 0.065, segs=10), BLACK)

    def wheels(self):
        c, v = self.c, self.c.v
        r = c.r
        rr = r * 0.62
        tw = v.get("tire_w", 0.20)
        wkind = {"cover": W_COVER, "steel": W_STEEL, "alloy": W_ALLOY}[v["wheel"]]
        tire = [(rr + 0.01, -tw * 0.40), (r * 0.90, -tw * 0.5), (r * 0.98, -tw * 0.44), (r, -tw * 0.30), (r, tw * 0.30),
                (r * 0.98, tw * 0.44), (r * 0.90, tw * 0.5), (rr + 0.012, tw * 0.43), (rr, tw * 0.40)]
        disc = [(rr, tw * 0.40), (rr * 0.93, tw * 0.37), (rr * 0.6, tw * 0.30), (rr * 0.25, tw * 0.35), (0.0, tw * 0.39)]
        # Seat tire center slightly low (-0.008 m) for weighted tire-to-asphalt contact with zero floating air sliver.
        y_wheel = r - 0.008
        for za in c.axz:
            for s in (1, -1):
                x = s * (c.plan(c.t_of(za)) - tw / 2 - 0.03)
                ctr = (x, y_wheel, za)
                cb = Vector(gw.g2b(*ctr))
                fs = gw.bm_lathe(self.bm, ctr, (s, 0, 0), tire, segs=18)
                for f in fs:
                    self.tag(f, TIRE)
                    f.normal_update()
                    if f.normal.dot(f.calc_center_median() - cb) < 0:
                        f.normal_flip()
                fs = gw.bm_lathe(self.bm, ctr, (s, 0, 0), disc, segs=18)
                for f in fs:
                    self.tag(f, wkind)
                    f.normal_update()
                    if f.normal.dot(Vector(gw.g2b(s, 0, 0))) < 0:
                        f.normal_flip()
                    for lp in f.loops:
                        p = lp.vert.co - cb
                        gy, gz = p.z, -p.y
                        lp[self.uv].uv = cell_uv(CELL[wkind], 0.5 + 0.5 * s * gz / rr, 0.5 + 0.5 * gy / rr)
                    f[self.patterned] = 1
                # Opaque matte-black inner wheel barrel / brake-drum backing disc closing the inboard side of every rim.
                in_x0 = x - s * (tw * 0.42)
                in_x1 = x + s * (tw * 0.16)
                self.tag_all(gw.bm_cyl(self.bm, (in_x0, y_wheel, za), (in_x1, y_wheel, za), rr * 0.96, segs=14), LINER)

    def boxes(self):
        c, v = self.c, self.c.v
        bm = self.bm
        g0, g1, g2, g3 = v["glass"]
        # Mirrors welded cleanly into the door beltline / A-pillar sail panel (zero floating stalk gaps!).
        mw, mh = v.get("mirror", (0.17, 0.11))
        tm = g0 + 0.035
        ym = c.belt(tm) + 0.048 + mh / 2
        x_body = c.plan(tm) * 0.945
        x_in = c.plan(tm) * min(0.80, c.roof(tm) * 0.94)
        for s in (1, -1):
            xm = s * (x_body + 0.025 + mw / 2)
            fs = gw.bm_box(bm, (xm, ym, c.z(tm)), (mw, mh, 0.075), bevel=0.018, segs=2)
            self.tag_all(fs, BLACK)
            zr = c.z(tm) + 0.0385
            self.face([(xm - mw * 0.42, ym - mh * 0.4, zr), (xm + mw * 0.42, ym - mh * 0.4, zr),
                       (xm + mw * 0.42, ym + mh * 0.4, zr), (xm - mw * 0.42, ym + mh * 0.4, zr)], MIRROR, (0, 0, 1))
            # Continuous horizontal mounting arm spanning from inside the A-pillar sail panel directly into the mirror housing.
            x_stalk_out = abs(xm) - mw * 0.25
            stalk_cx = 0.5 * (x_in + x_stalk_out)
            stalk_w = max(0.08, x_stalk_out - x_in)
            fs = gw.bm_box(bm, (s * stalk_cx, ym - mh * 0.24, c.z(tm)), (stalk_w, 0.034, 0.056), bevel=0.005, segs=1)
            self.tag_all(fs, BLACK)
            # Molded black triangular A-pillar sail mount seating the stalk flush down onto the door beltline.
            y_sail_bot = c.belt(tm) - 0.025
            y_sail_top = ym - mh * 0.08
            fs = gw.bm_box(bm, (s * (0.5 * (x_in + x_body)), 0.5 * (y_sail_bot + y_sail_top), c.z(tm)),
                           (max(0.07, x_body - x_in + 0.02), max(0.06, y_sail_top - y_sail_bot), 0.082), bevel=0.006, segs=1)
            self.tag_all(fs, BLACK)
        # Matte-black wiper cowl valance sealing the hood-to-windshield trough cleanly (eliminates grazing cowl light leaks).
        cw_w = c.plan(g0) * 0.88
        cw_y_f = c.top(max(0.0, g0 - 0.022)) + 0.030
        cw_y_r = c.top(g0) + 0.012
        cw_z0, cw_z1 = c.z(max(0.0, g0 - 0.022)), c.z(min(1.0, g0 + 0.016))
        cw_pts = [
            (-cw_w, cw_y_f, cw_z0), (cw_w, cw_y_f, cw_z0),
            (cw_w * 0.95, cw_y_r, cw_z1), (-cw_w * 0.95, cw_y_r, cw_z1),
        ]
        self.face(cw_pts, LINER, (0.0, 1.0, -0.25))
        # Wipers parked flush against the matte wiper cowl trough.
        yc = cw_y_r + 0.008
        for x in (-0.28, 0.22):
            fs = gw.bm_box(bm, (x * c.hw, yc, (cw_z0 + cw_z1) * 0.5 + 0.012), (0.48 * c.hw, 0.010, 0.014))
            self.tag_all(fs, LINER)
        if v.get("rails"):
            for s in (1, -1):
                pts = [(s * c.plan(t) * c.roof(t) * 0.78, c.top(t) + 0.035, c.z(t)) for t in np.linspace(g1 + 0.03, g2 - 0.02, 8)]
                self.tag_all(gw.bm_tube(bm, pts, 0.013, segs=6), BLACK)
                for p in (pts[0], pts[-1]):
                    self.tag_all(gw.bm_box(bm, (p[0], p[1] - 0.02, p[2]), (0.03, 0.04, 0.06)), BLACK)
        if v.get("antenna"):
            t = 0.12
            p = (c.plan(t) * 0.8, c.top(t) + 0.02, c.z(t))
            self.tag_all(gw.bm_cyl(bm, p, (p[0], p[1] + 0.62, p[2] + 0.05), 0.003, segs=4, cap=False), CHROME)
        if v.get("bed"):
            bz0, bz1 = c.z(g3) + 0.03, c.z(1.0) - 0.04
            floor, rail = c.b + 0.36, c.belt(0.8)
            iw = c.hw * 0.955 - 0.05
            for ctr, size in (((0.0, floor, (bz0 + bz1) / 2), (2 * iw, 0.03, bz1 - bz0)),
                              ((iw, (floor + rail) / 2, (bz0 + bz1) / 2), (0.03, rail - floor, bz1 - bz0)),
                              ((-iw, (floor + rail) / 2, (bz0 + bz1) / 2), (0.03, rail - floor, bz1 - bz0)),
                              ((0.0, (floor + rail) / 2, bz0), (2 * iw, rail - floor, 0.03)),
                              ((0.0, (floor + rail) / 2, bz1), (2 * iw, rail - floor, 0.03))):
                self.tag_all(gw.bm_box(bm, ctr, size), BED)
            # Wheelhouse humps in the bed.
            za = c.axz[1]
            for s in (1, -1):
                self.tag_all(gw.bm_box(bm, (s * (iw - 0.13), floor + 0.13, za), (0.26, 0.26, 2 * c.R * 0.9), bevel=0.06, segs=2), BED)

    def cabin(self):
        """Opaque sculpted dark interior cabin silhouette behind the tinted glass: cabin tub floor, dashboard cowl,
        steering wheel, rearview mirror, front/rear seatbacks + headrests, and interior structural pillars so
        commuter cars read with real three-dimensional glass depth (zero flat gray/beige opaque window slabs!)."""
        c, v, bm = self.c, self.c.v, self.bm
        g0, g1, g2, g3 = v["glass"]
        s0, s1 = v["side"]
        t_front = max(g0 + 0.015, 0.05)
        t_rear = min(max(g3 - 0.015, s1 + 0.01), 0.96)
        z_f, z_r = c.z(t_front), c.z(t_rear)
        zm = 0.5 * (z_f + z_r)
        clen = max(z_r - z_f, 0.55)
        yb = c.belt(0.5 * (t_front + t_rear))
        yt = c.top(0.5 * (g1 + max(g2, g1 + 0.05)))
        cab_w = c.hw * 1.44
        # 1. Dark opaque interior tub floor & lower side trim blocking any sky/asphalt see-through below the beltline.
        self.tag_all(gw.bm_box(bm, (0.0, yb - 0.24, zm), (cab_w, 0.06, clen + 0.14)), LINER)
        for s in (-1, 1):
            self.tag_all(gw.bm_box(bm, (s * cab_w * 0.48, yb - 0.06, zm), (0.06, 0.36, clen + 0.08)), LINER)
        # Inner dark roof headliner slab tucked strictly below the exterior roof skin.
        t_h0, t_h1 = min(g1 + 0.02, t_rear - 0.05), max(g2 - 0.02, g1 + 0.04)
        if t_h1 > t_h0 + 0.04:
            self.tag_all(gw.bm_box(bm, (0.0, yt - 0.045, 0.5 * (c.z(t_h0) + c.z(t_h1))),
                                   (cab_w * 0.78, 0.025, c.z(t_h1) - c.z(t_h0))), LINER)
        # 2. Dashboard cowl behind windshield base + steering wheel on driver side (-x) + rearview mirror.
        z_dash = c.z(g0 + (g1 - g0) * 0.45)
        y_dash = c.belt(g0 + 0.03) + 0.04
        self.tag_all(gw.bm_box(bm, (0.0, y_dash - 0.06, z_dash), (cab_w * 0.92, 0.22, 0.34), bevel=0.02, segs=1), BLACK)
        # Steering wheel rim tilted toward driver seat (clearly silhouetted through the dark tinted windshield).
        sw_x = -c.hw * 0.34
        self.tag_all(gw.bm_lathe(bm, (sw_x, y_dash + 0.09, z_dash + 0.18), (0.0, 0.36, 0.93), [
            (0.13, -0.015), (0.16, -0.015), (0.16, 0.015), (0.13, 0.015), (0.13, -0.015)
        ], segs=16), GRAY)
        # Rearview mirror mounted under windshield header.
        self.tag_all(gw.bm_box(bm, (0.0, c.top(g1) - 0.11, c.z(g1) + 0.05), (0.21, 0.055, 0.035), bevel=0.008, segs=1), BLACK)
        # 3. Sculpted front bucket seatbacks + distinct raised headrests (subtle mid-dark gray so they read through tint!).
        t_seat1 = min(v["bpillar"] - 0.025, t_rear - 0.06)
        z_seat1 = c.z(t_seat1)
        y_seat_top = min(yb + (0.36 if v.get("van") else 0.23), yt - 0.21)
        for s in (-1, 1):
            sx = s * c.hw * 0.34
            self.tag_all(gw.bm_box(bm, (sx, y_seat_top - 0.16, z_seat1), (0.44, 0.42 if v.get("van") else 0.38, 0.12), bevel=0.025, segs=1), BLACK)
            # Twin headrest posts + sculpted headrest cushion clearly visible in profile & rear 3/4 view!
            for dx_p in (-0.065, 0.065):
                self.tag_all(gw.bm_cyl(bm, (sx + dx_p, y_seat_top + 0.01, z_seat1), (sx + dx_p, y_seat_top + 0.07, z_seat1), 0.009, segs=6), GRAY)
            self.tag_all(gw.bm_box(bm, (sx, y_seat_top + 0.115, z_seat1 + 0.01), (0.23, 0.14, 0.095), bevel=0.022, segs=1), GRAY)
        # 4. Rear bench seatback + twin headrests (sedans/SUVs/minivans) or steel bulkhead screen (workvan) or cab back (pickup).
        if v.get("van"):
            # Van upper cab sun visors, instrument binnacle & full-height dark bulkhead divider behind seats.
            for s in (-1, 1):
                self.tag_all(gw.bm_box(bm, (s * cab_w * 0.26, yt - 0.09, c.z(g1) + 0.05), (cab_w * 0.38, 0.095, 0.032), bevel=0.008, segs=1), LINER)
            self.tag_all(gw.bm_box(bm, (sw_x, y_dash + 0.06, z_dash - 0.03), (0.46, 0.14, 0.24), bevel=0.02, segs=1), LINER)
            z_bulk = c.z(v["bpillar"] + 0.025)
            self.tag_all(gw.bm_box(bm, (0.0, 0.5 * (yb + yt) - 0.02, z_bulk), (cab_w * 0.94, yt - yb + 0.22, 0.06)), LINER)
        elif v.get("bed"):
            z_bk = c.z(g3 - 0.025)
            self.tag_all(gw.bm_box(bm, (0.0, yb - 0.02, z_bk), (cab_w * 0.88, 0.26, 0.06)), LINER)
        else:
            t_seat2 = min(max(v["bpillar"] + 0.15, g2 - 0.02), t_rear - 0.04)
            z_seat2 = c.z(t_seat2)
            y_rtop = min(c.belt(t_seat2) + 0.20, c.top(t_seat2) - 0.22)
            self.tag_all(gw.bm_box(bm, (0.0, y_rtop - 0.14, z_seat2), (cab_w * 0.84, 0.34, 0.13), bevel=0.025, segs=1), BLACK)
            for s in (-1, 1):
                self.tag_all(gw.bm_box(bm, (s * c.hw * 0.34, y_rtop + 0.085, z_seat2 + 0.01), (0.22, 0.115, 0.085), bevel=0.02, segs=1), GRAY)
            # Rear parcel shelf sealing rear backlight base.
            if t_rear > t_seat2 + 0.03:
                self.tag_all(gw.bm_box(bm, (0.0, c.belt(t_rear) - 0.03, 0.5 * (z_seat2 + z_r)),
                                       (cab_w * 0.84, 0.05, max(z_r - z_seat2, 0.10))), LINER)
            # SUVs & minivans carry factory dark privacy rear cargo glazing: add an opaque dark interior rear shade bulkhead
            # tucked cleanly behind the rear bench so bright backgrounds never blow straight through the rear hatch window!
            if v.get("hatch"):
                z_priv = c.z(min(g3 - 0.035, 0.94))
                y_p0 = c.belt(min(g3 - 0.035, 0.94)) - 0.06
                y_p1 = c.top(min(g2, 0.94)) - 0.06
                self.tag_all(gw.bm_box(bm, (0.0, 0.5 * (y_p0 + y_p1), z_priv),
                                       (cab_w * 0.84, max(0.28, y_p1 - y_p0), 0.045)), LINER)
        # 5. Interior structural B-pillar & C-pillar columns inside the glass greenhouse for crisp parallax depth.
        for tp in (v["bpillar"], *v.get("pillars", ())):
            zp = c.z(tp)
            yp0, yp1 = c.belt(tp) - 0.04, c.top(tp) - 0.05
            if yp1 > yp0 + 0.10:
                for s in (-1, 1):
                    xb = s * c.plan(tp) * 0.86
                    xt = s * c.plan(tp) * c.roof(tp) * 0.88
                    self.tag_all(gw.bm_cyl(bm, (xb, yp0, zp), (xt, yp1, zp), 0.032, segs=8), BLACK)

    def finish_uvs(self):
        for f in self.bm.faces:
            if f[self.patterned]:
                continue
            k = f[self.kind]
            q = cell_uv(CELL.get(k, 0), 0.5, 0.5)
            for lp in f.loops:
                lp[self.uv].uv = q


def paint_colors(c, p, n):
    """Paint grime (rgb multiplier) and rust (alpha, moved to UV x on export) for glTF positions p and normals n."""
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    nz = 0.5 + 0.25 * (np.sin(7.1 * x + 3.3 * z) * np.sin(5.3 * y + 2.1 * z + 1.7)
                       + np.sin(13.7 * z + 1.3) * np.sin(11.1 * y + 4.4 * x))
    h = np.clip((y - c.b) / 0.45, 0.0, 1.0)
    g = 1.0 - 0.32 * (1.0 - h) ** 1.6
    rust = np.where((np.abs(x) > 0.75 * c.hw) & (y < c.b + 0.16), 1.0 - (y - c.b) / 0.16, 0.0)
    for za in c.axz:
        d = np.hypot(y - c.r, z - za)
        behind = (z > za) & (y < c.r + c.R)
        g *= 1.0 - 0.2 * np.exp(-((d - c.R) / 0.2) ** 2) * behind
        lip = np.abs(d - c.R)
        rust = np.maximum(rust, np.where((y > c.r - 0.08) & (lip < 0.1), 1.0 - lip / 0.1, 0.0))
    # Upward panels: a little lighter grime but the same paint.
    g *= 0.93 + 0.07 * nz
    rust = np.clip((rust * (0.45 + nz) - 0.5) * 2.4, 0.0, 1.0) * c.v["rust"]
    rgba = np.stack([g, g, g, rust], axis=1)
    return np.clip(rgba, 0.0, 1.0)


def color_object(obj, car):
    me = obj.data
    kinds = np.zeros(len(me.polygons), np.int32)
    me.attributes["kind"].data.foreach_get("value", kinds)
    nl = len(me.loops)
    lv = np.empty(nl, np.int32)
    me.loops.foreach_get("vertex_index", lv)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    pg = np.stack([co[:, 0], co[:, 2], -co[:, 1]], axis=1)
    loop_poly = np.empty(nl, np.int32)
    starts = np.empty(len(me.polygons), np.int32)
    totals = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_start", starts)
    me.polygons.foreach_get("loop_total", totals)
    for i, (s, t) in enumerate(zip(starts, totals)):
        loop_poly[s:s + t] = i
    pn = np.empty(len(me.polygons) * 3, np.float32)
    me.polygons.foreach_get("normal", pn)
    pn = pn.reshape(-1, 3)
    lk = kinds[loop_poly]
    rgba = np.ones((nl, 4), np.float32)
    for k, rgb in KIND_RGB.items():
        rgba[lk == k, :3] = rgb
    glass_m = lk == GLASS
    if glass_m.any():
        gy = pg[lv[glass_m], 1]
        y_lo, y_hi = float(gy.min()), max(float(gy.max()), float(gy.min()) + 0.05)
        # Subtle solar-tint vertical gradient: darker factory shade band near roof, slightly lighter toward beltline,
        # capped safely under 0.07 linear so windows never cross the 0.15 runtime headlamp glow threshold.
        t_up = np.clip((gy - y_lo) / (y_hi - y_lo), 0.0, 1.0)
        shade = (1.28 - 0.56 * t_up)[:, None]
        rgba[glass_m, :3] = np.clip(rgba[glass_m, :3] * shade, 0.008, 0.068)
    head_m = lk == HEAD
    if head_m.any():
        # Recessed multi-chamber optical reflector shading: dark smoked bezel rim (< 0.15 so it stays dark glass even
        # when traffic headlamps are illuminated) framing twin warm-halogen parabolic reflector bowls per headlamp.
        hp = pg[lv[head_m]]
        hwf = car.hw
        x0, x_turn = hwf * 0.42, hwf * 0.80 - 0.008
        yh = car.top(0.015) - 0.09
        hh = (0.13 if car.v["bumper"] != "chrome" else 0.15) - 0.008
        ax = np.abs(hp[:, 0])
        u = np.clip((ax - x0) / max(x_turn - x0, 0.05), 0.0, 1.0)
        v_coord = np.clip((hp[:, 1] - (yh - hh * 0.5)) / max(hh, 0.05), 0.0, 1.0)
        # Twin circular parabolic bowl centers: inboard high-beam (u=0.24) and outboard low-beam (u=0.76).
        r_hi = np.hypot((u - 0.24) / 0.22, (v_coord - 0.50) / 0.42)
        r_lo = np.hypot((u - 0.76) / 0.22, (v_coord - 0.50) / 0.42)
        r_bowl = np.minimum(r_hi, r_lo)
        # Outer dark smoked rim & inter-chamber valley stay below 0.14; unlit silvered reflector cores sit at neutral
        # 0.22 (clearly OFF on parked cars in daylight, yet above the 0.15 runtime threshold for lit moving traffic!).
        core = np.exp(-(r_bowl / 0.52) ** 2)
        flute = 0.90 + 0.10 * np.cos(u * math.pi * 16.0)
        rim_col = np.array([0.055, 0.060, 0.068], np.float32)
        halo_col = np.array([0.215, 0.220, 0.225], np.float32)
        rgba[head_m, :3] = (rim_col * (1.0 - core[:, None]) + halo_col * core[:, None]) * flute[:, None]
    amber_m = lk == AMBER
    if amber_m.any():
        ap = pg[lv[amber_m]]
        amber_idx = np.flatnonzero(amber_m)
        front_a = ap[:, 2] < 0.0
        if front_a.any():
            yh = car.top(0.015) - 0.09
            hh = car.v["bumper"] != "chrome" and 0.13 or 0.15
            vy = np.abs(ap[front_a, 1] - yh) / max(hh * 0.45, 0.035)
            # Deep smoked unlit amber polycarbonate lens (strictly > 0.15 for lit traffic shader, calm dark unlit on parked cars!).
            flute_a = 0.86 + 0.14 * np.cos(ap[front_a, 0] * 140.0 + ap[front_a, 2] * 140.0)
            glow = np.clip(1.0 - 0.38 * (vy ** 2), 0.55, 1.0) * flute_a
            rgba[amber_idx[front_a], :3] = np.array([0.178, 0.048, 0.004], np.float32) * glow[:, None]
        rear_a = ~front_a
        if rear_a.any():
            flute_ra = 0.85 + 0.15 * np.cos(ap[rear_a, 1] * 160.0)
            rgba[amber_idx[rear_a], :3] = np.array([0.185, 0.052, 0.004], np.float32) * flute_ra[:, None]
    tail_m = lk == TAIL
    if tail_m.any():
        tp = pg[lv[tail_m]]
        flute_t = 0.82 + 0.18 * np.cos(tp[:, 1] * 170.0)
        rgba[tail_m, :3] = np.array([0.20, 0.010, 0.007], np.float32) * flute_t[:, None]
    glass_m = lk == GLASS
    if glass_m.any():
        # Deep dark-tinted automotive safety glass gradient (rich smoked charcoal-blue, never washed-out gray/beige).
        gp = pg[lv[glass_m]]
        g_up = np.clip((gp[:, 1] - 0.85) / 0.55, 0.0, 1.0)
        base_g = np.array([0.008, 0.014, 0.020], np.float32)
        top_g = np.array([0.016, 0.026, 0.036], np.float32)
        rgba[glass_m, :3] = base_g[None, :] * (1.0 - g_up[:, None]) + top_g[None, :] * g_up[:, None]
    paint = lk == PAINT
    if paint.any():
        nrm = pn[loop_poly[paint]]
        rgba[paint] = paint_colors(car, pg[lv[paint]], np.stack([nrm[:, 0], nrm[:, 2], -nrm[:, 1]], axis=1))
    # The exporter writes COLOR_0 without alpha, so rust rides in the paint's (otherwise unused) UV x.
    uv = np.empty(nl * 2, np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    uv[paint, 0] = rgba[paint, 3]
    uv[paint, 1] = 0.0
    me.uv_layers.active.data.foreach_set("uv", uv.ravel())
    rgba[:, 3] = 1.0
    attr = me.color_attributes.get("Col") or me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    attr.data.foreach_set("color", rgba.ravel())
    me.color_attributes.active_color = attr
    me.color_attributes.render_color_index = list(me.color_attributes).index(attr)
    for name in ("kind", "patterned", "keep_winding"):
        a = me.attributes.get(name)
        if a is not None:
            me.attributes.remove(a)


def build_car(key, v, mats):
    car = Car(key, v)
    name = "pc_" + key
    root = gw.empty(name)
    root["length"] = v["L"]
    root["width"] = v["W"]
    b = Builder(car)
    b.skin()
    panel_idx = {f.index for f in b.panel_faces}
    b.gaps()
    b.lamps()
    b.bumpers()
    b.underbody_and_wheelwells()
    b.wheels()
    b.boxes()
    b.cabin()
    b.finish_uvs()
    bm = b.bm
    bm.faces.ensure_lookup_table()
    pbm = bm.copy()
    pbm.faces.ensure_lookup_table()
    bmesh.ops.delete(pbm, geom=[f for f in pbm.faces if f.index not in panel_idx], context="FACES")
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in sorted(panel_idx)], context="FACES")
    order = [mats["paint"], mats["glass"], mats["parts"], mats["window"]]
    body = gw.obj_from_bm(f"{name}_body", bm, order, parent=root, smooth_angle=38, recalc=False)
    panel = gw.obj_from_bm(f"{name}_panel", pbm, order, parent=root, smooth_angle=38, recalc=False)
    for o in (body, panel):
        color_object(o, car)
    # Drop unused material slots from the panel so it exports as one paint primitive.
    while len(panel.data.materials) > 1:
        panel.data.materials.pop()
    return sum(len(p.vertices) - 2 for o in (body, panel) for p in o.data.polygons)


def main():
    gw.reset_scene()
    col, orm = atlas_images()
    mats = {
        "paint": gw.pbr_material("pc_paint", base=(1.0, 1.0, 1.0), roughness=0.45, metallic=0.0, vertex_color=True, coat=0.25),
        "glass": gw.pbr_material("pc_glass", base=(1.0, 1.0, 1.0), roughness=0.04, metallic=0.12, ior=1.52, coat=0.85, vertex_color=True),
        "parts": gw.pbr_material("pc_parts", color=col, orm=orm, vertex_color=True),
        "window": gw.pbr_material("pc_window_glass", base=(1.0, 1.0, 1.0), roughness=0.055, metallic=0.06, ior=1.52, coat=0.65,
                                  alpha=True, vertex_color=True),
    }
    total = 0
    for k, v in VARIANTS.items():
        tris = build_car(k, v, mats)
        total += tris
        print(f"[cars] pc_{k}: {tris} triangles")
    print(f"[cars] total {total}")
    if os.environ.get("EPIPHANY_NO_EXPORT") != "1":
        gw.export_glb(OUT_GLB)


if __name__ == "__main__":
    main()
