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
    _px_text(canvas, "HALVORSEN STAMPING", w * 0.5, 62, 10, 16, (0.22, 0.24, 0.28), rad=1.4, gap=0.32, align="center")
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


def cork_notices_image(w=1024, h=768):
    """3x2 atlas of six realistic printed HR, shift, safety, and plant notices for the office corkboard."""
    canvas = np.ones((h, w, 3), dtype=np.float32) * 0.85
    tw, th = w // 3, h // 2
    ink = (0.10, 0.11, 0.13)
    navy = (0.10, 0.20, 0.42)
    red = (0.68, 0.10, 0.08)
    green = (0.10, 0.38, 0.18)
    gray = (0.34, 0.36, 0.38)

    def tile(col_idx, row_idx, bg):
        x0, y0 = col_idx * tw, row_idx * th
        _px_rect(canvas, x0, y0, x0 + tw, y0 + th, bg)
        _px_frame(canvas, x0 + 4, y0 + 4, x0 + tw - 4, y0 + th - 4, tuple(c * 0.78 for c in bg), thick=3)
        return x0, y0

    # (0, 0) White letter: OVERTIME SIGN-UP.
    x0, y0 = tile(0, 0, (0.86, 0.85, 0.80))
    _px_rect(canvas, x0 + 14, y0 + 18, x0 + tw - 14, y0 + 72, navy)
    _px_text(canvas, "OVERTIME SIGN-UP", x0 + tw * 0.5, y0 + 32, 11, 24, (0.94, 0.94, 0.90), rad=1.8, gap=0.22, align="center")
    _px_text(canvas, "WK 10/13 - 10/19", x0 + tw * 0.5, y0 + 88, 9, 16, ink, rad=1.4, gap=0.24, align="center")
    _px_rect(canvas, x0 + 18, y0 + 114, x0 + tw - 18, y0 + 117, ink)
    _px_text(canvas, "NAME          LINE  SAT", x0 + 24, y0 + 126, 8, 15, navy, rad=1.4, gap=0.20)
    entries = [("J. MAREK", "L4", "YES"), ("D. KOWALSKI", "L4", "YES"), ("H. RAMOS", "L4", "NO"),
               ("R. HAYES", "L4", "YES"), ("S. NOVAK", "L2", "YES")]
    for i, (nm, ln, sat) in enumerate(entries):
        ry = y0 + 158 + i * 38
        _px_rect(canvas, x0 + 18, ry + 26, x0 + tw - 18, ry + 28, (0.65, 0.64, 0.60))
        _px_text(canvas, nm, x0 + 24, ry, 8, 16, (0.12, 0.16, 0.36), rad=1.4, gap=0.20)
        _px_text(canvas, ln, x0 + 206, ry, 8, 16, ink, rad=1.4, gap=0.20)
        _px_text(canvas, sat, x0 + 262, ry, 8, 16, green if sat == "YES" else red, rad=1.4, gap=0.20)

    # (1, 0) Pale yellow sheet: LINE 4 SCHEDULE.
    x0, y0 = tile(1, 0, (0.88, 0.83, 0.58))
    _px_text(canvas, "LINE 4 SCHEDULE", x0 + tw * 0.5, y0 + 26, 12, 24, ink, rad=2.0, gap=0.22, align="center")
    _px_rect(canvas, x0 + 18, y0 + 58, x0 + tw - 18, y0 + 62, ink)
    _px_text(canvas, "1ST SHIFT 06:00-14:30", x0 + 24, y0 + 76, 8, 16, ink, rad=1.4, gap=0.22)
    _px_text(canvas, "PART: BKT-160", x0 + 24, y0 + 106, 9, 17, navy, rad=1.5, gap=0.22)
    _px_text(canvas, "DIE:  31-407", x0 + 24, y0 + 134, 9, 17, navy, rad=1.5, gap=0.22)
    _px_text(canvas, "GOAL: 9600 / SHIFT", x0 + 24, y0 + 162, 9, 17, ink, rad=1.5, gap=0.22)
    for i, ln in enumerate(("MON 10/13  9600 OK", "TUE 10/14  9580 OK", "WED 10/15  9610 OK", "THU 10/16  9540 OK")):
        _px_text(canvas, ln, x0 + 24, y0 + 204 + i * 28, 8, 15, gray, rad=1.3, gap=0.20)
    _px_rect(canvas, x0 + 18, y0 + 318, x0 + tw - 18, y0 + 362, (0.92, 0.80, 0.72))
    _px_frame(canvas, x0 + 18, y0 + 318, x0 + tw - 18, y0 + 362, red, thick=2)
    _px_text(canvas, "FRI 10/17 ALL-HANDS 9:00", x0 + tw * 0.5, y0 + 332, 8, 16, red, rad=1.5, gap=0.18, align="center")

    # (2, 0) White landscape notice: FIRST AID / SAFETY.
    x0, y0 = tile(2, 0, (0.88, 0.87, 0.83))
    _px_rect(canvas, x0 + 12, y0 + 16, x0 + tw - 12, y0 + 78, red)
    _px_text(canvas, "FIRST AID & SAFETY", x0 + tw * 0.5, y0 + 34, 11, 24, (0.96, 0.96, 0.94), rad=1.9, gap=0.20, align="center")
    # Red cross emblem.
    _px_rect(canvas, x0 + 28, y0 + 116, x0 + 104, y0 + 144, red)
    _px_rect(canvas, x0 + 52, y0 + 92, x0 + 80, y0 + 168, red)
    _px_text(canvas, "NURSE: BAY 1", x0 + 124, y0 + 100, 10, 20, ink, rad=1.6, gap=0.22)
    _px_text(canvas, "EXT: 4100", x0 + 124, y0 + 136, 11, 22, red, rad=1.8, gap=0.24)
    _px_rect(canvas, x0 + 20, y0 + 190, x0 + tw - 20, y0 + 193, gray)
    _px_text(canvas, "EYEWASH: WEST WALL", x0 + 26, y0 + 212, 9, 18, ink, rad=1.5, gap=0.22)
    _px_text(canvas, "HEARING PROTECTION", x0 + 26, y0 + 252, 9, 18, navy, rad=1.5, gap=0.22)
    _px_text(canvas, "REQUIRED ON FLOOR", x0 + 26, y0 + 282, 9, 18, navy, rad=1.5, gap=0.22)
    _px_text(canvas, "EMERGENCY DIAL 911", x0 + 26, y0 + 328, 10, 20, red, rad=1.7, gap=0.22)

    # (0, 1) Pale pink HR memo: HUMAN RESOURCES.
    x0, y0 = tile(0, 1, (0.87, 0.74, 0.76))
    _px_rect(canvas, x0 + 16, y0 + 18, x0 + tw - 16, y0 + 64, (0.24, 0.20, 0.22))
    _px_text(canvas, "HR PLANT NOTICE", x0 + tw * 0.5, y0 + 30, 11, 22, (0.96, 0.94, 0.92), rad=1.8, gap=0.22, align="center")
    _px_text(canvas, "TO: ALL HOURLY STAFF", x0 + 22, y0 + 82, 8, 16, ink, rad=1.4, gap=0.20)
    _px_text(canvas, "OPEN ENROLLMENT", x0 + 22, y0 + 114, 10, 20, red, rad=1.7, gap=0.22)
    _px_text(canvas, "NOV 1 - NOV 14", x0 + 22, y0 + 144, 10, 19, ink, rad=1.6, gap=0.22)
    for r in range(5):
        ry = y0 + 186 + r * 24
        _px_rect(canvas, x0 + 24, ry, x0 + tw - 28 - (r % 2) * 35, ry + 6, (0.36, 0.32, 0.34), alpha=0.75)
    _px_text(canvas, "L. MARSH - PERSONNEL", x0 + 24, y0 + 332, 8, 16, ink, rad=1.4, gap=0.22)

    # (1, 1) Pale green card: SHIFT CONTACTS.
    x0, y0 = tile(1, 1, (0.76, 0.84, 0.74))
    _px_rect(canvas, x0 + 14, y0 + 16, x0 + tw - 14, y0 + 66, green)
    _px_text(canvas, "SHIFT CONTACTS", x0 + tw * 0.5, y0 + 30, 11, 22, (0.94, 0.96, 0.92), rad=1.8, gap=0.24, align="center")
    contacts = [("SUPERVISOR", "EXT 4105"), ("MAINTENANCE", "EXT 4118"), ("TOOL CRIB", "EXT 4122"),
                ("SHIPPING", "EXT 4109"), ("PERSONNEL", "EXT 4102")]
    for i, (role, ext) in enumerate(contacts):
        ry = y0 + 92 + i * 52
        _px_text(canvas, role, x0 + 22, ry, 9, 17, ink, rad=1.5, gap=0.22)
        _px_text(canvas, ext, x0 + 206, ry, 9, 17, green, rad=1.6, gap=0.22)
        _px_rect(canvas, x0 + 20, ry + 30, x0 + tw - 20, ry + 32, (0.48, 0.56, 0.46))

    # (2, 1) Warm cream index card: DIE 31-407 NOTES.
    x0, y0 = tile(2, 1, (0.87, 0.84, 0.74))
    _px_text(canvas, "DIE 31-407 LOG", x0 + tw * 0.5, y0 + 24, 12, 24, navy, rad=1.9, gap=0.24, align="center")
    _px_rect(canvas, x0 + 18, y0 + 58, x0 + tw - 18, y0 + 62, navy)
    for i, ln in enumerate(("SHUT HT: 18.250 IN", "COIL:    14GA CRS", "TONNAGE: 312 TONS",
                            "LUBE:    CHECK 8:00", "NEXT PM: 10/24")):
        ry = y0 + 84 + i * 52
        _px_text(canvas, ln, x0 + 24, ry, 9, 18, ink, rad=1.5, gap=0.22)
        _px_rect(canvas, x0 + 20, ry + 32, x0 + tw - 20, ry + 34, (0.66, 0.64, 0.56))

    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


