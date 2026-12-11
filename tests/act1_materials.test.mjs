import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const A = require("../act1_materials.js");

class MeshPhysicalMaterial { constructor(p) { Object.assign(this, p); } }
const THREE = { MeshPhysicalMaterial, Color: class { constructor(h) { this.hex = h; } }, FrontSide: 0, CustomBlending: 5, OneFactor: 201, OneMinusSrcAlphaFactor: 205 };

test("coolant is a transmissive liquid the path tracer can render, and its glass never adds a second transmission layer", () => {
  const coolant = A.createCoolantMaterial(THREE, { name: "Mat_Dyno_Fluid", thickness: 0.05 });
  assert.equal(coolant.name, "Mat_Dyno_Fluid", "keeps the source name other code keys on");
  assert.equal(coolant.transmission, 1.0);
  assert.equal(coolant.thickness, 0.05);
  assert.equal(coolant.attenuationColor.hex, A.COOLANT.attenuationColor);
  assert.equal(coolant.onBeforeCompile, undefined, "standard properties only, so path tracing matches");

  const glass = A.createThinGlassMaterial(THREE, { name: "Mat_Borosilicate_Glass" });
  assert.ok(!glass.transmission, "three.js cannot show one transmissive object through another");
  assert.equal(glass.transparent, true);
  const shader = { fragmentShader: "#include <opaque_fragment>" };
  glass.onBeforeCompile(shader);
  assert.match(shader.fragmentShader, /gl_FragColor\.a=/);
});

test("UV dye materials share one flashlight state and default to an irregular dried-stain patch", () => {
  class Vector3 { constructor(x = 0, y = 0, z = 0) { Object.assign(this, { x, y, z }); } copy(v) { Object.assign(this, { x: v.x, y: v.y, z: v.z }); return this; } }
  class DataTexture { constructor(data) { this.image = { data }; } dispose() { this.disposed = true; } }
  class ShaderMaterial { constructor(p) { Object.assign(this, p); this.userData = {}; } }
  const T = { Vector3, DataTexture, ShaderMaterial, RGBAFormat: 0, UnsignedByteType: 0, LinearMipmapLinearFilter: 0, LinearFilter: 0, AdditiveBlending: 2, DoubleSide: 2 };
  const uv = A.createUvDye(T);
  const a = uv.material(), b = uv.material({ gain: 1.6 });
  uv.setLight({ on: 1, dark: 1, position: new Vector3(1, 2, 3), direction: new Vector3(0, -1, 0) });
  assert.equal(a.uniforms.uOn.value, 1);
  assert.equal(b.uniforms.uPos.value.y, 2, "every dye material sees the same flashlight");
  assert.equal(b.uniforms.uGain.value, 1.6);
  const alpha = a.uniforms.uMap.value.image.data.filter((_, i) => i % 4 === 3);
  assert.ok(alpha.some((v) => v > 200) && alpha.some((v) => v === 0), "the patch has a bright rim and a clean outside");
  uv.dispose();
  assert.equal(a.uniforms.uMap.value.disposed, true);
});

test("wet stain is glossy only where liquid still stands on top, and matte where it soaked in", () => {
  const m = A.createWetStainMaterial(THREE, { map: { name: "stain" } });
  assert.equal(m.name, "act1_stain");
  assert.ok(m.roughness > 0.7, "soaked cardboard stays matte");
  const shader = { fragmentShader: "#include <roughnessmap_fragment>\n#include <lights_physical_fragment>" };
  m.onBeforeCompile(shader);
  assert.match(shader.fragmentShader, /act1Pool = smoothstep\(0\.6, 0\.9, diffuseColor\.a\)/);
  assert.ok(shader.fragmentShader.indexOf("material.clearcoat *= act1Pool") > shader.fragmentShader.indexOf("#include <lights_physical_fragment>"), "the clear coat is gated after three sets it");
});

