// First-person hands proof renders in the game's own raster pipeline (three.js from dist/vendor, the
// garage lookdev preset, the human skin shader, 56 degree FOV, 1920 x 1080, depth of field off).
//
//   PLAYWRIGHT_PATH=/path/to/node_modules/playwright WT=$PWD OUT=/tmp/fp/v6 \
//     [GLB=/path/to/fp_hands.glb] [VIEWS=fp_near,fp_threeq,fp_palm,fp_forearm] [CUFF=0] [POSE=relaxed] [CT=0] [TIME=1] \
//     node tools/proofs/fp_hands/shoot.mjs
//
// POSE names a pose in assets/fp_hand_poses.json (review shots use relaxed; none shows the bind).
// Writes $OUT_<view>.png. Run from the repo root; it serves the repo on a random local port.
import http from "node:http"; import fs from "node:fs"; import path from "node:path";
const { chromium } = await import(process.env.PLAYWRIGHT_PATH + "/index.mjs");
const WT = process.env.WT, HERE = path.dirname(new URL(import.meta.url).pathname), OUT = process.env.OUT;
const glb = process.env.GLB || "";
const types = { ".js": "text/javascript", ".html": "text/html", ".glb": "model/gltf-binary", ".wasm": "application/wasm", ".hdr": "application/octet-stream" };
const srv = http.createServer((req, res) => {
  const u = decodeURIComponent(req.url.split("?")[0]);
  let f = u === "/fpview.html" ? path.join(HERE, "fpview.html") : u === "/test.glb" ? glb : path.join(WT, u);
  fs.readFile(f, (e, d) => { if (e) { res.writeHead(404); res.end(); return; } res.writeHead(200, { "content-type": types[path.extname(f)] || "application/octet-stream" }); res.end(d); });
}).listen(0);
const port = srv.address().port;
const browser = await chromium.launch({ executablePath: "/run/current-system/sw/bin/chromium", headless: true, args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"] });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
page.on("pageerror", (e) => console.log("pageerror", e.message));
page.on("console", (m) => { if (m.type() === "error") console.log("console", m.text()); });
const cuff = process.env.CUFF || "1";
await page.goto(`http://127.0.0.1:${port}/fpview.html?cuff=${cuff}${glb ? "&glb=/test.glb" : ""}${process.env.POSE ? "&pose=" + process.env.POSE : ""}${process.env.CT === "0" ? "&ct=0" : ""}`);
await page.waitForFunction(() => window.__fp && (window.__fp.ready || window.__fp.err), null, { timeout: 120000 });
console.log("load", await page.evaluate(() => window.__fp.err || "ok"));
for (let i = 0; i < 60; i++) { const s = await page.evaluate(() => window.__fpStatus()); if (s.ibl) break; await page.waitForTimeout(500); }
console.log("status", JSON.stringify(await page.evaluate(() => window.__fpStatus())));
for (const v of (process.env.VIEWS || "fp_back,fp_near,fp_palm,fp_forearm").split(",")) {
  const d = await page.evaluate((v) => window.__fpView(v), v);
  for (let i = 0; i < 12; i++) await page.evaluate(() => window.__fpRender(2));
  await page.screenshot({ path: `${OUT}_${v}.png`, timeout: 180000 });
  console.log(v, "dist", d.toFixed(3));
  // TIME=1: GPU-bound frame time for this view (readPixels forces each frame to finish).
  if (process.env.TIME) console.log(v, "ms/frame", (await page.evaluate(() => { const gl = document.querySelector("canvas").getContext("webgl2"); const px = new Uint8Array(4);
    window.__fpRender(5); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); const t = performance.now();
    for (let i = 0; i < 60; i++) { window.__fpRender(1); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); } return (performance.now() - t) / 60; })).toFixed(2));
}
console.log("after", JSON.stringify(await page.evaluate(() => window.__fpStatus().pbr.human)), "ct", await page.evaluate(() => window.__fp.ct || 0));
await browser.close(); srv.close();
