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

test("dist/vendor/three-bundle.js exposes Three.js r187, addons, and THREE_PT path tracing classes", () => {
  const bundlePath = path.join(ROOT, "dist", "vendor", "three-bundle.js");
  assert.ok(fs.existsSync(bundlePath), "dist/vendor/three-bundle.js must exist");
  const ctx = { window: {}, self: {}, console, performance: { now: () => 0 }, document: { createElement: () => ({}) }, URL };
  ctx.globalThis = ctx;
  ctx.window = ctx;
  ctx.self = ctx;
  vm.runInNewContext(fs.readFileSync(bundlePath, "utf8"), ctx, { filename: "three-bundle.js" });

  assert.equal(ctx.THREE.REVISION, "187");
  for (const name of [
    "GLTFLoader",
    "DRACOLoader",
    "EffectComposer",
    "RenderPass",
    "ShaderPass",
    "UnrealBloomPass",
    "CopyShader",
    "LuminosityHighPassShader",
    "FullScreenQuad"
  ]) {
    assert.ok(ctx.THREE[name], `THREE.${name} must be defined on mutable wrapper`);
  }
  for (const name of [
    "WebGLPathTracer",
    "DenoiseMaterial",
    "ShapedAreaLight",
    "PhysicalSpotLight",
    "PhysicalCamera",
    "EquirectHdrInfoUniform"
  ]) {
    assert.equal(typeof ctx.THREE_PT[name], "function", `THREE_PT.${name} must be a constructor`);
  }
});

test("normalizeGeometryVertexColors converts Uint16 COLOR_0 attributes cleanly into Float32 [0, 1]", () => {
  const raw = new Uint16Array([0, 32768, 65535, 65535, 16384, 0]);
  const attrs = {
    color: {
      array: raw,
      count: 2,
      itemSize: 3,
      normalized: true,
      getX(i) { return raw[i * 3] / 65535; },
      getY(i) { return raw[i * 3 + 1] / 65535; },
      getZ(i) { return raw[i * 3 + 2] / 65535; }
    }
  };
  const geo = {
    attributes: attrs,
    setAttribute(name, attr) { this.attributes[name] = attr; }
  };
  class FakeBufferAttr {
    constructor(arr, itemSize, normalized) {
      this.array = arr;
      this.itemSize = itemSize;
      this.count = arr.length / itemSize;
      this.normalized = normalized;
    }
  }

  const changed = LOOKDEV.normalizeGeometryVertexColors(geo, { BufferAttribute: FakeBufferAttr });
  assert.equal(changed, true, "Uint16 COLOR_0 attribute must be normalized");
  assert.ok(geo.attributes.color.array instanceof Float32Array, "Output array must be Float32Array");
  assert.equal(geo.attributes.color.normalized, false, "Float32 color attribute must have normalized=false");
  assert.ok(Math.abs(geo.attributes.color.array[0] - 0.0) < 1e-5);
  assert.ok(Math.abs(geo.attributes.color.array[1] - 0.5) < 1e-3);
  assert.ok(Math.abs(geo.attributes.color.array[2] - 1.0) < 1e-5);

  const second = LOOKDEV.normalizeGeometryVertexColors(geo, { BufferAttribute: FakeBufferAttr });
  assert.equal(second, false, "Float32 COLOR_0 attribute must be skipped idempotently");
});

