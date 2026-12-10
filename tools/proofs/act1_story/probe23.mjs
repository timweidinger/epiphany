// From the lot to the press floor through the hooks, then unload brackets and report each step.
import { open } from "./lib.mjs";
const g = await open({ init: () => localStorage.setItem("epiphany_dev_prologue", "1"), ready: () => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_PROLOGUE });
const H = (fn, ...a) => g.page.evaluate(([fn, a]) => window.__EPIPHANY__.prologue[fn](...a), [fn, a]);
const until = async (t) => { for (let i = 0; i < 300; i++) { const v = await H("view"); if (t(v)) return v; await g.wait(200); } };
await until((v) => v.phase === "lot" && v.seated); await g.wait(9000);
await H("standUp"); await g.wait(800); await H("approach", "plant_lot_entrance_door"); console.log("door", await H("interact", "plant_lot_entrance_door"));
await until((v) => v.phase === "clock_in" && v.space === "plant_entrance"); await g.wait(1500);
await H("approach", "plant_entrance_time_clock"); console.log("clock", await H("interact", "plant_entrance_time_clock"));
await until((v) => v.phase === "press" && v.space === "plant_floor"); await g.wait(2000);
for (let i = 0; i < 8; i++) {
  const r = await H("interact", "plant_floor_out_conveyor");
  const t0 = await g.page.evaluate(() => performance.now());
  await g.wait(1500);
  const v = await H("view");
  console.log(i, r, "moved", v.moved, "phase", v.phase, "t", v.t, "tweens", v.tweens, "carrying", v.carrying);
}
console.log("errs", JSON.stringify(g.errs.slice(0, 6)));
await g.browser.close();
