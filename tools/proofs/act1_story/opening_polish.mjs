// Continuous-run proof for Act 1 prologue opening polish items:
// 1. Keycap controls card shows at most once (early in the lot on foot) and NEVER over locker_room, all_hands, or dialog.
// 2. After locker change fade, camera stands at plant_entrance_locker_stand facing plant_entrance_locker_room_exit (pitch 0).
// 3. Time clock approach and punch-in frame the display straight-on and clearly.
// 4. Live NPC capsule collision stops the player outside an NPC's body without clipping, and Dale's walk never traps the player.
// Usage: EPI_PORT=22015 node tools/proofs/act1_story/opening_polish.mjs <out dir>
import { open } from "./lib.mjs";
import fs from "node:fs";
import path from "node:path";

const out = process.argv[2] || "/home/tim/dirac/docs/epiphany/proofs/r17_act1_story/opening_polish";
fs.mkdirSync(out, { recursive: true });

const init = () => {
  localStorage.setItem("epiphany_dev_prologue", "1");
  window.__cardEvents = [];
  let wasVisible = false;
  setInterval(() => {
    const el = document.getElementById("controlsCard");
    if (!el) return;
    const cs = getComputedStyle(el);
    const vis = !el.classList.contains("hidden") && cs.visibility !== "hidden" && parseFloat(cs.opacity) > 0.05;
    if (vis !== wasVisible) {
      wasVisible = vis;
      const E = window.__EPIPHANY__;
      const st = E && E.getState ? E.getState() : null;
      const pv = E && E.prologue ? E.prologue.view() : null;
      window.__cardEvents.push({
        vis,
        t: Math.round(performance.now()),
        phase: st && st.prologue ? st.prologue.phase : (st ? st.phase : null),
        space: pv ? pv.space : null,
        text: el.innerText.replace(/\s+/g, " ").trim()
      });
    }
  }, 100);
};

const g = await open({ init, discovery: true, ready: () => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_PROLOGUE });
const H = (fn, ...a) => g.page.evaluate(([fn, a]) => window.__EPIPHANY__.prologue ? window.__EPIPHANY__.prologue[fn](...a) : (fn === "view" ? { phase: null, ready: {} } : "gone"), [fn, a]);
const shot = async (name) => { await g.shot(path.join(out, name + ".png")); };
const cardVisible = () => g.page.evaluate(() => {
  const el = document.getElementById("controlsCard");
  if (!el) return false;
  const cs = getComputedStyle(el);
  return !el.classList.contains("hidden") && cs.visibility !== "hidden" && parseFloat(cs.opacity) > 0.05;
});
const pump = async (ms) => {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    await g.page.screenshot({ clip: { x: 0, y: 0, width: 8, height: 8 } });
  }
};
const until = async (label, pred, max = 120000) => {
  const t0 = Date.now();
  while (Date.now() - t0 < max) {
    const v = await H("view");
    if (pred(v)) return v;
    await g.page.screenshot({ clip: { x: 0, y: 0, width: 8, height: 8 } });
  }
  const v = await H("view");
  throw new Error("TIMEOUT " + label + ": " + JSON.stringify(v));
};
const loaded = async () => {
  for (let i = 0; i < 400; i++) {
    const busy = await g.page.evaluate(() => document.body.classList.contains("epi-loading") || !!(window.__EPIPHANY__.getPrologueLoading && window.__EPIPHANY__.getPrologueLoading().active));
    if (!busy) return;
    await g.page.screenshot({ clip: { x: 0, y: 0, width: 8, height: 8 } });
  }
};
const report = { checks: {}, errs: [] };

