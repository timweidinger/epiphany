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
const org = require("../org_hiring.js");
const plants = require("../plants_network.js");
const story = require("../story_beats.js");
const save = require("../save_state.js");

const plantsSrc = fs.readFileSync(path.join(ROOT, "plants_network.js"), "utf8");
const oemSupplySrc = fs.readFileSync(path.join(ROOT, "oem_supply.js"), "utf8");
const oemUiSrc = fs.readFileSync(path.join(ROOT, "oem_ui.js"), "utf8");
const factorySimSrc = fs.readFileSync(path.join(ROOT, "factory_sim.js"), "utf8");
const factory3dSrc = fs.readFileSync(path.join(ROOT, "factory_3d.js"), "utf8");
const storySrc = fs.readFileSync(path.join(ROOT, "story_beats.js"), "utf8");
const saveSrc = fs.readFileSync(path.join(ROOT, "save_state.js"), "utf8");
const gameHtmlSrc = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
const buildShSrc = fs.readFileSync(path.join(ROOT, "build.sh"), "utf8");

test("Global plant catalog defines Detroit Flagship HQ + 3 exact Tier 1-3 satellite plants and 4 OEM hubs", () => {
  assert.equal(plants.DETROIT_HQ.id, "detroit_hq");
  assert.equal(plants.DETROIT_HQ.isFlagship, true);
  assert.equal(plants.SATELLITE_PLANTS.length, 3);
  assert.equal(plants.OEM_HUBS.length, 4);

  const stuttgart = plants.getPlantDef("stuttgart_annex");
  assert.equal(stuttgart.commissionCapexUsd, 85000);
  assert.equal(stuttgart.certReq, "iso_9001");
  assert.equal(stuttgart.requiresGen3, false);
  assert.equal(stuttgart.oemMarginBoostPct, 12);
  assert.equal(stuttgart.marketShareFootprintPct, 3.5);
  assert.deepEqual(stuttgart.tiers.map((t) => t.unitsPerHour), [900, 1800, 3200]);

  const aichi = plants.getPlantDef("aichi_lean");
  assert.equal(aichi.commissionCapexUsd, 145000);
  assert.equal(aichi.certReq, "iatf_16949");
  assert.equal(aichi.requiresGen3, false);
  assert.equal(aichi.globalDefectReductionPct, 15);
  assert.equal(aichi.oemMarginBoostPct, 10);
  assert.deepEqual(aichi.tiers.map((t) => t.unitsPerHour), [1600, 3200, 5400]);

  const monterrey = plants.getPlantDef("monterrey_giga");
  assert.equal(monterrey.commissionCapexUsd, 240000);
  assert.equal(monterrey.certReq, "iatf_16949");
  assert.equal(monterrey.requiresGen3, true);
  assert.equal(monterrey.regionalLaborBurdenReductionPct, 22);
  assert.equal(monterrey.oemMarginBoostPct, 12);
  assert.deepEqual(monterrey.tiers.map((t) => t.unitsPerHour), [3400, 6800, 11500]);

  // Verify -22% regional labor burden is applied to Monterrey effective OpEx across Tiers 1-3
  for (const t of monterrey.tiers) {
    assert.equal(t.effectiveMonthlyOpexUsd, Math.round(t.baseMonthlyOpexUsd * 0.78));
  }
});

