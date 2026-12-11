#!/usr/bin/env bash
# Build dist/: inline sim.js and runtime asset manifest into game.html, bundle self-contained Three.js vendor files, and copy concept/assets/audio.
set -euo pipefail
cd "$(dirname "$0")"

rm -rf dist
mkdir -p dist/vendor/draco dist/concept dist/assets dist/audio .cache/three-r187

# Build and cache Three.js r187.0 + loaders + postprocessing + three-mesh-bvh + three-gpu-pathtracer locally
# so dist/ has zero external CDN dependencies at runtime and repeat builds are instant & offline.
CACHE_DIR=".cache/three-r187"
if [ ! -s "$CACHE_DIR/three-bundle.js" ] || [ ! -s "$CACHE_DIR/draco_wasm_wrapper.js" ] || [ ! -s "$CACHE_DIR/draco_decoder.wasm" ]; then
  PKG_DIR="$CACHE_DIR/pkg"
  mkdir -p "$PKG_DIR"
  if [ ! -d "$PKG_DIR/node_modules/three" ] || [ ! -d "$PKG_DIR/node_modules/three-mesh-bvh" ] || [ ! -d "$PKG_DIR/node_modules/three-gpu-pathtracer" ]; then
    if [ -d "/tmp/epiphany_pathtracer_dfr/node_modules/three" ] && [ -d "/tmp/epiphany_pathtracer_dfr/node_modules/three-mesh-bvh" ] && [ -d "/tmp/epiphany_pathtracer_dfr/node_modules/three-gpu-pathtracer" ]; then
      mkdir -p "$PKG_DIR/node_modules"
      cp -a /tmp/epiphany_pathtracer_dfr/node_modules/three "$PKG_DIR/node_modules/"
      cp -a /tmp/epiphany_pathtracer_dfr/node_modules/three-mesh-bvh "$PKG_DIR/node_modules/"
      cp -a /tmp/epiphany_pathtracer_dfr/node_modules/three-gpu-pathtracer "$PKG_DIR/node_modules/"
    else
      (
        cd "$PKG_DIR"
        [ -f package.json ] || printf '{"private":true}\n' > package.json
        npm install --no-audit --no-fund three@0.187.0 three-mesh-bvh@0.9.17 three-gpu-pathtracer@0.0.28
      )
    fi
  fi

  cat > "$PKG_DIR/entry.mjs" <<'EOF'
import * as THREE_NS from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { DRACOLoader } from "three/examples/jsm/loaders/DRACOLoader.js";
import { EffectComposer } from "three/examples/jsm/postprocessing/EffectComposer.js";
import { RenderPass } from "three/examples/jsm/postprocessing/RenderPass.js";
import { ShaderPass } from "three/examples/jsm/postprocessing/ShaderPass.js";
import { UnrealBloomPass } from "three/examples/jsm/postprocessing/UnrealBloomPass.js";
import { FullScreenQuad } from "three/examples/jsm/postprocessing/Pass.js";
import { CopyShader } from "three/examples/jsm/shaders/CopyShader.js";
import { LuminosityHighPassShader } from "three/examples/jsm/shaders/LuminosityHighPassShader.js";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import * as THREE_BVH from "three-mesh-bvh";
import {
  WebGLPathTracer,
  PhysicalCamera,
  PhysicalSpotLight,
  ShapedAreaLight,
  DenoiseMaterial,
  PathTracingRenderer,
  PathTracingSceneGenerator,
  DynamicPathTracingSceneGenerator,
  PhysicalPathTracingMaterial,
  BlurredEnvMapGenerator,
  GradientEquirectTexture
} from "three-gpu-pathtracer";
import { EquirectHdrInfoUniform } from "three-gpu-pathtracer/src/uniforms/EquirectHdrInfoUniform.js";
import { RenderTarget2DArray } from "three-gpu-pathtracer/src/uniforms/RenderTarget2DArray.js";

// Link RenderTarget2DArray textures to their owning render target so teardown disposes GPU array targets cleanly (+0/+0).
const _origSetTextures = RenderTarget2DArray.prototype.setTextures;
RenderTarget2DArray.prototype.setTextures = function (...args) {
  if (this.texture) this.texture.__ownerRenderTarget = this;
  return _origSetTextures.apply(this, args);
};

