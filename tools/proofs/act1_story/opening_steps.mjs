// The longer plant opening (ACT1_STORY.md section 14.1): one frame per new step, from the player's view, plus a
// front view of the all-hands crowd. Usage: node opening_steps.mjs <out dir> [step...]; steps: locker, change,
// press, allhands. Logs the phase, the people (":stub" = still a capsule), the wayfinding and the lines heard.
import { open } from "./lib.mjs";
const out = process.argv[2], only = process.argv.slice(3);
const want = (s) => !only.length || only.includes(s);
const g = await open({ ready: () => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_PROLOGUE });
const H = (fn, ...a) => g.page.evaluate(([fn, a]) => window.__EPIPHANY__.prologue[fn](...a), [fn, a]);
const V = () => g.page.evaluate(() => ({ v: window.__EPIPHANY__.prologue.view(), way: window.__EPIPHANY__.hud.wayfind ? window.__EPIPHANY__.hud.wayfind() : null, sub: document.getElementById("subText").textContent }));
// Headless Chromium stalls rAF when idle: screenshots drive the frames.
const pump = async (ms) => { const t0 = Date.now(); while (Date.now() - t0 < ms) await g.page.screenshot({ path: out + "/_t.png" }); };
const until = async (test, max = 120000) => { const t0 = Date.now(); while (Date.now() - t0 < max) { const s = await V(); if (test(s)) return s; await g.page.screenshot({ path: out + "/_t.png" }); } return null; };
const log = (name, s) => console.log(name, JSON.stringify({ phase: s.v.phase, wait: s.v.waitingFor, people: s.v.people, way: s.way && { place: s.way.place, arrow: s.way.arrow }, sub: s.sub, heard: s.v.voiceLog.slice(-3) }));
const frame = async (name) => { const s = await V(); log(name, s); await g.shot(out + "/" + name + ".png"); };
// Faces a world point from where the player stands.
const face = (x, y, z) => g.page.evaluate(([x, y, z]) => { const F = window.__EPIPHANY__.fp, p = F.getPose(); return F.setPose({ x: p.x, z: p.z, yaw: Math.atan2(-(x - p.eyeX), -(z - p.eyeZ)), pitch: Math.atan2(y - p.eyeY, Math.hypot(x - p.eyeX, z - p.eyeZ)) }); }, [x, y, z]);
const stand = (x, z) => g.page.evaluate(([x, z]) => window.__EPIPHANY__.fp.setPose({ x, z, yaw: 0, pitch: 0 }), [x, z]);
const peoplePos = () => g.page.evaluate(() => { const o = {}; window.__EPIPHANY__.getView().scene.traverse((n) => { if (/^prologue_/.test(n.name) && n.isGroup) { const p = n.getWorldPosition(n.position.clone()); o[n.name.slice(9)] = [p.x, p.y, p.z].map((q) => Math.round(q * 100) / 100); } }); return o; });

await until((s) => s.v.phase === "lot" && s.v.space, 240000);
if (want("locker")) {
  console.log(await H("jumpTo", "locker_room"));
  await until((s) => s.v.space === "plant_entrance");
  await until(() => true); for (let i = 0; i < 600; i++) { if (await g.page.evaluate(() => !(window.EPI_BOOT && window.EPI_BOOT.isShown()))) break; await g.page.screenshot({ path: out + "/_t.png" }); }
  await pump(2500);
  await frame("01_hallway_way_locker_room");
  const P = await peoplePos(); console.log("people", JSON.stringify(P));
  const n = await H("inspect", ["plant_entrance_locker_room_door", "plant_entrance_locker"]);
  const d = n.plant_entrance_locker_room_door.p, lk = n.plant_entrance_locker.p;
  // In the doorway, looking at the group.
  console.log("in the room:", await g.fp(d[0] + 1.6, d[2] + 0.9, lk[0] - 2.9, 1.4, lk[2] - 1.6));
  await until((s) => s.v.voiceLog.includes("v_lk_marek_suits"));
  await frame("02_locker_talk");
  await until((s) => s.v.voiceLog.includes("v_lk_stan_rog"));
  await pump(1200);
  await frame("03_stan_asks_roger");
  await until((s) => s.v.ready.talk);
  await pump(800);
  await frame("04_way_your_locker");
  console.log(await H("approach", "plant_entrance_locker"));
  console.log(await H("interact", "plant_entrance_locker"));
  await pump(900); await frame("05_changing_fade");
  await until((s) => s.v.phase === "clock_in"); await pump(1500);
  await frame("06_way_time_clock");
  console.log(await H("approach", "plant_entrance_time_clock")); await pump(400);
  await frame("07_time_clock");
}
if (want("press")) {
  console.log(await H("jumpTo", "press_2"));
  await until((s) => s.v.space === "plant_floor"); await pump(4000);
  const c = await H("inspect", ["plant_floor_coworker_3"]);
  await face(c.plant_floor_coworker_3.p[0], 1.3, c.plant_floor_coworker_3.p[2]);
  await pump(600); await frame("08_press_coworker");
  console.log(await H("jumpTo", "press_3"));
  await until((s) => s.v.space === "plant_floor"); await pump(3000);
  for (let i = 0; i < 400; i++) { const s = await V(); if (!s.v.waitingFor || s.v.waitingFor !== "plant_floor_out_conveyor") break; await H("interact", "plant_floor_out_conveyor"); await pump(300); }
  await until((s) => s.v.voiceLog.includes("v_pa_allhands")); await pump(500);
  await frame("09_line_stops_pa");
  await until((s) => s.v.phase === "all_hands"); await pump(4000);
  await frame("10_way_all_hands");
}
if (want("allhands")) {
  if (!want("press")) { console.log(await H("jumpTo", "all_hands")); await until((s) => s.v.space === "plant_floor"); await pump(5000); }
  const P = await peoplePos(); console.log("people", JSON.stringify(P));
  const glen = P.glen;
  // The crowd from the front, beside the manager (a free camera, not the player's view).
  await g.cam([glen[0] + 2.2, 1.7, glen[2] - 0.6, glen[0] - 0.5, 1.2, glen[2] - 4.5]); await pump(800);
  await g.shot(out + "/11_crowd_front.png");
  await g.cam([glen[0], 1.5, glen[2] - 3.2, glen[0], 1.3, glen[2]]); await pump(800);
  await g.shot(out + "/12_manager_front.png");
  await g.free();
  // The player's spot at the back.
  await stand(glen[0] + 0.5, glen[2] - 6.0); await face(glen[0], 1.6, glen[2]);
  await until((s) => s.v.voiceLog.includes("v_ah_mgr_staffing")); await pump(1000);
  await frame("13_speech");
  await until((s) => s.v.voiceLog.includes("v_ah_stan")); await pump(600);
  await frame("14_reactions");
  await until((s) => s.v.voiceLog.includes("v_pro_dale_office")); await pump(800);
  const d = (await peoplePos()).dale; await face(d[0], 1.5, d[2]); await pump(300);
  await frame("15_dale_asks");
  await until((s) => s.v.phase === "follow"); await pump(2500);
  await frame("16_way_dale_follow");
}
console.log("errs", JSON.stringify(g.errs.slice(0, 12)));
await g.browser.close();
