// Proof: the nine v_ narrator clips decode; no voice file is fetched before Start (voiceRequestsBeforeStart 0);
// v_intro_1's subtitle shows once the garage is ready, and v_intro_2's follows when it ends; no console errors.
// Usage:
//   bash build.sh && (cd dist && python3 -m http.server 18977 &)
//   node tools/proofs/voice_intro_check.mjs http://localhost:18977 out.png
// Needs headless Chromium at /run/current-system/sw/bin/chromium and Playwright from
// /home/tim/projects/nearest-neighbors-models. Prints JSON; compare it with the expectations above.
import { createRequire } from "module";
const require = createRequire("/home/tim/projects/nearest-neighbors-models/");
const { chromium } = require("playwright");
const base = process.argv[2], shot = process.argv[3];
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle","--use-angle=vulkan","--enable-features=Vulkan","--ignore-gpu-blocklist","--no-sandbox","--disable-dev-shm-usage","--autoplay-policy=no-user-gesture-required"] });
const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
const errors = [], audioReq = [];
page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
page.on("pageerror", e => errors.push("PAGEERROR " + e.message));
const t0 = Date.now();
page.on("response", r => { const m = r.url().match(/audio\/(v_[a-z0-9_]+)\.mp3/); if (m) audioReq.push([m[1], r.status(), ((Date.now() - t0) / 1000).toFixed(1)]); });
await page.goto(base + "/index.html", { waitUntil: "load" });
await page.waitForSelector("#btnStart", { state: "visible", timeout: 90000 });
await page.waitForTimeout(3000);
const before = audioReq.length;
const ids = ["v_intro_1","v_intro_2","v_sub_b","v_sub_c","v_sub_d","v_eureka","v_ship","v_morning_ring","v_after_call"];
const decoded = await page.evaluate(async (ids) => {
  const ctx = new OfflineAudioContext(1, 44100, 44100); const out = {};
  for (const id of ids) { const b = await (await fetch("audio/" + id + ".mp3", { cache: "no-store" })).arrayBuffer(); out[id] = (await ctx.decodeAudioData(b)).duration.toFixed(2); }
  return out;
}, ids);
// Waits while forcing frames, so GameTime keeps running in an idle headless page.
const waitFor = async (fn, ms) => { const t = Date.now(); while (Date.now() - t < ms) { if (await page.evaluate(fn)) return true; await page.screenshot({ type: "jpeg", quality: 10 }); } return false; };
await page.evaluate(() => document.getElementById("btnStart").click());
await waitFor(() => window.__EPIPHANY__.getAudioStats().voiceLog.includes("v_intro_1"), 150000);
const sub1 = await page.evaluate(() => document.getElementById("subText").textContent.slice(0, 40));
await waitFor(() => window.__EPIPHANY__.getAudioStats().voiceLog.includes("v_intro_2"), 40000);
const sub2 = await page.evaluate(() => document.getElementById("subSpeaker").textContent + ": " + document.getElementById("subText").textContent.slice(0, 40));
const log = await page.evaluate(() => window.__EPIPHANY__.getAudioStats().voiceLog);
await page.screenshot({ path: shot });
console.log(JSON.stringify({ decoded, voiceRequestsBeforeStart: before, sub1, sub2, voiceLog: log, audioReq, errors }, null, 1));
await browser.close();
