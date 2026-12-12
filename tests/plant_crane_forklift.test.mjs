import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const PLANT_3D = require("../plant_3d.js");
const THREE = require("../.cache/three-r187/pkg/node_modules/three");

function makeTriangleGeo(tris) {
  const geo = new THREE.BufferGeometry();
  const pos = new Float32Array(tris.length * 9);
  const uv = new Float32Array(tris.length * 6);
  const col = new Float32Array(tris.length * 9).fill(1);
  for (let t = 0; t < tris.length; t++) {
    for (let v = 0; v < 3; v++) {
      const p = tris[t][v];
      const o = t * 9 + v * 3;
      pos[o] = p[0]; pos[o + 1] = p[1]; pos[o + 2] = p[2];
      uv[t * 6 + v * 2] = p[0]; uv[t * 6 + v * 2 + 1] = p[2];
    }
  }
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geo.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
  geo.setAttribute("color", new THREE.BufferAttribute(col, 3));
  return geo;
}

function makeMockFloorScene(opts = {}) {
  const root = new THREE.Group();
  root.name = "plant_floor";

  const spawn = new THREE.Object3D();
  spawn.name = "plant_floor_spawn";
  spawn.position.set(0.3, 0, -17.6);
  root.add(spawn);

  const crane = new THREE.Group();
  crane.name = "plant_floor_crane";
  const mixedGeo = makeTriangleGeo([
    [[-13, 8, -60.2], [-13, 8, -16.6], [-12.8, 8, -16.6]],
    [[-13, 8.2, -51.4], [0, 8.2, -51.4], [0, 8.2, -50.6]]
  ]);
  const craneMesh = new THREE.Mesh(mixedGeo, new THREE.MeshStandardMaterial({ name: "pi_paint" }));
  craneMesh.name = "plant_floor_crane_rails_and_wheels";
  crane.add(craneMesh);
  root.add(crane);

  if (opts.withGlbPendant) {
    const glbPendant = new THREE.Mesh(
      new THREE.BoxGeometry(0.2, 0.4, 0.2),
      new THREE.MeshStandardMaterial({ name: "pf_guard_paint" })
    );
    glbPendant.name = "plant_floor_crane_pendant";
    glbPendant.position.set(-4.5, 1.4, -50.62);
    if (opts.pendantUnderCrane) crane.add(glbPendant);
    else root.add(glbPendant);
  }

  const fk = new THREE.Group();
  fk.name = "plant_floor_forklift";
  const fkBody = new THREE.Mesh(new THREE.BoxGeometry(2, 1.5, 1), new THREE.MeshStandardMaterial({ name: "pf_guard_paint" }));
  const fkStrobe = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.08, 8), new THREE.MeshStandardMaterial({ name: "pf_strobe_amber" }));
  fk.add(fkBody, fkStrobe);
  root.add(fk);

  const p4Ram = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial({ name: "pf_press_paint" }));
  p4Ram.name = "plant_floor_press_4_ram";
  p4Ram.position.set(11.5, 3.5, -36);
  root.add(p4Ram);

  const ef1 = new THREE.Mesh(new THREE.BoxGeometry(1.1, 1.1, 0.08), new THREE.MeshStandardMaterial({ name: "pi_steel" }));
  ef1.name = "plant_floor_exhaust_fan_1_rotor";
  ef1.position.set(-10, 6.95, -60.3);
  root.add(ef1);

  return root;
}

