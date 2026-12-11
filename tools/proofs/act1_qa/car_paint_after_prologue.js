// The car paint after the prologue hands off to the garage (pale mint bug): jumps to the drive, waits for the garage,
// then shoots the garage view and the car side. Usage: QA_URL=http://127.0.0.1:<port>/ TAG=<name> node tools/proofs/act1_qa/d.mjs tools/proofs/act1_qa/car_paint_after_prologue.js
await page.setViewportSize({ width: 1600, height: 900 });
await page.goto(process.env.QA_URL || "http://127.0.0.1:8817/", { waitUntil: "load", timeout: 180000 });
await page.evaluate(() => { localStorage.clear(); localStorage.setItem("epiphany_dev_discovery", "1"); localStorage.setItem("epiphany_dev_prologue", "1"); });
await page.reload({ waitUntil: "load", timeout: 180000 });
await page.waitForSelector("#btnStartFresh:visible,#btnStart:visible", { timeout: 120000 });
for (let i = 0; i < 6 && await page.evaluate(() => window.__EPIPHANY__.getState().phase === "title"); i++) { await page.click("#btnStartFresh:visible,#btnStart:visible"); await sleep(1500); }
for (let i = 0; i < 240 && !(await page.evaluate(() => !!(window.__EPIPHANY__.prologue && window.__EPIPHANY__.prologue.view()))); i++) await sleep(500);
log("jump", await page.evaluate(() => window.__EPIPHANY__.prologue.jumpTo("drive")));
const t = Date.now();
while (Date.now() - t < 180000) { const s = await page.evaluate(() => { const st = window.__EPIPHANY__.getState(); return { ph: st.phase, pp: st.prologue && st.prologue.phase, done: !!(st.prologue && st.prologue.done) }; }); if (s.ph !== "prologue" && s.ph !== "title" && Date.now() - t > 30000) { log("state", s); break; } await sleep(1000); }
await page.waitForFunction(() => window.__EPIPHANY__.isGarageReady && window.__EPIPHANY__.isGarageReady(), null, { timeout: 180000 }).catch(e => log("ready wait", String(e).slice(0, 80)));
await sleep(8000);

await shot(process.env.TAG + "_garage_view");
await page.evaluate(() => { window.__EPIPHANY__.setCustomCamera(0.6, 1.3, 1.2, -1.6, 0.7, -0.8); }); await sleep(2500); await shot(process.env.TAG + "_side");
log(await page.evaluate(() => { const sc = window.__EPIPHANY__.getScene().scene; const o = {}; sc.traverse(x => { if (x.isMesh) [].concat(x.material).forEach(m => { if (m && m.name === "gw_car_paint" && !o.p) o.p = { env: m.envMap && m.envMap.uuid, envI: m.envMapIntensity, w: !!m.userData.weathered, mr: [m.metalness, m.roughness], cc: m.clearcoat }; }); }); o.sceneEnv = sc.environment && sc.environment.uuid; o.envI = sc.environmentIntensity; o.bg = sc.background && (sc.background.isColor ? sc.background.getHexString() : "tex"); o.morningState = window.__EPIPHANY__.getRendererState(); return o; }));
