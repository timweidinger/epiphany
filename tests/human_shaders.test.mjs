import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");
const require = createRequire(import.meta.url);
const HUMAN = require("../epiphany_human_shaders.js");
const PBR = require("../pbr_textures_shaders.js");

function makeMockThree(counter) {
  class DataTexture {
    constructor(data, w, h) {
      this.image = { data, width: w, height: h };
      this.isTexture = true;
      this.repeat = { x: 1, y: 1, set(x, y) { this.x = x; this.y = y; } };
      this._disposed = false;
      counter.created++;
    }
    updateMatrix() {}
    dispose() {
      if (!this._disposed) {
        this._disposed = true;
        counter.disposed++;
      }
    }
  }
  class Vector2 {
    constructor(x, y) { this.x = x; this.y = y; }
    set(x, y) { this.x = x; this.y = y; }
  }
  return {
    DataTexture,
    Vector2,
    RGBAFormat: 1023,
    RepeatWrapping: 1000,
    ClampToEdgeWrapping: 1001,
    LinearMipmapLinearFilter: 1008,
    LinearFilter: 1006,
    SRGBColorSpace: "srgb",
    NoColorSpace: ""
  };
}

function makeMat(name, extra) {
  return Object.assign({
    uuid: name,
    isMeshPhysicalMaterial: true,
    name: name,
    roughness: 0.5,
    metalness: 0.0,
    color: { r: 0.8, g: 0.6, b: 0.5 },
    map: { isTexture: true },
    normalMap: { isTexture: true },
    roughnessMap: { isTexture: true },
    userData: {}
  }, extra || {});
}

// Minimal stand-in for the MeshPhysicalMaterial shader source: only the chunk includes matter.
function makeShaderSource() {
  return {
    uniforms: {},
    vertexShader: "#include <common>\nvoid main(){\n#include <begin_vertex>\n#include <project_vertex>\n}",
    fragmentShader: [
      "#include <common>",
      "#include <lights_physical_pars_fragment>",
      "void main(){",
      "#include <map_fragment>",
      "#include <alphatest_fragment>",
      "#include <roughnessmap_fragment>",
      "#include <normal_fragment_maps>",
      "#include <clearcoat_normal_fragment_maps>",
      "#include <lights_physical_fragment>",
      "#include <lights_fragment_begin>",
      "#include <lights_fragment_end>",
      "}"
    ].join("\n")
  };
}

test("Skin lookup texture is 256x256, matches Lambert on flat skin and bleeds red past the terminator on curved skin", () => {
  assert.equal(HUMAN.LUT_SIZE, 256);
  const n = HUMAN.LUT_SIZE;
  const px = HUMAN.buildSkinLutPixels();
  assert.equal(px.length, n * n * 4);

  // The texture stores sqrt(value); decode the way the shader does.
  const at = (x, y, c) => Math.pow(px[(y * n + x) * 4 + c] / 255, 2);
  const xFor = (ndl) => Math.round(((ndl + 1) / 2) * n - 0.5);

  // Flat skin (row 0): plain clamped cosine in every channel, so skin tone is unchanged where curvature is low.
  for (const ndl of [-0.6, 0.25, 0.5, 0.9]) {
    for (let c = 0; c < 3; c++) {
      assert.ok(Math.abs(at(xFor(ndl), 0, c) - Math.max(0, ndl)) < 0.02, `flat row must equal Lambert at N.L=${ndl}`);
    }
  }

  // Tightly curved skin (last row): light wraps into shadow, red farthest, then green, then blue.
  const yCurved = n - 1;
  const r0 = at(xFor(0), yCurved, 0);
  const g0 = at(xFor(0), yCurved, 1);
  const b0 = at(xFor(0), yCurved, 2);
  assert.ok(r0 > 0.08, `red must wrap past the terminator on curved skin (got ${r0})`);
  assert.ok(r0 > g0 && g0 > b0, "scatter distance must order red > green > blue");
  assert.ok(at(xFor(-0.5), yCurved, 0) > at(xFor(-0.5), 0, 0), "curved skin must stay lit deeper into shadow than flat skin");

  // Scattering redistributes light; it must not brighten the fully lit side.
  assert.ok(at(n - 1, yCurved, 0) <= 1.0 && at(n - 1, yCurved, 0) < at(n - 1, 0, 0));

  // Every row is monotonic in N.L, so there are no bands across the terminator.
  for (const y of [0, 90, 180, yCurved]) {
    for (let x = 1; x < n; x++) {
      assert.ok(px[(y * n + x) * 4] >= px[(y * n + x - 1) * 4], `row ${y} must be monotonic at x=${x}`);
    }
  }
});

