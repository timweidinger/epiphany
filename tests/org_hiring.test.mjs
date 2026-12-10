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
const org = require("../org_hiring.js");
const fsim = require("../factory_sim.js");
const oem = require("../oem_supply.js");

const orgSrc = fs.readFileSync(path.join(ROOT, "org_hiring.js"), "utf8");
const factorySimSrc = fs.readFileSync(path.join(ROOT, "factory_sim.js"), "utf8");
const oemSupplySrc = fs.readFileSync(path.join(ROOT, "oem_supply.js"), "utf8");
const oemUiSrc = fs.readFileSync(path.join(ROOT, "oem_ui.js"), "utf8");
const factory3dSrc = fs.readFileSync(path.join(ROOT, "factory_3d.js"), "utf8");
const gameHtmlSrc = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
const buildShSrc = fs.readFileSync(path.join(ROOT, "build.sh"), "utf8");

test("6 core Tier-1 executive roles each expose 3 realistic candidates with exact operational bonus bounds", () => {
  assert.equal(org.ORG_ROLES.length, 6);
  assert.deepEqual(
    org.ORG_ROLES.map((r) => r.id),
    [
      "plant_manager",
      "cnc_tooling_lead",
      "quality_ppap_director",
      "vp_supply_chain",
      "robotics_controls_lead",
      "vp_oem_sales"
    ]
  );

  for (const role of org.ORG_ROLES) {
    assert.equal(role.candidates.length, 3, `${role.id} must have 3 candidates`);
    assert.ok(role.candidates[0].salaryMonthlyUsd < role.candidates[1].salaryMonthlyUsd);
    assert.ok(role.candidates[1].salaryMonthlyUsd < role.candidates[2].salaryMonthlyUsd);
    assert.ok(role.candidates[0].signingFeeUsd < role.candidates[2].signingFeeUsd);
  }

  const pm = org.getRoleById("plant_manager").candidates;
  assert.equal(pm[0].bonuses.oeeBoostPct, 4);
  assert.equal(pm[2].bonuses.oeeBoostPct, 9);
  assert.ok(pm[2].bonuses.downtimeReductionPct > pm[0].bonuses.downtimeReductionPct);

  const cnc = org.getRoleById("cnc_tooling_lead").candidates;
  assert.equal(cnc[0].bonuses.cncSpeedBoostPct, 15);
  assert.equal(cnc[2].bonuses.cncSpeedBoostPct, 28);

  const qa = org.getRoleById("quality_ppap_director").candidates;
  assert.equal(qa[0].bonuses.defectReductionPct, 30);
  assert.equal(qa[2].bonuses.defectReductionPct, 55);
  assert.ok(qa.every((c) => c.bonuses.auditDiscountPct === 25));

  const scm = org.getRoleById("vp_supply_chain").candidates;
  assert.equal(scm[0].bonuses.cogsReductionPct, 6);
  assert.equal(scm[2].bonuses.cogsReductionPct, 12);
  assert.ok(scm.every((c) => c.bonuses.bufferCapacityBoostPct === 35 && c.bonuses.shockSeverityMult === 0.5));

  const rob = org.getRoleById("robotics_controls_lead").candidates;
  assert.equal(rob[0].bonuses.roboticsSpeedBoostPct, 18);
  assert.equal(rob[2].bonuses.roboticsSpeedBoostPct, 30);
  assert.ok(rob.every((c) => c.bonuses.upgradeCapexDiscountPct === 15));

  const sales = org.getRoleById("vp_oem_sales").candidates;
  assert.equal(sales[0].bonuses.oemPriceBoostPct, 5);
  assert.equal(sales[2].bonuses.oemPriceBoostPct, 9);
  assert.ok(sales[2].bonuses.relationAccelPct > sales[0].bonuses.relationAccelPct);
  assert.ok(sales[2].bonuses.shareAccelPct > sales[0].bonuses.shareAccelPct);
});

