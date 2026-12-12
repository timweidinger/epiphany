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
const act2 = require("../act2_hustle.js");
const fsim = require("../factory_sim.js");
const oem = require("../oem_supply.js");
const org = require("../org_hiring.js");
const story = require("../story_beats.js");
const save = require("../save_state.js");

function makeMemoryStorage() {
  const map = new Map();
  return {
    getItem(k) { return map.has(k) ? map.get(k) : null; },
    setItem(k, v) { map.set(k, String(v)); },
    removeItem(k) { map.delete(k); },
    size() { return map.size; }
  };
}

test("Full cross-act campaign save/load round-trips sim, Act 2, factory_sim, oem_supply, org_hiring, and story_beats losslessly", () => {
  // Progress Act 1 -> Act 2 -> Act 3+
  let s = sim.startAct1(sim.createInitialState());
  for (let i = 1; i <= 20; i++) {
    s = sim.installPart(s, i, 12.0).state;
  }
  s = sim.completeDynoNow(s).state;
  s = sim.packAndShipPrototype(s).state;
  s = sim.sleepAndWake(s).state;
  s = sim.answerPhone(s).state;
  s = sim.acceptPilotPO(s).state;

  // Act 2: Hire 2 day-laborers, ship units, close Seed round, unlock Act 3 lease
  s = act2.depotPool(s, 77).state;
  const c1 = s.act2.dailyPool.find((c) => c.id === "carlos_m");
  const c2 = s.act2.dailyPool.find((c) => c.id === "devon_r");
  s = act2.negotiateWorker(s, c1.id, c1.askRate + 4).state;
  s = act2.negotiateWorker(s, c2.id, c2.askRate + 4).state;
  s = sim.orderKits(s, 12).state;
  s.finishedUnits += 12;
  s.totalBuilt += 12;
  s = sim.shipFinishedBatch(s, 12).state;

  s = act2.startPitch(s, "great_lakes_angels").state;
  const inv = act2.INVESTORS.find((x) => x.id === "great_lakes_angels");
  while (s.act2.pitchSession && s.act2.pitchSession.status === "grilling") {
    const q = inv.questions[s.act2.pitchSession.roundIndex];
    const m = act2.buildPitchMetrics(s);
    let bestIdx = 0;
    let bestScore = -999;
    q.options.forEach((opt, idx) => {
      const sc = opt.kind === "metric_proof"
        ? (Number(m[opt.metricKey] || 0) >= opt.threshold ? opt.passDelta : opt.failDelta)
        : (opt.delta || 0);
      if (sc > bestScore) { bestScore = sc; bestIdx = idx; }
    });
    s = act2.answerQuestion(s, bestIdx).state;
  }
  s = act2.closeRound(s).state;
  s = act2.unlockAct3FactoryLease(s).state;

  // Act 3+: Expand to Stage 4, place & upgrade machines, set manual Gen 2, hire 4 execs, activate 3-Shift, certify IATF, push 26.8% share
  s.cash = 920000;
  s.day = 34;
  s.stage = 4;

  const fState = fsim.createStarterFactory(2);
  fsim.expandFactoryGrid(fState, 4);
  fsim.setProductGen(fState, 2, { manual: true });
  let placedTile = null;
  for (let z = 1; z < fState.height - 1 && !placedTile; z++) {
    for (let x = 1; x < fState.width - 1 && !placedTile; x++) {
      if (!fsim.getMachineAt(fState, x, z)) placedTile = { x, z };
    }
  }
  const placed = fsim.placeMachine(fState, "cnc_mill", placedTile.x, placedTile.z, 2, { free: true, tier: 3 });
  assert.equal(placed.ok, true);
  fState.totalShipped = 412;

  const orgState = org.ensureOrgState(s);
  for (let i = 0; i < 4; i++) {
    const role = org.ORG_ROLES[i];
    const cand = role.candidates[1];
    assert.equal(org.hireCandidate(orgState, role.id, cand.id, s).ok, true);
  }
  assert.equal(org.activateShiftTier(orgState, 2, s).ok, true);
  assert.equal(org.activateShiftTier(orgState, 3, s).ok, true);

  const oemState = oem.ensureOemState(s);
  oemState.certId = "iatf_16949";
  oemState.unlockedCerts = ["shop_cal", "iso_9001", "iatf_16949"];
  oemState.supplierId = "tier1_mill";
  oemState.billetStock = 640;
  oemState.creditDrawn = 45000;
  oemState.tier1MarketSharePct = 26.8;
  oemState.totalUnitsShipped = 520;

  let st = story.createInitialStoryState();
  const evalRes = story.evaluateMilestones(st, {
    simState: s,
    factoryState: fState,
    oemState,
    orgState,
    activeScene: "factory"
  });
  st = evalRes.state;
  assert.equal(evalRes.unlockedCount, 8, "All 8 career milestones should unlock");

  // Round-trip via JSON serialization AND mock localStorage
  const store = makeMemoryStorage();
  const saved = save.saveToStorage({
    simState: s,
    factoryState: fState,
    oemState,
    orgState,
    storyState: st,
    activeScene: "factory"
  }, store);
  assert.equal(saved.ok, true);
  assert.ok(saved.bytes > 500);

  const preview = save.peekStorageSummary(store);
  assert.ok(preview);
  assert.equal(preview.activeScene, "factory");
  assert.equal(preview.summary.day, 34);
  assert.equal(preview.summary.stage, 4);
  assert.equal(preview.summary.marketSharePct, 26.8);
  assert.equal(preview.summary.milestoneCount, 8);
  assert.equal(preview.summary.isMarketLeader, true);

  const loaded = save.loadFromStorage(store);
  assert.equal(loaded.ok, true);
  assert.equal(loaded.upgradedLegacy, false);
  const d = loaded.data;

  // Verify sim + Act 2 fidelity
  assert.equal(d.simState.cash, s.cash);
  assert.equal(d.simState.day, 34);
  assert.equal(d.simState.stage, 4);
  assert.equal(d.simState.installedParts.length, 20);
  assert.equal(d.simState.dyno.completed, true);
  assert.equal(d.simState.act2.crew.length, 2);
  assert.equal(d.simState.act2.closedRounds.length, 1);
  assert.equal(d.simState.act2.act3FactoryLeaseSigned, true);
  assert.equal(d.simState.act2.capTable.founderPct, s.act2.capTable.founderPct);

  // Verify factory_sim fidelity (including productGenManual so syncProductGenFromSim will NOT drift back to Gen 1!)
  assert.equal(d.factoryState.stage, 4);
  assert.equal(d.factoryState.productGen, 2);
  assert.equal(d.factoryState.productGenManual, true);
  fsim.syncProductGenFromSim(d.factoryState, d.simState);
  assert.equal(d.factoryState.productGen, 2, "Manual Gen 2 must survive syncProductGenFromSim after reload");
  assert.equal(d.factoryState.machineIds.length, fState.machineIds.length);
  const restoredCnc = fsim.getMachineAt(d.factoryState, placedTile.x, placedTile.z);
  assert.ok(restoredCnc);
  assert.equal(restoredCnc.type, "cnc_mill");
  assert.equal(restoredCnc.dir, 2);
  assert.equal(restoredCnc.tier, 3);
  assert.equal(d.factoryState.totalShipped, 412);

  // Verify oem_supply fidelity & unified attachment on simState
  assert.strictEqual(d.simState.oemSupply, d.oemState);
  assert.equal(d.oemState.certId, "iatf_16949");
  assert.equal(d.oemState.supplierId, "tier1_mill");
  assert.equal(d.oemState.billetStock, 640);
  assert.equal(d.oemState.creditDrawn, 45000);
  assert.equal(d.oemState.tier1MarketSharePct, 26.8);
  assert.ok(d.oemState.activeContract);
  assert.equal(d.oemState.activeContract.id, oemState.activeContract.id);

  // Verify org_hiring fidelity & 3-shift staffing
  assert.strictEqual(d.simState.orgHiring, d.orgState);
  assert.equal(d.orgState.activeShifts, 3);
  assert.equal(d.orgState.unlockedShifts, 3);
  assert.equal(Object.values(d.orgState.hiredByRole).filter(Boolean).length, 4);
  assert.ok(d.factoryState.workerAssignments.length >= 10, "3-shift workers must be computed immediately on deserialize");

  // Verify story_beats fidelity
  assert.equal(d.storyState.unlockOrder.length, 8);
  const reEval = story.evaluateMilestones(d.storyState, {
    simState: d.simState,
    factoryState: d.factoryState,
    oemState: d.oemState,
    orgState: d.orgState,
    activeScene: "factory"
  });
  assert.equal(reEval.newlyUnlocked.length, 0, "Already-unlocked milestones must not re-fire after restore");

  // Verify clearStorage & autoSaver flush
  assert.equal(save.clearStorage(store), true);
  assert.equal(save.loadFromStorage(store).ok, false);

  const auto = save.createAutoSaver(() => ({
    simState: s,
    factoryState: fState,
    oemState,
    orgState,
    storyState: st,
    activeScene: "factory"
  }), { debounceMs: 50, storage: store });
  const flushRes = auto.flush();
  assert.equal(flushRes.ok, true);
  assert.equal(auto.getSaveCount(), 1);
  assert.ok(auto.getLastSavedAt());
  auto.cancel();
});

