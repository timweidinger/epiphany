// Which meshes shadow the parts mat (epi-controls). Samples a grid of points on the assembly mat's top and, for each
// shadow-casting light, casts a ray from the point toward the light; counts the first shadow-casting mesh in the way.
// Usage: a snippet for the r17_controls harness (supplies fresh, step, log):
//   cat vprelude.js $WT/tools/proofs/mat_shadow_casters.js > $SP/run.js; PROOF=<out dir> node d.mjs $SP/run.js
await fresh();
for (let i = 0; i < 400 && await page.evaluate(() => document.body.classList.contains("epi-loading")); i++) await step(10);
log(JSON.stringify(await page.evaluate(() => {
  const v = window.__EPIPHANY__.getView(), T = window.THREE, scene = v.scene;
  scene.updateMatrixWorld(true);
  const mat = scene.getObjectByName("assembly_mat") || scene.getObjectByName("workbench");
  const box = new T.Box3().setFromObject(mat);
  const lights = [], casters = [];
  scene.traverse(o => {
    let shown = true; for (let p = o; p; p = p.parent) if (!p.visible) shown = false;
    if (!shown) return;
    if (o.isLight && o.castShadow && o.intensity > 0) lights.push(o);
    if (o.isMesh && o.castShadow) { const m = Array.isArray(o.material) ? o.material[0] : o.material; if (m && m.visible !== false) casters.push(o); }
  });
  const rc = new T.Raycaster(), out = { mat: mat.name, matBox: [box.min.toArray().map(n => +n.toFixed(2)), box.max.toArray().map(n => +n.toFixed(2))], lights: {} };
  const lp = new T.Vector3(), p = new T.Vector3(), dir = new T.Vector3();
  for (const L of lights) {
    const counts = {};
    let n = 0;
    for (let i = 0; i <= 8; i++) for (let j = 0; j <= 6; j++) {
      p.set(box.min.x + (box.max.x - box.min.x) * i / 8, box.max.y + 0.01, box.min.z + (box.max.z - box.min.z) * j / 6);
      if (L.isDirectionalLight) { dir.copy(L.position).sub(L.target.position).normalize(); rc.set(p, dir); rc.far = 20; }
      else { L.getWorldPosition(lp); dir.copy(lp).sub(p); rc.far = dir.length() - 0.05; rc.set(p, dir.normalize()); }
      const hit = rc.intersectObjects(casters, false)[0];
      n++;
      const path = []; for (let q = hit && hit.object; q && path.length < 3; q = q.parent) path.push(q.name || q.type);
      const k = hit ? path.join(" < ") : "lit";
      counts[k] = (counts[k] || 0) + 1;
    }
    L.getWorldPosition(lp);
    out.lights[(L.name || L.type) + " at " + lp.toArray().map(x => x.toFixed(2)).join(",")] = counts;
  }
  return out;
}), null, 1));