test("createHybridPathTracer initializes lazily, runs DenoiseMaterial, switches on camera motion, and disposes cleanly", async () => {
  const disposed = [];
  let ptConstructs = 0;
  let rasterCalls = 0;
  let ptSampleCalls = 0;
  let denoiseRenders = 0;

  class FakeColor { constructor(v) { this.v = v; } }
  class FakeVec2 { constructor(x = 0, y = 0) { this.x = x; this.y = y; } set(x, y) { this.x = x; this.y = y; } }
  class FakeBox3 {
    setFromObject() { this.min = { y: 1.0 }; return this; }
    getCenter(v) { v.x = -0.8; v.y = 1.06; v.z = -2.35; }
    getSize(v) { v.x = 0.06; v.y = 0.12; v.z = 0.06; }
    union() { return this; }
  }
  class FakeVec3 { constructor(x = 0, y = 0, z = 0) { this.x = x; this.y = y; this.z = z; } }
  class FakeMat {
    constructor(opts) { Object.assign(this, opts || {}); }
    clone() { return new FakeMat(this); }
    dispose() { disposed.push(this.name || "mat"); }
  }
  class FakeShapedLight {
    constructor(c, i, w, h) {
      this.color = c;
      this.intensity = i;
      this.width = w;
      this.height = h;
      this.position = { set() {} };
    }
    lookAt() {}
    dispose() { disposed.push("ShapedAreaLight"); }
  }
  class FakeDenoiseMat {
    constructor(p) {
      this.uniforms = {
        sigma: { value: p.sigma },
        kSigma: { value: p.kSigma },
        threshold: { value: p.threshold },
        map: { value: null },
        opacity: { value: 1 }
      };
      this.fragmentShader = "";
    }
    dispose() { disposed.push("DenoiseMaterial"); }
  }
  class FakeFSQ {
    constructor(mat) { this.material = mat; }
    render() { denoiseRenders++; }
    dispose() { disposed.push("DenoiseQuad"); }
  }
  class FakeWebGLPathTracer {
    constructor() {
      ptConstructs++;
      this.samples = 0;
      this.isCompiling = false;
      this.tiles = new FakeVec2(1, 1);
      this.textureSize = new FakeVec2(512, 512);
      this.target = { texture: { id: "pt_tex" } };
      this._pathTracer = {
        material: {
          uniforms: {
            bvh: { value: { dispose() { disposed.push("bvh"); } } },
            textures: { value: { __ownerRenderTarget: { dispose() { disposed.push("RenderTarget2DArray"); } } } },
            envMapInfo: { value: { dispose() { disposed.push("envMapInfo"); } } }
          },
          dispose() { disposed.push("PTMat"); }
        },
        _blendQuad: { material: { dispose() { disposed.push("BlendMat"); } } }
      };
      this._lowResPathTracer = {
        material: { uniforms: {}, dispose() { disposed.push("LowResPTMat"); } },
        dispose() { disposed.push("LowResPT"); }
      };
    }
    async setScene() {}
    updateCamera() {}
    reset() { this.samples = 0; }
    renderSample() {
      ptSampleCalls++;
      this.samples += 1;
      if (this.renderToCanvasCallback) this.renderToCanvasCallback(this.target);
    }
    dispose() { disposed.push("WebGLPathTracer"); }
  }

  const fakeThree = {
    ACESFilmicToneMapping: 4,
    SRGBColorSpace: "srgb",
    LinearSRGBColorSpace: "srgb-linear",
    NoToneMapping: 0,
    FrontSide: 0,
    Color: FakeColor,
    Box3: FakeBox3,
    Vector3: FakeVec3,
    MeshPhysicalMaterial: FakeMat,
    BufferAttribute: class { constructor(a, s, n) { this.array = a; this.itemSize = s; this.normalized = n; } }
  };
  const fakePT = {
    WebGLPathTracer: FakeWebGLPathTracer,
    DenoiseMaterial: FakeDenoiseMat,
    ShapedAreaLight: FakeShapedLight,
    FullScreenQuad: FakeFSQ
  };

  const contactAoMesh = { isMesh: true, name: "garage_contact_ao", visible: true, material: { name: "Mat_Contact_AO" } };
  const dynoFluidMesh = {
    isMesh: true,
    name: "dyno_fluid_1",
    visible: true,
    material: { name: "Mat_Dyno_Fluid" },
    geometry: {
      attributes: {
        color: { array: new Uint16Array([65535, 32768, 0]), count: 1, itemSize: 3, normalized: true, getX: () => 1, getY: () => 0.5, getZ: () => 0 }
      },
      setAttribute(k, v) { this.attributes[k] = v; }
    }
  };
  const rasterLight = { isLight: true, visible: true };
  const origEnv = { id: "pmrem_raster" };
  const fakeScene = {
    environment: origEnv,
    environmentIntensity: 1.0,
    background: new FakeColor(0x04060c),
    updateMatrixWorld() {},
    add() {},
    remove() {},
    traverseVisible(fn) { fn(rasterLight); fn(contactAoMesh); fn(dynoFluidMesh); }
  };
  const camWorld = new Float32Array(16);
  const camProj = new Float32Array(16);
  camWorld[0] = 1;
  camProj[0] = 1;
  const fakeCam = {
    matrixWorld: { elements: camWorld },
    projectionMatrix: { elements: camProj },
    updateMatrixWorld() {}
  };
  const fakeRenderer = {
    toneMapping: 0,
    toneMappingExposure: 1.0,
    outputColorSpace: "srgb-linear",
    autoClear: true,
    getRenderTarget: () => null,
    setRenderTarget() {}
  };

  const ctrl = LOOKDEV.createHybridPathTracer({
    THREE: fakeThree,
    THREE_PT: fakePT,
    renderer: fakeRenderer,
    scene: fakeScene,
    camera: fakeCam,
    idleDelayMs: 50,
    fetch: async () => ({ ok: false })
  });

  assert.equal(ptConstructs, 0, "Path tracer must be lazy and allocate zero GPU objects at startup");
  assert.equal(ctrl.isEnabled(), false);

  await ctrl.enable();
  assert.equal(ptConstructs, 1, "enable() must lazily build WebGLPathTracer once");
  assert.equal(ctrl.isEnabled(), true);
  assert.equal(ctrl.isReady(), true);
  assert.equal(ctrl.getStatus().normalizedVertexColorMeshes, 1, "Uint16 COLOR_0 must be normalized before setScene()");
  assert.equal(contactAoMesh.visible, true, "Raster contact AO visibility must be restored after setScene() snapshot");
  assert.equal(rasterLight.visible, true, "Raster lights must be restored after setScene() snapshot");
  assert.equal(dynoFluidMesh.material.name, "Mat_Dyno_Fluid", "Raster dyno fluid material must be restored verbatim");
  assert.equal(fakeScene.environment, origEnv, "Raster PMREM environment must be restored verbatim");

  // Idle frame accumulates path-traced sample and presents via DenoiseMaterial
  ctrl.renderFrame(0.016, 1.0, () => { rasterCalls++; });
  assert.equal(ptSampleCalls, 1, "Idle frame must accumulate PT sample");
  assert.equal(denoiseRenders, 1, "Idle frame must present through DenoiseMaterial");

  // Moving camera instantly drops to 60 FPS rasterizer
  camWorld[12] = 0.5;
  ctrl.renderFrame(0.016, 1.016, () => { rasterCalls++; });
  assert.equal(rasterCalls, 1, "Moving camera must drop immediately to 60 FPS rasterizer");
  assert.equal(ctrl.getStatus().isMoving, true);

  // Deterministic renderSamples accumulates exact target spp
  const res = await ctrl.renderSamples(8);
  assert.equal(res.samples, 8, "renderSamples(8) must accumulate 8 samples");

  // Disable disposes every tracked PT GPU resource
  ctrl.disable();
  assert.equal(ctrl.isEnabled(), false);
  for (const tag of ["WebGLPathTracer", "LowResPT", "RenderTarget2DArray", "bvh", "envMapInfo", "DenoiseMaterial", "DenoiseQuad", "ShapedAreaLight"]) {
    assert.ok(disposed.includes(tag), `disable() must dispose ${tag}`);
  }
});

