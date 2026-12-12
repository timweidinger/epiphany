import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import crypto from "node:crypto";
import { createRequire } from "node:module";
import { parseGlb, forEachPrimitive, collisionSources, mat4Mul, nodeLocalMatrix, loadDraco, decodePrimitive } from "../tools/build_collision.mjs";

const require = createRequire(import.meta.url);
const FP = require("../fp_controls.js");
const collision = JSON.parse(fs.readFileSync(new URL("../assets/garage_collision.json", import.meta.url), "utf8"));
const sources = collisionSources(new URL("..", import.meta.url).pathname);

const T = FP.TUNING;
const R = T.bodyRadius;
const REGEN = "Rebuild it: bash build.sh && node tools/build_collision.mjs";

function world() {
  const nav = FP.createNav(collision, T.spawn);
  return { nav, ctl: FP.createController(nav) };
}

// Walks for `seconds` at `fps` with fixed input, calling each(pose) after every frame.
function walk(ctl, forward, right, seconds, fps, each) {
  ctl.setMove(forward, right);
  const frames = Math.round(seconds * fps);
  for (let i = 0; i < frames; i++) {
    ctl.step(1 / fps);
    if (each) each(ctl.getPose(), i);
  }
  ctl.setMove(0, 0);
  return ctl.getPose();
}

// Yaw that faces the point (x, z) from (fromX, fromZ).
function yawToward(fromX, fromZ, x, z) { return Math.atan2(-(x - fromX), -(z - fromZ)); }

// XZ bounds of each object in the collision sources, read from the accessor bounds (no mesh decoding needed).
function glbFootprints() {
  const out = {};
  for (const src of sources) {
    const { json } = parseGlb(fs.readFileSync(src.file));
    forEachPrimitive(json, function (name, m, prim) {
      if (src.skip.has(name)) return;
      const acc = json.accessors[prim.attributes.POSITION];
      const b = out[name] || (out[name] = [Infinity, Infinity, -Infinity, -Infinity]);
      for (let i = 0; i < 8; i++) {
        const x = i & 1 ? acc.max[0] : acc.min[0], y = i & 2 ? acc.max[1] : acc.min[1], z = i & 4 ? acc.max[2] : acc.min[2];
        const wx = m[0] * x + m[4] * y + m[8] * z + m[12], wz = m[2] * x + m[6] * y + m[10] * z + m[14];
        b[0] = Math.min(b[0], wx); b[1] = Math.min(b[1], wz); b[2] = Math.max(b[2], wx); b[3] = Math.max(b[3], wz);
      }
    }, src.nameDepth);
  }
  return out;
}

test("collision map was built from the current garage GLBs", () => {
  const current = sources.map(function (src) {
    return { path: src.path, sha256: crypto.createHash("sha256").update(fs.readFileSync(src.file)).digest("hex") };
  });
  assert.deepEqual(collision.sources, current, "assets/garage_collision.json is stale: a garage GLB was added or changed. " + REGEN);
});

test("each collider matches its object in the garage GLBs", () => {
  const { nav } = world();
  const real = glbFootprints();
  for (const name of ["workbench", "prop_car", "metal_shelving", "metal_shelving_bay", "red_tool_chest", "prop_house_door"]) {
    const stored = collision.footprints[name], box = real[name];
    assert.ok(stored && box, name + " must exist in both the collision map and the garage GLBs. " + REGEN);
    for (let i = 0; i < 4; i++) {
      const inside = i < 2 ? stored[i] >= box[i] - 0.03 : stored[i] <= box[i] + 0.03;
      assert.ok(inside, name + " collider extends past its mesh bounds. " + REGEN);
      assert.ok(Math.abs(stored[i] - box[i]) < 0.6, name + " collider no longer lines up with its mesh. " + REGEN);
    }
    const cx = (box[0] + box[2]) / 2, cz = (box[1] + box[3]) / 2;
    assert.ok(!nav.canStand(cx, cz, R), name + " must block the player");
  }
});

test("the walkable floor is sealed inside the room and contains the spawn point", () => {
  const { nav } = world();
  assert.ok(nav.canStand(T.spawn.x, T.spawn.z, R), "spawn must be on open floor");
  let standable = 0;
  for (let z = collision.z0; z < collision.z0 + collision.rows * collision.cell; z += collision.cell) {
    for (let x = collision.x0; x < collision.x0 + collision.cols * collision.cell; x += collision.cell) {
      if (!nav.canStand(x, z, R)) continue;
      standable++;
      assert.ok(x > collision.room.x[0] && x < collision.room.x[1] && z > collision.room.z[0] && z < collision.room.z[1],
        "standable point outside the walls at " + x.toFixed(2) + ", " + z.toFixed(2));
    }
  }
  assert.ok(standable * collision.cell * collision.cell > 12, "at least 12 square meters of floor must be walkable");
});

test("walking straight at every obstacle and wall never enters it", () => {
  const aims = Object.entries(collision.footprints).map(([name, b]) => [name, (b[0] + b[2]) / 2, (b[1] + b[3]) / 2]);
  aims.push(["left wall", -9, 0], ["right wall", 9, 0], ["back wall", 0, -9], ["garage door wall", 0, 9], ["corner", 9, 9], ["far corner", -9, -9]);
  for (const [name, x, z] of aims) {
    const { nav, ctl } = world();
    ctl.setPose({ x: T.spawn.x, z: T.spawn.z, yaw: yawToward(T.spawn.x, T.spawn.z, x, z), pitch: 0 });
    walk(ctl, 1, 0, 8, 60, function (p) {
      assert.ok(nav.distance(p.x, p.z) >= R - 0.006, "entered " + name + " at " + p.x.toFixed(2) + ", " + p.z.toFixed(2));
    });
  }
});

test("the player slides along a wall without sticking or jitter", () => {
  const { ctl } = world();
  const door = collision.footprints.garage_door;
  assert.ok(ctl.setPose({ x: -0.5, z: door[1] - 0.8, yaw: -3 * Math.PI / 4, pitch: 0 })); // facing the garage door at 45 degrees, heading +x
  const xs = [], zs = [];
  walk(ctl, 1, 0, 2.5, 60, function (p) { xs.push(p.x); zs.push(p.z); });
  const tail = zs.slice(-60);
  // The door's hinge barrels stand about 15 mm proud of its inside face, so the slide follows them
  assert.ok(Math.max(...tail) - Math.min(...tail) < 0.02, "while sliding, the distance to the wall stays steady");
  assert.ok(Math.abs(tail[0] - (door[1] - R)) < 0.06, "the player stops one body radius from the door");
  for (let i = xs.length - 60; i < xs.length; i++) assert.ok(xs[i] > xs[i - 1], "sliding keeps moving along the wall every frame");
  const slideSpeed = xs[xs.length - 1] - xs[xs.length - 61];
  assert.ok(slideSpeed > 0.9, "slide speed along the wall was " + slideSpeed.toFixed(2) + " m/s");
});

test("walking is frame-rate independent", () => {
  const ends = [8, 30, 60, 144].map(function (fps) { // 8 fps: a slow machine still walks at full speed
    const { ctl } = world();
    ctl.setPose({ x: 1.2, z: 2.2, yaw: 0.1, pitch: 0 });
    const p = walk(ctl, 1, 0.4, 1.5, fps);
    return [p.x, p.z];
  });
  for (const e of ends) {
    assert.ok(Math.hypot(e[0] - ends[2][0], e[1] - ends[2][1]) < 0.01, "end points differ by frame rate: " + JSON.stringify(ends));
  }
});

