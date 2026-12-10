// Dumps the world positions and boxes of the garage nodes the discovery anchors to, after the layout moves,
// and frames the bench and the engine bay as they are now.
import { open } from "./lib.mjs";
const out = process.argv[2];
const g = await open();
const names = ["workbench", "bench_vise", "prop_lamp", "assembly_mat", "pegboard_panel", "metal_shelving", "metal_shelving_bay", "drain_pan", "prop_car", "car_root",
  "stock_valve", "stock_valve_half_top", "stock_valve_hose_inlet", "stock_valve_hose_bypass", "stock_valve_hose_radiator", "stock_valve_clamp_0", "stock_valve_bolt_0",
  "coolant_reservoir_level", "radiator_drain_cock", "car_door_fl", "car_key", "car_ignition", "car_hood", "car_tailpipe", "exhaust_tip", "prop_ship_box", "wall_clock", "prop_clock"];
const r = await g.page.evaluate((names) => {
  const THREE = window.THREE || null;
  const scene = window.EPIPHANY_ACT1.rt.debug.scene();
  const root = window.EPIPHANY_ACT1.rt.debug.root ? window.EPIPHANY_ACT1.rt.debug.root() : null;
  const out = {};
  const find = (n) => { let f = null; scene.traverse((o) => { if (!f && o.name === n) f = o; }); return f; };
  names.forEach((n) => {
    const o = find(n); if (!o) { out[n] = null; return; }
    o.updateWorldMatrix(true, true);
    const e = o.matrixWorld.elements; const b = { min: [1e9, 1e9, 1e9], max: [-1e9, -1e9, -1e9] };
    o.traverse((m) => { if (!m.geometry) return; m.geometry.computeBoundingBox(); const bb = m.geometry.boundingBox.clone().applyMatrix4(m.matrixWorld);
      ["x", "y", "z"].forEach((k, i) => { b.min[i] = Math.min(b.min[i], bb.min[k]); b.max[i] = Math.max(b.max[i], bb.max[k]); }); });
    const f = (v) => v.map((x) => Math.round(x * 1000) / 1000);
    out[n] = { pos: f([e[12], e[13], e[14]]), min: f(b.min), max: f(b.max) };
  });
  return out;
}, names);
for (const [k, v] of Object.entries(r)) console.log(k, JSON.stringify(v));
const P = await g.page.evaluate(() => window.EPIPHANY_ACT1.rt.debug.P); console.log("P.valve", JSON.stringify(P.valve), "P.reservoir", JSON.stringify(P.reservoir));
await g.cam([1.4, 1.7, -0.6, 1.3, 0.9, -2.3]); await g.wait(1500); await g.shot(`${out}/bench_now.png`);
await g.cam([-1.0, 1.5, -0.4, -2.0, 0.8, -1.6]); await g.wait(1500); await g.shot(`${out}/bay_now.png`);
await g.browser.close();
