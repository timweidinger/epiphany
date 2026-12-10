// Jumps the prologue to a floor scene on epi-plant's real floor and reports the floor nodes the runtime uses.
import { open } from "./lib.mjs";
const out = process.argv[2], to = process.argv[3] || "follow";
const g = await open({ init: () => localStorage.setItem("epiphany_dev_prologue", "1"), ready: () => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_PROLOGUE });
const H = (fn, ...a) => g.page.evaluate(([fn, a]) => window.__EPIPHANY__.prologue ? window.__EPIPHANY__.prologue[fn](...a) : null, [fn, a]);
const until = async (t, max = 120000) => { const t0 = Date.now(); while (Date.now() - t0 < max) { const v = await H("view"); if (v && t(v)) return v; await g.wait(200); } console.log("TIMEOUT", JSON.stringify(await H("view")).slice(0, 300)); };
await until((v) => v.phase === "lot" && v.seated);
console.log("jump", await H("jumpTo", to));
await until((v) => v.space === "plant_floor");
await g.wait(4000);
console.log(JSON.stringify(await H("inspect", ["plant_floor_spawn", "plant_floor_station", "plant_floor_out_conveyor", "plant_floor_part_spawn", "plant_floor_conveyor_end", "plant_floor_tub", "plant_floor_andon", "plant_floor_dale_start", "plant_floor_supervisor_stop", "plant_floor_office_door", "plant_floor_office_desk", "plant_floor_office_chair_player", "plant_floor_linda", "plant_floor_envelope", "plant_floor_badge_drop", "plant_floor_door_entrance"])));
console.log("view", JSON.stringify(await H("view")).slice(0, 400));
await g.shot(`${out}/f_${to}.png`);
await g.wait(8000); await g.shot(`${out}/f_${to}_8s.png`);
console.log("view8", JSON.stringify(await H("view")).slice(0, 300));
console.log("errs", JSON.stringify(g.errs.slice(0, 5)));
await g.browser.close();
