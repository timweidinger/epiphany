import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const sim = require("../sim.js");
const world = require("../world_state.js");

// A stand-in for act1_story.js with the same shape: the sim reads only STEP_MAP, canDo, createState and getObjective.
const STEPS = [
  { id: "stub_read", needs: [], min: 2, word: "Inspect", objective: "Check on the car" },
  { id: "engine_on", needs: ["stub_read"], needsFlag: "doorOpen", refuse: "door_down", min: 1, sets: { engineOn: true } },
  { id: "idle_done", needs: ["engine_on"], min: 10 },
  { id: "cool_down", needs: ["idle_done"], min: 60 },
  { id: "walt_order", needs: ["cool_down"], min: 10 },
  { id: "bushing_done", needs: ["walt_order"], min: 150, optional: true, word: "Turn" },
  { id: "box_opened", needs: ["walt_order"], min: 5, word: "Unpack" },
  { id: "fit_to_car", needs: ["box_opened"], min: 40, word: "Install", afterStage: "tested" },
  { id: "box_fetched", needs: [], min: 1, word: "Fetch", afterStage: "tested" },
  { id: "foam_in", needs: ["box_fetched"], min: 2, word: "Pack", afterStage: "tested", handPack: true },
  { id: "valve_boxed", needs: ["foam_in"], min: 2, word: "Pack", afterStage: "tested", handPack: true },
  { id: "card_in", needs: ["valve_boxed"], min: 2, word: "Pack", afterStage: "tested", handPack: true },
  { id: "flaps_closed", needs: ["card_in"], min: 2, word: "Pack", afterStage: "tested", handPack: true },
  { id: "box_taped", needs: ["flaps_closed"], min: 4, word: "Pack", afterStage: "tested", handPack: true },
  { id: "label_on", needs: ["box_taped"], min: 3, word: "Pack", afterStage: "tested", handPack: true }
];
const PACK = ["foam_in", "valve_boxed", "card_in", "flaps_closed", "box_taped", "label_on"];
const STEP_MAP = Object.fromEntries(STEPS.map((x) => [x.id, x]));
globalThis.EPIPHANY_ACT1_STORY = {
  STEPS,
  STEP_MAP,
  createState: () => ({ version: 1, done: {}, order: [], flags: { doorOpen: false }, altIdx: {} }),
  canDo(a, id) {
    const st = STEP_MAP[id];
    if (!st) return { ok: false, reason: "unknown_step" };
    if (a.done[id]) return { ok: false, reason: "already_done" };
    for (const n of st.needs) if (!a.done[n]) return { ok: false, reason: "needs:" + n };
    if (st.needsFlag && !a.flags[st.needsFlag]) return { ok: false, reason: st.refuse };
    return { ok: true };
  },
  getObjective: (a) => (STEPS.find((x) => !a.done[x.id]) || { id: "" }).id
};

function sound(s, label) {
  assert.deepEqual(world.checkInvariants(s), [], "invariants: " + label);
  const loaded = sim.loadState(sim.serializeState(s));
  assert.deepEqual(loaded.repairs, [], "a save loads without repairs: " + label);
  assert.deepEqual(loaded.state, s, "a save loads back identical: " + label);
  return s;
}

function step(s, id) {
  const r = sim.act1Advance(s, id);
  assert.ok(r.ok, id + ": " + r.reason);
  return sound(r.state, id);
}

function clock(s) {
  return world.getClock(s).label;
}

// Saturday to the Thursday delivery, opening the box. bushing: turn the bushing before the parts arrive.
function toPartsOpened(bushing) {
  let s = sound(sim.startDiscovery(sim.createInitialState()).state, "start");
  s = step(s, "stub_read");
  s = sim.act1SetFlag(s, "doorOpen", true);
  s = step(s, "engine_on");
  s = step(s, "idle_done");
  s = step(s, "cool_down");
  s = sound(sim.sleepAndWake(s).state, "night 1");
  s = step(s, "walt_order");
  s = sound(sim.sleepAndWake(s, { wakeMin: 540 }).state, "night 2");
  if (bushing) s = step(s, "bushing_done");
  s = sound(sim.sleepAndWake(s, { until: "parts_delivered" }).state, "the days pass");
  return step(s, "box_opened");
}