test("Human materials classify by name: every crew skin, hair and eye material, and nothing else", () => {
  const kind = (name, extra) => HUMAN.classifyHumanMaterial(makeMat(name, extra));

  for (const name of ["mat_skin_exec_f", "mat_skin_veteran", "mat_skin_hispanic", "mat_skin_east_asian", "mat_face_mechanic", "mat_face_exec_m2"]) {
    assert.equal(kind(name), "skin", name);
  }
  const hairNames = [
    "mat_hair_shell_chestnut", "mat_hair_strand_saltpepper", "mat_hair_card_dark", "mat_lashline_dark",
    "mat_hair_card_groom", "mat_hair_card_dark_ponytail01", "mat_hair_card_brow_auburn_005", "mat_hair_card_lash_01",
    "mat_eyelash_brow_dark_010", "mat_eyelash_cards_02", "mat_beard_stubble"
  ];
  for (const name of hairNames) {
    assert.equal(kind(name), "hair", name);
  }
  // "brown" must not be mistaken for an eyebrow exclusion.
  for (const name of ["mat_eye_brown", "mat_eye_espresso", "mat_eye_hazel", "mat_eye_blue", "mat_eye_green"]) {
    assert.equal(kind(name), "eye", name);
  }

  for (const name of ["mat_eye_cornea", "mat_glove_nitrile", "mat_glove_leather", "mat_leather_tan", "mat_glasses_frame", "mat_chair_leather", "mat_suit_navy", "eyelet_brass", ""]) {
    assert.equal(kind(name), null, name);
  }
  assert.equal(kind("mat_eye_glass", { transmission: 0.9 }), null, "transmissive materials are never patched");
  assert.equal(HUMAN.classifyHumanMaterial({ name: "mat_skin_basic", isMeshBasicMaterial: true }), null);
});

test("Each human shader patches the physical shader once and leaves an incomplete shader untouched", () => {
  const expectations = {
    skin: ["uniform sampler2D uHumanSkinLut", "#define RE_Direct RE_Direct_HumanSkin", "huThin", "huSp2"],
    hair: ["#define RE_Direct RE_Direct_HumanHair", "huKK(huT1", "huKK(huT2", "huRim", "diffuseColor.a*=smoothstep", "normal*=faceDirection", "uHumanStrandAxis"],
    eye: ["uniform vec3 uHumanIris", "uniform vec3 uHumanIris2", "uHumanIrisColor", "huPar", "huCatch", "HU_LID_SHADOW", "HU_PUPIL", "clearcoatNormal=huNg"]
  };
  for (const kind of Object.keys(expectations)) {
    const shader = makeShaderSource();
    assert.equal(HUMAN.patchHumanShader(shader, kind, { uTest: { value: 1 } }), true, kind);
    for (const needle of expectations[kind]) {
      assert.ok(shader.fragmentShader.includes(needle), `${kind} shader must contain ${needle}`);
    }
    assert.ok(shader.vertexShader.includes("vHuObj=position;"));
    assert.equal(shader.uniforms.uTest.value, 1);
    assert.ok(!shader.fragmentShader.includes("\u2014"));

    const once = shader.fragmentShader;
    assert.equal(HUMAN.patchHumanShader(shader, kind), false, "a second patch must be a no-op");
    assert.equal(shader.fragmentShader, once);
  }

  // The hair shader replaces the hard alpha cutout; the eye shader replaces the plain texture lookup.
  const hair = makeShaderSource();
  HUMAN.patchHumanShader(hair, "hair");
  assert.ok(!hair.fragmentShader.includes("#include <alphatest_fragment>"));
  const eye = makeShaderSource();
  HUMAN.patchHumanShader(eye, "eye");
  assert.ok(!eye.fragmentShader.includes("#include <map_fragment>"));

  // Groom mode is a compile-time variant: it reads uv1 and the strand ID texture and keeps the mesh normals.
  const generic = makeShaderSource();
  HUMAN.patchHumanShader(generic, "hair");
  assert.ok(!generic.fragmentShader.includes("#define HU_GROOM"));
  const groom = makeShaderSource();
  HUMAN.patchHumanShader(groom, "hair", null, "#define HU_GROOM\n");
  assert.ok(groom.vertexShader.startsWith("#include <common>\n#define HU_GROOM"));
  assert.ok(groom.fragmentShader.includes("#include <common>\n#define HU_GROOM"));
  for (const needle of ["vHuUv1=uv1;", "attribute vec2 uv1;"]) assert.ok(groom.vertexShader.includes(needle), needle);
  for (const needle of ["texture2D(roughnessMap,vRoughnessMapUv).r", "HU_ROOT_DARK", "vHuUv1.x", "vHuUv1.y"]) {
    assert.ok(groom.fragmentShader.includes(needle), needle);
  }

  const basic = { uniforms: {}, vertexShader: "#include <common>\n#include <begin_vertex>", fragmentShader: "#include <common>\nvoid main(){}" };
  assert.equal(HUMAN.patchHumanShader(basic, "skin"), false, "non-physical shaders are left alone");
  assert.equal(basic.fragmentShader, "#include <common>\nvoid main(){}");
});

