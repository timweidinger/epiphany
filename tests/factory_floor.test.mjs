import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const fsim = require("../factory_sim.js");
const sim = require("../sim.js");
sim.setActsUnlocked(5); // this file covers the later acts, which the live game keeps locked

test("Facility grid dimensions scale from Stage 2 (18x12) to Stage 5 (40x24) and preserve machines on expand", () => {
  const f = fsim.createEmptyFactory(2);
  assert.equal(f.width, 18);
  assert.equal(f.height, 12);
  assert.equal(f.facilityName, "Light Machine Shop");

  const p1 = fsim.placeMachine(f, "cnc_mill", 4, 4, 1, { free: true });
  assert.equal(p1.ok, true);

  const exp3 = fsim.expandFactoryGrid(f, 3);
  assert.equal(exp3.ok, true);
  assert.equal(exp3.expanded, true);
  assert.equal(f.width, 24);
  assert.equal(f.height, 16);
  assert.equal(fsim.getMachineAt(f, 4, 4).id, p1.machine.id);

  fsim.expandFactoryGrid(f, 4);
  assert.equal(f.width, 32);
  assert.equal(f.height, 20);

  fsim.expandFactoryGrid(f, 5);
  assert.equal(f.width, 40);
  assert.equal(f.height, 24);
  assert.equal(fsim.getMachineAt(f, 4, 4).type, "cnc_mill");
});

test("Grid placement, collision, rotation, cash enforcement, and 75% demolition refund", () => {
  const f = fsim.createEmptyFactory(2);
  let cash = 10000;

  // Out of bounds rejected
  assert.equal(fsim.placeMachine(f, "conveyor", -1, 0, 1, { cash }).ok, false);
  assert.equal(fsim.placeMachine(f, "conveyor", 18, 0, 1, { cash }).ok, false);

  // Place CNC Mill ($8,500)
  const r1 = fsim.placeMachine(f, "cnc_mill", 5, 5, 1, { cash });
  assert.equal(r1.ok, true);
  assert.equal(r1.cost, 8500);
  assert.equal(r1.cashDelta, -8500);
  cash += r1.cashDelta;
  assert.equal(cash, 1500);

  // Collision on same tile rejected
  const dup = fsim.placeMachine(f, "conveyor", 5, 5, 1, { cash });
  assert.equal(dup.ok, false);

  // Insufficient cash rejected
  const broke = fsim.placeMachine(f, "assembly_cell", 6, 5, 1, { cash });
  assert.equal(broke.ok, false);

  // Rotate machine N/E/S/W
  const rot = fsim.rotateMachine(f, r1.machine.id);
  assert.equal(rot.ok, true);
  assert.equal(rot.machine.dir, 2); // E -> S

  // Demolish gives 75% refund of $8,500 = $6,375
  const dem = fsim.demolishMachine(f, 5, 5);
  assert.equal(dem.ok, true);
  assert.equal(dem.refund, 6375);
  assert.equal(fsim.getMachineAt(f, 5, 5), null);
});

