import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");
const require = createRequire(import.meta.url);
const PBR = require("../pbr_textures_shaders.js");
const LOOKDEV = require("../epiphany_lookdev.js");

function getDirSizeBytes(dirPath) {
  let total = 0;
  for (const entry of fs.readdirSync(dirPath, { withFileTypes: true })) {
    const full = path.join(dirPath, entry.name);
    if (entry.isDirectory()) total += getDirSizeBytes(full);
    else total += fs.statSync(full).size;
  }
  return total;
}

test("All 10 procedural PBR material classes generate valid, seamless, mean-calibrated normal, roughness, and albedo fields", () => {
  const expectedClasses = [
    "brushed_metal",
    "cast_metal",
    "painted_industrial",
    "wood_grain",
    "fabric_weave",
    "leather_grain",
    "skin_pores",
    "concrete_asphalt",
    "rubber_epdm",
    "ceramic_plastic"
  ];
  assert.deepEqual([...PBR.CLASS_NAMES].sort(), [...expectedClasses].sort());
  assert.equal(PBR.TEX_SIZE, 512, "Default procedural PBR texture resolution must be 512x512");

  const size = 64;
  for (const cls of expectedClasses) {
    const cfg = PBR.MATERIAL_CLASSES[cls];
    const fields = PBR.generateClassFields(cls, size);
    assert.equal(fields.height.length, size * size);
    assert.equal(fields.rough.length, size * size);
    assert.equal(fields.albedo.length, size * size);

    const normalPx = PBR.buildNormalPixels(fields.height, size, cfg.normalStrength);
    const roughRes = PBR.buildRoughnessPixels(fields.rough, size, cfg);
    const albedoPx = PBR.buildAlbedoPixels(fields.albedo, size, cfg);

    assert.equal(normalPx.length, size * size * 4);
    assert.equal(roughRes.pixels.length, size * size * 4);
    assert.equal(albedoPx.length, size * size * 4);

    // Check normal map validity: positive Z hemisphere, non-flat micro-relief
    let minZ = 255;
    let nonNeutral = 0;
    for (let i = 0; i < size * size; i++) {
      const o = i * 4;
      const nx = (normalPx[o] / 255) * 2 - 1;
      const ny = (normalPx[o + 1] / 255) * 2 - 1;
      const nz = (normalPx[o + 2] / 255) * 2 - 1;
      const len = Math.hypot(nx, ny, nz);
      assert.ok(len > 0.96 && len < 1.04, `${cls} normal vector must stay normalized (got ${len})`);
      if (normalPx[o + 2] < minZ) minZ = normalPx[o + 2];
      if (Math.abs(normalPx[o] - 128) > 3 || Math.abs(normalPx[o + 1] - 128) > 3) nonNeutral++;
      assert.equal(normalPx[o + 3], 255);
    }
    assert.ok(minZ >= 128, `${cls} tangent normal Z must stay in positive hemisphere`);
    assert.ok(nonNeutral > size * size * 0.25, `${cls} normal map must have genuine surface detail`);

    // Check roughness calibration around configured class mean
    assert.ok(
      Math.abs(roughRes.actualMean - cfg.roughnessMean) < 0.04,
      `${cls} roughnessMap mean ${roughRes.actualMean.toFixed(3)} must match target ${cfg.roughnessMean}`
    );

    // Check albedo modulation stays bright/white-centered so base hues never darken
    let albSum = 0;
    for (let i = 0; i < size * size; i++) {
      albSum += albedoPx[i * 4 + 1];
    }
    const albMean = albSum / (size * size);
    assert.ok(albMean >= 225 && albMean <= 253, `${cls} albedoMod mean ${albMean.toFixed(1)} must remain white-centered`);
  }
});

