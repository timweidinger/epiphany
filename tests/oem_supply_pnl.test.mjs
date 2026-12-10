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
const oem = require("../oem_supply.js");

const oemSupplySrc = fs.readFileSync(path.join(ROOT, "oem_supply.js"), "utf8");
const oemUiSrc = fs.readFileSync(path.join(ROOT, "oem_ui.js"), "utf8");
const factory3dSrc = fs.readFileSync(path.join(ROOT, "factory_3d.js"), "utf8");
const gameHtmlSrc = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
const buildShSrc = fs.readFileSync(path.join(ROOT, "build.sh"), "utf8");

test("4 Global Tier-1 OEMs enforce strict ISO-9001, IATF-16949, OEE, Leak Tester, and SKU Gen gating", () => {
  assert.equal(oem.OEMS.length, 4);
  assert.deepEqual(
    oem.OEMS.map((o) => o.id),
    ["meridian", "bavaria", "kuroda", "apex_volt"]
  );

  const starter = fsim.createStarterFactory(2);
  const oState = oem.createInitialOemState({ autoActivateStarterPo: false });

  // Meridian Gen 1 PO is eligible right out of the gate on Starter Factory
  const m1 = oem.evaluateContractEligibility(oState, "meridian_g1_fleet", starter);
  assert.equal(m1.eligible, true, "Meridian Gen 1 should be eligible on Starter Factory");

  // Bavaria Gen 2 ($192/u) is blocked without ISO-9001 and Gen 2 SKU
  const bavBlocked = oem.evaluateContractEligibility(oState, "bavaria_g2_precision", starter);
  assert.equal(bavBlocked.eligible, false);
  assert.ok(bavBlocked.reasons.some((r) => r.includes("ISO-9001")));
  assert.ok(bavBlocked.reasons.some((r) => r.includes("Gen 2")));

  // Kuroda & Apex Volt are blocked without IATF-16949 & Gen 3
  const kurBlocked = oem.evaluateContractEligibility(oState, "kuroda_g2_hybrid", starter);
  assert.equal(kurBlocked.eligible, false);
  assert.ok(kurBlocked.reasons.some((r) => r.includes("IATF-16949")));

  const apexBlocked = oem.evaluateContractEligibility(oState, "apex_g3_mega", starter);
  assert.equal(apexBlocked.eligible, false);
  assert.ok(apexBlocked.reasons.some((r) => r.includes("IATF-16949")));
  assert.ok(apexBlocked.reasons.some((r) => r.includes("Gen 3")));

  // Removing all Leak Testers blocks Leak-Tester-gated contracts
  const noLeakFactory = fsim.createEmptyFactory(2);
  fsim.setProductGen(noLeakFactory, 2, { manual: true });
  oState.certId = "iso_9001";
  const bavNoLeak = oem.evaluateContractEligibility(oState, "bavaria_g2_precision", noLeakFactory);
  assert.equal(bavNoLeak.eligible, false);
  assert.ok(bavNoLeak.reasons.some((r) => r.includes("Leak Tester")));
});

