/*
 * Epiphany Universal PBR Textures & Custom Photorealistic Shader System
 * Eliminates flat untextured MeshStandardMaterial / MeshPhysicalMaterial surfaces across
 * Act 1 Garage, Act 2 Home Supply Depot Lot, Act 2 Detroit Boardroom, and Act 3+ Factory Floor.
 *
 * Generates 512x512 seamless tileable procedural PBR texture triplets (albedoMod + normalMap +
 * roughnessMap) per material class, shared per scene rig with strict zero-leak disposal, and
 * injects idempotent WebGL2 GLSL shaders via onBeforeCompile (subsurface-wrap skin shading,
 * world-space multi-scale breakup, machined metal anisotropy/edge-wear, fabric velvet rim,
 * and dielectric Fresnel catch) while staying 100% compatible with three-gpu-pathtracer.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (root) root.EPIPHANY_PBR_SHADERS = api;
})(typeof globalThis !== "undefined" ? globalThis : window, function () {
  "use strict";

  const TEX_SIZE = 512;
  // This script's URL, captured while it loads, so workers can import the same generator.
  const SCRIPT_SRC = typeof document !== "undefined" && document.currentScript && document.currentScript.src ? document.currentScript.src : null;

  // Generates class textures off the main thread (about 1 s of CPU for all classes). Each worker loads this
  // file and runs the same seeded generator, so the pixels are identical to the synchronous path.
  function createFieldWorkerPool() {
    if (!SCRIPT_SRC || typeof Worker === "undefined" || typeof Blob === "undefined" || typeof URL === "undefined") return null;
    const code = "importScripts(" + JSON.stringify(SCRIPT_SRC) + ");var P=self.EPIPHANY_PBR_SHADERS;onmessage=function(e){" +
      "var id=e.data.id,size=e.data.size,c=P.MATERIAL_CLASSES[id],f=P.generateClassFields(id,size);" +
      "var n=P.buildNormalPixels(f.height,size,c.normalStrength),r=P.buildRoughnessPixels(f.rough,size,c).pixels,a=P.buildAlbedoPixels(f.albedo,size,c);" +
      "postMessage({n:n,r:r,a:a},[n.buffer,r.buffer,a.buffer]);};";
    const url = URL.createObjectURL(new Blob([code], { type: "text/javascript" }));
    const hc = typeof navigator !== "undefined" && navigator.hardwareConcurrency ? navigator.hardwareConcurrency : 2;
    const workers = [];
    try {
      for (let i = 0; i < Math.max(1, Math.min(3, hc - 1)); i++) {
        const w = new Worker(url);
        const queue = [];
        w.onmessage = function (e) { const job = queue.shift(); if (job) job.done(e.data); };
        w.onerror = function (e) { if (e && e.preventDefault) e.preventDefault(); while (queue.length) queue.shift().done(null); };
        workers.push({ w: w, queue: queue });
      }
    } catch (_e) {
      for (let i = 0; i < workers.length; i++) workers[i].w.terminate();
      URL.revokeObjectURL(url);
      return null;
    }
    let next = 0;
    return {
      run: function (id, size, done) {
        const slot = workers[next++ % workers.length];
        slot.queue.push({ done: done });
        slot.w.postMessage({ id: id, size: size });
      },
      terminate: function () {
        for (let i = 0; i < workers.length; i++) workers[i].w.terminate();
        URL.revokeObjectURL(url);
      }
    };
  }

  function fillPixels(size, r, g, b) {
    const out = new Uint8Array(size * size * 4);
    for (let i = 0; i < out.length; i += 4) { out[i] = r; out[i + 1] = g; out[i + 2] = b; out[i + 3] = 255; }
    return out;
  }

  function mkClass(id, shaderMode, rep, normalScale, normalStrength, rMean, rMin, rMax, aMin, aMax, tint, seed) {
    return Object.freeze({
      id: id,
      shaderMode: shaderMode,
      repeat: Object.freeze(rep),
      normalScale: normalScale,
      normalStrength: normalStrength,
      roughnessMean: rMean,
      roughnessMin: rMin,
      roughnessMax: rMax,
      albedoMin: aMin,
      albedoMax: aMax,
      albedoTint: Object.freeze(tint),
      seed: seed
    });
  }

  const MATERIAL_CLASSES = Object.freeze({
    brushed_metal:      mkClass("brushed_metal",      "aniso_metal",        [3, 3], 0.24, 2.1, 0.84, 0.68, 1.00, 234, 255, [0.99, 1.00, 1.012], 1013),
    cast_metal:         mkClass("cast_metal",         "aniso_metal",        [4, 4], 0.36, 2.9, 0.84, 0.66, 1.00, 224, 255, [0.99, 0.995, 1.00], 2027),
    painted_industrial: mkClass("painted_industrial", "world_breakup",      [3, 3], 0.20, 1.9, 0.86, 0.72, 0.99, 236, 255, [1.00, 1.00, 1.00],  3037),
    wood_grain:         mkClass("wood_grain",         "world_breakup",      [2, 2], 0.22, 1.85, 0.86, 0.72, 0.99, 234, 255, [1.006, 0.996, 0.985], 4049),
    fabric_weave:       mkClass("fabric_weave",       "fabric_velvet",      [6, 6], 0.38, 3.0, 0.90, 0.80, 1.00, 228, 255, [1.00, 1.00, 1.00],  5059),
    leather_grain:      mkClass("leather_grain",      "fabric_velvet",      [5, 5], 0.34, 2.7, 0.85, 0.70, 0.98, 226, 255, [1.006, 0.996, 0.984], 6067),
    skin_pores:         mkClass("skin_pores",         "skin_sss",           [5, 5], 0.22, 2.0, 0.88, 0.78, 0.98, 240, 255, [1.008, 0.994, 0.988], 7079),
    concrete_asphalt:   mkClass("concrete_asphalt",   "world_breakup",      [4, 4], 0.42, 3.2, 0.84, 0.66, 1.00, 220, 255, [0.996, 0.996, 0.992], 8087),
    rubber_epdm:        mkClass("rubber_epdm",        "world_breakup",      [5, 5], 0.32, 2.6, 0.89, 0.78, 1.00, 230, 255, [0.992, 0.996, 1.00], 9091),
    ceramic_plastic:    mkClass("ceramic_plastic",    "dielectric_fresnel", [3, 3], 0.16, 1.5, 0.88, 0.76, 0.99, 238, 255, [1.00, 1.00, 1.00], 10103)
  });

  const CLASS_NAMES = Object.freeze(Object.keys(MATERIAL_CLASSES));

  function clamp(v, lo, hi) {
    return v < lo ? lo : v > hi ? hi : v;
  }

  function makePermTable(seed) {
    const p = new Uint8Array(256);
    for (let i = 0; i < 256; i++) p[i] = i;
    let s = (seed >>> 0) || 1;
    for (let i = 255; i > 0; i--) {
      s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
      const j = s % (i + 1);
      const tmp = p[i];
      p[i] = p[j];
      p[j] = tmp;
    }
    const perm = new Uint8Array(512);
    for (let i = 0; i < 512; i++) perm[i] = p[i & 255];
    return perm;
  }

  // Exact periodic tileable bilinear value noise (0..1) where px and py divide TEX_SIZE.
  function tileNoise2D(xNorm, yNorm, px, py, perm) {
    const fx = xNorm * px;
    const fy = yNorm * py;
    const ix0 = Math.floor(fx);
    const iy0 = Math.floor(fy);
    const tx = fx - ix0;
    const ty = fy - iy0;
    const sx = tx * tx * (3.0 - 2.0 * tx);
    const sy = ty * ty * (3.0 - 2.0 * ty);

    const x0 = ((ix0 % px) + px) % px;
    const x1 = (x0 + 1) % px;
    const y0 = ((iy0 % py) + py) % py;
    const y1 = (y0 + 1) % py;

    const a = perm[(perm[x0 & 255] + (y0 & 255)) & 255] * (1.0 / 255.0);
    const b = perm[(perm[x1 & 255] + (y0 & 255)) & 255] * (1.0 / 255.0);
    const c = perm[(perm[x0 & 255] + (y1 & 255)) & 255] * (1.0 / 255.0);
    const d = perm[(perm[x1 & 255] + (y1 & 255)) & 255] * (1.0 / 255.0);

    const ab = a + (b - a) * sx;
    const cd = c + (d - c) * sx;
    return ab + (cd - ab) * sy;
  }

  function makeWorleyGrid(period, seed) {
    const count = period * period;
    const gx = new Float32Array(count);
    const gy = new Float32Array(count);
    let s = (seed >>> 0) || 17;
    for (let i = 0; i < count; i++) {
      s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
      gx[i] = 0.12 + 0.76 * ((s >>> 8) / 16777216.0);
      s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
      gy[i] = 0.12 + 0.76 * ((s >>> 8) / 16777216.0);
    }
    return { period: period, gx: gx, gy: gy };
  }

  function sampleWorley(xNorm, yNorm, grid, out) {
    const p = grid.period;
    const fx = xNorm * p;
    const fy = yNorm * p;
    const cx = Math.floor(fx);
    const cy = Math.floor(fy);
    let d1 = 9.0;
    let d2 = 9.0;
    const gx = grid.gx;
    const gy = grid.gy;

    for (let oy = -1; oy <= 1; oy++) {
      const ny = cy + oy;
      const wy = ((ny % p) + p) % p;
      const row = wy * p;
      for (let ox = -1; ox <= 1; ox++) {
        const nx = cx + ox;
        const wx = ((nx % p) + p) % p;
        const idx = row + wx;
        const dx = (nx + gx[idx]) - fx;
        const dy = (ny + gy[idx]) - fy;
        const dist2 = dx * dx + dy * dy;
        if (dist2 < d1) {
          d2 = d1;
          d1 = dist2;
        } else if (dist2 < d2) {
          d2 = dist2;
        }
      }
    }
    const f1 = Math.sqrt(d1);
    out[0] = f1;
    out[1] = Math.sqrt(d2) - f1;
  }

  function generateClassFields(classId, size) {
    const cfg = MATERIAL_CLASSES[classId] || MATERIAL_CLASSES.ceramic_plastic;
    const n = size * size;
    const height = new Float32Array(n);
    const rough = new Float32Array(n);
    const albedo = new Float32Array(n);
    const invSize = 1.0 / size;
    const perm = makePermTable(cfg.seed);
    const perm2 = makePermTable(cfg.seed + 7919);

    let worleyA = null;
    let worleyB = null;
    if (classId === "leather_grain") {
      worleyA = makeWorleyGrid(28, cfg.seed + 31);
      worleyB = makeWorleyGrid(10, cfg.seed + 97);
    } else if (classId === "skin_pores") {
      worleyA = makeWorleyGrid(32, cfg.seed + 53);
    } else if (classId === "concrete_asphalt") {
      worleyA = makeWorleyGrid(24, cfg.seed + 67);
    } else if (classId === "cast_metal") {
      worleyA = makeWorleyGrid(24, cfg.seed + 41);
    }

    const wOut = [0, 0];
    const wOutB = [0, 0];
    const TWO_PI = Math.PI * 2.0;

    for (let y = 0; y < size; y++) {
      const v = y * invSize;
      const row = y * size;
      for (let x = 0; x < size; x++) {
        const u = x * invSize;
        const idx = row + x;
        let h = 0.5;
        let r = 0.0;
        let a = 0.5;

        if (classId === "brushed_metal") {
          const s1 = tileNoise2D(u, v, 4, 128, perm);
          const s2 = tileNoise2D(u, v, 8, 256, perm2);
          const s3 = tileNoise2D(u, v, 2, 64, perm);
          const scratch = tileNoise2D(u, v, 32, 16, perm2);
          const oil = tileNoise2D(u, v, 4, 4, perm);
          h = s1 * 0.45 + s2 * 0.32 + s3 * 0.17 + scratch * 0.06;
          r = (s2 - 0.5) * 0.72 + (oil - 0.5) * 0.65 + (s1 - 0.5) * 0.35;
          a = s1 * 0.5 + s2 * 0.35 + oil * 0.15;
        } else if (classId === "cast_metal") {
          sampleWorley(u, v, worleyA, wOut);
          const pit = clamp(wOut[0] * 1.45, 0.0, 1.0);
          const n1 = tileNoise2D(u, v, 16, 16, perm);
          const n2 = tileNoise2D(u, v, 48, 48, perm2);
          const n3 = tileNoise2D(u, v, 128, 128, perm);
          const macro = tileNoise2D(u, v, 4, 4, perm2);
          h = pit * 0.32 + n1 * 0.24 + n2 * 0.24 + n3 * 0.20;
          r = (macro - 0.5) * 0.75 + (1.0 - pit - 0.5) * 0.55 + (n2 - 0.5) * 0.4;
          a = pit * 0.40 + macro * 0.35 + n2 * 0.25;
        } else if (classId === "painted_industrial") {
          const peel1 = tileNoise2D(u, v, 32, 32, perm);
          const peel2 = tileNoise2D(u, v, 64, 64, perm2);
          const scuff = tileNoise2D(u, v, 8, 8, perm);
          const smudge = tileNoise2D(u, v, 4, 4, perm2);
          h = peel1 * 0.55 + peel2 * 0.35 + scuff * 0.10;
          r = (smudge - 0.5) * 0.85 + (scuff - 0.5) * 0.55 + (peel2 - 0.5) * 0.25;
          a = smudge * 0.45 + scuff * 0.35 + peel1 * 0.20;
        } else if (classId === "wood_grain") {
          // Authentic fine natural timber fibers and subtle pores (zero artificial sine stripes)
          const grain1 = tileNoise2D(u, v, 4, 48, perm);
          const grain2 = tileNoise2D(u, v, 8, 128, perm2);
          const grain3 = tileNoise2D(u, v, 16, 256, perm);
          const pores = tileNoise2D(u, v, 24, 64, perm2);
          const wear = tileNoise2D(u, v, 4, 4, perm);
          h = grain1 * 0.38 + grain2 * 0.30 + grain3 * 0.18 + pores * 0.14;
          r = (wear - 0.5) * 0.68 + (grain1 - 0.5) * 0.44 + (grain2 - 0.5) * 0.28;
          a = grain1 * 0.44 + grain2 * 0.32 + wear * 0.24;
        } else if (classId === "fabric_weave") {
          const freq = 64.0;
          const gx = u * freq;
          const gy = v * freq;
          const warp = 0.5 + 0.5 * Math.sin(gx * TWO_PI);
          const weft = 0.5 + 0.5 * Math.sin(gy * TWO_PI);
          const twill = Math.sin((gx + gy) * Math.PI) >= 0.0
            ? (warp * 0.72 + weft * 0.28)
            : (weft * 0.72 + warp * 0.28);
          const fuzz = tileNoise2D(u, v, 128, 128, perm);
          const tension = tileNoise2D(u, v, 8, 8, perm2);
          h = twill * 0.68 + fuzz * 0.20 + tension * 0.12;
          r = (fuzz - 0.5) * 0.65 + (1.0 - twill - 0.5) * 0.48 + (tension - 0.5) * 0.45;
          a = twill * 0.56 + tension * 0.28 + fuzz * 0.16;
        } else if (classId === "leather_grain") {
          sampleWorley(u, v, worleyA, wOut);
          sampleWorley(u, v, worleyB, wOutB);
          const pebbleDome = Math.sqrt(clamp(wOut[1] * 2.4, 0.0, 1.0));
          const crease = clamp(wOutB[1] * 1.9, 0.0, 1.0);
          const micro = tileNoise2D(u, v, 64, 64, perm);
          const oil = tileNoise2D(u, v, 4, 4, perm2);
          h = pebbleDome * 0.64 + crease * 0.22 + micro * 0.14;
          r = (1.0 - pebbleDome - 0.42) * 0.75 + (oil - 0.5) * 0.55 + (micro - 0.5) * 0.25;
          a = pebbleDome * 0.55 + crease * 0.25 + oil * 0.20;
        } else if (classId === "skin_pores") {
          sampleWorley(u, v, worleyA, wOut);
          const poreDimple = clamp(wOut[0] * 1.65, 0.0, 1.0);
          const creaseA = tileNoise2D(u, v, 16, 48, perm);
          const creaseB = tileNoise2D(u, v, 48, 16, perm2);
          const micro = tileNoise2D(u, v, 96, 96, perm);
          const sebum = tileNoise2D(u, v, 4, 4, perm2);
          h = poreDimple * 0.42 + (creaseA + creaseB) * 0.21 + micro * 0.16;
          r = (sebum - 0.5) * 0.72 + (1.0 - poreDimple - 0.5) * 0.42 + (micro - 0.5) * 0.28;
          a = poreDimple * 0.38 + sebum * 0.34 + micro * 0.28;
        } else if (classId === "concrete_asphalt") {
          sampleWorley(u, v, worleyA, wOut);
          const agg = clamp(1.0 - wOut[0] * 1.15, 0.0, 1.0);
          const trowel = tileNoise2D(u, v, 8, 8, perm);
          const grit = tileNoise2D(u, v, 48, 48, perm2);
          const speckle = tileNoise2D(u, v, 128, 128, perm);
          const damp = tileNoise2D(u, v, 4, 4, perm2);
          h = agg * 0.32 + trowel * 0.22 + grit * 0.26 + speckle * 0.20;
          r = (damp - 0.5) * 0.85 + (trowel - 0.5) * 0.55 + (speckle - 0.5) * 0.38;
          a = agg * 0.30 + damp * 0.32 + grit * 0.22 + speckle * 0.16;
        } else if (classId === "rubber_epdm") {
          const stipple1 = tileNoise2D(u, v, 48, 48, perm);
          const stipple2 = tileNoise2D(u, v, 128, 128, perm2);
          const mold = tileNoise2D(u, v, 16, 16, perm);
          const dust = tileNoise2D(u, v, 6, 6, perm2);
          h = stipple1 * 0.44 + stipple2 * 0.36 + mold * 0.20;
          r = (dust - 0.5) * 0.82 + (stipple2 - 0.5) * 0.42 + (mold - 0.5) * 0.32;
          a = dust * 0.42 + stipple1 * 0.36 + stipple2 * 0.22;
        } else {
          const glaze = tileNoise2D(u, v, 12, 12, perm);
          const fine = tileNoise2D(u, v, 64, 64, perm2);
          const micro = tileNoise2D(u, v, 128, 128, perm);
          const hand = tileNoise2D(u, v, 4, 4, perm2);
          h = glaze * 0.52 + fine * 0.32 + micro * 0.16;
          r = (hand - 0.5) * 0.78 + (glaze - 0.5) * 0.45 + (fine - 0.5) * 0.25;
          a = hand * 0.45 + glaze * 0.35 + fine * 0.20;
        }

        height[idx] = h;
        rough[idx] = r;
        albedo[idx] = a;
      }
    }

    return { height: height, rough: rough, albedo: albedo, cfg: cfg };
  }

  function buildNormalPixels(height, size, strength) {
    const out = new Uint8Array(size * size * 4);
    const mask = size - 1;
    for (let y = 0; y < size; y++) {
      const ym = ((y - 1) & mask) * size;
      const y0 = y * size;
      const yp = ((y + 1) & mask) * size;
      for (let x = 0; x < size; x++) {
        const xm = (x - 1) & mask;
        const xp = (x + 1) & mask;
        const dx = (height[ym + xp] + 2.0 * height[y0 + xp] + height[yp + xp]) - (height[ym + xm] + 2.0 * height[y0 + xm] + height[yp + xm]);
        const dy = (height[yp + xm] + 2.0 * height[yp + x] + height[yp + xp]) - (height[ym + xm] + 2.0 * height[ym + x] + height[ym + xp]);
        const nx = -dx * strength;
        const ny = -dy * strength;
        const invLen = 1.0 / Math.sqrt(nx * nx + ny * ny + 1.0);
        const o = (y0 + x) * 4;
        out[o] = clamp(Math.round((nx * invLen * 0.5 + 0.5) * 255.0), 0, 255);
        out[o + 1] = clamp(Math.round((ny * invLen * 0.5 + 0.5) * 255.0), 0, 255);
        out[o + 2] = clamp(Math.round((invLen * 0.5 + 0.5) * 255.0), 128, 255);
        out[o + 3] = 255;
      }
    }
    return out;
  }

  function buildRoughnessPixels(rough, size, cfg) {
    const n = size * size;
    const out = new Uint8Array(n * 4);
    let sum = 0.0;
    for (let i = 0; i < n; i++) sum += rough[i];
    const mean = sum / n;
    const halfSpan = Math.min(cfg.roughnessMean - cfg.roughnessMin, cfg.roughnessMax - cfg.roughnessMean);
    const scale = Math.max(0.05, halfSpan * 1.45);
    let actualSum = 0.0;
    for (let i = 0; i < n; i++) {
      const val = clamp(cfg.roughnessMean + (rough[i] - mean) * scale, cfg.roughnessMin, cfg.roughnessMax);
      actualSum += val;
      const b = clamp(Math.round(val * 255.0), 0, 255);
      const o = i * 4;
      out[o] = b;
      out[o + 1] = b;
      out[o + 2] = b;
      out[o + 3] = 255;
    }
    return { pixels: out, actualMean: actualSum / n };
  }

  function buildAlbedoPixels(albedo, size, cfg) {
    const n = size * size;
    const out = new Uint8Array(n * 4);
    let minA = 1e9;
    let maxA = -1e9;
    for (let i = 0; i < n; i++) {
      if (albedo[i] < minA) minA = albedo[i];
      if (albedo[i] > maxA) maxA = albedo[i];
    }
    const invRange = maxA > minA + 1e-5 ? 1.0 / (maxA - minA) : 1.0;
    const lo = cfg.albedoMin;
    const span = cfg.albedoMax - lo;
    const tr = cfg.albedoTint[0];
    const tg = cfg.albedoTint[1];
    const tb = cfg.albedoTint[2];
    for (let i = 0; i < n; i++) {
      const base = lo + ((albedo[i] - minA) * invRange) * span;
      const o = i * 4;
      out[o] = clamp(Math.round(base * tr), 0, 255);
      out[o + 1] = clamp(Math.round(base * tg), 0, 255);
      out[o + 2] = clamp(Math.round(base * tb), 0, 255);
      out[o + 3] = 255;
    }
    return out;
  }

  function configureDataTexture(THREE, pixels, size, repeat, isSrgb, maxAniso) {
    const tex = new THREE.DataTexture(pixels, size, size, THREE.RGBAFormat, THREE.UnsignedByteType);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    if (tex.repeat && typeof tex.repeat.set === "function") tex.repeat.set(repeat[0], repeat[1]);
    tex.generateMipmaps = true;
    tex.minFilter = THREE.LinearMipmapLinearFilter;
    tex.magFilter = THREE.LinearFilter;
    tex.anisotropy = maxAniso;
    tex.flipY = false;
    if (isSrgb) {
      if (typeof THREE.SRGBColorSpace !== "undefined") tex.colorSpace = THREE.SRGBColorSpace;
      else if (typeof THREE.sRGBEncoding !== "undefined") tex.encoding = THREE.sRGBEncoding;
    } else if (typeof THREE.NoColorSpace !== "undefined") {
      tex.colorSpace = THREE.NoColorSpace;
    }
    tex.needsUpdate = true;
    if (typeof tex.updateMatrix === "function") tex.updateMatrix();
    return tex;
  }

  // Snake-case-safe material classification patterns (American English)
  const RE_OPTICAL_EXEMPT = /cornea|eye_cornea|glasses_lens|borosilicate|acrylic_tube|dyno_fluid|dyno_meniscus|gauge_glass|car_glass|moonlight_glass|glass_cnc_window|pvc_curtain|eyelash|hair_card|windshield|windscreen|(?:^|[^a-z])(glass|mirror|coffee)(?:[^a-z]|$)/i;
  const RE_EMISSIVE_DIFFUSER = /led_|_led(?:[^a-z]|$)|bulb|shop_tube|headlight|troffer|monitor_screen|(?:^|[^a-z])display(?:[^a-z]|$)|fixture|neon|beacon/i;
  // Printed, drawn or lens surfaces: the procedural breakup shaders would only add noise over text and
  // graphics, or streaks over glass, so these keep their own textures and get no class shader.
  const RE_PLAIN_SURFACE = /label|decal|sticker|poster|blueprint|graph_paper|(?:^|[^a-z])(paper|chart|charts|dial|lcd|tape)(?:[^a-z]|$)|car_glass|(?:^|[^a-z])lens(?:[^a-z]|$)|taillight|headlight/i;
  const CLASS_RULES = [
    // Specific shop items first: several were caught by broader words below (a bottle cap is not a hat,
    // a drive belt is not leather, a parts bin is not cast metal).
    ["rubber_epdm", /assembly_mat|esd_mat|serpentine|drive_belt|packing_foam|(?:^|[^a-z])foam(?:[^a-z]|$)/i, null],
    ["ceramic_plastic", /akro|(?:coolant|oil|radiator|fuel|filler)_cap|bezel|bottle|cleaner|overflow_tank|used_oil|(?:^|[^a-z])(drill|wire)(?:[^a-z]|$)|(?:^|[^a-z])wire_/i, /braid|steel|spine/i],
    ["painted_industrial", /tool_?chest|jerrycan|oil_tin|lubricant_spray|spray_paint|power_box|desk_lamp|lamp_arm/i, null],
    ["brushed_metal", /braided_steel|spring_steel|bronze|thermocouple_braid/i, null],
    ["cast_metal", /rusty|rusted/i, null],
    ["fabric_weave", /(?:^|[^a-z])(rag|towel|shoptowel)(?:[^a-z]|$)|shop_rag/i, null],
    ["skin_pores", /(?:^|[^a-z])(skin|flesh)(?:[^a-z]|$)|mat_face_|face_machinist|face_mechanic|face_carpenter|face_packer|face_exec|face_skin|head_skin|neck_skin|hand_skin/i, /leather|rubber|nitrile|boot|shoe/i],
    ["leather_grain", /leather|saddle|holster|briefcase|portfolio|upholstery|chair_leather|(?:^|[^a-z])(belt|boot|shoe)(?:[^a-z]|$)/i, /rubber|sole/i],
    ["rubber_epdm", /rubber|epdm|esd_mat|gasket|o_ring|oring|bumper|tread|nitrile|neoprene|silicone|weatherstrip|wiper|trimdark|trim_dark|(?:^|[^a-z])(tire|tyre|sole|hose|cable|cord|seal|grip)(?:[^a-z]|$)/i, null],
    ["fabric_weave", /fabric|cloth|wool|denim|cotton|hoodie|shirt|blouse|flannel|pants?|jeans?|jacket|blazer|torso|pocket_square|linen|cargo|collar|cuff|stitch|piping|canvas|carpet|curtain|towel|apron|beanie|lashline|eyebrow|(?:^|[^a-z])(hair|vest|suit|coat|tie|rug|cap|hat)(?:[^a-z]|$)/i, null],
    ["wood_grain", /walnut|maple|plywood|pallet|workbench|lumber|crate|plank|timber|mahogany|cedar|birch|paper|cardboard|binder|coastercork|(?:^|[^a-z])(wood|oak|pine|table|desk|cork|ash)(?:[^a-z]|$)/i, null],
    ["concrete_asphalt", /concrete|asphalt|cement|ceiling|drywall|plaster|mortar|stucco|sidewalk|pavement|tarmac|gravel|pillar|foundation|masonry|cinder|rawclay|coasterslate|(?:^|[^a-z])(floor|wall|brick|stone|slate|clay|curb|dirt|slab)(?:[^a-z]|$)/i, null],
    ["brushed_metal", /alum|aluminum|chrome|stainless|brass|copper|titanium|gold_metal|steel_tool|spindle|shaft|buckle|zipper|grommet|penbrass|pengunmetal|wirespine|machined|manifold|caliper|hinge|chuck|polished|(?:^|[^a-z])(bolt|screw|rim|cnc|rail|blade)(?:[^a-z]|$)/i, null],
    ["cast_metal", /truss|dark_metal|darkmetal|undercarriage|engine|anvil|girder|bollard|chassis|forged|gunmetal|conduit|exhaust|bracket|(?:^|[^a-z])(cast|iron|vise|beam|weld|pipe|duct|steel)(?:[^a-z]|$)/i, null],
    ["ceramic_plastic", /ceramic|glaze|porcelain|plastic|polymer|acrylic|nylon|bezel|monitor|laptop|ultrabook|keyboard|mouse|phone|glasses|frame|button|helmet|hardhat|crema|bin_blue|horn_button|(?:^|[^a-z])(mug|cup|abs|pvc|knob)(?:[^a-z]|$)/i, null],
    ["painted_industrial", /paint|powder|enamel|switchgear|cabinet|enclosure|toolbox|tool_red|pickup|truck|locker|shelf|forklift|robot|machine|press|lathe|fender|reflective_3m|(?:^|[^a-z])(car|door|panel|rack|cart|agv|mill)(?:[^a-z]|$)/i, null]
  ];

  function matchClassRules(tag) {
    for (let i = 0; i < CLASS_RULES.length; i++) {
      const r = CLASS_RULES[i];
      if (r[1].test(tag) && (!r[2] || !r[2].test(tag))) return r[0];
    }
    return null;
  }

  function rgbToHsl(r, g, b) {
    const max = Math.max(r, g, b);
    const min = Math.min(r, g, b);
    const l = (max + min) * 0.5;
    if (max === min) return { h: 0, s: 0, l: l };
    const d = max - min;
    const s = l > 0.5 ? d / (2.0 - max - min) : d / (max + min);
    let h = 0;
    if (max === r) h = (g - b) / d + (g < b ? 6.0 : 0.0);
    else if (max === g) h = (b - r) / d + 2.0;
    else h = (r - g) / d + 4.0;
    return { h: h / 6.0, s: s, l: l };
  }

  function isOpticalExemptMaterial(mat, meshName) {
    if (!mat) return true;
    if (!mat.isMeshStandardMaterial && !mat.isMeshPhysicalMaterial) return true;
    if (mat.depthWrite === false) return true;
    if (mat.transparent === true && typeof mat.opacity === "number" && mat.opacity < 0.80) return true;
    if (typeof mat.transmission === "number" && mat.transmission > 0.08) return true;
    if (typeof mat.alphaTest === "number" && mat.alphaTest > 0.05) return true;
    return RE_OPTICAL_EXEMPT.test(((mat.name || "") + " " + (meshName || "")).toLowerCase());
  }

  function classifyMaterial(mat, mesh) {
    const meshName = mesh && mesh.name ? mesh.name : "";
    const parentName = mesh && mesh.parent && mesh.parent.name ? mesh.parent.name : "";
    if (isOpticalExemptMaterial(mat, meshName)) return { classId: null, exempt: true, isEmissive: false };
    // Authored materials are complete: scan-based garage world (gw_), Act 1 story (act1_), or photoPbr extras.
    if ((mat.userData && mat.userData.photoPbr === true) || /^(gw|act1)_/i.test(mat.name || "")) return { classId: null, exempt: true, isEmissive: false };

    const matTag = (mat.name || "").toLowerCase();
    const fullTag = (matTag + " " + meshName + " " + parentName).toLowerCase();
    const emLum = mat.emissive
      ? (mat.emissive.r * 0.299 + mat.emissive.g * 0.587 + mat.emissive.b * 0.114) * (typeof mat.emissiveIntensity === "number" ? mat.emissiveIntensity : 1.0)
      : 0.0;
    if (emLum > 0.45 || RE_EMISSIVE_DIFFUSER.test(fullTag)) {
      return { classId: "ceramic_plastic", exempt: false, isEmissive: true };
    }

    const plain = RE_PLAIN_SURFACE.test(matTag);
    const byName = (matTag && matchClassRules(matTag)) || matchClassRules(fullTag);
    if (byName) return { classId: byName, exempt: false, isEmissive: false, plain: plain };
    if (plain) return { classId: "ceramic_plastic", exempt: false, isEmissive: false, plain: true };

    const metalness = typeof mat.metalness === "number" ? mat.metalness : 0.0;
    const roughness = typeof mat.roughness === "number" ? mat.roughness : 0.5;
    const c = mat.color || { r: 0.7, g: 0.7, b: 0.7 };
    const hsl = rgbToHsl(c.r, c.g, c.b);

    if (metalness >= 0.72 && roughness <= 0.44) return { classId: "brushed_metal", exempt: false, isEmissive: false };
    if (metalness >= 0.52 || (metalness >= 0.35 && roughness > 0.42)) return { classId: "cast_metal", exempt: false, isEmissive: false };
    if (metalness >= 0.16 && metalness < 0.55 && roughness >= 0.22 && roughness <= 0.68) return { classId: "painted_industrial", exempt: false, isEmissive: false };
    if (metalness <= 0.12 && roughness >= 0.28 && roughness <= 0.88 && hsl.h >= 0.035 && hsl.h <= 0.145 && hsl.s >= 0.16 && hsl.s <= 0.72 && hsl.l >= 0.08 && hsl.l <= 0.68) {
      return { classId: "wood_grain", exempt: false, isEmissive: false };
    }
    if (metalness <= 0.12 && roughness >= 0.68 && hsl.l <= 0.16) return { classId: "rubber_epdm", exempt: false, isEmissive: false };
    if (metalness <= 0.14 && roughness >= 0.56 && hsl.s <= 0.22) return { classId: "concrete_asphalt", exempt: false, isEmissive: false };
    if (metalness <= 0.08 && roughness >= 0.76) return { classId: "fabric_weave", exempt: false, isEmissive: false };
    if (metalness <= 0.18 && roughness >= 0.32 && roughness <= 0.62 && hsl.s >= 0.25) return { classId: "painted_industrial", exempt: false, isEmissive: false };
    return { classId: "ceramic_plastic", exempt: false, isEmissive: false };
  }

  const GLSL_NOISE_HELPERS =
    "varying vec3 vPbrWorldPos;\n" +
    "float pbrHash31(vec3 p){p=fract(p*0.1031);p+=dot(p,p.yzx+33.33);return fract((p.x+p.y)*p.z);}\n" +
    "float pbrNoise3(vec3 x){vec3 i=floor(x);vec3 f=fract(x);f=f*f*(3.0-2.0*f);" +
    "return mix(mix(mix(pbrHash31(i),pbrHash31(i+vec3(1,0,0)),f.x),mix(pbrHash31(i+vec3(0,1,0)),pbrHash31(i+vec3(1,1,0)),f.x),f.y)," +
    "mix(mix(pbrHash31(i+vec3(0,0,1)),pbrHash31(i+vec3(1,0,1)),f.x),mix(pbrHash31(i+vec3(0,1,1)),pbrHash31(i+vec3(1,1,1)),f.x),f.y),f.z);}";

  const VERT_WORLD_DECL = "varying vec3 vPbrWorldPos;";
  const VERT_WORLD_BODY =
    "{\nvec4 pbrWp=vec4(transformed,1.0);\n#ifdef USE_BATCHING\npbrWp=batchingMatrix*pbrWp;\n#endif\n#ifdef USE_INSTANCING\npbrWp=instanceMatrix*pbrWp;\n#endif\nvPbrWorldPos=(modelMatrix*pbrWp).xyz;\n}";

  const SHADER_FRAG_PATCHES = Object.freeze({
    skin_sss: Object.freeze({
      mapSnippet: "",
      roughnessSnippet:
        "{float skN=pbrNoise3(vPbrWorldPos*14.0)-0.5;roughnessFactor=clamp(roughnessFactor+skN*0.06,0.26,0.86);}",
      lightingSnippet:
        "{float pNdv=saturate(dot(geometryNormal,geometryViewDir));" +
        "vec3 pEn=reflectedLight.indirectDiffuse+reflectedLight.directDiffuse*0.38;" +
        "vec3 pSss=vec3(1.0,0.42,0.26);" +
        "reflectedLight.indirectDiffuse+=material.diffuseColor*pSss*pEn*(0.13*(1.0-pNdv)+0.055);" +
        "reflectedLight.indirectDiffuse+=pSss*(reflectedLight.indirectDiffuse+reflectedLight.directDiffuse*0.48)*pow(1.0-pNdv,3.1)*0.10;}"
    }),
    world_breakup: Object.freeze({
      mapSnippet:
        "{float pLo=pbrNoise3(vPbrWorldPos*0.65);float pHi=pbrNoise3(vPbrWorldPos*3.8);" +
        "diffuseColor.rgb*=(1.0+(pLo*0.65+pHi*0.35-0.5)*0.095);}",
      roughnessSnippet:
        "{float pRL=pbrNoise3(vPbrWorldPos*0.72+vec3(11.3,4.7,7.1));float pRH=pbrNoise3(vPbrWorldPos*4.2+vec3(2.1,8.9,3.3));" +
        "roughnessFactor=clamp(roughnessFactor+(pRL*0.55+pRH*0.45-0.5)*0.15,0.04,1.0);}",
      lightingSnippet: ""
    }),
    aniso_metal: Object.freeze({
      mapSnippet:
        "{diffuseColor.rgb*=(1.0+(pbrNoise3(vPbrWorldPos*vec3(2.4,16.0,2.4))-0.5)*0.065);}",
      roughnessSnippet:
        "{float pAn=pbrNoise3(vPbrWorldPos*vec3(3.5,22.0,3.5))-0.5;float pWr=pbrNoise3(vPbrWorldPos*1.6+vec3(5.2,1.7,9.4))-0.5;" +
        "roughnessFactor=clamp(roughnessFactor+pAn*0.09+pWr*0.07,0.04,0.96);}",
      lightingSnippet:
        "{float pNdv=saturate(dot(geometryNormal,geometryViewDir));float pGr=pow(1.0-pNdv,3.2);" +
        "float pSt=0.90+0.20*pbrNoise3(vPbrWorldPos*vec3(2.8,34.0,2.8));" +
        "reflectedLight.indirectSpecular*=(0.96+0.08*pSt);" +
        "reflectedLight.indirectSpecular+=reflectedLight.indirectSpecular*pGr*0.16*(1.0-material.roughness*0.65);}"
    }),
    fabric_velvet: Object.freeze({
      mapSnippet:
        "{diffuseColor.rgb*=(1.0+(pbrNoise3(vPbrWorldPos*3.2)-0.5)*0.075);}",
      roughnessSnippet:
        "{roughnessFactor=clamp(roughnessFactor+(pbrNoise3(vPbrWorldPos*4.5+vec3(3.7,6.1,1.9))-0.5)*0.11,0.25,1.0);}",
      lightingSnippet:
        "{float pNdv=saturate(dot(geometryNormal,geometryViewDir));" +
        "float pVel=pow(1.0-pNdv,3.8)*smoothstep(0.35,0.92,material.roughness);" +
        "vec3 pSt=mix(material.diffuseColor,vec3(0.45),0.14);" +
        "reflectedLight.indirectDiffuse+=pSt*(reflectedLight.indirectDiffuse+reflectedLight.directDiffuse*0.30)*pVel*0.14;}"
    }),
    dielectric_fresnel: Object.freeze({
      mapSnippet:
        "{diffuseColor.rgb*=(1.0+(pbrNoise3(vPbrWorldPos*2.2)-0.5)*0.055);}",
      roughnessSnippet:
        "{roughnessFactor=clamp(roughnessFactor+(pbrNoise3(vPbrWorldPos*5.2+vec3(7.3,2.9,4.1))-0.5)*0.09,0.04,1.0);}",
      lightingSnippet:
        "{float pNdv=saturate(dot(geometryNormal,geometryViewDir));" +
        "reflectedLight.indirectSpecular+=reflectedLight.indirectSpecular*pow(1.0-pNdv,4.2)*(1.0-material.roughness*0.70)*0.12;}"
    })
  });

  function patchShaderSource(shader, shaderMode) {
    const spec = SHADER_FRAG_PATCHES[shaderMode];
    if (!spec || !shader || typeof shader.vertexShader !== "string" || typeof shader.fragmentShader !== "string") return false;
    if (shader.fragmentShader.indexOf("vPbrWorldPos") !== -1) return false;
    if (shader.vertexShader.indexOf("#include <common>") === -1 || shader.vertexShader.indexOf("#include <project_vertex>") === -1) return false;
    if (shader.fragmentShader.indexOf("#include <common>") === -1) return false;

    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\n" + VERT_WORLD_DECL)
      .replace("#include <project_vertex>", "#include <project_vertex>\n" + VERT_WORLD_BODY);

    let frag = shader.fragmentShader.replace("#include <common>", "#include <common>\n" + GLSL_NOISE_HELPERS);
    if (spec.mapSnippet && frag.indexOf("#include <map_fragment>") !== -1) {
      frag = frag.replace("#include <map_fragment>", "#include <map_fragment>\n" + spec.mapSnippet);
    }
    if (spec.roughnessSnippet && frag.indexOf("#include <roughnessmap_fragment>") !== -1) {
      frag = frag.replace("#include <roughnessmap_fragment>", "#include <roughnessmap_fragment>\n" + spec.roughnessSnippet);
    }
    if (spec.lightingSnippet && frag.indexOf("#include <lights_fragment_end>") !== -1) {
      frag = frag.replace("#include <lights_fragment_end>", "#include <lights_fragment_end>\n" + spec.lightingSnippet);
    }
    shader.fragmentShader = frag;
    return true;
  }

  function installCustomPbrShader(mat, shaderMode) {
    if (!mat || !shaderMode || !SHADER_FRAG_PATCHES[shaderMode]) return false;
    if (!mat.userData) mat.userData = {};
    if (mat.userData.__epiphanyPbrShaderMode) return false;

    let prevKeyStr = "";
    if (typeof mat.customProgramCacheKey === "function") {
      try { prevKeyStr = String(mat.customProgramCacheKey() || ""); } catch (_e) { prevKeyStr = ""; }
    }
    if (prevKeyStr.indexOf("dyno_beer_lambert") !== -1) return false;

    const prevOnBeforeCompile = typeof mat.onBeforeCompile === "function" ? mat.onBeforeCompile : null;
    const prevKeyFn = typeof mat.customProgramCacheKey === "function" ? mat.customProgramCacheKey : null;
    const cacheTag = "epiphany_pbr_r15_" + shaderMode;

    mat.userData.__epiphanyPbrShaderMode = shaderMode;
    mat.customProgramCacheKey = function () {
      let base = "";
      if (prevKeyFn) {
        try { base = String(prevKeyFn.call(this) || ""); } catch (_e) { base = ""; }
      }
      return base ? base + "|" + cacheTag : cacheTag;
    };
    mat.onBeforeCompile = function (shader, renderer) {
      if (prevOnBeforeCompile) prevOnBeforeCompile.call(this, shader, renderer);
      patchShaderSource(shader, shaderMode);
    };
    mat.needsUpdate = true;
    return true;
  }

  // Skin, hair and eye shading lives in epiphany_human_shaders.js (bundled ahead of this file).
  function resolveHumanShaders() {
    if (typeof globalThis !== "undefined" && globalThis.EPIPHANY_HUMAN_SHADERS) return globalThis.EPIPHANY_HUMAN_SHADERS;
    if (typeof require === "function") {
      try { return require("./epiphany_human_shaders.js"); } catch (_e) { return null; }
    }
    return null;
  }

  let nextRigId = 1;

  function createScenePbrRig(opts) {
    const o = opts || {};
    const THREE = o.THREE || (typeof globalThis !== "undefined" ? globalThis.THREE : null);
    const renderer = o.renderer || null;
    const texSize = typeof o.texSize === "number" && (o.texSize & (o.texSize - 1)) === 0 ? o.texSize : TEX_SIZE;
    if (!THREE || typeof THREE.DataTexture !== "function") return null;

    let maxAniso = 8;
    if (renderer && renderer.capabilities && typeof renderer.capabilities.getMaxAnisotropy === "function") {
      maxAniso = Math.min(16, Math.max(1, renderer.capabilities.getMaxAnisotropy()));
    }

    const rigId = nextRigId++;
    const classCache = Object.create(null);
    const ownedTextures = [];
    const processedMatUuids = new Set();
    const attachedRecords = [];
    let disposed = false;
    let fieldPool = null, fieldPoolFailed = false, pendingFields = 0;
    const fieldWaiters = [];
    let syncFrame = 0;
    let lastChildCount = -1;
    const traverseStack = [];
    const humanLib = o.humanShaders === false ? null : resolveHumanShaders();
    const humanRig = humanLib ? humanLib.createHumanShaderRig({ THREE: THREE }) : null;

    const stats = {
      rigId: rigId,
      preset: o.preset || "default",
      texturesGenerated: 0,
      classesBuilt: 0,
      materialsEnriched: 0,
      mapsAdded: 0,
      normalsAdded: 0,
      roughnessAdded: 0,
      shadersInjected: 0,
      humanShaders: 0,
      exemptSkipped: 0
    };

    function getOrCreateClassMaps(classId) {
      if (disposed) return null;
      if (classCache[classId]) return classCache[classId];

      const cfg = MATERIAL_CLASSES[classId] || MATERIAL_CLASSES.ceramic_plastic;
      if (!fieldPool && !fieldPoolFailed && o.workers !== false) {
        fieldPool = createFieldWorkerPool();
        if (!fieldPool) fieldPoolFailed = true;
      }
      let normalPixels, roughRes, albedoPixels;
      if (fieldPool) {
        // Neutral placeholders until the worker returns: flat normal, the class's mean roughness (the generated
        // map's measured mean matches it to 1e-5) and the middle of its albedo range.
        const rv = Math.round(cfg.roughnessMean * 255), av = cfg.albedoMin + (cfg.albedoMax - cfg.albedoMin) / 2;
        normalPixels = fillPixels(texSize, 128, 128, 255);
        roughRes = { pixels: fillPixels(texSize, rv, rv, rv), actualMean: cfg.roughnessMean };
        albedoPixels = fillPixels(texSize, Math.min(255, Math.round(av * cfg.albedoTint[0])), Math.min(255, Math.round(av * cfg.albedoTint[1])), Math.min(255, Math.round(av * cfg.albedoTint[2])));
      } else {
        const fields = generateClassFields(cfg.id, texSize);
        normalPixels = buildNormalPixels(fields.height, texSize, cfg.normalStrength);
        roughRes = buildRoughnessPixels(fields.rough, texSize, cfg);
        albedoPixels = buildAlbedoPixels(fields.albedo, texSize, cfg);
      }

      const normalMap = configureDataTexture(THREE, normalPixels, texSize, cfg.repeat, false, maxAniso);
      const roughnessMap = configureDataTexture(THREE, roughRes.pixels, texSize, cfg.repeat, false, maxAniso);
      const albedoMap = configureDataTexture(THREE, albedoPixels, texSize, cfg.repeat, true, maxAniso);

      normalMap.name = "pbr_r15_" + cfg.id + "_normal";
      roughnessMap.name = "pbr_r15_" + cfg.id + "_roughness";
      albedoMap.name = "pbr_r15_" + cfg.id + "_albedo";

      ownedTextures.push(normalMap, roughnessMap, albedoMap);
      stats.texturesGenerated += 3;
      stats.classesBuilt += 1;

      const pack = {
        id: cfg.id,
        cfg: cfg,
        normalMap: normalMap,
        roughnessMap: roughnessMap,
        albedoMap: albedoMap,
        roughnessMean: roughRes.actualMean
      };
      classCache[cfg.id] = pack;
      if (fieldPool) {
        pendingFields += 1;
        fieldPool.run(cfg.id, texSize, function (res) {
          if (disposed) return;
          if (!res) {
            const f = generateClassFields(cfg.id, texSize);
            res = { n: buildNormalPixels(f.height, texSize, cfg.normalStrength), r: buildRoughnessPixels(f.rough, texSize, cfg).pixels, a: buildAlbedoPixels(f.albedo, texSize, cfg) };
          }
          normalMap.image.data = res.n; normalMap.needsUpdate = true;
          roughnessMap.image.data = res.r; roughnessMap.needsUpdate = true;
          albedoMap.image.data = res.a; albedoMap.needsUpdate = true;
          pendingFields -= 1;
          if (pendingFields === 0) {
            fieldPool.terminate(); fieldPool = null;
            const waiters = fieldWaiters.splice(0);
            for (let i = 0; i < waiters.length; i++) waiters[i]();
          }
        });
      }
      return pack;
    }

    function enrichMaterial(mat, mesh) {
      if (disposed || !mat || typeof mat !== "object") return false;
      if (!mat.isMeshStandardMaterial && !mat.isMeshPhysicalMaterial) return false;

      const matKey = mat.uuid || null;
      if (matKey && processedMatUuids.has(matKey)) return false;

      // Hair and eyes take a dedicated human shader and no procedural class maps.
      const humanKind = humanRig ? humanRig.classify(mat) : null;
      if (humanKind === "hair" || humanKind === "eye") {
        const patched = humanRig.apply(mat, humanKind);
        if (patched) {
          stats.shadersInjected += 1;
          stats.humanShaders += 1;
        }
        if (matKey) processedMatUuids.add(matKey);
        return patched;
      }

      const info = classifyMaterial(mat, mesh);
      if (info.exempt || !info.classId) {
        if (matKey) processedMatUuids.add(matKey);
        stats.exemptSkipped += 1;
        return false;
      }

      const pack = getOrCreateClassMaps(info.classId);
      if (!pack) return false;

      if (!mat.userData) mat.userData = {};
      const origRoughness = typeof mat.roughness === "number" ? mat.roughness : 0.5;
      const record = {
        mat: mat,
        addedMap: null,
        addedNormal: null,
        addedRoughness: null,
        origRoughness: origRoughness,
        origNormalScaleX: mat.normalScale ? mat.normalScale.x : 1.0,
        origNormalScaleY: mat.normalScale ? mat.normalScale.y : 1.0
      };

      let changed = false;

      if (!mat.map) {
        mat.map = pack.albedoMap;
        record.addedMap = pack.albedoMap;
        stats.mapsAdded += 1;
        changed = true;
      }

      // Human skin gets its micro-relief from the human skin shader, not from a tiled class map. Plain surfaces
      // (print, lenses, car glass) and near-mirror surfaces get no class relief either: on a near-mirror the
      // tiled normal map glints as white speckle.
      const classDetail = humanKind !== "skin" && !info.plain && origRoughness > 0.08;

      if (classDetail && !mat.normalMap && !mat.bumpMap) {
        mat.normalMap = pack.normalMap;
        record.addedNormal = pack.normalMap;
        let ns = pack.cfg.normalScale;
        if (info.isEmissive) ns = Math.min(ns, 0.12);
        else if (origRoughness <= 0.14) ns = Math.min(ns, 0.10);
        if (mat.normalScale && typeof mat.normalScale.set === "function") mat.normalScale.set(ns, ns);
        else if (THREE.Vector2) mat.normalScale = new THREE.Vector2(ns, ns);
        stats.normalsAdded += 1;
        changed = true;
      }

      if (classDetail && !mat.roughnessMap) {
        mat.roughnessMap = pack.roughnessMap;
        record.addedRoughness = pack.roughnessMap;
        const meanR = pack.roughnessMean > 0.1 ? pack.roughnessMean : pack.cfg.roughnessMean;
        mat.roughness = clamp(origRoughness / meanR, 0.04, 1.0);
        stats.roughnessAdded += 1;
        changed = true;
      }

      if (mat.isMeshPhysicalMaterial && info.classId === "fabric_weave" && typeof mat.sheen === "number" && mat.sheen > 0.05) {
        mat.sheen = 0.05;
      }

      if (humanKind === "skin" && info.classId === "skin_pores") {
        if (humanRig.apply(mat, "skin")) {
          stats.shadersInjected += 1;
          stats.humanShaders += 1;
          changed = true;
        }
      } else if (!info.isEmissive && !info.plain && installCustomPbrShader(mat, pack.cfg.shaderMode)) {
        stats.shadersInjected += 1;
        changed = true;
      }

      if (record.addedMap || record.addedNormal || record.addedRoughness) {
        attachedRecords.push(record);
      }

      if (changed) {
        mat.userData.__epiphanyPbrClass = pack.id;
        mat.userData.__epiphanyPbrRigId = rigId;
        mat.needsUpdate = true;
        stats.materialsEnriched += 1;
      }

      if (matKey) processedMatUuids.add(matKey);
      return changed;
    }

    function enrichRoot(rootObj) {
      if (disposed || !rootObj) return 0;
      let count = 0;
      if (rootObj.isMaterial) return enrichMaterial(rootObj, null) ? 1 : 0;

      traverseStack.length = 0;
      traverseStack.push(rootObj);
      while (traverseStack.length > 0) {
        const node = traverseStack.pop();
        if (!node) continue;
        if (node.material) {
          if (Array.isArray(node.material)) {
            for (let i = 0; i < node.material.length; i++) {
              if (enrichMaterial(node.material[i], node)) count++;
            }
          } else if (enrichMaterial(node.material, node)) {
            count++;
          }
        }
        const ch = node.children;
        if (ch && ch.length > 0) {
          for (let i = 0; i < ch.length; i++) traverseStack.push(ch[i]);
        }
      }
      return count;
    }

    function syncIncremental(sceneObj) {
      if (disposed || !sceneObj) return 0;
      syncFrame += 1;
      const childCount = Array.isArray(sceneObj.children) ? sceneObj.children.length : -1;
      const shouldScan =
        childCount !== lastChildCount ||
        syncFrame === 1 || syncFrame === 3 || syncFrame === 8 ||
        syncFrame === 18 || syncFrame === 35 || syncFrame === 60 ||
        (syncFrame % 45 === 0);
      if (!shouldScan) return 0;
      lastChildCount = childCount;
      return enrichRoot(sceneObj);
    }

    function getStatus() {
      return Object.assign({}, stats, { disposed: disposed, human: humanRig ? humanRig.getStatus() : null });
    }

    function dispose() {
      if (disposed) return;
      disposed = true;
      for (let i = 0; i < attachedRecords.length; i++) {
        const rec = attachedRecords[i];
        const mat = rec.mat;
        if (!mat) continue;
        if (rec.addedMap && mat.map === rec.addedMap) mat.map = null;
        if (rec.addedNormal && mat.normalMap === rec.addedNormal) {
          mat.normalMap = null;
          if (mat.normalScale && typeof mat.normalScale.set === "function") {
            mat.normalScale.set(rec.origNormalScaleX, rec.origNormalScaleY);
          }
        }
        if (rec.addedRoughness && mat.roughnessMap === rec.addedRoughness) {
          mat.roughnessMap = null;
          mat.roughness = rec.origRoughness;
        }
        if (mat.userData && mat.userData.__epiphanyPbrRigId === rigId) delete mat.userData.__epiphanyPbrRigId;
        mat.needsUpdate = true;
      }
      attachedRecords.length = 0;

      for (let i = 0; i < ownedTextures.length; i++) {
        if (ownedTextures[i] && typeof ownedTextures[i].dispose === "function") ownedTextures[i].dispose();
      }
      ownedTextures.length = 0;
      if (fieldPool) { fieldPool.terminate(); fieldPool = null; }
      pendingFields = 0;
      const waiters = fieldWaiters.splice(0);
      for (let i = 0; i < waiters.length; i++) waiters[i]();
      if (humanRig) humanRig.dispose();
      for (const k in classCache) delete classCache[k];
      processedMatUuids.clear();
    }

    return {
      rigId: rigId,
      getOrCreateClassMaps: getOrCreateClassMaps,
      enrichMaterial: enrichMaterial,
      enrichRoot: enrichRoot,
      syncIncremental: syncIncremental,
      getStatus: getStatus,
      // Resolves once every class texture requested so far holds its final pixels (immediately without workers).
      whenTexturesReady: function () { return pendingFields === 0 ? Promise.resolve() : new Promise(function (r) { fieldWaiters.push(r); }); },
      dispose: dispose
    };
  }

  return {
    TEX_SIZE: TEX_SIZE,
    MATERIAL_CLASSES: MATERIAL_CLASSES,
    CLASS_NAMES: CLASS_NAMES,
    SHADER_FRAG_PATCHES: SHADER_FRAG_PATCHES,
    classifyMaterial: classifyMaterial,
    isOpticalExemptMaterial: isOpticalExemptMaterial,
    generateClassFields: generateClassFields,
    buildNormalPixels: buildNormalPixels,
    buildRoughnessPixels: buildRoughnessPixels,
    buildAlbedoPixels: buildAlbedoPixels,
    patchShaderSource: patchShaderSource,
    installCustomPbrShader: installCustomPbrShader,
    createScenePbrRig: createScenePbrRig
  };
});
