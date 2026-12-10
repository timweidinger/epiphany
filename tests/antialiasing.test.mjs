import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const AA = require(path.join(ROOT, "epiphany_aa.js"));
const LOOKDEV = require(path.join(ROOT, "epiphany_lookdev.js"));

test("probeMaxMsaaSamples queries WebGL2 MAX_SAMPLES up to 8x with 4x fallback and 0x on WebGL1", () => {
  const gl2_8x = {
    capabilities: { isWebGL2: true },
    getContext: () => ({ MAX_SAMPLES: 0x8d57, getParameter: (p) => (p === 0x8d57 ? 8 : 0) })
  };
  const gl2_16x = {
    capabilities: { isWebGL2: true },
    getContext: () => ({ MAX_SAMPLES: 0x8d57, getParameter: () => 16 })
  };
  const gl2_4x = {
    capabilities: { isWebGL2: true },
    getContext: () => ({ MAX_SAMPLES: 0x8d57, getParameter: () => 4 })
  };
  const gl2MockNoCtx = { capabilities: { isWebGL2: true } };
  const gl1 = { capabilities: { isWebGL2: false } };

  assert.equal(AA.probeMaxMsaaSamples(gl2_8x), 8, "Must activate 8x MSAA when MAX_SAMPLES=8");
  assert.equal(AA.probeMaxMsaaSamples(gl2_16x), 8, "Must cap hardware MSAA at 8x");
  assert.equal(AA.probeMaxMsaaSamples(gl2_4x), 4, "Must fall back cleanly to 4x when MAX_SAMPLES=4");
  assert.equal(AA.probeMaxMsaaSamples(gl2MockNoCtx), 4, "Must fall back cleanly to 4x without getContext");
  assert.equal(AA.probeMaxMsaaSamples(gl1), 0, "WebGL1 must report 0 MSAA samples");
});

test("installSpecularAA idempotently patches real Three.js r187 lights_physical_fragment for primary and clearcoat normals", () => {
  const bundlePath = path.join(ROOT, "dist", "vendor", "three-bundle.js");
  assert.ok(fs.existsSync(bundlePath), "dist/vendor/three-bundle.js must exist after build");

  const src = fs.readFileSync(bundlePath, "utf8");
  const ctx = { window: {}, globalThis: {}, self: {}, document: {}, performance: { now: () => 0 }, URL };
  ctx.window = ctx;
  ctx.globalThis = ctx;
  ctx.self = ctx;
  vm.runInNewContext(src, ctx);

  const T = ctx.THREE;
  assert.ok(T && T.ShaderChunk && typeof T.ShaderChunk.lights_physical_fragment === "string");

  const orig = T.ShaderChunk.lights_physical_fragment;
  assert.ok(!orig.includes(AA.SPECULAR_AA_MARKER), "Fresh bundle should not already contain Specular AA marker");

  const ok1 = AA.installSpecularAA(T);
  assert.equal(ok1, true, "First installSpecularAA call must succeed");
  const patched1 = T.ShaderChunk.lights_physical_fragment;
  assert.ok(patched1.includes(AA.SPECULAR_AA_MARKER), "Must inject Tokuyoshi-Kaplanyan Specular AA marker");
  assert.ok(patched1.includes("dFdx( normal )") && patched1.includes("dFdy( normal )"), "Must compute screen-space normal derivatives");
  assert.ok(patched1.includes("dFdx( clearcoatNormal )"), "Must also filter clearcoat specular aliasing");

  const ok2 = AA.installSpecularAA(T);
  assert.equal(ok2, true, "Second installSpecularAA call must succeed idempotently");
  assert.equal(T.ShaderChunk.lights_physical_fragment, patched1, "Second call must not duplicate shader patch");
});

