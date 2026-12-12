import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const sim = require("../sim.js");
const story = require("../act1_story.js");

const proSrc = readFileSync(new URL("../act1_prologue.js", import.meta.url), "utf8");
const simSrc = readFileSync(new URL("../sim.js", import.meta.url), "utf8");
const storySrc = readFileSync(new URL("../act1_story.js", import.meta.url), "utf8");
const floorCol = JSON.parse(readFileSync(new URL("../assets/plant_floor_collision.json", import.meta.url), "utf8"));
const entCol = JSON.parse(readFileSync(new URL("../assets/plant_entrance_collision.json", import.meta.url), "utf8"));

function clearanceIn(col, x, z) {
  const buf = Buffer.from(col.bodyField, "base64");
  const c = Math.floor((x - col.x0) / col.cell);
  const r = Math.floor((z - col.z0) / col.cell);
  if (c < 0 || c >= col.cols || r < 0 || r >= col.rows) return 0;
  return buf[r * col.cols + c] * col.fieldStep;
}
function clearanceAt(x, z) { return clearanceIn(floorCol, x, z); }

test("Prologue press shift is a single streamlined phase leading directly into 9:00 AM all_hands", () => {
  const ids = sim.PROLOGUE_PHASES.map((p) => p.id);
  assert.ok(ids.includes("press"));
  assert.ok(!ids.includes("press_2"), "press_2 removed from active phase loop");
  assert.ok(!ids.includes("press_3"), "press_3 removed from active phase loop");
  assert.equal(ids[ids.indexOf("press") + 1], "all_hands");
  const pressPh = sim.PROLOGUE_PHASES.find((p) => p.id === "press");
  const allHandsPh = sim.PROLOGUE_PHASES.find((p) => p.id === "all_hands");
  const followPh = sim.PROLOGUE_PHASES.find((p) => p.id === "follow");
  assert.equal(pressPh.at, 360, "press starts at 6:00 AM");
  assert.equal(allHandsPh.at, 540, "all_hands starts right at 9:00 AM");
  assert.equal(allHandsPh.space, "plant_entrance", "all_hands takes place in the plant_entrance break room");
  assert.equal(allHandsPh.startAt, "plant_entrance_allhands_player");
  assert.equal(followPh.space, "plant_floor", "follow returns to the quiet stopped plant floor");
});

test("Legacy saves on press_2 or press_3 migrate cleanly into press without invariant errors", () => {
  sim.setPrologueEnabled(true);
  try {
    let s = sim.startPrologue(sim.createInitialState()).state;
    for (const id of ["lot", "locker_room", "clock_in"]) {
      s = sim.prologueAdvance(s, id).state;
    }
    for (const legacyPhase of ["press_2", "press_3"]) {
      const raw = JSON.parse(sim.serializeState(s));
      raw.prologue.phase = legacyPhase;
      raw.clockMin = legacyPhase === "press_2" ? 445 : 520;
      const loaded = sim.loadState(JSON.stringify(raw));
      assert.equal(loaded.state.prologue.phase, "press", legacyPhase + " migrates to press");
      assert.ok(loaded.repairs.some((r) => /legacy press shift/i.test(r)));
    }
  } finally {
    sim.setPrologueEnabled(null);
  }
});

test("Roger's 9:00 all-hands clock line is registered verbatim and passes story checks", () => {
  const line = story.LINES.p_pro_nine_oclock;
  assert.ok(line, "p_pro_nine_oclock exists in STORY.LINES");
  assert.equal(line.speaker, "Roger");
  assert.equal(line.text, "Well... time for that all hands meeting. Let's see what this is all about.");
});

