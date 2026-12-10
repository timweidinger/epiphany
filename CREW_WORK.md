# Garage crew work loop (paused: Act 2 is locked)

Hired workers visibly build ThermoLock-82 units in the garage. Work stopped at the first review checkpoint
when Act 2 was locked. Nothing here is on main.

## What exists on this branch

- `crew_work.js`: pure simulation (UMD, node-testable). Each worker has one current task with a start and end
  game minute. `advance(state, toAbsMin)` processes task ends in time order, so one jump or many small steps give
  the same result. All randomness is a hash of (person, unit serial, step), never call order.
- `crew_work_3d.js`: the view. Draws workers, instanced part models at true size, the unit in progress, kit totes
  and finished boxes from (state, now). Two-bone arm IK with automatic torso lean, head look, lane walking.
- `crew_work_host.js`: browser glue. Holds the provisional clock, applies due events, fires the DOM event
  `epiphany:crew-work`, creates the view in the garage.
- `tests/crew_work.test.mjs`: 10 deterministic tests. `tools/e2e/crew_work_browser.mjs`: scripted browser run.
- Small edits: `game.html` (3 script tags, one per-frame call, one install call), `act2_ui.js`
  (`buildWorkerFigure`, static stand-ins skipped when the host is present), `build.sh` (copy and lint lists).

## Unit cycle

`to_rack, pick_kit, carry_kit, layout, fit 1..20 (torque after each needsTorque part, from SIM.BOM_PARTS),
to_dyno, dyno_mount, dyno_run, dyno_read, [to_bench, rework, back to to_dyno on a caught defect], to_pack, pack,
stage`. A kit is consumed when `pick_kit` ends. `finishedUnits` and `totalBuilt` rise when `stage` ends.
Before the next kit the worker returns the empty tray (`fetch_tray`). Breaks at 9:30 and 13:45 (paid), lunch
11:30 (unpaid), shift 7:00 to 15:30, wages charged per paid minute when the worker leaves.

## State API (proposed to epi-logic, never answered, so not agreed)

- State lives at `state.crewWork`: `lastAbsMin`, `workers[id]` (task, t0, t1, step, unit, loc, from, station,
  paidMinToday, unitsToday), `order`, `stock` (one record per finished box, mirrors `state.finishedUnits`),
  `reworkQueue`, `orphanWip`, `kitsConsumed`, `unitsCompleted`.
- Game time is absolute minutes: `(day - 1) * 1440 + minuteOfDay`.
- Contract: every player action that changes state must be preceded by `advance(state, now)`.
- Fields written directly today: `rawKits`, `finishedUnits`, `totalBuilt`, `cash`, `act2.totalCrewUnits`,
  `act2.totalWagesPaid`, `act2.shiftCount`, crew `shiftsWorked`, `loyalty`, `w2Requested`.
- Events returned: `shift_start`, `shift_end`, `worker_no_show`, `kit_consumed`, `unit_completed`,
  `unit_failed_dyno`, `kits_out`, `wages_paid`, `w2_ask`.
- Open: the real clock (the host's `readNow` is the only place to change), the clock rate in the garage,
  who consumes the events for deadline and out-of-parts consequences, and the old batch
  `ACT2.runCrewShift` ("Run shift" button), which still exists and would double-count production.

## Clip list and naming (from epi-appendages)

Clips ship as glTF animations in `assets/crew_workers.glb`, named `<character>|<clip>`, with metadata in
`assets/crew_poses.json` (loop flag, duration, stride length, keyed bones, grip point and axis per grip).
Requested: grips `pinch_small`, `grip_cylinder_45mm`, `grip_tool_handle`, `grip_tray_edge`, `flat_press`;
`idle_stand` (2 variants), `idle_break`, `wipe_hands`; `bench_reach_left/center/right`; `fit_part_press`,
`fit_part_twist`, `wrench_torque`, `dyno_operate`, `pack_box`, `lift_box_and_place`; `walk`, `walk_carry_tray`.
None exist yet. Bone names on the MakeHuman rig are unconfirmed until epi-mpfb2 publishes the export; the view
finds bones through `findBone` and `makeArm`, which is where the new names go.

Other answers received: epi-assembly is moving per-part motion into `assembly_verbs.js`
(`EPIPHANY_ASSEMBLY_VERBS.sample(idx, t, stage)` plus grip points), which should replace the insertion motion in
`animateWorker`. epi-interviews' entry point is `EPIPHANY_INTERVIEWS_UI.open({ characterId, onClose, onChange,
onOffer })`, on its branch only, with no hired-crew scripts yet.

## Motion capture: not researched

The lead assigned locomotion mocap and then locked Act 2 before I started. I checked no source and no license.
Candidates named by the lead, all unverified: the CMU Graphics Lab Motion Capture Database (read its usage
terms first) and CC0 or permissively licensed academic sets. Excluded by the lead: Mixamo and anything that
needs an account or forbids redistribution. Each license must be read and recorded in CREDITS.md before use.

## What looks fake today

Feet slide and hands are rigid (the current rig has 7 bones, no legs or fingers). At 1 game minute per real
second a unit takes about 55 seconds, so it reads as a time-lapse. Props are code-built placeholders. Low
reaches are a stiff hip bend, so all pick points sit at 0.75 m or higher.

## Not done

Multiple-worker visual check, inspection and station-reassignment UI, talk hook, HUD data hookup, a like-for-like
frame-time measurement, WebGL teardown check, merge of origin/main.

## epi-logic's answers (received after work stopped; not yet applied to the code)

- Act lock: origin/main 21457c4 locks Act 2 and later (`SIM.ACTS_UNLOCKED_DEFAULT = 1`). In tests call
  `sim.setActsUnlocked(5)`; in the browser set localStorage `epiphany_dev_acts` to `"5"`. While locked,
  `syncGarageCrew3D` returns early. This branch predates that commit, so expect merge work in act2_ui.js.
- Clock: `state.day` plus `state.clockMin` (minutes since the midnight that began the day, may pass 1440; the
  day starts at 6:30, `SIM.DAY_START_MIN`). Absolute minutes = `(day - 1) * 1440 + clockMin`, the same formula
  this branch uses. Time moves only through `SIM.advanceTime` and action costs (`SIM.ACTION_COSTS`).
- Conflict to settle with the lead: there is no real-time tick. The watched work loop here needs time to pass
  while the player stands in the garage, which is what the provisional clock in `crew_work_host.js` does.
  epi-logic has not agreed to a real-time garage tick.
- Shift: 7:00 to 15:00 (`SIM.CREW_SHIFT_END_MIN = 900`), one per game day (`state.act2.lastShiftDay`). This
  branch uses 15:30 with an unpaid lunch; align it.
- Counters: write `rawKits`, `finishedUnits`, `totalBuilt`, `totalScrap`, `cash` directly and keep
  `totalBuilt - totalShipped === finishedUnits` (`WORLD.checkInvariants`). `inspectUnit` already lowers both.
- `state.crewWork` as a top-level key is accepted. Key people by `state.act2.crew[].id`.
- runCrewShift: this role edits act2_hustle.js and act2_ui.js to retire the batch path when the lock lifts,
  keeping the one-shift-per-day rule and `tests/world_time_logic.test.mjs` passing.
- epi-logic will call `advance` from its minute-spend path and from `advanceOneDay`, and will route
  `unit_completed`, `kits_out` and `worker_no_show`.
