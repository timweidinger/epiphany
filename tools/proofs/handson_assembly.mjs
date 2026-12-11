// Usage: node tools/proofs/handson_assembly.mjs <distDir> <outDir> [port]
// Builds the ThermoLock-82 by hand with real pointer events on a paused clock stepped 16 ms at a time: parts 1 to 5
// with their scripted mistakes, parts 6 to 20 on the generic path, and the torque wrench on bolts 17 to 19.
// Env: FROM=n installs parts 1..n-1 through the API first; UNTIL=n stops after part n (3, or 5 and up); CAP_EVERY=n saves every
// nth frame; SNUG_EXPLODE=1 opens the exploded view with bolt 17 snug and again with the wrench on it.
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

const log = [];
let frameNo = 0;
let stepNo = 0;
let mouse = { x: 640, y: 360 };
let label = "";
const CAP_EVERY = Number(process.env.CAP_EVERY || 5);

const st = () => page.evaluate(() => window.__EPIPHANY__.handsOn.state());
const scr = (w) => page.evaluate((w) => window.__EPIPHANY__.handsOn.screenOf(w[0], w[1], w[2]), w);
const fitPt = (idx, along) => page.evaluate(([i, a]) => window.__EPIPHANY__.handsOn.fitPoint(i, a), [idx, along]);
const partPt = (idx) => page.evaluate((i) => window.__EPIPHANY__.handsOn.partCenter(i), idx);

async function capture() {
  const f = path.join(outDir, "frames", String(frameNo).padStart(4, "0") + ".jpg");
  try { await page.screenshot({ path: f, type: "jpeg", quality: 72, timeout: 120000 }); } catch (e) { console.log("skip frame", frameNo); }
  const s = await st();
  log.push({ frame: frameNo, label, mouse: { ...mouse }, held: s.held, vise: s.vise, settling: s.settling, outline: s.outline, cut: Number(s.cut.toFixed(3)), parts: Object.entries(s.parts).filter(([, v]) => v !== "rest").map(([k, v]) => k + ":" + v).join(" ") });
  fs.appendFileSync(path.join(outDir, "log.jsonl"), JSON.stringify(log[log.length - 1]) + "\n");
  frameNo++;
}

async function step(n = 1) {
  for (let i = 0; i < n; i++) {
    await page.clock.runFor(16);
    stepNo++;
    if (stepNo % CAP_EVERY === 0) await capture();
  }
}

// Moves the pointer toward a world point (re-projected every step, since the camera moves) over ms.
async function glide(worldFn, ms) {
  const n = Math.max(1, Math.round(ms / 16));
  const start = { ...mouse };
  for (let i = 1; i <= n; i++) {
    const w = typeof worldFn === "function" ? await worldFn() : worldFn;
    const t = await scr(w);
    const u = i / n;
    const e = u * u * (3 - 2 * u);
    mouse = { x: start.x + (t.x - start.x) * e, y: start.y + (t.y - start.y) * e };
    // Once past the halfway point, track the target directly so a moving camera does not leave the hand behind.
    await page.mouse.move(mouse.x, mouse.y);
    await step();
  }
}

async function hold(ms) { await step(Math.round(ms / 16)); }

async function until(pred, maxMs) {
  for (let t = 0; t < maxMs; t += 16) {
    if (pred(await st())) return true;
    await step();
  }
  return false;
}

// Screen direction perpendicular to a fit's axis (the way to roll the part between the fingers).
async function perpDir(idx) {
  const a = await scr(await fitPt(idx, 0));
  const b = await scr(await fitPt(idx, 0.05));
  const dx = b.x - a.x, dy = b.y - a.y;
  const l = Math.hypot(dx, dy) || 1;
  return { x: -dy / l, y: dx / l };
}

