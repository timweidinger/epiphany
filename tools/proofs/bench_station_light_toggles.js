// Bench station view, one light feature off at a time (epi-controls), to find what draws the hard-edged dark band
// across the parts mat in Tim's screenshot: the bench lamp spot, its shadow, the overhead key's shadow, the window
// light's shadow and the fake volumetric lamp cone.
// Usage: a snippet for the r17_controls harness (supplies fresh, step, shot, log):
//   cat vprelude.js $WT/tools/proofs/bench_station_light_toggles.js > $SP/run.js; PROOF=<out dir> node d.mjs $SP/run.js
// For the morning lighting a fresh game opens with, put "globalThis.MORNING = true;" before this snippet.
await fresh();
for (let i = 0; i < 400 && await page.evaluate(() => document.body.classList.contains("epi-loading")); i++) await step(10);
if (globalThis.MORNING) await page.evaluate(() => window.__EPIPHANY__.setMorning(true));
await page.evaluate(() => window.__EPIPHANY__.setCameraMode("workbench"));
await step(90);
const toggle = (what, on) => page.evaluate(([what, on]) => {
  const v = window.__EPIPHANY__.getView(), found = [];
  v.scene.traverse(o => {
    const p = o.position;
    const benchSpot = o.isSpotLight && Math.abs(p.y - 1.38) < 0.02;
    const overhead = o.isSpotLight && Math.abs(p.y - 2.5) < 0.02 && Math.abs(p.x) < 0.02;
    const windowLight = o.isDirectionalLight && o.castShadow !== undefined && o.shadow && o.shadow.mapSize.x === 2048;
    const cone = o.isMesh && o.geometry && o.geometry.type === "ConeGeometry" && o.geometry.parameters.radius === 0.56;
    if (what === "lamp_shadow" && benchSpot) { o.castShadow = on; found.push("benchSpot.castShadow"); }
    if (what === "lamp_light" && benchSpot) { o.visible = on; found.push("benchSpot.visible"); }
    if (what === "overhead_shadow" && overhead) { o.castShadow = on; found.push("overhead.castShadow"); }
    if (what === "window_shadow" && windowLight) { o.castShadow = on; found.push("window.castShadow"); }
    if (what === "window_light" && windowLight) { o.visible = on; found.push("window.visible"); }
    if (what === "lamp_cone" && cone) { o.visible = on; found.push("fxLampCone.visible"); }
  });
  return found;
}, [what, on]);
const tag = globalThis.MORNING ? "morning_" : "";
await shot("99_station_" + tag + "base");
for (const what of ["lamp_shadow", "lamp_light", "overhead_shadow", "window_shadow", "window_light", "lamp_cone"]) {
  log(what, "off:", await toggle(what, false));
  await step(4); await shot("99_station_" + tag + what + "_off");
  await toggle(what, true); await step(2);
}
