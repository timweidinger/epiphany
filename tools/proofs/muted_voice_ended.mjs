// Proof: while the game is muted, playVoice still shows the subtitle for the clip's recorded
// length (audio/index.json durationSec) and fires epiphany:voice-ended at its end, so scenes
// chained on that event keep going. Also checks a queued narrator line plays after a muted one,
// and that muted thoughts fire epiphany:thought-ended so a paired thought can follow.
//
// Usage:
//   bash build.sh && (cd dist && python3 -m http.server 18977 &)
//   node tools/proofs/muted_voice_ended.mjs http://localhost:18977
// Needs headless Chromium at /run/current-system/sw/bin/chromium and Playwright from
// /home/tim/projects/nearest-neighbors-models. Frames are forced with screenshots, since idle
// headless pages stop requestAnimationFrame. Pass: every "ok" field below is true.
import { createRequire } from "module";
const require = createRequire("/home/tim/projects/nearest-neighbors-models/");
const { chromium } = require("playwright");
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage", "--autoplay-policy=no-user-gesture-required"] });
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
const errors = []; page.on("pageerror", e => errors.push(e.message));
await page.goto(process.argv[2] + "/index.html", { waitUntil: "load" });
await page.waitForSelector("#btnStart", { state: "visible", timeout: 120000 });
await page.click("#btnStart");
const E = (f, a) => page.evaluate(f, a);
const sleep = async ms => { const t = Date.now(); while (Date.now() - t < ms) await page.screenshot({ type: "jpeg", quality: 10 }); };
await sleep(3000);
await E(() => {
  const a = window.__EPIPHANY__.audio;
  a.stopVoice();
  if (!a.isMuted()) a.toggleMute();
  window.__ended = [];
  window.addEventListener("epiphany:voice-ended", () => window.__ended.push(performance.now()));
  // A two-line chain the way the prologue office scene runs it.
  window.__t0 = performance.now();
  let step = 0;
  // After the chain, a narrator line and a second one queued behind it.
  window.addEventListener("epiphany:voice-ended", () => {
    step++;
    if (step === 1) a.playVoice("v_pro_linda_seat", "Linda Marsh", "Have a seat, Roger. This won't take long.");
    if (step === 2) {
      a.playVoice("n_proto1", "Narrator", "Your father used to say the first one always leaks.");
      a.playVoice("n_proto2", "Narrator", "The second one taught you more than the first.");
    }
  });
  a.playVoice("v_pro_dale_office", "Dale Pruitt", "Roger. Need you in the office a minute.");
});
const sub = () => E(() => ({ hidden: document.getElementById("subtitleBar").classList.contains("hidden"), text: document.getElementById("subText").textContent.slice(0, 30), ended: window.__ended.map(t => +((t - window.__t0) / 1000).toFixed(2)), log: window.__EPIPHANY__.getAudioStats().voiceLog.slice(-3) }));
const R = {};
await sleep(1200); R.at1_2 = await sub();
await sleep(1500); R.at2_7 = await sub();
await sleep(4000); R.at6_7 = await sub();
await sleep(8000); R.at14_7 = await sub();
// Paired thoughts while muted: "That's new." then, on its end, "Probably nothing."
await E(() => {
  const a = window.__EPIPHANY__.audio;
  window.__thoughts = [];
  window.__tt0 = performance.now();
  window.addEventListener("epiphany:thought-ended", e => {
    window.__thoughts.push([e.detail.key, +((performance.now() - window.__tt0) / 1000).toFixed(2)]);
    if (e.detail.key === "p_pro_flyer") a.playThought("p_pro_nothing", "Probably nothing.");
  });
  a.playThought("p_pro_flyer", "That's new.");
});
await sleep(800); R.thoughtAt0_8 = await E(() => ({ hidden: document.getElementById("subtitleBar").classList.contains("hidden"), text: document.getElementById("subText").textContent }));
await sleep(3500); R.thoughts = await E(() => window.__thoughts);
R.ok = {
  daleSubtitleShown: !R.at1_2.hidden && R.at1_2.text.startsWith("Roger. Need"),
  daleEndedNear1_8s: R.at2_7.ended.length >= 1 && Math.abs(R.at2_7.ended[0] - 1.82) < 0.6,
  lindaChainedOnEvent: R.at2_7.log.includes("v_pro_linda_seat"),
  queuedNarratorPlayedAfterMutedLine: R.at14_7.log.includes("n_proto2"),
  allFourLinesEnded: R.at14_7.ended.length >= 4,
  mutedThoughtSubtitleShown: !R.thoughtAt0_8.hidden && R.thoughtAt0_8.text === "That's new.",
  pairedThoughtsBothEnded: R.thoughts.length === 2 && R.thoughts[0][0] === "p_pro_flyer" && R.thoughts[1][0] === "p_pro_nothing"
};
console.log(JSON.stringify({ R, errors: errors.slice(0, 5) }, null, 1));
await browser.close();
