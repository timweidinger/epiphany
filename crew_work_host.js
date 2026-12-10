/* Epiphany: Garage Crew Work Loop, browser host.
 * Connects the pure simulation (crew_work.js) and the 3D view (crew_work_3d.js) to the running game:
 * it keeps the work clock moving in every scene, applies due events to the game state and tells the UI.
 */
(function (root) {
  "use strict";
  const CW = root.EPIPHANY_CREW_WORK;
  const CLOCK_START_MIN = 6 * 60 + 30;
  let bridge = null;
  let view = null;
  let rate = CW.REF_GAME_MIN_PER_REAL_SEC;
  let paused = false;
  const events = [];

  // The one place that reads and writes game time. It lives in state.crewWork.lastAbsMin so it is saved.
  function readNow(state) {
    if (!state.crewWork) state.crewWork = CW.createWorkState(CW.dayStart(state.day || 1) + CLOCK_START_MIN);
    return state.crewWork.lastAbsMin;
  }

  function rosterChanged(state) {
    const cw = state.crewWork;
    const crew = (state.act2 && state.act2.crew) || [];
    if (crew.length !== cw.order.length) return true;
    for (let i = 0; i < crew.length; i++) if (!cw.workers[crew[i].id]) return true;
    return false;
  }

  function advanceTo(state, target) {
    const cw = state.crewWork;
    if (target < CW.nextEventMin(state) && !rosterChanged(state) && cw.stock.length === Math.min(60, state.finishedUnits || 0)) {
      if (target > cw.lastAbsMin) cw.lastAbsMin = target;
      return;
    }
    events.length = 0;
    CW.advanceInPlace(state, target, events);
    if (events.length === 0) return;
    let changed = false;
    for (let i = 0; i < events.length; i++) {
      const e = events[i];
      if (e.type === "unit_completed" || e.type === "wages_paid" || e.type === "kit_consumed" || e.type === "shift_end") changed = true;
      if (typeof root.dispatchEvent === "function" && typeof root.CustomEvent === "function") {
        root.dispatchEvent(new root.CustomEvent("epiphany:crew-work", { detail: e }));
      }
    }
    if (changed && bridge.onStateChanged) bridge.onStateChanged(events);
  }

  function frame(dt, inGarage, camera) {
    if (!bridge) return;
    const state = bridge.getState();
    if (!state || state.phase !== "manufacturing") {
      if (view) view.group.visible = false;
      return;
    }
    let now = readNow(state);
    const day = state.day || 1;
    if (CW.dayOf(now) < day) {
      // The player slept: carry the crew through the rest of the skipped time.
      now = CW.dayStart(day) + CLOCK_START_MIN;
    } else if (!paused) {
      now = Math.min(now + dt * rate, CW.dayStart(day + 1) - 0.001);
    }
    advanceTo(state, now);
    if (!inGarage) return;
    if (!view && bridge.getScene()) {
      view = root.EPIPHANY_CREW_WORK_3D.create({
        THREE: root.THREE,
        scene: bridge.getScene(),
        getPartTemplates: bridge.getPartTemplates,
        getPartSpec: bridge.getPartSpec,
        getToolTemplate: bridge.getToolTemplate,
        buildFigure: bridge.buildFigure,
        disposeFigure: bridge.disposeFigure,
        dynoGauge: bridge.dynoGauge
      });
    }
    if (view) view.tick(dt, state, now, camera);
  }

  root.EPIPHANY_CREW_WORK_HOST = {
    install: function (b) { bridge = b; },
    frame: frame,
    getNow: function () { const s = bridge && bridge.getState(); return s && s.crewWork ? s.crewWork.lastAbsMin : 0; },
    getStatus: function () { const s = bridge.getState(); return CW.getStatus(s, s.crewWork ? s.crewWork.lastAbsMin : 0); },
    getVisible: function () { return view ? view.getVisible() : null; },
    setRate: function (r) { rate = r; },
    getRate: function () { return rate; },
    setPaused: function (p) { paused = !!p; },
    jumpTo: function (absMin) { const s = bridge.getState(); readNow(s); advanceTo(s, absMin); },
    resetView: function () { if (view) { view.dispose(); view = null; } }
  };
})(typeof window !== "undefined" ? window : globalThis);
