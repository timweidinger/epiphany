#!/usr/bin/env bash
# Build dist/: inline sim.js and runtime asset manifest into game.html, bundle self-contained Three.js vendor files, and copy concept/assets/audio.
set -euo pipefail
cd "$(dirname "$0")"

rm -rf dist
mkdir -p dist/vendor/draco dist/concept dist/assets dist/audio .cache/three-r147

# Fetch and cache Three.js r147.0 + GLTFLoader + DRACOLoader + postprocessing locally so dist/ has zero external CDN dependencies at runtime
fetch_cached() {
  local name="$1"
  local url="$2"
  local dest="$3"
  if [ ! -s ".cache/three-r147/$name" ]; then
    curl -fsSL "$url" -o ".cache/three-r147/$name"
  fi
  cp ".cache/three-r147/$name" "$dest"
}

fetch_cached "three.min.js" "https://cdn.jsdelivr.net/npm/three@0.147.0/build/three.min.js" "dist/vendor/three.min.js"
fetch_cached "GLTFLoader.js" "https://cdn.jsdelivr.net/npm/three@0.147.0/examples/js/loaders/GLTFLoader.js" "dist/vendor/GLTFLoader.js"
fetch_cached "DRACOLoader.js" "https://cdn.jsdelivr.net/npm/three@0.147.0/examples/js/loaders/DRACOLoader.js" "dist/vendor/DRACOLoader.js"
fetch_cached "draco_wasm_wrapper.js" "https://cdn.jsdelivr.net/npm/three@0.147.0/examples/js/libs/draco/gltf/draco_wasm_wrapper.js" "dist/vendor/draco/draco_wasm_wrapper.js"
fetch_cached "draco_decoder.wasm" "https://cdn.jsdelivr.net/npm/three@0.147.0/examples/js/libs/draco/gltf/draco_decoder.wasm" "dist/vendor/draco/draco_decoder.wasm"
fetch_cached "CopyShader.js" "https://cdn.jsdelivr.net/npm/three@0.147.0/examples/js/shaders/CopyShader.js" "dist/vendor/CopyShader.js"
fetch_cached "LuminosityHighPassShader.js" "https://cdn.jsdelivr.net/npm/three@0.147.0/examples/js/shaders/LuminosityHighPassShader.js" "dist/vendor/LuminosityHighPassShader.js"
fetch_cached "EffectComposer.js" "https://cdn.jsdelivr.net/npm/three@0.147.0/examples/js/postprocessing/EffectComposer.js" "dist/vendor/EffectComposer.js"
fetch_cached "RenderPass.js" "https://cdn.jsdelivr.net/npm/three@0.147.0/examples/js/postprocessing/RenderPass.js" "dist/vendor/RenderPass.js"
fetch_cached "ShaderPass.js" "https://cdn.jsdelivr.net/npm/three@0.147.0/examples/js/postprocessing/ShaderPass.js" "dist/vendor/ShaderPass.js"
fetch_cached "UnrealBloomPass.js" "https://cdn.jsdelivr.net/npm/three@0.147.0/examples/js/postprocessing/UnrealBloomPass.js" "dist/vendor/UnrealBloomPass.js"