test("End-to-end conveyor routing (with corners) transforms billet -> machined -> anodized -> assembled -> shipped", () => {
  const f = fsim.createEmptyFactory(2);
  const put = (type, x, z, dir, tier) => {
    const r = fsim.placeMachine(f, type, x, z, dir, { free: true, tier: tier || 2 });
    assert.equal(r.ok, true, `failed placing ${type} at ${x},${z}`);
    return r.machine;
  };

  // L-shaped routed line turning South then East!
  put("billet_feeder", 1, 2, 1, 2);
  put("conveyor", 2, 2, 1, 2);
  put("cnc_mill", 3, 2, 1, 2);
  put("conveyor", 4, 2, 2, 2); // Corner turning South!
  put("conveyor", 4, 3, 2, 2);
  put("conveyor", 4, 4, 1, 2); // Corner turning East!
  put("wash_anodize", 5, 4, 1, 2);
  put("conveyor", 6, 4, 1, 2);
  put("assembly_cell", 7, 4, 1, 3);
  put("conveyor", 8, 4, 1, 2);
  put("leak_tester", 9, 4, 1, 2);
  put("conveyor", 10, 4, 1, 2);
  const pal = put("palletizer", 11, 4, 1, 2);

  // Track seen part stages along the line
  const seenStages = new Set();
  let totalShippedDelta = 0;
  let totalRevenueDelta = 0;

  for (let i = 0; i < 400; i++) {
    const res = fsim.stepFactory(f, 0.05, null);
    totalShippedDelta += res.shippedDelta;
    totalRevenueDelta += res.revenueDelta;
    for (let p = 0; p < f.parts.highWater; p++) {
      if (f.parts.active[p]) seenStages.add(f.parts.stage[p]);
    }
  }

  assert.equal(seenStages.has(0), true, "expected raw billet stage 0");
  assert.equal(seenStages.has(1), true, "expected CNC machined stage 1");
  assert.equal(seenStages.has(2), true, "expected wash/anodized stage 2");
  assert.equal(seenStages.has(3), true, "expected assembled ThermoLock-82 stage 3");
  assert.ok(pal.processedCount >= 5, `expected palletizer shipments, got ${pal.processedCount}`);
  assert.equal(totalShippedDelta, f.totalShipped);
  assert.ok(totalRevenueDelta > 0);
});

test("5-Tier Robotics Upgrade Ladder on Assembly Cell & Conveyor/CNC upgrades", () => {
  const f = fsim.createEmptyFactory(2);
  const asm = fsim.placeMachine(f, "assembly_cell", 5, 5, 1, { free: true }).machine;
  assert.equal(asm.tier, 1);

  const expectedUph = [6, 18, 48, 120, 280];
  const expectedFpy = [0.94, 0.972, 0.991, 0.996, 0.999];
  const expectedCosts = [6500, 18500, 48000, 125000];

  for (let t = 1; t <= 5; t++) {
    const spec = fsim.getMachineSpec("assembly_cell", t);
    assert.equal(spec.unitsPerHr, expectedUph[t - 1]);
    assert.equal(spec.fpy, expectedFpy[t - 1]);
  }

  // Insufficient cash blocks upgrade
  const denied = fsim.upgradeMachine(f, asm.id, { cash: 1000 });
  assert.equal(denied.ok, false);

  let cash = 250000;
  for (let i = 0; i < 4; i++) {
    const up = fsim.upgradeMachine(f, asm.id, { cash });
    assert.equal(up.ok, true);
    assert.equal(up.cost, expectedCosts[i]);
    cash += up.cashDelta;
    assert.equal(asm.tier, i + 2);
  }
  assert.equal(asm.tier, 5);

  // Max tier upgrade rejected
  const pastMax = fsim.upgradeMachine(f, asm.id, { cash: 999999 });
  assert.equal(pastMax.ok, false);

  // Conveyor 60 ppm -> 240 ppm upgrade
  const conv = fsim.placeMachine(f, "conveyor", 6, 5, 1, { free: true }).machine;
  assert.equal(fsim.getMachineSpec("conveyor", conv.tier).ppm, 60);
  fsim.upgradeMachine(f, conv.id, { free: true });
  fsim.upgradeMachine(f, conv.id, { free: true });
  assert.equal(fsim.getMachineSpec("conveyor", conv.tier).ppm, 240);
});