test("stage 2 solids are named for the story, return their textures for disposal, and stay physically plausible", () => {
  class DataTexture { constructor() { this.repeat = { set() {} }; } }
  class Vector2 { constructor(x, y) { Object.assign(this, { x, y }); } }
  const T = { ...THREE, DataTexture, Vector2, RGBAFormat: 0, UnsignedByteType: 0, RepeatWrapping: 0, LinearMipmapLinearFilter: 0, LinearFilter: 0, SRGBColorSpace: "srgb" };
  const molded = A.createNylonMaterial(T), cut = A.createNylonMaterial(T, { cut: true });
  assert.equal(molded.material.name, "act1_nylon");
  assert.equal(cut.material.name, "act1_nylon_cut");
  assert.ok(cut.material.roughness > molded.material.roughness, "a sawn face scatters more than the molded skin");
  const brass = A.createCrustedBrassMaterial(T), rust = A.createRustMaterial(T);
  assert.equal(brass.material.name, "act1_brass_crusted");
  assert.ok(brass.material.metalnessMap, "crust is non-metal over metal brass");
  assert.ok(rust.material.roughness >= 0.9);
  for (const r of [molded, cut, brass, rust]) assert.ok(r.textures.length > 0 && r.textures.every(Boolean));
});

test("tape handwriting is drawn as marker strokes for every character the story writes", () => {
  const strokes = [];
  const ctx = new Proxy({ measureText: () => ({ width: 10 }) }, {
    get: (t, k) => (k in t ? t[k] : k === "stroke" ? () => strokes.push(1) : () => {}),
    set: (t, k, v) => { t[k] = v; return true; }
  });
  globalThis.document = { createElement: () => ({ getContext: () => ctx }) };
  class CanvasTexture { constructor(c) { this.image = c; } }
  const T = { ...THREE, CanvasTexture, SRGBColorSpace: "srgb" };
  for (const text of ["82 C  8.0 mm", "ThermoLock-82"]) {
    strokes.length = 0;
    const r = A.createTapeMaterial(T, { text });
    assert.equal(r.material.name, "act1_tape");
    const visible = [...text].filter((c) => c !== " ").length;
    assert.ok(strokes.length >= visible, `${text}: every visible character drew at least one stroke`);
  }
  delete globalThis.document;
});

