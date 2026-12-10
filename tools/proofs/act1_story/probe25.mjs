// Jumps the prologue to the drive and reports the car from the driver's seat (hood, visors, prop rods, eye), with shots at 3, 14 and 21 s.
import { open } from "./lib.mjs";
const out = process.argv[2];
const g = await open({ init: () => localStorage.setItem("epiphany_dev_prologue", "1"), ready: () => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_PROLOGUE });
const H = (fn, ...a) => g.page.evaluate(([fn, a]) => window.__EPIPHANY__.prologue ? window.__EPIPHANY__.prologue[fn](...a) : null, [fn, a]);
const until = async (t, max = 120000) => { const t0 = Date.now(); while (Date.now() - t0 < max) { const v = await H("view"); if (v && t(v)) return v; await g.wait(200); } console.log("TIMEOUT"); };
await until((v) => v.phase === "lot" && v.seated);
console.log("jump", await H("jumpTo", "drive"));
await until((v) => v.drive >= 3);
const names = ["car_hood", "car_seat_eye_fl", "car_stand_fl", "car_sun_visors", "hood_prop_rod", "hood_prop_rod_pivot", "hood_prop_rod_stowed", "car_steam_emitter", "car_glass_windshield", "car_gauge_temp_needle", "car_dash", "car_body", "prop_car"];
console.log(JSON.stringify(await H("inspect", names)));
await g.shot(`${out}/d03.png`);
await until((v) => v.drive >= 14); await g.shot(`${out}/d14.png`);
await until((v) => v.drive >= 21); await g.shot(`${out}/d21.png`);
console.log("errs", JSON.stringify(g.errs.slice(0, 5)));
await g.browser.close();