test("PBR rig routes skin, hair and eyes to human shaders, shares one lookup texture and releases it on dispose", () => {
  const counter = { created: 0, disposed: 0 };
  const THREE = makeMockThree(counter);
  const rig = PBR.createScenePbrRig({ THREE, texSize: 32, preset: "boardroom" });

  const skin = makeMat("mat_face_exec_f");
  const skin2 = makeMat("mat_skin_exec_f", { normalMap: null, roughnessMap: null });
  const hairShell = makeMat("mat_hair_shell_chestnut", { transparent: false, alphaToCoverage: false, normalMap: null, roughnessMap: null });
  const hairBlend = makeMat("mat_hair_card_chestnut", { transparent: true, alphaToCoverage: false });
  const eye = makeMat("mat_eye_brown", { userData: { humanEye: { irisRadius: 0.18 } } });
  const fabric = makeMat("mat_hoodie_cotton", { map: null });

  rig.enrichRoot({
    children: [skin, skin2, hairShell, hairBlend, eye, fabric].map((m) => ({ isMesh: true, name: m.name, material: m, children: [] }))
  });

  assert.equal(skin.userData.__epiphanyHumanKind, "skin");
  assert.equal(skin.userData.__epiphanyPbrShaderMode, undefined, "skin must not also receive the older wrap shader");
  assert.equal(hairShell.userData.__epiphanyHumanKind, "hair");
  assert.equal(hairShell.normalMap, null, "hair takes no procedural class maps");
  assert.equal(hairShell.alphaToCoverage, true, "opaque hair gets a coverage-feathered edge");
  assert.equal(hairBlend.alphaToCoverage, false, "blended hair keeps its blend mode");
  assert.equal(eye.userData.__epiphanyHumanKind, "eye");
  assert.deepEqual(HUMAN.getHumanUniforms(eye).uHumanIris.value, [0.5, 0.5, 0.18], "iris layout is overridable per material");
  assert.deepEqual(HUMAN.getHumanUniforms(eye).uHumanIris2.value, [0.5, 0.5, 0.18], "a single-eye texture uses the same iris twice");
  assert.equal(HUMAN.getHumanUniforms(eye).uHumanIrisColor.value[3], 1, "eye color comes from the material name");
  assert.equal(skin2.normalMap, null, "skin takes no tiled class normal map");
  assert.equal(skin2.roughnessMap, null, "skin takes no tiled class roughness map");
  assert.equal(HUMAN.getHumanUniforms(hairShell).uHumanStrandAxis.value, 0, "strands default to UV v when the texture cannot be read");
  assert.equal(fabric.userData.__epiphanyPbrShaderMode, "fabric_velvet", "non-human materials keep their PBR class shader");

  // onBeforeCompile wires the uniforms into the compiled shader.
  const compiled = makeShaderSource();
  skin.onBeforeCompile(compiled, null);
  const lut = HUMAN.getHumanUniforms(skin).uHumanSkinLut;
  assert.equal(compiled.uniforms.uHumanSkinLut, lut);
  assert.ok(lut.value && lut.value.image.width === 256 && lut.value.image.height === 256);
  assert.equal(HUMAN.getHumanUniforms(skin2).uHumanSkinLut.value, lut.value, "one lookup texture per rig");
  assert.ok(String(skin.customProgramCacheKey()).includes("epiphany_human_r16_skin"));

  const status = rig.getStatus();
  assert.deepEqual([status.human.skin, status.human.hair, status.human.eye], [2, 2, 1]);
  assert.equal(status.humanShaders, 5);

  // Characters share GLB materials across scenes: a second rig rebinds its own texture without patching twice.
  const rig2 = PBR.createScenePbrRig({ THREE, texSize: 32, preset: "depot_lot" });
  const hook = skin.onBeforeCompile;
  rig2.enrichRoot({ children: [{ isMesh: true, name: "face", material: skin, children: [] }] });
  assert.equal(skin.onBeforeCompile, hook);
  const lut2 = lut.value;
  assert.notEqual(lut2, HUMAN.getHumanUniforms(skin2).uHumanSkinLut.value);

  rig.dispose();
  assert.equal(lut.value, lut2, "disposing the first rig must not unbind the second rig's texture");
  assert.equal(HUMAN.getHumanUniforms(skin2).uHumanSkinLut.value, null);
  rig2.dispose();
  assert.equal(lut.value, null);
  assert.equal(counter.disposed, counter.created, `every created texture (${counter.created}) must be disposed (got ${counter.disposed})`);
});