test("walk, careful and crouch speeds, with a gentle start and stop", () => {
  const open = world().ctl;
  open.setPose({ x: 1.2, z: 2.6, yaw: 0, pitch: 0 });
  assert.ok(walk(open, 1, 0, 0.1, 60).speed < 1.0, "does not jump to full speed in 0.1 s");
  assert.ok(Math.abs(walk(open, 1, 0, 0.9, 60).speed - T.walkSpeed) < 0.03, "reaches 1.4 m/s within a second");
  const stopStart = open.getPose().z;
  walk(open, 0, 0, 0.6, 60);
  const coast = Math.abs(open.getPose().z - stopStart);
  assert.ok(coast > 0.05 && coast < 0.2, "eases to a stop over a short distance, was " + coast.toFixed(3) + " m");
  assert.equal(open.getPose().speed, 0);

  const bench = collision.footprints.workbench;
  const near = world().ctl;
  assert.ok(near.setPose({ x: -0.3, z: bench[3] + 0.45, yaw: -Math.PI / 2, pitch: 0 })); // along the bench front
  assert.ok(Math.abs(walk(near, 1, 0, 0.6, 60).speed - T.carefulSpeed) < 0.05, "careful pace along the bench");

  const low = world().ctl;
  low.setPose({ x: 1.2, z: 2.6, yaw: 0, pitch: 0 });
  low.setCrouching(true);
  const crouched = walk(low, 1, 0, 1.0, 60);
  assert.ok(Math.abs(crouched.speed - T.crouchSpeed) < 0.03, "crouch pace");
  assert.ok(Math.abs(crouched.eyeY - T.eyeCrouch) < 0.03, "crouched eye height");
});

test("look: sensitivity, invert, pitch clamp and yaw wrap", () => {
  const { ctl } = world();
  ctl.setPose({ x: T.spawn.x, z: T.spawn.z, yaw: 0, pitch: 0 });
  ctl.look(100, 0);
  assert.ok(Math.abs(ctl.getPose().yaw + 100 * T.radPerPixel) < 1e-9, "moving the mouse right turns right by a fixed angle per count");
  ctl.settings.sensitivity = 2;
  ctl.look(-100, 50);
  assert.ok(Math.abs(ctl.getPose().yaw - 100 * T.radPerPixel) < 1e-9);
  assert.ok(Math.abs(ctl.getPose().pitch + 100 * T.radPerPixel) < 1e-9, "moving the mouse down looks down");
  ctl.settings.invertY = true;
  ctl.look(0, 50);
  assert.ok(Math.abs(ctl.getPose().pitch) < 1e-9, "invert Y reverses the vertical axis");
  ctl.look(0, 1e6);
  assert.equal(ctl.getPose().pitch, T.pitchLimit);
  ctl.look(0, -1e6);
  assert.equal(ctl.getPose().pitch, -T.pitchLimit);
  ctl.look(5000, 0);
  assert.ok(Math.abs(ctl.getPose().yaw) <= Math.PI, "yaw stays within one turn");
});

test("every Act 1 station has a standing spot within arm's reach", () => {
  const { nav } = world();
  for (const name of ["workbench", "prop_dyno_rig", "box_root", "prop_phone", "prop_car", "prop_house_door", "garage_door"]) {
    const b = collision.footprints[name];
    let best = Infinity;
    for (let z = b[1] - 1; z <= b[3] + 1; z += 0.04) for (let x = b[0] - 1; x <= b[2] + 1; x += 0.04) {
      if (!nav.canStand(x, z, R)) continue;
      best = Math.min(best, Math.hypot(Math.max(b[0] - x, 0, x - b[2]), Math.max(b[1] - z, 0, z - b[3])));
    }
    assert.ok(best < 0.75, name + ": nearest standing spot is " + best.toFixed(2) + " m away");
  }
});

test("a saved pose restores only onto open floor", () => {
  const { ctl } = world();
  const car = collision.footprints.prop_car;
  assert.equal(ctl.setPose({ x: (car[0] + car[2]) / 2, z: (car[1] + car[3]) / 2, yaw: 1, pitch: 0 }), false, "inside the car");
  assert.equal(ctl.getPose().x, T.spawn.x);
  assert.equal(ctl.setPose({ x: 40, z: 0, yaw: 0, pitch: 0 }), false, "outside the garage");
  assert.equal(ctl.setPose({ x: NaN, z: 0 }), false);
  assert.equal(ctl.setPose({ x: 1.5, z: 1.5, yaw: 2, pitch: -0.4, crouch: true }), true);
  assert.deepEqual(ctl.getSavePose(), { x: 1.5, z: 1.5, yaw: 2, pitch: -0.4, crouch: true });
});

test("footsteps follow the distance walked and stop when the player is blocked", () => {
  const nav = FP.createNav(collision, T.spawn);
  const steps = [];
  const ctl = FP.createController(nav, { onFootstep: function (speed, crouched, left) { steps.push(left); } });
  ctl.setPose({ x: 1.2, z: 2.6, yaw: 0, pitch: 0 });
  const start = ctl.getPose().z;
  walk(ctl, 1, 0, 3, 60);
  const dist = Math.abs(ctl.getPose().z - start);
  assert.ok(Math.abs(steps.length - dist / 0.756) <= 1.5, steps.length + " steps over " + dist.toFixed(2) + " m");
  assert.notEqual(steps[0], steps[1], "feet alternate");
  ctl.setPose({ x: 2.0, z: 2.6, yaw: Math.PI, pitch: 0 }); // facing the garage door
  walk(ctl, 1, 0, 2, 60);
  steps.length = 0;
  walk(ctl, 1, 0, 2, 60);
  assert.equal(steps.length, 0, "no footsteps while pushing against the door");
});

test("head bob is small and can be turned off", () => {
  const { ctl } = world();
  ctl.setPose({ x: 1.2, z: 2.6, yaw: 0, pitch: 0 });
  let lo = Infinity, hi = -Infinity;
  walk(ctl, 1, 0, 2, 60, function (p) { lo = Math.min(lo, p.eyeY); hi = Math.max(hi, p.eyeY); });
  assert.ok(hi - lo > 0.004 && hi - lo <= T.bobHeight + 1e-9, "bob travel was " + (hi - lo).toFixed(4) + " m");
  ctl.setPose({ x: 1.2, z: 2.6, yaw: 0, pitch: 0 });
  ctl.settings.headBob = false;
  walk(ctl, 1, 0, 2, 60, function (p) { assert.equal(p.eyeY, T.eyeStand); });
});

test("looking down leans the head over the bench but never into tall objects", () => {
  const { nav, ctl } = world();
  const bench = collision.footprints.workbench;
  assert.ok(ctl.setPose({ x: (bench[0] + bench[2]) / 2, z: bench[3] + R + 0.02, yaw: 0, pitch: -1.2 })); // at the bench, looking down at it
  walk(ctl, 0, 0, 1, 60);
  const over = ctl.getPose();
  assert.ok(over.z - over.eyeZ > 0.2, "the head leans over the bench top");
  assert.ok(over.eyeY < T.eyeStand - 0.08, "and dips");

  ctl.settings.lookLean = false;
  walk(ctl, 0, 0, 1, 60);
  const upright = ctl.getPose();
  assert.ok(Math.abs(upright.z - upright.eyeZ) < 1e-6 && upright.eyeY === T.eyeStand, "with the lean turned off the head stays over the feet");
  ctl.settings.lookLean = true;

  const shelf = collision.footprints.metal_shelving;
  ctl.setPose({ x: T.spawn.x, z: T.spawn.z, yaw: yawToward(T.spawn.x, T.spawn.z, (shelf[0] + shelf[2]) / 2, (shelf[1] + shelf[3]) / 2), pitch: -1.2 });
  walk(ctl, 1, 0, 8, 60, function (p) {
    assert.ok(nav.headDistance(p.eyeX, p.eyeZ) >= T.headRadius - 0.006, "head entered the shelving");
  });
});

