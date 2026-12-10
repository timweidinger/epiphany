// Local runtime test of the garage room lightmaps (tools/blender/shell_lightmap.py) before garage_shell.glb ships
// its own second UV set: rebuilds the bake's local planar UVs on the shell meshes in the page, applies the
// lightmap, and shoots raster before, raster after and path traced, with mean luma, for each state and view.
// Usage: node tools/proofs/shell_lightmap_test.mjs <distDir> <outDir> <localuv.json | -> [states] [views]
//   localuv.json comes from the bake run with LOCAL_UV=1 LOCAL_UV_JSON=<file>; the lightmaps and
//   assets/garage_shell_lightmap.json must be in <distDir>/assets.
// Views match epi-perf's grade-match shots (docs/epiphany/proofs/r22_grade/bench/grade_shot.mjs).
import fs from "node:fs";
import { launch, frames, startGarage } from "./clarity_lib.mjs";

const [dist, outDir, localUvPath, statesArg, viewsArg] = process.argv.slice(2);
fs.mkdirSync(outDir, { recursive: true });
// "-": use the second UV set garage_shell.glb ships (TEXCOORD_1); otherwise rebuild the bake's local test UVs
const localUv = localUvPath === "-" ? null : JSON.parse(fs.readFileSync(localUvPath, "utf8"));
const manifest = JSON.parse(fs.readFileSync(`${dist}/assets/garage_shell_lightmap.json`, "utf8"));
const VIEWS = { bench: [-0.05, 1.22, -1.98, -0.05, 0.92, -2.42], wide: [1.2, 1.6, 1.0, -0.4, 1.0, -2.4] };
const states = (statesArg || "night,dawn").split(",");
const views = (viewsArg || "wide,bench").split(",");
const W = Number(process.env.W || 960), H = Number(process.env.H || 540), SAMPLES = Number(process.env.SAMPLES || 48);

