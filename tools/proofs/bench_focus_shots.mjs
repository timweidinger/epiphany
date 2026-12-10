// Depth of field at the bench mat as the player sees it: standing at the bench in first person, the workbench
// station, and the station after eight wheel zoom notches; night and dawn. Prints the lens state for each shot.
// Usage: PLAYWRIGHT_PATH=... node tools/proofs/bench_focus_shots.mjs <distDir> <outPrefix>
import { launch, frames, startGarage } from "./clarity_lib.mjs";
const [dist, out] = process.argv.slice(2);
const { browser, page, server } = await launch(dist, { width: 1280, height: 854 });
const lens = () => page.evaluate(() => { const l = window.__epiphanyLookdev || {}; return { focus: l.focusDistance, aperture: l.apertureRange, closeFocusBlur: l.closeFocusBlur, sharpNear: l.sharpNear }; });
try {
  await startGarage(page);
  for (const tod of ["night", "dawn"]) {
    await page.evaluate((m) => { window.__EPIPHANY__.setMorning(m); }, tod === "dawn");
    await page.waitForTimeout(1500);
    // On foot, 0.7 m in front of the parts on the mat, looking down at them.
    await page.evaluate(() => {
      const E = window.__EPIPHANY__; E.clearCustomCamera(); E.setCameraMode("fp");
      const G = E.getScene(), c = new G.THREE.Vector3(); new G.THREE.Box3().setFromObject(G.scene.getObjectByName("assembly_mat")).getCenter(c);
      E.fp.setPose({ x: c.x, z: c.z + 0.72, yaw: 0, pitch: -0.62 });
    });
    await frames(page, 60);
    await page.screenshot({ path: `${out}_${tod}_standing.png` });
    console.log(tod, "standing", JSON.stringify(await lens()));
    await page.evaluate(() => window.__EPIPHANY__.setCameraMode("workbench"));
    await frames(page, 90);
    await page.screenshot({ path: `${out}_${tod}_station.png` });
    console.log(tod, "station", JSON.stringify(await lens()));
    // The wheel zooms at a station: eight notches in toward the mat under the cursor, then back out.
    await page.mouse.move(640, 560);
    for (let i = 0; i < 8; i++) { await page.mouse.wheel(0, -120); await frames(page, 4); }
    await frames(page, 60);
    await page.screenshot({ path: `${out}_${tod}_zoomed.png` });
    console.log(tod, "zoomed", JSON.stringify(await lens()));
    for (let i = 0; i < 12; i++) { await page.mouse.wheel(0, 120); await frames(page, 2); }
  }
} finally { await browser.close(); server.close(); }
