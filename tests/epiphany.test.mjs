import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const sim = require("../sim.js");
sim.setActsUnlocked(5); // this file covers the later acts, which the live game keeps locked

test("DFR data integrity: 20 BOM parts, 4 subassemblies, 5 stages, 16 hiring roles, 5 R&D gens", () => {
  assert.equal(sim.BOM_PARTS.length, 20);
  assert.equal(sim.SUBASSEMBLIES.length, 4);
  assert.equal(sim.FACTORY_STAGES.length, 5);
  assert.equal(sim.HIRING_ROLES.length, 16);
  assert.equal(sim.PRODUCT_GENERATIONS.length, 5);

  const ids = sim.BOM_PARTS.map((p) => p.id);
  assert.equal(ids[0], "part_01");
  assert.equal(ids[16], "part_17");
  assert.equal(ids[17], "part_18");
  assert.equal(ids[18], "part_19");
  assert.equal(ids[19], "part_20");
  assert.equal(sim.BOM_PARTS[16].needsTorque, true);
  assert.equal(sim.BOM_PARTS[16].torqueNm, 12.0);
  assert.equal(sim.BOM_PARTS[17].needsTorque, true);
  assert.equal(sim.BOM_PARTS[18].needsTorque, true);
});

test("Act 1 20-part sequential assembly enforces order and 12.0 Nm torque window", () => {
  let s = sim.startAct1(sim.createInitialState());
  assert.equal(s.phase, "explore_garage");

  // Out-of-order rejected
  const badOrder = sim.installPart(s, 3);
  assert.equal(badOrder.ok, false);

  // Install parts 1..16
  for (let i = 1; i <= 16; i++) {
    const res = sim.installPart(s, i);
    assert.equal(res.ok, true, `part ${i} failed`);
    s = res.state;
  }
  assert.equal(s.installedParts.length, 16);
  assert.equal(s.phase, "assemble");

  // Bad torque rejected on flange bolt 17
  const underTorque = sim.installPart(s, 17, 6.5);
  assert.equal(underTorque.ok, false);
  const overTorque = sim.installPart(s, 17, 16.0);
  assert.equal(overTorque.ok, false);

  // Good torque accepted on 17, 18, 19 and final plug 20
  for (let b = 17; b <= 19; b++) {
    const res = sim.installPart(s, b, 12.0);
    assert.equal(res.ok, true);
    s = res.state;
  }
  const finalRes = sim.installPart(s, 20);
  assert.equal(finalRes.ok, true);
  assert.equal(finalRes.completed, true);
  s = finalRes.state;
  assert.equal(s.installedParts.length, 20);
  assert.equal(s.phase, "dyno_ready");
});

