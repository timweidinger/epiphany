// Proof: Start Fresh with real mouse clicks, many times. Each loop reloads the page with a saved run present, clicks
// Start Fresh (a labeled confirm: the first click turns it into "Erase Saved Run? Click Again"), clicks again, and
// checks that the title goes away and a new game starts. Click timing varies per loop: as soon as the button is
// clickable, after the backdrop is ready, a fast double click, and a second click 6 s later. Also checks that Clock In
// starts a game with no save. Prints every failure with what the page showed.
// Usage: node tools/proofs/title_start_fresh_clicks.mjs <distDir> [loops] [prologue 1|0]
import { createRequire } from "node:module"; import http from "node:http"; import fs from "node:fs"; import path from "node:path";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH || "/home/tim/projects/nearest-neighbors-models/node_modules/playwright");
const root = path.resolve(process.argv[2]); const loops = Number(process.argv[3] || 30); const prologue = (process.argv[4] || "1") === "1";
const server = http.createServer((req, res) => { let rel = decodeURIComponent(req.url.split("?")[0]); if (rel === "/") rel = "/index.html"; const f = path.join(root, rel); if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); } res.writeHead(200, { "Content-Type": f.endsWith(".html") ? "text/html" : f.endsWith(".js") ? "application/javascript" : "application/octet-stream" }); fs.createReadStream(f).pipe(res); });
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const url = "http://127.0.0.1:" + server.address().port + "/index.html";
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || "/run/current-system/sw/bin/chromium", headless: true, args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox"] });
const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 } });
await ctx.addInitScript((on) => localStorage.setItem("epiphany_dev_prologue", on ? "1" : "0"), prologue);
const page = await ctx.newPage();
const errs = []; page.on("pageerror", (e) => errs.push(String(e)));
const frames = async (sec) => { const end = Date.now() + sec * 1000; while (Date.now() < end) await page.screenshot({ clip: { x: 0, y: 0, width: 8, height: 8 } }).catch(() => {}); };
const left = async () => page.evaluate(() => { const t = document.getElementById("titleScreen"); return (t.classList.contains("hidden") || t.classList.contains("fadeOut")) && window.__EPIPHANY__.getState().phase !== "title"; });
const waitLeft = async (sec) => { const end = Date.now() + sec * 1000; while (Date.now() < end) { if (await left()) return true; await frames(0.25); } return false; };
const view = async () => page.evaluate(() => ({ phase: window.__EPIPHANY__ ? window.__EPIPHANY__.getState().phase : "?", fresh: document.getElementById("btnStartFresh").textContent, banner: !document.getElementById("resumeRunBanner").classList.contains("hidden"), load: !document.getElementById("epiLoadScreen").classList.contains("hidden"), boot: document.getElementById("titleBootLine").textContent }));
let fails = 0, oneClick = 0;
// No save: Clock In starts a game, then the new game's save makes every later loop a "save present" loop.
await page.goto(url, { timeout: 180000 }); await page.evaluate(() => localStorage.removeItem("epiphany_save_v1")); await page.reload({ timeout: 180000 });
await page.waitForSelector("#btnStart", { state: "visible", timeout: 180000 });
await page.click("#btnStart");
console.log("no save: Clock In left the title:", await waitLeft(30));
await frames(3);
const timings = ["asap", "ready", "fast", "slow"];
for (let i = 0; i < loops; i++) {
  const how = timings[i % timings.length];
  await page.reload({ timeout: 180000 });
  await page.waitForSelector("#btnStartFresh", { state: "visible", timeout: 180000 });
  if (how !== "asap") for (let end = Date.now() + 120000; Date.now() < end && !(await page.evaluate(() => document.body.classList.contains("garageReady"))); ) await frames(0.5);
  await page.click("#btnStartFresh");
  const t1 = Date.now();
  const after1 = await view();
  if (await waitLeft(1.5)) { oneClick++; console.log(i, how, "left after ONE click", JSON.stringify(after1)); continue; }
  await frames(how === "fast" ? 0 : how === "slow" ? 6 : 0.4);
  const gap = ((Date.now() - t1) / 1000).toFixed(1);
  await page.click("#btnStartFresh");
  const ok = await waitLeft(30);
  if (!ok) { fails++; console.log(i, how, "gap " + gap + " s", "FAIL: still on the title", JSON.stringify(await view())); await page.screenshot({ path: "/tmp/start_fresh_fail_" + i + ".png" }).catch(() => {}); }
  else console.log(i, how, "gap " + gap + " s", "ok", "first click label:", JSON.stringify(after1.fresh));
  await frames(2);
}
console.log("loops:", loops, "prologue:", prologue, "failures:", fails, "left after one click:", oneClick, "page errors:", errs);
await browser.close(); server.close();
process.exit(fails ? 1 : 0);