// Rolls the part between the fingers: drags across its axis, and every 90 px lets go and takes a new grip
// (a back stroke with the button down would turn it back).
async function roll(idx, sign, ms, pxPerStep = 7, pushPx = 0) {
  const n = Math.round(ms / 16);
  const p = await perpDir(idx);
  const ax = { x: p.y, y: -p.x }; // screen direction of the axis, outward from the hole
  let origin = { ...mouse };
  let pushed = 0;
  let off = 0;
  for (let i = 0; i < n; i++) {
    off += sign * pxPerStep;
    if (Math.abs(off) > 90) {
      await page.mouse.up();
      await step();
      if (!(await st()).held && (await st()).parts[idx] === "seated") return; // home: nothing left to turn
      off = 0;
      origin = await scr(await partPt(idx));
      mouse = { ...origin };
      await page.mouse.move(mouse.x, mouse.y);
      await page.mouse.down();
      await step();
    }
    if (i % 6 === 0 && !(await st()).held) { await page.mouse.up(); return; } // it seated under the hand
    pushed -= pushPx;
    mouse = { x: origin.x + p.x * off + ax.x * pushed, y: origin.y + p.y * off + ax.y * pushed };
    await page.mouse.move(mouse.x, mouse.y);
    await step();
  }
}

async function turnUntil(idx, pred, maxMs, sign0, fixed) {
  let sign = sign0 || 1;
  const s0 = await st();
  await roll(idx, sign, 200);
  const s1 = await st();
  if (!fixed)
  if (s0.held && s1.held && s1.held.spin !== null && s0.held.spin !== null && s1.held.spin >= s0.held.spin - 1e-6 && !(s1.held.seated)) sign = -sign;
  for (let t = 0; t < maxMs; t += 200) {
    if (pred(await st())) return sign;
    if (!(await st()).held) break; // seated or let go: stop turning
    await roll(idx, sign, 200);
  }
  return sign;
}

async function grabPart(idx) {
  // The last part settles before the next can be taken up (the game refuses the pick until then).
  await until((s) => !s.settling, 3000);
  const c = await partPt(idx);
  await glide(c, 350);
  await page.mouse.down();
  await step(2);
}

const kins = { 1: 0.05, 2: 0.097, 3: 0.03, 4: 0.03, 5: 0.097 };
const marks = [];
const mark = (m) => { label = m; marks.push({ frame: frameNo, label: m }); console.log(frameNo, m); };

await capture();
const UNTIL = Number(process.env.UNTIL || 20);
const FROM = Number(process.env.FROM || (process.env.FROM_P2 ? 2 : 1));
if (FROM > 1) {
  await page.evaluate((n) => { for (let i = 1; i < n; i++) window.__EPIPHANY__.assemblePart(i, 12.0); window.__EPIPHANY__.handsOn.setVise(1); }, FROM);
  await hold(2500);
} else {
mark("p1 housing: pick up");
await grabPart(1);
await glide(async () => fitPt(1, 0.09), 900);
mark("p1 housing: lower into the vise");
await glide(async () => fitPt(1, -0.01), 700);
await until((s) => s.parts[1] === "seated", 1500);
await page.mouse.up();
await hold(250);

mark("vise: clamp");
await hold(1600); // let the camera ease back out before aiming
const handlePx = async () => scr(await page.evaluate(() => window.__EPIPHANY__.handsOn.viseHandle()));
{
  let sign = 1;
  for (let k = 0; k < 16; k++) {
    const o = await handlePx();
    await glide(await page.evaluate(() => window.__EPIPHANY__.handsOn.viseHandle()), k === 0 ? 400 : 120);
    await page.mouse.down(); await step();
    const before = (await st()).vise;
    for (let i = 0; i < 12; i++) { mouse = { x: o.x + sign * 7 * (i + 1), y: o.y }; await page.mouse.move(mouse.x, mouse.y); await step(); }
    await page.mouse.up(); await step();
    const after = (await st()).vise;
    if (after >= 0.999) break;
    if (after <= before + 1e-4) sign = -sign;
  }
}
await hold(300);

}
if (FROM <= 2) {
mark("p2 bushing: pick up");
await grabPart(2);
await glide(async () => fitPt(2, kins[2] + 0.03), 900);
mark("p2 bushing: line up");
await glide(async () => fitPt(2, kins[2] - 0.004), 450);
await hold(250);
mark("p2 bushing: press in");
await glide(async () => fitPt(2, -0.09), 900);
await until((s) => s.parts[2] === "seated", 4000);
await page.mouse.up();
await hold(300);

mark("p3 fitting: pick up (lies reversed)");
await grabPart(3);
await glide(async () => fitPt(3, kins[3] + 0.03), 900);
mark("p3 fitting: wrong end first, stops at the port");
await glide(async () => fitPt(3, 0.0), 450);
await hold(400);
mark("p3 fitting: pull back, turn it round");
await glide(async () => fitPt(3, kins[3] + 0.09), 450);
await page.keyboard.press("r");
await hold(500);
mark("p3 fitting: start the thread square");
await glide(async () => fitPt(3, kins[3] - 0.002), 500);
await glide(async () => fitPt(3, -0.03), 500);
await hold(600);
await turnUntil(3, (s) => s.parts[3] === "seated" || (s.held && s.held.seated), 5000);
await page.mouse.up();
await hold(300);

if (UNTIL >= 4) {
mark("p4 fitting: rushed start");
await grabPart(4);
await glide(async () => fitPt(4, kins[4] + 0.03), 700);
await glide(async () => fitPt(4, kins[4] - 0.002), 200);
// Shoves it at the port and turns at the same time, as someone in a hurry would.
let sign4 = 1;
{
  const s0 = await st();
  await roll(4, sign4, 450, 7, 2.5);
  const s1 = await st();
  if (s1.held && s0.held && !s1.held.cross && s1.held.spin >= s0.held.spin - 1e-6) sign4 = -1;
  if (!(s1.held && s1.held.cross)) await roll(4, sign4, 450, 7, 2.5);
}
const crossed = (await st()).held && (await st()).held.cross;
console.log("p4 crossed", crossed);
if (crossed) {
  mark("p4 fitting: cross-threaded, binds");
  await roll(4, sign4, 700);
  mark("p4 fitting: back it out");
  await turnUntil(4, (s) => s.held && !s.held.cross && s.held.spin >= 6.28, 3000, -sign4, true);
  await hold(700);
}
mark("p4 fitting: square, runs down");
await turnUntil(4, (s) => s.parts[4] === "seated" || (s.held && s.held.seated), 5000, sign4, true);
await page.mouse.up();
await hold(300);

mark("p5 wax cup: pick up (lies reversed), turn it round in the hand");
await grabPart(5);
await glide(async () => fitPt(5, kins[5] + 0.08), 500);
await page.keyboard.press("r");
await hold(450);
mark("p5 wax cup: line up and slide in");
await glide(async () => fitPt(5, kins[5] + 0.02), 500);
await glide(async () => fitPt(5, -0.09), 1100);
await until((s) => s.parts[5] === "seated", 2500);
await page.mouse.up();
await hold(1500);
}
}