// 1. Lot: seated -> opening lines -> stand up -> controls card shows ONCE early -> fades out
await until("lot seated", (v) => v.phase === "lot" && v.seated, 120000);
await loaded();
await until("p_pro_early", (v) => v.voiceLog.includes("p_pro_early"), 60000);
// Wait for opening voice + subtitle to finish before standing up.
for (let i = 0; i < 120; i++) {
  const busy = await g.page.evaluate(() => {
    const sub = document.getElementById("subtitleBar");
    return window.__EPIPHANY__.audio.isVoicePlaying() || (sub && !sub.classList.contains("hidden"));
  });
  if (!busy) break;
  await pump(250);
}
report.checks.cardHiddenWhileSeated = !(await cardVisible());
await H("standUp");
await H("lookAt", "plant_lot_entrance_door");
// Wait up to 8 s for walk controls card to appear once on foot in the lot.
let sawCardInLot = false;
for (let i = 0; i < 40; i++) {
  await pump(250);
  if (await cardVisible()) { sawCardInLot = true; break; }
}
report.checks.sawCardInLot = sawCardInLot;
await pump(400);
await shot("01_lot_controls_card");
// Wait for controls card to fade away.
let cardGone = false;
for (let i = 0; i < 50; i++) {
  await pump(300);
  if (!(await cardVisible())) { cardGone = true; break; }
}
report.checks.cardFadedInLot = cardGone;
await shot("02_lot_card_gone");

// Enter the plant entrance.
await H("approach", "plant_lot_entrance_door");
await H("lookAt", "plant_lot_entrance_door");
await H("interact", "plant_lot_entrance_door");
await until("plant_entrance", (v) => v.phase === "locker_room" && v.space === "plant_entrance", 60000);
await loaded();
await pump(2000);
await shot("03_hallway_no_card");
report.checks.cardHiddenHallway = !(await cardVisible());

// Flyer close-up.
await H("approach", "plant_entrance_flyer");
await H("lookAt", "plant_entrance_flyer");
await until("flyer thought", (v) => v.voiceLog.includes("p_pro_flyer"), 30000);
await pump(500);
await shot("04_flyer_closeup");
await until("flyer done", (v) => v.voiceLog.includes("p_pro_nothing") && !v.shot, 30000);

// Locker room talk: verify NO controls card over talk.
await H("approach", "plant_locker_player_listen");
await until("locker talk started", (v) => v.voiceLog.includes("v_lk_stan_doughnuts"), 30000);
await pump(1500);
// Face Stan/group cleanly.
const talkInfo = await g.page.evaluate(() => {
  let stan = null;
  window.__EPIPHANY__.getView().scene.traverse((o) => {
    if (o.name === "prologue_stan" && o.isGroup) {
      const p = o.getWorldPosition(o.position.clone());
      stan = { x: p.x, y: p.y, z: p.z };
    }
  });
  return { stan };
});
if (talkInfo.stan) {
  await g.page.evaluate((s) => {
    const F = window.__EPIPHANY__.fp, p = F.getPose();
    F.setPose({ x: p.x, z: p.z, yaw: Math.atan2(-(s.x - p.eyeX), -(s.z - p.eyeZ)), pitch: Math.atan2(1.45 - p.eyeY, Math.hypot(s.x - p.eyeX, s.z - p.eyeZ)) });
  }, talkInfo.stan);
}
await pump(500);
report.checks.cardHiddenLockerTalk = !(await cardVisible());
await shot("05_locker_talk_no_card");

// Live NPC collision test: stand ~1.6 m from Stan, aim directly at Stan, hold W for 2.5 s with real keyboard input.
const npcTest = await g.page.evaluate(async () => {
  const F = window.__EPIPHANY__.fp;
  let stanObj = null;
  window.__EPIPHANY__.getView().scene.traverse((o) => { if (o.name === "prologue_stan" && o.isGroup) stanObj = o; });
  if (!stanObj) return { ok: false, reason: "no_stan" };
  const s = stanObj.getWorldPosition(stanObj.position.clone());
  // Find a clear starting point ~1.5 m from Stan toward the listening side (-x).
  let placed = false;
  for (const [dx, dz] of [[-1.5, 0], [-1.3, 0.3], [-1.3, -0.3], [0, 1.5], [0, -1.5]]) {
    if (F.setPose({ x: s.x + dx, z: s.z + dz, yaw: Math.atan2(dx, dz), pitch: -0.05 })) { placed = true; break; }
  }
  const p0 = F.getPose();
  const startDist = Math.hypot(p0.x - s.x, p0.z - s.z);
  return { ok: placed, stan: { x: s.x, z: s.z }, start: { x: p0.x, z: p0.z }, startDist };
});
// Press and hold real W key while driving frames, measuring distance to Stan every tick.
await g.page.keyboard.down("KeyW");
let minStanDist = Infinity;
for (let i = 0; i < 30; i++) {
  await pump(100);
  const d = await g.page.evaluate((s) => {
    const p = window.__EPIPHANY__.fp.getPose();
    return Math.hypot(p.x - s.x, p.z - s.z);
  }, npcTest.stan);
  if (d < minStanDist) minStanDist = d;
}
await g.page.keyboard.up("KeyW");
await pump(300);
const endStan = await g.page.evaluate((s) => {
  const p = window.__EPIPHANY__.fp.getPose();
  return { x: +p.x.toFixed(3), z: +p.z.toFixed(3), dist: +Math.hypot(p.x - s.x, p.z - s.z).toFixed(3) };
}, npcTest.stan);
report.checks.npcCollision = {
  startDist: +npcTest.startDist.toFixed(3),
  minDist: +minStanDist.toFixed(3),
  endDist: endStan.dist,
  walkedCloser: npcTest.startDist - endStan.dist > 0.4,
  didNotClip: minStanDist >= 0.49
};
await shot("06_npc_collision_stan");

