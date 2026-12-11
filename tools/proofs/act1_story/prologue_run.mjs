// The prologue end to end on the stand-in spaces, through the runtime's test hooks (window.__EPIPHANY__.prologue):
// interact(anchor) runs what E runs there, enterZone(name, dx, dz) stands the player at a node, lookAt(name) turns
// to it. The developer switch (localStorage epiphany_dev_prologue = "1") is set before load.
// Usage: node prologue_run.mjs <out dir>   (serves from http://localhost:8931, dist/ of this worktree)
import { open } from "./lib.mjs";
import { readFileSync } from "node:fs";
const out = process.argv[2];
// The init script also records every voice, thought and hint call, and the HUD's task word, from the first frame:
// during the prologue nothing from the garage may play or show (checked at the end).
const init = () => {
  localStorage.setItem("epiphany_dev_prologue", "1");
  window.__calls = []; window.__words = {};
  const iv = setInterval(() => {
    const E = window.__EPIPHANY__, A = E && E.audio;
    if (!A || !E.getState) return;
    clearInterval(iv);
    ["playVoice", "playThought", "playHint"].forEach((fn) => {
      const o = A[fn];
      A[fn] = function (id) { const s = E.getState(); window.__calls.push({ fn: fn, id: id, phase: s && s.phase, seated: !!(E.fp && E.fp.isFocused()) }); return o.apply(this, arguments); };
    });
    setInterval(() => { const s = E.getState(), el = document.getElementById("objText"); if (s && s.phase === "prologue" && el) window.__words[el.textContent] = (window.__words[el.textContent] || 0) + 1; }, 250);
  }, 5);
};
// NO_DISCOVERY=1 runs it with the discovery switch off: Saturday is then the usual garage start (Assemble).
const NO_DISCOVERY = process.env.NO_DISCOVERY === "1";
const g = await open({ init, discovery: !NO_DISCOVERY, ready: () => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_PROLOGUE });
let n = 0;
const shot = async (name) => { n++; await g.shot(`${out}/p${String(n).padStart(2, "0")}_${name}.png`); };
let proLog = [];
const H = (fn, ...a) => g.page.evaluate(([fn, a]) => window.__EPIPHANY__.prologue ? window.__EPIPHANY__.prologue[fn](...a) : (fn === "view" ? { phase: null, ready: {} } : "gone"), [fn, a]);
const until = async (what, test, max = 60000) => {
  const t0 = Date.now();
  while (Date.now() - t0 < max) { const v = await H("view"); if (v.voiceLog) proLog = Array.from(new Set(proLog.concat(v.voiceLog))); if (test(v)) return v; await g.wait(150); }
  const v = await H("view"); console.log("TIMEOUT", what, "waiting for", v.waitingFor, JSON.stringify(v));
};
// Prologue lines are in the prologue runtime's log; n_open_pro is the discovery runtime's, once the garage is up.
const voiceLog = () => g.page.evaluate(() => { const P = window.__EPIPHANY__.prologue, R = window.EPIPHANY_ACT1 && window.EPIPHANY_ACT1.rt; return (P ? P.view().voiceLog : []).concat(R ? R.debug.voiceLog() : []); });
const heard = async (id, max = 40000) => { const t = Date.now(); while (Date.now() - t < max) { const l = await voiceLog(); if (l.length) proLog = Array.from(new Set(proLog.concat(l))); if (proLog.includes(id)) return; await g.wait(200); } console.log("never heard", id); };
const act = async (anchor) => { const r = await H("interact", anchor); if (r !== "ok") console.log("interact", anchor, r, JSON.stringify(await H("view"))); return r; };
const zone = async (name) => { const r = await H("approach", name); if (r !== "ok") console.log("approach", name, r); await g.wait(300); };
const loaded = async (what) => { for (let i = 0; i < 400; i++) { const l = await g.page.evaluate(() => window.__EPIPHANY__.getPrologueLoading && window.__EPIPHANY__.getPrologueLoading()); if (!l || !l.active) return; if (i % 50 === 0) console.log("loading", what, JSON.stringify(l).slice(0, 200)); await g.wait(300); } };
const look = async (name) => { await H("lookAt", name); await g.wait(500); };
const t0 = Date.now();
// 1. lot: seated in the dark, the opening line, out of the car, to the staff door
await until("lot seated", (v) => v.phase === "lot" && v.seated); await loaded("lot"); await g.wait(2500); await shot("lot_seat");
await heard("p_pro_early"); await H("standUp"); await g.wait(1200);
await look("plant_lot_entrance_door"); await shot("lot_standing");
await zone("plant_lot_entrance_door"); await look("plant_lot_entrance_door"); await act("plant_lot_entrance_door");
// 2. locker_room: the flyer, the talk at the locker room door, the change at the locker; clock_in: the time clock
await until("entrance", (v) => v.phase === "locker_room" && v.space === "plant_entrance"); await loaded("entrance"); await g.wait(2500); await shot("entrance");
await zone("plant_entrance_flyer"); await look("plant_entrance_flyer"); await heard("p_pro_flyer"); await shot("flyer"); await heard("p_pro_nothing");
await g.wait(2500);
const flyerHold = await g.page.evaluate(() => {
  const v = window.__EPIPHANY__.prologue.view();
  const b = document.getElementById("proShotBack");
  return { shot: v.shot, backVisible: !!(b && !b.classList.contains("hidden") && getComputedStyle(b).display !== "none") };
});
if (!(flyerHold.shot && flyerHold.shot.dir > 0 && flyerHold.backVisible)) console.log("flyer hold FAIL", JSON.stringify(flyerHold));
await g.page.keyboard.press("Escape");
await until("flyer dismissed", (v) => !v.shot, 10000);
const pausedAfterFlyer = await g.page.evaluate(() => document.body.classList.contains("fpPaused") || document.body.classList.contains("fpSettingsOpen"));
if (pausedAfterFlyer) console.log("flyer Esc opened pause menu FAIL");
await g.wait(400); await zone("plant_locker_player_listen"); await heard("v_lk_stan_doughnuts"); await shot("locker_talk");
await until("locker talk", (v) => v.ready.talk, 180000); await shot("locker_talk_done");
await zone("plant_entrance_locker"); await look("plant_entrance_locker"); await act("plant_entrance_locker");
await until("changed", (v) => v.phase === "clock_in", 20000); await g.wait(1500);
await zone("plant_entrance_time_clock"); await look("plant_entrance_time_clock"); await act("plant_entrance_time_clock"); await g.wait(300); await shot("clocked_in");
// 3. press: 5 brackets off Press 4's chute/belt into the parts box, pallet jack -> lift box -> Staging -> 9:00 clock -> cut to all_hands
await until("press", (v) => v.phase === "press" && v.space === "plant_floor" && v.moved === 0); await g.wait(1800);
await look("plant_floor_tub"); await shot("press");
for (let i = 0; i < 5; i++) {
  await until("press bracket " + i, (v) => !v.carrying && v.moved === i, 20000);
  await act("plant_floor_out_conveyor");
  await g.wait(400);
  if (i === 2) await shot("press_tub");
}
await until("get_jack", (v) => v.shiftStage === "get_jack", 15000);
await zone("plant_floor_pallet_jack"); await look("plant_floor_pallet_jack"); await shot("pallet_jack");
await act("plant_floor_pallet_jack");
await until("lift_box", (v) => v.shiftStage === "lift_box", 15000);
await zone("plant_floor_parts_box"); await look("plant_floor_parts_box");
await act("plant_floor_parts_box");
await until("drop_box", (v) => v.shiftStage === "drop_box" && v.carryingBox, 15000);
await zone("plant_floor_staging_bay"); await look("plant_floor_staging_bay"); await shot("staging_carry");
await act("plant_floor_staging_bay");
await until("clock_look", (v) => v.shiftStage === "clock_look", 15000);
await heard("p_pro_nine_oclock", 25000); await g.wait(600); await shot("clock_900");
// 4. all_hands: cut straight to the gathered meeting in the Break Room (plant_entrance), then follow Dale on plant_floor
await until("all_hands", (v) => v.phase === "all_hands" && v.space === "plant_entrance", 30000); await loaded("all_hands"); await g.wait(1500);
await heard("v_ah_mgr_staffing", 120000); await shot("all_hands");
await until("dale lines", (v) => v.phase === "follow" && v.space === "plant_floor" && v.ready.follow, 120000); await loaded("follow"); await g.wait(1200); await shot("dale_here");
await zone("plant_floor_office_door");
// 5 and 6. the office: the envelope, the badge
await until("take_envelope", (v) => v.phase === "take_envelope"); await g.wait(2500); await shot("office");
await until("envelope ready", (v) => v.ready.envelope, 90000); await act("plant_floor_envelope");
await until("return_badge", (v) => v.phase === "return_badge"); await until("badge ready", (v) => v.ready.badge, 30000); await shot("badge_asked");
await act("plant_floor_badge_drop");
// 7. walk_out: across the floor, the locker, past the time clock, the lot, the car
await until("walk_out standing", (v) => v.phase === "walk_out" && !v.seated, 30000); await g.wait(800);
await zone("plant_floor_office_door"); await heard("p_pro_dont_look"); await shot("walking_out");
await zone("plant_floor_door_entrance");
await until("entrance again", (v) => v.phase === "clear_locker" && v.space === "plant_entrance"); await loaded("entrance again"); await g.wait(1500); await shot("entrance_again");
await zone("plant_entrance_locker"); await look("plant_entrance_locker"); await act("plant_entrance_locker");
await until("bagged", (v) => v.ready.bagged); await heard("p_pro_money"); await shot("locker");
await zone("plant_entrance_time_clock"); await heard("p_pro_badge");
await zone("plant_entrance_door_lot");
await until("lot again", (v) => v.phase === "to_car" && v.space === "plant_lot"); await loaded("lot again"); await heard("p_pro_okay"); await shot("lot_back");
await zone("plant_lot_car_door"); await look("plant_lot_car_door"); await act("plant_lot_car_door");
// 8. drive: timed by the drive clock, which runs on game time
await until("drive", (v) => v.phase === "drive" && v.drive >= 6, 180000); await shot("drive");
await until("drive 14 s", (v) => v.drive >= 14); await shot("drive_gauge");
await until("drive 21 s", (v) => v.drive >= 21); await shot("drive_steam");
await until("garage", (v) => v.phase === null, 30000);
if (NO_DISCOVERY) {
  for (let i = 0; i < 600; i++) { if (await g.page.evaluate(() => { const s = window.__EPIPHANY__.getState(); return s.phase === "explore_garage" && !s.act1; })) break; await g.wait(300); }
  await g.wait(8000);
} else await heard("n_open_pro", 180000);
await g.wait(1500); await shot("garage_after");
const st = await g.page.evaluate(() => { const s = window.__EPIPHANY__.getState(); return { phase: s.phase, prologue: s.prologue, clock: s.clockMin, day: s.day }; });
console.log("game", JSON.stringify(st), "pose", JSON.stringify((await H("view")).pose));
console.log("voice:", proLog.join(","));
console.log("clock", await g.page.evaluate(() => window.EPIPHANY_ACT1 && window.EPIPHANY_ACT1.rt ? window.EPIPHANY_ACT1.rt.debug.clock() : null), "seconds", Math.round((Date.now() - t0) / 1000));
// Invariant: while the state is in the prologue, only prologue lines (p_pro_, v_pro_, n_pro_, and the locker room,
// PA and all-hands lines v_lk_, p_lk_, v_pa_, v_ah_, p_ah_) play, and the HUD shows only prologue task words.
const rec = await g.page.evaluate(() => ({ calls: window.__calls, words: window.__words }));
// The HUD's objective text must be a prologue phase's word or text (sim.js PROLOGUE_PHASES). The controls hint
// (hint_keys) may play once the player is on foot, never seated in the car.
const simSrc = readFileSync(new URL("../../../sim.js", import.meta.url), "utf8");
const block = simSrc.slice(simSrc.indexOf("const PROLOGUE_PHASES = ["), simSrc.indexOf("];", simSrc.indexOf("const PROLOGUE_PHASES = [")));
const PRO_TEXT = [...block.matchAll(/(?:word|text): "([^"]*)"/g)].map((m) => m[1]);
const strayCalls = rec.calls.filter((c) => c.phase === "prologue" && !/^((p|v|n)_pro_|(p|v)_(lk|ah)_|v_pa_|p_look_(lot|clock|locker)$)/.test(c.id) && !(c.id === "hint_keys" && !c.seated));
const strayWords = Object.keys(rec.words).filter((w) => PRO_TEXT.indexOf(w.trim()) === -1);
console.log("prologue invariant:", strayCalls.length || strayWords.length ? "FAIL" : "PASS", JSON.stringify({ strayCalls: strayCalls.slice(0, 8), strayWords: strayWords, words: rec.words }));
console.log("errs:", JSON.stringify(g.errs.slice(0, 8)));
await g.browser.close();
