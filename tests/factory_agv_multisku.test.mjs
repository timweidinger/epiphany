import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");

const fsim = require("../factory_sim.js");
const sim = require("../sim.js");
sim.setActsUnlocked(5); // this file covers the later acts, which the live game keeps locked

const factorySimJs = fs.readFileSync(path.join(ROOT, "factory_sim.js"), "utf8");
const factory3dJs = fs.readFileSync(path.join(ROOT, "factory_3d.js"), "utf8");
const gameHtml = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");

test("AGV fleet scales from 2 (Starter Shop) to 6 (Stage 5 Mega-Line) and completes smooth aisle loops with pauses & cargo swaps", () => {
  assert.equal(fsim.getTargetAgvCount(2, false), 2);
  assert.equal(fsim.getTargetAgvCount(3, false), 3);
  assert.equal(fsim.getTargetAgvCount(4, false), 4);
  assert.equal(fsim.getTargetAgvCount(5, false), 6);
  assert.equal(fsim.getTargetAgvCount(2, true), 6);

  const starter = fsim.createStarterFactory(2);
  assert.equal(starter.agvs.length, 2);

  // Track states, cargo transitions, smooth yaw changes, and zero machine-tile collisions across 60 simulated seconds
  const seenStates = new Set();
  const seenCargo = new Set();
  let maxYawDeltaPerStep = 0;

  for (let step = 0; step < 1200; step++) {
    const prevYaws = starter.agvs.map((a) => a.yaw);
    fsim.stepFactory(starter, 0.05, null);

    for (let i = 0; i < starter.agvs.length; i++) {
      const a = starter.agvs[i];
      seenStates.add(a.state);
      seenCargo.add(a.cargo);

      let dy = a.yaw - prevYaws[i];
      while (dy > Math.PI) dy -= Math.PI * 2;
      while (dy < -Math.PI) dy += Math.PI * 2;
      if (Math.abs(dy) > maxYawDeltaPerStep) maxYawDeltaPerStep = Math.abs(dy);

      // Verify AGV never collides with any placed machine tile
      const tx = Math.floor(a.x);
      const tz = Math.floor(a.z);
      if (tx >= 0 && tz >= 0 && tx < starter.width && tz < starter.height) {
        assert.equal(
          fsim.getMachineAt(starter, tx, tz),
          null,
          `AGV ${a.id} collided with machine at (${tx}, ${tz})`
        );
      }
    }
  }

  assert.equal(seenStates.has("driving"), true, "AGVs must drive smoothly along aisles");
  assert.equal(seenStates.has("turning"), true, "AGVs must rotate smoothly at corners");
  assert.equal(
    seenStates.has("loading") || seenStates.has("unloading"),
    true,
    "AGVs must pause briefly at load/unload waypoints"
  );
  assert.equal(seenCargo.has("billet_crate"), true, "AGVs must haul inbound aluminum billet crates");
  assert.equal(seenCargo.has("shipping_pallet"), true, "AGVs must haul outbound Meridian Auto shipping pallets");
  assert.ok(maxYawDeltaPerStep <= 0.35, `Expected smooth corner yaw delta <= 0.35 rad/step, got ${maxYawDeltaPerStep.toFixed(3)}`);
  assert.ok(starter.agvs.some((a) => a.totalTrips >= 1), "AGVs must complete dock/feeder trips");

  // Stage 5 Mega-Line spawns 6 AGVs on collision-free aisles
  const mega = fsim.createMegaLineFactory();
  assert.equal(mega.agvs.length, 6);
  for (let s = 0; s < 120; s++) {
    fsim.stepFactory(mega, 0.05, null);
    for (const a of mega.agvs) {
      const tx = Math.floor(a.x);
      const tz = Math.floor(a.z);
      if (tx >= 0 && tz >= 0 && tx < mega.width && tz < mega.height) {
        assert.equal(fsim.getMachineAt(mega, tx, tz), null, `Mega AGV ${a.id} hit machine at (${tx}, ${tz})`);
      }
    }
  }
});

