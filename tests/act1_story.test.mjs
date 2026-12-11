import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const STORY = require("../act1_story.js");
const SIM = require("../sim.js");

const STAGE1 = ["cardboard_out", "drop_seen", "towel_dab", "dye_in", "coolant_in"];

function start() {
  const r = SIM.startDiscovery(SIM.startAct1(SIM.createInitialState()));
  assert.equal(r.ok, true, r.reason);
  return r.state;
}

function run(state, ids) {
  let s = state;
  for (const id of ids) {
    const r = SIM.act1Advance(s, id);
    assert.equal(r.ok, true, id + " should be allowed: " + r.reason);
    s = r.state;
  }
  return s;
}

test("stage 1 steps only run in story order", () => {
  let s = start();
  assert.equal(SIM.act1Advance(s, "towel_dab").reason, "needs:drop_seen");
  assert.equal(SIM.act1Advance(s, "coolant_in").reason, "needs:dye_in");
  s = run(s, ["stub_read"].concat(STAGE1));
  assert.equal(SIM.act1Advance(s, "cardboard_out").reason, "already_done");
  assert.equal(STORY.isStageComplete(s.act1, 1), false);
});

test("the engine will not start with the garage door down", () => {
  let s = run(start(), STAGE1);
  assert.equal(SIM.act1Advance(s, "engine_on").reason, "door_down");
  assert.equal(STORY.getObjective(s.act1), "Raise the garage door");
  s = run(SIM.act1SetFlag(s, "doorOpen", true), ["engine_on"]);
  assert.equal(s.act1.flags.engineOn, true);
});

test("the UV trace needs the engine off, the door down and the light out", () => {
  let s = run(SIM.act1SetFlag(start(), "doorOpen", true), STAGE1.concat(["engine_on", "thermo_clipped", "idle_done"]));
  assert.equal(SIM.act1Advance(s, "dark").reason, "needs:engine_off");
  s = run(s, ["engine_off"]);
  assert.equal(s.act1.flags.engineOn, false);
  assert.equal(SIM.act1Advance(s, "dark").reason, "door_up");
  assert.equal(STORY.getObjective(s.act1), "Lower the garage door");
  s = run(SIM.act1SetFlag(s, "doorOpen", false), ["dark", "uv_trail", "uv_crack"]);
  assert.equal(STORY.isStageComplete(s.act1, 1), true);
});

test("stage 1 runs on the sim's clock from Saturday 8:10 AM and costs no cash", () => {
  let s = start();
  assert.equal(STORY.formatClock(s.clockMin), "8:10 AM");
  const cash0 = s.cash;
  s = run(SIM.act1SetFlag(s, "doorOpen", true), ["stub_read"].concat(STAGE1, ["engine_on", "thermo_clipped"]));
  const before = s.clockMin;
  s = run(s, ["idle_done"]);
  assert.equal(s.clockMin - before, 10, "the idle is ten minutes on the wall clock");
  assert.equal(s.cash, cash0);
  assert.equal(s.act1.clockMin, undefined, "the story keeps no clock of its own");
});

test("the inner voice never talks over the narrator and keeps a 30 second gap", () => {
  const sched = { otherBusyUntil: 5, lastPlayerAt: null };
  assert.equal(STORY.voiceDecision("p_there", 2, sched), "drop");
  assert.equal(STORY.voiceDecision("p_there", 6, sched), "play");
  sched.lastPlayerAt = 6;
  assert.equal(STORY.voiceDecision("p_still_cold", 30, sched), "drop");
  assert.equal(STORY.voiceDecision("p_plastic", 20, sched, { pair: true }), "play");
  assert.equal(STORY.voiceDecision("p_coolant", 8, sched), "play", "Coolant. is exempt from the gap");
  assert.equal(STORY.voiceDecision("p_there", 36.5, sched), "play");
  assert.equal(STORY.voiceDecision("n_open", 2, sched), "wait");
});

test("every inner-voice line is a short statement (eight words or fewer, at most two fragments), and repeats rotate", () => {
  for (const [id, line] of Object.entries(STORY.LINES)) {
    if (line.kind !== "p") continue;
    assert.ok(line.text.split(/\s+/).length <= 8, id + " is too long");
    const sentences = (line.text.replace(/\.\.\./g, "").match(/[.?!]/g) || []).length;
    assert.ok(sentences >= 1 && sentences <= 2, id + " must be one statement, or two short fragments");
  }
  let a = STORY.createState();
  const seen = [];
  for (let i = 0; i < 4; i++) { const r = STORY.pickAlternate(a, "p_door_first"); a = r.state; seen.push(r.id); }
  assert.deepEqual(seen, ["p_door_first_a", "p_door_first_b", "p_door_first_c", "p_door_first_c"]);
});

test("a discovery save loads back identical through the sim", () => {
  const s = run(start(), ["stub_read", "cardboard_out"]);
  const loaded = SIM.loadState(SIM.serializeState(s));
  assert.deepEqual(loaded.repairs, []);
  assert.deepEqual(loaded.state.act1, s.act1);
  assert.equal(STORY.nextStep(loaded.state.act1).id, "drop_seen");
});

