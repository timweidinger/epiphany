// Main-thread stalls at a prologue cut: mounts FROM, then profiles the cut into TO (CPU profile plus long tasks)
// until TO's gate is ready, and prints the long tasks and the functions with the most self time.
// Usage: PLAYWRIGHT_PATH=... FROM=plant_lot TO=plant_entrance node tools/proofs/cut_profile.mjs URL [profile.json]
// TO=garage exits the plant and enters the garage as the drive's hand-off does.
import { createRequire } from "node:module";
import fs from "node:fs";
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_PATH || "playwright");
const [url, profOut] = process.argv.slice(2);
const FROM = process.env.FROM || "plant_lot", TO = process.env.TO || "plant_entrance";
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
const page = await (await browser.newContext({ viewport: { width: 1280, height: 720 } })).newPage();
const errs = [];
page.on("console", (m) => { if (m.type() === "error") errs.push(m.text().slice(0, 200)); });
await page.addInitScript(() => {
  localStorage.clear(); localStorage.setItem("epiphany_dev_prologue", "1");
  window.__longTasks = [];
  try { new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__longTasks.push([Math.round(e.startTime), Math.round(e.duration)]); }).observe({ type: "longtask", buffered: true }); } catch (_) {}
});
await page.goto(url, { timeout: 120000 });
// Headless Chromium stops sending animation frames to an idle page, so waits force frames with screenshots.
const until = async (fn, ms) => { const end = Date.now() + ms; while (Date.now() < end) { await page.screenshot({ timeout: 120000 }); if (await page.evaluate(fn)) return true; } return false; };
const plantReady = () => { const p = window.__EPIPHANY__.getPrologueLoading(); return !!(p && p.plantGate && p.plantGate.ready); };
await until(() => false, 10000);
await page.evaluate((f) => { window.__EPIPHANY__.plant.enter(f); }, FROM);
await until(plantReady, 240000);
await until(() => false, 4000);
const cdp = await page.context().newCDPSession(page);
await cdp.send("Profiler.enable"); await cdp.send("Profiler.setSamplingInterval", { interval: 500 }); await cdp.send("Profiler.start");
const t0 = await page.evaluate(() => { window.__longTasks.length = 0; return performance.now(); });
if (TO === "garage") {
  await page.evaluate(() => { window.__EPIPHANY__.plant.exit(); window.__EPIPHANY__.setPhase && window.__EPIPHANY__.setPhase("discovery"); });
  await until(() => window.__EPIPHANY__.getGarageGate().ready, 240000);
} else {
  await page.evaluate((t) => { window.__EPIPHANY__.plant.enter(t); }, TO);
  await until(plantReady, 240000);
}
const t1 = await page.evaluate(() => performance.now());
const { profile } = await cdp.send("Profiler.stop");
if (profOut) fs.writeFileSync(profOut, JSON.stringify(profile));
const long = await page.evaluate((t0) => window.__longTasks.filter((x) => x[0] >= t0).map((x) => [x[0] - Math.round(t0), x[1]]), t0);
// Self time per function from the sampled profile.
const byId = new Map(profile.nodes.map((n) => [n.id, n]));
const self = new Map();
const dts = profile.timeDeltas;
profile.samples.forEach((id, i) => { const n = byId.get(id); const f = n.callFrame; const key = (f.functionName || "(anon)") + " " + (f.url || "").replace(/.*\//, "") + ":" + (f.lineNumber + 1); self.set(key, (self.get(key) || 0) + (dts[i + 1] || 0) / 1000); });
const top = [...self.entries()].filter(([k]) => !/^\((idle|program|garbage collector)\)/.test(k)).sort((a, b) => b[1] - a[1]).slice(0, 25).map(([k, v]) => Math.round(v) + " ms  " + k);
console.log(JSON.stringify({ from: FROM, to: TO, totalMs: Math.round(t1 - t0), longTasks: long.sort((a, b) => b[1] - a[1]).slice(0, 8), gc: Math.round(self.get("(garbage collector) :0") || 0), errors: errs }, null, 1));
console.log(top.join("\n"));
await browser.close();