// World matrix of the named node, and the car's triangles in world space, from whichever source GLB holds the car.
async function carWorld() {
  const draco = await loadDraco();
  for (const src of sources) {
    if (src.skip.has("prop_car")) continue;
    const { json, bin } = parseGlb(fs.readFileSync(src.file));
    let nodeMatrix = null;
    const find = function (idx, parent) {
      const n = json.nodes[idx], w = mat4Mul(parent, nodeLocalMatrix(n));
      if (n.name === "prop_car") nodeMatrix = w;
      (n.children || []).forEach(function (c) { find(c, w); });
    };
    json.scenes[json.scene || 0].nodes.forEach(function (i) { find(i, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]); });
    if (!nodeMatrix) continue;
    const tris = [];
    forEachPrimitive(json, function (name, m, prim) {
      if (name !== "prop_car") return;
      const { pos, idx } = decodePrimitive(draco, json, bin, prim);
      for (let t = 0; t < idx.length; t++) tris.push(xf(m, [pos[idx[t] * 3], pos[idx[t] * 3 + 1], pos[idx[t] * 3 + 2]]));
    }, src.nameDepth);
    return { nodeMatrix, tris };
  }
  return null;
}
function xf(m, v) {
  return [m[0] * v[0] + m[4] * v[1] + m[8] * v[2] + m[12], m[1] * v[0] + m[5] * v[1] + m[9] * v[2] + m[13], m[2] * v[0] + m[6] * v[1] + m[10] * v[2] + m[14]];
}
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
// Distance from p to triangle abc (closest point by Voronoi regions).
function pointTriangle(p, a, b, c) {
  const ab = sub(b, a), ac = sub(c, a), ap = sub(p, a);
  const d1 = dot(ab, ap), d2 = dot(ac, ap);
  const at = (q) => Math.hypot(...sub(p, q));
  const lerp = (u, v, t) => [u[0] + (v[0] - u[0]) * t, u[1] + (v[1] - u[1]) * t, u[2] + (v[2] - u[2]) * t];
  if (d1 <= 0 && d2 <= 0) return at(a);
  const bp = sub(p, b), d3 = dot(ab, bp), d4 = dot(ac, bp);
  if (d3 >= 0 && d4 <= d3) return at(b);
  const vc = d1 * d4 - d3 * d2;
  if (vc <= 0 && d1 >= 0 && d3 <= 0) return at(lerp(a, b, d1 / (d1 - d3)));
  const cp = sub(p, c), d5 = dot(ab, cp), d6 = dot(ac, cp);
  if (d6 >= 0 && d5 <= d6) return at(c);
  const vb = d5 * d2 - d1 * d6;
  if (vb <= 0 && d2 >= 0 && d6 <= 0) return at(lerp(a, c, d2 / (d2 - d6)));
  const va = d3 * d6 - d5 * d4;
  if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) return at(lerp(b, c, (d4 - d3) / ((d4 - d3) + (d5 - d6))));
  const den = 1 / (va + vb + vc), v = vb * den, w = vc * den;
  return at([a[0] + ab[0] * v + ac[0] * w, a[1] + ab[1] * v + ac[1] * w, a[2] + ab[2] * v + ac[2] * w]);
}
// Fraction along o -> o + dir where the segment first meets triangle abc, or Infinity.
function segmentTriangle(o, dir, a, b, c) {
  const e1 = sub(b, a), e2 = sub(c, a), h = cross(dir, e2), det = dot(e1, h);
  if (Math.abs(det) < 1e-12) return Infinity;
  const s = sub(o, a), u = dot(s, h) / det;
  if (u < 0 || u > 1) return Infinity;
  const q = cross(s, e1), v = dot(dir, q) / det;
  if (v < 0 || u + v > 1) return Infinity;
  const t = dot(e2, q) / det;
  return t >= 0 && t <= 1 ? t : Infinity;
}

test("every car close-up spot is in open air at the car's current placement", async () => {
  const { nav } = world();
  const car = await carWorld();
  assert.ok(car, "prop_car must exist in the garage GLBs");
  for (const [name, spot] of Object.entries(FP.CAR_SPOTS)) {
    const eye = xf(car.nodeMatrix, spot.eye), look = xf(car.nodeMatrix, spot.look);
    assert.ok(FP.spotIsClear(nav, eye[0], eye[1], eye[2], "prop_car"), name + " eye " + eye.map(v => v.toFixed(2)) + " is inside a wall or another object");
    let nearest = Infinity, firstHit = Infinity;
    const dir = sub(look, eye);
    for (let i = 0; i < car.tris.length; i += 3) {
      const a = car.tris[i], b = car.tris[i + 1], c = car.tris[i + 2];
      if (Math.hypot(...cross(sub(b, a), sub(c, a))) < 1e-10) continue; // degenerate: no area to hit
      nearest = Math.min(nearest, pointTriangle(eye, a, b, c));
      firstHit = Math.min(firstHit, segmentTriangle(eye, dir, a, b, c));
    }
    assert.ok(nearest >= 0.05, name + " eye is " + nearest.toFixed(3) + " m from the car body (needs 5 cm)");
    assert.ok(firstHit > 0.6, name + ": the car body blocks the view " + (firstHit * 100).toFixed(0) + "% of the way to its target");
  }
});

test("every garage close-up spot is in open air after the room layout moves", () => {
  const { nav } = world();
  const GW = require("../garage_world.js");
  for (const [name, spot] of Object.entries(FP.GARAGE_SPOTS)) {
    const eye = spot.moveWith ? GW.movePoint(spot.moveWith, spot.eye) : spot.eye;
    assert.ok(FP.spotIsClear(nav, eye[0], eye[1], eye[2], null), name + " eye " + eye.map(v => v.toFixed(2)) + " is inside a wall or an object");
  }
});

test("station look-around eases into its limits without a hard stop and comes straight back", () => {
  const lim = 0.7;
  let a = 0;
  const path = [];
  for (let i = 0; i < 40; i++) { a = FP.softTurn(a, 0.05, lim); path.push(a); } // 2 rad of mouse motion
  assert.ok(path.every((v, i) => i === 0 || v > path[i - 1]), "keeps turning outward, slower and slower");
  assert.ok(a < lim && a > lim * 0.98, "approaches the limit but never reaches it: " + a);
  assert.ok(FP.softTurn(0, 0.05, lim) > 0.0499, "near the center the turn is one to one");
  const back = FP.softTurn(a, -0.1, lim);
  assert.ok(Math.abs(back - (a - 0.1)) < 1e-12, "turning back toward the center is one to one");
  const across = FP.softTurn(0.1, -0.3, lim);
  assert.ok(across < -0.19 && across > -0.2, "crossing the center continues on the other side: " + across);
  assert.ok(Math.abs(FP.softTurn(a, 50, lim)) < lim, "a huge flick still stays inside the limit");
});

// A small stub space: a 6 m by 4 m room split by a wall at z = 0 with a 1 m doorway at x -0.5 to 0.5.
function stubSpace() {
  const cell = 0.08, x0 = -3.24, z0 = -2.24, cols = 81, rows = 56;
  const walls = [[-3, -2, 3, -2], [3, -2, 3, 2], [3, 2, -3, 2], [-3, 2, -3, -2], [-3, 0, -0.5, 0], [0.5, 0, 3, 0]];
  const seg = (px, pz, w) => {
    const ex = w[2] - w[0], ez = w[3] - w[1], t = Math.max(0, Math.min(1, ((px - w[0]) * ex + (pz - w[1]) * ez) / (ex * ex + ez * ez)));
    return Math.hypot(px - w[0] - ex * t, pz - w[1] - ez * t);
  };
  const q = new Uint8Array(cols * rows);
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
    const px = x0 + (c + 0.5) * cell, pz = z0 + (r + 0.5) * cell;
    const outside = px < -3 || px > 3 || pz < -2 || pz > 2;
    const d = outside ? 0 : Math.min(...walls.map(w => seg(px, pz, w)));
    q[r * cols + c] = Math.min(255, Math.floor(d / 0.0025));
  }
  const field = Buffer.from(q).toString("base64");
  return { cell, x0, z0, cols, rows, fieldStep: 0.0025, bodyField: field, headField: field, footprints: {}, room: { x: [-3, 3], z: [-2, 2] } };
}
const STUB_DOOR = { hinge: [-0.5, 0], width: 1.0, thickness: 0.045, closedYaw: 0, openYaw: Math.PI / 2 };

