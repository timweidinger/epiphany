// Shared headless capture helpers for the clarity proofs (serve dist, launch Chromium with WebGL, start the garage).
// Playwright comes from a sibling project; change the require path below if it moves.
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { chromium } = require("/home/tim/projects/nearest-neighbors-models/node_modules/playwright");
const MIME = { ".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8", ".json": "application/json", ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp", ".glb": "model/gltf-binary", ".wasm": "application/wasm", ".svg": "image/svg+xml" };
export function serve(rootDir) {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      let rel = decodeURIComponent((req.url || "/").split("?")[0]);
      if (rel === "/") rel = "/index.html";
      const full = path.join(rootDir, rel);
      if (!full.startsWith(rootDir) || !fs.existsSync(full) || fs.statSync(full).isDirectory()) { res.writeHead(404); res.end("nf"); return; }
      res.writeHead(200, { "Content-Type": MIME[path.extname(full).toLowerCase()] || "application/octet-stream" });
      fs.createReadStream(full).pipe(res);
    });
    server.listen(0, "127.0.0.1", () => resolve({ server, port: server.address().port }));
  });
}
export const HIDE_CSS = `body > *:not(#canvasWrap), #canvasWrap > *:not(canvas) { display:none !important; }`;
export async function launch(distDir, { width = 1920, height = 1080, dpr = 1 } = {}) {
  const { server, port } = await serve(distDir);
  const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true,
    args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: dpr });
  const page = await context.newPage();
  await page.addInitScript(() => {
    try { if (window.__DEV_ACTS !== false) localStorage.setItem("epiphany_dev_acts", "5"); } catch (_) {}
    let _ld = null;
    window.__pipes = [];
    Object.defineProperty(window, "EPIPHANY_LOOKDEV", { configurable: true, enumerable: true, get() { return _ld; },
      set(val) {
        if (val && typeof val.createCameraOpticsPipeline === "function") {
          const orig = val.createCameraOpticsPipeline.bind(val);
          val.createCameraOpticsPipeline = function (opts) {
            const pipe = orig(opts);
            if (pipe) { window.__pipes.push({ pipe, opts }); window.__pipe = pipe; window.__pipeOpts = opts;
              const sf = pipe.setFocus.bind(pipe), sfi = pipe.setFocusImmediate.bind(pipe), rr = pipe.render.bind(pipe);
              pipe.setFocus = (d, a) => window.__focusOverride ? sfi(window.__focusOverride.dist, window.__focusOverride.aperture) : sf(d, a);
              pipe.setFocusImmediate = (d, a) => window.__focusOverride ? sfi(window.__focusOverride.dist, window.__focusOverride.aperture) : sfi(d, a);
              pipe.render = (dt, el) => { if (window.__focusOverride) sfi(window.__focusOverride.dist, window.__focusOverride.aperture); return rr(dt, el); }; }
            return pipe;
          };
        }
        _ld = val;
      } });
  });
  page.on("pageerror", (e) => console.error("[PAGEERROR]", e.message));
  page.on("console", (m) => { if (m.type() === "error") console.error("[CONSOLE]", m.text()); });
  await page.goto(`http://127.0.0.1:${port}/index.html`, { waitUntil: "networkidle", timeout: 400000 });
  return { browser, page, server, port };
}
export async function frames(page, n = 12) {
  await page.evaluate((c) => new Promise((r) => { let i = 0; (function s() { if (++i >= c) r(); else requestAnimationFrame(s); })(); }), n);
}
export async function startGarage(page) {
  await page.waitForFunction(() => { const a = window.__EPIPHANY__; if (!a || !a.getGlbStatus) return false; const g = a.getGlbStatus(); return g.garage && g.garageLightMap && g.thermolock; }, undefined, { timeout: 400000 });
  await page.evaluate(() => { window.__EPIPHANY__.startNew(); window.__EPIPHANY__.setMorning(false); });
  await page.addStyleTag({ content: HIDE_CSS });
  await page.waitForFunction(() => window.__epiphanyLookdev && window.__epiphanyLookdev.photoIblLoaded === true, { timeout: 400000 });
  await page.waitForTimeout(800);
}
