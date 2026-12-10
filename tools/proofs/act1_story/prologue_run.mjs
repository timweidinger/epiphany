// The prologue end to end on the stand-in rooms: every phase advances through the same E actions a player uses.
// Usage: node prologue_run.mjs <out dir>   (serves from http://localhost:8931, dist/ of this worktree)
import { open } from "./lib.mjs";
const out = process.argv[2];
const g = await open({ init: () => localStorage.setItem("epiphany_dev_prologue", "1") });
let n = 0;
const shot = async (name) => { n++; await g.shot(`${out}/p${String(n).padStart(2, "0")}_${name}.png`); };
const pro = () => g.dbg("prologue");
const until = async (what, test, max = 60000) => {
  const t0 = Date.now();
  while (Date.now() - t0 < max) { const v = await pro(); if (test(v)) return v; await g.wait(150); }
  console.log("TIMEOUT", what, JSON.stringify(await pro()));
};
const use = async (id) => { const r = await g.dbg("use", "pro_" + id); if (r !== "ok") console.log("use", id, r, JSON.stringify(await pro())); return r; };
const t0 = Date.now();
await until("lot", (v) => v.phase === "lot");
const heard = async (id, max = 40000) => { const t = Date.now(); while (Date.now() - t < max) { if ((await g.dbg("voiceLog")).includes(id)) return; await g.wait(200); } console.log("never heard", id); };
for (let i = 0; i < 100; i++) { const st = await g.dbg("station"); if (st && st.k >= 1) break; await g.wait(150); }
await g.wait(500); await shot("lot_seat");
await heard("p_pro_early");
await use("car_door"); for (let i = 0; i < 100; i++) { const st = await g.dbg("station"); if (st && st.k >= 1) break; await g.wait(150); } await shot("lot_door");
await use("staff_door"); await until("clock_in", (v) => v.phase === "clock_in" && v.spot === "clock"); await heard("p_pro_flyer"); await g.wait(800); await shot("clock_flyer"); await heard("p_pro_nothing");
await use("locker"); await g.wait(2400);
await use("time_clock"); await g.wait(600); await shot("clocked_in");
await until("press", (v) => v.phase === "press"); await g.wait(5400); await shot("press_work");
for (let i = 0; i < 6; i++) { await use("bracket"); await g.wait(1100); if (i === 3) await shot("press_tub"); }
await until("follow", (v) => v.phase === "follow"); await g.wait(1500); await shot("line_stopped");
await until("dale lines", (v) => v.ready.follow, 40000); await shot("dale_here");
await use("dale"); await until("take_envelope", (v) => v.phase === "take_envelope");
await g.wait(3500); await shot("office");
await until("envelope ready", (v) => v.ready.envelope, 60000); await use("envelope");
await until("return_badge", (v) => v.phase === "return_badge"); await g.wait(800); await shot("envelope_taken");
await until("badge ready", (v) => v.ready.badge, 20000); await shot("badge_asked"); await use("desk");
await until("walk_out", (v) => v.phase === "walk_out");
await until("locker ready", (v) => v.ready.locker, 30000); await shot("aisle");
await use("locker"); await g.wait(6400); await use("locker"); await g.wait(1500); await shot("locker_bag");
await until("outside", (v) => v.spot === "outside", 30000); await g.wait(1500); await shot("lot_back");
await use("car_door");
// The drive runs on game time, which lags real time in headless runs: time the frames by the drive clock.
await until("drive 6 s", (v) => v.drive >= 6); await shot("drive");
await until("drive 14 s", (v) => v.drive >= 14); await shot("drive_gauge");
await until("drive 21 s", (v) => v.drive >= 21); await shot("drive_steam");
await until("garage", (v) => v.phase === null, 30000);
for (let i = 0; i < 100 && !(await g.dbg("voiceLog")).includes("n_open_pro"); i++) await g.wait(200);
await g.wait(1500); await shot("garage_after");
const st = await g.page.evaluate(() => { const s = window.__EPIPHANY__.getState ? window.__EPIPHANY__.getState() : null; return s ? { phase: s.phase, prologue: s.prologue, clock: s.clockMin, day: s.day } : null; });
console.log("game", JSON.stringify(st));
console.log("voice:", (await g.dbg("voiceLog")).join(","));
console.log("clock", await g.dbg("clock"), "seconds", Math.round((Date.now() - t0) / 1000));
console.log("errs:", JSON.stringify(g.errs.slice(0, 8)));
await g.browser.close();
