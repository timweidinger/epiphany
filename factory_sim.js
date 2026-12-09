/* Epiphany: Deterministic Act 2-5 Spatial Factory Grid & Discrete-Event Flow Engine
 * Browser (window.EPIPHANY_FACTORY_SIM) + Node CommonJS compatible.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  root.EPIPHANY_FACTORY_SIM = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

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

  function getMachineSpec(type, tier) {
    const def = MACHINE_CATALOG[type];
    if (!def) return null;
    const t = Math.max(1, Math.min(def.maxTier || 1, tier || 1));
    if (type === "assembly_cell") {
      const td = ROBOTICS_TIERS[t - 1];
      return {
        tier: t,
        tierName: td.name,
        short: td.short,
        cycleSec: td.cycleSec,
        unitsPerHr: td.unitsPerHr,
        fpy: td.fpy,
        powerKw: td.powerKw,
        nextUpgradeCost: t < ROBOTICS_TIERS.length ? ROBOTICS_TIERS[t].upgradeCost : 0
      };
    }
    if (type === "conveyor") {
      const td = CONVEYOR_TIERS[t - 1];
      return {
        tier: t,
        tierName: td.name,
        short: td.short,
        speed: td.speed,
        ppm: td.ppm,
        slotsPerLane: td.slotsPerLane,
        powerKw: td.powerKw,
        nextUpgradeCost: t < CONVEYOR_TIERS.length ? CONVEYOR_TIERS[t].upgradeCost : 0
      };
    }
    if (type === "cnc_mill") {
      const td = CNC_TIERS[t - 1];
      return {
        tier: t,
        tierName: td.name,
        short: td.short,
        cycleSec: td.cycleSec,
        unitsPerHr: td.unitsPerHr,
        fpy: td.fpy,
        powerKw: td.powerKw,
        nextUpgradeCost: t < CNC_TIERS.length ? CNC_TIERS[t].upgradeCost : 0
      };
    }
    // Generic multi-tier scaling for other industrial machines
    const speedScale = t === 1 ? 1.0 : t === 2 ? 2.1 : 3.8;
    const baseCycle = def.cycleSec || 0.5;
    const baseUph = def.unitsPerHr || 60;
    const baseFpy = def.fpy != null ? def.fpy : 0.99;
    const tierFpy = Math.min(0.999, baseFpy + (t - 1) * 0.004);
    const nextUpgradeCost = t < (def.maxTier || 1) ? Math.round(def.cost * (t === 1 ? 1.4 : 2.6)) : 0;
    return {
      tier: t,
      tierName: def.name + " Mk " + t,
      short: def.short + " T" + t,
      cycleSec: Number((baseCycle / speedScale).toFixed(3)),
      unitsPerHr: Math.round(baseUph * speedScale),
      fpy: tierFpy,
      powerKw: Number(((def.powerKw || 1) * (1 + (t - 1) * 0.45)).toFixed(1)),
      nextUpgradeCost: nextUpgradeCost
    };
  }

  function computeStaffBonuses(simState) {
    const hired = (simState && simState.hiredStaff) || {};
    const machinists = hired.cnc_machinist || 0;
    const operators = hired.assembly_operator || 0;
    const qc = hired.qc_inspector || 0;
    const mfgEng = hired.mfg_engineer || 0;
    const plc = hired.plc_tech || 0;
    const sup = (hired.prod_supervisor || 0) + (hired.plant_manager || 0);

    return {
      machiningSpeed: 1 + Math.min(0.6, machinists * 0.12) + Math.min(0.3, mfgEng * 0.1),
      manualAsmSpeed: 1 + Math.min(0.5, operators * 0.1) + Math.min(0.3, mfgEng * 0.1),
      robotSpeed: 1 + Math.min(0.6, plc * 0.15) + Math.min(0.3, mfgEng * 0.1),
      globalSpeed: 1 + Math.min(0.35, sup * 0.08),
      scrapMultiplier: Math.max(0.25, 1 - Math.min(0.5, qc * 0.25) - Math.min(0.25, mfgEng * 0.15))
    };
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
      lastTickMs: 0,
      unitPriceUsd: 145,
      unitMarginUsd: 88,
      shippedWindow: [], // timestamps for rolling units/hr
      layoutVersion: 1
    };
  }

  function createMachineObj(id, type, x, z, dir, tier) {
    const t = Math.max(1, Math.min((MACHINE_CATALOG[type] && MACHINE_CATALOG[type].maxTier) || 1, tier || 1));
    return {
      id: id,
      type: type,
      x: x,
      z: z,
      dir: ((dir % 4) + 4) % 4,
      tier: t,
      status: "running", // "running" | "starved" | "blocked"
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
    const m = createMachineObj(id, type, x, z, dir || 1, o.tier || 1);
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
    const cost = o.free ? 0 : spec.nextUpgradeCost;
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
    fState.layoutVersion++;
    return { ok: true, expanded: true, width: newW, height: newH };
  }

  function computePartWorldCoords(fState, id) {
    const pool = fState.parts;
    const tIdx = pool.tile[id];
    const w = fState.width;
    const tx = tIdx % w;
    const tz = (tIdx - tx) / w;
    const dir = pool.dir[id];
    const fromDir = pool.fromDir[id];
    const p = pool.progress[id];
    const laneOff = LANE_OFFSETS[pool.lane[id]] || 0;

    // Perpendicular right vector for lane offset
    const perpX = -DZ[dir];
    const perpZ = DX[dir];

    let wx, wz;
    if (fromDir !== dir && ((fromDir + 2) & 3) !== dir) {
      // Smooth quadratic Bezier corner turn through tile center
      const entryX = tx + 0.5 - DX[fromDir] * 0.5 + (-DZ[fromDir]) * laneOff;
      const entryZ = tz + 0.5 - DZ[fromDir] * 0.5 + (DX[fromDir]) * laneOff;
      const exitX = tx + 0.5 + DX[dir] * 0.5 + perpX * laneOff;
      const exitZ = tz + 0.5 + DZ[dir] * 0.5 + perpZ * laneOff;
      const ctrlX = tx + 0.5 + perpX * laneOff * 0.35;
      const ctrlZ = tz + 0.5 + perpZ * laneOff * 0.35;
      const inv = 1 - p;
      wx = inv * inv * entryX + 2 * inv * p * ctrlX + p * p * exitX;
      wz = inv * inv * entryZ + 2 * inv * p * ctrlZ + p * p * exitZ;
    } else {
      wx = tx + 0.5 + DX[dir] * (p - 0.5) + perpX * laneOff;
      wz = tz + 0.5 + DZ[dir] * (p - 0.5) + perpZ * laneOff;
    }

    let wy = 0.90;
    // Physical sideways divert animation for rejected scrap at leak tester
    if (pool.qa[id] === 2) {
      const s = Math.min(1, pool.scrapTimer[id] * 1.8);
      wx += perpX * (0.28 + s * 0.55);
      wz += perpZ * (0.28 + s * 0.55);
      wy = 0.90 + Math.sin(s * Math.PI) * 0.18 - s * 0.38;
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
    const pool = fState.parts;
    const w = fState.width;
    const surgeMult = fState.surgeDensity ? 4.8 : 1.0;

    let shippedThisTick = 0;
    let scrapThisTick = 0;
    let revenueThisTick = 0;

    // 1. Advance all live moving parts on conveyors (zero-allocation SoA loop)
    for (let i = 0; i < pool.highWater; i++) {
      if (!pool.active[i]) continue;

      // Handle scrap physical divert animation then free
      if (pool.qa[i] === 2) {
        pool.scrapTimer[i] += clampedDt;
        computePartWorldCoords(fState, i);
        if (pool.scrapTimer[i] >= 0.65) {
          const idx = pool.tile[i];
          if (fState.tileCounts[idx] > 0) fState.tileCounts[idx]--;
          const lIdx = idx * SUB_LANES + pool.lane[i];
          if (fState.tileLaneCounts[lIdx] > 0) fState.tileLaneCounts[lIdx]--;
          freePart(pool, i);
        }
        continue;
      }

      const tIdx = pool.tile[i];
      const mId = fState.grid[tIdx];
      const conv = mId !== null ? fState.machines[mId] : null;
      if (!conv || conv.type !== "conveyor") {
        // Orphaned part safety cleanup
        if (fState.tileCounts[tIdx] > 0) fState.tileCounts[tIdx]--;
        freePart(pool, i);
        continue;
      }

      const spec = getMachineSpec("conveyor", conv.tier);
      const beltSpeed = spec.speed * bonuses.globalSpeed * (conv.tier >= 2 ? bonuses.robotSpeed : 1.0);
      const nextP = pool.progress[i] + beltSpeed * clampedDt;

      if (nextP < 1.0) {
        pool.progress[i] = nextP;
        computePartWorldCoords(fState, i);
      } else {
        // Reached exit of conveyor tile -> hand off to forward tile
        const nx = conv.x + DX[conv.dir];
        const nz = conv.z + DZ[conv.dir];
        const nextM = getMachineAt(fState, nx, nz);
        if (!nextM) {
          pool.progress[i] = 0.96;
          conv.status = "blocked";
          computePartWorldCoords(fState, i);
          continue;
        }
        const nIdx = tileIndex(w, nx, nz);
        if (nextM.type === "conveyor") {
          const cap = getConveyorCapacity(nextM, fState.surgeDensity);
          const perLaneCap = Math.ceil(cap / SUB_LANES);
          const lane = pool.lane[i];
          if (fState.tileCounts[nIdx] < cap && fState.tileLaneCounts[nIdx * SUB_LANES + lane] < perLaneCap) {
            // Move part seamlessly to next conveyor tile
            if (fState.tileCounts[tIdx] > 0) fState.tileCounts[tIdx]--;
            if (fState.tileLaneCounts[tIdx * SUB_LANES + lane] > 0) fState.tileLaneCounts[tIdx * SUB_LANES + lane]--;
            pool.tile[i] = nIdx;
            pool.progress[i] = nextP - 1.0;
            pool.fromDir[i] = conv.dir;
            pool.dir[i] = nextM.dir;
            fState.tileCounts[nIdx]++;
            fState.tileLaneCounts[nIdx * SUB_LANES + lane]++;
            computePartWorldCoords(fState, i);
          } else {
            pool.progress[i] = 0.96;
            conv.status = "blocked";
            computePartWorldCoords(fState, i);
          }
        } else {
          if (tryAcceptIntoMachine(fState, nextM, pool.stage[i], pool.qa[i])) {
            const lane = pool.lane[i];
            if (fState.tileCounts[tIdx] > 0) fState.tileCounts[tIdx]--;
            if (fState.tileLaneCounts[tIdx * SUB_LANES + lane] > 0) fState.tileLaneCounts[tIdx * SUB_LANES + lane]--;
            freePart(pool, i);
          } else {
            pool.progress[i] = 0.96;
            conv.status = "blocked";
            computePartWorldCoords(fState, i);
          }
        }
      }
    }

    // 2. Step all machines (production, robotics cycle, leak test, palletizer shipping, OEE)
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
      let speedMult = bonuses.globalSpeed * surgeMult;
      if (m.type === "cnc_mill" || m.type === "swiss_lathe") speedMult *= bonuses.machiningSpeed;
      else if (m.type === "assembly_cell") speedMult *= m.tier <= 2 ? bonuses.manualAsmSpeed : bonuses.robotSpeed;
      else if (m.type === "billet_feeder" || m.type === "palletizer") speedMult *= bonuses.robotSpeed;

      const effCycle = Math.max(0.035, (spec.cycleSec || 0.5) / speedMult);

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
          // In surge mode, emit up to 4 billets per tick across sub-lanes
          let burst = 0;
          const maxBurst = fState.surgeDensity ? 4 : 2;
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
          while (m.workTimer >= effCycle && m.inputQueue.length > 0 && burst < 6) {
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
          while (m.workTimer >= effCycle && m.inputQueue.length > 0 && m.outputBuffer.length < 2 && burst < 4) {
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

      // Update per-machine OEE telemetry
      const tot = Math.max(0.001, m.totalTime);
      m.availability = Math.min(1, m.activeTime / tot);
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
      m.oee = Math.max(0, Math.min(1, m.availability * m.performance * m.quality));
    }

    // Trim rolling shipping window (last 10 simulated seconds)
    const cutoff = fState.simTime - 10;
    while (fState.shippedWindow.length > 0 && fState.shippedWindow[0] < cutoff) {
      fState.shippedWindow.shift();
    }

    const t1 = typeof performance !== "undefined" ? performance.now() : Date.now();
    fState.lastTickMs = Number((t1 - t0).toFixed(3));

    return {
      shippedDelta: shippedThisTick,
      scrapDelta: scrapThisTick,
      revenueDelta: revenueThisTick,
      activeParts: pool.activeCount,
      tickMs: fState.lastTickMs
    };
  }

  function getTelemetry(fState) {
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
      surgeDensity: fState.surgeDensity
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
    return f;
  }

  // Build the Stage 5 High-Volume Surge Mega-Line Preset (2,500+ GPU-instanced moving parts!)
  function createMegaLineFactory() {
    const f = createEmptyFactory(5); // 40 x 24 Megafactory
    f.surgeDensity = true;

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

    // Seed dense high-volume moving streams immediately across all 10 conveyor lines (~3,600 seeded -> ~2,700+ steady!)
    for (let r = 0; r < lineRows.length; r++) {
      const z = lineRows[r];
      for (let x = 2; x <= 37; x++) {
        const m = getMachineAt(f, x, z);
        if (!m || m.type !== "conveyor") continue;
        const stage = x < 8 ? 0 : x < 15 ? 1 : x < 22 ? 2 : 3;
        const qa = x > 30 ? 1 : 0;
        for (let lane = 0; lane < SUB_LANES; lane++) {
          for (let slot = 0; slot < 4; slot++) {
            const p = 0.08 + slot * 0.23 + (lane * 0.04);
            spawnPartOnTile(f, x, z, stage, 1, 1, lane, qa, Math.min(0.95, p));
          }
        }
      }
    }

    // Warm 3 seconds so machines, stack lights, OEE, and palletizers are humming at full rate
    for (let s = 0; s < 60; s++) {
      stepFactory(f, 0.05, null);
    }
    return f;
  }

  function serializeFactory(fState) {
    const machinesList = [];
    for (let i = 0; i < fState.machineIds.length; i++) {
      const m = fState.machines[fState.machineIds[i]];
      if (m) {
        machinesList.push({ type: m.type, x: m.x, z: m.z, dir: m.dir, tier: m.tier });
      }
    }
    return JSON.stringify({
      version: 1,
      stage: fState.stage,
      surgeDensity: fState.surgeDensity,
      totalShipped: fState.totalShipped,
      totalScrap: fState.totalScrap,
      machines: machinesList
    });
  }

  function deserializeFactory(raw) {
    try {
      const parsed = JSON.parse(raw);
      if (!parsed || !Array.isArray(parsed.machines)) return null;
      const f = createEmptyFactory(parsed.stage || 2);
      f.surgeDensity = !!parsed.surgeDensity;
      f.totalShipped = parsed.totalShipped || 0;
      f.totalScrap = parsed.totalScrap || 0;
      for (let i = 0; i < parsed.machines.length; i++) {
        const m = parsed.machines[i];
        placeMachine(f, m.type, m.x, m.z, m.dir, { free: true, tier: m.tier });
      }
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
    PART_STAGES,
    STAGE_GRIDS,
    ROBOTICS_TIERS,
    CONVEYOR_TIERS,
    CNC_TIERS,
    MACHINE_CATALOG,
    MACHINE_ORDER,
    getMachineSpec,
    computeStaffBonuses,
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
