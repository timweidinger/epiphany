// Player body shadow (epi-controls): the shadow-only body stands, crouches and sits with the player, and
// epi-shaders' contact patch grounds it on the floor (hidden in the car seat, where the car hides the floor).
// For each pose, one shot from the player's own view (only the shadow shows) and one placement check from a side
// camera with the body's layer switched on for that camera.
// Usage: a snippet for the r17_controls harness (supplies fresh, step, setView, shot, log):
//   cat vprelude.js $WT/tools/proofs/player_body_shadow.js > $SP/run.js; PROOF=<out dir> node d.mjs $SP/run.js
await fresh();
for (let i = 0; i < 400 && await page.evaluate(() => document.body.classList.contains("epi-loading")); i++) await step(10);
const X = (fn, a) => page.evaluate(fn, a);
for (let i = 0; i < 60 && !(await X(() => !!window.__EPIPHANY__.getPlayerBody())); i++) await step(10);
const body = () => X(() => {
  const b = window.__EPIPHANY__.getPlayerBody(), p = b.position, c = window.__EPIPHANY__.getView().camera;
  return { visible: b.visible, at: [p.x, p.y, p.z].map(n => +n.toFixed(2)), yaw: +b.rotation.y.toFixed(2), eye: [c.position.x, c.position.y, c.position.z].map(n => +n.toFixed(2)), onlyShadowLayer: !c.layers.test(b.children[0].layers), contact: (o => o ? { visible: o.visible, at: [o.position.x, o.position.z].map(n => +n.toFixed(2)), opacity: +o.material.opacity.toFixed(2) } : null)(window.__EPIPHANY__.getView().scene.getObjectByName("contact_shadow")) };
});
// Side view with the body drawn, then back to the player's camera.
const placement = async (name, from, at) => {
  await X(([f, t]) => { const E = window.__EPIPHANY__; E.getView().camera.layers.enable(1); E.setCustomCamera(f[0], f[1], f[2], t[0], t[1], t[2]); }, [from, at]);
  await step(3); await shot("b_" + name + "_placement");
  await X(() => { const E = window.__EPIPHANY__; E.clearCustomCamera(); E.getView().camera.layers.disable(1); });
  await step(3);
};
// 1. Standing at the bench, own view, then the workbench station view (Tim's framing).
await setView(0.95, -1.55, 0, -0.75); await step(20);
log("bench, standing:", JSON.stringify(await body()));
await shot("b_bench_own_view");
await placement("bench", [2.6, 1.5, -0.6], [0.95, 0.9, -1.6]);
await X(() => window.__EPIPHANY__.setCameraMode("workbench")); await step(80);
log("bench station:", JSON.stringify(await body()));
await shot("b_bench_station");
await X(() => window.__EPIPHANY__.setCameraMode("fp")); await step(40);
// 2. Standing at the open bay.
await setView(-0.45, -1.4, Math.PI / 2, -0.6); await step(20);
log("bay, standing:", JSON.stringify(await body()));
await shot("b_bay_own_view");
await placement("bay", [0.9, 1.4, -0.2], [-0.6, 0.9, -1.4]);
// 3. Crouched at the bay.
await page.keyboard.press("KeyC"); await step(60);
log("bay, crouched:", JSON.stringify(await body()));
await shot("b_bay_crouched_own_view");
await placement("bay_crouched", [0.9, 1.4, -0.2], [-0.6, 0.6, -1.4]);
await page.keyboard.press("KeyC"); await step(60);
// 4. In the driver's seat (epi-garage's seat nodes), own view and from outside the open door.
await setView(-2.95, 0.0, 0, -0.1); await step(10);
log("sit in:", await X(() => { const s = window.__EPIPHANY__.getView().scene; return window.__EPIPHANY__.fp.sitIn(s.getObjectByName("car_seat_eye_fl"), s.getObjectByName("car_stand_fl"), { instant: true }); }));
await step(30);
log("seated:", JSON.stringify(await body()));
await shot("b_seat_own_view");
await placement("seat", [-3.25, 1.5, 0.5], [-2.0, 0.9, 0.1]);
// 5. The shadow itself: a camera near the ceiling looks down at the floor around the standing player (the body
// stays invisible to it), once with the body and its contact patch, once with both moved to a layer nothing sees.
await X(() => window.__EPIPHANY__.fp.exitFocus()); await step(40);
await setView(0.2, -0.75, 0, -0.3); await step(20);
log("floor check:", JSON.stringify(await body()));
const top = async (name) => {
  await X(() => { const E = window.__EPIPHANY__, b = E.getPlayerBody().position; E.setCustomCamera(b.x + 0.5, 2.3, b.z + 0.9, b.x, 0, b.z); });
  await step(3); await shot(name);
  await X(() => window.__EPIPHANY__.clearCustomCamera()); await step(2);
};
await top("b_floor_with_body");
await X(() => { const E = window.__EPIPHANY__; E.getPlayerBody().traverse(o => o.layers.set(5)); E.getView().scene.getObjectByName("contact_shadow").layers.set(5); });
await top("b_floor_without_body");
await X(() => { const E = window.__EPIPHANY__; E.getPlayerBody().traverse(o => o.layers.set(1)); E.getView().scene.getObjectByName("contact_shadow").layers.set(0); });
// The player's own view looking down at their feet, with the patch.
await setView(0.2, -0.75, 0, -1.2); await step(20);
await shot("b_floor_own_view_down");
