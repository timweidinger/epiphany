# Epiphany: Architecture & Roadmap (Act 1 Garage -> First-Person Factorio Tier-1 Factory)

## Core Vision
**Epiphany** is a first-person, hyper-realistic AAA browser manufacturing simulator (`https://epiphany.timweidinger.com`, repo `timweidinger/epiphany`). You start alone at 11:30 PM in a scarred suburban home garage assembling a 20-component passive automotive efficiency device (**ThermoLock-82**) by hand, trigger a thermal-dyno Eureka moment, ship a prototype to Meridian Auto in Detroit, wake up to a ringing wall phone with your first pilot Purchase Order, and scale into a full **first-person Factorio-style automated Tier-1 automotive factory** with factory floor layout planning, upgradeable robotics, real industrial org-chart hiring, working-capital finance, and thousands of parts streaming down live assembly lines.

## Rendering & Performance Architecture (Three.js WebGL2 + InstancedMesh + Post-Processing)
- **GTA-6 Visual Bar in Browser:**
  - Blender-authored `.py` -> Draco `.glb` PBR assets (`2K` procedural multi-channel Albedo, Normal, Roughness, Metallic, AO maps).
  - Three.js ACES Filmic tone mapping, studio/factory PMREM HDR environment reflections, `MeshPhysicalMaterial` (clearcoat automotive paint, anisotropic brushed 6061-T6 aluminum, satin C26000 brass, peroxide-cured EPDM rubber), soft PCF shadows, GTAO contact occlusion, subtle bloom on task lamps/welding/status LEDs, and volumetric dust motes.
- **Thousands of Parts on Live Assembly Lines (60-120 FPS):**
  - Every moving billet blank, machined housing, brass wax cartridge, spool, cap, and finished `ThermoLock-82` unit on conveyor belts renders through GPU-batched **`THREE.InstancedMesh`** pools (zero per-part draw calls, zero per-frame GC allocations - easily handles `5,000-50,000+` live moving parts at `60+ FPS`).
  - Conveyor & machine tick simulation runs in deterministic fixed-step `sim.js` (designed for seamless Web Worker or Rust/WASM offload if Stage 4/5 factories exceed 10,000+ simultaneous belt items).

## Phased Gameplay Architecture

### Act 1: Solo Inventor Garage (450 sq ft) - First Live Playable Release
- First-person walk-around suburban garage with parked open-hood sedan, oak workbench, pegboard tools, shelves, wall phone, shipping box, thermal-flow dyno rig, and house door.
- Hands-on **20-part `ThermoLock-82` assembly** across 4 subassemblies (`A: Housing & Ports`, `B: Wax Thermal Cartridge`, `C: Spool & Fail-Safe`, `D: Cover & Fastening`) with click-to-torque bolts & exploded CAD view.
- **82C Thermal-Flow Dyno Eureka**, foam-box shipping to Meridian Auto, overnight sleep, **voiced morning phone call** from Arthur Vance (Meridian Procurement Director) placing the **12-unit Pilot PO ($1,740, Net-30, 5 days)**.
- Garage batch manufacturing loop: kit ordering with MOQ pricing, bank cash vs Net-30 receivables, SBA/equipment loans, first hires, and live 5-Stage / 16-Role Factory Roadmap.

### Act 2: Light Machine Shop & First Factory Floor Layout Planner (2,500 sq ft)
- Walk into a leased industrial flex bay (concrete floor, roll-up truck dock, 3-phase power drops) with **First-Person & Overhead CAD Blueprint Placement (`B` key)**.
- Place and connect real machines: **CNC 3-Axis Mill**, **CNC Swiss Lathe**, **Ultrasonic Wash Tank**, **Manual Assembly Benches**, **Roller Conveyors**, **Buffer Bins**, and **Helium/Pressure Leak Tester**.
- Physically watch hundreds of machined housings & brass fittings travel down conveyors between hired **CNC Machinists**, **Assembly Operators**, and **QC Leak Testers**.
- Real **takt-time & bottleneck visualization**: slow upstream/downstream stations visibly back up conveyor buffers and light up amber/red stack-lights.

### Act 3: ISO 9001 Pilot Plant & Robotics Upgrade Ladder (12,000 sq ft)
- Expand to a 12,000 sq ft plant with an enclosed **CMM Metrology Lab** and **APQP/PPAP Level 3** OEM qualification gates.
- **Robotics & Automation Upgrades:**
  1. *Tier 1 - Manual + Fixtures:* Pneumatic arbor presses & calibrated electric torque drivers.
  2. *Tier 2 - Collaborative Robot (Cobot) Tenders:* Automated CNC machine-tending & press-fit assist.
  3. *Tier 3 - 6-Axis Articulated Robotic Assembly Cells:* Multi-axis robot arms picking parts off live conveyors, installing O-rings/springs, driving 3-spindle synchronized nutrunners with live torque-angle Poka-Yoke verification.
  4. *Tier 4 - High-Speed Dual-Gantry Automated Lines + Vision QC:* Automated optical inspection, inline pressure-decay leak chambers physically diverting scrap to quarantine bins, and robotic palletizers.
  5. *Tier 5 - Lights-Out AGV & Multi-Line Megafactory:* Autonomous Guided Vehicles hauling raw bar-stock & finished OEM pallets across 3 shifts.
- Hire **Manufacturing Engineers**, **APQP/PPAP Quality Engineers**, **CMM Metrology Programmers**, **Buyers/Materials Planners**, and **Production Supervisors**.

### Act 4 & 5: IATF 16949 Tier-1 Automated Factory & Multi-Plant OEM Empire (55,000 -> 350,000 sq ft)
- Thousands of GPU-instanced parts streaming simultaneously across parallel multi-generation assembly lines (`Gen 1 Passive Wax Valve` -> `Gen 2 Cast Housing` -> `Gen 3 Rotary Dual-Loop` -> `Gen 4 Hybrid Thermal Valve` -> `Gen 5 EV 8-Port Heat-Pump Manifold`).
- Full executive & plant staffing (`PLC Automation Techs`, `Industrial Mechanics`, `Thermal R&D Engineers`, `Program Managers`, `Plant Manager`, `VP OEM Sales`, `CFO`, `Corporate Quality Director`), Net-60/90 working-capital financing, OEM multi-year contracts, marketing/trade-show launches, and recall/line-down risk management.
