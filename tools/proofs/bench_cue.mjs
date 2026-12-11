// Usage: node tools/proofs/bench_cue.mjs <distDir> <outDir> [port]
// The bench cue for parts 1 to 4 on a paused clock: a named screenshot of each state (the next part glowing on the
// mat with its seat outline and arrow, hover, a wrong part refused, carried, on the axis, settling, the vise, and
// David's idle hint after 20 s), and a log of the cue values the game reports for each shot.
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

await page.evaluate(() => { const b = document.activeElement; if (b && b.blur) b.blur(); });
const flipped = await page.evaluate(() => window.EPIPHANY_VERBS.TRAY_FLIPPED);
const partPt = (i) => page.evaluate((i) => window.__EPIPHANY__.handsOn.partCenter(i), i);
const shots = [];
let shotNo = 0;
// The cursor rests on the housing for the shots, so the bench camera's focus sits on the work as in play.
async function park() { const p = await scr(await page.evaluate(() => { const v = window.__EPIPHANY__.handsOn.fitPoint(1, 0); return v; })); await page.mouse.move(p.x, p.y + 60); }
async function shot(name) {
  const s = await st();
  const f = path.join(outDir, String(++shotNo).padStart(2, "0") + "_" + name + ".png");
  await page.screenshot({ path: f });
  const notice = await page.evaluate(() => { const a = document.getElementById("subtitleBar"), b = document.getElementById("noticeLine"); return [a, b].filter((e) => e && !e.classList.contains("hidden")).map((e) => e.textContent.trim()).join(" | "); });
  shots.push({ name, cue: s.cue, settling: s.settling, held: s.held && { id: s.held.id, phase: s.held.phase }, notice });
  console.log(name, JSON.stringify(s.cue), s.settling ? "settling" : "", notice);
}
async function mouseTo(w) { const p = await scr(w); await page.mouse.move(p.x, p.y); await step(); return p; }

// Part 1: nothing installed yet.
await step(90);
await park(); await step(20);
await shot("p1_glows_arrow_into_vise");
await mouseTo(await partPt(1));
await step(20);
await shot("p1_hover_brighter");
const p3 = await scr(await partPt(3));
await page.mouse.move(p3.x, p3.y); await page.mouse.down(); await step(); await page.mouse.up();
await step(12);
await shot("wrong_part_refused_right_one_pulses");
await park(); await step(60);
await tap("Tab");
await steer(() => fitPt(1, 0.06), 4000);
await step(20);
await shot("p1_carried");
await steer(() => fitPt(1, 0.01), 4000, linedUp);
await holdSpace((s) => !s.held, 6000);
await step(14);
await shot("p1_in_settling_nothing_shows");
await until((s) => !s.settling, 3000);
await step(30);
await shot("vise_handle_glows");
await holdSpace((s) => s.vise >= 0.999, 4000);
await until((s) => !s.settling, 3000);
await step(60);
await shot("p2_glows_seat_outline_and_arrow");
// Idle: nothing in hand for 21 s, David names the part.
await page.clock.runFor(21000);
await step(10);
await shot("idle_20s_david_names_the_part");
for (const idx of [2, 3, 4]) {
  const k = await kin(idx);
  await until((s) => !s.settling, 3000);
  await park();
  await step(40);
  if (idx > 2) await shot(`p${idx}_glows_seat_outline_and_arrow`);
  await tap("Tab");
  if (flipped.includes(idx)) { await tap("KeyR"); await step(30); }
  await steer(() => fitPt(idx, k.approach + 0.03), 5000);
  await step(15);
  await shot(`p${idx}_carried_both_stay`);
  await steer(() => fitPt(idx, k.approach + 0.01), 5000, linedUp);
  await setKey("Space", true);
  await until((s) => s.held && s.held.phase === "engaged", 2000);
  await step(25);
  await shot(`p${idx}_on_axis_seat_marker_gone`);
  await until((s) => !s.held || s.parts[idx] === "seated", 12000);
  await setKey("Space", false);
  await step(14);
}
await shot("p4_in_settling_nothing_shows");
const final = await page.evaluate(() => window.__EPIPHANY__.getState().installedParts);
fs.writeFileSync(path.join(outDir, "shots.json"), JSON.stringify(shots, null, 1));
console.log("installed", final.join(","), "errors", errors.length);
errors.slice(0, 8).forEach((e) => console.log("ERR", e.slice(0, 300)));
await browser.close();
server.close();
