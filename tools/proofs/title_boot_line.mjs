// Proof: the title backdrop and its boot line match where the player will start. Three cases, prologue on:
// no save (the plant lot, "Ready"), a save inside the prologue (the plant lot), a save past the prologue in the
// garage (the garage, "Garage ready"). Writes one title frame per case.
// Usage: node tools/proofs/title_boot_line.mjs <distDir> <outDir>
import { createRequire } from "node:module"; import http from "node:http"; import fs from "node:fs"; import path from "node:path";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH || "/home/tim/projects/nearest-neighbors-models/node_modules/playwright");
const root = path.resolve(process.argv[2]); const out = process.argv[3]; fs.mkdirSync(out, { recursive: true });
const server = http.createServer((req, res) => { let rel = decodeURIComponent(req.url.split("?")[0]); if (rel === "/") rel = "/index.html"; const f = path.join(root, rel); if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); } res.writeHead(200, { "Content-Type": f.endsWith(".html") ? "text/html" : f.endsWith(".js") ? "application/javascript" : "application/octet-stream" }); fs.createReadStream(f).pipe(res); });
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const url = "http://127.0.0.1:" + server.address().port + "/index.html";
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || "/run/current-system/sw/bin/chromium", headless: true, args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox"] });
async function title(page, name) {
  const frames = async (sec) => { const end = Date.now() + sec * 1000; while (Date.now() < end) await page.screenshot({ clip: { x: 0, y: 0, width: 8, height: 8 } }).catch(() => {}); };
  for (let end = Date.now() + 240000; Date.now() < end && !(await page.evaluate(() => document.body.classList.contains("garageReady"))); ) await frames(1);
  await frames(3);
  await page.screenshot({ path: path.join(out, name + ".png"), timeout: 120000 }).catch(() => {});
  console.log(name, JSON.stringify(await page.evaluate(() => { const c = window.__EPIPHANY__.getView().camera.position; return { boot: document.getElementById("titleBootLine").textContent, backdrop: c.x > 500 ? "plant lot" : "garage", resume: !document.getElementById("resumeRunBanner").classList.contains("hidden"), place: document.getElementById("resumeSavedAt").textContent }; })));
}
async function run(name, prep) {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 } });
  const page = await ctx.newPage();
  await page.goto(url, { timeout: 180000 });
  await prep(page);
  await page.evaluate(() => localStorage.setItem("epiphany_dev_prologue", "1"));
  await page.reload({ timeout: 180000 });
  await title(page, name);
  await ctx.close();
}
const startAndSave = (prologueOn) => async (page) => {
  await page.evaluate((on) => { localStorage.clear(); localStorage.setItem("epiphany_dev_prologue", on ? "1" : "0"); }, prologueOn);
  await page.reload({ timeout: 180000 });
  await page.waitForSelector("#btnStart", { state: "visible", timeout: 180000 });
  await page.click("#btnStart");
  await page.waitForFunction(() => window.__EPIPHANY__ && window.__EPIPHANY__.getState().phase !== "title", null, { timeout: 60000 });
  await page.waitForTimeout(3000);
};
await run("title_no_save", async (page) => { await page.evaluate(() => localStorage.clear()); });
await run("title_save_in_prologue", startAndSave(true));
await run("title_save_in_garage", startAndSave(false));
await browser.close(); server.close();
