import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const sim = require("../sim.js");
sim.setActsUnlocked(5); // this file covers the later acts, which the live game keeps locked
const act2 = require("../act2_hustle.js");
const save = require("../save_state.js");
const world = require("../world_state.js");

function sound(s, label) {
  assert.deepEqual(world.checkInvariants(s), [], "invariants must hold: " + label);
  const w = world.getGarageWorld(s, null);
  assert.ok([w.benchValve, w.dynoValve, w.boxValve].filter(Boolean).length <= 1, "valve in one place at most: " + label);
  return w;
}

function assembled() {
  let s = sim.startAct1(sim.createInitialState());
  for (let i = 1; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;
  return s;
}

function tested() {
  let s = sim.mountOnDyno(assembled()).state;
  return sim.completeDynoNow(s).state;
}

function manufacturing() {
  let s = sim.packAndShipPrototype(tested()).state;
  s = sim.sleepAndWake(s).state;
  s = sim.answerPhone(s).state;
  return sim.acceptPilotPO(s).state;
}

test("The prototype moves through one stage at a time and is never in two places", () => {
  let s = sim.startAct1(sim.createInitialState());
  let w = sound(s, "fresh");
  assert.equal(w.prototypeStage, "parts_on_bench");
  assert.equal(w.shipBox, "open");
  assert.equal(w.parts[1], "tray");

  s = sim.installPart(s, 1, 12.0).state;
  w = sound(s, "one part");
  assert.equal(w.prototypeStage, "assembling");
  assert.equal(w.parts[1], "assembly");
  assert.equal(w.parts[2], "tray");
  assert.equal(sim.installPart(s, 1, 12.0).ok, false, "a seated part cannot be seated again");
  assert.equal(sim.installPart(s, 3, 12.0).ok, false, "parts seat in sequence");

  s = assembled();
  assert.equal(sound(s, "assembled").prototypeStage, "assembled");
  assert.equal(sim.packAndShipPrototype(s).ok, false, "cannot pack before the dyno test");

  s = sim.mountOnDyno(s).state;
  w = sound(s, "on dyno");
  assert.equal(w.valveAt, "dyno");
  assert.equal(w.benchValve, false);
  assert.equal(world.getGarageWorld(s, { cameraMode: "workbench" }).valveAt, "bench", "inspection brings it back to the bench");
  assert.equal(world.getGarageWorld(s, { cameraMode: "workbench" }).dynoValve, false);

  s = sim.completeDynoNow(s).state;
  assert.equal(sound(s, "tested").prototypeStage, "tested");
  assert.equal(sim.startDynoCycle(s).ok, false, "the dyno test cannot run twice");
  assert.equal(sim.mountOnDyno(s).ok, false);

  const packed = sim.packAndShipPrototype(s);
  assert.equal(packed.ok, true);
  s = packed.state;
  w = sound(s, "packed");
  assert.equal(w.prototypeStage, "packed");
  assert.equal(w.shipBox, "sealed");
  assert.equal(w.valveAt, "box");
  assert.equal(w.dynoValve, false);
  assert.equal(s.shippedPrototype, false, "packed is not yet shipped: the box waits for the courier");
  const again = sim.packAndShipPrototype(s);
  assert.equal(again.ok, false, "no double shipping");
  assert.ok(again.reason.length > 0);
  assert.equal(again.state.shipments.length, 1);
  assert.equal(world.getActionAvailability(s, "pack_prototype").ok, false);
  assert.equal(world.getActionAvailability(s, "sleep").ok, true);
});

test("An overnight shipment leaves at pickup and arrives the next morning, and the box is gone", () => {
  let s = sim.packAndShipPrototype(tested()).state;
  assert.equal(world.getInTransit(s)[0].status, "awaiting_pickup");
  const dayPacked = s.day;

  const res = sim.sleepAndWake(s);
  assert.equal(res.ok, true);
  assert.equal(res.event, "morning_ringing");
  assert.deepEqual(res.events.map((e) => e.type), ["shipment_departed", "shipment_delivered", "morning_ringing"]);
  s = res.state;
  assert.equal(s.day, dayPacked + 1);
  assert.equal(s.clockMin, sim.DAY_START_MIN + 10, "the phone rings at 6:40");
  assert.equal(s.shipments[0].departDay, dayPacked);
  assert.equal(s.shipments[0].arriveDay, dayPacked + 1);

  let w = sound(s, "next morning");
  assert.equal(w.prototypeStage, "delivered");
  assert.equal(w.shipBox, "gone");
  assert.equal(w.valveAt, "gone");
  assert.equal(w.boxValve, false);
  assert.equal(w.courierReceipt, true);
  assert.equal(w.phoneRinging, true);
  assert.equal(sim.sleepAndWake(s).ok, false, "the ringing phone must be answered before sleeping again");

  // The box stays gone on every later day, in every camera mode.
  s = sim.acceptPilotPO(sim.answerPhone(s).state).state;
  assert.equal(sim.acceptPilotPO(s).ok, false, "the pilot PO cannot be signed twice");
  for (let d = 0; d < 4; d++) {
    s = sim.sleepAndWake(s).state;
    w = sound(s, "day " + s.day);
    assert.equal(w.shipBox, "gone");
    assert.equal(world.getGarageWorld(s, { cameraMode: "workbench" }).benchValve, false, "no valve on the bench with no stock");
  }
  assert.equal(sim.packAndShipPrototype(s).ok, false, "a shipped prototype cannot ship again");
  assert.equal(s.phase, "manufacturing");
});

test("Counts conserve: built minus shipped equals stock, and nothing ships that does not exist", () => {
  let s = manufacturing();
  assert.equal(sim.shipFinishedBatch(s).ok, false, "nothing to ship yet");
  assert.equal(sim.buildHandsOnPrecisionUnit(s).ok, false, "no kits, no build");

  s = sim.orderKits(s, 12).state;
  const kits = s.rawKits;
  s = sim.buildHandsOnPrecisionUnit(s).state;
  s = sim.buildBenchBatch(s, 3).state;
  assert.equal(s.rawKits + s.totalBuilt + s.totalScrap, kits, "every kit became a unit, scrap, or is still a kit");
  sound(s, "after builds");
  assert.equal(world.getGarageWorld(s, { cameraMode: "workbench" }).benchValve, true, "a stock unit can be inspected on the bench");

  for (const bad of [0, -3, NaN, "x"]) assert.equal(sim.shipFinishedBatch(s, bad).ok, false, "invalid quantity " + bad);
  const stock = s.finishedUnits;
  const shipped = sim.shipFinishedBatch(s, 999);
  assert.equal(shipped.shipped, stock, "cannot ship more than is on hand");
  s = shipped.state;
  assert.equal(s.finishedUnits, 0);
  assert.equal(s.activeContract.shipped, stock);
  assert.equal(s.receivables.length, 1, "one shipment, one invoice");
  assert.equal(s.receivables[0].amount, stock * 145);
  assert.equal(sim.shipFinishedBatch(s).ok, false, "the same units cannot ship twice");
  sound(s, "after shipping");
  assert.equal(world.getInTransit(s).some((x) => x.kind === "units" && x.status === "in_transit" && x.qty === stock), true);

  const cashBefore = s.cash;
  const paid = sim.advanceTime(s, 30).state;
  assert.equal(paid.cash, cashBefore + stock * 145, "the invoice is paid exactly once");
  assert.equal(paid.receivables.length, 0);
  assert.equal(sim.advanceTime(paid, 30).state.cash, paid.cash, "no second payment");
});

test("The purchase-order deadline counts down, warns first, then costs something real", () => {
  let s = manufacturing();
  const due = s.activeContract.dueDay;
  assert.equal(due, s.day + 5);
  assert.equal(world.getDeadlines(s)[0].daysLeft, 5);
  assert.equal(world.getDeadlines(s)[0].status, "ok");
  assert.match(world.getObjective(s).text, /0\/12 units/);
  assert.match(world.getObjective(s).text, /5 days/);

  const seen = [];
  const repStart = s.reputation;
  while (s.activeContract) {
    const res = sim.sleepAndWake(s);
    s = res.state;
    for (const e of res.events) if (/deadline|contract/.test(e.type)) seen.push(e.type + "@" + s.day);
    sound(s, "countdown day " + s.day);
    if (s.activeContract && !s.activeContract.late) {
      assert.equal(world.getDeadlines(s)[0].daysLeft, due - s.day, "countdown follows the calendar");
    }
  }
  assert.deepEqual(seen, [
    "deadline_warning@" + (due - 2),
    "deadline_warning@" + (due - 1),
    "deadline_warning@" + due,
    "deadline_missed@" + (due + 1),
    "contract_canceled@" + (due + 1 + sim.LATE_GRACE_DAYS)
  ]);
  assert.equal(s.reputation, Math.max(0, Math.max(0, repStart - 8) - 15), "both penalties applied, floored at zero");
  assert.ok(s.reputation < repStart);
  assert.equal(s.failedContracts.length, 1);
  assert.equal(world.getDeadlines(s).length, 0);

  // Late price cut applies to units shipped after the miss.
  let late = sim.advanceTime(sim.orderKits(manufacturing(), 2).state, 6).state;
  assert.equal(late.activeContract.late, true);
  assert.equal(late.activeContract.unitPrice, Math.round(145 * 0.9));
  assert.equal(world.getDeadlines(late)[0].status, "late");
  late = sim.buildHandsOnPrecisionUnit(late).state;
  assert.equal(sim.shipFinishedBatch(late).invoiceAmount, Math.round(145 * 0.9));

  // Shipping everything on time means no warning becomes a penalty.
  let onTime = sim.orderKits(manufacturing(), 12).state;
  for (let d = 0; d < 3 && onTime.activeContract; d++) {
    while (sim.buildHandsOnPrecisionUnit(onTime).ok) onTime = sim.buildHandsOnPrecisionUnit(onTime).state;
    onTime = sim.shipFinishedBatch(onTime).state;
    if (onTime.activeContract) onTime = sim.sleepAndWake(onTime).state;
  }
  assert.equal(onTime.activeContract, null);
  assert.deepEqual(onTime.completedContracts, ["meridian_pilot_12"]);
  assert.equal(onTime.failedContracts.length, 0);
  assert.equal(onTime.totalShipped, 12);
});

test("Skipping several days at once equals living through them one at a time", () => {
  let s = sim.orderKits(manufacturing(), 12).state;
  s = sim.buildBenchBatch(s, 4).state;
  s = sim.shipFinishedBatch(s, 3).state;
  s = sim.hireRole(s, sim.HIRING_ROLES.find((r) => r.stageReq === 1).id).state;
  s = sim.takeLoan(s, sim.LOAN_OFFERS.find((l) => l.stageReq === 1).id).state;
  assert.ok(s.loans.length === 1 && s.receivables.length === 1);

  for (const n of [1, 2, 5, 9, 40]) {
    const skipped = sim.advanceTime(s, n);
    let stepped = s;
    let slept = s;
    const events = [];
    for (let i = 0; i < n; i++) {
      const r = sim.advanceTime(stepped, 1);
      stepped = r.state;
      events.push(...r.events);
      slept = sim.sleepAndWake(slept).state;
    }
    assert.deepEqual(skipped.state, stepped, n + " days at once equals " + n + " single days");
    assert.deepEqual(skipped.state, slept, n + " days at once equals sleeping " + n + " times");
    assert.deepEqual(skipped.events, events, "the same events happen in the same order");
    sound(skipped.state, "after " + n + " days");
  }
  assert.deepEqual(sim.advanceTime(s, 0).state, s, "zero days changes nothing");
  assert.equal(sim.advanceTime(s, 3).state.day, s.day + 3);
});

test("The clock moves only by actions with a stated cost", () => {
  let s = sim.startAct1(sim.createInitialState());
  assert.equal(s.clockMin, sim.ACT1_START_MIN);
  assert.equal(world.getClock(s).label, "Day 1 | 11:30 PM");
  s = sim.installPart(s, 1, 12.0).state;
  assert.equal(s.clockMin, sim.ACT1_START_MIN + sim.ACTION_COSTS.install_part);
  assert.equal(sim.installPart(s, 5, 12.0).state.clockMin, s.clockMin, "a refused action costs no time");

  s = manufacturing();
  assert.equal(s.clockMin, sim.DAY_START_MIN + 10 + sim.ACTION_COSTS.phone_call);
  assert.equal(s.timeOfDay, "morning");
  s = sim.orderKits(s, 12).state;
  const before = s.clockMin;
  s = sim.buildHandsOnPrecisionUnit(s).state;
  assert.equal(s.clockMin, before + 120);
  assert.equal(s.workHoursLeft, sim.FOUNDER_DAILY_HOURS - 2);
  while (sim.buildHandsOnPrecisionUnit(s).ok) s = sim.buildHandsOnPrecisionUnit(s).state;
  assert.equal(s.workHoursLeft, 0);
  assert.match(sim.buildHandsOnPrecisionUnit(s).reason, /Sleep/);
  s = sim.sleepAndWake(s).state;
  assert.equal(s.clockMin, sim.DAY_START_MIN);
  assert.equal(s.workHoursLeft, sim.FOUNDER_DAILY_HOURS);

  // One crew shift per game day.
  s = act2.negotiateWorker(act2.depotPool(s, 7).state, "carlos_m", 29).state;
  s = sim.orderKits(s, 12).state;
  const shift = act2.runCrewShift(s, { noGhosting: true, rngSeed: 11 });
  assert.equal(shift.ok, true);
  assert.equal(shift.state.clockMin, sim.CREW_SHIFT_END_MIN);
  const second = act2.runCrewShift(shift.state, { noGhosting: true, rngSeed: 12 });
  assert.equal(second.ok, false);
  assert.match(second.reason, /Sleep/);
  sound(shift.state, "after crew shift");
  assert.equal(act2.runCrewShift(sim.sleepAndWake(shift.state).state, { noGhosting: true, rngSeed: 12 }).ok, true);
});

test("Save and reload round trips keep the world and the clock exactly", () => {
  const stages = {
    assembling: sim.installPart(sim.startAct1(sim.createInitialState()), 1, 12.0).state,
    tested: tested(),
    packed: sim.packAndShipPrototype(tested()).state,
    ringing: sim.sleepAndWake(sim.packAndShipPrototype(tested()).state).state,
    manufacturing: sim.shipFinishedBatch(sim.buildBenchBatch(sim.orderKits(manufacturing(), 12).state, 2).state).state
  };
  for (const [name, s] of Object.entries(stages)) {
    const raw = save.serializeCampaign({ simState: s, activeScene: "garage", savedAt: "2026-01-01T00:00:00.000Z" });
    assert.equal(JSON.parse(raw).version, save.SAVE_VERSION);
    const res = save.deserializeCampaign(raw);
    assert.equal(res.ok, true, name);
    assert.deepEqual(res.repairs, [], name + " needs no repair");
    const back = res.data.simState;
    for (const k of Object.keys(s)) assert.deepEqual(back[k], s[k], name + "." + k + " survives the round trip");
    assert.deepEqual(world.getGarageWorld(back, null), world.getGarageWorld(s, null), name + ": same world after reload");
    assert.deepEqual(world.getHudModel(back), world.getHudModel(s), name + ": same HUD after reload");
    sound(back, name + " reloaded");
  }
  const recap = world.getRecap(stages.manufacturing);
  assert.match(recap.lines[0], /stood still/);
  assert.ok(recap.lines.some((l) => /^Deadline:/.test(l)));
  assert.ok(recap.lines.some((l) => /^Shipment:/.test(l)));
});

test("A version 1 save loads into the corrected world: a shipped prototype leaves no box on the bench", () => {
  // The reported case: shipped on Day 1 under the old rules, now Day 3 with the pilot PO signed.
  const old = manufacturing();
  const v1 = Object.assign({}, sim.advanceTime(old, 1).state, { version: 1, packedPrototype: true, shippedPrototype: true, timeOfDay: "morning" });
  delete v1.shipments; delete v1.clockMin; delete v1.shipmentSeq; delete v1.invoiceSeq; delete v1.failedContracts;
  const res = save.deserializeCampaign(JSON.stringify({ version: 1, format: "epiphany_campaign_v1", activeScene: "garage", sim: v1 }));
  assert.equal(res.ok, true);
  assert.equal(res.fromVersion, 1);
  const s = res.data.simState;
  assert.equal(s.version, sim.SAVE_VERSION);
  let w = sound(s, "migrated");
  assert.equal(w.shipBox, "gone");
  assert.equal(w.boxValve, false);
  assert.equal(w.courierReceipt, true);
  assert.equal(s.clockMin, sim.DAY_START_MIN);
  assert.equal(s.activeContract.dueDay, old.activeContract.dueDay, "the deadline is kept");

  // Old rules set "shipped" at packing time. Before the first sleep the box must still be on the bench, sealed.
  const v1Packed = Object.assign({}, tested(), { version: 1, phase: "sleep_ready", packedPrototype: true, shippedPrototype: true });
  delete v1Packed.shipments; delete v1Packed.clockMin;
  const packed = sim.loadState(v1Packed).state;
  w = sound(packed, "migrated packed");
  assert.equal(w.shipBox, "sealed");
  assert.equal(sim.sleepAndWake(packed).state.phase, "morning_ringing");

  // The flat legacy sim save (no campaign wrapper) still upgrades.
  const flat = save.deserializeCampaign(JSON.stringify(v1));
  assert.equal(flat.ok, true);
  assert.equal(flat.upgradedLegacy, true);
  sound(flat.data.simState, "flat legacy");
});

test("Damaged saves are repaired or rejected, and never crash", () => {
  const good = manufacturing();
  const damage = [
    { packedPrototype: false, shippedPrototype: false },
    { installedParts: [1, 2, 2, 9, "x"] },
    { dyno: null },
    { dyno: { running: true, completed: true, mounted: true } },
    { phase: "no_such_phase" },
    { phase: "explore_garage" },
    { day: -4, cash: "lots", rawKits: -2, finishedUnits: 3.7, totalBuilt: 0, totalShipped: 1 },
    { activeContract: { qty: 12, shipped: 40, unitPrice: 145, dueDay: 9, id: "meridian_pilot_12" } },
    { activeContract: "soon", receivables: [null, { id: 4 }, { id: "INV-1", amount: 50, dueDay: 9 }], loans: "none" },
    { shipments: [null, { kind: "units", qty: 2, status: "in_transit" }, { kind: "prototype", status: "awaiting_pickup" }, 7] },
    { clockMin: "noon", workHoursLeft: 99, stage: 12, log: [1, "ok"] }
  ];
  for (const d of damage) {
    const res = sim.loadState(JSON.stringify(Object.assign({}, good, d)));
    assert.ok(res.state, "repairable: " + JSON.stringify(d));
    assert.ok(res.repairs.length > 0 || d.clockMin, "repairs are reported: " + JSON.stringify(d));
    sound(res.state, "repaired " + JSON.stringify(d));
    assert.ok(Number.isFinite(res.state.cash) && res.state.day >= 1);
    assert.equal(sim.advanceTime(res.state, 3).ok, true, "a repaired save keeps playing");
  }
  for (const junk of ["", "{", "null", "[]", "42", JSON.stringify({ version: 2 }), JSON.stringify({ version: 7, installedParts: [] }), undefined, null, 5]) {
    const res = sim.loadState(junk);
    assert.equal(res.state, null);
    assert.ok(res.error.length > 0);
    assert.equal(save.deserializeCampaign(junk).ok, false);
  }
});

test("A save taken mid-dyno-run or mid-call resumes at a sound point, not past it", () => {
  let s = sim.startDynoCycle(sim.mountOnDyno(assembled()).state).state;
  s = sim.stepDynoCycle(s, 0.7).state;
  assert.equal(s.phase, "dyno_running");
  const d = sim.loadState(sim.serializeState(s));
  assert.equal(d.state.phase, "dyno_ready", "the run does not finish itself while the game is closed");
  assert.equal(d.state.dyno.completed, false);
  assert.equal(d.state.dyno.mounted, true, "the valve is still on the rig");
  assert.equal(d.state.dyno.progress, 0);
  assert.equal(d.state.clockMin, s.clockMin);
  assert.equal(d.repairs.length, 1);
  sound(d.state, "interrupted dyno");
  assert.equal(sim.startDynoCycle(d.state).ok, true, "the cycle can be run again");

  let c = sim.packAndShipPrototype(tested()).state;
  c = sim.sleepAndWake(c).state;
  c = sim.answerPhone(c).state;
  c = sim.advancePhoneCall(c).state;
  const r = sim.loadState(sim.serializeState(c));
  assert.equal(r.state.phase, "morning_ringing", "a dropped call rings again");
  assert.equal(r.state.phoneStep, 0);
  sound(r.state, "dropped call");
});

test("The player's saved position survives a reload, and a damaged one is dropped", () => {
  const s = Object.assign(assembled(), { player: { x: 0.4, z: -1.6, yaw: 1.2, pitch: -0.1, crouch: false } });
  const ok = sim.loadState(sim.serializeState(s));
  assert.deepEqual(ok.state.player, s.player);
  assert.deepEqual(ok.repairs, []);
  const bad = sim.loadState(sim.serializeState(Object.assign(assembled(), { player: { x: "near the car" } })));
  assert.equal(bad.state.player, undefined);
  assert.equal(bad.repairs.length, 1);
});

test("Voiced hints are recorded once and survive save and load; a damaged list is cleaned", () => {
  let s = sim.createInitialState();
  s = sim.markHintVoiced(s, "h_door");
  assert.equal(sim.markHintVoiced(s, "h_door"), s, "a hint already voiced changes nothing");
  s = sim.markHintVoiced(s, "h_dye");
  const loaded = sim.loadState(sim.serializeState(s));
  assert.deepEqual(loaded.state.voicedHints, ["h_door", "h_dye"]);
  assert.deepEqual(loaded.repairs, []);
  const old = JSON.parse(sim.serializeState(s));
  delete old.voicedHints;
  assert.deepEqual(sim.loadState(JSON.stringify(old)).state.voicedHints, [], "an older save starts with none voiced");
  old.voicedHints = ["h_door", 7, "h_door", ""];
  const fixed = sim.loadState(JSON.stringify(old));
  assert.deepEqual(fixed.state.voicedHints, ["h_door"]);
  assert.equal(fixed.repairs.length, 1);
});
