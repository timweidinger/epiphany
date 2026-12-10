import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");

const sim = require("../sim.js");
sim.setActsUnlocked(5); // this file covers the later acts, which the live game keeps locked
const fsim = require("../factory_sim.js");
const org = require("../org_hiring.js");
const save = require("../save_state.js");

test("Live rolling utilization, bottleneck/starved/optimal/worn detection, and getFactoryHeatmapStats telemetry", () => {
  const starter = fsim.createStarterFactory(2);
  const stats = fsim.getFactoryHeatmapStats(starter);

  assert.ok(typeof stats.avgUtilization === "number" && stats.avgUtilization > 0 && stats.avgUtilization <= 100);
  assert.ok(typeof stats.avgHealth === "number" && stats.avgHealth === 100);
  assert.ok(Array.isArray(stats.machines) && stats.machines.length >= 10);
  assert.equal(stats.machines.every((m) => m.type !== "conveyor"), true, "Heatmap machines list excludes conveyors");

  // Starter Line B T1 Manual Assembly Cell (x=10, z=8, cycle 2.2s) is a genuine bottleneck
  const lineBAsm = stats.machines.find((m) => m.x === 10 && m.z === 8);
  assert.ok(lineBAsm, "Line B Assembly Cell must appear in heatmap stats");
  assert.equal(lineBAsm.flowState, "bottleneck");
  assert.ok(lineBAsm.utilization >= 85, `Expected bottleneck utilization >= 85%, got ${lineBAsm.utilization}%`);
  assert.ok(stats.bottleneckCount >= 1);
  assert.ok(stats.topBottleneck && typeof stats.topBottleneck.advice === "string");

  // Isolated CNC mill with no feeder converges to starved (< 35% utilization)
  const f = fsim.createEmptyFactory(2);
  const starvedCnc = fsim.placeMachine(f, "cnc_mill", 3, 3, 1, { free: true }).machine;
  for (let i = 0; i < 160; i++) fsim.stepFactory(f, 0.05, null);
  const fStats = fsim.getFactoryHeatmapStats(f);
  assert.equal(starvedCnc.flowState, "starved");
  assert.ok(starvedCnc.utilization < 25, `Expected starved utilization < 25%, got ${starvedCnc.utilization}%`);
  assert.equal(fStats.starvedCount, 1);
  assert.equal(fStats.wornCount, 0);

  // Marking a machine below 25% health switches flowState to "worn" and surfaces in wornCount
  starvedCnc.health = 18;
  const wornStats = fsim.getFactoryHeatmapStats(f);
  assert.equal(starvedCnc.flowState, "worn");
  assert.equal(wornStats.wornCount, 1);
  assert.ok(wornStats.topBottleneck && wornStats.topBottleneck.flowState === "worn");
});

