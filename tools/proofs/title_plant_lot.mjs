// Proof: by default (the prologue on), the Act 1 title shows the plant lot at night behind the title text; Begin takes
// the backdrop down and the prologue starts. With the switch at "0", the title is the garage as before.
// Usage: node tools/proofs/title_plant_lot.mjs <distDir> <outDir>
import { createRequire } from "node:module"; import http from "node:http"; import fs from "node:fs"; import path from "node:path";
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_PATH || "/home/tim/projects/nearest-neighbors-models/node_modules/playwright");
const root = path.resolve(process.argv[2]); const out = process.argv[3]; fs.mkdirSync(out, { recursive: true });
const server = http.createServer((req, res) => { let rel = decodeURIComponent(req.url.split("?")[0]); if (rel === "/") rel = "/index.html"; const f = path.join(root, rel); if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); } res.writeHead(200, { "Content-Type": f.endsWith(".html") ? "text/html" : f.endsWith(".js") ? "application/javascript" : "application/octet-stream" }); fs.createReadStream(f).pipe(res); });
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || "/run/current-system/sw/bin/chromium", headless: true, args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox"] });
for (const mode of ["prologue", "garage"]) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  const errs = []; page.on("pageerror", (e) => errs.push(String(e))); page.on("console", (m) => { if (m.type() === "warning" && /backdrop/i.test(m.text())) errs.push(m.text()); });
  if (mode === "garage") await page.addInitScript(() => localStorage.setItem("epiphany_dev_prologue", "0"));
  await page.goto("http://127.0.0.1:" + server.address().port + "/index.html", { timeout: 180000 });
  const frames = async (sec) => { const end = Date.now() + sec * 1000; while (Date.now() < end) await page.screenshot({ clip: { x: 0, y: 0, width: 8, height: 8 } }).catch(() => {}); };
  const end = Date.now() + 240000;
  while (Date.now() < end && !(await page.evaluate(() => document.body.classList.contains("garageReady")))) await frames(1);
  await frames(4);
  await page.screenshot({ path: path.join(out, "title_" + mode + ".png"), timeout: 120000 }).catch((e) => console.log(e.message));
  console.log(mode, "early errors:", errs, "api:", await page.evaluate(() => typeof window.__EPIPHANY__));
  console.log(mode, "gate:", await page.evaluate(() => document.getElementById("titleBootLine") ? document.getElementById("titleBootLine").textContent : "-"));
  console.log(mode, "garageReady:", await page.evaluate(() => document.body.classList.contains("garageReady")), "camera:", await page.evaluate(() => { const c = window.__EPIPHANY__.getView().camera.position; return [c.x, c.y, c.z].map((v) => v.toFixed(2)).join(","); }));
  if (mode === "prologue") {
    await page.click("#btnStart"); await frames(8);
    console.log("after Begin: phase", await page.evaluate(() => window.__EPIPHANY__.getState().phase), "plant active", await page.evaluate(() => window.__EPIPHANY__.plant.isActive()));
  }
  console.log(mode, "errors:", errs);
  await page.close();
}
await browser.close(); server.close();
