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

  return {
    COOLANT: COOLANT,
    createCoolantMaterial: createCoolantMaterial,
    createThinGlassMaterial: createThinGlassMaterial,
    createBubbleMaterial: createBubbleMaterial
  };
});
