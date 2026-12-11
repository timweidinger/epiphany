// Usage: node tools/proofs/handson_remove.mjs <distDir> <outDir> [port]
// Taking parts back out by hand, on a paused clock: the dome cap pulled back off its seat and put back, the
// temperature plug unscrewed from a finished valve (which goes back to assembling) and screwed back in, and a torqued
// bolt that will not come out. Saves a screenshot at each step and prints the state.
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

await page.evaluate(() => { for (let i = 1; i <= 16; i++) window.__EPIPHANY__.assemblePart(i, 12.0); window.__EPIPHANY__.handsOn.setVise(1); });
await step(160);
let g = await shot("cap_in");

// A part under the cap cannot come out.
let p = await scr(await partPt(15));
await page.mouse.move(p.x, p.y); await page.mouse.down(); await step(3);
{ const h = (await st()).held; expect("the O-ring under the cap stays (a click there may take the cap)", !h || h.id !== 15); }
await page.mouse.up(); await step(30);

// The cap: take it on its seat and pull it back off.
p = await scr(await fitPt(16, 0));
// When the cap is what glows next, a press waits to see whether it is a click (the whole step) or a drag (by hand):
// moving a few pixels makes it a drag.
await page.mouse.move(p.x, p.y); await page.mouse.down(); await step(2); await page.mouse.move(p.x, p.y - 8); await step(3);
expect("the cap can be taken from its seat", (await st()).held && (await st()).held.id === 16);
await mouseGlide(() => fitPt(16, 0.05), 600);
await step(20);
g = await shot("cap_pulled_off");
expect("pulled off, the cap is out of the valve", g.n === 15);
await mouseGlide(() => fitPt(16, 0.12), 500);
await page.mouse.up(); await step(60);
g = await shot("cap_set_down_seat_shows");
// And back in with the keys.
await until((s) => !s.settling, 2000);
await tap("Tab");
await steer(() => fitPt(16, 0.04), 5000, linedUp);
await holdSpace((s) => !s.held, 8000);
await step(40);
g = await shot("cap_back_in");
expect("the cap goes back in", g.n === 16);

// The same with the keys alone: Shift+Tab takes the cap on its seat, holding Space works it out.
await until((s) => !s.settling, 2000);
await page.keyboard.down("Shift"); await tap("Tab"); await page.keyboard.up("Shift");
expect("Shift+Tab takes the last part on its seat", (await st()).held && (await st()).held.id === 16);
await holdSpace((s) => !s.held || s.held.phase !== "engaged", 6000);
g = await shot("cap_out_by_keys");
expect("holding Space works it out of the valve", g.n === 15 && (await st()).held && (await st()).held.id === 16);
await tap("Tab"); // sets it down
await step(40);
await until((s) => !s.settling, 2000);
await tap("Tab");
await steer(() => fitPt(16, 0.04), 5000, linedUp);
await holdSpace((s) => !s.held, 8000);
await step(40);
g = await shot("cap_back_in_by_keys");
expect("and back in by keys", g.n === 16);

// A finished valve: the plug unscrews and the valve goes back to assembling.
await page.evaluate(() => { for (let i = 17; i <= 20; i++) window.__EPIPHANY__.assemblePart(i, 12.0); });
await until((s) => !s.settling, 10000); // the install animations play out first
await step(20);
g = await shot("finished");
expect("finished and ready for the dyno", g.n === 20 && g.phase === "dyno_ready");
p = await scr(await partPt(19));
await page.mouse.move(p.x, p.y); await page.mouse.down(); await step(3);
expect("a torqued bolt will not come out", !(await st()).held || (await st()).held.id !== 19);
await page.mouse.up(); await step(30);
expect("the refused click pins no spec card", (await page.evaluate(() => window.__EPIPHANY__.handsOn.inspected())) === null);
await shot("refused_click_does_nothing");
p = await scr(await partPt(20)); // its body: its seat point is down inside the port
await page.mouse.move(p.x, p.y); await step(2);
await page.mouse.down(); await step(3);
expect("the plug can be taken on its seat", (await st()).held && (await st()).held.id === 20);
for (let k = 0; k < 120 && (await game()).n === 20; k++) { await page.mouse.wheel(0, 120); await step(2); }
g = await shot("plug_backed_off");
expect("backed off its seat, the plug is out and the valve is assembling again", g.n === 19 && g.phase === "assemble");
for (let k = 0; k < 160 && (await st()).held && (await st()).held.phase === "engaged"; k++) { await page.mouse.wheel(0, 120); await step(2); }
await mouseGlide(() => fitPt(20, 0.12), 500);
await page.mouse.up(); await step(60);
g = await shot("plug_out_set_down");
await until((s) => !s.settling, 2000);
await tap("Tab");
await steer(() => fitPt(20, 0.04), 5000, linedUp);
await holdSpace((s) => !s.held, 12000);
await step(40);
g = await shot("plug_back_in");
expect("the plug goes back in and the valve is ready for the dyno again", g.n === 20 && g.phase === "dyno_ready");

console.log("checks", check.filter((c) => c[1]).length + "/" + check.length, "errors", errors.length);
errors.slice(0, 8).forEach((e) => console.log("ERR", e.slice(0, 300)));
await browser.close();
server.close();
