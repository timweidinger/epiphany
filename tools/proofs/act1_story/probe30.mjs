// Wayfinding cue render check: the shells' state in the scene at the press, and a frame with a plain red stand-in.
import { open } from "./lib.mjs";
const out = process.argv[2];
const g = await open({ ready: () => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_PROLOGUE });
const H = (fn, ...a) => g.page.evaluate(([fn, a]) => window.__EPIPHANY__.prologue[fn](...a), [fn, a]);
for (let i = 0; i < 300; i++) { const v = await g.page.evaluate(() => window.__EPIPHANY__.prologue && window.__EPIPHANY__.prologue.view()); if (v && v.phase === "lot" && v.space) break; await g.wait(300); }
await g.wait(4000);
console.log(await H("jumpTo", "press"));
for (let i = 0; i < 100; i++) { const v = await H("view"); if (v.space === "plant_floor") break; await g.wait(300); }
for (let i = 0; i < 12; i++) await g.page.screenshot({ path: out + "/_t.png" });
console.log(JSON.stringify(await g.page.evaluate(() => {
  const s = window.__EPIPHANY__.getView().scene, cue = s.getObjectByName("act1_wayfind_cue"), gh = s.getObjectByName("act1_wayfind_ghost");
  const sh = cue && cue.children[0];
  const p = []; for (let x = cue; x; x = x.parent) p.push((x.name || x.type) + (x.visible ? "" : "(hidden)"));
  return { inScene: !!cue, path: p, kids: cue && cue.children.length, vis: cue && cue.visible, op: sh && sh.material.uniforms.opacity.value, layers: sh && sh.layers.mask, camLayers: window.__EPIPHANY__.getView().camera.layers.mask,
    srcPos: sh && sh.userData.src.getWorldPosition(new sh.position.constructor()).toArray(), m: sh && sh.matrixWorld.elements.slice(12, 15), ghost: gh && [gh.visible, gh.position.toArray(), gh.scale.toArray()], way: window.__EPIPHANY__.hud.wayfind() };
})));
await g.shot(out + "/probe30_a.png");
await g.browser.close();
