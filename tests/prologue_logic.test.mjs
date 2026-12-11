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
  try { fn(); } finally { sim.setPrologueEnabled(null); } // back to the default: no localStorage key
}

const start = () => sim.startPrologue(sim.createInitialState()).state;
const advance = (s, id) => {
  const r = sim.prologueAdvance(s, id);
  assert.ok(r.ok, id + ": " + r.reason);
  return r.state;
};

test("The prologue is on by default; switched off with \"0\", a new game and a prologue save both start in the garage", () => {
  assert.equal(sim.setPrologueEnabled(null), true, "no localStorage key: on");
  assert.equal(sim.startPrologue(sim.createInitialState()).ok, true);
  const raw = sim.serializeState(advance(start(), "lot"));
  assert.equal(sim.setPrologueEnabled("0"), false);
  try {
    assert.equal(sim.startPrologue(sim.createInitialState()).ok, false);
    const loaded = sim.loadState(raw);
    assert.equal(loaded.state.phase, "discovery");
    assert.equal(world.getClock(loaded.state).label, "Saturday | 8:10 AM");
    assert.deepEqual(loaded.repairs, ["The prologue is switched off: the story starts in the garage."]);
    assert.deepEqual(world.checkInvariants(loaded.state), []);
  } finally { sim.setPrologueEnabled(null); }
});

test("Friday at the plant: each scene in order, in its space, with its word and time, saved at every step", () => {
  withPrologue(() => {
    let s = sound(start(), "start");
    assert.equal(world.getClock(s).label, "Friday | 5:41 AM");
    assert.equal(world.getClock(s).dateLabel, "October 17");
    assert.equal(world.getLighting(s).daylight, 0, "the lot is pre-dawn dark");
    const seen = [];
    for (const ph of sim.PROLOGUE_PHASES.slice(0, -1)) {
      const view = world.getPrologueView(s);
      seen.push([view.phase, view.space, world.getHudModel(s).objective.word, world.getClock(s).timeLabel].join(" "));
      s = sound(advance(s, ph.id), ph.id);
    }
    assert.deepEqual(seen, [
      "lot plant_lot Enter 5:41 AM",
      "locker_room plant_entrance Change 5:46 AM",
      "clock_in plant_entrance Clock 5:55 AM",
      "press plant_floor Work 6:00 AM",
      "all_hands plant_entrance Gather 9:00 AM",
      "follow plant_floor Follow 9:08 AM",
      "take_envelope plant_floor Take 9:12 AM",
      "return_badge plant_floor Return 9:20 AM",
      "walk_out plant_floor Leave 9:21 AM",
      "clear_locker plant_entrance Leave 9:23 AM",
      "to_car plant_lot Leave 9:27 AM"
    ]);
    assert.equal(world.getPrologueView(s).phase, "drive");
    assert.equal(world.getClock(s).label, "Friday | 9:35 AM");
    assert.equal(world.getLighting(s).daylight, 1, "the drive home is in daylight");
    assert.equal(world.getHudModel(s).objective.word, "Drive");
  });
});

test("Every scene names a start anchor that its space has, and the car and office chair scenes start seated", () => {
  const S = require("../prologue_standins.js");
  const THREE = { Group: class { constructor() { this.children = []; this.position = { set() {} }; } add() {} }, Object3D: class { constructor() { this.userData = {}; this.position = { set() {} }; } },
    Mesh: class { constructor() { this.userData = {}; this.position = { set() {} }; } }, HemisphereLight: class { constructor() { this.position = { set() {} }; } }, BoxGeometry: class { dispose() {} }, MeshStandardMaterial: class { dispose() {} } };
  const scene = { children: [], add() {}, remove() {} };
  for (const ph of sim.PROLOGUE_PHASES) {
    const space = ph.space === "car" ? "plant_lot" : ph.space;
    assert.ok(S.mount(space, { THREE, scene }).nodes[ph.startAt], ph.id + ": " + ph.startAt + " is in " + space);
    assert.equal(!!ph.seated, ["lot", "take_envelope", "return_badge", "drive"].includes(ph.id), ph.id);
  }
});

test("Scenes cannot be skipped, the garage cannot be used, and the day cannot be slept away", () => {
  withPrologue(() => {
    const s = start();
    assert.equal(sim.prologueAdvance(s, "press").ok, false, "the press comes after clocking in");
    assert.equal(sim.installPart(s, 1, 12.0).ok, false);
    assert.equal(sim.advanceTime(s, 1).ok, false);
    assert.equal(sim.sleepAndWake(s).ok, false);
    assert.equal(sim.startPrologue(s).ok, false, "the prologue cannot restart over progress");
  });
});

test("The drive home cuts straight to the discovery's Saturday opening, with the car overheated", () => {
  withPrologue(() => {
    let s = start();
    for (const ph of sim.PROLOGUE_PHASES.slice(0, -1)) s = advance(s, ph.id);
    const r = sim.prologueAdvance(s, "drive");
    assert.ok(r.ok && r.handedOff);
    s = sound(r.state, "handed off");
    assert.equal(s.phase, "discovery");
    assert.equal(s.day, 1);
    assert.equal(world.getClock(s).label, "Saturday | 8:10 AM");
    assert.equal(s.cash, 2400, "the final check is the discovery's starting cash; the prologue spends nothing");
    assert.deepEqual(s.prologue, { version: 1, phase: "done", flags: { overheated: true } });
    assert.equal(world.getPrologueView(s).active, false);
  });
});

test("A prologue save resumes at the start of its scene's space, and damaged ones are repaired", () => {
  withPrologue(() => {
    let s = advance(advance(advance(start(), "lot"), "locker_room"), "clock_in");
    const raw = JSON.parse(sim.serializeState(s));
    raw.player = { x: 3.2, z: -1.4, yaw: 1, pitch: 0 };
    const resumed = sim.loadState(JSON.stringify(raw));
    assert.deepEqual(resumed.repairs, []);
    assert.equal(resumed.state.player, undefined, "the saved position is dropped: the scene's spawn is used");
    assert.equal(world.getPrologueView(resumed.state).space, "plant_floor", "the press scene starts on the plant floor");

    const legacy = Object.assign({}, raw, { clockMin: 445, prologue: { version: 1, phase: "press_2", flags: {} } });
    const migrated = sim.loadState(JSON.stringify(legacy));
    assert.equal(migrated.state.prologue.phase, "press", "legacy press_2 save migrates cleanly to press");
    assert.deepEqual(world.checkInvariants(migrated.state), []);

    const broken = Object.assign({}, raw, { day: 4, clockMin: 1200, prologue: { phase: "nowhere" } });
    const fixed = sim.loadState(JSON.stringify(broken));
    assert.equal(fixed.state.prologue.phase, "lot");
    assert.equal(world.getClock(fixed.state).label, "Friday | 5:41 AM");
    assert.deepEqual(world.checkInvariants(fixed.state), []);

    const day0 = JSON.parse(sim.serializeState(sim.createInitialState()));
    day0.phase = "explore_garage";
    day0.day = 0;
    assert.equal(sim.loadState(JSON.stringify(day0)).state.day, 1, "only the prologue runs on day 0");
  });
});

test("The hand-packing switch is off by default and reads the same values as the prologue switch", () => {
  assert.equal(sim.isHandPackEnabled(), false);
  assert.equal(sim.setHandPackEnabled("1"), true);
  assert.equal(sim.setHandPackEnabled(null), false);
});
