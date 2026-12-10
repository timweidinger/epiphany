// Act 1 QA re-test of A12, A14 and T24 on the hands-on bench, built on epi-assembly's handson_keys.mjs harness.
// Usage: node tools/proofs/act1_qa/bench_retest.mjs <distDir> <outDir> [port]
// Builds the ThermoLock-82 with the keyboard only, on a paused clock stepped 16 ms at a time: Tab takes what comes
// next, WASD slides it to its hole, R turns a reversed part round, and holding Space pushes it home, runs a thread
// down, closes the vise and pulls the torque wrench to its click. No mouse event is sent.
// Env: FROM=n installs parts 1..n-1 through the API first; UNTIL=n stops after part n; CAP_EVERY=n saves every nth frame.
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
await page.addInitScript({ path: path.join(path.dirname(new URL(import.meta.url).pathname), "instr.js") });
page.setDefaultTimeout(180000);
const errors = [];
page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
page.on("pageerror", (e) => errors.push("PAGEERROR " + e.message));
await page.goto(`http://localhost:${port}/index.html`, { timeout: 240000 });
await page.waitForFunction(() => !!window.__EPIPHANY__, null, { timeout: 90000 });
await page.evaluate(() => { try { localStorage.clear(); } catch (e) {} window.__EPIPHANY__.startNew(); window.__EPIPHANY__.setCameraMode("workbench"); });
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
const FROM = Number(process.env.FROM || 1);
const UNTIL = Number(process.env.UNTIL || 20);
const st = () => page.evaluate(() => window.__EPIPHANY__.handsOn.state());
const scr = (w) => page.evaluate((w) => window.__EPIPHANY__.handsOn.screenOf(w[0], w[1], w[2]), w);
const fitPt = (id, along) => page.evaluate(([i, a]) => window.__EPIPHANY__.handsOn.fitPoint(i, a), [id, along]);
const linedUp = (s) => !!(s.held && (s.held.phase === "engaged" || (s.held.phase === "aligning" && s.held.a > 0.95)));
const kin = (i) => page.evaluate((i) => window.__EPIPHANY__.handsOn.kin(i), i);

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

const keysDown = new Set();
async function setKey(k, on) {
  if (on && !keysDown.has(k)) { keysDown.add(k); await page.keyboard.down(k); }
  if (!on && keysDown.has(k)) { keysDown.delete(k); await page.keyboard.up(k); }
}
async function tap(k) { await page.keyboard.press(k); await step(); }

// Holds WASD until the key pointer reaches the screen point of where(), re-aimed every step (the camera moves).
async function steer(where, maxMs, doneFn) {
  for (let t = 0; t < maxMs; t += 16) {
    const s = await st();
    if (doneFn && doneFn(s)) break;
    const p = await scr(await where());
    const dx = p.x - s.keys.x, dy = p.y - s.keys.y;
    if (Math.hypot(dx, dy) < 4) break;
    await setKey("KeyD", dx > 3); await setKey("KeyA", dx < -3);
    await setKey("KeyS", dy > 3); await setKey("KeyW", dy < -3);
    await step();
  }
  for (const k of ["KeyD", "KeyA", "KeyS", "KeyW"]) await setKey(k, false);
}
async function holdSpace(pred, maxMs) {
  await setKey("Space", true);
  const ok = await until(pred, maxMs);
  await setKey("Space", false);
  await step(2);
  return ok;
}

if (FROM > 1) {
  await page.evaluate((n) => { for (let i = 1; i < n; i++) window.__EPIPHANY__.assemblePart(i, 12.0); window.__EPIPHANY__.handsOn.setVise(1); }, FROM);
  await step(160);
}
await page.evaluate(() => { const b = document.activeElement; if (b && b.blur) b.blur(); });

const flipped = await page.evaluate(() => window.EPIPHANY_VERBS.TRAY_FLIPPED);
const installed = () => page.evaluate(() => window.__EPIPHANY__.getState().installedParts.length);
const gt = () => stepNo * 16;
const report = {};
// A14: what the bench panel offers at rest.
report.buttons = await page.evaluate(() => [...document.querySelectorAll("#benchPanel button, #btnFitPart")].filter((b) => b.offsetParent !== null).map((b) => (b.id || "") + ":" + b.textContent.trim().slice(0, 30)));
report.fitPartExists = await page.evaluate(() => !!document.getElementById("btnFitPart"));
await page.screenshot({ path: path.join(outDir, "rest.png") });
report.restCue = (await st()).cue;
// Wrong part: click part 6 while part 1 is next.
const p6 = await scr(await page.evaluate(() => window.__EPIPHANY__.handsOn.partCenter(6)));
await page.mouse.move(p6.x, p6.y); await step(2); await page.mouse.down(); await step(3);
report.wrongPick = { held: (await st()).held ? (await st()).held.id || "something" : null, nudge: await page.evaluate(() => { const e = document.getElementById("benchNudge"); return e.textContent + (e.classList.contains("on") ? " (shown)" : " (not shown)"); }) };
await step(10); await page.screenshot({ path: path.join(outDir, "wrong_pick.png") });
await page.mouse.up(); await step(5);
// Idle: 21 s of nothing, then see whether a line named the part.
const subsBefore = (await page.evaluate(() => window.__qa.subs.length));
await step(Math.round(21000 / 16));
report.idleSubs = await page.evaluate((n) => window.__qa.subs.slice(n), subsBefore);
report.partTimes = [];

for (let idx = FROM; idx <= UNTIL; idx++) {
  const k = await kin(idx);
  await until((s) => !s.settling, 3000);
  mark(`p${idx}: Tab takes it${flipped.includes(idx) ? ", R turns it round" : ""}, WASD to its hole`);
  const tPart = gt();
  await tap("Tab");
  if (idx === 6 || idx === 12) { await step(20); await page.screenshot({ path: path.join(outDir, `held_p${idx}.png`) }); report[`heldCue${idx}`] = (await st()).cue; }
  if (!(await st()).held) { console.log(`p${idx} Tab took nothing`, JSON.stringify((await st()).keys)); break; }
  if (flipped.includes(idx)) { await tap("KeyR"); await step(30); }
  await steer(() => fitPt(idx, k.approach + 0.01), 6000, linedUp);
  await until(linedUp, 1500);
  mark(`p${idx}: hold Space (${k.verb})`);
  await holdSpace((s) => !s.held || s.parts[idx] === "seated", 12000);
  const s = await st();
  if (idx === 1) {
    mark("vise: hold Space to clamp");
    await holdSpace((s) => s.vise >= 0.999, 4000);
  }
  if (idx >= 17 && idx <= 19) {
    await until((s) => !s.settling, 3000);
    mark(`p${idx}: Tab takes the wrench, WASD onto the bolt, Space seats it`);
    await tap("Tab");
    await steer(() => fitPt("wrench", 0.01), 6000, linedUp);
    await until(linedUp, 1500);
    await holdSpace((s) => !s.held, 6000);
    mark(`p${idx}: hold Space to pull the wrench to its click`);
    const n0 = await installed();
    await setKey("Space", true);
    for (let t = 0; t < 5000 && (await installed()) === n0; t += 16) await step();
    await setKey("Space", false);
    await step(10);
  }
  report.partTimes.push([idx, ((gt() - tPart) / 1000).toFixed(2)]);
  if (idx === 6 || idx === 12) { await page.screenshot({ path: path.join(outDir, `seated_p${idx}.png`) }); }
  if ((await installed()) < idx) { console.log(`p${idx} NOT INSTALLED`, JSON.stringify(await st())); break; }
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
