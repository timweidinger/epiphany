// Proof of the thought rules: a plain thought during a line is dropped (dropReturn false); a key thought
// (THOUGHT_WAIT_IDS) waits up to 3 s for the line, then plays or drops; a line stops a thought; the phone
// buttons stay disabled while Arthur speaks. Step 6 runs muted: since a312710 a muted line lasts its
// recorded length, so the buttons stay disabled and a thought is blocked until it ends.
// Usage:
//   bash build.sh && (cd dist && python3 -m http.server 18977 &)
//   node tools/proofs/voice_thought_rules.mjs http://localhost:18977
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
await page.click("#btnStart"); await page.waitForTimeout(3000);
const E = (f) => page.evaluate(f);
const sleep = (ms) => page.waitForTimeout(ms);
// Waits while forcing frames, so GameTime keeps running in an idle headless page.
const waitFor = async (fn, ms) => { const t = Date.now(); while (Date.now() - t < ms) { if (await page.evaluate(fn)) return; await page.screenshot({ type: "jpeg", quality: 10 }); } throw new Error("timeout waiting for " + fn); };
const st = () => E(() => { const s = window.__EPIPHANY__.getAudioStats(); return { kind: s.voiceKind, last: s.voiceLog.slice(-3), sub: document.getElementById("subText").textContent }; });
const R = {};
// 1 drop: a plain thought during a line
await E(() => window.__EPIPHANY__.audio.playVoice("v_vance_1", "Arthur Vance", "x"));
await sleep(800);
R.dropReturn = await E(() => window.__EPIPHANY__.audio.playThought("p_coolant", "Coolant."));
R.afterDrop = await st();
await sleep(1700);
// 2 wait then play
await E(() => window.__EPIPHANY__.audio.playThought("p_it_works", "It works."));
await sleep(500); R.waiting = await st();
await sleep(4500); R.afterWait = await st();
await sleep(2000); R.thoughtEnded = await st();
// 3 wait then drop: key thought during a 17 s line
await E(() => window.__EPIPHANY__.audio.playVoice("v_after_call", "Narrator", "y"));
await sleep(800);
await E(() => window.__EPIPHANY__.audio.playThought("p_six_weeks", "Six weeks?"));
await sleep(4000); R.afterWaitDrop = await st();
// 4 a line stops a thought
await E(() => window.__EPIPHANY__.audio.stopVoice()); await sleep(300);
await E(() => window.__EPIPHANY__.audio.playThought("p_six_weeks", "Six weeks?")); await sleep(600);
R.thoughtPlaying = await st();
await E(() => window.__EPIPHANY__.audio.playVoice("v_vance_0", "Arthur Vance", "z")); await sleep(600);
R.lineTookOver = await st();
await E(() => window.__EPIPHANY__.audio.stopVoice()); await sleep(300);
// 5 phone: buttons held until Arthur's line ends
await E(() => { const s = window.__EPIPHANY__.getState(); window.__EPIPHANY__.setStateForTest(Object.assign({}, s, { phase: "morning_ringing" })); });
await sleep(500);
await E(() => document.getElementById("btnAnswerPhone").click()); await sleep(1500);
R.phone1 = await E(() => ({ phase: window.__EPIPHANY__.getState().phase, nextDisabled: document.getElementById("btnNextCallLine").disabled, kind: window.__EPIPHANY__.getAudioStats().voiceKind }));
await waitFor(() => !document.getElementById("btnNextCallLine").disabled, 30000);
R.phone1EnabledAt = await E(() => ({ kind: window.__EPIPHANY__.getAudioStats().voiceKind, last: window.__EPIPHANY__.getAudioStats().voiceLog.slice(-1) }));
// 6 muted: nothing held, thoughts blocked by the text estimate
await E(() => window.__EPIPHANY__.toggleMute());
await E(() => document.getElementById("btnNextCallLine").click()); await sleep(300);
R.mutedPhone = await E(() => ({ nextDisabled: document.getElementById("btnNextCallLine").disabled, acceptDisabled: document.getElementById("btnAcceptPO").disabled }));
R.mutedThought = await E(() => window.__EPIPHANY__.audio.playThought("p_coolant", "Coolant."));
console.log(JSON.stringify({ R, errors }, null, 1));
await browser.close();