function stage1Done() {
  let s = run(SIM.act1SetFlag(start(), "doorOpen", true), STAGE1.concat(["engine_on", "thermo_clipped", "idle_done", "engine_off"]));
  s = SIM.act1SetFlag(SIM.act1SetFlag(s, "doorOpen", false), "lightOn", false);
  return run(s, ["dark", "uv_trail", "uv_crack"]);
}

test("stage 2: the manual needs the light on, and draining needs the cool-down and the pan", () => {
  let s = stage1Done();
  assert.equal(SIM.act1Advance(s, "manual_open").reason, "dark_room");
  assert.equal(STORY.getObjective(s.act1), "Turn the light on");
  s = run(SIM.act1SetFlag(s, "lightOn", true), ["manual_open", "manual_page", "pan_under"]);
  assert.equal(SIM.act1Advance(s, "drained").reason, "needs:cooled");
  assert.equal(STORY.getObjective(s.act1), "Let it cool");
  const before = s.clockMin;
  s = run(s, ["cooled"]);
  assert.equal(s.clockMin - before, 60, "the cool-down is an hour on the wall clock");
  s = run(s, ["drained"]);
  assert.equal(STORY.getObjective(s.act1), "Remove the valve");
});

test("stage 2: the valve comes out only after three clamps, three hoses and two bolts", () => {
  let s = run(SIM.act1SetFlag(stage1Done(), "lightOn", true), ["manual_open", "manual_page", "cooled", "pan_under", "drained"]);
  assert.equal(SIM.act1Advance(s, "hose_b").reason, "needs:clamp_b");
  s = run(s, ["clamp_a", "clamp_b", "clamp_c", "hose_a", "hose_b", "hose_c", "bolt_a"]);
  assert.equal(SIM.act1Advance(s, "valve_out").reason, "needs:bolt_b");
  s = run(s, ["bolt_b", "valve_out", "valve_in_vise", "sawn", "halves_apart", "core_seen"]);
  assert.equal(STORY.isStageComplete(s.act1, 2), true, "the spring and the bore are optional");
});

test("after the teardown, the bridge orders the parts, sleeps to their delivery and opens the box into the assembly", () => {
  // Every step before the bridge, in table order, with the garage door and lamp set as each row requires.
  let s = start();
  const before = STORY.STEPS.slice(0, STORY.STEPS.findIndex((st) => st.id === "walt_order"));
  for (const st of before) {
    if (st.needsFlag) s = SIM.act1SetFlag(s, st.needsFlag, true);
    if (st.forbidsFlag) s = SIM.act1SetFlag(s, st.forbidsFlag, false);
    s = run(s, [st.id]);
  }
  assert.equal(SIM.installPart(s, 1, 12).ok, false);
  s = run(s, ["walt_order"]);
  const slept = SIM.sleepAndWake(s, { until: "parts_delivered" });
  assert.equal(slept.ok, true, slept.reason);
  s = run(slept.state, ["box_opened"]);
  assert.equal(s.phase, "explore_garage");
  assert.equal(SIM.installPart(s, 1, 12).ok, true);
});

test("look-at, quiet and event thoughts are real lines, and each quiet thought plays once per save, in order", () => {
  const ids = [].concat(Object.keys(STORY.LOOK_AT), STORY.QUIET, Object.values(STORY.STEP_FOLLOW), ...Object.values(STORY.EVENT_THOUGHTS));
  for (const id of ids) assert.equal(STORY.LINES[id] && STORY.LINES[id].kind, "p", id);
  for (const step of Object.keys(STORY.STEP_FOLLOW)) assert.ok(STORY.STEP_MAP[step], step);
  let a = STORY.createState();
  const order = [];
  for (let id = STORY.nextQuiet(a); id; id = STORY.nextQuiet(a)) { order.push(id); a = STORY.markHeard(a, id); }
  assert.deepEqual(order, STORY.QUIET);
  assert.equal(STORY.markHeard(a, "p_quiet_1"), a);
  // A heard record survives a save round trip through the sim.
  const s = start();
  s.act1 = STORY.markHeard(s.act1, "p_look_car");
  assert.equal(SIM.loadState(SIM.serializeState(s)).state.act1.heard.p_look_car, true);
});

test("prologue micro-interaction notices are present, concise, and free of em dashes", () => {
  const notices = STORY.PROLOGUE_NOTICES;
  assert.ok(notices, "PROLOGUE_NOTICES must be exported");
  const required = [
    "lot_smoker", "lot_notice", "lot_dash",
    "entrance_safety", "entrance_coffee", "entrance_break_window",
    "entrance_locker_photo", "entrance_locker_thermos",
    "floor_board", "floor_cooler", "floor_safety",
    "drive_gauge", "drive_hazards_on", "drive_hazards_off"
  ];
  const collect = (v) => (typeof v === "string" ? [v] : Array.isArray(v) ? v : Object.values(v));
  for (const key of required) {
    assert.ok(notices[key], "missing notice key: " + key);
    for (const text of collect(notices[key])) {
      assert.equal(typeof text, "string");
      assert.ok(text.length > 6 && text.length <= 100, key + " notice length out of bounds: " + text);
      assert.ok(!text.includes("\u2014"), key + " notice must not contain an em dash");
    }
  }
});
