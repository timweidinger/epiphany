// Act 1 garage world models: loads the scan-based world GLBs (garage_shell.glb and later slices) beside
// garage.glb and removes the garage.glb nodes they replace. The node contract for each GLB lives in
// assets/<name>.json (written by tools/blender/<name>.py) and is checked by tests/garage_world.test.mjs.
(function (global) {
  "use strict";

  // garage.glb nodes replaced by each world GLB. Keep in step with "supersedesInGarageGlb" in assets/*.json.
  const SUPERSEDES = {
    shell: [
      "garage_floor", "garage_cmu_walls", "garage_drywall", "garage_window", "garage_rafters",
      "garage_shop_light", "garage_conduit", "garage_door", "prop_house_door", "floor_oil_stains",
    ],
    car: ["prop_car"],
  };

  // garage.glb nodes whose interaction moves to a node of the same name in a world GLB.
  const INTERACTABLE_NODES = { house_door: "prop_house_door", sedan: "prop_car" };

  // Raster stand-ins for transmissive glass, lenses and liquids (the path tracer reads the same values):
  // [name fragment, opacity]. Transmission costs a second scene pass in raster, so these become thin blended layers.
  const SEE_THROUGH = [
    ["gw_car_glass", 0.22], ["gw_car_headlamp_lens", 0.16], ["gw_car_corner_lens", 0.55], ["gw_car_bulb_glass", 0.25], ["gw_car_taillamp_lens", 0.78],
    ["gw_int_cluster_lens", 0.12], ["gw_eng_coolant", 0.86],
  ];

  // Room layout for the sedan (team lead's option A): garage.glb nodes moved so a player can walk all the way around
  // the car, until garage.py places them there itself. Each move turns its nodes by rotateYDeg about the vertical
  // axis through pivot [x, z], then shifts them by offset [dx, dz]. game.html maps the bench's lights, cameras and
  // props through movePoint; tools/build_collision.mjs applies the same moves.
  const BENCH_DX = 1.0;
  const LAYOUT = [
    { nodes: ["workbench", "bench_tools", "bench_vise", "bench_calipers", "bench_blueprints", "assembly_mat", "prop_dyno_rig",
      "prop_dyno_gauge", "dyno_fluid", "dyno_gauge_needle", "prop_lamp", "pegboard_panel", "pegboard_tools", "box_root",
      "foam_insert", "card", "label", "tape_gun", "foam_insert_rest", "card_rest", "label_rest", "tape_gun_rest", "bench_bills", "wall_calendar", "wall_chart_0",
      "wall_flag"],
      pivot: [0, 0], rotateYDeg: 0, offset: [BENCH_DX, 0] },
    // The phone moves to the wall between the left chart and the pegboard, with the schematic that hangs above it
    { nodes: ["prop_phone", "prop_phone_handset", "wall_chart_1"], pivot: [0, 0], rotateYDeg: 0, offset: [-1.485, 0] },
    { nodes: ["metal_shelving"], pivot: [0, 0], rotateYDeg: 0, offset: [0.35, 0] },
    // From the left wall (the car's aisle) to the right wall, turned to face the room
    { nodes: ["red_tool_chest"], pivot: [-2.98, -2.14], rotateYDeg: 180, offset: [5.98, 4.12] },
    { nodes: ["metal_shelving_bay"], pivot: [-3.11, -1.16], rotateYDeg: 180, offset: [6.22, -0.38] },
    { nodes: ["garage_bay_props"], pivot: [-2.805, -2.805], rotateYDeg: -90, offset: [5.98, 2.355] },
    // Out of the nose aisle to the front-right corner past the tool chest; the drain pan goes under the leak
    { nodes: ["jack_stands"], pivot: [0, 0], rotateYDeg: 0, offset: [5.51, 5.065] },
    { nodes: ["drain_pan"], pivot: [0, 0], rotateYDeg: 0, offset: [-0.63, -0.92] },
  ];

  // Top-level nodes only: a child moves with its parent, and listing it too would move it twice.
  // garage.glb nodes a layout change leaves stale (none now: garage_contact_ao is baked from LAYOUT, fbfd7e6).
  const LAYOUT_REMOVED = [];

  // Column-major 4x4 matrix of a layout move
  function moveMatrix(move) {
    const a = move.rotateYDeg * Math.PI / 180, c = Math.cos(a), s = Math.sin(a);
    const px = move.pivot[0], pz = move.pivot[1];
    const tx = px + move.offset[0] - (c * px + s * pz), tz = pz + move.offset[1] - (-s * px + c * pz);
    return [c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, tx, 0, tz, 1];
  }

  function moveFor(name) {
    return LAYOUT.find(function (m) { return m.nodes.indexOf(name) !== -1; }) || null;
  }

  // Where a point that belonged to garage.glb node 'name' (in garage.glb's own coordinates) is after the layout
  function movePoint(name, p) {
    const move = moveFor(name);
    if (!move) return p.slice();
    const m = moveMatrix(move);
    return [m[0] * p[0] + m[8] * p[2] + m[12], p[1], m[2] * p[0] + m[10] * p[2] + m[14]];
  }

  const state = { garageRoot: null, parts: {}, expected: new Set(), removed: [], layoutApplied: false };

  function applyLayout(root) {
    if (state.layoutApplied) return;
    const M = root.matrix.constructor;
    LAYOUT.forEach(function (move) {
      const m = new M().fromArray(moveMatrix(move));
      move.nodes.forEach(function (name) {
        const node = root.getObjectByName(name);
        if (node) node.applyMatrix4(m);
      });
    });
    LAYOUT_REMOVED.forEach(function (name) {
      const node = root.getObjectByName(name);
      if (node) {
        disposeNode(node);
        state.removed.push(name);
      }
    });
    // The shipping box's sealing tape is modeled as it lies on the closed box: hidden until the box is taped
    const tape = root.getObjectByName("tape_strip");
    if (tape) tape.visible = false;
    root.updateMatrixWorld(true);
    state.layoutApplied = true;
  }

  function disposeNode(node) {
    node.traverse(function (o) {
      if (o.isMesh && o.geometry) o.geometry.dispose();
    });
    if (node.parent) node.parent.remove(node);
  }

  function removeSuperseded() {
    if (!state.garageRoot) return;
    state.expected.forEach(function (part) {
      (SUPERSEDES[part] || []).forEach(function (name) {
        let node = state.garageRoot.getObjectByName(name);
        while (node) {
          disposeNode(node);
          state.removed.push(name);
          node = state.garageRoot.getObjectByName(name);
        }
      });
    });
  }

  function prepareMaterial(THREE, mat, maxAniso) {
    const name = (mat.name || "").toLowerCase();
    ["map", "normalMap", "roughnessMap", "metalnessMap", "aoMap"].forEach(function (slot) {
      const tex = mat[slot];
      if (tex && tex.isTexture) {
        tex.anisotropy = maxAniso;
        tex.needsUpdate = true;
      }
    });
    mat.envMapIntensity = mat.metalness >= 0.7 ? 0.8 : 0.42;
    if (name.indexOf("window_glass") !== -1) {
      // Raster glass: a thin reflective pane, no transmission pass (the path tracer reads the same values).
      mat.transmission = 0.0;
      mat.transparent = true;
      mat.opacity = 0.30;
      mat.roughness = 0.05;
      mat.depthWrite = false;
      mat.envMapIntensity = 1.0;
    } else if (mat.transmission > 0) {
      const hit = SEE_THROUGH.find(function (e) { return name.indexOf(e[0]) !== -1; });
      mat.transmission = 0.0;
      mat.transparent = true;
      mat.opacity = hit ? hit[1] : 0.6;
      mat.depthWrite = false;
      mat.envMapIntensity = 1.0;
      // Auto glass is green-gray and mostly reflection; white glass reads as frosted
      if (name.indexOf("gw_car_glass") !== -1) mat.color.setRGB(0.035, 0.05, 0.045);
    } else if (name.indexOf("oil_stain") !== -1) {
      mat.transparent = true;
      mat.depthWrite = false;
      mat.polygonOffset = true;
      mat.polygonOffsetFactor = -2;
      mat.polygonOffsetUnits = -2;
    } else if (name.indexOf("shop_tube") !== -1) {
      mat.emissive = new THREE.Color(0xfff1dc);
      mat.emissiveIntensity = 3.0;
    }
    return mat;
  }

  // Outdoor surfaces beyond the garage roof receive the 30,000-lux indoor-exposed sun directly, which blows PBR
  // ground planes to pure white at garage camera exposure. Converting gw_exterior_* materials to exposure-calibrated
  // MeshBasicMaterial keeps the concrete driveway, muted autumn lawn, asphalt street, and suburban houses natural.
  function convertExteriorMaterial(THREE, mat, hasVertexColors) {
    const name = (mat.name || "").toLowerCase();
    if (name.indexOf("gw_exterior_") !== 0) return mat;
    let tint = 0xb8b6b0;
    if (name.indexOf("driveway") !== -1) tint = 0xb4b0a8;
    else if (name.indexOf("curb") !== -1) tint = 0xa09e98;
    else if (name.indexOf("grass") !== -1) tint = 0xaaaa9e;
    else if (name.indexOf("asphalt") !== -1) tint = 0xb8babf;
    else if (name.indexOf("backdrop") !== -1) tint = 0xc2c6c8;
    const out = new THREE.MeshBasicMaterial({
      name: mat.name,
      map: mat.map || null,
      color: tint,
      vertexColors: !!hasVertexColors,
      fog: false,
    });
    out.userData.act1NoDim = true;
    return out;
  }

  // The path tracer merges every mesh into one buffer and reads vertex colors as RGBA floats; a three-component
  // color attribute (what Draco decodes) comes out black there. Widen it once at load.
  function widenVertexColors(THREE, geometry) {
    const c = geometry.attributes.color;
    if (!c || c.itemSize !== 3) return;
    const dst = new Float32Array(c.count * 4);
    for (let i = 0; i < c.count; i++) {
      dst[i * 4] = c.getX(i);
      dst[i * 4 + 1] = c.getY(i);
      dst[i * 4 + 2] = c.getZ(i);
      dst[i * 4 + 3] = 1.0;
    }
    geometry.setAttribute("color", new THREE.BufferAttribute(dst, 4, false));
  }

  // A click target built from the replaced garage.glb node would still hit where that node was.
  function swapInteractableMesh(it, node) {
    it.mesh = node;
    delete it.hitDistance;
  }

  // Called when a world GLB starts loading. Its superseded garage.glb nodes are removed as soon as garage.glb
  // exists, before game.html merges garage.glb's static meshes and the node names are gone.
  function expect(part) {
    state.expected.add(part);
    removeSuperseded();
  }

  // ctx: { THREE, scene, renderer, interactables }
  function attach(part, gltf, ctx) {
    const THREE = ctx.THREE;
    const root = gltf.scene;
    const maxAniso = ctx.renderer && ctx.renderer.capabilities ? Math.min(16, ctx.renderer.capabilities.getMaxAnisotropy()) : 8;
    const seen = new Set();
    const convertedExt = new Map();
    root.traverse(function (o) {
      if (!o.isMesh) return;
      widenVertexColors(THREE, o.geometry);
      const hasVC = !!(o.geometry && o.geometry.attributes && o.geometry.attributes.color);
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      let helper = false;
      const mapped = mats.map(function (m) {
        if (!m) return m;
        if (!seen.has(m)) {
          seen.add(m);
          prepareMaterial(THREE, m, maxAniso);
        }
        const n = (m.name || "").toLowerCase();
        if (n.indexOf("oil_stain") !== -1 || n.indexOf("window_glass") !== -1 || n.indexOf("night_backdrop") !== -1 || n.indexOf("gw_exterior_") === 0) helper = true;
        if (n.indexOf("gw_exterior_") === 0) {
          let conv = convertedExt.get(m);
          if (!conv) {
            conv = convertExteriorMaterial(THREE, m, hasVC);
            convertedExt.set(m, conv);
          }
          return conv;
        }
        return m;
      });
      o.material = Array.isArray(o.material) ? mapped : mapped[0];
      // The brick relief is too fine for the shadow maps; the plain backing boxes block the light instead.
      const seeThrough = mapped.some(function (m) { return m && m.transparent; });
      const isExterior = o.name.indexOf("garage_exterior_") === 0 || o.name === "garage_driveway";
      o.castShadow = !helper && !seeThrough && !isExterior && !/^garage_wall_(back|left|right|front)$/.test(o.name) && o.name !== "garage_floor";
      o.receiveShadow = !helper || o.name.indexOf("stains") !== -1;
      if (o.name.indexOf("stains") !== -1) o.renderOrder = 1;
    });
    convertedExt.forEach(function (_, orig) { orig.dispose(); });
    // The car's ignition is off in the garage, so its backlit gauges are dark (garage_car.json clusterLight)
    root.traverse(function (o) {
      (Array.isArray(o.material) ? o.material : o.material ? [o.material] : []).forEach(function (m) {
        if (/^gw_int_gauge_(print|needle)$/.test(m.name || "")) m.emissiveIntensity = 0;
      });
    });
    // The car comes with its prop rod both raised and stowed; the garage's hood stands open
    const stowed = root.getObjectByName("hood_prop_rod_stowed");
    if (stowed) stowed.visible = false;
    ctx.scene.add(root);
    state.parts[part] = root;
    expect(part);
    if (ctx.interactables) {
      ctx.interactables.forEach(function (it) {
        const nodeName = INTERACTABLE_NODES[it.id];
        const node = nodeName ? root.getObjectByName(nodeName) : null;
        if (node) swapInteractableMesh(it, node);
      });
    }
    return root;
  }

  // Called by the garage.glb loader once its scene exists, whichever GLB arrives first.
  function registerGarageRoot(root, interactables) {
    state.garageRoot = root;
    applyLayout(root);
    removeSuperseded();
    if (interactables) {
      Object.keys(state.parts).forEach(function (part) {
        interactables.forEach(function (it) {
          const nodeName = INTERACTABLE_NODES[it.id];
          const node = nodeName ? state.parts[part].getObjectByName(nodeName) : null;
          if (node) swapInteractableMesh(it, node);
        });
      });
    }
  }

  const api = {
    SUPERSEDES: SUPERSEDES,
    INTERACTABLE_NODES: INTERACTABLE_NODES,
    LAYOUT: LAYOUT,
    BENCH_DX: BENCH_DX,
    moveMatrix: moveMatrix,
    movePoint: movePoint,
    expect: expect,
    attach: attach,
    registerGarageRoot: registerGarageRoot,
    getStatus: function () {
      return { parts: Object.keys(state.parts), removed: state.removed.slice() };
    },
    getPart: function (part) {
      return state.parts[part] || null;
    },
  };

  if (typeof module !== "undefined" && module.exports) module.exports = api;
  global.EPIPHANY_GARAGE_WORLD = api;
})(typeof window !== "undefined" ? window : globalThis);
