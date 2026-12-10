// Path-traced still with the denoiser on and off, same pose and samples, for edge checks.
// DN='{"threshold":0.2}' fixes the denoiser's uniforms. CLAMP=0 turns the per-sample clamp off. Usage: SHOT='[[px,py,pz],[lx,ly,lz]]' [W=1280 H=854] [SAMPLES=96] node tools/proofs/pt_denoise_ab.mjs <distDir> <outPrefix>
import { launch, frames, startGarage } from "./clarity_lib.mjs";
const [dist, out] = process.argv.slice(2);
const [pos, look] = JSON.parse(process.env.SHOT);
const samples = Number(process.env.SAMPLES || 96);
const { browser, page, server } = await launch(dist, { width: Number(process.env.W || 1280), height: Number(process.env.H || 854) });
try {
  await startGarage(page);
  await page.evaluate(({ pos, look }) => {
    window.__focusOverride = { dist: Math.hypot(pos[0] - look[0], pos[1] - look[1], pos[2] - look[2]), aperture: 1.2 };
    window.__EPIPHANY__.setCustomCamera(pos[0], pos[1], pos[2], look[0], look[1], look[2]);
  }, { pos, look });
  await frames(page, 45);
  await page.screenshot({ path: `${out}_raster.png`, timeout: 300000 });
  for (const dn of [true, false]) {
    await page.evaluate(async ({ n, dn, clampOff, dnOverride }) => { const pt = window.__epiphanyPathTracer; pt.setDenoise(dn); if (dnOverride && pt.setDenoiseOverride) pt.setDenoiseOverride(dnOverride); if (clampOff && pt.setSampleClamp) { await pt.enable(); pt.setSampleClamp(false); } pt.setMaxSamples(n); await pt.enable(); await pt.renderSamples(n, { denoise: dn }); }, { n: samples, dn, clampOff: process.env.CLAMP === "0", dnOverride: process.env.DN ? JSON.parse(process.env.DN) : null });
    await frames(page, 2);
    await page.screenshot({ path: `${out}_pt_${dn ? "denoised" : "raw"}.png`, timeout: 300000 });
    await page.evaluate(() => window.__epiphanyPathTracer.disable());
  }
} finally { await browser.close(); server.close(); }