test("Certification, Gen 3, and CapEx gates enforce commissioning and Tier 1 -> Tier 3 scaling cleanly", () => {
  const s = sim.createInitialState();
  s.cash = 100000;
  s.day = 22;
  const oemState = oem.ensureOemState(s);
  const pState = plants.ensurePlantsState(s);
  const fState = fsim.createStarterFactory(3);

  // Shop Cal blocks Stuttgart (requires ISO-9001)
  const blockedIso = plants.commissionOrUpgradePlant(pState, "stuttgart_annex", oemState, s, fState);
  assert.equal(blockedIso.ok, false);
  assert.ok(blockedIso.reason.includes("ISO-9001"));

  // Pass ISO-9001 -> Stuttgart commissions cleanly for $85,000 (+900 u/hr, +3.5% Tier-1 share)
  oemState.certId = "iso_9001";
  oemState.unlockedCerts = ["shop_cal", "iso_9001"];
  const shareBefore = oemState.tier1MarketSharePct;
  const st1 = plants.commissionOrUpgradePlant(pState, "stuttgart_annex", oemState, s, fState);
  assert.equal(st1.ok, true);
  assert.equal(st1.action, "commission");
  assert.equal(st1.newTier, 1);
  assert.equal(st1.capexUsd, 85000);
  assert.equal(s.cash, 15000);
  assert.equal(st1.addedUnitsPerHour, 900);
  assert.equal(st1.marketShareGain, 3.5);
  assert.equal(oemState.tier1MarketSharePct, Number((shareBefore + 3.5).toFixed(1)));

  // Insufficient cash blocks Stuttgart Tier 2 ($115,000)
  const blockedCash = plants.commissionOrUpgradePlant(pState, "stuttgart_annex", oemState, s, fState);
  assert.equal(blockedCash.ok, false);
  assert.equal(pState.plants.stuttgart_annex.tier, 1);

  // Aichi requires IATF-16949
  s.cash = 3000000;
  const blockedIatf = plants.commissionOrUpgradePlant(pState, "aichi_lean", oemState, s, fState);
  assert.equal(blockedIatf.ok, false);
  assert.ok(blockedIatf.reason.includes("IATF-16949"));

  // Upgrade to IATF-16949 -> Aichi unlocks, Monterrey still blocked until Gen 3
  oemState.certId = "iatf_16949";
  oemState.unlockedCerts = ["shop_cal", "iso_9001", "iatf_16949"];
  const a1 = plants.commissionOrUpgradePlant(pState, "aichi_lean", oemState, s, fState);
  assert.equal(a1.ok, true);
  assert.equal(a1.addedUnitsPerHour, 1600);

  const blockedGen3 = plants.commissionOrUpgradePlant(pState, "monterrey_giga", oemState, s, fState);
  assert.equal(blockedGen3.ok, false);
  assert.ok(blockedGen3.reason.includes("Gen 3"));

  // Unlock Gen 3 -> Monterrey commissions for $240,000 (+3,400 u/hr)
  fsim.setProductGen(fState, 3, { manual: true });
  const m1 = plants.commissionOrUpgradePlant(pState, "monterrey_giga", oemState, s, fState);
  assert.equal(m1.ok, true);
  assert.equal(m1.capexUsd, 240000);
  assert.equal(m1.addedUnitsPerHour, 3400);

  // All 3 at Tier 1 = 900 + 1600 + 3400 = 5,900 u/hr
  let mods = plants.getNetworkModifiers(pState);
  assert.equal(mods.commissionedCount, 3);
  assert.equal(mods.activePlantCount, 4);
  assert.equal(mods.satelliteUnitsPerHour, 5900);
  assert.equal(mods.globalDefectReductionPct, 15);
  assert.equal(mods.regionalLaborBurdenReductionPct, 22);
  assert.equal(mods.oemMarginBoostByOem.bavaria, 12);
  assert.equal(mods.oemMarginBoostByOem.kuroda, 10);
  assert.equal(mods.oemMarginBoostByOem.apex_volt, 12);

  // Upgrade all 3 to Tier 2 (1800 + 3200 + 6800 = 11,800 u/hr) then Tier 3 (3200 + 5400 + 11500 = 20,100 u/hr)
  assert.equal(plants.commissionOrUpgradePlant(pState, "stuttgart_annex", oemState, s, fState).newTier, 2);
  assert.equal(plants.commissionOrUpgradePlant(pState, "aichi_lean", oemState, s, fState).newTier, 2);
  assert.equal(plants.commissionOrUpgradePlant(pState, "monterrey_giga", oemState, s, fState).newTier, 2);
  assert.equal(plants.getNetworkModifiers(pState).satelliteUnitsPerHour, 11800);

  assert.equal(plants.commissionOrUpgradePlant(pState, "stuttgart_annex", oemState, s, fState).newTier, 3);
  assert.equal(plants.commissionOrUpgradePlant(pState, "aichi_lean", oemState, s, fState).newTier, 3);
  assert.equal(plants.commissionOrUpgradePlant(pState, "monterrey_giga", oemState, s, fState).newTier, 3);
  mods = plants.getNetworkModifiers(pState);
  assert.equal(mods.satelliteUnitsPerHour, 20100);
  assert.equal(mods.totalTierLevels, 9);

  // Tier 4 rejected cleanly
  const maxBlocked = plants.commissionOrUpgradePlant(pState, "monterrey_giga", oemState, s, fState);
  assert.equal(maxBlocked.ok, false);
  assert.ok(maxBlocked.reason.includes("maximum Tier 3"));
});

