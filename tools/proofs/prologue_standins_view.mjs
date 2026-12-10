// Proof for the prologue's stand-in spaces (prologue_standins.js): mounts each space into the running game's
// scene, looks from its spawn point with the debug camera, and writes standin_<space>.png. Prints each space's
// anchor names and checks that dispose() takes the space back out of the scene.
// Usage: PLAYWRIGHT_PATH=<playwright module dir> node tools/proofs/prologue_standins_view.mjs <baseUrl> <outDir>
//   Serve a fresh dist/ first (bash build.sh) on a port you have checked is yours: other agents run servers
//   on nearby ports, and a shared port silently tests their build.
import { createRequire } from "node:module";
import path from "node:path";
import fs from "node:fs";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH);
const BASE = process.argv[2], OUT = process.argv[3];
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
const page = await (await browser.newContext({ viewport: { width: 1280, height: 720 } })).newPage();
const errs = [];
page.on("pageerror", (e) => errs.push(e.message));
page.on("console", (m) => { if (m.type() === "error") errs.push(m.text()); });
await page.goto(BASE, { waitUntil: "load", timeout: 180000 });
await page.waitForFunction(() => !!window.__EPIPHANY__, null, { timeout: 180000 });
await page.evaluate(() => window.__EPIPHANY__.startNew());
await page.waitForFunction(() => window.__EPIPHANY__.getWorldProbe().scene.glbGarageLoaded, null, { timeout: 90000 }).catch(() => {});
// The loading screen closes after the first frames render, and headless Chromium renders only when asked.
const loadStart = Date.now();
while (Date.now() - loadStart < 120000) {
  const loading = await page.evaluate(() => { const el = document.getElementById("epiLoadScreen"); return !!el && el.offsetParent !== null && getComputedStyle(el).opacity !== "0"; });
  if (!loading) break;
  await page.screenshot({ path: path.join(OUT, "standin_loading.png") });
}
for (let i = 0; i < 15; i++) await page.screenshot({ path: path.join(OUT, "standin_loading.png") }); // let its fade finish
fs.rmSync(path.join(OUT, "standin_loading.png"), { force: true });
for (const id of ["plant_lot", "plant_entrance", "plant_floor"]) {
  const r = await page.evaluate((id) => {
    const E = window.__EPIPHANY__, S = window.EPIPHANY_PROLOGUE_STANDINS, g = E.getScene();
    const m = S.mount(id, { THREE: g.THREE, scene: g.scene });
    window.__standin = m;
    const sp = m.spawn, eye = 1.62;
    E.setCustomCamera(sp.x, eye, sp.z, sp.x - Math.sin(sp.yaw) * 5, eye + Math.tan(sp.pitch) * 5, sp.z - Math.cos(sp.yaw) * 5);
    return { names: Object.keys(m.nodes), spawn: sp, cells: m.collision.cols * m.collision.rows };
  }, id);
  for (let i = 0; i < 4; i++) await page.screenshot({ path: path.join(OUT, "standin_" + id + ".png") });
  const removed = await page.evaluate((id) => {
    window.__standin.dispose();
    return !window.__EPIPHANY__.getScene().scene.getObjectByName(id);
  }, id);
  console.log(id, JSON.stringify({ spawn: r.spawn, cells: r.cells, removedOnDispose: removed }), "\n  " + r.names.join(" "));
}
console.log("errors", JSON.stringify(errs));
await browser.close();