test("another space's map drops in, with its own spawn", () => {
  const spawn = { x: 0, z: -1.2, yaw: Math.PI, pitch: 0 };
  const { ctl } = world();
  ctl.setNav(FP.createNav(stubSpace(), spawn));
  assert.equal(ctl.setPose({ x: 2.9, z: 1.9, yaw: 0, pitch: 0 }), false, "a pose inside the stub's wall is refused");
  const p = ctl.getPose();
  assert.ok(Math.abs(p.x - spawn.x) < 1e-9 && Math.abs(p.z - spawn.z) < 1e-9, "and falls back to the stub's spawn, not the garage's");
  const end = walk(ctl, 1, 0, 2.5, 60); // spawn faces +z, through the doorway
  assert.ok(end.z > 0.8, "walks through the open doorway into the other half: z " + end.z.toFixed(2));
  ctl.setNav(FP.createNav(FP.roomCollision(-2, -1, 2, 1), { x: 0, z: 0, yaw: -Math.PI / 2, pitch: 0 }));
  ctl.setPose(null);
  const wall = walk(ctl, 1, 0, 3, 60); // yaw -pi/2 faces +x
  assert.ok(wall.x > 1.7 && wall.x < 1.8, "a box room built in code stops the player one body radius from its wall: x " + wall.x.toFixed(3));
});

test("a closed door blocks its doorway, an open one lets the player through, and a swinging leaf pushes them clear", () => {
  const nav = FP.createNav(stubSpace(), { x: 0, z: -1.2 });
  const ctl = FP.createController(nav);
  nav.setBlockers([FP.doorBlocker(Object.assign({ open: 0 }, STUB_DOOR))]);
  ctl.setPose({ x: 0.1, z: -1.2, yaw: Math.PI, pitch: 0 });
  const blocked = walk(ctl, 1, 0, 3, 60);
  assert.ok(blocked.z < -0.2 && blocked.z > -0.3, "stops one body radius short of the closed door: z " + blocked.z.toFixed(3));
  nav.setBlockers([FP.doorBlocker(Object.assign({ open: 1 }, STUB_DOOR))]);
  const through = walk(ctl, 1, 0, 2, 60);
  assert.ok(through.z > 0.8, "walks through once it is open: z " + through.z.toFixed(2));
  // Standing in the swing while the door opens: the leaf pushes the player out instead of trapping them.
  nav.setBlockers([FP.doorBlocker(Object.assign({ open: 0 }, STUB_DOOR))]);
  ctl.setPose({ x: -0.35, z: 0.3, yaw: 0, pitch: 0 });
  nav.setBlockers([FP.doorBlocker(Object.assign({ open: 1 }, STUB_DOOR))]);
  walk(ctl, 0, 0, 0.1, 60);
  const p = ctl.getPose();
  assert.ok(nav.distance(p.x, p.z) >= R - 0.006, "pushed clear of the leaf: " + nav.distance(p.x, p.z).toFixed(3));
});

test("one key press reaches one handler: the first that takes it stops the event for everyone else", () => {
  const press = () => ({ prevented: false, stopped: false, preventDefault() { this.prevented = true; }, stopImmediatePropagation() { this.stopped = true; } });
  const calls = [];
  const keys = FP.createKeyDispatcher();
  keys.add("bench", () => { calls.push("bench"); return false; });
  keys.add("leave station", () => { calls.push("leave station"); return true; });
  keys.add("first person", () => { calls.push("first person"); return true; });
  const e = press();
  assert.equal(keys.handle(e), "leave station");
  assert.deepEqual(calls, ["bench", "leave station"], "the first person handler never sees a press the station took");
  assert.ok(e.stopped && e.prevented, "a taken press is stopped, so listeners outside the dispatcher do not see it either");

  const overlay = FP.createKeyDispatcher(), seen = [];
  overlay.add("overlay", () => "pass");
  overlay.add("first person", () => { seen.push("first person"); return true; });
  const o = press();
  assert.equal(overlay.handle(o), "pass");
  assert.deepEqual(seen, [], "with an overlay open no handler in the dispatcher acts");
  assert.ok(!o.stopped && !o.prevented, "and the press goes on, untouched, to the overlay's own listener");

  const none = FP.createKeyDispatcher();
  none.add("bench", () => false);
  const n = press();
  assert.equal(none.handle(n), null);
  assert.ok(!n.stopped && !n.prevented, "a press nobody takes is left alone (browser shortcuts keep working)");
});

test("stationary dynamic NPC colliders block head-on walking and slide smoothly around the torso", () => {
  const nav = FP.createNav(FP.roomCollision(-4, -4, 4, 4), { x: 0, z: 2 });
  const ctl = FP.createController(nav);
  const npcR = 0.26;
  const npcs = [{ x: 0, z: 0, radius: npcR, moving: false }];
  nav.setDynamicColliders(() => npcs);

  assert.equal(nav.canStand(0, 0, R), false, "cannot stand inside a stationary NPC");
  assert.equal(nav.canStand(0, 0.4, R), false, "cannot stand within combined body radii");
  assert.equal(nav.canStand(0, 0.7, R), true, "can stand outside combined radii");

  // Head-on walk toward stationary NPC at (0, 0) from (0, 2) facing -z (yaw 0).
  assert.ok(ctl.setPose({ x: 0, z: 2, yaw: 0, pitch: 0 }));
  walk(ctl, 1, 0, 3, 60, function (p) {
    const d = Math.hypot(p.x - npcs[0].x, p.z - npcs[0].z);
    assert.ok(d >= R + npcR - 0.006, "clipped into stationary NPC: center distance " + d.toFixed(3));
  });
  const stopped = ctl.getPose();
  assert.ok(stopped.z > R + npcR - 0.01 && stopped.z < R + npcR + 0.05, "stops cleanly outside NPC body: z " + stopped.z.toFixed(3));

  // Glancing walk offset in +x: slides around the NPC and continues past z = 0.
  assert.ok(ctl.setPose({ x: 0.22, z: 1.5, yaw: 0, pitch: 0 }));
  const slid = walk(ctl, 1, 0, 3, 60, function (p) {
    const d = Math.hypot(p.x - npcs[0].x, p.z - npcs[0].z);
    assert.ok(d >= R + npcR - 0.006, "clipped into NPC while sliding: " + d.toFixed(3));
  });
  assert.ok(slid.z < -0.5, "slides smoothly past the NPC instead of sticking: z " + slid.z.toFixed(3));

  // Clearing dynamic colliders lets the player walk straight through (0, 0).
  nav.setDynamicColliders(null);
  assert.ok(ctl.setPose({ x: 0, z: 1.5, yaw: 0, pitch: 0 }));
  const cleared = walk(ctl, 1, 0, 2, 60);
  assert.ok(cleared.z < -0.5, "walks freely once dynamic colliders are cleared: z " + cleared.z.toFixed(3));
});

