// Proof: the Act 1 bench key hint with nothing held (Tab Take, X Exploded, Esc Back), with a part held (Space Push),
// with part 3 held wrong end first at its hole (Space Push, R Turn) and after Shift+Tab takes part 2 back out (Space Pull).
// Usage: node tools/proofs/bench_key_hints.mjs <distDir> <outDir>
import { createRequire } from "node:module"; import http from "node:http"; import fs from "node:fs"; import path from "node:path";
const require = createRequire(import.meta.url);
const { chromium } = require("/home/tim/projects/nearest-neighbors-models/node_modules/playwright");
const root = path.resolve(process.argv[2]); const out = process.argv[3]; fs.mkdirSync(out, { recursive: true });
const server = http.createServer((req, res) => { let rel = decodeURIComponent(req.url.split("?")[0]); if (rel === "/") rel = "/index.html"; const f = path.join(root, rel); if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); } res.writeHead(200, { "Content-Type": f.endsWith(".html") ? "text/html" : f.endsWith(".js") ? "application/javascript" : "application/octet-stream" }); fs.createReadStream(f).pipe(res); });
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true, args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox"] });
for (const vp of [{ n: "desk", w: 1280, h: 720 }]) {
  const page = await browser.newPage({ viewport: { width: vp.w, height: vp.h }, hasTouch: !!vp.t, isMobile: !!vp.t });
  await page.goto("http://127.0.0.1:" + server.address().port + "/index.html", { timeout: 180000 });
  await page.waitForFunction(() => window.__EPIPHANY__ && window.__EPIPHANY__.getGlbStatus().garage, null, { timeout: 240000 });
  const frames = async (sec) => { const end = Date.now() + sec * 1000; while (Date.now() < end) await page.screenshot({ clip: { x: 0, y: 0, width: 8, height: 8 } }).catch(() => {}); };
  for (let i = 0; i < 400 && !(await page.evaluate(() => !window.__EPIPHANY__.isGarageReady || window.__EPIPHANY__.isGarageReady())); i++) await frames(0.3);
  await page.evaluate(() => window.__EPIPHANY__.startNew()); await frames(1);
  const steps = [
    ["bench_free", () => { const E = window.__EPIPHANY__, SIM = window.EPIPHANY_SIM; let s = E.getState(); for (let i = 1; i <= 2; i++) s = SIM.installPart(s, i, 12.0).state; E.setStateForTest(s); E.setCameraMode("workbench"); }],
    ["bench_held", "Tab"],
    ["bench_aligned", "DRAG"],
    ["bench_out", "OUT"]
  ];
  for (const [name, fn] of steps) {
    if (fn === "OUT") {
      await page.mouse.up(); await frames(1);
      await page.evaluate(() => { const E = window.__EPIPHANY__; E.setCameraMode("fp"); }); await frames(1);
      await page.evaluate(() => { const E = window.__EPIPHANY__; E.setCameraMode("workbench"); }); await frames(2);
      await page.keyboard.down("Shift"); await page.keyboard.press("Tab"); await page.keyboard.up("Shift"); await frames(0.6);
      // Space is not pressed: once the part is free of its seat the keys carry it again and the hint is Push.
    } else if (fn === "DRAG") {
      await page.keyboard.press("Tab"); await frames(0.5);
      const pts = await page.evaluate(() => { const H = window.__EPIPHANY__.handsOn; return { a: H.screenOf(...H.partCenter(3)), b: H.screenOf(...H.fitPoint(3, 0.02)) }; });
      await page.mouse.move(pts.a.x, pts.a.y); await page.mouse.down();
      for (let i = 1; i <= 12; i++) { await page.mouse.move(pts.a.x + (pts.b.x - pts.a.x) * i / 12, pts.a.y + (pts.b.y - pts.a.y) * i / 12); await frames(0.15); }
      await frames(1.5);
    } else if (typeof fn === "string") { await page.mouse.move(5, 5); await page.keyboard.down(fn === " " ? "Space" : fn); await frames(fn === "Tab" ? 0.2 : 1.2); if (fn !== " ") await page.keyboard.up(fn); } else await page.evaluate(fn);
    if (fn !== "OUT") await frames(2.5);
    await page.screenshot({ path: path.join(out, vp.n + "_" + name + ".png"), timeout: 120000 }).catch((e) => console.log(name, e.message));
    console.log(vp.n, name, await page.evaluate(() => { const h = window.__EPIPHANY__.handsOn.state(); return [document.body.className.match(/bench\w+/g), JSON.stringify(h && h.held && { id: h.held.id, phase: h.held.phase, flipped: h.held.flipped, out: h.keys && h.keys.out }), document.querySelector("#benchPanel .stationKeys").innerText.replace(/\s+/g, " ")].join(" | "); }));
  }
  await page.close();
}
await browser.close(); server.close();
