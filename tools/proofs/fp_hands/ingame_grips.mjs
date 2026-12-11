// Usage: node tools/proofs/fp_hands/ingame_grips.mjs <distDir> <outDir> [port]
// In-engine look at the first-person hands on the one-click bench, with localStorage epiphany_dev_hands = "1"
// (and epiphany_dev_prologue = "0") set before the page loads. First drags part 1 by hand and saves frames mid-drag,
// then clicks through all 24 one-click steps (20 parts, the vise, 3 wrench pulls) on a paused clock, saving two
// frames during each step plus a close-up around what the step works on. log.jsonl records, per frame, what the
// bench holds (held, knob) and whether the hands are drawn.
import { createRequire } from "node:module";
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
const require = createRequire("/home/tim/projects/nearest-neighbors-models/node_modules/");
const { chromium } = require("playwright");

const [distDir, outDir, portArg] = process.argv.slice(2);
const port = Number(portArg || 28461);
fs.rmSync(outDir, { recursive: true, force: true });
fs.mkdirSync(outDir, { recursive: true });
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
const W = 1280, H = 720;
const page = await browser.newPage({ viewport: { width: W, height: H } });
page.setDefaultTimeout(180000);
const errors = [];
page.on("pageerror", (e) => errors.push("PAGEERROR " + e.message));
await page.addInitScript(() => {
  try { localStorage.setItem("epiphany_dev_prologue", "0"); localStorage.setItem("epiphany_dev_hands", "1"); } catch (e) {}
});
await page.goto(`http://localhost:${port}/index.html`, { timeout: 240000 });
await page.waitForFunction(() => !!window.__EPIPHANY__, null, { timeout: 90000 });
await page.evaluate(() => {
  try { localStorage.clear(); localStorage.setItem("epiphany_dev_prologue", "0"); localStorage.setItem("epiphany_dev_hands", "1"); } catch (e) {}
  window.__EPIPHANY__.startNew(); window.__EPIPHANY__.setCameraMode("workbench");
});
await page.waitForFunction(() => { const s = window.__EPIPHANY__.getGlbStatus(); return s.garage && s.thermolock; }, null, { timeout: 300000 });
await page.waitForFunction(() => window.__EPIPHANY__.findObjects("^fp_hands_mesh$").length > 0, null, { timeout: 300000 });
await page.evaluate(() => { if (document.pointerLockElement) document.exitPointerLock(); });
await page.waitForTimeout(5000);
await page.clock.install();
await page.clock.pauseAt(Date.now() + 2000);
await page.clock.runFor(600);

const st = () => page.evaluate(() => window.__EPIPHANY__.handsOn.state());
const scr = (w) => page.evaluate((w) => window.__EPIPHANY__.handsOn.screenOf(w[0], w[1], w[2]), w);
const tp = () => page.evaluate(() => window.__EPIPHANY__.handsOn.targetPoint());
const handsShown = () => page.evaluate(() => window.__EPIPHANY__.findObjects("^fp_hands_mesh$").some((o) => o.shown));
const step = async (n = 1) => { for (let i = 0; i < n; i++) await page.clock.runFor(16); };
let frameNo = 0;
async function shot(name, focus) {
  const base = path.join(outDir, String(frameNo).padStart(3, "0") + "_" + name);
  await page.screenshot({ path: base + ".jpg", type: "jpeg", quality: 80, timeout: 120000 });
  if (focus) {
    const cw = 520, ch = 390;
    const x = Math.max(0, Math.min(W - cw, focus.x - cw / 2)), y = Math.max(0, Math.min(H - ch, focus.y - ch / 2));
    await page.screenshot({ path: base + "_close.jpg", type: "jpeg", quality: 85, clip: { x, y, width: cw, height: ch }, timeout: 120000 });
  }
  const s = await st();
  fs.appendFileSync(path.join(outDir, "log.jsonl"), JSON.stringify({ frame: frameNo, name, held: s.held, knob: s.knob, settling: s.settling, target: s.cue.target, hands: await handsShown() }) + "\n");
  frameNo++;
}

await page.evaluate(() => { const b = document.activeElement; if (b && b.blur) b.blur(); });
await page.mouse.move(640, 600);
await step(40);

// Part 1 dragged by hand: press on it, move the mouse a little at a time, save frames while it is carried.
{
  const p = await scr(await page.evaluate(() => window.__EPIPHANY__.handsOn.partCenter(1)));
  await page.mouse.move(p.x, p.y); await step(2); await page.mouse.down(); await step(6);
  for (let i = 1; i <= 3; i++) {
    await page.mouse.move(p.x - 30 * i, p.y - 25 * i, { steps: 4 }); await step(10);
    await shot("drag_part1_" + i, { x: p.x - 30 * i, y: p.y - 25 * i });
  }
  await page.mouse.up(); await step(4);
  await page.mouse.move(640, 600);
  for (let t = 0; t < 8000 && (await st()).settling; t += 16) await step();
  await step(30);
}

let n = 0;
for (; n < 40; n++) {
  const s0 = await st();
  const t = s0.cue.target;
  if (t === null) break;
  if (s0.settling) { for (let k = 0; k < 500 && (await st()).settling; k++) await step(); continue; }
  const focus = await scr(await tp());
  await page.mouse.move(focus.x, focus.y); await step(2);
  await page.mouse.down(); await step(3); await page.mouse.up();
  await page.mouse.move(640, 600);
  await step(8); await shot(`step${String(n + 1).padStart(2, "0")}_${t}_a`, focus);
  await step(17); await shot(`step${String(n + 1).padStart(2, "0")}_${t}_b`, focus);
  for (let k = 0; k < 500 && (await st()).settling; k++) await step();
}
const fin = await page.evaluate(() => window.__EPIPHANY__.getState().installedParts.length);
console.log(JSON.stringify({ steps: n, installed: fin, frames: frameNo, pageErrors: errors.length, errors: errors.slice(0, 3) }));
await browser.close();
server.close();
