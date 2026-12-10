// New game with both switches: does the prologue runtime start, and what state is the game in.
import { open } from "./lib.mjs";
const g = await open({ init: () => localStorage.setItem("epiphany_dev_prologue", "1"), ready: () => window.__EPIPHANY__ && window.__EPIPHANY__.startNew && window.EPIPHANY_PROLOGUE });
for (let i = 0; i < 6; i++) {
  await g.wait(3000);
  console.log(JSON.stringify(await g.page.evaluate(() => { const s = window.__EPIPHANY__.getState(); return { phase: s.phase, pro: s.prologue, rt: !!window.__EPIPHANY__.prologue, view: window.__EPIPHANY__.prologue ? window.__EPIPHANY__.prologue.view() : null, enabled: window.EPIPHANY_SIM.isPrologueEnabled(), act1: window.EPIPHANY_ACT1.enabled() }; })).slice(0, 400));
}
console.log("errs", JSON.stringify(g.errs.slice(0, 6)));
await g.browser.close();
