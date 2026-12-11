// Prologue plant proofs: node shots.mjs <baseUrl> <outDir> <space> <timeOfDay> [viewNames]
// space: plant_lot | plant_entrance; timeOfDay: night | morning (the lot only).
// Turns the prologue switch on, enters the space through the game (its scene, FP camera and post chain), places the
// player at each view with FP and saves one PNG per view. Views marked "seat" sit in the car.
import { createRequire } from "node:module";
import fs from "node:fs";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH || "/home/tim/projects/nearest-neighbors-models/node_modules/playwright");
const [base, outDir, space = "plant_lot", tod = "night", only = ""] = process.argv.slice(2);
const VIEWS = JSON.parse(fs.readFileSync(new URL("./views.json", import.meta.url), "utf8"))[space];
fs.mkdirSync(outDir, { recursive: true });
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 854 } });
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  // The prologue switch on, with the story's runtime (act1_prologue.js) stubbed out: it would mount the lot and run
  // the scene itself, and these proofs mount each space directly.
  await page.addInitScript(() => {
    try { localStorage.setItem("epiphany_dev_prologue", "1"); } catch (_) {}
    let real;
    const stub = { create: () => ({ update() {}, dispose() {}, view() {}, ownsView: () => false, cameraOverride: () => false, focusDistance: () => null, isAlive: () => true }) };
    Object.defineProperty(window, "EPIPHANY_PROLOGUE", { configurable: true, get: () => (real ? stub : undefined), set: (v) => { real = v; } });
  });
  await page.goto(base + "/index.html", { timeout: 240000 });
  // With the prologue switch on the game boots toward the prologue, not the garage title: wait for the game API
  // and let the page settle; entering a space starts the session.
  await page.waitForFunction(() => !!(window.__EPIPHANY__ && window.__EPIPHANY__.plant && window.__EPIPHANY__.getGarageGate), null, { timeout: 300000, polling: 1000 });
  await page.evaluate(() => new Promise((r) => { let k = 0; const f = () => (++k >= 60 ? r() : requestAnimationFrame(f)); requestAnimationFrame(f); }));
  const frames = (n) => page.evaluate((n) => new Promise((r) => { let k = 0; const f = () => (++k >= n ? r() : requestAnimationFrame(f)); requestAnimationFrame(f); }), n);
  const mem = () => page.evaluate(() => window.__EPIPHANY__.getWebGLMemory());
  const mounted = await page.evaluate(([s, t]) => window.__EPIPHANY__.plant.enter(s, { timeOfDay: t }).then(
    (h) => ({ ok: !!h, nodes: h ? Object.keys(h.nodes).length : 0, spawn: h && h.spawn, lighting: h && h.lighting }),
    (e) => ({ ok: false, error: String(e) })), [space, tod]);
  console.log("mounted", JSON.stringify(mounted));
  if (!mounted.ok) throw new Error("mount failed");
  for (const [name, v] of Object.entries(VIEWS)) {
    if (only && !only.split(",").includes(name)) continue;
    // "seat": the player's car seat; "perch": the eye at pos (y included) regardless of collision; else stand at pos.
    const placed = await page.evaluate((v) => (v.seat ? window.__EPIPHANY__.plant.sit()
      : v.perch ? window.__EPIPHANY__.plant.perch(v.pos[0], v.pos[1], v.pos[2], v.yaw, v.pitch || 0)
        : window.__EPIPHANY__.plant.view(v.pos[0], v.pos[2], v.yaw, v.pitch || 0)), v);
    if (!placed) console.log("could not stand at", name);
    // A view with "calls": [[method, arg], ...] calls the space handle first (setDaylight, setAndon, setLineRunning).
    if (v.calls) await page.evaluate((calls) => calls.forEach(([fn, arg]) => window.__EPIPHANY__.plant.space[fn](arg)), v.calls);
    // A view with "arrival": f waits until the night arrival has driven that fraction of its path.
    if (v.arrival !== undefined) {
      await page.waitForFunction((f) => { const a = window.__EPIPHANY__.plant.space && window.__EPIPHANY__.plant.space.arrival; return !a || a.s / a.total >= f; }, v.arrival, { timeout: 300000, polling: 100 });
    }
    // Let TAA, shadows and auto exposure settle.
    await page.evaluate(() => new Promise((r) => { let n = 0; const f = () => (++n >= 40 ? r() : requestAnimationFrame(f)); requestAnimationFrame(f); }));
    await page.screenshot({ path: `${outDir}/${space}_${tod}_${name}.png`, timeout: 120000 });
    console.log("shot", name, JSON.stringify(await page.evaluate(() => ({ calls: window.__EPIPHANY__.perf.drawCalls(), mem: window.__EPIPHANY__.getWebGLMemory && window.__EPIPHANY__.getWebGLMemory() }))));
  }
  // Teardown check (epi-perf): leave, enter again and leave again; the second exit must end where the first did.
  await page.evaluate(() => window.__EPIPHANY__.plant.exit());
  await frames(30);
  const memA = await mem();
  await page.evaluate(([s, t]) => window.__EPIPHANY__.plant.enter(s, { timeOfDay: t }), [space, tod]);
  await frames(30);
  await page.evaluate(() => window.__EPIPHANY__.plant.exit());
  await frames(30);
  const memB = await mem();
  // Leaving a space lets the game start loading the garage, so a third cycle shows whether anything is left over.
  await frames(120);
  const memB2 = await mem();
  await page.evaluate(([s, t]) => window.__EPIPHANY__.plant.enter(s, { timeOfDay: t }), [space, tod]);
  await frames(30);
  await page.evaluate(() => window.__EPIPHANY__.plant.exit());
  await frames(30);
  const memC = await mem();
  console.log("teardown", JSON.stringify({ afterFirstExit: memA, afterSecondExit: memB, settled: memB2, afterThirdExit: memC }));
  if (errors.length) console.log("page errors:", errors.slice(0, 10).join("\n"));
} finally {
  await browser.close();
}
