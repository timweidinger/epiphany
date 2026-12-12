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
  // pair: the line may follow the previous inner-voice line inside the 30 second gap.
  // noGap: the line ignores the 30 second gap altogether (the lead's ruling for "Coolant.").
  const LINES = {
    // The prologue (ACT1_STORY.md section 14). Every thought is placed by hand, so none waits on the 30 s gap.
    n_pro_open: { kind: "n", text: "Roger had worked the end of line four at Halvorsen Stamping for eleven years." },
    p_pro_early: { kind: "p", noGap: true, text: "Twenty minutes early. Again." },
    p_pro_flyer: { kind: "p", noGap: true, text: "That's new." },
    p_pro_nothing: { kind: "p", noGap: true, text: "Probably nothing." },
    p_pro_rhythm: { kind: "p", noGap: true, text: "Same bracket. Eleven years." },
    p_pro_nine_oclock: { kind: "v", speaker: "Roger", text: "Well... time for that all hands meeting. Let's see what this is all about." },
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
    // The longer plant opening (ACT1_STORY.md section 14.1): the locker room, the PA, the all-hands.
    v_lk_stan_doughnuts: { kind: "v", speaker: "Stan Dombrowski", text: "I'm telling you, it's doughnuts. Nobody calls an all-hands at nine in the morning without doughnuts." },
    v_lk_devon_contract: { kind: "v", speaker: "Devon Price", text: "Or it's the Meridian contract. My cousin in shipping says they had suits walking press three all week." },
    v_lk_marek_suits: { kind: "v", speaker: "Marek Nowak", text: "Suits walk the floor when they're buying. Or when they're selling. Never when they're handing out raises." },
    v_lk_hector_house: { kind: "v", speaker: "Hector Ruiz", text: "Don't say selling. Rosa just put the deposit down on the bigger house." },
    v_lk_stan_bathrooms: { kind: "v", speaker: "Stan Dombrowski", text: "Relax. Whoever buys us still needs somebody who knows where the bathrooms are." },
    v_lk_devon_quarter: { kind: "v", speaker: "Devon Price", text: "Could be bonuses. We beat the quarter. It said so right on the board." },
    v_lk_marek_four: { kind: "v", speaker: "Marek Nowak", text: "Kid, I've sat through four of these. Good news, they put in your check. Bad news, they call a meeting." },
    p_lk_suits: { kind: "p", noGap: true, text: "Never saw a suit on our floor." },
    v_lk_hector_friday: { kind: "v", speaker: "Hector Ruiz", text: "Then why nine o'clock? Bad news they do on a Friday afternoon." },
    v_lk_marek_friday: { kind: "v", speaker: "Marek Nowak", text: "It's Friday, Hector." },
    v_lk_stan_rog: { kind: "v", speaker: "Stan Dombrowski", text: "Rog. You settle it. Doughnuts or the axe?" },
    v_lk_marek_coffee: { kind: "v", speaker: "Marek Nowak", text: "Leave him be. Man hasn't had his coffee." },
    p_lk_doughnuts: { kind: "p", noGap: true, text: "Doughnuts. Let it be doughnuts." },
    v_pa_allhands: { kind: "v", speaker: "Dale Pruitt", text: "Line four, shut it down. All hands to the break area. Five minutes." },
    v_ah_mgr_morning: { kind: "v", speaker: "Glen Whitlock", text: "Morning, everybody. I'll keep this short. I know the line doesn't run itself." },
    v_ah_mgr_year: { kind: "v", speaker: "Glen Whitlock", text: "It's been a hard year for this whole industry. Orders are down, steel is up. You've all seen it." },
    v_ah_mgr_leaner: { kind: "v", speaker: "Glen Whitlock", text: "Corporate has asked every plant to find a leaner way forward. And Halvorsen is going to come out of this stronger." },
    v_ah_mgr_staffing: { kind: "v", speaker: "Glen Whitlock", text: "Part of that means some adjustments to staffing. Your supervisors will be speaking with some of you today. Individually." },
    v_ah_mgr_thanks: { kind: "v", speaker: "Glen Whitlock", text: "I want to thank every one of you for what you give this place. That's all. Have a safe day." },
    v_ah_marek: { kind: "v", speaker: "Marek Nowak", text: "There it is." },
    v_ah_hector: { kind: "v", speaker: "Hector Ruiz", text: "Individually. What's individually mean?" },
    v_ah_stan: { kind: "v", speaker: "Stan Dombrowski", text: "Means no doughnuts." },
    p_ah_who: { kind: "p", noGap: true, text: "Leaner. They never say who." },
    n_open_pro: { kind: "n", text: "He made it home with the needle in the red. By Saturday morning, the car was dripping on the floor." },
    n_open: { kind: "n", text: "They let you go on a Friday. By Saturday the car was leaking too." },
    n_bridge: { kind: "n", text: "He drew a better valve that weekend. A few days later, a machine shop delivered the parts." },
    n_wait: { kind: "n", text: "You had an hour to sit there. Mostly you thought about money." },
    p_not_condensation: { kind: "p", text: "That's not condensation.", blocked: "DROP" },
    p_coolant: { kind: "p", text: "Coolant.", blocked: "DROP", noGap: true },
    // The answer to the player's own refused try (the engine with the door down), so it never waits on the gap.
    p_door_first_a: { kind: "p", text: "Door first.", blocked: "DROP", noGap: true },
    p_door_first_b: { kind: "p", text: "Not with the door down.", blocked: "DROP", noGap: true },
    p_door_first_c: { kind: "p", text: "Open the door.", blocked: "DROP", noGap: true },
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
    // What he sees inside the valve: the inspection lines never wait on the gap (the lead's ruling).
    p_rusted: { kind: "p", text: "Rusted through.", blocked: "DROP", noGap: true },
    p_chewed: { kind: "p", text: "Chewed up.", blocked: "DROP", noGap: true },
    // The first hint of the discovery: it may follow another thought closely.
    p_huh: { kind: "p", text: "Huh.", blocked: "DROP", noGap: true },
    // More of Roger's inner voice (approved by the lead): looking at things, quiet stretches, and beat reactions.
    p_look_stub: { kind: "p", text: "Twenty-four hundred. That's it.", blocked: "DROP" },
    p_look_bills: { kind: "p", text: "Power, phone, gas. All due.", blocked: "DROP" },
    p_look_photo: { kind: "p", text: "Haven't told them yet.", blocked: "DROP" },
    p_look_phone: { kind: "p", text: "Should call somebody. Not yet.", blocked: "DROP" },
    p_look_car: { kind: "p", text: "Fifteen years. Don't quit on me now.", blocked: "DROP" },
    p_look_valve: { kind: "p", text: "Twelve dollars of plastic. Figures.", blocked: "DROP" },
    p_look_calendar: { kind: "p", text: "First of the month. Close.", blocked: "DROP" },
    p_look_lot: { kind: "p", text: "Same spot as always.", blocked: "DROP" },
    p_look_clock: { kind: "p", text: "Punched that thing ten thousand times.", blocked: "DROP" },
    p_look_locker: { kind: "p", text: "Not much to show for it.", blocked: "DROP" },
    p_look_notebook: { kind: "p", text: "Dad's handwriting. Still neat.", blocked: "DROP" },
    p_look_vise: { kind: "p", text: "Dad's vise. Still square.", blocked: "DROP" },
    p_look_dyno: { kind: "p", text: "Haven't fired this up in years.", blocked: "DROP" },
    p_quiet_1: { kind: "p", text: "Should've seen it coming.", blocked: "DROP" },
    p_quiet_2: { kind: "p", text: "One thing at a time.", blocked: "DROP" },
    p_quiet_3: { kind: "p", text: "Fix the car first.", blocked: "DROP" },
    p_quiet_4: { kind: "p", text: "Hands still smell like oil.", blocked: "DROP" },
    p_quiet_5: { kind: "p", text: "Monday's going to be strange.", blocked: "DROP" },
    p_quiet_6: { kind: "p", text: "Twenty-four hundred won't last.", blocked: "DROP" },
    p_quiet_7: { kind: "p", text: "Stamping brackets. Great resume.", blocked: "DROP" },
    p_quiet_8: { kind: "p", text: "Could pick up nights somewhere.", blocked: "DROP" },
    p_quiet_9: { kind: "p", text: "Dad would've figured this out.", blocked: "DROP" },
    p_quiet_10: { kind: "p", text: "Don't think about Monday.", blocked: "DROP" },
    p_quiet_11: { kind: "p", text: "Coffee first. Then panic.", blocked: "DROP" },
    p_quiet_12: { kind: "p", text: "Quiet without the presses.", blocked: "DROP" },
    p_beat_manual: { kind: "p", text: "Diagram's no help.", blocked: "DROP" },
    p_beat_quote: { kind: "p", text: "Three eighty-nine. For that?", blocked: "DROP" },
    p_beat_saw: { kind: "p", text: "Let's see your insides.", blocked: "DROP" },
    p_beat_spring: { kind: "p", text: "That spring's half gone.", blocked: "DROP" },
    p_beat_bore: { kind: "p", text: "Bare plastic bore. That's why.", blocked: "DROP" },
    p_beat_drawing: { kind: "p", text: "Cup, pin, spool, body.", blocked: "DROP" },
    p_fit_backwards: { kind: "p", text: "Wrong way round.", blocked: "DROP" },
    p_fit_seat: { kind: "p", text: "Doesn't seat.", blocked: "DROP" },
    p_fit_tight: { kind: "p", text: "Too tight. Back it off.", blocked: "DROP" },
    p_fit_force: { kind: "p", text: "Don't force it.", blocked: "DROP" },
    p_fit_snug: { kind: "p", text: "That's snug.", blocked: "DROP" },
    p_fit_next: { kind: "p", text: "Good. Next.", blocked: "DROP" },
    p_fit_half: { kind: "p", text: "Halfway. Don't get cocky.", blocked: "DROP" },
    p_fit_last: { kind: "p", text: "Last one.", blocked: "DROP" },
    p_dyno_watch: { kind: "p", text: "Okay. Watch the pin.", blocked: "DROP" },
    p_dyno_towel: { kind: "p", text: "Towel's still clean.", blocked: "DROP" },
    p_dyno_again: { kind: "p", text: "Run it again.", blocked: "DROP" },
    p_dyno_numbers: { kind: "p", text: "Write that down.", blocked: "DROP" },
    p_drive_needle: { kind: "p", text: "Needle's sitting right. Finally.", blocked: "DROP" },
    p_drive_quiet: { kind: "p", text: "Engine sounds happy.", blocked: "DROP" }
  };

  // Look-at thoughts, once per save each: the node names (any one counts) and where they are. A thought plays when the
  // crosshair rests on the thing for LOOK_DWELL_SEC within LOOK_DIST_M. seated: only from the car seat (the lot).
  const LOOK_AT = {
    p_look_stub: { space: "garage", nodes: ["act1_pay_stub"] },
    p_look_bills: { space: "garage", nodes: ["bench_bills"] },
    p_look_photo: { space: "garage", nodes: ["shelf_family_photo"] },
    p_look_phone: { space: "garage", nodes: ["prop_phone", "prop_phone_handset"] },
    p_look_car: { space: "garage", nodes: ["prop_car"] },
    p_look_valve: { space: "garage", nodes: ["stock_valve"] },
    p_look_calendar: { space: "garage", nodes: ["wall_calendar"] },
    p_look_notebook: { space: "garage", nodes: ["act1_notebook"] },
    p_look_vise: { space: "garage", nodes: ["bench_vise"] },
    p_look_dyno: { space: "garage", nodes: ["prop_dyno_rig", "prop_dyno_gauge"] },
    p_look_lot: { space: "plant_lot", nodes: ["plant_lot_entrance_door"], seated: true },
    p_look_clock: { space: "plant_entrance", nodes: ["plant_entrance_time_clock"] },
    p_look_locker: { space: "plant_entrance", nodes: ["plant_entrance_locker"] }
  };
  const LOOK_DWELL_SEC = 0.8;
  const LOOK_DIST_M = 3;

  // Quiet-moment thoughts, each once per save, in order: after QUIET_SEC (a random point in the range) with no voice.
  const QUIET = ["p_quiet_1", "p_quiet_2", "p_quiet_3", "p_quiet_4", "p_quiet_5", "p_quiet_6", "p_quiet_7", "p_quiet_8", "p_quiet_9", "p_quiet_10", "p_quiet_11", "p_quiet_12"];
  const QUIET_SEC = [40, 60];

  // Beat reactions that follow a step's own line (as a pair), and reactions to game events (epiphany:fit, epiphany:dyno).
  const STEP_FOLLOW = { manual_open: "p_beat_manual", valve_in_vise: "p_beat_saw", spring_seen: "p_beat_spring", bore_seen: "p_beat_bore" };
  const EVENT_THOUGHTS = {
    fit_backwards: "p_fit_backwards", fit_seat: "p_fit_seat", fit_tight: "p_fit_tight", fit_force: "p_fit_force",
    fit_ok: ["p_fit_snug", "p_fit_next"], fit_half: "p_fit_half", fit_last: "p_fit_last",
    dyno_start: "p_dyno_watch", dyno_dry: "p_dyno_towel", dyno_fail: "p_dyno_again", dyno_pass: "p_dyno_numbers",
    dealer_quote: "p_beat_quote", sketch_drawn: "p_beat_drawing", drive_fixed: ["p_drive_needle", "p_drive_quiet"]
  };

  // Records a once-per-save thought as heard (returns the same state when it already was).
  function markHeard(state, id) {
    if (state.heard && state.heard[id]) return state;
    const out = Object.assign({}, state, { heard: Object.assign({}, state.heard || {}) });
    out.heard[id] = true;
    return out;
  }
  // The next quiet thought not yet heard in this save, or null.
  function nextQuiet(state) {
    const h = state.heard || {};
    for (let i = 0; i < QUIET.length; i++) if (!h[QUIET[i]]) return QUIET[i];
    return null;
  }

  const PLAYER_GAP_SEC = 30;
  const WAIT_MAX_SEC = 3;

  function createState() {
    return { version: VERSION, done: {}, order: [], flags: { doorOpen: false, lightOn: true, engineOn: false }, altIdx: {}, heard: {} };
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

  // Concise grounded text notices for optional non-blocking prologue micro-interactions (no voice calls).
  const PROLOGUE_NOTICES = {
    lot_smoker: [
      "First shift trickling in. Nobody talks much before six.",
      "Half a pack before the bell. Same corner every morning."
    ],
    lot_notice: "1st Shift: 6:00 AM to 2:30 PM. Badge required past this door.",
    lot_dash: [
      "5:41 AM. Thermos is still hot. Twenty minutes to clock in.",
      "Quarter tank of gas. Heater core barely blowing warm."
    ],
    entrance_safety: {
      early: "212 days without a lost-time injury. Last reset was Marek's thumb on Press 2.",
      leave: "212 days without a lost-time injury. Still reads 212."
    },
    entrance_coffee: "Half a pot of dark roast left from third shift. Smells burnt.",
    entrance_break_window: {
      early: "Empty tables and the hum of the fridge. No doughnuts out.",
      leave: "Chairs pushed in. Coffee pot is down to a dark ring."
    },
    entrance_locker_photo: "Polaroid taped inside the door. Lake trip, three summers back.",
    entrance_locker_thermos: "Dented green steel thermos. Still warm from the kitchen counter.",
    floor_board: {
      press: "LINE 4 / 1ST SHIFT: Shift target 9,600 brackets (1,200/hr).",
      mid: "LINE 4 / 1ST SHIFT: Shift target 9,600 brackets (1,200/hr). All-hands at 9:00.",
      stopped: "LINE 4 / 1ST SHIFT: Line stopped at 08:55. All-hands at 9:00 on the board."
    },
    floor_cooler: "Lukewarm tap water in a paper cone. Stack of cups is half gone.",
    floor_safety: "212 days without a lost-time injury. Hearing protection mandatory past the yellow line.",
    drive_gauge: [
      "Needle drops a hair, then climbs right back.",
      "Not a stuck gauge. She is running hot."
    ],
    drive_hazards_on: "Hazard flashers on.",
    drive_hazards_off: "Hazard flashers off."
  };

  return {
    VERSION: VERSION,
    STEPS: STEPS,
    STEP_MAP: STEP_MAP,
    LINES: LINES,
    PROLOGUE_NOTICES: PROLOGUE_NOTICES,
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
    voiceDecision: voiceDecision,
    LOOK_AT: LOOK_AT,
    LOOK_DWELL_SEC: LOOK_DWELL_SEC,
    LOOK_DIST_M: LOOK_DIST_M,
    QUIET: QUIET,
    QUIET_SEC: QUIET_SEC,
    STEP_FOLLOW: STEP_FOLLOW,
    EVENT_THOUGHTS: EVENT_THOUGHTS,
    markHeard: markHeard,
    nextQuiet: nextQuiet
  };
});