test("auditSceneTextures enforces trilinear mipmaps and 16x anisotropy on PBR and CanvasTextures while skipping depth/data LUTs", () => {
  const mockTHREE = {
    LinearMipmapLinearFilter: 1008,
    LinearFilter: 1006,
    NearestFilter: 1003
  };
  const canvasTex = {
    isTexture: true,
    isCanvasTexture: true,
    image: { width: 1024, height: 512 },
    generateMipmaps: false,
    minFilter: 1006,
    magFilter: 1003,
    anisotropy: 1,
    needsUpdate: false
  };
  const pbrNormal = {
    isTexture: true,
    image: { width: 512, height: 512 },
    generateMipmaps: false,
    minFilter: 1006,
    magFilter: 1006,
    anisotropy: 4,
    needsUpdate: false
  };
  const depthTex = { isDepthTexture: true, minFilter: 1003, anisotropy: 1, generateMipmaps: false };
  const lutDataTex = { isDataTexture: true, minFilter: 1006, anisotropy: 1, generateMipmaps: false };

  const scene = {
    traverse(fn) {
      fn({ material: { map: canvasTex, normalMap: pbrNormal, aoMap: lutDataTex, alphaMap: depthTex } });
    }
  };
  const renderer = { capabilities: { isWebGL2: true, getMaxAnisotropy: () => 16 } };

  const res = AA.auditSceneTextures(scene, renderer, mockTHREE);
  assert.equal(res.maxAnisotropy, 16);
  assert.equal(res.auditedTextures, 3, "Must audit map, normalMap, and dataTex (skipping DepthTexture)");
  assert.equal(canvasTex.anisotropy, 16);
  assert.equal(canvasTex.generateMipmaps, true);
  assert.equal(canvasTex.minFilter, 1008, "CanvasTexture must upgrade to LinearMipmapLinearFilter");
  assert.equal(canvasTex.magFilter, 1006);
  assert.equal(canvasTex.needsUpdate, true);
  assert.equal(pbrNormal.anisotropy, 16);
  assert.equal(pbrNormal.minFilter, 1008);
  assert.equal(depthTex.anisotropy, 1, "DepthTexture must not be mutated");
  assert.equal(lutDataTex.generateMipmaps, false, "DataTexture LUT must keep generateMipmaps=false");
});

test("snapDirectionalShadows quantizes orthographic shadow camera bounds to shadow texel grid without drifting", () => {
  let projUpdates = 0;
  const cam = {
    isOrthographicCamera: true,
    left: -10,
    right: 10,
    top: 10,
    bottom: -10,
    userData: {},
    matrixWorldInverse: {
      elements: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0.12345, -0.54321, 0, 1]
    },
    updateMatrixWorld() {},
    updateProjectionMatrix() { projUpdates++; }
  };
  const dirLight = {
    isDirectionalLight: true,
    castShadow: true,
    shadow: { mapSize: { x: 2048, y: 2048 }, camera: cam }
  };
  const scene = { traverse(fn) { fn(dirLight); } };

  const snapped = AA.snapDirectionalShadows(scene);
  assert.equal(snapped, 1);
  assert.equal(projUpdates, 1);
  assert.ok(Math.abs((cam.right - cam.left) - 20) < 1e-9, "Frustum width must stay invariant");
  assert.ok(Math.abs((cam.top - cam.bottom) - 20) < 1e-9, "Frustum height must stay invariant");

  const firstLeft = cam.left;
  AA.snapDirectionalShadows(scene);
  assert.equal(cam.left, firstLeft, "Repeated snapping at same pose must not drift");
  assert.equal(projUpdates, 1, "Repeated snapping at same pose must not re-update projection matrix");
});

