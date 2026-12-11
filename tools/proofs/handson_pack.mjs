// Usage: node tools/proofs/handson_pack.mjs <distDir> <outDir> [port]
// Packs the tested prototype by hand at the ship station with real pointer drags, hand-packing switched on
// (localStorage epiphany_dev_handpack): foam, valve, card, the four flaps, the tape run and the label. Saves a
// screenshot before and after each step and checks each story step lands in order.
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
await page.addInitScript(() => { try { if (!sessionStorage.getItem("pack_init")) { localStorage.clear(); localStorage.setItem("epiphany_dev_prologue", "0"); sessionStorage.setItem("pack_init", "1"); } localStorage.setItem("epiphany_dev_handpack", "1"); } catch (e) {} });
await page.goto(`http://localhost:${port}/index.html`, { timeout: 240000 });
await page.waitForFunction(() => !!window.__EPIPHANY__, null, { timeout: 90000 });
await page.evaluate(() => window.__EPIPHANY__.startNew());
await page.waitForFunction(() => { const s = window.__EPIPHANY__.getGlbStatus(); return s.garage && s.thermolock; }, null, { timeout: 180000 });
// startNew() asks for pointer lock in first person; it can land after the switch to the bench, so let go of it here.
await page.evaluate(() => { if (document.pointerLockElement) document.exitPointerLock(); });
await page.waitForTimeout(5000);
await page.clock.install();
await page.clock.pauseAt(Date.now() + 2000);
await page.clock.runFor(600);
let stepNo = 0;
async function step(n = 1) { for (let i = 0; i < n; i++) { await page.clock.runFor(16); stepNo++; } }
const pk = () => page.evaluate(() => window.__EPIPHANY__.packBench.state());
const scr = (w) => page.evaluate((w) => window.__EPIPHANY__.handsOn.screenOf(w[0], w[1], w[2]), w);
const done = () => page.evaluate(() => { const a = window.__EPIPHANY__.getState().act1; return a ? Object.keys(a.done).filter((k) => a.done[k]) : []; });
async function until(pred, maxMs) { for (let t = 0; t < maxMs; t += 16) { if (await pred()) return true; await step(); } return false; }
let shotNo = 0;
async function shot(name) { await step(6); await page.screenshot({ path: path.join(outDir, String(++shotNo).padStart(2, "0") + "_" + name + ".png") }); }
const check = [];
const expect = (name, ok) => { check.push([name, ok]); console.log(ok ? "PASS" : "FAIL", name); };
let mouse = { x: 640, y: 360 };
const moveTo = async (x, y) => { mouse = { x, y }; await page.mouse.move(x, y); };
// Moves the pointer toward a world point over ms, one small step a frame (re-aimed each frame: the target can move).
async function glide(w, ms) {
  const n = Math.max(1, Math.round(ms / 16));
  const start = { ...mouse };
  for (let i = 1; i <= n; i++) {
    const p = await scr(typeof w === "function" ? await w() : w);
    const u = i / n, e = u * u * (3 - 2 * u);
    await moveTo(start.x + (p.x - start.x) * e, start.y + (p.y - start.y) * e);
    await step();
  }
}

// The story at "tested": every beat before packing done (but the parts order, which needs a shipment record), the valve built and passed on the dyno, the box fetched.
await page.evaluate(() => {
  const SIM = window.EPIPHANY_SIM, E = window.__EPIPHANY__, story = window.EPIPHANY_ACT1_STORY;
  let s = SIM.startDiscovery(SIM.createInitialState()).state;
  story.STEPS.forEach((st) => { if (SIM.ACT1_PACK_STEPS.indexOf(st.id) === -1 && st.id !== "box_fetched" && st.id !== SIM.ACT1_STEP_ORDER_PARTS) { s.act1.done[st.id] = true; s.act1.order.push(st.id); } });
  s.act1.done[SIM.ACT1_STEP_BOX_OPENED] = true;
  for (let i = 1; i <= 20; i++) s = SIM.installPart(s, i, 12.0).state;
  s = SIM.mountOnDyno(s).state;
  s = SIM.completeDynoNow(s).state;
  const r = SIM.act1Advance(s, "box_fetched");
  if (!r.ok) throw new Error("box_fetched: " + r.reason);
  E.setStateForTest(r.state);
  E.setCameraMode("ship");
});
await step(200);
expect("the packing bench is live at the ship station", await page.evaluate(() => window.__EPIPHANY__.packBench.live()));
expect("the Pack button is hidden", await page.evaluate(() => document.getElementById("btnPackShip").classList.contains("hidden")));

