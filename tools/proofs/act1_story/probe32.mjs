// Wayfinding at 1280x720: the lot start (seated, standing), turned away, the first door's upper half with its E
// prompt; then the cost of the car's rims in the to_car scene (frame rate and draw calls with the rims, without, with).
import { open } from "./lib.mjs";
const out = process.argv[2];
// UNCAPPED=1: no vsync or frame-rate limit, so the frame rate measures render cost.
const g = await open({ args: process.env.UNCAPPED === "1" ? ["--disable-gpu-vsync", "--disable-frame-rate-limit"] : [], ready: () => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_PROLOGUE });
const H = (fn, ...a) => g.page.evaluate(([fn, a]) => window.__EPIPHANY__.prologue[fn](...a), [fn, a]);
const frames = async (n) => { for (let i = 0; i < n; i++) await g.page.screenshot({ path: out + "/_t.png" }); };
const aim = (p) => g.page.evaluate((p) => { const F = window.__EPIPHANY__.fp, q = F.getPose(); const dx = p[0] - q.eyeX, dy = p[1] - q.eyeY, dz = p[2] - q.eyeZ; F.setPose({ x: q.x, z: q.z, yaw: Math.atan2(-dx, -dz), pitch: Math.atan2(dy, Math.hypot(dx, dz)) }); }, p);
for (let i = 0; i < 300; i++) { const v = await g.page.evaluate(() => window.__EPIPHANY__.prologue && window.__EPIPHANY__.prologue.view()); if (v && v.phase === "lot" && v.seated && v.space) break; await g.wait(300); }
await g.wait(5000); await frames(4); await g.shot(out + "/s1_lot_seated.png");
await H("standUp"); await frames(6); await H("lookAt", "plant_lot_entrance_door"); await frames(6); await g.shot(out + "/s2_lot_standing.png");
await g.page.evaluate(() => { const F = window.__EPIPHANY__.fp, p = F.getPose(); F.setPose({ x: p.x, z: p.z, yaw: p.yaw + 2.2, pitch: 0 }); }); await frames(6); await g.shot(out + "/s3_turned_away.png");
const L = await g.page.evaluate(() => { const o = window.__EPIPHANY__.getView().scene.getObjectByName("plant_lot_entrance_door_leaf"); o.updateWorldMatrix(true, true); const b = { min: [1e9, 1e9, 1e9], max: [-1e9, -1e9, -1e9] }; o.traverse((m) => { if (!m.isMesh) return; m.geometry.computeBoundingBox(); const bb = m.geometry.boundingBox.clone().applyMatrix4(m.matrixWorld); "xyz".split("").forEach((k, i) => { b.min[i] = Math.min(b.min[i], bb.min[k]); b.max[i] = Math.max(b.max[i], bb.max[k]); }); }); return b; });
await H("approach", "plant_lot_entrance_door_leaf");
const p0 = await g.page.evaluate(() => window.__EPIPHANY__.fp.getPose());
const cx = (L.min[0] + L.max[0]) / 2, cz = (L.min[2] + L.max[2]) / 2, n = Math.hypot(p0.x - cx, p0.z - cz);
await g.page.evaluate(([x, z]) => window.__EPIPHANY__.fp.setPose({ x, z, yaw: 0, pitch: 0 }), [cx + (p0.x - cx) / n * 1.9, cz + (p0.z - cz) / n * 1.9]);
await aim([cx, L.max[1] - 0.35, cz]); await frames(6);
console.log("door upper half prompt:", await g.page.evaluate(() => document.getElementById("interactPrompt").classList.contains("hidden") ? "-" : document.getElementById("interactText").textContent));
await g.shot(out + "/s4_door_upper_half.png");
// The car's rims: frames counted on requestAnimationFrame over 5 s, with screenshots keeping frames coming.
console.log(await H("jumpTo", "to_car"));
for (let i = 0; i < 200; i++) { const v = await H("view"); if (v.space === "plant_lot") break; await g.wait(300); }
await frames(20); await H("lookAt", "plant_lot_car_door"); await frames(10);
const measure = async (label) => {
  await g.page.evaluate(() => { const gen = window.__gen = (window.__gen || 0) + 1; window.__fc = 0; const f = () => { if (window.__gen !== gen) return; window.__fc++; requestAnimationFrame(f); }; requestAnimationFrame(f); window.__t0 = performance.now(); });
  const t0 = Date.now(); while (Date.now() - t0 < 5000) await g.page.screenshot({ path: out + "/_t.png" });
  const r = await g.page.evaluate(() => { window.__gen++; const R = window.__EPIPHANY__.getView(); return { fps: Math.round(window.__fc / ((performance.now() - window.__t0) / 1000) * 10) / 10, rims: R.scene.getObjectByName("act1_wayfind_cue").children.length }; });
  console.log(label.padEnd(14), JSON.stringify(r));
};
await measure("rims on");
await g.page.evaluate(() => { const c = window.__EPIPHANY__.getView().scene.getObjectByName("act1_wayfind_cue"); window.__kids = c.children.slice(); c.clear(); });
await measure("rims off");
await g.page.evaluate(() => { const c = window.__EPIPHANY__.getView().scene.getObjectByName("act1_wayfind_cue"); window.__kids.forEach((k) => c.add(k)); });
await measure("rims on again");
await g.shot(out + "/s5_to_car.png");
console.log("errs", JSON.stringify(g.errs.slice(0, 5)));
await g.browser.close();
