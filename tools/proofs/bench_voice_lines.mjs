// Bench narration proof: builds the valve on the one-click bench in real time (no stepped clock), one E press
// per step, and logs every voice line as it starts and ends, with each part's install time. Pass: no step line
// is replaced by a newer one; a step line is skipped only when every part it names was already in, and no
// line starts after the player is past the group it describes.
// Usage:
//   bash build.sh && (cd dist && python3 -m http.server 18977 &)
//   node tools/proofs/bench_voice_lines.mjs http://localhost:18977 [out.json]
// Needs headless Chromium at /run/current-system/sw/bin/chromium and Playwright from
// /home/tim/projects/nearest-neighbors-models. Frames are forced with screenshots (idle headless pages stop
// requestAnimationFrame). The prologue switch is set off before load, so a new game starts in the garage.
import { createRequire } from "module";
import fs from "node:fs";
const require = createRequire("/home/tim/projects/nearest-neighbors-models/");
const { chromium } = require("playwright");
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage", "--autoplay-policy=no-user-gesture-required"] });
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
page.setDefaultTimeout(180000);
const errors = []; page.on("pageerror", e => errors.push(e.message)); page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
await page.addInitScript(() => {
  try { localStorage.clear(); localStorage.setItem("epiphany_dev_prologue", "0"); } catch (e) {}
  // Line log, kept without animation frames: starts from the voice log, ends from the ended events.
  window.__vo = { t0: 0, log: [], parts: [] };
  const now = () => +((performance.now() - window.__vo.t0) / 1000).toFixed(2);
  let seen = 0, parts = 0;
  setInterval(() => {
    const X = window.__EPIPHANY__; if (!X || !window.__vo.t0) return;
    const s = X.getAudioStats(), log = s.voiceLog;
    // voiceLog keeps the last 40; count from the end so a trimmed log still reads right
    if (seen === 0 && log.length) seen = log.length;
    while (seen < log.length) window.__vo.log.push({ t: now(), ev: "start", key: log[seen++], waiting: (s.waitingLines || []).slice() });
    const n = X.getState().installedParts.length;
    while (parts < n) window.__vo.parts.push({ t: now(), part: ++parts });
  }, 25);
  window.addEventListener("epiphany:voice-ended", () => { if (window.__vo.t0) window.__vo.log.push({ t: now(), ev: "end" }); });
  window.addEventListener("epiphany:thought-ended", (e) => { if (window.__vo.t0) window.__vo.log.push({ t: now(), ev: "thought-end", key: e.detail.key }); });
});
await page.goto(process.argv[2] + "/index.html", { waitUntil: "load", timeout: 240000 });
await page.waitForFunction(() => !!window.__EPIPHANY__, null, { timeout: 120000, polling: 500 });
await page.evaluate(() => { window.__EPIPHANY__.startNew(); window.__EPIPHANY__.setCameraMode("workbench"); });
const frame = () => page.screenshot({ type: "jpeg", quality: 10, timeout: 120000 });
const until = async (fn, ms) => { const end = Date.now() + ms; while (Date.now() < end) { if (await page.evaluate(fn)) return true; await frame(); } return false; };
await until(() => { const s = window.__EPIPHANY__.getGlbStatus(); return s.garage && s.thermolock && !document.body.classList.contains("epi-loading"); }, 240000);
await page.evaluate(() => { if (document.pointerLockElement) document.exitPointerLock(); const b = document.activeElement; if (b && b.blur) b.blur(); });
// The garage intro starts once the garage is ready; let it start, then clear it so the bench starts quiet.
await until(() => window.__EPIPHANY__.getAudioStats().voiceLog.includes("v_intro_1"), 60000);
await page.evaluate(() => { window.__EPIPHANY__.audio.clearVoiceQueue(true); });
await until(() => !window.__EPIPHANY__.audio.isVoicePlaying(), 5000);
await page.evaluate(() => { window.__vo.t0 = performance.now(); });
const installed = () => page.evaluate(() => window.__EPIPHANY__.getState().installedParts.length);
const settling = () => page.evaluate(() => !!window.__EPIPHANY__.handsOn.state().settling);
for (let n = 0; n < 60 && (await installed()) < 20; n++) {
  await until(() => !window.__EPIPHANY__.handsOn.state().settling, 15000);
  await page.keyboard.press("KeyE");
  await frame();
}
// Let the last lines play out.
await until(() => !window.__EPIPHANY__.audio.isVoicePlaying() && !window.__EPIPHANY__.getAudioStats().pendingLine, 60000);
await frame();
const vo = await page.evaluate(() => window.__vo);
const doneAt = (p) => (vo.parts.find(x => x.part === p) || {}).t;
const GROUP = { v_sub_b: [5, 9], v_sub_c: [10, 14], v_sub_d: [15, 20] };
const R = { lines: vo.log, partTimes: vo.parts.map(p => `${p.part}@${p.t}`).join(" "), steps: {} };
for (const [k, [first, last]] of Object.entries(GROUP)) {
  const start = vo.log.find(e => e.ev === "start" && e.key === k);
  const groupDone = doneAt(last), triggeredAt = doneAt(first - 1);
  R.steps[k] = start ? { startedAt: start.t, groupDoneAt: groupDone, stale: groupDone !== undefined && start.t > groupDone }
    // Skipped is right only if its group was finished by the time the narrator was next free to say it.
    : (() => { const freeAt = (vo.log.find(e => e.ev === "end" && e.t > triggeredAt) || { t: triggeredAt }).t + 0.6;
        return { skipped: true, triggeredAt, narratorFreeAt: +freeAt.toFixed(2), groupDoneAt: groupDone, redundantWhenSkipped: groupDone !== undefined && groupDone <= freeAt }; })();
}
R.ok = Object.values(R.steps).every(s => s.skipped ? s.redundantWhenSkipped : !s.stale) && (await installed()) === 20 && errors.length === 0;
R.errors = errors.slice(0, 5);
if (process.argv[3]) fs.writeFileSync(process.argv[3], JSON.stringify(R, null, 1));
console.log(JSON.stringify(R, null, 1));
await browser.close();
