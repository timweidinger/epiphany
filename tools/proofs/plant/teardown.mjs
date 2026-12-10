// Plant teardown check: node teardown.mjs <baseUrl> [cycles]
// Alternates the plant spaces (lot, entrance, lot, ...) without ever leaving to the garage, so the garage's own
// loading cannot mix in, and prints WebGL memory each time the lot is mounted. Equal numbers mean nothing leaks.
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH || "/home/tim/projects/nearest-neighbors-models/node_modules/playwright");
const [base, cyclesArg = "3"] = process.argv.slice(2);
const cycles = Number(cyclesArg);
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
try {
  const page = await browser.newPage({ viewport: { width: 960, height: 640 } });
  await page.addInitScript(() => { try { localStorage.setItem("epiphany_dev_prologue", "1"); } catch (_) {} });
  await page.goto(base + "/index.html", { timeout: 240000 });
  await page.waitForFunction(() => !!(window.__EPIPHANY__ && window.__EPIPHANY__.plant), null, { timeout: 300000, polling: 1000 });
  const frames = (n) => page.evaluate((n) => new Promise((r) => { let k = 0; const f = () => (++k >= n ? r() : requestAnimationFrame(f)); requestAnimationFrame(f); }), n);
  const enter = (s) => page.evaluate((s) => window.__EPIPHANY__.plant.enter(s, { timeOfDay: "night" }).then(() => true), s);
  const rows = [];
  for (let i = 0; i < cycles; i++) {
    await enter("plant_lot");
    await frames(60);
    rows.push(await page.evaluate(() => window.__EPIPHANY__.getWebGLMemory()));
    await enter("plant_entrance");
    await frames(60);
  }
  console.log("lot mounted, cycle by cycle:", JSON.stringify(rows));
} finally {
  await browser.close();
}
