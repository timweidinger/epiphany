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

  const PERF_VERSION = "15.1.0";

  // Global live telemetry registry exposed via window.__epiphanyPerfStats()
  const telemetryRegistry = {
    version: PERF_VERSION,
    activeScene: "garage",
    renderer: null,
    governor: null,
    shadowScheduler: null,
    mergeStatsByScene: Object.create(null),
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
      if (excludeSet && excludeSet.has(node)) return;
      if (shouldExclude && shouldExclude(node)) return;
      if (node.userData && (node.userData.dynamic || node.userData.noMerge)) return;
      if (!node.visible) return;

      if (node.isMesh) {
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
            const key = matKey + "|" + (node.castShadow ? 1 : 0) + "|" + (node.receiveShadow ? 1 : 0) +
              "|" + (node.renderOrder || 0) + "|" + (node.frustumCulled === false ? 0 : 1) +
              "|" + ptFlag + "|" + layerMask + "|" + attrSig;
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
          mergedMesh.name = "static_batch_" + (refMesh.material.name || "mat");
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
          mergedMesh.matrixAutoUpdate = false;
          if (typeof mergedMesh.updateMatrix === "function") mergedMesh.updateMatrix();

          for (let i = startIdx; i < endIdx; i++) {
            const orig = meshList[i];
            if (orig.parent) orig.parent.remove(orig);
          }
          rootObj.add(mergedMesh);
          mergedMeshesCount += chunkLen;
          createdMergedDrawCalls += 1;
        }
        startIdx = endIdx;
      }
    });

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
      skippedCount: skippedCount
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
          skippedCount: prev.skippedCount + stats.skippedCount
        };
      } else {
        telemetryRegistry.mergeStatsByScene[o.sceneName] = stats;
      }
    }
    return stats;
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

    function fetchArrayBuffer(url) {
      if (bufferCache.has(url)) {
        hits++;
        return Promise.resolve(bufferCache.get(url));
      }
      if (inflightFetches.has(url)) {
        hits++;
        return inflightFetches.get(url);
      }
      misses++;
      if (!fetchFn) {
        return Promise.reject(new Error("Fetch API unavailable for " + url));
      }
      const p = fetchFn(url).then(function (resp) {
        if (!resp || !resp.ok) {
          throw new Error("HTTP " + (resp ? resp.status : 0) + " for " + url);
        }
        return resp.arrayBuffer();
      }).then(function (buf) {
        bufferCache.set(url, buf);
        inflightFetches.delete(url);
        return buf;
      }, function (err) {
        inflightFetches.delete(url);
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
      getSharedDracoLoader: getSharedDracoLoader,
      loadGlbCached: loadGlbCached,
      cacheCpuAsset: cacheCpuAsset,
      getStats: getStats,
      clear: clear
    };
  }

  // Default shared preload cache singleton ready for all scenes
  const sharedAssetCache = createAssetPreloadCache();
  telemetryRegistry.preloadCache = sharedAssetCache;

  // Non-blocking background warm-up of shared Act 2 props GLB once browser is idle
  if (typeof window !== "undefined" && typeof fetch === "function") {
    const warmStart = function () {
      sharedAssetCache.preloadUrl("assets/act2_props.glb");
    };
    if (typeof window.requestIdleCallback === "function") {
      window.requestIdleCallback(warmStart, { timeout: 2500 });
    } else if (typeof setTimeout === "function") {
      setTimeout(warmStart, 1200);
    }
  }

  return {
    VERSION: PERF_VERSION,
    registerActiveScene: registerActiveScene,
    getGlobalPerfStats: getGlobalPerfStats,
    buildMaterialSignature: buildMaterialSignature,
    deduplicateSceneMaterials: deduplicateSceneMaterials,
    mergeStaticSceneGroups: mergeStaticSceneGroups,
    freezeStaticMatrices: freezeStaticMatrices,
    createShadowMapScheduler: createShadowMapScheduler,
    createAdaptivePerfGovernor: createAdaptivePerfGovernor,
    createAssetPreloadCache: createAssetPreloadCache,
    sharedAssetCache: sharedAssetCache
  };
});