function toPacked(bushing) {
  let s = toPartsOpened(bushing);
  for (let i = 1; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;
  s = sim.completeDynoNow(sim.mountOnDyno(s).state).state;
  assert.equal(world.getGarageWorld(s, null).shipBox, "shelf", "the empty box is still flat on the shelf after the test");
  assert.equal(sim.packAndShipPrototype(s).ok, false, "nothing to pack into until the box comes down");
  s = step(s, "box_fetched");
  assert.equal(world.getGarageWorld(s, null).shipBox, "open");
  return sound(sim.packAndShipPrototype(s).state, "packed");
}

test("The discovery starts Saturday 8:10 AM with no machined parts in the garage", () => {
  const s = sound(sim.startDiscovery(sim.createInitialState()).state, "start");
  assert.equal(s.phase, "discovery");
  assert.equal(clock(s), "Saturday | 8:10 AM");
  assert.equal(world.getClock(s).dateLabel, "October 18");
  const w = world.getGarageWorld(s, null);
  assert.equal(w.parts[1], "not_arrived");
  assert.equal(w.nextPartGhost, false);
  assert.equal(w.partsBox, "none");
  const r = sim.installPart(s, 1);
  assert.equal(r.ok, false, "no part can be seated before the parts arrive");
  assert.equal(sim.startDiscovery(s).ok, false, "the story cannot restart over progress");
});

test("Story steps spend time on the one sim clock and obey their order and world rules", () => {
  let s = sim.startDiscovery(sim.createInitialState()).state;
  s = step(s, "stub_read");
  assert.equal(s.clockMin, sim.DISCOVERY_START_MIN + 2);
  assert.equal(sim.act1Advance(s, "stub_read").reason, "already_done");
  assert.equal(sim.act1Advance(s, "idle_done").reason, "needs:engine_on");
  assert.equal(sim.act1Advance(s, "engine_on").reason, "door_down", "no engine run with the garage door down");
  s = sim.act1SetFlag(s, "doorOpen", true);
  s = step(s, "engine_on");
  assert.equal(s.act1.flags.engineOn, true, "a step's world flags are applied");
  s = step(s, "idle_done");
  s = step(s, "cool_down");
  assert.equal(clock(s), "Saturday | 9:23 AM");
  assert.equal(s.act1.clockMin, undefined, "the story keeps no clock of its own");
});

test("Walt's parts arrive Thursday 5:10 PM and are paid on delivery; the bushing takes $120 off", () => {
  let s = toPartsOpened(false);
  assert.equal(s.day, 6);
  assert.equal(sim.getWeekdayName(s.day), "Thursday");
  assert.equal(s.cash, 2400 - 940);
  assert.equal(s.phase, "explore_garage");
  const w = world.getGarageWorld(s, null);
  assert.equal(w.parts[1], "tray");
  assert.equal(w.partsBox, "opened");
  assert.equal(sim.installPart(s, 1, 12).ok, true);

  const b = toPartsOpened(true);
  assert.equal(b.cash, 2400 - 820);
});

test("The parts box cannot be opened before it is delivered, and the clock cannot skip a night that is not there", () => {
  let s = sim.startDiscovery(sim.createInitialState()).state;
  s = sim.act1SetFlag(s, "doorOpen", true);
  for (const id of ["stub_read", "engine_on", "idle_done", "cool_down", "walt_order"]) s = sim.act1Advance(s, id).state;
  assert.equal(sim.act1Advance(s, "box_opened").ok, false);
  assert.equal(sim.sleepAndWake(s, { until: "meridian_call" }).ok, false, "nothing is on the way to Meridian yet");
  const atDelivery = sim.sleepAndWake(s, { until: "parts_delivered" }).state;
  assert.equal(world.getGarageWorld(atDelivery, null).partsBox, "threshold");
  assert.equal(world.getGarageWorld(atDelivery, null).shipBox, "shelf", "the shipping box is in the garage all along, flat on the shelf");
  assert.equal(clock(atDelivery), "Thursday | 5:10 PM");
});

test("Packed Thursday night: picked up Friday, delivered Monday, Meridian calls Tuesday 6:40 AM, Act 1 ends at $1,396", () => {
  let s = toPacked(false);
  assert.equal(s.cash, 1396);
  const sh = s.shipments.find((x) => x.kind === "prototype");
  assert.equal(sim.getWeekdayName(sh.pickupDay), "Friday");
  assert.equal(sim.getWeekdayName(sh.arriveDay), "Monday");
  let w = world.getGarageWorld(s, null);
  assert.equal(w.shipBox, "sealed", "the box waits in the garage until the courier comes");

  s = sound(sim.sleepAndWake(s, { until: "meridian_call" }).state, "until the call");
  assert.equal(s.day, 11);
  assert.equal(clock(s), "Tuesday | 6:40 AM");
  assert.equal(s.phase, "morning_ringing");
  w = world.getGarageWorld(s, null);
  assert.equal(w.shipBox, "gone");
  assert.equal(w.phoneRinging, true);
  assert.equal(s.cash, 1396, "nothing else was charged over the five days");

  s = sim.answerPhone(s).state;
  s = sound(sim.acceptPilotPO(s).state, "signed");
  assert.equal(s.phase, "act1_complete");
  const card = world.getAct1Summary(s);
  const row = (label) => card.rows.find((r) => r.label === label).value;
  assert.equal(row("Cash"), "$1,396 after $940 machined parts and $64 overnight shipping");
  assert.equal(row("Shipped"), "Picked up Friday, delivered to Meridian Auto in Detroit Monday");
  assert.equal(row("Time taken"), "10 days, Saturday to Tuesday");
  assert.match(row("Order signed"), /^Tuesday, 6:50 AM/);
  assert.equal(card.closingLine, "Twelve units. It wasn't much. It was the first order you ever had.");
});

test("Sleeping night by night gives the same world as one long sleep", () => {
  const packed = toPacked(false);
  const long = sim.sleepAndWake(packed, { until: "meridian_call" }).state;
  let s = packed;
  const seen = [];
  while (s.day < 10) {
    s = sound(sim.sleepAndWake(s).state, "night " + s.day);
    seen.push(sim.getWeekdayName(s.day) + " " + world.getGarageWorld(s, null).shipBox + " " + s.phase);
  }
  assert.deepEqual(seen, [
    "Friday sealed sleep_ready",
    "Saturday gone awaiting_call",
    "Sunday gone awaiting_call",
    "Monday gone awaiting_call"
  ], "the box is still in the garage Friday morning and gone after Friday's pickup");
  s = sim.sleepAndWake(s, { until: "meridian_call" }).state;
  assert.deepEqual(s, long);
});

test("Old saves load safely: a pre-discovery save stays on the old story, a damaged discovery save is repaired", () => {
  const legacy = sim.startAct1(sim.createInitialState());
  const l = sim.loadState(sim.serializeState(legacy));
  assert.equal(l.state.act1, undefined);
  assert.equal(sim.installPart(l.state, 1, 12).ok, true, "the old story still assembles at once");

  // Parts seated while the save says the box was never opened: progress wins.
  const bad = JSON.parse(sim.serializeState(toPartsOpened(false)));
  for (let i = 1; i <= 5; i++) bad.installedParts.push(i);
  bad.installedParts = [1, 2, 3, 4, 5];
  bad.act1.done = { stub_read: true };
  bad.act1.order = ["stub_read"];
  const r = sim.loadState(JSON.stringify(bad));
  assert.ok(r.repairs.length > 0);
  assert.equal(r.state.act1.done.box_opened, true);
  assert.equal(r.state.act1.done.walt_order, true, "opening the box implies the order");
  assert.deepEqual(world.checkInvariants(r.state), []);

  // A packed save whose waybill is lost is rebooked from the rules.
  const lost = JSON.parse(sim.serializeState(toPacked(false)));
  const p = lost.shipments.find((x) => x.kind === "prototype");
  delete p.pickupDay;
  delete p.arriveMin;
  const r2 = sim.loadState(JSON.stringify(lost));
  const p2 = r2.state.shipments.find((x) => x.kind === "prototype");
  assert.equal(sim.getWeekdayName(p2.pickupDay), "Friday");
  assert.deepEqual(world.checkInvariants(r2.state), []);
});

test("Daylight follows the clock: dark before dawn, full at midday, dark after dusk", () => {
  const at = (h, m) => world.getLighting({ clockMin: h * 60 + m });
  assert.equal(at(6, 30).daylight, 0);
  assert.equal(at(6, 30).label, "night");
  assert.equal(at(7, 55).label, "dawn");
  assert.ok(at(7, 55).daylight > 0.4 && at(7, 55).daylight < 0.6);
  assert.equal(at(12, 0).daylight, 1);
  assert.equal(at(12, 0).label, "midday");
  assert.ok(at(12, 0).warmth < 0.1 && at(18, 15).warmth > 0.7, "low sun is warm, high sun is not");
  assert.equal(at(23, 30).daylight, 0);
  assert.equal(world.getLighting({ clockMin: 1440 + 60 }).label, "night", "past midnight on the same game day");
});

test("Every Act 1 state names one task word; story steps lead only when their stage is reached", () => {
  const word = (s) => world.getObjective(s).word;
  let s = sim.startDiscovery(sim.createInitialState()).state;
  assert.equal(word(s), "Inspect");
  assert.equal(world.getObjective(s).text, "Check on the car");
  s = toPartsOpened(false);
  assert.equal(word(s), "Assemble", "a story step waiting for the tested valve does not hide assembly");
  for (let i = 1; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;
  assert.equal(word(s), "Test");
  s = sim.completeDynoNow(sim.mountOnDyno(s).state).state;
  assert.equal(word(s), "Install", "after the test the story's car fit comes before packing");
  s = sim.act1Advance(s, "fit_to_car").state;
  assert.equal(word(s), "Fetch", "the box comes down off the shelf before packing");
  s = sim.act1Advance(s, "box_fetched").state;
  assert.equal(word(s), "Pack");
  s = sim.packAndShipPrototype(s).state;
  assert.equal(word(s), "Sleep");
  s = sim.sleepAndWake(s).state;
  s = sim.sleepAndWake(s).state;
  assert.equal(s.phase, "awaiting_call");
  assert.equal(word(s), "Wait");
  s = sim.sleepAndWake(s, { until: "meridian_call" }).state;
  assert.equal(word(s), "Answer");
  s = sim.acceptPilotPO(sim.answerPhone(s).state).state;
  assert.equal(word(s), null, "after Act 1 the garage is free: no task word");
});

test("The shelf box: a packed save that never fetched it is repaired, and a story table without the step keeps the older box", () => {
  const packed = JSON.parse(sim.serializeState(toPacked(false)));
  packed.act1.done.box_fetched = false;
  packed.act1.order = packed.act1.order.filter((id) => id !== "box_fetched");
  const loaded = sim.loadState(JSON.stringify(packed)).state;
  assert.equal(loaded.act1.done.box_fetched, true, "a packed box was fetched");
  assert.deepEqual(world.checkInvariants(loaded), []);

  const row = STEP_MAP.box_fetched;
  delete STEP_MAP.box_fetched;
  try {
    let s = toPartsOpened(false);
    assert.equal(world.getGarageWorld(s, null).shipBox, "none");
    for (let i = 1; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;
    s = sim.completeDynoNow(sim.mountOnDyno(s).state).state;
    assert.equal(world.getGarageWorld(s, null).shipBox, "open");
    assert.equal(sim.packAndShipPrototype(s).ok, true);
  } finally {
    STEP_MAP.box_fetched = row;
  }
});

// The tested valve on the dyno with the empty box down from the shelf, ready to pack.
function toReadyToPack() {
  let s = toPartsOpened(false);
  for (let i = 1; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;
  s = step(sim.completeDynoNow(sim.mountOnDyno(s).state).state, "fit_to_car");
  return step(s, "box_fetched");
}

test("Hand-packing off: the Pack button does every packing step at once and the steps cannot be done by hand", () => {
  let s = toReadyToPack();
  assert.equal(sim.act1Advance(s, "foam_in").reason, "hand_pack_off");
  assert.equal(world.getObjective(s).word, "Pack");
  assert.equal(world.getObjective(s).action, "ship", "the panel's Pack, not a hand step");
  s = sound(sim.packAndShipPrototype(s).state, "packed by button");
  for (const id of PACK) assert.equal(s.act1.done[id], true, id);
  assert.deepEqual(Object.values(world.getGarageWorld(s, null).packing), [true, true, true, true, true, true]);
});

test("Hand-packing on: six steps fill and seal the box, and the last one books the courier like the Pack button", () => {
  sim.setHandPackEnabled(true);
  try {
    const byButton = (() => { sim.setHandPackEnabled(false); const r = sim.packAndShipPrototype(toReadyToPack()).state; sim.setHandPackEnabled(true); return r; })();
    let s = toPartsOpened(false);
    for (let i = 1; i <= 20; i++) s = sim.installPart(s, i, 12.0).state;
    s = sim.mountOnDyno(s).state;
    assert.equal(sim.act1Advance(s, "foam_in").reason, "needs:box_fetched");
    s = step(sim.completeDynoNow(s).state, "fit_to_car");
    s = step(s, "box_fetched");
    assert.equal(sim.packAndShipPrototype(s).reason, "Pack the box by hand.");
    assert.equal(sim.act1Advance(s, "valve_boxed").reason, "needs:foam_in", "the steps go in order");
    const keys = ["foam", "valve", "card", "flapsClosed", "taped", "labeled"];
    for (let i = 0; i < PACK.length; i++) {
      assert.equal(world.getObjective(s).word, "Pack", "before " + PACK[i]);
      s = step(s, PACK[i]);
      const w = world.getGarageWorld(s, null);
      keys.forEach((k, j) => assert.equal(w.packing[k], j <= i, PACK[i] + ": " + k));
      if (PACK[i] === "valve_boxed") {
        assert.equal(w.valveAt, "box", "the valve leaves the dyno for the box");
        assert.equal(w.dynoValve, false);
        assert.equal(w.shipBox, "open");
      }
    }
    assert.equal(world.getGarageWorld(s, null).shipBox, "sealed");
    assert.equal(world.getObjective(s).word, "Sleep");
    assert.equal(s.phase, byButton.phase);
    assert.equal(s.clockMin, byButton.clockMin, "the six steps take as long as the Pack button");
    assert.equal(s.cash, byButton.cash, "the courier is paid once");
    assert.deepEqual(s.shipments, byButton.shipments);
  } finally {
    sim.setHandPackEnabled(false);
  }
});

test("Packing saves are repaired: a sealed box has every step, an unsealed one has no label, nothing is packed before the test", () => {
  const sealed = JSON.parse(sim.serializeState(toPacked(false)));
  for (const id of PACK) delete sealed.act1.done[id];
  let loaded = sim.loadState(JSON.stringify(sealed)).state;
  for (const id of PACK) assert.equal(loaded.act1.done[id], true, id);
  assert.deepEqual(world.checkInvariants(loaded), []);

  const open = JSON.parse(sim.serializeState(toReadyToPack()));
  for (const id of PACK) open.act1.done[id] = true;
  loaded = sim.loadState(JSON.stringify(open)).state;
  assert.equal(loaded.act1.done.label_on, undefined, "the label comes off a box that never sealed");
  assert.equal(loaded.act1.done.box_taped, true, "the rest of the packing stays");
  assert.equal(loaded.dyno.mounted, false, "the boxed valve is off the dyno");
  assert.deepEqual(world.checkInvariants(loaded), []);

  const early = JSON.parse(sim.serializeState(toPartsOpened(false)));
  early.act1.done.foam_in = true;
  loaded = sim.loadState(JSON.stringify(early)).state;
  assert.equal(loaded.act1.done.foam_in, undefined, "no packing before the test passes");
  assert.deepEqual(world.checkInvariants(loaded), []);
});

test("Discovery beats 1-6 visual fixes, living garage props, and HUD reading guards hold with zero em dashes", async () => {
  const fs = await import("node:fs");
  const path = await import("node:path");
  const { fileURLToPath } = await import("node:url");
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
  const disc = fs.readFileSync(path.join(root, "act1_discovery.js"), "utf8");
  const hudSrc = fs.readFileSync(path.join(root, "epiphany_hud.js"), "utf8");

  assert.equal(disc.includes("\u2014"), false, "act1_discovery.js has zero em dashes");
  assert.equal(hudSrc.includes("\u2014"), false, "epiphany_hud.js has zero em dashes");

  // Wall clock moved off the American flag (flag x is 0.46..1.54), ticking at 1 Hz, and wall_chart_1 gated by sketch_done.
  const clockMatch = disc.match(/clock:\s*\[\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\]/);
  assert.ok(clockMatch, "P.clock coordinates must be defined");
  const cx = Number(clockMatch[1]);
  assert.ok(cx < 0.25, "P.clock must sit clear to the left of wall_flag (x < 0.25), got " + cx);
  assert.ok(disc.includes("hSec.rotation.z") && disc.includes("wholeSec"), "wall clock second hand ticks at 1 Hz");
  assert.ok(disc.includes("wall_chart_1") && disc.includes("sketch_done"), "wall_chart_1 hides until sketch_done");

  // HUD hides #controlsCard over held documents and close-ups.
  assert.ok(hudSrc.includes("body.epiReadingDoc #controlsCard"), "epiphany_hud.js hides #controlsCard during held document reading");
  assert.ok(hudSrc.includes("setReadingDoc"), "epiphany_hud.js exposes setReadingDoc");
  assert.ok(disc.includes("syncDocReadClass"), "act1_discovery.js toggles epiReadingDoc on held documents");

  // Paystub matte paper, Beat 4 reservoir framing, Beat 5 key fob blade, Beat 6 UV bias and shimmer dimming, Beat 8 towel lift.
  assert.ok(disc.includes("#dcd6c8"), "paystub uses matte #dcd6c8 paper");
  assert.equal(disc.includes('"coolant_reservoir", "coolant_reservoir_cap"'), false, "coolant_reservoir tank stays visible for Beat 4");
  assert.ok(disc.includes("P.reservoirCap[0] + 0.34"), "Beat 4 RES_STATION frames over the open front-right engine bay");
  assert.ok(disc.includes("bladeTex") && disc.includes("FOB_HOLD = { pos: [0.18, -0.15, -0.44]"), "Beat 5 fob uses brushed blade texture and clean hold distance");
  assert.ok(disc.includes("uvSpot.shadow.normalBias") && disc.includes("syncDarkRoomSprites"), "Beat 6 configures UV shadow bias and dims dark-room shimmer sprites");
  assert.ok(disc.includes("Math.max(0, (dome + fold"), "discarded paper towel rumple is strictly non-negative above cardboard");

  // Pre-drain coolant drip stops on drained, uses realistic non-radioactive wet ethylene-glycol optics, and living garage props are wired defensively.
  assert.ok(disc.includes("if (S.done.drained)") && disc.includes("dripRing"), "pre-drain coolant drips stop when drained and show expanding wet ring");
  assert.ok(disc.includes("puddleAlphaTex") && disc.includes("alphaMap: puddleAlphaTex"), "coolant puddle uses organic radial meniscus alphaMap");
  const puddleBlock = disc.slice(disc.indexOf('name: "act1_coolant_puddle_sheen"'), disc.indexOf('name: "act1_coolant_ripple_outer"'));
  assert.ok(puddleBlock.includes("emissiveIntensity: 0.0"), "coolant puddle sheen has zero radioactive emissive");
  const catchMatch = disc.match(/const targetCatch = \(!S\.done\.drained && inCrouch\) \? ([\d.]+) : 0\.0;/);
  assert.ok(catchMatch && Number(catchMatch[1]) <= 0.03, "dripCatchLight stays subtle so concrete floor never gets a neon streak");
  for (const sym of ["prop_fan_head", "prop_fan_blades", "spinAxis", "oscillateAxis", "baseYawRad", "prop_lamp", "fixture_bench_lamp", "red_tool_chest_drawer_0", "pullAxis", "pullMax", "prop_shop_radio", "Mat_Radio_Dial", "prop_family_photo", "wall_chart_0"]) {
    assert.ok(disc.includes(sym), "living garage prop wired: " + sym);
  }
});

test("Valve-core macro inspection pulls heldFocus immediately across pinching fingertips and brass core", async () => {
  const fs = await import("node:fs");
  const path = await import("node:path");
  const vm = await import("node:vm");
  const { fileURLToPath } = await import("node:url");
  const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
  const disc = fs.readFileSync(path.join(root, "act1_discovery.js"), "utf8");
  const sandbox = { window: { EPIPHANY_ACT1_STORY: {}, EPIPHANY_SIM: {} } };
  vm.runInNewContext(disc, sandbox);
  const computeHeldFocus = sandbox.window.EPIPHANY_ACT1 && sandbox.window.EPIPHANY_ACT1.computeHeldFocus;
  assert.equal(typeof computeHeldFocus, "function", "EPIPHANY_ACT1.computeHeldFocus exported");

  assert.equal(computeHeldFocus(null), 0);
  assert.equal(computeHeldFocus({ id: "saw", k: 1, pose: { pos: [0.18, -0.15, -0.5], read: false } }), 0);

  // Valve-core macro pulls focus immediately (even at k=0) and centers across fingertips + brass barrel (~0.2935 m).
  const coreFocusStart = computeHeldFocus({ id: "core", k: 0, pose: { pos: [0.01, -0.028, -0.30], read: true } });
  const coreFocusSteady = computeHeldFocus({ id: "core", k: 1, pose: { pos: [0.01, -0.028, -0.30], read: true } });
  assert.equal(coreFocusStart, coreFocusSteady, "valve-core focus engages immediately without k<0.6 delay");
  assert.ok(coreFocusSteady >= 0.28 && coreFocusSteady < 0.30, `valve-core focus spans fingertips and barrel (got ${coreFocusSteady})`);

  // Other held documents still gate briefly before lifting into focus.
  assert.equal(computeHeldFocus({ id: "stub", k: 0.1, pose: { pos: [0.02, -0.04, -0.32], read: true } }), 0);
  const stubFocus = computeHeldFocus({ id: "stub", k: 0.5, pose: { pos: [0.02, -0.04, -0.32], read: true } });
  assert.ok(Math.abs(stubFocus - Math.hypot(0.02, -0.04, -0.32)) < 1e-4, "pay stub focus matches hold distance");
});
