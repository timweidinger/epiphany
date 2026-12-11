#!/usr/bin/env python3
"""
Epiphany prologue: the press floor at Halvorsen Stamping (Blender 5.2): line 4, a four-press tandem line fed from a
coil, the player's station at the end of the out-conveyor, and the supervisor's office in the southeast corner.

Run:   blender --background --python tools/blender/plant_floor.py
Writes assets/plant_floor.glb and assets/plant_floor.json.

Same plant frame as plant_lot.glb and plant_entrance.glb: the building runs north toward -z, x east. The bay starts
behind the entrance's double doors (z = -16.4) and runs to z = -60.4; the line runs west to east along z = -36.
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
import plant_entrance as pe  # noqa: E402
import plant_lot as pl  # noqa: E402
import plant_floor_kit as kit  # noqa: E402
from mathutils import Euler, Vector  # noqa: E402

OUT_GLB = os.path.join(gw.REPO_ROOT, "assets", "plant_floor.glb")
OUT_JSON = os.path.join(gw.REPO_ROOT, "assets", "plant_floor.json")

BX0, BX1, BZ0, BZ1 = -26.0, 26.0, -16.4, -60.4   # bay inside faces
EAVE = 9.2
BLOCK_H = 2.44
LINE_Z = -36.0
PRESS_X = [-11.0, -3.5, 4.0, 11.5]
CONV = (14.0, 18.6)                               # out-conveyor x extent
STATION = (19.4, LINE_Z)
OFFICE = (22.0, 26.0, -16.4, -20.4)               # x0, x1, z0 (south wall), z1
OFFICE_H = 2.75
OFFICE_DOOR_Z = OFFICE[3] + 1.15  # hinge; the opening runs 0.98 m north from it
WIN_Y = (6.0, 8.2)
LIGHTS = [(x, z) for z in (-24.0, -36.0, -48.0) for x in (-18.0, -6.0, 6.0, 18.0)]

C = {
    "press": pc.hexc("#3d5873"),
    "guard": pc.hexc("#e2b51c"),
    "black": pc.hexc("#151515"),
    "liner": pc.hexc("#c9c7bd"),
    "block": pc.hexc("#8d9088"),
    "steel": pc.hexc("#7a7d7e"),
    "coil": pc.hexc("#8e9294"),
    "belt": pc.hexc("#1d1d1c"),
    "office": pc.hexc("#d6ccb2"),
    "desk": pc.hexc("#7d8471"),
    "red": pc.hexc("#b3261e"),
    "white": pc.hexc("#efede6"),
    "blue": pc.hexc("#2b5a8f"),
}
RNG = np.random.default_rng(1017)


def _wb_line(canvas, x0, y0, x1, y1, col, rad=2.2, alpha=0.88):
    """Draw an anti-aliased dry-erase marker stroke on top-down (H, W, 3) float canvas."""
    h, w, _ = canvas.shape
    dist = math.hypot(x1 - x0, y1 - y0)
    steps = max(1, int(dist * 1.6) + 1)
    r_int = int(math.ceil(rad + 1.0))
    c = np.asarray(col, dtype=np.float32)
    for k in range(steps + 1):
        t = k / steps
        cx = x0 + (x1 - x0) * t
        cy = y0 + (y1 - y0) * t
        ix0, ix1 = max(0, int(cx) - r_int), min(w, int(cx) + r_int + 1)
        iy0, iy1 = max(0, int(cy) - r_int), min(h, int(cy) + r_int + 1)
        if ix0 >= ix1 or iy0 >= iy1:
            continue
        yy, xx = np.mgrid[iy0:iy1, ix0:ix1]
        d = np.hypot(xx - cx, yy - cy)
        a = np.clip((rad + 0.7 - d) / 1.4, 0.0, 1.0) * alpha
        a3 = a[:, :, None]
        canvas[iy0:iy1, ix0:ix1] = canvas[iy0:iy1, ix0:ix1] * (1.0 - a3) + c * a3


_WB_GLYPHS = {
    "A": [[(0.0, 1.0), (0.5, 0.0), (1.0, 1.0)], [(0.2, 0.65), (0.8, 0.65)]],
    "B": [[(0.0, 0.0), (0.0, 1.0), (0.7, 1.0), (0.95, 0.8), (0.7, 0.5), (0.0, 0.5)], [(0.7, 0.5), (0.9, 0.25), (0.65, 0.0), (0.0, 0.0)]],
    "C": [[(0.95, 0.2), (0.65, 0.0), (0.25, 0.0), (0.0, 0.3), (0.0, 0.7), (0.25, 1.0), (0.65, 1.0), (0.95, 0.8)]],
    "D": [[(0.0, 0.0), (0.0, 1.0), (0.6, 1.0), (0.95, 0.7), (0.95, 0.3), (0.6, 0.0), (0.0, 0.0)]],
    "E": [[(0.9, 0.0), (0.0, 0.0), (0.0, 1.0), (0.9, 1.0)], [(0.0, 0.5), (0.7, 0.5)]],
    "F": [[(0.9, 0.0), (0.0, 0.0), (0.0, 1.0)], [(0.0, 0.5), (0.7, 0.5)]],
    "G": [[(0.95, 0.2), (0.65, 0.0), (0.25, 0.0), (0.0, 0.3), (0.0, 0.7), (0.25, 1.0), (0.7, 1.0), (0.95, 0.75), (0.95, 0.5), (0.5, 0.5)]],
    "H": [[(0.0, 0.0), (0.0, 1.0)], [(0.9, 0.0), (0.9, 1.0)], [(0.0, 0.5), (0.9, 0.5)]],
    "I": [[(0.2, 0.0), (0.8, 0.0)], [(0.5, 0.0), (0.5, 1.0)], [(0.2, 1.0), (0.8, 1.0)]],
    "K": [[(0.0, 0.0), (0.0, 1.0)], [(0.9, 0.0), (0.05, 0.52), (0.95, 1.0)]],
    "L": [[(0.05, 0.0), (0.05, 1.0), (0.9, 1.0)]],
    "M": [[(0.0, 1.0), (0.0, 0.0), (0.5, 0.55), (1.0, 0.0), (1.0, 1.0)]],
    "N": [[(0.0, 1.0), (0.0, 0.0), (0.9, 1.0), (0.9, 0.0)]],
    "O": [[(0.25, 0.0), (0.75, 0.0), (1.0, 0.3), (1.0, 0.7), (0.75, 1.0), (0.25, 1.0), (0.0, 0.7), (0.0, 0.3), (0.25, 0.0)]],
    "P": [[(0.0, 1.0), (0.0, 0.0), (0.7, 0.0), (0.95, 0.22), (0.7, 0.52), (0.0, 0.52)]],
    "R": [[(0.0, 1.0), (0.0, 0.0), (0.7, 0.0), (0.95, 0.22), (0.7, 0.52), (0.0, 0.52)], [(0.45, 0.52), (0.95, 1.0)]],
    "S": [[(0.9, 0.15), (0.65, 0.0), (0.25, 0.0), (0.0, 0.2), (0.15, 0.45), (0.8, 0.58), (0.95, 0.8), (0.7, 1.0), (0.2, 1.0), (0.0, 0.85)]],
    "T": [[(0.0, 0.0), (1.0, 0.0)], [(0.5, 0.0), (0.5, 1.0)]],
    "U": [[(0.0, 0.0), (0.0, 0.75), (0.25, 1.0), (0.7, 1.0), (0.95, 0.75), (0.95, 0.0)]],
    "W": [[(0.0, 0.0), (0.2, 1.0), (0.5, 0.45), (0.8, 1.0), (1.0, 0.0)]],
    "Y": [[(0.0, 0.0), (0.5, 0.5), (1.0, 0.0)], [(0.5, 0.5), (0.5, 1.0)]],
    "0": [[(0.25, 0.0), (0.7, 0.0), (0.9, 0.3), (0.9, 0.7), (0.7, 1.0), (0.25, 1.0), (0.05, 0.7), (0.05, 0.3), (0.25, 0.0)], [(0.15, 0.85), (0.8, 0.15)]],
    "1": [[(0.2, 0.2), (0.5, 0.0), (0.5, 1.0)], [(0.2, 1.0), (0.8, 1.0)]],
    "2": [[(0.05, 0.22), (0.3, 0.0), (0.75, 0.0), (0.92, 0.22), (0.85, 0.45), (0.05, 1.0), (0.95, 1.0)]],
    "3": [[(0.05, 0.15), (0.3, 0.0), (0.75, 0.0), (0.9, 0.22), (0.6, 0.48), (0.35, 0.48)], [(0.6, 0.48), (0.92, 0.72), (0.72, 1.0), (0.25, 1.0), (0.05, 0.85)]],
    "4": [[(0.7, 1.0), (0.7, 0.0), (0.0, 0.68), (0.95, 0.68)]],
    "5": [[(0.9, 0.0), (0.1, 0.0), (0.05, 0.45), (0.65, 0.42), (0.92, 0.65), (0.75, 1.0), (0.25, 1.0), (0.05, 0.85)]],
    "6": [[(0.85, 0.12), (0.55, 0.0), (0.2, 0.12), (0.05, 0.5), (0.05, 0.8), (0.3, 1.0), (0.72, 1.0), (0.92, 0.75), (0.72, 0.5), (0.1, 0.55)]],
    "7": [[(0.0, 0.0), (0.95, 0.0), (0.35, 1.0)]],
    "8": [[(0.25, 0.48), (0.08, 0.25), (0.28, 0.0), (0.7, 0.0), (0.88, 0.25), (0.72, 0.48), (0.25, 0.48), (0.05, 0.75), (0.28, 1.0), (0.72, 1.0), (0.92, 0.75), (0.72, 0.48)]],
    "9": [[(0.88, 0.45), (0.25, 0.5), (0.05, 0.28), (0.25, 0.0), (0.72, 0.0), (0.92, 0.25), (0.92, 0.75), (0.65, 1.0), (0.15, 1.0)]],
    "-": [[(0.15, 0.52), (0.85, 0.52)]],
    ":": [[(0.45, 0.25), (0.55, 0.33)], [(0.45, 0.72), (0.55, 0.8)]],
    "/": [[(0.1, 1.0), (0.85, 0.0)]],
    ".": [[(0.42, 0.9), (0.52, 0.98)]],
    ",": [[(0.55, 0.88), (0.38, 1.12)]],
    "%": [[(0.1, 0.95), (0.9, 0.05)], [(0.15, 0.1), (0.3, 0.22)], [(0.72, 0.78), (0.88, 0.9)]],
}


def _wb_text(canvas, rng, text, x, y, ch_w, ch_h, col, rad=2.4, gap=0.35):
    """Hand-written dry-erase lettering with subtle marker wobble."""
    cx = x
    for ch in text:
        if ch == " ":
            cx += ch_w * 0.65
            continue
        strokes = _WB_GLYPHS.get(ch.upper(), [])
        skew = float(rng.uniform(-0.05, 0.05))
        dy_j = float(rng.uniform(-1.5, 1.5))
        for poly in strokes:
            pts = [(cx + (px + skew * (0.5 - py)) * ch_w + float(rng.uniform(-1.0, 1.0)),
                    y + py * ch_h + dy_j + float(rng.uniform(-1.0, 1.0))) for (px, py) in poly]
            for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
                _wb_line(canvas, ax, ay, bx, by, col, rad=rad, alpha=0.86)
        cx += ch_w * (1.0 + gap)


def whiteboard_image(w=1024, h=640):
    """Line 4 dry-erase production whiteboard: ruled grid, hand-written shift numbers, tallies, and downtime notes."""
    rng = np.random.default_rng(4017)
    smudge = gw.fbm((h, w), 14, 419, 3, periodic=True)
    streak = gw.fbm((h, w), 48, 421, 2, periodic=True)
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    base = 0.87 - 0.045 * smudge - 0.025 * np.clip((streak - 0.5) * 2.0, 0.0, 1.0) - 0.03 * (yy ** 3)
    # Ghosting from erased previous shift notes across the board.
    canvas = np.stack([base * 0.98, base * 0.99, base * 1.0], axis=-1).astype(np.float32)
    ghost = np.clip((gw.fbm((h, w), 22, 423, 3, periodic=True) - 0.56) * 2.4, 0.0, 1.0) * 0.055
    canvas[:, :, 0] -= ghost * 0.8
    canvas[:, :, 1] -= ghost * 0.6
    canvas[:, :, 2] -= ghost * 0.2

    tape = (0.14, 0.15, 0.16)
    blue = (0.06, 0.16, 0.52)
    black = (0.08, 0.09, 0.10)
    red = (0.64, 0.07, 0.06)
    green = (0.07, 0.40, 0.16)

    # Outer pinstripe border and section dividers across the full 1.8 m board width.
    _wb_line(canvas, 22, 92, 1002, 92, tape, rad=2.2, alpha=0.92)
    _wb_line(canvas, 618, 92, 618, 615, tape, rad=2.2, alpha=0.92)
    for ry in (158, 250, 342, 434, 526):
        _wb_line(canvas, 22, ry, 618, ry, tape, rad=1.4, alpha=0.75)
    for rx in (148, 286, 428, 530):
        _wb_line(canvas, rx, 92, rx, 526, tape, rad=1.4, alpha=0.75)

    # Top header spanning left to right (so the right half visible from Roger's station is full of detail).
    _wb_text(canvas, rng, "LINE 4", 34, 24, 28, 48, blue, rad=3.4, gap=0.28)
    _wb_text(canvas, rng, "FRI 10/17", 290, 32, 20, 36, black, rad=2.5, gap=0.28)
    _wb_text(canvas, rng, "1ST SHIFT", 560, 32, 18, 34, black, rad=2.4, gap=0.28)
    _wb_text(canvas, rng, "DIE 31-407", 790, 32, 16, 34, blue, rad=2.4, gap=0.26)

    # Left hourly production table.
    _wb_text(canvas, rng, "HOUR", 40, 112, 15, 28, black, rad=2.2)
    _wb_text(canvas, rng, "GOAL", 168, 112, 15, 28, black, rad=2.2)
    _wb_text(canvas, rng, "ACT", 316, 112, 15, 28, black, rad=2.2)
    _wb_text(canvas, rng, "SCRAP", 438, 112, 12, 26, black, rad=2.0)
    _wb_text(canvas, rng, "OK", 550, 112, 14, 26, black, rad=2.0)

    rows = [
        ("6-7", "1200", "1188", "14", True),
        ("7-8", "1200", "1206", "9", True),
        ("8-9", "1200", "1174", "18", False),
        ("9-10", "1200", "--", "--", None),
    ]
    for idx, (hr, goal, act, scr, ok) in enumerate(rows):
        ry = 186 + idx * 92
        _wb_text(canvas, rng, hr, 42, ry, 17, 34, black, rad=2.4)
        _wb_text(canvas, rng, goal, 166, ry, 17, 34, black, rad=2.3)
        _wb_text(canvas, rng, act, 304, ry, 17, 34, blue if act != "--" else black, rad=2.6)
        _wb_text(canvas, rng, scr, 456, ry, 16, 32, red if scr == "18" else blue, rad=2.3)
        if ok is True:
            _wb_line(canvas, 554, ry + 18, 566, ry + 32, green, rad=2.8)
            _wb_line(canvas, 566, ry + 32, 592, ry + 4, green, rad=2.8)
        elif ok is False:
            _wb_text(canvas, rng, "12M", 542, ry + 4, 13, 26, red, rad=2.2)

    _wb_text(canvas, rng, "COIL CHG 8:40 - 12 MIN DOWN", 36, 556, 15, 30, red, rad=2.5, gap=0.25)

    # Right column (closest to conveyor, prominently visible from Roger's station).
    _wb_text(canvas, rng, "LINE 4 TARGET", 644, 112, 17, 32, blue, rad=2.6, gap=0.26)
    _wb_line(canvas, 642, 152, 982, 152, blue, rad=2.0, alpha=0.8)
    _wb_text(canvas, rng, "SHIFT: 9600", 648, 176, 18, 34, black, rad=2.5, gap=0.26)
    _wb_text(canvas, rng, "DONE:  3568", 648, 232, 18, 34, blue, rad=2.7, gap=0.26)
    _wb_text(canvas, rng, "TUBS:", 648, 294, 16, 30, black, rad=2.3, gap=0.26)
    # Hand-drawn 5-bar tally gates for finished bracket tubs.
    for g_idx in range(3):
        gx = 768 + g_idx * 68
        for t_idx in range(4):
            tx = gx + t_idx * 12
            _wb_line(canvas, tx + float(rng.uniform(-1, 1)), 290, tx + float(rng.uniform(-2, 2)), 330, blue, rad=2.4)
        _wb_line(canvas, gx - 5, 324, gx + 44, 296, blue, rad=2.5)
    for t_idx in range(2):
        tx = 656 + t_idx * 14
        _wb_line(canvas, tx, 348, tx - 1, 386, blue, rad=2.4)
    _wb_text(canvas, rng, "PART: BKT-160", 706, 352, 14, 28, black, rad=2.2, gap=0.26)

    # Red dry-erase downtime and all-hands callout box on the lower right.
    _wb_line(canvas, 642, 412, 988, 412, red, rad=2.4, alpha=0.85)
    _wb_line(canvas, 642, 594, 988, 594, red, rad=2.4, alpha=0.85)
    _wb_line(canvas, 642, 412, 642, 594, red, rad=2.4, alpha=0.85)
    _wb_line(canvas, 988, 412, 988, 594, red, rad=2.4, alpha=0.85)
    _wb_text(canvas, rng, "NOTES:", 660, 428, 15, 28, red, rad=2.4)
    _wb_text(canvas, rng, "8:40 COIL CHG", 660, 474, 16, 32, red, rad=2.5, gap=0.25)
    _wb_text(canvas, rng, "ALL-HANDS 9:00", 660, 532, 16, 34, red, rad=2.8, gap=0.24)
    _wb_line(canvas, 660, 574, 962, 574, red, rad=2.2, alpha=0.85)

    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


def window_image(w=1024, h=256):
    """Clerestory glass from inside: an overcast sky (soft cloud, a little bluer up high) through glass that is
    dusty toward the sill and streaked by rain. u spans 11 m of wall, v the 2.2 m of glass; tiles in u."""
    v = (np.arange(h, dtype=np.float32) + 0.5)[:, None] / h
    cloud = gw.fbm((h, w), 6, 77, 4, periodic=True)
    sky = 0.74 + 0.12 * v + 0.1 * (cloud - 0.5)
    col = np.stack([sky * 0.97, sky * 0.99, sky * 1.03], axis=-1)
    dust = 0.3 * np.clip(1.0 - v * 2.6, 0, 1) + 0.12 * gw.fbm((h, w), 30, 78, 3, periodic=True)
    streak = np.repeat(gw.fbm((8, w), 160, 79, 2, periodic=True)[:1], h, axis=0)
    dust = dust + 0.18 * np.clip((streak - 0.55) * 4.0, 0, 1) * (1.0 - v)
    col = col * (1.0 - np.clip(dust, 0, 0.6))[:, :, None] * np.array([1.0, 0.97, 0.92], dtype=np.float32)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(col, 0, 1)
    return rgba


def build_materials():
    m = pe.build_materials()
    m["concrete"] = gw.ph_material("pf_concrete", "concrete_floor_worn_001", 1024, vertex_color=True, tile_m=3.0)
    win = gw.np_image("pf_window_color", window_image())
    m["window"] = gw.pbr_material("pf_window", color=win, roughness=0.15, emission=(1.0, 1.0, 1.0), emission_strength=1.0, double_sided=True)
    nt = m["window"].node_tree
    tex = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
    nt.links.new(tex.outputs["Color"], next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED").inputs["Emission Color"])
    m["amber"] = gw.pbr_material("pf_strobe_amber", base=(0.8, 0.45, 0.05), roughness=0.3, emission=(1.0, 0.55, 0.08), emission_strength=0.4)
    m["press"] = kit.chipped_paint("pf_press_paint", (0.25, 0.34, 0.42), seed=41)
    m["guardy"] = kit.chipped_paint("pf_guard_paint", (0.85, 0.64, 0.09), seed=43, coverage=0.975)
    m["die"] = kit.chipped_paint("pf_die_paint", (0.52, 0.2, 0.14), seed=47, coverage=0.97, oil=0.6)
    m["highbay"] = gw.pbr_material("pf_highbay_lens", base=(0.95, 0.93, 0.88), roughness=0.3, emission=(1.0, 0.95, 0.86), emission_strength=6.0)
    for k, col in (("red", (1.0, 0.08, 0.05)), ("yellow", (1.0, 0.7, 0.05)), ("green", (0.1, 1.0, 0.25))):
        m["andon_" + k] = gw.pbr_material("pf_andon_" + k, base=tuple(c * 0.6 for c in col), roughness=0.3, emission=col, emission_strength=4.0)
    # Welded-wire guard panels: a 5 cm grid, alpha cutout.
    n = 256
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    wire = ((np.abs(((xx + 0.5) % 32) - 16) > 14.5) | (np.abs(((yy + 0.5) % 32) - 16) > 14.5)).astype(np.float32)
    rgba = np.ones((n, n, 4), dtype=np.float32)
    rgba[:, :, :3] = 0.85
    rgba[:, :, 3] = wire
    m["mesh"] = gw.pbr_material("pf_guard_mesh_cutout", color=gw.np_image("pf_guard_mesh_color", rgba), roughness=0.5, metallic=0.6,
                                alpha=True, double_sided=True, vertex_color=True)
    wire = ((np.abs(((xx + 0.5) % 32) - 16) > 12.5) | (np.abs(((yy + 0.5) % 32) - 16) > 12.5)).astype(np.float32)
    rgba = np.ones((n, n, 4), dtype=np.float32)
    rgba[:, :, :3] = 0.8
    rgba[:, :, 3] = wire
    m["partition"] = gw.pbr_material("pf_partition_mesh_cutout", color=gw.np_image("pf_partition_color", rgba), roughness=0.55, metallic=0.4,
                                     alpha=True, double_sided=True, vertex_color=True)
    wb_nrm = np.empty((64, 64, 3), dtype=np.float32)
    wb_nrm[:, :, 0] = 0.5
    wb_nrm[:, :, 1] = 0.5
    wb_nrm[:, :, 2] = 1.0
    m["whiteboard"] = gw.pbr_material("pf_whiteboard", color=gw.np_image("pf_whiteboard_color", whiteboard_image()),
                                      normal=gw.np_image("pf_whiteboard_normal", wb_nrm, "Non-Color"), roughness=0.28, metallic=0.0)
    return m


def box(bm, x0, x1, y0, y1, z0, z1, bevel=0.0):
    """Axis-aligned box between two corners (glTF)."""
    c = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    size = (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))
    if bevel:
        gw.bm_box(bm, c, size, bevel=bevel, segs=1, uv_scale=1.0)
    else:
        gw.bm_box(bm, c, size, uv_scale=1.0)


def reparent(obj, parent):
    """Parent keeping the world transform."""
    bpy.context.view_layer.update()
    obj.parent = parent
    obj.matrix_parent_inverse = parent.matrix_world.inverted()


# ---------------------------------------------------------------------------
# Building: slab, block and liner walls, clerestory windows, bar joists and deck, columns, high bays
# ---------------------------------------------------------------------------
def build_shell(m, root):
    def slab(bm):
        pc.bm_quad(bm, (BX0 - 0.3, 0.0, BZ0 + 0.3), (BX1 + 0.3, 0.0, BZ0 + 0.3), (BX1 + 0.3, 0.0, BZ1 - 0.3), (BX0 - 0.3, 0.0, BZ1 - 0.3), uv_scale=1 / 3.0)

    s = pc.bm_obj("plant_floor_slab", slab, [m["concrete"]], parent=root, smooth_angle=None)
    pc.tint(s, (0.72, 0.71, 0.68))

    win_bays = [z for z in np.arange(BZ0 - 4.0, BZ1 + 3.0, -6.0)]

    def block(bm):
        t = 0.2
        # South wall with the double-door opening on x = 0, north wall, east and west walls.
        for (a, b) in ((BX0, -0.97), (0.97, BX1)):
            box(bm, a, b, 0.0, BLOCK_H, BZ0, BZ0 + t)
        box(bm, -0.97, 0.97, 2.24, BLOCK_H, BZ0, BZ0 + t)
        box(bm, BX0, BX1, 0.0, BLOCK_H, BZ1 - t, BZ1)
        box(bm, BX0 - t, BX0, 0.0, BLOCK_H, BZ1, BZ0)
        box(bm, BX1, BX1 + t, 0.0, BLOCK_H, BZ1, BZ0)

    w = pc.bm_obj("plant_floor_walls", block, [m["cmu"]], parent=root, smooth_angle=None)
    pc.tint(w, C["block"], grime=lambda q: pc.ground_dirt(q, height=0.7, strength=0.35))

    def liner(bm):
        # Liner panels from the block to the eave, cut for the clerestory band on the east and west walls.
        t = 0.05
        box(bm, BX0, BX1, BLOCK_H, EAVE, BZ0, BZ0 + t)
        box(bm, BX0, BX1, BLOCK_H, EAVE, BZ1 - t, BZ1)
        for x, sgn in ((BX0, -1), (BX1, 1)):
            box(bm, x, x + sgn * t, BLOCK_H, WIN_Y[0], BZ1, BZ0)
            box(bm, x, x + sgn * t, WIN_Y[1], EAVE, BZ1, BZ0)
            edges = [BZ0]
            for zc in win_bays:
                edges += [zc + 2.0, zc - 2.0]
            edges.append(BZ1)
            for z0, z1 in zip(edges[0::2], edges[1::2]):
                box(bm, x, x + sgn * t, WIN_Y[0], WIN_Y[1], z0, z1)
        # Ribs every 0.3 m on the long walls.
        for x, sgn in ((BX0, -1), (BX1, 1)):
            z = BZ0 - 0.15
            while z > BZ1:
                for (ya, yb) in ((BLOCK_H, WIN_Y[0]), (WIN_Y[1], EAVE)):
                    box(bm, x - sgn * 0.0, x - sgn * 0.03, ya, yb, z - 0.03, z + 0.03)
                z -= 0.3048

    ln = pc.bm_obj("plant_floor_liner", liner, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(ln, C["liner"], grime=lambda q: 1.0 - 0.18 * np.clip((q[:, 1] - 7.0) / 2.0, 0, 1))

    def windows(bm):
        uv = bm.loops.layers.uv.verify()
        for x, sgn in ((BX0, -1), (BX1, 1)):
            for zc in win_bays:
                for k in range(4):
                    za = zc + 2.0 - k * 1.0
                    xx = x + sgn * 0.015
                    f = pc.bm_quad(bm, (xx, WIN_Y[0], za - 0.03), (xx, WIN_Y[0], za - 0.97), (xx, WIN_Y[1], za - 0.97), (xx, WIN_Y[1], za - 0.03))
                    for lp in f.loops:
                        co = lp.vert.co
                        lp[uv].uv = (-co.y / 11.0, (co.z - WIN_Y[0]) / (WIN_Y[1] - WIN_Y[0]))

    pc.bm_obj("plant_floor_windows", windows, [m["window"]], parent=root, smooth_angle=None)

    def mullions(bm):
        for x, sgn in ((BX0, -1), (BX1, 1)):
            for zc in win_bays:
                for k in range(5):
                    z = zc + 2.0 - k * 1.0
                    box(bm, x - 0.04 * sgn, x + 0.02 * sgn, WIN_Y[0], WIN_Y[1], z - 0.03, z + 0.03)
                box(bm, x - 0.04 * sgn, x + 0.02 * sgn, (WIN_Y[0] + WIN_Y[1]) / 2 - 0.03, (WIN_Y[0] + WIN_Y[1]) / 2 + 0.03, zc - 2.0, zc + 2.0)

    mu = pc.bm_obj("plant_floor_mullions", mullions, [m["steel"]], parent=root, smooth_angle=None)
    pc.tint(mu, (0.3, 0.3, 0.3))

    def roof(bm):
        pc.bm_quad(bm, (BX0, EAVE + 0.6, BZ1), (BX1, EAVE + 0.6, BZ1), (BX1, EAVE + 0.6, BZ0), (BX0, EAVE + 0.6, BZ0), uv_scale=1 / 2.0)
        # Bar joists spanning east to west every 1.8 m, girders along z on the column lines.
        z = BZ0 - 0.9
        while z > BZ1:
            box(bm, BX0, BX1, EAVE + 0.52, EAVE + 0.58, z - 0.04, z + 0.04)
            box(bm, BX0, BX1, EAVE - 0.18, EAVE - 0.12, z - 0.04, z + 0.04)
            x = BX0
            while x < BX1 - 0.6:
                gw.bm_cyl(bm, (x, EAVE - 0.15, z), (x + 0.6, EAVE + 0.55, z), 0.012, segs=4)
                gw.bm_cyl(bm, (x + 0.6, EAVE + 0.55, z), (x + 1.2, EAVE - 0.15, z), 0.012, segs=4)
                x += 1.2
            z -= 1.8
        for x in (-13.0, 0.0, 13.0):
            box(bm, x - 0.15, x + 0.15, EAVE - 0.6, EAVE - 0.15, BZ1, BZ0)

    rf = pc.bm_obj("plant_floor_roof", roof, [m["steel"]], parent=root, smooth_angle=None)
    pc.tint(rf, (0.34, 0.34, 0.33))

    def columns(bm):
        for x in (-13.0, 0.0, 13.0):
            for z in (-26.0, -46.0):
                box(bm, x - 0.18, x + 0.18, 0.0, EAVE - 0.6, z - 0.01, z + 0.01)
                for dz in (-0.17, 0.17):
                    box(bm, x - 0.18, x + 0.18, 0.0, EAVE - 0.6, z + dz - 0.012, z + dz + 0.012)
                box(bm, x - 0.012, x + 0.012, 0.0, EAVE - 0.6, z - 0.17, z + 0.17)

    cl = pc.bm_obj("plant_floor_columns", columns, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(cl, C["guard"], grime=lambda q: np.where(q[:, 1] > 2.2, 0.42, 1.0))

    def highbays(bm):
        for (x, z) in LIGHTS:
            gw.bm_cyl(bm, (x, EAVE - 0.15, z), (x, EAVE - 0.9, z), 0.012, segs=6)
            gw.bm_lathe(bm, (x, EAVE - 1.25, z), (0, 1, 0), [(0.0, 0.4), (0.12, 0.4), (0.14, 0.28), (0.26, 0.05), (0.27, 0.0)], segs=18)

    hb = pc.bm_obj("plant_floor_highbays", highbays, [m["paint"]], parent=root, smooth_angle=40)
    pc.tint(hb, (0.55, 0.56, 0.55))

    def lenses(bm):
        for (x, z) in LIGHTS:
            gw.bm_cyl(bm, (x, EAVE - 1.248, z), (x, EAVE - 1.26, z), 0.26, segs=18)

    pc.bm_obj("plant_floor_highbay_lenses", lenses, [m["highbay"]], parent=root, smooth_angle=None)
    for k, (x, z) in enumerate(LIGHTS):
        pc.marker(f"plant_floor_light_{k}", (x, EAVE - 1.35, z), 0.0, parent=root, extras={"kind": "highbay"})

    # The floor side of the entrance doors, closed, and the zone in front of them.
    pe.door_leaf(m, "plant_floor_entrance_door_l", (-0.92, 0.0, BZ0 + 0.1), 0.915, 2.134, 0.0, 0.0, root, lite=(0.2, 0.4, 1.1, 1.85),
                 color=pe.C["door"], swing=-90.0)
    pe.door_leaf(m, "plant_floor_entrance_door_r", (0.92, 0.0, BZ0 + 0.1), 0.915, 2.134, 0.0, 180.0, root, lite=(0.2, 0.4, 1.1, 1.85),
                 color=pe.C["door"], swing=90.0)
    pc.marker("plant_floor_door_entrance", (0.0, 1.1, BZ0 - 0.6), 0.0, parent=root, extras={"radius": 1.0})
    pc.marker("plant_floor_spawn", (0.3, 0.0, BZ0 - 1.2), 0.0, parent=root)


def build_markings(m, root):
    """Yellow aisle lines either side of the line and around the office; black and yellow hazard stripes at the
    press bases and the conveyor end."""
    def lines(bm):
        for z in (LINE_Z + 4.2, LINE_Z - 4.2):
            pc.bm_strip_on_ground(bm, (BX0 + 1.0, z), (BX1 - 1.0, z), 0.1, 0.004)
        for x in (-1.6, 1.6):
            pc.bm_strip_on_ground(bm, (x, BZ0 - 0.4), (x, LINE_Z + 4.2), 0.1, 0.004)
        pc.bm_strip_on_ground(bm, (MEZZ[0] - 0.6, BZ0 - 0.4), (MEZZ[0] - 0.6, OFFICE[3] - 1.5), 0.1, 0.004)
        pc.bm_strip_on_ground(bm, (MEZZ[0] - 0.6, OFFICE[3] - 1.5), (BX1 - 0.4, OFFICE[3] - 1.5), 0.1, 0.004)

    ln = pc.bm_obj("plant_floor_lines", lines, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(ln, pe.C["yellow"], grime=lambda q: 0.8 + 0.2 * np.sin(q[:, 0] * 0.7 + q[:, 2] * 0.4))

    def stripes(bm):
        for px in PRESS_X:
            x0, x1, z0, z1 = px - 2.3, px + 2.3, LINE_Z - 1.9, LINE_Z + 1.9
            k = 0
            x = x0
            while x < x1:
                for zz in (z0, z1):
                    if k % 2 == 0:
                        pc.bm_quad(bm, (x, 0.005, zz + 0.12), (x + 0.2, 0.005, zz + 0.12), (x + 0.2, 0.005, zz - 0.12), (x, 0.005, zz - 0.12))
                x += 0.2
                k += 1

    st = pc.bm_obj("plant_floor_hazard_stripes", stripes, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(st, pe.C["yellow"])


# ---------------------------------------------------------------------------
# Line 4: coil, straightener, four presses with rams and dies, transfers, guarding, out-conveyor, station
# ---------------------------------------------------------------------------
def build_line(m, root):
    z = LINE_Z

    cl = pc.bm_obj("plant_floor_coil", lambda bm: kit.coil(bm, -21.5, 0.95, z, 0.32, 0.78, 0.64), [m["steel"], m["steel"]], parent=root,
                   smooth_angle=40)
    kit.tint_mats(cl, [(0.6, 0.61, 0.62), (0.22, 0.24, 0.27)])

    def cradle(bm):
        box(bm, -22.6, -20.4, 0.0, 0.28, z - 0.6, z + 0.6)
        for dx in (-0.55, 0.55):
            gw.bm_cyl(bm, (-21.5 + dx, 0.4, z - 0.5), (-21.5 + dx, 0.4, z + 0.5), 0.12, segs=14)
        # Straightener: a housing with a stack of rolls, and the strip running from coil to press 1.
        box(bm, -18.4, -16.6, 0.0, 1.5, z - 0.75, z + 0.75)
        box(bm, -18.2, -16.8, 1.5, 1.9, z - 0.55, z + 0.55)

    cr = pc.bm_obj("plant_floor_coil_cradle", cradle, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(cr, C["press"])

    def strip(bm):
        for (a, b) in (((-21.5, 1.734), (-18.4, 1.2)),):
            for flip in (False, True):
                q = [(a[0], a[1], z - 0.3), (b[0], b[1], z - 0.3), (b[0], b[1], z + 0.3), (a[0], a[1], z + 0.3)]
                pc.bm_quad(bm, *(q[::-1] if flip else q))
        box(bm, -16.6, PRESS_X[0] - 1.0, 1.05, 1.056, z - 0.3, z + 0.3)

    sp = pc.bm_obj("plant_floor_strip", strip, [m["steel"]], parent=root, smooth_angle=None)
    pc.tint(sp, (0.75, 0.76, 0.77))

    frame_mats = [m["press"], m["steel"], m["plastic"], m["guardy"], m["led_green"], m["lcd"], m["plastic"]]
    for k, px in enumerate(PRESS_X, start=1):
        f = pc.bm_obj(f"plant_floor_press_{k}", lambda bm, px=px: kit.press_frame(bm, px, z), frame_mats, parent=root, smooth_angle=30)
        kit.tint_mats(f, kit.FRAME_TINT, grime=lambda q: 1.0 - 0.3 * np.clip(1.0 - q[:, 1] / 1.1, 0, 1))
        r = pc.bm_obj(f"plant_floor_press_{k}_ram", lambda bm, px=px: kit.press_ram(bm, px, z), [m["press"]], parent=root, smooth_angle=None)
        pc.tint(r, (0.9, 0.9, 0.9))
        for suffix, fn, mat, col in (("_ram_steel", kit.press_ram_steel, m["steel"], (0.5, 0.51, 0.52)), ("_ram_die", kit.press_ram_die, m["die"], (1, 1, 1))):
            o = pc.bm_obj(f"plant_floor_press_{k}{suffix}", lambda bm, px=px, fn=fn: fn(bm, px, z), [mat], parent=root, smooth_angle=30)
            pc.tint(o, col)
            reparent(o, r)
        ld = pc.bm_obj(f"plant_floor_press_{k}_die", lambda bm, px=px: kit.press_die(bm, px, z), [m["die"]], parent=root, smooth_angle=None)
        pc.tint(ld, (1, 1, 1))
        ds = pc.bm_obj(f"plant_floor_press_{k}_die_steel", lambda bm, px=px: kit.press_die_steel(bm, px, z), [m["steel"], m["paint"]], parent=root,
                       smooth_angle=30)
        kit.tint_mats(ds, [(0.5, 0.51, 0.52), pc.hexc("#a8261c")])
        brand = pc.text_object(f"plant_floor_press_{k}_brand", "KRAMER-VOSS", 0.24, m["plastic"], (px, 6.3, z + 1.305), (1, 0, 0), (0, 1, 0),
                               depth=0.006, parent=root, max_width=2.9)
        pc.tint(brand, (0.78, 0.76, 0.68))
        plate = pc.text_object(f"plant_floor_press_{k}_plate", f"400 TON     No. {k}", 0.085, m["plastic"], (px, 5.92, z + 1.305), (1, 0, 0), (0, 1, 0),
                               depth=0.002, parent=root, max_width=2.6)
        pc.tint(plate, (0.78, 0.76, 0.68))
        tag = pc.text_object(f"plant_floor_press_{k}_die_tag", f"DIE 31-{k}07   SH 18.250", 0.02, m["plastic"], (px, 1.36, z + 0.552), (1, 0, 0),
                             (0, 1, 0), depth=0.0, parent=root)
        pc.tint(tag, (0.85, 0.85, 0.82))

    # Transfers between presses, and the out-conveyor to the station.
    def conveyors(bm):
        for a, b in zip(PRESS_X[:-1], PRESS_X[1:]):
            box(bm, a + 1.6, b - 1.6, 0.0, 0.85, z - 0.35, z + 0.35)
        box(bm, CONV[0], CONV[1], 0.0, 0.82, z - 0.45, z + 0.45)
        for x in np.arange(CONV[0] + 0.3, CONV[1], 1.2):
            for dz in (-0.42, 0.42):
                box(bm, x - 0.03, x + 0.03, 0.0, 0.82, z + dz - 0.03, z + dz + 0.03)

    cv = pc.bm_obj("plant_floor_out_conveyor", conveyors, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(cv, pc.hexc("#4a5a44"))

    def belt(bm):
        for a, b in zip(PRESS_X[:-1], PRESS_X[1:]):
            box(bm, a + 1.6, b - 1.6, 0.85, 0.87, z - 0.3, z + 0.3)
        box(bm, CONV[0], CONV[1] + 0.05, 0.82, 0.86, z - 0.38, z + 0.38)
        box(bm, CONV[0] - 0.05, CONV[1] + 0.1, 0.86, 0.95, z - 0.46, z - 0.42)          # side rails
        box(bm, CONV[0] - 0.05, CONV[1] + 0.1, 0.86, 0.95, z + 0.42, z + 0.46)

    bl = pc.bm_obj("plant_floor_belts", belt, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(bl, C["belt"])
    pc.marker("plant_floor_part_spawn", (CONV[0] + 0.4, 0.87, z), 90.0, parent=root, extras={"note": "brackets ride +x to the conveyor end"})
    pc.marker("plant_floor_conveyor_end", (CONV[1], 0.87, z), 90.0, parent=root)

    # Guarding: welded-wire panels on yellow posts along the back (north) of the line, light curtains at each press.
    def guard_posts(bm):
        x = -19.5
        while x <= 13.6:
            box(bm, x - 0.03, x + 0.03, 0.0, 2.2, z - 2.43, z - 2.37)
            x += 1.5

    gp = pc.bm_obj("plant_floor_guard_posts", guard_posts, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(gp, C["guard"])

    def guard_mesh(bm):
        x = -19.5
        while x < 13.6:
            pc.bm_quad(bm, (x + 0.03, 0.15, z - 2.4), (x + 1.47, 0.15, z - 2.4), (x + 1.47, 2.15, z - 2.4), (x + 0.03, 2.15, z - 2.4), uv_scale=1 / 1.6)
            x += 1.5

    gm = pc.bm_obj("plant_floor_guard_mesh", guard_mesh, [m["mesh"]], parent=root, smooth_angle=None)
    pc.tint(gm, C["guard"])

    # The station: anti-fatigue mat, the tub of finished brackets, the andon stack on its post.
    sx, sz = STATION

    def mat(bm):
        box(bm, sx - 0.5, sx + 0.6, 0.0, 0.018, sz - 0.75, sz + 0.75, bevel=0.008)

    mt = pc.bm_obj("plant_floor_station_mat", mat, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(mt, C["black"])
    pc.marker("plant_floor_station", (sx, 0.0, sz), 90.0, parent=root, extras={"note": "stand spot, facing the conveyor end (-x)"})

    def tub(bm):
        tx, tz = sx + 0.15, sz + 1.25
        box(bm, tx - 0.45, tx + 0.45, 0.12, 0.16, tz - 0.6, tz + 0.6)
        for (a, b, c, d) in ((tx - 0.45, tx + 0.45, tz - 0.6, tz - 0.57), (tx - 0.45, tx + 0.45, tz + 0.57, tz + 0.6),
                             (tx - 0.45, tx - 0.42, tz - 0.6, tz + 0.6), (tx + 0.42, tx + 0.45, tz - 0.6, tz + 0.6)):
            box(bm, a, b, 0.12, 0.82, c, d)
        for (dx, dz) in ((-0.38, -0.52), (0.38, -0.52), (-0.38, 0.52), (0.38, 0.52)):
            box(bm, tx + dx - 0.05, tx + dx + 0.05, 0.0, 0.12, tz + dz - 0.05, tz + dz + 0.05)

    tb = pc.bm_obj("plant_floor_tub", tub, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(tb, pc.hexc("#5a6670"), grime=lambda q: 0.8 + 0.2 * np.clip(q[:, 1] / 0.8, 0, 1))

    ax, az = sx + 0.3, sz - 1.3
    andon = gw.empty("plant_floor_andon", (ax, 0.0, az), root)

    def post(bm):
        gw.bm_cyl(bm, (ax, 0.0, az), (ax, 2.0, az), 0.025, segs=10)
        gw.bm_cyl(bm, (ax, 0.0, az), (ax, 0.02, az), 0.15, segs=16)
        gw.bm_cyl(bm, (ax, 2.44, az), (ax, 2.5, az), 0.07, segs=16)

    ps = pc.bm_obj("plant_floor_andon_post", post, [m["steel"]], parent=root, smooth_angle=40)
    pc.tint(ps, (0.3, 0.3, 0.3))
    for i, k in enumerate(("green", "yellow", "red")):
        def lens(bm, i=i):
            gw.bm_cyl(bm, (ax, 2.0 + i * 0.145, az), (ax, 2.14 + i * 0.145, az), 0.065, segs=18)

        o = pc.bm_obj(f"plant_floor_andon_{k}", lens, [m["andon_" + k]], parent=root, smooth_angle=None)
        reparent(o, andon)

    def board(bm):
        box(bm, 0.6, 3.4, 4.85, 5.85, z + 2.56, z + 2.6)
        for x in (0.9, 3.1):
            gw.bm_cyl(bm, (x, 5.85, z + 2.58), (x, EAVE - 0.15, z + 2.58), 0.006, segs=4)

    bd = pc.bm_obj("plant_floor_line_sign_board", board, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(bd, (0.06, 0.06, 0.07))
    sign = pc.text_object("plant_floor_line_sign", "LINE 4", 0.5, m["plastic"], (2.0, 5.15, z + 2.605), (1, 0, 0), (0, 1, 0), depth=0.01,
                          parent=root)
    pc.tint(sign, pe.C["yellow"])

    # Coworkers and the supervisor's walk (foot level; yaw 0 faces -z).
    pc.marker("plant_floor_coworker_1", (PRESS_X[1] + 0.3, 0.0, z + 1.9), 0.0, parent=root)
    pc.marker("plant_floor_coworker_2", (-19.2, 0.0, z + 1.5), 20.0, parent=root)
    pc.marker("plant_floor_coworker_3", (PRESS_X[3] - 0.4, 0.0, z + 1.9), 0.0, parent=root)
    pc.marker("plant_floor_dale_start", (OFFICE[0] - 0.8, 0.0, -19.4), 6.0, parent=root)
    pc.marker("plant_floor_supervisor_stop", (sx + 0.4, 0.0, sz + 2.4), 10.0, parent=root)


def build_storage(m, root):
    """Die racks and spare dies along the north wall, gaylords and parts bins, a scrap hopper, pallets."""
    def dies(bm):
        for k in range(8):
            x = -20.0 + k * 3.6
            box(bm, x - 1.4, x + 1.4, 0.0, 0.12, BZ1 + 0.6, BZ1 + 2.0)
            for j in range(int(RNG.integers(1, 3))):
                h = RNG.uniform(0.35, 0.6)
                y0 = 0.12 + j * 0.62
                box(bm, x - RNG.uniform(0.6, 1.0), x + RNG.uniform(0.6, 1.0), y0, y0 + h, BZ1 + 0.75, BZ1 + 1.85)

    d = pc.bm_obj("plant_floor_dies", dies, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(d, (0.4, 0.41, 0.42))

    def bins(bm):
        for (x, z) in ((16.0, -31.0), (17.4, -31.0), (-8.0, -42.5), (-6.5, -42.5), (8.0, -42.5), (22.0, -44.0), (22.0, -45.5)):
            box(bm, x - 0.6, x + 0.6, 0.0, 0.13, z - 0.5, z + 0.5)                     # pallet
            box(bm, x - 0.55, x + 0.55, 0.13, 0.95, z - 0.47, z + 0.47)

    b = pc.bm_obj("plant_floor_bins", bins, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(b, np.array([pc.hexc("#2b5a8f"), pc.hexc("#6b6f73"), pc.hexc("#7a5a2e")])[(np.arange(len(b.data.vertices)) // 16) % 3])

    # Behind each press: a chute from the die area down into a scrap tub on skids.
    def scrap_tubs(bm):
        for px in PRESS_X:
            x0, x1, z0, z1 = px - 1.2, px - 0.1, LINE_Z - 2.25, LINE_Z - 1.5
            kit.B(bm, x0 + 0.05, x0 + 0.15, 0.0, 0.1, z0, z1)
            kit.B(bm, x1 - 0.15, x1 - 0.05, 0.0, 0.1, z0, z1)
            kit.B(bm, x0, x1, 0.1, 0.13, z0, z1)
            for (a, b, c, d) in ((x0, x1, z0, z0 + 0.03), (x0, x1, z1 - 0.03, z1), (x0, x0 + 0.03, z0, z1), (x1 - 0.03, x1, z0, z1)):
                kit.B(bm, a, b, 0.13, 0.7, c, d)
            kit.B(bm, x0 - 0.04, x1 + 0.04, 0.66, 0.72, z1 - 0.02, z1 + 0.02)

    h = pc.bm_obj("plant_floor_scrap_tubs", scrap_tubs, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(h, pc.hexc("#3d4240"), grime=lambda q: 0.75 + 0.25 * np.clip(q[:, 1] / 0.7, 0, 1))

    def chutes(bm):
        for px in PRESS_X:
            a, b = (1.06, LINE_Z - 1.0), (0.78, LINE_Z - 1.75)
            x0, x1 = px - 0.9, px - 0.4
            for flip in (False, True):
                q = [(x0, a[0], a[1]), (x1, a[0], a[1]), (x1, b[0], b[1]), (x0, b[0], b[1])]
                pc.bm_quad(bm, *(q[::-1] if flip else q))
                for xs in (x0, x1):
                    q = [(xs, a[0], a[1]), (xs, b[0], b[1]), (xs, b[0] + 0.12, b[1]), (xs, a[0] + 0.12, a[1])]
                    pc.bm_quad(bm, *(q[::-1] if flip else q))

    ch = pc.bm_obj("plant_floor_scrap_chutes", chutes, [m["steel"]], parent=root, smooth_angle=None)
    pc.tint(ch, (0.42, 0.42, 0.41))

    # Spare coils on wooden saddles and banded blank stacks on pallets, north of the coil end of the line.
    def spare_coils(bm):
        for (x, w) in ((-22.6, 0.64), (-20.6, 0.5)):
            kit.coil(bm, x, 0.83, LINE_Z - 5.2, 0.32, 0.78, w, axis="x")
            for dz in (-0.45, 0.45):
                kit.B(bm, x - w / 2 - 0.05, x + w / 2 + 0.05, 0.0, 0.16, LINE_Z - 5.2 + dz - 0.12, LINE_Z - 5.2 + dz + 0.12, mat=2)

    sc = pc.bm_obj("plant_floor_spare_coils", spare_coils, [m["steel"], m["steel"], m["paint"]], parent=root, smooth_angle=40)
    kit.tint_mats(sc, [(0.58, 0.59, 0.6), (0.2, 0.22, 0.25), pc.hexc("#8a6a44")])

    def blanks(bm):
        for (x, n, yaw) in ((-16.8, 240, 0.0), (-15.4, 180, 0.04), (-14.0, 260, -0.03)):
            kit.blank_stack(bm, x, LINE_Z - 5.4, n, yaw=yaw)

    bk = pc.bm_obj("plant_floor_blanks", blanks, [m["steel"], m["steel"], m["paint"]], parent=root, smooth_angle=None)
    kit.tint_mats(bk, [(0.62, 0.63, 0.64), (0.2, 0.22, 0.25), pc.hexc("#8a6a44")])


# ---------------------------------------------------------------------------
# Supervisor's office: a block office in the southeast corner under a storage mezzanine, a suspended ceiling,
# carpet tile, a steel desk with a beige CRT, keyboard and phone, the envelope, three chairs, the window's blind
# ---------------------------------------------------------------------------
DESK_Y = 0.76
MEZZ = (18.5, BX1, BZ0, OFFICE[3] - 0.05, 3.0)    # x0, x1, z0, z1 (north edge), deck top


def carpet_image(size=512, seed=91):
    """Commercial carpet tile, 0.5 m tiles laid quarter-turn: blue-gray loop pile with a faint stripe."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    pile = gw.fbm((size, size), 160, seed, 2, periodic=True)
    q = ((xx >= 0.5).astype(int) + (yy >= 0.5).astype(int)) % 2
    stripe = np.where(q == 0, np.sin(xx * math.pi * 64), np.sin(yy * math.pi * 64)) * 0.5 + 0.5
    seam = ((np.abs(xx - 0.5) < 0.004) | (np.abs(yy - 0.5) < 0.004) | (xx < 0.004) | (yy < 0.004)).astype(np.float32)
    wear = gw.fbm((size, size), 3, seed + 1, 3, periodic=True)
    v = 0.3 + 0.07 * pile + 0.03 * stripe - 0.05 * seam + 0.04 * (wear - 0.5)
    col = np.stack([v * 0.82, v * 0.88, v * 1.0], -1)
    nrm = gw.height_to_normal(0.0006 * pile + 0.0003 * stripe - 0.0008 * seam, 1.0)
    return col.astype(np.float32), nrm


