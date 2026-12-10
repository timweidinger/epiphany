/* Epiphany: Full Cross-Act Campaign Save / Auto-Save / Resume Persistence Engine
 * Serializes and restores sim.js (+ Act 2), factory_sim.js, oem_supply.js, org_hiring.js, plants_network.js, and story_beats.js.
 * UMD compatible for both Browser and Node unit tests.
 */
(function (root, factory) {
  let deps = {};
  if (typeof module === "object" && module.exports) {
    deps = {
      sim: require("./sim.js"),
      factorySim: require("./factory_sim.js"),
      oemSupply: require("./oem_supply.js"),
      orgHiring: require("./org_hiring.js"),
      plantsNetwork: require("./plants_network.js"),
      storyBeats: require("./story_beats.js")
    };
  }
  const api = factory(root, deps);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  root.EPIPHANY_SAVE = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (root, nodeDeps) {
  "use strict";

  const SAVE_KEY = "epiphany_save_v1";
  // Version 2 added the game clock, shipment records and deadline state. Version 1 saves still load:
  // sim.js loadState migrates and repairs them. The storage key keeps its name so old saves are found.
  const SAVE_VERSION = 2;
  const SUPPORTED_VERSIONS = [1, 2];
  const FORMAT_ID = "epiphany_campaign_v1";
  const VALID_SCENES = ["garage", "depot_lot", "pitch_room", "factory"];

  function getSim() { return nodeDeps.sim || root.EPIPHANY_SIM || null; }
  function getFsim() { return nodeDeps.factorySim || root.EPIPHANY_FACTORY_SIM || null; }
  function getOem() { return nodeDeps.oemSupply || root.EPIPHANY_OEM_SUPPLY || null; }
  function getOrg() { return nodeDeps.orgHiring || root.EPIPHANY_ORG_HIRING || null; }
  function getPlants() { return nodeDeps.plantsNetwork || root.EPIPHANY_PLANTS_NETWORK || null; }
  function getStory() { return nodeDeps.storyBeats || root.EPIPHANY_STORY_BEATS || null; }

  function sanitizeScene(sceneName) {
    const SIM = getSim();
    if (SIM && SIM.getActsUnlocked && SIM.getActsUnlocked() < 2) return "garage";
    return VALID_SCENES.indexOf(sceneName) !== -1 ? sceneName : "garage";
  }

  function safeClone(obj) {
    return JSON.parse(JSON.stringify(obj));
  }

  function getStageName(stageNum) {
    const SIM = getSim();
    const idx = Math.max(0, Math.min(4, Math.round(Number(stageNum || 1)) - 1));
    if (SIM && Array.isArray(SIM.FACTORY_STAGES) && SIM.FACTORY_STAGES[idx]) {
      return SIM.FACTORY_STAGES[idx].stage;
    }
    const fallback = [
      "Stage 1: Solo Inventor Garage",
      "Stage 2: Light Machine Shop",
      "Stage 3: ISO 9001 Pilot Plant",
      "Stage 4: IATF 16949 Tier-1 Factory",
      "Stage 5: Global Multi-Plant Tier-1"
    ];
    return fallback[idx] || fallback[0];
  }

  function countHiredExecs(orgState) {
    if (!orgState || !orgState.hiredByRole) return 0;
    const keys = Object.keys(orgState.hiredByRole);
    let n = 0;
    for (let i = 0; i < keys.length; i++) {
      if (orgState.hiredByRole[keys[i]]) n++;
    }
    return n;
  }

  function buildSummary(opts) {
    const o = opts || {};
    const s = o.simState || {};
    const f = o.factoryState || null;
    const oem = o.oemState || s.oemSupply || null;
    const org = o.orgState || s.orgHiring || null;
    const plants = o.plantsState || s.plantsNetwork || null;
    const story = o.storyState || null;
    const STORY = getStory();
    const ORG = getOrg();
    const PLANTS = getPlants();
    const plantMods = PLANTS && plants ? PLANTS.getNetworkModifiers(plants) : null;

    const stage = Math.max(1, Number(s.stage || (f && f.stage) || 1));
    const marketSharePct = oem && typeof oem.tier1MarketSharePct === "number"
      ? Number(oem.tier1MarketSharePct.toFixed(1))
      : 0.0;
    const activeShifts = org && org.activeShifts ? Number(org.activeShifts) : 1;
    const execCount = countHiredExecs(org);
    const execTotal = ORG && Array.isArray(ORG.ORG_ROLES) ? ORG.ORG_ROLES.length : 6;
    const machineCount = f && Array.isArray(f.machineIds) ? f.machineIds.length : 0;
    const factoryUnits = f ? Number(f.totalShipped || 0) : 0;
    const FSIM = getFsim();
    const hmStats = f && FSIM && typeof FSIM.getFactoryHeatmapStats === "function"
      ? FSIM.getFactoryHeatmapStats(f)
      : null;
    const avgMachineHealth = hmStats ? hmStats.avgHealth : 100;
    const wornMachineCount = hmStats ? hmStats.wornCount : 0;
    const milestoneCount = story && Array.isArray(story.unlockOrder) ? story.unlockOrder.length : 0;
    const milestoneTotal = STORY && Array.isArray(STORY.MILESTONES) ? STORY.MILESTONES.length : 8;
    const valuation = STORY ? STORY.computeIpoValuation(s, f, oem, org, plants) : {
      valuationUsd: 50000,
      founderEquityPct: 100,
      badgeText: "$50K Valuation | Founder Stake 100%",
      isMarketLeader: false
    };

    return {
      day: Math.max(1, Number(s.day || 1)),
      cash: Number(Number(s.cash || 0).toFixed(2)),
      stage: stage,
      stageName: getStageName(stage),
      phase: s.phase || "explore_garage",
      activeScene: sanitizeScene(o.activeScene),
      marketSharePct: marketSharePct,
      activeShifts: activeShifts,
      execCount: execCount,
      execTotal: execTotal,
      activePlantCount: plantMods ? plantMods.activePlantCount : 1,
      commissionedSatelliteCount: plantMods ? plantMods.commissionedCount : 0,
      satelliteUnitsPerHour: plantMods ? plantMods.satelliteUnitsPerHour : 0,
      machineCount: machineCount,
      factoryUnits: factoryUnits,
      avgMachineHealth: avgMachineHealth,
      wornMachineCount: wornMachineCount,
      milestoneCount: milestoneCount,
      milestoneTotal: milestoneTotal,
      valuationUsd: valuation.valuationUsd,
      founderEquityPct: valuation.founderEquityPct,
      valuationBadge: valuation.badgeText,
      isMarketLeader: !!valuation.isMarketLeader
    };
  }

  function createSavePayload(opts) {
    const o = opts || {};
    const SIM = getSim();
    const FSIM = getFsim();
    const OEM = getOem();
    const ORG = getOrg();
    const PLANTS = getPlants();
    const STORY = getStory();

    if (!o.simState || typeof o.simState !== "object") {
      throw new Error("simState is required to create a campaign save payload.");
    }

    const oemSource = o.oemState || o.simState.oemSupply || (OEM ? OEM.createInitialOemState() : null);
    const orgSource = o.orgState || o.simState.orgHiring || (ORG ? ORG.createInitialOrgState() : null);
    const plantsSource = o.plantsState || o.simState.plantsNetwork || (PLANTS ? PLANTS.createInitialPlantsState() : null);
    const storySource = o.storyState || (STORY ? STORY.createInitialStoryState() : { version: 1, unlocked: {}, unlockOrder: [], peakValuationUsd: 50000 });

    // Strip embedded oemSupply / orgHiring / plantsNetwork from the sim slice so each module owns its clean canonical slot
    const simClean = safeClone(o.simState);
    delete simClean.oemSupply;
    delete simClean.orgHiring;
    delete simClean.plantsNetwork;

    const simPayload = SIM ? JSON.parse(SIM.serializeState(simClean)) : simClean;
    const factoryPayload = o.factoryState && FSIM ? JSON.parse(FSIM.serializeFactory(o.factoryState)) : null;
    const oemPayload = oemSource && OEM ? JSON.parse(OEM.serializeOemState(oemSource)) : (oemSource ? safeClone(oemSource) : null);
    const orgPayload = orgSource && ORG ? JSON.parse(ORG.serializeOrgState(orgSource)) : (orgSource ? safeClone(orgSource) : null);
    const plantsPayload = plantsSource && PLANTS ? JSON.parse(PLANTS.serializePlantsState(plantsSource)) : (plantsSource ? safeClone(plantsSource) : null);
    const storyPayload = STORY ? JSON.parse(STORY.serializeStoryState(storySource)) : safeClone(storySource);

    const activeScene = sanitizeScene(o.activeScene);
    const savedAt = o.savedAt || new Date().toISOString();
    const summary = buildSummary({
      simState: o.simState,
      factoryState: o.factoryState || null,
      oemState: oemSource,
      orgState: orgSource,
      plantsState: plantsSource,
      storyState: storySource,
      activeScene: activeScene
    });

    return {
      version: SAVE_VERSION,
      format: FORMAT_ID,
      savedAt: savedAt,
      activeScene: activeScene,
      summary: summary,
      sim: simPayload,
      factory: factoryPayload,
      oem: oemPayload,
      org: orgPayload,
      plants: plantsPayload,
      story: storyPayload
    };
  }

  function serializeCampaign(opts) {
    return JSON.stringify(createSavePayload(opts));
  }

  function deserializeCampaign(raw) {
    const SIM = getSim();
    const FSIM = getFsim();
    const OEM = getOem();
    const ORG = getOrg();
    const PLANTS = getPlants();
    const STORY = getStory();

    if (!raw) {
      return { ok: false, error: "Empty save data.", data: null };
    }

    let parsed = null;
    try {
      parsed = typeof raw === "string" ? JSON.parse(raw) : raw;
    } catch (_) {
      return { ok: false, error: "Corrupted JSON save file.", data: null };
    }

    if (!parsed || typeof parsed !== "object") {
      return { ok: false, error: "Save payload must be a JSON object.", data: null };
    }

    // Support seamless upgrade of legacy flat sim.js saves (version 1 with installedParts at top level)
    if (SUPPORTED_VERSIONS.indexOf(parsed.version) !== -1 && Array.isArray(parsed.installedParts) && !parsed.sim) {
      const legacyLoad = SIM ? SIM.loadState(parsed) : { state: safeClone(parsed), repairs: [] };
      const legacySim = legacyLoad.state;
      if (!legacySim) {
        return { ok: false, error: "Invalid legacy sim save state.", data: null };
      }
      const oemRestored = OEM ? OEM.deserializeOemState(legacySim.oemSupply || null) : (legacySim.oemSupply || null);
      const orgRestored = ORG ? ORG.deserializeOrgState(legacySim.orgHiring || null) : (legacySim.orgHiring || null);
      const plantsRestored = PLANTS ? PLANTS.deserializePlantsState(legacySim.plantsNetwork || null) : (legacySim.plantsNetwork || null);
      if (oemRestored) legacySim.oemSupply = oemRestored;
      if (orgRestored) legacySim.orgHiring = orgRestored;
      if (plantsRestored) legacySim.plantsNetwork = plantsRestored;

      let storyRestored = STORY ? STORY.createInitialStoryState() : { version: 1, unlocked: {}, unlockOrder: [], peakValuationUsd: 50000 };
      if (STORY) {
        storyRestored = STORY.evaluateMilestones(storyRestored, {
          simState: legacySim,
          factoryState: null,
          oemState: oemRestored,
          orgState: orgRestored,
          plantsState: plantsRestored,
          activeScene: "garage"
        }).state;
      }

      const summary = buildSummary({
        simState: legacySim,
        factoryState: null,
        oemState: oemRestored,
        orgState: orgRestored,
        plantsState: plantsRestored,
        storyState: storyRestored,
        activeScene: "garage"
      });

      return {
        ok: true,
        upgradedLegacy: true,
        fromVersion: parsed.version,
        repairs: legacyLoad.repairs,
        data: {
          version: SAVE_VERSION,
          savedAt: new Date().toISOString(),
          activeScene: "garage",
          summary: summary,
          simState: legacySim,
          factoryState: null,
          oemState: oemRestored,
          orgState: orgRestored,
          plantsState: plantsRestored,
          storyState: storyRestored
        }
      };
    }

    if (SUPPORTED_VERSIONS.indexOf(parsed.version) === -1 || !parsed.sim || typeof parsed.sim !== "object") {
      return { ok: false, error: "Unsupported or incomplete campaign save format.", data: null };
    }

    const simLoad = SIM ? SIM.loadState(parsed.sim) : { state: safeClone(parsed.sim), repairs: [] };
    const simRestored = simLoad.state;
    const repairs = simLoad.repairs.slice();
    if (!simRestored) {
      return { ok: false, error: "Campaign sim state failed validation.", data: null };
    }

    const oemRestored = OEM
      ? (parsed.oem ? OEM.deserializeOemState(parsed.oem) : OEM.createInitialOemState())
      : (parsed.oem ? safeClone(parsed.oem) : null);
    const orgRestored = ORG
      ? (parsed.org ? ORG.deserializeOrgState(parsed.org) : ORG.createInitialOrgState())
      : (parsed.org ? safeClone(parsed.org) : null);
    const plantsRestored = PLANTS
      ? (parsed.plants ? PLANTS.deserializePlantsState(parsed.plants) : PLANTS.createInitialPlantsState())
      : (parsed.plants ? safeClone(parsed.plants) : null);

    // Re-attach canonical module states onto simState so all engines read unified references
    if (oemRestored) simRestored.oemSupply = oemRestored;
    if (orgRestored) simRestored.orgHiring = orgRestored;
    if (plantsRestored) simRestored.plantsNetwork = plantsRestored;

    let factoryRestored = null;
    if (parsed.factory && FSIM) {
      factoryRestored = FSIM.deserializeFactory(parsed.factory, simRestored);
      if (!factoryRestored) {
        repairs.push("The saved factory layout was damaged, so the floor restarts from the starter layout.");
      }
    }

    const storyRestored = STORY
      ? STORY.deserializeStoryState(parsed.story || null)
      : (parsed.story ? safeClone(parsed.story) : { version: 1, unlocked: {}, unlockOrder: [], peakValuationUsd: 50000 });

    const activeScene = sanitizeScene(parsed.activeScene);
    const summary = buildSummary({
      simState: simRestored,
      factoryState: factoryRestored,
      oemState: oemRestored,
      orgState: orgRestored,
      plantsState: plantsRestored,
      storyState: storyRestored,
      activeScene: activeScene
    });

    return {
      ok: true,
      upgradedLegacy: false,
      fromVersion: parsed.version,
      repairs: repairs,
      data: {
        version: SAVE_VERSION,
        savedAt: typeof parsed.savedAt === "string" ? parsed.savedAt : new Date().toISOString(),
        activeScene: activeScene,
        summary: summary,
        simState: simRestored,
        factoryState: factoryRestored,
        oemState: oemRestored,
        orgState: orgRestored,
        plantsState: plantsRestored,
        storyState: storyRestored
      }
    };
  }

  function resolveStorage(customStorage) {
    if (customStorage) return customStorage;
    try {
      if (typeof localStorage !== "undefined") return localStorage;
    } catch (_) {}
    return null;
  }

  function saveToStorage(opts, customStorage) {
    const store = resolveStorage(customStorage);
    if (!store) return { ok: false, error: "Storage unavailable." };
    try {
      const payload = createSavePayload(opts);
      const raw = JSON.stringify(payload);
      store.setItem(SAVE_KEY, raw);
      return { ok: true, savedAt: payload.savedAt, summary: payload.summary, bytes: raw.length };
    } catch (err) {
      return { ok: false, error: err && err.message ? err.message : "Failed to persist save." };
    }
  }

  function loadFromStorage(customStorage) {
    const store = resolveStorage(customStorage);
    if (!store) return { ok: false, error: "Storage unavailable.", data: null };
    try {
      const raw = store.getItem(SAVE_KEY);
      if (!raw) return { ok: false, error: "No saved run found.", data: null };
      return deserializeCampaign(raw);
    } catch (_) {
      return { ok: false, error: "Failed to read storage.", data: null };
    }
  }

  function peekStorageSummary(customStorage) {
    const res = loadFromStorage(customStorage);
    if (!res.ok || !res.data) return null;
    return {
      savedAt: res.data.savedAt,
      activeScene: res.data.activeScene,
      summary: res.data.summary,
      phase: res.data.simState.phase
    };
  }

  function clearStorage(customStorage) {
    const store = resolveStorage(customStorage);
    if (!store) return false;
    try {
      store.removeItem(SAVE_KEY);
      return true;
    } catch (_) {
      return false;
    }
  }

  function createAutoSaver(getSnapshotFn, opts) {
    const o = opts || {};
    const debounceMs = typeof o.debounceMs === "number" ? o.debounceMs : 320;
    const customStorage = o.storage || null;
    const onSaved = typeof o.onSaved === "function" ? o.onSaved : function () {};
    let timer = null;
    let lastSavedAt = null;
    let saveCount = 0;

    function flush() {
      if (timer) {
        clearTimeout(timer);
        timer = null;
      }
      const snap = typeof getSnapshotFn === "function" ? getSnapshotFn() : null;
      if (!snap || !snap.simState || snap.simState.phase === "title") {
        return { ok: false, skipped: true };
      }
      const res = saveToStorage(snap, customStorage);
      if (res.ok) {
        lastSavedAt = res.savedAt;
        saveCount++;
        onSaved(res);
      }
      return res;
    }

    function schedule() {
      if (timer) clearTimeout(timer);
      timer = setTimeout(function () {
        timer = null;
        flush();
      }, debounceMs);
    }

    function cancel() {
      if (timer) {
        clearTimeout(timer);
        timer = null;
      }
    }

    return {
      schedule: schedule,
      flush: flush,
      cancel: cancel,
      getLastSavedAt: function () { return lastSavedAt; },
      getSaveCount: function () { return saveCount; }
    };
  }

  return {
    SAVE_KEY: SAVE_KEY,
    SAVE_VERSION: SAVE_VERSION,
    FORMAT_ID: FORMAT_ID,
    VALID_SCENES: VALID_SCENES,
    buildSummary: buildSummary,
    createSavePayload: createSavePayload,
    serializeCampaign: serializeCampaign,
    deserializeCampaign: deserializeCampaign,
    saveToStorage: saveToStorage,
    loadFromStorage: loadFromStorage,
    peekStorageSummary: peekStorageSummary,
    clearStorage: clearStorage,
    createAutoSaver: createAutoSaver
  };
});
