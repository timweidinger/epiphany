// PR08 proof: on a fresh start with the prologue switch on, the opening line n_pro_open must not start
// while the "Opening the plant lot" loading screen is up. Polls every frame from Start and logs when the
// screen lifts and when the line starts. Pass: lineAfterLiftS is about 1 s or more (never negative).
// Usage:
//   bash build.sh && (cd dist && python3 -m http.server 18977 &)
//   node tools/proofs/prologue_opening_line.mjs http://localhost:18977
// Needs headless Chromium at /run/current-system/sw/bin/chromium and Playwright from
// /home/tim/projects/nearest-neighbors-models. Frames are forced with screenshots, since idle headless
// pages stop requestAnimationFrame.
import { createRequire } from "module";
const require = createRequire("/home/tim/projects/nearest-neighbors-models/");
const { chromium } = require("playwright");
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage", "--autoplay-policy=no-user-gesture-required"] });
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
const errors = []; page.on("pageerror", e => errors.push(e.message));
await page.addInitScript(() => { localStorage.clear(); localStorage.setItem("epiphany_dev_prologue", "1"); });
await page.goto(process.argv[2] + "/index.html", { waitUntil: "load", timeout: 120000 });
await page.waitForSelector("#btnStart", { state: "visible", timeout: 120000 });
await page.evaluate(() => document.getElementById("btnStart").click());
const t0 = Date.now(); let liftS = null, lineS = null, screenUpAtLine = null;
while (Date.now() - t0 < 240000 && lineS === null) {
  const s = await page.evaluate(() => ({ shown: !!(window.EPI_BOOT && window.EPI_BOOT.isShown()), log: window.__EPIPHANY__ ? window.__EPIPHANY__.getAudioStats().voiceLog : [] }));
  const now = (Date.now() - t0) / 1000;
  if (!s.shown && liftS === null) liftS = now;
  if (s.shown && liftS !== null) liftS = null; // a second screen came up; wait for it to lift too
  if (s.log.includes("n_pro_open")) { lineS = now; screenUpAtLine = s.shown; }
  await page.screenshot({ type: "jpeg", quality: 10, timeout: 120000 });
}
const R = { liftS, lineS, screenUpAtLine, lineAfterLiftS: liftS !== null && lineS !== null ? +(lineS - liftS).toFixed(1) : null };
R.ok = lineS !== null && screenUpAtLine === false && R.lineAfterLiftS >= 0.5;
console.log(JSON.stringify({ R, errors: errors.slice(0, 5) }, null, 1));
await browser.close();
