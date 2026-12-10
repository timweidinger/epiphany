#!/usr/bin/env python3
"""Generate photorealistic 2048x1024 satellite Earth PBR WebP textures for Epiphany's 3D Globe.

Outputs (all 2048x1024 equirectangular, prime meridian at u=0.5, north up):
  - assets/earth_albedo.webp       : NASA Blue Marble satellite color with enhanced biome & bathymetry contrast
  - assets/earth_normal.webp       : Tangent-space topographic relief normal map (flat oceans, crisp mountain ranges)
  - assets/earth_rough_night.webp  : R = PBR roughness (glossy oceans, matte land), G = Black Marble city-light intensity, B = urban warmth
  - assets/earth_clouds.webp       : RGBA satellite cloud layer (clean clear-sky alpha, soft swirling cyclones)

Source imagery: Public-domain NASA Visible Earth (Blue Marble Next Generation, Black Marble, SRTM/ETOPO relief, NASA clouds)
mirrored via Three.js planetary texture plates and cached locally in .cache/earth/.
"""

import math
import os
import sys
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, sobel

ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = ROOT / ".cache" / "earth"
ASSETS_DIR = ROOT / "assets"

TARGET_W = 2048
TARGET_H = 1024

SOURCES = {
    "earth_day_4096.jpg": "https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/textures/planets/earth_day_4096.jpg",
    "earth_night_4096.jpg": "https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/textures/planets/earth_night_4096.jpg",
    "earth_bump_roughness_clouds_4096.jpg": "https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/textures/planets/earth_bump_roughness_clouds_4096.jpg",
    "earth_normal_2048.jpg": "https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/textures/planets/earth_normal_2048.jpg",
}

# Key industrial / OEM metropolitan hubs subtly reinforced so twilight city clusters read crisply at orbital distance
KEY_METRO_CORRIDORS = [
    # (lat, lon, radius_deg, boost)
    (42.33, -83.05, 1.35, 0.28),   # Detroit HQ / Meridian
    (41.88, -87.63, 1.45, 0.22),   # Chicago
    (40.71, -74.01, 1.55, 0.26),   # New York / Northeast corridor
    (30.27, -97.74, 1.25, 0.24),   # Austin / Apex Volt
    (25.69, -100.32, 1.25, 0.30),  # Monterrey Gigaplant
    (19.43, -99.13, 1.50, 0.24),   # Mexico City
    (48.78, 9.18, 1.30, 0.28),     # Stuttgart Annex
    (48.14, 11.58, 1.25, 0.26),    # Munich / Bavaria Antrieb
    (51.45, 7.01, 1.45, 0.22),     # Ruhr industrial belt
    (48.86, 2.35, 1.40, 0.22),     # Paris
    (51.51, -0.13, 1.40, 0.22),    # London
    (35.18, 136.91, 1.25, 0.30),   # Nagoya / Aichi Lean Plant / Kuroda
    (35.68, 139.69, 1.45, 0.26),   # Tokyo
    (34.69, 135.50, 1.25, 0.24),   # Osaka / Kansai
]


def ensure_sources():
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    paths = {}
    for fname, url in SOURCES.items():
        dest = CACHE_DIR / fname
        if not dest.exists() or dest.stat().st_size == 0:
            print(f"[earth] downloading {fname} ...")
            urllib.request.urlretrieve(url, dest)
        paths[fname] = dest
    return paths


def load_rgb_float(path, size=(TARGET_W, TARGET_H)):
    img = Image.open(path).convert("RGB")
    if img.size != size:
        img = img.resize(size, Image.Resampling.LANCZOS)
    return np.asarray(img, dtype=np.float32) / 255.0


def build_albedo(day_rgb, land_mask):
    """Color-grade NASA Blue Marble for crisp orbital satellite clarity under ACES Filmic."""
    out = day_rgb.copy()
    land = land_mask[..., None]
    ocean = 1.0 - land

    # Ocean grading: deep sapphire abyss with crisp turquoise-cyan coastal shelf gradients
    ocean_r = np.clip(out[..., 0] * 0.78, 0.0, 1.0)
    ocean_g = np.clip(out[..., 1] * 0.94 + 0.012, 0.0, 1.0)
    ocean_b = np.clip(out[..., 2] * 1.12 + 0.035, 0.0, 1.0)
    ocean_graded = np.stack([ocean_r, ocean_g, ocean_b], axis=-1)

    # Land grading: richer biome saturation (forest greens, warm desert ochres, crisp alpine snow)
    luma = 0.299 * out[..., 0] + 0.587 * out[..., 1] + 0.114 * out[..., 2]
    sat_boost = 1.18
    land_sat = luma[..., None] + (out - luma[..., None]) * sat_boost
    # Gentle S-curve contrast on land so mountain ridges & river basins pop cleanly
    land_graded = np.clip((land_sat - 0.5) * 1.08 + 0.505, 0.0, 1.0)

    # Subtle micro-sharpening via unsharp mask on land
    blur = np.stack([gaussian_filter(land_graded[..., c], sigma=1.2) for c in range(3)], axis=-1)
    land_sharp = np.clip(land_graded + 0.32 * (land_graded - blur), 0.0, 1.0)

    combined = ocean_graded * ocean + land_sharp * land
    return np.clip(combined * 255.0 + 0.5, 0, 255).astype(np.uint8)


