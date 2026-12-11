// Wayfinding at every walking step of the opening and at the garage start (act1_wayfind.js): the cyan cue on the
// destination, the place line under the task word, the edge arrow when it is off screen (turned away), the cue faded
// once close and looking, and the 20 s stall hint as text. Each shot logs the wayfinding state.
// Usage: node wayfind_phases.mjs <out dir>   (serves from http://localhost:8931, dist/ of this worktree)
import { open } from "./lib.mjs";
const out = process.argv[2];
const g = await open({ ready: () => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_PROLOGUE });
const H = (fn, ...a) => g.page.evaluate(([fn, a]) => window.__EPIPHANY__.prologue ? window.__EPIPHANY__.prologue[fn](...a) : (fn === "view" ? { phase: null, ready: {} } : "gone"), [fn, a]);
const W = () => g.page.evaluate(() => window.__EPIPHANY__.hud.wayfind());
let n = 0;
const shot = async (name) => {
  n++; await g.shot(`${out}/w${String(n).padStart(2, "0")}_${name}.png`);
  console.log(name.padEnd(22), JSON.stringify(await W()));
};
const until = async (what, test, max = 90000) => {
  const t0 = Date.now();
  while (Date.now() - t0 < max) { const v = await H("view"); if (test(v)) return v; await g.wait(150); }
  console.log("TIMEOUT", what, JSON.stringify(await H("view")));
};
const loaded = async () => { for (let i = 0; i < 400; i++) { const l = await g.page.evaluate(() => window.__EPIPHANY__.getPrologueLoading && window.__EPIPHANY__.getPrologueLoading()); if (!l || !l.active) return; await g.wait(300); } };
// Frames advance only while something asks for them: screenshots keep the cue's fade running.
const settle = async (ms) => { const t0 = Date.now(); while (Date.now() - t0 < ms) await g.page.screenshot({ path: `${out}/_tick.png` }); };
const turn = async (rad) => { await g.page.evaluate((rad) => { const F = window.__EPIPHANY__.fp, p = F.getPose(); F.setPose({ x: p.x, z: p.z, yaw: p.yaw + rad, pitch: 0 }); }, rad); await settle(1200); };
const act = async (a) => { const r = await H("interact", a); if (r !== "ok") console.log("interact", a, r); };
const zone = async (a) => { const r = await H("approach", a); if (r !== "ok") console.log("approach", a, r); await settle(1500); };
// Start, turned away, close and looking: the three states of one walking step.
const step = async (name, anchor) => { await settle(1500); await shot(name); await turn(Math.PI * 0.75); await shot(name + "_away"); await zone(anchor); await H("lookAt", anchor); await settle(1500); await shot(name + "_there"); };

await until("lot", (v) => v.phase === "lot" && v.seated); await loaded(); await settle(3000); await shot("lot_seated");
await H("standUp"); await settle(1500);
// The stall hint: 21 s standing still at the car.
const t0 = Date.now(); while (Date.now() - t0 < 22000) await g.page.screenshot({ path: `${out}/_tick.png` });
await shot("lot_stalled");
console.log("hint text:", JSON.stringify(await g.page.evaluate(() => [document.getElementById("subtitleBar").textContent.trim(), document.getElementById("noticeLine").textContent.trim()])));
await step("lot", "plant_lot_entrance_door"); await act("plant_lot_entrance_door");
await until("clock_in", (v) => v.phase === "clock_in" && v.space === "plant_entrance"); await loaded();
await step("clock_in", "plant_entrance_time_clock"); await act("plant_entrance_time_clock");
await until("press", (v) => v.phase === "press" && v.space === "plant_floor"); await loaded(); await settle(2000); await shot("press");
for (let i = 0; i < 6; i++) { await until("bracket " + i, (v) => !v.carrying && v.moved === i, 20000); await act("plant_floor_out_conveyor"); await g.wait(400); }
await until("follow ready", (v) => v.phase === "follow" && v.ready.follow);
await settle(1500); await shot("follow_dale"); await turn(Math.PI); await shot("follow_dale_away");
await zone("plant_floor_office_door");
await until("envelope", (v) => v.phase === "take_envelope" && v.ready.envelope); await settle(1500); await shot("office_envelope"); await act("plant_floor_envelope");
await until("badge", (v) => v.phase === "return_badge" && v.ready.badge); await settle(1500); await shot("office_badge"); await act("plant_floor_badge_drop");
await until("walk_out", (v) => v.phase === "walk_out" && !v.seated); await step("walk_out", "plant_floor_door_entrance");
await until("clear_locker", (v) => v.phase === "clear_locker" && v.space === "plant_entrance"); await loaded();
await step("locker", "plant_entrance_locker"); await act("plant_entrance_locker");
await until("bagged", (v) => v.ready.bagged); await settle(2500); await H("lookAt", "plant_entrance_time_clock"); await shot("lot_door_from_locker");
await zone("plant_entrance_door_lot");
await until("to_car", (v) => v.phase === "to_car" && v.space === "plant_lot"); await loaded();
await step("to_car", "plant_lot_car_door"); await act("plant_lot_car_door");
await until("drive", (v) => v.phase === "drive", 60000); await settle(4000); await shot("drive_no_cue");
await until("garage", (v) => v.phase === null, 120000);
for (let i = 0; i < 400; i++) { if (await g.page.evaluate(() => { const R = window.EPIPHANY_ACT1 && window.EPIPHANY_ACT1.rt; return !!(R && R.isActive()); })) break; await g.wait(300); }
await settle(6000); await shot("garage_start");
await turn(Math.PI); await shot("garage_start_away");
console.log("errs:", JSON.stringify(g.errs.slice(0, 8)));
await g.browser.close();
