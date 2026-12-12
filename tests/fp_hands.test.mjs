import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const H = require("../fp_hands.js");
const POSES = JSON.parse(fs.readFileSync(path.join(ROOT, "assets/fp_hand_poses.json"), "utf8"));

const near = (a, b, eps = 1e-6) => a.every((v, i) => Math.abs(v - b[i]) < eps);
const len = (v) => Math.hypot(...v);
const sub = (a, b) => a.map((v, i) => v - b[i]);
const axisAngle = (ax, deg) => {
  const l = len(ax), s = Math.sin((deg * Math.PI) / 360);
  return [ax[0] / l * s, ax[1] / l * s, ax[2] / l * s, Math.cos((deg * Math.PI) / 360)];
};

test("the socket lands on the part's grip point with the part's grip orientation", () => {
  const part = { pos: [0.1, 0.9, -2.4], quat: axisAngle([0.3, 1, 0.2], 50) };
  const grip = { pos: [0.004, -0.01, 0.02], quat: axisAngle([1, 0, 0], 90) };
  const socket = POSES.poses.pinch.r.socket;
  const wrist = H.wristFromPart(part, grip, socket);
  const gripWorld = part.pos.map((v, i) => v + H.qrot(part.quat, grip.pos)[i]);
  const socketWorld = wrist.pos.map((v, i) => v + H.qrot(wrist.quat, socket.pos)[i]);
  assert.ok(near(socketWorld, gripWorld));
  const want = H.qmul(part.quat, grip.quat), got = H.qmul(wrist.quat, socket.quat);
  assert.ok(near(got, want) || near(got, want.map((v) => -v)));
});

test("arm IK keeps both bone lengths, and the elbow bends toward the pole", () => {
  const shoulder = [0.19, -0.24, 0.06], wrist = [0.05, -0.45, -0.32];
  const elbow = H.solveElbow(shoulder, wrist, 0.3, 0.27, [0.45, -1, 0.15]);
  assert.ok(Math.abs(len(sub(elbow, shoulder)) - 0.3) < 1e-9);
  assert.ok(Math.abs(len(sub(wrist, elbow)) - 0.27) < 1e-9);
  assert.ok(elbow[1] < (shoulder[1] + wrist[1]) / 2);
});

test("the forearm takes the hand's twist so the wrist only bends, and the hand ends where it was asked", () => {
  const restAxis = [0.42, -0.73, 0.54].map((v, _, a) => v / len(a));
  const hand = { pos: [0.1, -0.45, -0.3], quat: axisAngle([0.2, 0.9, -0.4], 140) };
  const arm = H.placeArm(hand, [0.3, -0.6, -0.05], restAxis);
  const total = H.qmul(arm.fore, arm.wrist);
  assert.ok(near(total, hand.quat, 1e-9) || near(total, hand.quat.map((v) => -v), 1e-9));
  const w = arm.wrist;
  const twist = w[0] * restAxis[0] + w[1] * restAxis[1] + w[2] * restAxis[2];
  assert.ok(Math.abs(twist) < 1e-9);
  const aim = sub(hand.pos, [0.3, -0.6, -0.05]).map((v, _, a) => v / len(a));
  assert.ok(near(H.qrot(arm.fore, restAxis), aim, 1e-9));
});

test("a regrip blends the finger pose over REGRIP_S and then holds the new grip exactly", () => {
  const blend = H.createPoseBlend(POSES.poses.pinch.r.bones);
  blend.set(POSES.poses.handle.r.bones);
  blend.step(H.REGRIP_S / 2);
  const mid = blend.current().finger3_2_r;
  assert.ok(!near(mid, POSES.poses.handle.r.bones.finger3_2_r, 1e-3));
  blend.step(H.REGRIP_S);
  assert.deepEqual(blend.current(), POSES.poses.handle.r.bones);
});

test("every grip a part can name has bones and a socket for both hands", () => {
  for (const grip of ["handle", "handle_small", "cylinder", "bottle", "pinch", "pen", "can", "book", "flat"]) {
    for (const side of ["l", "r"]) {
      const p = POSES.poses[grip][side];
      assert.ok(Object.keys(p.bones).length >= 15, `${grip} ${side} bones`);
      assert.equal(p.socket.quat.length, 4, `${grip} ${side} socket`);
    }
  }
});

test("the hands model has the bones the poses drive, all with identity rest rotations (fp_hands.js assumes it)", () => {
  const glb = fs.readFileSync(path.join(ROOT, "assets/fp_hands.glb"));
  const gltf = JSON.parse(glb.subarray(20, 20 + glb.readUInt32LE(12)).toString("utf8"));
  const joints = gltf.skins.flatMap((s) => s.joints).map((j) => gltf.nodes[j]);
  const names = new Set(joints.map((n) => n.name));
  for (const j of joints) assert.ok(near(j.rotation || [0, 0, 0, 1], [0, 0, 0, 1]), `${j.name} has a rest rotation`);
  for (const [grip, sides] of Object.entries(POSES.poses)) {
    for (const [side, p] of Object.entries(sides)) {
      for (const bone of Object.keys(p.bones)) assert.ok(names.has(bone), `${grip} ${side}: ${bone} missing from the model`);
    }
  }
  for (const s of ["l", "r"]) for (const b of ["forearm", "wrist", "lowerarm01"]) assert.ok(names.has(`${b}_${s}`), `${b}_${s}`);
});

test("createHands enables receiveShadow and disables frustum culling on every hand and sleeve mesh", () => {
  const mkBone = (name, pos, parent = null) => ({ isBone: true, name, parent, position: { toArray: () => pos.slice() } });
  const foreL = mkBone("forearm_l", [-0.2, 1.1, 0.1]);
  const lowL = mkBone("lowerarm01_l", [-0.05, 0, 0], foreL);
  const wrL = mkBone("wrist_l", [-0.25, 0, 0], lowL);
  const foreR = mkBone("forearm_r", [0.2, 1.1, 0.1]);
  const lowR = mkBone("lowerarm01_r", [0.05, 0, 0], foreR);
  const wrR = mkBone("wrist_r", [0.25, 0, 0], lowR);
  const meshes = [
    { isMesh: true, name: "fp_hands_mesh_mesh", receiveShadow: false, frustumCulled: true },
    { isMesh: true, name: "fp_hands_mesh_mesh_1", receiveShadow: false, frustumCulled: true },
    { isMesh: true, name: "fp_hands_cuff_mesh", receiveShadow: false, frustumCulled: true }
  ];
  const nodes = [foreL, lowL, wrL, foreR, lowR, wrR, ...meshes];
  const hands = { visible: true, traverse: (fn) => nodes.forEach(fn) };
  const added = [];
  const scene = { add: (o) => added.push(o), remove: () => {} };
  const THREE = { Vector3: function () {}, Quaternion: function () {} };

  H.createHands({ THREE, scene, hands, poses: POSES, active: () => false, eye: () => ({ pos: [0, 0, 0], yaw: 0 }), held: () => null });

  assert.equal(hands.visible, false);
  assert.deepEqual(added, [hands]);
  for (const m of meshes) {
    assert.equal(m.receiveShadow, true, `${m.name} must receive shadows so walls block the dawn sun`);
    assert.equal(m.frustumCulled, false, `${m.name} must disable frustum culling`);
  }
});

test("sleeveStyleForState maps prologue phases to street/coveralls and garage phases to garage", () => {
  assert.equal(H.sleeveStyleForState({ phase: "prologue", prologue: { phase: "lot" } }), "street");
  assert.equal(H.sleeveStyleForState({ phase: "prologue", prologue: { phase: "locker_room" } }), "street");
  for (const p of ["clock_in", "press", "press_2", "press_3", "all_hands", "follow", "take_envelope", "return_badge", "walk_out", "clear_locker"]) {
    assert.equal(H.sleeveStyleForState({ phase: "prologue", prologue: { phase: p } }), "coveralls", p);
  }
  assert.equal(H.sleeveStyleForState({ phase: "prologue", prologue: { phase: "to_car" } }), "street");
  assert.equal(H.sleeveStyleForState({ phase: "prologue", prologue: { phase: "drive" } }), "street");
  assert.equal(H.sleeveStyleForState({ phase: "assemble" }), "garage");
  assert.equal(H.sleeveStyleForState(null), "garage");
});

test("setSleeveStyle swaps cuff material styling cleanly across street, coveralls, and garage", () => {
  const mkBone = (name, pos, parent = null) => ({
    isBone: true, name, parent,
    position: { _a: pos.slice(), toArray() { return this._a.slice(); }, fromArray(a) { this._a = a.slice(); } },
    quaternion: { _q: [0, 0, 0, 1], fromArray(a) { this._q = a.slice(); } }
  });
  const foreL = mkBone("forearm_l", [-0.2, 1.1, 0.1]);
  const lowL = mkBone("lowerarm01_l", [-0.05, 0, 0], foreL);
  const wrL = mkBone("wrist_l", [-0.25, 0, 0], lowL);
  const foreR = mkBone("forearm_r", [0.2, 1.1, 0.1]);
  const lowR = mkBone("lowerarm01_r", [0.05, 0, 0], foreR);
  const wrR = mkBone("wrist_r", [0.25, 0, 0], lowR);
  const cuffMat = {
    name: "mat_shirt_fp_cuff_chambray",
    map: { id: "chambray" },
    roughness: 0.86,
    needsUpdate: false,
    color: { hex: 0xffffff, setHex(v) { this.hex = v; } }
  };
  const skinMat = {
    name: "mat_skin_fp_mechanic",
    roughness: 0.56,
    color: { hex: 0xffffff, setHex(v) { this.hex = v; } }
  };
  const nodes = [
    foreL, lowL, wrL, foreR, lowR, wrR,
    { isMesh: true, name: "fp_hands_mesh", material: skinMat, receiveShadow: false, frustumCulled: true },
    { isMesh: true, name: "fp_hands_cuff_mesh", material: cuffMat, receiveShadow: false, frustumCulled: true }
  ];
  const hands = { visible: true, traverse: (fn) => nodes.forEach(fn) };
  const scene = { add: () => {}, remove: () => {} };
  const THREE = { Vector3: function () {}, Quaternion: function () {} };

  const ctrl = H.createHands({ THREE, scene, hands, poses: POSES, active: () => false, eye: () => ({ pos: [0, 0, 0], yaw: 0 }), held: () => null });
  assert.equal(ctrl.getSleeveStyle(), "garage");

  assert.equal(ctrl.setSleeveStyle("street"), "street");
  assert.equal(ctrl.getSleeveStyle(), "street");
  assert.equal(cuffMat.color.hex, H.SLEEVE_STYLES.street.color);
  assert.equal(cuffMat.roughness, H.SLEEVE_STYLES.street.roughness);
  assert.equal(skinMat.color.hex, 0xffffff);

  assert.equal(ctrl.setSleeveStyle("coveralls"), "coveralls");
  assert.equal(ctrl.getSleeveStyle(), "coveralls");
  assert.equal(cuffMat.color.hex, H.SLEEVE_STYLES.coveralls.color);
  assert.equal(cuffMat.roughness, H.SLEEVE_STYLES.coveralls.roughness);

  assert.equal(ctrl.setSleeveStyle("garage"), "garage");
  assert.equal(ctrl.getSleeveStyle(), "garage");
  assert.equal(cuffMat.color.hex, 0xffffff);
  assert.equal(cuffMat.roughness, 0.86);
});