test("Corrupted JSON, invalid versions, and legacy flat sim saves degrade or upgrade gracefully without crashing", () => {
  const badInputs = [
    "",
    null,
    undefined,
    "{not valid json",
    "[]",
    JSON.stringify({ version: 99, sim: {} }),
    JSON.stringify({ version: 1, sim: { version: 1, installedParts: "bad" } })
  ];
  for (const raw of badInputs) {
    const res = save.deserializeCampaign(raw);
    assert.equal(res.ok, false, "Malformed input must fail cleanly without throwing");
    assert.equal(res.data, null);
    assert.ok(typeof res.error === "string" && res.error.length > 0);
  }

  // A damaged factory layout must not cost the player the rest of the campaign
  const damagedFactory = save.deserializeCampaign(JSON.stringify({ version: 1, sim: sim.startAct1(sim.createInitialState()), factory: { machines: "not-an-array" } }));
  assert.equal(damagedFactory.ok, true);
  assert.equal(damagedFactory.data.factoryState, null);
  assert.equal(damagedFactory.repairs.length, 1);

  // Corrupted localStorage string must return null preview cleanly
  const store = makeMemoryStorage();
  store.setItem(save.SAVE_KEY, "{truncated...");
  assert.equal(save.peekStorageSummary(store), null);
  assert.equal(save.loadFromStorage(store).ok, false);

  // Legacy flat sim.js save upgrades seamlessly into full cross-act campaign
  let legacy = sim.startAct1(sim.createInitialState());
  for (let i = 1; i <= 20; i++) legacy = sim.installPart(legacy, i, 12.0).state;
  legacy = sim.completeDynoNow(legacy).state;
  const legacyRaw = sim.serializeState(legacy);
  const upgraded = save.deserializeCampaign(legacyRaw);
  assert.equal(upgraded.ok, true);
  assert.equal(upgraded.upgradedLegacy, true);
  assert.equal(upgraded.data.simState.installedParts.length, 20);
  assert.equal(upgraded.data.simState.dyno.completed, true);
  assert.ok(upgraded.data.storyState.unlocked.garage_prototype_complete);
  assert.ok(upgraded.data.storyState.unlocked.thermal_eureka_82c);
});