function makeMockCrewScene() {
  const crewRoot = new THREE.Group();
  crewRoot.name = "crew_workers";
  ["worker_packer", "worker_machinist"].forEach((name) => {
    const w = new THREE.Group();
    w.name = name;
    const rootBone = new THREE.Bone();
    rootBone.name = "root_bone";
    const hips = new THREE.Bone();
    hips.name = "hips";
    hips.position.set(0, 0.94, 0);
    rootBone.add(hips);
    const spine03 = new THREE.Bone();
    spine03.name = "spine03";
    spine03.position.set(0, 0.2, 0);
    hips.add(spine03);
    const neck01 = new THREE.Bone();
    neck01.name = "neck01";
    neck01.position.set(0, 0.35, 0);
    spine03.add(neck01);
    const head = new THREE.Bone();
    head.name = "head";
    head.position.set(0, 0.08, 0);
    neck01.add(head);
    const skull = new THREE.Bone();
    skull.name = "skull";
    skull.position.set(0, 0.07, 0.01);
    head.add(skull);

    const allBones = [rootBone, hips, spine03, neck01, head, skull];
    ["l", "r"].forEach((sd) => {
      const sgn = sd === "l" ? 1 : -1;
      const ua = new THREE.Bone(); ua.name = "upperarm01_" + sd; ua.position.set(sgn * 0.18, 0.32, 0);
      const la = new THREE.Bone(); la.name = "lowerarm01_" + sd; la.position.set(0, -0.25, 0);
      const wr = new THREE.Bone(); wr.name = "wrist_" + sd; wr.position.set(0, -0.25, 0);
      spine03.add(ua); ua.add(la); la.add(wr);

      const ul = new THREE.Bone(); ul.name = "upperleg01_" + sd; ul.position.set(sgn * 0.1, -0.02, 0);
      const ll = new THREE.Bone(); ll.name = "lowerleg01_" + sd; ll.position.set(0, -0.4, 0);
      const ft = new THREE.Bone(); ft.name = "foot_" + sd; ft.position.set(0, -0.4, 0);
      hips.add(ul); ul.add(ll); ll.add(ft);

      allBones.push(ua, la, wr, ul, ll, ft);
    });

    const geo = new THREE.BoxGeometry(0.3, 1.7, 0.2);
    const count = geo.attributes.position.count;
    const skinIndices = new Uint16Array(count * 4);
    const skinWeights = new Float32Array(count * 4);
    for (let i = 0; i < count; i++) skinWeights[i * 4] = 1;
    geo.setAttribute("skinIndex", new THREE.Uint16BufferAttribute(skinIndices, 4));
    geo.setAttribute("skinWeight", new THREE.Float32BufferAttribute(skinWeights, 4));

    const mat = new THREE.MeshStandardMaterial({ name: name + "_shirt_fabric", color: 0x8899aa });
    const skMesh = new THREE.SkinnedMesh(geo, mat);
    skMesh.name = name + "_body";
    skMesh.add(rootBone);
    skMesh.bind(new THREE.Skeleton(allBones));
    w.add(skMesh);
    crewRoot.add(w);
  });
  return crewRoot;
}

function mockFetch(fn) {
  const orig = globalThis.fetch;
  globalThis.fetch = async () => ({
    ok: true,
    json: async () => ({ x0: -26, z0: -60, footprints: {} })
  });
  return Promise.resolve().then(fn).finally(() => { globalThis.fetch = orig; });
}