test("Spindle wear scales with cycle rate, Plant Manager + Lead CNC Engineer slow wear up to -45%, <25% HP throttles -35%, and service APIs restore 100%", () => {
  // Compare wear on two identical running CNC lines: no execs vs Veteran Plant Manager + Lead CNC Engineer
  function buildCncLine() {
    const f = fsim.createEmptyFactory(2);
    fsim.placeMachine(f, "billet_feeder", 1, 4, 1, { free: true, tier: 2 });
    fsim.placeMachine(f, "conveyor", 2, 4, 1, { free: true, tier: 2 });
    const cnc = fsim.placeMachine(f, "cnc_mill", 3, 4, 1, { free: true, tier: 2 }).machine;
    fsim.placeMachine(f, "conveyor", 4, 4, 1, { free: true, tier: 2 });
    fsim.placeMachine(f, "palletizer", 5, 4, 1, { free: true, tier: 2 });
    // Pre-fill CNC input queue so both mills run 100% of ticks immediately
    for (let q = 0; q < 5; q++) cnc.inputQueue.push({ stage: 0, qa: 0 });
    return { f, cnc };
  }

  const sBase = sim.createInitialState();
  const sOrg = sim.createInitialState();
  sOrg.cash = 100000;
  const orgState = org.ensureOrgState(sOrg);
  assert.equal(org.hireCandidate(orgState, "plant_manager", "pm_kenji_takahashi", sOrg).ok, true);
  assert.equal(org.hireCandidate(orgState, "cnc_tooling_lead", "cnc_henrik_lindholm", sOrg).ok, true);

  const mods = org.getOrgModifiers(orgState);
  assert.equal(mods.wearReductionPct, 45, "Veteran Plant Manager + Lead CNC Engineer must yield exact -45% wear reduction");
  assert.equal(mods.wearRateMult, 0.55);

  const bOrg = fsim.computeStaffBonuses(sOrg);
  assert.equal(bOrg.wearReductionPct, 45);
  assert.equal(bOrg.wearRateMult, 0.55);

  // Measure wear per processed cycle (normalized for CNC speed boost)
  const runBase = buildCncLine();
  const runOrg = buildCncLine();
  for (let i = 0; i < 200; i++) {
    fsim.stepFactory(runBase.f, 0.05, sBase);
    fsim.stepFactory(runOrg.f, 0.05, sOrg);
  }
  const wearBase = 100 - runBase.cnc.health;
  const wearOrg = 100 - runOrg.cnc.health;
  assert.ok(wearBase > 4, `Active CNC mill should wear noticeably, wore ${wearBase.toFixed(2)} HP`);
  const wearPerUnitBase = wearBase / Math.max(1, runBase.cnc.processedCount);
  const wearPerUnitOrg = wearOrg / Math.max(1, runOrg.cnc.processedCount);
  assert.ok(
    wearPerUnitOrg <= wearPerUnitBase * 0.60,
    `Org PM hires must cut per-cycle wear by ~45% (base=${wearPerUnitBase.toFixed(4)}, org=${wearPerUnitOrg.toFixed(4)})`
  );

  // Verify exact -35% throughput throttle when health < 25
  const healthyLine = buildCncLine();
  const wornLine = buildCncLine();
  healthyLine.cnc.health = 95;
  wornLine.cnc.health = 18;
  for (let i = 0; i < 400; i++) {
    // Keep health above 25 on healthyLine and below 25 on wornLine
    if (healthyLine.cnc.health < 50) healthyLine.cnc.health = 95;
    if (wornLine.cnc.health > 20) wornLine.cnc.health = 18;
    fsim.stepFactory(healthyLine.f, 0.05, null);
    fsim.stepFactory(wornLine.f, 0.05, null);
  }
  const ratio = wornLine.cnc.processedCount / Math.max(1, healthyLine.cnc.processedCount);
  assert.ok(
    ratio >= 0.58 && ratio <= 0.72,
    `Worn machine (<25% HP) must throttle throughput by ~-35% (ratio=${ratio.toFixed(3)})`
  );

  // Verify serviceMachine restores 100% health, deducts small consumable cost, and guards cash
  const appSim = sim.createInitialState();
  appSim.cash = 10;
  const brokeSvc = fsim.serviceMachine(wornLine.f, wornLine.cnc.id, appSim);
  assert.equal(brokeSvc.ok, false, "Insufficient cash must block serviceMachine");

  appSim.cash = 5000;
  const costBefore = fsim.getMachineServiceCost(wornLine.cnc);
  assert.ok(costBefore >= 45 && costBefore <= 600, `Consumable insert cost should be modest ($${costBefore})`);
  const svcRes = fsim.serviceMachine(wornLine.f, wornLine.cnc.id, appSim);
  assert.equal(svcRes.ok, true);
  assert.equal(wornLine.cnc.health, 100);
  assert.notEqual(wornLine.cnc.flowState, "worn");
  assert.equal(svcRes.cost, costBefore);
  assert.equal(appSim.cash, Number((5000 - costBefore).toFixed(2)));

  // Already healthy machine rejects redundant service
  const dupSvc = fsim.serviceMachine(wornLine.f, wornLine.cnc.id, appSim);
  assert.equal(dupSvc.ok, false);

  // Verify serviceAllWornMachines sweeps all machines below 60% health and skips >= 60%
  const sweepFactory = fsim.createStarterFactory(2);
  const nonConvs = sweepFactory.machineIds.map((id) => sweepFactory.machines[id]).filter((m) => m.type !== "conveyor");
  nonConvs[0].health = 15;
  nonConvs[1].health = 42;
  nonConvs[2].health = 58;
  nonConvs[3].health = 75;
  const preStats = fsim.getFactoryHeatmapStats(sweepFactory);
  assert.equal(preStats.needsPmCount, 3);
  assert.equal(preStats.wornCount, 1);

  const sweepSim = sim.createInitialState();
  sweepSim.cash = 10000;
  const sweepRes = fsim.serviceAllWornMachines(sweepFactory, sweepSim);
  assert.equal(sweepRes.ok, true);
  assert.equal(sweepRes.servicedCount, 3);
  assert.equal(nonConvs[0].health, 100);
  assert.equal(nonConvs[1].health, 100);
  assert.equal(nonConvs[2].health, 100);
  assert.equal(nonConvs[3].health, 75, "Machines >= 60% health should not be unnecessarily serviced");
  assert.equal(sweepSim.cash, Number((10000 - sweepRes.totalCost).toFixed(2)));
});

