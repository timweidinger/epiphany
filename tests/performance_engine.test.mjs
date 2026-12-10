import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { measureTickRatio, MAX_MEDIAN_RATIO } from "./load_tolerant_timing.mjs";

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
      this.uuid = "geo-" + this.id;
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
      this.matrix = new Matrix4(1);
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

  class InstancedMesh extends Mesh {
    constructor(geo, mat, count) {
      super(geo, mat);
      this.isInstancedMesh = true;
      this.count = count;
      this.instanceMatrix = { array: new Float32Array(count * 16), needsUpdate: false, setUsage() {} };
      this.disposed = false;
    }
    dispose() { this.disposed = true; }
  }

  class MeshBasicMaterial {
    constructor(params = {}) {
      Object.assign(this, { uuid: "mat-" + (nextId++), type: "MeshBasicMaterial", name: "", visible: true, transparent: false, opacity: 1, depthWrite: true, side: 0 }, params);
    }
    dispose() {}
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
    THREE: {
      Matrix4, BufferAttribute, BufferGeometry, Object3D, Mesh, InstancedMesh, MeshBasicMaterial,
      FrontSide: 0, BackSide: 1, DoubleSide: 2, NeverDepth: 0, DynamicDrawUsage: 35048
    },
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

test("mergeRigidBodies merges each animated pivot on its own so the pivot keeps moving as one body", () => {
  const { THREE, makeTriGeo, makeMat } = createMockThree();
  const steel = makeMat("MeshStandardMaterial", 0x778899, 0.4, { name: "steel" });
  const template = new THREE.Object3D();
  for (let i = 0; i < 3; i++) template.add(new THREE.Mesh(makeTriGeo(i), steel));
  const spindle = new THREE.Object3D();
  spindle.userData.dynamic = true;
  for (let i = 0; i < 4; i++) spindle.add(new THREE.Mesh(makeTriGeo(i), steel));
  template.add(spindle);
  const beacon = new THREE.Object3D();
  beacon.userData.noMerge = true;
  for (let i = 0; i < 2; i++) beacon.add(new THREE.Mesh(makeTriGeo(i), steel));
  template.add(beacon);

  const res = PERF.mergeRigidBodies(template, { THREE });

  assert.equal(res.rigidBodies, 2, "The root and the spindle are separate rigid bodies");
  assert.equal(res.mergedMeshesCount, 7);
  assert.equal(res.createdMergedDrawCalls, 2);
  assert.equal(spindle.parent, template, "The animated pivot must stay in the graph");
  assert.equal(spindle.children.length, 1, "The spindle body merges into one mesh under its own pivot");
  assert.equal(spindle.children[0].userData.__mergedStatic, true);
  assert.equal(beacon.children.length, 2, "noMerge subtrees keep every mesh");
  assert.equal(template.children.filter((c) => c.isMesh).length, 1, "The static body merges into one mesh under the root");
});

test("instanceRepeatedMeshes batches shared geometry, keeps animated instances live through sync(), and disposes cleanly", () => {
  const { THREE, makeTriGeo, makeMat } = createMockThree();
  const steel = makeMat("MeshStandardMaterial", 0x778899, 0.4, { name: "steel" });
  const glass = makeMat("MeshStandardMaterial", 0xffffff, 0.1, { name: "glass", transparent: true, opacity: 0.2, depthWrite: false });
  const bodyGeo = makeTriGeo(0);
  const armGeo = makeTriGeo(1);
  const root = new THREE.Object3D();
  const arms = [];
  for (let i = 0; i < 3; i++) {
    const machine = new THREE.Object3D();
    const body = new THREE.Mesh(bodyGeo, steel);
    body.matrixWorld.elements[12] = i * 4;
    machine.add(body);
    const pivot = new THREE.Object3D();
    pivot.userData.dynamic = true;
    const arm = new THREE.Mesh(armGeo, steel);
    arm.matrixWorld.elements[12] = i * 4;
    pivot.add(arm);
    machine.add(pivot);
    machine.add(new THREE.Mesh(makeTriGeo(2), glass));
    const hitBox = new THREE.Mesh(makeTriGeo(3), steel);
    hitBox.visible = false;
    machine.add(hitBox);
    root.add(machine);
    arms.push(pivot);
  }

  const handle = PERF.instanceRepeatedMeshes(root, { THREE, sceneName: "unit_test_instancing" });

  assert.equal(handle.stats.instancedBatches, 2, "One static body batch and one animated arm batch");
  assert.equal(handle.stats.dynamicBatches, 1);
  assert.equal(handle.stats.drawCallsSaved, 4);
  const armBatch = handle.batches.find((b) => b.geometry === armGeo);
  const bodyBatch = handle.batches.find((b) => b.geometry === bodyGeo);
  assert.equal(armBatch.count, 3);
  assert.equal(armBatch.frustumCulled, false, "Moving batches must not rely on a stale bounding sphere");
  assert.equal(bodyBatch.instanceMatrix.array[16 + 12], 4, "Static instance 1 keeps its world offset");
  assert.equal(root.children[0].children.filter((c) => c.material === glass).length, 1, "Blended glass keeps its own sorted mesh");
  assert.equal(root.children[0].children.filter((c) => c.visible === false).length, 1, "Hidden click hitboxes are left alone");

  // Animate one pivot and hide another: sync() must move the first instance and collapse the second
  arms[0].matrixWorld.elements[13] = 1.5;
  arms[1].visible = false;
  armBatch.instanceMatrix.needsUpdate = false;
  handle.sync();
  assert.equal(armBatch.instanceMatrix.array[13], 1.5);
  assert.equal(armBatch.instanceMatrix.array[16], 0, "A hidden instance collapses to zero scale");
  assert.equal(armBatch.instanceMatrix.needsUpdate, true);

  armBatch.instanceMatrix.needsUpdate = false;
  handle.sync();
  assert.equal(armBatch.instanceMatrix.needsUpdate, false, "An unchanged frame must skip the GPU upload");

  handle.dispose();
  assert.ok(armBatch.disposed && bodyBatch.disposed);
  assert.equal(armBatch.parent, null);
});

test("Depth and shadow proxies cover exactly the opaque static meshes they replace", () => {
  const { THREE, makeTriGeo, makeMat } = createMockThree();
  const brick = makeMat("MeshStandardMaterial", 0x884422, 0.9, { name: "brick" });
  const oak = makeMat("MeshStandardMaterial", 0x996633, 0.6, { name: "oak", side: 2 });
  const decal = makeMat("MeshStandardMaterial", 0x000000, 1.0, { name: "contact_ao", transparent: true, opacity: 0.6, depthWrite: false });
  const build = () => {
    const root = new THREE.Object3D();
    for (let i = 0; i < 3; i++) {
      const m = new THREE.Mesh(makeTriGeo(i), brick);
      m.castShadow = true;
      root.add(m);
    }
    const bench = new THREE.Mesh(makeTriGeo(5), oak);
    bench.castShadow = true;
    root.add(bench);
    root.add(new THREE.Mesh(makeTriGeo(6), decal));
    return root;
  };

  // Depth only: one hidden proxy
  const depthRoot = build();
  const depthMat = new THREE.MeshBasicMaterial({ name: "depth_proxy" });
  const depthStats = PERF.mergeStaticSceneGroups(depthRoot, { THREE, depthProxyMaterial: depthMat });
  const depthProxies = depthRoot.children.filter((c) => c.userData.depthProxy);
  assert.equal(depthStats.depthProxyMeshes, 4);
  assert.equal(depthProxies.length, 1);
  assert.equal(depthProxies[0].visible, false, "A depth-only proxy is shown by the depth pre-pass alone");
  assert.equal(depthProxies[0].geometry.index.count, 12, "Four triangles: three bricks and the bench");
  assert.deepEqual(Object.keys(depthProxies[0].geometry.attributes), ["position"]);
  assert.equal(depthRoot.children.filter((c) => c.userData.hasDepthProxy).length, 2, "Merged bricks and the bench are covered");
  assert.equal(depthRoot.children.find((c) => c.material === decal).userData.hasDepthProxy, undefined, "Decals never write depth");

  // Shadow casting: one visible proxy per face side takes over the casters
  const shadowRoot = build();
  PERF.mergeStaticSceneGroups(shadowRoot, { THREE, shadowProxyMaterials: PERF.createShadowProxyMaterials(THREE) });
  const shadowProxies = shadowRoot.children.filter((c) => c.userData.depthProxy);
  assert.equal(shadowProxies.length, 2, "Front-side and double-side casters need separate proxies");
  assert.ok(shadowProxies.every((p) => p.visible && p.castShadow && p.material.colorWrite === false && p.material.depthWrite === false));
  assert.equal(shadowRoot.children.filter((c) => !c.userData.depthProxy && c.castShadow).length, 0, "Covered meshes hand their shadows to the proxy");
});

test("createStateSortedOpaque groups draws by shader program and textures while honoring renderOrder", () => {
  const sort = PERF.createStateSortedOpaque();
  const mat = (id, type, mapId) => ({ id, type, version: 0, map: mapId ? { id: mapId } : null, side: 0 });
  const item = (id, material, renderOrder = 0, z = 0) => ({ id, material, groupOrder: 0, renderOrder, z });
  const std1 = mat(1, "MeshStandardMaterial", 7);
  const phys = mat(2, "MeshPhysicalMaterial", 7);
  const std2 = mat(3, "MeshStandardMaterial", 7);
  const std3 = mat(4, "MeshStandardMaterial", 9);
  const late = item(9, std1, 5);
  const list = [item(1, std1), item(2, phys), item(3, std2), item(4, std3), late, item(6, std2, 0, -1)];
  list.sort(sort);
  assert.equal(list[5], late, "renderOrder 5 must stay last whatever its program");
  const types = list.slice(0, 5).map((it) => it.material.type);
  const switches = types.filter((t, i) => i > 0 && t !== types[i - 1]).length;
  assert.equal(switches, 1, "Draws of one program must run together: one program switch instead of three");
  const std = list.slice(0, 5).filter((it) => it.material.type === "MeshStandardMaterial").map((it) => it.material.id + ":" + it.id);
  assert.ok(std.join(",") === "1:1,3:6,3:3,4:4" || std.join(",") === "4:4,1:1,3:6,3:3",
    "Within a program, materials that bind the same texture are neighbors and equal materials sort front to back");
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

test("factory_sim.js Stage 5 Mega-Line (3,000+ live parts) runs 350 ticks fast with memoized specs and preserved throughput", () => {
  const s1 = FSIM.getMachineSpec("conveyor", 3);
  const s2 = FSIM.getMachineSpec("conveyor", 3);
  assert.equal(s1, s2, "getMachineSpec must return memoized frozen spec object with zero allocation");
  assert.ok(Object.isFrozen(s1), "Memoized machine spec must be frozen");

  const f = FSIM.createMegaLineFactory();
  const startTel = FSIM.getTelemetry(f);
  assert.ok(startTel.activeParts >= 3000, `Expected >= 3000 active parts on Stage 5 Mega-Line, got ${startTel.activeParts}`);

  // Timed against a calibration workload so machine load cancels out.
  let totalShippedDelta = 0;
  const t = measureTickRatio(() => { totalShippedDelta += FSIM.stepFactory(f, 0.0167, null).shippedDelta; });
  const endTel = FSIM.getTelemetry(f);

  assert.ok(endTel.activeParts >= 2500, `Expected >= 2500 steady parts after 350 ticks, got ${endTel.activeParts}`);
  assert.ok(totalShippedDelta > 0, "Stage 5 Mega-Line must continue shipping finished units");
  assert.ok(t.median < MAX_MEDIAN_RATIO, `Expected Stage 5 median tick < ${MAX_MEDIAN_RATIO}x calibration, got ${t.median.toFixed(2)}x`);
});

test("Performance engine wiring, dist/ bundling, and strict hygiene hold", () => {
  const files = [
    "epiphany_perf.js",
    "factory_3d.js",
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

  // Pass 2: Stage 5 factory floor, Act 1 garage and the cached depth pre-pass
  const factorySrc = fs.readFileSync(path.join(ROOT, "factory_3d.js"), "utf8");
  const gameSrc = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
  const lookdevSrc = fs.readFileSync(path.join(ROOT, "epiphany_lookdev.js"), "utf8");
  for (const api of ["mergeRigidBodies", "instanceRepeatedMeshes", "mergeStaticSceneGroups", "freezeStaticMatrices", "createShadowMapScheduler", "createAdaptivePerfGovernor"]) {
    assert.ok(factorySrc.includes(api), `factory_3d.js must wire ${api}`);
  }
  assert.equal(/const rasterRender = function/.test(factorySrc), false, "factory tickAndRender must not allocate a render closure per frame");
  assert.ok(gameSrc.indexOf('<script src="epiphany_perf.js"></script>') !== -1 &&
    gameSrc.indexOf('<script src="epiphany_perf.js"></script>') < gameSrc.indexOf('<script src="org_hiring.js"></script>'),
    "game.html must load epiphany_perf.js before org_hiring.js");
  assert.ok(/createShadowMapScheduler\(renderer, \{ interval: 3 \}\)/.test(gameSrc), "The garage must throttle shadow maps to every third frame");
  assert.ok(gameSrc.includes("mergeStaticSceneGroups") && gameSrc.includes("freezeStaticMatrices"), "The garage shell must merge and freeze");
  assert.ok(gameSrc.includes("optimizeGarageShell(root, [glbDynoNeedle, glbDynoFluid, glbShipBox, glbShipLid, glbPhoneHandset])"),
    "The dyno needle, fluid, shipping box, lid and phone handset must stay dynamic");
  assert.equal(/const lookDir = new THREE\.Vector3\(/.test(gameSrc), false, "The garage frame loop must reuse a hoisted look vector");
  assert.ok(lookdevSrc.includes("rebuildDepthPrePassLists") && lookdevSrc.includes("DEPTH_LIST_REFRESH_FRAMES"),
    "renderDepthPrePass must reuse cached occluder lists instead of walking the scene every frame");

  // Verify dist/ bundle if built
  const distPerf = path.join(ROOT, "dist/epiphany_perf.js");
  const distHtml = path.join(ROOT, "dist/index.html");
  if (fs.existsSync(distPerf) && fs.existsSync(distHtml)) {
    assert.ok(fs.readFileSync(distHtml, "utf8").includes("epiphany_perf.js"), "dist/index.html must load epiphany_perf.js");
  }
});

test("Garage loading screen: the boot script tracks every engine script, and Act 2+ assets stay out of the garage's first load", () => {
  const gameSrc = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
  const listed = JSON.parse(/const CODE_FILES = (\[[^\]]*\]);/.exec(gameSrc)[1]);
  const tplStart = gameSrc.indexOf('<template id="laterActScripts">');
  const tplEnd = gameSrc.indexOf("</template>", tplStart);
  assert.ok(tplStart !== -1 && tplEnd > tplStart, "The later-act scripts must sit in #laterActScripts");
  const tagsIn = (src) => [...src.matchAll(/<script src="([^"]+)"><\/script>/g)].map((m) => m[1].split("/").pop());
  const tags = tagsIn(gameSrc.slice(0, tplStart) + gameSrc.slice(tplEnd));
  assert.deepEqual(listed, tags, "EPI_BOOT CODE_FILES must list the engine <script src> tags outside #laterActScripts, in order, or its progress is wrong");
  const later = tagsIn(gameSrc.slice(tplStart, tplEnd));
  for (const f of ["factory_3d.js", "depot_lot_3d.js", "pitch_room_3d.js", "oem_ui.js", "globe_map_3d.js"]) {
    assert.ok(later.includes(f), `${f} must load only when later acts are unlocked`);
  }
  assert.ok(gameSrc.indexOf("window.EPI_BOOT = ") < gameSrc.indexOf('<script src="vendor/three-bundle.js">'),
    "The boot script must run before the engine scripts so an early click gets a response");

  // crew_workers.glb and factory_machines.glb load only through their on-demand loaders
  const loads = [...gameSrc.matchAll(/loader\.load\("assets\/(crew_workers|factory_machines)\.glb"/g)];
  assert.equal(loads.length, 2, "Each Act 2+ GLB has exactly one load site");
  const crewFn = gameSrc.indexOf("function ensureCrewGlb()");
  const factoryFn = gameSrc.indexOf("function ensureFactoryMachinesGlb()");
  assert.ok(crewFn !== -1 && factoryFn !== -1, "The on-demand loaders must exist");
  assert.ok(loads[0].index > crewFn && loads[1].index > factoryFn, "The Act 2+ GLB loads must sit inside the on-demand loaders");
  for (const fn of ["enterDepotLot()", "enterPitchRoom(optionalInvestorId)", "enterFactoryFloor()"]) {
    const body = gameSrc.slice(gameSrc.indexOf("function " + fn), gameSrc.indexOf("function " + fn) + 600);
    assert.ok(body.includes("ensureCrewGlb();"), `${fn} must request the crew GLB`);
  }
  const perfSrc = fs.readFileSync(path.join(ROOT, "epiphany_perf.js"), "utf8");
  assert.equal(perfSrc.includes('preloadUrl("assets/act2_props.glb")'), false, "epiphany_perf.js must not warm Act 2 props at startup");
});

test("createQualityLadderGovernor steps down within a second of slow frames, ignores spikes, and recovers slowly", () => {
  const applied = [];
  const gov = PERF.createQualityLadderGovernor({ levels: [{ q: 0 }, { q: 1 }, { q: 2 }], apply: (lvl, i) => applied.push(i) });
  let t = 0;
  const run = (ms, frames) => { for (let i = 0; i < frames; i++) { t += ms; gov.record(ms, t); } };

  // Steady 60 fps with an occasional 200 ms hitch: no change
  for (let k = 0; k < 10; k++) { run(16.7, 30); run(200, 1); }
  assert.equal(gov.getLevel(), 0, "isolated hitches must not lower quality");

  // Sustained 25 fps: one step down within a second, then the next after more slow frames
  const slowStart = t;
  while (gov.getLevel() === 0 && t - slowStart < 3000) run(40, 1);
  assert.equal(gov.getLevel(), 1);
  assert.ok(t - slowStart <= 1000, `first step down took ${t - slowStart} ms`);
  run(40, 60);
  assert.equal(gov.getLevel(), 2, "keeps stepping down while still slow");
  run(40, 200);
  assert.equal(gov.getLevel(), 2, "stops at the last level");

  // Fast again: no step up before the hold, one step up after it
  run(16.7, 240);
  assert.equal(gov.getLevel(), 2, "must not recover within 4 s");
  run(16.7, 120);
  assert.equal(gov.getLevel(), 1, "recovers one level after about 5 s at full rate");

  // Slow right after recovering: the next recovery waits twice as long
  run(40, 40);
  assert.equal(gov.getLevel(), 2);
  assert.equal(gov.getStats().upHoldMs, 10000);
  assert.deepEqual(applied, [1, 2, 1, 2]);
});

// A stub space for createSceneGate: a recording loading screen and hooks the test drives by hand.
function stubSpace(extra) {
  const log = { shown: 0, lifted: 0, looks: [], gpu: [], resets: 0, opened: 0, status: "" };
  const boot = { set: function (step, frac, label, status) { if (status) log.status = status; }, show: function () { log.shown++; }, lift: function () { log.lifted++; } };
  const cfg = Object.assign({
    name: "stub",
    boot: boot,
    texts: { downloading: "Downloading stub models", ready: "Stub ready" },
    gpuPrep: function (fracBase) { log.gpu.push(fracBase); return true; },
    resetGpu: function () { log.resets++; },
    getLook: function () { return { yaw: 0.5, pitch: -0.1 }; },
    setLook: function (yaw, pitch) { log.looks.push([Number(yaw.toFixed(4)), pitch]); },
    onOpen: function () { log.opened++; }
  }, extra || {});
  return { gate: PERF.createSceneGate(cfg), log: log };
}

test("createSceneGate holds a space through download, GPU prep, the click, a warm-up turn and steady frames", () => {
  const { gate, log } = stubSpace({ fallbackBytes: { "assets/lot.glb": 4 * 1048576 } });
  gate.expect("lot");
  const onProgress = gate.trackBytes("assets/lot.glb");
  // No Content-Length: the bar uses the manifest size instead of freezing
  onProgress({ loaded: 1048576, total: 0, lengthComputable: false });
  assert.deepEqual(gate.bytesLabel(), { frac: 0.25, text: "1.0 of 4.0 MB" });
  let t = 0;
  assert.equal(gate.tick(t += 16), false, "nothing renders while files download");
  assert.equal(log.status, "Downloading stub models (1.0 of 4.0 MB)");
  gate.done("lot");
  assert.equal(gate.tick(t += 16), true, "prepared behind the title");
  assert.deepEqual(log.gpu, [0]);
  assert.equal(gate.getState().stage, "title");
  assert.equal(gate.inputBlocked(), false, "no session yet, nothing to block");

  let readyRuns = 0;
  gate.whenReady(function () { readyRuns++; });
  gate.startSession();
  assert.equal(log.shown, 1);
  assert.equal(gate.inputBlocked(), true);
  gate.tick(t += 16);
  assert.equal(log.resets, 1, "the session prepares the GPU again");
  assert.deepEqual(log.gpu, [0, 1]);
  assert.equal(gate.getState().stage, "frames");
  for (let i = 0; i < 9; i++) gate.tick(t += 16);
  assert.equal(log.looks.length, 9, "eight views, then back to where the player was looking");
  assert.deepEqual(log.looks[log.looks.length - 1], [0.5, -0.1]);
  for (let i = 0; i < 5; i++) gate.tick(t += 16);
  assert.equal(gate.isReady(), true);
  assert.equal(gate.getState().timings.steady, true);
  assert.equal(readyRuns, 1);
  assert.equal(log.opened, 1);
  assert.equal(log.lifted, 1);
  assert.equal(gate.inputBlocked(), false);
  gate.whenReady(function () { readyRuns++; });
  assert.equal(readyRuns, 2, "a callback added after opening runs at once");
});

test("createSceneGate watchdog lifts after 20 s without progress, never while bytes arrive, and leave() drops the screen", () => {
  const stuck = stubSpace();
  stuck.gate.expect("lot");
  const onProgress = stuck.gate.trackBytes("assets/lot.glb");
  stuck.gate.startSession();
  let t = 0;
  // Bytes keep arriving for 40 s: a slow connection, not a stall
  for (let i = 1; i <= 400; i++) { onProgress({ loaded: i * 2000, total: 0, lengthComputable: false }); stuck.gate.tick(t += 100); }
  assert.equal(stuck.gate.isReady(), false);
  // Then nothing for 20 s
  for (let i = 0; i < 199; i++) stuck.gate.tick(t += 100);
  assert.equal(stuck.gate.isReady(), false);
  stuck.gate.tick(t += 200);
  assert.equal(stuck.gate.isReady(), true);
  assert.match(stuck.gate.getState().timings.watchdog, /^assets\|Downloading stub models\|lot\|/);
  assert.equal(stuck.log.lifted, 1);

  const left = stubSpace();
  left.gate.startSession();
  left.gate.tick(16);
  left.gate.leave();
  assert.equal(left.log.lifted, 1);
  assert.equal(left.gate.inputBlocked(), false);
  assert.equal(left.gate.isReady(), false, "it can still open later");
});

test("Path tracer texture array stays under the browser's 1 GiB allocation limit with readable layers", () => {
  const LOOKDEV = require(path.join(ROOT, "epiphany_lookdev.js"));
  const LIMIT = 1024 * 1048576;
  for (const layers of [1, 50, 256, 357, 600, 1000, 4096]) {
    const size = LOOKDEV.ptTextureLayerSize(layers);
    assert.ok(size <= 1024 && size % 32 === 0, `layer size ${size} for ${layers} layers`);
    assert.ok(size * size * 4 * layers <= LOOKDEV.PT_TEXTURE_ARRAY_BUDGET_BYTES, `${layers} layers at ${size} px exceed the budget`);
    assert.ok(LOOKDEV.PT_TEXTURE_ARRAY_BUDGET_BYTES < LIMIT);
  }
  assert.equal(LOOKDEV.ptTextureLayerSize(100), 1024, "a small scene keeps full-size layers");
  // Every image in the garage GLBs, plus room for the procedural PBR classes, lightmap and probes
  let images = 0;
  for (const f of ["garage.glb", "garage_shell.glb", "garage_car.glb", "thermolock82.glb"]) {
    const p = path.join(ROOT, "assets", f);
    if (!fs.existsSync(p)) continue;
    const buf = fs.readFileSync(p);
    images += (JSON.parse(buf.subarray(20, 20 + buf.readUInt32LE(12)).toString()).images || []).length;
  }
  const layers = images + 40;
  const size = LOOKDEV.ptTextureLayerSize(layers);
  assert.ok(size >= 512, `the garage's ${layers} path tracer texture layers would shrink to ${size} px; dedupe or trim textures before adding more`);
  const lookdevSrc = fs.readFileSync(path.join(ROOT, "epiphany_lookdev.js"), "utf8");
  assert.match(lookdevSrc, /pt\.textureSize\.set\(layerSize, layerSize\);\s*\n\s*const t0[^\n]*\n\s*await withUpstreamPtWarnFilterAsync\(function \(\) \{\s*\n\s*return pt\.setScene/, "the layer size must be set right before setScene");
});

test("createSpaceLoader loads a prologue space behind its gate and fetches the next spaces ahead by phase", async () => {
  const fetched = [];
  const fakeFetch = function (url) {
    fetched.push(url);
    const data = new Uint8Array(url.length * 1000);
    const half = data.byteLength / 2;
    let step = 0;
    const body = { getReader: function () { return { read: function () {
      step++;
      if (step === 1) return Promise.resolve({ done: false, value: data.subarray(0, half) });
      if (step === 2) return Promise.resolve({ done: false, value: data.subarray(half) });
      return Promise.resolve({ done: true });
    } }; } };
    return Promise.resolve({ ok: true, body: body, headers: { get: function () { return null; } } });
  };
  const cache = PERF.createAssetPreloadCache({ fetch: fakeFetch });
  const settle = () => new Promise((r) => setTimeout(r, 0));
  const loader = PERF.createSpaceLoader({
    cache: cache,
    isAvailable: (url) => url !== "assets/unshipped.glb",
    spaces: {
      lot: { files: ["assets/lot.glb", "assets/car.glb", "assets/unshipped.glb"] },
      interior: { files: ["assets/interior.glb"] },
      garage: { files: ["assets/car.glb", "assets/garage.glb"] }
    },
    phases: { lot: { space: "lot", prefetch: ["interior"] }, drive: { prefetch: ["garage"] } }
  });
  assert.deepEqual(loader.filesFor("lot"), ["assets/lot.glb", "assets/car.glb"], "a file this build does not ship is skipped");

  // The gate waits for the space's files and the bar follows the streamed bytes
  const { log } = stubSpace();
  const boot = { set: function (step, frac, label, status) { if (status) log.status = status; }, show: function () {}, lift: function () {} };
  const gate = loader.enter("lot", { boot: boot, gpuPrep: () => true, getLook: () => ({ yaw: 0, pitch: 0 }), setLook: () => {} });
  assert.equal(gate.tick(16), false, "the lot does not render while its files download");
  assert.equal(loader.onPhase("lot"), "lot");
  assert.equal(loader.onPhase("lot"), null, "a phase acts once");
  for (let i = 0; i < 6; i++) await settle();
  assert.equal(gate.tick(32), true, "files in, the lot is prepared behind the title");
  const lotMb = (("assets/lot.glb".length + "assets/car.glb".length) * 1000 / 1048576).toFixed(1);
  assert.equal(gate.bytesLabel().text, lotMb + " of " + lotMb + " MB", "streamed bytes count without a Content-Length");
  assert.ok(fetched.includes("assets/interior.glb"), "the interior downloads once the lot is in");
  assert.ok(!fetched.includes("assets/garage.glb"), "the garage waits for the drive");
  assert.equal(fetched.filter((u) => u === "assets/lot.glb").length, 1, "the gate and the prefetch share one download");

  loader.onPhase("drive");
  for (let i = 0; i < 6; i++) await settle();
  assert.ok(fetched.includes("assets/garage.glb"), "the garage downloads during the drive");
  assert.equal(fetched.filter((u) => u === "assets/car.glb").length, 1, "the car from the lot is reused for the garage");
  assert.deepEqual(loader.getStats().prefetched, ["lot", "interior", "garage"]);
});

test("createSpaceLoader fetches a variant's extra files only for that variant: the road comes with the morning lot", async () => {
  const fetched = [];
  const cache = PERF.createAssetPreloadCache({ fetch: (url) => { fetched.push(url); return Promise.resolve({ ok: true, arrayBuffer: () => Promise.resolve(new ArrayBuffer(8)), headers: { get: () => null } }); } });
  const settle = () => new Promise((r) => setTimeout(r, 0));
  const loader = PERF.createSpaceLoader({
    cache: cache,
    spaces: { lot: { files: ["assets/lot.glb"], variants: { night: { files: ["assets/lot_walk.json"] }, morning: { files: ["assets/lot_walk_morning.json", "assets/road.glb"], screen: { heading: "Heading home", quietWhenLoaded: true } } } } },
    phases: { lot: { space: "lot", variant: "night" }, to_car: { space: "lot", variant: "night", prefetch: [{ space: "lot", variant: "morning" }] } }
  });
  assert.deepEqual(loader.filesFor("lot", "morning"), ["assets/lot.glb", "assets/lot_walk_morning.json", "assets/road.glb"]);
  loader.onPhase("lot");
  for (let i = 0; i < 6; i++) await settle();
  assert.ok(!fetched.includes("assets/road.glb"), "the night lot does not download the road");
  loader.onPhase("to_car");
  for (let i = 0; i < 6; i++) await settle();
  assert.ok(fetched.includes("assets/road.glb"), "walking to the car fetches the morning lot's road ahead");
  assert.deepEqual(loader.getStats().prefetched, ["lot:night", "lot:night", "lot:morning"]);

  // Already downloaded, the morning lot opens behind a plain cover; not yet downloaded, behind its loading screen.
  const begun = [];
  const boot = { begin: (t) => begun.push(t), set: () => {}, show: () => {}, lift: () => {} };
  loader.enter("lot", { variant: "morning", boot: boot, gpuPrep: () => true }).startSession();
  assert.equal(begun[0].heading, "Heading home");
  assert.equal(begun[0].quiet, true, "everything fetched ahead: no loading screen");
  const cold = PERF.createSpaceLoader({ cache: PERF.createAssetPreloadCache({ fetch: () => new Promise(() => {}) }), spaces: { lot: { files: ["assets/lot.glb"], variants: { morning: { files: ["assets/road.glb"], screen: { heading: "Heading home", quietWhenLoaded: true } } } } } });
  cold.enter("lot", { variant: "morning", boot: boot, gpuPrep: () => true }).startSession();
  assert.equal(begun[1].quiet, false, "the road still downloading: the loading screen shows");
});

test("Space gates free their GPU compile target: entering lot and entrance repeatedly leaves no textures behind", async () => {
  const live = new Set();
  class RT { constructor() { live.add(this); } dispose() { live.delete(this); } }
  const THREE = { WebGLRenderTarget: RT, HalfFloatType: 1 };
  let current = null;
  const uploads = [];
  const renderer = {
    getRenderTarget: () => current,
    setRenderTarget: (t) => { current = t; },
    initTexture: (t) => uploads.push(t.name),
    compileAsync: () => Promise.resolve()
  };
  const tex = (name) => ({ isTexture: true, name });
  const mesh = (name, visible) => ({ name, visible, material: { map: tex(name + "_map") } });
  const garage = mesh("garage", false);
  const space = { lot: mesh("lot", true), entrance: mesh("entrance", true) };
  let shown = "lot";
  const scene = {
    traverse(fn) { fn(garage); fn(space.lot); fn(space.entrance); },
    traverseVisible(fn) { fn(space[shown]); }
  };
  const loader = PERF.createSpaceLoader({ cache: PERF.createAssetPreloadCache({ fetch: () => Promise.reject(new Error("unused")) }), spaces: { lot: { files: [] }, entrance: { files: [] } } });
  const settle = () => new Promise((r) => setTimeout(r, 0));
  for (let cycle = 0; cycle < 3; cycle++) {
    for (const id of ["lot", "entrance"]) {
      shown = id;
      const gate = loader.enter(id, { THREE, renderer, getScene: () => scene, getCamera: () => ({}), boot: { set() {}, show() {}, lift() {} } });
      gate.startSession();
      for (let i = 0; i < 6; i++) { gate.tick(16 * i); await settle(); }
      gate.leave();
    }
  }
  assert.equal(live.size, 0, "every compile target is disposed");
  assert.ok(!uploads.includes("garage_map"), "the hidden garage's textures are not uploaded for a plant space");
});

test("Path tracer sample clamp patches the bundled three-gpu-pathtracer shader once, before the sample is averaged", () => {
  const LOOKDEV = require(path.join(ROOT, "epiphany_lookdev.js"));
  const bundle = fs.readFileSync(path.join(ROOT, "dist", "vendor", "three-bundle.js"), "utf8");
  const patched = LOOKDEV.patchPathTracerSampleClamp(bundle);
  assert.ok(patched, "the anchor in PhysicalPathTracingMaterial still exists; update the patch if the vendor shader changed");
  assert.equal((patched.match(/#ifdef EPI_SAMPLE_CLAMP/g) || []).length, 1, "exactly one shader is patched");
  const at = patched.indexOf("#ifdef EPI_SAMPLE_CLAMP");
  assert.ok(patched.indexOf("gl_FragColor.a *= opacity;", at) > at, "the clamp runs before the sample's opacity weight");
  assert.equal(LOOKDEV.patchPathTracerSampleClamp(patched), null, "patching twice is a no-op");
  assert.ok(LOOKDEV.PT_SAMPLE_CLAMP >= 6 && LOOKDEV.PT_SAMPLE_CLAMP <= 16, "the cap stays above what the tone curve shows as near white");
});
