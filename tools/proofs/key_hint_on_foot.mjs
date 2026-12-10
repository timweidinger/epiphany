// Proof: David's key hint (hint_keys) waits until the player is on foot. In the prologue the player starts seated in
// the car in the plant lot, so the hint must not play while seated; in the plain garage start it plays on foot.
// In the prologue the script presses W after 20 s to stand up; the hint should follow once the player is on foot.
// Prints each voiced line with whether the player was seated (FP focused) when it started, and when the on-screen
// key line (shown 1 s after the player is on foot, for 8 s) appears and goes.
// Usage: node tools/proofs/key_hint_on_foot.mjs <distDir> [seconds] [shotDir]   (shotDir: a screenshot when the key line shows)
import { createRequire } from "node:module"; import http from "node:http"; import fs from "node:fs"; import path from "node:path";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH || "/home/tim/projects/nearest-neighbors-models/node_modules/playwright");
const root = path.resolve(process.argv[2]); const secs = Number(process.argv[3] || 40); const shots = process.argv[4] || "";
const server = http.createServer((req, res) => { let rel = decodeURIComponent(req.url.split("?")[0]); if (rel === "/") rel = "/index.html"; const f = path.join(root, rel); if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); } res.writeHead(200, { "Content-Type": f.endsWith(".html") ? "text/html" : f.endsWith(".js") ? "application/javascript" : "application/octet-stream" }); fs.createReadStream(f).pipe(res); });
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || "/run/current-system/sw/bin/chromium", headless: true, args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox"] });
for (const mode of ["prologue", "garage"]) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  const errs = []; page.on("pageerror", (e) => errs.push(String(e)));
  if (mode === "prologue") await page.addInitScript(() => localStorage.setItem("epiphany_dev_prologue", "1"));
  await page.goto("http://127.0.0.1:" + server.address().port + "/index.html" + (mode === "prologue" ? "?discovery=1" : ""), { timeout: 180000 });
  const frames = async (sec) => { const end = Date.now() + sec * 1000; while (Date.now() < end) await page.screenshot({ clip: { x: 0, y: 0, width: 8, height: 8 } }).catch(() => {}); };
  for (let end = Date.now() + 240000; Date.now() < end && !(await page.evaluate(() => document.body.classList.contains("garageReady"))); ) await frames(1);
  await page.click("#btnStart");
  const seen = new Set(); const t0 = Date.now(); let stood = false, keyLineOn = false;
  while (Date.now() - t0 < secs * 1000) {
    await frames(0.4);
    // In the prologue, stand up out of the car seat after 20 s (a movement key steps out).
    if (mode === "prologue" && !stood && Date.now() - t0 > 20000) { stood = true; await page.keyboard.down("w"); await frames(0.5); await page.keyboard.up("w"); console.log(mode, "pressed W to stand; seated now:", await page.evaluate(() => window.__EPIPHANY__.fp.isFocused())); }
    const r = await page.evaluate(() => ({ log: window.__EPIPHANY__.getAudioStats().voiceLog, seated: window.__EPIPHANY__.fp.isFocused(), loading: document.body.classList.contains("epi-loading"), phase: window.__EPIPHANY__.getState().phase }));
    const line = await page.evaluate(() => { const el = document.getElementById("noticeLine"); return el.classList.contains("hidden") ? "" : el.textContent; });
    const on = /W A S D/.test(line);
    if (on && !keyLineOn && shots) { fs.mkdirSync(shots, { recursive: true }); await frames(0.5); await page.screenshot({ path: path.join(shots, "key_line_" + mode + ".png") }).catch(() => {}); }
    if (on !== keyLineOn) { keyLineOn = on; console.log(mode, ((Date.now() - t0) / 1000).toFixed(1) + "s", "on-screen key line", on ? "shown" : "gone", "seated:", r.seated); }
    r.log.forEach((k, i) => { const id = i + ":" + k; if (!seen.has(id)) { seen.add(id); console.log(mode, ((Date.now() - t0) / 1000).toFixed(1) + "s", k, "seated:", r.seated, "loading:", r.loading, "phase:", r.phase); } });
  }
  console.log(mode, "voiced hints:", JSON.stringify(await page.evaluate(() => window.__EPIPHANY__.getState().voicedHints)), "errors:", errs);
  await page.close();
}
await browser.close(); server.close();