test("Satellite plants drive live OEM PO fulfillment, regional margin boosts, Kaizen defect cut, P&L run-rate, and $500M+ IPO Valuation", () => {
  const s = sim.createInitialState();
  s.cash = 3000000;
  s.stage = 4;
  s.day = 40;
  s.unlockedGens = [1, 2, 3];
  s.activeGen = 3;

  const fState = fsim.createStarterFactory(4);
  fsim.setProductGen(fState, 3, { manual: true });

  const oemState = oem.ensureOemState(s);
  oemState.certId = "iatf_16949";
  oemState.unlockedCerts = ["shop_cal", "iso_9001", "iatf_16949"];
  oemState.tier1MarketSharePct = 14.0;

  const orgState = org.ensureOrgState(s);
  org.activateShiftTier(orgState, 2, s);
  org.activateShiftTier(orgState, 3, s);

  const pState = plants.ensurePlantsState(s);

  // Baseline before satellites
  const scrapBase = fsim.computeStaffBonuses(s).scrapMultiplier;
  const pnlBase = oem.getPnlSummary(oemState, fState, s);
  const valBase = story.computeIpoValuation(s, fState, oemState, orgState, pState);
  assert.equal(oem.getEffectiveContractPrice(192, s, "bavaria"), 192);
  assert.equal(oem.getEffectiveContractPrice(296, s, "kuroda"), 296);
  assert.equal(oem.getEffectiveContractPrice(310, s, "apex_volt"), 310);

  // Commission Stuttgart, Aichi, and Monterrey
  assert.equal(plants.commissionOrUpgradePlant(pState, "stuttgart_annex", oemState, s, fState).ok, true);
  assert.equal(plants.commissionOrUpgradePlant(pState, "aichi_lean", oemState, s, fState).ok, true);
  assert.equal(plants.commissionOrUpgradePlant(pState, "monterrey_giga", oemState, s, fState).ok, true);

  // Regional OEM margin boosts apply accurately
  assert.equal(oem.getEffectiveContractPrice(192, s, "bavaria"), Number((192 * 1.12).toFixed(2)));
  assert.equal(oem.getEffectiveContractPrice(296, s, "kuroda"), Number((296 * 1.10).toFixed(2)));
  assert.equal(oem.getEffectiveContractPrice(310, s, "apex_volt"), Number((310 * 1.12).toFixed(2)));

  // Aichi Kaizen -15% global defect transfer wires into factory_sim.js
  const bonusAfter = fsim.computeStaffBonuses(s);
  assert.equal(bonusAfter.kaizenDefectReductionPct, 15);
  assert.equal(bonusAfter.scrapMultiplier, Number((scrapBase * 0.85).toFixed(4)));

  // Live satellite output fulfills active Apex Volt PO deterministically without draining Detroit billet stock
  oemState.activeContract = {
    id: "apex_g3_mega",
    oemId: "apex_volt",
    title: "Flagship EV Smart Manifold Mega-PO",
    minGen: 3,
    skuLabel: "Gen 3 EV Smart Manifold",
    qty: 1500,
    shipped: 0,
    unitPrice: 310,
    netDays: 60,
    kaizenBonusPct: 0.05,
    minOee: 78,
    marketShareGain: 15.5,
    relGain: 32
  };
  const billetBefore = oemState.billetStock;
  const tickRes = oem.recordFactoryTick(oemState, fState, s, { shippedDelta: 0 }, 2.0);
  assert.ok(tickRes.satelliteShipped > 20, `Expected satellite units over 2.0s tick, got ${tickRes.satelliteShipped}`);
  assert.equal(tickRes.shipped, tickRes.satelliteShipped);
  assert.equal(oemState.activeContract.shipped, tickRes.satelliteShipped);
  assert.equal(oemState.billetStock, billetBefore, "Satellite production must source billet regionally without draining Detroit buffer");
  assert.ok(tickRes.revenueDelta > 0);
  assert.ok(pState.totalSatelliteUnitsShipped === tickRes.satelliteShipped);

  // P&L run-rate, Satellite OpEx, credit limit, and Founder IPO Valuation scale dramatically ($500M+)
  const pnlGlobal = oem.getPnlSummary(oemState, fState, s);
  assert.ok(pnlGlobal.monthlyRunRateUsd > pnlBase.monthlyRunRateUsd * 4, "Satellite plants must scale global monthly run rate");
  assert.ok(pnlGlobal.satelliteOpexUsd > 0, "Satellite monthly OpEx must roll into P&L");
  assert.ok(pnlGlobal.regionalLaborSavingsUsd > 0, "Monterrey -22% regional labor burden savings must be tracked");
  assert.equal(pnlGlobal.creditLimitUsd, pnlBase.creditLimitUsd + 3 * 75000);

  const valGlobal = story.computeIpoValuation(s, fState, oemState, orgState, pState);
  assert.ok(valGlobal.valuationUsd > valBase.valuationUsd, "Multi-plant network must raise IPO valuation");
  assert.ok(valGlobal.valuationUsd >= 500000000, `Expected $500M+ Founder IPO Valuation, got $${valGlobal.valuationUsd}`);
  assert.equal(valGlobal.activePlantCount, 4);
  assert.equal(valGlobal.commissionedSatelliteCount, 3);
});

