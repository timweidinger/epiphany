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
  const DAWN_BACKPLATE = "assets/backplates/garage_window_dawn.jpg";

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
      }
    }

    const DAWN_BEAM_COLOR = 0xffc670;
    const DAWN_BEAM_OPACITY = 0.058;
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
        // the car roof so it creates a gentle volumetric light-shaft sheen without cutting a hard oval into the car.
        const d = FIXTURE_LIST.filter(function (f) { return f.kind === "sun"; })[0].aim;
        beam.position.set(WINDOW_CENTER[0] + 0.04, WINDOW_CENTER[1] + 0.22, WINDOW_CENTER[2]);
        beam.quaternion.setFromUnitVectors(beam.up.clone().set(0, -1, 0), beam.up.clone().set(d[0], d[1], d[2]).normalize());
        beam.scale.set(0.42, 0.46, 0.96);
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
    let lastRightBayWritten = rightBayNominal;
    let animElapsed = 0;
    let lastRenderMs = 0;
    const doorPanelMats = [];
    const ownedMaterials = [];
    const ownedGeometries = [];
    let shadowCapGroup = null;
    let shadowCapMat = null;
    let lockerBoxRestenciled = false;
    let assemblyVisePolished = false;

    const sunFixture = FIXTURE_LIST.filter(function (f) { return f.kind === "sun"; })[0];
    const dustMotes = createWindowDustMotes(THREE, sunFixture ? sunFixture.aim : [0.942, -0.334, 0.020]);
    if (dustMotes && scene && typeof scene.add === "function") scene.add(dustMotes.object);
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
    }

    function setBenchLamp(on) {
      benchLampOn = !!on;
      syncBenchLampVisuals();
      return benchLampOn;
    }

    function isBenchLampOn() {
      return benchLampOn;
    }

    function update(dt) {
      const step = typeof dt === "number" && isFinite(dt) && dt >= 0 ? Math.min(dt, 0.25) : 0;
      animElapsed += step;
      if (!lockerBoxRestenciled || !assemblyVisePolished) polishGarageProps(scene);
      if (dustMotes) dustMotes.update(animElapsed, lastMorning);
      if (sunDapple) sunDapple.update(animElapsed, lastMorning);
      if (exterior && typeof exterior.update === "function") exterior.update(animElapsed, lastMorning);
      const rb = lights.shop_right_bay;
      if (rb && rb.visible && rightBayNominal > 0) {
        // Respect external dimming (such as UV inspection mode) instead of fighting it.
        const externallyDimmed = rb.intensity < rightBayNominal * 0.5;
        if (!externallyDimmed) {
          const factor = ballastModulation(animElapsed);
          const nextIntensity = rightBayNominal * factor;
          rb.intensity = nextIntensity;
          lastRightBayWritten = nextIntensity;
          if (rightBayTubeMat && rightBayTubeMat.emissiveIntensity >= rightBayTubeBaseEmissive * 0.5) {
            rightBayTubeMat.emissiveIntensity = rightBayTubeBaseEmissive * factor;
          }
        }
      }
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
      if (scene) scene.environmentIntensity = ENVIRONMENT[lastMorning ? "dawn" : "night"];
      doorPanelMats.forEach(function (m) {
        if (scene && scene.environment) m.envMap = scene.environment;
        m.envMapIntensity = lastMorning ? 0.34 : 0.24;
        m.needsUpdate = true;
      });
      polishDynoScene(scene);
      polishGarageProps(scene);
      aimBeam(lastMorning);
      if (dustMotes) dustMotes.setTime(lastMorning);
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
    // clean live lighting and environment bounce instead of the static shell lightmap. Window glass and the unlit
    // exterior backplate are also excluded so they never sample black texels from the shell lightmap.
    const SHELL_BAKE_EXCLUDES = [
      "garage_door_panel_0", "garage_door_panel_1", "garage_door_panel_2", "garage_door_panel_3",
      "window_glass", "window_backdrop", "garage_window_exterior"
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
        if (!o.isMesh || !o.castShadow || !o.material) return;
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
      if (sceneHookInstalled && scene) {
        scene.onBeforeRender = prevSceneBeforeRender;
        sceneHookInstalled = false;
      }
      if (dustMotes) {
        if (dustMotes.object && dustMotes.object.parent) dustMotes.object.parent.remove(dustMotes.object);
        dustMotes.dispose();
      }
      if (sunDapple) {
        if (sunDapple.object && sunDapple.object.parent) sunDapple.object.parent.remove(sunDapple.object);
        sunDapple.dispose();
      }
      if (exterior && typeof exterior.dispose === "function") {
        exterior.dispose();
        exterior = null;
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
      rightBayTubeMat = null;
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

  // Subtle aged fluorescent ballast variation for shop_right_bay: brief gentle warm-up, faint 60 Hz beat shimmer,
  // and an occasional brief 240 ms dip every ~16.5 s (never stroby, bounded in [0.88, 1.0]).
  function ballastModulation(tSec) {
    const t = Math.max(0, tSec || 0);
    const warmup = t < 0.5 ? 0.92 + 0.08 * (t / 0.5) : 1.0;
    const hum = 1.0 - 0.006 * (0.5 + 0.5 * Math.sin(t * 23.0 + Math.sin(t * 3.7)));
    const period = 16.5;
    const phase = t % period;
    let dip = 1.0;
    if (phase > 11.2 && phase < 11.46) {
      const u = (phase - 11.2) / 0.26;
      dip = 1.0 - 0.09 * Math.sin(u * Math.PI) * (0.75 + 0.25 * Math.sin(u * Math.PI * 3.0));
    }
    return Math.max(0.88, Math.min(1.0, warmup * hum * dip));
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

  // The view out of the shell's window: a backplate outside the glass, so it shifts with the player's head as
  // a real view does. At dawn it is a CC0 photo of a backyard fence and trees under a morning sky (see
  // assets/backplates/README.md), framed so sky, trees and fence read naturally through all 4 panes. At night
  // it is a deep moonlit sky with subtle backyard silhouettes. The shell's own window_backdrop, a flat dark card
  // 0.33 m behind the glass, is hidden so it does not block the view.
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
    if (glass.material && !Array.isArray(glass.material)) {
      glass.material.transparent = true;
      glass.material.opacity = 0.16;
      glass.material.transmission = 0.0;
      glass.material.roughness = 0.08;
      glass.material.depthWrite = false;
      glass.material.envMapIntensity = 0.55;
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
    const w = span * 3.1, h = s.y * 3.2;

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
      sky.addColorStop(0.64, "#132238");
      sky.addColorStop(0.84, "#1b293b");
      sky.addColorStop(1.00, "#0b1119");
      g.fillStyle = sky; g.fillRect(0, 0, W, H);

      // Subtle atmospheric moonlight diffusion + thin autumn stratus wisps across the upper sky.
      const moon = g.createRadialGradient(265, 112, 10, 265, 112, 320);
      moon.addColorStop(0.00, "rgba(150,182,220,0.22)");
      moon.addColorStop(0.45, "rgba(88,122,168,0.10)");
      moon.addColorStop(1.00, "rgba(88,122,168,0)");
      g.fillStyle = moon; g.fillRect(0, 0, W, H * 0.78);

      for (let ci = 0; ci < 9; ci++) {
        const cx = 80 + ci * 110 + (rnd() - 0.5) * 60;
        const cy = 75 + rnd() * 145;
        const rx = 95 + rnd() * 110;
        const ry = 10 + rnd() * 18;
        const cloud = g.createRadialGradient(cx, cy, 4, cx, cy, rx);
        cloud.addColorStop(0.0, "rgba(62,88,124,0.11)");
        cloud.addColorStop(0.6, "rgba(42,64,96,0.05)");
        cloud.addColorStop(1.0, "rgba(42,64,96,0)");
        g.fillStyle = cloud;
        g.beginPath(); g.ellipse(cx, cy, rx, ry, (rnd() - 0.5) * 0.08, 0, Math.PI * 2); g.fill();
      }

      // Faint autumn stars scattered in the upper deep-indigo sky.
      for (let si = 0; si < 42; si++) {
        const sx = 24 + rnd() * (W - 48);
        const sy = 16 + rnd() * 195;
        const sr = 0.7 + rnd() * 1.1;
        g.fillStyle = "rgba(205,222,245," + (0.14 + rnd() * 0.30).toFixed(2) + ")";
        g.beginPath(); g.ellipse(sx, sy, sr, sr, 0, 0, Math.PI * 2); g.fill();
      }

      // Helper: irregular multi-cluster tree canopy silhouette (natural foliage crown, never a geometric oval blob).
      function drawTreeCrown(cx, cy, spanX, spanY, color, clusters) {
        g.fillStyle = color;
        for (let k = 0; k < clusters; k++) {
          const ang = (k / clusters) * Math.PI * 2 + rnd() * 0.6;
          const dist = Math.pow(rnd(), 0.72);
          const bx = cx + Math.cos(ang) * spanX * dist;
          const by = cy + Math.sin(ang) * spanY * dist * 0.85;
          const rx = (10 + rnd() * 24) * (1.15 - 0.45 * dist);
          const ry = (8 + rnd() * 18) * (1.15 - 0.45 * dist);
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
        g.fillRect(cx - 4, baseY - 26, 8, 42);
      }

      // Far misty autumn treeline ridge positioned cleanly across the visible center panes of the garage window.
      g.fillStyle = "#0b1320";
      g.beginPath(); g.moveTo(0, H); g.lineTo(0, 272);
      for (let x = 0; x <= W; x += 24) {
        const ridge = 266 + Math.sin(x * 0.014) * 14 + Math.cos(x * 0.032) * 10 + (rnd() - 0.5) * 12;
        g.lineTo(x, ridge);
      }
      g.lineTo(W, H); g.fill();
      drawPine(330, 178, 305, 28, "#0a121f");
      drawPine(380, 196, 308, 24, "#0b1320");
      drawPine(648, 174, 306, 30, "#0a121f");
      drawPine(702, 198, 310, 24, "#0b1320");
      drawTreeCrown(458, 244, 62, 34, "#0b1320", 26);
      drawTreeCrown(522, 248, 52, 30, "#0a121f", 22);

      // Distant neighbor house silhouette tucked beyond the backyard trees + ONE tiny warm amber porch light
      // framed naturally in the visible right-center pane of the garage window.
      g.fillStyle = "#070c14";
      g.beginPath();
      g.moveTo(518, 266); g.lineTo(568, 238); g.lineTo(618, 266);
      g.lineTo(618, 336); g.lineTo(518, 336); g.fill();
      g.fillRect(596, 240, 9, 22); // distant chimney
      // Subtle warm glow on the porch eave and one tiny distant warm amber porch light (the sole warm note outdoors).
      const px = 574, py = 282;
      const porchHalo = g.createRadialGradient(px, py, 2, px, py, 44);
      porchHalo.addColorStop(0.00, "rgba(255,188,92,0.72)");
      porchHalo.addColorStop(0.24, "rgba(246,152,56,0.34)");
      porchHalo.addColorStop(0.60, "rgba(205,112,38,0.10)");
      porchHalo.addColorStop(1.00, "rgba(205,112,38,0)");
      g.fillStyle = porchHalo; g.fillRect(px - 48, py - 48, 96, 96);
      g.fillStyle = "rgba(226,148,66,0.18)";
      g.fillRect(px - 14, py + 2, 28, 24);
      g.fillStyle = "#ffebb8";
      g.beginPath(); g.ellipse(px, py, 3.2, 3.6, 0, 0, Math.PI * 2); g.fill();

      // Nearer Michigan backyard autumn maple/oak silhouettes framing left and right panes with organic branching.
      g.fillStyle = "#05080f";
      g.fillRect(364, 212, 12, 165);
      g.fillRect(674, 206, 13, 175);
      g.beginPath(); g.moveTo(370, 250); g.lineTo(432, 204); g.lineTo(437, 210); g.lineTo(376, 258); g.fill();
      g.beginPath(); g.moveTo(680, 244); g.lineTo(620, 198); g.lineTo(615, 204); g.lineTo(674, 254); g.fill();
      drawTreeCrown(382, 194, 72, 48, "#05080f", 38);
      drawTreeCrown(442, 216, 48, 32, "#060a12", 24);
      drawTreeCrown(678, 188, 76, 52, "#05080f", 40);
      drawTreeCrown(622, 212, 46, 30, "#060a12", 24);
      drawTreeCrown(260, 214, 86, 58, "#05080f", 34);
      drawTreeCrown(790, 214, 86, 58, "#05080f", 34);

      // Low backyard wood privacy fence along the lower window sill with natural plank seams.
      g.fillStyle = "#05070c";
      for (let fx = 0; fx < W; fx += 16) {
        const fh = 186 + Math.floor((rnd() - 0.5) * 6);
        g.fillRect(fx, H - fh, 13, fh);
      }
      g.fillRect(0, H - 166, W, 5);
      g.fillRect(0, H - 118, W, 6);

      const t = new THREE.CanvasTexture(cv);
      if (THREE.SRGBColorSpace) t.colorSpace = THREE.SRGBColorSpace;
      return t;
    }
    const nightTex = paintNight();
    let mat = null;
    const dayTex = new THREE.TextureLoader().load(DAWN_BACKPLATE, function (tex) {
      if (THREE.SRGBColorSpace) tex.colorSpace = THREE.SRGBColorSpace;
      tex.needsUpdate = true;
      if (mat) mat.needsUpdate = true;
    });
    if (THREE.SRGBColorSpace) dayTex.colorSpace = THREE.SRGBColorSpace;
    mat = new THREE.MeshBasicMaterial({ name: "garage_window_exterior", map: dayTex, fog: false, side: THREE.DoubleSide });
    mat.userData.act1NoDim = true;
    if (backdrop) {
      backdrop.visible = false;
      backdrop.userData.skipLightmap = true;
    }
    const geo = new THREE.PlaneGeometry(w, h);
    const mesh = new THREE.Mesh(geo, mat);
    mesh.name = "garage_window_exterior";
    mesh.position.copy(c).addScaledVector(outward, 2.4);
    // Shift slightly down so bright morning sky, tree canopy and backyard fence all frame naturally through the 4 panes.
    mesh.position.y = c.y - 0.06;
    mesh.lookAt(c.x, mesh.position.y, c.z);
    mesh.castShadow = false;
    mesh.receiveShadow = false;
    mesh.userData.skipLightmap = true;
    const basePos = mesh.position.clone();
    glass.parent.attach(mesh);
    const localBasePos = mesh.position.clone();
    let isDawnState = false;
    return {
      mesh: mesh,
      setTime: function (isMorning) {
        isDawnState = !!isMorning;
        mat.map = isDawnState ? dayTex : nightTex;
        // Calibrated for GARAGE_EXPOSURE.morning (2.8) so morning sky, trees and fence glow with low-angle sunrise
        // warmth without blowing white, while night reads as a subtle moonlit dark sky rather than flat black.
        if (isDawnState) mat.color.setRGB(1.34, 1.00, 0.62);
        else mat.color.setRGB(0.46, 0.44, 0.48);
        if (!isDawnState) mesh.position.copy(localBasePos);
        mat.needsUpdate = true;
      },
      update: function (elapsed, isMorning) {
        if (!isMorning) return;
        // Gentle cold-morning leaf-breeze sway & soft foliage-filtered sunlight shimmer outside the west window.
        const t = elapsed || 0;
        const swayZ = Math.sin(t * 0.72) * 0.018 + Math.sin(t * 1.63 + 1.1) * 0.007;
        const swayY = Math.sin(t * 0.54 + 0.6) * 0.006;
        mesh.position.set(localBasePos.x, localBasePos.y + swayY, localBasePos.z + swayZ);
        const shimmer = 1.0 + 0.028 * Math.sin(t * 1.18) + 0.014 * Math.sin(t * 2.41 + 0.9);
        mat.color.setRGB(1.34 * shimmer, 1.00 * shimmer, 0.62 * shimmer);
      },
      dispose: function () {
        if (mesh.parent) mesh.parent.remove(mesh);
        geo.dispose();
        mat.dispose();
        dayTex.dispose();
        nightTex.dispose();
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

  // The car is a 15-year-old daily driver parked outside most of its life: the clear coat on the upward-facing
  // panels (hood, roof, trunk lid) is sun-faded and lightly oxidized, so it is rougher and thinner in blotches
  // while keeping its deep dark green pigment (the baked texture already carries the dust and mild fade; pulling
  // back the pale dust wash in map_fragment keeps both diffuse and metallic specular rich dark green under the
  // close overhead shop fixture).
  function weatherCarPaint(THREE, m) {
    if (!m || m.userData.weathered) return;
    m.userData.weathered = true;
    m.envMapIntensity = 0.38;
    if (typeof m.clearcoatRoughness === "number") m.clearcoatRoughness = Math.max(m.clearcoatRoughness, 0.20);
    m.onBeforeCompile = function (shader) {
      shader.vertexShader = shader.vertexShader
        .replace("#include <common>", "#include <common>\nvarying vec3 vPaintUp;\nvarying vec3 vPaintPos;")
        .replace("#include <beginnormal_vertex>", "#include <beginnormal_vertex>\nvPaintUp = objectNormal;\nvPaintPos = position;");
      shader.fragmentShader = shader.fragmentShader
        .replace("#include <common>", "#include <common>\nvarying vec3 vPaintUp;\nvarying vec3 vPaintPos;\n" + BRICK_NOISE.replace("varying vec3 vBrickWorld;", ""))
        .replace("#include <map_fragment>", [
          "#include <map_fragment>",
          "float paintUp = smoothstep(0.35, 0.78, normalize(vPaintUp).y);",
          "diffuseColor.rgb *= mix(vec3(1.0), vec3(0.36, 0.48, 0.42), paintUp);"
        ].join("\n"))
        .replace("#include <roughnessmap_fragment>", blurredChunk(THREE, "roughnessmap_fragment", "texture2D( roughnessMap, vRoughnessMapUv"))
        .replace("#include <metalnessmap_fragment>", blurredChunk(THREE, "metalnessmap_fragment", "texture2D( metalnessMap, vMetalnessMapUv"))
        .replace("#include <lights_physical_fragment>", [
          blurredChunk(THREE, "lights_physical_fragment", "texture2D( clearcoatMap, vClearcoatMapUv"),
          "float paintBlotch = brickFbm(vPaintPos.xz * 3.0 + vPaintPos.y * 1.7);",
          "float paintSun = paintUp * smoothstep(0.25, 0.7, paintBlotch);",
          "material.clearcoatRoughness = mix(material.clearcoatRoughness, 0.42, paintSun);",
          "material.clearcoat *= 1.0 - 0.60 * paintUp;",
          "material.roughness = mix(material.roughness, min(0.68, material.roughness + 0.10), paintSun);"
        ].join("\n"));
    };
    m.customProgramCacheKey = function () { return "gw_car_paint_weathered_v3"; };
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
    createWindowDustMotes: createWindowDustMotes,
    LIGHTMAP_SCALE: LIGHTMAP_SCALE
  };
});
