#!/usr/bin/env python3
"""
Epiphany prologue: the drive home (Blender 5.2). The two-lane road in front of Halvorsen Stamping continues east
from where plant_lot.glb ends (x = 180) to a signalized crossroad at x = 560, past a tool and die shop, a few
houses and tree lines, to a gas station on the far corner. The drive ends at the red light.

Run:   blender --background --python tools/blender/plant_road.py
Writes assets/plant_road.glb and assets/plant_road.json.

Same plant frame as plant_lot.glb: +x east, +z south; the road runs along x between z = 50 and 57.5 (eastbound lane
on the south side, centered on z = 55.6). The runtime loads it with the morning lot, so the drive is one scene.
"""
import json
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gw_common as gw  # noqa: E402
import plant_common as pc  # noqa: E402
import plant_lot as pl  # noqa: E402

OUT_GLB = os.path.join(gw.REPO_ROOT, "assets", "plant_road.glb")
OUT_JSON = os.path.join(gw.REPO_ROOT, "assets", "plant_road.json")

X0, X1 = 180.0, 660.0           # this GLB's stretch of the road
RZ0, RZ1, RC = 50.0, 57.5, 53.65  # road edges and center line (as in the lot)
LANE_E = 55.6                   # eastbound lane center
CROSS_X = 560.0                 # cross road centerline (runs north-south along z)
CW = 3.75                       # half its width
STOP_X = CROSS_X - CW - 2.4     # eastbound stop line
RNG = np.random.default_rng(945)


def quad_xz(bm, xa, xb, za, zb, y, uv=1 / 2.6):
    pc.bm_quad(bm, (xa, y, zb), (xb, y, zb), (xb, y, za), (xa, y, za), uv_scale=uv)


def box(bm, x0, x1, y0, y1, z0, z1):
    gw.bm_box(bm, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), uv_scale=1.0)


def build_ground(m, root):
    def road(bm):
        quad_xz(bm, X0, X1, RZ0, RZ1, -0.01)
        quad_xz(bm, CROSS_X - CW, CROSS_X + CW, -160.0, RZ0, -0.01)
        quad_xz(bm, CROSS_X - CW, CROSS_X + CW, RZ1, 260.0, -0.01)

    r = pc.bm_obj("plant_road_asphalt", road, [m["asphalt"]], parent=root, smooth_angle=None)
    pc.tint(r, (0.7, 0.7, 0.7))

    # Gravel shoulders, then grass out to the tree lines.
    def shoulders(bm):
        for (za, zb) in ((RZ0 - 1.4, RZ0), (RZ1, RZ1 + 1.4)):
            for (xa, xb) in ((X0, CROSS_X - CW), (CROSS_X + CW, X1)):
                quad_xz(bm, xa, xb, za, zb, -0.015, uv=1 / 2.0)
        for (xa, xb) in ((CROSS_X - CW - 1.4, CROSS_X - CW), (CROSS_X + CW, CROSS_X + CW + 1.4)):
            for (za, zb) in ((-160.0, RZ0 - 1.4), (RZ1 + 1.4, 260.0)):
                quad_xz(bm, xa, xb, za, zb, -0.015, uv=1 / 2.0)

    s = pc.bm_obj("plant_road_shoulders", shoulders, [m["concrete"]], parent=root, smooth_angle=None)
    pc.tint(s, (0.5, 0.47, 0.42))

    def grass(bm):
        prof = [(0.0, -0.03), (1.2, -0.3), (2.4, -0.55), (3.6, -0.32), (5.4, -0.06), (7.0, -0.03)]
        for (xa, xb) in ((X0, CROSS_X - CW - 1.4), (CROSS_X + CW + 1.4, X1 + 40.0)):
            for (edge, sgn, far) in ((RZ1 + 1.4, 1, 260.0), (RZ0 - 1.4, -1, -160.0)):
                pts = [(edge + sgn * d, y) for (d, y) in prof] + [(far, -0.03)]
                for (z0, y0), (z1, y1) in zip(pts[:-1], pts[1:]):
                    q = [(xa, y0, z0), (xb, y0, z0), (xb, y1, z1), (xa, y1, z1)]
                    pc.bm_quad(bm, *(q if sgn > 0 else q[::-1]), uv_scale=1 / 3.0)

    g = pc.bm_obj("plant_road_grass", grass, [m["grass"]], parent=root, smooth_angle=None)
    pc.tint(g, (0.55, 0.55, 0.5), grime=lambda q: 0.75 + 0.25 * np.sin(q[:, 0] * 0.11) * np.sin(q[:, 2] * 0.17))

    # Lines: dashed yellow center, white edge lines, the stop lines at the crossroad.
    def yellow(bm):
        x = X0
        while x < CROSS_X - CW - 6.0:
            pc.bm_strip_on_ground(bm, (x, RC), (x + 3.0, RC), 0.1, 0.0, uv_len=0.9)
            x += 9.0
        for (za, zb) in ((-160.0, RZ0 - 8.0), (RZ1 + 8.0, 260.0)):
            z = za
            while z < zb - 3.0:
                pc.bm_strip_on_ground(bm, (CROSS_X, z), (CROSS_X, z + 3.0), 0.1, 0.0, uv_len=0.9)
                z += 9.0
        # Double yellow on the approach.
        for dz in (-0.1, 0.1):
            pc.bm_strip_on_ground(bm, (CROSS_X - CW - 60.0, RC + dz), (STOP_X, RC + dz), 0.1, 0.001, uv_len=0.9)

    yl = pc.bm_obj("plant_road_lines_yellow", yellow, [m["line"]], parent=root, smooth_angle=None)
    pc.tint(yl, pl.C["line"])

    def white(bm):
        for z in (RZ0 + 0.25, RZ1 - 0.25):
            for (xa, xb) in ((X0, CROSS_X - CW - 1.0), (CROSS_X + CW + 1.0, X1)):
                pc.bm_strip_on_ground(bm, (xa, z), (xb, z), 0.1, 0.0, uv_len=0.9)
        pc.bm_strip_on_ground(bm, (STOP_X, RC + 0.2), (STOP_X, RZ1 - 0.1), 0.5, 0.002, uv_len=0.9)
        pc.bm_strip_on_ground(bm, (CROSS_X + CW + 2.4, RZ0 + 0.1), (CROSS_X + CW + 2.4, RC - 0.2), 0.5, 0.002, uv_len=0.9)

    wl = pc.bm_obj("plant_road_lines_white", white, [m["line"]], parent=root, smooth_angle=None)
    pc.tint(wl, pl.C["white"])
    pc.marker("plant_road_stop_line", (STOP_X, 0.0, LANE_E), -90.0, parent=root, extras={"note": "eastbound stop line; the car's front stops here"})


