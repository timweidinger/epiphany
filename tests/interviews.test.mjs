import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const sim = require("../sim.js");
const IV = require("../interviews.js");
const act2 = require("../act2_hustle.js");
const save = require("../save_state.js");

const dataDir = path.join(repo, "interviews_data");
const characters = fs.readdirSync(dataDir).filter((f) => f.endsWith(".json")).sort()
  .map((f) => JSON.parse(fs.readFileSync(path.join(dataDir, f), "utf8")));
for (const data of characters) IV.registerCharacter(data);

// Seeds 1 and 4 give the two Carlos variants (see pickVariant).
const SEED_STEADY = 1;
const SEED_RUSTY = 4;

function lotState(seed) {
  let s = sim.startAct1(sim.createInitialState());
  for (let i = 1; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;
  s = sim.completeDynoNow(s).state;
  s = sim.packAndShipPrototype(s).state;
  s = sim.sleepAndWake(s).state;
  s = sim.answerPhone(s).state;
  s = sim.acceptPilotPO(s).state;
  if (seed !== undefined) s = IV.ensureInterviewState(s, seed);
  return act2.depotPool(s).state;
}

function askAll(state, id, questionIds) {
  let s = state;
  for (const q of questionIds) {
    const res = IV.ask(s, id, q);
    assert.equal(res.ok, true, "could not ask " + q + ": " + res.reason);
    s = res.state;
  }
  return s;
}

function carlos(state) {
  return state.act2.dailyPool.find((c) => c.id === "carlos_m");
}

test("every interview file is valid: answers, reachable follow-ups, unique line ids, topic size", () => {
  const scripted = Object.keys(IV.CAST).filter((id) => IV.CAST[id].scripted).sort();
  assert.deepEqual(characters.map((c) => c.id), scripted, "interviews_data files must match the scripted entries of CAST");
  const seenLines = new Set();
  for (const data of characters) {
    assert.deepEqual(IV.validateCharacter(data), [], data.id + " failed validation");
    const script = IV.buildVoiceScript(data);
    for (const line of script.lines) {
      assert.ok(!seenLines.has(line.line_id), "line id used twice: " + line.line_id);
      seenLines.add(line.line_id);
      assert.ok(!line.text.includes(String.fromCharCode(0x2014)) && !line.text.includes(String.fromCharCode(0x2013)), "dash character in " + line.line_id);
    }
    const count = data.questions.length;
    assert.ok(count >= 6 && count <= 20, data.id + " has " + count + " questions");
  }
});

test("the validator rejects a question without an answer, an unreachable follow-up and a duplicate line", () => {
  const base = characters.find((c) => c.id === "carlos_m");
  const noAnswer = JSON.parse(JSON.stringify(base));
  noAnswer.questions[0].answers = [];
  assert.match(IV.validateCharacter(noAnswer).join("\n"), /has no answer/);

  const unreachable = JSON.parse(JSON.stringify(base));
  // The only answer that sets saw_squint in the steady variant does not exist, so a steady-only follow-up on it is dead.
  unreachable.questions.find((q) => q.id === "eyes").answers[0].when = { variant: ["steady"] };
  assert.match(IV.validateCharacter(unreachable).join("\n"), /unreachable in variant 'steady'|can never be spoken/);

  const duplicate = JSON.parse(JSON.stringify(base));
  duplicate.questions[1].answers[0].line = duplicate.questions[0].answers[0].line;
  assert.match(IV.validateCharacter(duplicate).join("\n"), /duplicate line id/);
});

test("a playthrough seed picks each character's variant, and seeds differ", () => {
  assert.equal(IV.ensureInterviewState({ day: 1 }, SEED_STEADY).interviews.variants.carlos_m, "steady");
  assert.equal(IV.ensureInterviewState({ day: 1 }, SEED_RUSTY).interviews.variants.carlos_m, "rusty");
  const again = IV.ensureInterviewState(IV.ensureInterviewState({ day: 1 }, SEED_RUSTY), SEED_STEADY);
  assert.equal(again.interviews.variants.carlos_m, "rusty", "the variant is fixed once chosen");
});

test("hidden traits are true before any question, and a game without interviews keeps roster values", () => {
  assert.equal(carlos(lotState()).qualityPct, 98.5);
  assert.equal(carlos(lotState(SEED_STEADY)).qualityPct, 98.5);
  const rusty = carlos(lotState(SEED_RUSTY));
  assert.equal(rusty.qualityPct, 93.5);
  assert.equal(rusty.unitsPerHour, 2.1);
  assert.equal(rusty.preferredStation, "prep_deburr");

  const known = IV.getKnownStats(lotState(SEED_RUSTY), "carlos_m");
  for (const key of ["unitsPerHour", "qualityPct", "reliabilityPct", "preferredStation", "wageFloor"]) {
    assert.equal(known[key].state, "unknown", key + " should be unknown before the interview");
  }
});

test("an oversell is recorded as a claim and a sharp follow-up exposes it", () => {
  let s = lotState(SEED_RUSTY);
  assert.ok(!IV.getQuestions(s, "carlos_m", "skills").some((q) => q.id === "eyes"), "follow-up hidden at first");

  s = askAll(s, "carlos_m", ["check_work", "pace"]);
  let known = IV.getKnownStats(s, "carlos_m");
  assert.deepEqual(known.qualityPct, { state: "claim", value: 98 });
  assert.deepEqual(known.unitsPerHour, { state: "claim", value: 2.5 });
  assert.equal(IV.getNotes(s, "carlos_m").claims.length, 2);

  const print = IV.ask(s, "carlos_m", "read_print");
  assert.equal(print.answer.line, "carlos_m.read_print.rusty");
  assert.deepEqual(print.unlocked, ["eyes"]);
  s = print.state;
  assert.equal(IV.getQuestions(s, "carlos_m", "skills")[0].id, "eyes", "an unasked follow-up is listed first");

  s = IV.ask(s, "carlos_m", "eyes").state;
  known = IV.getKnownStats(s, "carlos_m");
  assert.deepEqual(known.qualityPct, { state: "fact", value: 93.5 });
  assert.deepEqual(known.unitsPerHour, { state: "fact", value: 2.1 });
  assert.deepEqual(known.preferredStation, { state: "fact", value: "prep_deburr" });
  const notes = IV.getNotes(s, "carlos_m");
  assert.equal(notes.claims.filter((n) => n.contradicted).length, 2, "both claims are marked as not holding up");
});

test("in the steady variant the same claims are confirmed and the follow-up never appears", () => {
  let s = askAll(lotState(SEED_STEADY), "carlos_m", ["check_work", "pace", "read_print", "hands_on"]);
  assert.ok(!IV.getQuestions(s, "carlos_m", "skills").some((q) => q.id === "eyes"));
  assert.equal(IV.ask(s, "carlos_m", "eyes").ok, false);
  const notes = IV.getNotes(s, "carlos_m");
  assert.equal(notes.claims.length, 0);
  assert.ok(notes.facts.some((n) => n.confirmed && /2\.5 valves an hour/.test(n.text)));
  assert.deepEqual(IV.getKnownStats(s, "carlos_m").qualityPct, { state: "fact", value: 98.5 });
});

test("asking again replays the answer for free and changes nothing", () => {
  const first = IV.ask(lotState(SEED_STEADY), "carlos_m", "off_hours");
  const again = IV.ask(first.state, "carlos_m", "off_hours");
  assert.equal(again.repeat, true);
  assert.equal(again.minutes, 0);
  assert.equal(again.answer.line, first.answer.line);
  assert.deepEqual(again.state.interviews, first.state.interviews);
});

test("what you learn changes the wage a candidate accepts", () => {
  const blind = lotState(SEED_STEADY);
  const ask = carlos(blind).askRate;
  const lowOffer = Math.ceil(ask * 0.90);
  assert.equal(act2.negotiateWorker(blind, "carlos_m", lowOffer).outcome, "counter", "a blind 10 percent cut is countered");

  // Motive, rate, steady work (leverage 0.02) and two personal questions (rapport 2): floor moves from 0.93 to 0.89.
  const informed = askAll(blind, "carlos_m", ["why_lot", "rate", "steady_work", "off_hours", "wants"]);
  const floor = IV.getKnownStats(informed, "carlos_m").wageFloor;
  assert.deepEqual(floor, { state: "fact", value: Math.ceil(ask * 0.89) });
  assert.equal(act2.negotiateWorker(informed, "carlos_m", floor.value).outcome, "hired");

  // Pressure on his rate costs goodwill: the floor rises and he walks sooner.
  const insulted = askAll(blind, "carlos_m", ["why_pay_more"]);
  assert.equal(IV.negotiationRatios(insulted, carlos(insulted)).minAcceptRatio, 0.95);
  assert.equal(act2.negotiateWorker(insulted, "carlos_m", Math.floor(ask * 0.86)).outcome, "walked");
  assert.equal(act2.negotiateWorker(blind, "carlos_m", Math.floor(ask * 0.86)).outcome, "counter");
});

test("performance after hiring follows the hidden variant, interviewed or not", () => {
  function shiftOutput(seed) {
    let s = lotState(seed);
    s = act2.negotiateWorker(s, "carlos_m", carlos(s).askRate).state;
    s = act2.assignStation(s, "carlos_m", "manual_assembly").state;
    return { worker: s.act2.crew[0], projection: act2.getCrewProjection(s), state: s };
  }
  const steady = shiftOutput(SEED_STEADY);
  const rusty = shiftOutput(SEED_RUSTY);
  assert.equal(steady.worker.qualityPct, 98.5);
  assert.equal(rusty.worker.qualityPct, 93.5);
  assert.ok(rusty.projection.projectedUnits < steady.projection.projectedUnits);
  assert.ok(rusty.projection.estScrapRate > steady.projection.estScrapRate);

  // The interview tells you where the rusty variant belongs: prep, where he gets the fit bonus.
  const atPrep = act2.getCrewProjection(act2.assignStation(rusty.state, "carlos_m", "prep_deburr").state);
  assert.ok(atPrep.estScrapRate < rusty.projection.estScrapRate);

  // A worked shift shows you the numbers even if you never asked.
  const worked = JSON.parse(JSON.stringify(rusty.state));
  worked.act2.crew[0].shiftsWorked = 1;
  assert.equal(IV.getKnownStats(worked, "carlos_m").qualityPct.state, "fact");
  assert.equal(IV.getKnownStats(rusty.state, "carlos_m").qualityPct.state, "unknown");
});

test("questions cost lot time, and candidates leave while you talk", () => {
  let s = lotState(SEED_STEADY);
  assert.equal(IV.getLotClock(s).label, "6:30 AM");
  const marekLeaves = IV.getVariant(s, "marek_p").leavesAtMin;
  const carlosLeaves = IV.getVariant(s, "carlos_m").leavesAtMin;
  assert.ok(marekLeaves < carlosLeaves);

  const departed = [];
  for (const q of ["past_shops", "journeyman", "warren_shop", "why_lot", "read_print", "torque", "check_work", "pace", "dyno_high", "hands_on"]) {
    const res = IV.ask(s, "carlos_m", q);
    departed.push(...res.departed);
    s = res.state;
  }
  assert.equal(s.interviews.lotMinutes, 27);
  assert.equal(IV.getLotClock(s).label, "6:57 AM");
  assert.ok(departed.includes("marek_p") && departed.includes("elena_s"));
  assert.equal(s.act2.dailyPool.find((c) => c.id === "marek_p").status, "walked");
  assert.equal(act2.negotiateWorker(s, "marek_p", 40).outcome, "walked");
  assert.equal(carlos(s).status, "available", "the person you are talking to waits until you finish");

  const ended = IV.endConversation(s, "carlos_m");
  assert.deepEqual(ended.departed, ["carlos_m"], "his ride came at 6:56 AM while you kept him talking");

  const refreshed = act2.refreshDepotPool(ended.state).state;
  assert.equal(refreshed.act2.dailyPool.find((c) => c.id === "marek_p").status, "walked", "refreshing does not bring people back");

  const nextDay = JSON.parse(JSON.stringify(refreshed));
  nextDay.day += 1;
  const tomorrow = act2.depotPool(IV.ensureInterviewState(nextDay)).state;
  assert.equal(IV.getLotClock(tomorrow).label, "6:30 AM");
  assert.equal(tomorrow.act2.dailyPool.find((c) => c.id === "marek_p").status, "available");
  assert.ok(IV.getNotes(tomorrow, "carlos_m").count > 0, "notes carry over to the next day");
});

test("interview state survives the campaign save and the sim save", () => {
  const s = askAll(lotState(SEED_RUSTY), "carlos_m", ["past_shops", "read_print", "eyes", "off_hours"]);
  const viaSim = sim.deserializeState(sim.serializeState(s));
  assert.deepEqual(viaSim.interviews, s.interviews);

  const loaded = save.deserializeCampaign(save.serializeCampaign({ simState: s, activeScene: "depot_lot" }));
  assert.equal(loaded.ok, true, loaded.error);
  const restored = loaded.data.simState;
  assert.deepEqual(restored.interviews, s.interviews);
  assert.deepEqual(IV.getKnownStats(restored, "carlos_m"), IV.getKnownStats(s, "carlos_m"));
  assert.equal(IV.ask(restored, "carlos_m", "eyes").repeat, true);
});
