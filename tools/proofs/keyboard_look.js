// Keyboard play, step 1 (epi-controls): arrow keys look everywhere, and the game plays without a click.
// Frees the pointer, then: W walks without a click; Right and Up arrows turn and tilt; Esc pauses; in a car
// close-up the arrows look without leaving it; at the dyno the arrows turn the station look-around.
// Usage: a snippet for the r17_controls harness (supplies fresh, step, pose, shot, log):
//   cat vprelude.js $WT/tools/proofs/keyboard_look.js > $SP/run.js; PROOF=<out dir> node d.mjs $SP/run.js
await fresh();
for (let i = 0; i < 400 && await page.evaluate(() => document.body.classList.contains("epi-loading")); i++) await step(10);
await page.evaluate(() => document.exitPointerLock()); await step(20);
const paused = () => page.evaluate(() => document.body.classList.contains("fpPaused"));
const fp = (fn) => page.evaluate(fn);
log("pointer free, paused:", await paused());
const p0 = await pose();
await page.keyboard.down("KeyW"); await step(60); await page.keyboard.up("KeyW"); await step(10);
const p1 = await pose();
log("W without a click: walked", Math.hypot(p1.x - p0.x, p1.z - p0.z).toFixed(2), "m, paused:", await paused(), "lock:", await fp(() => !!document.pointerLockElement));
await page.keyboard.down("ArrowRight"); await step(60); await page.keyboard.up("ArrowRight"); await step(5);
const p2 = await pose();
log("Right arrow 1 s: yaw", p1.yaw.toFixed(2), "->", p2.yaw.toFixed(2), "(turned right by", (p1.yaw - p2.yaw).toFixed(2), "rad), position kept:", Math.hypot(p2.x - p1.x, p2.z - p1.z) < 0.01);
await page.keyboard.down("ArrowUp"); await step(30); await page.keyboard.up("ArrowUp"); await step(5);
const p3 = await pose();
log("Up arrow 0.5 s: pitch", p2.pitch.toFixed(2), "->", p3.pitch.toFixed(2));
await shot("k1_after_arrows");
await page.keyboard.press("Escape"); await step(10);
log("Esc: paused:", await paused());
await shot("k1_paused");
await page.keyboard.press("KeyW"); await step(10);
log("W again: paused:", await paused());
await setView(0.95, 0.35, 0.32, -0.1); await step(5);
log("enter under_car_front:", await fp(() => window.__EPIPHANY__.enterCarSpot("under_car_front")));
await step(60);
const c0 = await fp(() => { const q = window.__EPIPHANY__.getView().camera.quaternion; return [q.x, q.y, q.z, q.w]; });
await page.keyboard.down("ArrowLeft"); await step(30); await page.keyboard.up("ArrowLeft"); await step(5);
const c1 = await fp(() => { const q = window.__EPIPHANY__.getView().camera.quaternion; return [q.x, q.y, q.z, q.w]; });
const turned = Math.acos(Math.min(1, Math.abs(c0[0] * c1[0] + c0[1] * c1[1] + c0[2] * c1[2] + c0[3] * c1[3]))) * 2;
log("close-up, Left arrow 0.5 s: still in the close-up:", await fp(() => window.__EPIPHANY__.fp.isFocused()), "view turned", turned.toFixed(2), "rad");
await shot("k1_closeup_look_left");
await page.keyboard.press("Escape"); await step(40);
log("Esc in the close-up: left it:", !(await fp(() => window.__EPIPHANY__.fp.isFocused())), "paused:", await paused());
await fp(() => window.__EPIPHANY__.setCameraMode("dyno")); await step(60);
const s0 = await fp(() => window.__EPIPHANY__.fp.getStationLook && window.__EPIPHANY__.fp.getStationLook());
await page.keyboard.down("ArrowRight"); await step(90); await page.keyboard.up("ArrowRight"); await step(5);
const s1 = await fp(() => window.__EPIPHANY__.fp.getStationLook && window.__EPIPHANY__.fp.getStationLook());
log("dyno, Right arrow 1.5 s: station look", JSON.stringify(s0), "->", JSON.stringify(s1));
await shot("k1_dyno_look_right");