test("Executive hiring, replacement, cash guards, payroll rollup, and serialization round-trip cleanly", () => {
  const s = sim.createInitialState();
  s.cash = 5000;
  const orgState = org.ensureOrgState(s);

  // Insufficient cash blocks Tier-1 veteran signing fee ($18,000)
  const blocked = org.hireCandidate(orgState, "plant_manager", "pm_kenji_takahashi", s);
  assert.equal(blocked.ok, false);
  assert.equal(s.cash, 5000);

  // Hire proven Plant Manager ($4,500 signing fee)
  const h1 = org.hireCandidate(orgState, "plant_manager", "pm_marcus_bell", s);
  assert.equal(h1.ok, true);
  assert.equal(s.cash, 500);
  assert.equal(orgState.hiredByRole.plant_manager, "pm_marcus_bell");
  assert.equal(org.getOrgModifiers(orgState).executivePayrollMonthlyUsd, 7200);

  // Re-hiring same candidate is rejected cleanly
  const dup = org.hireCandidate(orgState, "plant_manager", "pm_marcus_bell", s);
  assert.equal(dup.ok, false);

  // Replace Marcus Bell with Kenji Takahashi
  s.cash = 30000;
  const h2 = org.hireCandidate(orgState, "plant_manager", "pm_kenji_takahashi", s);
  assert.equal(h2.ok, true);
  assert.equal(h2.replaced.id, "pm_marcus_bell");
  assert.equal(s.cash, 12000);
  assert.equal(org.getOrgModifiers(orgState).oeeBoostPct, 9);
  assert.equal(org.getOrgModifiers(orgState).executivePayrollMonthlyUsd, 14800);

  // Serialization round-trip preserves seats and active shifts
  const raw = org.serializeOrgState(orgState);
  const restored = org.deserializeOrgState(raw);
  assert.equal(restored.hiredByRole.plant_manager, "pm_kenji_takahashi");
  assert.equal(restored.activeShifts, 1);
  assert.equal(restored.totalSigningSpentUsd, 22500);
});

test("Executive multipliers wire live into factory_sim.js (OEE, CNC speed, robotics speed, defect cut, -15% upgrade CapEx)", () => {
  const sBase = sim.createInitialState();
  const sExec = sim.createInitialState();
  sExec.cash = 250000;
  const orgExec = org.ensureOrgState(sExec);

  assert.equal(org.hireCandidate(orgExec, "plant_manager", "pm_kenji_takahashi", sExec).ok, true);
  assert.equal(org.hireCandidate(orgExec, "cnc_tooling_lead", "cnc_henrik_lindholm", sExec).ok, true);
  assert.equal(org.hireCandidate(orgExec, "quality_ppap_director", "qa_diane_mercer", sExec).ok, true);
  assert.equal(org.hireCandidate(orgExec, "robotics_controls_lead", "rob_owen_callahan", sExec).ok, true);

  const bBase = fsim.computeStaffBonuses(sBase);
  const bExec = fsim.computeStaffBonuses(sExec);

  assert.equal(bExec.oeeBoostPct, 9);
  assert.equal(bExec.downtimeReductionPct, 40);
  assert.ok(bExec.machiningSpeed >= bBase.machiningSpeed * 1.27, "CNC & Tooling Lead must boost machining speed by +28%");
  assert.ok(bExec.robotSpeed >= bBase.robotSpeed * 1.29, "Robotics Lead must boost robot speed by +30%");
  assert.ok(bExec.scrapMultiplier <= bBase.scrapMultiplier * 0.46, "Quality Director must cut defect rate by -55%");
  assert.equal(bExec.upgradeCapexDiscountPct, 15);

  // Verify live OEE boost on Starter Factory simulation
  const fBase = fsim.createStarterFactory(2);
  const fExec = fsim.createStarterFactory(2);
  for (let i = 0; i < 60; i++) {
    fsim.stepFactory(fBase, 0.05, sBase);
    fsim.stepFactory(fExec, 0.05, sExec);
  }
  const telBase = fsim.getTelemetry(fBase, sBase);
  const telExec = fsim.getTelemetry(fExec, sExec);
  assert.ok(
    telExec.oeePct >= telBase.oeePct + 6.0,
    `Plant Manager must visibly raise live OEE (base=${telBase.oeePct}%, exec=${telExec.oeePct}%)`
  );

  // Verify -15% upgrade CapEx discount on Assembly Cell Tier 1 -> Tier 2 ($6,500 -> $5,525)
  const manualCell = fsim.getMachineAt(fExec, 10, 8);
  assert.equal(manualCell.type, "assembly_cell");
  assert.equal(manualCell.tier, 1);
  assert.equal(fsim.getEffectiveUpgradeCost("assembly_cell", 1, sBase), 6500);
  assert.equal(fsim.getEffectiveUpgradeCost("assembly_cell", 1, sExec), 5525);

  const upg = fsim.upgradeMachine(fExec, manualCell.id, { cash: sExec.cash, simState: sExec });
  assert.equal(upg.ok, true);
  assert.equal(upg.cost, 5525);
  assert.equal(upg.capexDiscountPct, 15);
});

