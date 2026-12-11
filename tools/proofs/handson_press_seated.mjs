// Usage: node tools/proofs/handson_press_seated.mjs <distDir> <outDir> [port]
// A press on a seated part, with no movement, must leave it on its seat: a plain press and release, and a press
// held still, on the dome cap (the sprung press, part 16) and on the last part of each other kind of fit; then a
// real drag still takes the cap out, and Shift+Tab with Space still works it back off.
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
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
page.setDefaultTimeout(180000);
const errors = [];
page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
page.on("pageerror", (e) => errors.push("PAGEERROR " + e.message));
// A new game opens in the plant-lot prologue unless this switch is "0"; it is read when the page boots.
await page.addInitScript(() => { try { localStorage.setItem("epiphany_dev_prologue", "0"); } catch (e) {} });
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

const partPt = (i) => page.evaluate((i) => window.__EPIPHANY__.handsOn.partCenter(i), i);
const game = () => page.evaluate(() => { const s = window.__EPIPHANY__.getState(); return { n: s.installedParts.length, phase: s.phase }; });
let shotNo = 0;
async function shot(name) {
  const g = await game(), s = await st();
  await page.screenshot({ path: path.join(outDir, String(++shotNo).padStart(2, "0") + "_" + name + ".png") });
  console.log(name, JSON.stringify(g), "settling", s.settling, "held", s.held && s.held.id, s.held && s.held.phase, "seated", s.held && s.held.seated);
  return g;
}
async function mouseGlide(w, ms) {
  const n = Math.max(1, Math.round(ms / 16));
  for (let i = 1; i <= n; i++) { const p = await scr(typeof w === "function" ? await w() : w); await page.mouse.move(p.x, p.y, { steps: 1 }); await step(); }
}
const check = [];
const expect = (name, ok) => { check.push([name, ok]); console.log(ok ? "PASS" : "FAIL", name); };

const nInstalled = () => page.evaluate(() => window.__EPIPHANY__.getState().installedParts.length);
const hstate = (i) => page.evaluate((i) => window.__EPIPHANY__.handsOn.debugHoldable(i), i);
async function build(n) {
  await page.evaluate((n) => { const E = window.__EPIPHANY__; E.startNew(); E.setCameraMode("workbench"); for (let i = 1; i <= n; i++) E.assemblePart(i, 12.0); E.handsOn.setVise(1); }, n);
  await until((s) => !s.settling, 6000);
  await step(30);
}
async function pressStill(idx, holdSteps, label) {
  const n0 = await nInstalled();
  const p = await scr(await partPt(idx));
  await page.mouse.move(p.x, p.y); await step(2);
  await page.mouse.down();
  for (let k = 0; k < holdSteps; k++) {
    await step();
    if (process.env.DEBUG_PRESS) { const s = await st(); console.log(" ", k, JSON.stringify(s.held), JSON.stringify(await hstate(idx))); }
  }
  await page.mouse.up(); await step(40);
  const h = await hstate(idx);
  expect(`part ${idx}: ${label} leaves it seated (${n0} -> ${await nInstalled()}, ${h && h.state})`, (await nInstalled()) === n0 && h && h.state === "seated");
  await page.mouse.move(640, 650); await step(10);
}
// The dome cap (press, with a return spring) and the last part of other fits: press (6), circlip snap (8),
// O-ring press (15), thread (20).
for (const n of [16, 15, 8, 6, 20]) {
  await build(n);
  await pressStill(n, 3, "a press and release");
  await pressStill(n, 60, "a press held still for 1 s");
}
// A real drag still takes the cap out.
await build(16);
{
  const p = await scr(await partPt(16));
  await page.mouse.move(p.x, p.y); await step(2); await page.mouse.down(); await step(2);
  for (let k = 1; k <= 30; k++) { const q = await scr(await fitPt(16, 0.002 * k)); await page.mouse.move(q.x, q.y); await step(); }
  await step(10);
  expect("a drag pulls the cap off its seat", (await nInstalled()) === 15);
  await page.mouse.up(); await step(40);
}
// Shift+Tab and Space still work the cap back off.
await build(16);
await page.evaluate(() => { const b = document.activeElement; if (b && b.blur) b.blur(); });
await page.keyboard.down("Shift"); await page.keyboard.press("Tab"); await page.keyboard.up("Shift"); await step(4);
await page.keyboard.down("Space");
for (let t = 0; t < 4000 && (await nInstalled()) !== 15; t += 16) await step();
await page.keyboard.up("Space"); await step(10);
expect("Shift+Tab and Space take the cap back out", (await nInstalled()) === 15);
console.log("checks", check.filter((c) => c[1]).length + "/" + check.length, "errors", errors.length);
errors.slice(0, 8).forEach((e) => console.log("ERR", e.slice(0, 300)));
await browser.close();
server.close();
