// Plays the prologue end to end with real input: mouse look under pointer lock, W, A, S, D to walk, E to use.
// Node positions come from the scene only to steer; every action goes through keys and the mouse.
// Usage: FRESH=1 node tools/proofs/act1_qa/d.mjs tools/proofs/act1_qa/prologue_play.js (FRESH starts a new game with both
// dev switches on; without it the run resumes at the saved prologue phase). Logs a timeline, NOTE lines and pro_* shots.
const E = "window.__EPIPHANY__";
const t0 = Date.now(); const T = () => ((Date.now() - t0) / 1000).toFixed(1);
const findings = []; const note = (m) => { findings.push(T() + " " + m); log("NOTE", m); };
const view = () => page.evaluate(() => window.__EPIPHANY__.prologue ? window.__EPIPHANY__.prologue.view() : null);
const pose = () => page.evaluate(() => window.__EPIPHANY__.fp.getPose());
const wp = (n) => page.evaluate(n => { const G = window.__EPIPHANY__.getScene(), P = window.__EPIPHANY__.plant, FB = { plant_entrance_time_clock: "plant_entrance_time_clock_display" };
  const ns = P && P.isActive && P.isActive() && P.space && P.space.nodes; let o = ns && (ns[n] || ns[FB[n]]);
  if (!o) { G.scene.traverse(c => { if (!o && c.name === n) o = c; }); }
  if (!o) return null; const v = o.getWorldPosition(new G.THREE.Vector3()); return { x: v.x, y: v.y, z: v.z }; }, n);
