// Driver-view frames from car_seat_eye_fl: in the lot as the drive starts, on the road, and in the garage after the
// hand-off. Usage: QA_URL=http://127.0.0.1:<port>/ node tools/proofs/act1_qa/d.mjs tools/proofs/act1_qa/driver_view.js
await page.setViewportSize({ width: 1600, height: 900 });
await page.goto(process.env.QA_URL || "http://127.0.0.1:8817/", { waitUntil: "load", timeout: 180000 });
await page.evaluate(() => { localStorage.clear(); localStorage.setItem("epiphany_dev_discovery", "1"); localStorage.setItem("epiphany_dev_prologue", "1"); });
await page.reload({ waitUntil: "load", timeout: 180000 });
await page.waitForSelector("#btnStartFresh:visible,#btnStart:visible", { timeout: 120000 });
for (let i = 0; i < 6 && await page.evaluate(() => window.__EPIPHANY__.getState().phase === "title"); i++) { await page.click("#btnStartFresh:visible,#btnStart:visible"); await sleep(1500); }
for (let i = 0; i < 240 && !(await page.evaluate(() => !!(window.__EPIPHANY__.prologue && window.__EPIPHANY__.prologue.view()))); i++) await sleep(500);
log("jump", await page.evaluate(() => window.__EPIPHANY__.prologue.jumpTo("drive")));
// The car rolls once the fade-in ends; force frames while waiting (idle headless pages stop drawing).
const t0 = Date.now();
for (const [at, name] of [[2500, "driver_lot"], [10000, "driver_drive_a"], [17000, "driver_drive_b"]]) {
  while (Date.now() - t0 < at) { await page.screenshot(); await sleep(100); }
  await shot(name);
}
const eyeWorld = () => page.evaluate(() => { const G = window.__EPIPHANY__.getScene(); let e = null; G.scene.traverse(o => { if (!e && o.name === "car_seat_eye_fl") e = o; });
  if (!e) return null; e.updateWorldMatrix(true, false); const p = e.getWorldPosition(new G.THREE.Vector3()); const f = new G.THREE.Vector3(0, 0, -1).applyQuaternion(e.getWorldQuaternion(new G.THREE.Quaternion())); return [p.x, p.y, p.z, p.x + f.x, p.y + f.y, p.z + f.z]; });
for (let i = 0; i < 360 && !(await page.evaluate(() => document.body.classList.contains("garageReady") && window.__EPIPHANY__.getState().phase !== "prologue")); i++) { await page.screenshot(); await sleep(400); }
await sleep(6000);
const e = await eyeWorld(); log("garage eye", e);
if (e) { await page.evaluate((e) => window.__EPIPHANY__.setCustomCamera(e[0], e[1], e[2], e[3], e[4], e[5]), e); for (let i = 0; i < 15; i++) { await page.screenshot(); await sleep(100); } await shot("driver_garage"); }
