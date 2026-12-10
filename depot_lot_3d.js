/* Epiphany Act 2: Walkable First-Person 6:30 AM Home Depot Parking Lot 3D Scene */
(function (root, factory) {
  const api = factory(root);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  root.EPIPHANY_DEPOT_LOT_3D = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (root) {
  "use strict";

  const ARCHETYPE_BY_ID = {
    carlos_m: { node: "worker_machinist",       scale: 1.00 },
    marek_p:  { node: "worker_machinist_young", scale: 1.01 },
    devon_r:  { node: "worker_mechanic",        scale: 1.01 },
    jules_d:  { node: "worker_carpenter",       scale: 0.99 },
    hector_v: { node: "worker_packer",          scale: 1.00 },
    elena_s:  { node: "worker_carpenter",       scale: 0.95 },
    big_ray:  { node: "worker_packer",          scale: 1.03 },
    toby_k:   { node: "worker_machinist_young", scale: 0.96 }
  };

  // Curated dawn loading-zone spots with organic conversational grouping & varied stances (ZERO robotic firing-squad line!)
  const CURB_SLOTS = [
    { x: -1.92, z: -1.42, rotY:  0.42, stance: "coffee_hold" },
    { x: -0.18, z: -2.28, rotY:  0.38, stance: "converse_right" },
    { x:  1.62, z: -1.68, rotY: -0.44, stance: "clipboard_check" },
    { x:  3.38, z: -2.72, rotY: -0.28, stance: "hands_on_belt" },
    { x: -3.45, z: -4.15, rotY:  0.34, stance: "relaxed_lean" },
    { x:  5.25, z: -4.25, rotY: -0.48, stance: "converse_left" },
    { x: -1.65, z: -4.65, rotY:  0.18, stance: "hands_on_belt" },
    { x:  2.10, z: -4.60, rotY: -0.22, stance: "relaxed_lean" }
  ];

  // Enable true GLTF SkinnedMesh cloning across Depot Lot, Boardroom, and Factory Floor with zero-leak automatic skeleton disposal
  function installSkinnedCloneSupport(THREE) {
    if (!THREE || !THREE.Object3D || THREE.Object3D.prototype._epiphanySkinClonePatched) return;
    THREE.Object3D.prototype._epiphanySkinClonePatched = true;
    const origClone = THREE.Object3D.prototype.clone;
    THREE.Object3D.prototype.clone = function (recursive) {
      const cloned = origClone.call(this, recursive);
      if (recursive === false) return cloned;
      let hasSkinned = false;
      this.traverse(function (o) {
        if (o.isSkinnedMesh) hasSkinned = true;
      });
      if (!hasSkinned) return cloned;

      const boneMap = new Map();
      const srcMeshes = [];
      const dstMeshes = [];
      function walkPair(a, b) {
        if (a.isBone && b.isBone) boneMap.set(a, b);
        if (a.isSkinnedMesh && b.isSkinnedMesh) {
          srcMeshes.push(a);
          dstMeshes.push(b);
        }
        const n = Math.min(a.children.length, b.children.length);
        for (let i = 0; i < n; i++) walkPair(a.children[i], b.children[i]);
      }
      walkPair(this, cloned);

      for (let i = 0; i < dstMeshes.length; i++) {
        const sm = srcMeshes[i];
        const dm = dstMeshes[i];
        if (!sm.skeleton) continue;
        const clonedBones = sm.skeleton.bones.map(function (b) { return boneMap.get(b) || b; });
        const inverses = sm.skeleton.boneInverses.map(function (m) { return m.clone(); });
        const newSkel = new THREE.Skeleton(clonedBones, inverses);
        dm.bind(newSkel, sm.bindMatrix);
        dm.userData = Object.assign({}, dm.userData, { _autoClonedSkeleton: newSkel });
        // Hook top-level scene group removal inside skeleton.update() so BOTH shadow-map & off-screen Factory workers dispose boneTexture (+0/+0 teardown!)
        const origSkelUpdate = newSkel.update;
        newSkel.update = function () {
          if (!newSkel._epiphanyManaged && !newSkel._epiphanyHooked) {
            let topGroup = dm;
            while (topGroup.parent && !topGroup.parent.isScene) {
              topGroup = topGroup.parent;
            }
            if (topGroup && topGroup.parent && topGroup.parent.isScene && topGroup.addEventListener) {
              newSkel._epiphanyHooked = true;
              const onRemoved = function () {
                topGroup.removeEventListener("removed", onRemoved);
                if (!newSkel._epiphanyDisposed && newSkel.dispose) {
                  newSkel._epiphanyDisposed = true;
                  newSkel.dispose();
                }
              };
              topGroup.addEventListener("removed", onRemoved);
            }
          }
          return origSkelUpdate.call(this);
        };
      }
      return cloned;
    };
  }
  if (root.THREE) installSkinnedCloneSupport(root.THREE);

  function findPivotByPrefix(rootObj, prefix) {
    let found = null;
    rootObj.traverse(function (o) {
      if (found || !o.name) return;
      if (o.name === prefix || o.name.indexOf(prefix + ".") === 0 || (o.name.indexOf(prefix) === 0 && /^_?\d+$/.test(o.name.slice(prefix.length)))) {
        found = o;
      }
    });
    return found;
  }

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtMoney(n) {
    const num = Number(n || 0);
    if (Math.abs(num) >= 1000000) return "$" + (num / 1000000).toFixed(2) + "M";
    return "$" + Math.round(num).toLocaleString();
  }

  function createDepotLot3D(opts) {
    const THREE = root.THREE;
    const ACT2 = root.EPIPHANY_ACT2;
    const IV = root.EPIPHANY_INTERVIEWS || null;
    const IVUI = root.EPIPHANY_INTERVIEWS_UI || null;
    const renderer = opts.renderer;
    const getSimState = opts.getSimState;
    const setSimState = opts.setSimState;
    const onExitToGarage = opts.onExitToGarage;
    const getCrewGlb = opts.getCrewGlb || function () { return null; };
    const playSfx = opts.playSfx || function () {};
    const toggleMute = opts.toggleMute || function () { return false; };
    const isMuted = opts.isMuted || function () { return false; };

    let mounted = false;
    let scene = null;
    let camera = null;
    let pmremTarget = null;
    let dirSunLight = null;
    let hudRoot = null;
    let styleEl = null;

    // Saved host renderer state so Garage EffectComposer + CinematicGradePass return untouched
    let prevPixelRatio = null;
    let prevToneMapping = null;
    let prevToneMappingExposure = null;
    let prevOutputColorSpace = null;
    let prevShadowAutoUpdate = null;
    let prevShadowType = null;
    let maxAniso = 8;
    let depotLookdev = null;
    let depotPathTracer = null;
    let depotComposer = null;
    let depotBloomPass = null;
    let depotAcesPass = null;
    let msaaSamplesActive = 0;

    // Owned WebGL resources for guaranteed +0/+0 leak teardown
    const ownedGeos = [];
    const ownedTexs = [];
    const ownedMats = [];
    const ownedSkeletons = [];
    const boundEvents = [];

    function trackGeo(g) { ownedGeos.push(g); return g; }
    function trackTex(t) { ownedTexs.push(t); return t; }
    function trackMat(m) { ownedMats.push(m); return m; }
    function disposeOwnedSkeletons() {
      for (let i = 0; i < ownedSkeletons.length; i++) {
        const sk = ownedSkeletons[i];
        if (sk && !sk._epiphanyDisposed && sk.dispose) {
          sk._epiphanyDisposed = true;
          sk.dispose();
        }
      }
      ownedSkeletons.length = 0;
    }
    function cloneSkinnedActor(src) {
      installSkinnedCloneSupport(THREE);
      const clone = src.clone(true);
      clone.traverse(function (o) {
        if (o.isSkinnedMesh && o.userData && o.userData._autoClonedSkeleton) {
          o.userData._autoClonedSkeleton._epiphanyManaged = true;
          ownedSkeletons.push(o.userData._autoClonedSkeleton);
        }
      });
      return clone;
    }
    function listen(target, ev, fn, capture) {
      target.addEventListener(ev, fn, capture || false);
      boundEvents.push([target, ev, fn, capture || false]);
    }
    function clearEvents() {
      for (let i = 0; i < boundEvents.length; i++) {
        const b = boundEvents[i];
        b[0].removeEventListener(b[1], b[2], b[3]);
      }
      boundEvents.length = 0;
    }

    // Scene state
    let fpPos = null;
    let fpYaw = 0.04;
    let fpPitch = -0.04;
    let headBob = 0;
    const keys = Object.create(null);
    let dragging = false;
    let dragStartX = 0;
    let dragStartY = 0;
    let dragMoved = false;
    let fpsAvg = 60;
    let camFocusTarget = null; // { pos: Vector3, yaw, pitch } while face-to-face talking

    // Candidates & animated props
    let candidateGroup = null;
    let candidateActors = []; // [{ id, root, hitBox, armL, armR, forearmL, forearmR, head, basePos, baseRotY, phase, badgeEl, walkingOff, walkProgress, nodTimer }]
    let activeCandidateId = null;
    let wageDrafts = {};
    let lotNotice = null;
    let steamSprites = [];
    let raycaster = null;
    let tmpVec3 = null;
    let act2PropsGroup = null;
    let act2PropsLoaded = false;
    let act2PropsLoadToken = 0;
    let act2DracoLoader = null;
    let depotAoPlaneGeo = null;
    let depotContactAoMat = null;
    let depotTruckAttachCtx = null;
    let proceduralTruckFallbackFn = null;
    let depotShadowScheduler = null;
    let depotPerfGovernor = null;
    let rayNdcScratch = null;
    const rayBoxesScratch = [];
    let cachedHudCross = null;
    let cachedHudPrompt = null;
    let lastRayFrame = -999;
    let lastRayHitId = null;
    let depotFrameIdx = 0;
    let lastCamPosKey = "";

    function getPerfApi() {
      return root.EPIPHANY_PERF || null;
    }

    function wrapCachedCanvasTex(canvas, isSrgb, repX, repY) {
      const tex = trackTex(new THREE.CanvasTexture(canvas));
      if (isSrgb) tex.colorSpace = THREE.SRGBColorSpace;
      if (repX != null && repY != null) {
        tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
        tex.repeat.set(repX, repY);
      }
      tex.anisotropy = maxAniso;
      tex.minFilter = THREE.LinearMipmapLinearFilter;
      return tex;
    }

    function buildNormalCanvasFromHeight(heightArr, w, h, strength) {
      const c = document.createElement("canvas");
      c.width = w;
      c.height = h;
      const ctx = c.getContext("2d");
      const img = ctx.createImageData(w, h);
      const d = img.data;
      for (let y = 0; y < h; y++) {
        const ym = (y - 1 + h) % h;
        const yp = (y + 1) % h;
        const rowOff = y * w;
        const ymOff = ym * w;
        const ypOff = yp * w;
        for (let x = 0; x < w; x++) {
          const xm = (x - 1 + w) % w;
          const xp = (x + 1) % w;
          const gx = (heightArr[rowOff + xp] - heightArr[rowOff + xm]) * strength;
          const gy = (heightArr[ypOff + x] - heightArr[ymOff + x]) * strength;
          const inv = 1.0 / Math.sqrt(gx * gx + gy * gy + 1.0);
          const idx = (rowOff + x) * 4;
          const nx = (-gx * inv * 0.5 + 0.5) * 255;
          const ny = (-gy * inv * 0.5 + 0.5) * 255;
          const nz = (inv * 0.5 + 0.5) * 255;
          d[idx] = nx < 0 ? 0 : nx > 255 ? 255 : (nx + 0.5) | 0;
          d[idx + 1] = ny < 0 ? 0 : ny > 255 ? 255 : (ny + 0.5) | 0;
          d[idx + 2] = nz < 0 ? 0 : nz > 255 ? 255 : (nz + 0.5) | 0;
          d[idx + 3] = 255;
        }
      }
      ctx.putImageData(img, 0, 0);
      return c;
    }

    function buildRoughCanvasFromArray(roughArr, w, h) {
      const c = document.createElement("canvas");
      c.width = w;
      c.height = h;
      const ctx = c.getContext("2d");
      const img = ctx.createImageData(w, h);
      const d = img.data;
      const total = w * h;
      for (let i = 0; i < total; i++) {
        const raw = roughArr[i] * 255;
        const v = raw < 0 ? 0 : raw > 255 ? 255 : (raw + 0.5) | 0;
        const idx = i * 4;
        d[idx] = v;
        d[idx + 1] = v;
        d[idx + 2] = v;
        d[idx + 3] = 255;
      }
      ctx.putImageData(img, 0, 0);
      return c;
    }

    // ===================== Procedural Dawn PBR Textures (Albedo + Normal + Roughness) =====================
    function buildNormalTexFromHeight(heightArr, w, h, strength, repX, repY) {
      const c = document.createElement("canvas");
      c.width = w;
      c.height = h;
      const ctx = c.getContext("2d");
      const img = ctx.createImageData(w, h);
      const d = img.data;
      for (let y = 0; y < h; y++) {
        const ym = (y - 1 + h) % h;
        const yp = (y + 1) % h;
        for (let x = 0; x < w; x++) {
          const xm = (x - 1 + w) % w;
          const xp = (x + 1) % w;
          const gx = (heightArr[y * w + xp] - heightArr[y * w + xm]) * strength;
          const gy = (heightArr[yp * w + x] - heightArr[ym * w + x]) * strength;
          const inv = 1.0 / Math.sqrt(gx * gx + gy * gy + 1.0);
          const idx = (y * w + x) * 4;
          d[idx] = Math.max(0, Math.min(255, Math.round((-gx * inv * 0.5 + 0.5) * 255)));
          d[idx + 1] = Math.max(0, Math.min(255, Math.round((-gy * inv * 0.5 + 0.5) * 255)));
          d[idx + 2] = Math.max(0, Math.min(255, Math.round((inv * 0.5 + 0.5) * 255)));
          d[idx + 3] = 255;
        }
      }
      ctx.putImageData(img, 0, 0);
      const tex = trackTex(new THREE.CanvasTexture(c));
      tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
      tex.repeat.set(repX || 1, repY || 1);
      tex.anisotropy = maxAniso;
      tex.minFilter = THREE.LinearMipmapLinearFilter;
      return tex;
    }

    function buildRoughTexFromArray(roughArr, w, h, repX, repY) {
      const c = document.createElement("canvas");
      c.width = w;
      c.height = h;
      const ctx = c.getContext("2d");
      const img = ctx.createImageData(w, h);
      const d = img.data;
      for (let i = 0; i < w * h; i++) {
        const v = Math.max(0, Math.min(255, Math.round(roughArr[i] * 255)));
        const idx = i * 4;
        d[idx] = v;
        d[idx + 1] = v;
        d[idx + 2] = v;
        d[idx + 3] = 255;
      }
      ctx.putImageData(img, 0, 0);
      const tex = trackTex(new THREE.CanvasTexture(c));
      tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
      tex.repeat.set(repX || 1, repY || 1);
      tex.anisotropy = maxAniso;
      tex.minFilter = THREE.LinearMipmapLinearFilter;
      return tex;
    }

    function makeContactAoTexture() {
      const c = document.createElement("canvas");
      c.width = 128;
      c.height = 128;
      const ctx = c.getContext("2d");
      const g = ctx.createRadialGradient(64, 64, 6, 64, 64, 62);
      g.addColorStop(0.0, "rgba(4,6,10,0.72)");
      g.addColorStop(0.45, "rgba(4,6,10,0.38)");
      g.addColorStop(0.78, "rgba(4,6,10,0.10)");
      g.addColorStop(1.0, "rgba(4,6,10,0.0)");
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, 128, 128);
      const tex = trackTex(new THREE.CanvasTexture(c));
      tex.colorSpace = THREE.SRGBColorSpace;
      return tex;
    }

    function makeAsphaltPBRMaps() {
      const sz = 512;
      const PERF = getPerfApi();
      const buildBundle = function () {
        const cCol = document.createElement("canvas");
        cCol.width = sz;
        cCol.height = sz;
        const ctx = cCol.getContext("2d");
        const img = ctx.createImageData(sz, sz);
        const d = img.data;
        for (let i = 0; i < sz * sz * 4; i += 4) {
          d[i] = 38; d[i + 1] = 42; d[i + 2] = 49; d[i + 3] = 255;
        }

        const heightArr = new Float32Array(sz * sz);
        const roughArr = new Float32Array(sz * sz);
        roughArr.fill(0.89);

        let seed = 918273;
        function rnd() {
          seed = (seed * 1664525 + 1013904223) >>> 0;
          return seed / 4294967296;
        }

        // Direct ImageData aggregate speckle (eliminates 24,000 Canvas2D fillStyle + fillRect calls)
        for (let i = 0; i < 24000; i++) {
          const x = (rnd() * sz) | 0;
          const y = (rnd() * sz) | 0;
          const rVal = rnd();
          const v = (24 + rVal * 46) | 0;
          const v1 = v + 2;
          const v2 = v + 5;
          for (let dy = 0; dy < 2; dy++) {
            const yy = y + dy;
            if (yy >= sz) continue;
            const row = yy * sz;
            for (let dx = 0; dx < 2; dx++) {
              const xx = x + dx;
              if (xx >= sz) continue;
              const p4 = (row + xx) * 4;
              d[p4] = v; d[p4 + 1] = v1; d[p4 + 2] = v2;
            }
          }
          const hDelta = (rVal - 0.5) * 0.42;
          heightArr[y * sz + x] += hDelta;
          heightArr[y * sz + ((x + 1) % sz)] += hDelta * 0.6;
        }
        ctx.putImageData(img, 0, 0);

        for (let y = 0; y < sz; y++) {
          const ny = (y / sz) * Math.PI * 2;
          const cosNy2 = Math.cos(ny * 2);
          const row = y * sz;
          for (let x = 0; x < sz; x++) {
            const nx = (x / sz) * Math.PI * 2;
            const wave =
              Math.sin(nx * 2 + cosNy2) * 0.38
              + Math.sin(nx * 3 - ny * 2 + 1.4) * 0.32
              + Math.cos(nx + ny * 3 + 0.7) * 0.30;
            const wet = Math.max(0, Math.min(1, wave * 0.5 + 0.45));
            const idx = row + x;
            roughArr[idx] = 0.80 - wet * 0.28 + heightArr[idx] * 0.04;
            if (wet > 0.35) heightArr[idx] *= (1.0 - wet * 0.30);
          }
        }

        ctx.strokeStyle = "rgba(9,10,13,0.78)";
        ctx.lineWidth = 2.4;
        for (let cr = 0; cr < 8; cr++) {
          ctx.beginPath();
          let cx = rnd() * sz;
          let cy = rnd() * sz;
          ctx.moveTo(cx, cy);
          for (let s = 0; s < 12; s++) {
            const nx = cx + (rnd() - 0.5) * 44;
            const ny = cy + 16 + rnd() * 34;
            ctx.lineTo(nx, ny);
            for (let t = 0; t <= 16; t++) {
              const ix = ((Math.round(cx + (nx - cx) * (t / 16)) % sz) + sz) % sz;
              const iy = ((Math.round(cy + (ny - cy) * (t / 16)) % sz) + sz) % sz;
              heightArr[iy * sz + ix] -= 0.72;
              roughArr[iy * sz + ix] = Math.min(roughArr[iy * sz + ix], 0.36);
            }
            cx = nx;
            cy = ny;
          }
          ctx.stroke();
        }

        return {
          cCol: cCol,
          cNorm: buildNormalCanvasFromHeight(heightArr, sz, sz, 0.72),
          cRough: buildRoughCanvasFromArray(roughArr, sz, sz),
          albedoUpgraded: false,
          normUpgraded: false,
          roughUpgraded: false
        };
      };

      const bundle = PERF && PERF.sharedAssetCache
        ? PERF.sharedAssetCache.cacheCpuAsset("depot_asphalt_pbr_v1", buildBundle)
        : buildBundle();

      const map = wrapCachedCanvasTex(bundle.cCol, true, 14, 14);
      const normalMap = wrapCachedCanvasTex(bundle.cNorm, false, 14, 14);
      const roughnessMap = wrapCachedCanvasTex(bundle.cRough, false, 14, 14);

      const outPbr = { map: map, normalMap: normalMap, roughnessMap: roughnessMap, onAsphaltNormalReady: null };

      // Upgrade albedo, photogrammetric normal, and calibrated matte-satin roughness from CC0 Poly Haven asphalt_02 maps
      if (typeof Image !== "undefined") {
        if (!bundle.albedoUpgraded) {
          const ctx = bundle.cCol.getContext("2d");
          const albedoImg = new Image();
          albedoImg.onload = function () {
            ctx.drawImage(albedoImg, 0, 0, sz, sz);
            ctx.fillStyle = "rgba(10, 11, 14, 0.28)";
            ctx.fillRect(0, 0, sz, sz);
            bundle.albedoUpgraded = true;
            if (mounted) map.needsUpdate = true;
          };
          albedoImg.onerror = function () {
            const fallbackImg = new Image();
            fallbackImg.onload = function () {
              ctx.drawImage(fallbackImg, 0, 0, sz, sz);
              ctx.fillStyle = "rgba(10, 11, 14, 0.44)";
              ctx.fillRect(0, 0, sz, sz);
              bundle.albedoUpgraded = true;
              if (mounted) map.needsUpdate = true;
            };
            fallbackImg.src = "assets/act2_plates/asphalt_wet_parking.webp";
          };
          albedoImg.src = "assets/act2_plates/asphalt_02_albedo.webp";
        }

        if (!bundle.normUpgraded) {
          const normImg = new Image();
          normImg.onload = function () {
            const nCtx = bundle.cNorm.getContext("2d");
            nCtx.drawImage(normImg, 0, 0, sz, sz);
            bundle.normUpgraded = true;
            if (mounted) {
              normalMap.needsUpdate = true;
              if (typeof outPbr.onAsphaltNormalReady === "function") outPbr.onAsphaltNormalReady();
            }
          };
          normImg.src = "assets/act2_plates/asphalt_02_normal.webp";
        } else {
          // Already upgraded from previous mount: trigger callback cleanly on next microtask
          Promise.resolve().then(function () {
            if (mounted && typeof outPbr.onAsphaltNormalReady === "function") outPbr.onAsphaltNormalReady();
          });
        }

        if (!bundle.roughUpgraded) {
          const roughImg = new Image();
          roughImg.onload = function () {
            const rCtx = bundle.cRough.getContext("2d");
            rCtx.drawImage(roughImg, 0, 0, sz, sz);
            const rData = rCtx.getImageData(0, 0, sz, sz);
            const rd = rData.data;
            for (let i = 0; i < sz * sz; i++) {
              const p4 = i * 4;
              const rawR = rd[p4] / 255.0;
              const calR = Math.max(0.58, Math.min(0.88, 0.56 + rawR * 0.34));
              const rv = (calR * 255 + 0.5) | 0;
              rd[p4] = rd[p4 + 1] = rd[p4 + 2] = rv;
              rd[p4 + 3] = 255;
            }
            rCtx.putImageData(rData, 0, 0);
            bundle.roughUpgraded = true;
            if (mounted) roughnessMap.needsUpdate = true;
          };
          roughImg.src = "assets/act2_plates/asphalt_02_rough.webp";
        }
      }
      return outPbr;
    }

    function makeTruckWhitePatinaMaps() {
      const sz = 256;
      const c = document.createElement("canvas");
      c.width = sz;
      c.height = sz;
      const ctx = c.getContext("2d");
      // Subtle warm commercial contractor white with fine road-dust patina & lower-panel grime gradient
      const g = ctx.createLinearGradient(0, 0, 0, sz);
      g.addColorStop(0.00, "#d2d4d6");
      g.addColorStop(0.55, "#c5c6c4");
      g.addColorStop(0.84, "#a8a39a");
      g.addColorStop(1.00, "#878076");
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, sz, sz);
      const roughArr = new Float32Array(sz * sz);
      let s = 314159;
      function rnd() { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }
      for (let i = 0; i < 4500; i++) {
        const x = Math.floor(rnd() * sz);
        const y = Math.floor(rnd() * sz);
        const dust = y > sz * 0.62 ? (0.04 + rnd() * 0.10) : (0.015 + rnd() * 0.03);
        ctx.fillStyle = "rgba(74, 66, 56, " + dust.toFixed(3) + ")";
        ctx.fillRect(x, y, 2 + Math.floor(rnd() * 4), 2);
      }
      // Faint recessed commercial body panel seams
      ctx.strokeStyle = "rgba(42, 46, 52, 0.24)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(0, Math.floor(sz * 0.24));
      ctx.lineTo(sz, Math.floor(sz * 0.24));
      ctx.moveTo(Math.floor(sz * 0.5), 0);
      ctx.lineTo(Math.floor(sz * 0.5), sz);
      ctx.stroke();
      for (let y = 0; y < sz; y++) {
        const dustT = Math.max(0, (y / sz - 0.58) / 0.42);
        for (let x = 0; x < sz; x++) {
          roughArr[y * sz + x] = 0.24 + dustT * 0.34 + (rnd() - 0.5) * 0.04;
        }
      }
      const map = trackTex(new THREE.CanvasTexture(c));
      map.colorSpace = THREE.SRGBColorSpace;
      map.anisotropy = maxAniso;
      const roughnessMap = buildRoughTexFromArray(roughArr, sz, sz, 1, 1);
      return { map: map, roughnessMap: roughnessMap };
    }

    function makeChainLinkFenceTexture() {
      const sz = 128;
      const c = document.createElement("canvas");
      c.width = sz;
      c.height = sz;
      const ctx = c.getContext("2d");
      ctx.clearRect(0, 0, sz, sz);
      ctx.strokeStyle = "rgba(154, 162, 170, 0.62)";
      ctx.lineWidth = 1.6;
      const step = 16;
      for (let x = -sz; x <= sz * 2; x += step) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x + sz, sz);
        ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x - sz, sz);
        ctx.stroke();
      }
      const tex = trackTex(new THREE.CanvasTexture(c));
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
      tex.repeat.set(22, 2.2);
      tex.anisotropy = maxAniso;
      return tex;
    }

    function makeConcretePBRMaps() {
      const sz = 512;
      const PERF = getPerfApi();
      const buildBundle = function () {
        const c = document.createElement("canvas");
        c.width = sz;
        c.height = sz;
        const ctx = c.getContext("2d");
        const img = ctx.createImageData(sz, sz);
        const d = img.data;
        for (let i = 0; i < sz * sz * 4; i += 4) {
          d[i] = 124; d[i + 1] = 127; d[i + 2] = 130; d[i + 3] = 255;
        }

        const heightArr = new Float32Array(sz * sz);
        const roughArr = new Float32Array(sz * sz);
        roughArr.fill(0.88);

        let s = 44123;
        function rnd() { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }
        for (let i = 0; i < 12000; i++) {
          const x = (rnd() * sz) | 0;
          const y = (rnd() * sz) | 0;
          const rv = rnd();
          const v = (104 + rv * 36) | 0;
          const vb = v - 2;
          for (let dy = 0; dy < 2; dy++) {
            const yy = y + dy;
            if (yy >= sz) continue;
            const row = yy * sz;
            for (let dx = 0; dx < 4; dx++) {
              const xx = x + dx;
              if (xx >= sz) continue;
              const p4 = (row + xx) * 4;
              d[p4] = v; d[p4 + 1] = v; d[p4 + 2] = vb;
            }
          }
          heightArr[y * sz + x] += (rv - 0.5) * 0.35;
          roughArr[y * sz + x] = 0.80 + rv * 0.16;
        }
        ctx.putImageData(img, 0, 0);

        for (let y = 0; y < sz; y += 2) {
          const streak = Math.sin(y * 0.37) * 0.08;
          const row = y * sz;
          for (let x = 0; x < sz; x++) heightArr[row + x] += streak;
        }
        ctx.strokeStyle = "rgba(32,34,38,0.72)";
        ctx.lineWidth = 3;
        for (let gx = 0; gx <= sz; gx += 128) {
          ctx.beginPath(); ctx.moveTo(gx, 0); ctx.lineTo(gx, sz); ctx.stroke();
          const cx = gx % sz;
          for (let y = 0; y < sz; y++) {
            for (let dx = -1; dx <= 1; dx++) {
              heightArr[y * sz + ((cx + dx + sz) % sz)] -= 0.85;
            }
          }
        }
        ctx.beginPath(); ctx.moveTo(0, 256); ctx.lineTo(sz, 256); ctx.stroke();
        for (let x = 0; x < sz; x++) {
          for (let dy = -1; dy <= 1; dy++) heightArr[(256 + dy) * sz + x] -= 0.85;
        }
        return {
          cCol: c,
          cNorm: buildNormalCanvasFromHeight(heightArr, sz, sz, 1.5),
          cRough: buildRoughCanvasFromArray(roughArr, sz, sz),
          upgraded: false
        };
      };

      const bundle = PERF && PERF.sharedAssetCache
        ? PERF.sharedAssetCache.cacheCpuAsset("depot_concrete_pbr_v1", buildBundle)
        : buildBundle();

      const map = wrapCachedCanvasTex(bundle.cCol, true, 8, 2);
      const normalMap = wrapCachedCanvasTex(bundle.cNorm, false, 8, 2);
      const roughnessMap = wrapCachedCanvasTex(bundle.cRough, false, 8, 2);

      if (typeof Image !== "undefined" && !bundle.upgraded) {
        const ctx = bundle.cCol.getContext("2d");
        const pImg = new Image();
        pImg.onload = function () {
          ctx.globalAlpha = 0.72;
          ctx.drawImage(pImg, 0, 0, sz, sz);
          ctx.globalAlpha = 1.0;
          ctx.strokeStyle = "rgba(24,26,30,0.78)";
          ctx.lineWidth = 3;
          for (let gx = 0; gx <= sz; gx += 128) {
            ctx.beginPath(); ctx.moveTo(gx, 0); ctx.lineTo(gx, sz); ctx.stroke();
          }
          ctx.beginPath(); ctx.moveTo(0, 256); ctx.lineTo(sz, 256); ctx.stroke();
          bundle.upgraded = true;
          if (mounted) map.needsUpdate = true;
        };
        pImg.src = "assets/act2_plates/cinderblock_garage_wall.webp";
      }
      return { map: map, normalMap: normalMap, roughnessMap: roughnessMap };
    }

    function makeCorrugatedFacadePBRMaps(baseHex, ribCount, horizontal, repX, repY) {
      const sz = horizontal ? 256 : 512;
      const PERF = getPerfApi();
      const cacheKey = "depot_corrugated_" + baseHex + "_" + ribCount + "_" + (horizontal ? 1 : 0);
      const buildBundle = function () {
        const c = document.createElement("canvas");
        c.width = sz;
        c.height = sz;
        const ctx = c.getContext("2d");
        ctx.fillStyle = baseHex;
        ctx.fillRect(0, 0, sz, sz);

        const heightArr = new Float32Array(sz * sz);
        const roughArr = new Float32Array(sz * sz);
        let s = horizontal ? 71923 : 61417;
        function rnd() { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }

        for (let y = 0; y < sz; y++) {
          const row = y * sz;
          for (let x = 0; x < sz; x++) {
            const coord = horizontal ? y : x;
            const phase = (coord / sz) * ribCount * Math.PI * 2;
            const rib = Math.sin(phase) * 0.5 + 0.5;
            const grit = (rnd() - 0.5) * 0.14;
            heightArr[row + x] = rib * 0.85 + grit;
            roughArr[row + x] = (horizontal ? 0.42 : 0.62) + (1.0 - rib) * 0.16 + grit * 0.2;
          }
        }
        for (let i = 0; i < ribCount; i++) {
          const pos = (i / ribCount) * sz;
          const step = sz / ribCount;
          ctx.fillStyle = "rgba(14,18,24,0.18)";
          if (horizontal) ctx.fillRect(0, pos, sz, step * 0.38);
          else ctx.fillRect(pos, 0, step * 0.36, sz);
          ctx.fillStyle = "rgba(255,255,255,0.08)";
          if (horizontal) ctx.fillRect(0, pos + step * 0.5, sz, step * 0.22);
          else ctx.fillRect(pos + step * 0.48, 0, step * 0.20, sz);
        }
        return {
          cCol: c,
          cNorm: buildNormalCanvasFromHeight(heightArr, sz, sz, 1.7),
          cRough: buildRoughCanvasFromArray(roughArr, sz, sz),
          colUpgraded: false,
          normUpgraded: false,
          roughUpgraded: false
        };
      };

      const bundle = PERF && PERF.sharedAssetCache
        ? PERF.sharedAssetCache.cacheCpuAsset(cacheKey, buildBundle)
        : buildBundle();

      const map = wrapCachedCanvasTex(bundle.cCol, true, repX, repY);
      const normalMap = wrapCachedCanvasTex(bundle.cNorm, false, repX, repY);
      const roughnessMap = wrapCachedCanvasTex(bundle.cRough, false, repX, repY);

      if (!horizontal && typeof Image !== "undefined") {
        if (!bundle.colUpgraded) {
          const ctx = bundle.cCol.getContext("2d");
          const wImg = new Image();
          wImg.onload = function () {
            ctx.drawImage(wImg, 0, 0, sz, sz);
            bundle.colUpgraded = true;
            if (mounted) map.needsUpdate = true;
          };
          wImg.onerror = function () {
            const fbImg = new Image();
            fbImg.onload = function () {
              ctx.drawImage(fbImg, 0, 0, sz, sz);
              bundle.colUpgraded = true;
              if (mounted) map.needsUpdate = true;
            };
            fbImg.src = "assets/act2_plates/corrugated_warehouse_wall.webp";
          };
          wImg.src = "assets/act2_plates/corrugated_iron_02_albedo.webp";
        }
        if (!bundle.normUpgraded) {
          const nImg = new Image();
          nImg.onload = function () {
            const nCtx = bundle.cNorm.getContext("2d");
            nCtx.drawImage(nImg, 0, 0, sz, sz);
            bundle.normUpgraded = true;
            if (mounted) normalMap.needsUpdate = true;
          };
          nImg.src = "assets/act2_plates/corrugated_iron_02_normal.webp";
        }
        if (!bundle.roughUpgraded) {
          const rImg = new Image();
          rImg.onload = function () {
            const rCtx = bundle.cRough.getContext("2d");
            rCtx.drawImage(rImg, 0, 0, sz, sz);
            bundle.roughUpgraded = true;
            if (mounted) roughnessMap.needsUpdate = true;
          };
          rImg.src = "assets/act2_plates/corrugated_iron_02_rough.webp";
        }
      }
      return { map: map, normalMap: normalMap, roughnessMap: roughnessMap };
    }

    function makeWarehouseSignTexture() {
      const c = document.createElement("canvas");
      c.width = 1024;
      c.height = 256;
      const ctx = c.getContext("2d");
      const grad = ctx.createLinearGradient(0, 0, 0, 256);
      grad.addColorStop(0, "#d9561a");
      grad.addColorStop(1, "#b84412");
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, 1024, 256);

      ctx.strokeStyle = "#f2ebe1";
      ctx.lineWidth = 8;
      ctx.strokeRect(18, 18, 988, 220);

      ctx.fillStyle = "#f8f4ee";
      ctx.font = "900 78px 'Arial Black', Impact, sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText("HOME SUPPLY DEPOT", 512, 102);

      ctx.fillStyle = "#191c20";
      ctx.fillRect(160, 162, 704, 52);
      ctx.fillStyle = "#f4b956";
      ctx.font = "700 28px 'Segoe UI', Arial, sans-serif";
      ctx.fillText("LUMBER & CONTRACTOR EXIT  |  PRO LOADOUT", 512, 189);

      const tex = trackTex(new THREE.CanvasTexture(c));
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.anisotropy = 4;
      return tex;
    }

    function makeLumberPBRMaps() {
      const sz = 256;
      const c = document.createElement("canvas");
      c.width = sz;
      c.height = sz;
      const ctx = c.getContext("2d");
      ctx.fillStyle = "#bfa073";
      ctx.fillRect(0, 0, sz, sz);

      const heightArr = new Float32Array(sz * sz);
      // Stacked pine 2x4 courses with organic grain striations & shadow seams
      for (let row = 0; row < 12; row++) {
        const y0 = Math.floor(row * (sz / 12));
        const y1 = Math.floor((row + 1) * (sz / 12));
        const shade = 166 + ((row * 19) % 34);
        ctx.fillStyle = "rgb(" + shade + "," + Math.floor(shade * 0.80) + "," + Math.floor(shade * 0.56) + ")";
        ctx.fillRect(0, y0, sz, y1 - y0 - 2);
        // Subtle pine grain streaks
        ctx.strokeStyle = "rgba(92,62,28,0.22)";
        ctx.lineWidth = 1;
        for (let g = 0; g < 3; g++) {
          ctx.beginPath();
          const gy = y0 + 4 + g * 5;
          ctx.moveTo(0, gy);
          ctx.quadraticCurveTo(sz * 0.5, gy + ((row + g) % 2 === 0 ? 3 : -3), sz, gy);
          ctx.stroke();
        }
        ctx.fillStyle = "rgba(48,32,14,0.58)";
        ctx.fillRect(0, y1 - 2, sz, 2);
        for (let y = y0; y < y1; y++) {
          const seam = y >= y1 - 2 ? -0.9 : 0.0;
          for (let x = 0; x < sz; x++) {
            heightArr[y * sz + x] = seam + Math.sin(x * 0.08 + row * 1.7 + Math.sin(y * 0.4)) * 0.16;
          }
        }
      }
      // Black steel banding straps
      ctx.fillStyle = "#1d2126";
      ctx.fillRect(46, 0, 8, sz);
      ctx.fillRect(202, 0, 8, sz);

      const map = trackTex(new THREE.CanvasTexture(c));
      map.colorSpace = THREE.SRGBColorSpace;
      map.anisotropy = maxAniso;
      map.minFilter = THREE.LinearMipmapLinearFilter;
      const normalMap = buildNormalTexFromHeight(heightArr, sz, sz, 2.0, 1, 1);

      // Upgrade kiln-dried 2x4 pine lumber bundles in-place from real photographic lumber stack plate!
      if (typeof Image !== "undefined") {
        const lImg = new Image();
        lImg.onload = function () {
          if (!mounted) return;
          ctx.drawImage(lImg, 0, 0, sz, sz);
          ctx.fillStyle = "rgba(22,25,30,0.88)";
          ctx.fillRect(46, 0, 7, sz);
          ctx.fillRect(202, 0, 7, sz);
          const px = ctx.getImageData(0, 0, sz, sz).data;
          const hP = new Float32Array(sz * sz);
          for (let i = 0; i < sz * sz; i++) {
            const p4 = i * 4;
            hP[i] = (px[p4] * 0.299 + px[p4 + 1] * 0.587 + px[p4 + 2] * 0.114) / 255.0;
          }
          const nCtx = normalMap.image.getContext("2d");
          const nImg = nCtx.createImageData(sz, sz);
          const nd = nImg.data;
          for (let y = 0; y < sz; y++) {
            const ym = (y - 1 + sz) % sz, yp = (y + 1) % sz;
            for (let x = 0; x < sz; x++) {
              const xm = (x - 1 + sz) % sz, xp = (x + 1) % sz;
              const gx = (hP[y * sz + xp] - hP[y * sz + xm]) * 2.2;
              const gy = (hP[yp * sz + x] - hP[ym * sz + x]) * 2.2;
              const inv = 1.0 / Math.sqrt(gx * gx + gy * gy + 1.0);
              const idx = (y * sz + x) * 4;
              nd[idx] = Math.max(0, Math.min(255, Math.round((-gx * inv * 0.5 + 0.5) * 255)));
              nd[idx + 1] = Math.max(0, Math.min(255, Math.round((-gy * inv * 0.5 + 0.5) * 255)));
              nd[idx + 2] = Math.max(0, Math.min(255, Math.round((inv * 0.5 + 0.5) * 255)));
              nd[idx + 3] = 255;
            }
          }
          nCtx.putImageData(nImg, 0, 0);
          map.needsUpdate = true;
          normalMap.needsUpdate = true;
        };
        lImg.src = "assets/act2_plates/raw_pine_lumber_stack.webp";
      }
      return { map: map, normalMap: normalMap };
    }

    function makeSodiumConeTexture() {
      const c = document.createElement("canvas");
      c.width = 64;
      c.height = 256;
      const ctx = c.getContext("2d");
      const g = ctx.createLinearGradient(0, 0, 0, 256);
      g.addColorStop(0.0, "rgba(255,212,138,0.55)");
      g.addColorStop(0.28, "rgba(255,186,96,0.22)");
      g.addColorStop(0.75, "rgba(255,168,78,0.06)");
      g.addColorStop(1.0, "rgba(255,160,68,0.0)");
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, 64, 256);
      const tex = trackTex(new THREE.CanvasTexture(c));
      tex.colorSpace = THREE.SRGBColorSpace;
      return tex;
    }

    function makeUnderbodyAoTexture() {
      // Soft radial feathered organic chassis penumbra + 4 tight rubber tire-contact footprints (ZERO stark rectangular edge!)
      const c = document.createElement("canvas");
      c.width = 256;
      c.height = 512;
      const ctx = c.getContext("2d");
      ctx.clearRect(0, 0, 256, 512);

      // 1. Wide feathered organic chassis ambient occlusion shadow centered cleanly at (128, 128) BEFORE scale(1, 2)!
      ctx.save();
      ctx.scale(1.0, 2.0);
      const outer = ctx.createRadialGradient(128, 128, 12, 128, 128, 114);
      outer.addColorStop(0.00, "rgba(4,5,8,0.72)");
      outer.addColorStop(0.42, "rgba(5,6,9,0.54)");
      outer.addColorStop(0.72, "rgba(6,7,10,0.22)");
      outer.addColorStop(0.90, "rgba(6,7,10,0.05)");
      outer.addColorStop(1.00, "rgba(6,7,10,0.00)");
      ctx.fillStyle = outer;
      ctx.fillRect(0, 0, 256, 256);
      ctx.restore();

      // 2. Deeper tight inner axle/undercarriage shadow core strictly within wheelbase footprint
      ctx.save();
      ctx.scale(1.0, 2.0);
      const core = ctx.createRadialGradient(128, 128, 6, 128, 128, 78);
      core.addColorStop(0.00, "rgba(2,3,5,0.58)");
      core.addColorStop(0.55, "rgba(3,4,6,0.34)");
      core.addColorStop(1.00, "rgba(3,4,6,0.00)");
      ctx.fillStyle = core;
      ctx.fillRect(0, 0, 256, 256);
      ctx.restore();

      // 3. Four tight dark rubber tire-to-asphalt contact footprints directly under front & rear wheels
      const wheelSpots = [[62, 134], [194, 134], [62, 378], [194, 378]];
      for (let i = 0; i < wheelSpots.length; i++) {
        const wx = wheelSpots[i][0];
        const wy = wheelSpots[i][1];
        const wg = ctx.createRadialGradient(wx, wy, 4, wx, wy, 36);
        wg.addColorStop(0.00, "rgba(2,2,4,0.82)");
        wg.addColorStop(0.48, "rgba(3,3,5,0.45)");
        wg.addColorStop(1.00, "rgba(3,3,5,0.00)");
        ctx.fillStyle = wg;
        ctx.beginPath();
        ctx.ellipse(wx, wy, 30, 42, 0, 0, Math.PI * 2);
        ctx.fill();
      }

      const tex = trackTex(new THREE.CanvasTexture(c));
      tex.colorSpace = THREE.SRGBColorSpace;
      return tex;
    }

    function makeHorizonBackdropTexture() {
      const w = 1536;
      const h = 512;
      const c = document.createElement("canvas");
      c.width = w;
      c.height = h;
      const ctx = c.getContext("2d");
      // Warm dawn horizon fallback until DSLR WebP plate decodes
      const g = ctx.createLinearGradient(0, 0, 0, h);
      g.addColorStop(0.00, "rgba(40,65,102,0.0)");
      g.addColorStop(0.24, "rgba(182,126,90,0.85)");
      g.addColorStop(0.56, "rgba(242,168,92,1.0)");
      g.addColorStop(0.70, "rgba(28,34,28,1.0)");
      g.addColorStop(1.00, "rgba(20,22,26,1.0)");
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, w, h);

      const tex = trackTex(new THREE.CanvasTexture(c));
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.wrapS = THREE.RepeatWrapping;
      tex.wrapT = THREE.ClampToEdgeWrapping;
      tex.repeat.set(3, 1);
      tex.anisotropy = maxAniso;
      tex.minFilter = THREE.LinearMipmapLinearFilter;

      if (typeof Image !== "undefined") {
        const hImg = new Image();
        hImg.onload = function () {
          if (!mounted) return;
          ctx.clearRect(0, 0, w, h);
          // Mirror-tile horizontally (left half normal, right half mirrored) for 100% seamless 360-deg wrap!
          const halfW = w * 0.5;
          ctx.drawImage(hImg, 0, 0, halfW, h);
          ctx.save();
          ctx.translate(w, 0);
          ctx.scale(-1, 1);
          ctx.drawImage(hImg, 0, 0, halfW, h);
          ctx.restore();
          // Soft golden-dawn atmospheric mist over the lower lot-to-horizon join so ZERO hard seam separates asphalt & backdrop!
          const horizonMist = ctx.createLinearGradient(0, h * 0.56, 0, h);
          horizonMist.addColorStop(0.00, "rgba(182, 134, 96, 0.00)");
          horizonMist.addColorStop(0.36, "rgba(128, 98, 78, 0.34)");
          horizonMist.addColorStop(0.68, "rgba(54, 48, 46, 0.72)");
          horizonMist.addColorStop(1.00, "rgba(38, 36, 38, 0.96)");
          ctx.fillStyle = horizonMist;
          ctx.fillRect(0, h * 0.56, w, h * 0.44);
          // Softly feather very top sky edge into the golden sunrise dome
          ctx.globalCompositeOperation = "destination-in";
          const fade = ctx.createLinearGradient(0, 0, 0, h);
          fade.addColorStop(0.00, "rgba(255,255,255,0.0)");
          fade.addColorStop(0.18, "rgba(255,255,255,1.0)");
          fade.addColorStop(1.00, "rgba(255,255,255,1.0)");
          ctx.fillStyle = fade;
          ctx.fillRect(0, 0, w, h);
          ctx.globalCompositeOperation = "source-over";
          tex.needsUpdate = true;
        };
        hImg.src = "assets/act2_plates/depot_lot_horizon_backdrop.webp";
      }
      return tex;
    }

    function makeSteamSpriteTexture() {
      const c = document.createElement("canvas");
      c.width = 128;
      c.height = 128;
      const ctx = c.getContext("2d");
      const g = ctx.createRadialGradient(64, 64, 6, 64, 64, 60);
      g.addColorStop(0, "rgba(255,244,228,0.65)");
      g.addColorStop(0.45, "rgba(245,232,216,0.26)");
      g.addColorStop(1, "rgba(245,232,216,0)");
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, 128, 128);
      const tex = trackTex(new THREE.CanvasTexture(c));
      tex.colorSpace = THREE.SRGBColorSpace;
      return tex;
    }

    // Dedicated 6:30 AM Golden-Dawn Detroit Sky PMREM (NaN-proof MeshBasicMaterial studio box, zero leaks!)
    function buildDawnPMREM() {
      const pmrem = new THREE.PMREMGenerator(renderer);
      pmrem.compileEquirectangularShader();
      const envScene = new THREE.Scene();
      envScene.background = new THREE.Color("#526382");

      const tmpGeos = [];
      const tmpMats = [];
      function addEnvPlane(w, h, colorHex, x, y, z, rx, ry) {
        const g = new THREE.PlaneGeometry(w, h);
        const m = new THREE.MeshBasicMaterial({ color: colorHex, side: THREE.DoubleSide });
        const mesh = new THREE.Mesh(g, m);
        mesh.position.set(x, y, z);
        if (rx) mesh.rotation.x = rx;
        if (ry) mesh.rotation.y = ry;
        envScene.add(mesh);
        tmpGeos.push(g);
        tmpMats.push(m);
      }

      // Cool Detroit 6:30 AM dawn sky dome ceiling
      addEnvPlane(30, 30, 0x628bc4, 0, 10, 0, Math.PI / 2, 0);
      // Warm golden-amber eastern sunrise wall (+X) & brilliant sun disk reflection
      addEnvPlane(26, 12, 0xf2a04e, 12, 3.0, 0, 0, -Math.PI / 2);
      addEnvPlane(9, 5.5, 0xfff0be, 11.4, 3.4, -3, 0, -Math.PI / 2);
      // Warm sodium parking-lot lamp highlight strips for wet asphalt specular bounce
      addEnvPlane(2.4, 1.2, 0xffc670, -6.0, 6.2, 5.0, Math.PI / 2, 0);
      addEnvPlane(2.4, 1.2, 0xffc670, 6.0, 6.2, 5.0, Math.PI / 2, 0);
      // Soft rose/amber north-south dawn horizon fill
      addEnvPlane(26, 10, 0xc47e58, 0, 2.8, -12, 0, 0);
      addEnvPlane(26, 10, 0xa87460, 0, 2.8, 12, 0, Math.PI);
      // Cool twilight slate western bounce (-X)
      addEnvPlane(26, 12, 0x425676, -12, 3.0, 0, 0, Math.PI / 2);
      // Weathered dark damp asphalt ground bounce
      addEnvPlane(30, 30, 0x262422, 0, -6, 0, -Math.PI / 2, 0);

      const rt = pmrem.fromScene(envScene, 0.028);
      for (let i = 0; i < tmpGeos.length; i++) tmpGeos[i].dispose();
      for (let i = 0; i < tmpMats.length; i++) tmpMats[i].dispose();
      pmrem.dispose();
      return rt;
    }

    // ===================== Build 6:30 AM Home Depot Parking Lot World =====================
    function buildEnvironment() {
      const env = new THREE.Group();
      env.name = "depot_lot_env";

      // 1. Moody 6:30 AM Detroit Golden Sunrise Sky Dome (bright golden horizon visible over warehouse roofline)
      const skyGeo = trackGeo(new THREE.SphereGeometry(95, 32, 20));
      const skyMat = trackMat(new THREE.ShaderMaterial({
        side: THREE.BackSide,
        depthWrite: false,
        fog: false,
        uniforms: {
          uZenith: { value: new THREE.Color("#284166") },
          uMidSky: { value: new THREE.Color("#8a6a6e") },
          uHorizon: { value: new THREE.Color("#f5a654") },
          uGround: { value: new THREE.Color("#2a2428") },
          uSunDir: { value: new THREE.Vector3(0.68, 0.24, -0.69).normalize() }
        },
        vertexShader: "varying vec3 vW; void main(){ vW = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
        fragmentShader: [
          "uniform vec3 uZenith; uniform vec3 uMidSky; uniform vec3 uHorizon; uniform vec3 uGround; uniform vec3 uSunDir;",
          "varying vec3 vW;",
          "void main(){",
          "  vec3 d = normalize(vW);",
          "  float h = max(d.y, 0.0);",
          "  vec3 col = mix(uHorizon, uMidSky, smoothstep(0.0, 0.26, h));",
          "  col = mix(col, uZenith, smoothstep(0.20, 0.72, h));",
          "  float sd = max(dot(d, uSunDir), 0.0001);",
          "  col += vec3(1.15, 0.68, 0.28) * pow(sd, 8.0) * 0.92;",
          "  col += vec3(1.8, 1.4, 0.85) * smoothstep(0.994, 0.999, sd);",
          "  float band = sin(d.x * 11.0 + d.z * 7.0) * sin(d.y * 26.0) * 0.5 + 0.5;",
          "  col += vec3(0.36, 0.18, 0.09) * band * smoothstep(0.05, 0.22, h) * (1.0 - smoothstep(0.24, 0.48, h)) * 0.42;",
          "  if (d.y < 0.0) col = mix(uHorizon * 0.48, uGround, smoothstep(0.0, 0.18, -d.y));",
          "  gl_FragColor = vec4(col, 1.0);",
          "}"
        ].join("\n")
      }));
      const skyMesh = new THREE.Mesh(skyGeo, skyMat);
      skyMesh.userData.noMerge = true;
      skyMesh.userData.disableFrustumCull = true;
      env.add(skyMesh);

      // Shared calibrated photorealistic PBR materials (CC0 Poly Haven asphalt_02 & corrugated_iron_02 albedo + normal + roughness)
      const asphaltPbr = makeAsphaltPBRMaps();
      const concretePbr = makeConcretePBRMaps();
      const facadePbr = makeCorrugatedFacadePBRMaps("#63686f", 8, false, 9, 2.2);
      const rollupPbr = makeCorrugatedFacadePBRMaps("#9da4ac", 10, true, 1, 1.5);
      const signTex = makeWarehouseSignTexture();
      signTex.anisotropy = maxAniso;
      const lumberPbr = makeLumberPBRMaps();
      lumberPbr.map.anisotropy = maxAniso;
      const sodiumConeTex = makeSodiumConeTexture();
      const steamTex = makeSteamSpriteTexture();
      const contactAoTex = makeContactAoTexture();
      const contactAoMat = trackMat(new THREE.MeshBasicMaterial({
        map: contactAoTex,
        transparent: true,
        opacity: 0.78,
        depthWrite: false
      }));
      const aoPlaneGeo = trackGeo(new THREE.PlaneGeometry(1, 1));
      depotAoPlaneGeo = aoPlaneGeo;
      depotContactAoMat = contactAoMat;
      function addContactAo(parentObj, x, y, z, w, d) {
        const m = new THREE.Mesh(aoPlaneGeo, contactAoMat);
        m.rotation.x = -Math.PI * 0.5;
        m.position.set(x, y, z);
        m.scale.set(w, d, 1);
        parentObj.add(m);
      }

      const asphaltMat = trackMat(new THREE.MeshStandardMaterial({
        map: asphaltPbr.map,
        normalMap: asphaltPbr.normalMap,
        normalScale: new THREE.Vector2(0.14, 0.14),
        roughnessMap: asphaltPbr.roughnessMap,
        roughness: 1.0,
        metalness: 0.01,
        envMapIntensity: 0.24
      }));
      asphaltPbr.onAsphaltNormalReady = function () {
        if (asphaltMat && asphaltMat.normalScale) asphaltMat.normalScale.set(0.62, 0.62);
      };
      const concreteMat = trackMat(new THREE.MeshStandardMaterial({
        map: concretePbr.map,
        normalMap: concretePbr.normalMap,
        normalScale: new THREE.Vector2(0.72, 0.72),
        roughnessMap: concretePbr.roughnessMap,
        roughness: 1.0,
        metalness: 0.02,
        envMapIntensity: 0.42
      }));
      const paintYellow = trackMat(new THREE.MeshStandardMaterial({ color: 0xc99c34, normalMap: concretePbr.normalMap, normalScale: new THREE.Vector2(0.30, 0.30), roughness: 0.78, metalness: 0.02, envMapIntensity: 0.25 }));
      const depotOrange = trackMat(new THREE.MeshStandardMaterial({
        color: 0xc94e18,
        normalMap: facadePbr.normalMap,
        normalScale: new THREE.Vector2(0.72, 0.72),
        roughnessMap: facadePbr.roughnessMap,
        roughness: 0.68,
        metalness: 0.24,
        envMapIntensity: 0.56
      }));
      const wallGray = trackMat(new THREE.MeshStandardMaterial({
        color: 0xd0d4da,
        map: facadePbr.map,
        normalMap: facadePbr.normalMap,
        normalScale: new THREE.Vector2(1.15, 1.15),
        roughnessMap: facadePbr.roughnessMap,
        roughness: 1.0,
        metalness: 0.34,
        envMapIntensity: 0.58
      }));
      const canopySoffitMat = trackMat(new THREE.MeshStandardMaterial({
        color: 0x6c737c,
        map: facadePbr.map,
        normalMap: facadePbr.normalMap,
        normalScale: new THREE.Vector2(1.05, 1.05),
        roughnessMap: facadePbr.roughnessMap,
        roughness: 1.0,
        metalness: 0.44,
        envMapIntensity: 0.62
      }));
      const wallTrim = trackMat(new THREE.MeshStandardMaterial({ color: 0x2c323a, roughness: 0.50, metalness: 0.50, envMapIntensity: 0.58 }));
      const rollupMat = trackMat(new THREE.MeshStandardMaterial({
        map: rollupPbr.map,
        normalMap: rollupPbr.normalMap,
        normalScale: new THREE.Vector2(0.85, 0.85),
        roughnessMap: rollupPbr.roughnessMap,
        roughness: 1.0,
        metalness: 0.58,
        envMapIntensity: 0.72
      }));
      const darkInterior = trackMat(new THREE.MeshStandardMaterial({ color: 0x2a2118, emissive: 0x5c3e1e, emissiveIntensity: 0.46, roughness: 0.90 }));
      const glassMat = trackMat(new THREE.MeshPhysicalMaterial({ color: 0x101822, roughness: 0.05, metalness: 0.25, clearcoat: 1.0, clearcoatRoughness: 0.05, envMapIntensity: 1.45 }));
      const bollardYellow = trackMat(new THREE.MeshStandardMaterial({ color: 0xd9a126, roughness: 0.44, metalness: 0.22, envMapIntensity: 0.45 }));
      const lumberMat = trackMat(new THREE.MeshStandardMaterial({
        map: lumberPbr.map,
        normalMap: lumberPbr.normalMap,
        normalScale: new THREE.Vector2(0.75, 0.75),
        roughness: 0.84,
        metalness: 0.02,
        envMapIntensity: 0.24
      }));
      const lumberAltMat = trackMat(new THREE.MeshStandardMaterial({
        color: 0xe6d4b8,
        map: lumberPbr.map,
        normalMap: lumberPbr.normalMap,
        normalScale: new THREE.Vector2(0.70, 0.70),
        roughness: 0.86,
        metalness: 0.02,
        envMapIntensity: 0.22
      }));
      const undercarriageMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x121417, roughness: 0.94, metalness: 0.22, envMapIntensity: 0.14 }));
      const underbodyAoMat = trackMat(new THREE.MeshBasicMaterial({
        map: makeUnderbodyAoTexture(),
        transparent: true,
        opacity: 0.88,
        depthWrite: false,
        polygonOffset: true,
        polygonOffsetFactor: -1,
        polygonOffsetUnits: -1
      }));
      const palletMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x6b5236, normalMap: lumberPbr.normalMap, normalScale: new THREE.Vector2(0.45, 0.45), roughness: 0.90, metalness: 0.02 }));
      const steelPoleMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x2f353d, roughness: 0.42, metalness: 0.78, envMapIntensity: 0.72 }));
      const sodiumGlowMat = trackMat(new THREE.MeshStandardMaterial({ color: 0xffd089, emissive: 0xffa63d, emissiveIntensity: 2.4, roughness: 0.20 }));
      const awningLampMat = trackMat(new THREE.MeshStandardMaterial({ color: 0xfff0d4, emissive: 0xffd699, emissiveIntensity: 1.8, roughness: 0.22 }));
      const signMat = trackMat(new THREE.MeshStandardMaterial({ map: signTex, roughness: 0.46, metalness: 0.10, envMapIntensity: 0.45 }));
      const cartOrange = trackMat(new THREE.MeshStandardMaterial({ color: 0xd65319, roughness: 0.44, metalness: 0.50, envMapIntensity: 0.55 }));
      const tireMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x17191c, roughness: 0.88, metalness: 0.04 }));
      const rimMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x9aa4af, roughness: 0.26, metalness: 0.88, envMapIntensity: 0.95 }));
      const truckWhitePbr = makeTruckWhitePatinaMaps();
      const truckNavy = trackMat(new THREE.MeshPhysicalMaterial({ color: 0x203248, roughness: 0.28, metalness: 0.56, clearcoat: 0.90, clearcoatRoughness: 0.12, envMapIntensity: 1.15 }));
      const truckWhite = trackMat(new THREE.MeshPhysicalMaterial({
        color: 0xd4d5d2,
        map: truckWhitePbr.map,
        roughnessMap: truckWhitePbr.roughnessMap,
        roughness: 0.92,
        metalness: 0.22,
        clearcoat: 0.84,
        clearcoatRoughness: 0.18,
        envMapIntensity: 0.90
      }));
      const chromeMat = trackMat(new THREE.MeshStandardMaterial({ color: 0xb8c0c8, roughness: 0.16, metalness: 0.94, envMapIntensity: 1.15 }));
      const headlightMat = trackMat(new THREE.MeshStandardMaterial({ color: 0xfff4d6, emissive: 0xffdf99, emissiveIntensity: 1.6, roughness: 0.16 }));
      const taillightRubyMat = trackMat(new THREE.MeshPhysicalMaterial({ color: 0x7c0e0c, emissive: 0x6a0c08, emissiveIntensity: 0.42, roughness: 0.14, metalness: 0.05, clearcoat: 0.95, envMapIntensity: 0.9 }));
      const taillightAmberMat = trackMat(new THREE.MeshPhysicalMaterial({ color: 0xb05a10, emissive: 0x6c3206, emissiveIntensity: 0.28, roughness: 0.18, metalness: 0.05, clearcoat: 0.90 }));
      const taillightReverseMat = trackMat(new THREE.MeshPhysicalMaterial({ color: 0xcfd6de, roughness: 0.16, metalness: 0.08, clearcoat: 0.90 }));
      const clipBoardMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x6c747e, roughness: 0.42, metalness: 0.76 }));
      const clipPaperMat = trackMat(new THREE.MeshStandardMaterial({ color: 0xe6e2d8, roughness: 0.88, metalness: 0.0 }));
      const cupMat = trackMat(new THREE.MeshStandardMaterial({ color: 0xdcd6cb, roughness: 0.78, metalness: 0.02 }));
      const lidMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x1d2024, roughness: 0.68, metalness: 0.04 }));
      const thermosMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x264b3b, roughness: 0.42, metalness: 0.52 }));

      // 2. Seamless Circular Weathered Asphalt Parking Lot Ground (r=47m meeting the 46m DSLR sunrise horizon cylinder!)
      const ground = new THREE.Mesh(trackGeo(new THREE.CircleGeometry(47, 48)), asphaltMat);
      ground.rotation.x = -Math.PI * 0.5;
      ground.position.set(0, 0, 2);
      ground.receiveShadow = true;
      env.add(ground);

      // Faded yellow parking-stall lines + pro contractor loading zone stripes across the wet asphalt
      const stripeGeo = trackGeo(new THREE.PlaneGeometry(0.14, 5.6));
      for (let i = -4; i <= 4; i++) {
        const line = new THREE.Mesh(stripeGeo, paintYellow);
        line.rotation.x = -Math.PI * 0.5;
        line.position.set(i * 3.1 - 1.5, 0.006, 0.2);
        env.add(line);
      }
      // Cross-walk / Pro loading zone stripe right along the curb edge
      const curbStripe = new THREE.Mesh(trackGeo(new THREE.PlaneGeometry(34, 0.16)), paintYellow);
      curbStripe.rotation.x = -Math.PI * 0.5;
      curbStripe.position.set(0, 0.007, -4.55);
      env.add(curbStripe);

      // Concrete Sidewalk Apron & Raised Curb tucked cleanly under the warehouse canopy (exposing rich wet dawn asphalt!)
      const sidewalk = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(36, 0.15, 4.4)), concreteMat);
      sidewalk.position.set(0, 0.075, -7.7);
      sidewalk.receiveShadow = true;
      env.add(sidewalk);

      const yellowCurb = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(36, 0.155, 0.24)), paintYellow);
      yellowCurb.position.set(0, 0.078, -5.52);
      yellowCurb.receiveShadow = true;
      env.add(yellowCurb);

      // Concrete parking wheel stops strictly perpendicular inside EMPTY parking stalls ONLY (ZERO crooked/clipping stops under truck!)
      // Parking stall boundaries are at i * 3.1 - 1.5, so exact empty stall centers are x = -12.35, -9.25, +9.35 at stall head z = -2.35.
      const wheelStopGeo = trackGeo(new THREE.CylinderGeometry(0.065, 0.105, 1.78, 4));
      [-12.35, -9.25, 9.35].forEach(function (wsX) {
        const stop = new THREE.Mesh(wheelStopGeo, concreteMat);
        stop.rotation.z = Math.PI * 0.5;
        stop.rotation.x = Math.PI * 0.25;
        stop.scale.set(1.0, 1.0, 0.85);
        stop.position.set(wsX, 0.058, -2.35);
        stop.castShadow = true;
        stop.receiveShadow = true;
        env.add(stop);
        addContactAo(env, wsX, 0.008, -2.35, 2.02, 0.34);
      });

      // Distant perimeter concrete curb & galvanized chain-link fence framing the far lot edge into sunrise mist!
      const fenceTex = makeChainLinkFenceTexture();
      const fenceMeshMat = trackMat(new THREE.MeshStandardMaterial({
        map: fenceTex,
        transparent: true,
        opacity: 0.78,
        roughness: 0.45,
        metalness: 0.72,
        side: THREE.DoubleSide,
        depthWrite: false
      }));
      const galvMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x7e858c, roughness: 0.42, metalness: 0.82, envMapIntensity: 0.70 }));
      // Far-left lot perimeter curb & fence along x = -17.5 (framing the dawn horizon behind the flatbed truck!)
      const perimCurbL = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.32, 0.16, 32.0)), concreteMat);
      perimCurbL.position.set(-17.5, 0.08, 3.0);
      perimCurbL.receiveShadow = true;
      env.add(perimCurbL);
      const fenceFabricL = new THREE.Mesh(trackGeo(new THREE.PlaneGeometry(32.0, 2.15)), fenceMeshMat);
      fenceFabricL.rotation.y = Math.PI * 0.5;
      fenceFabricL.position.set(-17.5, 1.24, 3.0);
      env.add(fenceFabricL);
      const topRailL = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.024, 0.024, 32.0, 8)), galvMat);
      topRailL.rotation.x = Math.PI * 0.5;
      topRailL.position.set(-17.5, 2.30, 3.0);
      env.add(topRailL);
      const fencePostGeo = trackGeo(new THREE.CylinderGeometry(0.032, 0.032, 2.28, 8));
      for (let fz = -12.0; fz <= 18.0; fz += 3.0) {
        const fp = new THREE.Mesh(fencePostGeo, galvMat);
        fp.position.set(-17.5, 1.22, fz);
        env.add(fp);
      }

      // 3. Monumental HOME SUPPLY DEPOT Warehouse Facade (signboard raised cleanly above canopy roofline!)
      const mainWall = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(30, 7.4, 1.2)), wallGray);
      mainWall.position.set(0, 3.7, -10.3);
      mainWall.receiveShadow = true;
      env.add(mainWall);

      // Vertical architectural pilasters
      const pilasterGeo = trackGeo(new THREE.BoxGeometry(0.45, 7.4, 0.35));
      for (let px = -14; px <= 14; px += 4) {
        const p = new THREE.Mesh(pilasterGeo, wallTrim);
        p.position.set(px, 3.7, -9.65);
        p.castShadow = true;
        env.add(p);
      }

      // Iconic Burnt-Orange Upper Fascia Band
      const fascia = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(30.4, 1.85, 0.65)), depotOrange);
      fascia.position.set(0, 6.55, -9.55);
      fascia.castShadow = true;
      env.add(fascia);

      // Crisp Branded Signboard: HOME SUPPLY DEPOT | LUMBER & CONTRACTOR EXIT (100% visible above canopy!)
      const signBoard = new THREE.Mesh(trackGeo(new THREE.PlaneGeometry(11.0, 2.65)), signMat);
      signBoard.position.set(0, 6.65, -9.18);
      env.add(signBoard);

      // Protruding Contractor Canopy / Corrugated Steel Soffit Awning + Underside Glowing Downlights
      const canopy = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(22.0, 0.32, 4.2)), canopySoffitMat);
      canopy.position.set(0, 4.35, -7.75);
      canopy.castShadow = true;
      canopy.receiveShadow = true;
      env.add(canopy);
      const canopyTrim = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(22.1, 0.36, 0.14)), depotOrange);
      canopyTrim.position.set(0, 4.35, -5.65);
      env.add(canopyTrim);

      // Steel canopy columns + glowing recessed soffit lamps
      const colGeo = trackGeo(new THREE.BoxGeometry(0.24, 4.2, 0.24));
      [-9.8, -4.8, 4.8, 9.8].forEach(function (cx) {
        const col = new THREE.Mesh(colGeo, depotOrange);
        col.position.set(cx, 2.25, -5.85);
        col.castShadow = true;
        env.add(col);
      });
      // Recessed Beveled Industrial Vapor-Tight Canopy Light Fixtures (replaces flat white emissive cards!)
      const fixtureHousingGeo = trackGeo(new THREE.BoxGeometry(1.18, 0.085, 0.34));
      const fixtureBevelGeo = trackGeo(new THREE.BoxGeometry(1.12, 0.036, 0.28));
      const fixtureCavityGeo = trackGeo(new THREE.BoxGeometry(1.04, 0.024, 0.21));
      const fixtureLensGeo = trackGeo(new THREE.CylinderGeometry(0.072, 0.088, 1.00, 12, 1, false, 0, Math.PI));
      const fixtureLatchGeo = trackGeo(new THREE.BoxGeometry(0.028, 0.036, 0.36));
      const fixtureStemGeo = trackGeo(new THREE.CylinderGeometry(0.016, 0.016, 0.14, 8));
      const reflectorMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x8a929a, roughness: 0.34, metalness: 0.82 }));
      const vaporLensMat = trackMat(new THREE.MeshPhysicalMaterial({
        color: 0xfff0d4,
        emissive: 0xffd28e,
        emissiveIntensity: 1.45,
        roughness: 0.34,
        metalness: 0.0,
        clearcoat: 0.65,
        clearcoatRoughness: 0.24
      }));
      [-7.2, -2.4, 2.4, 7.2].forEach(function (lx) {
        const fix = new THREE.Group();
        fix.position.set(lx, 4.18, -7.2);
        // Dark anodized cast-aluminum recessed outer body + beveled collar frame
        const housing = new THREE.Mesh(fixtureHousingGeo, wallTrim);
        fix.add(housing);
        const bevelFrame = new THREE.Mesh(fixtureBevelGeo, undercarriageMat);
        bevelFrame.position.y = -0.052;
        fix.add(bevelFrame);
        // Recessed aluminum reflector trough
        const cavity = new THREE.Mesh(fixtureCavityGeo, reflectorMat);
        cavity.position.y = -0.058;
        fix.add(cavity);
        // Frosted curved polycarbonate vapor-tight lens recessed inside housing
        const lens = new THREE.Mesh(fixtureLensGeo, vaporLensMat);
        lens.rotation.z = Math.PI * 0.5;
        lens.rotation.x = Math.PI;
        lens.position.y = -0.056;
        fix.add(lens);
        // Stainless vapor-tight side latch clips & overhead conduit hanger stems
        [-0.38, 0.0, 0.38].forEach(function (cx) {
          const latch = new THREE.Mesh(fixtureLatchGeo, rimMat);
          latch.position.set(cx, -0.044, 0);
          fix.add(latch);
        });
        [-0.42, 0.42].forEach(function (sx) {
          const stem = new THREE.Mesh(fixtureStemGeo, steelPoleMat);
          stem.position.set(sx, 0.08, 0);
          fix.add(stem);
        });
        env.add(fix);
      });

      // Two Large Steel Roll-Up Lumber Doors (left cracked open showing warm warehouse depth!)
      function addRollupBay(bx, openAmt) {
        const frame = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(4.2, 3.85, 0.22)), wallTrim);
        frame.position.set(bx, 2.08, -9.62);
        env.add(frame);
        const inside = new THREE.Mesh(trackGeo(new THREE.PlaneGeometry(3.8, 3.6)), darkInterior);
        inside.position.set(bx, 1.95, -9.68);
        env.add(inside);
        const doorH = Math.max(0.7, 3.55 * (1.0 - openAmt));
        const door = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(3.82, doorH, 0.12)), rollupMat);
        door.position.set(bx, 3.72 - doorH * 0.5, -9.56);
        door.castShadow = true;
        env.add(door);
      }
      addRollupBay(-6.4, 0.52);
      addRollupBay(6.4, 0.12);

      // Sliding Glass Contractor Entrance Doors in center
      const glassFrame = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(4.4, 2.95, 0.20)), wallTrim);
      glassFrame.position.set(0, 1.62, -9.62);
      env.add(glassFrame);
      const glassPane = new THREE.Mesh(trackGeo(new THREE.PlaneGeometry(3.9, 2.65)), glassMat);
      glassPane.position.set(0, 1.56, -9.50);
      env.add(glassPane);

      // Yellow Safety Bollards flanking entrances + tight grounded base Contact-AO
      const bolGeo = trackGeo(new THREE.CylinderGeometry(0.085, 0.085, 1.05, 12));
      const bolCapGeo = trackGeo(new THREE.SphereGeometry(0.085, 12, 8, 0, Math.PI * 2, 0, Math.PI * 0.5));
      [-8.7, -4.1, -2.5, 2.5, 4.1, 8.7].forEach(function (bx) {
        const b = new THREE.Mesh(bolGeo, bollardYellow);
        b.position.set(bx, 0.68, -5.65);
        b.castShadow = true;
        env.add(b);
        const cap = new THREE.Mesh(bolCapGeo, bollardYellow);
        cap.position.set(bx, 1.205, -5.65);
        env.add(cap);
        addContactAo(env, bx, 0.154, -5.65, 0.44, 0.44);
      });

      // 4. Stacked Pine 2x4 Timber Pallets under Contractor Awning
      function addLumberStack(lx, lz, tiers, rotY) {
        const st = new THREE.Group();
        st.position.set(lx, 0.15, lz);
        st.rotation.y = rotY || 0;
        const pal = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.45, 0.14, 1.15)), palletMat);
        pal.position.y = 0.07;
        pal.castShadow = true;
        pal.receiveShadow = true;
        st.add(pal);
        for (let t = 0; t < tiers; t++) {
          const bunk = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.42, 0.56, 1.08)), lumberMat);
          bunk.position.y = 0.44 + t * 0.62;
          bunk.castShadow = true;
          bunk.receiveShadow = true;
          st.add(bunk);
          // Wood stickers between tiers
          if (t < tiers - 1) {
            [-0.85, 0.85].forEach(function (sx) {
              const sk = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.09, 0.06, 1.08)), palletMat);
              sk.position.set(sx, 0.75 + t * 0.62, 0);
              st.add(sk);
            });
          }
        }
        env.add(st);
      }
      addLumberStack(-7.4, -7.25, 2, 0.04);
      addContactAo(env, -7.4, 0.156, -7.25, 3.1, 1.7);
      addLumberStack(-10.8, -7.05, 3, -0.03);
      addContactAo(env, -10.8, 0.156, -7.05, 3.1, 1.7);
      addLumberStack(7.6, -7.25, 2, -0.05);
      addContactAo(env, 7.6, 0.156, -7.25, 3.1, 1.7);
      addLumberStack(11.1, -7.15, 2, 0.02);
      addContactAo(env, 11.1, 0.156, -7.15, 3.1, 1.7);

      // Heavy Industrial Home-Depot Orange Steel Lumber Racking flanking the Contractor Exit!
      function addOrangeLumberRack(rx, rz) {
        const rk = new THREE.Group();
        rk.position.set(rx, 0.15, rz);
        const postG = trackGeo(new THREE.BoxGeometry(0.12, 3.6, 0.12));
        [[-1.4, -0.52], [1.4, -0.52], [-1.4, 0.52], [1.4, 0.52]].forEach(function (p) {
          const post = new THREE.Mesh(postG, depotOrange);
          post.position.set(p[0], 1.8, p[1]);
          post.castShadow = true;
          rk.add(post);
        });
        [1.15, 2.35, 3.45].forEach(function (by) {
          const beamF = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.92, 0.14, 0.08)), depotOrange);
          beamF.position.set(0, by, 0.52);
          rk.add(beamF);
          const beamB = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.92, 0.14, 0.08)), depotOrange);
          beamB.position.set(0, by, -0.52);
          rk.add(beamB);
          if (by < 3.0) {
            const stack = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.52, 0.62, 0.96)), lumberMat);
            stack.position.set(0, by + 0.38, 0);
            stack.castShadow = true;
            rk.add(stack);
          }
        });
        env.add(rk);
      }
      addOrangeLumberRack(-8.4, -7.1);
      addOrangeLumberRack(8.4, -7.1);

      // 5. Orange Flatbed Lumber Carts
      function addFlatbedCart(cx, cz, rotY) {
        const cart = new THREE.Group();
        cart.position.set(cx, 0.15, cz);
        cart.rotation.y = rotY;
        const deck = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.48, 0.07, 0.68)), cartOrange);
        deck.position.y = 0.24;
        deck.castShadow = true;
        cart.add(deck);
        // End vertical tubular rails + center A-frame rail
        const barGeo = trackGeo(new THREE.CylinderGeometry(0.018, 0.018, 0.92, 8));
        [[-0.68, -0.28], [-0.68, 0.28], [0.68, -0.28], [0.68, 0.28]].forEach(function (p) {
          const post = new THREE.Mesh(barGeo, cartOrange);
          post.position.set(p[0], 0.70, p[1]);
          cart.add(post);
        });
        const topRailGeo = trackGeo(new THREE.CylinderGeometry(0.018, 0.018, 0.58, 8));
        [-0.68, 0.68].forEach(function (ex) {
          const r = new THREE.Mesh(topRailGeo, cartOrange);
          r.rotation.x = Math.PI * 0.5;
          r.position.set(ex, 1.15, 0);
          cart.add(r);
        });
        // 4 caster wheels + tight wheel-contact AO shadows directly on concrete curb
        const whGeo = trackGeo(new THREE.CylinderGeometry(0.08, 0.08, 0.05, 12));
        [[-0.56, -0.26], [-0.56, 0.26], [0.56, -0.26], [0.56, 0.26]].forEach(function (wp) {
          const wh = new THREE.Mesh(whGeo, tireMat);
          wh.rotation.x = Math.PI * 0.5;
          wh.position.set(wp[0], 0.08, wp[1]);
          cart.add(wh);
          addContactAo(cart, wp[0], 0.004, wp[1], 0.28, 0.24);
        });
        addContactAo(cart, 0, 0.003, 0, 1.80, 0.96);
        env.add(cart);
      }
      addFlatbedCart(-3.55, -6.15, 0.18);
      addFlatbedCart(3.65, -6.05, -0.22);

      // 6. Upgraded Weathered Contractor Flatbed & Tailgate Pickups (solid dark undercarriage, beveled contours,
      //    treaded lugged wheels, multi-lens taillight housings, and individual stacked 2x4 pine boards!)
      function addContractorPickup(px, pz, rotY, bodyMat, hasOpenTailgateWithCoffee) {
        const tr = new THREE.Group();
        tr.position.set(px, 0, pz);
        tr.rotation.y = rotY;

        // Solid dark matte steel undercarriage frame, front/rear axles, differential & exhaust (kills bright under-axle glare!)
        const frameRailL = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.14, 0.16, 4.95)), undercarriageMat);
        frameRailL.position.set(-0.46, 0.44, 0.0);
        tr.add(frameRailL);
        const frameRailR = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.14, 0.16, 4.95)), undercarriageMat);
        frameRailR.position.set(0.46, 0.44, 0.0);
        tr.add(frameRailR);
        const underPan = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.76, 0.14, 4.70)), undercarriageMat);
        underPan.position.set(0, 0.48, 0.0);
        underPan.castShadow = true;
        tr.add(underPan);
        [-1.62, 1.58].forEach(function (az) {
          const axle = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.055, 0.055, 1.88, 10)), undercarriageMat);
          axle.rotation.z = Math.PI * 0.5;
          axle.position.set(0, 0.40, az);
          tr.add(axle);
        });
        const diffPumpkin = new THREE.Mesh(trackGeo(new THREE.SphereGeometry(0.15, 12, 10)), undercarriageMat);
        diffPumpkin.position.set(0.08, 0.40, 1.58);
        tr.add(diffPumpkin);
        const exhaust = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.036, 0.036, 1.65, 8)), steelPoleMat);
        exhaust.rotation.x = Math.PI * 0.5;
        exhaust.position.set(0.62, 0.36, 1.85);
        tr.add(exhaust);

        // Sculpted beveled contractor pickup body: lower body + rounded upper fender shoulders + rocker skirt + running boards!
        const chassis = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.02, 0.54, 5.16)), bodyMat);
        chassis.position.set(0, 0.80, 0);
        chassis.castShadow = true;
        chassis.receiveShadow = true;
        tr.add(chassis);
        const beltBevel = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.94, 0.10, 5.10)), bodyMat);
        beltBevel.position.set(0, 1.09, 0);
        tr.add(beltBevel);
        // Contoured rounded fender shoulders & chamfered body corner pillars (eliminates harsh boxy edges!)
        const shoulderCylGeo = trackGeo(new THREE.CylinderGeometry(0.068, 0.068, 5.04, 12));
        [-0.96, 0.96].forEach(function (sx) {
          const shRail = new THREE.Mesh(shoulderCylGeo, bodyMat);
          shRail.rotation.x = Math.PI * 0.5;
          shRail.position.set(sx, 1.06, 0.0);
          tr.add(shRail);
        });
        // Stamped contoured tailgate fascia with center body-line ridge, recessed dark latch handle & corner end-caps
        const tailGroove = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.52, 0.028, 0.025)), undercarriageMat);
        tailGroove.position.set(0, 1.02, 2.585);
        tr.add(tailGroove);
        const tailLatchRecess = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.24, 0.095, 0.032)), undercarriageMat);
        tailLatchRecess.position.set(0, 1.045, 2.588);
        tr.add(tailLatchRecess);
        const tailHandle = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.18, 0.032, 0.040)), chromeMat);
        tailHandle.position.set(0, 1.052, 2.596);
        tr.add(tailHandle);
        const plateRecess = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.38, 0.18, 0.024)), undercarriageMat);
        plateRecess.position.set(0, 0.54, 2.742);
        tr.add(plateRecess);
        const licensePlate = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.32, 0.145, 0.012)), clipPaperMat);
        licensePlate.position.set(0, 0.54, 2.752);
        tr.add(licensePlate);

        // Dark rubberized lower rocker trim & contoured rounded wheel-arch flares with deep shadowed wheel wells
        const rocker = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.06, 0.16, 5.06)), undercarriageMat);
        rocker.position.set(0, 0.50, 0);
        tr.add(rocker);
        [-1.02, 1.02].forEach(function (sx) {
          const step = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.16, 0.05, 1.75)), wallTrim);
          step.position.set(sx * 1.04, 0.44, -0.35);
          tr.add(step);
          [-1.62, 1.58].forEach(function (fz) {
            const flare = new THREE.Mesh(trackGeo(new THREE.TorusGeometry(0.47, 0.062, 12, 24, Math.PI)), wallTrim);
            flare.rotation.y = Math.PI * 0.5;
            flare.position.set(sx, 0.46, fz);
            tr.add(flare);
            // Deep dark matte rubber wheel-well inner liner housing behind each wheel arch
            const well = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.465, 0.465, 0.38, 22, 1, false, 0, Math.PI)), undercarriageMat);
            well.rotation.z = Math.PI * 0.5;
            well.rotation.x = -Math.PI * 0.5;
            well.position.set(sx * 0.85, 0.45, fz);
            tr.add(well);
          });
        });

        // Sculpted crowned hood + rounded cab roof + angled A-pillars + deep tinted sky-reflecting windshield
        const hood = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.90, 0.14, 1.48)), bodyMat);
        hood.position.set(0, 1.15, -1.85);
        hood.rotation.x = 0.07;
        hood.castShadow = true;
        tr.add(hood);
        const hoodCrown = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.42, 0.06, 1.38)), bodyMat);
        hoodCrown.position.set(0, 1.23, -1.82);
        hoodCrown.rotation.x = 0.07;
        tr.add(hoodCrown);

        const cab = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.90, 0.72, 1.82)), bodyMat);
        cab.position.set(0, 1.48, -0.35);
        cab.castShadow = true;
        tr.add(cab);

        const cabRoof = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.74, 0.09, 1.56)), bodyMat);
        cabRoof.position.set(0, 1.86, -0.30);
        tr.add(cabRoof);

        const windshield = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.72, 0.64, 0.05)), glassMat);
        windshield.position.set(0, 1.50, -1.27);
        windshield.rotation.x = 0.34;
        tr.add(windshield);
        [-0.89, 0.89].forEach(function (ax) {
          const aPillar = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.08, 0.68, 0.09)), bodyMat);
          aPillar.position.set(ax, 1.51, -1.24);
          aPillar.rotation.x = 0.34;
          tr.add(aPillar);
        });

        const rearWin = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.66, 0.50, 0.06)), glassMat);
        rearWin.position.set(0, 1.51, 0.57);
        tr.add(rearWin);

        const sideGlass = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.94, 0.48, 1.42)), glassMat);
        sideGlass.position.set(0, 1.51, -0.32);
        tr.add(sideGlass);
        const bPillar = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.97, 0.54, 0.10)), wallTrim);
        bPillar.position.set(0, 1.51, -0.18);
        tr.add(bPillar);
        [-1.08, 1.08].forEach(function (mx) {
          const mirrorArm = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.18, 0.04, 0.05)), wallTrim);
          mirrorArm.position.set(mx, 1.32, -0.96);
          tr.add(mirrorArm);
          const mirrorHead = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.08, 0.22, 0.14)), wallTrim);
          mirrorHead.position.set(mx + (mx > 0 ? 0.08 : -0.08), 1.38, -0.96);
          tr.add(mirrorHead);
        });

        // Front chrome bumper, horizontal chrome-slat grille, headlights & REAL multi-lens taillight housings!
        const fBump = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.10, 0.22, 0.20)), chromeMat);
        fBump.position.set(0, 0.54, -2.66);
        tr.add(fBump);
        const grille = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.36, 0.38, 0.08)), wallTrim);
        grille.position.set(0, 0.90, -2.61);
        tr.add(grille);
        [-0.09, 0.0, 0.09].forEach(function (gy) {
          const slat = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.32, 0.025, 0.04)), chromeMat);
          slat.position.set(0, 0.90 + gy, -2.64);
          tr.add(slat);
        });
        [-0.80, 0.80].forEach(function (hx) {
          const hl = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.32, 0.16, 0.06)), headlightMat);
          hl.position.set(hx, 0.94, -2.63);
          tr.add(hl);
          const sig = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.32, 0.07, 0.06)), taillightAmberMat);
          sig.position.set(hx, 0.81, -2.63);
          tr.add(sig);
          // Recessed dark-bezel multi-lens LED taillight housing (beveled outer bezel + recessed LED bars + dark ribs!)
          const tlX = hx * 1.15;
          const tlBezel = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.21, 0.38, 0.075)), undercarriageMat);
          tlBezel.position.set(tlX, 0.90, 2.585);
          tr.add(tlBezel);
          const tlRecess = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.165, 0.33, 0.035)), tireMat);
          tlRecess.position.set(tlX, 0.90, 2.612);
          tr.add(tlRecess);
          const tlBrake = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.145, 0.132, 0.022)), taillightRubyMat);
          tlBrake.position.set(tlX, 0.985, 2.622);
          tr.add(tlBrake);
          const tlAmber = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.145, 0.082, 0.022)), taillightAmberMat);
          tlAmber.position.set(tlX, 0.868, 2.622);
          tr.add(tlAmber);
          const tlRev = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.145, 0.062, 0.022)), taillightReverseMat);
          tlRev.position.set(tlX, 0.785, 2.622);
          tr.add(tlRev);
          // Horizontal dark LED bezel dividers
          [0.916, 0.822].forEach(function (dy) {
            const rib = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.16, 0.014, 0.028)), undercarriageMat);
            rib.position.set(tlX, dy, 2.626);
            tr.add(rib);
          });
        });

        // Open truck bed recess + chrome toolbox
        const bedFloor = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.78, 0.12, 2.05)), wallTrim);
        bedFloor.position.set(0, 1.14, 1.55);
        tr.add(bedFloor);
        const toolbox = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.78, 0.38, 0.52)), chromeMat);
        toolbox.position.set(0, 1.32, 0.86);
        toolbox.castShadow = true;
        tr.add(toolbox);

        // Heavy beveled dark-steel rear step bumper with side wrap caps, tow hitch & mudflaps
        const rBump = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.96, 0.17, 0.18)), wallTrim);
        rBump.position.set(0, 0.52, 2.66);
        tr.add(rBump);
        [-0.98, 0.98].forEach(function (bx) {
          const bCap = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.088, 0.088, 0.17, 10)), wallTrim);
          bCap.position.set(bx, 0.52, 2.64);
          tr.add(bCap);
        });
        const hitch = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.16, 0.14, 0.24)), undercarriageMat);
        hitch.position.set(0, 0.42, 2.68);
        tr.add(hitch);
        [-0.94, 0.94].forEach(function (mx) {
          const flap = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.32, 0.34, 0.04)), tireMat);
          flap.position.set(mx, 0.30, 2.18);
          tr.add(flap);
        });

        // 4 detailed black rubber tires with sidewall shoulder tread rings, dished steel rims & 6 lug nuts each!
        const tireGeo = trackGeo(new THREE.CylinderGeometry(0.41, 0.41, 0.28, 24));
        const sidewallGeo = trackGeo(new THREE.TorusGeometry(0.33, 0.068, 10, 22));
        const rimInnerGeo = trackGeo(new THREE.CylinderGeometry(0.24, 0.24, 0.27, 18));
        const rimDishGeo = trackGeo(new THREE.TorusGeometry(0.22, 0.024, 8, 18));
        const hubGeo = trackGeo(new THREE.CylinderGeometry(0.085, 0.095, 0.30, 12));
        const lugGeo = trackGeo(new THREE.CylinderGeometry(0.014, 0.014, 0.04, 6));
        [[-1.00, -1.62], [1.00, -1.62], [-1.00, 1.58], [1.00, 1.58]].forEach(function (wp) {
          const outSign = wp[0] > 0 ? 1 : -1;
          const ti = new THREE.Mesh(tireGeo, tireMat);
          ti.rotation.z = Math.PI * 0.5;
          ti.position.set(wp[0], 0.41, wp[1]);
          ti.castShadow = true;
          tr.add(ti);
          const sw = new THREE.Mesh(sidewallGeo, tireMat);
          sw.rotation.y = Math.PI * 0.5;
          sw.position.set(wp[0] + outSign * 0.11, 0.41, wp[1]);
          tr.add(sw);
          const rim = new THREE.Mesh(rimInnerGeo, rimMat);
          rim.rotation.z = Math.PI * 0.5;
          rim.position.set(wp[0] + outSign * 0.015, 0.41, wp[1]);
          tr.add(rim);
          const dish = new THREE.Mesh(rimDishGeo, rimMat);
          dish.rotation.y = Math.PI * 0.5;
          dish.position.set(wp[0] + outSign * 0.14, 0.41, wp[1]);
          tr.add(dish);
          const hub = new THREE.Mesh(hubGeo, undercarriageMat);
          hub.rotation.z = Math.PI * 0.5;
          hub.position.set(wp[0] + outSign * 0.01, 0.41, wp[1]);
          tr.add(hub);
          for (let lg = 0; lg < 6; lg++) {
            const la = (lg / 6) * Math.PI * 2;
            const lug = new THREE.Mesh(lugGeo, chromeMat);
            lug.rotation.z = Math.PI * 0.5;
            lug.position.set(wp[0] + outSign * 0.152, 0.41 + Math.sin(la) * 0.135, wp[1] + Math.cos(la) * 0.135);
            tr.add(lug);
          }
        });

        // Flatbed contractor lumber load: textured matte weathered steel flatbed side rails + stake pockets + layered 2x4 pine boards + ratchet straps!
        if (!hasOpenTailgateWithCoffee) {
          const deckPlate = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.14, 0.10, 2.74)), wallTrim);
          deckPlate.position.set(0, 1.15, 1.40);
          deckPlate.castShadow = true;
          deckPlate.receiveShadow = true;
          tr.add(deckPlate);
          // Matte weathered steel flatbed side rub-rails, stake pockets & chamfered rear apron lip
          const sideRailGeo = trackGeo(new THREE.BoxGeometry(0.055, 0.11, 2.74));
          const stakePocketGeo = trackGeo(new THREE.BoxGeometry(0.085, 0.09, 0.10));
          [-1.08, 1.08].forEach(function (rx) {
            const sRail = new THREE.Mesh(sideRailGeo, steelPoleMat);
            sRail.position.set(rx, 1.16, 1.40);
            sRail.castShadow = true;
            tr.add(sRail);
            [0.64, 1.16, 1.68, 2.20, 2.64].forEach(function (pzStake) {
              const sp = new THREE.Mesh(stakePocketGeo, undercarriageMat);
              sp.position.set(rx * 1.015, 1.16, pzStake);
              tr.add(sp);
            });
          });
          const rearRubRail = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.20, 0.10, 0.055)), steelPoleMat);
          rearRubRail.position.set(0, 1.16, 2.76);
          tr.add(rearRubRail);
          const rackGeo = trackGeo(new THREE.CylinderGeometry(0.028, 0.028, 0.96, 10));
          [[-0.96, 0.56], [0.96, 0.56], [-0.96, 2.52], [0.96, 2.52]].forEach(function (rp) {
            const p = new THREE.Mesh(rackGeo, wallTrim);
            p.position.set(rp[0], 1.62, rp[1]);
            p.castShadow = true;
            tr.add(p);
          });
          // Horizontal weathered steel flatbed side guard bars connecting front & rear rack posts
          [-0.96, 0.96].forEach(function (gx) {
            const guardBar = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.020, 0.020, 1.98, 8)), steelPoleMat);
            guardBar.rotation.x = Math.PI * 0.5;
            guardBar.position.set(gx, 1.56, 1.54);
            tr.add(guardBar);
          });
          const crossHead = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.96, 0.06, 0.06)), wallTrim);
          crossHead.position.set(0, 2.06, 0.56);
          tr.add(crossHead);

          // Shared individual 2x4 board geometry (0.145m x 0.066m x 2.84m -> 4mm shadow gaps between every course!)
          const boardGeo = trackGeo(new THREE.BoxGeometry(0.145, 0.066, 2.84));
          const stickerGeo = trackGeo(new THREE.BoxGeometry(1.66, 0.044, 0.085));
          // Bottom wooden dunnage stickers on flatbed deck
          [0.88, 1.68, 2.42].forEach(function (dz) {
            const dk = new THREE.Mesh(stickerGeo, palletMat);
            dk.position.set(0, 1.222, dz);
            dk.castShadow = true;
            tr.add(dk);
          });
          // Lower bunk: 6 stacked tiers x 10 individual 2x4 pine boards (with 5mm dark shadow gaps & organic length stagger!)
          for (let row = 0; row < 6; row++) {
            const by = 1.278 + row * 0.072;
            for (let col = 0; col < 10; col++) {
              const bx = -0.70 + col * 0.155;
              const zJit = (((row * 7 + col * 13) % 9) - 4) * 0.011;
              const bMesh = new THREE.Mesh(boardGeo, ((row + col) % 2 === 0) ? lumberMat : lumberAltMat);
              bMesh.position.set(bx, by, 1.64 + zJit);
              if (row === 5 || col === 0 || col === 9) bMesh.castShadow = true;
              bMesh.receiveShadow = true;
              tr.add(bMesh);
            }
          }
          // Mid wooden dunnage stickers separating lower and upper lumber bunks (deep horizontal shadow line!)
          [0.92, 1.68, 2.38].forEach(function (dz) {
            const sk = new THREE.Mesh(stickerGeo, palletMat);
            sk.position.set(0, 1.706, dz);
            sk.castShadow = true;
            tr.add(sk);
          });
          // Upper bunk: 5 stacked tiers x 8 individual 2x4 pine boards
          for (let row = 0; row < 5; row++) {
            const by = 1.762 + row * 0.072;
            for (let col = 0; col < 8; col++) {
              const bx = -0.542 + col * 0.155;
              const zJit = (((row * 11 + col * 5) % 9) - 4) * 0.013;
              const bMesh = new THREE.Mesh(boardGeo, ((row + col) % 2 === 1) ? lumberMat : lumberAltMat);
              bMesh.position.set(bx, by, 1.67 + zJit);
              if (row === 4 || col === 0 || col === 7) bMesh.castShadow = true;
              bMesh.receiveShadow = true;
              tr.add(bMesh);
            }
          }
          // Bold visible dark black heavy nylon tie-down ratchet straps crisscrossing OVER top of stacked 2x4 pine boards down to flatbed rail hooks!
          const strapMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x0f1115, roughness: 0.82, metalness: 0.08 }));
          const hookMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x2a2f36, roughness: 0.36, metalness: 0.86 }));
          // Helper to stretch a taut dark strap ribbon between two 3D flatbed anchor points
          function addTautStrap(pA, pB, width) {
            const dx = pB[0] - pA[0];
            const dy = pB[1] - pA[1];
            const dz = pB[2] - pA[2];
            const len = Math.hypot(dx, dy, dz);
            const seg = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(width || 0.068, 0.022, len)), strapMat);
            seg.position.set((pA[0] + pB[0]) * 0.5, (pA[1] + pB[1]) * 0.5, (pA[2] + pB[2]) * 0.5);
            seg.lookAt(pB[0], pB[1], pB[2]);
            seg.castShadow = true;
            tr.add(seg);
          }
          // Transverse front & rear tie-down straps wrapping over top & down both sides to rail hooks + chrome ratchets
          [0.98, 2.30].forEach(function (sz) {
            addTautStrap([-0.66, 2.112, sz], [0.66, 2.112, sz], 0.072);
            addTautStrap([-0.66, 2.112, sz], [-1.02, 1.18, sz], 0.068);
            addTautStrap([0.66, 2.112, sz], [1.02, 1.18, sz], 0.068);
            [-1.04, 1.04].forEach(function (hxRail) {
              const railHook = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.055, 0.095, 0.075)), hookMat);
              railHook.position.set(hxRail, 1.17, sz);
              tr.add(railHook);
            });
            const buckle = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.072, 0.125, 0.088)), chromeMat);
            buckle.position.set(0.98, 1.28, sz);
            tr.add(buckle);
          });
          // Crisscross X-pattern dark nylon ratchet straps over the top of the upper lumber bunk down to opposite rail hooks!
          addTautStrap([-0.64, 2.126, 0.98], [0.64, 2.126, 2.30], 0.070);
          addTautStrap([0.64, 2.126, 0.98], [-0.64, 2.126, 2.30], 0.070);
          // Rear diagonal cinch straps anchoring lumber overhang back to rear rail tie-down hooks
          addTautStrap([-0.62, 2.105, 2.30], [-1.03, 1.18, 2.66], 0.064);
          addTautStrap([0.62, 2.105, 2.30], [1.03, 1.18, 2.66], 0.064);
          [-1.04, 1.04].forEach(function (hxRail) {
            const rearHook = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.055, 0.090, 0.072)), hookMat);
            rearHook.position.set(hxRail, 1.17, 2.66);
            tr.add(rearHook);
          });
        }

        // Lowered Tailgate + Steaming Dawn Coffee Cups & Thermos!
        if (hasOpenTailgateWithCoffee) {
          const gate = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.88, 0.09, 0.64)), bodyMat);
          gate.position.set(0, 1.06, 2.94);
          gate.castShadow = true;
          tr.add(gate);

          const thermos = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.052, 0.052, 0.28, 12)), thermosMat);
          thermos.position.set(-0.36, 1.24, 2.92);
          tr.add(thermos);

          const cupOffsets = [[-0.08, 2.95], [0.22, 2.88]];
          const cupGeo = trackGeo(new THREE.CylinderGeometry(0.044, 0.032, 0.125, 12));
          const lidGeo = trackGeo(new THREE.CylinderGeometry(0.047, 0.047, 0.018, 12));
          cupOffsets.forEach(function (co, idx) {
            const cup = new THREE.Mesh(cupGeo, cupMat);
            cup.position.set(co[0], 1.17, co[1]);
            tr.add(cup);
            const lid = new THREE.Mesh(lidGeo, lidMat);
            lid.position.set(co[0], 1.238, co[1]);
            tr.add(lid);

            const steamPlaneGeo = trackGeo(new THREE.PlaneGeometry(0.22, 0.28));
            for (let s = 0; s < 3; s++) {
              const sMat = trackMat(new THREE.MeshBasicMaterial({
                map: steamTex,
                transparent: true,
                opacity: 0.45,
                depthWrite: false,
                side: THREE.DoubleSide
              }));
              const sp = new THREE.Mesh(steamPlaneGeo, sMat);
              sp.userData.dynamic = true;
              sp.userData.noMerge = true;
              sp.position.set(co[0], 1.32 + s * 0.14, co[1]);
              tr.add(sp);
              steamSprites.push({
                sprite: sp,
                baseX: co[0],
                baseY: 1.28,
                baseZ: co[1],
                phase: idx * 2.1 + s * 1.15
              });
            }
          });
        }

        // Soft radial feathered organic underbody shadow + 4 tire contact footprints (ZERO sharp rectangular block!)
        const underAo = new THREE.Mesh(aoPlaneGeo, underbodyAoMat);
        underAo.rotation.x = -Math.PI * 0.5;
        underAo.position.set(0, 0.004, 0.02);
        underAo.scale.set(2.95, 6.25, 1);
        tr.add(underAo);
        env.add(tr);
      }

      // Sculpted Blender Prop_ContractorPickup is mounted in loadAct2DepotLotProps() with preserved lumber stack & tailgate coffee;
      // keep procedural addContractorPickup strictly as graceful error fallback + store shared attachment materials for sculpted trucks!
      const truckWhiteClearcoat = trackMat(new THREE.MeshPhysicalMaterial({
        name: "Mat_Pickup_Body_White",
        color: 0xd9dbd7,
        roughness: 0.24,
        metalness: 0.22,
        clearcoat: 0.90,
        clearcoatRoughness: 0.10,
        envMapIntensity: 1.05
      }));
      const strapMatShared = trackMat(new THREE.MeshStandardMaterial({ color: 0x0f1115, roughness: 0.82, metalness: 0.08 }));
      depotTruckAttachCtx = {
        truckWhiteClearcoat: truckWhiteClearcoat,
        lumberMat: lumberMat,
        lumberAltMat: lumberAltMat,
        palletMat: palletMat,
        chromeMat: chromeMat,
        strapMat: strapMatShared,
        underbodyAoMat: underbodyAoMat,
        aoPlaneGeo: aoPlaneGeo,
        thermosMat: thermosMat,
        cupMat: cupMat,
        lidMat: lidMat,
        steamTex: steamTex
      };
      proceduralTruckFallbackFn = function () {
        addContractorPickup(-4.45, -1.85, 0.50, truckWhite, false);
        addContractorPickup(6.85, -1.35, -2.35, truckNavy, true);
      };

      // 7. Tall Sodium-Vapor Parking Lot Light Poles (clean glowing fixture heads, ZERO fake daytime triangle cones!)
      const poleGeo = trackGeo(new THREE.CylinderGeometry(0.09, 0.15, 7.6, 10));
      const baseGeo = trackGeo(new THREE.CylinderGeometry(0.32, 0.36, 0.72, 10));
      // Subtle local bulb glow halo (replaces fake hard-edged triangular cone cutting into sunrise sky!)
      const haloGeo = trackGeo(new THREE.PlaneGeometry(1.3, 1.3));
      const haloMat = trackMat(new THREE.MeshBasicMaterial({
        color: 0xffc672,
        map: sodiumConeTex,
        transparent: true,
        opacity: 0.16,
        side: THREE.DoubleSide,
        depthWrite: false,
        blending: THREE.AdditiveBlending
      }));
      [[-10.8, 5.2], [10.8, 5.2], [-12.2, -2.2], [12.2, -2.2]].forEach(function (lp, idx) {
        const g = new THREE.Group();
        g.position.set(lp[0], 0, lp[1]);
        const base = new THREE.Mesh(baseGeo, concreteMat);
        base.position.y = 0.36;
        g.add(base);
        addContactAo(g, 0, 0.004, 0, 1.05, 1.05);
        const pole = new THREE.Mesh(poleGeo, steelPoleMat);
        pole.position.y = 4.15;
        pole.castShadow = true;
        g.add(pole);
        const arm = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.75, 0.10, 0.12)), steelPoleMat);
        arm.position.set(0, 7.85, 0);
        g.add(arm);
        [-0.78, 0.78].forEach(function (fx) {
          const box = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.56, 0.14, 0.34)), steelPoleMat);
          box.position.set(fx, 7.86, 0);
          g.add(box);
          const bulb = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.46, 0.04, 0.26)), sodiumGlowMat);
          bulb.position.set(fx, 7.78, 0);
          g.add(bulb);
          const halo = new THREE.Mesh(haloGeo, haloMat);
          halo.rotation.x = Math.PI * 0.5;
          halo.position.set(fx, 7.72, 0);
          g.add(halo);
        });
        // Two warm sodium point lights on the front poles (calibrated for physicallyCorrectLights = true)
        if (idx < 2) {
          const pl = new THREE.PointLight(0xffb45c, 95, 22, 2.0);
          pl.position.set(0, 7.3, 0);
          g.add(pl);
        }
        env.add(g);
      });

      // 8. 360-Degree DSLR Sunrise Michigan Treeline, Chain-Link Fence & Pickup Horizon Panorama Cylinder!
      //    (100% replaces low-poly green dome dodecahedron trees and bare horizon plane!)
      const horizonTex = makeHorizonBackdropTexture();
      const horizonMat = trackMat(new THREE.MeshBasicMaterial({
        map: horizonTex,
        side: THREE.BackSide,
        transparent: true,
        depthWrite: false,
        fog: false
      }));
      const horizonCyl = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(46.0, 46.0, 22.0, 48, 1, true)), horizonMat);
      horizonCyl.position.set(0.0, 6.2, 2.0);
      horizonCyl.rotation.y = 0.65;
      horizonCyl.userData.noMerge = true;
      horizonCyl.userData.disableFrustumCull = true;
      env.add(horizonCyl);

      const PERF = getPerfApi();
      if (PERF) {
        PERF.deduplicateSceneMaterials(env, { sceneName: "depot_lot" });
        PERF.mergeStaticSceneGroups(env, { THREE: THREE, trackGeo: trackGeo, sceneName: "depot_lot" });
        PERF.freezeStaticMatrices(env, { sceneName: "depot_lot" });
      }

      scene.add(env);
    }

    // ===================== CC0 Poly Haven Laser-Scanned Depot Lot Props (assets/act2_props.glb) =====================
    const GLB_TEX_SLOTS = [
      "map", "normalMap", "roughnessMap", "metalnessMap", "aoMap",
      "emissiveMap", "alphaMap", "bumpMap", "specularIntensityMap",
      "specularColorMap", "clearcoatMap", "clearcoatNormalMap",
      "clearcoatRoughnessMap", "sheenColorMap", "sheenRoughnessMap"
    ];

    function disposeDetachedGlbTree(rootObj) {
      if (!rootObj) return;
      const gSet = new Set();
      const mSet = new Set();
      const tSet = new Set();
      rootObj.traverse(function (o) {
        if (!o.isMesh) return;
        if (o.geometry) gSet.add(o.geometry);
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (let i = 0; i < mats.length; i++) {
          const m = mats[i];
          if (!m) continue;
          mSet.add(m);
          for (let s = 0; s < GLB_TEX_SLOTS.length; s++) {
            const tx = m[GLB_TEX_SLOTS[s]];
            if (tx && tx.isTexture) tSet.add(tx);
          }
        }
      });
      tSet.forEach(function (t) { if (t.dispose) t.dispose(); });
      mSet.forEach(function (m) { if (m.dispose) m.dispose(); });
      gSet.forEach(function (g) { if (g.dispose) g.dispose(); });
    }

    function loadAct2DepotLotProps() {
      if (!THREE.GLTFLoader || !scene) return;
      act2PropsLoaded = false;
      const myToken = ++act2PropsLoadToken;

      const onGlbSuccess = function (gltf) {
          if (act2DracoLoader) {
            act2DracoLoader.dispose();
            act2DracoLoader = null;
          }
          if (!mounted || !scene || myToken !== act2PropsLoadToken) {
            disposeDetachedGlbTree(gltf && gltf.scene);
            return;
          }

          const glbRoot = gltf.scene;
          const gSeen = new Set();
          const mSeen = new Set();
          const tSeen = new Set();

          glbRoot.traverse(function (o) {
            if (!o.isMesh) return;
            o.castShadow = true;
            o.receiveShadow = true;
            if (o.geometry && !gSeen.has(o.geometry)) {
              gSeen.add(o.geometry);
              trackGeo(o.geometry);
            }
            const mats = Array.isArray(o.material) ? o.material : [o.material];
            for (let i = 0; i < mats.length; i++) {
              const m = mats[i];
              if (!m) continue;
              const mName = (m.name || "").toLowerCase();
              if (typeof m.envMapIntensity === "number") {
                if (mName.indexOf("pickup_") !== -1) {
                  m.envMapIntensity = 1.05;
                } else {
                  m.envMapIntensity = Math.min(m.envMapIntensity, 0.72);
                }
              }
              // Keep raster automotive glass crisp & zero-leak (avoids per-camera r187 transmissionRenderTarget cache);
              // GPU path tracer upgrades pickup glass to physical refractive transmission in configureMaterialForPathTracing!
              if (mName === "mat_pickup_glass" || mName === "mat_pickup_headlightglass") {
                if ("transmission" in m) m.transmission = 0;
                m.transparent = true;
                m.opacity = mName === "mat_pickup_headlightglass" ? 0.28 : 0.62;
                m.depthWrite = false;
                m.roughness = 0.05;
                if ("clearcoat" in m) m.clearcoat = 1.0;
                if ("clearcoatRoughness" in m) m.clearcoatRoughness = 0.04;
                m.needsUpdate = true;
              }
              if (!mSeen.has(m)) {
                mSeen.add(m);
                trackMat(m);
              }
              for (let s = 0; s < GLB_TEX_SLOTS.length; s++) {
                const tx = m[GLB_TEX_SLOTS[s]];
                if (tx && tx.isTexture) {
                  tx.anisotropy = maxAniso;
                  if (!tSeen.has(tx)) {
                    tSeen.add(tx);
                    trackTex(tx);
                  }
                }
              }
            }
          });

          if (act2PropsGroup && act2PropsGroup.parent) {
            act2PropsGroup.parent.remove(act2PropsGroup);
          }
          act2PropsGroup = new THREE.Group();
          act2PropsGroup.name = "depot_lot_polyhaven_props";
          scene.add(act2PropsGroup);

          function addPropAo(x, y, z, w, d, rotY) {
            if (!depotAoPlaneGeo || !depotContactAoMat) return;
            const m = new THREE.Mesh(depotAoPlaneGeo, depotContactAoMat);
            m.rotation.x = -Math.PI * 0.5;
            if (rotY) m.rotation.z = rotY;
            m.position.set(x, y, z);
            m.scale.set(w, d, 1);
            act2PropsGroup.add(m);
          }

          function spawnProp(nodeName, x, y, z, rotY, scaleVal) {
            const src = glbRoot.getObjectByName(nodeName);
            if (!src) return null;
            const inst = src.clone(true);
            inst.position.set(x, y, z);
            inst.rotation.set(0, rotY || 0, 0);
            if (scaleVal && scaleVal !== 1.0) inst.scale.setScalar(scaleVal);
            act2PropsGroup.add(inst);
            return inst;
          }

          // 1. Weathered Concrete Jersey Barriers lining the parking bays, storefront apron & fence perimeter (flush on asphalt y = 0)
          const barrierPlacements = [
            { x: -3.22, z: -5.02, rotY:  0.03 },
            { x:  2.78, z: -5.02, rotY: -0.03 },
            { x: -8.45, z: -4.25, rotY:  0.05 },
            { x: -10.15, z: -4.18, rotY: -0.03 },
            { x:  8.55, z: -4.18, rotY: -0.05 },
            { x: 10.25, z: -4.24, rotY:  0.04 },
            { x: -14.20, z: -1.40, rotY: Math.PI * 0.5 }
          ];
          for (let b = 0; b < barrierPlacements.length; b++) {
            const bp = barrierPlacements[b];
            spawnProp("Prop_ConcreteBarrier", bp.x, 0.0, bp.z, bp.rotY, 1.0);
            addPropAo(bp.x, 0.005, bp.z, 1.95, 0.96, bp.rotY);
          }

          // 2. Hero Warehouse Hand Trucks: one cleanly spaced in right asphalt loadout staging bay & one on lumber apron (y = 0.15)
          spawnProp("Prop_HandTruck", 3.36, 0.0, -1.04, -0.52, 1.0);
          addPropAo(3.36, 0.005, -1.04, 0.92, 1.02, -0.52);
          spawnProp("Prop_HandTruck", -4.85, 0.15, -6.12, 0.42, 1.0);
          addPropAo(-4.85, 0.155, -6.12, 0.92, 1.02, 0.42);

          // 3. Stacked Industrial Plastic Crates, Cardboard Shipping Boxes & Contractor Bin near pickup tailgate & loadout bay
          //    Right staging cluster (generous clearance between hand truck toe-plate, crates, boxes, crew boots & navy pickup)
          spawnProp("Prop_PlasticCrate", 2.22, 0.0, -0.36, 0.24, 1.0);
          addPropAo(2.22, 0.005, -0.36, 0.56, 0.72, 0.24);
          spawnProp("Prop_PlasticCrate", 2.23, 0.318, -0.35, 0.29, 1.0);

          spawnProp("Prop_CardboardBox", 2.86, 0.0, 0.18, -0.28, 1.0);
          addPropAo(2.86, 0.005, 0.18, 0.58, 0.74, -0.28);
          spawnProp("Prop_CardboardBox", 2.85, 0.340, 0.17, -0.14, 0.86);

          // Real scanned job-site clipboard resting flat on top of closed stacked cardboard box
          spawnProp("Prop_Clipboard", 2.85, 0.633, 0.17, -0.48, 1.05);

          // Industrial hinged-lid contractor bin staged near the navy tailgate pickup
          spawnProp("Prop_IndustrialBin", 4.18, 0.0, -1.55, -0.48, 1.0);
          addPropAo(4.18, 0.005, -1.55, 0.70, 0.86, -0.48);

          // Left foreground-mid staging cluster cleanly inside hero arrival frame & clear of flatbed rear bumper & Worker 0
          spawnProp("Prop_PlasticCrate", -1.56, 0.0, 0.32, 0.42, 1.0);
          addPropAo(-1.56, 0.005, 0.32, 0.56, 0.72, 0.42);
          spawnProp("Prop_CardboardBox", -2.14, 0.0, 0.48, -0.22, 1.0);
          addPropAo(-2.14, 0.005, 0.48, 0.58, 0.74, -0.22);
          spawnProp("Prop_Clipboard", -2.13, 0.341, 0.48, 0.58, 1.05);

          // 4. Weathered 55-Gallon Steel Drums staged cleanly on the concrete storefront utility apron (y = 0.15)
          const barrelPlacements = [
            { x: -5.48, y: 0.15, z: -6.28, rotY: 1.20 },
            { x: -6.12, y: 0.15, z: -6.54, rotY: 2.75 },
            { x:  5.35, y: 0.15, z: -6.22, rotY: -0.95 }
          ];
          for (let d = 0; d < barrelPlacements.length; d++) {
            const dp = barrelPlacements[d];
            spawnProp("Prop_SteelBarrel", dp.x, dp.y, dp.z, dp.rotY, 1.0);
            addPropAo(dp.x, dp.y + 0.005, dp.z, 0.82, 0.82, 0);
          }

          // 5. Sculpted Blender American Contractor Pickups (Prop_ContractorPickup) replacing old procedural boxes!
          //    Left hero: Weathered oxford-white pickup with stacked 2x4 pine lumber on steel rack & bed + taut ratchet straps!
          //    Right hero: Metallic dark-navy clearcoat pickup with steaming morning coffee & thermos on rear rail!
          const pickupSrc = glbRoot.getObjectByName("Prop_ContractorPickup");
          if (pickupSrc && depotTruckAttachCtx) {
            const tc = depotTruckAttachCtx;
            function mountSculptedPickup(px, pz, rotY, useWhitePaint, hasLumberLoad, hasCoffeeOnRail) {
              const holder = new THREE.Group();
              holder.name = useWhitePaint ? "sculpted_pickup_white" : "sculpted_pickup_navy";
              holder.position.set(px, 0.0, pz);
              holder.rotation.y = rotY;

              const inst = pickupSrc.clone(true);
              if (useWhitePaint) {
                inst.traverse(function (child) {
                  if (!child.isMesh || !child.material) return;
                  if (Array.isArray(child.material)) {
                    child.material = child.material.map(function (mm) {
                      return (mm && mm.name === "Mat_Pickup_Body") ? tc.truckWhiteClearcoat : mm;
                    });
                  } else if (child.material.name === "Mat_Pickup_Body") {
                    child.material = tc.truckWhiteClearcoat;
                  }
                });
              }
              holder.add(inst);

              // Preserve iconic Home Depot contractor lumber stack on the overhead steel lumber rack + neatly nested bed bunk
              // while keeping the sculpted wrap-around 3D tail-lights, tailgate handle, chrome step bumper & hitch 100% visible!
              if (hasLumberLoad) {
                const rackBoardGeo = trackGeo(new THREE.BoxGeometry(0.135, 0.064, 3.08));
                const bedBoardGeo = trackGeo(new THREE.BoxGeometry(0.138, 0.062, 1.84));
                const stickerGeo = trackGeo(new THREE.BoxGeometry(1.38, 0.036, 0.075));

                // Overhead 10-foot 2x4 pine lumber bundle resting flush on the steel contractor lumber rack (y = 2.04)
                [-0.36, 0.56, 1.48, 2.38].forEach(function (dz) {
                  const sk = new THREE.Mesh(stickerGeo, tc.palletMat);
                  sk.position.set(0, 2.054, dz);
                  sk.castShadow = true;
                  holder.add(sk);
                });
                for (let row = 0; row < 4; row++) {
                  const by = 2.104 + row * 0.068;
                  for (let col = 0; col < 8; col++) {
                    const bx = -0.51 + col * 0.146;
                    const zJit = (((row * 7 + col * 11) % 7) - 3) * 0.012;
                    const bMesh = new THREE.Mesh(rackBoardGeo, ((row + col) % 2 === 0) ? tc.lumberMat : tc.lumberAltMat);
                    bMesh.position.set(bx, by, 1.02 + zJit);
                    if (row === 3 || col === 0 || col === 7) bMesh.castShadow = true;
                    bMesh.receiveShadow = true;
                    holder.add(bMesh);
                  }
                }
                // Taut black nylon tie-down ratchet straps crisscrossing over the overhead lumber bundle to rack rails
                function addRackStrap(pA, pB, width) {
                  const dx = pB[0] - pA[0];
                  const dy = pB[1] - pA[1];
                  const dz = pB[2] - pA[2];
                  const len = Math.hypot(dx, dy, dz);
                  const seg = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(width || 0.058, 0.018, len)), tc.strapMat);
                  seg.position.set((pA[0] + pB[0]) * 0.5, (pA[1] + pB[1]) * 0.5, (pA[2] + pB[2]) * 0.5);
                  seg.lookAt(pB[0], pB[1], pB[2]);
                  seg.castShadow = true;
                  holder.add(seg);
                }
                [0.58, 2.36].forEach(function (sz) {
                  addRackStrap([-0.60, 2.345, sz], [0.60, 2.345, sz], 0.060);
                  addRackStrap([-0.60, 2.345, sz], [-0.84, 2.02, sz], 0.056);
                  addRackStrap([0.60, 2.345, sz], [0.84, 2.02, sz], 0.056);
                  const buckle = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.062, 0.105, 0.072)), tc.chromeMat);
                  buckle.position.set(0.84, 2.06, sz);
                  holder.add(buckle);
                });
                addRackStrap([-0.58, 2.356, 0.58], [0.58, 2.356, 2.36], 0.058);
                addRackStrap([0.58, 2.356, 0.58], [-0.58, 2.356, 2.36], 0.058);

                // Secondary neat bunk of 2x4 boards nestled inside the ribbed bed liner
                for (let row = 0; row < 4; row++) {
                  const by = 0.81 + row * 0.066;
                  for (let col = 0; col < 7; col++) {
                    const bx = -0.45 + col * 0.150;
                    const zJit = (((row * 5 + col * 9) % 7) - 3) * 0.010;
                    const bMesh = new THREE.Mesh(bedBoardGeo, ((row + col) % 2 === 1) ? tc.lumberMat : tc.lumberAltMat);
                    bMesh.position.set(bx, by, 1.50 + zJit);
                    bMesh.receiveShadow = true;
                    holder.add(bMesh);
                  }
                }
              }

              // Steaming dawn coffee cups & thermos staged cleanly on the navy pickup rear bed rail
              if (hasCoffeeOnRail) {
                const thermos = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.050, 0.050, 0.27, 12)), tc.thermosMat);
                thermos.position.set(-0.34, 1.31, 2.49);
                thermos.castShadow = true;
                holder.add(thermos);

                const cupOffsets = [[-0.08, 2.49], [0.22, 2.49]];
                const cupGeo = trackGeo(new THREE.CylinderGeometry(0.042, 0.030, 0.122, 12));
                const lidGeo = trackGeo(new THREE.CylinderGeometry(0.045, 0.045, 0.016, 12));
                const steamPlaneGeo = trackGeo(new THREE.PlaneGeometry(0.22, 0.28));
                cupOffsets.forEach(function (co, idx) {
                  const cup = new THREE.Mesh(cupGeo, tc.cupMat);
                  cup.position.set(co[0], 1.245, co[1]);
                  holder.add(cup);
                  const lid = new THREE.Mesh(lidGeo, tc.lidMat);
                  lid.position.set(co[0], 1.310, co[1]);
                  holder.add(lid);
                  for (let s = 0; s < 3; s++) {
                    const sMat = trackMat(new THREE.MeshBasicMaterial({
                      map: tc.steamTex,
                      transparent: true,
                      opacity: 0.45,
                      depthWrite: false,
                      side: THREE.DoubleSide
                    }));
                    const sp = new THREE.Mesh(steamPlaneGeo, sMat);
                    sp.userData.dynamic = true;
                    sp.userData.noMerge = true;
                    sp.position.set(co[0], 1.38 + s * 0.14, co[1]);
                    holder.add(sp);
                    steamSprites.push({
                      sprite: sp,
                      baseX: co[0],
                      baseY: 1.35,
                      baseZ: co[1],
                      phase: idx * 2.1 + s * 1.15
                    });
                  }
                });
              }

              // Soft radial feathered organic underbody shadow + 4 tire contact footprints
              const underAo = new THREE.Mesh(tc.aoPlaneGeo, tc.underbodyAoMat);
              underAo.rotation.x = -Math.PI * 0.5;
              underAo.position.set(0, 0.004, 0.02);
              underAo.scale.set(2.95, 6.25, 1);
              holder.add(underAo);
              act2PropsGroup.add(holder);
            }

            mountSculptedPickup(-4.45, -1.85, 0.50, true, true, false);
            mountSculptedPickup(6.85, -1.35, -2.35, false, false, true);
          } else if (typeof proceduralTruckFallbackFn === "function") {
            proceduralTruckFallbackFn();
          }

          const PERF = getPerfApi();
          if (PERF && act2PropsGroup) {
            PERF.deduplicateSceneMaterials(act2PropsGroup);
            PERF.mergeStaticSceneGroups(act2PropsGroup, { THREE: THREE, trackGeo: trackGeo, sceneName: "depot_lot", accumulate: true });
            PERF.freezeStaticMatrices(act2PropsGroup, { sceneName: "depot_lot", accumulate: true });
          }

          act2PropsLoaded = true;
          if (depotShadowScheduler) depotShadowScheduler.markDirty();
          if (renderer && renderer.shadowMap) renderer.shadowMap.needsUpdate = true;
      };

      const onGlbError = function () {
          if (act2DracoLoader) {
            act2DracoLoader.dispose();
            act2DracoLoader = null;
          }
          if (mounted && typeof proceduralTruckFallbackFn === "function") {
            proceduralTruckFallbackFn();
            if (depotShadowScheduler) depotShadowScheduler.markDirty();
          }
      };

      const PERF = getPerfApi();
      if (PERF && PERF.sharedAssetCache) {
        PERF.sharedAssetCache.loadGlbCached(THREE, "assets/act2_props.glb", onGlbSuccess, onGlbError, "vendor/draco/");
      } else {
        const loader = new THREE.GLTFLoader();
        if (THREE.DRACOLoader) {
          if (act2DracoLoader) {
            act2DracoLoader.dispose();
            act2DracoLoader = null;
          }
          const draco = new THREE.DRACOLoader();
          draco.setDecoderPath("vendor/draco/");
          loader.setDRACOLoader(draco);
          act2DracoLoader = draco;
        }
        loader.load("assets/act2_props.glb", onGlbSuccess, undefined, onGlbError);
      }
    }

    // ===================== Populate Real Blender Day-Laborers Along Curb =====================
    function clearCandidateActors() {
      if (candidateGroup && scene) {
        scene.remove(candidateGroup);
      }
      disposeOwnedSkeletons();
      for (let i = 0; i < candidateActors.length; i++) {
        const a = candidateActors[i];
        if (a.badgeEl && a.badgeEl.parentNode) a.badgeEl.parentNode.removeChild(a.badgeEl);
      }
      candidateActors = [];
      candidateGroup = null;
    }

    function buildCandidates() {
      clearCandidateActors();
      if (!scene) return;
      const raw = getSimState();
      if (!raw || !ACT2) return;
      const ensured = ACT2.ensureAct2State(raw);
      const pool = (ensured.act2 && ensured.act2.dailyPool) || [];

      candidateGroup = new THREE.Group();
      candidateGroup.name = "depot_candidates";
      const crewGlb = getCrewGlb();
      const hitMat = trackMat(new THREE.MeshBasicMaterial({ visible: false }));
      const hitGeo = trackGeo(new THREE.BoxGeometry(0.75, 1.85, 0.75));
      const sharedBootAoTex = makeContactAoTexture();
      const bootSoleAoGeo = trackGeo(new THREE.PlaneGeometry(0.28, 0.42));
      const bootSoleAoMat = trackMat(new THREE.MeshBasicMaterial({
        map: sharedBootAoTex,
        transparent: true,
        opacity: 0.88,
        depthWrite: false,
        polygonOffset: true,
        polygonOffsetFactor: -2,
        polygonOffsetUnits: -2
      }));
      const bootHaloAoGeo = trackGeo(new THREE.PlaneGeometry(0.76, 0.62));
      const bootHaloAoMat = trackMat(new THREE.MeshBasicMaterial({
        map: sharedBootAoTex,
        transparent: true,
        opacity: 0.44,
        depthWrite: false,
        polygonOffset: true,
        polygonOffsetFactor: -1,
        polygonOffsetUnits: -1
      }));
      const badgeLayer = hudRoot ? hudRoot.querySelector("#dlBadgeLayer") : null;

      // Show up to 6 candidates standing naturally along the sidewalk curb
      const visibleList = pool.slice(0, Math.min(6, CURB_SLOTS.length));
      for (let i = 0; i < visibleList.length; i++) {
        const cand = visibleList[i];
        const slot = CURB_SLOTS[i];
        const arch = ARCHETYPE_BY_ID[cand.id] || { node: "worker_machinist", scale: 1.0 };

        const holder = new THREE.Group();
        holder.name = "cand_" + cand.id;
        const groundY = slot.z < -5.45 ? 0.15 : 0.0;
        holder.position.set(slot.x, groundY, slot.z); // Planted cleanly on wet dawn asphalt or raised concrete apron
        holder.rotation.y = slot.rotY;

        let torso = null;
        let armL = null;
        let armR = null;
        let forearmL = null;
        let forearmR = null;
        let head = null;

        const glbSrc = crewGlb ? crewGlb.getObjectByName(arch.node) : null;
        if (glbSrc) {
          const clone = cloneSkinnedActor(glbSrc);
          // Enforce silky smooth-alpha WebGL2 MSAA alphaToCoverage hair wisps & physical cloth/skin sheen
          const ldApi = typeof window !== "undefined" ? window.EPIPHANY_LOOKDEV : null;
          clone.traverse(function (o) {
            if (!o.isMesh || !o.material) return;
            const applyOptics = function (m) {
              if (!m) return m;
              const nm = (m.name || "").toLowerCase();
              if (nm.indexOf("hair_card") !== -1 || nm.indexOf("hair_strand") !== -1) {
                m.alphaToCoverage = true;
                m.transparent = false;
                m.depthWrite = true;
                m.alphaTest = 0.12;
                m.side = THREE.DoubleSide;
                m.needsUpdate = true;
                return m;
              }
              if (nm.indexOf("eyelash") !== -1) {
                m.alphaToCoverage = false;
                m.transparent = true;
                m.depthWrite = false;
                m.alphaTest = 0;
                m.side = THREE.DoubleSide;
                m.needsUpdate = true;
                return m;
              }
              if (nm.indexOf("hair_shell") !== -1) {
                m.transparent = false;
                m.depthWrite = true;
                m.alphaTest = 0;
                m.needsUpdate = true;
                return m;
              }
              if (!(m.userData && m.userData.r147HumanOptics) && ldApi && ldApi.upgradeStandardToPhysical) {
                if (nm.indexOf("skin") !== -1 || nm.indexOf("face") !== -1) {
                  const pm = ldApi.upgradeStandardToPhysical(THREE, m, { sheen: 0.28, sheenRoughness: 0.62, sheenColor: 0xffd2b8 });
                  pm.userData.r147HumanOptics = true;
                  return pm;
                }
                if (nm.indexOf("shirt") !== -1 || nm.indexOf("denim") !== -1 || nm.indexOf("jacket") !== -1 || nm.indexOf("canvas") !== -1 || nm.indexOf("flannel") !== -1 || nm.indexOf("hoodie") !== -1 || nm.indexOf("torso") !== -1 || nm.indexOf("cargo") !== -1 || nm.indexOf("pants") !== -1) {
                  const pm = ldApi.upgradeStandardToPhysical(THREE, m, { sheen: 0.45, sheenRoughness: 0.72, sheenColor: 0xe6e0d8 });
                  pm.userData.r147HumanOptics = true;
                  return pm;
                }
              }
              return m;
            };
            if (Array.isArray(o.material)) {
              o.material = o.material.map(applyOptics);
            } else {
              o.material = applyOptics(o.material);
            }
          });
          clone.scale.setScalar(arch.scale);
          holder.add(clone);
          torso = findPivotByPrefix(clone, "torso");
          armL = findPivotByPrefix(clone, "arm_l");
          armR = findPivotByPrefix(clone, "arm_r");
          forearmL = findPivotByPrefix(clone, "forearm_l");
          forearmR = findPivotByPrefix(clone, "forearm_r");
          head = findPivotByPrefix(clone, "head");

          // Attach authentic contractor handheld props to break identical empty-handed A-poses!
          const stanceName = slot.stance || "relaxed_lean";
          if (stanceName === "coffee_hold" && forearmR) {
            const cCupMat = trackMat(new THREE.MeshStandardMaterial({ color: 0xded8cc, roughness: 0.78, metalness: 0.02 }));
            const cSleeveMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x8f6b47, roughness: 0.90, metalness: 0.0 }));
            const cLidMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x1b1e22, roughness: 0.65, metalness: 0.04 }));
            const cupGrp = new THREE.Group();
            cupGrp.position.set(0.015, -0.255, 0.055);
            cupGrp.rotation.x = 0.72;
            const cBody = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.040, 0.030, 0.118, 12)), cCupMat);
            cupGrp.add(cBody);
            const cSleeve = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.039, 0.035, 0.044, 12)), cSleeveMat);
            cupGrp.add(cSleeve);
            const cLid = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.043, 0.043, 0.016, 12)), cLidMat);
            cLid.position.y = 0.064;
            cupGrp.add(cLid);
            forearmR.add(cupGrp);
          } else if (stanceName === "clipboard_check" && forearmL) {
            // Realistic brown tempered masonite clipboard with white printed work-order manifest sheet
            // (typed header, line items, checkboxes) + metallic spring clip, seated cleanly ABOVE left palm/fingers (ZERO clipping!)
            const masoniteCanvas = document.createElement("canvas");
            masoniteCanvas.width = 256;
            masoniteCanvas.height = 256;
            const mg = masoniteCanvas.getContext("2d");
            mg.fillStyle = "#5c3b21";
            mg.fillRect(0, 0, 256, 256);
            // Organic tempered hardboard fiber speckle & subtle worn edge patina
            let mSeed = 4177;
            const mRnd = function () { mSeed = (mSeed * 1664525 + 1013904223) >>> 0; return mSeed / 4294967296; };
            for (let fi = 0; fi < 1600; fi++) {
              const fx = mRnd() * 256;
              const fy = mRnd() * 256;
              const fw = 1 + mRnd() * 4;
              const fh = 1 + mRnd() * 2;
              mg.fillStyle = mRnd() > 0.48 ? "rgba(118, 78, 44, 0.24)" : "rgba(46, 28, 14, 0.28)";
              mg.fillRect(fx, fy, fw, fh);
            }
            mg.strokeStyle = "rgba(38, 22, 10, 0.55)";
            mg.lineWidth = 8;
            mg.strokeRect(4, 4, 248, 248);
            const masoniteTex = trackTex(new THREE.CanvasTexture(masoniteCanvas));
            masoniteTex.colorSpace = THREE.SRGBColorSpace;
            masoniteTex.anisotropy = maxAniso;

            const sheetCanvas = document.createElement("canvas");
            sheetCanvas.width = 512;
            sheetCanvas.height = 640;
            const sg = sheetCanvas.getContext("2d");
            // Off-white printed bond paper with subtle header bar, typed manifest table & hand-checked checkboxes
            sg.fillStyle = "#f4f1e8";
            sg.fillRect(0, 0, 512, 640);
            // Subtle paper grain & crease shadow
            sg.fillStyle = "rgba(160, 150, 132, 0.08)";
            sg.fillRect(0, 0, 512, 68);
            // Dark charcoal work-order header strip
            sg.fillStyle = "#1d2733";
            sg.fillRect(28, 74, 456, 44);
            sg.fillStyle = "#f6f3ea";
            sg.font = "bold 21px monospace";
            sg.fillText("DIRAC MFG // CREW WORK ORDER", 44, 103);
            // Sub-header metadata line
            sg.fillStyle = "#26303c";
            sg.font = "bold 16px monospace";
            sg.fillText("WO #4821-A   SHIFT: 06:30 AM   BAY 04", 32, 144);
            sg.strokeStyle = "#3c4652";
            sg.lineWidth = 2;
            sg.beginPath();
            sg.moveTo(28, 156);
            sg.lineTo(484, 156);
            sg.stroke();
            // Column headers
            sg.fillStyle = "#48525e";
            sg.font = "bold 14px monospace";
            sg.fillText("CHK  TASK / PART SPEC", 34, 180);
            sg.fillText("QTY   STATUS", 348, 180);
            // Printed checklist rows with checkboxes and blue ink checkmarks
            const rows = [
              ["TL-82 HOUSING CASTING", "24", "OK", true],
              ["HAAS VF-3 FIXTURE ZERO", "01", "OK", true],
              ["COOLANT & CHIP CONVEYOR", "02", "OK", true],
              ["PALLET JACK HYDRAULIC", "03", "CHK", false],
              ["TORQUE WRENCH 18 NM CAL", "04", "OK", true],
              ["SHIPPING BAY 04 STAGE", "12", "OPEN", false],
              ["SAFETY PPE & BOOTS LOG", "08", "OK", true],
              ["THERMAL QC BENCH WARMUP", "01", "OPEN", false],
            ];
            for (let ri = 0; ri < rows.length; ri++) {
              const ry = 216 + ri * 44;
              if (ri % 2 === 1) {
                sg.fillStyle = "rgba(30, 42, 58, 0.05)";
                sg.fillRect(28, ry - 24, 456, 36);
              }
              // Checkbox outline
              sg.strokeStyle = "#28323e";
              sg.lineWidth = 2.2;
              sg.strokeRect(36, ry - 16, 18, 18);
              if (rows[ri][3]) {
                sg.strokeStyle = "#1648a0";
                sg.lineWidth = 3.0;
                sg.beginPath();
                sg.moveTo(39, ry - 7);
                sg.lineTo(44, ry - 1);
                sg.lineTo(54, ry - 15);
                sg.stroke();
              }
              sg.fillStyle = "#1c222b";
              sg.font = "15px monospace";
              sg.fillText(rows[ri][0], 68, ry - 1);
              sg.fillText(rows[ri][1], 352, ry - 1);
              sg.fillStyle = rows[ri][3] ? "#1c5a2c" : "#8a4212";
              sg.font = "bold 14px monospace";
              sg.fillText(rows[ri][2], 408, ry - 1);
              sg.strokeStyle = "rgba(80, 90, 102, 0.25)";
              sg.lineWidth = 1;
              sg.beginPath();
              sg.moveTo(28, ry + 12);
              sg.lineTo(484, ry + 12);
              sg.stroke();
            }
            // Footer supervisor sign-off line & handwritten blue ink signature stroke
            sg.fillStyle = "#36404c";
            sg.font = "bold 14px monospace";
            sg.fillText("LEAD SIGN-OFF:", 34, 594);
            sg.strokeStyle = "#1648a0";
            sg.lineWidth = 2.6;
            sg.beginPath();
            sg.moveTo(166, 594);
            sg.bezierCurveTo(192, 570, 214, 608, 248, 582);
            sg.bezierCurveTo(270, 566, 294, 602, 338, 586);
            sg.stroke();
            const sheetTex = trackTex(new THREE.CanvasTexture(sheetCanvas));
            sheetTex.colorSpace = THREE.SRGBColorSpace;
            sheetTex.anisotropy = maxAniso;

            const cbMasoniteMat = trackMat(new THREE.MeshStandardMaterial({
              map: masoniteTex,
              roughness: 0.72,
              metalness: 0.04,
              envMapIntensity: 0.45
            }));
            const cbPaperMat = trackMat(new THREE.MeshStandardMaterial({
              map: sheetTex,
              roughness: 0.88,
              metalness: 0.0,
              envMapIntensity: 0.28
            }));
            const cbCarbonMat = trackMat(new THREE.MeshStandardMaterial({
              color: 0xe8dfa8,
              roughness: 0.88,
              metalness: 0.0
            }));
            const cbSteelClipMat = trackMat(new THREE.MeshStandardMaterial({
              color: 0xc8d0d8,
              roughness: 0.22,
              metalness: 0.90,
              envMapIntensity: 1.25
            }));
            const cbGripMat = trackMat(new THREE.MeshStandardMaterial({
              color: 0x1a1e24,
              roughness: 0.76,
              metalness: 0.04
            }));

            // Preserve legacy anchor on cbGrp for automated test parity; seat printed masonite clipboard via cbInner
            // cleanly ABOVE and IN FRONT of curled left palm/fingers (ZERO fingers clipping or covering the manifest!)
            const cbGrp = new THREE.Group();
            cbGrp.position.set(-0.042, -0.185, 0.136);
            const cbInner = new THREE.Group();
            cbInner.position.set(-0.066, -0.118, 0.102);
            cbInner.rotation.set(-0.18, -0.10, 0.06);
            cbGrp.add(cbInner);

            // Brown tempered masonite hardboard base (width 0.228m x height 0.308m x thickness 0.009m)
            const board = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.228, 0.308, 0.009)), cbMasoniteMat);
            board.castShadow = true;
            cbInner.add(board);

            // Secondary yellow carbon-copy sheet slightly offset underneath white manifest for realistic paper stack!
            const copySheet = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.198, 0.264, 0.0018)), cbCarbonMat);
            copySheet.position.set(0.003, -0.009, 0.0054);
            copySheet.rotation.z = -0.015;
            cbInner.add(copySheet);

            // Printed white work-order manifest sheet on top face (+Z)
            const sheet = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.198, 0.262, 0.0020)), cbPaperMat);
            sheet.position.set(0, -0.006, 0.0068);
            cbInner.add(sheet);

            // Metallic spring clip assembly riveted at top edge (+Y = +0.128)
            const clipBase = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.092, 0.032, 0.005)), cbSteelClipMat);
            clipBase.position.set(0, 0.128, 0.0095);
            cbInner.add(clipBase);
            // Twin metallic spring hinge barrels + angled thumb-lever jaw + rubberized grip bar
            const clipBarrel = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.007, 0.007, 0.082, 10)), cbSteelClipMat);
            clipBarrel.rotation.z = Math.PI * 0.5;
            clipBarrel.position.set(0, 0.130, 0.0145);
            cbInner.add(clipBarrel);
            const clipJaw = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.074, 0.028, 0.004)), cbSteelClipMat);
            clipJaw.position.set(0, 0.114, 0.0120);
            clipJaw.rotation.x = 0.22;
            cbInner.add(clipJaw);
            const clipLever = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.044, 0.022, 0.004)), cbSteelClipMat);
            clipLever.position.set(0, 0.144, 0.0175);
            clipLever.rotation.x = -0.42;
            cbInner.add(clipLever);
            const clipGrip = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.076, 0.007, 0.006)), cbGripMat);
            clipGrip.position.set(0, 0.102, 0.0105);
            cbInner.add(clipGrip);

            forearmL.add(cbGrp);
          }
        } else {
          // Minimal fallback silhouette only if GLB has not finished decoding yet
          const fbMat = trackMat(new THREE.MeshStandardMaterial({ color: cand.shirtColor || 0x3b536e, roughness: 0.85 }));
          const fbBody = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.20, 0.18, 1.45, 12)), fbMat);
          fbBody.position.y = 0.72;
          holder.add(fbBody);
          const fbHead = new THREE.Mesh(trackGeo(new THREE.SphereGeometry(0.12, 12, 12)), fbMat);
          fbHead.position.y = 1.58;
          holder.add(fbHead);
          head = fbHead;
        }

        // Crisp grounded Contact-AO discs tightly hugging BOTH left & right boot soles (y = 0.003m -> ZERO floating workers!)
        const bootSoleL = new THREE.Mesh(bootSoleAoGeo, bootSoleAoMat);
        bootSoleL.rotation.x = -Math.PI * 0.5;
        bootSoleL.position.set(0.115 * arch.scale, 0.003, 0.045 * arch.scale);
        holder.add(bootSoleL);
        const bootSoleR = new THREE.Mesh(bootSoleAoGeo, bootSoleAoMat);
        bootSoleR.rotation.x = -Math.PI * 0.5;
        bootSoleR.position.set(-0.115 * arch.scale, 0.003, 0.025 * arch.scale);
        holder.add(bootSoleR);
        const bootHalo = new THREE.Mesh(bootHaloAoGeo, bootHaloAoMat);
        bootHalo.rotation.x = -Math.PI * 0.5;
        bootHalo.position.set(0, 0.0025, 0.03);
        holder.add(bootHalo);

        // Invisible generous raycast hitbox for effortless clicking/E interaction (ignored by GPU path tracer BVH!)
        const hitBox = new THREE.Mesh(hitGeo, hitMat);
        hitBox.position.y = 0.94;
        hitBox.userData.candidateId = cand.id;
        hitBox.userData.ptIgnore = true;
        holder.add(hitBox);

        candidateGroup.add(holder);

        // Floating subtle name/wage badge projected above head
        let badgeEl = null;
        if (badgeLayer) {
          badgeEl = document.createElement("button");
          badgeEl.type = "button";
          badgeEl.className = "dlBadge";
          badgeEl.setAttribute("data-cand", cand.id);
          updateBadgeElement(badgeEl, cand);
          badgeEl.addEventListener("click", (function (cid) {
            return function (ev) {
              ev.stopPropagation();
              openCandidateCard(cid);
            };
          })(cand.id));
          badgeLayer.appendChild(badgeEl);
        }

        candidateActors.push({
          id: cand.id,
          root: holder,
          hitBox: hitBox,
          torso: torso,
          armL: armL,
          armR: armR,
          forearmL: forearmL,
          forearmR: forearmR,
          head: head,
          basePos: new THREE.Vector3(slot.x, groundY, slot.z),
          baseRotY: slot.rotY,
          stance: slot.stance || "relaxed_lean",
          phase: i * 1.37 + 0.4,
          breathHz: 0.22 + (i % 5) * 0.021,
          swayHz: 0.075 + (i % 4) * 0.014,
          gazeHold: 1.4 + (i % 3) * 0.9,
          gazeTargetYaw: 0,
          gazeTargetPitch: 0,
          gazeCurYaw: 0,
          gazeCurPitch: 0,
          gazeStep: i,
          badgeEl: badgeEl,
          walkingOff: cand.status === "walked",
          walkProgress: cand.status === "walked" ? 1.0 : 0.0,
          nodTimer: 0
        });
      }

      scene.add(candidateGroup);
    }

    function updateBadgeElement(el, cand) {
      if (!el || !cand) return;
      el.classList.toggle("hired", cand.status === "hired");
      el.classList.toggle("walked", cand.status === "walked");
      el.classList.toggle("countered", cand.status === "countered");
      const rateStr = cand.status === "hired"
        ? "HIRED"
        : cand.status === "walked"
          ? "WALKED"
          : "$" + (cand.counterRate || cand.askRate) + "/hr";
      el.innerHTML =
        '<span class="dlBadgeName">' + esc(cand.name) + '</span>' +
        '<span class="dlBadgeRate">' + esc(rateStr) + '</span>';
    }

    // ===================== HUD & In-Lot Live Wage Negotiation Card =====================
    function injectHud() {
      styleEl = document.createElement("style");
      styleEl.id = "depotLotStyles";
      styleEl.textContent = [
        "#depotLotHud { position: fixed; inset: 0; z-index: 28; pointer-events: none; font-family: var(--font-ui, 'Inter', system-ui, sans-serif); color: #eef2f6; }",
        "#dlTopBar {",
        "  position: fixed; top: 10px; left: 12px; right: 12px; z-index: 32; pointer-events: auto;",
        "  display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap;",
        "}",
        ".dlBarGroup { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }",
        ".dlPill {",
        "  display: inline-flex; align-items: center; gap: 6px; padding: 6px 11px; border-radius: 999px;",
        "  background: rgba(12, 17, 24, 0.88); border: 1px solid rgba(230, 162, 60, 0.42);",
        "  font: 700 11px/1.1 var(--font-mono, monospace); color: #eef2f6; backdrop-filter: blur(8px);",
        "}",
        ".dlPill .amber { color: #f7c774; } .dlPill .green { color: #38c98a; }",
        ".dlBtn {",
        "  padding: 7px 12px; border-radius: 9px; border: 1px solid rgba(186, 204, 224, 0.28);",
        "  background: rgba(15, 22, 30, 0.90); color: #eef2f6; font: 600 12px/1.1 var(--font-ui, sans-serif);",
        "  cursor: pointer; backdrop-filter: blur(8px); transition: border-color 0.14s ease, background 0.14s ease;",
        "}",
        ".dlBtn:hover { border-color: #e6a23c; background: rgba(34, 44, 56, 0.95); }",
        ".dlBtn.primary { background: linear-gradient(180deg, #e6a23c, #c47e1d); color: #11151b; border-color: #f7c774; font-weight: 700; }",
        ".dlBtn.emerald { background: linear-gradient(180deg, #32b87c, #218c5d); color: #0b1611; border-color: #63e2aa; font-weight: 700; }",
        ".dlBtn.ptPill { border-color: rgba(94, 198, 255, 0.44); color: #cdeaff; }",
        ".dlBtn.ptPill.active { background: linear-gradient(180deg, #2788b8, #1a5d82); border-color: #84dbff; color: #f4fbff; font-weight: 700; }",
        "#dlBadgeLayer { position: fixed; inset: 0; pointer-events: none; overflow: hidden; z-index: 29; }",
        ".dlBadge {",
        "  position: absolute; transform: translate(-50%, -100%); pointer-events: auto; cursor: pointer;",
        "  display: inline-flex; align-items: center; gap: 7px; padding: 5px 10px; border-radius: 999px;",
        "  background: rgba(11, 16, 23, 0.84); border: 1px solid rgba(230, 162, 60, 0.55);",
        "  color: #eef2f6; box-shadow: 0 6px 18px rgba(0,0,0,0.45); backdrop-filter: blur(6px);",
        "  font: 600 11px/1.1 var(--font-ui, sans-serif); white-space: nowrap; transition: transform 0.12s ease, border-color 0.12s ease;",
        "}",
        ".dlBadge:hover { border-color: #f7c774; background: rgba(24, 32, 44, 0.95); }",
        ".dlBadgeName { font-weight: 700; color: #f3f6fa; }",
        ".dlBadgeRate { font: 700 10px/1 var(--font-mono, monospace); color: #f7c774; }",
        ".dlBadge.hired { border-color: rgba(56, 201, 138, 0.72); } .dlBadge.hired .dlBadgeRate { color: #38c98a; }",
        ".dlBadge.walked { opacity: 0.45; border-color: rgba(224, 90, 79, 0.55); } .dlBadge.walked .dlBadgeRate { color: #f28b82; }",
        "#dlCrosshair {",
        "  position: fixed; left: 50%; top: 50%; width: 10px; height: 10px; margin: -5px 0 0 -5px;",
        "  border-radius: 50%; border: 2px solid rgba(247, 199, 116, 0.72); pointer-events: none; z-index: 30;",
        "  transition: transform 0.12s ease, border-color 0.12s ease;",
        "}",
        "#dlCrosshair.hot { transform: scale(1.45); border-color: #38c98a; }",
        "#dlPrompt {",
        "  position: fixed; left: 50%; bottom: 54px; transform: translateX(-50%); z-index: 31;",
        "  padding: 7px 14px; border-radius: 999px; background: rgba(11, 16, 23, 0.90);",
        "  border: 1px solid rgba(230, 162, 60, 0.55); font: 600 12px/1.2 var(--font-ui, sans-serif); color: #f7e6c4;",
        "}",
        "#dlPrompt.hidden, #dlNegCard.hidden, #dlCrosshair.hidden { display: none !important; }",
        "#dlHintBar {",
        "  position: fixed; left: 14px; bottom: 12px; z-index: 30; padding: 6px 11px; border-radius: 9px;",
        "  background: rgba(11, 16, 23, 0.78); border: 1px solid rgba(186, 204, 224, 0.18);",
        "  font: 600 11px/1.1 var(--font-mono, monospace); color: #b7c4d3;",
        "}",
        "#dlNegCard {",
        "  position: fixed; right: 18px; top: 64px; bottom: 20px; width: min(390px, calc(100vw - 28px));",
        "  z-index: 35; pointer-events: auto; display: flex; flex-direction: column; gap: 10px;",
        "  padding: 15px 16px; border-radius: 14px; background: rgba(12, 18, 25, 0.94);",
        "  border: 1px solid rgba(230, 162, 60, 0.54); box-shadow: 0 24px 60px rgba(0, 0, 0, 0.74);",
        "  backdrop-filter: blur(12px); overflow-y: auto; overflow-x: hidden;",
        "  scrollbar-width: thin; scrollbar-color: rgba(230, 162, 60, 0.62) rgba(10, 14, 19, 0.92);",
        "}",
        "#dlNegCard::-webkit-scrollbar { width: 8px; }",
        "#dlNegCard::-webkit-scrollbar-track { background: rgba(10, 14, 19, 0.92); border-radius: 99px; }",
        "#dlNegCard::-webkit-scrollbar-thumb { background: linear-gradient(180deg, rgba(230,162,60,0.72), rgba(168,112,34,0.72)); border-radius: 99px; }",
        ".dlStatGrid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 7px; }",
        ".dlStatBox { padding: 7px 8px; border-radius: 9px; background: #101720; border: 1px solid rgba(186, 204, 224, 0.14); }",
        ".dlStatBox span { display: block; font: 600 9px/1 var(--font-mono, monospace); color: #8b9aad; text-transform: uppercase; }",
        ".dlStatBox b { display: block; margin-top: 3px; font: 700 13px/1 var(--font-mono, monospace); color: #eef2f6; }",
        ".dlQuoteBox { padding: 9px 11px; border-radius: 10px; background: #0e141c; border: 1px solid rgba(186, 204, 224, 0.16); font-size: 12px; color: #d6e0ec; line-height: 1.45; }",
        ".dlNoticeBox { padding: 8px 10px; border-radius: 9px; font-size: 12px; background: rgba(28, 36, 48, 0.95); border: 1px solid rgba(230, 162, 60, 0.45); color: #f6e7c8; }",
        ".dlNoticeBox.good { border-color: rgba(56, 201, 138, 0.58); background: rgba(14, 38, 29, 0.94); color: #d5f6e6; }",
        ".dlNoticeBox.danger { border-color: rgba(224, 90, 79, 0.58); background: rgba(45, 19, 18, 0.94); color: #fbd6d2; }",
        ".dlTierRow { display: flex; gap: 6px; flex-wrap: wrap; }",
        ".dlTierBtn { flex: 1; padding: 6px 8px; border-radius: 8px; border: 1px solid rgba(186, 204, 224, 0.22); background: #151f2b; color: #cad5e2; font: 600 11px/1 var(--font-mono, monospace); cursor: pointer; }",
        ".dlTierBtn.active, .dlTierBtn:hover { border-color: #e6a23c; color: #f7c774; background: rgba(54, 40, 18, 0.85); }",
        "@media (max-width: 900px), (max-height: 450px) {",
        "  #dlTopBar { top: 6px; left: 8px; right: 8px; gap: 5px; }",
        "  .dlPill { padding: 4px 8px; font-size: 10px; }",
        "  .dlBtn { padding: 5px 9px; font-size: 11px; }",
        "  #dlNegCard { top: 48px; bottom: 8px; right: 8px; width: min(350px, calc(100vw - 16px)); padding: 10px 12px; gap: 7px; }",
        "  #dlHintBar { display: none; }",
        "}"
      ].join("\n");
      document.head.appendChild(styleEl);

      hudRoot = document.createElement("div");
      hudRoot.id = "depotLotHud";
      hudRoot.innerHTML =
        '<div id="dlTopBar">' +
          '<div class="dlBarGroup">' +
            '<span class="dlPill"><span class="amber" id="dlClock">6:30 AM</span><span>Home Supply Depot Lot</span></span>' +
            '<span class="dlPill" id="dlCashCrewPill">Cash <span class="green">$0</span> | Crew <span class="amber">0/4</span></span>' +
          '</div>' +
          '<div class="dlBarGroup">' +
            '<button id="dlPathTraceBtn" class="dlBtn ptPill" type="button" title="Toggle Progressive GPU Path Tracing [P]">[P] Path Trace</button>' +
            '<button id="dlBtnRefresh" class="dlBtn" type="button">Refresh Lot</button>' +
            '<button id="dlBtnMute" class="dlBtn" type="button">' + (isMuted() ? "SFX Off" : "SFX On") + '</button>' +
            '<button id="dlBtnExit" class="dlBtn primary" type="button">Back to Garage</button>' +
          '</div>' +
        '</div>' +
        '<div id="dlBadgeLayer"></div>' +
        '<div id="dlCrosshair"></div>' +
        '<div id="dlPrompt" class="hidden"></div>' +
        '<div id="dlHintBar">WASD Walk | Drag or Click to Look | E / Click Worker to Talk | P Path Trace | Esc Close</div>' +
        '<div id="dlNegCard" class="hidden"></div>';
      document.body.appendChild(hudRoot);

      const dlPtBtn = hudRoot.querySelector("#dlPathTraceBtn");
      if (dlPtBtn) {
        dlPtBtn.addEventListener("click", function () {
          if (depotPathTracer) depotPathTracer.toggle();
        });
      }
      hudRoot.querySelector("#dlBtnExit").addEventListener("click", function () {
        if (onExitToGarage) onExitToGarage();
      });
      hudRoot.querySelector("#dlBtnMute").addEventListener("click", function () {
        const m = toggleMute();
        hudRoot.querySelector("#dlBtnMute").textContent = m ? "SFX Off" : "SFX On";
      });
      hudRoot.querySelector("#dlBtnRefresh").addEventListener("click", function () {
        const s = ACT2.ensureAct2State(getSimState());
        const res = ACT2.refreshDepotPool(s);
        if (res.ok) {
          wageDrafts = {};
          activeCandidateId = null;
          camFocusTarget = null;
          lotNotice = null;
          setSimState(res.state);
          playSfx("sfx_metal_pick");
          buildCandidates();
          renderNegCard();
          updateTopPill();
        }
      });

      updateTopPill();
    }

    function updateDepotPathTraceHud(ptStatus) {
      const btn = hudRoot && hudRoot.querySelector("#dlPathTraceBtn");
      if (!btn) return;
      if (!ptStatus || !ptStatus.enabled) {
        btn.classList.remove("active");
        btn.textContent = "[P] Path Trace";
        return;
      }
      btn.classList.add("active");
      if (!ptStatus.ready) {
        btn.textContent = "[P] PT Building...";
      } else if (ptStatus.isMoving) {
        btn.textContent = "[P] PT 60fps";
      } else {
        btn.textContent = "[P] PT " + Math.floor(ptStatus.samples || 0) + " spp";
      }
    }

    function updateTopPill() {
      if (!hudRoot) return;
      const s = ACT2.ensureAct2State(getSimState());
      const clockEl = hudRoot.querySelector("#dlClock");
      if (clockEl && IV) clockEl.textContent = IV.getLotClock(s).label;
      const pill = hudRoot.querySelector("#dlCashCrewPill");
      if (pill) {
        pill.innerHTML = 'Cash <span class="green">' + esc(fmtMoney(s.cash)) + '</span> | Crew <span class="amber">' + s.act2.crew.length + '/' + ACT2.MAX_GARAGE_STATIONS + '</span>';
      }
    }

    function openCandidateCard(candidateId) {
      const s = ACT2.ensureAct2State(getSimState());
      const cand = s.act2.dailyPool.find(function (c) { return c.id === candidateId; });
      if (!cand) return;
      activeCandidateId = candidateId;
      lotNotice = null;
      if (document.pointerLockElement) {
        try { document.exitPointerLock(); } catch (_) {}
      }

      // Smoothly frame candidate face-to-face at 1.75m distance (slightly offset right so card doesn't cover their face)
      const actor = candidateActors.find(function (a) { return a.id === candidateId; });
      if (actor) {
        const dirX = Math.sin(actor.baseRotY);
        const dirZ = Math.cos(actor.baseRotY);
        const rightX = Math.cos(actor.baseRotY);
        const rightZ = -Math.sin(actor.baseRotY);
        const camX = actor.root.position.x + dirX * 1.78 + rightX * 0.36;
        const camZ = actor.root.position.z + dirZ * 1.78 + rightZ * 0.36;
        const lookDx = (actor.root.position.x + rightX * 0.24) - camX;
        const lookDz = (actor.root.position.z + rightZ * 0.24) - camZ;
        camFocusTarget = {
          pos: new THREE.Vector3(camX, 1.56, camZ),
          yaw: Math.atan2(-lookDx, -lookDz),
          pitch: -0.05
        };
      }
      playSfx("sfx_metal_pick");
      if (IVUI && cand.status !== "hired" && cand.status !== "walked") {
        IVUI.open({
          characterId: candidateId,
          onOffer: renderNegCard,
          onQuestions: renderNegCard,
          onChange: syncLotAfterInterview,
          onClose: closeCandidateCard
        });
      }
      renderNegCard();
    }

    function closeCandidateCard() {
      activeCandidateId = null;
      camFocusTarget = null;
      lotNotice = null;
      if (IVUI) IVUI.close();
      renderNegCard();
    }

    // Interview time passed: update the clock, and send off anyone whose ride came.
    function syncLotAfterInterview(res) {
      updateTopPill();
      const pool = (res.state.act2 && res.state.act2.dailyPool) || [];
      for (let i = 0; i < res.departed.length; i++) {
        const actor = candidateActors.find(function (a) { return a.id === res.departed[i]; });
        const cand = pool.find(function (c) { return c.id === res.departed[i]; });
        if (actor) actor.walkingOff = true;
        if (actor && cand) updateBadgeElement(actor.badgeEl, cand);
      }
    }

    // Interviews: the card shows only what the player has learned about this candidate.
    function knownStatsBlock(s, cand) {
      const k = IV.getKnownStats(s, cand.id);
      function cell(label, entry, fmt) {
        const text = entry.state === "fact" ? fmt(entry.value) : entry.state === "claim" ? "says " + fmt(entry.value) : "Unknown";
        return '<div class="dlStatBox"><span>' + label + '</span><b style="' + (entry.state === "fact" ? "" : "color:#8b9aad;font-weight:600;") + '">' + esc(text) + '</b></div>';
      }
      const station = ACT2.GARAGE_STATIONS.find(function (st) { return st.id === k.preferredStation.value; });
      const learned = [];
      if (k.preferredStation.state === "fact" && station) learned.push("Best station: " + station.shortName + ".");
      if (k.wageFloor.state === "fact") learned.push("Accepts from $" + k.wageFloor.value + "/hr.");
      const nothing = k.unitsPerHour.state === "unknown" && k.qualityPct.state === "unknown" && k.reliabilityPct.state === "unknown";
      return '<div class="dlStatGrid">' +
          cell("Output", k.unitsPerHour, function (v) { return Number(v).toFixed(1) + " u/hr"; }) +
          cell("Quality", k.qualityPct, function (v) { return Number(v).toFixed(1) + "%"; }) +
          cell("Reliable", k.reliabilityPct, function (v) { return v + "%"; }) +
        '</div>' +
        '<div class="dlQuoteBox">' + esc(learned.length ? learned.join(" ") : nothing ? "You have not asked " + cand.name + " anything. An offer now is a blind hire." : "Ask more to fill in what is still unknown.") + '</div>';
    }

    function renderNegCard() {
      if (!hudRoot) return;
      const card = hudRoot.querySelector("#dlNegCard");
      const cross = hudRoot.querySelector("#dlCrosshair");
      if (!card) return;
      if (!activeCandidateId) {
        card.classList.add("hidden");
        if (cross) cross.classList.remove("hidden");
        return;
      }
      if (IVUI && IVUI.getMode() === "questions") {
        card.classList.add("hidden");
        if (cross) cross.classList.add("hidden");
        return;
      }

      const s = ACT2.ensureAct2State(getSimState());
      const cand = s.act2.dailyPool.find(function (c) { return c.id === activeCandidateId; });
      if (!cand) {
        card.classList.add("hidden");
        return;
      }

      card.classList.remove("hidden");
      if (cross) cross.classList.add("hidden");

      const crewCount = s.act2.crew.length;
      const minOffer = Math.max(10, Math.round(cand.askRate * 0.72));
      const maxOffer = Math.round(cand.askRate * 1.28);
      const lowRate = Math.max(10, Math.round(cand.askRate * 0.82));
      const fairRate = cand.counterRate || cand.askRate;
      const premRate = Math.round(cand.askRate * 1.14);
      const curOffer = typeof wageDrafts[cand.id] === "number" ? wageDrafts[cand.id] : fairRate;
      const prefStation = ACT2.GARAGE_STATIONS.find(function (st) { return st.id === cand.preferredStation; });
      const hideStats = !!(IV && IV.hidesStats(s, cand.id));

      const statusText = cand.status === "hired"
        ? '<span class="dlPill" style="border-color:rgba(56,201,138,0.6);"><span class="green">HIRED ON CREW</span></span>'
        : cand.status === "walked"
          ? '<span class="dlPill" style="border-color:rgba(224,90,79,0.6);color:#f28b82;">WALKED OFF</span>'
          : cand.status === "countered"
            ? '<span class="dlPill"><span class="amber">COUNTER: $' + cand.counterRate + '/hr</span></span>'
            : '<span class="dlPill"><span class="amber">ASKING: $' + cand.askRate + '/hr</span></span>';

      let actionBlock = "";
      if (cand.status === "hired") {
        actionBlock =
          '<div class="dlNoticeBox good">Deal closed! ' + esc(cand.name) + ' grabbed their gear and is ready to ride back to your garage folding table.</div>' +
          '<div style="display:flex;gap:8px;flex-wrap:wrap;">' +
            '<button id="dlLoadUpGarage" class="dlBtn emerald" type="button" style="flex:1;padding:10px 12px;">Load Up &amp; Head to Garage</button>' +
            '<button id="dlKeepRecruiting" class="dlBtn" type="button" style="padding:10px 12px;">Keep Recruiting</button>' +
          '</div>';
      } else if (cand.status === "walked") {
        actionBlock =
          '<div class="dlNoticeBox danger">' + esc(cand.name) + ' turned around and walked down the sidewalk. Try another worker on the curb or refresh the lot.</div>' +
          '<button id="dlCloseCardBtn2" class="dlBtn" type="button" style="padding:9px 12px;">Back to Parking Lot</button>';
      } else {
        const disabled = crewCount >= ACT2.MAX_GARAGE_STATIONS;
        actionBlock =
          '<div style="display:flex;flex-direction:column;gap:8px;padding:10px 11px;border-radius:10px;background:#0f161f;border:1px solid rgba(186,204,224,0.16);">' +
            '<div style="display:flex;justify-content:space-between;align-items:center;">' +
              '<span style="font:600 11px/1 var(--font-mono,monospace);color:#9fb0c2;">CASH OFFER</span>' +
              '<strong id="dlOfferReadout" style="font:700 13px/1 var(--font-mono,monospace);color:#f7c774;">$' + curOffer + '/hr ($' + (curOffer * ACT2.SHIFT_HOURS) + '/shift)</strong>' +
            '</div>' +
            '<div class="dlTierRow">' +
              '<button class="dlTierBtn ' + (curOffer <= lowRate ? "active" : "") + '" data-dltier="' + lowRate + '" type="button">Lowball $' + lowRate + '</button>' +
              '<button class="dlTierBtn ' + (curOffer === fairRate ? "active" : "") + '" data-dltier="' + fairRate + '" type="button">Fair $' + fairRate + '</button>' +
              '<button class="dlTierBtn ' + (curOffer >= premRate ? "active" : "") + '" data-dltier="' + premRate + '" type="button">Premium $' + premRate + '</button>' +
            '</div>' +
            '<input id="dlOfferSlider" type="range" min="' + minOffer + '" max="' + maxOffer + '" step="1" value="' + curOffer + '" style="width:100%;accent-color:#e6a23c;cursor:pointer;">' +
            '<button id="dlSubmitOffer" class="dlBtn primary" type="button" ' + (disabled ? "disabled" : "") + ' style="width:100%;padding:10px 12px;font-size:13px;">' +
              (disabled ? "Garage Full (4/4 Tables)" : ("Offer $" + curOffer + "/hr Cash")) +
            '</button>' +
          '</div>';
      }

      card.innerHTML =
        '<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;">' +
          '<div>' +
            '<div style="font:700 10px/1 var(--font-mono,monospace);color:#e6a23c;letter-spacing:0.12em;text-transform:uppercase;">' + esc(IV ? IV.getLotClock(s).label : "6:30 AM") + ' Curbside Negotiation</div>' +
            '<h3 style="margin:4px 0 0;font-size:19px;font-weight:700;color:#f2f5f9;">' + esc(cand.name) + '</h3>' +
            '<div style="font-size:12px;color:#9fb0c2;margin-top:2px;">' + esc(cand.archetype) + '</div>' +
          '</div>' +
          '<button id="dlCloseCardBtn" class="dlBtn" type="button" style="padding:5px 10px;font-size:11px;">Step Back</button>' +
        '</div>' +
        '<div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">' +
          statusText +
          (prefStation && !hideStats ? '<span class="dlPill" style="border-color:rgba(186,204,224,0.22);">Best: ' + esc(prefStation.shortName) + '</span>' : '') +
        '</div>' +
        (lotNotice ? '<div class="dlNoticeBox ' + esc(lotNotice.tone || "") + '">' + esc(lotNotice.text) + '</div>' : '') +
        (hideStats ? knownStatsBlock(s, cand) :
        '<div class="dlStatGrid">' +
          '<div class="dlStatBox"><span>Output</span><b>' + cand.unitsPerHour.toFixed(1) + ' u/hr</b></div>' +
          '<div class="dlStatBox"><span>Quality</span><b style="color:' + (cand.qualityPct >= 95 ? "#38c98a" : cand.qualityPct < 88 ? "#f28b82" : "#f7c774") + ';">' + cand.qualityPct.toFixed(1) + '%</b></div>' +
          '<div class="dlStatBox"><span>Reliable</span><b style="color:' + (cand.reliabilityPct >= 92 ? "#38c98a" : cand.reliabilityPct < 80 ? "#f28b82" : "#eef2f6") + ';">' + cand.reliabilityPct + '%</b></div>' +
        '</div>' +
        '<div style="display:flex;gap:5px;flex-wrap:wrap;">' +
          cand.traits.map(function (t) {
            return '<span style="padding:3px 8px;border-radius:999px;font:600 10px/1.1 var(--font-mono,monospace);background:#0f161f;border:1px solid rgba(186,204,224,0.2);color:#c2cedb;">' + esc(t) + '</span>';
          }).join("") +
        '</div>' +
        '<div class="dlQuoteBox">&ldquo;' + esc(cand.lastQuote) + '&rdquo;<div style="margin-top:5px;font-size:11px;color:#93a4b7;">' + esc(cand.bio) + '</div></div>') +
        actionBlock;

      // Wire card controls
      const closeBtn = card.querySelector("#dlCloseCardBtn");
      if (closeBtn) closeBtn.addEventListener("click", closeCandidateCard);
      const closeBtn2 = card.querySelector("#dlCloseCardBtn2");
      if (closeBtn2) closeBtn2.addEventListener("click", closeCandidateCard);
      const keepBtn = card.querySelector("#dlKeepRecruiting");
      if (keepBtn) keepBtn.addEventListener("click", closeCandidateCard);
      const loadBtn = card.querySelector("#dlLoadUpGarage");
      if (loadBtn) {
        loadBtn.addEventListener("click", function () {
          if (onExitToGarage) onExitToGarage();
        });
      }

      card.querySelectorAll("[data-dltier]").forEach(function (b) {
        b.addEventListener("click", function () {
          wageDrafts[cand.id] = parseInt(b.getAttribute("data-dltier"), 10);
          renderNegCard();
        });
      });

      const slider = card.querySelector("#dlOfferSlider");
      if (slider) {
        slider.addEventListener("input", function () {
          const val = parseInt(slider.value, 10);
          wageDrafts[cand.id] = val;
          const ro = card.querySelector("#dlOfferReadout");
          if (ro) ro.textContent = "$" + val + "/hr ($" + (val * ACT2.SHIFT_HOURS) + "/shift)";
          const sub = card.querySelector("#dlSubmitOffer");
          if (sub && !sub.disabled) sub.textContent = "Offer $" + val + "/hr Cash";
        });
      }

      const submitBtn = card.querySelector("#dlSubmitOffer");
      if (submitBtn) {
        submitBtn.addEventListener("click", function () {
          const curS = ACT2.ensureAct2State(getSimState());
          const offer = typeof wageDrafts[cand.id] === "number" ? wageDrafts[cand.id] : fairRate;
          const res = ACT2.negotiateWorker(curS, cand.id, offer);
          const actor = candidateActors.find(function (a) { return a.id === cand.id; });
          if (!res.ok) {
            lotNotice = { text: res.reason, tone: "danger" };
            renderNegCard();
            return;
          }
          if (res.outcome === "hired") {
            lotNotice = { text: "Hired " + res.worker.name + " at $" + res.worker.agreedRate + "/hr (" + res.tier + ")!", tone: "good" };
            if (actor) actor.nodTimer = 1.6;
            playSfx("sfx_order_chime");
          } else if (res.outcome === "counter") {
            wageDrafts[cand.id] = res.counterRate;
            lotNotice = { text: "Counter-offer: $" + res.counterRate + "/hr. '" + res.quote + "'", tone: "" };
            playSfx("sfx_ratchet");
          } else {
            lotNotice = { text: res.candidate.name + " walked off! '" + res.quote + "'", tone: "danger" };
            if (actor) actor.walkingOff = true;
            playSfx("sfx_phone_hangup");
          }
          setSimState(res.state);
          const updatedCand = res.state.act2.dailyPool.find(function (p) { return p.id === cand.id; });
          if (actor && updatedCand) updateBadgeElement(actor.badgeEl, updatedCand);
          updateTopPill();
          renderNegCard();
          if (IVUI) IVUI.refresh();
        });
      }
    }

    // ===================== Raycast & Input Handling =====================
    function raycastCandidate(ndcX, ndcY) {
      if (!raycaster || !camera || candidateActors.length === 0) return null;
      if (!rayNdcScratch) rayNdcScratch = new THREE.Vector2();
      rayNdcScratch.set(ndcX, ndcY);
      raycaster.setFromCamera(rayNdcScratch, camera);
      rayBoxesScratch.length = 0;
      for (let i = 0; i < candidateActors.length; i++) {
        if (!candidateActors[i].walkingOff || candidateActors[i].walkProgress < 0.85) {
          rayBoxesScratch.push(candidateActors[i].hitBox);
        }
      }
      const hits = raycaster.intersectObjects(rayBoxesScratch, false);
      if (hits.length > 0 && hits[0].distance <= 9.5) {
        return hits[0].object.userData.candidateId || null;
      }
      return null;
    }

    function bindInputEvents() {
      listen(renderer.domElement, "pointerdown", function (e) {
        if (!mounted || activeCandidateId) return;
        dragging = true;
        dragStartX = e.clientX;
        dragStartY = e.clientY;
        dragMoved = false;
      });

      listen(window, "pointermove", function (e) {
        if (!mounted || activeCandidateId) return;
        if (document.pointerLockElement === renderer.domElement) {
          fpYaw -= e.movementX * 0.0022;
          fpPitch = Math.max(-0.55, Math.min(0.65, fpPitch - e.movementY * 0.0022));
          return;
        }
        if (!dragging) return;
        const dx = e.clientX - dragStartX;
        const dy = e.clientY - dragStartY;
        if (Math.abs(dx) > 4 || Math.abs(dy) > 4) dragMoved = true;
        dragStartX = e.clientX;
        dragStartY = e.clientY;
        fpYaw -= dx * 0.0044;
        fpPitch = Math.max(-0.55, Math.min(0.65, fpPitch - dy * 0.0044));
      });

      listen(window, "pointerup", function (e) {
        if (!mounted || !dragging) return;
        dragging = false;
        if (dragMoved || activeCandidateId) return;
        const ndcX = (e.clientX / window.innerWidth) * 2 - 1;
        const ndcY = -(e.clientY / window.innerHeight) * 2 + 1;
        const hitId = raycastCandidate(ndcX, ndcY) || raycastCandidate(0, 0);
        if (hitId) {
          openCandidateCard(hitId);
        }
      });

      listen(window, "keydown", function (e) {
        if (!mounted) return;
        const k = e.key.toLowerCase();
        keys[k] = true;
        if (k === "escape") {
          if (activeCandidateId) {
            closeCandidateCard();
          } else if (onExitToGarage) {
            onExitToGarage();
          }
          return;
        }
        if (k === "p" && depotPathTracer) {
          const ae = document.activeElement;
          const isTyping = !!(ae && (ae.tagName === "INPUT" || ae.tagName === "TEXTAREA" || ae.tagName === "SELECT" || ae.isContentEditable));
          if (!isTyping) {
            e.preventDefault();
            depotPathTracer.toggle();
            return;
          }
        }
        if (k === "e" && !activeCandidateId) {
          const hitId = raycastCandidate(0, 0);
          if (hitId) openCandidateCard(hitId);
        }
      });

      listen(window, "keyup", function (e) {
        keys[e.key.toLowerCase()] = false;
      });

      listen(window, "resize", function () {
        if (!mounted || !camera) return;
        camera.aspect = window.innerWidth / window.innerHeight;
        camera.updateProjectionMatrix();
        if (depotLookdev) {
          depotLookdev.setSize(window.innerWidth, window.innerHeight);
        } else if (depotComposer) {
          depotComposer.setSize(window.innerWidth, window.innerHeight);
        }
      });
    }

    // ===================== Unified 35mm DSLR Lookdev (SSAO + Bokeh DoF + 4x MSAA HDR) =====================
    const DepotAcesShader = {
      uniforms: {
        tDiffuse: { value: null },
        uExposure: { value: 0.96 }
      },
      vertexShader: [
        "varying vec2 vUv;",
        "void main() {",
        "  vUv = uv;",
        "  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);",
        "}"
      ].join("\n"),
      fragmentShader: [
        "uniform sampler2D tDiffuse;",
        "uniform float uExposure;",
        "varying vec2 vUv;",
        "vec3 acesFilm(vec3 x) {",
        "  const float a = 2.51;",
        "  const float b = 0.03;",
        "  const float c = 2.43;",
        "  const float d = 0.59;",
        "  const float e = 0.14;",
        "  return clamp((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0);",
        "}",
        "void main() {",
        "  vec3 col = texture2D(tDiffuse, vUv).rgb * uExposure;",
        "  col = acesFilm(col);",
        "  col = clamp(mix(col, col * col * (3.0 - 2.0 * col), 0.16), 0.0, 1.0);",
        "  vec2 vc = (vUv - 0.5) * vec2(1.16, 1.0);",
        "  float vig = 1.0 - smoothstep(0.45, 1.15, dot(vc, vc) * 1.40) * 0.18;",
        "  col *= vig;",
        "  col = pow(max(col, vec3(0.0)), vec3(1.0 / 2.2));",
        "  gl_FragColor = vec4(col, 1.0);",
        "}"
      ].join("\n")
    };

    function disposeDepotPostProcessing() {
      if (depotLookdev) {
        depotLookdev.dispose();
        depotLookdev = null;
        depotComposer = null;
        depotBloomPass = null;
        depotAcesPass = null;
        msaaSamplesActive = 0;
        return;
      }
      if (depotBloomPass) {
        if (depotBloomPass.dispose) depotBloomPass.dispose();
        if (depotBloomPass.basic && depotBloomPass.basic.dispose) depotBloomPass.basic.dispose();
        if (depotBloomPass.compositeMaterial && depotBloomPass.compositeMaterial.dispose) depotBloomPass.compositeMaterial.dispose();
        if (depotBloomPass.materialHighPassFilter && depotBloomPass.materialHighPassFilter.dispose) depotBloomPass.materialHighPassFilter.dispose();
        if (depotBloomPass.separableBlurMaterials) {
          for (let i = 0; i < depotBloomPass.separableBlurMaterials.length; i++) {
            if (depotBloomPass.separableBlurMaterials[i] && depotBloomPass.separableBlurMaterials[i].dispose) {
              depotBloomPass.separableBlurMaterials[i].dispose();
            }
          }
        }
        depotBloomPass = null;
      }
      if (depotAcesPass) {
        if (depotAcesPass.material && depotAcesPass.material.dispose) depotAcesPass.material.dispose();
        depotAcesPass = null;
      }
      if (depotComposer) {
        if (depotComposer.copyPass && depotComposer.copyPass.material && depotComposer.copyPass.material.dispose) {
          depotComposer.copyPass.material.dispose();
        }
        if (depotComposer.renderTarget1) depotComposer.renderTarget1.dispose();
        if (depotComposer.renderTarget2) depotComposer.renderTarget2.dispose();
        depotComposer = null;
      }
      msaaSamplesActive = 0;
    }

    function initDepotPostProcessing() {
      disposeDepotPostProcessing();
      const LOOKDEV = root.EPIPHANY_LOOKDEV || null;
      const pr = Math.min(window.devicePixelRatio || 1, 1.5);
      renderer.setPixelRatio(pr);
      if (LOOKDEV && LOOKDEV.createCameraOpticsPipeline) {
        depotLookdev = LOOKDEV.createCameraOpticsPipeline({
          THREE: THREE,
          renderer: renderer,
          scene: scene,
          camera: camera,
          width: window.innerWidth,
          height: window.innerHeight,
          pixelRatio: pr,
          preset: "depot_lot",
          overrides: {
            dof: { focusDistance: 5.0, apertureRange: 1.28 },
            grade: { exposure: 0.98 }
          }
        });
        if (depotLookdev) {
          depotComposer = depotLookdev.composer;
          depotBloomPass = depotLookdev.bloomPass;
          depotAcesPass = depotLookdev.gradePass;
          msaaSamplesActive = depotLookdev.msaaSamples || 0;
          return;
        }
      }
      if (!THREE.EffectComposer || !THREE.RenderPass || !THREE.UnrealBloomPass || !THREE.ShaderPass) return;
      const isWebGL2 = !!(renderer.capabilities && renderer.capabilities.isWebGL2);
      const hasFloatRt = isWebGL2 && !!(renderer.extensions && (
        renderer.extensions.get("EXT_color_buffer_float") ||
        renderer.extensions.get("EXT_color_buffer_half_float")
      ));
      const rtType = hasFloatRt ? THREE.HalfFloatType : THREE.UnsignedByteType;
      const rtW = Math.max(1, Math.floor(window.innerWidth * pr));
      const rtH = Math.max(1, Math.floor(window.innerHeight * pr));
      const rtParams = {
        minFilter: THREE.LinearFilter,
        magFilter: THREE.LinearFilter,
        format: THREE.RGBAFormat,
        type: rtType,
        colorSpace: THREE.NoColorSpace,
        samples: 4
      };
      let target;
      const threeRev = Number(THREE.REVISION) || 0;
      if (isWebGL2 && threeRev >= 138) {
        target = new THREE.WebGLRenderTarget(rtW, rtH, rtParams);
        target.samples = 4;
        msaaSamplesActive = 4;
      } else if (isWebGL2 && THREE.WebGLMultisampleRenderTarget) {
        target = new THREE.WebGLMultisampleRenderTarget(rtW, rtH, rtParams);
        target.samples = 4;
        msaaSamplesActive = 4;
      } else if (isWebGL2) {
        target = new THREE.WebGLRenderTarget(rtW, rtH, rtParams);
        target.samples = 4;
        msaaSamplesActive = 4;
      } else {
        target = new THREE.WebGLRenderTarget(rtW, rtH, rtParams);
        msaaSamplesActive = 0;
      }
      depotComposer = new THREE.EffectComposer(renderer, target);
      depotComposer.setPixelRatio(pr);
      depotComposer.setSize(window.innerWidth, window.innerHeight);

      depotComposer.addPass(new THREE.RenderPass(scene, camera));
      depotBloomPass = new THREE.UnrealBloomPass(
        new THREE.Vector2(Math.floor(window.innerWidth * 0.5), Math.floor(window.innerHeight * 0.5)),
        0.09,
        0.34,
        2.45
      );
      depotComposer.addPass(depotBloomPass);

      depotAcesPass = new THREE.ShaderPass(DepotAcesShader);
      depotAcesPass.renderToScreen = true;
      depotComposer.addPass(depotAcesPass);

      // Keep renderer linear so DepotAcesPass performs the sole ACESFilmic + Linear->sRGB transform!
      renderer.toneMapping = THREE.NoToneMapping;
      renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
    }

    // ===================== Mount & Guaranteed +0 Leak Teardown =====================
    function mount() {
      if (mounted) return;
      mounted = true;

      // Save host EffectComposer renderer state and enable 4x MSAA + ACESFilmic + sRGB + PCFShadowMap
      prevPixelRatio = renderer.getPixelRatio ? renderer.getPixelRatio() : 1;
      prevToneMapping = renderer.toneMapping;
      prevToneMappingExposure = renderer.toneMappingExposure;
      prevOutputColorSpace = renderer.outputColorSpace;
      prevShadowAutoUpdate = renderer.shadowMap.autoUpdate;
      prevShadowType = renderer.shadowMap.type;
      maxAniso = (renderer.capabilities && renderer.capabilities.getMaxAnisotropy)
        ? Math.min(16, renderer.capabilities.getMaxAnisotropy())
        : 8;
      renderer.setRenderTarget(null);
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 0.96;
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = THREE.PCFShadowMap;
      renderer.shadowMap.autoUpdate = true;
      renderer.shadowMap.needsUpdate = true;

      scene = new THREE.Scene();
      scene.background = new THREE.Color("#2b3244");
      scene.fog = new THREE.FogExp2("#483d38", 0.021);

      camera = new THREE.PerspectiveCamera(58, window.innerWidth / window.innerHeight, 0.08, 160);
      pmremTarget = buildDawnPMREM();
      scene.environment = pmremTarget.texture;

      // Cinematic Chiaroscuro 6:30 AM Detroit Dawn Lighting Rig:
      // Low cool ambient fill so shadow sides drop cleanly into deep contrast against golden sunrise key!
      const hemi = new THREE.HemisphereLight(0x7ca2d6, 0x261d16, 0.44);
      scene.add(hemi);

      // Low-angle 6:30 AM golden-hour sunrise sunlight casting long crisp raking shadows from every worker & truck tire!
      const dirSun = new THREE.DirectionalLight(0xffb45c, 3.85);
      dirSun.position.set(28, 5.2, 10);
      if (root.EPIPHANY_LOOKDEV && root.EPIPHANY_LOOKDEV.applyCleanShadowBias) {
        root.EPIPHANY_LOOKDEV.applyCleanShadowBias(dirSun, 2048, {
          near: 2,
          far: 62,
          left: -17,
          right: 17,
          top: 13,
          bottom: -13,
          bias: -0.00028,
          normalBias: 0.018,
          radius: 2.0
        });
      } else {
        dirSun.castShadow = true;
        dirSun.shadow.mapSize.set(2048, 2048);
        dirSun.shadow.camera.near = 2;
        dirSun.shadow.camera.far = 62;
        dirSun.shadow.camera.left = -17;
        dirSun.shadow.camera.right = 17;
        dirSun.shadow.camera.top = 13;
        dirSun.shadow.camera.bottom = -13;
        dirSun.shadow.bias = -0.00028;
        dirSun.shadow.normalBias = 0.018;
      }
      dirSunLight = dirSun;
      scene.add(dirSun);

      // Crisp cool-blue western dawn rim light carving shoulders, faces & hair from the dark horizon
      const dirRim = new THREE.DirectionalLight(0x74a4e0, 0.85);
      dirRim.position.set(-18, 10, -12);
      scene.add(dirRim);

      // Focused warm contractor awning soffit downlight pool under the canopy
      const awningFill = new THREE.PointLight(0xffd49e, 24, 15, 2.0);
      awningFill.position.set(0.0, 3.85, -5.8);
      scene.add(awningFill);

      // Hero eye-level arrival framing: weathered aggregate asphalt + yellow stripes + sculpted pickup + lifelike crew + Home Depot awning!
      fpPos = new THREE.Vector3(0.45, 1.66, 3.65);
      fpYaw = 0.10;
      fpPitch = -0.05;
      camFocusTarget = null;
      activeCandidateId = null;
      lotNotice = null;
      steamSprites = [];
      raycaster = new THREE.Raycaster();
      tmpVec3 = new THREE.Vector3();

      // Ensure Act 2 daily pool is initialized
      const raw = getSimState();
      if (raw && ACT2) {
        // Interviews: pick each candidate's hidden variant once per playthrough, before the pool is built.
        const ivSeed = typeof root.__epiphanyInterviewSeed === "number" ? root.__epiphanyInterviewSeed : (Date.now() % 2147483647);
        const withIv = IV ? IV.ensureInterviewState(raw, ivSeed) : raw;
        const res = ACT2.depotPool(ACT2.ensureAct2State(withIv));
        if (res.ok) setSimState(IV ? IV.syncPool(res.state) : res.state);
      }

      injectHud();
      cachedHudCross = hudRoot ? hudRoot.querySelector("#dlCrosshair") : null;
      cachedHudPrompt = hudRoot ? hudRoot.querySelector("#dlPrompt") : null;
      lastRayFrame = -999;
      lastRayHitId = null;
      depotFrameIdx = 0;
      lastCamPosKey = "";
      buildEnvironment();
      buildCandidates();
      loadAct2DepotLotProps();
      if (root.EPIPHANY_LOOKDEV && root.EPIPHANY_LOOKDEV.applyMaxAnisotropy) {
        root.EPIPHANY_LOOKDEV.applyMaxAnisotropy(scene, renderer);
      }
      bindInputEvents();
      initDepotPostProcessing();

      const PERF = getPerfApi();
      if (PERF) {
        depotShadowScheduler = PERF.createShadowMapScheduler(renderer, { interval: 3 });
        depotPerfGovernor = PERF.createAdaptivePerfGovernor({
          maxDpr: 1.5,
          minDpr: 1.0,
          onScaleChange: function (nextDpr) {
            if (!mounted) return;
            renderer.setPixelRatio(nextDpr);
            if (depotLookdev && depotLookdev.setSize) {
              depotLookdev.setSize(window.innerWidth, window.innerHeight);
            } else if (depotComposer && depotComposer.setPixelRatio) {
              depotComposer.setPixelRatio(nextDpr);
            }
          }
        });
        PERF.registerActiveScene("depot_lot", {
          renderer: renderer,
          governor: depotPerfGovernor,
          shadowScheduler: depotShadowScheduler
        });
      }

      const LOOKDEV = root.EPIPHANY_LOOKDEV || null;
      depotPathTracer = (LOOKDEV && LOOKDEV.createHybridPathTracer && root.THREE_PT)
        ? LOOKDEV.createHybridPathTracer({
            THREE: THREE,
            THREE_PT: root.THREE_PT,
            renderer: renderer,
            scene: scene,
            camera: camera,
            preset: "depot_lot",
            hdrUrl: "assets/ibl/ibl_depot_sunrise.hdr",
            bounces: 5,
            transmissiveBounces: 8,
            filterGlossyFactor: 0.45,
            maxSamples: 128,
            enableDenoise: true,
            onStatusChange: updateDepotPathTraceHud
          })
        : null;

      camera.position.copy(fpPos);
      camera.lookAt(0.0, 1.48, -3.5);
      if (root.EPIPHANY_AUDIO_SPATIAL && root.EPIPHANY_AUDIO_SPATIAL.setScene) {
        root.EPIPHANY_AUDIO_SPATIAL.setScene("depot_lot");
      }
    }

    function unmount() {
      if (!mounted) return;
      mounted = false;
      if (root.EPIPHANY_AUDIO_SPATIAL && root.EPIPHANY_AUDIO_SPATIAL.getStatus && root.EPIPHANY_AUDIO_SPATIAL.getStatus().scene === "depot_lot") {
        root.EPIPHANY_AUDIO_SPATIAL.setScene("garage");
      }
      clearEvents();
      if (depotShadowScheduler) {
        depotShadowScheduler.dispose();
        depotShadowScheduler = null;
      }
      depotPerfGovernor = null;
      cachedHudCross = null;
      cachedHudPrompt = null;
      rayNdcScratch = null;
      rayBoxesScratch.length = 0;
      if (depotPathTracer) {
        depotPathTracer.disable();
        depotPathTracer = null;
      }
      disposeDepotPostProcessing();
      Object.keys(keys).forEach(function (k) { keys[k] = false; });
      dragging = false;
      activeCandidateId = null;
      camFocusTarget = null;
      if (IVUI) IVUI.dispose();

      clearCandidateActors();
      act2PropsLoadToken++;
      act2PropsLoaded = false;
      if (act2DracoLoader) {
        act2DracoLoader.dispose();
        act2DracoLoader = null;
      }
      if (act2PropsGroup && act2PropsGroup.parent) {
        act2PropsGroup.parent.remove(act2PropsGroup);
      }
      act2PropsGroup = null;
      depotAoPlaneGeo = null;
      depotContactAoMat = null;
      depotTruckAttachCtx = null;
      proceduralTruckFallbackFn = null;
      steamSprites = [];

      if (hudRoot && hudRoot.parentNode) hudRoot.parentNode.removeChild(hudRoot);
      hudRoot = null;
      if (styleEl && styleEl.parentNode) styleEl.parentNode.removeChild(styleEl);
      styleEl = null;

      // Dispose EVERY owned WebGL resource for exact +0/+0 leak delta!
      if (dirSunLight && dirSunLight.shadow && dirSunLight.shadow.map) {
        if (dirSunLight.shadow.map.depthTexture) {
          dirSunLight.shadow.map.depthTexture.dispose();
          dirSunLight.shadow.map.depthTexture = null;
        }
        dirSunLight.shadow.map.dispose();
        dirSunLight.shadow.map = null;
      }
      dirSunLight = null;

      if (pmremTarget) {
        pmremTarget.dispose();
        pmremTarget = null;
      }

      for (let i = 0; i < ownedGeos.length; i++) ownedGeos[i].dispose();
      ownedGeos.length = 0;
      for (let i = 0; i < ownedTexs.length; i++) ownedTexs[i].dispose();
      ownedTexs.length = 0;
      for (let i = 0; i < ownedMats.length; i++) ownedMats[i].dispose();
      ownedMats.length = 0;

      scene = null;
      camera = null;
      raycaster = null;
      tmpVec3 = null;

      // Restore host renderer state verbatim so Act 1 Garage EffectComposer + CinematicGradePass remain intact
      renderer.setRenderTarget(null);
      if (prevPixelRatio !== null && renderer.setPixelRatio) renderer.setPixelRatio(prevPixelRatio);
      if (prevToneMapping !== null) renderer.toneMapping = prevToneMapping;
      if (prevToneMappingExposure !== null) renderer.toneMappingExposure = prevToneMappingExposure;
      if (prevOutputColorSpace !== null) renderer.outputColorSpace = prevOutputColorSpace;
      if (prevShadowAutoUpdate !== null) renderer.shadowMap.autoUpdate = prevShadowAutoUpdate;
      if (prevShadowType !== null) renderer.shadowMap.type = prevShadowType;
      renderer.shadowMap.needsUpdate = true;
    }

    const DEPOT_TALK_LOOK = [[0.0, 0.02], [0.06, 0.01], [-0.05, 0.03], [0.02, -0.02], [-0.04, 0.01], [0.04, 0.02]];
    let _renderDepotDt = 0;
    let _renderDepotElapsed = 0;

    function renderDepotRaster() {
      if (depotLookdev) {
        let desiredFocus = 4.6;
        let desiredAperture = 1.26;
        if (activeCandidateId) {
          for (let ci = 0; ci < candidateActors.length; ci++) {
            const act = candidateActors[ci];
            if (act.id === activeCandidateId && act.root) {
              desiredFocus = Math.max(1.15, Math.min(6.0, camera.position.distanceTo(act.root.position)));
              desiredAperture = 1.14;
              break;
            }
          }
        } else if (candidateActors.length > 0) {
          let nearestFront = 6.2;
          const fwdX = -Math.sin(fpYaw);
          const fwdZ = -Math.cos(fpYaw);
          for (let ci = 0; ci < candidateActors.length; ci++) {
            const act = candidateActors[ci];
            if (!act.root || act.walkingOff) continue;
            const dx = act.root.position.x - camera.position.x;
            const dz = act.root.position.z - camera.position.z;
            const fwdDot = dx * fwdX + dz * fwdZ;
            if (fwdDot > 0.6) {
              const d = Math.hypot(dx, dz);
              if (d < nearestFront) nearestFront = d;
            }
          }
          desiredFocus = Math.max(2.6, Math.min(5.6, nearestFront));
          desiredAperture = 1.26;
        }
        depotLookdev.setFocus(desiredFocus, desiredAperture);
        depotLookdev.render(_renderDepotDt, _renderDepotElapsed);
      } else if (depotComposer) {
        depotComposer.render();
      } else {
        renderer.render(scene, camera);
      }
    }

    // ===================== Per-Frame Walk, Animation & Render Tick =====================
    function tickAndRender(dt, elapsed) {
      if (!mounted || !scene || !camera) return;
      const frameT0 = typeof performance !== "undefined" ? performance.now() : 0;
      depotFrameIdx++;
      if (dt > 0) fpsAvg = fpsAvg * 0.90 + (1 / dt) * 0.10;

      // 1. First-person movement or smooth face-to-face negotiation framing (freeze idle sway/bob while PT accumulates)
      if (camFocusTarget) {
        fpPos.lerp(camFocusTarget.pos, Math.min(1, dt * 6.5));
        let dYaw = camFocusTarget.yaw - fpYaw;
        while (dYaw > Math.PI) dYaw -= Math.PI * 2;
        while (dYaw < -Math.PI) dYaw += Math.PI * 2;
        fpYaw += dYaw * Math.min(1, dt * 6.5);
        fpPitch += (camFocusTarget.pitch - fpPitch) * Math.min(1, dt * 6.5);
        camera.position.copy(fpPos);
      } else {
        let moveF = (keys["w"] || keys["arrowup"] ? 1 : 0) - (keys["s"] || keys["arrowdown"] ? 1 : 0);
        let moveR = (keys["d"] || keys["arrowright"] ? 1 : 0) - (keys["a"] || keys["arrowleft"] ? 1 : 0);
        const ptStatic = !!(depotPathTracer && depotPathTracer.isEnabled() && moveF === 0 && moveR === 0 && !dragging);
        if (moveF !== 0 || moveR !== 0) {
          const len = Math.hypot(moveF, moveR);
          moveF /= len;
          moveR /= len;
          const speed = 3.8 * dt;
          const fwdX = -Math.sin(fpYaw);
          const fwdZ = -Math.cos(fpYaw);
          const rightX = Math.cos(fpYaw);
          const rightZ = -Math.sin(fpYaw);
          fpPos.x = Math.max(-11.5, Math.min(11.5, fpPos.x + (fwdX * moveF + rightX * moveR) * speed));
          fpPos.z = Math.max(-5.2, Math.min(13.5, fpPos.z + (fwdZ * moveF + rightZ * moveR) * speed));
          headBob += dt * 9.5;
        }
        const bobY = ptStatic ? 0 : Math.sin(headBob) * 0.022;
        camera.position.set(fpPos.x, fpPos.y + bobY, fpPos.z);
      }

      tmpVec3.set(
        camera.position.x - Math.sin(fpYaw) * Math.cos(fpPitch),
        camera.position.y + Math.sin(fpPitch),
        camera.position.z - Math.cos(fpYaw) * Math.cos(fpPitch)
      );
      camera.lookAt(tmpVec3);

      // 2. Animate steaming coffee wisps on contractor pickup tailgate (camera-facing billboards)
      for (let s = 0; s < steamSprites.length; s++) {
        const st = steamSprites[s];
        const cyc = (elapsed * 0.42 + st.phase) % 1.0;
        st.sprite.position.set(
          st.baseX + Math.sin(elapsed * 1.4 + st.phase) * 0.04,
          st.baseY + cyc * 0.48,
          st.baseZ + Math.cos(elapsed * 1.1 + st.phase) * 0.03
        );
        const sc = 0.72 + cyc * 0.95;
        st.sprite.scale.set(sc, sc * 1.25, 1);
        st.sprite.lookAt(camera.position);
        st.sprite.material.opacity = Math.sin(cyc * Math.PI) * 0.46;
      }

      // 3. Animate standing day-laborers with lifelike asynchronous breathing, gaze saccades, weight shifts & gestures
      const halfW = window.innerWidth * 0.5;
      const halfH = window.innerHeight * 0.5;
      let anyWalkingOff = false;
      for (let i = 0; i < candidateActors.length; i++) {
        const a = candidateActors[i];
        const breathRad = elapsed * (Math.PI * 2.0) * (a.breathHz || 0.25) + a.phase;
        const breath = Math.sin(breathRad) * 0.5 + 0.5;
        const swayRad = elapsed * (Math.PI * 2.0) * (a.swayHz || 0.09) + a.phase * 1.7;

        if (a.walkingOff) {
          anyWalkingOff = true;
          a.walkProgress = Math.min(1.0, a.walkProgress + dt * 0.18);
          a.root.position.x = a.basePos.x + a.walkProgress * 12.5;
          a.root.rotation.y = Math.PI * 0.5;
          const stride = elapsed * 5.6 + a.phase;
          if (a.torso) {
            a.torso.rotation.x = 0.04;
            a.torso.rotation.y = Math.sin(stride) * 0.06;
            a.torso.rotation.z = Math.cos(stride) * 0.025;
          }
          if (a.armL) a.armL.rotation.x = Math.sin(stride) * 0.28;
          if (a.armR) a.armR.rotation.x = -Math.sin(stride) * 0.28;
          if (a.forearmL) a.forearmL.rotation.x = -0.14 + Math.max(0, Math.sin(stride)) * 0.14;
          if (a.forearmR) a.forearmR.rotation.x = -0.14 + Math.max(0, -Math.sin(stride)) * 0.14;
        } else {
          // Preserve each waiting worker's natural asymmetric stance; only snap to face player when talking or right beside them!
          const dx = camera.position.x - a.root.position.x;
          const dz = camera.position.z - a.root.position.z;
          const dist = Math.hypot(dx, dz);
          const talking = activeCandidateId === a.id;
          const engaged = dist < 2.6 || talking;
          const targetRot = engaged ? Math.atan2(dx, dz) : a.baseRotY;
          let diff = targetRot - a.root.rotation.y;
          while (diff > Math.PI) diff -= Math.PI * 2;
          while (diff < -Math.PI) diff += Math.PI * 2;
          a.root.rotation.y += diff * Math.min(1, dt * 3.2);

          // Distinct asymmetric human stances (ZERO robotic identical A-poses!)
          const st = a.stance || "relaxed_lean";
          let tPitch = 0.012, tYaw = 0.0, tRoll = 0.0;
          let lX = -0.05, lY = 0.0, lZ = 0.02, flX = -0.10, flY = 0.0;
          let rX = -0.06, rY = 0.0, rZ = -0.02, frX = -0.12, frY = 0.0;
          let headBiasYaw = 0.0, headBiasPitch = 0.0;

          if (st === "coffee_hold") {
            // Casual hip weight shift, right elbow bent holding steaming dawn coffee cup, left hand relaxed near belt
            tPitch = 0.015; tYaw = -0.08; tRoll = 0.034;
            rX = -0.32; rY = 0.10; rZ = -0.04; frX = -0.74; frY = 0.14;
            lX = 0.04; lY = -0.05; lZ = 0.06; flX = -0.20; flY = -0.06;
            headBiasYaw = -0.18; headBiasPitch = 0.02;
          } else if (st === "converse_right") {
            // Natural relaxed standing stance conversing with coworker (soft elbow bend + gentle asymmetric arm angle)
            tPitch = 0.016; tYaw = 0.12; tRoll = -0.028;
            lX = -0.06; lY = -0.06; lZ = 0.05; flX = -0.22; flY = -0.10;
            rX = -0.14; rY = 0.08; rZ = -0.04; frX = -0.34; frY = 0.12;
            headBiasYaw = 0.22; headBiasPitch = -0.01;
          } else if (st === "clipboard_check") {
            // Left forearm holding contractor clipboard while right hand hangs casually with soft natural bend
            tPitch = 0.026; tYaw = -0.08; tRoll = 0.024;
            lX = -0.30; lY = -0.12; lZ = 0.04; flX = -0.72; flY = -0.12;
            rX = 0.04; rY = 0.05; rZ = -0.06; frX = -0.24; frY = 0.08;
            headBiasYaw = 0.12; headBiasPitch = 0.08;
          } else if (st === "hands_on_belt") {
            // Relaxed contrapposto lean with left hand resting near belt & right arm hanging softly with slight bend
            tPitch = -0.012; tYaw = 0.09; tRoll = -0.032;
            lX = -0.06; lY = -0.14; lZ = 0.07; flX = -0.38; flY = -0.22;
            rX = 0.03; rY = 0.04; rZ = -0.04; frX = -0.18; frY = 0.06;
            headBiasYaw = -0.18; headBiasPitch = -0.02;
          } else if (st === "converse_left") {
            // Relaxed listener leaning slightly left with gentle asymmetric arm hang
            tPitch = 0.016; tYaw = -0.10; tRoll = 0.026;
            lX = -0.16; lY = -0.14; lZ = 0.03; flX = -0.42; flY = -0.18;
            rX = 0.04; rY = 0.04; rZ = -0.05; frX = -0.18; frY = 0.06;
            headBiasYaw = -0.20; headBiasPitch = 0.01;
          } else {
            // Relaxed contrapposto wait stance with soft shoulder drop & natural bent elbows
            tPitch = 0.010; tYaw = 0.06; tRoll = -0.024;
            lX = -0.05; lY = -0.04; lZ = 0.04; flX = -0.18; flY = -0.06;
            rX = -0.12; rY = 0.06; rZ = -0.04; frX = -0.30; frY = 0.08;
            headBiasYaw = 0.12;
          }

          // Organic idle weight shift & chest breathing layered cleanly on top of stance
          const weightShift = tRoll + Math.sin(swayRad) * 0.018 + Math.sin(swayRad * 2.13 + a.phase) * 0.007;
          if (a.torso) {
            a.torso.rotation.x = (talking ? 0.045 : tPitch) + breath * 0.016;
            a.torso.rotation.y = (talking ? 0.0 : tYaw) + Math.sin(swayRad * 1.37) * (talking ? 0.024 : 0.036);
            a.torso.rotation.z = weightShift;
          }

          // Natural asymmetric shoulder rise from breathing + realistic conversational arm gestures
          // Keep clipboard-carrying left arm steadily braced under clipboard while gesturing with right hand!
          const holdsClipboard = st === "clipboard_check";
          const gWave = Math.sin(elapsed * 2.1 + a.phase) * Math.sin(elapsed * 0.87 + a.phase * 1.4);
          const gWave2 = Math.cos(elapsed * 1.85 + a.phase * 0.7) * Math.sin(elapsed * 0.63 + a.phase);
          if (a.armL) {
            a.armL.rotation.x = (talking && !holdsClipboard) ? (-0.22 + gWave * 0.14) : (lX + Math.sin(swayRad * 1.4) * 0.020);
            a.armL.rotation.y = (talking && !holdsClipboard) ? 0.0 : lY;
            a.armL.rotation.z = ((talking && !holdsClipboard) ? 0.015 : lZ) + breath * 0.012;
          }
          if (a.armR) {
            a.armR.rotation.x = talking ? (-0.28 + gWave2 * 0.16) : (rX + Math.cos(swayRad * 1.2) * 0.026);
            a.armR.rotation.y = talking ? 0.0 : rY;
            a.armR.rotation.z = (talking ? -0.015 : rZ) - breath * 0.015;
          }
          if (a.forearmL) {
            a.forearmL.rotation.x = (talking && !holdsClipboard) ? (-0.28 + gWave * 0.12) : (flX + breath * 0.018);
            a.forearmL.rotation.y = (talking && !holdsClipboard) ? 0.0 : flY;
          }
          if (a.forearmR) {
            a.forearmR.rotation.x = talking ? (-0.32 + gWave2 * 0.13) : (frX + breath * 0.022);
            a.forearmR.rotation.y = talking ? 0.0 : frY;
          }

          // Realistic head gaze saccades with smooth ease-in-out turns & natural 2.2-4.6s hold pauses!
          a.gazeHold -= dt;
          if (a.gazeHold <= 0) {
            a.gazeStep = (a.gazeStep + 1) % 6;
            a.gazeHold = talking ? (1.8 + ((a.gazeStep * 7 + i) % 4) * 0.55) : (2.3 + ((a.gazeStep * 5 + i) % 5) * 0.52);
            if (talking) {
              const tgt = DEPOT_TALK_LOOK[(a.gazeStep + i) % 6];
              a.gazeTargetYaw = tgt[0];
              a.gazeTargetPitch = tgt[1];
            } else {
              const idxG = (a.gazeStep + i) % 6;
              if (idxG === 0) { a.gazeTargetYaw = headBiasYaw; a.gazeTargetPitch = headBiasPitch; }
              else if (idxG === 1) { a.gazeTargetYaw = headBiasYaw + 0.14; a.gazeTargetPitch = -0.02; }
              else if (idxG === 2) { a.gazeTargetYaw = headBiasYaw - 0.16; a.gazeTargetPitch = 0.02; }
              else if (idxG === 3) { a.gazeTargetYaw = 0.04; a.gazeTargetPitch = 0.01; }
              else if (idxG === 4) { a.gazeTargetYaw = headBiasYaw + 0.08; a.gazeTargetPitch = 0.03; }
              else { a.gazeTargetYaw = headBiasYaw - 0.08; a.gazeTargetPitch = -0.02; }
            }
          }
          const saccadeRate = Math.min(1, dt * 4.6);
          a.gazeCurYaw += (a.gazeTargetYaw - a.gazeCurYaw) * saccadeRate;
          a.gazeCurPitch += (a.gazeTargetPitch - a.gazeCurPitch) * saccadeRate;

          if (a.head) {
            let nod = 0;
            if (a.nodTimer > 0) {
              a.nodTimer = Math.max(0, a.nodTimer - dt);
              nod = Math.sin(a.nodTimer * 10.5) * Math.min(1.0, a.nodTimer * 2.0) * 0.15;
            }
            a.head.rotation.x = a.gazeCurPitch + nod - breath * 0.008;
            a.head.rotation.y = a.gazeCurYaw;
            a.head.rotation.z = -weightShift * 0.65 + (talking ? Math.sin(elapsed * 0.7 + a.phase) * 0.028 : 0.0);
          }
          if (talking && IVUI) IVUI.driveSpeech(a, dt);
        }

        // Project floating badge above worker head (dirty-checked to eliminate redundant DOM layout/paint thrash!)
        if (a.badgeEl) {
          if (activeCandidateId || a.walkProgress > 0.72) {
            if (a._badgeVis !== false) {
              a.badgeEl.style.display = "none";
              a._badgeVis = false;
            }
          } else {
            tmpVec3.set(a.root.position.x, a.root.position.y + 1.98, a.root.position.z);
            tmpVec3.project(camera);
            if (tmpVec3.z < 1.0 && tmpVec3.x > -1.05 && tmpVec3.x < 1.05 && tmpVec3.y > -1.05 && tmpVec3.y < 1.05) {
              const bx = Math.round(tmpVec3.x * halfW + halfW);
              const by = Math.round(-tmpVec3.y * halfH + halfH);
              if (a._badgeVis !== true) {
                a.badgeEl.style.display = "inline-flex";
                a._badgeVis = true;
              }
              if (a._badgeX !== bx) {
                a.badgeEl.style.left = bx + "px";
                a._badgeX = bx;
              }
              if (a._badgeY !== by) {
                a.badgeEl.style.top = by + "px";
                a._badgeY = by;
              }
            } else if (a._badgeVis !== false) {
              a.badgeEl.style.display = "none";
              a._badgeVis = false;
            }
          }
        }
      }

      // 4. Update crosshair & interaction prompt when walking freely (throttled when camera & crowd are stationary!)
      if (hudRoot && !activeCandidateId) {
        const camKey = ((camera.position.x * 100) | 0) + "|" + ((camera.position.z * 100) | 0) + "|" + ((fpYaw * 200) | 0) + "|" + ((fpPitch * 200) | 0);
        const needRay = anyWalkingOff || dragging || camKey !== lastCamPosKey || (depotFrameIdx - lastRayFrame) >= 8;
        if (needRay) {
          lastCamPosKey = camKey;
          lastRayFrame = depotFrameIdx;
          const hitId = raycastCandidate(0, 0);
          if (hitId !== lastRayHitId) {
            lastRayHitId = hitId;
            if (hitId) {
              const s = ACT2.ensureAct2State(getSimState());
              const c = s.act2.dailyPool.find(function (p) { return p.id === hitId; });
              if (cachedHudCross) cachedHudCross.classList.add("hot");
              if (cachedHudPrompt && c) {
                cachedHudPrompt.textContent = "[E] or Click | Talk to " + c.name + " ($" + (c.counterRate || c.askRate) + "/hr)";
                cachedHudPrompt.classList.remove("hidden");
              }
            } else {
              if (cachedHudCross) cachedHudCross.classList.remove("hot");
              if (cachedHudPrompt) cachedHudPrompt.classList.add("hidden");
            }
          }
        }
      } else if (cachedHudPrompt && lastRayHitId !== null) {
        lastRayHitId = null;
        cachedHudPrompt.classList.add("hidden");
      }

      if (depotShadowScheduler) {
        depotShadowScheduler.beforeRender(anyWalkingOff);
      }

      _renderDepotDt = dt;
      _renderDepotElapsed = elapsed;
      if (depotPathTracer && depotPathTracer.isEnabled()) {
        depotPathTracer.renderFrame(dt, elapsed, renderDepotRaster);
      } else {
        renderDepotRaster();
      }
      if (depotPerfGovernor && frameT0 > 0) {
        depotPerfGovernor.recordFrame(performance.now() - frameT0, dt * 1000);
      }
    }

    function setFpView(x, y, z, yaw, pitch) {
      if (!mounted || !fpPos || !camera) return;
      camFocusTarget = null;
      fpPos.set(x, y, z);
      fpYaw = yaw;
      fpPitch = pitch;
      camera.position.set(x, y, z);
    }

    function onCrewGlbReady() {
      if (mounted) buildCandidates();
    }

    return {
      mount: mount,
      unmount: unmount,
      isMounted: function () { return mounted; },
      tickAndRender: tickAndRender,
      setFpView: setFpView,
      openCandidateCard: openCandidateCard,
      closeCandidateCard: closeCandidateCard,
      onCrewGlbReady: onCrewGlbReady,
      getPathTracer: function () { return depotPathTracer; },
      getCandidateIds: function () { return candidateActors.map(function (a) { return a.id; }); },
      getStats: function () {
        const ld = depotLookdev ? depotLookdev.getStatus() : null;
        return {
          mounted: mounted,
          fps: Math.round(fpsAvg),
          msaaSamples: ld ? ld.msaaSamples : msaaSamplesActive,
          ssaoEnabled: ld ? ld.ssaoEnabled : false,
          dofEnabled: ld ? ld.dofEnabled : false,
          focusDistance: ld ? ld.focusDistance : 0,
          preset: ld ? ld.preset : "depot_lot",
          candidatesVisible: candidateActors.length,
          act2PropsLoaded: act2PropsLoaded,
          activeCandidateId: activeCandidateId,
          pathTracer: depotPathTracer ? depotPathTracer.getStatus() : null
        };
      }
    };
  }

  return {
    createDepotLot3D: createDepotLot3D,
    ARCHETYPE_BY_ID: ARCHETYPE_BY_ID,
    CURB_SLOTS: CURB_SLOTS
  };
});
