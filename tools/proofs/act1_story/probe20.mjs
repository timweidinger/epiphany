// Goes from the lot seat into the real entrance and reports what covers the screen there.
import { open } from "./lib.mjs";
const out = process.argv[2];
const g = await open({ init: () => localStorage.setItem("epiphany_dev_prologue", "1") });
const H = (fn, ...a) => g.page.evaluate(([fn, a]) => window.__EPIPHANY__.prologue[fn](...a), [fn, a]);
for (let i = 0; i < 200 && (await H("view")).phase !== "lot"; i++) await g.wait(200);
await g.wait(3000); await H("standUp"); await g.wait(1500);
console.log(await H("approach", "plant_lot_entrance_door"), await H("interact", "plant_lot_entrance_door"));
for (let i = 0; i < 300 && (await H("view")).space !== "plant_entrance"; i++) await g.wait(200);
await g.wait(5000);
const info = await g.page.evaluate(() => {
  const covers = [];
  document.querySelectorAll("body *").forEach((el) => {
    const cs = getComputedStyle(el); if (cs.display === "none" || cs.visibility === "hidden" || +cs.opacity < 0.5) return;
    const r = el.getBoundingClientRect(); if (r.width >= innerWidth * 0.9 && r.height >= innerHeight * 0.9 && (cs.position === "fixed" || cs.position === "absolute")) covers.push((el.id || el.className || el.tagName) + " z" + cs.zIndex + " bg" + cs.backgroundColor + " op" + cs.opacity);
  });
  const E = window.__EPIPHANY__; const p = E.fp.getPose();
  return { covers, pose: p, plantActive: E.plant.isActive(), space: E.plant.space ? Object.keys(E.plant.space.nodes).length : null, phase: E.getState().phase, view: E.prologue.view() };
});
console.log(JSON.stringify(info, null, 1).slice(0, 2500));
console.log("errs", JSON.stringify(g.errs.slice(0, 6)));
await g.shot(`${out}/entrance_probe.png`);
await g.browser.close();
