/* Epiphany: Deterministic Simulation Engine (Browser + Node ESM/CJS compatible) */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  root.EPIPHANY_SIM = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const SAVE_VERSION = 1;
  const LABOR_BURDEN = 1.45;
  const FOUNDER_DAILY_HOURS = 10;

  const SUBASSEMBLIES = [
    { id: "A", name: "A: Housing & Ports", range: [1, 4], color: "#d99b43" },
    { id: "B", name: "B: Wax Thermal Cartridge", range: [5, 9], color: "#e6b85c" },
    { id: "C", name: "C: Spool & Fail-Safe", range: [10, 14], color: "#5db7e8" },
    { id: "D", name: "D: Cover & Fastening", range: [15, 20], color: "#52d198" }
  ];

  const BOM_PARTS = [
    {
      idx: 1,
      id: "part_01",
      name: "Main 3-Way Valve Housing",
      subassembly: "A",
      subassemblyName: "A: Housing & Ports",
      material: "CNC-milled 6061-T6 aluminum, Type III hard anodized",
      spec: "6061-T6 Type III Hard Anodized | Bore 34.00 +/- 0.02 mm | 2.5 bar burst",
      role: "Structural 3-port coolant manifold body with stepped spool bore rated to 120C and 2.5 bar burst",
      tool: "Soft-jaw bench vise",
      unitCostUsd: 22.5,
      sfx: "sfx_metal_fit",
      needsTorque: false,
      torqueNm: 0,
      tolerance: "+/- 0.015 mm",
      toleranceMm: 0.015,
      torqueSpec: "Vise Clamp 25.0 Nm",
      torqueSpecNm: 25.0,
      axisLabel: "Origin Datum",
      explodeVec: [0, 0, 0]
    },
    {
      idx: 2,
      id: "part_02",
      name: "PTFE-Bronze Guide Bushing",
      subassembly: "A",
      subassemblyName: "A: Housing & Ports",
      material: "Sintered SAE 841 PTFE-impregnated bronze",
      spec: "SAE 841 PTFE-Bronze | 0.02 mm running clearance",
      role: "Low-friction radial guide bearing holding 0.02 mm running clearance on spool stem",
      tool: "Manual arbor press + bushing driver",
      unitCostUsd: 2.4,
      sfx: "sfx_metal_fit",
      needsTorque: false,
      torqueNm: 0,
      tolerance: "+/- 0.010 mm",
      toleranceMm: 0.01,
      torqueSpec: "Press-Fit 4.2 kN",
      torqueSpecNm: 0,
      axisLabel: "+X Bore Axis",
      explodeVec: [0, 0.035, 0]
    },
    {
      idx: 3,
      id: "part_03",
      name: "Primary Coolant Inlet Barb Fitting",
      subassembly: "A",
      subassemblyName: "A: Housing & Ports",
      material: "CNC-turned C36000 free-machining brass",
      spec: "C36000 Brass | 3/4-in NPT to 19 mm barb",
      role: "3/4-inch NPT to 19 mm barbed port receiving hot coolant from cylinder head / LCEM",
      tool: "24 mm open-end wrench + PTFE thread sealant",
      unitCostUsd: 3.2,
      sfx: "sfx_brass_thread",
      needsTorque: false,
      torqueNm: 0,
      tolerance: "+/- 0.025 mm",
      toleranceMm: 0.025,
      torqueSpec: "18.0 Nm (NPT)",
      torqueSpecNm: 18.0,
      axisLabel: "-X Inlet Port",
      explodeVec: [-0.075, 0, 0]
    },
    {
      idx: 4,
      id: "part_04",
      name: "Bypass Recirculation Barb Fitting",
      subassembly: "A",
      subassemblyName: "A: Housing & Ports",
      material: "CNC-turned C36000 free-machining brass",
      spec: "C36000 Brass | 3/4-in NPT to 19 mm bypass port",
      role: "3/4-inch NPT to 19 mm barbed port feeding the rapid-warm-up block and oil-warmer loop",
      tool: "24 mm open-end wrench + PTFE thread sealant",
      unitCostUsd: 3.2,
      sfx: "sfx_brass_thread",
      needsTorque: false,
      torqueNm: 0,
      tolerance: "+/- 0.025 mm",
      toleranceMm: 0.025,
      torqueSpec: "18.0 Nm (NPT)",
      torqueSpecNm: 18.0,
      axisLabel: "+Z Bypass Port",
      explodeVec: [0.075, 0, 0]
    },
    {
      idx: 5,
      id: "part_05",
      name: "Thermal Wax Element Cup",
      subassembly: "B",
      subassemblyName: "B: Wax Thermal Cartridge",
      material: "Deep-drawn C26000 brass cup with copper-blended 82C paraffin wax",
      spec: "C26000 Brass 82C Paraffin | 12% volume expansion | 110 N thrust",
      role: "Expands 12% by volume from 82C to 92C to generate 110 N zero-electronics actuation thrust",
      tool: "85C hot-water verification mug + gloved placement",
      unitCostUsd: 9.8,
      sfx: "sfx_metal_pick",
      needsTorque: false,
      torqueNm: 0,
      tolerance: "+/- 0.015 mm",
      toleranceMm: 0.015,
      torqueSpec: "Slip-Fit 0.03 mm",
      torqueSpecNm: 0,
      axisLabel: "+X Bore Axis",
      explodeVec: [0, 0.065, 0]
    },
    {
      idx: 6,
      id: "part_06",
      name: "Actuator Diaphragm Boot",
      subassembly: "B",
      subassemblyName: "B: Wax Thermal Cartridge",
      material: "Peroxide-cured EPDM elastomer (70 Shore A, -40C to 135C)",
      spec: "Peroxide-Cured EPDM 70 Shore A | -40C to 135C glycol-rated",
      role: "Hermetic rolling squeeze sleeve sealing paraffin wax against coolant and piston pin",
      tool: "Glycol assembly lube + nylon seating stylus",
      unitCostUsd: 1.6,
      sfx: "sfx_oring_seat",
      needsTorque: false,
      torqueNm: 0,
      tolerance: "+/- 0.050 mm",
      toleranceMm: 0.05,
      torqueSpec: "Hand Seat + Lube",
      torqueSpecNm: 0,
      axisLabel: "+X Bore Axis",
      explodeVec: [0, 0.088, 0]
    },
    {
      idx: 7,
      id: "part_07",
      name: "Hardened Actuator Thrust Pin",
      subassembly: "B",
      subassemblyName: "B: Wax Thermal Cartridge",
      material: "Centerless-ground 17-4PH H900 stainless steel (44 HRC, Ra 0.3 um)",
      spec: "17-4PH Thrust Pin 4.00 +/- 0.01 mm | 44 HRC | 8.0 mm stroke",
      role: "Converts wax volume expansion into smooth 8.0 mm linear valve stroke without galling",
      tool: "Digital vernier caliper (4.00 +/- 0.01 mm check) + hand insert",
      unitCostUsd: 2.1,
      sfx: "sfx_metal_fit",
      needsTorque: false,
      torqueNm: 0,
      tolerance: "+/- 0.010 mm",
      toleranceMm: 0.01,
      torqueSpec: "H6 Sliding Fit",
      torqueSpecNm: 0,
      axisLabel: "+X Bore Axis",
      explodeVec: [0, 0.115, 0]
    },
    {
      idx: 8,
      id: "part_08",
      name: "Actuator Retention Circlip",
      subassembly: "B",
      subassemblyName: "B: Wax Thermal Cartridge",
      material: "Spring-tempered 301 stainless steel",
      spec: "301 Stainless Internal Circlip | Positive flange retention",
      role: "Mechanically locks wax cup flange into primary valve spool carrier",
      tool: "Internal snap-ring pliers",
      unitCostUsd: 0.45,
      sfx: "sfx_spring_click",
      needsTorque: false,
      torqueNm: 0,
      tolerance: "+/- 0.030 mm",
      toleranceMm: 0.03,
      torqueSpec: "Snap-Ring Lock",
      torqueSpecNm: 0,
      axisLabel: "+X/+Y Circlip Slot",
      explodeVec: [0, 0.132, 0]
    },
    {
      idx: 9,
      id: "part_09",
      name: "Air-Bleed Jiggle-Pin Check Valve",
      subassembly: "B",
      subassemblyName: "B: Wax Thermal Cartridge",
      material: "Stamped 304 stainless steel",
      spec: "304 Stainless Jiggle-Pin | Zero air-pocket thermal lag",
      role: "Vents trapped air during coolant fill to eliminate dry-wax thermal response lag",
      tool: "Needle-nose tweezers + staking punch",
      unitCostUsd: 0.75,
      sfx: "sfx_metal_pick",
      needsTorque: false,
      torqueNm: 0,
      tolerance: "+/- 0.025 mm",
      toleranceMm: 0.025,
      torqueSpec: "Staked Bleed Port",
      torqueSpecNm: 0,
      axisLabel: "+X/+Y Bleed Port",
      explodeVec: [0.025, 0.145, 0.022]
    },
    {
      idx: 10,
      id: "part_10",
      name: "Primary Dual-Action Valve Spool",
      subassembly: "C",
      subassemblyName: "C: Spool & Fail-Safe",
      material: "Precision-turned 316L stainless steel",
      spec: "316L Stainless Dual-Action Spool | 0.05 mm bore fit",
      role: "Simultaneously opens radiator flow while throttling bypass port across 8.0 mm stroke",
      tool: "0.05 mm feeler gauge + hand slide",
      unitCostUsd: 8.6,
      sfx: "sfx_metal_fit",
      needsTorque: false,
      torqueNm: 0,
      tolerance: "+/- 0.012 mm",
      toleranceMm: 0.012,
      torqueSpec: "0.05 mm Bore Fit",
      torqueSpecNm: 0,
      axisLabel: "+X Bore Axis",
      explodeVec: [0, 0.168, 0]
    },
    {
      idx: 11,
      id: "part_11",
      name: "Radiator Port Face Seal Ring",
      subassembly: "C",
      subassemblyName: "C: Spool & Fail-Safe",
      material: "Molded peroxide-cured EPDM (70 Shore A)",
      spec: "Peroxide-Cured EPDM 70 Shore A | <1 sccm cold isolation",
      role: "Enforces <1 sccm zero-leak radiator isolation below 82C for peak cold-start warm-up",
      tool: "Non-marring nylon O-ring pick",
      unitCostUsd: 1.35,
      sfx: "sfx_oring_seat",
      needsTorque: false,
      torqueNm: 0,
      tolerance: "+/- 0.040 mm",
      toleranceMm: 0.04,
      torqueSpec: "18% Crush Seat",
      torqueSpecNm: 0,
      axisLabel: "+X Bore Axis",
      explodeVec: [0, 0.192, 0]
    },
    {
      idx: 12,
      id: "part_12",
      name: "Primary Calibrated Return Spring",
      subassembly: "C",
      subassemblyName: "C: Spool & Fail-Safe",
      material: "Shot-peened 302 stainless steel helical spring (30 N preload)",
      spec: "302 Stainless Helical Spring | 30 N calibrated return preload",
      role: "Closes radiator port cleanly below 80C as cooling paraffin contracts",
      tool: "Bench spring compressor fork",
      unitCostUsd: 2.25,
      sfx: "sfx_spring_click",
      needsTorque: false,
      torqueNm: 0,
      tolerance: "+/- 0.050 mm",
      toleranceMm: 0.05,
      torqueSpec: "30.0 N Preload",
      torqueSpecNm: 0,
      axisLabel: "+X Bore Axis",
      explodeVec: [0, 0.222, 0]
    },
    {
      idx: 13,
      id: "part_13",
      name: "Fail-Safe Over-Pressure Relief Disc",
      subassembly: "C",
      subassemblyName: "C: Spool & Fail-Safe",
      material: "Stamped 304 stainless steel",
      spec: "304 Stainless Relief Disc | 1.8 bar fail-safe crack pressure",
      role: "Cracks open at 1.8 bar delta-P if thermal actuator sticks, preventing engine overheating",
      tool: "Alignment mandrel + hand placement",
      unitCostUsd: 1.9,
      sfx: "sfx_metal_fit",
      needsTorque: false,
      torqueNm: 0,
      tolerance: "+/- 0.020 mm",
      toleranceMm: 0.02,
      torqueSpec: "1.8 bar Relief Seat",
      torqueSpecNm: 0,
      axisLabel: "+X Bore Axis",
      explodeVec: [0, 0.248, 0]
    },
    {
      idx: 14,
      id: "part_14",
      name: "Fail-Safe Relief Wave Spring",
      subassembly: "C",
      subassemblyName: "C: Spool & Fail-Safe",
      material: "17-7PH stainless steel conical wave spring (45 N crack load)",
      spec: "17-7PH Wave Spring | 45 N calibrated crack load",
      role: "Holds over-pressure relief disc seated during normal water-pump operation",
      tool: "Centering pin snap-fit",
      unitCostUsd: 1.4,
      sfx: "sfx_spring_click",
      needsTorque: false,
      torqueNm: 0,
      tolerance: "+/- 0.030 mm",
      toleranceMm: 0.03,
      torqueSpec: "45.0 N Crack Load",
      torqueSpecNm: 0,
      axisLabel: "+X Bore Axis",
      explodeVec: [0, 0.268, 0]
    },
    {
      idx: 15,
      id: "part_15",
      name: "Housing Main Cover O-Ring",
      subassembly: "D",
      subassemblyName: "D: Cover & Fastening",
      material: "Peroxide-cured EPDM AS568-136 static O-ring",
      spec: "Peroxide-Cured EPDM AS568-136 | Primary external static seal",
      role: "Provides primary external coolant seal between billet body and radiator dome cover",
      tool: "Nylon O-ring pick + glycol lube",
      unitCostUsd: 1.1,
      sfx: "sfx_oring_seat",
      needsTorque: false,
      torqueNm: 0,
      tolerance: "+/- 0.040 mm",
      toleranceMm: 0.04,
      torqueSpec: "22% Static Crush",
      torqueSpecNm: 0,
      axisLabel: "+X Flange Groove",
      explodeVec: [0, 0.292, 0]
    },
    {
      idx: 16,
      id: "part_16",
      name: "Radiator Outlet Dome End Cap",
      subassembly: "D",
      subassemblyName: "D: Cover & Fastening",
      material: "CNC-milled 6061-T6 aluminum, Type III anodized, 19 mm beaded neck",
      spec: "6061-T6 Dome Cap | 19 mm beaded outlet | 3-boss flange",
      role: "Houses return spring seat, reacts thrust pin load, and routes hot flow to radiator hose",
      tool: "Alignment dowel + hand seat",
      unitCostUsd: 12.4,
      sfx: "sfx_metal_fit",
      needsTorque: false,
      torqueNm: 0,
      tolerance: "+/- 0.015 mm",
      toleranceMm: 0.015,
      torqueSpec: "0.03 mm Flatness",
      torqueSpecNm: 0,
      axisLabel: "+X Bore Axis",
      explodeVec: [0, 0.332, 0]
    },
    {
      idx: 17,
      id: "part_17",
      name: "Cover Flange Bolt #1 (0-Deg Boss)",
      subassembly: "D",
      subassemblyName: "D: Cover & Fastening",
      material: "A4-80 stainless steel M6x25 socket head cap screw + captive washer",
      spec: "A4-80 M6x25 SHCS | Cross-Torque Spec: 12.0 Nm",
      role: "First triangular flange clamp bolt torqued to 12.0 Nm for zero-rock flatness",
      tool: "1/4-inch click torque wrench (5 mm hex bit)",
      unitCostUsd: 0.65,
      sfx: "sfx_torque_click",
      needsTorque: true,
      torqueNm: 12.0,
      tolerance: "+/- 0.015 mm",
      toleranceMm: 0.015,
      torqueSpec: "12.0 Nm (Cross)",
      torqueSpecNm: 12.0,
      axisLabel: "+X 0-Deg Boss",
      explodeVec: [0.048, 0.378, 0]
    },
    {
      idx: 18,
      id: "part_18",
      name: "Cover Flange Bolt #2 (120-Deg Boss)",
      subassembly: "D",
      subassemblyName: "D: Cover & Fastening",
      material: "A4-80 stainless steel M6x25 socket head cap screw + captive washer",
      spec: "A4-80 M6x25 SHCS | Cross-Torque Spec: 12.0 Nm",
      role: "Second triangular flange clamp bolt torqued to 12.0 Nm for even O-ring compression",
      tool: "1/4-inch click torque wrench (5 mm hex bit)",
      unitCostUsd: 0.65,
      sfx: "sfx_torque_click",
      needsTorque: true,
      torqueNm: 12.0,
      tolerance: "+/- 0.015 mm",
      toleranceMm: 0.015,
      torqueSpec: "12.0 Nm (Cross)",
      torqueSpecNm: 12.0,
      axisLabel: "+X 120-Deg Boss",
      explodeVec: [-0.024, 0.378, 0.042]
    },
    {
      idx: 19,
      id: "part_19",
      name: "Cover Flange Bolt #3 (240-Deg Boss)",
      subassembly: "D",
      subassemblyName: "D: Cover & Fastening",
      material: "A4-80 stainless steel M6x25 socket head cap screw + captive washer",
      spec: "A4-80 M6x25 SHCS | Cross-Torque Spec: 12.0 Nm",
      role: "Third triangular flange clamp bolt completing uniform 0.03 mm flange clamp load",
      tool: "1/4-inch click torque wrench (5 mm hex bit)",
      unitCostUsd: 0.65,
      sfx: "sfx_torque_click",
      needsTorque: true,
      torqueNm: 12.0,
      tolerance: "+/- 0.015 mm",
      toleranceMm: 0.015,
      torqueSpec: "12.0 Nm (Cross)",
      torqueSpecNm: 12.0,
      axisLabel: "+X 240-Deg Boss",
      explodeVec: [-0.024, 0.378, -0.042]
    },
    {
      idx: 20,
      id: "part_20",
      name: "Diagnostic Temp-Sensor Port Plug",
      subassembly: "D",
      subassemblyName: "D: Cover & Fastening",
      material: "C36000 brass M12x1.5 hex plug with bonded EPDM Dowty seal washer",
      spec: "C36000 Brass M12x1.5 + EPDM Dowty | 18.0 Nm seal plug",
      role: "Couples K-type thermocouple during Act 1 bench test, then torqued to 18 Nm before shipment",
      tool: "17 mm crowfoot torque wrench",
      unitCostUsd: 1.85,
      sfx: "sfx_brass_thread",
      needsTorque: false,
      torqueNm: 18.0,
      tolerance: "+/- 0.020 mm",
      toleranceMm: 0.02,
      torqueSpec: "18.0 Nm (Dowty)",
      torqueSpecNm: 18.0,
      axisLabel: "+Y Sensor Port",
      explodeVec: [0, 0.02, 0.072]
    }
  ];

  const FACTORY_STAGES = [
    {
      id: 1,
      stage: "Stage 1: Solo Inventor Garage (Gen 1)",
      facility: "Detached 2-Car Home Garage",
      sqft: "450 sq ft",
      headcount: "1 to 2 (Founder + Helper)",
      monthlyVolume: "10 to 40 units/mo",
      upgradeCost: 0,
      minUnitsShipped: 0,
      minCash: 0,
      maxStaff: 2,
      kitDiscount: 1.0,
      oeeBaseline: 0.62,
      keyEquipment: "Soft-jaw bench vise, manual arbor press, click torque wrench, digital calipers, DIY heated 50/50 coolant loop rig",
      bottleneck: "Founder manual labor and single-piece job-shop billet costs ($78/kit) cap output and block OEM production awards.",
      unlockGate: "Starting facility: hand-assemble ThermoLock-82, pass 82C bench test, and win the Meridian Auto 12-unit pilot PO."
    },
    {
      id: 2,
      stage: "Stage 2: Light Machine Shop (Gen 1 to Gen 2)",
      facility: "Leased Industrial Flex Bay",
      sqft: "2,500 sq ft",
      headcount: "3 to 8 staff",
      monthlyVolume: "300 to 1,200 units/mo",
      upgradeCost: 12000,
      minUnitsShipped: 12,
      minCash: 12000,
      maxStaff: 8,
      kitDiscount: 0.72,
      oeeBaseline: 0.70,
      keyEquipment: "3-axis VMC CNC mill with soft aluminum fixtures, semi-auto DC nutrunner bench, benchtop 2.0 bar differential leak tester",
      bottleneck: "3-axis billet CNC cycle time (8 min/unit) and working-capital gap between upfront vendor deposits and Net-30/60 invoices.",
      unlockGate: "Complete the 12-unit Meridian Auto pilot PO and secure $12,000 for lease deposit and CNC workholding fixtures."
    },
    {
      id: 3,
      stage: "Stage 3: ISO 9001 & IATF LoC Pilot Plant (Gen 2 to Gen 3)",
      facility: "Single-Bay Pilot Plant with Metrology Room",
      sqft: "12,000 sq ft",
      headcount: "15 to 35 staff",
      monthlyVolume: "2,500 to 8,000 units/mo",
      upgradeCost: 85000,
      minUnitsShipped: 120,
      minCash: 85000,
      maxStaff: 35,
      kitDiscount: 0.56,
      oeeBaseline: 0.76,
      keyEquipment: "Twin 4-axis horizontal machining centers, $45k bridge PPS mold tooling, CMM metrology room, 100% EOL hot-coolant rig",
      bottleneck: "30/40/30 OEM tooling payment holdbacks locked behind PPAP PSW sign-off plus Cpk drift below 1.33 during multi-operator ramp.",
      unlockGate: "Ship 120+ units, pass ISO 9001 + IATF Letter of Conformance audit, and pass 300-piece OTOP Run-at-Rate."
    },
    {
      id: 4,
      stage: "Stage 4: IATF 16949 Tier-1 Automated Factory (Gen 3 to Gen 4)",
      facility: "Tier-1 Automated Factory with Glass Mezzanine & R&D Bay",
      sqft: "55,000 sq ft",
      headcount: "75 to 150 staff (2 to 3 shifts)",
      monthlyVolume: "20,000 to 65,000 units/mo",
      upgradeCost: 420000,
      minUnitsShipped: 1200,
      minCash: 420000,
      maxStaff: 150,
      kitDiscount: 0.44,
      oeeBaseline: 0.84,
      keyEquipment: "SPI Class 101 H13 hardened PPS-GF40 injection molds, 250-ton electric presses, robotic ultrasonic weld cell (35 sec takt)",
      bottleneck: "Compounding 2% to 3% annual OEM productivity givebacks and JIT line-down chargebacks ($300 to $1,000/min).",
      unlockGate: "Earn full 3-year IATF 16949 certification, sustain 85%+ OEE and <50 PPM across two OEM platforms."
    },
    {
      id: 5,
      stage: "Stage 5: Multi-Plant Global Tier-1 OEM Supplier (Gen 5 EV Leader)",
      facility: "Flagship 80,000 sq ft Plant + 3 Regional Satellite Plants",
      sqft: "220,000 to 350,000 sq ft",
      headcount: "300 to 500+ staff",
      monthlyVolume: "150,000 to 400,000+ units/mo",
      upgradeCost: 1650000,
      minUnitsShipped: 10000,
      minCash: 1650000,
      maxStaff: 500,
      kitDiscount: 0.36,
      oeeBaseline: 0.89,
      keyEquipment: "Multi-cavity hot-runner H13 molds, twin-stepper Gen 5 EV 8-port manifold robotic lines (20 sec takt), thermal-shock chambers",
      bottleneck: "Multi-program $1.5M+ H13 mold CapEx amortization and avoiding corporate New Business Hold across launches.",
      unlockGate: "Win global EV 8-port heat-pump super-manifold programs across 3+ OEMs and capture >30% market share."
    }
  ];

  const HIRING_ROLES = [
    {
      id: "assembly_operator",
      title: "Assembly Operator (Garage Helper / Cell Tech)",
      department: "Production",
      salaryUsdYr: 44650,
      stageReq: 1,
      unlockStage: "Stage 1 Garage (Part-Time) / Stage 2 Shop",
      unitsPerDay: 4,
      cpkBonus: 0.04,
      oeeBonus: 0.02,
      kitCostDelta: 0,
      gameplayEffect: "Runs manual and semi-auto assembly benches (EPDM seals, wax capsule, torque gun) to add +4 finished valves/day automatically.",
      failureIfMissing: "Cell cannot meet pilot or OEM takt time, forcing the founder back onto every manual build and causing missed shipments."
    },
    {
      id: "cnc_machinist",
      title: "CNC Machinist",
      department: "Production",
      salaryUsdYr: 58750,
      stageReq: 1,
      unlockStage: "Stage 1 Pilot / Stage 2 Light Machine Shop",
      unitsPerDay: 3,
      cpkBonus: 0.08,
      oeeBonus: 0.03,
      kitCostDelta: -10,
      gameplayEffect: "Operates 3-axis and 4-axis CNC mills to cut housings in-house within +/- 0.02 mm bore tolerance, cutting kit cost by $10/unit.",
      failureIfMissing: "Company stays trapped buying $22.50 job-shop housings, capping monthly output and compressing pilot margins."
    },
    {
      id: "qc_inspector",
      title: "QC Inspector / Leak Tester",
      department: "Quality",
      salaryUsdYr: 48570,
      stageReq: 1,
      unlockStage: "Stage 1 Pilot / Stage 2 Light Machine Shop",
      unitsPerDay: 1,
      cpkBonus: 0.16,
      oeeBonus: 0.02,
      kitCostDelta: 0,
      gameplayEffect: "Performs incoming verification, SPC charting, and 100% 2.0 bar pressure-decay leak tests (<1 sccm pass limit), slashing scrap.",
      failureIfMissing: "Pinched O-rings and out-of-spec spools escape to OEM dyno fleets, spiking defects past 500 PPM and triggering CS1 sorting."
    },
    {
      id: "apqp_quality_eng",
      title: "APQP / PPAP Quality Engineer",
      department: "Quality",
      salaryUsdYr: 102440,
      stageReq: 3,
      unlockStage: "Stage 3: Pilot Plant",
      unitsPerDay: 0,
      cpkBonus: 0.14,
      oeeBonus: 0.02,
      kitCostDelta: 0,
      gameplayEffect: "Authors DFMEA/PFMEA/Control Plan, manages the 18-element PPAP Level 3 binder, and leads 8D root-cause closure.",
      failureIfMissing: "Cannot pass IATF LoC or sign the PSW; final 30% tooling PO milestone stays frozen and OEM contracts remain locked."
    },
    {
      id: "mfg_engineer",
      title: "Manufacturing Engineer",
      department: "Engineering",
      salaryUsdYr: 102440,
      stageReq: 3,
      unlockStage: "Stage 3: Pilot Plant",
      unitsPerDay: 5,
      cpkBonus: 0.10,
      oeeBonus: 0.06,
      kitCostDelta: -6,
      gameplayEffect: "Builds Poka-Yoke torque interlocks and fixture upgrades that lift OEE toward 85%+ and offset annual OEM price givebacks.",
      failureIfMissing: "Cycle times stagnate, scrap stays above 4%, and 2% to 3% annual OEM price givebacks turn awards negative by Year 3."
    },
    {
      id: "cmm_programmer",
      title: "CMM Metrology Programmer",
      department: "Quality",
      salaryUsdYr: 74000,
      stageReq: 3,
      unlockStage: "Stage 3: Pilot Plant",
      unitsPerDay: 0,
      cpkBonus: 0.12,
      oeeBonus: 0.01,
      kitCostDelta: 0,
      gameplayEffect: "Programs automated CMM routines and completes Gauge R&R (<10% GRR) required for PPAP Elements 8, 9, and 11 (Ppk >= 1.67).",
      failureIfMissing: "OEM SQE rejects dimensional capability proof, forcing $3,500/lot outside ISO 17025 lab testing and delaying SOP."
    },
    {
      id: "buyer_planner",
      title: "Buyer / Materials Planner",
      department: "Supply Chain",
      salaryUsdYr: 77710,
      stageReq: 3,
      unlockStage: "Stage 3: Pilot Plant",
      unitsPerDay: 0,
      cpkBonus: 0,
      oeeBonus: 0.02,
      kitCostDelta: -5,
      gameplayEffect: "Schedules material POs, manages safety stock buffers, and negotiates vendor terms from 50% upfront down to Net-30.",
      failureIfMissing: "Aluminum, wax capsule, or PPS-GF40 resin stockouts halt production mid-shift, forcing $15,000 air charters."
    },
    {
      id: "prod_supervisor",
      title: "First-Line Production Supervisor",
      department: "Operations",
      salaryUsdYr: 74450,
      stageReq: 3,
      unlockStage: "Stage 3: Pilot Plant",
      unitsPerDay: 6,
      cpkBonus: 0.08,
      oeeBonus: 0.05,
      kitCostDelta: 0,
      gameplayEffect: "Supervises 12 to 20 floor operators per shift, clears live Andon alerts, and enforces preventive maintenance discipline.",
      failureIfMissing: "Operator span beyond 1:20 drops Cpk below 1.33, doubles scrap past 3.5%, and forces floor micromanagement."
    },
    {
      id: "plc_tech",
      title: "PLC & Automation Technician",
      department: "Maintenance",
      salaryUsdYr: 73900,
      stageReq: 4,
      unlockStage: "Stage 4: Tier-1 Factory",
      unitsPerDay: 10,
      cpkBonus: 0.04,
      oeeBonus: 0.07,
      kitCostDelta: 0,
      gameplayEffect: "Maintains 250-ton electric presses, robotic ultrasonic welders, and automated EOL rigs, cutting MTTR by 65%.",
      failureIfMissing: "Automated presses and weld cells suffer chronic stoppages below 75% Availability, triggering JIT line-down fines."
    },
    {
      id: "ind_mechanic",
      title: "Industrial Machinery Mechanic",
      department: "Maintenance",
      salaryUsdYr: 64520,
      stageReq: 4,
      unlockStage: "Stage 4: Tier-1 Factory",
      unitsPerDay: 4,
      cpkBonus: 0.09,
      oeeBonus: 0.04,
      kitCostDelta: 0,
      gameplayEffect: "Runs scheduled preventive maintenance on H13 injection molds, hydraulic clamps, and CNC spindles to hold bore Cpk >= 1.67.",
      failureIfMissing: "Unchecked H13 cavity wear pushes Cpk into the 1.00 to 1.33 interim zone, imposing costly 100% manual sorting."
    },
    {
      id: "thermal_rd_eng",
      title: "Thermal / Mechatronics R&D Engineer",
      department: "Engineering",
      salaryUsdYr: 108000,
      stageReq: 4,
      unlockStage: "Stage 4: Tier-1 Factory",
      unitsPerDay: 0,
      cpkBonus: 0.05,
      oeeBonus: 0.02,
      kitCostDelta: -3,
      gameplayEffect: "Unlocks Gen 3 PPS-GF40 rotary drum seals, Gen 4 6-way hybrid modules, and Gen 5 8-port EV heat-pump super-manifold prototypes.",
      failureIfMissing: "Product line stalls at Gen 2 heated-wax valves, locking the company out of high-margin hybrid and EV OEM RFQs."
    },
    {
      id: "program_manager",
      title: "Automotive Program Manager",
      department: "Program Management",
      salaryUsdYr: 125000,
      stageReq: 4,
      unlockStage: "Stage 4: Tier-1 Factory",
      unitsPerDay: 0,
      cpkBonus: 0.03,
      oeeBonus: 0.03,
      kitCostDelta: 0,
      gameplayEffect: "Tracks multi-OEM launch timelines, Engineering Change Orders, Run-at-Rate schedules, and 30/40/30 tooling milestone invoicing.",
      failureIfMissing: "Concurrent OEM launches slip SOP dates, triggering launch-delay liquidated damages and freezing tooling cash."
    },
    {
      id: "plant_manager",
      title: "Plant Manager",
      department: "Operations",
      salaryUsdYr: 126060,
      stageReq: 4,
      unlockStage: "Stage 4: Tier-1 Factory",
      unitsPerDay: 18,
      cpkBonus: 0.06,
      oeeBonus: 0.06,
      kitCostDelta: 0,
      gameplayEffect: "Automates 3-shift OEE balancing, overtime caps, and inventory buffers from the mezzanine office.",
      failureIfMissing: "3-shift plant suffers chronic handoff losses, overtime blowouts, and management fatigue past 75 staff."
    },
    {
      id: "vp_sales",
      title: "VP of OEM Sales & Business Development",
      department: "Commercial",
      salaryUsdYr: 210000,
      stageReq: 5,
      unlockStage: "Stage 5: Multi-Plant Supplier",
      unitsPerDay: 0,
      cpkBonus: 0,
      oeeBonus: 0.01,
      kitCostDelta: 0,
      gameplayEffect: "Opens global OEM executive RFQ portals, cuts annual price givebacks (2% vs 4%), and secures multi-platform global awards.",
      failureIfMissing: "Company stays stuck bidding regional RFQs and loses flagship global EV manifold awards to entrenched Tier-1 giants."
    },
    {
      id: "cfo",
      title: "Chief Financial Officer (CFO)",
      department: "Finance",
      salaryUsdYr: 285000,
      stageReq: 5,
      unlockStage: "Stage 5: Multi-Plant Supplier",
      unitsPerDay: 0,
      cpkBonus: 0,
      oeeBonus: 0,
      kitCostDelta: -4,
      gameplayEffect: "Unlocks syndicated asset-based credit (SOFR + 250 bps), hedges PPS resin and copper costs, and aligns AR against AP.",
      failureIfMissing: "Simultaneous $1.5M+ H13 mold CapEx and Net-60/90 receivables collide, causing growth-induced insolvency."
    },
    {
      id: "corp_quality_dir",
      title: "Corporate Quality Director",
      department: "Quality",
      salaryUsdYr: 165000,
      stageReq: 5,
      unlockStage: "Stage 5: Multi-Plant Supplier",
      unitsPerDay: 0,
      cpkBonus: 0.15,
      oeeBonus: 0.03,
      kitCostDelta: 0,
      gameplayEffect: "Governs multi-site IATF 16949 surveillance audits, negotiates rapid CS2 exits, and standardizes Poka-Yoke globally.",
      failureIfMissing: "One satellite plant defect escape triggers corporate-wide OEM New Business Hold, freezing all future RFQs."
    }
  ];

  const PRODUCT_GENERATIONS = [
    {
      gen: 1,
      code: "ThermoLock-82 (Gen 1)",
      name: "Passive Wax-Actuated 3-Way Split-Cooling Valve",
      stageReq: 1,
      rdCost: 0,
      bomCost: 78,
      oemAsp: 145,
      efficiencyMetric: "1.5% to 3.5% FTP fuel cut | +13.4% cold-start efficiency | 0.0 sccm leak",
      summary: "CNC 6061-T6 billet housing, zero ECU, 82C to 92C copper-paraffin wax stroke (8.0 mm), peroxide-cured EPDM seals."
    },
    {
      gen: 2,
      code: "ThermoLock-82E (Gen 2)",
      name: "Map-Controlled Heated-Wax 3-Way Coolant Valve",
      stageReq: 2,
      rdCost: 8500,
      bomCost: 42,
      oemAsp: 118,
      efficiencyMetric: "2.5% to 4.5% cycle fuel cut | 105C eco cruise to 85C full-load shift",
      summary: "Cast aluminum housing with integrated 12V PTC ceramic heater inside the wax capsule for ECU-mapped temperature shifts."
    },
    {
      gen: 3,
      code: "ThermoRotar-4 (Gen 3)",
      name: "Stepper-Driven 4-Way PPS-GF40 Rotary-Drum Module",
      stageReq: 3,
      rdCost: 38000,
      bomCost: 34,
      oemAsp: 132,
      efficiencyMetric: "30% faster coolant warm-up | 50% faster oil warm-up | 3.5% to 5.0% fuel cut",
      summary: "H13 injection-molded PPS-GF40 body with low-friction PTFE/EPDM rotary drum seals qualifying for EPA 40 CFR 86.1869-12 credits."
    },
    {
      gen: 4,
      code: "ThermoHybrid-6 (Gen 4)",
      name: "6-Way Hybrid Powertrain & Battery Thermal Valve",
      stageReq: 4,
      rdCost: 115000,
      bomCost: 48,
      oemAsp: 168,
      efficiencyMetric: "Up to 8.5% cold-weather HEV/PHEV fuel reduction",
      summary: "Integrates ICE split-cooling, transmission oil warmer, and hybrid battery + inverter loops in one compact rotary cartridge."
    },
    {
      gen: 5,
      code: "OctoLock-8 EV (Gen 5)",
      name: "8-Port EV Heat-Pump Super-Manifold",
      stageReq: 5,
      rdCost: 320000,
      bomCost: 64,
      oemAsp: 225,
      efficiencyMetric: "COP 3 to 4 waste-heat scavenging | +8% to 10% winter EV range at 0C",
      summary: "Twin-stepper PPS-GF40 8-port manifold scavenging motor, inverter, and battery waste heat for flagship global EV platforms."
    }
  ];

  const OEM_CONTRACTS = [
    {
      id: "meridian_pilot_12",
      customer: "Meridian Auto (Detroit)",
      contact: "Arthur Vance, Director of Powertrain Procurement",
      title: "Meridian Auto Cold-Box Pilot PO",
      qty: 12,
      unitPrice: 145,
      netDays: 30,
      deadlineDays: 5,
      stageReq: 1,
      minGen: 1,
      reputationReward: 18,
      description: "First paid OEM pilot validation batch following overnight Detroit bench verification."
    },
    {
      id: "midwest_fleet_25",
      customer: "Great Lakes Commercial Fleet Supply",
      contact: "Dana Kowalski, VP Maintenance",
      title: "Regional Cold-Weather Fleet Retrofit",
      qty: 25,
      unitPrice: 122,
      netDays: 15,
      deadlineDays: 8,
      stageReq: 1,
      minGen: 1,
      reputationReward: 20,
      description: "Faster Net-15 commercial fleet distributor order ideal for building working capital."
    },
    {
      id: "meridian_fleet_40",
      customer: "Meridian Auto (Detroit)",
      contact: "Arthur Vance, Director of Powertrain Procurement",
      title: "Meridian Auto 40-Unit Proving Ground Pilot",
      qty: 40,
      unitPrice: 128,
      netDays: 30,
      deadlineDays: 12,
      stageReq: 1,
      minGen: 1,
      reputationReward: 32,
      description: "Follow-on proving-ground durability run across 40 cold-climate test mules."
    },
    {
      id: "apex_tier2_90",
      customer: "Apex Thermal Systems (Tier-1 Partner)",
      contact: "Marcus Thorne, Commodity Manager",
      title: "Tier-2 Cold-Climate Spec Bridge Supply",
      qty: 90,
      unitPrice: 108,
      netDays: 45,
      deadlineDays: 18,
      stageReq: 2,
      minGen: 1,
      reputationReward: 45,
      description: "High-volume machine shop award bridging into ISO 9001 and PPAP Level 3 qualification."
    },
    {
      id: "meridian_gen2_250",
      customer: "Meridian Auto (Detroit)",
      contact: "Arthur Vance, Director of Powertrain Procurement",
      title: "Meridian Gen 2 Heated-Wax Launch Award",
      qty: 250,
      unitPrice: 118,
      netDays: 60,
      deadlineDays: 28,
      stageReq: 2,
      minGen: 2,
      reputationReward: 75,
      description: "Pre-production OEM launch program requiring Stage 2 CNC capacity and Gen 2 heated-wax specs."
    }
  ];

  const LOAN_OFFERS = [
    {
      id: "po_bridge",
      name: "PO Working Capital Bridge",
      principal: 3500,
      feePct: 2.0,
      aprPct: 24.0,
      dailyPayment: 95,
      stageReq: 1,
      description: "Fast working-capital advance backed by active OEM purchase orders to fund bulk 20-part kits."
    },
    {
      id: "sba_micro",
      name: "SBA Microloan (Garage Expansion)",
      principal: 15000,
      feePct: 1.5,
      aprPct: 9.5,
      dailyPayment: 165,
      stageReq: 1,
      description: "Low-rate SBA small-manufacturer microloan ideal for leasing the 2,500 sq ft Stage 2 Light Machine Shop."
    },
    {
      id: "cnc_equipment",
      name: "VMC CNC Equipment Loan",
      principal: 65000,
      feePct: 1.0,
      aprPct: 10.5,
      dailyPayment: 540,
      stageReq: 2,
      description: "Asset-backed machine tool financing with zero equity warrants for 3-axis and 4-axis machining centers."
    }
  ];

  const MARKETING_CAMPAIGNS = [
    {
      id: "thermal_whitepaper",
      name: "SAE Cold-Start Thermal Sweep Paper",
      cost: 600,
      repGain: 15,
      priceBonusPct: 0.04,
      description: "Publish verified dyno curves showing -38% warm-up friction and 0.0 sccm cold bypass leakage."
    },
    {
      id: "detroit_expo_booth",
      name: "Detroit Powertrain Expo Cutaway Display",
      cost: 2400,
      repGain: 30,
      priceBonusPct: 0.07,
      description: "Showcase a live glass-rotameter ThermoLock-82 bench cutaway to Tier-1 and OEM buyers."
    },
    {
      id: "oem_tech_day",
      name: "On-Site OEM Tech Day Live Dyno Rig",
      cost: 6500,
      repGain: 55,
      priceBonusPct: 0.10,
      description: "Wheel your mobile heated-glycol test bench straight into OEM powertrain engineering headquarters."
    }
  ];

  const PHONE_DIALOGUE = [
    {
      id: "v_call_meridian_1",
      speaker: "Arthur Vance (Meridian Auto, Detroit)",
      text: "Hello? Is this the engineer who overnighted the ThermoLock-82 valve to Meridian Auto in Detroit? This is Arthur Vance, Director of Powertrain Procurement."
    },
    {
      id: "v_call_meridian_2",
      speaker: "Arthur Vance (Meridian Auto, Detroit)",
      text: "Our cold-chamber test engineers ran your sample twice because they didn't believe the first printout. Zero bypass leak below eighty-two degrees, and thirty-six percent faster warm-up. No wiring harness, no ECU reflash."
    },
    {
      id: "v_call_meridian_3",
      speaker: "Arthur Vance (Meridian Auto, Detroit)",
      text: "I want twelve hand-built pilot units on my test fleet in five days. One hundred forty-five dollars a unit, Net-30 terms, one thousand seven hundred forty dollars total. Pass our pilot run, and we talk about a three-hundred-unit monthly contract. Can you build them?"
    }
  ];

  function createInitialState() {
    return {
      version: SAVE_VERSION,
      phase: "title", // title | explore_garage | assemble | dyno_ready | dyno_running | eureka | pack_ready | packed | sleep_ready | morning_ringing | phone_call | manufacturing
      timeOfDay: "night", // night | morning | day
      day: 1,
      workHoursLeft: FOUNDER_DAILY_HOURS,
      // Assembly progress for Act 1 hero prototype (and hands-on precision mode)
      installedParts: [], // array of part idx (1..20)
      torqueResults: {}, // { 17: 12.0, 18: 12.0, 19: 12.0 }
      explodedView: false,
      // Dyno test telemetry
      dyno: {
        mounted: false,
        running: false,
        completed: false,
        tempC: 22.0,
        strokeMm: 0.0,
        pressureBar: 1.5,
        efficiencyGainPct: 0.0,
        frictionReductionPct: 0.0,
        leakSccm: 0.0,
        progress: 0
      },
      // Shipping & Phone
      packedPrototype: false,
      shippedPrototype: false,
      phoneStep: 0,
      // Manufacturing & Business Economy
      cash: 2400,
      rawKits: 0,
      finishedUnits: 0,
      totalBuilt: 0,
      totalShipped: 0,
      totalScrap: 0,
      reputation: 10,
      cpk: 1.48,
      stage: 1,
      activeGen: 1,
      unlockedGens: [1],
      // Contracts, AR, Loans, Staff, Marketing
      activeContract: null, // { id, customer, title, qty, shipped, unitPrice, netDays, dueDay, acceptedDay }
      completedContracts: [],
      receivables: [], // [{ id, customer, amount, issuedDay, dueDay, factored }]
      loans: [], // [{ id, name, balance, dailyPayment, aprPct }]
      hiredStaff: {}, // { roleId: count }
      campaignsDone: [],
      // Event log
      log: [
        "Night in the garage. Twenty machined parts wait on the magnetic tray."
      ]
    };
  }

  function cloneState(s) {
    return JSON.parse(JSON.stringify(s));
  }

  function addLog(s, msg) {
    s.log.unshift("Day " + s.day + ": " + msg);
    if (s.log.length > 40) s.log.length = 40;
  }

  function startAct1(state) {
    const s = cloneState(state);
    if (s.phase === "title") {
      s.phase = "explore_garage";
      addLog(s, "Step to the oak workbench to hand-assemble the 20-part ThermoLock-82.");
    }
    return s;
  }

  function getNextPart(state) {
    const nextIdx = state.installedParts.length + 1;
    if (nextIdx > BOM_PARTS.length) return null;
    return BOM_PARTS[nextIdx - 1];
  }

  function canInstallPart(state, idx) {
    return idx === state.installedParts.length + 1 && idx >= 1 && idx <= BOM_PARTS.length;
  }

  function installPart(state, idx, torqueReading) {
    const s = cloneState(state);
    if (!canInstallPart(s, idx)) {
      return { state: s, ok: false, reason: "Parts must be installed in mechanical sequence." };
    }
    const part = BOM_PARTS[idx - 1];
    if (part.needsTorque) {
      const nm = typeof torqueReading === "number" ? torqueReading : part.torqueNm;
      if (nm < 10.8 || nm > 13.2) {
        return { state: s, ok: false, reason: "Torque outside 12.0 Nm +/- 1.2 Nm window." };
      }
      s.torqueResults[idx] = Number(nm.toFixed(1));
    }
    s.installedParts.push(idx);
    if (s.phase === "explore_garage") s.phase = "assemble";
    if (s.installedParts.length === BOM_PARTS.length) {
      if (s.phase === "assemble") {
        s.phase = "dyno_ready";
        addLog(s, "All 20 ThermoLock-82 components assembled! Mount on the benchtop thermal dyno rig.");
      }
    }
    return { state: s, ok: true, part: part, completed: s.installedParts.length === BOM_PARTS.length };
  }

  function mountOnDyno(state) {
    const s = cloneState(state);
    if (s.installedParts.length < BOM_PARTS.length) {
      return { state: s, ok: false, reason: "Complete all 20 parts before dyno testing." };
    }
    s.dyno.mounted = true;
    s.dyno.tempC = 22.0;
    s.dyno.strokeMm = 0.0;
    s.dyno.progress = 0;
    s.phase = "dyno_ready";
    return { state: s, ok: true };
  }

  function computeDynoTelemetry(progress) {
    const p = Math.max(0, Math.min(1, progress));
    // Temp climbs 22C -> 65C -> 82C -> 88C
    const tempC = 22.0 + p * 66.0;
    // Wax capsule stays sealed below 80C, then smoothly strokes 0 -> 8.0 mm from 80C to 88C
    let strokeMm = 0.0;
    if (tempC >= 80.0) {
      const tNorm = Math.min(1, (tempC - 80.0) / 8.0);
      strokeMm = 8.0 * (tNorm * tNorm * (3 - 2 * tNorm));
    }
    const pressureBar = 1.50 + 0.32 * Math.sin(p * Math.PI * 0.85);
    const effProgress = Math.max(0, Math.min(1, (tempC - 55.0) / 30.0));
    const frictionReductionPct = Number((38.0 * effProgress).toFixed(1));
    const efficiencyGainPct = Number((13.4 * effProgress).toFixed(1));
    return {
      tempC: Number(tempC.toFixed(1)),
      strokeMm: Number(strokeMm.toFixed(2)),
      pressureBar: Number(pressureBar.toFixed(2)),
      frictionReductionPct: frictionReductionPct,
      efficiencyGainPct: efficiencyGainPct,
      leakSccm: 0.0
    };
  }

  function startDynoCycle(state) {
    const s = cloneState(state);
    if (s.installedParts.length < BOM_PARTS.length) {
      return { state: s, ok: false, reason: "Assemble all 20 parts first." };
    }
    s.dyno.mounted = true;
    s.dyno.running = true;
    s.dyno.progress = 0;
    s.phase = "dyno_running";
    addLog(s, "85C coolant thermal cycle running on benchtop dyno rig.");
    return { state: s, ok: true };
  }

  function stepDynoCycle(state, deltaProgress) {
    const s = cloneState(state);
    if (!s.dyno.running) return { state: s, completed: s.dyno.completed };
    s.dyno.progress = Math.min(1, s.dyno.progress + deltaProgress);
    const t = computeDynoTelemetry(s.dyno.progress);
    s.dyno.tempC = t.tempC;
    s.dyno.strokeMm = t.strokeMm;
    s.dyno.pressureBar = t.pressureBar;
    s.dyno.frictionReductionPct = t.frictionReductionPct;
    s.dyno.efficiencyGainPct = t.efficiencyGainPct;
    s.dyno.leakSccm = t.leakSccm;
    if (s.dyno.progress >= 1) {
      s.dyno.running = false;
      s.dyno.completed = true;
      s.phase = "eureka";
      addLog(s, "EUREKA! -38% warm-up friction, +13.4% cold-start efficiency, 0.0 sccm bypass leak!");
      return { state: s, completed: true };
    }
    return { state: s, completed: false };
  }

  function completeDynoNow(state) {
    const started = startDynoCycle(state);
    if (!started.ok) return started;
    return stepDynoCycle(started.state, 1.0);
  }

  function packAndShipPrototype(state) {
    const s = cloneState(state);
    if (!s.dyno.completed) {
      return { state: s, ok: false, reason: "Pass the thermal dyno test before shipping." };
    }
    s.packedPrototype = true;
    s.shippedPrototype = true;
    s.phase = "sleep_ready";
    addLog(s, "Packed ThermoLock-82 in charcoal foam and dispatched overnight to Meridian Auto Powertrain Lab (Detroit).");
    return { state: s, ok: true };
  }

  function sleepAndWake(state) {
    const s = cloneState(state);
    if (s.phase === "sleep_ready" || s.phase === "packed") {
      s.day += 1;
      s.timeOfDay = "morning";
      s.workHoursLeft = FOUNDER_DAILY_HOURS;
      s.phase = "morning_ringing";
      addLog(s, "Morning sunlight fills the garage. The wall phone is ringing!");
      return { state: s, ok: true, event: "morning_ringing" };
    }
    if (s.phase === "manufacturing") {
      return advanceManufacturingDay(s);
    }
    return { state: s, ok: false, reason: "Ship the prototype before going inside to sleep." };
  }

  function answerPhone(state) {
    const s = cloneState(state);
    if (s.phase !== "morning_ringing") {
      return { state: s, ok: false, reason: "The wall phone is not ringing." };
    }
    s.phase = "phone_call";
    s.phoneStep = 0;
    return { state: s, ok: true, line: PHONE_DIALOGUE[0] };
  }

  function advancePhoneCall(state) {
    const s = cloneState(state);
    if (s.phase !== "phone_call") return { state: s, ok: false };
    if (s.phoneStep < PHONE_DIALOGUE.length - 1) {
      s.phoneStep += 1;
      return { state: s, ok: true, line: PHONE_DIALOGUE[s.phoneStep], readyToAccept: s.phoneStep === PHONE_DIALOGUE.length - 1 };
    }
    return { state: s, ok: true, line: PHONE_DIALOGUE[s.phoneStep], readyToAccept: true };
  }

  function acceptPilotPO(state) {
    const s = cloneState(state);
    if (s.phase !== "phone_call" && s.phase !== "morning_ringing") {
      return { state: s, ok: false, reason: "Answer Meridian Auto on the wall phone first." };
    }
    const po = OEM_CONTRACTS[0];
    s.activeContract = {
      id: po.id,
      customer: po.customer,
      title: po.title,
      qty: po.qty,
      shipped: 0,
      unitPrice: po.unitPrice,
      netDays: po.netDays,
      acceptedDay: s.day,
      dueDay: s.day + po.deadlineDays,
      reputationReward: po.reputationReward
    };
    s.phase = "manufacturing";
    s.timeOfDay = "morning";
    addLog(s, "Accepted Meridian Auto Pilot PO: 12 units @ $145/unit ($1,740 total, Net-30, due Day " + s.activeContract.dueDay + ").");
    return { state: s, ok: true, contract: s.activeContract };
  }

  // ---- Factory & Manufacturing Economics ----

  function getKitUnitCost(state, qty) {
    const stageObj = FACTORY_STAGES[Math.max(0, state.stage - 1)];
    const genObj = PRODUCT_GENERATIONS.find(function (g) { return g.gen === state.activeGen; }) || PRODUCT_GENERATIONS[0];
    let base = state.stage === 1 && state.activeGen === 1
      ? (qty >= 25 ? 54 : 78)
      : Math.round(genObj.bomCost * (qty >= 25 ? 0.82 : 1.0) * stageObj.kitDiscount);
    // Subtract role cost savings (CNC Machinist, Mfg Eng, Buyer, CFO)
    let savings = 0;
    for (let i = 0; i < HIRING_ROLES.length; i++) {
      const r = HIRING_ROLES[i];
      const count = state.hiredStaff[r.id] || 0;
      if (count > 0 && r.kitCostDelta < 0) {
        savings += Math.abs(r.kitCostDelta);
      }
    }
    return Math.max(18, Math.round(base - savings));
  }

  function orderKits(state, qty) {
    const s = cloneState(state);
    const count = Math.floor(qty);
    if (count <= 0) return { state: s, ok: false, reason: "Quantity must be positive." };
    const unitCost = getKitUnitCost(s, count);
    const totalCost = unitCost * count;
    if (s.cash < totalCost) {
      return { state: s, ok: false, reason: "Insufficient bank cash ($" + totalCost + " required, $" + Math.round(s.cash) + " on hand)." };
    }
    s.cash = Number((s.cash - totalCost).toFixed(2));
    s.rawKits += count;
    addLog(s, "Ordered " + count + " raw 20-part kits @ $" + unitCost + "/kit ($" + totalCost + ").");
    return { state: s, ok: true, unitCost: unitCost, totalCost: totalCost };
  }

  function getQualityMetrics(state) {
    const stageObj = FACTORY_STAGES[Math.max(0, state.stage - 1)];
    let cpk = 1.42;
    let oee = stageObj.oeeBaseline;
    for (let i = 0; i < HIRING_ROLES.length; i++) {
      const r = HIRING_ROLES[i];
      const count = state.hiredStaff[r.id] || 0;
      if (count > 0) {
        cpk += r.cpkBonus * Math.min(2, count);
        oee += r.oeeBonus * Math.min(2, count);
      }
    }
    cpk = Math.min(1.95, Number(cpk.toFixed(2)));
    oee = Math.min(0.92, Number(oee.toFixed(2)));
    const scrapRate = cpk >= 1.67 ? 0.0 : cpk >= 1.50 ? 0.02 : 0.06;
    const ppm = cpk >= 1.67 ? 32 : cpk >= 1.50 ? 110 : 380;
    return { cpk: cpk, oee: oee, scrapRate: scrapRate, ppm: ppm };
  }

  function buildHandsOnPrecisionUnit(state) {
    const s = cloneState(state);
    if (s.rawKits < 1) return { state: s, ok: false, reason: "Order raw 20-part kits first." };
    if (s.workHoursLeft < 2) return { state: s, ok: false, reason: "Not enough hours left today. Sleep to start a fresh shift." };
    s.rawKits -= 1;
    s.workHoursLeft -= 2;
    s.finishedUnits += 1;
    s.totalBuilt += 1;
    s.cpk = Math.max(s.cpk, 1.67);
    addLog(s, "Completed Hands-On Precision ThermoLock build (CpK 1.67, 0% scrap).");
    return { state: s, ok: true, built: 1, scrap: 0, cpk: 1.67 };
  }

  function buildBenchBatch(state, requestedQty) {
    const s = cloneState(state);
    const maxByHours = Math.floor(s.workHoursLeft / 1.5);
    const qty = Math.min(Math.floor(requestedQty), s.rawKits, maxByHours);
    if (s.rawKits < 1) return { state: s, ok: false, reason: "No raw kits in inventory. Order kits first." };
    if (qty < 1) return { state: s, ok: false, reason: "Need at least 1.5 work hours left today." };
    const q = getQualityMetrics(s);
    const scrap = Math.floor(qty * q.scrapRate + (qty >= 5 && q.scrapRate > 0 ? 0.4 : 0));
    const good = Math.max(1, qty - scrap);
    s.rawKits -= qty;
    s.workHoursLeft = Number((s.workHoursLeft - qty * 1.5).toFixed(1));
    s.finishedUnits += good;
    s.totalBuilt += good;
    s.totalScrap += scrap;
    s.cpk = q.cpk;
    addLog(s, "Bench batch build: " + good + " passed QC (" + scrap + " scrap, CpK " + q.cpk + ").");
    return { state: s, ok: true, built: good, scrap: scrap, cpk: q.cpk };
  }

  function getMarketingPriceMultiplier(state) {
    let mult = 1.0;
    for (let i = 0; i < MARKETING_CAMPAIGNS.length; i++) {
      const c = MARKETING_CAMPAIGNS[i];
      if (state.campaignsDone.indexOf(c.id) !== -1) mult += c.priceBonusPct;
    }
    return Number(mult.toFixed(3));
  }

  function acceptContract(state, contractId) {
    const s = cloneState(state);
    if (s.activeContract) {
      return { state: s, ok: false, reason: "Complete your active contract before accepting another." };
    }
    const spec = OEM_CONTRACTS.find(function (c) { return c.id === contractId; });
    if (!spec) return { state: s, ok: false, reason: "Unknown contract." };
    if (s.stage < spec.stageReq) {
      return { state: s, ok: false, reason: "Requires Stage " + spec.stageReq + " facility." };
    }
    if (s.activeGen < spec.minGen) {
      return { state: s, ok: false, reason: "Requires Gen " + spec.minGen + " ThermoLock R&D." };
    }
    const adjPrice = Math.round(spec.unitPrice * getMarketingPriceMultiplier(s));
    s.activeContract = {
      id: spec.id,
      customer: spec.customer,
      title: spec.title,
      qty: spec.qty,
      shipped: 0,
      unitPrice: adjPrice,
      netDays: spec.netDays,
      acceptedDay: s.day,
      dueDay: s.day + spec.deadlineDays,
      reputationReward: spec.reputationReward
    };
    addLog(s, "Signed contract: " + spec.title + " (" + spec.qty + " units @ $" + adjPrice + "/unit, Net-" + spec.netDays + ").");
    return { state: s, ok: true, contract: s.activeContract };
  }

  function shipFinishedBatch(state, requestedQty) {
    const s = cloneState(state);
    if (!s.activeContract) return { state: s, ok: false, reason: "No active OEM purchase order." };
    if (s.finishedUnits < 1) return { state: s, ok: false, reason: "No finished units ready to ship." };
    const remaining = s.activeContract.qty - s.activeContract.shipped;
    const shipQty = Math.min(requestedQty || s.finishedUnits, s.finishedUnits, remaining);
    if (shipQty < 1) return { state: s, ok: false, reason: "Order is already fulfilled." };

    const invoiceAmount = Number((shipQty * s.activeContract.unitPrice).toFixed(2));
    s.finishedUnits -= shipQty;
    s.totalShipped += shipQty;
    s.activeContract.shipped += shipQty;
    const invId = "INV-" + s.day + "-" + (s.receivables.length + 1);
    s.receivables.push({
      id: invId,
      customer: s.activeContract.customer,
      amount: invoiceAmount,
      issuedDay: s.day,
      dueDay: s.day + s.activeContract.netDays,
      factored: false
    });
    addLog(s, "Shipped " + shipQty + " units to " + s.activeContract.customer + ". Issued " + invId + " for $" + invoiceAmount + " (Net-" + s.activeContract.netDays + ").");

    let contractCompleted = false;
    if (s.activeContract.shipped >= s.activeContract.qty) {
      contractCompleted = true;
      s.reputation += s.activeContract.reputationReward;
      if (s.completedContracts.indexOf(s.activeContract.id) === -1) {
        s.completedContracts.push(s.activeContract.id);
      }
      addLog(s, "COMPLETED " + s.activeContract.title + "! Reputation +" + s.activeContract.reputationReward + ".");
      s.activeContract = null;
    }
    return { state: s, ok: true, shipped: shipQty, invoiceAmount: invoiceAmount, contractCompleted: contractCompleted };
  }

  function factorReceivable(state, invoiceId) {
    const s = cloneState(state);
    const idx = s.receivables.findIndex(function (r) { return r.id === invoiceId; });
    if (idx === -1) return { state: s, ok: false, reason: "Invoice not found." };
    const inv = s.receivables[idx];
    const payout = Number((inv.amount * 0.95).toFixed(2));
    s.cash = Number((s.cash + payout).toFixed(2));
    s.receivables.splice(idx, 1);
    addLog(s, "Factored " + inv.id + " for $" + payout + " instant cash (5% factoring fee).");
    return { state: s, ok: true, payout: payout };
  }

  function takeLoan(state, loanId) {
    const s = cloneState(state);
    const offer = LOAN_OFFERS.find(function (l) { return l.id === loanId; });
    if (!offer) return { state: s, ok: false, reason: "Unknown loan offer." };
    if (s.stage < offer.stageReq) {
      return { state: s, ok: false, reason: "Requires Stage " + offer.stageReq + " facility." };
    }
    if (s.loans.some(function (l) { return l.id === loanId; })) {
      return { state: s, ok: false, reason: "That credit facility is already active." };
    }
    const fee = Math.round(offer.principal * (offer.feePct / 100));
    const netProceeds = offer.principal - fee;
    s.cash = Number((s.cash + netProceeds).toFixed(2));
    s.loans.push({
      id: offer.id,
      name: offer.name,
      balance: offer.principal,
      dailyPayment: offer.dailyPayment,
      aprPct: offer.aprPct
    });
    addLog(s, "Closed " + offer.name + ": +$" + netProceeds + " cash (balance $" + offer.principal + ").");
    return { state: s, ok: true, netProceeds: netProceeds };
  }

  function getTotalStaffCount(state) {
    let total = 0;
    const keys = Object.keys(state.hiredStaff);
    for (let i = 0; i < keys.length; i++) total += state.hiredStaff[keys[i]] || 0;
    return total;
  }

  function getDailyPayroll(state) {
    let annual = 0;
    for (let i = 0; i < HIRING_ROLES.length; i++) {
      const r = HIRING_ROLES[i];
      const count = state.hiredStaff[r.id] || 0;
      if (count > 0) {
        // In Stage 1 Garage, entry-level roles start part-time (45% FTE) so solo garage economics work
        const fte = state.stage === 1 ? 0.45 : 1.0;
        annual += r.salaryUsdYr * LABOR_BURDEN * count * fte;
      }
    }
    return Number((annual / 260).toFixed(2));
  }

  function getDailyAutoCapacity(state) {
    let cap = 0;
    for (let i = 0; i < HIRING_ROLES.length; i++) {
      const r = HIRING_ROLES[i];
      const count = state.hiredStaff[r.id] || 0;
      if (count > 0 && r.unitsPerDay > 0) {
        cap += r.unitsPerDay * count;
      }
    }
    return cap;
  }

  function hireRole(state, roleId) {
    const s = cloneState(state);
    const role = HIRING_ROLES.find(function (r) { return r.id === roleId; });
    if (!role) return { state: s, ok: false, reason: "Unknown role." };
    if (s.stage < role.stageReq) {
      return { state: s, ok: false, reason: "Unlocks at Stage " + role.stageReq + "." };
    }
    const stageObj = FACTORY_STAGES[Math.max(0, s.stage - 1)];
    if (getTotalStaffCount(s) >= stageObj.maxStaff) {
      return { state: s, ok: false, reason: "Facility headcount cap (" + stageObj.maxStaff + ") reached. Expand to next stage." };
    }
    const onboardingCost = Math.round((role.salaryUsdYr / 260) * 3);
    if (s.cash < onboardingCost) {
      return { state: s, ok: false, reason: "Need $" + onboardingCost + " for onboarding & tooling." };
    }
    s.cash = Number((s.cash - onboardingCost).toFixed(2));
    s.hiredStaff[roleId] = (s.hiredStaff[roleId] || 0) + 1;
    s.cpk = getQualityMetrics(s).cpk;
    addLog(s, "Hired " + role.title + " (onboarding $" + onboardingCost + ").");
    return { state: s, ok: true, onboardingCost: onboardingCost };
  }

  function runMarketing(state, campaignId) {
    const s = cloneState(state);
    const c = MARKETING_CAMPAIGNS.find(function (m) { return m.id === campaignId; });
    if (!c) return { state: s, ok: false, reason: "Unknown marketing campaign." };
    if (s.campaignsDone.indexOf(campaignId) !== -1) {
      return { state: s, ok: false, reason: "Campaign already completed." };
    }
    if (s.cash < c.cost) {
      return { state: s, ok: false, reason: "Insufficient cash ($" + c.cost + " needed)." };
    }
    s.cash = Number((s.cash - c.cost).toFixed(2));
    s.campaignsDone.push(campaignId);
    s.reputation += c.repGain;
    addLog(s, "Launched " + c.name + " (Reputation +" + c.repGain + ", OEM ASP +" + Math.round(c.priceBonusPct * 100) + "%).");
    return { state: s, ok: true };
  }

  function unlockGeneration(state, genNum) {
    const s = cloneState(state);
    const g = PRODUCT_GENERATIONS.find(function (p) { return p.gen === genNum; });
    if (!g) return { state: s, ok: false, reason: "Unknown product generation." };
    if (s.unlockedGens.indexOf(genNum) !== -1) {
      s.activeGen = genNum;
      return { state: s, ok: true };
    }
    if (s.stage < g.stageReq) {
      return { state: s, ok: false, reason: "Requires Stage " + g.stageReq + " facility." };
    }
    if (s.cash < g.rdCost) {
      return { state: s, ok: false, reason: "Need $" + g.rdCost + " R&D budget." };
    }
    s.cash = Number((s.cash - g.rdCost).toFixed(2));
    s.unlockedGens.push(genNum);
    s.activeGen = genNum;
    s.reputation += 25;
    addLog(s, "Unlocked " + g.code + ": " + g.name + "!");
    return { state: s, ok: true, generation: g };
  }

  function upgradeFactoryStage(state) {
    const s = cloneState(state);
    if (s.stage >= FACTORY_STAGES.length) {
      return { state: s, ok: false, reason: "Already operating at Stage 5 Global Tier-1 scale." };
    }
    const next = FACTORY_STAGES[s.stage];
    if (s.totalShipped < next.minUnitsShipped) {
      return { state: s, ok: false, reason: "Ship at least " + next.minUnitsShipped + " units first (" + s.totalShipped + " shipped)." };
    }
    if (s.cash < next.upgradeCost) {
      return { state: s, ok: false, reason: "Need $" + next.upgradeCost + " cash for facility lease & equipment." };
    }
    s.cash = Number((s.cash - next.upgradeCost).toFixed(2));
    s.stage = next.id;
    s.reputation += 40;
    addLog(s, "EXPANDED TO " + next.stage + " (" + next.sqft + ")!");
    return { state: s, ok: true, stage: next };
  }

  function advanceManufacturingDay(state) {
    const s = cloneState(state);
    s.day += 1;
    s.timeOfDay = "morning";
    s.workHoursLeft = FOUNDER_DAILY_HOURS;

    // 1. Collect matured Net-30/60 invoices
    let collected = 0;
    const remainingAR = [];
    for (let i = 0; i < s.receivables.length; i++) {
      const inv = s.receivables[i];
      if (s.day >= inv.dueDay) {
        s.cash = Number((s.cash + inv.amount).toFixed(2));
        collected += inv.amount;
        addLog(s, "Wire received: " + inv.id + " from " + inv.customer + " (+$" + inv.amount + ").");
      } else {
        remainingAR.push(inv);
      }
    }
    s.receivables = remainingAR;

    // 2. Daily burdened payroll + loan debt service
    const payroll = getDailyPayroll(s);
    if (payroll > 0) {
      s.cash = Number((s.cash - payroll).toFixed(2));
    }
    let debtPaid = 0;
    const activeLoans = [];
    for (let i = 0; i < s.loans.length; i++) {
      const l = s.loans[i];
      const pay = Math.min(l.balance, l.dailyPayment);
      l.balance = Number((l.balance - pay).toFixed(2));
      s.cash = Number((s.cash - pay).toFixed(2));
      debtPaid += pay;
      if (l.balance > 0.01) activeLoans.push(l);
    }
    s.loans = activeLoans;

    // 3. Automated staff bench production
    const autoCap = getDailyAutoCapacity(s);
    let autoBuilt = 0;
    if (autoCap > 0 && s.rawKits > 0) {
      const used = Math.min(autoCap, s.rawKits);
      const q = getQualityMetrics(s);
      const scrap = Math.floor(used * q.scrapRate);
      autoBuilt = Math.max(1, used - scrap);
      s.rawKits -= used;
      s.finishedUnits += autoBuilt;
      s.totalBuilt += autoBuilt;
      s.totalScrap += scrap;
      addLog(s, "Shop crew built " + autoBuilt + " units overnight (" + scrap + " scrap).");
    }

    return {
      state: s,
      ok: true,
      event: "new_day",
      collected: collected,
      payroll: payroll,
      debtPaid: debtPaid,
      autoBuilt: autoBuilt
    };
  }

  function getFinancialSummary(state) {
    let pendingAR = 0;
    for (let i = 0; i < state.receivables.length; i++) pendingAR += state.receivables[i].amount;
    let totalDebt = 0;
    let dailyDebt = 0;
    for (let i = 0; i < state.loans.length; i++) {
      totalDebt += state.loans[i].balance;
      dailyDebt += state.loans[i].dailyPayment;
    }
    const dailyPayroll = getDailyPayroll(state);
    const dailyBurn = Number((dailyPayroll + dailyDebt).toFixed(2));
    const runwayDays = dailyBurn > 0 ? Math.max(0, Math.floor(state.cash / dailyBurn)) : 999;
    return {
      cash: Number(state.cash.toFixed(2)),
      pendingAR: Number(pendingAR.toFixed(2)),
      totalDebt: Number(totalDebt.toFixed(2)),
      dailyPayroll: dailyPayroll,
      dailyDebt: dailyDebt,
      dailyBurn: dailyBurn,
      runwayDays: runwayDays,
      staffCount: getTotalStaffCount(state),
      autoUnitsPerDay: getDailyAutoCapacity(state)
    };
  }

  // Canonical GLB-aligned mechanical explosion offsets for ThermoLock-82 (meters, Y-up)
  const CAD_EXPLODE_AXES = {
    1:  [0.0, 0.0, 0.0],
    2:  [0.095, 0.0, 0.0],
    3:  [-0.095, 0.0, 0.0],
    4:  [0.0, 0.0, 0.092],
    5:  [0.16, 0.0, 0.0],
    6:  [0.21, 0.0, 0.0],
    7:  [0.245, 0.0, 0.0],
    8:  [0.225, 0.062, 0.0],
    9:  [0.335, 0.068, 0.0],
    10: [0.34, 0.0, 0.0],
    11: [0.39, 0.0, 0.0],
    12: [0.455, 0.0, 0.0],
    13: [0.515, 0.0, 0.0],
    14: [0.56, 0.0, 0.0],
    15: [0.605, 0.0, 0.0],
    16: [0.665, 0.0, 0.0],
    17: [0.765, 0.024, 0.0],
    18: [0.765, -0.012, 0.022],
    19: [0.765, -0.012, -0.022],
    20: [0.0, 0.115, 0.0]
  };

  function getPartEngineeringSpec(idx) {
    const n = Number(idx);
    if (!Number.isInteger(n) || n < 1 || n > BOM_PARTS.length) return null;
    const p = BOM_PARTS[n - 1];
    return {
      idx: p.idx,
      id: p.id,
      name: p.name,
      subassembly: p.subassembly,
      subassemblyName: p.subassemblyName,
      material: p.material,
      tolerance: p.tolerance,
      toleranceMm: p.toleranceMm,
      torqueSpec: p.torqueSpec,
      torqueSpecNm: p.torqueSpecNm,
      unitCostUsd: p.unitCostUsd,
      tool: p.tool,
      role: p.role,
      spec: p.spec,
      axisLabel: p.axisLabel,
      explodeVec: p.explodeVec.slice(),
      cadOffset: (CAD_EXPLODE_AXES[p.idx] || p.explodeVec).slice()
    };
  }

  function getTotalBomCogs() {
    let sum = 0;
    for (let i = 0; i < BOM_PARTS.length; i++) {
      sum += Number(BOM_PARTS[i].unitCostUsd || 0);
    }
    return Number(sum.toFixed(2));
  }

  function computeExplodedPosition(installedPos, explodedOffset, factor, scale) {
    const base = installedPos || [0, 0, 0];
    const off = explodedOffset || [0, 0, 0];
    const clamped = Math.max(0, Math.min(1, Number(factor || 0)));
    if (clamped <= 0) {
      return [base[0], base[1], base[2]];
    }
    const mult = (scale === undefined ? 1.0 : Number(scale));
    const eased = clamped >= 1 ? 1.0 : clamped * clamped * (3 - 2 * clamped);
    return [
      base[0] + off[0] * eased * mult,
      base[1] + off[1] * eased * mult,
      base[2] + off[2] * eased * mult
    ];
  }

  // How each ThermoLock-82 part goes in (assets/thermolock82.glb layout: the main bore runs along +X).
  // axis: unit vector, in assembly space, pointing out of the hole the part seats in. It is also the part's own
  //   symmetry axis, so a threaded part turns about it and nothing else.
  // approach: distance from the seat, along axis, at which the part is fully clear of the hole (meters).
  // threadPitch (meters per turn) and threadTurns: right-hand thread run-down.
  // torqueAngle: final angle the torque wrench turns the bolt through (radians).
  // wrenchStartDeg: wrench handle direction at the start of the pull, measured about axis from +Y.
  const ASSEMBLY_KINEMATICS = {
    1:  { axis: [0, 1, 0], approach: 0.050 },
    2:  { axis: [1, 0, 0], approach: 0.097 },
    3:  { axis: [-1, 0, 0], approach: 0.030, threadPitch: 0.004, threadTurns: 1 },
    4:  { axis: [0, 0, 1], approach: 0.030, threadPitch: 0.004, threadTurns: 1 },
    5:  { axis: [1, 0, 0], approach: 0.097 },
    6:  { axis: [1, 0, 0], approach: 0.064, elastomer: true },
    7:  { axis: [1, 0, 0], approach: 0.057 },
    8:  { axis: [1, 0, 0], approach: 0.058 },
    9:  { axis: [1, 0, 0], approach: 0.051 },
    10: { axis: [1, 0, 0], approach: 0.067 },
    11: { axis: [1, 0, 0], approach: 0.031, elastomer: true },
    12: { axis: [1, 0, 0], approach: 0.039 },
    13: { axis: [1, 0, 0], approach: 0.028 },
    14: { axis: [1, 0, 0], approach: 0.023 },
    15: { axis: [1, 0, 0], approach: 0.020, elastomer: true },
    16: { axis: [1, 0, 0], approach: 0.030 },
    17: { axis: [1, 0, 0], approach: 0.044, threadPitch: 0.0022, threadTurns: 5, torqueAngle: Math.PI / 3, wrenchStartDeg: 40 },
    18: { axis: [1, 0, 0], approach: 0.044, threadPitch: 0.0022, threadTurns: 5, torqueAngle: Math.PI / 3, wrenchStartDeg: 85 },
    19: { axis: [1, 0, 0], approach: 0.044, threadPitch: 0.0022, threadTurns: 5, torqueAngle: Math.PI / 3, wrenchStartDeg: -5 },
    20: { axis: [0, 1, 0], approach: 0.030, threadPitch: 0.0023, threadTurns: 5 }
  };
  const INSTALL_CARRY_S = 0.55;
  const INSTALL_TORQUE_S = 0.4;
  const INSTALL_THREAD_TURNS_PER_S = 2.5;

  // Pose of a part t seconds into its install, as three numbers the renderer turns into a transform:
  //   carry: 0..1 along the hand-carry from the tray to the approach point on the axis (orientation lines up here);
  //   along: distance from the seat along axis (approach down to 0);
  //   spin:  angle still to turn, about axis. It only ever falls, which is clockwise seen from the head
  //          (right-hand thread), and while threads are engaged along === spin / 2pi * threadPitch.
  // stage "full" runs tray to seat, "snug" stops with torqueAngle left for the wrench, "torque" is that last pull.
  function computeInstallPose(kin, t, stage) {
    const k = kin || {};
    const smooth = function (u) { const c = Math.max(0, Math.min(1, u)); return c * c * (3 - 2 * c); };
    const pitch = k.threadPitch || 0;
    const perRad = pitch / (2 * Math.PI);
    const fullSpin = (k.threadTurns || 0) * 2 * Math.PI;
    const torqueAngle = Math.min(k.torqueAngle || 0, fullSpin);
    if (stage === "torque") {
      const u = Math.max(0, Math.min(1, t / INSTALL_TORQUE_S));
      const spin = torqueAngle * (1 - u) * (1 - u);
      return { carry: 1, along: spin * perRad, spin: spin, done: u >= 1, duration: INSTALL_TORQUE_S };
    }
    const endSpin = stage === "snug" ? torqueAngle : 0;
    const threadTravel = fullSpin * perRad;
    const approach = Math.max(k.approach || 0, threadTravel);
    const insertS = 0.2 + (approach - threadTravel) / 0.3;
    const threadS = (fullSpin - endSpin) / (2 * Math.PI) / INSTALL_THREAD_TURNS_PER_S;
    const duration = INSTALL_CARRY_S + insertS + threadS;
    const time = Math.max(0, t);
    const done = time >= duration - 1e-9;
    if (time < INSTALL_CARRY_S) {
      return { carry: smooth(time / INSTALL_CARRY_S), along: approach, spin: fullSpin, done: false, duration: duration };
    }
    if (!done && time < INSTALL_CARRY_S + insertS) {
      const u = smooth((time - INSTALL_CARRY_S) / insertS);
      return { carry: 1, along: approach + (threadTravel - approach) * u, spin: fullSpin, done: false, duration: duration };
    }
    const u = done || threadS <= 0 ? 1 : smooth((time - INSTALL_CARRY_S - insertS) / threadS);
    const spin = fullSpin + (endSpin - fullSpin) * u;
    return { carry: 1, along: spin * perRad, spin: spin, done: done, duration: duration };
  }

  function computeAllExplodedPositions(factor, opts) {
    const cfg = opts || {};
    const installedMap = cfg.installedOffsets || null;
    const explodedMap = cfg.explodedOffsets || CAD_EXPLODE_AXES;
    const scale = cfg.scale === undefined ? 1.0 : cfg.scale;
    const out = {};
    for (let i = 1; i <= BOM_PARTS.length; i++) {
      const base = (installedMap && installedMap[i]) ? installedMap[i] : [0, 0, 0];
      const off = (explodedMap && explodedMap[i]) ? explodedMap[i] : BOM_PARTS[i - 1].explodeVec;
      out[i] = computeExplodedPosition(base, off, factor, scale);
    }
    return out;
  }

  function getCampaignJourneyProgress(simState, extra) {
    const s = simState || createInitialState();
    const ex = extra || {};
    const a2 = s.act2 || null;
    const oem = ex.oemState || s.oemSupply || null;
    const installedCount = Array.isArray(s.installedParts) ? s.installedParts.length : 0;
    const stage = Math.max(1, Number(s.stage || 1));
    const marketSharePct = oem && typeof oem.tier1MarketSharePct === "number"
      ? Number(oem.tier1MarketSharePct.toFixed(1))
      : 0.0;

    const dynoDone = !!(s.dyno && s.dyno.completed) || !!s.shippedPrototype || s.phase === "manufacturing" || stage >= 2;
    const poSigned = s.phase === "manufacturing" || !!s.activeContract || (Array.isArray(s.completedContracts) && s.completedContracts.length > 0) || stage >= 2;
    const crewHired = !!(a2 && (
      (Array.isArray(a2.crew) && a2.crew.length > 0) ||
      Number(a2.shiftCount || 0) > 0 ||
      Number(a2.totalCrewUnits || 0) > 0
    )) || stage >= 2;
    const seedClosed = !!(a2 && (
      (Array.isArray(a2.closedRounds) && a2.closedRounds.length > 0) ||
      (a2.capTable && Number(a2.capTable.totalRaisedUsd || 0) > 0)
    )) || stage >= 2;
    const factoryUnlocked = stage >= 2 || !!(a2 && a2.act3FactoryLeaseSigned);
    const marketLeader = marketSharePct >= 25.0;

    const step1Done = dynoDone && poSigned;
    const step2Done = crewHired;
    const step3Done = seedClosed;
    const step4Done = marketLeader;

    const step1Prog = step1Done
      ? "82C Verified | Pilot PO Signed"
      : dynoDone
        ? (s.shippedPrototype ? "Prototype Shipped | Answer Phone" : "82C Eureka! Pack & Ship Prototype")
        : installedCount >= 20
          ? "20/20 Built | Run 85C Dyno Cycle"
          : (installedCount + "/20 Parts Seated");

    const crewCount = a2 && Array.isArray(a2.crew) ? a2.crew.length : 0;
    const step2Prog = step2Done
      ? (crewCount > 0 ? (crewCount + " Crew Active | Shifts Running") : "Garage Crew Proven")
      : poSigned
        ? "Open Act 2 Lot | Hire Day Crew"
        : "Unlocks After Detroit Pilot PO";

    const raisedUsd = a2 && a2.capTable ? Number(a2.capTable.totalRaisedUsd || 0) : 0;
    const step3Prog = step3Done
      ? (raisedUsd > 0 ? ("$" + Math.round(raisedUsd / 1000) + "K Seed Closed") : "Capital Ready")
      : step2Done
        ? "Ship Units & Pitch Detroit VCs"
        : "Build Crew Traction First";

    const step4Prog = step4Done
      ? ("Tier-1 Leader (" + marketSharePct.toFixed(1) + "% Share)")
      : factoryUnlocked
        ? ("Stage " + stage + " Floor | " + marketSharePct.toFixed(1) + "% Share")
        : "Requires Seed Round or $12K Cash";

    const steps = [
      {
        id: "act1_prototype",
        step: 1,
        label: "1. Prototype & 82C Eureka",
        shortLabel: "1. 82C Prototype",
        actTag: "Act 1 Garage",
        status: step1Done ? "done" : "active",
        progressText: step1Prog,
        unlockCriteria: step1Done
          ? "Complete: ThermoLock-82 validated at 82C and Meridian 12-unit pilot PO signed."
          : (installedCount < 20
            ? "Assemble all 20 ThermoLock-82 parts on the oak workbench (" + installedCount + "/20), torque 3 flange bolts to 12.0 Nm, then pass the 85C coolant dyno."
            : !dynoDone
              ? "Mount ThermoLock-82 on the benchtop coolant dyno and pass the 85C cycle (8.0 mm stroke, 0.0 sccm leak)."
              : "Ship the verified prototype to Detroit, sleep, and answer the wall phone for Meridian Auto's pilot PO."),
        action: installedCount < 20 ? "workbench" : (!dynoDone ? "dyno" : (!s.shippedPrototype ? "ship" : "phone"))
      },
      {
        id: "act2_crew",
        step: 2,
        label: "2. Home Depot Crew",
        shortLabel: "2. Depot Crew",
        actTag: "Act 2 Hustle",
        status: step2Done ? "done" : (step1Done ? "active" : "locked"),
        progressText: step2Prog,
        unlockCriteria: step2Done
          ? "Complete: Day-labor garage crew hired from the 6:30 AM Home Depot parking lot."
          : "Accept the Meridian Auto 12-unit Pilot PO, then visit the 6:30 AM Home Depot parking lot to negotiate and hire your first garage bench crew.",
        action: "act2_lot"
      },
      {
        id: "act2_pitch",
        step: 3,
        label: "3. Detroit Seed Pitch",
        shortLabel: "3. Detroit Pitch",
        actTag: "Act 2 Capital",
        status: step3Done ? "done" : (step2Done ? "active" : "locked"),
        progressText: step3Prog,
        unlockCriteria: step3Done
          ? "Complete: Detroit boardroom capital secured for industrial plant lease."
          : "Ship real units with your garage crew, enter the Detroit Seed Pitch boardroom, defend your audited metrics, and sign a term sheet.",
        action: "act2_pitch"
      },
      {
        id: "act3_factory",
        step: 4,
        label: "4. Automated Factory",
        shortLabel: "4. Tier-1 Plant",
        actTag: "Act 3+ Tier-1",
        status: step4Done ? "done" : (factoryUnlocked || step3Done ? "active" : "locked"),
        progressText: step4Prog,
        unlockCriteria: step4Done
          ? "Complete: Global Tier-1 Market Leader with 25%+ OEM share!"
          : factoryUnlocked
            ? "Scale CNC cells, 5-tier robotics, IATF-16949 quality, and 3-shift ops to capture 25%+ Tier-1 OEM market share."
            : "Close your Detroit Seed round (or save $12,000 cash + 10 shipped units) to lease your Stage 2 automated machine shop.",
        action: "factory_floor"
      }
    ];

    let activeIndex = 3;
    for (let i = 0; i < steps.length; i++) {
      if (steps[i].status === "active") {
        activeIndex = i;
        break;
      }
    }
    let completedCount = 0;
    for (let i = 0; i < steps.length; i++) {
      if (steps[i].status === "done") completedCount++;
    }

    return {
      steps: steps,
      activeIndex: activeIndex,
      completedCount: completedCount,
      totalSteps: steps.length,
      currentStep: steps[activeIndex],
      nextUnlock: steps[activeIndex].unlockCriteria,
      stage: stage,
      marketSharePct: marketSharePct
    };
  }

  function serializeState(state) {
    return JSON.stringify(state);
  }

  function deserializeState(json) {
    try {
      const parsed = typeof json === "string" ? JSON.parse(json) : (json && typeof json === "object" ? JSON.parse(JSON.stringify(json)) : null);
      if (!parsed || parsed.version !== SAVE_VERSION || !Array.isArray(parsed.installedParts)) {
        return null;
      }
      const base = createInitialState();
      const merged = Object.assign(base, parsed);
      merged.dyno = Object.assign(base.dyno, parsed.dyno || {});
      merged.torqueResults = Object.assign({}, parsed.torqueResults || {});
      merged.hiredStaff = Object.assign({}, parsed.hiredStaff || {});
      merged.unlockedGens = Array.isArray(parsed.unlockedGens) && parsed.unlockedGens.length ? parsed.unlockedGens.slice() : [1];
      merged.completedContracts = Array.isArray(parsed.completedContracts) ? parsed.completedContracts.slice() : [];
      merged.receivables = Array.isArray(parsed.receivables) ? parsed.receivables : [];
      merged.loans = Array.isArray(parsed.loans) ? parsed.loans : [];
      merged.campaignsDone = Array.isArray(parsed.campaignsDone) ? parsed.campaignsDone.slice() : [];
      merged.log = Array.isArray(parsed.log) ? parsed.log.slice(0, 40) : base.log;
      return merged;
    } catch (_) {
      return null;
    }
  }

  return {
    SAVE_VERSION,
    LABOR_BURDEN,
    FOUNDER_DAILY_HOURS,
    SUBASSEMBLIES,
    BOM_PARTS,
    CAD_EXPLODE_AXES,
    FACTORY_STAGES,
    HIRING_ROLES,
    PRODUCT_GENERATIONS,
    OEM_CONTRACTS,
    LOAN_OFFERS,
    MARKETING_CAMPAIGNS,
    PHONE_DIALOGUE,
    createInitialState,
    startAct1,
    getNextPart,
    canInstallPart,
    installPart,
    getPartEngineeringSpec,
    getTotalBomCogs,
    ASSEMBLY_KINEMATICS,
    computeInstallPose,
    computeExplodedPosition,
    computeAllExplodedPositions,
    getCampaignJourneyProgress,
    mountOnDyno,
    computeDynoTelemetry,
    startDynoCycle,
    stepDynoCycle,
    completeDynoNow,
    packAndShipPrototype,
    sleepAndWake,
    answerPhone,
    advancePhoneCall,
    acceptPilotPO,
    getKitUnitCost,
    orderKits,
    getQualityMetrics,
    buildHandsOnPrecisionUnit,
    buildBenchBatch,
    getMarketingPriceMultiplier,
    acceptContract,
    shipFinishedBatch,
    factorReceivable,
    takeLoan,
    getTotalStaffCount,
    getDailyPayroll,
    getDailyAutoCapacity,
    hireRole,
    runMarketing,
    unlockGeneration,
    upgradeFactoryStage,
    advanceManufacturingDay,
    getFinancialSummary,
    serializeState,
    deserializeState
  };
});
