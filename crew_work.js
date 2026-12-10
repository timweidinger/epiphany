/* Epiphany: Garage Crew Work Loop (pure simulation, no rendering).
 * Hired workers build ThermoLock-82 units one task at a time on the game clock.
 * Every task has a start and end minute, so the result depends only on the state and the
 * target time: advancing in one jump or in many small steps gives the same counts.
 * UMD compatible for both Browser and Node unit tests.
 */
(function (root, factory) {
  const simRef = (typeof module === "object" && module.exports) ? require("./sim.js") : root.EPIPHANY_SIM;
  const api = factory(simRef);
  if (typeof module === "object" && module.exports) module.exports = api;
  root.EPIPHANY_CREW_WORK = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (SIM) {
  "use strict";

  const DAY_MIN = 1440;
  const SHIFT_START_MIN = 7 * 60;
  const SHIFT_END_MIN = 15 * 60 + 30;
  const LAST_SAME_DAY_START_MIN = 14 * 60;
  const BREAKS = [
    { at: 9 * 60 + 30, minutes: 10, paid: true, kind: "break" },
    { at: 11 * 60 + 30, minutes: 30, paid: false, kind: "lunch" },
    { at: 13 * 60 + 45, minutes: 10, paid: true, kind: "break" }
  ];
  const CYCLE_MIN_AT_1_UPH = 162;
  const BASE_DYNO_CATCH = 0.8;
  const KIT_WAIT_MIN = 5;
  const MAX_STOCK_RECORDS = 60;

  // 1 game minute per real second is the reference clock rate: at that rate walking looks natural.
  const REF_GAME_MIN_PER_REAL_SEC = 1;
  const WALK_M_PER_GAME_MIN = 1.2;

  // Garage floor plan shared by the simulation (walk times) and the 3D view (walk paths). Meters, world x/z.
  const LAYOUT = {
    tableY: 0.764,
    standBack: 0.42,
    stations: {
      prep_deburr: { x: 1.85, z: -0.95, rotY: -Math.PI * 0.5 },
      manual_assembly: { x: 1.85, z: 0.72, rotY: -Math.PI * 0.5 },
      leak_dyno_qc: { x: 0.42, z: 0.58, rotY: Math.PI * 0.5 },
      pack_ship: { x: 0.48, z: 2.05, rotY: Math.PI }
    },
    points: {
      door: [2.95, 1.25], outside: [3.95, 1.25],
      rack: [2.64, 2.85], fg: [2.64, 2.1], dyno: [-0.57, -1.72],
      e1: [2.6, -1.72], e2: [2.6, 1.25], m1: [1.15, -1.72], m2: [1.15, 1.4], m3: [1.15, 2.3],
      w1: [-0.1, -0.6], p1: [1.15, 2.6]
    },
    edges: [
      ["outside", "door"], ["door", "e2"], ["e1", "e2"], ["e2", "fg"], ["fg", "rack"], ["fg", "m3"], ["m3", "m2"], ["m2", "m1"],
      ["m1", "e1"], ["m1", "dyno"], ["m1", "w1"], ["w1", "dyno"], ["m3", "p1"],
      ["st:prep_deburr", "e1"], ["st:prep_deburr", "e2"], ["st:manual_assembly", "e2"], ["st:manual_assembly", "e1"],
      ["st:leak_dyno_qc", "w1"], ["st:pack_ship", "p1"]
    ],
    rack: { x: 3.14, z: 2.85, rotY: -Math.PI * 0.5 },
    fgRack: { x: 3.14, z: 2.1, rotY: -Math.PI * 0.5 },
    houseDoor: "prop_house_door",
    dynoMount: [-0.57, 0.952, -2.42]
  };
  (function () {
    const ids = Object.keys(LAYOUT.stations);
    for (let i = 0; i < ids.length; i++) {
      const st = LAYOUT.stations[ids[i]];
      LAYOUT.points["st:" + ids[i]] = [
        Number((st.x - Math.sin(st.rotY) * LAYOUT.standBack).toFixed(4)),
        Number((st.z - Math.cos(st.rotY) * LAYOUT.standBack).toFixed(4))
      ];
    }
  })();

  const routeCache = {};
  // Shortest path over the lane graph. Returns { pts: [[x, z], ...], len } and caches it.
  function route(from, to) {
    const key = from + ">" + to;
    if (routeCache[key]) return routeCache[key];
    const P = LAYOUT.points;
    const names = Object.keys(P);
    const dist = {}, prev = {}, done = {};
    for (let i = 0; i < names.length; i++) dist[names[i]] = Infinity;
    dist[from] = 0;
    for (;;) {
      let u = null;
      for (let i = 0; i < names.length; i++) if (!done[names[i]] && dist[names[i]] < Infinity && (u === null || dist[names[i]] < dist[u])) u = names[i];
      if (u === null || u === to) break;
      done[u] = true;
      for (let e = 0; e < LAYOUT.edges.length; e++) {
        const a = LAYOUT.edges[e][0], b = LAYOUT.edges[e][1];
        const v = a === u ? b : (b === u ? a : null);
        if (!v || done[v]) continue;
        const d = dist[u] + Math.hypot(P[u][0] - P[v][0], P[u][1] - P[v][1]);
        if (d < dist[v]) { dist[v] = d; prev[v] = u; }
      }
    }
    const pts = [];
    for (let n = to; n; n = prev[n]) pts.unshift(P[n]);
    const out = { pts: from === to ? [P[from]] : pts, len: from === to ? 0 : dist[to] };
    routeCache[key] = out;
    return out;
  }
  function stationLoc(w) { return "st:" + w.station; }

  const STATION_NAMES = {
    prep_deburr: "Prep & Deburr",
    manual_assembly: "Manual Assembly",
    leak_dyno_qc: "Leak & Dyno QC",
    pack_ship: "Pack & Ship"
  };

  // One unit, in the same part order the player uses (SIM.BOM_PARTS). Weights are relative durations.
  const PLAN = (function () {
    const steps = [
      { k: "to_rack", walk: "rack" },
      { k: "pick_kit", w: 0.8 },
      { k: "carry_kit", walk: "station", carry: true },
      { k: "layout", w: 4.5 }
    ];
    for (let i = 0; i < SIM.BOM_PARTS.length; i++) {
      const p = SIM.BOM_PARTS[i];
      steps.push({ k: "fit", part: p.idx, w: p.idx === 1 ? 1.5 : 1.0 });
      if (p.needsTorque) steps.push({ k: "torque", part: p.idx, w: 1.6 });
    }
    steps.push({ k: "to_dyno", walk: "dyno", carry: true });
    steps.push({ k: "dyno_mount", w: 2.0 });
    steps.push({ k: "dyno_run", w: 7.0 });
    steps.push({ k: "dyno_read", w: 1.0 });
    steps.push({ k: "to_pack", walk: "station", carry: true });
    steps.push({ k: "pack", w: 5.0 });
    steps.push({ k: "stage", walk: "fg", carry: true, w: 0.6 });
    return steps;
  })();
  const PLAN_WEIGHT = PLAN.reduce(function (a, s) { return a + (s.w || 0); }, 0);
  const STEP_FIRST_FIT = PLAN.findIndex(function (s) { return s.k === "fit"; });
  const STEP_TO_DYNO = PLAN.findIndex(function (s) { return s.k === "to_dyno"; });
  const STEP_DYNO_READ = PLAN.findIndex(function (s) { return s.k === "dyno_read"; });
  const STEP_PICK_KIT = 1;
  const STEP_STAGE = PLAN.length - 1;
  const REWORK_STEPS = [{ k: "to_bench", walk: "station", carry: true }, { k: "rework", w: 8.0 }];

  const TASK_LABELS = {
    off: "Off shift", fetch_tray: "Collecting the empty kit tray", arrive: "Arriving", leave: "Heading home", break: "On break", lunch: "At lunch",
    wait_kits: "Waiting for parts kits", to_rack: "Walking to the kit rack", pick_kit: "Picking a parts kit",
    carry_kit: "Carrying the kit to the bench", layout: "Laying out 20 parts", to_dyno: "Carrying the valve to the dyno",
    dyno_mount: "Mounting the valve on the dyno", dyno_run: "Running the 82C thermal cycle", dyno_read: "Reading the dyno result",
    to_bench: "Bringing a failed valve back", rework: "Reworking a failed valve", to_pack: "Carrying the valve to pack",
    pack: "Packing the valve in foam", stage: "Staging the box for shipping"
  };

  // ---- Deterministic randomness keyed by content, never by call order ----
  function hash01() {
    let h = 2166136261;
    for (let a = 0; a < arguments.length; a++) {
      const str = String(arguments[a]) + "|";
      for (let i = 0; i < str.length; i++) {
        h ^= str.charCodeAt(i);
        h = Math.imul(h, 16777619);
      }
    }
    h ^= h >>> 13; h = Math.imul(h, 0x5bd1e995); h ^= h >>> 15;
    return (h >>> 0) / 4294967296;
  }

  function round2(n) { return Math.round(n * 100) / 100; }
  function dayOf(absMin) { return Math.floor(absMin / DAY_MIN) + 1; }
  function minuteOfDay(absMin) { return absMin - Math.floor(absMin / DAY_MIN) * DAY_MIN; }
  function dayStart(day) { return (day - 1) * DAY_MIN; }

  function crewOf(state) { return (state.act2 && Array.isArray(state.act2.crew)) ? state.act2.crew : []; }
  function findCrew(state, id) {
    const crew = crewOf(state);
    for (let i = 0; i < crew.length; i++) if (crew[i].id === id) return crew[i];
    return null;
  }

  function createWorkState(absMin) {
    return {
      v: 1,
      lastAbsMin: absMin,
      workers: {},
      order: [],
      serial: 0,
      kitsConsumed: 0,
      unitsCompleted: 0,
      unitsScrapped: 0,
      reworkQueue: [],
      orphanWip: [],
      stock: []
    };
  }

  function ensure(state, absMin) {
    if (!state.crewWork) state.crewWork = createWorkState(typeof absMin === "number" ? absMin : 0);
    return state.crewWork;
  }

  // ---- Attendance ----
  function showsUp(c, day, firstShift) {
    if (firstShift || c.w2Converted) return true;
    return hash01(c.id, day, "show") * 100 <= c.reliabilityPct;
  }
  function lateMinutes(c, day) {
    return round2(hash01(c.id, day, "late") * Math.max(0, 100 - c.reliabilityPct) * 0.5);
  }
  function arrivalFor(c, day) { return dayStart(day) + SHIFT_START_MIN + lateMinutes(c, day); }

  function scheduleOff(w, c, fromMin, allowToday) {
    let day = dayOf(fromMin);
    const mod = minuteOfDay(fromMin);
    let at;
    if (allowToday && mod <= LAST_SAME_DAY_START_MIN) {
      at = Math.max(fromMin, arrivalFor(c, day));
    } else {
      day += 1;
      at = arrivalFor(c, day);
    }
    w.task = "off"; w.t0 = fromMin; w.t1 = at; w.shiftDay = day; w.loc = "outside"; w.from = "outside";
  }

  // ---- Durations ----
  function stepMultiplier(c, w, k) {
    let m = (w.station === c.preferredStation) ? 1 / 1.12 : 1;
    if (w.station === "manual_assembly" && (k === "fit" || k === "torque")) m *= 1 / 1.15;
    if (w.station === "prep_deburr" && (k === "layout" || k === "pick_kit")) m *= (c.specialPerk === "table_organizer" ? 0.6 : 0.7);
    if (w.station === "pack_ship" && (k === "pack" || k === "stage")) m *= (c.specialPerk === "double_pack" ? 0.45 : 0.6);
    if (c.specialPerk === "torque_master" && k === "torque") m *= 0.8;
    return m;
  }
  function isFumble(w, step, unitSerial, attempt) {
    if (step.k !== "fit" && step.k !== "torque") return false;
    return hash01(w.id, unitSerial, step.k + (step.part || "") + "#" + (attempt || 0), "fumble") < 0.07;
  }
  function variantOf(w, unitSerial, stepKey) { return Math.floor(hash01(w.id, unitSerial, stepKey, "var") * 1000); }
  function stepDuration(c, w, step, unitSerial, attempt) {
    const key = step.k + (step.part || "") + "#" + (attempt || 0);
    let walkMin = 0;
    if (step.walk) {
      const dest = step.walk === "station" ? stationLoc(w) : step.walk;
      walkMin = route(w.from, dest).len / WALK_M_PER_GAME_MIN * (step.carry ? 1.12 : 1) * (0.95 + 0.13 * hash01(w.id, unitSerial, key, "walk"));
      if (!step.w) return Math.max(0.05, walkMin);
    }
    const cycle = CYCLE_MIN_AT_1_UPH / Math.max(0.5, c.unitsPerHour);
    const base = Math.max(0.6 * cycle, cycle - cycleWalkMinutes(w)) * (step.w / PLAN_WEIGHT);
    let jitter = 0.82 + 0.36 * hash01(w.id, unitSerial, key, "dur");
    if (isFumble(w, step, unitSerial, attempt)) jitter *= 1.6;
    return Math.max(0.05, walkMin + base * jitter * stepMultiplier(c, w, step.k));
  }
  function cycleWalkMinutes(w) {
    const st = stationLoc(w);
    const meters = route("fg", "rack").len + route("rack", st).len + route(st, "dyno").len + route("dyno", st).len + route(st, "fg").len;
    return meters * 1.08 / WALK_M_PER_GAME_MIN;
  }
  function walkMinutes(from, to) { return route(from, to).len / WALK_M_PER_GAME_MIN; }

  function defectChance(c, w) {
    let p = Math.max(0.004, (100 - c.qualityPct) / 100);
    if (w.station === "prep_deburr") p = Math.max(0.004, p - 0.015);
    return p;
  }
  function catchChance(c, w) {
    if (w.station === "leak_dyno_qc") return c.specialPerk === "qc_hawk" ? 0.99 : 0.95;
    return BASE_DYNO_CATCH;
  }

  // True when the dyno run in progress will catch a defect. The view uses it to act out the result.
  function dynoWillFail(w, c) {
    return !!(w.unit && w.unit.defect && hash01(w.id, w.unit.serial, "catch", w.unit.reworks) < catchChance(c, w));
  }

  // ---- Stock records mirror state.finishedUnits (the truth); oldest boxes ship first ----
  function reconcileStock(state) {
    const cw = state.crewWork;
    const target = Math.max(0, Math.floor(state.finishedUnits || 0));
    while (cw.stock.length > target) cw.stock.shift();
    while (cw.stock.length < Math.min(target, MAX_STOCK_RECORDS)) {
      cw.founderSerial = (cw.founderSerial || 0) - 1;
      cw.stock.push({ serial: cw.founderSerial, by: "founder", latent: false, inspected: true });
    }
  }

  function settleWages(state, w, c, t, events) {
    const usd = round2((w.paidMinToday || 0) * (c ? c.agreedRate : (w.rate || 0)) / 60);
    if (usd > 0) {
      state.cash = round2((state.cash || 0) - usd);
      if (state.act2) state.act2.totalWagesPaid = round2((state.act2.totalWagesPaid || 0) + usd);
      w.wagesTotal = round2((w.wagesTotal || 0) + usd);
      events.push({ type: "wages_paid", at: t, personId: w.id, usd: usd, paidMinutes: round2(w.paidMinToday) });
    }
    w.paidMinToday = 0;
  }

  function syncRoster(state, events) {
    const cw = state.crewWork;
    const crew = crewOf(state);
    const now = cw.lastAbsMin;
    const seen = {};
    for (let i = 0; i < crew.length; i++) {
      const c = crew[i];
      seen[c.id] = true;
      if (!cw.workers[c.id]) {
        const w = {
          id: c.id, station: c.stationId, loc: "outside", from: "outside", task: "off", t0: now, t1: now, step: -1, attempt: 0, variant: 0,
          unit: null, breaksTaken: 0, shiftDay: 0, paidMinToday: 0, unitsToday: 0, unitsTotal: 0,
          wagesTotal: 0, firstShiftDone: false, rate: c.agreedRate
        };
        scheduleOff(w, c, now, true);
        cw.workers[c.id] = w;
        cw.order.push(c.id);
      }
      cw.workers[c.id].rate = c.agreedRate;
    }
    for (let i = cw.order.length - 1; i >= 0; i--) {
      const id = cw.order[i];
      if (seen[id]) continue;
      const w = cw.workers[id];
      if (w.unit) cw.orphanWip.push(w.unit);
      if (w.task !== "off") {
        if (w.task !== "lunch") w.paidMinToday += Math.max(0, now - w.t0);
        settleWages(state, w, null, now, events);
      }
      delete cw.workers[id];
      cw.order.splice(i, 1);
    }
  }

  // Every task records where the worker starts (from) and ends (loc), so the view can rebuild the walk.
  function setTask(w, task, t0, dur, dest) {
    w.task = task; w.t0 = t0; w.t1 = t0 + dur;
    w.from = w.loc;
    if (dest) w.loc = dest;
  }

  function startStep(state, w, c, t) {
    const unit = w.unit;
    const step = w.rework > 0 ? REWORK_STEPS[w.rework - 1] : PLAN[w.step];
    w.variant = variantOf(w, unit ? unit.serial : 0, step.k + (step.part || "") + "#" + w.attempt);
    w.fumble = isFumble(w, step, unit ? unit.serial : 0, w.attempt);
    w.from = w.loc;
    const dest = step.walk ? (step.walk === "station" ? stationLoc(w) : step.walk) : w.loc;
    setTask(w, step.k, t, stepDuration(c, w, step, unit ? unit.serial : cw_serialHint(state), w.attempt), dest);
    w.part = step.part || 0;
  }

  function cw_serialHint(state) { return state.crewWork.serial + 1; }

  function handsEmpty(w) {
    if (w.rework > 0) return w.rework === 2;
    if (!w.unit) return w.step < 0;
    const s = PLAN[w.step];
    return !!s && (s.k === "fit" || s.k === "layout" || s.k === "pack");
  }

  // Decide what the worker does next at time t (a task boundary).
  function nextTask(state, w, c, t, events) {
    const cw = state.crewWork;
    const mod = t - dayStart(w.shiftDay);
    if (handsEmpty(w)) {
      if (mod >= SHIFT_END_MIN) {
        setTask(w, "leave", t, Math.max(0.3, walkMinutes(w.loc, "outside")), "outside");
        return;
      }
      if (w.breaksTaken < BREAKS.length && mod >= BREAKS[w.breaksTaken].at) {
        const b = BREAKS[w.breaksTaken];
        const overrun = hash01(w.id, w.shiftDay, "break", w.breaksTaken) * Math.max(0, 100 - c.reliabilityPct) * 0.25;
        w.breaksTaken += 1;
        setTask(w, b.kind, t, b.minutes + (b.paid ? overrun : 0), stationLoc(w));
        return;
      }
    }
    if (!w.unit && w.step < 0) {
      w.station = c.stationId || w.station;
      if (cw.reworkQueue.length > 0) {
        w.unit = cw.reworkQueue.shift();
        w.step = STEP_TO_DYNO; w.rework = 2; w.attempt = (w.unit.reworks || 0) + 1;
        startStep(state, w, c, t);
        return;
      }
      if (cw.orphanWip.length > 0) {
        w.unit = cw.orphanWip.shift();
        w.step = Math.max(STEP_FIRST_FIT, Math.min(w.unit.step || STEP_FIRST_FIT, STEP_TO_DYNO));
        w.rework = 0; w.attempt = 0;
        startStep(state, w, c, t);
        return;
      }
      if ((state.rawKits || 0) < 1) {
        if (!w.kitsOutNotified) {
          w.kitsOutNotified = true;
          events.push({ type: "kits_out", at: t, personId: w.id });
        }
        setTask(w, "wait_kits", t, KIT_WAIT_MIN, stationLoc(w));
        return;
      }
      w.kitsOutNotified = false;
      w.rework = 0; w.attempt = 0;
      if (w.trayOut) {
        // Take the empty tray from the bench back to the rack on the way to the next kit.
        setTask(w, "fetch_tray", t, walkMinutes(w.loc, stationLoc(w)) + 0.15, stationLoc(w));
        return;
      }
      w.step = 0;
      startStep(state, w, c, t);
      return;
    }
    startStep(state, w, c, t);
  }

  // Apply the effects of the task that just ended at w.t1, then pick the next one.
  function completeTask(state, w, c, events) {
    const cw = state.crewWork;
    const t = w.t1;
    const task = w.task;
    const dur = w.t1 - w.t0;
    if (task !== "off" && task !== "lunch") w.paidMinToday += dur;

    if (task === "off") {
      const firstShift = !w.firstShiftDone;
      if (!showsUp(c, w.shiftDay, firstShift)) {
        events.push({ type: "worker_no_show", at: t, personId: w.id, day: w.shiftDay });
        scheduleOff(w, c, dayStart(w.shiftDay) + SHIFT_END_MIN, false);
        w.t0 = t;
        return;
      }
      w.breaksTaken = 0; w.unitsToday = 0; w.paidMinToday = 0;
      const mod = t - dayStart(w.shiftDay);
      while (w.breaksTaken < BREAKS.length && BREAKS[w.breaksTaken].at + BREAKS[w.breaksTaken].minutes <= mod) w.breaksTaken += 1;
      events.push({ type: "shift_start", at: t, personId: w.id, day: w.shiftDay });
      w.station = c.stationId || w.station;
      w.loc = "outside";
      setTask(w, "arrive", t, Math.max(0.3, walkMinutes("outside", stationLoc(w))), stationLoc(w));
      return;
    }
    if (task === "leave") {
      settleWages(state, w, c, t, events);
      w.firstShiftDone = true;
      c.shiftsWorked = (c.shiftsWorked || 0) + 1;
      c.loyalty = Math.min(100, (c.loyalty || 0) + (c.wageTier === "lowball" ? 2 : 6));
      if (!c.w2Converted && !c.w2Requested && c.shiftsWorked >= 2 && c.loyalty >= 75) {
        c.w2Requested = true;
        events.push({ type: "w2_ask", at: t, personId: w.id });
      }
      if (state.act2) state.act2.shiftCount = (state.act2.shiftCount || 0) + 1;
      events.push({ type: "shift_end", at: t, personId: w.id, day: w.shiftDay, unitsToday: w.unitsToday });
      scheduleOff(w, c, t, false);
      return;
    }
    if (task === "fetch_tray") {
      w.trayOut = false; w.carryEmpty = true;
      w.step = 0;
      startStep(state, w, c, t);
      return;
    }
    if (task === "arrive" || task === "break" || task === "lunch" || task === "wait_kits") {
      nextTask(state, w, c, t, events);
      return;
    }

    // Unit steps
    if (w.rework > 0) {
      if (w.rework === 1) { w.rework = 2; }
      else {
        w.unit.defect = false;
        w.unit.reworks = (w.unit.reworks || 0) + 1;
        w.rework = 0; w.step = STEP_TO_DYNO; w.attempt = w.unit.reworks;
      }
      nextTask(state, w, c, t, events);
      return;
    }
    if (!w.unit && (state.rawKits || 0) < 1) {
      // Another worker took the last kit while this one walked to the rack.
      w.step = -1; w.carryEmpty = false;
      nextTask(state, w, c, t, events);
      return;
    }
    if (w.step === STEP_PICK_KIT) {
      state.rawKits -= 1;
      w.carryEmpty = false;
      cw.kitsConsumed += 1;
      cw.serial += 1;
      w.unit = { serial: cw.serial, by: w.id, fitted: 0, torqued: 0, defect: false, reworks: 0, step: w.step };
      w.unit.defect = hash01(w.id, w.unit.serial, "defect") < defectChance(c, w);
      events.push({ type: "kit_consumed", at: t, personId: w.id, serial: w.unit.serial });
    } else if (task === "carry_kit") {
      w.trayOut = true;
    } else if (task === "fit") {
      w.unit.fitted = Math.max(w.unit.fitted, w.part);
    } else if (task === "torque") {
      w.unit.torqued += 1;
    } else if (w.step === STEP_DYNO_READ) {
      if (dynoWillFail(w, c)) {
        events.push({ type: "unit_failed_dyno", at: t, personId: w.id, serial: w.unit.serial });
        w.rework = 1; w.attempt = w.unit.reworks + 1;
        w.unit.step = w.step;
        nextTask(state, w, c, t, events);
        return;
      }
    } else if (w.step === STEP_STAGE) {
      const u = w.unit;
      const returning = !!u.returned;
      state.finishedUnits = (state.finishedUnits || 0) + 1;
      state.totalBuilt = (state.totalBuilt || 0) + 1;
      if (state.act2 && !returning) state.act2.totalCrewUnits = (state.act2.totalCrewUnits || 0) + 1;
      if (!returning) cw.unitsCompleted += 1;
      cw.stock.push({ serial: u.serial, by: u.by, latent: !!u.defect, inspected: false });
      if (cw.stock.length > MAX_STOCK_RECORDS) cw.stock.shift();
      w.unitsToday += 1; w.unitsTotal += 1;
      w.unit = null; w.step = -1;
      events.push({ type: "unit_completed", at: t, personId: w.id, serial: u.serial, finishedUnits: state.finishedUnits });
      nextTask(state, w, c, t, events);
      return;
    }
    w.step += 1;
    if (w.unit) w.unit.step = w.step;
    nextTask(state, w, c, t, events);
  }

  function nextEventMin(state) {
    const cw = state.crewWork;
    if (!cw) return Infinity;
    let best = Infinity;
    for (let i = 0; i < cw.order.length; i++) {
      const t1 = cw.workers[cw.order[i]].t1;
      if (t1 < best) best = t1;
    }
    return best;
  }

  // Mutates `state`. Use advance() for the cloning variant.
  function advanceInPlace(state, toAbsMin, events) {
    const ev = events || [];
    const cw = ensure(state, toAbsMin);
    reconcileStock(state);
    syncRoster(state, ev);
    let guard = 0;
    for (;;) {
      let pick = null;
      for (let i = 0; i < cw.order.length; i++) {
        const w = cw.workers[cw.order[i]];
        if (w.t1 <= toAbsMin && (!pick || w.t1 < pick.t1)) pick = w;
      }
      if (!pick) break;
      if (++guard > 2000000) throw new Error("crew_work: event loop did not converge");
      completeTask(state, pick, findCrew(state, pick.id), ev);
    }
    if (toAbsMin > cw.lastAbsMin) cw.lastAbsMin = toAbsMin;
    return ev;
  }

  function advance(state, toAbsMin) {
    const s = JSON.parse(JSON.stringify(state));
    const events = advanceInPlace(s, toAbsMin, []);
    return { state: s, ok: true, events: events };
  }

  // Player inspection of a staged box: a latent defect fails the dyno and goes back for rework.
  function inspectUnit(state, serial) {
    const s = JSON.parse(JSON.stringify(state));
    const cw = ensure(s, 0);
    reconcileStock(s);
    const idx = cw.stock.findIndex(function (u) { return u.serial === serial; });
    if (idx === -1) return { state: s, ok: false, reason: "That box is no longer on the rack." };
    const u = cw.stock[idx];
    if (u.inspected) return { state: s, ok: true, passed: true, already: true, unit: u };
    if (!u.latent) {
      u.inspected = true;
      return { state: s, ok: true, passed: true, unit: u };
    }
    cw.stock.splice(idx, 1);
    s.finishedUnits = Math.max(0, (s.finishedUnits || 0) - 1);
    s.totalBuilt = Math.max(0, (s.totalBuilt || 0) - 1);
    cw.reworkQueue.push({ serial: u.serial, by: u.by, fitted: 20, torqued: 3, defect: true, reworks: 0, returned: true, step: STEP_TO_DYNO });
    return { state: s, ok: true, passed: false, unit: u };
  }

  function wipCount(state) {
    const cw = state.crewWork;
    if (!cw) return 0;
    let n = cw.orphanWip.length;
    for (let i = 0; i < cw.order.length; i++) {
      const u = cw.workers[cw.order[i]].unit;
      if (u && !u.returned) n += 1;
    }
    for (let i = 0; i < cw.reworkQueue.length; i++) if (!cw.reworkQueue[i].returned) n += 1;
    return n;
  }

  function taskLabel(w) {
    if (w.task === "fit") return "Fitting part " + w.part + " of 20: " + SIM.BOM_PARTS[w.part - 1].name;
    if (w.task === "torque") return "Torquing bolt to 12.0 Nm (part " + w.part + ")";
    return TASK_LABELS[w.task] || w.task;
  }

  function unitProgress(w, progress) {
    if (w.step < 0) return 0;
    return Math.max(0, Math.min(1, (w.step + (w.rework > 0 ? 0 : progress)) / PLAN.length));
  }

  function getStatus(state, absMin) {
    const cw = state.crewWork;
    const now = typeof absMin === "number" ? absMin : (cw ? cw.lastAbsMin : 0);
    const c = state.activeContract;
    const out = {
      order: c ? {
        id: c.id, customer: c.customer, qty: c.qty, shipped: c.shipped || 0,
        built: Math.min(c.qty, (c.shipped || 0) + (state.finishedUnits || 0)),
        dueDay: c.dueDay, minutesLeft: Math.max(0, dayStart(c.dueDay + 1) - now)
      } : null,
      kitsLeft: state.rawKits || 0,
      finishedOnRack: state.finishedUnits || 0,
      onShift: false,
      shiftEndsInMin: 0,
      workers: []
    };
    if (!cw) return out;
    for (let i = 0; i < cw.order.length; i++) {
      const w = cw.workers[cw.order[i]];
      const person = findCrew(state, w.id);
      const working = w.task !== "off";
      if (working) {
        out.onShift = true;
        out.shiftEndsInMin = Math.max(out.shiftEndsInMin, dayStart(w.shiftDay) + SHIFT_END_MIN - now);
      }
      const span = w.t1 - w.t0;
      const progress = span > 0 ? Math.max(0, Math.min(1, (now - w.t0) / span)) : 1;
      out.workers.push({
        personId: w.id,
        name: person ? person.name : w.id,
        stationId: w.station,
        stationName: STATION_NAMES[w.station] || w.station,
        task: w.task,
        taskLabel: taskLabel(w),
        partIdx: w.part || 0,
        progress: progress,
        unitProgress: unitProgress(w, progress),
        unitSerial: w.unit ? w.unit.serial : 0,
        unitsToday: w.unitsToday,
        unitsTotal: w.unitsTotal,
        wagesTodayUsd: round2((w.paidMinToday + (working && w.task !== "lunch" ? Math.max(0, Math.min(now, w.t1) - w.t0) : 0)) * (w.rate || 0) / 60)
      });
    }
    return out;
  }

  return {
    DAY_MIN: DAY_MIN,
    REF_GAME_MIN_PER_REAL_SEC: REF_GAME_MIN_PER_REAL_SEC,
    WALK_M_PER_GAME_MIN: WALK_M_PER_GAME_MIN,
    LAYOUT: LAYOUT,
    route: route,
    dynoWillFail: dynoWillFail,
    findCrew: findCrew,
    SHIFT_START_MIN: SHIFT_START_MIN,
    SHIFT_END_MIN: SHIFT_END_MIN,
    BREAKS: BREAKS,
    PLAN: PLAN,
    REWORK_STEPS: REWORK_STEPS,
    STEP_TO_DYNO: STEP_TO_DYNO,
    STEP_FIRST_FIT: STEP_FIRST_FIT,
    STATION_NAMES: STATION_NAMES,
    hash01: hash01,
    dayOf: dayOf,
    minuteOfDay: minuteOfDay,
    dayStart: dayStart,
    createWorkState: createWorkState,
    advance: advance,
    advanceInPlace: advanceInPlace,
    nextEventMin: nextEventMin,
    inspectUnit: inspectUnit,
    reconcileStock: reconcileStock,
    wipCount: wipCount,
    taskLabel: taskLabel,
    getStatus: getStatus
  };
});