test("crane stays parked with beacon off when line is stopped and runs full dwell/travel cycle when active", async () => {
  await mockFetch(async () => {
    const scene = new THREE.Scene();
    const floorScene = makeMockFloorScene();
    const crewScene = makeMockCrewScene();
    const loader = {
      load: (url, onLoad) => onLoad({ scene: url.includes("crew_workers") ? crewScene : floorScene })
    };
    const handle = await PLANT_3D.mount("plant_floor", { THREE, scene, renderer: null, loader });

    // 1. Line stopped at mount: crane must NOT drift, beacon must stay off, operator must NOT walk
    const s0 = handle.floorState;
    assert.equal(s0.running, false);
    assert.equal(s0.craneHasLoad, true, "procedural die load attached when GLB pendant is absent");
    assert.ok(s0.craneOperator, "crane operator mounted");
    assert.equal(s0.craneOperator.usingCrewGlb, true, "crane operator uses crew_workers.glb when available");
    assert.equal(s0.craneOperator.y, 0, "crane operator stands grounded on slab y=0");
    assert.equal(s0.craneBeacon, 0, "crane beacon starts off");

    for (let i = 0; i < 60; i++) handle.update(0.1);
    const sIdle = handle.floorState;
    assert.equal(sIdle.craneZ, s0.craneZ, "crane never moves while setLineRunning(false)");
    assert.equal(sIdle.craneBeacon, 0, "crane beacon stays off while stopped");
    assert.equal(sIdle.craneOperator.walking, false, "crane operator does not walk while stopped");

    // 2. Active shift: verify full cycle TRAVEL_OUT -> DWELL_SET -> TRAVEL_RETURN -> DWELL_PICK -> TRAVEL_OUT
    handle.setLineRunning(true);
    const seenStates = new Set();
    let sawBeaconWhileMoving = false;
    let sawBeaconZeroWhileDwelling = false;
    let sawOperatorWalking = false;
    let sawOperatorLookingUp = false;
    let dwellSetTicks = 0;
    let dwellPickTicks = 0;
    let maxVel = 0;

    for (let i = 0; i < 460; i++) {
      handle.update(0.1);
      const st = handle.floorState;
      seenStates.add(st.craneState);
      maxVel = Math.max(maxVel, Math.abs(st.craneSpeed));
      if (st.craneMoving && st.craneBeacon > 1.0) sawBeaconWhileMoving = true;
      if ((st.craneState === "DWELL_SET" || st.craneState === "DWELL_PICK") && !st.craneMoving) {
        assert.equal(st.craneBeacon, 0, "beacon point light stays off during dwell");
        sawBeaconZeroWhileDwelling = true;
      }
      if (st.craneState === "DWELL_SET") dwellSetTicks++;
      if (st.craneState === "DWELL_PICK") dwellPickTicks++;
      if (st.craneOperator.walking) sawOperatorWalking = true;
      if (st.craneOperator.lookingUp && !st.craneOperator.walking) sawOperatorLookingUp = true;
    }

    assert.ok(seenStates.has("TRAVEL_OUT"), "visited TRAVEL_OUT");
    assert.ok(seenStates.has("DWELL_SET"), "visited DWELL_SET");
    assert.ok(seenStates.has("TRAVEL_RETURN"), "visited TRAVEL_RETURN");
    assert.ok(seenStates.has("DWELL_PICK"), "visited DWELL_PICK");
    assert.ok(dwellSetTicks >= 60 && dwellSetTicks <= 80, "DWELL_SET lasts ~7s (got " + (dwellSetTicks * 0.1).toFixed(1) + "s)");
    assert.ok(dwellPickTicks >= 50 && dwellPickTicks <= 70, "DWELL_PICK lasts ~6s (got " + (dwellPickTicks * 0.1).toFixed(1) + "s)");
    assert.ok(maxVel > 0.65 && maxVel < 0.95, "crane cruises at realistic walking pace (got " + maxVel.toFixed(2) + " m/s)");
    assert.ok(sawBeaconWhileMoving, "amber beacon pulses while crane is traveling");
    assert.ok(sawBeaconZeroWhileDwelling, "amber beacon dims off during dwell");
    assert.ok(sawOperatorWalking, "crane operator walks beside pendant during travel");
    assert.ok(sawOperatorLookingUp, "crane operator stands still and looks up at hook load during dwell");

    // 3. Stop mid-travel: crane must smoothly decelerate to a full halt and turn beacon off
    let safety = 0;
    while (!handle.floorState.craneMoving && safety++ < 120) handle.update(0.1);
    assert.equal(handle.floorState.craneMoving, true, "crane is actively traveling before halt test");
    handle.setLineRunning(false);
    for (let i = 0; i < 40; i++) handle.update(0.1);
    const sHalt1 = handle.floorState;
    assert.equal(sHalt1.craneMoving, false, "crane comes to full halt when line stops");
    assert.equal(sHalt1.craneBeacon, 0, "crane beacon turns off when line stops");
    assert.equal(sHalt1.craneOperator.walking, false, "crane operator stops walking cleanly when line stops");
    for (let i = 0; i < 20; i++) handle.update(0.1);
    const sHalt2 = handle.floorState;
    assert.ok(Math.abs(sHalt2.craneZ - sHalt1.craneZ) < 0.001, "crane remains parked stationary while stopped");

    handle.dispose();
    assert.equal(scene.children.length, 0, "scene cleaned on dispose");
  });
});

