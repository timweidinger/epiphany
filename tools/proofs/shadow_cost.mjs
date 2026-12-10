// Frame cost of the garage's shadow-casting lights. Usage: [TOD=night|morning] node tools/proofs/shadow_cost.mjs <distDir>
// Times the optics pipeline's render plus a 1-pixel readback (GPU-synced), median of 40, in rounds that alternate:
// every shadow map refreshed each frame, the same without the 1024 px fixtures' shadows, and the normal schedule.
import { launch, frames, startGarage } from "./clarity_lib.mjs";
const [dist] = process.argv.slice(2);
const { browser, page, server } = await launch(dist, { width: 1600, height: 900 });
try {
  await startGarage(page);
  await page.evaluate((m) => window.__EPIPHANY__.setMorning(m === "morning"), process.env.TOD || "night");
  await page.evaluate(() => window.__EPIPHANY__.setCustomCamera(1.2, 1.6, 1.0, -0.4, 1.0, -2.4));
  await frames(page, 60);
  console.log(JSON.stringify(await page.evaluate(() => {
    const pipe = window.__pipe, scene = window.__pipeOpts.scene;
    const gl = Array.from(document.querySelectorAll("canvas")).find((c) => c.width > 300).getContext("webgl2");
    const px = new Uint8Array(4);
    const lights = [];
    scene.traverse((o) => { if (o.isLight && o.castShadow && o.visible) lights.push(o); });
    const small = lights.filter((l) => l.shadow.mapSize.x <= 1024);
    const med = (force) => { const t = []; for (let i = 0; i < 40; i++) { if (force) lights.forEach((l) => { if (l.castShadow) l.shadow.needsUpdate = true; }); const t0 = performance.now(); pipe.render(0.016, i * 0.016); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); t.push(performance.now() - t0); } t.sort((a, b) => a - b); return +t[20].toFixed(1); };
    const out = { lights: lights.map((l) => l.type + ":" + l.shadow.mapSize.x + ":" + (l.name || "")), rounds: [] };
    for (let r = 0; r < 3; r++) {
      small.forEach((l) => { l.castShadow = true; });
      med(true); const all = med(true);
      small.forEach((l) => { l.castShadow = false; });
      med(true); const without = med(true);
      small.forEach((l) => { l.castShadow = true; });
      med(false); const sched = med(false);
      out.rounds.push({ allRefreshed: all, without1024Refreshed: without, normalSchedule: sched });
    }
    return out;
  }), null, 1));
} finally { await browser.close(); server.close(); }