test("All 3 CAD Blueprint Stamps enforce clearance, collision rejection, CapEx deduction, Robotics -15% discount, and live production", () => {
  assert.equal(fsim.BLUEPRINT_STAMPS.length, 3);
  assert.deepEqual(
    fsim.BLUEPRINT_STAMPS.map((s) => s.id),
    ["cnc_twin_mill_pod", "qa_palletizer_tail", "complete_parallel_line"]
  );

  // Verify exact Robotics Lead -15% CapEx discount across all 3 stamps
  const sNoRob = sim.createInitialState();
  sNoRob.cash = 200000;
  const sWithRob = sim.createInitialState();
  sWithRob.cash = 200000;
  const orgRob = org.ensureOrgState(sWithRob);
  assert.equal(org.hireCandidate(orgRob, "robotics_controls_lead", "rob_samir_patel", sWithRob).ok, true);

  for (const st of fsim.BLUEPRINT_STAMPS) {
    const cBase = fsim.getBlueprintStampCost(st.id, sNoRob);
    const cDisc = fsim.getBlueprintStampCost(st.id, sWithRob);
    assert.equal(cBase.discountPct, 0);
    assert.equal(cDisc.discountPct, 15);
    assert.equal(cDisc.effectiveCost, Math.round(cBase.baseCost * 0.85));
  }

  // Test placement, collision rejection, and out-of-bounds rejection on Stage 2 Starter Factory (18x12)
  const f = fsim.createStarterFactory(2);
  const initialCount = f.machineIds.length;

  // Out-of-bounds stamp rejected atomically (0 machines added)
  const oob = fsim.placeBlueprintStamp(f, "complete_parallel_line", 10, 1, 1, { cash: sNoRob.cash, simState: sNoRob });
  assert.equal(oob.ok, false);
  assert.equal(f.machineIds.length, initialCount);

  // Overlapping existing Line A (z=4) rejected atomically
  const collide = fsim.placeBlueprintStamp(f, "cnc_twin_mill_pod", 1, 3, 1, { cash: sNoRob.cash, simState: sNoRob });
  assert.equal(collide.ok, false);
  assert.ok(collide.blockedCount >= 1);
  assert.equal(f.machineIds.length, initialCount);

  // Insufficient cash rejected cleanly
  const broke = fsim.placeBlueprintStamp(f, "cnc_twin_mill_pod", 1, 0, 1, { cash: 500, simState: sNoRob });
  assert.equal(broke.ok, false);
  assert.equal(f.machineIds.length, initialCount);

  // Place CNC Twin-Mill Pod at (1, 0) with Robotics -15% discount
  const podCost = fsim.getBlueprintStampCost("cnc_twin_mill_pod", sWithRob);
  const rPod = fsim.placeBlueprintStamp(f, "cnc_twin_mill_pod", 1, 0, 1, {
    cash: sWithRob.cash,
    simState: sWithRob,
    deductSimCash: true
  });
  assert.equal(rPod.ok, true);
  assert.equal(rPod.placedCount, 10);
  assert.equal(rPod.cost, podCost.effectiveCost);
  assert.equal(rPod.discountPct, 15);

  // Snap QA & Palletizer Tail directly onto end of CNC Twin-Mill Pod row 0 at (6, 0)
  const rTail = fsim.placeBlueprintStamp(f, "qa_palletizer_tail", 6, 0, 1, {
    cash: sWithRob.cash,
    simState: sWithRob,
    deductSimCash: true
  });
  assert.equal(rTail.ok, true);
  assert.equal(rTail.placedCount, 7);

  // Place Complete Parallel Line on open South row (1, 10)
  const cashBeforeFull = sWithRob.cash;
  const fullCost = fsim.getBlueprintStampCost("complete_parallel_line", sWithRob);
  const rFull = fsim.placeBlueprintStamp(f, "complete_parallel_line", 1, 10, 1, {
    cash: sWithRob.cash,
    simState: sWithRob,
    deductSimCash: true
  });
  assert.equal(rFull.ok, true);
  assert.equal(rFull.placedCount, 13);
  assert.equal(sWithRob.cash, Number((cashBeforeFull - fullCost.effectiveCost).toFixed(2)));

  // Verify 90-degree stamp rotation transforms footprint cleanly
  const fresh = fsim.createEmptyFactory(2);
  const rotCheck = fsim.canPlaceBlueprintStamp(fresh, "qa_palletizer_tail", 10, 2, 2, sNoRob); // South (vertical)
  assert.equal(rotCheck.ok, true);
  assert.equal(rotCheck.tiles[0].x, 10);
  assert.equal(rotCheck.tiles[0].z, 2);
  assert.equal(rotCheck.tiles[6].x, 10);
  assert.equal(rotCheck.tiles[6].z, 8);
  assert.equal(rotCheck.tiles[0].dir, 2);

  // Step stamped standalone Complete Parallel Line on a fresh factory -> ships real finished ThermoLock-82 units!
  const stamped = fsim.placeBlueprintStamp(fresh, "complete_parallel_line", 1, 5, 1, { free: true });
  assert.equal(stamped.ok, true);
  for (let i = 0; i < 600; i++) fsim.stepFactory(fresh, 0.05, null);
  assert.ok(fresh.totalShipped >= 6, `Stamped Complete Parallel Line must ship real units, got ${fresh.totalShipped}`);
});

