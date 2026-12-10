// Is the path tracer's garage brightness from the environment leaking into the closed room? Renders the wide view
// path traced with the environment at its game intensity and at zero, and reports mean luma for each.
// Usage: node tools/proofs/pt_env_leak.mjs <distDir> <outDir>
import fs from "node:fs";
import { launch, frames, startGarage } from "./clarity_lib.mjs";
const [dist, outDir] = process.argv.slice(2);
fs.mkdirSync(outDir, { recursive: true });
const { browser, page, server } = await launch(dist, { width: 960, height: 540 });
const lp = await browser.newPage();
const luma = async (f) => lp.evaluate(async (s) => { const i = new Image(); i.src = s; await i.decode(); const c = document.createElement("canvas"); c.width = i.width; c.height = i.height; const g = c.getContext("2d"); g.drawImage(i, 0, 0); const d = g.getImageData(0, 0, c.width, c.height).data; let t = 0; for (let k = 0; k < d.length; k += 4) t += 0.2126 * d[k] + 0.7152 * d[k + 1] + 0.0722 * d[k + 2]; return +(t / (d.length / 4)).toFixed(1); }, "data:image/png;base64," + fs.readFileSync(f).toString("base64"));
try {
  await startGarage(page);
  await page.evaluate(() => { window.__EPIPHANY__.setCameraMode("workbench"); window.__EPIPHANY__.setCustomCamera(1.2, 1.6, 1.0, -0.4, 1.0, -2.4); });
  await page.waitForTimeout(5000); await frames(page, 30);
  for (const envScale of [1, 0]) {
    await page.evaluate(async (k) => {
      const sc = window.__pipeOpts.scene;
      if (window.__envI0 === undefined) window.__envI0 = sc.environmentIntensity;
      sc.environmentIntensity = window.__envI0 * k;
      const pt = window.__epiphanyPathTracer; pt.setDenoise(true); pt.setMaxSamples(48); await pt.enable(); await pt.renderSamples(48, { denoise: true });
    }, envScale);
    await frames(page, 2);
    const f = `${outDir}/pt_env${envScale}.png`;
    await page.screenshot({ path: f, timeout: 300000 });
    await page.evaluate(() => window.__epiphanyPathTracer.disable());
    console.log(`environment x${envScale}: path-traced luma ${await luma(f)}`);
  }
} finally { await browser.close(); server.close(); }
