import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const LOOKDEV = require(path.join(ROOT, "epiphany_lookdev.js"));

function dirBytes(dir) {
  let total = 0;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) total += dirBytes(full);
    else total += fs.statSync(full).size;
  }
  return total;
}

test("build.sh bundles Three.js r187 + path tracer locally into dist/vendor/three-bundle.js and reports REVISION >= 147 (187)", () => {
  const buildSh = fs.readFileSync(path.join(ROOT, "build.sh"), "utf8");
  assert.match(buildSh, /\.cache\/three-r187/, "build.sh must cache into .cache/three-r187");
  assert.doesNotMatch(buildSh, /three@0\.128\.0|r128/, "build.sh must not reference Three.js r128");
  assert.match(buildSh, /three@0\.187\.0/, "build.sh must specify three@0.187.0");
  assert.match(buildSh, /three-mesh-bvh@0\.9\.17/, "build.sh must specify three-mesh-bvh@0.9.17");
  assert.match(buildSh, /three-gpu-pathtracer@0\.0\.28/, "build.sh must specify three-gpu-pathtracer@0.0.28");

  const distBundlePath = path.join(ROOT, "dist", "vendor", "three-bundle.js");
  assert.ok(fs.existsSync(distBundlePath), "dist/vendor/three-bundle.js must exist after build");
  const ctx = { window: {}, self: {}, console, performance: { now: () => 0 }, document: { createElement: () => ({}) }, URL };
  ctx.globalThis = ctx;
  ctx.window = ctx;
  ctx.self = ctx;
  vm.runInNewContext(fs.readFileSync(distBundlePath, "utf8"), ctx, { filename: "three-bundle.js" });
  assert.ok(Number(ctx.THREE.REVISION) >= 147, "Bundled Three.js REVISION must be >= 147");
  assert.equal(ctx.THREE.REVISION, "187", "Bundled Three.js REVISION must be 187");
  assert.equal(typeof ctx.THREE.GLTFLoader, "function", "THREE.GLTFLoader must be exposed");
  assert.equal(typeof ctx.THREE.DRACOLoader, "function", "THREE.DRACOLoader must be exposed");
  assert.equal(typeof ctx.THREE.EffectComposer, "function", "THREE.EffectComposer must be exposed");
  assert.equal(typeof ctx.THREE.UnrealBloomPass, "function", "THREE.UnrealBloomPass must be exposed");
  assert.equal(typeof ctx.THREE_PT.WebGLPathTracer, "function", "THREE_PT.WebGLPathTracer must be exposed");
  assert.equal(typeof ctx.THREE_PT.DenoiseMaterial, "function", "THREE_PT.DenoiseMaterial must be exposed");
  assert.equal(typeof ctx.THREE_PT.ShapedAreaLight, "function", "THREE_PT.ShapedAreaLight must be exposed");
  assert.equal(typeof ctx.THREE_PT.PhysicalCamera, "function", "THREE_PT.PhysicalCamera must be exposed");
});

