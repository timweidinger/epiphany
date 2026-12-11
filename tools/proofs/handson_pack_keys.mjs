// Usage: node tools/proofs/handson_pack_keys.mjs <distDir> <outDir> [port]
// Packs the tested prototype at the ship station by keyboard only, hand-packing switched on (localStorage
// epiphany_dev_handpack): Tab takes the next item, the arrows carry it over its spot, Space pushes it home, and the
// arrows fold the flaps and run the tape. Saves a screenshot after each step and checks the story steps land in order.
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

const keysDown = new Set();
async function setKey(k, on) {
  if (on && !keysDown.has(k)) { keysDown.add(k); await page.keyboard.down(k); }
  if (!on && keysDown.has(k)) { keysDown.delete(k); await page.keyboard.up(k); }
}
const kst = () => page.evaluate(() => window.__EPIPHANY__.packBench.keys());
async function steer(where, maxMs) {
  for (let t = 0; t < maxMs; t += 16) {
    const k = await kst();
    const p = await scr(await where());
    const dx = p.x - k.x, dy = p.y - k.y;
    if (Math.hypot(dx, dy) < 4) break;
    await setKey("KeyD", dx > 3); await setKey("KeyA", dx < -3);
    await setKey("KeyS", dy > 3); await setKey("KeyW", dy < -3);
    await step();
  }
  for (const k of ["KeyD", "KeyA", "KeyS", "KeyW"]) await setKey(k, false);
}
await page.evaluate(() => { const b = document.activeElement; if (b && b.blur) b.blur(); });

async function keyItem(id, storyStep) {
  expect(`${id}: is the key target`, (await page.evaluate(() => window.__EPIPHANY__.packBench.keyTarget())) === id);
  await page.keyboard.press("Tab"); await step(4);
  expect(`${id}: Tab takes it`, ((await pk()).held || {}).id === id);
  const a = await page.evaluate((id) => window.__EPIPHANY__.packBench.approach(id), id);
  await steer(() => page.evaluate(([id, a]) => window.__EPIPHANY__.packBench.fitPoint(id, a), [id, a]), 3000);
  await step(20);
  await setKey("Space", true);
  const ok = await until(async () => storyStep ? (await done()).includes(storyStep) : (await pk()).tapeOn, 4000);
  await setKey("Space", false); await step(20);
  expect(`${id}: Space pushes it home${storyStep ? ", " + storyStep + " done" : ""}`, ok);
  expect(`${id}: the hand lets go`, !(await kst()).on && !(await pk()).held);
  await shot(`${id}_keys`);
}
async function keyRun(id, valueOf) {
  expect(`${id}: is the key target`, (await page.evaluate(() => window.__EPIPHANY__.packBench.keyTarget())) === id);
  await setKey("ArrowRight", true);
  const ok = await until(async () => (await valueOf()) >= 1, 4000);
  await setKey("ArrowRight", false); await step(8);
  expect(`${id}: the arrow key finishes it`, ok);
}

await keyItem("foam_insert", "foam_in");
await keyItem("valve", "valve_boxed");
await keyItem("card", "card_in");
const flaps = ["flap_end_a", "flap_end_b", "flap_long_a", "flap_long_b"];
for (let i = 0; i < 4; i++) await keyRun(flaps[i], async () => (await pk()).flaps[i]);
await step(20);
expect("flaps_closed done", (await done()).includes("flaps_closed"));
await shot("flaps_keys");
await keyItem("tape_gun", null);
await keyRun("tape", async () => ((await done()).includes("box_taped") ? 1 : (await pk()).tape));
await step(20);
expect("box_taped done", (await done()).includes("box_taped"));
await shot("tape_keys");
await keyItem("label", "label_on");
await step(30);
const fin = await page.evaluate(() => { const E = window.__EPIPHANY__; const s = E.getState(); return { phase: s.phase, packed: s.packedPrototype, inv: E.getWorldProbe().invariants }; });
console.log(JSON.stringify(fin));
expect("label_on packs and books the courier", fin.phase === "sleep_ready" && fin.packed);
expect("no world invariant fails", fin.inv.length === 0);
await shot("packed_keys");
console.log("checks", check.filter((c) => c[1]).length + "/" + check.length, "errors", errors.length);
errors.slice(0, 8).forEach((e) => console.log("ERR", e.slice(0, 300)));
await browser.close();
server.close();
