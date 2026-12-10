// The prologue end to end on the stand-in spaces, through the runtime's test hooks (window.__EPIPHANY__.prologue):
// interact(anchor) runs what E runs there, enterZone(name, dx, dz) stands the player at a node, lookAt(name) turns
// to it. The developer switch (localStorage epiphany_dev_prologue = "1") is set before load.
// Usage: node prologue_run.mjs <out dir>   (serves from http://localhost:8931, dist/ of this worktree)
import { open } from "./lib.mjs";
const out = process.argv[2];
const g = await open({ init: () => localStorage.setItem("epiphany_dev_prologue", "1"), ready: () => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_PROLOGUE });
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
// 2. clock_in: the flyer, the locker, the time clock
await until("entrance", (v) => v.phase === "clock_in" && v.space === "plant_entrance"); await loaded("entrance"); await g.wait(2500); await shot("entrance");
await zone("plant_entrance_flyer"); await look("plant_entrance_flyer"); await heard("p_pro_flyer"); await shot("flyer"); await heard("p_pro_nothing");
await zone("plant_entrance_locker"); await look("plant_entrance_locker"); await act("plant_entrance_locker"); await g.wait(1200);
await zone("plant_entrance_time_clock"); await look("plant_entrance_time_clock"); await act("plant_entrance_time_clock"); await g.wait(300); await shot("clocked_in");
// 3. press: six brackets into the tub
await until("floor", (v) => v.phase === "press" && v.space === "plant_floor"); await g.wait(1800); await look("plant_floor_tub"); await shot("press");
for (let i = 0; i < 6; i++) { await until("bracket " + i, (v) => !v.carrying && v.moved === i, 20000); await act("plant_floor_out_conveyor"); await g.wait(400); if (i === 3) await shot("press_tub"); }
// 4. follow: the line stops, Dale comes over, the office door
await until("follow", (v) => v.phase === "follow"); await g.wait(2500); await shot("line_stopped");
await until("dale lines", (v) => v.ready.follow, 60000); await shot("dale_here");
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
await until("drive", (v) => v.phase === "drive" && v.drive >= 6, 60000); await shot("drive");
await until("drive 14 s", (v) => v.drive >= 14); await shot("drive_gauge");
await until("drive 21 s", (v) => v.drive >= 21); await shot("drive_steam");
await until("garage", (v) => v.phase === null, 30000);
await heard("n_open_pro", 180000); await g.wait(1500); await shot("garage_after");
const st = await g.page.evaluate(() => { const s = window.__EPIPHANY__.getState(); return { phase: s.phase, prologue: s.prologue, clock: s.clockMin, day: s.day }; });
console.log("game", JSON.stringify(st), "pose", JSON.stringify((await H("view")).pose));
console.log("voice:", proLog.join(","));
console.log("clock", await g.page.evaluate(() => window.EPIPHANY_ACT1.rt ? window.EPIPHANY_ACT1.rt.debug.clock() : null), "seconds", Math.round((Date.now() - t0) / 1000));
console.log("errs:", JSON.stringify(g.errs.slice(0, 8)));
await g.browser.close();
