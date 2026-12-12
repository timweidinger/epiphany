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
      road: Object.freeze({ glb: "assets/plant_road.glb", contract: "assets/plant_road.json", far: 700, keepSeparate: ["plant_road_signal", "plant_road_car_shadows"] })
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
      keepSeparate: [
        "plant_floor_press_1_ram", "plant_floor_press_2_ram", "plant_floor_press_3_ram", "plant_floor_press_4_ram",
        "plant_floor_andon", "plant_floor_envelope", "plant_floor_tub",
        "plant_floor_crane", "plant_floor_crane_rating_n", "plant_floor_crane_rating_s",
        "plant_floor_crane_pendant", "plant_floor_crane_load",
        "plant_floor_forklift", "plant_floor_forklift_brand_back", "plant_floor_forklift_brand_l",
        "plant_floor_forklift_brand_r", "plant_floor_forklift_capacity",
        "plant_floor_belts", "plant_floor_office_clock_hands",
        "plant_floor_exhaust_fan_1_rotor", "plant_floor_exhaust_fan_2_rotor",
        "plant_floor_exhaust_fan_3_rotor", "plant_floor_exhaust_fan_4_rotor",
        "plant_floor_press_2_stack_red", "plant_floor_press_2_stack_amber", "plant_floor_press_2_stack_green",
        "plant_floor_press_3_stack_red", "plant_floor_press_3_stack_amber", "plant_floor_press_3_stack_green",
        "plant_floor_press_4_stack_red", "plant_floor_press_4_stack_amber", "plant_floor_press_4_stack_green"
      ]
    })
  });

  // Player's car (epi-garage's model). At most two repainted copies may stand in the lot (the lead's rule); the
  // other parked cars are their own models (to come).
  const CAR_GLB = "assets/garage_car.glb";
  const CAR_EXTERIOR_DROP = ["car_interior", "car_engine_bay", "hood_prop_rod", "car_bay_core_support", "car_bay_cowl",
    "car_bay_strut_tower_l", "car_bay_strut_tower_r", "car_intake", "car_subframe", "car_exhaust", "car_underbody"];
  const CARS_GLB = "assets/plant_cars.glb";
  const CREW_GLB = "assets/crew_workers.glb";
  // The arriving car's low beams: candela per lamp, against the 850 cd sodium poles; shaft is the air glow's strength.
  const HEADLIGHT = Object.freeze({ intensity: 2000, distance: 45, angle: 0.42, penumbra: 0.7, aimDistance: 9, shaftLength: 12, shaft: 0.012 });

  // Lighting keys. Intensities are in candela (three.js physical units) and chosen against the game's grade.
  // night: 5:41 AM in mid-October, full dark; HPS sodium poles and wall packs only, under a black-blue sky.
  // morning: the 9:40 AM walk-out under thin overcast. fluorescent: inside, 2 x 4 troffers only.
  const LIGHTING = Object.freeze({
    night: Object.freeze({
      sky: { url: "assets/ibl/ibl_plant_dawn.hdr", hdrExposure: 0.05, background: 0x0b1224, dawnGradient: true, environmentIntensity: 0.32 },
      hemi: { sky: 0x2e3b5c, ground: 0x16120e, intensity: 0.14 },
      pole: { color: 0xff9a45, intensity: 850, angle: 1.25, penumbra: 1.0, distance: 46, decay: 2 },
      wallPack: { color: 0xffa452, intensity: 190, angle: 1.2, penumbra: 0.85, distance: 22, decay: 2 },
      doorLamp: { color: 0xffd3a0, intensity: 9, distance: 8, decay: 2 },
      sun: null,
      puddle: { roughness: 0.42, envMapIntensity: 0.10 },
      fog: { color: 0x121826, density: 0.0038 },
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
      sky: { url: "assets/ibl/ibl_factory_floor.hdr", hdrExposure: 0.28, background: 0x0c111b, environmentIntensity: 0.22 },
      hemi: { sky: 0xdfe6ea, ground: 0x64615a, intensity: 0.17 },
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
    const owned = { geos: new Set(), mats: new Set(), texs: new Set(), skeletons: new Set() };
    const lights = [];
    const nodes = {};
    let disposed = false;
    let flicker = null;
    let hemiLight = null;
    // Floor controls: the windows' daylight, the andon stack, the press rams, and living bay machinery.
    const floor = {
      windowMat: null, andon: {}, rams: [], running: false, t: 0, stroke: 0.9, period: 3.0, daylight: 0,
      crane: null, craneOperator: null, forklift: null, belt: null, strobes: [], clock: null,
      airPuff: null, pressStacks: [], pressSparks: null, exhaustFans: [], exhaustBlend: 0
    };
    let envTarget = null;
    let playerCarObj = null;
    let signalState = "green";
    let roadTraffic = null;
    let dawnSkyTex = null;
    let lotExhaust = null;
    let shiftHeadlights = null;
    let horizonTraffic = null;

    // Procedural October 5:41 AM pre-dawn sky: deep indigo zenith fading down into a warm Detroit-metro
    // sodium-amber and first-light horizon band, with faint October stratus cloud texture (never pure #000).
    function buildNightDawnSkyTexture() {
      const W = 256, H = 128;
      const data = new Uint8Array(W * H * 4);
      function lerp(a, b, t) { return a + (b - a) * t; }
      function clamp01(v) { return v < 0 ? 0 : (v > 1 ? 1 : v); }
      function smoothstep(e0, e1, x) {
        const t = clamp01((x - e0) / (e1 - e0));
        return t * t * (3 - 2 * t);
      }
      for (let y = 0; y < H; y++) {
        // DataTexture row 0 = bottom (v=0, -Y nadir), row H-1 = top (v=1, +Y zenith).
        const v = (y + 0.5) / H;
        const elev = (v - 0.5) * 2.0; // -1..+1
        for (let x = 0; x < W; x++) {
          const u = (x + 0.5) / W;
          const az = u * Math.PI * 2.0;
          // Subtle directional warmth toward the east/northeast horizon (visible behind Halvorsen Stamping).
          const eastGlow = 0.5 + 0.5 * Math.cos(az - 0.85);
          let r, g, b;
          if (elev <= 0.0) {
            const dn = clamp01(-elev / 0.35);
            r = lerp(42, 12, dn);
            g = lerp(29, 13, dn);
            b = lerp(24, 18, dn);
          } else {
            // Horizon warm sodium/dawn glow (elev 0..0.18) -> mid twilight indigo (0.18..0.52) -> zenith deep indigo (0.52..1.0).
            const tHoriz = smoothstep(0.0, 0.22, elev);
            const tUpper = smoothstep(0.18, 0.78, elev);
            const hr = lerp(76, 118, eastGlow);
            const hg = lerp(48, 70, eastGlow);
            const hb = lerp(34, 42, eastGlow);
            const mr = lerp(24, 30, eastGlow);
            const mg = lerp(32, 38, eastGlow);
            const mb = lerp(62, 68, eastGlow);
            const zr = 11, zg = 17, zb = 38;
            r = lerp(lerp(hr, mr, tHoriz), zr, tUpper);
            g = lerp(lerp(hg, mg, tHoriz), zg, tUpper);
            b = lerp(lerp(hb, mb, tHoriz), zb, tUpper);
            // Soft October low-stratus cloud streaks catching faint horizon light.
            const band = smoothstep(0.04, 0.14, elev) * (1.0 - smoothstep(0.28, 0.62, elev));
            const cloud = 0.5 + 0.28 * Math.sin(az * 5.0 + elev * 18.0) * Math.cos(az * 3.0 - elev * 11.0)
              + 0.22 * Math.sin(az * 11.0 - elev * 27.0 + 1.4);
            const lift = band * smoothstep(0.42, 0.88, cloud) * (10.0 + 8.0 * eastGlow);
            r += lift * 1.15;
            g += lift * 0.92;
            b += lift * 0.85;
          }
          const idx = (y * W + x) * 4;
          data[idx] = Math.min(255, Math.max(0, Math.round(r)));
          data[idx + 1] = Math.min(255, Math.max(0, Math.round(g)));
          data[idx + 2] = Math.min(255, Math.max(0, Math.round(b)));
          data[idx + 3] = 255;
        }
      }
      const tex = new THREE.DataTexture(data, W, H, THREE.RGBAFormat);
      tex.mapping = THREE.EquirectangularReflectionMapping;
      if (THREE.SRGBColorSpace) tex.colorSpace = THREE.SRGBColorSpace;
      tex.magFilter = THREE.LinearFilter;
      tex.minFilter = THREE.LinearFilter;
      tex.needsUpdate = true;
      owned.texs.add(tex);
      return tex;
    }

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
    if (L.sky.dawnGradient && spaceId === "plant_lot") {
      dawnSkyTex = buildNightDawnSkyTexture();
      scene.background = dawnSkyTex;
      scene.backgroundIntensity = 1.0;
    } else {
      scene.background = new THREE.Color(L.sky.background !== undefined ? L.sky.background : 0x000000);
    }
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
        // Broom-finished outdoor residential driveways, sidewalks, and curbs: keep concrete albedo/grain/vertex-color
        // weathering but remove indoor troweled-floor specular shine so low morning sun never blows out white glare.
        if (o.name === "plant_road_curbs_walks" && !Array.isArray(o.material) && o.material && o.material.name === "pl_concrete") {
          const bc = o.material.clone();
          bc.name = "pr_broom_concrete";
          bc.roughness = 0.94;
          bc.roughnessMap = null;
          bc.metalness = 0.0;
          bc.metalnessMap = null;
          bc.envMapIntensity = 0.22;
          if ("specularIntensity" in bc) bc.specularIntensity = 0.18;
          owned.mats.add(bc);
          o.material = bc;
        }
        // Guaranteed unlit matte contact shadow for parked road/driveway cars (zero grazing Fresnel glare).
        if (o.name === "plant_road_car_shadows" && !Array.isArray(o.material) && o.material && o.material.name === "pr_car_shadow") {
          const sm = new THREE.MeshBasicMaterial({
            name: "pr_car_shadow_unlit",
            map: o.material.map,
            color: 0x000000,
            transparent: true,
            opacity: 1.0,
            depthWrite: false,
            side: THREE.DoubleSide,
            polygonOffset: true,
            polygonOffsetFactor: -4,
            polygonOffsetUnits: -8
          });
          owned.mats.add(sm);
          o.material = sm;
          o.renderOrder = 4;
          o.frustumCulled = false;
          o.castShadow = false;
          o.receiveShadow = false;
          return;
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
          } else if (n === "pl_oil_stain" || n === "pl_grime_decal" || n === "pi_scuff_decal" || n === "pr_car_shadow") {
            m.transparent = true;
            m.depthWrite = false;
            m.polygonOffset = true;
            m.polygonOffsetFactor = -2;
            m.polygonOffsetUnits = -4;
            if (n === "pr_car_shadow" || n === "pl_grime_decal") {
              m.roughness = 1.0;
              m.metalness = 0.0;
              m.envMapIntensity = 0.0;
              if ("specularIntensity" in m) m.specularIntensity = 0.0;
            }
          } else if (n === "pl_wireglass") {
            m.transparent = true;
            m.depthWrite = false;
          } else if (n === "pi_glass") {
            // Clear glazing: mostly see-through, the troffers glint on it.
            m.transparent = true;
            m.opacity = 0.18;
            m.depthWrite = false;
          } else if (n === "pi_mirror") {
            // Crisp reflective silvered-glass locker-room mirror: preserve water-spot ORM maps and elevate specular clarity.
            if (!m.metalnessMap) m.metalness = 0.72;
            if (!m.roughnessMap) m.roughness = 0.035;
            m.envMapIntensity = 4.2;
          } else if (n === "pf_chute_steel") {
            // Controlled brushed dark-galvanized Press 4 chute bed: oiled satin sheen, never blowing out at the die throat.
            m.envMapIntensity = 0.38;
          } else if (n === "pf_die_paint") {
            // Oiled matte cast-iron Press 4 die enamel: suppress harsh highbay specular spots inside the die cavity.
            m.envMapIntensity = 0.42;
          } else if (n === "pi_steel" && spaceId === "plant_floor") {
            // Calm oiled industrial steel on press ladder rungs, brackets & fan legs (eliminates specular noise).
            m.envMapIntensity = 0.58;
            if (m.normalScale && m.normalScale.set) m.normalScale.set(0.18, 0.18);
          } else if (n === "pl_puddle") {
            // Soft damp-asphalt moisture ring around storm drains: avoids harsh overhead lamp spotlight glare.
            m.transparent = true;
            m.opacity = 0.54;
            m.depthWrite = false;
            m.roughness = L.puddle.roughness;
            m.envMapIntensity = L.puddle.envMapIntensity;
            m.polygonOffset = true;
            m.polygonOffsetFactor = -1;
            m.polygonOffsetUnits = -1;
          }
          if (m.emissive && m.userData.baseEmissiveIntensity === undefined && (m.emissiveMap || m.emissive.getHex() !== 0)) {
            m.userData.baseEmissiveIntensity = m.emissiveIntensity;
            const keepWarm = n === "pr_house_warm_glow" || n === "pr_porch_lantern_glow";
            m.emissiveIntensity *= keepWarm ? Math.max(0.65, L.emissiveScale) : L.emissiveScale;
          }
          m.needsUpdate = true;
        });
        // Casters: solid things above the ground.
        o.castShadow = !/asphalt|lines|stencil|puddle|oil|grime|weeds|int_wear|grass|road|patches|crack|sidewalk|tree|far_buildings|horizon_lamps|skyline_beacons|joints|curb_paint|wall_lights|press_bay_lights|sign_face|floor|ceiling|troffer|car_shadows/.test(o.name || "");
      });
    }

    // Splits an indexed or non-indexed BufferGeometry into triangles strictly inside [minZ, maxZ] with z-span below
    // maxSpanZ (moving crane bridge) versus the rest (stationary runway rails).
    function buildSubGeometry(geo, indices) {
      const sub = new THREE.BufferGeometry();
      const remap = new Map();
      const unique = [];
      const newIdx = new Array(indices.length);
      for (let i = 0; i < indices.length; i++) {
        const old = indices[i];
        let ni = remap.get(old);
        if (ni === undefined) {
          ni = unique.length;
          remap.set(old, ni);
          unique.push(old);
        }
        newIdx[i] = ni;
      }
      const attrs = geo.attributes;
      Object.keys(attrs).forEach(function (key) {
        const attr = attrs[key];
        const isize = attr.itemSize;
        const Ctor = attr.array.constructor;
        const out = new Ctor(unique.length * isize);
        for (let i = 0; i < unique.length; i++) {
          const srcOff = unique[i] * isize;
          const dstOff = i * isize;
          for (let c = 0; c < isize; c++) out[dstOff + c] = attr.array[srcOff + c];
        }
        sub.setAttribute(key, new THREE.BufferAttribute(out, isize, attr.normalized));
      });
      sub.setIndex(new THREE.BufferAttribute(unique.length < 65536 ? new Uint16Array(newIdx) : new Uint32Array(newIdx), 1));
      sub.computeBoundingBox();
      sub.computeBoundingSphere();
      return sub;
    }

    function splitGeometryByTriangleZ(geo, minZ, maxZ, maxSpanZ) {
      const pos = geo && geo.getAttribute ? geo.getAttribute("position") : null;
      if (!pos) return { moving: null, staticGeo: geo };
      const idx = geo.index ? geo.index.array : null;
      const triCount = Math.floor((idx ? idx.length : pos.count) / 3);
      const movingIdx = [];
      const staticIdx = [];
      for (let t = 0; t < triCount; t++) {
        const a = idx ? idx[t * 3] : t * 3;
        const b = idx ? idx[t * 3 + 1] : t * 3 + 1;
        const c = idx ? idx[t * 3 + 2] : t * 3 + 2;
        const za = pos.getZ(a), zb = pos.getZ(b), zc = pos.getZ(c);
        const lo = Math.min(za, zb, zc), hi = Math.max(za, zb, zc);
        if (lo > minZ && hi < maxZ && (hi - lo) < maxSpanZ) {
          movingIdx.push(a, b, c);
        } else {
          staticIdx.push(a, b, c);
        }
      }
      if (!movingIdx.length) return { moving: null, staticGeo: geo };
      if (!staticIdx.length) return { moving: geo, staticGeo: null };
      return { moving: buildSubGeometry(geo, movingIdx), staticGeo: buildSubGeometry(geo, staticIdx) };
    }

    // Procedural ribbed dark-rubber conveyor belt texture so UV scrolling reads clearly along the +X belt travel.
    function createBeltTexture() {
      const w = 64, h = 16;
      const data = new Uint8Array(w * h * 4);
      for (let y = 0; y < h; y++) {
        const edge = (y === 0 || y === h - 1) ? 0.72 : 1.0;
        for (let x = 0; x < w; x++) {
          const rib = (x < 6) ? 1.55 : (x < 9 ? 0.72 : 1.0);
          const grain = 0.94 + (((x * 17 + y * 31) % 7) / 7) * 0.12;
          const v = Math.min(255, Math.round(52 * rib * edge * grain));
          const off = (y * w + x) * 4;
          data[off] = v;
          data[off + 1] = Math.min(255, Math.round(v * 1.02));
          data[off + 2] = Math.min(255, Math.round(v * 1.05));
          data[off + 3] = 255;
        }
      }
      const tex = new THREE.DataTexture(data, w, h, THREE.RGBAFormat);
      tex.wrapS = THREE.RepeatWrapping;
      tex.wrapT = THREE.RepeatWrapping;
      tex.repeat.set(4, 1);
      if (THREE.SRGBColorSpace) tex.colorSpace = THREE.SRGBColorSpace;
      tex.needsUpdate = true;
      owned.texs.add(tex);
      return tex;
    }

    // Closed C1-continuous stadium patrol path in the west aisle, clear of racks, crib, barrel, columns and player route.
    const FORKLIFT_L = 7.0;
    const FORKLIFT_R = 1.6;
    const FORKLIFT_ARC = Math.PI * FORKLIFT_R;
    const FORKLIFT_TOTAL = 2 * FORKLIFT_L + 2 * FORKLIFT_ARC;
    function sampleForkliftPath(s) {
      const cx = -18.6, czN = -27.0, czS = -20.0, r = FORKLIFT_R, L = FORKLIFT_L;
      const arc = FORKLIFT_ARC;
      const total = FORKLIFT_TOTAL;
      let d = ((s % total) + total) % total;
      let x, z, dx, dz, onCurve = false, turnSign = 0;
      if (d < L) {
        x = cx - r; z = czS - d; dx = 0; dz = -1;
      } else if (d < L + arc) {
        const u = (d - L) / r;
        x = cx - r * Math.cos(u); z = czN - r * Math.sin(u);
        dx = Math.sin(u); dz = -Math.cos(u);
        onCurve = true; turnSign = 1;
      } else if (d < 2 * L + arc) {
        const k = d - L - arc;
        x = cx + r; z = czN + k; dx = 0; dz = 1;
      } else {
        const u = (d - 2 * L - arc) / r;
        x = cx + r * Math.cos(u); z = czS + r * Math.sin(u);
        dx = -Math.sin(u); dz = Math.cos(u);
        onCurve = true; turnSign = 1;
      }
      // Local forklift forward (forks) points along -X; rotating (-1, 0, 0) by yaw around +Y gives (-cos, 0, sin).
      return { x: x, z: z, yaw: Math.atan2(dz, -dx), onCurve: onCurve, turnSign: turnSign, total: total };
    }

    // Crane transfer profile: C1-smooth cosine acceleration/deceleration ramps flanking a steady industrial cruise.
    const CRANE_MIN_DZ = -5.5;
    const CRANE_MAX_DZ = 3.5;
    const CRANE_SPAN = CRANE_MAX_DZ - CRANE_MIN_DZ;
    const CRANE_DWELL_PICK = 6.0;
    const CRANE_DWELL_SET = 7.0;
    const CRANE_TRAVEL_DUR = 14.0;
    const CRANE_RAMP = 2.5;
    const CRANE_VMAX = CRANE_SPAN / (CRANE_TRAVEL_DUR - CRANE_RAMP);
    function craneTravelProfile(u, T, R) {
      const clamped = Math.max(0, Math.min(T, u));
      const eff = T - R;
      let vn, area;
      if (clamped < R) {
        const a = Math.PI * (clamped / R);
        vn = 0.5 - 0.5 * Math.cos(a);
        area = 0.5 * clamped - (R / (2 * Math.PI)) * Math.sin(a);
      } else if (clamped <= T - R) {
        vn = 1.0;
        area = 0.5 * R + (clamped - R);
      } else {
        const w = T - clamped;
        const a = Math.PI * (w / R);
        vn = 0.5 - 0.5 * Math.cos(a);
        area = eff - (0.5 * w - (R / (2 * Math.PI)) * Math.sin(a));
      }
      return { frac: area / eff, vn: vn };
    }

    const WORKER_FABRIC_RE = /flannel|shirt|jacket|hoodie|canvas|cargo|pants|worksuit|sweater|trouser|denim/;

    // Clone a sculpted SkinnedMesh worker from crew_workers.glb with its own independent Skeleton (tracked for dispose).
    function cloneSkinnedWorker(src, tintHex, scale) {
      const clone = src.clone(true);
      const boneMap = new Map();
      const pairs = [];
      (function walk(a, b) {
        if (a.isBone) boneMap.set(a, b);
        if (a.isSkinnedMesh) pairs.push([a, b]);
        for (let i = 0; i < Math.min(a.children.length, b.children.length); i++) walk(a.children[i], b.children[i]);
      })(src, clone);
      pairs.forEach(function (pr) {
        const sk = pr[0].skeleton;
        if (!sk) return;
        const nextSk = new THREE.Skeleton(
          sk.bones.map(function (b) { return boneMap.get(b) || b; }),
          sk.boneInverses.map(function (m) { return m.clone(); })
        );
        owned.skeletons.add(nextSk);
        pr[1].bind(nextSk, pr[0].bindMatrix);
      });
      clone.scale.setScalar(scale || 1);
      const bones = {};
      const matCache = new Map();
      const tintColor = tintHex ? new THREE.Color(tintHex) : null;
      const prepMat = function (m) {
        if (!m) return m;
        if (matCache.has(m)) return matCache.get(m);
        const nm = (m.name || "").toLowerCase();
        const isHairWisp = nm.indexOf("hair_card") !== -1 || nm.indexOf("hair_strand") !== -1;
        const isEyelash = nm.indexOf("eyelash") !== -1;
        const isTintable = !!(tintColor && WORKER_FABRIC_RE.test(nm) && nm.indexOf("hivis") === -1 && nm.indexOf("vest") === -1 && m.color);
        let out = m;
        if (isTintable || isHairWisp || isEyelash) {
          out = m.clone();
          if (isTintable) out.color.multiply(tintColor);
          if (isHairWisp) {
            out.alphaToCoverage = true;
            out.transparent = false;
            out.depthWrite = true;
            out.alphaTest = 0.12;
            out.side = THREE.DoubleSide;
            out.roughness = Math.max(out.roughness || 0.5, 0.48);
          } else if (isEyelash) {
            out.alphaToCoverage = false;
            out.transparent = true;
            out.depthWrite = false;
            out.alphaTest = 0;
            out.side = THREE.DoubleSide;
          }
          owned.mats.add(out);
        }
        matCache.set(m, out);
        return out;
      };
      clone.traverse(function (o) {
        if (o.isBone) {
          const k = o.name.replace(/_\d+$/, "");
          if (!bones[k]) bones[k] = o;
        }
        if (!o.isMesh) return;
        o.castShadow = true;
        o.receiveShadow = true;
        o.frustumCulled = false;
        o.material = Array.isArray(o.material) ? o.material.map(prepMat) : prepMat(o.material);
      });
      return { body: clone, bones: bones, usingCrewGlb: true };
    }

    // Crisp yellow industrial hard hat mounted on a worker's head/skull bone, tracked for clean WebGL disposal.
    function attachHardHat(parentBone, yOffset, zOffset) {
      if (!parentBone) return null;
      const hat = new THREE.Group();
      hat.name = "plant_floor_worker_hardhat";
      hat.position.set(0, yOffset, zOffset);
      const hatMat = new THREE.MeshStandardMaterial({ name: "pf_worker_hardhat", color: 0xe8b218, roughness: 0.34, metalness: 0.05 });
      const bandMat = new THREE.MeshStandardMaterial({ name: "pf_worker_hardhat_band", color: 0x1e2124, roughness: 0.65, metalness: 0.1 });
      owned.mats.add(hatMat);
      owned.mats.add(bandMat);
      const domeGeo = new THREE.SphereGeometry(0.118, 16, 10, 0, Math.PI * 2, 0, Math.PI * 0.56);
      domeGeo.scale(0.95, 0.92, 1.08);
      const brimGeo = new THREE.CylinderGeometry(0.122, 0.132, 0.014, 18);
      brimGeo.scale(0.96, 1.0, 1.12);
      const visorGeo = new THREE.BoxGeometry(0.145, 0.012, 0.075);
      const ridgeGeo = new THREE.BoxGeometry(0.032, 0.022, 0.19);
      owned.geos.add(domeGeo);
      owned.geos.add(brimGeo);
      owned.geos.add(visorGeo);
      owned.geos.add(ridgeGeo);
      const dome = new THREE.Mesh(domeGeo, hatMat);
      dome.castShadow = true;
      hat.add(dome);
      const brim = new THREE.Mesh(brimGeo, hatMat);
      brim.position.set(0, -0.008, 0.01);
      hat.add(brim);
      const visor = new THREE.Mesh(visorGeo, hatMat);
      visor.position.set(0, -0.012, 0.128);
      visor.rotation.x = 0.14;
      hat.add(visor);
      const ridge = new THREE.Mesh(ridgeGeo, hatMat);
      ridge.position.set(0, 0.102, 0.0);
      hat.add(ridge);
      const rim = new THREE.Mesh(new THREE.CylinderGeometry(0.112, 0.112, 0.016, 16), bandMat);
      owned.geos.add(rim.geometry);
      rim.position.set(0, -0.014, 0);
      hat.add(rim);
      parentBone.add(hat);
      return hat;
    }

    // Articulated fallback worker rig (used when crew_workers.glb is unavailable in unit tests) with matching bone keys.
    function createProceduralWorkerRig(cfg) {
      const body = new THREE.Group();
      body.name = cfg.name || "plant_floor_proc_worker";
      const skinMat = new THREE.MeshStandardMaterial({ color: 0xc89572, roughness: 0.72, metalness: 0 });
      const shirtMat = new THREE.MeshStandardMaterial({ color: cfg.shirtColor || 0x2c3c4c, roughness: 0.85, metalness: 0 });
      const vestMat = new THREE.MeshStandardMaterial({ color: 0xcfe022, roughness: 0.58, metalness: 0.04 });
      const stripeMat = new THREE.MeshStandardMaterial({ color: 0xd8dce0, roughness: 0.3, metalness: 0.45 });
      const pantsMat = new THREE.MeshStandardMaterial({ color: 0x28303b, roughness: 0.88, metalness: 0 });
      const bootMat = new THREE.MeshStandardMaterial({ color: 0x221b16, roughness: 0.75, metalness: 0.05 });
      [skinMat, shirtMat, vestMat, stripeMat, pantsMat, bootMat].forEach(function (m) { owned.mats.add(m); });

      function addPart(geo, mat, parent, x, y, z) {
        owned.geos.add(geo);
        const m = new THREE.Mesh(geo, mat);
        m.position.set(x, y, z);
        m.castShadow = true;
        m.receiveShadow = true;
        parent.add(m);
        return m;
      }

      const hips = new THREE.Group();
      hips.position.set(0, 0.94, 0);
      body.add(hips);
      addPart(new THREE.BoxGeometry(0.32, 0.16, 0.21), pantsMat, hips, 0, -0.02, 0);

      const spine03 = new THREE.Group();
      spine03.position.set(0, 0.08, 0);
      hips.add(spine03);
      addPart(new THREE.BoxGeometry(0.36, 0.46, 0.23), shirtMat, spine03, 0, 0.23, 0);
      addPart(new THREE.BoxGeometry(0.375, 0.40, 0.245), vestMat, spine03, 0, 0.22, 0);
      addPart(new THREE.BoxGeometry(0.382, 0.04, 0.252), stripeMat, spine03, 0, 0.14, 0);
      addPart(new THREE.BoxGeometry(0.382, 0.04, 0.252), stripeMat, spine03, 0, 0.27, 0);

      const neck01 = new THREE.Group();
      neck01.position.set(0, 0.48, 0);
      spine03.add(neck01);
      addPart(new THREE.CylinderGeometry(0.055, 0.06, 0.09, 10), skinMat, neck01, 0, 0.04, 0);
      const head = new THREE.Group();
      head.position.set(0, 0.08, 0);
      neck01.add(head);
      addPart(new THREE.SphereGeometry(0.105, 14, 12), skinMat, head, 0, 0.09, 0.01);
      if (cfg.hardHat) {
        attachHardHat(head, 0.165, 0.01);
      } else {
        const capMat = new THREE.MeshStandardMaterial({ color: 0x26313e, roughness: 0.82, metalness: 0 });
        owned.mats.add(capMat);
        addPart(new THREE.SphereGeometry(0.11, 14, 10, 0, Math.PI * 2, 0, Math.PI * 0.54), capMat, head, 0, 0.11, 0.01);
        addPart(new THREE.BoxGeometry(0.13, 0.012, 0.08), capMat, head, 0, 0.105, 0.105);
      }

      const bones = { hips: hips, spine03: spine03, neck01: neck01, head: head };
      ["l", "r"].forEach(function (sd) {
        const sgn = sd === "l" ? 1 : -1;
        const uArm = new THREE.Group();
        uArm.position.set(sgn * 0.22, 0.41, 0);
        spine03.add(uArm);
        addPart(new THREE.CylinderGeometry(0.052, 0.046, 0.28, 10), shirtMat, uArm, 0, -0.14, 0);
        const lArm = new THREE.Group();
        lArm.position.set(0, -0.28, 0);
        uArm.add(lArm);
        addPart(new THREE.CylinderGeometry(0.044, 0.036, 0.26, 10), skinMat, lArm, 0, -0.13, 0);
        addPart(new THREE.BoxGeometry(0.065, 0.09, 0.04), skinMat, lArm, 0, -0.28, 0.01);
        bones["upperarm01_" + sd] = uArm;
        bones["lowerarm01_" + sd] = lArm;

        const uLeg = new THREE.Group();
        uLeg.position.set(sgn * 0.105, -0.05, 0);
        hips.add(uLeg);
        addPart(new THREE.CylinderGeometry(0.072, 0.058, 0.42, 10), pantsMat, uLeg, 0, -0.21, 0);
        const lLeg = new THREE.Group();
        lLeg.position.set(0, -0.42, 0);
        uLeg.add(lLeg);
        addPart(new THREE.CylinderGeometry(0.056, 0.045, 0.40, 10), pantsMat, lLeg, 0, -0.20, 0);
        const foot = new THREE.Group();
        foot.position.set(0, -0.40, 0);
        lLeg.add(foot);
        addPart(new THREE.BoxGeometry(0.10, 0.08, 0.24), bootMat, foot, 0, -0.03, 0.05);
        bones["upperleg01_" + sd] = uLeg;
        bones["lowerleg01_" + sd] = lLeg;
        bones["foot_" + sd] = foot;
      });
      return { body: body, bones: bones, usingCrewGlb: false };
    }

    function curlWorkerFingers(b, amt) {
      ["l", "r"].forEach(function (sd) {
        const sgn = sd === "l" ? -1 : 1;
        for (let f = 2; f <= 5; f++) {
          const w = 0.8 + (f - 2) * 0.12;
          const b1 = b["finger" + f + "_1_" + sd], b2 = b["finger" + f + "_2_" + sd];
          if (b1) b1.rotation.z = sgn * amt * w;
          if (b2) b2.rotation.z = sgn * amt * w * 0.85;
        }
      });
    }

    // Build a realistic heavy steel stamping die set + 4-leg alloy chain bridle + coiled yellow pendant detail
    // hanging from the crane hook eye (-6.6, 4.44, -51.0). Only used when plant_floor_crane_pendant is not in GLB.
    function buildCraneDieLoad() {
      const holder = new THREE.Group();
      holder.name = "plant_floor_crane_procedural_rig";
      const loadPivot = new THREE.Group();
      loadPivot.name = "plant_floor_crane_load_pivot";
      loadPivot.position.set(-6.6, 4.44, -51.0);
      holder.add(loadPivot);

      const steelDark = new THREE.MeshStandardMaterial({ name: "pf_die_steel_dark", color: 0x5c646d, roughness: 0.42, metalness: 0.55 });
      const steelMachined = new THREE.MeshStandardMaterial({ name: "pf_die_steel_machined", color: 0xa2abb5, roughness: 0.30, metalness: 0.72 });
      const steelPainted = new THREE.MeshStandardMaterial({ name: "pf_die_enamel", color: 0x3f5b70, roughness: 0.46, metalness: 0.22 });
      const chainMat = new THREE.MeshStandardMaterial({ name: "pf_die_chain", color: 0x454a52, roughness: 0.42, metalness: 0.76 });
      const bronzeMat = new THREE.MeshStandardMaterial({ name: "pf_die_bronze", color: 0xc29244, roughness: 0.34, metalness: 0.72 });
      const stripeMat = new THREE.MeshStandardMaterial({ name: "pf_die_safety_yellow", color: 0xdca018, roughness: 0.46, metalness: 0.1 });
      const cordYellow = new THREE.MeshStandardMaterial({ name: "pf_pendant_cord_yellow", color: 0xe6ae18, roughness: 0.5, metalness: 0.05 });
      const estopRed = new THREE.MeshStandardMaterial({ name: "pf_pendant_estop_red", color: 0xc8221a, roughness: 0.38, metalness: 0.08 });
      const btnDark = new THREE.MeshStandardMaterial({ name: "pf_pendant_btn_dark", color: 0x1a1c1e, roughness: 0.65, metalness: 0.1 });
      [steelDark, steelMachined, steelPainted, chainMat, bronzeMat, stripeMat, cordYellow, estopRed, btnDark].forEach(function (m) { owned.mats.add(m); });

      function addMesh(geo, mat, parent, x, y, z) {
        owned.geos.add(geo);
        const m = new THREE.Mesh(geo, mat);
        m.position.set(x, y, z);
        m.castShadow = true;
        m.receiveShadow = true;
        parent.add(m);
        return m;
      }

      // Master link & forged clevis shackle seated in the crane hook eye.
      const linkMesh = addMesh(new THREE.TorusGeometry(0.068, 0.017, 10, 18), chainMat, loadPivot, 0, -0.04, 0);
      linkMesh.rotation.y = Math.PI / 2;
      addMesh(new THREE.CylinderGeometry(0.022, 0.022, 0.09, 10), steelMachined, loadPivot, 0, -0.11, 0);

      // Heavy stamping die set centered 1.62 m below the hook (world y = 2.48..3.16, safely above floor and head height).
      const dieY = -1.62;
      // Lower machined tool-steel die shoe + clamping ears.
      addMesh(new THREE.BoxGeometry(1.26, 0.14, 0.90), steelDark, loadPivot, 0, dieY - 0.25, 0);
      addMesh(new THREE.BoxGeometry(1.36, 0.07, 0.26), steelMachined, loadPivot, 0, dieY - 0.285, 0);
      // Inner hardened stamping die cavity / punch block.
      addMesh(new THREE.BoxGeometry(0.96, 0.34, 0.64), steelMachined, loadPivot, 0, dieY - 0.01, 0);
      // Side die-guide ribs.
      addMesh(new THREE.BoxGeometry(1.02, 0.10, 0.70), steelDark, loadPivot, 0, dieY - 0.02, 0);
      // Upper punch shoe painted industrial blue-gray with high-contrast safety yellow rim bands.
      addMesh(new THREE.BoxGeometry(1.22, 0.14, 0.86), steelPainted, loadPivot, 0, dieY + 0.23, 0);
      addMesh(new THREE.BoxGeometry(1.23, 0.045, 0.87), stripeMat, loadPivot, 0, dieY + 0.23, 0);
      // Four precision steel guide posts with bronze sleeve bushings at the four die corners.
      const postGeo = new THREE.CylinderGeometry(0.036, 0.036, 0.56, 12);
      const bushGeo = new THREE.CylinderGeometry(0.052, 0.052, 0.14, 12);
      const lugGeo = new THREE.TorusGeometry(0.044, 0.013, 8, 14);
      owned.geos.add(postGeo);
      owned.geos.add(bushGeo);
      owned.geos.add(lugGeo);
      const corners = [[-0.50, -0.34], [0.50, -0.34], [-0.50, 0.34], [0.50, 0.34]];
      const topPt = new THREE.Vector3(0, -0.11, 0);
      const upVec = new THREE.Vector3(0, 1, 0);
      const slingGeo = new THREE.CylinderGeometry(0.013, 0.013, 1.0, 8);
      const collarGeo = new THREE.CylinderGeometry(0.022, 0.022, 0.042, 8);
      owned.geos.add(slingGeo);
      owned.geos.add(collarGeo);
      corners.forEach(function (c) {
        const px = c[0], pz = c[1];
        const post = new THREE.Mesh(postGeo, steelMachined);
        post.position.set(px, dieY + 0.02, pz);
        post.castShadow = true;
        loadPivot.add(post);
        const bush = new THREE.Mesh(bushGeo, bronzeMat);
        bush.position.set(px, dieY + 0.12, pz);
        loadPivot.add(bush);
        const lug = new THREE.Mesh(lugGeo, chainMat);
        lug.position.set(px, dieY + 0.33, pz);
        lug.rotation.y = Math.atan2(px, pz);
        loadPivot.add(lug);

        // Alloy chain sling leg connecting master link down to each forged corner lug.
        const botPt = new THREE.Vector3(px, dieY + 0.35, pz);
        const diff = new THREE.Vector3().subVectors(botPt, topPt);
        const len = diff.length();
        const mid = new THREE.Vector3().addVectors(topPt, botPt).multiplyScalar(0.5);
        const q = new THREE.Quaternion().setFromUnitVectors(upVec, diff.clone().normalize());
        const leg = new THREE.Mesh(slingGeo, chainMat);
        leg.position.copy(mid);
        leg.quaternion.copy(q);
        leg.scale.set(1, len, 1);
        leg.castShadow = true;
        loadPivot.add(leg);
        for (let k = 1; k <= 5; k++) {
          const f = k / 6;
          const col = new THREE.Mesh(collarGeo, chainMat);
          col.position.lerpVectors(topPt, botPt, f);
          col.quaternion.copy(q);
          loadPivot.add(col);
        }
      });

      // Yellow coiled strain-relief pendant cord & push-button detail on the existing GLB pendant (-6.4, 1.3..1.65, -50.75).
      const pendantGroup = new THREE.Group();
      pendantGroup.name = "plant_floor_crane_pendant_detail";
      const coilRingGeo = new THREE.TorusGeometry(0.022, 0.006, 6, 12);
      owned.geos.add(coilRingGeo);
      for (let i = 0; i < 12; i++) {
        const ring = new THREE.Mesh(coilRingGeo, cordYellow);
        ring.position.set(-6.40, 1.66 + i * 0.034, -50.75);
        ring.rotation.x = Math.PI * 0.44;
        ring.rotation.y = i * 0.35;
        pendantGroup.add(ring);
      }
      // Red E-stop mushroom head + directional button array facing east (+X) toward the crane rigger.
      const estop = addMesh(new THREE.CylinderGeometry(0.02, 0.016, 0.022, 10), estopRed, pendantGroup, -6.342, 1.59, -50.75);
      estop.rotation.z = -Math.PI / 2;
      const btnGeo = new THREE.CylinderGeometry(0.013, 0.013, 0.014, 10);
      owned.geos.add(btnGeo);
      for (let b = 0; b < 4; b++) {
        const btn = new THREE.Mesh(btnGeo, btnDark);
        btn.position.set(-6.345, 1.52 - b * 0.052, -50.75);
        btn.rotation.z = -Math.PI / 2;
        pendantGroup.add(btn);
      }
      holder.add(pendantGroup);

      return { root: holder, pivot: loadPivot };
    }

    function poseForkliftDriver(driver, steerBias, lookYaw, leverReach, breath) {
      const b = driver.bones;
      if (!b) return;
      // Keep thighs centered clear of side hip bolsters and extend shins/ankles so BOTH boot soles rest solidly
      // grounded flat on the y = 0.40 cab floorboard & pedal deck with zero toe hover.
      ["l", "r"].forEach(function (sd) {
        const sgn = sd === "l" ? 1 : -1;
        const hipPitch = sd === "l" ? -1.36 : -1.33;
        const kneeBend = sd === "l" ? 1.24 : 1.21;
        const anklePitch = sd === "l" ? 0.13 : 0.13;
        if (b["upperleg01_" + sd]) b["upperleg01_" + sd].rotation.set(hipPitch, 0, sgn * 0.032);
        if (b["lowerleg01_" + sd]) b["lowerleg01_" + sd].rotation.set(kneeBend, 0, 0);
        if (b["foot_" + sd]) b["foot_" + sd].rotation.set(anklePitch, 0, 0);
      });
      if (b.hips) b.hips.rotation.set(0, 0, 0);
      if (b.spine03) b.spine03.rotation.set(0.14 + breath * 0.012, lookYaw * 0.14, 0);
      if (b.spine02) b.spine02.rotation.set(0.06, lookYaw * 0.08, 0);
      if (b.spine01) b.spine01.rotation.set(0, 0, 0);
      if (b.neck01) b.neck01.rotation.set(-0.04, lookYaw * 0.32, 0);
      if (b.head) b.head.rotation.set(-0.04, lookYaw * 0.45, 0);

      // Both hands grip the outer steering wheel rim cleanly (10 and 2 o'clock) well clear of the central steering shaft.
      const lUpper = b.upperarm01_l, lLower = b.lowerarm01_l;
      const rUpper = b.upperarm01_r, rLower = b.lowerarm01_r;
      if (lUpper) {
        lUpper.rotation.order = "YXZ";
        lUpper.rotation.set(-1.14 - steerBias * 0.12, -0.08, -0.10);
      }
      if (lLower) {
        lLower.rotation.order = "YXZ";
        lLower.rotation.set(-0.52 + steerBias * 0.08, -0.14, 0.06);
      }
      if (rUpper) {
        rUpper.rotation.order = "YXZ";
        rUpper.rotation.set(-1.14 + steerBias * 0.12 - leverReach * 0.08, 0.08, 0.10);
      }
      if (rLower) {
        rLower.rotation.order = "YXZ";
        rLower.rotation.set(-0.52 - steerBias * 0.08 + leverReach * 0.12, 0.14, -0.06);
      }
      if (b.wrist_l) b.wrist_l.rotation.set(0, 0, -0.12);
      if (b.wrist_r) b.wrist_r.rotation.set(0, 0, 0.12);
      curlWorkerFingers(b, 0.68);
    }

    // Pose the floor crane rigger: calibrated biomechanical stride while holding the pendant, standing & looking up
    // while dwelling, or relaxed standby posture clear of the pendant when the line is stopped.
    function poseCraneOperator(op, walkAmt, walkPhase, holdSide, lookUpAmt, breath) {
      const b = op.bones;
      if (!b) return;
      const w = Math.max(0, Math.min(1, walkAmt));
      const bio = typeof window !== "undefined" && window.EPIPHANY_PROLOGUE && window.EPIPHANY_PROLOGUE.biomech;
      const walkPose = (w > 0.01 && bio && bio.computeWalkPose)
        ? bio.computeWalkPose(walkPhase, w, w, op.walkCalib || null, {})
        : null;
      const scaleInv = 1 / ((op.body && op.body.scale && op.body.scale.x > 0.2) ? op.body.scale.x : 1);
      if (b.hips && op.hipsRestPos) {
        b.hips.position.set(
          op.hipsRestPos.x + (walkPose ? walkPose.pelvisShiftX * scaleInv : 0),
          op.hipsRestPos.y + (walkPose ? walkPose.pelvisBobY * scaleInv : 0),
          op.hipsRestPos.z
        );
      }
      ["l", "r"].forEach(function (sd) {
        const sgn = sd === "l" ? 1 : -1;
        const ws = walkPose ? walkPose[sd] : null;
        if (ws) {
          if (b["upperleg01_" + sd]) b["upperleg01_" + sd].rotation.set(ws.upperleg[0], ws.upperleg[1], ws.upperleg[2]);
          if (b["lowerleg01_" + sd]) b["lowerleg01_" + sd].rotation.set(ws.lowerleg[0], ws.lowerleg[1], ws.lowerleg[2]);
          if (b["foot_" + sd]) b["foot_" + sd].rotation.set(ws.foot[0], ws.foot[1], ws.foot[2]);
          if (b["toe1_1_" + sd]) b["toe1_1_" + sd].rotation.set(ws.toe[0], ws.toe[1], ws.toe[2]);
        } else {
          if (b["upperleg01_" + sd]) b["upperleg01_" + sd].rotation.set(sd === "l" ? -0.02 : 0.02, 0, sgn * 0.012);
          if (b["lowerleg01_" + sd]) b["lowerleg01_" + sd].rotation.set(sd === "l" ? 0.04 : 0.02, 0, 0);
          if (b["foot_" + sd]) b["foot_" + sd].rotation.set(0, 0, 0);
          if (b["toe1_1_" + sd]) b["toe1_1_" + sd].rotation.set(0, 0, 0);
        }

        const isHolding = holdSide === sd;
        const uArm = b["upperarm01_" + sd], lArm = b["lowerarm01_" + sd];
        if (isHolding) {
          // Arm raised straight forward holding the yellow pendant control station at chest height (y = 1.40).
          if (uArm) {
            uArm.rotation.order = "YXZ";
            uArm.rotation.set(-0.96 - breath * 0.012, -sgn * 0.06, -sgn * 0.03);
          }
          if (lArm) {
            lArm.rotation.order = "YXZ";
            lArm.rotation.set(-0.62, -sgn * 0.04, 0);
          }
          if (b["wrist_" + sd]) b["wrist_" + sd].rotation.set(-0.08, 0, -sgn * 0.06);
          if (b["clavicle_" + sd]) b["clavicle_" + sd].rotation.set(0, 0, -sgn * 0.02);
        } else if (ws) {
          if (uArm) {
            uArm.rotation.order = "YXZ";
            uArm.rotation.set(ws.upperarm[0], ws.upperarm[1], ws.upperarm[2]);
          }
          if (lArm) {
            lArm.rotation.order = "YXZ";
            lArm.rotation.set(ws.lowerarm[0], ws.lowerarm[1], ws.lowerarm[2]);
          }
          if (b["wrist_" + sd]) b["wrist_" + sd].rotation.set(ws.wrist[0], ws.wrist[1], ws.wrist[2]);
          if (b["clavicle_" + sd]) b["clavicle_" + sd].rotation.set(ws.clavicle[0], ws.clavicle[1], ws.clavicle[2]);
        } else {
          // Free arm hangs naturally relaxed beside ribs (compensating baked outward arm clearance).
          if (uArm) {
            uArm.rotation.order = "YXZ";
            uArm.rotation.set(sd === "l" ? -0.02 : 0.02, 0, -sgn * 0.035);
          }
          if (lArm) {
            lArm.rotation.order = "YXZ";
            lArm.rotation.set(-0.06, -sgn * 0.05, sgn * 0.01);
          }
          if (b["wrist_" + sd]) b["wrist_" + sd].rotation.set(0, 0, -sgn * 0.02);
          if (b["clavicle_" + sd]) b["clavicle_" + sd].rotation.set(0, 0, -sgn * 0.02);
        }
        // Only grip fingers on the pendant-holding hand; preserve baked natural relaxed hand curl on the free hand.
        const fAmt = isHolding ? 0.50 : 0.0;
        const fSgn = sd === "l" ? -1 : 1;
        for (let f = 2; f <= 5; f++) {
          const fw = 0.8 + (f - 2) * 0.12;
          const b1 = b["finger" + f + "_1_" + sd], b2 = b["finger" + f + "_2_" + sd];
          if (b1) b1.rotation.z = fSgn * fAmt * fw;
          if (b2) b2.rotation.z = fSgn * fAmt * fw * 0.85;
        }
      });
      if (walkPose) {
        if (b.hips) b.hips.rotation.set(walkPose.hips[0], walkPose.hips[1], walkPose.hips[2]);
        if (b.spine03) b.spine03.rotation.set(walkPose.spine03[0] - lookUpAmt * 0.08 + breath * 0.014, walkPose.spine03[1], walkPose.spine03[2]);
        if (b.spine02) b.spine02.rotation.set(walkPose.spine02[0] - lookUpAmt * 0.05, walkPose.spine02[1], walkPose.spine02[2]);
        if (b.spine01) b.spine01.rotation.set(walkPose.spine01[0], walkPose.spine01[1], walkPose.spine01[2]);
      } else {
        if (b.hips) b.hips.rotation.set(0, 0, 0.012);
        if (b.spine03) b.spine03.rotation.set(-lookUpAmt * 0.08 + breath * 0.014, 0, -0.012);
        if (b.spine02) b.spine02.rotation.set(-lookUpAmt * 0.05, 0, 0);
        if (b.spine01) b.spine01.rotation.set(0, 0, 0);
      }
      if (b.neck01) b.neck01.rotation.set(-lookUpAmt * 0.18, walkPose ? walkPose.neckCounterYaw * 0.5 : 0, 0);
      if (b.head) b.head.rotation.set(-lookUpAmt * 0.26, walkPose ? walkPose.neckCounterYaw * 0.5 : 0, 0);
    }

    function wrapAngle(a) {
      while (a > Math.PI) a -= Math.PI * 2;
      while (a < -Math.PI) a += Math.PI * 2;
      return a;
    }

    function createSoftRadialTexture(size, innerAlpha, power) {
      const n = size || 64;
      const data = new Uint8Array(n * n * 4);
      const half = (n - 1) * 0.5;
      const pow = power || 2.1;
      const gain = innerAlpha || 1.0;
      for (let y = 0; y < n; y++) {
        for (let x = 0; x < n; x++) {
          const dx = (x - half) / half;
          const dy = (y - half) / half;
          const r = Math.min(1, Math.hypot(dx, dy));
          const a = Math.pow(Math.max(0, 1 - r), pow) * gain;
          const idx = (y * n + x) * 4;
          data[idx] = 255;
          data[idx + 1] = 255;
          data[idx + 2] = 255;
          data[idx + 3] = Math.round(Math.max(0, Math.min(1, a)) * 255);
        }
      }
      const tex = new THREE.DataTexture(data, n, n, THREE.RGBAFormat);
      tex.needsUpdate = true;
      owned.texs.add(tex);
      return tex;
    }

    function prepareFloor(spaceRoot, crewScene) {
      const pressRamByIndex = {};
      spaceRoot.traverse(function (o) {
        if (!o.isMesh) return;
        const m = o.material;
        if (m && m.name === "pf_window") floor.windowMat = m;
        const a = /^plant_floor_andon_(red|yellow|green)$/.exec(o.name || "");
        if (a) floor.andon[a[1]] = { mat: m, base: m.emissiveIntensity };
        const r = /^plant_floor_press_(\d)_ram$/.exec(o.name || "");
        if (r) {
          const entry = { obj: o, y0: o.position.y, phase: Number(r[1]) * 0.17, index: Number(r[1]) };
          floor.rams.push(entry);
          pressRamByIndex[entry.index] = entry;
        }
      });

      // 1. Overhead bridge crane: separate the moving bridge/hoist/pendant (z around -51) from the static runway rails.
      const craneNode = spaceRoot.getObjectByName("plant_floor_crane");
      if (craneNode) {
        // Resolve dedicated GLB pendant/load nodes BEFORE splitting craneNode children into the detached bridge group,
        // so a child plant_floor_crane_pendant is never missed and never double-rendered with the procedural fallback rig.
        const glbPendant = spaceRoot.getObjectByName("plant_floor_crane_pendant");
        const glbLoad = spaceRoot.getObjectByName("plant_floor_crane_load");
        const bridge = new THREE.Group();
        bridge.name = "plant_floor_crane_bridge";
        bridge.userData.noMerge = true;
        const craneMeshes = [];
        craneNode.traverse(function (c) {
          if (c.isMesh && c !== glbPendant && c !== glbLoad) craneMeshes.push(c);
        });
        craneMeshes.forEach(function (mesh) {
          const origGeo = mesh.geometry;
          const parts = splitGeometryByTriangleZ(origGeo, -52.5, -49.5, 3.0);
          if (!parts.moving) return;
          if (!parts.staticGeo) {
            bridge.add(mesh);
          } else {
            owned.geos.add(origGeo);
            owned.geos.add(parts.staticGeo);
            owned.geos.add(parts.moving);
            mesh.geometry = parts.staticGeo;
            const mv = new THREE.Mesh(parts.moving, mesh.material);
            mv.name = (mesh.name || "plant_floor_crane") + "_bridge";
            mv.castShadow = mesh.castShadow;
            mv.receiveShadow = mesh.receiveShadow;
            bridge.add(mv);
          }
        });
        ["plant_floor_crane_rating_n", "plant_floor_crane_rating_s", "plant_floor_crane_pendant", "plant_floor_crane_load"].forEach(function (nm) {
          const part = spaceRoot.getObjectByName(nm);
          if (part) bridge.add(part);
        });
        // If plant_floor.glb does not carry a dedicated crane pendant/load rig, attach the procedural fallback rig.
        let procLoad = null;
        if (!glbPendant) {
          procLoad = buildCraneDieLoad();
          bridge.add(procLoad.root);
        }
        // Pulsing amber travel beacon mounted on the south underside of the bridge girder (off when parked/stopped).
        const beaconGeo = new THREE.CylinderGeometry(0.075, 0.085, 0.13, 12);
        const beaconMat = new THREE.MeshStandardMaterial({
          name: "pf_crane_beacon", color: 0xd87a10, emissive: 0xff9a18, emissiveIntensity: 0.08, roughness: 0.28, metalness: 0.1
        });
        owned.geos.add(beaconGeo);
        owned.mats.add(beaconMat);
        const beaconMesh = new THREE.Mesh(beaconGeo, beaconMat);
        beaconMesh.name = "plant_floor_crane_beacon";
        beaconMesh.position.set(-6.6, 8.07, -50.42);
        bridge.add(beaconMesh);
        const beaconLight = new THREE.PointLight(0xff9c1c, 0, 14, 2);
        beaconLight.position.set(-6.6, 7.92, -50.42);
        bridge.add(beaconLight);
        lights.push(beaconLight);
        spaceRoot.add(bridge);

        // Start parked at dz = 0.0 (exact baked bridge position), entering TRAVEL_OUT cleanly once setLineRunning(true).
        // Solving frac(u) = (0 - (-5.5)) / 9.0 = 5.5/9.0 gives u = 8.2778 s inside the 14 s traverse.
        const initStateT = (5.5 / CRANE_SPAN) * (CRANE_TRAVEL_DUR - CRANE_RAMP) + 0.5 * CRANE_RAMP;
        floor.crane = {
          bridge: bridge, beaconMat: beaconMat, beaconLight: beaconLight,
          load: procLoad ? procLoad.pivot : (glbLoad || glbPendant || null),
          loadSway: 0, loadSwayVel: 0,
          state: "TRAVEL_OUT", stateT: initStateT,
          speedBlend: 0, velocity: 0, isMoving: false
        };

        // Grounded floor crane rigger standing safely clear of the suspended die (2.1 m east) holding the offset pendant (-4.50, 1.40, -50.62).
        const opRoot = new THREE.Group();
        opRoot.name = "plant_floor_crane_operator";
        opRoot.userData.noMerge = true;
        const riggerSrc = crewScene ? crewScene.getObjectByName("worker_packer") : null;
        const rigger = riggerSrc
          ? cloneSkinnedWorker(riggerSrc, 0x5c6d7a, 0.95)
          : createProceduralWorkerRig({ name: "plant_floor_crane_operator_rig", shirtColor: 0x2c3c4c, hardHat: true });
        if (rigger.usingCrewGlb) {
          attachHardHat(rigger.bones.skull || rigger.bones.head, rigger.bones.skull ? 0.066 : 0.145, 0.010);
        }
        opRoot.add(rigger.body);
        opRoot.position.set(-3.94, 0, -50.62 + 0.19);
        opRoot.rotation.y = -Math.PI / 2;
        spaceRoot.add(opRoot);
        opRoot.userData.bones = rigger.bones;
        opRoot.userData.body = rigger.body;
        const bioCal = typeof window !== "undefined" && window.EPIPHANY_PROLOGUE && window.EPIPHANY_PROLOGUE.biomech && window.EPIPHANY_PROLOGUE.biomech.calibrateSkeleton;
        const riggerCalib = bioCal ? bioCal(opRoot, THREE) : null;
        floor.craneOperator = {
          root: opRoot, body: rigger.body, bones: rigger.bones, usingCrewGlb: rigger.usingCrewGlb,
          hipsRestPos: rigger.bones.hips ? rigger.bones.hips.position.clone() : null,
          walkCalib: riggerCalib,
          walkPhase: 0, walkAmt: 0, walking: false, lookingUp: false, lookUpAmt: 0,
          pendantZ: -50.62, activeX: -4.25, dwellX: -3.94, standbyX: -3.94,
          dwellZOff: 0.19, walkZOff: 0.54, curX: -3.94, curZOff: 0.19, curYaw: -Math.PI / 2
        };
        poseCraneOperator(floor.craneOperator, 0, 0, "r", 0.25, 0);
      }

      // 2. Rear-aisle forklift: pivot around its baked origin (-18.4, 0, -22.6) with seated driver, decals, strobe, and headlights.
      const fkNode = spaceRoot.getObjectByName("plant_floor_forklift");
      if (fkNode) {
        const pivot = new THREE.Group();
        pivot.name = "plant_floor_forklift_pivot";
        pivot.userData.noMerge = true;
        const inner = new THREE.Group();
        inner.position.set(18.4, 0, 22.6);
        pivot.add(inner);
        inner.add(fkNode);
        ["plant_floor_forklift_brand_back", "plant_floor_forklift_brand_l", "plant_floor_forklift_brand_r", "plant_floor_forklift_capacity"].forEach(function (nm) {
          const dec = spaceRoot.getObjectByName(nm);
          if (dec) inner.add(dec);
        });
        let strobeMat = null;
        let headMat = null;
        fkNode.traverse(function (c) {
          if (!c.isMesh || !c.material) return;
          const m = c.material;
          if (m.name === "pf_strobe_amber") {
            const cl = m.clone();
            cl.color = new THREE.Color(0xffa424);
            cl.emissive = new THREE.Color(0xff9a16);
            cl.emissiveIntensity = 0.25;
            cl.transparent = true;
            cl.opacity = 0.78;
            cl.roughness = 0.18;
            cl.metalness = 0.05;
            cl.depthWrite = false;
            owned.mats.add(cl);
            c.material = cl;
            strobeMat = cl;
          } else if (m.name === "pi_plastic" && c.geometry) {
            c.geometry.computeBoundingBox();
            const bb = c.geometry.boundingBox;
            if (bb && bb.min.y > 1.45 && bb.max.y < 1.8 && bb.max.x < -18.9) {
              const cl = m.clone();
              cl.emissive = new THREE.Color(0xfff0d0);
              cl.emissiveIntensity = 0;
              owned.mats.add(cl);
              c.material = cl;
              headMat = cl;
            }
          }
        });

        // Seated forklift driver inside the cab: contoured cushion top at y = 1.10, seated flush at x = +0.36 facing -X.
        const driverRoot = new THREE.Group();
        driverRoot.name = "plant_floor_forklift_driver";
        driverRoot.userData.noMerge = true;
        driverRoot.position.set(0.36, 0, 0);
        driverRoot.rotation.y = -Math.PI / 2;
        const driverSrc = crewScene ? crewScene.getObjectByName("worker_machinist") : null;
        const driverRig = driverSrc
          ? cloneSkinnedWorker(driverSrc, 0x5c6f7e, 0.93)
          : createProceduralWorkerRig({ name: "plant_floor_forklift_driver_rig", shirtColor: 0x354656, hardHat: false });
        driverRoot.add(driverRig.body);
        pivot.add(driverRoot);
        const driver = {
          root: driverRoot, body: driverRig.body, bones: driverRig.bones, usingCrewGlb: driverRig.usingCrewGlb,
          lookYaw: 0, leverReach: 0
        };
        poseForkliftDriver(driver, 0, 0, 0, 0);
        driverRoot.updateMatrixWorld(true);
        if (driver.bones.upperleg01_l) {
          const hipW = driver.bones.upperleg01_l.getWorldPosition(new THREE.Vector3());
          const pivW = pivot.getWorldPosition(new THREE.Vector3());
          // Seat cushion top is at local y = 1.085; anchor hip joint at y = 1.072 so pelvis rests flush on cushion
          // and both orange boot soles plant solidly on the y = 0.40 cab floorboard with zero toe hover.
          driver.body.position.y += (pivW.y + 1.072) - hipW.y;
        } else {
          driver.body.position.y = 0.18;
        }

        const strobeLight = new THREE.PointLight(0xff9c18, 0, 9, 2);
        strobeLight.position.set(0.72, 2.30, -0.36);
        pivot.add(strobeLight);
        lights.push(strobeLight);

        // Visible rotating amber roof beacon rotor + soft dual-lobe light sweep inside the translucent strobe dome.
        const beaconGroup = new THREE.Group();
        beaconGroup.name = "plant_floor_forklift_beacon_rotor";
        beaconGroup.position.set(0.72, 2.23, -0.36);
        const beaconGlowTex = createSoftRadialTexture(64, 1.0, 1.85);
        const reflectorGeo = new THREE.BoxGeometry(0.032, 0.056, 0.018);
        const reflectorMat = new THREE.MeshStandardMaterial({
          name: "pf_forklift_beacon_reflector", color: 0xffc648, emissive: 0xff9a14,
          emissiveIntensity: 0.15, roughness: 0.22, metalness: 0.65
        });
        const sweepGeo = new THREE.PlaneGeometry(0.42, 0.18);
        sweepGeo.translate(0.21, 0, 0);
        const sweepMat = new THREE.MeshBasicMaterial({
          name: "pf_forklift_beacon_sweep", color: 0xffa624, map: beaconGlowTex,
          transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide
        });
        const haloGeo = new THREE.PlaneGeometry(0.32, 0.32);
        const haloMat = new THREE.MeshBasicMaterial({
          name: "pf_forklift_beacon_halo", color: 0xffb236, map: beaconGlowTex,
          transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide
        });
        owned.geos.add(reflectorGeo);
        owned.geos.add(sweepGeo);
        owned.geos.add(haloGeo);
        owned.mats.add(reflectorMat);
        owned.mats.add(sweepMat);
        owned.mats.add(haloMat);

        const rotorSpin = new THREE.Group();
        rotorSpin.name = "plant_floor_forklift_beacon_spin";
        const reflMesh = new THREE.Mesh(reflectorGeo, reflectorMat);
        reflMesh.position.set(0, 0.01, 0);
        rotorSpin.add(reflMesh);
        for (let bi = 0; bi < 2; bi++) {
          const beam = new THREE.Mesh(sweepGeo, sweepMat);
          beam.position.set(0, 0.015, 0);
          beam.rotation.y = bi * Math.PI;
          rotorSpin.add(beam);
          const beamCross = new THREE.Mesh(sweepGeo, sweepMat);
          beamCross.position.set(0, 0.015, 0);
          beamCross.rotation.y = bi * Math.PI;
          beamCross.rotation.x = Math.PI * 0.5;
          rotorSpin.add(beamCross);
        }
        beaconGroup.add(rotorSpin);
        const haloMesh = new THREE.Mesh(haloGeo, haloMat);
        haloMesh.position.set(0, 0.03, 0);
        beaconGroup.add(haloMesh);
        pivot.add(beaconGroup);

        // Mount forward headlight cone ahead of the mast (-1.12) so it illuminates the aisle without flaring the mast lift cylinder.
        const headLight = new THREE.SpotLight(0xffe6ba, 0, 14, 0.68, 0.85, 2);
        headLight.position.set(-1.12, 1.64, 0);
        headLight.target.position.set(-7.5, 0.15, 0);
        pivot.add(headLight);
        pivot.add(headLight.target);
        lights.push(headLight);

        spaceRoot.add(pivot);
        const startS = 2.6;
        const p0 = sampleForkliftPath(startS);
        pivot.position.set(p0.x, 0, p0.z);
        pivot.rotation.y = p0.yaw;
        floor.forklift = {
          pivot: pivot, strobeMat: strobeMat, headMat: headMat,
          strobeLight: strobeLight, headLight: headLight, driver: driver,
          beaconRotor: rotorSpin, beaconHalo: haloMesh,
          beaconReflectorMat: reflectorMat, beaconSweepMat: sweepMat, beaconHaloMat: haloMat,
          beaconAngle: 0, beaconGlow: 0,
          s: startS, speed: 1.55, curveSpeed: 1.15, currentSpeed: 0, speedBlend: 0,
          stops: [{ s: FORKLIFT_L, pause: 4.8 }, { s: 2 * FORKLIFT_L + FORKLIFT_ARC, pause: 5.2 }],
          nextStopIdx: 0, pauseLeft: 0
        };
      }

      // 3. Conveyor belt UV scroll texture along the +X bracket direction.
      const beltsNode = spaceRoot.getObjectByName("plant_floor_belts");
      if (beltsNode) {
        const beltTex = createBeltTexture();
        let beltMat = null;
        beltsNode.traverse(function (c) {
          if (!c.isMesh || !c.material) return;
          if (!beltMat) {
            beltMat = c.material.clone();
            beltMat.name = "pf_belt_moving";
            beltMat.map = beltTex;
            beltMat.roughness = 0.78;
            beltMat.needsUpdate = true;
            owned.mats.add(beltMat);
          }
          c.material = beltMat;
        });
        if (beltMat) floor.belt = { tex: beltTex, mat: beltMat, speedBlend: 0 };
      }

      // 4. Rhythmic amber press-cycle strobes synchronized to each press ram bottoming out.
      const pressXs = [-11.0, -3.5, 4.0, 11.5];
      if (floor.rams.length) {
        const baseGeo = new THREE.CylinderGeometry(0.055, 0.06, 0.05, 10);
        const domeGeo = new THREE.CylinderGeometry(0.045, 0.05, 0.095, 10);
        const baseMat = new THREE.MeshStandardMaterial({ name: "pf_press_strobe_base", color: 0x242628, roughness: 0.6, metalness: 0.4 });
        owned.geos.add(baseGeo);
        owned.geos.add(domeGeo);
        owned.mats.add(baseMat);
        pressXs.forEach(function (px, idx) {
          const ram = pressRamByIndex[idx + 1] || floor.rams[idx];
          if (!ram) return;
          const domeMat = new THREE.MeshStandardMaterial({
            name: "pf_press_strobe_" + (idx + 1), color: 0xd67c14, emissive: 0xff9614, emissiveIntensity: 0.1, roughness: 0.25, metalness: 0.08
          });
          owned.mats.add(domeMat);
          const bx = px + 1.12, by = 3.32, bz = -34.22;
          const bm = new THREE.Mesh(baseGeo, baseMat);
          bm.position.set(bx, by, bz);
          const dm = new THREE.Mesh(domeGeo, domeMat);
          dm.position.set(bx, by + 0.072, bz);
          const pl = new THREE.PointLight(0xff9614, 0, 5.5, 2);
          pl.position.set(bx, by + 0.14, bz + 0.18);
          spaceRoot.add(bm);
          spaceRoot.add(dm);
          spaceRoot.add(pl);
          lights.push(pl);
          floor.strobes.push({ ram: ram, mat: domeMat, light: pl });
        });
      }

      // 5. Office wall clock hands: pivot existing hands + add a crisp ticking red second hand.
      const clockHands = spaceRoot.getObjectByName("plant_floor_office_clock_hands");
      if (clockHands) {
        const cx = 23.2, cy = 2.2, cz = -20.355;
        const handPivot = new THREE.Group();
        handPivot.name = "plant_floor_office_clock_pivot";
        handPivot.position.set(cx, cy, cz);
        const handOffset = new THREE.Group();
        handOffset.position.set(-cx, -cy, -cz);
        handOffset.add(clockHands);
        handPivot.add(handOffset);

        const secGeo = new THREE.BoxGeometry(0.004, 0.112, 0.003);
        secGeo.translate(0, 0.042, 0);
        const secMat = new THREE.MeshStandardMaterial({ name: "pf_clock_second_hand", color: 0xb8241e, roughness: 0.45, metalness: 0.1 });
        owned.geos.add(secGeo);
        owned.mats.add(secMat);
        const secHand = new THREE.Mesh(secGeo, secMat);
        secHand.name = "plant_floor_office_clock_second_hand";
        secHand.position.set(0, 0, 0.004);
        handPivot.add(secHand);

        spaceRoot.add(handPivot);
        floor.clock = { pivot: handPivot, secondHand: secHand, t: 0 };
      }

      // 6. Press 4 compressed-air blow-off mist/dust puff pool synced to Press 4's stamping ejection stroke.
      const press4Ram = pressRamByIndex[4] || null;
      if (press4Ram) {
        const puffGroup = new THREE.Group();
        puffGroup.name = "plant_floor_press4_air_puffs";
        const puffGeo = new THREE.PlaneGeometry(0.42, 0.42);
        const puffTex = createSoftRadialTexture(64, 0.92, 2.3);
        owned.geos.add(puffGeo);
        const pool = [];
        for (let pi = 0; pi < 10; pi++) {
          const pMat = new THREE.MeshBasicMaterial({
            name: "pf_press4_air_puff_" + pi, color: 0xdce4ec, map: puffTex,
            transparent: true, opacity: 0, depthWrite: false, side: THREE.DoubleSide
          });
          owned.mats.add(pMat);
          const pMesh = new THREE.Mesh(puffGeo, pMat);
          pMesh.visible = false;
          puffGroup.add(pMesh);
          pool.push({
            mesh: pMesh, mat: pMat, age: 0, life: 0,
            vx: 0, vy: 0, vz: 0, baseScale: 0.25, peakOpacity: 0.22
          });
        }
        spaceRoot.add(puffGroup);
        floor.airPuff = {
          ram: press4Ram, group: puffGroup, pool: pool,
          prevCyc: 0, burstCount: 0, activeCount: 0, maxOpacity: 0, nextIdx: 0
        };
      }

      // 7. Top 3-tier red/amber/green stack-light towers on Presses 2, 3, and 4 + cycling pneumatic spark/glint beats.
      [2, 3, 4].forEach(function (pk) {
        const ram = pressRamByIndex[pk] || null;
        if (!ram) return;
        const tiers = {};
        ["red", "amber", "green"].forEach(function (col) {
          const obj = spaceRoot.getObjectByName("plant_floor_press_" + pk + "_stack_" + col);
          if (obj && obj.isMesh && obj.material) {
            const cl = obj.material.clone();
            owned.mats.add(cl);
            obj.material = cl;
            tiers[col] = cl;
          }
        });
        if (tiers.red || tiers.amber || tiers.green) {
          floor.pressStacks.push({ pressIndex: pk, ram: ram, tiers: tiers });
        }
      });

      // Pneumatic die-hit spark/sheen glint + mist beats synced to Presses 2, 3, and 4 stamping strokes.
      const sparkPresses = [
        { idx: 2, x: -3.5, z: -36.0 },
        { idx: 3, x: 4.0, z: -36.0 },
        { idx: 4, x: 11.5, z: -36.0 }
      ].filter(function (sp) { return !!pressRamByIndex[sp.idx]; });
      if (sparkPresses.length) {
        const sparkGroup = new THREE.Group();
        sparkGroup.name = "plant_floor_press_spark_glints";
        const sparkGeo = new THREE.PlaneGeometry(0.18, 0.18);
        const sparkTex = createSoftRadialTexture(32, 1.0, 1.6);
        owned.geos.add(sparkGeo);
        const sparkItems = [];
        sparkPresses.forEach(function (sp) {
          const ram = pressRamByIndex[sp.idx];
          const glints = [];
          for (let gi = 0; gi < 4; gi++) {
            const sMat = new THREE.MeshBasicMaterial({
              name: "pf_press_" + sp.idx + "_spark_" + gi,
              color: gi % 2 === 0 ? 0xffd27a : 0xeef5ff,
              map: sparkTex,
              transparent: true,
              opacity: 0,
              depthWrite: false,
              blending: THREE.AdditiveBlending,
              side: THREE.DoubleSide
            });
            owned.mats.add(sMat);
            const sMesh = new THREE.Mesh(sparkGeo, sMat);
            sMesh.visible = false;
            sparkGroup.add(sMesh);
            glints.push({ mesh: sMesh, mat: sMat, age: 0, life: 0, vx: 0, vy: 0, vz: 0 });
          }
          sparkItems.push({ pressIndex: sp.idx, x: sp.x, z: sp.z, ram: ram, prevCyc: 0, glints: glints, burstCount: 0 });
        });
        spaceRoot.add(sparkGroup);
        floor.pressSparks = { group: sparkGroup, items: sparkItems, activeCount: 0 };
      }

      // 8. Slowly spinning high-bay exhaust fans mounted near the north/south clerestory lines.
      for (let fi = 1; fi <= 4; fi++) {
        const rotor = spaceRoot.getObjectByName("plant_floor_exhaust_fan_" + fi + "_rotor");
        if (rotor) {
          floor.exhaustFans.push({
            name: rotor.name,
            obj: rotor,
            speed: (fi % 2 === 0 ? -1 : 1) * (1.75 + fi * 0.14),
            angle: fi * 0.9
          });
        }
      }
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
      signalState = state || "green";
      if (roadTraffic && signalState === "red" && roadTraffic.redElapsed < 0) roadTraffic.redElapsed = 0;
      if (roadTraffic && signalState !== "red") roadTraffic.redElapsed = -1;
      Object.keys(signal).forEach(function (k) { signal[k].mat.emissiveIntensity = k === state ? signal[k].base : 0; });
    }

    // "red" | "yellow" | "green" | null: which andon lens is lit.
    function setAndon(state) {
      Object.keys(floor.andon).forEach(function (k) {
        const a = floor.andon[k];
        a.mat.emissiveIntensity = k === state ? a.base : 0;
      });
    }

    // Upgrade Roger's hero yellow 4500 LB pallet jack (created by act1_prologue.js) in place with high-craft hydraulic
    // pump block, stepped red cylinder, chrome piston ram, lowering pedal, contoured D-loop tiller handle, chrome
    // control rod, and tandem polyurethane load rollers while preserving all node names, origins, and lift animations.
    let heroJackUpgraded = false;
    function upgradeHeroPalletJack() {
      if (heroJackUpgraded || spaceId !== "plant_floor" || !scene) return;
      const jack = scene.getObjectByName("prologue_pallet_jack");
      if (!jack) return;
      heroJackUpgraded = true;
      if (jack.userData && jack.userData.upgradedHydraulicV2) return;
      const forks = jack.getObjectByName("prologue_pallet_jack_forks");
      const handle = jack.getObjectByName("prologue_pallet_jack_handle");
      if (!forks || !handle) return;

      // Preserve the crisp '4500 LB / HAND LIFT' capacity plate material from the original forks group.
      let capMat = null;
      forks.traverse(function (o) {
        if (o.isMesh && o.material && o.material.map && !capMat) capMat = o.material;
      });

      function clearGroupExcept(grp, keepSet) {
        const drop = grp.children.filter(function (c) { return !keepSet.has(c); });
        drop.forEach(function (c) { grp.remove(c); });
      }
      clearGroupExcept(jack, new Set([forks, handle]));
      clearGroupExcept(forks, new Set());
      clearGroupExcept(handle, new Set());

      const yellowMat = new THREE.MeshStandardMaterial({ name: "pf_hero_jack_yellow", color: 0xe6a814, metalness: 0.24, roughness: 0.38 });
      const darkCastMat = new THREE.MeshStandardMaterial({ name: "pf_hero_jack_cast", color: 0x22262b, metalness: 0.56, roughness: 0.52 });
      const redCylMat = new THREE.MeshStandardMaterial({ name: "pf_hero_jack_red", color: 0xb82218, metalness: 0.30, roughness: 0.34 });
      const chromeMat = new THREE.MeshStandardMaterial({ name: "pf_hero_jack_chrome", color: 0xd8dee4, metalness: 0.88, roughness: 0.16 });
      const rubberMat = new THREE.MeshStandardMaterial({ name: "pf_hero_jack_rubber", color: 0x181a1e, metalness: 0.04, roughness: 0.86 });
      const polyMat = new THREE.MeshStandardMaterial({ name: "pf_hero_jack_poly", color: 0xb84814, metalness: 0.08, roughness: 0.44 });
      const steelWearMat = new THREE.MeshStandardMaterial({ name: "pf_hero_jack_wear", color: 0x8e949b, metalness: 0.72, roughness: 0.38 });
      [yellowMat, darkCastMat, redCylMat, chromeMat, rubberMat, polyMat, steelWearMat].forEach(function (mt) { owned.mats.add(mt); });

      function addPart(geo, matObj, parent, px, py, pz, rx, ry, rz) {
        owned.geos.add(geo);
        const m = new THREE.Mesh(geo, matObj);
        m.position.set(px || 0, py || 0, pz || 0);
        if (rx || ry || rz) m.rotation.set(rx || 0, ry || 0, rz || 0);
        m.castShadow = true;
        m.receiveShadow = true;
        parent.add(m);
        return m;
      }

      // 1. Upgraded lifting fork assembly (animates vertically y: 0 -> +0.13 m cleanly!).
      [-0.19, 0.19].forEach(function (fx) {
        // Tapered heavy C-channel yellow steel fork tine + beveled top shoulders + subtle steel wear strips.
        addPart(new THREE.BoxGeometry(0.162, 0.052, 1.20), yellowMat, forks, fx, 0.058, -0.77);
        addPart(new THREE.BoxGeometry(0.140, 0.010, 1.18), yellowMat, forks, fx, 0.086, -0.77);
        addPart(new THREE.BoxGeometry(0.128, 0.003, 1.06), steelWearMat, forks, fx, 0.0915, -0.79);
        // Sloped beveled pallet-entry nose ramp + small nylon entry roller under nose tip.
        addPart(new THREE.BoxGeometry(0.146, 0.032, 0.10), yellowMat, forks, fx, 0.046, -1.41, 0.24, 0, 0);
        addPart(new THREE.CylinderGeometry(0.018, 0.018, 0.068, 12), rubberMat, forks, fx, 0.024, -1.43, 0, 0, Math.PI / 2);
        // Dark steel tandem bogie wheel yoke frame + twin tandem polyurethane load rollers + chrome axle pins!
        addPart(new THREE.BoxGeometry(0.102, 0.030, 0.27), darkCastMat, forks, fx, 0.036, -1.24);
        [-1.32, -1.16].forEach(function (rz_r) {
          addPart(new THREE.CylinderGeometry(0.034, 0.034, 0.072, 16), polyMat, forks, fx, 0.034, rz_r, 0, 0, Math.PI / 2);
          addPart(new THREE.CylinderGeometry(0.013, 0.013, 0.092, 10), chromeMat, forks, fx, 0.034, rz_r, 0, 0, Math.PI / 2);
        });
        // Reinforced fork-heel triangular steel gusset ribs + lower push-rod clevis bracket.
        addPart(new THREE.BoxGeometry(0.020, 0.18, 0.16), yellowMat, forks, fx, 0.155, -0.24);
        addPart(new THREE.BoxGeometry(0.018, 0.020, 0.20), yellowMat, forks, fx, 0.165, -0.25, 0.65, 0, 0);
      });
      // Thin structural vertical safety-yellow headboard + dark steel top guard rail + weld gussets + front/rear 4500 LB plates.
      addPart(new THREE.BoxGeometry(0.56, 0.41, 0.044), yellowMat, forks, 0, 0.265, -0.17);
      addPart(new THREE.BoxGeometry(0.58, 0.046, 0.056), darkCastMat, forks, 0, 0.485, -0.17);
      // Horizontal lower structural torque tube & twin bellcrank linkage struts tying headboard cleanly to hydraulic pump.
      addPart(new THREE.CylinderGeometry(0.026, 0.026, 0.48, 14), darkCastMat, forks, 0, 0.115, -0.14, 0, 0, Math.PI / 2);
      [-0.145, 0.145].forEach(function (lx) {
        addPart(new THREE.BoxGeometry(0.034, 0.062, 0.16), darkCastMat, forks, lx, 0.128, -0.09);
        addPart(new THREE.CylinderGeometry(0.012, 0.012, 0.054, 10), chromeMat, forks, lx, 0.128, -0.14, 0, 0, Math.PI / 2);
      });
      if (capMat) {
        const plateF = addPart(new THREE.PlaneGeometry(0.32, 0.12), capMat, forks, 0, 0.34, -0.146);
        plateF.castShadow = false;
        const plateR = addPart(new THREE.PlaneGeometry(0.30, 0.11), capMat, forks, 0, 0.34, -0.194, 0, Math.PI, 0);
        plateR.castShadow = false;
      }

      // 2. Grounded cast-iron hydraulic pump unit, stepped crimson cylinder, chrome piston ram, thrust cap & dual steer wheels.
      // Stepped cast-iron hydraulic reservoir block + top machined manifold flange + valve hex plugs + foot lowering pedal!
      addPart(new THREE.BoxGeometry(0.185, 0.175, 0.165), darkCastMat, jack, 0, 0.195, 0.015);
      addPart(new THREE.BoxGeometry(0.215, 0.028, 0.185), darkCastMat, jack, 0, 0.292, 0.015);
      addPart(new THREE.CylinderGeometry(0.016, 0.016, 0.028, 6), chromeMat, jack, 0.088, 0.24, 0.04, 0, 0, Math.PI / 2);
      addPart(new THREE.CylinderGeometry(0.014, 0.014, 0.024, 6), chromeMat, jack, -0.088, 0.22, 0.03, 0, 0, Math.PI / 2);
      // Chrome foot-operated lowering release pedal sticking cleanly out the rear-right of the pump block.
      addPart(new THREE.BoxGeometry(0.056, 0.018, 0.115), chromeMat, jack, 0.072, 0.145, 0.115, 0.18, 0, 0);
      addPart(new THREE.BoxGeometry(0.064, 0.014, 0.042), rubberMat, jack, 0.072, 0.156, 0.162);
      // Prominent stepped red hydraulic cylinder barrel + chrome gland nut + gleaming chrome piston ram + top thrust yoke
      // tying cleanly into the headboard top rail (y = 0.485, zero floating gap above headboard!).
      addPart(new THREE.CylinderGeometry(0.054, 0.058, 0.030, 18), darkCastMat, jack, 0, 0.295, -0.015);
      addPart(new THREE.CylinderGeometry(0.046, 0.049, 0.155, 20), redCylMat, jack, 0, 0.375, -0.015);
      addPart(new THREE.CylinderGeometry(0.050, 0.050, 0.024, 8), chromeMat, jack, 0, 0.456, -0.015);
      addPart(new THREE.CylinderGeometry(0.024, 0.024, 0.072, 16), chromeMat, jack, 0, 0.488, -0.015);
      addPart(new THREE.CylinderGeometry(0.038, 0.034, 0.032, 16), darkCastMat, jack, 0, 0.520, -0.015);
      addPart(new THREE.BoxGeometry(0.086, 0.028, 0.145), darkCastMat, jack, 0, 0.502, -0.088);
      // Secondary smaller chrome pump plunger rod + coiled return spring between pump block and handle pivot!
      addPart(new THREE.CylinderGeometry(0.016, 0.016, 0.095, 12), chromeMat, jack, 0, 0.325, 0.058);
      for (let sk = 0; sk < 5; sk++) {
        addPart(new THREE.TorusGeometry(0.024, 0.0045, 8, 16), darkCastMat, jack, 0, 0.302 + sk * 0.014, 0.058, Math.PI / 2, 0, 0);
      }
      // Twin heavy steerable polyurethane/rubber rear wheels on chrome steel axle + cast steering fork + bearing dust caps!
      addPart(new THREE.BoxGeometry(0.145, 0.072, 0.082), darkCastMat, jack, 0, 0.115, 0.035);
      addPart(new THREE.CylinderGeometry(0.018, 0.018, 0.305, 14), chromeMat, jack, 0, 0.088, 0.035, 0, 0, Math.PI / 2);
      [-0.112, 0.112].forEach(function (wx) {
        addPart(new THREE.CylinderGeometry(0.088, 0.088, 0.052, 22), rubberMat, jack, wx, 0.088, 0.035, 0, 0, Math.PI / 2);
        addPart(new THREE.CylinderGeometry(0.054, 0.054, 0.056, 18), polyMat, jack, wx, 0.088, 0.035, 0, 0, Math.PI / 2);
        addPart(new THREE.CylinderGeometry(0.028, 0.028, 0.062, 14), chromeMat, jack, wx, 0.088, 0.035, 0, 0, Math.PI / 2);
      });

      // 3. Upgraded pivoting tiller handle (preserves handle pivot (0, 0.30, 0.08) & rotation.x animations!).
      // Horizontal pivot pin + clevis ears + twin sculpted dark-steel A-frame yoke arms + tapered yellow drawbar shaft.
      addPart(new THREE.CylinderGeometry(0.015, 0.015, 0.155, 12), chromeMat, handle, 0, 0.0, 0, 0, 0, Math.PI / 2);
      [-0.062, 0.062].forEach(function (hx) {
        addPart(new THREE.BoxGeometry(0.022, 0.048, 0.048), darkCastMat, handle, hx, 0.01, 0);
        addPart(new THREE.CylinderGeometry(0.014, 0.016, 0.24, 12), darkCastMat, handle, hx * 0.58, 0.11, 0, 0, 0, hx > 0 ? 0.26 : -0.26);
      });
      addPart(new THREE.CylinderGeometry(0.028, 0.032, 0.055, 14), darkCastMat, handle, 0, 0.22, 0);
      addPart(new THREE.CylinderGeometry(0.018, 0.022, 0.68, 16), yellowMat, handle, 0, 0.56, 0);
      // Parallel chrome hydraulic release control rod + upper/lower guide brackets running alongside the yellow shaft!
      addPart(new THREE.CylinderGeometry(0.0055, 0.0055, 0.68, 10), chromeMat, handle, 0, 0.56, -0.026);
      [0.34, 0.72].forEach(function (cy_b) {
        addPart(new THREE.BoxGeometry(0.024, 0.016, 0.036), darkCastMat, handle, 0, cy_b, -0.014);
      });
      // Contoured ergonomic rubberized D-loop tiller grip (smooth rounded corners + thick padded top bar + 3-position trigger!).
      addPart(new THREE.CylinderGeometry(0.020, 0.020, 0.25, 14), rubberMat, handle, 0, 1.035, 0, 0, 0, Math.PI / 2);
      [-0.125, 0.125].forEach(function (sx) {
        addPart(new THREE.SphereGeometry(0.020, 10, 8), rubberMat, handle, sx, 1.035, 0);
        addPart(new THREE.CylinderGeometry(0.0145, 0.0155, 0.175, 12), rubberMat, handle, sx * 0.66, 0.955, 0, 0, 0, sx > 0 ? -0.44 : 0.44);
      });
      addPart(new THREE.BoxGeometry(0.072, 0.042, 0.036), darkCastMat, handle, 0, 0.885, 0);
      // Prominent sculpted crimson-red 3-position finger-squeeze release trigger inside the D-loop.
      addPart(new THREE.CylinderGeometry(0.011, 0.011, 0.155, 12), redCylMat, handle, 0, 0.968, 0, 0, 0, Math.PI / 2);
      addPart(new THREE.BoxGeometry(0.026, 0.072, 0.022), redCylMat, handle, 0, 0.932, 0);

      jack.userData.upgradedHydraulicV2 = true;
    }

    // The rams stroke while the line runs (20 strokes a minute, each press a little behind the one before) and
    // settle at the top when it stops. Crane, forklift, belts, press strobes, and office clock all tick here.
    function updateFloor(dt) {
      upgradeHeroPalletJack();
      const hasFloorWork = floor.rams.length || floor.crane || floor.forklift || floor.belt || floor.clock || floor.airPuff || floor.exhaustFans.length;
      if (!hasFloorWork) return;
      const step = Math.min(Math.max(dt || 0, 0), 0.15);
      floor.t += step;
      const runTarget = floor.running ? 1 : 0;

      floor.rams.forEach(function (r) {
        const cyc = 0.5 - 0.5 * Math.cos(2 * Math.PI * (floor.t / floor.period - r.phase));
        r.cyc = cyc;
        const cur = r.y0 - r.obj.position.y;
        const target = floor.running ? floor.stroke * cyc : 0;
        r.obj.position.y = r.y0 - (floor.running ? target : Math.max(0, cur - step * 0.6));
      });

      if (floor.crane) {
        const C = floor.crane;
        const prevVel = C.velocity;
        const rampRate = floor.running ? 1.8 : 2.6;
        C.speedBlend += (runTarget - C.speedBlend) * Math.min(1, step * rampRate);
        if (!floor.running && C.speedBlend < 0.001) C.speedBlend = 0;

        if (C.speedBlend > 0) {
          C.stateT += step * C.speedBlend;
          if (C.state === "DWELL_PICK" && C.stateT >= CRANE_DWELL_PICK) {
            C.stateT -= CRANE_DWELL_PICK;
            C.state = "TRAVEL_OUT";
          } else if (C.state === "TRAVEL_OUT" && C.stateT >= CRANE_TRAVEL_DUR) {
            C.stateT -= CRANE_TRAVEL_DUR;
            C.state = "DWELL_SET";
          } else if (C.state === "DWELL_SET" && C.stateT >= CRANE_DWELL_SET) {
            C.stateT -= CRANE_DWELL_SET;
            C.state = "TRAVEL_RETURN";
          } else if (C.state === "TRAVEL_RETURN" && C.stateT >= CRANE_TRAVEL_DUR) {
            C.stateT -= CRANE_TRAVEL_DUR;
            C.state = "DWELL_PICK";
          }
        }

        let dz = C.bridge.position.z;
        let vel = 0;
        if (C.state === "DWELL_PICK") {
          dz = CRANE_MIN_DZ;
        } else if (C.state === "DWELL_SET") {
          dz = CRANE_MAX_DZ;
        } else if (C.state === "TRAVEL_OUT") {
          const prof = craneTravelProfile(C.stateT, CRANE_TRAVEL_DUR, CRANE_RAMP);
          dz = CRANE_MIN_DZ + CRANE_SPAN * prof.frac;
          vel = CRANE_VMAX * prof.vn * C.speedBlend;
        } else if (C.state === "TRAVEL_RETURN") {
          const prof = craneTravelProfile(C.stateT, CRANE_TRAVEL_DUR, CRANE_RAMP);
          dz = CRANE_MAX_DZ - CRANE_SPAN * prof.frac;
          vel = -CRANE_VMAX * prof.vn * C.speedBlend;
        }
        C.bridge.position.z = dz;
        C.velocity = vel;
        const moveFactor = Math.min(1, Math.abs(vel) / 0.14);
        C.isMoving = moveFactor > 0.05;

        // Damped inertia pendulum sway on the slung steel stamping die during crane accel/decel.
        if (C.load && C.load.name === "plant_floor_crane_load_pivot" && step > 0) {
          const accel = (vel - prevVel) / Math.max(step, 0.016);
          const springAcc = -4.2 * C.loadSway - 2.4 * C.loadSwayVel - accel * 0.09;
          C.loadSwayVel += springAcc * step;
          C.loadSway = Math.max(-0.06, Math.min(0.06, C.loadSway + C.loadSwayVel * step));
          C.load.rotation.x = C.loadSway;
        }

        // Amber warning beacon pulses ONLY while the bridge is actually traveling; solid dim during dwell; off when stopped.
        if (C.isMoving) {
          const pulse = 0.5 + 0.5 * Math.sin(floor.t * 6.5);
          const glow = moveFactor * (0.25 + 0.75 * pulse * pulse);
          C.beaconMat.emissiveIntensity = 0.12 + 5.5 * glow;
          C.beaconLight.intensity = 18 * glow;
        } else if (floor.running) {
          C.beaconMat.emissiveIntensity = 0.30;
          C.beaconLight.intensity = 0;
        } else {
          C.beaconMat.emissiveIntensity = 0.08;
          C.beaconLight.intensity = 0;
        }

        // Grounded floor crane rigger tracking the offset pendant (-4.50, 1.40, -50.62 + dz) safely clear of the slung die.
        if (floor.craneOperator) {
          const op = floor.craneOperator;
          const isDwelling = floor.running && !C.isMoving;
          let targetX = op.standbyX;
          let targetZOff = op.dwellZOff;
          let targetYaw = -Math.PI / 2;
          let holdSide = "r";
          if (C.isMoving) {
            // Walk safely beside the offset pendant box (-4.50, 1.40, -50.62 + dz) so active hand grips it cleanly.
            targetX = op.activeX;
            targetZOff = vel >= 0 ? -op.walkZOff : op.walkZOff;
            targetYaw = vel >= 0 ? -0.10 : -(Math.PI - 0.10);
            holdSide = vel >= 0 ? "r" : "l";
          } else if (isDwelling) {
            // Planted safely clear of the load facing -X with right hand gripping the yellow pendant box.
            targetX = op.dwellX;
            targetZOff = op.dwellZOff;
            targetYaw = -Math.PI / 2;
            holdSide = "r";
          }
          op.curX += (targetX - op.curX) * Math.min(1, step * 3.5);
          op.curZOff += (targetZOff - op.curZOff) * Math.min(1, step * 3.5);
          op.root.position.set(op.curX, 0, op.pendantZ + dz + op.curZOff);

          const yawDiff = wrapAngle(targetYaw - op.curYaw);
          op.curYaw = wrapAngle(op.curYaw + yawDiff * Math.min(1, step * 5.0));
          op.root.rotation.y = op.curYaw;

          const walkTarget = C.isMoving ? moveFactor : 0;
          op.walkAmt += (walkTarget - op.walkAmt) * Math.min(1, step * 6.0);
          if (op.walkAmt < 0.01) op.walkAmt = 0;
          op.walking = op.walkAmt > 0.08;
          if (op.walking) op.walkPhase += (Math.abs(vel) * step / 1.22) * Math.PI * 2;

          const lookTarget = isDwelling ? 1 : (C.isMoving ? 0.25 : 0);
          op.lookUpAmt += (lookTarget - op.lookUpAmt) * Math.min(1, step * 3.5);
          op.lookingUp = op.lookUpAmt > 0.5;
          const breath = Math.sin(floor.t * 1.45 + 0.8);
          poseCraneOperator(op, op.walkAmt, op.walkPhase, holdSide, op.lookUpAmt, breath);
        }
      }

      if (floor.forklift) {
        const F = floor.forklift;
        const fkRamp = floor.running ? 1.8 : 2.6;
        F.speedBlend += (runTarget - F.speedBlend) * Math.min(1, step * fkRamp);
        if (!floor.running && F.speedBlend < 0.001) F.speedBlend = 0;

        const pCur = sampleForkliftPath(F.s);
        let desiredSpeed = 0;
        if (F.pauseLeft > 0) {
          if (floor.running) F.pauseLeft = Math.max(0, F.pauseLeft - step);
          desiredSpeed = 0;
        } else if (F.speedBlend > 0) {
          const stop = F.stops[F.nextStopIdx];
          const distToStop = ((stop.s - F.s) % FORKLIFT_TOTAL + FORKLIFT_TOTAL) % FORKLIFT_TOTAL;
          const cruise = pCur.onCurve ? F.curveSpeed : F.speed;
          const brakeV = Math.sqrt(2 * 0.55 * distToStop);
          desiredSpeed = Math.min(cruise, brakeV) * F.speedBlend;
          if (floor.running && distToStop <= Math.max(0.06, F.currentSpeed * step * 1.15)) {
            F.s = stop.s;
            F.currentSpeed = 0;
            desiredSpeed = 0;
            F.pauseLeft = stop.pause;
            F.nextStopIdx = (F.nextStopIdx + 1) % F.stops.length;
          }
        }
        const accelLim = desiredSpeed > F.currentSpeed ? 1.1 : 2.2;
        const dv = desiredSpeed - F.currentSpeed;
        F.currentSpeed += Math.sign(dv) * Math.min(Math.abs(dv), accelLim * step);
        if (F.currentSpeed < 0.002 && desiredSpeed === 0) F.currentSpeed = 0;

        if (F.currentSpeed > 0) {
          F.s = (F.s + F.currentSpeed * step) % FORKLIFT_TOTAL;
        }
        const p = sampleForkliftPath(F.s);
        F.pivot.position.set(p.x, 0, p.z);
        F.pivot.rotation.y = p.yaw;

        // Rotating-beacon double-flash waveform while driving; low idle during loading pauses; off during all-hands halt.
        const moveFactor = Math.min(1, F.currentSpeed / 0.25);
        const spinRate = F.speedBlend * (moveFactor > 0.05 ? 11.5 * moveFactor : 0);
        if (spinRate > 0) {
          F.beaconAngle = (F.beaconAngle + step * spinRate) % (Math.PI * 2);
          if (F.beaconRotor) F.beaconRotor.rotation.y = F.beaconAngle;
        }
        const rot = (floor.t * 2.2) % 1;
        const flash = Math.pow(Math.max(0, Math.sin(rot * Math.PI * 2)), 4) + 0.55 * Math.pow(Math.max(0, Math.sin((rot + 0.35) * Math.PI * 2)), 6);
        const strobePower = F.speedBlend * (moveFactor > 0.05 ? moveFactor * Math.min(1, flash) : 0.14);
        F.beaconGlow = strobePower;
        if (F.strobeMat) F.strobeMat.emissiveIntensity = 0.12 + 8.5 * strobePower;
        if (F.beaconReflectorMat) F.beaconReflectorMat.emissiveIntensity = 0.12 + 6.5 * strobePower;
        if (F.beaconSweepMat) F.beaconSweepMat.opacity = moveFactor > 0.05 ? Math.min(0.62, 0.24 + 0.42 * strobePower) * F.speedBlend : 0;
        if (F.beaconHaloMat) F.beaconHaloMat.opacity = Math.min(0.75, 0.68 * strobePower);
        if (F.beaconHalo && camera) F.beaconHalo.quaternion.copy(camera.quaternion);
        F.strobeLight.intensity = 28 * strobePower;
        const headPower = F.speedBlend * (moveFactor > 0.05 ? 1.0 : 0.38);
        F.headLight.intensity = 32 * headPower;
        if (F.headMat) F.headMat.emissiveIntensity = 1.35 * headPower;

        if (F.driver) {
          const isPaused = floor.running && F.pauseLeft > 0;
          const targetLook = isPaused ? Math.sin(floor.t * 1.1) * 0.48 : (p.onCurve ? -0.28 : Math.sin(floor.t * 0.55) * 0.08);
          const targetLever = isPaused ? 0.85 : 0;
          F.driver.lookYaw += (targetLook - F.driver.lookYaw) * Math.min(1, step * 3.2);
          F.driver.leverReach += (targetLever - F.driver.leverReach) * Math.min(1, step * 3.0);
          const steerBias = p.onCurve ? p.turnSign * moveFactor : 0;
          const breath = Math.sin(floor.t * 1.35 + 2.1);
          poseForkliftDriver(F.driver, steerBias, F.driver.lookYaw, F.driver.leverReach, breath);
        }
      }

      if (floor.belt) {
        const B = floor.belt;
        B.speedBlend += (runTarget - B.speedBlend) * Math.min(1, step * 3.0);
        if (B.speedBlend > 0.001) {
          // 0.18 m/s bracket speed * 4 repeats/m = 0.72 UV units/sec toward +X.
          B.tex.offset.x = (B.tex.offset.x - step * 0.72 * B.speedBlend) % 1;
        }
      }

      if (floor.strobes.length) {
        floor.strobes.forEach(function (st) {
          const cyc = st.ram.cyc || 0;
          const pulse = floor.running ? Math.pow(cyc, 6) : 0;
          st.mat.emissiveIntensity = 0.12 + 6.5 * pulse;
          st.light.intensity = 14 * pulse;
        });
      }

      // Top red/amber/green stack-light towers on Presses 2, 3, and 4: green steady + amber cycling on stroke when active; red when stopped.
      if (floor.pressStacks.length) {
        floor.pressStacks.forEach(function (ps) {
          const cyc = ps.ram.cyc || 0;
          const beat = floor.running ? Math.pow(cyc, 5) : 0;
          if (ps.tiers.green) ps.tiers.green.emissiveIntensity = floor.running ? 3.2 : 0.06;
          if (ps.tiers.amber) ps.tiers.amber.emissiveIntensity = floor.running ? (0.22 + 3.8 * beat) : 0.08;
          if (ps.tiers.red) ps.tiers.red.emissiveIntensity = floor.running ? 0.06 : 2.6;
        });
      }

      // Cycling metallic spark/sheen glint beats at Presses 2, 3, and 4 die mouths on bottom-dead-center hits.
      if (floor.pressSparks) {
        let activeSparks = 0;
        floor.pressSparks.items.forEach(function (sp) {
          const cyc = sp.ram.cyc || 0;
          if (floor.running && sp.prevCyc < 0.90 && cyc >= 0.90) {
            sp.burstCount += 1;
            sp.glints.forEach(function (g, gi) {
              g.age = 0;
              g.life = 0.24 + (gi % 2) * 0.10;
              const side = (gi % 2 === 0 ? 1 : -1);
              g.vx = (0.65 + gi * 0.22) * (gi < 2 ? 1 : -0.7);
              g.vy = 0.45 + (gi % 3) * 0.24;
              g.vz = side * (0.55 + gi * 0.15);
              g.mesh.position.set(sp.x + (gi - 1.5) * 0.22, 1.38, sp.z + 0.62);
              g.mesh.scale.setScalar(0.75 + (gi % 2) * 0.35);
              g.mesh.visible = true;
              g.mat.opacity = 0.85;
            });
          }
          sp.prevCyc = cyc;
          sp.glints.forEach(function (g) {
            if (g.life <= 0) return;
            g.age += step;
            if (g.age >= g.life) {
              g.life = 0;
              g.mesh.visible = false;
              g.mat.opacity = 0;
              return;
            }
            const u = g.age / g.life;
            g.mesh.position.x += g.vx * step;
            g.mesh.position.y += (g.vy - 2.4 * u) * step;
            g.mesh.position.z += g.vz * step;
            g.mat.opacity = Math.max(0, (1.0 - u) * (1.0 - u) * 0.88);
            if (camera) g.mesh.quaternion.copy(camera.quaternion);
            activeSparks += 1;
          });
        });
        floor.pressSparks.activeCount = activeSparks;
      }

      if (floor.clock) {
        floor.clock.t += step;
        const sec = Math.floor(floor.clock.t);
        const frac = floor.clock.t - sec;
        const tick = sec + Math.min(1, frac / 0.12);
        floor.clock.secondHand.rotation.z = -(tick % 60) * (Math.PI * 2 / 60);
        floor.clock.pivot.rotation.z = -(floor.clock.t / 3600) * Math.PI * 2;
      }

      // Compressed-air blow-off dust/mist puffs synced to Press 4's stamping stroke.
      if (floor.airPuff) {
        const AP = floor.airPuff;
        const cyc = AP.ram.cyc || 0;
        if (floor.running && AP.prevCyc < 0.88 && cyc >= 0.88) {
          AP.burstCount += 1;
          for (let k = 0; k < 5; k++) {
            const p = AP.pool[AP.nextIdx % AP.pool.length];
            AP.nextIdx += 1;
            const spread = (k - 2) * 0.085;
            p.age = 0;
            p.life = 0.72 + (k % 3) * 0.14;
            p.vx = 1.15 + (k % 3) * 0.28;
            p.vy = 0.24 + (k % 2) * 0.16;
            p.vz = spread * 1.45;
            p.baseScale = 0.26 + (k % 3) * 0.06;
            p.peakOpacity = 0.22 + (k === 2 ? 0.05 : 0);
            p.mesh.position.set(12.26 + k * 0.05, 1.31 + (k % 2) * 0.03, -36.0 + spread);
            p.mesh.scale.setScalar(p.baseScale);
            p.mesh.visible = true;
            p.mat.opacity = p.peakOpacity * 0.6;
          }
        }
        AP.prevCyc = cyc;
        let activeCount = 0;
        let maxOpacity = 0;
        AP.pool.forEach(function (p) {
          if (p.life <= 0) return;
          p.age += step;
          if (p.age >= p.life) {
            p.life = 0;
            p.mesh.visible = false;
            p.mat.opacity = 0;
            return;
          }
          const u = p.age / p.life;
          const damp = Math.exp(-u * 1.7);
          p.mesh.position.x += p.vx * damp * step;
          p.mesh.position.y += (p.vy * damp + 0.08) * step;
          p.mesh.position.z += p.vz * damp * step;
          const sc = p.baseScale * (1.0 + u * 2.15);
          p.mesh.scale.setScalar(sc);
          const env = u < 0.18 ? (u / 0.18) : Math.pow(1.0 - (u - 0.18) / 0.82, 1.6);
          const op = p.peakOpacity * env;
          p.mat.opacity = op;
          if (camera) p.mesh.quaternion.copy(camera.quaternion);
          activeCount += 1;
          if (op > maxOpacity) maxOpacity = op;
        });
        AP.activeCount = activeCount;
        AP.maxOpacity = maxOpacity;
      }

      // Slowly spinning high-bay exhaust fans near north/south clerestories.
      if (floor.exhaustFans.length) {
        floor.exhaustBlend += (runTarget - floor.exhaustBlend) * Math.min(1, step * 1.4);
        if (!floor.running && floor.exhaustBlend < 0.001) floor.exhaustBlend = 0;
        if (floor.exhaustBlend > 0) {
          floor.exhaustFans.forEach(function (ef) {
            ef.angle = (ef.angle + step * ef.speed * floor.exhaustBlend) % (Math.PI * 2);
            ef.obj.rotation.z = ef.angle;
          });
        }
      }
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
          // Tune Press 4 / conveyor overhead fixture (light_7 at x=18, z=-36) angle & intensity so the chute never blows out to #FFFFFF.
          const isPress4Bay = n === "plant_floor_light_7";
          const hbIntensity = isPress4Bay ? 205 : L.highbay.intensity;
          const hbPenumbra = isPress4Bay ? 0.86 : L.highbay.penumbra;
          const hb = addLight(new THREE.SpotLight(L.highbay.color, hbIntensity, L.highbay.distance, L.highbay.angle, hbPenumbra, L.highbay.decay), v.x, v.y, v.z);
          hb.target.position.set(isPress4Bay ? v.x + 1.35 : v.x, 0, v.z);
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
      if (spaceId === "plant_floor") {
        // Subtle grazed press-aisle fill lifting Kramer-Voss press columns & nameplates out of near-black shadow.
        [-7.2, 0.5, 8.0].forEach(function (px) {
          const fill = addLight(new THREE.SpotLight(0xe4edf7, 52, 20, 1.18, 0.96, 2), px, 4.9, -29.8);
          fill.target.position.set(px, 3.1, -35.2);
        });
        // Subtle warm task-light falloff across the QC bench granite surface plate beneath the overhead T12 hood.
        const qcTask = addLight(new THREE.SpotLight(0xfff0d2, 16, 4.8, 0.98, 0.88, 2), 15.35, 2.12, -45.98);
        qcTask.target.position.set(15.10, 0.96, -46.0);
      }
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
    // Mirror glass stays opaque with crisp metallic reflection instead of turning see-through.
    function prepareCar(obj) {
      obj.traverse(function (o) {
        if (!o.isMesh) return;
        o.castShadow = true;
        o.receiveShadow = true;
        const on = (o.name || "").toLowerCase();
        (Array.isArray(o.material) ? o.material : [o.material]).forEach(function (m) {
          if (!m) return;
          const mn = (m.name || "").toLowerCase();
          if (/lamp|bulb|lens/.test(m.name || "") && m.emissive) m.emissiveIntensity = 0;
          const isMirror = mn.indexOf("mirror") !== -1 || (on.indexOf("mirror") !== -1 && mn.indexOf("glass") !== -1);
          if (isMirror) {
            m.transmission = 0;
            m.transparent = false;
            m.opacity = 1;
            m.depthWrite = true;
            m.metalness = 0.96;
            m.roughness = 0.04;
            m.envMapIntensity = 1.3;
            m.needsUpdate = true;
            return;
          }
          // Commuter fleet window glass: deep dark-tinted automotive glass (dark enough that parked SUV rear windows
          // never let bright garage doors shine straight through, while keeping crisp overcast sky reflection).
          if (m.name === "pc_window_glass") {
            m.color = new THREE.Color(0x05090e);
            m.transparent = true;
            m.opacity = lightKey === "night" ? 0.84 : 0.82;
            m.depthWrite = false;
            m.roughness = 0.075;
            m.metalness = 0.06;
            m.envMapIntensity = lightKey === "night" ? 0.45 : 0.34;
            if ("clearcoat" in m) {
              m.clearcoat = 0.36;
              m.clearcoatRoughness = 0.10;
            }
            m.needsUpdate = true;
            return;
          }
          // Commuter fleet lamp optics (headlamps, tail lamps, amber corners): genuinely unlit dark smoked lenses
          // on parked driveway SUVs and east-lot pickups so amber corner markers never appear illuminated!
          if (m.name === "pc_glass") {
            m.color = new THREE.Color(0x888c92);
            m.roughness = 0.22;
            m.metalness = 0.06;
            m.envMapIntensity = 0.28;
            if ("clearcoat" in m) {
              m.clearcoat = 0.24;
              m.clearcoatRoughness = 0.16;
            }
            if (m.emissive) m.emissiveIntensity = 0;
            m.needsUpdate = true;
            return;
          }
          // The player's car and its repainted copies have cabins to see into.
          if (mn.indexOf("glass") !== -1 && m.name !== "pc_glass" && m.name !== "pc_window_glass") {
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
      const GL = typeof window !== "undefined" ? window.EPIPHANY_GARAGE_LIGHTING : null;
      root.traverse(function (o) {
        const m = o.isMesh && o.material;
        if (!m || m.name !== "gw_car_paint" || m.userData.weathered) return;
        m.clearcoatNormalMap = null;
        if (GL && GL.weatherCarPaint) GL.weatherCarPaint(THREE, m);
      });
    }

    function placePlayerCar(carScene, contract) {
      playerCarObj = carScene;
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
        m.color = new THREE.Color(0xffffff);
        m.emissive = new THREE.Color(1.0, 0.90, 0.72);
        m.emissiveIntensity = 4.2;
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
        car.position.set(c.pos[0], c.pos[1] || 0, c.pos[2]);
        car.rotation.y = THREE.MathUtils.degToRad(c.yawDeg);
        parked.add(car);
      });
      prepareCar(parked);
      // Guarantee ALL unattended parked lot vehicles stay 100% unlit with zero emissive glow and zero
      // clearcoat/lamp specular hotspots under pre-dawn sodium poles (cloned so arriving/moving cars keep lit optics).
      const parkedMatCache = new Map();
      parked.traverse(function (o) {
        if (!o.isMesh || !o.material) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        const next = mats.map(function (m) {
          if (!m) return m;
          const mn = m.name || "";
          if (mn !== "pc_glass" && mn !== "pc_paint" && mn !== "pc_window_glass" && !/lamp|bulb|lens/i.test(mn)) return m;
          if (parkedMatCache.has(m)) return parkedMatCache.get(m);
          const cl = m.clone();
          if (cl.emissive) {
            cl.emissive.setHex(0x000000);
            cl.emissiveIntensity = 0;
          }
          if (mn === "pc_glass") {
            cl.name = "pc_glass_parked_unlit";
            cl.color = new THREE.Color(lightKey === "night" ? 0x24282e : 0x686c72);
            cl.roughness = lightKey === "night" ? 0.68 : 0.36;
            cl.metalness = 0.0;
            cl.envMapIntensity = lightKey === "night" ? 0.06 : 0.20;
            if ("clearcoat" in cl) {
              cl.clearcoat = 0.0;
              cl.clearcoatRoughness = 0.80;
            }
          } else if (mn === "pc_paint" && lightKey === "night") {
            cl.name = "pc_paint_parked_night";
            cl.roughness = Math.max(cl.roughness || 0.5, 0.58);
            if ("clearcoat" in cl) {
              cl.clearcoat = 0.06;
              cl.clearcoatRoughness = 0.48;
            }
          } else if (mn === "pc_window_glass" && lightKey === "night") {
            cl.name = "pc_window_glass_parked_night";
            cl.roughness = 0.24;
            cl.envMapIntensity = 0.18;
            if ("clearcoat" in cl) {
              cl.clearcoat = 0.06;
              cl.clearcoatRoughness = 0.40;
            }
          }
          cl.needsUpdate = true;
          owned.mats.add(cl);
          parkedMatCache.set(m, cl);
          return cl;
        });
        o.material = next.length === 1 ? next[0] : next;
      });
      if (PERF && PERF.mergeStaticSceneGroups) PERF.mergeStaticSceneGroups(parked, { THREE: THREE, trackGeo: function (g) { owned.geos.add(g); } });
      group.add(parked);
    }

    // Cold-morning idling car exhaust condensation wisps (5:41 AM October lot only): soft curling plumes
    // rising from Roger's freshly parked sedan, 2 nearby idling commuter cars, and the arriving car while running.
    function buildExhaustPuffTexture() {
      const S = 64;
      const data = new Uint8Array(S * S * 4);
      for (let y = 0; y < S; y++) {
        for (let x = 0; x < S; x++) {
          const u = ((x + 0.5) / S) * 2.0 - 1.0;
          const v = ((y + 0.5) / S) * 2.0 - 1.0;
          const r2 = u * u + v * v;
          const lobe = 0.84 + 0.16 * Math.sin(u * 3.8 + 0.6) * Math.cos(v * 3.4 - 0.5);
          const core = Math.exp(-r2 * 3.4) * Math.max(0, 1.0 - r2) * lobe;
          const idx = (y * S + x) * 4;
          data[idx] = 242;
          data[idx + 1] = 228;
          data[idx + 2] = 206;
          data[idx + 3] = Math.min(255, Math.max(0, Math.round(core * 255)));
        }
      }
      const tex = new THREE.DataTexture(data, S, S, THREE.RGBAFormat);
      if (THREE.SRGBColorSpace) tex.colorSpace = THREE.SRGBColorSpace;
      tex.magFilter = THREE.LinearFilter;
      tex.minFilter = THREE.LinearFilter;
      tex.needsUpdate = true;
      owned.texs.add(tex);
      return tex;
    }

    function placeLotExhaust(contract) {
      if (spaceId !== "plant_lot" || lightKey !== "night") return;
      const puffTex = buildExhaustPuffTexture();
      const exhaustGroup = new THREE.Group();
      exhaustGroup.name = "plant_lot_exhaust_wisps";
      const emitters = [];

      function addEmitter(name, posVec, dirVec, optsEx) {
        const count = (optsEx && optsEx.count) || 7;
        const puffs = [];
        for (let i = 0; i < count; i++) {
          const mat = new THREE.SpriteMaterial({
            map: puffTex,
            color: (optsEx && optsEx.color) || 0xe6d4b8,
            transparent: true,
            opacity: 0.0,
            depthWrite: false,
            fog: true
          });
          owned.mats.add(mat);
          const sp = new THREE.Sprite(mat);
          sp.name = name + "_puff_" + i;
          sp.renderOrder = 6;
          exhaustGroup.add(sp);
          puffs.push({
            sprite: sp,
            mat: mat,
            phase: i / count,
            seed: (i * 1.73 + emitters.length * 2.41) % 6.283
          });
        }
        emitters.push({
          name: name,
          origin: posVec.clone(),
          dir: dirVec.clone().normalize(),
          speed: (optsEx && optsEx.speed) || 0.42,
          peakOpacity: (optsEx && optsEx.opacity) || 0.24,
          followArrival: !!(optsEx && optsEx.followArrival),
          isRoofSteam: !!(optsEx && optsEx.isRoofSteam),
          scaleMult: (optsEx && optsEx.scaleMult) || 1.0,
          puffs: puffs
        });
      }

      // 1. Roger's freshly parked idling sedan tailpipe ONLY (passenger-rear corner in car local space:
      // x=+0.52, y=0.28, z=+2.38). Keep exhaust strictly attached to Roger's idling car so no pale wisps float
      // behind adjacent parked commuter vehicles like the white sedan!
      if (contract && contract.playerCar && contract.playerCar.pos) {
        const pc = contract.playerCar;
        const yaw = -THREE.MathUtils.degToRad(pc.yawDeg || 0);
        const tailLocal = new THREE.Vector3(0.52, 0.27, 2.38).applyAxisAngle(new THREE.Vector3(0, 1, 0), yaw);
        const dirLocal = new THREE.Vector3(0.06, 0.18, 1.0).applyAxisAngle(new THREE.Vector3(0, 1, 0), yaw);
        addEmitter("player_sedan_exhaust", new THREE.Vector3(pc.pos[0], 0, pc.pos[2]).add(tailLocal), dirLocal,
          { opacity: 0.22, speed: 0.44, scaleMult: 0.72 });
      }

      // 2. The arriving car while driving in and idling until its engine shuts off (parkedFor > 2.5).
      if (arrival && arrival.car) {
        addEmitter("arrival_car_exhaust", arrival.car.position.clone(), new THREE.Vector3(0, 0.22, 1),
          { opacity: 0.24, speed: 0.52, scaleMult: 0.75, followArrival: true });
      }

      // 4. Cold-morning rising roof-vent steam wisps curling up above the Halvorsen Stamping facade into the pre-dawn sky,
      // plus subtle distant industrial smokestack exhaust drifting across the eastern Detroit dawn horizon.
      [
        { name: "roof_vent_steam_w", pos: [-14.0, 13.55, -3.5], speed: 0.16, opacity: 0.30, scale: 3.4 },
        { name: "roof_vent_steam_c", pos: [3.0, 13.85, -3.2], speed: 0.15, opacity: 0.34, scale: 3.8 },
        { name: "roof_vent_steam_e", pos: [18.0, 13.50, -4.0], speed: 0.17, opacity: 0.28, scale: 3.2 },
        { name: "horizon_stack_steam_n", pos: [146.0, 24.9, -24.0], speed: 0.11, opacity: 0.22, scale: 5.4, color: 0xcabca6 },
        { name: "horizon_stack_steam_s", pos: [150.0, 21.3, -8.0], speed: 0.12, opacity: 0.19, scale: 4.8, color: 0xc4b59e }
      ].forEach(function (rv) {
        addEmitter(rv.name, new THREE.Vector3(rv.pos[0], rv.pos[1], rv.pos[2]), new THREE.Vector3(0.28, 1.0, 0.05),
          { opacity: rv.opacity, speed: rv.speed, isRoofSteam: true, scaleMult: rv.scale, count: 11, color: rv.color });
      });

      group.add(exhaustGroup);
      lotExhaust = { group: exhaustGroup, emitters: emitters, t: 0, activePuffs: 0, roofSteamCount: 3, horizonStackCount: 2 };
      updateLotExhaust(0.016);
    }

    // Subtle distant pre-dawn highway and county-road commuters gliding beyond the lot perimeter (5:41 AM night lot).
    // Pairs faint dark low-poly commuter car silhouettes with warm halogen headlamps, elongated asphalt headlight
    // spill pools, and trailing ruby-red taillights, with zero extra dynamic PointLights for flat FPS cost.
    function createBeamPoolTexture(w, h) {
      const W = w || 128;
      const H = h || 64;
      const data = new Uint8Array(W * H * 4);
      for (let y = 0; y < H; y++) {
        const v = (y + 0.5) / H;
        const dy = Math.abs(v - 0.5) * 2.0; // 0 at beam centerline, 1 at lateral edge
        for (let x = 0; x < W; x++) {
          const u = (x + 0.5) / W; // 0 at bumper, 1 at far forward tip
          // Expanding beam half-width: tight dual headlamps at u=0, broadening across the lane by u=1.
          const halfSpan = 0.24 + 0.72 * u;
          const lateral = Math.max(0, 1.0 - dy / halfSpan);
          const latFall = lateral * lateral * (3.0 - 2.0 * lateral);
          // Smooth longitudinal falloff from intense headlamp pool near the bumper to soft horizon fade.
          const longFall = Math.pow(Math.max(0, 1.0 - u), 1.65) * Math.min(1.0, u * 10.0 + 0.35);
          const a = Math.max(0, Math.min(1, latFall * longFall));
          const i = (y * W + x) * 4;
          data[i] = 255;
          data[i + 1] = Math.round(244 - 46 * u);
          data[i + 2] = Math.round(212 - 96 * u);
          data[i + 3] = Math.round(a * 235);
        }
      }
      const tex = new THREE.DataTexture(data, W, H, THREE.RGBAFormat);
      tex.magFilter = THREE.LinearFilter;
      tex.minFilter = THREE.LinearFilter;
      tex.needsUpdate = true;
      owned.texs.add(tex);
      return tex;
    }

    function placeHorizonTraffic() {
      if (spaceId !== "plant_lot" || lightKey !== "night") return;
      const hGroup = new THREE.Group();
      hGroup.name = "plant_lot_horizon_traffic";
      const coreTex = createSoftRadialTexture(64, 1.0, 2.4);
      const haloTex = createSoftRadialTexture(64, 0.85, 1.6);
      const beamTex = createBeamPoolTexture(128, 64);
      const vehicles = [];

      // Shared low-poly commuter silhouette geometries & dark pre-dawn materials (disposed cleanly via owned sets).
      const bodyGeo = new THREE.BoxGeometry(4.36, 0.66, 1.72);
      const cabGeo = new THREE.BoxGeometry(2.12, 0.48, 1.44);
      const wheelGeo = new THREE.BoxGeometry(0.64, 0.40, 1.80);
      const poolGeo = new THREE.PlaneGeometry(13.5, 4.2);
      poolGeo.rotateX(-Math.PI / 2);
      const tailPoolGeo = new THREE.PlaneGeometry(3.8, 2.4);
      tailPoolGeo.rotateX(-Math.PI / 2);
      [bodyGeo, cabGeo, wheelGeo, poolGeo, tailPoolGeo].forEach(function (g) { owned.geos.add(g); });

      const bodyPalette = [0x12161e, 0x1b1a1c, 0x182026, 0x201818, 0x161c18].map(function (hex) {
        const m = new THREE.MeshStandardMaterial({ color: hex, roughness: 0.56, metalness: 0.25 });
        owned.mats.add(m);
        return m;
      });
      const cabMat = new THREE.MeshStandardMaterial({ color: 0x0b0e14, roughness: 0.34, metalness: 0.30 });
      const wheelMat = new THREE.MeshStandardMaterial({ color: 0x08090b, roughness: 0.92, metalness: 0.0 });
      const headPoolMat = new THREE.MeshBasicMaterial({
        map: beamTex, color: 0xffd690, transparent: true, opacity: 0.56,
        depthWrite: false, blending: THREE.AdditiveBlending, polygonOffset: true, polygonOffsetFactor: -1
      });
      const exprPoolMat = new THREE.MeshBasicMaterial({
        map: beamTex, color: 0xffca7a, transparent: true, opacity: 0.36,
        depthWrite: false, blending: THREE.AdditiveBlending, polygonOffset: true, polygonOffsetFactor: -1
      });
      const tailPoolMat = new THREE.MeshBasicMaterial({
        map: haloTex, color: 0xe6281a, transparent: true, opacity: 0.32,
        depthWrite: false, blending: THREE.AdditiveBlending, polygonOffset: true, polygonOffsetFactor: -1
      });
      [cabMat, wheelMat, headPoolMat, exprPoolMat, tailPoolMat].forEach(function (m) { owned.mats.add(m); });

      function addSprite(parent, tex, color, opacity, sx, sy, px, py, pz) {
        const mat = new THREE.SpriteMaterial({
          map: tex, color: color, transparent: true, opacity: opacity,
          depthWrite: false, blending: THREE.AdditiveBlending, fog: false
        });
        owned.mats.add(mat);
        const sp = new THREE.Sprite(mat);
        sp.position.set(px, py, pz);
        sp.scale.set(sx, sy, 1);
        parent.add(sp);
        return { sprite: sp, mat: mat };
      }

      // 1. Elevated east industrial expressway (x = 125.4 southbound +z, x = 130.4 northbound -z) riding on viaduct
      // deck (y = 7.71 m) with dark commuter silhouettes, warm forward headlight spill, and trailing ruby taillights.
      // 2. South county road outside the perimeter fence (z = 51.8 westbound -x, z = 55.6 eastbound +x, y = 0.0 m).
      const expressSpecs = [
        { name: "horizon_hw_sb_0", axis: "z", laneX: 125.4, y: 7.71, pos: -22.0, min: -108.0, max: 35.0, dir: 1, speed: 18.5, kind: "head", far: true },
        { name: "horizon_hw_sb_1", axis: "z", laneX: 125.4, y: 7.71, pos: 4.0, min: -108.0, max: 35.0, dir: 1, speed: 21.0, kind: "head", far: true },
        { name: "horizon_hw_sb_2", axis: "z", laneX: 125.4, y: 7.71, pos: -48.0, min: -108.0, max: 35.0, dir: 1, speed: 17.0, kind: "head", far: true },
        { name: "horizon_hw_sb_3", axis: "z", laneX: 125.4, y: 7.71, pos: -76.0, min: -108.0, max: 35.0, dir: 1, speed: 20.0, kind: "head", far: true },
        { name: "horizon_hw_sb_4", axis: "z", laneX: 125.4, y: 7.71, pos: -98.0, min: -108.0, max: 35.0, dir: 1, speed: 19.0, kind: "head", far: true },
        { name: "horizon_hw_nb_0", axis: "z", laneX: 130.4, y: 7.71, pos: -9.0, min: -108.0, max: 35.0, dir: -1, speed: 18.0, kind: "tail", far: true },
        { name: "horizon_hw_nb_1", axis: "z", laneX: 130.4, y: 7.71, pos: 15.0, min: -108.0, max: 35.0, dir: -1, speed: 20.5, kind: "tail", far: true },
        { name: "horizon_hw_nb_2", axis: "z", laneX: 130.4, y: 7.71, pos: -35.0, min: -108.0, max: 35.0, dir: -1, speed: 16.5, kind: "tail", far: true },
        { name: "horizon_hw_nb_3", axis: "z", laneX: 130.4, y: 7.71, pos: -64.0, min: -108.0, max: 35.0, dir: -1, speed: 19.5, kind: "tail", far: true },
        { name: "horizon_hw_nb_4", axis: "z", laneX: 130.4, y: 7.71, pos: -90.0, min: -108.0, max: 35.0, dir: -1, speed: 17.5, kind: "tail", far: true },
        // Distant passing commuters on the south county road outside the perimeter fence (z = 51.8 & 55.6).
        { name: "horizon_rd_wb_0", axis: "x", laneZ: 51.8, y: 0.0, pos: 68.0, min: -145.0, max: 145.0, dir: -1, speed: 15.0, kind: "head", far: false },
        { name: "horizon_rd_wb_1", axis: "x", laneZ: 51.8, y: 0.0, pos: -42.0, min: -145.0, max: 145.0, dir: -1, speed: 17.0, kind: "head", far: false },
        { name: "horizon_rd_eb_0", axis: "x", laneZ: 55.6, y: 0.0, pos: -18.0, min: -145.0, max: 145.0, dir: 1, speed: 16.0, kind: "tail", far: false },
        { name: "horizon_rd_eb_1", axis: "x", laneZ: 55.6, y: 0.0, pos: -112.0, min: -145.0, max: 145.0, dir: 1, speed: 18.0, kind: "tail", far: false }
      ];

      expressSpecs.forEach(function (sp, idx) {
        const node = new THREE.Group();
        node.name = sp.name;
        const carRig = new THREE.Group();
        carRig.name = sp.name + "_body";
        // Local rig frame: +X is forward along travel direction, +Y is up, +/-Z is left/right track.
        const body = new THREE.Mesh(bodyGeo, bodyPalette[idx % bodyPalette.length]);
        body.position.set(0, 0.62, 0);
        carRig.add(body);
        const cab = new THREE.Mesh(cabGeo, cabMat);
        cab.position.set(-0.22, 1.16, 0);
        carRig.add(cab);
        [-1.32, 1.32].forEach(function (ax) {
          const wh = new THREE.Mesh(wheelGeo, wheelMat);
          wh.position.set(ax, 0.24, 0);
          carRig.add(wh);
        });

        // Elongated warm halogen headlight spill pool on the roadway ahead of the car + faint red taillight glow behind.
        const hPool = new THREE.Mesh(poolGeo, sp.far ? exprPoolMat : headPoolMat);
        hPool.position.set(2.18 + 6.75, 0.055, 0);
        carRig.add(hPool);
        const tPool = new THREE.Mesh(tailPoolGeo, tailPoolMat);
        tPool.position.set(-2.18 - 1.65, 0.055, 0);
        carRig.add(tPool);

        // Twin front headlamps + twin trailing ruby-red taillights mounted at actual fender height.
        const lampY = sp.far ? 0.84 : 0.74;
        const halfTrack = 0.68;
        const hCoreW = sp.far ? 1.65 : 0.88;
        const hCoreH = sp.far ? 1.02 : 0.52;
        const tCoreW = sp.far ? 1.45 : 0.74;
        const tCoreH = sp.far ? 0.88 : 0.44;
        [-halfTrack, halfTrack].forEach(function (zOff) {
          addSprite(carRig, coreTex, 0xffeac4, sp.far ? 0.94 : 0.90, hCoreW, hCoreH, 2.24, lampY, zOff);
          addSprite(carRig, coreTex, 0xff2f1d, sp.far ? 0.88 : 0.86, tCoreW, tCoreH, -2.24, lampY + 0.04, zOff);
        });
        addSprite(carRig, haloTex, 0xffc878, sp.far ? 0.30 : 0.22, sp.far ? 4.4 : 2.6, sp.far ? 1.9 : 1.1, 2.34, lampY, 0);
        addSprite(carRig, haloTex, 0xd9261c, sp.far ? 0.26 : 0.20, sp.far ? 3.8 : 2.2, sp.far ? 1.6 : 0.95, -2.34, lampY + 0.04, 0);

        // Orient local +X along the vehicle's actual travel direction.
        if (sp.axis === "z") {
          carRig.rotation.y = sp.dir > 0 ? -Math.PI / 2 : Math.PI / 2;
          node.position.set(sp.laneX, sp.y, sp.pos);
        } else {
          carRig.rotation.y = sp.dir > 0 ? 0 : Math.PI;
          node.position.set(sp.pos, sp.y, sp.laneZ);
        }
        node.add(carRig);
        hGroup.add(node);
        vehicles.push({
          node: node, name: sp.name, axis: sp.axis, kind: sp.kind,
          pos: sp.pos, min: sp.min, max: sp.max, dir: sp.dir, speed: sp.speed
        });
      });

      // Subtle warm sodium highway lamp halos along the distant east expressway median poles.
      [-84.0, -54.0, -24.0, 6.0, 30.0].forEach(function (lz) {
        addSprite(hGroup, haloTex, 0xffa64d, 0.44, 5.2, 3.2, 128.0, 13.30, lz);
      });
      // Subtle pulsing red aviation obstruction beacon halo atop the distant east boiler stack.
      const beacon = addSprite(hGroup, coreTex, 0xff281c, 0.72, 2.2, 2.2, 146.0, 25.20, -24.0);

      group.add(hGroup);
      horizonTraffic = { group: hGroup, vehicles: vehicles, beacon: beacon, t: 0 };
    }

    function updateHorizonTraffic(dt) {
      if (!horizonTraffic) return;
      const step = Math.min(Math.max(dt || 0, 0), 0.15);
      horizonTraffic.t += step;
      horizonTraffic.vehicles.forEach(function (v) {
        v.pos += v.dir * v.speed * step;
        if (v.dir > 0 && v.pos > v.max) v.pos = v.min;
        else if (v.dir < 0 && v.pos < v.min) v.pos = v.max;
        if (v.axis === "z") v.node.position.z = v.pos;
        else v.node.position.x = v.pos;
      });
      if (horizonTraffic.beacon && horizonTraffic.beacon.mat) {
        horizonTraffic.beacon.mat.opacity = 0.28 + 0.56 * (0.5 + 0.5 * Math.sin(horizonTraffic.t * 2.1));
      }
    }

    // Arriving/passing shift commuters driving smoothly ALL THE WAY through the parking lot (5:41 AM night lot):
    // enters from far east county road (x=138, z=51.9), turns smoothly through the south gate (41.6, 46.0), drives
    // westbound across the open C/D aisle (z=28.4), sweeps around the open west turnaround apron, drives eastbound
    // back along z=31.3, exits through the gate (38.4, 46.0) onto the eastbound county road (z=55.6), and only loops
    // once >90 m off-screen at x=138 (zero visible teleporting anywhere in or near the lot!).
    function placeShiftHeadlights(variantsScene) {
      if (spaceId !== "plant_lot" || lightKey !== "night" || !variantsScene) return;
      const shiftGroup = new THREE.Group();
      shiftGroup.name = "plant_lot_shift_headlights";
      const flareTex = createSoftRadialTexture(64, 1.0, 1.9);
      const drivePts = [
        [138.0, 51.9], [64.0, 51.9], [46.0, 51.2], [42.2, 48.2], [41.6, 42.5],
        [41.2, 34.5], [38.0, 29.6], [30.0, 28.4], [12.0, 28.4], [-6.0, 28.4],
        [-26.0, 28.4], [-44.0, 28.7], [-50.2, 30.0], [-53.5, 33.4], [-53.6, 37.2],
        [-50.5, 39.4], [-46.2, 38.4], [-44.6, 34.8], [-43.8, 31.3], [-37.5, 31.3],
        [-20.0, 31.3], [-2.0, 31.3], [16.0, 31.3], [31.0, 31.4], [36.8, 32.8],
        [38.4, 37.0], [38.4, 43.0], [38.6, 48.5], [41.8, 53.8], [52.0, 55.6],
        [138.0, 55.6]
      ].map(function (p) { return new THREE.Vector3(p[0], 0, p[1]); });
      const curve = new THREE.CatmullRomCurve3(drivePts, false, "centripetal");
      const samples = curve.getSpacedPoints(900);
      const total = curve.getLength();
      const gliders = [];
      let sharedLitLensMat = null;
      [
        { name: "plant_lot_shift_glider_0", class: "midsize90", paint: "#3a4552", sFrac: 0.275, speed: 4.2 },
        { name: "plant_lot_shift_glider_1", class: "pickup", paint: "#5e2d28", sFrac: 0.655, speed: 4.5 }
      ].forEach(function (sp) {
        const car = variantCar(variantsScene, sp);
        if (!car) return;
        car.name = sp.name;
        prepareCar(car);
        // Enable glowing white headlamps and ruby-red taillights on moving drive-through vehicles (never parked cars).
        car.traverse(function (o) {
          if (!o.isMesh || !o.material || o.material.name !== "pc_glass") return;
          if (!sharedLitLensMat) {
            sharedLitLensMat = o.material.clone();
            sharedLitLensMat.name = "pc_glass_shift_glider_lamps";
            sharedLitLensMat.color = new THREE.Color(0xffffff);
            sharedLitLensMat.emissive = new THREE.Color(1.0, 0.90, 0.72);
            sharedLitLensMat.emissiveIntensity = 4.2;
            sharedLitLensMat.onBeforeCompile = function (sh) {
              sh.fragmentShader = sh.fragmentShader.replace("vec3 totalEmissiveRadiance = emissive;",
                "vec3 totalEmissiveRadiance = emissive * vColor.rgb * step(0.15, max(vColor.r, max(vColor.g, vColor.b)));");
            };
            owned.mats.add(sharedLitLensMat);
          }
          o.material = sharedLitLensMat;
        });
        const box = new THREE.Box3().setFromObject(car);
        const frontZ = box.min.z;
        const backZ = box.max.z;
        // Twin glowing halogen low-beam headlamp flares + twin ruby taillight flares + tight downward beam cone.
        [-0.62, 0.62].forEach(function (lx) {
          const fMat = new THREE.SpriteMaterial({
            map: flareTex, color: 0xfff0d4, transparent: true, opacity: 0.88,
            depthWrite: false, blending: THREE.AdditiveBlending
          });
          owned.mats.add(fMat);
          const spMesh = new THREE.Sprite(fMat);
          spMesh.position.set(lx, 0.72, frontZ - 0.06);
          spMesh.scale.set(0.62, 0.44, 1);
          car.add(spMesh);

          const tMat = new THREE.SpriteMaterial({
            map: flareTex, color: 0xff2818, transparent: true, opacity: 0.72,
            depthWrite: false, blending: THREE.AdditiveBlending
          });
          owned.mats.add(tMat);
          const tailMesh = new THREE.Sprite(tMat);
          tailMesh.position.set(lx, 0.78, backZ + 0.06);
          tailMesh.scale.set(0.38, 0.24, 1);
          car.add(tailMesh);
        });
        const spot = new THREE.SpotLight(0xffecc8, 260, 13, 0.30, 0.85, 2);
        spot.position.set(0, 0.72, frontZ + 0.05);
        spot.target.position.set(0, 0, frontZ - 6.0);
        car.add(spot);
        car.add(spot.target);
        lights.push(spot);
        const shaft = headlightShaft(spot);
        car.add(shaft);
        shiftGroup.add(car);
        const g = { car: car, name: sp.name, samples: samples, total: total, s: sp.sFrac * total, speed: sp.speed, x: 0, z: 0, yaw: 0 };
        poseShiftGlider(g);
        gliders.push(g);
      });
      group.add(shiftGroup);
      shiftHeadlights = { group: shiftGroup, gliders: gliders };
    }

    function poseShiftGlider(g) {
      const n = g.samples.length;
      const f = Math.min(n - 1, Math.max(0, (g.s / g.total) * (n - 1)));
      const i = Math.min(n - 2, Math.floor(f));
      const p = g.samples[i].clone().lerp(g.samples[i + 1], f - i);
      const i0 = Math.max(0, i - 2);
      const i1 = Math.min(n - 1, i + 3);
      const d = g.samples[i1].clone().sub(g.samples[i0]);
      g.x = p.x;
      g.z = p.z;
      g.yaw = Math.atan2(-d.x, -d.z);
      g.car.position.set(p.x, 0, p.z);
      g.car.rotation.y = g.yaw;
      return i;
    }

    function updateShiftHeadlights(dt) {
      if (!shiftHeadlights) return;
      const step = Math.min(Math.max(dt || 0, 0), 0.15);
      shiftHeadlights.gliders.forEach(function (g) {
        const n = g.samples.length;
        const idx = Math.min(n - 2, Math.max(0, Math.floor((g.s / g.total) * (n - 1))));
        const a0 = Math.max(0, idx - 6);
        const a1 = Math.min(n - 1, idx + 6);
        const dA = g.samples[Math.min(n - 1, a0 + 2)].clone().sub(g.samples[a0]);
        const dB = g.samples[a1].clone().sub(g.samples[Math.max(0, a1 - 2)]);
        let dYaw = Math.atan2(-dB.x, -dB.z) - Math.atan2(-dA.x, -dA.z);
        while (dYaw > Math.PI) dYaw -= Math.PI * 2;
        while (dYaw < -Math.PI) dYaw += Math.PI * 2;
        const baseSpeed = g.z > 47.0 ? 7.2 : g.speed;
        const turnSlow = Math.max(0.52, 1.0 / (1.0 + Math.abs(dYaw) * 1.45));
        g.s += baseSpeed * turnSlow * step;
        if (g.s >= g.total) g.s -= g.total;
        poseShiftGlider(g);
      });
    }

    function updateLotExhaust(dt) {
      if (!lotExhaust) return;
      const step = Math.min(Math.max(dt || 0, 0), 0.15);
      lotExhaust.t += step;
      let active = 0;
      lotExhaust.emitters.forEach(function (em) {
        let strength = 1.0;
        if (em.followArrival && arrival && arrival.car) {
          if (arrival.t < 0 || arrival.parkedFor > 3.2) {
            strength = 0.0;
          } else if (arrival.parkedFor > 2.2) {
            strength = Math.max(0.0, 1.0 - (arrival.parkedFor - 2.2));
          }
          const yaw = arrival.car.rotation.y;
          const tailOff = new THREE.Vector3(0.48, 0.27, 2.45).applyAxisAngle(new THREE.Vector3(0, 1, 0), yaw);
          em.origin.copy(arrival.car.position).add(tailOff);
          em.dir.set(0.05, 0.24, 1.0).applyAxisAngle(new THREE.Vector3(0, 1, 0), yaw).normalize();
        }
        em.puffs.forEach(function (pf) {
          pf.phase = (pf.phase + step * em.speed) % 1.0;
          const u = pf.phase;
          const fade = Math.sin(u * Math.PI) * (1.0 - 0.35 * u);
          const op = em.peakOpacity * fade * strength;
          pf.mat.opacity = op;
          pf.sprite.visible = op > 0.004;
          if (!pf.sprite.visible) return;
          active++;
          const outDist = u * (em.isRoofSteam ? 1.85 : 0.78);
          const riseY = em.isRoofSteam ? (u * 4.4 + u * u * 1.1) : (u * 0.60 + u * u * 0.14);
          const sway = Math.sin(lotExhaust.t * (em.isRoofSteam ? 0.95 : 1.4) + pf.seed + u * 3.2) * (0.04 + (em.isRoofSteam ? 0.48 : 0.11) * u);
          const driftX = u * (em.isRoofSteam ? 2.1 : 0.20) + sway; // gentle October pre-dawn breeze toward +X
          pf.sprite.position.set(
            em.origin.x + em.dir.x * outDist + driftX,
            em.origin.y + riseY,
            em.origin.z + em.dir.z * outDist + sway * 0.45
          );
          const sz = (0.22 + u * 0.72) * (em.scaleMult || 1.0);
          pf.sprite.scale.set(sz, sz * 0.88, 1);
        });
      });
      lotExhaust.activePuffs = active;
    }

    // Moving morning road traffic: 5 varied westbound oncoming vehicles in the opposite lane (z = 51.7) plus 2
    // cross-traffic vehicles rolling through the crossroad intersection (x = 560) once the signal turns red.
    function placeRoadTraffic(variantsScene) {
      if (!variantsScene || !handle.road || lightKey !== "morning") return;
      const trafficRoot = new THREE.Group();
      trafficRoot.name = "plant_road_traffic";
      let sharedLampMat = null;
      let sharedTrafficGlassMat = null;
      const driverJacketMat = new THREE.MeshStandardMaterial({ name: "pc_traffic_driver_jacket", color: 0x181c22, roughness: 0.88, metalness: 0.0 });
      const driverHeadMat = new THREE.MeshStandardMaterial({ name: "pc_traffic_driver_head", color: 0x26201c, roughness: 0.82, metalness: 0.0 });
      const driverTorsoGeo = new THREE.SphereGeometry(0.22, 14, 12);
      const driverNeckGeo = new THREE.CylinderGeometry(0.055, 0.068, 0.10, 10);
      const driverHeadGeo = new THREE.SphereGeometry(0.112, 14, 12);
      const driverArmGeo = new THREE.CylinderGeometry(0.040, 0.034, 0.34, 10);
      owned.mats.add(driverJacketMat);
      owned.mats.add(driverHeadMat);
      owned.geos.add(driverTorsoGeo);
      owned.geos.add(driverNeckGeo);
      owned.geos.add(driverHeadGeo);
      owned.geos.add(driverArmGeo);
      const DRIVER_CAB_SPEC = {
        workvan: { x: -0.36, y: 1.48, z: -1.26 },
        pickup: { x: -0.34, y: 1.38, z: -0.45 },
        minivan: { x: -0.32, y: 1.28, z: -0.62 },
        suv_small: { x: -0.30, y: 1.24, z: -0.10 },
        suv_boxy: { x: -0.32, y: 1.34, z: -0.15 },
        midsize90: { x: -0.30, y: 1.03, z: 0.22 },
        compact: { x: -0.29, y: 1.06, z: 0.32 },
        fullsize: { x: -0.33, y: 1.07, z: 0.12 }
      };
      const roadFlareTex = createSoftRadialTexture(64, 1.0, 2.0);
      const roadFlareMat = new THREE.SpriteMaterial({
        map: roadFlareTex, color: 0xfff2d8, transparent: true, opacity: 0.92,
        depthWrite: false, blending: THREE.AdditiveBlending
      });
      owned.mats.add(roadFlareMat);

      function prepTrafficCar(spec, addLowBeams) {
        const car = variantCar(variantsScene, spec);
        if (!car) return null;
        car.name = spec.name;
        prepareCar(car);
        car.traverse(function (o) {
          if (!o.isMesh || !o.material) return;
          if (o.material.name === "pc_glass") {
            if (!sharedLampMat) {
              sharedLampMat = o.material.clone();
              sharedLampMat.name = "pc_glass_traffic_lamps";
              sharedLampMat.color = new THREE.Color(0xffffff);
              sharedLampMat.emissive = new THREE.Color(1.0, 0.90, 0.72);
              sharedLampMat.emissiveIntensity = 4.5;
              sharedLampMat.onBeforeCompile = function (sh) {
                sh.fragmentShader = sh.fragmentShader.replace("vec3 totalEmissiveRadiance = emissive;",
                  "vec3 totalEmissiveRadiance = emissive * vColor.rgb * step(0.15, max(vColor.r, max(vColor.g, vColor.b)));");
              };
              owned.mats.add(sharedLampMat);
            }
            o.material = sharedLampMat;
          } else if (o.material.name === "pc_window_glass") {
            // Calm overcast sky glare on oncoming traffic windshields so the dark cab & driver silhouette read cleanly!
            if (!sharedTrafficGlassMat) {
              sharedTrafficGlassMat = o.material.clone();
              sharedTrafficGlassMat.name = "pc_window_glass_traffic";
              sharedTrafficGlassMat.color = new THREE.Color(0x060a10);
              sharedTrafficGlassMat.transparent = true;
              sharedTrafficGlassMat.opacity = 0.54;
              sharedTrafficGlassMat.depthWrite = false;
              sharedTrafficGlassMat.roughness = 0.095;
              sharedTrafficGlassMat.metalness = 0.04;
              sharedTrafficGlassMat.envMapIntensity = 0.20;
              if ("clearcoat" in sharedTrafficGlassMat) {
                sharedTrafficGlassMat.clearcoat = 0.22;
                sharedTrafficGlassMat.clearcoatRoughness = 0.14;
              }
              owned.mats.add(sharedTrafficGlassMat);
            }
            o.material = sharedTrafficGlassMat;
          }
        });
        // Add subtle dark sculpted driver head-and-shoulders silhouette inside the driver seat behind the windshield.
        const dSpec = DRIVER_CAB_SPEC[spec.class];
        if (dSpec) {
          const drv = new THREE.Group();
          drv.name = spec.name + "_driver_silhouette";
          drv.position.set(dSpec.x, dSpec.y, dSpec.z);
          const torso = new THREE.Mesh(driverTorsoGeo, driverJacketMat);
          torso.scale.set(1.02, 0.96, 0.62);
          torso.position.set(0, -0.02, 0);
          drv.add(torso);
          const neck = new THREE.Mesh(driverNeckGeo, driverHeadMat);
          neck.position.set(0, 0.17, -0.01);
          drv.add(neck);
          const head = new THREE.Mesh(driverHeadGeo, driverHeadMat);
          head.scale.set(0.90, 1.10, 0.98);
          head.position.set(0, 0.285, -0.02);
          drv.add(head);
          [-0.17, 0.17].forEach(function (ax) {
            const arm = new THREE.Mesh(driverArmGeo, driverJacketMat);
            arm.position.set(ax, 0.02, -0.15);
            arm.rotation.set(1.18, 0, ax > 0 ? 0.18 : -0.18);
            drv.add(arm);
          });
          car.add(drv);
        }
        // Add crisp warm halogen low-beam headlamp flares on oncoming road vehicles so they read cleanly in overcast morning light!
        if (addLowBeams) {
          const box = new THREE.Box3().setFromObject(car);
          const fz = box.min.z;
          const halfW = Math.min(0.72, Math.max(0.56, (box.max.x - box.min.x) * 0.34));
          [-halfW, halfW].forEach(function (hx) {
            const fl = new THREE.Sprite(roadFlareMat);
            fl.name = spec.name + "_lowbeam_" + (hx < 0 ? "l" : "r");
            fl.position.set(hx, 0.72, fz - 0.06);
            fl.scale.set(0.58, 0.42, 1);
            car.add(fl);
          });
        }
        trafficRoot.add(car);
        return car;
      }

      const oncomingSpecs = [
        { name: "plant_road_traffic_on_0", class: "pickup", paint: "#6e2c26", x: 375, speed: 12.0 },
        { name: "plant_road_traffic_on_1", class: "midsize90", paint: "#c8c4b8", x: 438, speed: 11.5 },
        { name: "plant_road_traffic_on_2", class: "workvan", paint: "#e0dfd8", x: 496, speed: 11.0 },
        { name: "plant_road_traffic_on_3", class: "compact", paint: "#2c4259", x: 548, speed: 10.5 },
        { name: "plant_road_traffic_on_4", class: "minivan", paint: "#3f5946", x: 260, speed: 11.5 }
      ];
      const oncoming = [];
      oncomingSpecs.forEach(function (sp) {
        const car = prepTrafficCar(sp, true);
        if (!car) return;
        car.position.set(sp.x, 0, 51.7);
        car.rotation.y = Math.PI / 2; // nose toward -X (westbound)
        oncoming.push({ car: car, x: sp.x, speed: sp.speed, active: true });
      });

      const crossSpecs = [
        { name: "plant_road_traffic_cross_s", class: "fullsize", paint: "#6b242a", x: 558.15, zStart: 42.5, zWrap: -28.0, zEnd: 130.0, dir: 1, yaw: Math.PI, speed: 11.0, delay: 0.45 },
        { name: "plant_road_traffic_cross_n", class: "suv_small", paint: "#d8d5cc", x: 561.85, zStart: 86.0, zWrap: 132.0, zEnd: -35.0, dir: -1, yaw: 0, speed: 10.5, delay: 0.65 }
      ];
      const cross = [];
      crossSpecs.forEach(function (sp) {
        const car = prepTrafficCar(sp, true);
        if (!car) return;
        car.position.set(sp.x, 0, sp.zStart);
        car.rotation.y = sp.yaw;
        cross.push({
          car: car, x: sp.x, z: sp.zStart, zStart: sp.zStart, zWrap: sp.zWrap, zEnd: sp.zEnd,
          dir: sp.dir, maxSpeed: sp.speed, v: 0, delay: sp.delay
        });
      });

      group.add(trafficRoot);
      roadTraffic = {
        root: trafficRoot, oncoming: oncoming, cross: cross,
        redElapsed: signalState === "red" ? 0 : -1, minX: 110, respawnX: 553
      };
    }

    function updateRoadTraffic(dt) {
      if (!roadTraffic) return;
      const step = Math.min(Math.max(dt || 0, 0), 0.15);
      const T = roadTraffic;
      const playerX = playerCarObj ? playerCarObj.position.x : -20;

      // Westbound oncoming lane (z = 51.7): clear of Roger's eastbound lane (z = 55.6) and parked oncoming SUV (x = 568.95).
      T.oncoming.forEach(function (item) {
        if (item.active) {
          item.x -= item.speed * step;
          if (item.x < T.minX) {
            item.active = false;
            item.car.visible = false;
          } else {
            item.car.position.x = item.x;
          }
        }
        if (!item.active && signalState === "green" && playerX < T.respawnX - 70) {
          let blocked = false;
          for (let i = 0; i < T.oncoming.length; i++) {
            const other = T.oncoming[i];
            if (other !== item && other.active && Math.abs(other.x - T.respawnX) < 48) { blocked = true; break; }
          }
          if (!blocked) {
            item.x = T.respawnX;
            item.active = true;
            item.car.visible = true;
            item.car.position.x = item.x;
          }
        }
      });

      // Cross-traffic on crossroad (x = 560, lanes at 558.15 southbound and 561.85 northbound): rolls through on red.
      if (signalState === "red") {
        T.redElapsed = T.redElapsed < 0 ? 0 : T.redElapsed + step;
      } else {
        T.redElapsed = -1;
      }
      T.cross.forEach(function (c) {
        const go = signalState === "red" && T.redElapsed >= c.delay;
        const inIntersection = c.z > 45 && c.z < 65;
        if (go || inIntersection) {
          c.v = Math.min(c.maxSpeed, c.v + 5.0 * step);
          c.z += c.dir * c.v * step;
          if ((c.dir > 0 && c.z > c.zEnd) || (c.dir < 0 && c.z < c.zEnd)) {
            if (signalState === "red") {
              c.z = c.zWrap;
              c.v = c.maxSpeed * 0.7;
            } else {
              c.z = c.zStart;
              c.v = 0;
            }
          }
          c.car.position.z = c.z;
        } else {
          c.v = Math.max(0, c.v - 6.0 * step);
          if (c.v > 0.01) {
            c.z += c.dir * c.v * step;
            c.car.position.z = c.z;
          }
        }
      });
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
      // Floor machinery telemetry (floor only): crane cycle, operator, forklift pose/driver, belt offset, clock angle.
      get floorState() {
        return {
          running: floor.running,
          craneZ: floor.crane ? floor.crane.bridge.position.z : null,
          craneState: floor.crane ? floor.crane.state : null,
          craneSpeed: floor.crane ? floor.crane.velocity : null,
          craneBeacon: floor.crane ? floor.crane.beaconLight.intensity : null,
          craneMoving: floor.crane ? floor.crane.isMoving : false,
          craneHasLoad: floor.crane ? !!floor.crane.load : false,
          craneOperator: floor.craneOperator ? {
            x: floor.craneOperator.root.position.x,
            y: floor.craneOperator.root.position.y,
            z: floor.craneOperator.root.position.z,
            walking: floor.craneOperator.walking,
            lookingUp: floor.craneOperator.lookingUp,
            usingCrewGlb: floor.craneOperator.usingCrewGlb
          } : null,
          forklift: floor.forklift ? {
            x: floor.forklift.pivot.position.x,
            z: floor.forklift.pivot.position.z,
            yaw: floor.forklift.pivot.rotation.y,
            strobe: floor.forklift.strobeLight.intensity,
            beaconAngle: floor.forklift.beaconAngle,
            beaconGlow: floor.forklift.beaconGlow,
            headLight: floor.forklift.headLight.intensity,
            speed: floor.forklift.currentSpeed,
            paused: floor.forklift.pauseLeft > 0,
            hasDriver: !!floor.forklift.driver,
            driverUsingCrewGlb: !!(floor.forklift.driver && floor.forklift.driver.usingCrewGlb)
          } : null,
          beltOffsetX: floor.belt ? floor.belt.tex.offset.x : null,
          clockSecAngle: floor.clock ? floor.clock.secondHand.rotation.z : null,
          press4AirPuff: floor.airPuff ? {
            activeCount: floor.airPuff.activeCount,
            burstCount: floor.airPuff.burstCount,
            maxOpacity: floor.airPuff.maxOpacity
          } : null,
          pressStacks: floor.pressStacks.map(function (ps) {
            return {
              pressIndex: ps.pressIndex,
              green: ps.tiers.green ? ps.tiers.green.emissiveIntensity : 0,
              amber: ps.tiers.amber ? ps.tiers.amber.emissiveIntensity : 0,
              red: ps.tiers.red ? ps.tiers.red.emissiveIntensity : 0
            };
          }),
          pressSparksActive: floor.pressSparks ? floor.pressSparks.activeCount : 0,
          exhaustFans: floor.exhaustFans.map(function (ef) { return { name: ef.name, angle: ef.angle }; })
        };
      },
      // Morning road traffic telemetry (morning lot only).
      get trafficState() {
        if (!roadTraffic) return null;
        return {
          signal: signalState,
          oncoming: roadTraffic.oncoming.map(function (c) { return { name: c.car.name, x: c.x, z: c.car.position.z, visible: c.car.visible }; }),
          cross: roadTraffic.cross.map(function (c) { return { name: c.car.name, x: c.x, z: c.z, v: c.v }; })
        };
      },
      // Pre-dawn lot atmosphere telemetry (night lot only).
      get lotState() {
        if (spaceId !== "plant_lot") return null;
        return {
          hasDawnSkyGradient: !!dawnSkyTex,
          exhaustEmitters: lotExhaust ? lotExhaust.emitters.length : 0,
          exhaustActivePuffs: lotExhaust ? lotExhaust.activePuffs : 0,
          roofSteamEmitters: lotExhaust ? (lotExhaust.roofSteamCount || 0) : 0,
          horizonStackPlumes: lotExhaust ? (lotExhaust.horizonStackCount || 0) : 0,
          shiftGliders: shiftHeadlights ? shiftHeadlights.gliders.length : 0,
          shiftVehicles: shiftHeadlights ? shiftHeadlights.gliders.map(function (g) {
            return { name: g.name, x: g.x, z: g.z, yaw: g.yaw, s: g.s, total: g.total };
          }) : [],
          horizonTrafficCount: horizonTraffic ? horizonTraffic.vehicles.length : 0,
          horizonVehicles: horizonTraffic ? horizonTraffic.vehicles.map(function (v) {
            return { name: v.name, axis: v.axis, kind: v.kind, dir: v.dir, pos: v.pos };
          }) : []
        };
      },
      // Floor only (no-ops elsewhere).
      setDaylight: function (f) { setDaylight(f); },
      setAndon: function (state) { setAndon(state); },
      setLineRunning: function (on) { floor.running = !!on; },
      // Morning lot only (the road): the signal at the end of the drive.
      setSignal: function (state) { setSignal(state); },
      update: function (dt) {
        if (arrival && !disposed) updateArrival(dt);
        if (shiftHeadlights && !disposed) updateShiftHeadlights(dt);
        if (horizonTraffic && !disposed) updateHorizonTraffic(dt);
        if (lotExhaust && !disposed) updateLotExhaust(dt);
        if (roadTraffic && !disposed) updateRoadTraffic(dt);
        if (!disposed) {
          // If act1_prologue attached its legacy thick BoxGeometry severance overlay onto plant_floor_envelope,
          // hide the coarse runtime blocks and restore true 1:1 scale so the sculpted 4.2 mm kraft envelope + brass clasp shows cleanly.
          const envNode = nodes.plant_floor_envelope;
          if (envNode && !envNode.userData._thinEnvelopeCleaned) {
            const coarse = envNode.getObjectByName("prologue_severance_folder");
            if (coarse) {
              envNode.children.forEach(function (ch) {
                if (!ch.isMesh) return;
                const gType = ch.geometry && ch.geometry.type;
                if (ch === coarse || gType === "BoxGeometry" || gType === "CylinderGeometry") ch.visible = false;
              });
              envNode.scale.set(1.0, 1.0, 1.0);
              envNode.userData._thinEnvelopeCleaned = true;
            }
          }
          updateFloor(dt);
        }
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
        group.traverse(function (o) {
          if (!o.isMesh || !o.material) return;
          const ms = Array.isArray(o.material) ? o.material : [o.material];
          ms.forEach(function (m) {
            if (m && m.map && m.map.__epiphanyHumanBakedEye) owned.texs.add(m.map);
          });
        });
        lights.forEach(function (l) { if (l.shadow && l.shadow.map) l.shadow.map.dispose(); if (l.dispose) l.dispose(); });
        scene.remove(group);
        owned.skeletons.forEach(function (sk) { if (sk && sk.dispose) sk.dispose(); });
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
    const isFloor = spaceId === "plant_floor";
    return Promise.all([fetchJson(def.contract), loadGlb(def.glb), fetchJson(collisionUrl), loadSky(),
      road ? Promise.all([fetchJson(road.contract), loadGlb(road.glb)]) : null,
      isFloor ? loadGlb(CREW_GLB).catch(function () { return null; }) : null])
      .then(function (res) {
        if (disposed) return handle;
        const contract = res[0];
        const spaceRoot = res[1].scene;
        const crewScene = res[5] && res[5].scene && res[5].scene !== spaceRoot ? res[5].scene : null;
        if (crewScene) {
          track(crewScene);
          crewScene.traverse(function (o) { if (o.isSkinnedMesh && o.skeleton) owned.skeletons.add(o.skeleton); });
        }
        handle.contract = contract;
        handle.collision = shiftCollision(res[2], def.origin[0], def.origin[1]);
        prepareMaterials(spaceRoot);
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
        track(spaceRoot);
        prepareFloor(spaceRoot, crewScene);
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
          placeShiftHeadlights(variants ? variants.scene : null);
          placeHorizonTraffic();
          placeLotExhaust(contract);
          placeRoadTraffic(variants ? variants.scene : null);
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