test("Quality Certification Ladder scores live factory_sim.js telemetry and unlocks ISO-9001 -> IATF-16949 -> Six Sigma", () => {
  const s = sim.createInitialState();
  s.cash = 100000;
  const starter = fsim.createStarterFactory(2);
  const oState = oem.createInitialOemState();

  // Starter Factory has 2 Leak Testers, Tier 3 Robot on Line A, high OEE, low scrap -> passes ISO-9001
  const isoEval = oem.evaluateCertificationAudit(oState, "iso_9001", starter);
  assert.equal(isoEval.allPassed, true, "Starter Factory must meet ISO-9001 live metrics");

  // Cannot skip directly to IATF-16949 without ISO-9001 first
  const skipRes = oem.runCertificationAudit(oState, "iatf_16949", starter, s);
  assert.equal(skipRes.ok, false);

  // Pass ISO-9001 audit
  const isoRes = oem.runCertificationAudit(oState, "iso_9001", starter, s);
  assert.equal(isoRes.ok, true);
  assert.equal(oState.certId, "iso_9001");
  assert.equal(s.cash, 95500);

  // Pass IATF-16949 on Starter Factory (or Mega-Line)
  const mega = fsim.createMegaLineFactory();
  const iatfRes = oem.runCertificationAudit(oState, "iatf_16949", mega, s);
  assert.equal(iatfRes.ok, true);
  assert.equal(oState.certId, "iatf_16949");

  // Starter Shop lacks 4 Leak Testers & Tier 4 Robotics -> fails Six Sigma
  const sixFail = oem.evaluateCertificationAudit(oState, "six_sigma", starter);
  assert.equal(sixFail.allPassed, false);
  assert.ok(sixFail.checks.some((c) => c.id === "leak_testers" && !c.passed));
  assert.ok(sixFail.checks.some((c) => c.id === "robotics" && !c.passed));

  // Mega-Line has 10 Leak Testers & Tier 5 Vision Mega-Cells -> passes Six Sigma!
  const sixPass = oem.runCertificationAudit(oState, "six_sigma", mega, s);
  assert.equal(sixPass.ok, true);
  assert.equal(oState.certId, "six_sigma");
});

test("Live factory_sim production fulfills OEM POs, pays Kaizen bonus, and pushes Tier-1 Market Share past 25%", () => {
  const s = sim.createInitialState();
  s.cash = 120000;
  const mega = fsim.createMegaLineFactory();
  fsim.setProductGen(mega, 3, { manual: true });

  const oState = oem.ensureOemState(s);
  assert.equal(oem.runCertificationAudit(oState, "iso_9001", mega, s).ok, true);
  assert.equal(oem.runCertificationAudit(oState, "iatf_16949", mega, s).ok, true);

  // Run Kuroda Gen 3 EV contract first, then Apex Volt Gen 3 Flagship Mega-PO ($310/u)
  const kAcc = oem.acceptContract(oState, "kuroda_g3_ev", mega);
  assert.equal(kAcc.ok, true);

  let kCompleted = null;
  for (let i = 0; i < 600 && !kCompleted; i++) {
    const step = fsim.stepFactory(mega, 0.05, s);
    const res = oem.recordFactoryTick(oState, mega, s, step, 0.05);
    s.cash = Number((s.cash + res.cashDelta).toFixed(2));
    if (res.completedContract) kCompleted = res.completedContract;
  }
  assert.ok(kCompleted, "Kuroda Gen 3 EV PO must complete from live 3D Mega-Line output");
  assert.equal(kCompleted.oemId, "kuroda");
  assert.ok(oState.oemRelations.kuroda > 12, "Kuroda relationship score must increase");

  const aAcc = oem.acceptContract(oState, "apex_g3_mega", mega);
  assert.equal(aAcc.ok, true);
  assert.equal(oState.activeContract.unitPrice, 310);

  let aCompleted = null;
  for (let i = 0; i < 900 && !aCompleted; i++) {
    const step = fsim.stepFactory(mega, 0.05, s);
    const res = oem.recordFactoryTick(oState, mega, s, step, 0.05);
    s.cash = Number((s.cash + res.cashDelta).toFixed(2));
    if (res.completedContract) aCompleted = res.completedContract;
  }
  assert.ok(aCompleted, "Apex Volt Gen 3 Mega-PO must complete from live Mega-Line output");
  assert.equal(aCompleted.oemId, "apex_volt");
  assert.ok(
    oState.tier1MarketSharePct >= 25.0,
    `Expected Tier-1 Market Share >= 25%, got ${oState.tier1MarketSharePct}%`
  );
  assert.ok(s.cash > 200000, "Completed EV mega-contracts must grow cash substantially");
});

