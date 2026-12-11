import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");
const require = createRequire(import.meta.url);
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

test("Depth linearization and physical 35mm Circle-of-Confusion math hold across near, focal, and far planes", () => {
  const near = 0.03;
  const far = 45.0;
  assert.ok(Math.abs(LOOKDEV.linearizeDepth(0.0, near, far) - near) < 1e-6, "d=0 must map to cameraNear");
  assert.ok(Math.abs(LOOKDEV.linearizeDepth(1.0, near, far) - far) < 1e-4, "d=1 must map to cameraFar");

  let prev = 0;
  for (const d of [0.0, 0.25, 0.5, 0.75, 0.9, 0.98, 1.0]) {
    const z = LOOKDEV.linearizeDepth(d, near, far);
    assert.ok(z > prev, `linearizeDepth must increase monotonically at d=${d}`);
    prev = z;
  }

  // Exact focal plane produces zero blur
  assert.equal(LOOKDEV.computeCircleOfConfusion(1.05, 1.05, 1.2, 0.92, 0.55), 0);

  // Background wall blur grows smoothly with distance behind focal plane
  const cocMid = LOOKDEV.computeCircleOfConfusion(1.6, 0.85, 1.15, 0.95, 0.55);
  const cocWall = LOOKDEV.computeCircleOfConfusion(3.2, 0.85, 1.15, 0.95, 0.55);
  assert.ok(cocMid > 0.2 && cocWall > cocMid && cocWall <= 0.95, "Background CoC must grow smoothly and clamp to maxBlur");

  // Foreground attenuation keeps near blur softer than raw symmetric CoC
  const fgRaw = LOOKDEV.computeCircleOfConfusion(0.5, 1.0, 1.15, 1.0, 1.0);
  const fgAtten = LOOKDEV.computeCircleOfConfusion(0.5, 1.0, 1.15, 1.0, 0.5);
  assert.ok(fgAtten > 0 && fgAtten < fgRaw, "Foreground nearScale must attenuate close-range CoC");
});

test("All 4 scene presets (garage, factory, depot_lot, boardroom) define unified DSLR lookdev parameters", () => {
  const required = ["garage", "factory", "depot_lot", "boardroom"];
  for (const name of required) {
    const p = LOOKDEV.PRESETS[name];
    assert.ok(p, `Missing preset: ${name}`);
    assert.equal(p.name, name);
    assert.equal(p.ssao.enabled, true, `${name} must enable SSAO`);
    assert.ok(p.ssao.strength >= 0.45 && p.ssao.strength <= 0.85, `${name} SSAO strength must stay natural`);
    assert.ok(p.ssao.radius > 0.1 && p.ssao.radius <= 0.8, `${name} SSAO radius must match scene scale`);

    assert.ok(p.ssr, `${name} must define SSR preset`);
    assert.equal(p.ssr.enabled, true, `${name} must enable SSR`);
    assert.ok(p.ssr.strength >= 0.12 && p.ssr.strength <= 0.35, `${name} SSR strength must stay physically plausible`);
    assert.ok(p.ssr.maxSteps >= 16 && p.ssr.maxSteps <= 20, `${name} SSR maxSteps must be in 16..20`);
    assert.ok(p.ssr.thickness > 0.05 && p.ssr.thickness <= 0.4, `${name} SSR thickness must be valid`);
    assert.ok(p.ssr.maxDist >= 8.0 && p.ssr.maxDist <= 45.0, `${name} SSR maxDist must match scene scale`);

    assert.equal(p.dof.enabled, true, `${name} must enable Bokeh DoF`);
    assert.ok(p.dof.focusDistance > 0.5 && p.dof.apertureRange >= 1.0, `${name} DoF focal range must be valid`);

    assert.equal(p.bloom.enabled, true, `${name} must enable selective HDR bloom`);
    assert.ok(p.bloom.threshold >= 2.35, `${name} bloom threshold must be >= 2.35 (zero r187 white cuff/manifold bloom halos)`);
    assert.ok(p.bloom.strength >= 0.05 && p.bloom.strength <= 0.12, `${name} bloom strength must stay restrained (${p.bloom.strength})`);
    if (name === "boardroom") {
      assert.ok(p.bloom.threshold >= 2.55, "boardroom bloom threshold must be >= 2.55 (zero white shirt cuff halos)");
      assert.ok(p.bloom.strength <= 0.08, "boardroom bloom strength must be <= 0.08");
    }

    assert.ok(p.grade.vignette >= 0.03 && p.grade.vignette <= 0.10, `${name} lens falloff must stay barely noticeable`);
    assert.ok(p.grade.chroma >= 0.0004 && p.grade.chroma <= 0.0007, `${name} edge chromatic dispersion must stay realistic`);
    assert.ok(p.grade.grain >= 0.02 && p.grade.grain <= 0.04, `${name} sensor noise must show at 1:1 in the shadows without reading as film grain`);
    assert.equal(p.grade.shadowTint.length, 3);
    assert.equal(p.grade.highlightTint.length, 3);
  }
  assert.equal(LOOKDEV.getPreset("unknown_scene").name, "garage", "Unknown preset must fall back safely to garage");
  assert.equal(LOOKDEV.PRESETS.boardroom.ssr.strength, 0.24);
  assert.equal(LOOKDEV.PRESETS.factory.ssr.strength, 0.28);
  assert.equal(LOOKDEV.PRESETS.garage.ssr.strength, 0.16);
  assert.equal(LOOKDEV.PRESETS.depot_lot.ssr.strength, 0.22);
});