test("crane does not double-render procedural load when plant_floor_crane_pendant exists in GLB (top-level or child of crane)", async () => {
  for (const pendantUnderCrane of [false, true]) {
    await mockFetch(async () => {
      const scene = new THREE.Scene();
      const floorScene = makeMockFloorScene({ withGlbPendant: true, pendantUnderCrane });
      const loader = { load: (_url, onLoad) => onLoad({ scene: floorScene }) };
      const handle = await PLANT_3D.mount("plant_floor", { THREE, scene, renderer: null, loader });

      const bridge = handle.root.getObjectByName("plant_floor_crane_bridge");
      assert.ok(bridge, "bridge exists");
      assert.ok(bridge.getObjectByName("plant_floor_crane_pendant"), "GLB pendant attached to moving bridge (child=" + pendantUnderCrane + ")");
      assert.equal(bridge.getObjectByName("plant_floor_crane_procedural_rig"), undefined, "procedural rig skipped when GLB pendant exists (child=" + pendantUnderCrane + ")");
      assert.equal(handle.floorState.craneOperator.usingCrewGlb, false, "falls back cleanly to procedural operator when crew GLB absent");

      // Crane operator must stay safely clear of the suspended die X footprint (east edge x = -5.74) at all times.
      const op0 = handle.root.getObjectByName("plant_floor_crane_operator");
      assert.ok(op0.position.x > -5.0, "operator standby X stays clear of suspended die (got " + op0.position.x.toFixed(2) + ")");
      handle.setLineRunning(true);
      for (let i = 0; i < 200; i++) {
        handle.update(0.1);
        assert.ok(op0.position.x > -5.0, "operator active X stays clear of suspended die (got " + op0.position.x.toFixed(2) + ")");
      }

      // Forklift SpotLight must sit ahead of the mast (-1.12) so it never blasts the mast center lift cylinder.
      const fkPivot = handle.root.getObjectByName("plant_floor_forklift_pivot");
      const spot = fkPivot.children.find((c) => c.isSpotLight);
      assert.ok(spot && spot.position.x < -1.0, "forklift SpotLight mounted forward of mast (got x=" + (spot ? spot.position.x : null) + ")");

      handle.dispose();
    });
  }
});

test("forklift mounts seated driver, executes 4-6s loading pauses at both ends, and halts cleanly", async () => {
  await mockFetch(async () => {
    const scene = new THREE.Scene();
    const floorScene = makeMockFloorScene();
    const crewScene = makeMockCrewScene();
    const loader = {
      load: (url, onLoad) => onLoad({ scene: url.includes("crew_workers") ? crewScene : floorScene })
    };
    const handle = await PLANT_3D.mount("plant_floor", { THREE, scene, renderer: null, loader });

    const f0 = handle.floorState.forklift;
    assert.equal(f0.hasDriver, true, "forklift driver mounted");
    assert.equal(f0.driverUsingCrewGlb, true, "forklift driver uses crew_workers.glb");
    assert.ok(handle.root.getObjectByName("plant_floor_forklift_driver"), "driver object mounted inside forklift pivot");
    assert.equal(f0.strobe, 0, "forklift strobe off while line stopped");
    assert.equal(f0.headLight, 0, "forklift headlights off while line stopped");

    // Run long enough to complete a full loop including both north and south loading pauses
    handle.setLineRunning(true);
    let pauseEpisodes = 0;
    let inPause = false;
    let curPauseTicks = 0;
    const pauseDurations = [];
    let maxSpeed = 0;

    for (let i = 0; i < 360; i++) {
      handle.update(0.1);
      const fk = handle.floorState.forklift;
      maxSpeed = Math.max(maxSpeed, fk.speed);
      if (fk.paused) {
        if (!inPause) {
          inPause = true;
          curPauseTicks = 0;
          pauseEpisodes++;
        }
        curPauseTicks++;
        assert.equal(fk.speed, 0, "forklift speed is zero during loading pause");
      } else if (inPause) {
        inPause = false;
        pauseDurations.push(curPauseTicks * 0.1);
      }
    }

    assert.ok(pauseEpisodes >= 2, "forklift paused at both ends of patrol loop (got " + pauseEpisodes + ")");
    assert.ok(pauseDurations.length >= 2, "completed at least two loading pauses");
    pauseDurations.slice(0, 2).forEach((dur) => {
      assert.ok(dur >= 4.0 && dur <= 6.0, "loading pause duration is 4-6s (got " + dur.toFixed(1) + "s)");
    });
    assert.ok(maxSpeed > 1.2 && maxSpeed <= 1.6, "forklift reaches smooth patrol speed");

    // Stop line: forklift must halt and turn off strobe, beacon rotation & headlights
    handle.setLineRunning(false);
    for (let i = 0; i < 40; i++) handle.update(0.1);
    const fkStop = handle.floorState.forklift;
    assert.equal(fkStop.speed, 0, "forklift halts when line stops");
    assert.ok(fkStop.strobe < 0.05, "forklift strobe turns off when line stops");
    assert.ok(fkStop.beaconGlow < 0.05, "forklift roof beacon glow dims off when line stops");
    assert.ok(fkStop.headLight < 0.05, "forklift headlights turn off when line stops");
    const angleStopped = fkStop.beaconAngle;
    for (let i = 0; i < 10; i++) handle.update(0.1);
    assert.equal(handle.floorState.forklift.beaconAngle, angleStopped, "forklift beacon stops rotating when line stops");

    handle.dispose();
  });
});

