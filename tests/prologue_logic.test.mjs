import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const sim = require("../sim.js");
const world = require("../world_state.js");

function sound(s, label) {
  assert.deepEqual(world.checkInvariants(s), [], "invariants: " + label);
  const loaded = sim.loadState(sim.serializeState(s));
  assert.deepEqual(loaded.repairs, [], "a save loads without repairs: " + label);
  assert.deepEqual(loaded.state, s, "a save loads back identical: " + label);
  return s;
}

function withPrologue(fn) {
  sim.setPrologueEnabled(true);
  try { fn(); } finally { sim.setPrologueEnabled(false); }
}

const start = () => sim.startPrologue(sim.createInitialState()).state;
const advance = (s, id) => {
  const r = sim.prologueAdvance(s, id);
  assert.ok(r.ok, id + ": " + r.reason);
  return r.state;
};

test("The prologue is off by default, and a prologue save then starts the story in the garage", () => {
  assert.equal(sim.isPrologueEnabled(), false);
  assert.equal(sim.startPrologue(sim.createInitialState()).ok, false);
  let raw = null;
  withPrologue(() => { raw = sim.serializeState(advance(start(), "lot")); });
  const loaded = sim.loadState(raw);
  assert.equal(loaded.state.phase, "discovery");
  assert.equal(world.getClock(loaded.state).label, "Saturday | 8:10 AM");
  assert.deepEqual(loaded.repairs, ["The prologue is switched off: the story starts in the garage."]);
  assert.deepEqual(world.checkInvariants(loaded.state), []);
});

test("Friday at the plant: each scene in order, in its space, with its word and time, saved at every step", () => {
  withPrologue(() => {
    let s = sound(start(), "start");
    assert.equal(world.getClock(s).label, "Friday | 7:20 AM");
    assert.equal(world.getClock(s).dateLabel, "October 17");
    assert.equal(world.getLighting(s).daylight < 0.5, true, "the lot is in dawn light");
    const seen = [];
    for (const ph of sim.PROLOGUE_PHASES.slice(0, -1)) {
      const view = world.getPrologueView(s);
      seen.push([view.phase, view.space, world.getHudModel(s).objective.word, world.getClock(s).timeLabel].join(" "));
      s = sound(advance(s, ph.id), ph.id);
    }
    assert.deepEqual(seen, [
      "lot plant_lot Enter 7:20 AM",
      "clock_in plant_floor Clock 7:24 AM",
      "press plant_floor Load 7:30 AM",
      "office plant_floor Report 10:40 AM",
      "locker plant_floor Pack 10:55 AM",
      "walk_out plant_lot Leave 11:05 AM",
      "drive car Drive 11:10 AM",
      "home garage Unload 11:45 AM"
    ]);
    assert.equal(world.getPrologueView(s).phase, "sleep");
    assert.equal(world.getClock(s).label, "Friday | 10:30 PM");
    assert.equal(s.prologue.flags.overheated, true, "the drive home overheated the car");
    const w = world.getGarageWorld(s, null);
    assert.equal(w.parts[1], "not_arrived", "the Friday garage has no machined parts");
    assert.equal(w.shipBox, "none");
  });
});

test("Scenes cannot be skipped, the garage cannot be used, and the day ends only at bedtime", () => {
  withPrologue(() => {
    let s = start();
    assert.equal(sim.prologueAdvance(s, "press").ok, false, "the press comes after clocking in");
    assert.equal(sim.installPart(s, 1, 12.0).ok, false);
    assert.equal(sim.advanceTime(s, 1).ok, false);
    assert.equal(sim.sleepAndWake(s).ok, false, "no bed at the plant");
    assert.equal(sim.startPrologue(s).ok, false, "the prologue cannot restart over progress");
  });
});

test("Going to bed Friday hands off to the discovery's Saturday opening", () => {
  withPrologue(() => {
    let s = start();
    for (const ph of sim.PROLOGUE_PHASES.slice(0, -1)) s = advance(s, ph.id);
    const r = sim.sleepAndWake(s);
    assert.ok(r.ok && r.handedOff);
    s = sound(r.state, "handed off");
    assert.equal(s.phase, "discovery");
    assert.equal(s.day, 1);
    assert.equal(world.getClock(s).label, "Saturday | 8:10 AM");
    assert.equal(s.cash, 2400, "the prologue spends nothing");
    assert.deepEqual(s.prologue, { version: 1, phase: "done", flags: { overheated: true } });
    assert.equal(world.getPrologueView(s).active, false);
  });
});

test("A prologue save resumes at the start of its scene's space, and damaged ones are repaired", () => {
  withPrologue(() => {
    let s = advance(advance(start(), "lot"), "clock_in");
    const raw = JSON.parse(sim.serializeState(s));
    raw.player = { x: 3.2, z: -1.4, yaw: 1, pitch: 0 };
    const resumed = sim.loadState(JSON.stringify(raw));
    assert.deepEqual(resumed.repairs, []);
    assert.equal(resumed.state.player, undefined, "the saved position is dropped: the scene's spawn is used");
    assert.equal(world.getPrologueView(resumed.state).space, "plant_floor");

    const broken = Object.assign({}, raw, { day: 4, clockMin: 1200, prologue: { phase: "nowhere" } });
    const fixed = sim.loadState(JSON.stringify(broken));
    assert.equal(fixed.state.prologue.phase, "lot");
    assert.equal(world.getClock(fixed.state).label, "Friday | 7:20 AM");
    assert.deepEqual(world.checkInvariants(fixed.state), []);

    const day0 = JSON.parse(sim.serializeState(sim.createInitialState()));
    day0.phase = "explore_garage";
    day0.day = 0;
    assert.equal(sim.loadState(JSON.stringify(day0)).state.day, 1, "only the prologue runs on day 0");
  });
});