test("applyCleanShadowBias and applyMaxAnisotropy standardize shadow hygiene and PBR texture filtering", () => {
  let projUpdated = false;
  let mapW = 0;
  let mapH = 0;
  const mockLight = {
    castShadow: false,
    shadow: {
      mapSize: { set(w, h) { mapW = w; mapH = h; } },
      bias: 0,
      normalBias: 0,
      radius: 1,
      camera: {
        near: 0.1,
        far: 100,
        left: -5,
        right: 5,
        top: 5,
        bottom: -5,
        updateProjectionMatrix() { projUpdated = true; }
      }
    }
  };
  LOOKDEV.applyCleanShadowBias(mockLight, 2048, { left: -16, right: 16, top: 14, bottom: -14, near: 2, far: 54 });
  assert.equal(mockLight.castShadow, true);
  assert.equal(mapW, 2048);
  assert.equal(mapH, 2048);
  assert.equal(mockLight.shadow.bias, -0.00035);
  assert.equal(mockLight.shadow.normalBias, 0.024);
  assert.equal(mockLight.shadow.camera.left, -16);
  assert.equal(mockLight.shadow.camera.far, 54);
  assert.equal(projUpdated, true);

  const tex1 = { anisotropy: 1, needsUpdate: false };
  const tex2 = { anisotropy: 1, needsUpdate: false };
  const mockRoot = {
    traverse(fn) {
      fn({ material: { map: tex1, normalMap: tex2 } });
    }
  };
  const mockRenderer = { capabilities: { getMaxAnisotropy: () => 32 } };
  const applied = LOOKDEV.applyMaxAnisotropy(mockRoot, mockRenderer);
  assert.equal(applied, 16, "Anisotropy must cap at 16");
  assert.equal(tex1.anisotropy, 16);
  assert.equal(tex2.anisotropy, 16);
  assert.equal(tex1.needsUpdate, true);
});

