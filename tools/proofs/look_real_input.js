// Mouse look with real input (epi-controls, Tim: "mouse look still feels sharp and jagged"). Playwright mouse moves
// under pointer lock go through Chromium's own input pipeline. A 125 Hz mouse (a report every 8 ms) sweeps at three
// speeds, under two frame pacings: uneven 33 to 60 fps (a fixed pseudo-random sequence) and a steady 30 fps cap.
// Each frame logs the rendered camera's yaw and the frame time. Reported per case: the spread of the yaw step per
// frame (standard deviation over mean) and of the turn rate (step over frame time), the worst step against the
// mean, and the input that never turned the view. Then: the seated view settles exactly on its target after a
// sweep, and a frame pair mid fast turn with TAA on and off (for ghosting).
// Usage: a snippet for the r17_controls harness (supplies fresh, step, setView, shot, log):
//   cat vprelude.js $WT/tools/proofs/look_real_input.js > $SP/run.js; PROOF=<out dir> node d.mjs $SP/run.js
// A new game opens in the prologue (seated in the car, look-around limited); this measures walking in the garage.
await page.addInitScript(() => localStorage.setItem("epiphany_dev_prologue", "0"));
await fresh();
for (let i = 0; i < 400 && await page.evaluate(() => document.body.classList.contains("epi-loading")); i++) await step(10);
const X = (fn, a) => page.evaluate(fn, a);
const camYaw = () => X(() => { const d = window.__EPIPHANY__.getView().camera.getWorldDirection(new window.THREE.Vector3()); return Math.atan2(-d.x, -d.z); });
let px = 800;
await page.mouse.click(800, 450); await step(20);
await page.mouse.move(px += 1, 450); await step(5); // the first move after a lock is skipped
let seed = 7;
const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
// Headless Chromium derives pointer-lock motion from the cursor position, which stays inside the 1600 px window, so
// every sweep starts at one edge and travels at most 1500 px, alternating direction. The page counts the motion it
// actually received, so "lost" is measured against what arrived.
await X(() => { window.__mx = 0; document.addEventListener("mousemove", e => { window.__mx += e.movementX; }, true); });
let dir = 1;
async function sweep(label, countsPerReport, pacing) {
  // The lock from the start stays; a click here would move the cursor and read as one huge report.
  px = dir > 0 ? 50 : 1550; await page.mouse.move(px, 450); await step(5);
  await setView(0.2, -0.75, 0, -0.1); await step(30);
  await X(() => { window.__mx = 0; });
  let t = 0, nextReport = 0, prev = await camYaw();
  const rows = [], perFrame = (pacing === "30fps" ? 1000 / 30 : 22) / 8;
  const frames = Math.min(90, Math.floor(1500 / (countsPerReport * perFrame)));
  for (let f = 0; f < frames; f++) {
    const dt = pacing === "30fps" ? 1000 / 30 : 1000 / (33 + rnd() * 27);
    t += dt;
    while (nextReport <= t) { px += dir * countsPerReport; await page.mouse.move(px, 450); nextReport += 8; }
    await step(1, dt);
    const y = await camYaw(); let d = y - prev; prev = y;
    while (d > Math.PI) d -= 2 * Math.PI; while (d < -Math.PI) d += 2 * Math.PI;
    rows.push({ dt, d: -d * dir });
  }
  for (let f = 0; f < 20; f++) { await step(1, 1000 / 60); const y = await camYaw(); let d = y - prev; prev = y; while (d > Math.PI) d -= 2 * Math.PI; while (d < -Math.PI) d += 2 * Math.PI; rows.push({ dt: 1000 / 60, d: -d * dir, tail: 1 }); }
  const sent = Math.abs(await X(() => window.__mx));
  dir = -dir;
  const steady = rows.slice(8, frames);
  const stat = (xs) => { const m = xs.reduce((a, b) => a + b, 0) / xs.length; const sd = Math.sqrt(xs.reduce((a, b) => a + (b - m) ** 2, 0) / xs.length); return { m, spread: sd / m, worst: Math.max(...xs) / m }; };
  const st = stat(steady.map(r => r.d)), rt = stat(steady.map(r => r.d / r.dt * 1000));
  const sens = await X(() => window.__EPIPHANY__.fp.getSettings().sensitivity);
  const turned = rows.reduce((a, r) => a + r.d, 0), input = sent * 0.002 * sens;
  log(label + ":", JSON.stringify({ frames, receivedCounts: sent, meanStepRad: +st.m.toFixed(4), stepSpread: +st.spread.toFixed(3), worstStepOverMean: +st.worst.toFixed(2), rateSpread: +rt.spread.toFixed(3), lostPct: +(100 * (1 - turned / input)).toFixed(1) }));
}
for (const pacing of ["uneven", "30fps"]) for (const [name, c] of [["slow", 2], ["medium", 8], ["fast", 24]]) await sweep(pacing + " " + name, c, pacing);
// Seated (the garage driver's seat): a sweep turns the view and it settles exactly on the target.
px = 50; await page.mouse.move(px, 450); await step(5);
await setView(-2.95, 0.0, 0, -0.1); await step(10);
log("sit in:", await X(() => { const s = window.__EPIPHANY__.getView().scene; return window.__EPIPHANY__.fp.sitIn(s.getObjectByName("car_seat_eye_fl"), s.getObjectByName("car_stand_fl"), { instant: true }); }));
await step(30);
const y0 = await camYaw();
for (let f = 0; f < 20; f++) { await page.mouse.move(px += 6, 450); await page.mouse.move(px += 6, 450); await step(1); }
await step(30);
const seated = await X(() => { const E = window.__EPIPHANY__, d = E.getView().camera.getWorldDirection(new window.THREE.Vector3()), p = E.fp.getPose(); return { cam: Math.atan2(-d.x, -d.z), target: p.yaw, seated: E.fp.isFocused() }; });
log("seated:", JSON.stringify({ turned: +(y0 - seated.cam).toFixed(3), settledOnTarget: Math.abs(seated.cam - seated.target) < 1e-3, seated: seated.seated }));
await X(() => window.__EPIPHANY__.fp.exitFocus()); await step(30);
log("still locked:", await X(() => !!document.pointerLockElement));
// TAA during a fast turn: the same frame with TAA on and off.
for (const taa of [true, false]) {
  await X((on) => window.__EPIPHANY__.perf.setAa({ taaEnabled: on }), taa); await step(5);
  px = 50; await page.mouse.move(px, 450); await step(5);
  await setView(0.2, -0.75, 0, -0.1); await step(30);
  for (let f = 0; f < 12; f++) { for (let k = 0; k < 2; k++) await page.mouse.move(px += 24, 450); await step(1); }
  await shot("taa_" + (taa ? "on" : "off") + "_fast_turn");
}
await X(() => window.__EPIPHANY__.perf.setAa({ taaEnabled: true }));
