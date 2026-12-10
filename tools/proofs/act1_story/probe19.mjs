// Aims the held UV torch from the left aisle at the drip and reports the cone against the dye trail and stain.
import { open } from "./lib.mjs";
const g = await open();
const P = await g.page.evaluate(() => window.EPIPHANY_ACT1.rt.debug.P);
const L = [P.valve[0] - 0.75, P.valve[2] + 0.15];
await g.dbg("use", "flash"); await g.wait(1500);
await g.page.evaluate(() => window.EPIPHANY_ACT1.rt.debug.uvOn && window.EPIPHANY_ACT1.rt.debug.uvOn(true));
for (const t of [[P.drip[0], 0.02, P.drip[2]], [(P.valve[0] + P.drip[0]) / 2, 0.45, (P.valve[2] + P.drip[2]) / 2], P.valve]) {
  const ok = await g.fp(L[0], L[1], t[0], t[1], t[2]); await g.wait(600);
  console.log("fp", ok, JSON.stringify(await g.page.evaluate(() => window.__EPIPHANY__.fp.getPose())), JSON.stringify(await g.dbg("uvProbe")));
}
await g.browser.close();
