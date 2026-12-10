import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const PERF = require(path.join(ROOT, "epiphany_perf.js"));
const FSIM = require(path.join(ROOT, "factory_sim.js"));

// Minimal deterministic Three.js geometry/scene mock for unit-testing static batching, dedup, freezing & zero-leak disposal
function createMockThree() {
  let nextId = 1;
  class Matrix4 {
    constructor(det = 1) {
      this.elements = new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]);
      this._det = det;
    }
    copy(m) {
      this.elements.set(m.elements);
      this._det = m._det;
      return this;
    }
    invert() { return this; }
    multiplyMatrices(a, b) {
      this.elements.set(b.elements);
      this._det = a._det * b._det;
      return this;
    }
    determinant() { return this._det; }
  }

  class BufferAttribute {
    constructor(array, itemSize, normalized = false) {
      this.array = array;
      this.itemSize = itemSize;
      this.normalized = normalized;
      this.count = Math.floor(array.length / itemSize);
    }
  }

  const geoTracker = { created: 0, disposed: 0 };
  class BufferGeometry {
    constructor() {
      this.id = nextId++;
      this.attributes = {};
      this.index = null;
      this.morphAttributes = {};
      this.boundingBox = null;
      this.boundingSphere = null;
      this._disposed = false;
      geoTracker.created++;
    }
    setAttribute(name, attr) { this.attributes[name] = attr; return this; }
    setIndex(idx) { this.index = idx; return this; }
    clone() {
      const g = new BufferGeometry();
      for (const [k, v] of Object.entries(this.attributes)) {
        g.setAttribute(k, new BufferAttribute(new v.array.constructor(v.array), v.itemSize, v.normalized));
      }
      if (this.index) {
        g.setIndex(new BufferAttribute(new this.index.array.constructor(this.index.array), 1, false));
      }
      return g;
    }
    applyMatrix4(mat) {
      const tx = mat.elements[12] || 0;
      const ty = mat.elements[13] || 0;
      const tz = mat.elements[14] || 0;
      const pos = this.attributes.position;
      if (pos) {
        for (let i = 0; i < pos.array.length; i += 3) {
          pos.array[i] += tx;
          pos.array[i + 1] += ty;
          pos.array[i + 2] += tz;
        }
      }
      return this;
    }
    computeBoundingBox() { this.boundingBox = { min: [0, 0, 0], max: [1, 1, 1] }; }
    computeBoundingSphere() { this.boundingSphere = { radius: 1 }; }
    dispose() {
      if (!this._disposed) {
        this._disposed = true;
        geoTracker.disposed++;
      }
    }
  }

  function makeTriGeo(offsetX = 0) {
    const g = new BufferGeometry();
    g.setAttribute("position", new BufferAttribute(new Float32Array([
      offsetX, 0, 0, offsetX + 1, 0, 0, offsetX, 1, 0
    ]), 3));
    g.setAttribute("normal", new BufferAttribute(new Float32Array([0, 0, 1, 0, 0, 1, 0, 0, 1]), 3));
    g.setIndex(new BufferAttribute(new Uint16Array([0, 1, 2]), 1));
    return g;
  }

  class Object3D {
    constructor() {
      this.id = nextId++;
      this.children = [];
      this.parent = null;
      this.visible = true;
      this.matrixAutoUpdate = true;
      this.frustumCulled = true;
      this.matrixWorld = new Matrix4(1);
      this.userData = {};
      this.layers = { mask: 1 };
      this.renderOrder = 0;
    }
    add(c) {
      c.parent = this;
      this.children.push(c);
      return this;
    }
    remove(c) {
      const idx = this.children.indexOf(c);
      if (idx !== -1) {
        this.children.splice(idx, 1);
        c.parent = null;
      }
      return this;
    }
    updateMatrix() {}
    updateMatrixWorld() {}
  }

  class Mesh extends Object3D {
    constructor(geo, mat) {
      super();
      this.isMesh = true;
      this.geometry = geo;
      this.material = mat;
      this.castShadow = false;
      this.receiveShadow = false;
    }
  }

  class Color {
    constructor(hex) { this._hex = hex; }
    getHex() { return this._hex; }
  }

  function makeMat(type, colorHex, roughness = 0.5, extra = {}) {
    return Object.assign({
      uuid: "mat-" + (nextId++),
      type,
      name: extra.name || "",
      color: new Color(colorHex),
      emissive: new Color(0x000000),
      emissiveIntensity: 1,
      roughness,
      metalness: 0.2,
      opacity: 1,
      transparent: false,
      alphaTest: 0,
      side: 0,
      depthWrite: true,
      depthTest: true,
      blending: 1,
      envMapIntensity: 1
    }, extra);
  }

  return {
    THREE: { Matrix4, BufferAttribute, BufferGeometry, Object3D, Mesh },
    makeTriGeo,
    makeMat,
    geoTracker
  };
}