test("idle walking hands hang low at the sides while seated car hands stay framed on the wheel", () => {
  assert.ok(H.IDLE_SIDE_R.pos[1] < -0.75, "idle walking hands must stay low near hips, not chest-high");
  assert.ok(H.IDLE_SIDE_R.pos[2] >= 0, "idle walking hands must not float forward in front of the chest");
  assert.ok(H.CAR_WHEEL_R.pos[2] < -0.25, "seated car hands stay forward on the steering wheel");
  assert.ok(H.BENCH_ARM.shoulder_r[1] > -0.40 && H.BENCH_ARM.shoulder_r[1] < -0.15, "bench arm anchors above the benchtop yet below the workbench camera eye");
  assert.ok(H.BENCH_ARM.shoulder_r[2] > 0.15, "bench arm anchors behind the workbench camera edge");
  assert.ok(H.BENCH_ARM.pole_r[0] > Math.abs(H.BENCH_ARM.pole_r[1]), "bench arm pole flares outward-right rather than plunging straight down through the bench");
});

test("bench-mode wrist and elbow stay cleanly above the oak workbench plane across mat pickup, dome cap, vise, and torque wrench poses", () => {
  const tl = JSON.parse(fs.readFileSync(path.join(ROOT, "assets/thermolock82.json"), "utf8"));
  const V = require("../assembly_verbs.js");
  const BENCH_Y = H.BENCH_SURFACE_Y;
  const ac = [tl.assemblyCenterWorld[0], tl.assemblyCenterWorld[1] + 0.010, tl.assemblyCenterWorld[2]];

  const eulerXYZToQuat = (e) => {
    const [x, y, z] = e;
    const cx = Math.cos(x / 2), sx = Math.sin(x / 2);
    const cy = Math.cos(y / 2), sy = Math.sin(y / 2);
    const cz = Math.cos(z / 2), sz = Math.sin(z / 2);
    return [
      sx * cy * cz + cx * sy * sz,
      cx * sy * cz - sx * cy * sz,
      cx * cy * sz + sx * sy * cz,
      cx * cy * cz - sx * sy * sz
    ];
  };
  const qFromUnit = (a, b) => {
    const d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    if (d < -0.999999) return [0, 1, 0, 0];
    const c = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
    const w = 1 + d, l = Math.hypot(c[0], c[1], c[2], w);
    return [c[0] / l, c[1] / l, c[2] / l, w / l];
  };

  const eyes = [
    { name: "default", pos: [0, 1.34, -1.82], yaw: 0 },
    { name: "orbited", pos: [-0.22, 1.34, -1.86], yaw: -0.35 },
    { name: "focused", pos: [0, 1.22, -2.10], yaw: 0 },
    { name: "bore", pos: [0.08, 1.12, -2.18], yaw: 0.25 }
  ];

  // Mat pickup and installed seating for Part 1 housing, Part 16 dome cap, and flange bolts 17-19.
  for (const eye of eyes) {
    for (const idx of [1, 16, 17, 18, 19]) {
      const p = tl.parts["part_" + String(idx).padStart(2, "0")];
      const handName = V.THERMOLOCK_VERBS[idx].hand;
      const sock = POSES.poses[handName].r.socket;
      const axis = idx === 1 ? [0, 1, 0] : [1, 0, 0];
      const grip = { pos: [0, 0, 0], quat: qFromUnit([1, 0, 0], axis) };

      for (const [label, pos, rot] of [
        [`part_${idx}_tray`, p.trayPos, p.trayRot || [0, 0, 0]],
        [`part_${idx}_seat`, [ac[0] + p.installedPos[0], ac[1] + p.installedPos[1], ac[2] + p.installedPos[2]], p.installedRot || [0, 0, 0]]
      ]) {
        const wrist = H.benchWristFromPart({ pos, quat: eulerXYZToQuat(rot) }, grip, sock, eye, BENCH_Y, H.BENCH_ARM);
        const solved = H.solveBenchArm("r", wrist, eye, BENCH_Y, H.BENCH_ARM);
        assert.ok(solved.hand.pos[1] >= BENCH_Y + H.BENCH_WRIST_CLEARANCE - 1e-6, `${eye.name} ${label} wrist above bench (${solved.hand.pos[1]})`);
        assert.ok(solved.elbow[1] >= BENCH_Y + H.BENCH_ELBOW_CLEARANCE - 1e-6, `${eye.name} ${label} elbow above bench (${solved.elbow[1]})`);
        assert.ok(solved.shoulder[1] >= BENCH_Y + H.BENCH_SHOULDER_CLEARANCE - 1e-6, `${eye.name} ${label} shoulder above bench (${solved.shoulder[1]})`);
      }
    }

    // Torque wrench pulls across the full pull arc around the flange bolt axis.
    const wGrip = { pos: [0.032, 0.17, 0], quat: qFromUnit([1, 0, 0], [0, 1, 0]) };
    const wSock = POSES.poses.handle.r.socket;
    for (const deg of [-30, 0, 30, 60, 90, 120, 150]) {
      const rad = (deg * Math.PI) / 180;
      const part = { pos: [ac[0] + 0.08, ac[1] + 0.054, ac[2]], quat: [Math.sin(rad / 2), 0, 0, Math.cos(rad / 2)] };
      const wrist = H.benchWristFromPart(part, wGrip, wSock, eye, BENCH_Y, H.BENCH_ARM);
      const solved = H.solveBenchArm("r", wrist, eye, BENCH_Y, H.BENCH_ARM);
      assert.ok(solved.hand.pos[1] >= BENCH_Y + H.BENCH_WRIST_CLEARANCE - 1e-6, `${eye.name} torque ${deg}deg wrist above bench`);
      assert.ok(solved.elbow[1] >= BENCH_Y + H.BENCH_ELBOW_CLEARANCE - 1e-6, `${eye.name} torque ${deg}deg elbow above bench`);
    }
  }
});

test("createHands workbench update keeps posed forearm and wrist bones above benchtop across mat pickup, vise, and torque pull", () => {
  const mkBone = (name, pos, parent = null) => ({
    isBone: true, name, parent,
    position: { _a: pos.slice(), toArray() { return this._a.slice(); }, fromArray(a) { this._a = a.slice(); } },
    quaternion: { _q: [0, 0, 0, 1], fromArray(a) { this._q = a.slice(); } }
  });
  const foreL = mkBone("forearm_l", [0.363, 1.243, 0.021]);
  const lowL = mkBone("lowerarm01_l", [0, 0, 0], foreL);
  const wrL = mkBone("wrist_l", [0.133, -0.126, 0.188], lowL);
  const foreR = mkBone("forearm_r", [-0.363, 1.243, 0.021]);
  const lowR = mkBone("lowerarm01_r", [0, 0, 0], foreR);
  const wrR = mkBone("wrist_r", [-0.133, -0.126, 0.188], lowR);
  const nodes = [foreL, lowL, wrL, foreR, lowR, wrR];
  const hands = { visible: true, traverse: (fn) => nodes.forEach(fn) };
  const scene = { add: () => {}, remove: () => {}, getObjectByName: () => null };
  const mkV3 = (a = [0, 0, 0]) => ({ _a: a.slice(), toArray() { return this._a.slice(); } });
  const mkQ = (q = [0, 0, 0, 1]) => ({ _q: q.slice(), toArray() { return this._q.slice(); } });
  const THREE = { Vector3: function () { return mkV3(); }, Quaternion: function () { return mkQ(); } };

  const BENCH_Y = 0.904;
  let activeHeld = null;
  const ctrl = H.createHands({
    THREE, scene, hands, poses: POSES,
    benchTopY: BENCH_Y,
    active: () => true,
    mode: () => "workbench",
    eye: () => ({ pos: [0, 1.22, -2.10], yaw: 0 }),
    held: () => activeHeld
  });

  const makeTarget = (pos, quat, hand, kind, extra = {}) => ({
    object: {
      getWorldPosition(out) { out._a = pos.slice(); return out; },
      getWorldQuaternion(out) { out._q = quat.slice(); return out; }
    },
    grip: { pos: mkV3([0, 0, 0]), quat: mkQ([0, 0, 0, 1]) },
    hand,
    kind,
    ...extra
  });

  const scenarios = [
    ["mat_bolt_pickup", makeTarget([0.27, 0.914, -2.36], [0, 0, 0, 1], "pinch", "part")],
    ["dome_cap_seat", makeTarget([0.136, 0.954, -2.314], [0, 0, 0, 1], "can", "part")],
    ["vise_turn", makeTarget([-0.06, 0.925, -2.42], [0, 0, 0, 1], "pinch", "vise", { spinValue: 0.4, spinTurns: 2.5 })],
    ["torque_pull", makeTarget([0.08, 0.96, -2.48], [0.7071, 0, 0, 0.7071], "handle", "torque")]
  ];

  const wristOffsetR = [-0.133, -0.126, 0.188];
  for (const [label, target] of scenarios) {
    activeHeld = target;
    ctrl.update(0.016);
    ctrl.update(0.25);
    const forePos = foreR.position.toArray();
    const foreQuat = foreR.quaternion._q;
    const wristWorld = H.qrot(foreQuat, wristOffsetR).map((v, i) => v + forePos[i]);
    assert.ok(forePos[1] >= BENCH_Y + 0.045, `${label} forearm bone stays above bench (${forePos[1]})`);
    assert.ok(wristWorld[1] >= BENCH_Y + H.BENCH_WRIST_CLEARANCE - 1e-5, `${label} wrist world Y stays above bench (${wristWorld[1]})`);
  }
});

