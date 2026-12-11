// The prologue's hand-off to the garage: starts a new game with the prologue switch on, jumps to the drive, lets it
// play out, and logs what covers the screen (loading screen state, garage gate stage, prologue phase) until the
// garage gate opens. START=to_car starts at the walk to the car and gets in with the E key, as a player does.
// Also logs the long tasks (over 50 ms) and the longest frame gaps from the drive on.
// PROFILE=<file> also writes a CPU profile from the drive on and prints, for each of the three longest tasks, the
// functions with the most self time inside it.
// Usage: PLAYWRIGHT_PATH=... [START=to_car] [PROFILE=out.cpuprofile] node tools/proofs/handoff_probe.mjs URL outPrefix
import { createRequire } from "node:module";
import fs from "node:fs";
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_PATH || "playwright");
const [url, out] = process.argv.slice(2);
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
const page = await (await browser.newContext({ viewport: { width: 1280, height: 720 } })).newPage();
const errs = [];
page.on("console", (m) => { if (m.type() === "error") errs.push(m.text().slice(0, 200)); });
await page.addInitScript(() => {
  localStorage.clear(); localStorage.setItem("epiphany_dev_prologue", "1");
  window.__long = []; window.__gaps = [];
  try { new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__long.push([Math.round(e.startTime), Math.round(e.duration)]); }).observe({ type: "longtask", buffered: true }); } catch (_) {}
  let last = 0; const f = (t) => { if (last && t - last > 100) window.__gaps.push([Math.round(last), Math.round(t - last)]); last = t; requestAnimationFrame(f); }; requestAnimationFrame(f);
});
await page.goto(url, { timeout: 120000 });
// Headless Chromium stops sending animation frames to an idle page, so waits force frames with screenshots.
const until = async (fn, ms) => { const end = Date.now() + ms; while (Date.now() < end) { await page.screenshot({ timeout: 120000 }); if (await page.evaluate(fn)) return true; } return false; };
await until(() => !!document.querySelector("#btnStart") && window.__EPIPHANY__ && window.__EPIPHANY__.getPrologueLoading, 60000);
await page.click("#btnStart");
await until(() => !!(window.__EPIPHANY__.prologue && window.__EPIPHANY__.prologue.jumpTo), 240000);
const startAt = process.env.START || "drive";
console.log("jump", startAt, await page.evaluate((id) => window.__EPIPHANY__.prologue.jumpTo(id), startAt));
if (startAt === "to_car") {
  await until(() => { const v = window.__EPIPHANY__.prologue.view(); return v && v.waitingFor === "plant_lot_car_door"; }, 240000);
  await until(() => window.__EPIPHANY__.prologue.approach("plant_lot_car_door") === "ok", 60000);
  for (let i = 0; i < 40; i++) { await page.keyboard.press("KeyE"); await page.screenshot({ timeout: 120000 }); const v = await page.evaluate(() => window.__EPIPHANY__.prologue.view()); if (v && v.phase === "drive") break; }
}
let cdp = null;
if (process.env.PROFILE) { cdp = await page.context().newCDPSession(page); await cdp.send("Profiler.enable"); await cdp.send("Profiler.setSamplingInterval", { interval: 500 }); await cdp.send("Profiler.start"); }
const t0 = await page.evaluate(() => Math.round(performance.now()));
const snap = () => page.evaluate(() => {
  const el = document.getElementById("epiLoadScreen"), p = window.__EPIPHANY__.getPrologueLoading(), g = window.__EPIPHANY__.getGarageGate();
  const v = window.__EPIPHANY__.prologue ? window.__EPIPHANY__.prologue.view() : null;
  return { t: Math.round(performance.now()), screen: el.classList.contains("hidden") ? "hidden" : (el.className || "shown"), garage: g.stage + (g.session ? "+session" : "") + (g.ready ? "+ready" : ""), phase: v ? v.phase : null, plant: p && p.plantGate ? p.plantGate.stage : null };
});
const log = [];
let last = "", n = 0, handed = false;
const end = Date.now() + 600000;
while (Date.now() < end) {
  const s = await snap();
  const key = [s.screen, s.garage, s.phase, s.plant].join(" | ");
  if (key !== last) { log.push(s.t + "  " + key); console.log(s.t + "  " + key); last = key; if (s.phase === null || /session/.test(s.garage)) { handed = true; await page.screenshot({ path: `${out}_${n++}.png` }); } }
  else await page.screenshot({ timeout: 120000 });
  if (handed && /ready/.test(s.garage)) { await page.waitForTimeout(800); await page.screenshot({ path: `${out}_${n++}_final.png` }); break; }
}

const perf = await page.evaluate((t0) => ({ long: window.__long.filter((x) => x[0] >= t0).sort((a, b) => b[1] - a[1]).slice(0, 8), gaps: window.__gaps.filter((x) => x[0] >= t0).sort((a, b) => b[1] - a[1]).slice(0, 8) }), t0);
console.log("longest tasks [start ms, duration ms]", JSON.stringify(perf.long));
console.log("longest frame gaps [start ms, gap ms] (headless: a static screen also stops frames)", JSON.stringify(perf.gaps));
if (cdp) {
  const { profile } = await cdp.send("Profiler.stop");
  fs.writeFileSync(process.env.PROFILE, JSON.stringify(profile));
  // Profile time is microseconds on its own clock; t0 is when it started (within a few ms).
  const byId = new Map(profile.nodes.map((n) => [n.id, n]));
  const parent = new Map(); profile.nodes.forEach((n) => (n.children || []).forEach((c) => parent.set(c, n.id)));
  const label = (f) => (f.functionName || "(anon)") + " " + (f.url || "").replace(/.*\//, "") + ":" + (f.lineNumber + 1);
  for (const [start, dur] of perf.long.slice(0, 3)) {
    const self = new Map(), stacks = new Map();
    let ts = profile.startTime;
    profile.samples.forEach((id, i) => {
      ts += profile.timeDeltas[i] || 0;
      const ms = t0 + (ts - profile.startTime) / 1000;
      if (ms < start || ms > start + dur) return;
      const k = label(byId.get(id).callFrame); self.set(k, (self.get(k) || 0) + 0.5);
      const chain = []; for (let q = id; q !== undefined && chain.length < 12; q = parent.get(q)) { const f = byId.get(q).callFrame; if (f.url) chain.push(label(f)); }
      const ck = chain.slice(0, 6).join(" < "); stacks.set(ck, (stacks.get(ck) || 0) + 0.5);
    });
    console.log("task at", start, "for", dur, "ms; self:", JSON.stringify([...self].sort((a, b) => b[1] - a[1]).slice(0, 6)));
    console.log("  stacks:", JSON.stringify([...stacks].sort((a, b) => b[1] - a[1]).slice(0, 4)));
  }
}
console.log("errors", JSON.stringify(errs));
await browser.close();