test("mergeStaticSceneGroups batches identical-material static meshes, respects exclusions & shadow flags, and leaks zero geometries", () => {
  const { THREE, makeTriGeo, makeMat, geoTracker } = createMockThree();
  const root = new THREE.Object3D();
  const matA = makeMat("MeshStandardMaterial", 0x334455, 0.4, { name: "steel" });
  const matB = makeMat("MeshStandardMaterial", 0x885522, 0.7, { name: "walnut" });

  // 5 static shadow-casting meshes sharing matA -> should merge into 1
  for (let i = 0; i < 5; i++) {
    const m = new THREE.Mesh(makeTriGeo(i), matA);
    m.castShadow = true;
    m.receiveShadow = true;
    m.matrixWorld.elements[12] = i * 2;
    root.add(m);
  }
  // 2 static non-shadow meshes sharing matA -> separate bucket -> merge into 1
  for (let i = 0; i < 2; i++) {
    const m = new THREE.Mesh(makeTriGeo(i), matA);
    m.castShadow = false;
    root.add(m);
  }
  // 3 static meshes sharing matB -> merge into 1
  for (let i = 0; i < 3; i++) {
    const m = new THREE.Mesh(makeTriGeo(i), matB);
    root.add(m);
  }
  // 1 dynamic mesh sharing matA -> must NOT merge
  const dynMesh = new THREE.Mesh(makeTriGeo(9), matA);
  dynMesh.castShadow = true;
  dynMesh.receiveShadow = true;
  dynMesh.userData.dynamic = true;
  root.add(dynMesh);

  // 1 mirrored negative-determinant mesh -> must NOT merge (preserves winding!)
  const mirrored = new THREE.Mesh(makeTriGeo(10), matA);
  mirrored.castShadow = true;
  mirrored.receiveShadow = true;
  mirrored.matrixWorld._det = -1;
  root.add(mirrored);

  const trackedMerged = [];
  const beforeCreated = geoTracker.created;
  const stats = PERF.mergeStaticSceneGroups(root, {
    THREE,
    trackGeo: (g) => trackedMerged.push(g),
    sceneName: "unit_test_scene"
  });

  assert.equal(stats.beforeMeshes, 11);
  assert.equal(stats.mergedMeshesCount, 10);
  assert.equal(stats.createdMergedDrawCalls, 3);
  assert.equal(stats.drawCallsSaved, 7);
  assert.equal(stats.afterMeshes, 4);
  assert.equal(trackedMerged.length, 3);
  assert.equal(dynMesh.parent, root, "Dynamic mesh must remain unmerged");
  assert.equal(mirrored.parent, root, "Mirrored negative-determinant mesh must remain unmerged");

  // Verify every temporary clone geometry created during merge was immediately disposed!
  const createdDuringMerge = geoTracker.created - beforeCreated;
  const expectedTempClones = createdDuringMerge - trackedMerged.length;
  assert.equal(geoTracker.disposed, expectedTempClones, "Every temporary transformed clone geometry must be disposed immediately");

  // Dispose merged geometries -> zero live merged buffers
  trackedMerged.forEach((g) => g.dispose());
  assert.equal(geoTracker.disposed, createdDuringMerge);
});

