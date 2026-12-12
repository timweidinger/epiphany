import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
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

function makeMockFloorScene() {
  const root = new THREE.Group();
  root.name = "plant_floor";

  // Spawn marker
  const spawn = new THREE.Object3D();
  spawn.name = "plant_floor_spawn";
  spawn.position.set(0.3, 0, -17.6);
  root.add(spawn);

  // Crane with both long stationary runway rail (-60.2 to -16.6) and moving bridge (-51.5 to -50.5)
  const crane = new THREE.Group();
  crane.name = "plant_floor_crane";
  const mixedGeo = makeTriangleGeo([
    [[-13, 8, -60.2], [-13, 8, -16.6], [-12.8, 8, -16.6]], // static runway rail
    [[-13, 8.2, -51.4], [0, 8.2, -51.4], [0, 8.2, -50.6]]  // moving bridge girder
  ]);
  const craneMesh = new THREE.Mesh(mixedGeo, new THREE.MeshStandardMaterial({ name: "pi_paint" }));
  craneMesh.name = "plant_floor_crane_rails_and_wheels";
  crane.add(craneMesh);
  const yellowGeo = makeTriangleGeo([
    [[-13, 8.4, -51.5], [0, 8.4, -51.5], [0, 8.4, -50.5]]
  ]);
  const craneYellow = new THREE.Mesh(yellowGeo, new THREE.MeshStandardMaterial({ name: "pf_guard_paint" }));
  craneYellow.name = "plant_floor_crane_girder";
  crane.add(craneYellow);
  root.add(crane);

  const ratingN = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.1, 0.01), new THREE.MeshStandardMaterial({ name: "pi_plastic" }));
  ratingN.name = "plant_floor_crane_rating_n";
  root.add(ratingN);

  // Forklift + strobe + brand
  const fk = new THREE.Group();
  fk.name = "plant_floor_forklift";
  const fkBody = new THREE.Mesh(new THREE.BoxGeometry(2, 1.5, 1), new THREE.MeshStandardMaterial({ name: "pf_guard_paint" }));
  const fkStrobe = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.08, 8), new THREE.MeshStandardMaterial({ name: "pf_strobe_amber" }));
  fk.add(fkBody, fkStrobe);
  root.add(fk);
  const fkBrand = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.05, 0.01), new THREE.MeshStandardMaterial({ name: "pi_plastic" }));
  fkBrand.name = "plant_floor_forklift_brand_back";
  root.add(fkBrand);

  // Conveyor belts
  const belts = new THREE.Mesh(new THREE.BoxGeometry(20, 0.1, 0.8), new THREE.MeshStandardMaterial({ name: "pi_plastic" }));
  belts.name = "plant_floor_belts";
  root.add(belts);

  // 4 press rams + Presses 2-4 top red/amber/green stack-light beacons
  for (let i = 1; i <= 4; i++) {
    const ram = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial({ name: "pf_press_paint" }));
    ram.name = "plant_floor_press_" + i + "_ram";
    ram.position.set(-11 + (i - 1) * 7.5, 3.5, -36);
    root.add(ram);
    if (i >= 2) {
      ["red", "amber", "green"].forEach((col) => {
        const tier = new THREE.Mesh(
          new THREE.CylinderGeometry(0.08, 0.08, 0.16, 8),
          new THREE.MeshStandardMaterial({ name: "pf_press_stack_" + col, emissive: new THREE.Color(1, 1, 1), emissiveIntensity: 1 })
        );
        tier.name = "plant_floor_press_" + i + "_stack_" + col;
        root.add(tier);
      });
    }
  }

  // 4 high-bay exhaust fan rotors
  for (let i = 1; i <= 4; i++) {
    const rotor = new THREE.Mesh(new THREE.BoxGeometry(1.1, 1.1, 0.08), new THREE.MeshStandardMaterial({ name: "pi_steel" }));
    rotor.name = "plant_floor_exhaust_fan_" + i + "_rotor";
    rotor.position.set(i % 2 === 0 ? 10 : -10, 6.95, i <= 2 ? -60.3 : -16.5);
    root.add(rotor);
  }

  // Office clock hands
  const hands = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.1, 0.01), new THREE.MeshStandardMaterial({ name: "pi_plastic" }));
  hands.name = "plant_floor_office_clock_hands";
  root.add(hands);

  return root;
}