test("a moving NPC nudges a standing player aside in open space and never traps them in a narrow doorway", () => {
  // 1. Open room: moving NPC approaches head-on along +x toward standing player at (0.8, 0).
  const openNav = FP.createNav(FP.roomCollision(-4, -4, 4, 4), { x: 0, z: 0 });
  const openCtl = FP.createController(openNav);
  const npcR = 0.26;
  const walker = { x: -0.5, z: 0, radius: npcR, moving: true, dirX: 1, dirZ: 0 };
  openNav.setDynamicColliders(() => [walker]);
  assert.ok(openCtl.setPose({ x: 0.8, z: 0, yaw: Math.PI / 2, pitch: 0 }));
  for (let i = 0; i < 120; i++) {
    walker.x += 1.2 / 60;
    openCtl.step(1 / 60);
  }
  const nudged = openCtl.getPose();
  assert.ok(Math.abs(nudged.z) > 0.2, "standing player is gently nudged sideways out of the walker's path: z " + nudged.z.toFixed(3));
  assert.ok(openNav.distance(nudged.x, nudged.z) >= R - 0.006, "nudged player stays clear of walls and walker");

  // 2. Narrow 1 m doorway (stubSpace): player and moving NPC meet directly inside the 1 m doorway jambs (x = -0.5..0.5, z = 0).
  const doorNav = FP.createNav(stubSpace(), { x: 0, z: -1.2 });
  const doorCtl = FP.createController(doorNav);
  const dale = { x: 0, z: 0.45, radius: npcR, moving: true, dirX: 0, dirZ: -1 };
  doorNav.setDynamicColliders(() => [dale]);
  assert.ok(doorCtl.setPose({ x: 0, z: -0.55, yaw: Math.PI, pitch: 0 })); // facing +z directly through the doorway
  doorCtl.setMove(1, 0);
  for (let i = 0; i < 150; i++) {
    dale.z -= 1.2 / 60;
    // Aim toward the doorway target (0, 1.2) like a player walking through the door.
    const cur = doorCtl.getPose();
    if (cur.z < 1.0) doorCtl.setLook(yawToward(cur.x, cur.z, 0, 1.2), 0);
    doorCtl.step(1 / 60);
    const p = doorCtl.getPose();
    // Static walls remain solid even while passing Dale in the doorway.
    doorNav.setDynamicColliders(null);
    const wallDist = doorNav.distance(p.x, p.z);
    doorNav.setDynamicColliders(() => [dale]);
    assert.ok(wallDist >= R - 0.006, "player pushed into doorway wall: " + wallDist.toFixed(3));
  }
  doorCtl.setMove(0, 0);
  const through = doorCtl.getPose();
  assert.ok(through.z > 0.8, "moving NPC in a narrow doorway never traps the player: z " + through.z.toFixed(3));

  // 2b. Standing directly inside the 1 m doorway while a moving NPC walks through it: never pushed into wall or frozen.
  const standNav = FP.createNav(stubSpace(), { x: 0, z: -1.2 });
  const standCtl = FP.createController(standNav);
  const dalePass = { x: 0, z: 0.7, radius: npcR, moving: true, dirX: 0, dirZ: -1 };
  standNav.setDynamicColliders(() => [dalePass]);
  assert.ok(standCtl.setPose({ x: 0, z: 0, yaw: Math.PI, pitch: 0 }));
  for (let i = 0; i < 90; i++) {
    dalePass.z -= 1.2 / 60;
    standCtl.step(1 / 60);
    const p = standCtl.getPose();
    standNav.setDynamicColliders(null);
    const wallDist = standNav.distance(p.x, p.z);
    standNav.setDynamicColliders(() => [dalePass]);
    assert.ok(wallDist >= R - 0.006, "standing player in doorway pushed into wall: " + wallDist.toFixed(3));
  }
  // After Dale passes through the doorway, the player can immediately walk freely through the doorway into the next room.
  const mid = standCtl.getPose();
  standCtl.setLook(yawToward(mid.x, mid.z, 0, 0), 0);
  walk(standCtl, 1, 0, 0.8, 60);
  const mid2 = standCtl.getPose();
  standCtl.setLook(yawToward(mid2.x, mid2.z, 0, 1.2), 0);
  const afterPass = walk(standCtl, 1, 0, 1.5, 60);
  assert.ok(afterPass.z > 0.8, "player is free to walk after moving NPC passes through doorway: z " + afterPass.z.toFixed(3));

  // 3. If a moving NPC stops while overlapping a player near a wall, the player can still walk out and escape.
  const cornerNav = FP.createNav(stubSpace(), { x: 0, z: -1.2 });
  const cornerCtl = FP.createController(cornerNav);
  const stuckNpc = { x: 0.25, z: -0.25, radius: npcR, moving: false };
  cornerNav.setDynamicColliders(() => [stuckNpc]);
  assert.ok(cornerCtl.setPose({ x: 0, z: -1.2, yaw: 0, pitch: 0 }));
  // Simulate NPC stopping close to player against the dividing wall.
  cornerNav.setDynamicColliders(null);
  assert.ok(cornerCtl.setPose({ x: 0.1, z: -0.35, yaw: Math.PI, pitch: 0 }));
  cornerNav.setDynamicColliders(() => [stuckNpc]);
  // Turn away toward -z (yaw 0) and walk clear.
  cornerCtl.setLook(0, 0);
  const escaped = walk(cornerCtl, 1, 0, 1.5, 60);
  assert.ok(escaped.z < -1.0, "player can always walk away from an accidental overlap: z " + escaped.z.toFixed(3));
});

test("station look-around keeps #fpLookHint hidden while still allowing click-to-look on the canvas", () => {
  const listeners = { doc: {}, win: {}, canvas: {} };
  const add = (bag) => (ev, fn) => { (bag[ev] = bag[ev] || []).push(fn); };
  const bodyClasses = new Set();
  const appended = [];
  let lockRequests = 0;
  const canvas = {
    ownerDocument: null,
    addEventListener: add(listeners.canvas),
    requestPointerLock: () => { lockRequests++; }
  };
  const doc = {
    pointerLockElement: null,
    body: {
      appendChild: (el) => { appended.push(el); return el; },
      classList: {
        contains: (c) => bodyClasses.has(c),
        toggle: (c, on) => { const v = on === undefined ? !bodyClasses.has(c) : !!on; if (v) bodyClasses.add(c); else bodyClasses.delete(c); return v; }
      }
    },
    createElement: (tag) => ({ tagName: tag, id: "", textContent: "", style: { cssText: "", display: "" } }),
    addEventListener: add(listeners.doc),
    exitPointerLock: () => { doc.pointerLockElement = null; },
    defaultView: {
      addEventListener: add(listeners.win),
      matchMedia: () => ({ matches: false }),
      localStorage: { getItem: () => null, setItem: () => {} }
    }
  };
  canvas.ownerDocument = doc;
  const T = {
    Vector3: class V3 { constructor(x = 0, y = 0, z = 0) { this.x = x; this.y = y; this.z = z; } set(x, y, z) { this.x = x; this.y = y; this.z = z; return this; } copy(v) { return this.set(v.x, v.y, v.z); } add(v) { this.x += v.x; this.y += v.y; this.z += v.z; return this; } sub(v) { this.x -= v.x; this.y -= v.y; this.z -= v.z; return this; } applyQuaternion() { return this; } },
    Quaternion: class Q { copy() { return this; } multiply() { return this; } invert() { return this; } setFromAxisAngle() { return this; } setFromEuler() { return this; } setFromRotationMatrix() { return this; } slerpQuaternions() { return this; } },
    Euler: class E { set() { return this; } },
    Matrix4: class M4 { lookAt() { return this; } },
    Ray: class Ray {},
    Box3: class Box3 {},
    Sphere: class Sphere {},
    Raycaster: class RC { constructor() { this.ray = { origin: { set() {} }, direction: { set() {} } }; } setFromCamera() {} intersectObjects() { return []; } },
    Vector2: class V2 {}
  };
  const cam = { position: new T.Vector3(), quaternion: new T.Quaternion(), up: new T.Vector3(0, 1, 0), updateMatrixWorld() {} };
  const ctl = FP.createGarageControls({
    THREE: T,
    camera: cam,
    canvas: canvas,
    scene: {},
    fallbackBox: [-2, -2, 2, 2],
    getTargets: () => [],
    keyDispatch: true
  });
  const hint = appended.find((el) => el.id === "fpLookHint");
  assert.ok(hint, "fpLookHint element created");
  ctl.setMode(false);
  ctl.beginStationLook(0.6, 0.4);
  assert.equal(hint.style.display, "none", "station view must not show 'Click to look around' over the dyno glass");
  ctl.applyStationLook(cam);
  for (const fn of listeners.canvas.mousedown || []) fn({ button: 0 });
  assert.equal(lockRequests, 1, "clicking the canvas in station view still requests pointer lock");
});

