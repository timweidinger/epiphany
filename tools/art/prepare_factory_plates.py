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
    lum_norm = np.clip((lum - lum_mean) * 1.15 + 0.5, 0.0, 1.0)

    # Low-pass filter photographic concrete luminance to eliminate noisy rocky plastic sparkle
    # and yield authentic smooth power-troweled Michigan factory concrete!
    trowel_med = box_blur(lum_norm, 5)
    trowel_broad = box_blur(lum_norm, 16)
    trowel_micro = box_blur(lum_norm, 1)

    # Warm-neutral weathered troweled concrete albedo (zero cold tin-foil blue cast!)
    base_tone = trowel_broad * 0.52 + trowel_med * 0.34 + trowel_micro * 0.14
    albedo = np.empty_like(raw)
    albedo[:, :, 0] = np.clip(0.115 + base_tone * 0.135, 0.075, 0.28)
    albedo[:, :, 1] = np.clip(0.115 + base_tone * 0.132, 0.075, 0.275)
    albedo[:, :, 2] = np.clip(0.109 + base_tone * 0.124, 0.070, 0.265)

    # Broad organic sheen zones: clear-epoxy worn satin forklift/shipping lanes vs dusty matte work zones
    rng = np.random.default_rng(4207)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

    satin_lane = np.zeros((h, w), dtype=np.float32)
    for _ in range(12):
        cx = rng.uniform(0.0, w)
        cy = rng.uniform(0.0, h)
        rx = rng.uniform(0.20, 0.40) * w
        ry = rng.uniform(0.14, 0.30) * h
        dx = np.minimum(np.abs(xx - cx), w - np.abs(xx - cx))
        dy = np.minimum(np.abs(yy - cy), h - np.abs(yy - cy))
        d2 = (dx / max(rx, 1.0)) ** 2 + (dy / max(ry, 1.0)) ** 2
        patch = np.clip(1.0 - d2, 0.0, 1.0) ** 1.35
        satin_lane = np.maximum(satin_lane, patch)
    satin_lane = box_blur(satin_lane, 14)

    dust_mask = np.zeros((h, w), dtype=np.float32)
    for _ in range(9):
        cx = rng.uniform(0.0, w)
        cy = rng.uniform(0.0, h)
        rad = rng.uniform(0.12, 0.24) * w
        dx = np.minimum(np.abs(xx - cx), w - np.abs(xx - cx))
        dy = np.minimum(np.abs(yy - cy), h - np.abs(yy - cy))
        d = np.sqrt(dx * dx + dy * dy) / max(rad, 1.0)
        patch = np.clip(1.0 - d * d, 0.0, 1.0) ** 1.45
        dust_mask = np.maximum(dust_mask, patch * 0.72)
    dust_mask = box_blur(dust_mask, 12)

    # Subtle faded grease & coolant patina stains (low contrast so they never look like detached floor shadow blobs!)
    grease_mask = np.zeros((h, w), dtype=np.float32)
    for _ in range(6):
        cx = rng.uniform(0.0, w)
        cy = rng.uniform(0.0, h)
        rad = rng.uniform(0.06, 0.13) * w
        dx = np.minimum(np.abs(xx - cx), w - np.abs(xx - cx))
        dy = np.minimum(np.abs(yy - cy), h - np.abs(yy - cy))
        d = np.sqrt(dx * dx + dy * dy) / max(rad, 1.0)
        blob = np.clip(1.0 - d * d, 0.0, 1.0) ** 1.7
        grease_mask = np.maximum(grease_mask, blob * 0.42)
    grease_mask = np.clip(grease_mask * (0.55 + (1.0 - trowel_med) * 0.60), 0.0, 1.0)

    # Subtle curved dark vulcanized rubber forklift & AGV tire skid tracks (seamless periodic wrap)
    skid_mask = np.zeros((h, w), dtype=np.float32)
    skid_specs = [
        (0.18, 0.065, 1.0, 0.3, 15.0, 0.44),
        (0.24, 0.065, 1.0, 0.3, 13.0, 0.38),
        (0.66, 0.082, 1.0, 2.2, 17.0, 0.42),
        (0.73, 0.082, 1.0, 2.2, 14.0, 0.36),
        (0.44, 0.110, 2.0, 1.1, 11.0, 0.28),
    ]
    x_norm = xx / float(w)
    for y_base, amp, freq, phase, half_w, strength in skid_specs:
        yc = (y_base + np.sin(x_norm * 2.0 * math.pi * freq + phase) * amp) * h
        dy = np.minimum(np.abs(yy - yc), h - np.abs(yy - yc))
        # Natural patchy brake/turn intensity along tire arc
        arc_mod = 0.40 + 0.60 * np.clip(np.sin(x_norm * 2.0 * math.pi * 3.0 + phase * 1.7) * 0.5 + 0.5, 0.0, 1.0)
        band = np.exp(-((dy / half_w) ** 2)) * arc_mod * strength
        skid_mask = np.maximum(skid_mask, band)
    # Cross-aisle sweeping forklift turn arc skids (curved rubber arcs like ref_factory_docks_and_props_v2!)
    for (cx_f, cy_f, rad_f, half_w, a0, a1, strength) in (
        (0.25, 0.30, 0.28, 12.0, 0.2, 1.85, 0.40),
        (0.25, 0.30, 0.34, 11.0, 0.2, 1.85, 0.34),
        (0.78, 0.72, 0.24, 11.0, 2.6, 4.45, 0.38),
        (0.78, 0.72, 0.30, 10.0, 2.6, 4.45, 0.32),
    ):
        dx_a = xx - cx_f * w
        dx_a = np.where(dx_a > w * 0.5, dx_a - w, np.where(dx_a < -w * 0.5, dx_a + w, dx_a))
        dy_a = yy - cy_f * h
        dy_a = np.where(dy_a > h * 0.5, dy_a - h, np.where(dy_a < -h * 0.5, dy_a + h, dy_a))
        r_a = np.sqrt(dx_a * dx_a + dy_a * dy_a)
        ang_a = np.mod(np.arctan2(dy_a, dx_a) + 2.0 * math.pi, 2.0 * math.pi)
        in_arc = np.clip((ang_a - a0) * 4.0, 0.0, 1.0) * np.clip((a1 - ang_a) * 4.0, 0.0, 1.0)
        arc_band = np.exp(-(((r_a - rad_f * w) / half_w) ** 2)) * in_arc * strength
        skid_mask = np.maximum(skid_mask, arc_band)
    skid_mask = np.clip(skid_mask * (0.68 + trowel_med * 0.52), 0.0, 0.62)

    # Organic concrete shrinkage hairlines (subtle thin meandering cracks)
    crack_mask = np.zeros((h, w), dtype=np.float32)
    crack_rng = np.random.default_rng(7711)
    for _ in range(4):
        cx = crack_rng.uniform(0.05, 0.95) * w
        cy = crack_rng.uniform(0.05, 0.95) * h
        ang = crack_rng.uniform(0.0, 2.0 * math.pi)
        steps = 110
        for _st in range(steps):
            ang += crack_rng.normal(0.0, 0.14)
            cx = (cx + math.cos(ang) * 2.2) % w
            cy = (cy + math.sin(ang) * 2.2) % h
            ix, iy = int(cx) % w, int(cy) % h
            crack_mask[iy, ix] = 0.65
            crack_mask[(iy + 1) % h, ix] = max(crack_mask[(iy + 1) % h, ix], 0.30)
            crack_mask[iy, (ix + 1) % w] = max(crack_mask[iy, (ix + 1) % w], 0.30)

    # Modulate dust/satin organically with smooth troweled concrete variation
    satin_lane = np.clip(satin_lane * (0.76 + (1.0 - trowel_broad) * 0.54), 0.0, 1.0)
    dust_mask = np.clip(dust_mask * (0.55 + trowel_broad * 0.68), 0.0, 1.0)

    # Apply subtle weathered tones: light grease tint, soft dusty concrete, rubber tire skids, hairlines
    albedo[:, :, 0] *= (1.0 - grease_mask * 0.16 - skid_mask * 0.36 - crack_mask * 0.28)
    albedo[:, :, 1] *= (1.0 - grease_mask * 0.15 - skid_mask * 0.36 - crack_mask * 0.28)
    albedo[:, :, 2] *= (1.0 - grease_mask * 0.14 - skid_mask * 0.34 - crack_mask * 0.26)
    albedo += dust_mask[:, :, None] * np.array([0.040, 0.039, 0.036], dtype=np.float32)

    # Soft weathered saw-cut control joints every 2.0m with dusty beveled edges (NO razor-sharp black grid lines!)
    joint_core = np.zeros((h, w), dtype=np.float32)
    joint_dust = np.zeros((h, w), dtype=np.float32)
    step = w // 2
    for k in range(2):
        p = k * step
        for dt in range(-5, 6):
            ad = abs(dt)
            w_core = max(0.0, 1.0 - ad * 0.34)
            w_dust = max(0.0, 1.0 - abs(ad - 3.0) * 0.35) * 0.42
            joint_core[:, (p + dt) % w] = np.maximum(joint_core[:, (p + dt) % w], w_core)
            joint_core[(p + dt) % h, :] = np.maximum(joint_core[(p + dt) % h, :], w_core)
            joint_dust[:, (p + dt) % w] = np.maximum(joint_dust[:, (p + dt) % w], w_dust)
            joint_dust[(p + dt) % h, :] = np.maximum(joint_dust[(p + dt) % h, :], w_dust)
    # Modulate joint depth slightly with concrete grain so edges read weathered and chipped, never digital
    joint_weathered = joint_core * (0.68 + trowel_med * 0.32)
    albedo *= (1.0 - joint_weathered[:, :, None] * 0.26)
    albedo += joint_dust[:, :, None] * np.array([0.016, 0.015, 0.014], dtype=np.float32)

    # Smooth power-troweled Sobel normal map (broad macro slab finish + gentle beveled saw-cut joint, ZERO bumpy plastic noise!)
    detail_h = trowel_broad * 0.62 + trowel_med * 0.32 + trowel_micro * 0.06 - joint_weathered * 0.20 - crack_mask * 0.12
    normal_rgb = sobel_normal(detail_h, strength=0.76)

    # Broad, low-frequency glossy-satin clear-epoxy wear sheen roughness map (0.20..0.65):
    # Dusty matte work zones (0.52-0.65) -> sealed troweled concrete (0.34-0.42) -> glossy-satin forklift/dock lanes (0.20-0.28)
    rough = (
        0.38
        + (trowel_broad - 0.5) * 0.18
        + dust_mask * 0.24
        + skid_mask * 0.12
        - satin_lane * 0.24
        - grease_mask * 0.10
        + joint_weathered * 0.14
    )
    rough = box_blur(np.clip(rough, 0.20, 0.65), 7)
    rough = np.clip(rough, 0.20, 0.65)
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