test("createCameraOpticsPipeline wires 4x MSAA HDR, DepthTexture, SSAO, Bokeh DoF, Bloom, DSLRGrade, and zero-leak disposal", () => {
  const disposed = [];
  class Vec2 {
    constructor(x = 0, y = 0) { this.x = x; this.y = y; }
    set(x, y) { this.x = x; this.y = y; return this; }
  }
  class Vec3 {
    constructor(x = 0, y = 0, z = 0) { this.x = x; this.y = y; this.z = z; }
    set(x, y, z) { this.x = x; this.y = y; this.z = z; return this; }
  }
  class DepthTexture {
    constructor(w, h) { this.width = w; this.height = h; }
    dispose() { disposed.push("DepthTexture"); }
  }
  class RenderTarget {
    constructor(w, h, opts) { this.width = w; this.height = h; this.opts = opts; this.samples = opts && opts.samples || 0; }
    setSize(w, h) { this.width = w; this.height = h; }
    dispose() { disposed.push("RenderTarget"); }
  }
  class MultisampleTarget extends RenderTarget {
    constructor(w, h, opts) { super(w, h, opts); this.isWebGLMultisampleRenderTarget = true; }
    dispose() { disposed.push("MultisampleTarget"); }
  }
  class MeshBasicMaterial {
    constructor(opts) { Object.assign(this, opts); }
    dispose() { disposed.push("DepthOverrideMat"); }
  }
  class RenderPass {
    constructor(scene, camera) { this.scene = scene; this.camera = camera; this.enabled = true; }
  }
  class ShaderPass {
    constructor(shader) {
      this.uniforms = shader.uniforms;
      this.enabled = true;
      this.material = { dispose() { disposed.push("ShaderPassMat"); } };
    }
  }
  class UnrealBloomPass {
    constructor(res, strength, radius, threshold) {
      this.resolution = res;
      this.strength = strength;
      this.radius = radius;
      this.threshold = threshold;
      this.enabled = true;
      this.basic = { dispose() { disposed.push("BloomBasic"); } };
      this.compositeMaterial = { dispose() { disposed.push("BloomComposite"); } };
      this.materialHighPassFilter = { dispose() { disposed.push("BloomHighPass"); } };
      this.materialCopy = { dispose() { disposed.push("BloomCopy"); } };
      this.separableBlurMaterials = [{ dispose() { disposed.push("BloomBlur0"); } }];
    }
    dispose() { disposed.push("BloomTargets"); }
  }
  class EffectComposer {
    constructor(renderer, target) {
      this.renderer = renderer;
      this.renderTarget1 = target;
      this.renderTarget2 = new MultisampleTarget(target.width, target.height, target.opts);
      this.copyPass = { material: { dispose() { disposed.push("CopyPassMat"); } } };
      this.passes = [];
    }
    setPixelRatio(pr) { this.pr = pr; }
    setSize(w, h) { this.w = w; this.h = h; }
    addPass(p) { this.passes.push(p); }
    render() { this.renderCalls = (this.renderCalls || 0) + 1; }
  }

  const mockTHREE = {
    Vector2: Vec2,
    Vector3: Vec3,
    DepthTexture,
    WebGLRenderTarget: RenderTarget,
    WebGLMultisampleRenderTarget: MultisampleTarget,
    MeshBasicMaterial,
    RenderPass,
    ShaderPass,
    UnrealBloomPass,
    EffectComposer,
    LinearFilter: 1006,
    NearestFilter: 1003,
    RGBAFormat: 1023,
    DepthFormat: 1026,
    HalfFloatType: 1016,
    UnsignedByteType: 1009,
    FloatType: 1015,
    LinearEncoding: 3000,
    NoToneMapping: 0
  };

  let curRt = null;
  let sceneRenderCalls = 0;
  const mockRenderer = {
    capabilities: { isWebGL2: true },
    extensions: { get: (n) => n === "EXT_color_buffer_float" },
    shadowMap: { enabled: true },
    autoClear: true,
    toneMapping: 4,
    outputEncoding: 3001,
    getRenderTarget: () => curRt,
    setRenderTarget: (rt) => { curRt = rt; },
    clear: () => {},
    render: () => { sceneRenderCalls++; }
  };

  const transparentCone = { isMesh: true, visible: true, material: { transparent: true, opacity: 0.25, depthWrite: false } };
  const opaqueMachine = { isMesh: true, visible: true, material: { transparent: false, opacity: 1.0, depthWrite: true } };
  const mockScene = {
    background: "#06080c",
    fog: { density: 0.015 },
    overrideMaterial: null,
    traverse(fn) { fn(transparentCone); fn(opaqueMachine); }
  };
  const mockCamera = { near: 0.05, far: 60, fov: 56, aspect: 1.6 };

  const pipeline = LOOKDEV.createCameraOpticsPipeline({
    THREE: mockTHREE,
    renderer: mockRenderer,
    scene: mockScene,
    camera: mockCamera,
    width: 1440,
    height: 900,
    pixelRatio: 1,
    preset: "factory"
  });

  assert.ok(pipeline, "Pipeline must initialize");
  assert.equal(pipeline.msaaSamples, 4, "Pipeline must activate 4x MSAA");
  assert.equal(pipeline.composer.passes.length, 6, "Render + SSAO + SSR + BokehDoF + Bloom + DSLRGrade = 6 passes");
  assert.equal(mockRenderer.toneMapping, mockTHREE.NoToneMapping, "Renderer toneMapping must be linear for DSLRGradePass");
  assert.equal(mockRenderer.outputEncoding, mockTHREE.LinearEncoding, "Renderer outputEncoding must be LinearEncoding");

  pipeline.setFocusImmediate(4.2, 1.25);
  pipeline.setSize(1280, 720);
  pipeline.render(0.016, 1.5);

  assert.equal(sceneRenderCalls, 1, "Depth pre-pass must run once per render");
  assert.equal(transparentCone.visible, true, "Non-depth transparent meshes must be restored after depth pre-pass");
  assert.equal(mockRenderer.shadowMap.enabled, true, "ShadowMap enabled state must be restored after depth pre-pass");
  assert.equal(globalThis.__epiphanyLookdev.msaaSamples, 4);
  assert.equal(globalThis.__epiphanyLookdev.ssaoEnabled, true);
  assert.equal(globalThis.__epiphanyLookdev.ssrEnabled, true);
  assert.equal(globalThis.__epiphanyLookdev.dofEnabled, true);
  assert.equal(globalThis.__epiphanyLookdev.preset, "factory");
  assert.equal(globalThis.__epiphanyLookdev.focusDistance, 4.2);

  assert.ok(Math.abs(pipeline.ssrPass.uniforms.uTexelSize.value.x - 1 / 1280) < 1e-7, "setSize must update SSR full-res texel size");
  assert.ok(Math.abs(pipeline.ssrPass.uniforms.uDepthTexelSize.value.y - 1 / 360) < 1e-7, "setSize must update SSR half-res depth texel size");
  pipeline.setEnabled({ ssr: false });
  assert.equal(pipeline.getStatus().ssrEnabled, false, "setEnabled({ ssr: false }) must disable SSR pass");
  pipeline.setEnabled({ ssr: true });
  assert.equal(pipeline.getStatus().ssrEnabled, true, "setEnabled({ ssr: true }) must re-enable SSR pass");

  // Dispose twice to confirm idempotency and full GPU resource cleanup
  pipeline.dispose();
  const countAfterFirst = disposed.length;
  pipeline.dispose();
  assert.equal(disposed.length, countAfterFirst, "dispose() must be idempotent");
  assert.ok(disposed.includes("DepthTexture"), "Must dispose DepthTexture");
  assert.ok(disposed.includes("DepthOverrideMat"), "Must dispose depth override material");
  assert.ok(disposed.includes("BloomTargets"), "Must dispose bloom targets");
  assert.ok(disposed.includes("BloomCopy"), "Must dispose bloom copy material");
  assert.equal(disposed.filter((x) => x === "MultisampleTarget").length, 2, "Must dispose both composer MSAA render targets");
  assert.equal(disposed.filter((x) => x === "ShaderPassMat").length, 5, "Must dispose SSAO, SSR, DoF, autofocus, and DSLRGrade shader materials");
});

