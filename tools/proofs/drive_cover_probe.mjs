// The drive home's cover: entering the morning lot cold shows the "Heading home" loading screen; entering it again
// with its files downloaded shows only a plain dark cover until the gate opens. Usage:
// PLAYWRIGHT_PATH=... node tools/proofs/drive_cover_probe.mjs URL outPrefix
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_PATH || "playwright");
const [url, out] = process.argv.slice(2);
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
const page = await (await browser.newContext({ viewport: { width: 1280, height: 720 } })).newPage();
const errs = [];
page.on("console", (m) => { if (m.type() === "error") errs.push(m.text().slice(0, 200)); });
await page.addInitScript(() => { localStorage.clear(); localStorage.setItem("epiphany_dev_prologue", "1"); });
await page.goto(url, { timeout: 120000 });
// Headless Chromium stops sending animation frames to an idle page, so waits force frames with screenshots.
const until = async (fn, ms) => { const end = Date.now() + ms; while (Date.now() < end) { await page.screenshot({ timeout: 90000 }); if (await page.evaluate(fn)) return true; } return false; };
await until(() => false, 12000);
const cover = () => page.evaluate(() => { const el = document.getElementById("epiLoadScreen"); return { cls: el.className, title: el.querySelector(".elsTitle").textContent, cardVisible: getComputedStyle(el.querySelector(".elsCard")).visibility }; });
const res = {};
for (const pass of ["cold", "warm"]) {
  await page.evaluate(() => { window.__EPIPHANY__.plant.enter("plant_lot", { timeOfDay: "morning" }); });
  res[pass] = await cover();
  await page.screenshot({ path: `${out}_${pass}.png` });
  res[pass].ready = await until(() => { const p = window.__EPIPHANY__.getPrologueLoading(); return p && p.plantGate && p.plantGate.ready; }, 120000);
  if (pass === "cold") await page.evaluate(() => window.__EPIPHANY__.plant.exit());
}
res.errors = errs;
console.log(JSON.stringify(res, null, 1));
await browser.close();
