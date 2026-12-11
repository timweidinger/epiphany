import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const sim = require("../sim.js");
const verbs = require("../assembly_verbs.js");

const DT = 1 / 60;
const TAU = Math.PI * 2;

function fitFor(idx) {
  return Object.assign({ id: idx }, sim.ASSEMBLY_KINEMATICS[idx], verbs.THERMOLOCK_VERBS[idx], {
    pitch: sim.ASSEMBLY_KINEMATICS[idx].threadPitch,
    turns: sim.ASSEMBLY_KINEMATICS[idx].threadTurns
  });
}

// Runs frames of input; returns every event type seen.
function run(fit, st, frames, input) {
  const seen = [];
  for (let i = 0; i < frames; i++) {
    const inp = typeof input === "function" ? input(i) : input;
    for (const e of verbs.stepEngaged(fit, st, Object.assign({ handSpeed: 0, turn: 0, flipped: false }, inp), DT)) seen.push(e.type);
  }
  return seen;
}

test("every part has a verb and every threaded part threads", () => {
  for (let i = 1; i <= 20; i++) {
    assert.ok(verbs.THERMOLOCK_VERBS[i], `part ${i} has no verb`);
    if (sim.ASSEMBLY_KINEMATICS[i].threadPitch) assert.equal(verbs.THERMOLOCK_VERBS[i].verb, "thread", `part ${i}`);
  }
});

test("a thread started square runs down at the pitch and seats; it never goes in by pushing alone", () => {
  const fit = fitFor(17);
  const st = verbs.createEngageState(fit, false);
  run(fit, st, 60, { alongTarget: -0.05 });
  assert.ok(Math.abs(st.along - verbs.threadTravel(fit)) < 1e-4, "pushing stops on the first thread");
  run(fit, st, 30, { alongTarget: -0.05 }); // hand still: the bolt sits square
  const seen = run(fit, st, 400, { alongTarget: -0.05, turn: 0.1 });
  assert.equal(st.cross, false);
  assert.ok(seen.includes("tick"));
  assert.ok(seen.includes("seat"));
  assert.equal(st.along, 0);
  assert.equal(st.spin, 0);
});

test("a thread started crooked cross-threads, binds, and comes free only by backing it out", () => {
  const fit = fitFor(17);
  const st = verbs.createEngageState(fit, false);
  run(fit, st, 30, { alongTarget: -0.05, handSpeed: 0.3 }); // hand still moving: the bolt sits crooked
  let seen = run(fit, st, 200, { alongTarget: -0.05, turn: 0.1, handSpeed: 0.3 });
  assert.equal(st.cross, true);
  assert.ok(seen.includes("bind"));
  assert.ok(!seen.includes("seat"));
  const stuckAlong = st.along;
  assert.ok(stuckAlong > 0.005, "a bound bolt stays proud of its seat");
  seen = run(fit, st, 200, { alongTarget: -0.05, turn: 0.1 });
  assert.equal(st.along, stuckAlong, "forcing it does not drive it further");
  seen = run(fit, st, 100, { alongTarget: -0.05, turn: -0.1 });
  assert.ok(seen.includes("free"));
  assert.equal(st.cross, false);
  run(fit, st, 40, { alongTarget: -0.05 });
  seen = run(fit, st, 400, { alongTarget: -0.05, turn: 0.1 });
  assert.ok(seen.includes("seat"), "restarted square, it runs home");
});

test("a press fit needs a sustained push through its interference and seats only at the end", () => {
  const fit = fitFor(2);
  const st = verbs.createEngageState(fit, false);
  run(fit, st, 60, { alongTarget: 0.05 });
  assert.ok(st.along > 0.04);
  let seen = run(fit, st, 60, { alongTarget: fit.interference + 0.001 });
  assert.ok(seen.includes("contact") || st.along <= fit.interference + 0.002);
  const light = verbs.createEngageState(fit, false);
  light.along = fit.interference;
  run(fit, light, 120, { alongTarget: fit.interference - 0.002 }); // inside the deadband: no motion
  assert.equal(light.along, fit.interference);
  seen = run(fit, st, 30, { alongTarget: -0.01 });
  assert.ok(st.along > 0 && !st.seated, "half a second of pushing is not enough");
  seen = seen.concat(run(fit, st, 240, { alongTarget: -0.01 }));
  assert.ok(seen.includes("creak"));
  assert.ok(seen.includes("seat"));
});

test("a seated press fit taken in a still hand stays on its seat, and comes off only when the hand pulls", () => {
  for (const idx of [6, 16]) { // a plain press, and the dome cap with its return spring
    const fit = fitFor(idx);
    const st = verbs.createEngageState(fit, true);
    const seen = run(fit, st, 60, { alongTarget: st.along });
    assert.ok(st.seated && st.along === 0 && !seen.includes("unseat"), `part ${idx} held still stays seated`);
    assert.ok(run(fit, st, 60, { alongTarget: 0.03 }).includes("unseat"), `part ${idx} pulled comes off`);
  }
});

test("a part offered wrong end first stops at the mouth; an insert slides home and pulls back out", () => {
  const fit = fitFor(5);
  const st = verbs.createEngageState(fit, false);
  let seen = run(fit, st, 120, { alongTarget: 0, flipped: true });
  assert.ok(seen.includes("blocked"));
  assert.ok(Math.abs(st.along - fit.approach) < 1e-3);
  seen = run(fit, st, 120, { alongTarget: -0.01 });
  assert.ok(seen.includes("seat"));
  seen = run(fit, st, 120, { alongTarget: fit.approach + 0.05 });
  assert.ok(seen.includes("unseat"));
  assert.ok(seen.includes("exit"));
});