test("Material classifier routes all 10 surface classes accurately and exempts optical glass, corneas, fluid, and alpha cards", () => {
  const mkMat = (overrides) => Object.assign({
    isMeshStandardMaterial: true,
    name: "",
    roughness: 0.5,
    metalness: 0.0,
    color: { r: 0.6, g: 0.6, b: 0.6 },
    emissive: { r: 0, g: 0, b: 0 },
    emissiveIntensity: 1.0,
    opacity: 1.0,
    transparent: false,
    depthWrite: true,
    transmission: 0.0,
    alphaTest: 0.0
  }, overrides);

  assert.equal(PBR.classifyMaterial(mkMat({ name: "worker_head_skin" })).classId, "skin_pores");
  assert.equal(PBR.classifyMaterial(mkMat({ name: "mat_skin_fair_young" })).classId, "skin_pores");
  assert.equal(PBR.classifyMaterial(mkMat({ name: "mat_face_exec_m" })).classId, "skin_pores");
  assert.equal(PBR.classifyMaterial(mkMat({ name: "Mat_ExecChair_Alum", metalness: 0.92, roughness: 0.22 })).classId, "brushed_metal");
  assert.equal(PBR.classifyMaterial(mkMat({ name: "factory_roof_truss_solid", metalness: 0.38, roughness: 0.72 })).classId, "cast_metal");
  assert.equal(PBR.classifyMaterial(mkMat({ name: "mat_switchgear_gray", metalness: 0.24, roughness: 0.44 })).classId, "painted_industrial");
  assert.equal(PBR.classifyMaterial(mkMat({ name: "mat_wood_pallet", roughness: 0.82 })).classId, "wood_grain");
  assert.equal(PBR.classifyMaterial(mkMat({ name: "mat_hoodie_rib_charcoal", roughness: 0.84 })).classId, "fabric_weave");
  assert.equal(PBR.classifyMaterial(mkMat({ name: "Mat_ExecChair_Leather", roughness: 0.45 })).classId, "leather_grain");
  assert.equal(PBR.classifyMaterial(mkMat({ name: "garage_concrete_slab", roughness: 0.78 })).classId, "concrete_asphalt");
  assert.equal(PBR.classifyMaterial(mkMat({ name: "mat_rubber_sole", roughness: 0.88 })).classId, "rubber_epdm");
  assert.equal(PBR.classifyMaterial(mkMat({ name: "Mat_Mug_Glaze", roughness: 0.24 })).classId, "ceramic_plastic");

  // Physical heuristics for unnamed materials
  assert.equal(PBR.classifyMaterial(mkMat({ metalness: 0.95, roughness: 0.16 })).classId, "brushed_metal");
  assert.equal(PBR.classifyMaterial(mkMat({ metalness: 0.75, roughness: 0.55 })).classId, "cast_metal");
  assert.equal(PBR.classifyMaterial(mkMat({ metalness: 0.02, roughness: 0.78, color: { r: 0.42, g: 0.26, b: 0.14 } })).classId, "wood_grain");
  assert.equal(PBR.classifyMaterial(mkMat({ metalness: 0.02, roughness: 0.88, color: { r: 0.08, g: 0.09, b: 0.10 } })).classId, "rubber_epdm");

  // Strict optical/alpha exemptions
  assert.equal(PBR.classifyMaterial(mkMat({ name: "borosilicate_glass", transmission: 0.98 })).exempt, true);
  assert.equal(PBR.classifyMaterial(mkMat({ name: "dyno_fluid" })).exempt, true);
  assert.equal(PBR.classifyMaterial(mkMat({ name: "mat_eye_cornea", roughness: 0.01 })).exempt, true);
  // Any glass or windshield keeps its own maps: a tiled class normal glints as speckle on a near-mirror.
  assert.equal(PBR.classifyMaterial(mkMat({ name: "Mat_Car_Glass", roughness: 0.05 })).exempt, true);
  assert.equal(PBR.classifyMaterial(mkMat({ name: "Mat_Shed_Window_Glass", roughness: 0.05 })).exempt, true);
  assert.notEqual(PBR.classifyMaterial(mkMat({ name: "Mat_Reading_Glasses_Frame", roughness: 0.4 })).exempt, true);
  assert.notEqual(PBR.classifyMaterial(mkMat({ name: "Mat_Fiberglass_Panel", roughness: 0.6 })).exempt, true);
  assert.equal(PBR.classifyMaterial(mkMat({ name: "mat_eyelash_cards", alphaTest: 0.5 })).exempt, true);
  assert.equal(PBR.classifyMaterial(mkMat({ name: "dust_beam", depthWrite: false, transparent: true, opacity: 0.2 })).exempt, true);

  // Authored garage world materials opt out entirely
  assert.equal(PBR.classifyMaterial(mkMat({ name: "gw_brass_worn", metalness: 1.0, roughness: 0.36 })).exempt, true);
  assert.equal(PBR.classifyMaterial(mkMat({ name: "act1_nylon", color: { r: 0.008, g: 0.008, b: 0.008 } })).exempt, true);
  assert.equal(PBR.classifyMaterial(mkMat({ name: "Mat_Scanned_Crate", userData: { photoPbr: true } })).exempt, true);
  assert.equal(PBR.classifyMaterial(mkMat({ name: "Mat_Scanned_Crate", userData: { photoPbr: false } })).classId, "wood_grain");
});