# Copy concept art, Blender GLB assets, satellite Earth & factory photographic PBR WebP textures, runtime Act 2 PBR plates, ElevenLabs audio, and modular Factory Floor engines if present
[ -d concept ] && cp -r concept/. dist/concept/
[ -d assets ] && cp -r assets/. dist/assets/
rm -rf dist/assets/pbr_plates dist/assets/cc0_human dist/assets/act2_plates
compgen -G "assets/earth_*.webp" >/dev/null && cp assets/earth_*.webp dist/assets/
compgen -G "assets/factory_*.webp" >/dev/null && cp assets/factory_*.webp dist/assets/
if [ -d assets/act2_plates ]; then
  mkdir -p dist/assets/act2_plates
  compgen -G "assets/act2_plates/*.webp" >/dev/null && cp assets/act2_plates/*.webp dist/assets/act2_plates/
  compgen -G "assets/act2_plates/*.jpg" >/dev/null && cp assets/act2_plates/*.jpg dist/assets/act2_plates/
fi
if [ -d assets/ibl ]; then
  mkdir -p dist/assets/ibl
  compgen -G "assets/ibl/ibl_*.hdr" >/dev/null && cp assets/ibl/ibl_*.hdr dist/assets/ibl/
fi
[ -d public ] && cp -r public/. dist/
[ -f org_hiring.js ] && cp org_hiring.js dist/org_hiring.js
[ -f plants_network.js ] && cp plants_network.js dist/plants_network.js
[ -f factory_sim.js ] && cp factory_sim.js dist/factory_sim.js
[ -f oem_supply.js ] && cp oem_supply.js dist/oem_supply.js
[ -f story_beats.js ] && cp story_beats.js dist/story_beats.js
[ -f save_state.js ] && cp save_state.js dist/save_state.js
[ -f globe_map_3d.js ] && cp globe_map_3d.js dist/globe_map_3d.js
[ -f oem_ui.js ] && cp oem_ui.js dist/oem_ui.js
[ -f epiphany_lookdev.js ] && cp epiphany_lookdev.js dist/epiphany_lookdev.js
[ -f factory_3d.js ] && cp factory_3d.js dist/factory_3d.js
[ -f depot_lot_3d.js ] && cp depot_lot_3d.js dist/depot_lot_3d.js
[ -f pitch_room_3d.js ] && cp pitch_room_3d.js dist/pitch_room_3d.js

TAG="$(git rev-parse --short HEAD 2>/dev/null || echo dev)"
TAG="$TAG" python3 -c '
import glob, json, os

src = open("game.html", encoding="utf-8").read()
sim = open("sim.js", encoding="utf-8").read()
act2_hustle = open("act2_hustle.js", encoding="utf-8").read()
act2_ui = open("act2_ui.js", encoding="utf-8").read()
for marker in ("/*SIM*/", "/*ACT2_HUSTLE*/", "/*ACT2_UI*/", "/*ASSET_MANIFEST*/", "/*BUILD*/"):
    assert marker in src, f"Missing marker: {marker}"

glbs = sorted(os.path.relpath(p, "dist").replace("\\", "/") for p in glob.glob("dist/assets/**/*.glb", recursive=True))
audio = sorted(os.path.relpath(p, "dist").replace("\\", "/") for p in glob.glob("dist/audio/**/*.*", recursive=True))
concept = sorted(os.path.relpath(p, "dist").replace("\\", "/") for p in glob.glob("dist/concept/*.*"))
thermolock_spec = json.load(open("dist/assets/thermolock82.json", encoding="utf-8")) if os.path.exists("dist/assets/thermolock82.json") else None
garage_manifest = json.load(open("dist/assets/garage_manifest.json", encoding="utf-8")) if os.path.exists("dist/assets/garage_manifest.json") else None
manifest = {
    "glbs": glbs,
    "audio": audio,
    "concept": concept,
    "thermolockSpec": thermolock_spec,
    "garageManifest": garage_manifest,
}

out = (
    src.replace("/*SIM*/", sim)
       .replace("/*ACT2_HUSTLE*/", act2_hustle)
       .replace("/*ACT2_UI*/", act2_ui)
       .replace("/*ASSET_MANIFEST*/", json.dumps(manifest, separators=(",", ":")))
       .replace("/*BUILD*/", os.environ["TAG"])
)
open("dist/index.html", "w", encoding="utf-8").write(out)
'

# Enforce zero em dashes and American English spelling
if grep -rl "—" dist/index.html sim.js act2_hustle.js act2_ui.js org_hiring.js plants_network.js factory_sim.js oem_supply.js story_beats.js save_state.js globe_map_3d.js oem_ui.js epiphany_lookdev.js factory_3d.js depot_lot_3d.js pitch_room_3d.js tools/blender/crew_workers.py tools/blender/factory_machines.py tools/art/generate_earth_textures.py tools/art/prepare_factory_plates.py game.html README.md wrangler.jsonc tests/ 2>/dev/null; then
  echo "EM DASH FOUND" >&2
  exit 1
fi

BRIT='colour|centre|\bgrey\b|defence|behaviour|favour|armour|travelled|cancelled|organis(e|ing|ation)|realis(e|ing)|analys(e|ing)\b|licence|neighbour|honour'
if grep -rniIE "$BRIT" sim.js act2_hustle.js act2_ui.js org_hiring.js plants_network.js factory_sim.js oem_supply.js story_beats.js save_state.js globe_map_3d.js oem_ui.js epiphany_lookdev.js factory_3d.js depot_lot_3d.js pitch_room_3d.js tools/blender/crew_workers.py tools/blender/factory_machines.py tools/art/generate_earth_textures.py tools/art/prepare_factory_plates.py game.html README.md wrangler.jsonc tests/ 2>/dev/null; then
  echo "BRITISH SPELLING FOUND" >&2
  exit 1
fi

echo "built dist/ ($(du -sh dist | cut -f1))"
