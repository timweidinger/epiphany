// Dawn and night wide views of the contact AO decal rendered as the game does, with an explicit zero environment,
// and as unlit black (pure alpha darkening), to find what makes it bright.
// node tools/proofs/contact_ao_probe.mjs <dist> <outDir>
import fs from "node:fs";
import { launch, frames, startGarage } from "./clarity_lib.mjs";
const [dist, outDir] = process.argv.slice(2);
fs.mkdirSync(outDir, { recursive: true });
const { browser, page, server } = await launch(dist, { width: 1280, height: 720 });
try {
  await startGarage(page);
  for (const st of ["dawn", "night"]) {
    await page.evaluate((m) => window.__EPIPHANY__.setMorning(m), st === "dawn");
    await page.waitForTimeout(2500);
    await page.evaluate(() => { window.__EPIPHANY__.setCameraMode("workbench"); window.__EPIPHANY__.setCustomCamera(1.2, 1.6, 1.0, -0.4, 1.0, -2.4); });
    await page.waitForTimeout(4000);
    for (const mode of ["game", "envzero", "unlit", "hidden"]) {
      const info = await page.evaluate((mode) => {
        const THREE = window.THREE, scene = window.__pipeOpts.scene;
        const out = [];
        scene.traverse((o) => {
          if (!o.isMesh || !(o.name === "garage_contact_ao" || (o.parent && o.parent.name === "garage_contact_ao"))) return;
          if (!o.userData.aoOrig) o.userData.aoOrig = o.material;
          const m0 = o.userData.aoOrig;
          o.visible = mode !== "hidden";
          if (mode === "game") o.material = m0;
          else if (mode === "envzero") { const m = m0.clone(); m.envMap = scene.environment; m.envMapIntensity = 0; o.material = m; }
          else if (mode === "unlit") o.material = new THREE.MeshBasicMaterial({ map: m0.map, color: 0xffffff, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 });
          out.push({ type: m0.type, color: m0.color && m0.color.getHexString(), rough: m0.roughness, metal: m0.metalness, envI: m0.envMapIntensity, hasEnv: !!m0.envMap, emissive: m0.emissive && m0.emissive.getHexString(), blending: m0.blending, lightMap: !!m0.lightMap, aoMap: !!m0.aoMap });
        });
        return out;
      }, mode);
      if (mode === "game") console.log(st, JSON.stringify(info[0]));
      await frames(page, 25);
      await page.screenshot({ path: `${outDir}/${st}_${mode}.png` });
    }
    await page.evaluate(() => window.__pipeOpts.scene.traverse((o) => { if (o.userData.aoOrig) { o.material = o.userData.aoOrig; o.visible = true; } }));
  }
} finally { await browser.close(); server.close(); }
