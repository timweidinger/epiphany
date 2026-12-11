// Proof for the longer plant opening's voices (ACT1_STORY.md 14.1): plays the locker room chatter, the PA
// call and the all-hands in real time, chained on epiphany:voice-ended and epiphany:thought-ended the way the
// prologue runtime chains them, with the coworkers placed around the listener (opts.at). Logs each line's
// start and end. Pass: all 23 lines play from their files, none starts before the one before it ended (no
// cuts), and every coworker line in the locker room plays spatialized.
// Usage:
//   bash build.sh && (cd dist && python3 -m http.server 18977 &)
//   node tools/proofs/plant_voice_lines.mjs http://localhost:18977 [out.json]
// Needs headless Chromium at /run/current-system/sw/bin/chromium and Playwright from
// /home/tim/projects/nearest-neighbors-models. The prologue switch is set off before load.
import { createRequire } from "module";
import fs from "node:fs";
const require = createRequire("/home/tim/projects/nearest-neighbors-models/");
const { chromium } = require("playwright");
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage", "--autoplay-policy=no-user-gesture-required"] });
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
page.setDefaultTimeout(180000);
const errors = []; page.on("pageerror", e => errors.push(e.message)); page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
await page.addInitScript(() => { try { localStorage.clear(); localStorage.setItem("epiphany_dev_prologue", "0"); } catch (e) {} });
await page.goto(process.argv[2] + "/index.html", { waitUntil: "load", timeout: 240000 });
await page.waitForFunction(() => !!window.__EPIPHANY__, null, { timeout: 120000, polling: 500 });
await page.evaluate(() => window.__EPIPHANY__.startNew());
const frame = () => page.screenshot({ type: "jpeg", quality: 10, timeout: 120000 });
const until = async (fn, ms) => { const end = Date.now() + ms; while (Date.now() < end) { if (await page.evaluate(fn)) return true; await frame(); } return false; };
await until(() => !document.body.classList.contains("epi-loading") && window.__EPIPHANY__.getAudioStats().voiceLog.includes("v_intro_1"), 240000);
await page.evaluate(() => {
  const A = window.__EPIPHANY__.audio; A.clearVoiceQueue(true);
  const SPK = { stan: "Stan Dombrowski", devon: "Devon Price", marek: "Marek Nowak", hector: "Hector Ruiz", dale: "Dale Pruitt", mgr: "Glen Whitlock" };
  // Where each coworker stands, relative to the listener at start: around the lockers, 2 to 4 m away.
  const pose = window.__EPIPHANY__.fp.getPose();
  const base = { x: pose.x, y: 1.6, z: pose.z };
  const AT = { stan: { x: base.x - 2.5, y: 1.6, z: base.z - 1.0 }, devon: { x: base.x + 2.0, y: 1.6, z: base.z - 2.0 }, marek: { x: base.x - 1.0, y: 1.1, z: base.z - 3.5 }, hector: { x: base.x + 3.0, y: 1.6, z: base.z + 0.5 } };
  const T = { v_lk_stan_doughnuts: "I'm telling you, it's doughnuts.", v_lk_devon_contract: "Or it's the Meridian contract.", v_lk_marek_suits: "Suits walk the floor...", v_lk_hector_house: "Don't say selling...",
    v_lk_stan_bathrooms: "Relax...", v_lk_devon_quarter: "Could be bonuses...", v_lk_marek_four: "Kid, I've sat through four of these...", p_lk_suits: "Eleven years. Never once saw a suit on our floor.",
    v_lk_hector_friday: "Then why nine o'clock?", v_lk_marek_friday: "It's Friday, Hector.", v_lk_stan_rog: "Rog. You settle it.", v_lk_marek_coffee: "Leave him be.", p_lk_doughnuts: "Doughnuts. Let it be doughnuts.",
    v_pa_allhands: "Line four, shut it down.", v_ah_mgr_morning: "Morning, everybody.", v_ah_mgr_year: "It's been a hard year...", v_ah_mgr_leaner: "Corporate has asked...", v_ah_mgr_staffing: "Part of that means...",
    v_ah_mgr_thanks: "I want to thank every one of you...", v_ah_marek: "There it is.", v_ah_hector: "Individually.", v_ah_stan: "Means no doughnuts.", p_ah_who: "Leaner. They never say who." };
  const ORDER = Object.keys(T);
  const t0 = performance.now(), now = () => +((performance.now() - t0) / 1000).toFixed(2);
  window.__pv = { log: [], done: false };
  let i = 0;
  function next() {
    if (i >= ORDER.length) { window.__pv.done = true; return; }
    const id = ORDER[i++];
    if (id === "v_pa_allhands" || id === "v_ah_mgr_morning") { /* a scene change: walk to the break area */ }
    const who = id.startsWith("p_") ? null : (id === "v_pa_allhands" ? "dale" : id.split("_")[2]);
    const speaker = who === "mgr" ? SPK.mgr : SPK[who];
    const at = id.startsWith("v_lk_") ? AT[who] : null;
    const ev = id.startsWith("p_") ? "epiphany:thought-ended" : "epiphany:voice-ended";
    const fin = (e) => { if (ev === "epiphany:thought-ended" && e.detail.key !== id) return; window.removeEventListener(ev, fin); window.__pv.log.push({ t: now(), ev: "end", id }); setTimeout(next, 250); };
    window.addEventListener(ev, fin);
    if (id.startsWith("p_")) A.playThought(id, T[id], { ifBlocked: "wait" }); else A.playVoice(id, speaker, T[id], at ? { at } : undefined);
    setTimeout(() => { const s = window.__EPIPHANY__.getAudioStats(); window.__pv.log.push({ t: now(), ev: "start", id, playing: s.voiceKind, spatial: s.voiceSpatial }); }, 120);
  }
  next();
});
await until(() => window.__pv.done, 240000);
const log = await page.evaluate(() => window.__pv.log);
const starts = log.filter(e => e.ev === "start"), ends = log.filter(e => e.ev === "end");
let overlaps = 0;
for (let k = 1; k < starts.length; k++) { const prevEnd = ends.find(e => e.id === starts[k - 1].id); if (!prevEnd || starts[k].t < prevEnd.t) overlaps++; }
const R = { lines: starts.length, ended: ends.length, overlaps, lockerSpatial: starts.filter(s => s.id.startsWith("v_lk_")).every(s => s.spatial), othersCentered: starts.filter(s => !s.id.startsWith("v_lk_")).every(s => !s.spatial), allPlayedAudio: starts.every(s => s.playing), log, errors: errors.slice(0, 5) };
R.ok = R.lines === 23 && R.ended === 23 && overlaps === 0 && R.lockerSpatial && R.othersCentered && R.allPlayedAudio && errors.length === 0;
if (process.argv[3]) fs.writeFileSync(process.argv[3], JSON.stringify(R, null, 1));
console.log(JSON.stringify(R));
await browser.close();