function makeMockBrowserEnv(opts) {
  const o = opts || {};
  const listeners = { doc: {}, win: {}, canvas: {} };
  const add = (bag) => (ev, fn) => { (bag[ev] = bag[ev] || []).push(fn); };
  const bodyClasses = new Set();
  const reducedState = { matches: !!o.reducedMotion, listeners: [] };
  const canvas = {
    ownerDocument: null,
    addEventListener: add(listeners.canvas),
    requestPointerLock: () => {}
  };
  const doc = {
    pointerLockElement: null,
    body: {
      appendChild: (el) => el,
      classList: {
        contains: (c) => bodyClasses.has(c),
        toggle: (c, on) => { const v = on === undefined ? !bodyClasses.has(c) : !!on; if (v) bodyClasses.add(c); else bodyClasses.delete(c); return v; }
      }
    },
    createElement: (tag) => ({ tagName: tag, id: "", textContent: "", style: { cssText: "", display: "" } }),
    addEventListener: add(listeners.doc),
    exitPointerLock: () => { doc.pointerLockElement = null; },
    defaultView: {
      addEventListener: add(listeners.win),
      matchMedia: (q) => q === "(prefers-reduced-motion: reduce)"
        ? { get matches() { return reducedState.matches; }, addEventListener: (_, fn) => reducedState.listeners.push(fn) }
        : { matches: false },
      localStorage: { getItem: () => null, setItem: () => {} }
    }
  };
  canvas.ownerDocument = doc;
  class V3 {
    constructor(x = 0, y = 0, z = 0) { this.x = x; this.y = y; this.z = z; }
    set(x, y, z) { this.x = x; this.y = y; this.z = z; return this; }
    copy(v) { return this.set(v.x, v.y, v.z); }
    clone() { return new V3(this.x, this.y, this.z); }
    add(v) { this.x += v.x; this.y += v.y; this.z += v.z; return this; }
    sub(v) { this.x -= v.x; this.y -= v.y; this.z -= v.z; return this; }
    lerpVectors(a, b, t) { return this.set(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t, a.z + (b.z - a.z) * t); }
    applyQuaternion() { return this; }
    distanceTo(v) { return Math.hypot(this.x - v.x, this.y - v.y, this.z - v.z); }
    length() { return Math.hypot(this.x, this.y, this.z); }
    dot(v) { return this.x * v.x + this.y * v.y + this.z * v.z; }
  }
  class E {
    constructor(x = 0, y = 0, z = 0, order = "YXZ") { this.x = x; this.y = y; this.z = z; this.order = order; }
    set(x, y, z) { this.x = x; this.y = y; this.z = z; return this; }
  }
  class Q {
    constructor() { this.euler = { x: 0, y: 0, z: 0 }; }
    copy(q) { this.euler = Object.assign({}, q.euler); return this; }
    multiply() { return this; }
    invert() { return this; }
    setFromAxisAngle() { return this; }
    setFromEuler(e) { this.euler = { x: e.x, y: e.y, z: e.z }; return this; }
    setFromRotationMatrix() { return this; }
    slerpQuaternions(a, b, t) {
      this.euler = {
        x: a.euler.x + (b.euler.x - a.euler.x) * t,
        y: a.euler.y + (b.euler.y - a.euler.y) * t,
        z: a.euler.z + (b.euler.z - a.euler.z) * t
      };
      return this;
    }
  }
  const THREE = {
    Vector3: V3,
    Quaternion: Q,
    Euler: E,
    Matrix4: class M4 { lookAt() { return this; } copy() { return this; } invert() { return this; } },
    Ray: class Ray { constructor() { this.origin = new V3(); this.direction = new V3(0, 0, -1); } copy(r) { this.origin.copy(r.origin); this.direction.copy(r.direction); return this; } },
    Box3: class Box3 {},
    Sphere: class Sphere {},
    Raycaster: class RC { constructor() { this.ray = new THREE.Ray(); } setFromCamera() {} intersectObjects() { return []; } },
    Vector2: class V2 {}
  };
  const cam = {
    position: new V3(),
    quaternion: new Q(),
    up: new V3(0, 1, 0),
    updateMatrixWorld() {},
    getWorldPosition(out) { return out.copy(this.position); },
    getWorldDirection(out) { return out.set(0, 0, -1); }
  };
  const scene = { visible: true, children: [] };
  const ctl = FP.createGarageControls({
    THREE,
    camera: cam,
    canvas,
    scene,
    fallbackBox: [-6, -6, 6, 6],
    getTargets: () => [],
    keyDispatch: true
  });
  return { ctl, cam, doc, canvas, listeners, THREE, reducedState };
}

test("distance-locked stride phase advances by ds / strideLength, alternates feet, and freezes when blocked", () => {
  const nav = FP.createNav(FP.roomCollision(-6, -6, 6, 6), { x: 0, z: 4 });
  const events = [];
  const ctl = FP.createController(nav, {
    onFootstep: function (speed, crouched, leftFoot, meta) {
      events.push({ speed, crouched, leftFoot, meta });
    }
  });
  assert.ok(ctl.setPose({ x: 0, z: 4, yaw: 0, pitch: 0 }));
  const phaseStart = ctl.getStridePhase();
  assert.equal(phaseStart, 0.5);
  assert.equal(ctl.getSpeed(), 0);

  const zStart = ctl.getPose().z;
  walk(ctl, 1, 0, 3.0, 60);
  const dist = Math.abs(ctl.getPose().z - zStart);
  const expectedAdvance = dist / T.strideLength;
  assert.ok(Math.abs((ctl.getStridePhase() - phaseStart) - expectedAdvance) < 0.08,
    "stride phase advance " + (ctl.getStridePhase() - phaseStart).toFixed(3) + " matches dist/strideLength " + expectedAdvance.toFixed(3));
  assert.ok(events.length >= 4, "fires synchronized footsteps while walking");
  for (let i = 1; i < events.length; i++) {
    assert.notEqual(events[i].leftFoot, events[i - 1].leftFoot, "footsteps alternate left and right");
    assert.notEqual(events[i].meta.pitchBias, events[i - 1].meta.pitchBias, "left/right cadence carries pitch variation");
  }

  // Push straight into the north wall (z = -6): stride phase, bob, sway, and roll stay zeroed with no fake bobbing.
  assert.ok(ctl.setPose({ x: 0, z: -6 + R + 0.02, yaw: 0, pitch: 0 }));
  walk(ctl, 1, 0, 0.5, 60); // settle flush against wall
  events.length = 0;
  const blockedPhase = ctl.getStridePhase();
  walk(ctl, 1, 0, 2.0, 60, function (p) {
    assert.equal(p.speed, 0, "blocked player has zero ground speed");
    assert.equal(p.eyeY, T.eyeStand, "zero vertical bob when blocked against wall");
    assert.equal(p.sway, 0, "zero lateral sway when blocked against wall");
    assert.equal(p.roll, 0, "zero gait roll when blocked against wall");
  });
  assert.equal(ctl.getStridePhase(), blockedPhase, "stride phase never advances against a wall");
  assert.equal(events.length, 0, "no footsteps fire against a wall");
});

