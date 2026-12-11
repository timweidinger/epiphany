// Floor and locker room layout for placing people: key node positions, and an ASCII map of standable floor
// (FP.setPose accepts the spot) around the office door and in the entrance's locker room. o = standable.
import { open } from "./lib.mjs";
const g = await open({ ready: () => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_PROLOGUE });
const H = (fn, ...a) => g.page.evaluate(([fn, a]) => window.__EPIPHANY__.prologue[fn](...a), [fn, a]);
const waitSpace = async (id) => { for (let i = 0; i < 300; i++) { const v = await H("view"); if (v.space === id) return; await g.wait(300); } };
const map = (cx, cz, half, step) => g.page.evaluate(([cx, cz, half, step]) => {
  const F = window.__EPIPHANY__.fp, p0 = F.getPose(), rows = [];
  for (let z = cz - half; z <= cz + half + 1e-6; z += step) { let r = ""; for (let x = cx - half; x <= cx + half + 1e-6; x += step) r += F.setPose({ x, z, yaw: 0, pitch: 0 }) ? "o" : "."; rows.push(r + "  z=" + z.toFixed(1)); }
  F.setPose(p0); return rows.join("\n");
}, [cx, cz, half, step]);
await waitSpace("plant_lot");
console.log(await H("jumpTo", "clock_in")); await waitSpace("plant_entrance"); await g.wait(4000);
const e = await H("inspect", ["plant_entrance_locker", "plant_entrance_locker_room_door", "plant_entrance_time_clock", "plant_entrance_spawn", "plant_entrance_flyer", "plant_entrance_door_floor"]);
console.log(JSON.stringify(e));
const root = await g.page.evaluate(() => { const s = window.__EPIPHANY__.getView().scene.getObjectByName("plant_entrance"); return s ? s.getWorldPosition(new s.position.constructor()).toArray() : null; });
console.log("entrance root", JSON.stringify(root));
const lk = e.plant_entrance_locker.p;
console.log("x from " + (lk[0] - 8).toFixed(1) + " step 0.5 (locker room around Roger's locker)\n" + await map(lk[0] - 4, lk[2], 4, 0.5));
console.log(await H("jumpTo", "press")); await waitSpace("plant_floor"); await g.wait(4000);
const f = await H("inspect", ["plant_floor_water_cooler", "plant_floor_production_board", "plant_floor_safety_record", "plant_floor_coworker_1", "plant_floor_coworker_2", "plant_floor_coworker_3", "plant_floor_station", "plant_floor_office_door", "plant_floor_supervisor_stop", "plant_floor_door_entrance", "plant_floor_linda", "plant_floor_dale_start", "plant_floor_out_conveyor"]);
console.log(JSON.stringify(f));
const od = f.plant_floor_office_door.p;
console.log("x from " + (od[0] - 30).toFixed(1) + " step 1.5 (south bay)\n" + await map(od[0] - 12, od[2] - 8, 18, 1.5));
await g.browser.close();