test("save_state.js (version 1) round-trips global satellite plants losslessly and degrades gracefully on legacy saves", () => {
  const s = sim.startAct1(sim.createInitialState());
  s.cash = 1800000;
  s.day = 52;
  s.stage = 5;
  s.unlockedGens = [1, 2, 3];
  s.activeGen = 3;

  const fState = fsim.createStarterFactory(5);
  fsim.setProductGen(fState, 3, { manual: true });
  const oemState = oem.ensureOemState(s);
  oemState.certId = "iatf_16949";
  oemState.unlockedCerts = ["shop_cal", "iso_9001", "iatf_16949"];
  oemState.tier1MarketSharePct = 18.0;
  const orgState = org.ensureOrgState(s);
  const pState = plants.ensurePlantsState(s);

  assert.equal(plants.commissionOrUpgradePlant(pState, "stuttgart_annex", oemState, s, fState).ok, true);
  assert.equal(plants.commissionOrUpgradePlant(pState, "stuttgart_annex", oemState, s, fState).ok, true);
  assert.equal(plants.commissionOrUpgradePlant(pState, "aichi_lean", oemState, s, fState).ok, true);
  assert.equal(plants.commissionOrUpgradePlant(pState, "monterrey_giga", oemState, s, fState).ok, true);
  oem.recordFactoryTick(oemState, fState, s, { shippedDelta: 0 }, 1.5);
  pState.selectedPlantId = "aichi_lean";

  const st = story.evaluateMilestones(story.createInitialStoryState(), {
    simState: s,
    factoryState: fState,
    oemState,
    orgState,
    plantsState: pState,
    activeScene: "factory"
  }).state;

  const raw = save.serializeCampaign({
    simState: s,
    factoryState: fState,
    oemState,
    orgState,
    plantsState: pState,
    storyState: st,
    activeScene: "factory"
  });

  const parsed = JSON.parse(raw);
  assert.equal(parsed.version, save.SAVE_VERSION, "Save version must match the current save format");
  assert.ok(parsed.plants && parsed.plants.plants, "Top-level plants slot must be persisted");
  assert.equal(parsed.sim.plantsNetwork, undefined, "sim slice must strip duplicated plantsNetwork");
  assert.equal(parsed.summary.activePlantCount, 4);
  assert.equal(parsed.summary.commissionedSatelliteCount, 3);
  assert.equal(parsed.summary.satelliteUnitsPerHour, 6800);

  const loaded = save.deserializeCampaign(raw);
  assert.equal(loaded.ok, true);
  const d = loaded.data;
  assert.equal(d.plantsState.selectedPlantId, "aichi_lean");
  assert.equal(d.plantsState.plants.stuttgart_annex.tier, 2);
  assert.equal(d.plantsState.plants.aichi_lean.tier, 1);
  assert.equal(d.plantsState.plants.monterrey_giga.tier, 1);
  assert.equal(d.plantsState.totalSatelliteUnitsShipped, pState.totalSatelliteUnitsShipped);
  assert.equal(d.plantsState.totalNetworkCapexUsd, pState.totalNetworkCapexUsd);
  assert.equal(d.simState.plantsNetwork, d.plantsState, "Restored simState.plantsNetwork must share unified reference");

  // Backward compatibility: v1 campaign save without a `plants` key defaults cleanly to Detroit-only
  const legacyNoPlants = JSON.parse(raw);
  delete legacyNoPlants.plants;
  const legacyLoaded = save.deserializeCampaign(JSON.stringify(legacyNoPlants));
  assert.equal(legacyLoaded.ok, true);
  assert.equal(legacyLoaded.data.plantsState.plants.stuttgart_annex.tier, 0);
  assert.equal(legacyLoaded.data.summary.activePlantCount, 1);
});