test("epiphany_lookdev.js uses native WebGLRenderTarget samples: 4 on Three.js r147 without deprecation warnings", () => {
  const disposed = [];
  let legacyMultisampleCalls = 0;
  const createdRenderTargets = [];

  class Vec2 { constructor(x = 0, y = 0) { this.x = x; this.y = y; } set(x, y) { this.x = x; this.y = y; return this; } }
  class Vec3 { constructor(x = 0, y = 0, z = 0) { this.x = x; this.y = y; this.z = z; } set(x, y, z) { this.x = x; this.y = y; this.z = z; return this; } }
  class DepthTexture { constructor(w, h) { this.width = w; this.height = h; } dispose() { disposed.push("DepthTexture"); } }
  class RenderTarget {
    constructor(w, h, opts) { this.width = w; this.height = h; this.opts = opts || {}; this.samples = this.opts.samples || 0; this.texture = {}; createdRenderTargets.push(this); }
    setSize(w, h) { this.width = w; this.height = h; }
    dispose() { disposed.push("RenderTarget"); }
  }
  class LegacyMultisampleTarget extends RenderTarget {
    constructor(w, h, opts) { super(w, h, opts); legacyMultisampleCalls++; }
  }
  class MeshBasicMaterial { constructor(opts) { Object.assign(this, opts); } dispose() { disposed.push("DepthOverrideMat"); } }
  class RenderPass { constructor(s, c) { this.scene = s; this.camera = c; } }
  class ShaderPass {
    constructor(sh) {
      this.uniforms = {};
      for (const k of Object.keys(sh.uniforms || {})) this.uniforms[k] = { value: sh.uniforms[k].value };
      this.material = { dispose() { disposed.push("ShaderMat"); } };
      this.enabled = true;
    }
  }
  class UnrealBloomPass {
    constructor(res, s, r, t) {
      this.resolution = res;
      this.strength = s;
      this.radius = r;
      this.threshold = t;
      this.enabled = true;
      this.basic = { dispose() { disposed.push("BloomBasic"); } };
      this.compositeMaterial = { dispose() { disposed.push("BloomComposite"); } };
      this.materialHighPassFilter = { dispose() { disposed.push("BloomHighPass"); } };
      this.materialCopy = { dispose() { disposed.push("BloomCopy"); } };
      this.separableBlurMaterials = [{ dispose() { disposed.push("BloomBlur0"); } }];
    }
    dispose() { disposed.push("BloomPass"); }
  }
  class EffectComposer {
    constructor(renderer, target) {
      this.renderer = renderer;
      this.renderTarget1 = target;
      this.renderTarget2 = new RenderTarget(target.width, target.height, target.opts);
      this.copyPass = { material: { dispose() { disposed.push("CopyPassMat"); } } };
      this.passes = [];
    }
    setPixelRatio() {}
    setSize() {}
    addPass(p) { this.passes.push(p); }
    render() {}
  }

  const fakeThree = {
    REVISION: "147",
    LinearFilter: 1006,
    NearestFilter: 1003,
    RGBAFormat: 1023,
    HalfFloatType: 1016,
    UnsignedByteType: 1009,
    DepthFormat: 1026,
    FloatType: 1015,
    LinearEncoding: 3000,
    NoToneMapping: 0,
    Vector2: Vec2,
    Vector3: Vec3,
    DepthTexture,
    WebGLRenderTarget: RenderTarget,
    WebGLMultisampleRenderTarget: LegacyMultisampleTarget,
    MeshBasicMaterial,
    RenderPass,
    ShaderPass,
    UnrealBloomPass,
    EffectComposer
  };
  const fakeRenderer = {
    capabilities: { isWebGL2: true, getMaxAnisotropy: () => 16 },
    extensions: { get: () => ({}) },
    shadowMap: { enabled: true },
    autoClear: true,
    getRenderTarget: () => null,
    setRenderTarget: () => {},
    clear: () => {},
    render: () => {}
  };
  const fakeScene = { children: [], background: null, fog: null, overrideMaterial: null, traverse() {} };
  const fakeCamera = { near: 0.05, far: 50, fov: 56, aspect: 1.6 };

  const pipe = LOOKDEV.createCameraOpticsPipeline({
    THREE: fakeThree,
    renderer: fakeRenderer,
    scene: fakeScene,
    camera: fakeCamera,
    preset: "garage",
    width: 1280,
    height: 720,
    pixelRatio: 1,
    photoIbl: false
  });
  assert.ok(pipe, "Pipeline must initialize cleanly on Three.js r147");
  assert.equal(legacyMultisampleCalls, 0, "r147 must NOT call removed WebGLMultisampleRenderTarget");
  assert.equal(pipe.msaaSamples, 4, "r147 pipeline must report msaaSamples: 4");
  assert.equal(pipe.getStatus().msaaSamples, 4, "Status must report msaaSamples: 4");
  assert.equal(createdRenderTargets[0].opts.samples, 4, "Primary WebGLRenderTarget must receive samples: 4");
  assert.equal(pipe.composer.renderTarget1.samples, 4, "Composer renderTarget1 must carry samples: 4");
  pipe.dispose();
  assert.ok(disposed.includes("RenderTarget"), "dispose must free render targets");
  assert.equal(typeof LOOKDEV.upgradeStandardToPhysical, "function", "LOOKDEV must expose upgradeStandardToPhysical");
});

