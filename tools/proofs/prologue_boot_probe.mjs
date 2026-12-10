// Prologue loading check. Usage: PLAYWRIGHT_PATH=... node tools/proofs/prologue_boot_probe.mjs URL on|off [plant|plantmorning|newgame]
// plantmorning mounts the lot as for the drive home (timeOfDay morning). Optional 4th argument: a screenshot path for the end state. Logs the asset requests at boot with the prologue switch on or off, then either mounts the lot (plant) or
// starts a new game (newgame) and reports the loading gates and any errors.
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_PATH || "playwright");
const [url, sw, action] = process.argv.slice(2);
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
const page = await (await browser.newContext({ viewport: { width: 1280, height: 720 } })).newPage();
const reqs = [], errs = [];
page.on("request", (r) => { const u = r.url(); if (/\/assets\/.*\.(glb|json|hdr)$/.test(u)) reqs.push(Math.round(performance.now()) + " " + u.replace(/.*\/assets\//, "")); });
page.on("response", (r) => { if (r.status() >= 400) errs.push(r.status() + " " + r.url()); });
page.on("console", (m) => { if (m.type() === "error" || /watchdog/.test(m.text())) errs.push(m.text().slice(0, 200)); });
await page.addInitScript((on) => { localStorage.clear(); if (on) localStorage.setItem("epiphany_dev_prologue", "1"); }, sw === "on");
await page.goto(url, { timeout: 120000 });
// Headless Chromium stops sending animation frames to an idle page, so waits force frames with screenshots.
const until = async (fn, ms) => { const end = Date.now() + ms; while (Date.now() < end) { await page.screenshot({ timeout: 90000 }); if (await page.evaluate(fn)) return true; } return false; };
const state = () => page.evaluate(() => ({ garage: window.__EPIPHANY__.getGarageGate().stage, prologue: window.__EPIPHANY__.getPrologueLoading() }));
await until(() => false, 12000);
const out = { switch: sw, boot: await state(), bootRequests: reqs.slice() };
if (action === "plant" || action === "plantmorning") {
  out.enterMs = await page.evaluate(() => Math.round(performance.now()));
  await page.evaluate((m) => window.__EPIPHANY__.plant.enter("plant_lot", m ? { timeOfDay: "morning" } : undefined), action === "plantmorning");
  await until(() => { const p = window.__EPIPHANY__.getPrologueLoading(); return p && p.plantGate && p.plantGate.ready; }, 120000);
  out.after = await state();
} else if (action === "newgame") {
  out.enterMs = await page.evaluate(() => Math.round(performance.now()));
  await page.click("#btnStart");
  await until(() => window.__EPIPHANY__.getGarageGate().ready, 120000);
  out.after = await state();
}
if (process.argv[5]) await page.screenshot({ path: process.argv[5] });
out.laterRequests = reqs.slice(out.bootRequests.length);
out.errors = errs;
console.log(JSON.stringify(out, null, 1));
await browser.close();