test("Full optics pipeline + EPIPHANY_AA routes 8x MSAA to RenderPass, restores Halton jitter, respects PT, and disposes with zero leaks", () => {
  const disposed = [];
  const renderPassTargets = [];
  const prevGlobalAA = globalThis.EPIPHANY_AA;
  const prevGlobalPT = globalThis.__epiphanyPathTracer;

  class Vec2 {
    constructor(x = 0, y = 0) { this.x = x; this.y = y; }
    set(x, y) { this.x = x; this.y = y; return this; }
  }
  class Vec3 {
    constructor(x = 0, y = 0, z = 0) { this.x = x; this.y = y; this.z = z; }
    set(x, y, z) { this.x = x; this.y = y; this.z = z; return this; }
  }
  class Mat4 {
    constructor() { this.elements = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]; }
    copy(m) { this.elements = m.elements.slice(); return this; }
    multiplyMatrices(a, b) { this.elements = a.elements.slice(); return this; }
    invert() { return this; }
  }
  class DepthTexture {
    constructor(w, h) { this.width = w; this.height = h; this.isDepthTexture = true; }
    dispose() { disposed.push("DepthTexture"); }
  }
  class RenderTarget {
    constructor(w, h, opts) {
      this.width = w; this.height = h; this.opts = opts || {};
      this.samples = this.opts.samples || 0;
      this.texture = { isTexture: true, isRenderTargetTexture: true };
    }
    clone() { return new RenderTarget(this.width, this.height, Object.assign({}, this.opts)); }
    setSize(w, h) { this.width = w; this.height = h; }
    dispose() { disposed.push("RT:" + this.samples); }
  }
  class ShaderMaterial {
    constructor(cfg) { this.uniforms = cfg.uniforms || {}; this.fragmentShader = cfg.fragmentShader; }
    dispose() { disposed.push("ShaderMat"); }
  }
  class MeshBasicMaterial {
    constructor(cfg) { Object.assign(this, cfg); }
    dispose() { disposed.push("BasicMat"); }
  }
  class PlaneGeometry {
    constructor(w, h) { this.w = w; this.h = h; }
    dispose() { disposed.push("PlaneGeo"); }
  }
  class OrthographicCamera { constructor() { this.position = new Vec3(); } }
  class Scene { constructor() { this.children = []; } add(o) { this.children.push(o); } }
  class Mesh { constructor(g, m) { this.geometry = g; this.material = m; } }
  class RenderPass {
    constructor(s, c) { this.scene = s; this.camera = c; this.enabled = true; this.needsSwap = false; }
    render(r, wb, rb) {
      renderPassTargets.push({ samples: rb ? rb.samples : -1, p8: this.camera.projectionMatrix.elements[8] });
    }
  }
  class ShaderPass {
    constructor(shader) {
      this.uniforms = shader.uniforms;
      this.material = { dispose() { disposed.push("ShaderPassMat"); } };
      this.enabled = true;
      this.needsSwap = true;
    }
    render() {}
  }
  class UnrealBloomPass {
    constructor(res) { this.resolution = res; this.enabled = true; this.needsSwap = false; }
    render() {}
    dispose() { disposed.push("Bloom"); }
  }
  class EffectComposer {
    constructor(r, t) {
      this.renderer = r;
      this.renderTarget1 = t;
      this.renderTarget2 = t.clone();
      this.writeBuffer = this.renderTarget1;
      this.readBuffer = this.renderTarget2;
      this.copyPass = { material: { dispose() { disposed.push("CopyPass"); } } };
      this.passes = [];
    }
    setPixelRatio(pr) { this.pr = pr; }
    setSize(w, h) { this.w = w; this.h = h; }
    addPass(p) { this.passes.push(p); }
    render() {}
  }

  const mockTHREE = {
    REVISION: "187",
    Vector2: Vec2,
    Vector3: Vec3,
    Matrix4: Mat4,
    DepthTexture,
    WebGLRenderTarget: RenderTarget,
    ShaderMaterial,
    MeshBasicMaterial,
    PlaneGeometry,
    OrthographicCamera,
    Scene,
    Mesh,
    RenderPass,
    ShaderPass,
    UnrealBloomPass,
    EffectComposer,
    ShaderChunk: {
      lights_physical_fragment: "material.roughness = min( material.roughness, 1.0 );\nmaterial.clearcoatRoughness = min( material.clearcoatRoughness, 1.0 );"
    },
    LinearMipmapLinearFilter: 1008,
    LinearFilter: 1006,
    NearestFilter: 1003,
    RGBAFormat: 1023,
    DepthFormat: 1026,
    HalfFloatType: 1016,
    UnsignedByteType: 1009,
    FloatType: 1015,
    NoColorSpace: "",
    LinearSRGBColorSpace: "srgb-linear",
    NoToneMapping: 0
  };

  let curRt = null;
  const mockRenderer = {
    capabilities: { isWebGL2: true, getMaxAnisotropy: () => 16 },
    extensions: { get: (n) => n === "EXT_color_buffer_float" },
    getContext: () => ({ MAX_SAMPLES: 0x8d57, getParameter: () => 8 }),
    shadowMap: { enabled: true },
    autoClear: true,
    toneMapping: 4,
    outputColorSpace: "srgb",
    getRenderTarget: () => curRt,
    setRenderTarget: (rt) => { curRt = rt; },
    clear: () => {},
    render: () => {}
  };

  const mockScene = { children: [], traverse() {} };
  const mockCamera = {
    near: 0.05,
    far: 50,
    fov: 55,
    aspect: 1.5,
    projectionMatrix: new Mat4(),
    matrixWorldInverse: new Mat4(),
    matrixWorld: new Mat4(),
    updateMatrixWorld() {}
  };

  try {
    globalThis.EPIPHANY_AA = AA;
    globalThis.__epiphanyPathTracer = { isEnabled: () => false };

    const pipe = LOOKDEV.createCameraOpticsPipeline({
      THREE: mockTHREE,
      renderer: mockRenderer,
      scene: mockScene,
      camera: mockCamera,
      width: 1280,
      height: 854,
      pixelRatio: 1,
      preset: "boardroom",
      photoIbl: false
    });

    assert.equal(pipe.msaaSamples, 8, "Must probe and activate 8x MSAA when hardware supports MAX_SAMPLES=8");
    assert.equal(pipe.composer.readBuffer.samples, 8, "Initial readBuffer must be the 8x MSAA target");
    assert.equal(pipe.composer.renderTarget2.samples, 0, "Ping-pong renderTarget2 must stay single-sampled");

    // Frame 0 + Frame 1: RenderPass MUST receive 8x MSAA buffer and Halton jitter must restore to 0
    pipe.render(0.016, 0.1);
    pipe.render(0.016, 0.116);
    assert.equal(renderPassTargets.length, 2);
    assert.equal(renderPassTargets[0].samples, 8, "Frame 0 RenderPass must render into 8x MSAA target");
    assert.equal(renderPassTargets[1].samples, 8, "Frame 1 RenderPass must STILL render into 8x MSAA target");
    assert.notEqual(renderPassTargets[1].p8, 0, "Frame 1 RenderPass must apply non-zero Halton sub-pixel jitter");
    assert.equal(mockCamera.projectionMatrix.elements[8], 0, "Camera projectionMatrix must be restored unjittered after render()");
    assert.equal(mockCamera.projectionMatrix.elements[9], 0, "Camera projectionMatrix Y jitter must be restored after render()");

    // Path Tracer active -> MUST bypass projection jitter cleanly
    globalThis.__epiphanyPathTracer = { isEnabled: () => true };
    pipe.render(0.016, 0.132);
    assert.equal(renderPassTargets[2].p8, 0, "Halton jitter must be disabled while Path Tracer is active");
    assert.equal(globalThis.__epiphanyAA.pathTracerActive, true);
    assert.equal(globalThis.__epiphanyAA.postAAMode, "8xMSAA+SpecAA+TAA+SMAA1x+CAS");
    assert.equal(globalThis.__epiphanyLookdev.msaaSamples, 8);
    assert.equal(globalThis.__epiphanyLookdev.specularAAInstalled, true);

    pipe.setSize(1440, 900);
    assert.equal(globalThis.__epiphanyAA.msaaSamples, 8);

    // Zero-leak idempotent disposal
    pipe.dispose();
    const afterFirst = disposed.length;
    pipe.dispose();
    assert.equal(disposed.length, afterFirst, "dispose() must be idempotent");
    // 5 AA render targets (auxPing, taaA, taaB, smaaEdge, smaaBlend) + 2 SSAO + 1 depth + 2 composer targets
    assert.ok(disposed.filter((d) => d === "RT:8").length >= 1, "Must dispose 8x MSAA renderTarget1");
    assert.ok(disposed.filter((d) => d === "RT:0").length >= 6, "Must dispose all single-sampled AA & composer targets");
    assert.ok(disposed.filter((d) => d === "ShaderMat").length >= 6, "Must dispose TAA + 3 SMAA + 2 SSAO ShaderMaterials");
  } finally {
    globalThis.EPIPHANY_AA = prevGlobalAA;
    globalThis.__epiphanyPathTracer = prevGlobalPT;
  }
});