test("assembly_verbs getHandTarget exposes one-click part, vise, wrench, and torque actions", () => {
  const V = require("../assembly_verbs.js");
  const mkVec3 = (x = 0, y = 0, z = 0) => ({
    x, y, z,
    clone() { return mkVec3(this.x, this.y, this.z); },
    set(a, b, c) { this.x = a; this.y = b; this.z = c; return this; },
    copy(v) { this.x = v.x; this.y = v.y; this.z = v.z; return this; },
    toArray() { return [this.x, this.y, this.z]; }
  });
  const mkQuat = () => ({
    x: 0, y: 0, z: 0, w: 1,
    clone() { return mkQuat(); },
    copy() { return this; },
    toArray() { return [this.x, this.y, this.z, this.w]; }
  });
  const THREE = {
    Vector3: function (x, y, z) { return mkVec3(x, y, z); },
    Quaternion: function () { return mkQuat(); },
    Raycaster: function () { this.ray = { copy() {} }; },
    Ray: function () { this.copy = () => {}; },
    Plane: function () {},
    Box3: function () {}
  };
  const bench = V.createBench({
    THREE, camera: {}, frame: { updateMatrixWorld() {} }, carryParent: { attach() {} },
    carryY: 1, bounds: { minX: -1, maxX: 1, minZ: -1, maxZ: 1 }, viewport: () => ({ w: 1280, h: 720 }),
    groundY: () => 0
  });
  const partObj = { position: mkVec3(), quaternion: mkQuat(), visible: true };
  const wrenchObj = { position: mkVec3(), quaternion: mkQuat(), visible: true };
  const viseObj = { position: mkVec3(), quaternion: mkQuat(), visible: true };
  bench.registerHoldable({ id: 1, object: partObj, centroid: mkVec3(), radius: 0.05, axisLocal: mkVec3(0, 1, 0), hand: "can" });
  bench.registerHoldable({ id: "wrench", object: wrenchObj, centroid: mkVec3(), radius: 0.02, axisLocal: mkVec3(1, 0, 0), hand: "handle" });
  bench.registerKnob({ id: "vise", object: viseObj, center: () => mkVec3(), axis: mkVec3(0, 0, 1), radius: 0.04, turns: 2.5, value: 0.4 });

  assert.equal(bench.getHandTarget(), null);

  bench.setAutoAction({ kind: "part", id: 1 });
  const tPart = bench.getHandTarget();
  assert.equal(tPart.object, partObj);
  assert.equal(tPart.hand, "can");
  assert.equal(tPart.kind, "part");

  bench.setAutoAction({ kind: "vise" });
  const tVise = bench.getHandTarget();
  assert.equal(tVise.object, viseObj);
  assert.equal(tVise.kind, "vise");
  assert.equal(tVise.spinValue, 0.4);

  bench.setAutoAction({ kind: "wrench" });
  assert.equal(bench.getHandTarget().object, wrenchObj);
  assert.equal(bench.getHandTarget().hand, "handle");

  bench.setAutoAction({ kind: "torque" });
  assert.equal(bench.getHandTarget().object, wrenchObj);
  assert.equal(bench.getHandTarget().kind, "torque");

  bench.setAutoAction(null);
  assert.equal(bench.getHandTarget(), null);
});

test("createHands supports left-hand phone cradle, right-hand hacksaw grip, and 10-and-2 steering wheel grip", () => {
  const mkBone = (name, pos, parent = null) => ({
    isBone: true, name, parent,
    position: { _a: pos.slice(), toArray() { return this._a.slice(); }, fromArray(a) { this._a = a.slice(); } },
    quaternion: { _q: [0, 0, 0, 1], fromArray(a) { this._q = a.slice(); } }
  });
  const foreL = mkBone("forearm_l", [0.363, 1.243, 0.021]);
  const lowL = mkBone("lowerarm01_l", [0, 0, 0], foreL);
  const wrL = mkBone("wrist_l", [0.133, -0.126, 0.188], lowL);
  const foreR = mkBone("forearm_r", [-0.363, 1.243, 0.021]);
  const lowR = mkBone("lowerarm01_r", [0, 0, 0], foreR);
  const wrR = mkBone("wrist_r", [-0.133, -0.126, 0.188], lowR);
  const nodes = [foreL, lowL, wrL, foreR, lowR, wrR];
  const hands = { visible: true, traverse: (fn) => nodes.forEach(fn) };
  const mkV3 = (a = [0, 0, 0]) => ({ _a: a.slice(), get x() { return this._a[0]; }, get y() { return this._a[1]; }, get z() { return this._a[2]; }, toArray() { return this._a.slice(); } });
  const mkQ = (q = [0, 0, 0, 1]) => ({ _q: q.slice(), toArray() { return this._q.slice(); } });
  const THREE = { Vector3: function () { return mkV3(); }, Quaternion: function () { return mkQ(); } };

  const wheelNode = {
    name: "steering_wheel",
    visible: true,
    parent: null,
    updateWorldMatrix() {},
    getWorldPosition(out) { out._a = [0.0, 0.875, -0.43]; return out; },
    getWorldQuaternion(out) { out._q = [0, 0, 0, 1]; return out; }
  };
  const scene = { add: () => {}, remove: () => {}, getObjectByName: () => null, traverse: (fn) => { fn(wheelNode); } };

  let curMode = "phone";
  let curSeated = false;
  let curHeld = {
    object: {
      getWorldPosition(out) { out._a = [0.16, 1.50, -2.86]; return out; },
      getWorldQuaternion(out) { out._q = [0, 0, 0, 1]; return out; }
    },
    grip: { pos: mkV3([0, -0.008, 0.012]), quat: mkQ([0, 0, 0, 1]) },
    hand: "handle",
    side: "l",
    kind: "phone"
  };
  let curEye = { pos: [-0.06, 1.56, -2.42], yaw: 0 };

  const ctrl = H.createHands({
    THREE, scene, hands, poses: POSES,
    benchTopY: 0.904,
    active: () => true,
    mode: () => curMode,
    seated: () => curSeated,
    eye: () => curEye,
    held: () => curHeld
  });

  // Left hand cradles lifted phone handset while right hand stays idle down at the side.
  ctrl.update(0.016);
  const leftPhoneY = foreL.position.toArray()[1];
  const rightPhoneY = foreR.position.toArray()[1];
  assert.ok(leftPhoneY > rightPhoneY + 0.25, `left hand lifts to cradle phone (${leftPhoneY.toFixed(3)} vs right ${rightPhoneY.toFixed(3)})`);

  // Right hand grips Beat 10 hacksaw above the workbench.
  curMode = "fp";
  curEye = { pos: [0.29, 1.38, -1.89], yaw: 0.6 };
  curHeld = {
    object: {
      getWorldPosition(out) { out._a = [-0.05, 1.12, -2.23]; return out; },
      getWorldQuaternion(out) { out._q = [0, 0, 0, 1]; return out; }
    },
    grip: { pos: mkV3([-0.194, 0.022, 0]), quat: mkQ([0, 0, 0, 1]) },
    hand: "handle",
    side: "r",
    kind: "saw"
  };
  ctrl.update(0.016);
  assert.ok(foreR.position.toArray()[1] > 0.94, "right forearm gripping hacksaw stays above oak bench");

  // Both hands lock symmetrically onto the 10-and-2 steering wheel rim during seated car drive.
  curHeld = null;
  curSeated = "car";
  curEye = { pos: [0.0, 1.21, 0.22], yaw: 0 };
  ctrl.update(0.016);
  const wL = H.qrot(foreL.quaternion._q, [0.133, -0.126, 0.188]).map((v, i) => v + foreL.position.toArray()[i]);
  const wR = H.qrot(foreR.quaternion._q, [-0.133, -0.126, 0.188]).map((v, i) => v + foreR.position.toArray()[i]);
  assert.ok(wL[0] < -0.05 && wR[0] > 0.05, `steering wheel hands split cleanly left/right (${wL[0].toFixed(3)}, ${wR[0].toFixed(3)})`);
  assert.ok(wL[2] < -0.25 && wR[2] < -0.25, "steering wheel hands reach forward onto the wheel rim");
});

