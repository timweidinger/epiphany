/* Epiphany prologue: the Halvorsen Stamping plant. mount(spaceId, opts) loads one space into the game's own
 * scene (rendered by the game's camera and post chain) and resolves to { collision, spawn, nodes, root, update,
 * dispose }, the same shape as prologue_standins.js. collision has the shape of garage_collision.json (for
 * FP.setSpace), spawn is { x, z, yaw, pitch } and nodes maps every named node of the space to its Object3D.
 * While a space is mounted it owns the scene: everything already in it is hidden (the garage, its lights), and the
 * sky, fog, environment and camera far plane are the space's; dispose puts all of it back. Story flow and input
 * belong to the story and controls modules. */
(function (root, factory) {
  const api = factory(root);
  if (typeof module === "object" && module.exports) module.exports = api;
  root.EPIPHANY_PLANT_3D = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (root) {
  "use strict";

  // Each space sits at its own origin, beyond any far plane from the garage (at the world origin) and the others.
  // Its GLB is built in the plant frame (facade outer face z = 0, employee door on x = 0) and shifted there.
  const SPACES = Object.freeze({
    plant_lot: Object.freeze({
      glb: "assets/plant_lot.glb",
      contract: "assets/plant_lot.json",
      collision: "assets/plant_lot_collision.json",
      collisionMorning: "assets/plant_lot_collision_morning.json",
      origin: [1000, 0],
      far: 420,
      car: true,
      spawnNode: "plant_lot_player_stand",
      // Meshes that move, change or get hidden stay out of the static batches (merging joins every mesh that
      // shares a material, so a batch would carry them along).
      keepSeparate: ["plant_lot_car_shadows_night", "plant_lot_car_shadows_morning"],
      // The main sign's stacked layers (face, logo, lettering) sit millimeters apart; at 50 to 100 m the depth buffer
      // cannot tell them apart and they flickered through each other (PR17). Each keeps its own material, drawn
      // with a polygon offset per layer, so the order holds at any distance.
      decalLayers: { plant_lot_main_sign_face: 1, plant_lot_main_sign_logo: 2, plant_lot_main_sign_text: 2,
        plant_lot_main_sign_text_sub: 2, plant_lot_main_sign_logo_h: 3, plant_lot_main_sign_logo_strip: 4 },
      // The drive home: with the morning lot, the road east to the red light loads too, and the view reaches further.
      road: Object.freeze({ glb: "assets/plant_road.glb", contract: "assets/plant_road.json", far: 700, keepSeparate: ["plant_road_signal"] })
    }),
    plant_entrance: Object.freeze({
      glb: "assets/plant_entrance.glb",
      contract: "assets/plant_entrance.json",
      collision: "assets/plant_entrance_collision.json",
      origin: [1500, 0],
      far: 80,
      lighting: "fluorescent",
      car: false,
      spawnNode: "plant_entrance_spawn",
      keepSeparate: ["plant_entrance_locker_thermos", "plant_entrance_locker_photo", "plant_entrance_flyer", "plant_entrance_time_clock_display",
        "plant_entrance_time_clock", "plant_entrance_bulletin_board"]
    }),
    plant_floor: Object.freeze({
      glb: "assets/plant_floor.glb",
      contract: "assets/plant_floor.json",
      collision: "assets/plant_floor_collision.json",
      origin: [2000, 0],
      far: 140,
      lighting: "floor",
      car: false,
      spawnNode: "plant_floor_spawn",
      keepSeparate: ["plant_floor_press_1_ram", "plant_floor_press_2_ram", "plant_floor_press_3_ram", "plant_floor_press_4_ram",
        "plant_floor_andon", "plant_floor_envelope", "plant_floor_tub"]
    })
  });

  // Player's car (epi-garage's model). At most two repainted copies may stand in the lot (the lead's rule); the
  // other parked cars are their own models (to come).
  const CAR_GLB = "assets/garage_car.glb";
  const CAR_EXTERIOR_DROP = ["car_interior", "car_engine_bay", "hood_prop_rod", "car_bay_core_support", "car_bay_cowl",
    "car_bay_strut_tower_l", "car_bay_strut_tower_r", "car_intake", "car_subframe", "car_exhaust", "car_underbody"];
  const CARS_GLB = "assets/plant_cars.glb";
  // The arriving car's low beams: candela per lamp, against the 850 cd sodium poles; shaft is the air glow's strength.
  const HEADLIGHT = Object.freeze({ intensity: 2000, distance: 45, angle: 0.42, penumbra: 0.7, aimDistance: 9, shaftLength: 12, shaft: 0.012 });

  // Lighting keys. Intensities are in candela (three.js physical units) and chosen against the game's grade.
  // night: 5:41 AM in mid-October, full dark; HPS sodium poles and wall packs only, under a black-blue sky.
  // morning: the 9:40 AM walk-out under thin overcast. fluorescent: inside, 2 x 4 troffers only.
  const LIGHTING = Object.freeze({
    night: Object.freeze({
      sky: { url: "assets/ibl/ibl_plant_dawn.hdr", hdrExposure: 0.05, background: 0x05070c, environmentIntensity: 0.3 },
      hemi: { sky: 0x2a3550, ground: 0x14110e, intensity: 0.12 },
      pole: { color: 0xff9a45, intensity: 850, angle: 1.25, penumbra: 1.0, distance: 46, decay: 2 },
      wallPack: { color: 0xffa452, intensity: 190, angle: 1.2, penumbra: 0.85, distance: 22, decay: 2 },
      doorLamp: { color: 0xffd3a0, intensity: 9, distance: 8, decay: 2 },
      sun: null,
      puddle: { roughness: 0.2, envMapIntensity: 0.3 },
      fog: { color: 0x0b0e15, density: 0.0042 },
      emissiveScale: 1.0
    }),
    morning: Object.freeze({
      // Poly Haven farmland_overcast: flat fields under an even overcast, the light of 9:40 on an October morning.
      sky: { url: "assets/ibl/ibl_plant_overcast.hdr", hdrExposure: 0.9, backgroundIntensity: 1.0, environmentIntensity: 0.75 },
      hemi: { sky: 0xc9d4e0, ground: 0x6a6660, intensity: 0.6 },
      // About 9:40 AM in mid-October near Detroit: the sun is low in the southeast behind thin overcast.
      sun: { color: 0xf2efe8, intensity: 4.5, dir: [0.62, 0.42, 0.66] },
      puddle: { roughness: 0.35, envMapIntensity: 0.15 },
      // Light haze: the ground fog has burned off by 9:40, so the signal and buildings read at 200 m.
      fog: { color: 0xc3c8cc, density: 0.0019 },
      emissiveScale: 0.25
    }),
    // The factory-floor HDR only feeds reflections; the background is the dark lot seen through the door lite.
    fluorescent: Object.freeze({
      sky: { url: "assets/ibl/ibl_factory_floor.hdr", hdrExposure: 0.28, background: 0x0c111b, environmentIntensity: 0.15 },
      hemi: { sky: 0xe6eef0, ground: 0x5d5a52, intensity: 0.12 },
      troffer: { color: 0xe9f1ff, intensity: 8, distance: 9, decay: 2 },
      sun: null,
      puddle: { roughness: 0.2, envMapIntensity: 0.3 },
      fog: null,
      emissiveScale: 1.0
    }),
    // The press bay: metal-halide high bays, the office's troffer, and the clerestory windows, which go from dark
    // (5:47) to overcast day (9:15) through handle.setDaylight(0..1).
    floor: Object.freeze({
      sky: { url: "assets/ibl/ibl_factory_floor.hdr", hdrExposure: 0.28, background: 0x0c111b, environmentIntensity: 0.18 },
      hemi: { sky: 0xdfe6ea, ground: 0x55524c, intensity: 0.12 },
      highbay: { color: 0xfff1e0, intensity: 300, distance: 30, angle: 1.15, penumbra: 0.7, decay: 2 },
      officeLamp: { color: 0xe9f1ff, intensity: 22, distance: 9, decay: 2 },
      daylight: { hemi: 0.6, environment: 0.45, window: [0.03, 1.15], fog: 0x8e9396 },
      sun: null,
      puddle: { roughness: 0.2, envMapIntensity: 0.3 },
      // Faint haze under the roof (press oil mist and dust): about 15% at the far wall, lighter once daylight comes in.
      fog: { color: 0x26292c, density: 0.0095 },
      emissiveScale: 1.0
    })
  });

  function fetchJson(url) {
    return fetch(url).then(function (r) {
      if (!r.ok) throw new Error(url + ": " + r.status);
      return r.json();
    });
  }

  // The space's collision map moved to its origin (footprints and room are [x0, z0, x1, z1]).
  function shiftCollision(data, ox, oz) {
    if (!data) return null;
    const out = Object.assign({}, data, { x0: data.x0 + ox, z0: data.z0 + oz });
    const box = function (b) { return [b[0] + ox, b[1] + oz, b[2] + ox, b[3] + oz]; };
    if (Array.isArray(data.room)) out.room = box(data.room);
    else if (data.room && data.room.x) out.room = { x: [data.room.x[0] + ox, data.room.x[1] + ox], z: [data.room.z[0] + oz, data.room.z[1] + oz] };
    out.footprints = {};
    Object.keys(data.footprints || {}).forEach(function (k) { out.footprints[k] = box(data.footprints[k]); });
    return out;
  }

  // opts: { THREE, scene, renderer, camera?, timeOfDay? ("night" | "morning", lot only), loader?, markShadowsDirty? }
  function mount(spaceId, opts) {
    const def = SPACES[spaceId];
    if (!def) return Promise.reject(new Error("Unknown plant space: " + spaceId));
    const THREE = opts.THREE, scene = opts.scene, renderer = opts.renderer, camera = opts.camera || null;
    const PERF = root.EPIPHANY_PERF || null;
    const LOOKDEV = root.EPIPHANY_LOOKDEV || null;
    const lightKey = def.lighting || (opts.timeOfDay === "morning" ? "morning" : "night");
    const L = LIGHTING[lightKey];
    const owned = { geos: new Set(), mats: new Set(), texs: new Set() };
    const lights = [];
    const nodes = {};
    let disposed = false;
    let flicker = null;
    let hemiLight = null;
    // Floor controls: the windows' daylight, the andon stack, the press rams.
    const floor = { windowMat: null, andon: {}, rams: [], running: false, t: 0, stroke: 0.9, period: 3.0, daylight: 0 };
    let envTarget = null;

    const group = new THREE.Group();
    group.name = spaceId;
    group.position.set(def.origin[0], 0, def.origin[1]);

    // The space owns the scene while mounted.
    const hidden = [];
    scene.children.forEach(function (c) {
      if (c !== camera && c.visible) { c.visible = false; hidden.push(c); }
    });
    const saved = {
      background: scene.background, backgroundIntensity: scene.backgroundIntensity, environment: scene.environment,
      environmentIntensity: scene.environmentIntensity, fog: scene.fog, far: camera ? camera.far : null
    };
    scene.add(group);
    scene.background = new THREE.Color(L.sky.background !== undefined ? L.sky.background : 0x000000);
    scene.fog = L.fog ? new THREE.FogExp2(L.fog.color, L.fog.density) : null;
    if (camera) {
      camera.far = def.road && opts.timeOfDay === "morning" ? def.road.far : def.far;
      camera.updateProjectionMatrix();
    }

    function loadGlb(url) {
      return new Promise(function (resolve, reject) {
        const loader = opts.loader || null;
        if (loader) loader.load(url, resolve, undefined, reject);
        else if (PERF && PERF.sharedAssetCache && PERF.sharedAssetCache.loadGlbCached) PERF.sharedAssetCache.loadGlbCached(THREE, url, resolve, reject);
        else reject(new Error("no GLB loader for " + url));
      });
    }

    function track(obj) {
      obj.traverse(function (o) {
        if (o.geometry) owned.geos.add(o.geometry);
        const mats = Array.isArray(o.material) ? o.material : o.material ? [o.material] : [];
        mats.forEach(function (m) {
          owned.mats.add(m);
          // Every texture slot (clearcoat, sheen, specular and the rest included), not only the common maps.
          Object.keys(m).forEach(function (k) {
            if (m[k] && m[k].isTexture) owned.texs.add(m[k]);
          });
        });
      });
    }

    // Material fixes the glTF format cannot express: cutout alpha, decals that must not z-fight, emissive scale.
    function prepareMaterials(obj) {
      const maxAniso = renderer && renderer.capabilities && renderer.capabilities.getMaxAnisotropy ? Math.min(8, renderer.capabilities.getMaxAnisotropy()) : 4;
      const MATS = typeof window !== "undefined" ? window.EPIPHANY_ACT1_MATERIALS : null;
      obj.traverse(function (o) {
        if (!o.isMesh) return;
        // The work jackets share the wall paint: give them their own cloth, matte with a soft sheen and drape folds.
        if (o.name === "plant_int_jackets" && !Array.isArray(o.material) && o.material.name !== "pi_jacket_cloth") {
          const p = o.material;
          // The wall paint's color and normal maps are a roller texture, not cloth: only the vertex colors carry over.
          const c = new THREE.MeshPhysicalMaterial({ name: "pi_jacket_cloth", color: p.color, vertexColors: p.vertexColors,
            roughness: 0.92, metalness: 0, sheen: 1, sheenRoughness: 0.55, sheenColor: new THREE.Color(0.22, 0.22, 0.24) });
          o.updateWorldMatrix(true, false);
          o.geometry.computeBoundingBox();
          const bb = o.geometry.boundingBox.clone().applyMatrix4(o.matrixWorld);
          if (MATS && MATS.applyHangingClothFolds) MATS.applyHangingClothFolds(THREE, c, { top: bb.max.y, hem: bb.min.y, center: o.geometry.boundingBox.getCenter(new THREE.Vector3()).toArray() });
          owned.mats.add(c);
          o.material = c;
        }
        // The break room's table and chair frames are powder-coated tube, not bare steel: as polished metal they
        // mirrored the busy room into a speckle that read as rough stone.
        if ((o.name === "plant_brk_frames" || o.name === "plant_brk_chair_stack_frames") && !Array.isArray(o.material) && o.material.name === "pi_steel") {
          const c = o.material.clone();
          c.name = "pi_powder_coat";
          c.vertexColors = false;
          c.color.setRGB(0.018, 0.018, 0.02);
          c.metalness = 0;
          c.roughness = 0.45;
          owned.mats.add(c);
          o.material = c;
        }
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
          } else if (n === "pl_oil_stain" || n === "pl_grime_decal" || n === "pi_scuff_decal") {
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
            m.roughness = L.puddle.roughness;
            m.envMapIntensity = L.puddle.envMapIntensity;
            m.polygonOffset = true;
            m.polygonOffsetFactor = -1;
            m.polygonOffsetUnits = -1;
          }
          if (m.emissive && m.userData.baseEmissiveIntensity === undefined && (m.emissiveMap || m.emissive.getHex() !== 0)) {
            m.userData.baseEmissiveIntensity = m.emissiveIntensity;
            m.emissiveIntensity *= L.emissiveScale;
          }
          m.needsUpdate = true;
        });
        // Casters: solid things above the ground.
        o.castShadow = !/asphalt|lines|stencil|puddle|oil|grime|weeds|int_wear|grass|road|patches|crack|sidewalk|tree|far_buildings|joints|curb_paint|wall_lights|press_bay_lights|sign_face|floor|ceiling|troffer/.test(o.name || "");
      });
    }

    function prepareFloor(spaceRoot) {
      spaceRoot.traverse(function (o) {
        if (!o.isMesh) return;
        const m = o.material;
        if (m && m.name === "pf_window") floor.windowMat = m;
        const a = /^plant_floor_andon_(red|yellow|green)$/.exec(o.name || "");
        if (a) floor.andon[a[1]] = { mat: m, base: m.emissiveIntensity };
        const r = /^plant_floor_press_(\d)_ram$/.exec(o.name || "");
        if (r) floor.rams.push({ obj: o, y0: o.position.y, phase: Number(r[1]) * 0.17 });
      });
    }

    // 0 = dark before dawn, 1 = overcast day through the clerestory windows.
    function setDaylight(f) {
      const D = L.daylight;
      if (!D) return;
      f = Math.max(0, Math.min(1, f));
      floor.daylight = f;
      if (floor.windowMat) floor.windowMat.emissiveIntensity = D.window[0] + (D.window[1] - D.window[0]) * f;
      if (D.fog !== undefined && scene.fog && L.fog) scene.fog.color.setHex(L.fog.color).lerp(new THREE.Color(D.fog), f);
      if (hemiLight) hemiLight.intensity = L.hemi.intensity + (D.hemi - L.hemi.intensity) * f;
      scene.environmentIntensity = L.sky.environmentIntensity + (D.environment - L.sky.environmentIntensity) * f;
    }

    // The red light at the end of the drive: "red" | "yellow" | "green" | null.
    const signal = {};
    function prepareSignal(roadRoot) {
      roadRoot.traverse(function (o) {
        const a = /^plant_road_signal_(red|yellow|green)$/.exec(o.name || "");
        // A signal is bright in daylight: undo the morning's emissive dimming (meant for the lot's lamps).
        if (a && o.material) signal[a[1]] = { mat: o.material, base: o.material.emissiveIntensity / (L.emissiveScale || 1) };
      });
    }
    function setSignal(state) {
      Object.keys(signal).forEach(function (k) { signal[k].mat.emissiveIntensity = k === state ? signal[k].base : 0; });
    }

    // "red" | "yellow" | "green" | null: which andon lens is lit.
    function setAndon(state) {
      Object.keys(floor.andon).forEach(function (k) {
        const a = floor.andon[k];
        a.mat.emissiveIntensity = k === state ? a.base : 0;
      });
    }

    // The rams stroke while the line runs (20 strokes a minute, each press a little behind the one before) and
    // settle at the top when it stops.
    function updateFloor(dt) {
      if (!floor.rams.length) return;
      floor.t += dt;
      floor.rams.forEach(function (r) {
        const cyc = 0.5 - 0.5 * Math.cos(2 * Math.PI * (floor.t / floor.period - r.phase));
        const cur = r.y0 - r.obj.position.y;
        const target = floor.running ? floor.stroke * cyc : 0;
        r.obj.position.y = r.y0 - (floor.running ? target : Math.max(0, cur - dt * 0.6));
      });
    }

    function addLight(l, x, y, z) {
      l.position.set(x, y, z);
      group.add(l);
      if (l.target) group.add(l.target);
      lights.push(l);
      return l;
    }

    // Lights hang on the Empties the builders placed (pole heads, wall packs, the door lamp, troffers).
    function buildLights(spaceRoot) {
      hemiLight = addLight(new THREE.HemisphereLight(L.hemi.sky, L.hemi.ground, L.hemi.intensity), 0, 10, 0);
      if (L.sun) {
        const sun = addLight(new THREE.DirectionalLight(L.sun.color, L.sun.intensity), L.sun.dir[0] * 80 - 5, L.sun.dir[1] * 80, L.sun.dir[2] * 80 + 15);
        sun.target.position.set(-5, 0, 15);
        sun.castShadow = true;
        sun.shadow.mapSize.set(4096, 4096);
        sun.shadow.radius = 6;
        sun.shadow.bias = -0.0003;
        sun.shadow.normalBias = 0.03;
        const sc = sun.shadow.camera;
        sc.left = -60; sc.right = 60; sc.top = 45; sc.bottom = -45; sc.near = 10; sc.far = 220;
      }
      // Shadows only from the poles over the walk from the car to the door (cost).
      const shadowPoles = { plant_lot_pole_light_2: true, plant_lot_pole_light_3: true };
      const v = new THREE.Vector3();
      spaceRoot.traverse(function (o) {
        const n = o.name || "";
        let spec = null, kind = null;
        if (/^plant_lot_pole_light_\d+$/.test(n)) { spec = L.pole; kind = "pole"; }
        else if (/^plant_lot_wall_light_\d+$/.test(n)) { spec = L.wallPack; kind = "wall"; }
        if (spec) {
          group.worldToLocal(o.getWorldPosition(v));
          const s = addLight(new THREE.SpotLight(spec.color, spec.intensity, spec.distance, spec.angle, spec.penumbra, spec.decay), v.x, v.y, v.z);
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
        }
        if (n === "plant_lot_door_light_lamp" && L.doorLamp) {
          group.worldToLocal(o.getWorldPosition(v));
          addLight(new THREE.PointLight(L.doorLamp.color, L.doorLamp.intensity, L.doorLamp.distance, L.doorLamp.decay), v.x, v.y, v.z);
        }
        if (/^plant_floor_light_\d+$/.test(n) && L.highbay) {
          group.worldToLocal(o.getWorldPosition(v));
          // Reflector high bays throw down and out; the deck above stays dark.
          const hb = addLight(new THREE.SpotLight(L.highbay.color, L.highbay.intensity, L.highbay.distance, L.highbay.angle, L.highbay.penumbra, L.highbay.decay), v.x, v.y, v.z);
          hb.target.position.set(v.x, 0, v.z);
        }
        if (n === "plant_floor_office_light" && L.officeLamp) {
          group.worldToLocal(o.getWorldPosition(v));
          addLight(new THREE.PointLight(L.officeLamp.color, L.officeLamp.intensity, L.officeLamp.distance, L.officeLamp.decay), v.x, v.y - 0.15, v.z);
        }
        if (/^plant_int_light_\d+$/.test(n) && L.troffer) {
          group.worldToLocal(o.getWorldPosition(v));
          addLight(new THREE.PointLight(L.troffer.color, L.troffer.intensity, L.troffer.distance, L.troffer.decay), v.x, v.y - 0.15, v.z);
        }
      });
      // The corridor's failing tube: the troffer light nearest the flicker marker.
      const fm = spaceRoot.getObjectByName("plant_int_light_flicker");
      if (fm) {
        group.worldToLocal(fm.getWorldPosition(v));
        let best = null, bd = 1e9;
        lights.forEach(function (l) {
          if (!l.isPointLight) return;
          const d = l.position.distanceTo(v);
          if (d < bd) { bd = d; best = l; }
        });
        if (best && bd < 0.5) flicker = { light: best, base: best.intensity, t: 0, next: 0 };
      }
    }

    function loadSky() {
      if (!LOOKDEV || !LOOKDEV.loadHdrEquirectTexture || !renderer) return Promise.resolve();
      return LOOKDEV.loadHdrEquirectTexture({ THREE: THREE, renderer: renderer, url: L.sky.url, hdrExposure: L.sky.hdrExposure, maxRadiance: 64 })
        .then(function (res) {
          const tex = res && res.texture;
          if (!tex) return;
          if (disposed) { tex.dispose(); return; }
          owned.texs.add(tex);
          if (L.sky.background === undefined) {
            scene.background = tex;
            scene.backgroundIntensity = L.sky.backgroundIntensity;
          }
          const pm = new THREE.PMREMGenerator(renderer);
          const rt = pm.fromEquirectangular(tex);
          pm.dispose();
          envTarget = rt;
          scene.environment = rt.texture;
          scene.environmentIntensity = L.sky.environmentIntensity;
          if (L.daylight) setDaylight(floor.daylight);
        });
    }

    // Parked with the engine off: no lamp glows, no transmission pass for the glass.
    function prepareCar(obj) {
      obj.traverse(function (o) {
        if (!o.isMesh) return;
        o.castShadow = true;
        o.receiveShadow = true;
        (Array.isArray(o.material) ? o.material : [o.material]).forEach(function (m) {
          if (/lamp|bulb|lens/.test(m.name || "") && m.emissive) m.emissiveIntensity = 0;
          // The player's car and its repainted copies have cabins to see into; the period cars have none, so their
          // glass stays opaque (dark and glossy).
          if ((m.name || "").indexOf("glass") !== -1 && m.name !== "pc_glass") {
            m.transmission = 0;
            m.transparent = true;
            m.opacity = Math.min(m.opacity, 0.35);
            m.depthWrite = false;
          }
        });
      });
    }

    // Roger's car is one car in the garage, the lot and the drive (PR12): its paint gets the garage's treatment
    // (no clear-coat swirl map, sun-faded upper panels from garage_lighting.js weatherCarPaint).
    function weatherPaint(root) {
      const GL = window.EPIPHANY_GARAGE_LIGHTING;
      root.traverse(function (o) {
        const m = o.isMesh && o.material;
        if (!m || m.name !== "gw_car_paint" || m.userData.weathered) return;
        m.clearcoatNormalMap = null;
        if (GL && GL.weatherCarPaint) GL.weatherCarPaint(THREE, m);
      });
    }

    function placePlayerCar(carScene, contract) {
      const hood = carScene.getObjectByName("car_hood");
      if (hood) hood.quaternion.identity();
      ["hood_prop_rod", "hood_prop_rod_pivot"].forEach(function (n) {
        const r = carScene.getObjectByName(n);
        if (r) r.visible = false;
      });
      // The car's origin is prop_car's: reset the garage's offset and park it on the spot.
      const prop = carScene.getObjectByName("prop_car");
      if (prop) { prop.position.set(0, 0, 0); prop.rotation.set(0, 0, 0); }
      weatherPaint(carScene);
      const spot = contract.playerCar.pos;
      carScene.position.set(spot[0], 0, spot[2]);
      carScene.rotation.y = -THREE.MathUtils.degToRad(contract.playerCar.yawDeg || 0);
      prepareCar(carScene);
      group.add(carScene);
      track(carScene);
      carScene.traverse(function (o) { if (o.name && !nodes[o.name]) nodes[o.name] = o; });
    }

    // A copy of a background car's mesh with its paint written into the vertex colors (the paint materials are
    // white), so every car still merges into one draw per material. The baked colors are road grime; the UV x is
    // how rusty that spot gets (wheel lips, rockers), scaled by this car's own rust.
    const RUST = new THREE.Color(0.17, 0.065, 0.028);
    function paintedGeometry(geo, rgb, rust) {
      const g = geo.clone();
      const src = g.getAttribute("color");
      if (!src) return g;
      const uv = g.getAttribute("uv");
      const it = src.itemSize, arr = new Float32Array(src.count * it);
      for (let i = 0; i < src.count; i++) {
        const k = uv ? Math.min(1, uv.getX(i) * rust) : 0;
        arr[i * it] = src.getX(i) * (rgb.r + (RUST.r - rgb.r) * k);
        arr[i * it + 1] = src.getY(i) * (rgb.g + (RUST.g - rgb.g) * k);
        arr[i * it + 2] = src.getZ(i) * (rgb.b + (RUST.b - rgb.b) * k);
        if (it === 4) arr[i * it + 3] = 1;
      }
      g.setAttribute("color", new THREE.BufferAttribute(arr, it));
      owned.geos.add(g);
      return g;
    }

    // A period car of plant_cars.glb (pc_<class>) in its paint, the front-left door in its own when it has one.
    function variantCar(variantsScene, c) {
      const src = variantsScene.getObjectByName("pc_" + c.class);
      if (!src) return null;
      const car = src.clone(true);
      const body = new THREE.Color(c.paint).convertSRGBToLinear();
      const door = new THREE.Color(c.panelPaint || c.paint).convertSRGBToLinear();
      // About a third of the cars are rust-free; the rest show some of their variant's rust, from a hash of the name.
      let h = 0;
      for (let i = 0; i < c.name.length; i++) h = (h * 31 + c.name.charCodeAt(i)) >>> 0;
      const u = (h % 1000) / 1000;
      const rust = u < 0.35 ? 0 : (u - 0.35) / 0.65 * 1.4;
      car.traverse(function (o) {
        if (!o.isMesh) return;
        const m = Array.isArray(o.material) ? o.material[0] : o.material;
        if (!m || m.name !== "pc_paint") return;
        o.geometry = paintedGeometry(o.geometry, /_panel$/.test(o.name) ? door : body, rust);
      });
      return car;
    }

    // At 5:41 one more car pulls in (contract.arrival): headlights on, in from the road and into its stall, then
    // the engine and the lights go off. Its lamps glow in their own vertex colors (white heads, red tails): the lenses
    // share pc_glass with the windows, which are too dark to pass the glow's threshold.
    let arrival = null;
    function placeArrival(variantsScene, contract) {
      const a = contract.arrival;
      if (!a || lightKey !== "night" || !variantsScene) return;
      const c = (contract.parkedCars || []).find(function (p) { return p.name === a.car; });
      const car = c && variantCar(variantsScene, c);
      if (!car) return;
      car.name = "plant_lot_arriving_car";
      prepareCar(car);
      const lampMats = [];
      car.traverse(function (o) {
        if (!o.isMesh || !o.material || o.material.name !== "pc_glass") return;
        const m = o.material.clone();
        m.emissive = new THREE.Color(1, 1, 1);
        m.emissiveIntensity = 3.0;
        m.onBeforeCompile = function (sh) {
          sh.fragmentShader = sh.fragmentShader.replace("vec3 totalEmissiveRadiance = emissive;",
            "vec3 totalEmissiveRadiance = emissive * vColor.rgb * step(0.15, max(vColor.r, max(vColor.g, vColor.b)));");
        };
        owned.mats.add(m);
        o.material = m;
        lampMats.push(m);
      });
      const box = new THREE.Box3().setFromObject(car);
      const front = box.min.z;
      // Low beams aimed down onto the asphalt about 9 m ahead, so they throw a pool the sodium light cannot wash out,
      // each with a faint shaft of light scattered by the night air.
      const beams = [];
      const heads = [-0.55, 0.55].map(function (x) {
        const s = new THREE.SpotLight(0xfff1dc, HEADLIGHT.intensity, HEADLIGHT.distance, HEADLIGHT.angle, HEADLIGHT.penumbra, 2);
        s.position.set(x, 0.68, front + 0.1);
        s.target.position.set(x * 1.3, 0, front - HEADLIGHT.aimDistance);
        car.add(s);
        car.add(s.target);
        const b = headlightShaft(s);
        car.add(b);
        beams.push(b);
        return s;
      });
      const pts = a.path.map(function (p) { return new THREE.Vector3(p[0], 0, p[1]); });
      const curve = new THREE.CatmullRomCurve3(pts, false, "centripetal");
      const samples = curve.getSpacedPoints(600);
      const total = curve.getLength();
      // Road speed until the fence gap (path point 3), then lot speed, braking into the stall.
      let gateI = 0, gateD = Infinity;
      samples.forEach(function (p, i) { const d = p.distanceTo(pts[3]); if (d < gateD) { gateD = d; gateI = i; } });
      const gateS = total * gateI / 600;
      group.add(car);
      arrival = { car: car, samples: samples, total: total, gateS: gateS, s: 0, v: 11, t: -(a.delaySec || 0), parkedFor: -1,
                  heads: heads, beams: beams, lampMats: lampMats, endYaw: THREE.MathUtils.degToRad(c.yawDeg) };
      poseArrival(0);
    }

    // An additive cone from the lamp along its beam: brightest near the lamp and along the axis, gone by 12 m,
    // faded out near the ground so it never draws a line where it meets the asphalt.
    function headlightShaft(spot) {
      const len = HEADLIGHT.shaftLength;
      const geo = new THREE.ConeGeometry(len * Math.tan(HEADLIGHT.angle * 0.8), len, 24, 1, true);
      geo.translate(0, -len / 2, 0);
      const mat = new THREE.ShaderMaterial({
        uniforms: { uColor: { value: new THREE.Color(0xfff1dc).multiplyScalar(HEADLIGHT.shaft) }, uLen: { value: len } },
        vertexShader: "uniform float uLen;varying vec3 vW;varying vec3 vN;varying float vT;\n" +
          "void main(){vT=-position.y/uLen;vec4 w=modelMatrix*vec4(position,1.0);vW=w.xyz;vN=normalize(mat3(modelMatrix)*normal);gl_Position=projectionMatrix*viewMatrix*w;}",
        fragmentShader: "uniform vec3 uColor;varying vec3 vW;varying vec3 vN;varying float vT;\n" +
          "void main(){float f=abs(dot(normalize(vN),normalize(cameraPosition-vW)));" +
          "float a=f*f*(1.0-vT)*(1.0-vT)/(0.12+vT)*smoothstep(0.0,0.45,vW.y);" +
          "gl_FragColor=vec4(uColor*a,1.0);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n}",
        transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide
      });
      owned.geos.add(geo);
      owned.mats.add(mat);
      const m = new THREE.Mesh(geo, mat);
      m.name = "plant_lot_arriving_car_headlight_shaft";
      m.renderOrder = 10;
      m.castShadow = false;
      m.receiveShadow = false;
      m.position.copy(spot.position);
      m.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), spot.target.position.clone().sub(spot.position).normalize());
      return m;
    }

    function poseArrival(s) {
      const A = arrival;
      const f = Math.min(A.samples.length - 1, Math.max(0, s / A.total * (A.samples.length - 1)));
      const i = Math.min(A.samples.length - 2, Math.floor(f));
      const p = A.samples[i].clone().lerp(A.samples[i + 1], f - i);
      const d = A.samples[i + 1].clone().sub(A.samples[i]);
      A.car.position.set(p.x, 0, p.z);
      A.car.rotation.y = Math.atan2(-d.x, -d.z);
    }

    function updateArrival(dt) {
      const A = arrival;
      A.t += dt;
      if (A.t < 0) return;
      if (A.parkedFor >= 0) {
        A.parkedFor += dt;
        // Engine off a moment after stopping, then the lights.
        if (A.parkedFor > 2.5 && A.heads[0].intensity > 0) {
          A.heads.forEach(function (h) { h.intensity = 0; });
          A.beams.forEach(function (b) { b.visible = false; });
          A.lampMats.forEach(function (m) { m.emissiveIntensity = 0; });
          if (opts.markShadowsDirty) opts.markShadowsDirty();
        }
        return;
      }
      const remain = A.total - A.s;
      const vmax = A.s < A.gateS ? 11 : 4.2;
      const target = Math.min(vmax, Math.sqrt(2 * 1.6 * Math.max(remain, 0)) + 0.15);
      A.v += Math.max(-4, Math.min(2.5, (target - A.v) / Math.max(dt, 1e-3))) * dt;
      A.s = Math.min(A.total, A.s + A.v * dt);
      poseArrival(A.s);
      if (remain < 0.02) {
        A.car.rotation.y = A.endYaw;
        A.parkedFor = 0;
      }
      if (opts.markShadowsDirty) opts.markShadowsDirty();
    }

    // The parked cars present at this time of day: "alder" ones are the player's car exterior, repainted (at most
    // two, nearest the walk); the rest are the period cars of plant_cars.glb (pc_<class>).
    function placeParked(carScene, variantsScene, contract) {
      const set = lightKey === "morning" ? "morning" : "night";
      const cars = (contract.parkedCars || []).filter(function (c) { return !c.sets || c.sets.indexOf(set) !== -1; });
      const template = carScene.clone(true);
      CAR_EXTERIOR_DROP.forEach(function (n) {
        let x = template.getObjectByName(n);
        while (x) { x.parent.remove(x); x = template.getObjectByName(n); }
      });
      template.position.set(0, 0, 0);
      template.rotation.set(0, 0, 0);
      const parked = new THREE.Group();
      parked.name = "plant_lot_parked";
      cars.forEach(function (c) {
        let car = null;
        if (c.class === "alder") {
          car = template.clone(true);
          car.traverse(function (o) {
            if (!o.isMesh) return;
            const mats = Array.isArray(o.material) ? o.material : [o.material];
            const next = mats.map(function (m) {
              if (m.name !== "gw_car_paint") return m;
              const p = m.clone();
              p.color = new THREE.Color(c.paint).convertSRGBToLinear().multiplyScalar(2.2);
              p.userData.weathered = false;
              p.clearcoatNormalMap = null;
              if (window.EPIPHANY_GARAGE_LIGHTING && window.EPIPHANY_GARAGE_LIGHTING.weatherCarPaint) window.EPIPHANY_GARAGE_LIGHTING.weatherCarPaint(THREE, p);
              owned.mats.add(p);
              return p;
            });
            o.material = next.length === 1 ? next[0] : next;
          });
        } else if (variantsScene) {
          car = variantCar(variantsScene, c);
        }
        if (!car) return;
        car.position.set(c.pos[0], 0, c.pos[2]);
        car.rotation.y = THREE.MathUtils.degToRad(c.yawDeg);
        parked.add(car);
      });
      prepareCar(parked);
      if (PERF && PERF.mergeStaticSceneGroups) PERF.mergeStaticSceneGroups(parked, { THREE: THREE, trackGeo: function (g) { owned.geos.add(g); } });
      group.add(parked);
    }

    function worldSpawn(contract) {
      const n = nodes[def.spawnNode];
      if (!n) return { x: def.origin[0], z: def.origin[1] + 2, yaw: 0, pitch: 0 };
      const p = n.getWorldPosition(new THREE.Vector3());
      const q = n.getWorldQuaternion(new THREE.Quaternion());
      const f = new THREE.Vector3(0, 0, -1).applyQuaternion(q);
      return { x: p.x, z: p.z, yaw: Math.atan2(-f.x, -f.z), pitch: 0 };
    }

    const handle = {
      spaceId: spaceId,
      root: group,
      lighting: lightKey,
      nodes: nodes,
      collision: null,
      spawn: null,
      contract: null,
      // Plant-frame point to world (proofs and fixed shots use the plant frame).
      toWorld: function (x, z) { return { x: x + def.origin[0], z: z + def.origin[1] }; },
      // The 5:41 arrival's progress (night lot only): meters driven of total; parkedFor >= 0 once stopped.
      get arrival() { return arrival ? { s: arrival.s, total: arrival.total, parkedFor: arrival.parkedFor } : null; },
      // Floor only (no-ops elsewhere).
      setDaylight: function (f) { setDaylight(f); },
      setAndon: function (state) { setAndon(state); },
      setLineRunning: function (on) { floor.running = !!on; },
      // Morning lot only (the road): the signal at the end of the drive.
      setSignal: function (state) { setSignal(state); },
      update: function (dt) {
        if (arrival && !disposed) updateArrival(dt);
        if (!disposed) updateFloor(dt);
        if (!flicker || disposed) return;
        // A failing T8: steady for a few seconds, then a short burst of dips.
        flicker.t += dt;
        if (flicker.t > flicker.next) {
          const burst = flicker.t - flicker.next;
          flicker.light.intensity = flicker.base * (Math.sin(burst * 61) > 0.2 ? 0.25 : 1.0);
          if (burst > 0.45) { flicker.next = flicker.t + 2.5 + Math.random() * 5; flicker.light.intensity = flicker.base; }
        }
      },
      dispose: function () {
        if (disposed) return;
        disposed = true;
        lights.forEach(function (l) { if (l.shadow && l.shadow.map) l.shadow.map.dispose(); if (l.dispose) l.dispose(); });
        scene.remove(group);
        owned.geos.forEach(function (g) { g.dispose(); });
        owned.mats.forEach(function (m) { m.dispose(); });
        owned.texs.forEach(function (t) { t.dispose(); });
        if (envTarget) envTarget.dispose();
        scene.background = saved.background;
        scene.backgroundIntensity = saved.backgroundIntensity;
        scene.environment = saved.environment;
        scene.environmentIntensity = saved.environmentIntensity;
        scene.fog = saved.fog;
        hidden.forEach(function (c) { c.visible = true; });
        if (camera && saved.far !== null) {
          camera.far = saved.far;
          camera.updateProjectionMatrix();
        }
        if (opts.markShadowsDirty) opts.markShadowsDirty();
      }
    };

    const collisionUrl = lightKey === "morning" && def.collisionMorning ? def.collisionMorning : def.collision;
    const road = def.road && lightKey === "morning" ? def.road : null;
    return Promise.all([fetchJson(def.contract), loadGlb(def.glb), fetchJson(collisionUrl), loadSky(),
      road ? Promise.all([fetchJson(road.contract), loadGlb(road.glb)]) : null])
      .then(function (res) {
        if (disposed) return handle;
        const contract = res[0];
        const spaceRoot = res[1].scene;
        handle.contract = contract;
        handle.collision = shiftCollision(res[2], def.origin[0], def.origin[1]);
        prepareMaterials(spaceRoot);
        prepareFloor(spaceRoot);
        // Everything but the doors (hinge Empties carry an open angle) and the space's keepSeparate nodes is static:
        // batch it by material.
        const keep = new Set(def.keepSeparate || []);
        const layers = def.decalLayers || {};
        spaceRoot.traverse(function (o) {
          const u = o.userData || {};
          if (u.openDeg !== undefined || u.openYawDeg !== undefined || keep.has(o.name) || layers[o.name]) u.noMerge = true;
          const k = layers[o.name];
          if (!k) return;
          o.traverse(function (c) {
            if (!c.isMesh) return;
            const m = c.material.clone();
            m.polygonOffset = true;
            m.polygonOffsetFactor = -k;
            m.polygonOffsetUnits = -2 * k;
            owned.mats.add(m);
            c.material = m;
          });
        });
        // Contact shadows are baked per car set; show the one for this time of day.
        const shadowsOff = spaceRoot.getObjectByName(lightKey === "morning" ? "plant_lot_car_shadows_night" : "plant_lot_car_shadows_morning");
        if (shadowsOff) shadowsOff.visible = false;
        if (PERF && PERF.mergeStaticSceneGroups) PERF.mergeStaticSceneGroups(spaceRoot, { THREE: THREE, keepNames: true, trackGeo: function (g) { owned.geos.add(g); } });
        group.add(spaceRoot);
        track(spaceRoot);
        if (res[4]) {
          const roadRoot = res[4][1].scene;
          handle.road = res[4][0];
          prepareMaterials(roadRoot);
          const keepRoad = new Set(road.keepSeparate);
          roadRoot.traverse(function (o) { if (keepRoad.has(o.name)) o.userData.noMerge = true; });
          if (PERF && PERF.mergeStaticSceneGroups) PERF.mergeStaticSceneGroups(roadRoot, { THREE: THREE, keepNames: true, trackGeo: function (g) { owned.geos.add(g); } });
          group.add(roadRoot);
          track(roadRoot);
          roadRoot.updateMatrixWorld(true);
          roadRoot.traverse(function (o) { if (o.name) nodes[o.name] = o; });
          prepareSignal(roadRoot);
          setSignal("green");
        }
        group.updateMatrixWorld(true);
        spaceRoot.traverse(function (o) { if (o.name) nodes[o.name] = o; });
        buildLights(spaceRoot);
        // The floor at 5:47: dark windows, the line idle (yellow).
        if (L.daylight) { setDaylight(0); setAndon("yellow"); }
        handle.spawn = worldSpawn(contract);
        if (!def.car) return handle;
        return Promise.all([loadGlb(CAR_GLB), loadGlb(CARS_GLB).catch(function () { return null; })]).then(function (r) {
          const car = r[0], variants = r[1];
          if (disposed) return handle;
          if (variants) track(variants.scene);
          placePlayerCar(car.scene, contract);
          // The morning road's cars (at the tool shop, the station, waiting at the light) are parked the same way.
          const roadCars = handle.road && handle.road.parkedCars ? handle.road.parkedCars : [];
          placeParked(car.scene, variants ? variants.scene : null, roadCars.length ? { parkedCars: (contract.parkedCars || []).concat(roadCars) } : contract);
          placeArrival(variants ? variants.scene : null, contract);
          group.updateMatrixWorld(true);
          return handle;
        });
      })
      .then(function () {
        if (!disposed && scene.userData) scene.userData.__depthPrePassDirty = true;
        if (opts.markShadowsDirty) opts.markShadowsDirty();
        return handle;
      }, function (e) {
        handle.dispose();
        throw e;
      });
  }

  return { SPACES: SPACES, LIGHTING: LIGHTING, mount: mount };
});