test("Executive multipliers wire live into oem_supply.js (COGS, +35% buffer, 50% shock shield, -25% audit fee, OEM pricing & share accel)", () => {
  const sBase = sim.createInitialState();
  sBase.cash = 200000;
  const sExec = sim.createInitialState();
  sExec.cash = 200000;

  const orgExec = org.ensureOrgState(sExec);
  assert.equal(org.hireCandidate(orgExec, "quality_ppap_director", "qa_diane_mercer", sExec).ok, true);
  assert.equal(org.hireCandidate(orgExec, "vp_supply_chain", "scm_victor_okafor", sExec).ok, true);
  assert.equal(org.hireCandidate(orgExec, "vp_oem_sales", "oem_darius_sterling", sExec).ok, true);

  const oBase = oem.ensureOemState(sBase);
  const oExec = oem.ensureOemState(sExec);
  const starter = fsim.createStarterFactory(2);

  // COGS discount (-12% from Victor Okafor)
  const baseCogs = oem.computeEffectiveUnitCogs(oBase, 1, sBase);
  const execCogs = oem.computeEffectiveUnitCogs(oExec, 1, sExec);
  assert.equal(baseCogs, 46);
  assert.equal(execCogs, Number((46 * 0.88).toFixed(2)));

  // Buffer capacity (+35%: 450 -> 608)
  assert.equal(oem.getEffectiveBufferMax(oBase, sBase), 450);
  assert.equal(oem.getEffectiveBufferMax(oExec, sExec), Math.round(450 * 1.35));

  // Supply shock severity halved (COGS surcharge +22% -> +11%, expedite cost $3,200 -> $1,600)
  oem.triggerSupplyShock(oBase, "aluminum_tariff_surge");
  oem.triggerSupplyShock(oExec, "aluminum_tariff_surge");
  const spikedBase = oem.computeEffectiveUnitCogs(oBase, 1, sBase);
  const spikedExec = oem.computeEffectiveUnitCogs(oExec, 1, sExec);
  assert.equal(spikedBase, Number((46 * 1.22).toFixed(2)));
  assert.equal(spikedExec, Number((46 * 0.88 * 1.11).toFixed(2)));

  const cashBeforeShock = sExec.cash;
  const shockRes = oem.resolveSupplyShock(oExec, "expedite_air", sExec);
  assert.equal(shockRes.ok, true);
  assert.equal(shockRes.option.costUsd, 1600);
  assert.equal(sExec.cash, cashBeforeShock - 1600);

  // Quality & PPAP Director cuts ISO-9001 audit fee by -25% ($4,500 -> $3,375)
  assert.equal(oem.getEffectiveAuditFee("iso_9001", sBase), 4500);
  assert.equal(oem.getEffectiveAuditFee("iso_9001", sExec), 3375);
  const cashBeforeAudit = sExec.cash;
  const auditRes = oem.runCertificationAudit(oExec, "iso_9001", starter, sExec);
  assert.equal(auditRes.ok, true);
  assert.equal(auditRes.fee, 3375);
  assert.equal(sExec.cash, cashBeforeAudit - 3375);

  // VP Automotive OEM Sales boosts contract pricing (+9%: $132 -> $143.88) and accelerates share/relations on PO completion
  assert.equal(oem.getEffectiveContractPrice(132, sBase), 132);
  assert.equal(oem.getEffectiveContractPrice(132, sExec), Number((132 * 1.09).toFixed(2)));

  const sumExec = oem.getPnlSummary(oExec, starter, sExec);
  assert.equal(sumExec.unitAsp, Number((132 * 1.09).toFixed(2)));
  assert.equal(sumExec.executivePayrollUsd, 14200 + 15400 + 16200);
  assert.equal(sumExec.monthlyPayrollUsd, sumExec.floorPayrollUsd + sumExec.executivePayrollUsd);

  // Complete Meridian Gen 1 PO and verify accelerated relation & share gains
  oExec.activeContract.shipped = oExec.activeContract.qty - 1;
  const relBefore = oExec.oemRelations.meridian;
  const tickRes = oem.recordFactoryTick(oExec, starter, sExec, { shippedDelta: 1 }, 0.05);
  assert.ok(tickRes.completedContract, "Meridian PO should complete on final unit");
  assert.equal(tickRes.completedContract.relGain, Math.round(14 * 1.5));
  assert.equal(tickRes.completedContract.marketShareGain, Number((2.6 * 1.4).toFixed(1)));
  assert.equal(oExec.oemRelations.meridian, relBefore + Math.round(14 * 1.5));
});

