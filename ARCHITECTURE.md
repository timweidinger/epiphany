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

## World state, game clock and saves

The 3D world and the UI are a function of the sim state. No scene keeps its own "is it there" flags.

- `sim.js` owns every state change and the clock. `world_state.js` (`window.EPIPHANY_WORLD`) is a pure read model: `getGarageWorld` (where each state-driven garage object is), `getHudModel` (clock, objective, progress, deadlines, in-transit items), `getRecap`, `getActionAvailability` (dry-runs the real sim rule, so a button cannot disagree with its click) and `checkInvariants`.
- `game.html` applies the garage model in one place, `syncGarageWorld()`, which `syncPartVisuals()` calls on scene load, on every state change, after sleeping and after loading a save. Do not set the visibility of the valve, shipping box, lid, tape or courier receipt anywhere else.
- Prototype stages: `parts_on_bench`, `assembling`, `assembled`, `on_dyno`, `tested`, `packed`, `in_transit`, `delivered` (`SIM.getPrototypeStage`). Packing seals the box on the bench; the courier collects it when the founder sleeps; it is delivered the next morning and the box is gone.
- Clock: `day` plus `clockMin` (minutes since the midnight that began the day; a game day runs from waking at 6:30 AM until the founder sleeps). Only actions listed in `SIM.ACTION_COSTS` move the clock within a day, and only `SIM.advanceTime(state, days)` moves the calendar. It processes each day in a fixed order: courier pickups, deliveries, invoice payments, payroll and loan service, staff production, then purchase-order deadlines (warnings at 2, 1 and 0 days; a missed deadline cuts the unit price 10% and reputation by 8; the order is canceled 3 days later). Skipping n days equals n single days.
- Real time away: the game clock is paused while the game is closed. Nothing happens offline. Loading a save shows a "where you left off" recap.
- Saves: version 2. `SIM.loadState` migrates version 1 saves, validates every field and repairs contradictions (it reports each repair); `save_state.js` uses it for both the campaign format and the flat legacy format.
- Act 1 discovery story (`ACT1_STORY.md`): a state with an `act1` object plays it; a state without one plays the older night-at-the-bench Act 1 unchanged. Day 1 is Saturday, October 18 (`SIM.getWeekdayName`, `SIM.getCalendarDate`). `act1_story.js` holds the step table; `SIM.act1Advance(state, stepId)` applies a step (order rules, game minutes on the one clock, cash, world flags) and `state.act1` rides in the normal save. Timestamped records replace "overnight" for this story: the parts order arrives Thursday 5:10 PM and is paid on delivery; packing books a courier at the next business-day pickup (3:00 PM) and next business-morning delivery (10:30 AM); Meridian calls the business morning after delivery at 6:40 AM. `SIM.sleepAndWake(state, { until })` can sleep through to the parts or the call, and processes everything due in time order, so one long sleep equals night-by-night sleeps. `WORLD.getLighting` gives daylight and warmth from the clock. Tests: `tests/act1_discovery_logic.test.mjs`.
- Open design question (for when Act 2 reopens): the crew-work loop wants the clock to tick in real time in the garage. Today only actions and sleep move it. Not decided; deferred with Act 2.
- Tests: `tests/world_time_logic.test.mjs` (state machine, invariants, deadlines, multi-day equivalence, save round trip, migration, damaged saves). Browser check: `node tools/e2e/act1_world_run.mjs <url> [screenshotDir]` plays Act 1 and the Act 2 garage loop and compares real scene visibility with the state at each step.

## Act lock

The live game stops at the end of Act 1. `SIM.ACTS_UNLOCKED_DEFAULT = 1` in `sim.js` is the one flag; Act 2 and later stay in the repo behind it.

- While locked, signing the Meridian pilot order sets phase `act1_complete` (the order is stored in `state.pilotOrder`; no deadline runs) and `game.html` shows the ending card from `WORLD.getAct1Summary`. The player can stay in the garage, reopen the card from "Act 1 Summary", or start over.
- Closed routes: the nav chips, Tab and Factory console, the Act 2 dialog and banner, `enterDepotLot`, `enterPitchRoom`, `enterFactoryFloor`, the journey ribbon (one step only), later-act milestones and save-drawer stats. There are no URL parameters.
- Saves from a later act load as a finished Act 1 in the garage. Their later-act data is kept (`state.lockedProgress`, `act2`, factory, OEM) and returns when the acts are unlocked.
- Developer override: set `localStorage.epiphany_dev_acts = "5"` and reload (tests: `sim.setActsUnlocked(5)`; browser run: `EPIPHANY_DEV_ACTS=5`). Remove the key to lock again.