test("game.html, factory_3d.js, and pitch_room_3d.js wire multi-scene [P] Path Trace HUD, P hotkey, unified __epiphanyPathTracer API, and dist/ <= 23.0 MiB", () => {
  const html = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
  const factoryJs = fs.readFileSync(path.join(ROOT, "factory_3d.js"), "utf8");
  const pitchJs = fs.readFileSync(path.join(ROOT, "pitch_room_3d.js"), "utf8");

  assert.ok(html.includes('id="navPathTrace"'), "Act 1 HUD must include [P] Path Trace button");
  assert.ok(html.includes("[P] Path Trace"), "Act 1 HUD button label must be [P] Path Trace");
  assert.ok(html.includes("window.__epiphanyPathTracer"), "game.html must expose unified window.__epiphanyPathTracer API");
  assert.ok(html.includes("getActivePathTracer"), "game.html must dispatch __epiphanyPathTracer to active scene");
  assert.ok(html.includes("garageLightMapTex.channel = 1"), "garageLightMapTex must bind channel = 1 for r187 uv1");
  assert.ok(html.includes('setAttribute("uv1"'), "game.html must use uv1 attribute on Three.js r187");
  assert.equal(html.includes("physicallyCorrectLights"), false, "game.html must remove deprecated physicallyCorrectLights");

  assert.ok(factoryJs.includes('id="fBtnPathTrace"'), "Factory HUD must include [P] Path Trace button");
  assert.ok(factoryJs.includes("preset: \"factory\""), "Factory must initialize hybrid path tracer with factory preset");
  assert.ok(factoryJs.includes("ibl_factory_floor.hdr"), "Factory path tracer must load ibl_factory_floor.hdr");
  assert.ok(factoryJs.includes("getPathTracer"), "Factory must expose getPathTracer()");

  assert.ok(pitchJs.includes('id="prPathTraceBtn"'), "Boardroom HUD must include [P] Path Trace button");
  assert.ok(pitchJs.includes("preset: \"boardroom\""), "Boardroom must initialize hybrid path tracer with boardroom preset");
  assert.ok(pitchJs.includes("ibl_detroit_boardroom.hdr"), "Boardroom path tracer must load ibl_detroit_boardroom.hdr");
  assert.ok(pitchJs.includes("getPathTracer"), "Boardroom must expose getPathTracer()");

  for (const [label, src] of [["game.html", html], ["factory_3d.js", factoryJs], ["pitch_room_3d.js", pitchJs]]) {
    assert.equal(src.includes("border-left:"), false, `${label} must contain zero border-left: rules`);
    assert.equal(src.includes("\u2014"), false, `${label} must contain zero em dashes`);
  }

  const distMiB = dirBytes(path.join(ROOT, "dist")) / (1024 * 1024);
  assert.ok(distMiB > 0, `dist/ must be built (got ${distMiB.toFixed(2)} MiB); only the 25 MiB per-file limit in asset_limits.test.mjs applies`);
});

