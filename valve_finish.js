/*
 * Machined finish for the ThermoLock-82 valve parts (assets/thermolock82.glb).
 *
 * The baked part textures had metal albedos 3 to 8 times too dark (toy-gold brass) and lathe grooves about
 * 0.75 mm apart, which read as a vinyl record. Real fine turning feeds 0.1 to 0.2 mm per revolution: at hand
 * distance the single grooves are below a pixel and show up only as a highlight stretched along the axis.
 *
 * This keeps each part's geometry, UVs, occlusion and metalness, and replaces:
 *  - base color: measured metal reflectance (F0), with faint handling smudges;
 *  - normal map: real fine grooves along UV u (about 0.12 mm pitch at the parts' 23 to 50 mm per UV unit);
 *    the path tracer resolves them into streaked highlights by supersampling;
 *  - roughness map: machined base roughness with handling smudges and a few partial fingerprints.
 * No anisotropy: the path tracer ignores it, and in raster its lobe nearly doubled the brightness of the parts
 * under the bench lamp, so the aluminum and steel glowed white instead of reflecting the room.
 * Materials are flagged photoPbr so the procedural PBR rig leaves them alone.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (root) root.EPIPHANY_VALVE_FINISH = api;
})(typeof globalThis !== "undefined" ? globalThis : window, function () {
  "use strict";

  // Linear F0 reflectance, base roughness, and finish (turned grooves or sintered pores).
  const FINISHES = Object.freeze({
    Mat_CNC_6061_Aluminum: { f0: [0.86, 0.87, 0.88], rough: 0.22, finish: "turned" },
    Mat_316L_Stainless: { f0: [0.62, 0.59, 0.55], rough: 0.24, finish: "turned" },
    Mat_C36000_Brass: { f0: [0.91, 0.78, 0.42], rough: 0.24, finish: "turned" },
    Mat_Spring_Steel: { f0: [0.53, 0.51, 0.50], rough: 0.30, finish: "turned" },
    Mat_Burnished_Copper: { f0: [0.80, 0.52, 0.42], rough: 0.30, finish: "turned" },
    Mat_SAE841_Bronze: { f0: [0.55, 0.38, 0.24], rough: 0.55, finish: "sintered" }
  });

  // Parts whose finish differs from their shared material. The housing is Type III hard anodized 6061: the
  // oxide is a dark gray dielectric (alumina, IOR about 1.65) with a satin sheen, not bare bright metal.
  const PART_FINISHES = Object.freeze({
    part_01: { material: "Mat_CNC_6061_Aluminum", albedo: [0.035, 0.034, 0.033], ior: 1.65, rough: 0.30, finish: "turned", normal: 0.5 }
  });

  const ROUGH_RANGE = 2.0;

  function rng(seed) {
    let s = seed;
    return function () { s = (s * 16807) % 2147483647; return s / 2147483647; };
  }

  function noise2(seed, cells) {
    const r = rng(seed), g = new Float32Array(cells * cells);
    for (let i = 0; i < g.length; i++) g[i] = r();
    const at = function (x, y) { return g[(((y % cells) + cells) % cells) * cells + (((x % cells) + cells) % cells)]; };
    return function (u, v) {
      const fx = u * cells, fy = v * cells, ix = Math.floor(fx), iy = Math.floor(fy);
      let tx = fx - ix, ty = fy - iy;
      tx = tx * tx * (3 - 2 * tx); ty = ty * ty * (3 - 2 * ty);
      const a = at(ix, iy) + (at(ix + 1, iy) - at(ix, iy)) * tx;
      const b = at(ix, iy + 1) + (at(ix + 1, iy + 1) - at(ix, iy + 1)) * tx;
      return a + (b - a) * ty;
    };
  }

  function dataTexture(THREE, w, h, fn, srgb) {
    const px = new Uint8Array(w * h * 4);
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const c = fn(x / w, y / h, x, y), o = (y * w + x) * 4;
        for (let k = 0; k < 3; k++) px[o + k] = Math.round(Math.min(1, Math.max(0, c[k])) * 255);
        px[o + 3] = 255;
      }
    }
    const t = new THREE.DataTexture(px, w, h, THREE.RGBAFormat, THREE.UnsignedByteType);
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.generateMipmaps = true;
    t.minFilter = THREE.LinearMipmapLinearFilter;
    t.magFilter = THREE.LinearFilter;
    t.anisotropy = 8;
    if (srgb && THREE.SRGBColorSpace) t.colorSpace = THREE.SRGBColorSpace;
    t.needsUpdate = true;
    return t;
  }

  // Shared handling marks in UV space: soft smudges and two partial fingerprints (ridges about 0.5 mm apart).
  function handlingField() {
    const big = noise2(211, 5), mid = noise2(223, 17), fine = noise2(227, 120);
    const r = rng(229), prints = [];
    for (let i = 0; i < 2; i++) prints.push({ u: 0.2 + r() * 0.6, v: 0.2 + r() * 0.6, a: 0.16 + r() * 0.05, b: 0.22 + r() * 0.05, rot: r() * Math.PI });
    return function (u, v) {
      const smudge = Math.max(0, Math.min(1, (big(u, v) * 0.65 + mid(u, v) * 0.35 - 0.55) * 3.5));
      let print = 0;
      for (let i = 0; i < prints.length; i++) {
        const p = prints[i];
        let du = u - p.u, dv = v - p.v;
        du -= Math.round(du); dv -= Math.round(dv);
        const cu = Math.cos(p.rot) * du + Math.sin(p.rot) * dv, cv = -Math.sin(p.rot) * du + Math.cos(p.rot) * dv;
        const d = Math.sqrt((cu / p.a) * (cu / p.a) + (cv / p.b) * (cv / p.b));
        if (d < 1) {
          const ridge = 0.5 + 0.5 * Math.sin(d * p.a * 2 * Math.PI / 0.017 + mid(u * 3, v * 3) * 4);
          print = Math.max(print, ridge * Math.pow(1 - d, 0.7) * (0.4 + 0.6 * mid(u * 2, v * 2)));
        }
      }
      return { smudge: smudge, print: print, fine: fine(u, v) };
    };
  }

  let cache = null;
  function sharedTextures(THREE) {
    if (cache && cache.THREE === THREE) return cache;
    const hand = handlingField();
    const depth = noise2(233, 64), chat = noise2(239, 16);
    // Turned grooves: 4 px pitch on a 1024 px tall map, a scalloped tool-nose profile (slope up to about 7
    // degrees), groove depth varying slowly with the feed, and faint chatter around the circumference.
    const turnedNormal = dataTexture(THREE, 128, 1024, function (u, v, x, y) {
      const t = (y % 4 + 0.5) / 4 - 0.5;
      const k = 0.24 * (0.7 + 0.6 * depth(u * 0.25, v));
      const sy = k * t;
      const sx = 0.02 * (chat(u, v * 4) - 0.5);
      const inv = 1 / Math.sqrt(sx * sx + sy * sy + 1);
      return [-sx * inv * 0.5 + 0.5, -sy * inv * 0.5 + 0.5, inv * 0.5 + 0.5];
    }, false);
    const pores = noise2(241, 160), pores2 = noise2(251, 48);
    const sinteredNormal = dataTexture(THREE, 256, 256, function (u, v) {
      const e = 1 / 256;
      const h = function (a, b) { return Math.pow(pores(a, b), 3) * 0.7 + pores2(a, b) * 0.3; };
      const sx = (h(u + e, v) - h(u - e, v)) * 0.8, sy = (h(u, v + e) - h(u, v - e)) * 0.8;
      const inv = 1 / Math.sqrt(sx * sx + sy * sy + 1);
      return [-sx * inv * 0.5 + 0.5, -sy * inv * 0.5 + 0.5, inv * 0.5 + 0.5];
    }, false);
    // Roughness multiplier, stored as multiplier / ROUGH_RANGE in G (three reads roughness from G); B and R stay 1.
    const roughMap = dataTexture(THREE, 512, 512, function (u, v) {
      const hm = hand(u, v);
      const m = 1 + 0.08 * (hm.fine - 0.5) + 0.45 * hm.smudge + 0.3 * hm.print;
      return [1, m / ROUGH_RANGE, 1];
    }, false);
    // Albedo tint: oil films lower the reflection very slightly where hands touched.
    const tintMap = dataTexture(THREE, 512, 512, function (u, v) {
      const hm = hand(u, v);
      const g = 0.985 + 0.015 * (hm.fine - 0.5) - 0.03 * hm.smudge - 0.02 * hm.print;
      return [g, g, g];
    }, true);
    cache = { THREE: THREE, turnedNormal: turnedNormal, sinteredNormal: sinteredNormal, roughMap: roughMap, tintMap: tintMap };
    return cache;
  }

  function finishFor(mat, partName) {
    const name = (mat && mat.name) || "";
    const part = String(partName || "").match(/^part_\d+/);
    const pf = part && PART_FINISHES[part[0]];
    if (pf && name.indexOf(pf.material) === 0) return pf;
    for (const k in FINISHES) if (name.indexOf(k) === 0) return FINISHES[k];
    return null;
  }

  // Returns the material to use: the same object when it is already physical, otherwise a physical copy
  // (the housing's IOR needs MeshPhysicalMaterial). Materials without a known finish are returned unchanged.
  function apply(THREE, mat, partName) {
    const f = finishFor(mat, partName);
    if (!f || !mat.isMeshStandardMaterial) return mat;
    let m = mat;
    if (!mat.isMeshPhysicalMaterial) {
      m = new THREE.MeshPhysicalMaterial();
      THREE.MeshStandardMaterial.prototype.copy.call(m, mat);
    }
    const tex = sharedTextures(THREE);
    m.map = tex.tintMap;
    const base = f.albedo || f.f0;
    m.color.setRGB(base[0] / 0.985, base[1] / 0.985, base[2] / 0.985);
    m.normalMap = f.finish === "turned" ? tex.turnedNormal : tex.sinteredNormal;
    m.normalScale.set(f.normal || 1, f.normal || 1);
    m.roughnessMap = tex.roughMap;
    m.roughness = Math.min(1, f.rough * ROUGH_RANGE);
    m.metalness = f.albedo ? 0 : 1;
    if (f.ior) m.ior = f.ior;
    m.anisotropy = 0;
    m.userData = Object.assign({}, m.userData, { photoPbr: true, valveFinish: true });
    m.needsUpdate = true;
    return m;
  }

  return { FINISHES: FINISHES, PART_FINISHES: PART_FINISHES, ROUGH_RANGE: ROUGH_RANGE, apply: apply, finishFor: finishFor };
});
