// Names what is under given screen points of a fixed garage camera: mesh, node chain up to the GLB root, and
// material. For object sweeps ("what is that?") before routing a fix to the file that owns the object.
// Usage: PICKS='[["name",[px,py,pz],[lx,ly,lz],[[u,v],...]]]' node tools/proofs/pick_objects.mjs <dist>
//   u, v are screen fractions (0..1 from the top-left); the camera is the same as tools/proofs/clarity_shots.mjs.
import { launch, frames, startGarage } from "./clarity_lib.mjs";

const [dist] = process.argv.slice(2);
const PICKS = JSON.parse(process.env.PICKS);
const { browser, page, server } = await launch(dist, { width: 1280, height: 720 });
try {
  await startGarage(page);
  for (const [name, pos, look, points] of PICKS) {
    await page.evaluate(({ pos, look }) => { window.__EPIPHANY__.setCameraMode("workbench"); window.__EPIPHANY__.setCustomCamera(...pos, ...look); }, { pos, look });
    await frames(page, 20);
    const hits = await page.evaluate((points) => {
      const THREE = window.THREE, { scene, camera } = window.__pipeOpts;
      const rc = new THREE.Raycaster();
      return points.map(([u, v]) => {
        rc.setFromCamera(new THREE.Vector2(u * 2 - 1, 1 - v * 2), camera);
        // Past the player's own hands and body, and only meshes that belong to a named model
        const named = (o) => { for (let n = o; n && n !== scene; n = n.parent) if (n.name) return true; return false; };
        const hit = rc.intersectObjects(scene.children, true).find((h) => h.distance > 0.4 && h.object.visible && h.object.isMesh && named(h.object));
        if (!hit) return { u, v, hit: null };
        const chain = [];
        for (let n = hit.object; n && n !== scene; n = n.parent) chain.push(n.name || "(unnamed)");
        const m = Array.isArray(hit.object.material) ? hit.object.material[hit.face ? hit.face.materialIndex : 0] : hit.object.material;
        return { u, v, chain: chain.join(" < "), material: m && m.name, point: hit.point.toArray().map((x) => +x.toFixed(3)) };
      });
    }, points);
    for (const h of hits) console.log(name, JSON.stringify(h));
  }
} finally { await browser.close(); server.close(); }