test("3-Shift expansion scales throughput (1.0x -> 1.85x -> 2.65x), adds shift differential payroll, and increases 3D Blender floor staff", () => {
  const s = sim.createInitialState();
  s.cash = 100000;
  const orgState = org.ensureOrgState(s);
  const oState = oem.ensureOemState(s);
  const starter = fsim.createStarterFactory(2);

  // Baseline 1-Shift
  const sum1 = oem.getPnlSummary(oState, starter, s);
  const staff1 = fsim.computeWorkerAssignments(starter, s);
  assert.equal(staff1.length, 6);
  assert.equal(sum1.activeShifts, 1);
  assert.equal(sum1.shiftCode, "1-SHIFT");
  assert.equal(sum1.shiftDifferentialUsd, 0);

  // Cannot skip directly from 1-Shift to 3-Shift
  assert.equal(org.activateShiftTier(orgState, 3, s).ok, false);

  // Unlock 2-Shift Swing ($12,000, 1.85x throughput, +10% shift differential)
  const s2Res = org.activateShiftTier(orgState, 2, s);
  assert.equal(s2Res.ok, true);
  assert.equal(s2Res.cost, 12000);
  assert.equal(s.cash, 88000);

  const staff2 = fsim.computeWorkerAssignments(starter, s);
  assert.ok(staff2.length > staff1.length, `2-Shift must add Blender floor staff (1-shift=${staff1.length}, 2-shift=${staff2.length})`);
  const sum2 = oem.getPnlSummary(oState, starter, s);
  assert.equal(sum2.shiftCode, "2-SHIFT");
  assert.ok(sum2.shiftDifferentialUsd > 0, "2-Shift must add shift differential payroll");
  assert.ok(
    sum2.monthlyRunRateUsd >= Math.round(sum1.monthlyRunRateUsd * 1.80),
    `2-Shift run rate must scale ~1.85x (1-shift=${sum1.monthlyRunRateUsd}, 2-shift=${sum2.monthlyRunRateUsd})`
  );

  // Unlock 3-Shift 24/7 ($26,000, 2.65x throughput, +18% shift differential)
  const s3Res = org.activateShiftTier(orgState, 3, s);
  assert.equal(s3Res.ok, true);
  assert.equal(s3Res.cost, 26000);
  assert.equal(s.cash, 62000);

  const staff3 = fsim.computeWorkerAssignments(starter, s);
  assert.ok(staff3.length > staff2.length, `3-Shift 24/7 must expand Blender floor staff further (2-shift=${staff2.length}, 3-shift=${staff3.length})`);
  const sum3 = oem.getPnlSummary(oState, starter, s);
  assert.equal(sum3.shiftCode, "3-SHIFT 24/7");
  assert.ok(sum3.shiftDifferentialUsd > sum2.shiftDifferentialUsd);
  assert.ok(
    sum3.monthlyRunRateUsd >= Math.round(sum1.monthlyRunRateUsd * 2.55),
    `3-Shift run rate must scale ~2.65x (1-shift=${sum1.monthlyRunRateUsd}, 3-shift=${sum3.monthlyRunRateUsd})`
  );

  // Verify every added 3-Shift worker stays clear of machines and AGV aisles
  for (const w of staff3) {
    const tx = Math.floor(w.x);
    const tz = Math.floor(w.z);
    if (tx >= 0 && tz >= 0 && tx < starter.width && tz < starter.height) {
      assert.equal(fsim.getMachineAt(starter, tx, tz), null, `3-Shift worker ${w.id} overlapped machine`);
    }
    for (const az of starter.agvAisleZs) {
      assert.ok(Math.abs(w.z - az) >= 0.55, `3-Shift worker ${w.id} too close to AGV aisle z=${az}`);
    }
  }

  // Verify real factory_sim.js shipped output scales substantially under 3-Shift vs 1-Shift
  const f1 = fsim.createStarterFactory(2);
  const f3 = fsim.createStarterFactory(2);
  const sim1 = sim.createInitialState();
  const sim3 = sim.createInitialState();
  sim3.cash = 100000;
  org.activateShiftTier(org.ensureOrgState(sim3), 2, sim3);
  org.activateShiftTier(org.ensureOrgState(sim3), 3, sim3);

  let shipped1 = 0;
  let shipped3 = 0;
  for (let i = 0; i < 240; i++) {
    shipped1 += fsim.stepFactory(f1, 0.05, sim1).shippedDelta;
    shipped3 += fsim.stepFactory(f3, 0.05, sim3).shippedDelta;
  }
  assert.ok(
    shipped3 >= Math.round(shipped1 * 2.1),
    `3-Shift real conveyor throughput must exceed 2.1x 1-Shift (1-shift=${shipped1}, 3-shift=${shipped3})`
  );

  // Switching back to already-unlocked 2-Shift costs $0
  const cashBeforeSwitch = s.cash;
  const swRes = org.activateShiftTier(orgState, 2, s);
  assert.equal(swRes.ok, true);
  assert.equal(swRes.cost, 0);
  assert.equal(s.cash, cashBeforeSwitch);
});

