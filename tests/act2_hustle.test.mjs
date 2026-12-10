import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const sim = require("../sim.js");
sim.setActsUnlocked(5); // this file covers the later acts, which the live game keeps locked
const act2 = require("../act2_hustle.js");

function makePostPilotState() {
  let s = sim.startAct1(sim.createInitialState());
  for (let i = 1; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;
  s = sim.completeDynoNow(s).state;
  s = sim.packAndShipPrototype(s).state;
  s = sim.sleepAndWake(s).state;
  s = sim.answerPhone(s).state;
  s = sim.acceptPilotPO(s).state;
  return s;
}

test("Home Supply Depot parking lot generates 8 grounded day-laborers and refreshes cleanly", () => {
  const s0 = makePostPilotState();
  const lot = act2.depotPool(s0, 2026);
  assert.equal(lot.ok, true);
  assert.equal(lot.lotTime, "6:30 AM");
  assert.equal(lot.candidates.length, 8);

  const names = lot.candidates.map((c) => c.name);
  for (const expected of ["Carlos M.", "Devon R.", "Hector V.", "Toby K.", "Marek P.", "Elena S.", "Big Ray", "Jules D."]) {
    assert.ok(names.includes(expected), "Missing candidate " + expected);
  }

  const refreshed = act2.refreshDepotPool(lot.state);
  assert.equal(refreshed.ok, true);
  assert.equal(refreshed.candidates.length, 8);
});

test("Wage negotiation enforces walk-off on Marek lowball, counter-offers, premium bonuses, and 4-station cap", () => {
  let s = act2.depotPool(makePostPilotState(), 101).state;

  // Marek P. hates lowballing -> walks immediately below 91% of ask
  const marek = s.act2.dailyPool.find((c) => c.id === "marek_p");
  const walkRes = act2.negotiateWorker(s, "marek_p", Math.floor(marek.askRate * 0.78));
  assert.equal(walkRes.ok, true);
  assert.equal(walkRes.outcome, "walked");
  assert.equal(walkRes.accepted, false);
  s = walkRes.state;

  // Carlos M. counters on slight under-offer, then accepts counter
  const carlos = s.act2.dailyPool.find((c) => c.id === "carlos_m");
  const counterRes = act2.negotiateWorker(s, "carlos_m", Math.floor(carlos.askRate * 0.89));
  assert.equal(counterRes.outcome, "counter");
  assert.ok(counterRes.counterRate >= Math.ceil(carlos.askRate * carlos.minAcceptRatio));
  s = counterRes.state;

  const hireCarlos = act2.negotiateWorker(s, "carlos_m", counterRes.counterRate);
  assert.equal(hireCarlos.accepted, true);
  assert.equal(hireCarlos.outcome, "hired");
  s = hireCarlos.state;

  // Premium offer on Elena S. boosts reliability & loyalty
  const elena = s.act2.dailyPool.find((c) => c.id === "elena_s");
  const hireElena = act2.negotiateWorker(s, "elena_s", Math.ceil(elena.askRate * 1.15));
  assert.equal(hireElena.accepted, true);
  assert.equal(hireElena.tier, "premium");
  assert.ok(hireElena.worker.loyalty >= 85);
  assert.ok(hireElena.worker.reliabilityPct >= elena.reliabilityPct);
  s = hireElena.state;

  // Fill remaining 2 garage folding-table slots (Hector V., Big Ray)
  s = act2.negotiateWorker(s, "hector_v", 25).state;
  s = act2.negotiateWorker(s, "big_ray", 21).state;
  assert.equal(s.act2.crew.length, 4);

  // 5th hire rejected because cramped 2-car garage holds max 4 folding tables
  const fifth = act2.negotiateWorker(s, "devon_r", 25);
  assert.equal(fifth.ok, false);
  assert.equal(fifth.outcome, "garage_full");

  // Reassigning swaps stations cleanly
  const swap = act2.assignStation(s, "hector_v", "pack_ship");
  assert.equal(swap.ok, true);
  assert.equal(swap.swappedWith, "big_ray");
  s = swap.state;

  // Dismiss frees slot
  const dis = act2.dismissWorker(s, "hector_v");
  assert.equal(dis.ok, true);
  assert.equal(dis.state.act2.crew.length, 3);
});

test("Garage crew shift deducts real payroll, produces real ThermoLock-82 units in sim.js, and simulates hiccups & W-2", () => {
  let s = makePostPilotState();
  s.cash = 6000;
  s = sim.orderKits(s, 25).state;
  s = act2.depotPool(s, 42).state;

  // Hire full 4-station crew: Hector (Prep), Carlos (Assembly), Elena (Leak QC), Big Ray (Pack)
  s = act2.negotiateWorker(s, "hector_v", 25).state;
  s = act2.negotiateWorker(s, "carlos_m", 29).state;
  s = act2.negotiateWorker(s, "elena_s", 27).state;
  s = act2.negotiateWorker(s, "big_ray", 21).state;

  const proj = act2.getCrewProjection(s);
  assert.equal(proj.headcount, 4);
  assert.equal(proj.hasQcCover, true);
  assert.ok(proj.packingMultiplier >= 1.5, "Big Ray should boost packing multiplier");
  assert.ok(proj.projectedUnits >= 15, "4-station crew should project strong daily output");

  const cashBefore = s.cash;
  const kitsBefore = s.rawKits;
  const shift1 = act2.runCrewShift(s, { noGhosting: true, rngSeed: 77 });
  assert.equal(shift1.ok, true);
  assert.ok(shift1.report.unitsBuilt >= 10);
  assert.equal(shift1.report.wagesPaid, proj.dailyWages);
  s = shift1.state;

  assert.equal(s.cash, Number((cashBefore - shift1.report.wagesPaid - shift1.report.chargebackUsd).toFixed(2)));
  assert.equal(s.rawKits, kitsBefore - shift1.report.kitsConsumed);
  assert.equal(s.finishedUnits, shift1.report.unitsBuilt);
  assert.equal(s.totalBuilt, shift1.report.unitsBuilt);
  assert.ok(shift1.report.events.some((e) => e.type === "qc_pass"));

  // Test 7 AM flake ghosting (Toby K. no-show pays $0 wages)
  let sGhost = makePostPilotState();
  sGhost.cash = 4000;
  sGhost = sim.orderKits(sGhost, 12).state;
  sGhost = act2.depotPool(sGhost, 99).state;
  sGhost = act2.negotiateWorker(sGhost, "toby_k", 15).state;
  const cashBeforeGhost = sGhost.cash;
  const ghostShift = act2.runCrewShift(sGhost, { forceGhostId: "toby_k", rngSeed: 12 });
  assert.equal(ghostShift.ok, true);
  assert.equal(ghostShift.report.unitsBuilt, 0);
  assert.equal(ghostShift.report.wagesPaid, 0);
  assert.deepEqual(ghostShift.report.noShowNames, ["Toby K."]);
  assert.equal(ghostShift.state.cash, cashBeforeGhost);

  // Test unsupervised Toby K. over-torque hiccup
  const hiccupShift = act2.runCrewShift(sGhost, { noGhosting: true, forceHiccup: true, rngSeed: 55 });
  assert.equal(hiccupShift.ok, true);
  assert.ok(hiccupShift.report.scrapUnits >= 1);
  assert.ok(hiccupShift.report.events.some((e) => e.type === "over_torque"));

  // Test W-2 conversion once funded
  s.cash = 20000;
  const w2 = act2.convertToW2(s, "carlos_m");
  assert.equal(w2.ok, true);
  assert.equal(w2.worker.w2Converted, true);
  assert.equal(w2.worker.reliabilityPct, 99);
});

test("Live pitch metrics compute faithfully from sim.js state and scale with real shipped traction", () => {
  const coldState = sim.startAct1(sim.createInitialState());
  const coldMetrics = act2.buildPitchMetrics(coldState);
  assert.equal(coldMetrics.unitsShipped, 0);
  assert.ok(coldMetrics.readinessScore < 30, "Zero-traction garage should have low readiness");

  // Ship Meridian Auto 12-unit Pilot PO with clean quality
  let s = makePostPilotState();
  s.cash = 5000;
  s = sim.orderKits(s, 25).state;
  s = act2.depotPool(s, 7).state;
  s = act2.negotiateWorker(s, "carlos_m", 29).state;
  s = act2.negotiateWorker(s, "elena_s", 27).state;
  s = act2.runCrewShift(s, { noGhosting: true, rngSeed: 11 }).state;
  if (s.finishedUnits < 12) {
    s = sim.advanceTime(s, 1).state;
    s = act2.runCrewShift(s, { noGhosting: true, rngSeed: 19 }).state;
  }
  const shipRes = sim.shipFinishedBatch(s, 12);
  assert.equal(shipRes.ok, true);
  s = shipRes.state;

  const hotMetrics = act2.buildPitchMetrics(s);
  assert.equal(hotMetrics.unitsShipped, 12);
  assert.ok(hotMetrics.fpyPct >= 92);
  assert.ok(hotMetrics.grossMarginPct >= 35);
  assert.ok(hotMetrics.pendingArUsd >= 1740);
  assert.ok(hotMetrics.trailing30dRevenueUsd > 0);
  assert.ok(hotMetrics.annualizedRunRateUsd > hotMetrics.trailing30dRevenueUsd);
  assert.ok(hotMetrics.readinessScore > coldMetrics.readinessScore + 40);
  assert.ok(hotMetrics.preMoneyMidUsd > coldMetrics.preMoneyMidUsd);
  assert.equal(hotMetrics.projectedCncCogsUsd, 21);
});

test("Investor grilling catches bluffs on 0-traction VC pitch, rewards audited metrics, negotiates term sheet, dilutes cap table, and unlocks Act 3", () => {
  // 1. Pitching Motor City VC with 0 shipped units & bluffing fails DD and passes
  let cold = sim.startAct1(sim.createInitialState());
  let pitchCold = act2.startPitch(cold, "motor_city_vc");
  assert.equal(pitchCold.ok, true);
  assert.ok(pitchCold.session.conviction <= 20);
  cold = pitchCold.state;
  for (let r = 0; r < 4; r++) {
    const ans = act2.answerQuestion(cold, 2); // bluff options
    assert.equal(ans.ok, true);
    assert.equal(ans.lastEntry.verdictTag, "CAUGHT BLUFFING");
    cold = ans.state;
  }
  assert.equal(cold.act2.pitchSession.status, "passed");

  // 2. Build real shipped Pilot PO traction and pitch Great Lakes Hardware Angels
  let s = makePostPilotState();
  s.cash = 6000;
  s = sim.orderKits(s, 25).state;
  s = act2.depotPool(s, 15).state;
  s = act2.negotiateWorker(s, "carlos_m", 29).state;
  s = act2.negotiateWorker(s, "elena_s", 27).state;
  s = act2.negotiateWorker(s, "big_ray", 21).state;
  s = act2.runCrewShift(s, { noGhosting: true, rngSeed: 31 }).state;
  s = sim.shipFinishedBatch(s, 12).state;

  let pitchRes = act2.startPitch(s, "great_lakes_angels");
  assert.equal(pitchRes.ok, true);
  s = pitchRes.state;

  // Answer all 4 rounds using each question's audited metric proof option
  const glaInv = act2.INVESTORS.find((inv) => inv.id === "great_lakes_angels");
  for (let r = 0; r < 4; r++) {
    const proofIdx = glaInv.questions[r].options.findIndex((o) => o.kind === "metric_proof");
    const ans = act2.answerQuestion(s, proofIdx);
    assert.equal(ans.ok, true);
    assert.equal(ans.lastEntry.verdictTag, "AUDITED PROOF");
    s = ans.state;
  }
  assert.equal(s.act2.pitchSession.status, "term_sheet");
  assert.ok(s.act2.pitchSession.conviction >= 65);

  // Test greedy counter-offer walk-away risk on a cloned branch
  const greedyRes = act2.negotiateTermSheet(s, { checkSize: 150000, equityPct: 3.0 });
  assert.equal(greedyRes.outcome, "walked");
  assert.equal(greedyRes.state.act2.pitchSession.status, "walked");

  // Reasonable counter-offer accepted, then sign & wire!
  const currentEq = s.act2.pitchSession.termSheet.equityPct;
  const fairCounter = act2.negotiateTermSheet(s, { checkSize: 160000, equityPct: currentEq });
  assert.equal(fairCounter.ok, true);
  assert.equal(fairCounter.outcome, "accepted");
  s = fairCounter.state;

  const cashPreWire = s.cash;
  const closed = act2.closeRound(s);
  assert.equal(closed.ok, true);
  s = closed.state;
  assert.equal(s.cash, Number((cashPreWire + 160000).toFixed(2)));
  assert.equal(s.act2.capTable.founderPct, Number((100 - currentEq).toFixed(1)));
  assert.equal(s.act2.capTable.investorHolders.length, 1);
  assert.equal(s.act2.act3FactoryLeaseUnlocked, true);

  // 3. Close SBA 7(a) Bank Loan: 0% equity dilution + real debt in sim.js!
  const founderBeforeSba = s.act2.capTable.founderPct;
  s = act2.startPitch(s, "sba_bank").state;
  for (let r = 0; r < 4; r++) {
    s = act2.answerQuestion(s, 0).state;
  }
  assert.equal(s.act2.pitchSession.status, "term_sheet");
  const sbaClose = act2.closeRound(s);
  assert.equal(sbaClose.ok, true);
  s = sbaClose.state;
  assert.equal(s.act2.capTable.founderPct, founderBeforeSba, "SBA loan must have 0% equity dilution");
  assert.ok(s.loans.some((l) => l.name.includes("SBA 7(a)")));
  assert.equal(s.act2.capTable.totalDebtRaisedUsd, 85000);

  // 4. Close Meridian Auto OEM Tooling Advance: 0% equity + $15/u rebate tracking!
  s = act2.startPitch(s, "meridian_advance").state;
  for (let r = 0; r < 4; r++) {
    s = act2.answerQuestion(s, 0).state;
  }
  assert.equal(s.act2.pitchSession.status, "term_sheet");
  const merClose = act2.closeRound(s);
  assert.equal(merClose.ok, true);
  s = merClose.state;
  assert.equal(s.act2.capTable.founderPct, founderBeforeSba, "Meridian advance must have 0% equity dilution");
  assert.ok(s.act2.capTable.oemRebatePerUnit > 0);
  assert.ok(s.act2.capTable.oemRebateUnitsLeft > 0);

  // 5. Execute Act 3 Industrial Factory Lease unlock -> Stage 2!
  const leaseRes = act2.unlockAct3FactoryLease(s);
  assert.equal(leaseRes.ok, true);
  s = leaseRes.state;
  assert.equal(s.act2.act3FactoryLeaseSigned, true);
  assert.ok(s.stage >= 2);

  // 6. Save/load round-trip preserves Act 2 state inside sim.js serialization
  const raw = sim.serializeState(s);
  const loaded = sim.deserializeState(raw);
  assert.deepEqual(loaded, s);
});
