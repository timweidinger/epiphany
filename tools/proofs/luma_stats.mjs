// Luma statistics of PNG/JPEG files (Rec. 709 weights on the stored sRGB values): mean, p10, median, p90, p99 and
// the share of pixels at 250 or above. Usage: PLAYWRIGHT_PATH=... node tools/proofs/luma_stats.mjs file...
import { createRequire } from "node:module";
import fs from "node:fs";
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_PATH || "playwright");
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || "/run/current-system/sw/bin/chromium", headless: true, args: ["--no-sandbox"] });
const page = await browser.newPage();
const out = {};
for (const f of process.argv.slice(2)) {
  const mime = /\.jpe?g$/i.test(f) ? "image/jpeg" : "image/png";
  const src = `data:${mime};base64,` + fs.readFileSync(f).toString("base64");
  out[f.split("/").pop()] = await page.evaluate(async (s) => {
    const img = new Image(); img.src = s; await img.decode();
    const c = document.createElement("canvas"); c.width = img.width; c.height = img.height;
    const g = c.getContext("2d"); g.drawImage(img, 0, 0);
    const d = g.getImageData(0, 0, c.width, c.height).data;
    const n = d.length / 4, hist = new Uint32Array(256);
    let sum = 0, hot = 0;
    for (let i = 0; i < d.length; i += 4) { const l = 0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2]; sum += l; hist[Math.min(255, Math.round(l))]++; if (l >= 250) hot++; }
    const q = (p) => { let acc = 0; for (let v = 0; v < 256; v++) { acc += hist[v]; if (acc >= p * n) return v; } return 255; };
    return { mean: +(sum / n).toFixed(1), p10: q(0.1), p50: q(0.5), p90: q(0.9), p99: q(0.99), clipPct: +(100 * hot / n).toFixed(2) };
  }, src);
}
console.log(JSON.stringify(out, null, 1));
await browser.close();
