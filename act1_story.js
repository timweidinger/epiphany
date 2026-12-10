/* Epiphany Act 1, "The Discovery": story steps, clock and cash costs, and voice rules.
 * Pure logic, no DOM and no Three.js, so it runs in the browser and under node --test.
 * The 3D interactions that drive these steps live in act1_discovery.js.
 * Design: ACT1_STORY.md.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  root.EPIPHANY_ACT1_STORY = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const VERSION = 1;
  const START_CLOCK_MIN = 8 * 60 + 10; // Saturday 8:10 AM

  // Each step is one thing the player does by hand. `beat` is the beat number in ACT1_STORY.md.
  // `needs` lists steps that must be done first; `needsFlag` and `forbidsFlag` test world state.
  // `min` is game-clock minutes the step costs. `objective` shows only when the player stalls.
  const STEPS = [
    { id: "stub_read", beat: 1, stage: 1, optional: true, needs: [], min: 2, objective: "Check on the car" },
    { id: "cardboard_out", beat: 2, stage: 1, needs: [], min: 2, objective: "Find what is dripping" },
    { id: "drop_seen", beat: 2, stage: 1, needs: ["cardboard_out"], min: 1, objective: "Find what is dripping" },
    { id: "towel_dab", beat: 3, stage: 1, needs: ["drop_seen"], min: 2, objective: "Check the fluid" },
    { id: "dye_in", beat: 4, stage: 1, needs: ["towel_dab"], min: 2, objective: "Add dye and top up" },
    { id: "coolant_in", beat: 4, stage: 1, needs: ["dye_in"], min: 3, objective: "Add dye and top up" },
    { id: "engine_on", beat: 5, stage: 1, needs: ["coolant_in"], needsFlag: "doorOpen", refuse: "door_down", min: 1, objective: "Run the engine ten minutes" },
    { id: "thermo_clipped", beat: 5, stage: 1, needs: ["engine_on"], min: 1, objective: "Clip the thermometer on" },
    { id: "idle_done", beat: 5, stage: 1, needs: ["thermo_clipped"], min: 10, objective: "Run the engine ten minutes" },
    { id: "engine_off", beat: 6, stage: 1, needs: ["idle_done"], min: 1, objective: "Shut it off" },
    { id: "dark", beat: 6, stage: 1, needs: ["engine_off"], forbidsFlag: "doorOpen", refuse: "door_up", min: 2, objective: "Make it dark" },
    { id: "uv_trail", beat: 6, stage: 1, needs: ["dark"], min: 2, objective: "Trace the glow" },
    { id: "uv_crack", beat: 6, stage: 1, needs: ["uv_trail"], min: 2, objective: "Trace the glow" }
  ];

  const STEP_MAP = {};
  for (let i = 0; i < STEPS.length; i++) STEP_MAP[STEPS[i].id] = STEPS[i];

  // Voices. kind: n narrator, p the player's inner voice, v a phone voice.
  // blocked: what an inner-voice line does when the narrator or a phone voice is playing.
  // pair: the line may follow the previous inner-voice line inside the 20 second gap.
  const LINES = {
    n_open: { kind: "n", text: "They let you go on a Friday. By Saturday the car was leaking too." },
    p_not_condensation: { kind: "p", text: "That's not condensation.", blocked: "DROP" },
    p_coolant: { kind: "p", text: "Coolant.", blocked: "DROP" },
    p_door_first_a: { kind: "p", text: "Door first.", blocked: "DROP" },
    p_door_first_b: { kind: "p", text: "Not with the door down.", blocked: "DROP" },
    p_door_first_c: { kind: "p", text: "Open the door.", blocked: "DROP" },
    p_still_cold: { kind: "p", text: "Still cold?", blocked: "DROP" },
    p_there: { kind: "p", text: "There.", blocked: "DROP" },
    p_plastic: { kind: "p", text: "Of course it's plastic.", blocked: "DROP" }
  };

  const PLAYER_GAP_SEC = 20;
  const WAIT_MAX_SEC = 3;

  function createState() {
    return { version: VERSION, done: {}, order: [], flags: { doorOpen: false, lightOn: true, engineOn: false }, clockMin: START_CLOCK_MIN, day: 1, cash: 0, altIdx: {} };
  }

  function clone(s) { return JSON.parse(JSON.stringify(s)); }

  function ensureState(s) {
    const base = createState();
    if (!s || typeof s !== "object") return base;
    const out = clone(s);
    out.version = VERSION;
    out.done = out.done && typeof out.done === "object" ? out.done : {};
    out.order = Array.isArray(out.order) ? out.order : Object.keys(out.done);
    out.flags = Object.assign({}, base.flags, out.flags || {});
    out.clockMin = Number.isFinite(out.clockMin) ? out.clockMin : base.clockMin;
    out.day = Number.isFinite(out.day) ? out.day : 1;
    out.altIdx = out.altIdx && typeof out.altIdx === "object" ? out.altIdx : {};
    return out;
  }

  function canDo(state, stepId) {
    const st = STEP_MAP[stepId];
    if (!st) return { ok: false, reason: "unknown_step" };
    if (state.done[stepId]) return { ok: false, reason: "already_done" };
    for (let i = 0; i < st.needs.length; i++) {
      if (!state.done[st.needs[i]]) return { ok: false, reason: "needs:" + st.needs[i] };
    }
    if (st.needsFlag && !state.flags[st.needsFlag]) return { ok: false, reason: st.refuse };
    if (st.forbidsFlag && state.flags[st.forbidsFlag]) return { ok: false, reason: st.refuse };
    return { ok: true };
  }

  function advance(state, stepId) {
    const s = ensureState(state);
    const check = canDo(s, stepId);
    if (!check.ok) return { state: s, ok: false, reason: check.reason };
    const st = STEP_MAP[stepId];
    s.done[stepId] = true;
    s.order.push(stepId);
    s.clockMin += st.min;
    if (st.cash) s.cash += st.cash;
    if (stepId === "engine_on") s.flags.engineOn = true;
    if (stepId === "engine_off") s.flags.engineOn = false;
    return { state: s, ok: true, step: st };
  }

  function setFlag(state, flag, value) {
    const s = ensureState(state);
    s.flags[flag] = !!value;
    return s;
  }

  function nextStep(state) {
    // The first step not yet done after the latest one that is, so a skipped optional step is not asked for again.
    let last = -1;
    for (let i = 0; i < STEPS.length; i++) if (state.done[STEPS[i].id]) last = i;
    for (let i = last + 1; i < STEPS.length; i++) if (!state.done[STEPS[i].id]) return STEPS[i];
    return null;
  }

  function getObjective(state) {
    const st = nextStep(state);
    if (!st) return "";
    if (st.id === "engine_on" && !state.flags.doorOpen) return "Raise the garage door";
    if (st.id === "dark" && state.flags.doorOpen) return "Lower the garage door";
    return st.objective;
  }

  function isStageComplete(state, stage) {
    for (let i = 0; i < STEPS.length; i++) {
      if (STEPS[i].stage === stage && !STEPS[i].optional && !state.done[STEPS[i].id]) return false;
    }
    return true;
  }

  function formatClock(clockMin) {
    const m = ((Math.round(clockMin) % 1440) + 1440) % 1440;
    const h24 = Math.floor(m / 60);
    const mm = m % 60;
    const h12 = h24 % 12 === 0 ? 12 : h24 % 12;
    return h12 + ":" + (mm < 10 ? "0" : "") + mm + (h24 < 12 ? " AM" : " PM");
  }

  // Lines that repeat come as alternates (id_a, id_b, ...). Returns the next id and the updated state;
  // the last alternate repeats once the others have been used.
  function pickAlternate(state, baseId) {
    const s = ensureState(state);
    const letters = "abcdefgh";
    let count = 0;
    while (count < letters.length && LINES[baseId + "_" + letters[count]]) count++;
    if (count === 0) return { state: s, id: LINES[baseId] ? baseId : null };
    const idx = Math.min(s.altIdx[baseId] || 0, count - 1);
    s.altIdx[baseId] = idx + 1;
    return { state: s, id: baseId + "_" + letters[idx] };
  }

  // Decides whether a line may play now.
  // sched: { otherBusyUntil, lastPlayerAt } in seconds on the same clock as `now`.
  // Returns "play", "drop", or "wait" (retry until waitedSec exceeds WAIT_MAX_SEC, then play as soon as free).
  function voiceDecision(lineId, now, sched, opts) {
    const line = LINES[lineId];
    if (!line) return "drop";
    const o = opts || {};
    const busy = now < (sched.otherBusyUntil || 0);
    if (line.kind !== "p") return busy ? "wait" : "play";
    if (busy) return line.blocked === "WAIT" ? "wait" : "drop";
    const sinceLast = now - (sched.lastPlayerAt == null ? -1e9 : sched.lastPlayerAt);
    if (sinceLast < PLAYER_GAP_SEC && !o.pair && line.blocked !== "WAIT") return "drop";
    return "play";
  }

  return {
    VERSION: VERSION,
    START_CLOCK_MIN: START_CLOCK_MIN,
    STEPS: STEPS,
    STEP_MAP: STEP_MAP,
    LINES: LINES,
    PLAYER_GAP_SEC: PLAYER_GAP_SEC,
    WAIT_MAX_SEC: WAIT_MAX_SEC,
    createState: createState,
    ensureState: ensureState,
    canDo: canDo,
    advance: advance,
    setFlag: setFlag,
    nextStep: nextStep,
    getObjective: getObjective,
    isStageComplete: isStageComplete,
    formatClock: formatClock,
    pickAlternate: pickAlternate,
    voiceDecision: voiceDecision
  };
});
