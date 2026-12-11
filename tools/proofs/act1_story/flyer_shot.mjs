// PR20 + manual Back exit: the flyer close-up. The player stands about 2.2 m from the flyer looking down the corridor,
// with the flyer just inside the look cone; the shot turns to it, zooms, racks focus, stays held after both lines with
// a visible Back cue until the player presses Esc/E/Backspace or clicks Back, and exits without opening the pause menu.
import { open } from "./lib.mjs";
const out = process.argv[2];
const g = await open({ w: 1600, h: 900, ready: () => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_PROLOGUE });
const H = (fn, ...a) => g.page.evaluate(([fn, a]) => window.__EPIPHANY__.prologue[fn](...a), [fn, a]);
for (let i = 0; i < 300; i++) { const v = await g.page.evaluate(() => window.__EPIPHANY__.prologue && window.__EPIPHANY__.prologue.view()); if (v && v.phase === "lot" && v.space) break; await g.wait(300); }
await g.wait(3000);
console.log(await H("jumpTo", "locker_room"));
for (let i = 0; i < 200; i++) { const v = await H("view"); if (v.space === "plant_entrance") break; await g.wait(300); }
// The loading screen lifts first (the close-up waits 2 s after it): place the player at once when it does.
for (let i = 0; i < 600; i++) { if (await g.page.evaluate(() => !(window.EPI_BOOT && window.EPI_BOOT.isShown()))) break; await g.wait(100); }
// Stand 2.2 m out from the flyer, then turn 0.38 rad away from it (still inside the 0.45 rad cone).
const at = await H("inspect", ["plant_entrance_flyer"]);
const f = at.plant_entrance_flyer.p;
console.log("placed:", await g.page.evaluate(([fx, fy, fz]) => {
  const F = window.__EPIPHANY__.fp;
  for (let r = 1.8; r <= 2.4; r += 0.1) for (let i = 0; i < 36; i++) {
    const a = i / 36 * Math.PI * 2, x = fx + Math.cos(a) * r, z = fz + Math.sin(a) * r;
    if (!F.setPose({ x, z, yaw: Math.atan2(-(fx - x), -(fz - z)) + Math.PI, pitch: 0 })) continue;
    const p = F.getPose();
    const yaw = Math.atan2(-(fx - p.eyeX), -(fz - p.eyeZ));
    F.setPose({ x: p.x, z: p.z, yaw: yaw + 0.38, pitch: -0.05 });
    return [Math.round(x * 100) / 100, Math.round(z * 100) / 100, Math.round(Math.hypot(fx - p.eyeX, fz - p.eyeZ) * 100) / 100];
  }
  return null;
}, f));
const readState = () => g.page.evaluate(() => {
  const b = document.getElementById("proShotBack");
  const backVisible = !!(b && !b.classList.contains("hidden") && getComputedStyle(b).display !== "none");
  return {
    v: window.__EPIPHANY__.prologue.view(),
    hud: {
      cinematic: document.body.classList.contains("epiCinematic"),
      paused: document.body.classList.contains("fpPaused") || document.body.classList.contains("fpSettingsOpen"),
      backVisible: backVisible,
      backText: b ? b.innerText.replace(/\s+/g, " ").trim() : "",
      arrow: getComputedStyle(document.getElementById("wayArrow")).opacity,
      crosshair: getComputedStyle(document.getElementById("crosshair")).opacity,
      sub: document.getElementById("subtitleBar").textContent.trim(),
      focus: window.__epiphanyLookdev && window.__epiphanyLookdev.focusDistance
    }
  };
});
const want = [
  ["1_start", (v) => v.shot && v.shot.dir > 0 && v.shot.k > 0.02],
  ["2_mid_turn", (v) => v.shot && v.shot.dir > 0 && v.shot.k >= 0.45],
  ["3_zoomed", (v) => v.shot && v.shot.k >= 1],
  ["4_focused_hold", (v, hud) => v.shot && v.shot.k >= 1 && hud.sub === "Probably nothing."]
];
let i = 0; const t0 = Date.now();
while (i < want.length && Date.now() - t0 < 90000) {
  const both = await readState();
  const [name, test] = want[i];
  if (test(both.v, both.hud)) {
    if (out) await g.shot(`${out}/flyer_${name}.png`);
    console.log(name.padEnd(16), JSON.stringify(both.v.shot), JSON.stringify(both.hud));
    i++;
  } else {
    await g.wait(80);
  }
}
// Wait well past the old auto-exit timing and verify the close-up stays held with the Back cue visible.
await g.wait(3200);
const heldAfter = await readState();
const stayedHeld = !!(heldAfter.v.shot && heldAfter.v.shot.dir > 0 && heldAfter.v.shot.k >= 1 && heldAfter.hud.backVisible);
console.log("held_after_lines", stayedHeld ? "PASS" : "FAIL", JSON.stringify(heldAfter.v.shot), JSON.stringify(heldAfter.hud));
if (out) await g.shot(`${out}/01_flyer_closeup_held_with_back_cue.png`);
// Press Escape to leave the flyer close-up: must exit cleanly without opening the Esc pause menu.
await g.page.keyboard.press("Escape");
let sawEaseBack = false;
for (let step = 0; step < 60; step++) {
  const st = await readState();
  if (!sawEaseBack && st.v.shot && st.v.shot.dir < 0) {
    sawEaseBack = true;
    if (out) await g.shot(`${out}/flyer_5_easing_back.png`);
    console.log("5_easing_back   ", JSON.stringify(st.v.shot), JSON.stringify(st.hud));
  }
  if (!st.v.shot) {
    await g.wait(250);
    const afterBack = await readState();
    if (out) await g.shot(`${out}/02_after_pressing_back_in_hallway.png`);
    console.log("6_back          ", JSON.stringify(afterBack.v.shot), JSON.stringify(afterBack.hud));
    console.log("esc_exit_clean  ", !afterBack.v.shot && !afterBack.hud.paused && !afterBack.hud.backVisible ? "PASS" : "FAIL");
    break;
  }
  await g.wait(80);
}
// Re-inspect via E Flyer and dismiss via E.
const reinspectRes = await H("interact", "plant_entrance_flyer");
await g.wait(1000);
const reinspectState = await readState();
await g.page.keyboard.press("e");
for (let step = 0; step < 50; step++) {
  if (!(await H("view")).shot) break;
  await g.wait(80);
}
const afterReinspect = await readState();
console.log("reinspect_check ", reinspectRes === "ok" && reinspectState.v.shot && reinspectState.hud.backVisible && !afterReinspect.v.shot && !afterReinspect.hud.paused ? "PASS" : "FAIL", JSON.stringify({ reinspectRes, opened: !!reinspectState.v.shot, closed: !afterReinspect.v.shot, paused: afterReinspect.hud.paused }));
const v = await H("view");
console.log("lines:", v.voiceLog.filter((x) => /flyer|nothing/.test(x)).join(","), "pose after:", JSON.stringify(v.pose));
console.log("errs", JSON.stringify(g.errs.slice(0, 5)));
await g.browser.close();
