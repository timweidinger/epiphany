// L15 engine-bay prompt check (epi-controls). Aims the standing view from walkable spots around the sedan and logs
// whether the "Engine bay" prompt shows, the first mesh hit and a screenshot per case.
// Usage: this is a snippet for the r17_controls harness, which supplies fresh, step, setView, shot and log:
//   source /home/tim/dirac/docs/epiphany/proofs/r17_controls/harness/env.sh
//   node serve.mjs $WT/dist 8461 & node browser.mjs &   (from the harness folder)
//   cat vprelude.js $WT/tools/proofs/l15_engine_bay.js > $SP/run.js; PROOF=<out dir> node d.mjs $SP/run.js
// L15 on the sedan slice: the engine-bay prompt from where a player can stand, by node membership and the
// landmark box. Each case aims the standing view at a world point and reports the prompt and the first mesh hit.
await fresh();
for (let i = 0; i < 400 && await page.evaluate(() => document.body.classList.contains("epi-loading")); i++) await step(10);
const car = await page.evaluate(() => {
  const c = window.__EPIPHANY__.getView().scene.getObjectByName("prop_car");
  c.updateWorldMatrix(true, false);
  const p = new window.THREE.Vector3().setFromMatrixPosition(c.matrixWorld);
  return { x: p.x, z: p.z, detailed: !!c.getObjectByName("car_engine_bay") };
});
log("car at", car.x.toFixed(2), car.z.toFixed(2), "detailed car:", car.detailed);
const cases = [
  // [label, stand x, stand z, target car-local x, y, z, expected prompt]
  ["engine, from the nose aisle", 0, -2.7, 0, 0.75, -1.5, true],
  ["radiator, from the nose aisle", 0, -2.7, 0, 0.62, -1.9, true],
  ["bay, from the right front corner", 0.95, -2.4, 0.4, 0.8, -1.8, true],
  ["engine, from the right front corner, out of reach", 1.1, -2.55, 0.1, 0.8, -1.5, false],
  ["engine, from the right side", 1.25, -1.3, 0.1, 0.75, -1.5, true],
  ["roof, from the right side", 1.25, 0.2, 0, 1.36, 0.2, false],
  ["right front door, from the right side", 1.25, -0.4, 0.85, 0.9, -0.4, false],
  ["front bumper, from the nose aisle", 0, -2.7, 0, 0.45, -2.2, false],
  ["raised hood, from the nose aisle", 0, -2.7, 0, 1.75, -1.25, false],
];
let fails = 0;
for (const [label, sx, sz, tx, ty, tz, want] of cases) {
  const wx = car.x + tx, wz = car.z + tz, px = car.x + sx, pz = car.z + sz;
  const eyeY = 1.66, dx = wx - px, dz = wz - pz;
  const yaw = Math.atan2(-dx, -dz), pitch = Math.atan2(ty - eyeY, Math.hypot(dx, dz));
  await setView(px, pz, yaw, pitch); await step(6);
  const r = await page.evaluate(() => {
    const X = window.__EPIPHANY__, v = X.getView(), T = window.THREE, t = X.fp.getTarget();
    const rc = new T.Raycaster(); rc.setFromCamera(new T.Vector2(0, 0), v.camera);
    const hit = rc.intersectObject(v.scene, true).find(h => h.distance > 0.2 && h.object.visible && h.object.material && h.object.material.visible !== false);
    let path = []; for (let o = hit && hit.object; o && path.length < 4; o = o.parent) path.push(o.name || "?");
    const p = v.camera.position;
    return { target: t ? t.id : null, hit: path.join(" < "), dist: hit ? +hit.distance.toFixed(2) : null, cam: [+p.x.toFixed(2), +p.z.toFixed(2)] };
  });
  const ok = (r.target === "sedan") === want;
  if (!ok) fails++;
  log((ok ? "OK  " : "FAIL") + " " + label + ": prompt " + (r.target || "none") + ", wanted " + (want ? "sedan" : "none") + "; first hit " + r.hit + " at " + r.dist + " m; stood at " + r.cam);
  await shot("95_" + label.replace(/[^a-z]+/g, "_"));
}
log("fails:", fails);