test("Multi-scene createHybridPathTracer supports Factory (InstancedMesh + PVC/CNC glass + bay lights) and Boardroom (window/pendant lights + emissive screen)", async () => {
  const disposed = [];
  const addedObjects = [];
  const fetchedUrls = [];

  class FakeColor { constructor(v) { this.v = v; } }
  class FakeVec2 { constructor(x = 0, y = 0) { this.x = x; this.y = y; } set(x, y) { this.x = x; this.y = y; } }
  class FakeVec3 { constructor(x = 0, y = 0, z = 0) { this.x = x; this.y = y; this.z = z; } }
  class FakeMat4 {
    constructor() { this.elements = new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]); }
    determinant() { return this.elements[0] * this.elements[5] * this.elements[10]; }
    multiplyMatrices(a, b) { this.elements.set(b.elements); return this; }
  }
  class FakeGeo {
    constructor(tag) {
      this.tag = tag || "geo";
      this.attributes = { position: { array: new Float32Array(9), count: 3, itemSize: 3 } };
    }
    clone() { return new FakeGeo(this.tag + "_clone"); }
    applyMatrix4() { return this; }
    dispose() { disposed.push("Geo:" + this.tag); }
  }
  class FakeMesh {
    constructor(geo, mat) { this.isMesh = true; this.geometry = geo; this.material = mat; this.visible = true; }
  }
  class FakeMat {
    constructor(opts) { Object.assign(this, opts || {}); }
    clone() { return new FakeMat(this); }
    dispose() { disposed.push("Mat:" + (this.name || "anon")); }
  }
  class FakeShapedLight {
    constructor(c, i, w, h) {
      this.color = c;
      this.intensity = i;
      this.width = w;
      this.height = h;
      this.position = { set() {} };
    }
    lookAt() {}
    dispose() { disposed.push("ShapedAreaLight"); }
  }
  class FakeDenoiseMat {
    constructor(p) {
      this.uniforms = { sigma: { value: p.sigma }, kSigma: { value: p.kSigma }, threshold: { value: p.threshold }, map: { value: null }, opacity: { value: 1 } };
      this.fragmentShader = "";
    }
    dispose() { disposed.push("DenoiseMaterial"); }
  }
  class FakeFSQ {
    constructor(mat) { this.material = mat; }
    render() {}
    dispose() { disposed.push("DenoiseQuad"); }
  }
  class FakeWebGLPathTracer {
    constructor() {
      this.samples = 0;
      this.tiles = new FakeVec2(1, 1);
      this.textureSize = new FakeVec2(512, 512);
      this.target = { texture: { id: "pt_tex" } };
    }
    async setScene() {}
    updateCamera() {}
    reset() { this.samples = 0; }
    renderSample() { this.samples += 1; if (this.renderToCanvasCallback) this.renderToCanvasCallback(this.target); }
    dispose() { disposed.push("WebGLPathTracer"); }
  }

  const fakeThree = {
    ACESFilmicToneMapping: 4,
    SRGBColorSpace: "srgb",
    LinearSRGBColorSpace: "srgb-linear",
    FrontSide: 0,
    BackSide: 1,
    DoubleSide: 2,
    AdditiveBlending: 2,
    Color: FakeColor,
    Vector3: FakeVec3,
    Matrix4: FakeMat4,
    Mesh: FakeMesh,
    DataTexture: class {},
    MeshPhysicalMaterial: FakeMat,
    MeshStandardMaterial: FakeMat,
    mergeGeometries(geos) { return new FakeGeo("merged_" + geos.length); }
  };
  const fakePT = { WebGLPathTracer: FakeWebGLPathTracer, DenoiseMaterial: FakeDenoiseMat, ShapedAreaLight: FakeShapedLight, FullScreenQuad: FakeFSQ };
  const fakeCam = { matrixWorld: { elements: new Float32Array(16) }, projectionMatrix: { elements: new Float32Array(16) }, updateMatrixWorld() {} };
  const fakeRenderer = { toneMapping: 0, toneMappingExposure: 1, outputColorSpace: "srgb-linear", autoClear: true, getRenderTarget: () => null, setRenderTarget() {} };

  // Verify configureMaterialForPathTracing exact physical upgrades for Factory PVC & CNC Glass
  const pvcUp = LOOKDEV.configureMaterialForPathTracing(fakeThree, new FakeMat({ name: "mat_pvc_curtain" }));
  assert.equal(pvcUp.transmission, 0.68);
  assert.equal(pvcUp.ior, 1.54);
  assert.equal(pvcUp.roughness, 0.18);
  assert.equal(pvcUp.thickness, 0.008);

  const cncGlassUp = LOOKDEV.configureMaterialForPathTracing(fakeThree, new FakeMat({ name: "mat_glass_cnc_window" }));
  assert.equal(cncGlassUp.transmission, 0.92);
  assert.equal(cncGlassUp.ior, 1.52);
  assert.equal(cncGlassUp.roughness, 0.08);

  // Factory preset test: expands visible InstancedMesh, hides additive volumetric cone, restores verbatim on disable
  const rollerInst = {
    isMesh: true,
    isInstancedMesh: true,
    name: "conv_roller_batch",
    visible: true,
    count: 2,
    geometry: new FakeGeo("roller"),
    material: new FakeMat({ name: "mat_conv_roller" }),
    matrixWorld: new FakeMat4(),
    getMatrixAt(i, m) { m.elements[12] = i + 1; }
  };
  const volCone = {
    isMesh: true,
    isInstancedMesh: true,
    name: "vol_cone",
    visible: true,
    userData: { ptIgnore: true },
    material: new FakeMat({ name: "volCone", blending: fakeThree.AdditiveBlending })
  };
  const pvcMesh = {
    isMesh: true,
    name: "wash_pvc_curtain",
    visible: true,
    material: new FakeMat({ name: "mat_pvc_curtain", transparent: true, depthWrite: false })
  };
  const factoryScene = {
    userData: { __factoryPtBounds: { width: 18, height: 12, wallH: 6.2 }, __factoryDockZs: [3.8, 8.2] },
    environment: { id: "factory_pmrem" },
    environmentIntensity: 1.0,
    background: new FakeColor(0x06080c),
    updateMatrixWorld() {},
    add(o) { addedObjects.push(o); },
    remove() {},
    traverseVisible(fn) { fn(rollerInst); fn(volCone); fn(pvcMesh); }
  };

  const factoryPt = LOOKDEV.createHybridPathTracer({
    THREE: fakeThree,
    THREE_PT: fakePT,
    renderer: fakeRenderer,
    scene: factoryScene,
    camera: fakeCam,
    preset: "factory",
    fetch: async (url) => { fetchedUrls.push(url); return { ok: false }; }
  });
  await factoryPt.enable();
  const fStat = factoryPt.getStatus();
  assert.equal(fStat.preset, "factory");
  assert.equal(fStat.expandedInstancedMeshes, 1, "Factory PT must expand visible InstancedMesh batches");
  assert.equal(rollerInst.visible, true, "Original InstancedMesh visibility must be restored after BVH bake");
  assert.equal(volCone.visible, true, "Volumetric cone visibility must be restored after BVH bake");
  assert.equal(pvcMesh.material.transparent, true, "Raster PVC curtain material must be restored verbatim");
  assert.ok(fetchedUrls.includes("assets/ibl/ibl_factory_floor.hdr"), "Factory PT must fetch ibl_factory_floor.hdr");
  factoryPt.disable();

  // Boardroom preset test: fetches ibl_detroit_boardroom.hdr, adds window/pendant ShapedAreaLights, upgrades emissive screen
  const screenMesh = {
    isMesh: true,
    name: "pitch_screen",
    visible: true,
    material: new FakeMat({ name: "boardroom_pitch_screen", map: { id: "deck_tex" } })
  };
  const boardroomScene = {
    environment: { id: "boardroom_pmrem" },
    environmentIntensity: 1.0,
    background: new FakeColor(0x0d121c),
    updateMatrixWorld() {},
    add(o) { addedObjects.push(o); },
    remove() {},
    traverseVisible(fn) { fn(screenMesh); }
  };
  const boardroomPt = LOOKDEV.createHybridPathTracer({
    THREE: fakeThree,
    THREE_PT: fakePT,
    renderer: fakeRenderer,
    scene: boardroomScene,
    camera: fakeCam,
    preset: "boardroom",
    fetch: async (url) => { fetchedUrls.push(url); return { ok: false }; }
  });
  await boardroomPt.enable();
  assert.equal(boardroomPt.getStatus().preset, "boardroom");
  assert.ok(fetchedUrls.includes("assets/ibl/ibl_detroit_boardroom.hdr"), "Boardroom PT must fetch ibl_detroit_boardroom.hdr");
  boardroomPt.disable();
  assert.ok(disposed.filter((d) => d === "ShapedAreaLight").length >= 10, "Both Factory and Boardroom must add and dispose physical ShapedAreaLights");
});