test("Plant-floor workers staff CNC, Manual/Cobot Assembly, and Leak Testers and step to QC/Supervisor console on Tier 3+ Robotics", () => {
  const starter = fsim.createStarterFactory(2);
  const workers = fsim.computeWorkerAssignments(starter);
  assert.ok(workers.length >= 6, `Expected >= 6 staffed stations on Starter Shop, got ${workers.length}`);

  // Verify every worker stands clear of machines and AGV aisles
  for (const w of workers) {
    const tx = Math.floor(w.x);
    const tz = Math.floor(w.z);
    if (tx >= 0 && tz >= 0 && tx < starter.width && tz < starter.height) {
      assert.equal(fsim.getMachineAt(starter, tx, tz), null, `Worker ${w.id} overlaps machine at (${tx}, ${tz})`);
    }
    for (const az of starter.agvAisleZs) {
      assert.ok(Math.abs(w.z - az) >= 0.55, `Worker ${w.id} too close to AGV aisle z=${az}`);
    }
  }

  // Line B assembly_cell starts at Tier 1 (Manual Bench -> bench_operator, no supervisor console)
  const manualCell = fsim.getMachineAt(starter, 10, 8);
  assert.equal(manualCell.type, "assembly_cell");
  assert.equal(manualCell.tier, 1);
  const wT1 = workers.find((w) => w.machineId === manualCell.id);
  assert.ok(wT1, "Manual Bench must have a staffed worker");
  assert.equal(wT1.role, "bench_operator");
  assert.equal(wT1.hasSupervisorConsole, false);

  // Upgrade Tier 1 -> Tier 2 (Cobot Assist -> cobot_operator)
  fsim.upgradeMachine(starter, manualCell.id, { free: true });
  const wT2 = fsim.computeWorkerAssignments(starter).find((w) => w.machineId === manualCell.id);
  assert.equal(wT2.role, "cobot_operator");
  assert.equal(wT2.hasSupervisorConsole, false);

  // Upgrade Tier 2 -> Tier 3 (6-Axis Robot -> operator steps cleanly to freestanding QC/Supervisor console!)
  fsim.upgradeMachine(starter, manualCell.id, { free: true });
  const wT3 = fsim.computeWorkerAssignments(starter).find((w) => w.machineId === manualCell.id);
  assert.equal(wT3.role, "qc_supervisor");
  assert.equal(wT3.hasSupervisorConsole, true);
  assert.ok(wT3.consolePos && typeof wT3.consolePos.x === "number", "Tier 3+ supervisor must include SCADA console coordinates");

  // Stage 5 Mega-Line caps visible workers cleanly for 60 FPS while staffing key stations
  const mega = fsim.createMegaLineFactory();
  const megaWorkers = fsim.computeWorkerAssignments(mega);
  assert.ok(megaWorkers.length >= 8 && megaWorkers.length <= 12, `Expected 8..12 Mega-Line workers, got ${megaWorkers.length}`);
});

