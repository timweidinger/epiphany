// Act 1 story materials shared by the garage and the discovery sequence: coolant (ethylene glycol with
// green dye) and the thin glass that holds it. Everything uses standard physical properties so the path
// tracer, which ignores onBeforeCompile, renders the same liquid.
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.EPIPHANY_ACT1_MATERIALS = factory();
})(typeof globalThis !== "undefined" ? globalThis : window, function () {
  "use strict";

  // 50/50 glycol and water, used: IOR about 1.38. In a sight glass it is a dull, slightly cloudy yellow-green,
  // not a vivid green: a 5 cm column passes about (0.35, 0.42, 0.08) of the light behind it, so it reads dark
  // olive where thick, while a thin film stays nearly clear. Roughness 0.10 blurs what is seen through it a
  // little, the haze of suspended fines in used coolant.
  const COOLANT = Object.freeze({ ior: 1.38, attenuationColor: 0x91a03e, attenuationDistance: 0.06, roughness: 0.10 });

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

  function clamp01(v) {
    const n = Number(v);
    return Number.isFinite(n) ? Math.max(0, Math.min(1, n)) : 0;
  }

  // Raster glass around a transmissive liquid. three.js cannot show one transmissive object through
  // another, so the glass is drawn after the transmission pass as a reflective shell: its reflections are
  // added in full, and it dims what is behind it only slightly, more at grazing angles where the wall is
  // seen edge on. Supports a controllable upper-band condensation mist sheen via uCondensation (0..1) and
  // setCondensation(mat, v) for heated borosilicate glass above 72 C. The path tracer keeps its own glass.
  function createThinGlassMaterial(THREE, opts) {
    const o = opts || {};
    const initCond = clamp01(o.condensation || 0);
    const bandStart = typeof o.condensationBandStart === "number" ? o.condensationBandStart : 0.192;
    const bandEnd = typeof o.condensationBandEnd === "number" ? o.condensationBandEnd : 0.246;
    const uCondensation = { value: initCond };
    const uCondBandStart = { value: bandStart };
    const uCondBandEnd = { value: bandEnd };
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
    if (!mat.userData) mat.userData = {};
    mat.userData.uCondensation = uCondensation;
    mat.userData.condensation = initCond;
    mat.userData.condensationBand = { start: uCondBandStart, end: uCondBandEnd };
    mat.customProgramCacheKey = function () { return "act1_thin_glass_v2"; };
    mat.onBeforeCompile = function (shader) {
      if (!shader.uniforms) shader.uniforms = {};
      shader.uniforms.uCondensation = uCondensation;
      shader.uniforms.uCondBandStart = uCondBandStart;
      shader.uniforms.uCondBandEnd = uCondBandEnd;
      if (shader.vertexShader) {
        shader.vertexShader = shader.vertexShader
          .replace("#include <common>", "#include <common>\nvarying vec3 vTgPos;")
          .replace("#include <begin_vertex>", "#include <begin_vertex>\nvTgPos = position;");
      }
      if (shader.fragmentShader.indexOf("#include <common>") !== -1) {
        shader.fragmentShader = shader.fragmentShader.replace(
          "#include <common>",
          "#include <common>\nuniform float uCondensation;\nuniform float uCondBandStart;\nuniform float uCondBandEnd;\nvarying vec3 vTgPos;"
        );
      }
      shader.fragmentShader = shader.fragmentShader.replace(
        "#include <opaque_fragment>",
        "#include <opaque_fragment>\n" +
        "{float tgNdv=saturate(dot(normalize(vNormal),normalize(vViewPosition)));" +
        "float tgBaseA=0.05+0.55*pow(1.0-tgNdv,3.0);" +
        "float tgCond=clamp(uCondensation,0.0,1.0);" +
        "float tgBand=smoothstep(uCondBandStart,uCondBandEnd,vTgPos.y);" +
        "float tgMist=0.72+0.28*sin(vTgPos.x*190.0+vTgPos.y*85.0)*cos(vTgPos.z*210.0-vTgPos.y*110.0);" +
        "float tgFog=tgCond*tgBand*tgMist*(0.76+0.24*(1.0-tgNdv));" +
        "gl_FragColor.rgb+=vec3(0.54,0.58,0.52)*tgFog*0.44;" +
        "gl_FragColor.a=clamp(tgBaseA+tgFog*0.48,0.0,0.88);}"
      );
    };
    return mat;
  }

  // Update the heated upper-band condensation sheen (0..1) on a thin glass material without recompiling.
  function setCondensation(mat, v) {
    if (!mat) return mat;
    const clamped = clamp01(v);
    if (!mat.userData) mat.userData = {};
    mat.userData.condensation = clamped;
    if (mat.userData.uCondensation && typeof mat.userData.uCondensation === "object") {
      mat.userData.uCondensation.value = clamped;
    }
    return mat;
  }

  // Gas bubbles inside olive-green glycol coolant. Total internal reflection (n=1.38 -> 1.0) makes each
  // bubble's rim a crisp bright silver ring with an overhead shop-lamp specular crescent, while the inner
  // core stays dark so the coolant color reads through it. Stays opaque so three.js renders bubbles into
  // the transmission pass and garage_lighting preserves receiveShadow = true via the "act1_bubble" name.
  function createBubbleMaterial(THREE, opts) {
    const o = opts || {};
    const mat = new THREE.MeshPhysicalMaterial({
      name: o.name || "act1_bubble",
      color: 0xf4fbf5,
      metalness: 0.92,
      roughness: 0.04,
      clearcoat: 1.0,
      clearcoatRoughness: 0.03,
      envMapIntensity: 1.9
    });
    mat.customProgramCacheKey = function () { return "act1_bubble_v2"; };
    mat.onBeforeCompile = function (shader) {
      shader.fragmentShader = shader.fragmentShader.replace(
        "#include <opaque_fragment>",
        "{vec3 bN=normalize(vNormal);vec3 bV=normalize(vViewPosition);" +
        "float bNdv=saturate(dot(bN,bV));float bFres=1.0-bNdv;" +
        "float bTir=smoothstep(0.16,0.76,bFres);float bRim=pow(bFres,1.75);" +
        "vec3 bL=normalize(vec3(0.28,0.86,0.42));vec3 bH=normalize(bL+bV);" +
        "float bSpec=pow(saturate(dot(bN,bH)),36.0);" +
        "float bCrown=pow(bFres,2.8)*(0.45+0.55*saturate(bN.y*0.5+0.5));" +
        "float bCore=mix(1.0,0.22,smoothstep(0.32,0.84,bNdv));" +
        "outgoingLight=outgoingLight*bCore+vec3(0.92,0.99,0.90)*(bTir*1.15+bRim*1.65)+vec3(1.0,1.0,0.96)*(bSpec*2.40+bCrown*1.20);}" +
        "\n#include <opaque_fragment>"
      );
    };
    return mat;
  }

  // Copper-blended 82 C thermal paraffin wax (thermostat actuator fill): warm translucent honey-amber
  // paraffin (IOR 1.44) with fine suspended copper powder for thermal conductivity, zero emissive glow.
  const PARAFFIN_WAX = Object.freeze({
    color: 0xc99156,
    attenuationColor: 0xb56424,
    attenuationDistance: 0.018,
    ior: 1.44,
    roughness: 0.36,
    transmission: 0.28,
    thickness: 0.014,
    sheen: 0.32,
    sheenColor: 0xe8c494,
    sheenRoughness: 0.58
  });

  // Realistic warm-translucent copper-paraffin wax material (standard physical properties so raster and
  // path tracer render identically, replacing flat or neon mint-green wax highlights).
  function createParaffinWaxMaterial(THREE, opts) {
    const o = opts || {};
    const textures = [];
    let map = null;
    let normalMap = null;
    if (THREE && typeof THREE.DataTexture === "function") {
      const mottle = noise2(181, 8), grain = noise2(191, 24), fleck = noise2(193, 64);
      map = makeTexture(THREE, 128, function (u, v) {
        const m = mottle(u, v) * 0.62 + grain(u, v) * 0.38;
        const cu = fleck(u, v) > 0.85 ? 1.0 : 0.0;
        const base = 0.88 + 0.16 * m;
        return [
          Math.min(1, base + cu * 0.14),
          Math.min(1, base * 0.96 + cu * 0.04),
          Math.min(1, base * 0.90 - cu * 0.06)
        ];
      }, true);
      normalMap = heightNormalMap(THREE, 128, function (u, v) {
        return mottle(u, v) * 0.5 + grain(u, v) * 0.35 + fleck(u, v) * 0.15;
      }, 0.65);
      textures.push(map, normalMap);
    }
    const params = {
      name: o.name || "act1_paraffin_wax",
      color: new THREE.Color(PARAFFIN_WAX.color),
      metalness: 0.0,
      roughness: typeof o.roughness === "number" ? o.roughness : PARAFFIN_WAX.roughness,
      ior: PARAFFIN_WAX.ior,
      transmission: typeof o.transmission === "number" ? o.transmission : PARAFFIN_WAX.transmission,
      thickness: typeof o.thickness === "number" ? o.thickness : PARAFFIN_WAX.thickness,
      attenuationColor: new THREE.Color(PARAFFIN_WAX.attenuationColor),
      attenuationDistance: PARAFFIN_WAX.attenuationDistance,
      sheen: PARAFFIN_WAX.sheen,
      sheenColor: new THREE.Color(PARAFFIN_WAX.sheenColor),
      sheenRoughness: PARAFFIN_WAX.sheenRoughness,
      specularIntensity: 0.65,
      emissive: new THREE.Color(0x000000),
      emissiveIntensity: 0.0,
      envMapIntensity: 0.65,
      side: THREE.FrontSide
    };
    if (map) params.map = map;
    if (normalMap) {
      params.normalMap = normalMap;
      if (typeof THREE.Vector2 === "function") params.normalScale = new THREE.Vector2(0.18, 0.18);
    }
    const mat = new THREE.MeshPhysicalMaterial(params);
    if (!mat.userData) mat.userData = {};
    mat.userData.photoPbr = true;
    mat.userData.paraffinWax = true;
    mat.userData.textures = textures;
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

  // Black glass-filled nylon (the stock valve). cut: a hacksawed face, for a RingGeometry with default planar UVs
  // (u along the ring's local x, the saw stroke). Straight parallel striations along the stroke, irregular in
  // spacing and depth; a matte raw surface lighter and grayer than the molded skin; exposed glass fibers as faint
  // glints (tiny smooth specks in the roughness map); stress whitening near both edges.
  // innerRatio is the inner radius over the outer (12.5 / 29.9 by default). Returns { material, textures }.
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
    const N = 512;
    const innerRatio = o.innerRatio || 12.5 / 29.9;
    let seed = 41;
    const rnd = function () { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
    // Grooves across v: a hacksaw (about 24 teeth per inch) leaves a striation every 0.6 to 1.3 mm of a 60 mm face.
    const grooves = new Float32Array(N);
    for (let c = rnd() * 0.01; c < 1; c += 0.010 + rnd() * 0.012) {
      const depth = 0.3 + rnd() * 0.7, w = 0.0016 + rnd() * 0.0022;
      for (let y = 0; y < N; y++) { const d = (y / N - c) / w; if (Math.abs(d) < 4) grooves[y] = Math.max(grooves[y], depth * Math.exp(-d * d)); }
    }
    // Hand strokes are not parallel: the stroke angle drifts across the face (a slow fan of a few degrees) and
    // each stroke bends a little, so the marks read as hand-sawn rather than machined.
    const drift = noise2(47, 4);
    const striation = function (u, v) {
      const vv = v + 0.06 * (drift(0.1, v) - 0.5) * (u - 0.5) + 0.004 * (coarse(u * 1.5, v * 0.5) - 0.5) + 0.0015 * (coarse(u * 2, v) - 0.5);
      const y = Math.min(N - 1, Math.max(0, Math.round(vv * N)));
      return grooves[y] * (0.75 + 0.25 * fine(u * 4, v));
    };
    const edgeWhite = function (u, v) {
      const r = Math.hypot(u - 0.5, v - 0.5) * 2;
      const d = Math.min(Math.abs(r - innerRatio), Math.abs(1 - r));
      return Math.exp(-d / 0.035) * (0.6 + 0.4 * fine(u * 2, v * 2));
    };
    const normalMap = heightNormalMap(THREE, N, function (u, v) { return -striation(u, v) + 0.15 * fine(u, v); }, 3.0);
    const map = makeTexture(THREE, N, function (u, v) {
      const g = 0.16 + 0.03 * fine(u, v) - 0.025 * striation(u, v) + 0.12 * edgeWhite(u, v);
      return [g, g, g * 1.02];
    }, true);
    const glint = noise2(43, 256);
    const rough = makeTexture(THREE, N, function (u, v) {
      const fiber = glint(u, v) > 0.93 ? 0.4 : 0;
      return [1, 0.88 - fiber + 0.06 * striation(u, v), 0];
    }, false);
    const material = new THREE.MeshPhysicalMaterial({
      name: o.name || "act1_nylon_cut", color: 0xffffff, map: map, roughness: 1, roughnessMap: rough, metalness: 0.0,
      normalMap: normalMap, normalScale: new THREE.Vector2(0.7, 0.7), specularIntensity: 0.8
    });
    return { material: material, textures: [normalMap, map, rough] };
  }

  // Lathe-turned C26000 cartridge brass (70/30 Cu-Zn) with fine concentric radial turning grooves,
  // realistic metallic sheen, and subtle pale green-white glycol mineral scale rings tucked neatly
  // around the crimps and collar seams rather than blotched across the body.
  function createCrustedBrassMaterial(THREE, opts) {
    const o = opts || {};
    const a = noise2(41, 12), b = noise2(43, 32), c = noise2(47, 96);
    const band = function (v, center, width) {
      const d = (v - center) / width;
      return Math.exp(-d * d);
    };
    // Narrow mineral scale bands concentrated along the lower seam, flange undercut, and upper crimp collar.
    const crust = function (u, v) {
      const ringMask = Math.max(
        band(v, 0.36, 0.048) * 1.05,
        band(v, 0.74, 0.055) * 1.08,
        band(v, 0.09, 0.028) * 0.48
      );
      const grain = a(u * 1.8, v * 2.4) * 0.45 + b(u * 2.4, v * 3.2) * 0.35 + c(u, v) * 0.2;
      return Math.min(1, Math.max(0, (ringMask * (0.52 + 0.70 * grain) - 0.48) * 3.6));
    };
    // Concentric radial lathe turning feed marks along v (circumferential around u).
    const latheGroove = function (u, v) {
      const g1 = Math.sin(v * Math.PI * 2 * 64) * 0.54;
      const g2 = Math.sin(v * Math.PI * 2 * 128 + 0.9) * 0.28;
      const g3 = Math.sin(v * Math.PI * 2 * 28 + 0.3) * 0.18;
      const micro = (b(u * 0.2, v * 5.0) - 0.5) * 0.22;
      return 0.5 + 0.42 * (g1 + g2 + g3) + micro;
    };
    const map = makeTexture(THREE, 256, function (u, v) {
      const k = crust(u, v);
      const gr = latheGroove(u, v);
      const patina = 0.90 + 0.14 * gr - 0.06 * a(u, v * 2.0);
      // C26000 cartridge brass warm gold-yellow; pale green-white glycol mineral scale in crimp rings.
      const br = 0.85 * patina, bg = 0.68 * patina, bb = 0.31 * patina;
      const cr = 0.74 + 0.06 * c(u, v), cg = 0.80 + 0.05 * c(u, v), cb = 0.68 + 0.04 * c(u, v);
      return [br * (1 - k) + cr * k, bg * (1 - k) + cg * k, bb * (1 - k) + cb * k];
    }, true);
    const data = makeTexture(THREE, 256, function (u, v) {
      const k = crust(u, v);
      const gr = latheGroove(u, v);
      const rough = Math.min(0.94, 0.24 + 0.09 * gr + 0.58 * k);
      const metal = Math.max(0.0, 0.96 * (1 - k));
      return [1, rough, metal];
    }, false);
    const normalMap = heightNormalMap(THREE, 256, function (u, v) {
      const k = crust(u, v);
      const gr = latheGroove(u, v);
      return gr * 0.32 * (1 - k * 0.7) + k * (0.65 + 0.35 * c(u, v));
    }, 2.4);
    const material = new THREE.MeshPhysicalMaterial({
      name: o.name || "act1_brass_crusted", color: 0xffffff, map: map, roughness: 1, metalness: 1,
      roughnessMap: data, metalnessMap: data, normalMap: normalMap, normalScale: new THREE.Vector2(0.55, 0.55),
      envMapIntensity: 0.95
    });
    return { material: material, textures: [map, data, normalMap] };
  }

  // Rust on steel (the valve spring): orange-brown to dark brown, very rough, pitted.
  /*
   * Hanging cloth on a flat mesh (a jacket on a hook): vertical drape folds as normal shading, deeper toward the hem,
   * with the fold valleys occluded. opts.top and opts.hem are world heights
   * in meters; opts.center is the mesh's own center (geometry units). Chains any onBeforeCompile already on the material. The fold axis comes from the unperturbed normal and the
   * object's own position, not world x and z: a plant space sits 1.5 km from the origin, so any tilt from the normal map
   * would scramble the folds, and the phase is wrapped with fract() before cos() and sin() for the same precision reason.
   */
  function applyHangingClothFolds(THREE, mat, opts) {
    const o = opts || {};
    const prev = typeof mat.onBeforeCompile === "function" ? mat.onBeforeCompile : null;
    const prevKey = typeof mat.customProgramCacheKey === "function" ? mat.customProgramCacheKey : null;
    const top = (o.top !== undefined ? o.top : 1.7).toFixed(3), hem = (o.hem !== undefined ? o.hem : 0.8).toFixed(3);
    const c = (o.center || [0, 0, 0]).map(function (v) { return v.toFixed(3); }).join(",");
    mat.onBeforeCompile = function (sh, r) {
      if (prev) prev.call(this, sh, r);
      sh.vertexShader = sh.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vClothW;")
        .replace("#include <begin_vertex>", "#include <begin_vertex>\nvClothW=mat3(modelMatrix)*(transformed-vec3(" + c + "));" +
          "vClothW.y=(modelMatrix*vec4(transformed,1.0)).y;");
      sh.fragmentShader = sh.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec3 vClothW;\n" +
        "float clH(float n){return fract(sin(n*91.345)*47453.5453);}\n" +
        "float clN(float x){float i=floor(x);float f=fract(x);return mix(clH(i),clH(i+1.0),f*f*(3.0-2.0*f));}")
        .replace("#include <normal_fragment_maps>", "#include <normal_fragment_maps>\n" +
        "{vec3 nW=inverseTransformDirection(normal,viewMatrix);vec3 t=cross(vec3(0.0,1.0,0.0),inverseTransformDirection(nonPerturbedNormal,viewMatrix));float tl=length(t);\n" +
        "if(tl>0.2){t/=tl;float u=dot(vClothW,t);float h=clamp((" + top + "-vClothW.y)/(" + top + "-" + hem + "),0.0,1.0);\n" +
        // Folds about 8 cm apart that wander a little as they fall.
        "float ph=fract(u/0.08)*6.2832+clN(u*9.0+vClothW.y*1.7)*2.6+clN(vClothW.y*4.0+u*3.0)*1.2;\n" +
        "float amp=mix(0.45,1.0,h)*(0.6+0.4*clN(u*4.0+3.0));\n" +
        "nW=normalize(nW-t*sin(ph)*amp);normal=normalize((viewMatrix*vec4(nW,0.0)).xyz);\n" +
        "diffuseColor.rgb*=mix(1.0,0.3+0.7*(0.5+0.5*cos(ph)),min(amp,1.0));}}");
    };
    mat.customProgramCacheKey = function () { return (prevKey ? prevKey.call(this) : "") + "|cloth_folds_" + top + "_" + hem + "_" + c; };
    mat.needsUpdate = true;
    return mat;
  }

  function createRustMaterial(THREE, opts) {
    const o = opts || {};
    const a = noise2(53, 10), b = noise2(59, 48), c = noise2(61, 128);
    const map = makeTexture(THREE, 256, function (u, v) {
      const k = a(u, v) * 0.48 + b(u, v) * 0.35 + c(u, v) * 0.17;
      const pit = Math.max(0, 0.42 - b(u, v)) * 1.4;
      const dark = Math.max(0.45, 1 - pit);
      return [(0.18 + 0.22 * k) * dark, (0.08 + 0.10 * k) * dark, (0.04 + 0.04 * k) * dark];
    }, true);
    const normalMap = heightNormalMap(THREE, 256, function (u, v) { return b(u, v) * 0.5 + c(u, v) * 0.5; }, 3.4);
    const material = new THREE.MeshPhysicalMaterial({
      name: o.name || "act1_rust", color: 0xffffff, map: map, roughness: 0.95, metalness: 0.1,
      normalMap: normalMap, normalScale: new THREE.Vector2(0.85, 0.85)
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

  // Simmering water in a pot: clear water (ior 1.333) whose surface trembles with small traveling ripples and
  // rings where bubbles break. Use it on a CircleGeometry (local xy plane, meters) laid flat inside the pot.
  // update(timeSeconds, heat): heat 0 is still water, 1 is a steady simmer.
  function createSimmerWater(THREE, opts) {
    const o = opts || {};
    const uniforms = { uTime: { value: 0 }, uHeat: { value: 0 } };
    const material = new THREE.MeshPhysicalMaterial({
      name: o.name || "act1_water", color: 0xffffff, roughness: 0.03, metalness: 0.0,
      transmission: 1.0, ior: 1.333, thickness: o.depthM || 0.05, attenuationColor: new THREE.Color(0xdfe8e6), attenuationDistance: 0.6
    });
    material.customProgramCacheKey = function () { return "act1_simmer_water_v1"; };
    material.onBeforeCompile = function (shader) {
      shader.uniforms.uTime = uniforms.uTime;
      shader.uniforms.uHeat = uniforms.uHeat;
      shader.vertexShader = shader.vertexShader
        .replace("#include <common>", "#include <common>\nvarying vec2 vAct1P;\nvarying vec3 vAct1Tx;\nvarying vec3 vAct1Ty;")
        .replace("#include <begin_vertex>", "#include <begin_vertex>\nvAct1P = position.xy;\nvAct1Tx = normalize(normalMatrix * vec3(1.0, 0.0, 0.0));\nvAct1Ty = normalize(normalMatrix * vec3(0.0, 1.0, 0.0));");
      shader.fragmentShader = shader.fragmentShader
        .replace("#include <common>", "#include <common>\nuniform float uTime;\nuniform float uHeat;\nvarying vec2 vAct1P;\nvarying vec3 vAct1Tx;\nvarying vec3 vAct1Ty;\nfloat act1Hash(float n) { return fract(sin(n) * 43758.5453); }")
        .replace(
          "#include <normal_fragment_maps>",
          [
            "#include <normal_fragment_maps>",
            "vec2 wp = vAct1P * 100.0;",
            "vec2 grad = vec2(0.0);",
            "for (int i = 0; i < 5; i++) {",
            "  float fi = float(i);",
            "  float a = act1Hash(fi * 3.1) * 6.2832;",
            "  vec2 k = vec2(cos(a), sin(a)) * (0.9 + act1Hash(fi * 7.7) * 1.6);",
            "  grad += k * cos(dot(k, wp) + uTime * (3.0 + fi * 1.3)) * 0.03;",
            "}",
            "for (int i = 0; i < 6; i++) {",
            "  float fi = float(i);",
            "  float cyc = uTime * (0.7 + act1Hash(fi * 1.9) * 0.6) + act1Hash(fi * 5.3);",
            "  float id = floor(cyc);",
            "  float age = fract(cyc);",
            "  vec2 c = (vec2(act1Hash(id * 12.9 + fi), act1Hash(id * 78.2 + fi)) - 0.5) * 12.0;",
            "  vec2 d = wp - c;",
            "  float r = length(d) + 1e-4;",
            "  float ring = r - age * 6.0;",
            "  float amp = 0.18 * (1.0 - age) * exp(-ring * ring * 1.5);",
            "  grad += (d / r) * amp * cos(ring * 6.0);",
            "}",
            "normal = normalize(normal - uHeat * (grad.x * vAct1Tx + grad.y * vAct1Ty));"
          ].join("\n")
        );
    };
    return {
      material: material,
      textures: [],
      update: function (t, heat) { uniforms.uTime.value = t; uniforms.uHeat.value = heat; }
    };
  }

  // Steam from a simmering pot: soft, lit puffs that rise slowly, widen, drift and fade within about two seconds.
  // Steam is visible water droplets, so it is white and matte and shows mainly where the lamp lights it against
  // a dark background. Add object at the water surface (local y up). update(dt, camera, heat) each frame.
  function createSteam(THREE, opts) {
    const o = opts || {};
    const count = o.count || 36, radius = o.radius || 0.08;
    const n = noise2(71, 8), n2 = noise2(73, 16);
    const alphaMap = makeTexture(THREE, 64, function (u, v) {
      const dx = u - 0.5, dy = v - 0.5, r = Math.sqrt(dx * dx + dy * dy) * 2;
      const fall = Math.max(0, 1 - r), w = n(u, v) * 0.55 + n2(u, v) * 0.45;
      const a = Math.pow(fall, 1.5) * Math.min(1, Math.max(0, (w - 0.2) / 0.6));
      return [a, a, a];
    }, false);
    alphaMap.wrapS = alphaMap.wrapT = THREE.ClampToEdgeWrapping;
    const material = new THREE.MeshStandardMaterial({
      name: o.name || "act1_steam", color: 0xeef1f2, roughness: 1, metalness: 0,
      alphaMap: alphaMap, transparent: true, depthWrite: false, side: THREE.DoubleSide
    });
    material.customProgramCacheKey = function () { return "act1_steam_v2"; };
    material.onBeforeCompile = function (shader) {
      shader.vertexShader = shader.vertexShader
        .replace("#include <common>", "#include <common>\nattribute float aFade;\nvarying float vFade;\nvarying vec3 vSteamUp;")
        .replace("#include <begin_vertex>", "#include <begin_vertex>\nvFade = aFade;\nvSteamUp = normalize((viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz);");
      // A camera-facing puff lit from behind would turn darker than the room; steam scatters light forward and
      // brightens instead. Shading it as an upward-facing surface lets the overhead lamp light it from any view.
      shader.fragmentShader = shader.fragmentShader
        .replace("#include <common>", "#include <common>\nvarying float vFade;\nvarying vec3 vSteamUp;")
        .replace("#include <alphamap_fragment>", "#include <alphamap_fragment>\ndiffuseColor.a *= vFade;")
        .replace("#include <normal_fragment_maps>", "#include <normal_fragment_maps>\nnormal = vSteamUp;");
    };
    const geometry = new THREE.PlaneGeometry(1, 1);
    const fade = new Float32Array(count);
    geometry.setAttribute("aFade", new THREE.InstancedBufferAttribute(fade, 1));
    const mesh = new THREE.InstancedMesh(geometry, material, count);
    mesh.frustumCulled = false;
    mesh.castShadow = false;
    mesh.userData.dynamic = true;
    let seed = 97;
    const rnd = function () { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
    const parts = [];
    const spawn = function (p, age) {
      const a = rnd() * Math.PI * 2, r = Math.sqrt(rnd()) * radius * 0.8;
      p.x = Math.cos(a) * r; p.z = Math.sin(a) * r; p.y = 0;
      p.vy = 0.10 + rnd() * 0.08; p.life = 1.6 + rnd() * 1.0; p.age = age;
      p.roll = rnd() * Math.PI * 2; p.spin = (rnd() - 0.5) * 0.6; p.ph = rnd() * 10; p.s0 = 0.02 + rnd() * 0.015;
    };
    for (let i = 0; i < count; i++) { const p = {}; spawn(p, rnd() * 2.0); parts.push(p); }
    const q = new THREE.Quaternion(), qr = new THREE.Quaternion(), y = new THREE.Vector3(0, 1, 0), z = new THREE.Vector3(0, 0, 1), cam = new THREE.Vector3();
    const m = new THREE.Matrix4(), pos = new THREE.Vector3(), scl = new THREE.Vector3();
    let time = 0;
    return {
      object: mesh,
      material: material,
      textures: [alphaMap],
      update: function (dt, camera, heat) {
        time += dt;
        // Puffs stay upright and turn only about the vertical toward the camera, so they never slice through the
        // water surface below them as flat sheets with straight edges.
        mesh.worldToLocal(camera.getWorldPosition(cam));
        for (let i = 0; i < count; i++) {
          const p = parts[i];
          p.age += dt;
          if (p.age >= p.life) spawn(p, 0);
          const k = p.age / p.life;
          p.y += p.vy * dt;
          p.x += Math.sin(time * 1.7 + p.ph) * 0.02 * dt * (0.5 + k);
          p.z += Math.cos(time * 1.3 + p.ph) * 0.02 * dt * (0.5 + k);
          const s = p.s0 + 0.14 * k;
          q.setFromAxisAngle(y, Math.atan2(cam.x - p.x, cam.z - p.z));
          qr.setFromAxisAngle(z, 0.25 * Math.sin(p.roll + p.spin * p.age));
          m.compose(pos.set(p.x, p.y + s * 0.8, p.z), q.multiply(qr), scl.set(s, s * 1.6, s));
          mesh.setMatrixAt(i, m);
          fade[i] = heat * 0.22 * Math.min(1, k / 0.15) * Math.pow(1 - k, 1.5);
        }
        mesh.instanceMatrix.needsUpdate = true;
        geometry.attributes.aFade.needsUpdate = true;
      },
      dispose: function () { geometry.dispose(); material.dispose(); alphaMap.dispose(); }
    };
  }

  // The scored bore inside the sawn valve: black nylon, scored on one side (u 0.12 to 0.38 around the
  // circumference) where the spool slid along the axis. Scuffed nylon whitens and turns rough, and each score is
  // a fine groove running along v. For an open cylinder rendered BackSide, u around and v along the height.
  function createScoredBoreMaterial(THREE, opts) {
    const o = opts || {};
    const u0 = o.uStart === undefined ? 0.12 : o.uStart, u1 = o.uEnd === undefined ? 0.38 : o.uEnd;
    let seed = 131;
    const rnd = function () { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
    const scores = [];
    for (let i = 0; i < 60; i++) {
      const c = u0 + (u1 - u0) * Math.pow(rnd(), 0.8);
      const edge = Math.min(c - u0, u1 - c) / ((u1 - u0) / 2);
      scores.push({ u: c, w: 0.0010 + rnd() * 0.0024, v0: rnd() * 0.3, v1: 0.6 + rnd() * 0.4, k: (0.35 + rnd() * 0.65) * Math.min(1, edge * 2.5) });
    }
    const fine = noise2(137, 64);
    const scoreAt = function (u, v) {
      let s = 0;
      for (let i = 0; i < scores.length; i++) {
        const q = scores[i];
        let du = Math.abs(u - q.u); if (du > 0.5) du = 1 - du;
        if (du > q.w * 3 || v < q.v0 || v > q.v1) continue;
        const taper = Math.min(1, (v - q.v0) / 0.05, (q.v1 - v) / 0.05);
        s = Math.max(s, q.k * taper * Math.exp(-(du * du) / (q.w * q.w)));
      }
      return s;
    };
    const haze = function (u) { return u > u0 && u < u1 ? Math.sin((u - u0) / (u1 - u0) * Math.PI) : 0; };
    const N = 512;
    const field = new Float32Array(N * N);
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) field[y * N + x] = scoreAt(x / N, y / N);
    const at = function (u, v) { const x = ((Math.round(u * N) % N) + N) % N, y = Math.min(N - 1, Math.max(0, Math.round(v * N))); return field[y * N + x]; };
    const map = makeTexture(THREE, N, function (u, v) {
      const g = 0.075 + 0.01 * fine(u, v) + 0.06 * haze(u) + 0.40 * at(u, v);
      return [g, g, g * 0.99];
    }, true);
    const rough = makeTexture(THREE, N, function (u, v) {
      const r = 0.45 + 0.15 * haze(u) + 0.3 * at(u, v);
      return [1, r, 0];
    }, false);
    const e = 1 / N;
    const normalMap = makeTexture(THREE, N, function (u, v) {
      const dx = (at(u + e, v) - at(u - e, v)) * -7.0;
      const inv = 1 / Math.sqrt(dx * dx + 1);
      return [-dx * inv * 0.5 + 0.5, 0.5, inv * 0.5 + 0.5];
    }, false);
    for (const t of [map, rough, normalMap]) t.wrapT = THREE.ClampToEdgeWrapping;
    const material = new THREE.MeshPhysicalMaterial({
      name: o.name || "act1_nylon_bore", color: 0xffffff, map: map, roughness: 1, roughnessMap: rough, metalness: 0,
      normalMap: normalMap, normalScale: new THREE.Vector2(1.0, 1.0), side: THREE.BackSide
    });
    return { material: material, textures: [map, rough, normalMap] };
  }

  // A red cotton shop rag: twill weave (fine normal, repeated) over a large-scale color map with faded folds,
  // grease shadows and a few dark coolant-soaked spots. Cotton is matte with a soft sheen at grazing angles.
  // For a sheet of widthM x heightM with default 0..1 UVs.
  function createShopRagMaterial(THREE, opts) {
    const o = opts || {};
    const wM = o.widthM || 0.30, hM = o.heightM || 0.26;
    const big = noise2(151, 6), mid = noise2(157, 24), fine = noise2(163, 96);
    let seed = 167;
    const rnd = function () { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
    const spots = [];
    for (let i = 0; i < 5; i++) spots.push({ u: 0.15 + rnd() * 0.7, v: 0.15 + rnd() * 0.7, r: 0.03 + rnd() * 0.06 });
    const map = makeTexture(THREE, 256, function (u, v) {
      const fade = 0.85 + 0.25 * big(u, v) + 0.08 * mid(u, v) + 0.05 * fine(u, v);
      let grime = Math.max(0, mid(u, v) * 0.5 + big(u, v) * 0.5 - 0.62) * 0.9;
      for (let i = 0; i < spots.length; i++) {
        const d = Math.hypot(u - spots[i].u, v - spots[i].v) / spots[i].r + (fine(u * 0.5, v * 0.5) - 0.5) * 0.9;
        if (d < 1) grime = Math.max(grime, 0.38 * Math.min(1, (1 - d) * 3));
      }
      const k = 1 - Math.min(0.6, grime);
      return [0.34 * fade * k, 0.04 * fade * k, 0.045 * fade * k];
    }, true);
    map.wrapS = map.wrapT = THREE.ClampToEdgeWrapping;
    const T = 64;
    const weave = function (u, v) {
      const x = u * 8, y = v * 8, cx = Math.floor(x), cy = Math.floor(y);
      const warpUp = ((cx + cy) % 4 + 4) % 4 < 2;
      const fx = x - cx, fy = y - cy;
      return warpUp ? Math.sin(fx * Math.PI) * 0.8 + 0.2 * Math.sin(fy * Math.PI) : Math.sin(fy * Math.PI) * 0.8 + 0.2 * Math.sin(fx * Math.PI);
    };
    const normalMap = heightNormalMap(THREE, T, weave, 1.2);
    normalMap.repeat.set(wM / 0.0055, hM / 0.0055);
    const material = new THREE.MeshPhysicalMaterial({
      name: o.name || "act1_rag", color: 0xffffff, map: map, roughness: 0.95, metalness: 0,
      normalMap: normalMap, normalScale: new THREE.Vector2(1.0, 1.0),
      sheen: 0.6, sheenColor: new THREE.Color(0.28, 0.07, 0.07), sheenRoughness: 0.75, side: THREE.DoubleSide
    });
    return { material: material, textures: [map, normalMap] };
  }

  // Paper towel: albedo about 0.72 (bright but not white, so the quilting still shades under a close lamp),
  // fully matte, with an embossed quilt of 7 mm diamonds and fine fiber relief. map: an optional sRGB canvas the
  // caller paints stains into (its base near #f1efe9 is scaled down to the paper albedo). widthM and heightM
  // give the size of the 0..1 UV range in meters (a 62 mm roll: 0.39 around, 0.28 tall).
  function createPaperTowelMaterial(THREE, opts) {
    const o = opts || {};
    const wM = o.widthM || 0.26, hM = o.heightM || 0.28;
    const fiber = noise2(171, 128), clump = noise2(173, 16);
    const quilt = function (u, v) {
      const x = u * 8, y = v * 8;
      const a = x + y, b = x - y;
      const fa = a - Math.floor(a), fb = b - Math.floor(b);
      const pillow = Math.sin(fa * Math.PI) * Math.sin(fb * Math.PI);
      return Math.pow(pillow, 0.6) + 0.35 * fiber(u, v) + 0.15 * clump(u, v);
    };
    const normalMap = heightNormalMap(THREE, 256, quilt, 1.6);
    normalMap.repeat.set(wM / 0.056, hM / 0.056);
    const textures = [normalMap];
    let map = o.map || null;
    if (!map) {
      map = makeTexture(THREE, 256, function (u, v) {
        const g = 0.86 + 0.06 * clump(u, v) + 0.04 * fiber(u, v);
        return [g, g * 0.99, g * 0.95];
      }, true);
      textures.push(map);
    }
    const material = new THREE.MeshPhysicalMaterial({
      name: o.name || "act1_paper_towel", color: new THREE.Color(0.82, 0.82, 0.82), map: map, roughness: 1, metalness: 0,
      normalMap: normalMap, normalScale: new THREE.Vector2(0.9, 0.9), specularIntensity: 0.4, side: THREE.DoubleSide
    });
    return { material: material, textures: textures };
  }

  // Raises the effective roughness floor, caps environment reflection boost, and softly compresses extreme specular
  // spikes on bright machined dyno fittings (worm-gear hose clamps, elbows, braided hoses) so close shop lights do
  // not trigger white bloom starbursts while preserving crisp metallic shading.
  function tameDynoMetalMaterial(mat, opts) {
    if (!mat || (mat.userData && mat.userData.dynoMetalTamed)) return mat;
    const o = opts || {};
    const floor = typeof o.roughnessFloor === "number" ? o.roughnessFloor : 0.42;
    const maxEnv = typeof o.maxEnvMapIntensity === "number" ? o.maxEnvMapIntensity : 0.65;
    const specRoll = typeof o.specularRolloff === "number" ? o.specularRolloff : 0.55;
    if (!mat.userData) mat.userData = {};
    mat.userData.dynoMetalTamed = true;
    if (typeof mat.envMapIntensity === "number") {
      mat.envMapIntensity = Math.min(mat.envMapIntensity, maxEnv);
    }
    if (!mat.roughnessMap && typeof mat.roughness === "number") {
      mat.roughness = Math.max(mat.roughness, floor);
    }
    const prev = typeof mat.onBeforeCompile === "function" ? mat.onBeforeCompile : null;
    const prevKey = typeof mat.customProgramCacheKey === "function" ? mat.customProgramCacheKey : null;
    const floorStr = floor.toFixed(3);
    const rollStr = specRoll.toFixed(3);
    mat.onBeforeCompile = function (sh, r) {
      if (prev) prev.call(this, sh, r);
      sh.fragmentShader = sh.fragmentShader
        .replace(
          "#include <lights_physical_fragment>",
          "#include <lights_physical_fragment>\nmaterial.roughness = max(material.roughness, " + floorStr + ");"
        )
        .replace(
          "#include <lights_fragment_end>",
          "#include <lights_fragment_end>\nreflectedLight.directSpecular = reflectedLight.directSpecular / (vec3(1.0) + reflectedLight.directSpecular * " + rollStr + ");"
        );
    };
    mat.customProgramCacheKey = function () {
      return (prevKey ? prevKey.call(this) : "") + "|dyno_metal_tame_" + floorStr + "_" + rollStr;
    };
    mat.needsUpdate = true;
    return mat;
  }

  return {
    tameDynoMetalMaterial: tameDynoMetalMaterial,
    createPaperTowelMaterial: createPaperTowelMaterial,
    createScoredBoreMaterial: createScoredBoreMaterial,
    createShopRagMaterial: createShopRagMaterial,
    createSimmerWater: createSimmerWater,
    createSteam: createSteam,
    createTapeMaterial: createTapeMaterial,
    createGraphPaperMaterial: createGraphPaperMaterial,
    createNylonMaterial: createNylonMaterial,
    createCrustedBrassMaterial: createCrustedBrassMaterial,
    createRustMaterial: createRustMaterial,
    applyHangingClothFolds: applyHangingClothFolds,
    COOLANT: COOLANT,
    PARAFFIN_WAX: PARAFFIN_WAX,
    createCoolantMaterial: createCoolantMaterial,
    createThinGlassMaterial: createThinGlassMaterial,
    setCondensation: setCondensation,
    createBubbleMaterial: createBubbleMaterial,
    createParaffinWaxMaterial: createParaffinWaxMaterial,
    createDyeStainTexture: createDyeStainTexture,
    createUvDye: createUvDye,
    createWetStainMaterial: createWetStainMaterial
  };
});