test("save_state.js and factory_sim.js persist machine health losslessly and default missing legacy health to 100", () => {
  const s = sim.startAct1(sim.createInitialState());
  s.stage = 2;
  s.cash = 120000;
  const f = fsim.createStarterFactory(2);

  const cnc = fsim.getMachineAt(f, 4, 4);
  const asm = fsim.getMachineAt(f, 10, 8);
  assert.ok(cnc && asm);
  cnc.health = 21.5;
  asm.health = 63.25;

  const rawCampaign = save.serializeCampaign({
    simState: s,
    factoryState: f,
    activeScene: "factory"
  });
  const parsed = JSON.parse(rawCampaign);
  assert.equal(parsed.summary.wornMachineCount, 1);

  const restored = save.deserializeCampaign(rawCampaign);
  assert.equal(restored.ok, true);
  const rCnc = fsim.getMachineAt(restored.data.factoryState, 4, 4);
  const rAsm = fsim.getMachineAt(restored.data.factoryState, 10, 8);
  assert.equal(rCnc.health, 21.5);
  assert.equal(rCnc.flowState, "worn");
  assert.equal(rAsm.health, 63.25);

  // Legacy factory save without health property defaults gracefully to 100%
  const legacyRaw = JSON.parse(fsim.serializeFactory(f));
  for (const m of legacyRaw.machines) delete m.health;
  const legacyLoaded = fsim.deserializeFactory(JSON.stringify(legacyRaw));
  assert.ok(legacyLoaded);
  const legCnc = fsim.getMachineAt(legacyLoaded, 4, 4);
  assert.equal(legCnc.health, 100);
});

test("Strict static hygiene, zero-leak disposal wiring, and UI/SFX integration hold across all modified files", () => {
  const files = [
    "factory_sim.js",
    "factory_3d.js",
    "org_hiring.js",
    "save_state.js",
    "game.html",
    "tests/blueprint_heatmap_maint.test.mjs"
  ];
  const borderLeftRe = new RegExp("border-" + "left\\s*:", "i");
  const britParts = [
    "col" + "our",
    "cen" + "tre",
    "gr" + "ey",
    "def" + "ence",
    "behav" + "iour",
    "fav" + "our",
    "arm" + "our",
    "travel" + "led",
    "cancel" + "led",
    "organ" + "ise",
    "organ" + "ising",
    "organ" + "isation",
    "real" + "ise",
    "anal" + "yse",
    "lic" + "ence",
    "neigh" + "bour",
    "hon" + "our"
  ];
  const britRe = new RegExp("\\b(" + britParts.join("|") + ")\\b", "i");

  for (const rel of files) {
    const src = fs.readFileSync(path.join(ROOT, rel), "utf8");
    assert.equal(src.includes("\u2014"), false, `${rel} must contain ZERO em dashes`);
    assert.equal(borderLeftRe.test(src), false, `${rel} must contain ZERO border-left stripes`);
    assert.equal(britRe.test(src), false, `${rel} must use American English only`);
  }

  const f3d = fs.readFileSync(path.join(ROOT, "factory_3d.js"), "utf8");
  const gameHtml = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
  assert.equal(f3d.includes("playVoice"), false, "factory_3d.js must NEVER trigger menu narration");
  assert.ok(f3d.includes('id="fBtnHeatmap"'), "Factory HUD must expose Heatmap [H] button");
  assert.ok(f3d.includes('id="fBpHeatmapBtn"'), "CAD Blueprint toolbar must expose Heatmap [H] button");
  assert.ok(f3d.includes('id="fBtnPmSweep"'), "Factory HUD must expose Plant PM Sweep button");
  assert.ok(f3d.includes('id="fBtnServiceMachine"'), "3D Machine Inspector must expose Service Carbide Inserts button");
  assert.ok(f3d.includes('id="fBottleneckBanner"'), "Heatmap must render top bottleneck diagnostic banner");
  assert.ok(f3d.includes("heatmapTileInst.dispose()"), "unmount() must dispose heatmapTileInst");
  assert.ok(f3d.includes("heatmapRingInst.dispose()"), "unmount() must dispose heatmapRingInst");
  assert.ok(f3d.includes("stampGhostInst.dispose()"), "unmount() must dispose stampGhostInst");
  assert.ok(gameHtml.includes('"sfx_wrench_service"'), "AudioMgr must synthesize leak-free wrench service SFX");
  assert.ok(gameHtml.includes('"sfx_stamp_place"'), "AudioMgr must synthesize leak-free stamp placement SFX");
});
