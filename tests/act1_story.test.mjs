import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const STORY = require("../act1_story.js");

function run(state, ids) {
  let s = state;
  for (const id of ids) {
    const r = STORY.advance(s, id);
    assert.equal(r.ok, true, id + " should be allowed: " + r.reason);
    s = r.state;
  }
  return s;
}

test("stage 1 steps only run in story order", () => {
  let s = STORY.createState();
  assert.equal(STORY.advance(s, "towel_dab").reason, "needs:drop_seen");
  assert.equal(STORY.advance(s, "coolant_in").reason, "needs:dye_in");
  s = run(s, ["stub_read", "cardboard_out", "drop_seen", "towel_dab", "dye_in", "coolant_in"]);
  assert.equal(STORY.advance(s, "cardboard_out").reason, "already_done");
  assert.equal(STORY.isStageComplete(s, 1), false);
});

test("the engine will not start with the garage door down", () => {
  let s = run(STORY.createState(), ["cardboard_out", "drop_seen", "towel_dab", "dye_in", "coolant_in"]);
  assert.equal(STORY.advance(s, "engine_on").reason, "door_down");
  assert.equal(STORY.getObjective(s), "Raise the garage door");
  s = STORY.setFlag(s, "doorOpen", true);
  s = run(s, ["engine_on"]);
  assert.equal(s.flags.engineOn, true);
});

test("the UV trace needs the engine off, the door down and the light out", () => {
  let s = STORY.setFlag(STORY.createState(), "doorOpen", true);
  s = run(s, ["cardboard_out", "drop_seen", "towel_dab", "dye_in", "coolant_in", "engine_on", "thermo_clipped", "idle_done"]);
  assert.equal(STORY.advance(s, "dark").reason, "needs:engine_off");
  s = run(s, ["engine_off"]);
  assert.equal(s.flags.engineOn, false);
  assert.equal(STORY.advance(s, "dark").reason, "door_up");
  assert.equal(STORY.getObjective(s), "Lower the garage door");
  s = STORY.setFlag(s, "doorOpen", false);
  s = run(s, ["dark", "uv_trail", "uv_crack"]);
  assert.equal(STORY.isStageComplete(s, 1), true);
});

test("the game clock advances by each step's cost, including the ten minute idle", () => {
  let s = STORY.setFlag(STORY.createState(), "doorOpen", true);
  assert.equal(STORY.formatClock(s.clockMin), "8:10 AM");
  s = run(s, ["stub_read", "cardboard_out", "drop_seen", "towel_dab", "dye_in", "coolant_in", "engine_on", "thermo_clipped"]);
  const before = s.clockMin;
  s = run(s, ["idle_done"]);
  assert.equal(s.clockMin - before, 10);
  assert.equal(STORY.formatClock(12 * 60 + 5), "12:05 PM");
});

test("the inner voice never talks over the narrator and keeps a 20 second gap", () => {
  const sched = { otherBusyUntil: 5, lastPlayerAt: null };
  assert.equal(STORY.voiceDecision("p_coolant", 2, sched), "drop");
  assert.equal(STORY.voiceDecision("p_coolant", 6, sched), "play");
  sched.lastPlayerAt = 6;
  assert.equal(STORY.voiceDecision("p_there", 20, sched), "drop");
  assert.equal(STORY.voiceDecision("p_plastic", 20, sched, { pair: true }), "play");
  assert.equal(STORY.voiceDecision("p_there", 26.5, sched), "play");
  assert.equal(STORY.voiceDecision("n_open", 2, sched), "wait");
});

test("every inner-voice line is one sentence of six words or fewer, and repeats rotate", () => {
  for (const [id, line] of Object.entries(STORY.LINES)) {
    if (line.kind !== "p") continue;
    assert.ok(line.text.split(/\s+/).length <= 6, id + " is too long");
    assert.equal((line.text.replace(/\.\.\./g, "").match(/[.?!]/g) || []).length, 1, id + " must be one sentence");
  }
  let s = STORY.createState();
  const seen = [];
  for (let i = 0; i < 4; i++) { const r = STORY.pickAlternate(s, "p_door_first"); s = r.state; seen.push(r.id); }
  assert.deepEqual(seen, ["p_door_first_a", "p_door_first_b", "p_door_first_c", "p_door_first_c"]);
});

test("a saved state from an older shape loads with defaults", () => {
  const s = STORY.ensureState({ done: { stub_read: true } });
  assert.equal(s.flags.lightOn, true);
  assert.deepEqual(s.order, ["stub_read"]);
  assert.equal(STORY.nextStep(s).id, "cardboard_out");
});
