// Usage: node probe16.mjs <outDir>. Close looks at the new hacksaw at the valve and the manual's dog-eared spec page.
import { open } from "./lib.mjs";
const g = await open();
const D = process.argv[2];
await g.dbg("sawAtVise");
await g.cam([-1.48, 0.95, -1.06, -1.645, 0.822, -1.24]); await g.wait(2200); await g.shot(D + "/fix_saw_close.png");
await g.cam([-1.4, 1.05, -1.3, -1.645, 0.822, -1.24]); await g.wait(1500); await g.shot(D + "/fix_saw_side.png");
console.log("errs", JSON.stringify(g.errs.slice(0, 4)));
await g.browser.close();
