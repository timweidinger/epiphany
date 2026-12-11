// Act 1 QA re-test of A12, A14 and T24 on the bench: one click, E or Tab does each whole step (df59d5d).
// Usage: node tools/proofs/act1_qa/bench_retest.mjs <distDir> <outDir> [port]
// Checks the bench at rest (no buttons), a wrong pick ("Later"), the idle line, then builds the valve with E presses
// only on a paused clock stepped 16 ms at a time, logging game time per step. Env: CAP_EVERY=n saves every nth frame.
import { createRequire } from "node:module";
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
const require = createRequire("/home/tim/projects/nearest-neighbors-models/node_modules/");
const { chromium } = require("playwright");

const [distDir, outDir, portArg] = process.argv.slice(2);
const port = Number(portArg || 28417);
fs.rmSync(outDir, { recursive: true, force: true });
fs.mkdirSync(path.join(outDir, "frames"), { recursive: true });
const MIME = { ".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".wasm": "application/wasm", ".glb": "model/gltf-binary", ".webp": "image/webp", ".jpg": "image/jpeg", ".png": "image/png", ".hdr": "application/octet-stream", ".css": "text/css", ".mp3": "audio/mpeg" };
const server = http.createServer((req, res) => {
  const u = req.url.split("?")[0];
  const p = path.join(distDir, decodeURIComponent(u === "/" ? "/index.html" : u));
  fs.readFile(p, (err, buf) => {
    if (err) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { "content-type": MIME[path.extname(p)] || "application/octet-stream" });
    res.end(buf);
  });
}).listen(port);

const browser = await chromium.launch({
  executablePath: "/run/current-system/sw/bin/chromium",
  headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"],
});
const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
// Without this a new game starts in the prologue and the bench never appears.
await page.addInitScript(() => { try { localStorage.setItem("epiphany_dev_prologue", "0"); } catch (e) {} });
await page.addInitScript({ path: path.join(path.dirname(new URL(import.meta.url).pathname), "instr.js") });
page.setDefaultTimeout(180000);
const errors = [];
page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
page.on("pageerror", (e) => errors.push("PAGEERROR " + e.message));
await page.goto(`http://localhost:${port}/index.html`, { timeout: 240000 });
await page.waitForFunction(() => !!window.__EPIPHANY__, null, { timeout: 90000 });
await page.evaluate(() => { try { localStorage.clear(); localStorage.setItem("epiphany_dev_prologue", "0"); } catch (e) {} window.__EPIPHANY__.startNew(); window.__EPIPHANY__.setCameraMode("workbench"); });
await page.waitForFunction(() => { const s = window.__EPIPHANY__.getGlbStatus(); return s.garage && s.thermolock; }, null, { timeout: 180000 });
// startNew() asks for pointer lock in first person; it can land after the switch to the bench, so let go of it here.
await page.evaluate(() => { if (document.pointerLockElement) document.exitPointerLock(); });
await page.waitForTimeout(5000);
await page.clock.install();
await page.clock.pauseAt(Date.now() + 2000);
await page.clock.runFor(600);
await page.clock.install();
await page.clock.pauseAt(Date.now() + 2000);
await page.clock.runFor(600);

let frameNo = 0, stepNo = 0, label = "";
const marks = [];
const CAP_EVERY = Number(process.env.CAP_EVERY || 5);
const st = () => page.evaluate(() => window.__EPIPHANY__.handsOn.state());
const scr = (w) => page.evaluate((w) => window.__EPIPHANY__.handsOn.screenOf(w[0], w[1], w[2]), w);

