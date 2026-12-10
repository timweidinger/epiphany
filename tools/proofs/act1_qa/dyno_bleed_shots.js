// Dyno gauge bleed-down: fresh start, build all 20, run the dyno with R, then shoot the gauge at 0 to 75 s after the pass.
// Builds through the debug API: the hands-on bench has no Fit button. installNextPart arms the torque step for a bolt, commitTorque(12.0) seats it.
const fit = () => page.evaluate(() => { const E = window.__EPIPHANY__; if (E.getState().installedParts.length < 20) { E.installNextPart(); E.commitTorque(12.0); } });
const st = () => page.evaluate(() => { const s = window.__EPIPHANY__.getState(); return { phase: s.phase, n: s.installedParts.length, done: s.dyno && s.dyno.completed, run: s.dyno && s.dyno.running, bar: s.dyno && s.dyno.pressureBar, packed: s.packedPrototype }; });
await page.goto((process.env.QA_URL || "http://127.0.0.1:8817/"), { waitUntil: "load", timeout: 180000 });
await page.waitForSelector("#btnStart:visible,#btnContinue:visible,#btnStartFresh:visible", { timeout: 120000 });
const fresh = await page.$("#btnStartFresh");
if (fresh && await fresh.isVisible()) { await fresh.click(); await sleep(600); await fresh.click(); } else await page.click("#btnStart");
await page.waitForFunction(() => window.__EPIPHANY__.isGarageReady() && !document.body.classList.contains("epi-loading"), null, { timeout: 180000 });
await sleep(2000); log("start", JSON.stringify(await st()));
await page.click("#navBench"); await sleep(1500);
for (let w = 0; w < 80; w++) { if ((await page.evaluate(() => window.__EPIPHANY__.getState().installedParts.length)) >= 20) break; await fit(); await sleep(600); }
log("built", JSON.stringify(await st()));
await page.click("#navDyno"); await sleep(2000);
await page.waitForFunction(() => { const b = document.getElementById("btnRunDyno"); return b && b.offsetParent && !b.disabled; }, null, { timeout: 120000 }).catch(e => log("run btn wait", String(e).slice(0, 80)));
await page.keyboard.press("r"); await sleep(1500); if (!(await st()).run) { log("R key did not start; dom click"); await page.evaluate(() => document.getElementById("btnRunDyno").click()); } log("after start", JSON.stringify(await st())); const t0 = Date.now();
for (let i = 0; i < 240; i++) { await sleep(1000); const s = await st(); if (s.done && !s.run) break; }
const tp = Date.now(); log("passed after ms", tp - t0, JSON.stringify(await st()));
const needle = () => page.evaluate(() => { let n = null; const root = window.__EPIPHANY__.scene || null; return n; });
for (const at of [0, 5, 10, 20, 30, 45, 60, 75]) { while (Date.now() - tp < at * 1000) await sleep(200);
  const s = await st(); log("t+" + at + "s", JSON.stringify(s)); await shot("m12_bleed_t" + String(at).padStart(2, "0")); }