test("build.sh bundles epiphany_aa.js cleanly, game.html loads it before epiphany_lookdev.js, and hygiene holds", () => {
  const buildSh = fs.readFileSync(path.join(ROOT, "build.sh"), "utf8");
  const gameHtml = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
  const aaSrc = fs.readFileSync(path.join(ROOT, "epiphany_aa.js"), "utf8");
  const distAaPath = path.join(ROOT, "dist", "epiphany_aa.js");

  assert.ok(buildSh.includes("epiphany_aa.js"), "build.sh must bundle epiphany_aa.js");
  const aaIdx = gameHtml.indexOf('<script src="epiphany_aa.js"></script>');
  const ldIdx = gameHtml.indexOf('<script src="epiphany_lookdev.js"></script>');
  assert.ok(aaIdx !== -1 && ldIdx !== -1 && aaIdx < ldIdx, "game.html must load epiphany_aa.js before epiphany_lookdev.js");
  assert.ok(!aaSrc.includes("\u2014"), "epiphany_aa.js must contain zero em dashes");
  assert.ok(!aaSrc.includes("border-left:"), "epiphany_aa.js must contain zero border-left stripes");
  if (fs.existsSync(distAaPath)) {
    assert.ok(fs.statSync(distAaPath).size <= 35 * 1024, "dist/epiphany_aa.js must stay <= 35 KiB");
  }
});