test("steering wheel 10-and-2 grip is symmetrical with both thumbs up, neutral wrists (< 25 deg), and sway only while driving", () => {
  const derived = H.buildDerivedPoses(POSES.poses);
  const poseLib = Object.assign({}, POSES.poses, derived);
  // Both left and right wheel thumb root bones must be exact X-mirrors so neither thumb flips upside down.
  assert.ok(
    near(poseLib.wheel.r.bones.finger1_1_r, H.mirrorQuat(poseLib.wheel.l.bones.finger1_1_l), 1e-6),
    "right wheel thumb must mirror left wheel thumb symmetrically"
  );

  const eye = { pos: [0.0, 1.21, 0.22], yaw: 0 };
  const wheelTf = { pos: [0.0, 0.875, -0.43], quat: [0, 0, 0, 1] };
  const restR = [-0.507144, -0.480291, 0.715629];
  const restL = [0.507144, -0.480291, 0.715629];

  // Parked in lot (driving: false): exact left/right symmetry across clocks with zero sway.
  const lotL0 = H.carWheelHandPose("l", wheelTf, eye, poseLib, { driving: false, clock: 0, restAxis: restL });
  const lotR0 = H.carWheelHandPose("r", wheelTf, eye, poseLib, { driving: false, clock: 0, restAxis: restR });
  const lotR2 = H.carWheelHandPose("r", wheelTf, eye, poseLib, { driving: false, clock: 1.7, restAxis: restR });
  assert.ok(near(lotR0.pos, lotR2.pos, 1e-9), "parked car hands in lot must have zero steering sway");
  assert.ok(Math.abs(lotL0.pos[0] + lotR0.pos[0]) < 1e-5, `symmetric X wrist positions (${lotL0.pos[0]}, ${lotR0.pos[0]})`);
  assert.ok(Math.abs(lotL0.pos[1] - lotR0.pos[1]) < 1e-5, `symmetric Y wrist positions (${lotL0.pos[1]}, ${lotR0.pos[1]})`);
  assert.ok(Math.abs(lotL0.pos[2] - lotR0.pos[2]) < 1e-5, `symmetric Z wrist positions (${lotL0.pos[2]}, ${lotR0.pos[2]})`);

  // Both thumbs (socket +X) point upward (+Y) along the upper rim, palms face inward toward center, and wrists stay < 25 deg.
  const thumbL = H.qrot(H.qmul(lotL0.quat, poseLib.wheel.l.socket.quat), [1, 0, 0]);
  const thumbR = H.qrot(H.qmul(lotR0.quat, poseLib.wheel.r.socket.quat), [1, 0, 0]);
  const palmL = H.qrot(H.qmul(lotL0.quat, poseLib.wheel.l.socket.quat), [0, 0, 1]);
  const palmR = H.qrot(H.qmul(lotR0.quat, poseLib.wheel.r.socket.quat), [0, 0, 1]);
  assert.ok(thumbL[1] > 0.7 && thumbR[1] > 0.7, `both wheel thumbs point upward along rim (${thumbL[1].toFixed(3)}, ${thumbR[1].toFixed(3)})`);
  assert.ok(Math.abs(thumbL[1] - thumbR[1]) < 1e-4, "left and right thumb-up elevation match symmetrically");
  assert.ok(palmL[0] > 0.6 && palmR[0] < -0.6, `palms grip inward so knuckles face outward (${palmL[0].toFixed(3)}, ${palmR[0].toFixed(3)})`);

  const armL = H.placeArm(lotL0, lotL0.elbow, restL);
  const armR = H.placeArm(lotR0, lotR0.elbow, restR);
  assert.ok(armL.bend < 25, `left wheel wrist stays neutral (< 25 deg, got ${armL.bend.toFixed(1)})`);
  assert.ok(armR.bend < 25, `right wheel wrist stays neutral (< 25 deg, got ${armR.bend.toFixed(1)})`);

  // Active drive (driving: true): subtle steering sway + road/overheat vibration moves hand position slightly over time.
  const drv0 = H.carWheelHandPose("r", wheelTf, eye, poseLib, { driving: true, overheat: 0.8, clock: 0.0, restAxis: restR });
  const drv1 = H.carWheelHandPose("r", wheelTf, eye, poseLib, { driving: true, overheat: 0.8, clock: 1.4, restAxis: restR });
  assert.ok(len(sub(drv1.pos, drv0.pos)) > 0.002, "active drive adds subtle steering sway and micro-vibration");
});

test("workbench Part 1 drag clamps anatomical wrist bend <= 38 deg and shifts right shoulder subtly left", () => {
  const tl = JSON.parse(fs.readFileSync(path.join(ROOT, "assets/thermolock82.json"), "utf8"));
  const p1 = tl.parts.part_01;
  const eye = { pos: [0, 1.34, -1.82], yaw: 0 };
  const restR = [-0.507144, -0.480291, 0.715629];
  const sockCan = POSES.poses.can.r.socket;
  const qAxisY = [0, 0, Math.sin(Math.PI / 4), Math.cos(Math.PI / 4)];
  const grip = { pos: [0, 0, 0], quat: qAxisY };

  const dragPositions = [
    p1.trayPos,
    [p1.trayPos[0], 1.04, p1.trayPos[2]],
    [-0.36, 1.04, -2.38],
    [-0.22, 1.02, -2.48]
  ];
  for (const pos of dragPositions) {
    const wrist = H.benchWristFromPart({ pos, quat: [0, 0.1, 0, 0.995] }, grip, sockCan, eye, H.BENCH_SURFACE_Y, H.BENCH_ARM, restR, "r");
    const solved = H.solveBenchArm("r", wrist, eye, H.BENCH_SURFACE_Y, H.BENCH_ARM);
    const arm = H.placeArm(solved.hand, solved.elbow, restR, H.BENCH_MAX_WRIST_BEND_DEG);
    assert.ok(arm.bend <= 38.01, `Part 1 drag wrist bend must stay <= 38 deg (got ${arm.bend.toFixed(1)})`);
    assert.ok(solved.shoulder[0] < eye.pos[0] + H.BENCH_ARM.shoulder_r[0] - 0.05, "right shoulder follows leftward across mat");
  }

  // Even an extreme synthetic wrist twist is clamped cleanly to <= 38 deg when maxBendDeg is supplied.
  const extremeHand = { pos: [-0.30, 1.04, -2.45], quat: axisAngle([1, 0.3, -0.4], 130) };
  const clamped = H.placeArm(extremeHand, [0.05, 0.98, -2.0], restR, H.BENCH_MAX_WRIST_BEND_DEG);
  assert.ok(clamped.bend <= 38.01, `clamped bend must stay <= 38 deg (got ${clamped.bend.toFixed(1)})`);
});

test("workbench torque wrench uses non-inverted overhand/side palm orientation and snug index curl", () => {
  const tl = JSON.parse(fs.readFileSync(path.join(ROOT, "assets/thermolock82.json"), "utf8"));
  const derived = H.buildDerivedPoses(POSES.poses);
  assert.ok(derived.torque_handle && derived.torque_handle.r.bones.finger2_2_r, "derived torque_handle pose exists");
  assert.ok(
    !near(derived.torque_handle.r.bones.finger2_2_r, POSES.poses.handle_small.r.bones.finger2_2_r, 1e-3),
    "torque_handle curls index finger tighter than default handle_small"
  );

  const ac = [tl.assemblyCenterWorld[0], tl.assemblyCenterWorld[1] + 0.010, tl.assemblyCenterWorld[2]];
  const eye = { pos: [0, 1.34, -1.82], yaw: 0 };
  const restR = [-0.507144, -0.480291, 0.715629];
  const sock = derived.torque_handle.r.socket;
  const wGrip = { pos: [0.032, 0.17, 0], quat: [0, 0, Math.sin(Math.PI / 4), Math.cos(Math.PI / 4)] };

  // Test across bolt 17/18/19 angles AND carry interpolation from mat rest orientation.
  const qRest = [0.5, -0.5, -0.5, 0.5]; // handle along +X
  const qBolt17 = axisAngle([1, 0, 0], 40);
  const testParts = [
    ["mat_rest", { pos: [ac[0] - 0.19, 0.915, ac[2] + 0.19], quat: qRest }],
    ["carry_mid", { pos: [ac[0] - 0.05, 1.02, ac[2] + 0.10], quat: H.qslerp(qRest, qBolt17, 0.5) }],
    ["bolt17_start", { pos: [ac[0] + 0.08, ac[1] + 0.054, ac[2]], quat: qBolt17 }],
    ["bolt17_mid", { pos: [ac[0] + 0.08, ac[1] + 0.054, ac[2]], quat: axisAngle([1, 0, 0], 10) }],
    ["bolt18_mid", { pos: [ac[0] + 0.08, ac[1] + 0.054, ac[2]], quat: axisAngle([1, 0, 0], 55) }],
    ["bolt19_start", { pos: [ac[0] + 0.08, ac[1] + 0.054, ac[2]], quat: axisAngle([1, 0, 0], -5) }]
  ];
  for (const [label, part] of testParts) {
    const hand = H.wrenchWristFromPart(part, wGrip, sock, eye, H.BENCH_SURFACE_Y, H.BENCH_ARM, restR);
    const solved = H.solveBenchArm("r", hand, eye, H.BENCH_SURFACE_Y, H.BENCH_ARM);
    const arm = H.placeArm(solved.hand, solved.elbow, restR, H.BENCH_MAX_WRIST_BEND_DEG);
    const palmOut = H.qrot(H.qmul(solved.hand.quat, sock.quat), [0, 0, 1]);
    assert.ok(palmOut[1] <= 0.14, `${label}: palm must not invert palm-up (palmOut.y=${palmOut[1].toFixed(3)})`);
    assert.ok(palmOut[2] <= 0.35, `${label}: palm must not face backwards toward camera (palmOut.z=${palmOut[2].toFixed(3)})`);
    assert.ok(arm.bend <= 38.01, `${label}: clamped wrist bend <= 38 deg (got ${arm.bend.toFixed(1)})`);
  }
});

test("Beat 10 hacksaw carry pose sits cleanly lower-right with forward-left blade and neutral grip", () => {
  const src = fs.readFileSync(path.join(ROOT, "act1_stage2.js"), "utf8");
  const m = src.match(/const\s+SAW_HOLD\s*=\s*\{\s*pos:\s*\[([^\]]+)\],\s*rot:\s*\[([^\]]+)\]\s*\}/);
  assert.ok(m, "act1_stage2.js must define SAW_HOLD");
  const pos = m[1].split(",").map(Number);
  const rot = m[2].split(",").map(Number);
  assert.ok(pos[0] >= 0.15, `SAW_HOLD sits right of center (${pos[0]})`);
  assert.ok(pos[1] <= -0.14, `SAW_HOLD sits in lower viewport (${pos[1]})`);
  assert.ok(pos[2] <= -0.50, `SAW_HOLD keeps saw well clear of camera near-plane (${pos[2]})`);
  assert.ok(rot[1] > 1.5 && rot[1] < 2.4, `SAW_HOLD angles blade forward-left (rot.y=${rot[1]})`);
  assert.ok(src.includes("sawStroke: sawStrokeVel"), "Beat 10 hand target exposes synced sawing stroke recoil");
});