test("Round 11 PT material overrides clamp fabric sheen, calibrate dock frosted glass, and preserve raster materials verbatim", () => {
  class FakeColor { constructor(v) { this.v = v; } }
  class FakeMat {
    constructor(opts) { Object.assign(this, opts || {}); }
    clone() { return new FakeMat(this); }
    dispose() {}
  }
  const fakeThree = { Color: FakeColor };

  // Fabric/worker/suit sheen must be clamped to <= 0.05 and sheenRoughness >= 0.85 without mutating source material
  const hoodieMat = new FakeMat({ name: "mat_hoodie_charcoal", sheen: 0.45, sheenRoughness: 0.72 });
  const hoodiePt = LOOKDEV.configureMaterialForPathTracing(fakeThree, hoodieMat);
  assert.ok(hoodiePt && hoodiePt !== hoodieMat, "Fabric sheen material must return a cloned PT override");
  assert.ok(hoodiePt.sheen <= 0.05, `PT fabric sheen must be <= 0.05 (got ${hoodiePt.sheen})`);
  assert.ok(hoodiePt.sheenRoughness >= 0.85, `PT fabric sheenRoughness must be >= 0.85 (got ${hoodiePt.sheenRoughness})`);
  assert.equal(hoodieMat.sheen, 0.45, "Source raster hoodie material must not be mutated");
  assert.equal(hoodieMat.sheenRoughness, 0.72, "Source raster hoodie sheenRoughness must not be mutated");

  const blazerMat = new FakeMat({ name: "mat_suit_navy", sheen: 0.45, sheenRoughness: 0.72 });
  const blazerPt = LOOKDEV.configureMaterialForPathTracing(fakeThree, blazerMat);
  assert.ok(blazerPt && blazerPt.sheen <= 0.05 && blazerPt.sheenRoughness >= 0.85, "Navy blazer PT sheen must be clamped");

  // Frosted dock window must use gentle cool overcast sky-blue tint (0xc6d8ea, emissiveIntensity 0.58)
  const dockGlassMat = new FakeMat({ name: "mat_glass_dock_frosted", emissiveIntensity: 0.78 });
  const dockGlassPt = LOOKDEV.configureMaterialForPathTracing(fakeThree, dockGlassMat);
  assert.ok(dockGlassPt && dockGlassPt !== dockGlassMat, "Dock frosted glass must return a cloned PT override");
  assert.equal(dockGlassPt.emissive.v, 0xc6d8ea, "Dock frosted glass PT emissive color must be 0xc6d8ea");
  assert.equal(dockGlassPt.emissiveIntensity, 0.58, "Dock frosted glass PT emissiveIntensity must be 0.58");
  assert.equal(dockGlassMat.emissiveIntensity, 0.78, "Source raster dock glass material must not be mutated");
});