const hudTop = () => page.evaluate(() => [...document.querySelectorAll("body *")].filter(e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return e.children.length === 0 && r.top < 70 && r.width > 0 && cs.visibility !== "hidden" && cs.display !== "none" && +cs.opacity > 0.05 && (e.innerText || "").trim(); }).map(e => e.innerText.trim()).join(" | "));
const prompt = () => page.evaluate(() => { const e = document.getElementById("interactPrompt"); if (!e) return ""; const cs = getComputedStyle(e); return (cs.display !== "none" && cs.visibility !== "hidden" && +cs.opacity > 0.05 && !e.classList.contains("hidden")) ? e.innerText.trim() : ""; });
const locked = () => page.evaluate(() => !!document.pointerLockElement);
let cx = 800, cy = 450;
const lock = async () => { if (await locked()) return; await page.mouse.move(800, 450); cx = 800; cy = 450; await page.mouse.down(); await page.mouse.up(); await sleep(400); if (!(await locked())) note("pointer lock did not engage after a click on the canvas"); };
const mouse = async (dx, dy) => { const n = Math.max(1, Math.ceil(Math.max(Math.abs(dx), Math.abs(dy)) / 30)); for (let i = 0; i < n; i++) { cx += dx / n; cy += dy / n; await page.mouse.move(cx, cy); await sleep(16); } if (Math.abs(cx - 800) > 3000 || Math.abs(cy - 450) > 3000) { cx = 800; cy = 450; } };
let kx = 0, ky = 0; // radians per pixel, signed
const calibrate = async () => { await lock(); const st = await page.evaluate(() => window.__EPIPHANY__.fp.getSettings()); kx = -0.002 * st.sensitivity; ky = -0.002 * st.sensitivity * (st.invertY ? -1 : 1); log("look rad/px from settings", kx, ky, JSON.stringify(st)); };
const wrap = (a) => { while (a > Math.PI) a -= 2 * Math.PI; while (a < -Math.PI) a += 2 * Math.PI; return a; };
const cam = () => page.evaluate(() => { const c = window.__EPIPHANY__.getView().camera; const d = new c.position.constructor(); c.getWorldDirection(d); const p = c.getWorldPosition(new c.position.constructor()); return { x: p.x, y: p.y, z: p.z, yaw: Math.atan2(-d.x, -d.z), pitch: Math.asin(Math.max(-1, Math.min(1, d.y))) }; });
const aim = async (t, pitchTo) => { for (let k = 0; k < 10; k++) { const c = await cam(); const yaw = Math.atan2(-(t.x - c.x), -(t.z - c.z)); const dy = wrap(yaw - c.yaw); const dp = pitchTo ? Math.atan2(t.y - c.y, Math.hypot(t.x - c.x, t.z - c.z)) - c.pitch : -c.pitch * 0.8; if (Math.abs(dy) < 0.03 && Math.abs(dp) < 0.03) return; await mouse(kx ? dy / kx : 0, ky ? dp / ky : 0); await sleep(150); } };
const dist = (p, t) => Math.hypot(t.x - p.x, t.z - p.z);
// Plans a route over standable floor (probing setPose and restoring the pose in the same task, so no frame sees it),
// then walks it with W, re-aiming at each waypoint. Steering only: every step is a real key press.
const plan = (t, r) => page.evaluate(({ t, r }) => {
  const fp = window.__EPIPHANY__.fp, p0 = fp.getPose(), S = 0.35;
  const x0 = Math.min(p0.x, t.x) - 12, x1 = Math.max(p0.x, t.x) + 12, z0 = Math.min(p0.z, t.z) - 12, z1 = Math.max(p0.z, t.z) + 12;
  const W = Math.ceil((x1 - x0) / S) + 1, H = Math.ceil((z1 - z0) / S) + 1, ok = new Uint8Array(W * H);
  for (let j = 0; j < H; j++) for (let i = 0; i < W; i++) ok[j * W + i] = fp.setPose({ x: x0 + i * S, z: z0 + j * S, yaw: 0, pitch: 0 }) ? 1 : 0;
  fp.setPose({ x: p0.x, z: p0.z, yaw: p0.yaw, pitch: p0.pitch });
  const idx = (x, z) => [Math.round((x - x0) / S), Math.round((z - z0) / S)];
  let [si, sj] = idx(p0.x, p0.z); ok[sj * W + si] = 1;
  const prev = new Int32Array(W * H).fill(-1), q = [sj * W + si]; prev[q[0]] = q[0]; let goal = -1;
  for (let h = 0; h < q.length; h++) { const c = q[h], ci = c % W, cj = (c - ci) / W; const x = x0 + ci * S, z = z0 + cj * S; if (Math.hypot(x - t.x, z - t.z) < r) { goal = c; break; }
    for (const [di, dj] of [[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]]) { const ni = ci + di, nj = cj + dj; if (ni < 0 || nj < 0 || ni >= W || nj >= H) continue; const n = nj * W + ni; if (!ok[n] || prev[n] !== -1) continue; if (di && dj && (!ok[cj * W + ni] || !ok[nj * W + ci])) continue; prev[n] = c; q.push(n); } }
  if (goal < 0) return null;
  const path = []; for (let c = goal; c !== prev[c]; c = prev[c]) { const ci = c % W; path.push({ x: x0 + ci * S, z: z0 + ((c - ci) / W) * S }); }
  path.reverse(); const out = []; for (let k = 0; k < path.length; k++) if (k % 4 === 3 || k === path.length - 1) out.push(path[k]); return out;
}, { t, r });
const walkTo = async (label, t, r = 1.0, maxSec = 90) => {
  if (!t) { note("no position for " + label); return false; }
  await lock(); const start = Date.now();
  const pts = await plan(t, r); if (!pts) { note("no walkable route to " + label + " from (" + (await pose()).x.toFixed(1) + ", " + (await pose()).z.toFixed(1) + ")"); return false; }
  let last = await pose(), stuckN = 0;
  for (let k = 0; k < pts.length; k++) {
    const w = pts[k], fin = k === pts.length - 1;
    while ((Date.now() - start) / 1000 < maxSec) {
      const p = await pose(); if (dist(p, fin ? t : w) < (fin ? r : 0.45)) break;
      await aim(fin ? t : w, false);
      await page.keyboard.down("w"); await sleep(fin ? 300 : 350); await page.keyboard.up("w");
      const qq = await pose(); const moved = Math.hypot(qq.x - last.x, qq.z - last.z); last = qq;
      if (moved < 0.05) { if (++stuckN === 4) note("blocked walking to " + label + " at (" + qq.x.toFixed(2) + ", " + qq.z.toFixed(2) + ") on a planned route"); if (stuckN > 8) break; } else stuckN = 0;
    }
    if ((Date.now() - start) / 1000 >= maxSec) { note("gave up walking to " + label + " after " + maxSec + " s"); return false; }
  }
  return dist(await pose(), t) < r + 0.3;
};
const prompt0 = 0;
// Straight-line walk for short legs through doorways (the route planner's standability probe treats door gaps as walls).
const walkDirect = async (label, t, r = 0.6, maxSec = 25) => { await lock(); const st = Date.now(); let last = await pose(), n = 0; while ((Date.now() - st) / 1000 < maxSec) { const p = await pose(); if (dist(p, t) < r) return true; await aim(t, false); await page.keyboard.down("w"); await sleep(350); await page.keyboard.up("w"); const q = await pose(); if (Math.hypot(q.x - last.x, q.z - last.z) < 0.05) { if (++n === 5) note("blocked on a straight walk to " + label + " at (" + q.x.toFixed(2) + ", " + q.z.toFixed(2) + ")"); if (n > 8) return false; } else n = 0; last = q; } return false; };
const pressE = async (label, want) => { const pr = await prompt(); log("prompt before E on " + label + ":", JSON.stringify(pr), "| top:", await hudTop()); if (want && !pr.toLowerCase().includes(want.toLowerCase())) note("prompt at " + label + " read " + JSON.stringify(pr) + ", expected " + JSON.stringify(want)); await page.keyboard.press("e"); await sleep(600); };
const waitPhase = async (ph, maxSec = 90) => { const s = Date.now(); while ((Date.now() - s) / 1000 < maxSec) { const v = await view(); if (v && v.phase === ph) return true; if (v === null && ph === "done") return true; await sleep(500); } note("phase " + ph + " did not arrive within " + maxSec + " s"); return false; };
const waitReady = async (key, maxSec = 60) => { const s = Date.now(); while ((Date.now() - s) / 1000 < maxSec) { const v = await view(); if (v && v.ready[key]) return true; await sleep(500); } note("ready." + key + " never set within " + maxSec + " s"); return false; };
const waitSpace = async (id, maxSec = 90) => { const st = Date.now(); while ((Date.now() - st) / 1000 < maxSec) { const v = await view(); if (v && v.space === id) { const sec = (Date.now() - st) / 1000; log("space " + id + " ready after " + sec.toFixed(1) + " s"); if (sec > 8) note("the " + id + " space took " + sec.toFixed(1) + " s to appear after the cut"); await sleep(1500); return true; } await sleep(300); } note("space " + id + " never appeared"); return false; };
// Where a player sees the thing: the center of its visible meshes (a node can sit at its space's origin).
const seen = (n) => page.evaluate(n => { const G = window.__EPIPHANY__.getScene(), P = window.__EPIPHANY__.plant; const ns = P && P.isActive && P.isActive() && P.space && P.space.nodes; let o = ns && ns[n]; if (!o) G.scene.traverse(c => { if (!o && c.name === n) o = c; }); if (!o) return null; const b = new G.THREE.Box3().setFromObject(o); if (b.isEmpty()) return null; const c = b.getCenter(new G.THREE.Vector3()); return { x: c.x, y: c.y, z: c.z }; }, n);
const snap = async (n) => { await shot("pro_" + n); const v = await view(); log("[" + T() + "] " + n, "| phase", v && v.phase, "| space", v && v.space, "| waiting", v && v.waitingFor, "| top:", await hudTop(), "| prompt:", JSON.stringify(await prompt())); };
// The men's locker room (epi-plant's anchors): up to its door along the planned route, then straight through the
// doorway; and back out the same way.
const intoLockerRoom = async (stop) => {
  const door = await wp("plant_entrance_men_locker_door"), zone = await wp("plant_entrance_locker_room_zone");
  await walkTo("the locker room door", { x: door.x - 1.0, z: door.z }, 0.6, 90); await walkDirect("into the locker room", zone, 0.5);
  if (stop) await walkDirect(stop.label, stop, 0.45, 30);
};
const outOfLockerRoom = async () => {
  const door = await wp("plant_entrance_men_locker_door"), zone = await wp("plant_entrance_locker_room_zone");
  await walkDirect("back to the locker room door", zone, 0.5); await walkDirect("out into the corridor", { x: door.x - 1.0, z: door.z }, 0.5);
};