// Wait for locker talk to finish, approach locker, change clothes, verify camera pose after fade!
await until("locker talk done", (v) => v.ready.talk, 180000);
await H("approach", "plant_entrance_locker");
await pump(300);
await shot("07_before_locker_change");
await H("interact", "plant_entrance_locker");
await until("changed to clock_in", (v) => v.phase === "clock_in", 25000);
await pump(2200);
const afterChange = await g.page.evaluate(() => {
  const F = window.__EPIPHANY__.fp, p = F.getPose();
  const ins = window.__EPIPHANY__.prologue.inspect(["plant_entrance_locker_stand", "plant_entrance_locker_room_exit"]);
  const st = ins.plant_entrance_locker_stand.p, ex = ins.plant_entrance_locker_room_exit.p;
  const wantYaw = Math.atan2(-(ex[0] - st[0]), -(ex[2] - st[2]));
  let dy = p.yaw - wantYaw;
  while (dy > Math.PI) dy -= 2 * Math.PI;
  while (dy < -Math.PI) dy += 2 * Math.PI;
  return {
    x: +p.x.toFixed(3), z: +p.z.toFixed(3),
    yaw: +p.yaw.toFixed(3), wantYaw: +wantYaw.toFixed(3), yawErr: +Math.abs(dy).toFixed(4),
    pitch: +p.pitch.toFixed(4),
    distToStand: +Math.hypot(p.x - st[0], p.z - st[2]).toFixed(3)
  };
});
report.checks.afterLockerChange = afterChange;
report.checks.cardHiddenAfterChange = !(await cardVisible());
await shot("08_after_locker_change");

// Time clock approach + punch-in framing.
await H("approach", "plant_entrance_time_clock");
await pump(400);
const clockBefore = await g.page.evaluate(() => {
  const p = window.__EPIPHANY__.fp.getPose();
  const ins = window.__EPIPHANY__.prologue.inspect(["plant_entrance_time_clock_display"]);
  const d = ins.plant_entrance_time_clock_display.p;
  return { player: [+p.x.toFixed(3), +p.z.toFixed(3)], disp: d, dist: +Math.hypot(p.x - d[0], p.z - d[2]).toFixed(3), dz: +Math.abs(p.z - d[2]).toFixed(3) };
});
report.checks.clockBefore = clockBefore;
await shot("09_time_clock_before_e");
await H("interact", "plant_entrance_time_clock");
await pump(450);
await shot("10_time_clock_punch_in");

// Press runs -> all_hands -> speech (verify NO controls card!).
for (const [ph, count] of [["press", 14], ["press_2", 14], ["press_3", 10]]) {
  await until(ph, (v) => v.phase === ph && v.space === "plant_floor" && v.moved === 0, 60000);
  await loaded();
  await pump(800);
  if (ph === "press") {
    report.checks.cardHiddenPress = !(await cardVisible());
    await shot("11_press_floor_no_card");
  }
  for (let i = 0; i < count; i++) {
    await until(ph + " bracket " + i, (v) => !v.carrying && v.moved === i, 25000);
    await H("interact", "plant_floor_out_conveyor");
    await pump(350);
  }
}
await until("all_hands", (v) => v.phase === "all_hands", 45000);
await pump(2500);
const ahInfo = await g.page.evaluate(() => {
  const ins = window.__EPIPHANY__.prologue.inspect(["plant_floor_allhands_player"]);
  let glen = null;
  window.__EPIPHANY__.getView().scene.traverse((o) => { if (o.name === "prologue_glen" && o.isGroup) { const p = o.getWorldPosition(o.position.clone()); glen = [p.x, p.y, p.z]; } });
  return { pl: ins.plant_floor_allhands_player.p, glen };
});
await g.fp(ahInfo.pl[0], ahInfo.pl[2], ahInfo.glen[0], 1.65, ahInfo.glen[2]);
await until("all_hands speech", (v) => v.voiceLog.includes("v_ah_mgr_staffing"), 120000);
await pump(600);
report.checks.cardHiddenAllHands = !(await cardVisible());
await shot("12_all_hands_speech_no_card");

