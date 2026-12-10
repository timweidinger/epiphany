/* Epiphany: Global Multi-Plant Manufacturing Network & Regional Expansion Engine
 * Detroit Flagship HQ + 3 Commissionable/Upgradable (Tier 1 -> Tier 3) Global Satellite Plants:
 *   1. Stuttgart Precision Annex (Germany)
 *   2. Aichi Lean Assembly Plant (Japan)
 *   3. Monterrey EV Gigaplant (Mexico)
 * Deterministic, zero-dependency, browser (window.EPIPHANY_PLANTS_NETWORK) + Node CommonJS UMD.
 */
(function (root, factory) {
  const api = factory(root);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  root.EPIPHANY_PLANTS_NETWORK = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (root) {
  "use strict";

  const NETWORK_VERSION = 1;
  const CERT_ORDER = ["shop_cal", "iso_9001", "iatf_16949", "six_sigma"];

  function getCertRank(certId) {
    const idx = CERT_ORDER.indexOf(certId || "shop_cal");
    return idx >= 0 ? idx : 0;
  }

  function getCertLabel(certId) {
    if (certId === "six_sigma") return "Six Sigma";
    if (certId === "iatf_16949") return "IATF-16949";
    if (certId === "iso_9001") return "ISO-9001";
    return "Shop Cal";
  }

  const DETROIT_HQ = {
    id: "detroit_hq",
    code: "US-DTW",
    name: "Detroit Flagship HQ",
    shortName: "Detroit HQ",
    city: "Detroit, MI",
    country: "United States",
    region: "North America",
    oemPartnerId: "meridian",
    oemPartnerName: "Meridian Auto",
    oemPartnerCity: "Detroit, MI",
    mapCoords: { x: 252, y: 124 },
    accent: "#38c98a",
    isFlagship: true,
    summary: "Flagship 3D manufacturing floor, thermal R&D lab, and North American Tier-1 launch headquarters."
  };

  const SATELLITE_PLANTS = [
    {
      id: "stuttgart_annex",
      code: "DE-STR",
      name: "Stuttgart Precision Annex",
      shortName: "Stuttgart Annex",
      city: "Stuttgart, Germany",
      country: "Germany",
      region: "Europe",
      oemPartnerId: "bavaria",
      oemPartnerName: "Bavaria Antrieb GmbH",
      oemPartnerCity: "Munich, Germany",
      mapCoords: { x: 502, y: 110 },
      accent: "#f7c774",
      isFlagship: false,
      certReq: "iso_9001",
      requiresGen3: false,
      commissionCapexUsd: 85000,
      marketShareFootprintPct: 3.5,
      upgradeShareBonusPct: [0, 0, 1.5, 2.0],
      oemMarginBoostPct: 12,
      globalDefectReductionPct: 0,
      regionalLaborBurdenReductionPct: 0,
      bonusHeadline: "+12% Bavaria Antrieb Margin | +3.5% Tier-1 Share",
      bonusBadges: [
        "+12% Bavaria Antrieb Margin",
        "+3.5% Tier-1 Share Footprint",
        "ISO-9001 Euro Corridor"
      ],
      summary: "Precision Baden-Wuerttemberg machining annex serving German powertrain OEMs with zero customs delay.",
      tiers: [
        {
          tier: 1,
          label: "Tier 1 Precision Cell",
          capexUsd: 85000,
          unitsPerHour: 900,
          baseMonthlyOpexUsd: 24000,
          effectiveMonthlyOpexUsd: 24000,
          staffCount: 42,
          linesLabel: "2x 5-Axis CNC + Inline Leak Bay"
        },
        {
          tier: 2,
          label: "Tier 2 Dual-Line Annex",
          capexUsd: 115000,
          unitsPerHour: 1800,
          baseMonthlyOpexUsd: 42000,
          effectiveMonthlyOpexUsd: 42000,
          staffCount: 78,
          linesLabel: "4x 5-Axis CNC + Robotic Palletizers"
        },
        {
          tier: 3,
          label: "Tier 3 Lights-Out Euro Hub",
          capexUsd: 170000,
          unitsPerHour: 3200,
          baseMonthlyOpexUsd: 68000,
          effectiveMonthlyOpexUsd: 68000,
          staffCount: 132,
          linesLabel: "8x Precision Cells + Zero-Defect SPC"
        }
      ]
    },
    {
      id: "aichi_lean",
      code: "JP-NGO",
      name: "Aichi Lean Assembly Plant",
      shortName: "Aichi Lean Plant",
      city: "Nagoya / Aichi, Japan",
      country: "Japan",
      region: "Asia-Pacific",
      oemPartnerId: "kuroda",
      oemPartnerName: "Kuroda Mobility Corp.",
      oemPartnerCity: "Nagoya, Japan",
      mapCoords: { x: 816, y: 144 },
      accent: "#57bce8",
      isFlagship: false,
      certReq: "iatf_16949",
      requiresGen3: false,
      commissionCapexUsd: 145000,
      marketShareFootprintPct: 4.5,
      upgradeShareBonusPct: [0, 0, 2.0, 2.5],
      oemMarginBoostPct: 10,
      globalDefectReductionPct: 15,
      regionalLaborBurdenReductionPct: 0,
      bonusHeadline: "-15% Global Defect Kaizen | +10% Kuroda Margin",
      bonusBadges: [
        "-15% Global Defect Rate Kaizen",
        "+10% Kuroda Mobility Margin",
        "+4.5% Tier-1 Share Footprint"
      ],
      summary: "Toyota-corridor Kaizen assembly hub transferring -15% defect reduction across your entire global network.",
      tiers: [
        {
          tier: 1,
          label: "Tier 1 Kaizen Pilot Line",
          capexUsd: 145000,
          unitsPerHour: 1600,
          baseMonthlyOpexUsd: 38000,
          effectiveMonthlyOpexUsd: 38000,
          staffCount: 68,
          linesLabel: "JIT Poka-Yoke Hybrid Assembly"
        },
        {
          tier: 2,
          label: "Tier 2 Dual-Cell TPS Plant",
          capexUsd: 195000,
          unitsPerHour: 3200,
          baseMonthlyOpexUsd: 66000,
          effectiveMonthlyOpexUsd: 66000,
          staffCount: 124,
          linesLabel: "Synchronized Kanban + Vision QC"
        },
        {
          tier: 3,
          label: "Tier 3 Autonomous Kaizen Hub",
          capexUsd: 285000,
          unitsPerHour: 5400,
          baseMonthlyOpexUsd: 104000,
          effectiveMonthlyOpexUsd: 104000,
          staffCount: 206,
          linesLabel: "24/7 Robotic Takt-Time Mega-Lines"
        }
      ]
    },
    {
      id: "monterrey_giga",
      code: "MX-MTY",
      name: "Monterrey EV Gigaplant",
      shortName: "Monterrey Gigaplant",
      city: "Monterrey, Mexico",
      country: "Mexico",
      region: "North America",
      oemPartnerId: "apex_volt",
      oemPartnerName: "Apex Volt Motors",
      oemPartnerCity: "Austin, TX",
      mapCoords: { x: 196, y: 188 },
      accent: "#38d8ff",
      isFlagship: false,
      certReq: "iatf_16949",
      requiresGen3: true,
      commissionCapexUsd: 240000,
      marketShareFootprintPct: 6.0,
      upgradeShareBonusPct: [0, 0, 2.5, 3.0],
      oemMarginBoostPct: 12,
      globalDefectReductionPct: 0,
      regionalLaborBurdenReductionPct: 22,
      bonusHeadline: "-22% Regional Labor Burden | +12% Apex Volt Bonus",
      bonusBadges: [
        "-22% Regional Labor Burden",
        "+12% Apex Volt Mega-Bonus",
        "+6.0% Tier-1 Share Footprint"
      ],
      summary: "High-volume USMCA EV manifold gigaplant cutting regional labor burden by 22% with direct Austin feeds.",
      tiers: [
        {
          tier: 1,
          label: "Tier 1 EV Manifold Bay",
          capexUsd: 240000,
          unitsPerHour: 3400,
          baseMonthlyOpexUsd: 78000,
          effectiveMonthlyOpexUsd: 60840,
          staffCount: 112,
          linesLabel: "High-Pressure Cast + EV Busbar Line"
        },
        {
          tier: 2,
          label: "Tier 2 Dual-Wing Gigaplant",
          capexUsd: 315000,
          unitsPerHour: 6800,
          baseMonthlyOpexUsd: 132000,
          effectiveMonthlyOpexUsd: 102960,
          staffCount: 215,
          linesLabel: "Automated Smart Manifold Transfer"
        },
        {
          tier: 3,
          label: "Tier 3 Global EV Superhub",
          capexUsd: 465000,
          unitsPerHour: 11500,
          baseMonthlyOpexUsd: 205000,
          effectiveMonthlyOpexUsd: 159900,
          staffCount: 360,
          linesLabel: "16x Lights-Out EV Thermal Mega-Lines"
        }
      ]
    }
  ];

  const OEM_HUBS = [
    {
      id: "meridian",
      name: "Meridian Auto",
      shortName: "Meridian",
      city: "Detroit, MI",
      x: 286,
      y: 114,
      accent: "#38c98a",
      primaryPlantId: "detroit_hq"
    },
    {
      id: "bavaria",
      name: "Bavaria Antrieb",
      shortName: "Bavaria",
      city: "Munich, Germany",
      x: 536,
      y: 126,
      accent: "#f7c774",
      primaryPlantId: "stuttgart_annex"
    },
    {
      id: "kuroda",
      name: "Kuroda Mobility",
      shortName: "Kuroda",
      city: "Nagoya, Japan",
      x: 846,
      y: 162,
      accent: "#57bce8",
      primaryPlantId: "aichi_lean"
    },
    {
      id: "apex_volt",
      name: "Apex Volt Motors",
      shortName: "Apex Volt",
      city: "Austin, TX",
      x: 218,
      y: 154,
      accent: "#38d8ff",
      primaryPlantId: "monterrey_giga"
    }
  ];

  const PLANT_MAP = {
    detroit_hq: DETROIT_HQ
  };
  for (let i = 0; i < SATELLITE_PLANTS.length; i++) {
    PLANT_MAP[SATELLITE_PLANTS[i].id] = SATELLITE_PLANTS[i];
  }

  function getPlantDef(plantId) {
    return PLANT_MAP[plantId] || null;
  }

  function getTierSpec(plantId, tier) {
    const def = PLANT_MAP[plantId];
    if (!def || def.isFlagship || !Array.isArray(def.tiers)) return null;
    const idx = Math.max(0, Math.min(def.tiers.length - 1, Math.round(Number(tier || 1)) - 1));
    return def.tiers[idx] || null;
  }

  function createInitialPlantsState() {
    const plants = {};
    for (let i = 0; i < SATELLITE_PLANTS.length; i++) {
      plants[SATELLITE_PLANTS[i].id] = {
        tier: 0,
        commissionedDay: null,
        shippedUnits: 0,
        totalCapexUsd: 0
      };
    }
    return {
      version: NETWORK_VERSION,
      selectedPlantId: "stuttgart_annex",
      plants: plants,
      shipCarry: 0,
      totalSatelliteUnitsShipped: 0,
      totalNetworkCapexUsd: 0,
      recentEvents: [
        "Detroit Flagship HQ online. Certify ISO-9001 to commission Stuttgart Precision Annex."
      ]
    };
  }

  function normalizePlantsState(rawState) {
    const base = createInitialPlantsState();
    if (!rawState || typeof rawState !== "object") return base;
    const plants = {};
    for (let i = 0; i < SATELLITE_PLANTS.length; i++) {
      const id = SATELLITE_PLANTS[i].id;
      const src = rawState.plants && rawState.plants[id] ? rawState.plants[id] : null;
      const tier = src ? Math.max(0, Math.min(3, Math.round(Number(src.tier || 0)))) : 0;
      plants[id] = {
        tier: tier,
        commissionedDay: tier > 0 && src && src.commissionedDay != null ? Math.max(1, Math.round(Number(src.commissionedDay))) : null,
        shippedUnits: src ? Math.max(0, Math.round(Number(src.shippedUnits || 0))) : 0,
        totalCapexUsd: src ? Math.max(0, Math.round(Number(src.totalCapexUsd || 0))) : 0
      };
    }
    const sel = rawState.selectedPlantId && PLANT_MAP[rawState.selectedPlantId]
      ? rawState.selectedPlantId
      : base.selectedPlantId;
    return {
      version: NETWORK_VERSION,
      selectedPlantId: sel,
      plants: plants,
      shipCarry: Math.max(0, Number(rawState.shipCarry || 0)),
      totalSatelliteUnitsShipped: Math.max(0, Math.round(Number(rawState.totalSatelliteUnitsShipped || 0))),
      totalNetworkCapexUsd: Math.max(0, Math.round(Number(rawState.totalNetworkCapexUsd || 0))),
      recentEvents: Array.isArray(rawState.recentEvents) && rawState.recentEvents.length > 0
        ? rawState.recentEvents.slice(0, 16)
        : base.recentEvents
    };
  }

  function ensurePlantsState(simState) {
    if (!simState || typeof simState !== "object") return createInitialPlantsState();
    if (!simState.plantsNetwork || typeof simState.plantsNetwork !== "object") {
      simState.plantsNetwork = createInitialPlantsState();
    } else {
      const norm = normalizePlantsState(simState.plantsNetwork);
      simState.plantsNetwork.version = norm.version;
      simState.plantsNetwork.selectedPlantId = norm.selectedPlantId;
      simState.plantsNetwork.plants = norm.plants;
      simState.plantsNetwork.shipCarry = norm.shipCarry;
      simState.plantsNetwork.totalSatelliteUnitsShipped = norm.totalSatelliteUnitsShipped;
      simState.plantsNetwork.totalNetworkCapexUsd = norm.totalNetworkCapexUsd;
      simState.plantsNetwork.recentEvents = norm.recentEvents;
    }
    return simState.plantsNetwork;
  }

  function pushEvent(plantsState, msg) {
    if (!plantsState.recentEvents) plantsState.recentEvents = [];
    plantsState.recentEvents.unshift(msg);
    if (plantsState.recentEvents.length > 16) plantsState.recentEvents.length = 16;
  }

  function isGen3Unlocked(simState, factoryState) {
    if (factoryState && Number(factoryState.productGen || 1) >= 3) return true;
    if (simState && Number(simState.activeGen || 1) >= 3) return true;
    if (simState && Array.isArray(simState.unlockedGens) && simState.unlockedGens.indexOf(3) !== -1) return true;
    return false;
  }

  function evaluatePlantAction(plantsState, plantId, oemState, simState, factoryState) {
    const def = getPlantDef(plantId);
    if (!def) {
      return { ok: false, action: "unknown", eligible: false, reasons: ["Plant not found."], checks: [] };
    }
    if (def.isFlagship) {
      return {
        ok: true,
        action: "flagship",
        plantDef: def,
        currentTier: Math.max(1, Number((factoryState && factoryState.stage) || (simState && simState.stage) || 2)),
        nextTier: null,
        capexUsd: 0,
        eligible: false,
        reasons: ["Detroit Flagship HQ is expanded on the 3D Factory Floor."],
        checks: []
      };
    }

    const pState = plantsState && plantsState.plants && plantsState.plants[plantId]
      ? plantsState.plants[plantId]
      : { tier: 0, commissionedDay: null, shippedUnits: 0, totalCapexUsd: 0 };
    const currentTier = Math.max(0, Math.min(3, Number(pState.tier || 0)));
    if (currentTier >= 3) {
      return {
        ok: true,
        action: "maxed",
        plantDef: def,
        currentTier: 3,
        nextTier: null,
        capexUsd: 0,
        eligible: false,
        reasons: ["Plant operating at maximum Tier 3 automation."],
        checks: [],
        currentTierSpec: getTierSpec(plantId, 3),
        nextTierSpec: null
      };
    }

    const nextTier = currentTier + 1;
    const nextSpec = getTierSpec(plantId, nextTier);
    const curSpec = currentTier > 0 ? getTierSpec(plantId, currentTier) : null;
    const capexUsd = nextSpec ? nextSpec.capexUsd : def.commissionCapexUsd;

    const curCertId = (oemState && oemState.certId) || "shop_cal";
    const reqCertRank = getCertRank(def.certReq);
    const certPassed = getCertRank(curCertId) >= reqCertRank;
    const gen3Passed = !def.requiresGen3 || isGen3Unlocked(simState, factoryState);
    const cashAvailable = simState && typeof simState.cash === "number" ? simState.cash : 0;
    const cashPassed = !simState || typeof simState.cash !== "number" || cashAvailable >= capexUsd;

    const checks = [
      {
        id: "cert",
        label: "Quality Certification",
        current: getCertLabel(curCertId),
        target: getCertLabel(def.certReq),
        passed: certPassed
      }
    ];
    if (def.requiresGen3) {
      checks.push({
        id: "gen3",
        label: "EV Product Line",
        current: gen3Passed ? "Gen 3 Unlocked" : "Gen " + Math.max(1, Number((factoryState && factoryState.productGen) || (simState && simState.activeGen) || 1)),
        target: "Gen 3 EV Smart Manifold",
        passed: gen3Passed
      });
    }
    checks.push({
      id: "capex",
      label: currentTier === 0 ? "Commission CapEx" : ("Tier " + nextTier + " Expansion CapEx"),
      current: "$" + Math.round(cashAvailable).toLocaleString("en-US"),
      target: "$" + capexUsd.toLocaleString("en-US"),
      passed: cashPassed
    });

    const reasons = [];
    if (!certPassed) reasons.push("Requires " + getCertLabel(def.certReq) + " certification");
    if (!gen3Passed) reasons.push("Requires Gen 3 EV Smart Manifold unlocked");
    if (!cashPassed) reasons.push("Requires $" + capexUsd.toLocaleString("en-US") + " CapEx");

    return {
      ok: true,
      action: currentTier === 0 ? "commission" : "upgrade",
      plantDef: def,
      currentTier: currentTier,
      nextTier: nextTier,
      capexUsd: capexUsd,
      eligible: reasons.length === 0,
      reasons: reasons,
      checks: checks,
      currentTierSpec: curSpec,
      nextTierSpec: nextSpec,
      addedUnitsPerHour: nextSpec ? (nextSpec.unitsPerHour - (curSpec ? curSpec.unitsPerHour : 0)) : 0
    };
  }

  function commissionOrUpgradePlant(plantsState, plantId, oemState, simState, factoryState) {
    const targetState = plantsState || (simState ? ensurePlantsState(simState) : null);
    if (!targetState) return { ok: false, reason: "Plants network state unavailable." };

    const check = evaluatePlantAction(targetState, plantId, oemState, simState, factoryState);
    if (!check.ok) return { ok: false, reason: check.reasons[0] || "Unknown plant." };
    if (check.action === "flagship" || check.action === "maxed") {
      return { ok: false, reason: check.reasons[0] };
    }
    if (!check.eligible) {
      return { ok: false, reason: "Blocked: " + check.reasons.join(" | "), reasons: check.reasons };
    }

    const def = check.plantDef;
    const rec = targetState.plants[plantId];
    const prevTier = rec.tier;
    const newTier = check.nextTier;
    const capexUsd = check.capexUsd;

    if (simState && typeof simState.cash === "number") {
      simState.cash = Number((simState.cash - capexUsd).toFixed(2));
    }

    rec.tier = newTier;
    if (prevTier === 0) {
      rec.commissionedDay = Math.max(1, Math.round(Number((simState && simState.day) || 1)));
    }
    rec.totalCapexUsd = Math.round((rec.totalCapexUsd || 0) + capexUsd);
    targetState.totalNetworkCapexUsd = Math.round((targetState.totalNetworkCapexUsd || 0) + capexUsd);
    targetState.selectedPlantId = plantId;

    const shareGain = prevTier === 0
      ? def.marketShareFootprintPct
      : (def.upgradeShareBonusPct && def.upgradeShareBonusPct[newTier]) || 0;
    const relGain = prevTier === 0 ? 10 : 5;

    if (oemState && typeof oemState === "object") {
      if (shareGain > 0) {
        oemState.tier1MarketSharePct = Number(Math.min(100, (oemState.tier1MarketSharePct || 0) + shareGain).toFixed(1));
      }
      if (oemState.oemRelations && def.oemPartnerId) {
        oemState.oemRelations[def.oemPartnerId] = Math.min(100, (oemState.oemRelations[def.oemPartnerId] || 0) + relGain);
      }
    }

    const spec = check.nextTierSpec;
    const verb = prevTier === 0 ? "Commissioned" : ("Upgraded to Tier " + newTier + ":");
    const logMsg = verb + " " + def.name + " (" + def.city + ") +" + check.addedUnitsPerHour.toLocaleString("en-US") +
      " u/hr, +" + shareGain.toFixed(1) + "% Tier-1 Share ($" + capexUsd.toLocaleString("en-US") + " CapEx).";
    pushEvent(targetState, logMsg);

    if (oemState && Array.isArray(oemState.recentEvents)) {
      oemState.recentEvents.unshift(logMsg);
      if (oemState.recentEvents.length > 16) oemState.recentEvents.length = 16;
    }

    return {
      ok: true,
      action: check.action,
      plantId: plantId,
      plantName: def.name,
      prevTier: prevTier,
      newTier: newTier,
      capexUsd: capexUsd,
      cashDelta: -capexUsd,
      addedUnitsPerHour: check.addedUnitsPerHour,
      totalPlantUnitsPerHour: spec ? spec.unitsPerHour : 0,
      marketShareGain: shareGain,
      relGain: relGain,
      oemMarginBoostPct: def.oemMarginBoostPct,
      globalDefectReductionPct: def.globalDefectReductionPct,
      regionalLaborBurdenReductionPct: def.regionalLaborBurdenReductionPct
    };
  }

  function getNetworkModifiers(plantsState) {
    const st = plantsState && plantsState.plants ? plantsState : null;
    let commissionedCount = 0;
    let totalTierLevels = 0;
    let satelliteUnitsPerHour = 0;
    let satelliteMonthlyOpexUsd = 0;
    let satelliteBaseOpexUsd = 0;
    let satelliteStaffCount = 0;
    let globalDefectReductionPct = 0;
    let regionalLaborBurdenReductionPct = 0;
    let marketShareFootprintTotalPct = 0;
    const onlinePlantIds = [];
    const oemMarginBoostByOem = {
      meridian: 0,
      bavaria: 0,
      kuroda: 0,
      apex_volt: 0
    };

    if (st) {
      for (let i = 0; i < SATELLITE_PLANTS.length; i++) {
        const def = SATELLITE_PLANTS[i];
        const rec = st.plants[def.id];
        const tier = rec ? Math.max(0, Math.min(3, Math.round(Number(rec.tier || 0)))) : 0;
        if (tier <= 0) continue;

        const spec = getTierSpec(def.id, tier);
        commissionedCount++;
        totalTierLevels += tier;
        onlinePlantIds.push(def.id);
        if (spec) {
          satelliteUnitsPerHour += spec.unitsPerHour;
          satelliteBaseOpexUsd += spec.baseMonthlyOpexUsd;
          satelliteMonthlyOpexUsd += spec.effectiveMonthlyOpexUsd;
          satelliteStaffCount += spec.staffCount;
        }
        if (def.oemPartnerId && def.oemMarginBoostPct > 0) {
          oemMarginBoostByOem[def.oemPartnerId] = (oemMarginBoostByOem[def.oemPartnerId] || 0) + def.oemMarginBoostPct;
        }
        if (def.globalDefectReductionPct > 0) {
          globalDefectReductionPct += def.globalDefectReductionPct;
        }
        if (def.regionalLaborBurdenReductionPct > 0) {
          regionalLaborBurdenReductionPct = Math.max(regionalLaborBurdenReductionPct, def.regionalLaborBurdenReductionPct);
        }
        marketShareFootprintTotalPct += def.marketShareFootprintPct;
        for (let t = 2; t <= tier; t++) {
          marketShareFootprintTotalPct += (def.upgradeShareBonusPct && def.upgradeShareBonusPct[t]) || 0;
        }
      }
    }

    globalDefectReductionPct = Math.min(40, globalDefectReductionPct);
    const globalDefectMult = Number((1 - globalDefectReductionPct / 100).toFixed(4));
    const regionalLaborSavingsUsd = Math.max(0, satelliteBaseOpexUsd - satelliteMonthlyOpexUsd);
    const upgradeBonusTiers = Math.max(0, totalTierLevels - commissionedCount);
    const valuationMultipleBonus = Number((commissionedCount * 0.8 + upgradeBonusTiers * 0.25).toFixed(2));

    return {
      commissionedCount: commissionedCount,
      activePlantCount: 1 + commissionedCount,
      totalSatelliteSlots: SATELLITE_PLANTS.length,
      totalTierLevels: totalTierLevels,
      onlinePlantIds: onlinePlantIds,
      satelliteUnitsPerHour: satelliteUnitsPerHour,
      satelliteBaseOpexUsd: satelliteBaseOpexUsd,
      satelliteMonthlyOpexUsd: satelliteMonthlyOpexUsd,
      regionalLaborSavingsUsd: regionalLaborSavingsUsd,
      regionalLaborBurdenReductionPct: regionalLaborBurdenReductionPct,
      satelliteStaffCount: satelliteStaffCount,
      globalDefectReductionPct: globalDefectReductionPct,
      globalDefectMult: globalDefectMult,
      oemMarginBoostByOem: oemMarginBoostByOem,
      marketShareFootprintTotalPct: Number(marketShareFootprintTotalPct.toFixed(1)),
      valuationMultipleBonus: valuationMultipleBonus
    };
  }

  function getRegionalOemMarginBoostPct(plantsState, oemId) {
    if (!oemId) return 0;
    const mods = getNetworkModifiers(plantsState);
    return mods.oemMarginBoostByOem[oemId] || 0;
  }

  function advanceSatelliteProduction(plantsState, dt) {
    if (!plantsState || !plantsState.plants) return { units: 0, byPlant: {} };
    const elapsedDt = Math.max(0, Number(dt || 0));
    const mods = getNetworkModifiers(plantsState);
    if (elapsedDt <= 0 || mods.satelliteUnitsPerHour <= 0) {
      return { units: 0, byPlant: {} };
    }

    // Matches oem_supply.js live factory time scale (1 sim sec = 1/360 hr)
    const rawTotal = (mods.satelliteUnitsPerHour / 360) * elapsedDt + Number(plantsState.shipCarry || 0);
    const produced = Math.floor(rawTotal);
    plantsState.shipCarry = Number((rawTotal - produced).toFixed(4));

    const byPlant = {};
    if (produced > 0) {
      let remaining = produced;
      for (let i = 0; i < SATELLITE_PLANTS.length; i++) {
        const def = SATELLITE_PLANTS[i];
        const rec = plantsState.plants[def.id];
        if (!rec || rec.tier <= 0) continue;
        const spec = getTierSpec(def.id, rec.tier);
        const share = spec ? (spec.unitsPerHour / mods.satelliteUnitsPerHour) : 0;
        const alloc = i === SATELLITE_PLANTS.length - 1
          ? remaining
          : Math.min(remaining, Math.max(0, Math.round(produced * share)));
        const finalAlloc = Math.min(remaining, alloc);
        if (finalAlloc > 0) {
          rec.shippedUnits = (rec.shippedUnits || 0) + finalAlloc;
          byPlant[def.id] = finalAlloc;
          remaining -= finalAlloc;
        }
      }
      if (remaining > 0 && mods.onlinePlantIds.length > 0) {
        const firstId = mods.onlinePlantIds[0];
        plantsState.plants[firstId].shippedUnits = (plantsState.plants[firstId].shippedUnits || 0) + remaining;
        byPlant[firstId] = (byPlant[firstId] || 0) + remaining;
      }
      plantsState.totalSatelliteUnitsShipped = (plantsState.totalSatelliteUnitsShipped || 0) + produced;
    }

    return { units: produced, byPlant: byPlant };
  }

  function getStoryApi() {
    if (root && root.EPIPHANY_STORY_BEATS) return root.EPIPHANY_STORY_BEATS;
    if (typeof require === "function") {
      try {
        return require("./story_beats.js");
      } catch (_) {}
    }
    return null;
  }

  function getOrgApi() {
    if (root && root.EPIPHANY_ORG_HIRING) return root.EPIPHANY_ORG_HIRING;
    if (typeof require === "function") {
      try {
        return require("./org_hiring.js");
      } catch (_) {}
    }
    return null;
  }

  function getGlobalNetworkSummary(plantsState, factoryState, oemState, simState, orgState) {
    const pState = plantsState || (simState && simState.plantsNetwork) || createInitialPlantsState();
    const mods = getNetworkModifiers(pState);
    const orgS = orgState || (simState && simState.orgHiring) || null;
    const ORG = getOrgApi();
    const orgMods = ORG && orgS ? ORG.getOrgModifiers(orgS) : null;
    const headcount = ORG && orgS ? ORG.computeOrgHeadcount(orgS, factoryState, simState) : null;

    let detroitUnitsPerHour = 0;
    if (factoryState) {
      const windowSpan = Math.min(10, Math.max(1, factoryState.simTime || 1));
      const shippedLen = Array.isArray(factoryState.shippedWindow) ? factoryState.shippedWindow.length : 0;
      detroitUnitsPerHour = Math.round((shippedLen / windowSpan) * 360);
    }
    const detroitStage = Math.max(1, Number((factoryState && factoryState.stage) || (simState && simState.stage) || 2));
    const detroitShifts = orgMods ? orgMods.activeShifts : 1;
    const detroitShiftCode = orgMods ? orgMods.shiftCode : "1-SHIFT";
    const detroitStaff = headcount ? headcount.totalHeadcount : 6;
    const globalUnitsPerHour = detroitUnitsPerHour + mods.satelliteUnitsPerHour;
    const totalNetworkStaff = detroitStaff + mods.satelliteStaffCount;

    const STORY = getStoryApi();
    let valuationWithNetworkUsd = 50000;
    let valuationDetroitOnlyUsd = 50000;
    let valuationUpliftUsd = 0;
    let valuationObj = null;
    if (STORY && typeof STORY.computeIpoValuation === "function") {
      valuationObj = STORY.computeIpoValuation(simState, factoryState, oemState, orgS, pState);
      const detroitOnlyVal = STORY.computeIpoValuation(simState, factoryState, oemState, orgS, createInitialPlantsState());
      valuationWithNetworkUsd = valuationObj.valuationUsd;
      valuationDetroitOnlyUsd = detroitOnlyVal.valuationUsd;
      valuationUpliftUsd = Math.max(0, valuationWithNetworkUsd - valuationDetroitOnlyUsd);
    }

    return {
      detroitUnitsPerHour: detroitUnitsPerHour,
      satelliteUnitsPerHour: mods.satelliteUnitsPerHour,
      globalUnitsPerHour: globalUnitsPerHour,
      detroitStage: detroitStage,
      detroitShifts: detroitShifts,
      detroitShiftCode: detroitShiftCode,
      detroitStaff: detroitStaff,
      satelliteStaffCount: mods.satelliteStaffCount,
      totalNetworkStaff: totalNetworkStaff,
      commissionedCount: mods.commissionedCount,
      activePlantCount: mods.activePlantCount,
      totalSatelliteSlots: mods.totalSatelliteSlots,
      satelliteMonthlyOpexUsd: mods.satelliteMonthlyOpexUsd,
      satelliteBaseOpexUsd: mods.satelliteBaseOpexUsd,
      regionalLaborSavingsUsd: mods.regionalLaborSavingsUsd,
      regionalLaborBurdenReductionPct: mods.regionalLaborBurdenReductionPct,
      globalDefectReductionPct: mods.globalDefectReductionPct,
      oemMarginBoostByOem: mods.oemMarginBoostByOem,
      marketShareFootprintTotalPct: mods.marketShareFootprintTotalPct,
      valuationMultipleBonus: mods.valuationMultipleBonus,
      valuationWithNetworkUsd: valuationWithNetworkUsd,
      valuationDetroitOnlyUsd: valuationDetroitOnlyUsd,
      valuationUpliftUsd: valuationUpliftUsd,
      valuation: valuationObj,
      totalSatelliteUnitsShipped: pState.totalSatelliteUnitsShipped || 0,
      totalNetworkCapexUsd: pState.totalNetworkCapexUsd || 0
    };
  }

  function serializePlantsState(plantsState) {
    return JSON.stringify(normalizePlantsState(plantsState));
  }

  function deserializePlantsState(raw) {
    try {
      const parsed = typeof raw === "string"
        ? JSON.parse(raw)
        : (raw && typeof raw === "object" ? JSON.parse(JSON.stringify(raw)) : null);
      if (!parsed || typeof parsed !== "object") return createInitialPlantsState();
      return normalizePlantsState(parsed);
    } catch (_) {
      return createInitialPlantsState();
    }
  }

  return {
    NETWORK_VERSION: NETWORK_VERSION,
    DETROIT_HQ: DETROIT_HQ,
    SATELLITE_PLANTS: SATELLITE_PLANTS,
    OEM_HUBS: OEM_HUBS,
    PLANT_MAP: PLANT_MAP,
    getPlantDef: getPlantDef,
    getTierSpec: getTierSpec,
    createInitialPlantsState: createInitialPlantsState,
    ensurePlantsState: ensurePlantsState,
    isGen3Unlocked: isGen3Unlocked,
    evaluatePlantAction: evaluatePlantAction,
    commissionOrUpgradePlant: commissionOrUpgradePlant,
    getNetworkModifiers: getNetworkModifiers,
    getRegionalOemMarginBoostPct: getRegionalOemMarginBoostPct,
    advanceSatelliteProduction: advanceSatelliteProduction,
    getGlobalNetworkSummary: getGlobalNetworkSummary,
    serializePlantsState: serializePlantsState,
    deserializePlantsState: deserializePlantsState
  };
});