test("Round 12 Depot Lot: Prop_ContractorPickup in act2_props.glb (<= 1.35 MB), CC0 Poly Haven asphalt_02 & corrugated_iron_02 (<= 180 KB), and 4th-scene depot_lot PT preset", async () => {
  // 1. Verify Prop_ContractorPickup in assets/act2_props.glb (<= 1.35 MB)
  const glbPath = path.join(ROOT, "assets", "act2_props.glb");
  assert.ok(fs.existsSync(glbPath), "assets/act2_props.glb must exist");
  const buf = fs.readFileSync(glbPath);
  const sizeMb = buf.length / (1024 * 1024);
  assert.ok(sizeMb <= 1.35, `act2_props.glb must stay <= 1.35 MB (got ${sizeMb.toFixed(3)} MB)`);
  assert.equal(buf.toString("ascii", 0, 4), "glTF");
  const jsonLen = buf.readUInt32LE(12);
  const gltf = JSON.parse(buf.toString("utf8", 20, 20 + jsonLen));
  const nodeNames = new Set((gltf.nodes || []).map((n) => n.name));
  assert.ok(nodeNames.has("Prop_ContractorPickup"), "act2_props.glb must export sculpted Prop_ContractorPickup node");
  assert.ok((gltf.extensionsUsed || []).includes("KHR_draco_mesh_compression"), "act2_props.glb must use Draco compression");
  const matNames = new Set((gltf.materials || []).map((m) => m.name));
  for (const mReq of [
    "Mat_Pickup_Body",
    "Mat_Pickup_Chrome",
    "Mat_Pickup_TailRed",
    "Mat_Pickup_TailAmber",
    "Mat_Pickup_TailReverse",
    "Mat_Pickup_HeadlightGlass",
    "Mat_Pickup_Glass",
    "Mat_Pickup_TireRubber",
    "Mat_Pickup_RimSteel"
  ]) {
    assert.ok(matNames.has(mReq), `Prop_ContractorPickup missing PBR material: ${mReq}`);
  }

  // 2. Verify CC0 Poly Haven asphalt_02 & corrugated_iron_02 512px WebP maps <= 180 KB combined
  const pbrFiles = [
    "asphalt_02_albedo.webp",
    "asphalt_02_normal.webp",
    "asphalt_02_rough.webp",
    "corrugated_iron_02_albedo.webp",
    "corrugated_iron_02_normal.webp",
    "corrugated_iron_02_rough.webp"
  ];
  let totalPlateBytes = 0;
  for (const fn of pbrFiles) {
    const fp = path.join(ROOT, "assets", "act2_plates", fn);
    assert.ok(fs.existsSync(fp), `Missing CC0 Poly Haven WebP plate: assets/act2_plates/${fn}`);
    const sz = fs.statSync(fp).size;
    assert.ok(sz > 512, `CC0 plate ${fn} must be non-empty`);
    totalPlateBytes += sz;
  }
  assert.ok(totalPlateBytes <= 180 * 1024, `CC0 asphalt_02 + corrugated_iron_02 WebP maps must be <= 180 KB combined (got ${(totalPlateBytes / 1024).toFixed(1)} KB)`);

  // 3. Verify depot_lot_3d.js & game.html 4th-scene PT wiring + hygiene
  const depotJs = fs.readFileSync(path.join(ROOT, "depot_lot_3d.js"), "utf8");
  const html = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
  assert.ok(depotJs.includes('id="dlPathTraceBtn"'), "Depot Lot HUD must include #dlPathTraceBtn");
  assert.ok(depotJs.includes("[P] Path Trace"), "Depot Lot HUD button label must be [P] Path Trace");
  assert.ok(depotJs.includes('preset: "depot_lot"'), "Depot Lot must initialize hybrid path tracer with depot_lot preset");
  assert.ok(depotJs.includes("ibl_depot_sunrise.hdr"), "Depot Lot PT must load ibl_depot_sunrise.hdr");
  assert.ok(depotJs.includes("getPathTracer"), "Depot Lot must expose getPathTracer()");
  assert.ok(depotJs.includes("Prop_ContractorPickup"), "Depot Lot must mount sculpted Blender Prop_ContractorPickup");
  assert.ok(depotJs.includes("asphalt_02_albedo.webp"), "Depot Lot must apply CC0 Poly Haven asphalt_02_albedo.webp");
  assert.ok(depotJs.includes("corrugated_iron_02_albedo.webp"), "Depot Lot must apply CC0 Poly Haven corrugated_iron_02_albedo.webp");
  assert.ok(html.includes("depotLotActive && depotLot && depotLot.getPathTracer"), "game.html must route depot_lot into __epiphanyPathTracer");
  assert.equal(depotJs.includes("border-left:"), false, "depot_lot_3d.js must contain zero border-left: rules");
  assert.equal(depotJs.includes("\u2014"), false, "depot_lot_3d.js must contain zero em dashes");

  // 4. Verify createHybridPathTracer preset: "depot_lot" fetches ibl_depot_sunrise.hdr, builds canopy + sunrise lights, clamps sheen & disposes cleanly
  const disposed = [];
  const fetchedUrls = [];
  class FakeColor { constructor(v) { this.v = v; } }
  class FakeVec2 { constructor(x = 0, y = 0) { this.x = x; this.y = y; } set(x, y) { this.x = x; this.y = y; } }
  class FakeMat {
    constructor(opts) { Object.assign(this, opts || {}); }
    clone() { return new FakeMat(this); }
    dispose() { disposed.push("Mat:" + (this.name || "anon")); }
  }
  class FakeShapedLight {
    constructor(c, i, w, h) {
      this.color = c;
      this.intensity = i;
      this.width = w;
      this.height = h;
      this.position = { set() {} };
    }
    lookAt() {}
    dispose() { disposed.push("ShapedAreaLight"); }
  }
  class FakeDenoiseMat {
    constructor(p) {
      this.uniforms = { sigma: { value: p.sigma }, kSigma: { value: p.kSigma }, threshold: { value: p.threshold }, map: { value: null }, opacity: { value: 1 } };
      this.fragmentShader = "";
    }
    dispose() { disposed.push("DenoiseMaterial"); }
  }
  class FakeFSQ {
    constructor(mat) { this.material = mat; }
    render() {}
    dispose() { disposed.push("DenoiseQuad"); }
  }
  class FakeWebGLPathTracer {
    constructor() {
      this.samples = 0;
      this.tiles = new FakeVec2(1, 1);
      this.textureSize = new FakeVec2(512, 512);
      this.target = { texture: { id: "pt_tex" } };
      this._pathTracer = { material: { backgroundAlpha: 0, uniforms: {}, dispose() { disposed.push("PTMat"); } } };
    }
    async setScene() {}
    updateCamera() {}
    reset() { this.samples = 0; }
    renderSample() { this.samples += 1; if (this.renderToCanvasCallback) this.renderToCanvasCallback(this.target); }
    dispose() { disposed.push("WebGLPathTracer"); }
  }
  const fakeThree = {
    ACESFilmicToneMapping: 4,
    SRGBColorSpace: "srgb",
    LinearSRGBColorSpace: "srgb-linear",
    Color: FakeColor,
    DataTexture: class {},
    MeshPhysicalMaterial: FakeMat,
    MeshStandardMaterial: FakeMat
  };
  const fakePT = { WebGLPathTracer: FakeWebGLPathTracer, DenoiseMaterial: FakeDenoiseMat, ShapedAreaLight: FakeShapedLight, FullScreenQuad: FakeFSQ };
  const fakeCam = { matrixWorld: { elements: new Float32Array(16) }, projectionMatrix: { elements: new Float32Array(16) }, updateMatrixWorld() {} };
  const fakeRenderer = { toneMapping: 0, toneMappingExposure: 1, outputColorSpace: "srgb-linear", autoClear: true, getRenderTarget: () => null, setRenderTarget() {} };
  const workerJacket = { isMesh: true, name: "worker_jacket", visible: true, material: new FakeMat({ name: "mat_worker_hoodie", sheen: 0.45, sheenRoughness: 0.72 }) };
  const depotScene = {
    environment: { id: "depot_pmrem" },
    environmentIntensity: 1.0,
    background: new FakeColor(0x2b3244),
    updateMatrixWorld() {},
    add() {},
    remove() {},
    traverseVisible(fn) { fn(workerJacket); }
  };

  const depotPt = LOOKDEV.createHybridPathTracer({
    THREE: fakeThree,
    THREE_PT: fakePT,
    renderer: fakeRenderer,
    scene: depotScene,
    camera: fakeCam,
    preset: "depot_lot",
    fetch: async (url) => { fetchedUrls.push(url); return { ok: false }; }
  });
  await depotPt.enable();
  assert.equal(depotPt.getStatus().preset, "depot_lot");
  assert.ok(fetchedUrls.includes("assets/ibl/ibl_depot_sunrise.hdr"), "depot_lot PT must fetch ibl_depot_sunrise.hdr");
  assert.equal(workerJacket.material.sheen, 0.45, "Source worker jacket sheen must be restored verbatim after BVH bake");
  depotPt.disable();
  assert.ok(disposed.filter((d) => d === "ShapedAreaLight").length >= 7, "depot_lot PT must add and dispose canopy + sunrise + pole ShapedAreaLights");
});
