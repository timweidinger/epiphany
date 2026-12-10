// Walk-around and close-up spot check for the sedan layout (epi-controls). Walks the player once around the car
// with real key input (W plus mouse turns), logging how close each waypoint was reached, then enters every
// CAR_SPOTS and GARAGE_SPOTS close-up and takes a screenshot of each.
// Usage: this is a snippet for the r17_controls harness, which supplies fresh, step, walkTo, pose, shot and log:
//   source /home/tim/dirac/docs/epiphany/proofs/r17_controls/harness/env.sh
//   node serve.mjs $WT/dist 8461 & node browser.mjs &   (from the harness folder)
//   cat vprelude.js $WT/tools/proofs/car_lap_and_spots.js > $SP/run.js; PROOF=<out dir> node d.mjs $SP/run.js
await fresh();
for (let i = 0; i < 400 && await page.evaluate(() => document.body.classList.contains("epi-loading")); i++) await step(10);
// Counterclockwise seen from above, starting beside the right rear door: rear, left side, nose aisle, vise corner.
const lap = [[-0.35, 1.0], [-0.4, 2.6], [-1.65, 2.65], [-2.9, 2.6], [-3.0, 0.5], [-3.0, -1.0], [-2.9, -2.6], [-1.65, -2.75], [-0.65, -2.65], [-0.35, -0.5], [-0.35, 1.0]];
let worst = 0;
for (let i = 0; i < lap.length; i++) {
  const [x, z] = lap[i];
  const miss = await walkTo(x, z, 900);
  worst = Math.max(worst, miss);
  const p = await pose();
  log("waypoint", i, [x, z], "reached within", miss.toFixed(2), "m at", [p.x.toFixed(2), p.z.toFixed(2)]);
  if (i === 2 || i === 4 || i === 7 || i === 8) await shot("96_lap_" + i);
}
log("lap: worst waypoint miss", worst.toFixed(2), "m", worst < 0.15 ? "OK" : "FAIL");
const names = await page.evaluate(() => ({ car: Object.keys(window.EPIPHANY_FP.CAR_SPOTS), garage: Object.keys(window.EPIPHANY_FP.GARAGE_SPOTS) }));
for (const [kind, list] of [["car", names.car], ["garage", names.garage]]) {
  for (const name of list) {
    await setView(0.95, 0.35, 0.32, -0.1); await step(5);
    const ok = await page.evaluate(([kind, name]) => kind === "car" ? window.__EPIPHANY__.enterCarSpot(name) : window.__EPIPHANY__.enterGarageSpot(name), [kind, name]);
    await step(60);
    const c = await page.evaluate(() => { const p = window.__EPIPHANY__.getView().camera.position; return [p.x.toFixed(2), p.y.toFixed(2), p.z.toFixed(2)]; });
    log(kind, "spot", name, "entered", ok, "camera", c);
    await shot("97_spot_" + name);
    await page.evaluate(() => window.__EPIPHANY__.fp.exitFocus()); await step(40);
  }
}
