// Dawn wide view with each translucent or additive mesh hidden in turn, to find what washes the car's side.
// node tools/proofs/dawn_haze_probe.mjs <dist> <outDir>
import fs from "node:fs";
import { launch, frames, startGarage } from "./clarity_lib.mjs";
const [dist, outDir] = process.argv.slice(2);
fs.mkdirSync(outDir, { recursive: true });
const { browser, page, server } = await launch(dist, { width: 1280, height: 720 });
try {
  await startGarage(page);
  await page.evaluate(() => window.__EPIPHANY__.setMorning(true));
  await page.waitForTimeout(2500);
  await page.evaluate(() => { window.__EPIPHANY__.setCameraMode("workbench"); window.__EPIPHANY__.setCustomCamera(1.2, 1.6, 1.0, -0.4, 1.0, -2.4); });
  await page.waitForTimeout(5000);
  await frames(page, 45);
  await page.screenshot({ path: `${outDir}/all.png` });
  const list = await page.evaluate(() => {
    const out = [];
    window.__pipeOpts.scene.traverse((o) => {
      if (!o.isMesh || !o.visible) return;
      const ms = Array.isArray(o.material) ? o.material : [o.material];
      if (ms.some((m) => m && (m.transparent || m.blending !== 1))) out.push(o.uuid + "|" + (o.name || "(unnamed)") + "|" + ms.map((m) => m.name).join(","));
    });
    return out;
  });
  console.log(list.join("\n"));
  for (const entry of list) {
    const id = entry.split("|")[0];
    await page.evaluate((u) => { window.__pipeOpts.scene.getObjectByProperty("uuid", u).visible = false; }, id);
    await frames(page, 20);
    const f = `${outDir}/hide_${entry.split("|")[1].replace(/[^a-z0-9_]/gi, "_")}.png`;
    await page.screenshot({ path: f });
    await page.evaluate((u) => { window.__pipeOpts.scene.getObjectByProperty("uuid", u).visible = true; }, id);
  }
} finally { await browser.close(); server.close(); }
