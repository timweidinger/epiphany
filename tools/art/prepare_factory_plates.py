#!/usr/bin/env python3
"""
Derive compact photographic WebP PBR maps (albedo, Sobel tangent-space normal, and high-contrast roughness)
from the real 1024x1024 photographic plates in assets/pbr_plates/.

Run with:
  blender --background --python tools/art/prepare_factory_plates.py
"""

import math
import os
import subprocess
import numpy as np
import bpy

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PLATES_DIR = os.path.join(REPO_ROOT, "assets", "pbr_plates")
ASSETS_DIR = os.path.join(REPO_ROOT, "assets")


def load_plate_rgb(filename):
    path = os.path.join(PLATES_DIR, filename)
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size[0], img.size[1]
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    # Flip vertically so row 0 is top of image (standard top-down raster order)
    arr = px.reshape((h, w, 4))[::-1, :, :3].copy()
    return arr


def save_webp(rgb_float, out_path, quality=86, resize_to=None):
    h, w, _ = rgb_float.shape
    u8 = np.clip(np.round(rgb_float * 255.0), 0, 255).astype(np.uint8)
    vf = []
    if resize_to is not None:
        vf = ["-vf", f"scale={resize_to[0]}:{resize_to[1]}:flags=lanczos"]
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pixel_format", "rgb24",
        "-video_size", f"{w}x{h}", "-i", "pipe:0",
        *vf,
        "-c:v", "libwebp", "-quality", str(quality), "-compression_level", "6",
        out_path,
    ]
    subprocess.run(cmd, input=u8.tobytes(), check=True)
    kb = os.path.getsize(out_path) / 1024.0
    print(f"wrote {os.path.relpath(out_path, REPO_ROOT)} ({kb:.1f} KB)")


def box_blur(arr, radius):
    out = arr.astype(np.float32)
    for _ in range(2):
        # Horizontal pass (periodic wrap for seamless tiling)
        acc = np.zeros_like(out)
        for d in range(-radius, radius + 1):
            acc += np.roll(out, d, axis=1)
        out = acc / (2 * radius + 1)
        # Vertical pass (periodic wrap)
        acc = np.zeros_like(out)
        for d in range(-radius, radius + 1):
            acc += np.roll(out, d, axis=0)
        out = acc / (2 * radius + 1)
    return out


def sobel_normal(height, strength=3.2):
    # Periodic 3x3 Sobel kernel for clean seamless tangent-space normal maps
    tl = np.roll(np.roll(height, 1, axis=0), 1, axis=1)
    tc = np.roll(height, 1, axis=0)
    tr = np.roll(np.roll(height, 1, axis=0), -1, axis=1)
    ml = np.roll(height, 1, axis=1)
    mr = np.roll(height, -1, axis=1)
    bl = np.roll(np.roll(height, -1, axis=0), 1, axis=1)
    bc = np.roll(height, -1, axis=0)
    br = np.roll(np.roll(height, -1, axis=0), -1, axis=1)

    gx = (tr + 2.0 * mr + br) - (tl + 2.0 * ml + bl)
    gy = (bl + 2.0 * bc + br) - (tl + 2.0 * tc + tr)

    nx = -gx * strength
    ny = gy * strength
    nz = np.ones_like(height)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    rgb = np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1)
    return np.clip(rgb, 0.0, 1.0)