const THREE = Object.assign({}, THREE_NS, {
  GLTFLoader,
  DRACOLoader,
  EffectComposer,
  RenderPass,
  ShaderPass,
  UnrealBloomPass,
  FullScreenQuad,
  CopyShader,
  LuminosityHighPassShader,
  mergeGeometries
});

const THREE_PT = {
  WebGLPathTracer,
  PhysicalCamera,
  PhysicalSpotLight,
  ShapedAreaLight,
  DenoiseMaterial,
  EquirectHdrInfoUniform,
  PathTracingRenderer,
  PathTracingSceneGenerator,
  DynamicPathTracingSceneGenerator,
  PhysicalPathTracingMaterial,
  BlurredEnvMapGenerator,
  GradientEquirectTexture,
  MeshBVH: THREE_BVH.MeshBVH,
  FullScreenQuad
};

const root = typeof window !== "undefined" ? window : globalThis;
root.THREE = THREE;
root.THREE_PT = THREE_PT;
if (typeof globalThis !== "undefined") {
  globalThis.THREE = THREE;
  globalThis.THREE_PT = THREE_PT;
}
EOF

  ESBUILD_BIN="$(command -v esbuild || true)"
  if [ -z "$ESBUILD_BIN" ] && [ -x "/home/tim/projects/timweidinger.com/node_modules/.bin/esbuild" ]; then
    ESBUILD_BIN="/home/tim/projects/timweidinger.com/node_modules/.bin/esbuild"
  fi
  if [ -z "$ESBUILD_BIN" ]; then
    (cd "$PKG_DIR" && npm install --no-audit --no-fund esbuild)
    ESBUILD_BIN="$PKG_DIR/node_modules/.bin/esbuild"
  fi

  "$ESBUILD_BIN" "$PKG_DIR/entry.mjs" \
    --bundle \
    --format=iife \
    --minify \
    --target=es2020 \
    '--banner:js=var __epiphanyBundleUrl=(typeof document!=="undefined"&&document.currentScript&&document.currentScript.src)||(typeof location!=="undefined"&&location.href)||"http://localhost/vendor/three-bundle.js";' \
    '--define:import.meta.url=__epiphanyBundleUrl' \
    --outfile="$CACHE_DIR/three-bundle.js"

  cp "$PKG_DIR/node_modules/three/examples/jsm/libs/draco/gltf/draco_wasm_wrapper.js" "$CACHE_DIR/draco_wasm_wrapper.js"
  cp "$PKG_DIR/node_modules/three/examples/jsm/libs/draco/gltf/draco_decoder.wasm" "$CACHE_DIR/draco_decoder.wasm"
fi

cp "$CACHE_DIR/three-bundle.js" "dist/vendor/three-bundle.js"
cp "$CACHE_DIR/draco_wasm_wrapper.js" "dist/vendor/draco/draco_wasm_wrapper.js"
cp "$CACHE_DIR/draco_decoder.wasm" "dist/vendor/draco/draco_decoder.wasm"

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
[ -f act1_story.js ] && cp act1_story.js dist/act1_story.js
[ -f act1_discovery.js ] && cp act1_discovery.js dist/act1_discovery.js
[ -f act1_stage2.js ] && cp act1_stage2.js dist/act1_stage2.js
[ -f act1_prologue.js ] && cp act1_prologue.js dist/act1_prologue.js
[ -f act1_wayfind.js ] && cp act1_wayfind.js dist/act1_wayfind.js
[ -f world_state.js ] && cp world_state.js dist/world_state.js
[ -f fp_controls.js ] && cp fp_controls.js dist/fp_controls.js
[ -f fp_hands.js ] && cp fp_hands.js dist/fp_hands.js
[ -f globe_map_3d.js ] && cp globe_map_3d.js dist/globe_map_3d.js
[ -f oem_ui.js ] && cp oem_ui.js dist/oem_ui.js
[ -f assembly_verbs.js ] && cp assembly_verbs.js dist/assembly_verbs.js
[ -f plant_3d.js ] && cp plant_3d.js dist/plant_3d.js
if [ -f epiphany_aa.js ]; then
  AA_ESBUILD="$(command -v esbuild || true)"
  [ -z "$AA_ESBUILD" ] && [ -x "/home/tim/projects/timweidinger.com/node_modules/.bin/esbuild" ] && AA_ESBUILD="/home/tim/projects/timweidinger.com/node_modules/.bin/esbuild"
  [ -z "$AA_ESBUILD" ] && [ -x "$CACHE_DIR/pkg/node_modules/.bin/esbuild" ] && AA_ESBUILD="$CACHE_DIR/pkg/node_modules/.bin/esbuild"
  if [ -n "$AA_ESBUILD" ]; then
    "$AA_ESBUILD" epiphany_aa.js --minify --target=es2020 --outfile=dist/epiphany_aa.js
  else
    python3 -c '