async function placeItem(id, storyStep) {
  const a = await page.evaluate((id) => window.__EPIPHANY__.packBench.approach(id), id);
  await shot(`${id}_before`);
  const c = await scr(await page.evaluate((id) => window.__EPIPHANY__.packBench.itemCenter(id), id));
  await moveTo(c.x, c.y); await step(2); await page.mouse.down(); await step(3);
  expect(`${id}: picked up`, (await pk()).held && (await pk()).held.id === id);
  await glide(() => page.evaluate(([id, a]) => window.__EPIPHANY__.packBench.fitPoint(id, a + 0.03), [id, a]), 700);
  await glide(() => page.evaluate(([id, a]) => window.__EPIPHANY__.packBench.fitPoint(id, a - 0.005), [id, a]), 300);
  await step(10);
  if (process.env.DEBUG_PACK) console.log(id, "over seat", JSON.stringify((await pk()).held), JSON.stringify(await page.evaluate(([id, a]) => window.__EPIPHANY__.packBench.fitPoint(id, a), [id, a])));
  await glide(() => page.evaluate((id) => window.__EPIPHANY__.packBench.fitPoint(id, -0.03), id), 1200);
  if (process.env.DEBUG_PACK) {
    const sA = await scr(await page.evaluate(([id, a]) => window.__EPIPHANY__.packBench.fitPoint(id, a), [id, a]));
    const s0 = await scr(await page.evaluate((id) => window.__EPIPHANY__.packBench.fitPoint(id, 0), id));
    console.log(id, "pushed", JSON.stringify((await pk()).held), "approach->seat px", Math.hypot(sA.x - s0.x, sA.y - s0.y).toFixed(1));
    for (let k = 0; k < 6; k++) { const m = await scr(await page.evaluate((id) => window.__EPIPHANY__.packBench.fitPoint(id, -0.02), id)); await page.mouse.move(m.x, m.y + 30 * (k + 1)); await step(8); console.log(" +", 30 * (k + 1), "px:", (await pk()).held && (await pk()).held.along.toFixed(4)); }
  }
  const ok = await until(async () => storyStep ? (await done()).includes(storyStep) : (await pk()).tapeOn, 3000);
  await page.mouse.up(); await step(20);
  expect(`${id}: seated${storyStep ? ", " + storyStep + " done" : ""}`, ok);
  await shot(`${id}_after`);
}
// Drags a lever or slide along its raise direction in strokes until its value reaches 1.
async function pull(id, valueOf, maxStrokes = 40) {
  for (let k = 0; k < maxStrokes && (await valueOf()) < 1; k++) {
    const p = await scr(await page.evaluate((id) => window.__EPIPHANY__.packBench.knobPoint(id), id));
    const dir = await page.evaluate((id) => window.__EPIPHANY__.packBench.knobDragDir(id), id);
    await moveTo(p.x, p.y); await step(2); await page.mouse.down(); await step(2);
    for (let i = 1; i <= 12 && (await valueOf()) < 1; i++) { await moveTo(p.x + dir.x * 10 * i, p.y + dir.y * 10 * i); await step(); }
    await page.mouse.up(); await step(4);
  }
  return (await valueOf()) >= 1;
}

await placeItem("foam_insert", "foam_in");
await placeItem("valve", "valve_boxed");
await placeItem("card", "card_in");
await shot("flaps_before");
const flaps = ["flap_end_a", "flap_end_b", "flap_long_a", "flap_long_b"];
for (let i = 0; i < 4; i++) {
  expect(`${flaps[i]} folds shut`, await pull(flaps[i], async () => (await pk()).flaps[i]));
  if (i === 1) await shot("end_flaps_closed");
}
await step(20);
expect("flaps_closed done", (await done()).includes("flaps_closed"));
await shot("flaps_after");
await placeItem("tape_gun", null);
expect("the tape runs along the seam", await pull("tape", async () => (await pk()).tape >= 1 || (await done()).includes("box_taped") ? 1 : (await pk()).tape, 60));
await step(20);
expect("box_taped done", (await done()).includes("box_taped"));
await shot("tape_after");
await placeItem("label", "label_on");
await step(30);
const fin = await page.evaluate(() => { const E = window.__EPIPHANY__; const s = E.getState(); return { phase: s.phase, packed: s.packedPrototype, active: !!window.EPIPHANY_PACK_BENCH_ACTIVE, stage: E.getWorldProbe().expected.prototypeStage, inv: E.getWorldProbe().invariants }; });
console.log(JSON.stringify(fin));
expect("label_on packs and books the courier", fin.phase === "sleep_ready" && fin.packed);
expect("no world invariant fails", fin.inv.length === 0);
await shot("packed");
console.log("checks", check.filter((c) => c[1]).length + "/" + check.length, "errors", errors.length);
errors.slice(0, 8).forEach((e) => console.log("ERR", e.slice(0, 300)));
await browser.close();
server.close();
