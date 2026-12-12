// Act 1 garage lighting. One canonical fixture list, FIXTURES, in real units, drives the raster lights, the path
// tracer's lights and the room-bounce bake (epi-clarity's tools read it with require()). There are no fill or
// "bounce" lights: indirect light comes from the baked lightmap and the environment only.
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.EPIPHANY_GARAGE_LIGHTING = factory();
})(typeof globalThis !== "undefined" ? globalThis : window, function () {
  "use strict";

  // Scene light units per lumen (and per lux for the sun). It keeps one shop fixture's on-axis intensity near the
  // old key's 12; exposure is set against real photos on top of it.
  const LUMEN_SCALE = 0.0075;
  // The camera is white-balanced to the shop tubes, so they render neutral and other sources are tinted against them.
  const WHITE_BALANCE_K = 4000;

  // A 4-foot two-tube T8 shop light: 2 x 2,600 lm, 4000 K, emitting area 1.17 x 0.13 m along x, facing down. The
  // tubes hang bare under a flat strip with no reflector hood, so light leaving them sideways and a little above
  // horizontal gets past the strip's edges: about 15% of the output goes up, which lights the ceiling directly.
  // The path tracer and the bake model that share as an upward area light above the strip; raster has no upward
  // light, so the bake carries its direct term too.
  const SHOP_LIGHT = { kind: "tube", lumens: 5200, kelvin: 4000, size: [1.17, 0.13], axis: [1, 0, 0], aim: [0, -1, 0], upFraction: 0.15, states: ["night", "dawn"], baked: true };
  // The west window (x -3.49, y 1.18 to 2.11, z -0.46 to 1.36). The low morning sun comes through it.
  const WINDOW_CENTER = [-3.49, 1.65, 0.45];

  // Entry format, shared with epi-clarity's bake: { id, kind: "tube" | "bulb" | "sun", states, lumens (total flux)
  // or lux (sun), kelvin, position (world meters), size [length, width] and axis (tubes), aim (facing direction),
  // baked }. Positions are world space for the current room layout (the bench group moved +1.0 m in x).
  const FIXTURE_LIST = [
    // Three shop fixtures, as in a typical two-car garage, all on at night and at 8:10 AM: between the bench and the
    // car, over the car's bay and over the right bay. Each is its own node in garage_shell.glb, hung under a joist.
    Object.assign({ id: "shop_bench", position: [0.0, 2.535, -1.35], shellNode: "garage_shop_light", shadowMapSize: 1024 }, SHOP_LIGHT),
    Object.assign({ id: "shop_car", position: [-1.65, 2.535, -0.5116], shellNode: "garage_shop_light_car" }, SHOP_LIGHT),
    Object.assign({ id: "shop_right_bay", position: [1.75, 2.535, 0.3012], shellNode: "garage_shop_light_right_bay", shadowMapSize: 1024 }, SHOP_LIGHT),
    // The desk lamp: a 1,100 lm 2700 K bulb in a shade that passes about 75% of it through its 7 cm mouth. Position
    // and aim are the mouth's center and normal, measured from prop_lamp. A live light only, not baked.
    { id: "bench_lamp", kind: "bulb", lumens: 1100, kelvin: 2700, shadeEfficiency: 0.75, halfAngleDeg: 55, radius: 0.035,
      position: [0.614, 1.474, -2.648], aim: [0.400, -0.916, 0.021], states: ["night", "dawn"], baked: false },
    // Early morning sun (~19.5 deg up) streaming warm golden sunrise light through backyard trees and dusty garage glass.
    // Slightly north-of-west aim (+z) keeps rays inside the bay and prevents grazing leaks onto the closed garage door.
    { id: "sun", kind: "sun", lux: 3200, kelvin: 3100, aim: [0.942, -0.334, 0.020], states: ["dawn"], baked: true }
  ];
  const inState = function (state) { return FIXTURE_LIST.filter(function (f) { return f.states.indexOf(state) !== -1; }); };
  // Environment intensity per state, the stand-in for indirect light until the bake lands. Exposure is not here:
  // it is epi-perf's grade setting.
  const ENVIRONMENT = { night: 0.32, dawn: 0.48 };
  const FIXTURES = Object.freeze({
    K: LUMEN_SCALE,
    list: FIXTURE_LIST,
    night: inState("night"),
    dawn: inState("dawn"),
    environmentIntensity: ENVIRONMENT
  });

  // The old Cycles lightmap and the environment map stand in for indirect light until epi-clarity's bake lands.
  const LIGHTMAP_SCALE = 0.4;

  // Linear RGB of a blackbody at kelvin, white-balanced to WHITE_BALANCE_K and normalized so the largest channel is 1.
  function kelvinRgb(kelvin) {
    const raw = function (k) {
      const t = k / 100;
      const r = t <= 66 ? 255 : 329.698727446 * Math.pow(t - 60, -0.1332047592);
      const g = t <= 66 ? 99.4708025861 * Math.log(t) - 161.1195681661 : 288.1221695283 * Math.pow(t - 60, -0.0755148492);
      const b = t >= 66 ? 255 : t <= 19 ? 0 : 138.5177312231 * Math.log(t - 10) - 305.0447927307;
      return [r, g, b].map(function (c) {
        const s = Math.min(Math.max(c, 0), 255) / 255;
        return s <= 0.04045 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
      });
    };
    const c = raw(kelvin), w = raw(WHITE_BALANCE_K);
    const rgb = c.map(function (v, i) { return v / w[i]; });
    const max = Math.max(rgb[0], rgb[1], rgb[2]);
    return rgb.map(function (v) { return v / max; });
  }

  // Scene-unit strengths per fixture: candela-like intensity for raster spots, luminance for path-traced area
  // lights, illuminance for the sun.
  function rasterIntensity(f) {
    if (f.kind === "tube") return (1 - (f.upFraction || 0)) * f.lumens * LUMEN_SCALE / Math.PI;
    if (f.kind === "bulb") return f.shadeEfficiency * f.lumens * LUMEN_SCALE / (2 * Math.PI * (1 - Math.cos(f.halfAngleDeg * Math.PI / 180)));
    return f.lux * LUMEN_SCALE;
  }
  // upward selects a tube's upward share instead of its downward one.
  function areaLuminance(f, upward) {
    const up = f.upFraction || 0;
    if (f.kind === "tube") return (upward ? up : 1 - up) * f.lumens * LUMEN_SCALE / (Math.PI * f.size[0] * f.size[1]);
    return f.shadeEfficiency * f.lumens * LUMEN_SCALE / (Math.PI * Math.PI * f.radius * f.radius);
  }

  function install(opts) {
    const THREE = opts.THREE;
    const scene = opts.scene;
    const lookdev = opts.lookdev;
    const shadow = function (light, size, o) {
      if (lookdev && lookdev.applyCleanShadowBias) lookdev.applyCleanShadowBias(light, size, o);
    };
    const lights = {};

    FIXTURE_LIST.forEach(function (f) {
      const rgb = kelvinRgb(f.kelvin);
      let light;
      if (f.kind === "sun") {
        light = new THREE.DirectionalLight(0xffffff, rasterIntensity(f));
        light.position.set(WINDOW_CENTER[0] - f.aim[0] * 6, WINDOW_CENTER[1] - f.aim[1] * 6, WINDOW_CENTER[2] - f.aim[2] * 6);
        light.target.position.set(WINDOW_CENTER[0], WINDOW_CENTER[1], WINDOW_CENTER[2]);
        shadow(light, 2048, { left: -4.4, right: 4.4, top: 3.9, bottom: -2.3, near: 3.0, far: 15.5, bias: -0.0002, normalBias: 0.006, radius: 3.5 });
      } else if (f.kind === "tube") {
        // A downward Lambertian panel: on-axis intensity flux / pi, falling off smoothly to zero at 75 degrees. A
        // wider cone needs a shadow map so wide that its texels are centimeters across at the car, which shows as a
        // fine crosshatch of self-shadowing on curved panels; the light past 75 degrees only grazes the upper walls.
        light = new THREE.SpotLight(0xffffff, rasterIntensity(f), 0, 75 * Math.PI / 180, 1.0, 2.0);
        light.position.set(f.position[0], f.position[1] - 0.01, f.position[2]);
        light.target.position.set(f.position[0], 0, f.position[2]);
        shadow(light, f.shadowMapSize || 2048, { near: 0.25, far: 4.2, bias: -0.0004, normalBias: 0.03, radius: 7.0 });
        // The car's fixture gets the 2048 map, since the car's curved panels show shadow texels most.
      } else {
        light = new THREE.SpotLight(0xffffff, rasterIntensity(f), 0, f.halfAngleDeg * Math.PI / 180, 0.85, 2.0);
        light.position.set(f.position[0], f.position[1], f.position[2]);
        light.target.position.set(f.position[0] + f.aim[0], f.position[1] + f.aim[1], f.position[2] + f.aim[2]);
        shadow(light, 2048, { near: 0.05, far: 3.0, bias: -0.0003, normalBias: 0.01, radius: 3.2 });
      }
      light.name = "fixture_" + f.id;
      light.color.setRGB(rgb[0], rgb[1], rgb[2]);
      scene.add(light);
      scene.add(light.target);
      light.target.updateMatrixWorld();
      lights[f.id] = light;
    });

    // Subtle reflected shop-light bounce under the propped-open hood so the engine bay valve and hose clamps stay
    // readable instead of falling into crushed black shadow. Short range and raster-only (ptIgnore).
    let underHoodBounce = null;
    // Warm golden floor bounce active only at dawn (off at night) so sunlit concrete radiates sunrise warmth across
    // the bay and lower workbench without blowing out car roof/hood panels or dawn hands. Raster-only (ptIgnore).
    let dawnFloorBounce = null;
    // Very subtle grounded warm indirect bounce toward the exposed rafters above the car bay and the upper north
    // brick above the pegboard so wood rafters and brick courses retain detail instead of crushing to pure black.
    let ceilingBounceCar = null;
    let upperWallBounceBench = null;
    // Subtle warm bounce fills into the darkest recessed corners of the east-wall metal shelving units so bottles,
    // cans, and cartons retain cozy depth without washing out shelf contact shadows. Raster-only (ptIgnore).
    let shelfCornerBounce = null;
    let shelfBayBounce = null;
    // Subtle warm concrete floor-bounce fill under the car nose so the ribbed cast-aluminum oil pan, hex drain plug,
    // exhaust downpipe, heat shield, sway bar, and lower control arms stay readable above the coolant cardboard. Raster-only (ptIgnore).
    let underCarFloorBounce = null;
    // Gentle warm ambient bounce into the rear-left corner behind the sedan so stacked winter wheels, jack stands,
    // safety can, and leaning push broom read with grounded depth instead of crushing to pure black. Raster-only (ptIgnore).
    let rearLeftCornerBounce = null;
    if (THREE && typeof THREE.PointLight === "function" && scene) {
      underHoodBounce = new THREE.PointLight(0xfff1dc, 0.55, 1.85, 2.0);
      underHoodBounce.name = "under_hood_shop_bounce";
      underHoodBounce.position.set(-1.84, 1.15, -1.56);
      underHoodBounce.castShadow = false;
      underHoodBounce.userData = { ptIgnore: true };
      scene.add(underHoodBounce);

      if (typeof THREE.SpotLight === "function") {
        // Broad downward warm-amber cone over the sunlit open concrete bay (clear of the car's door and roof panels)
        // so the floor and workbench edge radiate sunrise warmth without adding a point-bulb dot on the car door.
        dawnFloorBounce = new THREE.SpotLight(0xffad48, 0.0, 7.5, 52 * Math.PI / 180, 1.0, 1.5);
        dawnFloorBounce.name = "dawn_floor_bounce";
        dawnFloorBounce.position.set(1.25, 2.35, 0.10);
        if (dawnFloorBounce.target && dawnFloorBounce.target.position) {
          dawnFloorBounce.target.position.set(1.25, 0.0, 0.10);
          scene.add(dawnFloorBounce.target);
          dawnFloorBounce.target.updateMatrixWorld();
        }
        dawnFloorBounce.castShadow = false;
        dawnFloorBounce.visible = false;
        dawnFloorBounce.userData = { ptIgnore: true };
        scene.add(dawnFloorBounce);

        ceilingBounceCar = new THREE.SpotLight(0xffe4c4, 0.46, 5.8, 76 * Math.PI / 180, 1.0, 1.4);
        ceilingBounceCar.name = "garage_ceiling_bounce_car";
        ceilingBounceCar.position.set(-1.35, 1.58, -0.35);
        if (ceilingBounceCar.target && ceilingBounceCar.target.position) {
          ceilingBounceCar.target.position.set(-1.65, 3.10, -0.60);
          scene.add(ceilingBounceCar.target);
          ceilingBounceCar.target.updateMatrixWorld();
        }
        ceilingBounceCar.castShadow = false;
        ceilingBounceCar.userData = { ptIgnore: true };
        scene.add(ceilingBounceCar);

        upperWallBounceBench = new THREE.SpotLight(0xffe0bc, 0.48, 5.6, 74 * Math.PI / 180, 1.0, 1.4);
        upperWallBounceBench.name = "garage_upper_wall_bounce";
        upperWallBounceBench.position.set(0.55, 1.48, -1.25);
        if (upperWallBounceBench.target && upperWallBounceBench.target.position) {
          upperWallBounceBench.target.position.set(0.50, 2.55, -3.14);
          scene.add(upperWallBounceBench.target);
          upperWallBounceBench.target.updateMatrixWorld();
        }
        upperWallBounceBench.castShadow = false;
        upperWallBounceBench.userData = { ptIgnore: true };
        scene.add(upperWallBounceBench);

        shelfCornerBounce = new THREE.SpotLight(0xffddb0, 0.56, 4.4, 72 * Math.PI / 180, 1.0, 1.5);
        shelfCornerBounce.name = "garage_shelf_corner_bounce";
        shelfCornerBounce.position.set(1.58, 1.28, -1.62);
        if (shelfCornerBounce.target && shelfCornerBounce.target.position) {
          shelfCornerBounce.target.position.set(2.96, 1.06, -2.56);
          scene.add(shelfCornerBounce.target);
          shelfCornerBounce.target.updateMatrixWorld();
        }
        shelfCornerBounce.castShadow = false;
        shelfCornerBounce.userData = { ptIgnore: true };
        scene.add(shelfCornerBounce);

        shelfBayBounce = new THREE.SpotLight(0xffdab0, 0.48, 3.8, 70 * Math.PI / 180, 1.0, 1.5);
        shelfBayBounce.name = "garage_shelf_bay_bounce";
        shelfBayBounce.position.set(1.88, 1.18, -1.22);
        if (shelfBayBounce.target && shelfBayBounce.target.position) {
          shelfBayBounce.target.position.set(3.22, 0.98, -1.62);
          scene.add(shelfBayBounce.target);
          shelfBayBounce.target.updateMatrixWorld();
        }
        shelfBayBounce.castShadow = false;
        shelfBayBounce.userData = { ptIgnore: true };
        scene.add(shelfBayBounce);

        underCarFloorBounce = new THREE.SpotLight(0xffdfb8, 0.50, 1.35, 62 * Math.PI / 180, 1.0, 1.6);
        underCarFloorBounce.name = "under_car_floor_bounce";
        underCarFloorBounce.position.set(-1.68, 0.068, -1.52);
        if (underCarFloorBounce.target && underCarFloorBounce.target.position) {
          underCarFloorBounce.target.position.set(-1.68, 0.42, -1.44);
          scene.add(underCarFloorBounce.target);
          underCarFloorBounce.target.updateMatrixWorld();
        }
        underCarFloorBounce.castShadow = false;
        underCarFloorBounce.userData = { ptIgnore: true };
        scene.add(underCarFloorBounce);

        rearLeftCornerBounce = new THREE.SpotLight(0xffe0b8, 1.65, 4.2, 48 * Math.PI / 180, 1.0, 1.35);
        rearLeftCornerBounce.name = "garage_rear_left_corner_bounce";
        rearLeftCornerBounce.position.set(-2.20, 2.05, 2.05);
        if (rearLeftCornerBounce.target && rearLeftCornerBounce.target.position) {
          rearLeftCornerBounce.target.position.set(-2.95, 0.42, 2.55);
          scene.add(rearLeftCornerBounce.target);
          rearLeftCornerBounce.target.updateMatrixWorld();
        }
        rearLeftCornerBounce.castShadow = false;
        rearLeftCornerBounce.userData = { ptIgnore: true };
        scene.add(rearLeftCornerBounce);
      }
    }

    const DAWN_BEAM_COLOR = 0xffc670;
    const DAWN_BEAM_OPACITY = 0.046;
    let beam = null, nightBeam = null, beamDawnApplied = false;
    function aimBeam(isMorning) {
      if (!beam) return;
      const uniforms = beam.material && beam.material.uniforms ? beam.material.uniforms : null;
      if (!isMorning) {
        beam.position.copy(nightBeam.pos);
        beam.quaternion.copy(nightBeam.quat);
        beam.scale.copy(nightBeam.scale);
        if (beamDawnApplied && uniforms && uniforms.uOpacity && uniforms.uOpacity.value === DAWN_BEAM_OPACITY) {
          if (uniforms.uColor && uniforms.uColor.value && typeof uniforms.uColor.value.setHex === "function") {
            uniforms.uColor.value.setHex(0x465c7a);
          }
          uniforms.uOpacity.value = 0.012;
        }
        beamDawnApplied = false;
      } else {
        // The golden dawn dust shaft runs from the upper west window along the low morning sun direction, clearing
        // the car roof and window sill so it creates a gentle volumetric sheen without a hard bright oval on the sill.
        const d = FIXTURE_LIST.filter(function (f) { return f.kind === "sun"; })[0].aim;
        beam.position.set(WINDOW_CENTER[0] + 0.14, WINDOW_CENTER[1] + 0.28, WINDOW_CENTER[2]);
        beam.quaternion.setFromUnitVectors(beam.up.clone().set(0, -1, 0), beam.up.clone().set(d[0], d[1], d[2]).normalize());
        beam.scale.set(0.38, 0.42, 0.88);
        if (uniforms) {
          if (uniforms.uColor && uniforms.uColor.value && typeof uniforms.uColor.value.setHex === "function") {
            uniforms.uColor.value.setHex(DAWN_BEAM_COLOR);
          }
          if (uniforms.uOpacity) {
            uniforms.uOpacity.value = DAWN_BEAM_OPACITY;
          }
        }
        beamDawnApplied = true;
      }
      beam.updateMatrixWorld();
    }

    const DYNO_METAL_FLOORS = [
      [/^Mat_Brushed_Stainless/i, 0.46, 0.62, 0.70],
      [/^Mat_Brushed_Aluminum/i, 0.44, 0.62, 0.65],
      [/^Mat_Braided_Steel_Hose/i, 0.38, 0.72, 0.45],
      [/^Mat_TIG_Weld_Steel/i, 0.40, 0.68, 0.50],
      [/^Mat_Dyno_Alum_Caustic/i, 0.40, 0.68, 0.50]
    ];

    function polishDynoScene(targetScene) {
      if (!targetScene || typeof targetScene.traverse !== "function") return;
      const act1Mat = typeof globalThis !== "undefined" ? globalThis.EPIPHANY_ACT1_MATERIALS : null;
      targetScene.traverse(function (o) {
        if (o.isPointLight && !o.name && o.color && typeof o.color.getHex === "function") {
          const hex = o.color.getHex();
          if (hex === 0x168a28 || hex === 0x1a8832) {
            // Keep coolant refraction tint strictly inside the dyno frame so it never spills green onto the bench vise.
            o.distance = hex === 0x168a28 ? 0.22 : 0.26;
            if (o.position && o.position.z < -2.0 && o.position.x > 0.0) {
              o.position.set(0.196, hex === 0x168a28 ? 1.08 : 1.12, -2.356);
            }
            o.color.setRGB(0.14, 0.19, 0.05);
          }
        }
        if (!o.isMesh || !o.material) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        mats.forEach(function (m) {
          if (!m) return;
          const mn = m.name || "";
          if (mn === "act1_bubble") o.receiveShadow = true;
          if (/^Mat_Dyno_Alum_Caustic$/i.test(mn) && typeof m.emissiveIntensity === "number" && m.emissiveIntensity > 0.4) {
            m.emissiveIntensity = 0.35;
          }
          for (let i = 0; i < DYNO_METAL_FLOORS.length; i++) {
            const rule = DYNO_METAL_FLOORS[i];
            if (rule[0].test(mn)) {
              if (act1Mat && typeof act1Mat.tameDynoMetalMaterial === "function") {
                act1Mat.tameDynoMetalMaterial(m, { roughnessFloor: rule[1], maxEnvMapIntensity: rule[2], specularRolloff: rule[3] });
              } else if (typeof m.envMapIntensity === "number") {
                m.envMapIntensity = Math.min(m.envMapIntensity, rule[2]);
              }
              break;
            }
          }
        });
      });
    }

    let exterior = null;
    let lastMorning = false;
    let benchLampOn = true;
    let benchLampBulbMat = null;
    let benchLampBulbBaseEmissive = 4.2;
    let rightBayTubeMat = null;
    let rightBayTubeBaseEmissive = 3.0;
    const rightBayNominal = lights.shop_right_bay ? lights.shop_right_bay.intensity : 0;
    const rightBayBaseRgb = kelvinRgb(SHOP_LIGHT.kelvin);
    let lastRightBayWritten = rightBayNominal;
    let animElapsed = 0;
    let lastRenderMs = 0;
    const doorPanelMats = [];
    const windowTrimMats = [];
    const ownedMaterials = [];
    const ownedGeometries = [];
    const ownedTextures = [];
    const ownedObjects = [];
    let shadowCapGroup = null;
    let shadowCapMat = null;
    let lockerBoxRestenciled = false;
    let assemblyVisePolished = false;
    let redundantTowelCleared = false;
    let coolantPuddleUpgraded = false;
    let fenderToolsGrounded = false;
    let valveWeepCrustAdded = false;
    let tireCardboardShadowAdded = false;
    let tapeGunShadowAdded = false;
    let tapeGunNode = null;
    let tapeGunShadowMesh = null;
    let fanHeadNode = null;
    let fanHeadBaseYaw = 0;
    let fanBladesNode = null;
    let radioNode = null;
    let radioDialMat = null;
    let radioLedMat = null;
    let radioDialGlow = null;
    let phoneHandsetNode = null;
    let phoneHandsetRestPos = null;
    const phonePivotOffset = THREE && typeof THREE.Vector3 === "function" ? new THREE.Vector3() : null;
    const dynoCondDummy = THREE && typeof THREE.Object3D === "function" ? new THREE.Object3D() : null;

    const sunFixture = FIXTURE_LIST.filter(function (f) { return f.kind === "sun"; })[0];
    const dustMotes = createWindowDustMotes(THREE, sunFixture ? sunFixture.aim : [0.942, -0.334, 0.020]);
    if (dustMotes && scene && typeof scene.add === "function") scene.add(dustMotes.object);
    const shopDustMotes = createShopBeamDustMotes(THREE);
    if (shopDustMotes && scene && typeof scene.add === "function") scene.add(shopDustMotes.object);
    const sunDapple = createWindowSunDapple(THREE);
    if (sunDapple && scene && typeof scene.add === "function") scene.add(sunDapple.object);

    function polishGarageProps(targetScene) {
      if (!targetScene || typeof targetScene.traverse !== "function") return;
      if (!lockerBoxRestenciled) {
        targetScene.traverse(function (o) {
          if (lockerBoxRestenciled || !o || !o.children || o.children.length < 7) return;
          let boxCount = 0;
          let sphereCount = 0;
          let cylCount = 0;
          let boxTex = null;
          for (let i = 0; i < o.children.length; i++) {
            const c = o.children[i];
            if (!c || !c.isMesh || !c.geometry) continue;
            const gt = c.geometry.type || "";
            if (gt === "BoxGeometry") {
              boxCount++;
              const m = c.material;
              if (!boxTex && m && m.map && m.map.isCanvasTexture && m.map.image &&
                  m.map.image.width === 256 && m.map.image.height === 256) {
                boxTex = m.map;
              }
            } else if (gt === "SphereGeometry") {
              sphereCount++;
            } else if (gt === "CylinderGeometry") {
              cylCount++;
            }
          }
          if (boxCount >= 5 && sphereCount >= 1 && cylCount >= 2 && boxTex && boxTex.image && typeof boxTex.image.getContext === "function") {
            const g = boxTex.image.getContext("2d");
            if (g) {
              const w = boxTex.image.width, h = boxTex.image.height;
              g.fillStyle = "#a98556";
              g.fillRect(0, 0, w, h);
              let seed = 3;
              const nextRnd = function () { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
              for (let y = 0; y < h; y += 3) {
                g.fillStyle = "rgba(60,40,20," + (0.04 + nextRnd() * 0.05).toFixed(3) + ")";
                g.fillRect(0, y, w, 1);
              }
              g.fillStyle = "rgba(30,20,10,0.78)";
              g.font = "700 28px Arial";
              g.fillText("LOCKER 1147", 24, 140);
              boxTex.needsUpdate = true;
              o.userData.lockerRestenciled = "LOCKER 1147";
              lockerBoxRestenciled = true;
            }
          }
        });
      }
      if (!assemblyVisePolished && THREE && typeof THREE.Mesh === "function" && typeof THREE.MeshStandardMaterial === "function" &&
          typeof THREE.Shape === "function" && typeof THREE.ExtrudeGeometry === "function" && typeof THREE.LatheGeometry === "function") {
        const av = typeof targetScene.getObjectByName === "function" ? targetScene.getObjectByName("assembly_vise") : null;
        if (av && !av.userData.polishedVise && av.children && av.children.length >= 7) {
          upgradeAssemblyVise(THREE, av, ownedGeometries, ownedMaterials);
          assemblyVisePolished = true;
        }
      }
      if (!redundantTowelCleared) {
        // Relocate the discovery white paper towel roll off the bench foam onto the wall-mounted blue shop towel roll
        // as an invisible hit proxy, keeping the blue wall roll and shipping foam visually clean and unblocked while
        // preserving full click interaction for the coolant-dab discovery step.
        let foundRoll = null;
        let foundSheet = null;
        targetScene.traverse(function (o) {
          if (!o || !o.children || o.children.length !== 3) return;
          if (!foundRoll && o.position && Math.abs(o.position.y - 0.9) < 0.05 && o.position.x > 1.5 && o.position.z < -2.4) {
            let hasBody = false, hasEnd = false, hasCore = false;
            for (let i = 0; i < o.children.length; i++) {
              const c = o.children[i];
              if (!c || !c.isMesh || !c.geometry) continue;
              const gt = c.geometry.type || "";
              const mn = (c.material && c.material.name) || "";
              if (gt === "CylinderGeometry" && mn === "act1_paper_towel") hasBody = true;
              else if (gt === "RingGeometry" && mn === "act1_paper_towel") hasEnd = true;
              else if (gt === "CylinderGeometry" && mn !== "act1_paper_towel") hasCore = true;
            }
            if (hasBody && hasEnd && hasCore) foundRoll = o;
          }
        });
        if (foundRoll) {
          const rollParent = foundRoll.parent;
          if (rollParent && rollParent.children) {
            for (let i = 0; i < rollParent.children.length; i++) {
              const sib = rollParent.children[i];
              if (sib && sib.isMesh && sib.geometry && sib.geometry.type === "PlaneGeometry" &&
                  sib.material && sib.material.name === "act1_paper_towel" &&
                  sib.position && sib.position.x > 1.6 && sib.position.z < -2.5 && sib.position.y > 0.92) {
                foundSheet = sib;
                break;
              }
            }
          }
          foundRoll.position.set(2.03, 1.48, -3.05);
          foundRoll.rotation.set(0, 0, Math.PI / 2);
          foundRoll.children.forEach(function (c) {
            if (!c || !c.isMesh) return;
            const gt = c.geometry && c.geometry.type;
            const mn = (c.material && c.material.name) || "";
            if (gt === "CylinderGeometry" && mn === "act1_paper_towel") {
              c.castShadow = false;
              c.receiveShadow = false;
              c.material.transparent = true;
              c.material.opacity = 0.0;
              c.material.depthWrite = false;
              c.material.needsUpdate = true;
            } else {
              c.visible = false;
            }
          });
          if (foundSheet) {
            foundSheet.position.set(2.03, 1.36, -3.08);
            foundSheet.scale.set(0.001, 0.001, 0.001);
          }
          foundRoll.userData.relocatedToWallShopRoll = true;
          redundantTowelCleared = true;
        }
      }
      // Upgrade under-car cardboard coolant stain from flat matte grey into a glistening wet emerald-green
      // ethylene-glycol antifreeze puddle with darker saturated damp cardboard soak halo and wet meniscus specular.
      if (!coolantPuddleUpgraded && THREE && typeof THREE.PlaneGeometry === "function" &&
          typeof THREE.Mesh === "function" && typeof THREE.CanvasTexture === "function" &&
          typeof document !== "undefined") {
        let foundCardboard = null;
        let foundStain = null;
        targetScene.traverse(function (o) {
          if (foundCardboard || !o || !o.children || o.children.length < 2) return;
          let hasCard = false;
          let stainMesh = null;
          for (let i = 0; i < o.children.length; i++) {
            const c = o.children[i];
            if (!c || !c.isMesh || !c.geometry) continue;
            const gt = c.geometry.type || "";
            if (gt === "BoxGeometry" && c.material && c.material.map && c.material.map.isCanvasTexture &&
                c.material.map.image && c.material.map.image.width === 1024 && c.material.map.image.height === 704) {
              hasCard = true;
            } else if (gt === "PlaneGeometry" && c.material && c.material.map && c.material.map.isCanvasTexture &&
                c.material.map.image && c.material.map.image.width === 512 && c.material.map.image.height === 512) {
              stainMesh = c;
            }
          }
          if (hasCard && stainMesh) {
            foundCardboard = o;
            foundStain = stainMesh;
          }
        });
        if (foundCardboard && foundStain) {
          upgradeUnderCarCoolantPuddle(THREE, targetScene, foundCardboard, foundStain, ownedGeometries, ownedMaterials, ownedTextures, ownedObjects);
          coolantPuddleUpgraded = true;
        }
      }
      // Ground front-left tire weight onto the cardboard (car_contact_shadow sits at y=0.003 below the y=0.0065 cardboard).
      if (!tireCardboardShadowAdded && THREE && typeof THREE.PlaneGeometry === "function" &&
          typeof THREE.Mesh === "function" && typeof THREE.DataTexture === "function") {
        const tireFl = typeof targetScene.getObjectByName === "function" ? targetScene.getObjectByName("car_tire_fl") : null;
        if (tireFl && typeof THREE.Box3 === "function") {
          const tb = new THREE.Box3().setFromObject(tireFl);
          if (!tb.isEmpty()) {
            const tc = tb.getCenter(new THREE.Vector3());
            const ts = tb.getSize(new THREE.Vector3());
            const N = 64;
            const px = new Uint8Array(N * N * 4);
            for (let yi = 0; yi < N; yi++) {
              for (let xi = 0; xi < N; xi++) {
                const u = (xi + 0.5) / N * 2 - 1;
                const v = (yi + 0.5) / N * 2 - 1;
                const r2 = u * u + v * v;
                const falloff = r2 >= 1 ? 0 : Math.pow(1 - r2, 1.45);
                px[(yi * N + xi) * 4 + 3] = Math.round(255 * falloff);
              }
            }
            const tTex = new THREE.DataTexture(px, N, N, THREE.RGBAFormat);
            tTex.magFilter = THREE.LinearFilter;
            tTex.minFilter = THREE.LinearFilter;
            tTex.needsUpdate = true;
            const tMat = new THREE.MeshBasicMaterial({
              name: "tire_fl_cardboard_contact_shadow",
              color: 0x000000,
              map: tTex,
              transparent: true,
              opacity: 0.86,
              depthWrite: false,
              polygonOffset: true,
              polygonOffsetFactor: -3,
              polygonOffsetUnits: -3,
              fog: false
            });
            const tGeo = new THREE.PlaneGeometry(ts.x * 1.48, ts.z * 0.72);
            tGeo.rotateX(-Math.PI / 2);
            const tMesh = new THREE.Mesh(tGeo, tMat);
            tMesh.name = "car_tire_fl_cardboard_shadow";
            tMesh.position.set(tc.x, 0.0082, tc.z);
            tMesh.renderOrder = 2;
            tMesh.castShadow = false;
            tMesh.receiveShadow = false;
            tMesh.userData.ptIgnore = true;
            targetScene.add(tMesh);
            ownedTextures.push(tTex);
            ownedMaterials.push(tMat);
            ownedGeometries.push(tGeo);
            ownedObjects.push(tMesh);
            tireCardboardShadowAdded = true;
          }
        }
      }
      // Ground packing-tape dispenser (excluded from static bench AO because it moves during ship-box sealing)
      // with a soft dual-contact ambient shadow under both its front roller/cheeks and rear grip heel foot.
      if (!tapeGunShadowAdded && THREE && typeof THREE.PlaneGeometry === "function" &&
          typeof THREE.Mesh === "function" && typeof THREE.DataTexture === "function") {
        const tg = typeof targetScene.getObjectByName === "function" ? targetScene.getObjectByName("tape_gun") : null;
        if (tg && typeof tg.add === "function") {
          const W = 64, H = 32;
          const px = new Uint8Array(W * H * 4);
          for (let yi = 0; yi < H; yi++) {
            const v = (yi + 0.5) / H * 2 - 1;
            for (let xi = 0; xi < W; xi++) {
              const u = (xi + 0.5) / W; // 0 = -0.040 m, 1 = +0.200 m (span 0.240 m)
              const x = -0.040 + u * 0.240;
              const z = v * 0.056;
              // Crisp contact lobe under front roller & side cheeks (x ~ -0.002, z in [-0.032, 0.032])
              const dFront = Math.pow((x + 0.002) / 0.030, 2) + Math.pow(z / 0.042, 2);
              const lFront = dFront >= 1 ? 0 : Math.pow(1 - dFront, 1.35) * 0.88;
              // Crisp contact lobe under rear pistol-grip rubber heel (x ~ +0.160, z in [-0.020, 0.020])
              const dRear = Math.pow((x - 0.160) / 0.030, 2) + Math.pow(z / 0.028, 2);
              const lRear = dRear >= 1 ? 0 : Math.pow(1 - dRear, 1.35) * 0.84;
              // Gentle soft ambient occlusion under the suspended yellow tape roll (x ~ 0.065)
              const dMid = Math.pow((x - 0.068) / 0.112, 2) + Math.pow(z / 0.048, 2);
              const lMid = dMid >= 1 ? 0 : Math.pow(1 - dMid, 1.8) * 0.36;
              const a = Math.min(0.92, Math.max(lFront, lRear, lMid));
              px[(yi * W + xi) * 4 + 3] = Math.round(255 * a);
            }
          }
          const tgTex = new THREE.DataTexture(px, W, H, THREE.RGBAFormat);
          tgTex.magFilter = THREE.LinearFilter;
          tgTex.minFilter = THREE.LinearFilter;
          tgTex.needsUpdate = true;
          const tgMat = new THREE.MeshBasicMaterial({
            name: "tape_gun_contact_shadow_mat",
            color: 0x000000,
            map: tgTex,
            transparent: true,
            opacity: 0.78,
            depthWrite: false,
            polygonOffset: true,
            polygonOffsetFactor: -2,
            polygonOffsetUnits: -2,
            fog: false
          });
          const tgGeo = new THREE.PlaneGeometry(0.240, 0.112);
          tgGeo.rotateX(-Math.PI / 2);
          const tgMesh = new THREE.Mesh(tgGeo, tgMat);
          tgMesh.name = "tape_gun_contact_shadow";
          tgMesh.position.set(0.080, 0.0007, 0.0);
          tgMesh.renderOrder = 2;
          tgMesh.castShadow = false;
          tgMesh.receiveShadow = false;
          tgMesh.userData.ptIgnore = true;
          tg.add(tgMesh);
          ownedTextures.push(tgTex);
          ownedMaterials.push(tgMat);
          ownedGeometries.push(tgGeo);
          ownedObjects.push(tgMesh);
          tapeGunNode = tg;
          tapeGunShadowMesh = tgMesh;
          tapeGunShadowAdded = true;
        }
      }
      // Relocate the sunken left-fender nut driver & floor-dropped ratchet cleanly up onto the left front fender
      // ledge once prop_car is present (act1_stage2's surfaceY raycast only hits garage.glb, dropping them to y=0
      // where the driver's black tip poked through the cardboard as a stray speck beside the front-left tire).
      if (!fenderToolsGrounded) {
        const fenderObj = typeof targetScene.getObjectByName === "function" ? targetScene.getObjectByName("car_fender_l") : null;
        if (fenderObj) {
          let driverGrp = null;
          let ratchetGrp = null;
          targetScene.traverse(function (o) {
            if (!o || !o.children || o.children.length !== 4 || !o.position) return;
            if (o.position.y > 0.08 || o.position.x < -2.85 || o.position.x > -2.20 || o.position.z < -1.80 || o.position.z > -1.00) return;
            let cyls = 0, boxes = 0;
            for (let i = 0; i < o.children.length; i++) {
              const c = o.children[i];
              if (!c || !c.isMesh || !c.geometry) continue;
              if (c.geometry.type === "CylinderGeometry") cyls++;
              else if (c.geometry.type === "BoxGeometry") boxes++;
            }
            if (!driverGrp && cyls === 4 && boxes === 0) driverGrp = o;
            else if (!ratchetGrp && cyls === 2 && boxes === 2) ratchetGrp = o;
          });
          if (driverGrp || ratchetGrp) {
            let yFront = 0.855, yBack = 0.875;
            const fx = -2.40;
            if (THREE && typeof THREE.Raycaster === "function" && typeof THREE.Vector3 === "function") {
              const rc = new THREE.Raycaster();
              rc.set(new THREE.Vector3(fx, 1.4, -1.38), new THREE.Vector3(0, -1, 0));
              const hF = rc.intersectObject(fenderObj, true);
              if (hF && hF.length) yFront = hF[0].point.y;
              rc.set(new THREE.Vector3(fx, 1.4, -1.14), new THREE.Vector3(0, -1, 0));
              const hB = rc.intersectObject(fenderObj, true);
              if (hB && hB.length) yBack = hB[0].point.y;
            }
            const slopePitch = Math.atan2(yBack - yFront, 0.24);
            if (driverGrp) {
              // Nut driver extends along local +z (0..0.22): align neatly along the flat fender crown, pitched to match fender slope!
              driverGrp.position.set(fx, yFront + 0.009, -1.38);
              if (driverGrp.rotation) driverGrp.rotation.set(-slopePitch, 0.05, 0);
              driverGrp.userData.liftedToFender = true;
            }
            if (ratchetGrp) {
              ratchetGrp.position.set(fx - 0.03, yBack + 0.008, -1.16);
              if (ratchetGrp.rotation) ratchetGrp.rotation.set(0, -1.45, slopePitch * 0.5);
              ratchetGrp.userData.liftedToFender = true;
            }
            fenderToolsGrounded = true;
          }
        }
      }
      // Add crusty pale green-white dried ethylene-glycol weep residue around the working discovery thermostat
      // valve housing neck & hose clamp collars so engine-bay closeups show an authentic coolant leak trail.
      if (!valveWeepCrustAdded && THREE && typeof THREE.IcosahedronGeometry === "function" &&
          typeof THREE.Mesh === "function" && typeof THREE.MeshStandardMaterial === "function") {
        let workingValve = null;
        targetScene.traverse(function (o) {
          if (workingValve || !o || !o.children || o.children.length < 10 || !o.position) return;
          if (o.position.x < -2.35 || o.position.x > -1.80 || o.position.y < 0.62 || o.position.y > 0.85 ||
              o.position.z < -1.85 || o.position.z > -1.35) return;
          let hasSph = false, cyls = 0;
          for (let i = 0; i < o.children.length; i++) {
            const c = o.children[i];
            if (!c || !c.isMesh || !c.geometry) continue;
            if (c.geometry.type === "SphereGeometry") hasSph = true;
            else if (c.geometry.type === "CylinderGeometry") cyls++;
          }
          if (hasSph && cyls >= 6) workingValve = o;
        });
        if (workingValve) {
          addWorkingValveCoolantWeepCrust(THREE, workingValve, ownedGeometries, ownedMaterials, ownedObjects);
          valveWeepCrustAdded = true;
        }
      }
    }

    function syncBenchLampVisuals() {
      if (lights.bench_lamp) {
        const stateOn = FIXTURES[lastMorning ? "dawn" : "night"].some(function (f) { return f.id === "bench_lamp"; });
        lights.bench_lamp.visible = benchLampOn && stateOn;
      }
      if (!benchLampBulbMat && scene && typeof scene.traverse === "function") {
        const propLamp = typeof scene.getObjectByName === "function" ? scene.getObjectByName("prop_lamp") : null;
        const searchRoot = propLamp || scene;
        searchRoot.traverse(function (o) {
          if (benchLampBulbMat || !o.isMesh || !o.material) return;
          const mats = Array.isArray(o.material) ? o.material : [o.material];
          mats.forEach(function (m) {
            if (benchLampBulbMat || !m) return;
            const mn = m.name || "";
            const isLampBulb = mn === "Mat_PH_desk_lamp_arm_01_light" || (propLamp && m.emissive && m.emissiveIntensity > 0.5);
            if (isLampBulb) {
              benchLampBulbMat = m;
              if (typeof m.emissiveIntensity === "number" && m.emissiveIntensity > 0) {
                benchLampBulbBaseEmissive = m.emissiveIntensity;
              }
            }
          });
        });
      }
      if (benchLampBulbMat) {
        benchLampBulbMat.emissiveIntensity = benchLampOn ? benchLampBulbBaseEmissive : 0;
      }
      if (shopDustMotes) {
        shopDustMotes.setLampOn(benchLampOn);
      }
    }

    function setBenchLamp(on) {
      benchLampOn = !!on;
      syncBenchLampVisuals();
      return benchLampOn;
    }

    function isBenchLampOn() {
      return benchLampOn;
    }

    function syncRadioDialGlow() {
      const breath = 0.065 * Math.sin(animElapsed * 0.85) + 0.025 * Math.sin(animElapsed * 2.15 + 0.7);
      if (radioDialMat) {
        if (radioDialMat.emissive && typeof radioDialMat.emissive.setRGB === "function") {
          radioDialMat.emissive.setRGB(1.0, 0.56, 0.11);
        }
        radioDialMat.emissiveIntensity = lastMorning ? (0.68 + breath * 0.55) : (2.25 + breath * 2.2);
      }
      if (radioLedMat) {
        radioLedMat.emissiveIntensity = lastMorning ? 1.25 : (2.45 + breath * 1.4);
      }
      if (radioDialGlow) {
        radioDialGlow.intensity = lastMorning ? (0.03 + breath * 0.02) : (0.16 + breath * 0.08);
      }
    }

    function updateGarageLife(step) {
      if (!scene || typeof scene.getObjectByName !== "function") return;
      if (!fanHeadNode) {
        const fh = scene.getObjectByName("prop_fan_head");
        if (fh) {
          fanHeadNode = fh;
          fanHeadBaseYaw = (fh.userData && typeof fh.userData.baseYawRad === "number")
            ? fh.userData.baseYawRad
            : (fh.rotation ? fh.rotation.y : 0);
        }
      }
      if (!fanBladesNode) {
        const fb = scene.getObjectByName("prop_fan_blades");
        if (fb) fanBladesNode = fb;
      }
      if (fanBladesNode && fanBladesNode.rotation && step > 0) {
        fanBladesNode.rotation.x = (fanBladesNode.rotation.x + step * 14.5) % (Math.PI * 2);
      }
      if (fanHeadNode && fanHeadNode.rotation) {
        fanHeadNode.rotation.y = fanHeadBaseYaw + Math.sin(animElapsed * 0.24) * 0.30;
      }

      if (!radioNode) {
        const rn = scene.getObjectByName("prop_shop_radio");
        if (rn) {
          radioNode = rn;
          if (typeof rn.traverse === "function") {
            rn.traverse(function (o) {
              if (!o.isMesh || !o.material) return;
              const ms = Array.isArray(o.material) ? o.material : [o.material];
              for (let i = 0; i < ms.length; i++) {
                const m = ms[i];
                if (!m || !m.name) continue;
                if (m.name === "Mat_Radio_Dial") radioDialMat = m;
                else if (m.name === "Mat_Radio_Power_LED") radioLedMat = m;
              }
            });
          }
          if (!radioDialGlow && THREE && typeof THREE.PointLight === "function" && typeof rn.add === "function") {
            radioDialGlow = new THREE.PointLight(0xff9426, 0.16, 0.48, 2.0);
            radioDialGlow.name = "radio_dial_glow";
            radioDialGlow.position.set(0.02, 0.125, 0.105);
            radioDialGlow.castShadow = false;
            radioDialGlow.userData = { ptIgnore: true };
            rn.add(radioDialGlow);
            ownedObjects.push(radioDialGlow);
          }
        }
      }
      if (radioDialMat || radioLedMat || radioDialGlow) {
        syncRadioDialGlow();
      }

      if (!phoneHandsetNode) {
        const hs = scene.getObjectByName("prop_phone_handset");
        if (hs && hs.position) {
          phoneHandsetNode = hs;
          phoneHandsetRestPos = { x: hs.position.x, y: hs.position.y, z: hs.position.z };
        }
      }
      if (phoneHandsetNode && phoneHandsetRestPos && phoneHandsetNode.position && phoneHandsetNode.rotation) {
        const dx = phoneHandsetNode.position.x - phoneHandsetRestPos.x;
        const dy = phoneHandsetNode.position.y - phoneHandsetRestPos.y;
        const dz = phoneHandsetNode.position.z - phoneHandsetRestPos.z;
        const liftDist = Math.sqrt(dx * dx + dy * dy + dz * dz);
        if (liftDist > 0.04) {
          // Turn the lifted handset once per frame (idempotent across depth pre-pass and color pass) around its
          // grip handle axis so its recessed concentric acoustic perforation grids face the caller/camera cleanly.
          if (phoneHandsetNode.rotation.y < 1.0) {
            if (phonePivotOffset && typeof phoneHandsetNode.quaternion === "object" && typeof phonePivotOffset.applyQuaternion === "function") {
              phoneHandsetNode.updateMatrix();
              phonePivotOffset.set(0, 0, 0.020).applyQuaternion(phoneHandsetNode.quaternion);
              phoneHandsetNode.position.add(phonePivotOffset);
            }
            phoneHandsetNode.rotation.y += Math.PI;
            phoneHandsetNode.rotation.z = -phoneHandsetNode.rotation.z;
            if (typeof phoneHandsetNode.updateMatrixWorld === "function") {
              phoneHandsetNode.updateMatrixWorld(true);
            }
          }
          phoneHandsetNode.userData.acousticFacingCaller = true;
        } else if (phoneHandsetNode.userData) {
          phoneHandsetNode.userData.acousticFacingCaller = false;
        }
      }
    }

    function update(dt) {
      const step = typeof dt === "number" && isFinite(dt) && dt >= 0 ? Math.min(dt, 0.25) : 0;
      animElapsed += step;
      if (!lockerBoxRestenciled || !assemblyVisePolished || !redundantTowelCleared || !coolantPuddleUpgraded || !tapeGunShadowAdded) polishGarageProps(scene);
      if (tapeGunShadowMesh && tapeGunNode) {
        tapeGunShadowMesh.visible = !!(tapeGunNode.visible && tapeGunNode.position && Math.abs(tapeGunNode.position.y - 0.90) < 0.012);
      }
      updateGarageLife(step);
      updateDynoCondensation(THREE, scene, animElapsed, dynoCondDummy);
      if (dustMotes) dustMotes.update(animElapsed, lastMorning);
      if (shopDustMotes) shopDustMotes.update(animElapsed, lastMorning, benchLampOn);
      if (sunDapple) sunDapple.update(animElapsed, lastMorning);
      if (exterior && typeof exterior.update === "function") exterior.update(animElapsed, lastMorning);
      const rb = lights.shop_right_bay;
      if (rb && rb.visible && rightBayNominal > 0) {
        // Respect external dimming (such as UV inspection mode) instead of fighting it.
        const externallyDimmed = rb.intensity < rightBayNominal * 0.5;
        if (!externallyDimmed) {
          const factor = ballastModulation(animElapsed);
          const warmth = ballastWarmth(animElapsed, factor);
          const nextIntensity = rightBayNominal * factor;
          rb.intensity = nextIntensity;
          if (rb.color && typeof rb.color.setRGB === "function") {
            rb.color.setRGB(
              Math.min(1.0, rightBayBaseRgb[0] * (1.0 + 0.012 * warmth)),
              rightBayBaseRgb[1] * (1.0 - 0.010 * warmth),
              rightBayBaseRgb[2] * (1.0 - 0.026 * warmth)
            );
          }
          lastRightBayWritten = nextIntensity;
          if (rightBayTubeMat && rightBayTubeMat.emissiveIntensity >= rightBayTubeBaseEmissive * 0.5) {
            rightBayTubeMat.emissiveIntensity = rightBayTubeBaseEmissive * factor;
            if (rightBayTubeMat.emissive && typeof rightBayTubeMat.emissive.setRGB === "function") {
              rightBayTubeMat.emissive.setRGB(1.0, 0.945 - 0.012 * warmth, 0.862 - 0.028 * warmth);
            }
          }
        }
      }
    }

    let rigDisposed = false;
    let outdoorMirrorBg = null;
    let outdoorMirrorRT = null;
    let outdoorMirrorPending = false;
    let outdoorMirrorScanAt = -1;
    const outdoorMirrorSwaps = new Map();

    function isNodeEffectivelyVisible(node) {
      let cur = node;
      while (cur) {
        if (cur.visible === false) return false;
        cur = cur.parent;
      }
      return true;
    }

    function applyOutdoorMirrorEnv(targetScene, envTex) {
      if (!targetScene || typeof targetScene.traverse !== "function" || !envTex || !THREE) return;
      const canConstruct = typeof THREE.MeshStandardMaterial === "function";
      targetScene.traverse(function (o) {
        if (!o || !o.isMesh || !o.material || !isNodeEffectivelyVisible(o)) return;
        const applyOne = function (m) {
          if (!m || !/^gw_(car_mirror_glass|int_mirror)$/i.test(m.name || "")) return m;
          if (m.userData && m.userData.garageCarProbeOwned) return m;
          const prevSwap = outdoorMirrorSwaps.get(o);
          if (prevSwap && prevSwap.swapMat === m) {
            if (m.envMap !== envTex) {
              m.envMap = envTex;
              m.needsUpdate = true;
            }
            return m;
          }
          if (canConstruct && !Array.isArray(o.material)) {
            const swap = new THREE.MeshStandardMaterial({
              name: m.name,
              color: 0xe6eff7,
              metalness: 0.98,
              roughness: 0.025,
              envMap: envTex,
              envMapIntensity: 1.32,
              side: m.side !== undefined ? m.side : THREE.FrontSide
            });
            swap.userData = { outdoorMirrorOwned: true };
            outdoorMirrorSwaps.set(o, { mesh: o, origMat: m, swapMat: swap });
            return swap;
          }
          if (m.envMap !== envTex) {
            m.envMap = envTex;
            m.needsUpdate = true;
          }
          m.metalness = 0.98;
          m.roughness = 0.025;
          m.envMapIntensity = 1.32;
          if (m.color && typeof m.color.setRGB === "function") {
            m.color.setRGB(0.88, 0.92, 0.96);
          }
          outdoorMirrorSwaps.set(o, { mesh: o, origMat: m, swapMat: null });
          return m;
        };
        if (Array.isArray(o.material)) {
          o.material = o.material.map(applyOne);
        } else {
          o.material = applyOne(o.material);
        }
      });
    }

    function clearOutdoorMirrorEnv() {
      outdoorMirrorSwaps.forEach(function (rec) {
        if (!rec) return;
        if (rec.swapMat) {
          if (rec.mesh && rec.mesh.material === rec.swapMat) {
            rec.mesh.material = rec.origMat;
          }
          if (typeof rec.swapMat.dispose === "function") rec.swapMat.dispose();
        } else if (rec.origMat && rec.origMat.envMap === (outdoorMirrorRT && outdoorMirrorRT.texture)) {
          rec.origMat.envMap = null;
          rec.origMat.needsUpdate = true;
        }
      });
      outdoorMirrorSwaps.clear();
      if (outdoorMirrorRT && typeof outdoorMirrorRT.dispose === "function") {
        outdoorMirrorRT.dispose();
      }
      outdoorMirrorRT = null;
      outdoorMirrorBg = null;
      outdoorMirrorPending = false;
      outdoorMirrorScanAt = -1;
    }

    // Preserve outdoor overcast sky reflections on the prologue sedan's wing and rearview mirrors even when
    // lookdev's indoor garage IBL reasserts scene.environment during Drive Home or Walkout.
    function syncOutdoorCarMirrors(renderer, targetScene) {
      if (rigDisposed || !targetScene || !THREE) return;
      // Ignore depth/override pre-passes where lookdev temporarily clears scene.background while overrideMaterial is active.
      if (targetScene.overrideMaterial) return;
      const bg = targetScene.background;
      const isOutdoorSky = !!(bg && bg.isTexture && bg.mapping === THREE.EquirectangularReflectionMapping);
      if (!isOutdoorSky) {
        if (outdoorMirrorRT || outdoorMirrorSwaps.size > 0) clearOutdoorMirrorEnv();
        return;
      }
      if (bg === outdoorMirrorBg && outdoorMirrorRT) {
        if (outdoorMirrorSwaps.size === 0 || (animElapsed - outdoorMirrorScanAt) >= 0.35) {
          outdoorMirrorScanAt = animElapsed;
          applyOutdoorMirrorEnv(targetScene, outdoorMirrorRT.texture);
        }
        return;
      }
      if (outdoorMirrorPending || !renderer || typeof THREE.PMREMGenerator !== "function") return;
      outdoorMirrorPending = true;
      const buildEnv = function () {
        outdoorMirrorPending = false;
        if (rigDisposed || targetScene.background !== bg) return;
        const prevTarget = typeof renderer.getRenderTarget === "function" ? renderer.getRenderTarget() : null;
        const prevToneMapping = renderer.toneMapping;
        const prevColorSpace = renderer.outputColorSpace;
        const prevAutoClear = renderer.autoClear;
        let pm = null;
        let u8Tex = null;
        try {
          pm = new THREE.PMREMGenerator(renderer);
          let rt = null;
          // Convert FloatType equirectangular HDR sky data into an 8-bit sRGB DataTexture so PMREMGenerator
          // produces crisp hardware-universal cubemap reflections on Vulkan/ANGLE drivers.
          const img = bg.image;
          if (img && img.data && img.width > 0 && img.height > 0 &&
              typeof THREE.DataTexture === "function" && typeof pm.fromEquirectangular === "function") {
            const src = img.data;
            const sw = img.width;
            const sh = img.height;
            const cw = Math.min(256, sw);
            const ch = Math.min(128, sh);
            const u8 = new Uint8Array(cw * ch * 4);
            const scale = typeof targetScene.backgroundIntensity === "number" ? targetScene.backgroundIntensity * 0.85 : 0.85;
            for (let y = 0; y < ch; y++) {
              const sy = Math.min(sh - 1, Math.floor(((y + 0.5) / ch) * sh));
              for (let x = 0; x < cw; x++) {
                const sx = Math.min(sw - 1, Math.floor(((x + 0.5) / cw) * sw));
                const si = (sy * sw + sx) * 4;
                const di = (y * cw + x) * 4;
                for (let c = 0; c < 3; c++) {
                  const lin = Math.max(0, Math.min(1, (src[si + c] || 0) * scale));
                  const srgb = lin <= 0.0031308 ? lin * 12.92 : 1.055 * Math.pow(lin, 1 / 2.4) - 0.055;
                  u8[di + c] = Math.round(Math.max(0, Math.min(255, srgb * 255)));
                }
                u8[di + 3] = 255;
              }
            }
            u8Tex = new THREE.DataTexture(u8, cw, ch, THREE.RGBAFormat, THREE.UnsignedByteType);
            u8Tex.mapping = THREE.EquirectangularReflectionMapping;
            if (THREE.SRGBColorSpace !== undefined) u8Tex.colorSpace = THREE.SRGBColorSpace;
            u8Tex.minFilter = THREE.LinearFilter;
            u8Tex.magFilter = THREE.LinearFilter;
            u8Tex.flipY = !!bg.flipY;
            u8Tex.needsUpdate = true;
            rt = pm.fromEquirectangular(u8Tex);
            u8Tex.dispose();
            u8Tex = null;
          } else if (typeof pm.fromEquirectangular === "function") {
            rt = pm.fromEquirectangular(bg);
          }
          pm.dispose();
          pm = null;
          if (typeof renderer.setRenderTarget === "function") renderer.setRenderTarget(prevTarget);
          renderer.toneMapping = prevToneMapping;
          if (prevColorSpace !== undefined) renderer.outputColorSpace = prevColorSpace;
          renderer.autoClear = prevAutoClear;
          if (!rt) return;
          if (rigDisposed || targetScene.background !== bg) {
            if (typeof rt.dispose === "function") rt.dispose();
            return;
          }
          if (outdoorMirrorRT && typeof outdoorMirrorRT.dispose === "function") outdoorMirrorRT.dispose();
          outdoorMirrorRT = rt;
          outdoorMirrorBg = bg;
          outdoorMirrorScanAt = animElapsed;
          applyOutdoorMirrorEnv(targetScene, rt.texture);
        } catch (_) {
          if (u8Tex && typeof u8Tex.dispose === "function") u8Tex.dispose();
          if (pm && typeof pm.dispose === "function") pm.dispose();
          if (typeof renderer.setRenderTarget === "function") renderer.setRenderTarget(prevTarget);
          renderer.toneMapping = prevToneMapping;
          if (prevColorSpace !== undefined) renderer.outputColorSpace = prevColorSpace;
          renderer.autoClear = prevAutoClear;
        }
      };
      if (typeof setTimeout === "function") setTimeout(buildEnv, 0);
      else buildEnv();
    }

    let prevSceneBeforeRender = null;
    let sceneHookInstalled = false;
    if (scene && typeof scene === "object") {
      prevSceneBeforeRender = typeof scene.onBeforeRender === "function" ? scene.onBeforeRender : null;
      sceneHookInstalled = true;
      scene.onBeforeRender = function (renderer, sc, camera, renderTarget) {
        if (prevSceneBeforeRender) prevSceneBeforeRender.call(this, renderer, sc, camera, renderTarget);
        const now = typeof performance !== "undefined" && typeof performance.now === "function" ? performance.now() : Date.now();
        const dt = lastRenderMs > 0 ? Math.min(0.1, Math.max(0, (now - lastRenderMs) * 0.001)) : 0;
        lastRenderMs = now;
        update(dt);
        syncOutdoorCarMirrors(renderer, sc || scene);
      };
    }

    function apply(isMorning) {
      lastMorning = !!isMorning;
      const on = FIXTURES[lastMorning ? "dawn" : "night"].map(function (f) { return f.id; });
      Object.keys(lights).forEach(function (id) { lights[id].visible = on.indexOf(id) !== -1; });
      syncBenchLampVisuals();
      if (underHoodBounce) underHoodBounce.intensity = lastMorning ? 0.62 : 0.52;
      if (dawnFloorBounce) {
        dawnFloorBounce.visible = lastMorning;
        dawnFloorBounce.intensity = lastMorning ? 3.4 : 0.0;
      }
      if (ceilingBounceCar) ceilingBounceCar.intensity = lastMorning ? 0.64 : 0.44;
      if (upperWallBounceBench) upperWallBounceBench.intensity = lastMorning ? 0.68 : 0.46;
      if (shelfCornerBounce) shelfCornerBounce.intensity = lastMorning ? 0.78 : 0.56;
      if (shelfBayBounce) shelfBayBounce.intensity = lastMorning ? 0.66 : 0.48;
      if (underCarFloorBounce) underCarFloorBounce.intensity = lastMorning ? 0.68 : 0.50;
      if (rearLeftCornerBounce) rearLeftCornerBounce.intensity = lastMorning ? 2.1 : 1.65;
      if (scene) scene.environmentIntensity = ENVIRONMENT[lastMorning ? "dawn" : "night"];
      doorPanelMats.forEach(function (m) {
        if (scene && scene.environment) m.envMap = scene.environment;
        m.envMapIntensity = lastMorning ? 0.34 : 0.24;
        m.needsUpdate = true;
      });
      windowTrimMats.forEach(function (m) {
        if (scene && scene.environment) m.envMap = scene.environment;
        const isCasing = !!(m.userData && m.userData.isWindowCasing);
        m.envMapIntensity = isCasing ? (lastMorning ? 0.14 : 0.10) : (lastMorning ? 0.18 : 0.12);
        m.needsUpdate = true;
      });
      polishDynoScene(scene);
      polishGarageProps(scene);
      syncRadioDialGlow();
      aimBeam(lastMorning);
      if (dustMotes) dustMotes.setTime(lastMorning);
      if (shopDustMotes) shopDustMotes.setTime(lastMorning, benchLampOn);
      if (sunDapple) sunDapple.setTime(lastMorning);
      if (exterior) exterior.setTime(lastMorning);
      const state = lastMorning ? "dawn" : "night";
      shellBake.apply(state);
      propsBake.apply(state);
    }

    // epi-clarity's room-bounce bakes, one for the shell and one for the props in garage.glb: per state, a lightmap
    // on uv channel 1 holding all indirect light (bounce from the tubes, the tubes' upward share, the environment
    // through the openings). The tubes' downward direct light, the sun's direct light and the desk lamp stay live.
    // The map holds the environment's diffuse light, so the environment's own diffuse term is removed. The shell
    // drops the environment entirely; the props keep its reflections (keepSpecular), which the metals need.
    function createBakedSet(manifestUrl, keepSpecular, excludeNames) {
      let materials = null;      // once the meshes and the manifest are in
      let manifest = null;
      const textures = {};
      const excluded = new Set(excludeNames || []);
      function texture(state) {
        if (!textures[state]) {
          textures[state] = new Promise(function (resolve, reject) {
            new THREE.TextureLoader().load(manifest.states[state].file, function (t) {
              t.colorSpace = THREE.SRGBColorSpace;
              t.channel = manifest.uvSet;
              // glTF UVs have their origin at the top left, like every texture GLTFLoader loads; the default flip
              // put each texel on the wrong surface.
              t.flipY = false;
              resolve(t);
            }, undefined, reject);
          });
        }
        return textures[state];
      }
      function apply(state) {
        if (!materials || !manifest.states[state]) return Promise.resolve(false);
        return texture(state).then(function (tex) {
          if ((lastMorning ? "dawn" : "night") !== state) return false;
          materials.forEach(function (m) {
            m.lightMap = tex;
            m.lightMapIntensity = manifest.states[state].intensity;
            if (!keepSpecular) {
              // An explicit envMap at intensity 0: with no envMap of its own a material takes scene.environment at
              // the scene's environmentIntensity, whatever its envMapIntensity says.
              m.envMap = scene.environment;
              m.envMapIntensity = 0;
            }
            m.needsUpdate = true;
          });
          // Load the other state in the background so a time-of-day change swaps without a wait.
          texture(state === "dawn" ? "night" : "dawn");
          return true;
        });
      }
      // Keeps the environment's reflections but drops its diffuse light, which the lightmap already holds.
      function dropEnvironmentDiffuse(m) {
        const prev = typeof m.onBeforeCompile === "function" ? m.onBeforeCompile : null;
        const prevKey = typeof m.customProgramCacheKey === "function" ? m.customProgramCacheKey : null;
        m.onBeforeCompile = function (sh, r) {
          if (prev) prev.call(this, sh, r);
          sh.fragmentShader = sh.fragmentShader.replace("#include <lights_fragment_maps>",
            "#include <lights_fragment_maps>\n#ifdef USE_LIGHTMAP\niblIrradiance = vec3( 0.0 );\n#endif");
        };
        m.customProgramCacheKey = function () { return (prevKey ? prevKey.call(this) : "") + "|baked_no_env_diffuse"; };
      }
      function prepare(root) {
        if (typeof fetch !== "function") return Promise.resolve(false);
        return fetch(manifestUrl).then(function (r) { return r.ok ? r.json() : null; }).then(function (data) {
          if (!data) return false;
          manifest = data;
          const listed = new Set();
          manifest.meshes.forEach(function (name) {
            if (excluded.has(name)) return;
            const node = root.getObjectByName(name);
            if (!node) return;
            node.traverse(function (o) {
              if (!o.isMesh) return;
              if (excluded.has(o.name) || (o.userData && o.userData.skipLightmap)) return;
              if (manifest.uvSet === 1 && !(o.geometry && o.geometry.attributes && (o.geometry.attributes.uv1 || o.geometry.attributes.uv2))) return;
              const m = o.material;
              if (!m || Array.isArray(m) || m.isMeshBasicMaterial || m.transparent || m.transmission > 0) return;
              listed.add(o);
            });
          });
          // A material also used by a mesh outside the bake gets its own copy for the baked meshes.
          const shared = new Set();
          root.traverse(function (o) { if (o.isMesh && !listed.has(o) && o.material && !Array.isArray(o.material)) shared.add(o.material); });
          const copies = new Map();
          const mats = new Set();
          listed.forEach(function (o) {
            let m = o.material;
            if (!m || Array.isArray(m)) return;
            if (shared.has(m)) {
              if (!copies.has(m)) {
                const c = m.clone();
                c.onBeforeCompile = m.onBeforeCompile;
                c.customProgramCacheKey = m.customProgramCacheKey;
                // clone() copies userData through JSON, which would flatten the path tracer's stand-in material.
                c.userData.pathTracerMaterial = m.userData.pathTracerMaterial;
                copies.set(m, c);
              }
              m = o.material = copies.get(m);
            }
            mats.add(m);
          });
          if (keepSpecular) mats.forEach(dropEnvironmentDiffuse);
          materials = Array.from(mats);
          return apply(lastMorning ? "dawn" : "night");
        }).catch(function () { return false; });
      }
      function dispose() {
        Object.keys(textures).forEach(function (k) {
          textures[k].then(function (t) { if (t && typeof t.dispose === "function") t.dispose(); }).catch(function () {});
        });
      }
      return { prepare: prepare, apply: apply, dispose: dispose, isActive: function () { return !!materials; } };
    }
    // Dynamic garage door panels move on their tracks and have uneven static bake seams on panels 0-1, so they use
    // clean live lighting and environment bounce instead of the static shell lightmap. The west window frame, glass
    // and unlit exterior backplate are also excluded so exterior jambs never sample noisy lightmap fireflies.
    const SHELL_BAKE_EXCLUDES = [
      "garage_door_panel_0", "garage_door_panel_1", "garage_door_panel_2", "garage_door_panel_3",
      "garage_door_tracks",
      "garage_window", "garage_window_casing", "window_glass", "window_backdrop", "garage_window_exterior",
      "garage_north_header_beam", "garage_north_eave_baffle"
    ];
    const shellBake = createBakedSet("assets/garage_shell_lightmap.json", false, SHELL_BAKE_EXCLUDES);
    const propsBake = createBakedSet("assets/garage_props_lightmap.json", true);
    function applyShellLightmap(state) { return shellBake.apply(state); }
    function prepareShellLightmap(shellRoot) { return shellBake.prepare(shellRoot); }

    // Clones shared materials on the 4 moving overhead garage door panels so they shade uniformly without the
    // baked lightmap discontinuity on the bottom two panels, and isolates shop_right_bay's emissive tube material.
    function prepareShellDynamicMaterials(shellRoot) {
      if (!shellRoot || typeof shellRoot.getObjectByName !== "function") return;
      const doorClones = new Map();
      ["garage_door_panel_0", "garage_door_panel_1", "garage_door_panel_2", "garage_door_panel_3"].forEach(function (pName) {
        const panel = shellRoot.getObjectByName(pName);
        if (!panel) return;
        panel.traverse(function (o) {
          if (!o.isMesh || !o.material || Array.isArray(o.material)) return;
          o.userData.skipLightmap = true;
          const orig = o.material;
          if (!doorClones.has(orig)) {
            const c = orig.clone();
            c.lightMap = null;
            if (scene && scene.environment) c.envMap = scene.environment;
            c.envMapIntensity = lastMorning ? 0.34 : 0.24;
            c.needsUpdate = true;
            doorClones.set(orig, c);
            doorPanelMats.push(c);
            ownedMaterials.push(c);
          }
          o.material = doorClones.get(orig);
        });
      });
      const winNode = shellRoot.getObjectByName("garage_window");
      if (winNode) {
        const winClones = new Map();
        winNode.traverse(function (o) {
          if (!o.isMesh || !o.material || o.name === "window_glass" || o.name === "window_backdrop" || o.name === "garage_window_exterior") return;
          const isCasing = o.name === "garage_window_casing";
          o.userData.skipLightmap = true;
          // Interior casing trim receives shadows from the brick wall so exterior dawn sun cannot bleed through
          // the wall onto top/side trim bevels; thin sashes/mullions skip self-shadow receiving to prevent acne.
          if (isCasing) {
            o.receiveShadow = true;
            o.castShadow = true;
          } else {
            o.userData.keepFrontShadowSide = true;
            o.receiveShadow = false;
          }
          const applyWinMat = function (orig) {
            if (!orig) return orig;
            const mn = (orig.name || "").toLowerCase();
            if (mn.indexOf("brass") !== -1 || mn.indexOf("backing") !== -1) return orig;
            const cloneKey = isCasing ? "casing:" + (orig.uuid || mn) : "sash:" + (orig.uuid || mn);
            if (!winClones.has(cloneKey)) {
              const c = orig.clone();
              c.lightMap = null;
              c.roughness = Math.max(typeof c.roughness === "number" ? c.roughness : 0.86, isCasing ? 0.90 : 0.86);
              if (c.roughnessMap) c.roughnessMap = null;
              if (c.normalScale && typeof c.normalScale.set === "function") {
                const ns = isCasing ? 0.16 : 0.24;
                c.normalScale.set(ns, ns);
              }
              c.shadowSide = isCasing ? THREE.DoubleSide : THREE.FrontSide;
              if (scene && scene.environment) c.envMap = scene.environment;
              c.envMapIntensity = isCasing ? (lastMorning ? 0.14 : 0.10) : (lastMorning ? 0.18 : 0.12);
              c.userData = Object.assign({}, c.userData || {}, { isWindowCasing: isCasing });
              c.needsUpdate = true;
              winClones.set(cloneKey, c);
              windowTrimMats.push(c);
              ownedMaterials.push(c);
            }
            return winClones.get(cloneKey);
          };
          if (Array.isArray(o.material)) o.material = o.material.map(applyWinMat);
          else o.material = applyWinMat(o.material);
        });
      }
      const headerBeamNode = shellRoot.getObjectByName("garage_north_header_beam");
      if (headerBeamNode) {
        headerBeamNode.traverse(function (o) {
          if (!o.isMesh || !o.material) return;
          o.userData.skipLightmap = true;
          o.receiveShadow = true;
          o.castShadow = true;
          const applyHeaderMat = function (orig) {
            if (!orig) return orig;
            const c = orig.clone();
            c.lightMap = null;
            c.roughness = Math.max(typeof c.roughness === "number" ? c.roughness : 0.94, 0.92);
            c.metalness = 0.0;
            if (c.roughnessMap) c.roughnessMap = null;
            c.shadowSide = THREE.DoubleSide;
            if (scene && scene.environment) c.envMap = scene.environment;
            c.envMapIntensity = 0.08;
            c.needsUpdate = true;
            ownedMaterials.push(c);
            return c;
          };
          if (Array.isArray(o.material)) o.material = o.material.map(applyHeaderMat);
          else o.material = applyHeaderMat(o.material);
        });
      }
      const rbNode = shellRoot.getObjectByName("garage_shop_light_right_bay");
      if (rbNode && !rightBayTubeMat) {
        rbNode.traverse(function (o) {
          if (rightBayTubeMat || !o.isMesh || !o.material || Array.isArray(o.material)) return;
          const m = o.material;
          if ((m.name || "").indexOf("tube_emissive") !== -1 || (m.emissive && m.emissiveIntensity > 1.0)) {
            const c = m.clone();
            c.needsUpdate = true;
            o.material = c;
            rightBayTubeMat = c;
            rightBayTubeBaseEmissive = typeof c.emissiveIntensity === "number" ? c.emissiveIntensity : 3.0;
            ownedMaterials.push(c);
          }
        });
      }
    }

    // Called once the shell GLB is in the scene: puts the outdoors behind its window glass and weathers the brick.
    function attachShell(shellRoot) {
      if (exterior || !THREE) return;
      exterior = createWindowExterior(THREE, shellRoot);
      if (exterior) exterior.setTime(lastMorning);
      prepareShellDynamicMaterials(shellRoot);
      weatherBrick(shellRoot);
      sealShellShadowMaps(THREE, shellRoot);
      sealShellForPathTracer(shellRoot);
      prepareShellLightmap(shellRoot);
    }

    // Seals the garage shell against directional sun leaks in raster shadow maps: forces double-sided shadow casting
    // on opaque shell meshes and adds a solid exterior roof/eave cap above the single-sided ceiling sheathing so
    // flush joist tops and thin upper wall seams cannot peter-pan into sunlight.
    function sealShellShadowMaps(T, shellRoot) {
      shellRoot.traverse(function (o) {
        if (!o.isMesh || !o.castShadow || !o.material || (o.userData && o.userData.keepFrontShadowSide)) return;
        (Array.isArray(o.material) ? o.material : [o.material]).forEach(function (m) {
          if (!m || m.transparent || m.transmission > 0) return;
          m.shadowSide = T.DoubleSide;
          m.needsUpdate = true;
        });
      });
      if (!T.BoxGeometry || !T.MeshStandardMaterial || !T.Group) return;
      if (shellRoot.getObjectByName("garage_sun_shadow_cap")) return;
      const capGroup = new T.Group();
      capGroup.name = "garage_sun_shadow_cap";
      capGroup.userData.ptIgnore = true;
      const capMat = new T.MeshStandardMaterial({ color: 0x101010, roughness: 1.0, metalness: 0.0, side: T.DoubleSide });
      capMat.shadowSide = T.DoubleSide;
      const slabs = [
        // Thick roof cap sitting 5 mm above the opaque ceiling sheathing (y = 3.000), covering all joists and eaves.
        { name: "garage_roof_shadow_slab", size: [7.8, 0.45, 7.2], pos: [0.0, 3.23, 0.0] },
        // West wall upper eave overlap above the window (y = 2.75..3.40), sealing the west wall-to-ceiling seam.
        { name: "garage_west_eave_shadow_apron", size: [0.24, 0.65, 7.2], pos: [-3.68, 3.08, 0.0] },
        // North (back) wall upper eave overlap above the brick workbench header (y = 2.70..3.40).
        { name: "garage_north_eave_shadow_apron", size: [7.8, 0.70, 0.24], pos: [0.0, 3.05, -3.42] },
        // Front (south) wall upper eave overlap above the garage door header (y = 2.70..3.40).
        { name: "garage_front_eave_shadow_apron", size: [7.8, 0.70, 0.24], pos: [0.0, 3.05, 3.42] }
      ];
      slabs.forEach(function (s) {
        const mesh = new T.Mesh(new T.BoxGeometry(s.size[0], s.size[1], s.size[2]), capMat);
        mesh.name = s.name;
        mesh.position.set(s.pos[0], s.pos[1], s.pos[2]);
        mesh.castShadow = true;
        mesh.receiveShadow = false;
        mesh.userData.ptIgnore = true;
        capGroup.add(mesh);
      });
      shadowCapGroup = capGroup;
      shadowCapMat = capMat;
      shellRoot.add(capGroup);
    }

    // The shell's walls and ceiling are single-sided, which the path tracer honors: seen from outside they let the
    // sun straight through. Its shadow-casting surfaces get double-sided stand-ins there, so the path tracer blocks
    // the same light the raster shadow maps do (the window backdrop casts no shadow and stays see-through).
    function sealShellForPathTracer(shellRoot) {
      const done = new Map();
      shellRoot.traverse(function (o) {
        const m = o.isMesh && o.castShadow && o.material;
        if (!m || Array.isArray(m) || m.side !== THREE.FrontSide || m.transparent || m.transmission > 0) return;
        if (m.userData.pathTracerMaterial) return;
        if (!done.has(m)) {
          const pt = m.clone();
          pt.side = THREE.DoubleSide;
          done.set(m, pt);
        }
        m.userData.pathTracerMaterial = done.get(m);
      });
    }

    function setWindowBeam(mesh) {
      beam = mesh;
      nightBeam = { pos: mesh.position.clone(), quat: mesh.quaternion.clone(), scale: mesh.scale.clone() };
      aimBeam(lastMorning);
    }

    // The same fixtures for the path tracer: an area light at each shop fixture's tubes and the lamp's shade mouth,
    // and the sun in the morning.
    function buildPathTracerLights(T, TPT) {
      const out = [];
      FIXTURES[lastMorning ? "dawn" : "night"].forEach(function (f) {
        const rgb = kelvinRgb(f.kelvin);
        let light;
        if (f.kind === "sun") {
          light = new T.DirectionalLight(0xffffff, rasterIntensity(f));
          light.position.copy(lights[f.id].position);
          light.target.position.copy(lights[f.id].target.position);
          light.target.updateMatrixWorld();
        } else if (f.kind === "tube") {
          light = new TPT.ShapedAreaLight(0xffffff, areaLuminance(f), f.size[0], f.size[1]);
          light.position.set(f.position[0], f.position[1] - 0.012, f.position[2]);
          light.lookAt(f.position[0], 0, f.position[2]);
          if (f.upFraction) {
            // Just above the strip's top, facing the ceiling; one-sided, so invisible from below.
            const upLight = new TPT.ShapedAreaLight(0xffffff, areaLuminance(f, true), f.size[0], f.size[1]);
            upLight.position.set(f.position[0], f.position[1] + 0.05, f.position[2]);
            upLight.lookAt(f.position[0], 10, f.position[2]);
            upLight.color.setRGB(rgb[0], rgb[1], rgb[2]);
            out.push(upLight);
          }
        } else if (TPT.PhysicalSpotLight) {
          // A spot with the shade mouth's radius and the raster cone, not a disc: a disc emits into the whole
          // hemisphere and lit the wall behind the lamp at grazing angles, where the real shade cuts the light off.
          light = new TPT.PhysicalSpotLight(0xffffff, rasterIntensity(f), 0, f.halfAngleDeg * Math.PI / 180, 0.85, 2.0);
          light.radius = f.radius;
          light.position.set(f.position[0], f.position[1], f.position[2]);
          light.target.position.set(f.position[0] + f.aim[0], f.position[1] + f.aim[1], f.position[2] + f.aim[2]);
          light.target.updateMatrixWorld();
        } else {
          light = new TPT.ShapedAreaLight(0xffffff, areaLuminance(f), f.radius * 2, f.radius * 2);
          light.isCircular = true;
          light.position.set(f.position[0], f.position[1], f.position[2]);
          light.lookAt(f.position[0] + f.aim[0], f.position[1] + f.aim[1], f.position[2] + f.aim[2]);
        }
        light.color.setRGB(rgb[0], rgb[1], rgb[2]);
        out.push(light);
      });
      return out;
    }

    function dispose() {
      rigDisposed = true;
      clearOutdoorMirrorEnv();
      if (sceneHookInstalled && scene) {
        scene.onBeforeRender = prevSceneBeforeRender;
        sceneHookInstalled = false;
      }
      if (dustMotes) {
        if (dustMotes.object && dustMotes.object.parent) dustMotes.object.parent.remove(dustMotes.object);
        dustMotes.dispose();
      }
      if (shopDustMotes) {
        if (shopDustMotes.object && shopDustMotes.object.parent) shopDustMotes.object.parent.remove(shopDustMotes.object);
        shopDustMotes.dispose();
      }
      if (sunDapple) {
        if (sunDapple.object && sunDapple.object.parent) sunDapple.object.parent.remove(sunDapple.object);
        sunDapple.dispose();
      }
      if (exterior && typeof exterior.dispose === "function") {
        exterior.dispose();
        exterior = null;
      }
      while (ownedObjects.length) {
        const obj = ownedObjects.pop();
        if (obj && obj.parent) obj.parent.remove(obj);
      }
      while (ownedTextures.length) {
        const tx = ownedTextures.pop();
        if (tx && typeof tx.dispose === "function") tx.dispose();
      }
      while (ownedGeometries.length) {
        const g = ownedGeometries.pop();
        if (g && typeof g.dispose === "function") g.dispose();
      }
      if (shadowCapGroup) {
        shadowCapGroup.traverse(function (o) {
          if (o.isMesh && o.geometry && typeof o.geometry.dispose === "function") o.geometry.dispose();
        });
        if (shadowCapGroup.parent) shadowCapGroup.parent.remove(shadowCapGroup);
        shadowCapGroup = null;
      }
      if (shadowCapMat && typeof shadowCapMat.dispose === "function") {
        shadowCapMat.dispose();
        shadowCapMat = null;
      }
      while (ownedMaterials.length) {
        const m = ownedMaterials.pop();
        if (m && typeof m.dispose === "function") m.dispose();
      }
      doorPanelMats.length = 0;
      windowTrimMats.length = 0;
      rightBayTubeMat = null;
      fanHeadNode = null;
      fanBladesNode = null;
      tapeGunNode = null;
      tapeGunShadowMesh = null;
      tapeGunShadowAdded = false;
      radioNode = null;
      radioDialMat = null;
      radioLedMat = null;
      radioDialGlow = null;
      phoneHandsetNode = null;
      phoneHandsetRestPos = null;
      if (underHoodBounce && underHoodBounce.parent) underHoodBounce.parent.remove(underHoodBounce);
      if (dawnFloorBounce) {
        if (dawnFloorBounce.target && dawnFloorBounce.target.parent) dawnFloorBounce.target.parent.remove(dawnFloorBounce.target);
        if (dawnFloorBounce.parent) dawnFloorBounce.parent.remove(dawnFloorBounce);
      }
      if (ceilingBounceCar) {
        if (ceilingBounceCar.target && ceilingBounceCar.target.parent) ceilingBounceCar.target.parent.remove(ceilingBounceCar.target);
        if (ceilingBounceCar.parent) ceilingBounceCar.parent.remove(ceilingBounceCar);
      }
      if (upperWallBounceBench) {
        if (upperWallBounceBench.target && upperWallBounceBench.target.parent) upperWallBounceBench.target.parent.remove(upperWallBounceBench.target);
        if (upperWallBounceBench.parent) upperWallBounceBench.parent.remove(upperWallBounceBench);
      }
      if (shelfCornerBounce) {
        if (shelfCornerBounce.target && shelfCornerBounce.target.parent) shelfCornerBounce.target.parent.remove(shelfCornerBounce.target);
        if (shelfCornerBounce.parent) shelfCornerBounce.parent.remove(shelfCornerBounce);
      }
      if (shelfBayBounce) {
        if (shelfBayBounce.target && shelfBayBounce.target.parent) shelfBayBounce.target.parent.remove(shelfBayBounce.target);
        if (shelfBayBounce.parent) shelfBayBounce.parent.remove(shelfBayBounce);
      }
      if (underCarFloorBounce) {
        if (underCarFloorBounce.target && underCarFloorBounce.target.parent) underCarFloorBounce.target.parent.remove(underCarFloorBounce.target);
        if (underCarFloorBounce.parent) underCarFloorBounce.parent.remove(underCarFloorBounce);
      }
      if (rearLeftCornerBounce) {
        if (rearLeftCornerBounce.target && rearLeftCornerBounce.target.parent) rearLeftCornerBounce.target.parent.remove(rearLeftCornerBounce.target);
        if (rearLeftCornerBounce.parent) rearLeftCornerBounce.parent.remove(rearLeftCornerBounce);
      }
      shellBake.dispose();
      propsBake.dispose();
    }

    apply(false);
    return {
      apply: apply, attachShell: attachShell, setWindowBeam: setWindowBeam, buildPathTracerLights: buildPathTracerLights,
      applyShellLightmap: applyShellLightmap,
      // Under review: game.html calls this only with localStorage.epiphany_dev_props_lightmap = "1".
      preparePropsLightmap: function (root) { return propsBake.prepare(root); },
      setBenchLamp: setBenchLamp, isBenchLampOn: isBenchLampOn,
      update: update, dispose: dispose,
      dustMotes: dustMotes ? dustMotes.object : null,
      shopDustMotes: shopDustMotes ? shopDustMotes.object : null,
      sunDapple: sunDapple ? sunDapple.object : null,
      lights: lights, isMorning: function () { return lastMorning; }, lightMapScale: LIGHTMAP_SCALE
    };
  }

  // The shell's brick is one 1.4 m photo tile repeated about five times along each wall, so the repeat reads at a
  // glance. This adds variation that never repeats, in world space: a slow drift in color and roughness, damp and
  // dirt darkening toward the floor, whitish efflorescence on the brick just above the painted band, and faint
  // vertical streaks. It patches only the map and roughness chunks of the gw_brick materials.
  const BRICK_MATERIAL = /^gw_brick_(wall|painted_band)$/;
  const BRICK_NOISE = [
    "varying vec3 vBrickWorld;",
    "float brickHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }",
    "float brickNoise(vec2 p) {",
    "  vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);",
    "  return mix(mix(brickHash(i), brickHash(i + vec2(1.0, 0.0)), f.x), mix(brickHash(i + vec2(0.0, 1.0)), brickHash(i + vec2(1.0, 1.0)), f.x), f.y);",
    "}",
    "float brickFbm(vec2 p) { return 0.5 * brickNoise(p) + 0.3 * brickNoise(p * 2.1 + 3.7) + 0.2 * brickNoise(p * 4.3 + 9.1); }"
  ].join("\n");

  function weatherBrick(shellRoot) {
    const done = new Set();
    shellRoot.traverse(function (o) {
      const m = o.isMesh && o.material;
      if (!m || Array.isArray(m) || done.has(m) || !BRICK_MATERIAL.test(m.name || "")) return;
      done.add(m);
      const painted = /painted_band/.test(m.name) ? "1.0" : "0.0";
      m.onBeforeCompile = function (shader) {
        shader.vertexShader = shader.vertexShader
          .replace("#include <common>", "#include <common>\nvarying vec3 vBrickWorld;")
          .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\nvBrickWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;");
        shader.fragmentShader = shader.fragmentShader
          .replace("#include <common>", "#include <common>\n" + BRICK_NOISE)
          .replace("#include <map_fragment>", [
            "#include <map_fragment>",
            "vec2 bw = vec2(vBrickWorld.x + vBrickWorld.z, vBrickWorld.y);",
            "float bMacro = brickFbm(bw * 0.6);",
            "float bMid = brickFbm(bw * 2.3 + 5.0);",
            "diffuseColor.rgb *= mix(0.74, 1.02, bMacro) * mix(0.92, 1.03, bMid);",
            "diffuseColor.rgb *= mix(vec3(1.0), vec3(1.04, 0.97, 0.92), smoothstep(0.4, 0.8, brickFbm(bw * 0.35 + 11.0)));",
            "float bFloor = 1.0 - smoothstep(0.0, 0.55, vBrickWorld.y + 0.2 * (bMid - 0.5));",
            "diffuseColor.rgb *= 1.0 - 0.28 * bFloor;",
            "float bStreak = smoothstep(0.55, 0.85, brickFbm(vec2(bw.x * 7.0, bw.y * 0.45) + 2.0));",
            "diffuseColor.rgb *= 1.0 - 0.10 * bStreak;",
            "float bSalt = (1.0 - " + painted + ") * smoothstep(0.68, 0.84, brickFbm(bw * 1.6 + 7.0)) * (1.0 - smoothstep(1.2, 1.7, vBrickWorld.y));",
            "diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.58, 0.56, 0.52), 0.22 * bSalt);"
          ].join("\n"))
          .replace("#include <roughnessmap_fragment>", [
            "#include <roughnessmap_fragment>",
            "roughnessFactor = clamp(roughnessFactor * mix(0.9, 1.1, bMacro) + 0.12 * bSalt - 0.08 * bFloor, 0.0, 1.0);"
          ].join("\n"));
      };
      m.customProgramCacheKey = function () { return "gw_brick_weathered_" + painted; };
      m.needsUpdate = true;
    });
  }

  // Ultra-subtle aged magnetic fluorescent ballast life for shop_right_bay: brief smooth tube warm-up, organic
  // 1-2% dual-harmonic thermal drift, and a gentle rare ballast sag every ~16.5 s (never stroby, bounded in [0.88, 1.0]).
  function ballastModulation(tSec) {
    const t = Math.max(0, tSec || 0);
    const warmup = t < 0.5 ? 0.95 + 0.05 * (t / 0.5) : 1.0;
    const hum = 1.0 - 0.011 * (0.5 + 0.5 * Math.sin(t * 2.15 + 0.4 * Math.sin(t * 0.73)))
                    - 0.005 * (0.5 + 0.5 * Math.sin(t * 11.4 + 0.8 * Math.cos(t * 1.9)));
    const period = 16.5;
    const phase = t % period;
    let dip = 1.0;
    if (phase > 11.15 && phase < 11.55) {
      const u = (phase - 11.15) / 0.40;
      dip = 1.0 - 0.028 * Math.sin(u * Math.PI);
    }
    return Math.max(0.88, Math.min(1.0, warmup * hum * dip));
  }

  // Correlated subtle warm-phosphor shift [0..1] for the far-bay aged fluorescent tube as its ballast drifts.
  function ballastWarmth(tSec, factor) {
    const t = Math.max(0, tSec || 0);
    const slowDrift = 0.35 + 0.35 * Math.sin(t * 0.47 + 1.1);
    const sagLift = Math.max(0, (1.0 - (typeof factor === "number" ? factor : 1.0)) * 8.0);
    return Math.max(0.0, Math.min(1.0, slowDrift + sagLift));
  }

  // Photographic slow-drifting warm illuminated dust motes floating inside the three overhead shop fluorescent beams
  // and the articulated 2700 K workbench lamp cone. Active at both night and dawn, synced to benchLampOn, and cleanly
  // disposed via rig.dispose() so WebGL teardown remains +0 / +0.
  function createShopBeamDustMotes(THREE) {
    if (!THREE || typeof THREE.BufferGeometry !== "function" || typeof THREE.Float32BufferAttribute !== "function" ||
        typeof THREE.ShaderMaterial !== "function" || typeof THREE.Points !== "function" ||
        typeof THREE.Color !== "function") {
      return null;
    }
    const LAMP_COUNT = 55;
    const BENCH_TUBE_COUNT = 42;
    const CAR_TUBE_COUNT = 38;
    const RIGHT_TUBE_COUNT = 35;
    const COUNT = LAMP_COUNT + BENCH_TUBE_COUNT + CAR_TUBE_COUNT + RIGHT_TUBE_COUNT;

    const NIGHT_SHOP_OPACITY = 0.30;
    const DAWN_SHOP_OPACITY = 0.16;
    const NIGHT_LAMP_OPACITY = 0.34;
    const DAWN_LAMP_OPACITY = 0.22;

    let seed = 79193;
    function rnd() {
      seed = (seed * 16807) % 2147483647;
      return (seed - 1) / 2147483646;
    }

    const positions = new Float32Array(COUNT * 3);
    const phases = new Float32Array(COUNT);
    const sizes = new Float32Array(COUNT);
    const alphas = new Float32Array(COUNT);
    const drifts = new Float32Array(COUNT);
    const isLamp = new Float32Array(COUNT);

    let idx = 0;
    // 1. Articulated 2700 K workbench lamp cone (mouth [0.614, 1.474, -2.648], aim [0.400, -0.916, 0.021])
    for (let i = 0; i < LAMP_COUNT; i++, idx++) {
      const along = 0.05 + Math.pow(rnd(), 0.85) * 0.56;
      const coneR = (0.045 + along * 0.56) * Math.sqrt(rnd());
      const ang = rnd() * Math.PI * 2;
      const cx = 0.614 + 0.400 * along + Math.cos(ang) * coneR;
      const cy = Math.max(0.93, 1.474 - 0.916 * along + (rnd() - 0.5) * 0.04);
      const cz = -2.648 + 0.021 * along + Math.sin(ang) * coneR;
      positions[idx * 3] = cx;
      positions[idx * 3 + 1] = cy;
      positions[idx * 3 + 2] = cz;
      phases[idx] = rnd() * Math.PI * 2;
      sizes[idx] = 0.82 + rnd() * 0.78;
      alphas[idx] = (0.45 + rnd() * 0.55) * (1.0 - 0.42 * (along / 0.61));
      drifts[idx] = 0.026 + rnd() * 0.022;
      isLamp[idx] = 1.0;
    }

    // 2. Three overhead 4-foot T8 fluorescent beams (shop_bench, shop_car, shop_right_bay)
    const beams = [
      { count: BENCH_TUBE_COUNT, x: 0.0, y: 2.52, z: -1.35, minY: 1.58, spanX: 0.88, spanZ: 0.58 },
      { count: CAR_TUBE_COUNT, x: -1.65, y: 2.52, z: -0.51, minY: 1.72, spanX: 0.76, spanZ: 0.66 },
      { count: RIGHT_TUBE_COUNT, x: 1.75, y: 2.52, z: 0.30, minY: 1.48, spanX: 0.82, spanZ: 0.72 }
    ];
    beams.forEach(function (b) {
      for (let i = 0; i < b.count; i++, idx++) {
        const drop = 0.07 + Math.pow(rnd(), 1.15) * (b.y - b.minY - 0.07);
        const spread = 0.65 + 0.55 * (drop / (b.y - b.minY));
        positions[idx * 3] = b.x + (rnd() - 0.5) * 2.0 * b.spanX * spread;
        positions[idx * 3 + 1] = b.y - drop;
        positions[idx * 3 + 2] = b.z + (rnd() - 0.5) * 2.0 * b.spanZ * spread;
        phases[idx] = rnd() * Math.PI * 2;
        sizes[idx] = 0.85 + rnd() * 0.82;
        // Softly brighter right below the glowing fluorescent strip, fading organically lower in the bay
        alphas[idx] = (0.42 + rnd() * 0.58) * (1.0 - 0.52 * (drop / (b.y - b.minY)));
        drifts[idx] = 0.018 + rnd() * 0.018;
        isLamp[idx] = 0.0;
      }
    });

    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    geo.setAttribute("aPhase", new THREE.Float32BufferAttribute(phases, 1));
    geo.setAttribute("aSize", new THREE.Float32BufferAttribute(sizes, 1));
    geo.setAttribute("aAlpha", new THREE.Float32BufferAttribute(alphas, 1));
    geo.setAttribute("aDrift", new THREE.Float32BufferAttribute(drifts, 1));
    geo.setAttribute("aIsLamp", new THREE.Float32BufferAttribute(isLamp, 1));

    const mat = new THREE.ShaderMaterial({
      name: "shop_beam_dust_motes_mat",
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      uniforms: {
        uTime: { value: 0 },
        uShopOpacity: { value: NIGHT_SHOP_OPACITY },
        uLampOpacity: { value: NIGHT_LAMP_OPACITY },
        uLampOn: { value: 1.0 },
        uShopColor: { value: new THREE.Color(0xfff0d4) },
        uLampColor: { value: new THREE.Color(0xffd28a) }
      },
      vertexShader: [
        "attribute float aPhase;",
        "attribute float aSize;",
        "attribute float aAlpha;",
        "attribute float aDrift;",
        "attribute float aIsLamp;",
        "uniform float uTime;",
        "uniform float uShopOpacity;",
        "uniform float uLampOpacity;",
        "uniform float uLampOn;",
        "varying float vAlpha;",
        "varying float vIsLamp;",
        "void main() {",
        "  vec3 p = position;",
        "  float t = uTime * 0.22 + aPhase;",
        "  float convCycle = fract(aPhase * 0.15915494 + uTime * aDrift);",
        "  float convFade = sin(convCycle * 3.14159265);",
        "  float amp = mix(0.036, 0.018, aIsLamp);",
        "  p.x += sin(t * 0.54 + aPhase) * amp + cos(t * 0.26 + aPhase * 1.9) * (amp * 0.42);",
        "  p.y += (convCycle - 0.5) * mix(0.14, 0.09, aIsLamp) + sin(t * 0.38 + aPhase * 1.5) * (amp * 0.55);",
        "  p.z += cos(t * 0.48 + aPhase * 1.2) * amp;",
        "  vec4 worldPos = modelMatrix * vec4(p, 1.0);",
        "  vec4 mvPos = viewMatrix * worldPos;",
        "  float viewDist = max(0.01, -mvPos.z);",
        "  float nearFade = smoothstep(0.35, 0.90, viewDist);",
        "  float twinkle = 0.76 + 0.24 * sin(uTime * 0.95 + aPhase * 2.9);",
        "  float groupOp = mix(uShopOpacity, uLampOpacity * uLampOn, aIsLamp);",
        "  vAlpha = aAlpha * twinkle * (0.38 + 0.62 * convFade) * nearFade * groupOp;",
        "  vIsLamp = aIsLamp;",
        "  gl_PointSize = clamp(aSize * (10.6 / max(1.0, viewDist)), 1.2, 3.4);",
        "  gl_Position = projectionMatrix * mvPos;",
        "}"
      ].join("\n"),
      fragmentShader: [
        "uniform vec3 uShopColor;",
        "uniform vec3 uLampColor;",
        "varying float vAlpha;",
        "varying float vIsLamp;",
        "void main() {",
        "  vec2 d = gl_PointCoord - vec2(0.5);",
        "  float r2 = dot(d, d);",
        "  if (r2 > 0.25) discard;",
        "  float soft = exp(-r2 * 18.0) * smoothstep(0.25, 0.06, r2);",
        "  vec3 col = mix(uShopColor, uLampColor, vIsLamp);",
        "  gl_FragColor = vec4(col, soft * vAlpha);",
        "}"
      ].join("\n")
    });

    const points = new THREE.Points(geo, mat);
    points.name = "shop_beam_dust_motes";
    points.frustumCulled = false;
    points.visible = true;
    points.userData = { ptIgnore: true, skipLightmap: true };

    function applyState(isMorning, lampOn) {
      mat.uniforms.uShopOpacity.value = isMorning ? DAWN_SHOP_OPACITY : NIGHT_SHOP_OPACITY;
      mat.uniforms.uLampOpacity.value = isMorning ? DAWN_LAMP_OPACITY : NIGHT_LAMP_OPACITY;
      if (typeof lampOn === "boolean") mat.uniforms.uLampOn.value = lampOn ? 1.0 : 0.0;
      points.visible = true;
    }

    return {
      object: points,
      count: COUNT,
      setLampOn: function (on) {
        mat.uniforms.uLampOn.value = on ? 1.0 : 0.0;
      },
      setTime: function (isMorning, lampOn) {
        applyState(!!isMorning, lampOn);
      },
      update: function (elapsed, isMorning, lampOn) {
        mat.uniforms.uTime.value = elapsed || 0;
        applyState(!!isMorning, lampOn);
      },
      dispose: function () {
        geo.dispose();
        mat.dispose();
      }
    };
  }

  // GPU-cheap sunlit dust motes drifting in slow warm-air convection inside the west-window morning shaft.
  // Backlit golden rim tint at dawn, hidden at night, and cleanly disposed via dispose().
  function createWindowDustMotes(THREE, sunAim) {
    if (!THREE || typeof THREE.BufferGeometry !== "function" || typeof THREE.Float32BufferAttribute !== "function" ||
        typeof THREE.ShaderMaterial !== "function" || typeof THREE.Points !== "function") {
      return null;
    }
    const COUNT = 192;
    const DAWN_MOTE_OPACITY = 0.46;
    const ax = sunAim[0], ay = sunAim[1], az = sunAim[2];
    const len = Math.hypot(ax, ay, az) || 1;
    const dx = ax / len, dy = ay / len, dz = az / len;

    // Deterministic LCG so mote distribution is stable across runs and tests.
    let seed = 48271;
    function rnd() {
      seed = (seed * 16807) % 2147483647;
      return (seed - 1) / 2147483646;
    }

    const positions = new Float32Array(COUNT * 3);
    const phases = new Float32Array(COUNT);
    const sizes = new Float32Array(COUNT);
    const alphas = new Float32Array(COUNT);
    const drifts = new Float32Array(COUNT);

    for (let i = 0; i < COUNT; i++) {
      // Sample inside the west window opening (y 1.38..2.02, z -0.32..1.20) and project 0.08..2.35 m along sun rays.
      // Keep motes cleanly in the sunlit upper air above the car roof and near the bright bay shaft.
      const wy = 1.38 + rnd() * 0.64;
      const wz = -0.32 + rnd() * 1.52;
      const along = 0.08 + Math.pow(rnd(), 0.9) * 2.27;
      const spread = 0.03 + along * 0.05;
      const px = -3.40 + dx * along + (rnd() - 0.5) * 0.06;
      const minY = px < -0.75 ? 1.42 : 0.72;
      positions[i * 3] = px;
      positions[i * 3 + 1] = Math.max(minY, wy + dy * along + (rnd() - 0.5) * spread);
      positions[i * 3 + 2] = wz + dz * along + (rnd() - 0.5) * spread;
      phases[i] = rnd() * Math.PI * 2;
      sizes[i] = 0.95 + rnd() * 0.95;
      drifts[i] = 0.030 + rnd() * 0.026;
      // Stay bright near the window and gently soften toward the far bay so dust reads naturally across the shaft.
      alphas[i] = (0.45 + rnd() * 0.55) * (1.0 - 0.45 * (along / 2.35));
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    geo.setAttribute("aPhase", new THREE.Float32BufferAttribute(phases, 1));
    geo.setAttribute("aSize", new THREE.Float32BufferAttribute(sizes, 1));
    geo.setAttribute("aAlpha", new THREE.Float32BufferAttribute(alphas, 1));
    geo.setAttribute("aDrift", new THREE.Float32BufferAttribute(drifts, 1));

    const sunDirUniform = typeof THREE.Vector3 === "function" ? new THREE.Vector3(dx, dy, dz) : { x: dx, y: dy, z: dz };
    const mat = new THREE.ShaderMaterial({
      name: "window_dust_motes_mat",
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      uniforms: {
        uTime: { value: 0 },
        uOpacity: { value: 0.0 },
        uColor: { value: new THREE.Color(0xffe4aa) },
        uRimColor: { value: new THREE.Color(0xffaa42) },
        uSunDir: { value: sunDirUniform }
      },
      vertexShader: [
        "attribute float aPhase;",
        "attribute float aSize;",
        "attribute float aAlpha;",
        "attribute float aDrift;",
        "uniform float uTime;",
        "uniform vec3 uSunDir;",
        "varying float vAlpha;",
        "varying float vBacklit;",
        "void main() {",
        "  vec3 p = position;",
        "  float t = uTime * 0.24 + aPhase;",
        "  float convCycle = fract(aPhase * 0.15915494 + uTime * aDrift);",
        "  float convFade = sin(convCycle * 3.14159265);",
        "  p.x += sin(t * 0.58 + aPhase) * 0.038 + cos(t * 0.28 + aPhase * 2.1) * 0.015;",
        "  p.y += (convCycle - 0.5) * 0.20 + sin(t * 0.42 + aPhase * 1.7) * 0.028;",
        "  p.z += cos(t * 0.52 + aPhase * 1.3) * 0.042;",
        "  vec4 worldPos = modelMatrix * vec4(p, 1.0);",
        "  vec3 viewDir = normalize(cameraPosition - worldPos.xyz);",
        "  float backlit = 0.45 + 0.55 * pow(clamp(dot(viewDir, uSunDir), 0.0, 1.0), 1.5);",
        "  vBacklit = backlit;",
        "  vec4 mvPos = viewMatrix * worldPos;",
        "  float twinkle = 0.72 + 0.28 * sin(uTime * 1.15 + aPhase * 3.1);",
        "  vAlpha = aAlpha * twinkle * (0.35 + 0.65 * convFade) * backlit;",
        "  gl_PointSize = clamp(aSize * (13.8 / max(1.0, -mvPos.z)), 1.5, 4.6);",
        "  gl_Position = projectionMatrix * mvPos;",
        "}"
      ].join("\n"),
      fragmentShader: [
        "uniform float uOpacity;",
        "uniform vec3 uColor;",
        "uniform vec3 uRimColor;",
        "varying float vAlpha;",
        "varying float vBacklit;",
        "void main() {",
        "  vec2 d = gl_PointCoord - vec2(0.5);",
        "  float r2 = dot(d, d);",
        "  if (r2 > 0.25) discard;",
        "  float core = exp(-r2 * 20.0);",
        "  float rim = exp(-r2 * 7.5) * 0.38;",
        "  float soft = (core + rim) * smoothstep(0.25, 0.09, r2);",
        "  vec3 col = mix(uColor, uRimColor, smoothstep(0.025, 0.16, r2));",
        "  gl_FragColor = vec4(col * (0.78 + 0.32 * vBacklit), soft * vAlpha * uOpacity);",
        "}"
      ].join("\n")
    });

    const points = new THREE.Points(geo, mat);
    points.name = "window_dust_motes";
    points.frustumCulled = false;
    points.visible = false;
    points.userData = { ptIgnore: true, skipLightmap: true };

    return {
      object: points,
      count: COUNT,
      setTime: function (isMorning) {
        points.visible = !!isMorning;
        mat.uniforms.uOpacity.value = isMorning ? DAWN_MOTE_OPACITY : 0.0;
      },
      update: function (elapsed, isMorning) {
        mat.uniforms.uTime.value = elapsed;
        points.visible = !!isMorning;
        mat.uniforms.uOpacity.value = isMorning ? DAWN_MOTE_OPACITY : 0.0;
      },
      dispose: function () {
        geo.dispose();
        mat.dispose();
      }
    };
  }

  // The view out of the shell's window: a generous backplate outside the glass, sized with wide bleed so zero
  // border or sky void can ever appear from any walkable camera angle in the garage. At dawn it depicts an authentic
  // October 1995 Michigan suburban sunrise backyard (crisp dawn sky gradient, backlit clouds, golden-amber maple and
  // oak trees, neighboring vinyl-siding gable roof with brick chimney, weathered cedar privacy fence, and dewy lawn
  // with fallen leaves). At night it depicts a deep moonlit Michigan autumn backyard with one distant porch light.
  function createWindowExterior(THREE, shellRoot) {
    let glass = null, backdrop = null;
    shellRoot.traverse(function (o) {
      if (!o.isMesh) return;
      if (!glass && o.name === "window_glass") glass = o;
      if (!backdrop && o.name === "window_backdrop") backdrop = o;
    });
    if (!glass || typeof document === "undefined") return null;
    glass.userData.skipLightmap = true;
    glass.castShadow = false;
    glass.receiveShadow = false;
    let glassCondTex = null;
    if (glass.material && !Array.isArray(glass.material)) {
      // Subtle October morning glass condensation mist along lower sill & pane corners + clean specular reflection sheen.
      if (typeof document !== "undefined" && typeof THREE.CanvasTexture === "function") {
        const gcv = document.createElement("canvas");
        gcv.width = 512; gcv.height = 256;
        const gg = gcv.getContext("2d");
        if (gg) {
          gg.fillStyle = "#121212";
          gg.fillRect(0, 0, 512, 256);
          // Cool morning dew fog hugging the lower window sash and outer perimeter frame
          const botDew = gg.createLinearGradient(0, 150, 0, 256);
          botDew.addColorStop(0.0, "rgba(215,222,226,0.0)");
          botDew.addColorStop(0.62, "rgba(215,222,226,0.16)");
          botDew.addColorStop(1.0, "rgba(232,238,242,0.44)");
          gg.fillStyle = botDew; gg.fillRect(0, 150, 512, 106);
          const edgeL = gg.createLinearGradient(0, 0, 74, 0);
          edgeL.addColorStop(0.0, "rgba(224,230,234,0.34)");
          edgeL.addColorStop(1.0, "rgba(224,230,234,0.0)");
          gg.fillStyle = edgeL; gg.fillRect(0, 0, 74, 256);
          const edgeR = gg.createLinearGradient(512, 0, 438, 0);
          edgeR.addColorStop(0.0, "rgba(224,230,234,0.34)");
          edgeR.addColorStop(1.0, "rgba(224,230,234,0.0)");
          gg.fillStyle = edgeR; gg.fillRect(438, 0, 74, 256);
          // Subtle diagonal sunrise specular sheen & faint aged garage glass dust streaks
          const sheen = gg.createLinearGradient(60, 0, 260, 256);
          sheen.addColorStop(0.0, "rgba(255,240,212,0.0)");
          sheen.addColorStop(0.48, "rgba(255,240,212,0.14)");
          sheen.addColorStop(0.56, "rgba(255,240,212,0.0)");
          sheen.addColorStop(1.0, "rgba(255,240,212,0.0)");
          gg.fillStyle = sheen; gg.fillRect(0, 0, 512, 256);
          glassCondTex = new THREE.CanvasTexture(gcv);
          if (THREE.SRGBColorSpace) glassCondTex.colorSpace = THREE.SRGBColorSpace;
          glassCondTex.needsUpdate = true;
        }
      }
      glass.material.transparent = true;
      glass.material.opacity = 0.17;
      glass.material.transmission = 0.0;
      glass.material.roughness = 0.09;
      glass.material.metalness = 0.08;
      if (glassCondTex) {
        glass.material.map = glassCondTex;
        glass.material.roughnessMap = glassCondTex;
      }
      glass.material.depthWrite = false;
      glass.material.envMapIntensity = 0.68;
      glass.material.lightMap = null;
      glass.material.userData.act1NoDim = true;
      glass.material.needsUpdate = true;
    }
    if (typeof shellRoot.updateMatrixWorld === "function") shellRoot.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(glass);
    const c = box.getCenter(new THREE.Vector3()), s = box.getSize(new THREE.Vector3());
    const axis = s.x <= s.y && s.x <= s.z ? "x" : s.z <= s.y ? "z" : "y";
    const outward = new THREE.Vector3(); outward[axis] = c[axis] >= 0 ? 1 : -1;
    const span = axis === "x" ? s.z : s.x;
    const w = span * 8.5, h = s.y * 8.5;

    function paintDawn() {
      const cv = document.createElement("canvas");
      const W = 2048, H = 1024;
      cv.width = W; cv.height = H;
      const g = cv.getContext("2d");
      let seed = 199510;
      function rnd() { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }
      const setBlur = function (px) {
        if ("filter" in g) g.filter = px > 0 ? "blur(" + px + "px)" : "none";
      };

      // 1. Photographic October 1995 Michigan dawn sky: deep cool slate-blue zenith grading through hazy morning
      //    pearl-silver into warm low-angle golden-apricot sunrise scattering behind the misty backyard treeline.
      const sky = g.createLinearGradient(0, 0, 0, H * 0.64);
      sky.addColorStop(0.00, "#334d6c");
      sky.addColorStop(0.24, "#547290");
      sky.addColorStop(0.46, "#859db3");
      sky.addColorStop(0.66, "#bdc3c4");
      sky.addColorStop(0.80, "#e1c4a0");
      sky.addColorStop(0.91, "#eba970");
      sky.addColorStop(1.00, "#d7905b");
      g.fillStyle = sky; g.fillRect(0, 0, W, H);

      // Soft photographic Mie sunrise atmospheric scatter off-left behind the backyard trees.
      const sunGlow = g.createRadialGradient(W * 0.43, H * 0.505, 16, W * 0.43, H * 0.505, W * 0.34);
      sunGlow.addColorStop(0.00, "rgba(255,232,184,0.72)");
      sunGlow.addColorStop(0.24, "rgba(248,198,138,0.38)");
      sunGlow.addColorStop(0.58, "rgba(226,170,118,0.14)");
      sunGlow.addColorStop(1.00, "rgba(226,170,118,0)");
      g.fillStyle = sunGlow; g.fillRect(0, 0, W, H * 0.66);

      // Soft multi-octave October morning stratocumulus wisps (deep optical blur, zero hard ovals).
      setBlur(11);
      for (let ci = 0; ci < 74; ci++) {
        const cx = rnd() * W;
        const cy = H * (0.14 + rnd() * 0.38);
        const rx = 55 + rnd() * 190;
        const ry = 6 + rnd() * 22;
        const warm = cy > H * 0.35;
        const cloud = g.createRadialGradient(cx, cy, 4, cx, cy, rx);
        cloud.addColorStop(0.0, warm ? "rgba(252,216,172,0.32)" : "rgba(182,194,208,0.26)");
        cloud.addColorStop(0.5, warm ? "rgba(234,186,140,0.14)" : "rgba(148,164,182,0.12)");
        cloud.addColorStop(1.0, "rgba(148,164,182,0)");
        g.fillStyle = cloud;
        g.beginPath(); g.ellipse(cx, cy, rx, ry, (rnd() - 0.5) * 0.08, 0, Math.PI * 2); g.fill();
      }
      for (let ci = 0; ci < 36; ci++) {
        const cx = rnd() * W;
        const cy = H * (0.20 + rnd() * 0.25);
        const rx = 70 + rnd() * 155;
        const ry = 5 + rnd() * 13;
        g.fillStyle = "rgba(96,114,136,0.16)";
        g.beginPath(); g.ellipse(cx, cy, rx, ry, (rnd() - 0.5) * 0.05, 0, Math.PI * 2); g.fill();
      }

      // Helper: painterly dappled autumn foliage with real translucent alpha overlap, organic sky pockets,
      // and backlit golden sunrise bokeh highlights.
      function drawPainterlyCanopy(cx, cy, spanX, spanY, darkPal, midPal, litPal, count, leafSz, addBokeh) {
        const sz = leafSz || 1.0;
        // 1. Deep shaded interior autumn leaf wash (soft alpha overlap for natural canopy volume)
        for (let k = 0; k < Math.floor(count * 0.34); k++) {
          const ang = rnd() * Math.PI * 2;
          const dist = Math.pow(rnd(), 0.72);
          const bx = cx + Math.cos(ang) * spanX * dist * 0.90;
          const by = cy + Math.sin(ang) * spanY * dist * 0.85 + spanY * 0.08;
          const rx = (2.8 + rnd() * 6.4) * sz;
          const ry = (2.0 + rnd() * 4.6) * sz;
          g.fillStyle = darkPal[Math.floor(rnd() * darkPal.length)];
          g.beginPath(); g.ellipse(bx, by, rx, ry, rnd() * 3.14, 0, Math.PI * 2); g.fill();
        }
        // 2. Translucent mid-tone autumn maple/oak leaf clusters leaving delicate sky gaps near crown edges
        for (let k = 0; k < Math.floor(count * 0.58); k++) {
          const ang = rnd() * Math.PI * 2;
          const dist = Math.pow(rnd(), 0.68);
          // Organic scalloped lobe modulation so canopy edges break naturally into boughs, not ellipses
          const lobe = 0.78 + 0.30 * Math.sin(ang * 5.0 + cx * 0.03) + 0.16 * Math.cos(ang * 3.0);
          const bx = cx + Math.cos(ang) * spanX * dist * lobe;
          const by = cy + Math.sin(ang) * spanY * dist * lobe * 0.88;
          const rx = (1.6 + rnd() * 4.2) * sz;
          const ry = (1.1 + rnd() * 3.1) * sz;
          g.fillStyle = midPal[Math.floor(rnd() * midPal.length)];
          g.beginPath(); g.ellipse(bx, by, rx, ry, rnd() * 3.14, 0, Math.PI * 2); g.fill();
        }
        // 3. Backlit sunrise leaf tips catching warm low-angle October light
        for (let k = 0; k < Math.floor(count * 0.36); k++) {
          const ang = rnd() * Math.PI * 2;
          const dist = 0.22 + 0.82 * Math.pow(rnd(), 0.62);
          const lobe = 0.80 + 0.28 * Math.sin(ang * 5.0 + cx * 0.03);
          const bx = cx + Math.cos(ang) * spanX * dist * lobe - spanX * 0.07;
          const by = cy + Math.sin(ang) * spanY * dist * lobe * 0.82 - spanY * 0.12;
          const rx = (1.3 + rnd() * 3.2) * sz;
          const ry = (0.9 + rnd() * 2.4) * sz;
          g.fillStyle = litPal[Math.floor(rnd() * litPal.length)];
          g.beginPath(); g.ellipse(bx, by, rx, ry, rnd() * 3.14, 0, Math.PI * 2); g.fill();
        }
        // 4. Photographic out-of-focus sunlit bokeh discs glowing softly through open canopy leaf gaps
        if (addBokeh) {
          const nBokeh = Math.max(8, Math.floor(count * 0.045));
          for (let bk = 0; bk < nBokeh; bk++) {
            const ang = rnd() * Math.PI * 2;
            const dist = 0.35 + 0.72 * rnd();
            const bx = cx + Math.cos(ang) * spanX * dist - spanX * 0.05;
            const by = cy + Math.sin(ang) * spanY * dist * 0.80 - spanY * 0.08;
            const br = (3.0 + rnd() * 6.5) * sz;
            const bGrad = g.createRadialGradient(bx, by, br * 0.15, bx, by, br);
            bGrad.addColorStop(0.0, "rgba(255,234,178,0.34)");
            bGrad.addColorStop(0.72, "rgba(255,212,138,0.22)");
            bGrad.addColorStop(1.0, "rgba(255,200,120,0.0)");
            g.fillStyle = bGrad;
            g.beginPath(); g.ellipse(bx, by, br, br, 0, 0, Math.PI * 2); g.fill();
          }
        }
      }

      // Helper: heavily softened background Michigan white-pine / spruce silhouette.
      function drawFeatheredPine(cx, topY, baseY, halfW, darkCol, midCol, litCol) {
        g.fillStyle = "rgba(42,36,30,0.82)";
        g.fillRect(cx - 2.5, topY + 24, 5, baseY - topY - 24);
        const rows = 28;
        for (let r = 0; r < rows; r++) {
          const t = r / rows;
          const py = topY + (baseY - topY) * t;
          const spread = halfW * (0.14 + 0.88 * Math.pow(t, 0.78));
          const tufts = 6 + Math.floor(t * 11);
          for (let j = 0; j < tufts; j++) {
            const u = (j / Math.max(1, tufts - 1)) * 2 - 1;
            const bx = cx + u * spread + (rnd() - 0.5) * 9;
            const by = py + Math.abs(u) * 5 + (rnd() - 0.5) * 6;
            const rx = 4 + rnd() * 9;
            const ry = 2.4 + rnd() * 4.5;
            g.fillStyle = u < -0.15 && rnd() < 0.4 ? litCol : (rnd() < 0.55 ? darkCol : midCol);
            g.beginPath(); g.ellipse(bx, by, rx, ry, u * 0.25, 0, Math.PI * 2); g.fill();
          }
        }
      }

      // Helper: softly out-of-focus suburban Michigan clapboard/shingle neighboring house (photographic DoF).
      function drawMichiganHouse(x0, wHouse, eaveY, peakY, wallCol, sidingDark, roofCol, trimCol, chimneyFrac) {
        const x1 = x0 + wHouse;
        const midX = x0 + wHouse * 0.5;
        const baseY = H * 0.62;
        // Weathered red-brown Michigan brick chimney
        const chW = Math.max(10, Math.round(wHouse * 0.075));
        const chX = x0 + Math.round(wHouse * chimneyFrac);
        const chTop = peakY - Math.round((eaveY - peakY) * 0.16);
        g.fillStyle = "#67453a";
        g.fillRect(chX, chTop, chW, eaveY - chTop + 14);
        for (let by = chTop + 2; by < eaveY; by += 3) {
          g.fillStyle = by % 6 === 0 ? "rgba(156,108,88,0.28)" : "rgba(44,28,22,0.24)";
          g.fillRect(chX, by, chW, 1.5);
        }
        g.fillStyle = "#aca59c";
        g.fillRect(chX - 2, chTop - 3, chW + 4, 3.5);

        // Weathered horizontal clapboard siding with moisture shading, lap shadows, and morning sun falloff
        const wallGrad = g.createLinearGradient(x0, eaveY, x1, baseY);
        wallGrad.addColorStop(0.0, wallCol);
        wallGrad.addColorStop(0.55, sidingDark);
        wallGrad.addColorStop(1.0, "#7f7b72");
        g.fillStyle = wallGrad;
        g.fillRect(x0, eaveY, wHouse, baseY - eaveY);
        for (let sy = eaveY + 3.5; sy < baseY; sy += 3.5) {
          g.fillStyle = "rgba(42,44,46,0.22)";
          g.fillRect(x0, sy, wHouse, 1.0);
          g.fillStyle = "rgba(232,226,216,0.10)";
          g.fillRect(x0, sy + 1.0, wHouse, 0.8);
        }
        // Deep soffit overhang shadow under the eaves
        const eaveSh = g.createLinearGradient(x0, eaveY, x0, eaveY + 18);
        eaveSh.addColorStop(0.0, "rgba(24,28,32,0.56)");
        eaveSh.addColorStop(1.0, "rgba(24,28,32,0)");
        g.fillStyle = eaveSh;
        g.fillRect(x0, eaveY, wHouse, 18);
        // Subtle weathered downspout & corner trim
        g.fillStyle = trimCol;
        g.fillRect(x0, eaveY, 3.5, baseY - eaveY);
        g.fillRect(x1 - 3.5, eaveY, 3.5, baseY - eaveY);

        // Weathered architectural asphalt-shingle roof with irregular tab mottle & morning dew sheen
        const roofGrad = g.createLinearGradient(x0, peakY, x1, eaveY);
        roofGrad.addColorStop(0.0, "#4e5157");
        roofGrad.addColorStop(0.45, roofCol);
        roofGrad.addColorStop(1.0, "#2f3237");
        g.fillStyle = roofGrad;
        g.beginPath();
        g.moveTo(x0 - 10, eaveY + 3);
        g.lineTo(midX, peakY - 3);
        g.lineTo(x1 + 10, eaveY + 3);
        g.closePath();
        g.fill();
        for (let ry = peakY + 3; ry < eaveY; ry += 3.5) {
          const frac = (ry - peakY) / Math.max(1, eaveY - peakY);
          const halfSpan = (wHouse * 0.5 + 8) * frac;
          g.fillStyle = ry % 7 < 3.5 ? "rgba(20,22,26,0.26)" : "rgba(164,168,174,0.12)";
          g.fillRect(midX - halfSpan, ry, halfSpan * 2, 1.2);
        }
        g.fillStyle = "rgba(232,202,166,0.16)";
        g.beginPath();
        g.moveTo(x0 - 8, eaveY + 2);
        g.lineTo(midX, peakY - 1);
        g.lineTo(midX, eaveY + 2);
        g.closePath();
        g.fill();
        // Gutter fascia strip
        g.fillStyle = trimCol;
        g.fillRect(x0 - 10, eaveY + 1, wHouse + 20, 3.0);

        // Soft recessed double-hung windows with dark sky-reflecting panes & faint warm kitchen interior light
        const winW = Math.round(wHouse * 0.135);
        const winH = Math.round((baseY - eaveY) * 0.32);
        const winY = eaveY + Math.round((baseY - eaveY) * 0.18);
        const shutW = Math.max(3.5, Math.round(winW * 0.28));
        [0.21, 0.64].forEach(function (wf, wi) {
          const wx = x0 + Math.round(wHouse * wf);
          g.fillStyle = "#36403c";
          g.fillRect(wx - shutW - 2, winY, shutW, winH);
          g.fillRect(wx + winW + 2, winY, shutW, winH);
          g.fillStyle = trimCol;
          g.fillRect(wx - 1.5, winY - 1.5, winW + 3, winH + 3);
          g.fillStyle = wi === 0 ? "#242c34" : "#3a352c";
          g.fillRect(wx, winY, winW, winH);
          g.fillStyle = wi === 0 ? "rgba(182,198,214,0.24)" : "rgba(240,198,136,0.28)";
          g.fillRect(wx + 1, winY + 1, winW - 2, Math.round(winH * 0.46));
          g.fillStyle = trimCol;
          g.fillRect(wx, winY + Math.round(winH * 0.48), winW, 1.6);
          g.fillRect(wx + Math.round(winW * 0.48), winY, 1.4, winH);
        });
      }

      // 2. Distant hazy October ridge & heavily defocused background conifers (true photographic optical depth).
      setBlur(7.5);
      g.fillStyle = "#6c7378";
      g.beginPath(); g.moveTo(0, H); g.lineTo(0, H * 0.545);
      for (let x = 0; x <= W; x += 22) {
        const ry = H * 0.520 + Math.sin(x * 0.009) * 12 + Math.cos(x * 0.023) * 8 + (rnd() - 0.5) * 9;
        g.lineTo(x, ry);
      }
      g.lineTo(W, H); g.fill();
      for (let fi = 0; fi < 24; fi++) {
        const fx = 36 + fi * 88 + (rnd() - 0.5) * 34;
        const fy = H * (0.488 + (rnd() - 0.5) * 0.030);
        drawPainterlyCanopy(fx, fy, 50 + rnd() * 24, 26 + rnd() * 14,
          ["rgba(86,70,58,0.52)", "rgba(76,72,66,0.48)"],
          ["rgba(134,98,70,0.46)", "rgba(142,110,76,0.44)", "rgba(112,104,88,0.42)"],
          ["rgba(192,150,104,0.40)", "rgba(206,172,120,0.36)"], 68, 0.95, false);
      }
      drawFeatheredPine(W * 0.352, H * 0.378, H * 0.585, 28, "rgba(38,52,44,0.72)", "rgba(54,68,58,0.68)", "rgba(78,92,72,0.58)");
      drawFeatheredPine(W * 0.495, H * 0.402, H * 0.585, 25, "rgba(42,56,48,0.68)", "rgba(58,74,62,0.64)", "rgba(86,98,78,0.54)");
      drawFeatheredPine(W * 0.665, H * 0.374, H * 0.585, 30, "rgba(38,52,44,0.72)", "rgba(54,68,58,0.68)", "rgba(78,92,72,0.58)");

      // 3. Soft-focus neighboring Michigan suburban houses behind morning mist (realistic f/2.8 camera bokeh!).
      setBlur(4.8);
      drawMichiganHouse(W * 0.17, 168, H * 0.506, H * 0.452, "#aba69b", "#8d887e", "#3a3d44", "#cbc8c0", 0.24);
      drawMichiganHouse(W * 0.406, 154, H * 0.512, H * 0.460, "#b4aea3", "#969085", "#383b42", "#d0cdc5", 0.72);
      drawMichiganHouse(W * 0.71, 174, H * 0.508, H * 0.452, "#a2a8a1", "#858b85", "#3c3f46", "#c8c6be", 0.28);

      // Luminous October morning mist haze veiling the neighbor houses & far trees into photographic depth.
      setBlur(0);
      const mist = g.createLinearGradient(0, H * 0.38, 0, H * 0.61);
      mist.addColorStop(0.0, "rgba(232,212,188,0.0)");
      mist.addColorStop(0.55, "rgba(236,208,176,0.34)");
      mist.addColorStop(0.84, "rgba(232,204,174,0.22)");
      mist.addColorStop(1.0, "rgba(226,198,168,0.06)");
      g.fillStyle = mist; g.fillRect(0, H * 0.38, W, H * 0.23);

      // 4. Midground Michigan October sugar maples & golden oaks: dark gnarled bark limbs, fine twigs,
      //    translucent painterly leaf stipple with sky gaps, and backlit sunrise bokeh circles!
      setBlur(2.4);
      const mapleDark = ["rgba(74,34,18,0.72)", "rgba(88,46,22,0.68)", "rgba(66,40,24,0.66)", "rgba(62,50,28,0.64)"];
      const mapleMid = ["rgba(156,74,30,0.62)", "rgba(176,98,36,0.58)", "rgba(134,54,24,0.60)", "rgba(166,114,42,0.56)", "rgba(104,84,38,0.58)"];
      const mapleLit = ["rgba(222,154,60,0.58)", "rgba(240,184,84,0.54)", "rgba(208,118,46,0.56)", "rgba(248,202,104,0.50)"];
      const oakDark = ["rgba(68,52,28,0.70)", "rgba(56,60,34,0.66)", "rgba(82,48,26,0.66)"];
      const oakMid = ["rgba(138,102,40,0.60)", "rgba(116,96,40,0.58)", "rgba(158,120,48,0.56)", "rgba(92,88,44,0.56)"];
      const oakLit = ["rgba(206,164,70,0.56)", "rgba(224,186,92,0.52)", "rgba(188,136,56,0.54)"];

      function drawYardTree(tx, trunkTopY, trunkBaseY, trunkW, limbs, crowns) {
        // Organic furrowed bark trunk with subtle taper & warm sunrise rim
        const tGrad = g.createLinearGradient(tx - trunkW * 0.6, trunkTopY, tx + trunkW * 0.6, trunkTopY);
        tGrad.addColorStop(0.0, "#624b36");
        tGrad.addColorStop(0.32, "#352920");
        tGrad.addColorStop(1.0, "#1f1813");
        g.fillStyle = tGrad;
        g.beginPath();
        g.moveTo(tx - trunkW * 0.56, trunkBaseY);
        g.lineTo(tx - trunkW * 0.34, trunkTopY);
        g.lineTo(tx + trunkW * 0.34, trunkTopY);
        g.lineTo(tx + trunkW * 0.56, trunkBaseY);
        g.closePath();
        g.fill();
        // Gnarled primary branches & tapering secondary twigs
        limbs.forEach(function (b) {
          g.fillStyle = "rgba(42,33,26,0.88)";
          g.beginPath();
          g.moveTo(tx + b[0], b[1]);
          g.lineTo(tx + b[2], b[3]);
          g.lineTo(tx + b[2], b[3] + b[4]);
          g.lineTo(tx + b[0], b[1] + b[4] * 1.55);
          g.closePath();
          g.fill();
        });
        crowns.forEach(function (cs) {
          drawPainterlyCanopy(cs[0], cs[1], cs[2], cs[3], cs[4], cs[5], cs[6], cs[7], cs[8], true);
        });
      }

      // Hero right-pane October sugar maple: layered painterly russet/amber/gold boughs with airy sky pockets & bokeh.
      drawYardTree(W * 0.584, H * 0.448, H * 0.588, 15,
        [
          [-2, H * 0.502, -74, H * 0.446, 4.2], [2, H * 0.492, 66, H * 0.436, 4.2],
          [-4, H * 0.470, -48, H * 0.408, 3.2], [3, H * 0.464, 48, H * 0.400, 3.2],
          [-28, H * 0.468, -90, H * 0.466, 2.2], [26, H * 0.460, 86, H * 0.456, 2.2],
        ],
        [
          [W * 0.580, H * 0.438, 118, 66, mapleDark, mapleMid, mapleLit, 560, 0.88],
          [W * 0.524, H * 0.470, 72, 44, oakDark, oakMid, oakLit, 320, 0.82],
          [W * 0.626, H * 0.462, 82, 50, mapleDark, mapleMid, mapleLit, 360, 0.86],
        ]);
      // Left backyard golden-russet oak framing left pane softly while keeping misty neighbor gable & sunrise visible.
      drawYardTree(W * 0.336, H * 0.444, H * 0.588, 14,
        [
          [2, H * 0.496, 66, H * 0.440, 3.8], [-2, H * 0.476, -60, H * 0.420, 3.8],
          [18, H * 0.466, 78, H * 0.458, 2.2],
        ],
        [
          [W * 0.332, H * 0.436, 108, 60, mapleDark, mapleMid, mapleLit, 460, 0.86],
          [W * 0.376, H * 0.468, 56, 36, oakDark, oakMid, oakLit, 240, 0.78],
        ]);
      // Continuous bleed-margin autumn trees left & right so zero border edge can ever show at steep angles.
      drawYardTree(W * 0.115, H * 0.442, H * 0.588, 16, [],
        [[W * 0.115, H * 0.440, 150, 78, mapleDark, mapleMid, mapleLit, 340, 1.0]]);
      drawYardTree(W * 0.855, H * 0.442, H * 0.588, 16, [],
        [[W * 0.855, H * 0.440, 152, 80, oakDark, oakMid, oakLit, 340, 1.0]]);

      // 5. Weathered silver-cedar Michigan backyard privacy fence: photographic soft-focus wood grain, moss & dew patina.
      setBlur(1.7);
      const fenceTop = Math.round(H * 0.556);
      const fenceBot = Math.round(H * 0.618);
      const fenceH = fenceBot - fenceTop;
      g.fillStyle = "#1e1a15";
      g.fillRect(0, fenceTop + 2, W, fenceH);
      const picketW = 12;
      for (let fx = 0; fx < W; fx += picketW + 2) {
        const dh = Math.round((rnd() - 0.5) * 4.5);
        const tone = 0.72 + rnd() * 0.34;
        const silverShift = rnd() < 0.35 ? 10 : 0; // sun-bleached silvered cedar boards mixed with warmer damp planks
        const warmShift = (rnd() - 0.42) * 16;
        const rC = Math.min(196, Math.round(104 * tone + warmShift + silverShift * 0.5));
        const gC = Math.min(186, Math.round(93 * tone + warmShift * 0.55 + silverShift * 0.55));
        const bC = Math.min(176, Math.round(81 * tone + silverShift * 0.75));
        const pGrad = g.createLinearGradient(fx, fenceTop + dh, fx, fenceBot);
        pGrad.addColorStop(0.0, "rgb(" + rC + "," + gC + "," + bC + ")");
        pGrad.addColorStop(0.58, "rgb(" + Math.round(rC * 0.88) + "," + Math.round(gC * 0.86) + "," + Math.round(bC * 0.82) + ")");
        pGrad.addColorStop(0.86, "rgb(" + Math.round(rC * 0.68) + "," + Math.round(gC * 0.70) + "," + Math.round(bC * 0.60) + ")");
        // Damp mossy olive-brown moisture wicking along bottom near dewy lawn
        pGrad.addColorStop(1.0, "rgb(" + Math.round(rC * 0.48) + "," + Math.round(gC * 0.54) + "," + Math.round(bC * 0.40) + ")");
        g.fillStyle = pGrad;
        g.fillRect(fx, fenceTop + dh, picketW, fenceH - dh);
        // Grazing warm sunrise highlight on left plank bevel
        g.fillStyle = "rgba(238,208,162,0.18)";
        g.fillRect(fx, fenceTop + dh, 1.4, fenceH - dh);
        // Organic vertical cedar wood-grain fibers & subtle knot/moisture variation
        for (let gs = 0; gs < 5; gs++) {
          const gx = fx + 1.5 + gs * 2.1 + (rnd() - 0.5) * 0.8;
          g.fillStyle = gs % 2 === 0 ? "rgba(38,30,22,0.19)" : "rgba(182,172,158,0.12)";
          g.fillRect(gx, fenceTop + dh + 1, 0.9 + rnd() * 0.7, fenceH - dh - 2);
        }
        if (rnd() < 0.24) {
          g.fillStyle = "rgba(44,32,22,0.34)";
          g.beginPath(); g.ellipse(fx + 3 + rnd() * 6, fenceTop + 10 + rnd() * (fenceH - 18), 1.6 + rnd() * 1.4, 3.0 + rnd() * 2.5, 0, 0, Math.PI * 2); g.fill();
        }
        // Faint mossy damp patch near plank bottom
        if (rnd() < 0.42) {
          g.fillStyle = "rgba(56,70,40,0.28)";
          g.beginPath(); g.ellipse(fx + 6, fenceBot - 4 - rnd() * 8, 4.5 + rnd() * 3.5, 3.0 + rnd() * 5.0, 0, 0, Math.PI * 2); g.fill();
        }
      }
      // Subtle horizontal backing rail shadow & rusted nail streak bands
      g.fillStyle = "rgba(48,38,30,0.44)";
      g.fillRect(0, fenceTop + Math.round(fenceH * 0.22), W, 4.0);
      g.fillRect(0, fenceTop + Math.round(fenceH * 0.76), W, 4.0);
      for (let postX = 92; postX < W; postX += 210) {
        g.fillStyle = "#4a3e33";
        g.fillRect(postX, fenceTop - 5, 13, fenceH + 5);
        g.fillStyle = "#766656";
        g.fillRect(postX - 1.5, fenceTop - 9, 16, 4.0);
      }
      // Soft diagonal dappled morning canopy shadow falling across the cedar fence planks
      setBlur(8);
      for (let sh = 0; sh < 18; sh++) {
        const sx = W * (0.28 + rnd() * 0.46);
        const sy = fenceTop + rnd() * fenceH;
        g.fillStyle = "rgba(32,28,24,0.22)";
        g.beginPath(); g.ellipse(sx, sy, 24 + rnd() * 48, 8 + rnd() * 14, -0.22, 0, Math.PI * 2); g.fill();
      }

      // 6. Softly defocused dewy October Michigan backyard lawn & fallen autumn leaves along bottom margin.
      setBlur(2.2);
      const lawn = g.createLinearGradient(0, fenceBot - 2, 0, H);
      lawn.addColorStop(0.00, "#3b4728");
      lawn.addColorStop(0.14, "#485631");
      lawn.addColorStop(0.48, "#394526");
      lawn.addColorStop(1.00, "#262f1b");
      g.fillStyle = lawn; g.fillRect(0, fenceBot - 2, W, H - fenceBot + 2);
      const fShadow = g.createLinearGradient(0, fenceBot - 3, 0, fenceBot + 24);
      fShadow.addColorStop(0.0, "rgba(22,26,16,0.55)");
      fShadow.addColorStop(1.0, "rgba(22,26,16,0)");
      g.fillStyle = fShadow; g.fillRect(0, fenceBot - 3, W, 26);
      for (let gi = 0; gi < 110; gi++) {
        const gx = rnd() * W;
        const gy = fenceBot + 4 + rnd() * (H - fenceBot - 14);
        g.fillStyle = rnd() < 0.5 ? "rgba(168,182,126,0.12)" : "rgba(32,40,20,0.18)";
        g.beginPath(); g.ellipse(gx, gy, 28 + rnd() * 75, 3 + rnd() * 9, 0, 0, Math.PI * 2); g.fill();
      }
      const fallenCols = ["#a46424", "#8a3e20", "#b68534", "#6b4c26", "#965424"];
      for (let li = 0; li < 480; li++) {
        const lx = rnd() * W;
        const ly = fenceBot + 2 + Math.pow(rnd(), 1.35) * (H - fenceBot - 10);
        g.fillStyle = fallenCols[Math.floor(rnd() * fallenCols.length)];
        g.beginPath(); g.ellipse(lx, ly, 2.2 + rnd() * 3.4, 1.0 + rnd() * 1.6, (rnd() - 0.5) * 0.9, 0, Math.PI * 2); g.fill();
      }

      // 7. Soft warm sunrise atmospheric bloom & subtle 35mm organic air grain across the window view.
      setBlur(0);
      const filmGlow = g.createRadialGradient(W * 0.44, H * 0.49, 24, W * 0.44, H * 0.49, W * 0.38);
      filmGlow.addColorStop(0.0, "rgba(255,222,168,0.18)");
      filmGlow.addColorStop(0.55, "rgba(244,198,142,0.07)");
      filmGlow.addColorStop(1.0, "rgba(244,198,142,0)");
      g.fillStyle = filmGlow; g.fillRect(0, 0, W, H);
      for (let gr = 0; gr < 1400; gr++) {
        const gx = W * (0.24 + rnd() * 0.52);
        const gy = H * (0.30 + rnd() * 0.36);
        g.fillStyle = rnd() < 0.5 ? "rgba(255,244,224,0.032)" : "rgba(28,24,20,0.028)";
        g.fillRect(gx, gy, 2, 2);
      }

      const t = new THREE.CanvasTexture(cv);
      if (THREE.SRGBColorSpace) t.colorSpace = THREE.SRGBColorSpace;
      return t;
    }

    function paintNight() {
      const cv = document.createElement("canvas");
      const W = 1024, H = 512;
      cv.width = W; cv.height = H;
      const g = cv.getContext("2d");
      let seed = 9187;
      function rnd() { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }

      // Deep Michigan autumn midnight-indigo sky gradient with soft low horizon haze (never a flat navy rectangle).
      const sky = g.createLinearGradient(0, 0, 0, H);
      sky.addColorStop(0.00, "#050a15");
      sky.addColorStop(0.32, "#0a1527");
      sky.addColorStop(0.56, "#132238");
      sky.addColorStop(0.72, "#1b293b");
      sky.addColorStop(1.00, "#090e14");
      g.fillStyle = sky; g.fillRect(0, 0, W, H);

      // Subtle atmospheric moonlight diffusion + thin autumn stratus wisps across the upper sky.
      const moon = g.createRadialGradient(W * 0.42, H * 0.34, 8, W * 0.42, H * 0.34, 260);
      moon.addColorStop(0.00, "rgba(150,182,220,0.22)");
      moon.addColorStop(0.45, "rgba(88,122,168,0.10)");
      moon.addColorStop(1.00, "rgba(88,122,168,0)");
      g.fillStyle = moon; g.fillRect(0, 0, W, H * 0.72);

      for (let ci = 0; ci < 12; ci++) {
        const cx = 60 + ci * 86 + (rnd() - 0.5) * 50;
        const cy = 95 + rnd() * 145;
        const rx = 80 + rnd() * 95;
        const ry = 8 + rnd() * 15;
        const cloud = g.createRadialGradient(cx, cy, 3, cx, cy, rx);
        cloud.addColorStop(0.0, "rgba(62,88,124,0.11)");
        cloud.addColorStop(0.6, "rgba(42,64,96,0.05)");
        cloud.addColorStop(1.0, "rgba(42,64,96,0)");
        g.fillStyle = cloud;
        g.beginPath(); g.ellipse(cx, cy, rx, ry, (rnd() - 0.5) * 0.08, 0, Math.PI * 2); g.fill();
      }

      // Faint autumn stars scattered in the upper deep-indigo sky.
      for (let si = 0; si < 52; si++) {
        const sx = 20 + rnd() * (W - 40);
        const sy = 16 + rnd() * 220;
        const sr = 0.6 + rnd() * 1.0;
        g.fillStyle = "rgba(205,222,245," + (0.14 + rnd() * 0.30).toFixed(2) + ")";
        g.beginPath(); g.ellipse(sx, sy, sr, sr, 0, 0, Math.PI * 2); g.fill();
      }

      function drawTreeCrown(cx, cy, spanX, spanY, color, clusters) {
        g.fillStyle = color;
        for (let k = 0; k < clusters; k++) {
          const ang = (k / clusters) * Math.PI * 2 + rnd() * 0.6;
          const dist = Math.pow(rnd(), 0.72);
          const bx = cx + Math.cos(ang) * spanX * dist;
          const by = cy + Math.sin(ang) * spanY * dist * 0.85;
          const rx = (7 + rnd() * 16) * (1.15 - 0.45 * dist);
          const ry = (6 + rnd() * 13) * (1.15 - 0.45 * dist);
          g.beginPath(); g.ellipse(bx, by, rx, ry, (rnd() - 0.5) * 0.6, 0, Math.PI * 2); g.fill();
        }
      }
      function drawPine(cx, topY, baseY, halfW, color) {
        g.fillStyle = color;
        const tiers = 7;
        for (let ti = 0; ti < tiers; ti++) {
          const t0 = ti / tiers, t1 = (ti + 1.35) / tiers;
          const y0 = topY + (baseY - topY) * t0;
          const y1 = topY + (baseY - topY) * Math.min(1, t1);
          const w1 = halfW * (0.28 + 0.72 * t1) * (0.90 + rnd() * 0.20);
          g.beginPath(); g.moveTo(cx, y0); g.lineTo(cx - w1, y1); g.lineTo(cx + w1, y1); g.fill();
        }
      }

      // Far misty autumn treeline ridge matching the dawn horizon band.
      g.fillStyle = "#0b1320";
      g.beginPath(); g.moveTo(0, H); g.lineTo(0, H * 0.53);
      for (let x = 0; x <= W; x += 24) {
        const ridge = H * 0.525 + Math.sin(x * 0.016) * 8 + Math.cos(x * 0.036) * 6 + (rnd() - 0.5) * 7;
        g.lineTo(x, ridge);
      }
      g.lineTo(W, H); g.fill();
      drawPine(W * 0.355, H * 0.375, H * 0.585, 18, "#0a121f");
      drawPine(W * 0.495, H * 0.405, H * 0.585, 15, "#0b1320");
      drawPine(W * 0.655, H * 0.370, H * 0.585, 19, "#0a121f");

      // Distant neighbor house silhouette matching dawn position + ONE tiny warm amber porch light.
      const hx0 = W * 0.405, hw = 84, he = H * 0.508, hp = H * 0.452;
      g.fillStyle = "#070c14";
      g.beginPath();
      g.moveTo(hx0 - 5, he); g.lineTo(hx0 + hw * 0.5, hp); g.lineTo(hx0 + hw + 5, he);
      g.lineTo(hx0 + hw, H * 0.62); g.lineTo(hx0, H * 0.62); g.fill();
      g.fillRect(hx0 + hw * 0.72, hp - 6, 7, 22);
      const px = hx0 + hw * 0.34, py = he + 18;
      const porchHalo = g.createRadialGradient(px, py, 1, px, py, 28);
      porchHalo.addColorStop(0.00, "rgba(255,188,92,0.72)");
      porchHalo.addColorStop(0.28, "rgba(246,152,56,0.30)");
      porchHalo.addColorStop(0.65, "rgba(205,112,38,0.08)");
      porchHalo.addColorStop(1.00, "rgba(205,112,38,0)");
      g.fillStyle = porchHalo; g.fillRect(px - 30, py - 30, 60, 60);
      g.fillStyle = "#ffebb8";
      g.beginPath(); g.ellipse(px, py, 2.2, 2.5, 0, 0, Math.PI * 2); g.fill();

      // Nearer Michigan backyard autumn maple/oak silhouettes matching dawn layout.
      g.fillStyle = "#05080f";
      g.fillRect(W * 0.578 - 4, H * 0.445, 9, H * 0.15);
      g.fillRect(W * 0.342 - 4, H * 0.440, 8, H * 0.15);
      drawTreeCrown(W * 0.575, H * 0.442, 62, 36, "#05080f", 34);
      drawTreeCrown(W * 0.525, H * 0.472, 38, 24, "#060a12", 22);
      drawTreeCrown(W * 0.335, H * 0.438, 56, 34, "#05080f", 30);
      drawTreeCrown(W * 0.115, H * 0.440, 74, 42, "#05080f", 26);
      drawTreeCrown(W * 0.855, H * 0.440, 74, 42, "#05080f", 26);

      // Low backyard wood privacy fence + dark lawn across full width.
      const fTop = Math.round(H * 0.556);
      g.fillStyle = "#05070c";
      for (let fx = 0; fx < W; fx += 8) {
        const fh = H - fTop + Math.floor((rnd() - 0.5) * 3);
        g.fillRect(fx, H - fh, 7, fh);
      }

      const t = new THREE.CanvasTexture(cv);
      if (THREE.SRGBColorSpace) t.colorSpace = THREE.SRGBColorSpace;
      return t;
    }
    const nightTex = paintNight();
    const dayTex = paintDawn();
    const mat = new THREE.MeshBasicMaterial({ name: "garage_window_exterior", map: dayTex, fog: false, side: THREE.DoubleSide });
    mat.userData.act1NoDim = true;
    if (backdrop) {
      backdrop.visible = false;
      backdrop.userData.skipLightmap = true;
    }
    const geo = new THREE.PlaneGeometry(w, h);
    const mesh = new THREE.Mesh(geo, mat);
    mesh.name = "garage_window_exterior";
    // Place 1.45 m outside the glass with 8.5x width/height bleed so zero edge or sky void can ever show at any angle.
    mesh.position.copy(c).addScaledVector(outward, 1.45);
    mesh.position.y = c.y + 0.14;
    mesh.lookAt(c.x, mesh.position.y, c.z);
    mesh.castShadow = false;
    mesh.receiveShadow = false;
    mesh.userData.skipLightmap = true;
    glass.parent.attach(mesh);
    const localBasePos = mesh.position.clone();
    let isDawnState = false;
    return {
      mesh: mesh,
      setTime: function (isMorning) {
        isDawnState = !!isMorning;
        mat.map = isDawnState ? dayTex : nightTex;
        // Calibrated for GARAGE_EXPOSURE.morning (2.8) so the October Michigan dawn backyard reads crisp, sunlit,
        // and natural without blowing out to white, while night reads as a subtle moonlit sky.
        if (isDawnState) mat.color.setRGB(1.06, 0.98, 0.88);
        else mat.color.setRGB(0.46, 0.44, 0.48);
        if (!isDawnState) mesh.position.copy(localBasePos);
        mat.needsUpdate = true;
      },
      update: function (elapsed, isMorning) {
        if (!isMorning) return;
        // Gentle cold-morning leaf-breeze sway & soft foliage-filtered sunlight shimmer outside the west window.
        const t = elapsed || 0;
        const swayZ = Math.sin(t * 0.72) * 0.016 + Math.sin(t * 1.63 + 1.1) * 0.006;
        const swayY = Math.sin(t * 0.54 + 0.6) * 0.005;
        mesh.position.set(localBasePos.x, localBasePos.y + swayY, localBasePos.z + swayZ);
        const shimmer = 1.0 + 0.022 * Math.sin(t * 1.18) + 0.011 * Math.sin(t * 2.41 + 0.9);
        mat.color.setRGB(1.06 * shimmer, 0.98 * shimmer, 0.88 * shimmer);
      },
      dispose: function () {
        if (mesh.parent) mesh.parent.remove(mesh);
        geo.dispose();
        mat.dispose();
        dayTex.dispose();
        nightTex.dispose();
        if (glassCondTex && typeof glassCondTex.dispose === "function") glassCondTex.dispose();
      }
    };
  }

  // Soft moving dappled sunlight caustics cast across the concrete floor from morning trees outside the west window.
  // Raster-only (ptIgnore), hidden at night, and cleanly disposed via dispose().
  function createWindowSunDapple(THREE) {
    if (!THREE || typeof THREE.PlaneGeometry !== "function" || typeof THREE.ShaderMaterial !== "function" ||
        typeof THREE.Mesh !== "function" || typeof THREE.Color !== "function") {
      return null;
    }
    const geo = new THREE.PlaneGeometry(3.4, 2.3);
    geo.rotateX(-Math.PI / 2);
    const mat = new THREE.ShaderMaterial({
      name: "window_sun_dapple_mat",
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      polygonOffset: true,
      polygonOffsetFactor: -1,
      polygonOffsetUnits: -1,
      uniforms: {
        uTime: { value: 0 },
        uOpacity: { value: 0.0 },
        uColor: { value: new THREE.Color(0xffc978) }
      },
      vertexShader: [
        "varying vec2 vUv;",
        "void main() {",
        "  vUv = uv;",
        "  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);",
        "}"
      ].join("\n"),
      fragmentShader: [
        "uniform float uTime;",
        "uniform float uOpacity;",
        "uniform vec3 uColor;",
        "varying vec2 vUv;",
        "float dapHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }",
        "float dapNoise(vec2 p) {",
        "  vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);",
        "  return mix(mix(dapHash(i), dapHash(i + vec2(1.0, 0.0)), f.x), mix(dapHash(i + vec2(0.0, 1.0)), dapHash(i + vec2(1.0, 1.0)), f.x), f.y);",
        "}",
        "void main() {",
        "  vec2 edge = smoothstep(0.0, 0.22, vUv) * smoothstep(0.0, 0.22, 1.0 - vUv);",
        "  float mask = edge.x * edge.y;",
        "  vec2 drift = vec2(sin(uTime * 0.52) * 0.14 + uTime * 0.012, cos(uTime * 0.44) * 0.12);",
        "  float n1 = dapNoise(vUv * vec2(7.5, 5.5) + drift);",
        "  float n2 = dapNoise(vUv * vec2(15.0, 11.0) - drift * 0.7 + vec2(3.1, 7.4));",
        "  float leaves = smoothstep(0.38, 0.78, n1 * 0.65 + n2 * 0.35);",
        "  gl_FragColor = vec4(uColor, leaves * mask * uOpacity);",
        "}"
      ].join("\n")
    });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.name = "window_sun_dapple";
    mesh.position.set(0.35, 0.004, 0.55);
    mesh.visible = false;
    mesh.castShadow = false;
    mesh.receiveShadow = false;
    mesh.renderOrder = 2;
    mesh.userData = { ptIgnore: true, skipLightmap: true };
    return {
      object: mesh,
      setTime: function (isMorning) {
        mesh.visible = !!isMorning;
        mat.uniforms.uOpacity.value = isMorning ? 0.075 : 0.0;
      },
      update: function (elapsed, isMorning) {
        mat.uniforms.uTime.value = elapsed || 0;
        mesh.visible = !!isMorning;
        mat.uniforms.uOpacity.value = isMorning ? 0.075 : 0.0;
      },
      dispose: function () {
        geo.dispose();
        mat.dispose();
      }
    };
  }

  // Precomputed organic clustered condensation + 5 vertical gravity trickle trails inside the dyno borosilicate
  // sight glass headspace (breaks up the correlated golden-ratio helix diagonal and strictly clamps below the
  // borosilicate top rim y=0.141 m so zero droplets ever float onto the aluminum manifold cap). Zero allocations.
  const DYNO_ORGANIC_BEADS = (function () {
    const out = [];
    let seed = 7391;
    const rnd = function () { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
    // 5 vertical gravity trickle trails (4 on camera-facing +Z hemisphere, 1 on rear side), 5 beads per trail = 25
    const trailAngles = [0.62, 1.16, 1.68, 2.34, 4.18];
    for (let ti = 0; ti < trailAngles.length; ti++) {
      const baseAng = trailAngles[ti];
      const basePhase = (ti * 0.23 + 0.11) % 1.0;
      const speed = 0.014 + (ti % 3) * 0.005;
      for (let step = 0; step < 5; step++) {
        const isLead = step === 0;
        out.push({
          trail: true,
          lead: isLead,
          ang: baseAng + (isLead ? 0 : (rnd() - 0.5) * 0.024),
          phase: basePhase,
          lag: step * 0.145 + (isLead ? 0 : rnd() * 0.03),
          speed: speed,
          r: 0.0279 + rnd() * 0.0003,
          size: isLead ? (0.00112 + rnd() * 0.00032) : (0.00042 + (4 - step) * 0.00009 + rnd() * 0.00012),
          stretchY: isLead ? (1.85 + rnd() * 0.35) : (1.18 + rnd() * 0.24),
          threshold: isLead ? (0.14 + ti * 0.07) : (0.20 + step * 0.08 + ti * 0.04)
        });
      }
    }
    // 71 varied-size organic droplets grouped in 7 natural nucleation clusters across the upper headspace
    const clusters = [
      { ang: 0.42, h: 0.66, sa: 0.30, sh: 0.24 },
      { ang: 1.02, h: 0.40, sa: 0.28, sh: 0.26 },
      { ang: 1.54, h: 0.72, sa: 0.34, sh: 0.22 },
      { ang: 2.08, h: 0.34, sa: 0.32, sh: 0.24 },
      { ang: 2.66, h: 0.62, sa: 0.30, sh: 0.25 },
      { ang: 3.74, h: 0.54, sa: 0.45, sh: 0.28 },
      { ang: 5.12, h: 0.48, sa: 0.48, sh: 0.28 }
    ];
    while (out.length < 96) {
      const c = clusters[out.length % clusters.length];
      // Box-Muller-like 2-tap triangular offset for natural organic cluster density with clear glass gaps
      const da = (rnd() + rnd() - 1.0) * c.sa;
      const dh = (rnd() + rnd() - 1.0) * c.sh;
      const szPow = Math.pow(rnd(), 2.05);
      out.push({
        trail: false,
        lead: false,
        ang: (c.ang + da + Math.PI * 2) % (Math.PI * 2),
        hFrac: Math.max(0.05, Math.min(0.95, c.h + dh)),
        r: 0.0278 + rnd() * 0.00045,
        size: 0.00036 + szPow * 0.00078,
        stretchY: 1.06 + szPow * 0.36,
        threshold: 0.06 + rnd() * 0.66
      });
    }
    return out;
  })();

  function updateDynoCondensation(THREE, targetScene, elapsed, dummy) {
    if (!THREE || !targetScene || !dummy || typeof targetScene.getObjectByName !== "function") return;
    const beads = targetScene.getObjectByName("dyno_condensation_beads");
    if (!beads || !beads.isInstancedMesh || !beads.visible) return;
    const mat = beads.material;
    if (mat && !beads.userData.organicCondCalibrated) {
      if (mat.color && typeof mat.color.setHex === "function") mat.color.setHex(0xeaf5ee);
      if (typeof mat.emissiveIntensity === "number") mat.emissiveIntensity = 0.055;
      if (typeof mat.roughness === "number") mat.roughness = 0.03;
      if (typeof mat.metalness === "number") mat.metalness = 0.04;
      if (typeof mat.envMapIntensity === "number") mat.envMapIntensity = 1.85;
      mat.needsUpdate = true;
      beads.userData.organicCondCalibrated = true;
    }
    const dynoFluid = targetScene.getObjectByName("dyno_fluid");
    const fluidScaleY = dynoFluid && dynoFluid.scale && typeof dynoFluid.scale.y === "number" ? dynoFluid.scale.y : 1.0;
    // Exact borosilicate sight-glass air gap above the curved capillary meniscus and strictly below top rim y=0.141 m.
    const headMaxY = 0.1380;
    const headMinY = Math.min(headMaxY - 0.018, Math.max(0.104, 0.114 * fluidScaleY - 0.003));
    const headSpan = Math.max(0.018, headMaxY - headMinY);
    const rawOp = mat && typeof mat.opacity === "number" ? mat.opacity : 0.85;
    const factor = Math.max(0.05, Math.min(1.0, rawOp / 0.92));
    if (mat && typeof mat.opacity === "number") {
      mat.opacity = Math.min(0.76, factor * 0.78);
    }
    const count = Math.min(beads.count || 0, DYNO_ORGANIC_BEADS.length);
    const t = elapsed || 0;
    for (let i = 0; i < count; i++) {
      const b = DYNO_ORGANIC_BEADS[i];
      const grow = Math.max(0, Math.min(1, (factor - b.threshold * 0.62) / 0.38));
      if (grow <= 0.01) {
        dummy.scale.setScalar(0);
      } else {
        let hf;
        if (b.trail) {
          // Lead teardrop glides down the inner glass wall; smaller coalesced wake beads trail vertically above it.
          const leadH = 0.94 - ((t * b.speed * (0.45 + 0.55 * factor) + b.phase) % 0.88);
          hf = leadH + b.lag;
          if (hf > 0.96 || hf < 0.04) {
            dummy.scale.setScalar(0);
            dummy.updateMatrix();
            beads.setMatrixAt(i, dummy.matrix);
            continue;
          }
        } else {
          hf = b.hFrac;
        }
        const by = headMinY + hf * headSpan;
        const s = b.size * (0.45 + 0.65 * grow);
        dummy.position.set(Math.cos(b.ang) * b.r, by, Math.sin(b.ang) * b.r);
        dummy.rotation.set(0, -b.ang, 0);
        dummy.scale.set(s * 0.46, s * b.stretchY, s);
      }
      dummy.updateMatrix();
      beads.setMatrixAt(i, dummy.matrix);
    }
    beads.instanceMatrix.needsUpdate = true;
    beads.userData.organicCondApplied = true;

    // Also clamp internal vapor sheen strictly inside the borosilicate sight-glass headspace (below y=0.139 m).
    const vapor = targetScene.getObjectByName("dyno_internal_vapor_sheen");
    if (vapor && vapor.visible && beads.position) {
      vapor.position.y = beads.position.y + headMinY + headSpan * 0.5;
      if (vapor.scale) vapor.scale.set(1, headSpan / 0.068, 1);
    }
  }

  // Builds a ~4.2 mm beveled corrugated cardboard sheet BufferGeometry with 2 material groups:
  // group 0 = top/bottom kraft liner faces + 0.7 mm softened chamfer bevels, group 1 = 4 vertical cut-flute walls.
  function buildBeveledCorrugatedCardboardGeo(THREE, W, H, D, bevel) {
    const hw = W * 0.5, hd = D * 0.5, hh = H * 0.5;
    const bv = Math.min(bevel, hh * 0.42);
    const pos = [], nrm = [], uv = [];
    const idxTop = [], idxEdge = [];
    const pushV = function (x, y, z, nx, ny, nz, u, v) {
      const i = pos.length / 3;
      pos.push(x, y, z);
      nrm.push(nx, ny, nz);
      uv.push(u, v);
      return i;
    };
    const pushQuad = function (arr, a, b, c, d) {
      arr.push(a, b, c, a, c, d);
    };
    // Subtle organic floor-settle warp only near the outer perimeter (center puddle zone stays dead flat).
    const warpY = function (x, z) {
      const rx = Math.abs(x) / hw, rz = Math.abs(z) / hd;
      const r = Math.max(rx, rz);
      if (r < 0.58) return 0;
      const t = (r - 0.58) / 0.42;
      return t * t * (0.00055 * Math.sin(x * 7.5 + z * 5.2) + 0.00035 * Math.cos(z * 6.4 - x * 4.1));
    };

    // 1. Subdivided top kraft liner face (10x10)
    const nx = 10, nz = 10;
    const topGrid = [];
    const iw = hw - bv, id = hd - bv;
    for (let iz = 0; iz <= nz; iz++) {
      const v = iz / nz;
      const z = -id + v * (2 * id);
      const row = [];
      for (let ix = 0; ix <= nx; ix++) {
        const u = ix / nx;
        const x = -iw + u * (2 * iw);
        row.push(pushV(x, hh + warpY(x, z), z, 0, 1, 0, u, 1.0 - v));
      }
      topGrid.push(row);
    }
    for (let iz = 0; iz < nz; iz++) {
      for (let ix = 0; ix < nx; ix++) {
        pushQuad(idxTop, topGrid[iz][ix], topGrid[iz + 1][ix], topGrid[iz + 1][ix + 1], topGrid[iz][ix + 1]);
      }
    }

    // 2. Bottom kraft face (single flat quad)
    const b0 = pushV(-iw, -hh, -id, 0, -1, 0, 0, 1);
    const b1 = pushV( iw, -hh, -id, 0, -1, 0, 1, 1);
    const b2 = pushV( iw, -hh,  id, 0, -1, 0, 1, 0);
    const b3 = pushV(-iw, -hh,  id, 0, -1, 0, 0, 0);
    pushQuad(idxTop, b0, b1, b2, b3);

    // 3. Perimeter bevel strips (top 45-deg kraft chamfer + vertical 2.8 mm corrugated flute wall + bottom chamfer)
    const sides = [
      { ax: [1, 0], n: [0, 1], x0: -hw, z0: hd, x1: hw, z1: hd, len: W, segs: 12 },   // +Z front edge
      { ax: [0, -1], n: [1, 0], x0: hw, z0: hd, x1: hw, z1: -hd, len: D, segs: 12 },  // +X right edge
      { ax: [-1, 0], n: [0, -1], x0: hw, z0: -hd, x1: -hw, z1: -hd, len: W, segs: 12 }, // -Z rear edge
      { ax: [0, 1], n: [-1, 0], x0: -hw, z0: -hd, x1: -hw, z1: hd, len: D, segs: 12 }  // -X left edge
    ];
    const FLUTE_TILE_M = 0.064; // 64 mm per texture repeat (8 C-flutes -> crisp 8 mm macro-readable flute pitch)
    const invSqrt2 = 0.70710678;
    for (let si = 0; si < sides.length; si++) {
      const s = sides[si];
      const nX = s.n[0], nZ = s.n[1];
      const rTopIn = [], rTopOut = [], rBotOut = [], rBotIn = [];
      const rEdgeTop = [], rEdgeBot = [];
      for (let k = 0; k <= s.segs; k++) {
        const f = k / s.segs;
        const ox = s.x0 + (s.x1 - s.x0) * f;
        const oz = s.z0 + (s.z1 - s.z0) * f;
        // Pull endpoints in by bv along the tangent so corners meet cleanly
        const ix = Math.max(-iw, Math.min(iw, ox - nX * bv));
        const iz = Math.max(-id, Math.min(id, oz - nZ * bv));
        const wy = warpY(ix, iz);
        const uTop = (ix + hw) / W;
        const vTop = 1.0 - (iz + hd) / D;
        const uEdge = (f * s.len) / FLUTE_TILE_M;
        rTopIn.push(pushV(ix, hh + wy, iz, nX * invSqrt2, invSqrt2, nZ * invSqrt2, uTop, vTop));
        rTopOut.push(pushV(ox, hh - bv + wy, oz, nX * invSqrt2, invSqrt2, nZ * invSqrt2, uTop, vTop));
        rEdgeTop.push(pushV(ox, hh - bv + wy, oz, nX, 0, nZ, uEdge, 1.0));
        rEdgeBot.push(pushV(ox, -hh + bv, oz, nX, 0, nZ, uEdge, 0.0));
        rBotOut.push(pushV(ox, -hh + bv, oz, nX * invSqrt2, -invSqrt2, nZ * invSqrt2, uTop, vTop));
        rBotIn.push(pushV(ix, -hh, iz, nX * invSqrt2, -invSqrt2, nZ * invSqrt2, uTop, vTop));
      }
      for (let k = 0; k < s.segs; k++) {
        pushQuad(idxTop, rTopIn[k], rTopOut[k], rTopOut[k + 1], rTopIn[k + 1]);
        pushQuad(idxEdge, rEdgeTop[k], rEdgeBot[k], rEdgeBot[k + 1], rEdgeTop[k + 1]);
        pushQuad(idxTop, rBotOut[k], rBotIn[k], rBotIn[k + 1], rBotOut[k + 1]);
      }
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    geo.setAttribute("normal", new THREE.Float32BufferAttribute(nrm, 3));
    geo.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
    const allIdx = idxTop.concat(idxEdge);
    geo.setIndex(allIdx);
    geo.addGroup(0, idxTop.length, 0);
    geo.addGroup(idxTop.length, idxEdge.length, 1);
    geo.computeBoundingSphere();
    geo.computeBoundingBox();
    return geo;
  }

  // Upgrades the under-car discovery cardboard into a ~4.2 mm beveled corrugated kraft sheet with flute-edge
  // side walls, a soft grounded perimeter contact AO shadow against the garage concrete floor, and a glistening
  // wet emerald-green ethylene-glycol antifreeze puddle with darker damp cardboard capillary soak halo.
  function upgradeUnderCarCoolantPuddle(THREE, targetScene, cardboard, stainMesh, ownedGeos, ownedMats, ownedTexs, ownedObjs) {
    if (cardboard.userData.coolantPuddleUpgraded) return;
    cardboard.userData.coolantPuddleUpgraded = true;
    const trackGeo = function (g) { ownedGeos.push(g); return g; };
    const trackMat = function (m) { ownedMats.push(m); return m; };
    const trackTex = function (t) { ownedTexs.push(t); return t; };

    // 0. Upgrade the flat BoxGeometry cardboard sheet into a 4.2 mm beveled corrugated kraft sheet + perimeter AO.
    let cardMesh = null;
    if (cardboard.children) {
      for (let ci = 0; ci < cardboard.children.length; ci++) {
        const c = cardboard.children[ci];
        if (c && c.isMesh && c.geometry && c.geometry.type === "BoxGeometry") {
          cardMesh = c;
          break;
        }
      }
    }
    const cardW = 1.16, cardH = 0.0056, cardD = 1.10;
    let topSurfaceY = 0.0025;
    if (cardMesh && typeof THREE.BufferGeometry === "function" && typeof THREE.Float32BufferAttribute === "function" &&
        typeof THREE.DataTexture === "function") {
      // Procedural C-flute corrugated cut-edge color + normal maps (256x64): crisp tan kraft liners + dark flute cavities.
      const FW = 256, FH = 64;
      const fCol = new Uint8Array(FW * FH * 4);
      const fNrm = new Uint8Array(FW * FH * 4);
      const fHgt = new Float32Array(FW * FH);
      for (let y = 0; y < FH; y++) {
        const v = (y + 0.5) / FH; // 0 = bottom liner, 1 = top liner
        for (let x = 0; x < FW; x++) {
          const u = (x + 0.5) / FW;
          const grain = Math.sin(x * 1.9 + y * 3.7) * 0.5 + Math.cos(x * 4.3 - y * 2.1) * 0.5;
          const waveY = 0.5 + 0.30 * Math.sin(u * Math.PI * 2 * 8.0);
          const distWave = Math.abs(v - waveY);
          const isLiner = v < 0.20 || v > 0.80;
          const isWave = !isLiner && distWave < 0.095;
          const idx = (y * FW + x) * 4;
          let r, g, b, h;
          if (isLiner) {
            const shade = 0.92 + 0.08 * grain;
            r = Math.round(176 * shade); g = Math.round(140 * shade); b = Math.round(92 * shade);
            h = 0.95 + 0.05 * grain;
          } else if (isWave) {
            const wCore = Math.max(0, 1.0 - distWave / 0.095);
            const shade = 0.82 + 0.18 * wCore + 0.05 * grain;
            r = Math.round(156 * shade); g = Math.round(118 * shade); b = Math.round(72 * shade);
            h = 0.74 + 0.22 * wCore;
          } else {
            // Deep shadowed hollow flute tunnel between top/bottom kraft liners and sinusoidal medium
            const cav = Math.min(1.0, (distWave - 0.095) / 0.20);
            r = Math.round(36 - 14 * cav); g = Math.round(24 - 10 * cav); b = Math.round(13 - 6 * cav);
            h = 0.10 * (1.0 - cav);
          }
          fCol[idx] = Math.max(0, Math.min(255, r));
          fCol[idx + 1] = Math.max(0, Math.min(255, g));
          fCol[idx + 2] = Math.max(0, Math.min(255, b));
          fCol[idx + 3] = 255;
          fHgt[y * FW + x] = h;
        }
      }
      for (let y = 0; y < FH; y++) {
        const ym = Math.max(0, y - 1), yp = Math.min(FH - 1, y + 1);
        for (let x = 0; x < FW; x++) {
          const xm = (x - 1 + FW) % FW, xp = (x + 1) % FW;
          const dhx = (fHgt[y * FW + xp] - fHgt[y * FW + xm]) * 3.8;
          const dhy = (fHgt[yp * FW + x] - fHgt[ym * FW + x]) * 3.8;
          const inv = 1.0 / Math.sqrt(dhx * dhx + dhy * dhy + 1.0);
          const idx = (y * FW + x) * 4;
          fNrm[idx] = Math.round((-dhx * inv * 0.5 + 0.5) * 255);
          fNrm[idx + 1] = Math.round((dhy * inv * 0.5 + 0.5) * 255);
          fNrm[idx + 2] = Math.round((inv * 0.5 + 0.5) * 255);
          fNrm[idx + 3] = 255;
        }
      }
      const fluteColTex = trackTex(new THREE.DataTexture(fCol, FW, FH, THREE.RGBAFormat));
      if (THREE.SRGBColorSpace) fluteColTex.colorSpace = THREE.SRGBColorSpace;
      if (THREE.RepeatWrapping) {
        fluteColTex.wrapS = THREE.RepeatWrapping;
        fluteColTex.wrapT = THREE.ClampToEdgeWrapping;
      }
      fluteColTex.magFilter = THREE.LinearFilter;
      fluteColTex.minFilter = THREE.LinearFilter;
      fluteColTex.needsUpdate = true;

      const fluteNrmTex = trackTex(new THREE.DataTexture(fNrm, FW, FH, THREE.RGBAFormat));
      if (THREE.RepeatWrapping) {
        fluteNrmTex.wrapS = THREE.RepeatWrapping;
        fluteNrmTex.wrapT = THREE.ClampToEdgeWrapping;
      }
      fluteNrmTex.magFilter = THREE.LinearFilter;
      fluteNrmTex.minFilter = THREE.LinearFilter;
      fluteNrmTex.needsUpdate = true;

      const fluteEdgeMat = trackMat(new THREE.MeshStandardMaterial({
        name: "corrugated_cardboard_flute_edge",
        map: fluteColTex,
        normalMap: fluteNrmTex,
        normalScale: typeof THREE.Vector2 === "function" ? new THREE.Vector2(1.15, 1.15) : undefined,
        roughness: 0.94,
        metalness: 0.0
      }));
      const topMat = Array.isArray(cardMesh.material) ? cardMesh.material[0] : cardMesh.material;
      if (topMat) {
        topMat.roughness = 0.95;
        if (topMat.color && typeof topMat.color.setRGB === "function") {
          topMat.color.setRGB(0.86, 0.84, 0.80); // calm weathered kraft tone so edge never glows bright yellow
        }
        topMat.needsUpdate = true;
      }
      const oldGeo = cardMesh.geometry;
      cardMesh.geometry = trackGeo(buildBeveledCorrugatedCardboardGeo(THREE, cardW, cardH, cardD, 0.0006));
      if (oldGeo && typeof oldGeo.dispose === "function") oldGeo.dispose();
      cardMesh.material = [topMat, fluteEdgeMat];
      // Seat the corrugated sheet cleanly above garage_contact_ao (y=0.0014): cardboard.y=0.004 -> bottom at world y=0.0020.
      cardMesh.position.y = 0.0008;
      cardMesh.castShadow = true;
      cardMesh.receiveShadow = true;
      topSurfaceY = cardMesh.position.y + cardH * 0.5; // +0.0036 local -> world y=0.0076
      cardboard.userData.corrugatedEdgeUpgraded = true;

      // Soft grounded perimeter contact AO shadow tucked cleanly above garage_contact_ao (y=0.0014) right beneath the 4 edges.
      const AO_N = 128;
      const aoPad = 0.12; // 12 cm soft falloff collar outside the cardboard edges
      const aoW = cardW + aoPad * 2, aoD = cardD + aoPad * 2;
      const aoData = new Uint8Array(AO_N * AO_N * 4);
      const halfU = (cardW * 0.5) / (aoW * 0.5);
      const halfV = (cardD * 0.5) / (aoD * 0.5);
      for (let yi = 0; yi < AO_N; yi++) {
        const ny = (yi + 0.5) / AO_N * 2.0 - 1.0;
        for (let xi = 0; xi < AO_N; xi++) {
          const nx = (xi + 0.5) / AO_N * 2.0 - 1.0;
          const dx = Math.max(0, Math.abs(nx) - halfU) * (aoW * 0.5);
          const dz = Math.max(0, Math.abs(ny) - halfV) * (aoD * 0.5);
          const outDist = Math.sqrt(dx * dx + dz * dz);
          const jitter = 0.92 + 0.08 * Math.sin(nx * 13.0 + ny * 9.0) * Math.cos(ny * 11.0 - nx * 7.0);
          let alpha;
          if (outDist <= 0.010) {
            // Deep grounded occlusion directly beneath the corrugated slab and its first 10 mm edge crease
            alpha = 0.92;
          } else if (outDist >= aoPad) {
            alpha = 0.0;
          } else {
            const t = (outDist - 0.010) / (aoPad - 0.010);
            alpha = 0.88 * Math.pow(1.0 - t, 1.95) * jitter;
          }
          const idx = (yi * AO_N + xi) * 4;
          aoData[idx] = 10; aoData[idx + 1] = 8; aoData[idx + 2] = 6;
          aoData[idx + 3] = Math.round(Math.max(0, Math.min(1, alpha)) * 255);
        }
      }
      const aoTex = trackTex(new THREE.DataTexture(aoData, AO_N, AO_N, THREE.RGBAFormat));
      aoTex.magFilter = THREE.LinearFilter;
      aoTex.minFilter = THREE.LinearFilter;
      aoTex.needsUpdate = true;

      const aoMat = trackMat(new THREE.MeshBasicMaterial({
        name: "cardboard_perimeter_contact_ao",
        color: 0xffffff,
        map: aoTex,
        transparent: true,
        opacity: 0.96,
        depthWrite: false,
        polygonOffset: true,
        polygonOffsetFactor: -2,
        polygonOffsetUnits: -2,
        fog: false
      }));
      const aoGeo = trackGeo(new THREE.PlaneGeometry(aoW, aoD));
      aoGeo.rotateX(-Math.PI / 2);
      const aoMesh = new THREE.Mesh(aoGeo, aoMat);
      aoMesh.name = "cardboard_perimeter_ao";
      aoMesh.position.set(0, -0.0021, 0); // world y=0.0019, cleanly above garage_contact_ao (y=0.0014) under cardboard
      aoMesh.renderOrder = 2;
      aoMesh.castShadow = false;
      aoMesh.receiveShadow = false;
      aoMesh.userData.ptIgnore = true;
      cardboard.add(aoMesh);
      ownedObjs.push(aoMesh);
    }

    // Center the wet puddle directly at the drip landing point (stainMesh sits at dripLocal0 + (0.05, 0, -0.03)).
    const px = stainMesh.position ? stainMesh.position.x - 0.05 : 0;
    const pz = stainMesh.position ? stainMesh.position.z + 0.03 : 0;

    // Soften the original flat gray dry-stain mesh underneath so it never obscures the wet emerald pool while
    // preserving full act1_discovery drop-growth and UV glow compatibility.
    if (stainMesh.position) stainMesh.position.y = topSurfaceY + 0.0003;
    if (stainMesh.material) {
      stainMesh.material.opacity = 0.32;
      stainMesh.material.needsUpdate = true;
    }

    // Deterministic organic multi-lobe heightfield for the wet ethylene-glycol pool & capillary soak halo.
    const poolHeight = function (nx, ny) {
      // Primary kidney/teardrop puddle + secondary seep lobe + small satellite droplets
      const lobes = [
        { cx: 0.00, cy: 0.00, rx: 0.44, ry: 0.34, w: 1.00 },
        { cx: 0.20, cy: -0.11, rx: 0.27, ry: 0.22, w: 0.88 },
        { cx: -0.22, cy: 0.14, rx: 0.24, ry: 0.19, w: 0.82 },
        { cx: 0.08, cy: 0.22, rx: 0.19, ry: 0.14, w: 0.74 },
        { cx: -0.34, cy: -0.18, rx: 0.075, ry: 0.065, w: 0.72 },
        { cx: 0.42, cy: 0.12, rx: 0.055, ry: 0.048, w: 0.68 },
      ];
      const warp = 0.045 * Math.sin(nx * 9.3 + ny * 4.1) + 0.030 * Math.cos(ny * 11.7 - nx * 6.2);
      let h = 0;
      for (let i = 0; i < lobes.length; i++) {
        const l = lobes[i];
        const dx = (nx - l.cx) / l.rx;
        const dy = (ny - l.cy) / l.ry;
        const d = Math.sqrt(dx * dx + dy * dy) + warp;
        if (d < 1.0) {
          const v = (1.0 - d * d) * l.w;
          if (v > h) h = v;
        }
      }
      return h;
    };

    // 1. Darker saturated damp cardboard capillary soak halo (wicks outward along corrugation flutes).
    const soakCv = document.createElement("canvas");
    soakCv.width = 512; soakCv.height = 512;
    const sg = soakCv.getContext("2d");
    if (sg) {
      if (typeof sg.clearRect === "function") sg.clearRect(0, 0, 512, 512);
      let seed = 411;
      const rnd = function () { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
      // Multi-layered damp kraft capillary wicking blobs stretched subtly along the cardboard flute direction
      for (let i = 0; i < 24; i++) {
        const ang = rnd() * Math.PI * 2;
        const dist = (i < 6 ? 0.04 : 0.12) + rnd() * (i < 6 ? 0.14 : 0.24);
        const cx = 256 + Math.cos(ang) * dist * 220;
        const cy = 256 + Math.sin(ang) * dist * 185;
        const rx = (i < 6 ? 96 : 44) + rnd() * 58;
        const ry = rx * (0.72 + rnd() * 0.28);
        const gr = sg.createRadialGradient(cx, cy, rx * 0.12, cx, cy, rx);
        gr.addColorStop(0.00, "rgba(22,19,10,0.68)");
        gr.addColorStop(0.55, "rgba(24,30,13,0.56)");
        gr.addColorStop(0.84, "rgba(34,28,15,0.40)");
        // Subtle tide-mark darkening right at the damp cardboard capillary soak front
        gr.addColorStop(0.94, "rgba(18,15,8,0.48)");
        gr.addColorStop(1.00, "rgba(18,15,8,0.0)");
        sg.fillStyle = gr;
        sg.beginPath();
        sg.ellipse(cx, cy, rx, ry, (rnd() - 0.5) * 0.4, 0, Math.PI * 2);
        sg.fill();
      }
      // Subtle capillary flute wicking streaks across the wet soak zone
      for (let fx = 76; fx < 436; fx += 6) {
        const d = Math.abs(fx - 256) / 180;
        if (d > 1) continue;
        const len = (1 - d * d) * 172;
        sg.fillStyle = "rgba(18,22,10," + (0.18 * (1 - d * d)).toFixed(3) + ")";
        sg.fillRect(fx, 256 - len, 2, len * 2);
      }
    }
    const soakTex = trackTex(new THREE.CanvasTexture(soakCv));
    if (THREE.SRGBColorSpace) soakTex.colorSpace = THREE.SRGBColorSpace;
    soakTex.needsUpdate = true;

    const soakMat = trackMat(new THREE.MeshStandardMaterial({
      name: "coolant_cardboard_soak_halo",
      map: soakTex,
      roughness: 0.72,
      metalness: 0.0,
      transparent: true,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -1,
      polygonOffsetUnits: -1
    }));
    const soakGeo = trackGeo(new THREE.PlaneGeometry(0.48, 0.48));
    const soakMesh = new THREE.Mesh(soakGeo, soakMat);
    soakMesh.name = "coolant_soak_halo";
    soakMesh.rotation.x = -Math.PI / 2;
    soakMesh.position.set(px, topSurfaceY + 0.0006, pz);
    soakMesh.receiveShadow = true;
    soakMesh.castShadow = false;
    soakMesh.renderOrder = 2;
    cardboard.add(soakMesh);
    ownedObjs.push(soakMesh);

    // 2. Glistening wet emerald-green ethylene-glycol antifreeze liquid puddle (color/alpha + meniscus normal map).
    const S = 256;
    const colData = new Uint8Array(S * S * 4);
    const nrmData = new Uint8Array(S * S * 4);
    const hBuf = new Float32Array(S * S);
    for (let y = 0; y < S; y++) {
      const ny = (y + 0.5) / S * 2.0 - 1.0;
      for (let x = 0; x < S; x++) {
        const nx = (x + 0.5) / S * 2.0 - 1.0;
        const h = poolHeight(nx, ny);
        hBuf[y * S + x] = h;
        const idx = (y * S + x) * 4;
        if (h <= 0.015) {
          colData[idx] = 10; colData[idx + 1] = 56; colData[idx + 2] = 22; colData[idx + 3] = 0;
        } else {
          // Smooth steep surface-tension liquid edge (0.015 -> 0.14) into deep glossy emerald-green core
          const edge = Math.min(1.0, (h - 0.015) / 0.125);
          const smoothEdge = edge * edge * (3.0 - 2.0 * edge);
          const depth = Math.min(1.0, h / 0.78);
          // Rich authentic emerald-green ethylene glycol: translucent olive-emerald rim deepening to glossy dark-emerald pool
          // plus subtle wet specular highlight streak catching overhead garage fluorescent tube reflection on the meniscus
          const glint = Math.exp(-(((nx + 0.06) / 0.20) * ((nx + 0.06) / 0.20) + ((ny + 0.08) / 0.07) * ((ny + 0.08) / 0.07))) * 0.42
                      + Math.exp(-(((nx - 0.16) / 0.11) * ((nx - 0.16) / 0.11) + ((ny - 0.06) / 0.05) * ((ny - 0.06) / 0.05))) * 0.22;
          const rBase = 44 * (1.0 - depth * 0.78) + 8 * depth;
          const gBase = 136 * (1.0 - depth * 0.44) + 58 * depth;
          const bBase = 46 * (1.0 - depth * 0.50) + 20 * depth;
          colData[idx] = Math.min(245, Math.round(rBase + 165 * glint));
          colData[idx + 1] = Math.min(252, Math.round(gBase + 145 * glint));
          colData[idx + 2] = Math.min(238, Math.round(bBase + 150 * glint));
          colData[idx + 3] = Math.round(255 * smoothEdge * (0.82 + 0.14 * depth));
        }
      }
    }
    // Compute tangent-space domed meniscus normal map from smooth-stepped liquid thickness profile
    const meniscusProfile = function (h) {
      if (h <= 0.015) return 0;
      const e = Math.min(1.0, (h - 0.015) / 0.24);
      return Math.sqrt(e * (2.0 - e)); // curved dome meniscus right at the liquid boundary, flat glossy center
    };
    for (let y = 0; y < S; y++) {
      const ym = Math.max(0, y - 1), yp = Math.min(S - 1, y + 1);
      for (let x = 0; x < S; x++) {
        const xm = Math.max(0, x - 1), xp = Math.min(S - 1, x + 1);
        const dhx = (meniscusProfile(hBuf[y * S + xp]) - meniscusProfile(hBuf[y * S + xm])) * 4.5;
        const dhy = (meniscusProfile(hBuf[yp * S + x]) - meniscusProfile(hBuf[ym * S + x])) * 4.5;
        const inv = 1.0 / Math.sqrt(dhx * dhx + dhy * dhy + 1.0);
        const idx = (y * S + x) * 4;
        nrmData[idx] = Math.round((-dhx * inv * 0.5 + 0.5) * 255);
        nrmData[idx + 1] = Math.round((dhy * inv * 0.5 + 0.5) * 255);
        nrmData[idx + 2] = Math.round((inv * 0.5 + 0.5) * 255);
        nrmData[idx + 3] = 255;
      }
    }
    const puddleTex = trackTex(new THREE.DataTexture(colData, S, S, THREE.RGBAFormat));
    if (THREE.SRGBColorSpace) puddleTex.colorSpace = THREE.SRGBColorSpace;
    puddleTex.magFilter = THREE.LinearFilter;
    puddleTex.minFilter = THREE.LinearFilter;
    puddleTex.needsUpdate = true;

    const meniscusNrm = trackTex(new THREE.DataTexture(nrmData, S, S, THREE.RGBAFormat));
    meniscusNrm.magFilter = THREE.LinearFilter;
    meniscusNrm.minFilter = THREE.LinearFilter;
    meniscusNrm.needsUpdate = true;

    const MatCtor = typeof THREE.MeshPhysicalMaterial === "function" ? THREE.MeshPhysicalMaterial : THREE.MeshStandardMaterial;
    const puddleMat = trackMat(new MatCtor({
      name: "coolant_wet_emerald_puddle",
      color: 0xffffff,
      map: puddleTex,
      normalMap: meniscusNrm,
      normalScale: typeof THREE.Vector2 === "function" ? new THREE.Vector2(0.65, 0.65) : undefined,
      roughness: 0.05,
      metalness: 0.04,
      clearcoat: 1.0,
      clearcoatRoughness: 0.02,
      ior: 1.43,
      reflectivity: 0.98,
      envMapIntensity: 3.0,
      emissive: 0x09240d,
      emissiveIntensity: 0.08,
      transparent: true,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -2,
      polygonOffsetUnits: -2
    }));
    const puddleGeo = trackGeo(new THREE.PlaneGeometry(0.30, 0.30));
    const puddleMesh = new THREE.Mesh(puddleGeo, puddleMat);
    puddleMesh.name = "coolant_wet_puddle";
    puddleMesh.rotation.x = -Math.PI / 2;
    puddleMesh.position.set(px, topSurfaceY + 0.0012, pz);
    puddleMesh.castShadow = false;
    puddleMesh.receiveShadow = true;
    puddleMesh.renderOrder = 3;
    cardboard.add(puddleMesh);
    ownedObjs.push(puddleMesh);
  }

  // Attaches organic asymmetrical crusty chalky pale green-white dried ethylene-glycol mineral scale and fresh
  // damp emerald weep beads onto act1_discovery's working thermostat valve housing crack seam & hose barb neck.
  function addWorkingValveCoolantWeepCrust(THREE, valveGrp, ownedGeos, ownedMats, ownedObjs) {
    if (valveGrp.userData.coolantWeepCrustAdded) return;
    valveGrp.userData.coolantWeepCrustAdded = true;
    const trackGeo = function (g) { ownedGeos.push(g); return g; };
    const trackMat = function (m) { ownedMats.push(m); return m; };

    const crustMat = trackMat(new THREE.MeshStandardMaterial({
      name: "gw_working_valve_coolant_crust",
      color: 0xaab898,
      roughness: 0.93,
      metalness: 0.0,
      envMapIntensity: 0.22
    }));
    const wetWeepMat = trackMat(new THREE.MeshStandardMaterial({
      name: "gw_working_valve_coolant_wet",
      color: 0x1d682a,
      roughness: 0.07,
      metalness: 0.04,
      emissive: 0x071c0a,
      emissiveIntensity: 0.08
    }));
    const speckGeo = trackGeo(new THREE.IcosahedronGeometry(0.0022, 1));
    const crustGrp = new THREE.Group();
    crustGrp.name = "working_valve_coolant_weep";
    let seed = 9507;
    const rnd = function () { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };

    const addCrust = function (x, y, z, sx, sy, sz, wet) {
      const m = new THREE.Mesh(speckGeo, wet ? wetWeepMat : crustMat);
      m.position.set(x, y, z);
      m.scale.set(sx, sy, sz);
      m.rotation.set(rnd() * 3.14, rnd() * 3.14, rnd() * 3.14);
      m.castShadow = false;
      m.receiveShadow = true;
      crustGrp.add(m);
    };

    // 1. Irregular crusty pale green-white dried mineral buildup focused along the leaking front-right crack seam
    //    (flattened irregular mineral flakes hugging the housing, zero uniform pearl necklaces!).
    for (let k = 0; k < 18; k++) {
      const t = k / 17;
      const ang = -0.55 + t * 1.65 + (rnd() - 0.5) * 0.14;
      const r = 0.0332 + (rnd() - 0.5) * 0.0014;
      const thick = (1.0 - Math.abs(t - 0.45)) * 0.9 + 0.45;
      addCrust(Math.cos(ang) * r, -0.001 + (rnd() - 0.5) * 0.005, Math.sin(ang) * r,
        (0.75 + rnd() * 1.1) * thick, 0.35 + rnd() * 0.55, (0.75 + rnd() * 1.1) * thick, false);
    }
    // 2. Asymmetrical weep scale weeping around the lower-front edge of the leaking inlet & radiator hose barbs
    const leaks = [
      { cx: 0.038, cy: 0.003, cz: 0.000, ax: "x", a0: -2.2, a1: 0.3, n: 10 },
      { cx: 0.000, cy: 0.003, cz: -0.038, ax: "z", a0: -2.4, a1: 0.2, n: 9 }
    ];
    leaks.forEach(function (lk) {
      for (let k = 0; k < lk.n; k++) {
        const a = lk.a0 + (k / Math.max(1, lk.n - 1)) * (lk.a1 - lk.a0) + (rnd() - 0.5) * 0.20;
        const r = 0.0134 + rnd() * 0.0014;
        const px = lk.ax === "x" ? lk.cx + (rnd() - 0.5) * 0.008 : lk.cx + Math.cos(a) * r;
        const py = lk.cy + Math.sin(a) * r;
        const pz = lk.ax === "z" ? lk.cz + (rnd() - 0.5) * 0.008 : lk.cz + Math.cos(a) * r;
        addCrust(px, py, pz, 1.05 + rnd() * 0.9, 0.40 + rnd() * 0.45, 0.85 + rnd() * 0.85, false);
      }
    });
    // 3. Organic powdery mineral drip streak down the lower neck + tiny glistening wet emerald seep bead
    for (let s = 0; s < 9; s++) {
      const t = s / 8;
      addCrust(0.022 - 0.004 * t + (rnd() - 0.5) * 0.003, -0.004 - 0.025 * t, -0.024 + (rnd() - 0.5) * 0.003,
        0.95 + rnd() * 0.65, 0.85 + rnd() * 0.55, 0.42 + rnd() * 0.35, s === 1 || s === 2);
    }
    valveGrp.add(crustGrp);
    ownedObjs.push(crustGrp);
  }

  // Upgrades the assembly mat's soft-jaw bench vise in-place from 3 flat gray boxes into chamfered dark-anodized
  // jaws with machined V-grooves, a threaded chrome steel lead-screw, and hex socket mounting bolts, while preserving
  // the exact animated children (moving jaw group, screw mesh, handle group) driven by setViseClamp().
  function upgradeAssemblyVise(THREE, av, ownedGeos, ownedMats) {
    av.userData.polishedVise = true;
    const trackGeo = function (g) { ownedGeos.push(g); return g; };
    const trackMat = function (m) { ownedMats.push(m); return m; };

    const anodizedMat = trackMat(new THREE.MeshStandardMaterial({
      name: "machined_alum_anodized", color: 0x222830, metalness: 0.78, roughness: 0.34, envMapIntensity: 0.82
    }));
    const softJawMat = trackMat(new THREE.MeshStandardMaterial({
      name: "machined_alum_softjaw", color: 0x7b848e, metalness: 0.86, roughness: 0.28, envMapIntensity: 0.90
    }));
    const chromeLeadMat = trackMat(new THREE.MeshStandardMaterial({
      name: "machined_chrome_leadscrew", color: 0xc8d1d9, metalness: 0.95, roughness: 0.18, envMapIntensity: 1.0
    }));
    const boltMat = trackMat(new THREE.MeshStandardMaterial({
      name: "machined_hex_bolt", color: 0x1a1e24, metalness: 0.84, roughness: 0.32, envMapIntensity: 0.75
    }));
    const brassBushingMat = trackMat(new THREE.MeshStandardMaterial({
      name: "machined_brass_bushing", color: 0xbe9242, metalness: 0.88, roughness: 0.28, envMapIntensity: 0.88
    }));

    function chamferedBlockGeo(w, h, d, bevel) {
      const b = Math.min(bevel, w * 0.22, h * 0.22, d * 0.22);
      const hw = w * 0.5 - b, hd = d * 0.5 - b;
      const sh = new THREE.Shape();
      sh.moveTo(-hw, -hd);
      sh.lineTo(hw, -hd);
      sh.lineTo(hw, hd);
      sh.lineTo(-hw, hd);
      sh.closePath();
      const geo = new THREE.ExtrudeGeometry(sh, {
        depth: Math.max(0.001, h - 2 * b),
        bevelEnabled: true,
        bevelThickness: b,
        bevelSize: b,
        bevelSegments: 2
      });
      geo.rotateX(-Math.PI / 2);
      geo.translate(0, -(h - 2 * b) * 0.5, 0);
      if (geo.attributes && geo.attributes.uv) {
        const uv = geo.attributes.uv;
        for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * 14.0, uv.getY(i) * 14.0);
        uv.needsUpdate = true;
      }
      return trackGeo(geo);
    }

    // Machined aluminum soft-jaw plate with horizontal V-groove along X and stepped top chamfer.
    function vGrooveJawGeo(w, h, d, faceSignZ) {
      const sh = new THREE.Shape();
      const hy = h * 0.5, hz = d * 0.5;
      const vg = Math.min(0.0022, d * 0.48);
      if (faceSignZ > 0) {
        sh.moveTo(-hz, -hy);
        sh.lineTo(hz, -hy);
        sh.lineTo(hz, -0.0024);
        sh.lineTo(hz - vg, 0.0);
        sh.lineTo(hz, 0.0024);
        sh.lineTo(hz, hy - 0.0012);
        sh.lineTo(hz - 0.0012, hy);
        sh.lineTo(-hz, hy);
      } else {
        sh.moveTo(-hz, -hy);
        sh.lineTo(hz, -hy);
        sh.lineTo(hz, hy);
        sh.lineTo(-hz + 0.0012, hy);
        sh.lineTo(-hz, hy - 0.0012);
        sh.lineTo(-hz, 0.0024);
        sh.lineTo(-hz + vg, 0.0);
        sh.lineTo(-hz, -0.0024);
      }
      sh.closePath();
      const geo = new THREE.ExtrudeGeometry(sh, { depth: w, bevelEnabled: false });
      geo.rotateY(-Math.PI / 2);
      geo.translate(w * 0.5, 0, 0);
      if (geo.attributes && geo.attributes.uv) {
        const uv = geo.attributes.uv;
        for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * 14.0, uv.getY(i) * 14.0);
        uv.needsUpdate = true;
      }
      return trackGeo(geo);
    }

    // Threaded chrome ACME lead-screw profile (26 crisp thread ridges along shaft length 0.10 m).
    function threadedScrewGeo(length, rMajor, rMinor, turns) {
      const pts = [];
      const half = length * 0.5;
      const threadStart = -half + 0.006;
      const threadEnd = half - 0.010;
      pts.push(new THREE.Vector2(0.0001, -half));
      pts.push(new THREE.Vector2(rMinor, -half));
      pts.push(new THREE.Vector2(rMinor, threadStart));
      const pitch = (threadEnd - threadStart) / turns;
      for (let i = 0; i < turns; i++) {
        const y0 = threadStart + i * pitch;
        pts.push(new THREE.Vector2(rMajor, y0 + pitch * 0.22));
        pts.push(new THREE.Vector2(rMajor, y0 + pitch * 0.58));
        pts.push(new THREE.Vector2(rMinor, y0 + pitch * 0.80));
        pts.push(new THREE.Vector2(rMinor, y0 + pitch));
      }
      pts.push(new THREE.Vector2(rMajor * 1.05, threadEnd + 0.002));
      pts.push(new THREE.Vector2(rMajor * 1.05, half));
      pts.push(new THREE.Vector2(0.0001, half));
      return trackGeo(new THREE.LatheGeometry(pts, 18));
    }

    const washerGeo = trackGeo(new THREE.CylinderGeometry(0.0052, 0.0052, 0.0010, 14));
    const hexHeadGeo = trackGeo(new THREE.CylinderGeometry(0.0038, 0.0038, 0.0032, 6));
    const hexSocketGeo = trackGeo(new THREE.CylinderGeometry(0.0020, 0.0020, 0.0036, 6));
    const jawBoltGeo = trackGeo(new THREE.CylinderGeometry(0.0024, 0.0024, 0.0022, 6));
    const railGeo = trackGeo(new THREE.BoxGeometry(0.007, 0.0026, 0.126));

    function addHexBolt(parent, x, y, z) {
      const w = new THREE.Mesh(washerGeo, chromeLeadMat);
      w.position.set(x, y + 0.0005, z);
      w.castShadow = true; w.receiveShadow = true;
      const h = new THREE.Mesh(hexHeadGeo, boltMat);
      h.position.set(x, y + 0.0024, z);
      h.castShadow = true; h.receiveShadow = true;
      const s = new THREE.Mesh(hexSocketGeo, anodizedMat);
      s.position.set(x, y + 0.0027, z);
      parent.add(w, h, s);
    }

    const baseTop = -0.0522;
    const baseMesh = av.children[0];
    const fixedJaw = av.children[1];
    const fixedPad = av.children[2];
    const movingGrp = av.children[3];
    const thrustBlock = av.children[4];
    const screwMesh = av.children[5];
    const handleGrp = av.children[6];

    // 1. Base plate -> chamfered dark-anodized plate + machined slide rails + 4 corner hex socket mounting bolts
    if (baseMesh && baseMesh.isMesh) {
      baseMesh.geometry = chamferedBlockGeo(0.132, 0.010, 0.152, 0.0022);
      baseMesh.material = anodizedMat;
      [-0.052, 0.040].forEach(function (bx) {
        [-0.048, 0.072].forEach(function (bz) {
          addHexBolt(av, bx, baseTop, bz);
        });
      });
      [-0.019, 0.037].forEach(function (rx) {
        const rail = new THREE.Mesh(railGeo, softJawMat);
        rail.position.set(rx, baseTop + 0.0012, 0.016);
        rail.castShadow = true; rail.receiveShadow = true;
        av.add(rail);
      });
    }

    // 2. Fixed jaw -> chamfered dark-anodized jaw + machined V-grooved soft-jaw face + twin socket cap screws
    if (fixedJaw && fixedJaw.isMesh) {
      fixedJaw.geometry = chamferedBlockGeo(0.076, 0.015, 0.017, 0.0022);
      fixedJaw.material = anodizedMat;
      fixedJaw.position.y = baseTop + 0.0075;
      [-0.022, 0.022].forEach(function (dx) {
        const b = new THREE.Mesh(jawBoltGeo, chromeLeadMat);
        b.rotation.x = Math.PI / 2;
        b.position.set(fixedJaw.position.x + dx, baseTop + 0.008, fixedJaw.position.z - 0.0085);
        b.castShadow = true;
        av.add(b);
      });
    }
    if (fixedPad && fixedPad.isMesh) {
      fixedPad.geometry = vGrooveJawGeo(0.074, 0.0135, 0.0046, +1);
      fixedPad.material = softJawMat;
      fixedPad.position.y = baseTop + 0.0072;
      fixedPad.position.z = -0.028 - 0.0022;
    }

    // 3. Moving jaw group (preserved for setViseClamp!) -> chamfered dark-anodized jaw + V-grooved insert + bolts
    if (movingGrp && movingGrp.children && movingGrp.children.length >= 2) {
      const mJaw = movingGrp.children[0];
      const mPad = movingGrp.children[1];
      if (mJaw && mJaw.isMesh) {
        mJaw.geometry = chamferedBlockGeo(0.076, 0.015, 0.017, 0.0022);
        mJaw.material = anodizedMat;
        mJaw.position.y = 0.0010;
      }
      if (mPad && mPad.isMesh) {
        mPad.geometry = vGrooveJawGeo(0.074, 0.0135, 0.0046, -1);
        mPad.material = softJawMat;
        mPad.position.y = 0.0007;
        mPad.position.z = 0.0022;
      }
      [-0.022, 0.022].forEach(function (dx) {
        const b = new THREE.Mesh(jawBoltGeo, chromeLeadMat);
        b.rotation.x = Math.PI / 2;
        b.position.set(dx, 0.0015, 0.0175);
        b.castShadow = true;
        movingGrp.add(b);
      });
    }

    // 4. Rear thrust pillow block -> chamfered anodized block + machined brass thrust collar + 2 hex bolts
    if (thrustBlock && thrustBlock.isMesh) {
      thrustBlock.geometry = chamferedBlockGeo(0.038, 0.017, 0.014, 0.0020);
      thrustBlock.material = anodizedMat;
      thrustBlock.position.y = baseTop + 0.0085;
      const bushing = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.0068, 0.0068, 0.017, 16)), brassBushingMat);
      bushing.rotation.x = Math.PI / 2;
      bushing.position.set(thrustBlock.position.x, -0.046, thrustBlock.position.z);
      bushing.castShadow = true; bushing.receiveShadow = true;
      av.add(bushing);
      [-0.012, 0.012].forEach(function (dx) {
        addHexBolt(av, thrustBlock.position.x + dx, baseTop + 0.016, thrustBlock.position.z);
      });
    }

    // 5. Lead-screw (preserved for setViseClamp!) -> threaded bright chrome steel ACME screw
    if (screwMesh && screwMesh.isMesh) {
      screwMesh.geometry = threadedScrewGeo(0.104, 0.0048, 0.0033, 24);
      screwMesh.material = chromeLeadMat;
    }

    // 6. T-handle (preserved for setViseClamp!) -> machined chrome collar + bright steel bar
    if (handleGrp && handleGrp.children) {
      handleGrp.children.forEach(function (c) {
        if (c && c.isMesh && c.geometry && c.geometry.type === "CylinderGeometry") {
          c.material = chromeLeadMat;
        }
      });
    }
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

    // The first capture compiles every scene material again for rendering into the cube target (linear output,
    // no tone mapping), about 2 s on the main thread. prepare() runs that compile through compileAsync, which
    // uses the browser's parallel shader compile, so the capture afterward costs about 30 ms.
    function prepare() {
      if (!pmrem) {
        pmrem = new THREE.PMREMGenerator(renderer);
        pmrem.compileCubemapShader();
      }
      if (typeof renderer.compileAsync !== "function") return Promise.resolve();
      const prev = renderer.getRenderTarget();
      renderer.setRenderTarget(cubeTarget);
      let pending;
      try { pending = renderer.compileAsync(scene, cubeCamera.children[0]); } finally { renderer.setRenderTarget(prev); }
      return pending.catch(function () {});
    }

    function dispose() {
      cubeTarget.dispose();
      if (envTarget) envTarget.dispose();
      if (pmrem) pmrem.dispose();
      envTarget = null;
      pmrem = null;
    }

    return { prepare: prepare, capture: capture, dispose: dispose, get texture() { return envTarget ? envTarget.texture : null; } };
  }

  // Reflections for the dyno's sight glass, coolant, bubbles and pressure gauge lens: the room seen from the middle of the coolant
  // column, so the glass and the meniscus reflect the shop tubes and the bench instead of a generic sky.
  // Those materials are hidden while capturing so the probe does not see itself.
  const DYNO_REFLECTIVE = /borosilicate|acrylic_tube|dyno_fluid|dyno_meniscus|act1_bubble|gauge_glass/i;

  function createDynoReflections(opts) {
    const THREE = opts.THREE;
    let probe = null;
    let ready = Promise.resolve();

    function probeFor(fluidObject) {
      if (!probe) {
        const c = new THREE.Box3().setFromObject(fluidObject).getCenter(new THREE.Vector3());
        probe = createRoomProbe({ THREE: THREE, renderer: opts.renderer, scene: opts.scene, position: [c.x, c.y, c.z], size: 128 });
      }
      return probe;
    }

    // Compiles off the main thread, then captures on the next frame. The returned promise (also whenReady())
    // resolves once the reflections are in place, for a loading screen to wait on.
    function captureWhenReady(fluidObject) {
      if (!fluidObject) return ready;
      ready = probeFor(fluidObject).prepare().then(function () {
        return new Promise(function (resolve) {
          requestAnimationFrame(function () { capture(fluidObject); resolve(); });
        });
      });
      return ready;
    }

    function capture(fluidObject) {
      if (!fluidObject) return null;
      const mats = new Set();
      opts.scene.traverse(function (o) {
        if (!o.isMesh || !o.material) return;
        (Array.isArray(o.material) ? o.material : [o.material]).forEach(function (m) {
          if (m && m.name === "act1_bubble") o.receiveShadow = true;
          if (m && DYNO_REFLECTIVE.test(m.name || "")) mats.add(m);
        });
      });
      const tex = probeFor(fluidObject).capture(Array.from(mats));
      mats.forEach(function (m) {
        if (m.envMap !== tex) { m.envMap = tex; m.needsUpdate = true; }
      });
      return tex;
    }

    function dispose() {
      if (probe) probe.dispose();
      probe = null;
    }

    return { capture: capture, captureWhenReady: captureWhenReady, whenReady: function () { return ready; }, dispose: dispose };
  }

  // The car's glass, mirrors and chrome reflect this garage (the shop tubes, the window, the walls) instead of a
  // generic sky, whose bright patch showed as a white blob on the rear glass: the room seen from the middle of
  // the car at door-handle height, with the car hidden. The paint keeps the generic sky for now: with this probe
  // it went dark and muddy, and needs its own tuning.
  const CAR_REFLECTIVE = /^gw_(car_paint|car_glass|car_mirror_glass|car_chrome|car_bulb_glass|int_chrome|int_mirror)/i;

  // The paint's packed clear-coat, roughness and metalness texture also carries per-texel metallic flake noise. At
  // play distances it aliases into a fine regular dot grid across the panels, so those three channels are sampled
  // four mip levels blurrier: the broad wear variation stays, the flake grid goes.
  const PAINT_MAP_BIAS = "4.0";
  function blurredChunk(THREE, chunk, sample) {
    const src = THREE.ShaderChunk[chunk];
    if (src.indexOf(sample + " )") === -1) throw new Error("car paint: three.js " + chunk + " no longer samples " + sample);
    return src.replace(sample + " )", sample + ", " + PAINT_MAP_BIAS + " )");
  }

  // The car is a 15-year-old daily driver kept in a Detroit home garage: deep dark metallic forest-emerald basecoat
  // with low diffuse scatter and a crisp glossy clear coat so the raised 52-degree open hood matches the exact luxury
  // forest-emerald value of the roof and fenders under overhead shop tubes while gleaming sharply along stamped creases.
  function weatherCarPaint(THREE, m) {
    if (!m || m.userData.weathered) return;
    m.userData.weathered = true;
    m.envMapIntensity = 0.58;
    if (typeof m.clearcoatRoughness === "number") m.clearcoatRoughness = Math.min(m.clearcoatRoughness, 0.10);
    m.onBeforeCompile = function (shader) {
      shader.vertexShader = shader.vertexShader
        .replace("#include <common>", "#include <common>\nvarying vec3 vPaintUp;\nvarying vec3 vPaintPos;\nvarying vec3 vPaintWorldN;")
        .replace("#include <beginnormal_vertex>", "#include <beginnormal_vertex>\nvPaintUp = objectNormal;\nvPaintPos = position;\nvPaintWorldN = normalize( mat3( modelMatrix ) * objectNormal );");
      shader.fragmentShader = shader.fragmentShader
        .replace("#include <common>", "#include <common>\nvarying vec3 vPaintUp;\nvarying vec3 vPaintPos;\nvarying vec3 vPaintWorldN;\n" + BRICK_NOISE.replace("varying vec3 vBrickWorld;", ""))
        .replace("#include <map_fragment>", [
          "#include <map_fragment>",
          "float paintUp = smoothstep(0.35, 0.78, normalize(vPaintUp).y);",
          "float openHoodTilt = paintUp * smoothstep(0.92, 0.76, normalize(vPaintWorldN).y);",
          "diffuseColor.rgb *= mix(vec3(1.0), vec3(0.34, 0.58, 0.36), paintUp);",
          "diffuseColor.rgb *= mix(vec3(1.0), vec3(0.46, 0.66, 0.46), openHoodTilt);"
        ].join("\n"))
        .replace("#include <roughnessmap_fragment>", blurredChunk(THREE, "roughnessmap_fragment", "texture2D( roughnessMap, vRoughnessMapUv"))
        .replace("#include <metalnessmap_fragment>", [
          blurredChunk(THREE, "metalnessmap_fragment", "texture2D( metalnessMap, vMetalnessMapUv"),
          "metalnessFactor = max(metalnessFactor, mix(0.76, 0.86, max(paintUp, openHoodTilt)));"
        ].join("\n"))
        .replace("#include <lights_physical_fragment>", [
          blurredChunk(THREE, "lights_physical_fragment", "texture2D( clearcoatMap, vClearcoatMapUv"),
          "float paintBlotch = brickFbm(vPaintPos.xz * 3.0 + vPaintPos.y * 1.7);",
          "float paintSun = paintUp * smoothstep(0.28, 0.74, paintBlotch);",
          "material.clearcoatRoughness = mix(0.048, 0.092, paintSun);",
          "material.clearcoat = max(material.clearcoat, mix(0.92, 0.99, 1.0 - paintSun * 0.22));",
          "material.roughness = mix(max(material.roughness, 0.17), min(0.26, material.roughness + 0.04), paintSun);",
          "material.roughness = mix(material.roughness, 0.14, openHoodTilt * 0.65);"
        ].join("\n"))
        .replace("#include <lights_fragment_end>", [
          "#include <lights_fragment_end>",
          "float paintGrazing = paintUp * pow(1.0 - clamp(dot(geometryNormal, geometryViewDir), 0.0, 1.0), 1.75);",
          "reflectedLight.indirectSpecular *= (1.0 - 0.40 * paintGrazing) * (1.0 - 0.42 * openHoodTilt);",
          "reflectedLight.directSpecular *= (1.0 - 0.50 * paintGrazing) * (1.0 - 0.32 * openHoodTilt);",
          "reflectedLight.directDiffuse *= (1.0 - 0.36 * openHoodTilt);",
          "#ifdef USE_CLEARCOAT",
          "  clearcoatSpecularIndirect *= (1.0 - 0.32 * paintGrazing) * (1.0 - 0.12 * openHoodTilt);",
          "  clearcoatSpecularDirect *= (1.0 - 0.44 * paintGrazing);",
          "#endif"
        ].join("\n"));
    };
    m.customProgramCacheKey = function () { return "gw_car_paint_weathered_v7"; };
    m.needsUpdate = true;
  }

  // The windshield reflects the dash, which the outside probe cannot see: it gets its own probe just inside the
  // glass, above the dash, with only the car's glass hidden.
  const WINDSHIELD = /^car_glass_windshield(_\d+)?$/;
  const CAR_GLAZING = /glass|grime/i;

  function createCarReflections(opts) {
    const THREE = opts.THREE;
    let probe = null;
    let windshieldProbe = null;
    let carRoot = null;
    let ready = Promise.resolve();
    const clonedCarMats = new Map();
    const ownedCarMats = [];

    function cloneForGarageCar(m) {
      if (m.userData && m.userData.garageCarProbeOwned) return m;
      if (clonedCarMats.has(m)) return clonedCarMats.get(m);
      const c = m.clone();
      c.onBeforeCompile = m.onBeforeCompile;
      c.customProgramCacheKey = m.customProgramCacheKey;
      if (m.userData && m.userData.pathTracerMaterial) c.userData.pathTracerMaterial = m.userData.pathTracerMaterial;
      c.userData.garageCarProbeOwned = true;
      clonedCarMats.set(m, c);
      ownedCarMats.push(c);
      return c;
    }

    function probeForCar() {
      if (!probe) {
        const c = new THREE.Box3().setFromObject(carRoot).getCenter(new THREE.Vector3());
        probe = createRoomProbe({ THREE: THREE, renderer: opts.renderer, scene: opts.scene, position: [c.x, 1.0, c.z], size: 256 });
      }
      return probe;
    }

    function windshieldMeshes() {
      const out = [];
      carRoot.traverse(function (o) {
        if (o.isMesh && WINDSHIELD.test(o.name) && o.material && /^gw_car_glass$/.test(o.material.name || "")) out.push(o);
      });
      return out;
    }

    function probeForWindshield(glass) {
      if (!windshieldProbe) {
        const b = new THREE.Box3();
        glass.forEach(function (o) { b.expandByObject(o); });
        const c = b.getCenter(new THREE.Vector3());
        const car = new THREE.Box3().setFromObject(carRoot).getCenter(new THREE.Vector3());
        // 0.3 m back from the glass's lower edge toward the cabin, 0.18 m above it: over the dash, below the roof.
        const back = new THREE.Vector3(car.x - c.x, 0, car.z - c.z).normalize().multiplyScalar(0.3);
        windshieldProbe = createRoomProbe({ THREE: THREE, renderer: opts.renderer, scene: opts.scene, position: [c.x + back.x, b.min.y + 0.18, c.z + back.z], size: 256 });
      }
      return windshieldProbe;
    }

    function capture() {
      if (!carRoot) return null;
      const tex = probeForCar().capture([carRoot]);
      const glass = windshieldMeshes();
      if (glass.length) {
        const glazing = [];
        carRoot.traverse(function (o) { if (o.isMesh && CAR_GLAZING.test((o.material && o.material.name || "") + " " + o.name)) glazing.push(o); });
        const wsTex = probeForWindshield(glass).capture(glazing);
        glass.forEach(function (o) {
          if (!o.userData.ownGlass) {
            const c = o.material.clone();
            c.userData.garageCarProbeOwned = true;
            ownedCarMats.push(c);
            o.material = c;
            o.userData.ownGlass = true;
          }
          o.material.envMap = wsTex;
          o.material.needsUpdate = true;
        });
      }
      // Clone shared CAR_REFLECTIVE materials before assigning the garage probe envMap so the prologue's cloned
      // copy of garage_car.glb keeps scene.environment (outdoor overcast sky) on its wing/rearview mirrors.
      carRoot.traverse(function (o) {
        if (!o.isMesh || !o.material || o.userData.ownGlass) return;
        const applyMat = function (m) {
          if (!m || !CAR_REFLECTIVE.test(m.name || "")) return m;
          const own = cloneForGarageCar(m);
          if (own.envMap !== tex) { own.envMap = tex; own.needsUpdate = true; }
          if (/^gw_car_mirror_glass$/i.test(own.name || "")) {
            own.metalness = 0.98;
            own.roughness = 0.025;
            own.envMapIntensity = 2.4;
            if (typeof own.emissiveIntensity === "number") own.emissiveIntensity = 0.0;
            own.needsUpdate = true;
          }
          return own;
        };
        if (Array.isArray(o.material)) o.material = o.material.map(applyMat);
        else o.material = applyMat(o.material);
      });
      return tex;
    }

    // Same contract as the dyno's: compile off the main thread, capture on the next frame.
    function captureWhenReady(root) {
      if (root) carRoot = root;
      if (!carRoot) return ready;
      ready = probeForCar().prepare().then(function () {
        return new Promise(function (resolve) {
          requestAnimationFrame(function () { capture(); resolve(); });
        });
      });
      return ready;
    }

    function dispose() {
      if (probe) probe.dispose();
      if (windshieldProbe) windshieldProbe.dispose();
      probe = null;
      windshieldProbe = null;
      clonedCarMats.clear();
      while (ownedCarMats.length) {
        const m = ownedCarMats.pop();
        if (m && typeof m.dispose === "function") m.dispose();
      }
    }

    return { capture: capture, captureWhenReady: captureWhenReady, whenReady: function () { return ready; }, dispose: dispose };
  }

  /*
   * The soft dark patch a standing body leaves on the floor under three overlapping shop lights. Each fixture's own
   * shadow of a body is real but faint (the other two fill it in: about 10 percent darker in linear light), and the
   * baked bounce light never sees the body at all. This patch stands in for both: occlusion of the floor's light
   * by the body, strongest under the feet and gone by about the body's width. Raster only (ptIgnore).
   * update(x, z, floorY, lift): lift is how far the body's lowest point is above the floor, in meters; the patch
   * spreads and fades as it rises (a seated body on a car seat, a crouch).
   */
  function createContactShadow(THREE, opts) {
    const o = opts || {};
    const N = 64;
    const px = new Uint8Array(N * N * 4);
    for (let y = 0; y < N; y++) {
      for (let x = 0; x < N; x++) {
        const u = (x + 0.5) / N * 2 - 1, v = (y + 0.5) / N * 2 - 1;
        const r = Math.min(1, Math.sqrt(u * u + v * v));
        const i = (y * N + x) * 4;
        px[i + 3] = Math.round(255 * Math.pow(1 - r * r, 1.5));
      }
    }
    const tex = new THREE.DataTexture(px, N, N, THREE.RGBAFormat);
    tex.magFilter = THREE.LinearFilter;
    tex.minFilter = THREE.LinearFilter;
    tex.needsUpdate = true;
    const strength = o.strength !== undefined ? o.strength : 0.65;
    const size = o.size || [0.9, 0.7];
    const mat = new THREE.MeshBasicMaterial({ color: 0x000000, map: tex, transparent: true, opacity: strength, depthWrite: false,
      polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2, toneMapped: false, fog: false });
    mat.name = "contact_shadow";
    const geo = new THREE.PlaneGeometry(1, 1);
    geo.rotateX(-Math.PI / 2);
    const mesh = new THREE.Mesh(geo, mat);
    mesh.name = "contact_shadow";
    mesh.castShadow = false;
    mesh.receiveShadow = false;
    mesh.renderOrder = 1;
    mesh.userData.ptIgnore = true;
    return {
      object: mesh,
      update: function (x, z, floorY, lift, yaw) {
        const h = Math.max(0, lift || 0);
        const spread = 1 + h * 0.8;
        mesh.position.set(x, floorY + 0.002, z);
        mesh.rotation.y = yaw || 0;
        mesh.scale.set(size[0] * spread, 1, size[1] * spread);
        mat.opacity = strength * Math.max(0, 1 - h / 0.9) / spread;
        mesh.visible = mat.opacity > 0.005;
      },
      dispose: function () { geo.dispose(); mat.dispose(); tex.dispose(); }
    };
  }

  return {
    install: install,
    createContactShadow: createContactShadow,
    createRoomProbe: createRoomProbe,
    createDynoReflections: createDynoReflections,
    createCarReflections: createCarReflections,
    weatherCarPaint: weatherCarPaint,
    FIXTURES: FIXTURES,
    LUMEN_SCALE: LUMEN_SCALE,
    WHITE_BALANCE_K: WHITE_BALANCE_K,
    kelvinRgb: kelvinRgb,
    rasterIntensity: rasterIntensity,
    areaLuminance: areaLuminance,
    ballastModulation: ballastModulation,
    ballastWarmth: ballastWarmth,
    createWindowDustMotes: createWindowDustMotes,
    createShopBeamDustMotes: createShopBeamDustMotes,
    LIGHTMAP_SCALE: LIGHTMAP_SCALE
  };
});