if (process.env.FRESH) {
  await page.setViewportSize({ width: 1600, height: 900 });
  await page.addInitScript({ path: "tools/proofs/act1_qa/instr.js" });
  await page.goto(process.env.QA_URL || "http://127.0.0.1:8817/", { waitUntil: "load", timeout: 180000 });
  await page.evaluate(() => { localStorage.setItem("epiphany_dev_discovery", "1"); localStorage.setItem("epiphany_dev_prologue", "1"); });
  await page.reload({ waitUntil: "load", timeout: 180000 });
  await page.waitForSelector("#btnStartFresh:visible,#btnStart:visible", { timeout: 120000 });
  for (let i = 0; i < 6 && await page.evaluate(() => window.__EPIPHANY__.getState().phase === "title"); i++) { await page.click("#btnStartFresh:visible,#btnStart:visible"); await sleep(1500); }
  const tl = Date.now(); let voicedUnderLoad = null;
  while (Date.now() - tl < 240000) { const s = await page.evaluate(() => ({ l: document.body.classList.contains("epi-loading"), v: window.__EPIPHANY__.prologue ? window.__EPIPHANY__.prologue.view().voiceLog : [] })); if (s.l && s.v.length && !voicedUnderLoad) voicedUnderLoad = s.v.slice(); if (!s.l && s.v !== undefined && (await view())) break; await sleep(500); }
  log("loading screen lifted after s", ((Date.now() - tl) / 1000).toFixed(1));
  if (voicedUnderLoad) note("voice lines started while the loading screen was still up: " + voicedUnderLoad.join(", "));
}
const ORDER = ["lot", "locker_room", "clock_in", "press", "all_hands", "follow", "take_envelope", "return_badge", "walk_out", "clear_locker", "to_car", "drive"];
const from = ORDER.indexOf(((await view()) || {}).phase); const at = (ph) => from <= ORDER.indexOf(ph);
log("starting at phase", ORDER[from]); { const st = await page.evaluate(() => window.__EPIPHANY__.fp.getSettings()); kx = -0.002 * st.sensitivity; ky = -0.002 * st.sensitivity * (st.invertY ? -1 : 1); }
let v = null;
if (at("lot") && from === 0) {
// ---- Lot: seated in the car ----
await snap("01_lot_seated");
await sleep(9000); await snap("02_lot_after_lines");
await calibrate();
await page.keyboard.down("w"); await sleep(300); await page.keyboard.up("w"); await sleep(2000);
v = await view(); if (v.seated) note("W did not get the player out of the car"); await snap("03_lot_standing");
const door = await wp("plant_lot_entrance_door"); log("door at", JSON.stringify(door), "player", JSON.stringify(await pose()));
await walkTo("the plant door", { x: door.x + 0.5, z: door.z }, 1.0, 150); await aim({ x: door.x + 0.5, y: 1.55, z: door.z }, true); await sleep(500); await snap("04_at_door_eye_level"); if (!(await prompt())) note("no Door prompt when looking at the door at eye level"); await aim({ x: door.x + 0.5, y: 1.1, z: door.z }, true); await sleep(500); await pressE("door", "Door");
await waitPhase("locker_room", 30); await waitSpace("plant_entrance"); await snap("05_entrance");
}
if (from <= 2) {
// ---- Entrance: the flyer, the locker room talk, the change, the time clock ----
const clock = await seen("plant_entrance_time_clock_display"); const flyer = await seen("plant_entrance_flyer"); log("clock seen at", JSON.stringify(clock), "node at", JSON.stringify(await wp("plant_entrance_time_clock")), "flyer seen at", JSON.stringify(flyer), "node at", JSON.stringify(await wp("plant_entrance_flyer")));
if (flyer) {
  await walkTo("the flyer", flyer, 1.8, 30); await aim(flyer, true); await sleep(5000); await snap("06_flyer");
  if (!((await view()).voiceLog.includes("p_pro_flyer"))) note("looking at the flyer for 5 s did not play its thought (p_pro_flyer)");
  for (let i = 0; i < 20 && !((await view()).voiceLog.includes("p_pro_nothing")); i++) await sleep(400);
  await sleep(2200);
  const held = await page.evaluate(() => {
    const v = window.__EPIPHANY__.prologue && window.__EPIPHANY__.prologue.view();
    const b = document.getElementById("proShotBack");
    return { shot: v && v.shot, backVisible: !!(b && !b.classList.contains("hidden") && getComputedStyle(b).display !== "none") };
  });
  if (!(held.shot && held.shot.dir > 0)) note("flyer close-up auto-closed instead of staying held until Back");
  if (!held.backVisible) note("flyer close-up Back cue was not visible");
  await page.keyboard.press("Escape");
  for (let i = 0; i < 30 && ((await view()) || {}).shot; i++) await sleep(100);
  const afterBack = await page.evaluate(() => ({ shot: window.__EPIPHANY__.prologue && window.__EPIPHANY__.prologue.view().shot, paused: document.body.classList.contains("fpPaused") || document.body.classList.contains("fpSettingsOpen") }));
  if (afterBack.shot) note("Esc did not dismiss the flyer close-up");
  if (afterBack.paused) note("Esc from the flyer close-up opened the pause menu");
}
if ((await view()).phase === "locker_room") {
  const lk = await seen("plant_entrance_locker"), listen = await wp("plant_locker_player_listen"), mid = await wp("plant_locker_talk_center");
  await intoLockerRoom(Object.assign({ label: "the listening spot" }, listen));
  await aim({ x: mid.x, y: 1.4, z: mid.z }, true); await sleep(3000); await snap("06b_locker_talk");
  if (!(await view()).voiceLog.some((k) => /^v_lk_/.test(k))) note("the locker room talk did not start with the player in the room");
  await waitReady("talk", 180); await snap("06c_talk_over");
  const stand = (await wp("plant_entrance_locker_stand")) || { x: lk.x - 0.8, z: lk.z };
  await walkDirect("my locker", stand, 0.4, 30); await aim(lk, true); await sleep(500); await snap("06d_locker"); await pressE("locker", "Locker");
  await waitPhase("clock_in", 20); await sleep(1500); await snap("06e_changed");
  await outOfLockerRoom();
}
await walkTo("the time clock", clock, 0.9, 60); await aim(clock, true); await sleep(600); await snap("07_clock"); await pressE("time clock", "clock");
if ((await view()).phase === "clock_in") { await sleep(1500); if ((await view()).phase === "clock_in") { note("E at the time clock did nothing while looking straight at it"); const o = await wp("plant_entrance_time_clock"); log("trying the node position the game uses", JSON.stringify(o)); await walkTo("the time clock node", o, 0.8, 60); await aim(o, true); await sleep(600); await snap("07b_clock_node"); await pressE("time clock node", "clock"); } }
await waitPhase("press", 30); await waitSpace("plant_floor"); await snap("08_floor");
}
if (from <= 3) {
// ---- Press floor: 5 brackets off Press 4's chute/belt -> pallet jack -> lift parts box -> Staging -> 9:00 clock -> cut to all_hands ----
const conv = (await wp("plant_floor_conveyor_end")) || (await wp("plant_floor_out_conveyor")); await walkTo("the out conveyor", conv, 1.1, 60); await aim(conv, true); await snap("09_conveyor");
for (let i = 0; i < 12; i++) {
  v = await view(); if (v.phase !== "press" || v.shiftStage !== "load_brackets") break;
  if (v.waitingFor !== "plant_floor_out_conveyor") { await sleep(500); continue; }
  await pressE("conveyor bracket " + (i + 1), "Bracket"); await sleep(950); if (i === 0) await snap("10_first_bracket");
}
const jack = await seen("prologue_pallet_jack");
if (jack) { await walkTo("the pallet jack", jack, 1.5, 60); await aim(jack, true); await sleep(400); await snap("10b_pallet_jack"); await pressE("pallet jack", "Pallet jack"); }
const box = await seen("prologue_parts_box");
if (box) { await walkTo("the parts box", box, 1.7, 60); await aim(box, true); await sleep(400); await pressE("parts box", "Parts box"); await sleep(900); await snap("10c_carrying_box"); }
const staging = await seen("prologue_staging_bay");
if (staging) { await walkTo("the staging bay", staging, 2.0, 90); await aim(staging, true); await sleep(400); await pressE("staging bay", "Staging bay"); }
await sleep(2200); await snap("11_clock_900");
await waitPhase("all_hands", 30); await waitSpace("plant_entrance"); await sleep(1500); await snap("11_pa_all_hands");
}
if (from <= 4) {
// ---- The all-hands in the break room (plant_entrance) ----
const stage = await page.evaluate(() => { let p = null; window.__EPIPHANY__.getScene().scene.traverse((n) => { if (n.name === "prologue_glen") p = n.getWorldPosition(n.position.clone()); }); return p && { x: p.x, y: 1.6, z: p.z }; });
if (!stage) note("no plant manager in the break room");
else { await sleep(6000); await snap("11b_speech"); }
await waitPhase("follow", 150); await waitSpace("plant_floor"); await sleep(1000); await snap("11c_dale_asks");
}
if (from <= 5) {
await waitReady("follow", 60); await snap("12_dale_waiting");
const odoor = await wp("plant_floor_office_door"); await walkTo("the office door", odoor, 1.0, 90);
await waitPhase("take_envelope", 20); await sleep(1500); await snap("13_office_seated");
}
if (from <= 7) {
await waitReady("envelope", 90); const env = await wp("plant_floor_envelope"); await lock(); await aim(env, true); await snap("14_envelope"); await pressE("envelope", "Envelope");
await waitPhase("return_badge", 20); await waitReady("badge", 60); const bd = await wp("plant_floor_badge_drop"); await aim(bd, true); await snap("15_badge"); await pressE("badge", "Badge");
}
if (from <= 8) {
await waitPhase("walk_out", 20); await sleep(6000); v = await view(); log("walk_out view", JSON.stringify(v)); await snap("16_walk_out");
const dent = await wp("plant_floor_door_entrance"); await walkTo("the floor door to the entrance", dent, 1.0, 90);
}
if (from <= 9) {
await waitPhase("clear_locker", 20); await waitSpace("plant_entrance"); await snap("17_entrance_back");
const locker = await seen("plant_entrance_locker"); if (!(await view()).ready.bagged) { await intoLockerRoom(Object.assign({ label: "the locker" }, (await wp("plant_entrance_locker_stand")) || { x: locker.x - 0.8, z: locker.z })); await aim(locker, true); await sleep(500); await snap("18_locker_eye_level"); if (!(await prompt())) note("no Locker prompt when looking at the middle of the locker door (y " + locker.y.toFixed(2) + ")"); await aim({ x: locker.x, y: 0.5, z: locker.z }, true); await sleep(500); await snap("18b_locker_low"); await pressE("locker", "Locker"); await sleep(2500); await snap("19_locker_open"); }
const dlot = await wp("plant_entrance_door_lot"); await outOfLockerRoom(); await walkTo("the door to the lot", dlot, 1.0, 90);
}
if (from <= 10) {
await waitPhase("to_car", 20); await waitSpace("plant_lot"); await snap("20_lot_evening");
const cdoor = await wp("plant_lot_car_door"); await walkTo("the car", cdoor, 1.3, 120); await aim(cdoor, true); await snap("21_car"); await pressE("car", "Car");
}
await waitPhase("drive", 30); for (let i = 0; i < 6; i++) { await sleep(5000); await snap("22_drive_" + i); }
const vlog = ((await view()) || {}).voiceLog; log("voiceLog before hand-off", JSON.stringify(vlog));
await waitPhase("done", 60); await sleep(6000); await snap("23_garage");
log("final state", JSON.stringify(await page.evaluate(() => { const s = window.__EPIPHANY__.getState(); return { phase: s.phase, prologue: s.prologue }; })));
log("voiceLog", JSON.stringify((await view()) && (await view()).voiceLog));
log("subs", JSON.stringify(await page.evaluate(() => window.__qa ? __qa.subs : [])));
log("gaps over 200 ms", JSON.stringify(await page.evaluate(() => window.__qa ? __qa.gaps.filter(g => g[1] > 200) : [])));
log("FINDINGS\n" + findings.join("\n"));
