/* Epiphany: World State. One source of truth for what exists in the world and what the UI says about it.
 * Every function here is a pure read of the sim state (sim.js owns all state changes and the clock).
 * The 3D scenes and the HUD call these functions and render the result; they keep no presence flags of their own.
 * UMD compatible for both Browser and Node unit tests.
 */
(function (root, factory) {
  const sim = typeof module === "object" && module.exports ? require("./sim.js") : null;
  const api = factory(root, sim);
  if (typeof module === "object" && module.exports) module.exports = api;
  root.EPIPHANY_WORLD = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (root, nodeSim) {
  "use strict";

  function getSim() { return nodeSim || root.EPIPHANY_SIM; }

  const PROTOTYPE_STAGES = ["parts_on_bench", "assembling", "assembled", "on_dyno", "tested", "packed", "in_transit", "delivered"];

  function getPrototypeStage(state) {
    return getSim().getPrototypeStage(state);
  }

  // Where every state-driven garage object is right now. Each thing is in exactly one place.
  // view.cameraMode "workbench" brings the valve from the dyno rig back to the bench for inspection.
  function getGarageWorld(state, view) {
    const SIM = getSim();
    const stage = getPrototypeStage(state);
    const atBench = !!(view && view.cameraMode === "workbench");
    const total = SIM.BOM_PARTS.length;
    const installed = state.installedParts.length;
    const inGarage = stage !== "packed" && stage !== "in_transit" && stage !== "delivered";
    const onRig = stage === "on_dyno" || stage === "tested";

    // The prototype valve: bench, dyno rig, sealed box, or gone with the courier.
    const done = state.act1 && state.act1.done ? state.act1.done : {};
    let valveAt = "bench";
    if (stage === "packed") valveAt = "box";
    else if (!inGarage) valveAt = "gone";
    else if (done.valve_boxed) valveAt = "box";
    else if (onRig && !atBench) valveAt = "dyno";

    // After the prototype leaves, the bench shows a production unit only while one is in stock.
    const stockUnitOnBench = !inGarage && atBench && state.finishedUnits > 0;

    // A part is either loose in its tray slot or seated in the valve (which is wherever valveAt says). In the
    // discovery story the machined parts do not exist in the garage until the delivered box is opened.
    const discovery = !!state.act1;
    const boxOpened = !!state.act1 && !!(state.act1.done && state.act1.done[SIM.ACT1_STEP_BOX_OPENED]);
    const partsHere = !discovery || boxOpened;
    const parts = {};
    for (let i = 1; i <= total; i++) {
      parts[i] = i <= installed ? "assembly" : (partsHere ? "tray" : "not_arrived");
    }
    const partsOrder = discovery ? (state.shipments || []).find(function (x) { return x.kind === "machined_parts"; }) : null;

    const boxGone = stage === "in_transit" || stage === "delivered";
    const sealed = stage === "packed" || boxGone;
    // In the discovery story the empty shipping box lies flattened on the shelf until the player fetches it
    // (beat 37). A story table without that step keeps it out of the garage until there is a tested unit.
    const fetchStep = SIM.needsBoxFetch(state);
    const onShelf = fetchStep && !state.act1.done[SIM.ACT1_STEP_BOX_FETCHED];
    const boxNotYet = !fetchStep && discovery && (stage === "parts_on_bench" || stage === "assembling" || stage === "assembled" || stage === "on_dyno");
    return {
      prototypeStage: stage,
      parts: parts,
      valveAt: valveAt,
      benchValve: valveAt === "bench" || stockUnitOnBench,
      dynoValve: valveAt === "dyno",
      boxValve: valveAt === "box",
      shipBox: boxGone ? "gone" : stage === "packed" ? "sealed" : onShelf ? "shelf" : boxNotYet ? "none" : "open",
      // What is in or on the shipping box. A sealed box has everything, however it was packed.
      packing: {
        foam: sealed || !!done.foam_in,
        valve: sealed || !!done.valve_boxed,
        card: sealed || !!done.card_in,
        flapsClosed: sealed || !!done.flaps_closed,
        taped: sealed || !!done.box_taped,
        labeled: sealed || !!done.label_on
      },
      courierReceipt: boxGone,
      nextPartGhost: partsHere && inGarage && installed < total,
      // The supplier's box: "none" until delivered, "threshold" where the driver left it, "opened" on the bench.
      partsBox: !partsOrder || partsOrder.status !== "delivered" ? "none" : (boxOpened ? "opened" : "threshold"),
      phoneRinging: state.phase === "morning_ringing",
      phoneOffHook: state.phase === "phone_call",
      daylight: state.timeOfDay !== "night",
      finishedUnits: state.finishedUnits,
      rawKits: state.rawKits
    };
  }

  function getClock(state) {
    const SIM = getSim();
    const clockMin = typeof state.clockMin === "number" ? state.clockMin : SIM.DAY_START_MIN;
    const tod = SIM.timeOfDayFromClock(clockMin);
    const time = SIM.formatClock(clockMin);
    const date = SIM.getCalendarDate(state.day);
    return {
      day: state.day,
      weekday: date.weekday,
      dateLabel: date.label,
      clockMin: clockMin,
      timeOfDay: tod,
      timeOfDayLabel: tod === "morning" ? "Morning" : tod === "day" ? "Afternoon" : "Night",
      timeLabel: time,
      // The discovery story runs on a real week; the older Act 1 counts days.
      label: (state.act1 || state.phase === "prologue" ? date.weekday : "Day " + state.day) + " | " + time
    };
  }

  // Daylight from the clock, for lighting that follows time instead of switching at wake-up. Sun times are
  // for the Detroit area in late October: sunrise about 7:55 AM, sunset about 6:45 PM, 30 minutes of twilight.
  // daylight: 0 at night to 1 in full day. warmth: 1 at sunrise and sunset, 0 at midday (color of the light).
  const SUNRISE_MIN = 475;
  const SUNSET_MIN = 1125;
  const TWILIGHT_MIN = 30;
  function getLighting(state) {
    const SIM = getSim();
    const raw = typeof state.clockMin === "number" ? state.clockMin : SIM.DAY_START_MIN;
    const m = ((Math.round(raw) % 1440) + 1440) % 1440;
    const ramp = function (x) { const t = Math.max(0, Math.min(1, x)); return t * t * (3 - 2 * t); };
    const daylight = Math.min(ramp((m - (SUNRISE_MIN - TWILIGHT_MIN)) / (2 * TWILIGHT_MIN)), ramp(((SUNSET_MIN + TWILIGHT_MIN) - m) / (2 * TWILIGHT_MIN)));
    const noon = (SUNRISE_MIN + SUNSET_MIN) / 2;
    const fromNoon = Math.min(1, Math.abs(m - noon) / ((SUNSET_MIN - SUNRISE_MIN) / 2));
    const warmth = daylight > 0 ? fromNoon * fromNoon : 0;
    let label = "night";
    if (daylight > 0 && daylight < 1) label = m < noon ? "dawn" : "dusk";
    else if (daylight >= 1) label = m < 690 ? "morning" : m < 900 ? "midday" : "afternoon";
    return { daylight: Number(daylight.toFixed(3)), warmth: Number(warmth.toFixed(3)), label: label };
  }

  // Open purchase-order deadlines, soonest first.
  function getDeadlines(state) {
    const SIM = getSim();
    const c = state.activeContract;
    if (!c) return [];
    const daysLeft = c.dueDay - state.day;
    const open = c.qty - c.shipped;
    let status = "ok";
    let text;
    if (c.late) {
      status = "late";
      const graceLeft = c.finalDay - state.day;
      text = "Late: " + open + " units still owed. Canceled " + (graceLeft <= 0 ? "tomorrow" : "after Day " + c.finalDay) + " if not delivered.";
    } else if (daysLeft <= 0) {
      status = "due_today";
      text = open + " units due today.";
    } else {
      if (daysLeft <= SIM.DEADLINE_WARNING_DAYS) status = "warning";
      text = open + " units due in " + daysLeft + (daysLeft === 1 ? " day" : " days") + " (Day " + c.dueDay + ").";
    }
    return [{
      id: c.id,
      label: c.title,
      customer: c.customer,
      done: c.shipped,
      total: c.qty,
      dueDay: c.dueDay,
      finalDay: c.late ? c.finalDay : null,
      daysLeft: daysLeft,
      status: status,
      text: text
    }];
  }

  // Everything packed or on a truck, plus what arrived this morning.
  function getInTransit(state) {
    const out = [];
    const ships = state.shipments || [];
    for (let i = 0; i < ships.length; i++) {
      const sh = ships[i];
      if (sh.status === "delivered" && sh.arriveDay !== state.day) continue;
      const SIM = getSim();
      const timed = Number.isFinite(sh.arriveMin);
      const when = function (d, m) { return SIM.getWeekdayName(d) + " " + SIM.formatClock(m); };
      out.push({
        id: sh.id,
        kind: sh.kind,
        label: sh.label,
        qty: sh.qty,
        status: sh.status,
        departDay: sh.departDay,
        arriveDay: sh.arriveDay,
        text: timed
          ? (sh.status === "awaiting_pickup"
            ? "Packed. Courier pickup " + when(sh.pickupDay, sh.pickupMin) + "; delivery " + when(sh.arriveDay, sh.arriveMin) + "."
            : sh.status === "in_transit"
              ? "On the way. Arrives " + when(sh.arriveDay, sh.arriveMin) + "."
              : "Delivered " + when(sh.arriveDay, sh.arriveMin) + ".")
          : sh.status === "awaiting_pickup"
            ? "Packed. The courier collects it tonight; it arrives tomorrow morning."
            : sh.status === "in_transit"
              ? "On the truck. Arrives the morning of Day " + sh.arriveDay + "."
              : "Delivered this morning."
      });
    }
    return out;
  }

  // The discovery story's current hand step, if it is the thing to do now: the first undone, non-optional step
  // in the story table whose afterStage (a prototype stage it waits for) has been reached. Null when the sim's
  // own next action (assemble, test, pack, sleep, answer) comes first.
  function getStoryStep(state) {
    const story = root.EPIPHANY_ACT1_STORY;
    if (!story || !state.act1 || !Array.isArray(story.STEPS)) return null;
    const done = state.act1.done || {};
    const handPack = getSim().isHandPackEnabled();
    const st = story.STEPS.find(function (x) { return !done[x.id] && !x.optional && (handPack || !x.handPack); });
    if (!st) return null;
    if (st.afterStage && PROTOTYPE_STAGES.indexOf(getPrototypeStage(state)) < PROTOTYPE_STAGES.indexOf(st.afterStage)) return null;
    return st;
  }

  // The current task. text: the full objective; action: what it opens; word: one always-visible verb for it.
  function getObjective(state) {
    const SIM = getSim();
    const stage = getPrototypeStage(state);
    const p = state.phase;
    if (p === "manufacturing") {
      const c = state.activeContract;
      if (!c) return { text: "Sign your next OEM contract, hire staff, or expand to Stage 2 in Factory [Tab].", action: "console", word: "Sell" };
      const d = getDeadlines(state)[0];
      return { text: "Build and ship " + c.shipped + "/" + c.qty + " units for " + c.customer + ". " + d.text + " (Open Factory [Tab].)", action: "console", word: "Ship" };
    }
    if (p === "act1_complete") {
      return { text: "Act 1 complete: Meridian Auto signed the 12-unit pilot order. The garage is yours to keep tinkering in.", action: "ending", word: null };
    }
    if (p === "awaiting_call") {
      return { text: "The prototype is with Meridian Auto. Wait for their call.", action: "sleep", word: "Wait" };
    }
    if (p === "morning_ringing" || p === "phone_call") {
      return { text: "The cream wall phone is ringing! Answer the call from Meridian Auto (Detroit).", action: "phone", word: "Answer" };
    }
    if (p === "prologue") {
      const ph = SIM.getProloguePhase(state);
      return { text: ph ? ph.text : "", action: "prologue", word: ph ? ph.word : null };
    }
    const storyStep = getStoryStep(state);
    if (storyStep) return { text: storyStep.objective || "", action: "story", word: storyStep.word || null };
    if (p === "discovery") return { text: "", action: "story", word: null };
    if (stage === "packed" && state.act1) {
      return { text: "The box is packed for Meridian. Get some sleep.", action: "sleep", word: "Sleep" };
    }
    if (stage === "packed") {
      return { text: "Box taped and labeled. Walk to the East house door and sleep: the courier collects it overnight.", action: "sleep", word: "Sleep" };
    }
    if (stage === "tested") {
      return { text: "Eureka! Pack ThermoLock-82 into the shipping box for Meridian Auto (Detroit).", action: "ship", word: "Pack" };
    }
    if (stage === "assembled" || stage === "on_dyno") {
      return { text: "Mount ThermoLock-82 on the benchtop coolant dyno and run the thermal cycle.", action: "dyno", word: "Test" };
    }
    if (p === "title") return { text: "Explore your garage or step up to the oak workbench.", action: "workbench", word: "Assemble" };
    return { text: "Hand-assemble ThermoLock-82 on the workbench (" + state.installedParts.length + "/" + SIM.BOM_PARTS.length + " parts).", action: "workbench", word: "Assemble" };
  }

  // The prologue for the scene that loads: which space the player is in (plant_lot, plant_entrance, plant_floor,
  // car, or garage outside the prologue), the anchor a resumed save starts at and whether that start is seated,
  // the current phase and its place in the list. Outside the prologue the space is always the garage.
  function getPrologueView(state) {
    const SIM = getSim();
    const ph = SIM.getProloguePhase(state);
    if (!ph) return { active: false, space: "garage", phase: null, index: -1, total: SIM.PROLOGUE_PHASES.length, startAt: null, seated: false, flags: state.prologue ? state.prologue.flags || {} : {} };
    return { active: true, space: ph.space, phase: ph.id, index: ph.index, total: SIM.PROLOGUE_PHASES.length, startAt: ph.startAt, seated: !!ph.seated, flags: state.prologue.flags };
  }

  function getProgress(state) {
    const SIM = getSim();
    const c = state.activeContract;
    if (c) return { label: "Units shipped", done: c.shipped, total: c.qty };
    if (state.phase === "discovery" || state.phase === "prologue") return null;
    if (state.phase !== "manufacturing" && state.installedParts.length < SIM.BOM_PARTS.length) {
      return { label: "Parts seated", done: state.installedParts.length, total: SIM.BOM_PARTS.length };
    }
    return null;
  }

  // Read-only model for the HUD. The HUD decides how to draw it; it must not derive any of this itself.
  function getHudModel(state) {
    return {
      clock: getClock(state),
      objective: getObjective(state),
      progress: getProgress(state),
      deadlines: getDeadlines(state),
      inTransit: getInTransit(state),
      stock: { rawKits: state.rawKits, finishedUnits: state.finishedUnits, workHoursLeft: state.workHoursLeft },
      cash: state.cash
    };
  }

  // Shown once when a saved game is loaded. Game time never moves while the game is closed.
  function getRecap(state) {
    const hud = getHudModel(state);
    const lines = [];
    lines.push(hud.clock.label + ". The game clock stood still while you were away.");
    lines.push("Now: " + hud.objective.text);
    for (let i = 0; i < hud.deadlines.length; i++) {
      const d = hud.deadlines[i];
      lines.push("Deadline: " + d.customer + ", " + d.done + "/" + d.total + " shipped. " + d.text);
    }
    for (let i = 0; i < hud.inTransit.length; i++) {
      lines.push("Shipment: " + hud.inTransit[i].label + ". " + hud.inTransit[i].text);
    }
    if (state.phase === "manufacturing") {
      lines.push("On hand: " + state.finishedUnits + " finished units, " + state.rawKits + " kits, $" + Math.round(state.cash).toLocaleString("en-US") + " cash.");
    }
    return { title: "Where you left off", lines: lines };
  }

  // Whether an action is valid right now, and why not. The sim functions are pure, so this dry-runs the
  // real rule instead of repeating it: a button can never disagree with what the click would do.
  function getActionAvailability(state, action, arg) {
    const SIM = getSim();
    const run = {
      mount_dyno: function () { return SIM.mountOnDyno(state); },
      start_dyno: function () { return SIM.startDynoCycle(state); },
      pack_prototype: function () { return SIM.packAndShipPrototype(state); },
      sleep: function () { return SIM.sleepAndWake(state); },
      answer_phone: function () { return SIM.answerPhone(state); },
      accept_pilot_po: function () { return SIM.acceptPilotPO(state); },
      order_kits: function () { return SIM.orderKits(state, arg || 1); },
      build_precision: function () { return SIM.buildHandsOnPrecisionUnit(state); },
      build_batch: function () { return SIM.buildBenchBatch(state, arg || 1); },
      ship_batch: function () { return SIM.shipFinishedBatch(state, arg); }
    }[action];
    if (!run) return { ok: false, reason: "Unknown action." };
    const res = run();
    return { ok: !!res.ok, reason: res.ok ? "" : (res.reason || "Not available right now.") };
  }

  // Text and button for the workbench card once all 20 parts are seated.
  function getBenchCard(state) {
    const stage = getPrototypeStage(state);
    if (stage === "assembled") return { title: "Assembly Verified Ready for Thermal Dyno", next: "Press [X] for Exploded 3D CAD or Mount on Coolant Dyno", button: "Mount on Thermal Dyno Rig", action: "dyno", enabled: true };
    if (stage === "on_dyno") return { title: "Mounted on the Coolant Dyno", next: "Run the thermal cycle on the dyno rig", button: "Open Thermal Dyno Rig", action: "dyno", enabled: true };
    if (stage === "tested") return { title: "82C Actuation Verified", next: "Pack the prototype for Meridian Auto (Detroit)", button: "Move to Shipping Box", action: "ship", enabled: true };
    if (stage === "packed") return { title: "Prototype Sealed in the Shipping Box", next: "Sleep: the courier collects the box overnight", button: "Packed for Overnight Courier", action: "ship", enabled: false };
    if (state.finishedUnits > 0) return { title: "Production Unit from Stock (" + state.finishedUnits + " on hand)", next: "The prototype is with Meridian Auto. This is a finished production unit.", button: "Open Factory Console", action: "console", enabled: true };
    if (state.phase !== "manufacturing") return { title: "Prototype Delivered to Meridian Auto", next: "The prototype is in Detroit. The bench is clear.", button: "Prototype Delivered", action: "ship", enabled: false };
    return { title: "Prototype Delivered to Meridian Auto", next: "No valve on the bench. Build production units in the Factory console [Tab].", button: "Open Factory Console", action: "console", enabled: true };
  }

  const NBSP = "\u00A0";

  // Collapse identical flange-bolt torques into a clean "3x M6 flange bolts at 12.0 N·m" phrase while
  // listing each measured value when bolts differ, using non-breaking spaces so units never wrap mid-token.
  function formatBoltTorqueSummary(torqueResults) {
    const map = torqueResults || {};
    const keys = Object.keys(map).sort(function (a, b) { return Number(a) - Number(b); });
    const vals = [];
    for (let i = 0; i < keys.length; i++) {
      const n = Number(map[keys[i]]);
      if (Number.isFinite(n)) vals.push(n.toFixed(1));
    }
    if (!vals.length) return "";
    const noun = vals.length === 1 ? "M6 flange bolt" : "M6 flange bolts";
    const allSame = vals.every(function (v) { return v === vals[0]; });
    if (allSame) return vals.length + "x " + noun + " at " + vals[0] + NBSP + "N\u00B7m";
    return vals.length + "x " + noun + " at " + vals.map(function (v) { return v + NBSP + "N\u00B7m"; }).join(", ");
  }

  function formatDynoResultSummary(dyno) {
    const d = dyno || {};
    return "Opened at 82.0" + NBSP + "\u00B0C, " + Number(d.strokeMm).toFixed(1) + NBSP + "mm stroke, " + Number(d.leakSccm).toFixed(1) + NBSP + "sccm leak";
  }

  // What the player did in Act 1, for the ending card. Null until the pilot order is signed.
  function getAct1Summary(state) {
    const o = state.pilotOrder;
    if (!o) return null;
    const d = state.dyno;
    const boltSummary = formatBoltTorqueSummary(state.torqueResults);
    if (state.act1) return getDiscoverySummary(state, o, boltSummary);
    return {
      title: "Act 1 Complete",
      subtitle: "The Garage Prototype",
      closingLine: "One valve, twenty parts, one night at the bench, and a purchase order with your name on it. The garage is quiet again, but it will not stay that way.",
      rows: [
        { label: "Built", value: state.installedParts.length + " of " + getSim().BOM_PARTS.length + " parts seated by hand" + (boltSummary ? ", " + boltSummary : "") },
        { label: "Dyno result", value: formatDynoResultSummary(d) },
        { label: "Shipped", value: "Sealed, collected overnight, delivered to Meridian Auto in Detroit" },
        { label: "Order signed", value: "Day " + o.signedDay + ", " + getSim().formatClock(o.signedClockMin) + ": " + o.qty + " pilot units at $" + o.unitPrice + " each ($" + (o.qty * o.unitPrice).toLocaleString("en-US") + ")" },
        { label: "Time taken", value: o.signedDay === 2 ? "One night and a morning" : (o.signedDay - 1) + " nights" }
      ],
      nextCard: "Act 2 is in production."
    };
  }

  // The ending card for the discovery story: from a leak on Saturday to a purchase order eleven days later.
  function getDiscoverySummary(state, o, boltSummary) {
    const SIM = getSim();
    const d = state.dyno;
    const proto = (state.shipments || []).find(function (x) { return x.kind === "prototype"; });
    const parts = (state.shipments || []).find(function (x) { return x.kind === "machined_parts"; });
    const usd = function (v) { return "$" + Math.round(v).toLocaleString("en-US"); };
    const spent = [];
    if (parts && parts.paidUsd) spent.push(usd(parts.paidUsd) + " machined parts");
    if (proto) spent.push(usd(SIM.COURIER_OVERNIGHT_USD) + " overnight shipping");
    const days = o.signedDay - 1;
    return {
      title: "Act 1 Complete",
      subtitle: "The Discovery",
      closingLine: "Twelve units. It wasn't much. It was the first order you ever had.",
      rows: [
        { label: "Built", value: state.installedParts.length + " of " + SIM.BOM_PARTS.length + " parts seated by hand" + (boltSummary ? ", " + boltSummary : "") },
        { label: "Dyno result", value: formatDynoResultSummary(d) },
        { label: "Shipped", value: proto ? "Picked up " + SIM.getWeekdayName(proto.pickupDay) + ", delivered to Meridian Auto in Detroit " + SIM.getWeekdayName(proto.arriveDay) : "Delivered to Meridian Auto in Detroit" },
        { label: "Order signed", value: SIM.getWeekdayName(o.signedDay) + ", " + SIM.formatClock(o.signedClockMin) + ": " + o.qty + " pilot units at $" + o.unitPrice + " each ($" + (o.qty * o.unitPrice).toLocaleString("en-US") + ")" },
        { label: "Cash", value: usd(state.cash) + (spent.length ? " after " + spent.join(" and ") : "") },
        { label: "Time taken", value: days + (days === 1 ? " day" : " days") + ", " + SIM.getWeekdayName(1) + " to " + SIM.getWeekdayName(o.signedDay) }
      ],
      nextCard: "Act 2 is in production."
    };
  }

  // Returns a list of broken invariants (empty when the state is sound).
  function checkInvariants(state) {
    const SIM = getSim();
    const bad = [];
    const s = state;
    const rank = SIM.PHASE_RANK[s.phase];
    if (rank === undefined) bad.push("Unknown phase " + s.phase + ".");
    for (let i = 0; i < s.installedParts.length; i++) {
      if (s.installedParts[i] !== i + 1) { bad.push("Installed parts are not the sequence 1..n."); break; }
    }
    const n = s.installedParts.length;
    if (n > SIM.BOM_PARTS.length) bad.push("More parts installed than the valve has.");
    if ((s.dyno.mounted || s.dyno.running || s.dyno.completed) && n < SIM.BOM_PARTS.length) bad.push("Dyno used before the assembly was complete.");
    if (s.dyno.running && s.dyno.completed) bad.push("Dyno is both running and completed.");
    if (s.packedPrototype && !s.dyno.completed) bad.push("Prototype packed before passing the dyno.");
    if (s.shippedPrototype && !s.packedPrototype) bad.push("Prototype shipped without being packed.");
    if (s.dyno.mounted && s.packedPrototype) bad.push("Prototype is on the dyno and in the box at once.");
    if (rank >= 5 && !s.shippedPrototype) bad.push("The phone rang before the prototype shipped.");
    if (rank < 4 && s.packedPrototype) bad.push("Prototype is packed but the phase says it is not.");
    if (rank === 4 && s.shippedPrototype) bad.push("Prototype left the garage before the founder slept.");
    if (s.phase === "awaiting_call" && !s.shippedPrototype) bad.push("Waiting for the call while the prototype is still in the garage.");
    if (s.phase === "discovery" && !s.act1) bad.push("Discovery phase without discovery progress.");
    if (s.phase === "prologue") {
      const ph = SIM.getProloguePhase(s);
      if (!ph) bad.push("Prologue phase without a known prologue scene.");
      if (s.day !== SIM.PROLOGUE_DAY) bad.push("The prologue runs only on the Friday before Day 1.");
      if (ph && (s.clockMin < ph.at || s.clockMin > ph.at + ph.min)) bad.push("The clock is outside the current prologue scene.");
      if (s.act1 || n > 0 || s.dyno.mounted || s.dyno.completed) bad.push("Garage progress exists during the prologue.");
    } else {
      if (s.day < 1) bad.push("Only the prologue runs before Day 1.");
      if (s.prologue && s.prologue.phase !== "done") bad.push("An unfinished prologue outside the prologue phase.");
    }
    if (s.act1) {
      const opened = !!(s.act1.done && s.act1.done[SIM.ACT1_STEP_BOX_OPENED]);
      if (n > 0 && !opened) bad.push("Parts were seated before the machined parts arrived.");
      if (s.phase === "discovery" && opened) bad.push("Still in discovery after the parts box was opened.");
      const po = (s.shipments || []).filter(function (x) { return x.kind === "machined_parts"; });
      const ordered = !!(s.act1.done && s.act1.done[SIM.ACT1_STEP_ORDER_PARTS]);
      if (po.length !== (ordered ? 1 : 0)) bad.push("The machined parts must have exactly one order record once ordered, none before.");
      if (opened && po.length && po[0].status !== "delivered") bad.push("The parts box is open but the parts were never delivered.");
    }

    const protoShips = (s.shipments || []).filter(function (x) { return x.kind === "prototype"; });
    if (protoShips.length !== (s.packedPrototype ? 1 : 0)) bad.push("Prototype must have exactly one shipment record once packed, none before.");
    if (protoShips.length === 1) {
      const waiting = protoShips[0].status === "awaiting_pickup";
      if (waiting === !!s.shippedPrototype) bad.push("Prototype shipment status disagrees with the shipped flag.");
    }
    const ids = {};
    (s.shipments || []).forEach(function (x) {
      if (ids[x.id]) bad.push("Duplicate shipment id " + x.id + ".");
      ids[x.id] = true;
      const nowAt = (s.day - 1) * 1440 + s.clockMin;
      if (Number.isFinite(x.arriveMin)) {
        if (x.status !== "delivered" && nowAt >= (x.arriveDay - 1) * 1440 + x.arriveMin) bad.push("Shipment " + x.id + " is overdue but not delivered.");
        if (x.status === "awaiting_pickup" && nowAt >= (x.pickupDay - 1) * 1440 + x.pickupMin) bad.push("Shipment " + x.id + " missed its pickup.");
      } else if (x.status === "in_transit" && !(x.arriveDay > s.day)) bad.push("Shipment " + x.id + " is overdue but not delivered.");
    });

    const w = getGarageWorld(s, null);
    const places = (w.benchValve ? 1 : 0) + (w.dynoValve ? 1 : 0) + (w.boxValve ? 1 : 0);
    if (places > 1) bad.push("The prototype is shown in more than one place.");
    if (s.packedPrototype && SIM.needsBoxFetch(s) && !s.act1.done[SIM.ACT1_STEP_BOX_FETCHED]) bad.push("The prototype is packed in a box that is still on the shelf.");
    if (w.valveAt === "gone" && (w.shipBox !== "gone" || w.boxValve)) bad.push("The shipped prototype or its box is still in the garage.");
    if (SIM.hasPackSteps(s)) {
      const d = s.act1.done || {};
      const stage = getPrototypeStage(s);
      const packed = stage === "packed" || stage === "in_transit" || stage === "delivered";
      if (packed && SIM.ACT1_PACK_STEPS.some(function (id) { return !d[id]; })) bad.push("A sealed box is missing a packing step.");
      if (!packed && d.label_on) bad.push("The box is labeled but not sealed.");
      if (stage !== "tested" && !packed && SIM.ACT1_PACK_STEPS.some(function (id) { return d[id]; })) bad.push("Packing started before the test passed.");
      if (d.valve_boxed && s.dyno.mounted) bad.push("The boxed valve is still on the dyno.");
    }

    ["rawKits", "finishedUnits", "totalBuilt", "totalShipped", "totalScrap"].forEach(function (k) {
      if (!(Number.isInteger(s[k]) && s[k] >= 0)) bad.push(k + " must be a whole number, zero or more.");
    });
    if (s.totalBuilt - s.totalShipped !== s.finishedUnits) bad.push("Built minus shipped must equal stock on hand.");
    if (s.workHoursLeft < 0) bad.push("Work hours left is negative.");
    const c = s.activeContract;
    if (s.phase === "act1_complete" && (c || !s.pilotOrder)) bad.push("A finished Act 1 has a signed pilot order and no running order clock.");
    if (c) {
      if (rank < 6) bad.push("A contract is active before the pilot call.");
      if (!(c.shipped >= 0 && c.shipped < c.qty)) bad.push("Active contract shipped count is outside 0..qty-1.");
    }
    const invIds = {};
    (s.receivables || []).forEach(function (r) {
      if (invIds[r.id]) bad.push("Duplicate invoice id " + r.id + ".");
      invIds[r.id] = true;
    });
    return bad;
  }

  return {
    PROTOTYPE_STAGES: PROTOTYPE_STAGES,
    getPrototypeStage: getPrototypeStage,
    getGarageWorld: getGarageWorld,
    getClock: getClock,
    getLighting: getLighting,
    getDeadlines: getDeadlines,
    getInTransit: getInTransit,
    getObjective: getObjective,
    getStoryStep: getStoryStep,
    getProgress: getProgress,
    getPrologueView: getPrologueView,
    getHudModel: getHudModel,
    getRecap: getRecap,
    getActionAvailability: getActionAvailability,
    getBenchCard: getBenchCard,
    getAct1Summary: getAct1Summary,
    checkInvariants: checkInvariants
  };
});