test("Thermal dyno cycle reaches 82C-88C Eureka state with 8.0 mm wax stroke and 0.0 sccm leak", () => {
  let s = sim.startAct1(sim.createInitialState());
  for (let i = 1; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;

  const cold = sim.computeDynoTelemetry(0.4);
  assert.ok(cold.tempC < 60);
  assert.equal(cold.strokeMm, 0);
  assert.equal(cold.leakSccm, 0);

  const started = sim.startDynoCycle(s);
  assert.equal(started.ok, true);
  assert.equal(started.state.phase, "dyno_running");

  const mid = sim.stepDynoCycle(started.state, 0.93);
  assert.ok(mid.state.dyno.tempC > 82);
  assert.ok(mid.state.dyno.strokeMm > 2);

  const done = sim.stepDynoCycle(mid.state, 0.2);
  assert.equal(done.completed, true);
  assert.equal(done.state.phase, "eureka");
  assert.equal(done.state.dyno.tempC, 95.0);
  assert.equal(done.state.dyno.strokeMm, 8.0);
  assert.equal(done.state.dyno.openedAtC, 82.0);
  assert.equal(done.state.dyno.leakSccm, 0.0);
});

test("Pack, ship, sleep, morning phone call, and Meridian Auto 12-unit pilot PO", () => {
  let s = sim.startAct1(sim.createInitialState());
  for (let i = 1; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;
  s = sim.completeDynoNow(s).state;

  const packed = sim.packAndShipPrototype(s);
  assert.equal(packed.ok, true);
  assert.equal(packed.state.phase, "sleep_ready");

  const woke = sim.sleepAndWake(packed.state);
  assert.equal(woke.ok, true);
  assert.equal(woke.state.day, 2);
  assert.equal(woke.state.timeOfDay, "morning");
  assert.equal(woke.state.phase, "morning_ringing");

  const answered = sim.answerPhone(woke.state);
  assert.equal(answered.ok, true);
  assert.equal(answered.state.phase, "phone_call");
  assert.equal(answered.line.id, "v_call_meridian_1");

  const step2 = sim.advancePhoneCall(answered.state);
  assert.equal(step2.line.id, "v_call_meridian_2");
  const step3 = sim.advancePhoneCall(step2.state);
  assert.equal(step3.line.id, "v_call_meridian_3");
  assert.equal(step3.readyToAccept, true);

  const accepted = sim.acceptPilotPO(step3.state);
  assert.equal(accepted.ok, true);
  assert.equal(accepted.state.phase, "manufacturing");
  assert.equal(accepted.contract.qty, 12);
  assert.equal(accepted.contract.unitPrice, 145);
  assert.equal(accepted.contract.netDays, 30);
});

test("Manufacturing loop: kits, precision/batch builds, shipping, Net-30 AR, factoring, hiring, loans, Stage 2 expansion", () => {
  let s = sim.startAct1(sim.createInitialState());
  for (let i = 1; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;
  s = sim.completeDynoNow(s).state;
  s = sim.packAndShipPrototype(s).state;
  s = sim.sleepAndWake(s).state;
  s = sim.answerPhone(s).state;
  s = sim.acceptPilotPO(s).state;

  // Verify small-lot vs bulk MOQ kit pricing
  assert.equal(sim.getKitUnitCost(s, 12), 78);
  assert.equal(sim.getKitUnitCost(s, 25), 54);

  // Order 12 kits @ $78 = $936
  const ordered = sim.orderKits(s, 12);
  assert.equal(ordered.ok, true);
  assert.equal(ordered.totalCost, 936);
  s = ordered.state;
  assert.equal(s.rawKits, 12);

  // Hands-on precision build
  const prec = sim.buildHandsOnPrecisionUnit(s);
  assert.equal(prec.ok, true);
  assert.equal(prec.cpk, 1.67);
  s = prec.state;
  assert.equal(s.finishedUnits, 1);

  // Hire Assembly Operator and QC Inspector
  const hiredOp = sim.hireRole(s, "assembly_operator");
  assert.equal(hiredOp.ok, true);
  s = hiredOp.state;
  assert.equal(sim.getDailyAutoCapacity(s), 4);

  // Advance day so operator builds 4 units overnight
  const nextDay = sim.advanceManufacturingDay(s);
  assert.equal(nextDay.ok, true);
  assert.ok(nextDay.autoBuilt >= 3);
  s = nextDay.state;

  // Build remaining units via bench batch and ship all 12 to fulfill Meridian Pilot PO
  s = sim.orderKits(s, 4).state;
  for (let d = 0; d < 3 && s.finishedUnits < 12; d++) {
    s = sim.buildBenchBatch(s, 5).state;
    if (s.finishedUnits < 12) s = sim.advanceManufacturingDay(s).state;
  }
  assert.ok(s.finishedUnits >= 12);

  const shipped = sim.shipFinishedBatch(s, 12);
  assert.equal(shipped.ok, true);
  assert.equal(shipped.contractCompleted, true);
  assert.equal(shipped.invoiceAmount, 1740);
  s = shipped.state;
  assert.equal(s.receivables.length, 1);
  assert.equal(s.totalShipped, 12);

  // Factor the Net-30 invoice for immediate 95% cash
  const cashBefore = s.cash;
  const factored = sim.factorReceivable(s, s.receivables[0].id);
  assert.equal(factored.ok, true);
  s = factored.state;
  assert.ok(s.cash > cashBefore + 1600);

  // Take SBA Microloan ($15,000) and expand to Stage 2: 2,500 sq ft Light Machine Shop!
  const loanRes = sim.takeLoan(s, "sba_micro");
  assert.equal(loanRes.ok, true);
  s = loanRes.state;

  const stage2 = sim.upgradeFactoryStage(s);
  assert.equal(stage2.ok, true);
  assert.equal(stage2.state.stage, 2);
  s = stage2.state;

  // Save/load round trip
  const raw = sim.serializeState(s);
  const loaded = sim.deserializeState(raw);
  assert.deepEqual(loaded, s);
});

test("Marketing campaigns boost OEM ASP and R&D unlocks Gen 2 at Stage 2", () => {
  let s = sim.startAct1(sim.createInitialState());
  for (let i = 1; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;
  s = sim.completeDynoNow(s).state;
  s = sim.packAndShipPrototype(s).state;
  s = sim.sleepAndWake(s).state;
  s = sim.answerPhone(s).state;
  s = sim.acceptPilotPO(s).state;

  // Run SAE whitepaper marketing campaign ($600 -> +4% ASP, +15 rep)
  const mkt = sim.runMarketing(s, "thermal_whitepaper");
  assert.equal(mkt.ok, true);
  assert.equal(sim.getMarketingPriceMultiplier(mkt.state), 1.04);
  s = mkt.state;

  // Advance to Stage 2 via loan + completed pilot
  s.cash = 30000;
  s.totalShipped = 12;
  const st2 = sim.upgradeFactoryStage(s);
  assert.equal(st2.ok, true);
  s = st2.state;

  // Unlock Gen 2 Heated-Wax valve
  const gen2 = sim.unlockGeneration(s, 2);
  assert.equal(gen2.ok, true);
  assert.equal(gen2.state.activeGen, 2);
  assert.ok(gen2.state.unlockedGens.includes(2));
});

test("Net-30 receivables mature naturally on due day and financial runway reflects burn", () => {
  let s = sim.startAct1(sim.createInitialState());
  for (let i = 1; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;
  s = sim.completeDynoNow(s).state;
  s = sim.packAndShipPrototype(s).state;
  s = sim.sleepAndWake(s).state;
  s = sim.answerPhone(s).state;
  s = sim.acceptPilotPO(s).state;

  s.finishedUnits = 12;
  const ship = sim.shipFinishedBatch(s, 12);
  assert.equal(ship.ok, true);
  s = ship.state;
  assert.equal(s.receivables.length, 1);
  const dueDay = s.receivables[0].dueDay;
  const cashBefore = s.cash;

  while (s.day < dueDay) {
    s = sim.advanceManufacturingDay(s).state;
  }
  assert.equal(s.receivables.length, 0);
  assert.equal(s.cash, cashBefore + 1740);

  // Take PO bridge loan and verify runway calculation
  s = sim.takeLoan(s, "po_bridge").state;
  const fin = sim.getFinancialSummary(s);
  assert.ok(fin.dailyBurn > 0);
  assert.ok(fin.runwayDays > 0 && fin.runwayDays < 999);
});


test("only the last part in comes back out, never a torqued bolt, and a finished valve goes back to assembling", () => {
  const world = require("../world_state.js");
  let s = sim.startAct1(sim.createInitialState());
  for (let i = 1; i <= 16; i++) s = sim.installPart(s, i).state;
  assert.equal(sim.removePart(s, 15).ok, false, "a part under another stays");
  let r = sim.removePart(s, 16);
  assert.equal(r.ok, true);
  assert.deepEqual(r.state.installedParts, Array.from({ length: 15 }, (_, i) => i + 1));
  assert.deepEqual(world.checkInvariants(r.state), []);
  assert.equal(sim.getPrototypeStage(r.state), "assembling");
  s = sim.installPart(r.state, 16).state;
  for (let i = 17; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;
  assert.equal(s.phase, "dyno_ready");
  assert.equal(sim.removePart(s, 19).ok, false);
  r = sim.removePart(s, 20);
  assert.equal(r.ok, true);
  assert.equal(r.state.phase, "assemble", "no longer ready for the dyno");
  assert.equal(sim.getPrototypeStage(r.state), "assembling");
  const loaded = sim.loadState(JSON.stringify(r.state)).state;
  assert.equal(loaded.installedParts.length, 19, "a save keeps the part out");
  assert.equal(loaded.phase, "assemble");
  assert.equal(sim.removePart(sim.removePart(r.state, 20).state, 19).ok, false, "a torqued bolt stays");
  const tested = Object.assign({}, s, { dyno: Object.assign({}, s.dyno, { mounted: true }) });
  assert.equal(sim.removePart(tested, 20).ok, false, "not once it is on the dyno");
});
