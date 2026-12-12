"""
human_hair.py: head hair, eyebrows, eyelashes and facial hair for the Epiphany crew.

One entry point:

    build_hair(archetype_name, head_object, armature, head_bone_name="head", landmarks=None)

It fits a groom to any head mesh (LeePerrySmith scan heads or MakeHuman hm08 heads) with
BVH queries against the skin faces, so nothing depends on hardcoded coordinates. It returns
one mesh object "<archetype>_hair" that is parented to the armature and weighted 100% to
the head bone.

Construction:
  * Guide strands grow from scalp roots along a per-style flow field, collide with the head
    and are converted to layered hair cards (inner layers first, tips over roots).
  * A scalp underlayer (grid cap) keeps the scalp from showing through dense hair and gives
    buzz cuts and fades their short textured coat.
  * Eyebrows, eyelashes and facial hair are small surface-conforming cards.

Every character gets one material, "mat_hair_card_<archetype>" (baseColorFactor = its hair color),
and all of them share three baked atlas textures:
  tex_hair_atlas_color   RGBA  RGB = neutral per-strand brightness (darker roots), A = strand coverage
  tex_hair_atlas_normal  RGB   tangent-space normal of the round strands (flow detail)
  tex_hair_atlas_data    RGB   R = per-strand random ID, G = roughness, B = 0 (metalness)
Strands run along +V in every tile (root at high V). Per-card color variation, graying, baked
occlusion and root darkening live in COLOR_0 (a normal glTF color multiplier); COLOR_0 alpha
feathers hairlines. Root-to-tip within a tile is fract(uv.y * 2) read downward (1 at the root row).
"""

import hashlib
import math
import os
import re
import struct
import tempfile
import zlib

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

MATERIAL_PREFIX = "mat_hair_card_"
ATLAS_SIZE = 512
TILE_H = 256
# Tile rectangles in pixels: (x0, y0_from_top, width, height). Row 0 is the top half (long strands).
TILES = {
    "dense": (0, 0, 128, 256),
    "clumpy": (128, 0, 128, 256),
    "wispy": (256, 0, 128, 256),
    "fly": (384, 0, 128, 256),
    "fur": (0, 256, 128, 256),
    "sparse": (128, 256, 128, 256),
    "coil": (256, 256, 128, 256),
    "brow": (384, 256, 64, 256),
    "lash": (448, 256, 48, 256),
    "solid": (496, 256, 16, 256),
}
SKIN_RE = re.compile(r"face|skin|head|body", re.I)
EYE_RE = re.compile(r"eye", re.I)
NOT_EYE_RE = re.compile(r"lash|eyebrow", re.I)
CAP_RE = re.compile(r"cap|hat|beanie", re.I)
CACHE_DIR = os.path.join(tempfile.gettempdir(), "epiphany_hair_atlas_cache")


def _smoothstep(e0, e1, x):
    t = np.clip((np.asarray(x, dtype=np.float64) - e0) / (e1 - e0 + 1e-12), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _norm(v):
    v = np.asarray(v, dtype=np.float64)
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)


def _srgb_to_linear(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


# ---------------------------------------------------------------------------
# Atlas bake: a small software rasterizer draws every strand of every tile.
# ---------------------------------------------------------------------------
def _strand(pts, width, bright, taper=0.35, taper_from=0.8, root_fade=0.0):
    return {"pts": np.asarray(pts, dtype=np.float64), "width": float(width), "bright": float(bright),
            "taper": float(taper), "taper_from": float(taper_from), "root_fade": float(root_fade)}


def _strand_brightness(rng):
    r = rng.random()
    if r < 0.14:
        return 1.0
    if r < 0.26:
        return rng.uniform(0.60, 0.72)
    return float(np.clip(rng.normal(0.92, 0.045), 0.78, 1.0))


def _long_tile_strands(rng, tw, n, n_clumps, converge, len_lo, len_hi, width, wave_amp, margin=7.0, root_spread=6.0):
    """Strands rooted along the top edge that gather into clumps toward the tips."""
    th = float(TILE_H)
    clump_x = np.sort(rng.uniform(margin + 6, tw - margin - 6, n_clumps))
    clump_len = rng.uniform(len_lo, len_hi, n_clumps)
    clump_phase = rng.uniform(0, 6.28, n_clumps)
    clump_drift = rng.normal(0.0, 5.0, n_clumps)
    out = []
    s = np.linspace(0.0, 1.0, 40)
    made = 0
    while made < n:
        x0 = rng.uniform(margin, tw - margin)
        if rng.random() > 0.25 + 0.75 * float(_smoothstep(0.0, 0.22, min(x0, tw - x0) / tw)):
            continue
        made += 1
        k = int(np.argmin(np.abs(clump_x - x0) + rng.normal(0, 5.0, n_clumps)))
        edge = float(_smoothstep(0.0, 0.34, min(x0, tw - x0) / tw))
        length = float(np.clip(clump_len[k] * rng.uniform(0.86, 1.06) * (0.52 + 0.48 * edge) - (0.10 if rng.random() < 0.25 else 0.0) * rng.random(), 0.2, 0.985))
        tgt = clump_x[k] + (x0 - clump_x[k]) * (1.0 - converge) + clump_drift[k]
        sway = wave_amp * np.sin(s * rng.uniform(2.0, 4.2) + clump_phase[k] + rng.normal(0, 0.25))
        x = x0 + (tgt - x0) * s ** 1.6 + sway * s + rng.normal(0, 0.6) * np.sin(s * 9.0 + rng.uniform(0, 6.28))
        t = (rng.uniform(-root_spread, 3.0) + s * length * th)
        x = np.clip(x, 2.0, tw - 2.0)
        out.append(_strand(np.stack([x, t], axis=1), width * rng.uniform(0.85, 1.2), _strand_brightness(rng), taper_from=0.72))
    return out


def _fly_tile_strands(rng, tw, n):
    out = []
    s = np.linspace(0.0, 1.0, 48)
    for _ in range(n):
        x0 = rng.uniform(20, tw - 20)
        length = rng.uniform(0.5, 0.97)
        amp = rng.uniform(4.0, 15.0) * rng.choice([-1.0, 1.0])
        x = x0 + amp * np.sin(s * rng.uniform(1.6, 3.4) + rng.uniform(0, 6.28)) * s + rng.normal(0, 6.0) * s
        t = 1.0 + s * length * TILE_H
        out.append(_strand(np.stack([np.clip(x, 3, tw - 3), t], axis=1), rng.uniform(1.0, 1.3), _strand_brightness(rng), taper_from=0.6))
    return out


def _fur_tile_strands(rng, tw, n, len_lo, len_hi, spread_deg, width, edge=12.0, top=10.0, band=None):
    """Short hairs rooted throughout the tile, all flowing toward the tile bottom."""
    out = []
    s = np.linspace(0.0, 1.0, 10)
    tries = 0
    while len(out) < n and tries < n * 30:
        tries += 1
        x0 = rng.uniform(3, tw - 3)
        t0 = rng.uniform(1, TILE_H - len_lo * 0.6) if band is None else rng.uniform(band[0], band[1])
        keep = _smoothstep(1.0, edge, x0) * _smoothstep(1.0, edge, tw - x0) * _smoothstep(0.0, top, t0)
        if band is not None:
            mid = 0.5 * (band[0] + band[1])
            keep *= 0.35 + 0.65 * (1.0 - abs(t0 - mid) / (0.5 * (band[1] - band[0]) + 1e-6))
        if rng.random() > keep:
            continue
        length = rng.uniform(len_lo, len_hi)
        ang = math.radians(rng.normal(0.0, spread_deg))
        bend = math.radians(rng.normal(0.0, spread_deg * 0.9))
        a = ang + bend * s
        x = x0 + np.cumsum(np.sin(a)) * length / len(s)
        t = t0 + np.cumsum(np.cos(a)) * length / len(s)
        if t.max() > TILE_H - 2.0:
            continue
        out.append(_strand(np.stack([np.clip(x, 1.5, tw - 1.5), t], axis=1), width * rng.uniform(0.8, 1.25), _strand_brightness(rng), taper=0.2, taper_from=0.35, root_fade=0.0))
    out.sort(key=lambda st: -st["pts"][0, 1])
    return out


def _coil_tile_strands(rng, tw, n):
    out = []
    tries = 0
    while len(out) < n and tries < n * 30:
        tries += 1
        x0 = rng.uniform(4, tw - 4)
        t0 = rng.uniform(2, TILE_H - 40)
        keep = _smoothstep(1.0, 12.0, x0) * _smoothstep(1.0, 12.0, tw - x0) * _smoothstep(0.0, 9.0, t0) * _smoothstep(0.0, 26.0, TILE_H - 34 - t0)
        if rng.random() > keep:
            continue
        s = np.linspace(0.0, 1.0, 54)
        turns = rng.uniform(1.6, 3.2)
        rad = rng.uniform(3.2, 6.0)
        pitch = rng.uniform(20.0, 34.0)
        ph = rng.uniform(0, 6.28)
        sgn = rng.choice([-1.0, 1.0])
        x = x0 + rad * np.sin(ph + sgn * s * turns * 6.28) + rng.normal(0, 3.0) * s
        t = t0 + pitch * s + rad * 0.8 * np.cos(ph + sgn * s * turns * 6.28)
        out.append(_strand(np.stack([np.clip(x, 1.5, tw - 1.5), np.clip(t, 1.0, TILE_H - 2.0)], axis=1), rng.uniform(1.05, 1.35), _strand_brightness(rng), taper=0.5, taper_from=0.8))
    rng.shuffle(out)
    return out


def _lash_tile_strands(rng, tw):
    out = []
    s = np.linspace(0.0, 1.0, 24)
    xs = np.linspace(5.0, tw - 5.0, 8)
    for i, xr in enumerate(xs):
        for rep in range(2 if i % 2 == 0 else 1):
            x0 = xr + rng.normal(0, 1.4) + rep * 2.2
            length = rng.uniform(0.62, 0.95) * (0.8 if rep else 1.0)
            lean = rng.normal(0.0, 3.5) + (x0 - tw * 0.5) * 0.10
            x = x0 + lean * s + rng.normal(0, 1.2) * s * s
            t = 2.0 + s * length * TILE_H
            out.append(_strand(np.stack([np.clip(x, 1.5, tw - 1.5), t], axis=1), rng.uniform(1.9, 2.4), 0.9, taper=0.12, taper_from=0.18))
    return out


def _raster_tile(strands, tw, th, rng, ss=4, shade_depth=True):
    """Rasterize strands (painter order = list order, later on top) at ss x supersampling."""
    w, h = tw * ss, th * ss
    px, py, rad, sid, nxs, nys, tt = [], [], [], [], [], [], []
    for i, st in enumerate(strands):
        p = st["pts"] * ss
        seg = np.diff(p, axis=0)
        seglen = np.linalg.norm(seg, axis=1)
        total = float(seglen.sum())
        if total < 1.0:
            continue
        n_s = max(4, int(total / 0.55))
        cum = np.concatenate([[0.0], np.cumsum(seglen)])
        d = np.linspace(0.0, total, n_s)
        x = np.interp(d, cum, p[:, 0])
        y = np.interp(d, cum, p[:, 1])
        dx = np.gradient(x)
        dy = np.gradient(y)
        dl = np.hypot(dx, dy) + 1e-9
        s = d / total
        wd = st["width"] * ss * 0.5 * (1.0 - (1.0 - st["taper"]) * _smoothstep(st["taper_from"], 1.0, s))
        px.append(x); py.append(y); rad.append(wd); sid.append(np.full(n_s, i, dtype=np.int32))
        nxs.append(-dy / dl); nys.append(dx / dl); tt.append(s)
    n_px = w * h
    zbuf = np.full(n_px, -1, dtype=np.int32)
    out = {k: np.zeros(n_px, dtype=np.float32) for k in ("cross", "t", "nx", "ny")}
    if not px:
        return zbuf.reshape(h, w), {k: v.reshape(h, w) for k, v in out.items()}
    px = np.concatenate(px); py = np.concatenate(py); rad = np.concatenate(rad); sid = np.concatenate(sid)
    nxs = np.concatenate(nxs); nys = np.concatenate(nys); tt = np.concatenate(tt)
    reach = int(math.ceil(float(rad.max()))) + 1
    ix0 = np.round(px).astype(np.int64)
    iy0 = np.round(py).astype(np.int64)
    offs = [(ox, oy) for oy in range(-reach, reach + 1) for ox in range(-reach, reach + 1)]
    for ox, oy in offs:
        ix = ix0 + ox; iy = iy0 + oy
        d2 = (ix - px) ** 2 + (iy - py) ** 2
        m = (d2 <= rad * rad) & (ix >= 0) & (ix < w) & (iy >= 0) & (iy < h)
        np.maximum.at(zbuf, (iy[m] * w + ix[m]), sid[m])
    dbuf = np.full(n_px, 1e9, dtype=np.float32)
    for ox, oy in offs:
        ix = ix0 + ox; iy = iy0 + oy
        d2 = (ix - px) ** 2 + (iy - py) ** 2
        m = (d2 <= rad * rad) & (ix >= 0) & (ix < w) & (iy >= 0) & (iy < h)
        idx = iy[m] * w + ix[m]
        win = zbuf[idx] == sid[m]
        np.minimum.at(dbuf, idx[win], d2[m][win].astype(np.float32))
    for ox, oy in offs:
        ix = ix0 + ox; iy = iy0 + oy
        d2 = (ix - px) ** 2 + (iy - py) ** 2
        m = (d2 <= rad * rad) & (ix >= 0) & (ix < w) & (iy >= 0) & (iy < h)
        idx = iy[m] * w + ix[m]
        win = (zbuf[idx] == sid[m]) & (np.abs(dbuf[idx] - d2[m]) < 1e-4)
        ii = idx[win]
        cross = (((ix[m] - px[m]) * nxs[m] + (iy[m] - py[m]) * nys[m]) / (rad[m] + 1e-6))[win]
        out["cross"][ii] = cross
        out["t"][ii] = tt[m][win]
        out["nx"][ii] = nxs[m][win]
        out["ny"][ii] = nys[m][win]
    return zbuf.reshape(h, w), {k: v.reshape(h, w) for k, v in out.items()}


def _bake_tile(name, rng, ss=4):
    _x0, _y0, tw, th = TILES[name]
    if name == "solid":
        a = np.ones((th, tw), dtype=np.float32)
        return {"alpha": a, "gray": a * 0.8, "nx": a * 0.0, "ny": a * 0.0, "id": a * 0.5, "rough": a * 0.96}
    if name == "dense":
        strands = _long_tile_strands(rng, tw, 330, 9, 0.45, 0.80, 0.98, 1.45, 3.0)
    elif name == "clumpy":
        strands = _long_tile_strands(rng, tw, 210, 5, 0.86, 0.62, 0.97, 1.4, 6.0)
    elif name == "wispy":
        strands = _long_tile_strands(rng, tw, 84, 7, 0.78, 0.42, 0.95, 1.25, 7.0, margin=10.0)
    elif name == "fly":
        strands = _fly_tile_strands(rng, tw, 9)
    elif name == "fur":
        strands = _fur_tile_strands(rng, tw, 1550, 34.0, 56.0, 7.5, 1.75, edge=7.0, top=6.0)
    elif name == "sparse":
        strands = _fur_tile_strands(rng, tw, 170, 38.0, 70.0, 17.0, 1.35)
    elif name == "coil":
        strands = _coil_tile_strands(rng, tw, 250)
    elif name == "brow":
        strands = _fur_tile_strands(rng, tw, 135, 95.0, 150.0, 8.5, 1.55, edge=5.0, top=4.0, band=(4.0, 96.0))
    elif name == "lash":
        strands = _lash_tile_strands(rng, tw)
    else:
        raise KeyError(name)
    zbuf, attr = _raster_tile(strands, tw, th, rng, ss=ss)
    cover = (zbuf >= 0).astype(np.float32)
    n = max(1, len(strands))
    bright = np.array([st["bright"] for st in strands] + [0.0], dtype=np.float32)
    sid_rand = np.concatenate([rng.random(len(strands)), [0.0]]).astype(np.float32)
    depth = (zbuf.astype(np.float32) + 1.0) / n
    cyl = np.sqrt(np.clip(1.0 - attr["cross"] ** 2, 0.0, 1.0))
    gray = bright[zbuf] * (0.90 + 0.10 * attr["t"]) * (0.78 + 0.22 * depth) * (0.86 + 0.14 * cyl)
    if name == "lash":
        gray = 0.9 * (0.8 + 0.2 * cyl) + 0.0 * depth
    n_scale = 0.48 if name == "fur" else 0.8
    nx = attr["nx"] * attr["cross"] * n_scale
    ny = attr["ny"] * attr["cross"] * n_scale

    def down(a, weight=None):
        a = a.reshape(th, ss, tw, ss)
        if weight is None:
            return a.mean(axis=(1, 3))
        wt = weight.reshape(th, ss, tw, ss)
        return (a * wt).sum(axis=(1, 3)) / (wt.sum(axis=(1, 3)) + 1e-6)

    alpha = down(cover)
    xs_px = np.arange(tw) + 0.5
    alpha = alpha * (_smoothstep(0.5, 5.0, xs_px) * _smoothstep(0.5, 5.0, tw - xs_px))[None, :].astype(np.float32)
    if name == "fur":
        base_r, span_r = 0.90, 0.05
    elif name in ("sparse", "coil", "brow"):
        base_r, span_r = 0.85, 0.09
    else:
        base_r, span_r = 0.72, 0.16
    res = {"alpha": alpha, "gray": down(gray, cover), "nx": down(nx, cover) * np.minimum(1.0, alpha * 2.0),
           "ny": down(ny, cover) * np.minimum(1.0, alpha * 2.0), "id": down(sid_rand[zbuf], cover),
           "rough": down(base_r + span_r * sid_rand[zbuf], cover)}
    # Bleed strand color into empty texels so bilinear filtering never pulls in black fringes.
    g = res["gray"]; filled = alpha > 0.02
    for _ in range(6):
        acc = np.zeros_like(g); cnt = np.zeros_like(g)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            acc += np.roll(g * filled, (dy, dx), axis=(0, 1)); cnt += np.roll(filled.astype(np.float32), (dy, dx), axis=(0, 1))
        grow = (~filled) & (cnt > 0)
        g = np.where(grow, acc / np.maximum(cnt, 1.0), g); filled = filled | grow
    res["gray"] = np.where(filled, g, 0.8)
    res["rough"] = np.where(alpha > 0.02, res["rough"], 0.80)
    res["id"] = np.where(alpha > 0.02, res["id"], 0.5)
    return res


def bake_atlas(seed=1207):
    """Returns float32 arrays in image row order (row 0 = top): color RGBA, normal RGB, data RGB."""
    with open(__file__, "rb") as fh:
        key = hashlib.sha1(fh.read().split(b"# ATLAS-KEY-END")[0] + str(seed).encode()).hexdigest()[:16]
    cache = os.path.join(CACHE_DIR, f"atlas_{key}.npz")
    if os.path.exists(cache):
        z = np.load(cache)
        return z["color"], z["normal"], z["data"]
    size = ATLAS_SIZE
    color = np.zeros((size, size, 4), dtype=np.float32); color[:, :, :3] = 0.8
    normal = np.zeros((size, size, 3), dtype=np.float32); normal[:, :, 0:2] = 0.5; normal[:, :, 2] = 1.0
    data = np.zeros((size, size, 3), dtype=np.float32); data[:, :, 0] = 0.5; data[:, :, 1] = 0.80
    for i, name in enumerate(TILES):
        x0, y0, tw, th = TILES[name]
        t = _bake_tile(name, np.random.default_rng(seed + 17 * i))
        sl = (slice(y0, y0 + th), slice(x0, x0 + tw))
        color[sl + (slice(0, 3),)] = t["gray"][:, :, None]
        color[sl + (3,)] = t["alpha"]
        nz = np.sqrt(np.clip(1.0 - t["nx"] ** 2 - t["ny"] ** 2, 0.05, 1.0))
        normal[sl + (0,)] = 0.5 + 0.5 * t["nx"]
        normal[sl + (1,)] = 0.5 - 0.5 * t["ny"]
        normal[sl + (2,)] = 0.5 + 0.5 * nz
        data[sl + (0,)] = t["id"]
        data[sl + (1,)] = t["rough"]
    os.makedirs(CACHE_DIR, exist_ok=True)
    np.savez_compressed(cache, color=color, normal=normal, data=data)
    return color, normal, data
# ATLAS-KEY-END


def _write_png(path, img_u8):
    """8-bit PNG writer (RGB or RGBA) with the Up filter, which suits vertical strands."""
    h, w, ch = img_u8.shape
    prev = np.zeros((w, ch), dtype=np.int16)
    raw = bytearray()
    for y in range(h):
        row = img_u8[y].astype(np.int16)
        raw.append(2)
        raw.extend(((row - prev) & 0xFF).astype(np.uint8).tobytes())
        prev = row

    def chunk(tag, payload):
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n")
        fh.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6 if ch == 4 else 2, 0, 0, 0)))
        fh.write(chunk(b"IDAT", zlib.compress(bytes(raw), 9)))
        fh.write(chunk(b"IEND", b""))