test("dispose() cleans up all created geometries, materials, textures, and skeletons with zero leaks", async () => {
  await mockFetch(async () => {
    const scene = new THREE.Scene();
    const floorScene = makeMockFloorScene();
    const crewScene = makeMockCrewScene();
    const loader = {
      load: (url, onLoad) => onLoad({ scene: url.includes("crew_workers") ? crewScene : floorScene })
    };
    const handle = await PLANT_3D.mount("plant_floor", { THREE, scene, renderer: null, loader });

    const createdGeos = new Set();
    const createdMats = new Set();
    const createdSkeletons = new Set();
    const disposedGeos = new Set();
    const disposedMats = new Set();
    const disposedSkeletons = new Set();

    handle.root.traverse((o) => {
      if (o.geometry) createdGeos.add(o.geometry);
      const ms = Array.isArray(o.material) ? o.material : o.material ? [o.material] : [];
      ms.forEach((m) => createdMats.add(m));
      if (o.isSkinnedMesh && o.skeleton) createdSkeletons.add(o.skeleton);
    });

    assert.ok(createdGeos.size > 10, "tracked floor + procedural rig geometries");
    assert.ok(createdMats.size > 5, "tracked floor + procedural rig materials");
    assert.ok(createdSkeletons.size >= 2, "tracked independent cloned worker skeletons");

    createdGeos.forEach((g) => {
      const orig = g.dispose.bind(g);
      g.dispose = () => { disposedGeos.add(g); orig(); };
    });
    createdMats.forEach((m) => {
      const orig = m.dispose.bind(m);
      m.dispose = () => { disposedMats.add(m); orig(); };
    });
    createdSkeletons.forEach((sk) => {
      const orig = sk.dispose.bind(sk);
      sk.dispose = () => { disposedSkeletons.add(sk); orig(); };
    });

    handle.dispose();
    assert.equal(disposedGeos.size, createdGeos.size, "every geometry in plant_floor disposed");
    assert.equal(disposedMats.size, createdMats.size, "every material in plant_floor disposed");
    assert.equal(disposedSkeletons.size, createdSkeletons.size, "every cloned SkinnedMesh skeleton disposed");
  });
});

test("plant_3d.js and plant_crane_forklift.test.mjs contain zero em dashes", () => {
  const src = fs.readFileSync(path.join(ROOT, "plant_3d.js"), "utf8");
  const testSrc = fs.readFileSync(path.join(ROOT, "tests", "plant_crane_forklift.test.mjs"), "utf8");
  assert.equal(src.includes("\u2014"), false, "plant_3d.js must not contain em dashes");
  assert.equal(testSrc.includes("\u2014"), false, "tests/plant_crane_forklift.test.mjs must not contain em dashes");
});
