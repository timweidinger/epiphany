// Proof: every voice clip (p_, v_, n_ in audio/index.json) decodes in Chromium and its decoded
// length is within 0.15 s of the index's durationSec. Expect: bad is an empty list.
// Usage:
//   bash build.sh && (cd dist && python3 -m http.server 18977 &)
//   node tools/proofs/voice_clips_decode.mjs http://localhost:18977
// Needs headless Chromium at /run/current-system/sw/bin/chromium and Playwright from
// /home/tim/projects/nearest-neighbors-models. Prints JSON; compare it with the expectations above.
import { createRequire } from "module";
const require = createRequire("/home/tim/projects/nearest-neighbors-models/");
const { chromium } = require("playwright");
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true, args: ["--no-sandbox","--disable-dev-shm-usage"] });
const page = await browser.newPage(); const errors=[];
page.on("pageerror", e => errors.push(e.message));
await page.goto(process.argv[2] + "/audio/index.json");
const r = await page.evaluate(async () => {
  const idx = await (await fetch("/audio/index.json")).json(); const ctx = new OfflineAudioContext(1, 44100, 44100); let ok=0, bad=[];
  for (const k of Object.keys(idx).filter(k => /^(p_|v_|n_)/.test(k))) { try { const b = await (await fetch("/audio/" + k + ".mp3")).arrayBuffer(); const d = (await ctx.decodeAudioData(b)).duration; if (Math.abs(d - idx[k].durationSec) < 0.15) ok++; else bad.push([k,d,idx[k].durationSec]); } catch (e) { bad.push([k, String(e)]); } }
  return { ok, bad };
});
console.log(JSON.stringify({ ...r, errors })); await browser.close();