test("installCrispTransmission samples clear glass at LOD 0 and stays idempotent", () => {
  const T = { ShaderChunk: { transmission_pars_fragment: "float lod = 1.0;\n\t\treturn textureBicubic( transmissionSamplerMap, fragCoord.xy, lod );" } };
  assert.equal(AA.installCrispTransmission(T), true);
  const patched = T.ShaderChunk.transmission_pars_fragment;
  assert.ok(patched.includes(AA.CRISP_TRANSMISSION_MARKER));
  assert.match(patched, /if \( lod < 1\.0 \)[\s\S]*textureLod\( transmissionSamplerMap, fragCoord\.xy, 0\.0 \)/, "Low-roughness glass must read the frame behind it at LOD 0");
  assert.ok(patched.trimEnd().endsWith("return textureBicubic( transmissionSamplerMap, fragCoord.xy, lod );"), "Rough glass must keep three's bicubic mip blur");
  assert.equal(AA.installCrispTransmission(T), true);
  assert.equal(T.ShaderChunk.transmission_pars_fragment, patched, "Second call must not patch twice");
  assert.equal(AA.installCrispTransmission({ ShaderChunk: { transmission_pars_fragment: "void main() {}" } }), false, "Unknown chunk text must be left alone");
});

test("auditSceneTextures tags readable surfaces for the sharp-map LOD bias once, by name or opt-in, and skips stains and unmapped materials", () => {
  const mk = (name, extra) => Object.assign({ name: name, userData: {}, map: { image: { width: 512, height: 512 }, userData: {} }, needsUpdate: false }, extra || {});
  const dial = mk("Mat_Dyno_Gauge_Dial");
  const brick = mk("Mat_CMU_Cinderblock");
  const stain = mk("Mat_Oil_Stain_Decal");
  const optIn = mk("", { userData: { readable: true } });
  const byMesh = mk("");
  const noMap = { name: "Mat_Label_Blank", userData: {} };
  const nodes = [{ material: dial }, { material: [brick, stain] }, { material: optIn }, { name: "placards_loto", material: byMesh }, { material: noMap }];
  const scene = { traverse(fn) { nodes.forEach(fn); } };
  const renderer = { capabilities: { isWebGL2: true, getMaxAnisotropy: () => 16 } };
  const mockTHREE = { LinearMipmapLinearFilter: 1008, LinearFilter: 1006 };

  const res = AA.auditSceneTextures(scene, renderer, mockTHREE);
  assert.equal(res.readableTagged, 3);
  for (const m of [dial, optIn, byMesh]) {
    assert.equal(m.defines[AA.SHARP_MAP_DEFINE], "-1.0");
    assert.equal(m.needsUpdate, true, "A newly tagged material must recompile");
  }
  for (const m of [brick, stain, noMap]) assert.equal(m.defines, undefined);

  dial.needsUpdate = false;
  assert.equal(AA.auditSceneTextures(scene, renderer, mockTHREE).readableTagged, 0, "Later audits must not retag or recompile");
  assert.equal(dial.needsUpdate, false);
});

test("installSharpMapBias guards the biased color and emissive lookups behind the material define", () => {
  const T = { ShaderChunk: {
    map_fragment: "#ifdef USE_MAP\n\tvec4 sampledDiffuseColor = texture2D( map, vMapUv );\n#endif",
    emissivemap_fragment: "#ifdef USE_EMISSIVEMAP\n\tvec4 emissiveColor = texture2D( emissiveMap, vEmissiveMapUv );\n#endif"
  } };
  assert.equal(AA.installSharpMapBias(T), true);
  const map1 = T.ShaderChunk.map_fragment;
  assert.match(map1, /#ifdef EPIPHANY_SHARP_MAP\s+vec4 sampledDiffuseColor = texture2D\( map, vMapUv, EPIPHANY_SHARP_MAP \);\s+#else\s+vec4 sampledDiffuseColor = texture2D\( map, vMapUv \);\s+#endif/);
  assert.match(T.ShaderChunk.emissivemap_fragment, /texture2D\( emissiveMap, vEmissiveMapUv, EPIPHANY_SHARP_MAP \)/);
  AA.installSharpMapBias(T);
  assert.equal(T.ShaderChunk.map_fragment, map1, "Second call must not patch twice");
});
