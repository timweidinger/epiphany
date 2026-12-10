// One raster still with the grade's grain off, for checking fine shading patterns. Usage:
// GRAIN=keep leaves the grain on. TOD=morning shoots the morning state. GRADE='{"exposure":2.2}' sets grade values. SHOT='[[px,py,pz],[lx,ly,lz]]' node tools/proofs/still_nograin.mjs <distDir> <out.png>
import { launch, frames, startGarage } from "./clarity_lib.mjs";
const [dist, out] = process.argv.slice(2);
const [pos, look] = JSON.parse(process.env.SHOT);
const { browser, page, server } = await launch(dist, { width: 1280, height: 854 });
try {
  await startGarage(page);
  if (process.env.TOD === "morning") { await page.evaluate(() => window.__EPIPHANY__.setMorning(true)); await page.waitForTimeout(2500); }
  if (process.env.GRADE) await page.evaluate((g) => window.__EPIPHANY__.perf.setGrade(g), JSON.parse(process.env.GRADE));
  await page.evaluate(({ pos, look, keepGrain }) => { if (!keepGrain) window.__EPIPHANY__.perf.setGrade({ grain: 0 }); window.__EPIPHANY__.setCustomCamera(pos[0], pos[1], pos[2], look[0], look[1], look[2]); }, { pos, look, keepGrain: process.env.GRAIN === "keep" });
  await frames(page, 60);
  await page.screenshot({ path: out, timeout: 300000 });
} finally { await browser.close(); server.close(); }
