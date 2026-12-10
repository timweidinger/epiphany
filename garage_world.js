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
  };

  // garage.glb nodes whose interaction moves to a node of the same name in a world GLB.
  const INTERACTABLE_NODES = { house_door: "prop_house_door" };

  const state = { garageRoot: null, parts: {}, expected: new Set(), removed: [] };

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
    root.traverse(function (o) {
      if (!o.isMesh) return;
      widenVertexColors(THREE, o.geometry);
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      let helper = false;
      mats.forEach(function (m) {
        if (!m) return;
        if (!seen.has(m)) {
          seen.add(m);
          prepareMaterial(THREE, m, maxAniso);
        }
        const n = (m.name || "").toLowerCase();
        if (n.indexOf("oil_stain") !== -1 || n.indexOf("window_glass") !== -1 || n.indexOf("night_backdrop") !== -1) helper = true;
      });
      // The brick relief is too fine for the shadow maps; the plain backing boxes block the light instead.
      o.castShadow = !helper && !/^garage_wall_(back|left|right|front)$/.test(o.name) && o.name !== "garage_floor";
      o.receiveShadow = !helper || o.name.indexOf("stains") !== -1;
      if (o.name.indexOf("stains") !== -1) o.renderOrder = 1;
    });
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
