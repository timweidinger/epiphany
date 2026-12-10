import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const sim = require("../sim.js");
const act2 = require("../act2_hustle.js");
const cw = require("../crew_work.js");

// Post-pilot garage at 6:30 AM with kits on the rack and the given people hired.
function makeCrewState(ids, kits, tweak) {
  let s = sim.startAct1(sim.createInitialState());
  for (let i = 1; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;
  s = sim.completeDynoNow(s).state;
  s = sim.packAndShipPrototype(s).state;
  s = sim.sleepAndWake(s).state;
  s = sim.answerPhone(s).state;
  s = sim.acceptPilotPO(s).state;
  s = act2.depotPool(s, 101).state;
  s.cash = 50000;
  if (kits) s = sim.orderKits(s, kits).state;
  const t0 = cw.dayStart(s.day) + 6 * 60 + 30;
  s = cw.advance(s, t0).state;
  for (const id of ids) {
    s = act2.negotiateWorker(s, id, 60).state;
    assert.ok(s.act2.crew.some((c) => c.id === id), "hired " + id);
  }
  if (tweak) tweak(s);
  return { state: s, t0 };
}

function conserved(s, kitsAtStart) {
  const w = s.crewWork;
  assert.equal(kitsAtStart - s.rawKits, w.kitsConsumed, "kits taken from the rack equal kits consumed");
  assert.equal(w.kitsConsumed, w.unitsCompleted + cw.wipCount(s) + w.unitsScrapped, "kits consumed equal units built plus work in progress");
  assert.ok(s.rawKits >= 0, "kits never go negative");
}

test("production is identical watched, off-screen, slept through and reloaded", () => {
  const { state, t0 } = makeCrewState(["carlos_m", "devon_r"], 30);
  const end = t0 + 2 * cw.DAY_MIN + 311.7;

  const offscreen = cw.advance(state, end).state;

  let watched = state;
  for (let t = t0; t < end; t += 1 / 3) watched = cw.advance(watched, t).state;
  watched = cw.advance(watched, end).state;

  let slept = cw.advance(state, t0 + 137.2).state;
  slept = cw.advance(slept, t0 + cw.DAY_MIN).state;
  slept = cw.advance(slept, end).state;

  let reloaded = cw.advance(state, t0 + 95.5).state;
  reloaded = sim.deserializeState(sim.serializeState(reloaded));
  reloaded = cw.advance(reloaded, t0 + 700.25).state;
  reloaded = sim.deserializeState(sim.serializeState(reloaded));
  reloaded = cw.advance(reloaded, end).state;

  assert.ok(offscreen.finishedUnits >= 20, "two workers build at least 20 units in under three shifts");
  for (const other of [watched, slept, reloaded]) {
    assert.equal(other.finishedUnits, offscreen.finishedUnits);
    assert.equal(other.rawKits, offscreen.rawKits);
    assert.equal(other.cash, offscreen.cash);
    assert.deepEqual(other.crewWork, offscreen.crewWork);
  }
  conserved(offscreen, 30);
});

test("the built count rises only when a box is staged, and each unit consumes one kit at pickup", () => {
  const { state, t0 } = makeCrewState(["carlos_m"], 12);
  const res = cw.advance(state, t0 + 200);
  const done = res.events.filter((e) => e.type === "unit_completed");
  const kits = res.events.filter((e) => e.type === "kit_consumed");
  assert.equal(res.state.finishedUnits, done.length);
  assert.equal(12 - res.state.rawKits, kits.length);
  assert.ok(done.length >= 2);

  // Just before and just after the first completion.
  const before = cw.advance(state, done[0].at - 0.001).state;
  const after = cw.advance(state, done[0].at).state;
  assert.equal(before.finishedUnits, 0);
  assert.equal(before.crewWork.workers.carlos_m.task, "stage");
  assert.equal(after.finishedUnits, 1);
  assert.equal(after.totalBuilt, before.totalBuilt + 1);
  assert.equal(after.act2.totalCrewUnits, 1);
  conserved(res.state, 12);
});

test("the worker fits all 20 parts in the player's order, torques the three bolts, then dynos, packs and stages", () => {
  const { state, t0 } = makeCrewState(["carlos_m"], 2);
  let s = state;
  const seen = [];
  let last = "";
  for (let t = t0; t < t0 + 110; t += 0.05) {
    s = cw.advance(s, t).state;
    const w = s.crewWork.workers.carlos_m;
    const key = w.task + (w.task === "fit" || w.task === "torque" ? ":" + w.part : "");
    if (key !== last) { seen.push(key); last = key; }
    if (s.finishedUnits === 1) break;
  }
  const first = seen.slice(seen.indexOf("to_rack"));
  const expected = ["to_rack", "pick_kit", "carry_kit", "layout"];
  for (const p of sim.BOM_PARTS) {
    expected.push("fit:" + p.idx);
    if (p.needsTorque) expected.push("torque:" + p.idx);
  }
  expected.push("to_dyno", "dyno_mount", "dyno_run", "dyno_read", "to_pack", "pack", "stage");
  assert.deepEqual(first.slice(0, expected.length), expected);
  assert.equal(expected.filter((k) => k.startsWith("torque:")).length, 3);
});

test("wages are charged for time worked, lunch is unpaid, and nobody is paid while off shift", () => {
  const { state, t0 } = makeCrewState(["carlos_m"], 12);
  const rate = state.act2.crew[0].agreedRate;
  const res = cw.advance(state, t0 + cw.DAY_MIN - 60);
  const paid = res.events.filter((e) => e.type === "wages_paid");
  assert.equal(paid.length, 1);
  const start = res.events.find((e) => e.type === "shift_start").at;
  const end = res.events.find((e) => e.type === "shift_end").at;
  assert.ok(Math.abs(paid[0].paidMinutes - (end - start - 30)) < 0.02, "paid minutes are shift length minus the 30 minute lunch");
  assert.equal(paid[0].usd, Math.round(paid[0].paidMinutes * rate / 60 * 100) / 100);
  assert.equal(res.state.cash, Math.round((state.cash - paid[0].usd) * 100) / 100);
  assert.equal(res.state.act2.totalWagesPaid, paid[0].usd);
  assert.ok(end - start > 8 * 60 && end - start < 9.2 * 60, "one shift is about 8.5 hours");

  const night = cw.advance(res.state, t0 + cw.DAY_MIN - 10);
  assert.equal(night.state.cash, res.state.cash);
  assert.equal(night.state.finishedUnits, res.state.finishedUnits);
  assert.equal(night.state.crewWork.workers.carlos_m.task, "off");
});

test("running out of kits stops production without losing parts, and new kits restart it", () => {
  const { state, t0 } = makeCrewState(["carlos_m", "devon_r", "elena_s"], 4);
  const dry = cw.advance(state, t0 + 400);
  assert.equal(dry.state.rawKits, 0);
  assert.equal(dry.state.finishedUnits, 4);
  assert.ok(dry.events.some((e) => e.type === "kits_out"));
  conserved(dry.state, 4);
  const restocked = sim.orderKits(dry.state, 6).state;
  const more = cw.advance(restocked, t0 + 520).state;
  assert.ok(more.finishedUnits > 4);
  conserved(more, 10);
});

test("a careless worker's bad unit fails the dyno, is reworked, and still counts once", () => {
  const { state, t0 } = makeCrewState(["devon_r"], 40, (s) => { s.act2.crew[0].qualityPct = 62; });
  const res = cw.advance(state, t0 + 3 * cw.DAY_MIN);
  const fails = res.events.filter((e) => e.type === "unit_failed_dyno");
  assert.ok(fails.length >= 3, "low quality produces dyno failures");
  const serials = res.events.filter((e) => e.type === "unit_completed").map((e) => e.serial);
  assert.equal(new Set(serials).size, serials.length, "no unit is counted twice");
  for (const f of fails) {
    const done = res.events.find((e) => e.type === "unit_completed" && e.serial === f.serial);
    if (done) assert.ok(done.at - f.at > 5, "rework takes time before the unit is staged");
  }
  conserved(res.state, 40);
});

test("inspecting a staged unit with a hidden defect sends it back for rework and removes it from the count", () => {
  const { state, t0 } = makeCrewState(["devon_r"], 40, (s) => { s.act2.crew[0].qualityPct = 62; });
  let s = cw.advance(state, t0 + 2 * cw.DAY_MIN + 200).state;
  const bad = s.crewWork.stock.find((u) => u.latent);
  const good = s.crewWork.stock.find((u) => !u.latent);
  assert.ok(bad && good, "the stock holds both a hidden-defect unit and a good one");
  const finished = s.finishedUnits;

  const pass = cw.inspectUnit(s, good.serial);
  assert.equal(pass.passed, true);
  assert.equal(pass.state.finishedUnits, finished);

  const fail = cw.inspectUnit(s, bad.serial);
  assert.equal(fail.passed, false);
  assert.equal(fail.state.finishedUnits, finished - 1);
  assert.equal(fail.state.crewWork.reworkQueue.length, 1);

  const kitsBefore = fail.state.crewWork.kitsConsumed;
  let later = fail.state;
  for (let t = t0 + 2 * cw.DAY_MIN + 200; t < t0 + 2 * cw.DAY_MIN + 330; t += 1) later = cw.advance(later, t).state;
  assert.equal(later.crewWork.reworkQueue.length, 0);
  const back = later.crewWork.stock.find((u) => u.serial === bad.serial);
  assert.ok(back && !back.latent, "the reworked unit is back on the rack without the defect");
  assert.ok(later.crewWork.kitsConsumed >= kitsBefore);
  conserved(later, 40);
});

test("units the player builds count alongside the crew's, and shipping removes the oldest boxes", () => {
  const { state, t0 } = makeCrewState(["carlos_m"], 12);
  let s = cw.advance(state, t0 + 130).state;
  const crewBuilt = s.finishedUnits;
  assert.ok(crewBuilt >= 1);
  const mine = sim.buildHandsOnPrecisionUnit(s);
  assert.equal(mine.ok, true);
  s = cw.advance(mine.state, t0 + 131).state;
  assert.equal(s.finishedUnits, crewBuilt + 1);
  assert.equal(s.crewWork.stock.length, s.finishedUnits);
  assert.equal(s.crewWork.stock.filter((u) => u.by === "founder").length, 1);
  assert.equal(12 - s.rawKits, s.crewWork.kitsConsumed + 1, "the player's unit used one kit of its own");

  const shipped = sim.shipFinishedBatch(s);
  assert.equal(shipped.ok, true);
  s = cw.advance(shipped.state, t0 + 132).state;
  assert.equal(s.crewWork.stock.length, s.finishedUnits);
});

test("dismissing a worker mid-build pays what is owed and leaves the unit for the next worker", () => {
  const { state, t0 } = makeCrewState(["carlos_m", "devon_r"], 12);
  let s = cw.advance(state, t0 + 75).state;
  assert.ok(s.crewWork.workers.carlos_m.unit, "Carlos is mid-unit");
  const cash = s.cash;
  s = act2.dismissWorker(s, "carlos_m").state;
  const res = cw.advance(s, t0 + 75.01);
  assert.ok(res.events.some((e) => e.type === "wages_paid" && e.personId === "carlos_m"));
  assert.ok(res.state.cash < cash);
  assert.equal(res.state.crewWork.orphanWip.length, 1);
  conserved(res.state, 12);
  const later = cw.advance(res.state, t0 + 300).state;
  assert.equal(later.crewWork.orphanWip.length, 0, "Devon finished the abandoned unit");
  conserved(later, 12);
});

test("status reports each worker's task, the order's built count and time left", () => {
  const { state, t0 } = makeCrewState(["carlos_m"], 12);
  const s = cw.advance(state, t0 + 100).state;
  const st = cw.getStatus(s, t0 + 100);
  assert.equal(st.order.qty, 12);
  assert.equal(st.order.built, s.finishedUnits);
  assert.ok(st.order.minutesLeft > 0);
  assert.equal(st.kitsLeft, s.rawKits);
  assert.equal(st.onShift, true);
  assert.equal(st.workers.length, 1);
  assert.equal(st.workers[0].name, "Carlos M.");
  assert.match(st.workers[0].taskLabel, /^Fitting part \d+ of 20: /);
  assert.ok(st.workers[0].wagesTodayUsd > 0);
});
