// The new inner voice in the garage: a look-at (the bills, then the calendar) and a quiet-moment thought.
import { open } from "./lib.mjs";
const g = await open();
const log = () => g.page.evaluate(() => window.EPIPHANY_ACT1.rt.debug.voiceLog());
const at = (n) => g.page.evaluate((n) => { const o = window.EPIPHANY_ACT1.rt.debug.scene().getObjectByName(n); o.updateWorldMatrix(true, false); const e = o.matrixWorld.elements; return [e[12], e[13], e[14]]; }, n);
await g.wait(40000); // let the opening narration and its thoughts finish
console.log("start", JSON.stringify(await log()));
const b = await at("bench_bills");
await g.fp(b[0], b[2] + 0.9, b[0], b[1], b[2]);
for (let i = 0; i < 40 && !(await log()).includes("p_look_bills"); i++) await g.wait(1000);
console.log("after bills", JSON.stringify(await log()));

const t0 = Date.now();
for (let i = 0; i < 100 && !(await log()).some((x) => /^p_quiet_/.test(x)); i++) await g.wait(1000);
console.log("quiet after", Math.round((Date.now() - t0) / 1000), "s", JSON.stringify(await log()));
console.log("heard", JSON.stringify(await g.page.evaluate(() => window.__EPIPHANY__.getState().act1.heard)));
console.log("errs", JSON.stringify(g.errs.slice(0, 5)));
await g.browser.close();
