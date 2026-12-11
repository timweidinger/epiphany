// Epiphany Dedicated Runtime Performance Engine (Round 15)
// Static geometry batching, material deduplication, static matrix freezing,
// shadow-map update scheduling, adaptive frame-time/DPR governor, and shared
// CPU-side GLB/Draco/procedural-bitmap preload caching with exact +0/+0 GPU teardown.
(function (root, factory) {
  const api = factory(root);
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
  if (root) {
    root.EPIPHANY_PERF = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : window, function (root) {
  "use strict";

  const PERF_VERSION = "16.0.0";

  // Global live telemetry registry exposed via window.__epiphanyPerfStats()
  const telemetryRegistry = {
    version: PERF_VERSION,
    activeScene: "garage",
    renderer: null,
    governor: null,
    shadowScheduler: null,
    mergeStatsByScene: Object.create(null),
    instanceStatsByScene: Object.create(null),
    freezeStatsByScene: Object.create(null),
    dedupStatsByScene: Object.create(null),
    preloadCache: null
  };

  function getGlobalPerfStats() {
    const r = telemetryRegistry.renderer;
    const gov = telemetryRegistry.governor;
    const sh = telemetryRegistry.shadowScheduler;
    const cache = telemetryRegistry.preloadCache;
    return {
      version: PERF_VERSION,
      activeScene: telemetryRegistry.activeScene,
      governor: gov && typeof gov.getStats === "function" ? gov.getStats() : null,
      shadowScheduler: sh && typeof sh.getStats === "function" ? sh.getStats() : null,
      staticMerges: telemetryRegistry.mergeStatsByScene,
      instancedBatches: telemetryRegistry.instanceStatsByScene,
      frozenMatrices: telemetryRegistry.freezeStatsByScene,
      materialDedup: telemetryRegistry.dedupStatsByScene,
      assetCache: cache && typeof cache.getStats === "function" ? cache.getStats() : null,
      rendererInfo: r && r.info ? {
        drawCalls: r.info.render ? r.info.render.calls : 0,
        triangles: r.info.render ? r.info.render.triangles : 0,
        programs: r.info.programs ? r.info.programs.length : 0,
        geometries: r.info.memory ? r.info.memory.geometries : 0,
        textures: r.info.memory ? r.info.memory.textures : 0
      } : null
    };
  }

  if (root) {
    root.__epiphanyPerfStats = getGlobalPerfStats;
  }

  function registerActiveScene(sceneName, opts) {
    const o = opts || {};
    telemetryRegistry.activeScene = sceneName || "unknown";
    if (o.renderer) telemetryRegistry.renderer = o.renderer;
    if ("governor" in o) telemetryRegistry.governor = o.governor;
    if ("shadowScheduler" in o) telemetryRegistry.shadowScheduler = o.shadowScheduler;
  }

  // ===================== 1. Material Deduplicator =====================
  function buildMaterialSignature(mat) {
    if (!mat || Array.isArray(mat)) return null;
    if (mat.isShaderMaterial || mat.isRawShaderMaterial || mat.onBeforeCompile && mat.onBeforeCompile.toString().length > 48) {
      return null;
    }
    const type = mat.type || "Material";
    if (type !== "MeshStandardMaterial" && type !== "MeshPhysicalMaterial" && type !== "MeshBasicMaterial" && type !== "MeshLambertMaterial") {
      return null;
    }
    const parts = [
      type,
      mat.color && typeof mat.color.getHex === "function" ? mat.color.getHex() : -1,
      mat.emissive && typeof mat.emissive.getHex === "function" ? mat.emissive.getHex() : -1,
      mat.emissiveIntensity != null ? Number(mat.emissiveIntensity.toFixed(4)) : 1,
      mat.roughness != null ? Number(mat.roughness.toFixed(4)) : -1,
      mat.metalness != null ? Number(mat.metalness.toFixed(4)) : -1,
      mat.opacity != null ? Number(mat.opacity.toFixed(4)) : 1,
      mat.transparent ? 1 : 0,
      mat.alphaTest != null ? Number(mat.alphaTest.toFixed(4)) : 0,
      mat.side != null ? mat.side : 0,
      mat.depthWrite === false ? 0 : 1,
      mat.depthTest === false ? 0 : 1,
      mat.blending != null ? mat.blending : 1,
      mat.vertexColors ? 1 : 0,
      mat.flatShading ? 1 : 0,
      mat.wireframe ? 1 : 0,
      mat.polygonOffset ? 1 : 0,
      mat.envMapIntensity != null ? Number(mat.envMapIntensity.toFixed(3)) : 1,
      mat.map ? mat.map.uuid : "",
      mat.normalMap ? mat.normalMap.uuid : "",
      mat.normalScale ? (Number(mat.normalScale.x.toFixed(3)) + "," + Number(mat.normalScale.y.toFixed(3))) : "",
      mat.roughnessMap ? mat.roughnessMap.uuid : "",
      mat.metalnessMap ? mat.metalnessMap.uuid : "",
      mat.aoMap ? mat.aoMap.uuid : "",
      mat.aoMapIntensity != null ? Number(mat.aoMapIntensity.toFixed(3)) : 1,
      mat.bumpMap ? mat.bumpMap.uuid : "",
      mat.bumpScale != null ? Number(mat.bumpScale.toFixed(4)) : 0,
      mat.emissiveMap ? mat.emissiveMap.uuid : "",
      mat.alphaMap ? mat.alphaMap.uuid : ""
    ];
    if (type === "MeshPhysicalMaterial") {
      parts.push(
        mat.clearcoat != null ? Number(mat.clearcoat.toFixed(3)) : 0,
        mat.clearcoatRoughness != null ? Number(mat.clearcoatRoughness.toFixed(3)) : 0,
        mat.sheen != null ? Number(mat.sheen.toFixed(3)) : 0,
        mat.sheenRoughness != null ? Number(mat.sheenRoughness.toFixed(3)) : 1,
        mat.sheenColor && typeof mat.sheenColor.getHex === "function" ? mat.sheenColor.getHex() : -1,
        mat.transmission != null ? Number(mat.transmission.toFixed(3)) : 0,
        mat.ior != null ? Number(mat.ior.toFixed(3)) : 1.5,
        mat.thickness != null ? Number(mat.thickness.toFixed(3)) : 0,
        mat.specularIntensity != null ? Number(mat.specularIntensity.toFixed(3)) : 1
      );
    }
    return parts.join("|");
  }

  function deduplicateSceneMaterials(rootObj, opts) {
    const o = opts || {};
    const excludeSet = o.exclude instanceof Set ? o.exclude : (Array.isArray(o.exclude) ? new Set(o.exclude) : null);
    const shouldExclude = typeof o.shouldExclude === "function" ? o.shouldExclude : null;
    const canonicalBySig = new Map();
    const replacedMats = new Set();
    let inspected = 0;
    let reassigned = 0;

    function walk(node) {
      if (!node) return;
      if (excludeSet && excludeSet.has(node)) return;
      if (shouldExclude && shouldExclude(node)) return;
      if (node.userData && (node.userData.dynamic || node.userData.noMerge)) return;
      if (node.isMesh && !node.isSkinnedMesh && node.material && !Array.isArray(node.material)) {
        inspected++;
        const sig = buildMaterialSignature(node.material);
        if (sig) {
          const existing = canonicalBySig.get(sig);
          if (!existing) {
            canonicalBySig.set(sig, node.material);
          } else if (existing !== node.material) {
            replacedMats.add(node.material);
            node.material = existing;
            reassigned++;
          }
        }
      }
      const children = node.children;
      if (children) {
        for (let i = 0; i < children.length; i++) walk(children[i]);
      }
    }

    walk(rootObj);
    const result = {
      inspected: inspected,
      uniqueMaterials: canonicalBySig.size,
      reassignedMeshes: reassigned,
      duplicatesCollapsed: replacedMats.size,
      replacedMaterials: Array.from(replacedMats)
    };
    if (o.sceneName) {
      telemetryRegistry.dedupStatsByScene[o.sceneName] = {
        inspected: result.inspected,
        uniqueMaterials: result.uniqueMaterials,
        reassignedMeshes: result.reassignedMeshes,
        duplicatesCollapsed: result.duplicatesCollapsed
      };
    }
    return result;
  }

  // ===================== 2. Static Geometry Merger =====================
  function fallbackMergeGeometries(THREE, geometries) {
    if (!geometries || geometries.length === 0) return null;
    const first = geometries[0];
    const attrNames = Object.keys(first.attributes || {});
    if (attrNames.length === 0) return null;

    let totalVerts = 0;
    let totalIndices = 0;
    const allIndexed = geometries.every(function (g) { return !!g.index; });
    for (let i = 0; i < geometries.length; i++) {
      const pos = geometries[i].attributes.position;
      if (!pos) return null;
      totalVerts += pos.count;
      if (allIndexed) totalIndices += geometries[i].index.count;
    }

    const merged = new THREE.BufferGeometry();
    for (let a = 0; a < attrNames.length; a++) {
      const name = attrNames[a];
      const refAttr = first.attributes[name];
      const itemSize = refAttr.itemSize;
      const TypedArr = refAttr.array.constructor;
      const outArr = new TypedArr(totalVerts * itemSize);
      let offset = 0;
      for (let i = 0; i < geometries.length; i++) {
        const attr = geometries[i].attributes[name];
        if (!attr || attr.itemSize !== itemSize) return null;
        outArr.set(attr.array, offset);
        offset += attr.array.length;
      }
      merged.setAttribute(name, new THREE.BufferAttribute(outArr, itemSize, !!refAttr.normalized));
    }

    if (allIndexed) {
      const IndexArr = totalVerts > 65535 ? Uint32Array : Uint16Array;
      const outIdx = new IndexArr(totalIndices);
      let idxOffset = 0;
      let vertOffset = 0;
      for (let i = 0; i < geometries.length; i++) {
        const idx = geometries[i].index;
        const arr = idx.array;
        for (let k = 0; k < arr.length; k++) {
          outIdx[idxOffset++] = arr[k] + vertOffset;
        }
        vertOffset += geometries[i].attributes.position.count;
      }
      merged.setIndex(new THREE.BufferAttribute(outIdx, 1));
    }
    return merged;
  }

  function getAttrSignature(geo) {
    if (!geo || !geo.attributes) return "";
    const keys = Object.keys(geo.attributes).sort();
    const parts = [];
    for (let i = 0; i < keys.length; i++) {
      const k = keys[i];
      const attr = geo.attributes[k];
      if (!attr) continue;
      parts.push(k + ":" + attr.itemSize + ":" + (attr.normalized ? 1 : 0));
    }
    return parts.join(",");
  }

  function isMergeEligibleMesh(obj, excludeSet, shouldExclude) {
    if (!obj || !obj.isMesh) return false;
    if (obj.isSkinnedMesh || obj.isInstancedMesh || obj.isLine || obj.isPoints || obj.isSprite) return false;
    if (!obj.visible) return false;
    if (excludeSet && excludeSet.has(obj)) return false;
    if (shouldExclude && shouldExclude(obj)) return false;
    if (obj.userData && (obj.userData.dynamic || obj.userData.noMerge || obj.userData.candidateId || obj.userData.machineId)) {
      return false;
    }
    if (!obj.geometry || !obj.geometry.attributes || !obj.geometry.attributes.position) return false;
    if (obj.geometry.morphAttributes && Object.keys(obj.geometry.morphAttributes).length > 0) return false;
    if (obj.geometry.attributes.skinIndex || obj.geometry.attributes.skinWeight) return false;
    if (!obj.material || Array.isArray(obj.material)) return false;
    if (obj.material.isShaderMaterial || obj.material.isRawShaderMaterial) return false;
    return true;
  }

  // Raster-only helpers the path tracer hides by object or parent name (contact AO decals, floor oil stains).
  // A batch must keep that name, and must never mix helper and non-helper meshes.
  function getRasterHelperTag(node) {
    const nm = node && node.name ? String(node.name).toLowerCase() : "";
    if (nm === "floor_oil_stains") return "floor_oil_stains";
    if (nm.indexOf("contact_ao") !== -1) return node.name;
    const pn = node && node.parent && node.parent.name ? String(node.parent.name).toLowerCase() : "";
    if (pn.indexOf("contact_ao") !== -1) return node.parent.name;
    return "";
  }

  // Mirrors isNonDepthOccluder() in epiphany_lookdev.js: true when the depth pre-pass draws a mesh with this material.
  function isDepthOccluderMaterial(mat) {
    if (!mat || Array.isArray(mat) || mat.visible === false) return false;
    if (typeof mat.transmission === "number" && mat.transmission > 0) return true;
    return !(mat.depthWrite === false || (mat.transparent === true && mat.opacity < 0.82));
  }

  // Detaches a batched source mesh. Its children stay in the scene at the same world transform.
  function detachBatchedSource(node) {
    const parent = node.parent;
    if (!parent) return;
    const kids = node.children;
    if (kids && kids.length > 0) {
      const list = kids.slice();
      for (let i = 0; i < list.length; i++) {
        if (typeof parent.attach === "function") parent.attach(list[i]);
        else parent.add(list[i]);
      }
    }
    parent.remove(node);
  }

  // Builds one position-only indexed geometry from many meshes: the cheapest possible depth-only stand-in.
  // entries: [{ geometry, elements }] where elements is the 16-float matrix that maps the mesh into proxy space.
  function buildDepthProxyGeometry(THREE, entries) {
    let totalVerts = 0;
    let totalIdx = 0;
    for (let i = 0; i < entries.length; i++) {
      const g = entries[i].geometry;
      const pc = g.attributes.position.count;
      totalVerts += pc;
      totalIdx += g.index ? g.index.count : pc;
    }
    if (totalVerts === 0 || totalIdx === 0) return null;
    const pos = new Float32Array(totalVerts * 3);
    const idx = totalVerts > 65535 ? new Uint32Array(totalIdx) : new Uint16Array(totalIdx);
    let vOff = 0;
    let iOff = 0;
    for (let i = 0; i < entries.length; i++) {
      const g = entries[i].geometry;
      const e = entries[i].elements;
      const pa = g.attributes.position;
      const pc = pa.count;
      const hasGetters = typeof pa.getX === "function";
      const src = pa.array;
      for (let v = 0; v < pc; v++) {
        const x = hasGetters ? pa.getX(v) : src[v * 3];
        const y = hasGetters ? pa.getY(v) : src[v * 3 + 1];
        const z = hasGetters ? pa.getZ(v) : src[v * 3 + 2];
        const o3 = (vOff + v) * 3;
        pos[o3] = e[0] * x + e[4] * y + e[8] * z + e[12];
        pos[o3 + 1] = e[1] * x + e[5] * y + e[9] * z + e[13];
        pos[o3 + 2] = e[2] * x + e[6] * y + e[10] * z + e[14];
      }
      if (g.index) {
        const ia = g.index.array;
        const ic = g.index.count;
        for (let k = 0; k < ic; k++) idx[iOff + k] = ia[k] + vOff;
        iOff += ic;
      } else {
        for (let k = 0; k < pc; k++) idx[iOff + k] = vOff + k;
        iOff += pc;
      }
      vOff += pc;
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    geo.setIndex(new THREE.BufferAttribute(idx, 1));
    if (typeof geo.computeBoundingBox === "function") geo.computeBoundingBox();
    if (typeof geo.computeBoundingSphere === "function") geo.computeBoundingSphere();
    return geo;
  }

  // Materials for shadow-casting depth proxies, keyed by the face side of the meshes they replace.
  // They rasterize nothing in color passes: no color write, no depth write, and a depth test that never passes.
  function createShadowProxyMaterials(THREE) {
    const out = {};
    const sides = [THREE.FrontSide, THREE.BackSide, THREE.DoubleSide];
    for (let i = 0; i < sides.length; i++) {
      const m = new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false, side: sides[i] });
      m.depthFunc = THREE.NeverDepth;
      m.name = "perf_shadow_depth_proxy";
      out[sides[i]] = m;
    }
    return out;
  }

  // Removes childless plain groups left behind by merging or instancing so per-frame traversals stay short.
  function pruneEmptyNodes(rootObj) {
    let pruned = 0;
    function walk(node) {
      const children = node.children;
      if (children && children.length > 0) {
        for (let i = children.length - 1; i >= 0; i--) walk(children[i]);
      }
      if (node === rootObj || !node.parent) return;
      if (node.children && node.children.length > 0) return;
      if (node.isMesh || node.isLight || node.isCamera || node.isBone || node.isLine || node.isPoints || node.isSprite) return;
      if (node.userData && (node.userData.dynamic || node.userData.noMerge || node.userData.keep)) return;
      node.parent.remove(node);
      pruned++;
    }
    if (rootObj) walk(rootObj);
    return pruned;
  }

  function mergeStaticSceneGroups(rootObj, opts) {
    const o = opts || {};
    const THREE = o.THREE || (root && root.THREE);
    if (!rootObj || !THREE) {
      return { beforeMeshes: 0, afterMeshes: 0, mergedMeshesCount: 0, createdMergedDrawCalls: 0, drawCallsSaved: 0, skippedCount: 0 };
    }

    const excludeSet = o.exclude instanceof Set ? o.exclude : (Array.isArray(o.exclude) ? new Set(o.exclude) : null);
    const shouldExclude = typeof o.shouldExclude === "function" ? o.shouldExclude : null;
    const trackGeo = typeof o.trackGeo === "function" ? o.trackGeo : null;
    const minBucketSize = typeof o.minBucketSize === "number" ? Math.max(2, o.minBucketSize) : 2;
    const maxVerticesPerBatch = typeof o.maxVerticesPerBatch === "number" ? o.maxVerticesPerBatch : 65000;
    const keepNames = !!o.keepNames;
    // Optional depth proxy: one position-only mesh that stands in for every opaque mesh under rootObj during the
    // depth pre-pass. The proxy is flagged userData.depthProxy and stays hidden; covered meshes get hasDepthProxy.
    // With shadowProxyMaterials ({ 0: front, 1: back, 2: double } keyed by material.side) the proxies also cast the
    // shadows of the meshes they cover: one proxy per shadow flag and face side, visible but drawing nothing in
    // color passes, so a shadow-map refresh costs a few draw calls instead of one per mesh.
    const shadowProxyMaterials = o.shadowProxyMaterials || null;
    const depthProxyMaterial = o.depthProxyMaterial || null;
    const proxyGroups = new Map();
    let proxyMeshCount = 0;

    if (typeof rootObj.updateMatrixWorld === "function") {
      rootObj.updateMatrixWorld(true);
    }

    const invRootMat = new THREE.Matrix4();
    if (rootObj.matrixWorld && typeof invRootMat.copy === "function") {
      invRootMat.copy(rootObj.matrixWorld).invert();
    }
    const relMat = new THREE.Matrix4();

    const buckets = new Map();
    let totalMeshesBefore = 0;
    let skippedCount = 0;

    function collect(node) {
      if (!node) return;
      const isRoot = node === rootObj;
      if (!isRoot) {
        // The root may itself be a dynamic pivot: its rigid body is everything below it up to the next dynamic node
        if (excludeSet && excludeSet.has(node)) return;
        if (shouldExclude && shouldExclude(node)) return;
        if (node.userData && (node.userData.dynamic || node.userData.noMerge)) return;
        if (!node.visible) return;
      }

      if (node.isMesh && !isRoot) {
        totalMeshesBefore++;
        if (!isMergeEligibleMesh(node, excludeSet, shouldExclude)) {
          skippedCount++;
        } else {
          // Skip negative-determinant mirrored meshes so triangle winding is never inverted
          relMat.multiplyMatrices(invRootMat, node.matrixWorld);
          if (relMat.determinant() <= 1e-8) {
            skippedCount++;
          } else {
            const matKey = node.material.uuid || String(node.material.id || "mat");
            const attrSig = getAttrSignature(node.geometry);
            const ptFlag = (node.userData && node.userData.ptIgnore) ? 1 : 0;
            const layerMask = node.layers ? node.layers.mask : 1;
            const nm = node.material;
            let inProxy = (!!depthProxyMaterial || !!shadowProxyMaterials) && isDepthOccluderMaterial(nm) &&
              !(node.children && node.children.length > 0);
            if (inProxy && shadowProxyMaterials) {
              // Alpha-tested and see-through casters need their own shadow material: they stay as they are
              inProxy = nm.transparent !== true && !(nm.alphaTest > 0) && !(nm.transmission > 0) &&
                !nm.alphaMap && !!shadowProxyMaterials[nm.side || 0];
            }
            if (inProxy) {
              const groupKey = shadowProxyMaterials ? ((node.castShadow ? 1 : 0) + ":" + (nm.side || 0)) : "depth";
              let grp = proxyGroups.get(groupKey);
              if (!grp) {
                grp = { castShadow: !!node.castShadow, side: nm.side || 0, entries: [], meshes: [] };
                proxyGroups.set(groupKey, grp);
              }
              grp.entries.push({ geometry: node.geometry, elements: Array.prototype.slice.call(relMat.elements) });
              grp.meshes.push(node);
              proxyMeshCount++;
            }
            const key = matKey + "|" + (node.castShadow ? 1 : 0) + "|" + (node.receiveShadow ? 1 : 0) +
              "|" + (node.renderOrder || 0) + "|" + (node.frustumCulled === false ? 0 : 1) +
              "|" + ptFlag + "|" + layerMask + "|" + attrSig + "|" + getRasterHelperTag(node) + "|" + (inProxy ? 1 : 0);
            let list = buckets.get(key);
            if (!list) {
              list = [];
              buckets.set(key, list);
            }
            list.push(node);
          }
        }
      }

      const children = node.children;
      if (children) {
        for (let i = 0; i < children.length; i++) {
          collect(children[i]);
        }
      }
    }

    collect(rootObj);

    const proxyMeshes = [];
    if (proxyMeshCount >= 2) {
      proxyGroups.forEach(function (grp) {
        const proxyGeo = buildDepthProxyGeometry(THREE, grp.entries);
        if (!proxyGeo) return;
        if (trackGeo) trackGeo(proxyGeo);
        const proxyMat = shadowProxyMaterials ? shadowProxyMaterials[grp.side] : depthProxyMaterial;
        const proxy = new THREE.Mesh(proxyGeo, proxyMat);
        proxy.name = "depth_proxy";
        // A shadow-casting proxy must stay visible for the shadow pass. Its material writes neither color nor depth.
        proxy.visible = !!shadowProxyMaterials;
        proxy.castShadow = !!shadowProxyMaterials && grp.castShadow;
        proxy.receiveShadow = false;
        proxy.matrixAutoUpdate = false;
        proxy.userData.depthProxy = true;
        proxy.userData.ptIgnore = true;
        for (let i = 0; i < grp.meshes.length; i++) {
          grp.meshes[i].userData.hasDepthProxy = true;
          if (shadowProxyMaterials) grp.meshes[i].castShadow = false;
        }
        proxyMeshes.push(proxy);
      });
    }

    const mergeFn = typeof THREE.mergeGeometries === "function"
      ? function (geos) { return THREE.mergeGeometries(geos, false); }
      : function (geos) { return fallbackMergeGeometries(THREE, geos); };

    let mergedMeshesCount = 0;
    let createdMergedDrawCalls = 0;

    buckets.forEach(function (meshList) {
      if (meshList.length < minBucketSize) return;

      // Split very large buckets into vertex-bounded chunks for clean frustum culling & 16-bit indices
      let startIdx = 0;
      while (startIdx < meshList.length) {
        let endIdx = startIdx;
        let vertAcc = 0;
        while (endIdx < meshList.length) {
          const vCount = meshList[endIdx].geometry.attributes.position.count;
          if (endIdx > startIdx && vertAcc + vCount > maxVerticesPerBatch) break;
          vertAcc += vCount;
          endIdx++;
        }
        const chunkLen = endIdx - startIdx;
        if (chunkLen < minBucketSize) {
          startIdx = endIdx;
          continue;
        }

        let anyIndexed = false;
        let anyNonIndexed = false;
        for (let i = startIdx; i < endIdx; i++) {
          if (meshList[i].geometry.index) anyIndexed = true;
          else anyNonIndexed = true;
        }
        const forceNonIndexed = anyIndexed && anyNonIndexed;

        const preparedGeos = [];
        let prepFailed = false;
        for (let i = startIdx; i < endIdx; i++) {
          const m = meshList[i];
          let g = m.geometry.clone();
          if (forceNonIndexed && g.index && typeof g.toNonIndexed === "function") {
            const nonIdx = g.toNonIndexed();
            g.dispose();
            g = nonIdx;
          }
          relMat.multiplyMatrices(invRootMat, m.matrixWorld);
          g.applyMatrix4(relMat);
          preparedGeos.push(g);
        }

        let mergedGeo = null;
        if (!prepFailed && preparedGeos.length >= minBucketSize) {
          try {
            mergedGeo = mergeFn(preparedGeos);
          } catch (_) {
            mergedGeo = null;
          }
        }

        // Always dispose temporary cloned geometries immediately so zero GPU/CPU buffers leak
        for (let i = 0; i < preparedGeos.length; i++) {
          preparedGeos[i].dispose();
        }

        if (mergedGeo) {
          if (typeof mergedGeo.computeBoundingBox === "function") mergedGeo.computeBoundingBox();
          if (typeof mergedGeo.computeBoundingSphere === "function") mergedGeo.computeBoundingSphere();
          if (trackGeo) trackGeo(mergedGeo);

          const refMesh = meshList[startIdx];
          const mergedMesh = new THREE.Mesh(mergedGeo, refMesh.material);
          const helperTag = getRasterHelperTag(refMesh);
          mergedMesh.name = helperTag || (keepNames && refMesh.name ? refMesh.name : "static_batch_" + (refMesh.material.name || "mat"));
          mergedMesh.castShadow = !!refMesh.castShadow;
          mergedMesh.receiveShadow = !!refMesh.receiveShadow;
          mergedMesh.renderOrder = refMesh.renderOrder || 0;
          mergedMesh.frustumCulled = refMesh.frustumCulled !== false;
          if (refMesh.layers && mergedMesh.layers) mergedMesh.layers.mask = refMesh.layers.mask;
          mergedMesh.userData.__mergedStatic = true;
          mergedMesh.userData.__mergedCount = chunkLen;
          if (refMesh.userData && refMesh.userData.ptIgnore) {
            mergedMesh.userData.ptIgnore = true;
          }
          if (refMesh.userData && refMesh.userData.hasDepthProxy) {
            mergedMesh.userData.hasDepthProxy = true;
          }
          mergedMesh.matrixAutoUpdate = false;
          if (typeof mergedMesh.updateMatrix === "function") mergedMesh.updateMatrix();

          for (let i = startIdx; i < endIdx; i++) {
            detachBatchedSource(meshList[i]);
          }
          rootObj.add(mergedMesh);
          mergedMeshesCount += chunkLen;
          createdMergedDrawCalls += 1;
        }
        startIdx = endIdx;
      }
    });

    for (let i = 0; i < proxyMeshes.length; i++) rootObj.add(proxyMeshes[i]);
    const prunedNodes = o.pruneEmpty ? pruneEmptyNodes(rootObj) : 0;

    if (typeof rootObj.updateMatrixWorld === "function") {
      rootObj.updateMatrixWorld(true);
    }

    const drawCallsSaved = Math.max(0, mergedMeshesCount - createdMergedDrawCalls);
    const stats = {
      beforeMeshes: totalMeshesBefore,
      afterMeshes: Math.max(0, totalMeshesBefore - drawCallsSaved),
      mergedMeshesCount: mergedMeshesCount,
      createdMergedDrawCalls: createdMergedDrawCalls,
      drawCallsSaved: drawCallsSaved,
      skippedCount: skippedCount,
      prunedNodes: prunedNodes,
      depthProxyMeshes: proxyMeshes.length > 0 ? proxyMeshCount : 0
    };

    if (o.sceneName) {
      const prev = telemetryRegistry.mergeStatsByScene[o.sceneName];
      if (prev && o.accumulate) {
        telemetryRegistry.mergeStatsByScene[o.sceneName] = {
          beforeMeshes: prev.beforeMeshes + stats.beforeMeshes,
          afterMeshes: prev.afterMeshes + stats.afterMeshes,
          mergedMeshesCount: prev.mergedMeshesCount + stats.mergedMeshesCount,
          createdMergedDrawCalls: prev.createdMergedDrawCalls + stats.createdMergedDrawCalls,
          drawCallsSaved: prev.drawCallsSaved + stats.drawCallsSaved,
          skippedCount: prev.skippedCount + stats.skippedCount,
          prunedNodes: (prev.prunedNodes || 0) + stats.prunedNodes,
          depthProxyMeshes: (prev.depthProxyMeshes || 0) + stats.depthProxyMeshes
        };
      } else {
        telemetryRegistry.mergeStatsByScene[o.sceneName] = stats;
      }
    }
    return stats;
  }

  // ===================== 2b. Rigid-Body Merger For Animated Templates =====================
  // Merges every rigid body of a template on its own: the root, then each pivot flagged userData.dynamic.
  // A pivot's body is its descendants up to the next dynamic pivot, so animation still moves each body as one piece.
  function mergeRigidBodies(rootObj, opts) {
    const o = opts || {};
    const total = { rigidBodies: 0, mergedMeshesCount: 0, createdMergedDrawCalls: 0, drawCallsSaved: 0, prunedNodes: 0 };
    if (!rootObj) return total;
    const bodies = [];
    (function find(node) {
      if (node !== rootObj && node.userData) {
        if (node.userData.noMerge) return;
        if (node.userData.dynamic) bodies.push(node);
      }
      const children = node.children;
      if (children) {
        for (let i = 0; i < children.length; i++) find(children[i]);
      }
    })(rootObj);
    bodies.push(rootObj);
    for (let i = 0; i < bodies.length; i++) {
      const res = mergeStaticSceneGroups(bodies[i], {
        THREE: o.THREE,
        trackGeo: o.trackGeo,
        shouldExclude: o.shouldExclude,
        minBucketSize: o.minBucketSize,
        maxVerticesPerBatch: typeof o.maxVerticesPerBatch === "number" ? o.maxVerticesPerBatch : 1000000,
        depthProxyMaterial: o.depthProxyMaterial,
        keepNames: true
      });
      total.rigidBodies++;
      total.mergedMeshesCount += res.mergedMeshesCount;
      total.createdMergedDrawCalls += res.createdMergedDrawCalls;
      total.drawCallsSaved += res.drawCallsSaved;
    }
    total.prunedNodes = pruneEmptyNodes(rootObj);
    return total;
  }

  // ===================== 2c. Automatic GPU Instancing Of Repeated Meshes =====================
  function defaultInstancingMaterialFilter(mat) {
    if (!mat || mat.visible === false) return false;
    if (mat.isShaderMaterial || mat.isRawShaderMaterial) return false;
    if (mat.transparent === true) return false;
    if (typeof mat.transmission === "number" && mat.transmission > 0) return false;
    return true;
  }

  function isIdentityMatrix(m) {
    const e = m && m.elements;
    if (!e) return false;
    for (let k = 0; k < 16; k++) {
      if (Math.abs(e[k] - (k % 5 === 0 ? 1 : 0)) > 1e-9) return false;
    }
    return true;
  }

  // Replaces meshes that share one geometry and one material with a single InstancedMesh per pair.
  // Static sources are written once. Sources under a userData.dynamic node stay in the graph as invisible
  // transform sources, and sync() copies their world matrices into the instance buffer every frame.
  // Subtrees flagged userData.noBatch are left alone.
  function instanceRepeatedMeshes(rootObj, opts) {
    const o = opts || {};
    const THREE = o.THREE || (root && root.THREE);
    const stats = { sourceMeshes: 0, instancedBatches: 0, dynamicBatches: 0, dynamicSources: 0, drawCallsSaved: 0, skippedCount: 0, prunedNodes: 0 };
    const batches = [];
    const dynamicBatches = [];
    let hiddenMat = null;
    let disposed = false;
    let rootIsIdentity = true;
    let invRootMat = null;
    let relMat = null;

    function sync() {
      if (disposed) return;
      for (let b = 0; b < dynamicBatches.length; b++) {
        const rec = dynamicBatches[b];
        const arr = rec.mesh.instanceMatrix.array;
        const sources = rec.sources;
        let changed = false;
        for (let i = 0; i < sources.length; i++) {
          const src = sources[i];
          let shown = true;
          let p = src;
          while (p !== rootObj) {
            if (!p || p.visible === false) { shown = false; break; }
            p = p.parent;
          }
          const off = i * 16;
          if (!shown) {
            // Zero scale collapses the instance to a degenerate point: nothing is rasterized
            if (arr[off] !== 0 || arr[off + 5] !== 0 || arr[off + 10] !== 0) {
              for (let k = 0; k < 16; k++) arr[off + k] = 0;
              arr[off + 15] = 1;
              changed = true;
            }
            continue;
          }
          let e = src.matrixWorld.elements;
          if (!rootIsIdentity) {
            relMat.multiplyMatrices(invRootMat, src.matrixWorld);
            e = relMat.elements;
          }
          for (let k = 0; k < 16; k++) {
            const v = e[k];
            // The buffer is Float32: compare after rounding so a resting pivot never reads as moved
            if (arr[off + k] !== Math.fround(v)) {
              arr[off + k] = v;
              changed = true;
            }
          }
        }
        // Idle machines keep their pose: skip the GPU upload for batches where nothing moved
        if (changed) rec.mesh.instanceMatrix.needsUpdate = true;
      }
    }

    function dispose() {
      if (disposed) return;
      disposed = true;
      for (let i = 0; i < batches.length; i++) {
        const im = batches[i];
        if (im.parent) im.parent.remove(im);
        if (typeof im.dispose === "function") im.dispose();
      }
      batches.length = 0;
      dynamicBatches.length = 0;
      if (hiddenMat && typeof hiddenMat.dispose === "function") hiddenMat.dispose();
      hiddenMat = null;
    }

    function finish() {
      if (o.sceneName) {
        const prev = telemetryRegistry.instanceStatsByScene[o.sceneName];
        if (prev && o.accumulate) {
          const sum = {};
          for (const k in stats) sum[k] = (prev[k] || 0) + stats[k];
          telemetryRegistry.instanceStatsByScene[o.sceneName] = sum;
        } else {
          telemetryRegistry.instanceStatsByScene[o.sceneName] = Object.assign({}, stats);
        }
      }
      return { batches: batches, stats: stats, sync: sync, dispose: dispose };
    }

    if (!rootObj || !THREE || !THREE.InstancedMesh) return finish();

    // minCount 1 turns single meshes into one-instance batches too. A material then never alternates between its
    // instanced and plain shader variants, which spares the renderer a program lookup at every switch.
    const minCount = typeof o.minCount === "number" ? Math.max(1, o.minCount) : 2;
    const shouldExclude = typeof o.shouldExclude === "function" ? o.shouldExclude : null;
    const allowMaterial = typeof o.allowMaterial === "function" ? o.allowMaterial : defaultInstancingMaterialFilter;

    if (typeof rootObj.updateMatrixWorld === "function") rootObj.updateMatrixWorld(true);
    invRootMat = new THREE.Matrix4();
    relMat = new THREE.Matrix4();
    if (rootObj.matrixWorld) {
      const re = rootObj.matrixWorld.elements;
      for (let k = 0; k < 16; k++) {
        if (Math.abs(re[k] - (k % 5 === 0 ? 1 : 0)) > 1e-9) { rootIsIdentity = false; break; }
      }
      invRootMat.copy(rootObj.matrixWorld).invert();
    }

    const buckets = new Map();

    function collect(node, underDynamic, shown) {
      if (!node) return;
      const ud = node.userData;
      if (node !== rootObj) {
        if (shouldExclude && shouldExclude(node)) return;
        if (ud && ud.noBatch) return;
      }
      const isDyn = underDynamic || !!(ud && ud.dynamic);
      const isShown = shown && node.visible !== false;
      // Hidden static subtrees (click hitboxes, disabled fallbacks) never render: leave them untouched.
      // Hidden dynamic subtrees may be shown later, so they are batched and sync() tracks their visibility.
      // Depth proxies are hidden by design and are batched like any other mesh.
      const isProxy = !!(ud && ud.depthProxy);
      if (!isShown && !isDyn && !isProxy) return;

      if (node.isMesh && node !== rootObj) {
        const mat = node.material;
        const geo = node.geometry;
        const eligible = !node.isSkinnedMesh && !node.isInstancedMesh && !node.isBatchedMesh &&
          geo && geo.attributes && geo.attributes.position &&
          !(geo.morphAttributes && Object.keys(geo.morphAttributes).length > 0) &&
          mat && !Array.isArray(mat) && allowMaterial(mat, node) &&
          !(ud && (ud.machineId != null || ud.candidateId != null || ud.__instancedBatch));
        if (!eligible) {
          stats.skippedCount++;
        } else {
          relMat.multiplyMatrices(invRootMat, node.matrixWorld);
          if (relMat.determinant() <= 1e-10) {
            // Mirrored transforms would flip triangle winding inside a shared instance buffer
            stats.skippedCount++;
          } else {
            const key = (geo.uuid || geo.id) + "|" + (mat.uuid || mat.id) + "|" + (node.castShadow ? 1 : 0) +
              "|" + (node.receiveShadow ? 1 : 0) + "|" + (node.renderOrder || 0) + "|" + (node.layers ? node.layers.mask : 1) +
              "|" + ((ud && ud.ptIgnore) ? 1 : 0) + "|" + (isDyn ? 1 : 0) + "|" + getRasterHelperTag(node) +
              "|" + (isProxy ? 1 : 0) + "|" + ((ud && ud.hasDepthProxy) ? 1 : 0);
            let bucket = buckets.get(key);
            if (!bucket) {
              bucket = { dynamic: isDyn, list: [] };
              buckets.set(key, bucket);
            }
            bucket.list.push(node);
          }
        }
      }

      const children = node.children;
      if (children) {
        for (let i = 0; i < children.length; i++) collect(children[i], isDyn, isShown);
      }
    }

    collect(rootObj, false, true);

    buckets.forEach(function (bucket) {
      const list = bucket.list;
      const n = list.length;
      if (n < minCount) return;
      const ref = list[0];
      const im = new THREE.InstancedMesh(ref.geometry, ref.material, n);
      im.name = getRasterHelperTag(ref) || ref.name || "instanced_batch";
      im.castShadow = !!ref.castShadow;
      im.receiveShadow = !!ref.receiveShadow;
      im.renderOrder = ref.renderOrder || 0;
      if (ref.layers && im.layers) im.layers.mask = ref.layers.mask;
      im.userData.__instancedBatch = true;
      im.userData.__instancedCount = n;
      if (ref.userData && ref.userData.ptIgnore) im.userData.ptIgnore = true;
      if (ref.userData && ref.userData.hasDepthProxy) im.userData.hasDepthProxy = true;
      if (ref.userData && ref.userData.depthProxy) {
        im.userData.depthProxy = true;
        im.visible = false;
      }
      im.matrixAutoUpdate = false;

      const arr = im.instanceMatrix.array;
      for (let i = 0; i < n; i++) {
        relMat.multiplyMatrices(invRootMat, list[i].matrixWorld);
        const e = relMat.elements;
        const off = i * 16;
        for (let k = 0; k < 16; k++) arr[off + k] = e[k];
      }
      im.instanceMatrix.needsUpdate = true;

      if (bucket.dynamic) {
        // Moving instances invalidate a cached bounding sphere, so these few batches skip frustum culling
        im.frustumCulled = false;
        if (typeof im.instanceMatrix.setUsage === "function" && THREE.DynamicDrawUsage !== undefined) {
          im.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
        }
        stats.dynamicBatches++;
        stats.dynamicSources += n;
      } else {
        im.frustumCulled = true;
      }

      const sources = bucket.dynamic ? new Array(n) : null;
      for (let i = 0; i < n; i++) {
        const src = list[i];
        const hasKids = !!(src.children && src.children.length > 0);
        if (!bucket.dynamic) {
          detachBatchedSource(src);
          continue;
        }
        // A childless source that sits at its parent's origin moves exactly like the parent, so the parent
        // becomes the transform source and the mesh leaves the scene graph.
        if (!hasKids && src.parent && src.parent !== rootObj && src.visible !== false && isIdentityMatrix(src.matrix)) {
          sources[i] = src.parent;
          src.parent.userData.keep = true;
          src.parent.remove(src);
          continue;
        }
        if (!hiddenMat) {
          hiddenMat = new THREE.MeshBasicMaterial();
          hiddenMat.name = "perf_instanced_source_hidden";
          hiddenMat.visible = false;
        }
        src.material = hiddenMat;
        src.castShadow = false;
        // No layer: the renderer skips the mesh before any culling math yet still walks its children
        if (src.layers) src.layers.mask = 0;
        src.userData.__instancedSource = true;
        if (src.userData.depthProxy) {
          src.userData.depthProxy = false;
          src.visible = true;
        }
        sources[i] = src;
      }
      if (bucket.dynamic) dynamicBatches.push({ mesh: im, sources: sources });

      rootObj.add(im);
      batches.push(im);
      stats.sourceMeshes += n;
      stats.instancedBatches++;
      stats.drawCallsSaved += n - 1;
    });

    if (o.pruneEmpty) stats.prunedNodes = pruneEmptyNodes(rootObj);
    if (typeof rootObj.updateMatrixWorld === "function") rootObj.updateMatrixWorld(true);
    return finish();
  }

  // ===================== 2d. State-Sorted Opaque Draw Order =====================
  // three.js orders opaque draws by material id, so neighbors often use different shader programs and every
  // program switch re-uploads camera, fog and light uniforms. This comparator keeps groupOrder and renderOrder,
  // then groups draws by an estimate of the program, then by the textures they bind. Opaque draws are depth
  // tested, so the order changes cost only, not the image.
  function createStateSortedOpaque() {
    const progKeys = new Map();
    const texKeys = new Map();

    function intern(map, key) {
      let v = map.get(key);
      if (v === undefined) {
        v = map.size + 1;
        map.set(key, v);
      }
      return v;
    }

    function refreshKeys(m) {
      const custom = typeof m.customProgramCacheKey === "function" ? m.customProgramCacheKey() : "";
      const progKey = m.type + "|" + custom + "|" +
        (m.map ? 1 : 0) + (m.normalMap ? 1 : 0) + (m.roughnessMap ? 1 : 0) + (m.metalnessMap ? 1 : 0) +
        (m.aoMap ? 1 : 0) + (m.emissiveMap ? 1 : 0) + (m.alphaMap ? 1 : 0) + (m.lightMap ? 1 : 0) +
        (m.bumpMap ? 1 : 0) + (m.envMap ? 1 : 0) + (m.vertexColors ? 1 : 0) + (m.flatShading ? 1 : 0) +
        (m.transparent ? 1 : 0) + (m.alphaTest > 0 ? 1 : 0) + (m.fog === false ? 0 : 1) +
        (m.transmission > 0 ? 1 : 0) + (m.clearcoat > 0 ? 1 : 0) + (m.sheen > 0 ? 1 : 0) +
        (m.iridescence > 0 ? 1 : 0) + (m.anisotropy > 0 ? 1 : 0) + "|" + (m.side || 0);
      const texKey = (m.map ? m.map.id : 0) + "|" + (m.normalMap ? m.normalMap.id : 0) + "|" +
        (m.roughnessMap ? m.roughnessMap.id : 0);
      m.__perfProgKey = intern(progKeys, progKey);
      m.__perfTexKey = intern(texKeys, texKey);
      m.__perfSortVersion = m.version;
    }

    return function stateSortedOpaque(a, b) {
      if (a.groupOrder !== b.groupOrder) return a.groupOrder - b.groupOrder;
      if (a.renderOrder !== b.renderOrder) return a.renderOrder - b.renderOrder;
      const ma = a.material;
      const mb = b.material;
      if (ma !== mb) {
        if (ma.__perfSortVersion !== ma.version) refreshKeys(ma);
        if (mb.__perfSortVersion !== mb.version) refreshKeys(mb);
        if (ma.__perfProgKey !== mb.__perfProgKey) return ma.__perfProgKey - mb.__perfProgKey;
        if (ma.__perfTexKey !== mb.__perfTexKey) return ma.__perfTexKey - mb.__perfTexKey;
        if (ma.id !== mb.id) return ma.id - mb.id;
      }
      if (a.materialVariant !== b.materialVariant) return (a.materialVariant || 0) - (b.materialVariant || 0);
      if (a.z !== b.z) return a.z - b.z;
      return a.id - b.id;
    };
  }

  // Installs the comparator on a renderer and returns a function that restores three.js default ordering.
  function installStateSortedOpaque(renderer) {
    if (!renderer || typeof renderer.setOpaqueSort !== "function") return function () {};
    renderer.setOpaqueSort(createStateSortedOpaque());
    return function restoreDefaultOpaqueSort() {
      renderer.setOpaqueSort(null);
    };
  }

  // ===================== 3. Static Matrix Freezer & Frustum Culling =====================
  function freezeStaticMatrices(rootObj, opts) {
    const o = opts || {};
    if (!rootObj) return { frozenCount: 0, skippedCount: 0 };
    const excludeSet = o.exclude instanceof Set ? o.exclude : (Array.isArray(o.exclude) ? new Set(o.exclude) : null);
    const shouldExclude = typeof o.shouldExclude === "function" ? o.shouldExclude : null;
    const enforceFrustum = o.enforceFrustum !== false;

    let frozenCount = 0;
    let skippedCount = 0;

    function walk(node) {
      if (!node) return;
      if (excludeSet && excludeSet.has(node)) {
        skippedCount++;
        return;
      }
      if (shouldExclude && shouldExclude(node)) {
        skippedCount++;
        return;
      }
      if (node.isSkinnedMesh || node.isBone || node.isCamera || (node.userData && node.userData.dynamic)) {
        skippedCount++;
        return;
      }
      if (node !== rootObj) {
        if (typeof node.updateMatrix === "function") node.updateMatrix();
        node.matrixAutoUpdate = false;
        if (enforceFrustum && node.isMesh && !(node.userData && node.userData.disableFrustumCull)) {
          node.frustumCulled = true;
          if (node.geometry && !node.geometry.boundingSphere && typeof node.geometry.computeBoundingSphere === "function") {
            node.geometry.computeBoundingSphere();
          }
        }
        frozenCount++;
      }
      const children = node.children;
      if (children) {
        for (let i = 0; i < children.length; i++) walk(children[i]);
      }
    }

    walk(rootObj);
    if (typeof rootObj.updateMatrixWorld === "function") {
      rootObj.updateMatrixWorld(true);
    }

    const res = { frozenCount: frozenCount, skippedCount: skippedCount };
    if (o.sceneName) {
      const prev = telemetryRegistry.freezeStatsByScene[o.sceneName];
      if (prev && o.accumulate) {
        telemetryRegistry.freezeStatsByScene[o.sceneName] = {
          frozenCount: prev.frozenCount + res.frozenCount,
          skippedCount: prev.skippedCount + res.skippedCount
        };
      } else {
        telemetryRegistry.freezeStatsByScene[o.sceneName] = res;
      }
    }
    return res;
  }

  // ===================== 4. Smart Shadow-Map Update Scheduler =====================
  function createShadowMapScheduler(renderer, opts) {
    const o = opts || {};
    const interval = Math.max(1, Math.floor(typeof o.interval === "number" ? o.interval : 3));
    const staticOnly = !!o.staticOnly;
    const prevAutoUpdate = renderer && renderer.shadowMap ? renderer.shadowMap.autoUpdate : true;

    let frameCounter = 0;
    let dirty = true;
    let active = true;
    let rendered = 0;
    let skipped = 0;

    if (renderer && renderer.shadowMap) {
      renderer.shadowMap.autoUpdate = false;
      renderer.shadowMap.needsUpdate = true;
    }

    function markDirty() {
      dirty = true;
    }

    function beforeRender(isHighMotion) {
      if (!active || !renderer || !renderer.shadowMap || !renderer.shadowMap.enabled) return false;
      let shouldUpdate = false;
      if (dirty) {
        shouldUpdate = true;
        dirty = false;
        frameCounter = 0;
      } else if (isHighMotion) {
        shouldUpdate = true;
        frameCounter = 0;
      } else if (!staticOnly && (frameCounter % interval === 0)) {
        shouldUpdate = true;
      }
      frameCounter++;
      if (shouldUpdate) {
        renderer.shadowMap.needsUpdate = true;
        rendered++;
      } else {
        renderer.shadowMap.needsUpdate = false;
        skipped++;
      }
      return shouldUpdate;
    }

    function getStats() {
      const total = rendered + skipped;
      return {
        interval: interval,
        staticOnly: staticOnly,
        rendered: rendered,
        skipped: skipped,
        skipRatio: total > 0 ? Math.round((skipped / total) * 1000) / 1000 : 0
      };
    }

    function dispose() {
      if (!active) return;
      active = false;
      if (renderer && renderer.shadowMap) {
        renderer.shadowMap.autoUpdate = prevAutoUpdate;
        renderer.shadowMap.needsUpdate = true;
      }
      if (telemetryRegistry.shadowScheduler === api) {
        telemetryRegistry.shadowScheduler = null;
      }
    }

    const api = {
      markDirty: markDirty,
      beforeRender: beforeRender,
      getStats: getStats,
      dispose: dispose
    };
    return api;
  }

  // ===================== 5. Adaptive Frame-Time & DPR Governor =====================
  function createAdaptivePerfGovernor(opts) {
    const o = opts || {};
    const windowSize = Math.max(16, Math.min(240, o.windowSize || 90));
    const deviceDpr = typeof o.devicePixelRatio === "number"
      ? o.devicePixelRatio
      : (typeof window !== "undefined" && window.devicePixelRatio ? window.devicePixelRatio : 1);
    const maxDpr = Math.min(deviceDpr, typeof o.maxDpr === "number" ? o.maxDpr : 1.5);
    const minDpr = Math.min(maxDpr, typeof o.minDpr === "number" ? o.minDpr : 1.0);
    const downshiftBudgetMs = typeof o.downshiftBudgetMs === "number" ? o.downshiftBudgetMs : 16.0;
    const upshiftBudgetMs = typeof o.upshiftBudgetMs === "number" ? o.upshiftBudgetMs : 11.0;
    const downshiftHoldFrames = typeof o.downshiftHoldFrames === "number" ? o.downshiftHoldFrames : 45;
    const upshiftHoldFrames = typeof o.upshiftHoldFrames === "number" ? o.upshiftHoldFrames : 120;
    const onScaleChange = typeof o.onScaleChange === "function" ? o.onScaleChange : null;

    const workRing = new Float32Array(windowSize);
    const rafRing = new Float32Array(windowSize);
    const scratchSort = new Float32Array(windowSize);
    let writeIdx = 0;
    let sampleCount = 0;
    let totalFrames = 0;
    let currentDpr = maxDpr;
    let overBudgetStreak = 0;
    let underBudgetStreak = 0;
    let scaleChanges = 0;
    let lastP50 = 0;
    let lastP95 = 0;
    let lastP99 = 0;
    let lastAvg = 0;
    let lastFps = 60;

    function recomputePercentiles() {
      const n = sampleCount;
      if (n === 0) return;
      let sumWork = 0;
      let sumRaf = 0;
      for (let i = 0; i < n; i++) {
        const w = workRing[i];
        scratchSort[i] = w;
        sumWork += w;
        sumRaf += rafRing[i];
      }
      // In-place insertion/subarray sort on scratch view (zero allocations)
      const view = scratchSort.subarray(0, n);
      view.sort();
      lastAvg = Math.round((sumWork / n) * 100) / 100;
      lastP50 = Math.round(view[Math.min(n - 1, (n * 0.50) | 0)] * 100) / 100;
      lastP95 = Math.round(view[Math.min(n - 1, (n * 0.95) | 0)] * 100) / 100;
      lastP99 = Math.round(view[Math.min(n - 1, (n * 0.99) | 0)] * 100) / 100;
      const avgRaf = sumRaf / n;
      lastFps = avgRaf > 0.1 ? Math.round((1000 / avgRaf) * 10) / 10 : 60;
    }

    function recordFrame(workMs, rafDtMs) {
      const w = Number.isFinite(workMs) && workMs >= 0 ? workMs : 0;
      const r = Number.isFinite(rafDtMs) && rafDtMs > 0 ? rafDtMs : 16.667;
      workRing[writeIdx] = w;
      rafRing[writeIdx] = r;
      writeIdx = (writeIdx + 1) % windowSize;
      if (sampleCount < windowSize) sampleCount++;
      totalFrames++;

      // Recompute rolling stats every 15 frames (zero per-frame sort cost!)
      if (totalFrames % 15 !== 0) return currentDpr;
      recomputePercentiles();

      if (sampleCount < Math.min(30, windowSize)) return currentDpr;

      if (lastP95 > downshiftBudgetMs) {
        overBudgetStreak += 15;
        underBudgetStreak = 0;
        if (overBudgetStreak >= downshiftHoldFrames && currentDpr > minDpr + 0.01) {
          currentDpr = Math.max(minDpr, Math.round((currentDpr - 0.25) * 100) / 100);
          overBudgetStreak = 0;
          scaleChanges++;
          if (onScaleChange) onScaleChange(currentDpr, getQualityTier());
        }
      } else if (lastP95 < upshiftBudgetMs) {
        underBudgetStreak += 15;
        overBudgetStreak = 0;
        if (underBudgetStreak >= upshiftHoldFrames && currentDpr < maxDpr - 0.01) {
          currentDpr = Math.min(maxDpr, Math.round((currentDpr + 0.25) * 100) / 100);
          underBudgetStreak = 0;
          scaleChanges++;
          if (onScaleChange) onScaleChange(currentDpr, getQualityTier());
        }
      } else {
        overBudgetStreak = Math.max(0, overBudgetStreak - 5);
        underBudgetStreak = Math.max(0, underBudgetStreak - 5);
      }

      return currentDpr;
    }

    function getQualityTier() {
      if (currentDpr >= maxDpr - 0.01) return "ultra";
      if (currentDpr > minDpr + 0.01) return "high";
      return "balanced";
    }

    function getStats() {
      if (sampleCount > 0 && totalFrames % 15 !== 0) {
        recomputePercentiles();
      }
      return {
        frames: totalFrames,
        fps: lastFps,
        workAvgMs: lastAvg,
        workP50Ms: lastP50,
        workP95Ms: lastP95,
        workP99Ms: lastP99,
        dpr: currentDpr,
        maxDpr: maxDpr,
        minDpr: minDpr,
        qualityTier: getQualityTier(),
        scaleChanges: scaleChanges
      };
    }

    function reset() {
      writeIdx = 0;
      sampleCount = 0;
      totalFrames = 0;
      overBudgetStreak = 0;
      underBudgetStreak = 0;
      currentDpr = maxDpr;
      lastP50 = 0;
      lastP95 = 0;
      lastP99 = 0;
      lastAvg = 0;
      lastFps = 60;
    }

    return {
      recordFrame: recordFrame,
      getDpr: function () { return currentDpr; },
      getQualityTier: getQualityTier,
      getStats: getStats,
      reset: reset
    };
  }

  // ===================== 6. Shared Draco + GLB + CPU-Asset Preload Cache =====================
  // Frame-rate governor that steps down a ladder of quality levels (index 0 is best) when frames stay slow, and
  // steps back up slowly. It judges the frame interval, which includes GPU time, not only main-thread work.
  // A step down needs the median of the last 16 intervals above slowMs for dropAfterMs; a step up needs it at or
  // below fastMs for upHoldMs. A step down soon after a step up doubles upHoldMs, so the level settles.
  function createQualityLadderGovernor(opts) {
    const o = opts || {};
    const levels = Array.isArray(o.levels) && o.levels.length ? o.levels : [{}];
    const apply = typeof o.apply === "function" ? o.apply : function () {};
    const slowMs = typeof o.slowMs === "number" ? o.slowMs : 20.5;
    const fastMs = typeof o.fastMs === "number" ? o.fastMs : 17.6;
    const dropAfterMs = typeof o.dropAfterMs === "number" ? o.dropAfterMs : 400;
    const baseUpHoldMs = typeof o.upHoldMs === "number" ? o.upHoldMs : 5000;
    const maxUpHoldMs = typeof o.maxUpHoldMs === "number" ? o.maxUpHoldMs : 60000;
    const ignoreAboveMs = typeof o.ignoreAboveMs === "number" ? o.ignoreAboveMs : 250;
    const ring = new Float32Array(16);
    const sorted = new Float32Array(16);
    let count = 0;
    let idx = 0;
    let level = Math.max(0, Math.min(levels.length - 1, o.startLevel | 0));
    let slowSince = -1;
    let fastSince = -1;
    let lastUpAt = -Infinity;
    let upHoldMs = baseUpHoldMs;
    let median = 0;
    let changes = 0;
    let frames = 0;

    function setLevel(next, nowMs, reason) {
      const n = Math.max(0, Math.min(levels.length - 1, next));
      if (n === level) return false;
      level = n;
      changes++;
      // The new level renders differently, so judge it on its own frames.
      count = 0;
      idx = 0;
      slowSince = -1;
      fastSince = -1;
      apply(levels[level], level, reason || "manual");
      return true;
    }

    function record(intervalMs, nowMs) {
      if (!(intervalMs > 0) || intervalMs > ignoreAboveMs) return level;
      ring[idx] = intervalMs;
      idx = (idx + 1) % ring.length;
      if (count < ring.length) count++;
      frames++;
      if (count < 8 || frames % 6 !== 0) return level;
      for (let i = 0; i < count; i++) sorted[i] = ring[i];
      const view = sorted.subarray(0, count);
      view.sort();
      median = view[count >> 1];
      if (median > slowMs) {
        fastSince = -1;
        if (slowSince < 0) slowSince = nowMs;
        if (nowMs - slowSince >= dropAfterMs && level < levels.length - 1) {
          if (nowMs - lastUpAt < 4000) upHoldMs = Math.min(maxUpHoldMs, upHoldMs * 2);
          setLevel(level + 1, nowMs, "slow");
        }
      } else if (median <= fastMs) {
        slowSince = -1;
        if (fastSince < 0) fastSince = nowMs;
        if (nowMs - fastSince >= upHoldMs && level > 0) {
          lastUpAt = nowMs;
          setLevel(level - 1, nowMs, "fast");
        }
      } else {
        slowSince = -1;
        fastSince = -1;
      }
      return level;
    }

    return {
      record: record,
      setLevel: function (n) { return setLevel(n, 0, "manual"); },
      getLevel: function () { return level; },
      getStats: function () {
        return { level: level, levels: levels.length, medianMs: Math.round(median * 10) / 10, upHoldMs: upHoldMs, changes: changes };
      }
    };
  }

  function createAssetPreloadCache(opts) {
    const o = opts || {};
    const fetchFn = typeof o.fetch === "function"
      ? o.fetch
      : (typeof fetch === "function" ? fetch.bind(root) : null);
    const bufferCache = new Map();
    const inflightFetches = new Map();
    const cpuAssetCache = new Map();
    let sharedDraco = null;
    let sharedDracoPath = null;
    let hits = 0;
    let misses = 0;
    let cpuHits = 0;
    let cpuMisses = 0;
    let dracoReuses = 0;

    // onProgress({ loaded, total, lengthComputable }) follows the download for loading screens; every caller
    // waiting on the same url gets the events, and a cached url reports itself complete at once.
    const progressListeners = new Map();
    function emitProgress(url, loaded, total) {
      const ls = progressListeners.get(url);
      if (!ls) return;
      const e = { loaded: loaded, total: total, lengthComputable: total > 0 };
      for (let i = 0; i < ls.length; i++) { try { ls[i](e); } catch (_) {} }
    }
    function readWithProgress(url, resp) {
      const total = Number(resp.headers && typeof resp.headers.get === "function" ? resp.headers.get("content-length") : 0) || 0;
      if (!resp.body || typeof resp.body.getReader !== "function") return resp.arrayBuffer();
      const reader = resp.body.getReader();
      const chunks = [];
      let loaded = 0;
      const pump = function () {
        return reader.read().then(function (r) {
          if (r.done) {
            const out = new Uint8Array(loaded);
            let at = 0;
            for (let i = 0; i < chunks.length; i++) { out.set(chunks[i], at); at += chunks[i].byteLength; }
            return out.buffer;
          }
          chunks.push(r.value);
          loaded += r.value.byteLength;
          emitProgress(url, loaded, total);
          return pump();
        });
      };
      return pump();
    }
    function fetchArrayBuffer(url, onProgress) {
      if (bufferCache.has(url)) {
        hits++;
        const cached = bufferCache.get(url);
        if (onProgress) onProgress({ loaded: cached.byteLength, total: cached.byteLength, lengthComputable: true });
        return Promise.resolve(cached);
      }
      if (onProgress) {
        if (!progressListeners.has(url)) progressListeners.set(url, []);
        progressListeners.get(url).push(onProgress);
      }
      if (inflightFetches.has(url)) {
        hits++;
        return inflightFetches.get(url);
      }
      misses++;
      if (!fetchFn) {
        progressListeners.delete(url);
        return Promise.reject(new Error("Fetch API unavailable for " + url));
      }
      const p = fetchFn(url).then(function (resp) {
        if (!resp || !resp.ok) {
          throw new Error("HTTP " + (resp ? resp.status : 0) + " for " + url);
        }
        return readWithProgress(url, resp);
      }).then(function (buf) {
        bufferCache.set(url, buf);
        inflightFetches.delete(url);
        emitProgress(url, buf.byteLength, buf.byteLength);
        progressListeners.delete(url);
        return buf;
      }, function (err) {
        inflightFetches.delete(url);
        progressListeners.delete(url);
        throw err;
      });
      inflightFetches.set(url, p);
      return p;
    }

    function preloadUrl(url) {
      return fetchArrayBuffer(url).catch(function () { return null; });
    }

    function getSharedDracoLoader(THREE, decoderPath) {
      const targetPath = decoderPath || "vendor/draco/";
      if (!THREE || !THREE.DRACOLoader) return null;
      if (sharedDraco && sharedDracoPath === targetPath) {
        dracoReuses++;
        return sharedDraco;
      }
      if (sharedDraco && typeof sharedDraco.dispose === "function") {
        sharedDraco.dispose();
      }
      sharedDraco = new THREE.DRACOLoader();
      sharedDraco.setDecoderPath(targetPath);
      sharedDracoPath = targetPath;
      return sharedDraco;
    }

    function loadGlbCached(THREE, url, onLoad, onError, decoderPath) {
      if (!THREE || !THREE.GLTFLoader) {
        if (onError) onError(new Error("GLTFLoader unavailable"));
        return;
      }
      const loader = new THREE.GLTFLoader();
      const draco = getSharedDracoLoader(THREE, decoderPath || "vendor/draco/");
      if (draco) loader.setDRACOLoader(draco);

      const baseDir = url.indexOf("/") !== -1 ? url.slice(0, url.lastIndexOf("/") + 1) : "";
      fetchArrayBuffer(url).then(function (buf) {
        // Slice a fresh copy so ArrayBuffer transfer to Draco worker never detaches the cached buffer!
        const copy = buf.slice(0);
        loader.parse(copy, baseDir, function (gltf) {
          if (onLoad) onLoad(gltf);
        }, function (err) {
          if (onError) onError(err);
        });
      }, function (err) {
        // Fallback to direct loader.load if fetch failed
        try {
          loader.load(url, onLoad, undefined, onError);
        } catch (fallbackErr) {
          if (onError) onError(fallbackErr || err);
        }
      });
    }

    // Cache deterministic CPU-side bitmaps/typed-arrays (HTMLCanvasElement, Uint8Array, ImageData)
    // GPU THREE.Texture wrappers remain per-mount and dispose cleanly to +0/+0 on unmount!
    function cacheCpuAsset(key, factoryFn) {
      if (cpuAssetCache.has(key)) {
        cpuHits++;
        return cpuAssetCache.get(key);
      }
      cpuMisses++;
      const val = factoryFn();
      cpuAssetCache.set(key, val);
      return val;
    }

    function getStats() {
      let cachedBytes = 0;
      bufferCache.forEach(function (buf) {
        cachedBytes += buf && buf.byteLength ? buf.byteLength : 0;
      });
      return {
        bufferEntries: bufferCache.size,
        cachedBytes: cachedBytes,
        bufferHits: hits,
        bufferMisses: misses,
        cpuAssetEntries: cpuAssetCache.size,
        cpuHits: cpuHits,
        cpuMisses: cpuMisses,
        dracoReuses: dracoReuses
      };
    }

    function clear() {
      bufferCache.clear();
      inflightFetches.clear();
      cpuAssetCache.clear();
      if (sharedDraco && typeof sharedDraco.dispose === "function") {
        sharedDraco.dispose();
      }
      sharedDraco = null;
      sharedDracoPath = null;
    }

    return {
      fetchArrayBuffer: fetchArrayBuffer,
      preloadUrl: preloadUrl,
      isCached: function (url) { return bufferCache.has(url); },
      getSharedDracoLoader: getSharedDracoLoader,
      loadGlbCached: loadGlbCached,
      cacheCpuAsset: cacheCpuAsset,
      getStats: getStats,
      clear: clear
    };
  }

  // Loading screen gate for one space (the garage, a prologue space). It holds the space until its files are in,
  // its textures are uploaded and shaders compiled, a warm-up turn has drawn every direction once and frames are
  // steady; the player cannot move or look until it opens. Stages: assets, gpu, title (prepared behind the title,
  // waiting for the player), session (prepared again after the click), frames, then ready.
  // cfg hooks, all optional except boot: boot { set(step, frac, label, status), show(), lift() }; pending() returns
  // a status while something scene-specific is still loading; prepareAssets() returns true once post-load work is
  // done; gpuPrep(fracBase) returns true once uploads and compiles are done; resetGpu() restarts them for the
  // session; getLook() and setLook(yaw, pitch) turn the view for the warm-up (null from getLook skips it);
  // progressKey() adds scene state to the watchdog; onOpen() runs when the gate opens. fallbackBytes maps a url
  // to its size for servers that send no Content-Length.
  function createSceneGate(cfg) {
    const texts = Object.assign({ downloading: "Downloading models", ready: "Ready" }, cfg.texts || {});
    const boot = cfg.boot;
    const watchdogMs = cfg.watchdogMs || 20000;
    const sweepViews = cfg.sweepViews || 8;
    const steadyFrames = cfg.steadyFrames || 5;
    const framesTimeoutMs = cfg.framesTimeoutMs || 6000;
    const fallbackBytes = cfg.fallbackBytes || {};
    const call = function (fn, a, b, fallback) { return typeof fn === "function" ? fn(a, b) : fallback; };
    const expected = new Set();
    const bytes = {};
    const callbacks = [];
    const recentMs = [];
    const g = { stage: "assets", session: false, ready: false, sweepIdx: 0, sweepYaw: 0, sweepPitch: 0, swept: false, okFrames: 0, stageStartMs: 0, lastMs: 0, watchKey: "", watchMs: 0, timings: {} };

    function trackBytes(url) {
      bytes[url] = { loaded: 0, total: fallbackBytes[url] || 0 };
      return function (e) {
        if (!e) return;
        bytes[url].loaded = e.loaded || 0;
        if (e.lengthComputable && e.total) bytes[url].total = e.total;
      };
    }
    function bytesLabel() {
      let loaded = 0, total = 0, known = true;
      for (const url in bytes) {
        loaded += bytes[url].loaded;
        total += bytes[url].total;
        if (!bytes[url].total) known = false;
      }
      const mb = function (b) { return (b / 1048576).toFixed(1); };
      if (!known || !total) return { frac: 0, text: mb(loaded) + " MB" };
      return { frac: Math.min(1, loaded / total), text: mb(Math.min(loaded, total)) + " of " + mb(total) + " MB" };
    }
    function pending() {
      if (expected.size) return texts.downloading;
      return call(cfg.pending, undefined, undefined, null);
    }
    function open(nowMs, steady) {
      g.timings.readyMs = Math.round(nowMs);
      g.timings.steady = steady;
      g.ready = true;
      boot.set("frames", 1, "");
      boot.lift();
      const cbs = callbacks.splice(0);
      for (let i = 0; i < cbs.length; i++) { try { cbs[i](); } catch (err) { if (typeof console !== "undefined") console.error(err); } }
      call(cfg.onOpen);
    }
    // Watchdog: with the player waiting and nothing progressing for watchdogMs, open anyway and log what was
    // pending. Bytes still arriving count as progress, so a slow connection never trips it.
    function stalled(nowMs) {
      if (!g.session) { g.watchKey = ""; return false; }
      let loaded = 0;
      for (const url in bytes) loaded += bytes[url].loaded;
      const key = [g.stage, pending(), Array.from(expected).join(","), loaded, g.sweepIdx, g.okFrames, call(cfg.progressKey, undefined, undefined, "")].join("|");
      if (key !== g.watchKey) { g.watchKey = key; g.watchMs = nowMs; return false; }
      if (nowMs - g.watchMs < watchdogMs) return false;
      g.timings.watchdog = key;
      if (typeof console !== "undefined") console.warn("[" + (cfg.name || "scene") + "] loading screen lifted by the watchdog after " + Math.round(watchdogMs / 1000) + " s without progress; pending: " + key);
      return true;
    }
    // Called at the top of the space's frame. Returns false when this frame must not render.
    function tick(nowMs) {
      if (g.ready) return true;
      const frameMs = g.lastMs ? nowMs - g.lastMs : 0;
      g.lastMs = nowMs;
      if (stalled(nowMs)) { open(nowMs, false); return true; }
      if (g.stage === "assets") {
        const p = pending();
        const bl = bytesLabel();
        if (p) {
          boot.set("models", bl.frac * 0.95, bl.text, p + (p === texts.downloading ? " (" + bl.text + ")" : ""));
          return false;
        }
        if (!call(cfg.prepareAssets, undefined, undefined, true)) return false;
        boot.set("models", 1, bl.text);
        g.timings.assetsMs = Math.round(nowMs);
        g.stage = "gpu";
      }
      if (g.stage === "gpu") {
        if (!call(cfg.gpuPrep, 0, undefined, true)) return false;
        boot.set("gpu", 1, "", texts.ready);
        g.timings.gpuMs = Math.round(nowMs);
        g.stage = "title";
      }
      if (g.stage === "title") {
        // Behind the opaque title the space renders normally, which also builds the shadow and post passes.
        if (!g.session) return true;
        // The session can change the lighting, fog and environment, so uploads and programs are checked again.
        call(cfg.resetGpu);
        g.stage = "session";
      }
      if (g.stage === "session") {
        if (!call(cfg.gpuPrep, 1, undefined, true)) return false;
        g.stage = "frames";
        g.stageStartMs = nowMs;
        g.sweepIdx = 0;
        const look = call(cfg.getLook, undefined, undefined, null);
        g.swept = !look;
        if (look) { g.sweepYaw = look.yaw; g.sweepPitch = look.pitch; }
        g.okFrames = 0;
        call(cfg.onFrames);
        boot.set("frames", 0, "", "Rendering first frames");
        return true;
      }
      // One full turn, so whatever builds lazily on first sight builds here, then steady frames.
      if (!g.swept && g.sweepIdx < sweepViews && call(cfg.canSweep, undefined, undefined, true)) {
        g.sweepIdx++;
        call(cfg.setLook, g.sweepYaw + (g.sweepIdx % sweepViews) * 2 * Math.PI / sweepViews, g.sweepPitch);
        boot.set("frames", g.sweepIdx / (2 * sweepViews), g.sweepIdx + " of " + sweepViews + " views");
        return true;
      }
      if (!g.swept) {
        if (g.sweepIdx > 0) call(cfg.setLook, g.sweepYaw, g.sweepPitch);
        g.swept = true;
        g.okFrames = 0;
        recentMs.length = 0;
        return true;
      }
      // Steady means no first-use stall: each frame within twice the median of this stage's frames (at least
      // 50 ms), so a slow machine is judged against its own pace rather than a fixed frame rate.
      if (frameMs > 0) recentMs.push(frameMs);
      const sorted = recentMs.slice(-30).sort(function (a, b) { return a - b; });
      const limit = Math.max(50, 2 * (sorted.length ? sorted[sorted.length >> 1] : 0));
      g.okFrames = frameMs > 0 && frameMs < limit && frameMs < 250 ? g.okFrames + 1 : 0;
      boot.set("frames", 0.5 + 0.5 * Math.min(1, g.okFrames / steadyFrames), g.okFrames + " of " + steadyFrames + " steady");
      if (g.okFrames >= steadyFrames || nowMs - g.stageStartMs > framesTimeoutMs) open(nowMs, g.okFrames >= steadyFrames);
      return true;
    }

    return {
      expect: function (name) { expected.add(name); },
      done: function (name) { expected.delete(name); },
      trackBytes: trackBytes,
      bytesLabel: bytesLabel,
      tick: tick,
      timings: g.timings,
      isReady: function () { return g.ready; },
      whenReady: function (fn) { if (g.ready) fn(); else callbacks.push(fn); },
      // The player has asked for this space: show the loading screen until the gate opens.
      startSession: function () {
        g.session = true;
        if (!g.ready && cfg.screen && typeof boot.begin === "function") boot.begin(cfg.screen);
        if (!g.ready) boot.show();
      },
      // Another space takes over before this one opened: drop the loading screen.
      leave: function () {
        if (g.ready) return;
        g.session = false;
        if (g.stage === "session" || g.stage === "frames") g.stage = "title";
        boot.lift();
      },
      inputBlocked: function () { return g.session && !g.ready; },
      getState: function () { return { stage: g.stage, session: g.session, ready: g.ready, timings: Object.assign({}, g.timings) }; }
    };
  }

  // Texture uploads (up to budgetMs a frame) and a shader compile for one space, as the garage's loading screen
  // does: gpuPrep(fracBase) for createSceneGate returns true once both are finished, reset() starts over.
  // Programs depend on the output target, and the optics pipeline renders into an offscreen HalfFloat target,
  // so the compile runs against one.
  function createGpuPrep(opts) {
    const THREE = opts.THREE;
    const renderer = opts.renderer;
    const boot = opts.boot;
    const budgetMs = opts.budgetMs || 30;
    const now = function () { return typeof performance !== "undefined" ? performance.now() : Date.now(); };
    let texList = null, texIdx = 0, compileState = "idle", target = null;
    function collect(root) {
      const seen = new Set();
      const out = [];
      const add = function (v) { if (v && v.isTexture && !v.isRenderTargetTexture && !seen.has(v)) { seen.add(v); out.push(v); } };
      // Visible objects only: a hidden space sharing the scene (the garage behind a plant space) is not drawn.
      (root.traverseVisible ? root.traverseVisible.bind(root) : root.traverse.bind(root))(function (o) {
        if (!o.material) return;
        const ms = Array.isArray(o.material) ? o.material : [o.material];
        for (let i = 0; i < ms.length; i++) {
          const m = ms[i];
          if (!m) continue;
          for (const k in m) add(m[k]);
          if (m.uniforms) for (const u in m.uniforms) add(m.uniforms[u] && m.uniforms[u].value);
        }
      });
      if (root.environment) add(root.environment);
      return out;
    }
    function startCompile(scene, camera) {
      compileState = "running";
      if (!target && THREE.WebGLRenderTarget) target = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType });
      const prev = renderer.getRenderTarget();
      let p = null;
      try {
        if (target) renderer.setRenderTarget(target);
        p = renderer.compileAsync ? renderer.compileAsync(scene, camera) : null;
      } catch (err) {
        if (typeof console !== "undefined") console.warn("[space gate] compile failed", err);
      } finally {
        renderer.setRenderTarget(prev);
      }
      // The target only selects the programs' output format; free it as soon as the compile ends.
      const finish = function () {
        compileState = "done";
        if (target) target.dispose();
        target = null;
      };
      Promise.resolve(p).then(finish, finish);
    }
    return {
      gpuPrep: function (fracBase) {
        const scene = opts.getScene();
        const camera = opts.getCamera();
        if (!scene || !camera) return true;
        if (!texList) { texList = collect(scene); texIdx = 0; }
        const t0 = now();
        while (texIdx < texList.length && now() - t0 < budgetMs) {
          try { renderer.initTexture(texList[texIdx]); } catch (_) {}
          texIdx++;
        }
        if (texIdx < texList.length) {
          if (boot) boot.set("gpu", fracBase + (1 - fracBase) * 0.5 * texIdx / texList.length, texIdx + " of " + texList.length + " textures", "Uploading textures to the GPU");
          return false;
        }
        if (compileState === "idle") startCompile(scene, camera);
        if (compileState !== "done") {
          if (boot) boot.set("gpu", fracBase + (1 - fracBase) * 0.6, "compiling", "Compiling shaders");
          return false;
        }
        return true;
      },
      reset: function () { texList = null; compileState = "idle"; },
      progressKey: function () { return texIdx + "|" + compileState; },
      dispose: function () { if (target) target.dispose(); target = null; }
    };
  }

  // Which files each space needs and when to fetch them ahead, for spaces entered in sequence (the prologue).
  // cfg: cache (createAssetPreloadCache), boot, spaces { id: { files: [url], variants: { name: { files, texts, screen } }
  // (one state of the space, such as the morning lot with its road: extra files and its own words), texts, screen
  // (boot.begin's words; screen.quietWhenLoaded: with every file already downloaded the screen stays a plain dark
  // cover, as a fade continuing, rather than a loading screen) } }, phases { phaseId:
  // { space, variant, prefetch: [spaceId or { space, variant }] fetched after the phase's own space, onEnter() } }, isAvailable(url) (false skips a file
  // this build does not ship), fallbackBytes. enter(spaceId, hooks; hooks.variant picks the variant) returns a createSceneGate that waits for the
  // space's files; the caller mounts the space, passes gate hooks (pending, gpuPrep or THREE/renderer/getScene/
  // getCamera for the default GPU prep, getLook, setLook, onOpen) and calls gate.tick(now) each frame.
  function createSpaceLoader(cfg) {
    const spaces = cfg.spaces || {};
    const phases = cfg.phases || {};
    const available = typeof cfg.isAvailable === "function" ? cfg.isAvailable : function () { return true; };
    const started = [];
    let lastPhase = null;
    function filesFor(spaceId, variant) {
      const sp = spaces[spaceId];
      if (!sp) return [];
      const v = variant && sp.variants && sp.variants[variant];
      return sp.files.concat(v && v.files || []).filter(available);
    }
    function prefetch(spaceId, variant) {
      const files = filesFor(spaceId, variant);
      if (files.length) started.push(variant ? spaceId + ":" + variant : spaceId);
      return Promise.all(files.map(function (url) { return cfg.cache.preloadUrl(url); }));
    }
    function onPhase(phaseId) {
      if (phaseId === lastPhase) return null;
      lastPhase = phaseId;
      const ph = phases[phaseId];
      if (!ph) return null;
      if (typeof ph.onEnter === "function") ph.onEnter();
      const own = ph.space ? prefetch(ph.space, ph.variant) : Promise.resolve();
      const next = ph.prefetch || [];
      if (next.length) own.then(function () { next.forEach(function (n) { if (typeof n === "string") prefetch(n); else prefetch(n.space, n.variant); }); });
      return ph.space || null;
    }
    function enter(spaceId, hooks) {
      const h = hooks || {};
      const sp = spaces[spaceId] || {};
      const v = h.variant && sp.variants && sp.variants[h.variant] || {};
      const files = filesFor(spaceId, h.variant);
      let screen = v.screen || sp.screen;
      if (screen && screen.quietWhenLoaded) {
        screen = Object.assign({}, screen, { quiet: files.every(function (url) { return cfg.cache.isCached(url); }) });
      }
      let prep = null;
      if (!h.gpuPrep && h.THREE && h.renderer && h.getScene && h.getCamera) {
        prep = createGpuPrep({ THREE: h.THREE, renderer: h.renderer, boot: cfg.boot, getScene: h.getScene, getCamera: h.getCamera });
      }
      const hookProgressKey = h.progressKey;
      const gate = createSceneGate(Object.assign({
        name: spaceId,
        boot: cfg.boot,
        texts: v.texts || sp.texts,
        screen: screen,
        fallbackBytes: cfg.fallbackBytes || {},
        gpuPrep: prep ? prep.gpuPrep : undefined,
        resetGpu: prep ? prep.reset : undefined
      }, h, {
        progressKey: function () {
          return (prep ? prep.progressKey() : "") + "|" + (typeof hookProgressKey === "function" ? hookProgressKey() : "");
        }
      }));
      if (prep) {
        const leave = gate.leave;
        gate.leave = function () { leave(); prep.dispose(); };
      }
      files.forEach(function (url) {
        gate.expect(url);
        const track = gate.trackBytes(url);
        cfg.cache.fetchArrayBuffer(url, track).then(function () { gate.done(url); }, function (err) {
          if (typeof console !== "undefined") console.error("[" + spaceId + "] " + url + " failed to load", err);
          gate.done(url);
        });
      });
      return gate;
    }
    return {
      filesFor: filesFor,
      prefetch: prefetch,
      onPhase: onPhase,
      enter: enter,
      getStats: function () { return { phase: lastPhase, prefetched: started.slice() }; }
    };
  }

  // Default shared preload cache singleton ready for all scenes
  const sharedAssetCache = createAssetPreloadCache();
  telemetryRegistry.preloadCache = sharedAssetCache;

  return {
    VERSION: PERF_VERSION,
    registerActiveScene: registerActiveScene,
    getGlobalPerfStats: getGlobalPerfStats,
    buildMaterialSignature: buildMaterialSignature,
    deduplicateSceneMaterials: deduplicateSceneMaterials,
    mergeStaticSceneGroups: mergeStaticSceneGroups,
    mergeRigidBodies: mergeRigidBodies,
    instanceRepeatedMeshes: instanceRepeatedMeshes,
    pruneEmptyNodes: pruneEmptyNodes,
    isDepthOccluderMaterial: isDepthOccluderMaterial,
    createStateSortedOpaque: createStateSortedOpaque,
    installStateSortedOpaque: installStateSortedOpaque,
    buildDepthProxyGeometry: buildDepthProxyGeometry,
    createShadowProxyMaterials: createShadowProxyMaterials,
    freezeStaticMatrices: freezeStaticMatrices,
    createShadowMapScheduler: createShadowMapScheduler,
    createAdaptivePerfGovernor: createAdaptivePerfGovernor,
    createQualityLadderGovernor: createQualityLadderGovernor,
    createAssetPreloadCache: createAssetPreloadCache,
    createSceneGate: createSceneGate,
    createGpuPrep: createGpuPrep,
    createSpaceLoader: createSpaceLoader,
    sharedAssetCache: sharedAssetCache
  };
});
