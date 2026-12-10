// The prologue's hand-off to the garage: starts a new game with the prologue switch on, jumps to the drive, lets it
// play out, and logs what covers the screen (loading screen state, garage gate stage, prologue phase) until the
// garage gate opens. Usage: PLAYWRIGHT_PATH=... node tools/proofs/handoff_probe.mjs URL outPrefix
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
const until = async (fn, ms) => { const end = Date.now() + ms; while (Date.now() < end) { await page.screenshot({ timeout: 120000 }); if (await page.evaluate(fn)) return true; } return false; };
await until(() => !!document.querySelector("#btnStart") && window.__EPIPHANY__ && window.__EPIPHANY__.getPrologueLoading, 60000);
await page.click("#btnStart");
await until(() => !!(window.__EPIPHANY__.prologue && window.__EPIPHANY__.prologue.jumpTo), 240000);
console.log("jump", await page.evaluate(() => window.__EPIPHANY__.prologue.jumpTo("drive")));
const snap = () => page.evaluate(() => {
  const el = document.getElementById("epiLoadScreen"), p = window.__EPIPHANY__.getPrologueLoading(), g = window.__EPIPHANY__.getGarageGate();
  const v = window.__EPIPHANY__.prologue ? window.__EPIPHANY__.prologue.view() : null;
  return { t: Math.round(performance.now()), screen: el.classList.contains("hidden") ? "hidden" : (el.className || "shown"), garage: g.stage + (g.session ? "+session" : "") + (g.ready ? "+ready" : ""), phase: v ? v.phase : null, plant: p && p.plantGate ? p.plantGate.stage : null };
});
const log = [];
let last = "", n = 0, handed = false;
const end = Date.now() + 600000;
while (Date.now() < end) {
  const s = await snap();
  const key = [s.screen, s.garage, s.phase, s.plant].join(" | ");
  if (key !== last) { log.push(s.t + "  " + key); console.log(s.t + "  " + key); last = key; if (s.phase === null || /session/.test(s.garage)) { handed = true; await page.screenshot({ path: `${out}_${n++}.png` }); } }
  else await page.screenshot({ timeout: 120000 });
  if (handed && /ready/.test(s.garage)) { await page.waitForTimeout(800); await page.screenshot({ path: `${out}_${n++}_final.png` }); break; }
}

console.log("errors", JSON.stringify(errs));
await browser.close();