def _half(img):
    h, w, c = img.shape
    return img.reshape(h // 2, 2, w // 2, 2, c).mean(axis=(1, 3))


def _load_packed(name, path, colorspace):
    img = bpy.data.images.load(path, check_existing=False)
    img.name = name
    img.colorspace_settings.name = colorspace
    img.pack()
    return img


def _save_jpeg(name, rgb, quality):
    h, w, _ = rgb.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = rgb[::-1]
    tmp = bpy.data.images.new(name + "_tmp", width=w, height=h, alpha=False)
    tmp.colorspace_settings.name = "Non-Color"
    tmp.pixels.foreach_set(rgba.ravel())
    path = os.path.join(CACHE_DIR, name + ".jpg")
    st = bpy.context.scene.render.image_settings
    prev = (st.file_format, st.quality, st.color_mode)
    st.file_format = "JPEG"; st.quality = int(quality); st.color_mode = "RGB"
    tmp.filepath_raw = path
    tmp.file_format = "JPEG"
    tmp.save()
    bpy.data.images.remove(tmp)
    st.file_format, st.quality, st.color_mode = prev
    return _load_packed(name, path, "Non-Color")


def _atlas_images():
    names = ("tex_hair_atlas_color", "tex_hair_atlas_normal", "tex_hair_atlas_data")
    if all(n in bpy.data.images for n in names):
        return tuple(bpy.data.images[n] for n in names)
    color, normal, data = bake_atlas()
    os.makedirs(CACHE_DIR, exist_ok=True)
    c8 = np.clip(np.round(color * 255.0), 0, 255).astype(np.uint8)
    c8[:, :, :3] = (c8[:, :, :3] // 16) * 16 + 8
    c8[:, :, 3] = np.where(c8[:, :, 3] < 10, 0, np.minimum(255, (c8[:, :, 3].astype(np.int32) + 8) // 17 * 17)).astype(np.uint8)
    png = os.path.join(CACHE_DIR, "tex_hair_atlas_color.png")
    _write_png(png, c8)
    img_c = _load_packed("tex_hair_atlas_color", png, "sRGB")
    img_n = _save_jpeg("tex_hair_atlas_normal", _half(normal), 68)
    img_d = _save_jpeg("tex_hair_atlas_data", _half(data), 74)
    return img_c, img_n, img_d


def get_hair_material(archetype_name, base_color=(1.0, 1.0, 1.0)):
    """
    One material per character ("mat_hair_card_<archetype>"); all of them share the three atlas
    textures. base_color (linear RGB) is exported as baseColorFactor and carries the absolute
    hair color, so the 8-bit vertex colors only hold the relative variation.
    """
    name = MATERIAL_PREFIX + archetype_name
    img_c, img_n, img_d = _atlas_images()
    mat = bpy.data.materials.new(name)
    mat.use_backface_culling = False
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.025
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = img_c
    vcol = nt.nodes.new("ShaderNodeVertexColor"); vcol.layer_name = "Color"
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    nt.links.new(tex.outputs["Color"], mix.inputs[6])
    mix.inputs[7].default_value = (float(base_color[0]), float(base_color[1]), float(base_color[2]), 1.0)
    mix2 = nt.nodes.new("ShaderNodeMix"); mix2.data_type = "RGBA"; mix2.blend_type = "MULTIPLY"
    mix2.inputs["Factor"].default_value = 1.0
    nt.links.new(mix.outputs[2], mix2.inputs[6])
    nt.links.new(vcol.outputs["Color"], mix2.inputs[7])
    nt.links.new(mix2.outputs[2], bsdf.inputs["Base Color"])
    amul = nt.nodes.new("ShaderNodeMath"); amul.operation = "MULTIPLY"
    nt.links.new(tex.outputs["Alpha"], amul.inputs[0])
    nt.links.new(vcol.outputs["Alpha"], amul.inputs[1])
    nt.links.new(amul.outputs["Value"], bsdf.inputs["Alpha"])
    dtex = nt.nodes.new("ShaderNodeTexImage"); dtex.image = img_d
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(dtex.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    ntex = nt.nodes.new("ShaderNodeTexImage"); ntex.image = img_n
    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 0.26
    nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    if hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    return mat


def tile_uv(name, u, v):
    """Map tile-local (u across 0..1, v root-to-tip 0..1) to atlas UV (V up)."""
    x0, y0, tw, th = TILES[name]
    inset = 1.5
    px = x0 + inset + u * (tw - 2 * inset)
    py = y0 + inset + v * (th - 2 * inset)
    return px / ATLAS_SIZE, 1.0 - py / ATLAS_SIZE


# ---------------------------------------------------------------------------
# Head fit: landmarks and surface queries on the skin faces of any head mesh.
# ---------------------------------------------------------------------------
class HeadFit:
    def __init__(self, head_obj, landmarks=None, seed=0):
        me = head_obj.data
        me.calc_loop_triangles()
        co = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3).astype(np.float64)
        tris = np.empty(len(me.loop_triangles) * 3, dtype=np.int32)
        me.loop_triangles.foreach_get("vertices", tris)
        tris = tris.reshape(-1, 3)
        tmat = np.empty(len(me.loop_triangles), dtype=np.int32)
        me.loop_triangles.foreach_get("material_index", tmat)
        names = [(m.name if m else "") for m in me.materials] or [""]
        eye_ids = [i for i, n in enumerate(names) if EYE_RE.search(n) and not NOT_EYE_RE.search(n)]
        cap_ids = [i for i, n in enumerate(names) if CAP_RE.search(n) and i not in eye_ids]
        skin_ids = [i for i, n in enumerate(names) if SKIN_RE.search(n) and i not in eye_ids and i not in cap_ids]
        if not skin_ids:
            skin_ids = [i for i in range(len(names)) if i not in eye_ids and i not in cap_ids]
        st = tris[np.isin(tmat, skin_ids)]
        self.V = co
        self.T = st
        fn = np.cross(co[st[:, 1]] - co[st[:, 0]], co[st[:, 2]] - co[st[:, 0]])
        self.tri_area = 0.5 * np.linalg.norm(fn, axis=1)
        vn = np.zeros_like(co)
        for k in range(3):
            np.add.at(vn, st[:, k], fn)
        self.VN = _norm(vn)
        # Quads are not planar and the glTF exporter may split them along the other diagonal, so the
        # collision surface holds both splits of every skin quad. Hair then clears either version.
        alt = []
        skin_set = set(skin_ids)
        for poly in me.polygons:
            if poly.loop_total == 4 and poly.material_index in skin_set:
                a, b, c, d = poly.vertices
                alt.extend(((a, b, d), (b, c, d), (a, b, c), (a, c, d)))
        bvh_tris = np.concatenate([st, np.array(alt, dtype=np.int32)]) if alt else st
        self.T = bvh_tris
        self.T_sample = st
        self.bvh = BVHTree.FromPolygons([tuple(v) for v in co], [tuple(int(i) for i in t) for t in bvh_tris], all_triangles=True)
        ct = tris[np.isin(tmat, cap_ids)]
        self.cap_bvh = BVHTree.FromPolygons([tuple(v) for v in co], [tuple(int(i) for i in t) for t in ct], all_triangles=True) if len(ct) else None
        self.cap_min_z = float(co[np.unique(ct), 2].min()) if len(ct) else None
        sv = co[np.unique(st)]

        # Eyes: from landmarks, else from the eyeball faces, else from proportions.
        lm = landmarks or {}
        et = tris[np.isin(tmat, eye_ids)]
        self.eye_radius = 0.0122
        if "eye_l" in lm and "eye_r" in lm:
            e1, e2 = np.array(lm["eye_l"], dtype=np.float64), np.array(lm["eye_r"], dtype=np.float64)
        elif len(et):
            ev = co[np.unique(et)]
            mx = float(np.median(ev[:, 0]))
            ea, eb_ = ev[ev[:, 0] > mx], ev[ev[:, 0] <= mx]
            e1, e2 = 0.5 * (ea.min(axis=0) + ea.max(axis=0)), 0.5 * (eb_.min(axis=0) + eb_.max(axis=0))
            self.eye_radius = float(np.clip(0.25 * ((ea[:, 0].max() - ea[:, 0].min()) + (ea[:, 2].max() - ea[:, 2].min())), 0.009, 0.016))
        else:
            top = float(sv[:, 2].max())
            cxm = float(np.median(sv[sv[:, 2] > top - 0.1, 0]))
            ym = float(sv[sv[:, 2] > top - 0.12, 1].min())
            e1, e2 = np.array([cxm + 0.032, ym + 0.02, top - 0.118]), np.array([cxm - 0.032, ym + 0.02, top - 0.118])
        self.eyes = (e1, e2) if e1[0] > e2[0] else (e2, e1)   # (+x eye, -x eye)
        self.eye_mid = 0.5 * (e1 + e2)
        self.ipd = float(abs(e1[0] - e2[0]))
        self.cx = float(self.eye_mid[0])
        self.eye_z = float(self.eye_mid[2])
        upper = sv[sv[:, 2] > self.eye_z + 0.02]
        self.fy = -1.0 if self.eye_mid[1] < float(upper[:, 1].mean()) else 1.0
        self.F = np.array([0.0, self.fy, 0.0])
        self.U = np.array([0.0, 0.0, 1.0])
        self.top_z = float(sv[np.abs(sv[:, 0] - self.cx) < 0.04, 2].max())
        self.H = self.top_z - self.eye_z
        self.k = 1.0

        band = (sv[:, 2] > self.eye_z + 0.035) & (sv[:, 2] < self.eye_z + 0.075)
        self.W = float(np.percentile(np.abs(sv[band, 0] - self.cx), 99.5))
        # Ears: the most lateral skin behind the eyes, between nose base and brow height.
        eb = (sv[:, 2] > self.eye_z - 0.05) & (sv[:, 2] < self.eye_z + 0.022) & ((sv[:, 1] - self.eye_mid[1]) * self.fy < -0.05)
        self.ears = []
        for sgn in (1.0, -1.0):
            cand = sv[eb & ((sv[:, 0] - self.cx) * sgn > 0)]
            if len(cand) < 8:
                self.ears.append(np.array([self.cx + sgn * self.W, self.eye_mid[1] - self.fy * 0.085, self.eye_z - 0.012]))
                continue
            lat = (cand[:, 0] - self.cx) * sgn
            pinna = cand[lat > lat.max() - 0.012]
            self.ears.append(np.array([self.cx + sgn * float(lat.max()), float(pinna[:, 1].mean()) + self.fy * 0.005, float(0.5 * (pinna[:, 2].min() + pinna[:, 2].max()))]))
        self.ear_y = float(0.5 * (self.ears[0][1] + self.ears[1][1]))
        self.ear_z = float(0.5 * (self.ears[0][2] + self.ears[1][2]))
        self.k = float(np.clip(0.5 * (self.W / 0.078 + self.H / 0.122), 0.8, 1.4))   # head scale vs an average adult head
        self.C = np.array([self.cx, self.ear_y, self.eye_z + 0.25 * self.H])
        hit = self.ray(np.array([self.cx, self.ear_y + self.fy * 0.4, self.eye_z + 0.45 * self.H]), -self.F, 0.8)
        self.Df = float((hit[0][1] - self.ear_y) * self.fy) if hit else 0.095
        hit = self.ray(np.array([self.cx, self.ear_y - self.fy * 0.4, self.eye_z + 0.3 * self.H]), self.F, 0.8)
        self.Db = float(-(hit[0][1] - self.ear_y) * self.fy) if hit else 0.10
        wh = self.surface(_norm(-0.42 * self.F + 1.0 * self.U))
        self.whorl = wh[0] if wh else np.array([self.cx, self.ear_y - self.fy * 0.03, self.top_z])
        rs = np.random.default_rng(seed)
        # Gentle low-frequency organic hairline asymmetry (zero high-frequency scalloped lobes on forehead/temples).
        self._noise = [(amp, freq, rs.uniform(0, 6.28)) for amp, freq in ((0.0032, 0.055), (0.0014, 0.11))]
        self._face_landmarks()

    # -- queries ------------------------------------------------------------
    def ray(self, origin, direction, dist=1.0, bvh=None):
        loc, nrm, idx, d = (bvh or self.bvh).ray_cast(Vector(origin), Vector(direction), dist)
        if loc is None:
            return None
        return np.array(loc), np.array(nrm), idx, d

    def surface(self, direction, origin=None):
        """Outermost skin point seen from far outside along -direction (through C by default)."""
        o = self.C if origin is None else origin
        hit = self.ray(o + np.asarray(direction) * 0.45, -np.asarray(direction), 0.6)
        if hit is None:
            return None
        return hit[0], self.smooth_normal(hit[0], hit[2], hit[1])

    def smooth_normal(self, loc, idx, face_n):
        tv = self.T[idx]
        w = 1.0 / (np.linalg.norm(self.V[tv] - loc, axis=1) + 1e-5)
        n = _norm((self.VN[tv] * w[:, None]).sum(axis=0))
        return n if float(n @ face_n) > 0.0 else np.asarray(face_n)

    def nearest(self, p):
        loc, nrm, idx, d = self.bvh.find_nearest(Vector(p))
        loc = np.array(loc); nrm = np.array(nrm)
        sd = d if float((np.asarray(p) - loc) @ nrm) >= 0.0 else -d
        return loc, self.smooth_normal(loc, idx, nrm), sd

    def front_hit(self, x, z):
        hit = self.ray(np.array([x, self.ear_y + self.fy * 0.4, z]), -self.F, 0.8)
        if hit is None:
            return None
        return hit[0], self.smooth_normal(hit[0], hit[2], hit[1])

    def under_cap(self, p, n, reach=0.05):
        if self.cap_bvh is None:
            return False
        if self.ray(np.asarray(p) + np.asarray(n) * 0.0005, n, reach, self.cap_bvh) is None:
            return False
        slant = _norm(np.asarray(n) - 1.4 * self.U)
        return self.ray(np.asarray(p) + np.asarray(n) * 0.0005, slant, reach, self.cap_bvh) is not None

    def near_cap(self, p, clear=0.003):
        if self.cap_bvh is None:
            return False
        loc, _n, _i, d = self.cap_bvh.find_nearest(Vector(p))
        return loc is not None and d < clear

    # -- face landmarks -------------------------------------------------------
    def _face_landmarks(self):
        zs = self.eye_z + np.arange(0.02, -0.175, -0.001)
        prof = np.full(len(zs), np.nan)
        for i, z in enumerate(zs):
            h = self.front_hit(self.cx, float(z))
            if h is not None:
                prof[i] = (h[0][1] - self.ear_y) * self.fy
        ok = ~np.isnan(prof)
        prof = np.where(ok, prof, np.nanmin(prof) if ok.any() else 0.0)
        k = np.ones(5) / 5.0
        sm = np.convolve(np.pad(prof, 2, mode="edge"), k, mode="valid")
        dz = self.eye_z - zs
        nose_i = int(np.argmax(np.where((dz > 0.015) & (dz < 0.065), sm, -1e9)))
        self.nose_tip_z = float(zs[nose_i])
        self.nose_fwd = float(sm[nose_i])
        ext = []
        want_min = True
        last = nose_i
        ref = sm[nose_i]
        i = nose_i + 1
        while i < len(sm) - 3 and len(ext) < 6:
            win = sm[i:i + 4]
            if want_min and sm[i] <= win.min() + 1e-6 and ref - sm[i] > 0.0012 and i - last >= 3:
                ext.append(i); want_min = False; ref = sm[i]; last = i
            elif (not want_min) and sm[i] >= win.max() - 1e-6 and sm[i] - ref > 0.0007 and i - last >= 3:
                ext.append(i); want_min = True; ref = sm[i]; last = i
            else:
                ref = min(ref, sm[i]) if not want_min else max(ref, sm[i])
            i += 1
        # Chin: lowest front point before the profile falls back to the neck.
        low = np.where((dz > 0.085) & (dz < 0.165))[0]
        pog_i = int(low[np.argmax(sm[low])]) if len(low) else len(sm) - 1
        men_i = pog_i
        while men_i < len(sm) - 1 and sm[men_i] > sm[pog_i] - 0.022:
            men_i += 1
        men_i = min(men_i, pog_i + 16)   # a forward collar or neck must not drag the chin down
        self.chin_z = float(zs[men_i])
        self.chin_fwd = float(sm[pog_i])
        e2c = self.eye_z - self.chin_z
        self.subnasale_z = self.eye_z - 0.40 * e2c
        self.mouth_z = self.eye_z - 0.60 * e2c
        if len(ext) >= 3:
            sn, _ul, stm = (float(zs[j]) for j in ext[:3])
            if 0.30 * e2c < self.eye_z - sn < 0.50 * e2c and 0.50 * e2c < self.eye_z - stm < 0.72 * e2c:
                self.subnasale_z, self.mouth_z = sn, stm
        self.mouth_hw = 0.39 * self.ipd
        # Brow ridge height at each pupil column.
        self.brow_z = []
        for e in self.eyes:
            best, best_f = self.eye_z + 0.023, -1e9
            for z in np.arange(self.eye_z + 0.013, self.eye_z + 0.036, 0.001):
                h = self.front_hit(float(e[0]), float(z))
                if h is not None and (h[0][1] - self.ear_y) * self.fy > best_f + 1e-5:
                    best_f, best = (h[0][1] - self.ear_y) * self.fy, float(z)
            prop = self.eye_z + 0.26 * self.ipd
            self.brow_z.append(float(np.clip(best - 0.001, prop - 0.002, prop + 0.002)))

    # -- scalp parameterization ------------------------------------------------
    def scalp_coords(self, P):
        P = np.atleast_2d(P)
        lat = P[:, 0] - self.cx
        fwd = (P[:, 1] - self.ear_y) * self.fy
        fn = np.where(fwd > 0, fwd / self.Df, fwd / self.Db)
        a = np.degrees(np.arctan2(np.abs(lat) / self.W, fn))
        zn = (P[:, 2] - self.eye_z) / self.H
        return a, zn, np.sign(lat) * a, fwd, lat

    def ear_mask(self, P, grow=1.0):
        P = np.atleast_2d(P)
        m = np.zeros(len(P), dtype=bool)
        k = getattr(self, "k", 1.0)
        for e in self.ears:
            sgn = 1.0 if e[0] > self.cx else -1.0
            lat = (P[:, 0] - self.cx) * sgn
            df = (P[:, 1] - e[1]) * self.fy
            dz = P[:, 2] - e[2]
            # Full anatomical pinna bounds: clears helix, tragus, and earlobe cleanly so short hair never drapes black cards over ears.
            rf = np.where(df > 0, 0.025, 0.028) * k * grow
            rz = np.where(dz > 0, 0.032, 0.036) * k * grow
            m |= (lat > 0.65 * abs(e[0] - self.cx)) & ((df / rf) ** 2 + (dz / rz) ** 2 < 1.0)
        return m

    def ear_clear(self, P, grow=1.0, soft=0.26):
        """Smooth 0..1 ear clearance mask (0 over the ear pinna, feathered smoothly outward without staircase scallops)."""
        P = np.atleast_2d(P)
        clr = np.ones(len(P), dtype=np.float64)
        k = getattr(self, "k", 1.0)
        for e in self.ears:
            sgn = 1.0 if e[0] > self.cx else -1.0
            lat = (P[:, 0] - self.cx) * sgn
            df = (P[:, 1] - e[1]) * self.fy
            dz = P[:, 2] - e[2]
            rf = np.where(df > 0, 0.025, 0.028) * k * grow
            rz = np.where(dz > 0, 0.032, 0.036) * k * grow
            r = np.sqrt((df / rf) ** 2 + (dz / rz) ** 2)
            lat_w = _smoothstep(0.58 * abs(e[0] - self.cx), 0.70 * abs(e[0] - self.cx), lat)
            ec = 1.0 - lat_w * (1.0 - _smoothstep(0.95, 0.95 + soft, r))
            clr = np.minimum(clr, ec)
        return clr

    def hairline(self, a_signed, hl):
        a = np.abs(a_signed)
        f0, rec, sb, nape = hl.get("f0", 0.55), hl.get("rec", 0.06), hl.get("sb", -0.12), hl.get("nape", -0.62)
        xs = [0, 20, 38, 55, 64, 70, 76, 82, 102, 109, 123, 142, 180]
        ys = [f0 - hl.get("peak", 0.0), f0 + 0.01, f0 + rec, hl.get("tp", 0.30), 0.11, sb, sb, 0.15, 0.14, -0.20, -0.46, nape, nape + hl.get("nape_mid", 0.03)]
        h = np.interp(a, xs, ys)
        for amp, freq, ph in self._noise:
            h = h + amp * hl.get("rough", 1.0) * np.sin(a_signed * freq + ph)
        return h

    def density(self, P, hl):
        """Hair density 0..1 at skin points for a hairline spec (feathered edge, ears smoothly cleared)."""
        a, zn, a_s, _fwd, _lat = self.scalp_coords(P)
        d = zn - self.hairline(a_s, hl)
        rho = _smoothstep(0.0, hl.get("soft", 0.075), d)
        rho = rho * self.ear_clear(P, grow=1.04, soft=0.28)
        return rho, d

    def sample_surface(self, n, rng, z_min=None, z_max=None):
        T = self.T_sample
        cen = self.V[T].mean(axis=1)
        fn = np.cross(self.V[T[:, 1]] - self.V[T[:, 0]], self.V[T[:, 2]] - self.V[T[:, 0]])
        ok = ((fn * (cen - self.C)).sum(axis=1) > 0)
        if z_min is not None:
            ok &= cen[:, 2] > z_min
        if z_max is not None:
            ok &= cen[:, 2] < z_max
        pr = self.tri_area * ok
        pr = pr / pr.sum()
        ti = rng.choice(len(T), size=n, p=pr)
        r1 = np.sqrt(rng.random(n)); r2 = rng.random(n)
        w = np.stack([1 - r1, r1 * (1 - r2), r1 * r2], axis=1)
        tv = T[ti]
        P = (self.V[tv] * w[:, :, None]).sum(axis=1)
        N = _norm((self.VN[tv] * w[:, :, None]).sum(axis=1))
        return P, N


def poisson_pick(P, radius, rng, weight=None, limit=None):
    """Greedy Poisson-disk thinning. radius may be a scalar or a per-point array."""
    rad = np.full(len(P), radius, dtype=np.float64) if np.isscalar(radius) else np.asarray(radius, dtype=np.float64)
    order = rng.permutation(len(P)) if weight is None else np.argsort(-(weight + rng.random(len(P)) * 0.5))
    cell = float(rad.min())
    grid = {}
    picked = []
    reach = int(math.ceil(float(rad.max()) / cell))
    for i in order:
        p = P[i]
        key = (int(p[0] // cell), int(p[1] // cell), int(p[2] // cell))
        ok = True
        r2 = rad[i] * rad[i]
        for dx in range(-reach, reach + 1):
            for dy in range(-reach, reach + 1):
                for dz in range(-reach, reach + 1):
                    for j in grid.get((key[0] + dx, key[1] + dy, key[2] + dz), ()):
                        q = P[j]
                        if (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 + (p[2] - q[2]) ** 2 < r2:
                            ok = False
                            break
                    if not ok:
                        break
                if not ok:
                    break
            if not ok:
                break
        if ok:
            grid.setdefault(key, []).append(i)
            picked.append(i)
            if limit and len(picked) >= limit:
                break
    return np.array(picked, dtype=np.int64)


# ---------------------------------------------------------------------------
# Card mesh accumulator
# ---------------------------------------------------------------------------
class CardMesh:
    def __init__(self):
        self.v, self.n, self.uv, self.col, self.quads = [], [], [], [], []
        self.count = 0
        self.stats = {}

    def add_grid(self, P, N, UV, rt, card_id, col, tag="card"):
        """P, N: (rows, cols, 3); UV: (rows, cols, 2); rt: (rows,) root-to-tip; col: (rows, cols, 4) linear RGBA."""
        rows, cols = P.shape[0], P.shape[1]
        base = self.count
        self.v.append(P.reshape(-1, 3)); self.n.append(N.reshape(-1, 3)); self.uv.append(UV.reshape(-1, 2))
        self.col.append(np.clip(col.reshape(-1, 4), 0.0, 4.0))
        for r in range(rows - 1):
            for c in range(cols - 1):
                a = base + r * cols + c
                self.quads.append((a, a + 1, a + cols + 1, a + cols))
        self.count += rows * cols
        self.stats[tag] = self.stats.get(tag, 0) + rows * cols

    def add_indexed(self, P, N, UV, col, quads, tag="cap"):
        base = self.count
        self.v.append(P); self.n.append(N); self.uv.append(UV); self.col.append(np.clip(col, 0.0, 4.0))
        self.quads.extend(tuple(base + int(i) for i in q) for q in quads)
        self.count += len(P)
        self.stats[tag] = self.stats.get(tag, 0) + len(P)

    def base_color(self):
        col = np.concatenate(self.col)
        return np.clip(np.percentile(col[:, :3], 99.5, axis=0), 0.02, 1.0)

    def to_object(self, name, material, armature, head_bone_name, like=None, base_color=(1.0, 1.0, 1.0)):
        v = np.concatenate(self.v); n = _norm(np.concatenate(self.n)); uv = np.concatenate(self.uv)
        col = np.concatenate(self.col)
        col[:, :3] = np.clip(col[:, :3] / np.asarray(base_color)[None, :], 0.0, 1.0)
        me = bpy.data.meshes.new(name + "_mesh")
        me.from_pydata([tuple(p) for p in v], [], self.quads)
        me.update()
        loops = np.empty(len(me.loops), dtype=np.int32)
        me.loops.foreach_get("vertex_index", loops)
        uvl = me.uv_layers.new(name="UVMap")
        uvl.data.foreach_set("uv", uv[loops].astype(np.float32).ravel())
        ca = me.color_attributes.new("Color", "BYTE_COLOR", "CORNER")
        ca.data.foreach_set("color", col[loops].astype(np.float32).ravel())
        me.color_attributes.active_color = ca
        me.color_attributes.render_color_index = 0
        for poly in me.polygons:
            poly.use_smooth = True
        me.normals_split_custom_set_from_vertices([tuple(x) for x in n])
        me.materials.append(material)
        obj = bpy.data.objects.new(name, me)
        coll = like.users_collection[0] if like is not None and like.users_collection else bpy.context.collection
        coll.objects.link(obj)
        obj.parent = armature
        if like is not None:
            obj.matrix_parent_inverse = like.matrix_parent_inverse.copy()
            obj.matrix_basis = like.matrix_basis.copy()
        if armature is not None:
            names = [b.name for b in armature.data.bones] if armature.type == "ARMATURE" else [head_bone_name]
            for bn in names:
                obj.vertex_groups.new(name=bn)
            if head_bone_name not in obj.vertex_groups:
                obj.vertex_groups.new(name=head_bone_name)
            obj.vertex_groups[head_bone_name].add(list(range(len(v))), 1.0, "REPLACE")
            if armature.type == "ARMATURE":
                mod = obj.modifiers.new("Armature", "ARMATURE")
                mod.object = armature
        return obj


class Palette:
    """Hair color as a vertex-color multiplier over the neutral strand atlas (linear RGB)."""

    def __init__(self, base_srgb, tip_srgb=None, gray_srgb=(0.80, 0.80, 0.79), gray=0.0, gray_fn=None, var=0.06):
        self.base = _srgb_to_linear(base_srgb) / 0.50
        self.tip = _srgb_to_linear(tip_srgb if tip_srgb is not None else base_srgb) / 0.50
        self.gray_col = _srgb_to_linear(gray_srgb) / 0.50
        self.gray = gray
        self.gray_fn = gray_fn
        self.var = var

    def card(self, rng, a=0.0, zn=0.5, solid=False):
        g = self.gray if self.gray_fn is None else self.gray_fn(a, zn)
        k = float(np.clip(1.0 + rng.normal(0.0, self.var), 0.6, 1.5))
        if g > 0.0 and not solid:
            w = float(np.clip(g * rng.uniform(0.55, 1.35), 0.0, 1.0))
            return (self.base * (1 - w) + self.gray_col * w) * k, (self.tip * (1 - w) + self.gray_col * w) * k
        return self.base * k, self.tip * k

    @staticmethod
    def shade(pair, rt, ao):
        root, tip = pair
        rt = np.asarray(rt)[:, None]
        rt = rt * 0.45
        return (root * (1 - rt) + tip * rt) * np.asarray(ao)[:, None]


# ---------------------------------------------------------------------------
# Groom primitives
# ---------------------------------------------------------------------------
def _proj(v, n):
    return _norm(v - n * float(np.dot(v, n)))


def _rot_about(v, axis, ang):
    c, s = math.cos(ang), math.sin(ang)
    return v * c + np.cross(axis, v) * s + axis * float(np.dot(axis, v)) * (1 - c)


def grow_card(fit, mesh, rng, p0, n0, flow, pal_pair, *, length, width, nseg=4, lift=0.2, off=(0.001, 0.005),
              hug=0.8, gravity=0.0, stiff=0.5, tile="dense", wave=(0.0, 1.0), twist=0.0, ao=(0.8, 1.0), alpha=(1.0, 0.0),
              cols=2, camber=0.0, trim_z=None, ear_stop=True, normal_bend=0.88, taper=0.2, tag="card", width_tip=None,
              min_len=0.3, max_off=None, v_span=1.0, step=None, root_alpha=0.1):
    k = fit.k
    length, width, off = length * k, width * k, (off[0] * k, off[1] * k)
    width_tip = None if width_tip is None else width_tip * k
    max_off = None if max_off is None else max_off * k
    step = None if step is None else step * k
    wave = (wave[0] * k, wave[1])
    t0 = flow(p0, n0)
    d = _norm(t0 * (1.0 - lift) + n0 * lift)
    pts = [p0 + n0 * off[0]]
    nrm = [n0]
    ds = length / nseg if step is None else step
    steps = nseg if trim_z is None else 60
    grav = -fit.U * gravity
    for i in range(1, steps + 1):
        s = min(1.0, i / nseg)
        p = pts[-1] + d * ds
        q, nq, sd = fit.nearest(p)
        want = off[0] + (off[1] - off[0]) * s
        if sd < want:
            p = q + nq * want
        elif hug > 0.0 and sd < 0.06:
            p = q + nq * (want + (sd - want) * (1.0 - hug))
        if max_off is not None and sd > max_off:
            p = q + nq * max_off
        if ear_stop and fit.ear_mask(p[None, :], 1.08)[0] and abs(p[0] - fit.cx) > 0.50 * fit.W:
            break
        if fit.cap_bvh is not None and fit.near_cap(p, 0.0035):
            break
        pts.append(p)
        nrm.append(nq)
        if trim_z is not None and p[2] <= trim_z:
            break
        d_act = _norm(p - pts[-2])
        d = _norm(d_act * stiff + flow(q, nq) * (1.0 - stiff) + grav)
        into = float(np.dot(d, nq))
        if into < 0.0 and sd < want + 0.004:
            d = _norm(d - nq * into)
    if len(pts) < 2 or (len(pts) - 1) < max(1, int(math.ceil(min_len * nseg))) and trim_z is None:
        return False
    pts = np.array(pts); nrm = np.array(nrm)
    if trim_z is not None and len(pts) > 3:
        cum = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
        tt = np.linspace(0.0, cum[-1], int(np.clip(round(cum[-1] / (0.026 * k)), 2, nseg)) + 1)
        pts = np.stack([np.interp(tt, cum, pts[:, k]) for k in range(3)], axis=1)
        nrm = _norm(np.stack([np.interp(tt, cum, nrm[:, k]) for k in range(3)], axis=1))
    m = len(pts)
    for _ in range(2 if m > 3 else 0):   # relax kinks left by collision pushes
        pts[1:-1] = 0.5 * pts[1:-1] + 0.25 * (pts[:-2] + pts[2:])
        nrm[1:-1] = _norm(0.5 * nrm[1:-1] + 0.25 * (nrm[:-2] + nrm[2:]))
    rt = np.linspace(0.0, 1.0, m)
    tang = _norm(np.gradient(pts, axis=0))
    side = _norm(np.cross(tang, nrm))
    if twist:
        tw = rng.normal(0.0, twist)
        side = np.array([_rot_about(side[i], tang[i], tw * (0.3 + 0.7 * rt[i])) for i in range(m)])
    if wave[0]:
        ph = rng.uniform(0, 6.28)
        pts = pts + side * (wave[0] * np.sin(rt * wave[1] * 6.28 + ph) * rt)[:, None]
        pts = pts + nrm * (wave[0] * 0.5 * np.cos(rt * wave[1] * 6.28 + ph) * rt)[:, None]
    cn = _norm(np.cross(side, tang))
    cn = np.where((cn * nrm).sum(axis=1, keepdims=True) < 0, -cn, cn)
    wt = width if width_tip is None else width_tip
    hw = 0.5 * (width + (wt - width) * rt) * (1.0 - taper * rt ** 2)
    us = np.linspace(-1.0, 1.0, cols)
    P = pts[:, None, :] + side[:, None, :] * (hw[:, None] * us[None, :])[:, :, None] + cn[:, None, :] * (camber * width * (1.0 - us ** 2))[None, :, None]
    bn = _norm(nrm * normal_bend + cn * (1.0 - normal_bend))
    N = _norm(bn[:, None, :] + side[:, None, :] * (us[None, :] * 0.12)[:, :, None])
    flip = rng.random() < 0.5
    uu = (1.0 - (us + 1.0) * 0.5) if flip else (us + 1.0) * 0.5
    UV = np.empty((m, cols, 2))
    for r in range(m):
        for c in range(cols):
            UV[r, c] = tile_uv(tile, float(uu[c]), float(rt[r]) * v_span)
    aov = ao[0] + (ao[1] - ao[0]) * _smoothstep(0.0, 0.55, rt)
    rgb = Palette.shade(pal_pair, rt, aov)
    al = (alpha[0] + (alpha[1] - alpha[0]) * _smoothstep(0.5, 1.0, rt)) * (root_alpha + (1.0 - root_alpha) * _smoothstep(0.0, 0.22, rt))
    al_grid = np.repeat(al[:, None], cols, axis=1)
    if ear_stop:
        ec = fit.ear_clear(P.reshape(-1, 3), 1.04, soft=0.26).reshape(m, cols)
        if (ec[0] < 0.42).any() or (ec < 0.50).mean() > 0.36:
            return False
        al_grid = al_grid * _smoothstep(0.24, 0.72, ec)
    col = np.concatenate([np.repeat(rgb[:, None, :], cols, axis=1), al_grid[:, :, None]], axis=2)
    mesh.add_grid(P, N, UV, rt, rng.random(), col, tag)
    return True


def surface_patch(fit, mesh, rng, p0, direction, pal_pair, *, length, width, tile="fur", off=(0.0006, 0.0012),
                  rows=3, cols=3, ao=(0.75, 1.0), alpha=1.0, alpha_edge=None, tag="patch", u_rng=(0.0, 1.0), v_rng=(0.0, 1.0)):
    """A small card that conforms to the skin: every vertex is snapped to the surface plus an offset."""
    length, width, off = length * fit.k, width * fit.k, (off[0] * fit.k, off[1] * fit.k)
    q, n, _sd = fit.nearest(p0)
    t = _proj(np.asarray(direction, dtype=np.float64), n)
    side = _norm(np.cross(t, n))
    P = np.empty((rows, cols, 3)); N = np.empty((rows, cols, 3)); UV = np.empty((rows, cols, 2))
    rt = np.linspace(0.0, 1.0, rows)
    flip = rng.random() < 0.5
    for r in range(rows):
        for c in range(cols):
            u = c / (cols - 1)
            p = q + t * (rt[r] - 0.35) * length + side * (u - 0.5) * width
            qq, nn, _ = fit.nearest(p + n * 0.01)
            o = off[0] + (off[1] - off[0]) * rt[r]
            P[r, c] = qq + nn * o
            N[r, c] = nn
            uu = u_rng[0] + (u_rng[1] - u_rng[0]) * ((1.0 - u) if flip else u)
            UV[r, c] = tile_uv(tile, uu, v_rng[0] + (v_rng[1] - v_rng[0]) * rt[r])
    aov = ao[0] + (ao[1] - ao[0]) * rt
    rgb = Palette.shade(pal_pair, rt, aov)
    col = np.empty((rows, cols, 4))
    col[:, :, :3] = rgb[:, None, :]
    col[:, :, 3] = alpha if alpha_edge is None else alpha_edge(P.reshape(-1, 3)).reshape(rows, cols) * alpha
    mesh.add_grid(P, N, UV, rt, rng.random(), col, tag)


def scalp_cap(fit, mesh, rng, hl, pal, *, mode="solid", alpha_fn=None, offset=0.0012, d_theta=9.0, d_psi=10.0,
              shade=0.42, inset=0.012, tile="fur", theta_max=168.0):
    """
    Scalp underlayer: a grid cap around the crown whorl. mode "solid" is a dark root layer under
    long hair. mode "tile" maps every quad to the interior of a short-hair tile (buzz cuts, fades).
    """
    axis = _norm(fit.whorl - fit.C)
    b1 = _norm(np.cross(axis, fit.F)); b2 = np.cross(axis, b1)
    thetas = np.arange(3.0, theta_max + 0.1, d_theta)
    psis = np.arange(0.0, 360.0, d_psi)
    R, Cn = len(thetas), len(psis)
    P = np.zeros((R, Cn, 3)); N = np.zeros((R, Cn, 3)); ok = np.zeros((R, Cn), dtype=bool)
    for i, th in enumerate(np.radians(thetas)):
        for j, ps in enumerate(np.radians(psis)):
            d = math.cos(th) * axis + math.sin(th) * (math.cos(ps) * b1 + math.sin(ps) * b2)
            hit = fit.surface(d)
            if hit is not None:
                P[i, j], N[i, j], ok[i, j] = hit[0], hit[1], True
    flat = P.reshape(-1, 3)
    rho, dd = fit.density(flat, hl)
    al = _smoothstep(inset, inset + 0.05, dd) if mode == "solid" else rho.copy()
    ear_hit = fit.ear_mask(flat, 1.15)
    al = al * fit.ear_clear(flat, 1.12, soft=0.30)
    ear_grid = ear_hit.reshape(R, Cn)
    if alpha_fn is not None:
        al = al * alpha_fn(flat)
    al = (al * ok.reshape(-1)).reshape(R, Cn)
    if fit.cap_bvh is not None:
        for i in range(R):
            for j in range(Cn):
                if al[i, j] > 0 and fit.under_cap(P[i, j], N[i, j]):
                    al[i, j] = -1.0
    a_all, zn_all, _as, _f, _l = fit.scalp_coords(flat)
    a_all = a_all.reshape(R, Cn); zn_all = zn_all.reshape(R, Cn)
    Po = P + N * offset * fit.k
    if mode == "solid":
        used = {}
        quads = []
        for i in range(R - 1):
            for j in range(Cn):
                j2 = (j + 1) % Cn
                idx = ((i, j), (i, j2), (i + 1, j2), (i + 1, j))
                av = np.array([al[k] for k in idx])
                if av.max() < 0.03 or (av < 0).all() or not all(ok[k] for k in idx) or all(ear_grid[k] for k in idx):
                    continue
                q4 = np.array([Po[k] for k in idx])
                if max(np.linalg.norm(q4[0] - q4[2]), np.linalg.norm(q4[1] - q4[3])) > 0.034 * fit.k * max(d_theta, d_psi) / 10.0:
                    continue
                quads.append([used.setdefault(k, len(used)) for k in idx])
        if not used:
            return
        keys = list(used)
        uv = np.array(tile_uv("solid", 0.5, 0.5))
        col = np.empty((len(keys), 4))
        col[:, :3] = pal.base * shade
        col[:, 3] = [max(0.0, al[k]) for k in keys]
        mesh.add_indexed(np.array([Po[k] for k in keys]), np.array([N[k] for k in keys]), np.tile(uv, (len(keys), 1)), col, quads)
        return
    for i in range(R - 1):
        for j in range(Cn):
            j2 = (j + 1) % Cn
            idx = ((i, j), (i, j2), (i + 1, j), (i + 1, j2))
            av = np.array([al[k] for k in idx])
            if av.max() < 0.03 or (av < 0).all() or not all(ok[k] for k in idx):
                continue
            av = np.maximum(av, 0.0)
            q4 = np.array([Po[k] for k in idx])
            diag = max(np.linalg.norm(q4[0] - q4[3]), np.linalg.norm(q4[1] - q4[2]))
            fnq = _norm(np.cross(q4[1] - q4[0], q4[2] - q4[0]))
            nq4 = np.array([N[k] for k in idx])
            if diag > 0.034 * fit.k * max(d_theta, d_psi) / 10.0 or float(np.abs(nq4 @ fnq).min()) < 0.55:
                if mode != "solid" and av.mean() > 0.15:
                    ctr = q4.mean(axis=0)
                    if not fit.ear_mask(ctr[None, :], 1.1)[0]:
                        surface_patch(fit, mesh, rng, ctr, q4[2] - q4[0], (pal.base * shade, pal.base * shade), length=0.022, width=0.02, tile=tile,
                                      off=(offset, offset), rows=3, cols=3, ao=(1.0, 1.0), alpha=float(av.mean()), tag="cap", u_rng=(0.15, 0.8), v_rng=(0.08, 0.75))
                continue
            pair = (pal.base, pal.tip)
            qP = np.array([[Po[idx[0]], Po[idx[1]]], [Po[idx[2]], Po[idx[3]]]])
            qN = np.array([[N[idx[0]], N[idx[1]]], [N[idx[2]], N[idx[3]]]])
            if mode == "solid":
                uv = np.array(tile_uv("solid", 0.5, 0.5))
                UV = np.tile(uv, (2, 2, 1))
                rgb = np.tile(pair[0] * shade, (2, 2, 1))
            else:
                u0 = rng.uniform(0.12, 0.22); v0 = rng.uniform(0.07, 0.12)
                u1 = u0 + 0.64; v1 = v0 + 0.66
                if rng.random() < 0.5:
                    u0, u1 = u1, u0
                UV = np.array([[tile_uv(tile, u0, v0), tile_uv(tile, u1, v0)], [tile_uv(tile, u0, v1), tile_uv(tile, u1, v1)]])
                rgb = np.tile(pair[0] * shade, (2, 2, 1))
            col = np.concatenate([rgb, av.reshape(2, 2, 1)], axis=2)
            mesh.add_grid(qP, qN, UV, np.array([0.0, 1.0]), rng.random(), col, "cap")


def scalp_roots(fit, rng, hl, n=26000):
    P, N = fit.sample_surface(n, rng, z_min=fit.eye_z - 0.95 * fit.H)
    rho, d = fit.density(P, hl)
    keep = rho > 0.01
    if fit.cap_bvh is not None:
        idx = np.where(keep)[0]
        for i in idx:
            if fit.under_cap(P[i], N[i]):
                keep[i] = False
    P, N, rho, d = P[keep], N[keep], rho[keep], d[keep]
    a, zn, a_s, fwd, lat = fit.scalp_coords(P)
    rad = _norm(P - fit.C)
    N = _norm(0.65 * N + 0.35 * rad)
    return {"P": P, "N": N, "rho": rho, "d": d, "a": a, "zn": zn, "a_s": a_s, "fwd": fwd, "lat": lat}


def card_layer(fit, mesh, rng, roots, pal, flow, *, radius, where=None, length, width, len_rho=0.5, jitter=12.0,
               tiles=(("dense", 1.0),), prob=1.0, lift=0.2, length_fn=None, **kw):
    """Grow one layer of cards from Poisson-spaced roots. length/width are (lo, hi) ranges in meters."""
    m = np.ones(len(roots["P"]), dtype=bool) if where is None else where(roots)
    idx = np.where(m & (rng.random(len(m)) < roots["rho"] ** 0.7 * prob))[0]
    if len(idx) == 0:
        return 0
    pick = idx[poisson_pick(roots["P"][idx], radius * fit.k, rng)]
    names = [t[0] for t in tiles]; pr = np.array([t[1] for t in tiles], dtype=np.float64); pr /= pr.sum()
    made = 0
    for i in pick:
        p, n, rho = roots["P"][i], roots["N"][i], float(roots["rho"][i])
        ang = math.radians(rng.normal(0.0, jitter))
        fl = (lambda q, nq, _a=ang: _rot_about(flow(q, nq), nq, _a))
        ln = rng.uniform(*length) * ((1.0 - len_rho) + len_rho * rho)
        if length_fn is not None:
            ln *= float(length_fn(roots, i))
        tile = names[int(rng.choice(len(names), p=pr))]
        lf = lift(roots, i) if callable(lift) else lift
        if grow_card(fit, mesh, rng, p, n, fl, pal.card(rng, roots["a"][i], roots["zn"][i]), length=ln,
                     width=rng.uniform(*width), tile=tile, lift=lf, **kw):
            made += 1
    return made


# ---------------------------------------------------------------------------
# Flow fields
# ---------------------------------------------------------------------------
def flow_whorl(fit, swirl=0.25, down=0.35):
    def f(p, n):
        v = p - fit.whorl
        v = v + np.cross(n, v) * swirl - fit.U * down * np.linalg.norm(v)
        return _proj(v, n)
    return f


def flow_vec(fit, fwd=0.0, up=0.0, lat=0.0):
    """Constant direction projected on the scalp. lat > 0 pushes hair away from the midline."""
    def f(p, n):
        v = fit.F * fwd + fit.U * up + np.array([math.copysign(1.0, p[0] - fit.cx) * lat, 0.0, 0.0])
        return _proj(v, n)
    return f


def flow_part(fit, part_x, back=0.45, down=0.9, width=0.006):
    """Side part: hair leaves the part line sideways, then falls down and slightly back."""
    def f(p, n):
        s = float(np.clip(((p[0] - fit.cx) - part_x) / width, -1.0, 1.0))
        s *= float(_smoothstep(-0.55, -0.15, (p[1] - fit.ear_y) * fit.fy / fit.Db))
        v = np.array([s, 0.0, 0.0]) - fit.F * back - fit.U * down
        return _proj(v, n)
    return f


def flow_to(fit, target):
    def f(p, n):
        return _proj(np.asarray(target) - p, n)
    return f


def flow_mix(fa, fb, wfn):
    def f(p, n):
        w = float(wfn(p))
        return _proj(fa(p, n) * (1.0 - w) + fb(p, n) * w, n)
    return f


# ---------------------------------------------------------------------------
# Eyebrows, eyelashes, facial hair
# ---------------------------------------------------------------------------
def build_brows(fit, mesh, rng, pal, *, thick=1.0, length=1.0, arch=0.003, dz=0.0, tail_drop=0.004, density=1.0, bushy=0.0, inner=0.30):
    for ei, e in enumerate(fit.eyes):
        sgn = 1.0 if e[0] > fit.cx else -1.0
        x_in = fit.cx + sgn * fit.ipd * inner
        hk = fit.k
        x_out = fit.cx + sgn * (fit.ipd * 0.5 + 0.024 * hk * length)
        zb = fit.brow_z[ei] + dz
        n_c = int(round(11 * length))
        for row in range(2):
            for k in range(n_c):
                u = (k + 0.5 * row) / (n_c - 1)
                if u > 1.0:
                    continue
                x = x_in + (x_out - x_in) * u
                z = zb + hk * (-0.0025 * (1.0 - u) ** 2 + arch * math.sin(min(1.0, u / 0.68) * math.pi * 0.5) - (tail_drop + arch) * max(0.0, u - 0.68) ** 2 / 0.1)
                z += (row - 0.5) * 0.0022 * hk * thick * (1.0 - 0.55 * u)
                hit = fit.front_hit(float(x), float(z))
                if hit is None:
                    continue
                # Hair direction: up at the inner end, sweeping outward, slightly down at the tail.
                ang = math.radians(78.0 - 92.0 * u ** 0.8 + (row - 0.5) * -22.0 + rng.normal(0, 6.0 + 14.0 * bushy))
                direction = np.array([sgn * math.cos(ang), 0.0, math.sin(ang)])
                taper = _smoothstep(-0.02, 0.16, u) * (1.0 - 0.55 * _smoothstep(0.62, 1.0, u))
                ln = (0.0105 + 0.004 * bushy) * thick * (0.75 + 0.25 * taper) * rng.uniform(0.9, 1.12)
                surface_patch(fit, mesh, rng, hit[0], direction, pal.card(rng), length=ln, width=0.0078, tile="brow",
                              off=(0.00125, 0.00155 + 0.0011 * bushy), rows=3, cols=2, ao=(0.9, 1.0),
                              alpha=float(np.clip(density * (0.50 + 0.50 * taper), 0.0, 1.0)), tag="brow")


def _eye_opening(fit, e):
    """Columns of the visible eye opening: list of (x, z_bottom, z_top) from front raycasts."""
    out = []
    r = fit.eye_radius
    y0 = fit.ear_y + fit.fy * 0.4
    for x in np.arange(e[0] - 1.25 * r, e[0] + 1.25 * r + 1e-6, 0.0015):
        zs = np.arange(e[2] - 0.013, e[2] + 0.0131, 0.0005)
        vis = []
        for z in zs:
            dx, dzz = x - e[0], z - e[2]
            rr = r * r - dx * dx - dzz * dzz
            if rr <= 0:
                continue
            y_eye = e[1] + fit.fy * math.sqrt(rr)
            d_eye = abs(y0 - y_eye)
            hit = fit.ray(np.array([x, y0, z]), -fit.F, 0.8)
            if hit is None or hit[3] > d_eye - 0.0002:
                vis.append((z, y_eye))
        zc = [abs(v[0] - e[2]) for v in vis]
        if len(vis) >= 3 and min(zc) < 0.0012:
            c = int(np.argmin(zc)); lo = c; hi = c
            while lo > 0 and vis[lo][0] - vis[lo - 1][0] < 0.0008:
                lo -= 1
            while hi < len(vis) - 1 and vis[hi + 1][0] - vis[hi][0] < 0.0008:
                hi += 1
            if hi - lo >= 2:
                out.append((float(x), vis[lo], vis[hi]))
    return out


def build_lashes(fit, mesh, rng, pal, *, length=1.0, density=1.0, lower=True):
    for e in fit.eyes:
        cols = _eye_opening(fit, e)
        if len(cols) < 6:
            continue
        xs = np.array([c[0] for c in cols])
        half = 0.5 * (xs.max() - xs.min())
        xm = 0.5 * (xs.max() + xs.min())
        sgn = 1.0 if e[0] > fit.cx else -1.0
        sel = [c for c in cols[1:-1:2] if 1.0 - abs((c[0] - xm) / (half + 1e-6)) ** 2.2 > 0.1]
        if len(sel) >= 3:
            pts = np.array([[c[0], c[2][1] + fit.fy * 0.0009, c[2][0]] for c in sel])
            tt = np.array([(c[0] - xm) / (half + 1e-6) for c in sel])
            out_v = _norm(fit.F * 1.0 - fit.U * 0.55)
            wdt = 0.0011 * fit.k * (0.45 + 0.55 * (1.0 - np.abs(tt) ** 2))
            P = np.stack([pts, pts + out_v[None, :] * wdt[:, None]], axis=0)
            N = np.tile(_norm(fit.F + fit.U * 0.6), (2, len(sel), 1))
            uv = np.array(tile_uv("solid", 0.5, 0.5))
            col = np.empty((2, len(sel), 4)); col[:, :, :3] = pal.base; col[:, :, 3] = 0.8 * density
            mesh.add_grid(P, N, np.tile(uv, (2, len(sel), 1)), np.array([0.0, 1.0]), rng.random(), col, "lash")
        for upper in ((True, False) if lower else (True,)):
            step = 3 if upper else 4
            for ci in range(1, len(cols) - 1, step):
                x, lo, hi = cols[ci]
                z, y_eye = hi if upper else lo
                t = (x - xm) / (half + 1e-6)                    # -1..1 across the eye
                outer = t * sgn                                  # +1 at the outer corner
                edge = 1.0 - abs(t) ** 2.2
                if edge < 0.12:
                    continue
                root = np.array([x, y_eye + fit.fy * 0.0011, z + (0.0002 if upper else -0.0002)])
                ln = (0.0078 if upper else 0.0038) * fit.k * length * (0.55 + 0.45 * edge) * (1.0 + 0.18 * outer) * rng.uniform(0.9, 1.1)
                lat = np.array([sgn * (0.12 + 0.3 * max(0.0, outer)) + t * 0.15, 0.0, 0.0])
                if upper:
                    dirs = [fit.F * 1.0 + lat - fit.U * 0.35, fit.F * 1.0 + lat + fit.U * 0.10, fit.F * 0.85 + lat + fit.U * 0.75]
                else:
                    dirs = [fit.F * 0.9 + lat * 0.8 - fit.U * 0.55, fit.F * 0.9 + lat * 0.8 - fit.U * 0.95]
                pts = [root]
                for dv in dirs:
                    pts.append(pts[-1] + _norm(dv) * ln / len(dirs))
                pts = np.array(pts)
                side = _norm(np.cross(_norm(pts[-1] - pts[0]), fit.U * (1.0 if upper else -1.0)))
                hw = (0.0026 if upper else 0.0022) * fit.k
                rt = np.linspace(0.0, 1.0, len(pts))
                P = np.stack([pts - side * hw, pts + side * hw], axis=1)
                nn = _norm(np.cross(side, np.gradient(pts, axis=0)))
                nn = np.where((nn @ fit.F)[:, None] < 0, -nn, nn)
                N = np.stack([nn, nn], axis=1)
                v1 = 1.0 if upper else 0.6
                UV = np.array([[tile_uv("lash", 0.0, r * v1), tile_uv("lash", 1.0, r * v1)] for r in rt])
                pair = pal.card(rng)
                col = np.empty((len(pts), 2, 4))
                col[:, :, :3] = pair[0]
                col[:, :, 3] = float(np.clip(density * (0.55 + 0.45 * edge) * (1.0 if upper else 0.7), 0.0, 1.0))
                mesh.add_grid(P, N, UV, rt, rng.random(), col, "lash")


def face_coords(fit, P):
    P = np.atleast_2d(P)
    lat = np.abs(P[:, 0] - fit.cx)
    fwd = (P[:, 1] - fit.ear_y) * fit.fy
    return lat, fwd, P[:, 2]


def beard_density(fit, P, parts, sb=-0.12, cheek=0.0, neck=0.022):
    """Facial hair density 0..1 at skin points. parts: any of mustache, goatee, chin, jaw, soul."""
    lat, fwd, z = face_coords(fit, P)
    mz, snz, cz, mw = fit.mouth_z, fit.subnasale_z, fit.chin_z, fit.mouth_hw
    lip_h = max(0.006, (snz - mz) * 0.42)
    rho = np.zeros(len(lat))
    # Smooth feathered lip opening instead of a hard staircase cut.
    lip_d = np.sqrt((lat / (mw + 0.0035)) ** 2 + ((z - (mz - 0.0020)) / (lip_h + 0.0052)) ** 2)
    lip_clear = _smoothstep(0.84, 1.28, lip_d)
    if "mustache" in parts:
        # Gently arched upper-lip mustache tapering organically past the mouth corners.
        arch_drop = 0.0045 * np.clip(lat / (mw + 0.008), 0.0, 1.2) ** 1.8
        m_bot = _smoothstep(mz + lip_h - 0.0015 - arch_drop, mz + lip_h + 0.0030 - arch_drop, z)
        m_top = 1.0 - _smoothstep(snz - 0.0045 - arch_drop * 0.6, snz + 0.0010 - arch_drop * 0.6, z)
        m_lat = 1.0 - _smoothstep(mw * 0.92, mw + 0.012, lat)
        rho = np.maximum(rho, m_bot * m_top * m_lat * _smoothstep(fit.chin_fwd - 0.038, fit.chin_fwd - 0.018, fwd))
    if "goatee" in parts:
        # Curved organic connectors flowing from the mustache corners down around the mouth into the chin.
        z_t = np.clip((mz + lip_h - z) / max((mz + lip_h) - (cz + 0.004), 0.02), 0.0, 1.0)
        x_center = mw * (1.02 - 0.14 * z_t)
        half_w = 0.0085 + 0.0045 * z_t
        g_lat = np.exp(-((lat - x_center) / half_w) ** 2)
        g_vert = _smoothstep(cz - 0.004, cz + 0.010, z) * (1.0 - _smoothstep(mz + lip_h - 0.002, mz + lip_h + 0.005, z))
        rho = np.maximum(rho, 0.88 * g_lat * g_vert * _smoothstep(fit.chin_fwd - 0.044, fit.chin_fwd - 0.022, fwd))
    if "chin" in parts:
        # Rounded anatomical chin oval (wider at the lower chin, tapering smoothly toward mouth corners; zero square box!).
        z_mid = 0.5 * (cz + (mz - lip_h - 0.004))
        z_rad = max(0.018, 0.5 * ((mz - lip_h) - (cz - neck * 0.85)))
        zn_c = (z - z_mid) / z_rad
        w_chin = mw * (1.16 - 0.22 * np.clip(zn_c, -0.5, 1.0))
        oval_d = np.sqrt((lat / w_chin) ** 2 + (np.maximum(0.0, zn_c) * 0.92) ** 2)
        c_oval = 1.0 - _smoothstep(0.66, 1.12, oval_d)
        c_bot = _smoothstep(cz - neck - 0.002, cz - neck + 0.015, z)
        c_top = 1.0 - _smoothstep(mz - lip_h - 0.011, mz - lip_h - 0.002, z)
        c_fwd = _smoothstep(fit.chin_fwd - 0.056, fit.chin_fwd - 0.032, fwd)
        rho = np.maximum(rho, c_oval * c_bot * c_top * c_fwd)
    if "soul" in parts:
        s = np.exp(-((lat / 0.0075) ** 2 + ((z - (mz - lip_h - 0.0075)) / 0.0065) ** 2))
        rho = np.maximum(rho, 0.82 * s)
    if "jaw" in parts:
        sb_z = fit.eye_z + sb * fit.H
        x1 = fit.W * 0.93
        tline = np.clip((lat - (mw + 0.004)) / (x1 - mw - 0.004), 0.0, 1.0)
        z_top = (mz + 0.005 + cheek) * (1.0 - tline ** 1.55) + sb_z * tline ** 1.55
        # Soft 2.2 cm cheek feather and smooth jawline fade under the mandible (no painted hard cheek line).
        j = (1.0 - _smoothstep(z_top - 0.018, z_top + 0.008, z)) * _smoothstep(cz - neck - 0.006, cz - neck + 0.016, z + 0.34 * np.maximum(0.0, lat - mw))
        j *= _smoothstep(-0.004, 0.016, fwd)
        j *= 1.0 - _smoothstep(0.006, -0.002, lat - (mw + 0.002)) * (z > mz - lip_h - 0.005) * (z < snz)
        rho = np.maximum(rho, j)
    rho = rho * lip_clear
    rho[fit.ear_mask(P, 1.08)] = 0.0
    return np.clip(rho, 0.0, 1.0)


def _beard_shell(fit, mesh, rng, pal, *, parts, sb, cheek, neck, density, offset=0.0014):
    """Continuous surface-conforming facial hair base grid: zero patchy holes, smooth feathered skin transitions."""
    k = fit.k
    angs = np.radians(np.linspace(-98.0, 98.0, 39))
    z_lo = fit.chin_z - neck - 0.010 * k
    z_hi = fit.subnasale_z + 0.008 * k
    if "jaw" in parts:
        z_hi = max(z_hi, fit.eye_z + sb * fit.H + 0.014 * k)
    nz = max(14, int(round((z_hi - z_lo) / (0.0055 * k))))
    zs = np.linspace(z_hi, z_lo, nz)
    R, Cn = len(zs), len(angs)
    P = np.zeros((R, Cn, 3))
    N = np.zeros((R, Cn, 3))
    ok = np.zeros((R, Cn), dtype=bool)
    origin_y = fit.ear_y + fit.fy * 0.018 * k
    for i, z in enumerate(zs):
        for j, a in enumerate(angs):
            dx = math.sin(a)
            dy = math.cos(a) * fit.fy
            d = _norm(np.array([dx, dy, 0.0]))
            orig = np.array([fit.cx, origin_y, float(z)]) + d * (0.28 * k)
            hit = fit.ray(orig, -d, 0.42 * k)
            if hit is not None:
                p_hit = hit[0]
                n_hit = fit.smooth_normal(p_hit, hit[2], hit[1])
                if float(np.dot(n_hit, d)) > 0.12:
                    P[i, j] = p_hit + n_hit * (offset * k)
                    N[i, j] = n_hit
                    ok[i, j] = True
    flat = P.reshape(-1, 3)
    rho = beard_density(fit, flat, parts, sb, cheek, neck)
    al = np.clip(density * (rho ** 1.48), 0.0, 1.0) * ok.reshape(-1)
    al = al.reshape(R, Cn)
    # Build indexed mesh with tiled "fur" UVs flowing downward along the face.
    used = {}
    quads = []
    max_diag = 0.022 * k
    for i in range(R - 1):
        for j in range(Cn - 1):
            idx = ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))
            if not all(ok[kk] for kk in idx):
                continue
            av = [al[kk] for kk in idx]
            if max(av) < 0.025:
                continue
            q4 = [P[kk] for kk in idx]
            if max(np.linalg.norm(q4[0] - q4[2]), np.linalg.norm(q4[1] - q4[3])) > max_diag:
                continue
            quads.append([used.setdefault(kk, len(used)) for kk in idx])
    if not used:
        return
    verts = np.empty((len(used), 3))
    norms = np.empty((len(used), 3))
    uvs = np.empty((len(used), 2))
    cols = np.empty((len(used), 4))
    base_rgb = pal.base * 0.86
    for (i, j), vi in used.items():
        verts[vi] = P[i, j]
        norms[vi] = N[i, j]
        # Repeat comfortably inside the dense interior of the "fur" tile (no tile-edge gaps).
        u_t = 0.16 + 0.68 * ((j % 4) / 3.0)
        v_t = 0.10 + 0.72 * ((i % 4) / 3.0)
        uvs[vi] = tile_uv("fur", u_t, v_t)
        shade = 0.90 + 0.10 * (1.0 - i / max(R - 1, 1))
        cols[vi, :3] = base_rgb * shade
        cols[vi, 3] = al[i, j]
    mesh.add_indexed(verts, norms, uvs, cols, quads, tag="beard")


def build_beard(fit, mesh, rng, pal, *, parts, kind="stubble", sb=-0.12, cheek=0.0, neck=0.022, density=1.0, length=0.006, n_cand=9000):
    P, N = fit.sample_surface(n_cand, rng, z_min=fit.chin_z - 0.05, z_max=fit.eye_z - 0.01)
    rho = beard_density(fit, P, parts, sb, cheek, neck)
    keep = rho > 0.08
    P, N, rho = P[keep], N[keep], rho[keep]
    if len(P) == 0:
        return
    lat = P[:, 0] - fit.cx

    def alpha_edge(Q):
        return np.clip(beard_density(fit, Q, parts, sb, cheek, neck) ** 1.22, 0.0, 1.0)

    def direction(i):
        z = P[i, 2]
        if z > fit.mouth_z:   # mustache: away from the philtrum and down
            return np.array([math.copysign(0.85, lat[i]) * min(1.0, abs(lat[i]) / 0.009), 0.0, -0.78])
        return np.array([math.copysign(0.20, lat[i]), 0.0, -1.0]) - fit.F * 0.22

    if kind == "stubble":
        # Crisp, tight-hugging stubble patches with clean mouth/chin edge definition (never blurry wide smudges).
        def alpha_edge_stubble(Q):
            lat_q, _fwd_q, z_q = face_coords(fit, Q)
            mz, snz, mw = fit.mouth_z, fit.subnasale_z, fit.mouth_hw
            lip_h = max(0.006, (snz - mz) * 0.42)
            lip_dq = np.sqrt((lat_q / (mw + 0.0030)) ** 2 + ((z_q - (mz - 0.0018)) / (lip_h + 0.0046)) ** 2)
            lip_crisp = _smoothstep(0.92, 1.18, lip_dq)
            return np.clip((beard_density(fit, Q, parts, sb, cheek, neck) ** 1.38) * lip_crisp, 0.0, 1.0)

        core = rho > 0.16
        Pc, rho_c, idx_c = P[core], rho[core], np.where(core)[0]
        if len(Pc):
            pick = idx_c[poisson_pick(Pc, 0.0086 * fit.k, rng, weight=rho_c)]
            for i in pick:
                surface_patch(fit, mesh, rng, P[i], direction(i), pal.card(rng), length=0.014, width=0.011, tile="sparse",
                              off=(0.0009, 0.0013), rows=2, cols=2, ao=(0.90, 1.0), alpha=0.74 * density,
                              alpha_edge=alpha_edge_stubble, tag="beard", u_rng=(0.08, 0.92), v_rng=(0.08, 0.90))
        return
    if kind == "stranded":
        # Crisp layered stranded goatee/mustache: fine directional strand cards with soft skin blend.
        core = rho > 0.14
        Pc, rho_c, idx_c = P[core], rho[core], np.where(core)[0]
        if len(Pc):
            # Inner fine strand layer hugging the chin/mustache contour with feathered edge alpha.
            pick_base = idx_c[poisson_pick(Pc, 0.0044 * fit.k, rng, weight=rho_c)]
            for i in pick_base:
                d = direction(i)
                ang = math.radians(rng.normal(0.0, 8.0))
                n_i = N[i]
                d_j = _rot_about(_proj(d, n_i), n_i, ang)
                is_stache = P[i, 2] > fit.mouth_z
                ln = (0.0115 if is_stache else 0.0145) * rng.uniform(0.86, 1.12)
                wd = (0.0074 if is_stache else 0.0086) * rng.uniform(0.88, 1.12)
                surface_patch(fit, mesh, rng, P[i], d_j, pal.card(rng), length=ln, width=wd, tile="brow",
                              off=(0.0007, 0.0016), rows=3, cols=2, ao=(0.86, 1.0),
                              alpha=float(np.clip(0.82 * density, 0.0, 1.0)), alpha_edge=alpha_edge, tag="beard",
                              u_rng=(0.08, 0.92), v_rng=(0.06, 0.92))
            # Outer fine tapered strand tufts for dimensional groomed goatee hair texture.
            hi = rho > 0.30
            Ph, rho_h, idx_h = P[hi], rho[hi], np.where(hi)[0]
            if len(Ph):
                pick_top = idx_h[poisson_pick(Ph, 0.0062 * fit.k, rng, weight=rho_h)]
                for i in pick_top:
                    d = direction(i)
                    ang = math.radians(rng.normal(0.0, 11.0))
                    n_i = N[i]
                    d_j = _rot_about(_proj(d, n_i), n_i, ang)
                    is_stache = P[i, 2] > fit.mouth_z
                    ln = (0.0105 if is_stache else 0.0148) * rng.uniform(0.84, 1.14)
                    wd = (0.0062 if is_stache else 0.0076) * rng.uniform(0.86, 1.12)
                    surface_patch(fit, mesh, rng, P[i], d_j, pal.card(rng), length=ln, width=wd, tile="sparse",
                                  off=(0.0012, 0.0022 + length * 0.22), rows=3, cols=2, ao=(0.88, 1.0),
                                  alpha=float(np.clip(0.76 * density, 0.0, 1.0)), alpha_edge=alpha_edge, tag="beard",
                                  u_rng=(0.10, 0.90), v_rng=(0.06, 0.90))
        return
    # Short beard: softly feathered conforming base shell + fine overlapping directional strand layer.
    _beard_shell(fit, mesh, rng, pal, parts=parts, sb=sb, cheek=cheek, neck=neck, density=density * 0.72, offset=0.0014)
    core = rho > 0.24
    Pc, rho_c, idx_c = P[core], rho[core], np.where(core)[0]
    if len(Pc):
        pick = idx_c[poisson_pick(Pc, 0.0105 * fit.k, rng, weight=rho_c)]
        for i in pick:
            surface_patch(fit, mesh, rng, P[i], direction(i), pal.card(rng), length=0.018, width=0.014, tile="fur",
                          off=(0.0018, 0.0022 + length * 0.22), rows=3, cols=3, ao=(0.84, 0.98),
                          alpha=0.68 * density, alpha_edge=alpha_edge, tag="beard",
                          u_rng=(0.14, 0.86), v_rng=(0.08, 0.84))


# ---------------------------------------------------------------------------
# The eight grooms
# ---------------------------------------------------------------------------
def _groom_cap_short(fit, mesh, rng, pal, hl):
    """worker_machinist: short straight black hair, tapered at the sides and nape, under a cap."""
    scalp_cap(fit, mesh, rng, hl, pal, mode="solid", d_theta=9.0, d_psi=10.0, offset=0.0017, shade=0.7, inset=0.0, alpha_fn=lambda P: np.full(len(P), 0.92))
    scalp_cap(fit, mesh, rng, hl, pal, mode="tile", tile="fur", offset=0.0026, shade=0.8, d_theta=12.0, d_psi=13.0)
    roots = scalp_roots(fit, rng, hl)
    down = flow_vec(fit, fwd=-0.25, up=-1.0)
    card_layer(fit, mesh, rng, roots, pal, down, radius=0.012, length=(0.014, 0.021), width=(0.015, 0.02), len_rho=0.65,
               tiles=(("dense", 0.5), ("clumpy", 0.5)), jitter=9.0, nseg=2, lift=0.12, off=(0.0008, 0.0032), hug=0.9)


def _groom_messy(fit, mesh, rng, pal, hl):
    """worker_machinist_young: messy medium-length wavy cut, dirty blond."""
    scalp_cap(fit, mesh, rng, hl, pal, mode="solid", d_theta=9.0, d_psi=10.0, offset=0.002, shade=0.6)
    roots = scalp_roots(fit, rng, hl)
    sweep = flow_mix(flow_whorl(fit, swirl=0.5, down=0.5), flow_vec(fit, fwd=0.9, up=-0.2, lat=0.5), lambda p: _smoothstep(0.0, 0.08, (p[1] - fit.ear_y) * fit.fy))
    side_len = lambda r, i: 0.5 + 0.5 * float(_smoothstep(0.15, 0.55, r["zn"][i]))
    card_layer(fit, mesh, rng, roots, pal, sweep, radius=0.0165, length=(0.038, 0.052), width=(0.023, 0.03), len_rho=0.55,
               length_fn=side_len, tiles=(("dense", 0.55), ("clumpy", 0.45)), jitter=12.0, nseg=3, lift=0.14, off=(0.0012, 0.006),
               hug=0.9, wave=(0.0015, 1.3))
    card_layer(fit, mesh, rng, roots, pal, sweep, radius=0.0145, where=lambda r: r["zn"] > 0.42, length=(0.042, 0.062), width=(0.018, 0.024),
               tiles=(("clumpy", 0.6), ("wispy", 0.4)), jitter=20.0, nseg=3, lift=0.32, off=(0.002, 0.013), hug=0.6, gravity=0.25,
               wave=(0.003, 1.5), twist=0.15)
    card_layer(fit, mesh, rng, roots, pal, flow_vec(fit, fwd=1.0, up=0.25, lat=0.7), radius=0.0095,
               where=lambda r: (r["a"] < 62) & (r["d"] < 0.14), length=(0.026, 0.040), width=(0.012, 0.017), len_rho=0.4,
               tiles=(("clumpy", 0.5), ("wispy", 0.5)), jitter=26.0, nseg=3, lift=0.62, off=(0.0008, 0.012), hug=0.3, gravity=0.55,
               wave=(0.003, 1.2), twist=0.3)


def _groom_fade_coils(fit, mesh, rng, pal, hl):
    """worker_mechanic: tight fade at the sides and nape, short coils on top."""
    fade = lambda P: 0.22 + 0.78 * _smoothstep(-0.2, 0.42, fit.scalp_coords(P)[1])
    scalp_cap(fit, mesh, rng, hl, pal, mode="solid", d_theta=9.0, d_psi=10.0, offset=0.0017, shade=0.8, inset=0.0, alpha_fn=lambda P: np.minimum(1.0, 1.1 * fade(P)))
    scalp_cap(fit, mesh, rng, hl, pal, mode="tile", tile="coil", offset=0.0026, shade=0.9, d_theta=10.5, d_psi=12.0, alpha_fn=fade)
    roots = scalp_roots(fit, rng, hl)
    card_layer(fit, mesh, rng, roots, pal, flow_whorl(fit), radius=0.0105, where=lambda r: r["zn"] > 0.40, length=(0.009, 0.013),
               width=(0.012, 0.015), tiles=(("coil", 1.0),), jitter=180.0, nseg=1, lift=0.8, off=(0.0005, 0.011), hug=0.0, stiff=1.0,
               ao=(0.6, 1.0), len_rho=0.2, taper=0.0, normal_bend=0.85, v_span=0.45)


def _groom_bun(fit, mesh, rng, pal, hl):
    """worker_carpenter: straight black hair pulled back into a bun."""
    scalp_cap(fit, mesh, rng, hl, pal, mode="solid", d_theta=9.0, d_psi=10.0, offset=0.002, shade=0.6)
    roots = scalp_roots(fit, rng, hl)
    hit = fit.surface(_norm(-0.95 * fit.F + 0.62 * fit.U))
    bun_p, bun_n = hit
    to_bun = flow_to(fit, bun_p)
    dist = lambda r, i: float(np.clip(np.linalg.norm(r["P"][i] - bun_p) * 1.12, 0.02, 0.19))
    card_layer(fit, mesh, rng, roots, pal, to_bun, radius=0.0165, length=(1.0, 1.0), width=(0.023, 0.03), len_rho=0.0, length_fn=dist,
               tiles=(("dense", 0.75), ("clumpy", 0.25)), jitter=3.0, nseg=4, lift=0.05, off=(0.001, 0.0048), hug=1.0, stiff=0.3,
               ao=(0.6, 1.0), ear_stop=True, min_len=0.5)
    card_layer(fit, mesh, rng, roots, pal, to_bun, radius=0.010, where=lambda r: r["d"] < 0.12, length=(0.022, 0.034), width=(0.011, 0.015),
               tiles=(("wispy", 0.7), ("clumpy", 0.3)), jitter=9.0, nseg=2, lift=0.1, off=(0.0006, 0.004), hug=1.0, len_rho=0.5)
    k = fit.k
    rad = 0.027 * k
    center = bun_p + bun_n * rad * 0.55
    ax0 = _norm(bun_n)
    e1 = _norm(np.cross(ax0, fit.U + 0.3 * fit.F)); e2 = np.cross(ax0, e1)
    for lat_deg in (-38.0, -14.0, 10.0, 34.0, 58.0, 78.0):
        lat = math.radians(lat_deg)
        ring_r = rad * math.cos(lat)
        n_c = 5 if lat_deg < 50 else 3
        for c in range(n_c):
            a0 = 6.283 * c / n_c + rng.uniform(-0.4, 0.4)
            span = 6.283 / n_c * rng.uniform(1.5, 2.0)
            tilt = rng.normal(0.0, 0.16)
            m = 7
            rt = np.linspace(0.0, 1.0, m)
            ang = a0 + span * rt
            lt = lat + tilt * (rt - 0.5)
            rr = rad * rng.uniform(0.93, 1.05)
            dirs = np.cos(lt)[:, None] * (np.cos(ang)[:, None] * e1[None, :] + np.sin(ang)[:, None] * e2[None, :]) + np.sin(lt)[:, None] * ax0[None, :]
            pts = center[None, :] + rr * dirs
            hw = 0.0085 * k * rng.uniform(0.85, 1.15)
            up = _norm(ax0[None, :] - dirs * (dirs @ ax0)[:, None]) if abs(lat_deg) < 70 else np.tile(e1, (m, 1))
            P = np.stack([pts - up * hw, pts + up * hw], axis=1)
            P = center + _norm(P - center) * rr
            N = _norm(P - center)
            tile = "dense" if rng.random() < 0.65 else "clumpy"
            UV = np.array([[tile_uv(tile, 0.0, 0.08 + 0.62 * t), tile_uv(tile, 1.0, 0.08 + 0.62 * t)] for t in rt])
            pair = pal.card(rng)
            col = np.empty((m, 2, 4)); col[:, :, :3] = pair[0] * rng.uniform(0.82, 1.0); col[:, :, 3] = 1.0
            mesh.add_grid(P, N, UV, rt, rng.random(), col, "bun")
    card_layer(fit, mesh, rng, roots, pal, to_bun, radius=0.03, where=lambda r: r["d"] < 0.25, length=(0.03, 0.05), width=(0.014, 0.018),
               tiles=(("fly", 1.0),), jitter=30.0, nseg=3, lift=0.45, off=(0.001, 0.014), hug=0.2, gravity=0.3, wave=(0.004, 1.0))


def _groom_buzz(fit, mesh, rng, pal, hl):
    """worker_packer: buzz cut."""
    scalp_cap(fit, mesh, rng, hl, pal, mode="solid", d_theta=9.0, d_psi=10.0, offset=0.0017, shade=0.7, inset=0.0, alpha_fn=lambda P: np.full(len(P), 0.62))
    scalp_cap(fit, mesh, rng, hl, pal, mode="tile", tile="fur", offset=0.0026, shade=0.82, d_theta=10.0, d_psi=11.5)
    roots = scalp_roots(fit, rng, hl)
    card_layer(fit, mesh, rng, roots, pal, flow_whorl(fit, swirl=0.3, down=0.2), radius=0.018, length=(0.0055, 0.008), width=(0.012, 0.015),
               tiles=(("brow", 1.0),), jitter=25.0, nseg=1, lift=0.6, off=(0.0004, 0.0045), hug=0.0, stiff=1.0, len_rho=0.4,
               taper=0.0, normal_bend=0.85)


def _groom_thinning(fit, mesh, rng, pal, hl):
    """investor_exec_m: receded, thinning silver hair combed back; full at the sides and back."""
    topm = lambda P: _smoothstep(0.50, 0.78, fit.scalp_coords(P)[1])
    scalp_cap(fit, mesh, rng, hl, pal, mode="solid", d_theta=9.0, d_psi=10.0, offset=0.002, shade=0.8, alpha_fn=lambda P: 1.0 - topm(P))
    scalp_cap(fit, mesh, rng, hl, pal, mode="tile", tile="sparse", offset=0.0007, shade=0.95, d_theta=11.0, d_psi=13.0, alpha_fn=lambda P: 0.85 * topm(P), theta_max=95.0)
    roots = scalp_roots(fit, rng, hl)
    back = flow_vec(fit, fwd=-1.0, up=-0.55, lat=0.12)
    card_layer(fit, mesh, rng, roots, pal, back, radius=0.014, where=lambda r: r["zn"] < 0.62, length=(0.034, 0.048), width=(0.022, 0.028),
               len_rho=0.55, tiles=(("dense", 0.5), ("clumpy", 0.5)), jitter=10.0, nseg=3, lift=0.12, off=(0.001, 0.006), hug=0.9)
    card_layer(fit, mesh, rng, roots, pal, flow_vec(fit, fwd=-1.0, up=-0.1, lat=0.22), radius=0.0125, where=lambda r: r["zn"] >= 0.55, prob=0.85,
               length=(0.040, 0.056), width=(0.016, 0.022), len_rho=0.4, tiles=(("wispy", 0.65), ("clumpy", 0.35)), jitter=8.0, nseg=3,
               lift=0.16, off=(0.0008, 0.0042), hug=1.0, alpha=(0.92, 1.0))


def _groom_side_part(fit, mesh, rng, pal, hl):
    """investor_exec_m2: neat side part with receding temples that are going gray."""
    scalp_cap(fit, mesh, rng, hl, pal, mode="solid", d_theta=9.0, d_psi=10.0, offset=0.002, shade=0.6)
    roots = scalp_roots(fit, rng, hl)
    part_x = 0.034
    part = flow_part(fit, part_x, back=0.55, down=0.9)
    long_side = lambda r, i: (1.0 if r["lat"][i] < part_x else 0.62) * (0.45 + 0.55 * float(_smoothstep(0.2, 0.55, r["zn"][i])))
    card_layer(fit, mesh, rng, roots, pal, part, radius=0.0155, length=(0.044, 0.058), width=(0.023, 0.03), len_rho=0.5, length_fn=long_side,
               tiles=(("dense", 0.6), ("clumpy", 0.4)), jitter=7.0, nseg=3, lift=0.14, off=(0.0012, 0.0065), hug=0.9)
    card_layer(fit, mesh, rng, roots, pal, part, radius=0.016, where=lambda r: (r["zn"] > 0.5) & (r["lat"] < part_x + 0.004), length=(0.05, 0.064),
               width=(0.02, 0.026), tiles=(("clumpy", 0.6), ("wispy", 0.4)), jitter=12.0, nseg=3, lift=0.42, off=(0.002, 0.014), hug=0.55,
               gravity=0.2, wave=(0.002, 1.0))
    card_layer(fit, mesh, rng, roots, pal, part, radius=0.0115, where=lambda r: r["d"] < 0.11, length=(0.018, 0.028), width=(0.013, 0.017), len_rho=0.5,
               tiles=(("wispy", 0.7), ("clumpy", 0.3)), jitter=14.0, nseg=2, lift=0.2, off=(0.0006, 0.004), hug=0.9)


def _groom_bob(fit, mesh, rng, pal, hl):
    """investor_exec_f: chin-length bob with a side part."""
    scalp_cap(fit, mesh, rng, hl, pal, mode="solid", d_theta=9.0, d_psi=10.0, offset=0.002, shade=0.6)
    roots = scalp_roots(fit, rng, hl)
    part_x = -0.026
    trim = fit.chin_z + 0.012
    base_part = flow_part(fit, part_x, back=0.22, down=1.25)
    sweep_back = flow_vec(fit, fwd=-1.0, up=-0.5, lat=0.9)
    part = flow_mix(base_part, sweep_back, lambda p: 0.75 * _smoothstep(0.035, 0.075, (p[1] - fit.ear_y) * fit.fy) * _smoothstep(0.2, 0.5, (p[2] - fit.eye_z) / fit.H))
    for radius, where, off1, cols, ao0 in ((0.019, lambda r: r["zn"] < 0.45, 0.010, 2, 0.45), (0.0165, lambda r: r["zn"] >= 0.3, 0.019, 2, 0.6)):
        m = where(roots)
        idx = np.where(m & (rng.random(len(m)) < roots["rho"]))[0]
        for i in idx[poisson_pick(roots["P"][idx], radius, rng)]:
            ang = math.radians(rng.normal(0.0, 5.0))
            fl = (lambda q, nq, _a=ang: _rot_about(part(q, nq), nq, _a))
            grow_card(fit, mesh, rng, roots["P"][i], roots["N"][i], fl, pal.card(rng, roots["a"][i], roots["zn"][i]), length=0.2,
                      width=rng.uniform(0.026, 0.034), nseg=5, lift=0.1, off=(0.0014, off1), hug=0.75, gravity=0.55, stiff=0.45,
                      tile=("dense" if rng.random() < 0.6 else "clumpy"), cols=cols, camber=0.07, ear_stop=False,
                      trim_z=trim + rng.normal(0.0, 0.004), max_off=0.03, taper=0.1, step=0.02)
    card_layer(fit, mesh, rng, roots, pal, part, radius=0.0105, where=lambda r: r["d"] < 0.14, length=(0.03, 0.045), width=(0.014, 0.019), len_rho=0.5,
               tiles=(("wispy", 0.5), ("clumpy", 0.5)), jitter=8.0, nseg=3, lift=0.12, off=(0.0008, 0.005), hug=0.9, ear_stop=False)
    card_layer(fit, mesh, rng, roots, pal, part, radius=0.03, where=lambda r: r["zn"] > 0.3, length=(0.05, 0.09), width=(0.016, 0.02),
               tiles=(("fly", 1.0),), jitter=22.0, nseg=5, lift=0.3, off=(0.002, 0.012), hug=0.6, gravity=0.5, wave=(0.003, 1.2), ear_stop=False)


GROOMS = {
    "worker_machinist": dict(
        groom=_groom_cap_short, hl=dict(f0=0.56, rec=0.05, sb=-0.16, nape=-0.56, rough=0.18),
        hair=dict(base_srgb=(0.105, 0.085, 0.07), tip_srgb=(0.16, 0.125, 0.10), gray=0.04),
        brows=dict(thick=1.05, length=1.05, arch=0.002, density=0.88),
        lashes=dict(length=0.9, density=0.9),
        beard=dict(parts=("mustache", "goatee", "chin", "soul"), kind="stranded", length=0.0055, density=0.95, neck=0.014),
        beard_srgb=dict(base_srgb=(0.115, 0.090, 0.072), tip_srgb=(0.175, 0.138, 0.110), var=0.08)),
    "worker_machinist_young": dict(
        groom=_groom_messy, hl=dict(f0=0.55, rec=0.05, sb=-0.08, nape=-0.52, soft=0.055, rough=0.16),
        hair=dict(base_srgb=(0.47, 0.36, 0.22), tip_srgb=(0.68, 0.56, 0.37)),
        brows=dict(thick=0.9, length=1.0, arch=0.003, density=0.85), brow_srgb=(0.40, 0.30, 0.19),
        lashes=dict(length=0.9, density=0.8), lash_srgb=(0.2, 0.15, 0.1)),
    "worker_mechanic": dict(
        groom=_groom_fade_coils, hl=dict(f0=0.57, rec=0.03, sb=-0.12, nape=-0.52, soft=0.035, rough=0.3),
        hair=dict(base_srgb=(0.075, 0.068, 0.065)),
        brows=dict(thick=1.2, length=1.0, arch=0.003, density=1.0),
        lashes=dict(length=0.95, density=1.0),
        beard=dict(parts=("mustache", "chin", "jaw"), kind="short", length=0.0036, density=0.92, sb=-0.12, cheek=-0.006, neck=0.018),
        beard_srgb=dict(base_srgb=(0.082, 0.072, 0.068), tip_srgb=(0.105, 0.094, 0.088), var=0.015)),
    "worker_carpenter": dict(
        groom=_groom_bun, hl=dict(f0=0.55, rec=0.05, sb=-0.10, nape=-0.60, soft=0.06),
        hair=dict(base_srgb=(0.115, 0.105, 0.105), tip_srgb=(0.15, 0.135, 0.13)),
        brows=dict(thick=1.0, length=0.95, arch=0.0015, density=0.9, tail_drop=0.002),
        lashes=dict(length=0.8, density=0.85)),
    "worker_packer": dict(
        groom=_groom_buzz, hl=dict(f0=0.585, rec=0.11, sb=-0.2, nape=-0.58, soft=0.06),
        hair=dict(base_srgb=(0.30, 0.22, 0.15), tip_srgb=(0.36, 0.27, 0.19), gray=0.08),
        brows=dict(thick=1.2, length=1.05, arch=0.001, density=1.0, bushy=0.25, tail_drop=0.003),
        lashes=dict(length=0.85, density=0.8),
        stubble=dict(parts=("mustache", "chin", "jaw", "soul"), density=0.95, sb=-0.2)),
    "investor_exec_m": dict(
        groom=_groom_thinning, hl=dict(f0=0.62, rec=0.18, tp=0.32, sb=-0.10, nape=-0.54, soft=0.065, rough=0.16),
        hair=dict(base_srgb=(0.21, 0.205, 0.20), tip_srgb=(0.31, 0.305, 0.295), gray=0.38, gray_srgb=(0.44, 0.435, 0.425), var=0.07),
        brows=dict(thick=1.12, length=1.05, arch=0.002, density=0.92, bushy=0.55), brow_srgb=(0.34, 0.34, 0.35),
        lashes=dict(length=0.75, density=0.65, lower=False), lash_srgb=(0.22, 0.21, 0.20)),
    "plant_manager_m": dict(
        groom=_groom_thinning, hl=dict(f0=0.62, rec=0.18, tp=0.32, sb=-0.10, nape=-0.54, soft=0.065, rough=0.16),
        hair=dict(base_srgb=(0.21, 0.205, 0.20), tip_srgb=(0.31, 0.305, 0.295), gray=0.38, gray_srgb=(0.44, 0.435, 0.425), var=0.07),
        brows=dict(thick=1.12, length=1.05, arch=0.002, density=0.92, bushy=0.55), brow_srgb=(0.34, 0.34, 0.35),
        lashes=dict(length=0.75, density=0.65, lower=False), lash_srgb=(0.22, 0.21, 0.20)),
    "investor_exec_m2": dict(
        groom=_groom_side_part, hl=dict(f0=0.575, rec=0.14, tp=0.32, sb=-0.22, nape=-0.60),
        hair=dict(base_srgb=(0.36, 0.18, 0.10), tip_srgb=(0.47, 0.26, 0.14), 
                  gray_srgb=(0.66, 0.64, 0.62),
                  gray_fn=lambda a, zn: 0.05 + 0.22 * float(_smoothstep(40, 62, a) * (1 - _smoothstep(100, 125, a)) * (1 - _smoothstep(0.25, 0.5, zn)))),
        brows=dict(thick=1.0, length=1.0, arch=0.003, density=0.9), brow_srgb=(0.30, 0.16, 0.09),
        lashes=dict(length=0.8, density=0.75), lash_srgb=(0.2, 0.12, 0.08),
        beard=dict(parts=("mustache", "chin", "jaw", "soul"), kind="short", length=0.0055, density=1.0, sb=-0.22),
        beard_srgb=dict(base_srgb=(0.40, 0.19, 0.10), tip_srgb=(0.5, 0.27, 0.15), gray=0.1, gray_srgb=(0.66, 0.64, 0.62))),
    "investor_exec_f": dict(
        groom=_groom_bob, hl=dict(f0=0.50, rec=0.0, tp=0.24, sb=-0.2, nape=-0.56, soft=0.06),
        hair=dict(base_srgb=(0.27, 0.15, 0.09), tip_srgb=(0.40, 0.25, 0.15)),
        brows=dict(thick=0.80, length=1.02, arch=0.0042, density=0.98, tail_drop=0.003), brow_srgb=(0.12, 0.072, 0.045),
        lashes=dict(length=1.1, density=1.0), lash_srgb=(0.05, 0.04, 0.04)),
}


def _cranium_bone(head_object, fit, fallback):
    """The vertex group that carries the cranium (the skin above the eyes), so hair follows the skull on any rig."""
    names = {g.index: g.name for g in head_object.vertex_groups}
    if not names:
        return fallback
    total = {}
    for v in head_object.data.vertices:
        if v.co.z > fit.eye_z + 0.03:
            for g in v.groups:
                total[g.group] = total.get(g.group, 0.0) + g.weight
    if not total:
        return fallback
    return names.get(max(total, key=total.get), fallback)


def build_hair(archetype_name, head_object, armature, head_bone_name="head", landmarks=None, groom=None):
    """
    Build head hair, eyebrows, eyelashes and facial hair for one character.

    head_object must hold only the head (skin, eyes, cap, glasses); skin faces are found by
    material name. landmarks may give {"eye_l": xyz, "eye_r": xyz} in head_object space.
    Returns the new "<archetype>_hair" object, parented to armature and skinned to the bone that
    carries the cranium (head_bone_name when the head has no vertex groups).
    """
    spec = GROOMS.get(groom or archetype_name)
    if spec is None:
        raise KeyError(f"human_hair: no groom for archetype {archetype_name!r}")
    seed = int(hashlib.sha1(archetype_name.encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed)
    fit = HeadFit(head_object, landmarks, seed=seed)
    mesh = CardMesh()
    pal = Palette(**spec["hair"])
    spec["groom"](fit, mesh, rng, pal, spec["hl"])
    brow_pal = Palette(spec["brow_srgb"]) if "brow_srgb" in spec else Palette(spec["hair"]["base_srgb"])
    build_brows(fit, mesh, rng, brow_pal, **spec.get("brows", {}))
    lash_pal = Palette(spec.get("lash_srgb", (0.06, 0.05, 0.05)))
    build_lashes(fit, mesh, rng, lash_pal, **spec.get("lashes", {}))
    beard_pal = Palette(**spec["beard_srgb"]) if "beard_srgb" in spec else pal
    if "stubble" in spec:
        build_beard(fit, mesh, rng, beard_pal, kind="stubble", **spec["stubble"])
    if "beard" in spec:
        build_beard(fit, mesh, rng, beard_pal, **spec["beard"])
    head_bone_name = _cranium_bone(head_object, fit, head_bone_name)
    base = mesh.base_color()
    mat = get_hair_material(archetype_name, base)
    obj = mesh.to_object(archetype_name + "_hair", mat, armature, head_bone_name, like=head_object, base_color=base)
    print(f"[human_hair] {archetype_name}: {mesh.count} verts, {len(mesh.quads)} quads {mesh.stats}; "
          f"ipd={fit.ipd * 1000:.0f}mm H={fit.H * 1000:.0f}mm W={fit.W * 1000:.0f}mm chin={1000 * (fit.eye_z - fit.chin_z):.0f}mm "
          f"mouth={1000 * (fit.eye_z - fit.mouth_z):.0f}mm brow={[round(1000 * (b - fit.eye_z)) for b in fit.brow_z]} bone={head_bone_name}")
    return obj
