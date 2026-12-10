// Proof: the Act 1 packing station with hand-packing off (Esc Back hint and a Pack button) and on (Esc Back only).
// Usage: node tools/proofs/ship_pack_button_modes.mjs <distDir> <outDir>
import { createRequire } from "node:module"; import http from "node:http"; import fs from "node:fs"; import path from "node:path";
const require = createRequire(import.meta.url);
const { chromium } = require("/home/tim/projects/nearest-neighbors-models/node_modules/playwright");
const root = path.resolve(process.argv[2]); const out = process.argv[3]; fs.mkdirSync(out, { recursive: true });
const server = http.createServer((req, res) => { let rel = decodeURIComponent(req.url.split("?")[0]); if (rel === "/") rel = "/index.html"; const f = path.join(root, rel); if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); } res.writeHead(200, { "Content-Type": f.endsWith(".html") ? "text/html" : f.endsWith(".js") ? "application/javascript" : "application/octet-stream" }); fs.createReadStream(f).pipe(res); });
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true, args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox"] });
for (const vp of [{ n: "desk_off", w: 1280, h: 720 }, { n: "desk_handpack", w: 1280, h: 720, hp: true }]) {
  const page = await browser.newPage({ viewport: { width: vp.w, height: vp.h }, hasTouch: !!vp.t, isMobile: !!vp.t });
  if (vp.hp) await page.addInitScript(() => localStorage.setItem("epiphany_dev_handpack", "1"));
  await page.goto("http://127.0.0.1:" + server.address().port + "/index.html", { timeout: 180000 });
  await page.waitForFunction(() => window.__EPIPHANY__ && window.__EPIPHANY__.getGlbStatus().garage, null, { timeout: 240000 });
  const frames = async (sec) => { const end = Date.now() + sec * 1000; while (Date.now() < end) await page.screenshot({ clip: { x: 0, y: 0, width: 8, height: 8 } }).catch(() => {}); };
  for (let i = 0; i < 400 && !(await page.evaluate(() => !window.__EPIPHANY__.isGarageReady || window.__EPIPHANY__.isGarageReady())); i++) await frames(0.3);
  await page.evaluate(() => window.__EPIPHANY__.startNew()); await frames(1);
  const steps = [
    ["ship", () => { const E = window.__EPIPHANY__, SIM = window.EPIPHANY_SIM; let s = E.getState(); for (let i = 1; i <= 20; i++) s = SIM.installPart(s, i, 12.0).state; s = SIM.completeDynoNow(s).state; if (s.act1 && SIM.ACT1_STEP_BOX_FETCHED) { s.act1.done = Object.assign({}, s.act1.done); s.act1.done[SIM.ACT1_STEP_BOX_FETCHED] = true; } E.setStateForTest(s); E.setCameraMode("ship"); }]
  ];
  for (const [name, fn] of steps) {
    await page.evaluate(fn); await frames(2.5);
    await page.screenshot({ path: path.join(out, vp.n + "_" + name + ".png"), timeout: 120000 }).catch((e) => console.log(name, e.message));
    console.log(vp.n, name, await page.evaluate(() => { const p = document.getElementById("shipPanel"); return "handpack=" + window.EPIPHANY_SIM.isHandPackEnabled() + " stage=" + window.EPIPHANY_WORLD.getPrototypeStage(window.__EPIPHANY__.getState()) + " | " + p.innerText.replace(/\s+/g, " ").trim(); }));
  }
  await page.close();
}
await browser.close(); server.close();
