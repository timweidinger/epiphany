// Using things while seated (epi-controls, prologue blocker PR02): in the prologue office the player sits with
// sitIn(..., { exitKeys: false }); with the crosshair on the ready badge drop the prompt shows and a real E press
// uses it (the scene moves on to walk_out). Also: E with nothing under the crosshair keeps the player seated.
// Usage: a snippet for the r17_controls harness (supplies fresh, step, shot, log):
//   cat vprelude.js $WT/tools/proofs/seated_use.js > $SP/run.js; PROOF=<out dir> node d.mjs $SP/run.js
await page.addInitScript(() => { localStorage.setItem("epiphany_dev_discovery", "1"); localStorage.setItem("epiphany_dev_prologue", "1"); });
await fresh();
const X = (fn, a) => page.evaluate(fn, a);
let fails = 0;
const ok = (label, cond, data) => { if (!cond) fails++; log((cond ? "OK   " : "FAIL ") + label + " " + JSON.stringify(data)); };
for (let i = 0; i < 400 && !(await X(() => !!(window.__EPIPHANY__.prologue && window.__EPIPHANY__.prologue.view().phase))); i++) { await step(10); await sleep(100); }
await X(() => { if (!window.__EPIPHANY__.prologue) window.__EPIPHANY__.startNew(); });
for (let i = 0; i < 400 && !(await X(() => !!(window.__EPIPHANY__.prologue && window.__EPIPHANY__.prologue.view().phase))); i++) { await step(10); await sleep(100); }
log("jump:", await X(() => window.__EPIPHANY__.prologue.jumpTo("return_badge")));
const pv = () => X(() => window.__EPIPHANY__.prologue.view());
for (let i = 0; i < 600 && !(await pv()).ready.badge; i++) { await step(10); await sleep(100); }
const v0 = await pv();
ok("seated in the office, badge ready", v0.phase === "return_badge" && v0.seated && v0.ready.badge, { phase: v0.phase, seated: v0.seated, ready: v0.ready });
await page.mouse.click(800, 450); await step(20);
// E with the crosshair on nothing usable: still seated (exitKeys is off), nothing used.
await X(() => { const F = window.__EPIPHANY__.fp, p = F.getPose(); F.setPose({ x: p.x, z: p.z, yaw: p.yaw, pitch: 0.55 }); });
await step(20);
await page.keyboard.press("KeyE"); await step(20);
const v1 = await pv();
ok("E at the ceiling: still seated, badge not used", v1.seated && v1.phase === "return_badge" && v1.ready.badge, { phase: v1.phase, seated: v1.seated });
// Aim from the camera at the badge drop, as the player's look would.
const aim = await X(() => {
  const E = window.__EPIPHANY__, F = E.fp, c = E.getView().camera, cp = c.getWorldPosition(new window.THREE.Vector3());
  const t = E.prologue.inspect(["plant_floor_badge_drop"]).plant_floor_badge_drop.p, p = F.getPose();
  F.setPose({ x: p.x, z: p.z, yaw: Math.atan2(-(t[0] - cp.x), -(t[2] - cp.z)), pitch: Math.atan2(t[1] - cp.y, Math.hypot(t[0] - cp.x, t[2] - cp.z)) });
  return { cam: cp.toArray().map(n => +n.toFixed(2)), target: t, dist: +Math.hypot(t[0] - cp.x, t[1] - cp.y, t[2] - cp.z).toFixed(2) };
});
log("aim:", JSON.stringify(aim));
await step(30);
const tgt = await X(() => { const t = window.__EPIPHANY__.fp.getTarget(); return t ? { id: t.id, label: t.label } : null; });
ok("seated, crosshair on the badge drop: it is the usable target", tgt && tgt.id === "pro_plant_floor_badge_drop", tgt);
await shot("u_seated_badge_prompt");
await page.keyboard.press("KeyE"); await step(30);
const v2 = await pv();
ok("E uses it: the badge is handed back", !v2.ready.badge, { phase: v2.phase, ready: v2.ready, seated: v2.seated });
await shot("u_after_e");
log("fails:", fails);
