// The bridge to the assembly in the game: a save at the end of the teardown, then the runtime's own bridge
// (narrator line, parts ordered and delivered, box opened). Reports the phase, the HUD objective and a part install.
import { open } from "./lib.mjs";
const out = process.argv[2];
const g = await open();
await g.page.evaluate(() => {
  const E = window.__EPIPHANY__, SIM = window.EPIPHANY_SIM, STORY = window.EPIPHANY_ACT1_STORY;
  let s = E.getState();
  for (const st of STORY.STEPS.slice(0, STORY.STEPS.findIndex((x) => x.id === "walt_order"))) {
    if (s.act1.done[st.id]) continue;
    if (st.needsFlag) s = SIM.act1SetFlag(s, st.needsFlag, true);
    if (st.forbidsFlag) s = SIM.act1SetFlag(s, st.forbidsFlag, false);
    const r = SIM.act1Advance(s, st.id); if (!r.ok) throw new Error(st.id + ": " + r.reason); s = r.state;
  }
  s = SIM.act1SetFlag(s, "doorOpen", true);
  E.setStateForTest(s);
  window.EPIPHANY_ACT1.rt.begin();
});
const t0 = Date.now();
let st;
while (Date.now() - t0 < 60000) { st = await g.page.evaluate(() => { const s = window.__EPIPHANY__.getState(); return { phase: s.phase, day: s.day, clock: s.clockMin, opened: !!s.act1.done.box_opened, obj: (document.getElementById("objText") || {}).textContent }; }); if (st.opened) break; await g.wait(500); }
console.log("after bridge", JSON.stringify(st), "s", Math.round((Date.now() - t0) / 1000));
console.log("voice", JSON.stringify(await g.page.evaluate(() => window.EPIPHANY_ACT1.rt.debug.voiceLog())));
await g.wait(3000);
await g.cam([1.4, 1.75, -0.7, 1.0, 0.9, -2.4]); await g.wait(1500); await g.shot(`${out}/bench_after_bridge.png`);
console.log("install part 1", JSON.stringify(await g.page.evaluate(() => { const r = window.EPIPHANY_SIM.installPart(window.__EPIPHANY__.getState(), 1, 12); return { ok: r.ok, reason: r.reason }; })));
console.log("errs", JSON.stringify(g.errs.slice(0, 5)));
await g.browser.close();
