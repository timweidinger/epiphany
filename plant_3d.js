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
      keepSeparate: [
        "plant_floor_press_1_ram", "plant_floor_press_2_ram", "plant_floor_press_3_ram", "plant_floor_press_4_ram",
        "plant_floor_andon", "plant_floor_envelope", "plant_floor_tub",
        "plant_floor_crane", "plant_floor_crane_rating_n", "plant_floor_crane_rating_s",
        "plant_floor_forklift", "plant_floor_forklift_brand_back", "plant_floor_forklift_brand_l",
        "plant_floor_forklift_brand_r", "plant_floor_forklift_capacity",
        "plant_floor_belts", "plant_floor_office_clock_hands"
      ]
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
    // Floor controls: the windows' daylight, the andon stack, the press rams, and living bay machinery.
    const floor = {
      windowMat: null, andon: {}, rams: [], running: false, t: 0, stroke: 0.9, period: 3.0, daylight: 0,
      crane: null, forklift: null, belt: null, strobes: [], clock: null
    };
    let envTarget = null;
    let playerCarObj = null;
    let signalState = "green";
    let roadTraffic = null;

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
    function sampleForkliftPath(s) {
      const cx = -18.6, czN = -27.0, czS = -20.0, r = 1.6, L = czS - czN;
      const arc = Math.PI * r;
      const total = 2 * L + 2 * arc;
      let d = ((s % total) + total) % total;
      let x, z, dx, dz;
      if (d < L) {
        x = cx - r; z = czS - d; dx = 0; dz = -1;
      } else if (d < L + arc) {
        const u = (d - L) / r;
        x = cx - r * Math.cos(u); z = czN - r * Math.sin(u);
        dx = Math.sin(u); dz = -Math.cos(u);
      } else if (d < 2 * L + arc) {
        const k = d - L - arc;
        x = cx + r; z = czN + k; dx = 0; dz = 1;
      } else {
        const u = (d - 2 * L - arc) / r;
        x = cx + r * Math.cos(u); z = czS + r * Math.sin(u);
        dx = -Math.sin(u); dz = Math.cos(u);
      }
      // Local forklift forward (forks) points along -X; rotating (-1, 0, 0) by yaw around +Y gives (-cos, 0, sin).
      return { x: x, z: z, yaw: Math.atan2(dz, -dx) };
    }

    function prepareFloor(spaceRoot) {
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
        const bridge = new THREE.Group();
        bridge.name = "plant_floor_crane_bridge";
        bridge.userData.noMerge = true;
        const craneMeshes = [];
        craneNode.traverse(function (c) { if (c.isMesh) craneMeshes.push(c); });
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
        ["plant_floor_crane_rating_n", "plant_floor_crane_rating_s"].forEach(function (nm) {
          const sign = spaceRoot.getObjectByName(nm);
          if (sign) bridge.add(sign);
        });
        // Pulsing amber travel beacon mounted on the south underside of the bridge girder.
        const beaconGeo = new THREE.CylinderGeometry(0.075, 0.085, 0.13, 12);
        const beaconMat = new THREE.MeshStandardMaterial({
          name: "pf_crane_beacon", color: 0xd87a10, emissive: 0xff9a18, emissiveIntensity: 0.2, roughness: 0.28, metalness: 0.1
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
        // Traverse between dz = -5.5 (z = -56.5) and dz = +3.5 (z = -47.5), starting at dz = 0 (z = -51.0).
        floor.crane = {
          bridge: bridge, beaconMat: beaconMat, beaconLight: beaconLight,
          phase: Math.asin(1 / 4.5), speedBlend: 0, centerDz: -1.0, ampDz: 4.5, omega: 0.24
        };
      }

      // 2. Rear-aisle forklift: pivot around its baked origin (-18.4, 0, -22.6) with its decals, strobe, and headlights.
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
            cl.emissive = new THREE.Color(0xff9a16);
            cl.emissiveIntensity = 0.25;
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
        const strobeLight = new THREE.PointLight(0xff9c18, 0, 9, 2);
        strobeLight.position.set(0.72, 2.26, -0.36);
        pivot.add(strobeLight);
        lights.push(strobeLight);

        const headLight = new THREE.SpotLight(0xffe6ba, 0, 14, 0.72, 0.85, 2);
        headLight.position.set(-0.68, 1.62, 0);
        headLight.target.position.set(-5.8, 0, 0);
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
          strobeLight: strobeLight, headLight: headLight,
          s: startS, speed: 1.5, speedBlend: 0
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

    // The rams stroke while the line runs (20 strokes a minute, each press a little behind the one before) and
    // settle at the top when it stops. Crane, forklift, belts, press strobes, and office clock all tick here.
    function updateFloor(dt) {
      const hasFloorWork = floor.rams.length || floor.crane || floor.forklift || floor.belt || floor.clock;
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
        C.speedBlend += (runTarget - C.speedBlend) * Math.min(1, step * 2.2);
        C.phase += step * C.omega * C.speedBlend;
        C.bridge.position.z = C.centerDz + C.ampDz * Math.sin(C.phase);
        const pulse = 0.5 + 0.5 * Math.sin(floor.t * 6.5);
        const glow = C.speedBlend * (0.2 + 0.8 * pulse * pulse);
        C.beaconMat.emissiveIntensity = 0.12 + 5.5 * glow;
        C.beaconLight.intensity = 18 * glow;
      }

      if (floor.forklift) {
        const F = floor.forklift;
        F.speedBlend += (runTarget - F.speedBlend) * Math.min(1, step * 2.0);
        if (F.speedBlend > 0.002) {
          F.s += step * F.speed * F.speedBlend;
          const p = sampleForkliftPath(F.s);
          F.pivot.position.set(p.x, 0, p.z);
          F.pivot.rotation.y = p.yaw;
        }
        // Rotating-beacon double-flash waveform when moving; dims cleanly during all-hands halt.
        const rot = (floor.t * 2.2) % 1;
        const flash = Math.pow(Math.max(0, Math.sin(rot * Math.PI * 2)), 4) + 0.55 * Math.pow(Math.max(0, Math.sin((rot + 0.35) * Math.PI * 2)), 6);
        const strobePower = F.speedBlend * Math.min(1, flash);
        if (F.strobeMat) F.strobeMat.emissiveIntensity = 0.12 + 8.0 * strobePower;
        F.strobeLight.intensity = 28 * strobePower;
        F.headLight.intensity = 75 * F.speedBlend;
        if (F.headMat) F.headMat.emissiveIntensity = 2.4 * F.speedBlend;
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

      if (floor.clock) {
        floor.clock.t += step;
        const sec = Math.floor(floor.clock.t);
        const frac = floor.clock.t - sec;
        const tick = sec + Math.min(1, frac / 0.12);
        floor.clock.secondHand.rotation.z = -(tick % 60) * (Math.PI * 2 / 60);
        floor.clock.pivot.rotation.z = -(floor.clock.t / 3600) * Math.PI * 2;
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
          // The player's car and its repainted copies have cabins to see into; the period cars have none, so their
          // glass stays opaque (dark and glossy).
          if (mn.indexOf("glass") !== -1 && m.name !== "pc_glass") {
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

    // Moving morning road traffic: 5 varied westbound oncoming vehicles in the opposite lane (z = 51.7) plus 2
    // cross-traffic vehicles rolling through the crossroad intersection (x = 560) once the signal turns red.
    function placeRoadTraffic(variantsScene) {
      if (!variantsScene || !handle.road || lightKey !== "morning") return;
      const trafficRoot = new THREE.Group();
      trafficRoot.name = "plant_road_traffic";
      let sharedLampMat = null;

      function prepTrafficCar(spec) {
        const car = variantCar(variantsScene, spec);
        if (!car) return null;
        car.name = spec.name;
        prepareCar(car);
        car.traverse(function (o) {
          if (!o.isMesh || !o.material || o.material.name !== "pc_glass") return;
          if (!sharedLampMat) {
            sharedLampMat = o.material.clone();
            sharedLampMat.name = "pc_glass_traffic_lamps";
            sharedLampMat.emissive = new THREE.Color(1, 1, 1);
            sharedLampMat.emissiveIntensity = 2.6;
            sharedLampMat.onBeforeCompile = function (sh) {
              sh.fragmentShader = sh.fragmentShader.replace("vec3 totalEmissiveRadiance = emissive;",
                "vec3 totalEmissiveRadiance = emissive * vColor.rgb * step(0.15, max(vColor.r, max(vColor.g, vColor.b)));");
            };
            owned.mats.add(sharedLampMat);
          }
          o.material = sharedLampMat;
        });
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
        const car = prepTrafficCar(sp);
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
        const car = prepTrafficCar(sp);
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
      // Floor machinery telemetry (floor only): crane dz, forklift pose, belt offset, clock angle.
      get floorState() {
        return {
          running: floor.running,
          craneZ: floor.crane ? floor.crane.bridge.position.z : null,
          forklift: floor.forklift ? { x: floor.forklift.pivot.position.x, z: floor.forklift.pivot.position.z, yaw: floor.forklift.pivot.rotation.y, strobe: floor.forklift.strobeLight.intensity } : null,
          beltOffsetX: floor.belt ? floor.belt.tex.offset.x : null,
          clockSecAngle: floor.clock ? floor.clock.secondHand.rotation.z : null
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
      // Floor only (no-ops elsewhere).
      setDaylight: function (f) { setDaylight(f); },
      setAndon: function (state) { setAndon(state); },
      setLineRunning: function (on) { floor.running = !!on; },
      // Morning lot only (the road): the signal at the end of the drive.
      setSignal: function (state) { setSignal(state); },
      update: function (dt) {
        if (arrival && !disposed) updateArrival(dt);
        if (roadTraffic && !disposed) updateRoadTraffic(dt);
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
        prepareFloor(spaceRoot);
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
