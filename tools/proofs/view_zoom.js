// Wheel zoom at stations and close-ups (epi-controls): at the bench station and in the engine-bay close-up, the
// wheel dollies the eye toward the surface under the cursor, stopping 0.12 m short; + and - do the same from the
// keyboard; leaving the view resets it.
// Usage: a snippet for the r17_controls harness (supplies fresh, step, setView, shot, log):
//   cat vprelude.js $WT/tools/proofs/view_zoom.js > $SP/run.js; PROOF=<out dir> node d.mjs $SP/run.js
await fresh();
for (let i = 0; i < 400 && await page.evaluate(() => document.body.classList.contains("epi-loading")); i++) await step(10);
const X = (fn, a) => page.evaluate(fn, a);
const zoom = () => X(() => {
  const E = window.__EPIPHANY__, c = E.getView().camera.position, z = E.viewZoom();
  return { key: z.key, t: +z.t.toFixed(3), goal: +z.goal.toFixed(3), maxT: +z.maxT.toFixed(3), eyeToTarget: +c.distanceTo(new window.THREE.Vector3().fromArray(z.target)).toFixed(3) };
});
// Bench station: zoom toward a part on the mat under the cursor.
await X(() => window.__EPIPHANY__.setCameraMode("workbench")); await step(90);
await shot("z_bench_0");
await page.mouse.move(800, 470);
for (let i = 0; i < 3; i++) { await page.mouse.wheel(0, -100); await step(4); }
await step(30);
log("bench, 3 notches in:", JSON.stringify(await zoom()));
await shot("z_bench_3_notches");
for (let i = 0; i < 20; i++) { await page.mouse.wheel(0, -100); await step(3); }
await step(30);
log("bench, 23 notches in (should stop 0.12 m short):", JSON.stringify(await zoom()));
await shot("z_bench_closest");
await page.keyboard.press("Minus"); await step(30);
log("bench, minus key:", JSON.stringify(await zoom()));
for (let i = 0; i < 40; i++) { await page.mouse.wheel(0, 100); await step(2); }
await step(30);
log("bench, wheel back out:", JSON.stringify(await zoom()));
await shot("z_bench_back_out");
await X(() => window.__EPIPHANY__.setCameraMode("fp")); await step(40);
// Engine-bay close-up: zoom with the + key (view center) and the wheel.
await setView(0.95, 0.35, 0.32, -0.1); await step(5);
log("enter engine_bay:", await X(() => window.__EPIPHANY__.enterCarSpot("engine_bay")));
await step(70);
await shot("z_bay_0");
await page.keyboard.press("Equal"); await step(4);
for (let i = 0; i < 4; i++) { await page.mouse.wheel(0, -100); await step(4); }
await step(30);
log("engine bay, = then 4 notches in:", JSON.stringify(await zoom()));
await shot("z_bay_5_notches");
await page.keyboard.press("KeyS"); await step(60);
log("left the close-up:", JSON.stringify(await zoom()));
log("re-enter engine_bay:", await X(() => window.__EPIPHANY__.enterCarSpot("engine_bay")));
await step(70);
log("re-entered, unzoomed:", JSON.stringify(await zoom()));
