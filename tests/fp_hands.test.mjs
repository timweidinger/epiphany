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