def build_signal(m, root):
    """Mast arm on the far right (southeast) corner over the eastbound lane, the head facing the driver (-x)."""
    px, pz = CROSS_X + CW + 3.0, RZ1 + 3.2
    hx, hy, hz = px - 0.15, 5.9, LANE_E

    def pole(bm):
        gw.bm_cyl(bm, (px, 0.0, pz), (px, 7.2, pz), 0.17, segs=14, radius2=0.12)
        gw.bm_cyl(bm, (px, 0.0, pz), (px, 0.5, pz), 0.3, segs=14)
        gw.bm_cyl(bm, (px, 6.8, pz), (px, 6.9, hz - 1.6), 0.08, segs=10, radius2=0.05)
        gw.bm_cyl(bm, (px, 6.6, pz), (px, 6.75, pz - 2.4), 0.03, segs=6)
        gw.bm_cyl(bm, (hx + 0.15, 6.86, hz), (hx + 0.15, hy + 0.55, hz), 0.025, segs=6)
        # A pedestrian push-button box and a street-name blade.
        box(bm, px - 0.22, px - 0.16, 1.05, 1.3, pz - 0.08, pz + 0.08)

    p = pc.bm_obj("plant_road_signal_pole", pole, [m["paint"]], parent=root, smooth_angle=40)
    pc.tint(p, pc.hexc("#7d8284"))

    def blade(bm):
        box(bm, px - 0.02, px + 0.02, 6.25, 6.5, pz - 2.3, pz - 0.9)

    b = pc.bm_obj("plant_road_street_blade", blade, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(b, pc.hexc("#1f6b3a"))
    t = pc.text_object("plant_road_street_blade_text", "HOLLOWAY RD", 0.17, m["paint"], (px - 0.025, 6.33, pz - 1.6), (0, 0, 1), (0, 1, 0),
                       depth=0.002, parent=root, max_width=1.3)
    pc.tint(t, pl.C["white"])

    head = gw.empty("plant_road_signal", (hx, hy, hz), root)

    def housing(bm):
        box(bm, hx - 0.15, hx + 0.15, hy - 0.55, hy + 0.55, hz - 0.18, hz + 0.18)
        box(bm, hx - 0.03, hx - 0.01, hy - 0.75, hy + 0.75, hz - 0.36, hz + 0.36)     # backplate
        for k in range(3):
            y = hy + 0.36 - k * 0.36
            gw.bm_cyl(bm, (hx - 0.15, y + 0.02, hz), (hx - 0.4, y + 0.09, hz), 0.16, segs=16, cap=False)   # visor

    hs = pc.bm_obj("plant_road_signal_housing", housing, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(hs, pc.hexc("#20221f"))
    for k, name in enumerate(("red", "yellow", "green")):
        y = hy + 0.36 - k * 0.36

        def lens(bm, y=y):
            gw.bm_cyl(bm, (hx - 0.16, y, hz), (hx - 0.17, y, hz), 0.15, segs=20)

        o = pc.bm_obj(f"plant_road_signal_{name}", lens, [m["signal_" + name]], parent=root, smooth_angle=None)
        bpy.context.view_layer.update()
        o.parent = head
        o.matrix_parent_inverse = head.matrix_world.inverted()

    # The head for the westbound approach and the cross road's heads, from behind and the side (dressing).
    def other_heads(bm):
        for (x, y, z, ax) in ((CROSS_X - CW - 3.0, 5.9, RC - 1.9, "x"), (CROSS_X + CW + 0.6, 5.9, RZ1 + 1.0, "z"), (CROSS_X - CW - 0.6, 5.9, RZ0 - 1.0, "z")):
            if ax == "x":
                box(bm, x - 0.15, x + 0.15, y - 0.55, y + 0.55, z - 0.18, z + 0.18)
            else:
                box(bm, x - 0.18, x + 0.18, y - 0.55, y + 0.55, z - 0.15, z + 0.15)
            gw.bm_cyl(bm, (x, y + 0.55, z), (x, 6.9, z), 0.025, segs=6)
        gw.bm_cyl(bm, (CROSS_X - CW - 3.0, 0.0, RZ0 - 3.2), (CROSS_X - CW - 3.0, 7.2, RZ0 - 3.2), 0.17, segs=14, radius2=0.12)
        gw.bm_cyl(bm, (CROSS_X - CW - 3.0, 6.8, RZ0 - 3.2), (CROSS_X - CW - 3.0, 6.9, RC - 0.2), 0.08, segs=10, radius2=0.05)
        # Span wire for the cross road's heads.
        gw.bm_tube(bm, gw.sag_curve((CROSS_X - CW - 3.0, 6.9, RZ0 - 3.2), (px, 6.9, pz), 0.4, n=12), 0.01, segs=4)

    oh = pc.bm_obj("plant_road_signal_others", other_heads, [m["paint"]], parent=root, smooth_angle=30)
    pc.tint(oh, pc.hexc("#2a2c29"))


def build_roadside(m, root):
    # Utility poles continue on the south side, with three sagging conductors.
    def poles(bm):
        xs = np.arange(189.0, X1, 42.0)
        xs = xs[np.abs(xs - CROSS_X) > 8.0]
        for x in xs:
            gw.bm_cyl(bm, (x, -0.5, 59.5), (x, 11.0, 59.5), 0.14, segs=10, radius2=0.11)
            gw.bm_box(bm, (x, 10.4, 59.5), (0.1, 0.1, 2.4), uv_scale=1.0)
        for off in (-1.05, 0.0, 1.05):
            for xa, xb in zip(xs[:-1], xs[1:]):
                gw.bm_tube(bm, gw.sag_curve((xa, 10.5, 59.5 + off), (xb, 10.5, 59.5 + off), 0.7, n=10), 0.008, segs=4)

    up = pc.bm_obj("plant_road_utility_poles", poles, [m["paint"]], parent=root, smooth_angle=30)
    pc.tint(up, pc.hexc("#3d3226"))

    # Signs: the speed limit leaving the plant, SIGNAL AHEAD before the crossroad.
    def sign_posts(bm):
        for x in (205.0, CROSS_X - 160.0):
            box(bm, x - 0.03, x + 0.03, -0.3, 2.4, RZ1 + 1.8, RZ1 + 1.86)

    sp = pc.bm_obj("plant_road_sign_posts", sign_posts, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(sp, pc.hexc("#8a8c8a"))

    def sign_faces(bm):
        box(bm, 205.0 - 0.012, 205.0 - 0.0, 1.55, 2.45, RZ1 + 1.53, RZ1 + 2.13)
        # A diamond: a square turned 45 degrees about x.
        x, y, z, h = CROSS_X - 160.0 - 0.012, 2.05, RZ1 + 1.83, 0.45
        pc.bm_quad(bm, (x, y - h, z), (x, y, z + h), (x, y + h, z), (x, y, z - h))

    sf = pc.bm_obj("plant_road_sign_faces", sign_faces, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(sf, np.where((pc.world_verts(sf)[:, 0] > 300.0)[:, None], np.array(pc.hexc("#e0b31a"))[None, :], np.array(pl.C["white"])[None, :]))
    for (txt, size, y, x) in (("SPEED", 0.13, 2.27, 205.0), ("LIMIT", 0.13, 2.1, 205.0), ("45", 0.36, 1.68, 205.0),
                              ("SIGNAL", 0.1, 2.1, CROSS_X - 160.0), ("AHEAD", 0.1, 1.94, CROSS_X - 160.0)):
        t = pc.text_object(f"plant_road_sign_text_{txt.lower()}", txt, size, m["paint"], (x - 0.014, y, RZ1 + 1.83), (0, 0, 1), (0, 1, 0),
                           depth=0.001, parent=root)
        pc.tint(t, pc.hexc("#111111"))


HOUSES = ((420.0, 74.0, "#b7aa8c", "#4a4440", True), (452.0, 76.0, "#9aa4a6", "#3b3632", False))


def build_buildings(m, root):
    """A tool and die shop on the north side, two ranch houses on the south side, a gas station on the far corner."""
    glass = gw.pbr_material("pr_window_glass", base=(0.04, 0.05, 0.06), roughness=0.08, metallic=0.2)

    def shells(bm):
        box(bm, 300.0, 336.0, 0.0, 6.2, 22.0, 40.0)                       # tool and die shop
        box(bm, 336.0, 352.0, 0.0, 4.2, 30.0, 40.0)                       # its office wing
        for (x, z, *_r) in HOUSES:
            box(bm, x - 6.0, x + 6.0, 0.0, 2.9, z - 4.5, z + 4.5)         # houses
            box(bm, x - 6.2, x + 6.2, 0.0, 0.45, z - 4.6, z + 4.6)        # foundation
        box(bm, 588.0, 606.0, 0.0, 4.0, 24.0, 36.0)                       # station store

    s_ = pc.bm_obj("plant_road_buildings", shells, [m["paint"]], parent=root, smooth_angle=None)
    tones = np.array([pc.hexc("#8c8678"), pc.hexc(HOUSES[0][2]), pc.hexc(HOUSES[1][2]), pc.hexc("#c9c3b4"), pc.hexc("#7d7a74")])
    v = pc.world_verts(s_)
    pick = np.where(v[:, 0] < 360, 0, np.where(v[:, 0] < 440, 1, np.where(v[:, 0] < 500, 2, 3)))
    pick = np.where((v[:, 0] > 400) & (v[:, 0] < 470) & (v[:, 1] < 0.46), 4, pick)
    pc.tint(s_, tones[pick])

    # Siding: the shop's ribbed steel panels and the houses' lap siding, as thin ribs on the walls facing the road.
    def ribs(bm):
        x = 300.15
        while x < 336.0:
            box(bm, x - 0.02, x + 0.02, 0.0, 6.2, 40.0, 40.035)
            x += 0.305
        for (x0, *_r) in HOUSES:
            hx, hz = x0, _r[0]
            y = 0.55
            while y < 2.85:
                box(bm, hx - 6.0, hx + 6.0, y, y + 0.015, hz - 4.52, hz - 4.5)
                y += 0.2

    rb = pc.bm_obj("plant_road_siding", ribs, [m["paint"]], parent=root, smooth_angle=None)
    v = pc.world_verts(rb)
    pc.tint(rb, np.where((v[:, 0] < 360)[:, None], np.array(pc.hexc("#7f7a6d"))[None, :], np.array(pc.hexc("#cfc6ae"))[None, :]))

    def roofs(bm):
        for (x, z, *_r) in HOUSES:
            # Gable roof with eave overhang, ridge along x, a brick chimney.
            for sgn in (-1, 1):
                pc.bm_quad(bm, (x - 6.5, 2.85, z + sgn * 5.1), (x + 6.5, 2.85, z + sgn * 5.1), (x + 6.5, 4.75, z), (x - 6.5, 4.75, z))
                pc.bm_quad(bm, (x + 6.5, 2.85, z + sgn * 5.1), (x - 6.5, 2.85, z + sgn * 5.1), (x - 6.5, 4.75, z), (x + 6.5, 4.75, z))
            for xe in (x - 6.0, x + 6.0):
                pc.bm_quad(bm, (xe, 2.9, z - 4.5), (xe, 2.9, z + 4.5), (xe, 4.6, z + 0.02), (xe, 4.6, z - 0.02))
                pc.bm_quad(bm, (xe, 2.9, z + 4.5), (xe, 2.9, z - 4.5), (xe, 4.6, z - 0.02), (xe, 4.6, z + 0.02))
            if _r[2]:
                # The attached garage's low gable, ridge along z.
                for sgn in (-1, 1):
                    pc.bm_quad(bm, (x + 9.0 + sgn * 3.4, 2.55, z - 3.9), (x + 9.0 + sgn * 3.4, 2.55, z + 3.9), (x + 9.0, 3.6, z + 3.9),
                               (x + 9.0, 3.6, z - 3.9))
                    pc.bm_quad(bm, (x + 9.0 + sgn * 3.4, 2.55, z + 3.9), (x + 9.0 + sgn * 3.4, 2.55, z - 3.9), (x + 9.0, 3.6, z - 3.9),
                               (x + 9.0, 3.6, z + 3.9))
                for ze in (z - 3.5, z + 3.5):
                    pc.bm_quad(bm, (x + 6.0, 2.6, ze), (x + 12.0, 2.6, ze), (x + 9.0, 3.55, ze), (x + 9.0, 3.55, ze))
                    pc.bm_quad(bm, (x + 12.0, 2.6, ze), (x + 6.0, 2.6, ze), (x + 9.0, 3.55, ze), (x + 9.0, 3.55, ze))
        # Station canopy on four columns over two pump islands.
        box(bm, 566.0, 584.0, 4.8, 5.4, 32.0, 44.0)
        for (x, z) in ((568.5, 34.0), (581.5, 34.0), (568.5, 42.0), (581.5, 42.0)):
            box(bm, x - 0.18, x + 0.18, 0.0, 4.8, z - 0.18, z + 0.18)
        for z in (36.0, 40.0):
            box(bm, 569.0, 581.0, 0.0, 0.18, z - 0.6, z + 0.6)
            for x in (572.0, 578.0):
                box(bm, x - 0.4, x + 0.4, 0.18, 1.75, z - 0.3, z + 0.3)
                box(bm, x - 0.42, x + 0.42, 1.75, 1.95, z - 0.32, z + 0.32)
        # The shop's roof edge and the station store's parapet.
        box(bm, 299.8, 336.2, 6.2, 6.45, 21.8, 40.2)
        box(bm, 587.8, 606.2, 4.0, 4.4, 23.8, 36.2)

    r = pc.bm_obj("plant_road_roofs", roofs, [m["paint"]], parent=root, smooth_angle=None)
    v = pc.world_verts(r)
    roofc = np.where((v[:, 0] < 440)[:, None], np.array(pc.hexc(HOUSES[0][3]))[None, :], np.array(pc.hexc(HOUSES[1][3]))[None, :])
    pc.tint(r, np.where((v[:, 0] > 560)[:, None], np.array(pc.hexc("#d9d6cf"))[None, :],
                        np.where((v[:, 0] < 360)[:, None], np.array(pc.hexc("#5c5a55"))[None, :], roofc)))

    # Trim: window and door frames, the shop's overhead doors, gutters, chimneys, the station's red fascia band.
    def trim(bm):
        for (x, z, _c, _r, garage) in HOUSES:
            zf = z - 4.5
            for wx in (x - 4.2, x - 1.6, x + 3.6):
                box(bm, wx - 0.68, wx + 0.68, 1.0, 1.08, zf - 0.06, zf)
                box(bm, wx - 0.66, wx + 0.66, 2.12, 2.2, zf - 0.04, zf)
                for e in (-0.66, 0.0, 0.66):
                    box(bm, wx + e - 0.04, wx + e + 0.04, 1.08, 2.12, zf - 0.04, zf)
                box(bm, wx - 0.66, wx + 0.66, 1.58, 1.62, zf - 0.03, zf)
                for sh in (-0.86, 0.86):
                    box(bm, wx + sh - 0.17, wx + sh + 0.17, 1.0, 2.2, zf - 0.04, zf)
            box(bm, x + 0.75, x + 1.85, 0.45, 2.55, zf - 0.05, zf)                          # front door
            box(bm, x + 0.6, x + 2.0, 0.0, 0.45, zf - 1.2, zf)                              # stoop
            box(bm, x - 6.5, x + 6.5, 2.72, 2.85, zf - 0.72, zf - 0.6)                      # gutter
            box(bm, x + 5.9, x + 6.0, 0.0, 2.75, zf - 0.7, zf - 0.6)                        # downspout
            box(bm, x - 3.4, x - 2.6, 3.4, 5.6, z + 1.2, z + 2.0)                           # chimney
            if garage:
                box(bm, x + 6.0, x + 12.0, 0.0, 2.6, z - 3.5, z + 3.5)
                box(bm, x + 6.7, x + 11.3, 0.0, 2.2, z - 3.56, z - 3.5)
        # Shop: two overhead doors with panel joints, a man door, wall packs, a dumpster.
        for dx0 in (303.0, 310.0):
            box(bm, dx0, dx0 + 4.3, 0.0, 4.4, 40.04, 40.12)
            for k in range(1, 8):
                box(bm, dx0, dx0 + 4.3, k * 0.55, k * 0.55 + 0.02, 40.12, 40.14)
        box(bm, 318.0, 318.95, 0.0, 2.15, 40.04, 40.1)
        for x in (305.2, 330.0):
            box(bm, x - 0.18, x + 0.18, 4.9, 5.15, 40.04, 40.22)
        box(bm, 337.0, 340.0, 0.0, 1.4, 41.0, 42.8)
        # Station: the red band on the canopy fascia, the store's door frame and mullions.
        for zz in (32.0, 44.0):
            box(bm, 566.0, 584.0, 4.95, 5.25, zz - 0.03 if zz > 40 else zz - 0.02, zz + 0.03 if zz > 40 else zz + 0.02)
        for zz in np.arange(25.0, 36.0, 2.2):
            box(bm, 587.94, 588.0, 0.0, 3.0, zz - 0.05, zz + 0.05)

    tr = pc.bm_obj("plant_road_trim", trim, [m["paint"]], parent=root, smooth_angle=None)
    v = pc.world_verts(tr)
    col = np.tile(np.array(pc.hexc("#ecebe4")), (len(v), 1))
    col[(v[:, 0] > 300) & (v[:, 0] < 345)] = pc.hexc("#c9c7bd")
    col[(v[:, 1] > 3.3) & (v[:, 0] > 400) & (v[:, 0] < 470)] = pc.hexc("#7a3b2a")
    col[(v[:, 0] > 336.5) & (v[:, 0] < 340.5) & (v[:, 1] < 1.5)] = pc.hexc("#2f5a3a")
    col[(v[:, 0] > 565) & (v[:, 0] < 585) & (v[:, 1] > 4.9)] = pc.hexc("#b3261e")
    pc.tint(tr, col)

    def panes(bm):
        for (x, z, *_r) in HOUSES:
            zf = z - 4.5 - 0.01
            for wx in (x - 4.2, x - 1.6, x + 3.6):
                pc.bm_quad(bm, (wx - 0.62, 1.08, zf), (wx + 0.62, 1.08, zf), (wx + 0.62, 2.12, zf), (wx - 0.62, 2.12, zf))
        for (x0, x1, y0, y1) in ((337.0, 341.0, 1.0, 2.2), (343.0, 347.0, 1.0, 2.2)):
            pc.bm_quad(bm, (x0, y0, 40.01), (x1, y0, 40.01), (x1, y1, 40.01), (x0, y1, 40.01))
        pc.bm_quad(bm, (587.98, 0.1, 35.0), (587.98, 0.1, 25.0), (587.98, 3.0, 25.0), (587.98, 3.0, 35.0))

    pn = pc.bm_obj("plant_road_window_glass", panes, [glass], parent=root, smooth_angle=None)
    pn.data.materials[0].use_backface_culling = False

    def lots(bm):
        quad_xz(bm, 296.0, 356.0, 40.0, RZ0 - 1.4, -0.012)
        quad_xz(bm, CROSS_X + CW + 1.4, 612.0, 20.0, RZ0 - 1.4, -0.012)
        # Gravel driveways over the ditch to each house.
        for (x, z, *_r) in HOUSES:
            dx_ = x + 9.0 if _r[2] else x + 3.0
            quad_xz(bm, dx_ - 1.6, dx_ + 1.6, RZ1 + 1.4, z - 3.5, 0.0)

    lt = pc.bm_obj("plant_road_side_lots", lots, [m["asphalt"]], parent=root, smooth_angle=None)
    pc.tint(lt, (0.62, 0.62, 0.6))

    # Mailboxes on grounded posts at the roadside.
    def mail(bm):
        for (x, z, *_r) in HOUSES:
            dx_ = x + 9.0 if _r[2] else x + 3.0
            mx = dx_ - 2.4
            box(bm, mx - 0.05, mx + 0.05, -0.35, 1.0, RZ1 + 1.75, RZ1 + 1.85)
            box(bm, mx - 0.25, mx + 0.25, 0.98, 1.0, RZ1 + 1.65, RZ1 + 1.95)
            gw.bm_lathe(bm, (mx - 0.24, 1.1, RZ1 + 1.8), (1, 0, 0), [(0.0, 0.0), (0.1, 0.0), (0.1, 0.48), (0.0, 0.48)], segs=12)
            box(bm, mx - 0.24, mx + 0.24, 1.0, 1.1, RZ1 + 1.7, RZ1 + 1.9)
            box(bm, mx + 0.1, mx + 0.13, 1.1, 1.3, RZ1 + 1.71, RZ1 + 1.72)

    ml = pc.bm_obj("plant_road_mailboxes", mail, [m["paint"]], parent=root, smooth_angle=30)
    v = pc.world_verts(ml)
    pc.tint(ml, np.where((v[:, 1] > 0.99)[:, None], np.array(pc.hexc("#202224"))[None, :], np.array(pc.hexc("#6e5a44"))[None, :]))

    def signs(bm):
        box(bm, 318.0 - 3.0, 318.0 + 3.0, 4.6, 5.6, 40.01, 40.05)          # shop fascia sign
        gw.bm_cyl(bm, (610.0, 0.0, 46.0), (610.0, 7.0, 46.0), 0.15, segs=10)
        box(bm, 608.4, 611.6, 7.0, 9.2, 45.85, 46.15)                       # station pole sign
        box(bm, 608.6, 611.4, 5.9, 6.9, 45.88, 46.12)                       # price panel

    sg = pc.bm_obj("plant_road_business_signs", signs, [m["paint"]], parent=root, smooth_angle=None)
    v = pc.world_verts(sg)
    pc.tint(sg, np.where(((v[:, 1] > 5.85) & (v[:, 1] < 6.95) & (v[:, 0] > 608.5))[:, None], np.array(pc.hexc("#151515"))[None, :],
                         np.array(pc.hexc("#e9e6dc"))[None, :]))
    for (name, txt, size, org, u, col) in (("plant_road_shop_text", "MERRICK TOOL & DIE", 0.42, (318.0, 4.95, 40.06), (1, 0, 0), "#1f3d7a"),
                                           ("plant_road_station_text", "SUNWAY", 0.7, (610.0, 7.85, 46.16), (1, 0, 0), "#b3261e"),
                                           ("plant_road_price_label", "REGULAR", 0.18, (610.0, 6.55, 46.13), (1, 0, 0), "#e9e6dc"),
                                           ("plant_road_price_text", "3.39 9/10", 0.28, (610.0, 6.08, 46.13), (1, 0, 0), "#d92a1c"),
                                           ("plant_road_canopy_text", "SUNWAY", 0.36, (575.0, 4.98, 44.04), (1, 0, 0), "#f1efe8")):
        t = pc.text_object(name, txt, size, m["paint"], org, u, (0, 1, 0), depth=0.002, parent=root,
                           max_width=5.6 if "shop" in name else 2.6)
        pc.tint(t, pc.hexc(col))


ROAD_CARS = [
    # name, class, paint, (x, z), yawDeg (0 faces -z)
    ("shop_1", "pickup", "#6d1f1a", (305.0, 45.5), 2.0), ("shop_2", "pickup", "#d8d6cf", (312.0, 45.8), -3.0),
    ("shop_3", "midsize90", "#3a4a5c", (326.0, 45.2), 1.0), ("shop_4", "workvan", "#e8e6df", (343.5, 46.0), 88.0),
    ("station_pump", "suv_small", "#56606b", (575.0, 38.0), 90.0), ("station_store", "compact", "#8b8f93", (592.0, 39.0), 178.0),
    ("house_drive", "minivan", "#7c2c2f", (429.0, 68.0), 0.0),
    # Waiting at the light across the crossroad, westbound.
    ("oncoming", "suv_boxy", "#2f3d34", (CROSS_X + CW + 5.2, RC - 1.95), 90.0),
]


def build_trees(m, root):
    """Tree lines on both sides, cut for the buildings and the crossroad: crossed cards from the lot's atlas."""
    # Full matte foliage with zero dielectric specular so edge-on tree cards never flash gray under grazing sky light.
    mat = gw.pbr_material("pl_trees_cutout", color=gw.np_image("pl_trees_color", pl.tree_atlas_image()), roughness=1.0, alpha=True,
                          vertex_color=True, double_sided=True, ior=1.0)
    for node in mat.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            if "Specular IOR Level" in node.inputs:
                node.inputs["Specular IOR Level"].default_value = 0.0
            if "Specular Tint" in node.inputs:
                node.inputs["Specular Tint"].default_value = (0.0, 0.0, 0.0, 1.0)
    weights = np.array([3, 3, 3, 3, 2, 1.2, 1.4, 0.0])
    weights = weights / weights.sum()
    holes = [(294.0, 358.0, 18.0, 42.0), (410.0, 462.0, 66.0, 84.0), (CROSS_X - 12.0, 616.0, 14.0, 48.0), (CROSS_X - 8.0, CROSS_X + 8.0, -160.0, 260.0)]
    V, T, UV, Cc = [], [], [], []
    trunks = []

    def card(x, z, h, w, k, tint):
        u0, v0 = (k % 4) / 4.0, 1.0 - (k // 4 + 1) / 2.0
        yaw = RNG.uniform(0, math.pi)
        for a in (yaw, yaw + math.pi / 3, yaw + 2 * math.pi / 3):
            dx, dz = math.cos(a) * w / 2, math.sin(a) * w / 2
            b = len(V)
            for (px, py, pz, uu, vv) in ((x - dx, -0.2, z - dz, 0, 0), (x + dx, -0.2, z + dz, 1, 0), (x + dx, h, z + dz, 1, 1), (x - dx, h, z - dz, 0, 1)):
                V.append((px, py, pz))
                UV.append((u0 + uu * 0.25, v0 + vv * 0.5))
                Cc.append((tint, tint, tint))
            T.extend([(b, b + 1, b + 2), (b, b + 2, b + 3)])

    # From the lot's east fence (x 50) on: the lot's own tree line already stands behind the road's south side there.
    for (za, zb, xs) in ((RZ1 + 8.0, RZ1 + 28.0, X0), (RZ0 - 34.0, RZ0 - 8.0, 56.0)):
        x = xs + RNG.uniform(0, 3)
        while x < X1 + 30.0:
            z = RNG.uniform(za, zb)
            if not any(h[0] < x < h[1] and h[2] < z < h[3] for h in holes):
                k = int(RNG.choice(len(pl.TREE_KINDS), p=weights))
                h = RNG.uniform(9.0, 17.0)
                card(x, z, h, h * (0.55 if pl.TREE_KINDS[k] == "spruce" else RNG.uniform(0.85, 1.05)), k, RNG.uniform(0.78, 1.05))
                trunks.append((x, z, h * RNG.uniform(0.28, 0.38), RNG.uniform(0.13, 0.24)))
            x += RNG.uniform(2.5, 5.0)
    # Brush in front of the tree lines, kept clear of the shop's and the houses' frontage.
    holes += [(294.0, 358.0, 38.0, 50.0), (408.0, 466.0, 56.0, 70.0)]
    kb = pl.TREE_KINDS.index("brush")
    for z0 in (RZ1 + 6.0, RZ0 - 6.0):
        x = 52.0
        while x < X1 + 30.0:
            z = z0 + RNG.uniform(-1.0, 1.0)
            if not any(h[0] < x < h[1] and h[2] < z < h[3] for h in holes):
                hh = RNG.uniform(2.4, 4.4)
                card(x, z, hh, hh * RNG.uniform(1.4, 2.0), kb, RNG.uniform(0.7, 0.95))
            x += RNG.uniform(2.0, 4.0)
    Va = np.array(V, dtype=np.float32)
    me = gw.mesh_from_arrays("plant_road_trees", np.stack([Va[:, 0], -Va[:, 2], Va[:, 1]], 1), np.array(T, dtype=np.int32),
                             uvs=np.array(UV, dtype=np.float32), colors=np.array(Cc, dtype=np.float32), smooth=False)
    me.materials.append(mat)
    gw.link(bpy.data.objects.new("plant_road_trees", me), root)

    def bark(bm):
        for (x, z, h, r) in trunks:
            gw.bm_cyl(bm, (x, -0.3, z), (x, h, z), r, segs=7, radius2=r * 0.55)

    tk = pc.bm_obj("plant_road_trunks", bark, [m["paint"]], parent=root, smooth_angle=50)
    pc.tint(tk, pc.hexc("#3b3128"), grime=lambda q: 0.8 + 0.2 * np.sin(q[:, 0] * 1.7 + q[:, 2] * 2.3))


def build_path(root):
    """The car's route from the end of plant_lot_exit_path (x 70, eastbound lane) to the stop line: car-root points,
    the last one with the front bumper on the line."""
    xs = list(np.arange(70.0, STOP_X - 2.4, 40.0)) + [STOP_X - 2.4]
    for k, x in enumerate(xs):
        pc.marker(f"plant_road_path_{k}", (float(x), 0.0, LANE_E), -90.0, parent=root)
    pc.marker("plant_road_path", (float(xs[-1]), 0.0, LANE_E), -90.0, parent=root, extras={"points": len(xs)})
    return xs


REQUIRED_NODES = ["plant_road_signal", "plant_road_signal_red", "plant_road_signal_yellow", "plant_road_signal_green", "plant_road_stop_line",
                  "plant_road_path", "plant_road_path_0"]


def main():
    gw.reset_scene()
    m = pl.build_materials()
    for k, col in (("red", (1.0, 0.1, 0.06)), ("yellow", (1.0, 0.62, 0.05)), ("green", (0.15, 1.0, 0.55))):
        m["signal_" + k] = gw.pbr_material("pr_signal_" + k, base=tuple(c * 0.35 for c in col), roughness=0.25, emission=col, emission_strength=12.0)
    root = gw.empty("plant_road")
    build_ground(m, root)
    build_signal(m, root)
    build_roadside(m, root)
    build_buildings(m, root)
    build_trees(m, root)
    xs = build_path(root)
    missing = [n for n in REQUIRED_NODES if n not in bpy.data.objects]
    assert not missing, f"missing nodes: {missing}"
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
    print(f"[road] total triangles {tris}, path points {len(xs)}")
    if os.environ.get("EPIPHANY_NO_EXPORT") != "1":
        data = {
            "glb": "assets/plant_road.glb",
            "units": "meters_gltf_yup",
            "frame": "plant (same as plant_lot.glb): +x east, +z south; loaded with the morning lot",
            "requiredNodes": REQUIRED_NODES,
            "road": {"x": [X0, X1], "z": [RZ0, RZ1], "eastboundLaneZ": LANE_E, "crossRoadX": CROSS_X, "stopLineX": STOP_X},
            "path": [[round(float(x), 3), LANE_E] for x in xs],
            "parkedCars": [{"name": "plant_road_car_" + n, "class": c, "paint": p, "pos": [x, 0.0, z], "yawDeg": y, "sets": ["morning"]}
                           for (n, c, p, (x, z), y) in ROAD_CARS],
        }
        with open(OUT_JSON, "w") as f:
            json.dump(data, f, indent=1)
            f.write("\n")
        gw.export_glb(OUT_GLB)


if __name__ == "__main__":
    main()
