// Proof for the dyno gauge's bleed-down: runs the real 30 s thermal cycle through the Run button, then samples
// the needle (in psi, from the 0 to 30 psi dial mapping) about once a second for a minute after the pass.
// Prints every third sample and writes needle_decay_0s.png, needle_decay_20s.png and needle_decay_60s.png.
// Usage: PLAYWRIGHT_PATH=<playwright module dir> node tools/proofs/dyno_needle_bleed.mjs <baseUrl> <outDir>
//   Serve a fresh dist/ first (bash build.sh) on a port you have checked is yours: other agents run servers
//   on nearby ports, and a shared port silently tests their build.
import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH);
const BASE = process.argv[2], OUT = process.argv[3];
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
const page = await (await browser.newContext({ viewport: { width: 1600, height: 900 } })).newPage();
const errs = [];
page.on("pageerror", (e) => errs.push(e.message));
page.on("console", (m) => { if (m.type() === "error") errs.push(m.text()); });
await page.goto(BASE, { waitUntil: "load", timeout: 180000 });
await page.waitForFunction(() => !!window.__EPIPHANY__, null, { timeout: 180000 });
await page.evaluate(() => localStorage.removeItem("epiphany_save_v1"));
await page.evaluate(() => window.__EPIPHANY__.startNew());
await page.waitForFunction(() => window.__EPIPHANY__.getWorldProbe().scene.glbGarageLoaded, null, { timeout: 90000 }).catch(() => {});
for (let i = 1; i <= 20; i++) await page.evaluate((i) => window.__EPIPHANY__.assemblePart(i, 12.0), i);
await page.evaluate(() => window.__EPIPHANY__.setCameraMode("dyno"));
await page.evaluate(() => { if (document.exitPointerLock) document.exitPointerLock(); });
const read = () => page.evaluate(() => {
  const d = window.__EPIPHANY__.getState().dyno, n = window.__EPIPHANY__.getDynoPhysics();
  return { running: d.running, done: d.completed, t: d.tempC, psi: Number(((2.3562 - n.needleAngle) / 0.15708).toFixed(1)) };
});
await page.evaluate(() => document.getElementById("btnRunDyno").click());
const t0 = Date.now(); let passedAt = null; const log = [];
const shots = { 0: "decay_0s", 20: "decay_20s", 60: "decay_60s" };
while (Date.now() - t0 < 200000) {
  await page.screenshot({ path: path.join(os.tmpdir(), "epiphany_needle_frame.png") }); // forces a frame
  const r = await read();
  if (r.done && passedAt === null) passedAt = Date.now();
  const since = passedAt === null ? null : Math.round((Date.now() - passedAt) / 1000);
  log.push((since === null ? "run" : "+" + since + "s") + " " + JSON.stringify(r));
  for (const k of Object.keys(shots)) if (since !== null && since >= Number(k)) { await page.screenshot({ path: OUT + "/needle_" + shots[k] + ".png" }); delete shots[k]; }
  if (since !== null && since > 62) break;
  await page.waitForTimeout(700);
}
console.log(log.filter((_, i) => i % 3 === 0).join("\n"));
await page.evaluate(() => window.location.reload());
await page.waitForFunction(() => !!window.__EPIPHANY__, null, { timeout: 180000 });
console.log("errors", JSON.stringify(errs));
await browser.close();