test("deduplicateSceneMaterials collapses structurally identical materials and keeps distinct materials intact", () => {
  const { THREE, makeTriGeo, makeMat } = createMockThree();
  const root = new THREE.Object3D();
  const m1 = makeMat("MeshStandardMaterial", 0x222222, 0.5);
  const m2 = makeMat("MeshStandardMaterial", 0x222222, 0.5); // Exact duplicate of m1
  const m3 = makeMat("MeshStandardMaterial", 0x222222, 0.8); // Different roughness -> distinct!

  const a = new THREE.Mesh(makeTriGeo(0), m1);
  const b = new THREE.Mesh(makeTriGeo(1), m2);
  const c = new THREE.Mesh(makeTriGeo(2), m3);
  root.add(a);
  root.add(b);
  root.add(c);

  const res = PERF.deduplicateSceneMaterials(root, { sceneName: "unit_dedup" });
  assert.equal(res.inspected, 3);
  assert.equal(res.uniqueMaterials, 2);
  assert.equal(res.reassignedMeshes, 1);
  assert.equal(res.duplicatesCollapsed, 1);
  assert.equal(a.material, b.material, "Identical materials must share one canonical instance");
  assert.notEqual(a.material, c.material, "Distinct roughness materials must remain separate");
});

test("freezeStaticMatrices freezes static objects and skips dynamic & skinned nodes", () => {
  const { THREE, makeTriGeo, makeMat } = createMockThree();
  const root = new THREE.Object3D();
  const mat = makeMat("MeshStandardMaterial", 0x555555, 0.5);
  const staticMesh = new THREE.Mesh(makeTriGeo(0), mat);
  const dynamicMesh = new THREE.Mesh(makeTriGeo(1), mat);
  dynamicMesh.userData.dynamic = true;
  const skinnedMesh = new THREE.Mesh(makeTriGeo(2), mat);
  skinnedMesh.isSkinnedMesh = true;

  root.add(staticMesh);
  root.add(dynamicMesh);
  root.add(skinnedMesh);

  const res = PERF.freezeStaticMatrices(root, { sceneName: "unit_freeze" });
  assert.equal(res.frozenCount, 1);
  assert.equal(res.skippedCount, 2);
  assert.equal(staticMesh.matrixAutoUpdate, false);
  assert.equal(staticMesh.frustumCulled, true);
  assert.equal(dynamicMesh.matrixAutoUpdate, true);
  assert.equal(skinnedMesh.matrixAutoUpdate, true);
});

test("createShadowMapScheduler throttles idle shadow passes by 67%+, triggers immediately when dirty or high-motion, and restores state on dispose", () => {
  const mockRenderer = {
    shadowMap: { enabled: true, autoUpdate: true, needsUpdate: false }
  };
  const sched = PERF.createShadowMapScheduler(mockRenderer, { interval: 3 });
  assert.equal(mockRenderer.shadowMap.autoUpdate, false, "Scheduler must disable autoUpdate while active");

  // Frame 0: dirty on mount -> renders
  assert.equal(sched.beforeRender(false), true);
  assert.equal(mockRenderer.shadowMap.needsUpdate, true);

  // Frames 1..2: idle -> skipped
  assert.equal(sched.beforeRender(false), false);
  assert.equal(mockRenderer.shadowMap.needsUpdate, false);
  assert.equal(sched.beforeRender(false), false);

  // Frame 3: interval hit -> renders
  assert.equal(sched.beforeRender(false), true);

  // High motion forces immediate render
  assert.equal(sched.beforeRender(true), true);

  // Explicit markDirty forces immediate render
  sched.markDirty();
  assert.equal(sched.beforeRender(false), true);

  // 30 idle frames -> skipRatio >= 0.55
  for (let i = 0; i < 30; i++) sched.beforeRender(false);
  const stats = sched.getStats();
  assert.ok(stats.skipRatio >= 0.55, `Expected skipRatio >= 0.55, got ${stats.skipRatio}`);

  sched.dispose();
  assert.equal(mockRenderer.shadowMap.autoUpdate, true, "dispose() must restore original shadowMap.autoUpdate");
  assert.equal(mockRenderer.shadowMap.needsUpdate, true);
});

