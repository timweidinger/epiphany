// Blind-test captures from positions a player can reach (setPose accepts only standable floor), HUD hidden.
// Run with tools/proofs/act1_qa/d.mjs after a fresh garage start with tools/proofs/act1_qa/fp_hook.js loaded. MODE=raster|pt, OUTDIR, SPP.
const MODE = process.env.MODE || "raster";
const OUT = process.env.OUTDIR;
// 384 samples from round 4 on: at 96 the denoiser leaves stair-stepped rims on thin metal (T18, 03b57be).
const SPP = +(process.env.SPP || 384);
fs.mkdirSync(OUT, { recursive: true });
const HIDE = `body > *:not(#canvasWrap), #canvasWrap > *:not(canvas), #crosshair, #interactPrompt, #fpLookHint, #subtitleBar { display: none !important; }`;
await page.setViewportSize({ width: 1280, height: 854 }); await sleep(1500);
const face = (x, z, tx, tz) => Math.atan2(-(tx - x), -(tz - z));
const SHOTS = [
  // Poses for the sedan layout (bf33569): car at (-1.65, 0, -0.04) along z, bench group +1.0 m in x.
  { id: "garage", fp: { x: 2.7, z: 2.7, yaw: 0.75, pitch: -0.12 } },
  { id: "workbench", fp: { x: 1.25, z: -0.95, yaw: 0.0, pitch: -0.3 } },
  { id: "vise", fp: { x: 0.3, z: -1.83, yaw: face(0.3, -1.83, -0.05, -2.23), pitch: -0.8 } },
  { id: "engine", fp: { x: -0.5, z: -2.2, yaw: face(-0.5, -2.2, -1.6, -1.5), pitch: -0.8 } },
  { id: "gauge", station: "#navDyno" }
];
const only = (process.env.ONLY || "").split(",").filter(Boolean);
for (const s of SHOTS) {
  if (only.length && !only.includes(s.id)) continue;
  if (s.station) { await page.click(s.station); await sleep(2500); }
  else {
    await page.click("#navWalk").catch(() => {}); await sleep(1200);
    const ok = await page.evaluate(p => window.__qaFP.setPose(p), s.fp); await sleep(1500);
    log(s.id, "pose accepted:", ok, await page.evaluate(() => window.__qaFP.getPose()));
  }
  const tag = await page.addStyleTag({ content: HIDE }); await sleep(800);
  if (MODE === "pt") {
    const st = await page.evaluate(async n => { const pt = window.__epiphanyPathTracer; pt.setDenoise(true); pt.setMaxSamples(n); await pt.enable(); return await pt.renderSamples(n, { denoise: true }); }, SPP);
    log(s.id, "pt samples", st && st.samples);
  }
  await page.screenshot({ path: `${OUT}/${MODE}_${s.id}.png`, timeout: 300000 }); log("saved", `${OUT}/${MODE}_${s.id}.png`);
  if (MODE === "pt") await page.evaluate(() => window.__epiphanyPathTracer.disable ? window.__epiphanyPathTracer.disable() : window.__epiphanyPathTracer.toggle());
  await tag.evaluate(n => n.remove());
  if (s.station) { await page.click("#navWalk").catch(() => {}); await sleep(1000); }
}