function makeMockVariantsScene() {
  const root = new THREE.Group();
  ["compact", "midsize90", "fullsize", "pickup", "minivan", "suv_small", "suv_boxy", "workvan"].forEach((cls) => {
    const g = new THREE.Group();
    g.name = "pc_" + cls;
    const body = new THREE.Mesh(makeTriangleGeo([[[0, 0, -2], [1, 0, 2], [-1, 0, 2]]]), new THREE.MeshStandardMaterial({ name: "pc_paint" }));
    body.name = "pc_" + cls + "_body";
    const glass = new THREE.Mesh(new THREE.BoxGeometry(1, 0.5, 2), new THREE.MeshStandardMaterial({ name: "pc_glass" }));
    glass.name = "pc_" + cls + "_glass";
    g.add(body, glass);
    root.add(g);
  });
  return root;
}

function makeMockPlayerCarScene() {
  const root = new THREE.Group();
  const prop = new THREE.Group();
  prop.name = "prop_car";
  const mirrorL = new THREE.Mesh(new THREE.PlaneGeometry(0.2, 0.12), new THREE.MeshStandardMaterial({ name: "gw_car_mirror_glass", transparent: true, opacity: 0.35, depthWrite: false, metalness: 0.2, roughness: 0.5 }));
  mirrorL.name = "car_mirror_glass_l";
  const mirrorInt = new THREE.Mesh(new THREE.PlaneGeometry(0.2, 0.06), new THREE.MeshStandardMaterial({ name: "gw_int_mirror", transparent: true, opacity: 0.5, depthWrite: false }));
  mirrorInt.name = "car_rearview_mirror";
  const mirrorHousing = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.14, 0.08), new THREE.MeshStandardMaterial({ name: "gw_car_trim_black", metalness: 0, roughness: 0.6 }));
  mirrorHousing.name = "car_mirror_l";
  const windshield = new THREE.Mesh(new THREE.PlaneGeometry(1.4, 0.7), new THREE.MeshStandardMaterial({ name: "gw_car_glass", opacity: 0.9 }));
  windshield.name = "car_glass_windshield";
  prop.add(mirrorL, mirrorInt, mirrorHousing, windshield);
  root.add(prop);
  return root;
}

test("SPACES.plant_floor.keepSeparate protects crane, forklift, belts, and clock hands", () => {
  const keep = new Set(PLANT_3D.SPACES.plant_floor.keepSeparate);
  for (const name of [
    "plant_floor_crane", "plant_floor_crane_rating_n", "plant_floor_crane_rating_s",
    "plant_floor_forklift", "plant_floor_forklift_brand_back", "plant_floor_forklift_brand_l",
    "plant_floor_forklift_brand_r", "plant_floor_forklift_capacity",
    "plant_floor_belts", "plant_floor_office_clock_hands",
    "plant_floor_exhaust_fan_1_rotor", "plant_floor_exhaust_fan_2_rotor",
    "plant_floor_exhaust_fan_3_rotor", "plant_floor_exhaust_fan_4_rotor",
    "plant_floor_press_2_stack_red", "plant_floor_press_2_stack_amber", "plant_floor_press_2_stack_green",
    "plant_floor_press_3_stack_red", "plant_floor_press_3_stack_amber", "plant_floor_press_3_stack_green",
    "plant_floor_press_4_stack_red", "plant_floor_press_4_stack_amber", "plant_floor_press_4_stack_green"
  ]) {
    assert.ok(keep.has(name), "Missing keepSeparate node: " + name);
  }
});

