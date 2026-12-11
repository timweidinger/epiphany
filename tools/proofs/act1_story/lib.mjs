import { createRequire } from "module";
const require = createRequire("/home/tim/projects/nearest-neighbors-models/node_modules/");
const { chromium } = require("playwright");
export async function open(opts = {}) {
  const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
    args: ["--use-gl=angle","--use-angle=vulkan","--enable-features=Vulkan","--ignore-gpu-blocklist","--no-sandbox","--disable-dev-shm-usage","--autoplay-policy=no-user-gesture-required"].concat(opts.args || []) });
  const page = await browser.newPage({ viewport: { width: opts.w || 1280, height: opts.h || 720 } });
  const errs = [];
  page.on("pageerror", e => errs.push("ERR " + String(e)));
  page.on("console", m => { if (m.type() === "error") errs.push("CON " + m.text().slice(0, 240)); });
  if (!opts.ready) await page.addInitScript(() => localStorage.setItem("epiphany_dev_prologue", "0"));
  if (opts.discovery !== false) await page.addInitScript(() => localStorage.setItem("epiphany_dev_discovery", "1"));
  if (opts.init) await page.addInitScript(opts.init);
  await page.goto("http://localhost:" + (process.env.EPI_PORT || 8931) + "/index.html", { waitUntil: "domcontentloaded", timeout: 240000 });
  // With the prologue on, the garage (and the discovery runtime) load only after it, so callers can wait on less.
  await page.waitForFunction(opts.ready || (() => window.EPIPHANY_ACT1 && window.EPIPHANY_ACT1.rt && window.__EPIPHANY__), null, { timeout: 240000 });
  await page.waitForTimeout(2500);
  await page.evaluate(() => window.__EPIPHANY__.startNew());
  await page.waitForTimeout(1500);
  const cam = (v) => page.evaluate(v => window.__EPIPHANY__.setCustomCamera(...v), v);
  const free = () => page.evaluate(() => window.__EPIPHANY__.clearCustomCamera());
  // Stand at the nearest spot the controller accepts (spiral out from x, z), then aim from the real eye.
  const fp = (x, z, tx, ty, tz) => page.evaluate(([x, z, tx, ty, tz]) => {
    const F = window.__EPIPHANY__.fp;
    let ok = false;
    for (let r = 0; r <= 1.2 && !ok; r += 0.05) for (let i = 0; i < (r ? 16 : 1) && !ok; i++) {
      const a = i / 16 * Math.PI * 2; ok = F.setPose({ x: x + Math.cos(a) * r, z: z + Math.sin(a) * r, yaw: 0, pitch: 0 });
    }
    const p = F.getPose(); const dx = tx - p.eyeX, dy = ty - p.eyeY, dz = tz - p.eyeZ;
    F.setPose({ x: p.x, z: p.z, yaw: Math.atan2(-dx, -dz), pitch: Math.atan2(dy, Math.hypot(dx, dz)) });
    return ok;
  }, [x, z, tx, ty, tz]);
  const dbg = (fn, ...a) => page.evaluate(([fn, a]) => window.EPIPHANY_ACT1.rt.debug[fn](...a), [fn, a]);
  const wait = (ms) => page.waitForTimeout(ms);
  const idle = async (max = 15000) => { const t0 = Date.now(); while (Date.now() - t0 < max) { if ((await dbg("busy")) === 0) return; await wait(120); } };
  return { browser, page, errs, cam, free, fp, dbg, wait, idle, shot: (p) => page.screenshot({ path: p, timeout: 180000 }) };
}