def generate_floor_maps():
    raw = load_plate_rgb("epoxy_concrete_floor.jpg")
    h, w, _ = raw.shape
    lum = raw[:, :, 0] * 0.299 + raw[:, :, 1] * 0.587 + raw[:, :, 2] * 0.114
    lum_mean = float(np.mean(lum))
    lum_norm = np.clip((lum - lum_mean) * 1.45 + 0.5, 0.0, 1.0)

    # Deep moody dark charcoal weathered epoxy concrete floor (exact match to DSLR factory reference!)
    albedo = np.empty_like(raw)
    albedo[:, :, 0] = np.clip(raw[:, :, 0] * 0.36 + 0.010, 0.025, 0.24)
    albedo[:, :, 1] = np.clip(raw[:, :, 1] * 0.36 + 0.011, 0.026, 0.24)
    albedo[:, :, 2] = np.clip(raw[:, :, 2] * 0.35 + 0.011, 0.026, 0.24)

    # Smooth macro tonal variation + matched oil sheen puddles (glossy dark pools vs matte dusty wear)
    rng = np.random.default_rng(4207)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    oil_mask = np.zeros((h, w), dtype=np.float32)
    for _ in range(14):
        cx = rng.uniform(0.0, w)
        cy = rng.uniform(0.0, h)
        rad = rng.uniform(0.055, 0.13) * w
        dx = np.minimum(np.abs(xx - cx), w - np.abs(xx - cx))
        dy = np.minimum(np.abs(yy - cy), h - np.abs(yy - cy))
        d = np.sqrt(dx * dx + dy * dy) / max(rad, 1.0)
        puddle = np.clip(1.0 - d * d, 0.0, 1.0) ** 1.6
        oil_mask = np.maximum(oil_mask, puddle)

    dust_mask = np.zeros((h, w), dtype=np.float32)
    for _ in range(10):
        cx = rng.uniform(0.0, w)
        cy = rng.uniform(0.0, h)
        rad = rng.uniform(0.08, 0.17) * w
        dx = np.minimum(np.abs(xx - cx), w - np.abs(xx - cx))
        dy = np.minimum(np.abs(yy - cy), h - np.abs(yy - cy))
        d = np.sqrt(dx * dx + dy * dy) / max(rad, 1.0)
        patch = np.clip(1.0 - d * d, 0.0, 1.0) ** 1.4
        dust_mask = np.maximum(dust_mask, patch * 0.72)

    # Modulate oil/dust masks by real photographic concrete luminance so puddles follow real surface texture organically
    oil_mask = np.clip(oil_mask * (0.45 + (1.0 - lum_norm) * 0.95), 0.0, 1.0)
    dust_mask = np.clip(dust_mask * (0.45 + lum_norm * 0.90), 0.0, 1.0)

    # Darken oil patches slightly with subtle cool petroleum sheen
    albedo[:, :, 0] *= (1.0 - oil_mask * 0.24)
    albedo[:, :, 1] *= (1.0 - oil_mask * 0.21)
    albedo[:, :, 2] *= (1.0 - oil_mask * 0.18)
    # Light dusty concrete wear
    albedo += dust_mask[:, :, None] * np.array([0.028, 0.030, 0.034], dtype=np.float32)

    # Subtle 2x2 real-world concrete slab expansion joints (every 2.0m on 4m tile -> zero high-frequency moire!)
    joint_mask = np.zeros((h, w), dtype=np.float32)
    step = w // 2
    for k in range(2):
        p = k * step
        for dt in range(-2, 3):
            wgt = 1.0 - abs(dt) * 0.28
            joint_mask[:, (p + dt) % w] = np.maximum(joint_mask[:, (p + dt) % w], wgt)
            joint_mask[(p + dt) % h, :] = np.maximum(joint_mask[(p + dt) % h, :], wgt)
    albedo *= (1.0 - joint_mask[:, :, None] * 0.62)

    # True Sobel tangent-space normal map from photographic luminance + smooth macro trowel relief + recessed joints
    smooth_h = box_blur(lum_norm, 3)
    detail_h = lum_norm * 0.58 + smooth_h * 0.42 - joint_mask * 0.55
    normal_rgb = sobel_normal(detail_h, strength=2.6)

    # High-contrast physical roughness map driven primarily by real photographic trowel/aggregate variation:
    # Glossy wet epoxy/oil sheen (0.10-0.22) vs troweled satin epoxy (0.28-0.44) vs dusty matte concrete (0.62-0.84)
    rough = 0.24 + lum_norm * 0.30 + dust_mask * 0.34 - oil_mask * 0.20 + joint_mask * 0.48
    rough = np.clip(rough, 0.10, 0.86)
    rough_rgb = np.stack([rough, rough, rough], axis=-1)

    save_webp(albedo, os.path.join(ASSETS_DIR, "factory_floor_albedo.webp"), quality=88)
    save_webp(normal_rgb, os.path.join(ASSETS_DIR, "factory_floor_normal.webp"), quality=90)
    save_webp(rough_rgb, os.path.join(ASSETS_DIR, "factory_floor_rough.webp"), quality=88, resize_to=(512, 512))


def generate_dado_maps():
    raw = load_plate_rgb("cinderblock_garage_wall.jpg")
    h, w, _ = raw.shape
    lum = raw[:, :, 0] * 0.299 + raw[:, :, 1] * 0.587 + raw[:, :, 2] * 0.114

    # Moody warm-neutral charcoal painted industrial cinderblock lower wall (zero blue cast!)
    albedo = np.empty_like(raw)
    albedo[:, :, 0] = np.clip(raw[:, :, 0] * 0.50 + 0.016, 0.04, 0.38)
    albedo[:, :, 1] = np.clip(raw[:, :, 1] * 0.50 + 0.016, 0.04, 0.38)
    albedo[:, :, 2] = np.clip(raw[:, :, 2] * 0.49 + 0.016, 0.04, 0.37)

    # Floor-level industrial scuff & grime rise along bottom 26%
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    grime = np.clip((yy - 0.72) / 0.28, 0.0, 1.0) ** 1.4
    albedo *= (1.0 - grime[:, :, None] * 0.48)

    # Clean architectural dark steel & muted industrial amber bumper cap band along top (zero diagonal hazard aliasing!)
    cap_h = int(h * 0.075)
    albedo[:cap_h, :, :] = np.array([0.08, 0.10, 0.13], dtype=np.float32)
    albedo[int(cap_h * 0.22):int(cap_h * 0.68), :, :] = np.array([0.62, 0.42, 0.09], dtype=np.float32)
    albedo[cap_h:cap_h + 6, :, :] *= 0.35

    # Sobel normal map directly from photographic masonry mortar joints & block porosity
    smooth_l = box_blur(lum, 2)
    height = lum * 0.60 + smooth_l * 0.40
    height[:cap_h, :] = 0.72
    height[cap_h:cap_h + 4, :] = 0.20
    normal_rgb = sobel_normal(height, strength=2.4)

    save_webp(albedo, os.path.join(ASSETS_DIR, "factory_dado_albedo.webp"), quality=86)
    save_webp(normal_rgb, os.path.join(ASSETS_DIR, "factory_dado_normal.webp"), quality=88, resize_to=(512, 512))


def main():
    generate_floor_maps()
    generate_dado_maps()
    print("Prepared real photographic factory PBR plates.")


if __name__ == "__main__":
    main()