test("Day 2 phone left-hand cradle grips middle waist below earpiece and keeps wrist clear of coiled cord", () => {
  const derived = H.buildDerivedPoses(POSES.poses);
  assert.ok(derived.phone_cradle && derived.phone_cradle.l.bones.finger1_2_l, "derived phone_cradle pose exists");
  assert.ok(
    !near(derived.phone_cradle.l.bones.finger1_2_l, POSES.poses.handle_small.l.bones.finger1_2_l, 1e-3),
    "phone_cradle curls thumb snugly around the handset shaft"
  );
  const eye = { pos: [1.46, 1.56, -2.42], yaw: 0 };
  const part = { pos: [1.62, 1.50, -2.92], quat: [0.09, -0.23, -0.11, 0.96] };
  const baseGrip = { pos: [0, -0.008, 0.012], quat: [0, 0, Math.sin(Math.PI / 4), Math.cos(Math.PI / 4)] };
  const sockL = derived.phone_cradle.l.socket;
  const restL = [0.507144, -0.480291, 0.715629];
  const newHand = H.phoneWristFromPart(part, baseGrip, sockL, eye, H.PHONE_ARM, restL);
  const socketWorld = newHand.pos.map((v, i) => v + H.qrot(newHand.quat, sockL.pos)[i]);
  assert.ok(newHand.pos[0] < part.pos[0], `left wrist enters cleanly from left side of handset (${newHand.pos[0].toFixed(3)} < ${part.pos[0]})`);
  assert.ok(socketWorld[1] < part.pos[1], `handset grip stays on middle waist below top earpiece cup (${socketWorld[1].toFixed(3)} < ${part.pos[1]})`);
  assert.ok(newHand.pos[1] > part.pos[1] - 0.09, `phone wrist remains well above bottom cord entry (${newHand.pos[1].toFixed(3)})`);
  const palmIn = H.qrot(H.qmul(newHand.quat, sockL.quat), [0, 0, 1]);
  assert.ok(palmIn[0] > 0.5 && palmIn[2] > 0.2, `left palm cradles naturally inward toward handset/ear (${palmIn.map((v) => v.toFixed(2)).join(", ")})`);
});

test("steering wheel hands require proximity < 0.95 m and never float during exterior perched lot views", () => {
  assert.equal(H.STEERING_WHEEL_MAX_DIST, 0.95, "steering wheel proximity gate is 0.95 m");
  const mkBone = (name, pos, parent = null) => ({
    isBone: true, name, parent,
    position: { _a: pos.slice(), toArray() { return this._a.slice(); }, fromArray(a) { this._a = a.slice(); } },
    quaternion: { _q: [0, 0, 0, 1], fromArray(a) { this._q = a.slice(); } }
  });
  const foreL = mkBone("forearm_l", [0.363, 1.243, 0.021]);
  const lowL = mkBone("lowerarm01_l", [0, 0, 0], foreL);
  const wrL = mkBone("wrist_l", [0.133, -0.126, 0.188], lowL);
  const foreR = mkBone("forearm_r", [-0.363, 1.243, 0.021]);
  const lowR = mkBone("lowerarm01_r", [0, 0, 0], foreR);
  const wrR = mkBone("wrist_r", [-0.133, -0.126, 0.188], lowR);
  const nodes = [foreL, lowL, wrL, foreR, lowR, wrR];
  const hands = { visible: true, traverse: (fn) => nodes.forEach(fn) };
  const mkV3 = (a = [0, 0, 0]) => ({ _a: a.slice(), get x() { return this._a[0]; }, get y() { return this._a[1]; }, get z() { return this._a[2]; }, toArray() { return this._a.slice(); } });
  const mkQ = (q = [0, 0, 0, 1]) => ({ _q: q.slice(), toArray() { return this._q.slice(); } });
  const THREE = { Vector3: function () { return mkV3(); }, Quaternion: function () { return mkQ(); } };

  const wheelNode = {
    name: "steering_wheel",
    visible: true,
    parent: null,
    updateWorldMatrix() {},
    getWorldPosition(out) { out._a = [0.0, 0.875, -0.43]; return out; },
    getWorldQuaternion(out) { out._q = [0, 0, 0, 1]; return out; }
  };
  const scene = { add: () => {}, remove: () => {}, getObjectByName: () => null, traverse: (fn) => { fn(wheelNode); } };
  let curEye = { pos: [2.4, 1.65, 3.2], yaw: 0 };

  const ctrl = H.createHands({
    THREE, scene, hands, poses: POSES,
    active: () => true,
    mode: () => "fp",
    seated: () => "car",
    eye: () => curEye,
    held: () => null
  });

  // Perched exterior view (> 0.95 m away from steering_wheel): hands drop to relaxed low side idle.
  ctrl.update(0.016);
  const wR_far = H.qrot(foreR.quaternion._q, [-0.133, -0.126, 0.188]).map((v, i) => v + foreR.position.toArray()[i]);
  assert.ok(wR_far[1] < curEye.pos[1] - 0.70, `far perched view drops hands low at sides (${wR_far[1].toFixed(3)} vs eye ${curEye.pos[1]})`);

  // Seated in driver seat (~0.73 m from steering_wheel): hands engage steering wheel.
  curEye = { pos: [0.0, 1.21, 0.22], yaw: 0 };
  ctrl.update(0.016);
  const wR_near = H.qrot(foreR.quaternion._q, [-0.133, -0.126, 0.188]).map((v, i) => v + foreR.position.toArray()[i]);
  assert.ok(wR_near[2] < -0.25 && wR_near[1] > curEye.pos[1] - 0.45, `driver seat engages wheel rim (${wR_near.map((v) => v.toFixed(3)).join(", ")})`);
});

test("inspectWristFromPart pins pinch hand cleanly onto inspected valve component bottom edge with low wrist bend", () => {
  const eye = { pos: [0.2, 1.66, -1.4], yaw: 0.35 };
  const part = { pos: [0.09, 1.63, -1.68], quat: [0.18, 0.11, 0.10, 0.97] };
  const grip = { pos: [0.004, -0.017, 0.002], quat: [0, 0, 0, 1] };
  const sockR = POSES.poses.pinch.r.socket;
  const restR = [-0.507144, -0.480291, 0.715629];
  const hand = H.inspectWristFromPart(part, grip, sockR, eye, H.INSPECT_ARM, restR);
  const gripWorld = part.pos.map((v, i) => v + H.qrot(part.quat, grip.pos)[i]);
  const sockWorld = hand.pos.map((v, i) => v + H.qrot(hand.quat, sockR.pos)[i]);
  assert.ok(near(sockWorld, gripWorld, 1e-5), "pinch socket lands directly on inspected component bottom edge");
  assert.ok(hand.pos[1] < gripWorld[1] - 0.04, `wrist sits below inspected part so valve stays unobstructed (${hand.pos[1].toFixed(3)} vs ${gripWorld[1].toFixed(3)})`);
  const shWorld = [
    eye.pos[0] + H.INSPECT_ARM.shoulder_r[0] * Math.cos(eye.yaw) + H.INSPECT_ARM.shoulder_r[2] * Math.sin(eye.yaw),
    eye.pos[1] + H.INSPECT_ARM.shoulder_r[1],
    eye.pos[2] - H.INSPECT_ARM.shoulder_r[0] * Math.sin(eye.yaw) + H.INSPECT_ARM.shoulder_r[2] * Math.cos(eye.yaw)
  ];
  const yq = [0, Math.sin(eye.yaw / 2), 0, Math.cos(eye.yaw / 2)];
  const elbow = H.solveElbow(shWorld, hand.pos, H.INSPECT_ARM.upper, H.INSPECT_ARM.forearm, H.qrot(yq, H.INSPECT_ARM.pole_r));
  const arm = H.placeArm(hand, elbow, restR);
  assert.ok(arm.bend <= 25, `inspection pinch wrist stays anatomical (< 25 deg, got ${arm.bend.toFixed(1)})`);
});

test("buildDerivedPoses builds anatomical inspect_pinch and bolt_pinch poses and boltPinchWristFromPart keeps hand clear of housing ribs", () => {
  const derived = H.buildDerivedPoses(POSES.poses);
  assert.ok(derived.inspect_pinch && derived.inspect_pinch.r && derived.inspect_pinch.r.socket, "inspect_pinch pose exists");
  assert.ok(derived.bolt_pinch && derived.bolt_pinch.r && derived.bolt_pinch.r.socket, "bolt_pinch pose exists");
  // Derived right thumb root fixes the raw pinch backward-splayed thumb (+Y) to natural inward opposition (-Y).
  assert.ok(derived.inspect_pinch.r.bones.finger1_1_r[1] < 0, "inspect_pinch thumb opposes inward");
  assert.ok(derived.bolt_pinch.r.bones.finger1_1_r[1] < 0, "bolt_pinch thumb opposes inward");

  const tl = JSON.parse(fs.readFileSync(path.join(ROOT, "assets/thermolock82.json"), "utf8"));
  const ac = [tl.assemblyCenterWorld[0], tl.assemblyCenterWorld[1] + 0.010, tl.assemblyCenterWorld[2]];
  const p17 = tl.parts.part_17;
  const eye = { pos: [0, 1.34, -1.82], yaw: 0 };
  const restR = [-0.507144, -0.480291, 0.715629];
  const part = {
    pos: [ac[0] + p17.installedPos[0], ac[1] + p17.installedPos[1], ac[2] + p17.installedPos[2]],
    quat: [0, 0, 0, 1]
  };
  const grip = { pos: [0.013, 0, 0], quat: [0, 0, 0, 1] };
  const sock = derived.bolt_pinch.r.socket;
  const hand = H.boltPinchWristFromPart(part, grip, sock, eye, H.BENCH_SURFACE_Y, H.BENCH_ARM, restR);
  const solved = H.solveBenchArm("r", hand, eye, H.BENCH_SURFACE_Y, H.BENCH_ARM);
  const arm = H.placeArm(solved.hand, solved.elbow, restR, H.BENCH_MAX_WRIST_BEND_DEG);
  assert.ok(solved.hand.pos[1] >= H.BENCH_SURFACE_Y + H.BENCH_WRIST_CLEARANCE - 1e-6, "bolt pinch wrist clears workbench");
  assert.ok(arm.bend <= 38.01, `bolt pinch wrist bend <= 38 deg (got ${arm.bend.toFixed(1)})`);
  const palmDir = H.qrot(H.qmul(solved.hand.quat, sock.quat), [0, 0, 1]);
  assert.ok(palmDir[1] < -0.1, `bolt pinch palm angles downward-left clear of housing ribs (palm.y=${palmDir[1].toFixed(3)})`);
});