test("figure-8 gait biomechanics: asymmetric heel-strike bob, half-frequency sway, subtle roll, and damped strafe lean", () => {
  const nav = FP.createNav(FP.roomCollision(-8, -8, 8, 8), { x: 0, z: 6 });
  const ctl = FP.createController(nav);
  assert.ok(ctl.setPose({ x: 0, z: 6, yaw: 0, pitch: 0 }));
  let minY = Infinity, maxY = -Infinity, minSway = Infinity, maxSway = -Infinity, maxAbsRoll = 0;
  const samples = [];
  walk(ctl, 1, 0, 3.0, 60, function (p) {
    minY = Math.min(minY, p.eyeY);
    maxY = Math.max(maxY, p.eyeY);
    minSway = Math.min(minSway, p.sway);
    maxSway = Math.max(maxSway, p.sway);
    maxAbsRoll = Math.max(maxAbsRoll, Math.abs(p.roll));
    if (p.speed > 1.35) samples.push({ phase: p.stridePhase, bob: T.eyeStand - p.eyeY, sway: p.sway, roll: p.roll });
  });
  assert.ok(maxY - minY > 0.010 && maxY - minY <= T.bobHeight + 1e-9, "vertical bob travel ~0.014 m: " + (maxY - minY).toFixed(4));
  assert.ok(maxSway > 0.005 && minSway < -0.005, "lateral hip sway alternates both left and right: " + minSway.toFixed(4) + ".." + maxSway.toFixed(4));
  assert.ok(Math.abs(maxSway) <= T.swayAmp + 1e-9 && Math.abs(minSway) <= T.swayAmp + 1e-9, "lateral sway stays within swayAmp");
  assert.ok(maxAbsRoll > 0.002 && maxAbsRoll <= T.gaitRollAmp + 0.001, "gait roll stays whisper-subtle: " + maxAbsRoll.toFixed(4));

  // Verify asymmetry: sharper trough near heel strike (frac ~ 0) than crest near mid-stance (frac ~ 0.5).
  const nearStrike = samples.filter((s) => { const f = s.phase % 1; return f < 0.06 || f > 0.94; });
  const nearMid = samples.filter((s) => Math.abs((s.phase % 1) - 0.5) < 0.06);
  const strikeAvg = nearStrike.reduce((a, b) => a + b.bob, 0) / nearStrike.length;
  const midAvg = nearMid.reduce((a, b) => a + b.bob, 0) / nearMid.length;
  assert.ok(strikeAvg > 0.011 && midAvg < 0.0015, "heel-strike dip (" + strikeAvg.toFixed(4) + ") vs soft mid-stance crest (" + midAvg.toFixed(4) + ")");

  // Strafe right and left: smooth damped strafe roll within <= 0.007 rad and opposite polarity.
  assert.ok(ctl.setPose({ x: 0, z: 0, yaw: 0, pitch: 0 }));
  ctl.settings.headBob = true;
  let rightRoll = 0;
  walk(ctl, 0, 1, 0.5, 60, function (p) { rightRoll = p.roll; });
  assert.ok(rightRoll < -0.002 && Math.abs(rightRoll) <= 0.011, "strafing right leans right cleanly: " + rightRoll.toFixed(4));

  assert.ok(ctl.setPose({ x: 0, z: 0, yaw: 0, pitch: 0 }));
  let leftRoll = 0;
  walk(ctl, 0, -1, 0.5, 60, function (p) { leftRoll = p.roll; });
  assert.ok(leftRoll > 0.002 && Math.abs(leftRoll) <= 0.011, "strafing left leans left cleanly: " + leftRoll.toFixed(4));

  // Strafing into a wall produces zero strafe roll (driven by actual ground lateral velocity).
  assert.ok(ctl.setPose({ x: 8 - R - 0.01, z: 0, yaw: 0, pitch: 0 }));
  walk(ctl, 0, 1, 0.6, 60);
  const blockedStrafe = walk(ctl, 0, 1, 0.6, 60);
  assert.equal(blockedStrafe.roll, 0, "no strafe lean when blocked against wall");
});

test("setPose, setLook, and non-seated enterFocus stay deterministically zeroed while standing and seated breathe gently", () => {
  const { ctl, cam, THREE } = makeMockBrowserEnv();
  assert.ok(ctl.setPose({ x: 0, z: 2, yaw: 0.4, pitch: -0.1 }));
  assert.equal(cam.position.x, 0);
  assert.equal(cam.position.y, T.eyeStand);
  assert.equal(cam.position.z, 2);
  assert.equal(cam.quaternion.euler.z, 0, "zero roll after setPose");

  // Walk to build velocity, bob, sway, and roll, then setPose must zero every residual immediately.
  ctl.update(1 / 60, true);
  ctl.setMoveKey("f", true);
  for (let i = 0; i < 60; i++) ctl.update(1 / 60, true);
  ctl.setMoveKey("f", false);
  assert.ok(ctl.setPose({ x: 1, z: 1, yaw: 0.2, pitch: 0 }));
  const afterReset = ctl.getPose();
  assert.equal(afterReset.speed, 0);
  assert.equal(afterReset.roll, 0);
  assert.equal(afterReset.sway, 0);
  assert.equal(afterReset.breathY, 0);
  assert.equal(afterReset.breathPitch, 0);
  assert.equal(afterReset.eyeY, T.eyeStand);

  // Standing calm breathing emerges gently after settle hold (~0.35 s) and stays within +/-0.0022 m and +/-0.0012 rad.
  let maxBreathY = 0, minBreathY = 0, maxBreathPitch = 0;
  for (let i = 0; i < 300; i++) {
    ctl.update(1 / 60, true);
    const p = ctl.getPose();
    maxBreathY = Math.max(maxBreathY, p.breathY);
    minBreathY = Math.min(minBreathY, p.breathY);
    maxBreathPitch = Math.max(maxBreathPitch, Math.abs(p.breathPitch));
  }
  assert.ok(maxBreathY > 0.0015 && maxBreathY <= T.breathAmpY + 1e-9, "standing breathing rise: " + maxBreathY.toFixed(5));
  assert.ok(minBreathY < -0.0015 && minBreathY >= -T.breathAmpY - 1e-9, "standing breathing fall: " + minBreathY.toFixed(5));
  assert.ok(maxBreathPitch > 0.0008 && maxBreathPitch <= T.breathAmpPitch + 1e-9, "standing breathing pitch: " + maxBreathPitch.toFixed(5));

  // Non-seated enterFocus (station close-up) zeroes breathing and keeps camera rock-solid.
  const fPos = new THREE.Vector3(0.5, 1.35, -1.2);
  const fLook = new THREE.Vector3(0.5, 1.0, -2.0);
  ctl.enterFocus(fPos, fLook, { instant: true });
  for (let i = 0; i < 180; i++) {
    ctl.update(1 / 60, true);
    assert.equal(cam.position.y, fPos.y, "focus station camera Y stays rock-solid with zero breathing");
    assert.equal(ctl.getPose().breathY, 0, "focus station zeros breathY");
    assert.equal(ctl.getPose().breathPitch, 0, "focus station zeros breathPitch");
  }
  ctl.exitFocus();

  // Seated mode (sitIn) is exact on instant frame and gently breathes once settled.
  const seatNode = {
    updateWorldMatrix() {},
    getWorldPosition(out) { return out.set(0, 1.15, 0); },
    getWorldQuaternion(out) { return out; }
  };
  const standNode = {
    updateWorldMatrix() {},
    getWorldPosition(out) { return out.set(0.8, 0, 0); },
    getWorldQuaternion(out) { return out; }
  };
  assert.equal(ctl.sitIn(seatNode, standNode, { instant: true }), true);
  ctl.update(1 / 60, true);
  assert.equal(cam.position.y, 1.15, "instant sitIn frame is deterministically exact");
  let seatMaxDelta = 0;
  for (let i = 0; i < 240; i++) {
    ctl.update(1 / 60, true);
    seatMaxDelta = Math.max(seatMaxDelta, Math.abs(cam.position.y - 1.15));
  }
  assert.ok(seatMaxDelta > 0.0012 && seatMaxDelta <= T.breathAmpY + 1e-9, "seated breathing stays subtle and alive: " + seatMaxDelta.toFixed(5));
});

