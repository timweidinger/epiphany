// Act 1 garage lighting: every direct light comes from a visible source (the overhead shop fixture, the
// bench lamp, the window), with soft shadows that ground props. game.html builds the lights; this file
// places, shadows and balances them, and re-balances after each time-of-day change.
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.EPIPHANY_GARAGE_LIGHTING = factory();
})(typeof globalThis !== "undefined" ? globalThis : window, function () {
  "use strict";

  const SHOP_FIXTURE = [0.0, 2.50, -1.35];

  // The baked Cycles lightmap and the environment map lit every surface evenly from everywhere; both are
  // scaled down so the fixture, the lamp and the window carry the light. The path tracer uses 0.26.
  const LIGHTMAP_SCALE = 0.4;

  // Intensities per time of day. Unlisted lights keep game.html's values.
  const BALANCE = {
    night: {
      environment: 0.32, overheadKey: 12.0, edisonLight: 1.6, lampBounceLight: 0.16, shelfAccentLight: 0.0,
      bayShelfFill: 0.0, engineBayBounce: 0.30, hoodUnderBounce: 0.45, dynoBenchKey: 0.0, hemiLight: 0.10
    },
    morning: {
      environment: 0.6, overheadKey: 4.0, edisonLight: 0.5, lampBounceLight: 0.12, shelfAccentLight: 0.0,
      bayShelfFill: 0.0, engineBayBounce: 0.25, hoodUnderBounce: 0.35, dynoBenchKey: 0.0
    }
  };

  // Morning sun is a warm beam in a neutral room, not an amber wash over everything.
  const MORNING_COLORS = { windowLight: 0xffdcb4, dawnDoorLight: 0xffd2a8, hemiLight: 0xc9ccd0, hemiGround: 0x2a2621 };

  function install(opts) {
    const L = opts.lights;
    const lookdev = opts.lookdev;
    const key = L.bayWarmLight;
    const shadow = function (light, size, o) {
      if (lookdev && lookdev.applyCleanShadowBias) lookdev.applyCleanShadowBias(light, size, o);
    };

    // The overhead twin-tube fixture: a wide, soft, downward key that casts the room's grounding shadows.
    key.position.set(SHOP_FIXTURE[0], SHOP_FIXTURE[1], SHOP_FIXTURE[2]);
    key.target.position.set(-0.55, 0.0, -1.55);
    key.target.updateMatrixWorld();
    key.color.setHex(0xfff1dc);
    key.angle = Math.PI * 0.36;
    key.penumbra = 1.0;
    key.decay = 2.0;
    key.distance = 0.0;
    shadow(key, 2048, { near: 0.25, far: 4.2, bias: -0.0004, normalBias: 0.02, radius: 7.0 });

    // The bench lamp: tighter shadows so parts on the mat sit on it.
    if (L.benchSpot) {
      L.benchSpot.decay = 2.0;
      L.benchSpot.distance = 0.0;
      L.benchSpot.penumbra = 0.85;
      shadow(L.benchSpot, 2048, { near: 0.08, far: 3.0, bias: -0.0003, normalBias: 0.01, radius: 3.2 });
    }

    function apply(isMorning) {
      const bal = isMorning ? BALANCE.morning : BALANCE.night;
      key.intensity = bal.overheadKey;
      if (opts.scene) opts.scene.environmentIntensity = bal.environment;
      Object.keys(bal).forEach(function (name) {
        if (L[name]) L[name].intensity = bal[name];
      });
      if (isMorning) {
        if (L.windowLight) L.windowLight.color.setHex(MORNING_COLORS.windowLight);
        if (L.dawnDoorLight) L.dawnDoorLight.color.setHex(MORNING_COLORS.dawnDoorLight);
        if (L.hemiLight) {
          L.hemiLight.color.setHex(MORNING_COLORS.hemiLight);
          L.hemiLight.groundColor.setHex(MORNING_COLORS.hemiGround);
        }
      }
    }

    apply(false);
    return { apply: apply, key: key, lightMapScale: LIGHTMAP_SCALE };
  }

  // A reflection of this garage for glossy surfaces such as car paint: the room rendered once into a cube map
  // from `position`, with `hide` objects (the car itself) hidden, then prefiltered for roughness. Call
  // capture() again after the lighting changes; dispose() frees every GPU resource.
  function createRoomProbe(opts) {
    const THREE = opts.THREE;
    const renderer = opts.renderer;
    const scene = opts.scene;
    const cubeTarget = new THREE.WebGLCubeRenderTarget(opts.size || 256, { type: THREE.HalfFloatType });
    const cubeCamera = new THREE.CubeCamera(0.05, 30, cubeTarget);
    const pos = opts.position;
    cubeCamera.position.set(pos[0], pos[1], pos[2]);
    let pmrem = null;
    let envTarget = null;

    function capture(hide) {
      const hidden = (hide || []).filter(function (o) { return o && o.visible; });
      hidden.forEach(function (o) { o.visible = false; });
      cubeCamera.update(renderer, scene);
      hidden.forEach(function (o) { o.visible = true; });
      if (!pmrem) pmrem = new THREE.PMREMGenerator(renderer);
      const next = pmrem.fromCubemap(cubeTarget.texture, envTarget || undefined);
      envTarget = next;
      return envTarget.texture;
    }

    function dispose() {
      cubeTarget.dispose();
      if (envTarget) envTarget.dispose();
      if (pmrem) pmrem.dispose();
      envTarget = null;
      pmrem = null;
    }

    return { capture: capture, dispose: dispose, get texture() { return envTarget ? envTarget.texture : null; } };
  }

  // Reflections for the dyno's sight glass, coolant, bubbles and pressure gauge lens: the room seen from the middle of the coolant
  // column, so the glass and the meniscus reflect the shop tubes and the bench instead of a generic sky.
  // Those materials are hidden while capturing so the probe does not see itself.
  const DYNO_REFLECTIVE = /borosilicate|acrylic_tube|dyno_fluid|dyno_meniscus|act1_bubble|gauge_glass/i;

  function createDynoReflections(opts) {
    const THREE = opts.THREE;
    let probe = null;

    function capture(fluidObject) {
      if (!fluidObject) return null;
      const mats = new Set();
      opts.scene.traverse(function (o) {
        if (!o.isMesh || !o.material) return;
        (Array.isArray(o.material) ? o.material : [o.material]).forEach(function (m) {
          if (m && DYNO_REFLECTIVE.test(m.name || "")) mats.add(m);
        });
      });
      const c = new THREE.Box3().setFromObject(fluidObject).getCenter(new THREE.Vector3());
      if (!probe) probe = createRoomProbe({ THREE: THREE, renderer: opts.renderer, scene: opts.scene, position: [c.x, c.y, c.z], size: 128 });
      const tex = probe.capture(Array.from(mats));
      mats.forEach(function (m) {
        if (m.envMap !== tex) { m.envMap = tex; m.needsUpdate = true; }
      });
      return tex;
    }

    function dispose() {
      if (probe) probe.dispose();
      probe = null;
    }

    return { capture: capture, dispose: dispose };
  }

  return {
    install: install,
    createRoomProbe: createRoomProbe,
    createDynoReflections: createDynoReflections,
    BALANCE: BALANCE,
    SHOP_FIXTURE: SHOP_FIXTURE,
    LIGHTMAP_SCALE: LIGHTMAP_SCALE
  };
});