// Parts 6 to 20: pick up, carry to the hole, line up, then push home (insert) or push and turn (thread).
async function genericPart(idx) {
  const k = await page.evaluate((i) => window.__EPIPHANY__.handsOn.kin(i), idx);
  const flipped = await page.evaluate((i) => window.EPIPHANY_VERBS.TRAY_FLIPPED.includes(i), idx);
  const def = await page.evaluate((i) => window.EPIPHANY_VERBS.THERMOLOCK_VERBS[i], idx);
  mark(`p${idx}: pick up${flipped ? " (lies reversed), turn it round" : ""}, carry to its hole`);
  await grabPart(idx);
  if (flipped) {
    await glide(async () => fitPt(idx, k.approach + 0.08), 500);
    await page.keyboard.press("r");
    await hold(450);
  }
  await glide(async () => fitPt(idx, k.approach + 0.03), 800);
  mark(`p${idx}: line up and ${k.verb === "thread" ? "start the thread" : "push home"}`);
  await glide(async () => fitPt(idx, k.approach - 0.002), 400);
  await hold(250);
  if (k.verb === "thread") {
    await glide(async () => fitPt(idx, -0.03), 400);
    await hold(300);
    await turnUntil(idx, (s) => s.parts[idx] === "seated" || (s.held && s.held.seated), 9000);
  } else {
    if (def.spring) {
      mark(`p${idx}: press against the springs, ease off: it rides back`);
      await glide(async () => fitPt(idx, -0.03), 500);
      await hold(1500);
      const inAt = (await st()).held.along;
      // Let up to where the cap is now: the hand stops pushing but stays put.
      await glide(async () => fitPt(idx, inAt), 150);
      await hold(1200);
      console.log(`p${idx} spring: pushed to ${inAt.toFixed(4)}, rode back to ${(await st()).held.along.toFixed(4)}`);
      mark(`p${idx}: keep pushing until it seats`);
    } else if (k.verb === "press") mark(`p${idx}: press in${def.snap ? ", it snaps into its groove" : ""}`);
    await glide(async () => fitPt(idx, -0.09), 1000);
    await until((s) => s.parts[idx] === "seated", 4000);
  }
  await page.mouse.up();
  await hold(300);
  const s = await st();
  if (s.parts[idx] !== "seated") console.log(`p${idx} NOT SEATED`, JSON.stringify(s.held), s.parts[idx]);
}

