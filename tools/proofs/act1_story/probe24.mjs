// Candidate views for the drain (from the nose, at radiator_drain_cock) and the vise (epi-controls' GARAGE_SPOTS.vise).
import { open } from "./lib.mjs";
const out = process.argv[2];
const g = await open();
const d = await g.page.evaluate(() => {
  const rt = window.EPIPHANY_ACT1.rt, sc = rt.debug.scene();
  const wpos = (n) => { const o = sc.getObjectByName(n); if (!o) return null; o.updateWorldMatrix(true, false); const e = o.matrixWorld.elements; return [e[12], e[13], e[14]]; };
  const S = window.EPIPHANY_FP.GARAGE_SPOTS.vise, GW = window.EPIPHANY_GARAGE_WORLD;
  const mv = (p) => GW.movePoint(S.moveWith, p);
  return { Q: { cock: rt.debug.Q.cock, drain: rt.debug.Q.drain, panUnder: rt.debug.Q.panUnder, viseView: rt.debug.Q.viseView, vise: rt.debug.Q.vise }, cock: wpos("radiator_drain_cock"), viseNode: wpos("bench_vise"), spotEye: mv(S.eye), spotLook: mv(S.look) };
});
console.log(JSON.stringify(d));
const c = d.cock;
const v = d.viseNode;
const views = {
  warm: [[1.4, 1.75, -0.7], [1.0, 0.9, -2.4]],
  drain_a: [[c[0] + 0.05, 0.22, c[2] - 0.95], [c[0], c[1] - 0.05, c[2]]],
  drain_c: [[c[0] + 0.05, 0.2, c[2] - 0.75], [c[0], c[1] - 0.06, c[2]]],
  vise_c: [[v[0] + 0.32, v[1] + 0.42, v[2] + 0.3], [v[0] + 0.02, v[1] + 0.1, v[2]]],
  vise_d: [[v[0] + 0.12, v[1] + 0.48, v[2] + 0.38], [v[0] + 0.02, v[1] + 0.1, v[2]]],
};
for (const [k, [p, l]] of Object.entries(views)) { await g.cam([...p, ...l]); await g.wait(1200); await g.shot(`${out}/c_${k}.png`); }
console.log("errs", JSON.stringify(g.errs.slice(0, 5)));
await g.browser.close();