import re, pathlib
src = pathlib.Path("epiphany_aa.js").read_text(encoding="utf-8")
lines = []
for ln in src.splitlines():
    s = ln.strip()
    if not s or s.startswith("//"):
        continue
    lines.append(s)
out = "
".join(lines)
out = re.sub(r"/\*[\s\S]*?\*/", "", out)
pathlib.Path("dist/epiphany_aa.js").write_text(out, encoding="utf-8")
'
  fi
fi
[ -f epiphany_lookdev.js ] && cp epiphany_lookdev.js dist/epiphany_lookdev.js
[ -f epiphany_perf.js ] && cp epiphany_perf.js dist/epiphany_perf.js
[ -f garage_lighting.js ] && cp garage_lighting.js dist/garage_lighting.js
[ -f act1_materials.js ] && cp act1_materials.js dist/act1_materials.js
[ -f car_steam.js ] && cp car_steam.js dist/car_steam.js
[ -f valve_finish.js ] && cp valve_finish.js dist/valve_finish.js
if [ -f pbr_textures_shaders.js ]; then
  PBR_ESBUILD="$(command -v esbuild || true)"
  [ -z "$PBR_ESBUILD" ] && [ -x "/home/tim/projects/timweidinger.com/node_modules/.bin/esbuild" ] && PBR_ESBUILD="/home/tim/projects/timweidinger.com/node_modules/.bin/esbuild"
  [ -z "$PBR_ESBUILD" ] && [ -x "$CACHE_DIR/pkg/node_modules/.bin/esbuild" ] && PBR_ESBUILD="$CACHE_DIR/pkg/node_modules/.bin/esbuild"
  # dist/epiphany_lookdev.js = human shaders + PBR textures and shaders + lookdev, in load order.
  : > dist/.pbr_min.js
  for PBR_SRC in epiphany_human_shaders.js pbr_textures_shaders.js; do
    [ -f "$PBR_SRC" ] || continue
    if [ -n "$PBR_ESBUILD" ]; then
      "$PBR_ESBUILD" "$PBR_SRC" --minify --target=es2020 >> dist/.pbr_min.js
    else
      # Zero-dependency fallback for runners without esbuild: drop blank lines, indentation and // comment lines.
      PBR_SRC="$PBR_SRC" python3 -c '
import os, pathlib
src = pathlib.Path(os.environ["PBR_SRC"]).read_text(encoding="utf-8")
keep = [ln.strip() for ln in src.splitlines()]
print("\n".join(ln for ln in keep if ln and not ln.startswith("//")))
' >> dist/.pbr_min.js
    fi
    printf "\n" >> dist/.pbr_min.js
  done
  cat dist/.pbr_min.js epiphany_lookdev.js > dist/epiphany_lookdev.js
  rm -f dist/.pbr_min.js
fi
[ -f factory_3d.js ] && cp factory_3d.js dist/factory_3d.js
[ -f depot_lot_3d.js ] && cp depot_lot_3d.js dist/depot_lot_3d.js
[ -f pitch_room_3d.js ] && cp pitch_room_3d.js dist/pitch_room_3d.js
[ -f audio_spatial.js ] && cp audio_spatial.js dist/audio_spatial.js
[ -f epiphany_hud.js ] && cp epiphany_hud.js dist/epiphany_hud.js
[ -f garage_world.js ] && cp garage_world.js dist/garage_world.js
[ -f prologue_standins.js ] && cp prologue_standins.js dist/prologue_standins.js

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
garage_collision = json.load(open("dist/assets/garage_collision.json", encoding="utf-8")) if os.path.exists("dist/assets/garage_collision.json") else None
manifest = {
    "glbs": glbs,
    # Sizes for the loading screen byte bar when a server sends no Content-Length
    "glbBytes": {g: os.path.getsize(os.path.join("dist", g)) for g in glbs},
    # Model, contract and sky files a space loader may fetch ahead, with their sizes; a file not listed is not shipped
    "assetBytes": {a: os.path.getsize(os.path.join("dist", a)) for a in sorted(os.path.relpath(p, "dist").replace("\\", "/") for p in glob.glob("dist/assets/**/*.*", recursive=True) if p.endswith((".glb", ".json", ".hdr")))},
    "audio": audio,
    "concept": concept,
    "thermolockSpec": thermolock_spec,
    "garageManifest": garage_manifest,
    "garageCollision": garage_collision,
}