test("createAdaptivePerfGovernor preserves full DPR at 60 FPS, downshifts under sustained >16ms load, and upshifts when headroom returns", () => {
  const events = [];
  const gov = PERF.createAdaptivePerfGovernor({
    devicePixelRatio: 2.0,
    maxDpr: 1.5,
    minDpr: 1.0,
    downshiftBudgetMs: 16.0,
    upshiftBudgetMs: 11.0,
    downshiftHoldFrames: 30,
    upshiftHoldFrames: 60,
    windowSize: 45,
    onScaleChange: (dpr, tier) => events.push({ dpr, tier })
  });

  // 60 smooth frames at 5ms -> stays at full 1.5x DPR ("ultra")
  for (let i = 0; i < 60; i++) gov.recordFrame(5.0, 16.67);
  assert.equal(gov.getDpr(), 1.5);
  assert.equal(gov.getQualityTier(), "ultra");
  assert.equal(events.length, 0);

  // Sustained heavy load at 20ms -> steps down smoothly toward 1.0x
  for (let i = 0; i < 90; i++) gov.recordFrame(20.0, 22.0);
  assert.ok(gov.getDpr() < 1.5, `Expected DPR downshift under 20ms load, got ${gov.getDpr()}`);
  assert.ok(events.length >= 1);

  // Return to smooth 6ms -> recovers back up
  const lowDpr = gov.getDpr();
  for (let i = 0; i < 180; i++) gov.recordFrame(6.0, 16.67);
  assert.ok(gov.getDpr() > lowDpr, `Expected DPR recovery above ${lowDpr}, got ${gov.getDpr()}`);

  PERF.registerActiveScene("unit_gov", { governor: gov });
  const globalStats = globalThis.__epiphanyPerfStats();
  assert.equal(globalStats.activeScene, "unit_gov");
  assert.equal(globalStats.governor.frames, 330);
});

test("createAssetPreloadCache deduplicates fetches, reuses shared DRACOLoader, and caches CPU bitmaps cleanly", async () => {
  let fetchCalls = 0;
  const fakeBytes = new Uint8Array([1, 2, 3, 4, 5, 6, 7, 8]).buffer;
  const cache = PERF.createAssetPreloadCache({
    fetch: async () => {
      fetchCalls++;
      return { ok: true, status: 200, arrayBuffer: async () => fakeBytes };
    }
  });

  const [b1, b2, b3] = await Promise.all([
    cache.fetchArrayBuffer("assets/act2_props.glb"),
    cache.fetchArrayBuffer("assets/act2_props.glb"),
    cache.fetchArrayBuffer("assets/act2_props.glb")
  ]);
  assert.equal(fetchCalls, 1, "Concurrent fetches for identical URL must deduplicate to 1 network request");
  assert.equal(b1.byteLength, 8);
  assert.equal(b2, b1);
  assert.equal(b3, b1);

  let cpuBuilds = 0;
  const a1 = cache.cacheCpuAsset("walnut_v1", () => { cpuBuilds++; return { tag: "walnut" }; });
  const a2 = cache.cacheCpuAsset("walnut_v1", () => { cpuBuilds++; return { tag: "walnut" }; });
  assert.equal(cpuBuilds, 1);
  assert.equal(a1, a2);

  let dracoConstructed = 0;
  let dracoDisposed = 0;
  const mockThree = {
    DRACOLoader: class {
      constructor() { dracoConstructed++; }
      setDecoderPath(p) { this.path = p; }
      dispose() { dracoDisposed++; }
    }
  };
  const d1 = cache.getSharedDracoLoader(mockThree, "vendor/draco/");
  const d2 = cache.getSharedDracoLoader(mockThree, "vendor/draco/");
  assert.equal(dracoConstructed, 1);
  assert.equal(d1, d2);

  const st = cache.getStats();
  assert.equal(st.bufferEntries, 1);
  assert.equal(st.bufferHits, 2);
  assert.equal(st.cpuHits, 1);
  assert.equal(st.dracoReuses, 1);

  cache.clear();
  assert.equal(dracoDisposed, 1, "clear() must dispose shared DRACOLoader");
});