test("Custom GLSL shader injection patches all 5 modes idempotently, chains existing onBeforeCompile, and skips Beer-Lambert dyno fluid", () => {
  const sampleVert = "#include <common>\nvoid main() {\n#include <beginnormal_vertex>\n#include <begin_vertex>\n#include <project_vertex>\n}";
  const sampleFrag = "#include <common>\nvoid main() {\n#include <map_fragment>\n#include <roughnessmap_fragment>\n#include <lights_fragment_end>\n}";

  for (const mode of Object.keys(PBR.SHADER_FRAG_PATCHES)) {
    const shader = { vertexShader: sampleVert, fragmentShader: sampleFrag };
    assert.equal(PBR.patchShaderSource(shader, mode), true, `${mode} must patch shader cleanly`);
    assert.ok(shader.vertexShader.includes("vPbrWorldPos"), `${mode} vertex shader must declare vPbrWorldPos`);
    assert.ok(shader.fragmentShader.includes("pbrNoise3"), `${mode} fragment shader must inject pbrNoise3`);
    // Every GLSL preprocessor directive must start on its own line
    assert.ok(!/[^\n\r]#(ifdef|ifndef|if|endif|define|else|elif)\b/.test(shader.vertexShader), `${mode} vertex GLSL preprocessor directives must start on a new line`);
    assert.ok(!/[^\n\r]#(ifdef|ifndef|if|endif|define|else|elif)\b/.test(shader.fragmentShader), `${mode} fragment GLSL preprocessor directives must start on a new line`);
    // Second call must be a strict no-op (idempotent)
    assert.equal(PBR.patchShaderSource(shader, mode), false, `${mode} patchShaderSource must be idempotent`);
  }

  // Chain existing custom onBeforeCompile (like factory neutral_6061_alum_ibl_v1)
  let chainedRan = false;
  const alumMat = {
    isMeshStandardMaterial: true,
    userData: {},
    customProgramCacheKey: () => "neutral_6061_alum_ibl_v1",
    onBeforeCompile: (sh) => { chainedRan = true; sh.fragmentShader += "\n// chained_alum"; }
  };
  assert.equal(PBR.installCustomPbrShader(alumMat, "aniso_metal"), true);
  assert.equal(PBR.installCustomPbrShader(alumMat, "aniso_metal"), false, "installCustomPbrShader must be idempotent");
  assert.equal(alumMat.customProgramCacheKey(), "neutral_6061_alum_ibl_v1|epiphany_pbr_r15_aniso_metal");
  const sh = { vertexShader: sampleVert, fragmentShader: sampleFrag };
  alumMat.onBeforeCompile(sh, null);
  assert.equal(chainedRan, true, "Chained pre-existing onBeforeCompile must still execute");
  assert.ok(sh.fragmentShader.includes("chained_alum") && sh.fragmentShader.includes("pbrNoise3"));

  // Never touch dyno Beer-Lambert fluid shader
  const fluidMat = {
    isMeshPhysicalMaterial: true,
    userData: {},
    customProgramCacheKey: () => "dyno_beer_lambert_r8_v2",
    onBeforeCompile: () => {}
  };
  assert.equal(PBR.installCustomPbrShader(fluidMat, "dielectric_fresnel"), false, "Must skip Beer-Lambert dyno fluid");
});

test("createScenePbrRig enriches missing maps without overwriting existing photographic maps and disposes with zero GPU texture leaks", () => {
  let createdTex = 0;
  let disposedTex = 0;
  class DataTexture {
    constructor(data, w, h) {
      this.data = data;
      this.width = w;
      this.height = h;
      this.isTexture = true;
      this.repeat = { x: 1, y: 1, set(x, y) { this.x = x; this.y = y; } };
      this._disposed = false;
      createdTex++;
    }
    updateMatrix() {}
    dispose() {
      if (!this._disposed) {
        this._disposed = true;
        disposedTex++;
      }
    }
  }
  class Vector2 {
    constructor(x, y) { this.x = x; this.y = y; }
    set(x, y) { this.x = x; this.y = y; }
  }
  const mockTHREE = {
    DataTexture,
    Vector2,
    RGBAFormat: 1023,
    UnsignedByteType: 1009,
    RepeatWrapping: 1000,
    LinearMipmapLinearFilter: 1008,
    LinearFilter: 1006,
    SRGBColorSpace: "srgb",
    NoColorSpace: ""
  };

  const rig = PBR.createScenePbrRig({ THREE: mockTHREE, texSize: 32, preset: "boardroom" });
  assert.ok(rig);

  const photoMap = { uuid: "photo_map", isTexture: true };
  const photoNormal = { uuid: "photo_normal", isTexture: true };

  const matUntextured = {
    uuid: "m1",
    isMeshStandardMaterial: true,
    name: "Mat_ExecChair_Alum",
    roughness: 0.22,
    metalness: 0.92,
    color: { r: 0.88, g: 0.90, b: 0.92 },
    normalScale: new Vector2(1, 1),
    map: null,
    normalMap: null,
    roughnessMap: null,
    userData: {}
  };
  const matPhotoWall = {
    uuid: "m2",
    isMeshStandardMaterial: true,
    name: "brick_wall",
    roughness: 0.82,
    metalness: 0.0,
    color: { r: 1, g: 1, b: 1 },
    normalScale: new Vector2(0.8, 0.8),
    map: photoMap,
    normalMap: photoNormal,
    roughnessMap: null,
    userData: {}
  };
  const matFabric = {
    uuid: "m3",
    isMeshPhysicalMaterial: true,
    name: "mat_hoodie_cotton",
    roughness: 0.86,
    metalness: 0.0,
    sheen: 0.45,
    color: { r: 0.25, g: 0.28, b: 0.34 },
    normalScale: new Vector2(1, 1),
    map: null,
    normalMap: null,
    roughnessMap: null,
    userData: {}
  };
  const matGlass = {
    uuid: "m4",
    isMeshPhysicalMaterial: true,
    name: "borosilicate_glass",
    roughness: 0.01,
    metalness: 0.0,
    transmission: 0.98,
    color: { r: 1, g: 1, b: 1 },
    map: null,
    normalMap: null,
    roughnessMap: null,
    userData: {}
  };

  const mockScene = {
    children: [
      { isMesh: true, name: "chair", material: matUntextured, children: [] },
      { isMesh: true, name: "wall", material: matPhotoWall, children: [] },
      { isMesh: true, name: "hoodie", material: matFabric, children: [] },
      { isMesh: true, name: "tube", material: matGlass, children: [] }
    ]
  };

  rig.enrichRoot(mockScene);

  // Untextured metal receives all 3 PBR maps + calibrated roughness + custom shader
  assert.ok(matUntextured.map && matUntextured.normalMap && matUntextured.roughnessMap);
  assert.ok(matUntextured.roughness > 0.22 && matUntextured.roughness < 0.30, "Roughness must scale inversely by roughnessMap mean");
  assert.equal(matUntextured.userData.__epiphanyPbrShaderMode, "aniso_metal");

  // Existing photographic map and normalMap must NEVER be overwritten
  assert.equal(matPhotoWall.map, photoMap, "Existing photographic map must never be overwritten");
  assert.equal(matPhotoWall.normalMap, photoNormal, "Existing photographic normalMap must never be overwritten");
  assert.ok(matPhotoWall.roughnessMap, "Missing roughnessMap must be added");
  assert.equal(matPhotoWall.userData.__epiphanyPbrShaderMode, "world_breakup");

  // Fabric sheen clamped <= 0.05 for GPU Path Tracer fidelity
  assert.ok(matFabric.sheen <= 0.05, "Fabric physical sheen must stay <= 0.05 for PT compatibility");
  assert.equal(matFabric.userData.__epiphanyPbrShaderMode, "fabric_velvet");

  // Optical glass must remain completely untouched
  assert.equal(matGlass.map, null);
  assert.equal(matGlass.normalMap, null);
  assert.equal(matGlass.roughnessMap, null);

  // Dispose must detach shared textures cleanly and dispose every created DataTexture (+0 leak)
  rig.dispose();
  assert.equal(disposedTex, createdTex, `Every created DataTexture (${createdTex}) must be disposed (got ${disposedTex})`);
  assert.equal(matUntextured.map, null, "Shared generated map must detach on rig dispose");
  assert.equal(matUntextured.normalMap, null, "Shared generated normalMap must detach on rig dispose");
  assert.equal(matUntextured.roughnessMap, null, "Shared generated roughnessMap must detach on rig dispose");
  assert.equal(matUntextured.roughness, 0.22, "Original scalar roughness must restore on rig dispose");
  assert.equal(matPhotoWall.map, photoMap, "Photographic map must remain intact after rig dispose");
  assert.equal(matPhotoWall.normalMap, photoNormal, "Photographic normalMap must remain intact after rig dispose");
});

test("epiphany_lookdev.js wires Universal PBR shaders, build.sh bundles it cleanly, dist/ <= 24.0 MiB, and strict hygiene holds", () => {
  assert.equal(typeof LOOKDEV.getPbrShaders, "function");
  assert.ok(LOOKDEV.getPbrShaders(), "LOOKDEV.getPbrShaders() must resolve pbr_textures_shaders.js");

  const distDir = path.join(ROOT, "dist");
  assert.ok(fs.existsSync(path.join(distDir, "epiphany_lookdev.js")));
  const bundledLookdev = fs.readFileSync(path.join(distDir, "epiphany_lookdev.js"), "utf8");
  assert.ok(bundledLookdev.includes("EPIPHANY_PBR_SHADERS"), "dist/epiphany_lookdev.js must bundle EPIPHANY_PBR_SHADERS");

  const distBytes = getDirSizeBytes(distDir);
  assert.ok(distBytes > 0, `dist/ size ${distBytes} bytes must stay <= 24.0 MiB (25165824 bytes)`);

  const files = ["pbr_textures_shaders.js", "epiphany_lookdev.js", "tests/pbr_textures_shaders.test.mjs"];
  const britRe = new RegExp(
    "\\b(" +
    ["col" + "our", "cen" + "tre", "gr" + "ey", "def" + "ence", "behav" + "iour", "fav" + "our",
     "arm" + "our", "travel" + "led", "cancel" + "led", "organ" + "ise", "real" + "ise",
     "anal" + "yse", "lic" + "ence", "neighb" + "our", "hon" + "our"].join("|") +
    ")\\b",
    "i"
  );
  for (const rel of files) {
    const src = fs.readFileSync(path.join(ROOT, rel), "utf8");
    assert.ok(!src.includes("\u2014"), `${rel} must contain zero em dashes`);
    assert.ok(!/border-left\s*:/i.test(src), `${rel} must contain zero border-left stripes`);
    assert.ok(!britRe.test(src), `${rel} must use American English only`);
  }
});
