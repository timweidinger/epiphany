// PR04: the plant door's E prompt from anywhere on the door and frame, at 1.5 m and 2.0 m; and the wayfinding arrow
// above the door (on screen) and at the screen edge (turned away).
import { open } from "./lib.mjs";
const out = process.argv[2];
const g = await open({ ready: () => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_PROLOGUE });
const H = (fn, ...a) => g.page.evaluate(([fn, a]) => window.__EPIPHANY__.prologue[fn](...a), [fn, a]);
const frames = async (n) => { for (let i = 0; i < n; i++) await g.page.screenshot({ path: out + "/_t.png" }); };
for (let i = 0; i < 300; i++) { const v = await g.page.evaluate(() => window.__EPIPHANY__.prologue && window.__EPIPHANY__.prologue.view()); if (v && v.phase === "lot" && v.seated && v.space) break; await g.wait(300); }
await g.wait(5000); await H("standUp"); await frames(6);
await H("lookAt", "plant_lot_entrance_door"); await frames(8);
await g.shot(out + "/arrow_on_screen.png");
console.log("far:", JSON.stringify(await g.page.evaluate(() => window.__EPIPHANY__.hud.wayfind())));
await g.page.evaluate(() => { const F = window.__EPIPHANY__.fp, p = F.getPose(); F.setPose({ x: p.x, z: p.z, yaw: p.yaw + 2.2, pitch: 0 }); }); await frames(6);
await g.shot(out + "/arrow_edge.png");
// The door leaf and frame bounds, and the point 1 m out in front of the door (toward the lot).
const door = await g.page.evaluate(() => {
  const s = window.__EPIPHANY__.getView().scene, B = s.getObjectByName("plant_lot_entrance_door_leaf").parent.constructor;
  const leaf = s.getObjectByName("plant_lot_entrance_door_leaf"), fr = s.getObjectByName("plant_lot_door_frame");
  const T = window.THREE || null;
  const box = (o) => { const b = { min: [1e9, 1e9, 1e9], max: [-1e9, -1e9, -1e9] }; o.updateWorldMatrix(true, true); o.traverse((m) => { if (!m.isMesh) return; m.geometry.computeBoundingBox(); const bb = m.geometry.boundingBox.clone().applyMatrix4(m.matrixWorld); for (let i = 0; i < 3; i++) { const k = "xyz"[i]; b.min[i] = Math.min(b.min[i], bb.min[k]); b.max[i] = Math.max(b.max[i], bb.max[k]); } }); return b; };
  return { leaf: box(leaf), frame: fr ? box(fr) : null };
});
console.log("door:", JSON.stringify(door));
await H("approach", "plant_lot_entrance_door_leaf");
const pose0 = await g.page.evaluate(() => window.__EPIPHANY__.fp.getPose());
const L = door.leaf, F = door.frame || door.leaf;
const cx = (L.min[0] + L.max[0]) / 2, cz = (L.min[2] + L.max[2]) / 2;
const pts = { middle: [cx, (L.min[1] + L.max[1]) / 2, cz], top: [cx, L.max[1] - 0.12, cz], bottom: [cx, L.min[1] + 0.25, cz],
  left: [L.min[0] + 0.08, 1.2, L.min[2] + 0.02], right: [L.max[0] - 0.08, 1.2, L.max[2] - 0.02], frameTop: [cx, F.max[1] - 0.03, cz] };
for (const dist of [1.5, 2.0]) {
  // Stand dist meters out from the door's middle, on the player's side.
  const dx = pose0.x - cx, dz = pose0.z - cz, n = Math.hypot(dx, dz);
  const ok = await g.page.evaluate(([x, z]) => window.__EPIPHANY__.fp.setPose({ x, z, yaw: 0, pitch: 0 }), [cx + dx / n * dist, cz + dz / n * dist]);
  const res = {};
  for (const [k, p] of Object.entries(pts)) {
    await g.page.evaluate((p) => { const F = window.__EPIPHANY__.fp, q = F.getPose(); const dx = p[0] - q.eyeX, dy = p[1] - q.eyeY, dz = p[2] - q.eyeZ; F.setPose({ x: q.x, z: q.z, yaw: Math.atan2(-dx, -dz), pitch: Math.atan2(dy, Math.hypot(dx, dz)) }); }, p);
    await frames(3);
    res[k] = await g.page.evaluate(() => document.getElementById("interactPrompt").classList.contains("hidden") ? "-" : document.getElementById("interactText").textContent);
  }
  console.log("at " + dist + " m (pose ok " + ok + "):", JSON.stringify(res));
  if (dist === 2.0) { await g.page.evaluate((p) => { const F = window.__EPIPHANY__.fp, q = F.getPose(); const dx = p[0] - q.eyeX, dy = p[1] - q.eyeY, dz = p[2] - q.eyeZ; F.setPose({ x: q.x, z: q.z, yaw: Math.atan2(-dx, -dz), pitch: Math.atan2(dy, Math.hypot(dx, dz)) }); }, pts.top); await frames(4); await g.shot(out + "/door_top_2m.png"); }
}
console.log("near:", JSON.stringify(await g.page.evaluate(() => window.__EPIPHANY__.hud.wayfind())));
console.log("errs", JSON.stringify(g.errs.slice(0, 5)));
await g.browser.close();