def envelope_image(w=512, h=256):
    """Warm manila/buff #10 Personnel severance envelope (toned so troffer glare never blows it out pure white)."""
    grain = gw.fbm((h, w), 36, 809, 3, periodic=True)
    # Warm buff/manila kraft-cream paper reflectance (~0.70 sRGB max, rich and readable under troffer).
    base = 0.76 - 0.045 * grain
    canvas = np.stack([base * 1.0, base * 0.91, base * 0.74], axis=-1).astype(np.float32)
    # Subtle soft shading along envelope edges and flap seam.
    _px_frame(canvas, 0, 0, w, h, (0.58, 0.52, 0.41), thick=4)
    _px_rect(canvas, 10, 8, w - 10, 12, (0.66, 0.59, 0.47), alpha=0.5)
    navy = (0.11, 0.16, 0.28)
    red = (0.62, 0.11, 0.09)
    # Return address (upper left).
    _px_text(canvas, "HALVORSEN STAMPING, INC.", 20, 20, 8, 15, navy, rad=1.4, gap=0.24)
    _px_text(canvas, "PERSONNEL DEPARTMENT", 20, 42, 6.5, 12, navy, rad=1.2, gap=0.24)
    _px_text(canvas, "4100 INDUSTRIAL DR.", 20, 60, 6.0, 11, (0.24, 0.28, 0.34), rad=1.1, gap=0.24)
    # Window / recipient block (center-right).
    _px_rect(canvas, 178, 102, 464, 186, (0.81, 0.78, 0.70))
    _px_frame(canvas, 178, 102, 464, 186, (0.52, 0.48, 0.40), thick=2)
    _px_text(canvas, "ROGER H.", 196, 118, 12, 22, (0.10, 0.11, 0.13), rad=1.8, gap=0.26)
    _px_text(canvas, "BADGE #1047 - LINE 4", 196, 152, 7.5, 14, (0.22, 0.24, 0.26), rad=1.2, gap=0.22)
    # Red boxed CONFIDENTIAL rubber stamp (lower left).
    _px_frame(canvas, 20, 194, 212, 236, red, thick=3)
    _px_frame(canvas, 25, 199, 207, 231, red, thick=1)
    _px_text(canvas, "CONFIDENTIAL", 116, 207, 10, 18, red, rad=1.6, gap=0.24, align="center")
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(canvas[::-1], 0.0, 1.0)
    return rgba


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


