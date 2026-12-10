/* Epiphany: Rags-to-Riches Career Milestone Beats & Founder IPO Valuation Engine
 * Deterministic, zero-dependency, browser + Node UMD compatible.
 * Zero menu narration: celebration audio uses strictly leak-free WebAudio stingers.
 */
(function (root, factory) {
  const api = factory(root);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  root.EPIPHANY_STORY_BEATS = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (root) {
  "use strict";

  const STORY_VERSION = 1;

  function getPlantsApi() {
    if (root && root.EPIPHANY_PLANTS_NETWORK) return root.EPIPHANY_PLANTS_NETWORK;
    if (typeof require === "function") {
      try {
        return require("./plants_network.js");
      } catch (_) {}
    }
    return null;
  }

  function hasCert(oemState, certId) {
    if (!oemState) return false;
    if (oemState.certId === certId) return true;
    return Array.isArray(oemState.unlockedCerts) && oemState.unlockedCerts.indexOf(certId) !== -1;
  }

  function formatUsdShort(amount) {
    const n = Number(amount || 0);
    const abs = Math.abs(n);
    const sign = n < 0 ? "-" : "";
    if (abs >= 1000000000) {
      const b = abs / 1000000000;
      return sign + "$" + (b >= 10 ? Math.round(b) : b.toFixed(1)) + "B";
    }
    if (abs >= 1000000) {
      const m = abs / 1000000;
      return sign + "$" + (m >= 100 ? Math.round(m) : m >= 10 ? Math.round(m) : m.toFixed(1)) + "M";
    }
    if (abs >= 1000) {
      return sign + "$" + Math.round(abs / 1000) + "K";
    }
    return sign + "$" + Math.round(abs).toLocaleString("en-US");
  }

  function computeIpoValuation(simState, factoryState, oemState, orgState, plantsState) {
    const s = simState || {};
    const f = factoryState || null;
    const oem = oemState || (s && s.oemSupply) || null;
    const org = orgState || (s && s.orgHiring) || null;
    const plants = plantsState || (s && s.plantsNetwork) || null;
    const PLANTS = getPlantsApi();
    const plantMods = PLANTS && plants ? PLANTS.getNetworkModifiers(plants) : null;

    const founderPctRaw = s.act2 && s.act2.capTable && typeof s.act2.capTable.founderPct === "number"
      ? s.act2.capTable.founderPct
      : 100.0;
    const founderEquityPct = Math.max(1, Math.min(100, Number(founderPctRaw.toFixed(1))));

    const stage = Math.max(1, Number(s.stage || (f && f.stage) || 1));
    const activeGen = Math.max(1, Number((f && f.productGen) || s.activeGen || 1));
    const marketSharePct = oem && typeof oem.tier1MarketSharePct === "number"
      ? Number(oem.tier1MarketSharePct.toFixed(1))
      : 0.0;

    let execCount = 0;
    if (org && org.hiredByRole) {
      const keys = Object.keys(org.hiredByRole);
      for (let i = 0; i < keys.length; i++) {
        if (org.hiredByRole[keys[i]]) execCount++;
      }
    }
    const activeShifts = org && org.activeShifts ? Number(org.activeShifts) : 1;

    const hasIso = hasCert(oem, "iso_9001") || hasCert(oem, "iatf_16949") || hasCert(oem, "six_sigma");
    const hasIatf = hasCert(oem, "iatf_16949") || hasCert(oem, "six_sigma");
    const hasSixSigma = hasCert(oem, "six_sigma");

    const cash = Number(s.cash || 0);
    let totalDebt = 0;
    if (Array.isArray(s.loans)) {
      for (let i = 0; i < s.loans.length; i++) {
        totalDebt += Number(s.loans[i].balance || 0);
      }
    }
    if (oem && oem.creditDrawn) {
      totalDebt += Number(oem.creditDrawn || 0);
    }
    const netCash = cash - totalDebt;

    // Annualized revenue run-rate grounded in North American / Global Tier-1 thermal valve TAM (~$260M/yr + multi-plant global hubs)
    const genMult = activeGen >= 3 ? 1.38 : activeGen === 2 ? 1.18 : 1.0;
    const shiftMult = activeShifts >= 3 ? 1.25 : activeShifts === 2 ? 1.12 : 1.0;
    const shippedTotal = Number(s.totalShipped || 0) + Number((oem && oem.totalUnitsShipped) || 0) + Number((f && f.totalShipped) || 0);
    const satCount = plantMods ? (plantMods.commissionedCount || 0) : 0;
    const satUph = plantMods ? (plantMods.satelliteUnitsPerHour || 0) : 0;
    const satelliteAnnualizedRevUsd = satUph > 0 ? Math.round(satUph * 14000 * genMult) : 0;

    let annualizedRevUsd = 0;
    if (marketSharePct > 0) {
      annualizedRevUsd = Math.round((marketSharePct * 2400000 + shippedTotal * 140) * genMult * shiftMult) + satelliteAnnualizedRevUsd;
    } else if (shippedTotal > 0 || satelliteAnnualizedRevUsd > 0) {
      annualizedRevUsd = Math.round(Math.max(120000, shippedTotal * 145 * 24)) + satelliteAnnualizedRevUsd;
    } else if (s.dyno && s.dyno.completed) {
      annualizedRevUsd = 180000;
    } else {
      annualizedRevUsd = 45000;
    }

    // Tier-1 EBITDA margin (14% to 32%, up to 35% with multi-plant global leverage)
    let ebitdaMargin = 0.16;
    if (hasIso) ebitdaMargin += 0.02;
    if (hasIatf) ebitdaMargin += 0.03;
    if (hasSixSigma) ebitdaMargin += 0.03;
    if (activeShifts >= 3) ebitdaMargin += 0.025;
    ebitdaMargin += Math.min(0.055, execCount * 0.009);
    if (satCount > 0) {
      ebitdaMargin += satCount * 0.01;
    }
    const maxMarginCap = satCount > 0 ? 0.35 : 0.32;
    ebitdaMargin = Math.min(maxMarginCap, Number(ebitdaMargin.toFixed(3)));

    const annualizedEbitdaUsd = Math.round(annualizedRevUsd * ebitdaMargin);

    // Tier-1 industrial EV/EBITDA multiple
    let evMultiple = 4.2 + (stage - 1) * 0.75;
    if (hasIso) evMultiple += 1.0;
    if (hasIatf) evMultiple += 1.8;
    if (hasSixSigma) evMultiple += 1.4;
    if (activeShifts >= 3) evMultiple += 0.9;
    evMultiple += execCount * 0.35;
    if (marketSharePct >= 25.0) evMultiple += 2.2;
    if (plantMods && plantMods.valuationMultipleBonus > 0) {
      evMultiple += plantMods.valuationMultipleBonus;
    }
    evMultiple = Number(evMultiple.toFixed(1));

    const enterpriseValueUsd = Math.round(annualizedEbitdaUsd * evMultiple);
    const minFloor = (s.dyno && s.dyno.completed) ? 250000 : 50000;
    const valuationUsd = Math.max(minFloor, Math.round(enterpriseValueUsd + netCash));
    const founderStakeUsd = Math.round(valuationUsd * (founderEquityPct / 100));
    const shortValuation = formatUsdShort(valuationUsd);
    const founderPctLabel = Math.round(founderEquityPct) + "%";
    const badgeText = shortValuation + " Valuation | Founder Stake " + founderPctLabel;

    return {
      valuationUsd: valuationUsd,
      shortValuation: shortValuation,
      founderEquityPct: founderEquityPct,
      founderStakeUsd: founderStakeUsd,
      shortFounderStake: formatUsdShort(founderStakeUsd),
      annualizedRevUsd: annualizedRevUsd,
      satelliteAnnualizedRevUsd: satelliteAnnualizedRevUsd,
      annualizedEbitdaUsd: annualizedEbitdaUsd,
      ebitdaMarginPct: Number((ebitdaMargin * 100).toFixed(1)),
      evMultiple: evMultiple,
      marketSharePct: marketSharePct,
      activePlantCount: 1 + satCount,
      commissionedSatelliteCount: satCount,
      satelliteUnitsPerHour: satUph,
      isMarketLeader: marketSharePct >= 25.0,
      badgeText: badgeText
    };
  }

  const MILESTONES = [
    {
      id: "garage_prototype_complete",
      index: 1,
      act: "ACT 1",
      title: "Garage Prototype Complete",
      subtitle: "All 20 ThermoLock-82 components torqued to spec on the oak workbench.",
      sfx: "sfx_milestone",
      check: function (ctx) {
        const s = ctx.simState || {};
        return (Array.isArray(s.installedParts) && s.installedParts.length >= 20) ||
          !!(s.dyno && s.dyno.completed) ||
          Number(s.stage || 1) >= 2;
      }
    },
    {
      id: "thermal_eureka_82c",
      index: 2,
      act: "ACT 1",
      title: "82C Thermal Eureka",
      subtitle: "8.0 mm wax stroke verified with 0.0 sccm bypass leak and +13.4% warm-up gain.",
      sfx: "sfx_milestone",
      check: function (ctx) {
        const s = ctx.simState || {};
        return !!(s.dyno && s.dyno.completed) ||
          !!s.shippedPrototype ||
          s.phase === "manufacturing" ||
          Number(s.stage || 1) >= 2;
      }
    },
    {
      id: "first_automotive_po",
      index: 3,
      act: "ACT 1",
      title: "First Automotive PO",
      subtitle: "Signed Meridian Auto 12-unit pilot purchase order out of Detroit.",
      sfx: "sfx_milestone",
      check: function (ctx) {
        const s = ctx.simState || {};
        const oem = ctx.oemState || s.oemSupply || null;
        return s.phase === "manufacturing" ||
          !!s.activeContract ||
          (Array.isArray(s.completedContracts) && s.completedContracts.length > 0) ||
          (oem && Array.isArray(oem.completedContracts) && oem.completedContracts.length > 0) ||
          Number(s.stage || 1) >= 2;
      }
    },
    {
      id: "first_day_labor_crew",
      index: 4,
      act: "ACT 2",
      title: "First Day-Labor Crew",
      subtitle: "Hired your first morning crew from the 6:30 AM Home Supply Depot parking lot.",
      sfx: "sfx_milestone",
      check: function (ctx) {
        const s = ctx.simState || {};
        const a2 = s.act2 || null;
        if (!a2) return false;
        return (Array.isArray(a2.crew) && a2.crew.length >= 1) ||
          Number(a2.shiftCount || 0) >= 1 ||
          Number(a2.totalCrewUnits || 0) >= 1;
      }
    },
    {
      id: "seed_capital_closed",
      index: 5,
      act: "ACT 2",
      title: "Seed Capital Closed",
      subtitle: "Signed Detroit boardroom term sheet and wired growth capital to the treasury.",
      sfx: "sfx_milestone",
      check: function (ctx) {
        const s = ctx.simState || {};
        const a2 = s.act2 || null;
        if (!a2) return false;
        return (Array.isArray(a2.closedRounds) && a2.closedRounds.length >= 1) ||
          !!(a2.capTable && Number(a2.capTable.totalRaisedUsd || 0) > 0);
      }
    },
    {
      id: "tier1_factory_lease",
      index: 6,
      act: "ACT 3",
      title: "Tier-1 Factory Lease",
      subtitle: "Opened your first industrial machine shop floor for automated production.",
      sfx: "sfx_milestone",
      check: function (ctx) {
        const s = ctx.simState || {};
        const a2 = s.act2 || null;
        return Number(s.stage || 1) >= 2 ||
          !!(a2 && a2.act3FactoryLeaseSigned) ||
          ctx.activeScene === "factory" ||
          !!(ctx.factoryState && Number(ctx.factoryState.stage || 0) >= 2);
      }
    },
    {
      id: "iatf_24_7_ops",
      index: 7,
      act: "ACT 4",
      title: "IATF-16949 & 24/7 Operations",
      subtitle: "Automotive Tier-1 quality certification paired with full 3-shift 24/7 staffing.",
      sfx: "sfx_milestone",
      check: function (ctx) {
        const s = ctx.simState || {};
        const oem = ctx.oemState || s.oemSupply || null;
        const org = ctx.orgState || s.orgHiring || null;
        const certified = hasCert(oem, "iatf_16949") || hasCert(oem, "six_sigma");
        const threeShift = !!(org && Number(org.activeShifts || 1) >= 3);
        return certified && threeShift;
      }
    },
    {
      id: "global_tier1_market_leader",
      index: 8,
      act: "ACT 5",
      title: "Global Tier-1 Market Leader (25%+ Share)",
      subtitle: "Captured 25%+ Tier-1 OEM share from a 450 sq ft garage to IPO readiness.",
      sfx: "sfx_ipo_fanfare",
      isIpoMilestone: true,
      check: function (ctx) {
        const s = ctx.simState || {};
        const oem = ctx.oemState || s.oemSupply || null;
        return !!(oem && Number(oem.tier1MarketSharePct || 0) >= 25.0);
      }
    }
  ];

  const MILESTONE_MAP = {};
  for (let i = 0; i < MILESTONES.length; i++) {
    MILESTONE_MAP[MILESTONES[i].id] = MILESTONES[i];
  }

  function createInitialStoryState() {
    return {
      version: STORY_VERSION,
      unlocked: {},
      unlockOrder: [],
      peakValuationUsd: 50000
    };
  }

  function ensureStoryState(storyState) {
    if (!storyState || typeof storyState !== "object") {
      return createInitialStoryState();
    }
    const base = createInitialStoryState();
    const unlocked = {};
    if (storyState.unlocked && typeof storyState.unlocked === "object") {
      const keys = Object.keys(storyState.unlocked);
      for (let i = 0; i < keys.length; i++) {
        const id = keys[i];
        if (MILESTONE_MAP[id] && storyState.unlocked[id]) {
          const entry = storyState.unlocked[id];
          unlocked[id] = {
            id: id,
            day: Number(entry.day || 1),
            unlockedAt: typeof entry.unlockedAt === "string" ? entry.unlockedAt : new Date().toISOString(),
            valuationUsd: Number(entry.valuationUsd || 0),
            valuationBadge: typeof entry.valuationBadge === "string" ? entry.valuationBadge : ""
          };
        }
      }
    }
    const order = [];
    if (Array.isArray(storyState.unlockOrder)) {
      for (let i = 0; i < storyState.unlockOrder.length; i++) {
        const id = storyState.unlockOrder[i];
        if (unlocked[id] && order.indexOf(id) === -1) order.push(id);
      }
    }
    const uKeys = Object.keys(unlocked);
    for (let i = 0; i < uKeys.length; i++) {
      if (order.indexOf(uKeys[i]) === -1) order.push(uKeys[i]);
    }
    return {
      version: STORY_VERSION,
      unlocked: unlocked,
      unlockOrder: order,
      peakValuationUsd: Math.max(base.peakValuationUsd, Number(storyState.peakValuationUsd || 0))
    };
  }

  function evaluateMilestones(storyState, ctx) {
    const prev = ensureStoryState(storyState);
    const context = ctx || {};
    const simState = context.simState || {};
    const oemState = context.oemState || simState.oemSupply || null;
    const orgState = context.orgState || simState.orgHiring || null;
    const plantsState = context.plantsState || simState.plantsNetwork || null;
    const factoryState = context.factoryState || null;
    const valuation = computeIpoValuation(simState, factoryState, oemState, orgState, plantsState);

    const next = {
      version: STORY_VERSION,
      unlocked: Object.assign({}, prev.unlocked),
      unlockOrder: prev.unlockOrder.slice(),
      peakValuationUsd: Math.max(prev.peakValuationUsd, valuation.valuationUsd)
    };

    const newlyUnlocked = [];
    const nowIso = context.nowIso || new Date().toISOString();
    const curDay = Math.max(1, Number(simState.day || 1));

    for (let i = 0; i < MILESTONES.length; i++) {
      const m = MILESTONES[i];
      if (next.unlocked[m.id]) continue;
      let met = false;
      try {
        met = !!m.check({
          simState: simState,
          factoryState: factoryState,
          oemState: oemState,
          orgState: orgState,
          activeScene: context.activeScene || "garage"
        });
      } catch (_) {
        met = false;
      }
      if (met) {
        const record = {
          id: m.id,
          day: curDay,
          unlockedAt: nowIso,
          valuationUsd: valuation.valuationUsd,
          valuationBadge: m.isIpoMilestone ? valuation.badgeText : ""
        };
        next.unlocked[m.id] = record;
        next.unlockOrder.push(m.id);
        newlyUnlocked.push({
          id: m.id,
          index: m.index,
          act: m.act,
          title: m.title,
          subtitle: m.subtitle,
          sfx: m.sfx,
          isIpoMilestone: !!m.isIpoMilestone,
          day: curDay,
          valuation: valuation,
          valuationBadge: m.isIpoMilestone ? valuation.badgeText : ""
        });
      }
    }

    return {
      state: next,
      newlyUnlocked: newlyUnlocked,
      unlockedCount: next.unlockOrder.length,
      totalCount: MILESTONES.length,
      valuation: valuation
    };
  }

  function getMilestoneStatuses(storyState) {
    const st = ensureStoryState(storyState);
    return MILESTONES.map(function (m) {
      const rec = st.unlocked[m.id] || null;
      return {
        id: m.id,
        index: m.index,
        act: m.act,
        title: m.title,
        subtitle: m.subtitle,
        isIpoMilestone: !!m.isIpoMilestone,
        unlocked: !!rec,
        day: rec ? rec.day : null,
        unlockedAt: rec ? rec.unlockedAt : null,
        valuationBadge: rec ? rec.valuationBadge : ""
      };
    });
  }

  function serializeStoryState(storyState) {
    return JSON.stringify(ensureStoryState(storyState));
  }

  function deserializeStoryState(raw) {
    try {
      const parsed = typeof raw === "string" ? JSON.parse(raw) : raw;
      if (!parsed || typeof parsed !== "object") return createInitialStoryState();
      return ensureStoryState(parsed);
    } catch (_) {
      return createInitialStoryState();
    }
  }

  return {
    STORY_VERSION: STORY_VERSION,
    MILESTONES: MILESTONES,
    MILESTONE_MAP: MILESTONE_MAP,
    formatUsdShort: formatUsdShort,
    computeIpoValuation: computeIpoValuation,
    createInitialStoryState: createInitialStoryState,
    ensureStoryState: ensureStoryState,
    evaluateMilestones: evaluateMilestones,
    getMilestoneStatuses: getMilestoneStatuses,
    serializeStoryState: serializeStoryState,
    deserializeStoryState: deserializeStoryState
  };
});
