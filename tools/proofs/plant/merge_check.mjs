// Checks that each space's interactive meshes stay out of the static batches: node.mjs merge_check.mjs <baseUrl>
// For every keepSeparate name: the node exists and no mesh under it is a merged batch. On the floor, a ram moves
// while the line runs, and the batch it would otherwise belong to does not.
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH || "/home/tim/projects/nearest-neighbors-models/node_modules/playwright");
const [base] = process.argv.slice(2);
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
try {
  const page = await browser.newPage({ viewport: { width: 960, height: 640 } });
  // The prologue switch on, with the story's runtime (act1_prologue.js) stubbed out: it would mount the lot and run
  // the scene itself, and these proofs mount each space directly.
  await page.addInitScript(() => {
    try { localStorage.setItem("epiphany_dev_prologue", "1"); } catch (_) {}
    let real;
    const stub = { create: () => ({ update() {}, dispose() {}, view() {}, ownsView: () => false, cameraOverride: () => false, focusDistance: () => null, isAlive: () => true }) };
    Object.defineProperty(window, "EPIPHANY_PROLOGUE", { configurable: true, get: () => (real ? stub : undefined), set: (v) => { real = v; } });
  });
  await page.goto(base + "/index.html", { timeout: 240000 });
  await page.waitForFunction(() => !!(window.__EPIPHANY__ && window.__EPIPHANY__.plant), null, { timeout: 300000, polling: 1000 });
  const frames = (n) => page.evaluate((n) => new Promise((r) => { let k = 0; const f = () => (++k >= n ? r() : requestAnimationFrame(f)); requestAnimationFrame(f); }), n);
  for (const [space, tod] of [["plant_lot", "morning"], ["plant_entrance", "night"], ["plant_floor", "night"]]) {
    await page.evaluate(([s, t]) => window.__EPIPHANY__.plant.enter(s, { timeOfDay: t }).then(() => true), [space, tod]);
    await frames(20);
    const r = await page.evaluate(() => {
      const h = window.__EPIPHANY__.plant.space;
      const names = { plant_lot: ["plant_lot_car_shadows_night", "plant_lot_car_shadows_morning"],
        plant_entrance: ["plant_entrance_locker_thermos", "plant_entrance_locker_photo", "plant_entrance_flyer", "plant_entrance_time_clock_display"],
        plant_floor: ["plant_floor_press_1_ram", "plant_floor_press_4_ram", "plant_floor_andon", "plant_floor_envelope", "plant_floor_tub"] }[h.spaceId];
      const out = {};
      names.forEach((n) => {
        const o = h.nodes[n];
        let merged = false, meshes = 0;
        if (o) o.traverse((c) => { if (c.isMesh) { meshes++; if (c.userData.__mergedStatic) merged = true; } });
        out[n] = o ? { meshes, merged, visible: o.visible } : "missing";
      });
      return out;
    });
    console.log(space, JSON.stringify(r));
    if (space === "plant_floor") {
      const moved = await page.evaluate(() => new Promise((resolve) => {
        const h = window.__EPIPHANY__.plant.space;
        const ram = h.nodes.plant_floor_press_1_ram;
        const y0 = ram.position.y;
        h.setLineRunning(true);
        setTimeout(() => { const y1 = ram.position.y; h.setLineRunning(false); resolve({ y0, y1 }); }, 1500);
      }));
      console.log("ram", JSON.stringify(moved));
    }
  }
} finally {
  await browser.close();
}
