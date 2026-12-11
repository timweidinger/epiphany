// Usage: node tools/proofs/handson_oneclick.mjs <distDir> <outDir> [port] [click|e|tab]
// Builds the ThermoLock-82 one action per step, on a paused clock stepped 16 ms at a time: each step is a single
// click on what glows (mode click), or a single E or Tab press (no mouse event at all). Checks every one of the
// 20 parts, the vise and the three bolt wrench pulls lands, in order, and that a click on a later part is refused.
// Env: CAP_EVERY=n saves every nth frame.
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

const MODE = process.argv[5] || "click";
const check = [];
const expect = (name, ok) => { check.push([name, ok]); if (!ok) console.log("FAIL", name); };
const tp = () => page.evaluate(() => window.__EPIPHANY__.handsOn.targetPoint());
await page.evaluate(() => { const b = document.activeElement; if (b && b.blur) b.blur(); });
await page.mouse.move(640, 600);
await step(40);

// A click on a part that comes later is refused ("Later"), and nothing is picked up.
{
  const p = await scr(await page.evaluate(() => window.__EPIPHANY__.handsOn.partCenter(12)));
  await page.mouse.move(p.x, p.y); await step(2); await page.mouse.down(); await step(2); await page.mouse.up(); await step(20);
  const s = await st();
  expect("a click on part 12 first is refused", !s.held && (await page.evaluate(() => window.__EPIPHANY__.getState().installedParts.length)) === 0 && (await page.evaluate(() => { const n = document.getElementById("benchNudge"); return !!n && n.textContent.indexOf("Later") !== -1; })));
  await page.mouse.move(640, 600); await step(60);
}

let actions = 0;
const seq = [];
for (let n = 0; n < 40; n++) {
  const s0 = await st();
  const t = s0.cue.target;
  if (t === null) break;
  if (s0.settling) { await until((s) => !s.settling, 6000); continue; }
  seq.push(t);
  mark(`step ${seq.length}: ${t}`);
  if (MODE === "click") {
    const p = await scr(await tp());
    await page.mouse.move(p.x, p.y); await step(2);
    await page.mouse.down(); await step(3); await page.mouse.up();
  } else {
    await page.keyboard.press(MODE === "e" ? "KeyE" : "Tab");
  }
  actions++;
  await step(4);
  const started = (await st()).settling;
  expect(`${t}: one ${MODE} starts the step`, started);
  if (MODE === "click") await page.mouse.move(640, 600);
  const ok = await until((s) => !s.settling, 8000);
  const s1 = await st();
  expect(`${t}: the step finishes and the next thing glows`, ok && s1.cue.target !== t && !s1.held);
  if (typeof t === "number" || t === "wrench") await capture();
}
const fin = await page.evaluate(() => { const s = window.__EPIPHANY__.getState(); return { n: s.installedParts.length, order: s.installedParts.join(","), cam: window.__EPIPHANY__.getCameraMode ? window.__EPIPHANY__.getCameraMode() : null, inv: window.__EPIPHANY__.getWorldProbe().invariants }; });
console.log("sequence", seq.join(" "));
console.log(JSON.stringify(fin));
expect("all 20 parts installed in order", fin.n === 20 && fin.order === Array.from({ length: 20 }, (_, i) => i + 1).join(","));
expect("one action per step: 20 parts + vise + 3 wrench pulls = 24", actions === 24 && seq.filter((x) => x === "wrench").length === 3 && seq.includes("vise"));
expect("no world invariant fails", fin.inv.length === 0);
await page.screenshot({ path: path.join(outDir, "final.png") });
console.log("checks", check.filter((c) => c[1]).length + "/" + check.length, "actions", actions, "errors", errors.length);
errors.slice(0, 8).forEach((e) => console.log("ERR", e.slice(0, 300)));
fs.writeFileSync(path.join(outDir, "marks.json"), JSON.stringify(marks));
await browser.close();
server.close();