def build_normal_map(bump_4k, norm_2k, land_mask):
    """Build crisp tangent-space normal map from 4K elevation + NASA 2K normal, flat on oceans."""
    # Compute smooth Sobel gradient at 4K then downsample to 2K for crisp anti-aliased mountain ridges
    elev = gaussian_filter(bump_4k.astype(np.float32), sigma=0.7)
    dx_4k = sobel(elev, axis=1, mode="wrap")
    dy_4k = sobel(elev, axis=0, mode="nearest")

    # Downsample gradients cleanly to 2048x1024
    dx = np.asarray(
        Image.fromarray(dx_4k).resize((TARGET_W, TARGET_H), Image.Resampling.BILINEAR),
        dtype=np.float32,
    )
    dy = np.asarray(
        Image.fromarray(dy_4k).resize((TARGET_W, TARGET_H), Image.Resampling.BILINEAR),
        dtype=np.float32,
    )

    # Latitude cosine compensation so polar longitudinal derivatives do not distort
    lat_rad = np.linspace(math.pi * 0.5, -math.pi * 0.5, TARGET_H, dtype=np.float32)[:, None]
    cos_lat = np.clip(np.cos(lat_rad), 0.22, 1.0)
    strength = 4.6
    nx_e = -dx * (strength / cos_lat)
    ny_e = dy * strength
    nz_e = np.ones_like(nx_e)
    inv_len = 1.0 / np.sqrt(nx_e * nx_e + ny_e * ny_e + nz_e * nz_e + 1e-6)
    nx_e *= inv_len
    ny_e *= inv_len
    nz_e *= inv_len

    # Unpack NASA 2048 normal map into [-1, 1] and blend with elevation-derived relief
    nx_n = norm_2k[..., 0] * 2.0 - 1.0
    ny_n = norm_2k[..., 1] * 2.0 - 1.0
    nz_n = np.clip(norm_2k[..., 2] * 2.0 - 1.0, 0.1, 1.0)

    # Blend 55% 4K-derived relief + 45% NASA normal map, attenuated strictly to land
    w = np.clip(land_mask, 0.0, 1.0)
    nx = (0.55 * nx_e + 0.45 * nx_n) * w
    ny = (0.55 * ny_e + 0.45 * ny_n) * w
    nz = np.sqrt(np.clip(1.0 - nx * nx - ny * ny, 0.04, 1.0))

    n_rgb = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    return np.clip(n_rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)


def build_rough_night(day_rgb, rough_2k, night_rgb, land_mask):
    """Pack PBR roughness (R), NASA Black Marble city lights (G), and urban color warmth (B)."""
    # R channel: physically-tuned PBR roughness
    # Oceans/lakes = 0.17 (crisp orbital sun-glint), Land = 0.86 (matte), Snow/ice = 0.56
    snow_mask = np.clip((day_rgb[..., 0] + day_rgb[..., 1] + day_rgb[..., 2]) / 3.0 - 0.68, 0.0, 1.0) * 3.0
    snow_mask = np.clip(snow_mask, 0.0, 1.0) * land_mask
    rough = 0.17 * (1.0 - land_mask) + 0.87 * land_mask - 0.28 * snow_mask
    # Blend subtly with original NASA roughness transition at coastlines
    rough = np.clip(0.85 * rough + 0.15 * rough_2k, 0.12, 0.96)

    # G channel: isolate genuine golden city-light radiance from NASA Black Marble
    # Dark blue ocean/night background has B > R; city lights have strong warm R & G!
    warm_signal = np.maximum(0.0, 0.60 * night_rgb[..., 0] + 0.40 * night_rgb[..., 1] - 0.42 * night_rgb[..., 2])
    bright_core = np.maximum(0.0, np.min(night_rgb, axis=-1) - 0.14) * 1.45
    city_raw = np.clip(warm_signal * 1.65 + bright_core, 0.0, 1.0)
    # Apply subtle gamma curve so arterial corridors & megacities pop crisply without noisy dust
    city_clean = np.power(np.clip((city_raw - 0.03) / 0.97, 0.0, 1.0), 0.78)
    # Mask strictly to land so zero lights bleed into ocean
    city_land = city_clean * np.clip(land_mask * 1.35, 0.0, 1.0)

    # Subtle reinforcement around Epiphany's 14 industrial & OEM metro corridors (strictly land-masked)
    lon_grid = np.linspace(-180.0, 180.0, TARGET_W, endpoint=False, dtype=np.float32)[None, :]
    lat_grid = np.linspace(90.0, -90.0, TARGET_H, endpoint=False, dtype=np.float32)[:, None]
    metro_boost = np.zeros((TARGET_H, TARGET_W), dtype=np.float32)
    for lat, lon, rad_deg, strength in KEY_METRO_CORRIDORS:
        cos_l = max(0.35, math.cos(math.radians(lat)))
        dlon = ((lon_grid - lon + 180.0) % 360.0) - 180.0
        d2 = (lat_grid - lat) ** 2 + (dlon * cos_l) ** 2
        metro_boost += strength * np.exp(-d2 / (2.0 * (rad_deg * 0.55) ** 2))

    # Modulate boost by existing city structure so real urban filaments stay authentic
    city_intensity = np.clip(city_land + metro_boost * (0.35 + 0.65 * city_land) * land_mask, 0.0, 1.0)

    # B channel: warm incandescent core indicator (high in dense city cores, lower in amber outskirts)
    halo = gaussian_filter(city_intensity, sigma=1.6)
    warmth = np.clip(0.35 * halo + 0.65 * np.power(city_intensity, 1.35), 0.0, 1.0)

    packed = np.stack([rough, city_intensity, warmth], axis=-1)
    return np.clip(packed * 255.0 + 0.5, 0, 255).astype(np.uint8)