test("createHands calibrates FP hand skin material to remove wrist saturation bands and bumpy fingertip speculars", () => {
  const mkBone = (name, pos, parent = null) => ({
    isBone: true, name, parent,
    position: { _a: pos.slice(), toArray() { return this._a.slice(); }, fromArray(a) { this._a = a.slice(); } },
    quaternion: { _q: [0, 0, 0, 1], fromArray(a) { this._q = a.slice(); } }
  });
  const foreL = mkBone("forearm_l", [-0.2, 1.1, 0.1]);
  const lowL = mkBone("lowerarm01_l", [-0.05, 0, 0], foreL);
  const wrL = mkBone("wrist_l", [-0.25, 0, 0], lowL);
  const foreR = mkBone("forearm_r", [0.2, 1.1, 0.1]);
  const lowR = mkBone("lowerarm01_r", [0.05, 0, 0], foreR);
  const wrR = mkBone("wrist_r", [0.25, 0, 0], lowR);
  const skinMat = {
    name: "mat_skin_fp_mechanic",
    specularIntensity: 0.90,
    normalScale: { x: 1, y: -1, set(a, b) { this.x = a; this.y = b; } },
    userData: {},
    needsUpdate: false
  };
  const nodes = [foreL, lowL, wrL, foreR, lowR, wrR, { isMesh: true, name: "fp_hands_mesh_mesh", material: skinMat, receiveShadow: false, frustumCulled: true }];
  const hands = { visible: true, traverse: (fn) => nodes.forEach(fn) };
  const scene = { add: () => {}, remove: () => {} };
  const THREE = { Vector3: function () {}, Quaternion: function () {} };

  const ctrl = H.createHands({ THREE, scene, hands, poses: POSES, active: () => false, eye: () => ({ pos: [0, 0, 0], yaw: 0 }), held: () => null });
  assert.ok(Math.abs(skinMat.normalScale.x) >= 0.35 && Math.abs(skinMat.normalScale.x) <= 0.98, "skin normalScale preserves dorsal tendons, knuckle folds and skin grain without bumpy spikes");
  assert.ok(skinMat.normalScale.y < 0, "skin normalScale preserves glTF Y sign");
  assert.ok(skinMat.specularIntensity <= 0.26, "skin specularIntensity calmed from glossy 0.90");
  assert.equal(skinMat.userData.__fpSkinChromaGuard, true, "skin shader installs close-up orange-band chroma guard and highlight shoulder");
  assert.equal(typeof skinMat.onBeforeCompile, "function", "skin shader attaches onBeforeCompile guard");
  const mockShader = { uniforms: {}, fragmentShader: "#include <lights_fragment_begin>\n#include <opaque_fragment>" };
  skinMat.onBeforeCompile(mockShader, null);
  assert.ok(mockShader.fragmentShader.includes("fpNailGloss") && mockShader.fragmentShader.includes("fpCreaseAo"), "skin shader restores satin nail gloss and baked crease AO");
  assert.ok(mockShader.fragmentShader.includes("fpPostAo") && mockShader.fragmentShader.includes("fpRbRel"), "skin shader grounds dim-scene dorsal AO and neutralizes orange chroma");
  assert.ok(mockShader.fragmentShader.includes("uFpRimShade") && mockShader.fragmentShader.includes("fpInnerRim"), "skin shader grounds inner curling steering fingertips inside wheel rim");
  assert.ok(mockShader.uniforms.uFpRimShade && typeof mockShader.uniforms.uFpRimShade.value === "number", "skin shader binds uFpRimShade uniform");
  assert.ok(mockShader.fragmentShader.includes("fpKnee") && mockShader.fragmentShader.includes("fpCap"), "skin shader includes photographic highlight shoulder");
  assert.ok(mockShader.fragmentShader.includes("fpHotOrange"), "skin shader includes wrist orange-band chroma guard");
  ctrl.dispose();
});

test("wheel and phone_cradle poses have symmetric inward-curved thumbs and low wrist bend (< 12 deg)", () => {
  for (const name of ["wheel", "phone_cradle", "handle", "relaxed"]) {
    const l = POSES.poses[name].l.bones;
    const r = POSES.poses[name].r.bones;
    for (const seg of ["finger1_1", "finger1_2", "finger1_3"]) {
      assert.ok(
        near(r[seg + "_r"], H.mirrorQuat(l[seg + "_l"]), 1e-4),
        `${name} ${seg} left/right thumbs must mirror symmetrically in fp_hand_poses.json`
      );
    }
  }
  const restL = [0.507144, -0.480291, 0.715629];
  const restR = [-0.507144, -0.480291, 0.715629];
  const poseLib = Object.assign({}, POSES.poses, H.buildDerivedPoses(POSES.poses));

  // Steering wheel wrists stay smooth and nearly straight (< 12 deg, guarded by CAR_MAX_WRIST_BEND_DEG <= 20).
  assert.ok(H.CAR_MAX_WRIST_BEND_DEG <= 20, "CAR_MAX_WRIST_BEND_DEG prevents outer-palm notch");
  assert.ok(H.PHONE_MAX_WRIST_BEND_DEG <= 20, "PHONE_MAX_WRIST_BEND_DEG prevents hypothenar wrist pinch");
  const eyeC = { pos: [0.0, 1.21, 0.22], yaw: 0 };
  const wheelTf = { pos: [0.0, 0.875, -0.43], quat: [0, 0, 0, 1] };
  const wL = H.carWheelHandPose("l", wheelTf, eyeC, poseLib, { driving: false, clock: 0, restAxis: restL });
  const wR = H.carWheelHandPose("r", wheelTf, eyeC, poseLib, { driving: false, clock: 0, restAxis: restR });
  assert.ok(H.placeArm(wL, wL.elbow, restL).bend < 12, "left steering wheel wrist stays < 12 deg");
  assert.ok(H.placeArm(wR, wR.elbow, restR).bend < 12, "right steering wheel wrist stays < 12 deg");

  // Phone PO left-hand cradle wrist stays smooth (< 15 deg) with zero hypothenar pinch.
  const dx = 1.28 - 1.22, dz = -2.54 - (-1.86);
  const yaw = Math.atan2(-dx, -dz);
  const eyeP = { pos: [1.22, 1.66, -1.86], yaw };
  const partP = { pos: [1.43, 1.612, -2.35], quat: [0.09, -0.23, -0.11, 0.96] };
  const gripP = { pos: [0, -0.008, 0.012], quat: [0, 0, Math.sin(Math.PI / 4), Math.cos(Math.PI / 4)] };
  const sockL = poseLib.phone_cradle.l.socket;
  const handP = H.phoneWristFromPart(partP, gripP, sockL, eyeP, H.PHONE_ARM, restL);
  const shLocal = [-H.PHONE_ARM.shoulder_r[0], H.PHONE_ARM.shoulder_r[1], H.PHONE_ARM.shoulder_r[2]];
  const c = Math.cos(yaw), sn = Math.sin(yaw);
  const shWorld = [eyeP.pos[0] + shLocal[0] * c + shLocal[2] * sn, eyeP.pos[1] + shLocal[1], eyeP.pos[2] - shLocal[0] * sn + shLocal[2] * c];
  const yq = [0, Math.sin(yaw / 2), 0, Math.cos(yaw / 2)];
  const poleWorld = H.qrot(yq, [-H.PHONE_ARM.pole_r[0], H.PHONE_ARM.pole_r[1], H.PHONE_ARM.pole_r[2]]);
  const elbowP = H.solveElbow(shWorld, handP.pos, H.PHONE_ARM.upper, H.PHONE_ARM.forearm, poleWorld);
  const armP = H.placeArm(handP, elbowP, restL, H.PHONE_MAX_WRIST_BEND_DEG);
  assert.ok(armP.bend < 15, `phone cradle wrist stays smooth (< 15 deg, got ${armP.bend.toFixed(1)})`);
});