test("Visual R&D Product Evolution switches Gen 1 ($118) -> Gen 2 ($175) -> Gen 3 ($285), syncs sim.js R&D, and round-trips serialization", () => {
  assert.equal(fsim.FACTORY_PRODUCT_GENS.length, 3);
  assert.equal(fsim.getProductGenSpec(1).aspUsd, 118);
  assert.equal(fsim.getProductGenSpec(2).aspUsd, 175);
  assert.equal(fsim.getProductGenSpec(3).aspUsd, 285);
  assert.match(fsim.getProductGenSpec(1).tag, /GEN 1: ThermoLock-82 \(\$118\)/);
  assert.match(fsim.getProductGenSpec(2).tag, /GEN 2: Dual-Stage Pro \(\$175\)/);
  assert.match(fsim.getProductGenSpec(3).tag, /GEN 3: EV Smart Manifold \(\$285\)/);

  const f = fsim.createStarterFactory(2);
  assert.equal(f.productGen, 1);
  assert.equal(f.unitPriceUsd, 118);

  // Sync automatically with sim.js unlocked R&D gen when not manually overridden
  const s = sim.createInitialState();
  s.activeGen = 2;
  fsim.syncProductGenFromSim(f, s);
  assert.equal(f.productGen, 2);
  assert.equal(f.unitPriceUsd, 175);

  // Manual preview override to Gen 3 EV Smart Manifold ($285)
  fsim.setProductGen(f, 3, { manual: true });
  assert.equal(f.productGen, 3);
  assert.equal(f.unitPriceUsd, 285);
  assert.equal(f.unitMarginUsd, 188);

  const tel = fsim.getTelemetry(f);
  assert.equal(tel.productGen, 3);
  assert.equal(tel.productSpec.aspUsd, 285);
  assert.equal(tel.activeAgvs, 2);
  assert.ok(tel.plantStaffCount >= 6);

  // Serialization preserves active Product Gen
  const restored = fsim.deserializeFactory(fsim.serializeFactory(f));
  assert.equal(restored.productGen, 3);
  assert.equal(restored.unitPriceUsd, 285);
});

test("Factory 3D integration, zero-leak GLB sharing, Andon telemetry, and standing hard rules hold", () => {
  // game.html passes getCrewGlb and notifies factoryFloor.onCrewGlbReady()
  assert.ok(gameHtml.includes("getCrewGlb: function () { return glbCrewLoaded ? glbCrewTemplate : null; }"), "game.html must pass getCrewGlb to factoryFloor");
  assert.ok(gameHtml.includes("factoryFloor.onCrewGlbReady()"), "game.html must notify factoryFloor when crew_workers.glb loads");

  // factory_3d.js builds all 3 visual Product Gen geometries, AGV fleet, worker fleet, and updates Andon display
  assert.ok(factory3dJs.includes("partStage3Gen1"), "Gen 1 stage-3 geometry missing");
  assert.ok(factory3dJs.includes("partStage3Gen2"), "Gen 2 stage-3 geometry missing");
  assert.ok(factory3dJs.includes("partStage3Gen3"), "Gen 3 stage-3 geometry missing");
  assert.ok(factory3dJs.includes("partStage3LedPool"), "Gen 3 glowing cyan sensor LED instanced pool missing");
  assert.ok(factory3dJs.includes("partStage3LedPool.dispose()"), "partStage3LedPool must be disposed on unmount");
  assert.ok(factory3dJs.includes("rebuildAgvVisuals"), "AGV builder missing in factory_3d.js");
  assert.ok(factory3dJs.includes("rebuildWorkerVisuals"), "Worker builder missing in factory_3d.js");
  assert.ok(factory3dJs.includes("ACTIVE AGVS"), "Andon display must show Active AGVs");
  assert.ok(factory3dJs.includes("PLANT STAFF"), "Andon display must show Plant Staff");
  assert.ok(factory3dJs.includes("UNITS/HR"), "Andon display must show UNITS/HR");
  assert.ok(factory3dJs.includes("OEE %"), "Andon display must show OEE %");
  assert.ok(factory3dJs.includes("LIVE PARTS"), "Andon display must show LIVE PARTS");

  // Standing hard rules: ZERO em dashes, ZERO border-left stripes across all touched files
  const files = [
    ["factory_sim.js", factorySimJs],
    ["factory_3d.js", factory3dJs],
    ["game.html", gameHtml],
    ["tests/factory_agv_multisku.test.mjs", fs.readFileSync(path.join(ROOT, "tests/factory_agv_multisku.test.mjs"), "utf8")]
  ];
  for (const [name, src] of files) {
    assert.equal(src.includes("\u2014"), false, `${name} must contain ZERO em dashes`);
    assert.equal(/border-left\s*:/i.test(src), false, `${name} must contain ZERO border-left stripes`);
  }
});
