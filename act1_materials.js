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

  return {
    COOLANT: COOLANT,
    createCoolantMaterial: createCoolantMaterial,
    createThinGlassMaterial: createThinGlassMaterial,
    createBubbleMaterial: createBubbleMaterial,
    createDyeStainTexture: createDyeStainTexture,
    createUvDye: createUvDye,
    createWetStainMaterial: createWetStainMaterial
  };
});
