// Usage: node tools/proofs/wrench_rest.mjs <distDir> <outPng> [port]
// The torque wrench at rest on the mat: prints how far each of its pieces stands above the mat (its lowest point
// should touch at the socket and at the grip's far end) and saves a low close-up from the front.
import { createRequire } from "node:module";
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
const require = createRequire("/home/tim/projects/nearest-neighbors-models/node_modules/");
const { chromium } = require("playwright");

const [distDir, outPng, portArg] = process.argv.slice(2);
const port = Number(portArg || 28418);
const MIME = { ".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".wasm": "application/wasm", ".glb": "model/gltf-binary", ".webp": "image/webp", ".jpg": "image/jpeg", ".png": "image/png", ".css": "text/css", ".mp3": "audio/mpeg" };
const server = http.createServer((req, res) => {
  const u = req.url.split("?")[0];
  const p = path.join(distDir, decodeURIComponent(u === "/" ? "/index.html" : u));
  fs.readFile(p, (err, buf) => {
    if (err) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { "content-type": MIME[path.extname(p)] || "application/octet-stream" });
    res.end(buf);
  });
}).listen(port);

const browser = await chromium.launch({
  executablePath: "/run/current-system/sw/bin/chromium",
  headless: true,
  args: ["--use-gl=angle", "--use-angle=vulkan", "--enable-features=Vulkan", "--ignore-gpu-blocklist", "--no-sandbox", "--disable-dev-shm-usage"],
});
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
page.setDefaultTimeout(180000);
// A new game opens in the plant-lot prologue unless this switch is "0"; it is read when the page boots.
await page.addInitScript(() => { try { localStorage.setItem("epiphany_dev_prologue", "0"); } catch (e) {} });
await page.goto(`http://localhost:${port}/index.html`, { timeout: 240000 });
await page.waitForFunction(() => !!window.__EPIPHANY__, null, { timeout: 90000 });
await page.evaluate(() => { try { localStorage.clear(); localStorage.setItem("epiphany_dev_prologue", "0"); } catch (e) {} window.__EPIPHANY__.startNew(); window.__EPIPHANY__.setCameraMode("workbench"); });
await page.waitForFunction(() => { const s = window.__EPIPHANY__.getGlbStatus(); return s.garage && s.thermolock; }, null, { timeout: 180000 });
await page.evaluate(() => { if (document.pointerLockElement) document.exitPointerLock(); });
await page.waitForTimeout(4000);
const info = await page.evaluate(() => {
  const { scene, THREE } = window.__EPIPHANY__.getScene();
  const w = scene.getObjectByName("assembly_torque_wrench");
  w.updateMatrixWorld(true);
  const box = new THREE.Box3();
  const names = ["bit", "socket", "handle", "grip"];
  const lows = w.children.map((c) => box.setFromObject(c).min.y);
  const mat = Math.min.apply(null, lows);
  const grip = w.children[3];
  const end = grip.localToWorld(new THREE.Vector3(0, -0.03, 0)), far = grip.localToWorld(new THREE.Vector3(0, 0.03, 0));
  const c = new THREE.Box3().setFromObject(w).getCenter(new THREE.Vector3());
  window.__EPIPHANY__.setCustomCamera(c.x - 0.02, c.y + 0.035, c.z + 0.22, c.x, c.y, c.z);
  return {
    clearanceMm: Object.fromEntries(names.map((n, i) => [n, +((lows[i] - mat) * 1000).toFixed(2)])),
    gripAxisDropMm: +(((Math.abs(end.y - far.y)) * 1000).toFixed(2)),
  };
});
console.log(JSON.stringify(info));
await page.waitForTimeout(3000);
await page.screenshot({ path: outPng });
await browser.close();
server.close();
