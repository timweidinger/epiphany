// Player shadow check (epi-controls). Stands at the bench and in the bay, lists every shadow-casting mesh whose
// bounds come within 0.6 m of the camera, and takes a screenshot at each spot plus one after a sideways step, so a
// shadow that follows the player shows up in the pair.
// Usage: this is a snippet for the r17_controls harness, which supplies fresh, step, setView, shot and log:
//   source /home/tim/dirac/docs/epiphany/proofs/r17_controls/harness/env.sh
//   node serve.mjs $WT/dist 8461 & node browser.mjs &   (from the harness folder)
//   cat vprelude.js $WT/tools/proofs/player_shadow.js > $SP/run.js; PROOF=<out dir> node d.mjs $SP/run.js
await fresh();
for (let i = 0; i < 400 && await page.evaluate(() => document.body.classList.contains("epi-loading")); i++) await step(10);
const casters = () => page.evaluate(() => {
  const v = window.__EPIPHANY__.getView(), T = window.THREE, cam = v.camera.position, box = new T.Box3(), out = [];
  v.scene.traverse(o => {
    if (!o.isMesh || !o.castShadow) return;
    let shown = true; for (let p = o; p; p = p.parent) if (!p.visible) shown = false;
    if (!shown) return;
    box.setFromObject(o);
    const d = box.distanceToPoint(cam);
    if (d < 0.6) {
      const path = []; for (let p = o; p && path.length < 4; p = p.parent) path.push(p.name || p.type);
      const s = box.getSize(new T.Vector3());
      out.push(path.join(" < ") + " d " + d.toFixed(2) + " size " + [s.x, s.y, s.z].map(n => n.toFixed(2)).join("x"));
    }
  });
  return out;
});
const places = [["bench", 0.95, -1.55, 0, -0.75], ["bay", -0.4, -1.4, Math.PI / 2, -0.6]];
for (const [name, x, z, yaw, pitch] of places) {
  await setView(x, z, yaw, pitch); await step(20);
  log(name, "shadow casters near the camera:", JSON.stringify(await casters(), null, 1));
  await shot("98_" + name);
  await setView(x + 0.3, z, yaw, pitch); await step(20);
  await shot("98_" + name + "_stepped");
}