test("inspect_pinch smooths the lower-pinky knuckle curl and skin guard sharpens macro crease AO and nail gloss", () => {
  const posesPy = fs.readFileSync(path.join(ROOT, "tools/blender/fp_hand_poses.py"), "utf8");
  const m = posesPy.match(/"inspect_pinch":\s*\{[\s\S]*?"pinky":\s*\((\d+),\s*(\d+),\s*(\d+)\)[\s\S]*?"spread":\s*\{[^}]*"pinky":\s*(\d+)/);
  assert.ok(m, "fp_hand_poses.py defines inspect_pinch pinky angles and spread");
  const [, mcp, pip, dip, spread] = m.map(Number);
  assert.ok(pip <= 52, `inspect_pinch pinky PIP stays smooth without an angular kink (got ${pip} deg)`);
  assert.ok(dip >= 32, `inspect_pinch pinky DIP completes an organic C-curve (got ${dip} deg)`);
  assert.ok(spread <= 6, `inspect_pinch pinky spread tucks organically beside ring finger (got ${spread} deg)`);

  // Exported JSON carries finite non-identity pinky curl quaternions on both hands.
  for (const side of ["l", "r"]) {
    const bones = POSES.poses.inspect_pinch[side].bones;
    for (const seg of ["finger5_1", "finger5_2", "finger5_3"]) {
      const q = bones[`${seg}_${side}`];
      assert.ok(Array.isArray(q) && q.length === 4, `inspect_pinch ${seg}_${side} quaternion exported`);
      assert.ok(Math.abs(Math.hypot(...q) - 1) < 1e-4, `inspect_pinch ${seg}_${side} is unit quaternion`);
    }
  }

  // Enhanced macro skin shader retains crisp crease AO (applied post-highlight-compression so bright lights never flatten dorsal tendons), calm valve-core highlight cap, inner steering-rim fingertip AO, and satin nail roughness recovery.
  const fpSrc = fs.readFileSync(path.join(ROOT, "fp_hands.js"), "utf8");
  assert.ok(fpSrc.includes("fp_skin_guard_r8"), "fp_hands.js uses updated working-hand dorsal relief skin shader key");
  assert.ok(fpSrc.includes("mix(0.48, 1.0, fpOrmPost.r)"), "fp_hands.js deepens macro dorsal tendon & knuckle crease AO post-compression");
  assert.ok(fpSrc.indexOf("fpPostAo") > fpSrc.indexOf("outgoingLight *= fpScale;"), "fpPostAo applies after highlight shoulder so dorsal anatomy never flattens under bright lamps");
  assert.ok(fpSrc.includes("float fpCap = 0.300;"), "fp_hands.js calms valve-core lower palm highlight shoulder");
  assert.ok(fpSrc.includes("uFpRimShade") && fpSrc.includes("uFpWheelCenterView"), "fp_hands.js shades inner curling steering fingertips inside wheel rim using view-space wheel center");
  assert.ok(fpSrc.includes("mix(material.roughness, 0.22, fpNailGloss * 0.92)"), "fp_hands.js gives nails crisp satin specular contrast");
  assert.ok(fpSrc.includes("!/button/i.test(mName)"), "fp_hands.js keeps horn/pearl cuff buttons separate from sleeve fabric swaps");
});

test("workbench controlsCardBlocked hides stale bench card at Step 20/20 complete and in Exploded View, and restores when exiting Exploded View with parts remaining", async () => {
  const vm = await import("node:vm");
  const html = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
  const fnMatch = html.match(/function benchControlsCardBlocked\([\s\S]*?\n  \}/);
  assert.ok(fnMatch, "game.html defines benchControlsCardBlocked helper");
  assert.ok(html.includes('if (kind === "bench" && benchControlsCardBlocked(cameraMode, state, SIM.getNextPart(state))) return true;'), "controlsCardBlocked delegates bench check to benchControlsCardBlocked");
  assert.ok(html.includes("benchControlsCardWatch"), "showControlsCard retries bench card when exiting Exploded View while parts remain");

  const sandbox = { SIM: { BOM_PARTS: Array.from({ length: 20 }, (_, i) => ({ idx: i + 1 })) } };
  vm.runInNewContext(fnMatch[0], sandbox);
  const blocked = sandbox.benchControlsCardBlocked;

  // Outside workbench: blocked.
  assert.equal(blocked("fp", { explodedView: false, installedParts: [1, 2, 3] }, { idx: 4 }), true);
  // Active assembly mid-bench (Step 6/20, Exploded View off): allowed.
  assert.equal(blocked("workbench", { explodedView: false, installedParts: [1, 2, 3, 4, 5] }, { idx: 6 }), false);
  // Exploded View active mid-assembly: blocked.
  assert.equal(blocked("workbench", { explodedView: true, installedParts: [1, 2, 3, 4, 5] }, { idx: 6 }), true);
  // Exiting Exploded View while parts remain: returns cleanly (unblocked).
  assert.equal(blocked("workbench", { explodedView: false, installedParts: [1, 2, 3, 4, 5] }, { idx: 6 }), false);
  // Step 20/20 complete (all 20 parts installed or nextPart === null): blocked even with Exploded View off.
  assert.equal(blocked("workbench", { explodedView: false, installedParts: Array.from({ length: 20 }, (_, i) => i + 1) }, null), true);
  assert.equal(blocked("workbench", { explodedView: false, installedParts: [1, 2] }, null), true);
  // Step 20/20 complete in Exploded View: blocked.
  assert.equal(blocked("workbench", { explodedView: true, installedParts: Array.from({ length: 20 }, (_, i) => i + 1) }, null), true);
});

test("workbench hands retract cleanly out of frame in Exploded View and after Step 20/20 completion, and return when exiting Exploded View mid-assembly", () => {
  assert.equal(H.shouldRetractWorkbenchHands({ workbenchState: { explodedView: false, installedParts: [1, 2, 3] } }), false);
  assert.equal(H.shouldRetractWorkbenchHands({ workbenchState: { explodedView: true, installedParts: [1, 2, 3] } }), true);
  assert.equal(H.shouldRetractWorkbenchHands({ workbenchState: { explodedView: false, installedParts: Array.from({ length: 20 }, (_, i) => i + 1) } }), true);
  assert.equal(H.shouldRetractWorkbenchHands({ workbenchState: { explodedView: false, step: 20, totalSteps: 20 } }), true);
  assert.equal(H.shouldRetractWorkbenchHands({}, { __EPIPHANY__: { getExplodedState: () => ({ active: false, animFactor: 0.45 }) } }), true);
  assert.equal(H.shouldRetractWorkbenchHands({}, { __EPIPHANY__: { getExplodedState: () => ({ active: false, animFactor: 0 }), getState: () => ({ explodedView: false, installedParts: [1, 2] }) } }), false);

  const mkBone = (name, pos, parent = null) => ({
    isBone: true, name, parent,
    position: { _a: pos.slice(), toArray() { return this._a.slice(); }, fromArray(a) { this._a = a.slice(); } },
    quaternion: { _q: [0, 0, 0, 1], fromArray(a) { this._q = a.slice(); } }
  });
  const foreL = mkBone("forearm_l", [0.363, 1.243, 0.021]);
  const lowL = mkBone("lowerarm01_l", [0, 0, 0], foreL);
  const wrL = mkBone("wrist_l", [0.133, -0.126, 0.188], lowL);
  const foreR = mkBone("forearm_r", [-0.363, 1.243, 0.021]);
  const lowR = mkBone("lowerarm01_r", [0, 0, 0], foreR);
  const wrR = mkBone("wrist_r", [-0.133, -0.126, 0.188], lowR);
  const nodes = [foreL, lowL, wrL, foreR, lowR, wrR];
  const hands = { visible: true, traverse: (fn) => nodes.forEach(fn) };
  const scene = { add: () => {}, remove: () => {}, getObjectByName: () => null };
  const mkV3 = (a = [0, 0, 0]) => ({ _a: a.slice(), toArray() { return this._a.slice(); } });
  const mkQ = (q = [0, 0, 0, 1]) => ({ _q: q.slice(), toArray() { return this._q.slice(); } });
  const THREE = { Vector3: function () { return mkV3(); }, Quaternion: function () { return mkQ(); } };

  let exploded = false;
  let installedCount = 12;
  const boltTarget = {
    object: {
      getWorldPosition(out) { out._a = [0.16, 0.96, -2.35]; return out; },
      getWorldQuaternion(out) { out._q = [0, 0, 0, 1]; return out; }
    },
    grip: { pos: mkV3([0, 0, 0]), quat: mkQ([0, 0, 0, 1]) },
    hand: "pinch",
    kind: "part"
  };

  const ctrl = H.createHands({
    THREE, scene, hands, poses: POSES,
    benchTopY: 0.904,
    active: () => true,
    mode: () => "workbench",
    workbenchState: () => ({ explodedView: exploded, installedParts: Array.from({ length: installedCount }, (_, i) => i + 1) }),
    eye: () => ({ pos: [0, 1.22, -2.10], yaw: 0 }),
    held: () => boltTarget
  });

  // Mid-assembly (Step 12/20, Exploded View off): right hand reaches forward to pinch the bolt.
  ctrl.update(0.016);
  ctrl.update(0.25);
  assert.equal(hands.visible, true, "hands stay visible while assembling mid-step");
  const activeWristZ = H.qrot(foreR.quaternion._q, [-0.133, -0.126, 0.188])[2] + foreR.position.toArray()[2];
  assert.ok(activeWristZ < -2.20, `active assembly hand reaches over bench (${activeWristZ.toFixed(3)})`);

  // Toggle Exploded View on: hand smoothly retracts and hides cleanly even if held() still reports a bolt.
  exploded = true;
  for (let i = 0; i < 20; i++) ctrl.update(0.03);
  assert.equal(hands.visible, false, "Exploded View retracts and hides workbench hands cleanly");

  // Exit Exploded View while still at Step 12/20: hand returns smoothly to resume assembly.
  exploded = false;
  ctrl.update(0.016);
  ctrl.update(0.25);
  assert.equal(hands.visible, true, "exiting Exploded View mid-assembly restores workbench hands");
  const resumedWristZ = H.qrot(foreR.quaternion._q, [-0.133, -0.126, 0.188])[2] + foreR.position.toArray()[2];
  assert.ok(resumedWristZ < -2.20, `resumed assembly hand returns cleanly to bench (${resumedWristZ.toFixed(3)})`);

  // Reach Step 20/20 completion: hand retracts and hides cleanly even with Exploded View off.
  installedCount = 20;
  for (let i = 0; i < 20; i++) ctrl.update(0.03);
  assert.equal(hands.visible, false, "completed assembly (20/20) retracts and hides workbench hands cleanly");
  ctrl.dispose();
});

test("workbench right forearm arches cleanly over Part #16 Cover Flange mat bounding box across Steps 1-15", () => {
  const tl = JSON.parse(fs.readFileSync(path.join(ROOT, "assets/thermolock82.json"), "utf8"));
  const V = require("../assembly_verbs.js");
  const poseLib = Object.assign({}, POSES.poses, H.buildDerivedPoses(POSES.poses));
  const BENCH_Y = H.BENCH_SURFACE_Y;
  const ac = [tl.assemblyCenterWorld[0], tl.assemblyCenterWorld[1] + 0.010, tl.assemblyCenterWorld[2]];
  const p16Box = H.defaultPart16Box([0, BENCH_Y, -2.48]);
  const restR = [-0.507144, -0.480291, 0.715629];

  // isPart16OnMat tracks whether Cover Flange #16 is still sitting on the mat and not currently held.
  assert.equal(H.isPart16OnMat({ workbenchState: { installedParts: [1, 2, 3, 4, 5] } }), true);
  assert.equal(H.isPart16OnMat({ workbenchState: { installedParts: [1, 2, 3, 4, 5] } }, null, { id: 16 }), false);
  assert.equal(H.isPart16OnMat({ workbenchState: { installedParts: [1, 2, 3, 4, 5] } }, null, { object: { name: "part_16" } }), false);
  assert.equal(H.isPart16OnMat({ workbenchState: { installedParts: Array.from({ length: 16 }, (_, i) => i + 1) } }), false);

  const BORE_YAW = (24 * Math.PI) / 180;
  const effPitch = 0.42 - 0.045;
  const eyeBore = {
    pos: [
      ac[0] + Math.sin(BORE_YAW) * Math.cos(effPitch) * 0.72,
      ac[1] + Math.sin(effPitch) * 0.72 + 0.08,
      ac[2] + Math.cos(BORE_YAW) * Math.cos(effPitch) * 0.72
    ],
    yaw: BORE_YAW
  };
  const eyeFront = {
    pos: [ac[0], ac[1] + Math.sin(0.42) * 0.72 + 0.08, ac[2] + Math.cos(0.42) * 0.72],
    yaw: 0
  };

  const benchOpts = { obstacle: p16Box, clearRadius: H.BENCH_PART16_CLEAR_RADIUS };
  for (let idx = 1; idx <= 15; idx++) {
    const p = tl.parts["part_" + String(idx).padStart(2, "0")];
    const handName = V.THERMOLOCK_VERBS[idx].hand;
    const gripName = handName === "pinch" ? "bolt_pinch" : handName;
    const sock = poseLib[gripName].r.socket;
    const seatPos = [ac[0] + p.installedPos[0], ac[1] + p.installedPos[1], ac[2] + p.installedPos[2]];
    const partTf = { pos: seatPos, quat: [0, 0, 0, 1] };
    const gripTf = { pos: [0, 0, 0], quat: [0, 0, 0, 1] };
    const eye = idx >= 5 ? eyeBore : eyeFront;

    const hand = handName === "pinch"
      ? H.boltPinchWristFromPart(partTf, gripTf, sock, eye, BENCH_Y, H.BENCH_ARM, restR, benchOpts)
      : H.benchWristFromPart(partTf, gripTf, sock, eye, BENCH_Y, H.BENCH_ARM, restR, "r", Object.assign({ allowAxisFlip: handName === "bottle" || handName === "pen" }, benchOpts));
    const solved = H.solveBenchArm("r", hand, eye, BENCH_Y, H.BENCH_ARM, benchOpts);
    let arm = H.placeArm(solved.hand, solved.elbow, restR, H.BENCH_MAX_WRIST_BEND_DEG);
    const gripWorld = solved.hand.pos.map((v, i) => v + H.qrot(solved.hand.quat, sock.pos)[i]);
    let finalWrist = gripWorld.map((v, i) => v - H.qrot(H.qmul(arm.fore, arm.wrist), sock.pos)[i]);
    const refinedElbow = H.clearBenchObstacleElbow(finalWrist, solved.elbow, p16Box, eye, H.BENCH_PART16_CLEAR_RADIUS);
    arm = H.placeArm(solved.hand, refinedElbow, restR, H.BENCH_MAX_WRIST_BEND_DEG);
    finalWrist = gripWorld.map((v, i) => v - H.qrot(H.qmul(arm.fore, arm.wrist), sock.pos)[i]);

    const aim = sub(finalWrist, refinedElbow);
    const al = len(aim) || 1;
    const sleeveEnd = finalWrist.map((v, i) => v - (aim[i] / al) * 0.48);
    const clearance = H.segmentDistanceToBox(finalWrist, sleeveEnd, p16Box);
    // Every bore-view step (5..15) clears Part #16 cleanly (>= 5.5 cm centerline distance -> visible daylight outside sleeve),
    // and every step 1..15 keeps elbow above Part #16's top and below eye height.
    assert.ok(refinedElbow[1] > p16Box.max[1] + 0.04, `Step ${idx} elbow Y (${refinedElbow[1].toFixed(3)}) clears Part #16 top (${p16Box.max[1].toFixed(3)})`);
    assert.ok(refinedElbow[1] < eye.pos[1] - 0.05, `Step ${idx} elbow Y (${refinedElbow[1].toFixed(3)}) stays below camera eye (${eye.pos[1].toFixed(3)})`);
    const minReq = idx >= 5 ? 0.065 : 0.035;
    assert.ok(
      clearance.minD >= minReq,
      `Step ${idx} (${handName}) forearm centerline clears Part #16 by >= ${(minReq * 100).toFixed(1)} cm (got ${(clearance.minD * 100).toFixed(1)} cm)`
    );
  }

  // Verify createHands ignores a dyno-replica part_16 (without userData.partIdx === 16) and clears the real workbench part_16 (shifted by benchDx).
  const mkBone = (name, pos, parent = null) => ({
    isBone: true, name, parent,
    position: { _a: pos.slice(), toArray() { return this._a.slice(); }, fromArray(a) { this._a = a.slice(); } },
    quaternion: { _q: [0, 0, 0, 1], fromArray(a) { this._q = a.slice(); } }
  });
  const foreL = mkBone("forearm_l", [0.363, 1.243, 0.021]);
  const lowL = mkBone("lowerarm01_l", [0, 0, 0], foreL);
  const wrL = mkBone("wrist_l", [0.133, -0.126, 0.188], lowL);
  const foreR = mkBone("forearm_r", [-0.363, 1.243, 0.021]);
  const lowR = mkBone("lowerarm01_r", [0, 0, 0], foreR);
  const wrR = mkBone("wrist_r", [-0.133, -0.126, 0.188], lowR);
  const nodes = [foreL, lowL, wrL, foreR, lowR, wrR];
  const hands = { visible: true, traverse: (fn) => nodes.forEach(fn) };
  const mkV3 = (a = [0, 0, 0]) => ({ _a: a.slice(), get x() { return this._a[0]; }, get y() { return this._a[1]; }, get z() { return this._a[2]; }, toArray() { return this._a.slice(); } });
  const mkQ = (q = [0, 0, 0, 1]) => ({ _q: q.slice(), toArray() { return this._q.slice(); } });
  const benchDx = 1.05;
  // Dyno replica clones part_16 with userData.partIdx === 16 too, but at 0.56x scale (~0.065 m tall) off to the left.
  const dynoReplicaP16 = { name: "part_16", parent: {}, visible: true, userData: { partIdx: 16 }, _box: { min: [0.47, 0.93, -2.39], max: [0.53, 0.995, -2.33] } };
  const realBenchP16 = {
    name: "part_16",
    parent: {},
    visible: true,
    userData: { partIdx: 16 },
    _box: { min: [p16Box.min[0] + benchDx, p16Box.min[1], p16Box.min[2]], max: [p16Box.max[0] + benchDx, p16Box.max[1], p16Box.max[2]] }
  };
  const sceneObjects = [dynoReplicaP16, realBenchP16];
  const scene = {
    add: () => {},
    remove: () => {},
    getObjectByName: (n) => sceneObjects.find((o) => o.name === n) || null,
    traverse: (fn) => sceneObjects.forEach(fn)
  };
  const THREE = {
    Vector3: function () { return mkV3(); },
    Quaternion: function () { return mkQ(); },
    Box3: function () {
      this.min = mkV3(); this.max = mkV3(); this._empty = true;
      this.setFromObject = (o) => {
        if (o && o._box) { this.min = mkV3(o._box.min); this.max = mkV3(o._box.max); this._empty = false; }
        return this;
      };
      this.isEmpty = () => this._empty;
    }
  };
  const step6Target = {
    object: {
      getWorldPosition(out) { out._a = [ac[0] + benchDx + 0.008, ac[1], ac[2]]; return out; },
      getWorldQuaternion(out) { out._q = [0, 0, 0, 1]; return out; }
    },
    grip: { pos: mkV3([0, 0, 0]), quat: mkQ([0, 0, 0, 1]) },
    hand: "pinch",
    kind: "part"
  };
  const eyeShifted = { pos: [eyeBore.pos[0] + benchDx, eyeBore.pos[1], eyeBore.pos[2]], yaw: eyeBore.yaw };
  const ctrl = H.createHands({
    THREE, scene, hands, poses: POSES,
    benchTopY: BENCH_Y,
    active: () => true,
    mode: () => "workbench",
    workbenchState: () => ({ explodedView: false, installedParts: [1, 2, 3, 4, 5] }),
    eye: () => eyeShifted,
    held: () => step6Target
  });
  ctrl.update(0.016);
  ctrl.update(0.35);
  const forePos = foreR.position.toArray();
  const foreQuat = foreR.quaternion._q;
  const wristW = H.qrot(foreQuat, [-0.133, -0.126, 0.188]).map((v, i) => v + forePos[i]);
  const foreAim = H.qrot(foreQuat, restR);
  const sleeveEnd = wristW.map((v, i) => v - foreAim[i] * 0.48);
  const liveDist = H.segmentDistanceToBox(wristW, sleeveEnd, realBenchP16._box).minD;
  assert.ok(liveDist >= 0.070, `live createHands clears benchDx-shifted Part #16 (ignoring dyno replica) by >= 7.0 cm (got ${(liveDist * 100).toFixed(1)} cm)`);
  ctrl.dispose();
});