out = (
    src.replace("/*SIM*/", sim)
       .replace("/*ACT2_HUSTLE*/", act2_hustle)
       .replace("/*ACT2_UI*/", act2_ui)
       .replace("/*ASSET_MANIFEST*/", json.dumps(manifest, separators=(",", ":")))
       .replace("/*BUILD*/", os.environ["TAG"])
)
if os.path.exists("epiphany_perf.js") and "epiphany_perf.js" not in out:
    out = out.replace(
        "<script src=\"org_hiring.js\"></script>",
        "<script src=\"epiphany_perf.js\"></script>\n<script src=\"org_hiring.js\"></script>",
        1
    )
open("dist/index.html", "w", encoding="utf-8").write(out)
'

# Enforce zero em dashes and American English spelling
if grep -rl "—" dist/index.html sim.js act2_hustle.js act2_ui.js org_hiring.js plants_network.js factory_sim.js oem_supply.js story_beats.js save_state.js world_state.js act1_story.js act1_discovery.js act1_stage2.js act1_prologue.js act1_wayfind.js fp_controls.js tools/build_collision.mjs globe_map_3d.js oem_ui.js epiphany_aa.js pbr_textures_shaders.js epiphany_human_shaders.js epiphany_lookdev.js epiphany_perf.js factory_3d.js depot_lot_3d.js pitch_room_3d.js audio_spatial.js assembly_verbs.js epiphany_hud.js garage_world.js plant_3d.js tools/blender/plant_lot.py tools/blender/plant_entrance.py tools/blender/plant_floor.py tools/blender/plant_floor_kit.py tools/blender/plant_road.py tools/blender/plant_cars.py tools/blender/plant_common.py prologue_standins.js tools/blender/gw_common.py tools/blender/garage_shell.py tools/blender/garage_car.py tools/blender/car_frame.py tools/blender/car_body.py tools/blender/car_engine.py tools/blender/car_interior.py tools/blender/car_paint.py tools/blender/check_hood_clearance.py tools/blender/crew_workers.py tools/blender/factory_machines.py tools/art/generate_earth_textures.py tools/art/prepare_factory_plates.py game.html README.md wrangler.jsonc tests/ 2>/dev/null; then
  echo "EM DASH FOUND" >&2
  exit 1
fi

BRIT='colour|centre|\bgrey\b|defence|behaviour|favour|armour|travelled|cancelled|organis(e|ing|ation)|realis(e|ing)|analys(e|ing)\b|licence|neighbour|honour'
if grep -rniIE "$BRIT" sim.js act2_hustle.js act2_ui.js org_hiring.js plants_network.js factory_sim.js oem_supply.js story_beats.js save_state.js world_state.js act1_story.js act1_discovery.js act1_stage2.js act1_prologue.js act1_wayfind.js fp_controls.js tools/build_collision.mjs globe_map_3d.js oem_ui.js epiphany_aa.js pbr_textures_shaders.js epiphany_human_shaders.js epiphany_lookdev.js epiphany_perf.js factory_3d.js depot_lot_3d.js pitch_room_3d.js audio_spatial.js assembly_verbs.js epiphany_hud.js garage_world.js plant_3d.js tools/blender/plant_lot.py tools/blender/plant_entrance.py tools/blender/plant_floor.py tools/blender/plant_floor_kit.py tools/blender/plant_road.py tools/blender/plant_cars.py tools/blender/plant_common.py prologue_standins.js tools/blender/gw_common.py tools/blender/garage_shell.py tools/blender/garage_car.py tools/blender/car_frame.py tools/blender/car_body.py tools/blender/car_engine.py tools/blender/car_interior.py tools/blender/car_paint.py tools/blender/check_hood_clearance.py tools/blender/crew_workers.py tools/blender/factory_machines.py tools/art/generate_earth_textures.py tools/art/prepare_factory_plates.py game.html README.md wrangler.jsonc tests/ 2>/dev/null; then
  echo "BRITISH SPELLING FOUND" >&2
  exit 1
fi

echo "built dist/ ($(du -sh dist | cut -f1))"