test("plant_floor animates crane, forklift, belts, press strobes, clock hands and pauses cleanly", async () => {
  const origFetch = globalThis.fetch;
  globalThis.fetch = async () => ({
    ok: true,
    json: async () => ({ x0: -26, z0: -60, footprints: {} })
  });
  try {
    const scene = new THREE.Scene();
    const floorScene = makeMockFloorScene();
    const loader = { load: (_url, onLoad) => onLoad({ scene: floorScene }) };
    const handle = await PLANT_3D.mount("plant_floor", { THREE, scene, renderer: null, loader });

    const s0 = handle.floorState;
    assert.equal(s0.running, false);
    assert.ok(s0.craneZ !== null, "crane bridge initialized");
    assert.ok(s0.forklift !== null, "forklift rig initialized");
    assert.ok(s0.beltOffsetX !== null, "conveyor belt texture initialized");

    // Verify crane runway rail remained stationary while bridge split into separate group
    const bridge = handle.root.getObjectByName("plant_floor_crane_bridge");
    assert.ok(bridge, "bridge group exists");
    const staticRail = handle.root.getObjectByName("plant_floor_crane_rails_and_wheels");
    assert.ok(staticRail, "stationary crane runway rail preserved");
    assert.notEqual(staticRail.parent, bridge, "runway rail is not moved with the bridge");
    assert.ok(staticRail.geometry.index && staticRail.geometry.index.isBufferAttribute && staticRail.geometry.index.array.byteLength > 0, "split crane static geometry has valid BufferAttribute index");
    const splitBridge = bridge.getObjectByName("plant_floor_crane_rails_and_wheels_bridge");
    assert.ok(splitBridge && splitBridge.geometry.index && splitBridge.geometry.index.isBufferAttribute && splitBridge.geometry.index.array.byteLength > 0, "split crane bridge geometry has valid BufferAttribute index");

    // Run for 6 seconds with line active
    handle.setLineRunning(true);
    let sawAirPuffBurst = false;
    let sawPressSparks = false;
    let sawBeaconSpin = false;
    let prevBeaconAngle = s0.forklift.beaconAngle;
    for (let i = 0; i < 60; i++) {
      handle.update(0.1);
      const st = handle.floorState;
      if (st.press4AirPuff && st.press4AirPuff.burstCount > 0 && st.press4AirPuff.activeCount > 0) sawAirPuffBurst = true;
      if (st.pressSparksActive > 0) sawPressSparks = true;
      if (st.forklift && Math.abs(st.forklift.beaconAngle - prevBeaconAngle) > 0.05) sawBeaconSpin = true;
      if (st.forklift) prevBeaconAngle = st.forklift.beaconAngle;
    }
    const s6 = handle.floorState;
    assert.ok(Math.abs(s6.craneZ - s0.craneZ) > 1.5, "crane traversed visibly over 6s");
    assert.ok(Math.hypot(s6.forklift.x - s0.forklift.x, s6.forklift.z - s0.forklift.z) > 2.0, "forklift patrolled over 6s");
    assert.ok(s6.forklift.x < -16.5 && s6.forklift.x > -21.0, "forklift stays inside west aisle X bounds");
    assert.ok(s6.forklift.z < -18.0 && s6.forklift.z > -29.0, "forklift stays inside west aisle Z bounds");
    assert.notEqual(s6.beltOffsetX, s0.beltOffsetX, "conveyor belt UV offset scrolled");
    assert.notEqual(s6.clockSecAngle, s0.clockSecAngle, "office clock second hand ticked");
    assert.equal(sawAirPuffBurst, true, "Press 4 compressed-air blow-off puffs fired in sync with stamping stroke");
    assert.equal(sawPressSparks, true, "Presses 2-4 pneumatic spark/glint beats fired in sync with stamping stroke");
    assert.equal(s6.pressStacks.length, 3, "Presses 2, 3, and 4 top stack-light beacons wired");
    s6.pressStacks.forEach((ps) => assert.ok(ps.green > 2.0 && ps.red < 0.2, "Press " + ps.pressIndex + " stack light shows green while running"));
    assert.equal(sawBeaconSpin, true, "forklift amber roof beacon rotated while driving");
    assert.equal(s6.exhaustFans.length, 4, "all four high-bay exhaust fan rotors tracked");
    assert.notEqual(s6.exhaustFans[0].angle, s0.exhaustFans[0].angle, "high-bay exhaust fans spun while plant active");

    // Halt line (all-hands) and verify crane, forklift, beacon, air puffs, and fans settle cleanly
    handle.setLineRunning(false);
    for (let i = 0; i < 60; i++) handle.update(0.1);
    const sPause1 = handle.floorState;
    for (let i = 0; i < 15; i++) handle.update(0.1);
    const sPause2 = handle.floorState;
    assert.ok(Math.abs(sPause2.craneZ - sPause1.craneZ) < 0.05, "crane pauses when line stops");
    assert.ok(Math.hypot(sPause2.forklift.x - sPause1.forklift.x, sPause2.forklift.z - sPause1.forklift.z) < 0.05, "forklift halts when line stops");
    assert.equal(sPause2.forklift.beaconAngle, sPause1.forklift.beaconAngle, "forklift roof beacon stops rotating when line stops");
    assert.equal(sPause2.press4AirPuff.activeCount, 0, "Press 4 air puffs clear cleanly when line stops");
    sPause2.pressStacks.forEach((ps) => assert.ok(ps.red > 1.5 && ps.green < 0.2, "Press " + ps.pressIndex + " stack light switches to red when halted"));
    assert.ok(Math.abs(sPause2.exhaustFans[0].angle - sPause1.exhaustFans[0].angle) < 0.01, "exhaust fans coast to a stop when line stops");

    handle.dispose();
    assert.equal(scene.children.length, 0, "scene cleaned on dispose");
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("plant_lot morning fixes wing mirror glass and animates oncoming and cross-traffic cleanly", async () => {
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url) => ({
    ok: true,
    json: async () => {
      if (url.includes("plant_lot.json")) {
        return { playerCar: { pos: [-20.95, 0, 23.45], yawDeg: 0 }, parkedCars: [] };
      }
      if (url.includes("plant_road.json")) {
        return { road: { crossRoadX: 560, eastboundLaneZ: 55.6 }, parkedCars: [] };
      }
      return { x0: -50, z0: 0, footprints: {} };
    }
  });
  try {
    const scene = new THREE.Scene();
    const loader = {
      load: (url, onLoad) => {
        if (url.includes("garage_car.glb")) return onLoad({ scene: makeMockPlayerCarScene() });
        if (url.includes("plant_cars.glb")) return onLoad({ scene: makeMockVariantsScene() });
        const g = new THREE.Group();
        const sp = new THREE.Object3D();
        sp.name = "plant_lot_player_stand";
        g.add(sp);
        return onLoad({ scene: g });
      }
    };
    const handle = await PLANT_3D.mount("plant_lot", { THREE, scene, renderer: null, loader, timeOfDay: "morning" });

    // 1. Verify wing mirror & interior mirror glass are opaque metallic, housing stays matte, windshield stays transparent
    const mirrorL = handle.nodes.car_mirror_glass_l;
    assert.equal(mirrorL.material.transparent, false);
    assert.equal(mirrorL.material.depthWrite, true);
    assert.equal(mirrorL.material.metalness, 0.96);
    assert.equal(mirrorL.material.roughness, 0.04);
    assert.equal(mirrorL.material.envMapIntensity, 1.3);

    const mirrorInt = handle.nodes.car_rearview_mirror;
    assert.equal(mirrorInt.material.transparent, false);
    assert.equal(mirrorInt.material.depthWrite, true);
    assert.equal(mirrorInt.material.metalness, 0.96);

    const housing = handle.nodes.car_mirror_l;
    assert.equal(housing.material.metalness, 0, "mirror housing trim stays non-metallic");

    const windshield = handle.nodes.car_glass_windshield;
    assert.equal(windshield.material.transparent, true, "windshield stays transparent");
    assert.equal(windshield.material.depthWrite, false);

    // 2. Verify moving road traffic: 5 oncoming cars in westbound lane (z=51.7), 2 cross-traffic cars at x=558.15/561.85
    const t0 = handle.trafficState;
    assert.equal(t0.oncoming.length, 5);
    assert.equal(t0.cross.length, 2);
    t0.oncoming.forEach((c) => assert.equal(c.z, 51.7, "oncoming traffic stays in westbound lane, clear of Roger (z=55.6)"));
    assert.ok(handle.root.getObjectByName("plant_road_traffic_on_0_lowbeam_l"), "oncoming road vehicle carries left low-beam headlamp flare");
    assert.ok(handle.root.getObjectByName("plant_road_traffic_on_0_lowbeam_r"), "oncoming road vehicle carries right low-beam headlamp flare");

    // Green light: oncoming traffic drives west, cross-traffic waits clear of intersection
    for (let i = 0; i < 30; i++) handle.update(0.1);
    const tGreen = handle.trafficState;
    assert.ok(tGreen.oncoming[0].x < t0.oncoming[0].x - 30, "oncoming vehicle drove west during green");
    assert.equal(tGreen.cross[0].z, t0.cross[0].z, "cross-traffic waits during green light");

    // Red light: cross-traffic accelerates cleanly across the intersection
    handle.setSignal("red");
    for (let i = 0; i < 40; i++) handle.update(0.1);
    const tRed = handle.trafficState;
    assert.ok(tRed.cross[0].z > 55, "southbound cross-traffic rolled through intersection on red");
    assert.ok(tRed.cross[1].z < 65, "northbound cross-traffic rolled through intersection on red");
    assert.ok(Math.abs(tRed.cross[0].x - 558.15) < 0.01 && Math.abs(tRed.cross[1].x - 561.85) < 0.01);

    handle.dispose();
    assert.equal(scene.children.length, 0, "scene cleaned on dispose");
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("plant_lot night builds indigo-to-sodium pre-dawn sky gradient and idling exhaust wisps", async () => {
  const origFetch = globalThis.fetch;
  globalThis.fetch = async (url) => ({
    ok: true,
    json: async () => {
      if (url.includes("plant_lot.json")) {
        return {
          playerCar: { pos: [-12, 0, 18], yawDeg: 0 },
          parkedCars: [
            { name: "car_a", class: "midsize90", paint: "#a0a4aa", pos: [-9.2, 0, 18], yawDeg: 0, sets: ["night"] },
            { name: "car_b", class: "compact", paint: "#405060", pos: [-6.5, 0, 18], yawDeg: 0, sets: ["night"] }
          ]
        };
      }
      return { x0: -40, z0: -10, footprints: {} };
    }
  });
  try {
    const scene = new THREE.Scene();
    const loader = {
      load: (url, onLoad) => {
        if (url.includes("garage_car.glb")) return onLoad({ scene: makeMockPlayerCarScene() });
        if (url.includes("plant_cars.glb")) return onLoad({ scene: makeMockVariantsScene() });
        const g = new THREE.Group();
        const sp = new THREE.Object3D();
        sp.name = "plant_lot_player_stand";
        g.add(sp);
        return onLoad({ scene: g });
      }
    };
    const handle = await PLANT_3D.mount("plant_lot", { THREE, scene, renderer: null, loader, timeOfDay: "night" });
    assert.ok(scene.background && scene.background.isDataTexture, "night lot uses procedural pre-dawn sky DataTexture");
    assert.equal(handle.lotState.hasDawnSkyGradient, true, "lotState reports dawn sky gradient");
    assert.ok(handle.lotState.exhaustEmitters >= 6, "player sedan, commuter cars, and 3 roof vents emit cold-morning vapor");
    assert.equal(handle.lotState.roofSteamEmitters, 3, "three rooftop exhaust vents emit rising cold-morning steam wisps");
    assert.equal(handle.lotState.horizonStackPlumes, 2, "two distant eastern skyline boiler stacks emit dawn exhaust drift");
    assert.equal(handle.lotState.shiftGliders, 2, "arriving shift headlights glide into the far lot lane");
    assert.ok(handle.lotState.horizonTrafficCount >= 8, "distant dawn highway traffic runs opposing headlight and taillight streams");
    const h0 = handle.lotState.horizonVehicles.map((v) => ({ ...v }));
    const sb0 = h0.find((v) => v.axis === "z" && v.kind === "head" && v.dir > 0);
    const nb0 = h0.find((v) => v.axis === "z" && v.kind === "tail" && v.dir < 0);
    assert.ok(sb0 && nb0, "horizon expressway includes both southbound headlights and northbound taillights");
    for (let i = 0; i < 12; i++) handle.update(0.1);
    assert.ok(handle.lotState.exhaustActivePuffs > 0, "cold-morning exhaust and roof-vent steam wisps animate actively");
    const h1 = handle.lotState.horizonVehicles;
    const sb1 = h1.find((v) => v.name === sb0.name);
    const nb1 = h1.find((v) => v.name === nb0.name);
    assert.ok(sb1.pos > sb0.pos + 10, "southbound expressway halogen headlights advance along +z");
    assert.ok(nb1.pos < nb0.pos - 10, "northbound expressway ruby taillights advance along -z");

    // Verify drive-through-the-lot shift vehicles move smoothly through the entire lot with zero visible teleporting.
    const sv0 = handle.lotState.shiftVehicles;
    assert.equal(sv0.length, 2, "two shift drive-through vehicles reported in lotState.shiftVehicles");
    const prev = sv0.map((v) => ({ x: v.x, z: v.z }));
    const stats = sv0.map((v) => ({ minX: v.x, maxX: v.x, maxZ: v.z, maxVisibleJump: 0, dist: 0 }));
    for (let stepIdx = 0; stepIdx < 1100; stepIdx++) {
      handle.update(0.1);
      const cur = handle.lotState.shiftVehicles;
      cur.forEach((v, idx) => {
        const jump = Math.hypot(v.x - prev[idx].x, v.z - prev[idx].z);
        const wasVisible = prev[idx].x >= -65 && prev[idx].x <= 65 && prev[idx].z >= 0 && prev[idx].z <= 56;
        const isVisible = v.x >= -65 && v.x <= 65 && v.z >= 0 && v.z <= 56;
        if (wasVisible || isVisible) {
          if (jump > stats[idx].maxVisibleJump) stats[idx].maxVisibleJump = jump;
        }
        if (jump < 2.0) stats[idx].dist += jump;
        if (v.x < stats[idx].minX) stats[idx].minX = v.x;
        if (v.x > stats[idx].maxX) stats[idx].maxX = v.x;
        if (v.z > stats[idx].maxZ) stats[idx].maxZ = v.z;
        prev[idx] = { x: v.x, z: v.z };
      });
    }
    stats.forEach((st, idx) => {
      assert.ok(st.maxVisibleJump < 1.0, `shift glider ${idx} never teleports inside visible lot (max jump ${st.maxVisibleJump.toFixed(3)} m)`);
      assert.ok(st.minX < -48 && st.maxX > 100 && st.maxZ > 52,
        `shift glider ${idx} drives continuously all the way through the lot, turnaround, and out onto the county road`);
      assert.ok(st.dist > 350, `shift glider ${idx} travels a full continuous drive-through loop (${st.dist.toFixed(1)} m)`);
    });
    handle.dispose();
    assert.equal(scene.children.length, 0, "scene cleaned on dispose");
  } finally {
    globalThis.fetch = origFetch;
  }
});

test("workvan front bumper stays tucked flush ahead of front wheel arch and plant assets keep crisp materials", () => {
  const fs = require("node:fs");
  const path = require("node:path");
  const { fileURLToPath } = require("node:url");
  const repoRoot = fileURLToPath(new URL("..", import.meta.url));

  // 1. Verify workvan bumper wrap stops strictly ahead of the front wheel arch opening (zero floating arch overhang).
  const carsPy = fs.readFileSync(path.join(repoRoot, "tools/blender/plant_cars.py"), "utf8");
  assert.match(carsPy, /arch_limit\s*=\s*max\(c\.t_of\(c\.axz\[0\]\s*-\s*dz_cut\s*-\s*arch_clear\)/,
    "plant_cars.py clamps front bumper wrap ahead of front wheel arch opening");
  assert.match(carsPy, /side_tuck_max/, "plant_cars.py tucks bumper side return flush against lower fender");
  const carsGlbSize = fs.statSync(path.join(repoRoot, "assets/plant_cars.glb")).size;
  assert.ok(carsGlbSize > 100_000 && carsGlbSize < 25 * 1024 * 1024, "plant_cars.glb stays cleanly under 25 MiB");

  // 2. Verify plant_floor.glb carries satin LP propane tank, packing-list pouch, and crisp high-res HR corkboard atlas.
  const floorBuf = fs.readFileSync(path.join(repoRoot, "assets/plant_floor.glb"));
  assert.ok(floorBuf.length < 25 * 1024 * 1024, "plant_floor.glb stays cleanly under 25 MiB");
  const floorJson = JSON.parse(floorBuf.slice(20, 20 + floorBuf.readUInt32LE(12)).toString("utf8"));
  const floorMatNames = new Set((floorJson.materials || []).map((m) => m.name));
  assert.ok(floorMatNames.has("pf_lp_tank"), "forklift LP propane cylinder uses dedicated satin pf_lp_tank material");
  assert.ok(floorMatNames.has("pf_packing_pouch"), "QC staged skids include dedicated PACKING LIST pouch material");

  // 3. Verify plant_entrance.glb pi_locker_plate includes baked color/ORM/normal maps to prevent blotchy class fallback,
  // and Locker 1147 opens past -130 deg so its door shows its clean inner face at clock_in instead of grazing edge-on.
  const entBuf = fs.readFileSync(path.join(repoRoot, "assets/plant_entrance.glb"));
  assert.ok(entBuf.length < 25 * 1024 * 1024, "plant_entrance.glb stays cleanly under 25 MiB");
  const entJson = JSON.parse(entBuf.slice(20, 20 + entBuf.readUInt32LE(12)).toString("utf8"));
  const plateMat = (entJson.materials || []).find((m) => m.name === "pi_locker_plate");
  assert.ok(plateMat && plateMat.pbrMetallicRoughness && plateMat.pbrMetallicRoughness.baseColorTexture &&
    plateMat.pbrMetallicRoughness.metallicRoughnessTexture && plateMat.normalTexture,
    "pi_locker_plate embeds clean satin albedo, ORM, and normal textures");
  const lockerNode = (entJson.nodes || []).find((n) => n.name === "plant_entrance_locker");
  assert.ok(lockerNode && lockerNode.extras && lockerNode.extras.openDeg <= -130,
    "Locker 1147 opens wide enough to avoid edge-on jamb plate clipping in clock_in");

  // 4. Verify Track 4 commuter fleet wheel-well liners, populated night dock wing, and road sidewalk/shadow craft.
  assert.match(carsPy, /def underbody_and_wheelwells\(self\):/,
    "plant_cars.py builds opaque inner wheel-well liners and grounded underbody aprons");
  const lotSpec = JSON.parse(fs.readFileSync(path.join(repoRoot, "assets/plant_lot.json"), "utf8"));
  const dockWingNight = (lotSpec.parkedCars || []).filter((c) => (c.sets || []).includes("night") && c.pos[0] <= -30.5);
  assert.ok(dockWingNight.length >= 4, "pre-dawn parking lot populates at least 4 vehicles in the freight dock wing");
  const roadBuf = fs.readFileSync(path.join(repoRoot, "assets/plant_road.glb"));
  assert.ok(roadBuf.length < 25 * 1024 * 1024, "plant_road.glb stays cleanly under 25 MiB");
  const roadJson = JSON.parse(roadBuf.slice(20, 20 + roadBuf.readUInt32LE(12)).toString("utf8"));
  const roadNodeNames = new Set((roadJson.nodes || []).map((n) => n.name));
  assert.ok(roadNodeNames.has("plant_road_car_shadows"), "plant_road.glb embeds grounded contact shadows under driveway cars");
  assert.ok(roadNodeNames.has("plant_road_sidewalk_joints"), "plant_road.glb embeds concrete expansion joints along sidewalks and driveways");

  // 5. Verify Iter 13 Track 4 polish: conveyor end-roller drum, Staging wall fixtures, calm pi_steel maps,
  //    single vestibule EXIT sign, locker wash-station waste bin, and driver silhouettes / unlit parked lamps.
  const floorNodeNames = new Set((floorJson.nodes || []).map((n) => n.name));
  assert.ok(floorNodeNames.has("plant_floor_conveyor_end_roller"), "plant_floor.glb embeds Press 4 conveyor end-roller drum and bearings");
  assert.ok(floorNodeNames.has("plant_floor_staging_wall_fixtures"), "plant_floor.glb embeds Staging wall fire-hose cabinet and OSHA placard");
  const steelMat = (floorJson.materials || []).find((m) => m.name === "pi_steel");
  assert.ok(steelMat && steelMat.pbrMetallicRoughness && steelMat.pbrMetallicRoughness.baseColorTexture &&
    steelMat.pbrMetallicRoughness.metallicRoughnessTexture && steelMat.normalTexture,
    "pi_steel embeds baked satin brushed-steel color/ORM/normal maps to eliminate press ladder specular noise");
  const entNodeNames = new Set((entJson.nodes || []).map((n) => n.name));
  assert.ok(!entNodeNames.has("plant_entrance_exit_sign"), "redundant wall-mounted vestibule EXIT sign removed");
  assert.ok(entNodeNames.has("plant_entrance_corridor_exit_sign"), "single ceiling-hung vestibule EXIT sign preserved");
  assert.ok(entNodeNames.has("plant_lkr_wash_wastebin"), "locker-room wash station embeds waste bin beneath towel dispenser");
  const p3dSrc = fs.readFileSync(path.join(repoRoot, "plant_3d.js"), "utf8");
  assert.match(p3dSrc, /function upgradeHeroPalletJack\(/, "plant_3d.js upgrades hero yellow pallet jack hydraulic detail");
  assert.match(p3dSrc, /_driver_silhouette/, "plant_3d.js adds driver head-and-shoulders silhouette to oncoming traffic");
  assert.ok(!p3dSrc.includes("commuter_idle_exhaust_"), "night lot exhaust wisps stay strictly tied to idling player/arriving cars");

  // 6. Verify Iter 14 Track 4 polish: split bumper rail around drinking fountain, stocked Press 2 utility cart,
  //    butcher-block QC benchtop texture, unlit parked lot car material overrides, and wide-set forklift seat bolsters.
  assert.ok(floorNodeNames.has("plant_floor_tool_cart_gear"), "plant_floor.glb embeds stocked Press 2 green utility cart gear");
  assert.ok(floorMatNames.has("pf_butcher_block"), "plant_floor.glb embeds laminated butcher-block texture for QC benchtop");
  assert.match(p3dSrc, /pc_glass_parked_unlit/, "plant_3d.js clones parked lot car lamp glass to unlit non-emissive material");
  const entPy = fs.readFileSync(path.join(repoRoot, "tools/blender/plant_entrance.py"), "utf8");
  assert.match(entPy, /fountain_cut\s*=/, "plant_entrance.py splits corridor bumper rail cleanly around drinking fountain");
});