async function capture() {
  const f = path.join(outDir, "frames", String(frameNo).padStart(4, "0") + ".jpg");
  try { await page.screenshot({ path: f, type: "jpeg", quality: 72, timeout: 120000 }); } catch (e) { console.log("skip frame", frameNo); }
  const s = await st();
  fs.appendFileSync(path.join(outDir, "log.jsonl"), JSON.stringify({ frame: frameNo, label, keys: s.keys, held: s.held, knob: s.knob, settling: s.settling, outline: s.outline }) + "\n");
  frameNo++;
}
async function step(n = 1) {
  for (let i = 0; i < n; i++) {
    await page.clock.runFor(16);
    stepNo++;
    if (stepNo % CAP_EVERY === 0) await capture();
  }
}
function mark(t) { label = t; marks.push({ frame: frameNo, label: t }); console.log(frameNo, t); }
async function until(pred, maxMs) {
  for (let t = 0; t < maxMs; t += 16) {
    if (pred(await st())) return true;
    await step();
  }
  return false;
}

async function tap(k) { await page.keyboard.press(k); await step(); }

await page.evaluate(() => { const b = document.activeElement; if (b && b.blur) b.blur(); });

const installed = () => page.evaluate(() => window.__EPIPHANY__.getState().installedParts.length);
const gt = () => stepNo * 16;
const report = {};
// Let the loading screen lift before looking at the bench at rest.
for (let t = 0; t < 30000 && (await page.evaluate(() => document.body.classList.contains("epi-loading"))); t += 16) await step();
await step(120);
// A14: what the bench panel offers at rest.
report.buttons = await page.evaluate(() => [...document.querySelectorAll("#benchPanel button, #btnFitPart")].filter((b) => b.offsetParent !== null).map((b) => (b.id || "") + ":" + b.textContent.trim().slice(0, 30)));
report.fitPartExists = await page.evaluate(() => !!document.getElementById("btnFitPart"));
await page.screenshot({ path: path.join(outDir, "rest.png") });
report.restCue = (await st()).cue;
// Wrong part: click part 20 (in the open, not behind the housing) while part 1 is next.
const p6 = await scr(await page.evaluate(() => window.__EPIPHANY__.handsOn.partCenter(20)));
await page.mouse.move(p6.x, p6.y); await step(2); await page.mouse.down(); await step(3);
report.wrongPick = { held: (await st()).held ? (await st()).held.id || "something" : null, nudge: await page.evaluate(() => { const e = document.getElementById("benchNudge"); return e.textContent + (e.classList.contains("on") ? " (shown)" : " (not shown)"); }) };
await step(10); await page.screenshot({ path: path.join(outDir, "wrong_pick.png") });
await page.mouse.up(); await step(5);
// Idle: 21 s of nothing, then see whether a line named the part.
const subsBefore = (await page.evaluate(() => window.__qa.subs.length));
await step(Math.round(21000 / 16));
report.idleSubs = await page.evaluate((n) => window.__qa.subs.slice(n), subsBefore);
report.partTimes = [];

// One E press per step: 20 parts, the vise and three wrench pulls.
for (let n = 0; n < 40 && (await installed()) < 20; n++) {
  await until((s) => !s.settling, 8000);
  const before = await installed(), cue = (await st()).cue, t = gt();
  mark(`step ${n + 1}: E on ${cue.target}`);
  await tap("KeyE");
  await until((s) => s.settling, 1000);
  await until((s) => !s.settling, 12000);
  report.partTimes.push([cue.target, ((gt() - t) / 1000).toFixed(2), (await installed()) - before]);
  if (cue.target === 6 || cue.target === 12) await page.screenshot({ path: path.join(outDir, `seated_p${cue.target}.png`) });
}
mark("end");
await capture();
const final = await page.evaluate(() => window.__EPIPHANY__.getState().installedParts);
fs.writeFileSync(path.join(outDir, "marks.json"), JSON.stringify(marks, null, 1));
report.subs = await page.evaluate(() => window.__qa.subs);
report.totalGameS = (gt() / 1000).toFixed(1);
fs.writeFileSync(path.join(outDir, "report.json"), JSON.stringify(report, null, 1));
console.log(JSON.stringify(report));
console.log("installed", final.join(","), "errors", errors.length);
errors.slice(0, 8).forEach((e) => console.log("ERR", e.slice(0, 300)));
await browser.close();
server.close();
