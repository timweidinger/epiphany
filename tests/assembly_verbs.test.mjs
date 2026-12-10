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