const wr = () => page.evaluate(() => window.__EPIPHANY__.handsOn.wrench());
// Flange bolt: the wrench comes off the bench onto the bolt head, then the handle is pulled round to the click.
async function explodeCheck(tag) {
  // The snug bolt (and the wrench on it) belong to the assembly: they open out with the exploded view.
  mark(`p17: exploded view ${tag}`);
  await page.evaluate(() => window.__EPIPHANY__.setExploded(true, false));
  await hold(1400);
  await page.screenshot({ path: path.join(outDir, `exploded_${tag}.png`), timeout: 120000 }).catch(() => {});
  await page.evaluate(() => window.__EPIPHANY__.setExploded(false, false));
  await hold(1400);
}

async function torqueBolt(idx) {
  if (process.env.SNUG_EXPLODE && idx === 17) await explodeCheck("snug");
  mark(`p${idx}: torque wrench onto the bolt head`);
  await glide((await wr()).center, 450);
  await page.mouse.down();
  await step(2);
  await glide(async () => fitPt("wrench", 0.06), 900);
  await glide(async () => fitPt("wrench", 0.0), 600);
  await until((s) => (s.parts.wrench === "seated"), 2000);
  await page.mouse.up();
  await hold(400);
  mark(`p${idx}: pull the handle round to the click at 12 Nm`);
  let sign = 1;
  for (let k = 0; k < 24; k++) {
    const w = await wr();
    if (!w.on) break;
    const o = await scr(w.grip);
    await glide(w.grip, k === 0 ? 400 : 120);
    const pickBefore = await page.evaluate(([x, y]) => window.__EPIPHANY__.handsOn.pickAt(x, y), [o.x, o.y]);
    await page.mouse.down(); await step();
    const before = (await wr()).nm;
    // Pull the grip the way it moves on screen when the handle turns tighter.
    const pl = Math.hypot(w.pull[0], w.pull[1]) || 1;
    const p = { x: w.pull[0] / pl, y: w.pull[1] / pl };
    // The hand follows the handle round: each step goes the way the grip moves on screen right now.
    mouse = { ...o };
    for (let i = 0; i < 14; i++) {
      const wn = await wr();
      if (!wn.on) break;
      const l = Math.hypot(wn.pull[0], wn.pull[1]) || 1;
      mouse = { x: mouse.x + sign * (wn.pull[0] / l) * 6, y: mouse.y + sign * (wn.pull[1] / l) * 6 };
      await page.mouse.move(mouse.x, mouse.y);
      await step();
      if (process.env.DEBUG_KNOB && i === 7) console.log("  mid", JSON.stringify((await st()).knob), JSON.stringify(mouse), JSON.stringify(await page.evaluate(() => window.__EPIPHANY__.handsOn.state().focus)));
    }
    await page.mouse.up(); await step();
    const after = await wr();
    if (!after.on) break;
    console.log("stroke", k, "sign", sign, "nm", before.toFixed(2), "->", after.nm.toFixed(2), "pull", after.pull.map((v) => v.toFixed(1)).join(","), "pick", JSON.stringify(pickBefore), "state", JSON.stringify((await st()).held), JSON.stringify(await page.evaluate(() => window.__EPIPHANY__.getState().explodedView)));
    if (process.env.SNUG_EXPLODE && idx === 17 && k === 0) await explodeCheck("wrench_on");
    if (after.nm <= before + 1e-4) sign = -sign;
  }
  await hold(500);
}

for (let idx = Math.max(6, FROM); idx <= UNTIL; idx++) {
  await genericPart(idx);
  if ((await st()).parts[idx] !== "seated") break;
  if (idx >= 17 && idx <= 19) await torqueBolt(idx);
}

mark("end");
await capture();

const final = await page.evaluate(() => ({ installed: window.__EPIPHANY__.getState().installedParts, hands: window.__EPIPHANY__.handsOn.state() }));
fs.writeFileSync(path.join(outDir, "log.json"), JSON.stringify({ marks, final, errors, log }, null, 1));
console.log("installed", final.installed.join(","), "errors", errors.length);
errors.slice(0, 8).forEach((e) => console.log("ERR", e.slice(0, 300)));
await browser.close();
server.close();