test("a part grabbed from its seat starts seated and a thread must be turned back to come out", () => {
  const fit = fitFor(3);
  const st = verbs.createEngageState(fit, true);
  assert.equal(st.seated, true);
  run(fit, st, 60, { alongTarget: 0.1 });
  assert.equal(st.along, 0, "pulling a threaded part does nothing");
  const seen = run(fit, st, 200, { alongTarget: 0.1, turn: -0.1 });
  assert.ok(seen.includes("unseat"));
  assert.ok(seen.includes("free"));
  assert.ok(seen.includes("exit"));
  assert.ok(st.spin >= fit.turns * TAU - 1e-9);
});

// Real three.js from the built bundle, for the bench runtime (which needs rays, meshes and a camera).
function loadThree() {
  const fs = require("node:fs");
  const vm = require("node:vm");
  const path = require("node:path");
  const ctx = { console, URL, TextDecoder, TextEncoder, setTimeout, clearTimeout, performance };
  ctx.window = ctx.self = ctx.globalThis = ctx;
  vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(path.join(path.dirname(new URL(import.meta.url).pathname), "../dist/vendor/three-bundle.js"), "utf8"), ctx);
  return ctx.THREE;
}

test("nothing can be picked up, by mouse or Tab, while the last part is still settling", () => {
  const THREE = loadThree();
  const camera = new THREE.PerspectiveCamera(50, 1, 0.01, 10);
  camera.position.set(0, 0.3, 0.6);
  camera.lookAt(0, 0, 0);
  camera.updateMatrixWorld(true);
  const frame = new THREE.Group();
  const carry = new THREE.Group();
  const part = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.04, 0.04), new THREE.MeshBasicMaterial());
  carry.add(part);
  let settling = true;
  const bench = verbs.createBench({
    THREE, camera, frame, carryParent: carry, carryY: 0.05,
    bounds: { minX: -1, maxX: 1, minZ: -1, maxZ: 1 },
    viewport: () => ({ w: 800, h: 800 }),
    groundY: () => 0,
    isSettling: () => settling
  });
  bench.registerHoldable({ id: 2, object: part, centroid: new THREE.Vector3(), radius: 0.02, axisLocal: new THREE.Vector3(1, 0, 0), fitId: 2 });
  const ray = new THREE.Ray(camera.position.clone(), new THREE.Vector3().sub(camera.position).normalize());
  assert.equal(bench.pointerDown(ray), false, "refused while settling");
  assert.equal(bench.take(2), false, "Tab is refused too");
  assert.equal(bench.getHeld(), null);
  settling = false;
  assert.equal(bench.pointerDown(ray), true, "taken once settled");
  assert.equal(bench.getHeld(), 2);
});

test("the cue shows the next part and its seat once the last part settles, and the seat marker goes on the axis", () => {
  const base = { target: 4, live: true, installedCount: 3, settling: false, heldId: null, heldPhase: null };
  assert.deepEqual(verbs.benchCue(base), { glow: true, outline: true, arrow: true }, "part and seat both show before it is picked up");
  assert.deepEqual(verbs.benchCue({ ...base, heldId: 4, heldPhase: "carry" }), { glow: true, outline: true, arrow: true }, "and while it is carried");
  assert.deepEqual(verbs.benchCue({ ...base, heldId: 4, heldPhase: "engaged" }), { glow: true, outline: false, arrow: false }, "the seat marker goes on the axis");
  assert.deepEqual(verbs.benchCue({ ...base, settling: true }), { glow: false, outline: false, arrow: false }, "nothing while the last part settles");
  assert.deepEqual(verbs.benchCue({ ...base, target: 1, installedCount: 0 }), { glow: true, outline: false, arrow: true }, "part 1: no housing outline, an arrow into the vise");
  assert.deepEqual(verbs.benchCue({ ...base, target: "vise", installedCount: 1 }), { glow: true, outline: false, arrow: false });
  assert.deepEqual(verbs.benchCue({ ...base, target: "wrench" }), { glow: true, outline: false, arrow: true });
  assert.equal(verbs.benchCue({ ...base, heldId: "wrench" }).glow, false, "something else in the hand");
});

test("the dome cap compresses its springs: it rides back out unless the hand keeps pushing", () => {
  const fit = fitFor(16);
  assert.ok(fit.spring);
  const st = verbs.createEngageState(fit, false);
  run(fit, st, 120, { alongTarget: -0.03 });
  const partWay = verbs.createEngageState(fit, false);
  partWay.along = fit.interference;
  run(fit, partWay, 60, { alongTarget: -0.03 });
  const pushedTo = partWay.along;
  assert.ok(pushedTo < fit.interference, "pushing moves it in");
  run(fit, partWay, 60, { alongTarget: pushedTo }); // the hand stops pushing and just holds where it is
  assert.ok(partWay.along > pushedTo + 0.002, "the springs push it back out");
  const seen = run(fit, st, 240, { alongTarget: -0.03 });
  assert.ok(seen.includes("seat"), "a steady push seats it");
});

test("parts 6 to 20 that go in one way round lie reversed, and the rubber parts and circlip press in", () => {
  for (const i of [7, 10]) {
    assert.ok(verbs.TRAY_FLIPPED.includes(i), `part ${i} lies reversed`);
    assert.ok(!verbs.THERMOLOCK_VERBS[i].symmetric, `part ${i} goes in one way only`);
  }
  for (const i of [6, 8, 11, 15]) assert.equal(verbs.THERMOLOCK_VERBS[i].verb, "press", `part ${i}`);
  assert.equal(verbs.THERMOLOCK_VERBS[8].snap, true);
});