const { browser, page, server } = await launch(dist, { width: W, height: H });
const lumaPage = await browser.newPage();
async function luma(file) {
  const src = "data:image/png;base64," + fs.readFileSync(file).toString("base64");
  return lumaPage.evaluate(async (s) => {
    const img = new Image(); img.src = s; await img.decode();
    const c = document.createElement("canvas"); c.width = img.width; c.height = img.height;
    const g = c.getContext("2d"); g.drawImage(img, 0, 0);
    const d = g.getImageData(0, 0, c.width, c.height).data;
    let sum = 0;
    for (let i = 0; i < d.length; i += 4) sum += 0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2];
    return +(sum / (d.length / 4)).toFixed(1);
  }, src);
}
const results = {};
try {
  await startGarage(page);
  for (const st of states) {
    await page.evaluate((m) => window.__EPIPHANY__.setMorning(m === "dawn"), st);
    await page.waitForTimeout(2500);
    await page.evaluate(() => window.__shellLm && window.__shellLm.off());
    // Live mode: once garage_lighting.js applies the lightmap itself (applyShellLightmap), "after" is the game's
    // own frame and "before" strips the map and gives the environment back for one shot
    const live = await page.evaluate((names) => {
      const set = new Set(names), mats = [];
      window.__pipeOpts.scene.traverse((o) => {
        if (!o.isMesh) return;
        let n = o, hit = false;
        while (n && !hit) { hit = set.has(n.name); n = n.parent; }
        if (hit) (Array.isArray(o.material) ? o.material : [o.material]).forEach((m) => { if (m && m.lightMap) mats.push(m); });
      });
      window.__shellLmLive = mats;
      return mats.length;
    }, manifest.meshes);
    for (const v of views) {
      await page.evaluate((cam) => { window.__EPIPHANY__.setCameraMode("workbench"); window.__EPIPHANY__.setCustomCamera(...cam); }, VIEWS[v]);
      await page.waitForTimeout(5000);
      await frames(page, 45);
      const base = `${outDir}/${st}_${v}`;
      if (live) {
        await page.evaluate(() => window.__shellLmLive.forEach((m) => {
          m.userData.lmSaved = [m.lightMap, m.envMap, m.envMapIntensity];
          m.lightMap = null; m.envMap = null; m.envMapIntensity = 1; m.needsUpdate = true;
        }));
        await frames(page, 30);
      }
      await page.screenshot({ path: `${base}_raster_before.png`, timeout: 300000 });
      if (live) {
        await page.evaluate(() => window.__shellLmLive.forEach((m) => {
          [m.lightMap, m.envMap, m.envMapIntensity] = m.userData.lmSaved; m.needsUpdate = true;
        }));
      }
      // The path tracer skips the grade and tone maps at its own exposure, so give it the grade's current exposure
      // (GARAGE_EXPOSURE in game.html) to compare like for like
      await page.evaluate(async (n) => { const pt = window.__epiphanyPathTracer; pt.setDenoise(true); pt.setMaxSamples(n); pt.setExposure(window.__pipe.getStatus().exposure); await pt.enable(); await pt.renderSamples(n, { denoise: true }); }, SAMPLES);
      await frames(page, 2);
      await page.screenshot({ path: `${base}_pt.png`, timeout: 300000 });
      await page.evaluate(() => window.__epiphanyPathTracer.disable());
      // Apply the lightmap (rebuilding local UVs on first use), unless the game already does
      const applied = live ? [] : await page.evaluate(({ localUv, entry }) => {
        const THREE = window.THREE, scene = window.__pipeOpts.scene;
        if (!window.__shellLm) {
          const byName = {};
          if (localUv) localUv.planar.forEach((p) => { byName[p.mesh] = p; });
          else entry.meshes.forEach((m) => { byName[m] = "shipped"; });
          const meshes = [];
          scene.traverse((o) => {
            if (!o.isMesh) return;
            let n = o, hit = null;
            while (n && !hit) { hit = byName[n.name] || null; n = n.parent; }
            if (hit) meshes.push([o, hit]);
          });
          const rc = localUv ? localUv.roomCenter : null;
          const tmpA = new THREE.Vector3(), tmpB = new THREE.Vector3(), tmpC = new THREE.Vector3(), nrm = new THREE.Vector3(), ctr = new THREE.Vector3();
          const toB = (v) => [v.x, -v.z, v.y]; // glTF/three -> Blender axes
          const records = [];
          meshes.forEach(([o, p]) => {
            const mats = Array.isArray(o.material) ? o.material : [o.material];
            // The lightmap carries the environment's diffuse light through the openings, so the environment map
            // stops lighting these surfaces (they are rough: its specular share is small)
            const lmMats = mats.map((m) => { const c = m.clone(); c.name = m.name; c.envMapIntensity = 0; return c; });
            if (p === "shipped") {
              records.push({ o, oldGeo: o.geometry, newGeo: o.geometry, oldMat: o.material, newMat: Array.isArray(o.material) ? lmMats : lmMats[0], lmMats });
              return;
            }
            o.updateMatrixWorld(true);
            const geo = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry.clone();
            const pos = geo.attributes.position;
            const uv = new Float32Array(pos.count * 2);
            for (let i = 0; i < pos.count; i += 3) {
              tmpA.fromBufferAttribute(pos, i).applyMatrix4(o.matrixWorld);
              tmpB.fromBufferAttribute(pos, i + 1).applyMatrix4(o.matrixWorld);
              tmpC.fromBufferAttribute(pos, i + 2).applyMatrix4(o.matrixWorld);
              nrm.subVectors(tmpB, tmpA).cross(new THREE.Vector3().subVectors(tmpC, tmpA)).normalize();
              ctr.copy(tmpA).add(tmpB).add(tmpC).multiplyScalar(1 / 3);
              const nb = toB(nrm), cb = toB(ctr);
              const dc = [rc[0] - cb[0], rc[1] - cb[1], rc[2] - cb[2]];
              const dl = Math.hypot(dc[0], dc[1], dc[2]) || 1;
              const inward = (nb[0] * dc[0] + nb[1] * dc[1] + nb[2] * dc[2]) / dl > localUv.inwardDot;
              [tmpA, tmpB, tmpC].forEach((t, k) => {
                const b = toB(t);
                uv[(i + k) * 2] = p.origin[0] + (inward ? (b[p.axes[0]] - p.lo[0]) * p.scale : 0);
                uv[(i + k) * 2 + 1] = p.origin[1] + (inward ? (b[p.axes[1]] - p.lo[1]) * p.scale : 0);
              });
            }
            geo.setAttribute("uv1", new THREE.BufferAttribute(uv, 2));
            records.push({ o, oldGeo: o.geometry, newGeo: geo, oldMat: o.material, newMat: Array.isArray(o.material) ? lmMats : lmMats[0], lmMats });
          });
          const loader = new THREE.TextureLoader();
          window.__shellLm = {
            records, tex: {},
            async use(entry) {
              let t = this.tex[entry.file];
              if (!t) {
                t = await loader.loadAsync(entry.file);
                t.colorSpace = THREE.SRGBColorSpace;
                t.flipY = false; // glTF UV convention, as GLTFLoader sets for every texture
                t.channel = 1;
                this.tex[entry.file] = t;
              }
              this.records.forEach((r) => {
                r.lmMats.forEach((m) => {
                  m.lightMap = t; m.lightMapIntensity = entry.intensity; m.needsUpdate = true;
                  if (entry.debugRed) { m.color.setRGB(1, 0, 0); m.map = null; }
                });
                r.o.geometry = r.newGeo; r.o.material = r.newMat;
              });
            },
            off() { this.records.forEach((r) => { r.o.geometry = r.oldGeo; r.o.material = r.oldMat; }); },
          };
        }
        return window.__shellLm.use(entry).then(() => window.__shellLm.records.map((r) => r.o.name));
      }, { localUv, entry: Object.assign({ meshes: manifest.meshes }, manifest.states[st], { debugRed: !!process.env.DEBUG_RED }) });
      await frames(page, 45);
      await page.screenshot({ path: `${base}_raster_after.png`, timeout: 300000 });
      // EXPOSURES="1.06,2,3": the lightmapped frame again at each grade exposure, for calibrating against photos
      const sweep = {};
      for (const ex of (process.env.EXPOSURES || "").split(",").filter(Boolean).map(Number)) {
        await page.evaluate((e) => window.__EPIPHANY__.perf.setGrade({ exposure: e }), ex);
        await frames(page, 20);
        await page.screenshot({ path: `${base}_raster_after_exp${ex}.png`, timeout: 300000 });
        sweep[ex] = await luma(`${base}_raster_after_exp${ex}.png`);
      }
      if (Object.keys(sweep).length) await page.evaluate(() => window.__EPIPHANY__.perf.setGrade({ exposure: 1.06 }));
      if (!live) await page.evaluate(() => window.__shellLm.off());
      results[`${st}_${v}`] = { before: await luma(`${base}_raster_before.png`), after: await luma(`${base}_raster_after.png`), pt: await luma(`${base}_pt.png`), meshes: live || applied.length, live: !!live, exposureSweep: sweep };
      console.log(st, v, JSON.stringify(results[`${st}_${v}`]));
    }
  }
  fs.writeFileSync(`${outDir}/luma.json`, JSON.stringify(results, null, 1));
} finally { await browser.close(); server.close(); }
