// The re-anchored stage 1 and 2 positions on the current room and car: the bench, and each close-up's view.
import { open } from "./lib.mjs";
const out = process.argv[2];
const g = await open();
const P = await g.page.evaluate(() => window.EPIPHANY_ACT1.rt.debug.P);
const views = {
  bench: [[1.4, 1.75, -0.7], [1.0, 0.9, -2.4]],
  lean: [P.lean.pos, P.lean.look],
  crouch: [P.crouch.pos, P.crouch.look],
  aisle: [[-3.0, 1.66, 0.4], [-2.1, 0.8, -1.6]],
  reservoir: [[P.reservoir[0] + 0.5, 1.4, P.reservoir[2] + 0.4], P.reservoir],
  valveClose: [[P.valve[0] - 0.28, P.valve[1] + 0.22, P.valve[2] + 0.06], P.valve],
};
for (const [k, [p, l]] of Object.entries(views)) { await g.cam([...p, ...l]); await g.wait(1200); await g.shot(`${out}/v_${k}.png`); }
console.log("named", JSON.stringify(await g.page.evaluate(() => { const c = {}; window.EPIPHANY_ACT1.rt.debug.scene().traverse((o) => { if (/^(drain_pan|stock_valve|coolant_reservoir)$/.test(o.name)) c[o.name] = (c[o.name] || 0) + 1 + (o.visible ? "v" : "h"); }); return c; })));
console.log(JSON.stringify({ valve: P.valve, reservoir: P.reservoir, drip: P.drip, cardboard: P.cardboard, hoseClip: P.hoseClip, tailpipe: P.tailpipe, towel: P.towelRoll }));
console.log("errs", JSON.stringify(g.errs.slice(0, 5)));
await g.browser.close();
