/* Epiphany Act 2: Downtown Detroit 18th-Floor 3D Investor Pitch Boardroom Scene */
(function (root, factory) {
  const api = factory(root);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  root.EPIPHANY_PITCH_ROOM_3D = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (root) {
  "use strict";

  const INVESTOR_SEATS = [
    {
      role: "Technical Hardware Partner",
      node: "investor_exec_f",
      x: -1.08,
      z: -1.02,
      rotY: 0.24,
      scale: 1.00,
      phase: 0.4,
      // Seat-local [lateral, forward, size] of each hand resting on the table, matching the baked pose
      tableHands: [[-0.005, 0.345, 1.25]]
    },
    {
      role: "Lead Partner",
      node: "investor_exec_m",
      x: -0.26,
      z: -1.08,
      rotY: 0.05,
      scale: 1.00,
      phase: 1.9,
      tableHands: []
    },
    {
      role: "Financial Associate",
      node: "investor_exec_m2",
      x: 0.54,
      z: -1.02,
      rotY: -0.18,
      scale: 1.00,
      phase: 3.3,
      tableHands: [[-0.170, 0.365, 1.0]]
    }
  ];

  const BOARDROOM_DEFAULTS = {
    camPos: [0.32, 1.56, 2.52],
    lookAt: [-0.48, 1.28, -1.25],
    tableY: 0.75
  };

  function findPivotByPrefix(rootObj, prefix) {
    let found = null;
    rootObj.traverse(function (o) {
      if (found || !o.name) return;
      if (
        o.name === prefix ||
        o.name.indexOf(prefix + ".") === 0 ||
        (o.name.indexOf(prefix) === 0 && /^_?\d+$/.test(o.name.slice(prefix.length)))
      ) {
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

  function createPitchRoom3D(opts) {
    const THREE = root.THREE;
    const ACT2 = root.EPIPHANY_ACT2;
    const renderer = opts.renderer;
    const getSimState = opts.getSimState;
    const setSimState = opts.setSimState;
    const onExitToGarage = opts.onExitToGarage;
    const onEnterFactoryFloor = opts.onEnterFactoryFloor || function () {};
    const getCrewGlb = opts.getCrewGlb || function () { return null; };
    const buildThermolockReplica = opts.buildThermolockReplica || function () { return null; };
    const playSfx = opts.playSfx || function () {};
    const toggleMute = opts.toggleMute || function () { return false; };
    const isMuted = opts.isMuted || function () { return false; };

    let mounted = false;
    let scene = null;
    let camera = null;
    let pmremTarget = null;
    let sunsetDirLight = null;
    let hudRoot = null;
    let styleEl = null;

    // Saved host renderer state so Garage EffectComposer + CinematicGradePass return verbatim
    let prevPixelRatio = null;
    let prevToneMapping = null;
    let prevToneMappingExposure = null;
    let prevOutputColorSpace = null;
    let prevShadowAutoUpdate = null;
    let prevShadowType = null;
    let maxAniso = 8;
    let pitchLookdev = null;
    let pitchPathTracer = null;
    let pitchComposer = null;
    let pitchBloomPass = null;
    let pitchAcesPass = null;
    let msaaSamplesActive = 0;

    // Owned WebGL resources for guaranteed exact +0/+0 leak disposal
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
      const clone = src.clone(true);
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
      walkPair(src, clone);
      for (let i = 0; i < dstMeshes.length; i++) {
        const sm = srcMeshes[i];
        const dm = dstMeshes[i];
        if (dm.userData && dm.userData._autoClonedSkeleton && dm.userData._autoClonedSkeleton !== sm.skeleton) {
          dm.userData._autoClonedSkeleton._epiphanyManaged = true;
          ownedSkeletons.push(dm.userData._autoClonedSkeleton);
          continue;
        }
        if (!sm.skeleton) continue;
        const clonedBones = sm.skeleton.bones.map(function (b) { return boneMap.get(b) || b; });
        const inverses = sm.skeleton.boneInverses.map(function (m) { return m.clone(); });
        const newSkel = new THREE.Skeleton(clonedBones, inverses);
        newSkel._epiphanyManaged = true;
        dm.bind(newSkel, sm.bindMatrix);
        ownedSkeletons.push(newSkel);
      }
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

    // Dynamic boardroom objects & state
    let pitchScreenCanvas = null;
    let pitchScreenCtx = null;
    let pitchScreenTex = null;
    let investorGroup = null;
    let investorActors = []; // [{ root, torso, head, armL, armR, forearmL, forearmR, baseRotY, phase, role }]
    let prototypeAnchor = null;
    let prototypeObj = null;
    let act2PropsGroup = null;
    let proceduralTableFallbackGroup = null;
    let act2PropsLoaded = false;
    let act2PropsLoadToken = 0;
    let act2DracoLoader = null;
    let boardroomAoPlaneGeo = null;
    let boardroomTableAoMat = null;
    let boardroomFloorAoMat = null;
    let pitchShadowScheduler = null;
    let pitchPerfGovernor = null;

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

    let fpsAvg = 60;
    let camYawOffset = 0;
    let camPitchOffset = 0;
    let dragging = false;
    let dragStartX = 0;
    let dragStartY = 0;
    let camTargetPos = null;
    let camTargetLook = null;
    let camCurrentPos = null;
    let camCurrentLook = null;
    let camOverride = null;

    // Physical reaction animation timers
    let reactionKind = "neutral"; // neutral | good | bluff | term_sheet | closed
    let reactionTimer = 0;
    let hudNotice = null;
    let tsDraft = null;

    // ===================== Procedural Detroit High-Rise PBR Textures (Albedo + Normal + Roughness) =====================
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
      g.addColorStop(0.0, "rgba(2,4,8,0.74)");
      g.addColorStop(0.45, "rgba(2,4,8,0.38)");
      g.addColorStop(0.78, "rgba(2,4,8,0.10)");
      g.addColorStop(1.0, "rgba(2,4,8,0.0)");
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, 128, 128);
      const tex = trackTex(new THREE.CanvasTexture(c));
      tex.colorSpace = THREE.SRGBColorSpace;
      return tex;
    }

    function makeWalnutPBRMaps() {
      const w = 1024;
      const h = 512;
      const nw = 512;
      const nh = 256;
      const PERF = getPerfApi();
      const buildBundle = function () {
        const c = document.createElement("canvas");
        c.width = w;
        c.height = h;
        const ctx = c.getContext("2d");
        const img = ctx.createImageData(w, h);
        const d = img.data;

        const heightArr = new Float32Array(nw * nh);
        const roughArr = new Float32Array(nw * nh);

        for (let y = 0; y < h; y++) {
          const my = y < h / 2 ? y : (h - 1 - y);
          const ny = my / (h * 0.5);
          const sinNy5 = Math.sin(ny * 5.0) * 1.1;
          const centerSeam = Math.abs(y - h * 0.5) < 1.5 ? 0.42 : 1.0;
          const row = y * w;
          const evenY = (y & 1) === 0;
          const nRow = (y >> 1) * nw;
          for (let x = 0; x < w; x++) {
            const nx = x / w;
            const warp = Math.sin(nx * 12.56636 + sinNy5) * 0.14
              + Math.sin(nx * 31.4159 - ny * 4.0) * 0.045;
            const ringCoord = (ny * 9.5 + warp * 4.5 + Math.sin(nx * 9.0) * 0.45);
            const cathedral = Math.sin(ringCoord * 6.28318) * 0.5 + 0.5;
            const finePore = Math.sin(nx * 320.0 + ny * 38.0 + cathedral * 4.0) * 0.5 + 0.5;
            const sapMix = 0.25 + 0.75 * Math.pow(cathedral, 0.72);

            const r = ((24 + sapMix * 58 + finePore * 8) * centerSeam + 0.5) | 0;
            const g = ((13 + sapMix * 33 + finePore * 5) * centerSeam + 0.5) | 0;
            const b = ((8 + sapMix * 17 + finePore * 3) * centerSeam + 0.5) | 0;
            const idx = (row + x) * 4;
            d[idx] = r > 255 ? 255 : r;
            d[idx + 1] = g > 255 ? 255 : g;
            d[idx + 2] = b > 255 ? 255 : b;
            d[idx + 3] = 255;

            if (evenY && (x & 1) === 0) {
              const ni = nRow + (x >> 1);
              heightArr[ni] = (cathedral * 0.55 + finePore * 0.45) * centerSeam;
              roughArr[ni] = 0.78 + (1.0 - finePore) * 0.22;
            }
          }
        }
        ctx.putImageData(img, 0, 0);
        return {
          cCol: c,
          cNorm: buildNormalCanvasFromHeight(heightArr, nw, nh, 1.15),
          cRough: buildRoughCanvasFromArray(roughArr, nw, nh),
          upgraded: false
        };
      };

      const bundle = PERF && PERF.sharedAssetCache
        ? PERF.sharedAssetCache.cacheCpuAsset("boardroom_walnut_pbr_v1", buildBundle)
        : buildBundle();

      const map = wrapCachedCanvasTex(bundle.cCol, true, null, null);
      const normalMap = wrapCachedCanvasTex(bundle.cNorm, false, 1, 1);
      const roughnessMap = wrapCachedCanvasTex(bundle.cRough, false, 1, 1);

      if (typeof Image !== "undefined" && !bundle.upgraded) {
        const ctx = bundle.cCol.getContext("2d");
        const plateImg = new Image();
        plateImg.onload = function () {
          ctx.save();
          ctx.translate(w * 0.5, h * 0.5);
          ctx.rotate(Math.PI * 0.5);
          ctx.drawImage(plateImg, -h * 0.5, -w * 0.5, h, w);
          ctx.restore();
          ctx.fillStyle = "rgba(14, 7, 3, 0.42)";
          ctx.fillRect(0, 0, w, h);
          ctx.fillStyle = "rgba(10, 5, 2, 0.60)";
          ctx.fillRect(0, Math.floor(h * 0.5) - 1, w, 2);

          const px = ctx.getImageData(0, 0, w, h).data;
          const hPhoto = new Float32Array(nw * nh);
          const rPhoto = new Float32Array(nw * nh);
          for (let y = 0; y < nh; y++) {
            const srcRow = (y << 1) * w;
            const nRow = y * nw;
            for (let x = 0; x < nw; x++) {
              const p4 = (srcRow + (x << 1)) * 4;
              const lum = (px[p4] * 0.299 + px[p4 + 1] * 0.587 + px[p4 + 2] * 0.114) / 255.0;
              const ni = nRow + x;
              hPhoto[ni] = lum;
              rPhoto[ni] = 0.78 + (1.0 - lum) * 0.22;
            }
          }
          const nCtx = bundle.cNorm.getContext("2d");
          const nImg = nCtx.createImageData(nw, nh);
          const nd = nImg.data;
          for (let y = 0; y < nh; y++) {
            const ym = (y - 1 + nh) % nh;
            const yp = (y + 1) % nh;
            const rCur = y * nw;
            const rPrev = ym * nw;
            const rNext = yp * nw;
            for (let x = 0; x < nw; x++) {
              const xm = (x - 1 + nw) % nw;
              const xp = (x + 1) % nw;
              const gx = (hPhoto[rCur + xp] - hPhoto[rCur + xm]) * 1.45;
              const gy = (hPhoto[rNext + x] - hPhoto[rPrev + x]) * 1.45;
              const inv = 1.0 / Math.sqrt(gx * gx + gy * gy + 1.0);
              const idx = (rCur + x) * 4;
              nd[idx] = Math.max(0, Math.min(255, ((-gx * inv * 0.5 + 0.5) * 255 + 0.5) | 0));
              nd[idx + 1] = Math.max(0, Math.min(255, ((-gy * inv * 0.5 + 0.5) * 255 + 0.5) | 0));
              nd[idx + 2] = Math.max(0, Math.min(255, ((inv * 0.5 + 0.5) * 255 + 0.5) | 0));
              nd[idx + 3] = 255;
            }
          }
          nCtx.putImageData(nImg, 0, 0);
          const rCtx = bundle.cRough.getContext("2d");
          const rImg = rCtx.createImageData(nw, nh);
          const rd = rImg.data;
          for (let i = 0; i < nw * nh; i++) {
            const rv = Math.max(0, Math.min(255, (rPhoto[i] * 255 + 0.5) | 0));
            const idx = i * 4;
            rd[idx] = rd[idx + 1] = rd[idx + 2] = rv;
            rd[idx + 3] = 255;
          }
          rCtx.putImageData(rImg, 0, 0);
          bundle.upgraded = true;
          if (mounted) {
            map.needsUpdate = true;
            normalMap.needsUpdate = true;
            roughnessMap.needsUpdate = true;
          }
        };
        plateImg.src = "assets/act2_plates/walnut_boardroom_table.webp";
      }
      return { map: map, normalMap: normalMap, roughnessMap: roughnessMap };
    }

    function makeBrushedMetalPBRMaps() {
      const sz = 256;
      const c = document.createElement("canvas");
      c.width = sz;
      c.height = sz;
      const ctx = c.getContext("2d");
      const heightArr = new Float32Array(sz * sz);
      const roughArr = new Float32Array(sz * sz);

      let seed = 41983;
      function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }

      ctx.fillStyle = "#262d38";
      ctx.fillRect(0, 0, sz, sz);
      for (let x = 0; x < sz; x++) {
        const streak = (rnd() - 0.5) * 0.55 + Math.sin(x * 0.9) * 0.25;
        const v = Math.max(24, Math.min(72, Math.round(40 + streak * 18)));
        ctx.fillStyle = "rgb(" + v + "," + (v + 5) + "," + (v + 12) + ")";
        ctx.fillRect(x, 0, 1, sz);
        for (let y = 0; y < sz; y++) {
          const micro = (rnd() - 0.5) * 0.14;
          heightArr[y * sz + x] = streak * 0.75 + micro;
          roughArr[y * sz + x] = 0.26 + Math.abs(streak) * 0.16 + micro * 0.08;
        }
      }
      const map = trackTex(new THREE.CanvasTexture(c));
      map.colorSpace = THREE.SRGBColorSpace;
      map.wrapS = map.wrapT = THREE.RepeatWrapping;
      map.repeat.set(2, 6);
      map.anisotropy = maxAniso;
      map.minFilter = THREE.LinearMipmapLinearFilter;
      const normalMap = buildNormalTexFromHeight(heightArr, sz, sz, 1.0, 2, 6);
      const roughnessMap = buildRoughTexFromArray(roughArr, sz, sz, 2, 6);

      // Upgrade curtain-wall mullions & architectural steel in-place from real brushed steel photographic plate!
      if (typeof Image !== "undefined") {
        const sImg = new Image();
        sImg.onload = function () {
          if (!mounted) return;
          ctx.drawImage(sImg, 0, 0, sz, sz);
          ctx.fillStyle = "rgba(18, 22, 30, 0.62)";
          ctx.fillRect(0, 0, sz, sz);
          map.needsUpdate = true;
        };
        sImg.src = "assets/act2_plates/cnc_brushed_steel.webp";
      }
      return { map: map, normalMap: normalMap, roughnessMap: roughnessMap };
    }

    function makeLeatherPBRMaps() {
      const sz = 256;
      const c = document.createElement("canvas");
      c.width = sz;
      c.height = sz;
      const ctx = c.getContext("2d");
      const img = ctx.createImageData(sz, sz);
      const d = img.data;
      const heightArr = new Float32Array(sz * sz);
      const roughArr = new Float32Array(sz * sz);

      let seed = 66109;
      function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }

      // Rich dark-espresso full-aniline leather with organic multi-scale pebble grain (ZERO periodic grid mesh!)
      const grid1 = new Float32Array(32 * 32);
      const grid2 = new Float32Array(64 * 64);
      for (let i = 0; i < grid1.length; i++) grid1[i] = rnd();
      for (let i = 0; i < grid2.length; i++) grid2[i] = rnd();
      function sampleNoise(gArr, gSz, u, v) {
        const gx = u * gSz;
        const gy = v * gSz;
        const x0 = Math.floor(gx) & (gSz - 1);
        const y0 = Math.floor(gy) & (gSz - 1);
        const x1 = (x0 + 1) & (gSz - 1);
        const y1 = (y0 + 1) & (gSz - 1);
        const fx = gx - Math.floor(gx);
        const fy = gy - Math.floor(gy);
        const sx = fx * fx * (3 - 2 * fx);
        const sy = fy * fy * (3 - 2 * fy);
        const a = gArr[y0 * gSz + x0] * (1 - sx) + gArr[y0 * gSz + x1] * sx;
        const b = gArr[y1 * gSz + x0] * (1 - sx) + gArr[y1 * gSz + x1] * sx;
        return a * (1 - sy) + b * sy;
      }
      for (let y = 0; y < sz; y++) {
        const ny = y / sz;
        for (let x = 0; x < sz; x++) {
          const nx = x / sz;
          const nCoarse = sampleNoise(grid1, 32, nx, ny);
          const nFine = sampleNoise(grid2, 64, nx, ny);
          const pebble = nCoarse * 0.62 + nFine * 0.38;
          heightArr[y * sz + x] = pebble;
          // Subtle matte-satin dark-espresso leather roughness (0.48..0.66)
          roughArr[y * sz + x] = 0.48 + (1.0 - pebble) * 0.18;
          const baseV = Math.max(16, Math.min(44, Math.round(22 + pebble * 18)));
          const idx = (y * sz + x) * 4;
          d[idx] = Math.round(baseV * 1.18);
          d[idx + 1] = Math.round(baseV * 0.86);
          d[idx + 2] = Math.round(baseV * 0.70);
          d[idx + 3] = 255;
        }
      }
      ctx.putImageData(img, 0, 0);
      const map = trackTex(new THREE.CanvasTexture(c));
      map.colorSpace = THREE.SRGBColorSpace;
      map.wrapS = map.wrapT = THREE.RepeatWrapping;
      map.repeat.set(2, 2);
      const normalMap = buildNormalTexFromHeight(heightArr, sz, sz, 1.05, 2, 2);
      const roughnessMap = buildRoughTexFromArray(roughArr, sz, sz, 2, 2);
      return { map: map, normalMap: normalMap, roughnessMap: roughnessMap };
    }

    function makeOakFloorPBRMaps() {
      const sz = 512;
      const nw = 256;
      const nh = 256;
      const PERF = getPerfApi();
      const buildBundle = function () {
        const c = document.createElement("canvas");
        c.width = sz;
        c.height = sz;
        const ctx = c.getContext("2d");
        ctx.fillStyle = "#3a2719";
        ctx.fillRect(0, 0, sz, sz);

        const heightArr = new Float32Array(nw * nh);
        const roughArr = new Float32Array(nw * nh);
        roughArr.fill(0.42);

        let seed = 33917;
        function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }

        const rows = 6;
        const rowH = sz / rows;
        for (let r = 0; r < rows; r++) {
          const y0 = r * rowH;
          const shift = (r % 2) * 180;
          const plankRough = 0.62 + rnd() * 0.14;
          for (let seg = -1; seg < 3; seg++) {
            const x0 = seg * 256 + shift;
            const shade = 38 + Math.floor(rnd() * 14);
            ctx.fillStyle = "rgb(" + (shade + 18) + "," + (shade + 4) + "," + Math.max(12, shade - 8) + ")";
            ctx.fillRect(x0, y0, 256, rowH);
            for (let g = 0; g < 10; g++) {
              ctx.strokeStyle = "rgba(22,12,6,0.16)";
              ctx.lineWidth = 1.2;
              ctx.beginPath();
              const gy = y0 + (g + 0.5) * (rowH / 10);
              ctx.moveTo(x0, gy);
              ctx.lineTo(x0 + 256, gy + (rnd() - 0.5) * 2.5);
              ctx.stroke();
            }
            ctx.strokeStyle = "rgba(16,10,6,0.28)";
            ctx.lineWidth = 1.4;
            ctx.strokeRect(x0, y0, 256, rowH);
          }
          const ny0 = Math.floor(y0 * 0.5);
          const ny1 = Math.floor((y0 + rowH) * 0.5);
          for (let ny = ny0; ny < ny1; ny++) {
            const isSeam = (ny === ny0 || ny === ny1 - 1);
            const sinNy = Math.sin(ny * 0.7 + r) * 1.8;
            const nRow = ny * nw;
            for (let nx = 0; nx < nw; nx++) {
              const grain = Math.sin(nx * 0.14 + sinNy) * 0.12;
              heightArr[nRow + nx] = isSeam ? -0.22 : grain;
              roughArr[nRow + nx] = isSeam ? 0.82 : (plankRough + grain * 0.05);
            }
          }
        }
        return {
          cCol: c,
          cNorm: buildNormalCanvasFromHeight(heightArr, nw, nh, 0.55),
          cRough: buildRoughCanvasFromArray(roughArr, nw, nh)
        };
      };
      const bundle = PERF && PERF.sharedAssetCache
        ? PERF.sharedAssetCache.cacheCpuAsset("boardroom_oak_pbr_v1", buildBundle)
        : buildBundle();
      return {
        map: wrapCachedCanvasTex(bundle.cCol, true, 3.5, 3),
        normalMap: wrapCachedCanvasTex(bundle.cNorm, false, 3.5, 3),
        roughnessMap: wrapCachedCanvasTex(bundle.cRough, false, 3.5, 3)
      };
    }

    function makeDetroitSunsetSkyTexture() {
      const PERF = getPerfApi();
      const buildBundle = function () {
        const c = document.createElement("canvas");
        c.width = 1280;
        c.height = 720;
        const ctx = c.getContext("2d");

        const sky = ctx.createLinearGradient(0, 0, 0, 720);
        sky.addColorStop(0.00, "#7f8fa4");
        sky.addColorStop(0.42, "#aebbc9");
        sky.addColorStop(0.72, "#d0d6dc");
        sky.addColorStop(1.00, "#5e6a78");
        ctx.fillStyle = sky;
        ctx.fillRect(0, 0, 1280, 720);
        return { canvas: c, upgraded: false };
      };
      const bundle = PERF && PERF.sharedAssetCache
        ? PERF.sharedAssetCache.cacheCpuAsset("boardroom_detroit_sky_v1", buildBundle)
        : buildBundle();

      const tex = wrapCachedCanvasTex(bundle.canvas, true, null, null);
      if (typeof Image !== "undefined" && !bundle.upgraded) {
        const ctx = bundle.canvas.getContext("2d");
        const skyImg = new Image();
        skyImg.onload = function () {
          ctx.drawImage(skyImg, 0, 0, 1280, 720);
          bundle.upgraded = true;
          if (mounted) tex.needsUpdate = true;
        };
        skyImg.src = "assets/act2_plates/detroit_skyline_backdrop.webp";
      }
      return tex;
    }

    function makeConcreteColumnPBRMaps() {
      const sz = 256;
      const PERF = getPerfApi();
      const buildBundle = function () {
        const c = document.createElement("canvas");
        c.width = sz;
        c.height = sz;
        const ctx = c.getContext("2d");
        const img = ctx.createImageData(sz, sz);
        const d = img.data;
        for (let i = 0; i < sz * sz * 4; i += 4) {
          d[i] = 90; d[i + 1] = 95; d[i + 2] = 102; d[i + 3] = 255;
        }
        const heightArr = new Float32Array(sz * sz);
        let seed = 88241;
        function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }
        for (let i = 0; i < 6000; i++) {
          const x = (rnd() * sz) | 0;
          const y = (rnd() * sz) | 0;
          const rv = rnd();
          const v = (74 + rv * 36) | 0;
          for (let dy = 0; dy < 2; dy++) {
            const yy = y + dy;
            if (yy >= sz) continue;
            const row = yy * sz;
            for (let dx = 0; dx < 3; dx++) {
              const xx = x + dx;
              if (xx >= sz) continue;
              const p4 = (row + xx) * 4;
              d[p4] = v; d[p4 + 1] = v + 2; d[p4 + 2] = v + 4;
            }
          }
          heightArr[y * sz + x] = (rv - 0.5) * 0.45;
        }
        ctx.putImageData(img, 0, 0);
        return {
          cCol: c,
          cNorm: buildNormalCanvasFromHeight(heightArr, sz, sz, 1.3),
          upgraded: false
        };
      };
      const bundle = PERF && PERF.sharedAssetCache
        ? PERF.sharedAssetCache.cacheCpuAsset("boardroom_column_pbr_v1", buildBundle)
        : buildBundle();
      const map = wrapCachedCanvasTex(bundle.cCol, true, 1, 3);
      const normalMap = wrapCachedCanvasTex(bundle.cNorm, false, 1, 3);
      if (typeof Image !== "undefined" && !bundle.upgraded) {
        const ctx = bundle.cCol.getContext("2d");
        const cImg = new Image();
        cImg.onload = function () {
          ctx.drawImage(cImg, 0, 0, sz, sz);
          ctx.fillStyle = "rgba(42, 46, 52, 0.36)";
          ctx.fillRect(0, 0, sz, sz);
          bundle.upgraded = true;
          if (mounted) map.needsUpdate = true;
        };
        cImg.src = "assets/act2_plates/cinderblock_garage_wall.webp";
      }
      return { map: map, normalMap: normalMap };
    }

    function makeCeilingTilePBRMaps() {
      const sz = 256;
      const PERF = getPerfApi();
      const buildBundle = function () {
        const c = document.createElement("canvas");
        c.width = sz;
        c.height = sz;
        const ctx = c.getContext("2d");
        const img = ctx.createImageData(sz, sz);
        const d = img.data;
        for (let i = 0; i < sz * sz * 4; i += 4) {
          d[i] = 52; d[i + 1] = 58; d[i + 2] = 68; d[i + 3] = 255;
        }
        const heightArr = new Float32Array(sz * sz);
        let seed = 95321;
        function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }
        for (let i = 0; i < 4200; i++) {
          const x = (rnd() * sz) | 0;
          const y = (rnd() * sz) | 0;
          const rv = rnd();
          const isPin = rv < 0.16;
          const v = isPin ? ((28 + rv * 40) | 0) : ((46 + rv * 18) | 0);
          const szDot = isPin ? 2 : 1;
          for (let dy = 0; dy < szDot; dy++) {
            const yy = y + dy;
            if (yy >= sz) continue;
            const row = yy * sz;
            for (let dx = 0; dx < szDot; dx++) {
              const xx = x + dx;
              if (xx >= sz) continue;
              const p4 = (row + xx) * 4;
              d[p4] = v; d[p4 + 1] = v + 3; d[p4 + 2] = v + 7;
            }
          }
          heightArr[y * sz + x] = isPin ? -0.42 : (rv - 0.5) * 0.18;
        }
        ctx.putImageData(img, 0, 0);
        ctx.strokeStyle = "rgba(14,17,22,0.72)";
        ctx.lineWidth = 4;
        ctx.strokeRect(2, 2, sz - 4, sz - 4);
        return {
          cCol: c,
          cNorm: buildNormalCanvasFromHeight(heightArr, sz, sz, 0.72)
        };
      };
      const bundle = PERF && PERF.sharedAssetCache
        ? PERF.sharedAssetCache.cacheCpuAsset("boardroom_ceiling_pbr_v1", buildBundle)
        : buildBundle();
      return {
        map: wrapCachedCanvasTex(bundle.cCol, true, 11, 9),
        normalMap: wrapCachedCanvasTex(bundle.cNorm, false, 11, 9)
      };
    }

    // Dedicated NaN-proof Detroit Morning Golden-Hour Boardroom PMREM Environment
    function buildBoardroomPMREM() {
      const pmrem = new THREE.PMREMGenerator(renderer);
      const envScene = new THREE.Scene();
      const envGeos = [];
      const envMats = [];

      function addEnvBox(w, h, d, x, y, z, col) {
        const g = new THREE.BoxGeometry(w, h, d);
        const m = new THREE.MeshBasicMaterial({ color: col });
        envGeos.push(g);
        envMats.push(m);
        const mesh = new THREE.Mesh(g, m);
        mesh.position.set(x, y, z);
        envScene.add(mesh);
      }

      // Rich overcast Detroit morning daylight & warm walnut boardroom reflections
      addEnvBox(16, 0.2, 14, 0, -2.5, 0, 0x2c2017);
      addEnvBox(16, 0.2, 14, 0, 5.2, 0, 0x262e3a);
      // Crisp bright overcast Detroit skyline curtain wall (-Z): soft architectural daylight + river bounce
      addEnvBox(16, 2.8, 0.2, 0, 0.6, -6.5, 0xb8c6d4);
      addEnvBox(16, 3.2, 0.2, 0, 3.4, -6.5, 0xcad6e2);
      addEnvBox(6.0, 2.4, 0.2, 2.0, 1.5, -6.2, 0xe8eff6);
      // Overhead warm linear brass/frosted pendant strips + soft interior fill bounce
      addEnvBox(5.4, 0.20, 0.48, 0, 4.4, 0.0, 0xfff0d4);
      addEnvBox(3.4, 1.8, 0.2, -5.5, 1.8, -2.0, 0x8fb8d8);
      addEnvBox(0.2, 5.5, 14, 6.5, 1.5, 0, 0x383430);
      addEnvBox(16, 5.5, 0.2, 0, 1.5, 6.5, 0x2c333e);

      const target = pmrem.fromScene(envScene, 0.028);
      pmrem.dispose();
      for (let i = 0; i < envGeos.length; i++) envGeos[i].dispose();
      for (let i = 0; i < envMats.length; i++) envMats[i].dispose();
      return target;
    }

    // ===================== Giant 4K (2048x1024) Live Wall Pitch Screen =====================
    function ensurePitchScreenCanvas() {
      if (!pitchScreenCanvas) {
        pitchScreenCanvas = document.createElement("canvas");
        pitchScreenCanvas.width = 2048;
        pitchScreenCanvas.height = 1024;
        pitchScreenCtx = pitchScreenCanvas.getContext("2d");
        pitchScreenTex = trackTex(new THREE.CanvasTexture(pitchScreenCanvas));
        pitchScreenTex.colorSpace = THREE.SRGBColorSpace;
        pitchScreenTex.anisotropy = maxAniso;
        pitchScreenTex.minFilter = THREE.LinearMipmapLinearFilter;
      }
    }

    function drawRoundedRect(ctx, x, y, w, h, r) {
      ctx.beginPath();
      ctx.moveTo(x + r, y);
      ctx.lineTo(x + w - r, y);
      ctx.quadraticCurveTo(x + w, y, x + w, y + r);
      ctx.lineTo(x + w, y + h - r);
      ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
      ctx.lineTo(x + r, y + h);
      ctx.quadraticCurveTo(x, y + h, x, y + h - r);
      ctx.lineTo(x, y + r);
      ctx.quadraticCurveTo(x, y, x + r, y);
      ctx.closePath();
    }

    function updatePitchScreenCanvas(state) {
      ensurePitchScreenCanvas();
      if (!pitchScreenCtx || !ACT2 || !state) return;
      const ctx = pitchScreenCtx;
      const s = ACT2.ensureAct2State(state);
      const m = ACT2.buildPitchMetrics(s);
      const sess = s.act2.pitchSession;

      // Deep dark-steel executive slide background
      const bg = ctx.createLinearGradient(0, 0, 2048, 1024);
      bg.addColorStop(0, "#0b111b");
      bg.addColorStop(0.55, "#101826");
      bg.addColorStop(1, "#0d1420");
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, 2048, 1024);

      // Subtle architectural grid lines
      ctx.strokeStyle = "rgba(159, 176, 194, 0.06)";
      ctx.lineWidth = 2;
      for (let gx = 64; gx < 2048; gx += 128) {
        ctx.beginPath(); ctx.moveTo(gx, 0); ctx.lineTo(gx, 1024); ctx.stroke();
      }
      for (let gy = 64; gy < 1024; gy += 128) {
        ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(2048, gy); ctx.stroke();
      }

      // Top Brand Header Bar
      ctx.fillStyle = "#080d15";
      ctx.fillRect(0, 0, 2048, 148);
      ctx.fillStyle = "#e09f3e";
      ctx.fillRect(0, 144, 2048, 4);

      ctx.fillStyle = "#e09f3e";
      ctx.font = "700 28px 'Segoe UI', Arial, sans-serif";
      ctx.textAlign = "left";
      ctx.fillText("EPIPHANY PRECISION HARDWARE  |  DETROIT, MI", 64, 52);

      ctx.fillStyle = "#f4f7fb";
      ctx.font = "800 54px 'Segoe UI', Arial, sans-serif";
      ctx.fillText("THERMOLOCK-82  |  SERIES SEED", 64, 114);

      // Right status badge on slide header
      let badgeLabel = "LIVE AUDITED LEDGER  |  READINESS " + m.readinessScore + "/100";
      let badgeFill = "rgba(224,159,62,0.18)";
      let badgeStroke = "#e09f3e";
      let badgeText = "#f7c774";
      if (sess) {
        if (sess.status === "term_sheet" || sess.status === "closed") {
          badgeLabel = (sess.status === "closed" ? "WIRE CONFIRMED" : "TERM SHEET ISSUED") + "  |  CONVICTION " + sess.conviction + "/100";
          badgeFill = "rgba(56,201,138,0.22)";
          badgeStroke = "#38c98a";
          badgeText = "#88f0be";
        } else if (sess.status === "passed" || sess.status === "walked") {
          badgeLabel = sess.investorName.toUpperCase() + "  |  DEAL OFF (" + sess.conviction + "/100)";
          badgeFill = "rgba(217,83,79,0.22)";
          badgeStroke = "#e06c68";
          badgeText = "#ffb5b2";
        } else {
          badgeLabel = sess.investorName.toUpperCase() + "  |  CONVICTION " + sess.conviction + "/100";
          if (sess.conviction >= 65) {
            badgeFill = "rgba(56,201,138,0.20)";
            badgeStroke = "#38c98a";
            badgeText = "#88f0be";
          }
        }
      }
      drawRoundedRect(ctx, 1160, 42, 824, 68, 16);
      ctx.fillStyle = badgeFill;
      ctx.fill();
      ctx.strokeStyle = badgeStroke;
      ctx.lineWidth = 3;
      ctx.stroke();
      ctx.fillStyle = badgeText;
      ctx.font = "700 28px 'Segoe UI', Arial, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(badgeLabel, 1572, 86);
      ctx.textAlign = "left";

      // 6 Executive Metric Cards (3 columns x 2 rows)
      const cards = [
        {
          eyebrow: "ASP vs COGS",
          value: "$" + m.aspUsd + " / $" + Math.round(m.manualCogsUsd),
          sub: "BOM $" + m.bomUnitCostUsd + " + Labor $" + m.directLaborUnitUsd + "  |  CNC Scale: $" + m.projectedCncCogsUsd,
          accent: "#e09f3e",
          ratio: Math.max(0.15, Math.min(1, (m.aspUsd - m.manualCogsUsd) / Math.max(1, m.aspUsd)))
        },
        {
          eyebrow: "GROSS MARGIN %",
          value: m.grossMarginPct.toFixed(1) + "%",
          sub: "Contribution +$" + m.contributionMarginUsd.toFixed(0) + "/u  |  Scale GM: " + m.scaleGrossMarginPct.toFixed(1) + "%",
          accent: m.grossMarginPct >= 40 ? "#38c98a" : "#e09f3e",
          ratio: Math.max(0.08, Math.min(1, m.grossMarginPct / 100))
        },
        {
          eyebrow: "FIRST PASS YIELD (FPY %)",
          value: m.fpyPct.toFixed(1) + "%",
          sub: "Cpk " + m.cpk.toFixed(2) + "  |  " + m.ppmDefectRate.toLocaleString() + " PPM  |  Dyno: " + (m.dynoVerified ? "VERIFIED 82C" : "PENDING"),
          accent: m.fpyPct >= 95 ? "#38c98a" : "#57bce8",
          ratio: Math.max(0.05, Math.min(1, m.fpyPct / 100))
        },
        {
          eyebrow: "MERIDIAN AUTO BACKLOG",
          value: m.unitsShipped + " Shipped | " + m.backlogUnits + " Due",
          sub: "Backlog Value " + fmtMoney(m.backlogValueUsd) + "  |  Run Rate: " + fmtMoney(m.annualizedRunRateUsd) + "/yr",
          accent: "#57bce8",
          ratio: Math.max(0.10, Math.min(1, (m.unitsShipped + m.backlogUnits) / 24))
        },
        {
          eyebrow: "CASH & RUNWAY",
          value: m.runwayDays >= 999 ? "STABLE" : (m.runwayDays + " DAYS"),
          sub: "Cash " + fmtMoney(m.cashOnHandUsd) + "  |  Net-30 AR " + fmtMoney(m.pendingArUsd) + "  |  Burn $" + Math.round(m.dailyBurnUsd) + "/d",
          accent: m.runwayDays >= 15 ? "#38c98a" : "#e09f3e",
          ratio: Math.max(0.12, Math.min(1, Math.min(m.runwayDays, 60) / 60))
        },
        {
          eyebrow: "PRE-MONEY VALUATION",
          value: fmtMoney(m.preMoneyMidUsd),
          sub: "Band " + fmtMoney(m.preMoneyLowUsd) + " to " + fmtMoney(m.preMoneyHighUsd) + "  |  Founder: " + m.capTable.founderPct.toFixed(1) + "%",
          accent: "#f7c774",
          ratio: Math.max(0.15, Math.min(1, m.readinessScore / 100))
        }
      ];

      const colW = 610;
      const rowH = 345;
      const gapX = 44;
      const gapY = 38;
      const startX = 64;
      const startY = 192;

      for (let i = 0; i < cards.length; i++) {
        const card = cards[i];
        const col = i % 3;
        const row = Math.floor(i / 3);
        const x = startX + col * (colW + gapX);
        const y = startY + row * (rowH + gapY);

        drawRoundedRect(ctx, x, y, colW, rowH, 22);
        ctx.fillStyle = "rgba(18, 28, 42, 0.92)";
        ctx.fill();
        ctx.strokeStyle = "rgba(255, 255, 255, 0.14)";
        ctx.lineWidth = 2.5;
        ctx.stroke();

        // Subtle top accent bar inside card
        ctx.fillStyle = card.accent;
        drawRoundedRect(ctx, x + 28, y + 26, 96, 8, 4);
        ctx.fill();

        ctx.fillStyle = "#9fb0c2";
        ctx.font = "700 26px 'Segoe UI', Arial, sans-serif";
        ctx.fillText(card.eyebrow, x + 28, y + 84);

        ctx.fillStyle = "#f4f7fb";
        ctx.font = "800 58px 'Segoe UI', Arial, sans-serif";
        ctx.fillText(card.value, x + 28, y + 172);

        // Clean horizontal progress/scale bar
        drawRoundedRect(ctx, x + 28, y + 216, colW - 56, 20, 10);
        ctx.fillStyle = "rgba(255,255,255,0.08)";
        ctx.fill();
        drawRoundedRect(ctx, x + 28, y + 216, Math.max(24, (colW - 56) * card.ratio), 20, 10);
        ctx.fillStyle = card.accent;
        ctx.fill();

        ctx.fillStyle = "#b8c7d6";
        ctx.font = "600 24px 'Segoe UI', Arial, sans-serif";
        ctx.fillText(card.sub, x + 28, y + 292);
      }

      // Bottom Footer Telemetry Line
      ctx.fillStyle = "#080d15";
      ctx.fillRect(0, 944, 2048, 80);
      ctx.fillStyle = "#8aa0b8";
      ctx.font = "600 26px 'Segoe UI', Arial, sans-serif";
      ctx.fillText("USE OF FUNDS: 2,500 SQ FT DETROIT FLEX BAY + 3-AXIS HAAS VF-2 CNC + THERMAL QC BENCH", 64, 994);
      ctx.textAlign = "right";
      ctx.fillStyle = "#38c98a";
      ctx.fillText("CONFIDENTIAL INVESTOR PRESENTATION", 1984, 994);
      ctx.textAlign = "left";

      pitchScreenTex.needsUpdate = true;
    }

    // ===================== Build 18th-Floor Detroit Glass Boardroom =====================
    function buildEnvironment() {
      const walnutPbr = makeWalnutPBRMaps();
      const oakPbr = makeOakFloorPBRMaps();
      const metalPbr = makeBrushedMetalPBRMaps();
      const leatherPbr = makeLeatherPBRMaps();
      const concretePbr = makeConcreteColumnPBRMaps();
      const ceilingPbr = makeCeilingTilePBRMaps();
      const skyTex = makeDetroitSunsetSkyTexture();
      const contactAoTex = makeContactAoTexture();
      const contactAoMat = trackMat(new THREE.MeshBasicMaterial({
        map: contactAoTex,
        transparent: true,
        opacity: 0.78,
        depthWrite: false
      }));
      // High-contrast tight tabletop Contact-AO (occludes glossy walnut specular directly under wrists, mugs, notebooks, gears & plinth!)
      const tightAoCanvas = document.createElement("canvas");
      tightAoCanvas.width = 128;
      tightAoCanvas.height = 128;
      const tightAoCtx = tightAoCanvas.getContext("2d");
      const tightAoGrad = tightAoCtx.createRadialGradient(64, 64, 4, 64, 64, 60);
      tightAoGrad.addColorStop(0.00, "rgba(3,2,2,0.92)");
      tightAoGrad.addColorStop(0.38, "rgba(4,3,2,0.74)");
      tightAoGrad.addColorStop(0.70, "rgba(5,4,3,0.28)");
      tightAoGrad.addColorStop(1.00, "rgba(5,4,3,0.00)");
      tightAoCtx.fillStyle = tightAoGrad;
      tightAoCtx.fillRect(0, 0, 128, 128);
      const tightContactAoTex = trackTex(new THREE.CanvasTexture(tightAoCanvas));
      tightContactAoTex.colorSpace = THREE.SRGBColorSpace;
      const tableContactAoMat = trackMat(new THREE.MeshBasicMaterial({
        map: tightContactAoTex,
        transparent: true,
        opacity: 0.90,
        depthWrite: false,
        polygonOffset: true,
        polygonOffsetFactor: -2,
        polygonOffsetUnits: -2
      }));
      const aoPlaneGeo = trackGeo(new THREE.PlaneGeometry(1, 1));
      boardroomAoPlaneGeo = aoPlaneGeo;
      boardroomTableAoMat = tableContactAoMat;
      boardroomFloorAoMat = contactAoMat;
      function addContactAo(x, y, z, w, d) {
        const m = new THREE.Mesh(aoPlaneGeo, contactAoMat);
        m.rotation.x = -Math.PI * 0.5;
        m.position.set(x, y, z);
        m.scale.set(w, d, 1);
        scene.add(m);
      }
      function addTableContactAo(x, y, z, w, d, rotY) {
        const m = new THREE.Mesh(aoPlaneGeo, tableContactAoMat);
        m.rotation.x = -Math.PI * 0.5;
        if (rotY) m.rotation.z = rotY;
        m.position.set(x, y, z);
        m.scale.set(w, d, 1);
        scene.add(m);
      }

      // 1. Dark Oak Hardwood Plank Floor with Satin-Matte PBR Maps (zero grazing-angle seam striping!)
      const floorGeo = trackGeo(new THREE.PlaneGeometry(13.0, 10.5));
      const floorMat = trackMat(new THREE.MeshStandardMaterial({
        map: oakPbr.map,
        normalMap: oakPbr.normalMap,
        normalScale: new THREE.Vector2(0.22, 0.22),
        roughnessMap: oakPbr.roughnessMap,
        roughness: 1.0,
        metalness: 0.02,
        envMapIntensity: 0.36
      }));
      const floor = new THREE.Mesh(floorGeo, floorMat);
      floor.rotation.x = -Math.PI / 2;
      floor.receiveShadow = true;
      scene.add(floor);

      // Subtle low-pile dark charcoal architectural rug under the walnut conference table (polygonOffset prevents floor z-fighting!)
      const rugGeo = trackGeo(new THREE.BoxGeometry(5.1, 0.016, 3.0));
      const rugMat = trackMat(new THREE.MeshStandardMaterial({
        color: 0x161920,
        roughness: 0.96,
        metalness: 0.0,
        envMapIntensity: 0.12,
        polygonOffset: true,
        polygonOffsetFactor: -1,
        polygonOffsetUnits: -1
      }));
      const rug = new THREE.Mesh(rugGeo, rugMat);
      rug.position.set(0.0, 0.008, -0.22);
      rug.castShadow = false;
      rug.receiveShadow = true;
      scene.add(rug);

      // 2. Architectural Matte Charcoal Walls, Acoustic Mineral-Fiber Ceiling Grid, Bronze Mullions & Walnut Acoustic Slats
      const wallMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x1b212b, roughness: 0.86, metalness: 0.05 }));
      const acousticFeltMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x0f1319, roughness: 0.96, metalness: 0.0, envMapIntensity: 0.12 }));
      const ceilMat = trackMat(new THREE.MeshStandardMaterial({
        map: ceilingPbr.map,
        normalMap: ceilingPbr.normalMap,
        normalScale: new THREE.Vector2(0.45, 0.45),
        color: 0xbac2cc,
        roughness: 0.90,
        metalness: 0.02,
        envMapIntensity: 0.24
      }));
      const tbarAlumMat = trackMat(new THREE.MeshStandardMaterial({
        color: 0x707882,
        normalMap: metalPbr.normalMap,
        normalScale: new THREE.Vector2(0.22, 0.22),
        roughness: 0.36,
        metalness: 0.82,
        envMapIntensity: 0.85
      }));
      const bronzeMullionMat = trackMat(new THREE.MeshStandardMaterial({
        color: 0x2a2521,
        normalMap: metalPbr.normalMap,
        normalScale: new THREE.Vector2(0.32, 0.32),
        roughness: 0.38,
        metalness: 0.80,
        envMapIntensity: 0.95
      }));
      const epdmGasketMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x121418, roughness: 0.88, metalness: 0.02 }));
      const brassMat = trackMat(new THREE.MeshStandardMaterial({
        color: 0xc99f58,
        normalMap: metalPbr.normalMap,
        normalScale: new THREE.Vector2(0.25, 0.25),
        roughness: 0.24,
        metalness: 0.90,
        envMapIntensity: 1.25
      }));
      const darkSteelMat = trackMat(new THREE.MeshStandardMaterial({
        map: metalPbr.map,
        normalMap: metalPbr.normalMap,
        normalScale: new THREE.Vector2(0.55, 0.55),
        roughnessMap: metalPbr.roughnessMap,
        roughness: 1.0,
        metalness: 0.86,
        envMapIntensity: 1.15
      }));
      const slatWalnutMat = trackMat(new THREE.MeshStandardMaterial({
        map: walnutPbr.map,
        normalMap: walnutPbr.normalMap,
        normalScale: new THREE.Vector2(0.45, 0.45),
        roughness: 0.50,
        metalness: 0.02,
        envMapIntensity: 0.38
      }));

      // Recessed acoustic mineral-fiber ceiling tile plane (y = 3.55) + Aluminum T-bar grid rails
      const ceil = new THREE.Mesh(trackGeo(new THREE.PlaneGeometry(13.0, 10.5)), ceilMat);
      ceil.rotation.x = Math.PI / 2;
      ceil.position.set(0, 3.55, 0);
      scene.add(ceil);

      // Brushed aluminum T-bar acoustic ceiling rails (1.20m architectural module grid)
      const tbarXGeo = trackGeo(new THREE.BoxGeometry(11.0, 0.026, 0.032));
      for (let tz = -3.4; tz <= 3.9; tz += 1.2) {
        const rail = new THREE.Mesh(tbarXGeo, tbarAlumMat);
        rail.position.set(0.0, 3.537, tz);
        scene.add(rail);
      }
      const tbarZGeo = trackGeo(new THREE.BoxGeometry(0.032, 0.026, 8.2));
      for (let tx = -4.8; tx <= 4.9; tx += 1.2) {
        const rail = new THREE.Mesh(tbarZGeo, tbarAlumMat);
        rail.position.set(tx, 3.537, 0.25);
        scene.add(rail);
      }

      // Recessed Linear LED Architectural Troffer Housings (calibrated emissive strictly below bloom threshold -> zero ceiling halos!)
      const trofferDiffMat = trackMat(new THREE.MeshStandardMaterial({
        name: "boardroom_ceiling_troffer",
        color: 0xded9cf,
        emissive: 0xffe8c2,
        emissiveIntensity: 0.54,
        roughness: 0.44,
        metalness: 0.0
      }));
      const trofferFrameGeo = trackGeo(new THREE.BoxGeometry(1.16, 0.044, 0.20));
      const trofferBaffleGeo = trackGeo(new THREE.BoxGeometry(1.08, 0.018, 0.14));
      const trofferDiffGeo = trackGeo(new THREE.BoxGeometry(1.04, 0.010, 0.11));
      const trofferCoords = [
        [-2.4, -2.5], [0.0, -2.5], [2.4, -2.5],
        [-2.4, -0.7], [0.0, -0.7], [2.4, -0.7]
      ];
      for (let ti = 0; ti < trofferCoords.length; ti++) {
        const trX = trofferCoords[ti][0];
        const trZ = trofferCoords[ti][1];
        const housing = new THREE.Mesh(trofferFrameGeo, bronzeMullionMat);
        housing.position.set(trX, 3.532, trZ);
        scene.add(housing);
        const baffle = new THREE.Mesh(trofferBaffleGeo, tbarAlumMat);
        baffle.position.set(trX, 3.516, trZ);
        scene.add(baffle);
        const lDiff = new THREE.Mesh(trofferDiffGeo, trofferDiffMat);
        lDiff.position.set(trX, 3.511, trZ);
        scene.add(lDiff);
      }

      // Right wall (+X) and Back wall (+Z behind camera)
      const rightWall = new THREE.Mesh(trackGeo(new THREE.PlaneGeometry(10.5, 3.6)), wallMat);
      rightWall.rotation.y = -Math.PI / 2;
      rightWall.position.set(5.4, 1.8, 0);
      scene.add(rightWall);

      const backWall = new THREE.Mesh(trackGeo(new THREE.PlaneGeometry(13.0, 3.6)), wallMat);
      backWall.rotation.y = Math.PI;
      backWall.position.set(0, 1.8, 4.4);
      scene.add(backWall);

      // Left architectural angled media wall backing the Giant 4K Pitch Screen
      const leftWall = new THREE.Mesh(trackGeo(new THREE.PlaneGeometry(10.5, 3.6)), wallMat);
      leftWall.rotation.y = Math.PI / 2;
      leftWall.position.set(-5.2, 1.8, 0);
      scene.add(leftWall);

      // Walnut Slatted Acoustic Wall Paneling with Dark Felt Shadow Gaps on Left & Right Walls
      const feltLeft = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.018, 3.44, 6.8)), acousticFeltMat);
      feltLeft.position.set(-5.18, 1.82, 0.0);
      scene.add(feltLeft);
      const feltRight = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.018, 3.44, 6.8)), acousticFeltMat);
      feltRight.position.set(5.38, 1.82, 0.0);
      scene.add(feltRight);
      const slatGeo = trackGeo(new THREE.BoxGeometry(0.038, 3.42, 0.046));
      for (let i = 0; i < 36; i++) {
        const sz = -3.15 + i * 0.18;
        const slL = new THREE.Mesh(slatGeo, slatWalnutMat);
        slL.position.set(-5.145, 1.82, sz);
        scene.add(slL);
        const slR = new THREE.Mesh(slatGeo, slatWalnutMat);
        slR.position.set(5.345, 1.82, sz);
        scene.add(slR);
      }

      // Authentic Architectural Baseboard Molding with Shadow Reveal along Side & Back Walls
      const baseLeft = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.032, 0.11, 8.6)), bronzeMullionMat);
      baseLeft.position.set(-5.16, 0.055, 0.35);
      scene.add(baseLeft);
      const baseLeftTrim = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.036, 0.010, 8.6)), brassMat);
      baseLeftTrim.position.set(-5.158, 0.114, 0.35);
      scene.add(baseLeftTrim);
      const baseRight = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.032, 0.11, 8.6)), bronzeMullionMat);
      baseRight.position.set(5.36, 0.055, 0.35);
      scene.add(baseRight);
      const baseRightTrim = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.036, 0.010, 8.6)), brassMat);
      baseRightTrim.position.set(5.358, 0.114, 0.35);
      scene.add(baseRightTrim);
      const baseBack = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(10.8, 0.11, 0.032)), bronzeMullionMat);
      baseBack.position.set(0.1, 0.055, 4.38);
      scene.add(baseBack);

      // 3. Sleek Architectural Suspended Linear Bronze & Brass Pendant Fixture over Walnut Table (zero ceiling blowout!)
      const pendGlowMat = trackMat(new THREE.MeshStandardMaterial({
        name: "boardroom_pendant_diffuser",
        color: 0xe8d8be,
        emissive: 0xffdfad,
        emissiveIntensity: 0.68,
        roughness: 0.42,
        metalness: 0.0
      }));
      const pendY = 2.94;
      const pendZ = -0.18;
      const pendBar = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.96, 0.044, 0.072)), bronzeMullionMat);
      pendBar.position.set(0.0, pendY, pendZ);
      scene.add(pendBar);
      const pendBrass = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.98, 0.012, 0.076)), brassMat);
      pendBrass.position.set(0.0, pendY + 0.024, pendZ);
      scene.add(pendBrass);
      const pendDiff = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.84, 0.012, 0.044)), pendGlowMat);
      pendDiff.position.set(0.0, pendY - 0.022, pendZ);
      scene.add(pendDiff);
      for (let sx = -1.24; sx <= 1.25; sx += 2.48) {
        const cable = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.004, 0.004, 0.58, 8)), tbarAlumMat);
        cable.position.set(sx, pendY + 0.31, pendZ);
        scene.add(cable);
        const canopy = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.038, 0.038, 0.018, 16)), bronzeMullionMat);
        canopy.position.set(sx, 3.538, pendZ);
        scene.add(canopy);
      }

      // 4. Multi-Step Architectural Bronze-Aluminum Glass Curtain Wall (-Z) Overlooking Downtown Detroit
      // Subtle warm interior-facing anodized bronze reflection trim on stepped mullions
      const mullionWarmMat = trackMat(new THREE.MeshStandardMaterial({
        color: 0x3b3530,
        normalMap: metalPbr.normalMap,
        normalScale: new THREE.Vector2(0.28, 0.28),
        roughness: 0.34,
        metalness: 0.78,
        envMapIntensity: 1.05
      }));
      const mullionOuterGeo = trackGeo(new THREE.BoxGeometry(0.098, 3.58, 0.14));
      const mullionFinGeo = trackGeo(new THREE.BoxGeometry(0.056, 3.56, 0.18));
      const mullionInGeo = trackGeo(new THREE.BoxGeometry(0.064, 3.56, 0.022));
      const gasketVertGeo = trackGeo(new THREE.BoxGeometry(0.012, 3.56, 0.024));
      const mullionXs = [-4.6, -2.75, -0.92, 0.92, 2.75, 4.6];
      for (let i = 0; i < mullionXs.length; i++) {
        const mx = mullionXs[i];
        const mOuter = new THREE.Mesh(mullionOuterGeo, bronzeMullionMat);
        mOuter.position.set(mx, 1.78, -3.68);
        scene.add(mOuter);
        const mFin = new THREE.Mesh(mullionFinGeo, darkSteelMat);
        mFin.position.set(mx, 1.78, -3.57);
        scene.add(mFin);
        const warmFace = new THREE.Mesh(mullionInGeo, mullionWarmMat);
        warmFace.position.set(mx, 1.78, -3.478);
        scene.add(warmFace);
        // Dark EPDM rubber glazing gaskets framing both edges of each glass bay
        for (let gs = -1; gs <= 1; gs += 2) {
          const gk = new THREE.Mesh(gasketVertGeo, epdmGasketMat);
          gk.position.set(mx + gs * 0.052, 1.78, -3.655);
          scene.add(gk);
        }
      }
      // Upper intermediate horizontal transom rail (y = 2.86m) + heavy stepped head transom & motorized shade pocket (y = 3.44m)
      const midTransom = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(10.6, 0.072, 0.14)), bronzeMullionMat);
      midTransom.position.set(0, 2.86, -3.63);
      scene.add(midTransom);
      const midTransomCap = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(10.6, 0.048, 0.022)), mullionWarmMat);
      midTransomCap.position.set(0, 2.86, -3.555);
      scene.add(midTransomCap);
      const transom = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(10.8, 0.16, 0.22)), bronzeMullionMat);
      transom.position.set(0, 3.47, -3.62);
      scene.add(transom);
      const shadePocket = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(10.6, 0.032, 0.065)), epdmGasketMat);
      shadePocket.position.set(0, 3.385, -3.50);
      scene.add(shadePocket);

      // Stepped Window Sill Ledge with Linear Convector HVAC Grille Louvers & Brushed Bronze Nose Trim
      const sill = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(10.8, 0.26, 0.36)), bronzeMullionMat);
      sill.position.set(0, 0.13, -3.54);
      sill.receiveShadow = true;
      scene.add(sill);
      const sillCap = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(10.8, 0.028, 0.38)), mullionWarmMat);
      sillCap.position.set(0, 0.272, -3.54);
      sillCap.receiveShadow = true;
      scene.add(sillCap);
      const sillTrim = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(10.8, 0.014, 0.022)), brassMat);
      sillTrim.position.set(0, 0.278, -3.352);
      scene.add(sillTrim);
      // Recessed linear HVAC supply louver slots along sill top
      const grilleRecess = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(9.6, 0.008, 0.11)), epdmGasketMat);
      grilleRecess.position.set(0, 0.285, -3.55);
      scene.add(grilleRecess);
      const louverGeo = trackGeo(new THREE.BoxGeometry(9.5, 0.006, 0.010));
      for (let li = -2; li <= 2; li++) {
        const lv = new THREE.Mesh(louverGeo, darkSteelMat);
        lv.position.set(0, 0.289, -3.55 + li * 0.020);
        scene.add(lv);
      }

      // Subtle architectural low-glare anti-reflective curtain-wall glass (crisp reflections without neon washout!)
      const glassMat = trackMat(new THREE.MeshPhysicalMaterial({
        color: 0xcfdbe6,
        roughness: 0.42,
        metalness: 0.05,
        clearcoat: 1.0,
        clearcoatRoughness: 0.48,
        transparent: true,
        opacity: 0.045,
        envMapIntensity: 0.48,
        depthWrite: false
      }));
      const glassPane = new THREE.Mesh(trackGeo(new THREE.PlaneGeometry(10.6, 3.25)), glassMat);
      glassPane.position.set(0, 1.86, -3.67);
      scene.add(glassPane);

      // 5. Real Photographic Curved Panoramic Downtown Detroit Skyline Outside 18th-Floor Glass Curtain Wall!
      const concreteColMat = trackMat(new THREE.MeshStandardMaterial({
        map: concretePbr.map,
        normalMap: concretePbr.normalMap,
        normalScale: new THREE.Vector2(0.45, 0.45),
        roughness: 0.88,
        metalness: 0.04,
        envMapIntensity: 0.32
      }));
      // Architectural poured-concrete structural columns flanking the corner curtain wall with horizontal formwork reveals
      const revealBandGeo = trackGeo(new THREE.BoxGeometry(0.692, 0.014, 0.692));
      for (let cx = -4.95; cx <= 4.96; cx += 9.90) {
        const colMesh = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.68, 3.58, 0.68)), concreteColMat);
        colMesh.position.set(cx, 1.79, -3.52);
        colMesh.castShadow = true;
        colMesh.receiveShadow = true;
        scene.add(colMesh);
        for (let ry = 0.85; ry <= 2.95; ry += 0.95) {
          const rev = new THREE.Mesh(revealBandGeo, epdmGasketMat);
          rev.position.set(cx, ry, -3.52);
          scene.add(rev);
        }
      }

      const skylineMat = trackMat(new THREE.MeshBasicMaterial({
        name: "boardroom_skyline_arc",
        map: skyTex,
        side: THREE.BackSide,
        fog: false
      }));
      // Curved cylindrical panorama arc centered behind the glass wall so parallax stays natural while dragging
      const skylineArc = new THREE.Mesh(
        trackGeo(new THREE.CylinderGeometry(24.0, 24.0, 14.5, 48, 1, true, Math.PI * 0.62, Math.PI * 0.76)),
        skylineMat
      );
      skylineArc.position.set(0.0, 2.15, -3.5);
      scene.add(skylineArc);

      // 6. Giant 4K Illuminated Wall Pitch Screen (framed 100% cleanly on left-upper third with zero edge clip!)
      ensurePitchScreenCanvas();
      const screenGroup = new THREE.Group();
      screenGroup.position.set(-2.08, 2.02, -2.55);
      screenGroup.rotation.y = 0.28;
      scene.add(screenGroup);

      // Matte architectural backing panel + anodized bezel + warm wall halo strip
      const screenFrame = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.58, 1.32, 0.08)), darkSteelMat);
      screenFrame.position.set(0, 0, -0.045);
      screenGroup.add(screenFrame);

      const screenTrim = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.62, 1.36, 0.03)), brassMat);
      screenTrim.position.set(0, 0, -0.075);
      screenGroup.add(screenTrim);

      const screenMat = trackMat(new THREE.MeshBasicMaterial({ name: "boardroom_pitch_screen", map: pitchScreenTex }));
      const screenPlane = new THREE.Mesh(trackGeo(new THREE.PlaneGeometry(2.48, 1.24)), screenMat);
      screenPlane.position.set(0, 0, 0.002);
      screenGroup.add(screenPlane);

      // Matte anti-glare commercial OLED screen finish (kills circular specular hotspot over 'STABLE'!)
      const tvGlareMat = trackMat(new THREE.MeshStandardMaterial({
        color: 0xd8e6f5,
        roughness: 0.62,
        metalness: 0.0,
        transparent: true,
        opacity: 0.05,
        envMapIntensity: 0.25,
        depthWrite: false
      }));
      const tvGlass = new THREE.Mesh(trackGeo(new THREE.PlaneGeometry(2.49, 1.25)), tvGlareMat);
      tvGlass.position.set(0, 0, 0.005);
      screenGroup.add(tvGlass);

      // Sleek floating walnut media credenza below the screen
      const cred = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.4, 0.52, 0.42)), slatWalnutMat);
      cred.position.set(0, -1.56, 0.14);
      screenGroup.add(cred);

      // 7. Book-Matched Satin American Walnut Conference Table (beveled bullnose edge, roughness 0.32..0.42, zero plastic glare!)
      const tableMat = trackMat(new THREE.MeshPhysicalMaterial({
        map: walnutPbr.map,
        normalMap: walnutPbr.normalMap,
        normalScale: new THREE.Vector2(0.52, 0.52),
        roughnessMap: walnutPbr.roughnessMap,
        roughness: 0.42,
        metalness: 0.02,
        clearcoat: 0.14,
        clearcoatRoughness: 0.44,
        clearcoatNormalMap: walnutPbr.normalMap,
        clearcoatNormalScale: new THREE.Vector2(0.14, 0.14),
        envMapIntensity: 0.40
      }));
      const tHalfW = 1.915;
      const tHalfD = 0.705;
      const tCornerR = 0.075;
      const tableShape = new THREE.Shape();
      tableShape.moveTo(-tHalfW + tCornerR, -tHalfD);
      tableShape.lineTo(tHalfW - tCornerR, -tHalfD);
      tableShape.quadraticCurveTo(tHalfW, -tHalfD, tHalfW, -tHalfD + tCornerR);
      tableShape.lineTo(tHalfW, tHalfD - tCornerR);
      tableShape.quadraticCurveTo(tHalfW, tHalfD, tHalfW - tCornerR, tHalfD);
      tableShape.lineTo(-tHalfW + tCornerR, tHalfD);
      tableShape.quadraticCurveTo(-tHalfW, tHalfD, -tHalfW, tHalfD - tCornerR);
      tableShape.lineTo(-tHalfW, -tHalfD + tCornerR);
      tableShape.quadraticCurveTo(-tHalfW, -tHalfD, -tHalfW + tCornerR, -tHalfD);
      const tableSlabGeo = trackGeo(new THREE.ExtrudeGeometry(tableShape, {
        depth: 0.044,
        bevelEnabled: true,
        bevelThickness: 0.014,
        bevelSize: 0.015,
        bevelSegments: 4,
        curveSegments: 10
      }));
      tableSlabGeo.rotateX(-Math.PI * 0.5);
      // Shift so top face rests at exact local y = 0.000 (world y = 0.750m)
      tableSlabGeo.translate(0.0, -0.058, 0.0);
      // Normalize top & bullnose planar UVs so book-matched walnut grain maps seamlessly across 3.86m x 1.44m
      const tPos = tableSlabGeo.attributes.position;
      const tUv = tableSlabGeo.attributes.uv;
      for (let vi = 0; vi < tPos.count; vi++) {
        const vx = tPos.getX(vi);
        const vz = tPos.getZ(vi);
        tUv.setXY(vi, (vx + 1.93) / 3.86, (vz + 0.72) / 1.44);
      }
      tUv.needsUpdate = true;
      const tableSlab = new THREE.Mesh(tableSlabGeo, tableMat);
      tableSlab.position.set(0.0, 0.750, -0.18);
      tableSlab.castShadow = true;
      tableSlab.receiveShadow = true;
      scene.add(tableSlab);

      // Recessed dark chamfered under-apron & brushed brass perimeter reveal beneath tabletop
      const tableApron = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(3.66, 0.022, 1.24)), bronzeMullionMat);
      tableApron.position.set(0.0, 0.668, -0.18);
      scene.add(tableApron);
      const tableBrass = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(3.76, 0.014, 1.34)), brassMat);
      tableBrass.position.set(0.0, 0.674, -0.18);
      scene.add(tableBrass);

      // Architectural twin steel & walnut pedestal legs + grounded contact-AO shadow
      for (let lx = -1.22; lx <= 1.23; lx += 2.44) {
        const leg = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.24, 0.66, 0.86)), darkSteelMat);
        leg.position.set(lx, 0.33, -0.18);
        leg.castShadow = true;
        scene.add(leg);
        const legInlay = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.252, 0.52, 0.56)), slatWalnutMat);
        legInlay.position.set(lx, 0.34, -0.18);
        scene.add(legInlay);
        const foot = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.32, 0.032, 1.06)), brassMat);
        foot.position.set(lx, 0.018, -0.18);
        scene.add(foot);
        addContactAo(lx, 0.016, -0.18, 0.95, 1.55);
      }
      addContactAo(0.0, 0.015, -0.18, 4.1, 1.85);

      // 8. Executive Tabletop Props: 3 Full-Aniline Leather Portfolio Folders, Silver Water Carafe & Glasses
      const leatherMat = trackMat(new THREE.MeshPhysicalMaterial({
        map: leatherPbr.map,
        normalMap: leatherPbr.normalMap,
        normalScale: new THREE.Vector2(0.55, 0.55),
        roughnessMap: leatherPbr.roughnessMap,
        roughness: 1.0,
        metalness: 0.06,
        sheen: 0.45,
        sheenRoughness: 0.72,
        sheenColor: new THREE.Color(0x5a4232),
        envMapIntensity: 0.65
      }));
      const paperMat = trackMat(new THREE.MeshStandardMaterial({ color: 0xe8e4dc, roughness: 0.84, metalness: 0.0 }));
      const chromeMat = trackMat(new THREE.MeshStandardMaterial({ color: 0xd8dde4, roughness: 0.14, metalness: 0.95, envMapIntensity: 1.3 }));
      const crystalMat = trackMat(new THREE.MeshPhysicalMaterial({
        color: 0xf4fbff,
        transmission: 0.92,
        ior: 1.50,
        thickness: 0.012,
        attenuationColor: new THREE.Color(0xe6f4ff),
        attenuationDistance: 0.25,
        roughness: 0.04,
        metalness: 0.0,
        clearcoat: 1.0,
        clearcoatRoughness: 0.02,
        transparent: false,
        opacity: 1.0,
        envMapIntensity: 1.55
      }));

      const mugCeramicMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x3b3532, roughness: 0.30, metalness: 0.05, envMapIntensity: 0.62 }));
      const espressoStonewareMat = trackMat(new THREE.MeshPhysicalMaterial({
        color: 0x2a2523,
        roughness: 0.26,
        metalness: 0.06,
        clearcoat: 0.68,
        clearcoatRoughness: 0.16,
        envMapIntensity: 0.72
      }));
      const espressoRimMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x6b5645, roughness: 0.54, metalness: 0.04 }));
      const coffeeDarkMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x1a0c05, roughness: 0.10, metalness: 0.06, envMapIntensity: 0.85 }));
      const tabletGlassMat = trackMat(new THREE.MeshPhysicalMaterial({ color: 0x101620, roughness: 0.10, metalness: 0.25, clearcoat: 0.9, envMapIntensity: 1.1 }));

      // Real hollow stoneware coffee mug with beveled lip & interior cavity (32-segment LatheGeometry!)
      const mugLathePts = [
        new THREE.Vector2(0.000, 0.000),
        new THREE.Vector2(0.032, 0.000),
        new THREE.Vector2(0.035, 0.008),
        new THREE.Vector2(0.038, 0.082),
        new THREE.Vector2(0.037, 0.090),
        new THREE.Vector2(0.034, 0.092),
        new THREE.Vector2(0.031, 0.089),
        new THREE.Vector2(0.030, 0.014),
        new THREE.Vector2(0.000, 0.012)
      ];
      const mugBodyGeo = trackGeo(new THREE.LatheGeometry(mugLathePts, 32));
      const mugHandleGeo = trackGeo(new THREE.TorusGeometry(0.022, 0.0046, 10, 18, Math.PI));
      proceduralTableFallbackGroup = new THREE.Group();
      proceduralTableFallbackGroup.name = "boardroom_procedural_table_fallback";
      proceduralTableFallbackGroup.userData.noMerge = true;
      scene.add(proceduralTableFallbackGroup);

      for (let i = 0; i < INVESTOR_SEATS.length; i++) {
        const st = INVESTOR_SEATS[i];
        // Tight grounded Contact-AO directly under each seated executive's left & right wrists/hands/forearms on the walnut tabletop!
        const cRot = Math.cos(st.rotY);
        const sRot = Math.sin(st.rotY);
        for (let hi = 0; hi < st.tableHands.length; hi++) {
          const lx = st.tableHands[hi][0];
          const lz = st.tableHands[hi][1];
          const hSize = st.tableHands[hi][2];
          const wx = st.x + lx * cRot + lz * sRot;
          const wz = st.z - lx * sRot + lz * cRot;
          addTableContactAo(wx, 0.7507, wz, 0.16 * hSize, 0.24 * hSize, st.rotY);
          // Secondary tight fingertip/palm contact core directly beneath hand rest
          const fx = st.x + (lx * 0.92) * cRot + (lz + 0.06) * sRot;
          const fz = st.z - (lx * 0.92) * sRot + (lz + 0.06) * cRot;
          addTableContactAo(fx, 0.7508, fz, 0.11 * hSize, 0.13 * hSize, st.rotY);
        }
        // Fallback procedural notebook/pen hidden automatically as soon as Poly Haven act2_props.glb finishes decoding
        const fbFolderAo = new THREE.Mesh(aoPlaneGeo, tableContactAoMat);
        fbFolderAo.rotation.x = -Math.PI * 0.5;
        fbFolderAo.rotation.z = st.rotY * 0.6;
        fbFolderAo.position.set(st.x, 0.7506, -0.58);
        fbFolderAo.scale.set(0.44, 0.34, 1);
        proceduralTableFallbackGroup.add(fbFolderAo);

        const fbNoteGrp = new THREE.Group();
        fbNoteGrp.position.set(st.x, 0.752, -0.58);
        fbNoteGrp.rotation.y = st.rotY * 0.6;
        const cover = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.34, 0.008, 0.24)), leatherMat);
        cover.castShadow = true;
        fbNoteGrp.add(cover);
        const pageL = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.148, 0.006, 0.215)), paperMat);
        pageL.position.set(-0.080, 0.006, 0.0);
        pageL.rotation.z = -0.025;
        fbNoteGrp.add(pageL);
        const pageR = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.148, 0.006, 0.215)), paperMat);
        pageR.position.set(0.080, 0.006, 0.0);
        pageR.rotation.z = 0.025;
        fbNoteGrp.add(pageR);
        const spine = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.014, 0.009, 0.235)), leatherMat);
        spine.position.set(0.0, 0.004, 0.0);
        fbNoteGrp.add(spine);
        const pen = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.0042, 0.0038, 0.142, 12)), chromeMat);
        pen.rotation.z = Math.PI / 2;
        pen.rotation.y = 0.28;
        pen.position.set(0.04, 0.012, 0.065);
        fbNoteGrp.add(pen);
        proceduralTableFallbackGroup.add(fbNoteGrp);

        // Fallback procedural mug hidden automatically once sculpted Blender Prop_CeramicMug mounts
        const fGrp = new THREE.Group();
        fGrp.position.set(st.x, 0.752, -0.58);
        fGrp.rotation.y = st.rotY * 0.6;
        const mx = (i === 0 ? -0.23 : 0.23);
        const mz = -0.04;
        const mug = new THREE.Mesh(mugBodyGeo, mugCeramicMat);
        mug.position.set(mx, -0.001, mz);
        mug.castShadow = true;
        mug.receiveShadow = true;
        fGrp.add(mug);
        const handle = new THREE.Mesh(mugHandleGeo, mugCeramicMat);
        handle.rotation.z = -Math.PI * 0.5;
        handle.rotation.y = i === 0 ? Math.PI : 0.0;
        handle.position.set(mx + (i === 0 ? -0.036 : 0.036), 0.048, mz);
        fGrp.add(handle);
        const coffee = new THREE.Mesh(trackGeo(new THREE.CircleGeometry(0.031, 24)), coffeeDarkMat);
        coffee.rotation.x = -Math.PI * 0.5;
        coffee.position.set(mx, 0.078, mz);
        fGrp.add(coffee);
        proceduralTableFallbackGroup.add(fGrp);
      }

      // Fallback executive tablet replaced automatically by sculpted Blender Prop_Ultrabook on GLB load
      const fbTabAo = new THREE.Mesh(aoPlaneGeo, tableContactAoMat);
      fbTabAo.rotation.x = -Math.PI * 0.5;
      fbTabAo.rotation.z = 0.16;
      fbTabAo.position.set(-0.92, 0.7507, -0.10);
      fbTabAo.scale.set(0.30, 0.22, 1);
      proceduralTableFallbackGroup.add(fbTabAo);
      const tabBody = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.24, 0.008, 0.17)), darkSteelMat);
      tabBody.position.set(-0.92, 0.754, -0.10);
      tabBody.rotation.y = 0.16;
      tabBody.castShadow = true;
      proceduralTableFallbackGroup.add(tabBody);
      const tabScreen = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.224, 0.002, 0.154)), tabletGlassMat);
      tabScreen.position.set(-0.92, 0.759, -0.10);
      tabScreen.rotation.y = 0.16;
      proceduralTableFallbackGroup.add(tabScreen);

      // Brushed-Stainless Vacuum Carafe + 3 Stoneware Espresso Cups seated FLUSH on dark brushed slate tray
      addTableContactAo(0.74, 0.7506, 0.06, 0.49, 0.32, 0);
      addContactAo(0.74, 0.7504, 0.06, 0.58, 0.40);
      const trayGrp = new THREE.Group();
      trayGrp.position.set(0.74, 0.752, 0.06);
      scene.add(trayGrp);
      const tray = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.42, 0.012, 0.26)), darkSteelMat);
      tray.castShadow = true;
      tray.receiveShadow = true;
      trayGrp.add(tray);

      const brushedStainlessMat = trackMat(new THREE.MeshStandardMaterial({
        color: 0xd0d6de,
        normalMap: metalPbr.normalMap,
        normalScale: new THREE.Vector2(0.22, 0.22),
        roughness: 0.22,
        metalness: 0.92,
        envMapIntensity: 1.15
      }));
      // Sculpted Lathe-profiled brushed stainless vacuum carafe seated flush on tray top (y=0.006!)
      const carafePts = [
        new THREE.Vector2(0.000, 0.006),
        new THREE.Vector2(0.052, 0.006),
        new THREE.Vector2(0.059, 0.020),
        new THREE.Vector2(0.056, 0.118),
        new THREE.Vector2(0.045, 0.188),
        new THREE.Vector2(0.034, 0.222),
        new THREE.Vector2(0.038, 0.246),
        new THREE.Vector2(0.030, 0.252)
      ];
      const carafeBody = new THREE.Mesh(trackGeo(new THREE.LatheGeometry(carafePts, 28)), brushedStainlessMat);
      carafeBody.position.set(-0.09, 0.000, 0.0);
      carafeBody.castShadow = true;
      trayGrp.add(carafeBody);
      const carafeSpout = new THREE.Mesh(trackGeo(new THREE.ConeGeometry(0.015, 0.034, 12)), darkSteelMat);
      carafeSpout.rotation.z = -Math.PI * 0.34;
      carafeSpout.position.set(-0.048, 0.236, 0.0);
      trayGrp.add(carafeSpout);
      const carafeLid = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.029, 0.035, 0.024, 20)), darkSteelMat);
      carafeLid.position.set(-0.09, 0.260, 0.0);
      trayGrp.add(carafeLid);
      const carafeHandle = new THREE.Mesh(trackGeo(new THREE.TorusGeometry(0.058, 0.0068, 10, 18, Math.PI)), darkSteelMat);
      carafeHandle.rotation.z = Math.PI * 0.5;
      carafeHandle.position.set(-0.144, 0.144, 0.0);
      trayGrp.add(carafeHandle);

      // Carafe Contact-AO directly on the dark slate tray top (y = 0.0066)
      const carafeAo = new THREE.Mesh(aoPlaneGeo, contactAoMat);
      carafeAo.rotation.x = -Math.PI * 0.5;
      carafeAo.position.set(-0.09, 0.0066, 0.0);
      carafeAo.scale.set(0.18, 0.18, 1);
      trayGrp.add(carafeAo);

      // Smooth 32-segment beveled dark stoneware ceramic espresso cups with matching saucers & Contact-AO (ZERO stark white cylinders!)
      const saucerPts = [
        new THREE.Vector2(0.000, 0.006),
        new THREE.Vector2(0.026, 0.006),
        new THREE.Vector2(0.032, 0.008),
        new THREE.Vector2(0.052, 0.015),
        new THREE.Vector2(0.054, 0.0175),
        new THREE.Vector2(0.050, 0.0185),
        new THREE.Vector2(0.029, 0.011),
        new THREE.Vector2(0.000, 0.010)
      ];
      const saucerGeo = trackGeo(new THREE.LatheGeometry(saucerPts, 32));
      const espressoPts = [
        new THREE.Vector2(0.000, 0.010),
        new THREE.Vector2(0.021, 0.010),
        new THREE.Vector2(0.025, 0.016),
        new THREE.Vector2(0.031, 0.044),
        new THREE.Vector2(0.033, 0.064),
        new THREE.Vector2(0.032, 0.068),
        new THREE.Vector2(0.029, 0.069),
        new THREE.Vector2(0.026, 0.066),
        new THREE.Vector2(0.024, 0.018),
        new THREE.Vector2(0.000, 0.016)
      ];
      const espressoCupGeo = trackGeo(new THREE.LatheGeometry(espressoPts, 32));
      const espressoHandleGeo = trackGeo(new THREE.TorusGeometry(0.014, 0.0036, 10, 18, Math.PI));
      const espressoRimGeo = trackGeo(new THREE.TorusGeometry(0.0305, 0.0018, 8, 32));
      const espressoPoolGeo = trackGeo(new THREE.CircleGeometry(0.0265, 24));
      const cupTrayOffsets = [
        [0.055, -0.056, 0.4],
        [0.145, 0.012, -0.8],
        [0.048, 0.064, 1.1]
      ];
      for (let g = 0; g < cupTrayOffsets.length; g++) {
        const cx = cupTrayOffsets[g][0];
        const cz = cupTrayOffsets[g][1];
        const cRot = cupTrayOffsets[g][2];
        const sAo = new THREE.Mesh(aoPlaneGeo, contactAoMat);
        sAo.rotation.x = -Math.PI * 0.5;
        sAo.position.set(cx, 0.0066, cz);
        sAo.scale.set(0.145, 0.145, 1);
        trayGrp.add(sAo);

        const cGrp = new THREE.Group();
        cGrp.position.set(cx, 0.0, cz);
        cGrp.rotation.y = cRot;
        const saucer = new THREE.Mesh(saucerGeo, espressoStonewareMat);
        saucer.castShadow = true;
        saucer.receiveShadow = true;
        cGrp.add(saucer);
        const cup = new THREE.Mesh(espressoCupGeo, espressoStonewareMat);
        cup.castShadow = true;
        cup.receiveShadow = true;
        cGrp.add(cup);
        const rim = new THREE.Mesh(espressoRimGeo, espressoRimMat);
        rim.rotation.x = Math.PI * 0.5;
        rim.position.y = 0.068;
        cGrp.add(rim);
        const hdl = new THREE.Mesh(espressoHandleGeo, espressoStonewareMat);
        hdl.rotation.z = -Math.PI * 0.5;
        hdl.position.set(0.031, 0.042, 0.0);
        cGrp.add(hdl);
        const crema = new THREE.Mesh(espressoPoolGeo, coffeeDarkMat);
        crema.rotation.x = -Math.PI * 0.5;
        crema.position.y = 0.058;
        cGrp.add(crema);
        trayGrp.add(cGrp);
      }

      // 9. Chamfered Presentation Plinth + REAL 3D Machined ThermoLock-82 Prototype seated FLUSH onto plinth top!
      const protoX = -0.14;
      const protoZ = 0.18;
      addTableContactAo(protoX, 0.7507, protoZ, 0.56, 0.45, 0);
      addContactAo(protoX, 0.7504, protoZ, 0.72, 0.58);
      const plinthShape = new THREE.Shape();
      plinthShape.moveTo(-0.225, -0.175);
      plinthShape.lineTo(0.225, -0.175);
      plinthShape.lineTo(0.225, 0.175);
      plinthShape.lineTo(-0.225, 0.175);
      plinthShape.closePath();
      const plinthGeo = trackGeo(new THREE.ExtrudeGeometry(plinthShape, {
        depth: 0.016,
        bevelEnabled: true,
        bevelThickness: 0.004,
        bevelSize: 0.005,
        bevelSegments: 2
      }));
      plinthGeo.rotateX(-Math.PI * 0.5);
      const plinthLacquerMat = trackMat(new THREE.MeshPhysicalMaterial({
        color: 0x12151c,
        normalMap: metalPbr.normalMap,
        normalScale: new THREE.Vector2(0.12, 0.12),
        roughness: 0.18,
        metalness: 0.14,
        clearcoat: 0.92,
        clearcoatRoughness: 0.44,
        envMapIntensity: 0.28
      }));
      const plinth = new THREE.Mesh(plinthGeo, plinthLacquerMat);
      plinth.position.set(protoX, 0.754, protoZ);
      plinth.castShadow = true;
      plinth.receiveShadow = true;
      scene.add(plinth);
      const plinthTrim = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.476, 0.006, 0.376)), brassMat);
      plinthTrim.position.set(protoX, 0.753, protoZ);
      scene.add(plinthTrim);
      // Crisp tight contact-AO shadow directly beneath ThermoLock-82 on top of the plinth (plinthTopY = 0.774)
      addTableContactAo(protoX, 0.7747, protoZ, 0.34, 0.24, 0);

      prototypeAnchor = new THREE.Group();
      prototypeAnchor.position.set(protoX, 0.773, protoZ);
      prototypeAnchor.userData.dynamic = true;
      prototypeAnchor.userData.noMerge = true;
      scene.add(prototypeAnchor);
      mountThermolockPrototype();

      // Precision Beveled CNC-Machined Involute Gears & Chamfered Bushing resting FLUSH on the walnut table!
      const gearMat = trackMat(new THREE.MeshStandardMaterial({
        color: 0xd0d6de,
        normalMap: metalPbr.normalMap,
        normalScale: new THREE.Vector2(0.32, 0.32),
        roughness: 0.20,
        metalness: 0.94,
        envMapIntensity: 1.35
      }));
      function addMachinedGear(gx, gz, outerR, height, teeth) {
        addTableContactAo(gx, 0.7507, gz, outerR * 2.55, outerR * 2.55, 0);
        addContactAo(gx, 0.7504, gz, outerR * 3.3, outerR * 3.3);
        const gGrp = new THREE.Group();
        const bevelT = 0.0022;
        const depth = Math.max(0.006, height - bevelT * 2);
        const rootR = outerR * 0.86;
        const tipR = outerR * 1.07;
        const shape = new THREE.Shape();
        for (let t = 0; t < teeth; t++) {
          const step = (Math.PI * 2) / teeth;
          const a0 = t * step;
          const a1 = a0 + step * 0.18;
          const a2 = a0 + step * 0.32;
          const a3 = a0 + step * 0.56;
          const a4 = a0 + step * 0.70;
          const pts = [
            [Math.cos(a0) * rootR, Math.sin(a0) * rootR],
            [Math.cos(a1) * rootR, Math.sin(a1) * rootR],
            [Math.cos(a2) * tipR, Math.sin(a2) * tipR],
            [Math.cos(a3) * tipR, Math.sin(a3) * tipR],
            [Math.cos(a4) * rootR, Math.sin(a4) * rootR]
          ];
          if (t === 0) shape.moveTo(pts[0][0], pts[0][1]);
          for (let p = (t === 0 ? 1 : 0); p < pts.length; p++) shape.lineTo(pts[p][0], pts[p][1]);
        }
        shape.closePath();
        // Central bore hole + lightening holes
        const boreHole = new THREE.Path();
        boreHole.absarc(0, 0, outerR * 0.30, 0, Math.PI * 2, true);
        shape.holes.push(boreHole);
        for (let h = 0; h < 5; h++) {
          const ha = (h / 5) * Math.PI * 2;
          const lh = new THREE.Path();
          lh.absarc(Math.cos(ha) * outerR * 0.56, Math.sin(ha) * outerR * 0.56, outerR * 0.11, 0, Math.PI * 2, true);
          shape.holes.push(lh);
        }
        const gearGeo = trackGeo(new THREE.ExtrudeGeometry(shape, {
          depth: depth,
          bevelEnabled: true,
          bevelThickness: bevelT,
          bevelSize: 0.0018,
          bevelSegments: 2,
          curveSegments: 12
        }));
        gearGeo.rotateX(-Math.PI * 0.5);
        const gearMesh = new THREE.Mesh(gearGeo, gearMat);
        gearMesh.position.y = bevelT;
        gearMesh.castShadow = true;
        gearMesh.receiveShadow = true;
        gGrp.add(gearMesh);
        // Machined raised central boss hub
        const hub = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(outerR * 0.40, outerR * 0.42, height + 0.004, 20)), darkSteelMat);
        hub.position.y = (height + 0.004) * 0.5;
        gGrp.add(hub);
        gGrp.position.set(gx, 0.750, gz);
        scene.add(gGrp);
      }
      addMachinedGear(0.24, 0.14, 0.056, 0.022, 14);
      addMachinedGear(0.34, 0.25, 0.038, 0.018, 12);
      addTableContactAo(-0.56, 0.7507, 0.24, 0.115, 0.115, 0);
      addContactAo(-0.56, 0.7504, 0.24, 0.165, 0.165);
      const bushPts = [
        new THREE.Vector2(0.020, 0.000),
        new THREE.Vector2(0.034, 0.000),
        new THREE.Vector2(0.036, 0.004),
        new THREE.Vector2(0.036, 0.024),
        new THREE.Vector2(0.032, 0.026),
        new THREE.Vector2(0.032, 0.032),
        new THREE.Vector2(0.036, 0.034),
        new THREE.Vector2(0.036, 0.054),
        new THREE.Vector2(0.032, 0.058),
        new THREE.Vector2(0.020, 0.058),
        new THREE.Vector2(0.020, 0.000)
      ];
      const bushing = new THREE.Mesh(trackGeo(new THREE.LatheGeometry(bushPts, 24)), gearMat);
      bushing.position.set(-0.56, 0.750, 0.24);
      bushing.castShadow = true;
      bushing.receiveShadow = true;
      scene.add(bushing);

      // 10. Sculpted Curved Dark-Espresso Leather Ergonomic Executive Conference Chairs (ZERO flat gridded planes!)
      const chairLeatherMat = trackMat(new THREE.MeshPhysicalMaterial({
        color: 0x2c2019,
        map: leatherPbr.map,
        normalMap: leatherPbr.normalMap,
        normalScale: new THREE.Vector2(0.32, 0.32),
        roughnessMap: leatherPbr.roughnessMap,
        roughness: 1.0,
        metalness: 0.03,
        clearcoat: 0.14,
        clearcoatRoughness: 0.52,
        sheen: 0.45,
        sheenRoughness: 0.72,
        sheenColor: new THREE.Color(0x523b2c),
        envMapIntensity: 0.52
      }));
      const chairShellMat = trackMat(new THREE.MeshStandardMaterial({
        color: 0x1b1512,
        roughness: 0.44,
        metalness: 0.18,
        envMapIntensity: 0.60
      }));
      // Sculpted curved ergonomic backrest cross-section (gently wraps shoulders & lumbar!)
      const backCurveShape = new THREE.Shape();
      backCurveShape.moveTo(-0.245, 0.035);
      backCurveShape.quadraticCurveTo(0.0, -0.035, 0.245, 0.035);
      backCurveShape.quadraticCurveTo(0.268, 0.015, 0.252, -0.022);
      backCurveShape.quadraticCurveTo(0.0, -0.095, -0.252, -0.022);
      backCurveShape.quadraticCurveTo(-0.268, 0.015, -0.245, 0.035);
      const backShellGeo = trackGeo(new THREE.ExtrudeGeometry(backCurveShape, {
        depth: 0.58,
        bevelEnabled: true,
        bevelThickness: 0.024,
        bevelSize: 0.018,
        bevelSegments: 4,
        curveSegments: 18
      }));
      backShellGeo.rotateX(-Math.PI * 0.5);
      const bolsterGeo = trackGeo(new THREE.CylinderGeometry(0.044, 0.044, 0.45, 18));
      const sideBolsterGeo = trackGeo(new THREE.CylinderGeometry(0.038, 0.042, 0.54, 16));
      const seatMainGeo = trackGeo(new THREE.CylinderGeometry(0.255, 0.245, 0.082, 24));
      const armLoopGeo = trackGeo(new THREE.TorusGeometry(0.115, 0.014, 10, 20, Math.PI));
      const armPadGeo = trackGeo(new THREE.CylinderGeometry(0.024, 0.024, 0.30, 14));
      const casterGeo = trackGeo(new THREE.CylinderGeometry(0.024, 0.024, 0.022, 12));

      for (let i = 0; i < INVESTOR_SEATS.length; i++) {
        const st = INVESTOR_SEATS[i];
        const ch = new THREE.Group();
        ch.position.set(st.x, 0.0, st.z);
        ch.rotation.y = st.rotY;

        // Polished 5-star aluminum swivel base with dual-wheel casters & pneumatic column
        const col = new THREE.Mesh(trackGeo(new THREE.CylinderGeometry(0.028, 0.032, 0.38, 16)), chromeMat);
        col.position.set(0, 0.21, -0.02);
        ch.add(col);
        for (let k = 0; k < 5; k++) {
          const ang = (k / 5) * Math.PI * 2;
          const spoke = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.032, 0.020, 0.31)), chromeMat);
          spoke.position.set(Math.sin(ang) * 0.145, 0.052, -0.02 + Math.cos(ang) * 0.145);
          spoke.rotation.y = ang;
          ch.add(spoke);
          const caster = new THREE.Mesh(casterGeo, chairShellMat);
          caster.rotation.z = Math.PI * 0.5;
          caster.position.set(Math.sin(ang) * 0.285, 0.024, -0.02 + Math.cos(ang) * 0.285);
          ch.add(caster);
        }

        // Contoured rounded leather seat cushion with waterfall front bolster
        const seat = new THREE.Mesh(seatMainGeo, chairLeatherMat);
        seat.scale.set(1.02, 1.0, 0.94);
        seat.position.set(0, 0.425, 0.04);
        seat.castShadow = true;
        seat.receiveShadow = true;
        ch.add(seat);
        const seatFront = new THREE.Mesh(bolsterGeo, chairLeatherMat);
        seatFront.rotation.z = Math.PI * 0.5;
        seatFront.position.set(0, 0.420, 0.245);
        ch.add(seatFront);

        // Sculpted curved dark-espresso leather ergonomic backrest + padded lumbar/mid/shoulder bolsters + side wings!
        const backGrp = new THREE.Group();
        backGrp.position.set(0, 0.46, -0.175);
        backGrp.rotation.x = -0.10;
        const backShell = new THREE.Mesh(backShellGeo, chairLeatherMat);
        backShell.castShadow = true;
        backShell.receiveShadow = true;
        backGrp.add(backShell);
        // Rounded horizontal padded lumbar, mid-back, and curved top headrest bolsters
        [
          [0.14, 0.015, 0.96],
          [0.34, 0.005, 0.98],
          [0.54, 0.018, 0.92]
        ].forEach(function (bSpec) {
          const bol = new THREE.Mesh(bolsterGeo, chairLeatherMat);
          bol.rotation.z = Math.PI * 0.5;
          bol.scale.set(0.85, bSpec[2], 0.92);
          bol.position.set(0, bSpec[0], bSpec[1]);
          bol.castShadow = true;
          backGrp.add(bol);
        });
        // Padded curved side wing bolsters flanking the shoulders & waist
        [-0.238, 0.238].forEach(function (wx) {
          const wing = new THREE.Mesh(sideBolsterGeo, chairLeatherMat);
          wing.position.set(wx, 0.29, 0.022);
          wing.rotation.z = wx > 0 ? 0.05 : -0.05;
          wing.castShadow = true;
          backGrp.add(wing);
        });
        // Brushed chrome spine rib supporting the curved backrest cleanly from the column
        const spine = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.068, 0.46, 0.024)), chromeMat);
        spine.position.set(0, 0.22, -0.088);
        backGrp.add(spine);
        ch.add(backGrp);

        // Curved chrome loop brackets + rounded dark-espresso leather padded armrests
        [-0.265, 0.265].forEach(function (sx) {
          const loop = new THREE.Mesh(armLoopGeo, chromeMat);
          loop.rotation.y = Math.PI * 0.5;
          loop.rotation.z = Math.PI * 0.5;
          loop.position.set(sx, 0.54, 0.03);
          ch.add(loop);
          const pad = new THREE.Mesh(armPadGeo, chairLeatherMat);
          pad.rotation.x = Math.PI * 0.5;
          pad.scale.set(1.15, 0.72, 1.0);
          pad.position.set(sx, 0.648, 0.03);
          pad.castShadow = true;
          ch.add(pad);
        });
        proceduralTableFallbackGroup.add(ch);
        addContactAo(st.x, 0.016, st.z, 1.02, 1.02);
      }

      const PERF = getPerfApi();
      if (PERF) {
        const envExclude = [prototypeAnchor, proceduralTableFallbackGroup];
        PERF.deduplicateSceneMaterials(scene, { exclude: envExclude, sceneName: "boardroom" });
        PERF.mergeStaticSceneGroups(scene, { THREE: THREE, trackGeo: trackGeo, exclude: envExclude, sceneName: "boardroom" });
        PERF.freezeStaticMatrices(scene, { exclude: envExclude, sceneName: "boardroom" });
      }
    }

    function mountThermolockPrototype() {
      if (!prototypeAnchor) return;
      while (prototypeAnchor.children.length) prototypeAnchor.remove(prototypeAnchor.children[0]);
      prototypeObj = null;
      const replica = buildThermolockReplica();
      if (replica) {
        replica.scale.setScalar(1.38);
        replica.rotation.set(0.0, 0.55, 0.0);
        replica.position.set(0, 0, 0);
        prototypeAnchor.add(replica);
        prototypeAnchor.updateMatrixWorld(true);
        // Compute exact world-space bounding box min.y and seat ThermoLock-82 solidly flush onto plinth top (y = 0.773m)!
        const box = new THREE.Box3().setFromObject(replica);
        if (isFinite(box.min.y)) {
          const plinthTopY = 0.774;
          replica.position.y += (plinthTopY - 0.001) - box.min.y;
        }
        prototypeObj = replica;
      }
    }

    // ===================== CC0 Poly Haven Laser-Scanned Boardroom Props (assets/act2_props.glb) =====================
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

    function loadAct2BoardroomProps() {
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
          const ldApi = typeof window !== "undefined" ? window.EPIPHANY_LOOKDEV : null;
          const gSeen = new Set();
          const mSeen = new Set();
          const tSeen = new Set();

          // Upgrade executive armchair upholstery to Three.js r147 physical leather sheen & track every unique GPU resource
          const upgradedChairMats = new Map();
          glbRoot.traverse(function (o) {
            if (!o.isMesh) return;
            o.castShadow = true;
            o.receiveShadow = true;
            if (o.geometry && !gSeen.has(o.geometry)) {
              gSeen.add(o.geometry);
              trackGeo(o.geometry);
            }
            const handleMat = function (m) {
              if (!m) return m;
              const nm = (m.name || "").toLowerCase();
              let finalMat = m;
              if ((nm.indexOf("execchair_leather") !== -1 || nm.indexOf("modern_arm_chair_01_pillow") !== -1) && ldApi && ldApi.upgradeStandardToPhysical) {
                if (!upgradedChairMats.has(m)) {
                  const pm = ldApi.upgradeStandardToPhysical(THREE, m, {
                    sheen: 0.44,
                    sheenRoughness: 0.68,
                    sheenColor: 0x523b2c,
                    clearcoat: 0.14,
                    clearcoatRoughness: 0.48
                  });
                  pm.envMapIntensity = 0.58;
                  upgradedChairMats.set(m, pm);
                  // Track original source material too so its program reference is cleanly disposed
                  if (!mSeen.has(m)) {
                    mSeen.add(m);
                    trackMat(m);
                  }
                }
                finalMat = upgradedChairMats.get(m);
              } else {
                if (typeof finalMat.envMapIntensity === "number") {
                  finalMat.envMapIntensity = Math.min(finalMat.envMapIntensity, 0.90);
                }
              }
              if (!mSeen.has(finalMat)) {
                mSeen.add(finalMat);
                trackMat(finalMat);
              }
              for (let s = 0; s < GLB_TEX_SLOTS.length; s++) {
                const tx = finalMat[GLB_TEX_SLOTS[s]];
                if (tx && tx.isTexture) {
                  tx.anisotropy = maxAniso;
                  if (!tSeen.has(tx)) {
                    tSeen.add(tx);
                    trackTex(tx);
                  }
                }
              }
              return finalMat;
            };
            if (Array.isArray(o.material)) {
              o.material = o.material.map(handleMat);
            } else {
              o.material = handleMat(o.material);
            }
          });

          if (act2PropsGroup && act2PropsGroup.parent) {
            act2PropsGroup.parent.remove(act2PropsGroup);
          }
          act2PropsGroup = new THREE.Group();
          act2PropsGroup.name = "boardroom_polyhaven_props";
          scene.add(act2PropsGroup);

          const tableTopY = BOARDROOM_DEFAULTS.tableY; // Exact walnut tabletop surface (0.750m)

          function addPropAo(x, y, z, w, d, rotY, isTable) {
            if (!boardroomAoPlaneGeo) return;
            const mat = isTable ? boardroomTableAoMat : boardroomFloorAoMat;
            if (!mat) return;
            const m = new THREE.Mesh(boardroomAoPlaneGeo, mat);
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

          // Detach procedural fallback chairs/mugs/notebooks/tablet so neither Raster nor GPU Path Tracer renders duplicates!
          if (proceduralTableFallbackGroup) {
            proceduralTableFallbackGroup.visible = false;
            if (proceduralTableFallbackGroup.parent) {
              proceduralTableFallbackGroup.parent.remove(proceduralTableFallbackGroup);
            }
          }

          // 1. Sculpted Printed Investor Pitch Decks (30 fanned matte ivory sheets + wire-O spine + brass/gunmetal pen)
          //    Positioned cleanly ahead of all 3 seated investors' hands/wrists with ZERO clipping and tight Contact-AO!
          const binderPlacements = [
            { x: -1.02, z: -0.44, rotY: 0.22, sc: 0.94 },
            { x: -0.24, z: -0.46, rotY: 0.05, sc: 0.94 },
            { x:  0.48, z: -0.44, rotY: -0.18, sc: 0.94 }
          ];
          for (let i = 0; i < binderPlacements.length; i++) {
            const bp = binderPlacements[i];
            spawnProp("Prop_PitchBinder", bp.x, tableTopY, bp.z, bp.rotY, bp.sc);
            addPropAo(bp.x, tableTopY + 0.0006, bp.z, 0.38, 0.28, bp.rotY, true);
          }

          // 2. Sculpted Two-Tone Stoneware Coffee Mugs on Beveled Slate/Cork Coasters (glossy dark espresso meniscus)
          const mugPlacements = [
            { x: -1.38, z: -0.42, rotY: 2.55 },
            { x:  0.06, z: -0.44, rotY: -0.45 },
            { x:  0.84, z: -0.42, rotY: -0.85 },
            { x: -1.42, z:  0.16, rotY: 2.35 }
          ];
          for (let mi = 0; mi < mugPlacements.length; mi++) {
            const mp = mugPlacements[mi];
            spawnProp("Prop_CeramicMug", mp.x, tableTopY, mp.z, mp.rotY, 1.0);
            addPropAo(mp.x, tableTopY + 0.0006, mp.z, 0.145, 0.145, 0, true);
          }

          // 3. Hero CNC Brushed-Aluminum Ultrabook on left/founder side + Flush Brushed-Brass Table Power Grommet & Braided USB-C Cable!
          spawnProp("Prop_Ultrabook", -1.04, tableTopY, 0.14, 0.42, 1.0);
          addPropAo(-1.04, tableTopY + 0.0006, 0.14, 0.42, 0.30, 0.42, true);
          spawnProp("Prop_TableGrommet", -0.56, tableTopY, -0.06, 0.0, 1.0);
          addPropAo(-0.56, tableTopY + 0.0005, -0.06, 0.28, 0.15, 0.0, true);

          // 4. Real scanned brushed-metal pencil cup & executive clipboard accents on right side of walnut table
          spawnProp("Prop_Stationery", 1.32, tableTopY, -0.26, -0.35, 1.0);
          addPropAo(1.32, tableTopY + 0.0006, -0.26, 0.24, 0.20, -0.35, true);
          spawnProp("Prop_Clipboard", 1.26, tableTopY, 0.24, -0.32, 0.94);
          addPropAo(1.26, tableTopY + 0.0006, 0.24, 0.30, 0.40, -0.32, true);

          // 5. Sculpted High-Back Ribbed Leather Executive Chairs (cast-aluminum loop armrests & 5-star caster bases on rug y = 0.016m)
          //    3 chairs fitted directly to the 3 seated investors + 3 matching chairs flanking the conference table!
          for (let i = 0; i < INVESTOR_SEATS.length; i++) {
            const st = INVESTOR_SEATS[i];
            spawnProp("Prop_ExecChair", st.x, 0.016, st.z, st.rotY, 1.00);
          }
          const execChairPlacements = [
            { x:  1.36, y: 0.016, z: -1.04, rotY: -0.34, sc: 1.00 },
            { x: -2.12, y: 0.016, z: -0.18, rotY: Math.PI * 0.46, sc: 1.00 },
            { x:  2.12, y: 0.016, z: -0.18, rotY: -Math.PI * 0.46, sc: 1.00 }
          ];
          for (let c = 0; c < execChairPlacements.length; c++) {
            const cp = execChairPlacements[c];
            spawnProp("Prop_ExecChair", cp.x, cp.y, cp.z, cp.rotY, cp.sc);
            addPropAo(cp.x, cp.y + 0.0006, cp.z, 1.02, 1.02, cp.rotY, false);
          }

          const PERF = getPerfApi();
          if (PERF && act2PropsGroup) {
            PERF.deduplicateSceneMaterials(act2PropsGroup);
            PERF.mergeStaticSceneGroups(act2PropsGroup, { THREE: THREE, trackGeo: trackGeo, sceneName: "boardroom", accumulate: true });
            PERF.freezeStaticMatrices(act2PropsGroup, { sceneName: "boardroom", accumulate: true });
          }

          act2PropsLoaded = true;
          if (pitchShadowScheduler) pitchShadowScheduler.markDirty();
          if (renderer && renderer.shadowMap) renderer.shadowMap.needsUpdate = true;
      };

      const onGlbError = function () {
          if (act2DracoLoader) {
            act2DracoLoader.dispose();
            act2DracoLoader = null;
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

    // ===================== Spawn 3 Seated 3D Investors from crew_workers.glb =====================
    function clearInvestors() {
      if (investorGroup && investorGroup.parent) {
        investorGroup.parent.remove(investorGroup);
      }
      disposeOwnedSkeletons();
      investorGroup = null;
      investorActors = [];
    }

    function buildInvestors() {
      if (!scene) return;
      clearInvestors();
      investorGroup = new THREE.Group();
      scene.add(investorGroup);

      const glb = getCrewGlb();
      for (let i = 0; i < INVESTOR_SEATS.length; i++) {
        const seat = INVESTOR_SEATS[i];
        let src = null;
        if (glb) {
          glb.traverse(function (o) {
            if (!src && o.name === seat.node) src = o;
          });
        }
        if (!src) continue;

        const clone = cloneSkinnedActor(src);
        // Enforce silky smooth-alpha WebGL2 MSAA alphaToCoverage hair wisps & physical worsted-wool / peach-fuzz skin sheen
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
              if (nm.indexOf("suit") !== -1 || nm.indexOf("blazer") !== -1 || nm.indexOf("torso") !== -1 || nm.indexOf("shirt") !== -1 || nm.indexOf("blouse") !== -1) {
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
        clone.position.set(seat.x, 0.0, seat.z);
        clone.rotation.y = seat.rotY;
        clone.scale.setScalar(seat.scale);
        investorGroup.add(clone);

        investorActors.push({
          root: clone,
          torso: findPivotByPrefix(clone, "torso"),
          head: findPivotByPrefix(clone, "head"),
          armL: findPivotByPrefix(clone, "arm_l"),
          armR: findPivotByPrefix(clone, "arm_r"),
          forearmL: findPivotByPrefix(clone, "forearm_l"),
          forearmR: findPivotByPrefix(clone, "forearm_r"),
          baseRotY: seat.rotY,
          phase: seat.phase,
          role: seat.role,
          currentLean: 0.02,
          breathHz: 0.23 + i * 0.028,
          swayHz: 0.08 + i * 0.017,
          gazeHold: 1.6 + i * 1.1,
          gazeStep: i,
          gazeTargetYaw: 0,
          gazeTargetPitch: 0,
          gazeCurYaw: 0,
          gazeCurPitch: 0
        });
      }
    }

    function triggerReaction(kind) {
      reactionKind = kind;
      reactionTimer = kind === "closed" ? 3.2 : 1.9;
    }

    // ===================== Compact Floating Boardroom Pitch HUD =====================
    function injectHud() {
      if (!styleEl) {
        styleEl = document.createElement("style");
        styleEl.id = "pitchRoom3dStyles";
        styleEl.textContent =
          "#prHud{position:fixed;inset:0;z-index:26;pointer-events:none;font-family:var(--font-ui,'Inter',system-ui,sans-serif);color:#eef2f6;}" +
          "#prTopBar{position:fixed;top:12px;left:14px;right:14px;display:flex;justify-content:space-between;align-items:center;gap:10px;pointer-events:none;z-index:28;}" +
          ".prBarGroup{display:flex;align-items:center;gap:8px;pointer-events:auto;flex-wrap:wrap;}" +
          ".prPill{background:rgba(12,17,24,0.88);border:1px solid rgba(255,255,255,0.14);border-radius:999px;padding:6px 13px;font-size:12px;font-weight:600;color:#eef2f6;backdrop-filter:blur(10px);box-shadow:0 6px 18px rgba(0,0,0,0.42);}" +
          ".prPill.amber{border-color:rgba(224,159,62,0.52);color:#f7c774;}" +
          ".prPill.green{border-color:rgba(56,201,138,0.52);color:#7fe8b7;}" +
          ".prBtn{cursor:pointer;border:1px solid rgba(255,255,255,0.18);background:rgba(18,24,34,0.92);color:#eef2f6;border-radius:10px;padding:7px 14px;font-size:12px;font-weight:700;transition:background .15s,border-color .15s;}" +
          ".prBtn:hover{background:rgba(30,40,56,0.96);border-color:rgba(224,159,62,0.55);}" +
          ".prBtn.primary{background:linear-gradient(180deg,#e7a948,#c78323);color:#14120e;border-color:#f4c574;}" +
          ".prBtn.emerald{background:linear-gradient(180deg,#39c98a,#239b67);color:#091510;border-color:#78e6b4;}" +
          ".prBtn.ptPill{border-color:rgba(114,212,168,0.44);color:#b7fae0;}" +
          ".prBtn.ptPill.active{background:rgba(56,201,138,0.24);border-color:rgba(56,201,138,0.80);color:#e6fff4;box-shadow:0 0 12px rgba(56,201,138,0.28);}" +
          ".prBtn:disabled{opacity:0.45;cursor:not-allowed;}" +
          "#prPanel{position:fixed;top:58px;right:14px;width:min(392px,30.5vw);max-height:calc(100vh - 76px);overflow-y:auto;pointer-events:auto;z-index:28;background:rgba(11,16,24,0.90);border:1px solid rgba(224,159,62,0.34);border-radius:16px;padding:14px;backdrop-filter:blur(12px);box-shadow:0 18px 42px rgba(0,0,0,0.58);display:flex;flex-direction:column;gap:10px;scrollbar-width:thin;scrollbar-color:#e09f3e #121822;}" +
          "#prPanel::-webkit-scrollbar{width:8px;}" +
          "#prPanel::-webkit-scrollbar-track{background:#121822;border-radius:8px;}" +
          "#prPanel::-webkit-scrollbar-thumb{background:#3a4658;border-radius:8px;border:1px solid rgba(224,159,62,0.45);}" +
          "#prPanel::-webkit-scrollbar-thumb:hover{background:#e09f3e;}" +
          ".prEyebrow{font:700 10px/1.2 var(--font-mono,monospace);letter-spacing:.10em;text-transform:uppercase;color:#f4be64;}" +
          ".prRow{display:flex;justify-content:space-between;align-items:center;gap:8px;}" +
          ".prInvCard{background:rgba(18,26,38,0.88);border:1px solid rgba(255,255,255,0.11);border-radius:11px;padding:9px 10px;display:flex;flex-direction:column;gap:5px;}" +
          ".prInvCard.closed{border-color:rgba(56,201,138,0.45);background:rgba(16,38,30,0.72);}" +
          ".prMeterWrap{position:relative;height:10px;border-radius:999px;background:rgba(255,255,255,0.10);overflow:hidden;}" +
          ".prMeterFill{height:100%;border-radius:999px;background:linear-gradient(90deg,#d97b29,#e9b34c);transition:width .25s ease;}" +
          ".prMeterFill.green{background:linear-gradient(90deg,#2ab378,#58e3a4);}" +
          ".prMeterFill.danger{background:linear-gradient(90deg,#c9433e,#ec6d67);}" +
          ".prMeterMark{position:absolute;top:0;bottom:0;left:65%;width:2px;background:#eef2f6;opacity:0.85;}" +
          ".prQuote{background:rgba(16,24,36,0.92);border:1px solid rgba(255,255,255,0.12);border-radius:10px;padding:9px 10px;font-size:12px;line-height:1.42;color:#dbe4ee;}" +
          ".prChoice{cursor:pointer;text-align:left;width:100%;background:rgba(20,29,42,0.92);border:1px solid rgba(255,255,255,0.14);border-radius:10px;padding:9px 10px;color:#eef2f6;display:flex;flex-direction:column;gap:4px;transition:border-color .15s,background .15s;}" +
          ".prChoice:hover{border-color:rgba(224,159,62,0.72);background:rgba(30,42,60,0.96);}" +
          ".prTag{display:inline-block;font:700 10px/1 var(--font-mono,monospace);padding:3px 7px;border-radius:999px;background:rgba(255,255,255,0.09);color:#c7d4e2;}" +
          ".prTag.green{background:rgba(56,201,138,0.18);color:#7fe8b7;}" +
          ".prTag.amber{background:rgba(224,159,62,0.18);color:#f7c774;}" +
          ".prTag.danger{background:rgba(217,83,79,0.20);color:#ff9d99;}" +
          ".prKpiGrid{display:grid;grid-template-columns:1fr 1fr;gap:7px;}" +
          ".prKpi{background:rgba(17,25,36,0.90);border:1px solid rgba(255,255,255,0.11);border-radius:9px;padding:7px 9px;}" +
          ".prKpi span{display:block;font-size:10px;color:#93a6bb;text-transform:uppercase;}" +
          ".prKpi b{display:block;font-size:15px;color:#eef2f6;margin-top:2px;font-family:var(--font-mono,monospace);}" +
          ".prKpi small{display:block;font-size:10px;color:#a9bacb;margin-top:2px;}" +
          ".prNotice{border-radius:9px;padding:8px 10px;font-size:11.5px;line-height:1.38;border:1px solid rgba(224,159,62,0.42);background:rgba(224,159,62,0.12);color:#fae0b2;}" +
          ".prNotice.good{border-color:rgba(56,201,138,0.48);background:rgba(56,201,138,0.14);color:#c9f7e1;}" +
          ".prNotice.danger{border-color:rgba(217,83,79,0.52);background:rgba(217,83,79,0.16);color:#ffd2d0;}" +
          ".prRange{width:100%;accent-color:#e09f3e;cursor:pointer;}" +
          ".prPip{width:10px;height:10px;border-radius:50%;background:#38c98a;display:inline-block;}" +
          ".prPip.spent{background:rgba(255,255,255,0.18);}" +
          "#prHintBar{position:fixed;left:14px;bottom:12px;pointer-events:none;z-index:27;background:rgba(11,16,24,0.82);border:1px solid rgba(255,255,255,0.12);border-radius:999px;padding:5px 12px;font-size:11px;color:#b8c7d6;backdrop-filter:blur(8px);}" +
          "@media(max-width:920px){#prPanel{top:52px;right:8px;width:min(336px,46vw);max-height:calc(100vh - 64px);padding:10px;gap:7px;}#prHintBar{display:none;}}";
        document.head.appendChild(styleEl);
      }

      if (hudRoot && hudRoot.parentNode) hudRoot.parentNode.removeChild(hudRoot);
      hudRoot = document.createElement("div");
      hudRoot.id = "prHud";
      hudRoot.innerHTML =
        '<div id="prTopBar">' +
          '<div class="prBarGroup">' +
            '<span class="prPill amber">18th Floor Detroit Boardroom</span>' +
            '<span class="prPill" id="prCashPill">Cash $0</span>' +
          '</div>' +
          '<div class="prBarGroup">' +
            '<button class="prBtn ptPill" id="prPathTraceBtn" type="button" title="Toggle Progressive GPU Path Tracing [P]">[P] Path Trace</button>' +
            '<button class="prBtn" id="prMuteBtn" type="button">' + (isMuted() ? "SFX Off" : "SFX On") + '</button>' +
            '<button class="prBtn primary" id="prBackBtn" type="button">Back to Garage</button>' +
          '</div>' +
        '</div>' +
        '<div id="prPanel"></div>' +
        '<div id="prHintBar">Drag to Look Around Boardroom  |  Live Deck Updates in Real Time  |  Esc Exit</div>';
      document.body.appendChild(hudRoot);

      const prPtBtn = hudRoot.querySelector("#prPathTraceBtn");
      if (prPtBtn) {
        prPtBtn.addEventListener("click", function () {
          if (pitchPathTracer) pitchPathTracer.toggle();
        });
      }
      hudRoot.querySelector("#prBackBtn").addEventListener("click", function () {
        if (onExitToGarage) onExitToGarage();
      });
      hudRoot.querySelector("#prMuteBtn").addEventListener("click", function () {
        const m = toggleMute();
        const b = hudRoot && hudRoot.querySelector("#prMuteBtn");
        if (b) b.textContent = m ? "SFX Off" : "SFX On";
      });

      renderHud();
    }

    function updatePitchPathTraceHud(ptStatus) {
      const btn = hudRoot && hudRoot.querySelector("#prPathTraceBtn");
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

    function renderHud() {
      if (!hudRoot || !ACT2) return;
      const raw = getSimState();
      if (!raw) return;
      const state = ACT2.ensureAct2State(raw);
      const m = ACT2.buildPitchMetrics(state);
      const sess = state.act2.pitchSession;
      const closedIds = new Set((state.act2.closedRounds || []).map(function (r) { return r.investorId; }));

      const cashPill = hudRoot.querySelector("#prCashPill");
      if (cashPill) {
        cashPill.textContent = "Cash " + fmtMoney(state.cash) + " | Founder " + state.act2.capTable.founderPct.toFixed(1) + "%";
      }

      updatePitchScreenCanvas(state);

      const panel = hudRoot.querySelector("#prPanel");
      if (!panel) return;

      let html = "";
      if (hudNotice) {
        html += '<div class="prNotice ' + (hudNotice.tone || "") + '">' + esc(hudNotice.text) + '</div>';
      }

      if (!sess) {
        html +=
          '<div class="prRow">' +
            '<div><div class="prEyebrow">Detroit Investor Pitch Room</div><strong style="font-size:15px;">Choose Funding Partner</strong></div>' +
            '<span class="prTag green">Ready ' + m.readinessScore + '/100</span>' +
          '</div>' +
          '<div style="font-size:11.5px;color:#a8b8c9;line-height:1.4;">Pitch live audited garage metrics. Hit Conviction 65+ to pull a Term Sheet and fund Act 3!</div>';

        html += ACT2.INVESTORS.map(function (inv) {
          const isClosed = closedIds.has(inv.id);
          const meets = m.readinessScore >= inv.minReadiness;
          return '<div class="prInvCard ' + (isClosed ? "closed" : "") + '">' +
            '<div class="prRow">' +
              '<strong style="font-size:12.5px;color:#eef2f6;">' + esc(inv.shortName) + '</strong>' +
              '<span class="prTag ' + (isClosed ? "green" : "amber") + '">' + esc(inv.badge) + '</span>' +
            '</div>' +
            '<div style="font-size:11px;color:#9eb0c3;">' + esc(inv.instrument) + ' | Bar ' + inv.minReadiness + '</div>' +
            '<div class="prRow" style="margin-top:2px;">' +
              '<span class="prTag ' + (meets ? "green" : "amber") + '">' + (meets ? "Qualified" : "Stretch") + '</span>' +
              '<button class="prBtn ' + (isClosed ? "" : "primary") + '" data-pract="start" data-id="' + inv.id + '" type="button" ' + (isClosed ? "disabled" : "") + ' style="padding:5px 11px;font-size:11px;">' +
                (isClosed ? "Closed" : "Pitch Now") +
              '</button>' +
            '</div>' +
          '</div>';
        }).join("");
      } else if (sess.status === "grilling") {
        const inv = ACT2.INVESTORS.find(function (x) { return x.id === sess.investorId; });
        const q = inv.questions[sess.roundIndex];
        const meterCls = sess.conviction >= ACT2.CONVICTION_TERM_SHEET_MIN ? "green" : sess.conviction < 35 ? "danger" : "";

        html +=
          '<div class="prRow">' +
            '<div>' +
              '<div class="prEyebrow">Round ' + (sess.roundIndex + 1) + ' of ' + sess.totalRounds + ' | Due Diligence</div>' +
              '<strong style="font-size:14.5px;color:#eef2f6;">' + esc(inv.name) + '</strong>' +
            '</div>' +
            '<button class="prBtn" data-pract="abandon" type="button" style="padding:4px 9px;font-size:11px;">Switch</button>' +
          '</div>' +
          '<div>' +
            '<div class="prRow" style="margin-bottom:4px;">' +
              '<span style="font-size:11px;color:#a8b8c9;">Investor Conviction</span>' +
              '<strong style="font-size:12px;color:' + (sess.conviction >= 65 ? "#7fe8b7" : "#f7c774") + ';">' + sess.conviction + ' / 100 (Need 65+)</strong>' +
            '</div>' +
            '<div class="prMeterWrap"><div class="prMeterFill ' + meterCls + '" style="width:' + sess.conviction + '%"></div><div class="prMeterMark"></div></div>' +
          '</div>' +
          '<div class="prQuote">' +
            '<div class="prEyebrow" style="margin-bottom:4px;">' + esc(q.topic) + '</div>' +
            '&ldquo;' + esc(q.prompt) + '&rdquo;' +
          '</div>';

        html += q.options.map(function (opt, idx) {
          let tag = '<span class="prTag">DISCIPLINED</span>';
          if (opt.kind === "metric_proof") {
            const ok = Number(m[opt.metricKey] || 0) >= opt.threshold;
            tag = '<span class="prTag ' + (ok ? "green" : "danger") + '">AUDITED METRIC (' + (ok ? "PASSES" : "LOW") + ')</span>';
          } else if (opt.kind === "bluff") {
            tag = '<span class="prTag amber">BOLD CLAIM (DD RISK)</span>';
          }
          return '<button class="prChoice" data-pract="answer" data-idx="' + idx + '" type="button">' +
            '<div>' + tag + '</div>' +
            '<span style="font-size:12px;font-weight:600;line-height:1.35;">' + esc(opt.label) + '</span>' +
          '</button>';
        }).join("");
      } else if (sess.status === "term_sheet" && sess.termSheet) {
        const inv = ACT2.INVESTORS.find(function (x) { return x.id === sess.investorId; });
        const ts = sess.termSheet;
        if (!tsDraft || tsDraft.investorId !== inv.id) {
          tsDraft = {
            investorId: inv.id,
            checkSize: ts.checkSize,
            equityPct: ts.equityPct,
            aprPct: ts.aprPct,
            rebatePerUnit: ts.rebatePerUnit
          };
        }
        const pips = Array.from({ length: ts.maxPatience }, function (_, i) {
          return '<span class="prPip ' + (i < ts.patience ? "" : "spent") + '"></span>';
        }).join(" ");

        let slidersHtml = "";
        if (inv.type === "debt") {
          slidersHtml =
            '<div class="prInvCard">' +
              '<div class="prRow"><span style="font-size:11px;">Principal</span><strong style="font-size:12px;color:#f7c774;">' + fmtMoney(tsDraft.checkSize) + '</strong></div>' +
              '<input class="prRange" type="range" min="' + inv.minCheck + '" max="' + inv.maxCheck + '" step="5000" value="' + tsDraft.checkSize + '" data-prts="checkSize">' +
              '<div class="prRow"><span style="font-size:11px;">Counter APR</span><strong style="font-size:12px;color:#57bce8;">' + Number(tsDraft.aprPct).toFixed(1) + '%</strong></div>' +
              '<input class="prRange" type="range" min="' + (inv.minAprPct - 1.0) + '" max="' + inv.maxAprPct + '" step="0.2" value="' + tsDraft.aprPct + '" data-prts="aprPct">' +
            '</div>';
        } else if (inv.type === "oem_advance") {
          slidersHtml =
            '<div class="prInvCard">' +
              '<div class="prRow"><span style="font-size:11px;">Advance Size</span><strong style="font-size:12px;color:#f7c774;">' + fmtMoney(tsDraft.checkSize) + '</strong></div>' +
              '<input class="prRange" type="range" min="' + inv.minCheck + '" max="' + inv.maxCheck + '" step="5000" value="' + tsDraft.checkSize + '" data-prts="checkSize">' +
              '<div class="prRow"><span style="font-size:11px;">Unit Rebate</span><strong style="font-size:12px;color:#57bce8;">$' + tsDraft.rebatePerUnit + '/u</strong></div>' +
              '<input class="prRange" type="range" min="10" max="20" step="1" value="' + tsDraft.rebatePerUnit + '" data-prts="rebatePerUnit">' +
            '</div>';
        } else {
          slidersHtml =
            '<div class="prInvCard">' +
              '<div class="prRow"><span style="font-size:11px;">Check Size</span><strong style="font-size:12px;color:#f7c774;">' + fmtMoney(tsDraft.checkSize) + '</strong></div>' +
              '<input class="prRange" type="range" min="' + inv.minCheck + '" max="' + inv.maxCheck + '" step="5000" value="' + tsDraft.checkSize + '" data-prts="checkSize">' +
              '<div class="prRow"><span style="font-size:11px;">Counter Equity %</span><strong style="font-size:12px;color:#7fe8b7;">' + Number(tsDraft.equityPct).toFixed(1) + '%</strong></div>' +
              '<input class="prRange" type="range" min="' + Math.max(2, inv.minEquityPct - 4) + '" max="' + inv.maxEquityPct + '" step="0.5" value="' + tsDraft.equityPct + '" data-prts="equityPct">' +
            '</div>';
        }

        html +=
          '<div class="prRow">' +
            '<div>' +
              '<div class="prEyebrow" style="color:#7fe8b7;">LIVE TERM SHEET | CONVICTION ' + sess.conviction + '/100</div>' +
              '<strong style="font-size:14.5px;color:#eef2f6;">' + esc(inv.name) + '</strong>' +
            '</div>' +
            '<div style="display:flex;align-items:center;gap:5px;">' + pips + '</div>' +
          '</div>' +
          '<div class="prKpiGrid">' +
            '<div class="prKpi"><span>Wire Amount</span><b style="color:#7fe8b7;">' + fmtMoney(ts.checkSize) + '</b><small>' + esc(ts.instrument) + '</small></div>' +
            (inv.type === "debt"
              ? '<div class="prKpi"><span>Rate / Dilution</span><b>' + ts.aprPct + '% APR</b><small>0% Equity | $' + ts.dailyPayment + '/d</small></div>'
              : inv.type === "oem_advance"
                ? '<div class="prKpi"><span>Rebate Terms</span><b>$' + ts.rebatePerUnit + '/unit</b><small>0% Equity | ' + ts.rebateUnits + 'u</small></div>'
                : '<div class="prKpi"><span>Equity / Cap</span><b style="color:#f7c774;">' + ts.equityPct + '%</b><small>Cap: ' + fmtMoney(ts.valuationCap) + '</small></div>') +
          '</div>' +
          slidersHtml +
          '<div class="prQuote">' + esc(ts.negotiationNotes[0] || "") + '</div>' +
          '<div style="display:flex;flex-direction:column;gap:7px;">' +
            '<button class="prBtn emerald" data-pract="close" type="button" style="padding:10px 12px;font-size:12.5px;">Sign Term Sheet &amp; Wire Funds (' + fmtMoney(ts.checkSize) + ')</button>' +
            '<button class="prBtn" data-pract="counter" type="button">Submit Counter-Offer</button>' +
          '</div>';
      } else if (sess.status === "closed") {
        html +=
          '<div class="prEyebrow" style="color:#7fe8b7;">WIRE CONFIRMED | DEAL CLOSED</div>' +
          '<strong style="font-size:15px;color:#eef2f6;">Funds from ' + esc(sess.investorName) + ' wired!</strong>' +
          '<div class="prQuote">Cash Balance: ' + fmtMoney(state.cash) + ' | Founder Ownership: ' + state.act2.capTable.founderPct.toFixed(1) + '% | Act 3 Industrial Factory Lease is unlocked!</div>' +
          '<div style="display:flex;flex-direction:column;gap:7px;">' +
            (!state.act2.act3FactoryLeaseSigned
              ? '<button class="prBtn emerald" data-pract="sign_lease" type="button" style="padding:10px 12px;">Sign Act 3 Factory Lease ($12,000)</button>'
              : '<button class="prBtn emerald" data-pract="enter_factory" type="button" style="padding:10px 12px;">Enter Act 3+ Factory Floor</button>') +
            '<button class="prBtn" data-pract="abandon" type="button">Pitch Another Investor</button>' +
          '</div>';
      } else {
        html +=
          '<div class="prEyebrow" style="color:#ff9d99;">PITCH ENDED | CONVICTION ' + sess.conviction + '/100</div>' +
          '<strong style="font-size:14.5px;color:#eef2f6;">' + esc(sess.investorName) + ' ' + (sess.status === "walked" ? "Walked Away" : "Passed") + '</strong>' +
          '<div class="prQuote">' + esc((sess.termSheet && sess.termSheet.negotiationNotes[0]) || "Build more shipped traction and avoid bluffing during due diligence.") + '</div>' +
          '<button class="prBtn primary" data-pract="abandon" type="button">Choose Another Investor</button>';
      }

      panel.innerHTML = html;

      // Wire sliders
      panel.querySelectorAll("input[data-prts]").forEach(function (inp) {
        inp.addEventListener("input", function () {
          const field = inp.getAttribute("data-prts");
          if (!tsDraft) tsDraft = {};
          tsDraft[field] = Number(inp.value);
          renderHud();
        });
      });

      // Wire buttons
      panel.querySelectorAll("[data-pract]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          const act = btn.getAttribute("data-pract");
          const cur = ACT2.ensureAct2State(getSimState());

          if (act === "start") {
            const res = ACT2.startPitch(cur, btn.getAttribute("data-id"));
            tsDraft = null;
            if (res.ok) {
              hudNotice = { text: res.session.openingNote, tone: "" };
              triggerReaction(res.session.conviction >= 42 ? "good" : "neutral");
              setSimState(res.state);
              playSfx("sfx_metal_pick");
              if (root.EPIPHANY_AUDIO_SPATIAL && root.EPIPHANY_AUDIO_SPATIAL.playBoardroomCue) {
                root.EPIPHANY_AUDIO_SPATIAL.playBoardroomCue("coffee_clink");
              }
              renderHud();
            } else {
              hudNotice = { text: res.reason, tone: "danger" };
              renderHud();
            }
            return;
          }
          if (act === "answer") {
            const idx = parseInt(btn.getAttribute("data-idx"), 10);
            const res = ACT2.answerQuestion(cur, idx);
            tsDraft = null;
            if (res.ok) {
              const e = res.lastEntry;
              hudNotice = {
                text: e.verdictTag + " (" + (e.delta >= 0 ? "+" : "") + e.delta + "): " + e.reply,
                tone: e.delta > 0 ? "good" : "danger"
              };
              if (res.session.status === "term_sheet") {
                triggerReaction("term_sheet");
                playSfx("sfx_eureka");
                if (root.EPIPHANY_AUDIO_SPATIAL && root.EPIPHANY_AUDIO_SPATIAL.playBoardroomCue) {
                  root.EPIPHANY_AUDIO_SPATIAL.playBoardroomCue("coffee_clink");
                }
              } else if (e.delta > 0) {
                triggerReaction("good");
                playSfx("sfx_order_chime");
                if (root.EPIPHANY_AUDIO_SPATIAL && root.EPIPHANY_AUDIO_SPATIAL.playBoardroomCue) {
                  root.EPIPHANY_AUDIO_SPATIAL.playBoardroomCue("coffee_clink");
                }
              } else {
                triggerReaction("bluff");
                playSfx("sfx_ratchet");
                if (root.EPIPHANY_AUDIO_SPATIAL && root.EPIPHANY_AUDIO_SPATIAL.playBoardroomCue) {
                  root.EPIPHANY_AUDIO_SPATIAL.playBoardroomCue("pen_click");
                }
              }
              setSimState(res.state);
              renderHud();
            }
            return;
          }
          if (act === "counter") {
            const res = ACT2.negotiateTermSheet(cur, tsDraft || {});
            tsDraft = null;
            if (res.ok) {
              const note = res.session.termSheet ? res.session.termSheet.negotiationNotes[0] : "";
              hudNotice = { text: note, tone: res.outcome === "walked" ? "danger" : res.outcome === "accepted" ? "good" : "" };
              triggerReaction(res.outcome === "accepted" ? "good" : "bluff");
              setSimState(res.state);
              playSfx(res.outcome === "accepted" ? "sfx_metal_fit" : "sfx_ratchet");
              if (root.EPIPHANY_AUDIO_SPATIAL && root.EPIPHANY_AUDIO_SPATIAL.playBoardroomCue) {
                root.EPIPHANY_AUDIO_SPATIAL.playBoardroomCue("pen_click");
              }
              renderHud();
            }
            return;
          }
          if (act === "close") {
            const res = ACT2.closeRound(cur);
            tsDraft = null;
            if (res.ok) {
              hudNotice = {
                text: "WIRED " + fmtMoney(res.closedRound.checkSize) + " from " + res.closedRound.name + "! Act 3 Industrial Factory Lease unlocked.",
                tone: "good"
              };
              triggerReaction("closed");
              setSimState(res.state);
              playSfx("sfx_eureka");
              renderHud();
            }
            return;
          }
          if (act === "sign_lease") {
            const res = ACT2.unlockAct3FactoryLease(cur);
            if (res.ok) {
              hudNotice = { text: "Act 3 Industrial Factory Lease signed! 2,500 sq ft Detroit Flex Bay unlocked.", tone: "good" };
              setSimState(res.state);
              playSfx("sfx_eureka");
              renderHud();
            } else {
              hudNotice = { text: res.reason, tone: "danger" };
              renderHud();
            }
            return;
          }
          if (act === "enter_factory") {
            if (onExitToGarage) onExitToGarage();
            onEnterFactoryFloor();
            return;
          }
          if (act === "abandon") {
            const res = ACT2.abandonPitch(cur);
            tsDraft = null;
            hudNotice = null;
            triggerReaction("neutral");
            setSimState(res.state);
            playSfx("sfx_metal_pick");
            renderHud();
            return;
          }
        });
      });
    }

    // ===================== Input Binding =====================
    function bindInputEvents() {
      const dom = renderer.domElement;
      listen(dom, "mousedown", function (e) {
        if (!mounted || e.button !== 0) return;
        dragging = true;
        dragStartX = e.clientX;
        dragStartY = e.clientY;
      });
      listen(window, "mousemove", function (e) {
        if (!mounted || !dragging) return;
        const dx = e.clientX - dragStartX;
        const dy = e.clientY - dragStartY;
        dragStartX = e.clientX;
        dragStartY = e.clientY;
        camYawOffset = Math.max(-0.55, Math.min(0.55, camYawOffset - dx * 0.0025));
        camPitchOffset = Math.max(-0.22, Math.min(0.24, camPitchOffset - dy * 0.0022));
      });
      listen(window, "mouseup", function () { dragging = false; });
      listen(window, "keydown", function (e) {
        if (!mounted) return;
        const tag = e.target && e.target.tagName ? e.target.tagName.toLowerCase() : "";
        if (tag === "input" || tag === "textarea") return;
        if (e.key === "Escape") {
          e.preventDefault();
          if (onExitToGarage) onExitToGarage();
          return;
        }
        if (e.key.toLowerCase() === "p" && pitchPathTracer) {
          e.preventDefault();
          pitchPathTracer.toggle();
        }
      });
      listen(window, "resize", function () {
        if (!mounted || !camera) return;
        camera.aspect = window.innerWidth / window.innerHeight;
        camera.updateProjectionMatrix();
        if (pitchLookdev) pitchLookdev.setSize(window.innerWidth, window.innerHeight);
        else if (pitchComposer) pitchComposer.setSize(window.innerWidth, window.innerHeight);
      });
    }

    // ===================== Unified 35mm DSLR Lookdev (SSAO + Bokeh DoF + 4x MSAA HDR) =====================
    const BoardroomAcesShader = {
      uniforms: {
        tDiffuse: { value: null },
        uExposure: { value: 0.94 }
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
        "  col = clamp(mix(col, col * col * (3.0 - 2.0 * col), 0.18), 0.0, 1.0);",
        "  vec2 vc = (vUv - 0.5) * vec2(1.16, 1.0);",
        "  float vig = 1.0 - smoothstep(0.44, 1.14, dot(vc, vc) * 1.42) * 0.20;",
        "  col *= vig;",
        "  col = pow(max(col, vec3(0.0)), vec3(1.0 / 2.2));",
        "  gl_FragColor = vec4(col, 1.0);",
        "}"
      ].join("\n")
    };

    function disposePitchPostProcessing() {
      if (pitchLookdev) {
        pitchLookdev.dispose();
        pitchLookdev = null;
        pitchComposer = null;
        pitchBloomPass = null;
        pitchAcesPass = null;
        msaaSamplesActive = 0;
        return;
      }
      if (pitchBloomPass) {
        if (pitchBloomPass.dispose) pitchBloomPass.dispose();
        if (pitchBloomPass.basic && pitchBloomPass.basic.dispose) pitchBloomPass.basic.dispose();
        if (pitchBloomPass.compositeMaterial && pitchBloomPass.compositeMaterial.dispose) pitchBloomPass.compositeMaterial.dispose();
        if (pitchBloomPass.materialHighPassFilter && pitchBloomPass.materialHighPassFilter.dispose) pitchBloomPass.materialHighPassFilter.dispose();
        if (pitchBloomPass.separableBlurMaterials) {
          for (let i = 0; i < pitchBloomPass.separableBlurMaterials.length; i++) {
            if (pitchBloomPass.separableBlurMaterials[i] && pitchBloomPass.separableBlurMaterials[i].dispose) {
              pitchBloomPass.separableBlurMaterials[i].dispose();
            }
          }
        }
        pitchBloomPass = null;
      }
      if (pitchAcesPass) {
        if (pitchAcesPass.material && pitchAcesPass.material.dispose) pitchAcesPass.material.dispose();
        pitchAcesPass = null;
      }
      if (pitchComposer) {
        if (pitchComposer.copyPass && pitchComposer.copyPass.material && pitchComposer.copyPass.material.dispose) {
          pitchComposer.copyPass.material.dispose();
        }
        if (pitchComposer.renderTarget1) pitchComposer.renderTarget1.dispose();
        if (pitchComposer.renderTarget2) pitchComposer.renderTarget2.dispose();
        pitchComposer = null;
      }
      msaaSamplesActive = 0;
    }

    function initPitchPostProcessing() {
      disposePitchPostProcessing();
      const LOOKDEV = root.EPIPHANY_LOOKDEV || null;
      const pr = Math.min(window.devicePixelRatio || 1, 1.5);
      renderer.setPixelRatio(pr);
      if (LOOKDEV && LOOKDEV.createCameraOpticsPipeline) {
        pitchLookdev = LOOKDEV.createCameraOpticsPipeline({
          THREE: THREE,
          renderer: renderer,
          scene: scene,
          camera: camera,
          width: window.innerWidth,
          height: window.innerHeight,
          pixelRatio: pr,
          preset: "boardroom",
          overrides: {
            dof: { focusDistance: 3.1, apertureRange: 1.40 },
            grade: { exposure: 0.96 }
          }
        });
        if (pitchLookdev) {
          pitchComposer = pitchLookdev.composer;
          pitchBloomPass = pitchLookdev.bloomPass;
          pitchAcesPass = pitchLookdev.gradePass;
          msaaSamplesActive = pitchLookdev.msaaSamples || 0;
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
      pitchComposer = new THREE.EffectComposer(renderer, target);
      pitchComposer.setPixelRatio(pr);
      pitchComposer.setSize(window.innerWidth, window.innerHeight);

      pitchComposer.addPass(new THREE.RenderPass(scene, camera));
      pitchBloomPass = new THREE.UnrealBloomPass(
        new THREE.Vector2(Math.floor(window.innerWidth * 0.5), Math.floor(window.innerHeight * 0.5)),
        0.06,
        0.32,
        2.60
      );
      pitchComposer.addPass(pitchBloomPass);

      pitchAcesPass = new THREE.ShaderPass(BoardroomAcesShader);
      pitchAcesPass.renderToScreen = true;
      pitchComposer.addPass(pitchAcesPass);

      renderer.toneMapping = THREE.NoToneMapping;
      renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
    }

    // ===================== Mount & Guaranteed +0/+0 Leak Unmount =====================
    function mount(optionalInvestorId) {
      if (mounted) return;
      mounted = true;

      // Save host renderer settings verbatim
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
      renderer.toneMappingExposure = 0.94;
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = THREE.PCFShadowMap;
      renderer.shadowMap.autoUpdate = true;

      scene = new THREE.Scene();
      scene.background = new THREE.Color(0x0d121c);
      scene.fog = new THREE.FogExp2(0x161822, 0.010);

      camera = new THREE.PerspectiveCamera(48, window.innerWidth / window.innerHeight, 0.08, 110);
      camCurrentPos = new THREE.Vector3().fromArray(BOARDROOM_DEFAULTS.camPos);
      camCurrentLook = new THREE.Vector3().fromArray(BOARDROOM_DEFAULTS.lookAt);
      camTargetPos = camCurrentPos.clone();
      camTargetLook = camCurrentLook.clone();
      camOverride = null;
      camYawOffset = 0;
      camPitchOffset = 0;
      reactionKind = "neutral";
      reactionTimer = 0;
      hudNotice = null;
      tsDraft = null;

      pmremTarget = buildBoardroomPMREM();
      scene.environment = pmremTarget.texture;

      // Authentic Detroit 18th-Floor Overcast Window Key + Warm Architectural Interior Fill Rig:
      // Strong cool overcast window directional falloff matching the Detroit skyline outside + warm interior pendant modeling!
      const hemi = new THREE.HemisphereLight(0xa2bee4, 0x241a12, 0.28);
      scene.add(hemi);

      // Primary cool overcast Detroit window key light raking cleanly through floor-to-ceiling glass curtain wall!
      const dirSun = new THREE.DirectionalLight(0xd8e8ff, 2.85);
      dirSun.position.set(3.4, 4.8, -6.2);
      if (root.EPIPHANY_LOOKDEV && root.EPIPHANY_LOOKDEV.applyCleanShadowBias) {
        root.EPIPHANY_LOOKDEV.applyCleanShadowBias(dirSun, 2048, {
          near: 1.0,
          far: 18.0,
          left: -3.4,
          right: 3.4,
          top: 3.0,
          bottom: -3.0,
          bias: -0.00048,
          normalBias: 0.030,
          radius: 2.5
        });
      } else {
        dirSun.castShadow = true;
        dirSun.shadow.mapSize.set(2048, 2048);
        dirSun.shadow.camera.near = 1.0;
        dirSun.shadow.camera.far = 18.0;
        dirSun.shadow.camera.left = -3.4;
        dirSun.shadow.camera.right = 3.4;
        dirSun.shadow.camera.top = 3.0;
        dirSun.shadow.camera.bottom = -3.0;
        dirSun.shadow.bias = -0.00048;
        dirSun.shadow.normalBias = 0.030;
      }
      sunsetDirLight = dirSun;
      scene.add(dirSun);

      // Soft cool overcast skylight wrap from left-center curtain wall giving natural cool-side facial & wool-suit falloff
      const windowCoolFill = new THREE.DirectionalLight(0xc2daf8, 0.72);
      windowCoolFill.position.set(-3.6, 3.2, -5.0);
      scene.add(windowCoolFill);

      // Sculpted warm interior 3/4 Rembrandt fill from overhead linear brass pendant (cool window key vs warm interior depth!)
      const pendantKey = new THREE.PointLight(0xffd8a4, 6.4, 8.2, 2.0);
      pendantKey.position.set(1.25, 2.38, 1.45);
      scene.add(pendantKey);

      // Focused tight museum spotlight carving metallic highlights purely on the machined ThermoLock-82 prototype
      const protoSpot = new THREE.PointLight(0xfff4e2, 5.6, 2.1, 2.0);
      protoSpot.position.set(-0.14, 1.48, 0.44);
      scene.add(protoSpot);

      // Soft cool slate-blue rim bounce repositioned forward/low so ZERO circular point-light specular orb hits the wall screen!
      const screenGlow = new THREE.PointLight(0x62a8e0, 3.6, 6.4, 2.0);
      screenGlow.position.set(-1.65, 1.48, -0.45);
      scene.add(screenGlow);

      // Optionally start pitch with a specific investor if requested
      if (optionalInvestorId && ACT2) {
        const cur = ACT2.ensureAct2State(getSimState());
        const existing = cur.act2.pitchSession;
        if (!existing || existing.investorId !== optionalInvestorId || existing.status === "passed" || existing.status === "walked") {
          const res = ACT2.startPitch(cur, optionalInvestorId);
          if (res.ok) {
            hudNotice = { text: res.session.openingNote, tone: "" };
            setSimState(res.state);
          }
        }
      }

      buildEnvironment();
      buildInvestors();
      loadAct2BoardroomProps();
      if (root.EPIPHANY_LOOKDEV && root.EPIPHANY_LOOKDEV.applyMaxAnisotropy) {
        root.EPIPHANY_LOOKDEV.applyMaxAnisotropy(scene, renderer);
      }
      injectHud();
      bindInputEvents();
      initPitchPostProcessing();

      const PERF = getPerfApi();
      if (PERF) {
        pitchShadowScheduler = PERF.createShadowMapScheduler(renderer, { interval: 3 });
        pitchPerfGovernor = PERF.createAdaptivePerfGovernor({
          maxDpr: 1.5,
          minDpr: 1.0,
          onScaleChange: function (nextDpr) {
            if (!mounted) return;
            renderer.setPixelRatio(nextDpr);
            if (pitchLookdev && pitchLookdev.setSize) {
              pitchLookdev.setSize(window.innerWidth, window.innerHeight);
            } else if (pitchComposer && pitchComposer.setPixelRatio) {
              pitchComposer.setPixelRatio(nextDpr);
            }
          }
        });
        PERF.registerActiveScene("boardroom", {
          renderer: renderer,
          governor: pitchPerfGovernor,
          shadowScheduler: pitchShadowScheduler
        });
      }

      const LOOKDEV = root.EPIPHANY_LOOKDEV || null;
      pitchPathTracer = (LOOKDEV && LOOKDEV.createHybridPathTracer && root.THREE_PT)
        ? LOOKDEV.createHybridPathTracer({
            THREE: THREE,
            THREE_PT: root.THREE_PT,
            renderer: renderer,
            scene: scene,
            camera: camera,
            preset: "boardroom",
            hdrUrl: "assets/ibl/ibl_detroit_boardroom.hdr",
            bounces: 5,
            transmissiveBounces: 8,
            filterGlossyFactor: 0.45,
            maxSamples: 128,
            enableDenoise: true,
            onStatusChange: updatePitchPathTraceHud
          })
        : null;

      camera.position.copy(camCurrentPos);
      camera.lookAt(camCurrentLook);
      if (root.EPIPHANY_AUDIO_SPATIAL && root.EPIPHANY_AUDIO_SPATIAL.setScene) {
        root.EPIPHANY_AUDIO_SPATIAL.setScene("boardroom");
      }
    }

    function unmount() {
      if (!mounted) return;
      mounted = false;
      if (root.EPIPHANY_AUDIO_SPATIAL && root.EPIPHANY_AUDIO_SPATIAL.getStatus && root.EPIPHANY_AUDIO_SPATIAL.getStatus().scene === "boardroom") {
        root.EPIPHANY_AUDIO_SPATIAL.setScene("garage");
      }
      clearEvents();
      if (pitchShadowScheduler) {
        pitchShadowScheduler.dispose();
        pitchShadowScheduler = null;
      }
      pitchPerfGovernor = null;
      if (pitchPathTracer) {
        pitchPathTracer.disable();
        pitchPathTracer = null;
      }
      disposePitchPostProcessing();
      dragging = false;
      camOverride = null;

      clearInvestors();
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
      proceduralTableFallbackGroup = null;
      boardroomAoPlaneGeo = null;
      boardroomTableAoMat = null;
      boardroomFloorAoMat = null;
      if (prototypeAnchor) {
        while (prototypeAnchor.children.length) prototypeAnchor.remove(prototypeAnchor.children[0]);
      }
      prototypeAnchor = null;
      prototypeObj = null;

      if (hudRoot && hudRoot.parentNode) hudRoot.parentNode.removeChild(hudRoot);
      hudRoot = null;
      if (styleEl && styleEl.parentNode) styleEl.parentNode.removeChild(styleEl);
      styleEl = null;

      if (sunsetDirLight && sunsetDirLight.shadow && sunsetDirLight.shadow.map) {
        if (sunsetDirLight.shadow.map.depthTexture) {
          sunsetDirLight.shadow.map.depthTexture.dispose();
          sunsetDirLight.shadow.map.depthTexture = null;
        }
        sunsetDirLight.shadow.map.dispose();
        sunsetDirLight.shadow.map = null;
      }
      sunsetDirLight = null;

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

      pitchScreenCanvas = null;
      pitchScreenCtx = null;
      pitchScreenTex = null;
      scene = null;
      camera = null;

      // Restore host renderer verbatim so Garage EffectComposer & encoding stay untouched
      renderer.setRenderTarget(null);
      if (prevPixelRatio !== null && renderer.setPixelRatio) renderer.setPixelRatio(prevPixelRatio);
      if (prevToneMapping !== null) renderer.toneMapping = prevToneMapping;
      if (prevToneMappingExposure !== null) renderer.toneMappingExposure = prevToneMappingExposure;
      if (prevOutputColorSpace !== null) renderer.outputColorSpace = prevOutputColorSpace;
      if (prevShadowAutoUpdate !== null) renderer.shadowMap.autoUpdate = prevShadowAutoUpdate;
      if (prevShadowType !== null) renderer.shadowMap.type = prevShadowType;
      renderer.shadowMap.needsUpdate = true;
    }

    // The seated poses are baked into crew_workers.glb (tools/blender/human_poses.py), so the arms
    // need no pose offsets here. "table" marks an arm whose hand rests on the tabletop: only those
    // arms counter-rotate against the torso lean, to keep the hand on the surface.
    const EXEC_POSE_L = [
      { ax: 0, ay: 0, az: 0, fx: 0, fy: 0, table: true },
      { ax: 0, ay: 0, az: 0, fx: 0, fy: 0, table: false },
      { ax: 0, ay: 0, az: 0, fx: 0, fy: 0, table: false }
    ];
    const EXEC_POSE_R = [
      { ax: 0, ay: 0, az: 0, fx: 0, fy: 0, table: true },
      { ax: 0, ay: 0, az: 0, fx: 0, fy: 0, table: false },
      { ax: 0, ay: 0, az: 0, fx: 0, fy: 0, table: true }
    ];
    let _renderPitchDt = 0;
    let _renderPitchElapsed = 0;
    let _renderPitchIsTermSheet = false;

    function renderPitchRaster() {
      if (pitchLookdev) {
        let targetFocus = _renderPitchIsTermSheet ? 2.75 : 3.12;
        if (camOverride) {
          targetFocus = Math.max(0.8, Math.min(6.0, Math.hypot(
            camOverride.pos[0] - camOverride.look[0],
            camOverride.pos[1] - camOverride.look[1],
            camOverride.pos[2] - camOverride.look[2]
          )));
        }
        pitchLookdev.setFocus(targetFocus, 1.38);
        pitchLookdev.render(_renderPitchDt, _renderPitchElapsed);
      } else if (pitchComposer) {
        pitchComposer.render();
      } else {
        renderer.render(scene, camera);
      }
    }

    // ===================== Per-Frame Investor Reactions & Render Tick =====================
    function tickAndRender(dt, elapsed) {
      if (!mounted || !scene || !camera) return;
      const frameT0 = typeof performance !== "undefined" ? performance.now() : 0;
      if (dt > 0) fpsAvg = fpsAvg * 0.90 + (1 / dt) * 0.10;

      const raw = getSimState();
      const s = raw && ACT2 ? ACT2.ensureAct2State(raw) : null;
      const sess = s ? s.act2.pitchSession : null;
      const conviction = sess ? sess.conviction : 48;
      const isTermSheet = sess && (sess.status === "term_sheet" || sess.status === "closed");
      const isLow = sess && (conviction < 35 || sess.status === "passed" || sess.status === "walked");

      if (reactionTimer > 0) {
        reactionTimer = Math.max(0, reactionTimer - dt);
        if (reactionTimer === 0) reactionKind = "neutral";
      }

      // Smooth subtle camera framing: glides gently closer on Term Sheet close while keeping screen + all 3 investors framed!
      if (isTermSheet) {
        camTargetPos.set(0.24, 1.50, 2.26);
        camTargetLook.set(-0.42, 1.24, -1.20);
      } else {
        camTargetPos.set(BOARDROOM_DEFAULTS.camPos[0], BOARDROOM_DEFAULTS.camPos[1], BOARDROOM_DEFAULTS.camPos[2]);
        camTargetLook.set(BOARDROOM_DEFAULTS.lookAt[0], BOARDROOM_DEFAULTS.lookAt[1], BOARDROOM_DEFAULTS.lookAt[2]);
      }
      const ptActive = !!(pitchPathTracer && pitchPathTracer.isEnabled());
      if (ptActive && !dragging && camCurrentPos.distanceToSquared(camTargetPos) < 0.04) {
        camCurrentPos.copy(camTargetPos);
        camCurrentLook.copy(camTargetLook);
      } else {
        camCurrentPos.lerp(camTargetPos, Math.min(1, dt * 3.0));
        camCurrentLook.lerp(camTargetLook, Math.min(1, dt * 3.0));
      }

      if (camOverride) {
        camera.position.set(camOverride.pos[0], camOverride.pos[1], camOverride.pos[2]);
        camera.lookAt(camOverride.look[0], camOverride.look[1], camOverride.look[2]);
      } else {
        camera.position.set(
          camCurrentPos.x + (ptActive ? 0 : Math.sin(elapsed * 0.35) * 0.015),
          camCurrentPos.y + (ptActive ? 0 : Math.cos(elapsed * 0.45) * 0.008),
          camCurrentPos.z
        );
        const lookX = camCurrentLook.x + camYawOffset * 2.2;
        const lookY = camCurrentLook.y + camPitchOffset * 1.4;
        camera.lookAt(lookX, lookY, camCurrentLook.z);
      }

      // Subtle executive glint rotation on the machined ThermoLock-82 prototype on the table
      if (prototypeObj) {
        prototypeObj.rotation.y = 0.55 + Math.sin(elapsed * 0.45) * 0.18;
      }

      // Animate all 3 seated Detroit executives with lifelike asynchronous breathing, boardroom gaze saccades & gestures!
      for (let i = 0; i < investorActors.length; i++) {
        const a = investorActors[i];
        const breathRad = elapsed * (Math.PI * 2.0) * (a.breathHz || 0.25) + a.phase;
        const breath = Math.sin(breathRad) * 0.5 + 0.5;
        const swayRad = elapsed * (Math.PI * 2.0) * (a.swayHz || 0.09) + a.phase * 1.3;

        // Target lean: eager forward lean when Conviction >= 65 or Term Sheet; skeptical lean back on bluff/low
        let desiredLean = 0.03;
        if (isTermSheet || conviction >= ACT2.CONVICTION_TERM_SHEET_MIN) desiredLean = 0.16;
        else if (isLow) desiredLean = -0.12;
        if (reactionKind === "bluff" && reactionTimer > 0) desiredLean = -0.15;
        if ((reactionKind === "good" || reactionKind === "term_sheet" || reactionKind === "closed") && reactionTimer > 0) {
          desiredLean = 0.19;
        }

        a.currentLean += (desiredLean - a.currentLean) * Math.min(1, dt * 3.8);
        const microSway = Math.sin(swayRad) * 0.018 + Math.sin(swayRad * 1.9 + a.phase) * 0.008;
        if (a.torso) {
          a.torso.rotation.x = a.currentLean + breath * 0.015;
          a.torso.rotation.y = Math.sin(swayRad * 1.25) * 0.028;
          a.torso.rotation.z = microSway;
        }

        // Realistic boardroom gaze saccades with natural 2.1-4.4s holds:
        // glance between ThermoLock-82 prototype on walnut table, 4K Wall Pitch Screen, founder, & co-investors!
        a.gazeHold -= dt;
        if (a.gazeHold <= 0) {
          a.gazeStep = (a.gazeStep + 1) % 5;
          a.gazeHold = 2.1 + ((a.gazeStep * 7 + i * 3) % 5) * 0.55;
          const idxG = (a.gazeStep + i) % 5;
          if (idxG === 0) { a.gazeTargetYaw = 0.02; a.gazeTargetPitch = 0.00; }
          else if (idxG === 1) { a.gazeTargetYaw = -0.08; a.gazeTargetPitch = 0.14; }
          else if (idxG === 2) { a.gazeTargetYaw = -0.32; a.gazeTargetPitch = -0.05; }
          else if (idxG === 3) { a.gazeTargetYaw = i === 0 ? 0.22 : -0.18; a.gazeTargetPitch = 0.02; }
          else { a.gazeTargetYaw = 0.05; a.gazeTargetPitch = 0.09; }
        }
        const saccadeLerp = Math.min(1, dt * 4.5);
        a.gazeCurYaw += (a.gazeTargetYaw - a.gazeCurYaw) * saccadeLerp;
        a.gazeCurPitch += (a.gazeTargetPitch - a.gazeCurPitch) * saccadeLerp;

        if (a.head) {
          let headPitch = a.gazeCurPitch - breath * 0.007;
          let headYaw = a.gazeCurYaw;
          let headRoll = -microSway * 0.7;

          if (reactionKind === "bluff" && reactionTimer > 0) {
            // Measured skeptical head-shake when founder is caught bluffing
            headYaw = Math.sin(reactionTimer * 11.5 + i * 0.6) * Math.min(1.0, reactionTimer * 1.4) * 0.24;
            headPitch = -0.05;
            headRoll = 0.04;
          } else if ((reactionKind === "good" || reactionKind === "term_sheet" || reactionKind === "closed") && reactionTimer > 0) {
            // Natural approving nod pulse with damped decay
            headPitch = 0.06 + Math.sin(reactionTimer * 9.5 + i * 0.5) * Math.min(1.0, reactionTimer * 1.5) * 0.13;
            headYaw = a.gazeCurYaw * 0.35;
          } else if (isTermSheet || conviction >= ACT2.CONVICTION_TERM_SHEET_MIN) {
            // Occasional slow attentive nods at high conviction (non-metronome!)
            const nodPulse = Math.max(0, Math.sin(elapsed * 1.35 + a.phase) - 0.55) * 2.2;
            headPitch = a.gazeCurPitch * 0.6 + 0.04 + Math.sin(elapsed * 5.2 + a.phase) * 0.05 * nodPulse;
          }

          a.head.rotation.x = headPitch;
          a.head.rotation.y = headYaw;
          a.head.rotation.z = headRoll;
        }

        // Subtle natural seated shoulder breathing & relaxed forearms/palms resting FLUSH ON the walnut tabletop (y = 0.750m)!
        // Asymmetric executive poses (left beside notepad, center near mug/notepad, right attentive beside notepad) + lean-compensated wrists!
        const eager = isTermSheet || conviction >= ACT2.CONVICTION_TERM_SHEET_MIN;
        const g1 = Math.sin(elapsed * 1.05 + a.phase) * Math.sin(elapsed * 0.38 + a.phase * 1.6);
        const g2 = Math.cos(elapsed * 0.98 + a.phase * 0.8) * Math.sin(elapsed * 0.34 + a.phase);
        const leanComp = -a.currentLean * 0.42;
        const poseIdx = i < 3 ? i : 2;
        const poseL = EXEC_POSE_L[poseIdx];
        const poseR = EXEC_POSE_R[poseIdx];
        if (a.armL) {
          a.armL.rotation.x = (poseL.table ? leanComp : 0) + poseL.ax + (eager ? -0.006 : isLow ? 0.006 : 0.0) + g1 * 0.006;
          a.armL.rotation.y = poseL.ay;
          a.armL.rotation.z = poseL.az + breath * 0.005;
        }
        if (a.armR) {
          a.armR.rotation.x = (poseR.table ? leanComp : 0) + poseR.ax + (eager ? -0.008 : isLow ? 0.006 : 0.0) + g2 * 0.006;
          a.armR.rotation.y = poseR.ay;
          a.armR.rotation.z = poseR.az - breath * 0.005;
        }
        if (a.forearmL) {
          a.forearmL.rotation.x = (poseL.table ? -leanComp * 0.45 : 0) + poseL.fx + g1 * 0.005;
          a.forearmL.rotation.y = poseL.fy;
        }
        if (a.forearmR) {
          a.forearmR.rotation.x = (poseR.table ? -leanComp * 0.45 : 0) + poseR.fx + g2 * 0.005;
          a.forearmR.rotation.y = poseR.fy;
        }
      }

      if (pitchShadowScheduler) {
        pitchShadowScheduler.beforeRender(reactionTimer > 0 || dragging);
      }

      _renderPitchDt = dt;
      _renderPitchElapsed = elapsed;
      _renderPitchIsTermSheet = !!isTermSheet;
      if (pitchPathTracer && pitchPathTracer.isEnabled()) {
        pitchPathTracer.renderFrame(dt, elapsed, renderPitchRaster);
      } else {
        renderPitchRaster();
      }
      if (pitchPerfGovernor && frameT0 > 0) {
        pitchPerfGovernor.recordFrame(performance.now() - frameT0, dt * 1000);
      }
    }

    function onCrewGlbReady() {
      if (mounted) buildInvestors();
    }

    function onThermolockReady() {
      if (mounted) mountThermolockPrototype();
    }

    return {
      mount: mount,
      unmount: unmount,
      isMounted: function () { return mounted; },
      getPathTracer: function () { return pitchPathTracer; },
      tickAndRender: tickAndRender,
      renderHud: renderHud,
      triggerReaction: triggerReaction,
      onCrewGlbReady: onCrewGlbReady,
      onThermolockReady: onThermolockReady,
      setCamOverride: function (pos, look) {
        camOverride = (pos && look) ? { pos: pos, look: look } : null;
      },
      getStats: function () {
        const ld = pitchLookdev ? pitchLookdev.getStatus() : null;
        return {
          mounted: mounted,
          fps: Math.round(fpsAvg),
          msaaSamples: ld ? ld.msaaSamples : msaaSamplesActive,
          ssaoEnabled: ld ? ld.ssaoEnabled : false,
          dofEnabled: ld ? ld.dofEnabled : false,
          focusDistance: ld ? ld.focusDistance : 0,
          preset: ld ? ld.preset : "boardroom",
          investorsSeated: investorActors.length,
          hasPrototype: !!prototypeObj,
          act2PropsLoaded: act2PropsLoaded,
          reactionKind: reactionKind
        };
      }
    };
  }

  return {
    createPitchRoom3D: createPitchRoom3D,
    INVESTOR_SEATS: INVESTOR_SEATS,
    BOARDROOM_DEFAULTS: BOARDROOM_DEFAULTS
  };
});
