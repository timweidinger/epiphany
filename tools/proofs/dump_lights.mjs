// Dumps every light in the running garage (type, world position and aim, linear color, intensity, range, decay,
// cone, size) plus emissive meshes and the environment, for night and dawn. Input for tools/blender/shell_lightmap.py.
// Usage: node tools/proofs/dump_lights.mjs <distDir> <out.json>
import fs from "node:fs";
import { launch, frames, startGarage } from "./clarity_lib.mjs";
const [dist, out] = process.argv.slice(2);
const { browser, page, server } = await launch(dist, { width: 960, height: 540 });
const result = {};
try {
  await startGarage(page);
  for (const tod of ["night", "dawn"]) {
    await page.evaluate((m) => window.__EPIPHANY__.setMorning(m === "dawn"), tod);
    await page.waitForTimeout(2500); await frames(page, 30);
    result[tod] = await page.evaluate(() => {
      const THREE = window.THREE, scene = window.__pipeOpts.scene;
      const lights = [], emissive = [];
      const p = new THREE.Vector3(), t = new THREE.Vector3();
      scene.updateMatrixWorld(true);
      scene.traverse((o) => {
        if (o.isLight) {
          if (!o.visible || o.intensity <= 0) return;
          o.getWorldPosition(p);
          const rec = { name: o.name || o.type, type: o.type, pos: p.toArray(), color: o.color.toArray(), intensity: o.intensity };
          if (o.target) { o.target.getWorldPosition(t); rec.target = t.toArray(); }
          if ("distance" in o) rec.distance = o.distance;
          if ("decay" in o) rec.decay = o.decay;
          if ("angle" in o) { rec.angle = o.angle; rec.penumbra = o.penumbra; }
          if (o.isRectAreaLight) { rec.width = o.width; rec.height = o.height; o.getWorldDirection(t); rec.dir = t.toArray(); }
          if (o.isHemisphereLight) rec.groundColor = o.groundColor.toArray();
          lights.push(rec);
        } else if (o.isMesh && o.visible && o.material && !Array.isArray(o.material) && o.material.emissive && o.material.emissiveIntensity > 0) {
          const e = o.material.emissive;
          if (e.r + e.g + e.b > 0.02) {
            o.getWorldPosition(p);
            emissive.push({ name: o.name, material: o.material.name, pos: p.toArray(), emissive: e.toArray(), emissiveIntensity: o.material.emissiveIntensity, hasMap: !!o.material.emissiveMap });
          }
        }
      });
      return { lights, emissive, environmentIntensity: scene.environmentIntensity, hasEnvironment: !!scene.environment, toneMappingExposure: window.__pipeOpts.renderer ? window.__pipeOpts.renderer.toneMappingExposure : null };
    });
  }
  fs.writeFileSync(out, JSON.stringify(result, null, 1));
  console.log("lights night", result.night.lights.length, "dawn", result.dawn.lights.length, "emissive", result.night.emissive.length);
} finally { await browser.close(); server.close(); }
