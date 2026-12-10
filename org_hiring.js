/* Epiphany: Act 3+ Tier-1 Automotive Factory Org Chart, Executive Hiring,
 * and 3-Shift 24/7 Operations Expansion Engine.
 * Browser (window.EPIPHANY_ORG_HIRING) + Node CommonJS compatible.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  root.EPIPHANY_ORG_HIRING = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const ORG_ROLES = [
    {
      id: "plant_manager",
      title: "Plant Manager",
      shortTitle: "Plant Mgr",
      dept: "Plant Operations",
      accent: "#38c98a",
      code: "OPS",
      svgHint: "+4-9% OEE",
      impactHint: "+4% to +9% OEE | Downtime Cut",
      summary: "Owns floor execution, shift handoffs, TPM schedules, and plant-wide OEE.",
      candidates: [
        {
          id: "pm_marcus_bell",
          roleId: "plant_manager",
          name: "Marcus Bell",
          tier: "Proven",
          priorCompany: "Dana Drivetrain (Toledo)",
          yearsExp: 9,
          salaryMonthlyUsd: 7200,
          signingFeeUsd: 4500,
          bio: "Ran high-mix axle machining cells with disciplined 5S and quick changeover routines.",
          bonuses: { oeeBoostPct: 4, downtimeReductionPct: 15 },
          statBadges: ["+4% Global OEE", "-15% Downtime"]
        },
        {
          id: "pm_elena_vasquez",
          roleId: "plant_manager",
          name: "Elena Vasquez",
          tier: "Senior",
          priorCompany: "BorgWarner (Auburn Hills)",
          yearsExp: 14,
          salaryMonthlyUsd: 10500,
          signingFeeUsd: 9500,
          bio: "Scaled thermal valve production lines from pilot bays to full Tier-1 OEM launch.",
          bonuses: { oeeBoostPct: 7, downtimeReductionPct: 28 },
          statBadges: ["+7% Global OEE", "-28% Downtime"]
        },
        {
          id: "pm_kenji_takahashi",
          roleId: "plant_manager",
          name: "Kenji Takahashi",
          tier: "Tier-1 Veteran",
          priorCompany: "Toyota Motor Mfg (Georgetown)",
          yearsExp: 20,
          salaryMonthlyUsd: 14800,
          signingFeeUsd: 18000,
          bio: "Toyota Production System sensei who cut unplanned line stoppages nearly in half.",
          bonuses: { oeeBoostPct: 9, downtimeReductionPct: 40 },
          statBadges: ["+9% Global OEE", "-40% Downtime"]
        }
      ]
    },
    {
      id: "cnc_tooling_lead",
      title: "Lead CNC & Tooling Engineer",
      shortTitle: "CNC & Tooling",
      dept: "Machining Engineering",
      accent: "#57bce8",
      code: "CNC",
      svgHint: "+15-28% CNC",
      impactHint: "+15% to +28% CNC & Swiss",
      summary: "Tunes 5-axis G-code, multi-part tombstones, and carbide tool life across mills and lathes.",
      candidates: [
        {
          id: "cnc_derek_kowalski",
          roleId: "cnc_tooling_lead",
          name: "Derek Kowalski",
          tier: "Proven",
          priorCompany: "Livonia Precision Tool & Die",
          yearsExp: 10,
          salaryMonthlyUsd: 6800,
          signingFeeUsd: 3800,
          bio: "Veteran Haas and Citizen Swiss programmer specializing in 6061-T6 billet cycle trims.",
          bonuses: { cncSpeedBoostPct: 15 },
          statBadges: ["+15% CNC & Swiss Speed"]
        },
        {
          id: "cnc_priya_subramanian",
          roleId: "cnc_tooling_lead",
          name: "Priya Subramanian",
          tier: "Senior",
          priorCompany: "Makino Automotive (Mason, OH)",
          yearsExp: 13,
          salaryMonthlyUsd: 9600,
          signingFeeUsd: 8200,
          bio: "Built hydraulic zero-point fixture stacks for unattended multi-pallet aluminum machining.",
          bonuses: { cncSpeedBoostPct: 22 },
          statBadges: ["+22% CNC & Swiss Speed"]
        },
        {
          id: "cnc_henrik_lindholm",
          roleId: "cnc_tooling_lead",
          name: "Henrik Lindholm",
          tier: "Tier-1 Veteran",
          priorCompany: "Sandvik Coromant Powertrain",
          yearsExp: 18,
          salaryMonthlyUsd: 13400,
          signingFeeUsd: 15500,
          bio: "Principal high-speed milling architect delivering lights-out 5-axis aluminum manifolds.",
          bonuses: { cncSpeedBoostPct: 28 },
          statBadges: ["+28% CNC & Swiss Speed"]
        }
      ]
    },
    {
      id: "quality_ppap_director",
      title: "Quality & PPAP Director",
      shortTitle: "Quality & PPAP",
      dept: "Quality Assurance",
      accent: "#f7c774",
      code: "QA",
      svgHint: "-30-55% Defect",
      impactHint: "-30% to -55% Defect | -25% Audit",
      summary: "Leads IATF-16949 audits, PPAP Level 3 sign-offs, SPC control plans, and scrap elimination.",
      candidates: [
        {
          id: "qa_rachel_kim",
          roleId: "quality_ppap_director",
          name: "Rachel Kim",
          tier: "Proven",
          priorCompany: "Magna Powertrain (Troy, MI)",
          yearsExp: 9,
          salaryMonthlyUsd: 7400,
          signingFeeUsd: 4200,
          bio: "ASQ Certified Quality Engineer who streamlined helium and pressure-decay leak fixtures.",
          bonuses: { defectReductionPct: 30, auditDiscountPct: 25 },
          statBadges: ["-30% Defect Rate", "-25% Audit Fees"]
        },
        {
          id: "qa_tobias_weber",
          roleId: "quality_ppap_director",
          name: "Dr. Tobias Weber",
          tier: "Senior",
          priorCompany: "Bosch Mobility (Stuttgart)",
          yearsExp: 15,
          salaryMonthlyUsd: 10800,
          signingFeeUsd: 9800,
          bio: "Six Sigma Black Belt who led zero-PPM PPAP launches for German OEM thermal systems.",
          bonuses: { defectReductionPct: 44, auditDiscountPct: 25 },
          statBadges: ["-44% Defect Rate", "-25% Audit Fees"]
        },
        {
          id: "qa_diane_mercer",
          roleId: "quality_ppap_director",
          name: "Diane Mercer",
          tier: "Tier-1 Veteran",
          priorCompany: "ZF Group North America",
          yearsExp: 21,
          salaryMonthlyUsd: 14200,
          signingFeeUsd: 16500,
          bio: "Former IATF-16949 lead auditor cutting scrap across 12 North American Tier-1 plants.",
          bonuses: { defectReductionPct: 55, auditDiscountPct: 25 },
          statBadges: ["-55% Defect Rate", "-25% Audit Fees"]
        }
      ]
    },
    {
      id: "vp_supply_chain",
      title: "VP Supply Chain & Procurement",
      shortTitle: "Supply Chain",
      dept: "Global Sourcing",
      accent: "#e6a23c",
      code: "SCM",
      svgHint: "-6-12% COGS",
      impactHint: "-6% to -12% COGS | +35% Buffer",
      summary: "Secures direct smelter billet pricing, expands safety buffers, and shields lines from shocks.",
      candidates: [
        {
          id: "scm_carlos_mendez",
          roleId: "vp_supply_chain",
          name: "Carlos Mendez",
          tier: "Proven",
          priorCompany: "Alcoa Rolled Products",
          yearsExp: 10,
          salaryMonthlyUsd: 7600,
          signingFeeUsd: 4800,
          bio: "Midwest aluminum commodity buyer with deep domestic extrusion mill relationships.",
          bonuses: { cogsReductionPct: 6, bufferCapacityBoostPct: 35, shockSeverityMult: 0.5 },
          statBadges: ["-6% Billet COGS", "+35% Buffer", "50% Shock Shield"]
        },
        {
          id: "scm_hannah_brooks",
          roleId: "vp_supply_chain",
          name: "Hannah Brooks",
          tier: "Senior",
          priorCompany: "Lear Corporation (Southfield)",
          yearsExp: 14,
          salaryMonthlyUsd: 11200,
          signingFeeUsd: 10500,
          bio: "Built dual-source resin, wax, and sensor allocations across North America and Europe.",
          bonuses: { cogsReductionPct: 9, bufferCapacityBoostPct: 35, shockSeverityMult: 0.5 },
          statBadges: ["-9% Billet COGS", "+35% Buffer", "50% Shock Shield"]
        },
        {
          id: "scm_victor_okafor",
          roleId: "vp_supply_chain",
          name: "Victor Okafor",
          tier: "Tier-1 Veteran",
          priorCompany: "General Motors Global Metals",
          yearsExp: 19,
          salaryMonthlyUsd: 15400,
          signingFeeUsd: 19000,
          bio: "Negotiated multi-year primary alloy tonnage hedges and tariff-shielded bonded stock.",
          bonuses: { cogsReductionPct: 12, bufferCapacityBoostPct: 35, shockSeverityMult: 0.5 },
          statBadges: ["-12% Billet COGS", "+35% Buffer", "50% Shock Shield"]
        }
      ]
    },
    {
      id: "robotics_controls_lead",
      title: "Robotics & Controls Lead",
      shortTitle: "Robotics & PLC",
      dept: "Automation & Controls",
      accent: "#38d8ff",
      code: "ROB",
      svgHint: "+18-30% Robot",
      impactHint: "+18% to +30% Robotics | -15% CapEx",
      summary: "Integrates 6-axis robotic cells, synchronized servo gantries, and machine-vision inspection.",
      candidates: [
        {
          id: "rob_samir_patel",
          roleId: "robotics_controls_lead",
          name: "Samir Patel",
          tier: "Proven",
          priorCompany: "FANUC America (Rochester Hills)",
          yearsExp: 8,
          salaryMonthlyUsd: 7800,
          signingFeeUsd: 4600,
          bio: "PLC and cobot integrator cutting nutrunner cycle dead-time across assembly stations.",
          bonuses: { roboticsSpeedBoostPct: 18, upgradeCapexDiscountPct: 15 },
          statBadges: ["+18% Robotics Speed", "-15% Upgrade CapEx"]
        },
        {
          id: "rob_nadia_volkov",
          roleId: "robotics_controls_lead",
          name: "Nadia Volkov",
          tier: "Senior",
          priorCompany: "KUKA Systems (Sterling Heights)",
          yearsExp: 13,
          salaryMonthlyUsd: 11000,
          signingFeeUsd: 9600,
          bio: "Commissioned dual-gantry high-speed servo assembly lines with inline torque telemetry.",
          bonuses: { roboticsSpeedBoostPct: 24, upgradeCapexDiscountPct: 15 },
          statBadges: ["+24% Robotics Speed", "-15% Upgrade CapEx"]
        },
        {
          id: "rob_owen_callahan",
          roleId: "robotics_controls_lead",
          name: "Owen Callahan",
          tier: "Tier-1 Veteran",
          priorCompany: "Tesla Gigafactory Automation",
          yearsExp: 17,
          salaryMonthlyUsd: 14900,
          signingFeeUsd: 17500,
          bio: "Principal lights-out vision cell architect integrating custom cells well below OEM vendor quotes.",
          bonuses: { roboticsSpeedBoostPct: 30, upgradeCapexDiscountPct: 15 },
          statBadges: ["+30% Robotics Speed", "-15% Upgrade CapEx"]
        }
      ]
    },
    {
      id: "vp_oem_sales",
      title: "VP Automotive OEM Sales",
      shortTitle: "OEM Sales",
      dept: "Commercial Growth",
      accent: "#6ef5b8",
      code: "OEM",
      svgHint: "+5-9% OEM ASP",
      impactHint: "+5% to +9% OEM Price | Share Boost",
      summary: "Wins multi-year Tier-1 powertrain contracts, defends unit margins, and accelerates OEM trust.",
      candidates: [
        {
          id: "oem_greg_holloway",
          roleId: "vp_oem_sales",
          name: "Greg Holloway",
          tier: "Proven",
          priorCompany: "Gentex Automotive (Detroit)",
          yearsExp: 11,
          salaryMonthlyUsd: 8200,
          signingFeeUsd: 5200,
          bio: "Detroit account executive skilled at engineering value-add price adjustments on fleet POs.",
          bonuses: { oemPriceBoostPct: 5, relationAccelPct: 20, shareAccelPct: 15 },
          statBadges: ["+5% OEM Pricing", "+20% Rel / +15% Share"]
        },
        {
          id: "oem_claire_beaumont",
          roleId: "vp_oem_sales",
          name: "Claire Beaumont",
          tier: "Senior",
          priorCompany: "Valeo Thermal Systems",
          yearsExp: 15,
          salaryMonthlyUsd: 11800,
          signingFeeUsd: 11000,
          bio: "Closed European and Japanese hybrid thermal awards with top-quartile gross margins.",
          bonuses: { oemPriceBoostPct: 7, relationAccelPct: 35, shareAccelPct: 28 },
          statBadges: ["+7% OEM Pricing", "+35% Rel / +28% Share"]
        },
        {
          id: "oem_darius_sterling",
          roleId: "vp_oem_sales",
          name: "Darius Sterling",
          tier: "Tier-1 Veteran",
          priorCompany: "Aptiv Powertrain Commercial",
          yearsExp: 20,
          salaryMonthlyUsd: 16200,
          signingFeeUsd: 20500,
          bio: "Direct executive access to EV platform sourcing boards across Detroit, Munich, and Austin.",
          bonuses: { oemPriceBoostPct: 9, relationAccelPct: 50, shareAccelPct: 40 },
          statBadges: ["+9% OEM Pricing", "+50% Rel / +40% Share"]
        }
      ]
    }
  ];

  const ORG_ROLE_MAP = {};
  const CANDIDATE_MAP = {};
  for (let i = 0; i < ORG_ROLES.length; i++) {
    const role = ORG_ROLES[i];
    ORG_ROLE_MAP[role.id] = role;
    for (let j = 0; j < role.candidates.length; j++) {
      CANDIDATE_MAP[role.candidates[j].id] = role.candidates[j];
    }
  }

  const SHIFT_TIERS = [
    {
      shifts: 1,
      id: "shift_1",
      code: "1-SHIFT",
      shortLabel: "1-Shift Day",
      name: "1-Shift Day Operations",
      hoursLabel: "06:00 - 14:30 (40 hr/wk)",
      throughputMult: 1.0,
      floorPayrollMult: 1.0,
      shiftDiffPct: 0,
      activationCostUsd: 0,
      staffCapBonusStarter: 0,
      staffCapBonusMega: 0,
      summary: "Standard single-shift daylight crew operating at 1.00x baseline plant throughput."
    },
    {
      shifts: 2,
      id: "shift_2",
      code: "2-SHIFT",
      shortLabel: "2-Shift Swing",
      name: "2-Shift Swing Operations",
      hoursLabel: "06:00 - 23:00 (80 hr/wk)",
      throughputMult: 1.85,
      floorPayrollMult: 1.92,
      shiftDiffPct: 10,
      activationCostUsd: 12000,
      staffCapBonusStarter: 4,
      staffCapBonusMega: 4,
      summary: "Adds Swing Shift crew (+10% shift differential) scaling live throughput and run-rate to 1.85x."
    },
    {
      shifts: 3,
      id: "shift_3",
      code: "3-SHIFT 24/7",
      shortLabel: "3-Shift 24/7",
      name: "3-Shift 24/7 Lights-Out",
      hoursLabel: "24/7 Continuous (168 hr/wk)",
      throughputMult: 2.65,
      floorPayrollMult: 2.84,
      shiftDiffPct: 18,
      activationCostUsd: 26000,
      staffCapBonusStarter: 6,
      staffCapBonusMega: 8,
      summary: "Full 24/7 Night Shift crew (+18% differential) driving continuous 2.65x plant output."
    }
  ];

  const SHIFT_MAP = {};
  for (let i = 0; i < SHIFT_TIERS.length; i++) {
    SHIFT_MAP[SHIFT_TIERS[i].shifts] = SHIFT_TIERS[i];
  }

  function getRoleById(roleId) {
    return ORG_ROLE_MAP[roleId] || null;
  }

  function getCandidateById(candidateId) {
    return CANDIDATE_MAP[candidateId] || null;
  }

  function getShiftTier(shifts) {
    const n = Math.max(1, Math.min(3, Math.round(Number(shifts || 1))));
    return SHIFT_MAP[n] || SHIFT_TIERS[0];
  }

  function createInitialOrgState() {
    const hired = {};
    for (let i = 0; i < ORG_ROLES.length; i++) {
      hired[ORG_ROLES[i].id] = null;
    }
    return {
      version: 1,
      hiredByRole: hired,
      activeShifts: 1,
      unlockedShifts: 1,
      selectedRoleId: ORG_ROLES[0].id,
      totalSigningSpentUsd: 0,
      recentHires: [
        "Founder / CEO leading Day Shift operations. 6 key Tier-1 leadership seats open."
      ]
    };
  }

  function ensureOrgState(simState) {
    if (!simState) return createInitialOrgState();
    if (!simState.orgHiring || typeof simState.orgHiring !== "object") {
      simState.orgHiring = createInitialOrgState();
    } else {
      if (!simState.orgHiring.hiredByRole || typeof simState.orgHiring.hiredByRole !== "object") {
        simState.orgHiring.hiredByRole = createInitialOrgState().hiredByRole;
      }
      for (let i = 0; i < ORG_ROLES.length; i++) {
        const rid = ORG_ROLES[i].id;
        if (!(rid in simState.orgHiring.hiredByRole)) {
          simState.orgHiring.hiredByRole[rid] = null;
        }
      }
      if (!simState.orgHiring.activeShifts) simState.orgHiring.activeShifts = 1;
      if (!simState.orgHiring.unlockedShifts) simState.orgHiring.unlockedShifts = simState.orgHiring.activeShifts;
      if (!simState.orgHiring.selectedRoleId || !ORG_ROLE_MAP[simState.orgHiring.selectedRoleId]) {
        simState.orgHiring.selectedRoleId = ORG_ROLES[0].id;
      }
      if (!Array.isArray(simState.orgHiring.recentHires)) simState.orgHiring.recentHires = [];
    }
    return simState.orgHiring;
  }

  function pushOrgLog(orgState, text) {
    if (!orgState.recentHires) orgState.recentHires = [];
    orgState.recentHires.unshift(text);
    if (orgState.recentHires.length > 14) orgState.recentHires.length = 14;
  }

  function getSeatedCandidate(orgState, roleId) {
    if (!orgState || !orgState.hiredByRole) return null;
    const cid = orgState.hiredByRole[roleId];
    return cid ? getCandidateById(cid) : null;
  }

  function getOrgModifiers(orgState) {
    const st = orgState || createInitialOrgState();
    const shiftTier = getShiftTier(st.activeShifts || 1);

    let filledCount = 0;
    let execPayroll = 0;
    let oeeBoostPct = 0;
    let downtimeReductionPct = 0;
    let cncSpeedBoostPct = 0;
    let defectReductionPct = 0;
    let auditDiscountPct = 0;
    let cogsReductionPct = 0;
    let bufferCapacityBoostPct = 0;
    let shockSeverityMult = 1.0;
    let roboticsSpeedBoostPct = 0;
    let upgradeCapexDiscountPct = 0;
    let oemPriceBoostPct = 0;
    let relationAccelPct = 0;
    let shareAccelPct = 0;

    for (let i = 0; i < ORG_ROLES.length; i++) {
      const role = ORG_ROLES[i];
      const cand = getSeatedCandidate(st, role.id);
      if (!cand) continue;
      filledCount++;
      execPayroll += cand.salaryMonthlyUsd || 0;
      const b = cand.bonuses || {};
      if (b.oeeBoostPct) oeeBoostPct += b.oeeBoostPct;
      if (b.downtimeReductionPct) downtimeReductionPct += b.downtimeReductionPct;
      if (b.cncSpeedBoostPct) cncSpeedBoostPct += b.cncSpeedBoostPct;
      if (b.defectReductionPct) defectReductionPct += b.defectReductionPct;
      if (b.auditDiscountPct) auditDiscountPct = Math.max(auditDiscountPct, b.auditDiscountPct);
      if (b.cogsReductionPct) cogsReductionPct += b.cogsReductionPct;
      if (b.bufferCapacityBoostPct) bufferCapacityBoostPct += b.bufferCapacityBoostPct;
      if (typeof b.shockSeverityMult === "number") {
        shockSeverityMult = Math.min(shockSeverityMult, b.shockSeverityMult);
      }
      if (b.roboticsSpeedBoostPct) roboticsSpeedBoostPct += b.roboticsSpeedBoostPct;
      if (b.upgradeCapexDiscountPct) upgradeCapexDiscountPct = Math.max(upgradeCapexDiscountPct, b.upgradeCapexDiscountPct);
      if (b.oemPriceBoostPct) oemPriceBoostPct += b.oemPriceBoostPct;
      if (b.relationAccelPct) relationAccelPct += b.relationAccelPct;
      if (b.shareAccelPct) shareAccelPct += b.shareAccelPct;
    }

    const totalRoles = ORG_ROLES.length;
    const pmWearCut = downtimeReductionPct > 0 ? Math.min(22, Math.round(downtimeReductionPct * 0.55)) : 0;
    const cncWearCut = cncSpeedBoostPct > 0 ? Math.min(23, Math.round((cncSpeedBoostPct / 28) * 23)) : 0;
    const wearReductionPct = Math.min(45, pmWearCut + cncWearCut);
    const wearRateMult = Number((1 - wearReductionPct / 100).toFixed(4));
    return {
      filledCount: filledCount,
      vacantCount: Math.max(0, totalRoles - filledCount),
      totalRoles: totalRoles,
      executivePayrollMonthlyUsd: Math.round(execPayroll),
      activeShifts: shiftTier.shifts,
      unlockedShifts: Math.max(shiftTier.shifts, st.unlockedShifts || 1),
      shiftCode: shiftTier.code,
      shiftShortLabel: shiftTier.shortLabel,
      shiftName: shiftTier.name,
      shiftHoursLabel: shiftTier.hoursLabel,
      shiftThroughputMult: shiftTier.throughputMult,
      shiftFloorPayrollMult: shiftTier.floorPayrollMult,
      shiftDiffPct: shiftTier.shiftDiffPct,
      oeeBoostPct: oeeBoostPct,
      downtimeReductionPct: downtimeReductionPct,
      wearReductionPct: wearReductionPct,
      wearRateMult: wearRateMult,
      globalSpeedMult: Number((1 + downtimeReductionPct * 0.003 + oeeBoostPct * 0.006).toFixed(4)),
      cncSpeedBoostPct: cncSpeedBoostPct,
      cncSpeedMult: Number((1 + cncSpeedBoostPct / 100).toFixed(4)),
      defectReductionPct: defectReductionPct,
      defectMult: Number(Math.max(0.2, 1 - defectReductionPct / 100).toFixed(4)),
      auditDiscountPct: auditDiscountPct,
      auditFeeMult: Number((1 - auditDiscountPct / 100).toFixed(4)),
      cogsReductionPct: cogsReductionPct,
      cogsMult: Number((1 - cogsReductionPct / 100).toFixed(4)),
      bufferCapacityBoostPct: bufferCapacityBoostPct,
      bufferCapacityMult: Number((1 + bufferCapacityBoostPct / 100).toFixed(4)),
      shockSeverityMult: shockSeverityMult,
      roboticsSpeedBoostPct: roboticsSpeedBoostPct,
      roboticsSpeedMult: Number((1 + roboticsSpeedBoostPct / 100).toFixed(4)),
      upgradeCapexDiscountPct: upgradeCapexDiscountPct,
      upgradeCapexMult: Number((1 - upgradeCapexDiscountPct / 100).toFixed(4)),
      oemPriceBoostPct: oemPriceBoostPct,
      oemPriceMult: Number((1 + oemPriceBoostPct / 100).toFixed(4)),
      relationAccelPct: relationAccelPct,
      relationAccelMult: Number((1 + relationAccelPct / 100).toFixed(4)),
      shareAccelPct: shareAccelPct,
      shareAccelMult: Number((1 + shareAccelPct / 100).toFixed(4))
    };
  }

  function hireCandidate(orgState, roleId, candidateId, simState) {
    const role = getRoleById(roleId);
    if (!role) return { ok: false, reason: "Unknown executive role." };
    const cand = getCandidateById(candidateId);
    if (!cand || cand.roleId !== roleId) {
      return { ok: false, reason: "Candidate does not match role." };
    }
    const prevId = orgState.hiredByRole[roleId];
    if (prevId === candidateId) {
      return { ok: false, reason: cand.name + " is already seated as " + role.title + "." };
    }
    const fee = cand.signingFeeUsd || 0;
    if (simState && typeof simState.cash === "number" && simState.cash < fee) {
      return { ok: false, reason: "Insufficient cash ($" + fee.toLocaleString() + " signing fee required)." };
    }
    const replaced = prevId ? getCandidateById(prevId) : null;
    if (simState && typeof simState.cash === "number" && fee > 0) {
      simState.cash = Number((simState.cash - fee).toFixed(2));
    }
    orgState.hiredByRole[roleId] = candidateId;
    orgState.selectedRoleId = roleId;
    orgState.totalSigningSpentUsd = (orgState.totalSigningSpentUsd || 0) + fee;
    const msg = replaced
      ? ("Replaced " + replaced.name + " with " + cand.name + " as " + role.title + " ($" + cand.salaryMonthlyUsd.toLocaleString() + "/mo).")
      : ("Hired " + cand.name + " as " + role.title + " (" + cand.statBadges.join(", ") + ").");
    pushOrgLog(orgState, msg);
    return {
      ok: true,
      role: role,
      candidate: cand,
      replaced: replaced,
      signingFee: fee,
      cashDelta: -fee,
      modifiers: getOrgModifiers(orgState)
    };
  }

  function releaseExecutive(orgState, roleId) {
    const role = getRoleById(roleId);
    if (!role) return { ok: false, reason: "Unknown executive role." };
    const prevId = orgState.hiredByRole[roleId];
    if (!prevId) return { ok: false, reason: role.title + " seat is already open." };
    const removed = getCandidateById(prevId);
    orgState.hiredByRole[roleId] = null;
    pushOrgLog(orgState, "Vacated " + role.title + " seat (" + (removed ? removed.name : prevId) + " departed).");
    return { ok: true, role: role, removed: removed, modifiers: getOrgModifiers(orgState) };
  }

  function activateShiftTier(orgState, targetShifts, simState) {
    const target = Math.round(Number(targetShifts || 1));
    const tier = SHIFT_MAP[target];
    if (!tier) return { ok: false, reason: "Invalid shift configuration." };

    const unlocked = Math.max(1, orgState.unlockedShifts || 1);
    if (target === orgState.activeShifts) {
      return { ok: false, reason: tier.name + " is already active." };
    }
    if (target > unlocked + 1) {
      return { ok: false, reason: "Activate 2-Shift Swing Operations before unlocking 3-Shift 24/7." };
    }

    const needsUnlock = target > unlocked;
    const cost = needsUnlock ? tier.activationCostUsd : 0;
    if (cost > 0 && simState && typeof simState.cash === "number" && simState.cash < cost) {
      return { ok: false, reason: "Insufficient cash ($" + cost.toLocaleString() + " shift onboarding required)." };
    }
    if (cost > 0 && simState && typeof simState.cash === "number") {
      simState.cash = Number((simState.cash - cost).toFixed(2));
    }

    orgState.activeShifts = target;
    if (target > unlocked) {
      orgState.unlockedShifts = target;
    }
    pushOrgLog(
      orgState,
      (needsUnlock ? "Expanded plant to " : "Switched plant to ") +
        tier.name + " (" + tier.throughputMult.toFixed(2) + "x throughput" +
        (tier.shiftDiffPct > 0 ? ", +" + tier.shiftDiffPct + "% shift differential" : "") + ")."
    );
    return {
      ok: true,
      tier: tier,
      unlockedNow: needsUnlock,
      cost: cost,
      cashDelta: -cost,
      activeShifts: orgState.activeShifts,
      unlockedShifts: orgState.unlockedShifts,
      modifiers: getOrgModifiers(orgState)
    };
  }

  function computeOrgHeadcount(orgState, factoryState, simState) {
    const mods = getOrgModifiers(orgState);
    const activeFloorVisible = factoryState && Array.isArray(factoryState.workerAssignments)
      ? factoryState.workerAssignments.length
      : 6;
    const baseShiftFloor = factoryState && typeof factoryState.baseShiftWorkerCount === "number"
      ? factoryState.baseShiftWorkerCount
      : Math.min(activeFloorVisible, (factoryState && (factoryState.stage >= 4 || factoryState.surgeDensity)) ? 12 : 6);
    const hiredObj = (simState && simState.hiredStaff) || {};
    let hiredExtra = 0;
    const keys = Object.keys(hiredObj);
    for (let i = 0; i < keys.length; i++) {
      hiredExtra += Number(hiredObj[keys[i]] || 0);
    }
    const singleShiftCrew = Math.max(4, baseShiftFloor + hiredExtra);
    const totalShiftCrew = Math.round(singleShiftCrew * (mods.activeShifts === 3 ? 2.55 : mods.activeShifts === 2 ? 1.8 : 1.0));
    return {
      founder: 1,
      executives: mods.filledCount,
      totalRoles: mods.totalRoles,
      activeFloorVisible: activeFloorVisible,
      singleShiftCrew: singleShiftCrew,
      totalShiftCrew: totalShiftCrew,
      totalHeadcount: 1 + mods.filledCount + totalShiftCrew
    };
  }

  function computeShiftRoiPreview(orgState, targetShifts, oemSummary) {
    const curTier = getShiftTier(orgState && orgState.activeShifts);
    const tgtTier = getShiftTier(targetShifts);
    const curRunRate = (oemSummary && oemSummary.monthlyRunRateUsd) || 0;
    const curGmPct = (oemSummary && oemSummary.unitGrossMarginPct) || 60;
    const baseFloorPay = (oemSummary && oemSummary.baseFloorPayrollUsd) || 27600;

    const ratio = tgtTier.throughputMult / Math.max(0.1, curTier.throughputMult);
    const projectedRunRate = Math.round(curRunRate * ratio);
    const runRateDelta = projectedRunRate - curRunRate;
    const grossProfitDelta = Math.round(runRateDelta * (curGmPct / 100));

    const curFloorPay = Math.round(baseFloorPay * curTier.floorPayrollMult);
    const projectedFloorPay = Math.round(baseFloorPay * tgtTier.floorPayrollMult);
    const payrollDelta = projectedFloorPay - curFloorPay;
    const netEbitdaDelta = grossProfitDelta - payrollDelta;

    return {
      targetShifts: tgtTier.shifts,
      runRateDeltaUsd: runRateDelta,
      grossProfitDeltaUsd: grossProfitDelta,
      payrollDeltaUsd: payrollDelta,
      netEbitdaDeltaUsd: netEbitdaDelta,
      projectedRunRateUsd: projectedRunRate,
      projectedFloorPayrollUsd: projectedFloorPay
    };
  }

  function serializeOrgState(orgState) {
    return JSON.stringify(orgState);
  }

  function deserializeOrgState(raw) {
    try {
      const parsed = typeof raw === "string"
        ? JSON.parse(raw)
        : (raw && typeof raw === "object" ? JSON.parse(JSON.stringify(raw)) : null);
      if (!parsed || typeof parsed !== "object") return createInitialOrgState();
      const base = createInitialOrgState();
      const merged = Object.assign(base, parsed);
      merged.hiredByRole = Object.assign(base.hiredByRole, parsed.hiredByRole || {});
      merged.activeShifts = Math.max(1, Math.min(3, Math.round(Number(merged.activeShifts || 1))));
      merged.unlockedShifts = Math.max(merged.activeShifts, Math.min(3, Math.round(Number(merged.unlockedShifts || merged.activeShifts))));
      if (!ORG_ROLE_MAP[merged.selectedRoleId]) merged.selectedRoleId = ORG_ROLES[0].id;
      merged.recentHires = Array.isArray(parsed.recentHires) ? parsed.recentHires.slice(0, 14) : base.recentHires;
      return merged;
    } catch (_) {
      return createInitialOrgState();
    }
  }

  return {
    ORG_ROLES,
    ORG_ROLE_MAP,
    CANDIDATE_MAP,
    SHIFT_TIERS,
    SHIFT_MAP,
    getRoleById,
    getCandidateById,
    getShiftTier,
    createInitialOrgState,
    ensureOrgState,
    getSeatedCandidate,
    getOrgModifiers,
    hireCandidate,
    releaseExecutive,
    activateShiftTier,
    computeOrgHeadcount,
    computeShiftRoiPreview,
    serializeOrgState,
    deserializeOrgState
  };
});
