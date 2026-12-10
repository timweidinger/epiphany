"""Blind photo test prep with real reference photos.
Usage: python3 -I tools/proofs/act1_qa/turing/prep_real.py <refs_dir> <game_raw_dir> <out_dir> <seed>
Makes 960x640 PNG pairs with no metadata, shuffles A/B with the seed, writes answer_key.json beside the pairs.
"""
import json
import os
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image

W, H = 960, 640


def crop_resize(img, cx=0.5, cy=0.5):
    """Center-weighted crop to 3:2, then resize to W x H."""
    img = img.convert("RGB")
    w, h = img.size
    if w / h > W / H:
        nw = round(h * W / H)
        x0 = round((w - nw) * cx)
        img = img.crop((x0, 0, x0 + nw, h))
    else:
        nh = round(w * H / W)
        y0 = round((h - nh) * cy)
        img = img.crop((0, y0, w, y0 + nh))
    return img.resize((W, H), Image.LANCZOS)


def perspective_from_equirect(pano, yaw_deg, pitch_deg, hfov_deg):
    """Rectilinear view from an equirectangular panorama (what a normal lens would have seen)."""
    src = np.asarray(pano.convert("RGB"))
    ph, pw = src.shape[:2]
    out_w, out_h = W * 2, H * 2
    f = (out_w / 2) / np.tan(np.radians(hfov_deg) / 2)
    xs, ys = np.meshgrid(np.arange(out_w) - out_w / 2 + 0.5, np.arange(out_h) - out_h / 2 + 0.5)
    d = np.stack([xs, -ys, np.full_like(xs, f)], -1)
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    p, y = np.radians(pitch_deg), np.radians(yaw_deg)
    rx = np.array([[1, 0, 0], [0, np.cos(p), -np.sin(p)], [0, np.sin(p), np.cos(p)]])
    ry = np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
    d = d @ (ry @ rx).T
    lon = np.arctan2(d[..., 0], d[..., 2])
    lat = np.arcsin(np.clip(d[..., 1], -1, 1))
    u = ((lon / (2 * np.pi) + 0.5) * pw).astype(int) % pw
    v = np.clip(((0.5 - lat / np.pi) * ph).astype(int), 0, ph - 1)
    return Image.fromarray(src[v, u]).resize((W, H), Image.LANCZOS)


def main():
    refs, raw, out, seed = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4]
    out.mkdir(parents=True, exist_ok=True)
    ref_imgs = {
        "garage": perspective_from_equirect(Image.open(refs / "full/Garage___Panorama__Greg_Zaal_v.jpg"), 95, -8, 75),
        "workbench": crop_resize(Image.open(refs / "full/2021_08_19_DDR_Museum_Thale_13.jpg")),
        "vise": crop_resize(Image.open(refs / "full/Metaalbankschroef_JPG_.jpg")),
        "engine": crop_resize(Image.open(refs / "full/2005_Ford_Taurus_SE_Engine_jpg.jpg")),
        "gauge": crop_resize(Image.open(refs / "cand2/o4.jpg"), cy=0.2),
    }
    subjects = ["garage", "workbench", "vise", "engine", "gauge"]
    rng = random.Random(seed)
    key = []
    n = 0
    for mode in os.environ.get("MODES", "raster,pt").split(","):
        for s in subjects:
            n += 1
            game = crop_resize(Image.open(raw / f"{mode}_{s}.png"))
            ref = ref_imgs[s]
            game_letter = rng.choice("AB")
            ref_letter = "B" if game_letter == "A" else "A"
            pid = f"pair_{n:02d}"
            for letter, img in ((game_letter, game), (ref_letter, ref)):
                Image.frombytes("RGB", img.size, img.tobytes()).save(out / f"{pid}_{letter}.png")
            key.append({"pair_id": pid, "subject": s, "mode": mode, "game_letter": game_letter, "ref_letter": ref_letter})
    (out.parent / "answer_key.json").write_text(json.dumps(key, indent=1))
    print("wrote", n, "pairs to", out)


main()
