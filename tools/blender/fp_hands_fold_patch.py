"""
Knuckle fold patches for the first-person hands, from a CC0 photograph.

Source: "Hand-351277.jpg" by Witizia (modification: Mielon), CC0, Wikimedia Commons,
https://commons.wikimedia.org/wiki/File:Hand-351277.jpg (5616 x 3744, the back of an old man's hand).
The photograph itself is not in the repo. Download it, then:

    blender --background --factory-startup --python tools/blender/fp_hands_fold_patch.py -- /path/to/Hand-351277.jpg

Writes tools/blender/fp_hands_knuckle_folds.png: two 400 x 400 high-pass luminance patches (about 17 px
per mm) centered on the middle and ring finger middle joints, finger tip toward -x. Gray 128 is flat;
darker is a fold valley. fp_hands_skin.py turns them into mesh folds and normal-map lines.
"""
import math
import os
import sys

import bpy
import numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fp_hands_knuckle_folds.png")
# Joint center in a 1400 px wide preview of the photo, and the finger's rotation from pointing at -x.
SPECS = ((470, 450, 0.0), (470, 610, -8.1))
S = 200


def blur(x, r):
    k = 2 * r + 1
    for ax in (0, 1):
        cs = np.cumsum(np.pad(x, [(r + 1, r), (0, 0)] if ax == 0 else [(0, 0), (r + 1, r)], mode="edge"), axis=ax)
        x = (cs[k:] - cs[:-k]) / k if ax == 0 else (cs[:, k:] - cs[:, :-k]) / k
    return x


def main():
    img = bpy.data.images.load(sys.argv[sys.argv.index("--") + 1])
    w, h = img.size
    lum = np.array(img.pixels[:], np.float32).reshape(h, w, 4)[::-1, :, :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    sc = w / 1400.0
    out = []
    for cx, cy, th in SPECS:
        cx, cy = int(cx * sc), int(cy * sc)
        big = lum[cy - 300:cy + 300, cx - 300:cx + 300]
        hp = blur(big, 2) - blur(blur(big, 18), 18)
        t = math.radians(th)
        yy, xx = np.mgrid[-S:S, -S:S].astype(np.float32)
        sx = 300 + math.cos(t) * xx - math.sin(t) * yy
        sy = 300 + math.sin(t) * xx + math.cos(t) * yy
        p = hp[np.clip(sy, 0, 599).astype(int), np.clip(sx, 0, 599).astype(int)]
        out.append(np.clip(p / (np.percentile(np.abs(p), 98) + 1e-6), -1.5, 1.5))
    row = np.concatenate(out, axis=1) / 3.0 + 0.5
    o = bpy.data.images.new("folds", row.shape[1], row.shape[0])
    rgba = np.ones(row.shape + (4,), np.float32)
    rgba[..., :3] = row[::-1, :, None]
    o.pixels.foreach_set(rgba.ravel())
    o.filepath_raw = OUT
    o.file_format = "PNG"
    o.save()
    print("[fold_patch] wrote", OUT)


main()
