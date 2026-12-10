// Proof of the narrator queue: v_intro_2 waits for v_intro_1 to end; only the newest waiting narrator line
// is kept (v_sub_d); pausing freezes the line for 4 s; a phone line clears waiting narrator lines; a narrator line
// arriving during a call waits for it, and a thought is blocked meanwhile.
// Usage:
//   bash build.sh && (cd dist && python3 -m http.server 18977 &)
//   node tools/proofs/voice_queue_rules.mjs http://localhost:18977
// Needs headless Chromium at /run/current-system/sw/bin/chromium and Playwright from
// /home/tim/projects/nearest-neighbors-models. Prints JSON; compare it with the expectations above.
import { createRequire } from "module";
const require = createRequire("/home/tim/projects/nearest-neighbors-models/");
const { chromium } = require("playwright");
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle","--use-angle=vulkan","--enable-features=Vulkan","--ignore-gpu-blocklist","--no-sandbox","--disable-dev-shm-usage","--autoplay-policy=no-user-gesture-required"] });
const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
const errors = []; page.on("pageerror", e => errors.push(e.message)); page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
const t0 = Date.now(); const starts = [];
page.on("response", r => { const m = r.url().match(/audio\/([vp]_[a-z0-9_]+)\.mp3/); if (m) starts.push([m[1], ((Date.now() - t0) / 1000).toFixed(1)]); });
await page.goto(process.argv[2] + "/index.html", { waitUntil: "load", timeout: 120000 });
await page.waitForSelector("#btnStart", { state: "visible", timeout: 120000 });
await page.evaluate(() => document.getElementById("btnStart").click());
const tClick = Date.now();
const E = (f, a) => page.evaluate(f, a); const sleep = ms => page.waitForTimeout(ms);
// Waits while forcing frames, so GameTime keeps running in an idle headless page.
const waitFor = async (fn, ms) => { const t = Date.now(); while (Date.now() - t < ms) { if (await page.evaluate(fn)) return; await page.screenshot({ type: "jpeg", quality: 10, timeout: 120000 }); } throw new Error("timeout waiting for " + fn + " " + JSON.stringify(await st()) + " " + JSON.stringify(R)); };
const st = () => E(() => { const s = window.__EPIPHANY__.getAudioStats(); return { kind: s.voiceKind, pending: s.pendingLine, last: s.voiceLog.slice(-3).join(","), sub: document.getElementById("subText").textContent.slice(0, 30) }; });
const R = {};
// intro chain: v_intro_2 queued, starts after v_intro_1 ends (14.07 s)
await sleep(3000); R.intro3s = await st();
await waitFor(() => window.__EPIPHANY__.getAudioStats().voiceLog.includes("v_intro_2"), 150000);
R.intro2StartedAfterClickS = ((Date.now() - tClick) / 1000).toFixed(1);
R.intro2 = await st();
const A = "window.__EPIPHANY__.audio";
await E(() => window.__EPIPHANY__.audio.stopVoice()); await sleep(800);
// newest-only queue (maxWaitS 30: behind a 10 s line, the default 6 s wait would drop them)
await E(() => { const a = window.__EPIPHANY__.audio; a.playVoice("v_sub_b", "Narrator", "B"); a.playVoice("v_sub_c", "Narrator", "C", { maxWaitS: 30 }); a.playVoice("v_sub_d", "Narrator", "D", { maxWaitS: 30 }); });
await sleep(600); R.queue = await st();
// pause during the line: nothing advances (4 s, under the 6 s a queued line may wait)
await E(() => window.__EPIPHANY__.audio.setPaused(true)); await sleep(4000); R.pausedAfter4s = await st();
await E(() => window.__EPIPHANY__.audio.setPaused(false));
await waitFor(() => window.__EPIPHANY__.getAudioStats().voiceLog.slice(-1)[0] === "v_sub_d", 30000);
R.afterResume = await st();
// a phone line takes over and clears the queue
await E(() => { const a = window.__EPIPHANY__.audio; a.playVoice("v_ship", "Narrator", "S"); a.playVoice("v_vance_1", "Arthur Vance", "V"); });
await sleep(600); R.phoneTakesOver = await st();
// narrator during phone waits; thought during queued narrator is blocked
await E(() => window.__EPIPHANY__.audio.playVoice("v_morning_ring", "Narrator", "M"));
R.thoughtBlocked = await E(() => window.__EPIPHANY__.audio.playThought("p_coolant", "Coolant."));
await sleep(300); R.narratorWaitsForPhone = await st();
await waitFor(() => window.__EPIPHANY__.getAudioStats().voiceLog.slice(-1)[0] === "v_morning_ring", 20000);
R.narratorAfterPhone = await st();
console.log(JSON.stringify({ R, errors }, null, 1));
await browser.close();
