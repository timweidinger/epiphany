/* Epiphany: Deterministic Act 2-5 Spatial Factory Grid & Discrete-Event Flow Engine
 * Browser (window.EPIPHANY_FACTORY_SIM) + Node CommonJS compatible.
 */
(function (root, factory) {
  const api = factory(root);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  root.EPIPHANY_FACTORY_SIM = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (root) {
  "use strict";

  function getOrgApi() {
    if (root && root.EPIPHANY_ORG_HIRING) return root.EPIPHANY_ORG_HIRING;
    if (typeof require === "function") {
      try {
        return require("./org_hiring.js");
      } catch (_) {}
    }
    return null;
  }

  function getPlantsApi() {
    if (root && root.EPIPHANY_PLANTS_NETWORK) return root.EPIPHANY_PLANTS_NETWORK;
    if (typeof require === "function") {
      try {
        return require("./plants_network.js");
      } catch (_) {}
    }
    return null;
  }

  const MAX_PARTS = 5000;
  const SUB_LANES = 3;
  const LANE_OFFSETS = [-0.24, 0.0, 0.24];

  // Directions: 0 = North (-Z), 1 = East (+X), 2 = South (+Z), 3 = West (-X)
  const DIR_NAMES = ["N", "E", "S", "W"];
  const DX = [0, 1, 0, -1];
  const DZ = [-1, 0, 1, 0];

  const PART_STAGES = [
    { id: 0, code: "billet", name: "6061-T6 Raw Billet", short: "Billet" },
    { id: 1, code: "machined", name: "CNC Valve Housing", short: "Machined" },
    { id: 2, code: "anodized", name: "Anodized + Brass Core", short: "Anodized" },
    { id: 3, code: "assembled", name: "ThermoLock-82 Unit", short: "Finished" }
  ];

  // Visual R&D Product Evolution Tiers (Gen 1 -> Gen 2 -> Gen 3 right on live conveyors!)
  const FACTORY_PRODUCT_GENS = [
    {
      gen: 1,
      code: "GEN 1",
      name: "ThermoLock-82",
      short: "ThermoLock-82",
      aspUsd: 118,
      marginUsd: 72,
      tag: "GEN 1: ThermoLock-82 ($118)",
      finishDesc: "Brushed silver-anodized valve + brass wax collar + emerald QA dot",
      accentHex: "#38e094"
    },
    {
      gen: 2,
      code: "GEN 2",
      name: "Dual-Stage Pro",
      short: "Dual-Stage Pro",
      aspUsd: 175,
      marginUsd: 112,
      tag: "GEN 2: Dual-Stage Pro ($175)",
      finishDesc: "Twin-port anodized gold-collar Dual-Stage assembly with dual brass fittings",
      accentHex: "#f4be4c"
    },
    {
      gen: 3,
      code: "GEN 3",
      name: "EV Smart Manifold",
      short: "EV Smart Manifold",
      aspUsd: 285,
      marginUsd: 188,
      tag: "GEN 3: EV Smart Manifold ($285)",
      finishDesc: "Obsidian-anodized & copper-busbar Smart EV Thermal Manifold with glowing cyan sensor LED",
      accentHex: "#38d8ff"
    }
  ];

  const STAGE_GRIDS = {
    2: { stage: 2, name: "Light Machine Shop", sqft: "2,500 sq ft", width: 18, height: 12 },
    3: { stage: 3, name: "ISO 9001 Pilot Plant", sqft: "12,000 sq ft", width: 24, height: 16 },
    4: { stage: 4, name: "Tier-1 Automated Plant", sqft: "55,000 sq ft", width: 32, height: 20 },
    5: { stage: 5, name: "Global EV Megafactory", sqft: "220,000 sq ft", width: 40, height: 24 }
  };

  // Robotics 5-Tier Upgrade Ladder for Assembly Cells
  const ROBOTICS_TIERS = [
    {
      tier: 1,
      name: "Manual Assembly Bench + Pneumatic Press",
      short: "T1 Manual Bench",
      unitsPerHr: 6,
      cycleSec: 2.2,
      fpy: 0.94,
      upgradeCost: 0,
      powerKw: 1.5,
      desc: "1 floor operator with pneumatic arbor press and calibrated torque driver."
    },
    {
      tier: 2,
      name: "Collaborative Robot (Cobot) Assist Cell",
      short: "T2 Cobot Cell",
      unitsPerHr: 18,
      cycleSec: 1.15,
      fpy: 0.972,
      upgradeCost: 6500,
      powerKw: 3.2,
      desc: "6-DOF collaborative arm automates O-ring seating and press-fit assist."
    },
    {
      tier: 3,
      name: "6-Axis Articulated Robotic Assembly Cell",
      short: "T3 6-Axis Robot",
      unitsPerHr: 48,
      cycleSec: 0.55,
      fpy: 0.991,
      upgradeCost: 18500,
      powerKw: 6.8,
      desc: "Industrial 6-axis articulated arm with 3-spindle synchronized nutrunner."
    },
    {
      tier: 4,
      name: "Dual-Gantry High-Speed Automated Cell",
      short: "T4 Dual-Gantry",
      unitsPerHr: 120,
      cycleSec: 0.28,
      fpy: 0.996,
      upgradeCost: 48000,
      powerKw: 12.5,
      desc: "Twin synchronized linear gantry heads with inline torque-angle verification."
    },
    {
      tier: 5,
      name: "Lights-Out Vision-Guided Servo Mega-Cell",
      short: "T5 Vision Mega-Cell",
      unitsPerHr: 280,
      cycleSec: 0.14,
      fpy: 0.999,
      upgradeCost: 125000,
      powerKw: 21.0,
      desc: "Dual 6-axis arms + high-speed optical vision inspection for 3-shift lights-out runs."
    }
  ];

  const CONVEYOR_TIERS = [
    { tier: 1, name: "Standard Motorized Roller Belt", short: "T1 Roller 60 ppm", ppm: 60, speed: 1.15, slotsPerLane: 2, upgradeCost: 0, powerKw: 0.4 },
    { tier: 2, name: "Indexed Precision Chain Belt", short: "T2 Chain 140 ppm", ppm: 140, speed: 2.05, slotsPerLane: 3, upgradeCost: 450, powerKw: 0.7 },
    { tier: 3, name: "High-Speed Magnetic Accumulator", short: "T3 Mag-Drive 240 ppm", ppm: 240, speed: 3.1, slotsPerLane: 4, upgradeCost: 1400, powerKw: 1.1 }
  ];

  const CNC_TIERS = [
    { tier: 1, name: "3-Axis Haas-Style CNC Mill", short: "T1 3-Axis CNC", unitsPerHr: 24, cycleSec: 0.95, fpy: 0.975, upgradeCost: 0, powerKw: 11.0 },
    { tier: 2, name: "4-Axis Rotary Tombstone CNC", short: "T2 4-Axis CNC", unitsPerHr: 64, cycleSec: 0.42, fpy: 0.988, upgradeCost: 16000, powerKw: 16.5 },
    { tier: 3, name: "5-Axis High-Speed Pallet-Changer CNC", short: "T3 5-Axis Pallet CNC", unitsPerHr: 160, cycleSec: 0.18, fpy: 0.996, upgradeCost: 42000, powerKw: 24.0 }
  ];

  const MACHINE_CATALOG = {
    conveyor: {
      type: "conveyor",
      hotkey: "1",
      name: "Motorized Conveyor",
      short: "Conveyor",
      cost: 180,
      powerKw: 0.4,
      maxTier: 3,
      tiers: CONVEYOR_TIERS,
      desc: "Moves parts smoothly along N/E/S/W lanes. Auto-curves on corners and upgrades to 240 ppm magnetic accumulator."
    },
    billet_feeder: {
      type: "billet_feeder",
      hotkey: "2",
      name: "6061-T6 Billet Feeder",
      short: "Billet Feeder",
      cost: 1200,
      powerKw: 2.2,
      maxTier: 3,
      cycleSec: 0.75,
      fpy: 1.0,
      unitsPerHr: 60,
      desc: "Automated bar-stock feeder dispensing raw 6061-T6 aluminum billets onto outgoing conveyor lanes."
    },
    cnc_mill: {
      type: "cnc_mill",
      hotkey: "3",
      name: "CNC Machining Center",
      short: "CNC Mill",
      cost: 8500,
      powerKw: 11.0,
      maxTier: 3,
      tiers: CNC_TIERS,
      inputStage: 0,
      outputStage: 1,
      desc: "Machines raw 6061-T6 billets into precision 3-port valve housings (+/- 0.02 mm bore)."
    },
    swiss_lathe: {
      type: "swiss_lathe",
      hotkey: "4",
      name: "Precision Swiss CNC Lathe",
      short: "Swiss Lathe",
      cost: 9200,
      powerKw: 9.5,
      maxTier: 3,
      cycleSec: 0.65,
      fpy: 0.986,
      unitsPerHr: 42,
      inputStage: 0,
      outputStage: 1,
      desc: "Turns C26000 brass wax-element cartridges and stainless spools with micro-tolerance concentricity."
    },
    wash_anodize: {
      type: "wash_anodize",
      hotkey: "5",
      name: "Ultrasonic Wash & Anodize Line",
      short: "Wash / Anodize",
      cost: 5400,
      powerKw: 7.4,
      maxTier: 3,
      cycleSec: 0.48,
      fpy: 0.994,
      unitsPerHr: 75,
      inputStage: 1,
      outputStage: 2,
      desc: "Deburrs machined housings and applies Type III dark hard-anodize coat, lifting downstream FPY."
    },
    assembly_cell: {
      type: "assembly_cell",
      hotkey: "6",
      name: "Assembly Cell (5-Tier Robotics)",
      short: "Assembly Cell",
      cost: 3800,
      powerKw: 1.5,
      maxTier: 5,
      tiers: ROBOTICS_TIERS,
      inputStage: 2,
      outputStage: 3,
      desc: "Assembles 20-part ThermoLock-82 valves. Upgrades from Manual Bench through 6-Axis Robot to Vision Mega-Cell."
    },
    leak_tester: {
      type: "leak_tester",
      hotkey: "7",
      name: "Pressure-Decay Leak Tester",
      short: "Leak Tester",
      cost: 6200,
      powerKw: 4.1,
      maxTier: 3,
      cycleSec: 0.36,
      fpy: 0.985,
      unitsPerHr: 96,
      inputStage: 3,
      outputStage: 3,
      desc: "Tests every assembled ThermoLock-82 at 45 psi. Good units pass; scrap diverts sideways to Quarantine Bin."
    },
    buffer_bin: {
      type: "buffer_bin",
      hotkey: "8",
      name: "Gravity Surge WIP Buffer",
      short: "WIP Buffer",
      cost: 950,
      powerKw: 0.2,
      maxTier: 1,
      capacity: 48,
      desc: "High-density gravity roller rack absorbing upstream bursts and downstream stalls."
    },
    palletizer: {
      type: "palletizer",
      hotkey: "9",
      name: "Robotic Palletizer & Dock",
      short: "Palletizer",
      cost: 7800,
      powerKw: 5.5,
      maxTier: 3,
      cycleSec: 0.24,
      fpy: 1.0,
      unitsPerHr: 140,
      inputStage: 3,
      desc: "Packs finished ThermoLock-82 units directly into inventory, OEM contracts, and live cashflow."
    }
  };

  const MACHINE_ORDER = [
    "conveyor",
    "billet_feeder",
    "cnc_mill",
    "swiss_lathe",
    "wash_anodize",
    "assembly_cell",
    "leak_tester",
    "buffer_bin",
    "palletizer"
  ];

  // Spindle / tooling wear HP per active cycle (0 for passive buffers & conveyors)
  const MACHINE_WEAR_RATES = {
    cnc_mill: 0.28,
    swiss_lathe: 0.26,
    assembly_cell: 0.20,
    leak_tester: 0.14,
    wash_anodize: 0.12,
    palletizer: 0.09,
    billet_feeder: 0.08,
    buffer_bin: 0.0,
    conveyor: 0.0
  };

  // 1-Click CAD Production Blueprint Stamps (relative to anchor at dir=1 East)
  const BLUEPRINT_STAMPS = [
    {
      id: "cnc_twin_mill_pod",
      hotkey: "F1",
      name: "CNC Twin-Mill Pod",
      short: "Twin-Mill Pod",
      dims: "5x2",
      width: 5,
      height: 2,
      desc: "Dual billet feeders + CNC Mill + Swiss Lathe + twin output conveyors.",
      tiles: [
        { type: "billet_feeder", dx: 0, dz: 0, dir: 1, tier: 1 },
        { type: "conveyor", dx: 1, dz: 0, dir: 1, tier: 1 },
        { type: "cnc_mill", dx: 2, dz: 0, dir: 1, tier: 1 },
        { type: "conveyor", dx: 3, dz: 0, dir: 1, tier: 1 },
        { type: "conveyor", dx: 4, dz: 0, dir: 1, tier: 1 },
        { type: "billet_feeder", dx: 0, dz: 1, dir: 1, tier: 1 },
        { type: "conveyor", dx: 1, dz: 1, dir: 1, tier: 1 },
        { type: "swiss_lathe", dx: 2, dz: 1, dir: 1, tier: 1 },
        { type: "conveyor", dx: 3, dz: 1, dir: 1, tier: 1 },
        { type: "conveyor", dx: 4, dz: 1, dir: 1, tier: 1 }
      ]
    },
    {
      id: "qa_palletizer_tail",
      hotkey: "F2",
      name: "QA & Palletizer Tail",
      short: "QA + Palletizer",
      dims: "7x1",
      width: 7,
      height: 1,
      desc: "Wash/Anodize + Assembly Cell + Leak Tester + Robotic Palletizer.",
      tiles: [
        { type: "wash_anodize", dx: 0, dz: 0, dir: 1, tier: 1 },
        { type: "conveyor", dx: 1, dz: 0, dir: 1, tier: 1 },
        { type: "assembly_cell", dx: 2, dz: 0, dir: 1, tier: 1 },
        { type: "conveyor", dx: 3, dz: 0, dir: 1, tier: 1 },
        { type: "leak_tester", dx: 4, dz: 0, dir: 1, tier: 1 },
        { type: "conveyor", dx: 5, dz: 0, dir: 1, tier: 1 },
        { type: "palletizer", dx: 6, dz: 0, dir: 1, tier: 1 }
      ]
    },
    {
      id: "complete_parallel_line",
      hotkey: "F3",
      name: "Complete Parallel Line",
      short: "Full Parallel Line",
      dims: "13x1",
      width: 13,
      height: 1,
      desc: "End-to-end automated billet-to-palletizer ThermoLock-82 production line.",
      tiles: [
        { type: "billet_feeder", dx: 0, dz: 0, dir: 1, tier: 1 },
        { type: "conveyor", dx: 1, dz: 0, dir: 1, tier: 1 },
        { type: "cnc_mill", dx: 2, dz: 0, dir: 1, tier: 1 },
        { type: "conveyor", dx: 3, dz: 0, dir: 1, tier: 1 },
        { type: "wash_anodize", dx: 4, dz: 0, dir: 1, tier: 1 },
        { type: "conveyor", dx: 5, dz: 0, dir: 1, tier: 1 },
        { type: "assembly_cell", dx: 6, dz: 0, dir: 1, tier: 1 },
        { type: "conveyor", dx: 7, dz: 0, dir: 1, tier: 1 },
        { type: "conveyor", dx: 8, dz: 0, dir: 1, tier: 1 },
        { type: "leak_tester", dx: 9, dz: 0, dir: 1, tier: 1 },
        { type: "conveyor", dx: 10, dz: 0, dir: 1, tier: 1 },
        { type: "conveyor", dx: 11, dz: 0, dir: 1, tier: 1 },
        { type: "palletizer", dx: 12, dz: 0, dir: 1, tier: 1 }
      ]
    }
  ];

  const BLUEPRINT_STAMP_MAP = {};
  for (let i = 0; i < BLUEPRINT_STAMPS.length; i++) {
    BLUEPRINT_STAMP_MAP[BLUEPRINT_STAMPS[i].id] = BLUEPRINT_STAMPS[i];
  }

  // Deterministic LCG PRNG for reproducible FPY / scrap rolls
  function nextRand(fState) {
    fState.rngSeed = (Math.imul(fState.rngSeed, 1664525) + 1013904223) >>> 0;
    return fState.rngSeed / 4294967296;
  }

  function tileIndex(width, x, z) {
    return z * width + x;
  }

  function inBounds(fState, x, z) {
    return x >= 0 && z >= 0 && x < fState.width && z < fState.height;
  }

  const MACHINE_SPEC_CACHE = Object.create(null);

  function getMachineSpec(type, tier) {
    const def = MACHINE_CATALOG[type];
    if (!def) return null;
    const t = Math.max(1, Math.min(def.maxTier || 1, tier || 1));
    const cacheKey = type + ":" + t;
    const cached = MACHINE_SPEC_CACHE[cacheKey];
    if (cached) return cached;

    let spec;
    if (type === "assembly_cell") {
      const td = ROBOTICS_TIERS[t - 1];
      spec = {
        tier: t,
        tierName: td.name,
        short: td.short,
        cycleSec: td.cycleSec,
        unitsPerHr: td.unitsPerHr,
        fpy: td.fpy,
        powerKw: td.powerKw,
        nextUpgradeCost: t < ROBOTICS_TIERS.length ? ROBOTICS_TIERS[t].upgradeCost : 0
      };
    } else if (type === "conveyor") {
      const td = CONVEYOR_TIERS[t - 1];
      spec = {
        tier: t,
        tierName: td.name,
        short: td.short,
        speed: td.speed,
        ppm: td.ppm,
        slotsPerLane: td.slotsPerLane,
        powerKw: td.powerKw,
        nextUpgradeCost: t < CONVEYOR_TIERS.length ? CONVEYOR_TIERS[t].upgradeCost : 0
      };
    } else if (type === "cnc_mill") {
      const td = CNC_TIERS[t - 1];
      spec = {
        tier: t,
        tierName: td.name,
        short: td.short,
        cycleSec: td.cycleSec,
        unitsPerHr: td.unitsPerHr,
        fpy: td.fpy,
        powerKw: td.powerKw,
        nextUpgradeCost: t < CNC_TIERS.length ? CNC_TIERS[t].upgradeCost : 0
      };
    } else {
      // Generic multi-tier scaling for other industrial machines
      const speedScale = t === 1 ? 1.0 : t === 2 ? 2.1 : 3.8;
      const baseCycle = def.cycleSec || 0.5;
      const baseUph = def.unitsPerHr || 60;
      const baseFpy = def.fpy != null ? def.fpy : 0.99;
      const tierFpy = Math.min(0.999, baseFpy + (t - 1) * 0.004);
      const nextUpgradeCost = t < (def.maxTier || 1) ? Math.round(def.cost * (t === 1 ? 1.4 : 2.6)) : 0;
      spec = {
        tier: t,
        tierName: def.name + " Mk " + t,
        short: def.short + " T" + t,
        cycleSec: Math.round((baseCycle / speedScale) * 1000) / 1000,
        unitsPerHr: Math.round(baseUph * speedScale),
        fpy: tierFpy,
        powerKw: Math.round(((def.powerKw || 1) * (1 + (t - 1) * 0.45)) * 10) / 10,
        nextUpgradeCost: nextUpgradeCost
      };
    }
    MACHINE_SPEC_CACHE[cacheKey] = Object.freeze(spec);
    return MACHINE_SPEC_CACHE[cacheKey];
  }

  function computeStaffBonuses(simState) {
    const hired = (simState && simState.hiredStaff) || {};
    const machinists = hired.cnc_machinist || 0;
    const operators = hired.assembly_operator || 0;
    const qc = hired.qc_inspector || 0;
    const mfgEng = hired.mfg_engineer || 0;
    const plc = hired.plc_tech || 0;
    const sup = (hired.prod_supervisor || 0) + (hired.plant_manager || 0);

    const ORG = getOrgApi();
    const orgMods = ORG && simState && simState.orgHiring
      ? ORG.getOrgModifiers(simState.orgHiring)
      : null;
    const PLANTS = getPlantsApi();
    const plantMods = PLANTS && simState && simState.plantsNetwork
      ? PLANTS.getNetworkModifiers(simState.plantsNetwork)
      : null;

    const baseMachining = 1 + Math.min(0.6, machinists * 0.12) + Math.min(0.3, mfgEng * 0.1);
    const baseManualAsm = 1 + Math.min(0.5, operators * 0.1) + Math.min(0.3, mfgEng * 0.1);
    const baseRobot = 1 + Math.min(0.6, plc * 0.15) + Math.min(0.3, mfgEng * 0.1);
    const baseGlobal = 1 + Math.min(0.35, sup * 0.08);
    const baseScrap = Math.max(0.25, 1 - Math.min(0.5, qc * 0.25) - Math.min(0.25, mfgEng * 0.15));

    const cncMult = orgMods ? orgMods.cncSpeedMult : 1.0;
    const robotMult = orgMods ? orgMods.roboticsSpeedMult : 1.0;
    const globalOrgMult = orgMods ? orgMods.globalSpeedMult : 1.0;
    const defectMult = orgMods ? orgMods.defectMult : 1.0;
    const kaizenDefectMult = plantMods ? plantMods.globalDefectMult : 1.0;
    const kaizenDefectReductionPct = plantMods ? plantMods.globalDefectReductionPct : 0;
    const wearReductionPct = orgMods && typeof orgMods.wearReductionPct === "number"
      ? Math.min(45, Math.max(0, orgMods.wearReductionPct))
      : 0;
    const wearRateMult = Math.round((1 - wearReductionPct / 100) * 10000) / 10000;

    return {
      machiningSpeed: Math.round((baseMachining * cncMult) * 10000) / 10000,
      manualAsmSpeed: baseManualAsm,
      robotSpeed: Math.round((baseRobot * robotMult) * 10000) / 10000,
      globalSpeed: Math.round((baseGlobal * globalOrgMult) * 10000) / 10000,
      scrapMultiplier: Math.round(Math.max(0.08, baseScrap * defectMult * kaizenDefectMult) * 10000) / 10000,
      kaizenDefectReductionPct: kaizenDefectReductionPct,
      oeeBoostPct: orgMods ? orgMods.oeeBoostPct : 0,
      downtimeReductionPct: orgMods ? orgMods.downtimeReductionPct : 0,
      wearReductionPct: wearReductionPct,
      wearRateMult: wearRateMult,
      upgradeCapexMult: orgMods ? orgMods.upgradeCapexMult : 1.0,
      upgradeCapexDiscountPct: orgMods ? orgMods.upgradeCapexDiscountPct : 0,
      activeShifts: orgMods ? orgMods.activeShifts : 1,
      shiftThroughputMult: orgMods ? orgMods.shiftThroughputMult : 1.0
    };
  }

  function getEffectiveUpgradeCost(type, tier, simState) {
    const spec = getMachineSpec(type, tier);
    if (!spec || !spec.nextUpgradeCost) return 0;
    const bonuses = computeStaffBonuses(simState);
    return Math.round(spec.nextUpgradeCost * (bonuses.upgradeCapexMult || 1.0));
  }

  function createPartsPool() {
    return {
      capacity: MAX_PARTS,
      activeCount: 0,
      highWater: 0,
      freeHead: 0,
      freeList: new Int32Array(MAX_PARTS),
      freeCount: MAX_PARTS,
      active: new Uint8Array(MAX_PARTS),
      stage: new Uint8Array(MAX_PARTS),
      tile: new Int16Array(MAX_PARTS),
      progress: new Float32Array(MAX_PARTS),
      vel: new Float32Array(MAX_PARTS),
      lane: new Uint8Array(MAX_PARTS),
      dir: new Uint8Array(MAX_PARTS),
      fromDir: new Uint8Array(MAX_PARTS),
      x: new Float32Array(MAX_PARTS),
      y: new Float32Array(MAX_PARTS),
      z: new Float32Array(MAX_PARTS),
      qa: new Uint8Array(MAX_PARTS), // 0 = untested, 1 = passed, 2 = scrap_divert
      scrapTimer: new Float32Array(MAX_PARTS)
    };
  }

  function resetPartsPool(pool) {
    pool.activeCount = 0;
    pool.highWater = 0;
    pool.freeCount = MAX_PARTS;
    pool.active.fill(0);
    pool.vel.fill(0);
    for (let i = 0; i < MAX_PARTS; i++) {
      pool.freeList[i] = MAX_PARTS - 1 - i;
    }
  }

  function allocPart(pool) {
    if (pool.freeCount <= 0) return -1;
    pool.freeCount--;
    const id = pool.freeList[pool.freeCount];
    pool.active[id] = 1;
    pool.activeCount++;
    if (id + 1 > pool.highWater) pool.highWater = id + 1;
    return id;
  }

  function freePart(pool, id) {
    if (!pool.active[id]) return;
    pool.active[id] = 0;
    pool.activeCount--;
    pool.freeList[pool.freeCount] = id;
    pool.freeCount++;
  }

  function createEmptyFactory(stage) {
    const clampedStage = Math.max(2, Math.min(5, stage || 2));
    const gridCfg = STAGE_GRIDS[clampedStage];
    const size = gridCfg.width * gridCfg.height;
    const pool = createPartsPool();
    resetPartsPool(pool);

    return {
      stage: clampedStage,
      facilityName: gridCfg.name,
      sqft: gridCfg.sqft,
      width: gridCfg.width,
      height: gridCfg.height,
      grid: new Array(size).fill(null), // machineId or null
      tileCounts: new Uint16Array(size), // live parts per tile
      tileLaneCounts: new Uint8Array(size * SUB_LANES),
      laneHeads: new Int32Array(size * SUB_LANES).fill(-1),
      partNext: new Int32Array(MAX_PARTS).fill(-1),
      machines: {}, // id -> machine object
      machineIds: [],
      nextMachineId: 1,
      parts: pool,
      rngSeed: 133742,
      simTime: 0,
      surgeDensity: false,
      totalSpawned: 0,
      totalShipped: 0,
      totalScrap: 0,
      liveRevenueUsd: 0,
      capexSpent: 0,
      totalMaintSpent: 0,
      totalServices: 0,
      lastTickMs: 0,
      productGen: 1,
      productGenManual: false,
      unitPriceUsd: 118,
      unitMarginUsd: 72,
      agvs: [],
      agvLayoutVersion: -1,
      agvAisleZs: [],
      workerAssignments: [],
      workerLayoutVersion: -1,
      workerShiftCount: -1,
      baseShiftWorkerCount: 6,
      activeShifts: 1,
      shiftThroughputMult: 1.0,
      prevShiftMult: 1.0,
      shiftChangedAt: -99,
      shippedWindow: [], // timestamps for rolling units/hr
      layoutVersion: 1
    };
  }

  function getProductGenSpec(gen) {
    const idx = Math.max(1, Math.min(FACTORY_PRODUCT_GENS.length, Math.round(gen || 1))) - 1;
    return FACTORY_PRODUCT_GENS[idx];
  }

  function setProductGen(fState, gen, opts) {
    const spec = getProductGenSpec(gen);
    fState.productGen = spec.gen;
    fState.unitPriceUsd = spec.aspUsd;
    fState.unitMarginUsd = spec.marginUsd;
    if (opts && typeof opts.manual === "boolean") {
      fState.productGenManual = opts.manual;
    }
    return { ok: true, spec: spec };
  }

  function syncProductGenFromSim(fState, simState) {
    if (!fState || !simState || fState.productGenManual) return getProductGenSpec(fState ? fState.productGen : 1);
    const unlocked = Math.max(1, Math.min(3, simState.activeGen || 1));
    if (fState.productGen !== unlocked) {
      setProductGen(fState, unlocked, { manual: false });
    }
    return getProductGenSpec(fState.productGen);
  }

  // ===================== Physical Kinematics Helpers (Shared by Sim, 3D & Unit Tests) =====================
  const CONVEYOR_ROLLER_RADIUS = 0.032; // Exact match to conv_roller GLB radius (m)
  const AGV_WHEEL_RADIUS = 0.095;       // Exact match to agv_wheel_* GLB radius (m)
  const AGV_MAX_ACCEL = 1.65;           // m/s^2 trapezoidal longitudinal acceleration
  const AGV_MAX_DECEL = 2.15;           // m/s^2 braking deceleration
  const AGV_LIFT_MAX = 0.14;            // m vertical scissor lift deck stroke

  function clamp(v, lo, hi) {
    return v < lo ? lo : (v > hi ? hi : v);
  }

  function smoothstep(t) {
    const x = clamp(t, 0, 1);
    return x * x * (3 - 2 * x);
  }

  function evalAgvSuspensionPitch(accel) {
    return clamp(-accel * 0.018, -0.04, 0.04);
  }

  /**
   * 6-Phase Trapezoidal-Velocity Industrial Robot Pick-and-Place Profile (u in [0, 1)):
   *  0.00-0.18: Rapid ease-out slew to pick zone (jaws open)
   *  0.18-0.30: Damped 0.18s settle dwell + pneumatic jaw close
   *  0.30-0.54: Smooth arc transfer to torque/assembly station
   *  0.54-0.72: Damped torque contact dwell (sparks fire ONLY during this contact dwell!)
   *  0.72-0.82: Pneumatic jaw release + retract lift
   *  0.82-1.00: Smooth return to ready home pose
   */
  function evalRobotKinematics(cyclePhase) {
    const u = ((cyclePhase % 1) + 1) % 1;
    let waist = -0.42;
    let shoulder = 0.16;
    let elbow = 0.24;
    let jawOpen = 1.0; // 1.0 = open, 0.0 = clamped closed
    let contactDwell = false;

    if (u < 0.18) {
      const s = smoothstep(u / 0.18);
      waist = -0.42 + s * (-0.10);
      shoulder = 0.16 + s * 0.34;
      elbow = 0.24 - s * 0.28;
      jawOpen = 1.0;
    } else if (u < 0.30) {
      const t = (u - 0.18) / 0.12;
      const settle = Math.exp(-9.0 * t) * Math.sin(18.0 * t) * 0.014;
      waist = -0.52 + settle;
      shoulder = 0.50 + settle * 0.7;
      elbow = -0.04 - settle * 0.6;
      jawOpen = 1.0 - smoothstep((t - 0.22) / 0.65);
    } else if (u < 0.54) {
      const t = (u - 0.30) / 0.24;
      const s = smoothstep(t);
      const liftArc = Math.sin(s * Math.PI) * 0.26;
      waist = -0.52 + s * 1.04;
      shoulder = 0.50 - liftArc + s * (-0.02);
      elbow = -0.04 + liftArc * 0.85 + s * (-0.06);
      jawOpen = 0.0;
    } else if (u < 0.72) {
      const t = (u - 0.54) / 0.18;
      const settle = Math.exp(-10.0 * t) * Math.sin(20.0 * t) * 0.010;
      waist = 0.52 + settle * 0.6;
      shoulder = 0.48 + settle;
      elbow = -0.10 - settle;
      jawOpen = 0.0;
      contactDwell = t >= 0.14 && t <= 0.86;
    } else if (u < 0.82) {
      const t = (u - 0.72) / 0.10;
      const s = smoothstep(t);
      waist = 0.52;
      shoulder = 0.48 - s * 0.18;
      elbow = -0.10 + s * 0.18;
      jawOpen = smoothstep(t / 0.72);
    } else {
      const s = smoothstep((u - 0.82) / 0.18);
      waist = 0.52 - s * 0.94;
      shoulder = 0.30 - s * 0.14;
      elbow = 0.08 + s * 0.16;
      jawOpen = 1.0;
    }

    return {
      waist: waist,
      shoulder: shoulder,
      elbow: elbow,
      jawOpen: jawOpen,
      contactDwell: contactDwell
    };
  }

  /**
   * 4-Phase Pneumatic Leak-Tester Clamping Ram Cycle (u in [0, 1)):
   *  0.00-0.22: Rapid pneumatic stroke down onto part
   *  0.22-0.68: Sealed pressure-decay test dwell (ram clamped at max stroke)
   *  0.68-0.84: Crisp pneumatic retract
   *  0.84-1.00: Clear passage window for part exit / next arrival
   */
  function evalLeakClampCycle(cyclePhase) {
    const u = ((cyclePhase % 1) + 1) % 1;
    let stroke = 0;
    let testing = false;
    let passPulse = false;
    if (u < 0.22) {
      stroke = smoothstep(u / 0.22);
    } else if (u < 0.68) {
      stroke = 1.0;
      testing = true;
      passPulse = u > 0.54;
    } else if (u < 0.84) {
      stroke = 1.0 - smoothstep((u - 0.68) / 0.16);
    } else {
      stroke = 0.0;
    }
    return { stroke: stroke, testing: testing, passPulse: passPulse };
  }

  /**
   * Hydraulic Billet-Feeder Pusher Cycle (u in [0, 1)):
   *  Fast push -> brief push-off dwell -> smooth hydraulic retract -> rest
   */
  function evalFeederPusherCycle(cyclePhase) {
    const u = ((cyclePhase % 1) + 1) % 1;
    if (u < 0.24) return smoothstep(u / 0.24);
    if (u < 0.36) return 1.0;
    if (u < 0.72) return 1.0 - smoothstep((u - 0.36) / 0.36);
    return 0.0;
  }

  /**
   * Parabolic Gravity & Floor-Bounce Spark Ballistics (g = 9.81 m/s^2, floor y = 0.02m, e = 0.36, friction = 0.72)
   */
  function stepSparkBallistics(p, dt, floorY) {
    const fY = typeof floorY === "number" ? floorY : 0.02;
    p.vy -= 9.81 * dt;
    p.x += p.vx * dt;
    p.y += p.vy * dt;
    p.z += p.vz * dt;
    let bounced = false;
    if (p.y <= fY) {
      p.y = fY;
      p.vy = Math.abs(p.vy) * 0.36;
      p.vx *= 0.72;
      p.vz *= 0.72;
      bounced = true;
    }
    return bounced;
  }

  // ===================== Autonomous Guided Vehicle (AGV) Fleet & Aisle Routing =====================
  function getTargetAgvCount(stage, surgeDensity) {
    if (surgeDensity || stage >= 5) return 6;
    if (stage >= 4) return 4;
    if (stage >= 3) return 3;
    return 2;
  }

  function findOpenAisleRows(fState) {
    const W = fState.width;
    const H = fState.height;
    const emptyRows = [];
    for (let z = 0; z < H; z++) {
      let clear = true;
      for (let x = 1; x < W - 1; x++) {
        if (fState.grid[tileIndex(W, x, z)] !== null) {
          clear = false;
          break;
        }
      }
      if (clear) emptyRows.push(z);
    }

    // Group contiguous empty rows into corridor spans
    const spans = [];
    let i = 0;
    while (i < emptyRows.length) {
      const start = emptyRows[i];
      let end = start;
      while (i + 1 < emptyRows.length && emptyRows[i + 1] === end + 1) {
        i++;
        end = emptyRows[i];
      }
      spans.push({ start: start, end: end, width: end - start + 1 });
      i++;
    }

    const aisles = [];
    for (let s = 0; s < spans.length; s++) {
      const sp = spans[s];
      // Prefer corridors >= 2 tiles wide (or edge corridors) so AGVs clear adjacent line operators cleanly
      if (sp.width >= 2) {
        const hasMachinesAbove = sp.start > 0;
        const hasMachinesBelow = sp.end < H - 1;
        let centerZ = (sp.start + sp.end + 1) * 0.5;
        // Align 3-tile center aisle inside the painted safety-yellow walkway while clearing North-line operators
        if (hasMachinesAbove && hasMachinesBelow) {
          centerZ += sp.width >= 3 ? -0.22 : 0.16;
        } else if (hasMachinesAbove && !hasMachinesBelow) {
          centerZ = sp.start + sp.width * 0.5 + 0.15;
        } else if (!hasMachinesAbove && hasMachinesBelow) {
          centerZ = sp.start + sp.width * 0.5 - 0.15;
        }
        aisles.push(Number(centerZ.toFixed(2)));
      }
    }

    // Guarantee at least 2 distinct corridors via safe perimeter walkways if interior is packed
    if (aisles.length === 0) {
      aisles.push(Number((H * 0.5).toFixed(2)));
    }
    if (aisles.length < 2) {
      aisles.unshift(-0.72);
    }
    if (fState.stage >= 5 && aisles.indexOf(-0.68) === -1 && aisles.length < 4) {
      aisles.unshift(-0.68);
    }
    return aisles;
  }

  function normalizeAngle(a) {
    let r = a;
    while (r > Math.PI) r -= Math.PI * 2;
    while (r < -Math.PI) r += Math.PI * 2;
    return r;
  }

  function computeLoopLength(wps) {
    let total = 0;
    for (let i = 0; i < wps.length; i++) {
      const a = wps[i];
      const b = wps[(i + 1) % wps.length];
      total += Math.hypot(b.x - a.x, b.z - a.z);
    }
    return total;
  }

  function samplePointOnLoop(wps, dist) {
    const total = computeLoopLength(wps);
    let rem = ((dist % total) + total) % total;
    for (let i = 0; i < wps.length; i++) {
      const a = wps[i];
      const b = wps[(i + 1) % wps.length];
      const seg = Math.hypot(b.x - a.x, b.z - a.z);
      if (rem <= seg || i === wps.length - 1) {
        const t = seg > 1e-4 ? rem / seg : 0;
        const dx = b.x - a.x;
        const dz = b.z - a.z;
        return {
          wpIndex: (i + 1) % wps.length,
          x: a.x + dx * t,
          z: a.z + dz * t,
          yaw: Math.atan2(-dz, dx),
          cargo: a.cargoAfter || "shipping_pallet"
        };
      }
      rem -= seg;
    }
    return { wpIndex: 1, x: wps[0].x, z: wps[0].z, yaw: 0, cargo: "shipping_pallet" };
  }

  function rebuildAgvFleet(fState) {
    const W = fState.width;
    const count = getTargetAgvCount(fState.stage, fState.surgeDensity);
    const aisles = findOpenAisleRows(fState);
    fState.agvAisleZs = aisles.slice();

    // Find horizontal extent of machines so West/East corridors hug Billet Feeders & Shipping Docks cleanly
    let minMx = 1;
    let maxMx = Math.max(12, W - 3);
    if (fState.machineIds.length > 0) {
      minMx = W;
      maxMx = 0;
      for (let i = 0; i < fState.machineIds.length; i++) {
        const m = fState.machines[fState.machineIds[i]];
        if (!m) continue;
        if (m.x < minMx) minMx = m.x;
        if (m.x > maxMx) maxMx = m.x;
      }
    }
    const xWest = Math.max(-0.85, Math.min(0.22, minMx - 0.82));
    // Route Eastbound shipping deliveries right onto the recessed East dock leveler apron!
    const xEast = Math.min(W + 0.62, Math.max(maxMx + 2.15, W + 0.12));

    // Build non-conflicting closed loops between West Billet Feeders and East Roll-Up Shipping Docks
    const loops = [];
    if (aisles.length >= 3 && count === 2) {
      // Starter Shop: Center aisle Eastbound (outbound shipping pallets) + North/South return aisles (inbound billet crates)
      const zNorth = aisles[0];
      const zCenter = aisles[1];
      const zSouth = aisles[aisles.length - 1];
      loops.push([
        { x: xWest, z: zCenter, pause: 1.3, role: "pickup_pallet", cargoAfter: "shipping_pallet" },
        { x: xEast, z: zCenter, pause: 1.6, role: "dock_unload", cargoAfter: "billet_crate" },
        { x: xEast, z: zNorth, pause: 0.35, role: "corner", cargoAfter: "billet_crate" },
        { x: xWest, z: zNorth, pause: 1.4, role: "feeder_drop", cargoAfter: "shipping_pallet" }
      ]);
      loops.push([
        { x: xEast, z: zSouth, pause: 1.4, role: "dock_load", cargoAfter: "billet_crate" },
        { x: xWest, z: zSouth, pause: 1.4, role: "feeder_drop", cargoAfter: "shipping_pallet" },
        { x: xWest, z: zCenter, pause: 0.35, role: "corner", cargoAfter: "shipping_pallet" },
        { x: xEast, z: zCenter, pause: 1.6, role: "dock_unload", cargoAfter: "billet_crate" }
      ]);
    } else if (aisles.length >= 4) {
      // Stage 5 Mega-Line: Two completely disjoint high-capacity loops (3 staggered AGVs per loop = 6 AGVs!)
      const zTop = aisles[0];
      const zMidA = aisles[1];
      const zMidB = aisles[2];
      const zBot = aisles[aisles.length - 1];
      loops.push([
        { x: xWest, z: zMidA, pause: 1.2, role: "pickup_pallet", cargoAfter: "shipping_pallet" },
        { x: xEast, z: zMidA, pause: 1.5, role: "dock_unload", cargoAfter: "billet_crate" },
        { x: xEast, z: zTop, pause: 0.3, role: "corner", cargoAfter: "billet_crate" },
        { x: xWest, z: zTop, pause: 1.3, role: "feeder_drop", cargoAfter: "shipping_pallet" }
      ]);
      loops.push([
        { x: xWest, z: zMidB, pause: 1.2, role: "pickup_pallet", cargoAfter: "shipping_pallet" },
        { x: xEast, z: zMidB, pause: 1.5, role: "dock_unload", cargoAfter: "billet_crate" },
        { x: xEast, z: zBot, pause: 0.3, role: "corner", cargoAfter: "billet_crate" },
        { x: xWest, z: zBot, pause: 1.3, role: "feeder_drop", cargoAfter: "shipping_pallet" }
      ]);
    } else {
      const zA = aisles[0];
      const zB = aisles[aisles.length - 1];
      loops.push([
        { x: xWest, z: zB, pause: 1.2, role: "pickup_pallet", cargoAfter: "shipping_pallet" },
        { x: xEast, z: zB, pause: 1.5, role: "dock_unload", cargoAfter: "billet_crate" },
        { x: xEast, z: zA, pause: 0.3, role: "corner", cargoAfter: "billet_crate" },
        { x: xWest, z: zA, pause: 1.3, role: "feeder_drop", cargoAfter: "shipping_pallet" }
      ]);
    }

    const agvs = [];
    for (let i = 0; i < count; i++) {
      const loopIdx = i % loops.length;
      const wps = loops[loopIdx];
      const totalLen = computeLoopLength(wps);
      const slotInLoop = Math.floor(i / loops.length);
      const perLoop = Math.ceil((count - loopIdx) / loops.length);

      // Position AGV-1 right in prime center-aisle hero view on Frame 1!
      let startDist;
      if (count === 2 && i === 0) {
        startDist = Math.min(totalLen * 0.22, 7.2);
      } else if (count === 2 && i === 1) {
        startDist = totalLen * 0.14;
      } else {
        const frac = ((slotInLoop + (loopIdx * 0.35)) / Math.max(1, perLoop)) % 1.0;
        startDist = frac * totalLen + 6.5;
      }

      const init = samplePointOnLoop(wps, startDist);
      agvs.push({
        id: "agv_" + (i + 1),
        label: "AMR-0" + (i + 1),
        loopIndex: loopIdx,
        waypoints: wps,
        wpIndex: init.wpIndex,
        x: init.x,
        z: init.z,
        yaw: init.yaw,
        speed: 1.85 + (i % 3) * 0.18,
        curSpeed: 1.45,
        accel: 0,
        pitch: 0,
        liftHeight: 0,
        pauseTimer: 0,
        state: "driving",
        cargo: init.cargo,
        wheelAngle: i * 1.1,
        beaconAngle: i * 1.7,
        totalTrips: 0
      });
    }

    fState.agvs = agvs;
    fState.agvLayoutVersion = fState.layoutVersion;
    return agvs;
  }

  function stepAgvs(fState, dt) {
    if (!fState.agvs || fState.agvs.length === 0 || fState.agvLayoutVersion !== fState.layoutVersion) {
      rebuildAgvFleet(fState);
    }
    const list = fState.agvs;
    const turnRate = 2.65;
    const pitchBlend = Math.min(1, dt * 11.0);

    for (let i = 0; i < list.length; i++) {
      const a = list[i];
      a.beaconAngle = (a.beaconAngle + dt * 6.5) % (Math.PI * 2);
      if (typeof a.accel !== "number") a.accel = 0;
      if (typeof a.pitch !== "number") a.pitch = 0;
      if (typeof a.liftHeight !== "number") a.liftHeight = 0;

      // Station transfer dwell: smoothly raise/lower hydraulic scissor lift deck & swap cargo at midpoint!
      if (a.pauseTimer > 0) {
        const prev = a.pauseTimer;
        a.pauseTimer = Math.max(0, a.pauseTimer - dt);
        const rawAccel = (0 - a.curSpeed) / Math.max(dt, 1e-4);
        a.curSpeed = Math.max(0, a.curSpeed - AGV_MAX_DECEL * dt);
        a.accel += (clamp(rawAccel, -AGV_MAX_DECEL, AGV_MAX_ACCEL) - a.accel) * pitchBlend;
        a.pitch = evalAgvSuspensionPitch(a.accel);

        const curWp = a.waypoints[a.wpIndex];
        const isTransfer = curWp && curWp.role !== "corner";
        if (curWp && curWp.pause > 0.05 && isTransfer) {
          const u = 1.0 - (a.pauseTimer / curWp.pause);
          let liftFrac = 0;
          if (u < 0.36) liftFrac = smoothstep(u / 0.36);
          else if (u < 0.64) liftFrac = 1.0;
          else liftFrac = 1.0 - smoothstep((u - 0.64) / 0.36);
          a.liftHeight = liftFrac * AGV_LIFT_MAX;
        } else {
          a.liftHeight = Math.max(0, a.liftHeight - dt * 0.45);
        }

        if (curWp && curWp.cargoAfter && prev > curWp.pause * 0.5 && a.pauseTimer <= curWp.pause * 0.5) {
          a.cargo = curWp.cargoAfter;
          if (curWp.role === "dock_unload" || curWp.role === "feeder_drop") {
            a.totalTrips++;
          }
        }
        if (a.pauseTimer === 0) {
          a.liftHeight = 0;
          a.wpIndex = (a.wpIndex + 1) % a.waypoints.length;
          a.state = "turning";
        }
        continue;
      }

      a.liftHeight = Math.max(0, a.liftHeight - dt * 0.5);

      const target = a.waypoints[a.wpIndex];
      const dx = target.x - a.x;
      const dz = target.z - a.z;
      const dist = Math.hypot(dx, dz);

      if (dist <= 0.08) {
        a.x = target.x;
        a.z = target.z;
        const rawBrake = -a.curSpeed / Math.max(dt, 1e-4);
        a.accel += (clamp(rawBrake, -AGV_MAX_DECEL, 0) - a.accel) * pitchBlend;
        a.pitch = evalAgvSuspensionPitch(a.accel);
        a.curSpeed = 0;
        if (target.pause > 0) {
          a.pauseTimer = target.pause;
          a.state = target.role === "dock_unload" ? "unloading" : (target.role === "corner" ? "turning" : "loading");
        } else {
          if (target.cargoAfter) a.cargo = target.cargoAfter;
          a.wpIndex = (a.wpIndex + 1) % a.waypoints.length;
          a.state = "turning";
        }
        continue;
      }

      const desiredYaw = Math.atan2(-dz, dx);
      const yawDiff = normalizeAngle(desiredYaw - a.yaw);

      if (Math.abs(yawDiff) > 0.045) {
        // Smooth 90-degree differential-drive turn with smooth speed & heading ramp
        a.state = "turning";
        const turnSpeedTarget = Math.min(a.speed * 0.16, 0.24);
        const prevSpd = a.curSpeed;
        const nextSpd = prevSpd > turnSpeedTarget
          ? Math.max(turnSpeedTarget, prevSpd - AGV_MAX_DECEL * dt)
          : Math.min(turnSpeedTarget, prevSpd + AGV_MAX_ACCEL * 0.5 * dt);
        const instAccel = (nextSpd - prevSpd) / Math.max(dt, 1e-4);
        a.accel += (clamp(instAccel, -AGV_MAX_DECEL, AGV_MAX_ACCEL) - a.accel) * pitchBlend;
        a.pitch = evalAgvSuspensionPitch(a.accel);
        a.curSpeed = nextSpd;

        const maxStep = turnRate * dt;
        const yawDelta = Math.abs(yawDiff) <= maxStep ? yawDiff : Math.sign(yawDiff) * maxStep;
        a.yaw = normalizeAngle(a.yaw + yawDelta);
        // Differential wheel rolling arc: trackHalf = 0.35m -> ds = |yawDelta| * 0.35
        a.wheelAngle += (Math.abs(yawDelta) * 0.35) / AGV_WHEEL_RADIUS;
        continue;
      }

      a.yaw = desiredYaw;
      a.state = "driving";

      // Trapezoidal Longitudinal Kinematics: compute exact kinematic braking speed curve v = sqrt(v_end^2 + 2 * a_decel * d)
      const endSpeed = target.pause > 0 ? 0.0 : 0.24;
      const brakeSpeed = Math.sqrt(endSpeed * endSpeed + 2.0 * AGV_MAX_DECEL * Math.max(0, dist - 0.04));
      const targetSpeed = Math.min(a.speed, brakeSpeed);

      const prevSpd = a.curSpeed;
      let nextSpd;
      if (targetSpeed > prevSpd) {
        nextSpd = Math.min(targetSpeed, prevSpd + AGV_MAX_ACCEL * dt);
      } else {
        nextSpd = Math.max(targetSpeed, prevSpd - AGV_MAX_DECEL * dt);
      }
      // Guarantee forward progress toward close target without stalling short of 0.08m capture radius
      if (dist > 0.08 && nextSpd < 0.14) nextSpd = Math.min(0.14, dist / Math.max(dt, 0.016));

      const instAccel = (nextSpd - prevSpd) / Math.max(dt, 1e-4);
      a.accel += (clamp(instAccel, -AGV_MAX_DECEL, AGV_MAX_ACCEL) - a.accel) * pitchBlend;
      a.pitch = evalAgvSuspensionPitch(a.accel);

      const step = Math.min(dist, nextSpd * dt);
      a.x += (dx / dist) * step;
      a.z += (dz / dist) * step;
      a.curSpeed = nextSpd;
      // Exact no-slip rolling wheel kinematics: dTheta = ds / wheelRadius
      a.wheelAngle += step / AGV_WHEEL_RADIUS;
    }
  }

  // ===================== Plant-Floor Worker Staffing (crew_workers.glb) =====================
  function computeWorkerAssignments(fState, simState) {
    const requestedShifts =
      (simState && simState.orgHiring && simState.orgHiring.activeShifts) ||
      fState.activeShifts ||
      1;
    const shifts = Math.max(1, Math.min(3, Math.round(requestedShifts)));
    fState.activeShifts = shifts;

    if (
      fState.workerLayoutVersion === fState.layoutVersion &&
      fState.workerShiftCount === shifts &&
      Array.isArray(fState.workerAssignments)
    ) {
      return fState.workerAssignments;
    }
    if (!fState.agvAisleZs || fState.agvLayoutVersion !== fState.layoutVersion) {
      fState.agvAisleZs = findOpenAisleRows(fState);
    }

    const W = fState.width;
    const H = fState.height;
    const isLarge = fState.stage >= 4 || fState.surgeDensity;
    const baseMaxWorkers = isLarge ? 12 : 8;
    const shiftBonusCap = shifts === 3 ? (isLarge ? 8 : 6) : shifts === 2 ? 4 : 0;
    const maxWorkers = baseMaxWorkers + shiftBonusCap;
    const aisleZs = fState.agvAisleZs || [];

    function localToWorld(m, lx, lz) {
      // Matches DIR_ROT_Y = [PI/2, 0, -PI/2, PI]: local +X -> (DX[dir], DZ[dir]), local +Z -> (-DZ[dir], DX[dir])
      const fx = DX[m.dir];
      const fz = DZ[m.dir];
      const rx = -DZ[m.dir];
      const rz = DX[m.dir];
      return {
        x: m.x + 0.5 + fx * lx + rx * lz,
        z: m.z + 0.5 + fz * lx + rz * lz
      };
    }

    function isSpotClear(wx, wz, placed) {
      if (wx < -0.6 || wx > W + 0.6 || wz < -0.6 || wz > H + 0.6) return false;
      const tx = Math.floor(wx);
      const tz = Math.floor(wz);
      if (inBounds(fState, tx, tz) && getMachineAt(fState, tx, tz) !== null) return false;
      for (let a = 0; a < aisleZs.length; a++) {
        if (Math.abs(wz - aisleZs[a]) < 0.58) return false;
      }
      for (let p = 0; p < placed.length; p++) {
        if (Math.hypot(placed[p].x - wx, placed[p].z - wz) < 0.85) return false;
      }
      return true;
    }

    // Rank staffable machines so aisle-facing CNC Mills, Assembly Cells, and Leak Testers get staffed first;
    // 2nd Shift expands staffing to Wash/Anodize & Palletizer Docks; 3rd Shift adds Billet Feeders
    const candidates = [];
    for (let i = 0; i < fState.machineIds.length; i++) {
      const m = fState.machines[fState.machineIds[i]];
      if (!m) continue;
      const isCore =
        m.type === "cnc_mill" ||
        m.type === "swiss_lathe" ||
        m.type === "assembly_cell" ||
        m.type === "leak_tester";
      const isShift2 = shifts >= 2 && (m.type === "wash_anodize" || m.type === "palletizer");
      const isShift3 = shifts >= 3 && m.type === "billet_feeder";
      if (!isCore && !isShift2 && !isShift3) {
        continue;
      }
      let minAisleDist = 99;
      for (let a = 0; a < aisleZs.length; a++) {
        const d = Math.abs((m.z + 0.5) - aisleZs[a]);
        if (d < minAisleDist) minAisleDist = d;
      }
      const typeWeight =
        m.type === "cnc_mill" ? 0 :
        m.type === "assembly_cell" ? 1 :
        m.type === "leak_tester" ? 2 :
        m.type === "swiss_lathe" ? 3 :
        m.type === "palletizer" ? 4 :
        m.type === "wash_anodize" ? 5 : 6;
      candidates.push({ m: m, isCore: isCore, score: (isCore ? 0 : 10) + minAisleDist * 2 + typeWeight * 0.25 + m.x * 0.01 });
    }
    candidates.sort(function (a, b) { return a.score - b.score; });

    const dirBaseRotY = [Math.PI * 0.5, 0, -Math.PI * 0.5, Math.PI];
    const assignments = [];
    let corePlaced = 0;

    for (let i = 0; i < candidates.length && assignments.length < maxWorkers; i++) {
      const m = candidates[i].m;
      let archetype = "worker_machinist";
      let role = "cnc_operator";
      let animMode = "hmi_console";
      let lx = 0.42;
      let lz = 0.88;
      let localFaceYaw = Math.PI; // Worker GLB forward is +Z; PI faces -Z (toward machine!)
      let hasSupervisorConsole = false;
      let consoleLocal = null;

      if (m.type === "cnc_mill") {
        archetype = "worker_machinist";
        role = "cnc_operator";
        animMode = "hmi_console";
        lx = 0.42;
        lz = 0.88;
        localFaceYaw = Math.PI + 0.14;
      } else if (m.type === "swiss_lathe") {
        archetype = "worker_machinist";
        role = "cnc_operator";
        animMode = "hmi_console";
        lx = 0.34;
        lz = 0.86;
        localFaceYaw = Math.PI + 0.12;
      } else if (m.type === "assembly_cell") {
        if (m.tier <= 2) {
          archetype = m.tier === 1 ? "worker_carpenter" : "worker_machinist";
          role = m.tier === 1 ? "bench_operator" : "cobot_operator";
          animMode = "assembly";
          lx = 0.0;
          lz = 0.86;
          localFaceYaw = Math.PI;
        } else {
          // Tier 3+ full 6-Axis Robotics: human steps cleanly out to a freestanding QC/Supervisor SCADA console!
          archetype = "worker_mechanic";
          role = "qc_supervisor";
          animMode = "qc_supervisor";
          lx = -0.64;
          lz = 1.02;
          localFaceYaw = Math.PI - 0.56;
          hasSupervisorConsole = true;
          consoleLocal = { x: -0.26, z: 0.64 };
        }
      } else if (m.type === "leak_tester") {
        archetype = "worker_mechanic";
        role = "leak_inspector";
        animMode = "caliper_inspect";
        lx = -0.46; // Stands clear of red Quarantine Scrap Bin at x=-0.23..+0.23
        lz = 0.84;
        localFaceYaw = Math.PI - 0.35;
      } else if (m.type === "wash_anodize") {
        archetype = "worker_machinist";
        role = "anodize_tech";
        animMode = "hmi_console";
        lx = 0.24;
        lz = 0.88;
        localFaceYaw = Math.PI + 0.10;
      } else if (m.type === "palletizer") {
        archetype = "worker_carpenter";
        role = "dock_coordinator";
        animMode = "assembly";
        lx = -0.28;
        lz = 0.90;
        localFaceYaw = Math.PI - 0.18;
      } else if (m.type === "billet_feeder") {
        archetype = "worker_carpenter";
        role = "material_handler";
        animMode = "assembly";
        lx = 0.22;
        lz = 0.88;
        localFaceYaw = Math.PI + 0.12;
      }

      let sideSign = 1;
      let worldPos = localToWorld(m, lx, lz);
      if (!isSpotClear(worldPos.x, worldPos.z, assignments)) {
        sideSign = -1;
        worldPos = localToWorld(m, lx, -lz);
        if (!isSpotClear(worldPos.x, worldPos.z, assignments)) {
          continue;
        }
      }

      const finalLocalYaw = sideSign === 1 ? localFaceYaw : (localFaceYaw - Math.PI);
      const worldRotY = normalizeAngle(dirBaseRotY[m.dir] + finalLocalYaw);
      let consolePos = null;
      if (hasSupervisorConsole && consoleLocal) {
        consolePos = localToWorld(m, consoleLocal.x, consoleLocal.z * sideSign);
      }

      if (candidates[i].isCore && corePlaced < baseMaxWorkers) {
        corePlaced++;
      }

      assignments.push({
        id: "staff_" + m.id,
        machineId: m.id,
        machineType: m.type,
        machineTier: m.tier,
        archetype: archetype,
        role: role,
        animMode: animMode,
        x: Number(worldPos.x.toFixed(3)),
        z: Number(worldPos.z.toFixed(3)),
        rotY: Number(worldRotY.toFixed(3)),
        hasSupervisorConsole: hasSupervisorConsole,
        consolePos: consolePos ? { x: Number(consolePos.x.toFixed(3)), z: Number(consolePos.z.toFixed(3)) } : null,
        phase: (m.id * 1.37) % (Math.PI * 2)
      });
    }

    fState.baseShiftWorkerCount = Math.max(4, corePlaced || assignments.length);
    fState.workerAssignments = assignments;
    fState.workerLayoutVersion = fState.layoutVersion;
    fState.workerShiftCount = shifts;
    return assignments;
  }

  function computeFlowState(m) {
    if (!m || m.type === "conveyor") return "optimal";
    if (typeof m.health === "number" && m.health < 25) return "worn";
    const util = typeof m.utilization === "number" ? m.utilization : 0;
    if (m.status === "blocked" || util >= 85 || (m.inputQueue && m.inputQueue.length >= 3 && util >= 70)) {
      return "bottleneck";
    }
    if (util < 35 || (m.status === "starved" && util < 45 && (!m.inputQueue || m.inputQueue.length === 0))) {
      return "starved";
    }
    return "optimal";
  }

  function createMachineObj(id, type, x, z, dir, tier, health) {
    const t = Math.max(1, Math.min((MACHINE_CATALOG[type] && MACHINE_CATALOG[type].maxTier) || 1, tier || 1));
    const clampedHealth = typeof health === "number" && !Number.isNaN(health)
      ? Math.max(0, Math.min(100, Number(health)))
      : 100;
    const obj = {
      id: id,
      type: type,
      x: x,
      z: z,
      dir: ((dir % 4) + 4) % 4,
      tier: t,
      status: "running", // "running" | "starved" | "blocked"
      health: clampedHealth,
      utilization: type === "conveyor" ? 0 : 50,
      utilEma: 0.5,
      flowState: clampedHealth < 25 && type !== "conveyor" ? "worn" : "optimal",
      inputQueue: [], // staged part payloads { stage, qa }
      outputBuffer: [], // completed items waiting to enter downstream tile
      workTimer: 0,
      animPhase: 0,
      torqueFlash: 0,
      spawnLaneCursor: 0,
      processedCount: 0,
      scrapCount: 0,
      activeTime: 0,
      starvedTime: 0,
      blockedTime: 0,
      totalTime: 0,
      oee: 0.92,
      availability: 0.96,
      performance: 0.96,
      quality: 0.99,
      liveUph: 0,
      recentOut: 0,
      windowTimer: 0
    };
    return obj;
  }

  function placeMachine(fState, type, x, z, dir, opts) {
    const o = opts || {};
    const def = MACHINE_CATALOG[type];
    if (!def) return { ok: false, reason: "Unknown machine type." };
    if (!inBounds(fState, x, z)) return { ok: false, reason: "Tile out of factory floor bounds." };
    const idx = tileIndex(fState.width, x, z);
    if (fState.grid[idx] !== null) {
      return { ok: false, reason: "Tile (" + x + ", " + z + ") is already occupied." };
    }
    const cost = o.free ? 0 : def.cost;
    if (!o.free && !o.sandbox && typeof o.cash === "number" && o.cash < cost) {
      return { ok: false, reason: "Insufficient cash ($" + cost.toLocaleString() + " required)." };
    }

    const id = fState.nextMachineId++;
    const m = createMachineObj(id, type, x, z, dir || 1, o.tier || 1, o.health);
    fState.grid[idx] = id;
    fState.machines[id] = m;
    fState.machineIds.push(id);
    fState.capexSpent += cost;
    fState.layoutVersion++;
    return {
      ok: true,
      machine: m,
      cost: cost,
      cashDelta: o.free || o.sandbox ? 0 : -cost
    };
  }

  function getMachineAt(fState, x, z) {
    if (!inBounds(fState, x, z)) return null;
    const id = fState.grid[tileIndex(fState.width, x, z)];
    return id !== null ? fState.machines[id] || null : null;
  }

  function rotateMachine(fState, machineId, newDir) {
    const m = fState.machines[machineId];
    if (!m) return { ok: false, reason: "Machine not found." };
    m.dir = typeof newDir === "number" ? ((newDir % 4) + 4) % 4 : (m.dir + 1) % 4;
    fState.layoutVersion++;
    return { ok: true, machine: m };
  }

  function demolishMachine(fState, x, z, opts) {
    const o = opts || {};
    if (!inBounds(fState, x, z)) return { ok: false, reason: "Out of bounds." };
    const idx = tileIndex(fState.width, x, z);
    const id = fState.grid[idx];
    if (id === null) return { ok: false, reason: "No machine on this tile." };
    const m = fState.machines[id];
    const def = MACHINE_CATALOG[m.type];
    let invested = def ? def.cost : 0;
    if (m.type === "assembly_cell") {
      for (let t = 1; t < m.tier; t++) invested += ROBOTICS_TIERS[t].upgradeCost;
    } else if (m.type === "conveyor") {
      for (let t = 1; t < m.tier; t++) invested += CONVEYOR_TIERS[t].upgradeCost;
    } else if (m.type === "cnc_mill") {
      for (let t = 1; t < m.tier; t++) invested += CNC_TIERS[t].upgradeCost;
    }
    const refund = Math.round(invested * 0.75);

    // Clear parts currently on this tile
    const pool = fState.parts;
    for (let i = 0; i < pool.highWater; i++) {
      if (pool.active[i] && pool.tile[i] === idx) {
        freePart(pool, i);
      }
    }
    fState.tileCounts[idx] = 0;
    for (let l = 0; l < SUB_LANES; l++) fState.tileLaneCounts[idx * SUB_LANES + l] = 0;

    fState.grid[idx] = null;
    delete fState.machines[id];
    const pos = fState.machineIds.indexOf(id);
    if (pos !== -1) fState.machineIds.splice(pos, 1);
    fState.layoutVersion++;
    return {
      ok: true,
      removedType: m.type,
      refund: refund,
      cashDelta: o.sandbox ? 0 : refund
    };
  }

  function upgradeMachine(fState, machineId, opts) {
    const o = opts || {};
    const m = fState.machines[machineId];
    if (!m) return { ok: false, reason: "Machine not found." };
    const def = MACHINE_CATALOG[m.type];
    if (!def || m.tier >= (def.maxTier || 1)) {
      return { ok: false, reason: "Machine is already at maximum tier." };
    }
    const spec = getMachineSpec(m.type, m.tier);
    const bonuses = o.simState ? computeStaffBonuses(o.simState) : null;
    const capexMult = typeof o.capexMult === "number"
      ? o.capexMult
      : (bonuses ? bonuses.upgradeCapexMult : 1.0);
    const baseCost = spec.nextUpgradeCost || 0;
    const cost = o.free ? 0 : Math.round(baseCost * capexMult);
    if (!o.free && !o.sandbox && typeof o.cash === "number" && o.cash < cost) {
      return { ok: false, reason: "Need $" + cost.toLocaleString() + " to upgrade to Tier " + (m.tier + 1) + "." };
    }
    m.tier += 1;
    fState.capexSpent += cost;
    fState.layoutVersion++;
    return {
      ok: true,
      machine: m,
      newSpec: getMachineSpec(m.type, m.tier),
      baseCost: baseCost,
      capexDiscountPct: bonuses ? bonuses.upgradeCapexDiscountPct : Math.round((1 - capexMult) * 100),
      cost: cost,
      cashDelta: o.free || o.sandbox ? 0 : -cost
    };
  }

  function expandFactoryGrid(fState, targetStage) {
    const nextStage = Math.max(fState.stage, Math.min(5, targetStage || fState.stage));
    if (nextStage === fState.stage) return { ok: true, expanded: false };
    const cfg = STAGE_GRIDS[nextStage];
    const oldW = fState.width;
    const oldH = fState.height;
    const newW = cfg.width;
    const newH = cfg.height;
    const newSize = newW * newH;
    const newGrid = new Array(newSize).fill(null);
    const newTileCounts = new Uint16Array(newSize);
    const newTileLaneCounts = new Uint8Array(newSize * SUB_LANES);

    for (let z = 0; z < oldH; z++) {
      for (let x = 0; x < oldW; x++) {
        const oldIdx = z * oldW + x;
        const newIdx = z * newW + x;
        newGrid[newIdx] = fState.grid[oldIdx];
        newTileCounts[newIdx] = fState.tileCounts[oldIdx];
        for (let l = 0; l < SUB_LANES; l++) {
          newTileLaneCounts[newIdx * SUB_LANES + l] = fState.tileLaneCounts[oldIdx * SUB_LANES + l];
        }
      }
    }
    // Remap active part tile indices
    const pool = fState.parts;
    for (let i = 0; i < pool.highWater; i++) {
      if (!pool.active[i]) continue;
      const ot = pool.tile[i];
      const ox = ot % oldW;
      const oz = (ot - ox) / oldW;
      pool.tile[i] = oz * newW + ox;
    }

    fState.stage = nextStage;
    fState.facilityName = cfg.name;
    fState.sqft = cfg.sqft;
    fState.width = newW;
    fState.height = newH;
    fState.grid = newGrid;
    fState.tileCounts = newTileCounts;
    fState.tileLaneCounts = newTileLaneCounts;
    fState.laneHeads = new Int32Array(newSize * SUB_LANES).fill(-1);
    fState.layoutVersion++;
    return { ok: true, expanded: true, width: newW, height: newH };
  }

  function computePartWorldCoords(fState, id) {
    const pool = fState.parts;
    const tIdx = pool.tile[id];
    const w = fState.width;
    const tz = (tIdx / w) | 0;
    const tx = tIdx - tz * w;
    const dir = pool.dir[id];
    const fromDir = pool.fromDir[id];
    const p = pool.progress[id];
    const laneOff = LANE_OFFSETS[pool.lane[id]] || 0;

    const dxDir = DX[dir];
    const dzDir = DZ[dir];
    const perpX = -dzDir;
    const perpZ = dxDir;

    let wx, wz;
    if (fromDir !== dir && ((fromDir + 2) & 3) !== dir) {
      // Smooth quadratic Bezier corner turn through tile center
      const dxf = DX[fromDir];
      const dzf = DZ[fromDir];
      const entryX = tx + 0.5 - dxf * 0.5 + (-dzf) * laneOff;
      const entryZ = tz + 0.5 - dzf * 0.5 + dxf * laneOff;
      const exitX = tx + 0.5 + dxDir * 0.5 + perpX * laneOff;
      const exitZ = tz + 0.5 + dzDir * 0.5 + perpZ * laneOff;
      const ctrlX = tx + 0.5 + perpX * laneOff * 0.35;
      const ctrlZ = tz + 0.5 + perpZ * laneOff * 0.35;
      const inv = 1 - p;
      const inv2 = inv * inv;
      const mid = 2 * inv * p;
      const p2 = p * p;
      wx = inv2 * entryX + mid * ctrlX + p2 * exitX;
      wz = inv2 * entryZ + mid * ctrlZ + p2 * exitZ;
    } else {
      const pOff = p - 0.5;
      wx = tx + 0.5 + dxDir * pOff + perpX * laneOff;
      wz = tz + 0.5 + dzDir * pOff + perpZ * laneOff;
    }

    // Rest flush on top of spinning galvanized steel rollers (center y=0.855 + r=0.032 = 0.887m)
    let wy = 0.887;
    if (pool.qa[id] === 2) {
      const s = Math.min(1, pool.scrapTimer[id] * 1.8);
      wx += perpX * (0.28 + s * 0.55);
      wz += perpZ * (0.28 + s * 0.55);
      wy = 0.887 + Math.sin(s * Math.PI) * 0.18 - s * 0.38;
    }

    pool.x[id] = wx;
    pool.y[id] = wy;
    pool.z[id] = wz;
  }

  function spawnPartOnTile(fState, x, z, stage, dir, fromDir, lane, qa, initialProgress) {
    if (!inBounds(fState, x, z)) return -1;
    const idx = tileIndex(fState.width, x, z);
    const id = allocPart(fState.parts);
    if (id === -1) return -1;
    const pool = fState.parts;
    pool.stage[id] = stage;
    pool.tile[id] = idx;
    pool.progress[id] = initialProgress != null ? initialProgress : 0.05;
    pool.vel[id] = fState.surgeDensity ? 2.6 : 1.05;
    pool.lane[id] = lane % SUB_LANES;
    pool.dir[id] = dir;
    pool.fromDir[id] = fromDir != null ? fromDir : dir;
    pool.qa[id] = qa || 0;
    pool.scrapTimer[id] = 0;
    fState.tileCounts[idx]++;
    fState.tileLaneCounts[idx * SUB_LANES + (lane % SUB_LANES)]++;
    computePartWorldCoords(fState, id);
    return id;
  }

  function getConveyorCapacity(m, surgeDensity) {
    const spec = getMachineSpec("conveyor", m.tier);
    const perLane = surgeDensity ? Math.max(4, spec.slotsPerLane + 1) : spec.slotsPerLane;
    return perLane * SUB_LANES;
  }

  function tryEmitToForward(fState, m, stage, qa) {
    const nx = m.x + DX[m.dir];
    const nz = m.z + DZ[m.dir];
    const target = getMachineAt(fState, nx, nz);
    if (!target) return false;
    const nIdx = tileIndex(fState.width, nx, nz);

    if (target.type === "conveyor") {
      const cap = getConveyorCapacity(target, fState.surgeDensity);
      if (fState.tileCounts[nIdx] >= cap) return false;
      // Pick least crowded sub-lane
      let bestLane = m.spawnLaneCursor % SUB_LANES;
      let bestCount = fState.tileLaneCounts[nIdx * SUB_LANES + bestLane];
      for (let k = 1; k < SUB_LANES; k++) {
        const l = (m.spawnLaneCursor + k) % SUB_LANES;
        const c = fState.tileLaneCounts[nIdx * SUB_LANES + l];
        if (c < bestCount) {
          bestCount = c;
          bestLane = l;
        }
      }
      const perLaneCap = Math.ceil(cap / SUB_LANES);
      if (bestCount >= perLaneCap) return false;
      m.spawnLaneCursor = (bestLane + 1) % SUB_LANES;
      const pid = spawnPartOnTile(fState, nx, nz, stage, target.dir, m.dir, bestLane, qa, 0.02);
      return pid !== -1;
    }

    // Direct machine-to-machine handoff
    return tryAcceptIntoMachine(fState, target, stage, qa);
  }

  function tryAcceptIntoMachine(fState, m, stage, qa) {
    if (m.type === "buffer_bin") {
      if (m.inputQueue.length >= MACHINE_CATALOG.buffer_bin.capacity) return false;
      m.inputQueue.push({ stage: stage, qa: qa });
      return true;
    }
    if (m.type === "palletizer") {
      if (m.inputQueue.length >= 16) return false;
      m.inputQueue.push({ stage: stage, qa: qa });
      return true;
    }
    if (m.type === "billet_feeder") return false;
    // Processing machines accept compatible input stages cleanly
    const maxQueue = fState.surgeDensity ? 12 : 6;
    if (m.inputQueue.length >= maxQueue) return false;
    m.inputQueue.push({ stage: stage, qa: qa });
    return true;
  }

  function stepFactory(fState, dt, simState) {
    const t0 = typeof performance !== "undefined" ? performance.now() : Date.now();
    const clampedDt = Math.min(0.1, Math.max(0.001, dt || 0.016));
    fState.simTime += clampedDt;
    const bonuses = computeStaffBonuses(simState);
    const shiftMult = bonuses.shiftThroughputMult || 1.0;
    if (shiftMult !== (fState.shiftThroughputMult || 1.0)) {
      fState.prevShiftMult = fState.shiftThroughputMult || 1.0;
      fState.shiftThroughputMult = shiftMult;
      fState.shiftChangedAt = fState.simTime;
    }
    if ((bonuses.activeShifts || 1) !== (fState.activeShifts || 1) || fState.workerShiftCount !== (bonuses.activeShifts || 1)) {
      fState.activeShifts = bonuses.activeShifts || 1;
      computeWorkerAssignments(fState, simState);
    }
    const pool = fState.parts;
    const w = fState.width;
    const surgeMult = fState.surgeDensity ? 4.8 : 1.0;

    let shippedThisTick = 0;
    let scrapThisTick = 0;
    let revenueThisTick = 0;

    // 1. Advance all live moving parts on spinning roller conveyors with O(N) zero-GC anti-overlap queue physics!
    const bucketCap = fState.grid.length * SUB_LANES;
    let laneBuckets = fState.laneHeads;
    if (!laneBuckets || laneBuckets.length !== bucketCap) {
      laneBuckets = new Int32Array(bucketCap);
      laneBuckets.fill(-1);
      fState.laneHeads = laneBuckets;
    }
    let activeBuckets = fState.activeBuckets;
    if (!activeBuckets || activeBuckets.length !== bucketCap) {
      activeBuckets = new Int32Array(bucketCap);
      fState.activeBuckets = activeBuckets;
    }
    const partNext = fState.partNext || (fState.partNext = new Int32Array(MAX_PARTS));
    let activeBucketCount = 0;

    const poolActive = pool.active;
    const poolQa = pool.qa;
    const poolTile = pool.tile;
    const poolLane = pool.lane;
    const poolProgress = pool.progress;
    const poolVel = pool.vel;
    const grid = fState.grid;
    const machines = fState.machines;
    const tileCounts = fState.tileCounts;
    const tileLaneCounts = fState.tileLaneCounts;
    const highWater = pool.highWater;

    // Pre-pass: handle scrap diverts + orphaned cleanup, and bucket conveyor parts per (tile, lane) descending by progress
    for (let i = 0; i < highWater; i++) {
      if (!poolActive[i]) continue;

      if (poolQa[i] === 2) {
        pool.scrapTimer[i] += clampedDt;
        computePartWorldCoords(fState, i);
        if (pool.scrapTimer[i] >= 0.65) {
          const idx = poolTile[i];
          if (tileCounts[idx] > 0) tileCounts[idx]--;
          const lIdx = idx * SUB_LANES + poolLane[i];
          if (tileLaneCounts[lIdx] > 0) tileLaneCounts[lIdx]--;
          freePart(pool, i);
        }
        continue;
      }

      const tIdx = poolTile[i];
      const mId = grid[tIdx];
      const conv = mId !== null ? machines[mId] : null;
      if (!conv || conv.type !== "conveyor") {
        if (tileCounts[tIdx] > 0) tileCounts[tIdx]--;
        freePart(pool, i);
        continue;
      }

      const bKey = tIdx * SUB_LANES + poolLane[i];
      const pVal = poolProgress[i];
      const head = laneBuckets[bKey];
      if (head === -1) {
        activeBuckets[activeBucketCount++] = bKey;
        partNext[i] = -1;
        laneBuckets[bKey] = i;
      } else if (pVal >= poolProgress[head]) {
        partNext[i] = head;
        laneBuckets[bKey] = i;
      } else {
        let prev = head;
        let cur = partNext[head];
        while (cur !== -1 && poolProgress[cur] > pVal) {
          prev = cur;
          cur = partNext[cur];
        }
        partNext[prev] = i;
        partNext[i] = cur;
      }
    }

    // Physical anti-overlap queue integration front-to-back along ONLY non-empty active (tile, lane) buckets!
    const minSpacing = fState.surgeDensity ? 0.16 : 0.28;
    const minSpacingFar = minSpacing * 1.45;
    const invSpacingBand = 1 / (minSpacing * 0.45);
    const rollerAccelDt = 14.0 * clampedDt;
    const rollerBrakeDt = 16.0 * clampedDt;
    const baseBeltScale = bonuses.globalSpeed * shiftMult;
    for (let bi = 0; bi < activeBucketCount; bi++) {
      const bKey = activeBuckets[bi];
      let i = laneBuckets[bKey];
      laneBuckets[bKey] = -1;
      if (i === -1) continue;
      const tIdx = (bKey / SUB_LANES) | 0;
      const lane = bKey - tIdx * SUB_LANES;
      const mId = grid[tIdx];
      const conv = mId !== null ? machines[mId] : null;
      if (!conv) continue;

      const spec = getMachineSpec("conveyor", conv.tier);
      const beltSpeed = spec.speed * baseBeltScale * (conv.tier >= 2 ? bonuses.robotSpeed : 1.0);
      let leaderProg = 2.0; // No leader ahead on this tile initially
      let leaderVel = beltSpeed;

      while (i !== -1) {
        const nextInBucket = partNext[i];
        let targetSpeed = beltSpeed;
        const curP = poolProgress[i];

        if (leaderProg < 1.5) {
          const gap = leaderProg - curP;
          if (gap <= minSpacingFar) {
            let frac = (gap - minSpacing) * invSpacingBand;
            if (frac < 0) frac = 0;
            else if (frac > 1) frac = 1;
            const blend = leaderVel + (beltSpeed - leaderVel) * frac;
            if (blend < targetSpeed) targetSpeed = blend;
            if (gap <= minSpacing) {
              const slowed = leaderVel * 0.85;
              if (slowed < targetSpeed) targetSpeed = slowed;
            }
          }
        }

        let v = poolVel[i];
        if (v < targetSpeed) {
          v = v + rollerAccelDt;
          if (v > targetSpeed) v = targetSpeed;
        } else {
          v = v - rollerBrakeDt;
          if (v < targetSpeed) v = targetSpeed;
        }
        poolVel[i] = v;

        let nextP = curP + v * clampedDt;
        if (leaderProg < 1.5 && nextP > leaderProg - minSpacing) {
          nextP = Math.max(curP, leaderProg - minSpacing);
          if (leaderVel < poolVel[i]) poolVel[i] = leaderVel;
        }

        if (nextP < 1.0) {
          poolProgress[i] = nextP;
          computePartWorldCoords(fState, i);
          leaderProg = nextP;
          leaderVel = poolVel[i];
        } else {
          // Reached exit of conveyor tile -> hand off to forward tile or station
          const nx = conv.x + DX[conv.dir];
          const nz = conv.z + DZ[conv.dir];
          const nextM = getMachineAt(fState, nx, nz);
          if (!nextM) {
            poolProgress[i] = Math.min(0.95, leaderProg - minSpacing);
            poolVel[i] = 0;
            conv.status = "blocked";
            computePartWorldCoords(fState, i);
            leaderProg = poolProgress[i];
            leaderVel = 0;
            i = nextInBucket;
            continue;
          }
          const nIdx = nz * w + nx;
          if (nextM.type === "conveyor") {
            const cap = getConveyorCapacity(nextM, fState.surgeDensity);
            const perLaneCap = Math.ceil(cap / SUB_LANES);
            if (tileCounts[nIdx] < cap && tileLaneCounts[nIdx * SUB_LANES + lane] < perLaneCap) {
              if (tileCounts[tIdx] > 0) tileCounts[tIdx]--;
              if (tileLaneCounts[tIdx * SUB_LANES + lane] > 0) tileLaneCounts[tIdx * SUB_LANES + lane]--;
              poolTile[i] = nIdx;
              poolProgress[i] = Math.min(0.25, nextP - 1.0);
              pool.fromDir[i] = conv.dir;
              pool.dir[i] = nextM.dir;
              tileCounts[nIdx]++;
              tileLaneCounts[nIdx * SUB_LANES + lane]++;
              computePartWorldCoords(fState, i);
              leaderProg = 1.0 + poolProgress[i];
              leaderVel = poolVel[i];
            } else {
              poolProgress[i] = Math.min(0.95, leaderProg - minSpacing);
              poolVel[i] = 0;
              conv.status = "blocked";
              computePartWorldCoords(fState, i);
              leaderProg = poolProgress[i];
              leaderVel = 0;
            }
          } else {
            if (tryAcceptIntoMachine(fState, nextM, pool.stage[i], poolQa[i])) {
              if (tileCounts[tIdx] > 0) tileCounts[tIdx]--;
              if (tileLaneCounts[tIdx * SUB_LANES + lane] > 0) tileLaneCounts[tIdx * SUB_LANES + lane]--;
              freePart(pool, i);
            } else {
              poolProgress[i] = Math.min(0.95, leaderProg - minSpacing);
              poolVel[i] = 0;
              conv.status = "blocked";
              computePartWorldCoords(fState, i);
              leaderProg = poolProgress[i];
              leaderVel = 0;
            }
          }
        }
        i = nextInBucket;
      }
    }

    // 2. Step all machines (production, robotics cycle, leak test, palletizer shipping, OEE)
    const utilAlpha = 1 - Math.exp(-clampedDt / 2.4);
    const downtimeFactor = Math.max(0.4, 1 - (bonuses.downtimeReductionPct || 0) / 100);
    const oeeLift = (bonuses.oeeBoostPct || 0) / 100;
    const surgeNorm = fState.surgeDensity ? 0.4 : 1.0;
    const wearMult = bonuses.wearRateMult || 1.0;
    for (let k = 0; k < fState.machineIds.length; k++) {
      const m = fState.machines[fState.machineIds[k]];
      if (!m) continue;
      m.totalTime += clampedDt;
      m.windowTimer += clampedDt;
      if (m.torqueFlash > 0) m.torqueFlash = Math.max(0, m.torqueFlash - clampedDt * 3.5);

      if (m.type === "conveyor") {
        const idx = tileIndex(w, m.x, m.z);
        const cap = getConveyorCapacity(m, fState.surgeDensity);
        if (fState.tileCounts[idx] >= cap) {
          m.status = "blocked";
          m.blockedTime += clampedDt;
        } else if (fState.tileCounts[idx] > 0) {
          m.status = "running";
          m.activeTime += clampedDt;
        } else {
          m.status = "starved";
          m.starvedTime += clampedDt;
        }
        m.availability = m.totalTime > 0 ? Math.min(1, (m.activeTime + m.starvedTime * 0.5) / m.totalTime) : 1;
        m.performance = m.status === "running" ? 0.96 : 0.72;
        m.quality = 1.0;
        m.oee = m.availability * m.performance * m.quality;
        continue;
      }

      const spec = getMachineSpec(m.type, m.tier);
      let speedMult = bonuses.globalSpeed * shiftMult * surgeMult;
      if (m.type === "cnc_mill" || m.type === "swiss_lathe") speedMult *= bonuses.machiningSpeed;
      else if (m.type === "assembly_cell") speedMult *= m.tier <= 2 ? bonuses.manualAsmSpeed : bonuses.robotSpeed;
      else if (m.type === "billet_feeder" || m.type === "palletizer") speedMult *= bonuses.robotSpeed;

      // Worn tooling (<25% health) throttles machine throughput by -35% until serviced
      if (typeof m.health === "number" && m.health < 25) {
        speedMult *= 0.65;
      }

      const effCycle = Math.max(0.018, (spec.cycleSec || 0.5) / speedMult);

      // Flush buffered output first
      if (m.outputBuffer.length > 0) {
        const head = m.outputBuffer[0];
        if (tryEmitToForward(fState, m, head.stage, head.qa)) {
          m.outputBuffer.shift();
        }
      }

      if (m.type === "billet_feeder") {
        if (m.outputBuffer.length >= 2) {
          m.status = "blocked";
          m.blockedTime += clampedDt;
        } else {
          m.status = "running";
          m.activeTime += clampedDt;
          m.workTimer += clampedDt;
          m.animPhase += clampedDt * (1.8 / Math.max(0.12, effCycle));
          // In surge mode or multi-shift, allow higher burst emission across sub-lanes
          let burst = 0;
          const maxBurst = Math.ceil((fState.surgeDensity ? 4 : 2) * shiftMult);
          while (m.workTimer >= effCycle && burst < maxBurst && m.outputBuffer.length < 2) {
            m.workTimer -= effCycle;
            burst++;
            if (!tryEmitToForward(fState, m, 0, 0)) {
              m.outputBuffer.push({ stage: 0, qa: 0 });
            } else {
              m.processedCount++;
              m.recentOut++;
              fState.totalSpawned++;
            }
          }
        }
      } else if (m.type === "buffer_bin") {
        if (m.inputQueue.length > 0) {
          const item = m.inputQueue[0];
          if (tryEmitToForward(fState, m, item.stage, item.qa)) {
            m.inputQueue.shift();
            m.processedCount++;
            m.recentOut++;
            m.status = "running";
            m.activeTime += clampedDt;
          } else {
            m.status = "blocked";
            m.blockedTime += clampedDt;
          }
        } else {
          m.status = "starved";
          m.starvedTime += clampedDt;
        }
      } else if (m.type === "palletizer") {
        if (m.inputQueue.length === 0) {
          m.status = "starved";
          m.starvedTime += clampedDt;
        } else {
          m.status = "running";
          m.activeTime += clampedDt;
          m.workTimer += clampedDt;
          m.animPhase += clampedDt * 2.8;
          let burst = 0;
          const maxPalBurst = Math.ceil(6 * shiftMult);
          while (m.workTimer >= effCycle && m.inputQueue.length > 0 && burst < maxPalBurst) {
            m.workTimer -= effCycle;
            burst++;
            m.inputQueue.shift();
            m.processedCount++;
            m.recentOut++;
            fState.totalShipped++;
            shippedThisTick++;
            revenueThisTick += fState.unitMarginUsd;
            fState.liveRevenueUsd += fState.unitMarginUsd;
            fState.shippedWindow.push(fState.simTime);
          }
        }
      } else {
        // Processing machines: cnc_mill, swiss_lathe, wash_anodize, assembly_cell, leak_tester
        if (m.outputBuffer.length >= 2) {
          m.status = "blocked";
          m.blockedTime += clampedDt;
        } else if (m.inputQueue.length === 0) {
          m.status = "starved";
          m.starvedTime += clampedDt;
        } else {
          m.status = "running";
          m.activeTime += clampedDt;
          m.workTimer += clampedDt;
          m.animPhase += clampedDt * (m.type === "assembly_cell" ? (1.6 + m.tier * 0.7) : 2.5);
          let burst = 0;
          const maxProcBurst = Math.ceil(4 * shiftMult);
          while (m.workTimer >= effCycle && m.inputQueue.length > 0 && m.outputBuffer.length < 2 && burst < maxProcBurst) {
            m.workTimer -= effCycle;
            burst++;
            const item = m.inputQueue.shift();
            let outStage = item.stage;
            if (m.type === "cnc_mill") outStage = Math.max(1, item.stage);
            else if (m.type === "swiss_lathe") outStage = item.stage === 0 ? 1 : Math.min(2, item.stage + 1);
            else if (m.type === "wash_anodize") outStage = Math.max(2, item.stage);
            else if (m.type === "assembly_cell") {
              outStage = 3;
              m.torqueFlash = 1.0;
            } else if (m.type === "leak_tester") {
              outStage = 3;
            }

            // Quality / FPY check
            const baseScrap = 1 - (spec.fpy || 0.99);
            const effScrap = baseScrap * bonuses.scrapMultiplier;
            const isScrap = nextRand(fState) < effScrap;

            if (isScrap && m.type === "leak_tester") {
              m.scrapCount++;
              fState.totalScrap++;
              scrapThisTick++;
              // Spawn a visible scrap part kicking sideways into Quarantine Bin!
              spawnPartOnTile(fState, m.x, m.z, 3, m.dir, m.dir, 2, 2, 0.45);
            } else if (isScrap) {
              m.scrapCount++;
              fState.totalScrap++;
              scrapThisTick++;
            } else {
              m.processedCount++;
              m.recentOut++;
              const outQa = m.type === "leak_tester" ? 1 : item.qa;
              if (!tryEmitToForward(fState, m, outStage, outQa)) {
                m.outputBuffer.push({ stage: outStage, qa: outQa });
              }
            }
          }
        }
      }

      // Update per-machine OEE telemetry (incorporating Plant Manager downtime cut & global OEE boost)
      const effDowntime = (m.starvedTime + m.blockedTime) * downtimeFactor;
      const effTot = Math.max(0.001, m.activeTime + effDowntime);
      m.availability = Math.min(1, m.activeTime / effTot);
      const totalProduced = m.processedCount + m.scrapCount;
      m.quality = totalProduced > 0 ? m.processedCount / totalProduced : (spec.fpy || 0.99);
      const expectedUph = spec.unitsPerHr || 60;
      if (m.windowTimer >= 1.5) {
        const instRate = (m.recentOut / m.windowTimer) * 60; // scaled game units/hr
        m.liveUph = m.liveUph * 0.5 + instRate * 0.5;
        m.recentOut = 0;
        m.windowTimer = 0;
      } else if (m.liveUph === 0 && m.status === "running") {
        m.liveUph = expectedUph * 0.85;
      }
      m.performance = Math.min(1, Math.max(0.2, m.status === "running" ? 0.94 : (m.liveUph / Math.max(1, expectedUph))));
      const rawOee = m.availability * m.performance * m.quality;
      m.oee = Math.max(0, Math.min(0.995, rawOee + oeeLift));

      // Spindle & tooling wear proportional to active cycle rate (slowed up to -45% by Plant Manager + Lead CNC Engineer)
      const baseWear = MACHINE_WEAR_RATES[m.type] || 0;
      if (baseWear > 0 && m.status === "running") {
        const cycleRate = 1 / Math.max(0.18, effCycle);
        const wearDelta = baseWear * cycleRate * clampedDt * wearMult * surgeNorm;
        const nextHealth = (m.health != null ? m.health : 100) - wearDelta;
        m.health = nextHealth <= 0 ? 0 : Math.round(nextHealth * 10000) / 10000;
      } else if (typeof m.health !== "number") {
        m.health = 100;
      }

      // Live rolling utilization (0..100%) and bottleneck flowState
      let busySample = 0;
      if (m.type === "billet_feeder") {
        busySample = m.status === "blocked" ? 0.98 : (m.outputBuffer.length >= 1 ? 0.92 : 0.76);
      } else if (m.type === "buffer_bin") {
        busySample = m.status === "blocked"
          ? 0.96
          : (m.inputQueue.length > 0 ? Math.min(0.94, 0.48 + (m.inputQueue.length / 48) * 0.48) : 0.14);
      } else {
        busySample = m.status === "running" ? 1.0 : (m.status === "blocked" ? 0.95 : 0.0);
      }
      const prevEma = typeof m.utilEma === "number" ? m.utilEma : 0.5;
      m.utilEma = prevEma + (busySample - prevEma) * utilAlpha;
      const pctUtil = m.utilEma * 100;
      m.utilization = pctUtil <= 0 ? 0 : pctUtil >= 100 ? 100 : Math.round(pctUtil * 10) / 10;
      m.flowState = computeFlowState(m);
    }

    // Trim rolling shipping window (last 10 simulated seconds) in a single O(N) splice instead of repeated shift()
    const cutoff = fState.simTime - 10;
    const sw = fState.shippedWindow;
    let swDrop = 0;
    while (swDrop < sw.length && sw[swDrop] < cutoff) swDrop++;
    if (swDrop > 0) sw.splice(0, swDrop);

    // 3. Step live Autonomous Guided Vehicles (AGVs) smoothly along plant aisles
    stepAgvs(fState, clampedDt);

    const t1 = typeof performance !== "undefined" ? performance.now() : Date.now();
    fState.lastTickMs = Math.round((t1 - t0) * 1000) / 1000;

    return {
      shippedDelta: shippedThisTick,
      scrapDelta: scrapThisTick,
      revenueDelta: revenueThisTick,
      activeParts: pool.activeCount,
      tickMs: fState.lastTickMs
    };
  }

  function getTelemetry(fState, simState) {
    const pool = fState.parts;
    const stageCounts = [0, 0, 0, 0];
    for (let i = 0; i < pool.highWater; i++) {
      if (pool.active[i]) {
        stageCounts[pool.stage[i]]++;
      }
    }

    let running = 0;
    let starved = 0;
    let blocked = 0;
    let powerKw = 0;
    let oeeSum = 0;
    let oeeMachines = 0;
    let totalProc = 0;
    let totalScrap = 0;

    for (let k = 0; k < fState.machineIds.length; k++) {
      const m = fState.machines[fState.machineIds[k]];
      if (!m) continue;
      if (m.status === "running") running++;
      else if (m.status === "starved") starved++;
      else if (m.status === "blocked") blocked++;

      const spec = getMachineSpec(m.type, m.tier);
      const loadFactor = m.status === "running" ? 1.0 : 0.25;
      powerKw += (spec.powerKw || 0.5) * loadFactor;

      if (m.type !== "conveyor") {
        oeeSum += m.oee;
        oeeMachines++;
        totalProc += m.processedCount;
        totalScrap += m.scrapCount;
      }
    }

    const windowSpan = Math.min(10, Math.max(1, fState.simTime));
    const unitsPerHour = Math.round((fState.shippedWindow.length / windowSpan) * 360);
    const oeePct = oeeMachines > 0 ? Number(((oeeSum / oeeMachines) * 100).toFixed(1)) : 0;
    const denom = totalProc + totalScrap;
    const scrapRatePct = denom > 0 ? Number(((totalScrap / denom) * 100).toFixed(2)) : 0;

    const workers = computeWorkerAssignments(fState, simState);
    if (!fState.agvs || fState.agvs.length === 0 || fState.agvLayoutVersion !== fState.layoutVersion) {
      rebuildAgvFleet(fState);
    }
    const prodSpec = getProductGenSpec(fState.productGen);
    const ORG = getOrgApi();
    const orgState = simState && simState.orgHiring ? simState.orgHiring : null;
    const orgMods = ORG && orgState ? ORG.getOrgModifiers(orgState) : null;
    const activeShifts = orgMods ? orgMods.activeShifts : (fState.activeShifts || 1);
    const shiftTier = ORG ? ORG.getShiftTier(activeShifts) : null;
    const orgHead = ORG ? ORG.computeOrgHeadcount(orgState, fState, simState) : null;

    return {
      stage: fState.stage,
      facilityName: fState.facilityName,
      sqft: fState.sqft,
      width: fState.width,
      height: fState.height,
      activeParts: pool.activeCount,
      stageCounts: stageCounts,
      unitsPerHour: unitsPerHour,
      oeePct: oeePct,
      scrapRatePct: scrapRatePct,
      powerKw: Number(powerKw.toFixed(1)),
      totalShipped: fState.totalShipped,
      totalScrap: fState.totalScrap,
      liveRevenueUsd: Math.round(fState.liveRevenueUsd),
      runningCount: running,
      starvedCount: starved,
      blockedCount: blocked,
      machineCount: fState.machineIds.length,
      simTickMs: fState.lastTickMs,
      surgeDensity: fState.surgeDensity,
      productGen: prodSpec.gen,
      productSpec: prodSpec,
      activeAgvs: fState.agvs.length,
      plantStaffCount: workers.length,
      activeShifts: activeShifts,
      shiftCode: shiftTier ? shiftTier.code : (activeShifts === 3 ? "3-SHIFT 24/7" : activeShifts === 2 ? "2-SHIFT" : "1-SHIFT"),
      shiftThroughputMult: shiftTier ? shiftTier.throughputMult : (fState.shiftThroughputMult || 1.0),
      orgExecCount: orgMods ? orgMods.filledCount : 0,
      orgTotalRoles: orgMods ? orgMods.totalRoles : 6,
      orgHeadcount: orgHead ? orgHead.totalHeadcount : (1 + workers.length)
    };
  }

  // ===================== Preventive Maintenance & Bottleneck Heatmap Telemetry =====================
  function getMachineServiceCost(m) {
    if (!m || m.type === "conveyor") return 0;
    const h = typeof m.health === "number" ? m.health : 100;
    if (h >= 99.5) return 0;
    const def = MACHINE_CATALOG[m.type] || { cost: 4000 };
    const missing = Math.max(1, 100 - h);
    const tierFactor = 1.35 + ((m.tier || 1) - 1) * 0.6;
    return Math.max(45, Math.round(missing * tierFactor + def.cost * 0.015));
  }

  function serviceMachine(fState, machineId, appSim, opts) {
    const o = opts || {};
    if (!fState || !fState.machines) return { ok: false, reason: "Invalid factory state." };
    const m = fState.machines[machineId];
    if (!m) return { ok: false, reason: "Machine not found." };
    if (m.type === "conveyor") return { ok: false, reason: "Conveyors do not require carbide insert service." };
    const prevHealth = typeof m.health === "number" ? m.health : 100;
    if (prevHealth >= 99.5) {
      return { ok: false, reason: "Machine tooling is already at 100% health.", cost: 0, cashDelta: 0 };
    }
    const baseCost = getMachineServiceCost(m);
    const cost = (o.free || o.sandbox) ? 0 : baseCost;
    if (!o.free && !o.sandbox && appSim && typeof appSim.cash === "number" && appSim.cash < cost) {
      return { ok: false, reason: "Insufficient cash ($" + cost.toLocaleString() + " required for carbide inserts).", cost: cost };
    }
    if (cost > 0 && appSim && typeof appSim.cash === "number") {
      appSim.cash = Number((appSim.cash - cost).toFixed(2));
    }
    m.health = 100;
    m.flowState = computeFlowState(m);
    fState.totalMaintSpent = (fState.totalMaintSpent || 0) + cost;
    fState.totalServices = (fState.totalServices || 0) + 1;
    return {
      ok: true,
      machine: m,
      prevHealth: Number(prevHealth.toFixed(1)),
      health: 100,
      cost: cost,
      baseCost: baseCost,
      cashDelta: -cost
    };
  }

  function serviceAllWornMachines(fState, appSim, opts) {
    const o = opts || {};
    const threshold = typeof o.threshold === "number" ? o.threshold : 60;
    if (!fState || !Array.isArray(fState.machineIds)) {
      return { ok: false, reason: "Invalid factory state.", servicedCount: 0, totalCost: 0, cashDelta: 0, servicedIds: [] };
    }
    const targets = [];
    for (let i = 0; i < fState.machineIds.length; i++) {
      const m = fState.machines[fState.machineIds[i]];
      if (!m || m.type === "conveyor") continue;
      const h = typeof m.health === "number" ? m.health : 100;
      if (h < threshold) targets.push(m);
    }
    if (targets.length === 0) {
      return {
        ok: false,
        reason: "All plant machines are above " + threshold + "% tooling health.",
        servicedCount: 0,
        skippedCount: 0,
        totalCost: 0,
        cashDelta: 0,
        servicedIds: []
      };
    }
    // Service lowest-health critical machines first
    targets.sort(function (a, b) { return (a.health || 0) - (b.health || 0); });
    let totalCost = 0;
    let skippedCount = 0;
    const servicedIds = [];
    for (let i = 0; i < targets.length; i++) {
      const res = serviceMachine(fState, targets[i].id, appSim, o);
      if (res.ok) {
        totalCost += res.cost;
        servicedIds.push(targets[i].id);
      } else {
        skippedCount++;
      }
    }
    return {
      ok: servicedIds.length > 0,
      servicedCount: servicedIds.length,
      skippedCount: skippedCount,
      totalCost: totalCost,
      cashDelta: -totalCost,
      servicedIds: servicedIds,
      reason: servicedIds.length === 0 ? "Insufficient cash to service worn machines." : ""
    };
  }

  function getFactoryHeatmapStats(fState) {
    if (!fState || !Array.isArray(fState.machineIds)) {
      return {
        avgUtilization: 0,
        avgHealth: 100,
        bottleneckCount: 0,
        starvedCount: 0,
        optimalCount: 0,
        wornCount: 0,
        needsPmCount: 0,
        pmSweepCost: 0,
        topBottleneck: null,
        machines: []
      };
    }
    const machines = [];
    let utilSum = 0;
    let healthSum = 0;
    let bottleneckCount = 0;
    let starvedCount = 0;
    let optimalCount = 0;
    let wornCount = 0;
    let needsPmCount = 0;
    let pmSweepCost = 0;

    let topCandidate = null;
    let topScore = -1;

    for (let i = 0; i < fState.machineIds.length; i++) {
      const m = fState.machines[fState.machineIds[i]];
      if (!m || m.type === "conveyor") continue;
      const def = MACHINE_CATALOG[m.type] || { name: m.type, short: m.type };
      const health = typeof m.health === "number" ? Number(m.health.toFixed(1)) : 100;
      const util = typeof m.utilization === "number" ? Number(m.utilization.toFixed(1)) : 0;
      const flowState = computeFlowState(m);
      m.flowState = flowState;
      const serviceCost = getMachineServiceCost(m);

      utilSum += util;
      healthSum += health;
      if (flowState === "worn") wornCount++;
      else if (flowState === "bottleneck") bottleneckCount++;
      else if (flowState === "starved") starvedCount++;
      else optimalCount++;

      if (health < 60) {
        needsPmCount++;
        pmSweepCost += serviceCost;
      }

      const entry = {
        id: m.id,
        type: m.type,
        name: def.name,
        short: def.short,
        x: m.x,
        z: m.z,
        dir: m.dir,
        tier: m.tier,
        status: m.status,
        utilization: util,
        health: health,
        flowState: flowState,
        oee: Number(((m.oee || 0) * 100).toFixed(1)),
        serviceCost: serviceCost
      };
      machines.push(entry);

      // Rank the single highest-impact plant constraint for the diagnostic callout
      const isCoreStation =
        m.type === "assembly_cell" ||
        m.type === "leak_tester" ||
        m.type === "cnc_mill" ||
        m.type === "swiss_lathe" ||
        m.type === "wash_anodize" ||
        m.type === "palletizer";
      if (flowState === "worn" || flowState === "bottleneck") {
        let score = util + (isCoreStation ? 18 : 0) + (m.inputQueue ? Math.min(12, m.inputQueue.length * 3) : 0);
        if (flowState === "worn") score += 35 + (25 - health);
        if (score > topScore) {
          topScore = score;
          topCandidate = entry;
        }
      }
    }

    const count = machines.length;
    let topBottleneck = null;
    if (topCandidate) {
      const advice = topCandidate.flowState === "worn"
        ? ("Worn Tooling: " + topCandidate.short + " (" + Math.round(topCandidate.health) + "% HP, -35% speed) - service carbide inserts")
        : ("Bottleneck: " + topCandidate.short + " (" + Math.round(topCandidate.utilization) + "%) - add parallel station or upgrade tier");
      topBottleneck = Object.assign({}, topCandidate, { advice: advice });
    }

    return {
      avgUtilization: count > 0 ? Number((utilSum / count).toFixed(1)) : 0,
      avgHealth: count > 0 ? Number((healthSum / count).toFixed(1)) : 100,
      bottleneckCount: bottleneckCount,
      starvedCount: starvedCount,
      optimalCount: optimalCount,
      wornCount: wornCount,
      needsPmCount: needsPmCount,
      pmSweepCost: pmSweepCost,
      topBottleneck: topBottleneck,
      machines: machines
    };
  }

  // ===================== 1-Click CAD Production Blueprint Stamps =====================
  function transformStampTiles(stamp, originX, originZ, rotDir) {
    const dir = typeof rotDir === "number" ? (((rotDir % 4) + 4) % 4) : 1;
    const steps = ((dir - 1) % 4 + 4) % 4;
    const out = [];
    for (let i = 0; i < stamp.tiles.length; i++) {
      const t = stamp.tiles[i];
      let rx = t.dx;
      let rz = t.dz;
      if (steps === 1) {
        rx = -t.dz;
        rz = t.dx;
      } else if (steps === 2) {
        rx = -t.dx;
        rz = -t.dz;
      } else if (steps === 3) {
        rx = t.dz;
        rz = -t.dx;
      }
      out.push({
        type: t.type,
        x: originX + rx,
        z: originZ + rz,
        dir: (t.dir + steps) % 4,
        tier: t.tier || 1
      });
    }
    return out;
  }

  function getBlueprintStampCost(stampId, appSim) {
    const stamp = BLUEPRINT_STAMP_MAP[stampId];
    if (!stamp) return { ok: false, baseCost: 0, effectiveCost: 0, discountPct: 0, tileCount: 0 };
    let baseCost = 0;
    for (let i = 0; i < stamp.tiles.length; i++) {
      const t = stamp.tiles[i];
      const def = MACHINE_CATALOG[t.type];
      if (def) baseCost += def.cost;
    }
    const bonuses = computeStaffBonuses(appSim);
    const mult = bonuses.upgradeCapexMult || 1.0;
    const effectiveCost = Math.round(baseCost * mult);
    return {
      ok: true,
      stampId: stamp.id,
      baseCost: baseCost,
      effectiveCost: effectiveCost,
      discountPct: bonuses.upgradeCapexDiscountPct || 0,
      tileCount: stamp.tiles.length
    };
  }

  function canPlaceBlueprintStamp(fState, stampId, originX, originZ, rotDir, appSim) {
    const stamp = BLUEPRINT_STAMP_MAP[stampId];
    if (!stamp || !fState) {
      return { ok: false, reason: "Unknown blueprint stamp.", tiles: [], blockedCount: 0, costInfo: null };
    }
    const transformed = transformStampTiles(stamp, originX, originZ, rotDir);
    const tiles = [];
    let blockedCount = 0;
    for (let i = 0; i < transformed.length; i++) {
      const t = transformed[i];
      const inside = inBounds(fState, t.x, t.z);
      const occupied = inside ? getMachineAt(fState, t.x, t.z) !== null : false;
      const clear = inside && !occupied;
      if (!clear) blockedCount++;
      tiles.push({
        type: t.type,
        x: t.x,
        z: t.z,
        dir: t.dir,
        tier: t.tier,
        inBounds: inside,
        occupied: occupied,
        clear: clear
      });
    }
    const costInfo = getBlueprintStampCost(stampId, appSim);
    return {
      ok: blockedCount === 0,
      reason: blockedCount > 0 ? (blockedCount + " tile(s) blocked or out of floor bounds.") : "",
      stamp: stamp,
      tiles: tiles,
      blockedCount: blockedCount,
      costInfo: costInfo
    };
  }

  function placeBlueprintStamp(fState, stampId, originX, originZ, rotDir, opts) {
    const o = opts || {};
    const appSim = o.simState || null;
    const check = canPlaceBlueprintStamp(fState, stampId, originX, originZ, rotDir, appSim);
    if (!check.stamp) {
      return { ok: false, reason: "Unknown blueprint stamp.", placedCount: 0, cost: 0, cashDelta: 0, machines: [] };
    }
    if (!check.ok) {
      return {
        ok: false,
        reason: check.reason,
        blockedCount: check.blockedCount,
        placedCount: 0,
        cost: 0,
        cashDelta: 0,
        machines: []
      };
    }
    const costInfo = check.costInfo;
    const cost = (o.free || o.sandbox) ? 0 : costInfo.effectiveCost;
    const availCash = typeof o.cash === "number"
      ? o.cash
      : (appSim && typeof appSim.cash === "number" ? appSim.cash : null);
    if (!o.free && !o.sandbox && availCash !== null && availCash < cost) {
      return {
        ok: false,
        reason: "Insufficient cash ($" + cost.toLocaleString() + " required for " + check.stamp.name + ").",
        cost: cost,
        baseCost: costInfo.baseCost,
        discountPct: costInfo.discountPct,
        placedCount: 0,
        cashDelta: 0,
        machines: []
      };
    }

    const placed = [];
    for (let i = 0; i < check.tiles.length; i++) {
      const t = check.tiles[i];
      const res = placeMachine(fState, t.type, t.x, t.z, t.dir, { free: true, tier: t.tier });
      if (res.ok && res.machine) placed.push(res.machine);
    }
    fState.capexSpent += cost;
    if (o.deductSimCash && cost > 0 && appSim && typeof appSim.cash === "number") {
      appSim.cash = Number((appSim.cash - cost).toFixed(2));
    }
    rebuildAgvFleet(fState);
    computeWorkerAssignments(fState, appSim);
    return {
      ok: true,
      stamp: check.stamp,
      placedCount: placed.length,
      machines: placed,
      cost: cost,
      baseCost: costInfo.baseCost,
      discountPct: costInfo.discountPct,
      cashDelta: (o.free || o.sandbox) ? 0 : -cost
    };
  }

  // Build the ready-to-run Stage 2 Light Machine Shop Starter Factory (2 live parallel lines!)
  function createStarterFactory(stage) {
    const f = createEmptyFactory(Math.max(2, stage || 2));
    f.surgeDensity = false;

    function put(type, x, z, dir, tier) {
      placeMachine(f, type, x, z, dir, { free: true, tier: tier || 1 });
    }

    // Line A (z = 4): Flagship Automated Robotic Line (Tier 3 6-Axis Robot Assembly Cell!)
    // Billet Feeder -> Conv -> CNC Mill -> Conv -> Wash/Anodize -> Conv -> 6-Axis Robot Cell -> Conv -> Leak Tester -> Conv -> Palletizer
    put("billet_feeder", 1, 4, 1, 2);
    put("conveyor", 2, 4, 1, 2);
    put("conveyor", 3, 4, 1, 2);
    put("cnc_mill", 4, 4, 1, 2);
    put("conveyor", 5, 4, 1, 2);
    put("conveyor", 6, 4, 1, 2);
    put("wash_anodize", 7, 4, 1, 2);
    put("conveyor", 8, 4, 1, 2);
    put("conveyor", 9, 4, 1, 2);
    put("assembly_cell", 10, 4, 1, 3); // Live 6-Axis Articulated Robot Arm!
    put("conveyor", 11, 4, 1, 2);
    put("leak_tester", 12, 4, 1, 2);
    put("conveyor", 13, 4, 1, 2);
    put("conveyor", 14, 4, 1, 2);
    put("palletizer", 15, 4, 1, 2);

    // Line B (z = 8): Starter Precision Swiss + Manual Assembly Line (ready to upgrade T1 -> T5!)
    put("billet_feeder", 1, 8, 1, 1);
    put("conveyor", 2, 8, 1, 1);
    put("conveyor", 3, 8, 1, 1);
    put("swiss_lathe", 4, 8, 1, 1);
    put("conveyor", 5, 8, 1, 1);
    put("conveyor", 6, 8, 1, 1);
    put("wash_anodize", 7, 8, 1, 1);
    put("conveyor", 8, 8, 1, 1);
    put("buffer_bin", 9, 8, 1, 1);
    put("assembly_cell", 10, 8, 1, 1); // Tier 1 Manual Bench ready for upgrade demo!
    put("conveyor", 11, 8, 1, 1);
    put("leak_tester", 12, 8, 1, 1);
    put("conveyor", 13, 8, 1, 1);
    put("conveyor", 14, 8, 1, 1);
    put("palletizer", 15, 8, 1, 1);

    // Pre-warm simulation for 14 seconds to fill pipelines, then reset cold-start OEE timers and run 8s steady-state
    for (let s = 0; s < 280; s++) {
      stepFactory(f, 0.05, null);
    }
    for (let k = 0; k < f.machineIds.length; k++) {
      const m = f.machines[f.machineIds[k]];
      m.activeTime = 0;
      m.starvedTime = 0;
      m.blockedTime = 0;
      m.totalTime = 0;
    }
    for (let s = 0; s < 160; s++) {
      stepFactory(f, 0.05, null);
    }
    // Start fresh Starter Factory with 100% crisp carbide tooling health while retaining converged utilization telemetry
    for (let k = 0; k < f.machineIds.length; k++) {
      const m = f.machines[f.machineIds[k]];
      if (m) {
        m.health = 100;
        m.flowState = computeFlowState(m);
      }
    }
    // Reset AGVs to prime showcase positions on fresh Starter launch
    rebuildAgvFleet(f);
    computeWorkerAssignments(f);
    return f;
  }

  // Build the Stage 5 High-Volume Surge Mega-Line Preset (2,500+ GPU-instanced moving parts!)
  function createMegaLineFactory() {
    const f = createEmptyFactory(5); // 40 x 24 Megafactory
    f.surgeDensity = true;
    setProductGen(f, 3, { manual: true }); // Showcase Gen 3 EV Smart Manifold on Stage 5 Mega-Line!

    function put(type, x, z, dir, tier) {
      placeMachine(f, type, x, z, dir, { free: true, tier: tier || 3 });
    }

    // 10 parallel high-speed paired robotic production lines spanning x = 1..38 with center/side walkways
    const lineRows = [1, 3, 5, 7, 10, 12, 14, 16, 19, 21];
    for (let r = 0; r < lineRows.length; r++) {
      const z = lineRows[r];
      const asmTier = r % 3 === 0 ? 5 : r % 3 === 1 ? 4 : 3;
      const millType = r % 2 === 0 ? "cnc_mill" : "swiss_lathe";

      put("billet_feeder", 1, z, 1, 3);
      for (let x = 2; x <= 7; x++) put("conveyor", x, z, 1, 3);
      put(millType, 8, z, 1, 3);
      for (let x = 9; x <= 14; x++) put("conveyor", x, z, 1, 3);
      put("wash_anodize", 15, z, 1, 3);
      for (let x = 16; x <= 21; x++) put("conveyor", x, z, 1, 3);
      put("assembly_cell", 22, z, 1, asmTier);
      for (let x = 23; x <= 29; x++) put("conveyor", x, z, 1, 3);
      put("leak_tester", 30, z, 1, 3);
      for (let x = 31; x <= 37; x++) put("conveyor", x, z, 1, 3);
      put("palletizer", 38, z, 1, 3);
    }

    // Seed dense high-volume moving streams immediately across all 10 conveyor lines (~3,840 seeded -> 3,000+ steady!)
    for (let r = 0; r < lineRows.length; r++) {
      const z = lineRows[r];
      for (let x = 2; x <= 37; x++) {
        const m = getMachineAt(f, x, z);
        if (!m || m.type !== "conveyor") continue;
        const stage = x < 8 ? 0 : x < 15 ? 1 : x < 22 ? 2 : 3;
        const qa = x > 30 ? 1 : 0;
        for (let lane = 0; lane < SUB_LANES; lane++) {
          for (let slot = 0; slot < 4; slot++) {
            const p = 0.06 + slot * 0.23 + (lane * 0.03);
            const pid = spawnPartOnTile(f, x, z, stage, 1, 1, lane, qa, Math.min(0.94, p));
            if (pid !== -1) f.parts.vel[pid] = 3.1;
          }
        }
      }
    }

    // Warm 3 seconds so machines, stack lights, OEE, and palletizers are humming at full rate
    for (let s = 0; s < 60; s++) {
      stepFactory(f, 0.05, null);
    }
    for (let k = 0; k < f.machineIds.length; k++) {
      const m = f.machines[f.machineIds[k]];
      if (m) {
        m.health = 100;
        m.flowState = computeFlowState(m);
      }
    }
    rebuildAgvFleet(f);
    computeWorkerAssignments(f);
    return f;
  }

  function serializeFactory(fState) {
    const machinesList = [];
    for (let i = 0; i < fState.machineIds.length; i++) {
      const m = fState.machines[fState.machineIds[i]];
      if (m) {
        machinesList.push({
          type: m.type,
          x: m.x,
          z: m.z,
          dir: m.dir,
          tier: m.tier,
          health: Number((typeof m.health === "number" ? m.health : 100).toFixed(2))
        });
      }
    }
    return JSON.stringify({
      version: 1,
      stage: fState.stage,
      surgeDensity: !!fState.surgeDensity,
      productGen: fState.productGen || 1,
      productGenManual: !!fState.productGenManual,
      totalShipped: fState.totalShipped || 0,
      totalScrap: fState.totalScrap || 0,
      machines: machinesList
    });
  }

  function deserializeFactory(raw, simState) {
    try {
      const parsed = typeof raw === "string" ? JSON.parse(raw) : (raw && typeof raw === "object" ? raw : null);
      if (!parsed || !Array.isArray(parsed.machines)) return null;
      const f = createEmptyFactory(parsed.stage || 2);
      f.surgeDensity = !!parsed.surgeDensity;
      if (parsed.productGen) {
        const useManual = parsed.productGenManual !== undefined ? !!parsed.productGenManual : true;
        setProductGen(f, parsed.productGen, { manual: useManual });
      }
      f.totalShipped = Number(parsed.totalShipped || 0);
      f.totalScrap = Number(parsed.totalScrap || 0);
      for (let i = 0; i < parsed.machines.length; i++) {
        const m = parsed.machines[i];
        if (!m || !m.type) continue;
        const h = typeof m.health === "number" && !Number.isNaN(m.health) ? m.health : 100;
        placeMachine(f, m.type, m.x, m.z, m.dir, { free: true, tier: m.tier, health: h });
      }
      rebuildAgvFleet(f);
      computeWorkerAssignments(f, simState || null);
      return f;
    } catch (_) {
      return null;
    }
  }

  return {
    MAX_PARTS,
    SUB_LANES,
    DIR_NAMES,
    DX,
    DZ,
    CONVEYOR_ROLLER_RADIUS,
    AGV_WHEEL_RADIUS,
    AGV_MAX_ACCEL,
    AGV_MAX_DECEL,
    AGV_LIFT_MAX,
    PART_STAGES,
    FACTORY_PRODUCT_GENS,
    STAGE_GRIDS,
    ROBOTICS_TIERS,
    CONVEYOR_TIERS,
    CNC_TIERS,
    MACHINE_CATALOG,
    MACHINE_ORDER,
    MACHINE_WEAR_RATES,
    BLUEPRINT_STAMPS,
    BLUEPRINT_STAMP_MAP,
    evalAgvSuspensionPitch,
    evalRobotKinematics,
    evalLeakClampCycle,
    evalFeederPusherCycle,
    stepSparkBallistics,
    getMachineSpec,
    getProductGenSpec,
    setProductGen,
    syncProductGenFromSim,
    getTargetAgvCount,
    findOpenAisleRows,
    rebuildAgvFleet,
    stepAgvs,
    computeWorkerAssignments,
    computeStaffBonuses,
    getEffectiveUpgradeCost,
    getMachineServiceCost,
    serviceMachine,
    serviceAllWornMachines,
    getFactoryHeatmapStats,
    transformStampTiles,
    getBlueprintStampCost,
    canPlaceBlueprintStamp,
    placeBlueprintStamp,
    createEmptyFactory,
    createStarterFactory,
    createMegaLineFactory,
    placeMachine,
    getMachineAt,
    rotateMachine,
    demolishMachine,
    upgradeMachine,
    expandFactoryGrid,
    stepFactory,
    getTelemetry,
    serializeFactory,
    deserializeFactory
  };
});
