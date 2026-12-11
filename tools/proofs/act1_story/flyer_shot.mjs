// PR20: the flyer close-up. The player stands about 2.2 m from the flyer looking down the corridor, with the flyer
// just inside the look cone; the shot turns to it, zooms, racks focus, holds through both lines and eases back.
// Saves the start, mid-turn, zoomed, focused, easing back and back frames, and logs the shot, the HUD and the lines.
import { open } from "./lib.mjs";
const out = process.argv[2];
const g = await open({ ready: () => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_PROLOGUE });
const H = (fn, ...a) => g.page.evaluate(([fn, a]) => window.__EPIPHANY__.prologue[fn](...a), [fn, a]);
for (let i = 0; i < 300; i++) { const v = await g.page.evaluate(() => window.__EPIPHANY__.prologue && window.__EPIPHANY__.prologue.view()); if (v && v.phase === "lot" && v.space) break; await g.wait(300); }
await g.wait(3000);
console.log(await H("jumpTo", "clock_in"));
for (let i = 0; i < 200; i++) { const v = await H("view"); if (v.space === "plant_entrance") break; await g.wait(300); }
// The loading screen lifts first (the close-up waits 2 s after it): place the player at once when it does.
for (let i = 0; i < 600; i++) { if (await g.page.evaluate(() => !(window.EPI_BOOT && window.EPI_BOOT.isShown()))) break; await g.page.screenshot({ path: out + "/_t.png" }); }
// Stand 2.2 m out from the flyer, then turn 0.38 rad away from it (still inside the 0.45 rad cone).
const at = await H("inspect", ["plant_entrance_flyer"]);
const f = at.plant_entrance_flyer.p;
// One evaluate (no frame in between): the first open spot 1.8 to 2.4 m out from the flyer, already turned 0.38 rad off it.
console.log("placed:", await g.page.evaluate(([fx, fy, fz]) => {
  const F = window.__EPIPHANY__.fp;
  for (let r = 1.8; r <= 2.4; r += 0.1) for (let i = 0; i < 36; i++) {
    const a = i / 36 * Math.PI * 2, x = fx + Math.cos(a) * r, z = fz + Math.sin(a) * r;
    if (!F.setPose({ x, z, yaw: Math.atan2(-(fx - x), -(fz - z)) + Math.PI, pitch: 0 })) continue;
    const p = F.getPose();
    // Only a spot that sees the flyer's face: on the room side of its wall (the flyer faces +z in the entrance).
    const yaw = Math.atan2(-(fx - p.eyeX), -(fz - p.eyeZ));
    F.setPose({ x: p.x, z: p.z, yaw: yaw + 0.38, pitch: -0.05 });
    return [Math.round(x * 100) / 100, Math.round(z * 100) / 100, Math.round(Math.hypot(fx - p.eyeX, fz - p.eyeZ) * 100) / 100];
  }
  return null;
}, f));
const want = [["1_start", (v) => v.shot && v.shot.dir > 0 && v.shot.k > 0.02], ["2_mid_turn", (v) => v.shot && v.shot.dir > 0 && v.shot.k >= 0.45],
  ["3_zoomed", (v) => v.shot && v.shot.k >= 1], ["4_focused_hold", (v, hud) => v.shot && v.shot.k >= 1 && hud.sub === "Probably nothing."], ["5_easing_back", (v) => v.shot && v.shot.dir < 0], ["6_back", (v) => !v.shot]];
let i = 0; const t0 = Date.now();
while (i < want.length && Date.now() - t0 < 90000) {
  // The shot and the HUD in one call, so they describe the same frame.
  const both = await g.page.evaluate(() => ({ v: window.__EPIPHANY__.prologue.view(), hud: { cinematic: document.body.classList.contains("epiCinematic"), arrow: getComputedStyle(document.getElementById("wayArrow")).opacity, crosshair: getComputedStyle(document.getElementById("crosshair")).opacity, sub: document.getElementById("subtitleBar").textContent.trim(), focus: window.__epiphanyLookdev && window.__epiphanyLookdev.focusDistance } }));
  const v = both.v;
  const [name, test] = want[i];
  const ok = test(v, both.hud);
  if (ok) {
    await g.shot(`${out}/flyer_${name}.png`);
    console.log(name.padEnd(16), JSON.stringify(v.shot), JSON.stringify(both.hud));
    i++;
  } else {
    await g.page.screenshot({ path: out + "/_t.png" });
    if (Date.now() - (globalThis.__lastLog || 0) > 8000) { globalThis.__lastLog = Date.now(); console.log("waiting for", name, JSON.stringify(await g.page.evaluate(() => ({ load: window.__EPIPHANY__.getPrologueLoading && window.__EPIPHANY__.getPrologueLoading(), cam: window.__EPIPHANY__.getView().camera.position.toArray().map((x) => Math.round(x * 100) / 100), boot: !!(window.EPI_BOOT && window.EPI_BOOT.isShown()) }))), JSON.stringify({ t: v.t, space: v.space, shot: v.shot, lines: v.voiceLog.slice(-3), pose: v.pose })); }
  }
}
const v = await H("view");
console.log("lines:", v.voiceLog.filter((x) => /flyer|nothing/.test(x)).join(","), "pose after:", JSON.stringify(v.pose));
// Look input during the shot is swallowed; after it, it turns the view again.
console.log("errs", JSON.stringify(g.errs.slice(0, 5)));
await g.browser.close();
