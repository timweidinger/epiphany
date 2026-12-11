// Glen (the seated executive body stood up) from the side and the front, at leg angles given on the command line:
// node probe36.mjs <out> <thigh rad> <shin rad>.
import { open } from "./lib.mjs";
const [out, th, sh] = [process.argv[2], +process.argv[3], +process.argv[4]];
const g = await open({ ready: () => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_PROLOGUE });
const H = (fn, ...a) => g.page.evaluate(([fn, a]) => window.__EPIPHANY__.prologue[fn](...a), [fn, a]);
for (let i = 0; i < 400; i++) { const v = await H("view"); if (v.phase === "lot" && v.space) break; await g.wait(300); }
console.log(await H("jumpTo", "all_hands"));
for (let i = 0; i < 400; i++) { const v = await H("view"); if (v.space === "plant_floor" && !v.people.some((p) => /stub/.test(p)) && v.people.includes("glen")) break; await g.page.screenshot({ path: out + "/_t.png" }); }
const G = await g.page.evaluate(([th, sh]) => {
  let glen = null; window.__EPIPHANY__.getView().scene.traverse((n) => { if (n.name === "prologue_glen") glen = n; });
  const b = {}; glen.traverse((o) => { if (o.isBone) { const k = o.name.replace(/_\d+$/, ""); if (!b[k]) b[k] = o; } });
  ["l", "r"].forEach((s) => { b["upperleg01_" + s].rotation.x = th; b["lowerleg01_" + s].rotation.x = sh; });
  const p = glen.getWorldPosition(glen.position.clone()); return [p.x, p.y, p.z];
}, [th, sh]);
await g.cam([G[0] + 2.6, 1.0, G[2], G[0], 0.9, G[2]]); for (let i = 0; i < 6; i++) await g.page.screenshot({ path: out + "/_t.png" });
await g.shot(out + "/glen_side.png");
await g.browser.close();