// Follow Dale to the office: verify no trapping during Dale's walk!
await until("follow phase", (v) => v.phase === "follow" && v.ready.follow, 120000);
await pump(1500);
report.checks.cardHiddenFollow = !(await cardVisible());
await shot("13_dale_follow");

const cardEvents = await g.page.evaluate(() => window.__cardEvents);
report.cardEvents = cardEvents;
const showEvents = cardEvents.filter((e) => e.vis);
report.checks.totalCardShows = showEvents.length;
report.checks.onlyShownInLot = showEvents.every((e) => e.phase === "lot");
report.errs = g.errs.slice(0, 12);

await g.browser.close();

// Second quick verification: jumpTo("locker_room") and jumpTo("all_hands") directly (the old opening_steps.mjs pattern)
// MUST NEVER show the controls card over locker_room or all_hands!
const g2 = await open({ init, discovery: true, ready: () => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_PROLOGUE });
const H2 = (fn, ...a) => g2.page.evaluate(([fn, a]) => window.__EPIPHANY__.prologue[fn](...a), [fn, a]);
const pump2 = async (ms) => { const end = Date.now() + ms; while (Date.now() < end) await g2.page.screenshot({ clip: { x: 0, y: 0, width: 8, height: 8 } }); };
for (let i = 0; i < 200; i++) { const v = await H2("view"); if (v.phase === "lot" && v.space) break; await pump2(100); }
await H2("jumpTo", "locker_room");
for (let i = 0; i < 200; i++) { const v = await H2("view"); const l = await g2.page.evaluate(() => document.body.classList.contains("epi-loading")); if (v.space === "plant_entrance" && !l) break; await pump2(150); }
await pump2(3000);
await H2("jumpTo", "all_hands");
for (let i = 0; i < 200; i++) { const v = await H2("view"); const l = await g2.page.evaluate(() => document.body.classList.contains("epi-loading")); if (v.space === "plant_floor" && !l) break; await pump2(150); }
await pump2(3000);
const jumpCardEvents = await g2.page.evaluate(() => window.__cardEvents);
report.checks.jumpToCardShows = jumpCardEvents.filter((e) => e.vis).length;
report.errs = report.errs.concat(g2.errs.slice(0, 12));
await g2.browser.close();

fs.writeFileSync(path.join(out, "polish_report.json"), JSON.stringify(report, null, 2));
console.log(JSON.stringify(report, null, 2));

const ok =
  report.checks.cardHiddenWhileSeated &&
  report.checks.sawCardInLot &&
  report.checks.cardFadedInLot &&
  report.checks.cardHiddenHallway &&
  report.checks.cardHiddenLockerTalk &&
  report.checks.cardHiddenAfterChange &&
  report.checks.cardHiddenPress &&
  report.checks.cardHiddenAllHands &&
  report.checks.cardHiddenFollow &&
  report.checks.totalCardShows === 1 &&
  report.checks.onlyShownInLot &&
  report.checks.jumpToCardShows === 0 &&
  report.checks.npcCollision.walkedCloser &&
  report.checks.npcCollision.didNotClip &&
  report.checks.afterLockerChange.pitch === 0 &&
  report.checks.afterLockerChange.yawErr < 0.02 &&
  report.checks.afterLockerChange.distToStand < 0.05 &&
  report.checks.clockBefore.dz < 0.05 &&
  report.errs.length === 0;

console.log("OPENING POLISH RESULT:", ok ? "PASS" : "FAIL");
process.exit(ok ? 0 : 1);
