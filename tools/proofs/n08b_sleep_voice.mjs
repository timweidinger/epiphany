// N08b proof: a line still loading or already playing at sleep must not carry into Day 2.
// Builds the Eureka state, packs (v_ship starts), sleeps after <gapMs>, then logs the voice state and
// subtitle at wake. Pass: v_morning_ring plays at once and the packing subtitle is gone.
//
// Usage:
//   bash build.sh && (cd dist && python3 -m http.server 18977 &)
//   node tools/proofs/n08b_sleep_voice.mjs http://localhost:18977 0   out.png   # clip still loading
//   node tools/proofs/n08b_sleep_voice.mjs http://localhost:18977 300 out.png   # clip playing
// Needs headless Chromium at /run/current-system/sw/bin/chromium and Playwright from
// /home/tim/projects/nearest-neighbors-models. Frames are forced with screenshots, since idle
// headless pages stop requestAnimationFrame.
import { createRequire } from "module";
const require = createRequire("/home/tim/projects/nearest-neighbors-models/");
const { chromium } = require("playwright");
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle","--use-angle=vulkan","--enable-features=Vulkan","--ignore-gpu-blocklist","--no-sandbox","--disable-dev-shm-usage","--autoplay-policy=no-user-gesture-required"] });
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
const errors = []; page.on("pageerror", e => errors.push(e.message)); page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
await page.goto(process.argv[2] + "/index.html", { waitUntil: "load" });
await page.waitForSelector("#btnStart", { state: "visible", timeout: 120000 });
await page.click("#btnStart");
const gap = Number(process.argv[3] || 300);
const E = (f, a) => page.evaluate(f, a);
const sleep = async ms => { const t = Date.now(); while (Date.now() - t < ms) await page.screenshot({ type: "jpeg", quality: 10 }); };
const st = () => E(() => { const s = window.__EPIPHANY__.getAudioStats(); const g = window.__EPIPHANY__.getState(); return { phase: g.phase, day: g.day, kind: s.voiceKind, pL: s.pendingLine, last: s.voiceLog.slice(-3).join(","), subHidden: document.getElementById("subtitleBar").classList.contains("hidden"), sub: document.getElementById("subText").textContent.slice(0, 40) }; });
const R = {};
await sleep(17500);
for (let i = 0; i < 40 && (await E(() => window.__EPIPHANY__.getState().phase)) !== "dyno_ready"; i++) { await E(() => { window.__EPIPHANY__.installNextPart(); window.__EPIPHANY__.commitTorque(12.0); }); await sleep(300); }
await E(() => window.__EPIPHANY__.audio.stopVoice());
await E(() => window.__EPIPHANY__.completeDyno());
// wait until the Eureka line has ended
for (let i = 0; i < 60 && (await E(() => window.__EPIPHANY__.getAudioStats().voiceKind)); i++) await sleep(500);
await sleep(1000);
R.beforePack = await st();
await E(() => document.getElementById("btnPackShip").click());
if (gap > 0) await sleep(gap);
R.atSleep = await st();
await E(() => window.__EPIPHANY__.sleepInstant());
R.rightAfterSleep = await st();
await sleep(1500); R.after1500 = await st();
await sleep(10000); R.after11500 = await st();
R.log = await E(() => window.__EPIPHANY__.getAudioStats().voiceLog.slice(-5));
await page.screenshot({ path: process.argv[4] || "/tmp/n08b.png" });
console.log(JSON.stringify({ gap, R, errors: errors.slice(0, 5) }, null, 1)); await browser.close();
