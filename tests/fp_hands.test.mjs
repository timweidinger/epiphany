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