test("Act 1 Garage enables real r147 optical transmission on borosilicate glass over opaque Beer-Lambert emerald fluid, plus gauge glass and cotton sheen", () => {
  const html = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
  assert.match(html, /borosilicate_inner[\s\S]{0,600}transmission:\s*0\.96[\s\S]{0,200}ior:\s*1\.5/, "Mat_Borosilicate_Inner must enable transmission 0.96 & ior 1.52");
  assert.match(html, /gauge_glass[\s\S]{0,600}transmission:\s*0\.95[\s\S]{0,200}ior:\s*1\.5[\s\S]{0,200}thickness:\s*0\.008/, "Mat_Gauge_Glass must enable transmission 0.95, ior 1.50, thickness 0.008");
  assert.match(html, /borosilicate[\s\S]{0,700}transmission:\s*0\.96[\s\S]{0,200}ior:\s*1\.52[\s\S]{0,200}thickness:\s*0\.018/, "Mat_Borosilicate_Glass must enable transmission 0.96, ior 1.52, thickness 0.018");
  assert.match(html, /dyno_fluid[\s\S]{0,700}transmission:\s*0\.0[\s\S]{0,450}transparent:\s*false[\s\S]{0,450}depthWrite\s*=\s*true/, "Mat_Dyno_Fluid must be opaque (transmission 0.0, transparent false) so r147 renders it into transmissionRenderTarget for borosilicate glass refraction");
  assert.match(html, /red_shop_rag[\s\S]{0,400}sheen:\s*0\.55[\s\S]{0,160}sheenRoughness:\s*0\.82/, "Mat_Red_Shop_Rag must enable cotton fabric sheen");
});

test("Humans, fabrics, leather chairs, hair alphaToCoverage, and factory glass/PVC are wired for r147 across scenes", () => {
  const gameHtml = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
  const depotJs = fs.readFileSync(path.join(ROOT, "depot_lot_3d.js"), "utf8");
  const pitchJs = fs.readFileSync(path.join(ROOT, "pitch_room_3d.js"), "utf8");
  const factoryJs = fs.readFileSync(path.join(ROOT, "factory_3d.js"), "utf8");

  for (const [label, src] of [
    ["game.html", gameHtml],
    ["depot_lot_3d.js", depotJs],
    ["pitch_room_3d.js", pitchJs],
    ["factory_3d.js", factoryJs]
  ]) {
    assert.match(src, /sheen:\s*0\.45/, `${label} must enable physical fabric sheen: 0.45`);
    assert.match(src, /sheenRoughness:\s*0\.72/, `${label} must enable physical fabric sheenRoughness: 0.72`);
    assert.match(src, /sheen:\s*0\.28/, `${label} must enable peach-fuzz skin sheen: 0.28`);
    assert.match(src, /sheenRoughness:\s*0\.62/, `${label} must enable peach-fuzz skin sheenRoughness: 0.62`);
    assert.match(src, /0xffd2b8/, `${label} must enable warm skin sheenColor 0xffd2b8`);
    assert.match(src, /alphaToCoverage\s*=\s*true/, `${label} must enable WebGL2 MSAA alphaToCoverage on hair wisps`);
  }

  assert.match(pitchJs, /chairLeatherMat[\s\S]{0,400}sheen:\s*0\.45/, "pitch_room_3d.js must add physical sheen on leather chairs");
  assert.match(factoryJs, /glass_cnc_window[\s\S]{0,400}ior:\s*1\.52/, "factory_3d.js must upgrade mat_glass_cnc_window with r147 physical optics");
  assert.match(factoryJs, /glass_polycarb[\s\S]{0,400}ior:\s*1\.58/, "factory_3d.js must upgrade mat_glass_polycarb with r147 physical optics");
  assert.match(factoryJs, /pvc_curtain[\s\S]{0,400}ior:\s*1\.54/, "factory_3d.js must upgrade mat_pvc_curtain with r147 physical optics");
});

test("dist/ stays <= 24.0 MiB and strict hygiene holds (zero em dashes, zero border-left:, American English)", () => {
  const distDir = path.join(ROOT, "dist");
  assert.ok(fs.existsSync(distDir), "dist/ must be built");
  const sizeMiB = dirBytes(distDir) / (1024 * 1024);
  assert.ok(sizeMiB <= 24.0, `dist/ must stay <= 24.0 MiB (got ${sizeMiB.toFixed(2)} MiB)`);

  const files = [
    "epiphany_lookdev.js",
    "game.html",
    "depot_lot_3d.js",
    "pitch_room_3d.js",
    "factory_3d.js",
    "tests/three_r147_physical_optics.test.mjs"
  ];
  const britishRe = new RegExp(
    ["col" + "our", "cen" + "tre", "\\bgr" + "ey\\b", "def" + "ence", "behav" + "iour", "fav" + "our", "arm" + "our"].join("|"),
    "i"
  );
  for (const rel of files) {
    const txt = fs.readFileSync(path.join(ROOT, rel), "utf8");
    assert.equal(txt.includes("\u2014"), false, `${rel} must contain zero em dashes`);
    assert.equal(britishRe.test(txt), false, `${rel} must use American English`);
    if (rel === "game.html" || rel.endsWith("_3d.js")) {
      assert.equal(txt.includes("border-left:"), false, `${rel} must contain zero border-left: rules`);
    }
  }
});
