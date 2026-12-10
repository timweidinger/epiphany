/* Epiphany prologue: the Halvorsen Stamping plant (employee lot first). Its own scene, lights and lookdev
 * pipeline, mounted over the game the same way the depot lot is. Story flow and input belong to the story and
 * controls modules; this module loads the spaces, places the cars, lights them and renders. */
(function (root, factory) {
  const api = factory(root);
  if (typeof module === "object" && module.exports) module.exports = api;
  root.EPIPHANY_PLANT_3D = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (root) {
  "use strict";

  const SPACES = Object.freeze({
    lot: Object.freeze({
      glb: "assets/plant_lot.glb",
      contract: "assets/plant_lot.json",
      collision: "assets/plant_lot_collision.json",
      rootNode: "plant_lot"
    }),
    interior: Object.freeze({
      glb: "assets/plant_interior.glb",
      contract: "assets/plant_interior.json",
      collision: "assets/plant_interior_collision.json",
      rootNode: "plant_interior",
      lighting: "fluorescent",
      car: false
    })
  });

  // Player's car (epi-garage's model) and, until the lot has its own background cars, preview stand-ins.
  const CAR_GLB = "assets/garage_car.glb";
  const CAR_EXTERIOR_DROP = ["car_interior", "car_engine_bay", "hood_prop_rod", "car_bay_core_support", "car_bay_cowl",
    "car_bay_strut_tower_l", "car_bay_strut_tower_r", "car_intake", "car_subframe", "car_exhaust", "car_underbody"];

  // Lighting per time of day. Intensities are in candela (three.js physical units) and chosen against the
  // grade's exposure: pre-dawn is HPS sodium on wet asphalt under a deep blue sky; morning is flat overcast.
  const LIGHTING = Object.freeze({
    dawn: Object.freeze({
      sky: { url: "assets/ibl/ibl_plant_dawn.hdr", hdrExposure: 0.05, backgroundIntensity: 1.0, environmentIntensity: 0.55 },
      hemi: { sky: 0x3a4f78, ground: 0x14110e, intensity: 0.16 },
      pole: { color: 0xff9a45, intensity: 850, angle: 1.25, penumbra: 1.0, distance: 46, decay: 2 },
      wallPack: { color: 0xffa452, intensity: 190, angle: 1.2, penumbra: 0.85, distance: 22, decay: 2 },
      doorLamp: { color: 0xffd3a0, intensity: 9, distance: 8, decay: 2 },
      sun: null,
      puddle: { roughness: 0.2, envMapIntensity: 0.3 },
      fog: { color: 0x1b2333, density: 0.0042 },
      emissiveScale: 1.0,
      grade: { exposure: 1.0 }
    }),
    morning: Object.freeze({
      sky: { url: "assets/ibl/ibl_plant_dawn.hdr", hdrExposure: 0.9, backgroundIntensity: 1.0, environmentIntensity: 0.75 },
      hemi: { sky: 0xc9d4e0, ground: 0x6a6660, intensity: 0.6 },
      pole: null,
      wallPack: null,
      doorLamp: null,
      // About 9:40 AM in mid-October near Detroit: the sun is low in the southeast behind thin overcast.
      sun: { color: 0xf2efe8, intensity: 4.5, dir: [0.62, 0.42, 0.66] },
      puddle: { roughness: 0.35, envMapIntensity: 0.15 },
      fog: { color: 0xc3c8cc, density: 0.0040 },
      emissiveScale: 0.25,
      grade: { exposure: 1.0 }
    }),
    // Inside: 2 x 4 prismatic troffers with three cool-white T8 tubes each, nothing else. The factory-floor HDR
    // only feeds reflections; the background is the dark lot seen through the door lite.
    fluorescent: Object.freeze({
      sky: { url: "assets/ibl/ibl_factory_floor.hdr", hdrExposure: 0.28, background: 0x0c111b, environmentIntensity: 0.15 },
      hemi: { sky: 0xe6eef0, ground: 0x5d5a52, intensity: 0.12 },
      troffer: { color: 0xe9f1ff, intensity: 8, distance: 9, decay: 2 },
      sun: null,
      puddle: { roughness: 0.2, envMapIntensity: 0.3 },
      fog: null,
      emissiveScale: 1.0,
      grade: { exposure: 1.0 }
    })
  });

  function createPlant3D(opts) {
    const THREE = root.THREE;
    const renderer = opts.renderer;
    const PERF = root.EPIPHANY_PERF || null;
    const LOOKDEV = root.EPIPHANY_LOOKDEV || null;

    let mounted = false;
    let scene = null;
    let camera = null;
    let pipeline = null;
    let spaceRoot = null;
    let carRoot = null;
    let parkedRoot = null;
    let contract = null;
    let collision = null;
    let skyTex = null;
    let timeOfDay = "dawn";
    let lights = [];
    let saved = null;
    let status = { space: null, glbLoaded: false, carLoaded: false, parked: 0, error: null };
    const owned = { geos: new Set(), mats: new Set(), texs: new Set() };

    function loadGlb(url) {
      return new Promise(function (resolve, reject) {
        if (PERF && PERF.sharedAssetCache && PERF.sharedAssetCache.loadGlbCached) {
          PERF.sharedAssetCache.loadGlbCached(THREE, url, resolve, reject);
        } else {
          const loader = new THREE.GLTFLoader();
          if (THREE.DRACOLoader) {
            const d = new THREE.DRACOLoader();
            d.setDecoderPath("vendor/draco/");
            loader.setDRACOLoader(d);
          }
          loader.load(url, resolve, undefined, reject);
        }
      });
    }

    function fetchJson(url) {
      return fetch(url).then(function (r) {
        if (!r.ok) throw new Error(url + ": " + r.status);
        return r.json();
      });
    }

    function track(obj) {
      obj.traverse(function (o) {
        if (o.geometry) owned.geos.add(o.geometry);
        const mats = Array.isArray(o.material) ? o.material : o.material ? [o.material] : [];
        mats.forEach(function (m) {
          owned.mats.add(m);
          ["map", "normalMap", "roughnessMap", "metalnessMap", "aoMap", "emissiveMap", "alphaMap"].forEach(function (k) {
            if (m[k] && m[k].isTexture) owned.texs.add(m[k]);
          });
        });
      });
    }

    // Material fixes the glTF format cannot express: cutout alpha, decals that must not z-fight, emissive scale.
    function prepareMaterials(obj) {
      const maxAniso = renderer.capabilities && renderer.capabilities.getMaxAnisotropy ? Math.min(8, renderer.capabilities.getMaxAnisotropy()) : 4;
      obj.traverse(function (o) {
        if (!o.isMesh) return;
        o.receiveShadow = true;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        mats.forEach(function (m) {
          const n = (m.name || "").toLowerCase();
          ["map", "normalMap", "roughnessMap", "metalnessMap", "aoMap"].forEach(function (k) {
            if (m[k] && m[k].isTexture) m[k].anisotropy = maxAniso;
          });
          if (n.endsWith("_cutout")) {
            m.transparent = false;
            m.alphaTest = 0.5;
            m.depthWrite = true;
            m.polygonOffset = true;
            m.polygonOffsetFactor = -1;
            m.polygonOffsetUnits = -2;
          } else if (n === "pl_oil_stain") {
            m.transparent = true;
            m.depthWrite = false;
            m.polygonOffset = true;
            m.polygonOffsetFactor = -2;
            m.polygonOffsetUnits = -4;
          } else if (n === "pl_wireglass") {
            m.transparent = true;
            m.depthWrite = false;
          } else if (n === "pi_glass") {
            // Clear glazing: mostly see-through, the troffers glint on it.
            m.transparent = true;
            m.opacity = 0.18;
            m.depthWrite = false;
          } else if (n === "pl_puddle") {
            // A thin film of water: the asphalt shows through, the sky and the lamps reflect at a glance.
            m.transparent = true;
            m.opacity = 0.82;
            m.depthWrite = false;
            m.roughness = LIGHTING[timeOfDay].puddle.roughness;
            m.envMapIntensity = LIGHTING[timeOfDay].puddle.envMapIntensity;
            m.polygonOffset = true;
            m.polygonOffsetFactor = -1;
            m.polygonOffsetUnits = -1;
          }
          if (m.emissive && (m.emissiveMap || m.emissive.getHex() !== 0)) {
            if (m.userData.baseEmissiveIntensity === undefined) m.userData.baseEmissiveIntensity = m.emissiveIntensity;
          }
          m.needsUpdate = true;
        });
        // Casters: solid things above the ground.
        const name = o.name || "";
        o.castShadow = !/asphalt|lines|stencil|puddle|oil|grass|road|patches|crack|sidewalk|tree|far_buildings|joints|curb_paint|wall_lights|press_bay_lights|sign_face/.test(name);
      });
    }

    function applyEmissiveScale(obj, k) {
      obj.traverse(function (o) {
        if (!o.isMesh) return;
        (Array.isArray(o.material) ? o.material : [o.material]).forEach(function (m) {
          if (m.userData.baseEmissiveIntensity !== undefined) m.emissiveIntensity = m.userData.baseEmissiveIntensity * k;
        });
      });
    }

    function clearLights() {
      lights.forEach(function (l) {
        if (l.shadow && l.shadow.map) l.shadow.map.dispose();
        if (l.target && l.target.parent) l.target.parent.remove(l.target);
        if (l.parent) l.parent.remove(l);
        if (l.dispose) l.dispose();
      });
      lights = [];
    }

    // Lights hang on the Empties the builder placed (pole heads, wall packs, the bell light over the door).
    function buildLights() {
      clearLights();
      const L = LIGHTING[timeOfDay];
      const hemi = new THREE.HemisphereLight(L.hemi.sky, L.hemi.ground, L.hemi.intensity);
      scene.add(hemi);
      lights.push(hemi);
      scene.fog = L.fog ? new THREE.FogExp2(L.fog.color, L.fog.density) : null;
      if (L.sun) {
        const sun = new THREE.DirectionalLight(L.sun.color, L.sun.intensity);
        sun.position.set(L.sun.dir[0] * 80 - 5, L.sun.dir[1] * 80, L.sun.dir[2] * 80 + 15);
        sun.target.position.set(-5, 0, 15);
        sun.castShadow = true;
        sun.shadow.mapSize.set(4096, 4096);
        sun.shadow.radius = 6;
        sun.shadow.bias = -0.0003;
        sun.shadow.normalBias = 0.03;
        const sc = sun.shadow.camera;
        sc.left = -60; sc.right = 60; sc.top = 45; sc.bottom = -45; sc.near = 10; sc.far = 220;
        scene.add(sun);
        scene.add(sun.target);
        lights.push(sun);
      }
      if (!spaceRoot) return;
      const v = new THREE.Vector3();
      // Shadows only from the lights over the walk from the car to the door (cost).
      const shadowPoles = { plant_lot_pole_light_2: true, plant_lot_pole_light_3: true };
      spaceRoot.traverse(function (o) {
        const n = o.name || "";
        let spec = null, kind = null;
        if (/^plant_lot_pole_light_\d+$/.test(n)) { spec = L.pole; kind = "pole"; }
        else if (/^plant_lot_wall_light_\d+$/.test(n)) { spec = L.wallPack; kind = "wall"; }
        if (spec) {
          o.getWorldPosition(v);
          const s = new THREE.SpotLight(spec.color, spec.intensity, spec.distance, spec.angle, spec.penumbra, spec.decay);
          s.position.copy(v);
          // Shoebox heads throw forward along their arm; wall packs throw out into the lot.
          const aimZ = kind === "wall" ? 5.0 : 4.5 * (o.userData && o.userData.aimZ ? o.userData.aimZ : 0);
          s.target.position.set(v.x, 0, v.z + aimZ);
          if (shadowPoles[n]) {
            s.castShadow = true;
            s.shadow.mapSize.set(2048, 2048);
            s.shadow.bias = -0.0004;
            s.shadow.normalBias = 0.02;
            s.shadow.camera.near = 0.5;
            s.shadow.camera.far = 40;
          }
          scene.add(s);
          scene.add(s.target);
          lights.push(s);
        }
        if (/^plant_int_light_\d+$/.test(n) && L.troffer) {
          o.getWorldPosition(v);
          const t = new THREE.PointLight(L.troffer.color, L.troffer.intensity, L.troffer.distance, L.troffer.decay);
          t.position.set(v.x, v.y - 0.15, v.z);
          scene.add(t);
          lights.push(t);
        }
        if (n === "plant_lot_door_light_lamp" && L.doorLamp) {
          o.getWorldPosition(v);
          const p = new THREE.PointLight(L.doorLamp.color, L.doorLamp.intensity, L.doorLamp.distance, L.doorLamp.decay);
          p.position.copy(v);
          scene.add(p);
          lights.push(p);
        }
      });
      applyEmissiveScale(spaceRoot, L.emissiveScale);
    }

    function loadSky() {
      const L = LIGHTING[timeOfDay];
      if (!LOOKDEV || !LOOKDEV.loadHdrEquirectTexture) return Promise.resolve();
      return LOOKDEV.loadHdrEquirectTexture({ THREE: THREE, renderer: renderer, url: L.sky.url, hdrExposure: L.sky.hdrExposure, maxRadiance: 64 })
        .then(function (res) {
          const tex = res && res.texture;
          if (!tex || !scene) return;
          if (skyTex) skyTex.dispose();
          skyTex = tex;
          if (L.sky.background !== undefined) scene.background = new THREE.Color(L.sky.background);
          else {
            scene.background = tex;
            scene.backgroundIntensity = L.sky.backgroundIntensity;
          }
          const pm = new THREE.PMREMGenerator(renderer);
          const rt = pm.fromEquirectangular(tex);
          pm.dispose();
          if (scene.environment && scene.environment.dispose) scene.environment.dispose();
          scene.environment = rt.texture;
          scene.environmentIntensity = L.sky.environmentIntensity;
        })
        .catch(function (e) { status.error = String(e); });
    }

    function placePlayerCar(gltf) {
      carRoot = gltf.scene;
      const prop = carRoot.getObjectByName("prop_car");
      const hood = carRoot.getObjectByName("car_hood");
      if (hood) hood.quaternion.identity();
      const rod = carRoot.getObjectByName("hood_prop_rod");
      if (rod) rod.visible = false;
      const spot = contract.playerCar.pos;
      const off = prop ? prop.position : new THREE.Vector3();
      carRoot.position.set(spot[0] - off.x, 0, spot[2] - off.z);
      prepareCar(carRoot);
      scene.add(carRoot);
      track(carRoot);
      status.carLoaded = true;
    }

    // Parked with the engine off: no lamp glows, no transmission pass for the glass.
    function prepareCar(obj) {
      obj.traverse(function (o) {
        if (!o.isMesh) return;
        o.castShadow = true;
        o.receiveShadow = true;
        (Array.isArray(o.material) ? o.material : [o.material]).forEach(function (m) {
          if (/lamp|bulb|lens/.test(m.name || "") && m.emissive) m.emissiveIntensity = 0;
          if ((m.name || "").indexOf("glass") !== -1) {
            m.transmission = 0;
            m.transparent = true;
            m.opacity = Math.min(m.opacity, 0.35);
            m.depthWrite = false;
          }
        });
      });
    }

    // Preview stand-ins for the parked cars: the Alder's exterior, repainted. Not for release (see handoff).
    function placeParkedPreview(gltf) {
      if (!contract || !contract.parkedCars) return;
      const template = gltf.scene.clone(true);
      CAR_EXTERIOR_DROP.forEach(function (n) {
        let x = template.getObjectByName(n);
        while (x) { x.parent.remove(x); x = template.getObjectByName(n); }
      });
      const hood = template.getObjectByName("car_hood");
      if (hood) hood.quaternion.identity();
      const prop = template.getObjectByName("prop_car");
      const off = prop ? prop.position.clone() : new THREE.Vector3();
      parkedRoot = new THREE.Group();
      parkedRoot.name = "plant_lot_parked_preview";
      const paintCache = {};
      contract.parkedCars.forEach(function (c) {
        const car = template.clone(true);
        let paint = paintCache[c.paint];
        car.traverse(function (o) {
          if (!o.isMesh) return;
          const mats = Array.isArray(o.material) ? o.material : [o.material];
          o.material = mats.map(function (m) {
            if (m.name === "gw_car_paint" || m.name === "gw_eng_body_paint") {
              if (!paint) {
                paint = m.clone();
                paint.color = new THREE.Color(c.paint).convertSRGBToLinear().multiplyScalar(2.2);
                paintCache[c.paint] = paint;
                owned.mats.add(paint);
              }
              return paint;
            }
            return m;
          });
          if (o.material.length === 1) o.material = o.material[0];
          o.castShadow = true;
          o.receiveShadow = true;
        });
        const g = new THREE.Group();
        const yaw = THREE.MathUtils.degToRad(c.yawDeg);
        car.position.set(-off.x, 0, -off.z);
        g.add(car);
        g.position.set(c.pos[0], 0, c.pos[2]);
        g.rotation.y = -yaw;
        parkedRoot.add(g);
      });
      prepareCar(parkedRoot);
      // About 120 meshes per car: batch them by material so the lot costs tens of draws, not thousands.
      if (PERF && PERF.mergeStaticSceneGroups) PERF.mergeStaticSceneGroups(parkedRoot, { THREE: THREE, trackGeo: function (g) { owned.geos.add(g); } });
      scene.add(parkedRoot);
      status.parked = contract.parkedCars.length;
    }

    function initPipeline() {
      const pr = Math.min(window.devicePixelRatio || 1, 1.5);
      renderer.setPixelRatio(pr);
      if (!LOOKDEV || !LOOKDEV.createCameraOpticsPipeline) return;
      const L = LIGHTING[timeOfDay];
      pipeline = LOOKDEV.createCameraOpticsPipeline({
        THREE: THREE,
        renderer: renderer,
        scene: scene,
        camera: camera,
        width: window.innerWidth,
        height: window.innerHeight,
        pixelRatio: pr,
        preset: "depot_lot",
        universalPbr: false,
        photoIbl: false,
        overrides: { dof: { focusDistance: 6.0, apertureRange: 1.4 }, grade: L.grade }
      });
    }

    function mount(space, mountOpts) {
      if (mounted) return Promise.resolve(status);
      const def = SPACES[space || "lot"];
      if (!def) return Promise.reject(new Error("unknown plant space " + space));
      timeOfDay = def.lighting || (mountOpts && mountOpts.timeOfDay) || "dawn";
      mounted = true;
      status = { space: space || "lot", glbLoaded: false, carLoaded: false, parked: 0, error: null };
      saved = {
        pixelRatio: renderer.getPixelRatio(),
        toneMapping: renderer.toneMapping,
        exposure: renderer.toneMappingExposure,
        colorSpace: renderer.outputColorSpace,
        shadowEnabled: renderer.shadowMap.enabled,
        shadowType: renderer.shadowMap.type,
        shadowAuto: renderer.shadowMap.autoUpdate
      };
      renderer.setRenderTarget(null);
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.0;
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = THREE.PCFShadowMap;
      renderer.shadowMap.autoUpdate = true;

      scene = new THREE.Scene();
      scene.name = "plant_" + status.space;
      camera = new THREE.PerspectiveCamera(56, window.innerWidth / window.innerHeight, 0.05, 420);
      camera.rotation.order = "YXZ";
      camera.position.set(-22.4, 1.66, 22.0);
      initPipeline();

      return Promise.all([fetchJson(def.contract), loadGlb(def.glb), fetchJson(def.collision).catch(function () { return null; }), loadSky()])
        .then(function (res) {
          if (!mounted) return status;
          contract = res[0];
          collision = res[2];
          spaceRoot = res[1].scene;
          prepareMaterials(spaceRoot);
          // Everything but the doors (hinge Empties carry an open angle) is static: batch it by material.
          spaceRoot.traverse(function (o) {
            const u = o.userData || {};
            if (u.openDeg !== undefined || u.openYawDeg !== undefined) u.noMerge = true;
          });
          if (PERF && PERF.mergeStaticSceneGroups) PERF.mergeStaticSceneGroups(spaceRoot, { THREE: THREE, keepNames: true, trackGeo: function (g) { owned.geos.add(g); } });
          scene.add(spaceRoot);
          track(spaceRoot);
          status.glbLoaded = true;
          buildLights();
          if (scene.userData) scene.userData.__depthPrePassDirty = true;
          if (def.car === false) return status;
          return loadGlb(CAR_GLB).then(function (car) {
            if (!mounted) return status;
            placePlayerCar(car);
            if (opts.previewParkedCars !== false) placeParkedPreview(car);
            return status;
          }, function (e) { status.error = "car: " + e; return status; });
        })
        .catch(function (e) { status.error = String(e); return status; })
        .then(function () { status.ready = mounted; return status; });
    }

    function unmount() {
      if (!mounted) return;
      mounted = false;
      clearLights();
      if (pipeline && pipeline.dispose) pipeline.dispose();
      pipeline = null;
      owned.geos.forEach(function (g) { g.dispose(); });
      owned.mats.forEach(function (m) { m.dispose(); });
      owned.texs.forEach(function (t) { t.dispose(); });
      owned.geos.clear(); owned.mats.clear(); owned.texs.clear();
      if (skyTex) skyTex.dispose();
      if (scene && scene.environment && scene.environment.dispose) scene.environment.dispose();
      skyTex = null;
      scene = null; camera = null; spaceRoot = null; carRoot = null; parkedRoot = null;
      if (saved) {
        renderer.setPixelRatio(saved.pixelRatio);
        renderer.toneMapping = saved.toneMapping;
        renderer.toneMappingExposure = saved.exposure;
        renderer.outputColorSpace = saved.colorSpace;
        renderer.shadowMap.enabled = saved.shadowEnabled;
        renderer.shadowMap.type = saved.shadowType;
        renderer.shadowMap.autoUpdate = saved.shadowAuto;
      }
    }

    function tickAndRender(dt, elapsed) {
      if (!mounted || !scene) return;
      if (pipeline) {
        pipeline.render(dt, elapsed);
      } else {
        renderer.render(scene, camera);
      }
    }

    // Camera pose for proofs and for the story's fixed shots: yaw 0 looks toward -z (the plant).
    function setView(x, y, z, yawRad, pitchRad, focus) {
      if (!camera) return;
      camera.position.set(x, y, z);
      camera.rotation.set(pitchRad || 0, yawRad || 0, 0, "YXZ");
      if (pipeline && pipeline.setFocusImmediate) pipeline.setFocusImmediate(focus || 6.0);
    }

    function resize(w, h) {
      if (!camera) return;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      if (pipeline && pipeline.setSize) pipeline.setSize(w, h);
    }

    return {
      mount: mount,
      unmount: unmount,
      isMounted: function () { return mounted; },
      tickAndRender: tickAndRender,
      setView: setView,
      resize: resize,
      getScene: function () { return scene; },
      getCamera: function () { return camera; },
      getContract: function () { return contract; },
      getCollision: function () { return collision; },
      // One frame with the counters held across every pass: draw calls and triangles for the whole pipeline.
      measureFrame: function () {
        if (!scene) return null;
        const info = renderer.info;
        info.autoReset = false;
        info.reset();
        tickAndRender(0, 0);
        const out = { calls: info.render.calls, triangles: info.render.triangles, geometries: info.memory.geometries, textures: info.memory.textures,
          programs: info.programs ? info.programs.length : null };
        info.autoReset = true;
        return out;
      },
      getStatus: function () {
        return Object.assign({}, status, { lights: lights.length, timeOfDay: timeOfDay, pipeline: pipeline ? pipeline.getStatus() : null });
      }
    };
  }

  return { createPlant3D: createPlant3D, SPACES: SPACES, LIGHTING: LIGHTING };
});
