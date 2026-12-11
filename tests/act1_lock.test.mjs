import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), "..");
const sim = require("../sim.js");
const act2 = require("../act2_hustle.js");
const save = require("../save_state.js");
const world = require("../world_state.js");

function finishedAct1() {
  let s = sim.startAct1(sim.createInitialState());
  for (let i = 1; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;
  s = sim.completeDynoNow(sim.mountOnDyno(s).state).state;
  s = sim.sleepAndWake(sim.packAndShipPrototype(s).state).state;
  return sim.acceptPilotPO(sim.answerPhone(s).state);
}

const LATER_ACT_WORDS = /Act 2|Act 3|Factory|Depot|Pitch|crew|console|\[Tab\]/i;

test("The live game ships with only Act 1 unlocked, and signing the pilot order ends the act", () => {
  assert.equal(sim.ACTS_UNLOCKED_DEFAULT, 1);
  assert.equal(sim.getActsUnlocked(), 1);
  const res = finishedAct1();
  assert.equal(res.ok, true);
  assert.equal(res.act1Complete, true);
  let s = res.state;
  assert.equal(s.phase, "act1_complete");
  assert.equal(s.activeContract, null, "no order clock runs behind the lock");
  assert.equal(s.pilotOrder.qty, 12);
  assert.deepEqual(world.checkInvariants(s), []);
  assert.equal(sim.acceptPilotPO(s).ok, false);

  // The player can keep living in the garage: nights pass, nothing is due, nothing breaks.
  const later = sim.advanceTime(s, 12);
  assert.equal(later.events.length, 0);
  assert.equal(later.state.cash, s.cash);
  assert.equal(sim.sleepAndWake(s).ok, true);
  assert.equal(world.getGarageWorld(later.state, null).shipBox, "gone");
  assert.deepEqual(world.checkInvariants(later.state), []);

  // Nothing the player reads mentions what they cannot reach.
  const journey = sim.getCampaignJourneyProgress(s);
  assert.equal(journey.steps.length, 1);
  assert.equal(journey.steps[0].status, "done");
  assert.equal(journey.steps[0].action, "ending");
  const sum = world.getAct1Summary(s);
  assert.equal(sum.rows.length, 5);
  assert.equal(world.getAct1Summary(sim.createInitialState()), null);
  const builtRow = sum.rows.find((r) => r.label === "Built").value;
  const dynoRow = sum.rows.find((r) => r.label === "Dyno result").value;
  assert.equal(builtRow, "20 of 20 parts seated by hand, 3x M6 flange bolts at 12.0\u00A0N\u00B7m");
  assert.equal(dynoRow, "Opened at 82.0\u00A0\u00B0C, 8.0\u00A0mm stroke, 0.0\u00A0sccm leak");

  // Distinct bolt torques still list every measured value cleanly with non-breaking unit spaces.
  const mixed = Object.assign({}, s, { torqueResults: { 18: 11.8, 19: 12.0, 20: 12.2 } });
  const mixedBuilt = world.getAct1Summary(mixed).rows.find((r) => r.label === "Built").value;
  assert.equal(mixedBuilt, "20 of 20 parts seated by hand, 3x M6 flange bolts at 11.8\u00A0N\u00B7m, 12.0\u00A0N\u00B7m, 12.2\u00A0N\u00B7m");

  const shown = [world.getObjective(s).text, journey.steps[0].progressText, journey.steps[0].unlockCriteria, journey.nextUnlock,
    world.getBenchCard(s).title, world.getBenchCard(s).next, world.getBenchCard(s).button, world.getRecap(s).lines.join(" "),
    sum.title, sum.subtitle, sum.closingLine].concat(sum.rows.map((r) => r.label + " " + r.value));
  for (const text of shown) assert.doesNotMatch(text, LATER_ACT_WORDS, text);
  assert.equal(sum.nextCard, "Act 2 is in production.");
});

test("A save from Act 2 or later loads as a finished Act 1 in the garage and loses nothing", () => {
  sim.setActsUnlocked(5);
  let s = finishedAct1().state;
  assert.equal(s.phase, "manufacturing");
  s = sim.orderKits(s, 12).state;
  s = act2.negotiateWorker(act2.depotPool(s, 7).state, "carlos_m", 29).state;
  s = act2.runCrewShift(s, { noGhosting: true, rngSeed: 11 }).state;
  const raw = save.serializeCampaign({ simState: s, activeScene: "factory" });
  assert.equal(JSON.parse(raw).activeScene, "factory");

  sim.setActsUnlocked(1);
  const locked = save.deserializeCampaign(raw);
  assert.equal(locked.ok, true);
  assert.equal(locked.data.activeScene, "garage", "never into a locked scene");
  const ls = locked.data.simState;
  assert.equal(ls.phase, "act1_complete");
  assert.equal(ls.activeContract, null);
  assert.ok(world.getAct1Summary(ls), "the ending is available");
  assert.deepEqual(world.checkInvariants(ls), []);
  assert.equal(sim.advanceTime(ls, 9).events.filter((e) => /deadline|contract/.test(e.type)).length, 0);
  assert.equal(sim.getCampaignJourneyProgress(ls).steps.length, 1);

  // Saved again while locked, then opened after the unlock: the Act 2 progress is back.
  const resaved = save.serializeCampaign({ simState: ls, activeScene: "garage" });
  sim.setActsUnlocked(5);
  const back = save.deserializeCampaign(resaved).data.simState;
  assert.equal(back.phase, "manufacturing");
  assert.deepEqual(back.activeContract, s.activeContract);
  assert.deepEqual(back.act2.crew, s.act2.crew);
  assert.equal(back.finishedUnits, s.finishedUnits);
  assert.equal(back.lockedProgress, undefined);

  // A run finished under the lock starts the order's five days when Act 2 opens.
  sim.setActsUnlocked(1);
  const done = sim.advanceTime(finishedAct1().state, 3).state;
  sim.setActsUnlocked(5);
  const opened = sim.loadState(done).state;
  assert.equal(opened.phase, "manufacturing");
  assert.equal(opened.activeContract.dueDay, opened.day + 5);
  assert.equal(sim.setActsUnlocked("junk"), 1, "an invalid override falls back to the lock");
});

test("Every route into a locked act is closed in the page", () => {
  const html = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
  const ui = fs.readFileSync(path.join(ROOT, "act2_ui.js"), "utf8");
  for (const fn of ["function toggleFactoryConsole(forceState, tabName) {", "function enterDepotLot() {", "function enterPitchRoom(optionalInvestorId) {", "function enterFactoryFloor() {"]) {
    const at = html.indexOf(fn);
    assert.ok(at !== -1, fn);
    assert.match(html.slice(at + fn.length, at + fn.length + 60), /^\s*if \(ACTS_LOCKED\) return;/, fn + " must refuse while locked");
  }
  for (const fn of ["function toggleModal(forceState, tabName) {", "function onPilotPOAccepted() {"]) {
    const at = ui.indexOf(fn);
    assert.match(ui.slice(at + fn.length, at + fn.length + 60), /^\s*if \(actsLocked\(\)\) return;/, fn + " must refuse while locked");
  }
  for (const id of ["#navConsole", "#navAct2", "#navFactoryFloor", "#act2PilotBanner", "#act2Modal", "#factoryModal"]) {
    assert.ok(html.includes("body.actsLocked " + id), id + " must be hidden while locked");
  }
  assert.doesNotMatch(html, /URLSearchParams|location\.search|location\.hash/, "no URL parameter may reach the lock");
  assert.equal((html.match(/setActsUnlocked\(/g) || []).length, 1, "the page sets the lock in exactly one place");
});