test("simmering water is clear water whose ripples scale with heat", () => {
  const w = A.createSimmerWater(THREE);
  assert.equal(w.material.name, "act1_water");
  assert.equal(w.material.ior, 1.333);
  const shader = { uniforms: {}, vertexShader: "#include <common>\n#include <begin_vertex>", fragmentShader: "#include <common>\n#include <normal_fragment_maps>" };
  w.material.onBeforeCompile(shader);
  w.update(3.5, 0.6);
  assert.equal(shader.uniforms.uTime.value, 3.5);
  assert.equal(shader.uniforms.uHeat.value, 0.6);
  assert.match(shader.fragmentShader, /normal = normalize\(normal - uHeat \*/);
});

test("the bore is scored only on its stated side, and the rag is matte cotton", () => {
  const made = [];
  class DataTexture { constructor(px, n) { this.px = px; this.n = n; this.repeat = { set() {} }; made.push(this); } }
  class Vector2 { constructor(x, y) { Object.assign(this, { x, y }); } }
  const T = { ...THREE, DataTexture, Vector2, RGBAFormat: 0, UnsignedByteType: 0, RepeatWrapping: 0, ClampToEdgeWrapping: 1, LinearMipmapLinearFilter: 0, LinearFilter: 0, SRGBColorSpace: "srgb", BackSide: 1 };
  const bore = A.createScoredBoreMaterial(T);
  assert.equal(bore.material.name, "act1_nylon_bore");
  assert.equal(bore.material.side, 1, "we look into the bore");
  const map = bore.material.map, n = map.n, row = Math.floor(n / 2);
  const lum = (x) => map.px[(row * n + x) * 4];
  let inside = 0, outside = 0;
  for (let x = 0; x < n; x++) { const u = x / n; if (u > 0.14 && u < 0.36) inside = Math.max(inside, lum(x)); else if (u < 0.1 || u > 0.4) outside = Math.max(outside, lum(x)); }
  assert.ok(inside > outside + 40, "scores are brighter than the untouched nylon");
  const rag = A.createShopRagMaterial(T);
  assert.equal(rag.material.name, "act1_rag");
  assert.ok(rag.material.roughness >= 0.9 && rag.material.metalness === 0);
});

test("tameDynoMetalMaterial raises roughness floor, caps envMapIntensity, and compresses direct specular spikes idempotently", () => {
  const mat = {
    name: "Mat_Brushed_Stainless_316",
    roughness: 0.22,
    envMapIntensity: 1.24,
    roughnessMap: {},
    userData: {}
  };
  A.tameDynoMetalMaterial(mat, { roughnessFloor: 0.46, maxEnvMapIntensity: 0.62, specularRolloff: 0.70 });
  assert.equal(mat.envMapIntensity, 0.62);
  assert.equal(mat.userData.dynoMetalTamed, true);
  assert.equal(typeof mat.onBeforeCompile, "function");
  const sh = { fragmentShader: "#include <lights_physical_fragment>\n#include <lights_fragment_end>" };
  mat.onBeforeCompile(sh);
  assert.match(sh.fragmentShader, /material\.roughness = max\(material\.roughness, 0\.460\);/);
  assert.match(sh.fragmentShader, /reflectedLight\.directSpecular = reflectedLight\.directSpecular \/ \(vec3\(1\.0\) \+ reflectedLight\.directSpecular \* 0\.700\);/);
  const fnFirst = mat.onBeforeCompile;
  A.tameDynoMetalMaterial(mat, { roughnessFloor: 0.9, maxEnvMapIntensity: 0.1 });
  assert.equal(mat.onBeforeCompile, fnFirst, "idempotent on repeated calls");
  assert.equal(mat.envMapIntensity, 0.62);
});

test("crusted brass models lathe-turned C26000 cartridge brass with mineral scale concentrated along crimp rings", () => {
  class DataTexture { constructor(px, n) { this.px = px; this.n = n; this.repeat = { set() {} }; } }
  class Vector2 { constructor(x, y) { Object.assign(this, { x, y }); } }
  const T = { ...THREE, DataTexture, Vector2, RGBAFormat: 0, UnsignedByteType: 0, RepeatWrapping: 0, LinearMipmapLinearFilter: 0, LinearFilter: 0, SRGBColorSpace: "srgb" };
  const brass = A.createCrustedBrassMaterial(T);
  const data = brass.material.metalnessMap;
  const map = brass.material.map;
  const n = data.n;
  const avgMetalAtRow = (y) => {
    let sum = 0;
    for (let x = 0; x < n; x++) sum += data.px[(y * n + x) * 4 + 2] / 255;
    return sum / n;
  };
  const bodyMetal = avgMetalAtRow(Math.floor(n * 0.22));
  const crimpMetal = avgMetalAtRow(Math.floor(n * 0.36));
  assert.ok(bodyMetal > 0.90, "clean turned brass body stays highly metallic (" + bodyMetal.toFixed(2) + ")");
  assert.ok(crimpMetal < bodyMetal - 0.15, "glycol mineral scale reduces metalness at crimp ring");
  // Verify warm C26000 golden brass albedo on clean body (R > G > B).
  const bodyIdx = (Math.floor(n * 0.28) * n + Math.floor(n * 0.5)) * 4;
  assert.ok(map.px[bodyIdx] > map.px[bodyIdx + 1] && map.px[bodyIdx + 1] > map.px[bodyIdx + 2] + 50, "C26000 brass body has warm golden-yellow tint");
});

test("createBubbleMaterial builds crisp bright-rim TIR and specular edge highlights while preserving act1_bubble name", () => {
  const b = A.createBubbleMaterial(THREE);
  assert.equal(b.name, "act1_bubble", "keeps act1_bubble name so garage_lighting preserves receiveShadow = true");
  assert.ok(!b.transparent, "bubbles stay opaque so three.js renders them into the transmission pass");
  assert.ok(b.roughness <= 0.06 && b.clearcoat === 1.0, "bubbles keep crisp glossy refraction surface");
  const sh = { fragmentShader: "#include <opaque_fragment>" };
  b.onBeforeCompile(sh);
  assert.match(sh.fragmentShader, /bTir=smoothstep/, "computes total internal reflection rim ring");
  assert.match(sh.fragmentShader, /bSpec=pow/, "adds overhead specular crescent highlight");
  assert.match(sh.fragmentShader, /bCore=mix/, "keeps inner bubble core darkened for high contrast against rim");
});

test("createThinGlassMaterial exposes uCondensation upper-band fogging controlled via setCondensation", () => {
  const glass = A.createThinGlassMaterial(THREE, { name: "Mat_Borosilicate_Glass" });
  assert.equal(glass.userData.uCondensation.value, 0, "defaults to 0 (clear glass below 72 C)");
  const sh = {
    uniforms: {},
    vertexShader: "#include <common>\n#include <begin_vertex>",
    fragmentShader: "#include <common>\n#include <opaque_fragment>"
  };
  glass.onBeforeCompile(sh);
  assert.equal(sh.uniforms.uCondensation, glass.userData.uCondensation, "shares live uniform with compiled shader");
  assert.match(sh.vertexShader, /vTgPos = position;/);
  assert.match(sh.fragmentShader, /uniform float uCondensation;/);
  assert.match(sh.fragmentShader, /smoothstep\(uCondBandStart,uCondBandEnd,vTgPos\.y\)/);
  assert.match(sh.fragmentShader, /gl_FragColor\.a=/);

  A.setCondensation(glass, 0.72);
  assert.equal(sh.uniforms.uCondensation.value, 0.72);
  assert.equal(glass.userData.condensation, 0.72);
  A.setCondensation(glass, 2.5);
  assert.equal(sh.uniforms.uCondensation.value, 1, "clamps condensation upper bound to 1");
  A.setCondensation(glass, -0.4);
  assert.equal(sh.uniforms.uCondensation.value, 0, "clamps condensation lower bound to 0");
});

test("createParaffinWaxMaterial creates warm-translucent copper-paraffin wax with zero emissive glow", () => {
  class DataTexture { constructor(px, n) { this.px = px; this.n = n; this.repeat = { set() {} }; } }
  class Vector2 { constructor(x, y) { Object.assign(this, { x, y }); } }
  const T = { ...THREE, DataTexture, Vector2, RGBAFormat: 0, UnsignedByteType: 0, RepeatWrapping: 0, LinearMipmapLinearFilter: 0, LinearFilter: 0, SRGBColorSpace: "srgb" };

  const wax = A.createParaffinWaxMaterial(T, { name: "Mat_Thermal_Wax" });
  assert.equal(wax.name, "Mat_Thermal_Wax");
  assert.equal(wax.ior, 1.44, "uses real paraffin wax refractive index");
  assert.ok(wax.transmission > 0.15 && wax.transmission < 0.5, "translucent wax rather than clear glass or opaque plastic");
  assert.equal(wax.emissiveIntensity, 0.0, "no artificial neon glow");
  assert.equal(wax.emissive.hex, 0x000000);
  assert.equal(wax.onBeforeCompile, undefined, "standard physical properties only so path tracer matches");
  assert.equal(wax.userData.photoPbr, true);
  assert.equal(wax.userData.paraffinWax, true);
  assert.ok(wax.userData.textures.length === 2, "returns procedural mottling and normal textures for disposal");

  const r = (wax.color.hex >> 16) & 0xff;
  const g = (wax.color.hex >> 8) & 0xff;
  const b = wax.color.hex & 0xff;
  assert.ok(r > g && g > b, "copper-paraffin base color is warm amber-copper, never mint green");

  // Also works cleanly with minimal THREE mocks (without DataTexture/Vector2).
  const minimal = A.createParaffinWaxMaterial(THREE);
  assert.equal(minimal.name, "act1_paraffin_wax");
  assert.equal(minimal.color.hex, A.PARAFFIN_WAX.color);
});