test("Raw material suppliers cut unit COGS (-18% / -32%) and supply-chain shocks resolve cleanly via all 3 responses", () => {
  const s = sim.createInitialState();
  s.cash = 60000;
  const starter = fsim.createStarterFactory(2);
  const oState = oem.createInitialOemState();
  oState.totalUnitsShipped = 220;

  const spotCogs = oem.computeEffectiveUnitCogs(oState, 1);
  assert.equal(spotCogs, 46);

  // Switch to Great Lakes Mill Net-15 (-18% COGS)
  const glRes = oem.selectSupplier(oState, "great_lakes_mill", s);
  assert.equal(glRes.ok, true);
  const glCogs = oem.computeEffectiveUnitCogs(oState, 1);
  assert.equal(glCogs, Number((46 * 0.82).toFixed(2)));

  // Direct Smelter requires ISO-9001
  assert.equal(oem.selectSupplier(oState, "direct_smelter", s).ok, false);
  assert.equal(oem.runCertificationAudit(oState, "iso_9001", starter, s).ok, true);
  const smRes = oem.selectSupplier(oState, "direct_smelter", s);
  assert.equal(smRes.ok, true);
  const smCogs = oem.computeEffectiveUnitCogs(oState, 1);
  assert.equal(smCogs, Number((46 * 0.68).toFixed(2)));

  // Trigger aluminum tariff surge -> COGS temporarily spikes -> resolve via draw_safety_stock
  const sh1 = oem.triggerSupplyShock(oState, "aluminum_tariff_surge");
  assert.equal(sh1.ok, true);
  const spikedCogs = oem.computeEffectiveUnitCogs(oState, 1);
  assert.ok(spikedCogs > smCogs, "Active tariff shock must raise effective COGS");

  const stockBefore = oState.billetStock;
  const r1 = oem.resolveSupplyShock(oState, "draw_safety_stock", s);
  assert.equal(r1.ok, true);
  assert.equal(oState.activeShock, null);
  assert.equal(oState.billetStock, stockBefore - 140);
  assert.equal(oem.computeEffectiveUnitCogs(oState, 1), smCogs);

  // Trigger customs port hold -> resolve via expedite_air
  oem.triggerSupplyShock(oState, "customs_port_hold");
  const cashBeforeAir = s.cash;
  const r2 = oem.resolveSupplyShock(oState, "expedite_air", s);
  assert.equal(r2.ok, true);
  assert.equal(s.cash, cashBeforeAir - 3800);

  // Trigger sensor chip crunch -> resolve via renegotiate
  oem.triggerSupplyShock(oState, "sensor_chip_allocation");
  const r3 = oem.resolveSupplyShock(oState, "renegotiate", s);
  assert.equal(r3.ok, true);
  assert.equal(oState.shocksResolved, 3);
});

test("Revolving credit line, P&L margin calculations, and serialization round-trip accurately", () => {
  const s = sim.createInitialState();
  s.cash = 15000;
  const starter = fsim.createStarterFactory(2);
  const oState = oem.ensureOemState(s);

  const limit = oem.computeCreditLimit(oState, s, starter);
  assert.equal(limit, 50000);

  // Draw $25,000
  const draw = oem.drawCreditLine(oState, s, starter, 25000);
  assert.equal(draw.ok, true);
  assert.equal(oState.creditDrawn, 25000);
  assert.equal(s.cash, 40000);

  // Cannot draw past limit
  const overDraw = oem.drawCreditLine(oState, s, starter, 30000);
  assert.equal(overDraw.ok, false);

  // Repay $10,000 then Repay All
  const rep1 = oem.repayCreditLine(oState, s, 10000);
  assert.equal(rep1.ok, true);
  assert.equal(oState.creditDrawn, 15000);
  assert.equal(s.cash, 30000);

  const repAll = oem.repayCreditLine(oState, s, "all");
  assert.equal(repAll.ok, true);
  assert.equal(oState.creditDrawn, 0);
  assert.equal(s.cash, 15000);

  // Verify P&L summary calculations & rolling history
  const summary = oem.getPnlSummary(oState, starter, s);
  assert.ok(summary.unitAsp > summary.unitCogs);
  assert.ok(summary.unitGrossMarginPct > 50 && summary.unitGrossMarginPct < 90);
  assert.ok(summary.windowRevenueUsd > 0);
  assert.equal(summary.windowGrossProfitUsd, summary.windowRevenueUsd - summary.windowCogsUsd);
  assert.equal(summary.windowEbitdaUsd, summary.windowGrossProfitUsd - summary.windowPayrollUsd - summary.windowDebtServiceUsd);

  // Serialization round-trip preserves certification, supplier, active PO, market share, and P&L history
  const raw = oem.serializeOemState(oState);
  const restored = oem.deserializeOemState(raw);
  assert.equal(restored.certId, oState.certId);
  assert.equal(restored.supplierId, oState.supplierId);
  assert.equal(restored.tier1MarketSharePct, oState.tier1MarketSharePct);
  assert.equal(restored.pnlHistory.length, oState.pnlHistory.length);
});