def build_materials():
    m = pe.build_materials()
    m["concrete"] = gw.ph_material("pf_concrete", "concrete_floor_worn_001", 1024, vertex_color=True, tile_m=3.0)
    win = gw.np_image("pf_window_color", window_image())
    m["window"] = gw.pbr_material("pf_window", color=win, roughness=0.15, emission=(1.0, 1.0, 1.0), emission_strength=1.0, double_sided=True)
    nt = m["window"].node_tree
    tex = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
    nt.links.new(tex.outputs["Color"], next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED").inputs["Emission Color"])
    m["amber"] = gw.pbr_material("pf_strobe_amber", base=(0.8, 0.45, 0.05), roughness=0.3, emission=(1.0, 0.55, 0.08), emission_strength=0.4)
    # Higher roughness machine enamel + matte crown enamel so overhead highbays do not blow out specular hotspots.
    m["press"] = kit.chipped_paint("pf_press_paint", (0.25, 0.34, 0.42), seed=41, roughness=0.78, metal_chip=0.12)
    m["press_crown"] = kit.chipped_paint("pf_press_crown_paint", (0.21, 0.29, 0.37), seed=45, coverage=0.995, oil=0.20, roughness=0.95, metal_chip=0.0)
    m["guardy"] = kit.chipped_paint("pf_guard_paint", (0.85, 0.64, 0.09), seed=43, coverage=0.975, roughness=0.80, metal_chip=0.06)
    m["die"] = kit.chipped_paint("pf_die_paint", (0.52, 0.2, 0.14), seed=47, coverage=0.97, oil=0.6, roughness=0.68, metal_chip=0.15)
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

    frame_mats = [m["press"], m["steel"], m["plastic"], m["guardy"], m["led_green"], m["hmi"], m["plastic"], m["press_crown"], m["paint"], m["amber"]]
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
        # Keyboard with recessed dark key well and stepped key rows, mouse on pad, tucked on the north side of the desk.
        K = kit.Frame(cx + 0.23, cz + 0.24, -0.68)
        K.box(bm, -0.088, 0.088, y, y + 0.028, -0.232, 0.232, 0, bevel=0.005)
        K.box(bm, -0.075, 0.072, y + 0.027, y + 0.031, -0.216, 0.216, 3)
        # Function row + 4 alpha rows + spacebar + arrow/numpad blocks.
        K.box(bm, -0.072, -0.058, y + 0.031, y + 0.041, -0.210, 0.132, 1)
        for r in range(4):
            rx0 = -0.046 + r * 0.029
            K.box(bm, rx0, rx0 + 0.022, y + 0.031, y + 0.042 - r * 0.002, -0.210, 0.132, 1)
        K.box(bm, -0.072, 0.064, y + 0.031, y + 0.040, 0.148, 0.212, 1)
        Mo = kit.Frame(cx + 0.34, cz - 0.06, -0.68)
        Mo.box(bm, -0.11, 0.11, y, y + 0.003, -0.09, 0.09, 3)
        Mo.box(bm, -0.05, 0.05, y + 0.003, y + 0.035, -0.03, 0.03, 0, bevel=0.012, segs=2)
        gw.bm_tube(bm, [Mo.p(-0.05, y + 0.01, 0.0), Mo.p(-0.12, y + 0.004, 0.06), K.p(-0.1, y + 0.004, -0.22), F.p(-0.3, y + 0.004, -0.18)],
                   0.003, mat=3, segs=4)

    cr = pc.bm_obj("plant_floor_office_crt", crt, [m["abs_plastic"], m["abs_plastic"], m["led_green"], m["abs_plastic"]], parent=root, smooth_angle=30)
    kit.tint_mats(cr, [pc.hexc("#cfc5ac"), pc.hexc("#96907e"), (1, 1, 1), (0.04, 0.04, 0.05)])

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

    ph = pc.bm_obj("plant_floor_office_phone", phone, [m["abs_plastic"], m["abs_plastic"]], parent=root, smooth_angle=30)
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

    # The #10 manila Personnel severance envelope, address up, turned toward the player's chair.
    def env(bm):
        uv = bm.loops.layers.uv.verify()
        # Thin buff body for the side edges + cleanly UV-mapped printed top face (mat=1).
        kit.B(bm, -0.1205, 0.1205, 0.0, 0.0020, -0.0525, 0.0525, 0)
        f = pc.bm_quad(bm, (-0.1205, 0.0022, 0.0525), (0.1205, 0.0022, 0.0525),
                       (0.1205, 0.0022, -0.0525), (-0.1205, 0.0022, -0.0525), mat=1)
        for lp, (uu, vv) in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            lp[uv].uv = (uu, vv)

    ev = pc.bm_obj("plant_floor_envelope", env, [m["paper"], m["envelope"]], parent=root, smooth_angle=None)
    kit.tint_mats(ev, [pc.hexc("#bfa982"), (1.0, 1.0, 1.0)])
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

    fc = pc.bm_obj("plant_floor_office_file_cabinet", cabinet, [m["paint"], m["steel"], m["plastic"], m["paper"]], parent=root, smooth_angle=None)
    kit.tint_mats(fc, [pc.hexc("#7b8278"), (0.82, 0.80, 0.72), (0.04, 0.04, 0.045), pc.hexc("#dfd9c8")],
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

    # The office: October's wall calendar and clock on the north wall, printed paper stack and mug on the desk, clipboard.
    x0, x1, oz0, oz1 = OFFICE
    dx, dz = 24.4, -18.45

    def papers(bm):
        uv = bm.loops.layers.uv.verify()
        # Two slightly offset off-white under-sheets + top sheet with printed HR document texture (mat=1).
        for k in range(3):
            px_ = dx + 0.1 + k * 0.004
            py_ = DESK_Y + 0.002 + k * 0.002
            pz_ = dz + 0.05 - k * 0.01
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

    # Full-resolution OCTOBER wall calendar on the north wall (with numbered date grid and Friday Oct 17 circled).
    def calendar_mesh(bm):
        uv = bm.loops.layers.uv.verify()
        kit.B(bm, 24.55, 24.95, 1.35, 1.90, oz1 + 0.003, oz1 + 0.006, 0)
        f = pc.bm_quad(bm, (24.55, 1.35, oz1 + 0.0075), (24.95, 1.35, oz1 + 0.0075),
                       (24.95, 1.90, oz1 + 0.0075), (24.55, 1.90, oz1 + 0.0075), mat=1)
        for lp, (uu, vv) in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            lp[uv].uv = (uu, vv)

    cal_obj = pc.bm_obj("plant_floor_office_calendar", calendar_mesh, [m["paper"], m["calendar"]], parent=root, smooth_angle=None)
    kit.tint_mats(cal_obj, [pc.hexc("#d8d3c4"), (1.0, 1.0, 1.0)])

    def grid(bm):
        gw.bm_cyl(bm, (24.75, 1.905, oz1 + 0.003), (24.75, 1.905, oz1 + 0.015), 0.006, segs=8)  # calendar hanging tack
        gw.bm_cyl(bm, (23.2, 2.2, oz1 + 0.0), (23.2, 2.2, oz1 + 0.04), 0.15, segs=28)           # clock body
        box(bm, x0 + 0.006, x0 + 0.02, 1.53, 1.58, oz0 - 0.25, oz0 - 0.42)                      # clipboard clip
        gw.bm_lathe(bm, (dx + 0.28, DESK_Y, dz - 0.22), (0, 1, 0), [(0.0, 0.003), (0.04, 0.0), (0.042, 0.095), (0.037, 0.095), (0.035, 0.01), (0.0, 0.01)], segs=14)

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
        # Dense, gravity-settled nested stacks of metallic stamped steel brackets (never sparse floating confetti).
        for (x, zz, y0) in bsk:
            # Bottom dark steel liner sheet + dense lower core of nested bracket blocks so no gaps show through.
            kit.B(bm, x - 0.56, x + 0.56, y0 + 0.12, y0 + 0.145, zz - 0.46, zz + 0.46, 0)
            # Organized 5 x 4 grid of stacked stamped steel bracket columns rising to uneven industrial fill heights.
            for ix in range(5):
                for iz in range(4):
                    sx = x - 0.44 + ix * 0.22 + float(rng.uniform(-0.015, 0.015))
                    sz = zz - 0.33 + iz * 0.22 + float(rng.uniform(-0.015, 0.015))
                    layers = int(rng.integers(5, 9))
                    yaw_base = (0.0 if (ix + iz) % 2 == 0 else math.pi * 0.5) + float(rng.uniform(-0.14, 0.14))
                    for ly in range(layers):
                        by = y0 + 0.155 + ly * 0.068
                        # Dense nested steel bracket block + outer stamped bracket profile for crisp silhouette.
                        bracket(bm, (sx + float(rng.uniform(-0.008, 0.008)), by, sz + float(rng.uniform(-0.008, 0.008))),
                                (float(rng.uniform(-0.06, 0.06)), float(rng.uniform(-0.06, 0.06)), yaw_base + float(rng.uniform(-0.08, 0.08))))
                        bracket(bm, (sx + float(rng.uniform(-0.01, 0.01)), by + 0.032, sz + float(rng.uniform(-0.01, 0.01))),
                                (float(rng.uniform(-0.08, 0.08)), float(rng.uniform(-0.08, 0.08)), yaw_base + math.pi + float(rng.uniform(-0.1, 0.1))))
            # Resting top brackets settled horizontally on the stacked columns.
            for _ in range(28):
                ox = float(rng.uniform(-0.46, 0.46))
                oz = float(rng.uniform(-0.36, 0.36))
                bracket(bm, (x + ox, y0 + 0.68 + float(rng.uniform(-0.04, 0.07)), zz + oz),
                        (float(rng.uniform(-0.22, 0.22)), float(rng.uniform(-0.22, 0.22)), float(rng.uniform(0.0, 6.28))))

    bp = pc.bm_obj("plant_floor_basket_parts", basket_parts, [m["stamped_steel"]], parent=root, smooth_angle=None)
    # Vertical AO shading: darker deep inside each wire cage, metallic steel sheen near the top and edges.
    def _basket_ao(q):
        loc_y = np.where(q[:, 1] > 0.96, q[:, 1] - 0.98, q[:, 1])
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
                          "plant_floor_bin_parts", "plant_floor_press_buttons", "plant_floor_press_estops", "plant_floor_office_papers",
                          "plant_floor_office_calendar", "plant_floor_office_ceiling_trim", "plant_floor_office_pushpins",
                          "plant_floor_office_wall_things", "plant_floor_office_clock_face",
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
