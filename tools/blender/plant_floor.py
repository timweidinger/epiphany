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
# Highbay grid: keep the line-row lamps centered in the gaps between presses (clear of Press 3's crown & flywheel).
LIGHTS = (
    [(x, -24.0) for x in (-18.0, -6.0, 6.0, 18.0)]
    + [(x, -36.0) for x in (-18.0, -7.25, 7.75, 18.0)]
    + [(x, -48.0) for x in (-18.0, -6.0, 6.0, 18.0)]
)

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
    "J": [[(0.2, 0.0), (0.85, 0.0)], [(0.65, 0.0), (0.65, 0.8), (0.45, 1.0), (0.15, 1.0), (0.0, 0.8)]],
    "Q": [[(0.25, 0.0), (0.75, 0.0), (0.98, 0.3), (0.98, 0.7), (0.75, 1.0), (0.25, 1.0), (0.02, 0.7), (0.02, 0.3), (0.25, 0.0)], [(0.58, 0.65), (1.0, 1.02)]],
    "V": [[(0.0, 0.0), (0.5, 1.0), (1.0, 0.0)]],
    "X": [[(0.05, 0.0), (0.95, 1.0)], [(0.95, 0.0), (0.05, 1.0)]],
    "Z": [[(0.05, 0.0), (0.95, 0.0), (0.05, 1.0), (0.95, 1.0)]],
    "-": [[(0.15, 0.52), (0.85, 0.52)]],
    ":": [[(0.45, 0.25), (0.55, 0.33)], [(0.45, 0.72), (0.55, 0.8)]],
    "/": [[(0.1, 1.0), (0.85, 0.0)]],
    ".": [[(0.42, 0.9), (0.52, 0.98)]],
    ",": [[(0.55, 0.88), (0.38, 1.12)]],
    "%": [[(0.1, 0.95), (0.9, 0.05)], [(0.15, 0.1), (0.3, 0.22)], [(0.72, 0.78), (0.88, 0.9)]],
    "#": [[(0.28, 0.05), (0.2, 0.95)], [(0.78, 0.05), (0.7, 0.95)], [(0.05, 0.35), (0.95, 0.35)], [(0.02, 0.68), (0.92, 0.68)]],
    "&": [[(0.85, 0.95), (0.15, 0.32), (0.25, 0.05), (0.58, 0.05), (0.68, 0.25), (0.12, 0.68), (0.25, 0.95), (0.62, 0.95), (0.92, 0.58)]],
    "+": [[(0.5, 0.15), (0.5, 0.85)], [(0.15, 0.5), (0.85, 0.5)]],
}


def _px_rect(canvas, x0, y0, x1, y1, col, alpha=1.0):
    """Filled axis-aligned rectangle in top-down pixel coordinates."""
    h, w, _ = canvas.shape
    ix0, ix1 = max(0, int(round(min(x0, x1)))), min(w, int(round(max(x0, x1))))
    iy0, iy1 = max(0, int(round(min(y0, y1)))), min(h, int(round(max(y0, y1))))
    if ix0 >= ix1 or iy0 >= iy1:
        return
    c = np.asarray(col, dtype=np.float32)
    if alpha >= 0.999:
        canvas[iy0:iy1, ix0:ix1] = c
    else:
        canvas[iy0:iy1, ix0:ix1] = canvas[iy0:iy1, ix0:ix1] * (1.0 - alpha) + c * alpha


def _px_frame(canvas, x0, y0, x1, y1, col, thick=2, alpha=1.0):
    _px_rect(canvas, x0, y0, x1, y0 + thick, col, alpha)
    _px_rect(canvas, x0, y1 - thick, x1, y1, col, alpha)
    _px_rect(canvas, x0, y0, x0 + thick, y1, col, alpha)
    _px_rect(canvas, x1 - thick, y0, x1, y1, col, alpha)


def _px_text(canvas, text, x, y, ch_w, ch_h, col, rad=1.6, gap=0.30, align="left", alpha=0.95):
    """Crisp printed vector lettering (zero wobble) on a top-down float canvas."""
    adv = sum(ch_w * 0.62 if ch == " " else ch_w * (1.0 + gap) for ch in text)
    if text and text[-1] != " ":
        adv -= ch_w * gap
    cx = x if align == "left" else (x - adv * 0.5 if align == "center" else x - adv)
    for ch in text:
        if ch == " ":
            cx += ch_w * 0.62
            continue
        for poly in _WB_GLYPHS.get(ch.upper(), []):
            pts = [(cx + px * ch_w, y + py * ch_h) for (px, py) in poly]
            for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
                _wb_line(canvas, ax, ay, bx, by, col, rad=rad, alpha=alpha)
        cx += ch_w * (1.0 + gap)


def _px_ellipse(canvas, cx, cy, rx, ry, col, rad=2.6, alpha=0.92, rng=None, segs=36):
    """Hand-drawn oval loop (slightly overlapping start/end for marker realism)."""
    pts = []
    for k in range(segs + 4):
        a = -0.3 + k * (2.0 * math.pi / segs)
        jx = float(rng.uniform(-1.5, 1.5)) if rng is not None else 0.0
        jy = float(rng.uniform(-1.5, 1.5)) if rng is not None else 0.0
        pts.append((cx + math.cos(a) * rx + jx, cy + math.sin(a) * ry + jy))
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        _wb_line(canvas, ax, ay, bx, by, col, rad=rad, alpha=alpha)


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


def hmi_image(w=512, h=448):
    """Industrial Kramer-Voss press PLC HMI readout: LINE 4 / 20 SPM / COUNT 3568 / AUTO with bar graph and softkeys."""
    canvas = np.zeros((h, w, 3), dtype=np.float32)
    canvas[:, :] = np.array([0.045, 0.085, 0.135], dtype=np.float32)
    # Subtle scanline texture on the backlit LCD.
    canvas[::2, :] *= 0.93
    # Top header bar.
    _px_rect(canvas, 8, 8, w - 8, 66, (0.08, 0.22, 0.38))
    _px_frame(canvas, 8, 8, w - 8, h - 8, (0.22, 0.36, 0.48), thick=3)
    _px_text(canvas, "LINE 4", 24, 21, 18, 30, (0.92, 0.96, 1.0), rad=2.4, gap=0.28)
    _px_text(canvas, "PRESS PLC", 185, 27, 11, 20, (0.64, 0.82, 0.95), rad=1.6, gap=0.28)
    # Bright green AUTO status pill.
    _px_rect(canvas, 372, 16, w - 18, 58, (0.09, 0.52, 0.20))
    _px_frame(canvas, 372, 16, w - 18, 58, (0.35, 0.95, 0.45), thick=2)
    _px_text(canvas, "AUTO", 433, 24, 15, 26, (0.92, 1.0, 0.92), rad=2.2, gap=0.25, align="center")
    # Main telemetry cards: SPEED (20 SPM) and COUNT (3568).
    _px_rect(canvas, 18, 80, 248, 204, (0.03, 0.06, 0.10))
    _px_frame(canvas, 18, 80, 248, 204, (0.18, 0.42, 0.56), thick=2)
    _px_text(canvas, "SPEED", 32, 92, 11, 18, (0.58, 0.78, 0.90), rad=1.5, gap=0.28)
    _px_text(canvas, "20 SPM", 133, 128, 22, 48, (0.22, 0.92, 0.86), rad=2.8, gap=0.22, align="center")

    _px_rect(canvas, 264, 80, w - 18, 204, (0.03, 0.06, 0.10))
    _px_frame(canvas, 264, 80, w - 18, 204, (0.18, 0.42, 0.56), thick=2)
    _px_text(canvas, "COUNT", 278, 92, 11, 18, (0.58, 0.78, 0.90), rad=1.5, gap=0.28)
    _px_text(canvas, "3568", 380, 128, 28, 48, (0.98, 0.84, 0.38), rad=3.0, gap=0.25, align="center")
    # Die + Tonnage bar graph panel.
    _px_rect(canvas, 18, 218, w - 18, 312, (0.035, 0.068, 0.108))
    _px_frame(canvas, 18, 218, w - 18, 312, (0.16, 0.34, 0.46), thick=2)
    _px_text(canvas, "DIE 31-407", 32, 232, 12, 20, (0.85, 0.90, 0.95), rad=1.6, gap=0.26)
    _px_text(canvas, "LOAD 312 T", 300, 232, 12, 20, (0.95, 0.80, 0.34), rad=1.6, gap=0.26)
    for k in range(18):
        bx0 = 32 + k * 25
        col = (0.15, 0.78, 0.32) if k < 11 else ((0.92, 0.72, 0.15) if k < 14 else (0.14, 0.20, 0.25))
        _px_rect(canvas, bx0, 266, bx0 + 19, 296, col)
    # Status LED strips inside the UI: RUN / LUBE / GUARD.
    badges = [("RUN", (0.12, 0.62, 0.24), (0.35, 0.98, 0.45)),
              ("LUBE OK", (0.12, 0.52, 0.24), (0.35, 0.92, 0.45)),
              ("GUARD OK", (0.12, 0.46, 0.58), (0.40, 0.88, 0.98))]
    for idx, (lbl, bg, brd) in enumerate(badges):
        bx0 = 18 + idx * 162
        _px_rect(canvas, bx0, 326, bx0 + 150, 368, bg)
        _px_frame(canvas, bx0, 326, bx0 + 150, 368, brd, thick=2)
        _px_text(canvas, lbl, bx0 + 75, 338, 10, 18, (0.94, 0.98, 0.96), rad=1.5, gap=0.22, align="center")
    # Bottom softkeys.
    for idx, lbl in enumerate(("F1 RUN", "F2 STOP", "F3 RST", "F4 DIAG")):
        kx0 = 18 + idx * 121
        _px_rect(canvas, kx0, 384, kx0 + 111, 430, (0.11, 0.18, 0.25))
        _px_frame(canvas, kx0, 384, kx0 + 111, 430, (0.32, 0.48, 0.60), thick=2)
        _px_text(canvas, lbl, kx0 + 55, 398, 9, 17, (0.86, 0.92, 0.96), rad=1.4, gap=0.20, align="center")
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


def column_hazard_images(size=512, seed=55):
    """45-degree yellow/black safety bump-guard stripes with floor scuffs and paint grain."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    # Bottom-up coordinates: yy=0 is bottom (scuffed), yy=1 is top.
    band = np.sin((xx + yy) * math.pi * 8.0)
    mask = np.clip(band * 18.0 + 0.5, 0.0, 1.0)
    grime = gw.fbm((size, size), 10, seed, 4, periodic=True)
    fine = gw.fbm((size, size), 64, seed + 1, 3, periodic=True)
    scuff = np.clip((1.0 - yy * 3.2), 0.0, 1.0) * (0.28 + 0.35 * grime)
    yel = np.array([0.84, 0.63, 0.08], dtype=np.float32)
    blk = np.array([0.075, 0.078, 0.082], dtype=np.float32)
    col = yel * mask[:, :, None] + blk * (1.0 - mask[:, :, None])
    col *= (0.92 + 0.08 * fine[:, :, None])
    col *= (1.0 - scuff[:, :, None] * 0.48)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 1] = np.clip(0.64 + 0.18 * scuff + 0.08 * (fine - 0.5), 0.45, 0.94)
    orm[:, :, 2] = 0.0
    nrm = gw.height_to_normal(fine * 0.00018 + mask * 0.00012, 1.0)
    return col.astype(np.float32), orm, nrm


def abs_plastic_images(size=256, seed=61):
    """Smooth slightly worn molded ABS plastic: subtle handling sheen variation, almost flat micro-grain."""
    lo = gw.fbm((size, size), 4, seed, 3, periodic=True)
    fine = gw.fbm((size, size), 64, seed + 2, 2, periodic=True)
    tone = 0.95 + 0.04 * (lo - 0.5) + 0.015 * (fine - 0.5)
    col = np.stack([tone, tone * 0.995, tone * 0.985], axis=-1).astype(np.float32)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 1] = np.clip(0.40 + 0.07 * (lo - 0.5) + 0.03 * (fine - 0.5), 0.30, 0.55)
    orm[:, :, 2] = 0.0
    nrm = gw.height_to_normal(fine * 0.000018, 1.0)
    return col, orm, nrm


def stamped_steel_images(size=256, seed=67):
    """Cold-rolled oiled stamped steel sheet with fine rolling grain for bracket stacks and tubs."""
    streak = gw.fbm((size, size), 18, seed, 3, periodic=True)
    fine = gw.fbm((size, size), 72, seed + 1, 2, periodic=True)
    v = 0.56 + 0.14 * (streak - 0.5) + 0.06 * (fine - 0.5)
    col = np.stack([v * 0.96, v * 0.98, v * 1.02], axis=-1).astype(np.float32)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 1] = np.clip(0.38 + 0.12 * (streak - 0.5), 0.26, 0.56)
    orm[:, :, 2] = 0.72
    nrm = gw.height_to_normal(streak * 0.00012 + fine * 0.00005, 1.0)
    return col, orm, nrm


def chute_steel_images(size=512, seed=71):
    """Brushed dark-galvanized Press 4 chute bed: roughness 0.54-0.64 with longitudinal wear, center stamping-oil track,
    and smooth die-cavity ambient-occlusion darkening at U = 0 so the upper chute blends cleanly into the red die throat."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    # Fine brushed streaks running longitudinally along U (slide axis from die to conveyor).
    long_grain = np.repeat(gw.fbm((size, 16), 96, seed, 3, periodic=True)[:, :1], size, axis=1)
    fine_brush = gw.fbm((size, size), 64, seed + 1, 2, periodic=True)
    spangle = gw.fbm((size, size), 22, seed + 2, 3, periodic=True)
    # Center stamping-oil slide track darkened smoothly along the middle 42% of chute width (V ~ 0.5).
    dist_c = np.abs(yy - 0.5)
    oil_track = np.exp(-((dist_c / 0.22) ** 2.4)) * (0.72 + 0.28 * gw.fbm((size, size), 10, seed + 3, 2, periodic=True))
    scratch = np.clip((long_grain - 0.52) * 2.4, 0.0, 1.0) * np.exp(-((dist_c / 0.28) ** 2.0))
    # Smooth ambient-occlusion & heavy die-oil shadow gradient at U = 0 where the chute enters the shaded red die cavity.
    u_t = np.clip(xx / 0.34, 0.0, 1.0)
    die_ao = 0.34 + 0.66 * (u_t * u_t * (3.0 - 2.0 * u_t))
    # Subtle side-wall contact AO along outer edges (V near 0 or 1).
    edge_ao = 0.78 + 0.22 * np.clip(np.minimum(yy, 1.0 - yy) / 0.14, 0.0, 1.0)
    # Oiled dark-galvanized steel tone that blends smoothly out of the red die mouth with zero harsh bright edge.
    base_v = (0.33 + 0.045 * (spangle - 0.5) + 0.035 * (long_grain - 0.5) + 0.018 * (fine_brush - 0.5)) * die_ao * edge_ao
    base_v = base_v * (1.0 - 0.30 * oil_track) + 0.032 * scratch * die_ao
    col = np.empty((size, size, 3), dtype=np.float32)
    col[:, :, 0] = np.clip(base_v * (0.94 - 0.04 * oil_track), 0.06, 0.48)
    col[:, :, 1] = np.clip(base_v * (0.95 - 0.05 * oil_track), 0.06, 0.49)
    col[:, :, 2] = np.clip(base_v * (0.98 - 0.10 * oil_track), 0.055, 0.50)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = np.clip(die_ao * edge_ao, 0.38, 1.0)
    # Higher matte-brushed roughness near the oiled die mouth [0.54, 0.66] eliminates bright diffuse glare edges.
    orm[:, :, 1] = np.clip(0.58 + 0.06 * (1.0 - u_t) + 0.028 * (spangle - 0.5) + 0.025 * oil_track - 0.024 * scratch, 0.54, 0.68)
    orm[:, :, 2] = np.clip(0.50 - 0.14 * oil_track - 0.10 * (1.0 - u_t) + 0.06 * scratch, 0.26, 0.58)
    nrm = gw.height_to_normal(long_grain * 0.00018 + fine_brush * 0.00008 + spangle * 0.00006, 1.0)
    return col, orm, nrm


def crt_dos_image(w=512, h=384):
    """Crisp 1995 amber/green DOS personnel terminal screen: HALVORSEN PERSONNEL - SHIFT 1 ROSTER."""
    canvas = np.zeros((h, w, 3), dtype=np.float32)
    # Deep phosphor-tinted CRT glass background with soft tube vignette.
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    vx = (xx / w - 0.5) * 2.0
    vy = (yy / h - 0.5) * 2.0
    vig = np.clip(1.0 - 0.24 * (vx * vx + vy * vy), 0.55, 1.0)
    bg = np.array([0.028, 0.064, 0.036], dtype=np.float32)
    canvas[:, :] = bg * vig[:, :, None]
    grn = (0.34, 0.88, 0.48)
    grn_dim = (0.20, 0.58, 0.30)
    amb = (0.94, 0.72, 0.24)
    # Outer CRT terminal border and top header banner.
    _px_frame(canvas, 14, 14, w - 14, h - 14, grn_dim, thick=2)
    _px_rect(canvas, 18, 18, w - 18, 56, (0.09, 0.28, 0.14))
    _px_text(canvas, "HALVORSEN PERSONNEL - SHIFT 1 ROSTER", w * 0.5, 29, 8.6, 16, amb, rad=1.4, gap=0.22, align="center")
    _px_text(canvas, "PLANT 1  LINE 4 STAMPING", 28, 68, 7.6, 14, grn, rad=1.2, gap=0.22)
    _px_text(canvas, "10/17/95  09:05", 358, 68, 7.6, 14, amb, rad=1.2, gap=0.22)
    _px_rect(canvas, 22, 92, w - 22, 95, grn_dim)
    # Column header line.
    _px_text(canvas, "BADGE   EMPLOYEE          STATION   STAT", 28, 104, 7.4, 14, grn_dim, rad=1.1, gap=0.20)
    _px_rect(canvas, 22, 124, w - 22, 126, (0.12, 0.34, 0.18))
    # Highlighted active record row for Roger Kowalski.
    _px_rect(canvas, 22, 134, w - 22, 166, (0.12, 0.26, 0.14))
    _px_text(canvas, "1047    KOWALSKI, R.      PRESS 4   REVW", 28, 143, 7.6, 14, amb, rad=1.3, gap=0.20)
    rows = [
        ("1052    DOMBROWSKI, S.    PRESS 3   ACTV", grn),
        ("1061    BROOKS, D.        PRESS 2   ACTV", grn),
        ("1074    MERCER, T.        QC BENCH  ACTV", grn),
        ("1081    VASQUEZ, M.       PRESS 1   ACTV", grn),
        ("1088    WHITLOCK, G.      FOREMAN   ACTV", grn_dim),
    ]
    for idx, (line, col) in enumerate(rows):
        _px_text(canvas, line, 28, 178 + idx * 30, 7.4, 14, col, rad=1.1, gap=0.20)
    # Bottom DOS function key bar.
    _px_rect(canvas, 22, 336, w - 22, 339, grn_dim)
    _px_text(canvas, "F1 HELP   F3 SAVE   F8 PRINT   TERM-04", 28, 348, 7.2, 13, amb, rad=1.1, gap=0.20)
    # Subtle horizontal CRT raster scanlines.
    canvas[::2, :] *= 0.86
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


def calendar_image(w=512, h=704):
    """Office OCTOBER wall calendar with full numbered grid (Oct 1 = Wed) and Friday Oct 17 circled in red."""
    rng = np.random.default_rng(10170)
    grain = gw.fbm((h, w), 24, 701, 2, periodic=True)
    base = 0.87 - 0.03 * grain
    canvas = np.stack([base * 0.99, base * 0.97, base * 0.91], axis=-1).astype(np.float32)
    # Subtle outer card edge shadow.
    _px_frame(canvas, 0, 0, w, h, (0.68, 0.65, 0.58), thick=4)
    # Top spiral header strip + header banner.
    _px_rect(canvas, 16, 16, w - 16, 42, (0.20, 0.21, 0.22))
    for k in range(15):
        rx = 34 + k * 32
        _px_rect(canvas, rx - 3, 8, rx + 3, 46, (0.58, 0.60, 0.62))
    _px_rect(canvas, 16, 48, w - 16, 152, (0.78, 0.74, 0.64))
    _px_text(canvas, "HALVORSEN STAMPING - MICHIGAN", w * 0.5, 62, 8.5, 15, (0.20, 0.23, 0.28), rad=1.3, gap=0.28, align="center")
    _px_text(canvas, "OCTOBER", w * 0.5, 92, 30, 46, (0.68, 0.10, 0.08), rad=3.2, gap=0.28, align="center")
    # Day-of-week header bar.
    gx0, gx1, gy0, gy1 = 24, w - 24, 198, h - 34
    cw = (gx1 - gx0) / 7.0
    ch = (gy1 - gy0) / 5.0
    _px_rect(canvas, gx0, 162, gx1, gy0, (0.16, 0.20, 0.26))
    for ci, day in enumerate(("SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT")):
        col = (0.95, 0.72, 0.68) if ci == 0 else (0.94, 0.93, 0.89)
        _px_text(canvas, day, gx0 + (ci + 0.5) * cw, 171, 10, 18, col, rad=1.5, gap=0.24, align="center")
    # Grid lines.
    grid_c = (0.26, 0.27, 0.28)
    for r in range(6):
        ry = gy0 + r * ch
        _px_rect(canvas, gx0, ry - 1, gx1, ry + 1, grid_c)
    for c in range(8):
        rx = gx0 + c * cw
        _px_rect(canvas, rx - 1, gy0, rx + 1, gy1, grid_c)
    # Numbered dates: Oct 1 = Wednesday (col 3), so Friday Oct 17 = row 2, col 5.
    ink = (0.12, 0.13, 0.15)
    sun_red = (0.64, 0.14, 0.12)
    mark_red = (0.74, 0.08, 0.07)
    pencil = (0.42, 0.42, 0.44)
    for d in range(1, 32):
        slot = 3 + (d - 1)
        r, c = divmod(slot, 7)
        cx0, cy0 = gx0 + c * cw, gy0 + r * ch
        if d == 17:
            # Subtle warm highlight tint inside Friday Oct 17.
            _px_rect(canvas, cx0 + 2, cy0 + 2, cx0 + cw - 2, cy0 + ch - 2, (0.95, 0.84, 0.80), alpha=0.55)
        tcol = sun_red if c == 0 else (mark_red if d == 17 else ink)
        _px_text(canvas, str(d), cx0 + 8, cy0 + 10, 12, 22, tcol, rad=2.0, gap=0.22)
        if d < 17:
            # Light diagonal cross-off stroke on completed workdays.
            _wb_line(canvas, cx0 + 14, cy0 + ch - 14, cx0 + cw - 12, cy0 + 22, pencil, rad=1.4, alpha=0.42)
        elif d == 17:
            _px_ellipse(canvas, cx0 + cw * 0.5, cy0 + ch * 0.46, cw * 0.43, ch * 0.40, mark_red, rad=2.8, alpha=0.95, rng=rng)
            _px_text(canvas, "9:00", cx0 + cw * 0.5, cy0 + ch - 28, 8, 14, mark_red, rad=1.4, gap=0.20, align="center")
        elif d == 24:
            _px_text(canvas, "PM", cx0 + 10, cy0 + ch - 26, 8, 14, (0.16, 0.30, 0.55), rad=1.3, gap=0.22)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


def cork_notices_image(w=2048, h=1536):
    """High-resolution 3x2 atlas (682x768 per sheet) of six crisp printed HR, shift, safety, and plant notices."""
    canvas = np.ones((h, w, 3), dtype=np.float32) * 0.85
    tw, th = w // 3, h // 2
    s = w / 1024.0
    ink = (0.08, 0.09, 0.11)
    navy = (0.09, 0.18, 0.40)
    red = (0.68, 0.10, 0.08)
    green = (0.09, 0.36, 0.17)
    slate = (0.18, 0.20, 0.23)

    def tile(col_idx, row_idx, bg):
        x0, y0 = col_idx * tw, row_idx * th
        _px_rect(canvas, x0, y0, x0 + tw, y0 + th, bg)
        _px_frame(canvas, x0 + 4 * s, y0 + 4 * s, x0 + tw - 4 * s, y0 + th - 4 * s,
                  tuple(c * 0.78 for c in bg), thick=max(2, int(round(3 * s))))
        return x0, y0

    # (0, 0) White letter: OVERTIME SIGN-UP.
    x0, y0 = tile(0, 0, (0.88, 0.87, 0.82))
    _px_rect(canvas, x0 + 14 * s, y0 + 18 * s, x0 + tw - 14 * s, y0 + 72 * s, navy)
    _px_text(canvas, "OVERTIME SIGN-UP", x0 + tw * 0.5, y0 + 32 * s, 11 * s, 24 * s, (0.96, 0.96, 0.93), rad=1.85 * s, gap=0.22, align="center")
    _px_text(canvas, "WK 10/13 - 10/19", x0 + tw * 0.5, y0 + 88 * s, 9 * s, 16 * s, ink, rad=1.45 * s, gap=0.24, align="center")
    _px_rect(canvas, x0 + 18 * s, y0 + 114 * s, x0 + tw - 18 * s, y0 + 117 * s, ink)
    _px_text(canvas, "NAME          LINE  SAT", x0 + 24 * s, y0 + 126 * s, 8 * s, 15 * s, navy, rad=1.45 * s, gap=0.20)
    entries = [("J. MAREK", "L4", "YES"), ("D. KOWALSKI", "L4", "YES"), ("H. RAMOS", "L4", "NO"),
               ("R. HAYES", "L4", "YES"), ("S. NOVAK", "L2", "YES")]
    for i, (nm, ln, sat) in enumerate(entries):
        ry = y0 + (158 + i * 38) * s
        _px_rect(canvas, x0 + 18 * s, ry + 26 * s, x0 + tw - 18 * s, ry + 28 * s, (0.65, 0.64, 0.60))
        _px_text(canvas, nm, x0 + 24 * s, ry, 8 * s, 16 * s, (0.11, 0.15, 0.34), rad=1.45 * s, gap=0.20)
        _px_text(canvas, ln, x0 + 206 * s, ry, 8 * s, 16 * s, ink, rad=1.45 * s, gap=0.20)
        _px_text(canvas, sat, x0 + 262 * s, ry, 8 * s, 16 * s, green if sat == "YES" else red, rad=1.45 * s, gap=0.20)

    # (1, 0) Pale yellow sheet: LINE 4 SCHEDULE (razor-sharp open-counter typography matching OCTOBER calendar).
    x0, y0 = tile(1, 0, (0.92, 0.87, 0.62))
    _px_rect(canvas, x0 + 14 * s, y0 + 14 * s, x0 + tw - 14 * s, y0 + 62 * s, (0.14, 0.16, 0.20))
    _px_text(canvas, "LINE 4 SCHEDULE", x0 + tw * 0.5, y0 + 26 * s, 11.8 * s, 23 * s, (0.97, 0.95, 0.86), rad=1.65 * s, gap=0.25, align="center")
    _px_text(canvas, "SHIFT 1  06:00-14:30", x0 + 20 * s, y0 + 76 * s, 8.8 * s, 17 * s, ink, rad=1.22 * s, gap=0.26)
    _px_rect(canvas, x0 + 18 * s, y0 + 100 * s, x0 + tw - 18 * s, y0 + 102 * s, (0.50, 0.46, 0.30))
    _px_text(canvas, "PART: BKT-160", x0 + 22 * s, y0 + 112 * s, 10.2 * s, 19 * s, navy, rad=1.42 * s, gap=0.26)
    _px_text(canvas, "DIE:  31-407", x0 + 22 * s, y0 + 139 * s, 10.2 * s, 19 * s, navy, rad=1.42 * s, gap=0.26)
    _px_text(canvas, "GOAL: 9600 / SHIFT", x0 + 22 * s, y0 + 166 * s, 9.4 * s, 18 * s, ink, rad=1.35 * s, gap=0.25)
    _px_rect(canvas, x0 + 18 * s, y0 + 194 * s, x0 + tw - 18 * s, y0 + 196.5 * s, ink)
    for i, (day_s, qty_s) in enumerate((("MON 10/13", "9600 OK"), ("TUE 10/14", "9580 OK"),
                                        ("WED 10/15", "9610 OK"), ("THU 10/16", "9540 OK"))):
        ry = y0 + (206 + i * 27) * s
        _px_text(canvas, day_s, x0 + 22 * s, ry, 8.6 * s, 16 * s, slate, rad=1.20 * s, gap=0.25)
        _px_text(canvas, qty_s, x0 + 198 * s, ry, 8.6 * s, 16 * s, green, rad=1.25 * s, gap=0.25)
        _px_rect(canvas, x0 + 20 * s, ry + 21 * s, x0 + tw - 20 * s, ry + 22.5 * s, (0.72, 0.68, 0.48))
    _px_rect(canvas, x0 + 16 * s, y0 + 318 * s, x0 + tw - 16 * s, y0 + 364 * s, (0.95, 0.84, 0.76))
    _px_frame(canvas, x0 + 16 * s, y0 + 318 * s, x0 + tw - 16 * s, y0 + 364 * s, red, thick=max(2, int(round(2.5 * s))))
    _px_text(canvas, "FRI 10/17 ALL-HANDS 9:00", x0 + tw * 0.5, y0 + 333 * s, 8.0 * s, 16.5 * s, red, rad=1.28 * s, gap=0.23, align="center")

    # (2, 0) White landscape notice: FIRST AID / SAFETY.
    x0, y0 = tile(2, 0, (0.90, 0.89, 0.85))
    _px_rect(canvas, x0 + 12 * s, y0 + 16 * s, x0 + tw - 12 * s, y0 + 78 * s, red)
    _px_text(canvas, "FIRST AID & SAFETY", x0 + tw * 0.5, y0 + 34 * s, 11 * s, 24 * s, (0.97, 0.97, 0.95), rad=1.9 * s, gap=0.20, align="center")
    # Red cross emblem.
    _px_rect(canvas, x0 + 28 * s, y0 + 116 * s, x0 + 104 * s, y0 + 144 * s, red)
    _px_rect(canvas, x0 + 52 * s, y0 + 92 * s, x0 + 80 * s, y0 + 168 * s, red)
    _px_text(canvas, "NURSE: BAY 1", x0 + 124 * s, y0 + 100 * s, 10 * s, 20 * s, ink, rad=1.65 * s, gap=0.22)
    _px_text(canvas, "EXT: 4100", x0 + 124 * s, y0 + 136 * s, 11 * s, 22 * s, red, rad=1.85 * s, gap=0.24)
    _px_rect(canvas, x0 + 20 * s, y0 + 190 * s, x0 + tw - 20 * s, y0 + 193 * s, slate)
    _px_text(canvas, "EYEWASH: WEST WALL", x0 + 26 * s, y0 + 212 * s, 9 * s, 18 * s, ink, rad=1.55 * s, gap=0.22)
    _px_text(canvas, "HEARING PROTECTION", x0 + 26 * s, y0 + 252 * s, 9 * s, 18 * s, navy, rad=1.55 * s, gap=0.22)
    _px_text(canvas, "REQUIRED ON FLOOR", x0 + 26 * s, y0 + 282 * s, 9 * s, 18 * s, navy, rad=1.55 * s, gap=0.22)
    _px_text(canvas, "EMERGENCY DIAL 911", x0 + 26 * s, y0 + 328 * s, 10 * s, 20 * s, red, rad=1.75 * s, gap=0.22)

    # (0, 1) Pale pink HR memo: HUMAN RESOURCES.
    x0, y0 = tile(0, 1, (0.89, 0.77, 0.79))
    _px_rect(canvas, x0 + 16 * s, y0 + 18 * s, x0 + tw - 16 * s, y0 + 64 * s, (0.22, 0.18, 0.20))
    _px_text(canvas, "HR PLANT NOTICE", x0 + tw * 0.5, y0 + 30 * s, 11 * s, 22 * s, (0.97, 0.95, 0.93), rad=1.85 * s, gap=0.22, align="center")
    _px_text(canvas, "TO: ALL HOURLY STAFF", x0 + 22 * s, y0 + 82 * s, 8 * s, 16 * s, ink, rad=1.45 * s, gap=0.20)
    _px_text(canvas, "OPEN ENROLLMENT", x0 + 22 * s, y0 + 114 * s, 10 * s, 20 * s, red, rad=1.75 * s, gap=0.22)
    _px_text(canvas, "NOV 1 - NOV 14", x0 + 22 * s, y0 + 144 * s, 10 * s, 19 * s, ink, rad=1.65 * s, gap=0.22)
    for r in range(5):
        ry = y0 + (186 + r * 24) * s
        _px_rect(canvas, x0 + 24 * s, ry, x0 + tw - (28 + (r % 2) * 35) * s, ry + 6 * s, (0.34, 0.30, 0.32), alpha=0.75)
    _px_text(canvas, "L. MARSH - PERSONNEL", x0 + 24 * s, y0 + 332 * s, 8 * s, 16 * s, ink, rad=1.45 * s, gap=0.22)

    # (1, 1) Pale green card: SHIFT CONTACTS.
    x0, y0 = tile(1, 1, (0.78, 0.86, 0.76))
    _px_rect(canvas, x0 + 14 * s, y0 + 16 * s, x0 + tw - 14 * s, y0 + 66 * s, green)
    _px_text(canvas, "SHIFT CONTACTS", x0 + tw * 0.5, y0 + 30 * s, 11 * s, 22 * s, (0.96, 0.97, 0.94), rad=1.85 * s, gap=0.24, align="center")
    contacts = [("SUPERVISOR", "EXT 4105"), ("MAINTENANCE", "EXT 4118"), ("TOOL CRIB", "EXT 4122"),
                ("SHIPPING", "EXT 4109"), ("PERSONNEL", "EXT 4102")]
    for i, (role, ext) in enumerate(contacts):
        ry = y0 + (92 + i * 52) * s
        _px_text(canvas, role, x0 + 22 * s, ry, 9 * s, 17 * s, ink, rad=1.55 * s, gap=0.22)
        _px_text(canvas, ext, x0 + 206 * s, ry, 9 * s, 17 * s, green, rad=1.65 * s, gap=0.22)
        _px_rect(canvas, x0 + 20 * s, ry + 30 * s, x0 + tw - 20 * s, ry + 32 * s, (0.48, 0.56, 0.46))

    # (2, 1) Warm cream index card: DIE 31-407 NOTES.
    x0, y0 = tile(2, 1, (0.89, 0.86, 0.76))
    _px_text(canvas, "DIE 31-407 LOG", x0 + tw * 0.5, y0 + 24 * s, 12 * s, 24 * s, navy, rad=1.95 * s, gap=0.24, align="center")
    _px_rect(canvas, x0 + 18 * s, y0 + 58 * s, x0 + tw - 18 * s, y0 + 62 * s, navy)
    for i, ln in enumerate(("SHUT HT: 18.250 IN", "COIL:    14GA CRS", "TONNAGE: 312 TONS",
                            "LUBE:    CHECK 8:00", "NEXT PM: 10/24")):
        ry = y0 + (84 + i * 52) * s
        _px_text(canvas, ln, x0 + 24 * s, ry, 9 * s, 18 * s, ink, rad=1.55 * s, gap=0.22)
        _px_rect(canvas, x0 + 20 * s, ry + 32 * s, x0 + tw - 20 * s, ry + 34 * s, (0.64, 0.62, 0.54))

    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


def packing_pouch_image(w=320, h=240):
    """Authentic red-orange bordered translucent 'PACKING LIST ENCLOSED' poly pouch stuck to shipping cartons."""
    canvas = np.ones((h, w, 3), dtype=np.float32)
    canvas[:, :, 0] = 0.92
    canvas[:, :, 1] = 0.91
    canvas[:, :, 2] = 0.87
    red_orange = (0.82, 0.22, 0.11)
    white = (0.97, 0.96, 0.94)
    ink = (0.14, 0.15, 0.17)
    _px_frame(canvas, 4, 4, w - 4, h - 4, red_orange, thick=14)
    _px_rect(canvas, 14, 14, w - 14, 78, red_orange)
    _px_text(canvas, "PACKING LIST", w * 0.5, 24, 12.5, 22, white, rad=2.1, gap=0.20, align="center")
    _px_text(canvas, "ENCLOSED", w * 0.5, 52, 10.5, 18, white, rad=1.8, gap=0.24, align="center")
    _px_rect(canvas, 28, 92, w - 28, h - 24, (0.95, 0.94, 0.91))
    _px_frame(canvas, 28, 92, w - 28, h - 24, (0.72, 0.70, 0.66), thick=2)
    _px_text(canvas, "ORDER #95-4812", 40, 104, 8.0, 14, ink, rad=1.35, gap=0.20)
    for r in range(4):
        ry = 132 + r * 20
        _px_rect(canvas, 40, ry, w - 46 - (r % 2) * 32, ry + 5, (0.36, 0.38, 0.42), alpha=0.72)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


def lp_tank_images(size=128):
    """Clean satin painted battleship-gray steel texture for the forklift LP propane cylinder (no chrome blotches)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    grain = gw.fbm((size, size), 18, 412, 2, periodic=True)
    weld = np.exp(-((yy - 0.50) / 0.014) ** 2)
    val = np.clip(0.56 + 0.025 * (grain - 0.5) - 0.045 * weld, 0.44, 0.66)
    col = np.stack([val * 0.97, val * 1.00, val * 1.04], axis=-1).astype(np.float32)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = np.clip(0.97 - 0.08 * weld, 0.85, 1.0)
    orm[:, :, 1] = np.clip(0.50 + 0.04 * (grain - 0.5) + 0.08 * weld, 0.44, 0.62)
    orm[:, :, 2] = 0.24
    nrm = gw.height_to_normal(weld * 0.00035 + (grain - 0.5) * 0.00008, 1.0)
    return col, orm, nrm


def envelope_image(w=512, h=640):
    """Warm 1995 kraft manila 9x12 Personnel clasp severance envelope with crisp triangular flap seam,
    HALVORSEN STAMPING header, and red CONFIDENTIAL rubber stamp (reads upright from Roger's chair)."""
    grain = gw.fbm((h, w), 42, 809, 3, periodic=True)
    fiber = gw.fbm((h, w), 140, 811, 2, periodic=True)
    # Warm golden-tan kraft manila paper reflectance (toned so overhead troffer glare never blows it white).
    base = 0.72 - 0.050 * grain - 0.025 * fiber
    canvas = np.stack([base * 1.00, base * 0.87, base * 0.64], axis=-1).astype(np.float32)
    # Crisp outer paper edge shading & folded side-seam creases.
    _px_frame(canvas, 0, 0, w, h, (0.50, 0.42, 0.30), thick=5)
    _px_rect(canvas, 6, 6, 18, h - 6, (0.60, 0.50, 0.36), alpha=0.35)
    _px_rect(canvas, w - 18, 6, w - 6, h - 6, (0.60, 0.50, 0.36), alpha=0.35)
    # Triangular folded clasp-envelope top flap seam (top edge y=0 down to rounded point at y=168) with crease shadow.
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    flap_y = 22.0 + 150.0 * np.clip(1.0 - np.abs(xx - w * 0.5) / (w * 0.46), 0.0, 1.0)
    # Slight rounded tip around the brass clasp at x = w/2.
    tip_r = np.abs(xx - w * 0.5)
    flap_y = np.where(tip_r < 28.0, 168.0 - 0.008 * (tip_r ** 2), flap_y)
    in_flap = yy < flap_y
    near_seam = (yy >= flap_y - 2.5) & (yy < flap_y + 7.5)
    canvas[in_flap] *= np.array([1.03, 1.02, 1.00], dtype=np.float32)
    seam_k = np.clip(1.0 - np.abs(yy - (flap_y + 2.0)) / 5.5, 0.0, 1.0) * 0.38
    canvas[near_seam] *= (1.0 - seam_k[near_seam, None])
    # Printed navy corporate header & PERSONNEL SEVERANCE PACKET block below the folded flap.
    navy = (0.10, 0.16, 0.28)
    ink = (0.14, 0.15, 0.17)
    red = (0.64, 0.10, 0.08)
    _px_rect(canvas, 34, 212, w - 34, 218, navy, alpha=0.92)
    _px_text(canvas, "HALVORSEN STAMPING, INC.", w * 0.5, 232, 11.5, 22, navy, rad=1.8, gap=0.22, align="center")
    _px_text(canvas, "HUMAN RESOURCES - PERSONNEL", w * 0.5, 266, 8.2, 15, (0.20, 0.24, 0.32), rad=1.3, gap=0.22, align="center")
    _px_rect(canvas, 34, 294, w - 34, 298, (0.48, 0.40, 0.29), alpha=0.85)
    # Recipient label block (center).
    _px_rect(canvas, 56, 336, w - 56, 444, (0.83, 0.80, 0.72), alpha=0.94)
    _px_frame(canvas, 56, 336, w - 56, 444, (0.45, 0.39, 0.30), thick=3)
    _px_text(canvas, "HAYES, ROGER", 82, 358, 13.0, 24, ink, rad=1.9, gap=0.24)
    _px_text(canvas, "BADGE #1047 - PRESS LINE 4", 82, 398, 8.2, 15, (0.24, 0.25, 0.28), rad=1.3, gap=0.22)
    # Bold red boxed CONFIDENTIAL rubber stamp across lower center.
    _px_frame(canvas, 84, 492, w - 84, 574, red, thick=5)
    _px_frame(canvas, 92, 500, w - 92, 566, red, thick=2)
    _px_text(canvas, "CONFIDENTIAL", w * 0.5, 514, 15.5, 28, red, rad=2.3, gap=0.26, align="center")
    _px_text(canvas, "SEVERANCE PACKET", w * 0.5, 548, 7.2, 13, red, rad=1.1, gap=0.22, align="center")
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


def pedestal_plate_image(w=512, h=256):
    """Engraved 1995 phenolic OSHA two-hand press control legend plates:
    upper half (v in 0.5..1.0) = top-deck LEFT RUN / E-STOP / RIGHT RUN strip,
    lower half (v in 0.0..0.5) = front-bezel OSHA ANTI-TIE-DOWN nameplate."""
    canvas = np.full((h, w, 3), (0.06, 0.065, 0.072), dtype=np.float32)
    wht = (0.93, 0.93, 0.90)
    yel = (0.90, 0.72, 0.10)
    grn = (0.16, 0.58, 0.24)
    red = (0.76, 0.12, 0.10)
    # Upper half (rows 0..127 -> v in 0.5..1.0): LEFT RUN | E-STOP | RIGHT RUN
    _px_frame(canvas, 4, 6, w - 4, 122, (0.58, 0.60, 0.62), thick=3)
    _px_rect(canvas, 16, 18, 160, 110, (0.08, 0.09, 0.10))
    _px_rect(canvas, 16, 18, 160, 34, grn)
    _px_text(canvas, "RUN", 88, 52, 16, 32, wht, rad=2.4, gap=0.26, align="center")
    _px_rect(canvas, 178, 18, 334, 110, yel)
    _px_frame(canvas, 182, 22, 330, 106, red, thick=4)
    _px_text(canvas, "E-STOP", 256, 50, 15, 30, (0.06, 0.06, 0.07), rad=2.3, gap=0.22, align="center")
    _px_rect(canvas, 352, 18, 496, 110, (0.08, 0.09, 0.10))
    _px_rect(canvas, 352, 18, 496, 34, grn)
    _px_text(canvas, "RUN", 424, 52, 16, 32, wht, rad=2.4, gap=0.26, align="center")
    # Lower half (rows 128..255 -> v in 0.0..0.5): front bezel OSHA TWO-HAND CONTROL nameplate.
    _px_frame(canvas, 6, 134, w - 6, 250, (0.62, 0.64, 0.66), thick=3)
    _px_rect(canvas, 14, 142, w - 14, 178, yel)
    _px_text(canvas, "TWO-HAND ANTI-TIE-DOWN", w * 0.5, 148, 10.5, 20, (0.06, 0.06, 0.07), rad=1.7, gap=0.20, align="center")
    _px_text(canvas, "PRESS CYCLE   RUN / E-STOP", w * 0.5, 198, 10.0, 20, wht, rad=1.6, gap=0.22, align="center")
    return np.clip(canvas[::-1], 0.0, 1.0)


def mezz_deck_images(size=512):
    """Weathered steel diamond-plate mezzanine decking with raised alternating tread lugs, panel seams & boot wear."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u = (xx + 0.5) / size * 16.0
    v = (yy + 0.5) / size * 16.0
    ci = np.floor(u).astype(np.int32)
    cj = np.floor(v).astype(np.int32)
    fu = (u - ci) - 0.5
    fv = (v - cj) - 0.5
    alt = ((ci + cj) % 2) == 0
    # Alternating +45 deg and -45 deg elliptical diamond tread lugs.
    lu = np.where(alt, (fu + fv) * 0.7071, (fu - fv) * 0.7071)
    lv = np.where(alt, (-fu + fv) * 0.7071, (fu + fv) * 0.7071)
    lug = np.clip(1.0 - ((lu / 0.34) ** 2 + (lv / 0.12) ** 2), 0.0, 1.0) ** 0.7
    # Panel seam grooves every 8 lugs.
    seam = ((np.abs((xx % (size // 2)) - 1.5) < 1.5) | (np.abs((yy % (size // 2)) - 1.5) < 1.5)).astype(np.float32)
    grime = gw.fbm((size, size), 12, 913, 4, periodic=True)
    wear = gw.fbm((size, size), 32, 919, 3, periodic=True)
    # Dark oiled industrial tread-plate steel with polished bright tread crests & scuffed dust in troughs.
    base = 0.24 + 0.08 * wear - 0.07 * grime + 0.11 * lug - 0.10 * seam
    col = np.stack([base * 0.96, base * 0.99, base * 1.03], axis=-1).astype(np.float32)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[..., 0] = np.clip(0.82 + 0.18 * lug - 0.28 * seam, 0.45, 1.0)
    orm[..., 1] = np.clip(0.76 - 0.24 * lug + 0.14 * grime, 0.38, 0.96)
    orm[..., 2] = np.clip(0.42 + 0.28 * lug - 0.20 * grime, 0.15, 0.78)
    hmap = lug * 0.0024 - seam * 0.0020 + wear * 0.0003
    nrm = gw.height_to_normal(hmap, 1.0)
    return np.clip(col, 0.0, 1.0), orm, nrm


def desk_doc_image(w=512, h=640):
    """Toned off-white printed HR form sheet for Linda's desk paper stack."""
    grain = gw.fbm((h, w), 28, 821, 2, periodic=True)
    base = 0.80 - 0.03 * grain
    canvas = np.stack([base * 0.99, base * 0.97, base * 0.91], axis=-1).astype(np.float32)
    _px_frame(canvas, 0, 0, w, h, (0.64, 0.62, 0.56), thick=3)
    ink = (0.14, 0.15, 0.17)
    navy = (0.12, 0.20, 0.34)
    line_c = (0.34, 0.35, 0.38)
    _px_text(canvas, "HALVORSEN STAMPING, INC.", 34, 34, 11, 20, navy, rad=1.6, gap=0.24)
    _px_text(canvas, "PERSONNEL ACTION FORM", 34, 66, 9, 16, ink, rad=1.4, gap=0.24)
    _px_rect(canvas, 32, 94, w - 32, 98, navy)
    # Form metadata rows.
    _px_text(canvas, "EMPLOYEE: HAYES, ROGER", 34, 114, 8, 15, ink, rad=1.3, gap=0.22)
    _px_text(canvas, "DEPT: PRESS LINE 4    DATE: 10/17", 34, 144, 7.5, 14, ink, rad=1.2, gap=0.20)
    _px_rect(canvas, 32, 174, w - 32, 176, (0.56, 0.55, 0.52))
    # Simulated typewritten document lines in three clean paragraphs.
    lengths = [420, 405, 430, 340, 0, 425, 412, 398, 418, 290, 0, 410, 395, 360]
    y = 200
    for ln in lengths:
        if ln == 0:
            y += 18
            continue
        _px_rect(canvas, 36, y, 36 + ln, y + 6, line_c, alpha=0.68)
        y += 22
    # Signature block at bottom.
    _px_rect(canvas, 36, 560, 236, 563, ink)
    _px_text(canvas, "HR REPRESENTATIVE", 36, 572, 6.5, 12, line_c, rad=1.1, gap=0.22)
    _px_rect(canvas, 276, 560, 470, 563, ink)
    _px_text(canvas, "EMPLOYEE SIGNATURE", 276, 572, 6.5, 12, line_c, rad=1.1, gap=0.22)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


def _px_circle(canvas, cx, cy, r, col, alpha=1.0):
    """Filled circle on a top-down float canvas."""
    h, w, _ = canvas.shape
    ix0, ix1 = max(0, int(cx - r - 1)), min(w, int(cx + r + 2))
    iy0, iy1 = max(0, int(cy - r - 1)), min(h, int(cy + r + 2))
    if ix0 >= ix1 or iy0 >= iy1:
        return
    yy, xx = np.mgrid[iy0:iy1, ix0:ix1]
    d = np.hypot(xx - cx, yy - cy)
    a = np.clip((r + 0.6 - d) / 1.2, 0.0, 1.0) * alpha
    c = np.asarray(col, dtype=np.float32)
    canvas[iy0:iy1, ix0:ix1] = canvas[iy0:iy1, ix0:ix1] * (1.0 - a[:, :, None]) + c * a[:, :, None]


def osha_signs_image(w=1024, h=1024):
    """2x4 atlas of crisp 1990s enameled OSHA and stamping-plant wall/column signs."""
    canvas = np.ones((h, w, 3), dtype=np.float32) * 0.90
    tw, th = w // 2, h // 4
    white = (0.93, 0.92, 0.88)
    ink = (0.07, 0.075, 0.085)
    blue = (0.09, 0.27, 0.56)
    red = (0.72, 0.11, 0.09)
    yellow = (0.90, 0.70, 0.08)
    navy = (0.10, 0.17, 0.30)
    grime = gw.fbm((h, w), 18, 911, 3, periodic=True)

    def sign_base(ci, ri, bg, border_c):
        x0, y0 = ci * tw, ri * th
        _px_rect(canvas, x0, y0, x0 + tw, y0 + th, bg)
        _px_frame(canvas, x0 + 6, y0 + 6, x0 + tw - 6, y0 + th - 6, border_c, thick=5)
        for sx in (x0 + 20, x0 + tw - 20):
            for sy in (y0 + 20, y0 + th - 20):
                _px_circle(canvas, sx, sy, 5.5, (0.28, 0.29, 0.30))
        return x0, y0

    # (0, 0): HEARING PROTECTION REQUIRED (OSHA blue NOTICE)
    x0, y0 = sign_base(0, 0, white, blue)
    _px_rect(canvas, x0 + 16, y0 + 16, x0 + tw - 16, y0 + 82, blue)
    _px_text(canvas, "NOTICE", x0 + tw * 0.5, y0 + 28, 24, 42, white, rad=3.2, gap=0.30, align="center")
    _px_text(canvas, "HEARING PROTECTION", x0 + tw * 0.5, y0 + 106, 17, 36, ink, rad=2.6, gap=0.20, align="center")
    _px_text(canvas, "REQUIRED", x0 + tw * 0.5, y0 + 164, 24, 48, blue, rad=3.2, gap=0.26, align="center")

    # (1, 0): SAFETY GLASSES BEYOND THIS POINT
    x0, y0 = sign_base(1, 0, white, blue)
    _px_rect(canvas, x0 + 16, y0 + 16, x0 + tw - 16, y0 + 82, blue)
    _px_text(canvas, "NOTICE", x0 + tw * 0.5, y0 + 28, 24, 42, white, rad=3.2, gap=0.30, align="center")
    _px_text(canvas, "SAFETY GLASSES", x0 + tw * 0.5, y0 + 104, 20, 38, ink, rad=2.8, gap=0.22, align="center")
    _px_text(canvas, "BEYOND THIS POINT", x0 + tw * 0.5, y0 + 164, 17, 36, blue, rad=2.5, gap=0.22, align="center")

    # (0, 1): CAUTION FORKLIFT TRAFFIC
    x0, y0 = sign_base(0, 1, yellow, ink)
    _px_rect(canvas, x0 + 16, y0 + 16, x0 + tw - 16, y0 + 84, ink)
    _px_text(canvas, "CAUTION", x0 + tw * 0.5, y0 + 28, 26, 44, yellow, rad=3.4, gap=0.26, align="center")
    _px_text(canvas, "FORKLIFT TRAFFIC", x0 + tw * 0.5, y0 + 108, 19, 38, ink, rad=2.8, gap=0.22, align="center")
    _px_text(canvas, "WATCH FOR TRUCKS", x0 + tw * 0.5, y0 + 168, 16, 32, ink, rad=2.4, gap=0.22, align="center")

    # (1, 1): LINE 4 - STAMPING
    x0, y0 = sign_base(1, 1, navy, yellow)
    _px_frame(canvas, x0 + 16, y0 + 16, x0 + tw - 16, y0 + th - 16, yellow, thick=3)
    _px_text(canvas, "LINE 4 - STAMPING", x0 + tw * 0.5, y0 + 46, 20, 48, yellow, rad=3.2, gap=0.20, align="center")
    _px_rect(canvas, x0 + 42, y0 + 116, x0 + tw - 42, y0 + 122, yellow)
    _px_text(canvas, "400 TON TANDEM PRESSES", x0 + tw * 0.5, y0 + 148, 14, 30, white, rad=2.2, gap=0.20, align="center")
    _px_text(canvas, "HALVORSEN STAMPING CO.", x0 + tw * 0.5, y0 + 196, 12, 22, (0.76, 0.80, 0.84), rad=1.8, gap=0.22, align="center")

    # (0, 2): DIE STORAGE
    x0, y0 = sign_base(0, 2, yellow, ink)
    _px_rect(canvas, x0 + 16, y0 + 16, x0 + tw - 16, y0 + 92, ink)
    _px_text(canvas, "DIE STORAGE", x0 + tw * 0.5, y0 + 30, 25, 48, yellow, rad=3.4, gap=0.24, align="center")
    _px_text(canvas, "10 TON BRIDGE CRANE", x0 + tw * 0.5, y0 + 118, 16, 34, ink, rad=2.6, gap=0.20, align="center")
    _px_text(canvas, "AUTHORIZED RIGGERS ONLY", x0 + tw * 0.5, y0 + 172, 13, 28, ink, rad=2.1, gap=0.20, align="center")

    # (1, 2): KEEP AISLE CLEAR
    x0, y0 = sign_base(1, 2, white, red)
    _px_rect(canvas, x0 + 16, y0 + 16, x0 + tw - 16, y0 + 82, red)
    _px_text(canvas, "SAFETY FIRST", x0 + tw * 0.5, y0 + 28, 22, 40, white, rad=3.0, gap=0.24, align="center")
    _px_text(canvas, "KEEP AISLE CLEAR", x0 + tw * 0.5, y0 + 106, 20, 42, red, rad=3.0, gap=0.20, align="center")
    _px_text(canvas, "DO NOT STACK IN LANE", x0 + tw * 0.5, y0 + 168, 15, 30, ink, rad=2.2, gap=0.20, align="center")

    # (0, 3): QUALITY CONTROL
    x0, y0 = sign_base(0, 3, white, blue)
    _px_rect(canvas, x0 + 16, y0 + 16, x0 + tw - 16, y0 + 92, blue)
    _px_text(canvas, "QUALITY CONTROL", x0 + tw * 0.5, y0 + 32, 19, 42, white, rad=2.9, gap=0.22, align="center")
    _px_text(canvas, "INSPECTION BENCH", x0 + tw * 0.5, y0 + 114, 18, 36, ink, rad=2.6, gap=0.22, align="center")
    _px_text(canvas, "CHECK FIRST & LAST PC", x0 + tw * 0.5, y0 + 170, 14, 28, blue, rad=2.1, gap=0.20, align="center")

    # (1, 3): FIRE EXTINGUISHER
    x0, y0 = sign_base(1, 3, red, white)
    _px_frame(canvas, x0 + 16, y0 + 16, x0 + tw - 16, y0 + th - 16, white, thick=4)
    _px_text(canvas, "FIRE", x0 + tw * 0.5, y0 + 28, 30, 54, white, rad=3.8, gap=0.28, align="center")
    _px_text(canvas, "EXTINGUISHER", x0 + tw * 0.5, y0 + 100, 22, 42, white, rad=3.0, gap=0.22, align="center")
    # Crisp downward pointing arrow.
    _px_rect(canvas, x0 + tw * 0.5 - 12, y0 + 158, x0 + tw * 0.5 + 12, y0 + 204, white)
    for dy in range(28):
        hw_a = 34 - dy * 1.2
        _px_rect(canvas, x0 + tw * 0.5 - hw_a, y0 + 200 + dy, x0 + tw * 0.5 + hw_a, y0 + 202 + dy, white)

    # Subtle industrial dust & sheen wear across the enameled signs.
    canvas *= (0.94 + 0.06 * grime[:, :, None])
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


def industrial_labels_image(w=512, h=512):
    """2x2 atlas of drum fluid labels, shipping crate/gaylord manifests, and QC clipboard sheet."""
    canvas = np.ones((h, w, 3), dtype=np.float32) * 0.88
    tw, th = w // 2, h // 2
    white = (0.92, 0.91, 0.87)
    ink = (0.09, 0.10, 0.11)
    blue = (0.10, 0.28, 0.58)
    red = (0.72, 0.12, 0.10)
    yellow = (0.88, 0.68, 0.10)

    # (0, 0): HYDRAULIC OIL AW-46 drum label
    x0, y0 = 0, 0
    _px_rect(canvas, x0, y0, x0 + tw, y0 + th, white)
    _px_rect(canvas, x0 + 8, y0 + 8, x0 + tw - 8, y0 + 78, blue)
    _px_text(canvas, "HYDRAULIC OIL", x0 + tw * 0.5, y0 + 28, 12, 26, white, rad=2.0, gap=0.20, align="center")
    _px_text(canvas, "ISO AW-46", x0 + tw * 0.5, y0 + 96, 16, 32, ink, rad=2.4, gap=0.22, align="center")
    _px_text(canvas, "55 GAL - PRESS LUBE", x0 + tw * 0.5, y0 + 144, 9, 18, blue, rad=1.5, gap=0.20, align="center")
    _px_rect(canvas, x0 + 22, y0 + 178, x0 + tw - 22, y0 + 236, yellow)
    _px_frame(canvas, x0 + 22, y0 + 178, x0 + tw - 22, y0 + 236, ink, thick=3)
    _px_text(canvas, "KEEP CONTAINED", x0 + tw * 0.5, y0 + 196, 10, 20, ink, rad=1.7, gap=0.20, align="center")

    # (1, 0): STAMPING LUBE #12 drum label
    x0, y0 = tw, 0
    _px_rect(canvas, x0, y0, x0 + tw, y0 + th, white)
    _px_rect(canvas, x0 + 8, y0 + 8, x0 + tw - 8, y0 + 78, red)
    _px_text(canvas, "STAMPING LUBE", x0 + tw * 0.5, y0 + 28, 12, 26, white, rad=2.0, gap=0.20, align="center")
    _px_text(canvas, "HD COMPOUND 12", x0 + tw * 0.5, y0 + 98, 11, 26, ink, rad=2.0, gap=0.20, align="center")
    _px_text(canvas, "DIE DRAW FLUID", x0 + tw * 0.5, y0 + 144, 10, 20, red, rad=1.6, gap=0.20, align="center")
    _px_rect(canvas, x0 + 22, y0 + 178, x0 + tw - 22, y0 + 236, (0.94, 0.84, 0.78))
    _px_frame(canvas, x0 + 22, y0 + 178, x0 + tw - 22, y0 + 236, red, thick=3)
    _px_text(canvas, "WEAR GLOVES", x0 + tw * 0.5, y0 + 196, 11, 20, red, rad=1.8, gap=0.22, align="center")

    # (0, 1): Shipping pallet / gaylord manifest with barcode
    x0, y0 = 0, th
    _px_rect(canvas, x0, y0, x0 + tw, y0 + th, (0.91, 0.89, 0.84))
    _px_frame(canvas, x0 + 6, y0 + 6, x0 + tw - 6, y0 + th - 6, ink, thick=3)
    _px_text(canvas, "HALVORSEN STAMPING", x0 + tw * 0.5, y0 + 18, 9, 18, ink, rad=1.6, gap=0.20, align="center")
    _px_rect(canvas, x0 + 12, y0 + 44, x0 + tw - 12, y0 + 48, ink)
    _px_text(canvas, "PART: BKT-160", x0 + 18, y0 + 60, 12, 24, ink, rad=2.0, gap=0.22)
    _px_text(canvas, "QTY:  400 PCS", x0 + 18, y0 + 96, 11, 22, ink, rad=1.8, gap=0.22)
    _px_text(canvas, "LINE 4  LOT 1017", x0 + 18, y0 + 130, 9, 18, blue, rad=1.5, gap=0.20)
    # Crisp 1D shipping barcode bars.
    bx = x0 + 22
    for k in range(28):
        bw = 3 if (k * 7 + 3) % 4 == 0 else (6 if (k * 5) % 3 == 0 else 2)
        if bx + bw < x0 + tw - 22:
            _px_rect(canvas, bx, y0 + 166, bx + bw, y0 + 232, ink)
        bx += bw + (3 if k % 2 == 0 else 5)

    # (1, 1): QC Inspection Sheet for clipboard
    x0, y0 = tw, th
    _px_rect(canvas, x0, y0, x0 + tw, y0 + th, (0.92, 0.91, 0.86))
    _px_rect(canvas, x0 + 10, y0 + 10, x0 + tw - 10, y0 + 46, blue)
    _px_text(canvas, "QC CHECK LOG", x0 + tw * 0.5, y0 + 18, 11, 20, white, rad=1.8, gap=0.22, align="center")
    _px_text(canvas, "DIE 31-407  BKT-160", x0 + 16, y0 + 58, 8, 15, ink, rad=1.4, gap=0.20)
    for r in range(6):
        ry = y0 + 88 + r * 26
        _px_rect(canvas, x0 + 14, ry + 18, x0 + tw - 14, ry + 20, (0.55, 0.56, 0.58))
        _px_text(canvas, f"0{6 + r}:00  OK  0.002", x0 + 18, ry, 8, 14, (0.10, 0.42, 0.18) if r != 3 else red, rad=1.4, gap=0.18)

    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


def rack_shipping_labels_image(w=1024, h=1024):
    """2x2 atlas of distinct Halvorsen & supplier shipping labels so warehouse racks never look copy-pasted:
    (0,0) BKT-160, (1,0) STAMP-084, (0,1) DIE-LUBE 55G, (1,1) MERIDIAN COIL."""
    canvas = np.ones((h, w, 3), dtype=np.float32) * 0.92
    tw, th = w // 2, h // 2
    ink = (0.06, 0.06, 0.07)
    blue = (0.10, 0.24, 0.50)
    red = (0.68, 0.13, 0.10)
    amber = (0.84, 0.64, 0.14)
    white = (0.95, 0.94, 0.91)

    def _barcode(x0, y0, seed_k):
        bx = x0 + 36
        for k in range(34):
            bw = 5 if (k * seed_k + 3) % 4 == 0 else (9 if (k * (seed_k + 2)) % 3 == 0 else 3)
            if bx + bw < x0 + tw - 36:
                _px_rect(canvas, bx, y0 + 332, bx + bw, y0 + 456, ink)
            bx += bw + (5 if k % 2 == 0 else 8)

    # (0, 0): HALVORSEN STAMPING - PART: BKT-160 (classic off-white production manifest)
    x0, y0 = 0, 0
    _px_rect(canvas, x0, y0, x0 + tw, y0 + th, (0.91, 0.89, 0.84))
    _px_frame(canvas, x0 + 14, y0 + 14, x0 + tw - 14, y0 + th - 14, ink, thick=6)
    _px_text(canvas, "HALVORSEN STAMPING", x0 + tw * 0.5, y0 + 36, 18, 36, ink, rad=3.0, gap=0.20, align="center")
    _px_rect(canvas, x0 + 24, y0 + 88, x0 + tw - 24, y0 + 96, ink)
    _px_text(canvas, "PART: BKT-160", x0 + 36, y0 + 122, 24, 48, ink, rad=3.8, gap=0.22)
    _px_text(canvas, "QTY:  400 PCS", x0 + 36, y0 + 194, 21, 42, ink, rad=3.4, gap=0.22)
    _px_text(canvas, "LINE 4   LOT 1017", x0 + 36, y0 + 260, 18, 34, blue, rad=2.8, gap=0.20)
    _barcode(x0, y0, 7)

    # (1, 0): HALVORSEN STAMPING - PART: STAMP-084 (pale thermal yellow-cream tag with amber header)
    x0, y0 = tw, 0
    _px_rect(canvas, x0, y0, x0 + tw, y0 + th, (0.94, 0.90, 0.76))
    _px_rect(canvas, x0 + 14, y0 + 14, x0 + tw - 14, y0 + 96, amber)
    _px_frame(canvas, x0 + 14, y0 + 14, x0 + tw - 14, y0 + th - 14, ink, thick=5)
    _px_text(canvas, "WORK IN PROCESS", x0 + tw * 0.5, y0 + 36, 20, 38, ink, rad=3.2, gap=0.22, align="center")
    _px_text(canvas, "PART: STAMP-084", x0 + 34, y0 + 122, 22, 46, ink, rad=3.6, gap=0.20)
    _px_text(canvas, "QTY:  250 PCS  LH", x0 + 34, y0 + 194, 19, 38, ink, rad=3.2, gap=0.20)
    _px_text(canvas, "PRESS 2  BAY B-04", x0 + 34, y0 + 258, 17, 32, red, rad=2.8, gap=0.20)
    _barcode(x0, y0, 5)

    # (0, 1): MIDWEST LUBE SUPPLY - DIE-LUBE 55G (supplier consumable carton label with red banner)
    x0, y0 = 0, th
    _px_rect(canvas, x0, y0, x0 + tw, y0 + th, (0.93, 0.92, 0.89))
    _px_rect(canvas, x0 + 14, y0 + 14, x0 + tw - 14, y0 + 104, red)
    _px_frame(canvas, x0 + 14, y0 + 14, x0 + tw - 14, y0 + th - 14, ink, thick=5)
    _px_text(canvas, "MIDWEST LUBE CO.", x0 + tw * 0.5, y0 + 38, 20, 40, white, rad=3.2, gap=0.20, align="center")
    _px_text(canvas, "DIE-LUBE 55G", x0 + 36, y0 + 132, 25, 50, ink, rad=4.0, gap=0.22)
    _px_text(canvas, "HD SYNTH DRAW FLUID", x0 + 36, y0 + 206, 17, 34, red, rad=2.8, gap=0.18)
    _px_text(canvas, "BATCH 95-408  STORE DRY", x0 + 36, y0 + 266, 15, 28, ink, rad=2.4, gap=0.18)
    _barcode(x0, y0, 11)

    # (1, 1): MERIDIAN COIL CORP - CRS 1018 supplier receiving tag with navy header
    x0, y0 = tw, th
    _px_rect(canvas, x0, y0, x0 + tw, y0 + th, (0.90, 0.91, 0.90))
    _px_rect(canvas, x0 + 14, y0 + 14, x0 + tw - 14, y0 + 102, blue)
    _px_frame(canvas, x0 + 14, y0 + 14, x0 + tw - 14, y0 + th - 14, ink, thick=5)
    _px_text(canvas, "MERIDIAN COIL", x0 + tw * 0.5, y0 + 36, 22, 42, white, rad=3.4, gap=0.22, align="center")
    _px_text(canvas, "CRS 1018  14 GA", x0 + 36, y0 + 130, 22, 46, ink, rad=3.6, gap=0.20)
    _px_text(canvas, "PO 95-4418  4200 LB", x0 + 36, y0 + 202, 18, 36, ink, rad=3.0, gap=0.18)
    _px_text(canvas, "DETROIT, MI  RECV OK", x0 + 36, y0 + 264, 16, 30, blue, rad=2.6, gap=0.18)
    _barcode(x0, y0, 13)

    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


def wall_clock_image(size=512):
    """High-contrast industrial factory wall clock dial: clean off-white face, bold black ticks & numerals 1-12."""
    canvas = np.ones((size, size, 3), dtype=np.float32) * 0.93
    cx = cy = size * 0.5
    rad = size * 0.47
    ink = (0.05, 0.055, 0.065)
    soft = (0.28, 0.30, 0.32)

    # Subtle radial vignette near bezel edge so dial feels inset behind glass.
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    rr = np.hypot(xx - cx, yy - cy) / rad
    shade = np.clip(1.0 - 0.14 * np.clip((rr - 0.78) / 0.24, 0.0, 1.0), 0.78, 1.0)
    canvas *= shade[:, :, None]

    # Outer precision track ring.
    ring_mask = (np.abs(rr - 0.945) < 0.018).astype(np.float32)
    canvas = canvas * (1.0 - ring_mask[:, :, None]) + np.asarray(ink, dtype=np.float32) * ring_mask[:, :, None]

    # 60 minute ticks and 12 bold hour bars.
    for m_idx in range(60):
        ang = -math.pi * 0.5 + m_idx * (2.0 * math.pi / 60.0)
        ca, sa = math.cos(ang), math.sin(ang)
        is_hr = (m_idx % 5 == 0)
        r0 = rad * (0.81 if is_hr else 0.87)
        r1 = rad * 0.93
        _wb_line(canvas, cx + ca * r0, cy + sa * r0, cx + ca * r1, cy + sa * r1, ink, rad=4.2 if is_hr else 1.7, alpha=0.98)

    # Bold high-contrast clock numerals 1..12 (placed inside the hour markers).
    r_num = rad * 0.67
    for hr in range(1, 13):
        ang = -math.pi * 0.5 + hr * (2.0 * math.pi / 12.0)
        nx = cx + math.cos(ang) * r_num
        ny = cy + math.sin(ang) * r_num
        lbl = str(hr)
        is_two = len(lbl) > 1
        cw = 16 if is_two else 22
        ch = 34 if is_two else 38
        _px_text(canvas, lbl, nx, ny - ch * 0.5, cw, ch, ink, rad=2.6 if is_two else 3.2,
                 gap=0.30 if is_two else 0.20, align="center", alpha=0.98)

    # Subtle brand stamp under 12 and quartz line above 6.
    _px_text(canvas, "HALVORSEN", cx, cy - rad * 0.34, 8, 14, soft, rad=1.4, gap=0.26, align="center", alpha=0.85)
    _px_text(canvas, "DETROIT", cx, cy + rad * 0.25, 7, 12, soft, rad=1.3, gap=0.28, align="center", alpha=0.78)
    _px_circle(canvas, cx, cy, 10.0, ink)

    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


def staging_wall_placard_image(w=512, h=384):
    """Crisp industrial OSHA/shipping staging wall placard (STAGING BAY B - LINE 4 SHIPPING)."""
    canvas = np.ones((h, w, 3), dtype=np.float32) * 0.90
    yel = (0.90, 0.70, 0.09)
    ink = (0.06, 0.065, 0.075)
    red = (0.68, 0.11, 0.09)
    wht = (0.95, 0.94, 0.90)
    # Outer black industrial border + safety yellow OSHA CAUTION header band.
    canvas[:14, :] = ink
    canvas[h - 14:, :] = ink
    canvas[:, :14] = ink
    canvas[:, w - 14:] = ink
    canvas[14:110, 14:w - 14] = yel
    canvas[110:118, 14:w - 14] = ink
    # Bold CAUTION header + staging rules body lines.
    _px_text(canvas, "STAGING BAY B", w * 0.5, 36, 28, 52, ink, rad=4.2, gap=0.22, align="center")
    _px_text(canvas, "LINE 4 SHIPPING & DISPATCH", w * 0.5, 138, 14, 26, red, rad=2.4, gap=0.20, align="center")
    canvas[176:180, 36:w - 36] = (0.28, 0.30, 0.32)
    _px_text(canvas, "1. TAG EVERY SKID WITH LOT CARD", 36, 200, 11, 22, ink, rad=1.8, gap=0.18, align="left")
    _px_text(canvas, "2. MAX STACK HEIGHT: 2 BINS", 36, 240, 11, 22, ink, rad=1.8, gap=0.18, align="left")
    _px_text(canvas, "3. WATCH FOR FORKLIFT TRAFFIC", 36, 280, 11, 22, ink, rad=1.8, gap=0.18, align="left")
    canvas[320:366, 24:w - 24] = red
    _px_text(canvas, "KEEP FIRE HOSE CABINET CLEAR", w * 0.5, 333, 12, 22, wht, rad=1.9, gap=0.18, align="center")
    # Subtle factory aging grain.
    grime = gw.fbm((h, w), 14, 1188, 3, periodic=True)
    canvas *= (0.93 + 0.07 * grime[:, :, None])
    return np.clip(canvas[::-1], 0.0, 1.0)


def staging_stencil_image(w=512, h=192):
    """Transparent RGBA floor stencil reading STAGING in worn safety-yellow paint."""
    canvas = np.zeros((h, w, 3), dtype=np.float32)
    alpha = np.zeros((h, w, 3), dtype=np.float32)
    yel = (0.92, 0.72, 0.10)
    _px_text(canvas, "STAGING", w * 0.5, 44, 46, 100, yel, rad=6.8, gap=0.22, align="center", alpha=1.0)
    _px_text(alpha, "STAGING", w * 0.5, 44, 46, 100, (1.0, 1.0, 1.0), rad=6.8, gap=0.22, align="center", alpha=1.0)
    wear = gw.fbm((h, w), 28, 977, 3, periodic=True)
    a = np.clip(alpha[:, :, 0] * (0.70 + 0.30 * wear), 0.0, 0.92)
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    rgba[:, :, 3] = a[::-1]
    return rgba


def tire_scuff_image(w=512, h=256):
    """Transparent RGBA subtle forklift rubber tire track marks along concrete aisles."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / w
    v = yy / h
    # Two parallel wheel track bands around v = 0.26 and v = 0.74.
    b1 = np.exp(-((v - 0.26) / 0.085) ** 2)
    b2 = np.exp(-((v - 0.74) / 0.085) ** 2)
    fade_x = np.sin(np.clip(u, 0.0, 1.0) * math.pi) ** 0.45
    noise = gw.fbm((h, w), 18, 953, 3, periodic=True)
    streak = gw.fbm((h, w), 64, 955, 2, periodic=True)
    a = np.clip((b1 + b2) * fade_x * (0.14 + 0.22 * noise + 0.08 * streak), 0.0, 0.34)
    rgba = np.zeros((h, w, 4), dtype=np.float32)
    rgba[:, :, 0] = 0.09
    rgba[:, :, 1] = 0.09
    rgba[:, :, 2] = 0.085
    rgba[:, :, 3] = a[::-1]
    return rgba


def coil_end_images(size=512, seed=713):
    """Concentric cold-rolled steel sheet wrap end-face texture (albedo, ORM, normal) for planar circular UVs."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size - 0.5
    rr = np.hypot(xx, yy) * 2.0
    ang = np.arctan2(yy, xx)
    # Tight concentric wrap layers (approx. 55 laps across coil radius) plus subtle mill-oil banding.
    laps = 0.5 + 0.5 * np.sin(rr * math.pi * 112.0 + 0.35 * np.sin(rr * 19.0))
    macro_band = 0.5 + 0.5 * np.sin(rr * math.pi * 14.0 + 0.7)
    fine_grain = gw.fbm((size, size), 28, seed, 2, periodic=True)
    aniso = 0.04 * np.cos(ang * 2.0 + 0.6)
    base_v = np.clip(0.46 + 0.09 * laps + 0.06 * macro_band + 0.04 * (fine_grain - 0.5) + aniso, 0.18, 0.78)
    col = np.stack([base_v * 0.96, base_v * 0.99, base_v * 1.04], axis=-1).astype(np.float32)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 0] = np.clip(0.78 + 0.22 * laps, 0.55, 1.0)
    orm[:, :, 1] = np.clip(0.32 + 0.16 * (1.0 - laps) + 0.08 * (1.0 - macro_band), 0.22, 0.62)
    orm[:, :, 2] = 0.78
    nrm = gw.height_to_normal(laps * 0.00028 + macro_band * 0.00012, 1.0)
    return col, orm, nrm


def reject_stencil_image(w=512, h=256):
    """Crisp industrial white stencil 'REJECT / SCRAP' on textured crimson molded HDPE for the QC reject bin."""
    grain = gw.fbm((h, w), 24, 811, 2, periodic=True)
    canvas = np.zeros((h, w, 3), dtype=np.float32)
    canvas[:, :, 0] = np.clip(0.56 + 0.05 * (grain - 0.5), 0.0, 1.0)
    canvas[:, :, 1] = np.clip(0.09 + 0.02 * (grain - 0.5), 0.0, 1.0)
    canvas[:, :, 2] = np.clip(0.08 + 0.02 * (grain - 0.5), 0.0, 1.0)
    wht = (0.92, 0.91, 0.87)
    _px_frame(canvas, 18, 18, w - 18, h - 18, wht, thick=5, alpha=0.88)
    _px_text(canvas, "REJECT", w * 0.5, 52, 42, 66, wht, rad=4.2, gap=0.28, align="center", alpha=0.92)
    _px_rect(canvas, 56, 134, w - 56, 141, wht, alpha=0.82)
    _px_text(canvas, "SCRAP PARTS ONLY", w * 0.5, 166, 16, 32, wht, rad=2.1, gap=0.24, align="center", alpha=0.88)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


def nameplate_image(w=512, h=128):
    """1990s brushed-brass and walnut executive desk nameplate: 'L. MARSH - HR'."""
    grain = gw.fbm((h, w), 16, 829, 2, periodic=True)
    canvas = np.zeros((h, w, 3), dtype=np.float32)
    # Dark brushed bronze/charcoal engraved plate face with brass border.
    canvas[:, :, 0] = np.clip(0.11 + 0.03 * grain, 0.0, 1.0)
    canvas[:, :, 1] = np.clip(0.09 + 0.025 * grain, 0.0, 1.0)
    canvas[:, :, 2] = np.clip(0.07 + 0.02 * grain, 0.0, 1.0)
    brass = (0.86, 0.72, 0.36)
    _px_frame(canvas, 8, 8, w - 8, h - 8, brass, thick=4, alpha=0.95)
    _px_text(canvas, "L. MARSH - HR", w * 0.5, 22, 22, 42, brass, rad=2.6, gap=0.28, align="center", alpha=0.96)
    _px_text(canvas, "HUMAN RESOURCES", w * 0.5, 78, 12, 22, (0.78, 0.68, 0.42), rad=1.6, gap=0.30, align="center", alpha=0.90)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


def nema_placard_image(w=512, h=384):
    """OSHA DANGER 480 VOLTS high-voltage placard for NEMA 12 press control enclosures."""
    canvas = np.ones((h, w, 3), dtype=np.float32) * np.array([0.93, 0.92, 0.89], dtype=np.float32)
    blk = (0.06, 0.06, 0.07)
    red = (0.78, 0.08, 0.06)
    wht = (0.96, 0.95, 0.92)
    # Outer black border + classic OSHA black header with red DANGER oval.
    _px_frame(canvas, 10, 10, w - 10, h - 10, blk, thick=10, alpha=0.98)
    canvas[26:162, 26:w - 26] = blk
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ov = ((xx - w * 0.5) / (w * 0.40)) ** 2 + ((yy - 94.0) / 56.0) ** 2
    canvas[ov < 1.0] = wht
    canvas[ov < 0.87] = red
    _px_text(canvas, "DANGER", w * 0.5, 62, 34, 64, wht, rad=4.2, gap=0.22, align="center", alpha=0.98)
    _px_text(canvas, "480 VOLTS", w * 0.5, 194, 34, 62, blk, rad=4.0, gap=0.20, align="center", alpha=0.98)
    _px_text(canvas, "AUTHORIZED", w * 0.5, 282, 16, 28, blk, rad=2.1, gap=0.24, align="center", alpha=0.94)
    _px_text(canvas, "PERSONNEL ONLY", w * 0.5, 322, 16, 28, blk, rad=2.1, gap=0.24, align="center", alpha=0.94)
    # Subtle industrial wear & corner screw marks.
    wear = gw.fbm((h, w), 20, 861, 2, periodic=True)
    canvas *= (0.93 + 0.07 * wear[:, :, None])
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


def granite_images(size=512, seed=811):
    """Mitutoyo-style polished dark black diabase metrology surface plate with ultra-fine mineral speckles."""
    rng = np.random.default_rng(seed)
    lo = gw.fbm((size, size), 8, seed, 3, periodic=True)
    fine = rng.random((size, size), dtype=np.float32)
    micro = rng.random((size, size), dtype=np.float32)
    # Deep jet-black granite base with crisp sub-millimeter quartz & feldspar pinpoints (never coarse gravel).
    speck1 = (fine > 0.90).astype(np.float32) * (0.045 + 0.045 * micro)
    speck2 = (fine > 0.978).astype(np.float32) * (0.09 + 0.07 * micro)
    v = 0.042 + 0.012 * lo + speck1 + speck2
    col = np.stack([v * 0.94, v * 0.97, v * 1.05], axis=-1).astype(np.float32)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 1] = np.clip(0.16 + 0.05 * (1.0 - lo) - 0.02 * (speck2 > 0), 0.13, 0.23)
    orm[:, :, 2] = 0.05
    return np.clip(col, 0.0, 1.0), orm


def precision_steel_images(size=256, seed=821):
    """Crisp precision-ground brushed stainless steel for metrology height gauges, fixtures, and cabinet hardware."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    streak = gw.fbm((size, size // 8), 28, seed, 2, periodic=True)
    streak = np.repeat(streak, 8, axis=1)
    fine = gw.fbm((size, size), 56, seed + 5, 2, periodic=True)
    v = np.clip(0.78 + 0.08 * (streak - 0.5) + 0.04 * (fine - 0.5), 0.62, 0.92)
    col = np.stack([v * 0.97, v * 0.99, v * 1.02], axis=-1).astype(np.float32)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 1] = np.clip(0.24 + 0.07 * (1.0 - streak), 0.18, 0.34)
    orm[:, :, 2] = 0.90
    nrm = gw.height_to_normal(streak * 0.000045 + fine * 0.000018, 1.0)
    return col, orm, nrm


def height_gauge_dial_image(size=256):
    """Crisp circular Mitutoyo-style white dial indicator face with 100 graduations and red pointer needle."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    cx, cy = size * 0.5, size * 0.5
    dx, dy = xx - cx, yy - cy
    r = np.hypot(dx, dy) / (size * 0.5)
    ang = np.arctan2(dy, dx)
    canvas = np.ones((size, size, 3), dtype=np.float32) * np.array([0.95, 0.94, 0.90], dtype=np.float32)
    # Dark outer dial ring + 50 fine graduation ticks + 10 bold major ticks.
    canvas[(r > 0.92) & (r <= 1.0)] = (0.14, 0.15, 0.16)
    canvas[(r > 0.88) & (r <= 0.92)] = (0.28, 0.30, 0.32)
    tick_minor = (r > 0.72) & (r < 0.87) & (np.abs(np.sin(ang * 25.0)) < 0.11)
    tick_major = (r > 0.64) & (r < 0.87) & (np.abs(np.sin(ang * 5.0)) < 0.075)
    canvas[tick_minor] = (0.12, 0.12, 0.13)
    canvas[tick_major] = (0.04, 0.04, 0.05)
    _px_text(canvas, "MITUTOYO", cx, size * 0.30, 9, 16, (0.08, 0.10, 0.12), rad=1.2, gap=0.22, align="center", alpha=0.92)
    _px_text(canvas, ".001 IN", cx, size * 0.64, 9, 15, (0.15, 0.15, 0.16), rad=1.1, gap=0.22, align="center", alpha=0.88)
    # Crisp red pointer needle angled toward ~11 o'clock + black center pivot cap.
    na = -math.radians(125.0)
    nx_u, ny_u = math.cos(na), math.sin(na)
    proj = dx * nx_u + dy * ny_u
    perp = np.abs(-dx * ny_u + dy * nx_u)
    needle = (proj > -size * 0.09) & (proj < size * 0.39) & (perp < 2.6)
    canvas[needle] = (0.82, 0.10, 0.08)
    canvas[r < 0.085] = (0.08, 0.09, 0.10)
    rgba = np.ones((size, size, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


def banker_label_image(w=256, h=128):
    """Printed archival banker's box front label: 'FY95 PERSONNEL'."""
    canvas = np.ones((h, w, 3), dtype=np.float32) * np.array([0.92, 0.90, 0.84], dtype=np.float32)
    ink = (0.07, 0.09, 0.14)
    navy = (0.10, 0.18, 0.34)
    _px_frame(canvas, 6, 6, w - 6, h - 6, navy, thick=4, alpha=0.95)
    canvas[10:34, 10:w - 10] = navy
    _px_text(canvas, "HALVORSEN STAMPING - HR", w * 0.5, 16, 7, 13, (0.94, 0.93, 0.89), rad=1.0, gap=0.18, align="center", alpha=0.96)
    _px_text(canvas, "FY95 PERSONNEL", w * 0.5, 48, 12, 26, ink, rad=1.8, gap=0.18, align="center", alpha=0.98)
    canvas[88:91, 20:w - 20] = (0.35, 0.38, 0.42)
    _px_text(canvas, "ACTIVE RECORDS  BOX 04", w * 0.5, 98, 7, 13, (0.20, 0.22, 0.26), rad=1.0, gap=0.18, align="center", alpha=0.90)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


def office_fabric_images(size=256, seed=853):
    """Woven 1990s charcoal-slate office upholstery fabric (albedo, ORM, normal)."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    twill = 0.5 + 0.5 * np.sin((xx + yy) * 0.85) * np.cos((xx - yy) * 0.85)
    weave = 0.5 + 0.5 * np.sin(xx * 1.4) * np.sin(yy * 1.4)
    fb = gw.fbm((size, size), 12, seed, 2, periodic=True)
    v = np.clip(0.84 + 0.08 * twill + 0.05 * (fb - 0.5), 0.65, 1.0)
    col = np.stack([v * 0.96, v * 0.98, v * 1.00], axis=-1).astype(np.float32)
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 1] = np.clip(0.90 + 0.06 * (1.0 - twill), 0.86, 0.98)
    orm[:, :, 2] = 0.0
    nrm = gw.height_to_normal(twill * 0.00022 + weave * 0.00014, 1.0)
    return col, orm, nrm


def _flat_normal(size=32):
    nrm = np.empty((size, size, 3), dtype=np.float32)
    nrm[:, :, 0] = 0.5
    nrm[:, :, 1] = 0.5
    nrm[:, :, 2] = 1.0
    return nrm


def _matte_orm(roughness=0.92, size=32):
    orm = np.ones((size, size, 3), dtype=np.float32)
    orm[:, :, 1] = roughness
    orm[:, :, 2] = 0.0
    return orm


def mezzanine_scoreboard_image(w=1024, h=384):
    """Bold wall-mounted industrial LED production scoreboard: LINE 4 OUTPUT / DAYS WITHOUT LTA."""
    canvas = np.zeros((h, w, 3), dtype=np.float32)
    # Dark satin charcoal enameled steel panel background with subtle brushed grain.
    rng = np.random.default_rng(4042)
    grain = rng.normal(0.0, 0.008, (h, w, 1)).astype(np.float32)
    canvas[:, :, :] = np.clip(np.array([0.055, 0.062, 0.072], dtype=np.float32) + grain, 0.02, 0.14)

    # Outer safety-yellow pinstripe border and recessed dark LED window bezels.
    yel = np.array([0.92, 0.72, 0.10], dtype=np.float32)
    wht = np.array([0.88, 0.90, 0.92], dtype=np.float32)
    dim = np.array([0.020, 0.022, 0.025], dtype=np.float32)
    led_red = np.array([0.98, 0.16, 0.08], dtype=np.float32)
    led_amb = np.array([0.98, 0.62, 0.08], dtype=np.float32)
    led_grn = np.array([0.14, 0.92, 0.34], dtype=np.float32)

    canvas[10:18, 12:w - 12] = yel
    canvas[h - 18:h - 10, 12:w - 12] = yel
    canvas[10:h - 10, 12:20] = yel
    canvas[10:h - 10, w - 20:w - 12] = yel

    # Header banner stripe.
    canvas[22:86, 24:w - 24] = np.array([0.10, 0.14, 0.20], dtype=np.float32)
    canvas[84:88, 24:w - 24] = yel
    _px_text(canvas, "HALVORSEN STAMPING   LINE 4 PRODUCTION", w * 0.5, 36, 17, 34, yel, rad=2.6, gap=0.22, align="center")

    # Vertical divider between LINE 4 OUTPUT (left) and DAYS WITHOUT LTA (right).
    canvas[96:h - 26, 560:566] = np.array([0.22, 0.25, 0.28], dtype=np.float32)

    # Left panel: LINE 4 OUTPUT + TARGET LED windows.
    _px_text(canvas, "LINE 4 OUTPUT", 292, 108, 16, 30, wht, rad=2.3, gap=0.22, align="center")
    canvas[154:254, 48:532] = dim
    canvas[150:154, 44:536] = np.array([0.22, 0.24, 0.26], dtype=np.float32)
    canvas[254:258, 44:536] = np.array([0.22, 0.24, 0.26], dtype=np.float32)
    _px_text(canvas, "4820", 290, 172, 34, 64, led_red, rad=4.6, gap=0.28, align="center")
    _px_text(canvas, "SHIFT TARGET  5200    BKT-160", 292, 278, 13, 24, led_amb, rad=2.0, gap=0.22, align="center")
    _px_text(canvas, "STATUS: RUNNING", 292, 322, 12, 22, led_grn, rad=1.9, gap=0.22, align="center")

    # Right panel: DAYS WITHOUT LTA safety counter.
    _px_text(canvas, "DAYS WITHOUT LTA", 786, 108, 16, 30, wht, rad=2.3, gap=0.22, align="center")
    canvas[154:254, 600:972] = dim
    canvas[150:154, 596:976] = np.array([0.22, 0.24, 0.26], dtype=np.float32)
    canvas[254:258, 596:976] = np.array([0.22, 0.24, 0.26], dtype=np.float32)
    _px_text(canvas, "212", 786, 172, 34, 64, led_grn, rad=4.6, gap=0.30, align="center")
    _px_text(canvas, "RECORD: 340 DAYS", 786, 278, 13, 24, wht, rad=1.9, gap=0.22, align="center")
    _px_text(canvas, "SAFETY FIRST", 786, 322, 12, 22, yel, rad=1.9, gap=0.22, align="center")

    return np.clip(canvas[::-1], 0.0, 1.0)


def build_materials():
    m = pe.build_materials()
    m["concrete"] = gw.ph_material("pf_concrete", "concrete_floor_worn_001", 1024, vertex_color=True, tile_m=3.0)
    win = gw.np_image("pf_window_color", window_image())
    m["window"] = gw.pbr_material("pf_window", color=win, roughness=0.15, emission=(1.0, 1.0, 1.0), emission_strength=1.0, double_sided=True)
    nt = m["window"].node_tree
    tex = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
    nt.links.new(tex.outputs["Color"], next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED").inputs["Emission Color"])
    m["amber"] = gw.pbr_material("pf_strobe_amber", base=(0.8, 0.45, 0.05), roughness=0.3, emission=(1.0, 0.55, 0.08), emission_strength=0.4)
    # Machine enamel lifted out of crushed black shadows with worn machined edge highlights, while keeping matte crown anti-glare.
    m["press"] = kit.chipped_paint("pf_press_paint", (0.37, 0.47, 0.56), seed=41, roughness=0.72, metal_chip=0.14)
    m["press_crown"] = kit.chipped_paint("pf_press_crown_paint", (0.33, 0.42, 0.51), seed=45, coverage=0.992, oil=0.16, roughness=0.88, metal_chip=0.02)
    m["guardy"] = kit.chipped_paint("pf_guard_paint", (0.85, 0.64, 0.09), seed=43, coverage=0.975, roughness=0.80, metal_chip=0.06)
    m["die"] = kit.chipped_paint("pf_die_paint", (0.50, 0.18, 0.13), seed=47, under=(0.18, 0.15, 0.14), coverage=0.992, oil=0.55, roughness=0.80, metal_chip=0.05)
    m["highbay"] = gw.pbr_material("pf_highbay_lens", base=(0.95, 0.93, 0.88), roughness=0.3, emission=(1.0, 0.95, 0.86), emission_strength=6.0)
    for k, col in (("red", (1.0, 0.08, 0.05)), ("yellow", (1.0, 0.7, 0.05)), ("green", (0.1, 1.0, 0.25))):
        m["andon_" + k] = gw.pbr_material("pf_andon_" + k, base=tuple(c * 0.6 for c in col), roughness=0.3, emission=col, emission_strength=4.0)
    # Top 3-tier industrial stack-light lenses for Presses 2, 3, and 4 (driven dynamically in plant_3d.js).
    for k, col in (("red", (1.0, 0.10, 0.06)), ("amber", (1.0, 0.62, 0.08)), ("green", (0.12, 1.0, 0.30))):
        m["stack_" + k] = gw.pbr_material("pf_press_stack_" + k, base=tuple(c * 0.55 for c in col), roughness=0.22,
                                          emission=col, emission_strength=2.6)
    # Wall-mounted LINE 4 OUTPUT / DAYS WITHOUT LTA digital LED scoreboard above the mezzanine.
    sb_img = gw.np_image("pf_mezz_scoreboard_color", mezzanine_scoreboard_image())
    sb_orm = gw.np_image("pf_mezz_scoreboard_orm", _matte_orm(0.28, 32), "Non-Color")
    m["scoreboard"] = gw.pbr_material("pf_mezz_scoreboard", color=sb_img,
                                      normal=gw.np_image("pf_mezz_sb_normal", _flat_normal(32), "Non-Color"),
                                      orm=sb_orm, emission=(1.0, 1.0, 1.0), emission_strength=1.15)
    nt_sb = m["scoreboard"].node_tree
    tex_sb = next(n for n in nt_sb.nodes if n.type == "TEX_IMAGE" and n.image == sb_img)
    nt_sb.links.new(tex_sb.outputs["Color"], next(n for n in nt_sb.nodes if n.type == "BSDF_PRINCIPLED").inputs["Emission Color"])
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
    flat_nrm = gw.np_image("pf_flat_normal", _flat_normal(32), "Non-Color")
    matte_orm = gw.np_image("pf_matte_paper_orm", _matte_orm(0.92, 32), "Non-Color")
    m["whiteboard"] = gw.pbr_material("pf_whiteboard", color=gw.np_image("pf_whiteboard_color", whiteboard_image()),
                                      normal=flat_nrm, roughness=0.28, metallic=0.0)
    # Press HMI PLC readout screen: crisp backlit display, explicit flat normal + ORM so no class bump attaches.
    hmi_img = gw.np_image("pf_hmi_color", hmi_image())
    hmi_orm = gw.np_image("pf_hmi_orm", _matte_orm(0.22, 32), "Non-Color")
    m["hmi"] = gw.pbr_material("pf_hmi_screen", color=hmi_img, normal=flat_nrm, orm=hmi_orm,
                               emission=(1.0, 1.0, 1.0), emission_strength=0.72)
    nt = m["hmi"].node_tree
    tex = next(n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image == hmi_img)
    nt.links.new(tex.outputs["Color"], next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED").inputs["Emission Color"])
    # Column safety bump-guard diagonal yellow/black hazard stripes.
    h_col, h_orm, h_nrm = column_hazard_images(512)
    m["col_hazard"] = gw.pbr_material("pf_col_hazard", color=gw.np_image("pf_col_hazard_color", h_col),
                                      normal=gw.np_image("pf_col_hazard_normal", h_nrm, "Non-Color"),
                                      orm=gw.np_image("pf_col_hazard_orm", h_orm[::2, ::2], "Non-Color"))
    # Smooth molded ABS plastic for the office CRT monitor, keyboard, mouse, and desk phone.
    a_col, a_orm, a_nrm = abs_plastic_images(256)
    m["abs_plastic"] = gw.pbr_material("pf_abs_plastic", color=gw.np_image("pf_abs_plastic_color", a_col),
                                       normal=gw.np_image("pf_abs_plastic_normal", a_nrm, "Non-Color"),
                                       orm=gw.np_image("pf_abs_plastic_orm", a_orm[::2, ::2], "Non-Color"), vertex_color=True)
    # Oiled cold-rolled stamped steel for bracket stacks in wire cages and open tubs.
    s_col, s_orm, s_nrm = stamped_steel_images(256)
    m["stamped_steel"] = gw.pbr_material("pf_stamped_steel", color=gw.np_image("pf_stamped_steel_color", s_col),
                                         normal=gw.np_image("pf_stamped_steel_normal", s_nrm, "Non-Color"),
                                         orm=gw.np_image("pf_stamped_steel_orm", s_orm[::2, ::2], "Non-Color"), vertex_color=True)
    # Office printed paper materials (explicit flat normal + matte ORM to prevent procedural plaster bump).
    m["calendar"] = gw.pbr_material("pf_calendar", color=gw.np_image("pf_calendar_color", calendar_image()),
                                    normal=flat_nrm, orm=matte_orm)
    m["cork_notices"] = gw.pbr_material("pf_cork_notices", color=gw.np_image("pf_cork_notices_color", cork_notices_image()),
                                        normal=flat_nrm, orm=matte_orm)
    m["envelope"] = gw.pbr_material("pf_envelope", color=gw.np_image("pf_envelope_color", envelope_image()),
                                    normal=flat_nrm, orm=matte_orm)
    m["desk_doc"] = gw.pbr_material("pf_desk_doc", color=gw.np_image("pf_desk_doc_color", desk_doc_image()),
                                    normal=flat_nrm, orm=matte_orm)
    # Industrial OSHA wall/column signs, drum/shipping labels, round factory clock face, floor stencil & tire scuffs.
    satin_orm = gw.np_image("pf_satin_sign_orm", _matte_orm(0.42, 32), "Non-Color")
    m["osha_signs"] = gw.pbr_material("pf_osha_signs", color=gw.np_image("pf_osha_signs_color", osha_signs_image()),
                                      normal=flat_nrm, orm=satin_orm)
    m["ind_labels"] = gw.pbr_material("pf_ind_labels", color=gw.np_image("pf_ind_labels_color", industrial_labels_image()),
                                      normal=flat_nrm, orm=matte_orm)
    m["rack_labels"] = gw.pbr_material("pf_rack_labels", color=gw.np_image("pf_rack_labels_color", rack_shipping_labels_image()),
                                       normal=flat_nrm, orm=matte_orm)
    m["packing_pouch"] = gw.pbr_material("pf_packing_pouch", color=gw.np_image("pf_packing_pouch_color", packing_pouch_image()),
                                         normal=flat_nrm, orm=satin_orm)
    lp_col, lp_orm, lp_nrm = lp_tank_images(128)
    m["lp_tank"] = gw.pbr_material("pf_lp_tank", color=gw.np_image("pf_lp_tank_color", lp_col),
                                   normal=gw.np_image("pf_lp_tank_normal", lp_nrm, "Non-Color"),
                                   orm=gw.np_image("pf_lp_tank_orm", lp_orm[::2, ::2], "Non-Color"),
                                   vertex_color=False)
    clk_img = gw.np_image("pf_wall_clock_color", wall_clock_image())
    m["wall_clock_face"] = gw.pbr_material("pf_wall_clock_face", color=clk_img, normal=flat_nrm, orm=satin_orm,
                                           emission=(1.0, 1.0, 1.0), emission_strength=0.14)
    nt = m["wall_clock_face"].node_tree
    tex = next(n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image == clk_img)
    nt.links.new(tex.outputs["Color"], next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED").inputs["Emission Color"])
    m["staging_stencil"] = gw.pbr_material("pf_staging_stencil", color=gw.np_image("pf_staging_stencil_color", staging_stencil_image()),
                                           normal=flat_nrm, roughness=0.82, alpha=True)
    m["staging_placard"] = gw.pbr_material("pf_staging_placard", color=gw.np_image("pf_staging_placard_color", staging_wall_placard_image()),
                                           normal=flat_nrm, orm=satin_orm)
    m["tire_scuffs"] = gw.pbr_material("pf_tire_scuffs", color=gw.np_image("pf_tire_scuffs_color", tire_scuff_image()),
                                       normal=flat_nrm, roughness=0.88, alpha=True)
    gr_col, gr_orm = granite_images(512)
    m["granite"] = gw.pbr_material("pf_granite", color=gw.np_image("pf_granite_color", gr_col),
                                   orm=gw.np_image("pf_granite_orm", gr_orm[::2, ::2], "Non-Color"),
                                   normal=flat_nrm, vertex_color=True)
    ps_col, ps_orm, ps_nrm = precision_steel_images(256)
    m["precision_steel"] = gw.pbr_material("pf_precision_steel", color=gw.np_image("pf_precision_steel_color", ps_col),
                                           normal=gw.np_image("pf_precision_steel_normal", ps_nrm, "Non-Color"),
                                           orm=gw.np_image("pf_precision_steel_orm", ps_orm[::2, ::2], "Non-Color"), vertex_color=True)
    m["nema_placard"] = gw.pbr_material("pf_nema_placard", color=gw.np_image("pf_nema_placard_color", nema_placard_image()),
                                        normal=flat_nrm, orm=satin_orm)
    m["dial_gauge"] = gw.pbr_material("pf_dial_gauge", color=gw.np_image("pf_dial_gauge_color", height_gauge_dial_image()),
                                      normal=flat_nrm, orm=satin_orm)
    m["banker_label"] = gw.pbr_material("pf_banker_label", color=gw.np_image("pf_banker_label_color", banker_label_image()),
                                        normal=flat_nrm, orm=matte_orm)
    # Realistic semi-glossy stretch-wrapped kraft cartons (explicit subtle horizontal wrap normal + carton tone so no stucco bump attaches).
    sw_n = 256
    yy_sw, xx_sw = np.mgrid[0:sw_n, 0:sw_n].astype(np.float32) / sw_n
    wrap_band = 0.5 + 0.5 * np.sin(yy_sw * math.pi * 10.0)
    seam_sw = ((np.abs(yy_sw - 0.5) < 0.012) | (np.abs(xx_sw - 0.5) < 0.010)).astype(np.float32)
    fine_sw = gw.fbm((sw_n, sw_n), 24, 937, 2, periodic=True)
    sw_col = np.empty((sw_n, sw_n, 3), dtype=np.float32)
    sw_v = 0.68 + 0.04 * wrap_band - 0.10 * seam_sw + 0.03 * (fine_sw - 0.5)
    sw_col[:, :, 0] = np.clip(sw_v * 1.00, 0.0, 1.0)
    sw_col[:, :, 1] = np.clip(sw_v * 0.88, 0.0, 1.0)
    sw_col[:, :, 2] = np.clip(sw_v * 0.70, 0.0, 1.0)
    sw_orm = np.ones((sw_n, sw_n, 3), dtype=np.float32)
    sw_orm[:, :, 1] = np.clip(0.24 + 0.14 * seam_sw + 0.08 * (1.0 - wrap_band), 0.18, 0.50)
    sw_orm[:, :, 2] = 0.0
    sw_nrm = gw.height_to_normal(wrap_band * 0.00018 - seam_sw * 0.00045, 1.0)
    m["shrink_wrap"] = gw.pbr_material("pf_shrink_wrap", color=gw.np_image("pf_shrink_wrap_color", sw_col),
                                       normal=gw.np_image("pf_shrink_wrap_normal", sw_nrm, "Non-Color"),
                                       orm=gw.np_image("pf_shrink_wrap_orm", sw_orm[::2, ::2], "Non-Color"), vertex_color=True)
    cs_col, cs_orm, cs_nrm = chute_steel_images(512)
    m["chute_steel"] = gw.pbr_material("pf_chute_steel", color=gw.np_image("pf_chute_steel_color", cs_col),
                                       normal=gw.np_image("pf_chute_steel_normal", cs_nrm, "Non-Color"),
                                       orm=gw.np_image("pf_chute_steel_orm", cs_orm[::2, ::2], "Non-Color"), vertex_color=True)
    crt_img = gw.np_image("pf_crt_dos_color", crt_dos_image())
    crt_orm = gw.np_image("pf_crt_dos_orm", _matte_orm(0.24, 32), "Non-Color")
    m["crt_dos"] = gw.pbr_material("pf_crt_dos", color=crt_img, normal=flat_nrm, orm=crt_orm,
                                   emission=(1.0, 1.0, 1.0), emission_strength=0.68)
    nt_crt = m["crt_dos"].node_tree
    tex_crt = next(n for n in nt_crt.nodes if n.type == "TEX_IMAGE" and n.image == crt_img)
    nt_crt.links.new(tex_crt.outputs["Color"], next(n for n in nt_crt.nodes if n.type == "BSDF_PRINCIPLED").inputs["Emission Color"])
    ce_col, ce_orm, ce_nrm = coil_end_images(512)
    m["coil_end"] = gw.pbr_material("pf_coil_end", color=gw.np_image("pf_coil_end_color", ce_col),
                                    normal=gw.np_image("pf_coil_end_normal", ce_nrm, "Non-Color"),
                                    orm=gw.np_image("pf_coil_end_orm", ce_orm[::2, ::2], "Non-Color"), vertex_color=True)
    m["qc_lamp_tube"] = gw.pbr_material("pf_qc_lamp_tube", base=(0.94, 0.96, 0.95), roughness=0.22,
                                        emission=(0.94, 0.97, 1.0), emission_strength=1.65, normal=flat_nrm)
    m["reject_bin_label"] = gw.pbr_material("pf_reject_bin_label", color=gw.np_image("pf_reject_bin_label_color", reject_stencil_image()),
                                            normal=flat_nrm, orm=satin_orm)
    m["nameplate"] = gw.pbr_material("pf_office_nameplate", color=gw.np_image("pf_office_nameplate_color", nameplate_image()),
                                     normal=flat_nrm, roughness=0.34, metallic=0.55)
    of_col, of_orm, of_nrm = office_fabric_images(256)
    m["office_fabric"] = gw.pbr_material("pf_office_fabric", color=gw.np_image("pf_office_fabric_color", of_col),
                                         normal=gw.np_image("pf_office_fabric_normal", of_nrm, "Non-Color"),
                                         orm=gw.np_image("pf_office_fabric_orm", of_orm[::2, ::2], "Non-Color"), vertex_color=True)
    # Engraved OSHA press pedestal legend plates, weathered diamond-plate mezzanine deck, matte structural steel, & bulkhead lamp globe.
    m["pedestal_plate"] = gw.pbr_material("pf_pedestal_plate", color=gw.np_image("pf_pedestal_plate_color", pedestal_plate_image()),
                                          normal=flat_nrm, orm=satin_orm)
    md_col, md_orm, md_nrm = mezz_deck_images(512)
    m["mezz_deck"] = gw.pbr_material("pf_mezz_deck", color=gw.np_image("pf_mezz_deck_color", md_col),
                                     normal=gw.np_image("pf_mezz_deck_normal", md_nrm, "Non-Color"),
                                     orm=gw.np_image("pf_mezz_deck_orm", md_orm[::2, ::2], "Non-Color"), vertex_color=True)
    m["mezz_steel"] = gw.pbr_material("pf_mezz_steel", base=(0.34, 0.35, 0.37), roughness=0.90, metallic=0.18, vertex_color=True)
    m["bulkhead_glow"] = gw.pbr_material("pf_bulkhead_glow", base=(0.98, 0.94, 0.84), roughness=0.28,
                                         emission=(1.0, 0.92, 0.76), emission_strength=4.2, normal=flat_nrm)
    # Laminated hardwood maple/oak butcher-block benchtop with plank staves, subtle oil/grease work rings,
    # metallic caliper tool scratches, and darkened worn front working edge.
    bb_n = 512
    yy_b, xx_b = np.mgrid[0:bb_n, 0:bb_n].astype(np.float32) / bb_n
    rng_bb = np.random.default_rng(4618)
    n_staves = 16
    stave_f = yy_b * n_staves
    stave_i = np.clip(stave_f.astype(np.int32), 0, n_staves - 1)
    stave_frac = stave_f - stave_i
    stave_tones = rng_bb.uniform(0.84, 1.12, n_staves).astype(np.float32)
    stave_warm = rng_bb.uniform(-0.04, 0.05, n_staves).astype(np.float32)
    stave_off = rng_bb.uniform(0.0, 1.0, n_staves).astype(np.float32)
    # Finger-joint lengthwise splits along staves (2-3 joints per stave)
    joint_pos = rng_bb.uniform(0.18, 0.82, n_staves).astype(np.float32)
    joint_step = (xx_b > joint_pos[stave_i]).astype(np.float32)
    joint_shift = rng_bb.uniform(-0.07, 0.07, n_staves).astype(np.float32)[stave_i] * joint_step
    joint_seam = np.exp(-((xx_b - joint_pos[stave_i]) / 0.0022) ** 2)
    stave_seam = np.exp(-((np.minimum(stave_frac, 1.0 - stave_frac)) / 0.032) ** 2)
    # Fine longitudinal hardwood grain fibers + mild cathedral wave
    g_fbm = gw.fbm((bb_n, bb_n), 18, 4619, 3, periodic=True)
    grain_x = (xx_b + stave_off[stave_i]) % 1.0
    fiber = 0.5 + 0.5 * np.sin((yy_b * 185.0 + g_fbm * 11.0 + stave_off[stave_i] * 25.0) * math.pi)
    fine_grain = 0.5 + 0.5 * np.sin((yy_b * 540.0 + g_fbm * 19.0) * math.pi)
    wood_val = np.clip((stave_tones[stave_i] + joint_shift) * (0.90 + 0.09 * fiber + 0.04 * fine_grain)
                       - 0.16 * stave_seam - 0.11 * joint_seam, 0.45, 1.18)
    # Subtle dark cutting-oil / grease work rings & front-edge hand wear
    oil_mask = np.zeros((bb_n, bb_n), dtype=np.float32)
    for (ox_b, oy_b, rad_b, str_b) in ((0.64, 0.62, 0.11, 0.24), (0.76, 0.48, 0.075, 0.20),
                                       (0.52, 0.72, 0.09, 0.18), (0.34, 0.76, 0.085, 0.16)):
        d_r = np.hypot((xx_b - ox_b) * 1.4, yy_b - oy_b)
        ring = np.exp(-((d_r - rad_b * 0.72) / (rad_b * 0.22)) ** 2) * 0.65 + np.exp(-(d_r / rad_b) ** 2) * 0.55
        oil_mask = np.maximum(oil_mask, ring * str_b)
    # Darkened worn front edge (y near 1.0 = +z front inspection edge) + subtle oil blotch noise
    edge_wear = np.exp(-((1.0 - yy_b) / 0.11) ** 2) * (0.14 + 0.08 * g_fbm)
    # Fine metallic tool / caliper scratches across the inspection work zone
    scratch_mask = np.zeros((bb_n, bb_n), dtype=np.float32)
    for si_s in range(28):
        sx0 = float(rng_bb.uniform(0.12, 0.88))
        sy0 = float(rng_bb.uniform(0.18, 0.88))
        ang_s = float(rng_bb.uniform(-0.55, 0.55))
        ln_s = float(rng_bb.uniform(0.035, 0.11))
        dx_s, dy_s = math.cos(ang_s), math.sin(ang_s)
        px_s, py_s = xx_b - sx0, yy_b - sy0
        proj = np.clip(px_s * dx_s + py_s * dy_s, 0.0, ln_s)
        perp = np.hypot(px_s - proj * dx_s, py_s - proj * dy_s)
        scratch_mask = np.maximum(scratch_mask, np.exp(-(perp / 0.0016) ** 2) * float(rng_bb.uniform(0.45, 0.90)))
    # Compose warm golden-honey laminated butcher-block albedo (sRGB-like -> linear)
    bb_col = np.empty((bb_n, bb_n, 3), dtype=np.float32)
    base_r = np.clip(0.50 * wood_val + stave_warm[stave_i] * 0.45, 0.10, 0.82)
    base_g = np.clip(0.32 * wood_val + stave_warm[stave_i] * 0.22, 0.06, 0.62)
    base_b = np.clip(0.14 * wood_val, 0.03, 0.36)
    darken = 1.0 - np.clip(oil_mask * 1.15 + edge_wear * 0.95, 0.0, 0.52)
    bb_col[:, :, 0] = np.clip(base_r * darken + scratch_mask * 0.14, 0.03, 0.88)
    bb_col[:, :, 1] = np.clip(base_g * darken + scratch_mask * 0.11, 0.02, 0.72)
    bb_col[:, :, 2] = np.clip(base_b * darken + scratch_mask * 0.06, 0.01, 0.48)
    bb_orm = np.ones((bb_n, bb_n, 3), dtype=np.float32)
    bb_orm[:, :, 0] = np.clip(1.0 - 0.18 * stave_seam - 0.12 * joint_seam - 0.08 * scratch_mask, 0.65, 1.0)
    bb_orm[:, :, 1] = np.clip(0.54 + 0.08 * (1.0 - fiber) - 0.14 * oil_mask - 0.07 * edge_wear + 0.24 * scratch_mask, 0.34, 0.86)
    bb_orm[:, :, 2] = 0.0
    bb_h = (0.00018 * fiber - 0.00055 * stave_seam - 0.00038 * joint_seam - 0.00065 * scratch_mask).astype(np.float32)
    bb_nrm = gw.height_to_normal(bb_h, 1.0)
    m["butcher_block"] = gw.pbr_material("pf_butcher_block", color=gw.np_image("pf_butcher_block_color", bb_col),
                                         normal=gw.np_image("pf_butcher_block_normal", bb_nrm, "Non-Color"),
                                         orm=gw.np_image("pf_butcher_block_orm", bb_orm[::2, ::2], "Non-Color"), vertex_color=True)
    return m


def _uv_quad(bm, a, b, c, d, mat=0, u0=0.0, v0=0.0, u1=1.0, v1=1.0):
    """Single quad with explicit UV rectangle (u0..u1, v0..v1)."""
    uv = bm.loops.layers.uv.verify()
    f = pc.bm_quad(bm, a, b, c, d, mat=mat)
    for lp, (uu, vv) in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
        lp[uv].uv = (uu, vv)
    return f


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
        # Continue CMU up past the office suspended ceiling (y = 2.60) on the office east and south walls.
        box(bm, BX1, BX1 + t, BLOCK_H, OFFICE_H, OFFICE[3] - 0.15, BZ0)
        box(bm, OFFICE[0] - 0.15, BX1, BLOCK_H, OFFICE_H, BZ0, BZ0 + t)

    w = pc.bm_obj("plant_floor_walls", block, [m["cmu"]], parent=root, smooth_angle=None)
    pc.tint(w, C["block"], grime=lambda q: pc.ground_dirt(q, height=0.7, strength=0.35))

    def liner(bm):
        # Liner panels from the block to the eave, cut for the clerestory band on the east and west walls.
        t = 0.05
        # South wall liner: skip the office lower band (y = BLOCK_H..OFFICE_H) where CMU rises to OFFICE_H.
        box(bm, BX0, OFFICE[0] - 0.15, BLOCK_H, EAVE, BZ0, BZ0 + t)
        box(bm, OFFICE[0] - 0.15, BX1, OFFICE_H, EAVE, BZ0, BZ0 + t)
        box(bm, BX0, BX1, BLOCK_H, EAVE, BZ1 - t, BZ1)
        for x, sgn in ((BX0, -1), (BX1, 1)):
            if x == BX1:
                # East wall: north of the office starts at BLOCK_H; over the office starts at OFFICE_H so no liner intrudes.
                box(bm, x, x + sgn * t, BLOCK_H, WIN_Y[0], BZ1, OFFICE[3] - 0.15)
                box(bm, x, x + sgn * t, OFFICE_H, WIN_Y[0], OFFICE[3] - 0.15, BZ0)
            else:
                box(bm, x, x + sgn * t, BLOCK_H, WIN_Y[0], BZ1, BZ0)
            box(bm, x, x + sgn * t, WIN_Y[1], EAVE, BZ1, BZ0)
            edges = [BZ0]
            for zc in win_bays:
                edges += [zc + 2.0, zc - 2.0]
            edges.append(BZ1)
            for z0, z1 in zip(edges[0::2], edges[1::2]):
                box(bm, x, x + sgn * t, WIN_Y[0], WIN_Y[1], z0, z1)
        # Ribs every 0.3 m on the long walls; keep east-wall ribs above OFFICE_H over Linda's office.
        for x, sgn in ((BX0, -1), (BX1, 1)):
            z = BZ0 - 0.15
            while z > BZ1:
                y_bot = OFFICE_H if (x == BX1 and z >= OFFICE[3] - 0.18) else BLOCK_H
                for (ya, yb) in ((y_bot, WIN_Y[0]), (WIN_Y[1], EAVE)):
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
        # Structural H-columns with contact AO grout collars, bolted steel base plates + anchor nuts,
        # and yellow/black diagonal-stripe forklift safety bump guards.
        # Materials: 0 guard yellow shaft, 1 bare/gunmetal steel (base plate, bolts, bands),
        # 2 dark charcoal (contact AO collar, corner bumpers), 3 hazard-stripe bump guard panels.
        uv = bm.loops.layers.uv.verify()
        for x in (-13.0, 0.0, 13.0):
            for z in (-26.0, -46.0):
                # Contact AO shadow collar & dark grout plinth anchoring the base to the slab.
                kit.B(bm, x - 0.42, x + 0.42, 0.001, 0.006, z - 0.42, z + 0.42, 2)
                kit.B(bm, x - 0.37, x + 0.37, 0.006, 0.020, z - 0.37, z + 0.37, 2, bevel=0.004)
                # Bolted steel base plate (68 x 68 cm, 3.4 cm thick) + 4 exposed corner anchor bolts with washers & hex nuts.
                kit.B(bm, x - 0.34, x + 0.34, 0.020, 0.054, z - 0.34, z + 0.34, 1, bevel=0.005)
                for sx in (-1, 1):
                    for sz in (-1, 1):
                        bx_, bz_ = x + sx * 0.285, z + sz * 0.285
                        kit.B(bm, bx_ - 0.036, bx_ + 0.036, 0.054, 0.066, bz_ - 0.036, bz_ + 0.036, 1)
                        kit.C(bm, (bx_, 0.066, bz_), (bx_, 0.098, bz_), 0.026, 1, segs=6)
                        kit.C(bm, (bx_, 0.098, bz_), (bx_, 0.122, bz_), 0.014, 1, segs=8)
                # Stiffener gusset plates bridging the base plate out past the bump guard collar.
                for s in (-1, 1):
                    kit.B(bm, x + s * 0.23, x + s * 0.32, 0.054, 0.145, z - 0.014, z + 0.014, 1)
                    kit.B(bm, x - 0.014, x + 0.014, 0.054, 0.145, z + s * 0.23, z + s * 0.32, 1)
                # Yellow/black safety bump guard shell (y = 0.06..1.18) with dark steel clamping rings & corner angles.
                gx0, gx1, gz0, gz1 = x - 0.228, x + 0.228, z - 0.228, z + 0.228
                gy0, gy1 = 0.075, 1.155
                # Solid inner guard body + UV-mapped hazard panels on all four faces.
                kit.B(bm, gx0 + 0.004, gx1 - 0.004, gy0, gy1, gz0 + 0.004, gz1 - 0.004, 2)
                faces = [
                    ((gx0, gy0, gz1), (gx1, gy0, gz1), (gx1, gy1, gz1), (gx0, gy1, gz1)),
                    ((gx1, gy0, gz0), (gx0, gy0, gz0), (gx0, gy1, gz0), (gx1, gy1, gz0)),
                    ((gx1, gy0, gz1), (gx1, gy0, gz0), (gx1, gy1, gz0), (gx1, gy1, gz1)),
                    ((gx0, gy0, gz0), (gx0, gy0, gz1), (gx0, gy1, gz1), (gx0, gy1, gz0)),
                ]
                for quad in faces:
                    f = pc.bm_quad(bm, *quad, mat=3)
                    for lp, (uu, vv) in zip(f.loops, ((0.0, 0.0), (0.5, 0.0), (0.5, 1.0), (0.0, 1.0))):
                        lp[uv].uv = (uu, vv)
                # Steel clamp bands (bottom, middle, top cap) and corner angle bumpers on the safety guard.
                for y_band, bh in ((0.052, 0.032), (0.59, 0.032), (1.148, 0.044)):
                    kit.B(bm, gx0 - 0.014, gx1 + 0.014, y_band, y_band + bh, gz0 - 0.014, gz1 + 0.014, 1, bevel=0.004)
                for sx in (-1, 1):
                    for sz in (-1, 1):
                        cx_, cz_ = x + sx * 0.225, z + sz * 0.225
                        kit.B(bm, cx_ - 0.018, cx_ + 0.018, 0.06, 1.18, cz_ - 0.018, cz_ + 0.018, 2)
                # Structural H-beam shaft rising from base plate to roof girder.
                kit.B(bm, x - 0.18, x + 0.18, 0.052, EAVE - 0.6, z - 0.012, z + 0.012, 0)
                for dz in (-0.17, 0.17):
                    kit.B(bm, x - 0.18, x + 0.18, 0.052, EAVE - 0.6, z + dz - 0.014, z + dz + 0.014, 0)
                kit.B(bm, x - 0.014, x + 0.014, 0.052, EAVE - 0.6, z - 0.17, z + 0.17, 0)

    cl = pc.bm_obj("plant_floor_columns", columns, [m["guardy"], m["steel"], m["plastic"], m["col_hazard"]], parent=root, smooth_angle=None)
    kit.tint_mats(cl, [(1.0, 1.0, 1.0), (0.34, 0.36, 0.38), (0.055, 0.058, 0.062), (1.0, 1.0, 1.0)],
                  grime=lambda q: np.where(q[:, 1] > 2.2, 0.48, 1.0))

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

    # Four high-bay wall exhaust fans mounted high near the north/south clerestory lines (static shrouds + spinning rotors).
    exhaust_specs = [
        (1, -10.0, 6.95, BZ1 + 0.10, 1.0),
        (2, 10.0, 6.95, BZ1 + 0.10, 1.0),
        (3, -10.0, 6.95, BZ0 - 0.10, -1.0),
        (4, 10.0, 6.95, BZ0 - 0.10, -1.0),
    ]

    def exhaust_shrouds(bm):
        for _, fx, fy, fz, dir_z in exhaust_specs:
            # Square galvanized wall housing + circular venturi ring + dark plenum backing + safety crossbars.
            kit.B(bm, fx - 0.78, fx + 0.78, fy - 0.78, fy + 0.78, fz - dir_z * 0.10, fz + dir_z * 0.02, 1)
            kit.B(bm, fx - 0.76, fx + 0.76, fy - 0.76, fy + 0.76, fz - dir_z * 0.02, fz + dir_z * 0.12, 0)
            kit.B(bm, fx - 0.66, fx + 0.66, fy - 0.66, fy + 0.66, fz - dir_z * 0.06, fz + dir_z * 0.03, 1)
            gw.bm_lathe(bm, (fx, fy, fz + dir_z * 0.02), (0, 0, dir_z), [
                (0.60, 0.0), (0.67, 0.0), (0.67, 0.22), (0.60, 0.22), (0.60, 0.0)
            ], mat=0, segs=28)
            # Four radial motor-mount struts behind the impeller.
            for ang in (0.0, math.pi * 0.5, math.pi, math.pi * 1.5):
                ca, sa = math.cos(ang), math.sin(ang)
                kit.C(bm, (fx + ca * 0.12, fy + sa * 0.12, fz + dir_z * 0.04),
                      (fx + ca * 0.62, fy + sa * 0.62, fz + dir_z * 0.04), 0.014, 0, segs=6)
            # Outer protective wire guard rings in front of the blades.
            for r_g in (0.24, 0.44, 0.60):
                gw.bm_lathe(bm, (fx, fy, fz + dir_z * 0.215), (0, 0, dir_z), [
                    (r_g - 0.008, -0.008), (r_g + 0.008, -0.008), (r_g + 0.008, 0.008), (r_g - 0.008, 0.008), (r_g - 0.008, -0.008)
                ], mat=0, segs=28)

    ef = pc.bm_obj("plant_floor_exhaust_fans", exhaust_shrouds, [m["steel"], m["plastic"]], parent=root, smooth_angle=35)
    kit.tint_mats(ef, [(0.44, 0.46, 0.48), (0.04, 0.045, 0.05)])

    for idx, fx, fy, fz, dir_z in exhaust_specs:
        def exhaust_rotor(bm, fx=fx, fy=fy, fz=fz, dir_z=dir_z):
            # Centered steel hub + 5 pitched aluminum impeller blades.
            z_hub = fz + dir_z * 0.13
            kit.C(bm, (fx, fy, z_hub - dir_z * 0.05), (fx, fy, z_hub + dir_z * 0.055), 0.11, 1, segs=16)
            for bi in range(5):
                a = bi * (2.0 * math.pi / 5.0)
                ca, sa = math.cos(a), math.sin(a)
                tx, ty = -sa, ca
                # Pitch each blade slightly around its radial axis so it reads clearly from the floor below.
                p0 = (fx + ca * 0.10 - tx * 0.055, fy + sa * 0.10 - ty * 0.055, z_hub - dir_z * 0.018)
                p1 = (fx + ca * 0.56 - tx * 0.105, fy + sa * 0.56 - ty * 0.105, z_hub - dir_z * 0.026)
                p2 = (fx + ca * 0.56 + tx * 0.105, fy + sa * 0.56 + ty * 0.105, z_hub + dir_z * 0.026)
                p3 = (fx + ca * 0.10 + tx * 0.055, fy + sa * 0.10 + ty * 0.055, z_hub + dir_z * 0.018)
                pc.bm_quad(bm, p0, p1, p2, p3, mat=0)
                pc.bm_quad(bm, p3, p2, p1, p0, mat=0)

        rot_obj = pc.bm_obj(f"plant_floor_exhaust_fan_{idx}_rotor", exhaust_rotor, [m["steel"], m["plastic"]], parent=root, smooth_angle=35)
        kit.tint_mats(rot_obj, [(0.62, 0.65, 0.68), (0.14, 0.15, 0.16)])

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

    cl = pc.bm_obj("plant_floor_coil", lambda bm: kit.coil(bm, -21.5, 0.95, z, 0.32, 0.78, 0.64, mat_end=2),
                   [m["steel"], m["steel"], m["coil_end"]], parent=root, smooth_angle=40)
    kit.tint_mats(cl, [(0.6, 0.61, 0.62), (0.22, 0.24, 0.27), (0.94, 0.96, 0.98)])

    def cradle(bm):
        # mat 0: press blue-slate frame/base, mat 1: dark machined steel bearings/gearbox/leadscrews,
        # mat 2: bright brushed hardened-steel pinch & leveling rolls, mat 3: safety-orange NEMA control box,
        # mat 4: black handwheel grips/conduit/bezel, mat 5: safety-yellow pinch-point guard bar
        # Uncoiler cradle pedestal & twin support rollers under the steel coil (-22.6..-20.4)
        kit.B(bm, -22.6, -20.4, 0.0, 0.28, z - 0.62, z + 0.62, 0, bevel=0.010)
        for sx_a in (-22.48, -20.52):
            for sz_a in (z - 0.64, z + 0.64):
                kit.B(bm, sx_a - 0.10, sx_a + 0.10, 0.0, 0.035, sz_a - 0.08, sz_a + 0.08, 1)
        for dx in (-0.55, 0.55):
            gw.bm_cyl(bm, (-21.5 + dx, 0.40, z - 0.52), (-21.5 + dx, 0.40, z + 0.52), 0.12, mat=2, segs=16)
            for sgn_z in (-1.0, 1.0):
                kit.B(bm, -21.5 + dx - 0.11, -21.5 + dx + 0.11, 0.28, 0.50, z + sgn_z * 0.51 - 0.055, z + sgn_z * 0.51 + 0.055, 1, bevel=0.006)

        # Authentic industrial multi-roll coil straightener (-18.40..-16.60, z in [z - 0.75, z + 0.75]):
        # 1) Bolted heavy structural steel base pedestal & 4 flared floor-anchor feet with hex bolts (y = 0.0..0.74)
        sx0, sx1 = -18.38, -16.62
        for sx_f in (sx0 + 0.08, sx1 - 0.08):
            for sz_f in (z - 0.64, z + 0.64):
                kit.B(bm, sx_f - 0.13, sx_f + 0.13, 0.0, 0.038, sz_f - 0.11, sz_f + 0.11, 1, bevel=0.004)
                for bx_o in (-0.075, 0.075):
                    gw.bm_cyl(bm, (sx_f + bx_o, 0.038, sz_f), (sx_f + bx_o, 0.062, sz_f), 0.015, mat=2, segs=6)
        kit.B(bm, sx0 + 0.04, sx1 - 0.04, 0.038, 0.14, z - 0.64, z + 0.64, 0, bevel=0.008)      # lower base skid flange
        kit.B(bm, sx0 + 0.12, sx1 - 0.12, 0.14, 0.70, z - 0.56, z + 0.56, 0, bevel=0.010)       # heavy welded pedestal cabinet
        kit.B(bm, sx0 + 0.02, sx1 - 0.02, 0.70, 0.78, z - 0.62, z + 0.62, 1, bevel=0.008)       # machined steel bed plate
        # Recessed lower inspection door & vent louvers on south (+z) pedestal face
        kit.B(bm, -17.92, -17.08, 0.22, 0.60, z + 0.556, z + 0.576, 1, bevel=0.004)
        for lv in range(5):
            kit.B(bm, -17.80, -17.20, 0.28 + lv * 0.055, 0.30 + lv * 0.055, z + 0.574, z + 0.586, 4)

        # 2) Heavy structural C-frame side housing plates leaving a WIDE-OPEN strip feed throat (z in [z-0.44, z+0.44], y=0.88..1.38)
        for sgn_z in (-1.0, 1.0):
            zf0 = z + sgn_z * 0.44
            zf1 = z + sgn_z * 0.60
            z_lo, z_hi = min(zf0, zf1), max(zf0, zf1)
            # Solid heavy steel side cheeks with front/rear vertical ribs framing the roll-bank window
            kit.B(bm, sx0 + 0.06, sx1 - 0.06, 0.78, 1.66, z_lo, z_hi, 0, bevel=0.010)
            # Machined steel side-frame guide-way rails & vertical clamp ribs
            for rx_c in (-18.24, -17.50, -16.76):
                kit.B(bm, rx_c - 0.055, rx_c + 0.055, 0.78, 1.68, z_lo - 0.012, z_hi + 0.012, 0, bevel=0.006)
        # Entry & exit open steel strip guide chutes + vertical chrome edge-guide rollers (clearing the strip cleanly!)
        for gx_e, dx_lip in ((-18.38, -0.08), (-16.62, 0.08)):
            kit.B(bm, min(gx_e, gx_e + dx_lip), max(gx_e, gx_e + dx_lip), 0.94, 0.985, z - 0.44, z + 0.44, 1, bevel=0.004)
            for sgn_z in (-1.0, 1.0):
                gw.bm_cyl(bm, (gx_e + dx_lip * 0.45, 0.985, z + sgn_z * 0.345),
                          (gx_e + dx_lip * 0.45, 1.155, z + sgn_z * 0.345), 0.028, mat=2, segs=12)

        # 3) Visible upper & lower staggered rows of brushed hardened-steel pinch & leveling rolls + pillow-block bearings!
        # Steel strip passes cleanly along y = 1.050..1.056 (width z in [z - 0.30, z + 0.30]).
        # Entry heavy pinch rolls at x = -18.18 (r = 0.082), then 5 staggered leveling rolls (r = 0.056), plus exit pinch pair.
        roll_specs = [
            (-18.18, 0.968, 0.082), (-18.18, 1.140, 0.082),  # heavy entry pinch pair
            (-17.90, 0.992, 0.056), (-17.64, 1.114, 0.056),  # staggered leveling rolls 1 & 2
            (-17.38, 0.992, 0.056), (-17.12, 1.114, 0.056),  # staggered leveling rolls 3 & 4
            (-16.86, 0.992, 0.056), (-16.72, 1.132, 0.072),  # exit leveling & pinch rolls
        ]
        for (rx_r, ry_r, rr_r) in roll_specs:
            # Bright brushed hardened-steel roll barrel spanning the open feed throat
            gw.bm_cyl(bm, (rx_r, ry_r, z - 0.445), (rx_r, ry_r, z + 0.445), rr_r, mat=2, segs=18)
            # Machined axle journal extending out through both side frames
            gw.bm_cyl(bm, (rx_r, ry_r, z - 0.665), (rx_r, ry_r, z + 0.665), rr_r * 0.42, mat=1, segs=12)
            # Pillow-block bearing housings bolted to BOTH exterior side frames (+z and -z)
            for sgn_z in (-1.0, 1.0):
                zb_c = z + sgn_z * 0.625
                kit.B(bm, rx_r - rr_r * 0.85, rx_r + rr_r * 0.85, ry_r - rr_r * 0.72, ry_r + rr_r * 0.72,
                      zb_c - 0.032, zb_c + 0.032, 1, bevel=0.005)
                gw.bm_cyl(bm, (rx_r, ry_r, zb_c - 0.044), (rx_r, ry_r, zb_c + 0.044), rr_r * 0.34, mat=2, segs=10)

        # 4) Upper headstock cross-bridge, twin chrome acme leadscrews & spoked black cast-iron adjustment handwheels
        kit.B(bm, sx0 + 0.08, sx1 - 0.08, 1.54, 1.66, z - 0.56, z + 0.56, 0, bevel=0.008)      # upper roll-yoke cross-bridge
        kit.B(bm, sx0 + 0.14, sx1 - 0.14, 1.38, 1.54, z - 0.44, z + 0.44, 1, bevel=0.006)      # upper backup-roll platen
        # Safety-yellow pinch-point guard bars across both entry and exit throats above the strip
        for gx_y in (-18.36, -16.64):
            kit.B(bm, gx_y - 0.035, gx_y + 0.035, 1.24, 1.32, z - 0.48, z + 0.48, 5, bevel=0.005)
        for wx_h in (-17.92, -17.08):
            # Screw jack housing + threaded chrome acme leadscrew + micrometer depth dial collar
            gw.bm_cyl(bm, (wx_h, 1.66, z), (wx_h, 1.76, z), 0.068, mat=1, segs=14)
            gw.bm_cyl(bm, (wx_h, 1.76, z), (wx_h, 1.98, z), 0.026, mat=2, segs=12)
            gw.bm_cyl(bm, (wx_h, 1.76, z), (wx_h, 1.81, z), 0.048, mat=2, segs=14)
            # 4-spoke black cast-iron handwheel rim + hub + vertical crank handle at y = 1.97
            gw.bm_cyl(bm, (wx_h, 1.95, z), (wx_h, 1.995, z), 0.038, mat=4, segs=12)
            gw.bm_lathe(bm, (wx_h, 1.972, z), (0, 1, 0), [
                (0.145, -0.015), (0.168, -0.015), (0.175, 0.0), (0.168, 0.015), (0.145, 0.015), (0.138, 0.0), (0.145, -0.015)
            ], mat=4, segs=24)
            for sp_k in range(4):
                ang_sp = sp_k * math.pi * 0.5
                gw.bm_cyl(bm, (wx_h, 1.972, z),
                          (wx_h + math.cos(ang_sp) * 0.155, 1.972, z + math.sin(ang_sp) * 0.155), 0.011, mat=4, segs=8)
            gw.bm_cyl(bm, (wx_h + 0.155, 1.985, z), (wx_h + 0.155, 2.065, z), 0.013, mat=2, segs=8)

        # 5) North-side (-z) electric drive motor & sheet-metal chain-drive guard housing
        kit.B(bm, -18.22, -16.82, 0.34, 1.18, z - 0.74, z - 0.62, 1, bevel=0.012)
        gw.bm_cyl(bm, (-17.85, 0.46, z - 0.68), (-17.25, 0.46, z - 0.68), 0.16, mat=0, segs=18)

        # 6) Safety-orange NEMA electrical control box mounted prominently on the south (+z) aisle-facing side!
        kit.B(bm, -17.80, -17.20, 0.88, 1.44, z + 0.62, z + 0.78, 3, bevel=0.012, segs=2)       # orange NEMA enclosure
        kit.B(bm, -17.74, -17.26, 0.94, 1.38, z + 0.778, z + 0.794, 4, bevel=0.004)             # dark recessed control panel
        for (px_b, py_b, mat_b) in ((-17.64, 1.24, 5), (-17.50, 1.24, 2), (-17.36, 1.24, 3)):
            gw.bm_cyl(bm, (px_b, py_b, z + 0.792), (px_b, py_b, z + 0.816), 0.022, mat=mat_b, segs=10)
        kit.B(bm, -17.68, -17.32, 1.04, 1.12, z + 0.792, z + 0.812, 2, bevel=0.002)             # speed-control gauge bezel
        kit.B(bm, -17.34, -17.24, 0.96, 1.06, z + 0.792, z + 0.822, 4, bevel=0.003)             # rotary disconnect handle
        # Steel conduit drop from NEMA box into the base pedestal
        gw.bm_cyl(bm, (-17.50, 0.56, z + 0.69), (-17.50, 0.88, z + 0.69), 0.018, mat=2, segs=8)
        gw.bm_cyl(bm, (-17.50, 0.56, z + 0.56), (-17.50, 0.56, z + 0.69), 0.018, mat=2, segs=8)

    cr = pc.bm_obj("plant_floor_coil_cradle", cradle,
                   [m["press"], m["steel"], m["precision_steel"], m["paint"], m["plastic"], m["guardy"]],
                   parent=root, smooth_angle=35)
    kit.tint_mats(cr, [
        (0.95, 0.96, 0.98),    # 0 industrial blue-slate straightener frame & pedestal
        (0.30, 0.32, 0.34),    # 1 dark machined steel bearings, bed plate & drive guard
        (0.84, 0.86, 0.88),    # 2 bright brushed hardened-steel pinch & leveling rolls + leadscrews
        pc.hexc("#e06818"),    # 3 safety-orange NEMA electrical control cabinet on south side
        (0.06, 0.06, 0.065),   # 4 black cast-iron handwheels, control bezel & louvers
        (1.0, 1.0, 1.0),       # 5 safety-yellow pinch-point guard bars
    ], grime=lambda q: 0.84 + 0.16 * np.clip(q[:, 1] / 0.75, 0.0, 1.0))

    def strip(bm):
        # Smooth continuous cold-rolled steel strip curving gently from uncoiler top (-21.5, 1.734)
        # down into the open straightener entry pinch throat (-18.25, 1.053), threading cleanly between the
        # upper and lower brushed leveling rolls and feeding straight into Press 1!
        pts_arc = [
            (-21.50, 1.734), (-20.85, 1.665), (-20.20, 1.495), (-19.55, 1.295),
            (-18.90, 1.135), (-18.42, 1.062), (-18.18, 1.053)
        ]
        for (a, b) in zip(pts_arc[:-1], pts_arc[1:]):
            dx_s, dy_s = b[0] - a[0], b[1] - a[1]
            ln_s = max(1e-4, math.hypot(dx_s, dy_s))
            nx_s, ny_s = -dy_s / ln_s * 0.003, dx_s / ln_s * 0.003
            for sgn_t, flip in ((1.0, False), (-1.0, True)):
                q = [(a[0] + sgn_t * nx_s, a[1] + sgn_t * ny_s, z - 0.30),
                     (b[0] + sgn_t * nx_s, b[1] + sgn_t * ny_s, z - 0.30),
                     (b[0] + sgn_t * nx_s, b[1] + sgn_t * ny_s, z + 0.30),
                     (a[0] + sgn_t * nx_s, a[1] + sgn_t * ny_s, z + 0.30)]
                pc.bm_quad(bm, *(q[::-1] if flip else q))
        # Continuous horizontal strip threading right through the open leveling rolls to Press 1 die entry
        box(bm, -18.20, PRESS_X[0] - 1.0, 1.050, 1.056, z - 0.30, z + 0.30)

    sp = pc.bm_obj("plant_floor_strip", strip, [m["precision_steel"]], parent=root, smooth_angle=35)
    pc.tint(sp, (0.86, 0.88, 0.90))

    frame_mats = [m["press"], m["steel"], m["plastic"], m["guardy"], m["led_green"], m["hmi"], m["plastic"], m["press_crown"], m["paint"], m["amber"]]
    for k, px in enumerate(PRESS_X, start=1):
        f = pc.bm_obj(f"plant_floor_press_{k}", lambda bm, px=px, k=k: kit.press_frame(bm, px, z, discharge_notch=(k == 4)),
                      frame_mats, parent=root, smooth_angle=30)
        kit.tint_mats(f, kit.FRAME_TINT, grime=lambda q: 1.0 - 0.18 * np.clip(1.0 - q[:, 1] / 1.1, 0, 1))
        r = pc.bm_obj(f"plant_floor_press_{k}_ram", lambda bm, px=px: kit.press_ram(bm, px, z), [m["press"]], parent=root, smooth_angle=None)
        pc.tint(r, (0.94, 0.94, 0.94))
        for suffix, fn, mat, col in (("_ram_steel", kit.press_ram_steel, m["steel"], (0.58, 0.59, 0.60)), ("_ram_die", kit.press_ram_die, m["die"], (1, 1, 1))):
            o = pc.bm_obj(f"plant_floor_press_{k}{suffix}", lambda bm, px=px, fn=fn: fn(bm, px, z), [mat], parent=root, smooth_angle=30)
            pc.tint(o, col)
            reparent(o, r)
        ld = pc.bm_obj(f"plant_floor_press_{k}_die", lambda bm, px=px: kit.press_die(bm, px, z), [m["die"]], parent=root, smooth_angle=None)
        pc.tint(ld, (1, 1, 1))
        ds = pc.bm_obj(f"plant_floor_press_{k}_die_steel", lambda bm, px=px: kit.press_die_steel(bm, px, z), [m["steel"], m["paint"]], parent=root,
                       smooth_angle=30)
        kit.tint_mats(ds, [(0.58, 0.59, 0.60), pc.hexc("#a8261c")])
        brand = pc.text_object(f"plant_floor_press_{k}_brand", "KRAMER-VOSS", 0.24, m["plastic"], (px, 6.3, z + 1.305), (1, 0, 0), (0, 1, 0),
                               depth=0.008, parent=root, max_width=2.9)
        pc.tint(brand, (0.90, 0.88, 0.78))
        plate = pc.text_object(f"plant_floor_press_{k}_plate", f"400 TON     No. {k}", 0.085, m["plastic"], (px, 5.92, z + 1.305), (1, 0, 0), (0, 1, 0),
                               depth=0.003, parent=root, max_width=2.6)
        pc.tint(plate, (0.90, 0.88, 0.78))
        tag = pc.text_object(f"plant_floor_press_{k}_die_tag", f"DIE 31-{k}07   SH 18.250", 0.02, m["plastic"], (px, 1.36, z + 0.552), (1, 0, 0),
                             (0, 1, 0), depth=0.0, parent=root)
        pc.tint(tag, (0.85, 0.85, 0.82))
        # Prominent top red/amber/green 3-tier industrial stack-light tower on Presses 2, 3, and 4.
        if k in (2, 3, 4):
            sx_st, sz_st = px - 1.46, z + 1.28

            def stack_mast(bm, sx_st=sx_st, sz_st=sz_st):
                # Steel mounting flange + mast rising from the press crown top + dark separator rings + top cap.
                kit.B(bm, sx_st - 0.09, sx_st + 0.09, kit.CROWN_TOP, kit.CROWN_TOP + 0.025, sz_st - 0.09, sz_st + 0.09, 0)
                gw.bm_cyl(bm, (sx_st, kit.CROWN_TOP + 0.025, sz_st), (sx_st, kit.CROWN_TOP + 0.62, sz_st), 0.024, mat=0, segs=12)
                gw.bm_cyl(bm, (sx_st, kit.CROWN_TOP + 0.60, sz_st), (sx_st, kit.CROWN_TOP + 0.66, sz_st), 0.092, mat=1, segs=18)
                for y_sep in (kit.CROWN_TOP + 0.84, kit.CROWN_TOP + 1.04, kit.CROWN_TOP + 1.24):
                    gw.bm_cyl(bm, (sx_st, y_sep, sz_st), (sx_st, y_sep + 0.024, sz_st), 0.095, mat=1, segs=18)

            sm = pc.bm_obj(f"plant_floor_press_{k}_stack_mast", stack_mast, [m["steel"], m["plastic"]], parent=root, smooth_angle=35)
            kit.tint_mats(sm, [(0.42, 0.44, 0.46), (0.04, 0.045, 0.05)])
            for col_name, y0_t in (("green", kit.CROWN_TOP + 0.66), ("amber", kit.CROWN_TOP + 0.864), ("red", kit.CROWN_TOP + 1.064)):
                pc.bm_obj(
                    f"plant_floor_press_{k}_stack_{col_name}",
                    lambda bm, sx_st=sx_st, sz_st=sz_st, y0_t=y0_t: gw.bm_cyl(bm, (sx_st, y0_t, sz_st), (sx_st, y0_t + 0.176, sz_st), 0.088, segs=20),
                    [m["stack_" + col_name]], parent=root, smooth_angle=40,
                )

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
        # Main rubber top belt terminates cleanly at the end-roller crown center x = CONV[1] + 0.012.
        xr_end = CONV[1] + 0.012
        yr_end = 0.816
        r_belt = 0.0445
        box(bm, CONV[0], xr_end, 0.826, 0.8605, z - 0.372, z + 0.372)
        # Curved rubber belt return wrap hugging the discharge end-roller drum cleanly (+90 deg top around nose to -90 deg bottom).
        n_wrap = 14
        b_thick = 0.010
        for kw in range(n_wrap):
            a0 = math.pi * 0.5 - (math.pi * kw) / n_wrap
            a1 = math.pi * 0.5 - (math.pi * (kw + 1)) / n_wrap
            xo0, yo0 = xr_end + r_belt * math.cos(a0), yr_end + r_belt * math.sin(a0)
            xo1, yo1 = xr_end + r_belt * math.cos(a1), yr_end + r_belt * math.sin(a1)
            xi0, yi0 = xr_end + (r_belt - b_thick) * math.cos(a0), yr_end + (r_belt - b_thick) * math.sin(a0)
            xi1, yi1 = xr_end + (r_belt - b_thick) * math.cos(a1), yr_end + (r_belt - b_thick) * math.sin(a1)
            pc.bm_quad(bm, (xo0, yo0, z + 0.372), (xo1, yo1, z + 0.372), (xo1, yo1, z - 0.372), (xo0, yo0, z - 0.372))
            pc.bm_quad(bm, (xi0, yi0, z - 0.372), (xi1, yi1, z - 0.372), (xi1, yi1, z + 0.372), (xi0, yi0, z + 0.372))
            pc.bm_quad(bm, (xo0, yo0, z + 0.372), (xi0, yi0, z + 0.372), (xi1, yi1, z + 0.372), (xo1, yo1, z + 0.372))
            pc.bm_quad(bm, (xo1, yo1, z - 0.372), (xi1, yi1, z - 0.372), (xi0, yi0, z - 0.372), (xo0, yo0, z - 0.372))
        # Visible underside return-belt run traveling back toward Press 4 below the slider bed.
        box(bm, CONV[0] + 0.15, xr_end, yr_end - r_belt, yr_end - r_belt + 0.012, z - 0.372, z + 0.372)
        # Side guide rails stopping cleanly at the chamfered steel frame end caps (CONV[1] + 0.075).
        box(bm, CONV[0] - 0.05, CONV[1] + 0.075, 0.86, 0.95, z - 0.46, z - 0.42)          # side rails
        box(bm, CONV[0] - 0.05, CONV[1] + 0.075, 0.86, 0.95, z + 0.42, z + 0.46)

    bl = pc.bm_obj("plant_floor_belts", belt, [m["plastic"]], parent=root, smooth_angle=35)
    pc.tint(bl, C["belt"])

    # Press 4 outfeed conveyor discharge end-roller assembly: crowned brushed-steel end-roller drum, machined drive shaft,
    # bolted cast-iron pillow-block flange bearings with brass grease zerks, chamfered steel frame end caps & pinch guard.
    def conveyor_end_roller(bm):
        # mat 0: crowned brushed-steel drum & drive shaft, mat 1: cast-iron bearings & steel end caps,
        # mat 2: conveyor green frame gussets, mat 3: brass grease zerks & bearing race rings
        xr = CONV[1] + 0.012
        yr = 0.816
        # 1. Crowned brushed-steel end-roller drum spanning z - 0.415 .. z + 0.415 (gleaming steel lips visible flanking the belt!).
        gw.bm_lathe(bm, (xr, yr, z - 0.415), (0, 0, 1), [
            (0.0, 0.0), (0.0365, 0.0), (0.0410, 0.012), (0.0416, 0.048),
            (0.0422, 0.20), (0.0430, 0.415), (0.0422, 0.63), (0.0416, 0.782),
            (0.0410, 0.818), (0.0365, 0.830), (0.0, 0.830),
        ], mat=0, segs=28)
        # 2. Machined steel drive axle shaft extending cleanly through both side pillow-block bearings + retaining rings.
        kit.C(bm, (xr, yr, z - 0.505), (xr, yr, z + 0.505), 0.0165, mat=0, segs=18)
        for s in (-1, 1):
            # Inner brass bearing race collar + chamfered end retaining snap-ring
            kit.C(bm, (xr, yr, z + s * 0.418), (xr, yr, z + s * 0.432), 0.025, mat=3, segs=16)
            kit.C(bm, (xr, yr, z + s * 0.492), (xr, yr, z + s * 0.502), 0.020, mat=1, segs=14)
            # 3. Cast-iron flanged pillow-block bearing housing bolted onto the outer conveyor channel.
            zb_in = z + s * 0.442
            zb_out = z + s * 0.488
            kit.B(bm, xr - 0.068, xr + 0.068, yr - 0.042, yr + 0.042, min(zb_in, zb_out), max(zb_in, zb_out), mat=1, bevel=0.006, segs=2)
            kit.C(bm, (xr, yr, min(zb_in, zb_out)), (xr, yr, max(zb_in, zb_out) + s * 0.008), 0.036, mat=1, segs=18)
            # Twin hex flange mounting bolts + top brass grease zerk fitting on each pillow-block.
            for dx_b in (-0.048, 0.048):
                kit.C(bm, (xr + dx_b, yr, min(zb_in, zb_out)), (xr + dx_b, yr, z + s * 0.498), 0.009, mat=0, segs=6)
            kit.C(bm, (xr, yr + 0.040, z + s * 0.466), (xr, yr + 0.056, z + s * 0.466), 0.0045, mat=3, segs=8)
            # 4. Chamfered heavy steel frame end-cap nose plates & beveled guide-rail end caps closing both channels cleanly!
            zc0, zc1 = (z + 0.415, z + 0.468) if s > 0 else (z - 0.468, z - 0.415)
            kit.B(bm, CONV[1] - 0.04, CONV[1] + 0.088, 0.752, 0.864, zc0, zc1, mat=2, bevel=0.008, segs=2)
            kit.B(bm, CONV[1] + 0.062, CONV[1] + 0.094, 0.858, 0.954, zc0 - 0.002, zc1 + 0.002, mat=1, bevel=0.008, segs=2)
            # Machined steel take-up tensioner screw sticking cleanly out the end-cap nose
            kit.C(bm, (CONV[1] + 0.084, yr, z + s * 0.442), (CONV[1] + 0.112, yr, z + s * 0.442), 0.008, mat=0, segs=8)
            kit.C(bm, (CONV[1] + 0.104, yr, z + s * 0.442), (CONV[1] + 0.116, yr, z + s * 0.442), 0.013, mat=0, segs=6)
        # 5. Lower brushed-steel pinch-point finger guard apron spanning neatly underneath the end roller.
        kit.B(bm, CONV[1] - 0.03, CONV[1] + 0.072, 0.746, 0.764, z - 0.422, z + 0.422, mat=1, bevel=0.004, segs=1)

    cer = pc.bm_obj("plant_floor_conveyor_end_roller", conveyor_end_roller,
                    [m["precision_steel"], m["steel"], m["paint"], m["brass"]], parent=root, smooth_angle=35)
    kit.tint_mats(cer, [(0.84, 0.86, 0.88), (0.24, 0.26, 0.28), pc.hexc("#4a5a44"), (1.0, 1.0, 1.0)])

    # Press 4 brushed-steel discharge chute bridging Press 4's red die opening (x ~ 12.16, cleanly inside the
    # red hydraulic die clamps at z +/- 0.31..0.49 and cleanly above the bolster y=1.12 & notched sill y=1.02)
    # smoothly down onto the rear of the out-conveyor belt (x ~ 14.04, flush above belt top y = 0.86).
    def press4_chute(bm):
        x0, y0 = 12.16, 1.252
        x1, y1 = 14.04, 0.864
        w0, w1 = 0.285, 0.275   # clears red die clamps (z +/- 0.31) and stays well inside belt rails (+/- 0.42)
        thick = 0.012
        rail_h = 0.110
        rail_t = 0.012
        # Angled brushed-steel chute bed (top, bottom, and closed ends).
        dx_c, dy_c = x1 - x0, y1 - y0
        ln_c = math.hypot(dx_c, dy_c)
        nx_c, ny_c = -dy_c / ln_c, dx_c / ln_c   # outward top normal
        # Top sliding surface (+up normal) with explicit 0..1 UVs so longitudinal brush & center oil track align along X.
        _uv_quad(bm, (x0, y0, z + w0), (x1, y1, z + w1), (x1, y1, z - w1), (x0, y0, z - w0), mat=0, u0=0.0, v0=0.0, u1=1.0, v1=1.0)
        bx0, by0 = x0 - nx_c * thick, y0 - ny_c * thick
        bx1, by1 = x1 - nx_c * thick, y1 - ny_c * thick
        pc.bm_quad(bm, (bx0, by0, z - w0), (bx1, by1, z - w1), (bx1, by1, z + w1), (bx0, by0, z + w0), mat=0)
        pc.bm_quad(bm, (x0, y0, z + w0), (x0, y0, z - w0), (bx0, by0, z - w0), (bx0, by0, z + w0), mat=0)
        pc.bm_quad(bm, (x1, y1, z - w1), (x1, y1, z + w1), (bx1, by1, z + w1), (bx1, by1, z - w1), mat=0)
        # Side guide rails rising along both edges with rolled top flanges.
        for s in (-1, 1):
            zi0, zi1 = z + s * w0, z + s * w1
            zo0, zo1 = z + s * (w0 + rail_t), z + s * (w1 + rail_t)
            tx0, ty0 = x0 + nx_c * rail_h, y0 + ny_c * rail_h
            tx1, ty1 = x1 + nx_c * rail_h, y1 + ny_c * rail_h
            # Inner face (toward chute center), outer face (away), and top cap (+up) mapped to outer galvanized bands.
            if s > 0:
                _uv_quad(bm, (x1, y1, zi1), (x0, y0, zi0), (tx0, ty0, zi0), (tx1, ty1, zi1), mat=0, u0=1.0, v0=0.04, u1=0.0, v1=0.18)
                _uv_quad(bm, (bx0, by0, zo0), (bx1, by1, zo1), (tx1, ty1, zo1), (tx0, ty0, zo0), mat=0, u0=0.0, v0=0.04, u1=1.0, v1=0.18)
                _uv_quad(bm, (tx0, ty0, zo0), (tx1, ty1, zo1), (tx1, ty1, zi1), (tx0, ty0, zi0), mat=0, u0=0.0, v0=0.04, u1=1.0, v1=0.10)
            else:
                _uv_quad(bm, (x0, y0, zi0), (x1, y1, zi1), (tx1, ty1, zi1), (tx0, ty0, zi0), mat=0, u0=0.0, v0=0.82, u1=1.0, v1=0.96)
                _uv_quad(bm, (bx1, by1, zo1), (bx0, by0, zo0), (tx0, ty0, zo0), (tx1, ty1, zo1), mat=0, u0=1.0, v0=0.82, u1=0.0, v1=0.96)
                _uv_quad(bm, (tx0, ty0, zi0), (tx1, ty1, zi1), (tx1, ty1, zo1), (tx0, ty0, zo0), mat=0, u0=0.0, v0=0.88, u1=1.0, v1=0.96)
            # End caps of side rails.
            pc.bm_quad(bm, (bx0, by0, zi0), (bx0, by0, zo0), (tx0, ty0, zo0), (tx0, ty0, zi0), mat=0)
            pc.bm_quad(bm, (bx1, by1, zo1), (bx1, by1, zi1), (tx1, ty1, zi1), (tx1, ty1, zo1), mat=0)
        # Bolted dark oiled-steel die-throat transition collar seating the upper chute lip seamlessly into the red die bolster.
        kit.B(bm, x0 - 0.035, x0 + 0.065, y0 - 0.026, y0 + 0.006, z - (w0 + rail_t + 0.012), z + (w0 + rail_t + 0.012), 1, bevel=0.004)
        for s in (-1, 1):
            kit.B(bm, x0 - 0.030, x0 + 0.060, y0 - 0.010, y0 + rail_h + 0.008,
                  z + s * (w0 + rail_t * 0.5) - 0.016, z + s * (w0 + rail_t * 0.5) + 0.016, 1, bevel=0.003)
        # Bolted dark-steel mounting brackets anchoring chute underside cleanly to Press 4 notched sill and conveyor frame.
        for s in (-1, 1):
            # Front saddle support resting on notched Press 4 sill (y = 1.02) up to chute underside (y ~ 1.06).
            kit.B(bm, 12.96, 13.06, 1.01, 1.062, z + s * 0.24 - 0.022, z + s * 0.24 + 0.022, 1)
            # Rear support gusset onto conveyor steel frame (x = 13.94..14.04, y = 0.72..0.855).
            kit.B(bm, 13.94, 14.04, 0.72, 0.855, z + s * 0.24 - 0.025, z + s * 0.24 + 0.025, 1)
        # Cross tie beam tucked cleanly under the chute mid-span.
        kit.B(bm, 13.45, 13.53, 0.92, 0.962, z - 0.29, z + 0.29, 1)

    p4c = pc.bm_obj("plant_floor_press_4_chute", press4_chute, [m["chute_steel"], m["steel"]], parent=root, smooth_angle=None)
    kit.tint_mats(p4c, [(0.74, 0.76, 0.78), (0.24, 0.25, 0.27)])

    pc.marker("plant_floor_part_spawn", (CONV[0] + 0.4, 0.87, z), 90.0, parent=root, extras={"note": "brackets ride +x to the conveyor end"})
    pc.marker("plant_floor_conveyor_end", (CONV[1], 0.87, z), 90.0, parent=root)

    # Guarding: welded-wire panels on rigid yellow corner/line posts with top & bottom steel frame rails along the back of the line.
    def guard_posts(bm):
        x = -19.5
        while x <= 15.05:
            # Vertical square steel post + bolted floor anchor baseplate.
            box(bm, x - 0.032, x + 0.032, 0.0, 2.22, z - 2.432, z - 2.368)
            box(bm, x - 0.075, x + 0.075, 0.0, 0.014, z - 2.475, z - 2.325)
            x += 1.5
        # Continuous rigid yellow steel top and bottom horizontal perimeter rails framing every wire panel.
        box(bm, -19.5, 15.0, 2.14, 2.19, z - 2.426, z - 2.374)
        box(bm, -19.5, 15.0, 0.12, 0.17, z - 2.426, z - 2.374)
        # Reinforced corner return post & short side wing protecting Press 4's east NEMA/chute flank (15.0, z-2.40 -> z-1.55).
        box(bm, 14.968, 15.032, 0.0, 2.22, z - 1.582, z - 1.518)
        box(bm, 14.925, 15.075, 0.0, 0.014, z - 1.625, z - 1.475)
        box(bm, 14.974, 15.026, 2.14, 2.19, z - 2.40, z - 1.55)
        box(bm, 14.974, 15.026, 0.12, 0.17, z - 2.40, z - 1.55)

    gp = pc.bm_obj("plant_floor_guard_posts", guard_posts, [m["paint"]], parent=root, smooth_angle=None)
    pc.tint(gp, C["guard"])

    def guard_mesh(bm):
        x = -19.5
        while x < 14.95:
            pc.bm_quad(bm, (x + 0.032, 0.17, z - 2.4), (x + 1.468, 0.17, z - 2.4), (x + 1.468, 2.14, z - 2.4), (x + 0.032, 2.14, z - 2.4), uv_scale=1 / 1.6)
            x += 1.5
        # Side return wire panel cleanly framed between corner post (15.0, z-2.4) and wing post (15.0, z-1.55).
        pc.bm_quad(bm, (15.0, 0.17, z - 2.368), (15.0, 0.17, z - 1.582), (15.0, 2.14, z - 1.582), (15.0, 2.14, z - 2.368), uv_scale=1 / 1.6)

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
        kit.corrugated_tub(bm, tx, tz, w=0.90, d=1.20, h=0.82, y_floor=0.14, wall_mat=0, foot_mat=1)

    tb = pc.bm_obj("plant_floor_tub", tub, [m["paint"], m["steel"]], parent=root, smooth_angle=None)
    kit.tint_mats(tb, [pc.hexc("#5a6670"), (0.32, 0.34, 0.36)], grime=lambda q: 0.8 + 0.2 * np.clip(q[:, 1] / 0.8, 0, 1))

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


def _add_stamping_die(bm, xc, y0, zc, w, d, h, mat_shoe=0, mat_body=1, mat_pin=2, mat_bolt=3):
    """Detailed heavy cast-iron stamping die: machined die shoes, T-slots, cast body, 4 polished guide pins & eyebolts."""
    hw, hd = w * 0.5, d * 0.5
    shoe_h = min(0.085, h * 0.16)
    # Lower machined steel die shoe with clamping flange and recessed T-slot grooves.
    kit.B(bm, xc - hw, xc + hw, y0, y0 + shoe_h, zc - hd, zc + hd, mat_shoe, bevel=0.008)
    for sz in (-hd * 0.72, hd * 0.72):
        kit.B(bm, xc - hw + 0.04, xc + hw - 0.04, y0 + shoe_h - 0.012, y0 + shoe_h + 0.004, zc + sz - 0.018, zc + sz + 0.018, mat_bolt)
    # Heavy cast-iron die body with stepped lower/upper punch blocks and parting seam.
    mid_y = y0 + h * 0.52
    kit.B(bm, xc - hw * 0.84, xc + hw * 0.84, y0 + shoe_h, mid_y - 0.018, zc - hd * 0.78, zc + hd * 0.78, mat_body, bevel=0.012)
    # Recessed machined parting seam cavity between lower and upper die halves.
    kit.B(bm, xc - hw * 0.72, xc + hw * 0.72, mid_y - 0.018, mid_y + 0.018, zc - hd * 0.68, zc + hd * 0.68, mat_bolt)
    kit.B(bm, xc - hw * 0.82, xc + hw * 0.82, mid_y + 0.018, y0 + h - shoe_h, zc - hd * 0.76, zc + hd * 0.76, mat_body, bevel=0.012)
    # Cast stiffening ribs on the front/back die walls.
    for sx in (-hw * 0.45, 0.0, hw * 0.45):
        kit.B(bm, xc + sx - 0.025, xc + sx + 0.025, y0 + shoe_h, y0 + h - shoe_h, zc - hd * 0.81, zc + hd * 0.81, mat_body)
    # Upper machined steel die shoe.
    kit.B(bm, xc - hw * 0.96, xc + hw * 0.96, y0 + h - shoe_h, y0 + h, zc - hd * 0.94, zc + hd * 0.94, mat_shoe, bevel=0.008)
    # Four bright polished steel guide pins + bronze/steel bushings at the four corners.
    for sx in (-1, 1):
        for sz in (-1, 1):
            px_ = xc + sx * (hw - 0.09)
            pz_ = zc + sz * (hd - 0.09)
            kit.C(bm, (px_, y0 + shoe_h, pz_), (px_, y0 + h + 0.05, pz_), 0.032, mat_pin, segs=10)
            kit.C(bm, (px_, y0 + h - shoe_h - 0.09, pz_), (px_, y0 + h - shoe_h, pz_), 0.046, mat_bolt, segs=10)
    # Four heavy forged lifting eyebolts on the side faces of the upper shoe.
    for sx in (-1, 1):
        for sz in (-hd * 0.55, hd * 0.55):
            ex = xc + sx * (hw * 0.96)
            ey = y0 + h - shoe_h * 0.5
            kit.C(bm, (ex, ey, zc + sz), (ex + sx * 0.055, ey, zc + sz), 0.018, mat_bolt, segs=8)
            gw.bm_lathe(bm, (ex + sx * 0.085, ey, zc + sz), (0, 0, 1),
                        [(0.024, -0.014), (0.044, -0.014), (0.044, 0.014), (0.024, 0.014), (0.024, -0.014)], mat=mat_bolt, segs=12)


def build_storage(m, root):
    """Heavy structural die racks with cast-iron stamping dies along the north wall, corrugated parts bins, scrap tubs, coils & blanks."""
    # Materials: 0 rack blue/charcoal steel, 1 safety-orange rack beams, 2 oak timber dunnage,
    # 3 machined steel die shoes, 4 oxblood die cast body, 5 industrial blue-gray die cast body,
    # 6 bright chrome guide pins, 7 dark forged steel bolts/slots.
    die_rng = np.random.default_rng(5107)

    def dies(bm):
        # 7 heavy structural die-storage rack bays along the north wall (x in [-21.5, +4.0], z in [-60.2, -58.3]).
        z_back, z_front = BZ1 + 0.20, BZ1 + 1.92
        bay_w = 3.45
        x_start = -21.2
        nbays = 7
        xs = [x_start + k * bay_w for k in range(nbays + 1)]
        rack_h = 3.55
        levels = [0.22, 1.48, 2.72]
        # Heavy I-beam steel uprights with bolted base plates & cross bracing.
        for xf in xs:
            for zz in (z_back, z_front):
                kit.B(bm, xf - 0.06, xf + 0.06, 0.0, rack_h, zz - 0.06, zz + 0.06, 0)
                kit.B(bm, xf - 0.13, xf + 0.13, 0.0, 0.018, zz - 0.12, zz + 0.12, 7)
            for yh in (0.65, 1.85, 3.05):
                kit.B(bm, xf - 0.03, xf + 0.03, yh - 0.03, yh + 0.03, z_back, z_front, 0)
            kit.C(bm, (xf, 0.35, z_back), (xf, 1.65, z_front), 0.022, 0, segs=6)
            kit.C(bm, (xf, 1.65, z_front), (xf, 2.95, z_back), 0.022, 0, segs=6)
        # Heavy safety-orange crossbeams, steel deck plates, oak dunnage timbers, and 2 detailed dies per bay/tier.
        for k in range(nbays):
            xa, xb = xs[k] + 0.06, xs[k + 1] - 0.06
            for li, yl in enumerate(levels):
                for zz in (z_back + 0.05, z_front - 0.05):
                    kit.B(bm, xa, xb, yl - 0.15, yl, zz - 0.045, zz + 0.045, 1)
                # Steel load deck crossbars.
                for dx_s in np.linspace(xa + 0.25, xb - 0.25, 5):
                    kit.B(bm, dx_s - 0.04, dx_s + 0.04, yl - 0.05, yl, z_back + 0.06, z_front - 0.06, 0)
                # Populate 2 dies per lower/mid tier and 1-2 on the top tier.
                slots = (0.28, 0.72) if li < 2 else ((0.28, 0.72) if k % 2 == 0 else (0.50,))
                for sf in slots:
                    xc = xa + (xb - xa) * sf
                    zc = (z_back + z_front) * 0.5 + float(die_rng.uniform(-0.04, 0.04))
                    dw = float(die_rng.uniform(1.02, 1.28))
                    dd = float(die_rng.uniform(0.95, 1.18))
                    dh = float(die_rng.uniform(0.56, 0.78)) if li < 2 else float(die_rng.uniform(0.46, 0.64))
                    # Pair of 4x4 oak dunnage cribbing timbers under each die.
                    for tz in (-dd * 0.34, dd * 0.34):
                        kit.B(bm, xc - dw * 0.52, xc + dw * 0.52, yl, yl + 0.09, zc + tz - 0.055, zc + tz + 0.055, 2)
                    body_mat = 4 if ((k + li + int(sf * 10)) % 3 == 0) else 5
                    _add_stamping_die(bm, xc, yl + 0.09, zc, dw, dd, dh, mat_shoe=3, mat_body=body_mat, mat_pin=6, mat_bolt=7)

    d = pc.bm_obj("plant_floor_dies", dies,
                  [m["paint"], m["paint"], m["paint"], m["steel"], m["die"], m["press"], m["stamped_steel"], m["steel"]],
                  parent=root, smooth_angle=35)
    kit.tint_mats(d, [
        pc.hexc("#2b4a70"),    # 0 heavy industrial blue-steel rack uprights
        pc.hexc("#d9581a"),    # 1 safety orange heavy beams
        pc.hexc("#967448"),    # 2 oak dunnage timbers
        (0.68, 0.70, 0.72),    # 3 machined steel die shoes
        (1.0, 1.0, 1.0),       # 4 oxblood red die paint (from m["die"])
        (1.0, 1.0, 1.0),       # 5 industrial slate-blue die paint (from m["press"])
        (0.95, 0.96, 0.98),    # 6 bright polished guide pins
        (0.24, 0.26, 0.28),    # 7 dark forged steel bolts & T-slots
    ], grime=lambda q: 0.78 + 0.22 * np.clip(q[:, 1] / 2.2, 0.0, 1.0))

    # Open-top corrugated steel industrial part tubs around the bay (including the two behind the Line 4 whiteboard).
    bin_specs = [
        (16.0, -31.0, "#4c5862"), (17.4, -31.0, "#2f5378"),
        (-8.0, -42.5, "#4c5862"), (-6.5, -42.5, "#2f5378"),
        (8.0, -42.5, "#4c5862"), (22.0, -44.0, "#2f5378"), (22.0, -45.5, "#4c5862"),
    ]

    def bins(bm):
        for (bx_, bz_, _col) in bin_specs:
            kit.corrugated_tub(bm, bx_, bz_, w=1.08, d=0.92, h=0.84, y_floor=0.14, wall_mat=0, foot_mat=1)

    b = pc.bm_obj("plant_floor_bins", bins, [m["paint"], m["steel"]], parent=root, smooth_angle=None)
    v = pc.world_verts(b)
    me = b.data
    vc = np.ones((len(v), 3), dtype=np.float32)
    steel_c = np.array([0.30, 0.32, 0.34], dtype=np.float32)
    for p_ in me.polygons:
        idx = list(p_.vertices)
        if p_.material_index == 1:
            vc[idx] = steel_c
        else:
            px_m = float(v[idx, 0].mean())
            pz_m = float(v[idx, 2].mean())
            best = min(bin_specs, key=lambda sp: (sp[0] - px_m) ** 2 + (sp[1] - pz_m) ** 2)
            vc[idx] = pc.hexc(best[2])
    vc *= (0.76 + 0.24 * np.clip(v[:, 1] / 0.82, 0.0, 1.0))[:, None]
    gw.set_vertex_colors(me, np.clip(vc, 0.0, 1.0))

    # Visible stamped steel brackets piled cleanly inside each open corrugated tub.
    br_rng = np.random.default_rng(4417)

    def bin_brackets(bm):
        for (bx_, bz_, _col) in bin_specs:
            # Lower settled bed of nested stamped steel so there are no empty holes when viewed from above.
            kit.B(bm, bx_ - 0.48, bx_ + 0.48, 0.18, 0.56, bz_ - 0.40, bz_ + 0.40, 0)
            # Dense mound of individual 3D stamped L-brackets heaped up to the rim.
            for j in range(68):
                ox = float(br_rng.uniform(-0.40, 0.40))
                oz = float(br_rng.uniform(-0.33, 0.33))
                mound = max(0.0, 1.0 - (ox / 0.48) ** 2 - (oz / 0.40) ** 2) * 0.14
                hy = 0.56 + 0.18 * (j / 68.0) + mound + float(br_rng.uniform(-0.02, 0.02))
                bracket(bm, (bx_ + ox, min(hy, 0.86), bz_ + oz),
                        (float(br_rng.uniform(-0.55, 0.55)), float(br_rng.uniform(-0.55, 0.55)), float(br_rng.uniform(0.0, 6.28))))

    bp_bins = pc.bm_obj("plant_floor_bin_parts", bin_brackets, [m["stamped_steel"]], parent=root, smooth_angle=None)
    pc.tint(bp_bins, (0.85, 0.87, 0.90), grime=lambda q: 0.45 + 0.55 * np.clip((q[:, 1] - 0.45) / 0.40, 0.0, 1.0))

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
            kit.coil(bm, x, 0.83, LINE_Z - 5.2, 0.32, 0.78, w, axis="x", mat_end=3)
            for dz in (-0.45, 0.45):
                kit.B(bm, x - w / 2 - 0.05, x + w / 2 + 0.05, 0.0, 0.16, LINE_Z - 5.2 + dz - 0.12, LINE_Z - 5.2 + dz + 0.12, mat=2)

    sc = pc.bm_obj("plant_floor_spare_coils", spare_coils, [m["steel"], m["steel"], m["paint"], m["coil_end"]], parent=root, smooth_angle=40)
    kit.tint_mats(sc, [(0.58, 0.59, 0.6), (0.2, 0.22, 0.25), pc.hexc("#8a6a44"), (0.94, 0.96, 0.98)])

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

    # Perimeter wall-angle ceiling trim / crown molding around all four office walls right at the ceiling edge.
    def ceiling_trim(bm):
        ty0, ty1, th = ceil - 0.044, ceil + 0.004, 0.026
        # East, north, south, and west wall perimeter trim strips.
        box(bm, x1 - th, x1 + 0.002, ty0, ty1, z1, z0)
        box(bm, x0, x1, ty0, ty1, z1 - 0.002, z1 + th)
        box(bm, x0, x1, ty0, ty1, z0 - th, z0 + 0.002)
        box(bm, x0 - 0.002, x0 + th, ty0, ty1, z1, z0)
        # Crisp lower bead lip on the trim molding.
        box(bm, x1 - th - 0.008, x1, ty0 - 0.008, ty0, z1, z0)
        box(bm, x0, x1, ty0 - 0.008, ty0, z1, z1 + th + 0.008)
        box(bm, x0, x1, ty0 - 0.008, ty0, z0 - th - 0.008, z0)
        box(bm, x0, x0 + th + 0.008, ty0 - 0.008, ty0, z1, z0)

    ctrim = pc.bm_obj("plant_floor_office_ceiling_trim", ceiling_trim, [m["abs_plastic"]], parent=root, smooth_angle=None)
    pc.tint(ctrim, pc.hexc("#d9d6ce"))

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

    # Beige 1990s CRT monitor on the far-left visible corner of the desk, angled toward Linda/supervisor
    # and well clear of Linda's face, Roger's sightline, the envelope corridor, and the badge drop spot.
    cx, cz, y = dx + 0.24, dz - 0.22, DESK_Y
    F = kit.Frame(cx, cz, -2.28)

    def crt(bm):
        F.cyl(bm, (0.0, y, 0.0), (0.0, y + 0.03, 0.0), 0.13, 0, segs=20)
        F.box(bm, -0.05, 0.05, y + 0.03, y + 0.09, -0.085, 0.085, 0)
        F.box(bm, -0.02, 0.055, y + 0.07, y + 0.41, -0.19, 0.19, 0, bevel=0.015, segs=2)           # bezel
        F.box(bm, -0.34, -0.02, y + 0.10, y + 0.38, -0.165, 0.165, 0, bevel=0.03, segs=2)          # tube housing
        F.box(bm, -0.40, -0.28, y + 0.14, y + 0.33, -0.105, 0.105, 0, bevel=0.02, segs=2)
        for k in range(6):
            F.box(bm, -0.28 + k * 0.038, -0.265 + k * 0.038, y + 0.381, y + 0.384, -0.11, 0.11, 1)  # vents
        F.box(bm, 0.055, 0.060, y + 0.085, y + 0.105, 0.11, 0.16, 1)                                # controls
        F.cyl(bm, (0.055, y + 0.095, 0.172), (0.061, y + 0.095, 0.172), 0.006, 2, segs=8)          # power LED
        # Compact 1990s beige keyboard & mouse tucked neatly beside the CRT on the north side of the desk.
        K = kit.Frame(dx + 0.04, dz - 0.56, -0.35)
        K.box(bm, -0.082, 0.082, y, y + 0.026, -0.215, 0.215, 0, bevel=0.005)
        K.box(bm, -0.070, 0.068, y + 0.025, y + 0.029, -0.200, 0.200, 3)
        K.box(bm, -0.068, -0.054, y + 0.029, y + 0.039, -0.194, 0.120, 1)
        for r in range(4):
            rx0 = -0.044 + r * 0.027
            K.box(bm, rx0, rx0 + 0.020, y + 0.029, y + 0.040 - r * 0.002, -0.194, 0.120, 1)
        K.box(bm, -0.068, 0.060, y + 0.029, y + 0.038, 0.136, 0.196, 1)
        Mo = kit.Frame(dx + 0.14, dz - 0.84, -0.35)
        Mo.box(bm, -0.095, 0.095, y, y + 0.003, -0.082, 0.082, 3)
        Mo.box(bm, -0.045, 0.045, y + 0.003, y + 0.032, -0.028, 0.028, 0, bevel=0.011, segs=2)
        gw.bm_tube(bm, [Mo.p(-0.045, y + 0.01, 0.0), Mo.p(-0.11, y + 0.004, 0.05), K.p(-0.09, y + 0.004, -0.20), F.p(-0.26, y + 0.004, -0.16)],
                   0.003, mat=3, segs=4)

    cr = pc.bm_obj("plant_floor_office_crt", crt, [m["abs_plastic"], m["abs_plastic"], m["led_green"], m["abs_plastic"]], parent=root, smooth_angle=30)
    kit.tint_mats(cr, [pc.hexc("#cfc5ac"), pc.hexc("#96907e"), (1, 1, 1), (0.04, 0.04, 0.05)])

    def screen(bm):
        # Dark recessed CRT glass rim (mat 0) + crisp UV-mapped 1995 DOS terminal display face (mat 1).
        F.box(bm, 0.054, 0.062, y + 0.105, y + 0.37, -0.158, 0.158, 0, bevel=0.004)
        _uv_quad(
            bm,
            F.p(0.0645, y + 0.114, 0.148),
            F.p(0.0645, y + 0.114, -0.148),
            F.p(0.0645, y + 0.360, -0.148),
            F.p(0.0645, y + 0.360, 0.148),
            mat=1, u0=0.0, v0=0.0, u1=1.0, v1=1.0
        )

    scr = pc.bm_obj("plant_floor_office_crt_screen", screen, [m["abs_plastic"], m["crt_dos"]], parent=root, smooth_angle=None)
    kit.tint_mats(scr, [(0.035, 0.042, 0.038), (1.0, 1.0, 1.0)])

    # Sculpted sloped-console 1995 Meridian multi-line desk phone on the front-right corner of the desk
    # (angled so the sloped keypad deck, multi-line buttons, handset cradle & coiled cord read clearly from Roger's chair!).
    # Materials: 0 charcoal ABS console & handset, 1 light-gray sculpted keypad & line buttons,
    # 2 dark LCD display screen, 3 white extension directory strip, 4 glowing green active-line LED.
    P = kit.Frame(dx - 0.22, dz + 0.80, math.radians(-52.0))

    def phone(bm):
        # 1. Sculpted sloped wedge console (front x=-0.105 low at y+0.022, rear x=+0.095 elevated to y+0.076).
        n_sl = 6
        z_l, z_r = -0.112, 0.112
        # Build clean sloped console silhouette as extruded wedge profile across z_l..z_r.
        prof_xz = [
            (-0.105, y + 0.002),
            (0.096, y + 0.002),
            (0.096, y + 0.072),
            (0.088, y + 0.078),
            (-0.096, y + 0.026),
            (-0.105, y + 0.018),
        ]
        v_l = [bm.verts.new(gw.g2b(*P.p(px_, py_, z_l))) for px_, py_ in prof_xz]
        v_r = [bm.verts.new(gw.g2b(*P.p(px_, py_, z_r))) for px_, py_ in prof_xz]
        try:
            f_l = bm.faces.new(v_l[::-1])
            f_r = bm.faces.new(v_r)
            f_l.material_index = 0
            f_r.material_index = 0
            for k_p in range(len(prof_xz)):
                kn = (k_p + 1) % len(prof_xz)
                f_s = bm.faces.new((v_l[k_p], v_l[kn], v_r[kn], v_r[k_p]))
                f_s.material_index = 0
        except ValueError:
            pass
        # Helper: height of sloped console top surface at local x in [-0.096, 0.088].
        def slope_y(lx):
            t_s = (lx - (-0.096)) / (0.088 - (-0.096))
            return y + 0.026 + t_s * (0.078 - 0.026)

        # 2. Recessed left-side handset cradle walls (z in [-0.104, -0.044]) + twin black hook-switch plungers.
        for x_cr in (-0.068, 0.056):
            sy = slope_y(x_cr)
            P.box(bm, x_cr - 0.014, x_cr + 0.014, sy - 0.004, sy + 0.014, -0.102, -0.046, 0, bevel=0.003)
        for z_pl in (-0.084, -0.064):
            P.box(bm, 0.022, 0.036, slope_y(0.029) - 0.002, slope_y(0.029) + 0.010, z_pl - 0.005, z_pl + 0.005, 0)

        # 3. Right-side sloped control deck: dark recessed monochrome LCD window + white extension directory strip.
        P.box(bm, 0.048, 0.080, slope_y(0.064) - 0.002, slope_y(0.064) + 0.006, -0.032, 0.096, 2, bevel=0.002)
        P.box(bm, -0.016, 0.036, slope_y(0.010) - 0.001, slope_y(0.010) + 0.004, 0.046, 0.094, 3)
        # 2x4 programmable multi-line / feature keys along upper-right deck + glowing green active-line LED.
        for r_f in range(4):
            fx = -0.012 + r_f * 0.0145
            fy = slope_y(fx)
            for c_f in range(2):
                fz = 0.016 + c_f * 0.020
                P.box(bm, fx - 0.0045, fx + 0.0045, fy - 0.001, fy + 0.0065, fz - 0.007, fz + 0.007, 1, bevel=0.001)
        # Active green Line-1 indicator LED.
        P.box(bm, 0.028, 0.035, slope_y(0.031) + 0.002, slope_y(0.031) + 0.007, 0.004, 0.011, 4)

        # 4. Crisp 3x4 sculpted light-gray numeric keypad grid angled along the lower-right sloped deck.
        for r in range(4):
            kx = -0.080 + r * 0.0185
            ky = slope_y(kx)
            for c in range(3):
                kz = -0.024 + c * 0.022
                P.box(bm, kx - 0.0062, kx + 0.0062, ky - 0.001, ky + 0.0075, kz - 0.0072, kz + 0.0072, 1, bevel=0.0015)
        # Speakerphone grille slots on lower-right corner.
        for sg in range(4):
            P.box(bm, -0.086 + sg * 0.008, -0.083 + sg * 0.008, slope_y(-0.084 + sg * 0.008), slope_y(-0.084 + sg * 0.008) + 0.003, 0.052, 0.092, 2)

        # 5. Sculpted ergonomic Meridian handset resting in the left cradle (angled with the console slope!).
        # Tapered curved grip spine + contoured beveled earpiece (rear +x) & mouthpiece (front -x) cups.
        hs_pts = [
            P.p(-0.076, slope_y(-0.076) + 0.024, -0.074),
            P.p(-0.040, slope_y(-0.040) + 0.032, -0.074),
            P.p(0.000, slope_y(0.000) + 0.036, -0.074),
            P.p(0.040, slope_y(0.040) + 0.032, -0.074),
            P.p(0.068, slope_y(0.068) + 0.024, -0.074),
        ]
        gw.bm_tube(bm, hs_pts, 0.0155, mat=0, segs=10)
        for x_cup in (-0.078, 0.068):
            yc_h = slope_y(x_cup) + 0.020
            P.box(bm, x_cup - 0.022, x_cup + 0.022, yc_h - 0.016, yc_h + 0.018, -0.100, -0.048, 0, bevel=0.010, segs=2)

        # 6. Realistic helical coiled black handset cord cascading from the front handset mouthpiece visibly out onto the
        # left desk blotter (between the phone console and stapler) and looping cleanly back into the console RJ9 jack.
        # RJ9 modular strain-relief boot on the handset mouthpiece & left rear console flank.
        P.cyl(bm, (-0.094, slope_y(-0.094) + 0.013, -0.074), (-0.114, slope_y(-0.094) + 0.004, -0.098), 0.0055, 0, segs=8)
        P.cyl(bm, (0.068, y + 0.024, -0.106), (0.068, y + 0.022, -0.124), 0.0055, 0, segs=8)
        handset_pts = [
            P.p(-0.104, slope_y(-0.094) + 0.009, -0.088),
            P.p(-0.116, y + 0.026, -0.118),
            P.p(-0.112, y + 0.017, -0.140),
        ]
        n_coils = 18.0
        for t in np.linspace(0.0, n_coils * 2.0 * math.pi, 168):
            u = t / (n_coils * 2.0 * math.pi)
            # Sweeping natural U-arc resting visibly on the desk blotter alongside the phone's left edge,
            # tucked cleanly clear of both the black stapler and the kraft severance envelope.
            axis_x = -0.106 + u * 0.174
            axis_z = -0.130 - 0.020 * math.sin(u * math.pi)
            axis_y = y + 0.0165 + 0.004 * (1.0 - math.sin(u * math.pi))
            hr = 0.0108
            cx_c = axis_x + 0.0032 * math.cos(t)
            cy_c = axis_y + hr * math.sin(t)
            cz_c = axis_z + hr * math.cos(t)
            handset_pts.append(P.p(cx_c, cy_c, cz_c))
        handset_pts.extend([
            P.p(0.070, y + 0.020, -0.136),
            P.p(0.068, y + 0.023, -0.112),
        ])
        gw.bm_tube(bm, handset_pts, 0.0034, mat=5, segs=6)

        # 7. Wall line cord running neatly off the rear of the phone base straight to the rear (+x) edge of the desk.
        gw.bm_tube(bm, [
            P.p(0.096, y + 0.016, 0.020),
            (dx + 0.06, y + 0.005, dz + 0.68),
            (dx + 0.34, y + 0.005, dz + 0.56),
            (dx + 0.415, y - 0.018, dz + 0.54),
            (dx + 0.425, y - 0.28, dz + 0.54),
        ], 0.0025, mat=0, segs=4)

    ph = pc.bm_obj("plant_floor_office_phone", phone,
                   [m["abs_plastic"], m["abs_plastic"], m["abs_plastic"], m["paper"], m["led_green"], m["abs_plastic"]],
                   parent=root, smooth_angle=35)
    kit.tint_mats(ph, [(0.055, 0.058, 0.064), (0.58, 0.59, 0.56), (0.04, 0.07, 0.05), (0.90, 0.89, 0.85), (1.0, 1.0, 1.0),
                       (0.088, 0.092, 0.100)])

    # Authentic 1990s HR desk dressing: dark leatherette desk blotter, walnut & brass 'L. MARSH - HR' nameplate,
    # stoneware ceramic coffee mug with handle, metal in-tray with stacked HR folders, stapler & pen.
    # All strictly clear of plant_floor_envelope slide corridor (24.04..24.55, -18.44..-18.10) & badge drop (24.20, -18.60).
    # Materials: 0 dark leatherette blotter / black stapler, 1 warm walnut wood, 2 nameplate UV face,
    # 3 stoneware ceramic mug, 4 dark coffee, 5 brushed steel in-tray & stapler rail, 6 manila HR folders, 7 brass trim.
    def desk_props(bm):
        # Dark leatherette desk blotter pad resting flush on the foreground/center-right desk surface.
        kit.B(bm, dx - 0.24, dx + 0.34, y, y + 0.0032, dz + 0.48, dz + 0.92, 0, bevel=0.001)
        # Brass-trimmed walnut desk nameplate ('L. MARSH - HR') angled squarely toward Roger's chair.
        NP = kit.Frame(dx + 0.12, dz + 0.68, math.radians(146.0))
        NP.box(bm, -0.024, 0.024, y + 0.0032, y + 0.014, -0.118, 0.118, 1, bevel=0.002)
        NP.box(bm, -0.020, 0.015, y + 0.014, y + 0.056, -0.112, 0.112, 1, bevel=0.002)
        # Slanted front face of the nameplate (+x in NP frame points toward Roger; +z is Roger's left, -z is Roger's right)
        # with outward +x normal and left-to-right UV mapping so 'L. MARSH - HR' reads crisply from Roger's chair.
        uv = bm.loops.layers.uv.verify()
        p_l_bot = NP.p(0.023, y + 0.014, 0.106)
        p_r_bot = NP.p(0.023, y + 0.014, -0.106)
        p_r_top = NP.p(0.017, y + 0.054, -0.106)
        p_l_top = NP.p(0.017, y + 0.054, 0.106)
        f_np = pc.bm_quad(bm, p_l_bot, p_r_bot, p_r_top, p_l_top, mat=2)
        for lp, (uu, vv) in zip(f_np.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            lp[uv].uv = (uu, vv)
        # Ceramic coffee mug (warm stoneware body + curved C-handle + dark coffee meniscus) beside Linda's hand.
        mx_c, mz_c = dx + 0.27, dz + 0.86
        gw.bm_lathe(bm, (mx_c, y + 0.0032, mz_c), (0, 1, 0), [
            (0.0, 0.0), (0.036, 0.0), (0.041, 0.006), (0.042, 0.092), (0.038, 0.096),
            (0.034, 0.092), (0.034, 0.072), (0.0, 0.072)
        ], mat=3, segs=20)
        gw.bm_cyl(bm, (mx_c, y + 0.074, mz_c), (mx_c, y + 0.077, mz_c), 0.033, mat=4, segs=18)
        gw.bm_tube(bm, [
            (mx_c - 0.040, y + 0.078, mz_c - 0.006),
            (mx_c - 0.068, y + 0.074, mz_c - 0.006),
            (mx_c - 0.072, y + 0.048, mz_c - 0.006),
            (mx_c - 0.066, y + 0.024, mz_c - 0.006),
            (mx_c - 0.040, y + 0.022, mz_c - 0.006),
        ], 0.0065, mat=3, segs=8)
        # Metal in-tray stacked with manila HR folders on the east-center edge of the desk (between CRT and Linda).
        IT = kit.Frame(dx + 0.24, dz + 0.36, -0.18)
        IT.box(bm, -0.13, 0.13, y, y + 0.006, -0.165, 0.165, 5)
        IT.box(bm, -0.13, -0.122, y + 0.006, y + 0.056, -0.165, 0.165, 5)
        IT.box(bm, 0.122, 0.13, y + 0.006, y + 0.056, -0.165, 0.165, 5)
        IT.box(bm, -0.13, 0.13, y + 0.006, y + 0.056, -0.165, -0.157, 5)
        for kf in range(4):
            fy = y + 0.008 + kf * 0.0085
            IT.box(bm, -0.115 + (kf % 2) * 0.006, 0.112, fy, fy + 0.006, -0.148, 0.148, 6)
            IT.box(bm, -0.115 + kf * 0.045, -0.055 + kf * 0.045, fy, fy + 0.006, 0.148, 0.162, 6)
        # Black steel desktop stapler + brass-clipped ballpoint pen resting on the blotter cleanly left of the 18-coil phone cord.
        ST = kit.Frame(dx - 0.082, dz + 0.530, 0.22)
        ST.box(bm, -0.075, 0.075, y + 0.0032, y + 0.014, -0.018, 0.018, 0, bevel=0.002)
        ST.box(bm, -0.065, 0.068, y + 0.014, y + 0.022, -0.012, 0.012, 5)
        ST.box(bm, -0.072, 0.072, y + 0.022, y + 0.042, -0.017, 0.017, 0, bevel=0.004)
        # Ballpoint pen resting beside the blotter, cleanly separated from the shifted stapler.
        PN = kit.Frame(dx + 0.058, dz + 0.520, 0.78)
        PN.cyl(bm, (-0.072, y + 0.008, 0.0), (0.062, y + 0.008, 0.0), 0.0045, 0, segs=8)
        PN.cyl(bm, (0.062, y + 0.008, 0.0), (0.076, y + 0.008, 0.0), 0.0045, 7, segs=8, r2=0.001)

    dp_obj = pc.bm_obj("plant_floor_office_desk_props", desk_props,
                       [m["abs_plastic"], m["paint"], m["nameplate"], m["abs_plastic"], m["plastic"], m["abs_plastic"], m["paper"], m["brass"]],
                       parent=root, smooth_angle=35)
    kit.tint_mats(dp_obj, [
        (0.06, 0.065, 0.07),    # 0 dark charcoal leatherette desk blotter & black stapler
        pc.hexc("#56361f"),     # 1 varnished walnut wood nameplate base
        (1.0, 1.0, 1.0),        # 2 crisp brushed brass/bronze nameplate face
        pc.hexc("#d2cbb8"),     # 3 warm ceramic stoneware coffee mug
        pc.hexc("#22150c"),     # 4 dark coffee inside mug
        (0.18, 0.20, 0.22),     # 5 sleek enameled charcoal metal in-tray & stapler rail
        pc.hexc("#d8c28c"),     # 6 manila HR folders
        (1.0, 1.0, 1.0),        # 7 brass pen tip
    ])

    # Upgraded 1990s fabric-padded steel-frame office chairs with contoured upholstery & armrests:
    # the supervisor's on the east, the player's (visitor) on the west, HR's at the southeast corner.
    for name, (cx_, cz_, yaw) in (("plant_floor_office_chair_supervisor", (dx + 0.75, dz, 90.0)),
                                  ("plant_floor_office_chair_player", (dx - 0.85, dz, -90.0)),
                                  ("plant_floor_office_chair_hr", (dx + 0.7, dz + 1.05, 35.0))):
        CF = kit.Frame(cx_, cz_, math.radians(yaw) + math.pi / 2.0)

        def ch(bm, cx_=cx_, cz_=cz_, yaw=yaw, CF=CF):
            pe.chair(bm, cx_, cz_, math.radians(yaw))
            # Curved tubular steel armrest uprights supporting padded black polypropylene arm caps.
            for s_a in (-1, 1):
                CF.cyl(bm, (-0.16, 0.46, s_a * 0.255), (-0.16, 0.65, s_a * 0.255), 0.011, 0, segs=8)
                CF.cyl(bm, (0.14, 0.46, s_a * 0.255), (0.14, 0.65, s_a * 0.255), 0.011, 0, segs=8)

        fr = pc.bm_obj(name + "_frame", ch, [m["steel"]], parent=root, smooth_angle=40)
        pc.tint(fr, (0.36, 0.38, 0.40))

        def seat(bm, CF=CF):
            # Contoured fabric-padded seat cushion (mat=0) + dark molded under-pan shell (mat=1).
            CF.box(bm, -0.23, 0.23, 0.425, 0.445, -0.24, 0.24, 1, bevel=0.008, segs=1)
            CF.box(bm, -0.235, 0.235, 0.442, 0.502, -0.245, 0.245, 0, bevel=0.022, segs=2)
            # Contoured lumbar-padded backrest cushion (mat=0) + dark molded rear back shell (mat=1).
            CF.box(bm, -0.255, -0.228, 0.58, 0.89, -0.225, 0.225, 1, bevel=0.012, segs=2)
            CF.box(bm, -0.232, -0.185, 0.585, 0.885, -0.222, 0.222, 0, bevel=0.020, segs=2)
            # Molded black polypropylene armrest pads.
            for s_a in (-1, 1):
                CF.box(bm, -0.20, 0.19, 0.645, 0.675, s_a * 0.255 - 0.028, s_a * 0.255 + 0.028, 1, bevel=0.008, segs=2)

        st = pc.bm_obj(name + "_seat", seat, [m["office_fabric"], m["abs_plastic"]], parent=root, smooth_angle=35)
        kit.tint_mats(st, [pc.hexc("#4b5548"), (0.07, 0.075, 0.08)])
        mk = pc.marker(name, (cx_, 0.0, cz_), yaw, parent=root, extras={"seatY": 0.48})
        reparent(fr, mk)
        reparent(st, mk)
        if name.endswith("_supervisor"):
            # Softly curved, gravity-draped wool/canvas jacket resting naturally over Linda's HR office guest chair backrest:
            # rounded slumped shoulders, parted open-front lapels, deep soft vertical pleats, curved organic hem, and two draped sleeves.
            def coat(bm, cx_=cx_, cz_=cz_):
                uv = bm.loops.layers.uv.verify()
                bx_ = cx_ + 0.228
                nz = 24
                # Continuous draped cloth spine strictly proud of the backrest cushion (front face at bx_ - 0.043, top at y = 0.885).
                spine = [
                    (-0.072, 0.655, 0.174, 0.016,  0.012, 0.26),  # soft uneven hanging front hem (open center V)
                    (-0.069, 0.722, 0.186, 0.014,  0.009, 0.20),  # lower front panels with soft gravity folds
                    (-0.065, 0.788, 0.194, 0.012,  0.006, 0.14),  # mid chest panels parting toward lapels
                    (-0.061, 0.848, 0.198, 0.008,  0.003, 0.07),  # upper chest / lapel fold roll (proud of cushion!)
                    (-0.050, 0.892, 0.202, 0.005,  0.001, 0.02),  # front rounded shoulder wrap clearing y=0.885 top rail
                    (-0.014, 0.910, 0.205, 0.004,  0.000, 0.00),  # soft slumped crest hugging chair top rail
                    ( 0.020, 0.902, 0.204, 0.005,  0.002, 0.00),  # rear shoulder slope
                    ( 0.036, 0.848, 0.200, 0.010,  0.006, 0.00),  # upper rear back drape
                    ( 0.044, 0.760, 0.194, 0.016,  0.010, 0.00),  # mid back vertical pleats
                    ( 0.050, 0.655, 0.188, 0.020,  0.014, 0.00),  # lower rear drape folds
                    ( 0.054, 0.535, 0.180, 0.022,  0.018, 0.00),  # softly curved hanging rear hem
                ]
                thick = 0.011
                outer_grid, inner_grid = [], []
                for si, (xo, yy, hw, famp, zsh, split_w) in enumerate(spine):
                    row_o, row_i = [], []
                    sp_prev = spine[max(0, si - 1)]
                    sp_next = spine[min(len(spine) - 1, si + 1)]
                    tx, ty = sp_next[0] - sp_prev[0], sp_next[1] - sp_prev[1]
                    tl = max(math.hypot(tx, ty), 1e-6)
                    nx_, ny_ = -ty / tl, tx / tl
                    for zi in range(nz + 1):
                        u = (zi / nz) * 2.0 - 1.0  # -1..+1 along z
                        au = abs(u)
                        # Multi-harmonic soft vertical drapery pleats + subtle asymmetric weight toward +z.
                        fold = famp * (
                            0.55 * math.sin(u * math.pi * 2.2 + 0.7 + si * 0.18)
                            + 0.30 * math.cos(u * math.pi * 3.8 - 0.4)
                            + 0.15 * math.sin(u * math.pi * 5.5 + 0.9)
                        )
                        # Soft open-front center lapel V-dip and curled lapel ridges on the front panels (si <= 4).
                        lapel_lift = 0.0
                        center_dip = 0.0
                        if split_w > 0.0:
                            center_dip = split_w * 0.15 * math.exp(-((u / 0.24) ** 2))
                            lapel_lift = 0.010 * math.exp(-(((au - 0.28) / 0.14) ** 2)) * (1.0 - si * 0.15)
                        # Organic drooping curved hem on hanging ends; keep shoulder crest (si 4..6) strictly above chair top y=0.885!
                        if si in (4, 5, 6):
                            edge_droop = -0.008 * (au ** 2.6)
                        else:
                            edge_droop = -0.024 * (au ** 2.2) - 0.010 * math.sin(u * math.pi * 1.5 + 0.5)
                        asym_y = -0.012 * u * (0.3 + 0.7 * (si / (len(spine) - 1))) if si not in (4, 5, 6) else -0.003 * u
                        px_ = bx_ + xo + nx_ * (thick * 0.5 + fold + lapel_lift)
                        # Clamp front drape strictly in front of backrest cushion (bx_ - 0.043) so zero green fabric ever pokes through!
                        if si <= 3:
                            px_ = min(px_, bx_ - 0.056)
                        py_ = yy + edge_droop + center_dip + asym_y + ny_ * (thick * 0.5 + fold * 0.45)
                        if si in (4, 5, 6):
                            py_ = max(py_, 0.892)
                        pz_ = cz_ + zsh + u * hw * (1.0 - 0.05 * (au ** 3))
                        row_o.append(bm.verts.new(gw.g2b(px_, py_, pz_)))
                        row_i.append(bm.verts.new(gw.g2b(px_ - nx_ * thick, py_ - ny_ * thick, pz_)))
                    outer_grid.append(row_o)
                    inner_grid.append(row_i)

                def _quad(vs):
                    try:
                        f = bm.faces.new(vs)
                        f.smooth = True
                        for lp in f.loops:
                            lp[uv].uv = (lp.vert.co.y * 2.6, lp.vert.co.z * 2.6)
                    except ValueError:
                        pass

                for si in range(len(spine) - 1):
                    for zi in range(nz):
                        _quad((outer_grid[si][zi], outer_grid[si][zi + 1], outer_grid[si + 1][zi + 1], outer_grid[si + 1][zi]))
                        _quad((inner_grid[si][zi + 1], inner_grid[si][zi], inner_grid[si + 1][zi], inner_grid[si + 1][zi + 1]))
                    _quad((inner_grid[si][0], outer_grid[si][0], outer_grid[si + 1][0], inner_grid[si + 1][0]))
                    _quad((outer_grid[si][nz], inner_grid[si][nz], inner_grid[si + 1][nz], outer_grid[si + 1][nz]))
                for zi in range(nz):
                    _quad((inner_grid[0][zi], inner_grid[0][zi + 1], outer_grid[0][zi + 1], outer_grid[0][zi]))
                    _quad((outer_grid[-1][zi], outer_grid[-1][zi + 1], inner_grid[-1][zi + 1], inner_grid[-1][zi]))

                # Soft folded wool collar roll nestled organically around the top neck crest (integrated cloth loft, never a floating rod).
                col_n = 14
                col_rings = []
                for ci in range(col_n + 1):
                    u = (ci / col_n) * 2.0 - 1.0
                    cx_c = bx_ - 0.010 - 0.044 * (u * u)
                    cy_c = 0.906 - 0.042 * (u * u) - 0.008 * abs(u)
                    cz_c = cz_ + 0.004 + u * 0.105
                    rx_c = 0.018 * (1.0 - 0.25 * u * u)
                    ry_c = 0.011 * (1.0 - 0.20 * u * u)
                    ring = []
                    for k in range(10):
                        ang = 2.0 * math.pi * k / 10
                        ring.append(bm.verts.new(gw.g2b(cx_c + math.cos(ang) * rx_c, cy_c + math.sin(ang) * ry_c, cz_c)))
                    col_rings.append(ring)
                for r0, r1 in zip(col_rings[:-1], col_rings[1:]):
                    for k in range(10):
                        _quad((r0[k], r0[(k + 1) % 10], r1[(k + 1) % 10], r1[k]))

                # Two naturally flattened, gravity-draped wool jacket sleeves hanging over the backrest shoulders (south sleeve slightly forward).
                sleeve_specs = [
                    [(bx_ - 0.018, 0.878, cz_ + 0.188, 0.030, 0.024),
                     (bx_ - 0.036, 0.805, cz_ + 0.214, 0.032, 0.022),
                     (bx_ - 0.044, 0.720, cz_ + 0.220, 0.030, 0.020),
                     (bx_ - 0.036, 0.635, cz_ + 0.212, 0.028, 0.018),
                     (bx_ - 0.024, 0.565, cz_ + 0.198, 0.024, 0.015)],
                    [(bx_ + 0.004, 0.876, cz_ - 0.186, 0.029, 0.022),
                     (bx_ + 0.024, 0.800, cz_ - 0.208, 0.031, 0.020),
                     (bx_ + 0.034, 0.710, cz_ - 0.212, 0.029, 0.019),
                     (bx_ + 0.032, 0.618, cz_ - 0.202, 0.026, 0.017),
                     (bx_ + 0.026, 0.555, cz_ - 0.190, 0.022, 0.014)],
                ]
                for sl_pts in sleeve_specs:
                    s_rings = []
                    for idx_s, (sx, sy, sz, rx_s, rz_s) in enumerate(sl_pts):
                        ring = []
                        for k in range(12):
                            ang = 2.0 * math.pi * k / 12
                            wrinkle = 0.004 * math.sin(3.0 * ang + idx_s * 1.4)
                            ring.append(bm.verts.new(gw.g2b(sx + math.cos(ang) * (rx_s + wrinkle), sy, sz + math.sin(ang) * (rz_s + wrinkle))))
                        s_rings.append(ring)
                    for r0, r1 in zip(s_rings[:-1], s_rings[1:]):
                        for k in range(12):
                            _quad((r0[k], r0[(k + 1) % 12], r1[(k + 1) % 12], r1[k]))
                    try:
                        bm.faces.new(s_rings[-1])
                    except ValueError:
                        pass

            ct = pc.bm_obj("plant_floor_office_coat", coat, [m["office_fabric"]], parent=root, smooth_angle=55)
            pc.tint(ct, pc.hexc("#685947"), grime=lambda q: np.clip(
                0.70 + 0.24 * np.clip((q[:, 1] - 0.52) / 0.42, 0, 1) + 0.09 * np.sin((q[:, 2] - cz_) * 26.0), 0.55, 1.0))
            reparent(ct, mk)
    pc.marker("plant_floor_linda", (dx + 0.7, 0.0, dz + 1.05), 35.0, parent=root, extras={"note": "HR (Linda), seated in the HR chair"})

    # Thin 4.2 mm 1995 kraft manila Personnel severance envelope with physical triangular flap seam,
    # 2-piece stamped brass prong clasp, and crisp HALVORSEN STAMPING / CONFIDENTIAL printed face.
    # Materials: 0 kraft manila paper edges/flap, 1 printed top face (pf_envelope), 2 stamped brass clasp.
    def env(bm):
        uv = bm.loops.layers.uv.verify()
        ew, el, eh = 0.082, 0.114, 0.0042
        # Chamfered thin paper envelope body (~4.2 mm realistic stuffed-packet thickness).
        kit.B(bm, -ew, ew, 0.0, eh, -el, el, 0, bevel=0.0008, segs=1)
        # Crisp printed top face (+y normal, upright toward Roger's chair: -x=left, +x=right, +z=top, -z=bottom).
        f = pc.bm_quad(bm, (-ew + 0.0005, eh + 0.00025, el - 0.0005), (ew - 0.0005, eh + 0.00025, el - 0.0005),
                       (ew - 0.0005, eh + 0.00025, -el + 0.0005), (-ew + 0.0005, eh + 0.00025, -el + 0.0005), mat=1)
        for lp, (uu, vv) in zip(f.loops, ((0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0))):
            lp[uv].uv = (uu, vv)
        # Sculpted 0.5 mm raised triangular top flap seam folded down from +z top edge toward clasp tip (z = +0.054).
        y_f0, y_f1 = eh + 0.0002, eh + 0.00075
        flap_pts = [(-ew + 0.003, el - 0.003), (ew - 0.003, el - 0.003), (0.010, 0.054), (-0.010, 0.054)]
        vb = [bm.verts.new(gw.g2b(px_, y_f0, pz_)) for px_, pz_ in flap_pts]
        vt = [bm.verts.new(gw.g2b(px_, y_f1, pz_)) for px_, pz_ in flap_pts]
        try:
            ft = bm.faces.new(vt)
            ft.material_index = 0
            for k_f in range(4):
                kn_f = (k_f + 1) % 4
                fs = bm.faces.new((vb[k_f], vb[kn_f], vt[kn_f], vt[k_f]))
                fs.material_index = 0
        except ValueError:
            pass
        # Authentic 2-piece stamped brass prong clasp (grommet eyelet ring + twin folded brass tabs on flap tip).
        kit.C(bm, (0.0, eh + 0.0007, 0.056), (0.0, eh + 0.0014, 0.056), 0.0085, 2, segs=16)
        kit.B(bm, -0.0032, 0.0032, eh + 0.0012, eh + 0.0020, 0.044, 0.068, 2, bevel=0.0003)

    ev = pc.bm_obj("plant_floor_envelope", env, [m["paper"], m["envelope"], m["brass"]], parent=root, smooth_angle=30)
    kit.tint_mats(ev, [pc.hexc("#c8ad7f"), (1.0, 1.0, 1.0), (1.0, 1.0, 1.0)])
    ev.location = gw.g2b(dx - 0.22, DESK_Y + 0.001, dz + 0.1)
    bpy.context.view_layer.update()
    ev.rotation_euler = (0.0, 0.0, math.radians(-90.0))
    pc.marker("plant_floor_badge_drop", (dx - 0.2, DESK_Y + 0.001, dz - 0.15), 90.0, parent=root)

    # 4-drawer steel vertical filing cabinet in the northeast corner, drawers facing south (+z) into the room.
    # Materials: 0 steel enamel body/drawer fronts, 1 brushed chrome/brass pulls & label frames,
    # 2 dark recessed drawer-gap cavity & thumb latches, 3 white index card inserts.
    def cabinet(bm):
        cx0, cx1 = 25.30, 25.86
        cz0, cz1 = z1 + 0.03, z1 + 0.72
        cxc = (cx0 + cx1) * 0.5
        # Main cabinet body recessed 2.2 cm behind the front plane + outer perimeter steel bezel frame.
        kit.B(bm, cx0, cx1, 0.0, 1.34, cz0, cz1 - 0.022, 0, bevel=0.005)
        kit.B(bm, cx0 + 0.018, cx1 - 0.018, 0.045, 1.315, cz1 - 0.024, cz1 - 0.012, 2)       # dark shadow cavity
        kit.B(bm, cx0, cx0 + 0.022, 0.0, 1.34, cz1 - 0.022, cz1, 0)                            # left stile
        kit.B(bm, cx1 - 0.022, cx1, 0.0, 1.34, cz1 - 0.022, cz1, 0)                            # right stile
        kit.B(bm, cx0, cx1, 1.312, 1.34, cz1 - 0.022, cz1, 0)                                  # top header
        kit.B(bm, cx0, cx1, 0.0, 0.055, cz1 - 0.022, cz1, 0)                                   # bottom kick
        # Four recessed-gap steel drawers with brushed chrome D-pulls and brass/chrome label frames.
        for k in range(4):
            yb = 0.068 + k * 0.310
            yt = yb + 0.292
            kit.B(bm, cx0 + 0.028, cx1 - 0.028, yb, yt, cz1 - 0.012, cz1 + 0.010, 0, bevel=0.004)
            # Brushed metallic D-pull handle + two standoffs + dark thumb-release latch.
            hy = yb + 0.145
            for s in (-1, 1):
                kit.B(bm, cxc + s * 0.056 - 0.008, cxc + s * 0.056 + 0.008, hy - 0.010, hy + 0.010, cz1 + 0.010, cz1 + 0.036, 1)
            kit.B(bm, cxc - 0.068, cxc + 0.068, hy - 0.011, hy + 0.011, cz1 + 0.032, cz1 + 0.046, 1, bevel=0.002)
            kit.B(bm, cxc + 0.072, cxc + 0.092, hy - 0.010, hy + 0.010, cz1 + 0.010, cz1 + 0.024, 2)
            # Metallic label holder frame above the pull with a recessed white index label card.
            ly0, ly1 = yb + 0.205, yb + 0.258
            lx0, lx1 = cxc - 0.062, cxc + 0.062
            kit.B(bm, lx0, lx1, ly0, ly1, cz1 + 0.010, cz1 + 0.016, 1)
            kit.B(bm, lx0 + 0.009, lx1 - 0.009, ly0 + 0.008, ly1 - 0.008, cz1 + 0.016, cz1 + 0.0185, 3)
            # Frame rails wrapping the card edges so the metallic bezel reads crisply.
            kit.B(bm, lx0, lx1, ly0, ly0 + 0.008, cz1 + 0.015, cz1 + 0.021, 1)
            kit.B(bm, lx0, lx1, ly1 - 0.008, ly1, cz1 + 0.015, cz1 + 0.021, 1)
            kit.B(bm, lx0, lx0 + 0.009, ly0, ly1, cz1 + 0.015, cz1 + 0.021, 1)
            kit.B(bm, lx1 - 0.009, lx1, ly0, ly1, cz1 + 0.015, cz1 + 0.021, 1)
        # Round chrome plunger lock in the top-right header.
        kit.C(bm, (cx1 - 0.048, 1.326, cz1), (cx1 - 0.048, 1.326, cz1 + 0.014), 0.012, 1, segs=12)

        # Second 2-drawer steel filing cabinet against the bare south wall (z0 = -16.4) beside Dale, drawers facing north (-z).
        sx0, sx1 = 23.94, 24.46
        sz0, sz1 = z0 - 0.56, z0 - 0.03
        sxc = (sx0 + sx1) * 0.5
        kit.B(bm, sx0, sx1, 0.0, 0.74, sz0 + 0.022, sz1, 0, bevel=0.005)
        kit.B(bm, sx0 + 0.018, sx1 - 0.018, 0.042, 0.715, sz0 + 0.012, sz0 + 0.024, 2)
        kit.B(bm, sx0, sx0 + 0.022, 0.0, 0.74, sz0, sz0 + 0.022, 0)
        kit.B(bm, sx1 - 0.022, sx1, 0.0, 0.74, sz0, sz0 + 0.022, 0)
        kit.B(bm, sx0, sx1, 0.712, 0.74, sz0, sz0 + 0.022, 0)
        kit.B(bm, sx0, sx1, 0.0, 0.052, sz0, sz0 + 0.022, 0)
        for k in range(2):
            yb = 0.064 + k * 0.318
            yt = yb + 0.298
            kit.B(bm, sx0 + 0.028, sx1 - 0.028, yb, yt, sz0 - 0.010, sz0 + 0.012, 0, bevel=0.004)
            hy = yb + 0.148
            for s in (-1, 1):
                kit.B(bm, sxc + s * 0.052 - 0.008, sxc + s * 0.052 + 0.008, hy - 0.010, hy + 0.010, sz0 - 0.034, sz0 - 0.010, 1)
            kit.B(bm, sxc - 0.064, sxc + 0.064, hy - 0.011, hy + 0.011, sz0 - 0.044, sz0 - 0.030, 1, bevel=0.002)
            ly0, ly1 = yb + 0.208, yb + 0.260
            lx0, lx1 = sxc - 0.058, sxc + 0.058
            kit.B(bm, lx0, lx1, ly0, ly1, sz0 - 0.016, sz0 - 0.010, 1)
            kit.B(bm, lx0 + 0.009, lx1 - 0.009, ly0 + 0.008, ly1 - 0.008, sz0 - 0.0185, sz0 - 0.016, 3)
        kit.C(bm, (sx0 + 0.046, 0.726, sz0), (sx0 + 0.046, 0.726, sz0 - 0.014), 0.011, 1, segs=12)
        # Stacked HR archive banker's box resting neatly on top of the 2-drawer cabinet with crisp 'FY95 PERSONNEL' label.
        kit.B(bm, sx0 + 0.05, sx0 + 0.38, 0.74, 0.96, sz0 + 0.08, sz1 - 0.06, 3, bevel=0.004)
        kit.B(bm, sx0 + 0.04, sx0 + 0.39, 0.94, 0.985, sz0 + 0.07, sz1 - 0.05, 3, bevel=0.003)
        # Recessed dark finger hand-hold cutout + crisp UV-mapped 'FY95 PERSONNEL' front archival label facing -z (toward Roger!).
        kit.B(bm, sx0 + 0.175, sx0 + 0.255, 0.900, 0.922, sz0 + 0.076, sz0 + 0.081, 2, bevel=0.002)
        _uv_quad(bm, (sx0 + 0.335, 0.790, sz0 + 0.077), (sx0 + 0.095, 0.790, sz0 + 0.077),
                 (sx0 + 0.095, 0.892, sz0 + 0.077), (sx0 + 0.335, 0.892, sz0 + 0.077), 4)

    fc = pc.bm_obj("plant_floor_office_file_cabinet", cabinet, [m["paint"], m["steel"], m["plastic"], m["paper"], m["banker_label"]], parent=root, smooth_angle=None)
    kit.tint_mats(fc, [pc.hexc("#7b8278"), (0.82, 0.80, 0.72), (0.04, 0.04, 0.045), pc.hexc("#dfd9c8"), (1.0, 1.0, 1.0)],
                  grime=lambda q: 0.86 + 0.14 * np.clip(q[:, 1] / 1.3, 0.0, 1.0))

    # Corkboard of postings behind the supervisor (east wall): wood frame, 6 printed notices, 3D colored pushpins.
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

    # 6 notice specs: (zc, yc, width_z, height_y, tile_col, tile_row, angle_rad, pin_color_idx)
    notice_specs = [
        (-17.42, 1.66, 0.23, 0.29, 0, 0, -0.03, 0),   # OVERTIME SIGN-UP (top right)
        (-17.76, 1.56, 0.24, 0.30, 1, 0, 0.04, 1),    # LINE 4 SCHEDULE (center)
        (-18.14, 1.68, 0.24, 0.21, 2, 0, -0.02, 0),   # FIRST AID & SAFETY (top left)
        (-18.18, 1.39, 0.20, 0.24, 0, 1, 0.05, 2),    # HR PLANT NOTICE (bottom left)
        (-17.46, 1.36, 0.21, 0.18, 1, 1, -0.04, 3),   # SHIFT CONTACTS (bottom right)
        (-17.85, 1.31, 0.20, 0.16, 2, 1, 0.02, 1),    # DIE 31-407 LOG (bottom mid)
    ]

    def notices(bm):
        uv = bm.loops.layers.uv.verify()
        xn = x1 - 0.024
        for (zc, yc, w_, h, tc, tr, ang, _pcol) in notice_specs:
            ca, sa = math.cos(ang), math.sin(ang)

            def pt(du, dv, xx=xn):
                return (xx, yc + du * sa + dv * ca, zc + du * ca - dv * sa)

            # Subtle dark paper-shadow backing 1.5 mm behind the sheet, then UV-mapped printed front face.
            a, b, c, d = pt(-w_ * 0.5, -h * 0.5), pt(w_ * 0.5, -h * 0.5), pt(w_ * 0.5, h * 0.5), pt(-w_ * 0.5, h * 0.5)
            f = pc.bm_quad(bm, a, b, c, d, mat=0)
            u0 = tc / 3.0 + 0.005
            u1 = (tc + 1) / 3.0 - 0.005
            # Atlas row 0 is top (v in [0.5, 1.0]), row 1 is bottom (v in [0.0, 0.5]).
            v1 = 1.0 - tr * 0.5 - 0.005
            v0 = 0.5 - tr * 0.5 + 0.005
            for lp, (uu, vv) in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv].uv = (uu, vv)

    pc.bm_obj("plant_floor_office_notices", notices, [m["cork_notices"]], parent=root, smooth_angle=None)

    def pushpins(bm):
        for (zc, yc, w_, h, _tc, _tr, ang, pcol) in notice_specs:
            ca, sa = math.cos(ang), math.sin(ang)
            py = yc + (h * 0.5 - 0.018) * ca
            pz = zc - (h * 0.5 - 0.018) * sa
            # Steel pin shaft into cork + plastic pushpin collar + head cap.
            kit.C(bm, (x1 - 0.020, py, pz), (x1 - 0.028, py, pz), 0.0018, 4, segs=6)
            kit.C(bm, (x1 - 0.028, py, pz), (x1 - 0.036, py, pz), 0.0055, pcol, segs=10)
            kit.C(bm, (x1 - 0.036, py, pz), (x1 - 0.041, py, pz), 0.0075, pcol, segs=10)

    ppins = pc.bm_obj("plant_floor_office_pushpins", pushpins,
                      [m["abs_plastic"], m["abs_plastic"], m["abs_plastic"], m["abs_plastic"], m["steel"]],
                      parent=root, smooth_angle=30)
    kit.tint_mats(ppins, [pc.hexc("#c8261e"), pc.hexc("#e0b21a"), pc.hexc("#2658a8"), pc.hexc("#2a8a44"), (0.75, 0.76, 0.78)])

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
        # Matte structural steel fascia, underside, beams & columns (mat=0) + weathered diamond-plate steel top deck (mat=1).
        kit.B(bm, mx0, mx1, my - 0.05, my - 0.004, mz1, mz0, 0)
        # Diamond-plate steel deck surface tiled cleanly at ~1.25 m per plate across the full mezzanine top.
        _uv_quad(bm, (mx0, my + 0.001, mz0), (mx1, my + 0.001, mz0),
                 (mx1, my + 0.001, mz1), (mx0, my + 0.001, mz1),
                 1, 0.0, 0.0, (mx1 - mx0) / 1.25, (mz0 - mz1) / 1.25)
        for zz in (mz1 + 0.05, -18.4, mz0 - 0.05):
            kit.B(bm, mx0, mx1, my - 0.3, my - 0.05, zz - 0.05, zz + 0.05, 0)
        kit.B(bm, mx0, mx0 + 0.1, my - 0.3, my - 0.05, mz1, mz0, 0)
        kit.B(bm, mx0 + 0.02, mx0 + 0.15, 0.0, my - 0.3, mz1 + 0.02, mz1 + 0.15, 0)
        kit.B(bm, mx0 + 0.02, mx0 + 0.15, 0.0, my - 0.3, mz0 - 0.15, mz0 - 0.02, 0)
        kit.B(bm, mx0 - 0.1, mx0 + 0.25, 0.0, 0.01, mz1 - 0.08, mz1 + 0.25, 0)

    mz = pc.bm_obj("plant_floor_mezzanine", mezz, [m["mezz_steel"], m["mezz_deck"]], parent=root, smooth_angle=None)
    kit.tint_mats(mz, [(0.92, 0.94, 0.96), (1.0, 1.0, 1.0)])

    # Caged industrial cast-aluminum vapor-tight bulkhead ceiling light fixture mounted under the mezzanine overhang
    # over the maintenance bay & office doorway approach (replaces bare circular ceiling light bloom in 17b!).
    # Materials: 0 cast aluminum housing/junction box, 1 frosted warm-white glass globe (emissive), 2 galvanized wire cage & conduit.
    def mezz_bulkhead(bm):
        bx_l, by_l, bz_l = 21.15, my - 0.05, -19.65
        # Circular cast-aluminum wall/ceiling mounting flange + 4 bolted mounting lugs + junction collar.
        kit.C(bm, (bx_l, by_l, bz_l), (bx_l, by_l - 0.036, bz_l), 0.135, 0, segs=20)
        kit.C(bm, (bx_l, by_l - 0.036, bz_l), (bx_l, by_l - 0.068, bz_l), 0.105, 0, segs=18)
        for ang_l in (0.0, 90.0, 180.0, 270.0):
            al = math.radians(ang_l)
            kit.C(bm, (bx_l + math.cos(al) * 0.142, by_l, bz_l + math.sin(al) * 0.142),
                  (bx_l + math.cos(al) * 0.142, by_l - 0.028, bz_l + math.sin(al) * 0.142), 0.016, 0, segs=8)
        # Fluted frosted warm-white industrial jelly-jar glass globe.
        gw.bm_lathe(bm, (bx_l, by_l - 0.066, bz_l), (0, -1, 0), [
            (0.078, 0.0), (0.084, 0.020), (0.086, 0.095), (0.074, 0.132), (0.044, 0.152), (0.0, 0.158)
        ], mat=1, segs=18)
        # Protective galvanized steel wire guard cage: 6 curved ribs + equatorial ring + bottom guard ring.
        for k_w in range(6):
            ang_w = k_w * math.pi / 3.0
            ca, sa = math.cos(ang_w), math.sin(ang_w)
            rib_pts = [
                (bx_l + ca * 0.102, by_l - 0.056, bz_l + sa * 0.102),
                (bx_l + ca * 0.102, by_l - 0.165, bz_l + sa * 0.102),
                (bx_l + ca * 0.084, by_l - 0.210, bz_l + sa * 0.084),
                (bx_l + ca * 0.042, by_l - 0.232, bz_l + sa * 0.042),
            ]
            gw.bm_tube(bm, rib_pts, 0.0045, mat=2, segs=6)
        for (ry_g, rr_g) in ((by_l - 0.135, 0.103), (by_l - 0.195, 0.092), (by_l - 0.232, 0.042)):
            ring_pts = [(bx_l + math.cos(a) * rr_g, ry_g, bz_l + math.sin(a) * rr_g) for a in np.linspace(0.0, 2.0 * math.pi, 19)]
            gw.bm_tube(bm, ring_pts, 0.0045, mat=2, segs=6)
        # Galvanized 1/2" EMT conduit running east along the mezzanine underside into the office wall (x = 22.0) + saddle strap.
        kit.C(bm, (bx_l + 0.115, by_l - 0.022, bz_l), (OFFICE[0] + 0.02, by_l - 0.022, bz_l), 0.011, 2, segs=10)
        kit.B(bm, bx_l + 0.44, bx_l + 0.48, by_l - 0.036, by_l, bz_l - 0.026, bz_l + 0.026, 2)

    mbl = pc.bm_obj("plant_floor_mezz_bulkhead_lamp", mezz_bulkhead,
                    [m["paint"], m["bulkhead_glow"], m["precision_steel"]], parent=root, smooth_angle=35)
    kit.tint_mats(mbl, [(0.38, 0.40, 0.42), (1.0, 1.0, 1.0), (0.74, 0.76, 0.78)])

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
        # Mezzanine stairs along the office's north exterior face (z_wall = z1 - 0.15):
        # dual structural C-channel steel stringers, anchored floor footplates, seated treads, and matching left + right handrails.
        z_r = z1 - 0.15 - 0.045            # wall-side stringer centerline (clear of the CMU wall)
        z_l = z_r - sw                     # outer stringer centerline
        dx_s = sx1 - sx0
        len_s = math.hypot(dx_s, my)
        pitch = math.atan2(my, dx_s)
        rot_s = Euler((0.0, -pitch, 0.0)).to_matrix()
        nx_s, ny_s = -my / len_s, dx_s / len_s
        cx_s, cy_s = (sx0 + sx1) * 0.5, my * 0.5 - 0.03
        for zs_ in (z_r, z_l):
            # C-channel stringer: main 22 cm web + top and bottom 6.8 cm flanges + bolted floor footplate.
            gw.bm_box(bm, (cx_s, cy_s, zs_), (len_s, 0.22, 0.022), rot=rot_s, uv_scale=1.0)
            for s_fl in (-1, 1):
                gw.bm_box(bm, (cx_s + s_fl * 0.10 * nx_s, cy_s + s_fl * 0.10 * ny_s, zs_),
                          (len_s, 0.022, 0.068), rot=rot_s, uv_scale=1.0)
            box(bm, sx0 - 0.14, sx0 + 0.18, 0.0, 0.024, zs_ - 0.065, zs_ + 0.065)
            # Matching top handrail, mid-rail, and 4 stanchion posts welded into each stringer.
            gw.bm_cyl(bm, (sx0, 0.94, zs_), (sx1, my + 0.94, zs_), 0.022, segs=8)
            gw.bm_cyl(bm, (sx0, 0.48, zs_), (sx1, my + 0.48, zs_), 0.016, segs=8)
            gw.bm_cyl(bm, (sx1, my + 0.94, zs_), (sx1 + 0.12, my + 0.94, zs_), 0.022, segs=8)
            gw.bm_cyl(bm, (sx1, my + 0.48, zs_), (sx1 + 0.12, my + 0.48, zs_), 0.016, segs=8)
            for frac in (0.02, 0.35, 0.68, 0.99):
                xk = sx0 + dx_s * frac
                yk = my * frac
                gw.bm_cyl(bm, (xk, yk, zs_), (xk, yk + 0.94, zs_), 0.020, segs=8)
        # Sturdy industrial treads spanning cleanly between the inner faces of the dual C-channel stringers.
        n = 13
        for k in range(1, n):
            xk = sx0 + dx_s * k / n
            yk = my * k / n
            box(bm, xk - 0.125, xk + 0.125, yk - 0.036, yk, z_l + 0.012, z_r - 0.012)
            # Front tread nosing lip + side support angles bolted to the stringer webs.
            box(bm, xk - 0.135, xk - 0.118, yk - 0.048, yk, z_l + 0.012, z_r - 0.012)
            for zs_ in (z_l + 0.018, z_r - 0.018):
                box(bm, xk - 0.12, xk + 0.12, yk - 0.068, yk - 0.036, zs_ - 0.010, zs_ + 0.010)

    rl = pc.bm_obj("plant_floor_mezzanine_rails", rails, [m["guardy"]], parent=root, smooth_angle=40)
    pc.tint(rl, (1, 1, 1))

    # Dressed mezzanine storage along the back half (z = -17.6..-16.5, front walkway completely clear!):
    # 3 wooden slatted pallets supporting taped & shipping-labeled corrugated cartons, plus a compact steel parts shelf rack.
    # Materials: 0 weathered pallet wood, 1 warm kraft cardboard cartons, 2 tan packing tape strips,
    # 3 crisp shipping/inventory labels (m["rack_labels"]).
    def stored(bm):
        pallet_xs = (mx0 + 0.85, mx0 + 2.35, mx0 + 3.85)
        pz_c = mz0 - 0.68
        for pi, px_p in enumerate(pallet_xs):
            # Wooden slatted 4-way pallet (1.20 x 0.14 x 1.02 m): 3 bottom stringer runners + 6 top deck slats.
            for sx_r in (-0.54, 0.0, 0.54):
                kit.B(bm, px_p + sx_r - 0.045, px_p + sx_r + 0.045, my, my + 0.105, pz_c - 0.50, pz_c + 0.50, 0)
            for si in range(6):
                sz_s = pz_c - 0.44 + si * 0.176
                kit.B(bm, px_p - 0.60, px_p + 0.60, my + 0.105, my + 0.138, sz_s - 0.064, sz_s + 0.064, 0)
            # 2-tier taped & shipping-labeled corrugated cartons stacked cleanly on each pallet.
            y_base = my + 0.138
            stacks = (
                ((-0.28, -0.02, 0.52, 0.46, 0.44), (0.28, 0.04, 0.50, 0.52, 0.46), (-0.18, 0.04, 0.44, 0.36, 0.38)),
                ((-0.26, 0.02, 0.50, 0.56, 0.48), (0.27, -0.04, 0.52, 0.42, 0.44), (0.18, 0.00, 0.42, 0.34, 0.36)),
                ((-0.28, -0.03, 0.54, 0.48, 0.46), (0.27, 0.03, 0.48, 0.62, 0.46), (-0.20, 0.02, 0.40, 0.32, 0.38)),
            )[pi]
            # Bottom pair of cartons + 1 top carton on the stack.
            tops = []
            for bi, (ox, oz, bw, bh, bd) in enumerate(stacks):
                yb = y_base if bi < 2 else (y_base + tops[0 if pi != 1 else 1])
                cx_b, cz_b = px_p + ox, pz_c + oz
                kit.B(bm, cx_b - bw * 0.5, cx_b + bw * 0.5, yb, yb + bh, cz_b - bd * 0.5, cz_b + bd * 0.5, 1, bevel=0.006)
                # Kraft packing tape across top center seam + down front/back flaps.
                kit.B(bm, cx_b - bw * 0.5 - 0.002, cx_b + bw * 0.5 + 0.002, yb + bh - 0.002, yb + bh + 0.003,
                      cz_b - 0.028, cz_b + 0.028, 2)
                kit.B(bm, cx_b - 0.028, cx_b + 0.028, yb + bh - 0.08, yb + bh + 0.003,
                      cz_b - bd * 0.5 - 0.002, cz_b - bd * 0.5 + 0.002, 2)
                # Crisp white shipping/part-lot label slapped onto the front (-z) carton face.
                lbl_idx = (pi * 3 + bi) % 4
                lu0, lv0 = (lbl_idx % 2) * 0.5, (lbl_idx // 2) * 0.5
                lw_q, lh_q = min(bw * 0.52, 0.24), min(bh * 0.44, 0.18)
                zf_q = cz_b - bd * 0.5 - 0.0035
                yc_q = yb + bh * 0.56
                _uv_quad(bm, (cx_b + lw_q * 0.5, yc_q - lh_q * 0.5, zf_q),
                         (cx_b - lw_q * 0.5, yc_q - lh_q * 0.5, zf_q),
                         (cx_b - lw_q * 0.5, yc_q + lh_q * 0.5, zf_q),
                         (cx_b + lw_q * 0.5, yc_q + lh_q * 0.5, zf_q),
                         3, lu0, lv0, lu0 + 0.5, lv0 + 0.5)
                if bi < 2:
                    tops.append(bh)

    sb = pc.bm_obj("plant_floor_mezzanine_boxes", stored, [m["oak_wood"], m["plastic"], m["paper"], m["rack_labels"]],
                   parent=root, smooth_angle=None)
    kit.tint_mats(sb, [pc.hexc("#8f6d47"), pc.hexc("#9b774e"), pc.hexc("#c8ab7c"), (1.0, 1.0, 1.0)],
                  grime=lambda q: 0.86 + 0.14 * np.sin(q[:, 0] * 5.2 + q[:, 1] * 2.1))

    # Compact 3-tier industrial steel parts shelf rack on the east-back mezzanine deck (x = 23.95..25.60, z = -17.12..-16.52,
    # keeping front walkway & stair landing completely clear!).
    # Materials: 0 industrial steel uprights/shelves, 1 blue Akro parts bins, 2 red Akro parts bins, 3 galvanized filter cans, 4 kraft spare boxes.
    def mezz_rack(bm):
        rx0, rx1, rz0, rz1 = 23.95, 25.60, mz0 - 0.62, mz0 - 0.08
        for sx_r in (rx0, rx1):
            for sz_r in (rz0, rz1):
                kit.B(bm, sx_r - 0.022, sx_r + 0.022, my, my + 1.62, sz_r - 0.022, sz_r + 0.022, 0)
        for sy_r in (my + 0.16, my + 0.64, my + 1.12, my + 1.58):
            kit.B(bm, rx0, rx1, sy_r - 0.026, sy_r, rz0, rz1, 0)
        # Shelf 1 (y = my + 0.16): 4 blue & red Akro-style open-front industrial parts bins.
        for bi in range(4):
            bx_r = rx0 + 0.22 + bi * 0.39
            bmat = 1 if bi % 2 == 0 else 2
            kit.B(bm, bx_r - 0.14, bx_r + 0.14, my + 0.16, my + 0.36, rz0 + 0.06, rz1 - 0.06, bmat, bevel=0.005)
        # Shelf 2 (y = my + 0.64): 3 spare hydraulic filter canisters + 2 taped spare belt cartons.
        for ci in range(3):
            cx_f = rx0 + 0.20 + ci * 0.20
            kit.C(bm, (cx_f, my + 0.64, (rz0 + rz1) * 0.5), (cx_f, my + 0.90, (rz0 + rz1) * 0.5), 0.068, 3, segs=12)
        kit.B(bm, rx0 + 0.84, rx0 + 1.22, my + 0.64, my + 0.94, rz0 + 0.06, rz1 - 0.06, 4, bevel=0.005)
        kit.B(bm, rx0 + 1.26, rx0 + 1.56, my + 0.64, my + 0.88, rz0 + 0.08, rz1 - 0.06, 1, bevel=0.005)
        # Shelf 3 (y = my + 1.12): 3 medium blue/kraft inventory cartons.
        kit.B(bm, rx0 + 0.10, rx0 + 0.58, my + 1.12, my + 1.44, rz0 + 0.06, rz1 - 0.06, 4, bevel=0.005)
        kit.B(bm, rx0 + 0.64, rx0 + 1.06, my + 1.12, my + 1.38, rz0 + 0.08, rz1 - 0.06, 2, bevel=0.005)
        kit.B(bm, rx0 + 1.12, rx0 + 1.54, my + 1.12, my + 1.42, rz0 + 0.06, rz1 - 0.06, 4, bevel=0.005)

    mrk = pc.bm_obj("plant_floor_mezzanine_rack", mezz_rack,
                    [m["steel"], m["plastic"], m["plastic"], m["precision_steel"], m["plastic"]],
                    parent=root, smooth_angle=30)
    kit.tint_mats(mrk, [(0.34, 0.37, 0.40), pc.hexc("#1f4d82"), pc.hexc("#a8261e"), (0.76, 0.78, 0.80), pc.hexc("#9b774e")])

    # Bold wall-mounted LINE 4 OUTPUT / DAYS WITHOUT LTA industrial digital production scoreboard above the mezzanine.
    def mezz_scoreboard(bm):
        sbx, sby, sbz = 21.8, 5.85, BZ0 - 0.08
        sw_b, sh_b = 3.80, 1.44
        # Heavy dark charcoal steel cabinet enclosure + bolted upper/lower wall mounting brackets.
        kit.B(bm, sbx - sw_b * 0.5 - 0.06, sbx + sw_b * 0.5 + 0.06, sby - sh_b * 0.5 - 0.06, sby + sh_b * 0.5 + 0.06,
              sbz - 0.08, BZ0, 0, bevel=0.012)
        for bx_m in (sbx - 1.55, sbx + 1.55):
            kit.B(bm, bx_m - 0.06, bx_m + 0.06, sby + sh_b * 0.5 + 0.06, sby + sh_b * 0.5 + 0.18, sbz - 0.03, BZ0, 1)
            kit.B(bm, bx_m - 0.06, bx_m + 0.06, sby - sh_b * 0.5 - 0.18, sby - sh_b * 0.5 - 0.06, sbz - 0.03, BZ0, 1)
        # Glowing front LED scoreboard display face facing -z cleanly into the stamping bay.
        _uv_quad(bm,
                 (sbx + sw_b * 0.5, sby - sh_b * 0.5, sbz - 0.084),
                 (sbx - sw_b * 0.5, sby - sh_b * 0.5, sbz - 0.084),
                 (sbx - sw_b * 0.5, sby + sh_b * 0.5, sbz - 0.084),
                 (sbx + sw_b * 0.5, sby + sh_b * 0.5, sbz - 0.084),
                 2, 0.0, 0.0, 1.0, 1.0)

    msb = pc.bm_obj("plant_floor_mezzanine_scoreboard", mezz_scoreboard, [m["paint"], m["steel"], m["scoreboard"]],
                    parent=root, smooth_angle=None)
    kit.tint_mats(msb, [(0.08, 0.09, 0.10), (0.38, 0.40, 0.42), (1.0, 1.0, 1.0)])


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

    hw = pc.bm_obj("plant_floor_press_hardware", hardware, [m["paint"]], parent=root, smooth_angle=30)
    v = pc.world_verts(hw)
    gray, blue = np.array(pc.hexc("#6d7275")), np.array(C["press"])
    pc.tint(hw, np.where(((v[:, 1] > 6.9) | (v[:, 1] < 0.06))[:, None], gray[None, :], blue[None, :]))

    # Authentic 1995 OSHA 1910.217 anti-tie-down two-hand press control pedestals (Presses 1-4):
    # chamfered industrial gray/blue steel enclosure, safety-yellow palm-button shroud rings, yellow E-stop collar,
    # crisp RUN / E-STOP legend plates, mode selector, amber pilot lamp, and bolted steel floor flange.
    ped = pc.bm_obj("plant_floor_press_pedestals", lambda bm: [kit.press_osha_pedestal(bm, px, z) for px in PRESS_X],
                    [m["paint"], m["guardy"], m["plastic"], m["precision_steel"], m["pedestal_plate"], m["amber"]],
                    parent=root, smooth_angle=35)
    kit.tint_mats(ped, [pc.hexc("#46596b"), (1.0, 1.0, 1.0), (0.075, 0.080, 0.088), (0.76, 0.78, 0.80), (1.0, 1.0, 1.0), (1.0, 1.0, 1.0)],
                  grime=lambda q: pc.ground_dirt(q, height=0.45, strength=0.22))

    cab = pc.bm_obj("plant_floor_press_cabinets", lambda bm: [kit.press_cabinet(bm, px, z) for px in PRESS_X],
                    [m["paint"], m["precision_steel"], m["plastic"], m["paint"], m["paint"], m["nema_placard"], m["led_green"], m["amber"]],
                    parent=root, smooth_angle=30)
    kit.tint_mats(cab, [pc.hexc("#8a8f8a"), (0.76, 0.78, 0.80), (0.06, 0.065, 0.07), pc.hexc("#c8271e"), pc.hexc("#e2b51c"),
                        (1.0, 1.0, 1.0), (1.0, 1.0, 1.0), (1.0, 1.0, 1.0)],
                  grime=lambda q: pc.ground_dirt(q, height=0.55, strength=0.25))

    # Sculpted domed green dual-hand palm buttons recessed safely inside the yellow OSHA shroud rings.
    def palms(bm):
        for px in PRESS_X:
            for dx in (-0.77, -0.33):
                gw.bm_lathe(bm, (px + dx, 1.132, z + 2.045), (0, 1, 0), [
                    (0.038, 0.0), (0.041, 0.020), (0.037, 0.032), (0.024, 0.038), (0.0, 0.041)
                ], segs=18)

    bt = pc.bm_obj("plant_floor_press_buttons", palms, [m["plastic"]], parent=root, smooth_angle=40)
    pc.tint(bt, pc.hexc("#247a34"))

    # Sculpted crimson-red mushroom-head E-stop actuator rising cleanly out of the yellow safety collar & chrome nut.
    def estops(bm):
        for px in PRESS_X:
            gw.bm_lathe(bm, (px - 0.55, 1.136, z + 2.095), (0, 1, 0), [
                (0.012, 0.0), (0.012, 0.018), (0.029, 0.022), (0.031, 0.034), (0.024, 0.042), (0.0, 0.045)
            ], segs=18)

    es = pc.bm_obj("plant_floor_press_estops", estops, [m["plastic"]], parent=root, smooth_angle=40)
    pc.tint(es, pc.hexc("#b81e18"))

    # Danger signs on the uprights, hearing protection on the columns facing the line.
    for k, px in enumerate(PRESS_X):
        pe.sign_plate(m, f"plant_floor_press_{k + 1}_danger", (px + 1.28, 3.0, z + 1.16), (0.0, 1.0), 0.42, 0.3, pe.C["white"],
                      ["DANGER", "KEEP HANDS", "OUT OF DIE"], pe.C["red"], root, sizes=[0.06, 0.035, 0.035])
    for x in (-13.0, 0.0, 13.0):
        pe.sign_plate(m, f"plant_floor_hearing_{int(x + 13)}", (x, 2.2, -26.0 - 0.19), (0.0, -1.0), 0.45, 0.35, pe.C["blue"],
                      ["HEARING", "PROTECTION", "REQUIRED"], pe.C["white"], root, sizes=[0.055, 0.05, 0.05])

    # Finished brackets: two full corrugated open-top steel tubs waiting beside the station, and scrap offal.
    def tubs(bm):
        for tz in (z + 2.7, z + 3.9):
            kit.corrugated_tub(bm, 21.7, tz, w=0.90, d=1.20, h=0.82, y_floor=0.14, wall_mat=0, foot_mat=1)

    tb = pc.bm_obj("plant_floor_full_tubs", tubs, [m["paint"], m["steel"]], parent=root, smooth_angle=None)
    kit.tint_mats(tb, [pc.hexc("#5a6670"), (0.30, 0.32, 0.34)], grime=lambda q: 0.78 + 0.22 * np.clip(q[:, 1] / 0.8, 0, 1))

    def parts(bm):
        for tz in (z + 2.7, z + 3.9):
            # Lower nested bed + dense heap of stamped steel brackets up to the open tub rim.
            kit.B(bm, 21.7 - 0.39, 21.7 + 0.39, 0.18, 0.56, tz - 0.54, tz + 0.54, 0)
            for j in range(95):
                ox = float(rng.uniform(-0.34, 0.34))
                oz = float(rng.uniform(-0.48, 0.48))
                mound = max(0.0, 1.0 - (ox / 0.42) ** 2 - (oz / 0.56) ** 2) * 0.12
                h = 0.56 + 0.20 * (j / 95.0) + mound + float(rng.normal(0, 0.018))
                bracket(bm, (21.7 + ox, min(h, 0.84), tz + oz),
                        (float(rng.uniform(-0.55, 0.55)), float(rng.uniform(-0.55, 0.55)), float(rng.uniform(0.0, 6.28))))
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

    pt = pc.bm_obj("plant_floor_finished_parts", parts, [m["stamped_steel"]], parent=root, smooth_angle=None)
    pc.tint(pt, (0.85, 0.87, 0.90), grime=lambda q: 0.48 + 0.52 * np.clip((q[:, 1] - 0.35) / 0.50, 0.0, 1.0))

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

    # Stacked empty pallets west of the line, detailed north die-prep workbench, and detailed safety-orange manual pallet jack.
    def bay(bm):
        # Realistic stacked wooden pallets (6 high) against west aisle (-24.5..-23.3, -30.0..-29.0).
        for k in range(6):
            yb = k * 0.14
            for dz in (-0.42, 0.0, 0.42):
                kit.B(bm, -24.5, -23.3, yb, yb + 0.10, -29.5 + dz - 0.045, -29.5 + dz + 0.045, 0)
            for j in range(6):
                zb = -29.95 + j * 0.18
                kit.B(bm, -24.5, -23.3, yb + 0.10, yb + 0.125, zb - 0.055, zb + 0.055, 0)
        # Heavy steel die-prep toolmaker's workbench against north wall (x = 5.4..8.4, z = BZ1+0.15..BZ1+1.05).
        wx0, wx1, wz0, wz1 = 5.4, 8.4, BZ1 + 0.16, BZ1 + 1.04
        for sx in (wx0 + 0.06, (wx0 + wx1) * 0.5, wx1 - 0.06):
            for sz in (wz0 + 0.06, wz1 - 0.06):
                kit.B(bm, sx - 0.035, sx + 0.035, 0.0, 0.88, sz - 0.035, sz + 0.035, 2)
        kit.B(bm, wx0 + 0.04, wx1 - 0.04, 0.22, 0.26, wz0 + 0.04, wz1 - 0.04, 2)             # lower shelf
        kit.B(bm, wx0 - 0.03, wx1 + 0.03, 0.88, 0.94, wz0 - 0.02, wz1 + 0.04, 0, bevel=0.008) # butcher-block top
        # Under-bench red tool drawer bank on left side.
        kit.B(bm, wx0 + 0.12, wx0 + 0.92, 0.26, 0.87, wz0 + 0.08, wz1 - 0.04, 1)
        for dr in range(4):
            dy_ = 0.30 + dr * 0.14
            kit.B(bm, wx0 + 0.16, wx0 + 0.88, dy_, dy_ + 0.11, wz1 - 0.03, wz1 - 0.01, 1)
            kit.B(bm, wx0 + 0.38, wx0 + 0.66, dy_ + 0.05, dy_ + 0.075, wz1 - 0.01, wz1 + 0.02, 3)
        # Cast-iron bench vise on right front corner + steel pegboard backsplash + overhead shop light hood.
        kit.B(bm, 7.65, 7.95, 0.94, 1.09, wz1 - 0.22, wz1 + 0.02, 2, bevel=0.008)
        kit.B(bm, 7.68, 7.92, 1.04, 1.13, wz1 - 0.02, wz1 + 0.06, 3)
        kit.C(bm, (7.80, 1.02, wz1 + 0.06), (7.80, 1.02, wz1 + 0.14), 0.018, 3, segs=8)
        kit.C(bm, (7.64, 1.02, wz1 + 0.12), (7.96, 1.02, wz1 + 0.12), 0.009, 3, segs=8)
        kit.B(bm, wx0 + 0.05, wx1 - 0.05, 0.94, 1.88, wz0 - 0.02, wz0 + 0.02, 2)             # tool pegboard back
        for sx in (wx0 + 0.12, wx1 - 0.12):
            kit.B(bm, sx - 0.02, sx + 0.02, 0.94, 2.28, wz0, wz0 + 0.04, 2)
            kit.B(bm, sx - 0.02, sx + 0.02, 2.24, 2.28, wz0, wz0 + 0.62, 2)
        kit.B(bm, wx0 + 0.25, wx1 - 0.25, 2.18, 2.26, wz0 + 0.42, wz0 + 0.64, 3)             # shop lamp hood
        # Detailed manual hydraulic pallet jack parked behind QC bench (x ~ 15.0..16.70, z ~ -42.1),
        # matching the open-silhouette mechanical craft of Roger's 4500 LB yellow jack: slender tapered orange forks,
        # twin tandem load rollers, crisp thin vertical headboard with dark steel cap & rating plate, exposed cast-iron
        # hydraulic pump block + cylinder + chrome piston ram, exposed twin rubber steer wheels, twin yoke arms,
        # tubular safety-orange drawbar with chrome release rod, and ergonomic black D-loop pull handle with trigger.
        pj_x, pj_z = 16.25, -42.1
        for dz in (-0.21, 0.21):
            # Slender tapered safety-orange steel fork tines + beveled pallet-entry ramps.
            kit.B(bm, pj_x - 1.18, pj_x - 0.03, 0.032, 0.086, pj_z + dz - 0.078, pj_z + dz + 0.078, 1, bevel=0.006)
            kit.B(bm, pj_x - 1.25, pj_x - 1.17, 0.022, 0.062, pj_z + dz - 0.070, pj_z + dz + 0.070, 1, bevel=0.004)
            # Exposed twin tandem polyurethane load rollers + dark steel bogie yoke & axle pins under each fork tip.
            kit.B(bm, pj_x - 1.12, pj_x - 0.86, 0.026, 0.052, pj_z + dz - 0.054, pj_z + dz + 0.054, 2)
            for rx_off in (-1.07, -0.92):
                kit.C(bm, (pj_x + rx_off, 0.034, pj_z + dz - 0.044), (pj_x + rx_off, 0.034, pj_z + dz + 0.044), 0.034, 4, segs=14)
                kit.C(bm, (pj_x + rx_off, 0.034, pj_z + dz - 0.054), (pj_x + rx_off, 0.034, pj_z + dz + 0.054), 0.012, 3, segs=8)
            # Crisp thin triangular fork-heel steel gusset plates tying forks cleanly into the vertical headboard.
            kit.B(bm, pj_x - 0.14, pj_x - 0.02, 0.084, 0.24, pj_z + dz - 0.014, pj_z + dz + 0.014, 1, bevel=0.003)
        # Crisp thin vertical safety-orange steel headboard (0.052 m thick, not a bulky block!) + dark top cap & capacity placard.
        kit.B(bm, pj_x - 0.032, pj_x + 0.022, 0.055, 0.455, pj_z - 0.29, pj_z + 0.29, 1, bevel=0.006)
        kit.B(bm, pj_x - 0.036, pj_x + 0.026, 0.455, 0.502, pj_z - 0.295, pj_z + 0.295, 2, bevel=0.004)  # dark steel top rail
        kit.B(bm, pj_x - 0.038, pj_x - 0.031, 0.28, 0.40, pj_z - 0.16, pj_z + 0.16, 4)                 # front capacity placard
        kit.B(bm, pj_x + 0.021, pj_x + 0.027, 0.28, 0.40, pj_z - 0.14, pj_z + 0.14, 4)                 # rear capacity placard
        # Lower twin dark-steel bellcrank linkage struts tying headboard cleanly to the exposed hydraulic pump saddle.
        for dz in (-0.16, 0.16):
            kit.B(bm, pj_x + 0.015, pj_x + 0.12, 0.095, 0.165, pj_z + dz - 0.022, pj_z + dz + 0.022, 2)
        # Completely EXPOSED cast-iron dark-steel hydraulic pump block + stepped hydraulic cylinder + chrome piston ram!
        kit.B(bm, pj_x + 0.085, pj_x + 0.255, 0.115, 0.305, pj_z - 0.095, pj_z + 0.095, 2, bevel=0.008)
        kit.C(bm, (pj_x + 0.155, 0.24, pj_z), (pj_x + 0.155, 0.445, pj_z), 0.048, 5, segs=18)          # red hydraulic cylinder
        kit.C(bm, (pj_x + 0.155, 0.445, pj_z), (pj_x + 0.155, 0.565, pj_z), 0.023, 3, segs=14)         # chrome hydraulic piston ram
        kit.C(bm, (pj_x + 0.155, 0.545, pj_z), (pj_x + 0.155, 0.585, pj_z), 0.036, 2, segs=14)         # upper swivel thrust cap
        kit.B(bm, pj_x + 0.24, pj_x + 0.33, 0.125, 0.152, pj_z + 0.045, pj_z + 0.105, 3)               # chrome foot release pedal
        # Completely EXPOSED twin heavy black rubber steer wheels on steel axle seated flush on the concrete floor (y = 0.0).
        kit.C(bm, (pj_x + 0.175, 0.088, pj_z - 0.155), (pj_x + 0.175, 0.088, pj_z + 0.155), 0.018, 3, segs=12)
        for dz in (-0.112, 0.112):
            kit.C(bm, (pj_x + 0.175, 0.088, pj_z + dz - 0.028), (pj_x + 0.175, 0.088, pj_z + dz + 0.028), 0.088, 4, segs=20)
            kit.C(bm, (pj_x + 0.175, 0.088, pj_z + dz - 0.032), (pj_x + 0.175, 0.088, pj_z + dz + 0.032), 0.038, 3, segs=14)
        # Open A-frame twin lower yoke arms meeting the angled safety-orange tubular drawbar shaft + chrome release rod.
        hx0, hy0 = pj_x + 0.225, 0.31
        hx_mid, hy_mid = pj_x + 0.265, 0.50
        hx1, hy1 = pj_x + 0.385, 1.12
        kit.C(bm, (hx0, hy0, pj_z - 0.075), (hx0, hy0, pj_z + 0.075), 0.016, 3, segs=10)               # pivot pin
        for dz in (-0.062, 0.062):
            kit.C(bm, (hx0, hy0, pj_z + dz), (hx_mid, hy_mid, pj_z), 0.015, 2, segs=10)                # twin dark yoke arms
        kit.C(bm, (hx_mid, hy_mid, pj_z), (hx1, hy1, pj_z), 0.021, 1, segs=12)                         # safety-orange drawbar shaft
        kit.C(bm, (hx_mid - 0.024, hy_mid + 0.02, pj_z), (hx1 - 0.022, hy1 - 0.03, pj_z), 0.007, 3, segs=8)  # chrome control rod
        # Ergonomic black rubberized D-loop / triangular grip handle + crimson-red finger-squeeze release trigger inside loop.
        kit.C(bm, (hx1, hy1, pj_z - 0.04), (hx1 + 0.030, hy1 + 0.135, pj_z - 0.132), 0.015, 4, segs=10)
        kit.C(bm, (hx1, hy1, pj_z + 0.04), (hx1 + 0.030, hy1 + 0.135, pj_z + 0.132), 0.015, 4, segs=10)
        kit.C(bm, (hx1 + 0.030, hy1 + 0.135, pj_z - 0.132), (hx1 + 0.030, hy1 + 0.135, pj_z + 0.132), 0.018, 4, segs=12)
        kit.C(bm, (hx1 + 0.018, hy1 + 0.082, pj_z - 0.082), (hx1 + 0.018, hy1 + 0.082, pj_z + 0.082), 0.012, 5, segs=10)
        kit.B(bm, hx1 + 0.004, hx1 + 0.020, hy1 + 0.02, hy1 + 0.082, pj_z - 0.014, pj_z + 0.014, 5)

    by = pc.bm_obj("plant_floor_bay_gear", bay, [m["paint"], m["paint"], m["paint"], m["steel"], m["plastic"], m["paint"]], parent=root, smooth_angle=35)
    kit.tint_mats(by, [
        pc.hexc("#967449"),   # 0 pallet wood / butcher-block bench top
        pc.hexc("#e06818"),   # 1 safety orange pallet jack / drawer bank
        pc.hexc("#262b30"),   # 2 heavy bench steel, vise & cast-iron hydraulic pump block
        (0.76, 0.78, 0.80),   # 3 bright steel shafts, chrome hydraulic piston & wheel hubs
        (0.08, 0.08, 0.09),   # 4 dark rubber wheels, load rollers & ergonomic D-loop handle
        pc.hexc("#b8261c"),   # 5 red hydraulic cylinder barrel & squeeze release trigger
    ])

    # The office: October's wall calendar and clock on the north wall, printed paper stack and mug on the desk, clipboard.
    x0, x1, oz0, oz1 = OFFICE
    dx, dz = 24.4, -18.45

    def papers(bm):
        uv = bm.loops.layers.uv.verify()
        # Two slightly offset off-white under-sheets + top sheet with printed HR document texture (mat=1).
        for k in range(3):
            px_ = dx - 0.08 + k * 0.004
            py_ = DESK_Y + 0.002 + k * 0.002
            pz_ = dz + 0.24 - k * 0.01
            ang = 0.05 * k - 0.04
            gw.bm_box(bm, (px_, py_, pz_), (0.216, 0.002, 0.279), mat=0, rot=Euler((0, 0, ang)).to_matrix(), uv_scale=1.0)
            if k == 2:
                # UV-mapped printed top face slightly proud (+0.0014 m) of the top sheet, reading toward Roger.
                ca, sa = math.cos(ang), math.sin(ang)
                hl, hw = 0.108, 0.1395

                def dpt(lx, lz):
                    # Euler(0,0,ang) in Blender Z-up rotates glTF (lx, lz) by (ca*lx + sa*lz, -sa*lx + ca*lz).
                    return (px_ + ca * lx + sa * lz, py_ + 0.0014, pz_ - sa * lx + ca * lz)

                f = pc.bm_quad(bm, dpt(-hl, -hw), dpt(-hl, hw), dpt(hl, hw), dpt(hl, -hw), mat=1)
                for lp, (uu, vv) in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
                    lp[uv].uv = (uu, vv)
        kit.B(bm, x0 + 0.003, x0 + 0.006, 1.25, 1.55, oz0 - 0.22, oz0 - 0.45, 0)          # clipboard sheet

    pp = pc.bm_obj("plant_floor_office_papers", papers, [m["paper"], m["desk_doc"]], parent=root, smooth_angle=None)
    kit.tint_mats(pp, [pc.hexc("#d8d3c4"), (1.0, 1.0, 1.0)])

    # Full-resolution OCTOBER 1990s Michigan wall calendars on the north wall AND the south wall beside Dale.
    def calendar_mesh(bm):
        uv = bm.loops.layers.uv.verify()
        # North wall calendar (facing +z).
        kit.B(bm, 24.55, 24.95, 1.35, 1.90, oz1 + 0.003, oz1 + 0.006, 0)
        f = pc.bm_quad(bm, (24.55, 1.35, oz1 + 0.0075), (24.95, 1.35, oz1 + 0.0075),
                       (24.95, 1.90, oz1 + 0.0075), (24.55, 1.90, oz1 + 0.0075), mat=1)
        for lp, (uu, vv) in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            lp[uv].uv = (uu, vv)
        # South wall 1990s Michigan wall calendar above the 2-drawer filing cabinet (facing -z into the office).
        kit.B(bm, 24.16, 24.60, 1.36, 1.96, oz0 - 0.006, oz0 - 0.003, 0)
        fs = pc.bm_quad(bm, (24.60, 1.36, oz0 - 0.0075), (24.16, 1.36, oz0 - 0.0075),
                        (24.16, 1.96, oz0 - 0.0075), (24.60, 1.96, oz0 - 0.0075), mat=1)
        for lp, (uu, vv) in zip(fs.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            lp[uv].uv = (uu, vv)

    cal_obj = pc.bm_obj("plant_floor_office_calendar", calendar_mesh, [m["paper"], m["calendar"]], parent=root, smooth_angle=None)
    kit.tint_mats(cal_obj, [pc.hexc("#d8d3c4"), (1.0, 1.0, 1.0)])

    def grid(bm):
        gw.bm_cyl(bm, (24.75, 1.905, oz1 + 0.003), (24.75, 1.905, oz1 + 0.015), 0.006, segs=8)  # calendar hanging tack
        gw.bm_cyl(bm, (24.38, 1.965, oz0 - 0.003), (24.38, 1.965, oz0 - 0.015), 0.006, segs=8)  # south calendar tack
        gw.bm_cyl(bm, (23.2, 2.2, oz1 + 0.0), (23.2, 2.2, oz1 + 0.04), 0.15, segs=28)           # clock body
        box(bm, x0 + 0.006, x0 + 0.02, 1.53, 1.58, oz0 - 0.25, oz0 - 0.42)                      # clipboard clip

    gd = pc.bm_obj("plant_floor_office_wall_things", grid, [m["abs_plastic"]], parent=root, smooth_angle=40)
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

    fk = pc.bm_obj("plant_floor_forklift", fl,
                   [m["guardy"], m["paint"], m["plastic"], m["steel"], m["amber"], m["plastic"], m["paint"], m["paint"], m["lp_tank"]],
                   parent=root, smooth_angle=35)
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
                        kit.coil(bm, xc, y0 + 0.14 + 0.5, zc, 0.25, 0.5, 0.45, axis="x", mat_body=2, mat_band=2, mat_end=4)
                    # kind 3: an empty pallet

    ld = pc.bm_obj("plant_floor_rack_loads", loads, [m["paint"], m["plastic"], m["steel"], m["paper"], m["coil_end"]], parent=root, smooth_angle=40)
    kit.tint_mats(ld, [pc.hexc("#8a6a44"), pc.hexc("#9c7a52"), (0.55, 0.56, 0.57), (0.9, 0.9, 0.88), (0.92, 0.94, 0.96)])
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

    # Stock Press 2's green 2-tier utility cart (measured tray floors: top y = 0.901, bottom y = 0.199)
    # with authentic press-operator gear: steel parts tray with spare stamped brackets, red-spout oil can,
    # folded shop rags, pair of tan leather work gloves, operator clipboard & caliper box, plus bottom-tray supplies.
    def tool_cart_gear(bm):
        # mat 0: galvanized steel parts tray/wrenches/clip, mat 1: stamped brackets, mat 2: red oil can & red rag,
        # mat 3: brass spout/latches, mat 4: blue shop rags & parts tote, mat 5: tan leather work gloves,
        # mat 6: dark caliper box & bottle cap, mat 7: hardwood clipboard, mat 8: white inspection sheet/lube jug
        TC = kit.Frame(-4.4, z + 5.0, math.radians(4.0))
        yt = 0.901
        yb = 0.199

        # --- TOP TRAY (y = 0.901, clear span x in [-0.48, +0.48], z in [-0.28, +0.26]) ---
        # 1) Galvanized steel parts tray (-0.43..-0.06, -0.22..+0.14) holding 6 spare stamped steel brackets
        TC.box(bm, -0.43, -0.06, yt, yt + 0.012, -0.22, 0.14, 0)
        TC.box(bm, -0.43, -0.06, yt + 0.010, yt + 0.068, -0.22, -0.205, 0, bevel=0.002)
        TC.box(bm, -0.43, -0.06, yt + 0.010, yt + 0.068, 0.125, 0.14, 0, bevel=0.002)
        TC.box(bm, -0.43, -0.415, yt + 0.010, yt + 0.068, -0.21, 0.13, 0, bevel=0.002)
        TC.box(bm, -0.075, -0.06, yt + 0.010, yt + 0.068, -0.21, 0.13, 0, bevel=0.002)
        for bi, (bx_p, by_p, bz_p, rot_b) in enumerate((
            (-0.35, yt + 0.014, -0.12, 0.12), (-0.23, yt + 0.014, -0.10, -0.24),
            (-0.14, yt + 0.014, -0.13, 0.42), (-0.33, yt + 0.014, 0.04, -0.15),
            (-0.20, yt + 0.014, 0.03, 0.28), (-0.27, yt + 0.056, -0.03, 0.65),
        )):
            p_w = TC.p(bx_p, by_p, bz_p)
            # Bracket helper uses mat 0 by default; tag faces to mat 1 (stamped steel) cleanly
            before_n = len(bm.faces)
            bracket(bm, p_w, (0.04 * (bi % 2), 0.0, rot_b))
            for f_new in list(bm.faces)[before_n:]:
                f_new.material_index = 1

        # 2) Classic red-enamel pistol-grip pump oil can with curved brass spout at (0.04, yt, -0.14)
        TC.lathe(bm, (0.04, yt, -0.14), (0, 1, 0), [
            (0.0, 0.0), (0.046, 0.0), (0.048, 0.010), (0.046, 0.108), (0.036, 0.132), (0.018, 0.140), (0.0, 0.140)
        ], mat=2, segs=18)
        TC.cyl(bm, (0.04, yt + 0.138, -0.14), (0.04, yt + 0.158, -0.14), 0.017, 3, segs=12)   # brass collar
        gw.bm_tube(bm, [TC.p(0.04, yt + 0.155, -0.14), TC.p(0.045, yt + 0.215, -0.125),
                        TC.p(0.068, yt + 0.258, -0.095), TC.p(0.092, yt + 0.276, -0.070)], 0.0045, mat=3, segs=8)
        TC.box(bm, -0.015, 0.018, yt + 0.035, yt + 0.120, -0.168, -0.152, 2, bevel=0.003)       # side handle loop
        TC.cyl(bm, (0.018, yt + 0.118, -0.148), (-0.008, yt + 0.092, -0.160), 0.006, 0, segs=8) # thumb trigger

        # 3) Folded stack of red & blue cotton shop rags at (0.08, yt, +0.10)
        for ri, (rx_r, ry_r, rz_r, mat_r) in enumerate((
            (0.08, yt, 0.10, 2), (0.09, yt + 0.024, 0.09, 4), (0.07, yt + 0.048, 0.11, 2)
        )):
            TC.box(bm, rx_r - 0.105, rx_r + 0.105, ry_r, ry_r + 0.024, rz_r - 0.085, rz_r + 0.085, mat_r, bevel=0.008, segs=2)

        # 4) Pair of tan leather work gloves resting side-by-side at (0.28, yt, -0.12)
        for gi, (gx_g, gz_g, sgn_th) in enumerate(((0.24, -0.13, 1.0), (0.37, -0.11, -1.0))):
            # Gauntlet cuff + contoured palm + thumb + 4 sculpted fingers
            TC.box(bm, gx_g - 0.048, gx_g + 0.048, yt, yt + 0.024, gz_g - 0.095, gz_g - 0.015, 5, bevel=0.007, segs=2)
            TC.box(bm, gx_g - 0.052, gx_g + 0.052, yt + 0.002, yt + 0.028, gz_g - 0.020, gz_g + 0.068, 5, bevel=0.008, segs=2)
            TC.cyl(bm, (gx_g + sgn_th * 0.044, yt + 0.013, gz_g + 0.012),
                   (gx_g + sgn_th * 0.078, yt + 0.011, gz_g + 0.055), 0.012, 5, segs=8)
            for fi in range(4):
                fx_f = gx_g - 0.036 + fi * 0.024
                flen = 0.068 if fi in (1, 2) else 0.056
                TC.cyl(bm, (fx_f, yt + 0.012, gz_g + 0.062), (fx_f, yt + 0.010, gz_g + 0.062 + flen), 0.0095, 5, segs=8)

        # 5) Hardwood operator clipboard with white inspection sheet & steel clip + hinged black caliper box (right front)
        TC.box(bm, 0.22, 0.46, yt, yt + 0.010, 0.02, 0.24, 7, bevel=0.002)
        TC.box(bm, 0.24, 0.44, yt + 0.010, yt + 0.014, 0.04, 0.22, 8)
        TC.box(bm, 0.29, 0.39, yt + 0.012, yt + 0.025, 0.025, 0.055, 0)
        # Black molded vernier caliper case resting angled on top-rear edge beside the oil can
        TC.box(bm, 0.14, 0.46, yt + 0.014, yt + 0.052, 0.08, 0.17, 6, bevel=0.005)
        for lx_c in (0.20, 0.40):
            TC.box(bm, lx_c - 0.014, lx_c + 0.014, yt + 0.024, yt + 0.046, 0.168, 0.178, 3)

        # --- BOTTOM TRAY (y = 0.199, clear span x in [-0.50, +0.50], z in [-0.30, +0.28]) ---
        # 1) Blue industrial parts tote box loaded with spare stamped brackets (left half of bottom tray)
        TC.box(bm, -0.45, -0.05, yb, yb + 0.018, -0.22, 0.18, 4, bevel=0.005)
        TC.box(bm, -0.45, -0.05, yb + 0.016, yb + 0.22, -0.22, -0.195, 4, bevel=0.004)
        TC.box(bm, -0.45, -0.05, yb + 0.016, yb + 0.22, 0.155, 0.18, 4, bevel=0.004)
        TC.box(bm, -0.45, -0.425, yb + 0.016, yb + 0.22, -0.20, 0.16, 4, bevel=0.004)
        TC.box(bm, -0.075, -0.05, yb + 0.016, yb + 0.22, -0.20, 0.16, 4, bevel=0.004)
        TC.box(bm, -0.42, -0.08, yb + 0.02, yb + 0.15, -0.19, 0.15, 1)
        # 2) One-gallon white HDPE die-lube jug with molded handle & dark cap + spare grease tin + wrenches (right half)
        TC.box(bm, 0.08, 0.24, yb, yb + 0.26, -0.18, -0.02, 8, bevel=0.016, segs=2)
        TC.cyl(bm, (0.16, yb + 0.26, -0.10), (0.16, yb + 0.305, -0.10), 0.026, 6, segs=12)
        TC.box(bm, 0.22, 0.26, yb + 0.14, yb + 0.24, -0.12, -0.08, 8, bevel=0.005)
        TC.cyl(bm, (0.36, yb, -0.10), (0.36, yb + 0.18, -0.10), 0.068, 2, segs=16)                # red grease tin
        TC.cyl(bm, (0.36, yb + 0.18, -0.10), (0.36, yb + 0.192, -0.10), 0.071, 0, segs=16)       # tin steel lid
        # Folded blue shop rag & pair of bright steel combination wrenches on bottom-right front
        TC.box(bm, 0.08, 0.30, yb, yb + 0.032, 0.04, 0.22, 4, bevel=0.009, segs=2)
        for wi, (wz_w, wlen) in enumerate(((0.08, 0.24), (0.14, 0.20))):
            TC.box(bm, 0.34 - wlen * 0.5, 0.34 + wlen * 0.5, yb, yb + 0.009, wz_w - 0.010, wz_w + 0.010, 0)
            TC.cyl(bm, (0.34 - wlen * 0.5, yb, wz_w), (0.34 - wlen * 0.5, yb + 0.010, wz_w), 0.019, 0, segs=10)
            TC.cyl(bm, (0.34 + wlen * 0.5, yb, wz_w), (0.34 + wlen * 0.5, yb + 0.010, wz_w), 0.017, 0, segs=10)

    tcg = pc.bm_obj("plant_floor_tool_cart_gear", tool_cart_gear,
                    [m["precision_steel"], m["stamped_steel"], m["paint"], m["brass"], m["paint"],
                     m["paint"], m["abs_plastic"], m["paint"], m["paper"]],
                    parent=root, smooth_angle=35)
    kit.tint_mats(tcg, [
        (0.76, 0.78, 0.80),    # 0 galvanized steel parts tray, clip & wrenches
        (0.84, 0.86, 0.90),    # 1 spare stamped steel brackets
        pc.hexc("#b8261c"),    # 2 red pump oil can, red shop rags & grease tin
        (1.0, 1.0, 1.0),       # 3 brass oil spout & case clasps
        pc.hexc("#2a5482"),    # 4 blue shop rags & parts tote
        pc.hexc("#b58954"),    # 5 tan leather work gloves
        (0.08, 0.085, 0.095),  # 6 dark caliper box & jug cap
        pc.hexc("#8c6842"),    # 7 hardwood operator clipboard
        pc.hexc("#e6e4dc"),    # 8 inspection sheet & white HDPE die-lube jug
    ])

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

    # Wire baskets of finished brackets between the office and the line (upper basket seated flush at y0 = 0.95).
    bsk = [(24.4, -24.6, 0.0), (24.4, -24.6, 0.95), (24.4, -26.0, 0.0)]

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
        # Dense, gravity-settled nested stacks of metallic stamped steel brackets strictly inside the wire cage walls.
        for (x, zz, y0) in bsk:
            # Bottom dark steel liner sheet + settled lower core strictly inside x +/- 0.52, z +/- 0.42.
            kit.B(bm, x - 0.52, x + 0.52, y0 + 0.12, y0 + 0.46, zz - 0.42, zz + 0.42, 0)
            # Organized 4 x 3 grid of stacked stamped steel bracket columns strictly clear of the wire mesh perimeter.
            for ix in range(4):
                for iz in range(3):
                    sx = x - 0.33 + ix * 0.22 + float(rng.uniform(-0.012, 0.012))
                    sz = zz - 0.24 + iz * 0.24 + float(rng.uniform(-0.012, 0.012))
                    layers = int(rng.integers(3, 5))
                    yaw_base = (0.0 if (ix + iz) % 2 == 0 else math.pi * 0.5) + float(rng.uniform(-0.10, 0.10))
                    for ly in range(layers):
                        by = y0 + 0.46 + ly * 0.058
                        bracket(bm, (sx + float(rng.uniform(-0.008, 0.008)), by, sz + float(rng.uniform(-0.008, 0.008))),
                                (float(rng.uniform(-0.05, 0.05)), float(rng.uniform(-0.05, 0.05)), yaw_base + float(rng.uniform(-0.08, 0.08))))
            # Resting top brackets settled horizontally on the stacked columns, well clear of wire sides.
            for _ in range(22):
                ox = float(rng.uniform(-0.36, 0.36))
                oz = float(rng.uniform(-0.27, 0.27))
                bracket(bm, (x + ox, y0 + 0.64 + float(rng.uniform(-0.03, 0.05)), zz + oz),
                        (float(rng.uniform(-0.18, 0.18)), float(rng.uniform(-0.18, 0.18)), float(rng.uniform(0.0, 6.28))))

    bp = pc.bm_obj("plant_floor_basket_parts", basket_parts, [m["stamped_steel"]], parent=root, smooth_angle=None)
    # Vertical AO shading: darker deep inside each wire cage, metallic steel sheen near the top and edges.
    def _basket_ao(q):
        loc_y = np.where(q[:, 1] > 0.94, q[:, 1] - 0.95, q[:, 1])
        return 0.42 + 0.58 * np.clip((loc_y - 0.12) / 0.65, 0.0, 1.0)

    pc.tint(bp, (0.80, 0.83, 0.86), grime=_basket_ao)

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

    # Die-change crane: runway girders on the west column line and the center line, the bridge carrying a
    # strapped heavy cast-steel stamping die block on a yellow spreader bar & twin chain slings (y >= 2.95 m
    # floor clearance, all moving bridge geometry strictly inside z in (-52.5, -49.5) for plant_3d.js split),
    # plus a separate child pendant box (plant_floor_crane_pendant) hanging to operator hand height.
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
        hx = -6.6
        # Double-girder yellow bridge + end trucks + flanged runway wheels + top trolley rails.
        for s in (-1, 1):
            kit.B(bm, -13.15, 0.15, 8.14, 8.62, bz_ + s * 0.44 - 0.14, bz_ + s * 0.44 + 0.14, 2)
            kit.B(bm, -13.10, 0.10, 8.62, 8.67, bz_ + s * 0.44 - 0.035, bz_ + s * 0.44 + 0.035, 1)  # steel trolley rails
        for x in (-13.0, 0.0):
            kit.B(bm, x - 0.19, x + 0.19, 8.08, 8.56, bz_ - 1.15, bz_ + 1.15, 2, bevel=0.012)
            kit.B(bm, x - 0.20, x + 0.20, 8.18, 8.26, bz_ - 1.16, bz_ + 1.16, 3)  # black end-truck hazard stripe
            for dz in (-0.82, 0.82):
                gw.bm_cyl(bm, (x - 0.13, 8.13, bz_ + dz), (x + 0.13, 8.13, bz_ + dz), 0.11, mat=0, segs=14)
        # Visible yellow twin-girder overhead trolley carriage straddling both bridge rails, with trolley end trucks,
        # 4 flanged steel trolley wheels, gearbox/hoist motor, and grooved steel hoist drum cleanly cradled inside!
        for s in (-1, 1):
            # Yellow trolley end-truck side beams sitting atop the bridge girders.
            kit.B(bm, hx - 0.64, hx + 0.64, 8.64, 8.86, bz_ + s * 0.44 - 0.11, bz_ + s * 0.44 + 0.11, 2, bevel=0.01)
            for dx_w in (-0.46, 0.46):
                gw.bm_cyl(bm, (hx + dx_w, 8.68, bz_ + s * 0.44 - 0.075), (hx + dx_w, 8.68, bz_ + s * 0.44 + 0.075), 0.085, mat=0, segs=12)
        # Trolley transverse steel tie beams & vertical drop cheeks cradling the hoist drum cleanly under the girders.
        for dx_c in (-0.46, 0.46):
            kit.B(bm, hx + dx_c - 0.06, hx + dx_c + 0.06, 7.62, 8.86, bz_ - 0.44, bz_ + 0.44, 2, bevel=0.008)
        kit.B(bm, hx - 0.48, hx + 0.48, 8.66, 8.76, bz_ - 0.42, bz_ + 0.42, 2)
        kit.B(bm, hx - 0.50, hx + 0.50, 7.56, 7.72, bz_ - 0.34, bz_ + 0.34, 2, bevel=0.008)  # lower drum guard pan
        # Grooved dark-steel hoist drum anchored solidly between trolley side plates + side electric hoist motor & gearbox.
        gw.bm_cyl(bm, (hx - 0.42, 7.98, bz_), (hx + 0.42, 7.98, bz_), 0.23, mat=0, segs=20)
        for gx_r in np.linspace(-0.34, 0.34, 7):
            gw.bm_cyl(bm, (hx + gx_r - 0.012, 7.98, bz_), (hx + gx_r + 0.012, 7.98, bz_), 0.242, mat=1, segs=18)
        gw.bm_cyl(bm, (hx + 0.46, 7.98, bz_), (hx + 0.86, 7.98, bz_), 0.17, mat=0, segs=16)  # hoist drive motor housing
        kit.B(bm, hx - 0.72, hx - 0.46, 7.78, 8.20, bz_ - 0.20, bz_ + 0.20, 0, bevel=0.01)    # hoist brake/gearbox
        # Overhead pendant festoon C-rail bracket extending 2.10 m east (+x) to keep pendant & rigger clear of load.
        kit.B(bm, hx + 0.44, -4.38, 7.98, 8.06, bz_ + 0.34, bz_ + 0.42, 0)
        for fx_ in (hx + 0.65, -5.50, -4.50):
            kit.B(bm, fx_ - 0.04, fx_ + 0.04, 8.06, 8.16, bz_ + 0.34, bz_ + 0.42, 0)
        # Festoon trolley carriage at (-4.50, 7.92, -50.62) anchoring the offset pendant drop cable.
        kit.B(bm, -4.58, -4.42, 7.88, 7.98, bz_ + 0.33, bz_ + 0.43, 2)
        # Crisp twin steel wire-rope reeving drops (4-part taut bright steel cables from drum down to lower sheave block).
        for dx_r in (-0.09, 0.09):
            for dz_r in (-0.06, 0.06):
                gw.bm_cyl(bm, (hx + dx_r, 7.72, bz_ + dz_r), (hx + dx_r, 5.14, bz_ + dz_r), 0.013, mat=1, segs=8)
        # Heavy yellow/black hazard-striped lower sheave hook block + sheave axle pin + forged dark-steel swivel clevis hook.
        kit.B(bm, hx - 0.20, hx + 0.20, 4.72, 5.18, bz_ - 0.14, bz_ + 0.14, 2, bevel=0.016)
        for hy_b in (4.79, 4.94, 5.09):
            kit.B(bm, hx - 0.208, hx + 0.208, hy_b - 0.028, hy_b + 0.028, bz_ - 0.148, bz_ + 0.148, 3)  # triple black hazard stripes
        gw.bm_cyl(bm, (hx, 4.95, bz_ - 0.16), (hx, 4.95, bz_ + 0.16), 0.042, mat=1, segs=12)  # sheave axle pin boss
        gw.bm_cyl(bm, (hx, 4.62, bz_), (hx, 4.74, bz_), 0.038, mat=0, segs=10)
        gw.bm_lathe(bm, (hx, 4.52, bz_), (0, 0, 1), [(0.065, -0.028), (0.125, -0.028), (0.125, 0.028), (0.065, 0.028), (0.065, -0.028)], mat=0, segs=16)
        # Yellow spreader beam (y = 4.18..4.34) suspended from hook by twin upper steel slings.
        sp_y0, sp_y1 = 4.18, 4.34
        kit.B(bm, hx - 0.96, hx + 0.96, sp_y0, sp_y1, bz_ - 0.11, bz_ + 0.11, 2, bevel=0.01)
        for s in (-1, 1):
            # Upper sling from hook ring to spreader lifting lug.
            kit.B(bm, hx + s * 0.72 - 0.05, hx + s * 0.72 + 0.05, sp_y1, sp_y1 + 0.08, bz_ - 0.04, bz_ + 0.04, 0)
            gw.bm_cyl(bm, (hx, 4.50, bz_), (hx + s * 0.72, sp_y1 + 0.06, bz_), 0.016, mat=1, segs=8)
            # Lower twin angled chain/wire slings down from spreader clevis pins to the die's 4 corner eyebolts.
            kit.B(bm, hx + s * 0.84 - 0.04, hx + s * 0.84 + 0.04, sp_y0 - 0.08, sp_y0, bz_ - 0.05, bz_ + 0.05, 0)
            for sz in (-1, 1):
                gw.bm_cyl(bm, (hx + s * 0.84, sp_y0 - 0.06, bz_), (hx + s * 0.82, 3.66, bz_ + sz * 0.44), 0.014, mat=1, segs=8)
        # Suspended heavy cast-steel stamping die block (y = 2.95..3.68, clearing >= 2.8 m above floor, z in [-51.58, -50.42]).
        _add_stamping_die(bm, hx, 2.95, bz_, 1.72, 1.12, 0.73, mat_shoe=1, mat_body=4, mat_pin=1, mat_bolt=0)
        # Tight industrial webbed nylon rigging belly straps hugging the slung die block flush against its shoes.
        for sx in (-0.54, 0.54):
            kit.B(bm, hx + sx - 0.042, hx + sx + 0.042, 2.944, 3.686, bz_ - 0.568, bz_ - 0.556, 5)
            kit.B(bm, hx + sx - 0.042, hx + sx + 0.042, 2.944, 3.686, bz_ + 0.556, bz_ + 0.568, 5)
            kit.B(bm, hx + sx - 0.042, hx + sx + 0.042, 2.940, 2.952, bz_ - 0.568, bz_ + 0.568, 5)
            kit.B(bm, hx + sx - 0.042, hx + sx + 0.042, 3.678, 3.690, bz_ - 0.568, bz_ + 0.568, 5)

    cr = pc.bm_obj("plant_floor_crane", crane, [m["paint"], m["steel"], m["guardy"], m["plastic"], m["die"], m["paint"]], parent=root, smooth_angle=35)
    kit.tint_mats(cr, [(0.22, 0.23, 0.25), (0.72, 0.74, 0.76), (1, 1, 1), (0.03, 0.03, 0.03), (1, 1, 1), pc.hexc("#b8581c")])

    # Separate single-material child mesh under plant_floor_crane for the offset festoon drop cable & yellow pendant box
    # hung 2.10 m east of the suspended die (px_p = -4.50, pz_p = -50.62, y = 1.24..1.56, button face toward +x rigger)
    # strictly inside z in (-52.5, -49.5) so plant_3d.js moves plant_floor_crane_pendant intact into plant_floor_crane_bridge!
    def crane_pendant(bm):
        px_p, pz_p = -4.50, -50.62
        # Looped overhead festoon cable from hoist trolley (-6.2, 7.88) out to festoon carriage (-4.50, 7.88).
        gw.bm_tube(bm, [
            (-6.20, 7.86, pz_p), (-5.78, 7.56, pz_p), (-5.35, 7.88, pz_p),
            (-4.92, 7.58, pz_p), (px_p, 7.88, pz_p)
        ], 0.010, mat=0, segs=6)
        # Vertical armored drop cable + steel strain-relief messenger down from festoon carriage to coiled cord.
        gw.bm_cyl(bm, (px_p, 7.88, pz_p), (px_p, 2.38, pz_p), 0.009, mat=0, segs=6)
        # Single clean coiled strain-relief drop cord down to the pendant rubber boot (y = 2.38..1.60).
        pts = [(px_p + 0.020 * math.cos(t), 2.38 - (t / (18.0 * math.pi)) * 0.78, pz_p + 0.020 * math.sin(t))
               for t in np.linspace(0.0, 18.0 * math.pi, 96)]
        gw.bm_tube(bm, pts + [(px_p, 1.56, pz_p)], 0.0065, mat=0, segs=5)
        # Strain-relief rubber boot on top of the pendant.
        gw.bm_cyl(bm, (px_p, 1.56, pz_p), (px_p, 1.63, pz_p), 0.017, mat=0, segs=8)
        # Safety-yellow 6-button industrial pendant control housing (y = 1.24..1.56, centered at y = 1.40).
        kit.B(bm, px_p - 0.042, px_p + 0.042, 1.24, 1.56, pz_p - 0.046, pz_p + 0.046, 0, bevel=0.008)
        # Recessed dark button face on the +x side facing the crane operator + red top E-stop + 6 directional pushbuttons.
        kit.B(bm, px_p + 0.040, px_p + 0.046, 1.27, 1.53, pz_p - 0.036, pz_p + 0.036, 0)
        gw.bm_cyl(bm, (px_p + 0.044, 1.495, pz_p), (px_p + 0.064, 1.495, pz_p), 0.017, mat=0, segs=10)
        for row in range(3):
            for col_i in (-1, 1):
                by_p = 1.425 - row * 0.056
                bz_p = pz_p + col_i * 0.018
                gw.bm_cyl(bm, (px_p + 0.044, by_p, bz_p), (px_p + 0.055, by_p, bz_p), 0.010, mat=0, segs=8)

    pnd = pc.bm_obj("plant_floor_crane_pendant", crane_pendant, [m["plastic"]], parent=cr, smooth_angle=30)
    vp = pc.world_verts(pnd)
    vc_p = np.zeros((len(vp), 3), dtype=np.float32)
    yel_c = np.array(pc.hexc("#e6b214"), dtype=np.float32)
    blk_c = np.array([0.04, 0.04, 0.045], dtype=np.float32)
    red_c = np.array(pc.hexc("#cc2218"), dtype=np.float32)
    wht_c = np.array([0.82, 0.84, 0.82], dtype=np.float32)
    # Color upper cable & rubber boot black, coiled cord & pendant box safety yellow, button face dark, E-stop red, buttons white.
    is_upper_cable = vp[:, 1] > 2.36
    is_boot = (vp[:, 1] > 1.558) & (vp[:, 1] < 1.635)
    is_box = vp[:, 1] <= 1.562
    is_face = is_box & (vp[:, 0] > -4.461)
    is_estop = is_face & (vp[:, 1] > 1.47) & (vp[:, 0] > -4.455)
    is_btn = is_face & (~is_estop) & (vp[:, 0] > -4.455)
    vc_p[:] = yel_c
    vc_p[is_upper_cable] = blk_c
    vc_p[is_boot] = blk_c
    vc_p[is_face] = blk_c
    vc_p[is_btn] = wht_c
    vc_p[is_estop] = red_c
    gw.set_vertex_colors(pnd.data, vc_p)

    for s in (-1, 1):
        t = pc.text_object(f"plant_floor_crane_rating_{'n' if s < 0 else 's'}", "10 TON", 0.2, m["plastic"], (-6.6 + (1.5 if s > 0 else -1.5), 8.3,
                           -51.0 + s * 0.561), (s * 1.0, 0, 0), (0, 1, 0), depth=0.004, parent=root)
        pc.tint(t, (0.02, 0.02, 0.02))

    # Shop air: overhead blue header along the line's south front with rigid pipe-clamped risers mounted onto
    # each press upright, complete with FRL regulator, brass shutoff, steel curved hose hanger, and neatly coiled
    # vertical gravity-draped red rubber hoses (zero floating mid-air springs), plus a conveyor-side hose hanger
    # and overhead retractable yellow hose reel above the operator station.
    hz = z + 1.24

    def _draped_hose_loops(bm, hx_c, hy_top, hz_c, axis="x", loops=3, mat_hose=2, mat_steel=1):
        """Steel curved saddle hose hanger + 3 vertical gravity-draped teardrop hose loops."""
        # Bolted steel backplate + curved J-hook saddle mounted flush on the press upright or conveyor rail.
        if axis == "x":
            kit.B(bm, hx_c - 0.012, hx_c + 0.012, hy_top - 0.08, hy_top + 0.08, hz_c - 0.06, hz_c + 0.06, mat_steel)
            kit.B(bm, hx_c - 0.085, hx_c, hy_top - 0.03, hy_top + 0.02, hz_c - 0.055, hz_c + 0.055, mat_steel)
            kit.B(bm, hx_c - 0.095, hx_c - 0.075, hy_top - 0.03, hy_top + 0.06, hz_c - 0.055, hz_c + 0.055, mat_steel)
            for li in range(loops):
                xo = hx_c - 0.024 - li * 0.020
                drop_h = 0.54 + li * 0.025
                half_w = 0.135 + li * 0.010
                pts = []
                for k in range(29):
                    th = (k / 28.0) * 2.0 * math.pi
                    # Realistic gravity teardrop loop: tight over the saddle top, gently wider & sagging at the bottom.
                    s_y = (1.0 - math.cos(th)) * 0.5
                    yy = hy_top - s_y * drop_h
                    zz = hz_c + math.sin(th) * half_w * (0.42 + 0.58 * math.sqrt(max(0.0, s_y)))
                    pts.append((xo, yy, zz))
                gw.bm_tube(bm, pts, 0.0085, mat=mat_hose, segs=6)
        else:
            kit.B(bm, hx_c - 0.06, hx_c + 0.06, hy_top - 0.07, hy_top + 0.07, hz_c - 0.012, hz_c + 0.012, mat_steel)
            kit.B(bm, hx_c - 0.055, hx_c + 0.055, hy_top - 0.025, hy_top + 0.02, hz_c, hz_c + 0.082, mat_steel)
            kit.B(bm, hx_c - 0.055, hx_c + 0.055, hy_top - 0.025, hy_top + 0.055, hz_c + 0.072, hz_c + 0.092, mat_steel)
            for li in range(loops):
                zo = hz_c + 0.024 + li * 0.019
                drop_h = 0.48 + li * 0.020
                half_w = 0.125 + li * 0.008
                pts = []
                for k in range(29):
                    th = (k / 28.0) * 2.0 * math.pi
                    s_y = (1.0 - math.cos(th)) * 0.5
                    yy = hy_top - s_y * drop_h
                    xx = hx_c + math.sin(th) * half_w * (0.42 + 0.58 * math.sqrt(max(0.0, s_y)))
                    pts.append((xx, yy, zo))
                gw.bm_tube(bm, pts, 0.008, mat=mat_hose, segs=6)

    def air(bm):
        gw.bm_cyl(bm, (-19.5, 6.0, hz), (19.6, 6.0, hz), 0.028, mat=0, segs=10)
        for x in np.arange(-18.0, 19.0, 6.0):
            gw.bm_cyl(bm, (x, 6.03, hz), (x, EAVE - 0.15, hz), 0.006, mat=1, segs=5)
        # Press-mounted blue shop-air risers clamped directly onto the -x front upright of each press.
        for px in PRESS_X:
            rx = px - 1.58
            rz = z + 0.88
            # Horizontal branch from overhead header to press upright + clamped vertical riser down to FRL manifold.
            gw.bm_cyl(bm, (rx, 6.0, hz), (rx, 6.0, rz), 0.016, mat=0, segs=8)
            gw.bm_cyl(bm, (rx, 6.0, rz), (rx, 1.58, rz), 0.016, mat=0, segs=8)
            for yc in (2.2, 3.6, 5.0):
                kit.B(bm, rx - 0.022, px - 1.54, yc - 0.022, yc + 0.022, rz - 0.028, rz + 0.028, 1)
            # Filter-regulator-lubricator manifold, clear bowl, pressure gauge, and red shutoff lever.
            kit.B(bm, rx - 0.045, rx + 0.045, 1.46, 1.60, rz - 0.045, rz + 0.045, 1)
            gw.bm_cyl(bm, (rx, 1.46, rz), (rx, 1.30, rz), 0.032, mat=3, segs=12)
            gw.bm_cyl(bm, (rx - 0.045, 1.54, rz), (rx - 0.075, 1.54, rz), 0.028, mat=1, segs=12)
            kit.B(bm, rx - 0.05, rx - 0.01, 1.38, 1.40, rz + 0.01, rz + 0.09, 2)
            # Short jumper from regulator coupler onto the press-mounted steel hose hanger + draped vertical red hose loops.
            gw.bm_tube(bm, [(rx, 1.30, rz), (rx - 0.03, 1.24, rz + 0.08), (rx - 0.03, 1.32, rz + 0.16)], 0.0085, mat=2, segs=6)
            _draped_hose_loops(bm, px - 1.555, 1.34, rz + 0.22, axis="x", loops=3, mat_hose=2, mat_steel=1)
        # Conveyor-side bolted steel hose hanger with tidy vertical draped red blowgun hose on the south conveyor rail.
        _draped_hose_loops(bm, 15.65, 0.78, z + 0.455, axis="z", loops=3, mat_hose=2, mat_steel=1)
        # Overhead retractable air-hose reel bolted rigidly beneath the y=6.0 air header with twin steel Unistrut drop channels
        # braced cleanly up to the roof truss (never dangling loose in mid-air!).
        for dx_u in (-0.16, 0.16):
            kit.B(bm, 19.2 + dx_u - 0.022, 19.2 + dx_u + 0.022, 5.66, EAVE - 0.14, z + 1.2 - 0.024, z + 1.2 + 0.024, 1)
        kit.B(bm, 19.00, 19.40, 5.90, 5.96, z + 1.12, z + 1.28, 1)   # header clamping plate
        kit.B(bm, 19.02, 19.38, 5.64, 5.70, z + 1.14, z + 1.26, 1)   # lower reel yoke mount
        gw.bm_cyl(bm, (19.09, 5.52, z + 1.2), (19.31, 5.52, z + 1.2), 0.145, mat=4, segs=20)
        kit.B(bm, 19.06, 19.10, 5.44, 5.68, z + 1.16, z + 1.24, 1)   # steel side cheeks cradling reel
        kit.B(bm, 19.30, 19.34, 5.44, 5.68, z + 1.16, z + 1.24, 1)
        gw.bm_tube(bm, [(19.2, 5.38, z + 1.2), (19.2, 4.10, z + 1.18), (19.22, 2.74, z + 1.16)], 0.0085, mat=2, segs=6)
        # Forged yellow-and-black hazard-striped sheave hook block + steel clevis J-hook + spring safety latch
        # terminating the overhead hoist drop cleanly at y = 2.15..2.80 (never a bare cable tip in mid-air!).
        hx_b, hz_b = 19.22, z + 1.16
        gw.bm_cyl(bm, (hx_b, 2.72, hz_b), (hx_b, 2.81, hz_b), 0.022, mat=1, segs=10)             # swaged cable thimble collar
        kit.B(bm, hx_b - 0.11, hx_b + 0.11, 2.40, 2.73, hz_b - 0.068, hz_b + 0.068, 4, bevel=0.012, segs=2)  # yellow sheave block
        for y_hz in (2.46, 2.565, 2.67):
            kit.B(bm, hx_b - 0.115, hx_b + 0.115, y_hz - 0.020, y_hz + 0.020, hz_b - 0.072, hz_b + 0.072, 5) # black hazard stripes
        gw.bm_cyl(bm, (hx_b, 2.565, hz_b - 0.082), (hx_b, 2.565, hz_b + 0.082), 0.030, mat=1, segs=12)       # steel sheave axle pin
        gw.bm_cyl(bm, (hx_b, 2.34, hz_b), (hx_b, 2.41, hz_b), 0.024, mat=5, segs=10)             # forged swivel trunnion shank
        # Curved forged steel clevis J-hook (y = 2.16..2.35) + bright steel spring safety latch closing the throat
        hook_pts = [
            (hx_b, 2.35, hz_b), (hx_b + 0.028, 2.31, hz_b), (hx_b + 0.052, 2.25, hz_b),
            (hx_b + 0.044, 2.19, hz_b), (hx_b, 2.165, hz_b), (hx_b - 0.048, 2.19, hz_b),
            (hx_b - 0.062, 2.245, hz_b), (hx_b - 0.046, 2.275, hz_b)
        ]
        gw.bm_tube(bm, hook_pts, 0.015, mat=5, segs=8)
        gw.bm_cyl(bm, (hx_b + 0.016, 2.315, hz_b), (hx_b - 0.052, 2.258, hz_b), 0.006, mat=1, segs=6)        # spring safety latch

    ai = pc.bm_obj("plant_floor_air_drops", air, [m["paint"], m["steel"], m["plastic"], m["glass"], m["guardy"], m["abs_plastic"]], parent=root, smooth_angle=40)
    kit.tint_mats(ai, [pc.hexc("#2a6fb0"), (0.58, 0.60, 0.62), pc.hexc("#c8271e"), (1, 1, 1), (1, 1, 1), (0.05, 0.052, 0.058)])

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
# Hyper-realistic industrial floor density: selective pallet racking, die staging, raw steel coils,
# 55-gal oil drum containment stations, QC inspection bench, self-dumping scrap hoppers, column utilities,
# OSHA signage, realistic floor weathering, Staging Drop-Off Bay, and round industrial factory wall clock.
# ---------------------------------------------------------------------------
def _add_pallet_wood(bm, xc, y0, zc, mat_wood, w=1.18, d=0.98, swap_xz=False):
    """Realistic 48x40 wooden pallet (3 stringers + 5 top slats)."""
    if swap_xz:
        w, d = d, w
    hw, hd = w * 0.5, d * 0.5
    if not swap_xz:
        for dz in (-hd + 0.05, 0.0, hd - 0.05):
            kit.B(bm, xc - hw, xc + hw, y0, y0 + 0.11, zc + dz - 0.045, zc + dz + 0.045, mat_wood)
        for j in range(5):
            zb = zc - hd + 0.07 + j * ((d - 0.14) / 4.0)
            kit.B(bm, xc - hw, xc + hw, y0 + 0.11, y0 + 0.135, zb - 0.06, zb + 0.06, mat_wood)
    else:
        for dx in (-hw + 0.05, 0.0, hw - 0.05):
            kit.B(bm, xc + dx - 0.045, xc + dx + 0.045, y0, y0 + 0.11, zc - hd, zc + hd, mat_wood)
        for j in range(5):
            xb = xc - hw + 0.07 + j * ((w - 0.14) / 4.0)
            kit.B(bm, xb - 0.06, xb + 0.06, y0 + 0.11, y0 + 0.135, zc - hd, zc + hd, mat_wood)


def _add_label_quad(bm, xc, yc, zc, lw, lh, normal_axis, mat_lbl, tile_col, tile_row):
    """Place a UV-mapped label quad from the 2x2 industrial_labels atlas facing normal_axis ('+x','-x','+z','-z')."""
    u0, u1 = tile_col * 0.5, (tile_col + 1) * 0.5
    v1 = 1.0 - tile_row * 0.5
    v0 = v1 - 0.5
    hw, hh = lw * 0.5, lh * 0.5
    if normal_axis == "+z":
        _uv_quad(bm, (xc - hw, yc - hh, zc), (xc + hw, yc - hh, zc), (xc + hw, yc + hh, zc), (xc - hw, yc + hh, zc), mat_lbl, u0, v0, u1, v1)
    elif normal_axis == "-z":
        _uv_quad(bm, (xc + hw, yc - hh, zc), (xc - hw, yc - hh, zc), (xc - hw, yc + hh, zc), (xc + hw, yc + hh, zc), mat_lbl, u0, v0, u1, v1)
    elif normal_axis == "+x":
        _uv_quad(bm, (xc, yc - hh, zc + hw), (xc, yc - hh, zc - hw), (xc, yc + hh, zc - hw), (xc, yc + hh, zc + hw), mat_lbl, u0, v0, u1, v1)
    else:  # "-x"
        _uv_quad(bm, (xc, yc - hh, zc - hw), (xc, yc - hh, zc + hw), (xc, yc + hh, zc + hw), (xc, yc + hh, zc - hw), mat_lbl, u0, v0, u1, v1)


def _add_rack_load(bm, xc, y0, zc, face_axis, rng, swap_xz=False):
    """Populate one pallet slot with a gaylord box, strapped wooden crate, shrink-wrapped skid, or wire parts bin.
    Materials: 0 wood pallet/crate, 1 corrugated cardboard, 2 dark steel/band/liner, 3 shrink wrap,
    4 stamped steel parts, 5 industrial_labels atlas."""
    _add_pallet_wood(bm, xc, y0, zc, 0, w=1.14, d=0.96, swap_xz=swap_xz)
    yp = y0 + 0.135
    hw = 0.44 if swap_xz else 0.52
    hd = 0.52 if swap_xz else 0.44
    kind = int(rng.integers(0, 4))
    # Pick varied shipping label (4 distinct Halvorsen/supplier manifests + ~33% rotated blank kraft sides).
    def _place_varied_label(lx, ly, lz, lw, lh):
        pick = int(rng.integers(0, 6))
        if pick >= 4:
            return  # rotated blank kraft/crate face so racks never look copy-pasted
        tc, tr = pick % 2, pick // 2
        off_t = float(rng.uniform(-0.10, 0.10))
        off_y = float(rng.uniform(-0.04, 0.04))
        if face_axis in ("+x", "-x"):
            _add_label_quad(bm, lx, ly + off_y, lz + off_t, lw, lh, face_axis, 5, tc, tr)
        else:
            _add_label_quad(bm, lx + off_t, ly + off_y, lz, lw, lh, face_axis, 5, tc, tr)

    if kind == 0:
        # Heavy corrugated bulk gaylord box with folded flaps, poly liner lip, and varied shipping label.
        h = float(rng.uniform(0.76, 0.96))
        kit.B(bm, xc - hw, xc + hw, yp, yp + h, zc - hd, zc + hd, 1, bevel=0.012)
        kit.B(bm, xc - hw * 0.96, xc + hw * 0.96, yp + h - 0.03, yp + h + 0.025, zc - hd * 0.96, zc + hd * 0.96, 2)
        lx, lz = xc, zc
        if face_axis == "+x":
            lx = xc + hw + 0.004
        elif face_axis == "-x":
            lx = xc - hw - 0.004
        elif face_axis == "+z":
            lz = zc + hd + 0.004
        else:
            lz = zc - hd - 0.004
        _place_varied_label(lx, yp + h * 0.62, lz, 0.28, 0.24)
    elif kind == 1:
        # Strapped wooden shipping crate with corner framing battens and dark steel banding straps.
        h = float(rng.uniform(0.62, 0.86))
        kit.B(bm, xc - hw * 0.94, xc + hw * 0.94, yp, yp + h, zc - hd * 0.94, zc + hd * 0.94, 0)
        for sx in (-1, 1):
            for sz in (-1, 1):
                kit.B(bm, xc + sx * hw * 0.92 - 0.04, xc + sx * hw * 0.92 + 0.04, yp, yp + h + 0.02,
                      zc + sz * hd * 0.92 - 0.04, zc + sz * hd * 0.92 + 0.04, 0)
        for yb in (yp + 0.05, yp + h - 0.05):
            kit.B(bm, xc - hw * 0.98, xc + hw * 0.98, yb - 0.04, yb + 0.04, zc - hd * 0.98, zc + hd * 0.98, 0)
        # Dual steel strapping bands wrapping vertically over the crate.
        for s_off in (-0.24, 0.24):
            if swap_xz:
                kit.B(bm, xc - hw - 0.005, xc + hw + 0.005, yp, yp + h + 0.024, zc + s_off - 0.015, zc + s_off + 0.015, 2)
            else:
                kit.B(bm, xc + s_off - 0.015, xc + s_off + 0.015, yp, yp + h + 0.024, zc - hd - 0.005, zc + hd + 0.005, 2)
        lx, lz = xc, zc
        if face_axis == "+x":
            lx = xc + hw * 0.98 + 0.006
        elif face_axis == "-x":
            lx = xc - hw * 0.98 - 0.006
        elif face_axis == "+z":
            lz = zc + hd * 0.98 + 0.006
        else:
            lz = zc - hd * 0.98 - 0.006
        _place_varied_label(lx, yp + h * 0.56, lz, 0.26, 0.22)
    elif kind == 2:
        # Stacked kraft cartons wrapped tightly in glossy clear polyethylene stretch film + varied manifest label.
        h1 = float(rng.uniform(0.38, 0.48))
        h2 = float(rng.uniform(0.34, 0.44))
        kit.B(bm, xc - hw * 0.94, xc + hw * 0.94, yp, yp + h1, zc - hd * 0.94, zc + hd * 0.94, 3, bevel=0.015)
        kit.B(bm, xc - hw * 0.91, xc + hw * 0.91, yp + h1 + 0.004, yp + h1 + h2, zc - hd * 0.91, zc + hd * 0.91, 3, bevel=0.015)
        # Subtle top carton flaps visible at the very crown of the wrapped pallet.
        kit.B(bm, xc - hw * 0.88, xc + hw * 0.88, yp + h1 + h2, yp + h1 + h2 + 0.012, zc - hd * 0.88, zc + hd * 0.88, 1)
        lx, lz = xc, zc
        if face_axis == "+x":
            lx = xc + hw * 0.945 + 0.004
        elif face_axis == "-x":
            lx = xc - hw * 0.945 - 0.004
        elif face_axis == "+z":
            lz = zc + hd * 0.945 + 0.004
        else:
            lz = zc - hd * 0.945 - 0.004
        _place_varied_label(lx, yp + (h1 + h2) * 0.52, lz, 0.24, 0.20)
    else:
        # Open-top dark steel corrugated parts bin with vertical ribs & stamped steel parts heaped inside.
        bh = 0.68
        wt = 0.035
        kit.B(bm, xc - hw * 0.92, xc + hw * 0.92, yp, yp + 0.05, zc - hd * 0.92, zc + hd * 0.92, 2)
        kit.B(bm, xc - hw * 0.92, xc + hw * 0.92, yp, yp + bh, zc - hd * 0.92, zc - hd * 0.92 + wt, 2)
        kit.B(bm, xc - hw * 0.92, xc + hw * 0.92, yp, yp + bh, zc + hd * 0.92 - wt, zc + hd * 0.92, 2)
        kit.B(bm, xc - hw * 0.92, xc - hw * 0.92 + wt, yp, yp + bh, zc - hd * 0.92 + wt, zc + hd * 0.92 - wt, 2)
        kit.B(bm, xc + hw * 0.92 - wt, xc + hw * 0.92, yp, yp + bh, zc - hd * 0.92 + wt, zc + hd * 0.92 - wt, 2)
        # Rolled top rim rails (leaving top open!).
        kit.B(bm, xc - hw * 0.95, xc + hw * 0.95, yp + bh - 0.035, yp + bh + 0.01, zc - hd * 0.95, zc - hd * 0.95 + 0.05, 2)
        kit.B(bm, xc - hw * 0.95, xc + hw * 0.95, yp + bh - 0.035, yp + bh + 0.01, zc + hd * 0.95 - 0.05, zc + hd * 0.95, 2)
        kit.B(bm, xc - hw * 0.95, xc - hw * 0.95 + 0.05, yp + bh - 0.035, yp + bh + 0.01, zc - hd * 0.95 + 0.05, zc + hd * 0.95 - 0.05, 2)
        kit.B(bm, xc + hw * 0.95 - 0.05, xc + hw * 0.95, yp + bh - 0.035, yp + bh + 0.01, zc - hd * 0.95 + 0.05, zc + hd * 0.95 - 0.05, 2)
        # Mound of bright stamped steel parts visible inside the open bin.
        kit.B(bm, xc - hw * 0.80, xc + hw * 0.80, yp + 0.35, yp + bh + 0.04, zc - hd * 0.80, zc + hd * 0.80, 4, bevel=0.025)


def _add_rack_run(bm_rack, bm_deck, bm_load, x0, z0, nbays, bay_len, depth, levels, height, axis, face_axis, rng):
    """Build a selective pallet rack run along axis ('x' or 'z') with blue uprights, orange beams, wire decks & loads."""
    if axis == "z":
        # Runs along -z from z0; x0 is the back face, x1 is the front face.
        x_back = x0
        x_front = x0 + (depth if face_axis == "+x" else -depth)
        xa_r, xb_r = min(x_back, x_front), max(x_back, x_front)
        zs = [z0 - k * (bay_len + 0.08) for k in range(nbays + 1)]
        for zf in zs:
            for xx in (x_back, x_front):
                kit.B(bm_rack, xx - 0.04, xx + 0.04, 0.0, height, zf - 0.04, zf + 0.04, 0)
                kit.B(bm_rack, xx - 0.09, xx + 0.09, 0.0, 0.01, zf - 0.07, zf + 0.07, 0)
            y = 0.30
            up = True
            while y < height - 0.6:
                a = (x_front, y) if up else (x_back, y)
                b = (x_back, y + 0.65) if up else (x_front, y + 0.65)
                gw.bm_cyl(bm_rack, (a[0], a[1], zf), (b[0], b[1], zf), 0.015, mat=0, segs=5)
                y += 0.65
                up = not up
        for zf in (zs[0], zs[-1]):
            kit.B(bm_rack, x_front - 0.11, x_front + 0.11, 0.0, 0.55, zf - 0.09, zf + 0.09, 2)
        for k in range(nbays):
            za, zb = zs[k] - 0.04, zs[k + 1] + 0.04
            for yl in levels:
                for xx in (x_back, x_front):
                    kit.B(bm_rack, xx - 0.028, xx + 0.028, yl - 0.11, yl, zb, za, 1)
                mesh_quads(bm_deck, [((xb_r, yl + 0.002, za), (xa_r, yl + 0.002, za), (xa_r, yl + 0.002, zb), (xb_r, yl + 0.002, zb))], cell=0.4)
            xc = (x_back + x_front) * 0.5
            for li, yl in enumerate([0.0] + levels):
                for j in range(2):
                    zc = zs[k] - 0.04 - bay_len * (0.25 + 0.5 * j)
                    if li == len(levels) and rng.random() < 0.25:
                        continue
                    _add_rack_load(bm_load, xc, yl + (0.004 if li else 0.0), zc, face_axis, rng, swap_xz=False)
    else:
        # Runs along +x from x0; z0 is the back face, z1 is the front face.
        z_back = z0
        z_front = z0 + (depth if face_axis == "+z" else -depth)
        za_r, zb_r = min(z_back, z_front), max(z_back, z_front)
        xs = [x0 + k * (bay_len + 0.08) for k in range(nbays + 1)]
        for xf in xs:
            for zz in (z_back, z_front):
                kit.B(bm_rack, xf - 0.04, xf + 0.04, 0.0, height, zz - 0.04, zz + 0.04, 0)
                kit.B(bm_rack, xf - 0.07, xf + 0.07, 0.0, 0.01, zz - 0.09, zz + 0.09, 0)
            y = 0.30
            up = True
            while y < height - 0.6:
                a = (z_front, y) if up else (z_back, y)
                b = (z_back, y + 0.65) if up else (z_front, y + 0.65)
                gw.bm_cyl(bm_rack, (xf, a[1], a[0]), (xf, b[1], b[0]), 0.015, mat=0, segs=5)
                y += 0.65
                up = not up
        for xf in (xs[0], xs[-1]):
            kit.B(bm_rack, xf - 0.09, xf + 0.09, 0.0, 0.55, z_front - 0.11, z_front + 0.11, 2)
        for k in range(nbays):
            xa, xb = xs[k] + 0.04, xs[k + 1] - 0.04
            for yl in levels:
                for zz in (z_back, z_front):
                    kit.B(bm_rack, xa, xb, yl - 0.11, yl, zz - 0.028, zz + 0.028, 1)
                mesh_quads(bm_deck, [((xa, yl + 0.002, za_r), (xb, yl + 0.002, za_r), (xb, yl + 0.002, zb_r), (xa, yl + 0.002, zb_r))], cell=0.4)
            zc = (z_back + z_front) * 0.5
            for li, yl in enumerate([0.0] + levels):
                for j in range(2):
                    xc = xs[k] + 0.04 + bay_len * (0.25 + 0.5 * j)
                    if li == len(levels) and rng.random() < 0.22:
                        continue
                    _add_rack_load(bm_load, xc, yl + (0.004 if li else 0.0), zc, face_axis, rng, swap_xz=True)


def build_industrial_density(m, root):
    """Populate the vast stamping bay with heavy pallet racking, die staging, raw coils, oil drum containment,
    QC inspection bench, self-dumping scrap hoppers, column utilities, OSHA signage, floor weathering,
    the Staging Drop-Off Bay, and the round industrial factory wall clock."""
    rng = np.random.default_rng(7717)

    # ------------------------------------------------------------------
    # 1. Heavy Industrial Selective Pallet Racking (East, North-East, Mid-North Island, West-North, South)
    # ------------------------------------------------------------------
    bm_rack_ops = []
    bm_deck_ops = []
    bm_load_ops = []

    def _run_spec(x0, z0, nbays, bay_len, depth, levels, height, axis, face_axis):
        bm_rack_ops.append((x0, z0, nbays, bay_len, depth, levels, height, axis, face_axis))

    # East wall Run A (north-east, 5 bays: z = -45.1..-57.7, x = 24.65..25.85)
    _run_spec(BX1 - 0.15, -45.1, 5, 2.42, 1.16, [1.55, 3.10, 4.65], 5.45, "z", "-x")
    # East wall Run B (mid-east, 4 bays: z = -32.2..-42.2, stops well north of Staging Bay & Wall Clock!)
    _run_spec(BX1 - 0.15, -32.2, 4, 2.42, 1.16, [1.55, 3.10, 4.65], 5.45, "z", "-x")
    # North-east wall (6 bays: x = 9.6..24.3, z = -60.2..-59.04)
    _run_spec(9.6, BZ1 + 0.18, 6, 2.36, 1.16, [1.55, 3.10, 4.65], 5.45, "x", "+z")
    # Mid-north double-sided rack island (x = 3.2..10.7, z = -52.0..-49.7, wide aisles on all 4 sides)
    _run_spec(3.2, -50.85, 3, 2.42, 1.12, [1.55, 3.10], 4.25, "x", "+z")
    _run_spec(3.2, -50.85, 3, 2.42, 1.12, [1.55, 3.10], 4.25, "x", "-z")
    # West-north corner bay (1 bay: z = -56.8..-59.3, x = -25.85..-24.70)
    _run_spec(BX0 + 0.15, -56.8, 1, 2.42, 1.14, [1.55, 3.10, 4.65], 5.45, "z", "+x")
    # South wall supply rack (3 bays: x = 8.4..15.8, z = -17.65..-16.55, > 3.8 m clear of all-hands crowd!)
    _run_spec(8.4, BZ0 - 0.16, 3, 2.38, 1.08, [1.55, 3.10], 3.75, "x", "-z")

    # Build combined rack frames, wire decks, and loads in one pass using canonical gw.new_bm / gw.obj_from_bm.
    bm_r = gw.new_bm()
    bm_d = gw.new_bm()
    bm_l = gw.new_bm()
    for spec in bm_rack_ops:
        _add_rack_run(bm_r, bm_d, bm_l, *spec, rng)

    rk_e = gw.obj_from_bm("plant_floor_extra_racks", bm_r, [m["paint"], m["paint"], m["guardy"]], parent=root, smooth_angle=None)
    kit.tint_mats(rk_e, [pc.hexc("#245694"), pc.hexc("#dd5a18"), (1.0, 1.0, 1.0)],
                  grime=lambda q: 0.78 + 0.22 * np.clip(q[:, 1] / 2.4, 0.0, 1.0))

    dk_e = gw.obj_from_bm("plant_floor_rack_decks_extra", bm_d, [m["mesh"]], parent=root, smooth_angle=None)
    pc.tint(dk_e, (0.48, 0.50, 0.52))

    ld_e = gw.obj_from_bm("plant_floor_extra_rack_loads", bm_l,
                          [m["paint"], m["paint"], m["steel"], m["shrink_wrap"], m["stamped_steel"], m["rack_labels"]],
                          parent=root, smooth_angle=30)
    kit.tint_mats(ld_e, [
        pc.hexc("#8f6e46"),    # 0 wood pallets & crates
        pc.hexc("#a68458"),    # 1 kraft corrugated gaylords & cartons
        (0.24, 0.26, 0.29),    # 2 dark wire bins, poly liners & steel straps
        (1.0, 1.0, 1.0),       # 3 semi-glossy stretch-wrapped kraft cartons
        (0.82, 0.85, 0.88),    # 4 stamped steel parts inside open bins
        (1.0, 1.0, 1.0),       # 5 crisp shipping manifest labels
    ], grime=lambda q: 0.84 + 0.16 * np.clip(q[:, 1] / 3.0, 0.0, 1.0))

    # ------------------------------------------------------------------
    # 2. Floor-Staged Dies (flanking crane drop lane), Raw Steel Coil Bay & Staged Shipping Skids
    # ------------------------------------------------------------------
    def staged_dies_coils(bm):
        # Two heavy floor-staged stamping dies on thick oak timber cribbing flanking the crane operator lane
        # (east die shifted to x = -2.55 so the offset crane pendant & operator lane x in [-5.0, -3.5] stays wide open!).
        for (dx_, dz_, bmat, dw, dd, dh) in ((-10.0, -55.4, 4, 1.48, 1.08, 0.72), (-2.55, -55.6, 5, 1.42, 1.04, 0.68)):
            for tz in (-dd * 0.34, dd * 0.34):
                kit.B(bm, dx_ - dw * 0.54, dx_ + dw * 0.54, 0.0, 0.12, dz_ + tz - 0.075, dz_ + tz + 0.075, 2)
            _add_stamping_die(bm, dx_, 0.12, dz_, dw, dd, dh, mat_shoe=0, mat_body=bmat, mat_pin=6, mat_bolt=1)

        # Raw steel coil storage row along the west-north bay (x = -23.6, z = -46.2..-54.2) + 2 inner coils.
        coil_specs = [
            (-23.6, -46.2, 0.64), (-23.6, -48.2, 0.58), (-23.6, -50.2, 0.68),
            (-23.6, -52.2, 0.54), (-23.6, -54.2, 0.62),
            (-21.3, -48.2, 0.60), (-21.3, -50.2, 0.56),
        ]
        for (cx_, cz_, cw) in coil_specs:
            # Heavy timber chocks & welded steel coil cradle base.
            for dz_c in (-0.48, 0.48):
                kit.B(bm, cx_ - cw * 0.55, cx_ + cw * 0.55, 0.0, 0.16, cz_ + dz_c - 0.11, cz_ + dz_c + 0.11, 2)
            kit.B(bm, cx_ - cw * 0.60, cx_ + cw * 0.60, 0.0, 0.04, cz_ - 0.62, cz_ + 0.62, 1)
            kit.coil(bm, cx_, 0.84, cz_, 0.30, 0.76, cw, axis="x", mat_body=0, mat_band=1, mat_end=7)

        # Spare hydraulic decoiler reel / coil cradle staged at (-21.3, -53.2) facing the press line.
        dcx, dcz = -21.3, -53.2
        kit.B(bm, dcx - 0.75, dcx + 0.75, 0.0, 0.22, dcz - 0.80, dcz + 0.80, 5)
        kit.B(bm, dcx - 0.68, dcx + 0.18, 0.22, 1.38, dcz - 0.55, dcz + 0.55, 5, bevel=0.015)
        kit.C(bm, (dcx + 0.18, 0.96, dcz), (dcx + 0.88, 0.96, dcz), 0.22, 0, segs=18)
        for ang in (0.0, math.pi * 0.5, math.pi, math.pi * 1.5):
            kit.B(bm, dcx + 0.22, dcx + 0.84, 0.96 + math.sin(ang) * 0.24 - 0.03, 0.96 + math.sin(ang) * 0.24 + 0.03,
                  dcz + math.cos(ang) * 0.24 - 0.03, dcz + math.cos(ang) * 0.24 + 0.03, 1)

    sdc = pc.bm_obj("plant_floor_staged_dies_coils", staged_dies_coils,
                    [m["steel"], m["steel"], m["paint"], m["paint"], m["die"], m["press"], m["stamped_steel"], m["coil_end"]],
                    parent=root, smooth_angle=35)
    kit.tint_mats(sdc, [
        (0.58, 0.60, 0.62),    # 0 machined steel / coil steel
        (0.20, 0.22, 0.25),    # 1 dark coil straps / forged bolts / bases
        pc.hexc("#8c6b43"),    # 2 oak timber cribbing & chocks
        pc.hexc("#a68458"),    # 3 kraft
        (1.0, 1.0, 1.0),       # 4 oxblood die paint
        (1.0, 1.0, 1.0),       # 5 industrial press blue
        (0.92, 0.94, 0.96),    # 6 polished chrome guide pins
        (0.94, 0.96, 0.98),    # 7 concentric wrapped steel coil end faces
    ])

    # Two staged floor shipping skids beside the QC bench & north-east pallet jack (x = 18.2 & 19.8, z = -43.6).
    # Give all 4 cartons distinct labels, varied orientations/offsets, a red PACKING LIST pouch, and blank side faces
    # so adjacent QC pallets never read as 4 identical duplicate white stickers.
    def staged_skids(bm):
        def add_pouch(xc, yc, zc, lw, lh, normal_axis):
            hw_p, hh_p = lw * 0.5, lh * 0.5
            if normal_axis == "-z":
                _uv_quad(bm, (xc + hw_p, yc - hh_p, zc), (xc - hw_p, yc - hh_p, zc),
                         (xc - hw_p, yc + hh_p, zc), (xc + hw_p, yc + hh_p, zc), 6, 0.0, 0.0, 1.0, 1.0)
            elif normal_axis == "-x":
                _uv_quad(bm, (xc, yc - hh_p, zc - hw_p), (xc, yc - hh_p, zc + hw_p),
                         (xc, yc + hh_p, zc + hw_p), (xc, yc + hh_p, zc - hw_p), 6, 0.0, 0.0, 1.0, 1.0)

        for idx_sk, (sx_sk, seed_sk) in enumerate(((18.2, 12), (19.8, 19))):
            zc_sk = -43.6
            _add_pallet_wood(bm, sx_sk, 0.0, zc_sk, 0, w=1.14, d=0.96, swap_xz=True)
            yp = 0.135
            hw, hd = 0.44, 0.52
            rng_sk = np.random.default_rng(seed_sk)
            h1 = float(rng_sk.uniform(0.38, 0.44))
            h2 = float(rng_sk.uniform(0.36, 0.42))
            # Subtle hand-stacked lateral offset on the upper carton (stays strictly within pallet footprint).
            ux_off = 0.016 if idx_sk == 0 else -0.018
            uz_off = -0.018 if idx_sk == 0 else 0.015
            bw1, bd1 = hw * 0.94, hd * 0.94
            bw2, bd2 = hw * 0.91, hd * 0.91
            kit.B(bm, sx_sk - bw1, sx_sk + bw1, yp, yp + h1, zc_sk - bd1, zc_sk + bd1, 3, bevel=0.014)
            kit.B(bm, sx_sk + ux_off - bw2, sx_sk + ux_off + bw2, yp + h1 + 0.004, yp + h1 + h2,
                  zc_sk + uz_off - bd2, zc_sk + uz_off + bd2, 3, bevel=0.014)
            kit.B(bm, sx_sk + ux_off - hw * 0.86, sx_sk + ux_off + hw * 0.86, yp + h1 + h2, yp + h1 + h2 + 0.012,
                  zc_sk + uz_off - hd * 0.86, zc_sk + uz_off + hd * 0.86, 1)
            yc1 = yp + h1 * 0.54
            yc2 = yp + h1 + 0.004 + h2 * 0.54
            if idx_sk == 0:
                # Front QC skid (x = 18.2):
                # Lower carton: Halvorsen BKT-160 shifted upper-left on -x; red PACKING LIST pouch on -z; blank +z.
                _add_label_quad(bm, sx_sk - bw1 - 0.004, yc1 + 0.035, zc_sk - 0.11, 0.25, 0.18, "-x", 5, 0, 0)
                add_pouch(sx_sk + 0.10, yc1 + 0.02, zc_sk - bd1 - 0.004, 0.22, 0.16, "-z")
                # Upper carton: amber WORK IN PROCESS / STAMP-084 portrait-ish lower-right on -x; blank -z; label on +z.
                _add_label_quad(bm, sx_sk + ux_off - bw2 - 0.004, yc2 - 0.02, zc_sk + uz_off + 0.14, 0.21, 0.21, "-x", 5, 1, 0)
                _add_label_quad(bm, sx_sk + ux_off - 0.08, yc2 + 0.01, zc_sk + uz_off + bd2 + 0.004, 0.24, 0.18, "+z", 5, 1, 0)
            else:
                # Rear QC skid (x = 19.8):
                # Lower carton: blank -x side; red-banner MIDWEST LUBE CO. supplier label on -z and +z.
                _add_label_quad(bm, sx_sk - 0.08, yc1 + 0.02, zc_sk - bd1 - 0.004, 0.27, 0.20, "-z", 5, 0, 1)
                _add_label_quad(bm, sx_sk + 0.06, yc1 + 0.01, zc_sk + bd1 + 0.004, 0.25, 0.19, "+z", 5, 0, 1)
                # Upper carton: navy-header MERIDIAN COIL tag on -x; small PACKING LIST pouch on -z; blank +z.
                _add_label_quad(bm, sx_sk + ux_off - bw2 - 0.004, yc2 + 0.03, zc_sk + uz_off - 0.07, 0.27, 0.19, "-x", 5, 1, 1)
                add_pouch(sx_sk + ux_off - 0.12, yc2 - 0.02, zc_sk + uz_off - bd2 - 0.004, 0.19, 0.14, "-z")

    ss = pc.bm_obj("plant_floor_staged_skids", staged_skids,
                   [m["paint"], m["paint"], m["steel"], m["shrink_wrap"], m["stamped_steel"], m["rack_labels"], m["packing_pouch"]],
                   parent=root, smooth_angle=30)
    kit.tint_mats(ss, [pc.hexc("#8f6e46"), pc.hexc("#a68458"), (0.24, 0.26, 0.29), (1.0, 1.0, 1.0), (0.82, 0.85, 0.88), (1.0, 1.0, 1.0), (1.0, 1.0, 1.0)])

    # ------------------------------------------------------------------
    # 3. 55-Gallon Hydraulic Oil & Stamping Lubricant Drum Spill-Containment Stations (2)
    # ------------------------------------------------------------------
    # Materials: 0 yellow spill pallet, 1 dark drain grate, 2 blue oil drum, 3 red lube drum,
    # 4 dark charcoal coolant drum, 5 steel hand pump & bungs & drip tray, 6 industrial_labels atlas.
    def drum_stations(bm):
        stations = [
            (22.8, -51.2, "-x"),    # East-north bay (clearly visible from main north aisle & Tim's angle)
            (-24.6, -33.2, "+x"),   # West bay beside decoiler & press feed
        ]
        for (sx_, sz_, face_ax) in stations:
            # High-visibility yellow polyethylene spill-containment pallet + dark drainage grate top.
            kit.B(bm, sx_ - 0.68, sx_ + 0.68, 0.0, 0.16, sz_ - 0.68, sz_ + 0.68, 0, bevel=0.012)
            kit.B(bm, sx_ - 0.62, sx_ + 0.62, 0.155, 0.172, sz_ - 0.62, sz_ + 0.62, 1)
            # Four 55-gallon ribbed steel drums in a 2x2 grid on the spill pallet.
            drum_defs = [
                (-0.32, -0.32, 2, 0, True),    # blue hydraulic oil + rotary hand pump
                (0.32, -0.32, 2, 0, False),    # blue hydraulic oil
                (-0.32, 0.32, 3, 1, False),    # red stamping lube
                (0.32, 0.32, 4, 1, False),     # dark charcoal coolant
            ]
            for (ox, oz, dmat, lbl_col, has_pump) in drum_defs:
                dx_, dz_ = sx_ + ox, sz_ + oz
                # Ribbed 55-gal closed-head drum body sitting on y = 0.172.
                gw.bm_lathe(bm, (dx_, 0.172, dz_), (0, 1, 0), [
                    (0.0, 0.0), (0.275, 0.0), (0.285, 0.015), (0.285, 0.28), (0.296, 0.295), (0.296, 0.315),
                    (0.285, 0.33), (0.285, 0.57), (0.296, 0.585), (0.296, 0.605), (0.285, 0.62), (0.285, 0.86),
                    (0.292, 0.875), (0.275, 0.88), (0.262, 0.865), (0.0, 0.865)
                ], mat=dmat, segs=24)
                # 2-inch and 3/4-inch steel top bungs.
                kit.C(bm, (dx_ + 0.12, 1.037, dz_), (dx_ + 0.12, 1.062, dz_), 0.032, 5, segs=10)
                kit.C(bm, (dx_ - 0.14, 1.037, dz_), (dx_ - 0.14, 1.058, dz_), 0.018, 5, segs=8)
                # Printed drum fluid label facing the aisle.
                if face_ax == "-x" and ox < 0:
                    _add_label_quad(bm, dx_ - 0.296, 0.62, dz_, 0.26, 0.24, "-x", 6, lbl_col, 0)
                elif face_ax == "+x" and ox > 0:
                    _add_label_quad(bm, dx_ + 0.296, 0.62, dz_, 0.26, 0.24, "+x", 6, lbl_col, 0)
                if has_pump:
                    # Vertical steel rotary hand pump + crank handle + curved spout + galvanized drip pan.
                    px_p = dx_ + 0.12
                    kit.C(bm, (px_p, 1.06, dz_), (px_p, 1.56, dz_), 0.018, 5, segs=10)
                    kit.C(bm, (px_p, 1.52, dz_ - 0.05), (px_p, 1.52, dz_ + 0.05), 0.068, 3, segs=14)
                    kit.C(bm, (px_p, 1.52, dz_ + 0.05), (px_p, 1.66, dz_ + 0.09), 0.010, 5, segs=6)
                    kit.C(bm, (px_p, 1.66, dz_ + 0.09), (px_p, 1.66, dz_ + 0.17), 0.014, 1, segs=8)
                    dir_s = -1.0 if face_ax == "-x" else 1.0
                    gw.bm_tube(bm, [(px_p, 1.52, dz_), (px_p + dir_s * 0.16, 1.54, dz_), (px_p + dir_s * 0.24, 1.38, dz_)], 0.013, mat=5, segs=6)
                    # Galvanized steel drip pan sitting on top of the drum rim under the spout.
                    kit.B(bm, dx_ - 0.16, dx_ + 0.16, 1.038, 1.078, dz_ - 0.14, dz_ + 0.14, 5)

    ds_obj = pc.bm_obj("plant_floor_drum_stations", drum_stations,
                       [m["guardy"], m["plastic"], m["paint"], m["paint"], m["paint"], m["steel"], m["ind_labels"]],
                       parent=root, smooth_angle=35)
    kit.tint_mats(ds_obj, [
        (1.0, 1.0, 1.0),       # 0 yellow spill-containment pallet
        (0.06, 0.065, 0.07),   # 1 dark grate & pump grip
        pc.hexc("#21538c"),    # 2 blue hydraulic oil drums
        pc.hexc("#b5281e"),    # 3 red stamping lube drums
        pc.hexc("#363b3f"),    # 4 dark charcoal coolant drum
        (0.70, 0.72, 0.74),    # 5 galvanized steel rotary pump, bungs & drip tray
        (1.0, 1.0, 1.0),       # 6 crisp fluid labels
    ])

    # ------------------------------------------------------------------
    # 4. QC Inspection Bench Station (near column (13, -46) facing Press 4)
    # ------------------------------------------------------------------
    # Materials: 0 bench industrial blue-gray steel, 1 hardwood top, 2 black granite surface plate,
    # 3 bright chrome gauge & fixtures, 4 stamped brackets, 5 red scrap/reject bin,
    # 6 clipboard QC sheet (ind_labels), 7 overhead glowing work lamp tube.
    def qc_bench(bm):
        qx, qz = 15.35, -46.0
        bw, bd, bh = 2.20, 0.94, 0.88
        x0, x1, z0, z1 = qx - bw * 0.5, qx + bw * 0.5, qz - bd * 0.5, qz + bd * 0.5
        # Heavy square-tube legs, cross stretchers, and steel lower shelf.
        for sx in (x0 + 0.05, x1 - 0.05):
            for sz in (z0 + 0.05, z1 - 0.05):
                kit.B(bm, sx - 0.032, sx + 0.032, 0.0, bh, sz - 0.032, sz + 0.032, 0)
                kit.B(bm, sx - 0.055, sx + 0.055, 0.0, 0.012, sz - 0.055, sz + 0.055, 0)
        kit.B(bm, x0 + 0.04, x1 - 0.04, 0.22, 0.26, z0 + 0.04, z1 - 0.04, 0)
        # Warm laminated butcher-block benchtop with explicit world-aligned UV mapping (staves along X, oil wear & scratches)
        tx0, tx1, tz0, tz1 = x0 - 0.02, x1 + 0.02, z0 - 0.02, z1 + 0.02
        before_top = len(bm.faces)
        kit.B(bm, tx0, tx1, bh, bh + 0.05, tz0, tz1, 1, bevel=0.008)
        uv_bb = bm.loops.layers.uv.verify()
        for f_bb in list(bm.faces)[before_top:]:
            for lp in f_bb.loops:
                co_b = lp.vert.co
                # Blender (x, y, z) -> glTF (x, z, -y)
                gx_b, gz_b = co_b.x, -co_b.y
                lp[uv_bb].uv = ((gx_b - tx0) / max(tx1 - tx0, 1e-4), (gz_b - tz0) / max(tz1 - tz0, 1e-4))
        yt = bh + 0.05
        # Dark polished black speckled Mitutoyo-style granite precision surface plate (left-center of bench).
        gx0, gx1, gz0, gz1 = qx - 0.92, qx - 0.02, qz - 0.30, qz + 0.30
        kit.B(bm, gx0, gx1, yt, yt + 0.085, gz0, gz1, 2, bevel=0.008, segs=2)
        # Subtle engraved brass Grade AA calibration plaque recessed on the front (+z) granite apron.
        kit.B(bm, gx0 + 0.06, gx0 + 0.20, yt + 0.024, yt + 0.056, gz1 - 0.002, gz1 + 0.004, 11, bevel=0.001)
        yg = yt + 0.085
        # Precision Mitutoyo-style beveled stainless-steel dial/vernier height gauge standing on the granite plate.
        hx_, hz_ = gx0 + 0.22, qz - 0.10
        # Sculpted contoured cast-iron horseshoe base with front finger-grip notches and precision lapped steel sole.
        kit.B(bm, hx_ - 0.072, hx_ + 0.072, yg, yg + 0.012, hz_ - 0.056, hz_ + 0.056, 3, bevel=0.002)
        kit.B(bm, hx_ - 0.068, hx_ + 0.068, yg + 0.012, yg + 0.054, hz_ - 0.052, hz_ + 0.052, 0, bevel=0.008, segs=2)
        kit.B(bm, hx_ - 0.048, hx_ + 0.048, yg + 0.054, yg + 0.068, hz_ - 0.036, hz_ + 0.036, 0, bevel=0.006, segs=2)
        # Twin beveled precision-ground stainless steel vernier guide columns + top tie bridge cap.
        for dx_col in (-0.014, 0.014):
            kit.B(bm, hx_ + dx_col - 0.007, hx_ + dx_col + 0.007, yg + 0.066, yg + 0.515, hz_ - 0.008, hz_ + 0.008, 3, bevel=0.0015)
        kit.B(bm, hx_ - 0.024, hx_ + 0.024, yg + 0.515, yg + 0.535, hz_ - 0.014, hz_ + 0.014, 0, bevel=0.003)
        # Beveled sliding metrology carriage block + knurled brass/steel feed handwheel + locking clamp screw.
        kit.B(bm, hx_ - 0.036, hx_ + 0.046, yg + 0.250, yg + 0.336, hz_ - 0.024, hz_ + 0.024, 0, bevel=0.005, segs=2)
        kit.C(bm, (hx_ - 0.036, yg + 0.293, hz_), (hx_ - 0.054, yg + 0.293, hz_), 0.022, 3, segs=16)  # knurled feed wheel
        kit.C(bm, (hx_ - 0.054, yg + 0.293, hz_), (hx_ - 0.060, yg + 0.293, hz_), 0.010, 11, segs=12) # brass hub cap
        kit.C(bm, (hx_ + 0.046, yg + 0.318, hz_), (hx_ + 0.062, yg + 0.318, hz_), 0.008, 11, segs=10) # lock thumbscrew
        # Circular precision dial indicator bezel + crisp UV-mapped white dial face with red pointer needle facing +z!
        kit.C(bm, (hx_ + 0.008, yg + 0.293, hz_ + 0.022), (hx_ + 0.008, yg + 0.293, hz_ + 0.042), 0.033, 3, segs=24)
        uv_q = bm.loops.layers.uv.verify()
        d_cx, d_cy, d_cz, d_r = hx_ + 0.008, yg + 0.293, hz_ + 0.0432, 0.0285
        d_vs = [bm.verts.new(gw.g2b(d_cx + d_r * math.cos(2.0 * math.pi * k / 24),
                                    d_cy + d_r * math.sin(2.0 * math.pi * k / 24), d_cz)) for k in range(24)]
        f_dg = bm.faces.new(d_vs)
        f_dg.material_index = 13
        f_dg.normal_update()
        if f_dg.normal.dot(Vector(gw.g2b(0.0, 0.0, 1.0))) < 0:
            f_dg.normal_flip()
        gw.keep_winding(bm, [f_dg])
        for lp in f_dg.loops:
            co_g = lp.vert.co
            dx_u = (co_g.x - d_cx) / d_r
            dy_v = (co_g.z - d_cy) / d_r
            lp[uv_q].uv = (0.5 + 0.49 * dx_u, 0.5 + 0.49 * dy_v)
        # Tapered beveled stainless-steel scriber clamp & carbide-tipped measuring blade projecting over the test bracket.
        kit.B(bm, hx_ + 0.036, hx_ + 0.145, yg + 0.278, yg + 0.296, hz_ - 0.009, hz_ + 0.009, 3, bevel=0.002)
        kit.B(bm, hx_ + 0.140, hx_ + 0.205, yg + 0.278, yg + 0.289, hz_ - 0.005, hz_ + 0.005, 3, bevel=0.001)
        kit.C(bm, (hx_ + 0.072, yg + 0.296, hz_), (hx_ + 0.072, yg + 0.312, hz_), 0.008, 11, segs=10)
        # Precision-machined Go/No-Go checking fixture (beveled stainless base, datum blocks, dowel pins & red toggle clamp).
        kit.B(bm, gx0 + 0.48, gx0 + 0.79, yg, yg + 0.028, qz - 0.16, qz + 0.08, 3, bevel=0.004, segs=2)
        for sx_d in (gx0 + 0.51, gx0 + 0.76):
            for sz_d in (qz - 0.13, qz + 0.05):
                kit.C(bm, (sx_d, yg + 0.028, sz_d), (sx_d, yg + 0.035, sz_d), 0.007, 0, segs=8)
        kit.B(bm, gx0 + 0.52, gx0 + 0.58, yg + 0.028, yg + 0.118, qz - 0.12, qz + 0.04, 0, bevel=0.004)
        for sz_p in (qz - 0.08, qz + 0.00):
            kit.C(bm, (gx0 + 0.65, yg + 0.028, sz_p), (gx0 + 0.65, yg + 0.088, sz_p), 0.009, 3, segs=12)
        # Red-handled Destaco-style toggle hold-down clamp on the Go/No-Go fixture.
        kit.B(bm, gx0 + 0.70, gx0 + 0.75, yg + 0.028, yg + 0.068, qz - 0.06, qz - 0.02, 3, bevel=0.002)
        kit.C(bm, (gx0 + 0.725, yg + 0.065, qz - 0.04), (gx0 + 0.755, yg + 0.135, qz - 0.04), 0.008, 5, segs=10)
        for k_b in range(3):
            bracket(bm, (gx0 + 0.42 + k_b * 0.18, yg + 0.004, qz + 0.18), (0.0, 0.0, 0.12 * (k_b - 1)))
        # Angled QC clipboard on the right side of the bench with crisp UV-mapped inspection log sheet.
        cx_c, cz_c = qx + 0.52, qz + 0.08
        kit.B(bm, cx_c - 0.15, cx_c + 0.15, yt, yt + 0.014, cz_c - 0.20, cz_c + 0.20, 14)
        kit.B(bm, cx_c - 0.07, cx_c + 0.07, yt + 0.014, yt + 0.032, cz_c - 0.19, cz_c - 0.14, 3)
        _uv_quad(bm, (cx_c - 0.13, yt + 0.016, cz_c + 0.17), (cx_c + 0.13, yt + 0.016, cz_c + 0.17),
                 (cx_c + 0.13, yt + 0.016, cz_c - 0.15), (cx_c - 0.13, yt + 0.016, cz_c - 0.15), 6, 0.5, 0.0, 1.0, 0.5)
        # Populate the lower QC bench shelf (y = 0.26) with authentic 1990s metrology gear:
        # wooden micrometer cases, steel gauge-block box, stacked inspection clipboards, and folded shop rags.
        ys = 0.26
        # Two varnished walnut/mahogany wooden micrometer cases with brass latches on the left side of the shelf.
        M1 = kit.Frame(qx - 0.72, qz + 0.06, 0.14)
        M1.box(bm, -0.15, 0.15, ys, ys + 0.058, -0.085, 0.085, 8, bevel=0.005)
        M1.box(bm, -0.152, 0.152, ys + 0.044, ys + 0.050, -0.087, 0.087, 0)
        for sx_c in (-0.08, 0.08):
            M1.box(bm, sx_c - 0.014, sx_c + 0.014, ys + 0.026, ys + 0.052, 0.084, 0.094, 11)
        M2 = kit.Frame(qx - 0.68, qz + 0.04, -0.08)
        M2.box(bm, -0.125, 0.125, ys + 0.058, ys + 0.106, -0.068, 0.068, 8, bevel=0.004)
        M2.box(bm, -0.014, 0.014, ys + 0.076, ys + 0.096, 0.067, 0.076, 11)
        # Third longer vernier caliper wood case tucked behind the micrometer stack.
        M3 = kit.Frame(qx - 0.56, qz - 0.20, 0.05)
        M3.box(bm, -0.22, 0.22, ys, ys + 0.044, -0.072, 0.072, 8, bevel=0.004)
        for sx_c in (-0.12, 0.12):
            M3.box(bm, sx_c - 0.012, sx_c + 0.012, ys + 0.016, ys + 0.038, 0.071, 0.080, 11)
        # Hinged industrial steel precision gauge-block box with chrome clasps (center-left of shelf).
        GB = kit.Frame(qx - 0.14, qz + 0.02, -0.16)
        GB.box(bm, -0.165, 0.165, ys, ys + 0.078, -0.115, 0.115, 0, bevel=0.006)
        GB.box(bm, -0.168, 0.168, ys + 0.056, ys + 0.064, -0.118, 0.118, 3)
        for sx_c in (-0.09, 0.09):
            GB.box(bm, sx_c - 0.015, sx_c + 0.015, ys + 0.036, ys + 0.070, 0.115, 0.126, 3)
        GB.box(bm, -0.055, 0.055, ys + 0.028, ys + 0.044, 0.116, 0.132, 3)
        # Stacked inspection clipboards & QC log pads (center-right of shelf).
        for k_cb, (ox_c, oz_c, ang_c) in enumerate(((0.34, 0.06, 0.06), (0.36, 0.04, -0.12), (0.33, 0.07, 0.18), (0.35, 0.05, -0.03))):
            CB = kit.Frame(qx + ox_c, qz + oz_c, ang_c)
            ycb = ys + k_cb * 0.020
            CB.box(bm, -0.135, 0.135, ycb, ycb + 0.011, -0.185, 0.185, 14, bevel=0.002)
            CB.box(bm, -0.115, 0.115, ycb + 0.011, ycb + 0.017, -0.155, 0.155, 10)
            CB.box(bm, -0.055, 0.055, ycb + 0.014, ycb + 0.026, -0.175, -0.135, 3)
        # Folded stack of blue & red cotton shop rags resting neatly on the right side of the lower shelf.
        for k_rg, (ox_r, oz_r, ang_r, mat_r) in enumerate(((0.76, 0.06, 0.12, 9), (0.78, 0.04, -0.18, 5), (0.75, 0.07, 0.05, 9), (0.77, -0.18, -0.26, 5))):
            RG = kit.Frame(qx + ox_r, qz + oz_r, ang_r)
            yrg = ys + (k_rg if k_rg < 3 else 0) * 0.026
            RG.box(bm, -0.125, 0.125, yrg, yrg + 0.025, -0.105, 0.105, mat_r, bevel=0.009, segs=2)

        # Realistic ribbed molded industrial HDPE red reject / scrap bin beside the right end of the QC bench.
        rx_, rz_ = x1 + 0.34, qz
        # Base pad + 4 molded corner scuff feet.
        kit.B(bm, rx_ - 0.225, rx_ + 0.225, 0.012, 0.048, rz_ - 0.265, rz_ + 0.265, 5, bevel=0.008)
        for sx_f in (-0.18, 0.18):
            for sz_f in (-0.22, 0.22):
                kit.B(bm, rx_ + sx_f - 0.045, rx_ + sx_f + 0.045, 0.0, 0.024, rz_ + sz_f - 0.045, rz_ + sz_f + 0.045, 5, bevel=0.004)
        # Hollow molded bin walls with beveled edges (open top for reject parts).
        kit.B(bm, rx_ - 0.235, rx_ + 0.235, 0.042, 0.56, rz_ - 0.275, rz_ - 0.242, 5, bevel=0.008)
        kit.B(bm, rx_ - 0.235, rx_ + 0.235, 0.042, 0.56, rz_ + 0.242, rz_ + 0.275, 5, bevel=0.008)
        kit.B(bm, rx_ - 0.235, rx_ - 0.202, 0.042, 0.56, rz_ - 0.245, rz_ + 0.245, 5, bevel=0.008)
        kit.B(bm, rx_ + 0.202, rx_ + 0.235, 0.042, 0.56, rz_ - 0.245, rz_ + 0.245, 5, bevel=0.008)
        # Exterior vertical structural ribs on all 4 sides + horizontal mid-band stiffening rib.
        for roff in (-0.15, -0.05, 0.05, 0.15):
            kit.B(bm, rx_ + roff - 0.011, rx_ + roff + 0.011, 0.07, 0.54, rz_ - 0.289, rz_ - 0.272, 5, bevel=0.003)
            kit.B(bm, rx_ + roff - 0.011, rx_ + roff + 0.011, 0.07, 0.54, rz_ + 0.272, rz_ + 0.289, 5, bevel=0.003)
        for roff in (-0.17, -0.06, 0.06, 0.17):
            kit.B(bm, rx_ - 0.249, rx_ - 0.232, 0.07, 0.54, rz_ + roff - 0.011, rz_ + roff + 0.011, 5, bevel=0.003)
            kit.B(bm, rx_ + 0.232, rx_ + 0.249, 0.07, 0.54, rz_ + roff - 0.011, rz_ + roff + 0.011, 5, bevel=0.003)
        kit.B(bm, rx_ - 0.252, rx_ + 0.252, 0.27, 0.305, rz_ - 0.292, rz_ - 0.272, 5, bevel=0.004)
        kit.B(bm, rx_ - 0.252, rx_ + 0.252, 0.27, 0.305, rz_ + 0.272, rz_ + 0.292, 5, bevel=0.004)
        kit.B(bm, rx_ - 0.252, rx_ - 0.232, 0.27, 0.305, rz_ - 0.292, rz_ + 0.292, 5, bevel=0.004)
        kit.B(bm, rx_ + 0.232, rx_ + 0.252, 0.27, 0.305, rz_ - 0.292, rz_ + 0.292, 5, bevel=0.004)
        # Heavy rolled open-top perimeter lip rim + molded side hand-grip handles.
        kit.B(bm, rx_ - 0.268, rx_ + 0.268, 0.545, 0.602, rz_ - 0.308, rz_ - 0.238, 5, bevel=0.010, segs=2)
        kit.B(bm, rx_ - 0.268, rx_ + 0.268, 0.545, 0.602, rz_ + 0.238, rz_ + 0.308, 5, bevel=0.010, segs=2)
        kit.B(bm, rx_ - 0.268, rx_ - 0.198, 0.545, 0.602, rz_ - 0.242, rz_ + 0.242, 5, bevel=0.010, segs=2)
        kit.B(bm, rx_ + 0.198, rx_ + 0.268, 0.545, 0.602, rz_ - 0.242, rz_ + 0.242, 5, bevel=0.010, segs=2)
        for sz_h in (-0.312, 0.312):
            kit.B(bm, rx_ - 0.11, rx_ + 0.11, 0.505, 0.548, rz_ + sz_h - 0.016, rz_ + sz_h + 0.016, 5, bevel=0.006)
        # Crisp white stenciled 'REJECT / SCRAP PARTS ONLY' label plates on the front (+z) and inspector (-x) faces.
        _uv_quad(bm, (rx_ - 0.16, 0.325, rz_ + 0.294), (rx_ + 0.16, 0.325, rz_ + 0.294),
                 (rx_ + 0.16, 0.495, rz_ + 0.294), (rx_ - 0.16, 0.495, rz_ + 0.294), 12)
        _uv_quad(bm, (rx_ - 0.254, 0.325, rz_ - 0.17), (rx_ - 0.254, 0.325, rz_ + 0.17),
                 (rx_ - 0.254, 0.495, rz_ + 0.17), (rx_ - 0.254, 0.495, rz_ - 0.17), 12)
        kit.B(bm, rx_ - 0.19, rx_ + 0.19, 0.05, 0.34, rz_ - 0.22, rz_ + 0.22, 4)
        for j_r in range(10):
            bracket(bm, (rx_ + ((j_r % 3) - 1) * 0.09, 0.36 + (j_r // 3) * 0.05, rz_ + ((j_r % 2) - 0.5) * 0.16), (0.3, 0.5, j_r * 1.1))
        # Overhead QC work-lamp gantry with bolted steel base mounting flanges & trapezoidal sheet-metal reflector hood.
        for sx in (x0 + 0.12, x1 - 0.12):
            # Heavy bolted steel mounting flange baseplate + welded collar + 4 hex lag bolts anchoring post to hardwood top.
            kit.B(bm, sx - 0.058, sx + 0.058, yt, yt + 0.012, z0 - 0.012, z0 + 0.092, 0, bevel=0.002)
            kit.B(bm, sx - 0.034, sx + 0.034, yt + 0.012, yt + 0.046, z0 + 0.008, z0 + 0.072, 0, bevel=0.002)
            for bx_f in (-0.040, 0.040):
                for bz_f in (-0.034, 0.034):
                    kit.C(bm, (sx + bx_f, yt + 0.012, z0 + 0.040 + bz_f), (sx + bx_f, yt + 0.020, z0 + 0.040 + bz_f), 0.0075, 3, segs=6)
            kit.B(bm, sx - 0.022, sx + 0.022, yt + 0.012, 2.28, z0 + 0.02, z0 + 0.06, 0)
            kit.B(bm, sx - 0.022, sx + 0.022, 2.24, 2.28, z0 + 0.04, qz + 0.12, 0)
            # Corner gusset brace at the upper gantry elbow.
            kit.B(bm, sx - 0.014, sx + 0.014, 2.185, 2.24, z0 + 0.06, z0 + 0.12, 0)
        # Sheet-metal reflector hood: top spine housing + flared angled front/rear baffle skirts + end caps + matte white interior.
        lx0, lx1 = x0 + 0.20, x1 - 0.20
        kit.B(bm, lx0, lx1, 2.22, 2.275, qz - 0.08, qz + 0.12, 0, bevel=0.005)
        # Flared glare-shielding side skirts along front (+z) and rear (-z) of the hood, plus dark end plates.
        for s_sk, z_in, z_out in ((-1, qz - 0.08, qz - 0.155), (1, qz + 0.12, qz + 0.195)):
            t_sk = 0.008
            # Outer dark hood face + inner bright white reflector face.
            if s_sk > 0:
                pc.bm_quad(bm, (lx0, 2.23, z_in), (lx1, 2.23, z_in), (lx1, 2.135, z_out), (lx0, 2.135, z_out), mat=0)
                pc.bm_quad(bm, (lx0, 2.135, z_out - t_sk), (lx1, 2.135, z_out - t_sk), (lx1, 2.225, z_in - t_sk), (lx0, 2.225, z_in - t_sk), mat=10)
            else:
                pc.bm_quad(bm, (lx1, 2.23, z_in), (lx0, 2.23, z_in), (lx0, 2.135, z_out), (lx1, 2.135, z_out), mat=0)
                pc.bm_quad(bm, (lx1, 2.135, z_out + t_sk), (lx0, 2.135, z_out + t_sk), (lx0, 2.225, z_in + t_sk), (lx1, 2.225, z_in + t_sk), mat=10)
        kit.B(bm, lx0 + 0.01, lx1 - 0.01, 2.212, 2.222, qz - 0.075, qz + 0.115, 10)  # white inner reflector ceiling
        for ex_h in (lx0, lx1 - 0.014):
            kit.B(bm, ex_h, ex_h + 0.014, 2.138, 2.275, qz - 0.155, qz + 0.195, 0)
        # Twin softly glowing cylindrical T12 fluorescent tubes tucked cleanly inside the hood + dark sockets.
        for tz_l in (qz - 0.025, qz + 0.065):
            kit.B(bm, lx0 + 0.02, lx0 + 0.065, 2.168, 2.215, tz_l - 0.018, tz_l + 0.018, 2)
            kit.B(bm, lx1 - 0.065, lx1 - 0.02, 2.168, 2.215, tz_l - 0.018, tz_l + 0.018, 2)
            kit.C(bm, (lx0 + 0.065, 2.185, tz_l), (lx1 - 0.065, 2.185, tz_l), 0.017, 7, segs=12)

    qc = pc.bm_obj("plant_floor_qc_bench", qc_bench,
                   [m["paint"], m["butcher_block"], m["granite"], m["precision_steel"], m["stamped_steel"], m["abs_plastic"],
                    m["ind_labels"], m["qc_lamp_tube"], m["paint"], m["office_fabric"], m["paper"], m["brass"], m["reject_bin_label"], m["dial_gauge"], m["paint"]],
                   parent=root, smooth_angle=35)
    kit.tint_mats(qc, [
        pc.hexc("#3a4b5a"),    # 0 bench frame, gauge-block box & lamp reflector hood
        (1.0, 1.0, 1.0),       # 1 laminated hardwood butcher-block top (full texture wear & grain)
        (1.0, 1.0, 1.0),       # 2 black speckled granite surface plate & lamp sockets
        (0.86, 0.88, 0.90),    # 3 precision brushed stainless gauge, fixture & clasps
        (0.84, 0.86, 0.90),    # 4 stamped steel brackets
        pc.hexc("#a8221b"),    # 5 ribbed molded crimson HDPE reject bin, clamp handle & red shop rags
        (1.0, 1.0, 1.0),       # 6 QC inspection log sheet
        (1.0, 1.0, 1.0),       # 7 softly glowing T12 fluorescent tubes
        pc.hexc("#5c361e"),    # 8 varnished walnut wooden micrometer cases
        pc.hexc("#2f4f6e"),    # 9 folded blue cotton shop rags
        pc.hexc("#e6e4dc"),    # 10 white reflector interior & clipboard paper sheets
        (1.0, 1.0, 1.0),       # 11 brass micrometer-case clasps, gauge knobs & Grade AA plaque
        (1.0, 1.0, 1.0),       # 12 crisp white-on-red REJECT / SCRAP bin stencil
        (1.0, 1.0, 1.0),       # 13 crisp white Mitutoyo dial gauge face
        pc.hexc("#9b794e"),    # 14 hardboard inspection clipboards
    ], grime=lambda q: 0.88 + 0.12 * np.clip(q[:, 1] / 0.65, 0.0, 1.0))

    # ------------------------------------------------------------------
    # 5. Self-Dumping Steel Scrap Hoppers behind Line 4 (filled with stamped skeleton scrap)
    # ------------------------------------------------------------------
    def scrap_hoppers(bm):
        hrng = np.random.default_rng(6607)
        for (hx_, hz_, yaw_h) in ((-10.8, -43.8, 0.08), (2.6, -43.8, -0.05), (10.6, -43.8, 0.10)):
            F = kit.Frame(hx_, hz_, yaw_h)
            # Forklift pocket base frame & rocker rails.
            F.box(bm, -0.58, 0.58, 0.0, 0.035, -0.46, 0.46, 1)
            for dz_p in (-0.30, 0.30):
                F.box(bm, -0.56, 0.56, 0.035, 0.14, dz_p - 0.11, dz_p + 0.11, 1)
                F.box(bm, -0.48, 0.48, 0.14, 0.24, dz_p - 0.04, dz_p + 0.04, 1)
            # Open-top self-dumping steel hopper body (4 hollow side walls + angled forward dump chute + 4 hollow rim rails).
            wt = 0.036
            F.box(bm, -0.54, 0.52, 0.24, 0.28, -0.45, 0.45, 0)                                 # bottom pan
            F.box(bm, -0.54, -0.54 + wt, 0.28, 0.98, -0.45, 0.45, 0)                           # rear wall
            F.box(bm, 0.48, 0.52, 0.28, 0.58, -0.45, 0.45, 0)                                  # lower front wall
            F.box(bm, 0.64, 0.68, 0.54, 0.98, -0.45, 0.45, 0)                                  # upper forward chute lip
            F.box(bm, 0.48, 0.68, 0.54, 0.58, -0.45, 0.45, 0)                                  # forward chute shelf
            for sz_w in (-0.45, 0.45 - wt):
                F.box(bm, -0.54, 0.52, 0.28, 0.98, sz_w, sz_w + wt, 0)
                F.box(bm, 0.48, 0.68, 0.54, 0.98, sz_w, sz_w + wt, 0)
            # Open perimeter rolled top rim lip & rear release handle lever.
            F.box(bm, -0.58, 0.70, 0.95, 1.01, -0.48, -0.42, 0)
            F.box(bm, -0.58, 0.70, 0.95, 1.01, 0.42, 0.48, 0)
            F.box(bm, -0.58, -0.50, 0.95, 1.01, -0.42, 0.42, 0)
            F.box(bm, 0.62, 0.70, 0.95, 1.01, -0.42, 0.42, 0)
            F.cyl(bm, (-0.56, 0.72, -0.35), (-0.72, 0.88, -0.35), 0.016, 1, segs=8)
            # Tangled pile of bright stamped steel scrap skeleton strips heaped inside the open hopper cavity.
            F.box(bm, -0.48, 0.58, 0.62, 0.84, -0.39, 0.39, 2)
            for _ in range(38):
                sx_ = float(hrng.uniform(-0.44, 0.56))
                sz_ = float(hrng.uniform(-0.36, 0.36))
                sy_ = float(hrng.uniform(0.84, 1.02))
                c_p = F.p(sx_, sy_, sz_)
                gw.bm_box(bm, c_p, (float(hrng.uniform(0.14, 0.32)), 0.005, float(hrng.uniform(0.05, 0.14))),
                          mat=2, rot=Euler(tuple(hrng.uniform(0.0, 6.28, 3))).to_matrix(), uv_scale=1.0)

    sh = pc.bm_obj("plant_floor_scrap_hoppers", scrap_hoppers, [m["paint"], m["steel"], m["stamped_steel"]], parent=root, smooth_angle=30)
    kit.tint_mats(sh, [pc.hexc("#2d5742"), (0.26, 0.28, 0.30), (0.80, 0.83, 0.86)],
                  grime=lambda q: 0.75 + 0.25 * np.clip(q[:, 1] / 1.0, 0.0, 1.0))

    # ------------------------------------------------------------------
    # 6. Column-Mounted Utilities: NEMA Disconnect Boxes, Conduit Drops, Blue Air Drops + Hose Reels, Fire Extinguishers
    # ------------------------------------------------------------------
    # Materials: 0 NEMA gray disconnect box, 1 galvanized conduit steel, 2 blue compressed-air pipe,
    # 3 yellow hose reel, 4 extinguisher glossy red, 5 brass fittings/valve, 6 black rubber hose, 7 ext label.
    def col_utilities(bm):
        for cx_ in (-13.0, 0.0, 13.0):
            for cz_ in (-26.0, -46.0):
                # Electrical NEMA disconnect box + vertical conduit drop on the east (+x) side of each column.
                kit.B(bm, cx_ + 0.18, cx_ + 0.32, 1.42, 1.90, cz_ - 0.14, cz_ + 0.14, 0, bevel=0.008)
                kit.B(bm, cx_ + 0.32, cx_ + 0.35, 1.62, 1.76, cz_ + 0.08, cz_ + 0.13, 3)  # yellow handle plate
                kit.B(bm, cx_ + 0.34, cx_ + 0.38, 1.66, 1.74, cz_ + 0.09, cz_ + 0.12, 4)  # red disconnect lever
                kit.C(bm, (cx_ + 0.24, 1.90, cz_ - 0.06), (cx_ + 0.24, 7.65, cz_ - 0.06), 0.020, 1, segs=8)
                kit.C(bm, (cx_ + 0.24, 1.90, cz_ + 0.06), (cx_ + 0.24, 7.65, cz_ + 0.06), 0.015, 1, segs=8)
                # Blue compressed-air drop pipe + brass regulator + yellow retractable hose reel on west (-x) side.
                kit.C(bm, (cx_ - 0.23, 1.32, cz_ + 0.04), (cx_ - 0.23, 6.85, cz_ + 0.04), 0.016, 2, segs=8)
                kit.B(bm, cx_ - 0.28, cx_ - 0.19, 1.46, 1.62, cz_ - 0.01, cz_ + 0.09, 5)
                kit.C(bm, (cx_ - 0.30, 2.08, cz_), (cx_ - 0.18, 2.08, cz_), 0.17, 3, segs=18)
                kit.C(bm, (cx_ - 0.31, 2.08, cz_), (cx_ - 0.17, 2.08, cz_), 0.05, 6, segs=12)
                gw.bm_tube(bm, [(cx_ - 0.24, 1.92, cz_ - 0.06), (cx_ - 0.26, 1.56, cz_ - 0.09), (cx_ - 0.24, 1.24, cz_ - 0.04)], 0.010, mat=6, segs=6)

        # Red fire extinguisher stations on 4 interior columns + East wall gap + North wall.
        ext_spots = [
            (-13.0, -26.0 + 0.26, "+z"),
            (13.0, -26.0 + 0.26, "+z"),
            (0.0, -46.0 + 0.26, "+z"),
            (13.0, -46.0 + 0.26, "+z"),
            (BX1 - 0.11, -43.7, "-x"),
            (4.7, BZ1 + 0.11, "+z"),
        ]
        for (ex_, ez_, dir_f) in ext_spots:
            # Red cylinder tank (y = 0.88..1.46), brass valve & squeeze lever, black rubber nozzle hose, white label.
            gw.bm_lathe(bm, (ex_, 0.88, ez_), (0, 1, 0), [
                (0.0, 0.0), (0.072, 0.0), (0.078, 0.03), (0.078, 0.44), (0.064, 0.51), (0.025, 0.54), (0.0, 0.54)
            ], mat=4, segs=18)
            kit.C(bm, (ex_, 1.42, ez_), (ex_, 1.50, ez_), 0.020, 5, segs=10)
            kit.B(bm, ex_ - 0.015, ex_ + 0.075, 1.49, 1.52, ez_ - 0.012, ez_ + 0.012, 5)
            kit.B(bm, ex_ - 0.015, ex_ + 0.070, 1.45, 1.47, ez_ - 0.010, ez_ + 0.010, 1)
            gw.bm_tube(bm, [(ex_, 1.46, ez_), (ex_ - 0.09, 1.38, ez_), (ex_ - 0.09, 1.00, ez_)], 0.011, mat=6, segs=6)
            # Crisp extinguisher label band on front of cylinder.
            if dir_f == "+z":
                _uv_quad(bm, (ex_ - 0.055, 1.02, ez_ + 0.080), (ex_ + 0.055, 1.02, ez_ + 0.080),
                         (ex_ + 0.055, 1.24, ez_ + 0.080), (ex_ - 0.055, 1.24, ez_ + 0.080), 7)
            else:
                _uv_quad(bm, (ex_ - 0.080, 1.02, ez_ - 0.055), (ex_ - 0.080, 1.02, ez_ + 0.055),
                         (ex_ - 0.080, 1.24, ez_ + 0.055), (ex_ - 0.080, 1.24, ez_ - 0.055), 7)

    cu = pc.bm_obj("plant_floor_column_utilities", col_utilities,
                   [m["paint"], m["steel"], m["paint"], m["guardy"], m["ext_red"], m["brass"], m["rubber_black"], m["ext_label"]],
                   parent=root, smooth_angle=35)
    kit.tint_mats(cu, [
        pc.hexc("#808582"),    # 0 NEMA gray disconnect box
        (0.62, 0.64, 0.66),    # 1 galvanized conduit
        pc.hexc("#2268a8"),    # 2 blue shop-air pipe
        (1.0, 1.0, 1.0),       # 3 yellow hose reel & handle plate
        (1.0, 1.0, 1.0),       # 4 glossy red extinguisher
        (1.0, 1.0, 1.0),       # 5 brass valve & regulator
        (1.0, 1.0, 1.0),       # 6 black rubber hose
        (1.0, 1.0, 1.0),       # 7 extinguisher label
    ])

    # ------------------------------------------------------------------
    # 7. Crisp 1990s OSHA & Plant Signage Plaques on Walls and Columns (2x4 atlas)
    # ------------------------------------------------------------------
    def osha_signs(bm):
        def place_sign(cx_, cy_, cz_, sw, sh, face_ax, col_i, row_i):
            u0, u1 = col_i * 0.5, (col_i + 1) * 0.5
            v1 = 1.0 - row_i * 0.25
            v0 = v1 - 0.25
            hw, hh = sw * 0.5, sh * 0.5
            t_b = 0.010
            if face_ax == "+z":
                kit.B(bm, cx_ - hw, cx_ + hw, cy_ - hh, cy_ + hh, cz_, cz_ + t_b, 0)
                _uv_quad(bm, (cx_ - hw, cy_ - hh, cz_ + t_b + 0.002), (cx_ + hw, cy_ - hh, cz_ + t_b + 0.002),
                         (cx_ + hw, cy_ + hh, cz_ + t_b + 0.002), (cx_ - hw, cy_ + hh, cz_ + t_b + 0.002), 1, u0, v0, u1, v1)
            elif face_ax == "-z":
                kit.B(bm, cx_ - hw, cx_ + hw, cy_ - hh, cy_ + hh, cz_ - t_b, cz_, 0)
                _uv_quad(bm, (cx_ + hw, cy_ - hh, cz_ - t_b - 0.002), (cx_ - hw, cy_ - hh, cz_ - t_b - 0.002),
                         (cx_ - hw, cy_ + hh, cz_ - t_b - 0.002), (cx_ + hw, cy_ + hh, cz_ - t_b - 0.002), 1, u0, v0, u1, v1)
            elif face_ax == "+x":
                kit.B(bm, cx_, cx_ + t_b, cy_ - hh, cy_ + hh, cz_ - hw, cz_ + hw, 0)
                _uv_quad(bm, (cx_ + t_b + 0.002, cy_ - hh, cz_ + hw), (cx_ + t_b + 0.002, cy_ - hh, cz_ - hw),
                         (cx_ + t_b + 0.002, cy_ + hh, cz_ - hw), (cx_ + t_b + 0.002, cy_ + hh, cz_ + hw), 1, u0, v0, u1, v1)
            else:  # "-x"
                kit.B(bm, cx_ - t_b, cx_, cy_ - hh, cy_ + hh, cz_ - hw, cz_ + hw, 0)
                _uv_quad(bm, (cx_ - t_b - 0.002, cy_ - hh, cz_ - hw), (cx_ - t_b - 0.002, cy_ - hh, cz_ + hw),
                         (cx_ - t_b - 0.002, cy_ + hh, cz_ + hw), (cx_ - t_b - 0.002, cy_ + hh, cz_ - hw), 1, u0, v0, u1, v1)

        # North wall large high-visibility department & bay headers (right in Tim's wide view!).
        place_sign(-6.6, 4.10, BZ1 + 0.02, 2.40, 1.15, "+z", 0, 2)   # DIE STORAGE (above die racks under crane)
        place_sign(-17.5, 4.10, BZ1 + 0.02, 1.80, 0.88, "+z", 0, 1)  # CAUTION FORKLIFT TRAFFIC
        place_sign(7.0, 3.85, BZ1 + 0.02, 2.10, 1.00, "+z", 1, 1)    # LINE 4 - STAMPING
        place_sign(4.7, 2.12, BZ1 + 0.02, 0.56, 0.34, "+z", 1, 3)    # FIRE EXTINGUISHER (north wall)
        # East wall signage (clearly visible from Press 4, Staging Bay, and north aisle).
        place_sign(BX1 - 0.02, 2.15, -43.7, 0.62, 0.36, "-x", 1, 3)  # FIRE EXTINGUISHER in rack gap
        place_sign(BX1 - 0.02, 3.85, -43.7, 1.65, 0.80, "-x", 0, 1)  # CAUTION FORKLIFT TRAFFIC
        place_sign(BX1 - 0.02, 2.05, -30.6, 1.10, 0.54, "-x", 1, 2)  # KEEP AISLE CLEAR near staging
        # West wall signage.
        place_sign(BX0 + 0.02, 3.85, -42.0, 1.80, 0.88, "+x", 0, 1)  # CAUTION FORKLIFT TRAFFIC
        place_sign(BX0 + 0.02, 3.85, -32.0, 1.60, 0.78, "+x", 0, 0)  # HEARING PROTECTION REQUIRED
        # South wall near entrance doors.
        place_sign(2.1, 2.05, BZ0 - 0.02, 0.92, 0.46, "-z", 1, 0)    # SAFETY GLASSES BEYOND THIS POINT
        # Interior column plaques (facing aisles & work zones).
        place_sign(-13.0, 2.15, -26.0 + 0.19, 0.54, 0.30, "+z", 1, 3)  # FIRE EXTINGUISHER
        place_sign(13.0, 2.15, -26.0 + 0.19, 0.54, 0.30, "+z", 1, 3)   # FIRE EXTINGUISHER
        place_sign(0.0, 2.15, -46.0 + 0.19, 0.54, 0.30, "+z", 1, 3)    # FIRE EXTINGUISHER
        place_sign(13.0, 2.15, -46.0 + 0.19, 0.54, 0.30, "+z", 1, 3)   # FIRE EXTINGUISHER
        place_sign(13.0, 2.65, -46.0 + 0.19, 0.72, 0.38, "+z", 0, 3)   # QUALITY CONTROL (right beside QC bench!)
        place_sign(0.0, 2.65, -46.0 + 0.19, 0.72, 0.38, "+z", 0, 1)    # CAUTION FORKLIFT TRAFFIC
        place_sign(0.0, 2.15, -26.0 + 0.19, 0.70, 0.36, "+z", 1, 0)    # SAFETY GLASSES BEYOND THIS POINT
        place_sign(-13.0, 2.65, -46.0 + 0.19, 0.72, 0.38, "+z", 1, 2)  # KEEP AISLE CLEAR

    os_obj = pc.bm_obj("plant_floor_osha_signs", osha_signs, [m["steel"], m["osha_signs"]], parent=root, smooth_angle=None)
    kit.tint_mats(os_obj, [(0.24, 0.25, 0.27), (1.0, 1.0, 1.0)])

    # ------------------------------------------------------------------
    # 8. Floor Weathering, Concrete Control Joints, Tire Scuffs, Anti-Fatigue Mats,
    #    Die-Change Hatching, Press 4 Pallet-Jack Parking Box & Staging Drop-Off Bay
    # ------------------------------------------------------------------
    # Materials: 0 dark saw-cut concrete joint, 1 forklift tire scuffs (alpha), 2 safety yellow paint,
    # 3 dark charcoal hazard stripe / rubber anti-fatigue mat, 4 STAGING floor stencil (alpha).
    def floor_weathering(bm):
        # Concrete expansion/control joint grid lines (4 m spacing across bay, skipping inside carpeted office).
        for xj in np.arange(-24.0, 25.0, 4.0):
            z_end = OFFICE[3] - 0.2 if xj >= OFFICE[0] - 0.2 else BZ0 - 0.1
            pc.bm_strip_on_ground(bm, (xj, BZ1 + 0.1), (xj, z_end), 0.018, 0.0025, mat=0)
        for zj in np.arange(-58.0, -17.0, 4.0):
            x_end = OFFICE[0] - 0.2 if zj >= OFFICE[3] - 0.2 else BX1 - 0.1
            pc.bm_strip_on_ground(bm, (BX0 + 0.1, zj), (x_end, zj), 0.018, 0.0025, mat=0)

        # Forklift rubber tire scuff strips along major traffic aisles (+y upward normal).
        def scuff_strip(x0, z0, x1, z1, width=1.15):
            dx_, dz_ = x1 - x0, z1 - z0
            ln = math.hypot(dx_, dz_)
            nx_, nz_ = dz_ / ln * width * 0.5, -dx_ / ln * width * 0.5
            y_s = 0.0032
            _uv_quad(bm, (x0 - nx_, y_s, z0 - nz_), (x1 - nx_, y_s, z1 - nz_),
                     (x1 + nx_, y_s, z1 + nz_), (x0 + nx_, y_s, z0 + nz_), 1)

        scuff_strip(-22.0, -40.8, 22.0, -40.8, 1.25)   # north main forklift aisle
        scuff_strip(-16.0, -47.8, 21.0, -47.8, 1.15)   # mid-north bay lane
        scuff_strip(-17.0, -29.6, 18.0, -29.6, 1.25)   # south main aisle
        scuff_strip(-18.6, -28.0, -18.6, -19.0, 1.10)  # west forklift patrol loop
        scuff_strip(20.2, -34.2, 22.8, -28.4, 0.95)    # Press 4 to Staging roll path

        # Yellow/black safety zone borders built with strictly non-overlapping flush-corner rectangles (zero corner Z-fight!).
        def safety_box(x0, x1, z0, z1, w_line=0.10, hatch_corners=False):
            y_l = 0.0052
            hw = w_line * 0.5
            # North & south horizontal bars span full outer width [x0 - hw, x1 + hw];
            # west & east vertical bars span strictly inner length [z0 + hw, z1 - hw] so corners never overlap!
            pc.bm_strip_on_ground(bm, (x0 - hw, z0), (x1 + hw, z0), w_line, y_l, mat=2)
            pc.bm_strip_on_ground(bm, (x0 - hw, z1), (x1 + hw, z1), w_line, y_l, mat=2)
            pc.bm_strip_on_ground(bm, (x0, z0 + hw), (x0, z1 - hw), w_line, y_l, mat=2)
            pc.bm_strip_on_ground(bm, (x1, z0 + hw), (x1, z1 - hw), w_line, y_l, mat=2)
            if hatch_corners:
                # Alternating black hash marks along the yellow border for classic industrial staging bay look.
                for tx in np.arange(x0 + 0.16, x1 - 0.12, 0.36):
                    pc.bm_strip_on_ground(bm, (tx, z0), (tx + 0.16, z0), w_line * 1.02, y_l + 0.0005, mat=3)
                    pc.bm_strip_on_ground(bm, (tx, z1), (tx + 0.16, z1), w_line * 1.02, y_l + 0.0005, mat=3)
                for tz in np.arange(z0 + 0.16, z1 - 0.12, 0.36):
                    pc.bm_strip_on_ground(bm, (x0, tz), (x0, tz + 0.16), w_line * 1.02, y_l + 0.0005, mat=3)
                    pc.bm_strip_on_ground(bm, (x1, tz), (x1, tz + 0.16), w_line * 1.02, y_l + 0.0005, mat=3)

        safety_box(-11.5, -1.5, -57.0, -54.0, w_line=0.11, hatch_corners=True)
        # Clear yellow-striped STAGING Drop-Off Bay (2.4 x 2.4 m, x in [21.6, 24.0], z in [-29.6, -27.2],
        # ~7.1 m southeast of Press 4's tub with straight roll path and direct view up to the 9:00 wall clock!).
        safety_box(21.6, 24.0, -29.6, -27.2, w_line=0.12, hatch_corners=True)
        # Crisp worn yellow STAGING stencil painted flat inside the bay (+y upward normal, readable facing east).
        _uv_quad(bm, (22.35, 0.0046, -29.25), (22.35, 0.0046, -27.55),
                 (23.15, 0.0046, -27.55), (23.15, 0.0046, -29.25), 4)
        # Clear dashed yellow outline for Press 4's interactive hand pallet jack parking spot (x in [19.2, 20.9], z in [-32.7, -31.0]).
        safety_box(19.2, 20.9, -32.7, -31.0, w_line=0.07, hatch_corners=False)

        # Dark ribbed anti-fatigue & oil-absorbent rubber runner mats beside Presses 1-4, QC bench, and north workbench.
        mats = [
            (-11.4, -10.1, LINE_Z + 1.55, LINE_Z + 2.35),
            (-3.9, -2.6, LINE_Z + 1.55, LINE_Z + 2.35),
            (3.6, 4.9, LINE_Z + 1.55, LINE_Z + 2.35),
            (11.1, 12.4, LINE_Z + 1.55, LINE_Z + 2.35),
            (14.35, 16.35, -45.42, -44.72),
            (5.6, 8.2, BZ1 + 1.08, BZ1 + 1.75),
        ]
        for (mx0, mx1, mz0, mz1) in mats:
            kit.B(bm, mx0, mx1, 0.0, 0.015, mz0, mz1, 3, bevel=0.005)

    fw = pc.bm_obj("plant_floor_floor_weathering", floor_weathering,
                   [m["paint"], m["tire_scuffs"], m["paint"], m["rubber_black"], m["staging_stencil"]],
                   parent=root, smooth_angle=None)
    kit.tint_mats(fw, [(0.16, 0.16, 0.15), (1.0, 1.0, 1.0), pe.C["yellow"], (1.0, 1.0, 1.0), (1.0, 1.0, 1.0)])
    # Marker for the Staging Drop-Off Bay center (facing +x toward the wall clock!).
    pc.marker("plant_floor_staging_bay", (22.8, 0.0, -28.4), -90.0, parent=root,
              extras={"note": "Staging Drop-Off Bay southeast of Press 4, facing the east wall clock"})

    # ------------------------------------------------------------------
    # 9. Large High-Contrast Round Industrial Factory Wall Clock (showing exact 9:00)
    #    Mounted on the east wall at (25.92, 3.45, -28.4), facing -x directly toward Staging Bay.
    # ------------------------------------------------------------------
    ck_x, ck_y, ck_z = BX1 - 0.02, 3.45, -28.4
    ck_r = 0.37

    def wall_clock(bm):
        # Deep dark-charcoal spun-steel bezel drum + inner chrome trim ring.
        gw.bm_lathe(bm, (ck_x, ck_y, ck_z), (-1, 0, 0), [
            (0.0, 0.0), (ck_r + 0.025, 0.0), (ck_r + 0.025, 0.095), (ck_r + 0.010, 0.112),
            (ck_r - 0.012, 0.112), (ck_r - 0.012, 0.088), (0.0, 0.088)
        ], mat=0, segs=36)
        gw.bm_lathe(bm, (ck_x - 0.090, ck_y, ck_z), (-1, 0, 0), [
            (ck_r - 0.018, 0.0), (ck_r - 0.002, 0.0), (ck_r - 0.002, 0.018), (ck_r - 0.018, 0.018), (ck_r - 0.018, 0.0)
        ], mat=1, segs=36)
        # Crisp UV-mapped 36-sided circular clock dial inset cleanly inside the chrome ring (facing -x, non-mirrored:
        # looking east toward +x, left is -z (9 o'clock), right is +z (3 o'clock), up is +y (12 o'clock)).
        r_d = ck_r - 0.014
        xf = ck_x - 0.092
        uv = bm.loops.layers.uv.verify()
        segs_d = 36
        verts_d = [bm.verts.new(gw.g2b(xf, ck_y + r_d * math.sin(a), ck_z + r_d * math.cos(a)))
                   for a in (k * 2.0 * math.pi / segs_d for k in range(segs_d))]
        f_dial = bm.faces.new(verts_d)
        f_dial.material_index = 2
        for k, lp in enumerate(f_dial.loops):
            a = k * 2.0 * math.pi / segs_d
            lp[uv].uv = (0.5 + 0.485 * math.cos(a), 0.5 + 0.485 * math.sin(a))

    wc_obj = pc.bm_obj("plant_floor_wall_clock", wall_clock, [m["paint"], m["steel"], m["wall_clock_face"]], parent=root, smooth_angle=35)
    kit.tint_mats(wc_obj, [(0.11, 0.12, 0.13), (0.76, 0.78, 0.80), (1.0, 1.0, 1.0)])

    # Clock hands set to exact 9:00: bold black hour hand straight left (-z), bold black minute hand straight up (+y),
    # slender red second hand straight up (+y), and central dark boss.
    def wall_clock_hands(bm):
        xh = ck_x - 0.100
        # Hour hand pointing straight left (-z, 9 o'clock): length 0.19 m + counterweight tail +z.
        kit.B(bm, xh - 0.005, xh + 0.002, ck_y - 0.016, ck_y + 0.016, ck_z - 0.195, ck_z + 0.045, 0)
        # Minute hand pointing straight up (+y, 12 o'clock): length 0.275 m + counterweight tail -y.
        kit.B(bm, xh - 0.008, xh - 0.002, ck_y - 0.055, ck_y + 0.278, ck_z - 0.011, ck_z + 0.011, 0)
        # Slender red sweep second hand at 12 o'clock + central cap nut.
        kit.B(bm, xh - 0.012, xh - 0.008, ck_y - 0.068, ck_y + 0.295, ck_z - 0.004, ck_z + 0.004, 1)
        kit.C(bm, (xh + 0.004, ck_y, ck_z), (xh - 0.016, ck_y, ck_z), 0.020, 0, segs=14)

    wch = pc.bm_obj("plant_floor_wall_clock_hands", wall_clock_hands, [m["plastic"], m["ext_red"]], parent=root, smooth_angle=None)
    kit.tint_mats(wch, [(0.02, 0.02, 0.025), (1.0, 1.0, 1.0)])

    # ------------------------------------------------------------------
    # 9b. Staging East-Wall Dressing Right of the Wall Clock (x = BX1 = 26.0, z = -26.0 & -23.8, y >= 1.18):
    #     1) Framed industrial OSHA/Shipping 'STAGING BAY B' placard board on the cinderblock wall
    #     2) Recessed-style glossy red industrial FIRE HOSE cabinet with glass window, coiled canvas hose,
    #        brass angle valve/nozzle, chrome handle, vertical fire-main standpipe & red alarm gong above.
    #     Strictly flush on the wall (depth <= 0.16 m, y >= 1.18 m), zero collision footprint impact.
    # ------------------------------------------------------------------
    def staging_wall_fixtures(bm):
        # mat 0: glossy safety-red cabinet & alarm gong, mat 1: brushed steel trim/frame/standpipe,
        # mat 2: staging placard graphic, mat 3: clear glass door pane, mat 4: dark cabinet interior,
        # mat 5: coiled canvas fire hose, mat 6: brass valve & nozzle
        xw = BX1
        uv = bm.loops.layers.uv.verify()

        # 1. Framed STAGING BAY B industrial placard at z = -26.05, y = 1.66..2.36 (right of clock, left of fire cabinet).
        pz, py0, py1, pw = -26.05, 1.66, 2.36, 0.94
        kit.B(bm, xw - 0.032, xw, py0 - 0.032, py1 + 0.032, pz - pw * 0.5 - 0.032, pz + pw * 0.5 + 0.032, 1, bevel=0.004, segs=1)
        f_pl = pc.bm_quad(bm, (xw - 0.034, py0, pz - pw * 0.5), (xw - 0.034, py0, pz + pw * 0.5),
                          (xw - 0.034, py1, pz + pw * 0.5), (xw - 0.034, py1, pz - pw * 0.5), mat=2)
        for lp, (uu, vv) in zip(f_pl.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            lp[uv].uv = (uu, vv)

        # 2. Industrial red FIRE HOSE cabinet at z = -23.85, y = 1.18..2.02 (0.68 m wide, 0.16 m deep).
        fz, fy0, fy1, fw_h = -23.85, 1.18, 2.02, 0.68
        # Open-front red steel cabinet perimeter walls (top, bottom, left, right) + recessed dark interior backplate
        # so the glass window opening is genuinely hollow and reveals the coiled cream canvas hose + brass valve inside!
        kit.B(bm, xw - 0.150, xw, fy1 - 0.04, fy1, fz - fw_h * 0.5, fz + fw_h * 0.5, 0, bevel=0.004, segs=1)
        kit.B(bm, xw - 0.150, xw, fy0, fy0 + 0.04, fz - fw_h * 0.5, fz + fw_h * 0.5, 0, bevel=0.004, segs=1)
        for s_w in (-1, 1):
            kit.B(bm, xw - 0.150, xw, fy0, fy1, fz + s_w * (fw_h * 0.5 - 0.025) - 0.025, fz + s_w * (fw_h * 0.5 - 0.025) + 0.025, 0, bevel=0.004, segs=1)
        # Recessed dark interior backplate behind the coiled fire hose (x = xw - 0.032..xw).
        kit.B(bm, xw - 0.032, xw, fy0 + 0.035, fy1 - 0.035, fz - fw_h * 0.5 + 0.035, fz + fw_h * 0.5 - 0.035, 4)
        # Outer red wall-trim bezel perimeter + hinged door stiles & rails framing the open glass window.
        kit.B(bm, xw - 0.164, xw - 0.146, fy1 - 0.15, fy1 + 0.02, fz - fw_h * 0.5 - 0.02, fz + fw_h * 0.5 + 0.02, 0, bevel=0.003, segs=1)
        kit.B(bm, xw - 0.164, xw - 0.146, fy0 - 0.02, fy0 + 0.095, fz - fw_h * 0.5 - 0.02, fz + fw_h * 0.5 + 0.02, 0, bevel=0.003, segs=1)
        for s_d in (-1, 1):
            kit.B(bm, xw - 0.164, xw - 0.146, fy0 + 0.095, fy1 - 0.15, fz + s_d * 0.300 - 0.060, fz + s_d * 0.300 + 0.060, 0, bevel=0.003, segs=1)
        # Chrome T-handle latch on the right stile + twin piano hinges on the left stile.
        kit.B(bm, xw - 0.190, xw - 0.164, 1.54, 1.66, fz + 0.285, fz + 0.305, 1, bevel=0.003, segs=1)
        for yh_c in (fy0 + 0.18, fy1 - 0.20):
            kit.C(bm, (xw - 0.158, yh_c - 0.04, fz - fw_h * 0.5 - 0.008), (xw - 0.158, yh_c + 0.04, fz - fw_h * 0.5 - 0.008), 0.008, 1, segs=8)
        # Coiled flat-folded cream canvas fire hose loops + brass angle valve + brass nozzle visible behind clear glass!
        for k_h in range(6):
            zh_loop = fz - 0.17 + k_h * 0.054
            kit.B(bm, xw - 0.125, xw - 0.048, fy0 + 0.14, fy1 - 0.22, zh_loop - 0.016, zh_loop + 0.016, 5, bevel=0.006, segs=1)
        # Brass standpipe angle valve + red handwheel + brass spray nozzle tucked on right interior side.
        kit.C(bm, (xw - 0.090, fy1 - 0.26, fz + 0.17), (xw - 0.090, fy1 - 0.16, fz + 0.17), 0.026, 6, segs=12)
        kit.C(bm, (xw - 0.115, fy1 - 0.23, fz + 0.17), (xw - 0.128, fy1 - 0.23, fz + 0.17), 0.046, 0, segs=14)
        kit.C(bm, (xw - 0.095, fy0 + 0.18, fz + 0.19), (xw - 0.095, fy0 + 0.38, fz + 0.19), 0.018, 6, segs=12, r2=0.010)
        # Recessed clear glass pane inside the cabinet door frame.
        pc.bm_quad(bm, (xw - 0.152, fy0 + 0.095, fz - 0.252), (xw - 0.152, fy0 + 0.095, fz + 0.252),
                   (xw - 0.152, fy1 - 0.15, fz + 0.252), (xw - 0.152, fy1 - 0.15, fz - 0.252), mat=3)
        # Vertical painted red fire-main standpipe rising above the cabinet + overhead red 10-inch fire alarm bell!
        kit.C(bm, (xw - 0.075, fy1, fz + 0.16), (xw - 0.075, 5.45, fz + 0.16), 0.036, 0, segs=14)
        for yp_cl in (2.55, 3.65, 4.75):
            kit.B(bm, xw - 0.115, xw, yp_cl - 0.025, yp_cl + 0.025, fz + 0.11, fz + 0.21, 1)
        # Industrial 10-inch red fire alarm bell at y = 2.95 beside the standpipe.
        kit.C(bm, (xw, 2.95, fz - 0.10), (xw - 0.04, 2.95, fz - 0.10), 0.055, 1, segs=12)
        kit.C(bm, (xw - 0.035, 2.95, fz - 0.10), (xw - 0.095, 2.95, fz - 0.10), 0.135, 0, segs=22, r2=0.115)
        kit.C(bm, (xw - 0.095, 2.95, fz - 0.10), (xw - 0.112, 2.95, fz - 0.10), 0.022, 1, segs=12)

    swf = pc.bm_obj("plant_floor_staging_wall_fixtures", staging_wall_fixtures,
                    [m["ext_red"], m["steel"], m["staging_placard"], m["glass"], m["plastic"], m["paper"], m["brass"]],
                    parent=root, smooth_angle=35)
    kit.tint_mats(swf, [
        (1.0, 1.0, 1.0),          # 0 glossy safety-red fire cabinet & standpipe
        (0.68, 0.70, 0.72),       # 1 brushed steel frame, chrome latch & standpipe clamps
        (1.0, 1.0, 1.0),          # 2 STAGING BAY B industrial placard
        (1.0, 1.0, 1.0),          # 3 clear cabinet window glazing
        (0.06, 0.065, 0.07),      # 4 dark interior cabinet backing
        pc.hexc("#dfd7c2"),       # 5 coiled cream canvas fire hose
        (1.0, 1.0, 1.0),          # 6 brass angle valve & nozzle
    ])
    # Bold white FIRE HOSE stencil lettering across the top red header rail of the cabinet (facing -x).
    fh_txt = pc.text_object("plant_floor_fire_hose_text", "FIRE HOSE", 0.072, m["plastic"],
                            (BX1 - 0.168, 1.915, -23.85), (0, 0, 1), (0, 1, 0), depth=0.002, parent=root, max_width=0.58)
    pc.tint(fh_txt, (0.95, 0.95, 0.92))

    # ------------------------------------------------------------------
    # 9. Stamping-Plant Aisle Density: banded cold-rolled steel coils on hardwood dunnage blocks,
    #    galvanized drip oil pans, stacked returnable wire mesh baskets, and yellow safety bollards
    #    filling the bare gray concrete stretches left of Press 4 and right of mezzanine while keeping
    #    player, forklift (x in [-21, -16.5], z in [-29, -18]), pallet-jack, and all-hands corridors 100% clear!
    # ------------------------------------------------------------------
    # Materials: 0 brushed steel (coils, drip pans, basket frames), 1 dark steel straps / oil sheen / bases,
    # 2 oak hardwood dunnage blocks, 3 concentric coil ends, 4 safety-yellow bollards, 5 stamped steel parts inside baskets.
    aisle_coils = [
        (3.8, -26.2, 0.62),     # Column-line coil staging island left of Press 4 (seen in 12 & 22)
        (5.6, -26.2, 0.56),
        (-8.4, -26.2, 0.60),    # West-center column-line coil staging (well east of forklift patrol x < -16.5)
        (-6.5, -26.2, 0.54),
        (16.6, -18.0, 0.58),    # South-east pocket right of mezzanine (seen in 15 & 22, clear of office & crowd)
    ]
    aisle_baskets = [
        (8.2, -26.2, 0.0), (8.2, -26.2, 0.95),  # 2-high returnable wire mesh basket stack left of Press 4 (flush seated)
        (9.6, -26.2, 0.0),                       # single returnable wire mesh basket beside stack
        (16.7, -19.55, 0.0), (16.7, -19.55, 0.95),  # 2-high basket stack right of mezzanine (flush seated, zero gap)
    ]
    aisle_bollards = [
        (2.55, -26.2), (10.75, -26.2),          # flanking the east-center column-line staging island
        (-9.55, -26.2), (-5.35, -26.2),         # flanking the west-center column-line staging island
        (18.12, -20.85), (18.92, -20.85),       # protecting mezzanine front columns (clear of office door at 22.0,-19.8)
    ]
    aisle_drip_pans = [
        (11.5, -33.25, 1.35, 0.65),             # galvanized drip oil pan right in front of Press 4 bed
        (4.0, -33.25, 1.35, 0.65),              # galvanized drip oil pan in front of Press 3 bed
        (3.8, -26.2, 0.95, 1.15),               # oil catch tray under staged coil 1
        (5.6, -26.2, 0.90, 1.15),               # oil catch tray under staged coil 2
        (16.6, -18.0, 0.92, 1.15),              # oil catch tray under mezzanine-flank coil
    ]

    def aisle_density(bm):
        # 1. Galvanized sheet-metal drip oil pans with dark shimmering stamping-oil pool inside.
        for (px_d, pz_d, pw_d, pd_d) in aisle_drip_pans:
            hw_d, hd_d = pw_d * 0.5, pd_d * 0.5
            kit.B(bm, px_d - hw_d, px_d + hw_d, 0.0, 0.010, pz_d - hd_d, pz_d + hd_d, 0)
            for (xa, xb, za, zb) in (
                (px_d - hw_d, px_d + hw_d, pz_d - hd_d, pz_d - hd_d + 0.018),
                (px_d - hw_d, px_d + hw_d, pz_d + hd_d - 0.018, pz_d + hd_d),
                (px_d - hw_d, px_d - hw_d + 0.018, pz_d - hd_d, pz_d + hd_d),
                (px_d + hw_d - 0.018, px_d + hw_d, pz_d - hd_d, pz_d + hd_d),
            ):
                kit.B(bm, xa, xb, 0.010, 0.042, za, zb, 0)
            kit.B(bm, px_d - hw_d + 0.022, px_d + hw_d - 0.022, 0.010, 0.017, pz_d - hd_d + 0.022, pz_d + hd_d - 0.022, 1)

        # 2. Banded cold-rolled steel coils resting on notched hardwood oak 4x4 dunnage blocks.
        for (cx_, cz_, cw) in aisle_coils:
            # Pair of notched hardwood oak chock timbers + steel cross tie strap underneath.
            for dz_c in (-0.44, 0.44):
                kit.B(bm, cx_ - cw * 0.56, cx_ + cw * 0.56, 0.018, 0.168, cz_ + dz_c - 0.11, cz_ + dz_c + 0.11, 2, bevel=0.006)
            kit.B(bm, cx_ - cw * 0.58, cx_ + cw * 0.58, 0.018, 0.042, cz_ - 0.56, cz_ + 0.56, 1)
            kit.coil(bm, cx_, 0.84, cz_, 0.30, 0.74, cw, axis="x", mat_body=0, mat_band=1, mat_end=3)

        # 3. Stacked returnable steel wire mesh baskets filled with nested stamped L-brackets strictly inside the wire cage.
        ad_rng = np.random.default_rng(7719)
        for (bx_, bz_, by0) in aisle_baskets:
            kit.wire_basket(bm, bx_, by0, bz_, w=1.18, d=0.98, h=0.85)
            # Solid settled lower bed + tightly contained heaped stamped brackets resting directly on top (zero protruding scrap!).
            kit.B(bm, bx_ - 0.50, bx_ + 0.50, by0 + 0.12, by0 + 0.48, bz_ - 0.40, bz_ + 0.40, 5)
            for _ in range(36):
                ox = float(ad_rng.uniform(-0.34, 0.34))
                oz = float(ad_rng.uniform(-0.26, 0.26))
                bracket(bm, (bx_ + ox, by0 + 0.49 + float(ad_rng.uniform(0.0, 0.18)), bz_ + oz),
                        (float(ad_rng.uniform(-0.28, 0.28)), float(ad_rng.uniform(-0.28, 0.28)), float(ad_rng.uniform(0.0, 6.28))))

        # 4. Yellow concrete-filled steel safety pipe bollards with bolted baseplates & domed yellow caps.
        for (blx, blz) in aisle_bollards:
            kit.B(bm, blx - 0.135, blx + 0.135, 0.0, 0.018, blz - 0.135, blz + 0.135, 1, bevel=0.003)
            for sx_b in (-0.095, 0.095):
                for sz_b in (-0.095, 0.095):
                    kit.C(bm, (blx + sx_b, 0.018, blz + sz_b), (blx + sx_b, 0.032, blz + sz_b), 0.011, 0, segs=6)
            gw.bm_lathe(bm, (blx, 0.018, blz), (0, 1, 0), [
                (0.0, 0.0), (0.072, 0.0), (0.072, 0.96), (0.068, 1.00), (0.048, 1.035), (0.0, 1.045),
            ], mat=4, segs=18)
            # Black top reflective-style hazard collar band near bollard crown.
            kit.C(bm, (blx, 0.80, blz), (blx, 0.90, blz), 0.0745, 1, segs=18)

    ad_obj = pc.bm_obj("plant_floor_aisle_density", aisle_density,
                       [m["precision_steel"], m["plastic"], m["paint"], m["coil_end"], m["guardy"], m["stamped_steel"]],
                       parent=root, smooth_angle=35)
    kit.tint_mats(ad_obj, [
        (0.56, 0.58, 0.60),    # 0 steel coils, galvanized drip pans & wire basket frames
        (0.08, 0.09, 0.10),    # 1 dark coil straps, oil pool, bollard baseplates & collar bands
        pc.hexc("#8c6b43"),    # 2 hardwood oak dunnage blocks
        (0.94, 0.96, 0.98),    # 3 concentric steel coil wrap ends
        (1.0, 1.0, 1.0),       # 4 high-vis safety yellow pipe bollards
        (0.80, 0.83, 0.86),    # 5 stamped steel brackets inside baskets
    ], grime=lambda q: 0.78 + 0.22 * np.clip(q[:, 1] / 0.9, 0.0, 1.0))

    def aisle_basket_mesh(bm):
        q = []
        for (bx_, bz_, by0) in aisle_baskets:
            a, b, c, d = bx_ - 0.59, bx_ + 0.59, bz_ - 0.49, bz_ + 0.49
            y1, y2 = by0 + 0.11, by0 + 0.95
            q += [((a, y1, c), (b, y1, c), (b, y2, c), (a, y2, c)), ((a, y1, d), (b, y1, d), (b, y2, d), (a, y2, d)),
                  ((a, y1, c), (a, y1, d), (a, y2, d), (a, y2, c)), ((b, y1, c), (b, y1, d), (b, y2, d), (b, y2, c))]
        mesh_quads(bm, q, cell=0.3)

    abm = pc.bm_obj("plant_floor_aisle_basket_mesh", aisle_basket_mesh, [m["mesh"]], parent=root, smooth_angle=None)
    pc.tint(abm, (0.36, 0.37, 0.38))

    # ------------------------------------------------------------------
    # 10. Under-Mezzanine Concrete Bay Dressing (x in [18.90, 21.65], z in [-17.95, -16.40]):
    #     Yellow 2-drum spill containment pallet with oil/lube drums & rotary hand pump,
    #     lived-in rolling red 2-tier maintenance cart with parts bin & oil can, and
    #     wall-hung coiled pneumatic air hose + air drop regulator on the south CMU wall.
    #     Stays >= 1.35 m clear of dale_start (21.2, -19.4) and office doorway (22.0, -19.7),
    #     and >= 2.5 m clear of all 7 prologue patrol/walkout coordinates!
    # ------------------------------------------------------------------
    # Materials: 0 yellow spill pallet & safety hose, 1 dark rubber/grate/casters, 2 blue oil drum & parts tote,
    # 3 red maintenance cart / lube drum / rag, 4 galvanized steel pump / air drop / trays, 5 industrial_labels atlas.
    def mezz_bay_dressing(bm):
        # A. Yellow 2-drum polyethylene spill containment pallet + dark drain grate at (19.65, -17.15).
        sx_m, sz_m = 19.65, -17.15
        kit.B(bm, sx_m - 0.68, sx_m + 0.68, 0.0, 0.16, sz_m - 0.39, sz_m + 0.39, 0, bevel=0.012)
        kit.B(bm, sx_m - 0.62, sx_m + 0.62, 0.155, 0.172, sz_m - 0.33, sz_m + 0.33, 1)
        # Two ribbed 55-gallon drums (west: blue hydraulic oil + rotary hand pump; east: red stamping lube).
        for (ox, dmat, lbl_col, has_pump) in ((-0.33, 2, 0, True), (0.33, 3, 1, False)):
            dx_m, dz_m = sx_m + ox, sz_m
            gw.bm_lathe(bm, (dx_m, 0.172, dz_m), (0, 1, 0), [
                (0.0, 0.0), (0.272, 0.0), (0.282, 0.015), (0.282, 0.28), (0.294, 0.295), (0.294, 0.315),
                (0.282, 0.33), (0.282, 0.57), (0.294, 0.585), (0.294, 0.605), (0.282, 0.62), (0.282, 0.86),
                (0.290, 0.875), (0.272, 0.88), (0.260, 0.865), (0.0, 0.865)
            ], mat=dmat, segs=22)
            kit.C(bm, (dx_m + 0.11, 1.037, dz_m), (dx_m + 0.11, 1.062, dz_m), 0.030, 4, segs=10)
            kit.C(bm, (dx_m - 0.13, 1.037, dz_m), (dx_m - 0.13, 1.058, dz_m), 0.018, 4, segs=8)
            _add_label_quad(bm, dx_m, 0.62, dz_m - 0.296, 0.26, 0.24, "-z", 5, lbl_col, 0)
            if has_pump:
                px_p = dx_m + 0.11
                kit.C(bm, (px_p, 1.06, dz_m), (px_p, 1.56, dz_m), 0.018, 4, segs=10)
                kit.C(bm, (px_p, 1.52, dz_m - 0.045), (px_p, 1.52, dz_m + 0.045), 0.065, 3, segs=14)
                kit.C(bm, (px_p + 0.05, 1.52, dz_m), (px_p + 0.09, 1.65, dz_m), 0.010, 4, segs=6)
                kit.C(bm, (px_p + 0.09, 1.65, dz_m), (px_p + 0.17, 1.65, dz_m), 0.014, 1, segs=8)
                gw.bm_tube(bm, [(px_p, 1.52, dz_m), (px_p, 1.54, dz_m - 0.16), (px_p, 1.38, dz_m - 0.24)], 0.013, mat=4, segs=6)
                kit.B(bm, dx_m - 0.15, dx_m + 0.15, 1.038, 1.076, dz_m - 0.14, dz_m + 0.14, 4)

        # B. Lived-in rolling 2-tier red steel maintenance cart tucked beside the spill pallet at (21.02, -17.32).
        MC = kit.Frame(21.02, -17.32, math.radians(-14.0))
        # Four swivel caster wheels + corner angle-iron uprights.
        for sx_c in (-0.36, 0.36):
            for sz_c in (-0.21, 0.21):
                MC.cyl(bm, (sx_c, 0.055, sz_c - 0.022), (sx_c, 0.055, sz_c + 0.022), 0.055, 1, segs=12)
                MC.box(bm, sx_c - 0.022, sx_c + 0.022, 0.06, 0.13, sz_c - 0.022, sz_c + 0.022, 4)
                MC.box(bm, sx_c - 0.016, sx_c + 0.016, 0.13, 0.88, sz_c - 0.016, sz_c + 0.016, 3)
        # Lower & upper lipped red steel service trays (y = 0.22 and y = 0.82).
        for ty_c in (0.22, 0.82):
            MC.box(bm, -0.40, 0.40, ty_c, ty_c + 0.022, -0.25, 0.25, 3)
            MC.box(bm, -0.40, 0.40, ty_c + 0.022, ty_c + 0.072, -0.25, -0.232, 3)
            MC.box(bm, -0.40, 0.40, ty_c + 0.022, ty_c + 0.072, 0.232, 0.25, 3)
            MC.box(bm, -0.40, -0.382, ty_c + 0.022, ty_c + 0.072, -0.232, 0.232, 3)
            MC.box(bm, 0.382, 0.40, ty_c + 0.022, ty_c + 0.072, -0.232, 0.232, 3)
        # Tubular steel push handle on the west (-x) end of the cart.
        for sz_h in (-0.21, 0.21):
            MC.cyl(bm, (-0.39, 0.86, sz_h), (-0.50, 0.94, sz_h), 0.013, 4, segs=8)
        MC.cyl(bm, (-0.50, 0.94, -0.22), (-0.50, 0.94, 0.22), 0.014, 4, segs=10)
        # Lived-in maintenance load on cart: blue parts bin, galvanized socket case, oil squirt can, and red rag on handle.
        MC.box(bm, 0.04, 0.34, 0.842, 1.02, -0.18, 0.18, 2, bevel=0.008, segs=1)
        MC.box(bm, -0.32, -0.04, 0.842, 0.91, -0.17, 0.08, 4, bevel=0.006, segs=1)
        MC.cyl(bm, (-0.22, 0.842, 0.14), (-0.22, 0.97, 0.14), 0.046, 0, segs=12)
        MC.cyl(bm, (-0.22, 0.97, 0.14), (-0.22, 1.07, 0.14), 0.008, 4, segs=6)
        MC.box(bm, -0.28, 0.26, 0.242, 0.46, -0.18, 0.16, 1, bevel=0.010, segs=1)  # dark tool case on lower tray
        # Folded red shop rag casually draped over the cart push handle.
        MC.box(bm, -0.525, -0.475, 0.78, 0.955, 0.02, 0.16, 3, bevel=0.008, segs=2)

        # C. Wall-hung coiled pneumatic air hose + vertical air drop pipe with regulator on the south CMU wall (z = BZ0).
        hx_a, hy_a, hz_w = 20.62, 1.48, BZ0 - 0.02
        # Bolted dark-steel wall hose saddle bracket.
        kit.B(bm, hx_a - 0.11, hx_a + 0.11, hy_a - 0.12, hy_a + 0.12, hz_w - 0.02, hz_w + 0.02, 1)
        kit.C(bm, (hx_a, hy_a + 0.02, hz_w), (hx_a, hy_a + 0.02, hz_w - 0.15), 0.075, 4, segs=14)
        kit.C(bm, (hx_a, hy_a + 0.02, hz_w - 0.14), (hx_a, hy_a + 0.02, hz_w - 0.16), 0.095, 1, segs=14)
        # 5 concentric hanging coils of bright safety-yellow pneumatic rubber air hose + brass coupler hanging down.
        for ci in range(5):
            cz_c = hz_w - 0.045 - ci * 0.021
            r_x = 0.21 + 0.014 * math.sin(ci * 1.3)
            r_y = 0.27 + 0.016 * math.cos(ci * 1.1)
            pts_c = []
            for s_k in range(17):
                ang = (s_k / 16.0) * 2.0 * math.pi
                pts_c.append((hx_a + math.cos(ang) * r_x, hy_a - 0.15 + math.sin(ang) * r_y, cz_c + 0.005 * math.sin(ang * 2.0)))
            gw.bm_tube(bm, pts_c, 0.011, mat=0, segs=6)
        # Vertical galvanized steel plant compressed-air drop pipe from mezzanine deck down to wall regulator & manifold.
        ax_p = 20.96
        kit.C(bm, (ax_p, 1.32, hz_w - 0.04), (ax_p, MEZZ[4] - 0.05, hz_w - 0.04), 0.016, 4, segs=10)
        kit.B(bm, ax_p - 0.055, ax_p + 0.055, 1.24, 1.40, hz_w - 0.09, hz_w - 0.01, 1, bevel=0.006)
        kit.C(bm, (ax_p, 1.34, hz_w - 0.09), (ax_p, 1.34, hz_w - 0.12), 0.032, 4, segs=12)
        gw.bm_tube(bm, [(ax_p, 1.28, hz_w - 0.05), (ax_p - 0.16, 1.18, hz_w - 0.08), (hx_a + 0.14, hy_a - 0.04, hz_w - 0.08)],
                   0.011, mat=0, segs=6)

    mbd = pc.bm_obj("plant_floor_mezz_bay_dressing", mezz_bay_dressing,
                    [m["guardy"], m["plastic"], m["paint"], m["paint"], m["steel"], m["ind_labels"]],
                    parent=root, smooth_angle=35)
    kit.tint_mats(mbd, [
        (1.0, 1.0, 1.0),       # 0 yellow spill-containment pallet, oil can & yellow air hose
        (0.06, 0.065, 0.07),   # 1 dark drain grate, casters, tool case & wall mounts
        pc.hexc("#21538c"),    # 2 blue hydraulic oil drum & parts bin
        pc.hexc("#b5281e"),    # 3 red rolling maintenance cart, lube drum & shop rag
        (0.70, 0.72, 0.74),    # 4 galvanized steel hand pump, air drop pipe & cart handle
        (1.0, 1.0, 1.0),       # 5 crisp fluid labels
    ])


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
                          "plant_floor_bin_parts", "plant_floor_press_buttons", "plant_floor_press_estops", "plant_floor_office_papers",
                          "plant_floor_office_calendar", "plant_floor_office_ceiling_trim", "plant_floor_office_pushpins",
                          "plant_floor_office_desk_props",
                          "plant_floor_office_wall_things", "plant_floor_office_clock_face",
                          "plant_floor_office_clock_hands", "plant_floor_office_ceiling", "plant_floor_office_carpet",
                          "plant_floor_office_crt_screen", "plant_floor_office_notices", "plant_floor_office_corkboard", "plant_floor_office_blind",
                          "plant_floor_line_sign_board", "plant_floor_scrap_chutes", "plant_floor_crane", "plant_floor_crane_pendant",
                          "plant_floor_bus_duct", "plant_floor_rack_decks", "plant_floor_rack_decks_extra",
                          "plant_floor_column_utilities", "plant_floor_osha_signs", "plant_floor_floor_weathering",
                          "plant_floor_wall_clock", "plant_floor_wall_clock_hands",
                          "plant_floor_conveyor_end_roller", "plant_floor_staging_wall_fixtures", "plant_floor_fire_hose_text",
                          "plant_floor_exhaust_fans", "plant_floor_exhaust_fan_1_rotor", "plant_floor_exhaust_fan_2_rotor",
                          "plant_floor_exhaust_fan_3_rotor", "plant_floor_exhaust_fan_4_rotor",
                          "plant_floor_mezzanine_rack", "plant_floor_mezz_bulkhead_lamp"]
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
                           "plant_floor_office_walls", "plant_floor_office_desk", "plant_floor_press_hardware", "plant_floor_press_pedestals", "plant_floor_full_tubs",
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
    build_industrial_density(m, root)
    build_allhands(m, root)
    pc.center_origins(["plant_floor_tub", "plant_floor_exhaust_fan_1_rotor", "plant_floor_exhaust_fan_2_rotor",
                       "plant_floor_exhaust_fan_3_rotor", "plant_floor_exhaust_fan_4_rotor"])  # centered origins for tub & spinning fans
    missing = [n for n in REQUIRED_NODES if n not in bpy.data.objects]
    assert not missing, f"missing nodes: {missing}"
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
    print(f"[floor] total triangles {tris}")
    if os.environ.get("EPIPHANY_NO_EXPORT") != "1":
        write_contract()
        gw.export_glb(OUT_GLB)


if __name__ == "__main__":
    main()