test("Team & Org UI wiring, 3D Andon shift/headcount telemetry, zero narration, and strict hygiene hold", () => {
  // Script bundling in game.html & build.sh
  assert.ok(gameHtmlSrc.includes('<script src="org_hiring.js"></script>'), "game.html must load org_hiring.js");
  assert.ok(buildShSrc.includes("cp org_hiring.js dist/org_hiring.js"), "build.sh must bundle org_hiring.js");

  // 4th Team & Org tab, interactive SVG Org Chart, and HUD open-roles badge
  assert.ok(oemUiSrc.includes('data-oem-tab="org"'), "oem_ui.js must expose 4th Team & Org tab");
  assert.ok(oemUiSrc.includes("buildOrgChartSvg"), "oem_ui.js must render interactive SVG Org Chart");
  assert.ok(oemUiSrc.includes("data-select-role"), "SVG Org Chart seats must be clickable");
  assert.ok(oemUiSrc.includes("data-hire-cand"), "oem_ui.js must expose 1-click Hire Candidate actions");
  assert.ok(oemUiSrc.includes("data-activate-shift"), "oem_ui.js must expose 2nd/3rd Shift activation actions");
  assert.ok(factory3dSrc.includes('id="fBtnOrgHud"'), "factory_3d.js HUD must expose compact open-roles badge");
  assert.ok(factory3dSrc.includes("tel.shiftCode"), "factory_3d.js Andon board must show live shift badge");
  assert.ok(factory3dSrc.includes("tel.orgHeadcount"), "factory_3d.js Andon board must show live org headcount");

  // Zero narration in oem_ui.js and org_hiring.js
  assert.equal(oemUiSrc.includes("playVoice"), false, "oem_ui.js must NEVER play narration on clicks");
  assert.equal(orgSrc.includes("playVoice"), false, "org_hiring.js must NEVER play narration");

  // Strict hygiene: ZERO em dashes, ZERO border-left stripes, American English only
  const testSelfSrc = fs.readFileSync(path.join(ROOT, "tests/org_hiring.test.mjs"), "utf8");
  const borderLeftRe = new RegExp("border-" + "left\\s*:", "i");
  const britRe = new RegExp(
    [
      "colo" + "ur",
      "cent" + "re",
      "\\bgr" + "ey\\b",
      "defe" + "nce",
      "behavi" + "our",
      "favo" + "ur",
      "armo" + "ur",
      "trave" + "lled",
      "cance" + "lled",
      "organi" + "s(e|ing|ation)",
      "reali" + "s(e|ing)",
      "analy" + "s(e|ing)\\b",
      "lice" + "nce",
      "neighb" + "our",
      "hono" + "ur",
      "alumi" + "nium"
    ].join("|"),
    "i"
  );

  const targets = [
    ["org_hiring.js", orgSrc],
    ["factory_sim.js", factorySimSrc],
    ["oem_supply.js", oemSupplySrc],
    ["oem_ui.js", oemUiSrc],
    ["factory_3d.js", factory3dSrc],
    ["game.html", gameHtmlSrc],
    ["tests/org_hiring.test.mjs", testSelfSrc]
  ];
  for (const [name, src] of targets) {
    assert.equal(src.includes("\u2014"), false, `${name} must contain ZERO em dashes`);
    assert.equal(borderLeftRe.test(src), false, `${name} must contain ZERO border-left stripes`);
    assert.equal(britRe.test(src), false, `${name} must use American English only`);
  }
});
