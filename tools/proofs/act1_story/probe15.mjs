// Usage: node probe15.mjs <outDir>  (server on 127.0.0.1:8931 serving dist/ with the discovery switch set by lib.mjs)
// Shoots the stage 2 review fixes without replaying the story: held stub, aged manual, seated pan, hacksaw, cut face.
import { open } from "./lib.mjs";
const g = await open();
const D = process.argv[2];
await g.fp(0.42, -1.35, 0.42, 0.9, -2.22); await g.wait(900);
await g.dbg("use", "stub"); await g.wait(1800); await g.shot(D + "/fix_stub.png");
await g.dbg("use", "stub"); await g.wait(900);
await g.fp(2.2, -1.28, 2.25, 1.5, -2.62); await g.wait(600);
await g.dbg("readManual", false); await g.wait(1800); await g.shot(D + "/fix_manual.png");
await g.dbg("readManual", true); await g.wait(1200); await g.shot(D + "/fix_manual_spec.png");
await g.page.evaluate(() => window.__EPIPHANY__.setCustomCamera(-0.66, 0.3, -2.05 + 0.0, -0.95, 0.0, -2.0));
await g.wait(2000); await g.shot(D + "/fix_pan.png");
await g.page.evaluate(() => window.__EPIPHANY__.clearCustomCamera());
await g.dbg("sawAtVise"); await g.cam([-1.27, 1.13, -1.0, -1.645, 0.822, -1.24]); await g.wait(2000); await g.shot(D + "/fix_saw.png");
await g.page.evaluate(() => window.__EPIPHANY__.clearCustomCamera());
await g.fp(-0.62, -1.74, -1.0, 1.02, -2.16); await g.wait(800);
await g.dbg("inspectPose", "top_half", [-0.8, 0.45, 0.2]); await g.dbg("inspect", "top_half"); await g.wait(2000); await g.shot(D + "/fix_cutface.png");
console.log("errs", JSON.stringify(g.errs.slice(0, 4)));
await g.browser.close();