test("All 8 rags-to-riches milestones trigger in order and Founder IPO Valuation scales accurately", () => {
  assert.equal(story.MILESTONES.length, 8);
  let st = story.createInitialStoryState();
  let s = sim.startAct1(sim.createInitialState());

  // 0 milestones at start
  let r = story.evaluateMilestones(st, { simState: s, activeScene: "garage" });
  st = r.state;
  assert.equal(r.unlockedCount, 0);
  const earlyVal = r.valuation.valuationUsd;

  // Milestone 1: Garage Prototype Complete (20/20 parts)
  for (let i = 1; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;
  r = story.evaluateMilestones(st, { simState: s, activeScene: "garage" });
  st = r.state;
  assert.deepEqual(r.newlyUnlocked.map((m) => m.id), ["garage_prototype_complete"]);

  // Milestone 2: 82C Thermal Eureka
  s = sim.completeDynoNow(s).state;
  r = story.evaluateMilestones(st, { simState: s, activeScene: "garage" });
  st = r.state;
  assert.deepEqual(r.newlyUnlocked.map((m) => m.id), ["thermal_eureka_82c"]);

  // Milestone 3: First Automotive PO
  s = sim.packAndShipPrototype(s).state;
  s = sim.sleepAndWake(s).state;
  s = sim.answerPhone(s).state;
  s = sim.acceptPilotPO(s).state;
  r = story.evaluateMilestones(st, { simState: s, activeScene: "garage" });
  st = r.state;
  assert.deepEqual(r.newlyUnlocked.map((m) => m.id), ["first_automotive_po"]);

  // Milestone 4: First Day-Labor Crew
  s = act2.depotPool(s, 11).state;
  const cand = s.act2.dailyPool[0];
  s = act2.negotiateWorker(s, cand.id, cand.askRate + 5).state;
  r = story.evaluateMilestones(st, { simState: s, activeScene: "depot_lot" });
  st = r.state;
  assert.deepEqual(r.newlyUnlocked.map((m) => m.id), ["first_day_labor_crew"]);

  // Milestone 5: Seed Capital Closed
  s.act2.closedRounds.push({ investorId: "great_lakes_angels", checkSize: 150000, equityPct: 12 });
  s.act2.capTable.founderPct = 88.0;
  s.act2.capTable.totalRaisedUsd = 150000;
  r = story.evaluateMilestones(st, { simState: s, activeScene: "pitch_room" });
  st = r.state;
  assert.deepEqual(r.newlyUnlocked.map((m) => m.id), ["seed_capital_closed"]);

  // Milestone 6: Tier-1 Factory Lease
  s.stage = 2;
  const f = fsim.createStarterFactory(2);
  r = story.evaluateMilestones(st, { simState: s, factoryState: f, activeScene: "factory" });
  st = r.state;
  assert.deepEqual(r.newlyUnlocked.map((m) => m.id), ["tier1_factory_lease"]);

  // Milestone 7: IATF-16949 & 24/7 Operations (requires BOTH IATF cert AND 3-shift!)
  const oemState = oem.ensureOemState(s);
  const orgState = org.ensureOrgState(s);
  oemState.certId = "iatf_16949";
  oemState.unlockedCerts.push("iso_9001", "iatf_16949");
  // Still 1-shift -> must NOT unlock yet
  r = story.evaluateMilestones(st, { simState: s, factoryState: f, oemState, orgState, activeScene: "factory" });
  st = r.state;
  assert.equal(r.newlyUnlocked.length, 0, "IATF without 3-shift must not unlock Milestone 7");

  orgState.activeShifts = 3;
  orgState.unlockedShifts = 3;
  r = story.evaluateMilestones(st, { simState: s, factoryState: f, oemState, orgState, activeScene: "factory" });
  st = r.state;
  assert.deepEqual(r.newlyUnlocked.map((m) => m.id), ["iatf_24_7_ops"]);

  // Milestone 8: Global Tier-1 Market Leader (25%+ Share) + IPO Valuation Badge
  oemState.tier1MarketSharePct = 27.5;
  s.stage = 4;
  s.cash = 600000;
  r = story.evaluateMilestones(st, { simState: s, factoryState: f, oemState, orgState, activeScene: "factory" });
  st = r.state;
  assert.deepEqual(r.newlyUnlocked.map((m) => m.id), ["global_tier1_market_leader"]);
  assert.equal(r.unlockedCount, 8);
  assert.equal(r.newlyUnlocked[0].isIpoMilestone, true);
  assert.equal(r.newlyUnlocked[0].sfx, "sfx_ipo_fanfare");
  assert.match(r.newlyUnlocked[0].valuationBadge, /^\$\d+(?:\.\d+)?[MB] Valuation \| Founder Stake 88%$/);
  assert.ok(r.valuation.valuationUsd > earlyVal * 100, "IPO valuation must scale dramatically from Day 1 garage");
  assert.equal(r.valuation.founderEquityPct, 88.0);
  assert.equal(r.valuation.founderStakeUsd, Math.round(r.valuation.valuationUsd * 0.88));
});

test("Strict static hygiene holds across all save/story/updated files (zero em dashes, zero border-left, American English, zero menu narration)", () => {
  const files = [
    "save_state.js",
    "story_beats.js",
    "sim.js",
    "factory_sim.js",
    "oem_supply.js",
    "org_hiring.js",
    "factory_3d.js",
    "game.html"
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

  // Zero menu narration in save_state.js, story_beats.js, and factory_3d.js
  for (const rel of ["save_state.js", "story_beats.js", "factory_3d.js"]) {
    const src = fs.readFileSync(path.join(ROOT, rel), "utf8");
    assert.equal(src.includes("playVoice"), false, `${rel} must NEVER trigger menu narration`);
  }

  // Wiring checks in game.html and build.sh
  const gameHtml = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
  const buildSh = fs.readFileSync(path.join(ROOT, "build.sh"), "utf8");
  assert.ok(gameHtml.includes('src="story_beats.js"'), "game.html must load story_beats.js");
  assert.ok(gameHtml.includes('src="save_state.js"'), "game.html must load save_state.js");
  assert.ok(gameHtml.includes('id="resumeRunBanner"'), "game.html must render Title Resume Saved Run banner");
  assert.ok(gameHtml.includes('id="saveCareerDrawer"'), "game.html must render Save & Career drawer");
  assert.ok(gameHtml.includes('id="milestoneToastHost"'), "game.html must render non-blocking Milestone toast host");
  assert.ok(gameHtml.includes('"sfx_milestone"'), "AudioMgr must synthesize leak-free milestone stinger");
  assert.ok(gameHtml.includes('"sfx_ipo_fanfare"'), "AudioMgr must synthesize leak-free IPO fanfare");
  assert.ok(buildSh.includes("dist/story_beats.js"), "build.sh must copy story_beats.js into dist/");
  assert.ok(buildSh.includes("dist/save_state.js"), "build.sh must copy save_state.js into dist/");
});

test("restoreCampaignData resumes unpaused, boots act1rt for discovery, and avoids garage ambience during prologue", () => {
  const gameHtml = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
  const start = gameHtml.indexOf("function restoreCampaignData(data, opts)");
  const end = gameHtml.indexOf("function resetCampaignRun()", start);
  assert.ok(start > 0 && end > start, "restoreCampaignData must exist");
  const body = gameHtml.slice(start, end);

  assert.ok(body.includes("fpPausedByEsc = false") && body.includes("fpSettingsOpen = false"), "clears pause flags on resume");
  assert.ok(body.includes('document.body.classList.remove("fpPaused", "fpSettingsOpen")'), "removes fpPaused/fpSettingsOpen body classes on resume");
  assert.ok(body.includes("FP.requestLook()"), "requests look on live resume so PAUSED modal never slams over reloaded saves");
  assert.ok(body.includes("if (act1Enabled && state.phase !== \"prologue\")") && body.includes("act1WantsBegin = true") && body.includes("if (act1rt) act1rt.begin()"), "restarts act1 discovery runtime on resumed saves");
  assert.ok(body.includes('if (SPATIAL_AUDIO && state.phase !== "prologue")'), "guards garage spatial audio during prologue resume");
  assert.ok(body.includes('if (state.phase === "prologue")') && body.indexOf("a_garage_morning") > body.indexOf('if (state.phase === "prologue")'), "does not play garage ambience when resuming prologue");
  assert.ok(gameHtml.includes("body.epi-loading #fpSettings { display: none !important; }"), "loading screen always hides #fpSettings");
});

test("Act 1 Complete plays a verified audio clip in public/audio/index.json and PROLOGUE_NOTICES match 3D plant signs", () => {
  const gameHtml = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
  const audioIdx = JSON.parse(fs.readFileSync(path.join(ROOT, "public/audio/index.json"), "utf8"));
  const clips = audioIdx.clips || audioIdx;

  assert.equal(gameHtml.includes('"v_act1_end"'), false, "missing v_act1_end audio ID must be removed");
  assert.ok(gameHtml.includes('AudioMgr.playVoice("n_close"'), "Act 1 ending uses verified n_close clip");
  assert.ok(clips.n_close && clips.n_close.file, "n_close exists in public/audio/index.json");
  assert.ok(fs.existsSync(path.join(ROOT, "public/audio", clips.n_close.file)), "n_close audio file exists on disk");

  const act1Story = require("../act1_story.js");
  const n = act1Story.PROLOGUE_NOTICES;
  assert.ok(n.entrance_safety.early.includes("212 days without a lost-time injury"), "entrance safety notice matches 212 days sign");
  assert.ok(n.entrance_safety.leave.includes("212 days without a lost-time injury"), "leave safety notice matches 212 days sign");
  assert.ok(n.floor_safety.includes("212 days without a lost-time injury"), "floor safety notice matches 212 days sign");
  assert.ok(n.floor_board.press.includes("LINE 4 / 1ST SHIFT: Shift target 9,600 brackets (1,200/hr)."), "floor board notice matches 9,600 target sign");
  const allText = JSON.stringify(n);
  assert.equal(allText.includes("420 brackets"), false, "stale 420 brackets copy removed");
  assert.equal(allText.includes("Still nothing written about nine o'clock"), false, "stale nine o'clock copy removed");
  assert.equal(allText.includes("312"), false, "stale 312 days copy removed");
});
