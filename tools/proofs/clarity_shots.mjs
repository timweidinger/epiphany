// Fixed-camera garage stills, raster and optionally path-traced, for before/after proofs.
// Usage: SHOTS='[["name",[px,py,pz],[lx,ly,lz]],...]' [TOD=night,morning] [W=1920 H=1080] [SAMPLES=96]
//        node tools/proofs/clarity_shots.mjs <distDir> <outDir> <tag> [pt]
// Writes <outDir>/<name>_<tod>_<tag>[_pt].png. Focus is pinned to the camera-to-look distance.
// Under heavy machine load, path-traced shots need W=960 H=540 SAMPLES=48 to finish inside the 300 s screenshot limit.
import fs from "node:fs";
import { launch, frames, startGarage } from "./clarity_lib.mjs";
const [dist, outDir, tag, mode] = process.argv.slice(2);
fs.mkdirSync(outDir, { recursive: true });
const SHOTS = JSON.parse(process.env.SHOTS);
const samples = Number(process.env.SAMPLES || 96);
const { browser, page, server } = await launch(dist, { width: Number(process.env.W || 1920), height: Number(process.env.H || 1080) });
try {
  await startGarage(page);
  for (const tod of (process.env.TOD || "night").split(",")) {
    await page.evaluate((m) => window.__EPIPHANY__.setMorning(m === "morning"), tod);
    await page.waitForTimeout(3000);
    for (const [name, pos, look] of SHOTS) {
      await page.evaluate(({ pos, look }) => {
        window.__focusOverride = { dist: Math.hypot(pos[0] - look[0], pos[1] - look[1], pos[2] - look[2]), aperture: 1.2 };
        window.__EPIPHANY__.setCustomCamera(pos[0], pos[1], pos[2], look[0], look[1], look[2]);
      }, { pos, look });
      await frames(page, 45);
      if (mode === "pt") {
        await page.evaluate(async (n) => { const pt = window.__epiphanyPathTracer; pt.setDenoise(true); pt.setMaxSamples(n); await pt.enable(); await pt.renderSamples(n, { denoise: true }); }, samples);
        await frames(page, 2);
      }
      await page.screenshot({ path: `${outDir}/${name}_${tod}_${tag}${mode === "pt" ? "_pt" : ""}.png`, timeout: 300000 });
      if (mode === "pt") await page.evaluate(() => window.__epiphanyPathTracer.disable());
    }
  }
} finally { await browser.close(); server.close(); }
