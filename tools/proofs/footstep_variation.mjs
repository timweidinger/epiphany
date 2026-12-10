// PR16 proof: footsteps vary. Records, for 8 footsteps played through EPIPHANY_AUDIO_SPATIAL.playFootstep,
// the start offset of each noise layer and every value the step schedules (gain, pitch, filter).
// Pass: every noise layer starts at a different point of the 2 s buffer, no two steps schedule the same
// values, and Chromium throws nothing.
// Usage:
//   bash build.sh && (cd dist && python3 -m http.server 18977 &)
//   node tools/proofs/footstep_variation.mjs http://localhost:18977
// Needs headless Chromium at /run/current-system/sw/bin/chromium and Playwright from
// /home/tim/projects/nearest-neighbors-models.
import { createRequire } from "module";
const require = createRequire("/home/tim/projects/nearest-neighbors-models/");
const { chromium } = require("playwright");
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage", "--autoplay-policy=no-user-gesture-required"] });
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
const errors = []; page.on("pageerror", e => errors.push(e.message)); page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
await page.addInitScript(() => {
  window.__steps = []; let cur = null;
  const st = AudioBufferSourceNode.prototype.start;
  AudioBufferSourceNode.prototype.start = function (when, offset) { if (cur) cur.offsets.push(+(offset || 0).toFixed(4)); return st.apply(this, arguments); };
  const sv = AudioParam.prototype.setValueAtTime;
  AudioParam.prototype.setValueAtTime = function (v, t) { if (cur) cur.values.push(+v.toFixed(4)); return sv.apply(this, arguments); };
  window.__step = function (cfg) { cur = { offsets: [], values: [] }; let r; try { r = window.EPIPHANY_AUDIO_SPATIAL.playFootstep(cfg); } finally { window.__steps.push(cur); cur = null; } return r; };
});
await page.goto(process.argv[2] + "/index.html", { waitUntil: "load", timeout: 120000 });
await page.waitForSelector("#btnStart", { state: "visible", timeout: 120000 });
await page.evaluate(() => document.getElementById("btnStart").click());
const played = await page.evaluate(() => { const out = []; for (let i = 0; i < 8; i++) out.push(window.__step({ speed: 1.4, left: i % 2 === 0 })); return out; });
const steps = await page.evaluate(() => window.__steps);
const offsets = steps.flatMap(s => s.offsets);
const keys = steps.map(s => JSON.stringify(s.values));
const R = {
  played: played.map(p => p && p.played),
  noiseLayersPerStep: steps.map(s => s.offsets.length),
  offsets,
  distinctOffsets: new Set(offsets).size,
  distinctSteps: new Set(keys).size,
  sampleStep: steps[0]
};
R.ok = R.played.every(Boolean) && offsets.length === 16 && R.distinctOffsets === 16 && R.distinctSteps === 8 && offsets.every(o => o >= 0 && o <= 2.2) && errors.length === 0;
console.log(JSON.stringify({ R, errors: errors.slice(0, 5) }, null, 1));
await browser.close();
