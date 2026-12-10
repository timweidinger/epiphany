// Look smoothness (epi-controls, Tim: "when looking around it's very jagged"). A steady mouse sweep, as a real
// 125 Hz mouse sends it (8 counts every 8 ms, 1000 counts a second), against uneven frames: mostly 1/60 s, every
// 20th frame 40 ms, and one 300 ms hitch (a shader compile). Per frame it records the turn, divided by the frame's
// time, so a perfectly smooth look reads a constant rate. Reports, walking and at the dyno: mean rate, spread
// (standard deviation over mean, steady part), worst single-frame jump, and how much of the input was lost.
// Three deliveries: "timed", each report arriving at its own time; "chrome", one coalesced event per frame carrying
// the frame's summed motion and its last report's timestamp (how Chrome delivers frame-aligned mousemove); and
// "bare", the same coalesced event with no usable timestamp (the worst case).
// Also wall-clock frame times while turning (this machine is loaded, so they are an upper bound) and a frame pair
// one frame apart for edge shimmer.
// Usage: a snippet for the r17_controls harness (supplies fresh, step, setView, shot, log):
//   cat vprelude.js $WT/tools/proofs/look_smoothness.js > $SP/run.js; PROOF=<out dir> node d.mjs $SP/run.js
await fresh();
for (let i = 0; i < 400 && await page.evaluate(() => document.body.classList.contains("epi-loading")); i++) await step(10);
const X = (fn, a) => page.evaluate(fn, a);
await page.mouse.click(800, 450); await step(20);
await X(() => document.dispatchEvent(new MouseEvent("mousemove", { movementX: 1, movementY: 0 }))); await step(5); // the first move after a lock is skipped
// Runs the sweep inside the page so event timing against frames is exact. read() returns the current yaw.
const sweep = (which, mode) => X(([which, mode]) => {
  const E = window.__EPIPHANY__, read = which === "dyno" ? () => E.fp.getStationLook().yaw : () => E.fp.getPose().yaw;
  const EV_MS = 8, COUNTS = which === "dyno" ? 4 : 8, RATE = COUNTS / EV_MS * 1000 * 0.002; // rad/s at sensitivity 1
  // The page clock (performance.now) is the harness's frame clock. On a real machine the reports that arrive during
  // a long frame are delivered after it, when the clock already reads the frame's end: model that by reading the
  // clock ahead while those reports are dispatched.
  const realNow = performance.now; let ahead = 0; performance.now = () => realNow() + ahead;
  // At the dyno the head turns within soft limits that slow it toward their edges; to measure the input path, not
  // the limits, the sweep there stays near the center (half speed, reversing every 6 frames, about 0.05 rad).
  const flip = (f) => which === "dyno" ? (Math.floor(f / 6) % 2 ? -1 : 1) : 1;
  let t = 0, nextEv = 0, prev = read(), sent = 0;
  const rows = [], wall = [];
  for (let f = 0; f < 150; f++) {
    const dt = f === 90 ? 300 : f % 20 === 19 ? 40 : 1000 / 60;
    t += dt;
    // Reports from a long frame arrive after it ends (the clock reads its end) in every mode.
    if (mode === "timed") {
      while (nextEv <= t) { ahead = dt >= 250 ? dt : nextEv - (t - dt); document.dispatchEvent(new MouseEvent("mousemove", { movementX: -COUNTS * flip(f), movementY: 0 })); sent += COUNTS; nextEv += EV_MS; }
    } else {
      let sum = 0, lastAt = null;
      while (nextEv <= t) { sum += COUNTS; lastAt = nextEv; sent += COUNTS; nextEv += EV_MS; }
      if (sum) {
        ahead = dt; // delivered just before the frame
        const ev = new MouseEvent("mousemove", { movementX: -sum * flip(f), movementY: 0 });
        const stamp = mode === "chrome" ? performance.now() - (t - lastAt) : -1e9; // the page clock at the last report
        Object.defineProperty(ev, "timeStamp", { value: stamp });
        document.dispatchEvent(ev);
      }
    }
    ahead = 0;
    const w0 = Date.now(); window.__step(1, dt); wall.push(Date.now() - w0);
    let y = read(), d = y - prev; prev = y;
    while (d > Math.PI) d -= 2 * Math.PI; while (d < -Math.PI) d += 2 * Math.PI;
    rows.push({ f, dt, rate: flip(f) * d / (dt / 1000) });
  }
  performance.now = realNow;
  for (let f = 0; f < 30; f++) { window.__step(1, 1000 / 60); let y = read(), d = y - prev; prev = y; while (d > Math.PI) d -= 2 * Math.PI; while (d < -Math.PI) d += 2 * Math.PI; rows.push({ f: 150 + f, dt: 1000 / 60, rate: flip(149) * d * 60 }); }
  const total = rows.reduce((a, r) => a + r.rate * r.dt / 1000, 0);
  const steady = rows.filter(r => r.f >= 10 && r.f < 150 && Math.abs(r.f - 90) > 3 && (which !== "dyno" || r.f % 6 > 1));
  const mean = steady.reduce((a, r) => a + r.rate, 0) / steady.length;
  const sd = Math.sqrt(steady.reduce((a, r) => a + (r.rate - mean) ** 2, 0) / steady.length);
  const jumps = rows.slice(1).map((r, i) => Math.abs(r.rate * r.dt - rows[i].rate * rows[i].dt) / 1000);
  wall.sort((a, b) => a - b);
  return { expectRate: +RATE.toFixed(3), meanRate: +mean.toFixed(3), spread: +(sd / mean).toFixed(3), worstStepChangeRad: +Math.max(...jumps).toFixed(4),
    inputRad: +(sent * 0.002).toFixed(3), turnedRad: +total.toFixed(3), lostPct: which === "dyno" ? "n/a (reversals)" : +(100 * (1 - total / (sent * 0.002))).toFixed(1),
    hitchRates: rows.filter(r => r.f >= 89 && r.f <= 93).map(r => +r.rate.toFixed(2)),
    wallMs: { median: wall[wall.length >> 1], p90: wall[Math.floor(wall.length * 0.9)], max: wall[wall.length - 1] } };
}, [which, mode]);
await setView(0.2, -0.75, 0, -0.1); await step(20);
log("walking, timed:", JSON.stringify(await sweep("walk", "timed")));
log("walking, chrome:", JSON.stringify(await sweep("walk", "chrome")));
log("walking, bare:", JSON.stringify(await sweep("walk", "bare")));
await shot("l_walk_a"); await X(() => { for (let i = 0; i < 2; i++) document.dispatchEvent(new MouseEvent("mousemove", { movementX: -8, movementY: 0 })); window.__step(1); }); await shot("l_walk_b");
await X(() => window.__EPIPHANY__.setCameraMode("dyno")); await step(60);
await page.mouse.click(800, 450); await step(20);
await X(() => document.dispatchEvent(new MouseEvent("mousemove", { movementX: 1, movementY: 0 }))); await step(5);
log("dyno, timed:", JSON.stringify(await sweep("dyno", "timed")));
log("dyno, chrome:", JSON.stringify(await sweep("dyno", "chrome")));
log("dyno, bare:", JSON.stringify(await sweep("dyno", "bare")));
