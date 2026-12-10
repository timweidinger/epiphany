// Loading screen proof for the prologue switch. Usage: PLAYWRIGHT_PATH=... node tools/proofs/prologue_screens.mjs URL on|off OUTDIR
// Saves the title (with its boot line), the lot's loading screen mid-way (switch on), and the lot once it lifts.
import { createRequire } from "node:module";
import fs from "node:fs";
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_PATH || "playwright");
const [url, sw, out] = process.argv.slice(2);
fs.mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
const page = await (await browser.newContext({ viewport: { width: 1280, height: 720 } })).newPage();
await page.addInitScript((on) => { localStorage.clear(); if (on) localStorage.setItem("epiphany_dev_prologue", "1"); }, sw === "on");
await page.goto(url, { timeout: 120000 });
// Headless Chromium stops sending animation frames to an idle page, so waits force frames with screenshots.
const until = async (fn, ms) => { const end = Date.now() + ms; while (Date.now() < end) { await page.screenshot({ timeout: 90000 }); if (await page.evaluate(fn)) return true; } return false; };
await until(() => /ready/i.test(document.getElementById("titleBootLine").textContent), 90000);
await page.screenshot({ path: out + "/title_" + sw + ".png", timeout: 90000 });
const line = await page.evaluate(() => document.getElementById("titleBootLine").textContent);
let mid = null;
if (sw === "on") {
  await page.evaluate(() => { window.__EPIPHANY__.plant.enter("plant_lot"); });
  await until(() => { const p = window.__EPIPHANY__.getPrologueLoading(); return p && p.plantGate && p.plantGate.stage !== "assets"; }, 90000);
  await page.screenshot({ path: out + "/lot_loading.png", timeout: 90000 });
  mid = await page.evaluate(() => ({ heading: document.querySelector("#epiLoadScreen .elsTitle").textContent, status: document.getElementById("epiLoadStatus").textContent, pct: document.getElementById("epiLoadPct").textContent }));
  await until(() => window.__EPIPHANY__.getPrologueLoading().plantGate.ready, 120000);
  await until(() => document.getElementById("epiLoadScreen").classList.contains("hidden"), 10000);
  await page.screenshot({ path: out + "/lot_open.png", timeout: 90000 });
}
console.log(JSON.stringify({ sw, titleLine: line, lotScreen: mid }));
await browser.close();