def build_office(m, root):
    global DESK_Y
    x0, x1, z0, z1 = OFFICE
    door_z = OFFICE_DOOR_Z        # hinge on the west wall; the leaf swings in toward the north end
    win = (z0 - 0.6, z0 - 2.2)    # window in the west wall, sill 1.0, head 2.1
    ceil = 2.6

    def walls(bm):
        t = 0.15
        box(bm, x0, x1, 0.0, OFFICE_H, z1 - t, z1)
        # West wall: around the door (0.95 m) and the window.
        box(bm, x0 - t, x0, 0.0, OFFICE_H, z0, win[0])
        box(bm, x0 - t, x0, 0.0, 1.0, win[0], win[1])
        box(bm, x0 - t, x0, 2.1, OFFICE_H, win[0], win[1])
        box(bm, x0 - t, x0, 0.0, OFFICE_H, win[1], door_z + 0.03)
        box(bm, x0 - t, x0, 2.13, OFFICE_H, door_z + 0.03, door_z - 0.95)
        box(bm, x0 - t, x0, 0.0, OFFICE_H, door_z - 0.95, z1 - t)

    w = pc.bm_obj("plant_floor_office_walls", walls, [m["cmu"]], parent=root, smooth_angle=None)
    pc.tint(w, C["office"], grime=lambda q: pc.ground_dirt(q, height=0.5, strength=0.3))

    def lid(bm):
        box(bm, x0 - 0.15, x1, OFFICE_H, OFFICE_H + 0.1, z0, z1 - 0.15)

    ld = pc.bm_obj("plant_floor_office_lid", lid, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(ld, (0.82, 0.81, 0.78))

    def glass(bm):
        box(bm, x0 - 0.08, x0 - 0.074, 1.0, 2.1, win[1], win[0])

    pc.bm_obj("plant_floor_office_window", glass, [m["glass"]], parent=root, smooth_angle=None)
    pe.door_leaf(m, "plant_floor_office_door", (x0 - 0.075, 0.0, door_z), 0.914, 2.134, 0.0, 90.0, root, lite=(0.15, 0.35, 1.05, 1.85),
                 color=pe.C["door"], swing=90.0)

    # Suspended ceiling (2 x 4 tiles in a white grid), the troffer set into it, carpet tile, vinyl base.
    def ceiling(bm):
        q = ((x0, ceil, z1), (x1, ceil, z1), (x1, ceil, z0), (x0, ceil, z0))
        pc.bm_quad(bm, *q, uv_scale=1 / 1.2192)
        pc.bm_quad(bm, *q[::-1], uv_scale=1 / 1.2192)

    pc.bm_obj("plant_floor_office_ceiling", ceiling, [m["ceiling"]], parent=root, smooth_angle=None)

    def ceiling_light(bm):
        box(bm, 23.5, 24.7, ceil - 0.012, ceil - 0.004, -18.1, -18.7)

    pc.bm_obj("plant_floor_office_troffer", ceiling_light, [m["troffer"]], parent=root, smooth_angle=None)
    pc.marker("plant_floor_office_light", (24.1, ceil - 0.15, -18.4), 0.0, parent=root)
    col, nrm = carpet_image()
    carpet = gw.pbr_material("pf_carpet", color=gw.np_image("pf_carpet_color", col), normal=gw.np_image("pf_carpet_normal", nrm, "Non-Color"),
                             roughness=0.95)

    def floor_(bm):
        q = ((x0, 0.004, z1), (x1, 0.004, z1), (x1, 0.004, z0), (x0, 0.004, z0))
        pc.bm_quad(bm, *q, uv_scale=1.0)
        pc.bm_quad(bm, *q[::-1], uv_scale=1.0)

    pc.bm_obj("plant_floor_office_carpet", floor_, [carpet], parent=root, smooth_angle=None)

    def base(bm):
        for (a, b, c, d) in ((x0, x1, z1, z1 + 0.005), (x0, x1, z0 - 0.005, z0), (x1 - 0.005, x1, z1, z0), (x0, x0 + 0.005, z1, door_z - 0.95),
                             (x0, x0 + 0.005, door_z + 0.03, z0)):
            box(bm, a, b, 0.0, 0.1, c, d)

    bs = pc.bm_obj("plant_floor_office_base", base, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(bs, (0.05, 0.05, 0.05))

    # Steel tanker desk (Poly Haven metal_office_desk), its long side along z; the supervisor behind it on the east.
    dx, dz = 24.4, -18.45
    dk = gw.import_ph_model("metal_office_desk", "plant_floor_office_desk", res="1k", tex_size=1024, parent=root, loc=(dx, 0.0, dz), yaw_deg=90.0)
    bpy.context.view_layer.update()
    DESK_Y = max((dk.matrix_world @ v.co).z for v in dk.data.vertices)
    # Tone down the tanker desk top albedo to realistic mid-tone laminate/steel and raise roughness so troffer glare
    # does not wash out the white envelope (swap in fresh packed images so glTF exports the updated channels).
    for dm in dk.data.materials:
        if not dm or not dm.node_tree:
            continue
        for node in dm.node_tree.nodes:
            if node.type != "TEX_IMAGE" or not node.image:
                continue
            im = node.image
            w_im, h_im = im.size[0], im.size[1]
            arr = np.empty(len(im.pixels), dtype=np.float32)
            im.pixels.foreach_get(arr)
            px = arr.reshape(h_im, w_im, 4)
            if "nor" in im.name:
                continue
            elif "diff" in im.name:
                lum = px[:, :, 0] * 0.3 + px[:, :, 1] * 0.59 + px[:, :, 2] * 0.11
                gain = np.where(lum > 0.42, 0.74, 0.92)[:, :, None]
                rgb = np.clip(px[:, :, :3] * gain * np.array([0.96, 0.99, 0.95], dtype=np.float32), 0.0, 1.0)
                node.image = gw.np_image("pf_desk_diff_toned", rgb, "sRGB")
            elif "rough" in im.name:
                orm = px[:, :, :3].copy()
                orm[:, :, 1] = np.clip(orm[:, :, 1] * 0.35 + 0.62, 0.72, 0.92)
                orm[:, :, 2] = np.minimum(orm[:, :, 2], 0.12)
                node.image = gw.np_image("pf_desk_orm_toned", orm, "Non-Color")

    # Beige CRT monitor on the desk's north corner, angled toward the supervisor and HR, well clear of Roger's sightline to Linda.
    cx, cz, y = dx - 0.02, dz - 0.62, DESK_Y
    F = kit.Frame(cx, cz, -0.68)

    def crt(bm):
        F.cyl(bm, (0.0, y, 0.0), (0.0, y + 0.03, 0.0), 0.14, 0, segs=20)
        F.box(bm, -0.05, 0.05, y + 0.03, y + 0.09, -0.09, 0.09, 0)
        F.box(bm, -0.02, 0.06, y + 0.07, y + 0.43, -0.205, 0.205, 0, bevel=0.015, segs=2)          # bezel
        F.box(bm, -0.36, -0.02, y + 0.1, y + 0.4, -0.175, 0.175, 0, bevel=0.03, segs=2)            # tube housing
        F.box(bm, -0.42, -0.3, y + 0.15, y + 0.34, -0.11, 0.11, 0, bevel=0.02, segs=2)
        for k in range(6):
            F.box(bm, -0.3 + k * 0.04, -0.285 + k * 0.04, y + 0.401, y + 0.404, -0.12, 0.12, 1)       # vents
        F.box(bm, 0.06, 0.065, y + 0.085, y + 0.105, 0.12, 0.17, 1)                                 # controls
        F.cyl(bm, (0.06, y + 0.095, 0.185), (0.066, y + 0.095, 0.185), 0.007, 2, segs=8)          # power LED
        # Keyboard with key rows, the mouse on its pad, tucked cleanly on the north side of the desk.
        K = kit.Frame(cx + 0.23, cz + 0.24, -0.68)
        K.box(bm, -0.085, 0.085, y, y + 0.03, -0.23, 0.23, 0, bevel=0.006)
        for r in range(5):
            K.box(bm, -0.07 + r * 0.03, -0.047 + r * 0.03, y + 0.03, y + 0.042 - r * 0.002, -0.21, 0.13, 1)
        K.box(bm, -0.07, 0.05, y + 0.03, y + 0.04, 0.15, 0.21, 1)
        Mo = kit.Frame(cx + 0.34, cz - 0.06, -0.68)
        Mo.box(bm, -0.11, 0.11, y, y + 0.003, -0.09, 0.09, 3)
        Mo.box(bm, -0.05, 0.05, y + 0.003, y + 0.035, -0.03, 0.03, 0, bevel=0.012, segs=2)
        gw.bm_tube(bm, [Mo.p(-0.05, y + 0.01, 0.0), Mo.p(-0.12, y + 0.004, 0.06), K.p(-0.1, y + 0.004, -0.22), F.p(-0.3, y + 0.004, -0.18)],
                   0.003, mat=3, segs=4)

    cr = pc.bm_obj("plant_floor_office_crt", crt, [m["plastic"], m["plastic"], m["led_green"], m["plastic"]], parent=root, smooth_angle=30)
    kit.tint_mats(cr, [pc.hexc("#cfc6ae"), pc.hexc("#8a8473"), (1, 1, 1), (0.04, 0.04, 0.05)])

    def screen(bm):
        F.box(bm, 0.06, 0.07, y + 0.11, y + 0.39, -0.17, 0.17, 0, bevel=0.004)

    pc.bm_obj("plant_floor_office_crt_screen", screen, [m["lcd"]], parent=root, smooth_angle=None)

    # Desk phone tucked on the north-west edge beside the CRT, keeping the center desk clear for Linda and the envelope.
    P = kit.Frame(dx - 0.28, dz - 0.78, math.pi)

    def phone(bm):
        P.box(bm, -0.1, 0.1, y, y + 0.045, -0.11, 0.11, 0, bevel=0.01)
        P.box(bm, -0.02, 0.1, y + 0.045, y + 0.07, -0.11, 0.11, 0, bevel=0.01)
        for r in range(4):
            for c in range(3):
                P.box(bm, -0.075 + r * 0.022, -0.06 + r * 0.022, y + 0.045, y + 0.052, -0.02 + c * 0.024, -0.006 + c * 0.024, 1)
        P.box(bm, 0.0, 0.07, y + 0.07, y + 0.1, -0.1, 0.06, 0, bevel=0.012, segs=2)
        for zz in (-0.1, 0.06):
            P.box(bm, -0.005, 0.075, y + 0.06, y + 0.11, zz - 0.02, zz + 0.02, 0, bevel=0.01)
        pts = [P.p(0.03 + 0.012 * math.cos(t), y + 0.02 + 0.012 * math.sin(t), -0.13 - 0.004 * t) for t in np.linspace(0, 14 * math.pi, 90)]
        gw.bm_tube(bm, [P.p(0.03, y + 0.07, -0.1)] + pts + [P.p(0.0, y + 0.03, -0.12)], 0.0025, mat=0, segs=4)

    ph = pc.bm_obj("plant_floor_office_phone", phone, [m["plastic"], m["plastic"]], parent=root, smooth_angle=30)
    kit.tint_mats(ph, [(0.03, 0.03, 0.035), (0.25, 0.25, 0.26)])

    # Chairs: the supervisor's on the east, the player's on the west, HR's at the corner.
    for name, (cx_, cz_, yaw) in (("plant_floor_office_chair_supervisor", (dx + 0.75, dz, 90.0)),
                                  ("plant_floor_office_chair_player", (dx - 0.85, dz, -90.0)),
                                  ("plant_floor_office_chair_hr", (dx + 0.7, dz + 1.05, 35.0))):
        def ch(bm, cx_=cx_, cz_=cz_, yaw=yaw):
            pe.chair(bm, cx_, cz_, math.radians(yaw))

        fr = pc.bm_obj(name + "_frame", ch, [m["steel"]], parent=root, smooth_angle=40)
        pc.tint(fr, (0.35, 0.35, 0.35))
        c, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))

        def seat(bm, cx_=cx_, cz_=cz_, c=c, s_=s_):
            gw.bm_box(bm, (cx_, 0.455, cz_), (0.46, 0.05, 0.46), bevel=0.012, segs=1, uv_scale=1.0)
            gw.bm_box(bm, (cx_ + s_ * 0.22, 0.72, cz_ + c * 0.22), (0.44 * abs(c) + 0.05 * abs(s_), 0.3, 0.44 * abs(s_) + 0.05 * abs(c)),
                      bevel=0.012, segs=1, uv_scale=1.0)

        st = pc.bm_obj(name + "_seat", seat, [m["plastic"]], parent=root, smooth_angle=None)
        pc.tint(st, pc.hexc("#4b4f3e"))
        mk = pc.marker(name, (cx_, 0.0, cz_), yaw, parent=root, extras={"seatY": 0.48})
        reparent(fr, mk)
        reparent(st, mk)
        if name.endswith("_supervisor"):
            # His canvas work coat hung over the back: folded over the top rail, front and back panels, a sleeve.
            def coat(bm, cx_=cx_, cz_=cz_):
                bx_ = cx_ + 0.245
                gw.bm_cyl(bm, (bx_, 0.88, cz_ - 0.24), (bx_, 0.88, cz_ + 0.24), 0.035, segs=10)          # fold over the rail
                gw.bm_box(bm, (bx_ - 0.035, 0.72, cz_), (0.025, 0.32, 0.46), rot=Euler((0, 0.08, 0)).to_matrix(), bevel=0.008, segs=1, uv_scale=1.0)
                gw.bm_box(bm, (bx_ + 0.045, 0.6, cz_), (0.025, 0.56, 0.5), rot=Euler((0, -0.1, 0)).to_matrix(), bevel=0.01, segs=1, uv_scale=1.0)
                for s2 in (-1, 1):
                    gw.bm_tube(bm, [(bx_ + 0.02, 0.86, cz_ + s2 * 0.24), (bx_ + 0.06, 0.62, cz_ + s2 * 0.29), (bx_ + 0.07, 0.38, cz_ + s2 * 0.27),
                                    (bx_ + 0.06, 0.3, cz_ + s2 * 0.25)], 0.048, segs=10)
                gw.bm_box(bm, (bx_ + 0.0, 0.915, cz_), (0.11, 0.03, 0.2), bevel=0.01, segs=1, uv_scale=1.0)                # collar

            ct = pc.bm_obj("plant_floor_office_coat", coat, [m["paint"]], parent=root, smooth_angle=40)
            pc.tint(ct, pc.hexc("#7a5a32"), grime=lambda q: 0.8 + 0.2 * np.clip((q[:, 1] - 0.3) / 0.6, 0, 1))
            reparent(ct, mk)
    pc.marker("plant_floor_linda", (dx + 0.7, 0.0, dz + 1.05), 35.0, parent=root, extras={"note": "HR (Linda), seated in the HR chair"})

    # The #10 window envelope from Personnel, address up, turned toward the player's chair.
    def env(bm):
        box(bm, -0.1205, 0.1205, 0.0, 0.0015, -0.0525, 0.0525)

    ev = pc.bm_obj("plant_floor_envelope", env, [m["paper"]], parent=root, smooth_angle=None)
    pc.tint(ev, pc.hexc("#f3f0e6"))
    ev.location = gw.g2b(dx - 0.22, DESK_Y + 0.001, dz + 0.1)
    bpy.context.view_layer.update()
    ev.rotation_euler = (0.0, 0.0, math.radians(-90.0))

    def env_window(bm):
        box(bm, -0.04, 0.075, 0.0016, 0.0018, -0.03, 0.005)

    ew = pc.bm_obj("plant_floor_envelope_window", env_window, [m["paper"]], parent=ev, smooth_angle=None)
    pc.tint(ew, pc.hexc("#d9dcd8"))
    for k, (txt, size, xt, zt, col) in enumerate((("HALVORSEN STAMPING, INC.", 0.0072, -0.112, -0.041, "#1f2a44"),
                                                   ("PERSONNEL DEPARTMENT", 0.005, -0.112, -0.032, "#1f2a44"),
                                                   ("4100 INDUSTRIAL DR.", 0.0045, -0.112, -0.025, "#1f2a44"),
                                                   ("PERSONAL AND CONFIDENTIAL", 0.0068, -0.112, 0.035, "#9a1c16"))):
        t = pc.text_object(f"plant_floor_envelope_text_{k}", txt, size, m["plastic"], (xt, 0.0019, zt), (1, 0, 0), (0, 0, -1), depth=0.0,
                           align="LEFT", parent=ev)
        pc.tint(t, pc.hexc(col))
    pc.marker("plant_floor_badge_drop", (dx - 0.2, DESK_Y + 0.001, dz - 0.15), 90.0, parent=root)

    # File cabinet in the northeast corner, drawers to the west.
    def cabinet(bm):
        cxa, cza = 25.5, z1 + 0.6
        box(bm, cxa - 0.36, cxa + 0.36, 0.0, 1.33, cza - 0.19, cza + 0.19, bevel=0.006)
        for k in range(4):
            yb = 0.06 + k * 0.315
            box(bm, cxa - 0.362, cxa - 0.36, yb, yb + 0.3, cza - 0.18, cza + 0.18)
            box(bm, cxa - 0.375, cxa - 0.362, yb + 0.21, yb + 0.23, cza - 0.06, cza + 0.06)
            box(bm, cxa - 0.364, cxa - 0.362, yb + 0.24, yb + 0.27, cza - 0.04, cza + 0.04)

    fc = pc.bm_obj("plant_floor_office_file_cabinet", cabinet, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(fc, pc.hexc("#8c9086"))

    # Corkboard of postings behind the supervisor (east wall): a wood frame, notices pinned at angles.
    def cork(bm):
        box(bm, x1 - 0.02, x1, 1.2, 1.9, -18.4, -17.2)

    ck = pc.bm_obj("plant_floor_office_corkboard", cork, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(ck, pe.C["cork"])

    def cork_frame(bm):
        for (a, b) in ((1.17, 1.2), (1.9, 1.93)):
            box(bm, x1 - 0.03, x1, a, b, -18.43, -17.17)
        for zz in (-17.17, -18.43):
            box(bm, x1 - 0.03, x1, 1.17, 1.93, zz - 0.015, zz + 0.015)

    cf_ = pc.bm_obj("plant_floor_office_corkboard_frame", cork_frame, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(cf_, pc.hexc("#8a6a44"))
    rng = np.random.default_rng(1022)

    def notices(bm):
        for (zc, yc, w_, h) in ((-17.45, 1.62, 0.216, 0.279), (-17.75, 1.5, 0.216, 0.279), (-18.05, 1.65, 0.2, 0.15), (-18.2, 1.38, 0.15, 0.2),
                                (-17.5, 1.33, 0.14, 0.1), (-17.95, 1.33, 0.18, 0.12)):
            a = rng.uniform(-0.08, 0.08)
            gw.bm_box(bm, (x1 - 0.024, yc, zc), (0.002, h, w_), rot=Euler((a, 0, 0)).to_matrix(), uv_scale=1.0)

    nt_ = pc.bm_obj("plant_floor_office_notices", notices, [m["paper"]], parent=root, smooth_angle=None)
    v = pc.world_verts(nt_)
    pc.tint(nt_, np.array([pc.hexc("#f2efe6"), pc.hexc("#f4e9a6"), pc.hexc("#f2efe6"), pc.hexc("#f3c9d0"), pc.hexc("#f2efe6"), pc.hexc("#d8ecd0")])
            [(np.arange(len(v)) // 8) % 6])
    for k, (txt, zc, yc) in enumerate((("OVERTIME SIGN-UP", -17.45, 1.72), ("FIRST AID", -18.05, 1.69), ("LINE 4 SCHEDULE", -17.75, 1.6))):
        t = pc.text_object(f"plant_floor_office_notice_{k}", txt, 0.016, m["plastic"], (x1 - 0.026, yc, zc), (0, 0, 1), (0, 1, 0), depth=0.0, parent=root)
        pc.tint(t, (0.05, 0.05, 0.05))

    # Venetian blind in the window, two thirds down, slats tilted half open.
    def blind(bm):
        xb_ = x0 + 0.04
        box(bm, xb_ - 0.03, xb_ + 0.03, 2.08, 2.13, win[1] - 0.02, win[0] + 0.02)
        y_ = 2.05
        while y_ > 1.38:
            gw.bm_box(bm, (xb_, y_, (win[0] + win[1]) / 2), (0.025, 0.0012, abs(win[0] - win[1]) + 0.02), rot=Euler((0, 0.6, 0)).to_matrix(),
                      uv_scale=1.0)
            y_ -= 0.024
        box(bm, xb_ - 0.015, xb_ + 0.015, 1.35, 1.37, win[1] - 0.01, win[0] + 0.01)
        for zz in (win[0] - 0.3, (win[0] + win[1]) / 2, win[1] + 0.3):
            gw.bm_cyl(bm, (xb_, 2.08, zz), (xb_, 1.37, zz), 0.0012, segs=4)

    bl = pc.bm_obj("plant_floor_office_blind", blind, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(bl, pc.hexc("#d9d4c4"))

    # Storage mezzanine over the office and a bay west of it: deck on beams, steel columns, railing, a stair up the
    # office's north face, boxes stored on top.
    mx0, mx1, mz0, mz1, my = MEZZ

    def mezz(bm):
        box(bm, mx0, mx1, my - 0.05, my, mz1, mz0)
        for zz in (mz1 + 0.05, -18.4, mz0 - 0.05):
            box(bm, mx0, mx1, my - 0.3, my - 0.05, zz - 0.05, zz + 0.05)
        box(bm, mx0, mx0 + 0.1, my - 0.3, my - 0.05, mz1, mz0)
        box(bm, mx0 + 0.02, mx0 + 0.15, 0.0, my - 0.3, mz1 + 0.02, mz1 + 0.15)
        box(bm, mx0 + 0.02, mx0 + 0.15, 0.0, my - 0.3, mz0 - 0.15, mz0 - 0.02)
        box(bm, mx0 - 0.1, mx0 + 0.25, 0.0, 0.01, mz1 - 0.08, mz1 + 0.25)

    mz = pc.bm_obj("plant_floor_mezzanine", mezz, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(mz, (0.33, 0.34, 0.35))

    sx0, sx1, sw = 22.3, 25.0, 0.9     # stair along the office's north face, rising east

    def rails(bm):
        rz = mz1 - 0.02
        for yy in (my + 0.53, my + 1.07):
            gw.bm_cyl(bm, (mx0, yy, rz), (sx1 - 0.05, yy, rz), 0.021, segs=8)
            gw.bm_cyl(bm, (mx0, yy, rz), (mx0, yy, mz0 + 0.05), 0.021, segs=8)
        for x in np.arange(mx0, sx1, 1.6):
            gw.bm_cyl(bm, (x, my, rz), (x, my + 1.07, rz), 0.021, segs=8)
        for zz in np.arange(rz, mz0, -1.3):
            gw.bm_cyl(bm, (mx0, my, zz), (mx0, my + 1.07, zz), 0.021, segs=8)
        box(bm, mx0, sx1 - 0.05, my, my + 0.1, rz - 0.003, rz + 0.003)
        # Stair stringers, treads and handrails.
        rise = my / (sx1 - sx0)
        for zz in (z1 - 0.06, z1 - sw):
            gw.bm_cyl(bm, (sx0, 0.0, zz), (sx1, my, zz), 0.03, segs=6)
        n = 13
        for k in range(1, n):
            xk = sx0 + (sx1 - sx0) * k / n
            box(bm, xk - 0.12, xk + 0.12, my * k / n - 0.03, my * k / n, z1 - sw + 0.03, z1 - 0.09)
        gw.bm_cyl(bm, (sx0, 0.9, z1 - sw - 0.03), (sx1, my + 0.9, z1 - sw - 0.03), 0.021, segs=8)
        for xk in (sx0 + 0.1, (sx0 + sx1) / 2, sx1 - 0.1):
            yk = (xk - sx0) * rise
            gw.bm_cyl(bm, (xk, yk, z1 - sw - 0.03), (xk, yk + 0.9, z1 - sw - 0.03), 0.021, segs=8)

    rl = pc.bm_obj("plant_floor_mezzanine_rails", rails, [m["guardy"]], parent=root, smooth_angle=40)
    pc.tint(rl, (1, 1, 1))

    def stored(bm):
        for k in range(9):
            bx_ = mx0 + 0.4 + k * 0.75
            h = rng.uniform(0.3, 0.7)
            box(bm, bx_, bx_ + rng.uniform(0.45, 0.65), my, my + h, mz0 - 0.15 - rng.uniform(0.5, 0.7), mz0 - 0.15)
            if k % 2 == 0:
                box(bm, bx_ + 0.05, bx_ + 0.45, my + h, my + h + 0.3, mz0 - 0.65, mz0 - 0.25)

    sb = pc.bm_obj("plant_floor_mezzanine_boxes", stored, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(sb, pc.hexc("#9c7a52"), grime=lambda q: 0.85 + 0.15 * np.sin(q[:, 0] * 7.0))


# ---------------------------------------------------------------------------
# Detail: press hardware, controls and signs; finished brackets and scrap; oil on the floor; the office's papers
# ---------------------------------------------------------------------------
def bracket(bm, c, rot):
    """A stamped steel L bracket with return lip and side stiffening ribs, 150 x 85 x 72 mm in 4 mm steel."""
    m3 = Euler(rot).to_matrix()
    parts = (
        ((0.0, 0.002, 0.0), (0.15, 0.004, 0.085)),           # base mounting flange
        ((-0.073, 0.038, 0.0), (0.004, 0.072, 0.085)),       # vertical flange
        ((0.073, 0.009, 0.0), (0.004, 0.014, 0.085)),        # front return lip
        ((-0.054, 0.022, -0.0405), (0.038, 0.036, 0.004)),   # north stiffening gusset
        ((-0.054, 0.022, 0.0405), (0.038, 0.036, 0.004)),    # south stiffening gusset
    )
    for (off, size) in parts:
        o = m3 @ Vector(gw.g2b(*off))
        gw.bm_box(bm, (c[0] + o.x, c[1] + o.z, c[2] - o.y), size, rot=m3, uv_scale=1.0)


def build_details(m, root):
    z = LINE_Z
    rng = np.random.default_rng(318)

    def hardware(bm):
        for px in PRESS_X:
            # The hydraulic overload pump on the crown's rear with its hoses down the back, the drip pan.
            box(bm, px - 1.35, px - 0.45, 7.1, 7.55, z - 1.15, z - 0.65)
            for k in range(3):
                gw.bm_tube(bm, gw.sag_curve((px - 1.2 + k * 0.3, 7.15, z - 1.15), (px - 1.0 + k * 0.1, 5.4, z - 1.32), 0.3, n=8), 0.018, segs=6)
            box(bm, px - 1.7, px + 1.7, 0.0, 0.05, z - 1.4, z + 1.4)
            # Two-hand control station on its pedestal at the operator's side.
            gw.bm_cyl(bm, (px - 0.55, 0.0, z + 2.05), (px - 0.55, 0.95, z + 2.05), 0.04, segs=8)
            gw.bm_cyl(bm, (px - 0.55, 0.0, z + 2.05), (px - 0.55, 0.02, z + 2.05), 0.22, segs=14)
            box(bm, px - 0.95, px - 0.15, 0.95, 1.12, z + 1.9, z + 2.2)

    hw = pc.bm_obj("plant_floor_press_hardware", hardware, [m["paint"]], parent=root, smooth_angle=30)
    v = pc.world_verts(hw)
    gray, blue = np.array(pc.hexc("#6d7275")), np.array(C["press"])
    pc.tint(hw, np.where(((v[:, 1] > 6.9) | (v[:, 1] < 0.06))[:, None], gray[None, :], blue[None, :]))

    cab = pc.bm_obj("plant_floor_press_cabinets", lambda bm: [kit.press_cabinet(bm, px, z) for px in PRESS_X],
                    [m["paint"], m["steel"], m["plastic"], m["paint"], m["paint"]], parent=root, smooth_angle=30)
    kit.tint_mats(cab, [pc.hexc("#8f938d"), (0.5, 0.51, 0.52), (0.08, 0.08, 0.09), pc.hexc("#c8271e"), pc.hexc("#e2b51c")],
                  grime=lambda q: pc.ground_dirt(q, height=0.6, strength=0.3))

    # Two green palm buttons and the red emergency stop between them.
    def palms(bm):
        for px in PRESS_X:
            for dx in (-0.75, -0.35):
                gw.bm_cyl(bm, (px + dx, 1.12, z + 2.05), (px + dx, 1.17, z + 2.05), 0.045, segs=14)

    bt = pc.bm_obj("plant_floor_press_buttons", palms, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(bt, pc.hexc("#2f8a3c"))

    def estops(bm):
        for px in PRESS_X:
            gw.bm_cyl(bm, (px - 0.55, 1.12, z + 2.12), (px - 0.55, 1.19, z + 2.12), 0.03, segs=12)

    es = pc.bm_obj("plant_floor_press_estops", estops, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(es, pc.hexc("#c8271e"))

    # Danger signs on the uprights, hearing protection on the columns facing the line.
    for k, px in enumerate(PRESS_X):
        pe.sign_plate(m, f"plant_floor_press_{k + 1}_danger", (px + 1.28, 3.0, z + 1.16), (0.0, 1.0), 0.42, 0.3, pe.C["white"],
                      ["DANGER", "KEEP HANDS", "OUT OF DIE"], pe.C["red"], root, sizes=[0.06, 0.035, 0.035])
    for x in (-13.0, 0.0, 13.0):
        pe.sign_plate(m, f"plant_floor_hearing_{int(x + 13)}", (x, 2.2, -26.0 - 0.19), (0.0, -1.0), 0.45, 0.35, pe.C["blue"],
                      ["HEARING", "PROTECTION", "REQUIRED"], pe.C["white"], root, sizes=[0.055, 0.05, 0.05])

    # Finished brackets: two full tubs waiting for the forklift beside the station, and the scrap hopper's offal.
    def tubs(bm):
        for tz in (z + 2.7, z + 3.9):
            tx = 21.7
            box(bm, tx - 0.45, tx + 0.45, 0.12, 0.16, tz - 0.6, tz + 0.6)
            for (a, b, c, d) in ((tx - 0.45, tx + 0.45, tz - 0.6, tz - 0.57), (tx - 0.45, tx + 0.45, tz + 0.57, tz + 0.6),
                                 (tx - 0.45, tx - 0.42, tz - 0.6, tz + 0.6), (tx + 0.42, tx + 0.45, tz - 0.6, tz + 0.6)):
                box(bm, a, b, 0.12, 0.82, c, d)

    tb = pc.bm_obj("plant_floor_full_tubs", tubs, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(tb, pc.hexc("#5a6670"))

    def parts(bm):
        for tz in (z + 2.7, z + 3.9):
            for j in range(90):
                h = 0.17 + 0.62 * (j / 90.0) + rng.normal(0, 0.03)
                c = (21.7 + rng.uniform(-0.33, 0.33), min(h, 0.8 - 0.05 * abs(rng.normal())), tz + rng.uniform(-0.48, 0.48))
                bracket(bm, c, tuple(rng.uniform(0, 6.28, 3)))
        for px in PRESS_X:
            for j in range(40):
                c = (px - 0.65 + rng.uniform(-0.45, 0.45), 0.2 + 0.3 * (j / 40.0) + rng.uniform(0, 0.08), z - 1.88 + rng.uniform(-0.28, 0.28))
                gw.bm_box(bm, c, (rng.uniform(0.04, 0.2), 0.003, rng.uniform(0.03, 0.12)), rot=Euler(tuple(rng.uniform(0, 6.28, 3))).to_matrix(),
                          uv_scale=1.0)
        # On the transfers: flat blanks after press 1, then the bracket taking shape.
        for i, (a, b) in enumerate(zip(PRESS_X[:-1], PRESS_X[1:])):
            for x in np.arange(a + 2.0, b - 1.7, 0.85):
                if i == 0:
                    gw.bm_box(bm, (x, 0.872, z + rng.uniform(-0.05, 0.05)), (0.16, 0.003, 0.17), rot=Euler((0, 0, rng.uniform(-0.1, 0.1))).to_matrix(),
                              uv_scale=1.0)
                else:
                    bracket(bm, (x, 0.8715, z + rng.uniform(-0.05, 0.05)), (0.0, 0.0, rng.uniform(-0.1, 0.1)))

    pt = pc.bm_obj("plant_floor_finished_parts", parts, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(pt, (0.52, 0.54, 0.56))

    # Oil on the slab around each press and where the forklifts turn.
    oil = gw.pbr_material("pl_oil_stain", color=gw.np_image("pf_oil_color", pl.oil_atlas(512)), roughness=0.3, alpha=True)

    def stains(bm):
        uv = bm.loops.layers.uv.verify()
        spots = [(px + rng.uniform(-2.0, 2.0), z + rng.uniform(-1.8, 1.8), rng.uniform(0.5, 1.4)) for px in PRESS_X for _ in range(4)]
        spots += [(rng.uniform(-20, 20), z + rng.choice([-1, 1]) * rng.uniform(5, 9), rng.uniform(0.6, 1.6)) for _ in range(14)]
        for (x, zz, sz) in spots:
            k = int(rng.integers(0, 4))
            u0, v0 = (k % 2) * 0.5, (k // 2) * 0.5
            f = pc.bm_quad(bm, (x - sz, 0.004, zz + sz), (x + sz, 0.004, zz + sz), (x + sz, 0.004, zz - sz), (x - sz, 0.004, zz - sz))
            for lp, (uu, vv) in zip(f.loops, ((u0, v0), (u0 + 0.5, v0), (u0 + 0.5, v0 + 0.5), (u0, v0 + 0.5))):
                lp[uv].uv = (uu, vv)

    pc.bm_obj("plant_floor_oil_stains", stains, [oil], parent=root, smooth_angle=None)

    # The bay: a pallet jack, stacked pallets, a workbench with a vise against the north wall.
    def bay(bm):
        for k in range(6):
            box(bm, -24.5, -23.3, k * 0.14, k * 0.14 + 0.13, -30.0, -29.0)
        box(bm, 6.0, 8.4, 0.0, 0.9, BZ1 + 0.3, BZ1 + 1.0)
        box(bm, 6.0, 8.4, 0.88, 0.94, BZ1 + 0.25, BZ1 + 1.05)
        box(bm, 7.6, 7.85, 0.94, 1.1, BZ1 + 0.95, BZ1 + 1.1)
        # Pallet jack: forks, the pump and its handle.
        box(bm, 15.0, 16.15, 0.03, 0.08, -42.45, -42.3)
        box(bm, 15.0, 16.15, 0.03, 0.08, -41.9, -41.75)
        box(bm, 16.15, 16.45, 0.0, 0.35, -42.45, -41.75)
        gw.bm_cyl(bm, (16.3, 0.35, -42.1), (16.85, 1.25, -42.1), 0.02, segs=6)

    by = pc.bm_obj("plant_floor_bay_gear", bay, [m["paint"]], parent=root, smooth_angle=None)
    v = pc.world_verts(by)
    pc.tint(by, np.where((v[:, 0] < -20)[:, None], np.array(pc.hexc("#8a6a44"))[None, :],
                         np.where((v[:, 0] > 14)[:, None], np.array(pc.hexc("#c8271e"))[None, :], np.array(pc.hexc("#5d6458"))[None, :])))

    # The office: October's calendar and a clock on the north wall, papers and a mug on the desk, a clipboard.
    x0, x1, oz0, oz1 = OFFICE
    dx, dz = 24.4, -18.45

    def papers(bm):
        box(bm, 24.55, 24.95, 1.35, 1.9, oz1 + 0.003, oz1 + 0.006)                 # calendar
        for k in range(3):
            gw.bm_box(bm, (dx + 0.1 + k * 0.004, DESK_Y + 0.002 + k * 0.002, dz + 0.05 - k * 0.01), (0.216, 0.002, 0.279),
                      rot=Euler((0, 0, 0.05 * k - 0.04)).to_matrix(), uv_scale=1.0)
        box(bm, x0 + 0.003, x0 + 0.006, 1.25, 1.55, oz0 - 0.22, oz0 - 0.45)          # clipboard sheet

    pp = pc.bm_obj("plant_floor_office_papers", papers, [m["paper"]], parent=root, smooth_angle=None)
    pc.tint(pp, pc.hexc("#ece8dc"))
    cal = pc.text_object("plant_floor_office_calendar_text", "OCTOBER", 0.045, m["plastic"], (24.75, 1.82, oz1 + 0.007), (1, 0, 0), (0, 1, 0),
                         depth=0.0005, parent=root)
    pc.tint(cal, pe.C["red"])

    def grid(bm):
        for r in range(6):
            box(bm, 24.58, 24.92, 1.4 + r * 0.06, 1.402 + r * 0.06, oz1 + 0.007, oz1 + 0.0075)
        for c in range(8):
            box(bm, 24.58 + c * 0.0486, 24.582 + c * 0.0486, 1.4, 1.7, oz1 + 0.007, oz1 + 0.0075)
        gw.bm_cyl(bm, (23.2, 2.2, oz1 + 0.0), (23.2, 2.2, oz1 + 0.04), 0.15, segs=28)  # clock body
        box(bm, x0 + 0.006, x0 + 0.02, 1.53, 1.58, oz0 - 0.25, oz0 - 0.42)           # clipboard clip
        gw.bm_lathe(bm, (dx + 0.28, DESK_Y, dz - 0.22), (0, 1, 0), [(0.0, 0.003), (0.04, 0.0), (0.042, 0.095), (0.037, 0.095), (0.035, 0.01), (0.0, 0.01)], segs=14)

    gd = pc.bm_obj("plant_floor_office_wall_things", grid, [m["plastic"]], parent=root, smooth_angle=40)
    pc.tint(gd, pc.hexc("#2b2b2b"))

    def clock_face(bm):
        gw.bm_cyl(bm, (23.2, 2.2, oz1 + 0.041), (23.2, 2.2, oz1 + 0.043), 0.135, segs=28)

    cf = pc.bm_obj("plant_floor_office_clock_face", clock_face, [m["paper"]], parent=root, smooth_angle=None)
    pc.tint(cf, pe.C["white"])

    def hands(bm):
        # 9:22: the minute hand just past the four, the hour hand a third of the way from nine to ten.
        for (ang, L, w) in ((math.radians(-(22 / 60) * 360), 0.11, 0.008), (math.radians(-((9 + 22 / 60) / 12) * 360), 0.07, 0.012)):
            ex, ey = math.sin(-ang) * L, math.cos(-ang) * L
            gw.bm_cyl(bm, (23.2, 2.2, oz1 + 0.045), (23.2 + ex, 2.2 + ey, oz1 + 0.045), w / 2, segs=4)

    hn = pc.bm_obj("plant_floor_office_clock_hands", hands, [m["plastic"]], parent=root, smooth_angle=None)
    pc.tint(hn, (0.02, 0.02, 0.02))


# ---------------------------------------------------------------------------
# The bay around the line: forklift and racking, the maintenance crib, carts and a tool chest, the production
# board, fans, barrels, the water cooler and wall signs, the die-change crane, air and power drops
# ---------------------------------------------------------------------------
def mesh_quads(bm, quads, cell=0.4):
    """Welded-wire panels: each quad both ways (the mesh material is double-sided), UVs scaled to the grid."""
    for q in quads:
        pc.bm_quad(bm, *q, uv_scale=1.0 / cell)


def build_bay(m, root):
    rng = np.random.default_rng(2010)
    z = LINE_Z

    # Forklift parked facing the rack, forks down.
    F = None

    def fl(bm):
        nonlocal F
        F = kit.forklift(bm, -18.4, -22.6, math.pi)

    fk = pc.bm_obj("plant_floor_forklift", fl, [m["guardy"], m["paint"], m["plastic"], m["steel"], m["amber"], m["plastic"]], parent=root,
                   smooth_angle=35)
    kit.tint_mats(fk, kit.FORKLIFT_TINT, grime=lambda q: 1.0 - 0.25 * np.clip(1.0 - q[:, 1] / 0.5, 0, 1))
    for o in kit.forklift_lettering(m, "plant_floor_forklift", F, root):
        pc.tint(o, (0.9, 0.9, 0.88))

    # Selective rack along the west wall: blue frames, orange beams, wire decks, loads.
    xb, xf, z0, bay = BX0 + 0.15, BX0 + 1.22, BZ0 - 1.0, 2.44
    levels = [1.6, 3.2, 4.8]
    zs = None

    def rack(bm):
        nonlocal zs
        zs = kit.pallet_rack(bm, xf, xb, z0, 4, bay, levels, 5.6)
        for zf in (zs[0], zs[-1]):
            kit.B(bm, xf - 0.12, xf + 0.12, 0.0, 0.6, zf - 0.1, zf + 0.1, 2)

    rk = pc.bm_obj("plant_floor_rack", rack, [m["paint"], m["paint"], m["guardy"]], parent=root, smooth_angle=None)
    kit.tint_mats(rk, [pc.hexc("#2a5d9f"), pc.hexc("#d9581a"), (1, 1, 1)])

    def decks(bm):
        for k in range(4):
            za, zb = zs[k] - 0.04, zs[k + 1] + 0.04
            for yl in levels:
                mesh_quads(bm, [((xf, yl + 0.002, za), (xb, yl + 0.002, za), (xb, yl + 0.002, zb), (xf, yl + 0.002, zb))], cell=0.4)

    dk = pc.bm_obj("plant_floor_rack_decks", decks, [m["mesh"]], parent=root, smooth_angle=None)
    pc.tint(dk, (0.5, 0.5, 0.5))

    def loads(bm):
        for k in range(4):
            for j in range(2):
                zc = zs[k] - 0.04 - bay * (0.25 + 0.5 * j)
                for li, yl in enumerate([0.0] + levels):
                    kind = int(rng.integers(0, 4))
                    xc = (xf + xb) / 2
                    y0 = yl + (0.003 if li else 0.0)
                    # Pallet.
                    for b in range(5):
                        kit.B(bm, xc - 0.6, xc + 0.6, y0 + 0.12, y0 + 0.14, zc - 0.5 + b * 0.24, zc - 0.5 + b * 0.24 + 0.1, 0)
                    for dz in (-0.45, 0.0, 0.45):
                        kit.B(bm, xc - 0.6, xc + 0.6, y0, y0 + 0.12, zc + dz - 0.05, zc + dz + 0.05, 0)
                    if kind == 0:      # cartons, stretch wrapped
                        h = rng.uniform(0.6, 1.1)
                        kit.B(bm, xc - 0.55, xc + 0.55, y0 + 0.14, y0 + 0.14 + h, zc - 0.47, zc + 0.47, 1)
                        kit.B(bm, xf - 0.012, xf - 0.002, y0 + 0.3, y0 + 0.45, zc - 0.12, zc + 0.12, 3)
                    elif kind == 1:    # banded blanks
                        kit.B(bm, xc - 0.45, xc + 0.45, y0 + 0.14, y0 + 0.14 + rng.uniform(0.15, 0.35), zc - 0.4, zc + 0.4, 2)
                    elif kind == 2:    # a coil on its side
                        kit.coil(bm, xc, y0 + 0.14 + 0.5, zc, 0.25, 0.5, 0.45, axis="x")
                    # kind 3: an empty pallet

    ld = pc.bm_obj("plant_floor_rack_loads", loads, [m["paint"], m["plastic"], m["steel"], m["paper"]], parent=root, smooth_angle=40)
    kit.tint_mats(ld, [pc.hexc("#8a6a44"), pc.hexc("#9c7a52"), (0.55, 0.56, 0.57), (0.9, 0.9, 0.88)])
    gw.import_ph_model("hand_truck", "plant_floor_hand_truck", res="1k", tex_size=512, parent=root, loc=(xf + 0.7, 0.0, zs[-1] - 0.6), yaw_deg=70.0)

    # Maintenance crib: wire partition in the southwest, a door and a pass-through counter on its north side.
    cx0, cx1, cz1 = -14.0, -6.0, BZ0 - 4.6
    posts = [(cx0, BZ0 - 0.05), (cx0, BZ0 - 1.55), (cx0, BZ0 - 3.05), (cx0, cz1), (cx1, BZ0 - 0.05), (cx1, BZ0 - 1.55), (cx1, BZ0 - 3.05), (cx1, cz1)]
    posts += [(x, cz1) for x in (-12.5, -11.0, -9.5, -8.55, -7.5)]

    def crib_posts(bm):
        kit.wire_partition(bm, posts, 2.45)
        kit.B(bm, -12.5, -11.0, 1.02, 1.06, cz1 - 0.25, cz1 + 0.05, 1)                     # counter shelf
        for (a, b, c, d) in ((-9.45, -9.4, 0.05, 2.2), (-8.65, -8.6, 0.05, 2.2), (-9.45, -8.6, 2.15, 2.2), (-9.45, -8.6, 0.05, 0.1),
                             (-9.45, -8.6, 1.05, 1.09)):
            kit.B(bm, a, b, c, d, cz1 - 0.02, cz1 + 0.02, 0)                              # door frame
        # Parts bins and boxes on the crib's shelves.
        for x in (-13.4, -12.4):
            for y in (0.12, 0.6, 1.08, 1.56):
                xx = x - 0.4
                while xx < x + 0.35:
                    w = float(rng.choice([0.11, 0.15, 0.2, 0.3]))
                    h = float(rng.uniform(0.1, 0.28))
                    kit.B(bm, xx, xx + w - 0.01, y, y + h, BZ0 - 0.62, BZ0 - 0.2, 2)
                    xx += w
        kit.B(bm, -8.75, -8.68, 1.02, 1.12, cz1 - 0.05, cz1 - 0.015, 1)                    # hasp and padlock
        kit.B(bm, -11.75, -7.75, 0.75, 0.79, BZ0 - 0.85, BZ0 - 0.1, 1)                     # workbench
        for x in (-11.7, -7.8):
            for zz in (BZ0 - 0.8, BZ0 - 0.15):
                kit.B(bm, x - 0.025, x + 0.025, 0.0, 0.75, zz - 0.025, zz + 0.025, 0)

    cp = pc.bm_obj("plant_floor_crib", crib_posts, [m["paint"], m["steel"], m["plastic"]], parent=root, smooth_angle=None)
    v = pc.world_verts(cp)
    bins = np.array([pc.hexc("#2b5a8f"), pc.hexc("#c8271e"), pc.hexc("#9c7a52"), pc.hexc("#e2b51c")])[(np.arange(len(v)) // 24) % 4]
    me = cp.data
    vc = np.ones((len(v), 3), dtype=np.float32)
    for p_ in me.polygons:
        idx = list(p_.vertices)
        vc[idx] = bins[idx] if p_.material_index == 2 else ((pc.hexc("#6d7275") if p_.material_index == 0 else (0.5, 0.5, 0.5)))
    gw.set_vertex_colors(me, vc)

    def crib_mesh(bm):
        q = []
        segs = [((cx0, BZ0 - 0.05), (cx0, cz1)), ((cx1, BZ0 - 0.05), (cx1, cz1)), ((cx0, cz1), (-12.5, cz1)), ((-11.0, cz1), (-9.45, cz1)),
                ((-8.6, cz1), (cx1, cz1))]
        for (a, b) in segs:
            q.append(((a[0], 0.1, a[1]), (b[0], 0.1, b[1]), (b[0], 2.4, b[1]), (a[0], 2.4, a[1])))
        q.append(((-12.5, 0.1, cz1), (-11.0, 0.1, cz1), (-11.0, 1.02, cz1), (-12.5, 1.02, cz1)))
        q.append(((-12.5, 1.55, cz1), (-11.0, 1.55, cz1), (-11.0, 2.4, cz1), (-12.5, 2.4, cz1)))
        q.append(((-9.42, 0.1, cz1), (-8.63, 0.1, cz1), (-8.63, 2.15, cz1), (-9.42, 2.15, cz1)))
        mesh_quads(bm, q)

    cm = pc.bm_obj("plant_floor_crib_mesh", crib_mesh, [m["partition"]], parent=root, smooth_angle=None)
    pc.tint(cm, (0.55, 0.56, 0.55))
    pe.sign_plate(m, "plant_floor_crib_sign", (-10.25, 2.1, cz1 - 0.03), (0.0, -1.0), 1.2, 0.3, pe.C["white"], ["MAINTENANCE CRIB", "AUTHORIZED PERSONNEL ONLY"],
                  pe.C["red"], root, sizes=[0.07, 0.04])
    for k, x in enumerate((-13.4, -12.4)):
        gw.import_ph_model("worn_metal_rack", f"plant_floor_crib_shelf_{k}", res="1k", tex_size=512, parent=root, loc=(x, 0.0, BZ0 - 0.4), yaw_deg=0.0)
    gw.import_ph_model("bench_vice_01", "plant_floor_crib_vise", res="1k", tex_size=512, parent=root, loc=(-8.3, 0.79, BZ0 - 0.45), yaw_deg=90.0)
    gw.import_ph_model("industrial_storage_cart", "plant_floor_storage_cart", res="1k", tex_size=512, parent=root, loc=(-4.6, 0.0, cz1 - 0.9),
                       yaw_deg=10.0)

    # A rolling tool cabinet with its top chest, and a cart, on the south side of the line aisle.
    def cabinet(bm):
        F2 = kit.Frame(-7.4, z + 4.95, math.pi / 2)
        F2.box(bm, -0.23, 0.23, 0.12, 0.98, -0.35, 0.35, 0, bevel=0.01)
        for k in range(6):
            y = 0.2 + k * 0.13
            F2.box(bm, 0.23, 0.24, y, y + 0.11, -0.32, 0.32, 0)
            F2.box(bm, 0.24, 0.26, y + 0.07, y + 0.085, -0.25, 0.25, 1)
        for (dx, dz) in ((-0.18, -0.3), (0.18, -0.3), (-0.18, 0.3), (0.18, 0.3)):
            F2.cyl(bm, (dx, 0.06, dz - 0.02), (dx, 0.06, dz + 0.02), 0.06, 2, segs=10)

    tc = pc.bm_obj("plant_floor_tool_cabinet", cabinet, [m["paint"], m["steel"], m["plastic"]], parent=root, smooth_angle=None)
    kit.tint_mats(tc, [pc.hexc("#b3261e"), (0.6, 0.6, 0.6), (0.03, 0.03, 0.03)])
    gw.import_ph_model("metal_tool_chest", "plant_floor_tool_chest", res="1k", tex_size=512, parent=root, loc=(-7.4, 0.98, z + 4.95), yaw_deg=180.0)
    gw.import_ph_model("tool_cart", "plant_floor_tool_cart", res="1k", tex_size=512, parent=root, loc=(-4.4, 0.0, z + 5.0), yaw_deg=4.0)

    # Production board on a rolling stand by the conveyor end, facing the station.
    bx, bz = 17.3, z + 2.2

    def board_stand(bm):
        for dz in (-0.95, 0.95):
            kit.B(bm, bx - 0.3, bx + 0.3, 0.06, 0.1, bz + dz - 0.03, bz + dz + 0.03, 0)
            kit.B(bm, bx - 0.02, bx + 0.02, 0.1, 2.05, bz + dz - 0.02, bz + dz + 0.02, 0)
            for dx in (-0.27, 0.27):
                gw.bm_cyl(bm, (bx + dx, 0.03, bz + dz - 0.02), (bx + dx, 0.03, bz + dz + 0.02), 0.03, mat=1, segs=8)
        kit.B(bm, bx - 0.025, bx + 0.025, 0.82, 2.0, bz - 0.93, bz + 0.93, 0)
        kit.B(bm, bx + 0.025, bx + 0.03, 0.85, 1.97, bz - 0.9, bz + 0.9, 2)
        kit.B(bm, bx + 0.03, bx + 0.09, 0.8, 0.83, bz - 0.6, bz + 0.6, 0)                 # marker tray
        # Felt eraser and dry-erase markers resting in the tray.
        kit.B(bm, bx + 0.038, bx + 0.082, 0.83, 0.865, bz - 0.42, bz - 0.28, 1)
        for m_off in (-0.12, 0.08, 0.26):
            gw.bm_cyl(bm, (bx + 0.06, 0.84, bz + m_off - 0.065), (bx + 0.06, 0.84, bz + m_off + 0.065), 0.009, mat=1, segs=8)

    bs = pc.bm_obj("plant_floor_production_board", board_stand, [m["steel"], m["plastic"], m["paper"]], parent=root, smooth_angle=None)
    kit.tint_mats(bs, [(0.7, 0.7, 0.7), (0.03, 0.03, 0.03), (0.92, 0.93, 0.93)])

    def board_face(bm):
        uv = bm.loops.layers.uv.verify()
        f = pc.bm_quad(bm, (bx + 0.032, 0.85, bz + 0.9), (bx + 0.032, 0.85, bz - 0.9), (bx + 0.032, 1.97, bz - 0.9), (bx + 0.032, 1.97, bz + 0.9))
        for lp, (uu, vv) in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            lp[uv].uv = (uu, vv)

    pc.bm_obj("plant_floor_production_board_face", board_face, [m["whiteboard"]], parent=root, smooth_angle=None)

    # Fans by the press operators.
    def fans(bm):
        for (x, yaw) in ((-5.6, 0.25), (8.4, 0.25)):
            kit.drum_fan(bm, x, z + 2.55, yaw)

    fn = pc.bm_obj("plant_floor_fans", fans, [m["paint"], m["plastic"]], parent=root, smooth_angle=40)
    kit.tint_mats(fn, [pc.hexc("#5d6458"), (0.05, 0.05, 0.05)])

    def grilles(bm):
        for (x, yaw) in ((-5.6, 0.25), (8.4, 0.25)):
            F3 = kit.Frame(x, z + 2.55, yaw)
            for dx in (-0.18, 0.16):
                # Concentric rings and radial spokes of the wire guard.
                for r in np.arange(0.06, 0.5, 0.055):
                    F3.lathe(bm, (dx, 1.45, 0.0), (1, 0, 0), [(r - 0.004, -0.004), (r + 0.004, -0.004), (r + 0.004, 0.004), (r - 0.004, 0.004),
                                                              (r - 0.004, -0.004)], mat=0, segs=36)
                for k in range(16):
                    a = k * math.pi / 8
                    F3.cyl(bm, (dx, 1.45 + 0.05 * math.sin(a), 0.05 * math.cos(a)), (dx, 1.45 + 0.49 * math.sin(a), 0.49 * math.cos(a)), 0.003, 0, segs=4)

    gr = pc.bm_obj("plant_floor_fan_grilles", grilles, [m["steel"]], parent=root, smooth_angle=None)
    pc.tint(gr, (0.35, 0.36, 0.35))

    # Trash barrels.
    spots = [(-1.95, z + 5.0), (14.4, z + 4.85), (-19.4, z + 4.95), (4.3, BZ0 - 0.5)]

    def barrels(bm):
        for (x, zz) in spots:
            kit.drum(bm, x, zz)

    br = pc.bm_obj("plant_floor_barrels", barrels, [m["paint"], m["plastic"]], parent=root, smooth_angle=40)
    kit.tint_mats(br, [pc.hexc("#2b5a8f"), (0.02, 0.02, 0.02)], grime=lambda q: 0.8 + 0.2 * np.clip(q[:, 1] / 0.9, 0, 1))
    for k, (x, zz) in enumerate(spots):
        t = pc.text_object(f"plant_floor_barrel_text_{k}", "TRASH", 0.075, m["plastic"], (x, 0.5, zz - 0.292), (-1, 0, 0), (0, 1, 0), depth=0.0,
                           parent=root)
        pc.tint(t, (0.85, 0.85, 0.82))

    # Wire baskets of finished brackets between the office and the line.
    bsk = [(24.4, -24.6, 0.0), (24.4, -24.6, 0.98), (24.4, -26.0, 0.0)]

    def baskets(bm):
        for (x, zz, y0) in bsk:
            kit.wire_basket(bm, x, y0, zz, w=1.2, d=1.0, h=0.85)

    bk = pc.bm_obj("plant_floor_baskets", baskets, [m["steel"]], parent=root, smooth_angle=None)
    pc.tint(bk, (0.36, 0.37, 0.38))

    def basket_mesh(bm):
        q = []
        for (x, zz, y0) in bsk:
            a, b, c, d = x - 0.6, x + 0.6, zz - 0.5, zz + 0.5
            y1, y2 = y0 + 0.11, y0 + 0.95
            q += [((a, y1, c), (b, y1, c), (b, y2, c), (a, y2, c)), ((a, y1, d), (b, y1, d), (b, y2, d), (a, y2, d)),
                  ((a, y1, c), (a, y1, d), (a, y2, d), (a, y2, c)), ((b, y1, c), (b, y1, d), (b, y2, d), (b, y2, c))]
        mesh_quads(bm, q, cell=0.3)

    bkm = pc.bm_obj("plant_floor_basket_mesh", basket_mesh, [m["mesh"]], parent=root, smooth_angle=None)
    pc.tint(bkm, (0.36, 0.37, 0.38))

    def basket_parts(bm):
        for (x, zz, y0) in bsk:
            for j in range(110):
                h = y0 + 0.13 + 0.62 * (j / 110.0) + rng.normal(0, 0.03)
                bracket(bm, (x + rng.uniform(-0.52, 0.52), h, zz + rng.uniform(-0.42, 0.42)), tuple(rng.uniform(0, 6.28, 3)))

    bp = pc.bm_obj("plant_floor_basket_parts", basket_parts, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(bp, (0.52, 0.54, 0.56))

    # Water cooler, the hearing protection dispenser and the safety record on the south wall.
    wc = pc.bm_obj("plant_floor_water_cooler", lambda bm: kit.water_cooler(bm, 3.0, BZ0, facing=-1), [m["paint"], m["paint"], m["steel"]],
                   parent=root, smooth_angle=30)
    kit.tint_mats(wc, [pc.hexc("#cfc3a5"), (0.62, 0.63, 0.63), (0.45, 0.45, 0.45)])

    def dispenser(bm):
        kit.B(bm, -2.35, -1.95, 1.2, 1.62, BZ0 - 0.11, BZ0, 0, bevel=0.008)
        kit.B(bm, -2.3, -2.0, 1.3, 1.55, BZ0 - 0.112, BZ0 - 0.1, 1)
        kit.B(bm, -2.2, -2.1, 1.16, 1.2, BZ0 - 0.1, BZ0 - 0.04, 0)

    dp = pc.bm_obj("plant_floor_earplug_dispenser", dispenser, [m["plastic"], m["plastic"]], parent=root, smooth_angle=None)
    kit.tint_mats(dp, [(0.85, 0.85, 0.83), pc.hexc("#e8701a")])
    pe.sign_plate(m, "plant_floor_earplug_sign", (-2.15, 1.85, BZ0 - 0.01), (0.0, -1.0), 0.5, 0.26, pe.C["blue"], ["HEARING", "PROTECTION"],
                  pe.C["white"], root, sizes=[0.06, 0.05])
    pe.sign_plate(m, "plant_floor_safety_record", (6.0, 2.35, BZ0 - 0.01), (0.0, -1.0), 2.0, 0.9, pe.C["white"],
                  ["SAFETY FIRST", "THIS PLANT HAS WORKED", "212", "DAYS WITHOUT A LOST-TIME INJURY"], pc.hexc("#1f6b35"), root,
                  sizes=[0.12, 0.08, 0.2, 0.07])

    # Die-change crane: runway girders on the west column line and the center line, the bridge parked over the
    # die racks, an underhung hoist with its hook block and pendant.
    def crane(bm):
        for x in (-13.0, 0.0):
            kit.B(bm, x - 0.16, x + 0.16, 7.6, 7.63, BZ1 + 0.2, BZ0 - 0.2, 0)
            kit.B(bm, x - 0.008, x + 0.008, 7.63, 8.02, BZ1 + 0.2, BZ0 - 0.2, 0)
            kit.B(bm, x - 0.16, x + 0.16, 8.02, 8.05, BZ1 + 0.2, BZ0 - 0.2, 0)
            kit.B(bm, x - 0.03, x + 0.03, 8.05, 8.11, BZ1 + 0.2, BZ0 - 0.2, 1)
            for zc in (-26.0, -46.0):
                for s in (-1, 1):
                    kit.B(bm, x - 0.18, x + 0.18, 7.4, 7.6, zc + s * 0.17 - 0.3, zc + s * 0.17 + 0.3, 0)
            for zc in (BZ1 + 0.4, BZ0 - 0.4):
                kit.B(bm, x - 0.2, x + 0.2, 7.2, 7.6, zc - 0.2, zc + 0.2, 0)
        bz_ = -51.0
        for s in (-1, 1):
            kit.B(bm, -13.15, 0.15, 8.14, 8.62, bz_ + s * 0.42 - 0.14, bz_ + s * 0.42 + 0.14, 2)
        for x in (-13.0, 0.0):
            kit.B(bm, x - 0.17, x + 0.17, 8.1, 8.5, bz_ - 1.1, bz_ + 1.1, 2)
            for dz in (-0.8, 0.8):
                gw.bm_cyl(bm, (x - 0.12, 8.13, bz_ + dz), (x + 0.12, 8.13, bz_ + dz), 0.1, mat=0, segs=12)
        kit.B(bm, -7.0, -6.2, 7.55, 8.12, bz_ - 0.3, bz_ + 0.3, 2)
        gw.bm_cyl(bm, (-7.0, 7.8, bz_), (-6.2, 7.8, bz_), 0.24, mat=0, segs=18)
        for dz in (-0.06, 0.06):
            gw.bm_cyl(bm, (-6.6, 7.55, bz_ + dz), (-6.6, 5.05, bz_ + dz), 0.008, mat=1, segs=5)
        kit.B(bm, -6.75, -6.45, 4.7, 5.05, bz_ - 0.12, bz_ + 0.12, 2)
        gw.bm_lathe(bm, (-6.6, 4.52, bz_), (0, 0, 1), [(0.07, -0.025), (0.12, -0.025), (0.12, 0.025), (0.07, 0.025), (0.07, -0.025)], mat=0, segs=16)
        gw.bm_cyl(bm, (-6.4, 7.55, bz_ + 0.25), (-6.4, 1.65, bz_ + 0.25), 0.006, mat=3, segs=5)
        kit.B(bm, -6.45, -6.35, 1.3, 1.65, bz_ + 0.2, bz_ + 0.3, 2)

    cr = pc.bm_obj("plant_floor_crane", crane, [m["paint"], m["steel"], m["guardy"], m["plastic"]], parent=root, smooth_angle=None)
    kit.tint_mats(cr, [(0.2, 0.21, 0.22), (0.5, 0.5, 0.5), (1, 1, 1), (0.03, 0.03, 0.03)])
    for s in (-1, 1):
        t = pc.text_object(f"plant_floor_crane_rating_{'n' if s < 0 else 's'}", "10 TON", 0.2, m["plastic"], (-6.6 + (1.5 if s > 0 else -1.5), 8.3,
                           -51.0 + s * 0.561), (s * 1.0, 0, 0), (0, 1, 0), depth=0.004, parent=root)
        pc.tint(t, (0.02, 0.02, 0.02))

    # Shop air: a header along the line's south side with a drop at each pair of presses and the station, each with
    # a filter-regulator, a ball valve, a coupler and a coiled hose; a retractable hose reel over the station.
    hz = z + 3.3

    def air(bm):
        gw.bm_cyl(bm, (-19.5, 6.0, hz), (20.0, 6.0, hz), 0.03, mat=0, segs=10)
        for x in np.arange(-18.0, 19.0, 6.0):
            gw.bm_cyl(bm, (x, 6.03, hz), (x, EAVE - 0.15, hz), 0.006, mat=1, segs=5)
        for x in (-7.25, 0.25, 7.75, 19.9):
            gw.bm_cyl(bm, (x, 6.0, hz), (x, 1.75, hz), 0.016, mat=0, segs=8)
            kit.B(bm, x - 0.05, x + 0.05, 1.6, 1.75, hz - 0.05, hz + 0.05, 1)
            gw.bm_cyl(bm, (x, 1.6, hz), (x, 1.42, hz), 0.035, mat=3, segs=12)
            gw.bm_cyl(bm, (x, 1.7, hz + 0.05), (x, 1.7, hz + 0.08), 0.03, mat=1, segs=12)
            kit.B(bm, x - 0.01, x + 0.09, 1.5, 1.52, hz - 0.01, hz + 0.01, 2)
            gw.bm_cyl(bm, (x, 1.42, hz), (x, 1.3, hz), 0.012, mat=1, segs=8)
            pts = [(x + 0.12 * math.cos(t), 1.25 - 0.012 * t, hz + 0.12 * math.sin(t)) for t in np.linspace(0, 6 * math.pi, 60)]
            gw.bm_tube(bm, [(x, 1.3, hz)] + pts, 0.007, mat=2, segs=5)
        gw.bm_cyl(bm, (19.2, 6.0, z + 1.2), (19.2, 4.6, z + 1.2), 0.006, mat=1, segs=5)
        gw.bm_cyl(bm, (19.05, 4.4, z + 1.2), (19.35, 4.4, z + 1.2), 0.2, mat=4, segs=20)
        gw.bm_tube(bm, [(19.2, 4.2, z + 1.2), (19.2, 3.2, z + 1.1), (19.25, 2.35, z + 1.05)], 0.008, mat=2, segs=5)

    ai = pc.bm_obj("plant_floor_air_drops", air, [m["paint"], m["steel"], m["plastic"], m["glass"], m["guardy"]], parent=root, smooth_angle=40)
    kit.tint_mats(ai, [pc.hexc("#2a6fb0"), (0.55, 0.55, 0.55), pc.hexc("#c8271e"), (1, 1, 1), (1, 1, 1)])

    # Power: a bus duct behind the line with a plug at each press feeding its cabinet.
    def bus(bm):
        kit.B(bm, -20.5, 14.5, 6.45, 6.65, z - 2.5, z - 2.3, 0)
        for x in np.arange(-19.5, 14.0, 4.0):
            gw.bm_cyl(bm, (x, 6.65, z - 2.4), (x, EAVE - 0.15, z - 2.4), 0.006, mat=1, segs=5)
        for px in PRESS_X:
            kit.B(bm, px + 1.05, px + 1.4, 6.05, 6.45, z - 2.5, z - 2.25, 0)
            gw.bm_cyl(bm, (px + 1.2, 6.05, z - 2.1), (px + 1.2, 5.8, z - 2.1), 0.026, mat=1, segs=8)

    bu = pc.bm_obj("plant_floor_bus_duct", bus, [m["paint"], m["steel"]], parent=root, smooth_angle=None)
    kit.tint_mats(bu, [pc.hexc("#8f938d"), (0.5, 0.5, 0.5)])


# ---------------------------------------------------------------------------
# The all-hands, in the open aisle south of the office (6 m from its door, where Dale walks Roger next): the plant
# manager on two stacked 48 x 40 in pallets facing west, the crew in a loose half-circle 3.5 to 5 m in front of
# him, the player at its back edge. Names agreed with epi-story.
STAGE = (19.5, -24.0)
PALLET_H = 0.138                    # 3/4 in deck boards on 4 in stringers


def allhands_marks():
    """Crowd marks: (name, x, z) on arcs around the stage, opening west (the stage faces -x)."""
    sx, sz = STAGE
    marks = []
    for r, angles in ((3.5, (-45, -15, 15, 45)), (5.0, (-35, -10, 12, 35))):
        for a in angles:
            marks.append((sx - r * math.cos(math.radians(a)), sz + r * math.sin(math.radians(a))))
    player = (sx - 6.0 * math.cos(math.radians(25)), sz + 6.0 * math.sin(math.radians(25)))
    return marks, player


def build_allhands(m, root):
    sx, sz = STAGE

    def pallets(bm):
        for k in range(2):
            yb = k * PALLET_H
            for dz in (-0.55, 0.0, 0.55):                                    # bottom boards
                box(bm, sx - 0.508, sx + 0.508, yb, yb + 0.019, sz + dz - 0.07, sz + dz + 0.07)
            for dx in (-0.489, 0.0, 0.489):                                  # stringers along z
                box(bm, sx + dx - 0.019, sx + dx + 0.019, yb + 0.019, yb + 0.119, sz - 0.6095, sz + 0.6095)
            for j in range(7):                                               # top deck
                dz = -0.5395 + j * 0.1798
                box(bm, sx - 0.508, sx + 0.508, yb + 0.119, yb + PALLET_H, sz + dz - 0.07, sz + dz + 0.07)

    pl = pc.bm_obj("plant_floor_allhands_pallets", pallets, [m["paint"]], parent=root, smooth_angle=None)
    v = pc.world_verts(pl)
    pc.tint(pl, np.where((v[:, 1] < PALLET_H)[:, None], np.array(pc.hexc("#8a6a44"))[None, :], np.array(pc.hexc("#9a7b52"))[None, :]),
            grime=lambda q: 0.85 + 0.15 * np.abs(np.sin(q[:, 2] * 23.0)))
    pc.marker("plant_floor_allhands_stage", (sx, 0.0, sz), 90.0, parent=root, extras={"standY": round(2 * PALLET_H, 3)})
    marks, player = allhands_marks()

    def face(x, z):
        return math.degrees(math.atan2(-(sx - x), -(sz - z)))

    for k, (x, z) in enumerate(marks):
        pc.marker(f"plant_floor_allhands_crowd_{k}", (x, 0.0, z), face(x, z), parent=root)
    pc.marker("plant_floor_allhands_player", (player[0], 0.0, player[1]), face(*player), parent=root)
    pc.marker("plant_floor_allhands_zone", (sx - 3.5, 0.0, sz), 90.0, parent=root, extras={"radius": 2.5})


REQUIRED_NODES = [
    "plant_floor_spawn", "plant_floor_door_entrance", "plant_floor_station", "plant_floor_out_conveyor", "plant_floor_part_spawn",
    "plant_floor_tub", "plant_floor_press_1_ram", "plant_floor_press_2_ram", "plant_floor_press_3_ram", "plant_floor_press_4_ram",
    "plant_floor_andon", "plant_floor_andon_red", "plant_floor_andon_yellow", "plant_floor_andon_green",
    "plant_floor_coworker_1", "plant_floor_coworker_2", "plant_floor_coworker_3", "plant_floor_dale_start", "plant_floor_supervisor_stop",
    "plant_floor_office_door", "plant_floor_office_desk", "plant_floor_office_chair_player", "plant_floor_office_chair_hr",
    "plant_floor_office_chair_supervisor", "plant_floor_linda", "plant_floor_envelope", "plant_floor_badge_drop",
    "plant_floor_allhands_stage", "plant_floor_allhands_pallets", "plant_floor_allhands_player", "plant_floor_allhands_zone",
] + [f"plant_floor_allhands_crowd_{k}" for k in range(8)]


def write_contract():
    data = {
        "glb": "assets/plant_floor.glb",
        "units": "meters_gltf_yup",
        "frame": "plant (same as plant_lot.glb and plant_entrance.glb): building toward -z; the bay starts at the entrance's floor doors",
        "requiredNodes": REQUIRED_NODES,
        "bay": {"x": [BX0, BX1], "z": [BZ1, BZ0], "eave": EAVE},
        "line": {"z": LINE_Z, "pressX": PRESS_X, "ramStroke": 1.0, "conveyor": list(CONV)},
        "office": {"x": [OFFICE[0], OFFICE[1]], "z": [OFFICE[3], OFFICE[2]], "height": OFFICE_H},
        "collision": {
            "out": "assets/plant_floor_collision.json",
            "bounds": {"x": [BX0 - 0.4, BX1 + 0.4], "z": [BZ1 - 0.4, BZ0 + 0.4]},
            "cell": 0.08,
            "skipNodes": ["plant_floor_slab", "plant_floor_lines", "plant_floor_hazard_stripes", "plant_floor_roof", "plant_floor_highbays",
                          "plant_floor_highbay_lenses", "plant_floor_liner", "plant_floor_windows", "plant_floor_mullions", "plant_floor_station_mat",
                          "plant_floor_strip", "plant_floor_envelope", "plant_floor_office_lid", "plant_floor_oil_stains", "plant_floor_finished_parts",
                          "plant_floor_press_buttons", "plant_floor_press_estops", "plant_floor_office_papers", "plant_floor_office_wall_things", "plant_floor_office_clock_face",
                          "plant_floor_office_clock_hands", "plant_floor_office_ceiling", "plant_floor_office_carpet",
                          "plant_floor_office_crt_screen", "plant_floor_office_notices", "plant_floor_office_corkboard", "plant_floor_office_blind",
                          "plant_floor_line_sign_board", "plant_floor_scrap_chutes", "plant_floor_crane", "plant_floor_bus_duct",
                          "plant_floor_rack_decks"]
                         # Door pivots (their leaves report the pivot's name): the runtime blocks doorways with the doors'
                         # dynamic boxes.
                         + ["plant_floor_office_door", "plant_floor_entrance_door_l", "plant_floor_entrance_door_r"],
            "boxes": [
                {"name": "col_floor_entrance_doors", "center": [0.0, 1.1, BZ0 + 0.1], "half": [0.95, 1.1, 0.04]},
                {"name": "col_office_door_closed", "center": [OFFICE[0] - 0.075, 1.07, OFFICE_DOOR_Z - 0.46], "half": [0.03, 1.07, 0.46],
                 "dynamic": "plant_floor_office_door"},
            ],
            "footprints": ["plant_floor_walls", "plant_floor_allhands_pallets", "plant_floor_columns", "plant_floor_coil", "plant_floor_coil_cradle", "plant_floor_press_1",
                           "plant_floor_press_2", "plant_floor_press_3", "plant_floor_press_4", "plant_floor_out_conveyor", "plant_floor_guard_posts",
                           "plant_floor_tub", "plant_floor_andon_post", "plant_floor_dies", "plant_floor_bins", "plant_floor_scrap_tubs",
                           "plant_floor_press_cabinets", "plant_floor_spare_coils", "plant_floor_blanks",
                           "plant_floor_office_walls", "plant_floor_office_desk", "plant_floor_press_hardware", "plant_floor_full_tubs",
                           "plant_floor_bay_gear"],
        },
        "lights": {"highbays": [[x, EAVE - 1.35, z] for x, z in LIGHTS]},
        "doors": pe.DOORS,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(data, f, indent=1)
        f.write("\n")


def main():
    gw.reset_scene()
    m = build_materials()
    root = gw.empty("plant_floor")
    build_shell(m, root)
    build_markings(m, root)
    build_line(m, root)
    build_storage(m, root)
    build_office(m, root)
    build_details(m, root)
    build_bay(m, root)
    build_allhands(m, root)
    pc.center_origins(["plant_floor_tub"])  # the story drops finished brackets into it
    missing = [n for n in REQUIRED_NODES if n not in bpy.data.objects]
    assert not missing, f"missing nodes: {missing}"
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
    print(f"[floor] total triangles {tris}")
    if os.environ.get("EPIPHANY_NO_EXPORT") != "1":
        write_contract()
        gw.export_glb(OUT_GLB)


if __name__ == "__main__":
    main()
