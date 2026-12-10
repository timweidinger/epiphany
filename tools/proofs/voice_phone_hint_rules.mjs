// Proof of phone-over-narrator and hints: a call over a long narrator line fades it at a word gap and starts
// within about 2 s; with 3 s or less left the call waits; a hint waits behind a line or a thought and fires
// onPlay once; a hint waiting over 8 s is dropped; a story line arriving while a hint waits goes first.
// Usage:
//   bash build.sh && (cd dist && python3 -m http.server 18977 &)
//   node tools/proofs/voice_phone_hint_rules.mjs http://localhost:18977
// Needs headless Chromium at /run/current-system/sw/bin/chromium and Playwright from
// /home/tim/projects/nearest-neighbors-models. Prints JSON; compare it with the expectations above.
import { createRequire } from "module";
const require = createRequire("/home/tim/projects/nearest-neighbors-models/");
const { chromium } = require("playwright");
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle","--use-angle=vulkan","--enable-features=Vulkan","--ignore-gpu-blocklist","--no-sandbox","--disable-dev-shm-usage","--autoplay-policy=no-user-gesture-required"] });
const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
const errors = []; page.on("pageerror", e => errors.push(e.message)); page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
await page.goto(process.argv[2] + "/index.html", { waitUntil: "load" });
await page.waitForSelector("#btnStart", { state: "visible", timeout: 120000 });
await page.click("#btnStart"); await page.waitForTimeout(2000);
const E = (f, a) => page.evaluate(f, a); const sleep = async ms => { const t = Date.now(); while (Date.now() - t < ms) { await page.screenshot({ type: "jpeg", quality: 10 }); } };
const st = () => E(() => { const s = window.__EPIPHANY__.getAudioStats(); return { kind: s.voiceKind, pL: s.pendingLine, pH: s.pendingHint, pP: s.pendingPhone, last: s.voiceLog.slice(-2).join(",") }; });
const waitLast = async (k, ms) => { const t = Date.now(); while (Date.now() - t < ms) { if (await page.evaluate(k => window.__EPIPHANY__.getAudioStats().voiceLog.slice(-1)[0] === k, k)) return ((Date.now() - t) / 1000).toFixed(1); await page.screenshot({ type: "jpeg", quality: 10 }); } return "timeout"; };
const A = () => "x";
const R = {};
await sleep(17000); await E(() => window.__EPIPHANY__.audio.stopVoice()); await sleep(1500);
// 1 long narrator, phone at 2 s: narrator fades at a word gap, call follows within ~2 s
await E(() => window.__EPIPHANY__.audio.playVoice("v_after_call", "Narrator", "a")); await sleep(2500);
await E(() => window.__EPIPHANY__.audio.playVoice("v_sub_c", "Narrator", "queued"));
await E(() => window.__EPIPHANY__.audio.playVoice("v_vance_1", "Arthur Vance", "v"));
R.fadeStart = await st();
R.fadePhoneStartedAfterS = await waitLast("v_vance_1", 6000);
R.fadeAfter = await st();
await sleep(5000); await E(() => window.__EPIPHANY__.audio.stopVoice()); await sleep(1000);
// 2 narrator near its end: the call waits for it
await E(() => window.__EPIPHANY__.audio.playVoice("n_wait", "Narrator", "n")); await sleep(3200);
await E(() => window.__EPIPHANY__.audio.playVoice("v_vance_0", "Arthur Vance", "v0"));
R.waitStart = await st();
R.waitPhoneStartedAfterS = await waitLast("v_vance_0", 6000);
await sleep(5500);
// 3 hint behind a narrator line, plays after; onPlay fires once
await E(() => { window.__hintPlays = 0; window.__EPIPHANY__.audio.playVoice("n_found", "Narrator", "f"); window.__EPIPHANY__.audio.playHint("h_phone", "Phone's ringing. Better get it.", { onPlay: () => window.__hintPlays++ }); });
R.hintWaiting = await st();
R.hintStartedAfterS = await waitLast("h_phone", 12000);
R.hintPlays = await E(() => window.__hintPlays);
await sleep(2500);
// 4 hint behind a thought
await E(() => { window.__EPIPHANY__.audio.playThought("p_six_weeks", "Six weeks?"); window.__EPIPHANY__.audio.playHint("h_sleep", "Get some sleep."); });
await sleep(300); R.hintBehindThought = await st();
R.hintAfterThoughtS = await waitLast("h_sleep", 8000);
await sleep(2000);
// 5 stale hint: behind a 17 s line it is dropped after 8 s
await E(() => { window.__EPIPHANY__.audio.playVoice("v_after_call", "Narrator", "a"); window.__EPIPHANY__.audio.playHint("h_test", "Put it on the dyno."); });
await sleep(9500); R.staleHint = await st();
await E(() => window.__EPIPHANY__.audio.stopVoice()); await sleep(1500);
// 6 story line arriving while a hint waits goes first
await E(() => { const a = window.__EPIPHANY__.audio; a.playVoice("n_proto2", "Narrator", "p2"); a.playHint("h_pack", "Pack it up for Meridian."); a.playVoice("n_sent", "Narrator", "s"); });
R.storyFirst = await waitLast("n_sent", 8000); R.thenHint = await waitLast("h_pack", 10000);
console.log(JSON.stringify({ R, errors }, null, 1)); await browser.close();