test("Groom hair cards are detected from the mesh and compile as their own shader variant", () => {
  const counter = { created: 0, disposed: 0 };
  const rig = HUMAN.createHumanShaderRig({ THREE: makeMockThree(counter) });
  const groomMat = makeMat("mat_hair_card_groom", { transparent: false });
  const plainMat = makeMat("mat_hair_card_dark_ponytail01", { transparent: false });
  const groomMesh = { geometry: { attributes: { uv: {}, uv1: {}, color: {} } } };
  const plainMesh = { geometry: { attributes: { uv: {} } } };

  assert.equal(rig.apply(groomMat, null, groomMesh), true);
  assert.equal(rig.apply(plainMat, null, plainMesh), true);
  assert.equal(groomMat.userData.__epiphanyHumanGroom, true);
  assert.equal(plainMat.userData.__epiphanyHumanGroom, undefined);
  assert.notEqual(groomMat.customProgramCacheKey(), plainMat.customProgramCacheKey(), "variants must not share a compiled program");

  const a = makeShaderSource();
  groomMat.onBeforeCompile(a, null);
  assert.ok(a.fragmentShader.includes("#define HU_GROOM"));
  const b = makeShaderSource();
  plainMat.onBeforeCompile(b, null);
  assert.ok(!b.fragmentShader.includes("#define HU_GROOM"));
  rig.dispose();
});