test("OEE telemetry and stack-light bottleneck detection (starved vs running vs blocked)", () => {
  const f = fsim.createEmptyFactory(2);
  // Starved CNC Mill (nothing feeding it)
  const starvedMill = fsim.placeMachine(f, "cnc_mill", 2, 2, 1, { free: true }).machine;

  // Blocked Billet Feeder feeding dead-end 1-tile conveyor
  const blockedFeeder = fsim.placeMachine(f, "billet_feeder", 2, 6, 1, { free: true, tier: 3 }).machine;
  const deadEndConv = fsim.placeMachine(f, "conveyor", 3, 6, 1, { free: true, tier: 1 }).machine;

  for (let i = 0; i < 140; i++) {
    fsim.stepFactory(f, 0.05, null);
  }

  assert.equal(starvedMill.status, "starved");
  assert.equal(deadEndConv.status, "blocked");
  assert.equal(blockedFeeder.status, "blocked");

  const tel = fsim.getTelemetry(f);
  assert.ok(tel.starvedCount >= 1);
  assert.ok(tel.blockedCount >= 2);
});

test("Staff hires from sim.js boost factory machining/robotics speed and reduce scrap", () => {
  const baseSim = sim.createInitialState();
  const baseBonus = fsim.computeStaffBonuses(baseSim);
  assert.equal(baseBonus.machiningSpeed, 1);
  assert.equal(baseBonus.scrapMultiplier, 1);

  baseSim.hiredStaff.cnc_machinist = 2;
  baseSim.hiredStaff.qc_inspector = 1;
  baseSim.hiredStaff.plc_tech = 2;
  baseSim.hiredStaff.mfg_engineer = 1;
  const boosted = fsim.computeStaffBonuses(baseSim);
  assert.ok(boosted.machiningSpeed > 1.3);
  assert.ok(boosted.robotSpeed > 1.35);
  assert.ok(boosted.scrapMultiplier < 0.7);
});

test("Starter Factory launches pre-warmed with live flow and round-trips serialization cleanly", () => {
  const starter = fsim.createStarterFactory(2);
  const tel = fsim.getTelemetry(starter);
  assert.ok(tel.activeParts >= 15, `expected live parts on starter floor, got ${tel.activeParts}`);
  assert.ok(tel.totalShipped >= 5, `expected pre-warmed shipments, got ${tel.totalShipped}`);

  const raw = fsim.serializeFactory(starter);
  const loaded = fsim.deserializeFactory(raw);
  assert.equal(loaded.stage, starter.stage);
  assert.equal(loaded.machineIds.length, starter.machineIds.length);
  assert.equal(loaded.totalShipped, starter.totalShipped);
});

test("High-Volume Mega-Line stress test sustains 2,500+ live moving parts with deterministic tick budget", () => {
  const mega = fsim.createMegaLineFactory();
  // 5-tick V8 JIT warmup before measuring
  for (let w = 0; w < 5; w++) fsim.stepFactory(mega, 0.016, null);
  let sumMs = 0;
  const tickSamples = [];
  const ticks = 240; // 4 full seconds at 60Hz

  for (let i = 0; i < ticks; i++) {
    const r = fsim.stepFactory(mega, 0.016, null);
    sumMs += r.tickMs;
    tickSamples.push(r.tickMs);
  }
  tickSamples.sort((a, b) => a - b);

  const tel = fsim.getTelemetry(mega);
  const avgMs = sumMs / ticks;
  const p95Ms = tickSamples[Math.floor(ticks * 0.95)];
  const maxAvgMs = process.env.CI ? 8.0 : 6.0;
  const maxP95Ms = process.env.CI ? 15.0 : 12.0;
  assert.ok(tel.activeParts >= 2500, `expected >= 2500 active parts, got ${tel.activeParts}`);
  assert.ok(tel.stageCounts[0] > 300 && tel.stageCounts[1] > 300 && tel.stageCounts[2] > 300 && tel.stageCounts[3] > 300, "all 4 part stages must stream simultaneously");
  assert.ok(avgMs < maxAvgMs, `expected avg sim tick < ${maxAvgMs}ms, got ${avgMs.toFixed(3)}ms`);
  assert.ok(p95Ms < maxP95Ms, `expected p95 sim tick < ${maxP95Ms}ms, got ${p95Ms.toFixed(3)}ms`);
});
