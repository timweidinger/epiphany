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

  const VERSION = 2;

  // Each step is one thing the player does by hand. `beat` is the beat number in ACT1_STORY.md.
  // `needs` lists steps that must be done first; `needsFlag` and `forbidsFlag` test world state.
  // `min` is game-clock minutes and `cash` is dollars the step costs; `sets` is flags the step sets.
  // `word` is the one-word task the HUD shows; `afterStage` (a prototype stage) holds a step back until it is reached.
  // The sim (SIM.act1Advance) owns the clock, the cash and the save. `objective` shows only when the player stalls.
  const STEPS = [
    { id: "stub_read", beat: 1, stage: 1, word: "Inspect", optional: true, needs: [], min: 2, objective: "Check on the car" },
    { id: "cardboard_out", beat: 2, stage: 1, word: "Inspect", needs: [], min: 2, objective: "Find what is dripping" },
    { id: "drop_seen", beat: 2, stage: 1, word: "Inspect", needs: ["cardboard_out"], min: 1, objective: "Find what is dripping" },
    { id: "towel_dab", beat: 3, stage: 1, word: "Inspect", needs: ["drop_seen"], min: 2, objective: "Check the fluid" },
    { id: "dye_in", beat: 4, stage: 1, word: "Refill", needs: ["towel_dab"], min: 2, objective: "Add dye and top up" },
    { id: "coolant_in", beat: 4, stage: 1, word: "Refill", needs: ["dye_in"], min: 3, objective: "Add dye and top up" },
    { id: "engine_on", beat: 5, stage: 1, word: "Run", needs: ["coolant_in"], needsFlag: "doorOpen", refuse: "door_down", min: 1, sets: { engineOn: true }, objective: "Run the engine ten minutes" },
    { id: "thermo_clipped", beat: 5, stage: 1, word: "Run", needs: ["engine_on"], min: 1, objective: "Clip the thermometer on" },
    { id: "idle_done", beat: 5, stage: 1, word: "Run", needs: ["thermo_clipped"], min: 10, objective: "Run the engine ten minutes" },
    { id: "engine_off", beat: 6, stage: 1, word: "Trace", needs: ["idle_done"], min: 1, sets: { engineOn: false }, objective: "Shut it off" },
    { id: "dark", beat: 6, stage: 1, word: "Trace", needs: ["engine_off"], forbidsFlag: "doorOpen", refuse: "door_up", min: 2, objective: "Make it dark" },
    { id: "uv_trail", beat: 6, stage: 1, word: "Trace", needs: ["dark"], min: 2, objective: "Trace the glow" },
    { id: "uv_crack", beat: 6, stage: 1, word: "Trace", needs: ["uv_trail"], min: 2, objective: "Trace the glow" },
    // Stage 2: the manual, the cool-down and drain, the removal, the vise and saw.
    { id: "manual_open", beat: 7, stage: 2, word: "Read", needs: ["uv_crack"], needsFlag: "lightOn", refuse: "dark_room", min: 2, objective: "Read the manual" },
    { id: "manual_page", beat: 7, stage: 2, word: "Read", needs: ["manual_open"], min: 2, objective: "Read the manual" },
    { id: "cooled", beat: 8, stage: 2, word: "Drain", needs: ["manual_page"], min: 60, objective: "Let it cool" },
    { id: "pan_under", beat: 8, stage: 2, word: "Drain", needs: ["manual_page"], min: 1, objective: "Drain below the valve" },
    { id: "drained", beat: 8, stage: 2, word: "Drain", needs: ["cooled", "pan_under"], min: 5, objective: "Drain below the valve" },
    { id: "clamp_a", beat: 9, stage: 2, word: "Remove", needs: ["drained"], min: 2, objective: "Remove the valve" },
    { id: "clamp_b", beat: 9, stage: 2, word: "Remove", needs: ["drained"], min: 2, objective: "Remove the valve" },
    { id: "clamp_c", beat: 9, stage: 2, word: "Remove", needs: ["drained"], min: 2, objective: "Remove the valve" },
    { id: "hose_a", beat: 9, stage: 2, word: "Remove", needs: ["clamp_a"], min: 1, objective: "Remove the valve" },
    { id: "hose_b", beat: 9, stage: 2, word: "Remove", needs: ["clamp_b"], min: 1, objective: "Remove the valve" },
    { id: "hose_c", beat: 9, stage: 2, word: "Remove", needs: ["clamp_c"], min: 1, objective: "Remove the valve" },
    { id: "bolt_a", beat: 9, stage: 2, word: "Remove", needs: ["drained"], min: 2, objective: "Remove the valve" },
    { id: "bolt_b", beat: 9, stage: 2, word: "Remove", needs: ["drained"], min: 2, objective: "Remove the valve" },
    { id: "valve_out", beat: 9, stage: 2, word: "Remove", needs: ["hose_a", "hose_b", "hose_c", "bolt_a", "bolt_b"], min: 1, objective: "Remove the valve" },
    { id: "valve_in_vise", beat: 10, stage: 2, word: "Cut", needs: ["valve_out"], min: 1, objective: "Open it up" },
    { id: "sawn", beat: 10, stage: 2, word: "Cut", needs: ["valve_in_vise"], min: 6, objective: "Open it up" },
    { id: "halves_apart", beat: 10, stage: 2, word: "Open", needs: ["sawn"], min: 1, objective: "Open it up" },
    { id: "spring_seen", beat: 10, stage: 2, word: "Look", optional: true, needs: ["halves_apart"], min: 1, objective: "Look inside" },
    { id: "bore_seen", beat: 10, stage: 2, word: "Look", optional: true, needs: ["halves_apart"], min: 1, objective: "Look inside" },
    { id: "core_seen", beat: 10, stage: 2, word: "Look", needs: ["halves_apart"], min: 1, objective: "Look inside" },
    // Bridge until stages 3 and 4 (beats 11 to 30) are built: after the teardown the runtime orders the machined parts,
    // sleeps to their delivery and opens the box (the sim's walt_order and box_opened), which starts the assembly.
    { id: "walt_order", beat: 25, stage: 3, word: "Order", needs: ["spring_seen", "bore_seen", "core_seen"], min: 10, objective: "Order the machined parts" },
    { id: "box_opened", beat: 30, stage: 4, word: "Open", needs: ["walt_order"], min: 2, objective: "Open the parts box" },

    // Stage 5 (beat 37), fixed early so the world model can key the shipping box to it: the box waits on a shelf until fetched.
    { id: "box_fetched", beat: 37, stage: 5, word: "Fetch", afterStage: "tested", needs: [], min: 1, objective: "Get the shipping box" },
    // Beat 37 packed by hand. `handPack` rows run only with the hand-pack switch on; with it off the Pack button does all six.
    { id: "foam_in", beat: 37, stage: 5, word: "Pack", afterStage: "tested", handPack: true, needs: ["box_fetched"], min: 2, objective: "Pack it for Meridian" },
    { id: "valve_boxed", beat: 37, stage: 5, word: "Pack", afterStage: "tested", handPack: true, needs: ["foam_in"], min: 2, objective: "Pack it for Meridian" },
    { id: "card_in", beat: 37, stage: 5, word: "Pack", afterStage: "tested", handPack: true, needs: ["valve_boxed"], min: 2, objective: "Pack it for Meridian" },
    { id: "flaps_closed", beat: 37, stage: 5, word: "Pack", afterStage: "tested", handPack: true, needs: ["card_in"], min: 2, objective: "Pack it for Meridian" },
    { id: "box_taped", beat: 37, stage: 5, word: "Pack", afterStage: "tested", handPack: true, needs: ["flaps_closed"], min: 4, objective: "Pack it for Meridian" },
    { id: "label_on", beat: 37, stage: 5, word: "Pack", afterStage: "tested", handPack: true, needs: ["box_taped"], min: 3, objective: "Pack it for Meridian" }
  ];

  const STEP_MAP = {};
  for (let i = 0; i < STEPS.length; i++) STEP_MAP[STEPS[i].id] = STEPS[i];

  // Voices. kind: n narrator, p the player's inner voice, v a phone voice.
  // blocked: what an inner-voice line does when the narrator or a phone voice is playing.
  // pair: the line may follow the previous inner-voice line inside the 20 second gap.
  // noGap: the line ignores the 20 second gap altogether (the lead's ruling for "Coolant.").
  const LINES = {
    // The prologue (ACT1_STORY.md section 14). Every thought is placed by hand, so none waits on the 20 s gap.
    n_pro_open: { kind: "n", text: "Roger had worked the end of line four at Halvorsen Stamping for eleven years." },
    p_pro_early: { kind: "p", noGap: true, text: "Twenty minutes early. Again." },
    p_pro_flyer: { kind: "p", noGap: true, text: "That's new." },
    p_pro_nothing: { kind: "p", noGap: true, text: "Probably nothing." },
    p_pro_rhythm: { kind: "p", noGap: true, text: "Same bracket. Eleven years." },
    p_pro_stopped: { kind: "p", noGap: true, text: "That's not a jam." },
    v_pro_dale_office: { kind: "v", speaker: "Dale Pruitt", text: "Roger. Need you in the office a minute." },
    p_pro_minute: { kind: "p", noGap: true, text: "A minute." },
    v_pro_linda_seat: { kind: "v", speaker: "Linda Marsh", text: "Have a seat, Roger. This won't take long." },
    v_pro_linda_cut: { kind: "v", speaker: "Linda Marsh", text: "Due to lost volume, Halvorsen is eliminating twelve positions on the press lines, effective today." },
    v_pro_dale_work: { kind: "v", speaker: "Dale Pruitt", text: "It's not about your work." },
    p_pro_eleven: { kind: "p", noGap: true, text: "Eleven years." },
    v_pro_linda_envelope: { kind: "v", speaker: "Linda Marsh", text: "Your final check and severance details are in the envelope." },
    v_pro_linda_badge: { kind: "v", speaker: "Linda Marsh", text: "I'll need your badge." },
    v_pro_dale_sorry: { kind: "v", speaker: "Dale Pruitt", text: "I'm sorry, Roger." },
    p_pro_dont_look: { kind: "p", noGap: true, text: "Don't look at anybody." },
    p_pro_money: { kind: "p", noGap: true, text: "House payment's due on the first." },
    p_pro_badge: { kind: "p", noGap: true, text: "Can't even clock out." },
    p_pro_okay: { kind: "p", noGap: true, text: "Okay. Get to the car." },
    p_pro_gauge: { kind: "p", noGap: true, text: "No. Not today." },
    p_pro_kidding: { kind: "p", noGap: true, text: "You've got to be kidding me." },
    n_open_pro: { kind: "n", text: "He made it home with the needle in the red. By Saturday morning, the car was dripping on the floor." },
    n_open: { kind: "n", text: "They let you go on a Friday. By Saturday the car was leaking too." },
    n_bridge: { kind: "n", text: "He drew a better valve that weekend. A few days later, a machine shop delivered the parts." },
    n_wait: { kind: "n", text: "You had an hour to sit there. Mostly you thought about money." },
    p_not_condensation: { kind: "p", text: "That's not condensation.", blocked: "DROP" },
    p_coolant: { kind: "p", text: "Coolant.", blocked: "DROP", noGap: true },
    p_door_first_a: { kind: "p", text: "Door first.", blocked: "DROP" },
    p_door_first_b: { kind: "p", text: "Not with the door down.", blocked: "DROP" },
    p_door_first_c: { kind: "p", text: "Open the door.", blocked: "DROP" },
    p_still_cold: { kind: "p", text: "Still cold?", blocked: "DROP" },
    p_there: { kind: "p", text: "There.", blocked: "DROP" },
    p_plastic: { kind: "p", text: "Of course it's plastic.", blocked: "DROP" },
    p_sure_it_isnt: { kind: "p", text: "Sure it isn't.", blocked: "DROP" },
    p_too_hot_a: { kind: "p", text: "Too hot.", blocked: "DROP" },
    p_too_hot_b: { kind: "p", text: "Not yet.", blocked: "DROP" },
    p_too_hot_c: { kind: "p", text: "Give it time.", blocked: "DROP" },
    p_stuck_a: { kind: "p", text: "Come on.", blocked: "DROP" },
    p_stuck_b: { kind: "p", text: "Let go.", blocked: "DROP" },
    p_stuck_c: { kind: "p", text: "There it goes.", blocked: "DROP" },
    p_rusted: { kind: "p", text: "Rusted through.", blocked: "DROP" },
    p_chewed: { kind: "p", text: "Chewed up.", blocked: "DROP" },
    // The first hint of the discovery: it may follow another thought closely.
    p_huh: { kind: "p", text: "Huh.", blocked: "DROP", noGap: true }
  };

  const PLAYER_GAP_SEC = 20;
  const WAIT_MAX_SEC = 3;

  function createState() {
    return { version: VERSION, done: {}, order: [], flags: { doorOpen: false, lightOn: true, engineOn: false }, altIdx: {} };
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
    if (st.id === "drained" && !state.done.cooled) return "Let it cool";
    if (st.id === "manual_open" && !state.flags.lightOn) return "Turn the light on";
    return st.objective;
  }

  // David's voiced hint for each objective (ACT1_STORY.md section 13), played when the player stalls.
  const HINTS = {
    "Check on the car": ["h_check_car", "Go see about that car."],
    "Find what is dripping": ["h_find_drip", "Something's dripping under the front end."],
    "Check the fluid": ["h_check_fluid", "Dab that puddle. See what it is."],
    "Add dye and top up": ["h_add_dye", "Dye in the reservoir, then top it off."],
    "Raise the garage door": ["h_raise_door", "Get that big door up before you start her."],
    "Run the engine ten minutes": ["h_run_engine", "Let her idle ten minutes."],
    "Clip the thermometer on": ["h_clip_thermo", "Clip the thermometer on the upper hose."],
    "Shut it off": ["h_shut_off", "Go on and shut her off."],
    "Lower the garage door": ["h_lower_door", "Bring the door down. You need it dark."],
    "Make it dark": ["h_make_dark", "Kill the lights. Dye shows in the dark."],
    "Trace the glow": ["h_trace_glow", "Follow that glow with the flashlight."],
    "Turn the light on": ["h_light_on", "Get the lights back on."],
    "Read the manual": ["h_read_manual", "The manual's on the shelf. Read up first."],
    "Let it cool": ["h_let_cool", "Still too hot. Sit a spell and let it cool."],
    "Drain below the valve": ["h_drain", "Pan under the drain cock, then open it."],
    "Remove the valve": ["h_remove_valve", "Clamps, hoses, then the two bolts."],
    "Open it up": ["h_open_it", "Put it in the vise and saw it open."],
    "Look inside": ["h_look_inside", "Have a look at what's inside."],
    "Clean the brass core": ["h_clean_core", "Drop that core in the pot to clean it."],
    "Call for a part": ["h_call_part", "Call the dealer. Number's on the manual."],
    "Look in the pot": ["h_look_pot", "Go look in that pot."],
    "Take it out": ["h_take_out", "Fish it out with the tongs."],
    "Measure it": ["h_measure", "Thermometer and rule. Measure it proper."],
    "See if it is only yours": ["h_forum", "Check the forum on the laptop."],
    "Find the old one": ["h_old_one", "Your old one's in the coffee can."],
    "Call it a day": ["h_call_day", "That's enough for today. Head inside."],
    "Sketch the idea": ["h_sketch", "Get it down on paper."],
    "Build the first one": ["h_build_first", "Build one from what's in the bin."],
    "Test it": ["h_test", "Put it on the dyno."],
    "Stop the leak": ["h_stop_leak", "Fix that leak right this time."],
    "Test the second one": ["h_test_second", "Run the second one."],
    "Find why it sticks": ["h_why_sticks", "Pull it apart. Find why it sticks."],
    "Order the machined parts": ["h_order_parts", "Call Walt about the machined parts."],
    "Find a buyer": ["h_find_buyer", "Somebody's got to buy it. Start calling."],
    "Turn the bushing": ["h_bushing", "Turn that bushing on the lathe."],
    "Wait for Thursday": ["h_wait_thursday", "Nothing to do but wait on Thursday."],
    "Get the door": ["h_get_door", "Somebody's at the door."],
    "Name it": ["h_name_it", "Give it a name."],
    "Build the second one": ["h_build_second", "Now build the second one."],
    "Fit one to the car": ["h_fit_car", "Put one on the car."],
    "Check for leaks": ["h_check_leaks", "Check it for leaks."],
    "Pack it for Meridian": ["h_pack", "Pack it up for Meridian."],
    "Get some sleep": ["h_sleep", "Get some sleep."],
    "Answer the phone": ["h_phone", "Phone's ringing. Better get it."],
  };
  function getHint(state) {
    const h = HINTS[getObjective(state)];
    return h ? { id: h[0], text: h[1] } : null;
  }

  function isStageComplete(state, stage) {
    for (let i = 0; i < STEPS.length; i++) {
      if (STEPS[i].stage === stage && !STEPS[i].optional && !state.done[STEPS[i].id]) return false;
    }
    return true;
  }

  // Debug and proof scripts read the wall clock with this.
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
    const s = JSON.parse(JSON.stringify(state));
    s.altIdx = s.altIdx || {};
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
    if (sinceLast < PLAYER_GAP_SEC && !o.pair && !line.noGap && line.blocked !== "WAIT") return "drop";
    return "play";
  }

  return {
    VERSION: VERSION,
    STEPS: STEPS,
    STEP_MAP: STEP_MAP,
    LINES: LINES,
    PLAYER_GAP_SEC: PLAYER_GAP_SEC,
    WAIT_MAX_SEC: WAIT_MAX_SEC,
    createState: createState,
    canDo: canDo,
    nextStep: nextStep,
    getObjective: getObjective,
    HINTS: HINTS,
    getHint: getHint,
    isStageComplete: isStageComplete,
    formatClock: formatClock,
    pickAlternate: pickAlternate,
    voiceDecision: voiceDecision
  };
});
