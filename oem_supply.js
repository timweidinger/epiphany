/* Epiphany: Act 3+ Tier-1 OEM Contracts, Raw-Material Supply Chain,
 * IATF-16949 Quality Audits, Revolving Credit, and Live P&L Engine.
 * Browser (window.EPIPHANY_OEM_SUPPLY) + Node CommonJS compatible.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  root.EPIPHANY_OEM_SUPPLY = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const CERT_ORDER = ["shop_cal", "iso_9001", "iatf_16949", "six_sigma"];

  const CERTIFICATIONS = [
    {
      id: "shop_cal",
      rank: 0,
      name: "Shop Calibration",
      short: "Shop Cal",
      auditFee: 0,
      creditBonus: 0,
      summary: "Baseline torque wrench and caliper calibration for pilot runs.",
      reqs: {
        prevCert: null,
        minOee: 0,
        minLeakTesters: 0,
        maxDefectPct: 5.0,
        minRoboticsTier: 1
      }
    },
    {
      id: "iso_9001",
      rank: 1,
      name: "ISO-9001 Quality System",
      short: "ISO-9001",
      auditFee: 4500,
      creditBonus: 35000,
      summary: "Documented process control unlocking European Tier-1 performance contracts.",
      reqs: {
        prevCert: "shop_cal",
        minOee: 50,
        minLeakTesters: 1,
        maxDefectPct: 2.5,
        minRoboticsTier: 2
      }
    },
    {
      id: "iatf_16949",
      rank: 2,
      name: "IATF-16949 Automotive Tier-1",
      short: "IATF-16949",
      auditFee: 16000,
      creditBonus: 90000,
      summary: "Full automotive SPC, inline leak inspection, and PPAP Level 3 approval.",
      reqs: {
        prevCert: "iso_9001",
        minOee: 70,
        minLeakTesters: 2,
        maxDefectPct: 1.5,
        minRoboticsTier: 3
      }
    },
    {
      id: "six_sigma",
      rank: 3,
      name: "Six Sigma Zero-Defect Plant",
      short: "Six Sigma",
      auditFee: 42000,
      creditBonus: 150000,
      summary: "Sub-1% scrap lights-out automation for multi-plant EV mega-contracts.",
      reqs: {
        prevCert: "iatf_16949",
        minOee: 82,
        minLeakTesters: 4,
        maxDefectPct: 0.9,
        minRoboticsTier: 4
      }
    }
  ];

  const CERT_MAP = {};
  for (let i = 0; i < CERTIFICATIONS.length; i++) {
    CERT_MAP[CERTIFICATIONS[i].id] = CERTIFICATIONS[i];
  }

  const GEN_BASE_COGS = {
    1: 46, // Gen 1 ThermoLock-82
    2: 63, // Gen 2 Dual-Stage Pro
    3: 97  // Gen 3 EV Smart Manifold
  };

  const GEN_SPOT_ASP = {
    1: 118,
    2: 175,
    3: 285
  };

  const OEMS = [
    {
      id: "meridian",
      name: "Meridian Auto",
      hq: "Detroit, MI",
      region: "North America",
      contact: "Arthur Vance, VP Powertrain",
      accent: "#38c98a",
      initialRel: 34,
      tagline: "Detroit fleet & SUV thermal valve launch partner."
    },
    {
      id: "bavaria",
      name: "Bavaria Antrieb GmbH",
      hq: "Munich, Germany",
      region: "Europe",
      contact: "Dr. Lukas Brenner, Quality Lead",
      accent: "#f7c774",
      initialRel: 18,
      tagline: "Precision European powertrain supplier demanding strict ISO-9001 tolerances."
    },
    {
      id: "kuroda",
      name: "Kuroda Mobility Corp.",
      hq: "Nagoya, Japan",
      region: "Asia-Pacific",
      contact: "Kenji Sato, Chief Production Eng.",
      accent: "#57bce8",
      initialRel: 12,
      tagline: "High-volume hybrid and EV maker rewarding Kaizen OEE excellence."
    },
    {
      id: "apex_volt",
      name: "Apex Volt Motors",
      hq: "Austin, TX",
      region: "Global EV",
      contact: "Maya Lin, Head of Thermal Supply",
      accent: "#38d8ff",
      initialRel: 8,
      tagline: "Flagship EV leader awarding multi-thousand unit Gen 3 manifold contracts."
    }
  ];

  const OEM_CONTRACTS = [
    {
      id: "meridian_g1_fleet",
      oemId: "meridian",
      title: "ThermoLock-82 Fleet Allocation",
      minGen: 1,
      skuLabel: "Gen 1 ThermoLock-82",
      qty: 180,
      unitPrice: 132,
      netDays: 30,
      certReq: "shop_cal",
      minOee: 0,
      maxDefectPct: 2.5,
      leakTesterReq: false,
      kaizenBonusPct: 0,
      marketShareGain: 2.6,
      relGain: 14,
      desc: "Starter Detroit regional fleet order with Net-30 terms and <2.5% defect cap."
    },
    {
      id: "meridian_g2_suv",
      oemId: "meridian",
      title: "Dual-Stage Pro SUV Platform",
      minGen: 2,
      skuLabel: "Gen 2 Dual-Stage Pro",
      qty: 420,
      unitPrice: 178,
      netDays: 30,
      certReq: "shop_cal",
      minOee: 50,
      maxDefectPct: 2.2,
      leakTesterReq: true,
      kaizenBonusPct: 0,
      marketShareGain: 4.2,
      relGain: 18,
      desc: "Mid-volume Gen 2 thermal valve series for North American truck and SUV lines."
    },
    {
      id: "bavaria_g2_precision",
      oemId: "bavaria",
      title: "Alpine Precision Manifold PO",
      minGen: 2,
      skuLabel: "Gen 2 Dual-Stage Pro",
      qty: 520,
      unitPrice: 192,
      netDays: 45,
      certReq: "iso_9001",
      minOee: 50,
      maxDefectPct: 1.2,
      leakTesterReq: true,
      kaizenBonusPct: 0,
      marketShareGain: 5.8,
      relGain: 20,
      desc: "Munich precision performance award requiring ISO-9001 and <1.2% defect rate."
    },
    {
      id: "kuroda_g2_hybrid",
      oemId: "kuroda",
      title: "Nagoya Hybrid Kaizen Series",
      minGen: 2,
      skuLabel: "Gen 2 Dual-Stage Pro",
      qty: 750,
      unitPrice: 206,
      netDays: 45,
      certReq: "iatf_16949",
      minOee: 70,
      maxDefectPct: 1.1,
      leakTesterReq: true,
      kaizenBonusPct: 0.08,
      marketShareGain: 7.5,
      relGain: 24,
      desc: "IATF-16949 hybrid allocation with +8% Kaizen bonus when plant OEE exceeds 75%."
    },
    {
      id: "kuroda_g3_ev",
      oemId: "kuroda",
      title: "Kuroda Next-Gen EV Thermal Supply",
      minGen: 3,
      skuLabel: "Gen 3 EV Smart Manifold",
      qty: 1100,
      unitPrice: 296,
      netDays: 60,
      certReq: "iatf_16949",
      minOee: 72,
      maxDefectPct: 1.0,
      leakTesterReq: true,
      kaizenBonusPct: 0.10,
      marketShareGain: 9.2,
      relGain: 26,
      desc: "High-volume EV manifold run with +10% Kaizen yield bonus above 77% OEE."
    },
    {
      id: "apex_g3_mega",
      oemId: "apex_volt",
      title: "Flagship EV Smart Manifold Mega-PO",
      minGen: 3,
      skuLabel: "Gen 3 EV Smart Manifold",
      qty: 1500,
      unitPrice: 310,
      netDays: 60,
      certReq: "iatf_16949",
      minOee: 78,
      maxDefectPct: 0.9,
      leakTesterReq: true,
      kaizenBonusPct: 0.05,
      marketShareGain: 15.5,
      relGain: 32,
      desc: "Austin flagship EV mega-contract at $310/unit pushing Tier-1 Market Share past 25%."
    }
  ];

  const SUPPLIERS = [
    {
      id: "spot_market",
      name: "Spot Market Distributors",
      material: "6061-T6 Bar Stock & Wax Pellets",
      terms: "COD (Immediate)",
      cogsDiscount: 0.0,
      setupFee: 0,
      bufferMax: 450,
      replenishLot: 200,
      reliabilityPct: 82,
      minShipped: 0,
      certReq: "shop_cal",
      desc: "Flexible local metal distributors with zero retainer but full spot pricing."
    },
    {
      id: "great_lakes_mill",
      name: "Great Lakes Mill Net-15",
      material: "Certified 6061-T6 Extruded Billet",
      terms: "Net-15 Mill Contract",
      cogsDiscount: 0.18,
      setupFee: 4500,
      bufferMax: 1200,
      replenishLot: 400,
      reliabilityPct: 91,
      minShipped: 40,
      certReq: "shop_cal",
      desc: "Dedicated Midwest extrusion mill schedule cutting unit COGS by 18%."
    },
    {
      id: "direct_smelter",
      name: "Direct Smelter Allocation",
      material: "Primary Alloy Billet & Spec Wax",
      terms: "Net-30 Tier-1 Allocation",
      cogsDiscount: 0.32,
      setupFee: 16000,
      bufferMax: 3000,
      replenishLot: 800,
      reliabilityPct: 97,
      minShipped: 150,
      certReq: "iso_9001",
      desc: "Direct smelter tonnage allocation cutting raw material COGS by 32%."
    }
  ];

  const SUPPLY_SHOCKS = [
    {
      id: "aluminum_tariff_surge",
      title: "Aluminum Tariff Surge (+22% Billet Surcharge)",
      severity: "high",
      cogsPenaltyPct: 0.22,
      summary: "Import duties on raw 6061-T6 billet spiked spot mill quotes overnight.",
      options: [
        {
          id: "expedite_air",
          label: "Lock Domestic Spot Lot",
          costUsd: 3200,
          stockDelta: 220,
          cogsOverridePenalty: 0,
          outcome: "Locked domestic billet reserve (+220 stock) and eliminated tariff surcharge."
        },
        {
          id: "draw_safety_stock",
          label: "Draw Safety Stock (-140)",
          costUsd: 0,
          stockDelta: -140,
          cogsOverridePenalty: 0,
          outcome: "Absorbed tariff spike cleanly by drawing 140 units from safety stock."
        },
        {
          id: "renegotiate",
          label: "Renegotiate Indexed Surcharge",
          costUsd: 1600,
          stockDelta: 0,
          cogsOverridePenalty: 0,
          outcome: "Brokered indexed scrap-credit clause and canceled the mill surcharge."
        }
      ]
    },
    {
      id: "customs_port_hold",
      title: "Customs Port Hold (Wax Pellet Container Delayed)",
      severity: "medium",
      cogsPenaltyPct: 0.16,
      summary: "Precision 82C paraffin wax pellets are held for customs inspection at port.",
      options: [
        {
          id: "expedite_air",
          label: "Expedite Air Freight",
          costUsd: 3800,
          stockDelta: 250,
          cogsOverridePenalty: 0,
          outcome: "Chartered overnight air freight (+250 kits) with zero line stoppage."
        },
        {
          id: "draw_safety_stock",
          label: "Draw Reserve Buffer (-150)",
          costUsd: 0,
          stockDelta: -150,
          cogsOverridePenalty: 0,
          outcome: "Bridged customs hold using 150 units of bonded plant safety stock."
        },
        {
          id: "renegotiate",
          label: "Priority Broker Clearance",
          costUsd: 1850,
          stockDelta: 60,
          cogsOverridePenalty: 0,
          outcome: "Cleared bonded manifest in 12 hours and restored inbound flow."
        }
      ]
    },
    {
      id: "sensor_chip_allocation",
      title: "EV Thermal Sensor Chip Allocation Crunch",
      severity: "high",
      cogsPenaltyPct: 0.19,
      summary: "Tier-2 semiconductor fabs tightened quarterly NTC/Hall sensor wafer allocation.",
      options: [
        {
          id: "expedite_air",
          label: "Broker Air-Lift Reel",
          costUsd: 4800,
          stockDelta: 280,
          cogsOverridePenalty: 0,
          outcome: "Secured spot sensor reels (+280 kits) and protected OEM delivery score."
        },
        {
          id: "draw_safety_stock",
          label: "Draw Bonded Buffer (-170)",
          costUsd: 0,
          stockDelta: -170,
          cogsOverridePenalty: 0,
          outcome: "Pulled 170 matched sensor assemblies from safety stock to keep lines running."
        },
        {
          id: "renegotiate",
          label: "Qualify Dual-Source Wafer",
          costUsd: 2400,
          stockDelta: 40,
          cogsOverridePenalty: 0,
          outcome: "Signed dual-source supply addendum and normalized unit COGS."
        }
      ]
    }
  ];

  function getCertRank(certId) {
    const idx = CERT_ORDER.indexOf(certId || "shop_cal");
    return idx >= 0 ? idx : 0;
  }

  function getSupplierById(id) {
    for (let i = 0; i < SUPPLIERS.length; i++) {
      if (SUPPLIERS[i].id === id) return SUPPLIERS[i];
    }
    return SUPPLIERS[0];
  }

  function getOemById(id) {
    for (let i = 0; i < OEMS.length; i++) {
      if (OEMS[i].id === id) return OEMS[i];
    }
    return OEMS[0];
  }

  function getContractById(id) {
    for (let i = 0; i < OEM_CONTRACTS.length; i++) {
      if (OEM_CONTRACTS[i].id === id) return OEM_CONTRACTS[i];
    }
    return null;
  }

  function getShockById(id) {
    for (let i = 0; i < SUPPLY_SHOCKS.length; i++) {
      if (SUPPLY_SHOCKS[i].id === id) return SUPPLY_SHOCKS[i];
    }
    return SUPPLY_SHOCKS[0];
  }

  function inspectFactoryMetrics(factoryState) {
    if (!factoryState) {
      return {
        stage: 2,
        productGen: 1,
        oeePct: 72.0,
        scrapRatePct: 1.4,
        unitsPerHour: 0,
        totalShipped: 0,
        leakTesterCount: 0,
        maxLeakTesterTier: 0,
        maxRoboticsTier: 1,
        machineCount: 0
      };
    }

    let oeeSum = 0;
    let oeeCount = 0;
    let totalProc = 0;
    let totalScrap = 0;
    let leakTesterCount = 0;
    let maxLeakTesterTier = 0;
    let maxRoboticsTier = 1;

    const ids = factoryState.machineIds || Object.keys(factoryState.machines || {});
    for (let i = 0; i < ids.length; i++) {
      const m = factoryState.machines[ids[i]];
      if (!m) continue;
      if (m.type === "leak_tester") {
        leakTesterCount++;
        if ((m.tier || 1) > maxLeakTesterTier) maxLeakTesterTier = m.tier || 1;
      }
      if (m.type === "assembly_cell") {
        if ((m.tier || 1) > maxRoboticsTier) maxRoboticsTier = m.tier || 1;
      }
      if (m.type !== "conveyor") {
        oeeSum += typeof m.oee === "number" ? m.oee : 0.85;
        oeeCount++;
        totalProc += m.processedCount || 0;
        totalScrap += m.scrapCount || 0;
      }
    }

    const oeePct = oeeCount > 0 ? Number(((oeeSum / oeeCount) * 100).toFixed(1)) : 0;
    const denom = totalProc + totalScrap;
    const scrapRatePct = denom > 0 ? Number(((totalScrap / denom) * 100).toFixed(2)) : 0;
    const windowSpan = Math.min(10, Math.max(1, factoryState.simTime || 1));
    const shippedLen = Array.isArray(factoryState.shippedWindow) ? factoryState.shippedWindow.length : 0;
    const unitsPerHour = Math.round((shippedLen / windowSpan) * 360);

    return {
      stage: factoryState.stage || 2,
      productGen: factoryState.productGen || 1,
      oeePct: oeePct,
      scrapRatePct: scrapRatePct,
      unitsPerHour: unitsPerHour,
      totalShipped: factoryState.totalShipped || 0,
      leakTesterCount: leakTesterCount,
      maxLeakTesterTier: maxLeakTesterTier,
      maxRoboticsTier: maxRoboticsTier,
      machineCount: ids.length
    };
  }

  function computeEffectiveUnitCogs(oemState, productGen) {
    const gen = Math.max(1, Math.min(3, Math.round(productGen || 1)));
    const base = GEN_BASE_COGS[gen] || 46;
    const sup = getSupplierById(oemState && oemState.supplierId);
    const shockMult = oemState && oemState.activeShock ? (1 + (oemState.activeShock.cogsPenaltyPct || 0)) : 1.0;
    return Number((base * (1 - sup.cogsDiscount) * shockMult).toFixed(2));
  }

  function computeCreditLimit(oemState, simState, factoryState) {
    const stage = Math.max(2, (factoryState && factoryState.stage) || (simState && simState.stage) || 2);
    const certRank = getCertRank(oemState && oemState.certId);
    let certBonus = 0;
    for (let i = 0; i <= certRank && i < CERTIFICATIONS.length; i++) {
      certBonus += CERTIFICATIONS[i].creditBonus;
    }
    return 50000 + (stage - 2) * 35000 + certBonus;
  }

  function computeCreditApr(oemState) {
    const rank = getCertRank(oemState && oemState.certId);
    if (rank >= 3) return 6.9;
    if (rank >= 2) return 7.75;
    if (rank >= 1) return 8.5;
    return 9.25;
  }

  function computeMonthlyPayrollUsd(simState, factoryState) {
    const staffCount = factoryState && Array.isArray(factoryState.workerAssignments)
      ? factoryState.workerAssignments.length
      : 6;
    const hiredObj = (simState && simState.hiredStaff) || {};
    let hiredExtra = 0;
    const keys = Object.keys(hiredObj);
    for (let i = 0; i < keys.length; i++) {
      hiredExtra += Number(hiredObj[keys[i]] || 0);
    }
    const totalStaff = Math.max(4, staffCount + hiredExtra);
    return Math.round(totalStaff * 4600);
  }

  function computeTotalDebt(oemState, simState) {
    let loanBal = 0;
    if (simState && Array.isArray(simState.loans)) {
      for (let i = 0; i < simState.loans.length; i++) {
        loanBal += Number(simState.loans[i].balance || 0);
      }
    }
    const creditBal = Number((oemState && oemState.creditDrawn) || 0);
    return Number((loanBal + creditBal).toFixed(2));
  }

  function buildSeedPnlHistory() {
    // 6 clean baseline periods so the live SVG trend chart has real historical context on frame 1
    const base = [
      { label: "P-5", units: 28, revenue: 3696, cogs: 1288, payroll: 920, debtService: 65, share: 0.6 },
      { label: "P-4", units: 36, revenue: 4752, cogs: 1656, payroll: 960, debtService: 65, share: 0.8 },
      { label: "P-3", units: 44, revenue: 5808, cogs: 2024, payroll: 1020, debtService: 70, share: 1.1 },
      { label: "P-2", units: 52, revenue: 6864, cogs: 2392, payroll: 1060, debtService: 70, share: 1.4 },
      { label: "P-1", units: 60, revenue: 7920, cogs: 2760, payroll: 1100, debtService: 75, share: 1.7 },
      { label: "P0",  units: 68, revenue: 8976, cogs: 3128, payroll: 1140, debtService: 75, share: 2.0 }
    ];
    return base.map(function (b, idx) {
      const gp = b.revenue - b.cogs;
      const ebitda = gp - b.payroll - b.debtService;
      const gm = b.revenue > 0 ? Number(((gp / b.revenue) * 100).toFixed(1)) : 0;
      return {
        period: idx + 1,
        label: b.label,
        units: b.units,
        revenue: b.revenue,
        cogs: b.cogs,
        grossProfit: gp,
        payroll: b.payroll,
        debtService: b.debtService,
        ebitda: ebitda,
        grossMarginPct: gm,
        marketSharePct: b.share
      };
    });
  }

  function createInitialOemState(opts) {
    const o = opts || {};
    const autoPo = o.autoActivateStarterPo !== false;
    const starterContract = OEM_CONTRACTS[0];
    const relations = {};
    const oemUnits = {};
    for (let i = 0; i < OEMS.length; i++) {
      relations[OEMS[i].id] = OEMS[i].initialRel;
      oemUnits[OEMS[i].id] = 0;
    }

    return {
      version: 1,
      certId: "shop_cal",
      unlockedCerts: ["shop_cal"],
      supplierId: "spot_market",
      billetStock: 360,
      activeShock: null,
      shocksResolved: 0,
      nextShockCursor: 0,
      nextShockAtShipped: 85,
      tier1MarketSharePct: 2.0,
      oemRelations: relations,
      oemShipped: oemUnits,
      activeContract: autoPo ? {
        id: starterContract.id,
        oemId: starterContract.oemId,
        title: starterContract.title,
        minGen: starterContract.minGen,
        skuLabel: starterContract.skuLabel,
        qty: starterContract.qty,
        shipped: 24,
        unitPrice: starterContract.unitPrice,
        netDays: starterContract.netDays,
        kaizenBonusPct: starterContract.kaizenBonusPct,
        minOee: starterContract.minOee,
        marketShareGain: starterContract.marketShareGain,
        relGain: starterContract.relGain
      } : null,
      completedContracts: [],
      creditDrawn: 0,
      totalUnitsShipped: 24,
      totalRevenueUsd: 3168,
      totalCogsUsd: 1104,
      totalPayrollUsd: 620,
      totalDebtServiceUsd: 75,
      periodAccrualSec: 0,
      periodUnits: 0,
      periodRevenue: 0,
      periodCogs: 0,
      periodPayroll: 0,
      periodDebtService: 0,
      pnlHistory: buildSeedPnlHistory(),
      recentEvents: [
        "Meridian Auto Regional Fleet PO active (180 units @ $132/unit, Net-30)."
      ]
    };
  }

  function ensureOemState(simState) {
    if (!simState) return createInitialOemState();
    if (!simState.oemSupply || typeof simState.oemSupply !== "object") {
      simState.oemSupply = createInitialOemState();
    }
    return simState.oemSupply;
  }

  function pushEvent(oemState, msg) {
    if (!oemState.recentEvents) oemState.recentEvents = [];
    oemState.recentEvents.unshift(msg);
    if (oemState.recentEvents.length > 16) oemState.recentEvents.length = 16;
  }

  // ===================== Quality Certification Audits =====================
  function evaluateCertificationAudit(oemState, certId, factoryState) {
    const cert = CERT_MAP[certId];
    if (!cert) return { ok: false, cert: null, alreadyCertified: false, allPassed: false, checks: [] };

    const alreadyCertified = getCertRank(oemState.certId) >= cert.rank;
    const m = inspectFactoryMetrics(factoryState);
    const reqs = cert.reqs;

    const checks = [];
    if (reqs.prevCert) {
      const prevDef = CERT_MAP[reqs.prevCert];
      const passedPrev = getCertRank(oemState.certId) >= prevDef.rank;
      checks.push({
        id: "prev_cert",
        label: "Prerequisite Certification",
        current: CERT_MAP[oemState.certId] ? CERT_MAP[oemState.certId].short : "None",
        target: prevDef.short,
        passed: passedPrev
      });
    }
    checks.push({
      id: "oee",
      label: "Live Plant OEE",
      current: m.oeePct.toFixed(1) + "%",
      target: ">= " + reqs.minOee + "%",
      passed: m.oeePct >= reqs.minOee
    });
    checks.push({
      id: "leak_testers",
      label: "Inline Leak Testers",
      current: m.leakTesterCount + " active",
      target: ">= " + reqs.minLeakTesters,
      passed: m.leakTesterCount >= reqs.minLeakTesters
    });
    checks.push({
      id: "defect",
      label: "Scrap / Defect Rate",
      current: m.scrapRatePct.toFixed(2) + "%",
      target: "<= " + reqs.maxDefectPct.toFixed(1) + "%",
      passed: m.scrapRatePct <= reqs.maxDefectPct
    });
    checks.push({
      id: "robotics",
      label: "Assembly Robotics / SPC Tier",
      current: "Tier " + m.maxRoboticsTier,
      target: ">= Tier " + reqs.minRoboticsTier,
      passed: m.maxRoboticsTier >= reqs.minRoboticsTier
    });

    const allPassed = checks.every(function (c) { return c.passed; });
    return {
      ok: true,
      cert: cert,
      alreadyCertified: alreadyCertified,
      allPassed: allPassed,
      checks: checks,
      metrics: m
    };
  }

  function runCertificationAudit(oemState, certId, factoryState, simState) {
    const evalRes = evaluateCertificationAudit(oemState, certId, factoryState);
    if (!evalRes.ok) return { ok: false, reason: "Unknown certification tier." };
    if (evalRes.alreadyCertified) {
      return { ok: false, reason: evalRes.cert.short + " is already active on this plant." };
    }
    if (!evalRes.allPassed) {
      const failed = evalRes.checks.filter(function (c) { return !c.passed; }).map(function (c) {
        return c.label + " (" + c.current + " vs " + c.target + ")";
      });
      return { ok: false, reason: "Audit failed: " + failed.join(", "), checks: evalRes.checks };
    }
    const fee = evalRes.cert.auditFee || 0;
    if (simState && typeof simState.cash === "number" && simState.cash < fee) {
      return { ok: false, reason: "Insufficient cash ($" + fee.toLocaleString() + " audit fee required)." };
    }
    if (simState && typeof simState.cash === "number") {
      simState.cash = Number((simState.cash - fee).toFixed(2));
    }
    oemState.certId = evalRes.cert.id;
    if (oemState.unlockedCerts.indexOf(evalRes.cert.id) === -1) {
      oemState.unlockedCerts.push(evalRes.cert.id);
    }
    // Certification boosts Tier-1 market credibility
    oemState.tier1MarketSharePct = Number(Math.min(100, oemState.tier1MarketSharePct + (evalRes.cert.rank === 1 ? 1.2 : evalRes.cert.rank === 2 ? 2.4 : 3.2)).toFixed(1));
    pushEvent(oemState, "Passed " + evalRes.cert.name + " plant audit (Fee: $" + fee.toLocaleString() + ").");
    return {
      ok: true,
      cert: evalRes.cert,
      fee: fee,
      cashDelta: -fee
    };
  }

  // ===================== OEM Contract Gating & Acceptance =====================
  function evaluateContractEligibility(oemState, contractId, factoryState) {
    const c = getContractById(contractId);
    if (!c) return { ok: false, eligible: false, reasons: ["Contract not found."] };

    const m = inspectFactoryMetrics(factoryState);
    const reasons = [];
    const reqCert = CERT_MAP[c.certReq] || CERTIFICATIONS[0];
    if (getCertRank(oemState.certId) < reqCert.rank) {
      reasons.push("Requires " + reqCert.short);
    }
    if (m.productGen < c.minGen) {
      reasons.push("Switch floor SKU to Gen " + c.minGen + "+");
    }
    if (m.oeePct < c.minOee) {
      reasons.push("OEE " + m.oeePct.toFixed(1) + "% < " + c.minOee + "%");
    }
    if (m.scrapRatePct > c.maxDefectPct) {
      reasons.push("Defect " + m.scrapRatePct.toFixed(2) + "% > " + c.maxDefectPct.toFixed(1) + "%");
    }
    if (c.leakTesterReq && m.leakTesterCount < 1) {
      reasons.push("Requires Leak Tester station");
    }

    return {
      ok: true,
      contract: c,
      eligible: reasons.length === 0,
      reasons: reasons,
      metrics: m
    };
  }

  function acceptContract(oemState, contractId, factoryState) {
    const check = evaluateContractEligibility(oemState, contractId, factoryState);
    if (!check.ok) return { ok: false, reason: "Unknown contract." };
    if (!check.eligible) {
      return { ok: false, reason: "Blocked: " + check.reasons.join(" | "), reasons: check.reasons };
    }
    const c = check.contract;
    const oem = getOemById(c.oemId);
    oemState.activeContract = {
      id: c.id,
      oemId: c.oemId,
      title: c.title,
      minGen: c.minGen,
      skuLabel: c.skuLabel,
      qty: c.qty,
      shipped: 0,
      unitPrice: c.unitPrice,
      netDays: c.netDays,
      kaizenBonusPct: c.kaizenBonusPct || 0,
      minOee: c.minOee || 0,
      marketShareGain: c.marketShareGain,
      relGain: c.relGain
    };
    pushEvent(oemState, "Signed " + oem.name + " PO: " + c.title + " (" + c.qty + " units @ $" + c.unitPrice + "/u).");
    return { ok: true, activeContract: oemState.activeContract };
  }

  // ===================== Raw Material Supply Chain & Disruptions =====================
  function selectSupplier(oemState, supplierId, simState) {
    const sup = getSupplierById(supplierId);
    if (!sup || sup.id !== supplierId) return { ok: false, reason: "Unknown supplier." };
    if (oemState.supplierId === sup.id) return { ok: false, reason: sup.name + " is already active." };
    const reqCert = CERT_MAP[sup.certReq] || CERTIFICATIONS[0];
    if (getCertRank(oemState.certId) < reqCert.rank) {
      return { ok: false, reason: "Requires " + reqCert.short + " certification." };
    }
    if (oemState.totalUnitsShipped < sup.minShipped) {
      return { ok: false, reason: "Requires " + sup.minShipped + "+ cumulative shipped units." };
    }
    if (simState && typeof simState.cash === "number" && simState.cash < sup.setupFee) {
      return { ok: false, reason: "Insufficient cash ($" + sup.setupFee.toLocaleString() + " retainer)." };
    }
    if (simState && typeof simState.cash === "number" && sup.setupFee > 0) {
      simState.cash = Number((simState.cash - sup.setupFee).toFixed(2));
    }
    oemState.supplierId = sup.id;
    oemState.billetStock = Math.min(sup.bufferMax, Math.max(oemState.billetStock, Math.round(sup.bufferMax * 0.65)));
    pushEvent(oemState, "Switched billet supply to " + sup.name + " (-" + Math.round(sup.cogsDiscount * 100) + "% COGS).");
    return { ok: true, supplier: sup, cashDelta: -sup.setupFee };
  }

  function replenishBilletStock(oemState, factoryState, simState, qty) {
    const sup = getSupplierById(oemState.supplierId);
    const amount = Math.max(50, Math.min(sup.bufferMax - oemState.billetStock, qty || sup.replenishLot));
    if (amount <= 0) return { ok: false, reason: "Safety stock buffer is already at maximum capacity." };
    const gen = (factoryState && factoryState.productGen) || 1;
    // Bulk restock fee is a fraction of raw material value representing safety-stock carrying deposit
    const unitCost = computeEffectiveUnitCogs(oemState, gen) * 0.28;
    const totalCost = Math.round(amount * unitCost);
    if (simState && typeof simState.cash === "number" && simState.cash < totalCost) {
      return { ok: false, reason: "Need $" + totalCost.toLocaleString() + " to replenish " + amount + " billet kits." };
    }
    if (simState && typeof simState.cash === "number") {
      simState.cash = Number((simState.cash - totalCost).toFixed(2));
    }
    oemState.billetStock = Math.min(sup.bufferMax, oemState.billetStock + amount);
    pushEvent(oemState, "Replenished +" + amount + " billet/wax kits from " + sup.name + " ($" + totalCost.toLocaleString() + ").");
    return { ok: true, added: amount, cost: totalCost, cashDelta: -totalCost };
  }

  function triggerSupplyShock(oemState, shockId) {
    if (oemState.activeShock && !shockId) return { ok: false, reason: "Supply disruption already active." };
    const template = shockId
      ? getShockById(shockId)
      : SUPPLY_SHOCKS[oemState.nextShockCursor % SUPPLY_SHOCKS.length];
    oemState.nextShockCursor = (oemState.nextShockCursor + 1) % SUPPLY_SHOCKS.length;
    oemState.activeShock = {
      id: template.id,
      title: template.title,
      severity: template.severity,
      cogsPenaltyPct: template.cogsPenaltyPct,
      summary: template.summary,
      options: template.options.map(function (op) { return Object.assign({}, op); })
    };
    pushEvent(oemState, "SUPPLY ALERT: " + template.title);
    return { ok: true, shock: oemState.activeShock };
  }

  function resolveSupplyShock(oemState, optionId, simState) {
    if (!oemState.activeShock) return { ok: false, reason: "No active supply-chain disruption." };
    const shock = oemState.activeShock;
    let chosen = null;
    for (let i = 0; i < shock.options.length; i++) {
      if (shock.options[i].id === optionId) {
        chosen = shock.options[i];
        break;
      }
    }
    if (!chosen) return { ok: false, reason: "Invalid response option." };
    if (chosen.stockDelta < 0 && oemState.billetStock < Math.abs(chosen.stockDelta)) {
      return { ok: false, reason: "Insufficient safety stock (" + Math.abs(chosen.stockDelta) + " needed, " + oemState.billetStock + " on hand)." };
    }
    if (chosen.costUsd > 0 && simState && typeof simState.cash === "number" && simState.cash < chosen.costUsd) {
      return { ok: false, reason: "Insufficient cash ($" + chosen.costUsd.toLocaleString() + " required)." };
    }
    if (chosen.costUsd > 0 && simState && typeof simState.cash === "number") {
      simState.cash = Number((simState.cash - chosen.costUsd).toFixed(2));
    }
    const sup = getSupplierById(oemState.supplierId);
    oemState.billetStock = Math.max(0, Math.min(sup.bufferMax, oemState.billetStock + chosen.stockDelta));
    oemState.activeShock = null;
    oemState.shocksResolved = (oemState.shocksResolved || 0) + 1;
    oemState.nextShockAtShipped = oemState.totalUnitsShipped + 160;
    pushEvent(oemState, chosen.outcome);
    return {
      ok: true,
      option: chosen,
      cashDelta: -chosen.costUsd,
      outcome: chosen.outcome
    };
  }

  // ===================== Revolving Credit Line =====================
  function drawCreditLine(oemState, simState, factoryState, amount) {
    const amt = Math.round(Number(amount || 0));
    if (amt <= 0) return { ok: false, reason: "Draw amount must be positive." };
    const limit = computeCreditLimit(oemState, simState, factoryState);
    const available = Math.max(0, limit - (oemState.creditDrawn || 0));
    if (amt > available) {
      return { ok: false, reason: "Exceeds available credit ($" + available.toLocaleString() + " remaining)." };
    }
    oemState.creditDrawn = Number(((oemState.creditDrawn || 0) + amt).toFixed(2));
    if (simState && typeof simState.cash === "number") {
      simState.cash = Number((simState.cash + amt).toFixed(2));
    }
    pushEvent(oemState, "Drew $" + amt.toLocaleString() + " from Revolving Credit Line.");
    return { ok: true, drawn: amt, creditDrawn: oemState.creditDrawn, cashDelta: amt };
  }

  function repayCreditLine(oemState, simState, amount) {
    const drawn = Number(oemState.creditDrawn || 0);
    if (drawn <= 0) return { ok: false, reason: "Revolving credit balance is already $0." };
    const requested = amount === "all" ? drawn : Math.round(Number(amount || 0));
    if (requested <= 0) return { ok: false, reason: "Repayment amount must be positive." };
    const pay = Math.min(drawn, requested);
    if (simState && typeof simState.cash === "number" && simState.cash < pay) {
      return { ok: false, reason: "Insufficient cash to repay $" + pay.toLocaleString() + "." };
    }
    oemState.creditDrawn = Number((drawn - pay).toFixed(2));
    if (simState && typeof simState.cash === "number") {
      simState.cash = Number((simState.cash - pay).toFixed(2));
    }
    pushEvent(oemState, "Repaid $" + pay.toLocaleString() + " on Revolving Credit Line.");
    return { ok: true, repaid: pay, creditDrawn: oemState.creditDrawn, cashDelta: -pay };
  }

  // ===================== Live Factory Tick -> OEM PO & P&L Ledger =====================
  function recordFactoryTick(oemState, factoryState, simState, stepRes, dt) {
    const shipped = (stepRes && stepRes.shippedDelta) || 0;
    const elapsedDt = Math.max(0, Number(dt || 0));
    const gen = (factoryState && factoryState.productGen) || 1;
    const m = inspectFactoryMetrics(factoryState);

    let unitAsp = GEN_SPOT_ASP[gen] || 118;
    let poActiveMatchesGen = false;
    if (oemState.activeContract && gen >= oemState.activeContract.minGen) {
      poActiveMatchesGen = true;
      unitAsp = oemState.activeContract.unitPrice;
      if (oemState.activeContract.kaizenBonusPct > 0 && m.oeePct >= (oemState.activeContract.minOee + 5)) {
        unitAsp = Number((unitAsp * (1 + oemState.activeContract.kaizenBonusPct)).toFixed(2));
      }
    }

    const unitCogs = computeEffectiveUnitCogs(oemState, gen);
    let revDelta = 0;
    let cogsDelta = 0;
    let bonusCash = 0;
    let completedContract = null;
    let shockTriggered = null;

    if (shipped > 0) {
      revDelta = Number((shipped * unitAsp).toFixed(2));
      cogsDelta = Number((shipped * unitCogs).toFixed(2));
      oemState.totalUnitsShipped += shipped;
      oemState.totalRevenueUsd = Number((oemState.totalRevenueUsd + revDelta).toFixed(2));
      oemState.totalCogsUsd = Number((oemState.totalCogsUsd + cogsDelta).toFixed(2));
      oemState.periodUnits += shipped;
      oemState.periodRevenue += revDelta;
      oemState.periodCogs += cogsDelta;

      // Consume billet safety stock and auto-replenish small buffer drops cleanly from active supplier
      const sup = getSupplierById(oemState.supplierId);
      oemState.billetStock = Math.max(0, oemState.billetStock - shipped);
      if (oemState.billetStock < Math.round(sup.bufferMax * 0.18)) {
        oemState.billetStock = Math.min(sup.bufferMax, oemState.billetStock + Math.round(sup.replenishLot * 0.5));
      }

      // Incremental market share traction from real shipped volume
      oemState.tier1MarketSharePct = Number(Math.min(100, oemState.tier1MarketSharePct + shipped * 0.004).toFixed(2));

      if (oemState.activeContract && poActiveMatchesGen) {
        const ac = oemState.activeContract;
        ac.shipped = Math.min(ac.qty, ac.shipped + shipped);
        oemState.oemShipped[ac.oemId] = (oemState.oemShipped[ac.oemId] || 0) + shipped;

        if (ac.shipped >= ac.qty) {
          const oem = getOemById(ac.oemId);
          oemState.oemRelations[ac.oemId] = Math.min(100, (oemState.oemRelations[ac.oemId] || 0) + ac.relGain);
          oemState.tier1MarketSharePct = Number(Math.min(100, oemState.tier1MarketSharePct + ac.marketShareGain).toFixed(1));
          if (ac.kaizenBonusPct > 0 && m.oeePct >= (ac.minOee + 5)) {
            bonusCash = Math.round(ac.qty * ac.unitPrice * ac.kaizenBonusPct);
            oemState.totalRevenueUsd = Number((oemState.totalRevenueUsd + bonusCash).toFixed(2));
            oemState.periodRevenue += bonusCash;
          }
          completedContract = {
            id: ac.id,
            oemId: ac.oemId,
            oemName: oem.name,
            title: ac.title,
            qty: ac.qty,
            revenueUsd: Math.round(ac.qty * ac.unitPrice + bonusCash),
            bonusCash: bonusCash,
            marketShareGain: ac.marketShareGain
          };
          oemState.completedContracts.unshift(completedContract);
          if (oemState.completedContracts.length > 24) oemState.completedContracts.length = 24;
          pushEvent(
            oemState,
            "PO COMPLETE: " + oem.name + " (" + ac.qty + " units, +" + ac.marketShareGain.toFixed(1) + "% Tier-1 Share" +
              (bonusCash > 0 ? ", +$" + bonusCash.toLocaleString() + " Kaizen bonus" : "") + ")."
          );
          oemState.activeContract = null;
        }
      }

      // Deterministic supply-chain disruption trigger on shipment milestones
      if (!oemState.activeShock && oemState.totalUnitsShipped >= (oemState.nextShockAtShipped || 85)) {
        const res = triggerSupplyShock(oemState);
        if (res.ok) shockTriggered = res.shock;
      }
    }

    // Smooth operating payroll and debt service accrual into P&L ledger
    const monthlyPayroll = computeMonthlyPayrollUsd(simState, factoryState);
    const totalDebt = computeTotalDebt(oemState, simState);
    const apr = computeCreditApr(oemState);
    const monthlyDebtService = Math.round((totalDebt * (apr / 100)) / 12);

    // 1 real-time factory minute ~ 1 operating month scaled cleanly for crisp live P&L movement
    const periodScale = elapsedDt / 60;
    const payrollTick = Number((monthlyPayroll * periodScale * 0.25).toFixed(2));
    const debtTick = Number((monthlyDebtService * periodScale * 0.25).toFixed(2));

    oemState.periodAccrualSec += elapsedDt;
    oemState.periodPayroll += payrollTick;
    oemState.periodDebtService += debtTick;
    oemState.totalPayrollUsd = Number((oemState.totalPayrollUsd + payrollTick).toFixed(2));
    oemState.totalDebtServiceUsd = Number((oemState.totalDebtServiceUsd + debtTick).toFixed(2));

    // Roll a new P&L chart period every 3.0 simulated seconds (or when >= 25 units ship in a burst)
    if (oemState.periodAccrualSec >= 3.0 || oemState.periodUnits >= 25) {
      const nextPeriod = (oemState.pnlHistory.length > 0 ? oemState.pnlHistory[oemState.pnlHistory.length - 1].period : 0) + 1;
      const rev = Math.round(oemState.periodRevenue);
      const cogs = Math.round(oemState.periodCogs);
      const pay = Math.round(oemState.periodPayroll);
      const debt = Math.round(oemState.periodDebtService);
      const gp = rev - cogs;
      const ebitda = gp - pay - debt;
      const gmPct = rev > 0 ? Number(((gp / rev) * 100).toFixed(1)) : 0;

      if (rev > 0 || oemState.periodUnits > 0) {
        oemState.pnlHistory.push({
          period: nextPeriod,
          label: "P+" + (nextPeriod - 6),
          units: oemState.periodUnits,
          revenue: rev,
          cogs: cogs,
          grossProfit: gp,
          payroll: pay,
          debtService: debt,
          ebitda: ebitda,
          grossMarginPct: gmPct,
          marketSharePct: Number(oemState.tier1MarketSharePct.toFixed(1))
        });
        if (oemState.pnlHistory.length > 18) oemState.pnlHistory.shift();
      }
      oemState.periodAccrualSec = 0;
      oemState.periodUnits = 0;
      oemState.periodRevenue = 0;
      oemState.periodCogs = 0;
      oemState.periodPayroll = 0;
      oemState.periodDebtService = 0;
    }

    const netCashDelta = Number((revDelta - cogsDelta + bonusCash).toFixed(2));
    return {
      shipped: shipped,
      revenueDelta: revDelta,
      cogsDelta: cogsDelta,
      cashDelta: netCashDelta,
      completedContract: completedContract,
      shockTriggered: shockTriggered
    };
  }

  function getPnlSummary(oemState, factoryState, simState) {
    const m = inspectFactoryMetrics(factoryState);
    const gen = m.productGen || 1;
    const unitCogs = computeEffectiveUnitCogs(oemState, gen);
    let unitAsp = GEN_SPOT_ASP[gen] || 118;
    if (oemState.activeContract && gen >= oemState.activeContract.minGen) {
      unitAsp = oemState.activeContract.unitPrice;
    }
    const unitGrossProfit = Number((unitAsp - unitCogs).toFixed(2));
    const unitGrossMarginPct = unitAsp > 0 ? Number(((unitGrossProfit / unitAsp) * 100).toFixed(1)) : 0;

    // Aggregate recent P&L window (last 6 periods)
    const hist = oemState.pnlHistory || [];
    const slice = hist.slice(-6);
    let sumRev = 0;
    let sumCogs = 0;
    let sumPay = 0;
    let sumDebt = 0;
    for (let i = 0; i < slice.length; i++) {
      sumRev += slice[i].revenue || 0;
      sumCogs += slice[i].cogs || 0;
      sumPay += slice[i].payroll || 0;
      sumDebt += slice[i].debtService || 0;
    }
    const grossProfit = sumRev - sumCogs;
    const ebitda = grossProfit - sumPay - sumDebt;
    const realizedMarginPct = sumRev > 0 ? Number(((grossProfit / sumRev) * 100).toFixed(1)) : unitGrossMarginPct;

    // Monthly run rate derived from live factory Units/Hr (or trailing window fallback)
    const monthlyUnits = m.unitsPerHour > 0 ? Math.round(m.unitsPerHour * 16) : Math.max(60, Math.round(sumRev / Math.max(1, unitAsp)));
    const monthlyRunRateUsd = Math.round(monthlyUnits * unitAsp);
    const monthlyPayrollUsd = computeMonthlyPayrollUsd(simState, factoryState);
    const totalDebtUsd = computeTotalDebt(oemState, simState);
    const creditLimitUsd = computeCreditLimit(oemState, simState, factoryState);
    const creditAprPct = computeCreditApr(oemState);
    const monthlyDebtServiceUsd = Math.round((totalDebtUsd * (creditAprPct / 100)) / 12);
    const monthlyNetCashflow = Math.round(monthlyUnits * unitGrossProfit - monthlyPayrollUsd - monthlyDebtServiceUsd);
    const cashOnHand = simState && typeof simState.cash === "number" ? simState.cash : 0;
    const runwayMonths = monthlyNetCashflow >= 0
      ? 99
      : Number(Math.max(0.5, cashOnHand / Math.max(1, Math.abs(monthlyNetCashflow))).toFixed(1));

    return {
      unitAsp: unitAsp,
      unitCogs: unitCogs,
      unitGrossProfit: unitGrossProfit,
      unitGrossMarginPct: unitGrossMarginPct,
      grossMarginPct: realizedMarginPct,
      windowRevenueUsd: Math.round(sumRev),
      windowCogsUsd: Math.round(sumCogs),
      windowGrossProfitUsd: Math.round(grossProfit),
      windowPayrollUsd: Math.round(sumPay),
      windowDebtServiceUsd: Math.round(sumDebt),
      windowEbitdaUsd: Math.round(ebitda),
      monthlyRunRateUsd: monthlyRunRateUsd,
      monthlyPayrollUsd: monthlyPayrollUsd,
      monthlyDebtServiceUsd: monthlyDebtServiceUsd,
      monthlyNetCashflow: monthlyNetCashflow,
      cashOnHandUsd: Math.round(cashOnHand),
      runwayMonths: runwayMonths,
      cashFlowPositive: monthlyNetCashflow >= 0,
      creditDrawnUsd: Math.round(oemState.creditDrawn || 0),
      creditLimitUsd: creditLimitUsd,
      creditAvailableUsd: Math.max(0, Math.round(creditLimitUsd - (oemState.creditDrawn || 0))),
      creditAprPct: creditAprPct,
      totalDebtUsd: Math.round(totalDebtUsd),
      tier1MarketSharePct: Number((oemState.tier1MarketSharePct || 0).toFixed(1)),
      cert: CERT_MAP[oemState.certId] || CERTIFICATIONS[0],
      supplier: getSupplierById(oemState.supplierId),
      metrics: m
    };
  }

  function serializeOemState(oemState) {
    return JSON.stringify(oemState);
  }

  function deserializeOemState(raw) {
    try {
      const parsed = typeof raw === "string" ? JSON.parse(raw) : raw;
      if (!parsed || typeof parsed !== "object") return createInitialOemState();
      const base = createInitialOemState({ autoActivateStarterPo: false });
      return Object.assign(base, parsed);
    } catch (_) {
      return createInitialOemState();
    }
  }

  return {
    CERT_ORDER,
    CERTIFICATIONS,
    CERT_MAP,
    GEN_BASE_COGS,
    GEN_SPOT_ASP,
    OEMS,
    OEM_CONTRACTS,
    SUPPLIERS,
    SUPPLY_SHOCKS,
    getCertRank,
    getSupplierById,
    getOemById,
    getContractById,
    getShockById,
    inspectFactoryMetrics,
    computeEffectiveUnitCogs,
    computeCreditLimit,
    computeCreditApr,
    computeMonthlyPayrollUsd,
    computeTotalDebt,
    createInitialOemState,
    ensureOemState,
    evaluateCertificationAudit,
    runCertificationAudit,
    evaluateContractEligibility,
    acceptContract,
    selectSupplier,
    replenishBilletStock,
    triggerSupplyShock,
    resolveSupplyShock,
    drawCreditLine,
    repayCreditLine,
    recordFactoryTick,
    getPnlSummary,
    serializeOemState,
    deserializeOemState
  };
});