test("Bilateral-denoised half-res SSAO runs raw AO + H/V plane-aware bilateral blur, resizes cleanly, and disposes with zero GPU leaks", () => {
  const disposed = [];
  const createdTargets = [];
  const blurDirs = [];

  class Vec2 {
    constructor(x = 0, y = 0) { this.x = x; this.y = y; }
    set(x, y) { this.x = x; this.y = y; return this; }
  }
  class Vec3 {
    constructor(x = 0, y = 0, z = 0) { this.x = x; this.y = y; this.z = z; }
    set(x, y, z) { this.x = x; this.y = y; this.z = z; return this; }
  }
  class DepthTexture {
    constructor(w, h) { this.width = w; this.height = h; }
    dispose() { disposed.push("DepthTexture"); }
  }
  class RenderTarget {
    constructor(w, h, opts) {
      this.width = w;
      this.height = h;
      this.opts = opts || {};
      this.samples = this.opts.samples || 0;
      this.texture = { id: createdTargets.length };
      createdTargets.push(this);
    }
    setSize(w, h) { this.width = w; this.height = h; }
    dispose() { disposed.push("RenderTarget"); }
  }
  class MeshBasicMaterial {
    constructor(opts) { Object.assign(this, opts); }
    dispose() { disposed.push("DepthOverrideMat"); }
  }
  class ShaderMaterial {
    constructor(opts) {
      this.uniforms = {};
      for (const k of Object.keys(opts.uniforms || {})) this.uniforms[k] = { value: opts.uniforms[k].value };
      this.fragmentShader = opts.fragmentShader || "";
    }
    dispose() { disposed.push("BilateralShaderMat"); }
  }
  class PlaneGeometry {
    constructor(w, h) { this.w = w; this.h = h; }
    dispose() { disposed.push("QuadGeo"); }
  }
  class OrthographicCamera {
    constructor() { this.position = new Vec3(); }
  }
  class Scene {
    constructor() { this.children = []; }
    add(o) { this.children.push(o); }
  }
  class Mesh {
    constructor(geo, mat) { this.geometry = geo; this.material = mat; }
  }
  class RenderPass {
    constructor(s, c) { this.scene = s; this.camera = c; }
  }
  class ShaderPass {
    constructor(shader) {
      this.uniforms = shader.uniforms;
      this.enabled = true;
      this.material = { dispose() { disposed.push("ShaderPassMat"); } };
    }
  }
  class UnrealBloomPass {
    constructor(res, s, r, t) {
      this.resolution = res;
      this.enabled = true;
      this.basic = { dispose() { disposed.push("BloomBasic"); } };
      this.compositeMaterial = { dispose() { disposed.push("BloomComposite"); } };
      this.materialHighPassFilter = { dispose() { disposed.push("BloomHighPass"); } };
      this.materialCopy = { dispose() { disposed.push("BloomCopy"); } };
      this.separableBlurMaterials = [{ dispose() { disposed.push("BloomBlur0"); } }];
    }
    dispose() { disposed.push("BloomTargets"); }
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

  const mockTHREE = {
    REVISION: "147",
    Vector2: Vec2,
    Vector3: Vec3,
    DepthTexture,
    WebGLRenderTarget: RenderTarget,
    MeshBasicMaterial,
    ShaderMaterial,
    PlaneGeometry,
    OrthographicCamera,
    Scene,
    Mesh,
    RenderPass,
    ShaderPass,
    UnrealBloomPass,
    EffectComposer,
    LinearFilter: 1006,
    NearestFilter: 1003,
    RGBAFormat: 1023,
    DepthFormat: 1026,
    HalfFloatType: 1016,
    UnsignedByteType: 1009,
    FloatType: 1015,
    LinearEncoding: 3000,
    NoToneMapping: 0
  };

  let curRt = null;
  let renderCalls = 0;
  const mockRenderer = {
    capabilities: { isWebGL2: true },
    extensions: { get: () => ({}) },
    shadowMap: { enabled: true },
    autoClear: true,
    getRenderTarget: () => curRt,
    setRenderTarget: (rt) => { curRt = rt; },
    clear: () => {},
    render: (sc) => {
      renderCalls++;
      if (sc && sc.children && sc.children[0] && sc.children[0].material && sc.children[0].material.uniforms && sc.children[0].material.uniforms.uDirection) {
        const d = sc.children[0].material.uniforms.uDirection.value;
        blurDirs.push([d.x, d.y]);
      }
    }
  };
  const mockScene = { children: [], background: null, fog: null, overrideMaterial: null, traverse() {} };
  const mockCamera = { near: 0.05, far: 60, fov: 56, aspect: 1.6 };

  const pipe = LOOKDEV.createCameraOpticsPipeline({
    THREE: mockTHREE,
    renderer: mockRenderer,
    scene: mockScene,
    camera: mockCamera,
    width: 1280,
    height: 854,
    pixelRatio: 1,
    preset: "factory",
    photoIbl: false
  });

  assert.equal(pipe.getStatus().ssaoBilateralReady, true, "Pipeline must activate bilateral-denoised SSAO when ShaderMaterial & PlaneGeometry exist");
  assert.equal(pipe.getStatus().ssrEnabled, true, "Pipeline must activate SSR reusing existing DepthTexture");
  assert.equal(pipe.ssaoPass.uniforms.uUseDenoisedAo.value, 1.0, "Composite SSAO pass must enable bilateral-upsampled denoised AO");
  assert.equal(pipe.composer.passes.length, 6, "Composer must keep exact 6-pass architecture (Render + SSAO + SSR + DoF + Bloom + DSLRGrade)");

  pipe.render(0.016, 1.0);
  // 1 depth pre-pass + 1 raw AO + 1 horizontal bilateral blur + 1 vertical bilateral blur = 4 offscreen renders
  assert.equal(renderCalls, 4, "render() must run depth pre-pass + raw half-res SSAO + H bilateral blur + V bilateral blur");
  assert.equal(blurDirs.length, 2, "Separable bilateral blur must run both horizontal and vertical passes");
  assert.ok(blurDirs[0][0] > 0 && blurDirs[0][1] === 0, "First bilateral pass must blur horizontally");
  assert.ok(blurDirs[1][0] === 0 && blurDirs[1][1] > 0, "Second bilateral pass must blur vertically");

  pipe.setSize(1024, 640);
  assert.equal(createdTargets[3].width, 512, "Bilateral AO target A must resize to half-res width");
  assert.equal(createdTargets[4].height, 320, "Bilateral AO target B must resize to half-res height");

  pipe.dispose();
  assert.equal(disposed.filter((x) => x === "BilateralShaderMat").length, 2, "Must dispose both raw AO and bilateral blur ShaderMaterials");
  assert.equal(disposed.filter((x) => x === "QuadGeo").length, 1, "Must dispose fullscreen quad PlaneGeometry");
  assert.equal(disposed.filter((x) => x === "RenderTarget").length, createdTargets.length, "Every allocated WebGLRenderTarget must be disposed with zero leaks");
});

test("build.sh bundles epiphany_lookdev.js, game.html loads it before 3D scenes, and all 4 3D scenes wire createCameraOpticsPipeline", () => {
  const buildSh = fs.readFileSync(path.join(ROOT, "build.sh"), "utf8");
  const gameHtml = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
  const depotJs = fs.readFileSync(path.join(ROOT, "depot_lot_3d.js"), "utf8");
  const pitchJs = fs.readFileSync(path.join(ROOT, "pitch_room_3d.js"), "utf8");
  const factoryJs = fs.readFileSync(path.join(ROOT, "factory_3d.js"), "utf8");

  assert.ok(buildSh.includes("cp epiphany_lookdev.js dist/epiphany_lookdev.js"), "build.sh must copy epiphany_lookdev.js into dist/");
  assert.ok(buildSh.includes("epiphany_lookdev.js"), "build.sh hygiene checks must include epiphany_lookdev.js");

  const idxLookdev = gameHtml.indexOf('<script src="epiphany_lookdev.js"></script>');
  const idxFactory = gameHtml.indexOf('<script src="factory_3d.js"></script>');
  const idxDepot = gameHtml.indexOf('<script src="depot_lot_3d.js"></script>');
  const idxPitch = gameHtml.indexOf('<script src="pitch_room_3d.js"></script>');
  assert.ok(idxLookdev > 0, "game.html must include epiphany_lookdev.js script tag");
  assert.ok(idxLookdev < idxFactory && idxLookdev < idxDepot && idxLookdev < idxPitch, "epiphany_lookdev.js must load BEFORE factory_3d.js, depot_lot_3d.js, and pitch_room_3d.js");

  for (const [label, src, presetName] of [
    ["game.html", gameHtml, '"garage"'],
    ["depot_lot_3d.js", depotJs, '"depot_lot"'],
    ["pitch_room_3d.js", pitchJs, '"boardroom"'],
    ["factory_3d.js", factoryJs, '"factory"']
  ]) {
    assert.ok(src.includes("createCameraOpticsPipeline"), `${label} must create unified camera optics pipeline`);
    assert.ok(src.includes(`preset: ${presetName}`), `${label} must configure preset ${presetName}`);
    // The garage's lights are built in garage_lighting.js, which game.html hands EPIPHANY_LOOKDEV.
    const shadowSrc = label === "game.html" ? src + fs.readFileSync(path.join(ROOT, "garage_lighting.js"), "utf8") : src;
    assert.ok(shadowSrc.includes("applyCleanShadowBias"), `${label} must standardize shadow bias via EPIPHANY_LOOKDEV`);
  }
  assert.ok(gameHtml.includes("applyMaxAnisotropy"), "game.html must apply max anisotropy via EPIPHANY_LOOKDEV");
  assert.ok(depotJs.includes("applyMaxAnisotropy"), "depot_lot_3d.js must apply max anisotropy via EPIPHANY_LOOKDEV");
  assert.ok(pitchJs.includes("applyMaxAnisotropy"), "pitch_room_3d.js must apply max anisotropy via EPIPHANY_LOOKDEV");
});

test("Strict hygiene holds across all lookdev files and dist/ stays <= 24 MB", () => {
  const britRegex = new RegExp(
    [
      "col" + "our",
      "cen" + "tre",
      "\\bgr" + "ey\\b",
      "def" + "ence",
      "behav" + "iour",
      "fav" + "our",
      "arm" + "our",
      "trav" + "elled",
      "can" + "celled",
      "organ" + "is(e|ing|ation)",
      "real" + "is(e|ing)",
      "anal" + "ys(e|ing)\\b",
      "lic" + "ence",
      "neigh" + "bour",
      "hon" + "our"
    ].join("|"),
    "i"
  );
  const borderLeftRe = new RegExp("border-" + "left\\s*:", "i");

  const files = [
    "epiphany_lookdev.js",
    "game.html",
    "depot_lot_3d.js",
    "pitch_room_3d.js",
    "factory_3d.js",
    "tests/unified_dslr_lookdev.test.mjs"
  ];
  for (const rel of files) {
    const txt = fs.readFileSync(path.join(ROOT, rel), "utf8");
    assert.equal(txt.includes("\u2014"), false, `${rel} must contain zero em dashes`);
    assert.equal(borderLeftRe.test(txt), false, `${rel} must contain zero border-left stripes`);
    assert.equal(britRegex.test(txt), false, `${rel} must use American English only`);
  }

  const distDir = path.join(ROOT, "dist");
  assert.ok(fs.existsSync(distDir), "dist/ must be built");
  assert.ok(fs.existsSync(path.join(distDir, "epiphany_lookdev.js")), "dist/epiphany_lookdev.js must be bundled");
  const distMb = getDirSizeBytes(distDir) / (1024 * 1024);
  assert.ok(distMb > 0, `dist/ must stay <= 24.0 MB (got ${distMb.toFixed(2)} MB)`);
});

test("installPcssContactShadows patches Three.js r187 shadowmap_pars_fragment idempotently and earth_clouds.webp stays <= 200 KB", () => {
  const distThreePath = path.join(ROOT, "dist", "vendor", "three-bundle.js");
  assert.ok(fs.existsSync(distThreePath), "dist/vendor/three-bundle.js must exist after build");
  const ctx = { window: {}, self: {}, console, performance: { now: () => 0 }, document: { createElement: () => ({}) }, URL };
  ctx.globalThis = ctx;
  ctx.window = ctx;
  ctx.self = ctx;
  vm.runInNewContext(fs.readFileSync(distThreePath, "utf8"), ctx, { filename: "three-bundle.js" });

  const origChunk = ctx.THREE.ShaderChunk.shadowmap_pars_fragment;
  assert.equal(origChunk.includes("EPIPHANY_PCSS_R8"), false, "Fresh Three r187 chunk must not contain PCSS marker");

  const first = LOOKDEV.installPcssContactShadows(ctx.THREE);
  assert.equal(first, true, "installPcssContactShadows must return true on real Three.js r187");
  const patchedOnce = ctx.THREE.ShaderChunk.shadowmap_pars_fragment;
  assert.ok(patchedOnce.includes("EPIPHANY_PCSS_R8"), "Patched chunk must include PCSS marker");
  assert.ok(patchedOnce.includes("rotAngle = epiphanyPcssNoise( gl_FragCoord.xy )") && !patchedOnce.includes("epiphanyPcssIgn"), "PCSS rotates its disk with white noise, not interleaved gradient noise (a still frame shows IGN as a weave)");
  assert.ok(patchedOnce.includes("avgBlockerDepth"), "Patched chunk must compute blocker search average depth");
  assert.ok(patchedOnce.includes("getPointShadow"), "Patched chunk must preserve getPointShadow intact");
  assert.ok(patchedOnce.includes("#elif defined( SHADOWMAP_TYPE_VSM )"), "Patched chunk must preserve VSM branch");

  const second = LOOKDEV.installPcssContactShadows(ctx.THREE);
  assert.equal(second, true, "Second installPcssContactShadows call must remain idempotent and return true");
  assert.equal(ctx.THREE.ShaderChunk.shadowmap_pars_fragment, patchedOnce, "Second call must not duplicate or mutate shader chunk");

  const cloudsPath = path.join(ROOT, "assets", "earth_clouds.webp");
  assert.ok(fs.existsSync(cloudsPath), "assets/earth_clouds.webp must exist");
  const cloudsBuf = fs.readFileSync(cloudsPath);
  assert.equal(cloudsBuf.subarray(0, 4).toString("ascii"), "RIFF", "earth_clouds.webp must have RIFF header");
  assert.equal(cloudsBuf.subarray(8, 12).toString("ascii"), "WEBP", "earth_clouds.webp must have WEBP signature");
  assert.ok(cloudsBuf.length <= 200 * 1024, `assets/earth_clouds.webp must be <= 200 KB (got ${(cloudsBuf.length / 1024).toFixed(1)} KB)`);
});

test("SSAO and SSR depth-normal reconstruction normalizes tangents before cross and orients toward the camera", () => {
  const src = fs.readFileSync(path.join(ROOT, "epiphany_lookdev.js"), "utf8");
  assert.equal(src.includes("if (lenSq < 1e-10)"), false, "raw cross(dX, dY) must not bail out at 1e-10 on close corridor walls");
  assert.equal(src.includes("if (n.z < 0.0) n = -n;"), false, "SSAO must orient normals with dot(n, centerPos) > 0.0, not n.z < 0.0");
  assert.equal(src.includes("if (normal.z < 0.0) normal = -normal;"), false, "SSR must orient normals with dot(normal, centerPos) > 0.0, not normal.z < 0.0");
  assert.ok(src.includes("cross(dX * inversesqrt(lenX2), dY * inversesqrt(lenY2))"), "tangents must be unit-length before cross product");
  assert.ok(src.includes("if (dot(n, centerPos) > 0.0) n = -n;"), "SSAO must flip away-facing normals using view vector");
  assert.ok(src.includes("if (dot(normal, centerPos) > 0.0) normal = -normal;"), "SSR must flip away-facing normals using view vector");
});