test("Global Plants 5th tab, interactive SVG corridor map, bundling, zero narration, and strict static hygiene hold", () => {
  assert.ok(gameHtmlSrc.includes('<script src="plants_network.js"></script>'), "game.html must load plants_network.js");
  assert.ok(buildShSrc.includes("cp plants_network.js dist/plants_network.js"), "build.sh must bundle plants_network.js");
  assert.ok(oemUiSrc.includes('data-oem-tab="plants"'), "oem_ui.js must expose 5th Global Plants tab");
  assert.ok(oemUiSrc.includes("buildGlobalPlantsMapSvg"), "oem_ui.js must render interactive SVG Global Supply Network Map");
  assert.ok(oemUiSrc.includes("data-select-plant"), "SVG map pins must be clickable");
  assert.ok(oemUiSrc.includes("data-commission-plant"), "Global Plants tab must expose commissioning/upgrade buttons");
  assert.ok(factory3dSrc.includes("EPIPHANY_PLANTS_NETWORK"), "factory_3d.js must wire EPIPHANY_PLANTS_NETWORK");

  // Zero narration in plants_network.js and oem_ui.js
  assert.equal(plantsSrc.includes("playVoice"), false, "plants_network.js must never call playVoice");
  assert.equal(oemUiSrc.includes("playVoice"), false, "oem_ui.js must never call playVoice");

  // Strict hygiene: ZERO em dashes, ZERO border-left stripes, American English only
  const selfSrc = fs.readFileSync(path.join(ROOT, "tests/multi_plant_network.test.mjs"), "utf8");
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
    ["plants_network.js", plantsSrc],
    ["oem_supply.js", oemSupplySrc],
    ["oem_ui.js", oemUiSrc],
    ["factory_sim.js", factorySimSrc],
    ["factory_3d.js", factory3dSrc],
    ["story_beats.js", storySrc],
    ["save_state.js", saveSrc],
    ["game.html", gameHtmlSrc],
    ["tests/multi_plant_network.test.mjs", selfSrc]
  ];
  for (const [name, src] of targets) {
    assert.equal(src.includes("\u2014"), false, `${name} must contain ZERO em dashes`);
    assert.equal(borderLeftRe.test(src), false, `${name} must contain ZERO border-left stripes`);
    assert.equal(britRe.test(src), false, `${name} must use American English only`);
  }
});