def build_clouds(clouds_2k):
    """Build crisp 2048x1024 RGBA satellite cloud sheet with transparent clear skies."""
    # Lift clear-sky floor so oceans & continents stay razor-sharp between cloud bands
    c = np.clip((clouds_2k - 0.14) / 0.86, 0.0, 1.0)
    # Soften mid-range cloud wisps while keeping dense cyclone cores bright
    alpha = np.power(c, 1.12) * 0.88
    # Lightly smooth tiny JPEG mosquito noise without blurring swirling bands
    alpha = gaussian_filter(alpha, sigma=0.55)
    alpha = np.clip(alpha, 0.0, 0.90)

    # Sunlit crisp cloud white with faint cool atmospheric tint in thin wisps
    r = np.clip(0.95 + 0.05 * alpha, 0.0, 1.0)
    g = np.clip(0.97 + 0.03 * alpha, 0.0, 1.0)
    b = np.ones_like(alpha)

    rgba = np.stack([r, g, b, alpha], axis=-1)
    return np.clip(rgba * 255.0 + 0.5, 0, 255).astype(np.uint8)


def main():
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    paths = ensure_sources()

    print("[earth] loading 4K NASA source plates ...")
    day_2k = load_rgb_float(paths["earth_day_4096.jpg"], (TARGET_W, TARGET_H))
    night_2k = load_rgb_float(paths["earth_night_4096.jpg"], (TARGET_W, TARGET_H))
    norm_2k = load_rgb_float(paths["earth_normal_2048.jpg"], (TARGET_W, TARGET_H))

    brc_4k_img = Image.open(paths["earth_bump_roughness_clouds_4096.jpg"]).convert("RGB")
    brc_4k = np.asarray(brc_4k_img, dtype=np.float32) / 255.0
    brc_2k = np.asarray(brc_4k_img.resize((TARGET_W, TARGET_H), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0

    bump_4k = brc_4k[..., 0]
    rough_2k = brc_2k[..., 1]
    clouds_2k = brc_2k[..., 2]

    # Smooth land mask from NASA roughness channel (ocean ~0.02, land ~0.95)
    land_mask = np.clip((rough_2k - 0.18) / 0.55, 0.0, 1.0)

    print("[earth] baking 2048x1024 PBR satellite maps ...")
    albedo_u8 = build_albedo(day_2k, land_mask)
    normal_u8 = build_normal_map(bump_4k, norm_2k, land_mask)
    rough_night_u8 = build_rough_night(day_2k, rough_2k, night_2k, land_mask)
    clouds_u8 = build_clouds(clouds_2k)

    outputs = [
        ("earth_albedo.webp", Image.fromarray(albedo_u8, mode="RGB"), 88),
        ("earth_normal.webp", Image.fromarray(normal_u8, mode="RGB"), 88),
        ("earth_rough_night.webp", Image.fromarray(rough_night_u8, mode="RGB"), 86),
        ("earth_clouds.webp", Image.fromarray(clouds_u8, mode="RGBA"), 82),
    ]

    total_bytes = 0
    for fname, img, quality in outputs:
        out_path = ASSETS_DIR / fname
        img.save(out_path, format="WEBP", quality=quality, method=6)
        size = out_path.stat().st_size
        total_bytes += size
        print(f"  wrote {out_path.relative_to(ROOT)} ({img.size[0]}x{img.size[1]}, {size / 1024:.1f} KB)")

    total_mb = total_bytes / (1024.0 * 1024.0)
    print(f"[earth] total satellite PBR texture footprint: {total_mb:.2f} MB (budget <= 2.50 MB)")
    if total_mb > 2.50:
        print("ERROR: Earth texture footprint exceeded 2.50 MB budget!", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
