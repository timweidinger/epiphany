// N08 proof: the intro chain still plays; a narrator line queued behind the Eureka line is dropped when
// the player sleeps (v_ship never plays on Day 2); a queued line expires after 6 s; a queued line drops
// when the story phase changes.
// Usage:
//   bash build.sh && (cd dist && python3 -m http.server 18977 &)
//   node tools/proofs/n08_voice_queue_expiry.mjs http://localhost:18977
// Needs headless Chromium at /run/current-system/sw/bin/chromium and Playwright from
// /home/tim/projects/nearest-neighbors-models. Prints JSON; compare it with the expectations above.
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
const E = (f, a) => page.evaluate(f, a);
const sleep = async ms => { const t = Date.now(); while (Date.now() - t < ms) await page.screenshot({ type: "jpeg", quality: 10 }); };
const st = () => E(() => { const s = window.__EPIPHANY__.getAudioStats(); const g = window.__EPIPHANY__.getState(); return { phase: g.phase, day: g.day, kind: s.voiceKind, pL: s.pendingLine, last: s.voiceLog.slice(-3).join(","), sub: document.getElementById("subText").textContent.slice(0, 40) }; });
const R = {};
// intro chain still works (maxWaitS 30)
await sleep(17500); R.intro = await st();
// real fast path: build all 20 parts, run the dyno, pack, sleep
R.build = await E(() => { const X = window.__EPIPHANY__; for (let i = 0; i < 40 && X.getState().phase === "assemble" || i < 1; i++) { X.installNextPart(); X.commitTorque(12.0); } return X.getState().phase; });
for (let i = 0; i < 25 && (await E(() => window.__EPIPHANY__.getState().phase)) !== "dyno_ready"; i++) { await E(() => { window.__EPIPHANY__.installNextPart(); window.__EPIPHANY__.commitTorque(12.0); }); await sleep(300); }
R.afterBuild = await st();
await E(() => window.__EPIPHANY__.audio.stopVoice());
// fire the live eureka moment, then pack at once while v_eureka plays
await E(() => window.__EPIPHANY__.audio.playVoice("v_eureka", "Narrator", "Eighty-two degrees. The wax strokes clean, the bypass seals shut. It works. It actually works."));
await E(() => window.__EPIPHANY__.completeDyno()); await sleep(1500);
R.eurekaPlaying = await st();
await E(() => document.getElementById("btnPackShip").click()); await sleep(400);
R.packedQueued = await st();
await E(() => window.__EPIPHANY__.sleepInstant()); await sleep(1500);
R.afterSleep = await st();
await sleep(16000);
R.day2 = await st();
R.vshipEverPlayed = await E(() => window.__EPIPHANY__.getAudioStats().voiceLog.includes("v_ship"));
// 6 s expiry
await E(() => { const a = window.__EPIPHANY__.audio; a.stopVoice(); a.playVoice("v_after_call", "Narrator", "a"); a.playVoice("n_wait", "Narrator", "w"); });
await sleep(3000); R.expiry3s = await st(); await sleep(4000); R.expiry7s = await st();
// story change drops a waiting line
await E(() => { const a = window.__EPIPHANY__.audio; a.playVoice("n_found", "Narrator", "f"); });
await sleep(500); R.storyQueued = await st();
await E(() => { const X = window.__EPIPHANY__; X.setStateForTest(Object.assign({}, X.getState(), { phase: "phone_call" })); });
await sleep(500); R.storyDropped = await st();
console.log(JSON.stringify({ R, errors: errors.slice(0, 5) }, null, 1)); await browser.close();
