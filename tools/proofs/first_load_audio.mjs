// How much audio a fresh start downloads. Voices load on demand (AudioMgr loadBuffer fetches a clip the
// first time it plays; there is no preload list or service worker), so this counts the audio fetched from
// page load through Start and the first SECONDS of play with the prologue on, plus every other byte.
// Usage:
//   bash build.sh && (cd dist && python3 -m http.server 18977 &)
//   node tools/proofs/first_load_audio.mjs http://localhost:18977 [SECONDS=60]
// Needs headless Chromium at /run/current-system/sw/bin/chromium and Playwright from
// /home/tim/projects/nearest-neighbors-models. Frames are forced with screenshots, since idle headless
// pages stop requestAnimationFrame.
import { createRequire } from "module";
const require = createRequire("/home/tim/projects/nearest-neighbors-models/");
const { chromium } = require("playwright");
const secs = Number(process.argv[3] || 60);
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage", "--autoplay-policy=no-user-gesture-required"] });
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
const got = [];
page.on("response", async r => {
  try { const b = await r.body(); got.push({ url: r.url(), bytes: b.length, t: Date.now() }); } catch (e) { /* redirects and aborted loads have no body */ }
});
await page.addInitScript(() => { localStorage.clear(); localStorage.setItem("epiphany_dev_prologue", "1"); });
await page.goto(process.argv[2] + "/index.html", { waitUntil: "load", timeout: 120000 });
await page.waitForSelector("#btnStart", { state: "visible", timeout: 120000 });
const atStart = got.length;
await page.evaluate(() => document.getElementById("btnStart").click());
const t0 = Date.now();
while (Date.now() - t0 < secs * 1000) await page.screenshot({ type: "jpeg", quality: 10, timeout: 120000 });
const sum = l => l.reduce((a, r) => a + r.bytes, 0);
const audio = got.filter(r => /\/audio\/[^/]+\.mp3$/.test(r.url));
const R = {
  beforeStartBytes: sum(got.slice(0, atStart)), beforeStartAudioBytes: sum(audio.filter(r => got.indexOf(r) < atStart)),
  totalBytes: sum(got), audioBytes: sum(audio), audioClips: audio.length,
  clips: audio.map(r => r.url.split("/").pop() + " " + r.bytes)
};
console.log(JSON.stringify(R, null, 1));
await browser.close();
