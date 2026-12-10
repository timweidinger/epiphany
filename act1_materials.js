// Act 1 story materials shared by the garage and the discovery sequence: coolant (ethylene glycol with
// green dye) and the thin glass that holds it. Everything uses standard physical properties so the path
// tracer, which ignores onBeforeCompile, renders the same liquid.
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.EPIPHANY_ACT1_MATERIALS = factory();
})(typeof globalThis !== "undefined" ? globalThis : window, function () {
  "use strict";

  // 50/50 glycol and water: IOR about 1.38. Dyed green coolant is clear enough to see through a 5 cm
  // column, which reads vivid green and darkens toward its edges; a thin film reads nearly clear.
  const COOLANT = Object.freeze({ ior: 1.38, attenuationColor: 0x2fc95a, attenuationDistance: 0.08, roughness: 0.03 });

  // A transmissive liquid. thickness is the typical path through it in meters (a column's diameter, a
  // drop's height, a puddle's depth).
  function createCoolantMaterial(THREE, opts) {
    const o = opts || {};
    return new THREE.MeshPhysicalMaterial({
      name: o.name || "act1_coolant",
      color: 0xffffff,
      metalness: 0.0,
      roughness: COOLANT.roughness,
      transmission: 1.0,
      ior: COOLANT.ior,
      thickness: typeof o.thickness === "number" ? o.thickness : 0.05,
      attenuationColor: new THREE.Color(COOLANT.attenuationColor),
      attenuationDistance: COOLANT.attenuationDistance,
      specularIntensity: 1.0,
      side: THREE.FrontSide
    });
  }

  // Raster glass around a transmissive liquid. three.js cannot show one transmissive object through
  // another, so the glass is drawn after the transmission pass as a reflective shell: its reflections are
  // added in full, and it dims what is behind it only slightly, more at grazing angles where the wall is
  // seen edge on. The path tracer keeps its own fully transmissive glass.
  function createThinGlassMaterial(THREE, opts) {
    const o = opts || {};
    const mat = new THREE.MeshPhysicalMaterial({
      name: o.name || "act1_thin_glass",
      color: 0x000000,
      metalness: 0.0,
      roughness: 0.02,
      ior: 1.52,
      specularIntensity: 1.0,
      transparent: true,
      depthWrite: false,
      blending: THREE.CustomBlending,
      blendSrc: THREE.OneFactor,
      blendDst: THREE.OneMinusSrcAlphaFactor,
      side: THREE.FrontSide
    });
    mat.customProgramCacheKey = function () { return "act1_thin_glass_v1"; };
    mat.onBeforeCompile = function (shader) {
      shader.fragmentShader = shader.fragmentShader.replace(
        "#include <opaque_fragment>",
        "#include <opaque_fragment>\n" +
        "{float tgNdv=saturate(dot(normalize(vNormal),normalize(vViewPosition)));" +
        "gl_FragColor.a=0.05+0.55*pow(1.0-tgNdv,3.0);}"
      );
    };
    return mat;
  }

  // Gas bubbles inside a liquid. Seen from outside, total internal reflection makes a bubble's rim a bright
  // silver ring while its middle passes the light behind it. Bubbles must stay opaque so three.js renders them
  // into the transmission pass and the coolant around them tints and refracts them; the middle is darkened so
  // the liquid's color dominates there.
  function createBubbleMaterial(THREE) {
    const mat = new THREE.MeshPhysicalMaterial({
      name: "act1_bubble",
      color: 0xe8efe9,
      metalness: 1.0,
      roughness: 0.06
    });
    mat.customProgramCacheKey = function () { return "act1_bubble_v1"; };
    mat.onBeforeCompile = function (shader) {
      shader.fragmentShader = shader.fragmentShader.replace(
        "#include <opaque_fragment>",
        "{float bNdv=saturate(dot(normalize(vNormal),normalize(vViewPosition)));" +
        "outgoingLight*=mix(1.0,0.18,smoothstep(0.35,0.85,bNdv));}\n#include <opaque_fragment>"
      );
    };
    return mat;
  }

  // Dried UV dye: an irregular patch with a brighter rim where the liquid dried last (the coffee-ring effect),
  // stretched along v when it ran downhill. Alpha only, tileable is not needed: one patch per quad.
  function createDyeStainTexture(THREE, opts) {
    const o = opts || {};
    const n = o.size || 128;
    let seed = o.seed || 11;
    const rnd = function () { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
    const lobes = [];
    for (let i = 0; i < 7; i++) lobes.push({ a: rnd() * Math.PI * 2, r: 0.05 + rnd() * 0.09, f: 2 + Math.floor(rnd() * 5) });
    for (let i = 0; i < 6; i++) lobes.push({ a: rnd() * Math.PI * 2, r: 0.006 + rnd() * 0.01, f: 9 + Math.floor(rnd() * 14) });
    const px = new Uint8Array(n * n * 4);
    for (let y = 0; y < n; y++) {
      for (let x = 0; x < n; x++) {
        const u = x / (n - 1) - 0.5, v = y / (n - 1) - 0.5;
        const ang = Math.atan2(v, u);
        let edge = 0.36;
        for (let i = 0; i < lobes.length; i++) edge += lobes[i].r * 0.25 * Math.sin(ang * lobes[i].f + lobes[i].a);
        const d = Math.sqrt(u * u + v * v) / Math.max(0.12, edge);
        const body = d < 1 ? 0.45 + 0.1 * rnd() : 0;
        const rim = Math.exp(-Math.pow((d - 0.93) / 0.06, 2));
        const a = Math.min(1, body + 0.75 * rim * (d < 1.05 ? 1 : 0));
        const p = (y * n + x) * 4;
        px[p] = px[p + 1] = px[p + 2] = 255;
        px[p + 3] = Math.round(a * 255);
      }
    }
    const tex = new THREE.DataTexture(px, n, n, THREE.RGBAFormat, THREE.UnsignedByteType);
    tex.generateMipmaps = true;
    tex.minFilter = THREE.LinearMipmapLinearFilter;
    tex.magFilter = THREE.LinearFilter;
    tex.name = "act1_dye_stain";
    tex.needsUpdate = true;
    return tex;
  }

  // UV-reactive dye (fluorescein): invisible under room light, a yellow-green glow where the UV flashlight's
  // cone reaches it in the dark. uniforms are shared by every dye material, so one setLight() drives them all.
  // Raster only: the path tracer ignores ShaderMaterial, so give it an emissive standard twin if it must show.
  function createUvDye(THREE) {
    const uniforms = {
      uPos: { value: new THREE.Vector3() },
      uDir: { value: new THREE.Vector3(0, 0, -1) },
      uOn: { value: 0 },
      uCos: { value: Math.cos(0.36) },
      uDark: { value: 0 }
    };
    let stain = null;

    function material(opts) {
      const o = opts || {};
      if (!o.map && !stain) stain = createDyeStainTexture(THREE);
      const map = o.map || stain;
      const m = new THREE.ShaderMaterial({
        name: "act1_uvdye",
        transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
        polygonOffset: true, polygonOffsetFactor: -4,
        uniforms: Object.assign({ uMap: { value: map }, uGain: { value: typeof o.gain === "number" ? o.gain : 1 } }, uniforms),
        vertexShader: "varying vec3 vW; varying vec2 vUv; void main(){ vUv = uv; vec4 w = modelMatrix * vec4(position,1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }",
        fragmentShader: [
          "uniform vec3 uPos; uniform vec3 uDir; uniform float uOn; uniform float uCos; uniform float uDark; uniform float uGain; uniform sampler2D uMap; varying vec3 vW; varying vec2 vUv;",
          "void main(){",
          "  vec3 L = vW - uPos; float d = length(L); float c = dot(L / max(d, 0.0001), uDir);",
          "  float cone = smoothstep(uCos, uCos + 0.045, c) / (1.0 + d * d * 0.55);",
          "  float g = texture2D(uMap, vUv).a * cone * uOn * uDark * uGain;",
          "  gl_FragColor = vec4(vec3(0.62, 1.0, 0.12) * g * 2.6, g);",
          "}"
        ].join("\n")
      });
      m.userData.act1NoDim = true;
      return m;
    }

    function setLight(s) {
      if (typeof s.on === "number") uniforms.uOn.value = s.on;
      if (typeof s.dark === "number") uniforms.uDark.value = s.dark;
      if (typeof s.cosAngle === "number") uniforms.uCos.value = s.cosAngle;
      if (s.position) uniforms.uPos.value.copy(s.position);
      if (s.direction) uniforms.uDir.value.copy(s.direction);
    }

    function dispose() { if (stain) stain.dispose(); stain = null; }

    return { uniforms: uniforms, material: material, setLight: setLight, dispose: dispose };
  }

  // A liquid stain on an absorbent surface (coolant on cardboard). map alpha is wetness. Soaked-in liquid only
  // darkens the surface and stays matte; only where the alpha is high (fresh liquid still standing on top) does
  // it turn glossy and pick up a clear coat. Pair it with a map whose color is the darkening tint, about 0.2x the
  // surface color with a faint dye hue, so alpha blending darkens the surface rather than painting over it.
  function createWetStainMaterial(THREE, opts) {
    const o = opts || {};
    const mat = new THREE.MeshPhysicalMaterial({
      name: o.name || "act1_stain",
      map: o.map || null,
      color: 0xffffff,
      roughness: 0.78,
      metalness: 0.0,
      clearcoat: 1.0,
      clearcoatRoughness: 0.06,
      transparent: true,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -2
    });
    mat.customProgramCacheKey = function () { return "act1_wet_stain_v1"; };
    mat.onBeforeCompile = function (shader) {
      shader.fragmentShader = shader.fragmentShader
        .replace(
          "#include <roughnessmap_fragment>",
          "#include <roughnessmap_fragment>\nfloat act1Pool = smoothstep(0.6, 0.9, diffuseColor.a);\nroughnessFactor = mix(roughnessFactor, 0.12, act1Pool);"
        )
        .replace(
          "#include <lights_physical_fragment>",
          "#include <lights_physical_fragment>\n#ifdef USE_CLEARCOAT\nmaterial.clearcoat *= act1Pool;\n#endif"
        );
    };
    return mat;
  }

  // Small procedural texture helper: fn(u, v) returns [r, g, b] in 0..1 (sRGB for color maps, linear data
  // otherwise). Tileable inputs come from the caller; textures repeat.
  function makeTexture(THREE, n, fn, srgb) {
    const px = new Uint8Array(n * n * 4);
    for (let y = 0; y < n; y++) {
      for (let x = 0; x < n; x++) {
        const c = fn(x / n, y / n);
        const o = (y * n + x) * 4;
        px[o] = Math.round(Math.min(1, Math.max(0, c[0])) * 255);
        px[o + 1] = Math.round(Math.min(1, Math.max(0, c[1])) * 255);
        px[o + 2] = Math.round(Math.min(1, Math.max(0, c[2])) * 255);
        px[o + 3] = 255;
      }
    }
    const tex = new THREE.DataTexture(px, n, n, THREE.RGBAFormat, THREE.UnsignedByteType);
    tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
    tex.generateMipmaps = true;
    tex.minFilter = THREE.LinearMipmapLinearFilter;
    tex.magFilter = THREE.LinearFilter;
    if (srgb && THREE.SRGBColorSpace) tex.colorSpace = THREE.SRGBColorSpace;
    tex.needsUpdate = true;
    return tex;
  }

  // Tileable value noise on a cells x cells lattice.
  function noise2(seed, cells) {
    const g = new Float32Array(cells * cells);
    let s = seed;
    for (let i = 0; i < g.length; i++) { s = (s * 16807) % 2147483647; g[i] = s / 2147483647; }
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

  // Normal map from a height function h(u, v), tileable when h is.
  function heightNormalMap(THREE, n, h, strength) {
    const e = 1 / n;
    return makeTexture(THREE, n, function (u, v) {
      const dx = (h(u + e, v) - h(u - e, v)) * strength, dy = (h(u, v + e) - h(u, v - e)) * strength;
      const inv = 1 / Math.sqrt(dx * dx + dy * dy + 1);
      return [-dx * inv * 0.5 + 0.5, -dy * inv * 0.5 + 0.5, inv * 0.5 + 0.5];
    }, false);
  }

  // Black glass-filled nylon (the stock valve). cut: the sawn face, lighter and rougher, with curved saw marks,
  // because cutting exposes glass fibers that scatter light. Returns { material, textures } for disposal.
  function createNylonMaterial(THREE, opts) {
    const o = opts || {};
    const fine = noise2(31, 64), coarse = noise2(37, 8);
    if (!o.cut) {
      const normalMap = heightNormalMap(THREE, 128, function (u, v) { return fine(u, v) * 0.6 + coarse(u, v) * 0.4; }, 0.8);
      const material = new THREE.MeshPhysicalMaterial({
        name: o.name || "act1_nylon", color: 0x151515, roughness: 0.46, metalness: 0.0,
        normalMap: normalMap, normalScale: new THREE.Vector2(0.06, 0.06), specularIntensity: 0.9
      });
      return { material: material, textures: [normalMap] };
    }
    const marks = function (u, v) {
      const arc = v + 0.18 * Math.pow(u - 0.5, 2) * 4 + 0.012 * coarse(u * 3, v);
      return 0.5 + 0.5 * Math.sin(arc * Math.PI * 2 * 14 + coarse(u, v) * 6) * (0.35 + 0.65 * fine(u, v));
    };
    const normalMap = heightNormalMap(THREE, 256, marks, 2.4);
    const map = makeTexture(THREE, 256, function (u, v) {
      const g = 0.20 + 0.06 * fine(u, v) + 0.04 * marks(u, v);
      return [g, g, g * 0.98];
    }, true);
    const material = new THREE.MeshPhysicalMaterial({
      name: o.name || "act1_nylon_cut", color: 0xffffff, map: map, roughness: 0.82, metalness: 0.0,
      normalMap: normalMap, normalScale: new THREE.Vector2(0.6, 0.6)
    });
    return { material: material, textures: [normalMap, map] };
  }

  // Brass crusted with dried coolant deposits: whitish-green mineral crust, matte and slightly raised, in
  // patches over worn brass that is darker and duller than new.
  function createCrustedBrassMaterial(THREE, opts) {
    const o = opts || {};
    const a = noise2(41, 6), b = noise2(43, 24), c = noise2(47, 96);
    const crust = function (u, v) { return Math.min(1, Math.max(0, (a(u, v) * 0.45 + b(u, v) * 0.35 + c(u, v) * 0.2 - 0.58) * 6)); };
    const map = makeTexture(THREE, 256, function (u, v) {
      const k = crust(u, v), t = 0.85 + 0.15 * b(u, v);
      return [0.58 * t * (1 - k) + 0.66 * k, 0.44 * t * (1 - k) + 0.70 * k, 0.22 * t * (1 - k) + 0.58 * k];
    }, true);
    const data = makeTexture(THREE, 256, function (u, v) {
      const k = crust(u, v);
      return [1, 0.5 + 0.4 * k, 1 - k];
    }, false);
    const normalMap = heightNormalMap(THREE, 256, function (u, v) { return crust(u, v) * 0.7 + c(u, v) * 0.3 * crust(u, v); }, 3.0);
    const material = new THREE.MeshPhysicalMaterial({
      name: o.name || "act1_brass_crusted", color: 0xffffff, map: map, roughness: 1, metalness: 1,
      roughnessMap: data, metalnessMap: data, normalMap: normalMap, normalScale: new THREE.Vector2(0.7, 0.7)
    });
    return { material: material, textures: [map, data, normalMap] };
  }

  // Rust on steel (the valve spring): orange-brown to dark brown, very rough, pitted.
  function createRustMaterial(THREE, opts) {
    const o = opts || {};
    const a = noise2(53, 10), b = noise2(59, 48), c = noise2(61, 128);
    const map = makeTexture(THREE, 256, function (u, v) {
      const k = a(u, v) * 0.5 + b(u, v) * 0.35 + c(u, v) * 0.15;
      return [0.22 + 0.16 * k, 0.11 + 0.07 * k, 0.06 + 0.03 * k];
    }, true);
    const normalMap = heightNormalMap(THREE, 256, function (u, v) { return b(u, v) * 0.5 + c(u, v) * 0.5; }, 3.2);
    const material = new THREE.MeshPhysicalMaterial({
      name: o.name || "act1_rust", color: 0xffffff, map: map, roughness: 0.95, metalness: 0.1,
      normalMap: normalMap, normalScale: new THREE.Vector2(0.8, 0.8)
    });
    return { material: material, textures: [map, normalMap] };
  }

  function canvasTexture(THREE, w, h, draw, srgb) {
    const cv = document.createElement("canvas");
    cv.width = w; cv.height = h;
    draw(cv.getContext("2d"), w, h);
    const tex = new THREE.CanvasTexture(cv);
    if (srgb && THREE.SRGBColorSpace) tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 8;
    return tex;
  }

  // Single-stroke marker glyphs (unit cap height, y down, baseline at 1, x-height at 0.45), so handwriting looks
  // the same on every machine instead of depending on installed fonts. Covers digits and the story's letters;
  // other characters are skipped as spaces.
  function arcPts(cx, cy, rx, ry, a0, a1) {
    const n = 14, out = [];
    for (let i = 0; i <= n; i++) { const a = a0 + (a1 - a0) * i / n; out.push([cx + Math.cos(a) * rx, cy + Math.sin(a) * ry]); }
    return out;
  }
  const TAU = Math.PI * 2;
  const HAND_GLYPHS = {
    " ": { w: 0.3, s: [] },
    "0": { w: 0.58, s: [arcPts(0.28, 0.5, 0.24, 0.5, -1.6, -1.6 + TAU)] },
    "1": { w: 0.4, s: [[[0.08, 0.18], [0.24, 0], [0.24, 1]]] },
    "2": { w: 0.62, s: [arcPts(0.3, 0.27, 0.25, 0.26, -2.8, 0.5).concat([[0.05, 1], [0.58, 1]])] },
    "3": { w: 0.58, s: [[[0.05, 0.1], [0.2, 0], [0.4, 0.05], [0.45, 0.2], [0.35, 0.42], [0.22, 0.47], [0.38, 0.52], [0.5, 0.7], [0.45, 0.9], [0.28, 1], [0.05, 0.92]]] },
    "4": { w: 0.6, s: [[[0.4, 1], [0.4, 0], [0.02, 0.7], [0.55, 0.7]]] },
    "5": { w: 0.6, s: [[[0.5, 0], [0.1, 0], [0.07, 0.42], [0.25, 0.37], [0.45, 0.45], [0.52, 0.68], [0.45, 0.9], [0.27, 1], [0.05, 0.93]]] },
    "6": { w: 0.6, s: [[[0.45, 0.04], [0.28, 0], [0.12, 0.15], [0.06, 0.45], [0.06, 0.73]], arcPts(0.29, 0.73, 0.23, 0.27, 0, TAU)] },
    "7": { w: 0.56, s: [[[0.02, 0], [0.52, 0], [0.2, 1]]] },
    "8": { w: 0.6, s: [arcPts(0.3, 0.24, 0.2, 0.23, 0, TAU), arcPts(0.3, 0.73, 0.25, 0.27, -Math.PI / 2, -Math.PI / 2 + TAU)] },
    "9": { w: 0.6, s: [arcPts(0.28, 0.28, 0.23, 0.28, 0, TAU), [[0.51, 0.28], [0.48, 0.7], [0.35, 0.95], [0.15, 1], [0.05, 0.95]]] },
    ".": { w: 0.2, s: [[[0.07, 0.97], [0.1, 1]]] },
    "-": { w: 0.42, s: [[[0.05, 0.62], [0.35, 0.62]]] },
    "C": { w: 0.7, s: [arcPts(0.36, 0.5, 0.33, 0.5, -0.7, -TAU + 0.7)] },
    "L": { w: 0.55, s: [[[0.05, 0], [0.05, 1], [0.5, 1]]] },
    "T": { w: 0.62, s: [[[0, 0], [0.6, 0]], [[0.3, 0], [0.3, 1]]] },
    "c": { w: 0.47, s: [arcPts(0.25, 0.73, 0.2, 0.27, -0.8, -TAU + 0.8)] },
    "e": { w: 0.5, s: [[[0.05, 0.72], [0.42, 0.72], [0.42, 0.6], [0.32, 0.47], [0.15, 0.48], [0.05, 0.62], [0.05, 0.85], [0.15, 0.99], [0.32, 1], [0.42, 0.92]]] },
    "h": { w: 0.5, s: [[[0.05, 0], [0.05, 1]], [[0.05, 0.62], [0.15, 0.48], [0.3, 0.47], [0.4, 0.58], [0.4, 1]]] },
    "k": { w: 0.45, s: [[[0.05, 0], [0.05, 1]], [[0.38, 0.45], [0.05, 0.75]], [[0.15, 0.67], [0.4, 1]]] },
    "m": { w: 0.7, s: [[[0.05, 0.45], [0.05, 1]], [[0.05, 0.6], [0.15, 0.47], [0.28, 0.48], [0.33, 0.6], [0.33, 1]], [[0.33, 0.6], [0.43, 0.47], [0.56, 0.48], [0.61, 0.6], [0.61, 1]]] },
    "o": { w: 0.5, s: [arcPts(0.24, 0.73, 0.2, 0.27, -1.6, -1.6 + TAU)] },
    "r": { w: 0.36, s: [[[0.05, 0.45], [0.05, 1]], [[0.05, 0.62], [0.15, 0.48], [0.3, 0.46]]] }
  };

  // Masking tape with marker handwriting, for a strip lengthM long and 24 mm wide (UV u along the length).
  // Crepe paper: matte cream with fine crinkles across the width, torn jagged ends (alpha), and text written by
  // hand with marker strokes (HAND_GLYPHS): each letter jitters in angle, size and baseline, and the ink bleeds slightly.
  function createTapeMaterial(THREE, opts) {
    const o = opts || {};
    const text = o.text || "";
    const lengthM = o.lengthM || 0.12;
    const W = Math.max(256, Math.round(lengthM / 0.024 * 128)), H = 128;
    let seed = o.seed || 5;
    const rnd = function () { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
    const map = canvasTexture(THREE, W, H, function (g) {
      g.clearRect(0, 0, W, H);
      g.beginPath();
      g.moveTo(rnd() * 10, 0);
      g.lineTo(W - rnd() * 10, 0);
      for (let y = 0; y <= H; y += 8) g.lineTo(W - rnd() * 10, y);
      g.lineTo(rnd() * 10, H);
      for (let y = H; y >= 0; y -= 8) g.lineTo(rnd() * 10, y);
      g.closePath();
      g.fillStyle = "#dccca0"; g.fill();
      g.save(); g.clip();
      for (let x = 0; x < W; x += 3) { g.fillStyle = "rgba(120,100,60," + (0.03 + rnd() * 0.05) + ")"; g.fillRect(x, 0, 1, H); }
      for (let i = 0; i < W * 2; i++) { g.fillStyle = "rgba(" + (rnd() > 0.5 ? "255,250,235" : "90,75,45") + "," + rnd() * 0.08 + ")"; g.fillRect(rnd() * W, rnd() * H, 2, 2); }
      g.restore();
      if (text) {
        g.strokeStyle = "rgba(20,20,24,0.9)"; g.lineCap = "round"; g.lineJoin = "round";
        g.shadowColor = "rgba(20,20,24,0.4)"; g.shadowBlur = 1.2;
        const cap = 60, base = 96;
        let x = 20;
        for (const ch of text) {
          const glyph = HAND_GLYPHS[ch];
          if (!glyph) { x += cap * 0.35; continue; }
          const k = cap * (0.94 + rnd() * 0.1), dy = (rnd() - 0.5) * 5, rot = (rnd() - 0.5) * 0.1 - 0.02;
          g.save();
          g.translate(x, base + dy); g.rotate(rot); g.transform(1, 0, -0.12, 1, 0, 0);
          g.lineWidth = 7 + rnd() * 1.5;
          for (const stroke of glyph.s) {
            const pts = stroke.map(function (q) { return [q[0] * k + (rnd() - 0.5) * 2.2, (q[1] - 1) * k + (rnd() - 0.5) * 2.2]; });
            g.beginPath(); g.moveTo(pts[0][0], pts[0][1]);
            for (let i = 1; i < pts.length - 1; i++) g.quadraticCurveTo(pts[i][0], pts[i][1], (pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2);
            g.lineTo(pts[pts.length - 1][0], pts[pts.length - 1][1]);
            g.stroke();
          }
          g.restore();
          x += glyph.w * k + 5 + rnd() * 3;
        }
      }
    }, true);
    const material = new THREE.MeshPhysicalMaterial({
      name: o.name || "act1_tape", color: 0xffffff, map: map, roughness: 0.78, metalness: 0.0,
      transparent: true, alphaTest: 0.5, side: THREE.DoubleSide
    });
    return { material: material, textures: [map] };
  }

  // Engineering graph paper for a sheet widthM x heightM: off-white, matte, pale blue 5 mm grid with a heavier
  // line every 25 mm, faint paper fibers.
  function createGraphPaperMaterial(THREE, opts) {
    const o = opts || {};
    const wM = o.widthM || 0.216, hM = o.heightM || 0.279;
    const pxPerM = 4000;
    const W = Math.round(wM * pxPerM), H = Math.round(hM * pxPerM);
    let seed = 9;
    const rnd = function () { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
    const map = canvasTexture(THREE, W, H, function (g) {
      g.fillStyle = "#e2e0d8"; g.fillRect(0, 0, W, H);
      for (let i = 0; i < W * H / 40; i++) { g.fillStyle = "rgba(" + (rnd() > 0.5 ? "255,255,250" : "150,145,130") + "," + rnd() * 0.06 + ")"; g.fillRect(rnd() * W, rnd() * H, 1 + rnd() * 3, 1); }
      const step = 0.005 * pxPerM, m = 0.012 * pxPerM;
      for (let k = 0; m + k * step <= W - m + 0.5; k++) {
        g.fillStyle = k % 5 === 0 ? "rgba(70,130,170,0.55)" : "rgba(90,150,190,0.32)";
        g.fillRect(m + k * step - (k % 5 === 0 ? 1 : 0.5), m, k % 5 === 0 ? 2 : 1, H - 2 * m);
      }
      for (let k = 0; m + k * step <= H - m + 0.5; k++) {
        g.fillStyle = k % 5 === 0 ? "rgba(70,130,170,0.55)" : "rgba(90,150,190,0.32)";
        g.fillRect(m, m + k * step - (k % 5 === 0 ? 1 : 0.5), W - 2 * m, k % 5 === 0 ? 2 : 1);
      }
    }, true);
    const material = new THREE.MeshPhysicalMaterial({ name: o.name || "act1_graphpaper", color: 0xffffff, map: map, roughness: 0.9, metalness: 0.0, side: THREE.DoubleSide });
    return { material: material, textures: [map] };
  }

  return {
    createTapeMaterial: createTapeMaterial,
    createGraphPaperMaterial: createGraphPaperMaterial,
    createNylonMaterial: createNylonMaterial,
    createCrustedBrassMaterial: createCrustedBrassMaterial,
    createRustMaterial: createRustMaterial,
    COOLANT: COOLANT,
    createCoolantMaterial: createCoolantMaterial,
    createThinGlassMaterial: createThinGlassMaterial,
    createBubbleMaterial: createBubbleMaterial,
    createDyeStainTexture: createDyeStainTexture,
    createUvDye: createUvDye,
    createWetStainMaterial: createWetStainMaterial
  };
});