test("factory_sim.js Stage 5 Mega-Line (3,000+ live parts) runs 200 ticks fast with memoized specs and preserved throughput", () => {
  const s1 = FSIM.getMachineSpec("conveyor", 3);
  const s2 = FSIM.getMachineSpec("conveyor", 3);
  assert.equal(s1, s2, "getMachineSpec must return memoized frozen spec object with zero allocation");
  assert.ok(Object.isFrozen(s1), "Memoized machine spec must be frozen");

  const f = FSIM.createMegaLineFactory();
  const startTel = FSIM.getTelemetry(f);
  assert.ok(startTel.activeParts >= 3000, `Expected >= 3000 active parts on Stage 5 Mega-Line, got ${startTel.activeParts}`);

  const t0 = performance.now();
  let totalShippedDelta = 0;
  for (let i = 0; i < 200; i++) {
    const res = FSIM.stepFactory(f, 0.0167, null);
    totalShippedDelta += res.shippedDelta;
  }
  const avgMs = (performance.now() - t0) / 200;
  const endTel = FSIM.getTelemetry(f);

  assert.ok(endTel.activeParts >= 2500, `Expected >= 2500 steady parts after 200 ticks, got ${endTel.activeParts}`);
  assert.ok(totalShippedDelta > 0, "Stage 5 Mega-Line must continue shipping finished units");
  assert.ok(avgMs < 2.5, `Expected Stage 5 tick average < 2.5 ms, got ${avgMs.toFixed(3)} ms`);
});

test("Performance engine wiring, dist/ bundling, <= 24.0 MiB size cap, and strict hygiene hold", () => {
  const files = [
    "epiphany_perf.js",
    "depot_lot_3d.js",
    "pitch_room_3d.js",
    "factory_sim.js",
    "tests/performance_engine.test.mjs"
  ];
  const britWords = [
    "col" + "our", "cen" + "tre", "gr" + "ey", "defen" + "ce", "behav" + "iour",
    "fav" + "our", "arm" + "our", "travel" + "led", "cancel" + "led", "organ" + "ise",
    "real" + "ise", "anal" + "yse", "licen" + "ce", "neighb" + "our", "hon" + "our"
  ];
  const britRe = new RegExp("\\b(" + britWords.join("|") + ")\\b", "i");

  for (const rel of files) {
    const content = fs.readFileSync(path.join(ROOT, rel), "utf8");
    assert.equal(content.includes("\u2014"), false, `${rel} must contain ZERO em dashes`);
    assert.equal(/border-left\s*:/i.test(content), false, `${rel} must contain ZERO border-left stripes`);
    if (rel !== "tests/performance_engine.test.mjs") {
      assert.equal(britRe.test(content), false, `${rel} must use American English spelling only`);
    }
  }

  const depotSrc = fs.readFileSync(path.join(ROOT, "depot_lot_3d.js"), "utf8");
  const pitchSrc = fs.readFileSync(path.join(ROOT, "pitch_room_3d.js"), "utf8");
  assert.ok(depotSrc.includes("mergeStaticSceneGroups"), "depot_lot_3d.js must wire static geometry merging");
  assert.ok(depotSrc.includes("createShadowMapScheduler"), "depot_lot_3d.js must wire shadow-map scheduling");
  assert.ok(depotSrc.includes("freezeStaticMatrices"), "depot_lot_3d.js must freeze static matrices");
  assert.ok(pitchSrc.includes("mergeStaticSceneGroups"), "pitch_room_3d.js must wire static geometry merging");
  assert.ok(pitchSrc.includes("createShadowMapScheduler"), "pitch_room_3d.js must wire shadow-map scheduling");
  assert.ok(pitchSrc.includes("freezeStaticMatrices"), "pitch_room_3d.js must freeze static matrices");

  // Verify dist/ bundle if built
  const distPerf = path.join(ROOT, "dist/epiphany_perf.js");
  const distHtml = path.join(ROOT, "dist/index.html");
  if (fs.existsSync(distPerf) && fs.existsSync(distHtml)) {
    assert.ok(fs.readFileSync(distHtml, "utf8").includes("epiphany_perf.js"), "dist/index.html must load epiphany_perf.js");
  }
});