test("Press 4 shift spawns parts from the die down a chute with zero mid-belt pop-in", () => {
  assert.match(proSrc, /const PRESS_BRACKET_TARGET = 5;/);
  assert.match(proSrc, /function buildDischargeChute\(/);
  assert.match(proSrc, /function ejectPartFromPress\(/);
  assert.match(proSrc, /plant_floor_press_4_ram/);
  assert.match(proSrc, /local\.conveyor\.pop\(\);/);
  // Must NOT spawn a new bracket mid-belt inside the conveyor pickup callback.
  const pickupBlock = proSrc.slice(
    proSrc.indexOf('item("plant_floor_out_conveyor"'),
    proSrc.indexOf('item("plant_floor_pallet_jack"')
  );
  assert.ok(!pickupBlock.includes("local.conveyor.unshift("), "picking up a bracket must not materialize a replacement mid-belt");
  assert.ok(pickupBlock.includes("local.tubGroup.add(b)"), "dropped brackets parent into the movable parts box");
});

test("Pallet jack -> parts box -> Staging -> 9:00 wall clock -> cut to all_hands state machine is wired", () => {
  assert.match(proSrc, /item\("plant_floor_pallet_jack", "Pallet jack"/);
  assert.match(proSrc, /item\("plant_floor_parts_box", "Parts box"/);
  assert.match(proSrc, /item\("plant_floor_staging_bay", "Staging bay"/);
  assert.match(proSrc, /function buildPalletJack\(/);
  assert.match(proSrc, /function buildPartsBox\(/);
  assert.match(proSrc, /function buildStagingBay\(/);
  assert.match(proSrc, /function buildWallClock\(/);
  assert.match(proSrc, /function startClockLookBeat\(/);
  assert.match(proSrc, /play\("p_pro_nine_oclock"/);
  assert.match(proSrc, /advance\("press"\)/);
  assert.match(proSrc, /plant_floor_press_4_chute/);
  assert.match(proSrc, /plant_floor_staging_bay/);
  assert.match(proSrc, /plant_floor_wall_clock/);
  assert.match(proSrc, /place = "Grab the pallet jack"/);
  assert.match(proSrc, /place = "Lift the parts box"/);
  assert.match(proSrc, /place = "Wheel box to Staging"/);
});

test("Cross-plant pallet-jack haul route (>= 18 m) and far west Staging bay are 100% collision-free on plant_floor", () => {
  const press4Tub = [19.55, -34.75];
  const stagingBay = [-14.8, -30.2];
  const haulDist = Math.hypot(stagingBay[0] - press4Tub[0], stagingBay[1] - press4Tub[1]);
  assert.ok(haulDist >= 18.0, `cross-plant haul distance must be >= 18 m (got ${haulDist.toFixed(2)} m)`);

  // Verify full 2.2 m radius around the far west Staging bay is completely open concrete.
  for (let dx = -2.2; dx <= 2.2; dx += 0.25) {
    for (let dz = -2.2; dz <= 2.2; dz += 0.25) {
      if (dx * dx + dz * dz <= 2.2 * 2.2) {
        const cl = clearanceAt(stagingBay[0] + dx, stagingBay[1] + dz);
        assert.ok(cl >= 0.45, `staging bay area (${(stagingBay[0] + dx).toFixed(2)}, ${(stagingBay[1] + dz).toFixed(2)}) clear (got ${cl.toFixed(3)} m)`);
      }
    }
  }

  // Verify entire cross-plant haul route from Press 4 past Press 3, Press 2, Press 1, QC, Crane & Forklift is clear.
  const waypoints = [
    ["pallet_jack_park", 20.05, -31.85],
    ["aisle_entry", 17.5, -28.8],
    ["past_press_3", 8.0, -28.8],
    ["past_press_2", -2.0, -28.8],
    ["past_press_1", -10.5, -29.4],
    ["staging_bay", stagingBay[0], stagingBay[1]]
  ];
  for (const [label, x, z] of waypoints) {
    const cl = clearanceAt(x, z);
    assert.ok(cl >= 0.45, `${label} (${x}, ${z}) must be open floor (clearance=${cl.toFixed(3)} m)`);
  }

  // Verify far Staging bay, west 9:00 wall clock, haul constraint wiring, and HUD hint exist in act1_prologue.js.
  assert.match(proSrc, /toSpaceWorld\(-14\.8, -30\.2, 0\)/);
  assert.match(proSrc, /local\.westWallClockGroup = buildWallClock\(/);
  assert.match(proSrc, /function syncPalletJackHaulConstraint\(/);
  assert.match(proSrc, /fp\.setHaulConstraint\(/);
  assert.match(proSrc, /Push &amp; Pull/);
  assert.match(proSrc, /Wide Turn/);
});

test("Break room all-hands packed 12-worker layout has zero adjacent clone twins, vending clearance, and clear sightline", () => {
  assert.match(proSrc, /function buildBreakRoomAllHands\(/);
  assert.match(proSrc, /plant_entrance_allhands_stage/);
  assert.match(proSrc, /plant_entrance_allhands_player/);
  assert.match(proSrc, /plant_entrance_allhands_dale/);
  const stage = [-6.85, -7.60];
  const player = [-3.20, -7.50];
  const spots = [
    ["glen", -6.85, -7.60, "plant_manager_m", false],
    ["player", -3.20, -7.50, "player", false],
    ["dale", -2.05, -6.30, "worker_machinist", false],
    ["extra_d", -6.22, -6.58, "worker_carpenter", false],
    ["extra_e", -4.13, -4.58, "worker_machinist_young", true],
    ["extra_b", -5.05, -6.80, "worker_machinist_young", false],
    ["marek", -4.72, -6.02, "worker_packer", false],
    ["extra_g", -4.08, -6.72, "worker_carpenter", false],
    ["extra_a", -6.18, -8.56, "worker_packer", false],
    ["extra_f", -5.03, -10.02, "worker_machinist_young", true],
    ["hector", -5.38, -8.28, "worker_carpenter", false],
    ["extra_c", -4.35, -8.22, "worker_packer", false],
    ["stan", -3.42, -8.62, "worker_mechanic", false],
    ["devon", -2.42, -7.88, "worker_machinist_young", false],
    ["extra_h", -4.07, -10.02, "worker_carpenter", true]
  ];
  let seatedCount = 0;
  for (const [label, x, z, _arch, seated] of spots) {
    if (seated) {
      seatedCount++;
    } else {
      const cl = clearanceIn(entCol, x, z);
      assert.ok(cl >= 0.35, `break room ${label} (${x}, ${z}) must be clear of tables/walls (clearance=${cl.toFixed(3)} m)`);
    }
    if (label !== "glen" && label !== "player" && x > stage[0] && x < player[0]) {
      const sx = stage[0] - player[0], sz = stage[1] - player[1];
      const t = Math.max(0, Math.min(1, ((x - player[0]) * sx + (z - player[1]) * sz) / (sx * sx + sz * sz)));
      const sightDist = Math.hypot(x - (player[0] + t * sx), z - (player[1] + t * sz));
      assert.ok(sightDist >= 0.68, `break room ${label} must keep Roger-to-Glen sightline unobstructed (dist=${sightDist.toFixed(2)} m)`);
    }
  }
  assert.equal(seatedCount, 3, "Break Room seats 3 workers naturally on the blue table chairs");
  assert.match(proSrc, /seatedAtTable/);
  assert.match(proSrc, /coffeeSteamEmit/);
  // Seated Break Room workers sit cleanly backed off >= 0.22 m from the South (-4.82) & North (-9.78) table edges,
  // with seated elbow/wrist vertical clearance above the 0.75 m tabletop.
  const southTableEdgeZ = -4.82;
  const northTableEdgeZ = -9.78;
  const extraE = spots.find((s) => s[0] === "extra_e");
  const extraF = spots.find((s) => s[0] === "extra_f");
  const extraH = spots.find((s) => s[0] === "extra_h");
  assert.ok(extraE[2] - southTableEdgeZ >= 0.22, `extra_e backed off cleanly from South table edge (gap=${(extraE[2] - southTableEdgeZ).toFixed(2)} m)`);
  assert.ok(northTableEdgeZ - extraF[2] >= 0.22, `extra_f backed off cleanly from North table edge (gap=${(northTableEdgeZ - extraF[2]).toFixed(2)} m)`);
  assert.ok(northTableEdgeZ - extraH[2] >= 0.22, `extra_h backed off cleanly from North table edge (gap=${(northTableEdgeZ - extraH[2]).toFixed(2)} m)`);
  assert.match(proSrc, /if \(elY >= 0\.790 && wrY >= 0\.775\) break;/);
  // Seated Break Room workers rest hands naturally on the 0.750 m laminate (extra_e lowered, extra_f left hand clear of shakers/napkin box).
  assert.match(proSrc, /const whoSeated = g\.userData\.who \|\| "";/);
  assert.match(proSrc, /whoSeated === "extra_f"/);
  // Zero identical Dale (worker_machinist) or Stan (worker_mechanic) clone twins among Break Room extras.
  const daleClones = spots.filter((s) => s[0].startsWith("extra_") && s[3] === "worker_machinist");
  const stanClones = spots.filter((s) => s[0].startsWith("extra_") && s[3] === "worker_mechanic");
  assert.equal(daleClones.length, 0, "no Break Room extra duplicates Dale's worker_machinist archetype");
  assert.equal(stanClones.length, 0, "no Break Room extra duplicates Stan's worker_mechanic archetype");
  assert.match(proSrc, /extra_e:\s*\{\s*node:\s*"worker_machinist_young"/);
  assert.match(proSrc, /extra_b:\s*\{\s*node:\s*"worker_machinist_young"/);
  for (let i = 0; i < spots.length; i++) {
    for (let j = i + 1; j < spots.length; j++) {
      const d = Math.hypot(spots[i][1] - spots[j][1], spots[i][2] - spots[j][2]);
      assert.ok(d >= 0.70, `break room ${spots[i][0]} and ${spots[j][0]} pairwise spacing >= 0.70 m (got ${d.toFixed(2)} m)`);
      if (spots[i][3] === spots[j][3]) {
        assert.ok(d >= 1.80, `break room same-archetype workers ${spots[i][0]} and ${spots[j][0]} must not stand adjacent (dist=${d.toFixed(2)} m)`);
      }
    }
  }
  assert.ok(clearanceAt(12.5, -18.8) >= 0.45, "follow phase plant_floor start must be open aisle");
  assert.ok(clearanceAt(14.8, -18.8) >= 0.45, "follow phase Dale start must be open aisle");
});

test("Edited prologue shift files contain zero em dashes", () => {
  for (const [name, src] of [["act1_prologue.js", proSrc], ["sim.js", simSrc], ["act1_story.js", storySrc]]) {
    assert.ok(!src.includes("\u2014"), `${name} must not contain em dashes`);
  }
});

test("Living floor upgrades: mezzanine rack patrol, walk-out coworkers, Press 4 bracket variance, and early drive steam/temp warning", () => {
  // Dale south-rack inspection patrol stops must be 100% open floor (replacing wall-staring spot under mezzanine).
  const patrolStops = [
    ["rack_east", 15.2, -19.2],
    ["rack_mid", 13.2, -19.2],
    ["rack_west", 10.8, -19.2],
    ["mezz_scan", 17.2, -21.2]
  ];
  for (const [label, x, z] of patrolStops) {
    const cl = clearanceAt(x, z);
    assert.ok(cl >= 0.45, `patrol stop ${label} (${x}, ${z}) clearance ${cl.toFixed(2)} m >= 0.45 m`);
  }
  assert.match(proSrc, /local\.dale\.userData\.patrol\s*=/);

  // Walk-out coworkers stationed quietly along Press 3 / main aisle must be collision-free.
  const walkoutSpots = [
    ["walkout_marek", 10.2, -24.6],
    ["walkout_hector", 4.8, -28.5],
    ["walkout_stan", 2.6, -21.8]
  ];
  for (const [label, x, z] of walkoutSpots) {
    const cl = clearanceAt(x, z);
    assert.ok(cl >= 0.45, `walkout coworker ${label} (${x}, ${z}) clearance ${cl.toFixed(2)} m >= 0.45 m`);
  }
  assert.match(proSrc, /function ensureWalkoutCoworkers\(/);
  assert.match(proSrc, /walkoutWatcher/);

  // Press 4 belt brackets have realistic +-1.8 cm lateral & +-4 deg yaw variance and Drive Home syncs red TEMP lamp with E Tap temp gauge.
  assert.match(proSrc, /const latMag = 0\.008 \+ 0\.010 \* u1/);
  assert.match(proSrc, /const yawMag = 0\.032 \+ 0\.038 \* u2/);
  assert.match(proSrc, /const hot = d\.temp >= 0\.64 \|\| d\.t >= 9\.2/);
  assert.match(proSrc, /else if \(hot\)/);
  assert.match(proSrc, /const earlyCue = smoothStep\(8\.2, 9\.4, d\.t\)/);
  assert.match(proSrc, /const earlyWisp = smoothStep\(0\.74, 0\.90, d\.temp\)/);
  assert.match(proSrc, /prologue_dash_temp_halo/);
  assert.match(proSrc, /drive\.steerWheel = node\("steering_wheel"\)/);
});
