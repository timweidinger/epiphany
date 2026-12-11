// First-person hands in the running game: close-ups at the garage bench and in the plant lot, at night and at dawn,
// with the hands dev switch on (localStorage epiphany_dev_hands = "1", set before page load).
//
//   bash build.sh && node tools/proofs/fp_hands/ingame.mjs dist /path/to/out
//
// The bench shots run with epiphany_dev_prologue = "0" (a new game opens in the garage); the lot shots run with it
// at "1" (the prologue on), both set before page load. Writes <out>/hands_{bench,lot}_{night,dawn}.png.
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { serve, frames, HIDE_CSS } from "../clarity_lib.mjs";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH || "/home/tim/projects/nearest-neighbors-models/node_modules/playwright");
const [dist, out] = process.argv.slice(2);
fs.mkdirSync(out, { recursive: true });
const { server, port } = await serve(path.resolve(dist));
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });

async function open(prologue) {
  const page = await (await browser.newContext({ viewport: { width: 1280, height: 720 } })).newPage();
  await page.addInitScript((p) => {
    localStorage.setItem("epiphany_dev_hands", "1");
    localStorage.setItem("epiphany_dev_prologue", p);
  }, prologue);
  page.on("pageerror", (e) => console.log("[pageerror]", e.message));
  await page.goto(`http://127.0.0.1:${port}/index.html`, { waitUntil: "networkidle", timeout: 400000 });
  // With the prologue on, the garage never loads; the plant API is enough.
  await page.waitForFunction((p) => { const a = window.__EPIPHANY__; return a && a.getGlbStatus && (p === "1" ? !!a.plant : a.getGlbStatus().garage); }, prologue, { timeout: 400000 });
  return page;
}
// Headless Chromium renders only when asked: keep frames coming until the loading screen is gone.
async function settle(page, n = 90) {
  const t0 = Date.now();
  while (Date.now() - t0 < 180000) {
    const busy = await page.evaluate(() => { const el = document.getElementById("epiLoadScreen"); return !!el && !el.classList.contains("hidden") && getComputedStyle(el).opacity !== "0"; });
    if (!busy) break;
    await frames(page, 10);
  }
  await frames(page, n);
}
const handsShown = (page) => page.evaluate(() => { let v = false; window.__EPIPHANY__.getScene().scene.traverse((o) => { if (o.name === "fp_hands_mesh" && o.visible) { let p = o, on = true; while (p) { on = on && p.visible; p = p.parent; } v = v || on; } }); return v; });

try {
  // Garage bench: standing at the mat, looking down at it.
  let page = await open("0");
  await page.evaluate(() => { window.__EPIPHANY__.startNew(); });
  await page.addStyleTag({ content: HIDE_CSS });
  for (const tod of ["night", "dawn"]) {
    await page.evaluate((m) => window.__EPIPHANY__.setMorning(m), tod === "dawn");
    await page.evaluate(() => {
      const E = window.__EPIPHANY__; E.clearCustomCamera(); E.setCameraMode("fp");
      const G = E.getScene(), c = new G.THREE.Vector3(); new G.THREE.Box3().setFromObject(G.scene.getObjectByName("assembly_mat")).getCenter(c);
      E.fp.setPose({ x: c.x, z: c.z + 0.72, yaw: 0, pitch: -1.0 });
    });
    await settle(page);
    await page.screenshot({ path: `${out}/hands_bench_${tod}.png` });
    console.log("bench", tod, "hands visible:", await handsShown(page));
  }
  await page.close();
  // Plant lot: standing beside the car.
  page = await open("1");
  await page.addStyleTag({ content: HIDE_CSS });
  for (const tod of ["night", "dawn"]) {
    await page.evaluate((t) => window.__EPIPHANY__.plant.enter("plant_lot", { timeOfDay: t }), tod === "dawn" ? "morning" : "night");
    await page.waitForFunction(() => !!window.__EPIPHANY__.plant.space, undefined, { timeout: 300000 });
    await settle(page, 30);
    await page.evaluate(() => { const E = window.__EPIPHANY__; E.setCameraMode("fp"); E.plant.view(-7.9, 5.3, Math.atan2(-1, 1.6), -0.95); });
    await settle(page);
    await page.screenshot({ path: `${out}/hands_lot_${tod}.png` });
    console.log("lot", tod, "hands visible:", await handsShown(page));
  }
} finally { await browser.close(); server.close(); }