test("Eye and hair textures are measured: iris positions for one or two eyes, and the strand axis", () => {
  const N = 128;
  const paint = (eyes) => {
    const px = new Uint8Array(N * N * 4);
    for (let y = 0; y < N; y++) {
      for (let x = 0; x < N; x++) {
        let c = [205, 198, 186]; // sclera
        for (const [cx, cy, r] of eyes) {
          const d = Math.hypot(x + 0.5 - cx * N, y + 0.5 - cy * N) / (r * N);
          if (d < 0.32) c = [3, 3, 3];
          else if (d < 1.0) c = [96, 52, 24];
        }
        px.set([c[0], c[1], c[2], 255], (y * N + x) * 4);
      }
    }
    return px;
  };

  const one = HUMAN.detectIrises(paint([[0.5, 0.5, 0.22]]), N, N);
  assert.equal(one.length, 1);
  assert.ok(Math.abs(one[0][0] - 0.5) < 0.02 && Math.abs(one[0][1] - 0.5) < 0.02 && Math.abs(one[0][2] - 0.22) < 0.03, JSON.stringify(one));

  const two = HUMAN.detectIrises(paint([[0.71, 0.29, 0.12], [0.29, 0.71, 0.12]]), N, N).sort((p, q) => p[0] - q[0]);
  assert.equal(two.length, 2);
  assert.ok(Math.abs(two[0][0] - 0.29) < 0.02 && Math.abs(two[0][1] - 0.71) < 0.02 && Math.abs(two[0][2] - 0.12) < 0.03, JSON.stringify(two));
  assert.ok(Math.abs(two[1][0] - 0.71) < 0.02 && Math.abs(two[1][1] - 0.29) < 0.02);

  assert.deepEqual(HUMAN.detectIrises(paint([]), N, N), [], "a texture with no pupil yields nothing, so the default layout applies");

  // Strands along v: brightness varies across u only. Rotated: along u. Isotropic noise: neither.
  const stripes = (alongV) => {
    const px = new Uint8Array(N * N * 4);
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      const v = 90 + 80 * (((alongV ? x : y) * 7919) % 13) / 13;
      px.set([v, v * 0.7, v * 0.4, 255], (y * N + x) * 4);
    }
    return px;
  };
  assert.equal(HUMAN.detectStrandAxis(stripes(true), N, N), 0);
  assert.equal(HUMAN.detectStrandAxis(stripes(false), N, N), 1);
  const noise = new Uint8Array(N * N * 4);
  for (let i = 0; i < N * N; i++) {
    const h = Math.sin((i % N) * 12.9898 + Math.floor(i / N) * 78.233) * 43758.5453;
    const v = Math.floor((h - Math.floor(h)) * 256);
    noise.set([v, v, v, 255], i * 4);
  }
  assert.equal(HUMAN.detectStrandAxis(noise, N, N), 2);
});

test("build.sh bundles the human shaders ahead of the PBR system within the size budgets", () => {
  const buildSh = fs.readFileSync(path.join(ROOT, "build.sh"), "utf8");
  assert.ok(buildSh.includes("for PBR_SRC in epiphany_human_shaders.js pbr_textures_shaders.js"));
  assert.ok(buildSh.includes("$CACHE_DIR/pkg/node_modules/.bin/esbuild"), "CI runners without global esbuild need the cached binary");
  assert.ok(buildSh.includes('PBR_SRC="$PBR_SRC" python3 -c'), "runners without any esbuild need the Python fallback");

  const bundle = fs.readFileSync(path.join(ROOT, "dist", "epiphany_lookdev.js"), "utf8");
  const iHuman = bundle.indexOf("EPIPHANY_HUMAN_SHADERS");
  const iPbr = bundle.indexOf("EPIPHANY_PBR_SHADERS");
  assert.ok(iHuman !== -1 && iPbr !== -1 && iHuman < iPbr, "human shaders must load before the PBR system that calls them");

  const srcBytes = fs.statSync(path.join(ROOT, "epiphany_human_shaders.js")).size;
  const lookdevBytes = fs.statSync(path.join(ROOT, "epiphany_lookdev.js")).size;
  const pbrBytes = fs.statSync(path.join(ROOT, "pbr_textures_shaders.js")).size;
  assert.ok(Buffer.byteLength(bundle) - lookdevBytes - pbrBytes <= 48 * 1024, "human shaders must add <= 48 KiB to dist/ even if nothing else is minified");
  assert.ok(srcBytes <= 64 * 1024);

  for (const rel of ["epiphany_human_shaders.js", "tests/human_shaders.test.mjs"]) {
    const src = fs.readFileSync(path.join(ROOT, rel), "utf8");
    assert.ok(!src.includes("\u2014"), `${rel} must contain zero em dashes`);
  }
});