test("prefers-reduced-motion disables bob, sway, roll, and breathing while preserving walking and footsteps", () => {
  const { ctl, cam } = makeMockBrowserEnv({ reducedMotion: true });
  assert.equal(ctl.isReducedMotion(), true);
  assert.ok(ctl.setPose({ x: 0, z: 3, yaw: 0, pitch: 0 }));
  for (let i = 0; i < 240; i++) {
    ctl.update(1 / 60, true);
    const p = ctl.getPose();
    assert.equal(p.breathY, 0, "reduced motion disables standing breathing Y");
    assert.equal(p.breathPitch, 0, "reduced motion disables standing breathing pitch");
    assert.equal(cam.position.y, T.eyeStand, "camera Y stays flat under reduced motion");
  }

  // Controller-level reducedMotion check while walking and strafing.
  const nav = FP.createNav(FP.roomCollision(-6, -6, 6, 6), { x: 0, z: 3 });
  const steps = [];
  const raw = FP.createController(nav, { reducedMotion: true, onFootstep: () => steps.push(1) });
  assert.ok(raw.setPose({ x: 0, z: 3, yaw: 0, pitch: 0 }));
  walk(raw, 1, 0.5, 2.0, 60, function (p) {
    assert.equal(p.eyeY, T.eyeStand, "zero vertical bob under reduced motion");
    assert.equal(p.sway, 0, "zero lateral sway under reduced motion");
    assert.equal(p.roll, 0, "zero roll under reduced motion");
    assert.equal(p.breathY, 0, "zero breathing under reduced motion");
  });
  assert.ok(steps.length >= 2, "footstep audio callbacks still fire under reduced motion");
});

test("pointer-lock mouse look is 1:1 with zero lag on the very next frame", () => {
  const { ctl, cam, doc, canvas, listeners } = makeMockBrowserEnv();
  ctl.update(1 / 60, true);
  assert.ok(ctl.setPose({ x: 0, z: 0, yaw: 0, pitch: 0 }));
  doc.pointerLockElement = canvas;
  for (const fn of listeners.doc.pointerlockchange || []) fn();
  // First mousemove after lock is skipped (browser jump guard), second applies immediately 1:1.
  for (const fn of listeners.doc.mousemove || []) fn({ movementX: 50, movementY: 0 });
  for (const fn of listeners.doc.mousemove || []) fn({ movementX: 100, movementY: 25 });
  ctl.update(1 / 60, true);
  const expectedYaw = -100 * T.radPerPixel;
  const expectedPitch = -25 * T.radPerPixel;
  assert.ok(Math.abs(cam.quaternion.euler.y - expectedYaw) < 1e-9, "mouse yaw applies 1:1 on the immediate frame");
  assert.ok(Math.abs(cam.quaternion.euler.x - expectedPitch) < 1e-9, "mouse pitch applies 1:1 on the immediate frame");
});

test("pallet-jack haul constraint locks movement to straight push/pull + wide turns with solid 2D box collision", () => {
  // Open rectangular room x in [-8, 8], z in [-8, 8]
  const nav = FP.createNav(FP.roomCollision(-8, -8, 8, 8), { x: 0, z: 0 });
  const ctl = FP.createController(nav);
  assert.ok(ctl.setPose({ x: 0, z: 2, yaw: 0, pitch: 0 }));

  const samples = [
    [-0.46, -1.46], [0, -1.46], [0.46, -1.46],
    [-0.46, -0.26], [0.46, -0.26],
    [0, -0.86], [0, 0.02]
  ];
  ctl.setHaulConstraint({
    initialYaw: 0,
    forwardSpeed: 1.48,
    reverseSpeed: 0.94,
    turnRateMoving: 0.86,
    turnRateIdle: 0.42,
    maxMouseTurnRate: 0.88,
    headLookLimit: 0.78,
    lead: 0.90,
    minClearance: 0.12,
    samples: samples,
    clearanceFn: nav.distance
  });

  // 1. Pure lateral input (A/D) must NOT strafe sideways: it only executes a slow wide turn in place.
  const p0 = Object.assign({}, ctl.getPose());
  ctl.setMove(0, 1); // D held without W/S
  for (let i = 0; i < 30; i++) ctl.step(1 / 60); // 0.5 s
  const pTurn = Object.assign({}, ctl.getPose());
  assert.ok(Math.hypot(pTurn.x - p0.x, pTurn.z - p0.z) < 1e-4, "A/D while hauling produces zero sideways strafe");
  const yawDelta = Math.abs(pTurn.haulYaw - p0.haulYaw);
  assert.ok(yawDelta > 0.10 && yawDelta <= 0.30, `idle wide-turn rate stays capped (0.5 s delta=${yawDelta.toFixed(3)} rad)`);

  // 2. Sudden 90-degree mouse flick in one frame cannot snap-spin haulYaw.
  ctl.setPose({ x: 0, z: 2, yaw: 0, pitch: 0 });
  ctl.setMove(1, 0);
  ctl.look(800, 0); // massive single-frame mouse flick
  ctl.step(1 / 60);
  const pFlick = Object.assign({}, ctl.getPose());
  assert.ok(Math.abs(pFlick.haulYaw) <= 0.05, `single-frame mouse flick cannot snap-spin haulYaw (got ${pFlick.haulYaw.toFixed(4)} rad)`);

  // 3. Solid 2D collision box blocks pushing carried parts box into the north wall (z = -8).
  // Front edge of box is 0.90 + 1.46 = 2.36 m ahead of player, plus 0.12 m clearance -> player must stop at z >= -5.52!
  ctl.setPose({ x: 0, z: -4.5, yaw: 0, pitch: 0 });
  ctl.setMove(1, 0);
  for (let i = 0; i < 180; i++) ctl.step(1 / 60);
  const pWall = Object.assign({}, ctl.getPose());
  assert.ok(pWall.z >= -5.60, `solid pallet-jack collision box stops carried box before north wall (player z=${pWall.z.toFixed(3)})`);

  // 4. Backing straight out (S) from contact always works cleanly.
  ctl.setMove(-1, 0);
  for (let i = 0; i < 60; i++) ctl.step(1 / 60);
  const pBack = Object.assign({}, ctl.getPose());
  assert.ok(pBack.z > pWall.z + 0.5, `pulling straight back (S) backs cleanly out of wall contact (z ${pWall.z.toFixed(2)} -> ${pBack.z.toFixed(2)})`);

  // 5. Turning into a close side wall is blocked when the box front corner would clip it.
  ctl.setPose({ x: 7.2, z: 0, yaw: 0, pitch: 0 }); // parallel to east wall (x = 8.0), box right edge at x = 7.66
  const yawBefore = ctl.getPose().haulYaw;
  ctl.setMove(0, 1); // D tries to swing front of box RIGHT into the east wall (x = 8.0)
  for (let i = 0; i < 60; i++) ctl.step(1 / 60);
  const yawBlocked = ctl.getPose().haulYaw;
  assert.ok(Math.abs(yawBlocked - yawBefore) < 0.20, `swinging carried box corner into side wall is blocked (delta=${Math.abs(yawBlocked - yawBefore).toFixed(3)} rad)`);

  // 6. Clearing haul constraint restores normal FPS lateral strafing immediately.
  ctl.setHaulConstraint(null);
  ctl.setPose({ x: 0, z: 0, yaw: 0, pitch: 0 });
  ctl.setMove(0, 1);
  for (let i = 0; i < 30; i++) ctl.step(1 / 60);
  assert.ok(ctl.getPose().x > 0.35, "normal FPS lateral strafing resumes immediately after clearing haul constraint");
});
