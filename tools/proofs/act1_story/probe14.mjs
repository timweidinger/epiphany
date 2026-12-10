import { open } from "./lib.mjs";
const g = await open();
const D = process.argv[2];
await g.fp(-0.62, -1.74, -1.0, 1.02, -2.16); await g.wait(1500);
await g.dbg("inspectPose", "top_half", [-0.8, 0.45, 0.2]);
await g.dbg("inspect", "top_half"); await g.wait(2000);
for (const y of [0, 3.14]) { await g.dbg("boreTurn", y); await g.wait(1200); await g.shot(D + "/bore_y" + Math.round(y * 100) + ".png"); }
console.log("errs", JSON.stringify(g.errs.slice(0, 3)));
await g.browser.close();