test("UI wiring, modal exclusivity, zero narration, and strict hygiene rules hold across all OEM files", () => {
  // Script wiring in game.html & build.sh
  assert.ok(gameHtmlSrc.includes('<script src="oem_supply.js"></script>'), "game.html must load oem_supply.js");
  assert.ok(gameHtmlSrc.includes('<script src="oem_ui.js"></script>'), "game.html must load oem_ui.js");
  assert.ok(buildShSrc.includes("cp oem_supply.js dist/oem_supply.js"), "build.sh must bundle oem_supply.js");
  assert.ok(buildShSrc.includes("cp oem_ui.js dist/oem_ui.js"), "build.sh must bundle oem_ui.js");

  // Factory HUD button, MKT SHARE KPI, and strict modal exclusivity
  assert.ok(factory3dSrc.includes('id="fBtnOemPnl"'), "Factory HUD must expose OEM & P&L [O] button");
  assert.ok(factory3dSrc.includes('id="fKpiMktShare"'), "Factory HUD must expose MKT SHARE KPI pill");
  assert.ok(factory3dSrc.includes("openOemModal"), "factory_3d.js must expose openOemModal");
  assert.ok(factory3dSrc.includes("closeOemModal"), "factory_3d.js must expose closeOemModal");
  assert.ok(factory3dSrc.includes("EPIPHANY_OEM_UI.destroy()"), "factory_3d.js unmount must destroy OEM UI cleanly");

  // Zero narration in oem_ui.js, crisp WebAudio ticks only, custom scrollbars
  assert.equal(oemUiSrc.includes("playVoice"), false, "oem_ui.js must NEVER play narration on menu/tab clicks");
  assert.ok(oemUiSrc.includes('playSfx("sfx_ui_click")'), "oem_ui.js must play subtle UI click tick");
  assert.ok(oemUiSrc.includes("scrollbar-color"), "oem_ui.js must style custom dark-steel/amber scrollbars");

  // Zero em dashes, zero border-left stripes, American English only
  const testSelfSrc = fs.readFileSync(path.join(ROOT, "tests/oem_supply_pnl.test.mjs"), "utf8");
  const britRe = new RegExp(
    ["colo" + "ur", "cent" + "re", "\\bgr" + "ey\\b", "defe" + "nce", "behavi" + "our",
     "favo" + "ur", "armo" + "ur", "trave" + "lled", "cance" + "lled",
     "organi" + "s(e|ing|ation)", "reali" + "s(e|ing)", "analy" + "s(e|ing)\\b",
     "lice" + "nce", "neighb" + "our", "hono" + "ur", "alumi" + "nium"].join("|"),
    "i"
  );
  const targets = [
    ["oem_supply.js", oemSupplySrc],
    ["oem_ui.js", oemUiSrc],
    ["factory_3d.js", factory3dSrc],
    ["game.html", gameHtmlSrc],
    ["tests/oem_supply_pnl.test.mjs", testSelfSrc]
  ];
  for (const [name, src] of targets) {
    assert.equal(src.includes("\u2014"), false, name + " must contain ZERO em dashes");
    assert.equal(new RegExp("border-" + "left\\s*:", "i").test(src), false, name + " must contain ZERO border-left stripes");
    assert.equal(britRe.test(src), false, name + " must use American English only");
  }
});
