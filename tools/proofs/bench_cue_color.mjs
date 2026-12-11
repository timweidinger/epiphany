// Usage: node tools/proofs/bench_cue_color.mjs <distDir> <outDir> [port]
// The bench cue at night and at dawn: the next part's glow at the dim and bright ends of its pulse and under the
// cursor, its mat label, and the seat outline and arrow; then frames of a part in flight after one click, to look
// for temporal anti-aliasing trails. Saves full frames and a crop around the target for each.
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
await page.waitForFunction(() => { const s = window.__EPIPHANY__.getGlbStatus(); return s.garage && s.thermolock; }, null, { timeout: 300000 });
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

const tp = () => page.evaluate(() => window.__EPIPHANY__.handsOn.targetPoint());
await page.mouse.move(640, 650);
await step(40);
async function shotAround(name, w) {
  const p = await scr(w);
  await page.screenshot({ path: path.join(outDir, name + ".png") });
  await page.screenshot({ path: path.join(outDir, name + "_crop.png"), clip: { x: Math.max(0, p.x - 200), y: Math.max(0, p.y - 140), width: 400, height: 280 } });
}
// The pulse runs once a second: 0.75 s is its bright end, 0.25 s its dim end (phase from performance.now()).
async function toPulse(frac) {
  const now = await page.evaluate(() => performance.now() / 1000);
  let wait = ((frac - (now % 1)) + 1) % 1;
  await page.clock.runFor(Math.round(wait * 1000));
  await step(1);
}
for (const tod of ["night", "dawn"]) {
  await page.evaluate((m) => window.__EPIPHANY__.setMorning(m), tod === "dawn");
  await step(30);
  // Part 2 glowing (the housing in the vise), with a seat to show.
  if ((await st()).cue.target === 1) { await page.keyboard.press("Tab"); await until((s) => !s.settling, 6000); await page.keyboard.press("Tab"); await until((s) => !s.settling, 6000); }
  await step(20);
  const w = await tp();
  await toPulse(0.25); await shotAround(`${tod}_dim`, w);
  await toPulse(0.75); await shotAround(`${tod}_bright`, w);
  const p = await scr(w);
  await page.mouse.move(p.x, p.y); await step(10); await shotAround(`${tod}_hover`, w);
  console.log(tod, JSON.stringify((await st()).cue));
  await page.mouse.move(640, 650); await step(10);
}
// One click, then frames every 2 renders while the part flies, to look for trails.
{
  const w = await tp();
  const p = await scr(w);
  await page.mouse.move(p.x, p.y); await step(2); await page.mouse.down(); await step(2); await page.mouse.up();
  await page.mouse.move(640, 650);
  for (let i = 0; i < 12; i++) { await step(3); await page.screenshot({ path: path.join(outDir, "flight_" + String(i).padStart(2, "0") + ".png") }); }
  await until((s) => !s.settling, 6000);
}
console.log("errors", errors.length);
errors.slice(0, 8).forEach((e) => console.log("ERR", e.slice(0, 300)));
await browser.close();
server.close();
