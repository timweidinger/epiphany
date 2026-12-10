// The hard-edged oval on the parts mat (epi-controls): with the bench lamp off, the overhead key's footprint shows
// a hard edge across the mat. Logs the overhead key's cone and shadow settings, then shoots the station view with
// the lamp off, with the overhead key's shadow off too, and with the overhead key's cone widened and softened.
// Usage: a snippet for the r17_controls harness (supplies fresh, step, shot, log):
//   cat vprelude.js $WT/tools/proofs/bench_oval_edge.js > $SP/run.js; PROOF=<out dir> node d.mjs $SP/run.js
await fresh();
for (let i = 0; i < 400 && await page.evaluate(() => document.body.classList.contains("epi-loading")); i++) await step(10);
await page.evaluate(() => window.__EPIPHANY__.setCameraMode("workbench"));
await step(90);
const lights = () => page.evaluate(() => {
  const out = [];
  window.__EPIPHANY__.getView().scene.traverse(o => {
    if (!o.isSpotLight || !o.visible || o.intensity <= 0) return;
    const p = o.position, s = o.shadow;
    out.push({ pos: [p.x, p.y, p.z].map(n => +n.toFixed(2)), intensity: o.intensity, angleDeg: +(o.angle * 180 / Math.PI).toFixed(1), penumbra: o.penumbra, decay: o.decay, distance: o.distance,
      castShadow: o.castShadow, shadowFocus: s && s.focus, shadowFov: s && s.camera.fov, shadowNear: s && s.camera.near, shadowFar: s && s.camera.far, shadowRadius: s && s.radius, map: !!o.map });
  });
  return out;
});
log("spot lights:", JSON.stringify(await lights(), null, 1));
const set = (fn) => page.evaluate(fn);
await set(() => window.__EPIPHANY__.getView().scene.traverse(o => { if (o.isSpotLight && Math.abs(o.position.y - 1.38) < 0.02) o.visible = false; }));
await step(4); await shot("99_oval_lamp_off");
await set(() => window.__EPIPHANY__.getView().scene.traverse(o => { if (o.isSpotLight && Math.abs(o.position.y - 2.5) < 0.02) o.castShadow = false; }));
await step(4); await shot("99_oval_lamp_off_overhead_shadow_off");
