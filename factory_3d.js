/* Epiphany: Hyper-Realistic 3D First-Person + CAD Blueprint Factory Engine
 * GTA-6 Industrial PBR Suite, GPU-Instanced 5,000-Part Pipeline, 5-Tier Robotics, Zero-Leak Teardown.
 */
(function (root) {
  "use strict";

  const FSIM = root.EPIPHANY_FACTORY_SIM;

  // Direction Y-rotations matching DX=[0,1,0,-1], DZ=[-1,0,1,0].
  // Convention for all machine models: local +X is forward (East = rotY 0).
  const DIR_ROT_Y = [Math.PI * 0.5, 0, -Math.PI * 0.5, Math.PI];
  const DIR_COS = [0, 1, 0, -1];
  const DIR_SIN = [1, 0, -1, 0];

  // Deterministic PRNG for procedural 2K PBR textures and spark jitter
  function mulberry32(seed) {
    let a = seed >>> 0;
    return function () {
      a |= 0;
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function findPivotByPrefix(rootObj, prefix) {
    if (!rootObj) return null;
    const pLow = prefix.toLowerCase();
    let found = null;
    rootObj.traverse(function (o) {
      if (found) return;
      const nm = (o.name || "").toLowerCase();
      if (nm === pLow || nm.indexOf(pLow) === 0 || nm.indexOf("_" + pLow) !== -1) {
        found = o;
      }
    });
    return found;
  }

  function createFactory3D(opts) {
    const renderer = opts.renderer;
    const getSimState = opts.getSimState;
    const getCrewGlb = opts.getCrewGlb || function () { return null; };
    const getFactoryMachinesGlb = opts.getFactoryMachinesGlb || function () { return null; };
    const onSimStateDelta = opts.onSimStateDelta || function () {};
    const onExitToGarage = opts.onExitToGarage || function () {};
    const onOpenSaveDrawer = opts.onOpenSaveDrawer || null;
    const isSaveDrawerOpen = opts.isSaveDrawerOpen || function () { return false; };
    const playSfx = opts.playSfx || function () {};
    const toggleMuteOpt = opts.toggleMute || null;
    const isMutedOpt = opts.isMuted || function () { return false; };

    let mounted = false;
    let scene = null;
    let camera = null;
    let pmremTarget = null;
    let factoryLookdev = null;
    let factoryPathTracer = null;
    let factoryComposer = null;
    let factoryBloomPass = null;
    let factoryAcesPass = null;
    let usedBlenderMachines = false;
    let blenderMachineCount = 0;
    let blenderAgvCount = 0;
    let factoryState = null;
    let prevToneMapping = null;
    let prevToneMappingExposure = null;
    let prevOutputColorSpace = null;
    let prevShadowAutoUpdate = null;
    let prevPixelRatio = null;
    let msaaSamplesActive = 0;
    let photoPlatesLoaded = false;

    // Strictly tracked WebGL resources for guaranteed +0 leak teardown & preset switches
    const ownedGeos = [];
    const ownedMats = [];
    const ownedTexs = [];
    const envGeos = [];
    const envMats = [];
    const envInsts = [];
    const machineMats = [];

    function trackGeo(g) { ownedGeos.push(g); return g; }
    function trackMat(m) { ownedMats.push(m); return m; }
    function trackTex(t) { ownedTexs.push(t); return t; }
    function trackEnvGeo(g) { envGeos.push(g); return g; }
    function trackEnvMat(m) { envMats.push(m); return m; }
    function trackEnvInst(im) { envInsts.push(im); return im; }
    function trackMachineMat(m) { machineMats.push(m); return m; }

    function clearEnvResources() {
      for (let i = 0; i < envInsts.length; i++) {
        if (envInsts[i] && envInsts[i].dispose) envInsts[i].dispose();
      }
      envInsts.length = 0;
      for (let i = 0; i < envGeos.length; i++) envGeos[i].dispose();
      envGeos.length = 0;
      for (let i = 0; i < envMats.length; i++) envMats[i].dispose();
      envMats.length = 0;
    }

    function clearMachineResources() {
      for (let i = 0; i < machineMats.length; i++) machineMats[i].dispose();
      machineMats.length = 0;
    }

    // Camera & Interaction State
    let viewMode = "fp"; // "fp" | "blueprint"
    let selectedTool = "inspect";
    let buildDir = 1; // 0=N, 1=E, 2=S, 3=W
    let selectedMachineId = null;
    let hoverTile = { x: -1, z: -1, valid: false };
    let sandboxFree = true;
    let heatmapEnabled = false;
    let lastStampPreview = null;

    // FP camera pose: positioned in center aisle showcasing CNC Mill glowing window, Swiss Lathe, 6-axis robot, epoxy floor & Andon board
    const fpPos = new THREE.Vector3(2.55, 1.68, 6.25);
    let fpYaw = -1.42;
    let fpPitch = -0.09;
    let headBob = 0;

    // Overhead Blueprint CAD camera pose
    const bpTarget = new THREE.Vector3(9.0, 0.0, 6.0);
    let bpDist = 18.5;
    let bpYaw = 0.0;
    let bpPitch = 0.98;

    // Smooth camera lerp state
    const curLook = new THREE.Vector3(9.0, 1.1, 6.0);
    const tmpVec = new THREE.Vector3();
    const tmpLook = new THREE.Vector3();
    const raycaster = new THREE.Raycaster();
    const pointerNdc = new THREE.Vector2();
    const floorPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
    const rayHit = new THREE.Vector3();

    // Input state
    const keys = {};
    let dragging = false;
    let dragButton = 0;
    let dragStartX = 0;
    let dragStartY = 0;
    let dragMoved = false;

    // Scene groups & light handles
    let envGroup = null;
    let roofGroup = null;
    let dirKeyLight = null;
    let machineGroup = null;
    let agvGroup = null;
    let agvVisuals = [];
    let workerGroup = null;
    let workerVisuals = [];
    let blueprintGroup = null;
    let ghostGroup = null;
    let ghostMatValid = null;
    let ghostMatInvalid = null;
    let ghostDirArrow = null;

    // Dynamic texture handles
    let beltTex = null;
    let beltRoughTex = null;
    let beltBumpTex = null;
    let andonCanvas = null;
    let andonCtx = null;
    let andonTex = null;
    let lastAndonUpdate = 0;
    let lastHudUpdate = 0;
    let fpsAvg = 60;
    let activeProductGen = 1;

    // Shared Materials & Geometries
    let MAT = null;
    let GEO = null;

    // GPU-Instanced pools
    let partPools = []; // 4 THREE.InstancedMesh (stage 0..3, capacity 5000 each)
    let partStage3LedPool = null; // 1 draw call glowing cyan sensor LEDs on Gen 3 EV Smart Manifolds!
    let convInstFrame = null;
    let convInstBelt = null;
    let convInstArrows = null;
    let convInstAo = null;
    let convFrameBatches = [];   // Multi-material InstancedMesh batches from GLB mach_conveyor
    let convRollerBatches = [];  // Multi-material InstancedMesh batches from GLB conv_roller (spinning live!)
    let convRollerBatchesByVariant = [[], [], []]; // Pre-grouped by wear pool (0..2) for 60 FPS zero-branch updates!
    let convEstopBatches = [];   // Multi-material InstancedMesh batches from GLB prop_estop_sensor
    let convRollerMeta = null;   // Packed Float32Array [x, y, z, dir, speed, phase, variantIdx, variantSlot] per roller (zero GC!)
    let convRollerCount = 0;
    let rollerPoolMaps = null;   // 3 distinct procedural wear-history texture pairs (Pool A/B/C) for conv_roller batches!
    let envPropBatches = [];     // Tracked env prop InstancedMesh batches (disposed cleanly on rebuild/unmount)
    let volConeInst = null;
    let dockConeInst = null;

    // Zero-leak pooled Heatmap Overlay & Multi-Tile CAD Blueprint Stamp Ghost InstancedMeshes
    const HEATMAP_POOL_CAP = 256;
    const STAMP_GHOST_CAP = 32;
    let heatmapTileInst = null;
    let heatmapRingInst = null;
    let stampGhostInst = null;
    const hmDummy = new THREE.Object3D();
    const hmColor = new THREE.Color();
    const hmProj = new THREE.Vector3();
    let heatmapBadgePool = [];
    let lastHeatmapHudSync = -1;

    // GPU-Instanced Strictly Contained CNC Machining Spark Pool (1 draw call, enclosure-clamped parabolic physics!)
    const SPARK_CAPACITY = 360;
    let sparkMesh = null;
    const sparkPx = new Float32Array(SPARK_CAPACITY);
    const sparkPy = new Float32Array(SPARK_CAPACITY);
    const sparkPz = new Float32Array(SPARK_CAPACITY);
    const sparkVx = new Float32Array(SPARK_CAPACITY);
    const sparkVy = new Float32Array(SPARK_CAPACITY);
    const sparkVz = new Float32Array(SPARK_CAPACITY);
    const sparkLife = new Float32Array(SPARK_CAPACITY);
    const sparkMaxLife = new Float32Array(SPARK_CAPACITY);
    const sparkFloorY = new Float32Array(SPARK_CAPACITY);
    const sparkMinX = new Float32Array(SPARK_CAPACITY);
    const sparkMaxX = new Float32Array(SPARK_CAPACITY);
    const sparkMinY = new Float32Array(SPARK_CAPACITY);
    const sparkMaxY = new Float32Array(SPARK_CAPACITY);
    const sparkMinZ = new Float32Array(SPARK_CAPACITY);
    const sparkMaxZ = new Float32Array(SPARK_CAPACITY);
    let sparkCursor = 0;
    let sparkEmitters = []; // { id, x, y, z, kind, floorY, minX, maxX, minY, maxY, minZ, maxZ }
    let cncWorkLights = []; // { id, light, baseIntensity }
    const sparkRand = mulberry32(4282);

    // Interactive machine 3D entries
    const machineVisuals = new Map();
    const machineVisualList = []; // Same entries as machineVisuals, iterated without a per-frame closure
    const machineHitTargets = [];
    let builtLayoutVersion = -1;

    // Performance engine state (epiphany_perf.js): merged templates, GPU instance batches, shadow scheduler, governor
    const optimizedTemplates = new Map(); // nodeName -> rigid-body-merged clone of a factory_machines.glb node
    let envBatched = false;
    let machineInstancing = null;
    let agvInstancing = null;
    let workerInstancing = null;
    let beaconGroups = [];   // Andon beacons: one InstancedMesh per status color and beacon geometry
    let beaconBatchMeshes = [];
    let factoryShadowScheduler = null;
    let factoryPerfGovernor = null;
    let depthProxyMat = null;              // Shared material of every depth pre-pass stand-in mesh
    const workerDepthProxyGeos = new Map(); // archetype + geometry ids -> merged skinned depth-only geometry
    let frameDt = 0;
    let frameElapsed = 0;
    let heatmapHiddenApplied = false;
    const partCountsScratch = [0, 0, 0, 0];
    const partArraysScratch = [null, null, null, null];
    const IDLE_ROBOT_KIN = { waist: 0, shoulder: 0.16, elbow: 0.24, jawOpen: 1.0, contactDwell: false };
    const IDLE_LEAK_CLAMP = { stroke: 0, testing: false, passPulse: false };
    // Animated pivots inside factory_machines.glb. Each one is a rigid body that must keep moving after batching.
    const DYNAMIC_PIVOT_NAMES = {
      cnc_spindle_z: 1, cnc_spindle: 1, cnc_trunnion: 1, cnc_carousel: 1,
      swiss_spindle: 1, leak_ram: 1, feeder_pusher: 1, pallet_head: 1, buffer_rotor: 1,
      robot_waist: 1, robot_shoulder: 1, robot_elbow: 1, robot_jaw_l: 1, robot_jaw_r: 1,
      agv_wheel_fl: 1, agv_wheel_fr: 1, agv_wheel_rl: 1, agv_wheel_rr: 1,
      agv_lidar_f: 1, agv_lidar_r: 1, agv_beacon_spin: 1, agv_lift_deck: 1,
      agv_cargo_billet: 1, agv_cargo_pallet: 1
    };

    function getPerfApi() {
      return root.EPIPHANY_PERF || null;
    }

    function getDepthProxyMat() {
      if (!depthProxyMat) {
        depthProxyMat = trackMat(new THREE.MeshBasicMaterial({ name: "perf_depth_proxy" }));
      }
      return depthProxyMat;
    }

    function markShadowsDirty() {
      if (factoryShadowScheduler) factoryShadowScheduler.markDirty();
      renderer.shadowMap.needsUpdate = true;
    }

    // DOM HUD root & style tag
    let hudRoot = null;
    let styleEl = null;

    // Bound listeners for clean removal
    const boundListeners = [];
    function addEv(target, ev, fn, opt) {
      target.addEventListener(ev, fn, opt);
      boundListeners.push({ target: target, ev: ev, fn: fn, opt: opt });
    }
    function clearEvents() {
      for (let i = 0; i < boundListeners.length; i++) {
        const b = boundListeners[i];
        b.target.removeEventListener(b.ev, b.fn, b.opt);
      }
      boundListeners.length = 0;
    }

    // ===================== Procedural Vertex-Colored Merged Geometry Builder =====================
    function buildMergedColoredGeo(partsSpec, isEnv) {
      const positions = [];
      const normals = [];
      const uvs = [];
      const colors = [];
      const tmpColor = new THREE.Color();

      for (let i = 0; i < partsSpec.length; i++) {
        const spec = partsSpec[i];
        if (spec.kind === "counterbore") {
          // True 3D perforated CNC-milled flank bay with gleaming 45-deg chamfered lip, inward metallic bore wall & deep shadowed recess!
          const seg = spec.seg || 12;
          const bw = spec.bw;
          const bh = spec.bh;
          const rOut = spec.rOut;
          const rIn = spec.rIn;
          const cDepth = spec.chamferDepth || 0.004;
          const bDepth = spec.boreDepth || 0.020;
          const halfW = bw * 0.5;
          const halfH = bh * 0.5;
          const mRot = new THREE.Matrix4();
          const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(spec.rx || 0, spec.ry || 0, spec.rz || 0, "XYZ"));
          mRot.makeRotationFromQuaternion(q);
          const mNorm = new THREE.Matrix3().setFromMatrix4(mRot);
          const tx = spec.x || 0, ty = spec.y || 0, tz = spec.z || 0;
          const vTmp = new THREE.Vector3();
          const nTmp = new THREE.Vector3();
          const colFace = new THREE.Color(spec.color);
          const colChamfer = new THREE.Color(spec.chamferColor || 0xf2f4f7);
          const colWallFront = new THREE.Color(spec.wallColor || 0x9aa2ac);
          const colWallBack = new THREE.Color(spec.wallDeepColor || 0x2a2e36);
          const colBack = new THREE.Color(spec.backColor || 0x101318);

          const pushTri = function (ax, ay, az, bx, by, bz, cx, cy, cz, nax, nay, naz, nbx, nby, nbz, ncx, ncy, ncz, ca, cb, cc) {
            const pts = [
              [ax, ay, az, nax, nay, naz, ca],
              [bx, by, bz, nbx, nby, nbz, cb],
              [cx, cy, cz, ncx, ncy, ncz, cc]
            ];
            for (let k = 0; k < 3; k++) {
              const p = pts[k];
              vTmp.set(p[0], p[1], p[2]).applyMatrix4(mRot);
              const px = vTmp.x + tx, py = vTmp.y + ty, pz = vTmp.z + tz;
              nTmp.set(p[3], p[4], p[5]).applyMatrix3(mNorm).normalize();
              positions.push(px, py, pz);
              normals.push(nTmp.x, nTmp.y, nTmp.z);
              const absX = Math.abs(nTmp.x), absY = Math.abs(nTmp.y), absZ = Math.abs(nTmp.z);
              if (absY >= absX && absY >= absZ) uvs.push(px * 4.5, pz * 4.5);
              else if (absX >= absY && absX >= absZ) uvs.push(pz * 4.5, py * 4.5);
              else uvs.push(px * 4.5, py * 4.5);
              colors.push(p[6].r, p[6].g, p[6].b);
            }
          };

          const rectProj = function (ca, sa) {
            const txR = Math.abs(ca) > 1e-6 ? halfW / Math.abs(ca) : 1e9;
            const tyR = Math.abs(sa) > 1e-6 ? halfH / Math.abs(sa) : 1e9;
            const tR = Math.min(txR, tyR);
            return [ca * tR, sa * tR];
          };

          const corners = [
            [ halfW,  halfH, Math.atan2( halfH,  halfW)],
            [-halfW,  halfH, Math.atan2( halfH, -halfW)],
            [-halfW, -halfH, Math.atan2(-halfH, -halfW) + Math.PI * 2],
            [ halfW, -halfH, Math.atan2(-halfH,  halfW) + Math.PI * 2]
          ];

          for (let s = 0; s < seg; s++) {
            const a0 = (s / seg) * Math.PI * 2;
            const a1 = ((s + 1) / seg) * Math.PI * 2;
            const c0 = Math.cos(a0), s0 = Math.sin(a0);
            const c1 = Math.cos(a1), s1 = Math.sin(a1);
            const ox0 = c0 * rOut, oy0 = s0 * rOut;
            const ox1 = c1 * rOut, oy1 = s1 * rOut;
            const ix0 = c0 * rIn,  iy0 = s0 * rIn;
            const ix1 = c1 * rIn,  iy1 = s1 * rIn;
            const p0 = rectProj(c0, s0);
            const p1 = rectProj(c1, s1);

            // 1. Perforated rectangular flank plate around outer bore lip (z = 0, outward +Z)
            let spanCorner = null;
            for (let ci = 0; ci < 4; ci++) {
              if (corners[ci][2] > a0 + 1e-4 && corners[ci][2] < a1 - 1e-4) {
                spanCorner = corners[ci];
                break;
              }
            }
            if (spanCorner) {
              pushTri(ox0, oy0, 0, p0[0], p0[1], 0, spanCorner[0], spanCorner[1], 0, 0, 0, 1, 0, 0, 1, 0, 0, 1, colFace, colFace, colFace);
              pushTri(ox0, oy0, 0, spanCorner[0], spanCorner[1], 0, ox1, oy1, 0, 0, 0, 1, 0, 0, 1, 0, 0, 1, colFace, colFace, colFace);
              pushTri(ox1, oy1, 0, spanCorner[0], spanCorner[1], 0, p1[0], p1[1], 0, 0, 0, 1, 0, 0, 1, 0, 0, 1, colFace, colFace, colFace);
            } else {
              pushTri(ox0, oy0, 0, p0[0], p0[1], 0, p1[0], p1[1], 0, 0, 0, 1, 0, 0, 1, 0, 0, 1, colFace, colFace, colFace);
              pushTri(ox0, oy0, 0, p1[0], p1[1], 0, ox1, oy1, 0, 0, 0, 1, 0, 0, 1, 0, 0, 1, colFace, colFace, colFace);
            }

            // 2. Gleaming 45-degree CNC machined chamfer bevel lip ring (catches overhead specular highlights!)
            const nch0x = -c0 * 0.7071, nch0y = -s0 * 0.7071, nch0z = 0.7071;
            const nch1x = -c1 * 0.7071, nch1y = -s1 * 0.7071, nch1z = 0.7071;
            pushTri(ox0, oy0, 0, ox1, oy1, 0, ix1, iy1, -cDepth, nch0x, nch0y, nch0z, nch1x, nch1y, nch1z, nch1x, nch1y, nch1z, colChamfer, colChamfer, colChamfer);
            pushTri(ox0, oy0, 0, ix1, iy1, -cDepth, ix0, iy0, -cDepth, nch0x, nch0y, nch0z, nch1x, nch1y, nch1z, nch0x, nch0y, nch0z, colChamfer, colChamfer, colChamfer);

            // 3. Recessed inward-facing cylindrical metallic bore wall (true 3D parallax + baked depth AO shading!)
            pushTri(ix0, iy0, -cDepth, ix1, iy1, -cDepth, ix1, iy1, -bDepth, -c0, -s0, 0, -c1, -s1, 0, -c1, -s1, 0, colWallFront, colWallFront, colWallBack);
            pushTri(ix0, iy0, -cDepth, ix1, iy1, -bDepth, ix0, iy0, -bDepth, -c0, -s0, 0, -c1, -s1, 0, -c0, -s0, 0, colWallFront, colWallBack, colWallBack);

            // 4. Deep shadowed recessed bore floor disc (z = -bDepth)
            pushTri(0, 0, -bDepth, ix0, iy0, -bDepth, ix1, iy1, -bDepth, 0, 0, 1, 0, 0, 1, 0, 0, 1, colBack, colBack, colBack);
          }
          continue;
        }
        if (spec.kind === "chamfer_box") {
          // Precision CNC-machined block with crisp 45-degree chamfered top edges catching gleaming overhead specular highlights!
          const hw = spec.w * 0.5;
          const hh = spec.h * 0.5;
          const hd = spec.d * 0.5;
          const ch = Math.min(spec.chamfer || 0.0024, hw * 0.35, hh * 0.45, hd * 0.35);
          const cw = hw - ch;
          const cd = hd - ch;
          const cy = hh - ch;
          const tx = spec.x || 0, ty = spec.y || 0, tz = spec.z || 0;
          const colBase = new THREE.Color(spec.color);
          const colTop = new THREE.Color(spec.topColor || spec.color);
          const colChamfer = new THREE.Color(spec.chamferColor || 0xe8edf4);
          const pushQuad = function (a, b, c, d, nx, ny, nz, col, flatUv) {
            const verts = [a, b, c, a, c, d];
            const ax = Math.abs(nx), ay = Math.abs(ny), az = Math.abs(nz);
            for (let k = 0; k < 6; k++) {
              const px = verts[k][0] + tx, py = verts[k][1] + ty, pz = verts[k][2] + tz;
              positions.push(px, py, pz);
              normals.push(nx, ny, nz);
              if (flatUv) uvs.push(0.02, 0.02);
              else if (ay >= ax && ay >= az) uvs.push(px * 4.5, pz * 4.5);
              else if (ax >= ay && ax >= az) uvs.push(pz * 4.5, py * 4.5);
              else uvs.push(px * 4.5, py * 4.5);
              colors.push(col.r, col.g, col.b);
            }
          };
          const s45 = 0.70710678;
          // Top flat milled deck (faces +Y, carries overlapping circular CNC face-mill arc marks!)
          pushQuad([-cw, hh, -cd], [-cw, hh, cd], [cw, hh, cd], [cw, hh, -cd], 0, 1, 0, colTop, false);
          // 4 Razor-smooth 45-degree chamfered 1.2mm top perimeter bevel strips (zero ridge stair-stepping!)
          pushQuad([-hw, cy,  hd], [ hw, cy,  hd], [ cw, hh,  cd], [-cw, hh,  cd],  0,   s45,  s45, colChamfer, true);
          pushQuad([ hw, cy, -hd], [-hw, cy, -hd], [-cw, hh, -cd], [ cw, hh, -cd],  0,   s45, -s45, colChamfer, true);
          pushQuad([ hw, cy,  hd], [ hw, cy, -hd], [ cw, hh, -cd], [ cw, hh,  cd],  s45, s45,  0,   colChamfer, true);
          pushQuad([-hw, cy, -hd], [-hw, cy,  hd], [-cw, hh,  cd], [-cw, hh, -cd], -s45, s45,  0,   colChamfer, true);
          // 4 Vertical side walls
          pushQuad([-hw, -hh,  hd], [ hw, -hh,  hd], [ hw, cy,  hd], [-hw, cy,  hd],  0, 0,  1, colBase, false);
          pushQuad([ hw, -hh, -hd], [-hw, -hh, -hd], [-hw, cy, -hd], [ hw, cy, -hd],  0, 0, -1, colBase, false);
          pushQuad([ hw, -hh,  hd], [ hw, -hh, -hd], [ hw, cy, -hd], [ hw, cy,  hd],  1, 0,  0, colBase, false);
          pushQuad([-hw, -hh, -hd], [-hw, -hh,  hd], [-hw, cy,  hd], [-hw, cy, -hd], -1, 0,  0, colBase, false);
          // Bottom face
          pushQuad([-hw, -hh, -hd], [ hw, -hh, -hd], [ hw, -hh,  hd], [-hw, -hh,  hd], 0, -1, 0, colBase, false);
          continue;
        }
        let g;
        if (spec.kind === "cyl") {
          g = new THREE.CylinderGeometry(spec.rt, spec.rb, spec.h, spec.seg || 10);
        } else {
          g = new THREE.BoxGeometry(spec.w, spec.h, spec.d);
        }
        if (spec.rx) g.rotateX(spec.rx);
        if (spec.ry) g.rotateY(spec.ry);
        if (spec.rz) g.rotateZ(spec.rz);
        g.translate(spec.x || 0, spec.y || 0, spec.z || 0);

        const nonIdx = g.index ? g.toNonIndexed() : g;
        const posAttr = nonIdx.attributes.position;
        const normAttr = nonIdx.attributes.normal;
        tmpColor.setHex(spec.color);

        for (let v = 0; v < posAttr.count; v++) {
          const px = posAttr.getX(v);
          const py = posAttr.getY(v);
          const pz = posAttr.getZ(v);
          const nx = normAttr.getX(v);
          const ny = normAttr.getY(v);
          const nz = normAttr.getZ(v);
          positions.push(px, py, pz);
          normals.push(nx, ny, nz);
          const ax = Math.abs(nx), ay = Math.abs(ny), az = Math.abs(nz);
          if (ay >= ax && ay >= az) uvs.push(px * 4.5, pz * 4.5);
          else if (ax >= ay && ax >= az) uvs.push(pz * 4.5, py * 4.5);
          else uvs.push(px * 4.5, py * 4.5);
          colors.push(tmpColor.r, tmpColor.g, tmpColor.b);
        }
        if (nonIdx !== g) nonIdx.dispose();
        g.dispose();
      }

      const merged = new THREE.BufferGeometry();
      merged.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
      merged.setAttribute("normal", new THREE.Float32BufferAttribute(normals, 3));
      merged.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
      merged.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
      return isEnv ? trackEnvGeo(merged) : trackGeo(merged);
    }

    // Helper: PlaneGeometry with UVs scaled in world meters so shared textures never stretch
    function makeTiledPlaneGeo(w, h, tileW, tileH) {
      const g = new THREE.PlaneGeometry(w, h);
      const uv = g.attributes.uv;
      const sx = w / tileW;
      const sy = h / tileH;
      for (let i = 0; i < uv.count; i++) {
        uv.setXY(i, uv.getX(i) * sx, uv.getY(i) * sy);
      }
      uv.needsUpdate = true;
      return trackEnvGeo(g);
    }

    // ===================== Procedural 2K Industrial PBR Texture Generators =====================
    function configureTextureFiltering(tex, repX, repY, isLinear) {
      tex.colorSpace = isLinear ? THREE.NoColorSpace : THREE.SRGBColorSpace;
      if (repX || repY) {
        tex.wrapS = THREE.RepeatWrapping;
        tex.wrapT = THREE.RepeatWrapping;
        tex.repeat.set(repX || 1, repY || 1);
      }
      tex.generateMipmaps = true;
      tex.minFilter = THREE.LinearMipmapLinearFilter;
      tex.magFilter = THREE.LinearFilter;
      tex.anisotropy = Math.min(16, renderer.capabilities.getMaxAnisotropy());
      tex.needsUpdate = true;
      return tex;
    }

    function makeCanvasTex(w, h, drawFn, repX, repY, isLinear) {
      const c = document.createElement("canvas");
      c.width = w;
      c.height = h;
      const g = c.getContext("2d");
      drawFn(g, w, h);
      const tex = new THREE.CanvasTexture(c);
      configureTextureFiltering(tex, repX, repY, isLinear);
      return trackTex(tex);
    }

    // Convert a height-field canvas into a crisp Tangent-Space RGB Normal Map DataTexture (LinearEncoding, zero leak!)
    function makeNormalTexFromCanvas(heightCanvas, strength, repX, repY) {
      const w = heightCanvas.width;
      const h = heightCanvas.height;
      const src = heightCanvas.getContext("2d").getImageData(0, 0, w, h).data;
      const out = new Uint8Array(w * h * 4);
      const st = strength || 2.4;
      for (let y = 0; y < h; y++) {
        const ym = ((y - 1 + h) % h) * w;
        const y0 = y * w;
        const yp = ((y + 1) % h) * w;
        for (let x = 0; x < w; x++) {
          const xm = (x - 1 + w) % w;
          const xp = (x + 1) % w;
          const hL = src[(y0 + xm) * 4] / 255.0;
          const hR = src[(y0 + xp) * 4] / 255.0;
          const hU = src[(ym + x) * 4] / 255.0;
          const hD = src[(yp + x) * 4] / 255.0;
          const nx = (hL - hR) * st;
          const ny = (hU - hD) * st;
          const nz = 1.0;
          const inv = 1.0 / Math.sqrt(nx * nx + ny * ny + nz * nz);
          const idx = (y0 + x) * 4;
          out[idx] = Math.max(0, Math.min(255, Math.round((nx * inv * 0.5 + 0.5) * 255)));
          out[idx + 1] = Math.max(0, Math.min(255, Math.round((ny * inv * 0.5 + 0.5) * 255)));
          out[idx + 2] = Math.max(0, Math.min(255, Math.round((nz * inv * 0.5 + 0.5) * 255)));
          out[idx + 3] = 255;
        }
      }
      const tex = new THREE.DataTexture(out, w, h, THREE.RGBAFormat);
      configureTextureFiltering(tex, repX || 1, repY || 1, true);
      return trackTex(tex);
    }

    // Build reusable noise tile canvas (128x128) for fast high-res grain stamping
    function buildNoiseStamp(seed, minV, maxV, alpha) {
      const c = document.createElement("canvas");
      c.width = 128;
      c.height = 128;
      const ctx = c.getContext("2d");
      const img = ctx.createImageData(128, 128);
      const d = img.data;
      const rng = mulberry32(seed);
      for (let i = 0; i < d.length; i += 4) {
        const v = Math.floor(minV + rng() * (maxV - minV));
        d[i] = v;
        d[i + 1] = v;
        d[i + 2] = Math.min(255, v + 4);
        d[i + 3] = Math.floor(alpha * 255);
      }
      ctx.putImageData(img, 0, 0);
      return c;
    }

    // High-Contrast Industrial Skylight & Overhead Bay HDR PMREM Environment Map
    // Balanced satin-steel ceiling bounce + crisp high-bay LED luminaires + cool Michigan dock daylight portal!
    function buildFactoryPMREM() {
      const pmrem = new THREE.PMREMGenerator(renderer);
      pmrem.compileEquirectangularShader();
      const envScene = new THREE.Scene();
      envScene.background = new THREE.Color("#10141a");

      const tmpGeos = [];
      const tmpMats = [];
      function addEnvPlane(w, h, colorHex, x, y, z, rx, ry, intensity) {
        const g = new THREE.PlaneGeometry(w, h);
        const col = new THREE.Color(colorHex);
        if (intensity && intensity !== 1.0) col.multiplyScalar(intensity);
        const m = new THREE.MeshBasicMaterial({ color: col, side: THREE.DoubleSide });
        const mesh = new THREE.Mesh(g, m);
        mesh.position.set(x, y, z);
        if (rx) mesh.rotation.x = rx;
        if (ry) mesh.rotation.y = ry;
        envScene.add(mesh);
        tmpGeos.push(g);
        tmpMats.push(m);
      }

      // Satin-steel industrial ceiling deck bounce so overhead trusses & galvanized spiral ducts catch real light
      addEnvPlane(26, 26, 0x222830, 0, 7.8, 0, Math.PI / 2, 0, 0.95);

      // Discrete overhead high-bay LED luminaire grid (crisp distinct specular pools on machined metal & localized oil patches)
      const bayX = [-6.0, 0.0, 6.0];
      const bayZ = [-5.5, 0.0, 5.5];
      for (let ix = 0; ix < bayX.length; ix++) {
        for (let iz = 0; iz < bayZ.length; iz++) {
          addEnvPlane(1.8, 0.72, 0xfff7ea, bayX[ix], 7.1, bayZ[iz], Math.PI / 2, 0, 4.6);
        }
      }

      // Cool overcast Michigan daylight shipping-dock portal bounce on East (+X) side
      addEnvPlane(10, 3.2, 0xb8cee4, 10.6, 2.4, 0, 0, -Math.PI / 2, 1.35);

      // Weathered concrete tilt-up wall bounce surround
      addEnvPlane(22, 9, 0x1b2026, 0, 2.2, -10.0, 0, 0, 0.72);
      addEnvPlane(22, 9, 0x1b2026, 0, 2.2, 10.0, 0, Math.PI, 0.72);
      addEnvPlane(20, 9, 0x1d2228, -10.5, 2.2, 0, 0, Math.PI / 2, 0.72);
      addEnvPlane(5, 0.45, 0xffd28c, -2.5, 1.8, -9.2, 0, 0, 1.25);

      // Matte dusted concrete floor bounce so underside of overhead trusses & ducts never crushes to pure black
      addEnvPlane(26, 26, 0x1e2228, 0, -4.5, 0, -Math.PI / 2, 0, 0.78);

      const rt = pmrem.fromScene(envScene, 0.022);
      for (let i = 0; i < tmpGeos.length; i++) tmpGeos[i].dispose();
      for (let i = 0; i < tmpMats.length; i++) tmpMats[i].dispose();
      pmrem.dispose();
      return rt;
    }

    // Generate 2K Multi-Layer Michigan Tier-1 Industrial Concrete Floor Suite (Color 2048 + Roughness 1024 + Normal 1024)
    // Physically grounded matte dusted troweled concrete (0.66..0.86) + localized oil/coolant sheen (0.14..0.28) + rubber tire scuffs!
    function buildFloorPbrTextures() {
      const rng = mulberry32(9017);
      const noiseA = buildNoiseStamp(101, 22, 74, 0.28);
      const noiseB = buildNoiseStamp(202, 124, 186, 0.18);
      const roughMicro = buildNoiseStamp(303, 168, 222, 0.24);

      // Pre-generate shared feature list (subtle aged traffic patina, matte dusty concrete wear, straighter forklift scuffs, cracks)
      const oilSpots = [];
      for (let i = 0; i < 8; i++) {
        const lobes = [];
        const lobeCount = 3 + Math.floor(rng() * 3);
        for (let l = 0; l < lobeCount; l++) {
          lobes.push({
            ox: (rng() - 0.5) * 0.065,
            oy: (rng() - 0.5) * 0.042,
            rx: 0.036 + rng() * 0.075,
            ry: 0.022 + rng() * 0.045,
            ang: (rng() - 0.5) * 0.65
          });
        }
        oilSpots.push({
          x: 0.12 + rng() * 0.76,
          y: 0.12 + rng() * 0.76,
          r: 0.040 + rng() * 0.068,
          // Broad organic semi-satin traffic wear (0.42..0.56 = rgb 108..144) on base tile (ZERO repeating polka-dot mirrors!)
          // True localized wet 0.16..0.26 oil sheen comes from non-repeating machine & dock pit oil decals!
          roughVal: Math.round(108 + rng() * 36),
          irid: rng() > 0.55,
          lobes: lobes
        });
      }
      const dustyZones = [];
      for (let i = 0; i < 20; i++) {
        dustyZones.push({
          x: rng(),
          y: rng(),
          rx: 0.08 + rng() * 0.17,
          ry: 0.06 + rng() * 0.14,
          ang: rng() * Math.PI
        });
      }
      const tireTracks = [];
      for (let i = 0; i < 5; i++) {
        tireTracks.push({
          y: 0.14 + rng() * 0.72,
          amp: 0.004 + rng() * 0.008,
          phase: rng() * Math.PI * 2,
          alpha: 0.12 + rng() * 0.10,
          width: 16 + rng() * 8
        });
      }
      const cracks = [];
      for (let i = 0; i < 11; i++) {
        const pts = [];
        let cx = rng();
        let cy = rng();
        pts.push([cx, cy]);
        const segs = 4 + Math.floor(rng() * 6);
        for (let s = 0; s < segs; s++) {
          cx += (rng() - 0.5) * 0.11;
          cy += (rng() - 0.5) * 0.11;
          pts.push([cx, cy]);
        }
        cracks.push(pts);
      }

      // 1. 2048x2048 Color Map (represents 4m x 4m real-world concrete bay with 2.0m saw-cut expansion joints!)
      const colorTex = makeCanvasTex(2048, 2048, function (g, w, h) {
        // Base weathered mid-slate troweled concrete (real matte dusted Michigan shop slab, never black plastic!)
        g.fillStyle = "#3c4147";
        g.fillRect(0, 0, w, h);

        // Broad organic power-troweled concrete moisture & mineral tonal clouds
        for (let i = 0; i < 56; i++) {
          const cx = rng() * w;
          const cy = rng() * h;
          const rad = 110 + rng() * 340;
          const grad = g.createRadialGradient(cx, cy, 14, cx, cy, rad);
          const bright = rng() > 0.44;
          grad.addColorStop(0, bright ? "rgba(96, 100, 104, 0.26)" : "rgba(32, 36, 41, 0.30)");
          grad.addColorStop(0.65, bright ? "rgba(76, 80, 84, 0.10)" : "rgba(40, 44, 49, 0.12)");
          grad.addColorStop(1, "rgba(60, 65, 71, 0)");
          g.fillStyle = grad;
          g.fillRect(cx - rad, cy - rad, rad * 2, rad * 2);
        }

        // Stamp multi-scale concrete aggregate & fine mineral sand grain
        g.fillStyle = g.createPattern(noiseA, "repeat");
        g.fillRect(0, 0, w, h);
        g.fillStyle = g.createPattern(noiseB, "repeat");
        g.fillRect(0, 0, w, h);

        // Fine aggregate pebble flecks & dry concrete dusting speckle
        for (let i = 0; i < 900; i++) {
          const sx = rng() * w;
          const sy = rng() * h;
          const sr = 1.0 + rng() * 2.6;
          g.fillStyle = rng() > 0.48
            ? ("rgba(116, 114, 108, " + (0.08 + rng() * 0.14).toFixed(2) + ")")
            : ("rgba(26, 28, 32, " + (0.10 + rng() * 0.16).toFixed(2) + ")");
          g.fillRect(sx, sy, sr, sr);
        }

        // Dusty foot-traffic & dry chalky forklift aisle wear zones
        for (let i = 0; i < dustyZones.length; i++) {
          const dz = dustyZones[i];
          g.save();
          g.translate(dz.x * w, dz.y * h);
          g.rotate(dz.ang);
          const grad = g.createRadialGradient(0, 0, 12, 0, 0, dz.rx * w);
          grad.addColorStop(0, "rgba(118, 117, 112, 0.28)");
          grad.addColorStop(0.55, "rgba(98, 99, 97, 0.14)");
          grad.addColorStop(1, "rgba(72, 75, 78, 0)");
          g.fillStyle = grad;
          g.beginPath();
          g.ellipse(0, 0, dz.rx * w, dz.ry * h, 0, 0, Math.PI * 2);
          g.fill();
          g.restore();
        }

        // Worn vulcanized forklift & AGV dark rubber tire tracks with chevron lug chatter
        for (let i = 0; i < tireTracks.length; i++) {
          const tr = tireTracks[i];
          for (let pair = -1; pair <= 1; pair += 2) {
            const baseY = tr.y * h + pair * 44;
            g.strokeStyle = "rgba(18, 20, 23, " + (tr.alpha * 0.55).toFixed(2) + ")";
            g.lineWidth = tr.width * 1.45;
            g.lineCap = "round";
            g.beginPath();
            for (let x = 0; x <= w; x += 64) {
              const yy = baseY + Math.sin((x / w) * Math.PI * 2 + tr.phase) * tr.amp * h;
              if (x === 0) g.moveTo(x, yy); else g.lineTo(x, yy);
            }
            g.stroke();

            g.strokeStyle = "rgba(13, 15, 18, " + tr.alpha.toFixed(2) + ")";
            g.lineWidth = tr.width;
            g.beginPath();
            for (let x = 0; x <= w; x += 64) {
              const yy = baseY + Math.sin((x / w) * Math.PI * 2 + tr.phase) * tr.amp * h;
              if (x === 0) g.moveTo(x, yy); else g.lineTo(x, yy);
            }
            g.stroke();

            // Stamped rubber lug/chevron chatter inside tire tracks
            g.strokeStyle = "rgba(10, 12, 14, " + Math.min(0.45, tr.alpha * 0.85).toFixed(2) + ")";
            g.lineWidth = 3.5;
            for (let x = 0; x < w; x += 26) {
              const yy = baseY + Math.sin((x / w) * Math.PI * 2 + tr.phase) * tr.amp * h;
              g.beginPath();
              g.moveTo(x - 6, yy - tr.width * 0.42);
              g.lineTo(x + 5, yy);
              g.lineTo(x - 6, yy + tr.width * 0.42);
              g.stroke();
            }
          }
        }

        // Localized dark oil & coolant sheen stains (organic multi-lobe seepage puddles with dry rim ring!)
        for (let i = 0; i < oilSpots.length; i++) {
          const os = oilSpots[i];
          const ox = os.x * w;
          const oy = os.y * h;
          for (let l = 0; l < os.lobes.length; l++) {
            const lb = os.lobes[l];
            const lx = ox + lb.ox * w;
            const ly = oy + lb.oy * h;
            const rx = lb.rx * w;
            const ry = lb.ry * h;
            const maxR = Math.max(rx, ry);
            g.save();
            g.translate(lx, ly);
            g.rotate(lb.ang);
            const grad = g.createRadialGradient(0, 0, maxR * 0.14, 0, 0, maxR);
            grad.addColorStop(0.0, "rgba(14, 17, 20, 0.56)");
            grad.addColorStop(0.55, os.irid ? "rgba(24, 38, 42, 0.34)" : "rgba(22, 24, 26, 0.32)");
            grad.addColorStop(0.84, os.irid ? "rgba(56, 46, 28, 0.16)" : "rgba(30, 32, 34, 0.14)");
            grad.addColorStop(1.0, "rgba(42, 46, 50, 0)");
            g.fillStyle = grad;
            g.beginPath();
            g.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2);
            g.fill();
            g.restore();
          }
        }

        // Hairline concrete shrinkage cracks
        g.strokeStyle = "rgba(14, 16, 19, 0.56)";
        g.lineWidth = 2.0;
        for (let i = 0; i < cracks.length; i++) {
          const pts = cracks[i];
          g.beginPath();
          g.moveTo(pts[0][0] * w, pts[0][1] * h);
          for (let p = 1; p < pts.length; p++) g.lineTo(pts[p][0] * w, pts[p][1] * h);
          g.stroke();
        }

        // Recessed expansion joint saw-cuts every 2.0m with dusty mineral fill & chipped bevel lip
        const step = w / 2;
        for (let k = 0; k < 2; k++) {
          const p = Math.floor(k * step);
          // Soft dusty concrete halo flanking the saw cut
          const jGradX = g.createLinearGradient(p - 16, 0, p + 18, 0);
          jGradX.addColorStop(0.0, "rgba(116, 114, 108, 0)");
          jGradX.addColorStop(0.38, "rgba(116, 114, 108, 0.18)");
          jGradX.addColorStop(0.50, "rgba(16, 18, 20, 0.58)");
          jGradX.addColorStop(0.62, "rgba(124, 122, 116, 0.16)");
          jGradX.addColorStop(1.0, "rgba(116, 114, 108, 0)");
          g.fillStyle = jGradX;
          g.fillRect(p - 16, 0, 34, h);

          const jGradY = g.createLinearGradient(0, p - 16, 0, p + 18);
          jGradY.addColorStop(0.0, "rgba(116, 114, 108, 0)");
          jGradY.addColorStop(0.38, "rgba(116, 114, 108, 0.18)");
          jGradY.addColorStop(0.50, "rgba(16, 18, 20, 0.58)");
          jGradY.addColorStop(0.62, "rgba(124, 122, 116, 0.16)");
          jGradY.addColorStop(1.0, "rgba(116, 114, 108, 0)");
          g.fillStyle = jGradY;
          g.fillRect(0, p - 16, w, 34);

          // Crisp recessed saw-cut dirt shadow groove
          g.fillStyle = "rgba(14, 16, 18, 0.62)";
          g.fillRect(p - 2, 0, 4, h);
          g.fillRect(0, p - 2, w, 4);
        }
      }, 1, 1, false);

      // 2. 1024x1024 Linear Roughness Map (TRUE matte dusted concrete 0.68..0.86 + localized wet oil sheen 0.14..0.26!)
      const roughTex = makeCanvasTex(1024, 1024, function (g, w, h) {
        // Base matte dusted troweled concrete (~0.75 = rgb 191, NEVER plastic glossy!)
        g.fillStyle = "rgb(191, 191, 191)";
        g.fillRect(0, 0, w, h);

        // Broad organic trowel roughness clouds (0.64..0.82 = rgb 163..210)
        for (let i = 0; i < 40; i++) {
          const cx = rng() * w;
          const cy = rng() * h;
          const rad = 64 + rng() * 170;
          const v = rng() > 0.42 ? Math.round(198 + rng() * 22) : Math.round(162 + rng() * 20);
          const grad = g.createRadialGradient(cx, cy, 8, cx, cy, rad);
          grad.addColorStop(0, "rgba(" + v + "," + v + "," + v + ",0.62)");
          grad.addColorStop(1, "rgba(191,191,191,0)");
          g.fillStyle = grad;
          g.fillRect(cx - rad, cy - rad, rad * 2, rad * 2);
        }

        // Fine concrete aggregate micro-roughness noise so grazing highlights break up organically
        g.fillStyle = g.createPattern(roughMicro, "repeat");
        g.fillRect(0, 0, w, h);

        // Dusty matte chalky concrete wear zones -> high roughness ~0.84..0.90 (rgb 214..230)
        for (let i = 0; i < dustyZones.length; i++) {
          const dz = dustyZones[i];
          g.save();
          g.translate(dz.x * w, dz.y * h);
          g.rotate(dz.ang);
          const grad = g.createRadialGradient(0, 0, 10, 0, 0, dz.rx * w);
          grad.addColorStop(0, "rgba(224, 224, 224, 0.88)");
          grad.addColorStop(0.65, "rgba(208, 208, 208, 0.52)");
          grad.addColorStop(1, "rgba(191, 191, 191, 0)");
          g.fillStyle = grad;
          g.beginPath();
          g.ellipse(0, 0, dz.rx * w, dz.ry * h, 0, 0, Math.PI * 2);
          g.fill();
          g.restore();
        }

        // Rubber tire scuffs -> matte vulcanized rubber ~0.82..0.86 (rgb 209..220)
        for (let i = 0; i < tireTracks.length; i++) {
          const tr = tireTracks[i];
          for (let pair = -1; pair <= 1; pair += 2) {
            const baseY = tr.y * h + pair * 22;
            g.strokeStyle = "rgba(216, 216, 216, 0.68)";
            g.lineWidth = Math.max(10, tr.width * 0.58);
            g.beginPath();
            for (let x = 0; x <= w; x += 32) {
              const yy = baseY + Math.sin((x / w) * Math.PI * 2 + tr.phase) * tr.amp * h;
              if (x === 0) g.moveTo(x, yy); else g.lineTo(x, yy);
            }
            g.stroke();
          }
        }

        // Broad organic worn semi-satin traffic patches (0.42..0.58) breaking up matte 0.75 concrete without mirror dots
        for (let i = 0; i < oilSpots.length; i++) {
          const os = oilSpots[i];
          const ox = os.x * w;
          const oy = os.y * h;
          const rv = os.roughVal;
          const rvEdge = Math.min(176, rv + 34);
          for (let l = 0; l < os.lobes.length; l++) {
            const lb = os.lobes[l];
            const lx = ox + lb.ox * w;
            const ly = oy + lb.oy * h;
            const rx = lb.rx * w * 1.35;
            const ry = lb.ry * h * 1.35;
            const maxR = Math.max(rx, ry);
            g.save();
            g.translate(lx, ly);
            g.rotate(lb.ang);
            const grad = g.createRadialGradient(0, 0, maxR * 0.18, 0, 0, maxR);
            grad.addColorStop(0.0, "rgba(" + rv + "," + rv + "," + rv + ",0.72)");
            grad.addColorStop(0.58, "rgba(" + rvEdge + "," + rvEdge + "," + rvEdge + ",0.46)");
            grad.addColorStop(1.0, "rgba(191, 191, 191, 0)");
            g.fillStyle = grad;
            g.beginPath();
            g.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2);
            g.fill();
            g.restore();
          }
        }

        // Dirt-filled saw-cut control joints matte (~0.88 = rgb 225)
        const step = w / 2;
        g.fillStyle = "rgb(225, 225, 225)";
        for (let k = 0; k < 2; k++) {
          const p = Math.floor(k * step);
          g.fillRect(p - 2, 0, 5, h);
          g.fillRect(0, p - 2, w, 5);
        }
      }, 1, 1, true);

      // 3. 1024x1024 Power-Troweled Concrete Micro-Grain & Control-Joint Normal Map
      const hCanvas = document.createElement("canvas");
      hCanvas.width = 1024;
      hCanvas.height = 1024;
      const hg = hCanvas.getContext("2d");
      hg.fillStyle = "rgb(138, 138, 138)";
      hg.fillRect(0, 0, 1024, 1024);

      // Subtle concrete aggregate micro-relief
      const fineH = buildNoiseStamp(309, 118, 158, 0.24);
      hg.fillStyle = hg.createPattern(fineH, "repeat");
      hg.fillRect(0, 0, 1024, 1024);

      // Subtle concrete power-trowel macro swirl arcs
      hg.strokeStyle = "rgba(154, 154, 154, 0.18)";
      hg.lineWidth = 10;
      for (let i = 0; i < 24; i++) {
        hg.beginPath();
        hg.arc(rng() * 1024, rng() * 1024, 48 + rng() * 120, rng() * Math.PI, rng() * Math.PI + 1.5);
        hg.stroke();
      }
      // Subtle recessed shrinkage hairlines
      hg.strokeStyle = "rgba(86, 86, 86, 0.62)";
      hg.lineWidth = 1.6;
      for (let i = 0; i < cracks.length; i++) {
        const pts = cracks[i];
        hg.beginPath();
        hg.moveTo(pts[0][0] * 1024, pts[0][1] * 1024);
        for (let p = 1; p < pts.length; p++) hg.lineTo(pts[p][0] * 1024, pts[p][1] * 1024);
        hg.stroke();
      }
      // Crisp beveled saw-cut control joints every 2.0m
      const stepN = 1024 / 2;
      for (let k = 0; k < 2; k++) {
        const p = Math.floor(k * stepN);
        hg.fillStyle = "rgb(66, 66, 66)";
        hg.fillRect(p - 1, 0, 4, 1024);
        hg.fillRect(0, p - 1, 1024, 4);
      }
      const normalTex = makeNormalTexFromCanvas(hCanvas, 1.35, 1, 1);

      return { map: colorTex, roughnessMap: roughTex, normalMap: normalTex };
    }

    // Generate High-Resolution Shipping Bay Concrete Floor Grime, Curved Forklift/AGV Tire Skid Arcs,
    // Pallet Drag Scuffs, Dock-Leveler Pit Oil Seepage, Main Aisle Tire Tracks & Concrete Expansion-Joint Dust!
    function buildDockFloorGrimeTextures() {
      const rng = mulberry32(8421);

      // Helper: draw curved dual-wheel forklift/AGV tire skid arc with chevron tread breaks
      function drawTireArc(g, x0, y0, cx1, cy1, cx2, cy2, x1, y1, widthPx, alpha, wheelSpacingPx) {
        const steps = 64;
        for (let wheel = -0.5; wheel <= 0.5; wheel += 1.0) {
          const off = wheel * wheelSpacingPx;
          g.save();
          g.lineCap = "round";
          g.lineJoin = "round";
          const pts = [];
          for (let s = 0; s <= steps; s++) {
            const t = s / steps;
            const mt = 1 - t;
            const px = mt * mt * mt * x0 + 3 * mt * mt * t * cx1 + 3 * mt * t * t * cx2 + t * t * t * x1;
            const py = mt * mt * mt * y0 + 3 * mt * mt * t * cy1 + 3 * mt * t * t * cy2 + t * t * t * y1;
            const tx = 3 * mt * mt * (cx1 - x0) + 6 * mt * t * (cx2 - cx1) + 3 * t * t * (x1 - cx2);
            const ty = 3 * mt * mt * (cy1 - y0) + 6 * mt * t * (cy2 - cy1) + 3 * t * t * (y1 - cy2);
            const len = Math.hypot(tx, ty) || 1;
            const nx = -ty / len;
            const ny = tx / len;
            pts.push([px + nx * off, py + ny * off, tx / len, ty / len, nx, ny]);
          }
          // Soft outer rubber smear halo
          g.strokeStyle = "rgba(10, 12, 14, " + (alpha * 0.44).toFixed(3) + ")";
          g.lineWidth = widthPx * 1.48;
          g.beginPath();
          for (let s = 0; s < pts.length; s++) {
            if (s === 0) g.moveTo(pts[s][0], pts[s][1]); else g.lineTo(pts[s][0], pts[s][1]);
          }
          g.stroke();
          // Core dark vulcanized rubber skid streak
          g.strokeStyle = "rgba(8, 9, 11, " + alpha.toFixed(3) + ")";
          g.lineWidth = widthPx;
          g.beginPath();
          for (let s = 0; s < pts.length; s++) {
            if (s === 0) g.moveTo(pts[s][0], pts[s][1]); else g.lineTo(pts[s][0], pts[s][1]);
          }
          g.stroke();
          // Stamped lug/chevron tire tread texture across the turning arc
          g.strokeStyle = "rgba(5, 6, 8, " + Math.min(0.88, alpha * 1.18).toFixed(3) + ")";
          g.lineWidth = Math.max(2, widthPx * 0.16);
          for (let s = 2; s < pts.length - 2; s += 2) {
            const p = pts[s];
            const hw = widthPx * 0.48;
            g.beginPath();
            g.moveTo(p[0] - p[4] * hw, p[1] - p[5] * hw);
            g.lineTo(p[0] + p[2] * 5, p[1] + p[3] * 5);
            g.lineTo(p[0] + p[4] * hw, p[1] + p[5] * hw);
            g.stroke();
          }
          g.restore();
        }
      }

      // 1. 1024x1024 Shipping Bay Apron Color+Alpha Decal (maps 6.4m X by 5.2m Z around each dock leveler!)
      const bayMap = makeCanvasTex(1024, 1024, function (g, w, h) {
        g.clearRect(0, 0, w, h);

        // Weathered dusty concrete grime clouds & expansion-joint dust across the bay apron
        for (let i = 0; i < 42; i++) {
          const cx = (0.08 + rng() * 0.84) * w;
          const cy = (0.08 + rng() * 0.84) * h;
          const rad = (0.07 + rng() * 0.15) * w;
          const isDust = rng() > 0.44;
          const grad = g.createRadialGradient(cx, cy, rad * 0.08, cx, cy, rad);
          grad.addColorStop(0.0, isDust ? "rgba(138, 132, 122, 0.28)" : "rgba(20, 21, 22, 0.32)");
          grad.addColorStop(0.6, isDust ? "rgba(118, 112, 104, 0.12)" : "rgba(24, 25, 26, 0.14)");
          grad.addColorStop(1.0, "rgba(0, 0, 0, 0)");
          g.fillStyle = grad;
          g.beginPath();
          g.arc(cx, cy, rad, 0, Math.PI * 2);
          g.fill();
        }

        // Weathered concrete expansion-joint dust lines parallel & perpendicular to dock apron
        const jointsX = [0.24, 0.54, 0.84];
        const jointsY = [0.22, 0.50, 0.78];
        for (let i = 0; i < jointsX.length; i++) {
          const jx = jointsX[i] * w;
          const dustGrad = g.createLinearGradient(jx - 26, 0, jx + 26, 0);
          dustGrad.addColorStop(0.0, "rgba(128, 122, 112, 0)");
          dustGrad.addColorStop(0.45, "rgba(128, 122, 112, 0.26)");
          dustGrad.addColorStop(0.50, "rgba(16, 17, 19, 0.52)");
          dustGrad.addColorStop(0.55, "rgba(128, 122, 112, 0.24)");
          dustGrad.addColorStop(1.0, "rgba(128, 122, 112, 0)");
          g.fillStyle = dustGrad;
          g.fillRect(jx - 26, h * 0.06, 52, h * 0.88);
        }
        for (let i = 0; i < jointsY.length; i++) {
          const jy = jointsY[i] * h;
          const dustGrad = g.createLinearGradient(0, jy - 22, 0, jy + 22);
          dustGrad.addColorStop(0.0, "rgba(124, 118, 108, 0)");
          dustGrad.addColorStop(0.45, "rgba(124, 118, 108, 0.22)");
          dustGrad.addColorStop(0.50, "rgba(16, 17, 19, 0.44)");
          dustGrad.addColorStop(0.55, "rgba(124, 118, 108, 0.20)");
          dustGrad.addColorStop(1.0, "rgba(124, 118, 108, 0)");
          g.fillStyle = dustGrad;
          g.fillRect(w * 0.06, jy - 22, w * 0.88, 44);
        }

        // Curved dark rubber forklift & AGV tire skid arcs sweeping into the dock leveler ramp!
        drawTireArc(g, 0.12 * w, 0.10 * h, 0.24 * w, 0.40 * h, 0.42 * w, 0.46 * h, 0.68 * w, 0.48 * h, 19, 0.54, 108);
        drawTireArc(g, 0.16 * w, 0.90 * h, 0.28 * w, 0.62 * h, 0.44 * w, 0.56 * h, 0.68 * w, 0.53 * h, 18, 0.52, 104);
        drawTireArc(g, 0.08 * w, 0.34 * h, 0.26 * w, 0.44 * h, 0.40 * w, 0.50 * h, 0.64 * w, 0.51 * h, 15, 0.40, 88);
        drawTireArc(g, 0.34 * w, 0.86 * h, 0.42 * w, 0.70 * h, 0.48 * w, 0.54 * h, 0.66 * w, 0.45 * h, 16, 0.42, 94);
        drawTireArc(g, 0.36 * w, 0.20 * h, 0.44 * w, 0.36 * h, 0.48 * w, 0.62 * h, 0.36 * w, 0.80 * h, 14, 0.36, 74);

        // Pallet drag scuffs & scraped epoxy scratch fans approaching the dock leveler
        for (let i = 0; i < 48; i++) {
          const sx = (0.18 + rng() * 0.38) * w;
          const sy = (0.16 + rng() * 0.68) * h;
          const len = (0.05 + rng() * 0.14) * w;
          const ang = (rng() - 0.5) * 0.55;
          const pale = rng() > 0.42;
          g.strokeStyle = pale
            ? ("rgba(156, 150, 140, " + (0.18 + rng() * 0.20).toFixed(3) + ")")
            : ("rgba(26, 22, 18, " + (0.18 + rng() * 0.20).toFixed(3) + ")");
          g.lineWidth = 1.8 + rng() * 4.2;
          g.lineCap = "round";
          g.beginPath();
          g.moveTo(sx, sy);
          g.lineTo(sx + Math.cos(ang) * len, sy + Math.sin(ang) * len);
          g.stroke();
        }

        // Oil & hydraulic grease seepage stains creeping outward from dock-leveler pit curb seams
        const oilSeams = [
          [0.545, 0.34, 0.088, 0.052],
          [0.540, 0.50, 0.112, 0.062],
          [0.548, 0.67, 0.084, 0.048],
          [0.640, 0.24, 0.078, 0.042],
          [0.740, 0.76, 0.086, 0.046],
          [0.485, 0.58, 0.068, 0.054]
        ];
        for (let i = 0; i < oilSeams.length; i++) {
          const os = oilSeams[i];
          const ox = os[0] * w;
          const oy = os[1] * h;
          const rx = os[2] * w;
          const ry = os[3] * h;
          g.save();
          g.translate(ox, oy);
          const grad = g.createRadialGradient(0, 0, rx * 0.10, 0, 0, Math.max(rx, ry));
          grad.addColorStop(0.0, "rgba(10, 9, 8, 0.68)");
          grad.addColorStop(0.45, "rgba(20, 17, 12, 0.42)");
          grad.addColorStop(0.80, "rgba(38, 30, 20, 0.16)");
          grad.addColorStop(1.0, "rgba(0, 0, 0, 0)");
          g.fillStyle = grad;
          g.beginPath();
          g.ellipse(0, 0, rx, ry, (rng() - 0.5) * 0.35, 0, Math.PI * 2);
          g.fill();
          g.restore();
        }

        // Gritty floor dust & exhaust darkening along East dock wall base
        const wallGrad = g.createLinearGradient(w * 0.82, 0, w, 0);
        wallGrad.addColorStop(0.0, "rgba(24, 22, 19, 0)");
        wallGrad.addColorStop(0.65, "rgba(24, 22, 19, 0.32)");
        wallGrad.addColorStop(1.0, "rgba(16, 15, 13, 0.48)");
        g.fillStyle = wallGrad;
        g.fillRect(w * 0.82, 0, w * 0.18, h);

        // Soft edge alpha feathering so decal edges NEVER show a rectangular seam on the concrete floor!
        g.globalCompositeOperation = "destination-in";
        const fx = g.createLinearGradient(0, 0, w, 0);
        fx.addColorStop(0.00, "rgba(255,255,255,0)");
        fx.addColorStop(0.10, "rgba(255,255,255,1)");
        fx.addColorStop(0.94, "rgba(255,255,255,1)");
        fx.addColorStop(1.00, "rgba(255,255,255,0)");
        g.fillStyle = fx;
        g.fillRect(0, 0, w, h);
        const fy = g.createLinearGradient(0, 0, 0, h);
        fy.addColorStop(0.00, "rgba(255,255,255,0)");
        fy.addColorStop(0.10, "rgba(255,255,255,1)");
        fy.addColorStop(0.90, "rgba(255,255,255,1)");
        fy.addColorStop(1.00, "rgba(255,255,255,0)");
        g.fillStyle = fy;
        g.fillRect(0, 0, w, h);
        g.globalCompositeOperation = "source-over";
      }, 1, 1, false);
      bayMap.wrapS = bayMap.wrapT = THREE.ClampToEdgeWrapping;

      // 2. 512x512 Linear Roughness Map (matte rubber tires ~0.84, dusty concrete ~0.88, wet oil seepage ~0.18!)
      const bayRough = makeCanvasTex(512, 512, function (g, w, h) {
        g.fillStyle = "rgb(218, 218, 218)";
        g.fillRect(0, 0, w, h);
        const oilSeams = [
          [0.545, 0.34, 0.095, 0.056],
          [0.540, 0.50, 0.115, 0.066],
          [0.548, 0.67, 0.088, 0.052],
          [0.640, 0.24, 0.082, 0.046],
          [0.740, 0.76, 0.090, 0.050],
          [0.485, 0.58, 0.068, 0.058]
        ];
        for (let i = 0; i < oilSeams.length; i++) {
          const os = oilSeams[i];
          const ox = os[0] * w;
          const oy = os[1] * h;
          const rad = Math.max(os[2] * w, os[3] * h);
          const grad = g.createRadialGradient(ox, oy, rad * 0.12, ox, oy, rad);
          grad.addColorStop(0.0, "rgb(44, 44, 44)");
          grad.addColorStop(0.55, "rgb(82, 82, 82)");
          grad.addColorStop(1.0, "rgb(218, 218, 218)");
          g.fillStyle = grad;
          g.beginPath();
          g.arc(ox, oy, rad, 0, Math.PI * 2);
          g.fill();
        }
      }, 1, 1, true);
      bayRough.wrapS = bayRough.wrapT = THREE.ClampToEdgeWrapping;

      // 3. 512x512 Tiled East Shipping Corridor Longitudinal Tire-Track & Dust Strip Decal
      const laneMap = makeCanvasTex(512, 512, function (g, w, h) {
        g.clearRect(0, 0, w, h);
        for (let i = 0; i < 22; i++) {
          const cx = (0.14 + rng() * 0.72) * w;
          const cy = rng() * h;
          const rad = 42 + rng() * 82;
          const grad = g.createRadialGradient(cx, cy, 6, cx, cy, rad);
          grad.addColorStop(0.0, rng() > 0.48 ? "rgba(132, 126, 116, 0.20)" : "rgba(18, 20, 22, 0.24)");
          grad.addColorStop(1.0, "rgba(0, 0, 0, 0)");
          g.fillStyle = grad;
          g.beginPath();
          g.arc(cx, cy, rad, 0, Math.PI * 2);
          g.fill();
        }
        // Dual parallel longitudinal AGV / forklift tire wear tracks along Z
        const trackXs = [0.24, 0.42, 0.58, 0.76];
        for (let i = 0; i < trackXs.length; i++) {
          const tx = trackXs[i] * w;
          g.strokeStyle = "rgba(10, 12, 14, " + (i % 2 === 0 ? "0.34" : "0.28") + ")";
          g.lineWidth = 20;
          g.beginPath();
          for (let y = 0; y <= h; y += 32) {
            const wx = tx + Math.sin((y / h) * Math.PI * 2 + i * 1.4) * 10;
            if (y === 0) g.moveTo(wx, y); else g.lineTo(wx, y);
          }
          g.stroke();
        }
        // Horizontal concrete expansion-joint dust seam every 4.0m
        const jGrad = g.createLinearGradient(0, h * 0.46, 0, h * 0.54);
        jGrad.addColorStop(0.0, "rgba(128, 122, 112, 0)");
        jGrad.addColorStop(0.45, "rgba(128, 122, 112, 0.22)");
        jGrad.addColorStop(0.50, "rgba(16, 18, 20, 0.42)");
        jGrad.addColorStop(0.55, "rgba(128, 122, 112, 0.20)");
        jGrad.addColorStop(1.0, "rgba(128, 122, 112, 0)");
        g.fillStyle = jGrad;
        g.fillRect(w * 0.08, h * 0.46, w * 0.84, h * 0.08);

        g.globalCompositeOperation = "destination-in";
        const fx = g.createLinearGradient(0, 0, w, 0);
        fx.addColorStop(0.00, "rgba(255,255,255,0)");
        fx.addColorStop(0.14, "rgba(255,255,255,1)");
        fx.addColorStop(0.86, "rgba(255,255,255,1)");
        fx.addColorStop(1.00, "rgba(255,255,255,0)");
        g.fillStyle = fx;
        g.fillRect(0, 0, w, h);
        g.globalCompositeOperation = "source-over";
      }, 1, 1, false);
      laneMap.wrapS = THREE.ClampToEdgeWrapping;
      laneMap.wrapT = THREE.RepeatWrapping;

      // 4. 512x256 Main Factory Transport Aisle Twin-Wheel Rubber Tire-Scuff & Dusty Track Decal (runs along X)
      const aisleTireMap = makeCanvasTex(512, 256, function (g, w, h) {
        g.clearRect(0, 0, w, h);
        // Subtle chalky center dust wear + dual dark vulcanized AGV/forklift wheel paths
        const wheelYs = [0.27, 0.42, 0.58, 0.73];
        for (let i = 0; i < wheelYs.length; i++) {
          const wy = wheelYs[i] * h;
          const isInner = (i === 1 || i === 2);
          g.strokeStyle = isInner ? "rgba(14, 16, 18, 0.30)" : "rgba(16, 18, 20, 0.22)";
          g.lineWidth = isInner ? 18 : 13;
          g.beginPath();
          for (let x = 0; x <= w; x += 32) {
            const dy = Math.sin((x / w) * Math.PI * 2 + i * 1.7) * 5;
            if (x === 0) g.moveTo(x, wy + dy); else g.lineTo(x, wy + dy);
          }
          g.stroke();
        }
        // Subtle dusty tire scrub clouds & brake marks
        for (let i = 0; i < 24; i++) {
          const cx = rng() * w;
          const cy = (0.20 + rng() * 0.60) * h;
          const rx = 24 + rng() * 64;
          const ry = 8 + rng() * 18;
          const grad = g.createRadialGradient(cx, cy, 2, cx, cy, rx);
          grad.addColorStop(0.0, rng() > 0.45 ? "rgba(128, 124, 116, 0.16)" : "rgba(14, 16, 18, 0.22)");
          grad.addColorStop(1.0, "rgba(0, 0, 0, 0)");
          g.fillStyle = grad;
          g.beginPath();
          g.ellipse(cx, cy, rx, ry, (rng() - 0.5) * 0.2, 0, Math.PI * 2);
          g.fill();
        }
        // Soft vertical feathering at top & bottom of aisle corridor
        g.globalCompositeOperation = "destination-in";
        const fy = g.createLinearGradient(0, 0, 0, h);
        fy.addColorStop(0.00, "rgba(255,255,255,0)");
        fy.addColorStop(0.16, "rgba(255,255,255,1)");
        fy.addColorStop(0.84, "rgba(255,255,255,1)");
        fy.addColorStop(1.00, "rgba(255,255,255,0)");
        g.fillStyle = fy;
        g.fillRect(0, 0, w, h);
        g.globalCompositeOperation = "source-over";
      }, 1, 1, false);
      aisleTireMap.wrapS = THREE.RepeatWrapping;
      aisleTireMap.wrapT = THREE.ClampToEdgeWrapping;

      return { bayMap: bayMap, bayRough: bayRough, laneMap: laneMap, aisleTireMap: aisleTireMap };
    }

    // Generate Fluted Corrugated Galvanized Steel Roof Deck PBR Suite (albedo + normal + roughness)
    function buildRoofDeckPbrTextures() {
      const rng = mulberry32(7109);
      const fluteCount = 8;
      const colorTex = makeCanvasTex(512, 512, function (g, w, h) {
        const fw = w / fluteCount;
        for (let i = 0; i < fluteCount; i++) {
          const x = i * fw;
          const grad = g.createLinearGradient(x, 0, x + fw, 0);
          grad.addColorStop(0.00, "#5e6670");
          grad.addColorStop(0.18, "#868f9a");
          grad.addColorStop(0.45, "#949da8");
          grad.addColorStop(0.55, "#606872");
          grad.addColorStop(0.85, "#505862");
          grad.addColorStop(1.00, "#5e6670");
          g.fillStyle = grad;
          g.fillRect(x, 0, fw + 1, h);
        }
        // Subtle industrial dust streaks & sheet lap joints across roof decking
        for (let i = 0; i < 36; i++) {
          g.fillStyle = rng() > 0.5 ? "rgba(182, 188, 196, 0.08)" : "rgba(38, 42, 48, 0.10)";
          g.fillRect(rng() * w, rng() * h, 18 + rng() * 64, 40 + rng() * 140);
        }
        g.fillStyle = "rgba(32, 36, 42, 0.34)";
        g.fillRect(0, h * 0.5 - 2, w, 4);
      }, 1, 1, false);

      const hCanvas = document.createElement("canvas");
      hCanvas.width = 256;
      hCanvas.height = 256;
      const hg = hCanvas.getContext("2d");
      const fwH = 256 / fluteCount;
      for (let i = 0; i < fluteCount; i++) {
        const x = i * fwH;
        const grad = hg.createLinearGradient(x, 0, x + fwH, 0);
        grad.addColorStop(0.00, "rgb(90,90,90)");
        grad.addColorStop(0.18, "rgb(205,205,205)");
        grad.addColorStop(0.46, "rgb(212,212,212)");
        grad.addColorStop(0.58, "rgb(82,82,82)");
        grad.addColorStop(0.88, "rgb(78,78,78)");
        grad.addColorStop(1.00, "rgb(90,90,90)");
        hg.fillStyle = grad;
        hg.fillRect(x, 0, fwH + 1, 256);
      }
      const normalTex = makeNormalTexFromCanvas(hCanvas, 1.8, 1, 1);

      const roughTex = makeCanvasTex(256, 256, function (g, w, h) {
        g.fillStyle = "rgb(174, 174, 174)"; // ~0.68 satin industrial primer-galv underside
        g.fillRect(0, 0, w, h);
        for (let i = 0; i < 32; i++) {
          const v = Math.round(154 + rng() * 44);
          g.fillStyle = "rgba(" + v + "," + v + "," + v + ",0.36)";
          g.fillRect(rng() * w, rng() * h, 18 + rng() * 52, 24 + rng() * 78);
        }
      }, 1, 1, true);

      return { map: colorTex, normalMap: normalTex, roughnessMap: roughTex };
    }

    // Generate Galvanized Spiral-Lock-Seam Round HVAC Duct PBR Suite (albedo + normal + roughness)
    function buildSpiralDuctPbrTextures() {
      const rng = mulberry32(7213);
      const colorTex = makeCanvasTex(512, 256, function (g, w, h) {
        g.fillStyle = "#adb6c0";
        g.fillRect(0, 0, w, h);
        // Galvanized zinc spangle crystalline patina flecks
        for (let i = 0; i < 420; i++) {
          const v = Math.round(156 + rng() * 54);
          g.fillStyle = "rgba(" + v + "," + (v + 3) + "," + (v + 6) + ",0.34)";
          g.fillRect(rng() * w, rng() * h, 6 + rng() * 18, 4 + rng() * 14);
        }
        // Helical spiral-lock-seam ribs wrapping diagonally along the cylindrical duct
        for (let k = -h; k < w + h; k += 44) {
          g.strokeStyle = "rgba(56, 62, 70, 0.56)";
          g.lineWidth = 4;
          g.beginPath();
          g.moveTo(k, 0);
          g.lineTo(k + 54, h);
          g.stroke();

          g.strokeStyle = "rgba(232, 238, 246, 0.44)";
          g.lineWidth = 2.5;
          g.beginPath();
          g.moveTo(k + 4, 0);
          g.lineTo(k + 58, h);
          g.stroke();
        }
      }, 3, 1, false);

      const hCanvas = document.createElement("canvas");
      hCanvas.width = 512;
      hCanvas.height = 256;
      const hg = hCanvas.getContext("2d");
      hg.fillStyle = "rgb(128, 128, 128)";
      hg.fillRect(0, 0, 512, 256);
      for (let k = -256; k < 768; k += 44) {
        hg.strokeStyle = "rgb(220, 220, 220)";
        hg.lineWidth = 5;
        hg.beginPath();
        hg.moveTo(k + 3, 0);
        hg.lineTo(k + 57, 256);
        hg.stroke();
        hg.strokeStyle = "rgb(52, 52, 52)";
        hg.lineWidth = 3;
        hg.beginPath();
        hg.moveTo(k, 0);
        hg.lineTo(k + 54, 256);
        hg.stroke();
      }
      const normalTex = makeNormalTexFromCanvas(hCanvas, 1.5, 3, 1);

      const roughTex = makeCanvasTex(256, 128, function (g, w, h) {
        g.fillStyle = "rgb(88, 88, 88)"; // ~0.34 bright galvanized sheen
        g.fillRect(0, 0, w, h);
        for (let i = 0; i < 160; i++) {
          const v = Math.round(72 + rng() * 48);
          g.fillStyle = "rgba(" + v + "," + v + "," + v + ",0.45)";
          g.fillRect(rng() * w, rng() * h, 6 + rng() * 18, 4 + rng() * 12);
        }
      }, 3, 1, true);

      return { map: colorTex, normalMap: normalTex, roughnessMap: roughTex };
    }

    // Generate Grime-Rimmed Translucent Wired-Glass Shipping Dock Door Window Pane PBR Suite
    // Eliminates flat solid-white dock window tell in BOTH 4x MSAA raster AND 64-spp GPU Path Tracing!
    function buildDockGlassTextures() {
      const rng = mulberry32(7331);
      function paintPane(g, w, h, isEmissive) {
        // Soft overcast Michigan daylight gradient (#b2c8dc top -> #d8e6f2 mid -> #a8bccb lower dusty sill)
        const sky = g.createLinearGradient(0, 0, 0, h);
        sky.addColorStop(0.00, isEmissive ? "#8ea8be" : "#9db6cc");
        sky.addColorStop(0.32, isEmissive ? "#c2d6e8" : "#d8e6f2");
        sky.addColorStop(0.68, isEmissive ? "#b6cadb" : "#cadbe8");
        sky.addColorStop(1.00, isEmissive ? "#6e7e8c" : "#7e8e9c");
        g.fillStyle = sky;
        g.fillRect(0, 0, w, h);

        // Soft diffused industrial sky halation glow in center of each half-pane (u=0.25 and u=0.75)
        const centers = [0.26, 0.74];
        for (let c = 0; c < centers.length; c++) {
          const cx = centers[c] * w;
          const cy = h * 0.44;
          const rad = w * 0.24;
          const glow = g.createRadialGradient(cx, cy, rad * 0.08, cx, cy, rad);
          glow.addColorStop(0.0, isEmissive ? "rgba(228, 240, 250, 0.52)" : "rgba(232, 242, 252, 0.44)");
          glow.addColorStop(0.65, "rgba(196, 214, 230, 0.14)");
          glow.addColorStop(1.0, "rgba(150, 170, 188, 0)");
          g.fillStyle = glow;
          g.fillRect(cx - rad, cy - rad, rad * 2, rad * 2);
        }

        // Subtle frosted glass mottling & condensation haze patches
        for (let i = 0; i < 48; i++) {
          const cx = rng() * w;
          const cy = rng() * h;
          const rad = 18 + rng() * 58;
          const grad = g.createRadialGradient(cx, cy, 4, cx, cy, rad);
          grad.addColorStop(0.0, rng() > 0.46 ? "rgba(236, 244, 252, 0.14)" : "rgba(74, 84, 94, 0.20)");
          grad.addColorStop(1.0, "rgba(140, 155, 168, 0)");
          g.fillStyle = grad;
          g.beginPath();
          g.arc(cx, cy, rad, 0, Math.PI * 2);
          g.fill();
        }

        // Embedded industrial safety wired-glass diamond reinforcement mesh
        g.strokeStyle = isEmissive ? "rgba(44, 52, 60, 0.34)" : "rgba(48, 56, 64, 0.42)";
        g.lineWidth = 1.4;
        const step = 22;
        for (let x = -h; x < w + h; x += step) {
          g.beginPath();
          g.moveTo(x, 0);
          g.lineTo(x + h, h);
          g.stroke();
          g.beginPath();
          g.moveTo(x + h, 0);
          g.lineTo(x, h);
          g.stroke();
        }

        // Vertical rainwater / condensation grime drip streaks descending from top gasket
        for (let i = 0; i < 38; i++) {
          const sx = (0.04 + rng() * 0.92) * w;
          const sy = rng() * h * 0.35;
          const slen = 36 + rng() * (h * 0.55);
          const dg = g.createLinearGradient(sx, sy, sx, sy + slen);
          dg.addColorStop(0.0, "rgba(52, 58, 62, 0.28)");
          dg.addColorStop(0.7, "rgba(62, 68, 72, 0.12)");
          dg.addColorStop(1.0, "rgba(62, 68, 72, 0)");
          g.strokeStyle = dg;
          g.lineWidth = 1.6 + rng() * 3.2;
          g.beginPath();
          g.moveTo(sx, sy);
          g.lineTo(sx + (rng() - 0.5) * 4, sy + slen);
          g.stroke();
        }

        // Heavy dusty perimeter vignette & rubber gasket grime seal around outer frame + center mullion bar
        const edgeX = g.createLinearGradient(0, 0, w, 0);
        edgeX.addColorStop(0.00, "rgba(30, 34, 38, 0.78)");
        edgeX.addColorStop(0.07, "rgba(44, 48, 52, 0.24)");
        edgeX.addColorStop(0.16, "rgba(44, 48, 52, 0.00)");
        edgeX.addColorStop(0.45, "rgba(44, 48, 52, 0.00)");
        edgeX.addColorStop(0.50, "rgba(28, 32, 36, 0.68)");
        edgeX.addColorStop(0.55, "rgba(44, 48, 52, 0.00)");
        edgeX.addColorStop(0.84, "rgba(44, 48, 52, 0.00)");
        edgeX.addColorStop(0.93, "rgba(44, 48, 52, 0.24)");
        edgeX.addColorStop(1.00, "rgba(30, 34, 38, 0.78)");
        g.fillStyle = edgeX;
        g.fillRect(0, 0, w, h);

        const edgeY = g.createLinearGradient(0, 0, 0, h);
        edgeY.addColorStop(0.00, "rgba(28, 32, 36, 0.76)");
        edgeY.addColorStop(0.14, "rgba(46, 50, 54, 0.20)");
        edgeY.addColorStop(0.28, "rgba(46, 50, 54, 0.00)");
        edgeY.addColorStop(0.68, "rgba(52, 54, 52, 0.04)");
        edgeY.addColorStop(0.86, "rgba(48, 46, 42, 0.42)");
        edgeY.addColorStop(1.00, "rgba(26, 28, 30, 0.84)");
        g.fillStyle = edgeY;
        g.fillRect(0, 0, w, h);
      }

      const map = makeCanvasTex(512, 256, function (g, w, h) { paintPane(g, w, h, false); }, 1, 1, false);
      map.wrapS = map.wrapT = THREE.ClampToEdgeWrapping;
      const emissiveMap = makeCanvasTex(512, 256, function (g, w, h) { paintPane(g, w, h, true); }, 1, 1, false);
      emissiveMap.wrapS = emissiveMap.wrapT = THREE.ClampToEdgeWrapping;

      // Roughness: smoother ~0.28 glass center, rougher ~0.68 dusty perimeter corners & lower sill!
      const roughnessMap = makeCanvasTex(256, 128, function (g, w, h) {
        g.fillStyle = "rgb(78, 78, 78)";
        g.fillRect(0, 0, w, h);
        const rim = g.createLinearGradient(0, 0, 0, h);
        rim.addColorStop(0.00, "rgba(176, 176, 176, 0.82)");
        rim.addColorStop(0.22, "rgba(120, 120, 120, 0.20)");
        rim.addColorStop(0.72, "rgba(110, 110, 110, 0.16)");
        rim.addColorStop(1.00, "rgba(192, 192, 192, 0.90)");
        g.fillStyle = rim;
        g.fillRect(0, 0, w, h);
        for (let i = 0; i < 42; i++) {
          const v = Math.round(92 + rng() * 88);
          g.fillStyle = "rgba(" + v + "," + v + "," + v + ",0.35)";
          g.beginPath();
          g.arc(rng() * w, rng() * h, 8 + rng() * 26, 0, Math.PI * 2);
          g.fill();
        }
      }, 1, 1, true);
      roughnessMap.wrapS = roughnessMap.wrapT = THREE.ClampToEdgeWrapping;

      return { map: map, emissiveMap: emissiveMap, roughnessMap: roughnessMap };
    }

    // Generate Weathered Pine/Oak Shipping Pallet Wood Grain Texture (scuffs, knots, forklift scrapes & HT stamp)
    function buildWeatheredWoodPalletTex() {
      const rng = mulberry32(7419);
      const map = makeCanvasTex(512, 256, function (g, w, h) {
        g.fillStyle = "#8a6d4b";
        g.fillRect(0, 0, w, h);
        // Horizontal weathered lumber grain fibers
        for (let y = 0; y < h; y += 2) {
          const v = Math.round((rng() - 0.5) * 26);
          g.fillStyle = "rgb(" + (136 + v) + "," + (108 + v) + "," + (74 + Math.round(v * 0.7)) + ")";
          g.fillRect(0, y, w, 2);
        }
        // Gray sun/moisture weathering streaks & dark forklift tine grease smudges
        for (let i = 0; i < 36; i++) {
          const gx = rng() * w;
          const gy = rng() * h;
          const gw = 38 + rng() * 140;
          const gh = 6 + rng() * 22;
          g.fillStyle = rng() > 0.45 ? "rgba(104, 98, 88, 0.26)" : "rgba(38, 30, 22, 0.28)";
          g.fillRect(gx, gy, gw, gh);
        }
        // Wood knots & dark nail heads
        for (let i = 0; i < 12; i++) {
          g.fillStyle = "rgba(52, 36, 20, 0.52)";
          g.beginPath();
          g.ellipse(rng() * w, rng() * h, 6 + rng() * 10, 3 + rng() * 5, 0, 0, Math.PI * 2);
          g.fill();
        }
        // Subtle heat-treat shipping stencil mark
        g.fillStyle = "rgba(28, 22, 16, 0.56)";
        g.font = "700 22px monospace";
        g.fillText("HT  US-48120", 28, h * 0.62);
      }, 1, 1, false);
      return map;
    }

    // Generate Scuffed OSHA Yellow/Black Diagonal Caution Striping Texture (chipped paint & forklift scuffs!)
    function buildScuffedHazardTex() {
      const rng = mulberry32(7523);
      return makeCanvasTex(256, 256, function (g, w, h) {
        g.fillStyle = "#cc9418";
        g.fillRect(0, 0, w, h);
        g.fillStyle = "#181b20";
        for (let i = -h; i < w + h; i += 64) {
          g.beginPath();
          g.moveTo(i, 0);
          g.lineTo(i + 32, 0);
          g.lineTo(i - h + 32, h);
          g.lineTo(i - h, h);
          g.closePath();
          g.fill();
        }
        // Realistic forklift scrape chips exposing dark primer steel & shop dust
        for (let i = 0; i < 120; i++) {
          const sx = rng() * w;
          const sy = rng() * h;
          const sw = 3 + rng() * 18;
          const sh = 2 + rng() * 7;
          g.fillStyle = rng() > 0.42 ? "rgba(56, 60, 66, 0.62)" : "rgba(18, 20, 22, 0.46)";
          g.fillRect(sx, sy, sw, sh);
        }
        // Lower floor-level grease & exhaust darkening gradient
        const grime = g.createLinearGradient(0, h * 0.55, 0, h);
        grime.addColorStop(0, "rgba(22, 20, 18, 0)");
        grime.addColorStop(1, "rgba(16, 15, 14, 0.54)");
        g.fillStyle = grime;
        g.fillRect(0, h * 0.55, w, h * 0.45);
      }, 1, 1, false);
    }

    // Generate Crisp Weathered Industrial Hazard / Lockout-Tagout / Forklift Safety Placards
    function buildHazardPlacardTex(kind) {
      const rng = mulberry32(kind === "hv" ? 7601 : (kind === "loto" ? 7607 : 7613));
      return makeCanvasTex(256, 192, function (g, w, h) {
        g.fillStyle = "#dedcd4";
        g.fillRect(0, 0, w, h);
        g.strokeStyle = "#1a1e24";
        g.lineWidth = 8;
        g.strokeRect(5, 5, w - 10, h - 10);
        if (kind === "hv") {
          g.fillStyle = "#b82420";
          g.fillRect(10, 10, w - 20, 56);
          g.fillStyle = "#f4f2ec";
          g.font = "900 30px sans-serif";
          g.textAlign = "center";
          g.fillText("DANGER", w * 0.5, 49);
          g.fillStyle = "#16191e";
          g.font = "800 22px sans-serif";
          g.fillText("480V HIGH VOLTAGE", w * 0.5, 108);
          g.font = "700 15px monospace";
          g.fillText("AUTHORIZED PERSONNEL ONLY", w * 0.5, 144);
        } else if (kind === "loto") {
          g.fillStyle = "#b82420";
          g.fillRect(10, 10, w - 20, 56);
          g.fillStyle = "#f4f2ec";
          g.font = "900 30px sans-serif";
          g.textAlign = "center";
          g.fillText("DANGER", w * 0.5, 49);
          g.fillStyle = "#16191e";
          g.font = "800 21px sans-serif";
          g.fillText("LOCKOUT / TAGOUT", w * 0.5, 106);
          g.font = "700 15px monospace";
          g.fillText("DE-ENERGIZE BEFORE SERVICE", w * 0.5, 142);
        } else {
          g.fillStyle = "#d89c1c";
          g.fillRect(10, 10, w - 20, 56);
          g.fillStyle = "#14181e";
          g.font = "900 30px sans-serif";
          g.textAlign = "center";
          g.fillText("CAUTION", w * 0.5, 49);
          g.font = "800 21px sans-serif";
          g.fillText("FORKLIFT & AGV LANE", w * 0.5, 106);
          g.font = "700 15px monospace";
          g.fillText("SOUND HORN - KEEP CLEAR", w * 0.5, 142);
        }
        g.textAlign = "left";
        // Subtle corner bolt rivets & industrial dust edge grime
        g.fillStyle = "#484e56";
        const rivets = [[20, 20], [w - 20, 20], [20, h - 20], [w - 20, h - 20]];
        for (let r = 0; r < rivets.length; r++) {
          g.beginPath();
          g.arc(rivets[r][0], rivets[r][1], 4, 0, Math.PI * 2);
          g.fill();
        }
        for (let i = 0; i < 24; i++) {
          g.fillStyle = "rgba(48, 42, 34, " + (0.06 + rng() * 0.12).toFixed(2) + ")";
          g.fillRect(rng() * w, rng() * h, 8 + rng() * 28, 4 + rng() * 14);
        }
      }, 1, 1, false);
    }

    // Generate Subtle Vertical Coolant/Grease Drip Weathering & Baseboard Scuff Alpha Decal
    function buildWallGrimeDripTex() {
      const rng = mulberry32(7717);
      const tex = makeCanvasTex(256, 256, function (g, w, h) {
        g.clearRect(0, 0, w, h);
        // Dark baseboard grime rising softly from floor level
        const baseG = g.createLinearGradient(0, h * 0.45, 0, h);
        baseG.addColorStop(0.0, "rgba(18, 20, 22, 0)");
        baseG.addColorStop(0.65, "rgba(20, 18, 16, 0.28)");
        baseG.addColorStop(1.0, "rgba(12, 13, 14, 0.54)");
        g.fillStyle = baseG;
        g.fillRect(0, h * 0.45, w, h * 0.55);
        // Organic coolant & grease drip streaks
        for (let i = 0; i < 18; i++) {
          const sx = (0.10 + rng() * 0.80) * w;
          const sy = (0.08 + rng() * 0.35) * h;
          const slen = (0.28 + rng() * 0.54) * h;
          const dg = g.createLinearGradient(sx, sy, sx, sy + slen);
          dg.addColorStop(0.0, "rgba(18, 17, 15, 0.44)");
          dg.addColorStop(0.6, "rgba(26, 23, 18, 0.24)");
          dg.addColorStop(1.0, "rgba(26, 23, 18, 0)");
          g.strokeStyle = dg;
          g.lineWidth = 2.0 + rng() * 5.0;
          g.beginPath();
          g.moveTo(sx, sy);
          g.lineTo(sx + (rng() - 0.5) * 6, sy + slen);
          g.stroke();
        }
        // Soft left/right feathering
        g.globalCompositeOperation = "destination-in";
        const fx = g.createLinearGradient(0, 0, w, 0);
        fx.addColorStop(0.0, "rgba(255,255,255,0)");
        fx.addColorStop(0.18, "rgba(255,255,255,1)");
        fx.addColorStop(0.82, "rgba(255,255,255,1)");
        fx.addColorStop(1.0, "rgba(255,255,255,0)");
        g.fillStyle = fx;
        g.fillRect(0, 0, w, h);
        g.globalCompositeOperation = "source-over";
      }, 1, 1, false);
      tex.wrapS = tex.wrapT = THREE.ClampToEdgeWrapping;
      return tex;
    }

    // Generate Weathered Stained Warm-Gray Concrete Tilt-Up Wall Panels (matches ref_factory_docks_and_props_v2!)
    function buildWallPbrTextures() {
      const rng = mulberry32(31415);
      const panelCount = 4; // Wide 1.2m architectural concrete tilt-up panels -> zero moire!
      const concreteGrain = buildNoiseStamp(31419, 85, 145, 0.16);

      const colorTex = makeCanvasTex(1024, 1024, function (g, w, h) {
        const panelW = w / panelCount;
        // Weathered stained off-white / warm-gray concrete tilt-up tone (#6f6d67) matching DSLR dock reference!
        for (let i = 0; i < panelCount; i++) {
          const x = i * panelW;
          const tint = (i % 2 === 0) ? 0 : 5;
          const grad = g.createLinearGradient(x, 0, x + panelW, 0);
          grad.addColorStop(0.00, "rgb(" + (76 + tint) + "," + (74 + tint) + "," + (68 + tint) + ")");
          grad.addColorStop(0.03, "rgb(" + (112 + tint) + "," + (109 + tint) + "," + (102 + tint) + ")");
          grad.addColorStop(0.50, "rgb(" + (118 + tint) + "," + (115 + tint) + "," + (108 + tint) + ")");
          grad.addColorStop(0.96, "rgb(" + (106 + tint) + "," + (103 + tint) + "," + (97 + tint) + ")");
          grad.addColorStop(1.00, "rgb(" + (66 + tint) + "," + (64 + tint) + "," + (59 + tint) + ")");
          g.fillStyle = grad;
          g.fillRect(x, 0, panelW + 1, h);

          // Crisp vertical concrete tilt-up expansion caulk joint
          g.fillStyle = "rgba(32, 30, 28, 0.72)";
          g.fillRect(x, 0, 5, h);
        }

        // Tile real concrete mineral grain & organic non-periodic weathering blotches (zero checkerboard!)
        for (let ty = 0; ty < h; ty += 128) {
          for (let tx = 0; tx < w; tx += 128) {
            g.drawImage(concreteGrain, tx, ty);
          }
        }
        for (let b = 0; b < 34; b++) {
          const bx = rng() * w;
          const by = rng() * h;
          const br = 36 + rng() * 115;
          const bg = g.createRadialGradient(bx, by, 4, bx, by, br);
          const dark = rng() > 0.38;
          bg.addColorStop(0.0, dark ? "rgba(42, 40, 36, 0.16)" : "rgba(165, 160, 150, 0.11)");
          bg.addColorStop(1.0, "rgba(0, 0, 0, 0)");
          g.fillStyle = bg;
          g.fillRect(bx - br, by - br, br * 2, br * 2);
        }

        // Vertical rain/oil moisture streaks & rust-brown water stains running down from roof conduits (matches DSLR ref!)
        for (let i = 0; i < 65; i++) {
          const sx = rng() * w;
          const sy = rng() * h * 0.45;
          const sh = 140 + rng() * 520;
          const sw = 4 + rng() * 24;
          const sg = g.createLinearGradient(0, sy, 0, sy + sh);
          const warm = rng() > 0.45;
          sg.addColorStop(0.0, warm ? "rgba(62, 52, 42, 0.28)" : "rgba(36, 38, 40, 0.24)");
          sg.addColorStop(0.55, warm ? "rgba(74, 64, 52, 0.14)" : "rgba(44, 46, 48, 0.12)");
          sg.addColorStop(1.0, "rgba(0, 0, 0, 0)");
          g.fillStyle = sg;
          g.fillRect(sx, sy, sw, sh);
        }

        // Overhead ceiling shadow + lower floor-splash grime gradient
        const grime = g.createLinearGradient(0, 0, 0, h);
        grime.addColorStop(0.0, "rgba(24, 24, 22, 0.52)");
        grime.addColorStop(0.24, "rgba(0, 0, 0, 0)");
        grime.addColorStop(0.76, "rgba(0, 0, 0, 0)");
        grime.addColorStop(1.0, "rgba(32, 30, 26, 0.46)");
        g.fillStyle = grime;
        g.fillRect(0, 0, w, h);

        // Horizontal tilt-up concrete pour seams & form-tie pinholes
        for (let y = 256; y < h; y += 512) {
          g.fillStyle = "rgba(30, 28, 26, 0.62)";
          g.fillRect(0, y, w, 5);
          g.fillStyle = "rgba(185, 180, 170, 0.16)";
          g.fillRect(0, y + 5, w, 3);
        }
        for (let i = 0; i < panelCount; i++) {
          const cx = i * panelW + panelW * 0.5;
          for (let py = 128; py < h; py += 256) {
            g.fillStyle = "rgba(38, 36, 32, 0.48)";
            g.beginPath();
            g.arc(cx - 56, py, 4.5, 0, Math.PI * 2);
            g.arc(cx + 56, py, 4.5, 0, Math.PI * 2);
            g.fill();
          }
        }
      }, 1, 1, false);

      const roughTex = makeCanvasTex(512, 512, function (g, w, h) {
        g.fillStyle = "rgb(218,218,218)";
        g.fillRect(0, 0, w, h);
        for (let i = 0; i < 60; i++) {
          g.fillStyle = rng() > 0.5 ? "rgba(175,175,175,0.28)" : "rgba(242,242,242,0.28)";
          g.fillRect(rng() * w, rng() * h, 18 + rng() * 64, 24 + rng() * 88);
        }
      }, 1, 1, true);

      const wHeightCanvas = document.createElement("canvas");
      wHeightCanvas.width = 512;
      wHeightCanvas.height = 512;
      const wg = wHeightCanvas.getContext("2d");
      wg.fillStyle = "rgb(148,148,148)";
      wg.fillRect(0, 0, 512, 512);
      const panelW = 512 / panelCount;
      for (let i = 0; i < panelCount; i++) {
        const x = i * panelW;
        wg.fillStyle = "rgb(48,48,48)";
        wg.fillRect(x, 0, 4, 512);
      }
      for (let ty = 0; ty < 512; ty += 128) {
        for (let tx = 0; tx < 512; tx += 128) {
          wg.drawImage(concreteGrain, tx, ty);
        }
      }
      wg.fillStyle = "rgb(48,48,48)";
      wg.fillRect(0, 128, 512, 4);
      wg.fillRect(0, 384, 512, 4);
      const normalTex = makeNormalTexFromCanvas(wHeightCanvas, 1.4, 1, 1);

      return { map: colorTex, roughnessMap: roughTex, normalMap: normalTex };
    }

    // Generate Poured Concrete Lower Dado Wall with Hazard Kickboard Stripe
    function buildDadoPbrTextures() {
      const rng = mulberry32(777);
      const noise = buildNoiseStamp(303, 50, 108, 0.22);

      const colorTex = makeCanvasTex(1024, 512, function (g, w, h) {
        g.fillStyle = "#333c47";
        g.fillRect(0, 0, w, h);
        g.fillStyle = g.createPattern(noise, "repeat");
        g.fillRect(0, 0, w, h);

        // Board-formed horizontal pour seams + tie-rod holes
        for (let y = 128; y < h; y += 128) {
          g.fillStyle = "rgba(14, 18, 24, 0.45)";
          g.fillRect(0, y, w, 3);
        }
        for (let x = 128; x < w; x += 256) {
          for (let y = 110; y < h - 40; y += 160) {
            g.fillStyle = "rgba(16, 20, 26, 0.7)";
            g.beginPath();
            g.arc(x, y, 7, 0, Math.PI * 2);
            g.fill();
          }
        }

        // Forklift rubber scuff scrapes near floor
        for (let i = 0; i < 18; i++) {
          g.fillStyle = "rgba(14, 16, 20, 0.34)";
          g.fillRect(rng() * w, h - 30 - rng() * 140, 28 + rng() * 80, 4 + rng() * 12);
        }

        // Floor grime rise
        const grime = g.createLinearGradient(0, h - 140, 0, h);
        grime.addColorStop(0, "rgba(12, 15, 20, 0)");
        grime.addColorStop(1, "rgba(8, 11, 15, 0.65)");
        g.fillStyle = grime;
        g.fillRect(0, h - 140, w, 140);

        // Top safety yellow + dark charcoal industrial bumper rail stripe
        g.fillStyle = "#e0a224";
        g.fillRect(0, 0, w, 34);
        g.fillStyle = "#161a20";
        for (let x = -40; x < w + 40; x += 64) {
          g.beginPath();
          g.moveTo(x, 0);
          g.lineTo(x + 28, 0);
          g.lineTo(x + 8, 34);
          g.lineTo(x - 20, 34);
          g.closePath();
          g.fill();
        }
        g.fillStyle = "rgba(0,0,0,0.55)";
        g.fillRect(0, 34, w, 5);
      }, 1, 1, false);

      const bumpTex = makeCanvasTex(512, 256, function (g, w, h) {
        g.fillStyle = "rgb(140, 140, 140)";
        g.fillRect(0, 0, w, h);
        g.fillStyle = g.createPattern(noise, "repeat");
        g.fillRect(0, 0, w, h);
        g.fillStyle = "rgb(40,40,40)";
        g.fillRect(0, 64, w, 2);
        g.fillRect(0, 128, w, 2);
        g.fillRect(0, 192, w, 2);
      }, 1, 1, true);

      return { map: colorTex, bumpMap: bumpTex };
    }

    // Generate Brushed Sheet-Metal Industrial Machine Enclosure Suite (Seams, Vents, Latches, Grime)
    function buildMachinePanelTextures(baseHex, accentHex, seed) {
      const rng = mulberry32(seed);
      const colorTex = makeCanvasTex(1024, 1024, function (g, w, h) {
        g.fillStyle = baseHex;
        g.fillRect(0, 0, w, h);

        // Fine horizontal brushed sheet-metal streaks
        for (let i = 0; i < 650; i++) {
          const y = rng() * h;
          g.fillStyle = rng() > 0.5 ? "rgba(255,255,255,0.035)" : "rgba(0,0,0,0.04)";
          g.fillRect(rng() * w * 0.4, y, w * (0.25 + rng() * 0.75), 1 + rng() * 2);
        }

        // Recessed bolted sheet-metal access door panels
        g.strokeStyle = "rgba(10, 14, 20, 0.78)";
        g.lineWidth = 6;
        g.strokeRect(28, 28, w - 56, h - 56);
        g.strokeRect(56, 56, w * 0.42, h - 112);
        g.strokeRect(w * 0.52, 56, w * 0.42, h - 112);

        // Highlighted panel bevels
        g.strokeStyle = "rgba(255, 255, 255, 0.14)";
        g.lineWidth = 2;
        g.strokeRect(60, 60, w * 0.42 - 8, h - 120);
        g.strokeRect(w * 0.52 + 4, 60, w * 0.42 - 8, h - 120);

        // Louvered cooling vents on lower half of both access panels
        for (let p = 0; p < 2; p++) {
          const vx = p === 0 ? 110 : w * 0.57;
          const vw = w * 0.30;
          for (let vy = h * 0.56; vy < h * 0.84; vy += 24) {
            g.fillStyle = "rgba(9, 12, 16, 0.86)";
            g.fillRect(vx, vy, vw, 11);
            g.fillStyle = "rgba(255, 255, 255, 0.16)";
            g.fillRect(vx, vy + 11, vw, 3);
          }
        }

        // Quarter-turn panel latches + corner hex bolts
        const bolts = [
          [76, 76], [w * 0.46, 76], [76, h - 76], [w * 0.46, h - 76],
          [w * 0.54, 76], [w - 76, 76], [w * 0.54, h - 76], [w - 76, h - 76]
        ];
        for (let i = 0; i < bolts.length; i++) {
          g.fillStyle = "#181d24";
          g.beginPath();
          g.arc(bolts[i][0], bolts[i][1], 9, 0, Math.PI * 2);
          g.fill();
          g.fillStyle = "#9aa7b8";
          g.beginPath();
          g.arc(bolts[i][0], bolts[i][1], 5, 0, Math.PI * 2);
          g.fill();
        }

        // Accent racing / safety band across top quarter
        g.fillStyle = accentHex;
        g.fillRect(28, 128, w - 56, 36);

        // Subtle oil/coolant weathering near bottom edge
        const grime = g.createLinearGradient(0, h * 0.72, 0, h);
        grime.addColorStop(0, "rgba(12, 15, 19, 0)");
        grime.addColorStop(1, "rgba(10, 13, 18, 0.42)");
        g.fillStyle = grime;
        g.fillRect(0, h * 0.72, w, h * 0.28);
      }, 1, 1, false);

      const roughTex = makeCanvasTex(512, 512, function (g, w, h) {
        g.fillStyle = "rgb(82, 82, 82)"; // brushed enamel ~0.32
        g.fillRect(0, 0, w, h);
        for (let i = 0; i < 320; i++) {
          g.fillStyle = rng() > 0.5 ? "rgba(115,115,115,0.22)" : "rgba(58,58,58,0.22)";
          g.fillRect(0, rng() * h, w, 2);
        }
        // Dark matte louver slots
        g.fillStyle = "rgb(215, 215, 215)";
        for (let p = 0; p < 2; p++) {
          const vx = p === 0 ? 55 : w * 0.57;
          const vw = w * 0.30;
          for (let vy = h * 0.56; vy < h * 0.84; vy += 12) {
            g.fillRect(vx, vy, vw, 6);
          }
        }
      }, 1, 1, true);

      const bumpTex = makeCanvasTex(512, 512, function (g, w, h) {
        g.fillStyle = "rgb(148, 148, 148)";
        g.fillRect(0, 0, w, h);
        g.strokeStyle = "rgb(24, 24, 24)";
        g.lineWidth = 4;
        g.strokeRect(14, 14, w - 28, h - 28);
        g.strokeRect(28, 28, w * 0.42, h - 56);
        g.strokeRect(w * 0.52, 28, w * 0.42, h - 56);
        for (let p = 0; p < 2; p++) {
          const vx = p === 0 ? 55 : w * 0.57;
          const vw = w * 0.30;
          for (let vy = h * 0.56; vy < h * 0.84; vy += 12) {
            g.fillStyle = "rgb(28, 28, 28)";
            g.fillRect(vx, vy, vw, 6);
            g.fillStyle = "rgb(210, 210, 210)";
            g.fillRect(vx, vy + 6, vw, 2);
          }
        }
      }, 1, 1, true);

      return { map: colorTex, roughnessMap: roughTex, bumpMap: bumpTex };
    }

    // Generate Stencil Brand Nameplate Texture (e.g. "HAAS-STYLE VF-3", "SWISS-32 CNC")
    function buildMachineBadgeTex(title, subtitle, bgHex, stripeHex, textHex) {
      return makeCanvasTex(512, 128, function (g, w, h) {
        g.fillStyle = bgHex;
        g.fillRect(0, 0, w, h);
        g.fillStyle = stripeHex;
        g.fillRect(0, 0, w, 16);
        g.fillRect(0, h - 10, w, 10);
        g.strokeStyle = "rgba(255,255,255,0.16)";
        g.lineWidth = 3;
        g.strokeRect(4, 4, w - 8, h - 8);
        g.fillStyle = textHex;
        g.font = "900 42px monospace";
        g.fillText(title, 26, 68);
        g.fillStyle = "#b8c7d9";
        g.font = "700 20px monospace";
        g.fillText(subtitle, 28, 102);
        // Corner rivets
        g.fillStyle = "#7c8b9c";
        const rpts = [[14, 28], [w - 14, 28], [14, h - 22], [w - 14, h - 22]];
        for (let i = 0; i < rpts.length; i++) {
          g.beginPath();
          g.arc(rpts[i][0], rpts[i][1], 4, 0, Math.PI * 2);
          g.fill();
        }
      }, 1, 1, false);
    }

    // Generate Live G-Code CNC LCD Console Texture
    function buildGcodeHmiTex(headerTitle, rpmText) {
      return makeCanvasTex(512, 384, function (g, w, h) {
        // Dark aluminum console housing
        g.fillStyle = "#141a22";
        g.fillRect(0, 0, w, h);
        g.strokeStyle = "#364456";
        g.lineWidth = 8;
        g.strokeRect(6, 6, w - 12, h - 12);

        // Recessed glowing LCD screen
        g.fillStyle = "#061114";
        g.fillRect(24, 24, w - 48, 250);
        g.strokeStyle = "#2fd890";
        g.lineWidth = 3;
        g.strokeRect(24, 24, w - 48, 250);

        // Top header bar
        g.fillStyle = "#103229";
        g.fillRect(26, 26, w - 52, 38);
        g.fillStyle = "#4cffb0";
        g.font = "bold 22px monospace";
        g.fillText(headerTitle, 38, 52);

        // Live green G-code lines
        const lines = [
          "O0082 (THERMOLOCK-82 BODY)",
          "N10 G54 G90 G00 X0.00 Y0.00",
          "N20 " + rpmText + " M08",
          "N30 G01 Z-14.25 F680.0",
          "N40 G02 X22.40 I11.20 J0.0",
          "N50 Cpk 1.78 | LOAD 68% OK"
        ];
        g.font = "bold 19px monospace";
        for (let i = 0; i < lines.length; i++) {
          g.fillStyle = i === 3 ? "#f7c774" : "#3cf09a";
          if (i === 3) {
            g.fillStyle = "rgba(56, 224, 148, 0.18)";
            g.fillRect(32, 74 + i * 28, w - 64, 24);
            g.fillStyle = "#fff1b8";
          }
          g.fillText(lines[i], 38, 92 + i * 28);
        }

        // Spindle load bar + tactile pushbuttons underneath screen
        g.fillStyle = "#0e1620";
        g.fillRect(24, 290, 290, 68);
        g.fillStyle = "#8ea0b5";
        g.font = "bold 14px monospace";
        g.fillText("SPINDLE LOAD", 34, 312);
        for (let b = 0; b < 14; b++) {
          g.fillStyle = b < 9 ? "#38e094" : b < 12 ? "#f5a623" : "#ff4d45";
          g.fillRect(34 + b * 19, 324, 14, 24);
        }

        // Cycle Start (Green) & E-Stop (Red) tactile buttons
        g.fillStyle = "#22c56e";
        g.fillRect(338, 296, 58, 56);
        g.fillStyle = "#0a1f12";
        g.font = "bold 13px monospace";
        g.fillText("RUN", 354, 329);

        g.fillStyle = "#e03830";
        g.beginPath();
        g.arc(444, 324, 29, 0, Math.PI * 2);
        g.fill();
        g.strokeStyle = "#f2c12e";
        g.lineWidth = 6;
        g.stroke();
      }, 1, 1, false);
    }

    // Generate OSHA / ANSI Industrial Safety Signage Plaques
    function buildSafetySignTex(header, line1, line2, headerBg, headerInk) {
      return makeCanvasTex(512, 256, function (g, w, h) {
        g.fillStyle = "#e8edf2";
        g.fillRect(0, 0, w, h);
        g.strokeStyle = "#192028";
        g.lineWidth = 10;
        g.strokeRect(8, 8, w - 16, h - 16);

        g.fillStyle = headerBg;
        g.fillRect(16, 16, w - 32, 74);
        g.fillStyle = headerInk;
        g.font = "900 44px monospace";
        g.textAlign = "center";
        g.fillText(header, w * 0.5, 68);

        g.fillStyle = "#121820";
        g.font = "900 34px monospace";
        g.fillText(line1, w * 0.5, 152);
        g.font = "700 24px monospace";
        g.fillStyle = "#2d3744";
        g.fillText(line2, w * 0.5, 206);
        g.textAlign = "left";

        // Subtle industrial wear scuffing
        g.fillStyle = "rgba(25, 32, 40, 0.08)";
        g.fillRect(0, 0, w, 18);
        g.fillRect(0, h - 18, w, 18);
      }, 1, 1, false);
    }

    // Generate Roll-Up Insulated Aluminum Shipping Dock Door Texture
    function buildRollupDoorTextures() {
      const colorTex = makeCanvasTex(512, 512, function (g, w, h) {
        g.fillStyle = "#6e7b8a";
        g.fillRect(0, 0, w, h);
        const slats = 12;
        const sh = h / slats;
        for (let i = 0; i < slats; i++) {
          const y = i * sh;
          const grad = g.createLinearGradient(0, y, 0, y + sh);
          grad.addColorStop(0.0, "#4c5663");
          grad.addColorStop(0.15, "#8b98a8");
          grad.addColorStop(0.55, "#788595");
          grad.addColorStop(0.92, "#596472");
          grad.addColorStop(1.0, "#242a32");
          g.fillStyle = grad;
          g.fillRect(0, y, w, sh);
        }
        // Recessed dark steel framed frosted wired-glass dock vision lites across slat row 5 (never flat white!)
        const winY = 4 * sh + 7;
        const winH = sh - 14;
        for (let k = 0; k < 2; k++) {
          const wx = 124 + k * 168;
          g.fillStyle = "#181d24";
          g.fillRect(wx - 6, winY - 5, 108, winH + 10);
          const wg = g.createLinearGradient(wx, winY, wx, winY + winH);
          wg.addColorStop(0, "#9aa6b0");
          wg.addColorStop(0.55, "#7d8994");
          wg.addColorStop(1, "#5c6670");
          g.fillStyle = wg;
          g.fillRect(wx, winY, 96, winH);
          g.fillStyle = "#222830";
          g.fillRect(wx + 46, winY, 4, winH);
        }
        // Bottom rubber weather seal + grime
        g.fillStyle = "#181c22";
        g.fillRect(0, h - 22, w, 22);
      }, 1, 1, false);

      const bumpTex = makeCanvasTex(512, 512, function (g, w, h) {
        g.fillStyle = "rgb(150, 150, 150)";
        g.fillRect(0, 0, w, h);
        const slats = 12;
        const sh = h / slats;
        for (let i = 0; i < slats; i++) {
          g.fillStyle = "rgb(20, 20, 20)";
          g.fillRect(0, i * sh, w, 4);
          g.fillStyle = "rgb(215, 215, 215)";
          g.fillRect(0, i * sh + 5, w, 5);
        }
      }, 1, 1, true);

      return { map: colorTex, bumpMap: bumpTex };
    }

    // Generate Low-Aliasing Vulcanized Black Rubber Conveyor Belt Suite (oriented along +X forward!)
    function buildConveyorBeltTextures() {
      const rng = mulberry32(5511);

      const colorTex = makeCanvasTex(512, 512, function (g, w, h) {
        // Deep matte charcoal vulcanized rubber base
        g.fillStyle = "#111418";
        g.fillRect(0, 0, w, h);

        // Subtle polished center wear lane where machined aluminum billets slide
        const wear = g.createLinearGradient(0, 0, 0, h);
        wear.addColorStop(0.0, "rgba(12, 14, 18, 0.92)");
        wear.addColorStop(0.24, "rgba(28, 31, 36, 0.38)");
        wear.addColorStop(0.50, "rgba(38, 42, 48, 0.44)");
        wear.addColorStop(0.76, "rgba(28, 31, 36, 0.38)");
        wear.addColorStop(1.0, "rgba(12, 14, 18, 0.92)");
        g.fillStyle = wear;
        g.fillRect(0, 0, w, h);

        // Wide low-frequency molded grip cleats (every 64px with smooth bevel -> zero distant moire!)
        for (let x = 0; x < w; x += 64) {
          const cg = g.createLinearGradient(x, 0, x + 22, 0);
          cg.addColorStop(0.0, "rgba(8, 10, 13, 0.65)");
          cg.addColorStop(0.35, "rgba(42, 46, 52, 0.55)");
          cg.addColorStop(0.75, "rgba(26, 30, 35, 0.45)");
          cg.addColorStop(1.0, "rgba(8, 10, 13, 0.65)");
          g.fillStyle = cg;
          g.fillRect(x, 16, 22, h - 32);
        }

        // Belt edge vulcanized side borders
        g.fillStyle = "#1b1f25";
        g.fillRect(0, 0, w, 16);
        g.fillRect(0, h - 16, w, 16);
        g.fillStyle = "rgba(196, 138, 38, 0.36)";
        g.fillRect(0, 16, w, 4);
        g.fillRect(0, h - 20, w, 4);

        // Fine vulcanized rubber pebble grain
        for (let i = 0; i < 450; i++) {
          g.fillStyle = rng() > 0.5 ? "rgba(255,255,255,0.02)" : "rgba(0,0,0,0.05)";
          g.fillRect(rng() * w, rng() * h, 4, 3);
        }
      }, 1, 1, false);

      const roughTex = makeCanvasTex(256, 256, function (g, w, h) {
        const grad = g.createLinearGradient(0, 0, 0, h);
        grad.addColorStop(0.0, "rgb(218,218,218)");
        grad.addColorStop(0.28, "rgb(156,156,156)");
        grad.addColorStop(0.50, "rgb(138,138,138)");
        grad.addColorStop(0.72, "rgb(156,156,156)");
        grad.addColorStop(1.0, "rgb(218,218,218)");
        g.fillStyle = grad;
        g.fillRect(0, 0, w, h);
      }, 1, 1, true);

      const bumpTex = makeCanvasTex(256, 256, function (g, w, h) {
        g.fillStyle = "rgb(108, 108, 108)";
        g.fillRect(0, 0, w, h);
        for (let x = 0; x < w; x += 32) {
          const bg = g.createLinearGradient(x, 0, x + 12, 0);
          bg.addColorStop(0.0, "rgb(72,72,72)");
          bg.addColorStop(0.4, "rgb(188,188,188)");
          bg.addColorStop(1.0, "rgb(72,72,72)");
          g.fillStyle = bg;
          g.fillRect(x, 8, 12, h - 16);
        }
      }, 1, 1, true);

      return { map: colorTex, roughnessMap: roughTex, bumpMap: bumpTex };
    }

    // Generate Corrugated Black Hydraulic Cable Sleeve Bump Texture + Laser-Etched Robot Safety Cage Mesh
    function buildRoboticsDetailTextures() {
      const cableBump = makeCanvasTex(128, 256, function (g, w, h) {
        g.fillStyle = "rgb(60, 60, 60)";
        g.fillRect(0, 0, w, h);
        for (let y = 0; y < h; y += 16) {
          g.fillStyle = "rgb(235, 235, 235)";
          g.fillRect(0, y, w, 9);
          g.fillStyle = "rgb(25, 25, 25)";
          g.fillRect(0, y + 10, w, 5);
        }
      }, 1, 3, true);

      // Alpha-tested diamond laser-etched safety fence mesh
      const safetyMeshTex = makeCanvasTex(256, 256, function (g, w, h) {
        g.clearRect(0, 0, w, h);
        g.strokeStyle = "#222933";
        g.lineWidth = 4;
        const step = 32;
        for (let i = -h; i < w + h; i += step) {
          g.beginPath();
          g.moveTo(i, 0); g.lineTo(i + h, h);
          g.moveTo(i, h); g.lineTo(i + h, 0);
          g.stroke();
        }
        // Perimeter steel frame border
        g.strokeStyle = "#e6a825";
        g.lineWidth = 14;
        g.strokeRect(7, 7, w - 14, h - 14);
      }, 2, 2, false);

      // Soft feathered Volumetric High-Bay LED Light Cone gradient (fades smoothly to 0 at BOTH top and bottom -> zero hard edges!)
      const volConeTex = makeCanvasTex(128, 256, function (g, w, h) {
        g.clearRect(0, 0, w, h);
        const grad = g.createLinearGradient(0, 0, 0, h);
        grad.addColorStop(0.00, "rgba(255, 248, 236, 0.00)");
        grad.addColorStop(0.12, "rgba(248, 242, 232, 0.40)");
        grad.addColorStop(0.46, "rgba(225, 228, 235, 0.08)");
        grad.addColorStop(1.00, "rgba(200, 210, 225, 0.00)");
        g.fillStyle = grad;
        g.fillRect(0, 0, w, h);
      }, 1, 1, false);

      // Real Baked Dark Radial Contact-AO Shadow Decals (tightly hugs base footprints with ZERO detached open-floor smudges!)
      const contactAoRectTex = makeCanvasTex(256, 256, function (g, w, h) {
        g.clearRect(0, 0, w, h);
        // Tight multi-layer soft contact shadow strictly confined inside inner 86% of footprint
        for (let k = 0; k < 4; k++) {
          const pad = 28 + k * 16;
          const alpha = k === 0 ? 0.10 : (k === 1 ? 0.18 : (k === 2 ? 0.28 : 0.38));
          g.fillStyle = "rgba(2, 3, 5, " + alpha.toFixed(2) + ")";
          const r = Math.max(12, 42 - k * 7);
          const x = pad, y = pad, rw = w - pad * 2, rh = h - pad * 2;
          g.beginPath();
          g.moveTo(x + r, y);
          g.lineTo(x + rw - r, y);
          g.quadraticCurveTo(x + rw, y, x + rw, y + r);
          g.lineTo(x + rw, y + rh - r);
          g.quadraticCurveTo(x + rw, y + rh, x + rw - r, y + rh);
          g.lineTo(x + r, y + rh);
          g.quadraticCurveTo(x, y + rh, x, y + rh - r);
          g.lineTo(x, y + r);
          g.quadraticCurveTo(x, y, x + r, y);
          g.closePath();
          g.fill();
        }
        const grad = g.createRadialGradient(w * 0.5, h * 0.5, w * 0.10, w * 0.5, h * 0.5, w * 0.44);
        grad.addColorStop(0.0, "rgba(1, 2, 4, 0.46)");
        grad.addColorStop(0.60, "rgba(2, 3, 5, 0.20)");
        grad.addColorStop(1.0, "rgba(2, 3, 5, 0.0)");
        g.fillStyle = grad;
        g.fillRect(0, 0, w, h);
      }, 1, 1, false);

      const contactAoRoundTex = makeCanvasTex(128, 128, function (g, w, h) {
        g.clearRect(0, 0, w, h);
        const grad = g.createRadialGradient(w * 0.5, h * 0.5, 4, w * 0.5, h * 0.5, w * 0.44);
        grad.addColorStop(0.0, "rgba(2, 3, 5, 0.78)");
        grad.addColorStop(0.45, "rgba(2, 3, 5, 0.42)");
        grad.addColorStop(0.78, "rgba(2, 3, 5, 0.12)");
        grad.addColorStop(1.0, "rgba(2, 3, 5, 0.0)");
        g.fillStyle = grad;
        g.fillRect(0, 0, w, h);
      }, 1, 1, false);

      // Organic splashed coolant & hydraulic oil sheen decal (tucked beneath & beside CNC/Swiss/Wash pans)
      const oilDecalTex = makeCanvasTex(256, 256, function (g, w, h) {
        const orng = mulberry32(9073);
        g.clearRect(0, 0, w, h);
        const lobes = [
          [0.50, 0.50, 0.34, 0.28, 0.2],
          [0.36, 0.44, 0.24, 0.20, -0.4],
          [0.64, 0.56, 0.22, 0.18, 0.5],
          [0.48, 0.64, 0.20, 0.16, 0.1]
        ];
        for (let i = 0; i < lobes.length; i++) {
          const lb = lobes[i];
          const cx = lb[0] * w;
          const cy = lb[1] * h;
          const rx = lb[2] * w;
          const ry = lb[3] * h;
          g.save();
          g.translate(cx, cy);
          g.rotate(lb[4]);
          const grad = g.createRadialGradient(0, 0, rx * 0.12, 0, 0, Math.max(rx, ry));
          grad.addColorStop(0.0, "rgba(8, 11, 14, 0.64)");
          grad.addColorStop(0.55, "rgba(16, 22, 26, 0.34)");
          grad.addColorStop(0.84, "rgba(28, 24, 18, 0.12)");
          grad.addColorStop(1.0, "rgba(12, 14, 16, 0.0)");
          g.fillStyle = grad;
          g.beginPath();
          g.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2);
          g.fill();
          g.restore();
        }
        // Subtle fine coolant splash droplets near the main puddle
        for (let s = 0; s < 14; s++) {
          const sx = (0.18 + orng() * 0.64) * w;
          const sy = (0.18 + orng() * 0.64) * h;
          const sr = 3 + orng() * 8;
          g.fillStyle = "rgba(10, 14, 18, 0.36)";
          g.beginPath();
          g.arc(sx, sy, sr, 0, Math.PI * 2);
          g.fill();
        }
      }, 1, 1, false);

      // Realistically chipped & scuffed painted safety-yellow factory aisle lines (concrete showing through worn wheel crossings!)
      const aisleTex = makeCanvasTex(512, 256, function (g, w, h) {
        const srng = mulberry32(9104);
        g.clearRect(0, 0, w, h);
        const drawChippedStripe = function (y0, stripeH) {
          // Slightly weathered dusty industrial safety yellow base
          g.fillStyle = "rgba(186, 138, 30, 0.80)";
          g.fillRect(0, y0, w, stripeH);
          // Organic paint thickness variation & faded dust streaks
          for (let i = 0; i < 72; i++) {
            const x = srng() * w;
            const sw = 8 + srng() * 28;
            g.fillStyle = srng() > 0.45 ? "rgba(156, 112, 22, 0.32)" : "rgba(208, 162, 48, 0.20)";
            g.fillRect(x, y0 + srng() * (stripeH * 0.4), sw, stripeH * (0.4 + srng() * 0.6));
          }
          // Erase organic chipped concrete flakes & forklift wheel crossing scuffs so real concrete shows right through!
          g.globalCompositeOperation = "destination-out";
          // Broad worn forklift wheel crossing breaks (realistic breaks in painted safety line!)
          for (let c = 0; c < 8; c++) {
            const cx = srng() * w;
            const cw = 20 + srng() * 44;
            const grad = g.createLinearGradient(cx - cw * 0.5, y0, cx + cw * 0.5, y0 + stripeH);
            grad.addColorStop(0, "rgba(0,0,0,0.0)");
            grad.addColorStop(0.5, "rgba(0,0,0," + (0.58 + srng() * 0.34).toFixed(2) + ")");
            grad.addColorStop(1, "rgba(0,0,0,0.0)");
            g.fillStyle = grad;
            g.fillRect(cx - cw * 0.5, y0 - 2, cw, stripeH + 4);
          }
          // Fine chipped edge aggregate flecks
          for (let k = 0; k < 210; k++) {
            const fx = srng() * w;
            const fy = y0 + srng() * stripeH;
            const r = 1.2 + srng() * 3.8;
            g.fillStyle = "rgba(0,0,0," + (0.38 + srng() * 0.56).toFixed(2) + ")";
            g.beginPath();
            g.ellipse(fx, fy, r * (1.0 + srng() * 1.5), r * 0.80, srng() * Math.PI, 0, Math.PI * 2);
            g.fill();
          }
          g.globalCompositeOperation = "source-over";
          // Dark rubber tire drag smudges across remaining yellow paint
          for (let t = 0; t < 20; t++) {
            const tx = srng() * w;
            g.fillStyle = "rgba(18, 18, 20, " + (0.22 + srng() * 0.28).toFixed(2) + ")";
            g.fillRect(tx, y0, 4 + srng() * 16, stripeH);
          }
        };
        drawChippedStripe(14, 12);
        drawChippedStripe(h - 26, 12);
      }, 1, 1, false);

      // Dedicated chipped & scuffed painted yellow safety border stripe texture (replaces spotless yellow boxes!)
      const yellowLineTex = makeCanvasTex(512, 64, function (g, w, h) {
        const yrng = mulberry32(9421);
        g.clearRect(0, 0, w, h);
        g.fillStyle = "rgba(194, 144, 34, 0.84)";
        g.fillRect(0, 6, w, h - 12);
        // Subtle feathered paint spray overspray edges
        g.fillStyle = "rgba(182, 134, 30, 0.36)";
        g.fillRect(0, 3, w, 3);
        g.fillRect(0, h - 6, w, 3);
        // Organic concrete chips & forklift tire crossing wear cutouts
        g.globalCompositeOperation = "destination-out";
        for (let c = 0; c < 7; c++) {
          const cx = yrng() * w;
          const cw = 16 + yrng() * 44;
          const grad = g.createLinearGradient(cx - cw * 0.5, 0, cx + cw * 0.5, 0);
          grad.addColorStop(0, "rgba(0,0,0,0)");
          grad.addColorStop(0.5, "rgba(0,0,0," + (0.42 + yrng() * 0.44).toFixed(2) + ")");
          grad.addColorStop(1, "rgba(0,0,0,0)");
          g.fillStyle = grad;
          g.fillRect(cx - cw * 0.5, 0, cw, h);
        }
        for (let k = 0; k < 220; k++) {
          const fx = yrng() * w;
          const fy = 4 + yrng() * (h - 8);
          const rx = 1.4 + yrng() * 5.2;
          const ry = 1.0 + yrng() * 3.2;
          g.fillStyle = "rgba(0,0,0," + (0.30 + yrng() * 0.62).toFixed(2) + ")";
          g.beginPath();
          g.ellipse(fx, fy, rx, ry, yrng() * Math.PI, 0, Math.PI * 2);
          g.fill();
        }
        g.globalCompositeOperation = "source-over";
        // Dark rubber skid drag lines & shop grime speckles over paint
        for (let t = 0; t < 24; t++) {
          const tx = yrng() * w;
          g.fillStyle = "rgba(20, 20, 22, " + (0.16 + yrng() * 0.28).toFixed(2) + ")";
          g.fillRect(tx, 6, 4 + yrng() * 18, h - 12);
        }
      }, 1, 1, false);

      // Powder-coated FANUC industrial robot metallic orange texture (brushed casting seams + sleek R-2000iC stencil)
      const robotOrangeTex = makeCanvasTex(512, 512, function (g, w, h) {
        g.fillStyle = "#d44b0a";
        g.fillRect(0, 0, w, h);
        // Subtle metallic powdercoat depth gradient
        const grad = g.createLinearGradient(0, 0, w, h);
        grad.addColorStop(0, "rgba(255, 168, 72, 0.18)");
        grad.addColorStop(0.48, "rgba(0, 0, 0, 0)");
        grad.addColorStop(1, "rgba(48, 12, 0, 0.38)");
        g.fillStyle = grad;
        g.fillRect(0, 0, w, h);

        // Cast reinforcement rib grooves + bolted inspection plate
        g.strokeStyle = "rgba(20, 8, 2, 0.48)";
        g.lineWidth = 4;
        g.strokeRect(20, 20, w - 40, h - 40);
        g.fillStyle = "rgba(14, 16, 20, 0.82)";
        g.fillRect(42, h * 0.42, w - 84, 58);
        g.fillStyle = "#f2bf64";
        g.font = "900 32px monospace";
        g.textAlign = "center";
        g.fillText("R-2000iC", w * 0.5, h * 0.42 + 40);
        g.textAlign = "left";
      }, 1, 1, false);

      // 3 Visibly Distinct Real-World Surface-History Texture Pairs for Conveyor Rollers (cyl_len UV: x=end-to-end, y=circumference!)
      // Pool A: fresh satin galvanized (roughness: 0.24)
      // Pool B: oil-dulled medium wear (roughness: 0.40, warm-steel tint)
      // Pool C: heavily tracked bright polished center groove (0.18) with dark oxidized flanks (0.52)
      const rollerPoolMaps = [0, 1, 2].map(function (poolIdx) {
        const rrng = mulberry32(6301 + poolIdx * 919);
        const map = makeCanvasTex(256, 256, function (g, w, h) {
          if (poolIdx === 0) {
            // Pool A: Fresh Satin Galvanized Steel
            g.fillStyle = "#cfd6de";
            g.fillRect(0, 0, w, h);
            for (let s = 0; s < 70; s++) {
              const sx = rrng() * w;
              const sy = rrng() * h;
              const v = Math.floor(194 + rrng() * 34);
              g.fillStyle = "rgba(" + v + "," + (v + 3) + "," + (v + 7) + ",0.32)";
              g.fillRect(sx, sy, 8 + rrng() * 24, 3 + rrng() * 8);
            }
            for (let y = 0; y < h; y += 3) {
              g.fillStyle = rrng() > 0.5 ? "rgba(245,249,255,0.12)" : "rgba(148,158,168,0.10)";
              g.fillRect(0, y, w, 1 + rrng() * 2);
            }
          } else if (poolIdx === 1) {
            // Pool B: Oil-Dulled Medium Wear with slight warm-steel patina tint
            g.fillStyle = "#b4b0a6";
            g.fillRect(0, 0, w, h);
            for (let k = 0; k < 28; k++) {
              const bx = rrng() * w;
              const bw = 12 + rrng() * 44;
              g.fillStyle = rrng() > 0.45 ? "rgba(128,118,104,0.22)" : "rgba(182,176,166,0.20)";
              g.fillRect(bx, 0, bw, h);
            }
            for (let s = 0; s < 55; s++) {
              g.fillStyle = "rgba(86,78,68," + (0.12 + rrng() * 0.16).toFixed(2) + ")";
              g.fillRect(rrng() * w, rrng() * h, 10 + rrng() * 32, 3 + rrng() * 14);
            }
          } else {
            // Pool C: Heavily Tracked Bright Polished Center Groove with Dark Oxidized Flanks
            const grad = g.createLinearGradient(0, 0, w, 0);
            grad.addColorStop(0.00, "#50545a");
            grad.addColorStop(0.18, "#6a6e74");
            grad.addColorStop(0.26, "#d2d8df");
            grad.addColorStop(0.50, "#e2e7ee");
            grad.addColorStop(0.74, "#cfd6dd");
            grad.addColorStop(0.82, "#676b71");
            grad.addColorStop(1.00, "#4c5056");
            g.fillStyle = grad;
            g.fillRect(0, 0, w, h);
            // Circumferential score tracks worn by aluminum manifolds in center band
            for (let k = 0; k < 42; k++) {
              const rx = w * (0.24 + rrng() * 0.52);
              g.fillStyle = rrng() > 0.45 ? "rgba(255,255,255,0.24)" : "rgba(92,98,106,0.20)";
              g.fillRect(rx, 0, 1 + rrng() * 3, h);
            }
            // Mottled dark oil oxidation near outer flanks
            for (let s = 0; s < 40; s++) {
              const fx = rrng() > 0.5 ? rrng() * w * 0.22 : w * (0.78 + rrng() * 0.22);
              g.fillStyle = "rgba(42,40,38," + (0.20 + rrng() * 0.24).toFixed(2) + ")";
              g.fillRect(fx, rrng() * h, 6 + rrng() * 18, 8 + rrng() * 24);
            }
          }
          // Subtle bearing-oil darkening right at both roller ends (outer 7%)
          const endL = g.createLinearGradient(0, 0, w * 0.08, 0);
          endL.addColorStop(0, "rgba(38,36,34,0.46)");
          endL.addColorStop(1, "rgba(38,36,34,0.0)");
          g.fillStyle = endL;
          g.fillRect(0, 0, w * 0.09, h);
          const endR = g.createLinearGradient(w * 0.92, 0, w, 0);
          endR.addColorStop(0, "rgba(38,36,34,0.0)");
          endR.addColorStop(1, "rgba(38,36,34,0.46)");
          g.fillStyle = endR;
          g.fillRect(w * 0.91, 0, w * 0.09, h);
        }, 1, 1, false);

        const roughnessMap = makeCanvasTex(256, 256, function (g, w, h) {
          if (poolIdx === 0) {
            // Pool A: fresh satin galvanized (~0.24 roughness)
            g.fillStyle = "rgb(61,61,61)"; // 61/255 = 0.24
            g.fillRect(0, 0, w, h);
            for (let k = 0; k < 36; k++) {
              const v = Math.floor(54 + rrng() * 20);
              g.fillStyle = "rgb(" + v + "," + v + "," + v + ")";
              g.fillRect(rrng() * w, 0, 4 + rrng() * 16, h);
            }
          } else if (poolIdx === 1) {
            // Pool B: oil-dulled medium wear (~0.40 roughness)
            g.fillStyle = "rgb(102,102,102)"; // 102/255 = 0.40
            g.fillRect(0, 0, w, h);
            for (let k = 0; k < 44; k++) {
              const v = Math.floor(88 + rrng() * 34);
              g.fillStyle = "rgb(" + v + "," + v + "," + v + ")";
              g.fillRect(rrng() * w, rrng() * h, 10 + rrng() * 38, 12 + rrng() * 44);
            }
          } else {
            // Pool C: heavily tracked bright polished center groove (0.18 -> 46) with dark oxidized flanks (0.52 -> 133)
            const grad = g.createLinearGradient(0, 0, w, 0);
            grad.addColorStop(0.00, "rgb(133,133,133)"); // 0.52 oxidized flank
            grad.addColorStop(0.19, "rgb(126,126,126)");
            grad.addColorStop(0.26, "rgb(52,52,52)");
            grad.addColorStop(0.50, "rgb(46,46,46)");    // 0.18 polished center groove
            grad.addColorStop(0.74, "rgb(54,54,54)");
            grad.addColorStop(0.81, "rgb(126,126,126)");
            grad.addColorStop(1.00, "rgb(133,133,133)"); // 0.52 oxidized flank
            g.fillStyle = grad;
            g.fillRect(0, 0, w, h);
            for (let k = 0; k < 28; k++) {
              const rx = w * (0.24 + rrng() * 0.52);
              const v = Math.floor(42 + rrng() * 26);
              g.fillStyle = "rgb(" + v + "," + v + "," + v + ")";
              g.fillRect(rx, 0, 2 + rrng() * 4, h);
            }
          }
        }, 1, 1, true);

        return { map: map, roughnessMap: roughnessMap };
      });

      return {
        cableBump: cableBump,
        safetyMeshTex: safetyMeshTex,
        volConeTex: volConeTex,
        contactAoRectTex: contactAoRectTex,
        contactAoRoundTex: contactAoRoundTex,
        oilDecalTex: oilDecalTex,
        aisleTex: aisleTex,
        yellowLineTex: yellowLineTex,
        robotOrangeTex: robotOrangeTex,
        rollerPoolMaps: rollerPoolMaps
      };
    }

    function initSharedAssets() {
      const floorPbr = buildFloorPbrTextures();
      const dockGrimePbr = buildDockFloorGrimeTextures();
      const roofDeckPbr = buildRoofDeckPbrTextures();
      const spiralDuctPbr = buildSpiralDuctPbrTextures();
      const dockGlassPbr = buildDockGlassTextures();
      const palletWoodTex = buildWeatheredWoodPalletTex();
      const scuffedHazardTex = buildScuffedHazardTex();
      const placardHvTex = buildHazardPlacardTex("hv");
      const placardLotoTex = buildHazardPlacardTex("loto");
      const placardForkliftTex = buildHazardPlacardTex("forklift");
      const wallGrimeDripTex = buildWallGrimeDripTex();
      const wallPbr = buildWallPbrTextures();
      const dadoPbr = buildDadoPbrTextures();
      const cncPanel = buildMachinePanelTextures("#cfd7e0", "#ef6a16", 401);
      const swissPanel = buildMachinePanelTextures("#2c3542", "#e2ae48", 502);
      const washPanel = buildMachinePanelTextures("#9eaab8", "#22b8e0", 603);
      const rollupPbr = buildRollupDoorTextures();
      const beltPbr = buildConveyorBeltTextures();
      const robDet = buildRoboticsDetailTextures();

      beltTex = beltPbr.map;
      beltRoughTex = beltPbr.roughnessMap;
      beltBumpTex = beltPbr.bumpMap;
      rollerPoolMaps = robDet.rollerPoolMaps;

      const cncHeaderTex = buildMachineBadgeTex("HAAS-STYLE VF-3", "5-AXIS PRECISION CNC | 12K RPM", "#141a22", "#ef6a16", "#f5f8fc");
      const swissHeaderTex = buildMachineBadgeTex("SWISS-32 CNC", "BAR-FED TURNING CENTER", "#131820", "#e2ae48", "#f7c774");
      const hmiCncTex = buildGcodeHmiTex("HAAS VF-3 | G-CODE", "S12400 M03");
      const hmiSwissTex = buildGcodeHmiTex("SWISS-32 | BAR-FEED", "S9800 M03");

      const signPpeTex = buildSafetySignTex("NOTICE", "PPE REQUIRED", "SAFETY GLASSES & STEEL-TOE BOOTS", "#1b67b5", "#ffffff");
      const signLineATex = buildSafetySignTex("PRODUCTION BAY", "THERMOLOCK-82 LINE A", "CNC MACHINING & 6-AXIS ROBOTICS", "#18202a", "#f7c774");
      const signRobotTex = buildSafetySignTex("CAUTION", "6-AXIS ROBOT ZONE", "KEEP CLEAR - AUTO START ACTIVE", "#eab01e", "#12151a");
      const dockBadgeMats = [4, 5, 6].map(function (num) {
        const tex = makeCanvasTex(192, 192, function (g, w, h) {
          g.fillStyle = "#d8d5cd";
          g.fillRect(0, 0, w, h);
          g.strokeStyle = "#2b2f35";
          g.lineWidth = 10;
          g.strokeRect(8, 8, w - 16, h - 16);
          g.fillStyle = "#181c22";
          g.font = "bold 40px sans-serif";
          g.textAlign = "center";
          g.fillText("DOCK", w * 0.5, 74);
          g.font = "bold 74px monospace";
          g.fillText("0" + num, w * 0.5, 152);
        }, 1, 1, false);
        return trackMat(new THREE.MeshStandardMaterial({ map: tex, roughness: 0.48, metalness: 0.20 }));
      });

      // Smooth anti-aliased wide industrial hazard stripe texture (muted amber + charcoal, zero shimmer!)
      const hazardTex = makeCanvasTex(256, 256, function (g, w, h) {
        g.fillStyle = "#c88a1e";
        g.fillRect(0, 0, w, h);
        g.fillStyle = "#14181e";
        for (let i = -h; i < w + h; i += 86) {
          g.beginPath();
          g.moveTo(i, 0);
          g.lineTo(i + 42, 0);
          g.lineTo(i - h + 42, h);
          g.lineTo(i - h, h);
          g.closePath();
          g.fill();
        }
      }, 1.5, 1, false);

      // Overhead LED Andon Production Scoreboard CanvasTexture
      andonCanvas = document.createElement("canvas");
      andonCanvas.width = 1024;
      andonCanvas.height = 256;
      andonCtx = andonCanvas.getContext("2d");
      andonTex = trackTex(new THREE.CanvasTexture(andonCanvas));
      andonTex.colorSpace = THREE.SRGBColorSpace;

      // Weathered Dusty Industrial Conduit Patina Texture (replaces uniform flat plastic pipe sheen!)
      const conduitPatinaTex = makeCanvasTex(256, 128, function (g, w, h) {
        const crng = mulberry32(6142);
        g.fillStyle = "#b8bcc0";
        g.fillRect(0, 0, w, h);
        // Subtle dusty top-coat wear & vertical grime rings around conduit couplings
        for (let i = 0; i < 42; i++) {
          const x = crng() * w;
          const bw = 6 + crng() * 28;
          g.fillStyle = crng() > 0.5 ? "rgba(56, 58, 60, 0.16)" : "rgba(218, 214, 206, 0.14)";
          g.fillRect(x, 0, bw, h);
        }
        // Subtle pipe coupling seam rings
        g.fillStyle = "rgba(30, 32, 36, 0.34)";
        g.fillRect(0, 0, 4, h);
        g.fillRect(w * 0.5, 0, 4, h);
      }, 3, 1, false);

      // 4 Visually Distinct Corrugated Kraft Shipping Carton Fallback Textures (zero cloned Meridian Auto stamps!)
      function makeVariedCartonTex(variantIdx) {
        const palettes = ["#b58b59", "#9a7449", "#c29c6b", "#a78052"];
        return makeCanvasTex(256, 256, function (g, w, h) {
          g.fillStyle = palettes[variantIdx % 4];
          g.fillRect(0, 0, w, h);
          // Corrugated fiber grain & subtle corner scuffs
          for (let y = 0; y < h; y += 4) {
            g.fillStyle = (y % 8 === 0) ? "rgba(48, 32, 16, 0.08)" : "rgba(255, 240, 210, 0.04)";
            g.fillRect(0, y, w, 2);
          }
          g.strokeStyle = "rgba(52, 34, 18, 0.45)";
          g.lineWidth = 6;
          g.strokeRect(4, 4, w - 8, h - 8);
          if (variantIdx === 0) {
            g.fillStyle = "rgba(210, 180, 132, 0.72)";
            g.fillRect(0, 10, w, 22);
            g.fillStyle = "#14181e";
            g.fillRect(46, 0, 10, h);
            g.fillRect(w - 56, 0, 10, h);
            g.fillStyle = "#eaece8";
            g.fillRect(118, 56, 92, 102);
            g.fillStyle = "#151c24";
            g.fillRect(118, 56, 92, 22);
            g.fillStyle = "#f2f4f6";
            g.font = "700 13px monospace";
            g.fillText("TL-8204", 126, 72);
            g.fillStyle = "#1a2028";
            g.font = "700 11px monospace";
            g.fillText("LOT 41A", 126, 96);
            for (let bx = 126; bx < 202; bx += 6) g.fillRect(bx, 114, (bx % 12 === 0) ? 3 : 2, 32);
          } else if (variantIdx === 1) {
            g.fillStyle = "rgba(196, 164, 118, 0.72)";
            g.fillRect(0, 8, w, 20);
            g.fillRect(0, h - 28, w, 20);
            g.fillRect(w * 0.5 - 12, 28, 24, h - 56);
            g.fillStyle = "rgba(28, 22, 16, 0.78)";
            g.font = "900 22px monospace";
            g.fillText("6061-T6", 26, 86);
            g.font = "700 15px monospace";
            g.fillText("24 PCS / BAY 04", 26, 118);
          } else if (variantIdx === 2) {
            g.fillStyle = "#14181e";
            g.fillRect(54, 0, 9, h);
            g.fillRect(w - 63, 0, 9, h);
            g.fillStyle = "#ecece8";
            g.fillRect(72, 48, 86, 68);
            g.fillStyle = "#161d26";
            g.font = "700 13px monospace";
            g.fillText("OEM-DET", 80, 66);
            for (let bx = 80; bx < 150; bx += 6) g.fillRect(bx, 76, 3, 28);
            g.fillStyle = "#dbb22a";
            g.beginPath();
            g.arc(182, 82, 14, 0, Math.PI * 2);
            g.fill();
          } else {
            g.fillStyle = "rgba(208, 178, 130, 0.70)";
            g.fillRect(w * 0.5 - 12, 6, 24, h - 12);
            g.fillStyle = "#e8e6e0";
            g.fillRect(24, 132, 92, 82);
            g.fillStyle = "#161d26";
            g.font = "700 11px monospace";
            g.fillText("BAY-05", 32, 150);
            g.fillText("18.4 KG", 32, 166);
            for (let bx = 32; bx < 108; bx += 6) g.fillRect(bx, 174, (bx % 12 === 0) ? 4 : 2, 28);
          }
        }, 1, 1, false);
      }
      const meridianCartonTex = makeVariedCartonTex(0);
      const cartonVariantTexs = [meridianCartonTex, makeVariedCartonTex(1), makeVariedCartonTex(2), makeVariedCartonTex(3)];

      // Prismatic Polycarbonate LED High-Bay Diffuser Lens Texture (kills flat uniform white-box light bar tell!)
      const ledLensTex = makeCanvasTex(256, 128, function (g, w, h) {
        g.fillStyle = "#22272f";
        g.fillRect(0, 0, w, h);
        const rad = g.createRadialGradient(w * 0.5, h * 0.5, 8, w * 0.5, h * 0.5, w * 0.56);
        rad.addColorStop(0.0, "#fffdf6");
        rad.addColorStop(0.58, "#f3ebda");
        rad.addColorStop(0.88, "#c2b8a6");
        rad.addColorStop(1.0, "#50565f");
        g.fillStyle = rad;
        g.fillRect(8, 8, w - 16, h - 16);
        // Fine prismatic diffuser micro-ribs & twin internal louver dividers
        g.fillStyle = "rgba(60, 68, 78, 0.14)";
        for (let y = 12; y < h - 12; y += 6) {
          g.fillRect(8, y, w - 16, 2);
        }
        g.fillStyle = "#2d343e";
        g.fillRect(Math.floor(w * 0.33), 6, 5, h - 12);
        g.fillRect(Math.floor(w * 0.67), 6, 5, h - 12);
      }, 1, 1, false);

      // Crisp 512x512 Analytic Overlapping Circular CNC Face-Mill Arc Stepover Normal + Anisotropic Roughness PBR Pair for 6061-T6 Manifolds!
      // Zero random surface grain noise: pure overlapping 63mm indexable shell-mill cycloidal pass bands with crisp directional sheen.
      const mfSize = 512;
      const mfHeight = new Float32Array(mfSize * mfSize);
      const mfRough = new Uint8Array(mfSize * mfSize * 4);
      const mfNormal = new Uint8Array(mfSize * mfSize * 4);
      const laneCenters = [0.16667, 0.50000, 0.83333];
      const cutterR = 0.265;
      const feedFreq = 22.0; // Sweeping 50mm shell-mill arcs per pass (silky crisp CNC face-mill sheen, zero coarse noise!)
      for (let py = 0; py < mfSize; py++) {
        const v = py / mfSize;
        for (let px = 0; px < mfSize; px++) {
          const u = px / mfSize;
          let hVal = 0.5;
          let aniso = 0.5;
          for (let li = 0; li < laneCenters.length; li++) {
            let dv = v - laneCenters[li];
            if (dv > 0.5) dv -= 1.0;
            if (dv < -0.5) dv += 1.0;
            const adv = Math.abs(dv);
            if (adv < cutterR) {
              const chord = Math.sqrt(Math.max(0.0, cutterR * cutterR - dv * dv));
              // Primary sweeping exit arc + softer trailing re-cut arc of multi-insert CNC face mill
              const phFwd = (u - chord) * (Math.PI * 2.0 * feedFreq) + li * 1.18;
              const phBack = (u + chord) * (Math.PI * 2.0 * feedFreq) + li * 2.09;
              const arcRidge = Math.sin(phFwd) * 0.66 + Math.sin(phFwd * 2.0) * 0.12 + Math.sin(phBack) * 0.22;
              const edgeT = Math.max(0.0, Math.min(1.0, (cutterR - adv) / 0.030));
              const wLane = edgeT * edgeT * (3.0 - 2.0 * edgeT);
              // Crisp stepover shoulder crease where adjacent CNC face-mill passes overlap
              const shoulder = (li % 2 === 0 ? 0.018 : -0.018) + (edgeT < 0.85 ? -0.022 * (1.0 - edgeT) : 0.0);
              const laneH = 0.5 + arcRidge * 0.14 + shoulder;
              hVal = hVal * (1.0 - wLane) + laneH * wLane;
              const arcAng = Math.atan2(dv, Math.max(chord, 0.001));
              const laneAniso = Math.cos(arcAng * 2.0 + (li % 2 === 0 ? 0.0 : 0.35)) * 0.5 + 0.5;
              aniso = aniso * (1.0 - wLane) + laneAniso * wLane;
            }
          }
          const idx = py * mfSize + px;
          mfHeight[idx] = hVal;
          // Anisotropic roughness modulation (0.76..1.00) -> paired with roughness=0.16 yields gleaming 0.12..0.16 directional CNC sheen!
          const rByte = Math.max(188, Math.min(255, Math.round((0.76 + (1.0 - aniso) * 0.18 + (hVal - 0.5) * 0.14) * 255)));
          const o4 = idx * 4;
          mfRough[o4] = rByte;
          mfRough[o4 + 1] = rByte;
          mfRough[o4 + 2] = rByte;
          mfRough[o4 + 3] = 255;
        }
      }
      const mfNormStr = 1.45;
      for (let py = 0; py < mfSize; py++) {
        const ym = ((py - 1 + mfSize) % mfSize) * mfSize;
        const y0 = py * mfSize;
        const yp = ((py + 1) % mfSize) * mfSize;
        for (let px = 0; px < mfSize; px++) {
          const xm = (px - 1 + mfSize) % mfSize;
          const xp = (px + 1) % mfSize;
          const nx = (mfHeight[y0 + xm] - mfHeight[y0 + xp]) * mfNormStr;
          const ny = (mfHeight[ym + px] - mfHeight[yp + px]) * mfNormStr;
          const nz = 1.0;
          const inv = 1.0 / Math.sqrt(nx * nx + ny * ny + nz * nz);
          const o4 = (y0 + px) * 4;
          mfNormal[o4] = Math.max(0, Math.min(255, Math.round((nx * inv * 0.5 + 0.5) * 255)));
          mfNormal[o4 + 1] = Math.max(0, Math.min(255, Math.round((ny * inv * 0.5 + 0.5) * 255)));
          mfNormal[o4 + 2] = Math.max(0, Math.min(255, Math.round((nz * inv * 0.5 + 0.5) * 255)));
          mfNormal[o4 + 3] = 255;
        }
      }
      const manifoldNormalTex = trackTex(configureTextureFiltering(new THREE.DataTexture(mfNormal, mfSize, mfSize, THREE.RGBAFormat), 1.0, 1.0, true));
      const manifoldRoughTex = trackTex(configureTextureFiltering(new THREE.DataTexture(mfRough, mfSize, mfSize, THREE.RGBAFormat), 1.0, 1.0, true));

      // Supervisor Robotics QC SCADA Console Screen Texture
      const scadaHmiTex = makeCanvasTex(256, 192, function (g, w, h) {
        g.fillStyle = "#08141a";
        g.fillRect(0, 0, w, h);
        g.strokeStyle = "#34d898";
        g.lineWidth = 5;
        g.strokeRect(5, 5, w - 10, h - 10);
        g.fillStyle = "#10323c";
        g.fillRect(8, 8, w - 16, 30);
        g.fillStyle = "#48f2ff";
        g.font = "bold 16px monospace";
        g.fillText("ROBOTICS QC SCADA", 18, 28);
        g.fillStyle = "#4cffb0";
        g.font = "bold 14px monospace";
        g.fillText("CELL: 6-AXIS AUTO", 18, 62);
        g.fillText("Cpk 1.86 | FPY 99.6%", 18, 86);
        g.fillStyle = "#f7c774";
        g.fillText("TORQUE: 12.0 Nm OK", 18, 110);
        // Live SPC sparkline bars
        for (let b = 0; b < 10; b++) {
          const bh = 18 + ((b * 13) % 28);
          g.fillStyle = b === 7 ? "#48f2ff" : "#34d898";
          g.fillRect(18 + b * 21, 174 - bh, 14, bh);
        }
      }, 1, 1, false);

      // Fresnel-feathered volumetric high-bay light beam ShaderMaterial (smoothly fades left/right/top/bottom -> ZERO hard triangle edges!)
      function makeVolumetricConeMat(colorHex, maxOpacity) {
        return trackMat(new THREE.ShaderMaterial({
          transparent: true,
          depthWrite: false,
          blending: THREE.AdditiveBlending,
          side: THREE.DoubleSide,
          uniforms: {
            uColor: { value: new THREE.Color(colorHex) },
            uOpacity: { value: maxOpacity }
          },
          vertexShader: [
            "varying vec2 vUv;",
            "varying vec3 vNormalV;",
            "varying vec3 vViewPos;",
            "void main() {",
            "  vUv = uv;",
            "  vec4 localPos = vec4(position, 1.0);",
            "  vec3 localNormal = normal;",
            "  #ifdef USE_INSTANCING",
            "    localPos = instanceMatrix * localPos;",
            "    localNormal = mat3(instanceMatrix) * localNormal;",
            "  #endif",
            "  vec4 mvPos = modelViewMatrix * localPos;",
            "  vViewPos = -mvPos.xyz;",
            "  vNormalV = normalize(normalMatrix * localNormal);",
            "  gl_Position = projectionMatrix * mvPos;",
            "}"
          ].join("\n"),
          fragmentShader: [
            "uniform vec3 uColor;",
            "uniform float uOpacity;",
            "varying vec2 vUv;",
            "varying vec3 vNormalV;",
            "varying vec3 vViewPos;",
            "void main() {",
            "  // Soft Fresnel edge fade eliminates hard silhouette triangles at grazing angles",
            "  float ndv = abs(dot(normalize(vNormalV), normalize(vViewPos)));",
            "  float edgeFade = pow(clamp(ndv, 0.0, 1.0), 2.4);",
            "  // Smooth vertical feathering at both fixture top (vUv.y -> 1.0) and floor bottom (vUv.y -> 0.0)",
            "  float topFade = smoothstep(1.0, 0.78, vUv.y);",
            "  float botFade = pow(smoothstep(0.0, 0.82, vUv.y), 1.65);",
            "  float alpha = edgeFade * topFade * botFade * uOpacity;",
            "  gl_FragColor = vec4(uColor, alpha);",
            "}"
          ].join("\n")
        }));
      }

      function applyNeutralAluminumIbl(mat) {
        mat.onBeforeCompile = function (shader) {
          shader.fragmentShader = shader.fragmentShader.replace(
            "#include <lights_fragment_maps>",
            [
              "#include <lights_fragment_maps>",
              "{ float radLum = dot(radiance, vec3(0.299, 0.587, 0.114)); radiance = mix(radiance, vec3(radLum * 0.98, radLum * 1.00, radLum * 1.03), 0.80); }",
              "{ float irrLum = dot(iblIrradiance, vec3(0.299, 0.587, 0.114)); iblIrradiance = mix(iblIrradiance, vec3(irrLum * 0.98, irrLum * 1.00, irrLum * 1.03), 0.74); }"
            ].join("\n")
          );
        };
        mat.customProgramCacheKey = function () { return "neutral_6061_alum_ibl_v1"; };
        return mat;
      }

      // Shared Industrial Tier-1 Plant PBR Materials (physically calibrated matte/oily concrete + satin steel trusses!)
      MAT = {
        floor: trackMat(new THREE.MeshStandardMaterial({
          map: floorPbr.map,
          roughnessMap: floorPbr.roughnessMap,
          normalMap: floorPbr.normalMap,
          normalScale: new THREE.Vector2(0.22, 0.22),
          roughness: 1.0,
          metalness: 0.03,
          envMapIntensity: 0.78
        })),
        wall: trackMat(new THREE.MeshStandardMaterial({
          map: wallPbr.map,
          roughnessMap: wallPbr.roughnessMap,
          normalMap: wallPbr.normalMap,
          normalScale: new THREE.Vector2(0.68, 0.68),
          roughness: 0.92,
          metalness: 0.06,
          envMapIntensity: 0.34
        })),
        dado: trackMat(new THREE.MeshStandardMaterial({
          map: dadoPbr.map,
          bumpMap: dadoPbr.bumpMap,
          bumpScale: 0.022,
          roughness: 0.84,
          metalness: 0.06,
          envMapIntensity: 0.28
        })),
        roofDeck: trackMat(new THREE.MeshStandardMaterial({
          name: "factory_corrugated_deck",
          map: roofDeckPbr.map,
          normalMap: roofDeckPbr.normalMap,
          normalScale: new THREE.Vector2(0.85, 0.85),
          roughnessMap: roofDeckPbr.roughnessMap,
          color: 0xa6afb9,
          emissive: 0x1a2028,
          emissiveIntensity: 0.24,
          roughness: 1.0,
          metalness: 0.32,
          envMapIntensity: 0.68
        })),
        rollupDoor: trackMat(new THREE.MeshStandardMaterial({
          map: rollupPbr.map,
          bumpMap: rollupPbr.bumpMap,
          bumpScale: 0.030,
          roughness: 0.44,
          metalness: 0.54,
          envMapIntensity: 0.52
        })),
        truss: trackMat(new THREE.MeshStandardMaterial({
          name: "factory_steel_warren",
          vertexColors: true,
          roughness: 0.58,
          metalness: 0.62,
          envMapIntensity: 0.74
        })),
        trussSolid: trackMat(new THREE.MeshStandardMaterial({
          name: "factory_steel_joist_primer",
          color: 0x565d66,
          roughness: 0.58,
          metalness: 0.62,
          envMapIntensity: 0.72
        })),
        spiralDuct: trackMat(new THREE.MeshStandardMaterial({
          name: "factory_spiral_hvac_duct",
          map: spiralDuctPbr.map,
          normalMap: spiralDuctPbr.normalMap,
          normalScale: new THREE.Vector2(0.75, 0.75),
          roughnessMap: spiralDuctPbr.roughnessMap,
          color: 0xc2cbd4,
          roughness: 1.0,
          metalness: 0.76,
          envMapIntensity: 0.94
        })),
        emtConduit: trackMat(new THREE.MeshStandardMaterial({
          name: "factory_emt_conduit",
          map: conduitPatinaTex,
          color: 0x9aa4ae,
          roughness: 0.38,
          metalness: 0.76,
          envMapIntensity: 0.82
        })),
        copperPipe: trackMat(new THREE.MeshStandardMaterial({
          name: "factory_copper_header",
          map: conduitPatinaTex,
          color: 0xb6724a,
          roughness: 0.36,
          metalness: 0.82,
          envMapIntensity: 0.88
        })),
        sprinklerRed: trackMat(new THREE.MeshStandardMaterial({
          name: "factory_sprinkler_main",
          map: conduitPatinaTex,
          color: 0x8f2b24,
          roughness: 0.46,
          metalness: 0.34,
          envMapIntensity: 0.58
        })),
        conduitBlue: trackMat(new THREE.MeshStandardMaterial({
          map: conduitPatinaTex,
          color: 0x2a6696,
          roughness: 0.48,
          metalness: 0.42,
          envMapIntensity: 0.56
        })),
        conduitAmber: trackMat(new THREE.MeshStandardMaterial({
          map: conduitPatinaTex,
          color: 0x9c6e26,
          roughness: 0.54,
          metalness: 0.40,
          envMapIntensity: 0.48
        })),
        conduitGalv: trackMat(new THREE.MeshStandardMaterial({
          map: conduitPatinaTex,
          color: 0x767e86,
          roughness: 0.44,
          metalness: 0.70,
          envMapIntensity: 0.68
        })),
        dockGlassPane: trackMat(new THREE.MeshStandardMaterial({
          name: "mat_glass_dock_frosted",
          map: dockGlassPbr.map,
          emissiveMap: dockGlassPbr.emissiveMap,
          roughnessMap: dockGlassPbr.roughnessMap,
          color: 0xe6eff8,
          emissive: 0xcfe0f2,
          emissiveIntensity: 0.54,
          roughness: 1.0,
          metalness: 0.04,
          envMapIntensity: 0.52
        })),
        scuffedHazard: trackMat(new THREE.MeshStandardMaterial({
          map: scuffedHazardTex,
          roughness: 0.62,
          metalness: 0.16,
          envMapIntensity: 0.52
        })),
        placardHv: trackMat(new THREE.MeshStandardMaterial({
          map: placardHvTex,
          roughness: 0.46,
          metalness: 0.24,
          envMapIntensity: 0.52
        })),
        placardLoto: trackMat(new THREE.MeshStandardMaterial({
          map: placardLotoTex,
          roughness: 0.46,
          metalness: 0.24,
          envMapIntensity: 0.52
        })),
        placardForklift: trackMat(new THREE.MeshStandardMaterial({
          map: placardForkliftTex,
          roughness: 0.48,
          metalness: 0.22,
          envMapIntensity: 0.52
        })),
        grimeDripDecal: trackMat(new THREE.MeshStandardMaterial({
          map: wallGrimeDripTex,
          transparent: true,
          opacity: 0.78,
          roughness: 0.82,
          metalness: 0.02,
          envMapIntensity: 0.25,
          depthWrite: false,
          polygonOffset: true,
          polygonOffsetFactor: -2
        })),
        palletWood: trackMat(new THREE.MeshStandardMaterial({
          map: palletWoodTex,
          color: 0xffffff,
          roughness: 0.86,
          metalness: 0.02,
          envMapIntensity: 0.34
        })),
        wireBinSteel: trackMat(new THREE.MeshStandardMaterial({
          name: "factory_wire_gaylord_steel",
          color: 0x929ca6,
          roughness: 0.44,
          metalness: 0.74,
          envMapIntensity: 0.82
        })),
        aisleTireWear: trackMat(new THREE.MeshStandardMaterial({
          map: dockGrimePbr.aisleTireMap,
          transparent: true,
          opacity: 0.84,
          roughness: 0.84,
          metalness: 0.02,
          envMapIntensity: 0.32,
          depthWrite: false,
          polygonOffset: true,
          polygonOffsetFactor: -2,
          polygonOffsetUnits: -1
        })),
        ledFixture: trackMat(new THREE.MeshStandardMaterial({
          name: "factory_led_fixture",
          map: ledLensTex,
          emissiveMap: ledLensTex,
          color: 0xf7f2e8,
          emissive: 0xf5ead4,
          emissiveIntensity: 1.55,
          roughness: 0.28,
          metalness: 0.08
        })),
        dockAmberLamp: trackMat(new THREE.MeshStandardMaterial({
          color: 0xe6be82,
          emissive: 0xd88824,
          emissiveIntensity: 1.12,
          roughness: 0.22
        })),
        volCone: makeVolumetricConeMat(0xfff4e2, 0.036),
        dockCone: makeVolumetricConeMat(0xfff0d6, 0.024),
        contactAoRect: trackMat(new THREE.MeshBasicMaterial({
          map: robDet.contactAoRectTex,
          transparent: true,
          opacity: 0.58,
          depthWrite: false,
          polygonOffset: true,
          polygonOffsetFactor: -3
        })),
        contactAoRound: trackMat(new THREE.MeshBasicMaterial({
          map: robDet.contactAoRoundTex,
          transparent: true,
          opacity: 0.62,
          depthWrite: false,
          polygonOffset: true,
          polygonOffsetFactor: -3
        })),
        oilDecal: trackMat(new THREE.MeshStandardMaterial({
          map: robDet.oilDecalTex,
          transparent: true,
          opacity: 0.62,
          roughness: 0.16,
          metalness: 0.05,
          envMapIntensity: 1.78,
          depthWrite: false,
          polygonOffset: true,
          polygonOffsetFactor: -2
        })),
        aisleDecal: trackMat(new THREE.MeshStandardMaterial({
          map: robDet.aisleTex,
          transparent: true,
          opacity: 0.86,
          roughness: 0.78,
          metalness: 0.02,
          envMapIntensity: 0.28,
          depthWrite: false,
          polygonOffset: true,
          polygonOffsetFactor: -1
        })),
        dockFloorGrime: trackMat(new THREE.MeshStandardMaterial({
          map: dockGrimePbr.bayMap,
          roughnessMap: dockGrimePbr.bayRough,
          roughness: 1.0,
          metalness: 0.03,
          envMapIntensity: 0.82,
          transparent: true,
          opacity: 0.94,
          depthWrite: false,
          polygonOffset: true,
          polygonOffsetFactor: -2,
          polygonOffsetUnits: -2
        })),
        shippingLaneWear: trackMat(new THREE.MeshStandardMaterial({
          map: dockGrimePbr.laneMap,
          roughness: 0.84,
          metalness: 0.02,
          envMapIntensity: 0.38,
          transparent: true,
          opacity: 0.86,
          depthWrite: false,
          polygonOffset: true,
          polygonOffsetFactor: -2,
          polygonOffsetUnits: -1
        })),
        signPpe: trackMat(new THREE.MeshStandardMaterial({ map: signPpeTex, roughness: 0.42, metalness: 0.22, envMapIntensity: 0.55 })),
        signLineA: trackMat(new THREE.MeshStandardMaterial({ map: signLineATex, roughness: 0.40, metalness: 0.28, envMapIntensity: 0.55 })),
        signRobot: trackMat(new THREE.MeshStandardMaterial({ map: signRobotTex, roughness: 0.42, metalness: 0.20, envMapIntensity: 0.55 })),
        dockBadges: dockBadgeMats,
        yellowLine: trackMat(new THREE.MeshStandardMaterial({
          map: robDet.yellowLineTex,
          transparent: true,
          opacity: 0.90,
          roughness: 0.74,
          metalness: 0.02,
          envMapIntensity: 0.32,
          depthWrite: false,
          polygonOffset: true,
          polygonOffsetFactor: -1
        })),
        hazard: trackMat(new THREE.MeshStandardMaterial({ map: hazardTex, roughness: 0.44, metalness: 0.14, envMapIntensity: 0.65 })),
        steelDark: trackMat(new THREE.MeshStandardMaterial({ color: 0x161a20, roughness: 0.36, metalness: 0.78, envMapIntensity: 0.82 })),
        castIron: trackMat(new THREE.MeshStandardMaterial({ color: 0x181c22, roughness: 0.42, metalness: 0.76, envMapIntensity: 0.82 })),
        steelLight: trackMat(new THREE.MeshStandardMaterial({ color: 0x9ca6b2, roughness: 0.24, metalness: 0.90, envMapIntensity: 1.15 })),
        chrome: trackMat(new THREE.MeshStandardMaterial({ color: 0xd0d6de, roughness: 0.14, metalness: 0.96, envMapIntensity: 1.35 })),
        cncBody: trackMat(new THREE.MeshStandardMaterial({
          map: cncPanel.map,
          roughnessMap: cncPanel.roughnessMap,
          bumpMap: cncPanel.bumpMap,
          bumpScale: 0.022,
          roughness: 1.0,
          metalness: 0.48,
          envMapIntensity: 1.35
        })),
        swissBody: trackMat(new THREE.MeshStandardMaterial({
          map: swissPanel.map,
          roughnessMap: swissPanel.roughnessMap,
          bumpMap: swissPanel.bumpMap,
          bumpScale: 0.022,
          roughness: 1.0,
          metalness: 0.62,
          envMapIntensity: 1.4
        })),
        washBody: trackMat(new THREE.MeshStandardMaterial({
          map: washPanel.map,
          roughnessMap: washPanel.roughnessMap,
          bumpMap: washPanel.bumpMap,
          bumpScale: 0.018,
          roughness: 1.0,
          metalness: 0.78,
          envMapIntensity: 1.5
        })),
        cncHeader: trackMat(new THREE.MeshStandardMaterial({ map: cncHeaderTex, roughness: 0.30, metalness: 0.45, envMapIntensity: 1.25 })),
        swissHeader: trackMat(new THREE.MeshStandardMaterial({ map: swissHeaderTex, roughness: 0.30, metalness: 0.55, envMapIntensity: 1.3 })),
        cncTrim: trackMat(new THREE.MeshStandardMaterial({ color: 0x171d25, roughness: 0.34, metalness: 0.76, envMapIntensity: 1.35 })),
        cncFrame: trackMat(new THREE.MeshStandardMaterial({ color: 0xbac4d0, roughness: 0.28, metalness: 0.56, envMapIntensity: 1.45 })),
        robotOrange: trackMat(new THREE.MeshStandardMaterial({
          map: robDet.robotOrangeTex,
          roughness: 0.26,
          metalness: 0.58,
          envMapIntensity: 1.60
        })),
        robotOrangeSolid: trackMat(new THREE.MeshStandardMaterial({
          color: 0xe65e0d,
          roughness: 0.26,
          metalness: 0.58,
          envMapIntensity: 1.60
        })),
        cableRubber: trackMat(new THREE.MeshStandardMaterial({
          color: 0x14181e,
          bumpMap: robDet.cableBump,
          bumpScale: 0.028,
          roughness: 0.72,
          metalness: 0.14
        })),
        safetyCage: trackMat(new THREE.MeshStandardMaterial({
          map: robDet.safetyMeshTex,
          transparent: true,
          alphaTest: 0.32,
          roughness: 0.42,
          metalness: 0.68,
          side: THREE.DoubleSide
        })),
        cobotBlue: trackMat(new THREE.MeshStandardMaterial({ color: 0x247ec9, roughness: 0.24, metalness: 0.52, envMapIntensity: 1.45 })),
        cobotWhite: trackMat(new THREE.MeshStandardMaterial({ color: 0xeaf0f6, roughness: 0.20, metalness: 0.36, envMapIntensity: 1.4 })),
        rackBlue: trackMat(new THREE.MeshStandardMaterial({ color: 0x1d4e7a, roughness: 0.34, metalness: 0.68, envMapIntensity: 1.3 })),
        brass: trackMat(new THREE.MeshStandardMaterial({ color: 0xe8b54c, roughness: 0.18, metalness: 0.94, envMapIntensity: 1.8 })),
        woodPallet: trackMat(new THREE.MeshStandardMaterial({ color: 0x8a653f, roughness: 0.86, metalness: 0.02 })),
        cardboard: trackMat(new THREE.MeshStandardMaterial({ color: 0xb68c5b, roughness: 0.84, metalness: 0.02 })),
        glassWindow: trackMat(new THREE.MeshPhysicalMaterial({
          color: 0x3b6e88,
          transparent: true,
          opacity: 0.32,
          roughness: 0.05,
          metalness: 0.18,
          envMapIntensity: 1.8
        })),
        coolantGlow: trackMat(new THREE.MeshStandardMaterial({
          color: 0xf6f1e6,
          emissive: 0xf4ebd8,
          emissiveIntensity: 1.25,
          roughness: 0.22,
          metalness: 0.04
        })),
        nozzleBlue: trackMat(new THREE.MeshStandardMaterial({ color: 0x38424c, roughness: 0.46, metalness: 0.65 })),
        hmi: trackMat(new THREE.MeshStandardMaterial({ map: hmiCncTex, emissive: 0x1e5c42, emissiveIntensity: 0.62, roughness: 0.24 })),
        hmiSwiss: trackMat(new THREE.MeshStandardMaterial({ map: hmiSwissTex, emissive: 0x1e5c42, emissiveIntensity: 0.62, roughness: 0.24 })),
        andonScreen: trackMat(new THREE.MeshStandardMaterial({
          map: andonTex,
          emissiveMap: andonTex,
          emissive: 0xd6dee6,
          emissiveIntensity: 0.72,
          roughness: 0.46,
          metalness: 0.08,
          envMapIntensity: 0.35
        })),
        convChassis: trackMat(new THREE.MeshStandardMaterial({
          vertexColors: true,
          roughness: 0.40,
          metalness: 0.74,
          envMapIntensity: 0.58
        })),
        belt: trackMat(new THREE.MeshStandardMaterial({
          map: beltTex,
          roughnessMap: beltRoughTex,
          bumpMap: beltBumpTex,
          bumpScale: 0.016,
          roughness: 1.0,
          metalness: 0.14,
          envMapIntensity: 0.45
        })),
        flowArrow: trackMat(new THREE.MeshBasicMaterial({ color: 0xf7c774, transparent: true, opacity: 0.90 })),
        lightGreen: trackMat(new THREE.MeshStandardMaterial({ color: 0x149042, emissive: 0x0e8238, emissiveIntensity: 0.98, roughness: 0.16, metalness: 0.04 })),
        lightAmber: trackMat(new THREE.MeshStandardMaterial({ color: 0xd87c14, emissive: 0xc86c0a, emissiveIntensity: 1.05, roughness: 0.16, metalness: 0.04 })),
        lightRed: trackMat(new THREE.MeshStandardMaterial({ color: 0xc6241a, emissive: 0xb61a12, emissiveIntensity: 1.10, roughness: 0.16, metalness: 0.04 })),
        visionCyan: trackMat(new THREE.MeshStandardMaterial({ color: 0x5d6874, roughness: 0.34, metalness: 0.78 })),
        scrapBinRed: trackMat(new THREE.MeshStandardMaterial({ color: 0x6e1410, roughness: 0.40, metalness: 0.36, envMapIntensity: 0.65 })),
        // Photorealistic Hot Tungsten Additive Spark Streak Shader (Gaussian optical blur + white-hot head -> amber tail!)
        sparkMat: trackMat(new THREE.ShaderMaterial({
          transparent: true,
          depthWrite: false,
          blending: THREE.AdditiveBlending,
          side: THREE.DoubleSide,
          vertexShader: [
            "varying vec2 vUv;",
            "varying vec3 vColor;",
            "void main() {",
            "  vUv = uv;",
            "  #ifdef USE_INSTANCING_COLOR",
            "    vColor = instanceColor;",
            "  #else",
            "    vColor = vec3(1.0, 0.72, 0.24);",
            "  #endif",
            "  vec4 localPos = vec4(position, 1.0);",
            "  #ifdef USE_INSTANCING",
            "    localPos = instanceMatrix * localPos;",
            "  #endif",
            "  gl_Position = projectionMatrix * modelViewMatrix * localPos;",
            "}"
          ].join("\n"),
          fragmentShader: [
            "varying vec2 vUv;",
            "varying vec3 vColor;",
            "void main() {",
            "  // Soft Gaussian cross-section profile -> optical blur & zero razor-sharp flat polygon edges",
            "  float crossDist = (vUv.x - 0.5) * 2.0;",
            "  float widthMask = exp(-crossDist * crossDist * 5.2);",
            "  // Tapered velocity streak: smooth ember tail (vUv.y -> 0) to intense incandescent head (vUv.y -> 0.88)",
            "  float tailFade = pow(smoothstep(0.0, 0.82, vUv.y), 1.45);",
            "  float headCap = smoothstep(1.0, 0.88, vUv.y);",
            "  float coreHot = exp(-pow((vUv.y - 0.84) / 0.18, 2.0)) * exp(-crossDist * crossDist * 7.5);",
            "  float alpha = clamp(widthMask * tailFade * headCap, 0.0, 1.0);",
            "  if (alpha < 0.015) discard;",
            "  // HDR white-gold tungsten core fading into warm amber tail so UnrealBloom creates real spark streaks!",
            "  vec3 hotCore = vec3(3.25, 2.82, 2.02);",
            "  vec3 emberTail = vColor * vec3(1.95, 1.08, 0.28);",
            "  vec3 col = mix(emberTail, hotCore, clamp(coreHot * 1.25 + vUv.y * 0.48, 0.0, 1.0));",
            "  gl_FragColor = vec4(col * alpha, alpha);",
            "}"
          ].join("\n")
        })),
        // 4 Tuned PBR Materials for Pure Neutral-Silver CNC-Machined 6061-T6 Billet Aluminum Manifolds (#d8dde4, crisp CNC face-mill marks!)
        partStage0: trackMat(applyNeutralAluminumIbl(new THREE.MeshStandardMaterial({
          name: "factory_part_stage0",
          vertexColors: true,
          normalMap: manifoldNormalTex,
          normalScale: new THREE.Vector2(0.18, 0.18),
          roughnessMap: manifoldRoughTex,
          roughness: 0.32,
          metalness: 0.85,
          envMapIntensity: 1.25
        }))),
        partStage1: trackMat(applyNeutralAluminumIbl(new THREE.MeshStandardMaterial({
          name: "factory_part_stage1",
          vertexColors: true,
          normalMap: manifoldNormalTex,
          normalScale: new THREE.Vector2(0.26, 0.26),
          roughnessMap: manifoldRoughTex,
          roughness: 0.16,
          metalness: 0.94,
          envMapIntensity: 1.48
        }))),
        partStage2: trackMat(applyNeutralAluminumIbl(new THREE.MeshStandardMaterial({
          name: "factory_part_stage2",
          vertexColors: true,
          normalMap: manifoldNormalTex,
          normalScale: new THREE.Vector2(0.26, 0.26),
          roughnessMap: manifoldRoughTex,
          roughness: 0.16,
          metalness: 0.94,
          envMapIntensity: 1.48
        }))),
        partStage3: trackMat(applyNeutralAluminumIbl(new THREE.MeshStandardMaterial({
          name: "factory_part_stage3",
          vertexColors: true,
          normalMap: manifoldNormalTex,
          normalScale: new THREE.Vector2(0.26, 0.26),
          roughnessMap: manifoldRoughTex,
          roughness: 0.16,
          metalness: 0.94,
          envMapIntensity: 1.48
        }))),
        partStage3Gen1: trackMat(applyNeutralAluminumIbl(new THREE.MeshStandardMaterial({
          name: "factory_part_stage3_gen1",
          vertexColors: true,
          normalMap: manifoldNormalTex,
          normalScale: new THREE.Vector2(0.26, 0.26),
          roughnessMap: manifoldRoughTex,
          roughness: 0.16,
          metalness: 0.94,
          envMapIntensity: 1.48
        }))),
        partStage3Gen2: trackMat(applyNeutralAluminumIbl(new THREE.MeshStandardMaterial({
          name: "factory_part_stage3_gen2",
          vertexColors: true,
          normalMap: manifoldNormalTex,
          normalScale: new THREE.Vector2(0.26, 0.26),
          roughnessMap: manifoldRoughTex,
          roughness: 0.16,
          metalness: 0.94,
          envMapIntensity: 1.50
        }))),
        partStage3Gen3: trackMat(applyNeutralAluminumIbl(new THREE.MeshStandardMaterial({
          name: "factory_part_stage3_gen3",
          vertexColors: true,
          normalMap: manifoldNormalTex,
          normalScale: new THREE.Vector2(0.26, 0.26),
          roughnessMap: manifoldRoughTex,
          roughness: 0.16,
          metalness: 0.94,
          envMapIntensity: 1.48
        }))),
        partStage3Gen3Led: trackMat(new THREE.MeshStandardMaterial({
          color: 0x3b6e56,
          emissive: 0x1a7848,
          emissiveIntensity: 0.45,
          roughness: 0.28,
          metalness: 0.55
        })),

        // Autonomous Guided Vehicle (AGV) & Plant-Floor Supervisor Console PBR Materials (zero floor hologram decals!)
        agvChassis: trackMat(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.30, metalness: 0.56, envMapIntensity: 1.48 })),
        agvWheel: trackMat(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.74, metalness: 0.24, envMapIntensity: 0.9 })),
        agvBilletCrate: trackMat(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.26, metalness: 0.78, envMapIntensity: 1.65 })),
        agvLaserBar: trackMat(new THREE.MeshStandardMaterial({
          color: 0xdc8418,
          emissive: 0xc86c0c,
          emissiveIntensity: 0.78,
          roughness: 0.20
        })),
        agvRearLed: trackMat(new THREE.MeshStandardMaterial({
          color: 0xbc1c16,
          emissive: 0xa2140e,
          emissiveIntensity: 0.76,
          roughness: 0.20
        })),
        agvBeaconDome: trackMat(new THREE.MeshStandardMaterial({
          color: 0xdc8818,
          emissive: 0xc66e0c,
          emissiveIntensity: 0.85,
          transparent: true,
          opacity: 0.90,
          roughness: 0.16
        })),
        agvBeaconCore: trackMat(new THREE.MeshStandardMaterial({ color: 0xe8b454, emissive: 0xd0881c, emissiveIntensity: 0.72, roughness: 0.22 })),
        meridianBox: trackMat(new THREE.MeshStandardMaterial({ map: meridianCartonTex, roughness: 0.82, metalness: 0.03 })),
        cartonVariants: cartonVariantTexs.map(function (tex, idx) {
          return trackMat(new THREE.MeshStandardMaterial({
            map: tex,
            roughness: idx === 2 ? 0.36 : (0.80 + (idx % 2) * 0.06),
            metalness: 0.03
          }));
        }),
        shrinkWrap: trackMat(new THREE.MeshPhysicalMaterial({
          color: 0xdff2ff,
          transparent: true,
          opacity: 0.26,
          roughness: 0.06,
          metalness: 0.08,
          envMapIntensity: 2.1,
          depthWrite: false
        })),
        scadaScreen: trackMat(new THREE.MeshStandardMaterial({
          map: scadaHmiTex,
          emissive: 0x1b6258,
          emissiveIntensity: 0.85,
          roughness: 0.20
        }))
      };

      ghostMatValid = trackMat(new THREE.MeshBasicMaterial({ color: 0x38c98a, transparent: true, opacity: 0.42, depthWrite: false }));
      ghostMatInvalid = trackMat(new THREE.MeshBasicMaterial({ color: 0xe05a4f, transparent: true, opacity: 0.48, depthWrite: false }));
      MAT.heatmapTile = trackMat(new THREE.MeshBasicMaterial({
        color: 0xffffff,
        transparent: true,
        opacity: 0.62,
        depthWrite: false,
        side: THREE.DoubleSide
      }));
      MAT.heatmapRing = trackMat(new THREE.MeshBasicMaterial({
        color: 0xffffff,
        transparent: true,
        opacity: 0.92,
        depthWrite: false,
        side: THREE.DoubleSide
      }));
      MAT.stampGhost = trackMat(new THREE.MeshBasicMaterial({
        color: 0xffffff,
        transparent: true,
        opacity: 0.46,
        depthWrite: false
      }));

      // Shared high-detail primitive & merged geometries
      GEO = {
        unitBox: trackGeo(new THREE.BoxGeometry(1, 1, 1)),
        unitPlane: trackGeo(new THREE.PlaneGeometry(1, 1)),
        poleCyl: trackGeo(new THREE.CylinderGeometry(0.025, 0.025, 0.46, 10)),
        pipeCyl: trackGeo(new THREE.CylinderGeometry(0.038, 0.038, 1.0, 10)),
        beaconCyl: trackGeo(new THREE.CylinderGeometry(0.055, 0.055, 0.12, 12)),
        spindleCyl: trackGeo(new THREE.CylinderGeometry(0.055, 0.026, 0.24, 12)),
        boltRingCyl: trackGeo(new THREE.CylinderGeometry(0.095, 0.095, 0.035, 14)),
        volCone: trackGeo(new THREE.CylinderGeometry(0.32, 2.35, 5.2, 16, 1, true)),
        dockCone: trackGeo(new THREE.CylinderGeometry(0.26, 2.1, 3.6, 14, 1, true)),
        // Crossed tapered ribbon streak geometry (local Z from -0.5 tail to +0.5 head, UV.y = 0..1!)
        sparkGeo: (function () {
          const hw = 0.0085;
          const hl = 0.055;
          // 2 orthogonal ribbon quads along Z so streak reads cleanly from every viewing angle!
          const pos = new Float32Array([
            // Quad A (XZ plane, horizontal ribbon)
            -hw * 0.45, 0, -hl,   hw * 0.45, 0, -hl,   hw, 0, hl,
            -hw * 0.45, 0, -hl,   hw, 0, hl,          -hw, 0, hl,
            // Quad B (YZ plane, vertical ribbon)
            0, -hw * 0.45, -hl,   0,  hw * 0.45, -hl,  0,  hw, hl,
            0, -hw * 0.45, -hl,   0,  hw, hl,          0, -hw, hl
          ]);
          const uvs = new Float32Array([
            0, 0,  1, 0,  1, 1,
            0, 0,  1, 1,  0, 1,
            0, 0,  1, 0,  1, 1,
            0, 0,  1, 1,  0, 1
          ]);
          const g = new THREE.BufferGeometry();
          g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
          g.setAttribute("uv", new THREE.BufferAttribute(uvs, 2));
          g.computeVertexNormals();
          return trackGeo(g);
        })(),

        // Beveled Die-Cast Aluminum High-Bay LED Fixture with Finned Heatsink, Driver Box, Hanger Struts & Recessed Frame!
        highBayHousing: buildMergedColoredGeo([
          // Main beveled extruded aluminum reflector chassis
          { kind: "box", w: 0.62, h: 0.085, d: 1.92, x: 0, y: 0.04, z: 0, color: 0x262d36 },
          { kind: "box", w: 0.56, h: 0.045, d: 1.86, x: 0, y: 0.095, z: 0, color: 0x353e4a },
          // 6 Extruded aluminum top heatsink cooling fins running longitudinally along Z
          { kind: "box", w: 0.022, h: 0.068, d: 1.72, x: -0.22, y: 0.145, z: 0, color: 0x454f5c },
          { kind: "box", w: 0.022, h: 0.068, d: 1.72, x: -0.13, y: 0.145, z: 0, color: 0x454f5c },
          { kind: "box", w: 0.022, h: 0.068, d: 1.72, x: -0.04, y: 0.145, z: 0, color: 0x454f5c },
          { kind: "box", w: 0.022, h: 0.068, d: 1.72, x:  0.04, y: 0.145, z: 0, color: 0x454f5c },
          { kind: "box", w: 0.022, h: 0.068, d: 1.72, x:  0.13, y: 0.145, z: 0, color: 0x454f5c },
          { kind: "box", w: 0.022, h: 0.068, d: 1.72, x:  0.22, y: 0.145, z: 0, color: 0x454f5c },
          // Central power driver / ballast junction box + steel truss hanger rods
          { kind: "box", w: 0.24, h: 0.095, d: 0.52, x: 0, y: 0.185, z: 0, color: 0x1b2028 },
          { kind: "box", w: 0.026, h: 0.36, d: 0.026, x: 0, y: 0.28, z: -0.68, color: 0x58626e },
          { kind: "box", w: 0.026, h: 0.36, d: 0.026, x: 0, y: 0.28, z:  0.68, color: 0x58626e },
          // Dark anodized recessed perimeter lens bezel frame + twin cross-mullion louver bars
          { kind: "box", w: 0.045, h: 0.055, d: 1.94, x: -0.29, y: -0.022, z: 0, color: 0x181d24 },
          { kind: "box", w: 0.045, h: 0.055, d: 1.94, x:  0.29, y: -0.022, z: 0, color: 0x181d24 },
          { kind: "box", w: 0.62,  h: 0.055, d: 0.055, x: 0, y: -0.022, z: -0.94, color: 0x181d24 },
          { kind: "box", w: 0.62,  h: 0.055, d: 0.055, x: 0, y: -0.022, z:  0.94, color: 0x181d24 },
          { kind: "box", w: 0.54,  h: 0.026, d: 0.026, x: 0, y: -0.036, z: -0.32, color: 0x262d36 },
          { kind: "box", w: 0.54,  h: 0.026, d: 0.026, x: 0, y: -0.036, z:  0.32, color: 0x262d36 }
        ], false),

        // Framed Industrial Wall-Pack Dock Bay Lamp Housing (replaces bare white box above dock doors!)
        dockLampHousing: buildMergedColoredGeo([
          { kind: "box", w: 0.28, h: 0.14, d: 1.24, x: 0, y: 0.02, z: 0, color: 0x222831 },
          { kind: "box", w: 0.24, h: 0.04, d: 1.18, x: 0, y: 0.10, z: 0, color: 0x3b4450 },
          { kind: "box", w: 0.30, h: 0.04, d: 0.045, x: 0, y: -0.045, z: -0.60, color: 0x181d24 },
          { kind: "box", w: 0.30, h: 0.04, d: 0.045, x: 0, y: -0.045, z:  0.60, color: 0x181d24 },
          { kind: "box", w: 0.04, h: 0.04, d: 1.24, x: -0.13, y: -0.045, z: 0, color: 0x181d24 },
          { kind: "box", w: 0.04, h: 0.04, d: 1.24, x:  0.13, y: -0.045, z: 0, color: 0x181d24 }
        ], false),

        // Sculpted Structural Steel I-Beam Column with Bolted Baseplate & Overhead Knee-Brace Gusset (satin primer steel!)
        iBeamCol: buildMergedColoredGeo([
          // Center web
          { kind: "box", w: 0.06, h: 6.6, d: 0.30, x: 0, y: 3.3, z: 0, color: 0x454d58 },
          // Front & Back wide flanges
          { kind: "box", w: 0.30, h: 6.6, d: 0.045, x: 0, y: 3.3, z: -0.15, color: 0x545d68 },
          { kind: "box", w: 0.30, h: 6.6, d: 0.045, x: 0, y: 3.3, z: 0.15, color: 0x545d68 },
          // Heavy bolted steel floor baseplate + muted safety-yellow bumper guard
          { kind: "box", w: 0.52, h: 0.06, d: 0.52, x: 0, y: 0.03, z: 0, color: 0x3b424c },
          { kind: "box", w: 0.36, h: 0.22, d: 0.36, x: 0, y: 0.16, z: 0, color: 0xc28a1c },
          // Top steel bolted gusset plate
          { kind: "box", w: 0.42, h: 0.52, d: 0.42, x: 0, y: 6.18, z: 0, color: 0x4d5560 }
        ]),

        // 6.0m-Span Open-Web K-Series Steel Bar-Joist Module (instanced across every roof bay for dense industrial ceiling!)
        barJoist6m: (function () {
          const span = 6.0;
          const depth = 0.42;
          const bays = 8;
          const bLen = span / bays;
          const dLen = Math.hypot(bLen * 0.5, depth);
          const dAng = Math.atan2(depth, bLen * 0.5);
          const parts = [
            // Double top chord steel angles + bearing seats
            { kind: "box", w: span, h: 0.055, d: 0.085, x: 0, y: depth * 0.5, z: 0, color: 0x5d6570 },
            // Bottom tension chord
            { kind: "box", w: span - 0.16, h: 0.048, d: 0.072, x: 0, y: -depth * 0.5, z: 0, color: 0x4f5660 },
            // End bearing shoes
            { kind: "box", w: 0.14, h: 0.14, d: 0.11, x: -span * 0.5 + 0.07, y: depth * 0.5 - 0.04, z: 0, color: 0x464d56 },
            { kind: "box", w: 0.14, h: 0.14, d: 0.11, x:  span * 0.5 - 0.07, y: depth * 0.5 - 0.04, z: 0, color: 0x464d56 }
          ];
          for (let bi = 0; bi < bays; bi++) {
            const x0 = -span * 0.5 + bi * bLen;
            parts.push({
              kind: "box", w: dLen, h: 0.032, d: 0.034,
              x: x0 + bLen * 0.25, y: 0, z: 0,
              rz: dAng, color: 0x626a74
            });
            parts.push({
              kind: "box", w: dLen, h: 0.032, d: 0.034,
              x: x0 + bLen * 0.75, y: 0, z: 0,
              rz: -dAng, color: 0x505762
            });
          }
          return buildMergedColoredGeo(parts, false);
        })(),

        // Galvanized Round HVAC Duct Cylinder Segment (1.0m length, radius 1.0 scaled per instance)
        spiralDuctCyl: trackGeo(new THREE.CylinderGeometry(1.0, 1.0, 1.0, 18, 1, false)),

        // Galvanized HVAC Strap Clamp Band + Top Clevis Lug (fits r=0.23m main spiral duct)
        ductClamp: buildMergedColoredGeo([
          { kind: "cyl", rt: 0.246, rb: 0.246, h: 0.055, seg: 16, rz: Math.PI * 0.5, x: 0, y: 0, z: 0, color: 0x86909a },
          { kind: "box", w: 0.06, h: 0.09, d: 0.08, x: 0, y: 0.26, z: 0, color: 0x6e7782 }
        ]),

        // Flanged Round Galvanized HVAC Diffuser Collar Drop + Flared Cone + Recessed Damper
        ductDiffuser: buildMergedColoredGeo([
          { kind: "cyl", rt: 0.15, rb: 0.15, h: 0.22, seg: 14, x: 0, y: -0.10, z: 0, color: 0x9aa4ae },
          { kind: "cyl", rt: 0.18, rb: 0.24, h: 0.08, seg: 16, x: 0, y: -0.24, z: 0, color: 0xb2bcc6 },
          { kind: "cyl", rt: 0.15, rb: 0.19, h: 0.03, seg: 14, x: 0, y: -0.27, z: 0, color: 0x363d46 }
        ]),

        // Authentic Slatted Wooden Shipping Pallet (1.20m x 0.145m x 1.00m with 7 separated deckboards & visible slat gaps!)
        slatPallet: (function () {
          const parts = [];
          // 7 Top deckboards with genuine 3.6cm open air gaps between every slat
          for (let s = 0; s < 7; s++) {
            const sz = -0.44 + s * (0.88 / 6);
            parts.push({ kind: "box", w: 1.20, h: 0.022, d: 0.108, x: 0, y: 0.134, z: sz, color: 0xffffff });
          }
          // 3 Transverse stringer support boards under top slats
          for (let b = -1; b <= 1; b++) {
            parts.push({ kind: "box", w: 0.11, h: 0.022, d: 0.98, x: b * 0.51, y: 0.112, z: 0, color: 0xeeeeee });
          }
          // 9 Heavy chamfered corner/center spacer blocks
          for (let bx = -1; bx <= 1; bx++) {
            for (let bz = -1; bz <= 1; bz++) {
              parts.push({ kind: "box", w: 0.13, h: 0.078, d: 0.11, x: bx * 0.51, y: 0.062, z: bz * 0.42, color: 0xdcdcdc });
            }
          }
          // 3 Bottom runner deckboards
          for (let bz = -1; bz <= 1; bz++) {
            parts.push({ kind: "box", w: 1.20, h: 0.022, d: 0.115, x: 0, y: 0.011, z: bz * 0.42, color: 0xe6e6e6 });
          }
          return buildMergedColoredGeo(parts, false);
        })(),

        // Detailed Open-Top Welded Steel Wire-Mesh Gaylord Parts Bin (1.06m x 0.84m x 0.84m, real 3D wire grid!)
        wireGaylordBin: (function () {
          const w = 1.06;
          const h = 0.78;
          const d = 0.84;
          const parts = [];
          // Forklift base skids & corner stacking feet
          for (let sx = -1; sx <= 1; sx += 2) {
            for (let sz = -1; sz <= 1; sz += 2) {
              parts.push({ kind: "box", w: 0.075, h: 0.10, d: 0.075, x: sx * (w * 0.5), y: 0.05, z: sz * (d * 0.5), color: 0x7e8892 });
              parts.push({ kind: "box", w: 0.042, h: h, d: 0.042, x: sx * (w * 0.5), y: 0.08 + h * 0.5, z: sz * (d * 0.5), color: 0x909aa4 });
            }
          }
          // Steel floor pan + forklift stirrup runners
          parts.push({ kind: "box", w: w, h: 0.032, d: d, x: 0, y: 0.115, z: 0, color: 0x6e7882 });
          for (let sz = -1; sz <= 1; sz += 2) {
            parts.push({ kind: "box", w: w, h: 0.034, d: 0.038, x: 0, y: 0.115, z: sz * (d * 0.5), color: 0x909aa4 });
            parts.push({ kind: "box", w: w, h: 0.034, d: 0.038, x: 0, y: 0.08 + h, z: sz * (d * 0.5), color: 0x909aa4 });
          }
          for (let sx = -1; sx <= 1; sx += 2) {
            parts.push({ kind: "box", w: 0.038, h: 0.034, d: d, x: sx * (w * 0.5), y: 0.115, z: 0, color: 0x909aa4 });
            parts.push({ kind: "box", w: 0.038, h: 0.034, d: d, x: sx * (w * 0.5), y: 0.08 + h, z: 0, color: 0x909aa4 });
          }
          // Dense 3D welded galvanized wire-mesh grid bars on all 4 sides (light passes cleanly onto manifolds inside!)
          const hYs = [0.22, 0.34, 0.46, 0.58, 0.70, 0.80];
          for (let i = 0; i < hYs.length; i++) {
            for (let sz = -1; sz <= 1; sz += 2) {
              parts.push({ kind: "box", w: w - 0.04, h: 0.009, d: 0.009, x: 0, y: hYs[i], z: sz * (d * 0.5), color: 0xa0aab4 });
            }
            for (let sx = -1; sx <= 1; sx += 2) {
              parts.push({ kind: "box", w: 0.009, h: 0.009, d: d - 0.04, x: sx * (w * 0.5), y: hYs[i], z: 0, color: 0xa0aab4 });
            }
          }
          const vXs = [-0.40, -0.24, -0.08, 0.08, 0.24, 0.40];
          for (let i = 0; i < vXs.length; i++) {
            for (let sz = -1; sz <= 1; sz += 2) {
              parts.push({ kind: "box", w: 0.009, h: h - 0.04, d: 0.009, x: vXs[i], y: 0.08 + h * 0.5, z: sz * (d * 0.5), color: 0xa0aab4 });
            }
          }
          const vZs = [-0.28, -0.14, 0.0, 0.14, 0.28];
          for (let i = 0; i < vZs.length; i++) {
            for (let sx = -1; sx <= 1; sx += 2) {
              parts.push({ kind: "box", w: 0.009, h: h - 0.04, d: 0.009, x: sx * (w * 0.5), y: 0.08 + h * 0.5, z: vZs[i], color: 0xa0aab4 });
            }
          }
          // Front inventory lot placard holder backing plate
          parts.push({ kind: "box", w: 0.26, h: 0.16, d: 0.014, x: 0.22, y: 0.62, z: d * 0.5 + 0.008, color: 0xd8d2c4 });
          return buildMergedColoredGeo(parts, false);
        })(),

        // Crisp Lightweight Machined 6061-T6 Aluminum Manifold for Wire-Mesh Bin Piles (~76 tris each -> blazing 60 FPS & fast PT BVH!)
        binManifold: buildMergedColoredGeo([
          { kind: "box", w: 0.22, h: 0.068, d: 0.148, x: 0, y: 0.034, z: 0, color: 0xdce2e9 },
          { kind: "box", w: 0.16, h: 0.018, d: 0.102, x: 0, y: 0.077, z: 0, color: 0xe8edf4 },
          { kind: "cyl", rt: 0.016, rb: 0.016, h: 0.154, seg: 6, rx: Math.PI * 0.5, x: -0.068, y: 0.034, z: 0, color: 0x2a3038 },
          { kind: "cyl", rt: 0.016, rb: 0.016, h: 0.154, seg: 6, rx: Math.PI * 0.5, x:  0.000, y: 0.034, z: 0, color: 0x2a3038 },
          { kind: "cyl", rt: 0.016, rb: 0.016, h: 0.154, seg: 6, rx: Math.PI * 0.5, x:  0.068, y: 0.034, z: 0, color: 0x2a3038 },
          { kind: "cyl", rt: 0.012, rb: 0.012, h: 0.014, seg: 6, x: 0.048, y: 0.092, z: 0.02, color: 0xd4a438 }
        ]),

        // Fallback Galvanized Steel C-Channel Roller Conveyor Chassis (used only before factory_machines.glb loads)
        convFrame: buildMergedColoredGeo([
          { kind: "box", w: 1.00, h: 0.105, d: 0.036, x: 0, y: 0.855, z: -0.425, color: 0x767f88 },
          { kind: "box", w: 1.00, h: 0.105, d: 0.036, x: 0, y: 0.855, z:  0.425, color: 0x767f88 },
          { kind: "box", w: 0.055, h: 0.76, d: 0.055, x: -0.38, y: 0.38, z: -0.40, color: 0x677079 },
          { kind: "box", w: 0.055, h: 0.76, d: 0.055, x: -0.38, y: 0.38, z:  0.40, color: 0x677079 },
          { kind: "box", w: 0.055, h: 0.76, d: 0.055, x:  0.38, y: 0.38, z: -0.40, color: 0x677079 },
          { kind: "box", w: 0.055, h: 0.76, d: 0.055, x:  0.38, y: 0.38, z:  0.40, color: 0x677079 },
          { kind: "box", w: 0.042, h: 0.044, d: 0.80, x: -0.38, y: 0.24, z: 0, color: 0x5c646d },
          { kind: "box", w: 0.042, h: 0.044, d: 0.80, x:  0.38, y: 0.24, z: 0, color: 0x5c646d },
          { kind: "cyl", rt: 0.032, rb: 0.032, h: 0.78, seg: 10, rx: Math.PI / 2, x: -0.36, y: 0.855, z: 0, color: 0xaab3bc },
          { kind: "cyl", rt: 0.032, rb: 0.032, h: 0.78, seg: 10, rx: Math.PI / 2, x: -0.12, y: 0.855, z: 0, color: 0xaab3bc },
          { kind: "cyl", rt: 0.032, rb: 0.032, h: 0.78, seg: 10, rx: Math.PI / 2, x:  0.12, y: 0.855, z: 0, color: 0xaab3bc },
          { kind: "cyl", rt: 0.032, rb: 0.032, h: 0.78, seg: 10, rx: Math.PI / 2, x:  0.36, y: 0.855, z: 0, color: 0xaab3bc }
        ]),
        convBelt: trackGeo(new THREE.BoxGeometry(0.98, 0.02, 0.74)),

        // Machined Aluminum 3-Spindle Servo Nutrunner End-Effector Wrist (1 draw call per robot!)
        nutrunnerWrist: buildMergedColoredGeo([
          // Circular wrist mounting flange
          { kind: "cyl", rt: 0.072, rb: 0.072, h: 0.04, seg: 12, x: 0, y: 0.02, z: 0, color: 0xd0dae6 },
          // Dark servo gearbox housing
          { kind: "cyl", rt: 0.062, rb: 0.066, h: 0.08, seg: 12, x: 0, y: -0.04, z: 0, color: 0x242c36 },
          // 3 Synchronized Servo Nutrunner Spindles in triangular cluster
          { kind: "cyl", rt: 0.018, rb: 0.014, h: 0.14, seg: 10, x: 0.036, y: -0.14, z: 0.022, color: 0xe6eef7 },
          { kind: "cyl", rt: 0.018, rb: 0.014, h: 0.14, seg: 10, x: -0.036, y: -0.14, z: 0.022, color: 0xe6eef7 },
          { kind: "cyl", rt: 0.018, rb: 0.014, h: 0.14, seg: 10, x: 0, y: -0.14, z: -0.042, color: 0xe6eef7 },
          // Brass torque socket tips
          { kind: "cyl", rt: 0.013, rb: 0.013, h: 0.03, seg: 8, x: 0.036, y: -0.22, z: 0.022, color: 0xe8b54c },
          { kind: "cyl", rt: 0.013, rb: 0.013, h: 0.03, seg: 8, x: -0.036, y: -0.22, z: 0.022, color: 0xe8b54c },
          { kind: "cyl", rt: 0.013, rb: 0.013, h: 0.03, seg: 8, x: 0, y: -0.22, z: -0.042, color: 0xe8b54c }
        ]),

        // Detailed CNC Vertical Spindle Head + BT40 Toolholder + Endmill
        cncSpindleHead: buildMergedColoredGeo([
          { kind: "cyl", rt: 0.075, rb: 0.070, h: 0.18, seg: 12, x: 0, y: 0.10, z: 0, color: 0x28313c },
          { kind: "cyl", rt: 0.056, rb: 0.044, h: 0.06, seg: 12, x: 0, y: -0.02, z: 0, color: 0xdbe4ef },
          { kind: "cyl", rt: 0.032, rb: 0.024, h: 0.09, seg: 10, x: 0, y: -0.09, z: 0, color: 0xeef5fc },
          { kind: "cyl", rt: 0.014, rb: 0.014, h: 0.11, seg: 8, x: 0, y: -0.18, z: 0, color: 0xe5b14c }
        ]),

        flowArrow: buildMergedColoredGeo([
          { kind: "box", w: 0.28, h: 0.025, d: 0.08, x: -0.06, y: 0, z: 0, color: 0xf7c774 },
          { kind: "box", w: 0.16, h: 0.025, d: 0.07, x: 0.12, y: 0, z: -0.06, ry: -0.65, color: 0xf7c774 },
          { kind: "box", w: 0.16, h: 0.025, d: 0.07, x: 0.12, y: 0, z: 0.06, ry: 0.65, color: 0xf7c774 }
        ]),

        // Helper for True 3D Recessed Counterbored 6061-T6 Billet Aluminum CNC Manifolds (chamfered 1.2mm top edges, M6 bolt bosses & threaded brass sensor port!)
        partStage0: buildMergedColoredGeo([
          // Stage 0: Raw saw-cut 6061-T6 aluminum billet block with clean 1.5mm chamfered top edge
          { kind: "chamfer_box", w: 0.200, h: 0.074, d: 0.140, chamfer: 0.0022, x: 0, y: 0.037, z: 0, color: 0xcfd5dd, topColor: 0xe2e7ee, chamferColor: 0xf4f7fb },
          { kind: "box", w: 0.202, h: 0.005, d: 0.010, x: 0, y: 0.036, z: 0, color: 0x868c94 }
        ]),
        partStage1: buildMergedColoredGeo([
          // Stage 1: True 3D recessed counterbored 6061-T6 billet aluminum manifold (pure neutral silver #d8dde4, chamfered 1.2mm top edges, M6 bolt bosses & brass sensor port!)
          { kind: "box", w: 0.212, h: 0.056, d: 0.104, x: 0, y: 0.031, z: 0, color: 0xd8dde4 },
          { kind: "box", w: 0.008, h: 0.062, d: 0.150, x: -0.110, y: 0.031, z: 0, color: 0xd8dde4 },
          { kind: "box", w: 0.008, h: 0.062, d: 0.150, x:  0.110, y: 0.031, z: 0, color: 0xd8dde4 },
          { kind: "box", w: 0.220, h: 0.006, d: 0.148, x: 0, y: 0.003, z: 0, color: 0xccd2da },
          // Chamfered 1.2mm machined upper deck catching crisp overhead specular edge glints
          { kind: "chamfer_box", w: 0.222, h: 0.015, d: 0.150, chamfer: 0.0028, x: 0, y: 0.0685, z: 0, color: 0xd8dde4, topColor: 0xe6ebf2, chamferColor: 0xeaf0f6 },
          // 3 True 3D recessed 12-sided counterbore fluid pockets along +Z flank (x = -0.076, 0, +0.076)
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, x: -0.076, y: 0.031, z:  0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, x:  0.000, y: 0.031, z:  0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, x:  0.076, y: 0.031, z:  0.076, color: 0xd8dde4 },
          // 3 True 3D recessed 12-sided counterbore fluid pockets along -Z flank
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, ry: Math.PI, x: -0.076, y: 0.031, z: -0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, ry: Math.PI, x:  0.000, y: 0.031, z: -0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, ry: Math.PI, x:  0.076, y: 0.031, z: -0.076, color: 0xd8dde4 },
          // Chamfered CNC-milled center plateau + 2 true 3D top counterbored fluid bosses + 4 recessed M6 corner bolt bosses!
          { kind: "chamfer_box", w: 0.162, h: 0.015, d: 0.104, chamfer: 0.0024, x: 0, y: 0.0835, z: 0, color: 0xdce1e8, topColor: 0xe8edf4, chamferColor: 0xecf1f7 },
          { kind: "counterbore", bw: 0.062, bh: 0.084, rOut: 0.017, rIn: 0.011, chamferDepth: 0.003, boreDepth: 0.013, seg: 12, rx: -Math.PI / 2, x: -0.044, y: 0.0915, z: 0, color: 0xe6ebf2 },
          { kind: "counterbore", bw: 0.062, bh: 0.084, rOut: 0.017, rIn: 0.011, chamferDepth: 0.003, boreDepth: 0.013, seg: 12, rx: -Math.PI / 2, x:  0.044, y: 0.0915, z: 0, color: 0xe6ebf2 },
          // 4 Recessed counterbored M6 corner bolt bosses on top deck flange
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x: -0.092, y: 0.0772, z: -0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x: -0.092, y: 0.0774, z: -0.052, color: 0x181c22 },
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x:  0.092, y: 0.0772, z: -0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x:  0.092, y: 0.0774, z: -0.052, color: 0x181c22 },
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x: -0.092, y: 0.0772, z:  0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x: -0.092, y: 0.0774, z:  0.052, color: 0x181c22 },
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x:  0.092, y: 0.0772, z:  0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x:  0.092, y: 0.0774, z:  0.052, color: 0x181c22 },
          // Threaded brass sensor port detail (hex brass fitting + threaded collar + dark sensor core on +X end face & top bridge)
          { kind: "cyl", rt: 0.013, rb: 0.013, h: 0.010, seg: 6, rx: Math.PI / 2, ry: Math.PI / 2, x: 0.118, y: 0.032, z: 0, color: 0xd4a438 },
          { kind: "cyl", rt: 0.009, rb: 0.009, h: 0.008, seg: 10, rx: Math.PI / 2, ry: Math.PI / 2, x: 0.125, y: 0.032, z: 0, color: 0xb08024 },
          { kind: "cyl", rt: 0.009, rb: 0.009, h: 0.009, seg: 6, x: 0, y: 0.095, z: 0.032, color: 0xd4a438 },
          { kind: "cyl", rt: 0.005, rb: 0.005, h: 0.005, seg: 8, x: 0, y: 0.100, z: 0.032, color: 0x22262e }
        ]),
        partStage2: buildMergedColoredGeo([
          // Stage 2: Washed & deburred gleaming 6061 billet manifold (pure neutral silver #d8dde4, chamfered 1.2mm edges, recessed M6 bolt bosses & brass sensor port!)
          { kind: "box", w: 0.212, h: 0.056, d: 0.104, x: 0, y: 0.031, z: 0, color: 0xd8dde4 },
          { kind: "box", w: 0.008, h: 0.062, d: 0.150, x: -0.110, y: 0.031, z: 0, color: 0xd8dde4 },
          { kind: "box", w: 0.008, h: 0.062, d: 0.150, x:  0.110, y: 0.031, z: 0, color: 0xd8dde4 },
          { kind: "box", w: 0.220, h: 0.006, d: 0.148, x: 0, y: 0.003, z: 0, color: 0xccd2da },
          { kind: "chamfer_box", w: 0.222, h: 0.015, d: 0.150, chamfer: 0.0028, x: 0, y: 0.0685, z: 0, color: 0xd8dde4, topColor: 0xe6ebf2, chamferColor: 0xeaf0f6 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, x: -0.076, y: 0.031, z:  0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, x:  0.000, y: 0.031, z:  0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, x:  0.076, y: 0.031, z:  0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, ry: Math.PI, x: -0.076, y: 0.031, z: -0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, ry: Math.PI, x:  0.000, y: 0.031, z: -0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, ry: Math.PI, x:  0.076, y: 0.031, z: -0.076, color: 0xd8dde4 },
          { kind: "chamfer_box", w: 0.168, h: 0.014, d: 0.094, chamfer: 0.0022, x: 0, y: 0.083, z: 0, color: 0x454a52, topColor: 0x525862, chamferColor: 0x9aa2ae },
          { kind: "cyl", rt: 0.012, rb: 0.014, h: 0.018, seg: 12, x: -0.048, y: 0.098, z: 0, color: 0xc8ced6 },
          { kind: "cyl", rt: 0.012, rb: 0.014, h: 0.018, seg: 12, x:  0.048, y: 0.098, z: 0, color: 0xc8ced6 },
          // 4 Recessed counterbored M6 corner bolt bosses on top deck flange
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x: -0.092, y: 0.0772, z: -0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x: -0.092, y: 0.0774, z: -0.052, color: 0x181c22 },
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x:  0.092, y: 0.0772, z: -0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x:  0.092, y: 0.0774, z: -0.052, color: 0x181c22 },
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x: -0.092, y: 0.0772, z:  0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x: -0.092, y: 0.0774, z:  0.052, color: 0x181c22 },
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x:  0.092, y: 0.0772, z:  0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x:  0.092, y: 0.0774, z:  0.052, color: 0x181c22 },
          // Threaded brass pressure-sensor port gland on top manifold deck & +X end port
          { kind: "cyl", rt: 0.010, rb: 0.010, h: 0.011, seg: 6, x: 0, y: 0.095, z: 0.024, color: 0xd4a438 },
          { kind: "cyl", rt: 0.006, rb: 0.006, h: 0.006, seg: 8, x: 0, y: 0.102, z: 0.024, color: 0x22262e },
          { kind: "cyl", rt: 0.013, rb: 0.013, h: 0.010, seg: 6, rx: Math.PI / 2, ry: Math.PI / 2, x: 0.118, y: 0.032, z: 0, color: 0xd4a438 }
        ]),
        // Visual R&D Product Evolution Stage 3 Geometries (True 3D Counterbored Billet Aluminum Gen 1 -> Gen 2 -> Gen 3!)
        partStage3Gen1: buildMergedColoredGeo([
          { kind: "box", w: 0.212, h: 0.056, d: 0.104, x: 0, y: 0.031, z: 0, color: 0xd8dde4 },
          { kind: "box", w: 0.008, h: 0.062, d: 0.150, x: -0.110, y: 0.031, z: 0, color: 0xd8dde4 },
          { kind: "box", w: 0.008, h: 0.062, d: 0.150, x:  0.110, y: 0.031, z: 0, color: 0xd8dde4 },
          { kind: "box", w: 0.220, h: 0.006, d: 0.148, x: 0, y: 0.003, z: 0, color: 0xccd2da },
          { kind: "chamfer_box", w: 0.222, h: 0.015, d: 0.150, chamfer: 0.0028, x: 0, y: 0.0685, z: 0, color: 0xd8dde4, topColor: 0xe6ebf2, chamferColor: 0xeaf0f6 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, x: -0.076, y: 0.031, z:  0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.017, rIn: 0.012, chamferDepth: 0.003, boreDepth: 0.018, seg: 12, x:  0.000, y: 0.031, z:  0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, x:  0.076, y: 0.031, z:  0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, ry: Math.PI, x: -0.076, y: 0.031, z: -0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.017, rIn: 0.012, chamferDepth: 0.003, boreDepth: 0.018, seg: 12, ry: Math.PI, x:  0.000, y: 0.031, z: -0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, ry: Math.PI, x:  0.076, y: 0.031, z: -0.076, color: 0xd8dde4 },
          { kind: "chamfer_box", w: 0.160, h: 0.014, d: 0.104, chamfer: 0.0022, x: 0, y: 0.083, z: 0, color: 0xdce1e8, topColor: 0xe8edf4, chamferColor: 0xecf1f7 },
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x: -0.092, y: 0.0772, z: -0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x: -0.092, y: 0.0774, z: -0.052, color: 0x181c22 },
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x:  0.092, y: 0.0772, z: -0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x:  0.092, y: 0.0774, z: -0.052, color: 0x181c22 },
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x: -0.092, y: 0.0772, z:  0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x: -0.092, y: 0.0774, z:  0.052, color: 0x181c22 },
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x:  0.092, y: 0.0772, z:  0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x:  0.092, y: 0.0774, z:  0.052, color: 0x181c22 },
          { kind: "cyl", rt: 0.022, rb: 0.024, h: 0.020, seg: 12, x: 0, y: 0.096, z: 0, color: 0x454a52 },
          { kind: "cyl", rt: 0.013, rb: 0.014, h: 0.016, seg: 12, x: 0, y: 0.110, z: 0, color: 0xc2c8d0 },
          // Threaded brass thermal sensor port on manifold deck
          { kind: "cyl", rt: 0.010, rb: 0.010, h: 0.011, seg: 6, x: 0.054, y: 0.095, z: 0.026, color: 0xd4a438 },
          { kind: "cyl", rt: 0.006, rb: 0.006, h: 0.005, seg: 8, x: 0.054, y: 0.102, z: 0.026, color: 0x22262e }
        ]),
        partStage3Gen2: buildMergedColoredGeo([
          { kind: "box", w: 0.212, h: 0.056, d: 0.104, x: 0, y: 0.031, z: 0, color: 0xd8dde4 },
          { kind: "box", w: 0.008, h: 0.062, d: 0.150, x: -0.110, y: 0.031, z: 0, color: 0xd8dde4 },
          { kind: "box", w: 0.008, h: 0.062, d: 0.150, x:  0.110, y: 0.031, z: 0, color: 0xd8dde4 },
          { kind: "box", w: 0.220, h: 0.006, d: 0.148, x: 0, y: 0.003, z: 0, color: 0xccd2da },
          { kind: "chamfer_box", w: 0.222, h: 0.015, d: 0.150, chamfer: 0.0028, x: 0, y: 0.0685, z: 0, color: 0xd8dde4, topColor: 0xe6ebf2, chamferColor: 0xeaf0f6 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, x: -0.076, y: 0.031, z:  0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, x:  0.000, y: 0.031, z:  0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, x:  0.076, y: 0.031, z:  0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, ry: Math.PI, x: -0.076, y: 0.031, z: -0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, ry: Math.PI, x:  0.000, y: 0.031, z: -0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, ry: Math.PI, x:  0.076, y: 0.031, z: -0.076, color: 0xd8dde4 },
          { kind: "chamfer_box", w: 0.168, h: 0.014, d: 0.092, chamfer: 0.0022, x: 0, y: 0.083, z: 0, color: 0x42474e, topColor: 0x505660, chamferColor: 0x9aa2ae },
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x: -0.092, y: 0.0772, z: -0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x: -0.092, y: 0.0774, z: -0.052, color: 0x181c22 },
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x:  0.092, y: 0.0772, z: -0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x:  0.092, y: 0.0774, z: -0.052, color: 0x181c22 },
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x: -0.092, y: 0.0772, z:  0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x: -0.092, y: 0.0774, z:  0.052, color: 0x181c22 },
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x:  0.092, y: 0.0772, z:  0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x:  0.092, y: 0.0774, z:  0.052, color: 0x181c22 },
          { kind: "cyl", rt: 0.013, rb: 0.014, h: 0.018, seg: 12, x: -0.048, y: 0.098, z: 0, color: 0xc2c8d0 },
          { kind: "cyl", rt: 0.013, rb: 0.014, h: 0.018, seg: 12, x:  0.048, y: 0.098, z: 0, color: 0xc2c8d0 },
          { kind: "cyl", rt: 0.010, rb: 0.010, h: 0.011, seg: 6, x: 0, y: 0.095, z: 0.026, color: 0xd4a438 }
        ]),
        // Gen 3: EV Smart Manifold - True 3D Counterbored 6061 Billet + Chamfered Top + Titanium Sensor Bridge + Copper HV Busbar + Brass Sensor Port!
        partStage3Gen3: buildMergedColoredGeo([
          { kind: "box", w: 0.212, h: 0.056, d: 0.104, x: 0, y: 0.031, z: 0, color: 0xd8dde4 },
          { kind: "box", w: 0.008, h: 0.062, d: 0.150, x: -0.110, y: 0.031, z: 0, color: 0xd8dde4 },
          { kind: "box", w: 0.008, h: 0.062, d: 0.150, x:  0.110, y: 0.031, z: 0, color: 0xd8dde4 },
          { kind: "box", w: 0.220, h: 0.006, d: 0.148, x: 0, y: 0.003, z: 0, color: 0xccd2da },
          { kind: "chamfer_box", w: 0.222, h: 0.015, d: 0.150, chamfer: 0.0028, x: 0, y: 0.0685, z: 0, color: 0xd8dde4, topColor: 0xe6ebf2, chamferColor: 0xeaf0f6 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, x: -0.076, y: 0.031, z:  0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, x:  0.000, y: 0.031, z:  0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, x:  0.076, y: 0.031, z:  0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, ry: Math.PI, x: -0.076, y: 0.031, z: -0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, ry: Math.PI, x:  0.000, y: 0.031, z: -0.076, color: 0xd8dde4 },
          { kind: "counterbore", bw: 0.076, bh: 0.062, rOut: 0.021, rIn: 0.015, chamferDepth: 0.004, boreDepth: 0.020, seg: 12, ry: Math.PI, x:  0.076, y: 0.031, z: -0.076, color: 0xd8dde4 },
          { kind: "chamfer_box", w: 0.180, h: 0.015, d: 0.094, chamfer: 0.0022, x: 0, y: 0.0835, z: 0, color: 0x42474e, topColor: 0x505660, chamferColor: 0x9aa2ae },
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x: -0.092, y: 0.0772, z: -0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x: -0.092, y: 0.0774, z: -0.052, color: 0x181c22 },
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x:  0.092, y: 0.0772, z: -0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x:  0.092, y: 0.0774, z: -0.052, color: 0x181c22 },
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x: -0.092, y: 0.0772, z:  0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x: -0.092, y: 0.0774, z:  0.052, color: 0x181c22 },
          { kind: "cyl", rt: 0.0085, rb: 0.0095, h: 0.003, seg: 6, x:  0.092, y: 0.0772, z:  0.052, color: 0xeaf0f6 },
          { kind: "cyl", rt: 0.0048, rb: 0.0048, h: 0.0034, seg: 6, x:  0.092, y: 0.0774, z:  0.052, color: 0x181c22 },
          { kind: "box", w: 0.168, h: 0.011, d: 0.022, x: 0, y: 0.097, z: -0.028, color: 0xb8622a },
          { kind: "cyl", rt: 0.012, rb: 0.013, h: 0.017, seg: 12, x: -0.056, y: 0.099, z: 0.022, color: 0xc2c8d0 },
          { kind: "cyl", rt: 0.012, rb: 0.013, h: 0.017, seg: 12, x:  0.056, y: 0.099, z: 0.022, color: 0xc2c8d0 },
          { kind: "cyl", rt: 0.010, rb: 0.010, h: 0.011, seg: 6, x: 0, y: 0.095, z: 0.028, color: 0xd4a438 }
        ]),
        // Realistic tiny 8mm diagnostic status diode on Gen 3 EV Smart Manifold (zero neon cube!)
        partStage3Gen3Led: buildMergedColoredGeo([
          { kind: "box", w: 0.010, h: 0.006, d: 0.010, x: 0, y: 0.108, z: 0.018, color: 0x4ad692 }
        ]),

        // Sleek Low-Profile Yellow-and-Charcoal Industrial AMR/AGV Pallet-Tug Chassis (local +X forward)
        agvBody: buildMergedColoredGeo([
          // Heavy matte charcoal lower bumper chassis skirt
          { kind: "box", w: 1.16, h: 0.13, d: 0.78, x: 0, y: 0.115, z: 0, color: 0x161b22 },
          // Safety-yellow powder-coated side cowlings + sloped front/rear fenders
          { kind: "box", w: 1.06, h: 0.16, d: 0.74, x: 0, y: 0.23, z: 0, color: 0xeca81e },
          { kind: "box", w: 1.14, h: 0.08, d: 0.68, x: 0, y: 0.21, z: 0, color: 0xd99212 },
          // Recessed dark LiDAR sensor visor bands (front & rear)
          { kind: "box", w: 0.06, h: 0.09, d: 0.56, x: 0.56, y: 0.19, z: 0, color: 0x0b0f15 },
          { kind: "box", w: 0.06, h: 0.09, d: 0.56, x: -0.56, y: 0.19, z: 0, color: 0x0b0f15 },
          // Brushed steel hydraulic pallet lift deck + yellow alignment corner stops
          { kind: "box", w: 0.94, h: 0.05, d: 0.68, x: 0.04, y: 0.335, z: 0, color: 0x2b3440 },
          { kind: "box", w: 0.08, h: 0.06, d: 0.08, x: 0.45, y: 0.37, z: -0.30, color: 0xf0b128 },
          { kind: "box", w: 0.08, h: 0.06, d: 0.08, x: 0.45, y: 0.37, z: 0.30, color: 0xf0b128 },
          { kind: "box", w: 0.08, h: 0.06, d: 0.08, x: -0.38, y: 0.37, z: -0.30, color: 0xf0b128 },
          { kind: "box", w: 0.08, h: 0.06, d: 0.08, x: -0.38, y: 0.37, z: 0.30, color: 0xf0b128 },
          // Rear beacon mast stanchion standing clear behind cargo pallet
          { kind: "box", w: 0.08, h: 0.52, d: 0.08, x: -0.50, y: 0.54, z: 0, color: 0x232b36 },
          { kind: "box", w: 0.12, h: 0.04, d: 0.12, x: -0.50, y: 0.80, z: 0, color: 0x161b22 }
        ]),

        // Rubber Industrial Caster Wheel + Brushed Steel Hubcap (axle along local Z)
        agvWheel: buildMergedColoredGeo([
          { kind: "cyl", rt: 0.095, rb: 0.095, h: 0.075, seg: 14, rx: Math.PI / 2, x: 0, y: 0, z: 0, color: 0x181c22 },
          { kind: "cyl", rt: 0.054, rb: 0.054, h: 0.082, seg: 12, rx: Math.PI / 2, x: 0, y: 0, z: 0, color: 0xb9c5d4 },
          { kind: "box", w: 0.095, h: 0.018, d: 0.088, x: 0, y: 0, z: 0, color: 0x3b4654 }
        ]),

        // Inbound Aluminum Billet Crate Payload (wooden skid + steel straps + 6 gleaming 6061-T6 aluminum billets)
        agvBilletCrate: buildMergedColoredGeo([
          { kind: "box", w: 0.82, h: 0.08, d: 0.62, x: 0.04, y: 0.04, z: 0, color: 0x7c5a38 },
          { kind: "box", w: 0.84, h: 0.04, d: 0.06, x: 0.04, y: 0.24, z: -0.30, color: 0x26303c },
          { kind: "box", w: 0.84, h: 0.04, d: 0.06, x: 0.04, y: 0.24, z: 0.30, color: 0x26303c },
          { kind: "box", w: 0.05, h: 0.34, d: 0.62, x: -0.36, y: 0.21, z: 0, color: 0x26303c },
          { kind: "box", w: 0.05, h: 0.34, d: 0.62, x: 0.44, y: 0.21, z: 0, color: 0x26303c },
          // Lower row of 3 gleaming 6061-T6 billet ingots
          { kind: "box", w: 0.72, h: 0.13, d: 0.16, x: 0.04, y: 0.15, z: -0.19, color: 0xd8e2ec },
          { kind: "box", w: 0.72, h: 0.13, d: 0.16, x: 0.04, y: 0.15, z: 0.00, color: 0xe6eef6 },
          { kind: "box", w: 0.72, h: 0.13, d: 0.16, x: 0.04, y: 0.15, z: 0.19, color: 0xd8e2ec },
          // Upper row of 3 stacked billet ingots
          { kind: "box", w: 0.72, h: 0.13, d: 0.16, x: 0.04, y: 0.30, z: -0.19, color: 0xeaf2fa },
          { kind: "box", w: 0.72, h: 0.13, d: 0.16, x: 0.04, y: 0.30, z: 0.00, color: 0xd0dce8 },
          { kind: "box", w: 0.72, h: 0.13, d: 0.16, x: 0.04, y: 0.30, z: 0.19, color: 0xeaf2fa }
        ]),

        // Wooden EUR Shipping Pallet Base for Outbound Meridian Auto Cartons
        agvPalletBase: buildMergedColoredGeo([
          { kind: "box", w: 0.84, h: 0.035, d: 0.64, x: 0.04, y: 0.092, z: 0, color: 0x916b43 },
          { kind: "box", w: 0.12, h: 0.075, d: 0.62, x: -0.32, y: 0.038, z: 0, color: 0x765532 },
          { kind: "box", w: 0.12, h: 0.075, d: 0.62, x: 0.04, y: 0.038, z: 0, color: 0x765532 },
          { kind: "box", w: 0.12, h: 0.075, d: 0.62, x: 0.40, y: 0.038, z: 0, color: 0x765532 }
        ]),

        // Freestanding Industrial Robotics QC / Supervisor SCADA Pedestal Console
        supervisorConsole: buildMergedColoredGeo([
          { kind: "box", w: 0.36, h: 0.04, d: 0.34, x: 0, y: 0.02, z: 0, color: 0x26303c },
          { kind: "box", w: 0.08, h: 1.04, d: 0.08, x: 0, y: 0.54, z: 0, color: 0x1e252f },
          { kind: "box", w: 0.42, h: 0.28, d: 0.12, x: 0, y: 1.12, z: 0.02, rx: -0.45, color: 0x2d3846 },
          { kind: "box", w: 0.44, h: 0.028, d: 0.05, x: 0, y: 1.01, z: 0.09, color: 0xe6a825 }
        ])
      };
      GEO.partStage3 = GEO.partStage3Gen1;
      const hmTileGeo = new THREE.PlaneGeometry(1.16, 1.16);
      hmTileGeo.rotateX(-Math.PI / 2);
      GEO.heatmapTile = trackGeo(hmTileGeo);
      const hmRingGeo = new THREE.RingGeometry(0.60, 0.80, 32);
      hmRingGeo.rotateX(-Math.PI / 2);
      GEO.heatmapRing = trackGeo(hmRingGeo);

      // Load real photographic 1024x1024 PBR WebP plates (epoxy concrete floor & weathered cinderblock dado)
      // Strictly tracked in ownedTexs with unmount safety guard so teardown guarantees exact +0/+0 WebGL leaks!
      if (THREE.TextureLoader) {
        const texLoader = new THREE.TextureLoader();
        let loadedPlates = 0;
        function loadPhotoPlate(url, isLinear, applyFn) {
          texLoader.load(url, function (tex) {
            if (!mounted || !MAT) {
              tex.dispose();
              return;
            }
            configureTextureFiltering(tex, 1, 1, isLinear);
            trackTex(tex);
            applyFn(tex);
            loadedPlates++;
            if (loadedPlates >= 5) photoPlatesLoaded = true;
          }, undefined, function () {});
        }
        loadPhotoPlate("assets/factory_floor_albedo.webp", false, function (tex) {
          // Composite subtle 14% photographic trowel variation into our high-res multi-layer matte/oily concrete albedo
          // without overwriting the physically calibrated matte concrete + oil-sheen + tire-scuff floor pipeline!
          if (MAT.floor.map && MAT.floor.map.image && MAT.floor.map.image.getContext && tex.image) {
            const fg = MAT.floor.map.image.getContext("2d");
            fg.save();
            fg.globalAlpha = 0.14;
            fg.drawImage(tex.image, 0, 0, MAT.floor.map.image.width, MAT.floor.map.image.height);
            fg.restore();
            MAT.floor.map.needsUpdate = true;
          }
        });
        loadPhotoPlate("assets/factory_floor_normal.webp", true, function () {
          // Preserve our crisp 1024x1024 aggregate + saw-cut normalMap in smooth trowel range (0.22)
          MAT.floor.normalScale.set(0.22, 0.22);
          MAT.floor.needsUpdate = true;
        });
        loadPhotoPlate("assets/factory_floor_rough.webp", true, function () {
          // Preserve our calibrated 0.14..0.88 matte-concrete + localized-oil roughnessMap (ZERO uniform glossy floor!)
        });
        loadPhotoPlate("assets/factory_dado_albedo.webp", false, function (tex) {
          MAT.dado.map = tex;
          MAT.dado.needsUpdate = true;
        });
        loadPhotoPlate("assets/factory_dado_normal.webp", true, function (tex) {
          MAT.dado.bumpMap = null;
          MAT.dado.normalMap = tex;
          MAT.dado.normalScale.set(0.68, 0.68);
          MAT.dado.needsUpdate = true;
        });
      }
    }

    // ===================== Build Industrial Detroit Tier-1 Plant Architecture =====================
    function buildEnvironment() {
      if (volConeInst) { volConeInst.dispose(); volConeInst = null; }
      if (dockConeInst) { dockConeInst.dispose(); dockConeInst = null; }
      if (envGroup) {
        scene.remove(envGroup);
      }
      clearEnvResources();
      envBatched = false;

      envGroup = new THREE.Group();
      const W = factoryState.width;
      const H = factoryState.height;
      const wallH = 6.6;

      // 1. Weathered 2K Epoxy-Concrete Floor Slab (exact 4m x 4m physical tile repeat -> 1.0m expansion seams!)
      const floorW = W + 4;
      const floorH = H + 4;
      const floorGeo = makeTiledPlaneGeo(floorW, floorH, 4.0, 4.0);
      const floorMesh = new THREE.Mesh(floorGeo, MAT.floor);
      floorMesh.rotation.x = -Math.PI / 2;
      floorMesh.position.set(W * 0.5, 0, H * 0.5);
      floorMesh.receiveShadow = true;
      envGroup.add(floorMesh);

      // 2. Safety-Yellow Pedestrian & AGV Plant Aisles (aligned with real open interior aisles!)
      const aisleW = W + 1.2;
      const allAisleRows = FSIM.findOpenAisleRows(factoryState);
      const openAisles = allAisleRows.filter(function (az) {
        return az > 1.0 && az < H - 1.0;
      });
      const paintedAisles = [];
      if (factoryState.stage >= 5 && openAisles.length >= 2) {
        // Paint every wide interior Mega-Line AGV aisle (e.g. z=9.16, z=18.16)
        for (let a = 0; a < openAisles.length; a++) {
          if (openAisles[a] > 2.5 && openAisles[a] < H - 1.5) paintedAisles.push(openAisles[a]);
        }
      }
      if (paintedAisles.length === 0) {
        paintedAisles.push(H * 0.5);
      }
      for (let a = 0; a < paintedAisles.length; a++) {
        const aisleGeo = makeTiledPlaneGeo(aisleW, 1.85, 3.6, 1.85);
        const aisleMesh = new THREE.Mesh(aisleGeo, MAT.aisleDecal);
        aisleMesh.rotation.x = -Math.PI / 2;
        aisleMesh.position.set(W * 0.5, 0.005, paintedAisles[a]);
        aisleMesh.receiveShadow = true;
        envGroup.add(aisleMesh);

        // Twin-wheel rubber forklift/AGV tire-scuff & dusty track overlay along every main transport aisle
        const tireGeo = makeTiledPlaneGeo(aisleW, 1.64, 5.2, 1.64);
        const tireMesh = new THREE.Mesh(tireGeo, MAT.aisleTireWear);
        tireMesh.rotation.x = -Math.PI / 2;
        tireMesh.position.set(W * 0.5, 0.006, paintedAisles[a]);
        tireMesh.receiveShadow = true;
        envGroup.add(tireMesh);
      }

      // Chipped & Scuffed Painted Safety-Yellow Perimeter Walkway Lines (concrete showing through worn wheel crossings!)
      const lineThick = 0.105;
      const borderConfigs = [
        { len: W + 0.5, x: W * 0.5, z: -0.15, rz: 0 },
        { len: W + 0.5, x: W * 0.5, z: H + 0.15, rz: 0 },
        { len: H + 0.5, x: -0.15,   z: H * 0.5, rz: Math.PI * 0.5 },
        { len: H + 0.5, x: W + 0.15, z: H * 0.5, rz: Math.PI * 0.5 }
      ];
      for (let i = 0; i < borderConfigs.length; i++) {
        const b = borderConfigs[i];
        const lineGeo = makeTiledPlaneGeo(b.len, lineThick, 3.2, lineThick);
        const m = new THREE.Mesh(lineGeo, MAT.yellowLine);
        m.rotation.set(-Math.PI / 2, 0, b.rz);
        m.position.set(b.x, 0.004, b.z);
        m.receiveShadow = true;
        envGroup.add(m);
      }

      // 3. Corrugated Insulated Steel Perimeter Walls + Board-Formed Concrete Lower Dado (exact meter UVs!)
      const dadoH = 1.38;
      const upperH = wallH - dadoH;
      const wallSpecs = [
        { len: W + 4, x: W * 0.5, z: -2.0, ry: 0 },               // North wall facing South (+Z)
        { len: W + 4, x: W * 0.5, z: H + 2.0, ry: Math.PI },      // South wall facing North (-Z)
        { len: H + 4, x: -2.0, z: H * 0.5, ry: Math.PI * 0.5 },   // West wall facing East (+X)
        { len: H + 4, x: W + 2.0, z: H * 0.5, ry: -Math.PI * 0.5 }// East wall facing West (-X)
      ];
      for (let i = 0; i < wallSpecs.length; i++) {
        const ws = wallSpecs[i];
        const upperGeo = makeTiledPlaneGeo(ws.len, upperH, 4.8, 4.8);
        const upperMesh = new THREE.Mesh(upperGeo, MAT.wall);
        upperMesh.position.set(ws.x, dadoH + upperH * 0.5, ws.z);
        upperMesh.rotation.y = ws.ry;
        upperMesh.receiveShadow = true;
        envGroup.add(upperMesh);

        const dadoGeo = makeTiledPlaneGeo(ws.len, dadoH, 2.2, dadoH);
        const dadoMesh = new THREE.Mesh(dadoGeo, MAT.dado);
        dadoMesh.position.set(ws.x, dadoH * 0.5, ws.z);
        dadoMesh.rotation.y = ws.ry;
        dadoMesh.receiveShadow = true;
        envGroup.add(dadoMesh);
      }

      // 4. Overhead Steel Cable Trays & Color-Coded Compressed-Air / Hydraulic Conduit Runs along North & South Walls
      for (let side = 0; side < 2; side++) {
        const wz = side === 0 ? -1.82 : H + 1.82;
        const dirIn = side === 0 ? 1 : -1;

        // Perforated galvanized overhead steel cable tray
        const tray = new THREE.Mesh(GEO.unitBox, MAT.conduitGalv);
        tray.scale.set(W + 3.2, 0.10, 0.24);
        tray.position.set(W * 0.5, 4.45, wz + dirIn * 0.08);
        envGroup.add(tray);

        // Safety-blue compressed air manifold pipe
        const airPipe = new THREE.Mesh(GEO.pipeCyl, MAT.conduitBlue);
        airPipe.rotation.z = Math.PI / 2;
        airPipe.scale.set(1.0, W + 3.2, 1.0);
        airPipe.position.set(W * 0.5, 4.02, wz + dirIn * 0.05);
        envGroup.add(airPipe);

        // Industrial amber hydraulic / coolant supply pipe
        const hydPipe = new THREE.Mesh(GEO.pipeCyl, MAT.conduitAmber);
        hydPipe.rotation.z = Math.PI / 2;
        hydPipe.scale.set(0.85, W + 3.2, 0.85);
        hydPipe.position.set(W * 0.5, 3.74, wz + dirIn * 0.05);
        envGroup.add(hydPipe);

        // Galvanized high-voltage electrical conduit
        const elecPipe = new THREE.Mesh(GEO.pipeCyl, MAT.conduitGalv);
        elecPipe.rotation.z = Math.PI / 2;
        elecPipe.scale.set(0.70, W + 3.2, 0.70);
        elecPipe.position.set(W * 0.5, 4.82, wz + dirIn * 0.05);
        envGroup.add(elecPipe);
      }

      // 5. Industrial Safety Signage Plaques Mounted on Walls (PPE REQUIRED, THERMOLOCK-82 LINE A, 6-AXIS ROBOT ZONE)
      const signMounts = [
        { mat: MAT.signLineA, x: W * 0.28, y: 2.35, z: -1.94, ry: 0, w: 2.1, h: 1.05 },
        { mat: MAT.signRobot, x: W * 0.60, y: 2.35, z: -1.94, ry: 0, w: 1.9, h: 0.95 },
        { mat: MAT.signPpe,   x: W * 0.32, y: 2.35, z: H + 1.94, ry: Math.PI, w: 1.9, h: 0.95 },
        { mat: MAT.signRobot, x: W * 0.66, y: 2.35, z: H + 1.94, ry: Math.PI, w: 1.9, h: 0.95 },
        { mat: MAT.signPpe,   x: W + 1.94, y: 5.26, z: H * 0.5, ry: -Math.PI * 0.5, w: 1.5, h: 0.76 }
      ];
      for (let i = 0; i < signMounts.length; i++) {
        const sm = signMounts[i];
        const plaque = new THREE.Mesh(GEO.unitPlane, sm.mat);
        plaque.scale.set(sm.w, sm.h, 1);
        plaque.position.set(sm.x, sm.y, sm.z);
        plaque.rotation.y = sm.ry;
        envGroup.add(plaque);
      }

      // Helper: build a tracked InstancedMesh batch cleanly (1 draw call + auto-expanded in 64-spp GPU Path Tracing + +0 leak teardown!)
      const instDummy = new THREE.Object3D();
      function addInstancedBatch(geo, mat, transforms, parentGrp, opts) {
        if (!geo || !mat || !transforms || transforms.length === 0) return null;
        const im = trackEnvInst(new THREE.InstancedMesh(geo, mat, transforms.length));
        if (opts && opts.name) im.name = opts.name;
        im.castShadow = !!(opts && opts.castShadow);
        im.receiveShadow = !!(opts && opts.receiveShadow);
        for (let i = 0; i < transforms.length; i++) {
          const t = transforms[i];
          instDummy.position.set(t.x || 0, t.y || 0, t.z || 0);
          instDummy.rotation.set(t.rx || 0, t.ry || 0, t.rz || 0);
          instDummy.scale.set(t.sx != null ? t.sx : 1, t.sy != null ? t.sy : 1, t.sz != null ? t.sz : 1);
          instDummy.updateMatrix();
          im.setMatrixAt(i, instDummy.matrix);
        }
        im.instanceMatrix.needsUpdate = true;
        (parentGrp || envGroup).add(im);
        return im;
      }

      // Helper: clone a shared Blender prop from factory_machines.glb cleanly (zero leaks, audited tight Contact-AO!)
      const placedCageCoords = [];
      function placeEnvProp(nodeName, x, y, z, ry, parentGrp, aoW, aoD, isRoundAo, aoOffX, aoOffZ) {
        const clone = cloneBlenderEquipment(nodeName);
        if (!clone) return null;
        clone.position.set(x, y, z);
        clone.rotation.set(0, ry || 0, 0);
        (parentGrp || envGroup).add(clone);
        if (nodeName === "prop_mesh_cage") {
          placedCageCoords.push({ x: x, y: y, z: z, ry: ry || 0, tiers: 2 });
        }
        if (aoW && aoD) {
          const rotY = ry || 0;
          const ox = aoOffX || 0;
          const oz = aoOffZ || 0;
          const cosR = Math.cos(rotY);
          const sinR = Math.sin(rotY);
          const ax = x + ox * cosR + oz * sinR;
          const az = z - ox * sinR + oz * cosR;
          const ao = new THREE.Mesh(GEO.unitPlane, isRoundAo ? MAT.contactAoRound : MAT.contactAoRect);
          ao.rotation.x = -Math.PI / 2;
          ao.rotation.z = rotY;
          ao.scale.set(aoW, aoD, 1);
          ao.position.set(ax, 0.008, az);
          (parentGrp || envGroup).add(ao);
        }
        return clone;
      }

      // 6. East Wall Galvanized Sectional Roll-Up Shipping Dock Doors + Grime-Rimmed Wired-Glass Windows + Levelers + OSHA Bumpers!
      const dockCount = H >= 18 ? 3 : 2;
      const dockPositions = [];
      const placedBollardZs = [];
      const dockMullionTransforms = [];
      const oshaGuardTransforms = [];
      const wallDripTransforms = [];
      const placardForkliftTransforms = [];
      const placardHvTransforms = [];
      const placardLotoTransforms = [];

      for (let d = 0; d < dockCount; d++) {
        const dz = ((d + 1) / (dockCount + 1)) * H;
        dockPositions.push(dz);

        // Prefer DSLR-accurate Blender sectional ribbed galvanized dock door with tracks & dirty wired-glass vision lites
        const glbDoor = placeEnvProp("prop_dock_door", W + 1.94, 0, dz, 0, envGroup);
        if (glbDoor) {
          // Bind our grime-rimmed translucent wired-glass pane material onto every dock vision lite mesh!
          glbDoor.traverse(function (child) {
            if (!child.isMesh || !child.material) return;
            if (Array.isArray(child.material)) {
              child.material = child.material.map(function (m) {
                return (m && m.name && m.name.toLowerCase().indexOf("glass_dock_frosted") !== -1) ? MAT.dockGlassPane : m;
              });
            } else if (child.material.name && child.material.name.toLowerCase().indexOf("glass_dock_frosted") !== -1) {
              child.material = MAT.dockGlassPane;
            }
          });
          // Fine recessed 3D horizontal & secondary vertical muntin frame bars across each dock vision lite
          for (let vzIdx = -1; vzIdx <= 1; vzIdx += 2) {
            const vz = dz + vzIdx * 0.54;
            // Horizontal mid-bar + two quarter-span vertical wire-glass muntins per lite
            dockMullionTransforms.push({ x: W + 1.886, y: 1.62, z: vz, sx: 0.014, sy: 0.012, sz: 0.60 });
            dockMullionTransforms.push({ x: W + 1.886, y: 1.62, z: vz - 0.15, sx: 0.012, sy: 0.22, sz: 0.010 });
            dockMullionTransforms.push({ x: W + 1.886, y: 1.62, z: vz + 0.15, sx: 0.012, sy: 0.22, sz: 0.010 });
          }
        } else {
          const doorMesh = new THREE.Mesh(GEO.unitPlane, MAT.rollupDoor);
          doorMesh.scale.set(3.2, 3.65, 1);
          doorMesh.position.set(W + 1.92, 1.825, dz);
          doorMesh.rotation.y = -Math.PI * 0.5;
          envGroup.add(doorMesh);
          for (let s = -1; s <= 1; s += 2) {
            const track = new THREE.Mesh(GEO.unitBox, MAT.steelDark);
            track.scale.set(0.14, 3.8, 0.14);
            track.position.set(W + 1.88, 1.9, dz + s * 1.66);
            envGroup.add(track);
          }
        }

        // Scuffed OSHA yellow/black diagonal caution bumper pilasters flanking every dock door
        for (let ps = -1; ps <= 1; ps += 2) {
          oshaGuardTransforms.push({ x: W + 1.93, y: 0.88, z: dz + ps * 1.76, sx: 0.12, sy: 1.72, sz: 0.16 });
          // Subtle vertical grease & exhaust drip weathering decal beside each dock bumper base
          wallDripTransforms.push({ x: W + 1.955, y: 0.68, z: dz + ps * 2.08, ry: -Math.PI * 0.5, sx: 0.72, sy: 1.32, sz: 1 });
        }
        // Forklift traffic caution placard mounted on dock pilaster at eye height
        placardForkliftTransforms.push({ x: W + 1.945, y: 1.96, z: dz - 2.02, ry: -Math.PI * 0.5, sx: 0.44, sy: 0.33, sz: 1 });

        // Soft inward-placed cool overcast Michigan daylight floor bounce well clear of dock door slats (zero circular spotlight hotspot!)
        const dockDaylight = new THREE.PointLight(0xd8e8f8, 4.2, 11.5, 1.65);
        dockDaylight.position.set(W - 1.4, 2.2, dz);
        envGroup.add(dockDaylight);

        // Recessed Dark Diamond-Plate Dock Leveler + Folding Yellow Toe-Guards + Control Box + Rubber Bumpers!
        placeEnvProp("prop_dock_leveler", W + 0.44, 0, dz, 0, envGroup);

        // Grimy Tire-Tracked Shipping Bay Concrete Apron Decal (curved forklift/AGV skid arcs, pallet scuffs, pit oil seepage & joint dust!)
        const bayGrimeMesh = new THREE.Mesh(GEO.unitPlane, MAT.dockFloorGrime);
        bayGrimeMesh.rotation.x = -Math.PI / 2;
        bayGrimeMesh.scale.set(6.4, 5.2, 1);
        bayGrimeMesh.position.set(W - 1.15, 0.0065, dz);
        bayGrimeMesh.receiveShadow = true;
        envGroup.add(bayGrimeMesh);

        // Hanging steel DOCK 04 / 05 / 06 bay number plaque + vertical EMT conduit pipe on East concrete tilt-up wall!
        if (MAT.dockBadges && MAT.dockBadges[d % MAT.dockBadges.length]) {
          const badge = new THREE.Mesh(GEO.unitPlane, MAT.dockBadges[d % MAT.dockBadges.length]);
          badge.scale.set(0.68, 0.68, 1);
          badge.position.set(W + 1.94, 5.26, dz);
          badge.rotation.y = -Math.PI * 0.5;
          envGroup.add(badge);
        }
        const dockConduit = new THREE.Mesh(GEO.pipeCyl, MAT.conduitGalv);
        dockConduit.scale.set(0.72, 6.2, 0.72);
        dockConduit.position.set(W + 1.92, 3.1, (d === 0) ? (dz - 1.90) : (dz + 1.90));
        envGroup.add(dockConduit);

        // Framed industrial wall-pack dock bay light fixture above each truck bay (zero flat floating white box!)
        const dockLampHousing = new THREE.Mesh(GEO.dockLampHousing, MAT.truss);
        dockLampHousing.position.set(W + 1.56, 4.18, dz);
        envGroup.add(dockLampHousing);
        const dockLamp = new THREE.Mesh(GEO.unitBox, MAT.ledFixture);
        dockLamp.scale.set(0.22, 0.03, 1.12);
        dockLamp.position.set(W + 1.56, 4.135, dz);
        envGroup.add(dockLamp);

        // Scuffed Safety-Yellow Steel Pipe Bollards guarding dock lane dividers (deduped & guaranteed clear of AGV lanes!)
        const candBollards = [dz - 1.82, dz + 1.82];
        for (let bi = 0; bi < candBollards.length; bi++) {
          const bz = candBollards[bi];
          let tooClose = false;
          for (let pj = 0; pj < placedBollardZs.length; pj++) {
            if (Math.abs(placedBollardZs[pj] - bz) < 1.05) {
              tooClose = true;
              break;
            }
          }
          if (tooClose) continue;
          placedBollardZs.push(bz);
          // Check AGV aisle proximity: if near any active AGV aisle, tuck bollard cleanly at dock bumper guard line (x = W + 1.38, >= 0.45m east of AGV lane!)
          let nearAgvAisle = false;
          for (let ai = 0; ai < allAisleRows.length; ai++) {
            if (Math.abs(allAisleRows[ai] - bz) < 0.96) {
              nearAgvAisle = true;
              break;
            }
          }
          const bxPos = nearAgvAisle ? (W + 1.38) : (W - 0.88);
          const bol = placeEnvProp("prop_bollard", bxPos, 0, bz, 0, envGroup, 0.40, 0.40, true);
          if (!bol) {
            const fb = new THREE.Mesh(GEO.beaconCyl, MAT.hazard);
            fb.scale.set(1.75, 9.0, 1.75);
            fb.position.set(W + 1.38, 0.54, bz);
            fb.castShadow = true;
            envGroup.add(fb);
          }
        }
      }

      // Continuous East Shipping Corridor Tire-Track & Concrete Joint Dust Decal connecting all dock bays
      const shipLaneGeo = makeTiledPlaneGeo(3.6, H + 2.6, 3.6, 4.2);
      const shipLaneMesh = new THREE.Mesh(shipLaneGeo, MAT.shippingLaneWear);
      shipLaneMesh.rotation.x = -Math.PI / 2;
      shipLaneMesh.position.set(W - 1.55, 0.0055, H * 0.5);
      shipLaneMesh.receiveShadow = true;
      envGroup.add(shipLaneMesh);

      // 6b. Hyper-Detailed Shop-Floor Staging Props & Shipping Bay Realism (AUDITED tight Contact-AO strictly under mesh footprints!)
      const minAisleZ = allAisleRows.length > 0 ? Math.min.apply(null, allAisleRows) : 1.85;
      if (H >= 18 && dockPositions.length >= 3) {
        // Stage 4/5 Mega-Line: AGV Loop 1 stays <= z=9.16 and Loop 2 stays >= z=18.16 -> middle bay (z=13.8..16.2) is 100% AGV-free!
        const bayGapZ = (dockPositions[1] + dockPositions[2]) * 0.5;
        placeEnvProp("prop_tool_cabinet", W + 1.48, 0, Math.max(1.2, dockPositions[0] - 2.65), -Math.PI * 0.5, envGroup, 1.84, 0.58, false, 0.46, 0.0);
        placeEnvProp("prop_mesh_cage", W + 1.34, 0, bayGapZ - 0.72, -Math.PI * 0.5, envGroup, 1.16, 0.90, false);
        placeEnvProp("prop_pallet_stack", W - 0.05, 0, bayGapZ - 0.25, -Math.PI * 0.5 + 0.04, envGroup, 1.22, 0.94, false);
        placeEnvProp("prop_pallet_jack", W + 1.12, 0, bayGapZ + 1.12, Math.PI * 0.88, envGroup, 1.26, 0.60, false, 0.15, 0.0);
        placeEnvProp("prop_hand_truck", W + 1.46, 0, dockPositions[2] + 2.85, -Math.PI * 0.5 + 0.12, envGroup, 0.68, 0.62, false);
        placeEnvProp("prop_hand_truck", W + 1.46, 0, Math.max(0.85, dockPositions[0] - 4.55), -Math.PI * 0.5 - 0.10, envGroup, 0.68, 0.62, false);
        placeEnvProp("prop_steel_drum", W + 1.46, 0, bayGapZ + 0.34, 0.52, envGroup, 0.64, 0.64, true);
        placeEnvProp("prop_steel_drum", W + 1.46, 0, Math.max(1.55, dockPositions[0] - 3.65), -0.84, envGroup, 0.64, 0.64, true);
      } else {
        // Starter / Mid-Stage Shop: AGVs use xEast=W+0.12 across z=[1.85..10.65] -> stage cleanly in North-East & South-East shipping bays!
        // North-East bay (>= 1.40m north of zNorth AGV aisle, >= 0.45m between every prop!)
        placeEnvProp("prop_tool_cabinet", W - 2.45, 0, -1.32, 0.0, envGroup, 1.84, 0.58, false, 0.46, 0.0);
        placeEnvProp("prop_pallet_stack", W - 0.15, 0, -0.92, 0.04, envGroup, 1.22, 0.94, false);
        placeEnvProp("prop_mesh_cage", W + 1.34, 0, -0.52, -Math.PI * 0.5, envGroup, 1.16, 0.90, false);
        placeEnvProp("prop_hand_truck", W + 1.46, 0, 0.88, -Math.PI * 0.5 + 0.14, envGroup, 0.68, 0.62, false);
        placeEnvProp("prop_steel_drum", W + 1.46, 0, 1.52, 0.65, envGroup, 0.64, 0.64, true);
        // South-East bay (>= 0.85m south of zSouth AGV aisle, >= 0.48m gap between pallet stack, mesh cage & pallet jack!)
        placeEnvProp("prop_hand_truck", W + 1.44, 0, H - 0.82, -Math.PI * 0.5 - 0.12, envGroup, 0.68, 0.62, false);
        placeEnvProp("prop_steel_drum", W - 1.18, 0, H + 1.05, -0.45, envGroup, 0.64, 0.64, true);
        placeEnvProp("prop_mesh_cage", W + 1.34, 0, H + 0.45, -Math.PI * 0.5, envGroup, 1.16, 0.90, false);
        placeEnvProp("prop_pallet_stack", W - 0.15, 0, H + 0.82, 0.03, envGroup, 1.22, 0.94, false);
        placeEnvProp("prop_pallet_jack", W - 2.25, 0, H + 0.86, 0.12, envGroup, 1.26, 0.60, false, 0.15, 0.0);
      }

      // Additional North/South outer bay staging & perimeter realism (dynamically respects North AGV aisle zTop!)
      if (minAisleZ >= 0.45) {
        placeEnvProp("prop_pallet_stack", W * 0.22, 0, -1.28, 0.05, envGroup, 1.22, 0.94, false);
        placeEnvProp("prop_mesh_cage", W * 0.36, 0, -1.32, 0.0, envGroup, 1.16, 0.90, false);
        placeEnvProp("prop_tool_cabinet", W * 0.52, 0, -1.38, 0.0, envGroup, 1.84, 0.58, false, 0.46, 0.0);
      } else {
        // Slim wall-hugging tool cabinet along North wall (>= 0.30m north of Mega-Line zTop = -0.68 AGV lane!)
        placeEnvProp("prop_tool_cabinet", W * 0.46, 0, -1.62, 0.0, envGroup, 1.84, 0.56, false, 0.46, 0.0);
      }
      // South perimeter staging (always >= 1.15m south of AGV zSouth/zBot & >= 2.2m clear of South-East bay props!)
      placeEnvProp("prop_pallet_stack", W * 0.24, 0, H + 1.24, Math.PI - 0.05, envGroup, 1.22, 0.94, false);
      placeEnvProp("prop_mesh_cage", W * 0.42, 0, H + 1.26, Math.PI, envGroup, 1.16, 0.90, false);
      placeEnvProp("prop_pallet_jack", W * 0.58, 0, H + 1.24, -2.85, envGroup, 1.26, 0.60, false, 0.15, 0.0);

      // West raw-material receiving bay staging (>= 0.50m west of AGV xWest corridor!)
      placeEnvProp("prop_pallet_stack", -1.38, 0, H * 0.28, Math.PI * 0.5, envGroup, 1.22, 0.94, false);
      placeEnvProp("prop_mesh_cage", -1.38, 0, H * 0.72, Math.PI * 0.5, envGroup, 1.16, 0.90, false);

      // Wall-mounted NEMA-12 Electrical Switchgear Cabinets with vertical EMT conduit drops along North & South walls
      for (let sx = 3.5; sx < W - 1.5; sx += 9.0) {
        placeEnvProp("prop_switchgear", sx, 0, -1.82, 0, envGroup);
        placeEnvProp("prop_switchgear", sx + 4.0, 0, H + 1.82, Math.PI, envGroup);
        placardHvTransforms.push({ x: sx + 0.85, y: 1.72, z: -1.94, ry: 0, sx: 0.42, sy: 0.32, sz: 1 });
        placardHvTransforms.push({ x: sx + 4.85, y: 1.72, z: H + 1.94, ry: Math.PI, sx: 0.42, sy: 0.32, sz: 1 });
      }

      // 6c. Richer Shipping-Bay Staging Clutter: Stacked Weathered Slatted Pallets + Wire-Mesh Gaylord Bins Packed with Aluminum Manifolds!
      const palletStackSpecs = [];
      const gaylordBinSpecs = [];
      if (H >= 18 && dockPositions.length >= 3) {
        // Stage 4/5 Mega-Line AGV-free middle & south shipping bays
        palletStackSpecs.push({ x: W + 0.12, z: 10.35, count: 4, ry: 0.06 });
        palletStackSpecs.push({ x: W - 0.10, z: 16.55, count: 3, ry: -0.05 });
        palletStackSpecs.push({ x: W * 0.72, z: H + 1.24, count: 4, ry: Math.PI + 0.04 });
        gaylordBinSpecs.push({ x: W + 1.34, z: 10.35, ry: -Math.PI * 0.5 });
        gaylordBinSpecs.push({ x: W - 0.15, z: 13.45, ry: -Math.PI * 0.5 + 0.08 });
        gaylordBinSpecs.push({ x: W * 0.78, z: H + 1.26, ry: Math.PI });
      } else {
        // Starter / Mid-Stage Shop AGV-clear North-East & South-East shipping staging bays
        palletStackSpecs.push({ x: W - 4.25, z: -1.18, count: 4, ry: 0.05 });
        palletStackSpecs.push({ x: W - 3.95, z: H + 1.05, count: 3, ry: -0.06 });
        gaylordBinSpecs.push({ x: W - 2.05, z: 0.22, ry: -Math.PI * 0.5 + 0.09 });
        gaylordBinSpecs.push({ x: W - 5.45, z: H + 1.12, ry: Math.PI - 0.05 });
      }

      const slatPalletTransforms = [];
      const gaylordBinTransforms = [];
      const binManifoldTransforms = [];
      const binRng = mulberry32(8849);
      for (let i = 0; i < palletStackSpecs.length; i++) {
        const ps = palletStackSpecs[i];
        for (let k = 0; k < ps.count; k++) {
          slatPalletTransforms.push({
            x: ps.x + (binRng() - 0.5) * 0.035,
            y: k * 0.146,
            z: ps.z + (binRng() - 0.5) * 0.035,
            ry: ps.ry + (binRng() - 0.5) * 0.09
          });
        }
        const ao = new THREE.Mesh(GEO.unitPlane, MAT.contactAoRect);
        ao.rotation.x = -Math.PI / 2;
        ao.rotation.z = ps.ry;
        ao.scale.set(1.32, 1.12, 1);
        ao.position.set(ps.x, 0.008, ps.z);
        envGroup.add(ao);
      }

      function fillBinWithManifolds(bx, by, bz, bry, yBase, partCount) {
        const cosR = Math.cos(bry);
        const sinR = Math.sin(bry);
        for (let p = 0; p < partCount; p++) {
          const layer = Math.floor(p / 6);
          const lx = (binRng() - 0.5) * 0.68;
          const lz = (binRng() - 0.5) * 0.52;
          const ly = by + yBase + 0.15 + layer * 0.13 + binRng() * 0.05;
          binManifoldTransforms.push({
            x: bx + lx * cosR + lz * sinR,
            y: ly,
            z: bz - lx * sinR + lz * cosR,
            rx: (binRng() - 0.5) * 0.85,
            ry: binRng() * Math.PI * 2,
            rz: (binRng() - 0.5) * 0.72,
            sx: 1.0, sy: 1.0, sz: 1.0
          });
        }
      }

      for (let i = 0; i < gaylordBinSpecs.length; i++) {
        const gb = gaylordBinSpecs[i];
        gaylordBinTransforms.push({ x: gb.x, y: 0, z: gb.z, ry: gb.ry });
        fillBinWithManifolds(gb.x, 0, gb.z, gb.ry, 0.02, 20);
        const ao = new THREE.Mesh(GEO.unitPlane, MAT.contactAoRect);
        ao.rotation.x = -Math.PI / 2;
        ao.rotation.z = gb.ry;
        ao.scale.set(1.18, 0.96, 1);
        ao.position.set(gb.x, 0.008, gb.z);
        envGroup.add(ao);
      }
      // Also top up EVERY placed Blender prop_mesh_cage (lower & upper tiers!) with tumbled machined 6061 aluminum manifolds!
      for (let i = 0; i < placedCageCoords.length; i++) {
        const cc = placedCageCoords[i];
        fillBinWithManifolds(cc.x, cc.y, cc.z, cc.ry, 0.24, 10);
        if (cc.tiers >= 2) {
          fillBinWithManifolds(cc.x, cc.y, cc.z, cc.ry, 1.12, 10);
        }
      }

      addInstancedBatch(GEO.slatPallet, MAT.palletWood, slatPalletTransforms, envGroup, { name: "shipping_weathered_pallets", castShadow: true, receiveShadow: true });
      addInstancedBatch(GEO.wireGaylordBin, MAT.wireBinSteel, gaylordBinTransforms, envGroup, { name: "shipping_wire_gaylord_bins", castShadow: true, receiveShadow: true });
      addInstancedBatch(GEO.binManifold, MAT.partStage2, binManifoldTransforms, envGroup, { name: "shipping_bin_aluminum_manifolds", castShadow: false, receiveShadow: true });

      // Yellow Steel-Post Wire-Mesh Perimeter Safety Fencing along North & South robotic staging bays (AGV-clear!)
      const northFenceZ = minAisleZ >= 0.45 ? -1.18 : -1.70;
      for (let fx = 8.8; fx <= Math.min(W - 5.0, 26.0); fx += 8.0) {
        placeEnvProp("prop_safety_fence", fx, 0, northFenceZ, 0, envGroup, 1.80, 0.24, false);
        placeEnvProp("prop_safety_fence", fx + 2.0, 0, H + 1.72, Math.PI, envGroup, 1.80, 0.24, false);
      }

      // Dramatic High-Bay Overhead Light Pools (physical inverse-square falloff, budgeted for 60 FPS Mega-Line!)
      const isMegaLine = factoryState.stage >= 5;
      const poolCount = isMegaLine ? 3 : 3;
      const centerZ = paintedAisles.length > 0 ? paintedAisles[0] : H * 0.5;
      for (let p = 0; p < poolCount; p++) {
        const px = ((p + 0.5) / poolCount) * W;
        const poolLight = new THREE.PointLight(0xfff5e4, isMegaLine ? 24 : 21, isMegaLine ? 13.5 : 10.2, 2.0);
        poolLight.position.set(px, 4.85, centerZ);
        envGroup.add(poolLight);
      }
      if (isMegaLine && paintedAisles.length >= 2) {
        for (let p = 0; p < 2; p++) {
          const px = ((p + 0.5) / 2) * W;
          const poolLightB = new THREE.PointLight(0xfff3e0, 22, 13.5, 2.0);
          poolLightB.position.set(px, 4.85, paintedAisles[1]);
          envGroup.add(poolLightB);
        }
      }

      // Fit primary shadow-casting DirectionalLight tightly onto active factory floor for razor-crisp 2048x2048 shadows!
      if (dirKeyLight) {
        const cx = W * 0.5;
        const cz = H * 0.5;
        const halfX = Math.max(12, Math.min(22, W * 0.58));
        const halfZ = Math.max(10, Math.min(18, H * 0.65));
        dirKeyLight.position.set(cx + 11, 18.5, cz + 8.5);
        dirKeyLight.target.position.set(cx, 0, cz);
        dirKeyLight.target.updateMatrixWorld();
        dirKeyLight.shadow.camera.left = -halfX;
        dirKeyLight.shadow.camera.right = halfX;
        dirKeyLight.shadow.camera.top = halfZ;
        dirKeyLight.shadow.camera.bottom = -halfZ;
        dirKeyLight.shadow.camera.near = 2;
        dirKeyLight.shadow.camera.far = 54;
        dirKeyLight.shadow.camera.updateProjectionMatrix();
      }

      // 7. Satin-Steel I-Beam Columns + Dense Open-Web Steel Ceiling Trusses + Spiral HVAC Ductwork + Overhead Conduits!
      roofGroup = new THREE.Group();
      const colStep = 6;
      const ledFixtureCoords = [];

      // Fluted Corrugated Galvanized Steel Ceiling Deck (tiled at 2.4m flutes, realistically illuminated by ceiling bounce!)
      const roofDeckGeo = makeTiledPlaneGeo(W + 4.4, H + 4.4, 2.4, 2.4);
      const roofDeck = new THREE.Mesh(roofDeckGeo, MAT.roofDeck);
      roofDeck.rotation.x = Math.PI / 2;
      roofDeck.position.set(W * 0.5, wallH + 0.04, H * 0.5);
      roofGroup.add(roofDeck);

      // Shared steel Warren roof girder geometry in realistic satin gray primer steel (#565d66 / #626a74, NOT crushed black!)
      const trussSpan = H + 3.6;
      const trussBays = Math.max(8, Math.round(trussSpan / 1.85));
      const bayLen = trussSpan / trussBays;
      const trussDepth = 0.68;
      const diagLen = Math.hypot(bayLen * 0.5, trussDepth);
      const diagAng = Math.atan2(trussDepth, bayLen * 0.5);
      const warrenParts = [
        { kind: "box", w: 0.20, h: 0.12, d: trussSpan, x: 0, y: trussDepth * 0.5, z: 0, color: 0x5c646e },
        { kind: "box", w: 0.18, h: 0.11, d: trussSpan, x: 0, y: -trussDepth * 0.5, z: 0, color: 0x4f5660 }
      ];
      for (let bi = 0; bi < trussBays; bi++) {
        const zStart = -trussSpan * 0.5 + bi * bayLen;
        warrenParts.push({
          kind: "box", w: 0.085, h: 0.075, d: diagLen,
          x: 0, y: 0, z: zStart + bayLen * 0.25,
          rx: diagAng, color: 0x646c76
        });
        warrenParts.push({
          kind: "box", w: 0.085, h: 0.075, d: diagLen,
          x: 0, y: 0, z: zStart + bayLen * 0.75,
          rx: -diagAng, color: 0x525a64
        });
        // Vertical web stiffener post at every second panel point
        if (bi % 2 === 0) {
          warrenParts.push({
            kind: "box", w: 0.065, h: trussDepth, d: 0.065,
            x: 0, y: 0, z: zStart,
            color: 0x58606a
          });
        }
      }
      const warrenTrussGeo = buildMergedColoredGeo(warrenParts, true);

      const girderXs = [];
      const colDropEmtTransforms = [];
      const colDropBlueTransforms = [];
      const colDropBoxTransforms = [];
      for (let x = 0; x <= W; x += colStep) {
        girderXs.push(x);
        // Sculpted Satin-Steel I-Beam North & South columns + OSHA caution crash guards + LOTO placards + vertical pipe drops
        for (let side = 0; side < 2; side++) {
          const cz = side === 0 ? -1.78 : H + 1.78;
          const dirIn = side === 0 ? 1 : -1;
          const col = new THREE.Mesh(GEO.iBeamCol, MAT.truss);
          col.position.set(x, 0, cz);
          col.castShadow = true;
          envGroup.add(col);

          // Scuffed OSHA yellow/black diagonal caution wrap on lower 0.14..1.18m of column
          oshaGuardTransforms.push({ x: x, y: 0.68, z: cz, sx: 0.34, sy: 1.04, sz: 0.34 });

          // Weathered LOTO / High-Voltage safety placard mounted on inward column flange
          if (x > 0 && x < W) {
            placardLotoTransforms.push({ x: x, y: 1.72, z: cz + dirIn * 0.185, ry: side === 0 ? 0 : Math.PI, sx: 0.34, sy: 0.26, sz: 1 });
          }

          // Subtle grease/coolant drip weathering at column baseplate
          wallDripTransforms.push({ x: x, y: 0.56, z: cz - dirIn * 0.18, ry: side === 0 ? 0 : Math.PI, sx: 0.62, sy: 1.12, sz: 1 });

          // Vertical EMT electrical conduit + blue compressed-air utility drops descending cleanly down columns to CNC bays
          colDropEmtTransforms.push({ x: x + 0.19, y: 3.15, z: cz + dirIn * 0.08, sx: 0.58, sy: 5.5, sz: 0.58 });
          colDropBlueTransforms.push({ x: x - 0.19, y: 2.95, z: cz + dirIn * 0.08, sx: 0.72, sy: 5.1, sz: 0.72 });
          colDropBoxTransforms.push({ x: x + 0.19, y: 1.42, z: cz + dirIn * 0.11, sx: 0.16, sy: 0.22, sz: 0.10 });
          colDropBoxTransforms.push({ x: x - 0.19, y: 1.32, z: cz + dirIn * 0.11, sx: 0.12, sy: 0.18, sz: 0.09 });
        }

        // Overhead Steel Warren Roof Girder spanning North-to-South
        const beam = new THREE.Mesh(warrenTrussGeo, MAT.truss);
        beam.position.set(x, wallH - 0.36, H * 0.5);
        roofGroup.add(beam);

        // Beveled Die-Cast Aluminum High-Bay LED Fixtures with Finned Heatsinks, Hangers & Recessed Prismatic Lens!
        const fixtureRows = H >= 18 ? 3 : 2;
        for (let r = 0; r < fixtureRows; r++) {
          const fz = ((r + 0.5) / fixtureRows) * H;
          const housing = new THREE.Mesh(GEO.highBayHousing, MAT.truss);
          housing.position.set(x, wallH - 0.78, fz);
          roofGroup.add(housing);

          const led = new THREE.Mesh(GEO.unitBox, MAT.ledFixture);
          led.scale.set(0.52, 0.024, 1.80);
          led.position.set(x, wallH - 0.808, fz);
          roofGroup.add(led);

          ledFixtureCoords.push([x, wallH - 0.82, fz]);
        }
      }

      // Dedicated East Shipping Bay Overhead Steel Warren Roof Girder framing the dock bays!
      const eastTrussX = W + 0.18;
      if (eastTrussX - Math.floor(W / colStep) * colStep > 1.8) {
        const eastBeam = new THREE.Mesh(warrenTrussGeo, MAT.truss);
        eastBeam.position.set(eastTrussX, wallH - 0.36, H * 0.5);
        roofGroup.add(eastBeam);
        girderXs.push(eastTrussX);
      }

      // 7b. Dense Open-Web K-Series Steel Bar-Joists & Cross-Bridging Purlins across EVERY Roof Bay (GPU-Instanced!)
      const barJoistTransforms = [];
      const crossBridgeTransforms = [];
      const joistY = wallH - 0.24;
      // Cover from West wall (-1.8) to East dock wall (W + 1.8) in seamless bay modules
      const bayXSpans = [];
      bayXSpans.push([-1.8, 0.0]);
      for (let i = 0; i < girderXs.length - 1; i++) {
        bayXSpans.push([girderXs[i], girderXs[i + 1]]);
      }
      bayXSpans.push([girderXs[girderXs.length - 1], W + 1.85]);

      for (let bx = 0; bx < bayXSpans.length; bx++) {
        const x0 = bayXSpans[bx][0];
        const x1 = bayXSpans[bx][1];
        const spanW = x1 - x0;
        if (spanW < 0.8) continue;
        const midX = (x0 + x1) * 0.5;
        const sxScale = spanW / 6.0;
        // Open-web bar-joist every 2.0m along Z across the entire plant roof!
        for (let jz = -1.2; jz <= H + 1.25; jz += 2.0) {
          barJoistTransforms.push({ x: midX, y: joistY, z: jz, sx: sxScale, sy: 1.0, sz: 1.0 });
        }
        // Longitudinal horizontal cross-bridging angle strut tying bottom chords together at bay mid-span
        crossBridgeTransforms.push({ x: midX, y: joistY - 0.20, z: H * 0.5, sx: 0.055, sy: 0.055, sz: H + 3.4 });
        if (spanW >= 4.5) {
          // Quarter-span cross-bridging + diagonal roof wind X-bracing rods in outer bays
          crossBridgeTransforms.push({ x: x0 + spanW * 0.25, y: joistY - 0.18, z: H * 0.5, sx: 0.042, sy: 0.042, sz: H + 3.4 });
          crossBridgeTransforms.push({ x: x0 + spanW * 0.75, y: joistY - 0.18, z: H * 0.5, sx: 0.042, sy: 0.042, sz: H + 3.4 });
          // Horizontal wind X-bracing diagonals in North & South end bays
          const diagRodLen = Math.hypot(spanW, 4.0);
          const diagYaw = Math.atan2(4.0, spanW);
          crossBridgeTransforms.push({ x: midX, y: joistY + 0.12, z: 0.8, ry: diagYaw, sx: diagRodLen, sy: 0.032, sz: 0.032 });
          crossBridgeTransforms.push({ x: midX, y: joistY + 0.12, z: 0.8, ry: -diagYaw, sx: diagRodLen, sy: 0.032, sz: 0.032 });
          crossBridgeTransforms.push({ x: midX, y: joistY + 0.12, z: H - 0.8, ry: diagYaw, sx: diagRodLen, sy: 0.032, sz: 0.032 });
          crossBridgeTransforms.push({ x: midX, y: joistY + 0.12, z: H - 0.8, ry: -diagYaw, sx: diagRodLen, sy: 0.032, sz: 0.032 });
        }
      }
      addInstancedBatch(GEO.barJoist6m, MAT.trussSolid, barJoistTransforms, roofGroup, { name: "ceiling_openweb_bar_joists" });
      addInstancedBatch(GEO.unitBox, MAT.trussSolid, crossBridgeTransforms, roofGroup, { name: "ceiling_cross_bridging_struts" });

      // 7c. Galvanized Spiral HVAC Round Ductwork + Threaded Hanger Rods + Strap Clamps + Round Diffuser Collars!
      const spiralDuctTransforms = [];
      const ductClampTransforms = [];
      const hangerRodTransforms = [];
      const ductDiffuserTransforms = [];
      const ductY = wallH - 1.14;
      // Align main spiral trunks dead-center with overhead prop_hvac_unit plenums (H*0.28 and H*0.72)!
      const trunkZs = H >= 18 ? [H * 0.28, H * 0.50, H * 0.72] : [H * 0.28, H * 0.72];
      const trunkSpanX = W + 2.8;
      const trunkCenterX = W * 0.5;
      for (let ti = 0; ti < trunkZs.length; ti++) {
        const tz = trunkZs[ti];
        // Main 0.46m diameter East-West spiral galvanized HVAC trunk
        spiralDuctTransforms.push({ x: trunkCenterX, y: ductY, z: tz, rz: Math.PI * 0.5, sx: 0.23, sy: trunkSpanX, sz: 0.23 });
        // Strap clamp bands + vertical threaded suspension rods anchored up to the bar-joists every 2.8m
        for (let cx = 0.8; cx <= W + 1.2; cx += 2.8) {
          ductClampTransforms.push({ x: cx, y: ductY, z: tz });
          const rodH = (joistY - 0.14) - (ductY + 0.24);
          hangerRodTransforms.push({ x: cx, y: ductY + 0.24 + rodH * 0.5, z: tz - 0.14, sx: 0.014, sy: rodH, sz: 0.014 });
          hangerRodTransforms.push({ x: cx, y: ductY + 0.24 + rodH * 0.5, z: tz + 0.14, sx: 0.014, sy: rodH, sz: 0.014 });
        }
        // Round flanged air-diffuser register drops every 6.0m along each spiral trunk
        for (let dx = 3.0; dx <= W - 1.0; dx += 6.0) {
          ductDiffuserTransforms.push({ x: dx, y: ductY - 0.18, z: tz });
        }
      }
      // Cross-bay secondary spiral HVAC branches (r = 0.15m) feeding the East shipping dock bays & mid-plant aisles
      const branchXs = H >= 18 ? [6.0, 18.0, 30.0, W + 0.45] : [6.0, 12.0, W + 0.45];
      for (let bi = 0; bi < branchXs.length; bi++) {
        const bx = branchXs[bi];
        spiralDuctTransforms.push({ x: bx, y: ductY + 0.08, z: H * 0.5, rx: Math.PI * 0.5, sx: 0.15, sy: H + 2.2, sz: 0.15 });
        for (let bz = 1.5; bz <= H - 1.0; bz += 3.5) {
          const rodH = (joistY - 0.14) - (ductY + 0.22);
          hangerRodTransforms.push({ x: bx, y: ductY + 0.22 + rodH * 0.5, z: bz, sx: 0.014, sy: rodH, sz: 0.014 });
        }
      }
      addInstancedBatch(GEO.spiralDuctCyl, MAT.spiralDuct, spiralDuctTransforms, roofGroup, { name: "ceiling_spiral_hvac_ducts" });
      addInstancedBatch(GEO.ductClamp, MAT.emtConduit, ductClampTransforms, roofGroup, { name: "ceiling_hvac_strap_clamps" });
      addInstancedBatch(GEO.ductDiffuser, MAT.emtConduit, ductDiffuserTransforms, roofGroup, { name: "ceiling_hvac_diffusers" });

      // 7d. Parallel Bundles of Overhead EMT Electrical Conduit + Compressed-Air Blue + Copper Headers + Red Fire Sprinkler!
      const emtOverheadTransforms = [];
      const blueAirOverheadTransforms = [];
      const copperOverheadTransforms = [];
      const sprinklerOverheadTransforms = [];
      const trapezeStrutTransforms = [];
      const pipeY = wallH - 0.84;
      const bundleZs = H >= 18 ? [H * 0.34, H * 0.66] : [H * 0.50];
      for (let bi = 0; bi < bundleZs.length; bi++) {
        const bz = bundleZs[bi];
        // 3 Parallel galvanized EMT electrical conduits running full length East-West
        for (let c = -1; c <= 1; c++) {
          emtOverheadTransforms.push({ x: W * 0.5, y: pipeY, z: bz + c * 0.075, rz: Math.PI * 0.5, sx: 0.52, sy: W + 3.2, sz: 0.52 });
        }
        // Safety-blue compressed-air header main alongside the EMT bundle
        blueAirOverheadTransforms.push({ x: W * 0.5, y: pipeY, z: bz + 0.22, rz: Math.PI * 0.5, sx: 0.88, sy: W + 3.2, sz: 0.88 });
        // Oxidized brushed copper hydraulic/coolant header pipe alongside the EMT bundle
        copperOverheadTransforms.push({ x: W * 0.5, y: pipeY, z: bz - 0.22, rz: Math.PI * 0.5, sx: 0.76, sy: W + 3.2, sz: 0.76 });
        // Unistrut trapeze hanger cross-channels + twin threaded rods every 3.0m
        for (let tx = 1.5; tx <= W + 0.5; tx += 3.0) {
          trapezeStrutTransforms.push({ x: tx, y: pipeY - 0.055, z: bz, sx: 0.048, sy: 0.044, sz: 0.72 });
          const rodH = (joistY - 0.14) - (pipeY - 0.04);
          hangerRodTransforms.push({ x: tx, y: pipeY - 0.04 + rodH * 0.5, z: bz - 0.32, sx: 0.012, sy: rodH, sz: 0.012 });
          hangerRodTransforms.push({ x: tx, y: pipeY - 0.04 + rodH * 0.5, z: bz + 0.32, sx: 0.012, sy: rodH, sz: 0.012 });
        }
      }
      // Cross-bay overhead utility feeder bundles (EMT + blue air + copper + red fire-sprinkler main) every 6m & along East dock bay
      for (let gi = 0; gi < girderXs.length; gi++) {
        const gx = girderXs[gi];
        if (gi % 2 === 1) {
          blueAirOverheadTransforms.push({ x: gx + 0.24, y: wallH - 0.64, z: H * 0.5, rx: Math.PI * 0.5, sx: 0.82, sy: H + 3.2, sz: 0.82 });
          emtOverheadTransforms.push({ x: gx + 0.36, y: wallH - 0.64, z: H * 0.5, rx: Math.PI * 0.5, sx: 0.52, sy: H + 3.2, sz: 0.52 });
          copperOverheadTransforms.push({ x: gx - 0.24, y: wallH - 0.64, z: H * 0.5, rx: Math.PI * 0.5, sx: 0.70, sy: H + 3.2, sz: 0.70 });
        }
        // Red overhead fire-protection sprinkler branch line across every structural bay
        sprinklerOverheadTransforms.push({ x: gx + 0.52, y: wallH - 0.54, z: H * 0.5, rx: Math.PI * 0.5, sx: 0.76, sy: H + 3.2, sz: 0.76 });
      }
      // East shipping bay red fire-sprinkler header & parallel EMT conduit trunk framing the dock bays
      sprinklerOverheadTransforms.push({ x: W + 1.08, y: wallH - 0.86, z: H * 0.5, rx: Math.PI * 0.5, sx: 0.82, sy: H + 3.2, sz: 0.82 });
      emtOverheadTransforms.push({ x: W + 1.24, y: wallH - 0.86, z: H * 0.5, rx: Math.PI * 0.5, sx: 0.56, sy: H + 3.2, sz: 0.56 });
      emtOverheadTransforms.push({ x: W + 1.34, y: wallH - 0.86, z: H * 0.5, rx: Math.PI * 0.5, sx: 0.56, sy: H + 3.2, sz: 0.56 });

      addInstancedBatch(GEO.pipeCyl, MAT.emtConduit, emtOverheadTransforms, roofGroup, { name: "ceiling_emt_conduits" });
      addInstancedBatch(GEO.pipeCyl, MAT.conduitBlue, blueAirOverheadTransforms, roofGroup, { name: "ceiling_air_blue_headers" });
      addInstancedBatch(GEO.pipeCyl, MAT.copperPipe, copperOverheadTransforms, roofGroup, { name: "ceiling_copper_headers" });
      addInstancedBatch(GEO.pipeCyl, MAT.sprinklerRed, sprinklerOverheadTransforms, roofGroup, { name: "ceiling_red_sprinklers" });
      addInstancedBatch(GEO.unitBox, MAT.conduitGalv, trapezeStrutTransforms, roofGroup, { name: "ceiling_trapeze_struts" });
      addInstancedBatch(GEO.unitBox, MAT.emtConduit, hangerRodTransforms, roofGroup, { name: "ceiling_threaded_hanger_rods" });

      // Commit column utility drops, dock window mullions, OSHA crash guards, safety placards & wall drip decals!
      addInstancedBatch(GEO.pipeCyl, MAT.emtConduit, colDropEmtTransforms, envGroup, { name: "column_emt_drops" });
      addInstancedBatch(GEO.pipeCyl, MAT.conduitBlue, colDropBlueTransforms, envGroup, { name: "column_air_drops" });
      addInstancedBatch(GEO.unitBox, MAT.conduitGalv, colDropBoxTransforms, envGroup, { name: "column_junction_boxes" });
      addInstancedBatch(GEO.unitBox, MAT.steelDark, dockMullionTransforms, envGroup, { name: "dock_window_mullions" });
      addInstancedBatch(GEO.unitBox, MAT.scuffedHazard, oshaGuardTransforms, envGroup, { name: "osha_caution_guards", receiveShadow: true });
      addInstancedBatch(GEO.unitPlane, MAT.placardForklift, placardForkliftTransforms, envGroup, { name: "placards_forklift" });
      addInstancedBatch(GEO.unitPlane, MAT.placardHv, placardHvTransforms, envGroup, { name: "placards_high_voltage" });
      addInstancedBatch(GEO.unitPlane, MAT.placardLoto, placardLotoTransforms, envGroup, { name: "placards_loto" });
      addInstancedBatch(GEO.unitPlane, MAT.grimeDripDecal, wallDripTransforms, envGroup, { name: "wall_grime_drip_decals" });

      // Single InstancedMesh for ALL Volumetric High-Bay LED Light Cones (1 draw call!)
      if (ledFixtureCoords.length > 0) {
        volConeInst = new THREE.InstancedMesh(GEO.volCone, MAT.volCone, ledFixtureCoords.length);
        volConeInst.frustumCulled = false;
        volConeInst.userData.ptIgnore = true;
        const dummy = new THREE.Object3D();
        for (let i = 0; i < ledFixtureCoords.length; i++) {
          const p = ledFixtureCoords[i];
          dummy.position.set(p[0], p[1] - 2.6, p[2]);
          dummy.rotation.set(0, 0, 0);
          dummy.scale.set(1, 1, 1);
          dummy.updateMatrix();
          volConeInst.setMatrixAt(i, dummy.matrix);
        }
        volConeInst.instanceMatrix.needsUpdate = true;
        roofGroup.add(volConeInst);
      }

      // Single InstancedMesh for Warm Amber Dock Volumetric Light Cones (1 draw call!)
      if (dockPositions.length > 0) {
        dockConeInst = new THREE.InstancedMesh(GEO.dockCone, MAT.dockCone, dockPositions.length);
        dockConeInst.frustumCulled = false;
        dockConeInst.userData.ptIgnore = true;
        const dummy = new THREE.Object3D();
        for (let i = 0; i < dockPositions.length; i++) {
          dummy.position.set(W + 1.15, 2.35, dockPositions[i]);
          dummy.rotation.set(0, 0, 0.24);
          dummy.scale.set(1, 1, 1);
          dummy.updateMatrix();
          dockConeInst.setMatrixAt(i, dummy.matrix);
        }
        dockConeInst.instanceMatrix.needsUpdate = true;
        roofGroup.add(dockConeInst);
      }
      if (!scene.userData) scene.userData = {};
      scene.userData.__factoryPtBounds = { width: W, height: H, wallH: wallH };
      scene.userData.__factoryDockZs = dockPositions.slice();

      // Suspended Overhead Industrial HVAC / Air-Handler Units tied cleanly into the spiral ductwork!
      for (let hx = 5.5; hx < W - 2.0; hx += 11.0) {
        placeEnvProp("prop_hvac_unit", hx, wallH - 1.25, H * 0.28, 0, roofGroup);
        placeEnvProp("prop_hvac_unit", hx + 3.0, wallH - 1.25, H * 0.72, Math.PI, roofGroup);
      }

      // Giant Suspended Overhead Digital Andon Production Display Board
      const boardY = 4.02;
      const boardFrame = new THREE.Mesh(GEO.unitBox, MAT.steelDark);
      boardFrame.scale.set(0.24, 1.42, 5.28);
      boardFrame.position.set(W * 0.76, boardY, H * 0.5);
      roofGroup.add(boardFrame);

      // Brushed stainless corner trim rails on Andon frame
      const boardTrimTop = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
      boardTrimTop.scale.set(0.28, 0.06, 5.32);
      boardTrimTop.position.set(W * 0.76, boardY + 0.72, H * 0.5);
      roofGroup.add(boardTrimTop);

      const boardFaceGeo = trackEnvGeo(new THREE.PlaneGeometry(4.96, 1.18));
      const boardFaceW = new THREE.Mesh(boardFaceGeo, MAT.andonScreen);
      boardFaceW.rotation.y = -Math.PI / 2;
      boardFaceW.position.set(W * 0.76 - 0.13, boardY, H * 0.5);
      roofGroup.add(boardFaceW);

      const boardFaceE = new THREE.Mesh(boardFaceGeo, MAT.andonScreen);
      boardFaceE.rotation.y = Math.PI / 2;
      boardFaceE.position.set(W * 0.76 + 0.13, boardY, H * 0.5);
      roofGroup.add(boardFaceE);

      for (let s = -1; s <= 1; s += 2) {
        const rod = new THREE.Mesh(GEO.unitBox, MAT.steelDark);
        rod.scale.set(0.055, 1.9, 0.055);
        rod.position.set(W * 0.76, boardY + 1.55, H * 0.5 + s * 2.1);
        roofGroup.add(rod);
      }

      roofGroup.visible = viewMode === "fp";
      envGroup.add(roofGroup);

      scene.add(envGroup);
      envGroup.updateMatrixWorld(true);
      envGroup.traverse(function (obj) {
        if (obj !== roofGroup && obj !== envGroup) obj.matrixAutoUpdate = false;
      });
      markShadowsDirty();
      buildBlueprintGridOverlay();
    }

    // ===================== Precision CAD Blueprint Grid Overlay =====================
    function buildBlueprintGridOverlay() {
      if (blueprintGroup) {
        scene.remove(blueprintGroup);
      }
      blueprintGroup = new THREE.Group();
      const W = factoryState.width;
      const H = factoryState.height;
      const pts = [];
      const y = 0.025;

      for (let x = 0; x <= W; x++) pts.push(x, y, 0, x, y, H);
      for (let z = 0; z <= H; z++) pts.push(0, y, z, W, y, z);

      const gridGeo = trackEnvGeo(new THREE.BufferGeometry());
      gridGeo.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
      const gridMat = trackEnvMat(new THREE.LineBasicMaterial({ color: 0x57bce8, transparent: true, opacity: 0.44 }));
      blueprintGroup.add(new THREE.LineSegments(gridGeo, gridMat));

      const majorPts = [];
      for (let x = 0; x <= W; x += 5) majorPts.push(x, y + 0.005, 0, x, y + 0.005, H);
      for (let z = 0; z <= H; z += 5) majorPts.push(0, y + 0.005, z, W, y + 0.005, z);
      const majorGeo = trackEnvGeo(new THREE.BufferGeometry());
      majorGeo.setAttribute("position", new THREE.Float32BufferAttribute(majorPts, 3));
      const majorMat = trackEnvMat(new THREE.LineBasicMaterial({ color: 0xe6a23c, transparent: true, opacity: 0.68 }));
      blueprintGroup.add(new THREE.LineSegments(majorGeo, majorMat));

      blueprintGroup.visible = viewMode === "blueprint";
      blueprintGroup.userData.ptIgnore = true;
      scene.add(blueprintGroup);
    }

    // ===================== Ghost Placement Preview =====================
    function buildGhostPreview() {
      if (ghostGroup) scene.remove(ghostGroup);
      ghostGroup = new THREE.Group();
      ghostGroup.userData.ptIgnore = true;
      const body = new THREE.Mesh(GEO.unitBox, ghostMatValid);
      body.scale.set(0.92, 0.92, 0.92);
      body.position.y = 0.46;
      ghostGroup.add(body);
      ghostGroup.userData.body = body;

      ghostDirArrow = new THREE.Mesh(GEO.flowArrow, ghostMatValid);
      ghostDirArrow.scale.set(1.7, 1.5, 1.7);
      ghostDirArrow.position.set(0.1, 1.05, 0);
      ghostGroup.add(ghostDirArrow);

      ghostGroup.visible = false;
      scene.add(ghostGroup);
    }

    // ===================== Pooled Bottleneck Heatmap & Multi-Tile CAD Stamp Ghost =====================
    function initHeatmapAndStampPools() {
      const mZero = new THREE.Matrix4().makeScale(0, 0, 0);
      const cWhite = new THREE.Color(0xffffff);

      heatmapTileInst = new THREE.InstancedMesh(GEO.heatmapTile, MAT.heatmapTile, HEATMAP_POOL_CAP);
      heatmapTileInst.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      heatmapTileInst.frustumCulled = false;
      heatmapTileInst.userData.ptIgnore = true;
      for (let i = 0; i < HEATMAP_POOL_CAP; i++) {
        heatmapTileInst.setMatrixAt(i, mZero);
        heatmapTileInst.setColorAt(i, cWhite);
      }
      heatmapTileInst.count = 0;
      heatmapTileInst.visible = false;
      heatmapTileInst.instanceMatrix.needsUpdate = true;
      if (heatmapTileInst.instanceColor) {
        heatmapTileInst.instanceColor.setUsage(THREE.DynamicDrawUsage);
        heatmapTileInst.instanceColor.needsUpdate = true;
      }
      scene.add(heatmapTileInst);

      heatmapRingInst = new THREE.InstancedMesh(GEO.heatmapRing, MAT.heatmapRing, HEATMAP_POOL_CAP);
      heatmapRingInst.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      heatmapRingInst.frustumCulled = false;
      heatmapRingInst.userData.ptIgnore = true;
      for (let i = 0; i < HEATMAP_POOL_CAP; i++) {
        heatmapRingInst.setMatrixAt(i, mZero);
        heatmapRingInst.setColorAt(i, cWhite);
      }
      heatmapRingInst.count = 0;
      heatmapRingInst.visible = false;
      heatmapRingInst.instanceMatrix.needsUpdate = true;
      if (heatmapRingInst.instanceColor) {
        heatmapRingInst.instanceColor.setUsage(THREE.DynamicDrawUsage);
        heatmapRingInst.instanceColor.needsUpdate = true;
      }
      scene.add(heatmapRingInst);

      stampGhostInst = new THREE.InstancedMesh(GEO.unitBox, MAT.stampGhost, STAMP_GHOST_CAP);
      stampGhostInst.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      stampGhostInst.frustumCulled = false;
      stampGhostInst.userData.ptIgnore = true;
      for (let i = 0; i < STAMP_GHOST_CAP; i++) {
        stampGhostInst.setMatrixAt(i, mZero);
        stampGhostInst.setColorAt(i, cWhite);
      }
      stampGhostInst.count = 0;
      stampGhostInst.visible = false;
      stampGhostInst.instanceMatrix.needsUpdate = true;
      if (stampGhostInst.instanceColor) {
        stampGhostInst.instanceColor.setUsage(THREE.DynamicDrawUsage);
        stampGhostInst.instanceColor.needsUpdate = true;
      }
      scene.add(stampGhostInst);
    }

    function getSelectedStampId() {
      if (typeof selectedTool === "string" && selectedTool.indexOf("stamp:") === 0) {
        return selectedTool.slice(6);
      }
      return null;
    }

    function hideStampGhost() {
      lastStampPreview = null;
      if (stampGhostInst) {
        stampGhostInst.visible = false;
        stampGhostInst.count = 0;
      }
      const tip = document.getElementById("fStampCursorTip");
      if (tip) tip.classList.add("hidden");
    }

    function updateStampGhostPreview(stampId, tx, tz, dir, screenX, screenY) {
      if (!stampGhostInst || !factoryState || viewMode !== "blueprint") {
        hideStampGhost();
        return null;
      }
      const simS = getSimState();
      const check = FSIM.canPlaceBlueprintStamp(factoryState, stampId, tx, tz, dir, simS);
      if (!check.stamp) {
        hideStampGhost();
        return null;
      }
      const count = Math.min(STAMP_GHOST_CAP, check.tiles.length);
      for (let i = 0; i < count; i++) {
        const t = check.tiles[i];
        const isConv = t.type === "conveyor";
        hmDummy.position.set(t.x + 0.5, isConv ? 0.44 : 0.72, t.z + 0.5);
        hmDummy.rotation.set(0, DIR_ROT_Y[t.dir], 0);
        hmDummy.scale.set(0.92, isConv ? 0.88 : 1.44, 0.92);
        hmDummy.updateMatrix();
        stampGhostInst.setMatrixAt(i, hmDummy.matrix);
        hmColor.setHex(t.clear ? 0x38c98a : 0xe05a4f);
        stampGhostInst.setColorAt(i, hmColor);
      }
      stampGhostInst.count = count;
      stampGhostInst.visible = count > 0;
      stampGhostInst.instanceMatrix.needsUpdate = true;
      if (stampGhostInst.instanceColor) stampGhostInst.instanceColor.needsUpdate = true;

      lastStampPreview = { stampId: stampId, x: tx, z: tz, dir: dir, check: check };

      const tip = document.getElementById("fStampCursorTip");
      if (tip) {
        const ci = check.costInfo;
        const discTxt = ci && ci.discountPct > 0 ? (" (-" + ci.discountPct + "% Robotics)") : "";
        const costTxt = "$" + (ci ? ci.effectiveCost.toLocaleString() : "0") + discTxt;
        const statusTxt = check.ok
          ? ("CLEAR (" + check.tiles.length + " tiles) | Click to Stamp")
          : ("BLOCKED (" + check.blockedCount + " tile conflict)");
        tip.className = "fStampTip " + (check.ok ? "clear" : "blocked");
        tip.innerHTML =
          '<div class="fStampTipTitle">' + check.stamp.name + ' [' + check.stamp.dims + ' | ' + FSIM.DIR_NAMES[dir] + ']</div>' +
          '<div class="fStampTipMeta">' + statusTxt + '</div>' +
          '<div class="fStampTipCost">CapEx: ' + costTxt + '</div>';
        let lx = typeof screenX === "number" ? screenX + 18 : Math.round(window.innerWidth * 0.5 + 18);
        let ly = typeof screenY === "number" ? screenY - 18 : Math.round(window.innerHeight * 0.5 - 24);
        lx = Math.max(12, Math.min(window.innerWidth - 265, lx));
        ly = Math.max(92, Math.min(window.innerHeight - 165, ly));
        tip.style.left = lx + "px";
        tip.style.top = ly + "px";
      }
      return check;
    }

    function shortMachineTag(type) {
      if (type === "billet_feeder") return "FEED";
      if (type === "cnc_mill") return "CNC";
      if (type === "swiss_lathe") return "SWISS";
      if (type === "wash_anodize") return "WASH";
      if (type === "assembly_cell") return "ASM";
      if (type === "leak_tester") return "LEAK";
      if (type === "buffer_bin") return "BUF";
      if (type === "palletizer") return "PAL";
      return "STN";
    }

    function updateHeatmapBanner(stats) {
      const banner = document.getElementById("fBottleneckBanner");
      if (!banner) return;
      if (!heatmapEnabled || !stats) {
        banner.classList.add("hidden");
        return;
      }
      banner.classList.remove("hidden");
      const diagText = stats.topBottleneck
        ? stats.topBottleneck.advice
        : "Balanced Flow: All plant stations operating smoothly within target envelope.";
      const diagCls = stats.topBottleneck
        ? (stats.topBottleneck.flowState === "worn" ? "worn" : "bottleneck")
        : "optimal";
      const focusHtml = stats.topBottleneck
        ? '<button type="button" class="fHmFocusBtn" id="fHmFocusTop">Inspect #' + stats.topBottleneck.id + '</button>'
        : "";
      banner.innerHTML = [
        '<div class="fHmRow">',
        '  <div class="fHmLegend">',
        '    <span class="fHmChip starved"><i class="fHmDot starved"></i>Starved ' + stats.starvedCount + '</span>',
        '    <span class="fHmChip optimal"><i class="fHmDot optimal"></i>Optimal ' + stats.optimalCount + '</span>',
        '    <span class="fHmChip bottleneck"><i class="fHmDot bottleneck"></i>Bottleneck ' + stats.bottleneckCount + '</span>',
        '    <span class="fHmChip worn"><i class="fHmDot worn"></i>Worn ' + stats.wornCount + '</span>',
        '    <span class="fHmStat">Avg Util ' + Math.round(stats.avgUtilization) + '% | Health ' + Math.round(stats.avgHealth) + '%</span>',
        '  </div>',
        '  <div class="fHmDiag ' + diagCls + '">',
        '    <span>' + diagText + '</span>',
        '    ' + focusHtml,
        '  </div>',
        '</div>'
      ].join("");

      const focusBtn = document.getElementById("fHmFocusTop");
      if (focusBtn && stats.topBottleneck) {
        const targetId = stats.topBottleneck.id;
        focusBtn.addEventListener("click", function () {
          selectedMachineId = targetId;
          playSfx("sfx_metal_pick");
          renderInspector();
        });
      }
    }

    function updateHeatmapVisuals(elapsed) {
      const heatmapOff = !heatmapEnabled || !factoryState;
      if (heatmapOff && heatmapHiddenApplied) return;
      heatmapHiddenApplied = heatmapOff;
      const overlay = document.getElementById("fHeatmapOverlay");
      if (!heatmapEnabled || !factoryState) {
        if (heatmapTileInst) { heatmapTileInst.visible = false; heatmapTileInst.count = 0; }
        if (heatmapRingInst) { heatmapRingInst.visible = false; heatmapRingInst.count = 0; }
        if (overlay) {
          overlay.classList.add("hidden");
          for (let i = 0; i < heatmapBadgePool.length; i++) {
            heatmapBadgePool[i].style.display = "none";
          }
        }
        return;
      }

      const isBp = viewMode === "blueprint";
      if (isBp && camera) camera.updateMatrixWorld();
      const pulse = 0.5 + 0.5 * Math.sin(elapsed * 5.4);
      let tileCount = 0;
      let ringCount = 0;
      let badgeIdx = 0;
      const maxBadges = factoryState.stage >= 5 ? 36 : 48;
      const vw = window.innerWidth;
      const vh = window.innerHeight;

      if (overlay) overlay.classList.toggle("hidden", !isBp);

      for (let i = 0; i < factoryState.machineIds.length; i++) {
        const m = factoryState.machines[factoryState.machineIds[i]];
        if (!m || m.type === "conveyor") continue;
        const fs = m.flowState || "optimal";
        let hex = 0x24e08a; // Emerald Optimal
        if (fs === "starved") hex = 0x3b9eff; // Blue Starved
        else if (fs === "bottleneck") hex = 0xf5a623; // Amber Bottleneck
        else if (fs === "worn") hex = 0xff3d36; // Crimson Worn

        if (isBp && heatmapTileInst && tileCount < HEATMAP_POOL_CAP) {
          const padScale = (fs === "worn" || fs === "bottleneck") ? (0.98 + pulse * 0.08) : 0.96;
          hmDummy.position.set(m.x + 0.5, 0.048, m.z + 0.5);
          hmDummy.rotation.set(0, 0, 0);
          hmDummy.scale.set(padScale, 1, padScale);
          hmDummy.updateMatrix();
          heatmapTileInst.setMatrixAt(tileCount, hmDummy.matrix);
          hmColor.setHex(hex);
          heatmapTileInst.setColorAt(tileCount, hmColor);
          tileCount++;

          // Screen-space projected utilization & health bar badge on CAD grid
          if (overlay && camera && badgeIdx < maxBadges) {
            hmProj.set(m.x + 0.5, 1.55, m.z + 0.5);
            hmProj.project(camera);
            if (hmProj.z > -1 && hmProj.z < 1) {
              const sx = (hmProj.x * 0.5 + 0.5) * vw;
              const sy = (-hmProj.y * 0.5 + 0.5) * vh;
              if (sx > 28 && sx < vw - 28 && sy > 96 && sy < vh - 122) {
                let el = heatmapBadgePool[badgeIdx];
                if (!el) {
                  el = document.createElement("div");
                  el.className = "fHmBadge";
                  el.innerHTML = '<div class="fHmBadgeTop"><span class="fHmTag"></span><b class="fHmPct"></b></div><div class="fHmBar"><div class="fHmBarFill"></div></div>';
                  overlay.appendChild(el);
                  heatmapBadgePool.push(el);
                }
                const hp = Math.round(typeof m.health === "number" ? m.health : 100);
                const util = Math.round(typeof m.utilization === "number" ? m.utilization : 0);
                el.style.display = "block";
                el.style.transform = "translate3d(" + Math.round(sx) + "px," + Math.round(sy) + "px,0) translate(-50%,-50%)";
                el.className = "fHmBadge " + fs;
                el.firstChild.firstChild.textContent = shortMachineTag(m.type);
                el.firstChild.lastChild.textContent = fs === "worn" ? (hp + "% HP") : (util + "%");
                const fill = el.lastChild.firstChild;
                fill.style.width = hp + "%";
                fill.className = "fHmBarFill " + (hp < 25 ? "crit" : hp < 60 ? "warn" : "ok");
                badgeIdx++;
              }
            }
          }
        } else if (!isBp && heatmapRingInst && ringCount < HEATMAP_POOL_CAP) {
          // On 3D Factory Floor: highlight bottleneck, worn, and starved hotspots with emissive floor rings
          if (fs === "worn" || fs === "bottleneck" || fs === "starved") {
            const ringScale = fs === "worn"
              ? (1.06 + pulse * 0.16)
              : fs === "bottleneck"
                ? (1.02 + pulse * 0.12)
                : 0.94;
            hmDummy.position.set(m.x + 0.5, 0.036, m.z + 0.5);
            hmDummy.rotation.set(0, elapsed * (fs === "worn" ? 1.8 : 0.8), 0);
            hmDummy.scale.set(ringScale, 1, ringScale);
            hmDummy.updateMatrix();
            heatmapRingInst.setMatrixAt(ringCount, hmDummy.matrix);
            hmColor.setHex(hex);
            heatmapRingInst.setColorAt(ringCount, hmColor);
            ringCount++;
          }
        }
      }

      if (heatmapTileInst) {
        heatmapTileInst.count = tileCount;
        heatmapTileInst.visible = isBp && tileCount > 0;
        if (tileCount > 0) {
          heatmapTileInst.instanceMatrix.needsUpdate = true;
          if (heatmapTileInst.instanceColor) heatmapTileInst.instanceColor.needsUpdate = true;
        }
      }
      if (heatmapRingInst) {
        heatmapRingInst.count = ringCount;
        heatmapRingInst.visible = !isBp && ringCount > 0;
        if (ringCount > 0) {
          heatmapRingInst.instanceMatrix.needsUpdate = true;
          if (heatmapRingInst.instanceColor) heatmapRingInst.instanceColor.needsUpdate = true;
        }
      }
      for (let i = badgeIdx; i < heatmapBadgePool.length; i++) {
        heatmapBadgePool[i].style.display = "none";
      }
    }

    // ===================== GPU-Instanced 5,000-Part Pipeline + Visual R&D Gen Switching =====================
    function initPartInstancedPools() {
      partPools = [];
      const gen = factoryState ? (factoryState.productGen || 1) : 1;
      activeProductGen = gen;
      const st3Geo = gen === 3 ? GEO.partStage3Gen3 : gen === 2 ? GEO.partStage3Gen2 : GEO.partStage3Gen1;
      const st3Mat = gen === 3 ? MAT.partStage3Gen3 : gen === 2 ? MAT.partStage3Gen2 : MAT.partStage3Gen1;
      const geos = [GEO.partStage0, GEO.partStage1, GEO.partStage2, st3Geo];
      const mats = [MAT.partStage0, MAT.partStage1, MAT.partStage2, st3Mat];
      for (let s = 0; s < 4; s++) {
        const im = new THREE.InstancedMesh(geos[s], mats[s], FSIM.MAX_PARTS);
        im.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
        im.frustumCulled = false;
        im.count = 0;
        scene.add(im);
        partPools.push(im);
      }

      // Dedicated 1-draw-call glowing cyan sensor LED overlay for Gen 3 EV Smart Manifolds
      partStage3LedPool = new THREE.InstancedMesh(GEO.partStage3Gen3Led, MAT.partStage3Gen3Led, FSIM.MAX_PARTS);
      partStage3LedPool.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      partStage3LedPool.frustumCulled = false;
      partStage3LedPool.count = 0;
      partStage3LedPool.visible = (activeProductGen === 3);
      scene.add(partStage3LedPool);
    }

    function applyProductGenVisuals(gen) {
      const targetGen = Math.max(1, Math.min(3, Math.round(gen || 1)));
      activeProductGen = targetGen;
      if (partPools.length >= 4 && GEO && MAT) {
        partPools[3].geometry = targetGen === 3 ? GEO.partStage3Gen3 : targetGen === 2 ? GEO.partStage3Gen2 : GEO.partStage3Gen1;
        partPools[3].material = targetGen === 3 ? MAT.partStage3Gen3 : targetGen === 2 ? MAT.partStage3Gen2 : MAT.partStage3Gen1;
      }
      if (partStage3LedPool) {
        partStage3LedPool.visible = (targetGen === 3);
      }
      updateProductGenHud();
    }

    function setProductGen(gen, silent) {
      if (!factoryState) return null;
      const res = FSIM.setProductGen(factoryState, gen, { manual: true });
      applyProductGenVisuals(res.spec.gen);
      syncInstancedParts();
      const tel = FSIM.getTelemetry(factoryState, getSimState());
      updateAndonBoard(tel);
      updateHudTelemetry(tel);
      onSimStateDelta({ cashDelta: 0 });
      if (!silent) playSfx("sfx_ui_click");
      return res.spec;
    }

    // Zero-allocation tight loop writing exact world matrices directly into InstancedMesh Float32Arrays
    function syncInstancedParts() {
      const pool = factoryState.parts;
      const counts = partCountsScratch;
      const arrays = partArraysScratch;
      for (let s = 0; s < 4; s++) {
        counts[s] = 0;
        arrays[s] = partPools[s].instanceMatrix.array;
      }
      const ledArr = (partStage3LedPool && activeProductGen === 3) ? partStage3LedPool.instanceMatrix.array : null;

      for (let i = 0; i < pool.highWater; i++) {
        if (!pool.active[i]) continue;
        const st = pool.stage[i];
        const idx = counts[st];
        if (idx >= FSIM.MAX_PARTS) continue;
        counts[st] = idx + 1;

        const dir = pool.dir[i];
        const c = DIR_COS[dir];
        const sn = DIR_SIN[dir];
        const o = idx * 16;
        const arr = arrays[st];

        arr[o]      = c;    arr[o + 1]  = 0; arr[o + 2]  = -sn; arr[o + 3]  = 0;
        arr[o + 4]  = 0;    arr[o + 5]  = 1; arr[o + 6]  = 0;   arr[o + 7]  = 0;
        arr[o + 8]  = sn;   arr[o + 9]  = 0; arr[o + 10] = c;   arr[o + 11] = 0;
        arr[o + 12] = pool.x[i];
        arr[o + 13] = pool.y[i];
        arr[o + 14] = pool.z[i];
        arr[o + 15] = 1;

        if (st === 3 && ledArr) {
          for (let m = 0; m < 16; m++) ledArr[o + m] = arr[o + m];
        }
      }

      // Upload only the live slice of each 5,000-slot pool instead of the whole buffer
      for (let s = 0; s < 4; s++) {
        const im = partPools[s];
        im.count = counts[s];
        im.instanceMatrix.clearUpdateRanges();
        if (counts[s] > 0) {
          im.instanceMatrix.addUpdateRange(0, counts[s] * 16);
          im.instanceMatrix.needsUpdate = true;
        }
      }
      if (partStage3LedPool) {
        partStage3LedPool.count = activeProductGen === 3 ? counts[3] : 0;
        if (activeProductGen === 3 && counts[3] > 0) {
          partStage3LedPool.instanceMatrix.clearUpdateRanges();
          partStage3LedPool.instanceMatrix.addUpdateRange(0, counts[3] * 16);
          partStage3LedPool.instanceMatrix.needsUpdate = true;
        }
      }
    }

    // ===================== GPU-Instanced Live Machining & Welding Sparks (1 Draw Call, Zero GC!) =====================
    function initSparkPool() {
      sparkMesh = new THREE.InstancedMesh(GEO.sparkGeo, MAT.sparkMat, SPARK_CAPACITY);
      sparkMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      sparkMesh.frustumCulled = false;
      sparkMesh.userData.ptIgnore = true;

      // Pre-allocate instanceColor buffer once so updateSparks does zero allocations
      const cInit = new THREE.Color(0xffd466);
      const mZero = new THREE.Matrix4().makeScale(0, 0, 0);
      for (let i = 0; i < SPARK_CAPACITY; i++) {
        sparkLife[i] = 0;
        sparkMaxLife[i] = 0.4;
        sparkMesh.setMatrixAt(i, mZero);
        sparkMesh.setColorAt(i, cInit);
      }
      sparkMesh.instanceMatrix.needsUpdate = true;
      if (sparkMesh.instanceColor) sparkMesh.instanceColor.needsUpdate = true;
      scene.add(sparkMesh);
    }

    function spawnSparkBurst(em, count, speedScale, cutY) {
      const fY = typeof em.floorY === "number" ? em.floorY : 0.88;
      const contactY = typeof cutY === "number" ? cutY : em.y;
      for (let k = 0; k < count; k++) {
        const i = sparkCursor;
        sparkCursor = (sparkCursor + 1) % SPARK_CAPACITY;
        const ang = sparkRand() * Math.PI * 2;
        // Compact realistic CNC cutting spray originating strictly at live spindle tool-workpiece contact point (0, cutY, 0)!
        const elev = (0.12 + sparkRand() * 0.56) * speedScale;
        const horiz = (0.24 + sparkRand() * 0.68) * speedScale;
        sparkPx[i] = Math.max(em.minX + 0.02, Math.min(em.maxX - 0.02, em.x + (sparkRand() - 0.5) * 0.014));
        sparkPy[i] = Math.max(em.minY + 0.02, Math.min(em.maxY - 0.02, contactY + (sparkRand() - 0.5) * 0.008));
        sparkPz[i] = Math.max(em.minZ + 0.02, Math.min(em.maxZ - 0.02, em.z + (sparkRand() - 0.5) * 0.014));
        sparkVx[i] = Math.cos(ang) * horiz;
        sparkVy[i] = elev;
        sparkVz[i] = Math.sin(ang) * horiz;
        const ml = 0.08 + sparkRand() * 0.10;
        sparkMaxLife[i] = ml;
        sparkLife[i] = ml;
        sparkFloorY[i] = fY;
        sparkMinX[i] = em.minX;
        sparkMaxX[i] = em.maxX;
        sparkMinY[i] = em.minY;
        sparkMaxY[i] = em.maxY;
        sparkMinZ[i] = em.minZ;
        sparkMaxZ[i] = em.maxZ;
      }
    }

    function updateSparks(dt) {
      if (!sparkMesh) return;

      // Emit strictly enclosed tungsten sparks ONLY during exact active spindle-workpiece engagement (zero mid-air sparks while retracted!)
      const eLen = sparkEmitters.length;
      if (eLen > 0) {
        const stride = eLen > 12 ? 2 : 1;
        for (let e = 0; e < eLen; e += stride) {
          const em = sparkEmitters[e];
          const m = factoryState.machines[em.id];
          if (!m || m.status !== "running") continue;
          if (em.kind === "cnc") {
            if (m.cncCutting === true && sparkRand() < dt * 42) {
              spawnSparkBurst(em, 4, 0.92, m.cncCutY);
            }
          }
        }
      }

      // Tight localized CNC chamber worklight bounce (1.08m range -> strictly inside CNC glass, zero yellow spill onto conveyor manifolds!)
      for (let w = 0; w < cncWorkLights.length; w++) {
        const wl = cncWorkLights[w];
        const m = factoryState.machines[wl.id];
        if (m && m.status === "running" && m.cncCutting === true) {
          const pulse = 0.85 + sparkRand() * 0.55;
          wl.light.intensity = wl.baseIntensity * (1.06 + pulse * 0.24);
          wl.light.color.setRGB(1.0, 0.92 + pulse * 0.03, 0.82 + pulse * 0.05);
        } else {
          wl.light.intensity = wl.baseIntensity * 0.88;
          wl.light.color.setRGB(0.95, 0.97, 1.0);
        }
      }

      const mArr = sparkMesh.instanceMatrix.array;
      const cArr = sparkMesh.instanceColor ? sparkMesh.instanceColor.array : null;
      let anyAlive = false;

      for (let i = 0; i < SPARK_CAPACITY; i++) {
        const o = i * 16;
        const life = sparkLife[i];
        if (life <= 0) {
          mArr[o] = 0; mArr[o + 5] = 0; mArr[o + 10] = 0;
          continue;
        }
        anyAlive = true;
        const nextLife = life - dt;
        sparkLife[i] = nextLife;
        if (nextLife <= 0) {
          mArr[o] = 0; mArr[o + 5] = 0; mArr[o + 10] = 0;
          continue;
        }

        // Parabolic gravity + strict 3D CNC work-chamber enclosure containment (NEVER escapes glass door!)
        sparkVy[i] -= 9.81 * dt;
        let px = sparkPx[i] + sparkVx[i] * dt;
        let py = sparkPy[i] + sparkVy[i] * dt;
        let pz = sparkPz[i] + sparkVz[i] * dt;

        const minX = sparkMinX[i];
        const maxX = sparkMaxX[i];
        const minY = Math.max(sparkFloorY[i] || 0.88, sparkMinY[i]);
        const maxY = sparkMaxY[i];
        const minZ = sparkMinZ[i];
        const maxZ = sparkMaxZ[i];

        if (py <= minY) {
          py = minY;
          sparkVy[i] = Math.abs(sparkVy[i]) * 0.36;
          sparkVx[i] *= 0.72;
          sparkVz[i] *= 0.72;
        } else if (py >= maxY) {
          py = maxY;
          sparkVy[i] = -Math.abs(sparkVy[i]) * 0.30;
        }
        if (px < minX) {
          px = minX;
          sparkVx[i] = Math.abs(sparkVx[i]) * 0.35;
          sparkLife[i] *= 0.65;
        } else if (px > maxX) {
          px = maxX;
          sparkVx[i] = -Math.abs(sparkVx[i]) * 0.35;
          sparkLife[i] *= 0.65;
        }
        if (pz < minZ) {
          pz = minZ;
          sparkVz[i] = Math.abs(sparkVz[i]) * 0.35;
          sparkLife[i] *= 0.65;
        } else if (pz > maxZ) {
          pz = maxZ;
          sparkVz[i] = -Math.abs(sparkVz[i]) * 0.35;
          sparkLife[i] *= 0.65;
        }

        sparkPx[i] = px;
        sparkPy[i] = py;
        sparkPz[i] = pz;

        // Orient tapered tungsten streak along velocity vector & clamp length inside chamber margin!
        const vx = sparkVx[i];
        const vy = sparkVy[i];
        const vz = sparkVz[i];
        const spd = Math.hypot(vx, vy, vz) || 0.001;
        const zx = vx / spd;
        const zy = vy / spd;
        const zz = vz / spd;

        let xx = -zz;
        let xy = 0;
        let xz = zx;
        let xLen = Math.hypot(xx, xz);
        if (xLen < 0.001) { xx = 1; xz = 0; xLen = 1; }
        xx /= xLen; xz /= xLen;

        const yx = zy * xz - zz * xy;
        const yy = zz * xx - zx * xz;
        const yz = zx * xy - zy * xx;

        const t = nextLife / sparkMaxLife[i];
        // Compact velocity-stretched hairline tungsten streak (<= 0.088m total length -> strictly behind polycarbonate glass!)
        const streakLen = Math.max(0.45, Math.min(1.60, spd * 0.65)) * (0.45 + 0.55 * t);
        const thick = 0.72 + 0.60 * t;

        mArr[o]      = xx * thick;     mArr[o + 1]  = xy * thick;     mArr[o + 2]  = xz * thick;     mArr[o + 3]  = 0;
        mArr[o + 4]  = yx * thick;     mArr[o + 5]  = yy * thick;     mArr[o + 6]  = yz * thick;     mArr[o + 7]  = 0;
        mArr[o + 8]  = zx * streakLen; mArr[o + 9]  = zy * streakLen; mArr[o + 10] = zz * streakLen; mArr[o + 11] = 0;
        mArr[o + 12] = px;
        mArr[o + 13] = py;
        mArr[o + 14] = pz;
        mArr[o + 15] = 1;

        // Incandescent white-gold core -> molten amber-orange -> deep cooling ember fade
        if (cArr) {
          const co = i * 3;
          cArr[co]     = 1.0;
          cArr[co + 1] = 0.32 + t * 0.62;
          cArr[co + 2] = t > 0.55 ? (t - 0.55) * 1.45 : 0.04;
        }
      }

      if (anyAlive) {
        sparkMesh.instanceMatrix.needsUpdate = true;
        if (sparkMesh.instanceColor) sparkMesh.instanceColor.needsUpdate = true;
      }
    }

    // ===================== Hyper-Detailed 3D Industrial Machine Builders =====================
    function addStackLight(group, x, y, z) {
      const pole = new THREE.Mesh(GEO.poleCyl, MAT.steelDark);
      pole.position.set(x, y + 0.23, z);
      group.add(pole);

      const beacon = new THREE.Mesh(GEO.beaconCyl, MAT.lightGreen);
      beacon.position.set(x, y + 0.48, z);
      group.add(beacon);

      const cap = new THREE.Mesh(GEO.beaconCyl, MAT.steelDark);
      cap.scale.set(1.06, 0.25, 1.06);
      cap.position.set(x, y + 0.56, z);
      group.add(cap);
      return beacon;
    }

    function addOilDripUnderMachine(group) {
      const drip = new THREE.Mesh(GEO.unitPlane, MAT.oilDecal);
      drip.rotation.x = -Math.PI / 2;
      drip.scale.set(1.42, 1.24, 1);
      drip.position.set(0.04, 0.009, 0.22);
      group.add(drip);
    }

    function addContactAoDecal(group, sx, sz, isRound) {
      const ao = new THREE.Mesh(GEO.unitPlane, isRound ? MAT.contactAoRound : MAT.contactAoRect);
      ao.rotation.x = -Math.PI / 2;
      ao.scale.set(sx, sz, 1);
      ao.position.set(0, 0.008, 0);
      group.add(ao);
    }

    function findFirstMesh(obj) {
      if (!obj) return null;
      if (obj.isMesh) return obj;
      let hit = null;
      obj.traverse(function (c) {
        if (!hit && c.isMesh) hit = c;
      });
      return hit;
    }

    function calibrateFactoryGlbMaterials(glb) {
      if (!glb || (glb.userData && glb.userData.r4MaterialsCalibrated)) return;
      glb.userData = glb.userData || {};
      glb.userData.r4MaterialsCalibrated = true;
      const ldApi = typeof window !== "undefined" ? window.EPIPHANY_LOOKDEV : null;
      const upgradedMap = new Map();
      const calibrateOne = function (m) {
        if (!m) return m;
        if (upgradedMap.has(m)) return upgradedMap.get(m);
        let out = m;
        const nm = (m.name || "").toLowerCase();
        if (nm.indexOf("glass_dock_frosted") !== -1) {
          // Grime-rimmed translucent wired-glass Michigan daylight pane (never blown-out flat solid white!)
          m.transparent = false;
          m.opacity = 1.0;
          m.depthWrite = true;
          if (m.color) m.color.setHex(0xe6eff8);
          if (m.emissive) m.emissive.setHex(0xcfe0f2);
          m.emissiveIntensity = 0.54;
          m.roughness = 0.44;
          m.metalness = 0.04;
          m.envMapIntensity = 0.52;
          m.needsUpdate = true;
        } else if (nm.indexOf("glass_cnc_window") !== -1) {
          // Tempered CNC safety window: Three.js r147 physical Fresnel IOR 1.52 + clearcoat specular (zero mega-line FPS hit)
          if (ldApi && ldApi.upgradeStandardToPhysical) {
            out = ldApi.upgradeStandardToPhysical(THREE, m, {
              ior: 1.52,
              roughness: 0.05,
              metalness: 0.06,
              clearcoat: 1.0,
              clearcoatRoughness: 0.03,
              reflectivity: 1.0,
              specularIntensity: 1.0,
              transparent: true,
              opacity: 0.24,
              depthWrite: false,
              envMapIntensity: 1.55
            });
          } else {
            m.transparent = true;
            m.opacity = 0.24;
            m.roughness = 0.05;
            m.metalness = 0.06;
            m.depthWrite = false;
            m.envMapIntensity = 1.55;
            m.needsUpdate = true;
          }
        } else if (nm.indexOf("glass_polycarb") !== -1) {
          // Polycarbonate CNC/Swiss safety shield: r147 physical IOR 1.58 optical specular + clearcoat sheen
          if (ldApi && ldApi.upgradeStandardToPhysical) {
            out = ldApi.upgradeStandardToPhysical(THREE, m, {
              ior: 1.58,
              roughness: 0.07,
              metalness: 0.06,
              clearcoat: 1.0,
              clearcoatRoughness: 0.04,
              reflectivity: 1.0,
              specularIntensity: 1.0,
              transparent: true,
              opacity: 0.28,
              depthWrite: false,
              envMapIntensity: 1.48
            });
          } else {
            m.transparent = true;
            m.opacity = 0.30;
            m.roughness = 0.08;
            m.metalness = 0.08;
            m.depthWrite = false;
            m.envMapIntensity = 1.35;
            m.needsUpdate = true;
          }
        } else if (nm.indexOf("conv_roller") !== -1) {
          // Gleaming bright satin galvanized/stainless steel conveyor rollers (#b2bac2, metalness 0.88, roughness 0.24)
          if (m.color) m.color.setHex(0xf4f7fa);
          m.roughness = 1.0;
          m.metalness = 1.0;
          m.envMapIntensity = 1.62;
          m.needsUpdate = true;
        } else if (nm.indexOf("frl_blue") !== -1) {
          // Industrial muted SMC steel-blue FRL regulator housing (#2c5878, roughness 0.42)
          m.roughness = 0.42;
          m.metalness = 0.18;
          m.envMapIntensity = 0.72;
          m.needsUpdate = true;
        } else if (nm.indexOf("wash_chamber_light") !== -1) {
          m.emissiveIntensity = 0.42;
          m.envMapIntensity = 0.28;
          m.needsUpdate = true;
        } else if (nm.indexOf("pvc_curtain") !== -1) {
          // Ultra-smooth glossy clear-smoky vinyl strip curtain (alphaMode BLEND, r147 IOR 1.54 clearcoat gloss, opacity 0.38, zero noise!)
          if (ldApi && ldApi.upgradeStandardToPhysical) {
            out = ldApi.upgradeStandardToPhysical(THREE, m, {
              ior: 1.54,
              roughness: 0.12,
              metalness: 0.02,
              clearcoat: 0.94,
              clearcoatRoughness: 0.06,
              reflectivity: 0.95,
              specularIntensity: 1.0,
              transparent: true,
              opacity: 0.38,
              alphaTest: 0.0,
              alphaMap: null,
              side: THREE.DoubleSide,
              depthWrite: false,
              envMapIntensity: 1.38
            });
          }
          out.transparent = true;
          m.opacity = 0.38;
          out.opacity = 0.38;
          m.alphaTest = 0.0;
          out.alphaTest = 0.0;
          m.alphaMap = null;
          out.alphaMap = null;
          out.side = THREE.DoubleSide;
          out.depthWrite = false;
          out.needsUpdate = true;
        } else if (nm.indexOf("safety_yellow_scuffed") !== -1) {
          // Scuffed matte safety-yellow powder-coated steel bollards (zero plastic clearcoat glare!)
          m.roughness = 1.0;
          m.metalness = 1.0;
          m.envMapIntensity = 0.72;
          m.needsUpdate = true;
        } else if (nm.indexOf("agv_yellow") !== -1) {
          // Clean industrial powder-coated safety-yellow AGV sheet metal (roughness 0.36 via ORM)
          m.roughness = 1.0;
          m.metalness = 1.0;
          m.envMapIntensity = 0.94;
          m.needsUpdate = true;
        } else if (nm.indexOf("dock_bumper_rubber") !== -1) {
          // Matte textured laminated black recycled rubber dock bumpers
          m.roughness = 1.0;
          m.metalness = 1.0;
          if (m.normalScale && m.normalScale.set) m.normalScale.set(0.85, 0.85);
          m.envMapIntensity = 0.42;
          m.needsUpdate = true;
        } else if (nm.indexOf("glass_lidar") !== -1) {
          // Dark recessed optical polycarbonate AGV LiDAR sensor lens
          m.roughness = 0.04;
          m.metalness = 0.14;
          m.opacity = 0.86;
          m.envMapIntensity = 1.15;
          m.needsUpdate = true;
        } else if (nm.indexOf("stainless_patina") !== -1) {
          // Authentic cool-neutral brushed 316 stainless steel (#bfc6cc, metalness 0.90, roughness 0.28, zero olive-brown tint!)
          if (m.color) m.color.setHex(0xedf2f7);
          m.metalness = 1.0;
          m.roughness = 1.0;
          if (m.normalScale && m.normalScale.set) m.normalScale.set(0.14, 0.14);
          m.envMapIntensity = 1.42;
          m.needsUpdate = true;
        } else if (nm.indexOf("mat_ph_") !== -1) {
          // Real CC0 Poly Haven photogrammetry metallic shop props (tool chest, utility cart, hand truck, power box)
          m.envMapIntensity = 1.08;
          m.needsUpdate = true;
        } else if (nm.indexOf("dock_door_galv") !== -1) {
          if (m.normalScale && m.normalScale.set) m.normalScale.set(0.16, 0.16);
          m.envMapIntensity = 0.72;
          m.needsUpdate = true;
        } else if (nm.indexOf("rubber_wet") !== -1) {
          m.roughness = 0.26;
          m.envMapIntensity = 0.78;
          m.needsUpdate = true;
        } else if (nm === "mat_stainless_brushed" || nm === "mat_stainless") {
          // Soft diffuse HDRI metallic bounce inside open recessed 316 stainless wash chamber
          m.envMapIntensity = 0.92;
          m.needsUpdate = true;
        } else if (nm.indexOf("machined_alum") !== -1) {
          // CNC face-milled 6061-T6 billet aluminum (crisp circular stepover toolpath normal + anisotropic roughness ORM!)
          if (m.color) m.color.setHex(0xeaf0f6);
          m.roughness = 1.0;
          m.metalness = 1.0;
          if (m.normalScale && m.normalScale.set) m.normalScale.set(0.36, 0.36);
          m.envMapIntensity = 1.54;
          m.needsUpdate = true;
        } else if (nm.indexOf("anodized_alum") !== -1) {
          // Bead-blasted satin anodized aluminum for robot gripper finger pads & actuator blocks
          m.roughness = 0.28;
          m.metalness = 0.88;
          m.envMapIntensity = 1.24;
          m.needsUpdate = true;
        } else if (nm.indexOf("festo_blue") !== -1) {
          // Festo cobalt-blue pneumatic PU tubing on 6-axis robot dress-pack
          m.roughness = 0.26;
          m.metalness = 0.04;
          m.envMapIntensity = 0.94;
          m.needsUpdate = true;
        } else if (nm.indexOf("locline_blue") !== -1 || nm.indexOf("locline_orange") !== -1) {
          // Articulated CNC Loc-Line segmented satin acetal coolant nozzles (rich color, zero specular bloom blowout!)
          m.roughness = 0.44;
          m.metalness = 0.04;
          m.envMapIntensity = 0.52;
          m.needsUpdate = true;
        } else if (nm.indexOf("polyamide_corrugated") !== -1) {
          // Corrugated black polyamide robotic dress-pack conduit
          m.roughness = 0.50;
          m.metalness = 0.06;
          if (m.normalScale && m.normalScale.set) m.normalScale.set(0.55, 0.55);
          m.envMapIntensity = 0.72;
          m.needsUpdate = true;
        }
        out.userData = out.userData || {};
        out.userData.sharedFactoryTemplate = true;
        upgradedMap.set(m, out);
        return out;
      };
      glb.traverse(function (o) {
        if (!o.isMesh || !o.material) return;
        if (Array.isArray(o.material)) {
          o.material = o.material.map(calibrateOne);
        } else {
          o.material = calibrateOne(o.material);
        }
      });
    }

    // Returns a per-mount copy of a factory_machines.glb node whose rigid bodies are merged per material.
    // Every clone of it shares those merged geometries, so identical machines batch into GPU instances.
    function getOptimizedTemplate(nodeName) {
      const glb = getFactoryMachinesGlb();
      if (!glb) return null;
      if (optimizedTemplates.has(nodeName)) return optimizedTemplates.get(nodeName);
      calibrateFactoryGlbMaterials(glb);
      const src = glb.getObjectByName(nodeName);
      let tpl = null;
      if (src) {
        tpl = src.clone(true);
        tpl.position.set(0, 0, 0);
        tpl.rotation.set(0, 0, 0);
        tpl.scale.set(1, 1, 1);
        const PERF = getPerfApi();
        if (PERF && PERF.mergeRigidBodies) {
          tpl.traverse(function (o) {
            if (o === tpl) return;
            if (DYNAMIC_PIVOT_NAMES[o.name] === 1) {
              o.userData.dynamic = true;
            } else if (/_beacon$/.test(o.name || "")) {
              // Andon beacons swap material by machine status: keep their meshes separate
              o.userData.noMerge = true;
            }
          });
          PERF.mergeRigidBodies(tpl, { THREE: THREE, trackGeo: trackGeo, depthProxyMaterial: getDepthProxyMat() });
        }
      }
      optimizedTemplates.set(nodeName, tpl);
      return tpl;
    }

    function cloneBlenderEquipment(nodeName) {
      const tpl = getOptimizedTemplate(nodeName);
      if (!tpl) return null;
      const clone = tpl.clone(true);
      clone.position.set(0, 0, 0);
      clone.rotation.set(0, 0, 0);
      clone.scale.set(1, 1, 1);
      return clone;
    }

    function buildBlenderMachine3D(m, g, anim) {
      let nodeName = null;
      if (m.type === "cnc_mill") nodeName = "mach_cnc";
      else if (m.type === "swiss_lathe") nodeName = "mach_swiss";
      else if (m.type === "wash_anodize") nodeName = "mach_wash";
      else if (m.type === "leak_tester") nodeName = "mach_leak";
      else if (m.type === "billet_feeder") nodeName = "mach_feeder";
      else if (m.type === "palletizer") nodeName = "mach_palletizer";
      else if (m.type === "buffer_bin") nodeName = "mach_buffer";
      else if (m.type === "assembly_cell" && (m.tier === 2 || m.tier === 3 || m.tier === 5)) nodeName = "mach_robot";
      if (!nodeName) return null;

      const clone = cloneBlenderEquipment(nodeName);
      if (!clone) return null;
      g.add(clone);
      blenderMachineCount++;

      let lightMesh = null;
      if (m.type === "cnc_mill") {
        addOilDripUnderMachine(g);
        const spindleZ = clone.getObjectByName("cnc_spindle_z");
        if (spindleZ) {
          anim.spindleZ = spindleZ;
          anim.spindleZBaseY = spindleZ.position.y;
        }
        const spindle = clone.getObjectByName("cnc_spindle");
        if (spindle) {
          anim.spindle = spindle;
          anim.spindleAxis = "y";
        }
        const trunnion = clone.getObjectByName("cnc_trunnion");
        if (trunnion) anim.trunnion = trunnion;
        const carousel = clone.getObjectByName("cnc_carousel");
        if (carousel) anim.carousel = carousel;
        lightMesh = findFirstMesh(clone.getObjectByName("cnc_beacon"));
      } else if (m.type === "swiss_lathe") {
        addOilDripUnderMachine(g);
        const spindle = clone.getObjectByName("swiss_spindle");
        if (spindle) {
          anim.spindle = spindle;
          anim.spindleAxis = "x";
        }
        lightMesh = findFirstMesh(clone.getObjectByName("swiss_beacon"));
      } else if (m.type === "wash_anodize") {
        addOilDripUnderMachine(g);
        lightMesh = findFirstMesh(clone.getObjectByName("wash_beacon"));
      } else if (m.type === "leak_tester") {
        const ram = clone.getObjectByName("leak_ram");
        if (ram) {
          anim.pressHead = ram;
          anim.pressBaseY = ram.position.y;
        }
        lightMesh = findFirstMesh(clone.getObjectByName("leak_beacon"));
      } else if (m.type === "billet_feeder") {
        const pusher = clone.getObjectByName("feeder_pusher");
        if (pusher) {
          anim.pusher = pusher;
          anim.pusherBaseX = pusher.position.x;
        }
        lightMesh = findFirstMesh(clone.getObjectByName("feeder_beacon"));
      } else if (m.type === "palletizer") {
        const head = clone.getObjectByName("pallet_head");
        if (head) {
          anim.palletHead = head;
          anim.palletHeadBaseY = head.position.y;
          anim.palletHeadBaseX = head.position.x;
        }
        lightMesh = findFirstMesh(clone.getObjectByName("pallet_beacon"));
      } else if (m.type === "buffer_bin") {
        const rotor = clone.getObjectByName("buffer_rotor");
        if (rotor) anim.rotor = rotor;
        lightMesh = findFirstMesh(clone.getObjectByName("buffer_beacon"));
      } else if (m.type === "assembly_cell") {
        const waist1 = clone.getObjectByName("robot_waist");
        const shoulder1 = waist1 ? waist1.getObjectByName("robot_shoulder") : null;
        const elbow1 = shoulder1 ? shoulder1.getObjectByName("robot_elbow") : null;
        const jawL1 = elbow1 ? elbow1.getObjectByName("robot_jaw_l") : null;
        const jawR1 = elbow1 ? elbow1.getObjectByName("robot_jaw_r") : null;
        anim.robots = [];
        if (waist1 && shoulder1 && elbow1) {
          anim.robots.push({
            waist: waist1,
            shoulder: shoulder1,
            elbow: elbow1,
            jawL: jawL1,
            jawR: jawR1,
            jawLBaseX: jawL1 ? jawL1.position.x : -0.050,
            jawRBaseX: jawR1 ? jawR1.position.x : 0.050,
            flash: null,
            mirror: false,
            baseYaw: 0
          });
        }

        if (m.tier === 2) {
          const cobotRing = new THREE.Mesh(GEO.boltRingCyl, MAT.steelLight);
          cobotRing.scale.set(1.85, 0.75, 1.85);
          cobotRing.position.set(0, 0.89, -0.30);
          g.add(cobotRing);
        } else if (m.tier === 5 && waist1) {
          // Grounded welded steel floor pedestal for the second Tier-5 mirrored 6-axis arm (zero floating turret!)
          const ped2Col = new THREE.Mesh(GEO.unitBox, MAT.castIron);
          ped2Col.scale.set(0.32, 0.96, 0.28);
          ped2Col.position.set(0, 0.48, 0.58);
          ped2Col.castShadow = true;
          g.add(ped2Col);
          const ped2Base = new THREE.Mesh(GEO.unitBox, MAT.castIron);
          ped2Base.scale.set(0.46, 0.05, 0.40);
          ped2Base.position.set(0, 0.025, 0.58);
          g.add(ped2Base);
          const ped2Flange = new THREE.Mesh(GEO.boltRingCyl, MAT.steelLight);
          ped2Flange.scale.set(1.75, 1.1, 1.75);
          ped2Flange.position.set(0, 0.98, 0.58);
          g.add(ped2Flange);

          const waist2 = waist1.clone(true);
          waist2.position.set(0, 1.07, 0.58);
          waist2.rotation.set(0, Math.PI, 0);
          g.add(waist2);
          const shoulder2 = waist2.getObjectByName("robot_shoulder");
          const elbow2 = shoulder2 ? shoulder2.getObjectByName("robot_elbow") : null;
          const jawL2 = elbow2 ? elbow2.getObjectByName("robot_jaw_l") : null;
          const jawR2 = elbow2 ? elbow2.getObjectByName("robot_jaw_r") : null;
          if (shoulder2 && elbow2) {
            anim.robots.push({
              waist: waist2,
              shoulder: shoulder2,
              elbow: elbow2,
              jawL: jawL2,
              jawR: jawR2,
              jawLBaseX: jawL2 ? jawL2.position.x : -0.050,
              jawRBaseX: jawR2 ? jawR2.position.x : 0.050,
              flash: null,
              mirror: true,
              baseYaw: Math.PI
            });
          }
        }
        lightMesh = findFirstMesh(clone.getObjectByName("robot_beacon"));
      }

      return { lightMesh: lightMesh };
    }

    function buildMachine3D(m) {
      const g = new THREE.Group();
      g.position.set(m.x + 0.5, 0, m.z + 0.5);
      g.rotation.y = DIR_ROT_Y[m.dir];
      g.userData.machineId = m.id;

      // Ground every machine onto the floor with a tight Contact-AO shadow decal strictly beneath its base (y = 0.008)!
      addContactAoDecal(g, 1.08, 1.06, false);

      const anim = {};
      let lightMesh = null;

      // Prefer Blender photorealistic beveled PBR equipment (shared zero-leak GLB templates)
      const blenderRes = buildBlenderMachine3D(m, g, anim);
      if (blenderRes) {
        lightMesh = blenderRes.lightMesh;
      } else if (m.type === "billet_feeder") {
        // Heavy cast-iron base + textured panel + billet magazine + hydraulic pusher
        const base = new THREE.Mesh(GEO.unitBox, MAT.swissBody);
        base.scale.set(0.92, 0.84, 0.88);
        base.position.y = 0.42;
        base.castShadow = true;
        g.add(base);

        const chute = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
        chute.scale.set(0.34, 0.14, 0.72);
        chute.position.set(0.35, 0.88, 0);
        g.add(chute);

        const mag = new THREE.Mesh(GEO.unitBox, MAT.hazard);
        mag.scale.set(0.46, 0.78, 0.68);
        mag.position.set(-0.18, 1.22, 0);
        g.add(mag);

        for (let b = 0; b < 4; b++) {
          const bil = new THREE.Mesh(GEO.unitBox, MAT.chrome);
          bil.scale.set(0.36, 0.10, 0.54);
          bil.position.set(-0.18, 0.96 + b * 0.15, 0);
          g.add(bil);
        }

        const pusher = new THREE.Mesh(GEO.unitBox, MAT.robotOrangeSolid);
        pusher.scale.set(0.28, 0.14, 0.24);
        pusher.position.set(0.08, 0.94, 0);
        g.add(pusher);
        anim.pusher = pusher;

        lightMesh = addStackLight(g, -0.34, 1.56, -0.32);
      } else if (m.type === "cnc_mill") {
        // Photorealistic HAAS-STYLE VF-3 Enclosed CNC Machining Center!
        addOilDripUnderMachine(g);

        // Heavy cast-iron plinth with yellow/black toe-kick safety rim
        const plinth = new THREE.Mesh(GEO.unitBox, MAT.castIron);
        plinth.scale.set(0.96, 0.76, 0.94);
        plinth.position.y = 0.38;
        plinth.castShadow = true;
        g.add(plinth);

        const toeKick = new THREE.Mesh(GEO.unitBox, MAT.hazard);
        toeKick.scale.set(0.98, 0.08, 0.96);
        toeKick.position.y = 0.04;
        g.add(toeKick);

        // Brushed sheet-metal enclosure panels (seams + vents + rivets)
        const bodyBack = new THREE.Mesh(GEO.unitBox, MAT.cncBody);
        bodyBack.scale.set(0.94, 1.24, 0.44);
        bodyBack.position.set(0, 1.38, -0.24);
        bodyBack.castShadow = true;
        g.add(bodyBack);

        // Roof canopy + HAAS-STYLE VF-3 stencil fascia nameplate on front & back
        const roof = new THREE.Mesh(GEO.unitBox, MAT.cncTrim);
        roof.scale.set(0.98, 0.24, 0.96);
        roof.position.set(0, 2.00, 0);
        g.add(roof);

        const badgeFront = new THREE.Mesh(GEO.unitPlane, MAT.cncHeader);
        badgeFront.scale.set(0.94, 0.22, 1);
        badgeFront.position.set(0, 2.00, 0.486);
        g.add(badgeFront);

        const badgeSide = new THREE.Mesh(GEO.unitPlane, MAT.cncHeader);
        badgeSide.scale.set(0.92, 0.22, 1);
        badgeSide.position.set(-0.496, 2.00, 0);
        badgeSide.rotation.y = -Math.PI / 2;
        g.add(badgeSide);

        // Clean brushed frame stiles flanking sliding safety-glass door + dark stainless interior splashback
        for (let sx = -1; sx <= 1; sx += 2) {
          const p = new THREE.Mesh(GEO.unitBox, MAT.cncFrame);
          p.scale.set(0.14, 1.12, 0.48);
          p.position.set(sx * 0.40, 1.32, 0.22);
          g.add(p);
        }

        const cavityBack = new THREE.Mesh(GEO.unitBox, MAT.castIron);
        cavityBack.scale.set(0.68, 1.04, 0.06);
        cavityBack.position.set(0, 1.32, 0.00);
        g.add(cavityBack);

        // Recessed brushed-stainless machining chamber interior + bright glowing cool-cyan LED worklight
        const cavityGlow = new THREE.Mesh(GEO.unitBox, MAT.coolantGlow);
        cavityGlow.scale.set(0.62, 0.08, 0.36);
        cavityGlow.position.set(0, 1.80, 0.16);
        g.add(cavityGlow);

        const cavityGlowBar = new THREE.Mesh(GEO.unitBox, MAT.coolantGlow);
        cavityGlowBar.scale.set(0.56, 0.04, 0.04);
        cavityGlowBar.position.set(0, 1.48, 0.04);
        g.add(cavityGlowBar);

        // T-slot machining table + vise + billet inside window
        const vise = new THREE.Mesh(GEO.unitBox, MAT.steelDark);
        vise.scale.set(0.38, 0.14, 0.26);
        vise.position.set(0, 0.92, 0.16);
        g.add(vise);

        const workPart = new THREE.Mesh(GEO.unitBox, MAT.chrome);
        workPart.scale.set(0.18, 0.09, 0.12);
        workPart.position.set(0, 1.03, 0.16);
        g.add(workPart);

        // Detailed multi-step rotating vertical spindle head + BT40 collet + carbide endmill
        const spindle = new THREE.Mesh(GEO.cncSpindleHead, MAT.partStage1);
        spindle.position.set(0, 1.38, 0.16);
        g.add(spindle);
        anim.spindle = spindle;

        // Twin flexible coolant nozzles aimed at spindle tip
        for (let ns = -1; ns <= 1; ns += 2) {
          const noz = new THREE.Mesh(GEO.poleCyl, MAT.nozzleBlue);
          noz.scale.set(0.68, 0.54, 0.68);
          noz.position.set(ns * 0.17, 1.32, 0.20);
          noz.rotation.z = ns * 0.62;
          g.add(noz);
        }

        // Dark tinted safety-glass sliding door + vertical stainless pull handle
        const glass = new THREE.Mesh(GEO.unitBox, MAT.glassWindow);
        glass.scale.set(0.66, 0.98, 0.035);
        glass.position.set(0, 1.32, 0.44);
        g.add(glass);

        const doorHandle = new THREE.Mesh(GEO.unitBox, MAT.chrome);
        doorHandle.scale.set(0.03, 0.36, 0.05);
        doorHandle.position.set(-0.26, 1.30, 0.47);
        g.add(doorHandle);

        // Stainless steel chip-auger tray jutting out of lower left side
        const chipTray = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
        chipTray.scale.set(0.28, 0.16, 0.42);
        chipTray.position.set(-0.52, 0.38, 0.14);
        chipTray.rotation.z = 0.24;
        g.add(chipTray);

        // Swing-arm G-code LCD operator console
        const hmiArm = new THREE.Mesh(GEO.unitBox, MAT.steelDark);
        hmiArm.scale.set(0.16, 0.06, 0.06);
        hmiArm.position.set(0.42, 1.36, 0.46);
        g.add(hmiArm);

        const hmi = new THREE.Mesh(GEO.unitBox, MAT.hmi);
        hmi.scale.set(0.32, 0.26, 0.055);
        hmi.position.set(0.42, 1.36, 0.52);
        hmi.rotation.y = -0.32;
        g.add(hmi);

        // Tier 2/3 Industrial ATC Rotary Tool-Changer Drum Housing with metallic accent collar
        if (m.tier >= 2) {
          const atcBase = new THREE.Mesh(GEO.unitBox, MAT.castIron);
          atcBase.scale.set(0.72, 0.14, 0.68);
          atcBase.position.set(0, 2.18, -0.04);
          g.add(atcBase);

          const atcTrim = new THREE.Mesh(GEO.unitBox, m.tier >= 3 ? MAT.coolantGlow : MAT.brass);
          atcTrim.scale.set(0.74, 0.035, 0.70);
          atcTrim.position.set(0, 2.14, -0.04);
          g.add(atcTrim);
        }

        lightMesh = addStackLight(g, 0.36, 2.12, -0.34);
      } else if (m.type === "swiss_lathe") {
        // Textured Gunmetal SWISS-32 CNC Bar-Fed Turning Center!
        addOilDripUnderMachine(g);

        const base = new THREE.Mesh(GEO.unitBox, MAT.castIron);
        base.scale.set(0.94, 0.84, 0.88);
        base.position.y = 0.42;
        base.castShadow = true;
        g.add(base);

        const hoodBack = new THREE.Mesh(GEO.unitBox, MAT.swissBody);
        hoodBack.scale.set(0.88, 0.90, 0.36);
        hoodBack.position.set(0, 1.28, -0.24);
        hoodBack.castShadow = true;
        g.add(hoodBack);

        const hoodRoof = new THREE.Mesh(GEO.unitBox, MAT.castIron);
        hoodRoof.scale.set(0.90, 0.22, 0.82);
        hoodRoof.position.set(0, 1.66, -0.02);
        g.add(hoodRoof);

        for (let sx = -1; sx <= 1; sx += 2) {
          const stile = new THREE.Mesh(GEO.unitBox, MAT.castIron);
          stile.scale.set(0.14, 0.78, 0.44);
          stile.position.set(sx * 0.37, 1.22, 0.16);
          g.add(stile);
        }

        const headerSign = new THREE.Mesh(GEO.unitPlane, MAT.swissHeader);
        headerSign.scale.set(0.86, 0.20, 1);
        headerSign.position.set(0, 1.66, 0.396);
        g.add(headerSign);

        const headerSignBack = new THREE.Mesh(GEO.unitPlane, MAT.swissHeader);
        headerSignBack.scale.set(0.86, 0.20, 1);
        headerSignBack.position.set(0, 1.66, -0.436);
        headerSignBack.rotation.y = Math.PI;
        g.add(headerSignBack);

        // Glowing interior worklight + spinning brass collet chuck inside open recessed cavity
        const workGlow = new THREE.Mesh(GEO.unitBox, MAT.coolantGlow);
        workGlow.scale.set(0.56, 0.05, 0.28);
        workGlow.position.set(0, 1.52, 0.14);
        g.add(workGlow);

        const chuck = new THREE.Mesh(GEO.spindleCyl, MAT.brass);
        chuck.rotation.z = Math.PI / 2;
        chuck.scale.set(1.35, 1.25, 1.35);
        chuck.position.set(-0.08, 1.18, 0.16);
        g.add(chuck);
        anim.spindle = chuck;

        const win = new THREE.Mesh(GEO.unitBox, MAT.glassWindow);
        win.scale.set(0.60, 0.64, 0.035);
        win.position.set(0, 1.22, 0.37);
        g.add(win);

        // Rear brass bar-feeder tube rack
        const barTube = new THREE.Mesh(GEO.pipeCyl, MAT.brass);
        barTube.rotation.z = Math.PI / 2;
        barTube.scale.set(0.9, 0.52, 0.9);
        barTube.position.set(-0.46, 1.18, 0.04);
        g.add(barTube);

        // G-code LCD pendant on front-right
        const hmi = new THREE.Mesh(GEO.unitBox, MAT.hmiSwiss);
        hmi.scale.set(0.28, 0.22, 0.05);
        hmi.position.set(0.36, 1.30, 0.42);
        hmi.rotation.y = -0.28;
        g.add(hmi);

        lightMesh = addStackLight(g, -0.32, 1.74, -0.30);
      } else if (m.type === "wash_anodize") {
        // Brushed 316 Stainless Ultrasonic Wash & Type III Hard-Anodize Tank + Baffled Fume Hood
        const tank = new THREE.Mesh(GEO.unitBox, MAT.washBody);
        tank.scale.set(0.94, 0.84, 0.90);
        tank.position.y = 0.42;
        tank.castShadow = true;
        g.add(tank);

        const bath = new THREE.Mesh(GEO.unitBox, MAT.coolantGlow);
        bath.scale.set(0.82, 0.08, 0.72);
        bath.position.y = 0.86;
        g.add(bath);

        // Exterior piping manifold on front edge
        const pipe = new THREE.Mesh(GEO.pipeCyl, MAT.conduitBlue);
        pipe.scale.set(0.75, 0.72, 0.75);
        pipe.position.set(-0.36, 0.46, 0.46);
        g.add(pipe);

        for (let sx = -1; sx <= 1; sx += 2) {
          for (let sz = -1; sz <= 1; sz += 2) {
            const strut = new THREE.Mesh(GEO.unitBox, MAT.steelDark);
            strut.scale.set(0.065, 0.96, 0.065);
            strut.position.set(sx * 0.42, 1.32, sz * 0.40);
            g.add(strut);
          }
        }
        const canopy = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
        canopy.scale.set(0.94, 0.26, 0.90);
        canopy.position.set(0, 1.85, 0);
        g.add(canopy);

        const canopyTrim = new THREE.Mesh(GEO.unitBox, MAT.steelDark);
        canopyTrim.scale.set(0.96, 0.06, 0.92);
        canopyTrim.position.set(0, 1.72, 0);
        g.add(canopyTrim);

        const duct = new THREE.Mesh(GEO.poleCyl, MAT.steelDark);
        duct.scale.set(4.8, 1.45, 4.8);
        duct.position.set(0, 2.30, 0);
        g.add(duct);

        const flange = new THREE.Mesh(GEO.boltRingCyl, MAT.steelLight);
        flange.scale.set(1.7, 1.2, 1.7);
        flange.position.set(0, 2.02, 0);
        g.add(flange);

        lightMesh = addStackLight(g, 0.36, 1.98, -0.34);
      } else if (m.type === "assembly_cell") {
        // 5-Tier Robotics Visual Evolution!
        const bed = new THREE.Mesh(GEO.unitBox, MAT.castIron);
        bed.scale.set(0.96, 0.84, 0.94);
        bed.position.y = 0.42;
        bed.castShadow = true;
        g.add(bed);

        // Pass-through moving ribbed rubber conveyor track
        const track = new THREE.Mesh(GEO.unitBox, MAT.belt);
        track.scale.set(0.96, 0.05, 0.56);
        track.position.y = 0.86;
        g.add(track);

        // Brushed steel side rails along assembly bed
        for (let sz = -1; sz <= 1; sz += 2) {
          const rail = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
          rail.scale.set(0.96, 0.06, 0.04);
          rail.position.set(0, 0.89, sz * 0.30);
          g.add(rail);
        }

        // Safety perimeter hazard border for automated cells (Tier 2+)
        if (m.tier >= 2) {
          const pad = new THREE.Mesh(GEO.unitBox, MAT.hazard);
          pad.scale.set(1.04, 0.02, 1.04);
          pad.position.y = 0.01;
          g.add(pad);
        }

        if (m.tier === 1) {
          const frame = new THREE.Mesh(GEO.unitBox, MAT.cncTrim);
          frame.scale.set(0.24, 0.72, 0.24);
          frame.position.set(0, 1.22, -0.32);
          g.add(frame);

          const pressHead = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
          pressHead.scale.set(0.22, 0.28, 0.36);
          pressHead.position.set(0, 1.44, -0.10);
          g.add(pressHead);
          anim.pressHead = pressHead;

          const lamp = new THREE.Mesh(GEO.unitBox, MAT.ledFixture);
          lamp.scale.set(0.68, 0.06, 0.14);
          lamp.position.set(0, 1.72, -0.26);
          g.add(lamp);

          lightMesh = addStackLight(g, -0.38, 0.84, -0.38);
        } else if (m.tier === 2 || m.tier === 3 || m.tier === 5) {
          // Metallic Powder-Coated 6-Axis Industrial Robot Arm with Cast-Iron Joint Housings, Cable Sleeves & 3-Spindle Nutrunner Wrist!
          const armMat = m.tier === 2 ? MAT.cobotWhite : MAT.robotOrange;
          const armSolidMat = m.tier === 2 ? MAT.cobotWhite : MAT.robotOrangeSolid;
          const jointMat = m.tier === 2 ? MAT.cobotBlue : MAT.castIron;

          function buildRobotArm(zOffset, mirror) {
            const zSign = mirror ? -1 : 1;

            // Cast-iron bolted pedestal base + chrome bolt ring
            const ped = new THREE.Mesh(GEO.beaconCyl, jointMat);
            ped.scale.set(2.5, 2.3, 2.5);
            ped.position.set(0, 0.96, zOffset);
            g.add(ped);

            const pedRing = new THREE.Mesh(GEO.boltRingCyl, MAT.steelLight);
            pedRing.scale.set(1.65, 1.0, 1.65);
            pedRing.position.set(0, 0.86, zOffset);
            g.add(pedRing);

            const waist = new THREE.Group();
            waist.position.set(0, 1.10, zOffset);
            g.add(waist);

            const turret = new THREE.Mesh(GEO.unitBox, armSolidMat);
            turret.scale.set(0.24, 0.22, 0.24);
            turret.position.y = 0.11;
            waist.add(turret);

            const shoulder = new THREE.Group();
            shoulder.position.set(0, 0.20, 0);
            waist.add(shoulder);

            // Cast-iron shoulder servo housing + side harmonic-drive motor cap
            const shoulderJoint = new THREE.Mesh(GEO.beaconCyl, jointMat);
            shoulderJoint.rotation.z = Math.PI / 2;
            shoulderJoint.scale.set(1.65, 2.1, 1.65);
            shoulder.add(shoulderJoint);

            const shoulderCap = new THREE.Mesh(GEO.boltRingCyl, MAT.steelLight);
            shoulderCap.rotation.z = Math.PI / 2;
            shoulderCap.scale.set(0.95, 1.1, 0.95);
            shoulderCap.position.set(0.14, 0, 0);
            shoulder.add(shoulderCap);

            // Lower arm casting (metallic powder-coated FANUC orange with R-2000i stencil!)
            const lowerArm = new THREE.Mesh(GEO.unitBox, armMat);
            lowerArm.scale.set(0.14, 0.56, 0.16);
            lowerArm.position.y = 0.28;
            lowerArm.castShadow = true;
            shoulder.add(lowerArm);

            // Corrugated black hydraulic dress-pack cable sleeve curving along lower arm
            const cableLower = new THREE.Mesh(GEO.pipeCyl, MAT.cableRubber);
            cableLower.scale.set(0.75, 0.54, 0.75);
            cableLower.position.set(-0.09, 0.28, -zSign * 0.07);
            cableLower.rotation.x = zSign * 0.12;
            shoulder.add(cableLower);

            const elbow = new THREE.Group();
            elbow.position.set(0, 0.56, 0);
            shoulder.add(elbow);

            // Cast-iron elbow servo joint + counter-balance motor housing
            const elbowJoint = new THREE.Mesh(GEO.beaconCyl, jointMat);
            elbowJoint.rotation.z = Math.PI / 2;
            elbowJoint.scale.set(1.45, 1.85, 1.45);
            elbow.add(elbowJoint);

            const elbowServo = new THREE.Mesh(GEO.unitBox, jointMat);
            elbowServo.scale.set(0.14, 0.14, 0.20);
            elbowServo.position.set(0, 0.04, -zSign * 0.14);
            elbow.add(elbowServo);

            const foreArm = new THREE.Mesh(GEO.unitBox, armSolidMat);
            foreArm.scale.set(0.11, 0.11, 0.46);
            foreArm.position.set(0, 0, zSign * 0.22);
            foreArm.castShadow = true;
            elbow.add(foreArm);

            // Corrugated black dress-pack cable sleeve arching along top of forearm
            const cableFore = new THREE.Mesh(GEO.pipeCyl, MAT.cableRubber);
            cableFore.rotation.x = Math.PI / 2;
            cableFore.scale.set(0.68, 0.44, 0.68);
            cableFore.position.set(-0.06, 0.085, zSign * 0.22);
            elbow.add(cableFore);

            // Machined Aluminum 3-Spindle Synchronized Servo Nutrunner End-Effector Wrist!
            const wrist = new THREE.Mesh(GEO.nutrunnerWrist, MAT.partStage1);
            wrist.position.set(0, -0.02, zSign * 0.43);
            elbow.add(wrist);

            const flashMat = trackMachineMat(new THREE.MeshBasicMaterial({
              color: 0x62ffba,
              transparent: true,
              opacity: 0.0,
              blending: THREE.AdditiveBlending,
              depthWrite: false
            }));
            const flash = new THREE.Mesh(GEO.beaconCyl, flashMat);
            flash.scale.set(1.5, 0.7, 1.5);
            flash.position.set(0, -0.25, zSign * 0.43);
            elbow.add(flash);

            return { waist: waist, shoulder: shoulder, elbow: elbow, flash: flash, mirror: mirror };
          }

          anim.robots = [buildRobotArm(-0.34, false)];
          if (m.tier === 5) {
            anim.robots.push(buildRobotArm(0.34, true));
            for (let sx = -1; sx <= 1; sx += 2) {
              for (let sz = -1; sz <= 1; sz += 2) {
                const post = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
                post.scale.set(0.065, 1.58, 0.065);
                post.position.set(sx * 0.46, 1.62, sz * 0.46);
                g.add(post);
              }
            }
            const crown = new THREE.Mesh(GEO.unitBox, MAT.cncTrim);
            crown.scale.set(0.98, 0.14, 0.98);
            crown.position.set(0, 2.42, 0);
            g.add(crown);

            const visionRing = new THREE.Mesh(GEO.unitBox, MAT.visionCyan);
            visionRing.scale.set(0.44, 0.06, 0.44);
            visionRing.position.set(0, 2.28, 0);
            g.add(visionRing);
            anim.visionRing = visionRing;

            // Laser-etched diamond safety cage mesh on rear wall of Mega-Cell
            const cageBack = new THREE.Mesh(GEO.unitPlane, MAT.safetyCage);
            cageBack.scale.set(0.90, 1.48, 1);
            cageBack.position.set(0, 1.58, -0.47);
            g.add(cageBack);

            lightMesh = addStackLight(g, 0.38, 2.48, -0.38);
          } else {
            // Yellow safety light-curtain bollards + laser-etched diamond wire safety cage mesh on back
            for (let sx = -1; sx <= 1; sx += 2) {
              const post = new THREE.Mesh(GEO.unitBox, MAT.yellowLine);
              post.scale.set(0.055, 1.24, 0.055);
              post.position.set(sx * 0.46, 1.44, -0.46);
              g.add(post);
            }
            if (m.tier === 3) {
              const cagePanel = new THREE.Mesh(GEO.unitPlane, MAT.safetyCage);
              cagePanel.scale.set(0.88, 1.18, 1);
              cagePanel.position.set(0, 1.44, -0.46);
              g.add(cagePanel);
            }
            lightMesh = addStackLight(g, 0.38, 1.88, -0.38);
          }
        } else if (m.tier === 4) {
          // Tier 4: Dual-Gantry High-Speed Automated Servo Cell with Extruded Aluminum Rails & 3-Spindle Heads!
          for (let sx = -1; sx <= 1; sx += 2) {
            for (let sz = -1; sz <= 1; sz += 2) {
              const leg = new THREE.Mesh(GEO.unitBox, MAT.cncTrim);
              leg.scale.set(0.10, 1.44, 0.10);
              leg.position.set(sx * 0.43, 1.52, sz * 0.43);
              g.add(leg);
            }
            const rail = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
            rail.scale.set(0.08, 0.11, 0.94);
            rail.position.set(sx * 0.43, 2.22, 0);
            g.add(rail);
          }

          const cageBack = new THREE.Mesh(GEO.unitPlane, MAT.safetyCage);
          cageBack.scale.set(0.86, 1.26, 1);
          cageBack.position.set(0, 1.48, -0.45);
          g.add(cageBack);

          const beamA = new THREE.Mesh(GEO.unitBox, MAT.robotOrangeSolid);
          beamA.scale.set(0.92, 0.12, 0.12);
          beamA.position.set(0, 2.12, -0.2);
          g.add(beamA);
          const headA = new THREE.Mesh(GEO.nutrunnerWrist, MAT.partStage1);
          headA.scale.set(1.25, 2.0, 1.25);
          headA.position.set(0, -0.18, 0);
          beamA.add(headA);

          const beamB = new THREE.Mesh(GEO.unitBox, MAT.robotOrangeSolid);
          beamB.scale.set(0.92, 0.12, 0.12);
          beamB.position.set(0, 2.12, 0.2);
          g.add(beamB);
          const headB = new THREE.Mesh(GEO.nutrunnerWrist, MAT.partStage1);
          headB.scale.set(1.25, 2.0, 1.25);
          headB.position.set(0, -0.18, 0);
          beamB.add(headB);

          anim.gantryA = beamA;
          anim.gantryB = beamB;
          lightMesh = addStackLight(g, 0.38, 2.26, -0.38);
        }
      } else if (m.type === "leak_tester") {
        // Automated 45 PSI Pressure-Decay Leak Test Chamber + Quarantine Scrap Bin
        const base = new THREE.Mesh(GEO.unitBox, MAT.swissBody);
        base.scale.set(0.92, 0.84, 0.88);
        base.position.y = 0.42;
        base.castShadow = true;
        g.add(base);

        // Open stainless pressure-test arch pillars flanking transparent test chamber
        const archBack = new THREE.Mesh(GEO.unitBox, MAT.washBody);
        archBack.scale.set(0.68, 0.92, 0.22);
        archBack.position.set(0, 1.32, -0.22);
        g.add(archBack);

        const archTop = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
        archTop.scale.set(0.70, 0.16, 0.68);
        archTop.position.set(0, 1.72, 0);
        g.add(archTop);

        for (let sx = -1; sx <= 1; sx += 2) {
          const col = new THREE.Mesh(GEO.unitBox, MAT.steelDark);
          col.scale.set(0.08, 0.86, 0.08);
          col.position.set(sx * 0.30, 1.28, 0.30);
          g.add(col);
        }

        const chamberGlass = new THREE.Mesh(GEO.unitBox, MAT.glassWindow);
        chamberGlass.scale.set(0.56, 0.74, 0.52);
        chamberGlass.position.set(0, 1.24, 0.06);
        g.add(chamberGlass);

        const ram = new THREE.Mesh(GEO.spindleCyl, MAT.brass);
        ram.scale.set(1.5, 1.4, 1.5);
        ram.position.set(0, 1.42, 0);
        g.add(ram);
        anim.pressHead = ram;

        const gauge = new THREE.Mesh(GEO.unitBox, MAT.hmi);
        gauge.scale.set(0.34, 0.22, 0.06);
        gauge.position.set(0, 1.66, 0.36);
        g.add(gauge);

        const scrapBin = new THREE.Mesh(GEO.unitBox, MAT.scrapBinRed);
        scrapBin.scale.set(0.46, 0.54, 0.38);
        scrapBin.position.set(0, 0.27, 0.64);
        g.add(scrapBin);

        const scrapRim = new THREE.Mesh(GEO.unitBox, MAT.hazard);
        scrapRim.scale.set(0.48, 0.08, 0.40);
        scrapRim.position.set(0, 0.56, 0.64);
        g.add(scrapRim);

        lightMesh = addStackLight(g, 0.32, 1.78, -0.30);
      } else if (m.type === "buffer_bin") {
        const base = new THREE.Mesh(GEO.unitBox, MAT.rackBlue);
        base.scale.set(0.92, 0.14, 0.90);
        base.position.y = 0.07;
        g.add(base);

        for (let sx = -1; sx <= 1; sx += 2) {
          for (let sz = -1; sz <= 1; sz += 2) {
            const p = new THREE.Mesh(GEO.unitBox, MAT.rackBlue);
            p.scale.set(0.08, 1.52, 0.08);
            p.position.set(sx * 0.40, 0.76, sz * 0.40);
            g.add(p);
          }
        }
        for (let lvl = 0; lvl < 3; lvl++) {
          const shelf = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
          shelf.scale.set(0.84, 0.05, 0.80);
          shelf.position.set(0, 0.48 + lvl * 0.42, 0);
          shelf.rotation.z = -0.06;
          g.add(shelf);
        }
        lightMesh = addStackLight(g, 0.36, 1.52, -0.36);
      } else if (m.type === "palletizer") {
        const base = new THREE.Mesh(GEO.unitBox, MAT.castIron);
        base.scale.set(0.94, 0.24, 0.94);
        base.position.y = 0.12;
        g.add(base);

        const pallet = new THREE.Mesh(GEO.unitBox, MAT.woodPallet);
        pallet.scale.set(0.82, 0.12, 0.82);
        pallet.position.set(0.05, 0.30, 0);
        g.add(pallet);

        const cartons = new THREE.Group();
        cartons.position.set(0.05, 0.36, 0);
        for (let cy = 0; cy < 3; cy++) {
          for (let cx = -1; cx <= 1; cx += 2) {
            for (let cz = -1; cz <= 1; cz += 2) {
              const box = new THREE.Mesh(GEO.unitBox, MAT.cardboard);
              box.scale.set(0.34, 0.24, 0.34);
              box.position.set(cx * 0.19, 0.12 + cy * 0.25, cz * 0.19);
              box.castShadow = true;
              cartons.add(box);
            }
          }
        }
        g.add(cartons);
        anim.cartons = cartons;

        const mast = new THREE.Mesh(GEO.unitBox, MAT.robotOrange);
        mast.scale.set(0.18, 1.72, 0.18);
        mast.position.set(-0.36, 0.96, -0.34);
        g.add(mast);

        const arm = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
        arm.scale.set(0.56, 0.10, 0.16);
        arm.position.set(-0.12, 1.56, -0.22);
        g.add(arm);
        anim.palletArm = arm;

        lightMesh = addStackLight(g, -0.36, 1.82, -0.34);
      }

      // Invisible click-pick hitbox for reliable raycasting
      const hitBox = new THREE.Mesh(GEO.unitBox, ghostMatValid);
      hitBox.visible = false;
      hitBox.scale.set(0.98, 1.8, 0.98);
      hitBox.position.y = 0.9;
      hitBox.userData.machineId = m.id;
      g.add(hitBox);

      // Flag every animated node so batching keeps it as a live transform source
      for (const animKey in anim) {
        const node = anim[animKey];
        if (node && node.isObject3D) {
          node.userData.dynamic = true;
        } else if (Array.isArray(node)) {
          for (let ri = 0; ri < node.length; ri++) {
            const rb = node[ri];
            if (rb.waist) rb.waist.userData.dynamic = true;
            if (rb.shoulder) rb.shoulder.userData.dynamic = true;
            if (rb.elbow) rb.elbow.userData.dynamic = true;
            if (rb.jawL) rb.jawL.userData.dynamic = true;
            if (rb.jawR) rb.jawR.userData.dynamic = true;
            if (rb.flash) rb.flash.userData.noBatch = true;
          }
        }
      }
      if (lightMesh) lightMesh.userData.noBatch = true;

      return { id: m.id, group: g, hitBox: hitBox, type: m.type, tier: m.tier, lightMesh: lightMesh, beacon: null, anim: anim };
    }

    // Helper: create multi-material InstancedMesh batches from a shared factory_machines.glb template node (zero WebGL leaks!)
    function createInstancedGlbBatches(nodeName, capacity, castShadow, receiveShadow, useDepthProxy) {
      if (capacity <= 0) return [];
      const src = getOptimizedTemplate(nodeName);
      if (!src) return [];
      src.updateWorldMatrix(true, true);
      const invRoot = new THREE.Matrix4().copy(src.matrixWorld).invert();
      const batches = [];
      src.traverse(function (child) {
        if (!child.isMesh || !child.geometry || !child.material) return;
        const isProxy = !!(child.userData && child.userData.depthProxy);
        if (isProxy && !useDepthProxy) return;
        const relMat = new THREE.Matrix4().multiplyMatrices(invRoot, child.matrixWorld);
        const im = new THREE.InstancedMesh(child.geometry, child.material, capacity);
        im.castShadow = !!castShadow && !isProxy;
        im.receiveShadow = !!receiveShadow && !isProxy;
        im.frustumCulled = false;
        im.userData.relMat = relMat;
        if (isProxy) {
          // Depth pre-pass stand-in for the whole template: hidden everywhere else
          im.visible = false;
          im.userData.depthProxy = true;
          im.userData.ptIgnore = true;
        } else if (useDepthProxy && child.userData && child.userData.hasDepthProxy) {
          im.userData.hasDepthProxy = true;
        }
        batches.push(im);
      });
      return batches;
    }

    function disposeInstancedBatchList(list) {
      for (let i = 0; i < list.length; i++) {
        if (list[i] && list[i].dispose) list[i].dispose();
      }
      list.length = 0;
    }

    // Rebuild all machine meshes + batched InstancedMesh galvanized roller conveyors whenever layoutVersion changes
    function rebuildFactoryScene() {
      if (factoryPathTracer && factoryPathTracer.isEnabled()) {
        factoryPathTracer.disable();
      }
      if (convInstFrame) { convInstFrame.dispose(); convInstFrame = null; }
      if (convInstBelt) { convInstBelt.dispose(); convInstBelt = null; }
      if (convInstArrows) { convInstArrows.dispose(); convInstArrows = null; }
      if (convInstAo) { convInstAo.dispose(); convInstAo = null; }
      disposeInstancedBatchList(convFrameBatches);
      disposeInstancedBatchList(convRollerBatches);
      convRollerBatchesByVariant = [[], [], []];
      disposeInstancedBatchList(convEstopBatches);
      convRollerMeta = null;
      convRollerCount = 0;
      disposeMachineBatches();
      if (machineGroup) {
        scene.remove(machineGroup);
      }
      clearMachineResources();

      machineGroup = new THREE.Group();
      machineVisuals.clear();
      machineVisualList.length = 0;
      machineHitTargets.length = 0;
      sparkEmitters = [];
      cncWorkLights = [];
      blenderMachineCount = 0;
      usedBlenderMachines = !!getFactoryMachinesGlb();

      const conveyors = [];
      let cncWorkLightsAdded = 0;
      let washChamberLightsAdded = 0;
      const maxCncWorkLights = factoryState.stage >= 5 ? 2 : 4;
      const maxWashChamberLights = factoryState.stage >= 5 ? 1 : 2;
      for (let i = 0; i < factoryState.machineIds.length; i++) {
        const m = factoryState.machines[factoryState.machineIds[i]];
        if (!m) continue;
        if (m.type === "conveyor") {
          conveyors.push(m);
        } else {
          const vis = buildMachine3D(m);
          machineGroup.add(vis.group);
          machineVisuals.set(m.id, vis);
          machineVisualList.push(vis);
          machineHitTargets.push(vis.hitBox);

          // Register strictly enclosed CNC interior machining spark emitters + warm transient workzone lights!
          // NOTE: 6-axis pneumatic torque assembly robots do NOT emit stray floating arc-welding sparks!
          if (m.type === "cnc_mill" || m.type === "swiss_lathe") {
            const cxM = m.x + 0.5;
            const czM = m.z + 0.5;
            const cR = DIR_COS[m.dir];
            const sR = DIR_SIN[m.dir];
            const isCnc = m.type === "cnc_mill";
            // Exact interior work-chamber local bounds strictly BEHIND the polycarbonate safety glass door
            const lx0 = isCnc ? -0.26 : -0.25;
            const lx1 = isCnc ?  0.26 :  0.25;
            const lz0 = isCnc ? -0.01 :  0.00;
            const lz1 = isCnc ?  0.33 :  0.28; // Glass door sits at +0.445 (CNC) / +0.375 (Swiss) -> >= 9cm safety margin!
            const wxA = cxM + lx0 * cR + lz0 * sR;
            const wxB = cxM + lx1 * cR + lz1 * sR;
            const wzA = czM - lx0 * sR + lz0 * cR;
            const wzB = czM - lx1 * sR + lz1 * cR;
            const tipLx = isCnc ? 0.0 : 0.01;
            const tipLz = isCnc ? 0.18 : 0.16;
            sparkEmitters.push({
              id: m.id,
              x: cxM + tipLx * cR + tipLz * sR,
              y: isCnc ? 1.150 : 1.22,
              z: czM - tipLx * sR + tipLz * cR,
              kind: "cnc",
              floorY: isCnc ? 0.88 : 0.90,
              minX: Math.min(wxA, wxB),
              maxX: Math.max(wxA, wxB),
              minY: isCnc ? 0.88 : 0.90,
              maxY: isCnc ? 1.70 : 1.48,
              minZ: Math.min(wzA, wzB),
              maxZ: Math.max(wzA, wzB)
            });
            if (cncWorkLightsAdded < maxCncWorkLights) {
              // Soft overhead CNC ceiling flood light strictly inside chamber (even spindle & Kurt vise fill, zero white glare halo!)
              const workPt = new THREE.PointLight(0xfff6e8, 1.05, 1.12, 1.25);
              workPt.position.set(cxM + tipLx * cR + (tipLz + 0.10) * sR, 1.66, czM - tipLx * sR + (tipLz + 0.10) * cR);
              machineGroup.add(workPt);
              cncWorkLights.push({ id: m.id, light: workPt, baseIntensity: 1.05 });
              cncWorkLightsAdded++;
            }
          } else if (m.type === "wash_anodize" && washChamberLightsAdded < maxWashChamberLights) {
            // Soft diffuse interior stainless bounce illumination (gentle linear decay=1.0, ZERO harsh spotlight hotspot!)
            const washPt = new THREE.PointLight(0xe8eff6, 0.24, 1.35, 1.0);
            washPt.position.set(m.x + 0.5, 1.16, m.z + 0.5);
            machineGroup.add(washPt);
            washChamberLightsAdded++;
          }
        }
      }

      // DSLR-Accurate Galvanized Steel Roller Conveyors (ZERO glowing cyan box rails!)
      // Uses GPU InstancedMesh batches from factory_machines.glb with 3 visibly distinct real-world wear-history roller pools!
      const cCount = Math.max(1, conveyors.length);
      const ROLLERS_PER_TILE = 6;
      const totalRollers = conveyors.length * ROLLERS_PER_TILE;
      convFrameBatches = createInstancedGlbBatches("mach_conveyor", cCount, true, true, true);
      const rollerVarCap = Math.max(1, Math.ceil(totalRollers * 0.55) + 4);
      const baseRollerBatches = createInstancedGlbBatches("conv_roller", rollerVarCap, false, true, false);
      convRollerBatches = [];
      convRollerBatchesByVariant = [[], [], []];
      const rollerWearProfiles = [
        // Pool A: fresh satin galvanized (roughness 0.24)
        { colorHex: 0xffffff, rough: 1.0, metal: 0.90, env: 1.55, poolIdx: 0 },
        // Pool B: oil-dulled medium wear (roughness 0.40, slight warm-steel tint)
        { colorHex: 0xf4efe6, rough: 1.0, metal: 0.78, env: 1.12, poolIdx: 1 },
        // Pool C: heavily tracked bright polished center groove (0.18) with dark oxidized flanks (0.52)
        { colorHex: 0xf8fafc, rough: 1.0, metal: 0.86, env: 1.48, poolIdx: 2 }
      ];
      if (baseRollerBatches.length > 0) {
        const applyRollerWearProfile = function (srcMat, prof) {
          if (!srcMat || !srcMat.clone) return srcMat;
          const vMat = srcMat.clone();
          const nm = (vMat.name || "").toLowerCase();
          if (nm.indexOf("conv_roller") !== -1) {
            if (vMat.color) vMat.color.setHex(prof.colorHex);
            const pMaps = rollerPoolMaps && rollerPoolMaps[prof.poolIdx];
            if (pMaps) {
              vMat.map = pMaps.map;
              vMat.roughnessMap = pMaps.roughnessMap;
              vMat.metalnessMap = null;
            }
            vMat.roughness = prof.rough;
            vMat.metalness = prof.metal;
            vMat.envMapIntensity = prof.env;
            vMat.needsUpdate = true;
          }
          machineMats.push(vMat);
          return vMat;
        };
        for (let b = 0; b < baseRollerBatches.length; b++) {
          const matNm0 = ((baseRollerBatches[b].material && baseRollerBatches[b].material.name) || "").toLowerCase();
          const isStaticCollar = matNm0.indexOf("cast_iron") !== -1;
          baseRollerBatches[b].material = applyRollerWearProfile(baseRollerBatches[b].material, rollerWearProfiles[0]);
          baseRollerBatches[b].userData.variantIdx = 0;
          baseRollerBatches[b].userData.isStaticCollar = isStaticCollar;
          convRollerBatches.push(baseRollerBatches[b]);
          convRollerBatchesByVariant[0].push(baseRollerBatches[b]);
        }
        for (let vi = 1; vi < rollerWearProfiles.length; vi++) {
          const prof = rollerWearProfiles[vi];
          for (let b = 0; b < baseRollerBatches.length; b++) {
            const srcIm = baseRollerBatches[b];
            const vMat = applyRollerWearProfile(srcIm.material, prof);
            const im = new THREE.InstancedMesh(srcIm.geometry, vMat, rollerVarCap);
            im.castShadow = false;
            im.receiveShadow = true;
            im.frustumCulled = false;
            im.userData.relMat = srcIm.userData.relMat;
            im.userData.variantIdx = vi;
            im.userData.isStaticCollar = !!srcIm.userData.isStaticCollar;
            convRollerBatches.push(im);
            convRollerBatchesByVariant[vi].push(im);
          }
        }
      }

      // Select key conveyor tiles along the line for yellow E-stop mushroom boxes & photoelectric sensors
      const estopConveyors = [];
      for (let i = 0; i < conveyors.length; i++) {
        const c = conveyors[i];
        if ((c.x + c.z) % 3 === 0) estopConveyors.push(c);
      }
      convEstopBatches = estopConveyors.length > 0
        ? createInstancedGlbBatches("prop_estop_sensor", estopConveyors.length, true, true, true)
        : [];

      convInstArrows = new THREE.InstancedMesh(GEO.flowArrow, MAT.flowArrow, cCount);
      convInstArrows.userData.ptIgnore = true;
      convInstAo = new THREE.InstancedMesh(GEO.unitPlane, MAT.contactAoRect, cCount);
      convInstAo.userData.ptIgnore = true;

      const dummy = new THREE.Object3D();
      const tmpMat = new THREE.Matrix4();
      const useGlbConv = convFrameBatches.length > 0 && convRollerBatches.length > 0;

      if (!useGlbConv) {
        convInstFrame = new THREE.InstancedMesh(GEO.convFrame, MAT.convChassis, cCount);
        convInstFrame.castShadow = true;
        convInstFrame.receiveShadow = true;
      } else {
        convRollerMeta = new Float32Array(totalRollers * 8);
        convRollerCount = totalRollers;
        for (let b = 0; b < convRollerBatches.length; b++) {
          convRollerBatches[b].instanceMatrix.setUsage(THREE.DynamicDrawUsage);
        }
      }

      let rIdx = 0;
      let prevRollerVIdx = -1;
      const rollerVariantCounts = [0, 0, 0];
      for (let i = 0; i < conveyors.length; i++) {
        const c = conveyors[i];
        const cx = c.x + 0.5;
        const cz = c.z + 0.5;
        const ry = DIR_ROT_Y[c.dir];

        dummy.position.set(cx, 0, cz);
        dummy.rotation.set(0, ry, 0);
        dummy.scale.set(1, 1, 1);
        dummy.updateMatrix();

        if (useGlbConv) {
          for (let b = 0; b < convFrameBatches.length; b++) {
            tmpMat.multiplyMatrices(dummy.matrix, convFrameBatches[b].userData.relMat);
            convFrameBatches[b].setMatrixAt(i, tmpMat);
          }
          // Register 6 brushed-steel cylindrical rollers per tile for live omega = v / r spinning + anti-adjacent 3-pool wear variation!
          const spec = FSIM.getMachineSpec("conveyor", c.tier);
          const beltSpeed = spec ? spec.speed : 1.15;
          const fx = FSIM.DX[c.dir];
          const fz = FSIM.DZ[c.dir];
          for (let r = 0; r < ROLLERS_PER_TILE; r++) {
            const localX = -0.415 + r * (1.0 / ROLLERS_PER_TILE);
            const wx = cx + fx * localX;
            const wz = cz + fz * localX;
            const o8 = rIdx * 8;
            const hSeed = Math.sin(rIdx * 12.9898 + c.x * 78.233 + c.z * 37.719) * 43758.5453;
            const frac = hSeed - Math.floor(hSeed);
            let vIdx = frac < 0.34 ? 0 : (frac < 0.67 ? 1 : 2);
            // Guarantee NO two adjacent rollers share the same specular wear pool!
            if (vIdx === prevRollerVIdx) {
              vIdx = (vIdx + (frac > 0.5 ? 1 : 2)) % 3;
            }
            if (rollerVariantCounts[vIdx] >= rollerVarCap) {
              vIdx = rollerVariantCounts[0] < rollerVarCap ? 0 : (rollerVariantCounts[1] < rollerVarCap ? 1 : 2);
            }
            prevRollerVIdx = vIdx;
            const vSlot = rollerVariantCounts[vIdx]++;
            convRollerMeta[o8]     = wx;
            convRollerMeta[o8 + 1] = 0.855;
            convRollerMeta[o8 + 2] = wz;
            convRollerMeta[o8 + 3] = c.dir;
            convRollerMeta[o8 + 4] = beltSpeed;
            convRollerMeta[o8 + 5] = (r * 1.37 + i * 2.13 + frac * 3.14) % (Math.PI * 2);
            convRollerMeta[o8 + 6] = vIdx;
            convRollerMeta[o8 + 7] = vSlot;
            rIdx++;
          }
        } else if (convInstFrame) {
          convInstFrame.setMatrixAt(i, dummy.matrix);
        }

        // Grounded tight Contact-AO shadow decal strictly beneath conveyor H-frame legs (y = 0.008)
        dummy.position.set(cx, 0.008, cz);
        dummy.rotation.set(-Math.PI / 2, 0, ry);
        dummy.scale.set(0.96, 0.88, 1);
        dummy.updateMatrix();
        convInstAo.setMatrixAt(i, dummy.matrix);

        // CAD Blueprint flow arrow
        dummy.position.set(cx, 1.18, cz);
        dummy.rotation.set(0, ry, 0);
        dummy.scale.set(1.15, 1, 1.15);
        dummy.updateMatrix();
        convInstArrows.setMatrixAt(i, dummy.matrix);
      }

      if (convEstopBatches.length > 0) {
        for (let i = 0; i < estopConveyors.length; i++) {
          const c = estopConveyors[i];
          dummy.position.set(c.x + 0.5, 0, c.z + 0.5);
          dummy.rotation.set(0, DIR_ROT_Y[c.dir], 0);
          dummy.scale.set(1, 1, 1);
          dummy.updateMatrix();
          for (let b = 0; b < convEstopBatches.length; b++) {
            tmpMat.multiplyMatrices(dummy.matrix, convEstopBatches[b].userData.relMat);
            convEstopBatches[b].setMatrixAt(i, tmpMat);
          }
        }
        for (let b = 0; b < convEstopBatches.length; b++) {
          convEstopBatches[b].count = estopConveyors.length;
          convEstopBatches[b].instanceMatrix.needsUpdate = true;
          machineGroup.add(convEstopBatches[b]);
        }
      }

      if (useGlbConv) {
        for (let b = 0; b < convFrameBatches.length; b++) {
          convFrameBatches[b].count = conveyors.length;
          convFrameBatches[b].instanceMatrix.needsUpdate = true;
          machineGroup.add(convFrameBatches[b]);
        }
        for (let b = 0; b < convRollerBatches.length; b++) {
          const vi = convRollerBatches[b].userData.variantIdx || 0;
          convRollerBatches[b].count = rollerVariantCounts[vi] || 0;
          machineGroup.add(convRollerBatches[b]);
        }
        updateSpinningConveyorRollers(0);
      } else if (convInstFrame) {
        convInstFrame.count = conveyors.length;
        convInstFrame.instanceMatrix.needsUpdate = true;
        machineGroup.add(convInstFrame);
      }

      convInstArrows.count = conveyors.length;
      convInstAo.count = conveyors.length;
      convInstArrows.visible = viewMode === "blueprint";
      convInstArrows.instanceMatrix.needsUpdate = true;
      convInstAo.instanceMatrix.needsUpdate = true;

      machineGroup.add(convInstArrows);
      machineGroup.add(convInstAo);

      scene.add(machineGroup);
      builtLayoutVersion = factoryState.layoutVersion;
      rebuildAgvVisuals();
      rebuildWorkerVisuals();
      optimizeFactoryBatches();
      markShadowsDirty();
    }

    // ===================== Draw-Call Batching (epiphany_perf.js) =====================
    function isFactoryInstanceableMaterial(mat) {
      if (!mat || mat.visible === false) return false;
      if (mat.isShaderMaterial || mat.isRawShaderMaterial) return false;
      if (typeof mat.transmission === "number" && mat.transmission > 0) return false;
      if (mat.transparent === true) {
        // Coplanar floor decals never overlap their own kind, so draw order inside one batch cannot change the image
        if (isCoplanarFloorDecal(mat)) return true;
        // Thin machine glass: swapping the blend order of two overlapping panes shifts a pixel by at most
        // opacity squared times their shading difference, which stays below one 8-bit step at these opacities
        return mat.depthWrite === false && mat.opacity <= 0.5 && !mat.isMeshBasicMaterial;
      }
      return true;
    }

    function isCoplanarFloorDecal(mat) {
      return !!MAT && (mat === MAT.contactAoRect || mat === MAT.contactAoRound || mat === MAT.oilDecal);
    }

    // Building decals and grime layers overlap each other, so they keep per-object back-to-front sorting
    function isEnvMergeBlocked(node) {
      if (!node.isMesh || !node.material || Array.isArray(node.material)) return false;
      return node.material.transparent === true && !isCoplanarFloorDecal(node.material);
    }

    function isEnvInstanceableMaterial(mat) {
      if (!mat || mat.visible === false) return false;
      if (mat.isShaderMaterial || mat.isRawShaderMaterial) return false;
      if (typeof mat.transmission === "number" && mat.transmission > 0) return false;
      return mat.transparent !== true || isCoplanarFloorDecal(mat);
    }

    function disposeMachineBatches() {
      if (machineInstancing) {
        machineInstancing.dispose();
        machineInstancing = null;
      }
      disposeInstancedBatchList(beaconBatchMeshes);
      beaconGroups = [];
    }

    // Andon stack-light beacons change color with machine status. One InstancedMesh per status color and beacon
    // geometry replaces one draw call per machine; a status change only rewrites that geometry's small buffers.
    function buildBeaconBatches() {
      const statusMats = [MAT.lightGreen, MAT.lightAmber, MAT.lightRed];
      const byGeo = new Map();
      machineGroup.updateMatrixWorld(true);
      for (let i = 0; i < machineVisualList.length; i++) {
        const vis = machineVisualList[i];
        const lm = vis.lightMesh;
        if (!lm || !lm.isMesh || !lm.geometry || (lm.children && lm.children.length > 0)) continue;
        if (lm.matrixWorld.determinant() <= 1e-10) continue;
        let grp = byGeo.get(lm.geometry.uuid);
        if (!grp) {
          grp = { geometry: lm.geometry, castShadow: !!lm.castShadow, receiveShadow: !!lm.receiveShadow, members: [] };
          byGeo.set(lm.geometry.uuid, grp);
        }
        grp.members.push(vis);
      }
      byGeo.forEach(function (grp) {
        const n = grp.members.length;
        grp.matrices = new Float32Array(n * 16);
        grp.status = new Uint8Array(n).fill(255);
        grp.dirty = true;
        grp.meshes = [];
        for (let k = 0; k < 3; k++) {
          const im = new THREE.InstancedMesh(grp.geometry, statusMats[k], n);
          im.name = "andon_beacon_batch";
          im.castShadow = grp.castShadow;
          im.receiveShadow = grp.receiveShadow;
          im.frustumCulled = false;
          im.matrixAutoUpdate = false;
          im.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
          im.count = 0;
          machineGroup.add(im);
          grp.meshes.push(im);
          beaconBatchMeshes.push(im);
        }
        for (let i = 0; i < n; i++) {
          const vis = grp.members[i];
          grp.matrices.set(vis.lightMesh.matrixWorld.elements, i * 16);
          vis.beacon = { group: grp, index: i };
          // The source mesh stays as the fallback handle but never renders again
          vis.lightMesh.visible = false;
        }
        beaconGroups.push(grp);
      });
    }

    function flushBeaconBatches() {
      for (let g = 0; g < beaconGroups.length; g++) {
        const grp = beaconGroups[g];
        if (!grp.dirty) continue;
        grp.dirty = false;
        let c0 = 0, c1 = 0, c2 = 0;
        const src = grp.matrices;
        const n = grp.status.length;
        for (let i = 0; i < n; i++) {
          const st = grp.status[i];
          const im = grp.meshes[st];
          if (!im) continue;
          const slot = st === 0 ? c0++ : (st === 1 ? c1++ : c2++);
          const dst = im.instanceMatrix.array;
          const so = i * 16;
          const d = slot * 16;
          for (let k = 0; k < 16; k++) dst[d + k] = src[so + k];
        }
        grp.meshes[0].count = c0;
        grp.meshes[1].count = c1;
        grp.meshes[2].count = c2;
        for (let k = 0; k < 3; k++) grp.meshes[k].instanceMatrix.needsUpdate = true;
      }
    }

    // Idempotent: batches whatever the last rebuild left unbatched. Material classification by the shared PBR rig
    // reads mesh names, so it runs first while every original mesh is still in place.
    function optimizeFactoryBatches() {
      const PERF = getPerfApi();
      if (!PERF || !PERF.instanceRepeatedMeshes || !scene) return;
      const rig = scene.userData ? scene.userData.__epiphanyPbrRig : null;
      if (rig && typeof rig.enrichRoot === "function") rig.enrichRoot(scene);

      if (!envBatched && envGroup && roofGroup) {
        envBatched = true;
        const roofWasVisible = roofGroup.visible;
        roofGroup.visible = true;
        // Cloned props bring their template's depth proxy along. The building gets one proxy of its own, so
        // drop those and let the merge below decide again which meshes its proxy covers.
        const staleProxies = [];
        envGroup.traverse(function (o) {
          if (!o.userData) return;
          if (o.userData.depthProxy) staleProxies.push(o);
          else if (o.userData.hasDepthProxy) o.userData.hasDepthProxy = false;
        });
        for (let i = 0; i < staleProxies.length; i++) {
          if (staleProxies[i].parent) staleProxies[i].parent.remove(staleProxies[i]);
        }
        // The roof hides in blueprint view, so it batches on its own and keeps its own depth proxy
        PERF.mergeStaticSceneGroups(roofGroup, {
          THREE: THREE, trackGeo: trackEnvGeo, shouldExclude: isEnvMergeBlocked, depthProxyMaterial: getDepthProxyMat(),
          maxVerticesPerBatch: 400000, pruneEmpty: true, sceneName: "factory"
        });
        PERF.mergeStaticSceneGroups(envGroup, {
          THREE: THREE, trackGeo: trackEnvGeo, exclude: [roofGroup], shouldExclude: isEnvMergeBlocked,
          depthProxyMaterial: getDepthProxyMat(),
          maxVerticesPerBatch: 400000, pruneEmpty: true, sceneName: "factory", accumulate: true
        });
        const roofInst = PERF.instanceRepeatedMeshes(roofGroup, {
          THREE: THREE, minCount: 1, allowMaterial: isEnvInstanceableMaterial
        });
        const envInst = PERF.instanceRepeatedMeshes(envGroup, {
          THREE: THREE, minCount: 1, allowMaterial: isEnvInstanceableMaterial,
          shouldExclude: function (node) { return node === roofGroup; }
        });
        for (let i = 0; i < roofInst.batches.length; i++) trackEnvInst(roofInst.batches[i]);
        for (let i = 0; i < envInst.batches.length; i++) trackEnvInst(envInst.batches[i]);
        roofGroup.visible = roofWasVisible;
        PERF.freezeStaticMatrices(envGroup, { exclude: [roofGroup], enforceFrustum: false, sceneName: "factory" });
        PERF.freezeStaticMatrices(roofGroup, { enforceFrustum: false, sceneName: "factory", accumulate: true });
      }

      if (!machineInstancing && machineGroup) {
        buildBeaconBatches();
        machineInstancing = PERF.instanceRepeatedMeshes(machineGroup, {
          THREE: THREE, minCount: 1, allowMaterial: isFactoryInstanceableMaterial, pruneEmpty: true, sceneName: "factory"
        });
        PERF.freezeStaticMatrices(machineGroup, { enforceFrustum: false, sceneName: "factory", accumulate: true });
      }

      if (!workerInstancing && workerGroup && workerVisuals.length > 0) {
        // Skinned bodies stay as they are: this batches the rigid props around them (floor decals, calipers, consoles)
        workerInstancing = PERF.instanceRepeatedMeshes(workerGroup, {
          THREE: THREE, minCount: 1, allowMaterial: isFactoryInstanceableMaterial, sceneName: "factory", accumulate: true
        });
      }

      if (!agvInstancing && agvGroup && agvVisuals.length > 0) {
        agvInstancing = PERF.instanceRepeatedMeshes(agvGroup, {
          THREE: THREE, minCount: 1, allowMaterial: isFactoryInstanceableMaterial, pruneEmpty: true,
          sceneName: "factory", accumulate: true
        });
      }
      scene.userData.__depthPrePassDirty = true;
    }

    // Every skinned mesh of a cloned worker arrives with a private Skeleton over the same bones. Sharing one
    // skeleton per worker cuts bone-matrix updates and bone-texture uploads from one per mesh to one per worker.
    // A single skinned depth proxy then stands in for all of the worker's opaque meshes in the depth pre-pass.
    function optimizeWorkerSkinning(archetype, clone) {
      let lead = null;
      const compatible = [];
      clone.traverse(function (o) {
        if (!o.isSkinnedMesh || !o.skeleton || !o.geometry) return;
        if (!lead) {
          lead = o;
          compatible.push(o);
          return;
        }
        const a = lead.skeleton;
        const b = o.skeleton;
        if (a === b) { compatible.push(o); return; }
        if (a.bones.length !== b.bones.length) return;
        for (let i = 0; i < a.bones.length; i++) {
          if (a.bones[i] !== b.bones[i]) return;
          const ea = a.boneInverses[i].elements;
          const eb = b.boneInverses[i].elements;
          for (let k = 0; k < 16; k++) {
            if (Math.abs(ea[k] - eb[k]) > 1e-6) return;
          }
        }
        const ba = lead.bindMatrix.elements;
        const bb = o.bindMatrix.elements;
        for (let k = 0; k < 16; k++) {
          if (Math.abs(ba[k] - bb[k]) > 1e-6) return;
        }
        if (lead.bindMode !== o.bindMode) return;
        o.skeleton = a;
        compatible.push(o);
      });
      const PERF = getPerfApi();
      if (!lead || !PERF || !PERF.isDepthOccluderMaterial || !THREE.SkinnedMesh) return;

      const covered = [];
      let key = archetype;
      for (let i = 0; i < compatible.length; i++) {
        const o = compatible[i];
        const attrs = o.geometry.attributes;
        if (!attrs.position || !attrs.skinIndex || !attrs.skinWeight) continue;
        if (Array.isArray(o.material) || !PERF.isDepthOccluderMaterial(o.material)) continue;
        if (o.children && o.children.length > 0) continue;
        covered.push(o);
        key += "|" + o.geometry.uuid;
      }
      if (covered.length < 2) return;

      let geo = workerDepthProxyGeos.get(key);
      if (!geo) {
        let totalVerts = 0;
        let totalIdx = 0;
        for (let i = 0; i < covered.length; i++) {
          const g = covered[i].geometry;
          totalVerts += g.attributes.position.count;
          totalIdx += g.index ? g.index.count : g.attributes.position.count;
        }
        const pos = new Float32Array(totalVerts * 3);
        const skinIdx = new Uint16Array(totalVerts * 4);
        const skinWgt = new Float32Array(totalVerts * 4);
        const idx = totalVerts > 65535 ? new Uint32Array(totalIdx) : new Uint16Array(totalIdx);
        let vOff = 0;
        let iOff = 0;
        for (let i = 0; i < covered.length; i++) {
          const g = covered[i].geometry;
          const pa = g.attributes.position;
          const si = g.attributes.skinIndex;
          const sw = g.attributes.skinWeight;
          const pc = pa.count;
          for (let v = 0; v < pc; v++) {
            const o3 = (vOff + v) * 3;
            const o4 = (vOff + v) * 4;
            pos[o3] = pa.getX(v); pos[o3 + 1] = pa.getY(v); pos[o3 + 2] = pa.getZ(v);
            skinIdx[o4] = si.getX(v); skinIdx[o4 + 1] = si.getY(v); skinIdx[o4 + 2] = si.getZ(v); skinIdx[o4 + 3] = si.getW(v);
            skinWgt[o4] = sw.getX(v); skinWgt[o4 + 1] = sw.getY(v); skinWgt[o4 + 2] = sw.getZ(v); skinWgt[o4 + 3] = sw.getW(v);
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
        geo = trackGeo(new THREE.BufferGeometry());
        geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
        geo.setAttribute("skinIndex", new THREE.BufferAttribute(skinIdx, 4));
        geo.setAttribute("skinWeight", new THREE.BufferAttribute(skinWgt, 4));
        geo.setIndex(new THREE.BufferAttribute(idx, 1));
        workerDepthProxyGeos.set(key, geo);
      }

      const proxy = new THREE.SkinnedMesh(geo, getDepthProxyMat());
      proxy.name = "worker_depth_proxy";
      proxy.bindMode = lead.bindMode;
      proxy.bind(lead.skeleton, lead.bindMatrix.clone());
      proxy.visible = false;
      proxy.castShadow = false;
      proxy.receiveShadow = false;
      proxy.userData.depthProxy = true;
      proxy.userData.ptIgnore = true;
      lead.parent.add(proxy);
      for (let i = 0; i < covered.length; i++) covered[i].userData.hasDepthProxy = true;
    }

    // Zero-allocation GPU InstancedMesh updater spinning EVERY brushed-steel roller at exact omega = v / r!
    function updateSpinningConveyorRollers(dt) {
      if (!convRollerMeta || convRollerCount <= 0 || convRollerBatches.length === 0) return;
      const invR = 1.0 / (FSIM.CONVEYOR_ROLLER_RADIUS || 0.032);
      const speedMult = factoryState && factoryState.surgeDensity ? 1.45 : 1.0;
      const bCount = convRollerBatches.length;

      for (let i = 0; i < convRollerCount; i++) {
        const o8 = i * 8;
        const wx = convRollerMeta[o8];
        const wy = convRollerMeta[o8 + 1];
        const wz = convRollerMeta[o8 + 2];
        const dir = convRollerMeta[o8 + 3] | 0;
        const spd = convRollerMeta[o8 + 4] * speedMult;
        // Negative local-Z rotation rolls top surface smoothly forward along +X!
        const theta = (convRollerMeta[o8 + 5] - spd * invR * dt) % (Math.PI * 2);
        convRollerMeta[o8 + 5] = theta;
        const vIdx = convRollerMeta[o8 + 6] | 0;
        const vSlot = convRollerMeta[o8 + 7] | 0;

        const c = DIR_COS[dir];
        const s = DIR_SIN[dir];
        const ct = Math.cos(theta);
        const st = Math.sin(theta);

        const m0 = c * ct;  const m1 = st; const m2 = -s * ct;
        const m4 = -c * st; const m5 = ct; const m6 =  s * st;
        const m8 = s;       const m9 = 0;  const m10 = c;
        const o = vSlot * 16;

        const vBatches = convRollerBatchesByVariant[vIdx] || convRollerBatches;
        const vbLen = vBatches.length;
        for (let b = 0; b < vbLen; b++) {
          if (dt > 0 && vBatches[b].userData.isStaticCollar) continue;
          const arr = vBatches[b].instanceMatrix.array;
          arr[o]      = m0; arr[o + 1]  = m1; arr[o + 2]  = m2;  arr[o + 3]  = 0;
          arr[o + 4]  = m4; arr[o + 5]  = m5; arr[o + 6]  = m6;  arr[o + 7]  = 0;
          arr[o + 8]  = m8; arr[o + 9]  = m9; arr[o + 10] = m10; arr[o + 11] = 0;
          arr[o + 12] = wx; arr[o + 13] = wy; arr[o + 14] = wz;  arr[o + 15] = 1;
        }
      }
      for (let b = 0; b < bCount; b++) {
        if (dt > 0 && convRollerBatches[b].userData.isStaticCollar) continue;
        convRollerBatches[b].instanceMatrix.needsUpdate = true;
      }
    }

    // ===================== Animated 3D Autonomous Guided Vehicles (AGVs) =====================
    function buildSingleAgvMesh() {
      const root = new THREE.Group();
      // The whole vehicle drives every frame: batching treats everything below it as live transforms
      root.userData.dynamic = true;

      // Grounded tight Contact-AO shadow decal strictly under AGV chassis (zero glowing holographic floor chevron overlays!)
      addContactAoDecal(root, 1.24, 0.86, false);

      // Inertial suspension pitch pivot so chassis dips subtly on braking & lifts slightly on acceleration!
      const tiltGroup = new THREE.Group();
      root.add(tiltGroup);

      // Prefer Blender photorealistic PBR AGV Pallet-Tug (agv_tug) with LiDAR domes, scissor lift deck & Euro-pallet!
      const agvClone = cloneBlenderEquipment("agv_tug");
      if (agvClone) {
        tiltGroup.add(agvClone);
        blenderAgvCount++;
        const wheels = [];
        const wNames = ["agv_wheel_fl", "agv_wheel_fr", "agv_wheel_rl", "agv_wheel_rr"];
        for (let i = 0; i < wNames.length; i++) {
          const wObj = agvClone.getObjectByName(wNames[i]);
          if (wObj) wheels.push(wObj);
        }
        const lidars = [];
        const lf = agvClone.getObjectByName("agv_lidar_f");
        const lr = agvClone.getObjectByName("agv_lidar_r");
        if (lf) lidars.push(lf);
        if (lr) lidars.push(lr);
        const beaconSpin = agvClone.getObjectByName("agv_beacon_spin") || new THREE.Group();
        const liftDeck = agvClone.getObjectByName("agv_lift_deck") || null;
        const billetCargo = agvClone.getObjectByName("agv_cargo_billet") || new THREE.Group();
        const palletCargo = agvClone.getObjectByName("agv_cargo_pallet") || new THREE.Group();
        return {
          root: root,
          tiltGroup: tiltGroup,
          liftDeck: liftDeck,
          liftDeckBaseY: liftDeck ? liftDeck.position.y : 0.388,
          wheels: wheels,
          lidars: lidars,
          beaconSpin: beaconSpin,
          billetCargo: billetCargo,
          palletCargo: palletCargo
        };
      }

      // Sleek yellow-and-charcoal low-profile AMR/AGV pallet-tug chassis (fallback before GLB load)
      const chassis = new THREE.Mesh(GEO.agvBody, MAT.agvChassis);
      chassis.castShadow = true;
      chassis.receiveShadow = true;
      tiltGroup.add(chassis);

      // 4 Spinning Rubber Caster Wheels with brushed steel hubs
      const wheels = [];
      const wheelCoords = [
        [0.36, 0.095, -0.34],
        [0.36, 0.095, 0.34],
        [-0.36, 0.095, -0.34],
        [-0.36, 0.095, 0.34]
      ];
      for (let i = 0; i < wheelCoords.length; i++) {
        const wMesh = new THREE.Mesh(GEO.agvWheel, MAT.agvWheel);
        wMesh.position.set(wheelCoords[i][0], wheelCoords[i][1], wheelCoords[i][2]);
        tiltGroup.add(wMesh);
        wheels.push(wMesh);
      }

      const frontBar = new THREE.Mesh(GEO.unitBox, MAT.agvLaserBar);
      frontBar.scale.set(0.025, 0.030, 0.42);
      frontBar.position.set(0.585, 0.16, 0);
      tiltGroup.add(frontBar);

      const rearBar = new THREE.Mesh(GEO.unitBox, MAT.agvRearLed);
      rearBar.scale.set(0.025, 0.030, 0.40);
      rearBar.position.set(-0.585, 0.16, 0);
      tiltGroup.add(rearBar);

      // Rotating Amber Safety Roof Beacon (dome + spinning bright reflector bar)
      const beaconDome = new THREE.Mesh(GEO.beaconCyl, MAT.agvBeaconDome);
      beaconDome.scale.set(1.18, 1.05, 1.18);
      beaconDome.position.set(-0.50, 0.88, 0);
      tiltGroup.add(beaconDome);

      const beaconSpin = new THREE.Group();
      beaconSpin.position.set(-0.50, 0.88, 0);
      const reflector = new THREE.Mesh(GEO.unitBox, MAT.agvBeaconCore);
      reflector.scale.set(0.09, 0.095, 0.024);
      beaconSpin.add(reflector);
      tiltGroup.add(beaconSpin);

      const liftDeck = new THREE.Group();
      liftDeck.position.set(0, 0.36, 0);
      tiltGroup.add(liftDeck);

      // Cargo A: Inbound Aluminum Billet Crate Payload
      const billetCargo = new THREE.Mesh(GEO.agvBilletCrate, MAT.agvBilletCrate);
      billetCargo.castShadow = true;
      liftDeck.add(billetCargo);

      // Cargo B: Outbound Shrink-Wrapped Meridian Auto Finished Shipping Pallet
      const palletCargo = new THREE.Group();
      const pBase = new THREE.Mesh(GEO.agvPalletBase, MAT.agvChassis);
      pBase.castShadow = true;
      palletCargo.add(pBase);

      let cIdx = 0;
      for (let cy = 0; cy < 2; cy++) {
        for (let cx = -1; cx <= 1; cx += 2) {
          for (let cz = -1; cz <= 1; cz += 2) {
            const cMat = (MAT.cartonVariants && MAT.cartonVariants[cIdx % MAT.cartonVariants.length]) || MAT.meridianBox;
            const carton = new THREE.Mesh(GEO.unitBox, cMat);
            carton.scale.set(0.36, 0.25, 0.28);
            carton.position.set(0.04 + cx * 0.19, 0.24 + cy * 0.26, cz * 0.15);
            carton.rotation.y = ((cIdx % 3) - 1) * 0.03;
            carton.castShadow = true;
            palletCargo.add(carton);
            cIdx++;
          }
        }
      }
      const wrap = new THREE.Mesh(GEO.unitBox, MAT.shrinkWrap);
      wrap.scale.set(0.79, 0.56, 0.62);
      wrap.position.set(0.04, 0.38, 0);
      palletCargo.add(wrap);
      liftDeck.add(palletCargo);

      return {
        root: root,
        tiltGroup: tiltGroup,
        liftDeck: liftDeck,
        liftDeckBaseY: 0.36,
        wheels: wheels,
        lidars: [],
        beaconSpin: beaconSpin,
        billetCargo: billetCargo,
        palletCargo: palletCargo
      };
    }

    function rebuildAgvVisuals() {
      if (!scene || !factoryState) return;
      if (agvInstancing) {
        agvInstancing.dispose();
        agvInstancing = null;
      }
      if (agvGroup) {
        scene.remove(agvGroup);
      }
      agvGroup = new THREE.Group();
      agvGroup.name = "factory_agv_fleet";
      agvVisuals = [];
      blenderAgvCount = 0;

      if (!factoryState.agvs || factoryState.agvs.length === 0 || factoryState.agvLayoutVersion !== factoryState.layoutVersion) {
        FSIM.rebuildAgvFleet(factoryState);
      }
      for (let i = 0; i < factoryState.agvs.length; i++) {
        const a = factoryState.agvs[i];
        const vis = buildSingleAgvMesh();
        vis.id = a.id;
        vis.root.position.set(a.x, 0, a.z);
        vis.root.rotation.y = a.yaw;
        vis.billetCargo.visible = (a.cargo === "billet_crate");
        vis.palletCargo.visible = (a.cargo !== "billet_crate");
        agvGroup.add(vis.root);
        agvVisuals.push(vis);
      }
      scene.add(agvGroup);
    }

    function syncAgvVisuals(elapsed) {
      if (!factoryState || !factoryState.agvs) return;
      if (agvVisuals.length !== factoryState.agvs.length) {
        rebuildAgvVisuals();
        optimizeFactoryBatches();
      }

      for (let i = 0; i < agvVisuals.length; i++) {
        const vis = agvVisuals[i];
        const a = factoryState.agvs[i];
        if (!a) continue;
        vis.root.position.set(a.x, 0, a.z);
        vis.root.rotation.y = a.yaw;
        // Apply subtle inertial suspension pitch (nose dips under braking, lifts under acceleration!)
        if (vis.tiltGroup) {
          vis.tiltGroup.rotation.z = -(a.pitch || 0);
        }
        // Visibly raise/lower hydraulic scissor lift deck during billet/dock transfers!
        if (vis.liftDeck) {
          vis.liftDeck.position.y = vis.liftDeckBaseY + (a.liftHeight || 0);
        }
        vis.beaconSpin.rotation.y = a.beaconAngle;
        for (let w = 0; w < vis.wheels.length; w++) {
          vis.wheels[w].rotation.z = -a.wheelAngle;
        }
        if (vis.lidars && vis.lidars.length) {
          for (let l = 0; l < vis.lidars.length; l++) {
            vis.lidars[l].rotation.y = elapsed * (l === 0 ? 8.5 : -8.5);
          }
        }
        const isBillet = a.cargo === "billet_crate";
        if (vis.billetCargo.visible !== isBillet) vis.billetCargo.visible = isBillet;
        if (vis.palletCargo.visible === isBillet) vis.palletCargo.visible = !isBillet;
      }
    }

    // ===================== Blender-Sculpted Plant-Floor Workers (crew_workers.glb) =====================
    function rebuildWorkerVisuals() {
      if (!scene || !factoryState) return;
      if (workerInstancing) {
        workerInstancing.dispose();
        workerInstancing = null;
      }
      if (workerGroup) {
        // Shared GLB resources are tagged sharedCrewTemplate; never dispose them here -> guaranteed +0 GPU leaks!
        scene.remove(workerGroup);
      }
      workerGroup = new THREE.Group();
      workerGroup.name = "factory_plant_workers";
      workerVisuals = [];

      const assignments = FSIM.computeWorkerAssignments(factoryState, getSimState());
      const crewGlb = getCrewGlb();

      for (let i = 0; i < assignments.length; i++) {
        const w = assignments[i];

        // Add freestanding QC/Supervisor SCADA pedestal console when Tier 3+ robot cell steps human out
        if (w.hasSupervisorConsole && w.consolePos) {
          const con = new THREE.Group();
          con.position.set(w.consolePos.x, 0, w.consolePos.z);
          // Face SCADA monitor cleanly toward the standing supervisor
          con.rotation.y = Math.atan2(w.x - w.consolePos.x, w.z - w.consolePos.z);
          const ped = new THREE.Mesh(GEO.supervisorConsole, MAT.agvChassis);
          ped.castShadow = true;
          con.add(ped);

          const screen = new THREE.Mesh(GEO.unitPlane, MAT.scadaScreen);
          screen.scale.set(0.36, 0.23, 1);
          screen.position.set(0, 1.148, 0.082);
          screen.rotation.x = -0.45;
          con.add(screen);
          workerGroup.add(con);
        }

        const src = crewGlb ? crewGlb.getObjectByName(w.archetype) : null;
        if (!src) continue;

        const holder = new THREE.Group();
        holder.name = w.id;
        // Workers breathe and shift weight every frame: batching treats their rigid props as live transforms
        holder.userData.dynamic = true;
        holder.position.set(w.x, 0, w.z);
        holder.rotation.y = w.rotY;

        // Grounded tight Contact-AO shadow decal strictly under worker boots (y = 0.008)
        addContactAoDecal(holder, 0.54, 0.54, true);

        const clone = src.clone(true);
        // Ensure WebGL2 MSAA alphaToCoverage on hair wisps & physical workwear/skin sheen on plant-floor workers
        const ldWorker = typeof window !== "undefined" ? window.EPIPHANY_LOOKDEV : null;
        clone.traverse(function (o) {
          if (!o.isMesh || !o.material) return;
          const applyWorkerOptics = function (m) {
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
            if (!(m.userData && m.userData.r147HumanOptics) && ldWorker && ldWorker.upgradeStandardToPhysical) {
              if (nm.indexOf("skin") !== -1 || nm.indexOf("face") !== -1) {
                const pm = ldWorker.upgradeStandardToPhysical(THREE, m, { sheen: 0.28, sheenRoughness: 0.62, sheenColor: 0xffd2b8 });
                pm.userData.r147HumanOptics = true;
                return pm;
              }
              if (nm.indexOf("shirt") !== -1 || nm.indexOf("denim") !== -1 || nm.indexOf("jacket") !== -1 || nm.indexOf("hoodie") !== -1 || nm.indexOf("torso") !== -1 || nm.indexOf("vest") !== -1 || nm.indexOf("cargo") !== -1 || nm.indexOf("pants") !== -1) {
                const pm = ldWorker.upgradeStandardToPhysical(THREE, m, { sheen: 0.45, sheenRoughness: 0.72, sheenColor: 0xe6e0d8 });
                pm.userData.r147HumanOptics = true;
                return pm;
              }
            }
            return m;
          };
          if (Array.isArray(o.material)) {
            o.material = o.material.map(applyWorkerOptics);
          } else {
            o.material = applyWorkerOptics(o.material);
          }
        });
        clone.scale.setScalar(0.96);
        holder.add(clone);
        optimizeWorkerSkinning(w.archetype, clone);

        const head = findPivotByPrefix(clone, "head");
        const armL = findPivotByPrefix(clone, "arm_l");
        const armR = findPivotByPrefix(clone, "arm_r");
        const forearmL = findPivotByPrefix(clone, "forearm_l");
        const forearmR = findPivotByPrefix(clone, "forearm_r");

        // Natural industrial stance by role
        if (w.animMode === "assembly") {
          if (armL) armL.rotation.set(-0.46, 0.0, -0.08);
          if (armR) armR.rotation.set(-0.50, 0.0, 0.08);
          if (forearmL) forearmL.rotation.set(-0.22, 0.16, 0);
          if (forearmR) forearmR.rotation.set(-0.26, -0.16, 0);
          if (head) head.rotation.set(0.24, 0, 0);
        } else if (w.animMode === "caliper_inspect") {
          if (armL) armL.rotation.set(-0.48, 0.06, -0.14);
          if (armR) armR.rotation.set(-0.54, -0.08, 0.14);
          if (forearmL) forearmL.rotation.set(-0.42, 0.28, 0);
          if (forearmR) forearmR.rotation.set(-0.44, -0.28, 0);
          if (head) head.rotation.set(0.26, 0, 0);
          // Gleaming brushed-steel vernier caliper held by QC Leak Tester inspector
          const caliper = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
          caliper.scale.set(0.20, 0.028, 0.018);
          caliper.position.set(0.02, 1.16, 0.34);
          caliper.rotation.y = 0.24;
          holder.add(caliper);
        } else if (w.animMode === "qc_supervisor") {
          if (armL) armL.rotation.set(-0.26, 0.0, -0.08);
          if (armR) armR.rotation.set(-0.44, -0.06, 0.08);
          if (forearmL) forearmL.rotation.set(-0.32, 0.18, 0);
          if (forearmR) forearmR.rotation.set(-0.36, -0.12, 0);
          if (head) head.rotation.set(0.14, 0, 0);
        } else {
          // CNC / Swiss G-code HMI operator
          if (armL) armL.rotation.set(-0.24, 0.0, -0.08);
          if (armR) armR.rotation.set(-0.46, -0.08, 0.10);
          if (forearmL) forearmL.rotation.set(-0.28, 0.12, 0);
          if (forearmR) forearmR.rotation.set(-0.34, -0.12, 0);
          if (head) head.rotation.set(0.12, 0, 0);
        }

        workerGroup.add(holder);
        workerVisuals.push({
          id: w.id,
          machineId: w.machineId,
          animMode: w.animMode,
          phase: w.phase,
          root: holder,
          baseX: w.x,
          baseZ: w.z,
          head: head,
          armL: armL,
          armR: armR,
          forearmL: forearmL,
          forearmR: forearmR,
          baseRotY: w.rotY
        });
      }

      scene.add(workerGroup);
      scene.userData.__depthPrePassDirty = true;
    }

    // Smooth human gaze saccade helper: holds steady fixation for ~2.2s, then snaps smoothly in ~0.22s!
    function evalGazeSaccade(tSec, seed) {
      const period = 2.6 + (seed % 0.9);
      const u = ((tSec + seed * 1.7) % period) / period;
      const idx = Math.floor((tSec + seed * 1.7) / period);
      const targetA = (idx % 2 === 0) ? -0.22 : 0.24;
      const targetB = ((idx + 1) % 2 === 0) ? -0.22 : 0.24;
      if (u < 0.86) return targetA;
      const s = (u - 0.86) / 0.14;
      const ease = s * s * (3 - 2 * s);
      return targetA + (targetB - targetA) * ease;
    }

    function animateWorkers(elapsed) {
      for (let i = 0; i < workerVisuals.length; i++) {
        const w = workerVisuals[i];
        const m = factoryState && factoryState.machines ? factoryState.machines[w.machineId] : null;
        const speed = (m && m.status === "running") ? 1.0 : 0.35;
        const t = elapsed * 1.85 * speed + w.phase;

        // Asynchronous human micro-motion: diaphragmatic breathing (0.24Hz) + subtle hip weight-shift (0.12Hz)!
        const breath = Math.sin(elapsed * (1.45 + (i % 3) * 0.14) + w.phase * 2.1);
        const weightShift = Math.sin(elapsed * (0.72 + (i % 4) * 0.09) + w.phase * 1.3);
        const saccadeYaw = evalGazeSaccade(elapsed, w.phase + i * 0.63);
        if (w.root) {
          w.root.position.y = Math.max(0, breath * 0.004);
          w.root.rotation.y = w.baseRotY + weightShift * 0.038;
          w.root.rotation.z = weightShift * 0.014;
        }

        if (w.animMode === "assembly") {
          if (w.armL) w.armL.rotation.x = -0.46 + Math.sin(t * 1.3) * 0.12 + breath * 0.015;
          if (w.armR) w.armR.rotation.x = -0.50 + Math.cos(t * 1.55) * 0.14 + breath * 0.015;
          if (w.forearmL) w.forearmL.rotation.x = -0.22 + Math.sin(t * 1.75) * 0.16;
          if (w.forearmR) w.forearmR.rotation.x = -0.26 + Math.cos(t * 1.95) * 0.18;
          if (w.head) {
            w.head.rotation.x = 0.22 + breath * 0.025;
            w.head.rotation.y = saccadeYaw * 0.65;
          }
        } else if (w.animMode === "caliper_inspect") {
          if (w.armL) w.armL.rotation.x = -0.48 + Math.sin(t * 0.85) * 0.07 + breath * 0.015;
          if (w.armR) w.armR.rotation.x = -0.54 + Math.cos(t * 1.15) * 0.09 + breath * 0.015;
          if (w.forearmR) w.forearmR.rotation.y = -0.28 + Math.sin(t * 1.4) * 0.10;
          if (w.head) {
            w.head.rotation.x = 0.24 + breath * 0.028;
            w.head.rotation.y = saccadeYaw * 0.85;
          }
        } else if (w.animMode === "qc_supervisor") {
          if (w.armR) w.armR.rotation.x = -0.44 + Math.sin(t * 1.1) * 0.08 + breath * 0.015;
          if (w.forearmR) w.forearmR.rotation.x = -0.36 + Math.sin(t * 2.1) * 0.09;
          if (w.head) {
            w.head.rotation.x = 0.08 + (saccadeYaw > 0 ? 0.06 : -0.04) + breath * 0.02;
            w.head.rotation.y = saccadeYaw * 1.15;
          }
        } else {
          // CNC / Swiss G-code pendant LCD vs machining window realistic gaze saccades + subtle keypad taps
          if (w.armL) w.armL.rotation.x = -0.24 + breath * 0.018;
          if (w.armR) w.armR.rotation.x = -0.46 + Math.sin(t * 1.2) * 0.08 + breath * 0.015;
          if (w.forearmR) w.forearmR.rotation.x = -0.34 + Math.cos(t * 2.3) * 0.09;
          if (w.head) {
            w.head.rotation.x = 0.11 + (saccadeYaw < 0 ? 0.05 : -0.02) + breath * 0.022;
            w.head.rotation.y = -0.06 + saccadeYaw;
          }
        }
      }
    }

    function onCrewGlbReady() {
      if (mounted && scene && factoryState) {
        rebuildWorkerVisuals();
        optimizeFactoryBatches();
        markShadowsDirty();
      }
    }

    function onFactoryMachinesGlbReady() {
      if (mounted && scene && factoryState) {
        buildEnvironment();
        rebuildFactoryScene();
      }
    }

    // ===================== Animate Robotics, Spindles, Spinning Rollers, Sparks & Andon Board =====================
    function animateMachines(dt, elapsed) {
      // Spin EVERY galvanized conveyor's brushed-steel rollers at exact omega = v / r!
      updateSpinningConveyorRollers(dt);

      if (beltTex) {
        const scrollStep = dt * (factoryState.surgeDensity ? 2.8 : 1.25);
        beltTex.offset.x = (beltTex.offset.x - scrollStep) % 1;
        if (beltRoughTex) beltRoughTex.offset.x = beltTex.offset.x;
        if (beltBumpTex) beltBumpTex.offset.x = beltTex.offset.x;
      }

      for (let vi = 0; vi < machineVisualList.length; vi++) {
        const vis = machineVisualList[vi];
        const m = factoryState.machines[vis.id];
        if (!m) continue;

        // 1. Live Andon Stack-Light beacon color
        if (vis.beacon) {
          const beaconStatus = m.status === "blocked" ? 2 : m.status === "starved" ? 1 : 0;
          const bGrp = vis.beacon.group;
          if (bGrp.status[vis.beacon.index] !== beaconStatus) {
            bGrp.status[vis.beacon.index] = beaconStatus;
            bGrp.dirty = true;
          }
        } else if (vis.lightMesh) {
          const targetMat = m.status === "blocked" ? MAT.lightRed : m.status === "starved" ? MAT.lightAmber : MAT.lightGreen;
          if (vis.lightMesh.material !== targetMat) vis.lightMesh.material = targetMat;
        }

        const running = m.status === "running";
        const ph = m.animPhase;
        const a = vis.anim;

        // 2. Synchronized CNC Z-Axis Plunge, 5-Axis Trunnion Tilt/Index & High-Speed Spindle Rotation
        if (a.spindle && running) {
          if (a.spindleAxis === "x") {
            a.spindle.rotation.x += dt * 26.0;
          } else {
            a.spindle.rotation.y += dt * 24.0;
          }
        }
        if (a.spindleZ) {
          const baseZ = typeof a.spindleZBaseY === "number" ? a.spindleZBaseY : 1.56;
          if (running) {
            const u = ((ph * 0.36) % 1 + 1) % 1;
            let plunge = 0;
            if (u < 0.22) {
              const s = u / 0.22;
              plunge = s * s * (3 - 2 * s);
            } else if (u < 0.68) {
              plunge = 1.0 - Math.sin((u - 0.22) * 18.0) * 0.03;
            } else if (u < 0.86) {
              const s = (u - 0.68) / 0.18;
              plunge = 1.0 - s * s * (3 - 2 * s);
            }
            // Retracted baseZ=1.56 -> tip at 1.215m (clear above 1.158m workpiece); engaged plunge=-0.075 -> tip at 1.140m cutting workpiece!
            a.spindleZ.position.y = baseZ - plunge * 0.075;
            const toolTipY = a.spindleZ.position.y - 0.345;
            // Emit sparks strictly while tool bit is physically embedded in workpiece AND before retract lift begins (zero mid-air sparks!)
            m.cncCutting = toolTipY <= 1.152 && u >= 0.22 && u <= 0.62;
            m.cncCutY = Math.max(1.138, Math.min(1.154, toolTipY));
            if (a.trunnion) {
              a.trunnion.rotation.x = Math.sin(ph * 0.18) * 0.14;
              a.trunnion.rotation.y = Math.sin(ph * 0.09) * 0.22;
            }
          } else {
            a.spindleZ.position.y = baseZ;
            m.cncCutting = false;
            m.cncCutY = 1.150;
          }
        } else if (m.type === "swiss_lathe") {
          const uSw = ((ph * 0.42) % 1 + 1) % 1;
          m.cncCutting = running && (uSw >= 0.24 && uSw <= 0.68);
          m.cncCutY = 1.22;
        }
        if (a.carousel && running) {
          a.carousel.rotation.y += dt * 0.65;
        }

        // 3. Hydraulic Billet Feeder Pusher Stroke Sync
        if (a.pusher) {
          const baseX = typeof a.pusherBaseX === "number" ? a.pusherBaseX : 0.08;
          const stroke = running ? FSIM.evalFeederPusherCycle(ph * 0.42) : 0;
          a.pusher.position.x = baseX + stroke * 0.22;
        }

        // 4. Pneumatic Leak-Tester Clamping Dwell Ram Sync
        if (a.pressHead) {
          const baseY = typeof a.pressBaseY === "number" ? a.pressBaseY : 1.44;
          const clampState = running ? FSIM.evalLeakClampCycle(ph * 0.45) : IDLE_LEAK_CLAMP;
          a.pressHead.position.y = baseY - clampState.stroke * 0.25;
          if (!vis.beacon && vis.lightMesh && running && clampState.passPulse && m.type === "leak_tester") {
            vis.lightMesh.material = MAT.lightGreen;
          }
        }

        // 5. Trapezoidal-Velocity 6-Axis Industrial Robot Kinematics + Pneumatic Parallel-Jaw Gripper!
        if (a.robots) {
          let anyContact = false;
          for (let r = 0; r < a.robots.length; r++) {
            const rb = a.robots[r];
            const cycleU = running ? (ph * 0.28 + r * 0.5) : 0;
            const kin = running ? FSIM.evalRobotKinematics(cycleU) : IDLE_ROBOT_KIN;
            const baseYaw = typeof rb.baseYaw === "number" ? rb.baseYaw : 0;
            const useBlenderDir = typeof rb.baseYaw === "number";
            rb.waist.rotation.y = baseYaw + kin.waist;
            if (useBlenderDir) {
              rb.shoulder.rotation.x = kin.shoulder;
              rb.elbow.rotation.x = kin.elbow;
            } else {
              rb.shoulder.rotation.x = (rb.mirror ? -1 : 1) * kin.shoulder;
              rb.elbow.rotation.x = (rb.mirror ? 1 : -1) * kin.elbow;
            }
            const jawShift = (1.0 - kin.jawOpen) * 0.018;
            if (rb.jawL) rb.jawL.position.x = rb.jawLBaseX + jawShift;
            if (rb.jawR) rb.jawR.position.x = rb.jawRBaseX - jawShift;
            if (kin.contactDwell) anyContact = true;
            if (rb.flash) {
              rb.flash.material.opacity = (kin.contactDwell || m.torqueFlash > 0.25) ? 0.72 : 0;
            }
          }
          m.robotContactDwell = anyContact;
        }

        // 6. Tier 4 Dual-Gantry High-Speed Counter-Phase Linear Servo Heads
        if (a.gantryA && a.gantryB) {
          const swing = running ? Math.sin(ph * 3.4) * 0.22 : 0;
          a.gantryA.position.z = -0.20 + swing;
          a.gantryB.position.z = 0.20 - swing;
          a.gantryA.position.y = 2.08 + (running ? Math.cos(ph * 6.8) * 0.08 : 0);
          a.gantryB.position.y = 2.08 - (running ? Math.cos(ph * 6.8) * 0.08 : 0);
        }

        // 7. Palletizer gantry vacuum suction head & WIP rotary accumulator spin
        if (a.palletHead && running) {
          const py0 = typeof a.palletHeadBaseY === "number" ? a.palletHeadBaseY : 1.56;
          const px0 = typeof a.palletHeadBaseX === "number" ? a.palletHeadBaseX : 0.04;
          a.palletHead.position.y = py0 + Math.sin(ph * 2.2) * 0.18;
          a.palletHead.position.x = px0 + Math.cos(ph * 1.1) * 0.14;
        } else if (a.palletArm && running) {
          a.palletArm.position.y = 1.48 + Math.sin(ph * 2.0) * 0.22;
          a.palletArm.rotation.y = Math.cos(ph * 1.4) * 0.35;
        }
        if (a.rotor && running) {
          a.rotor.rotation.y += dt * 0.72;
        }
      }
      flushBeaconBatches();

      // 8. Update parabolic floor-bouncing machining & robot sparks + AGV fleet + natural asynchronous workers
      updateSparks(dt);
      syncAgvVisuals(elapsed);
      animateWorkers(elapsed);

    }

    function updateAndonBoard(tel) {
      if (!andonCtx) return;
      const g = andonCtx;
      const w = andonCanvas.width;
      const h = andonCanvas.height;
      const pSpec = tel.productSpec || FSIM.getProductGenSpec(tel.productGen || 1);
      const shiftCode = tel.shiftCode || "1-SHIFT";
      const activeShifts = tel.activeShifts || 1;
      const shiftColor = activeShifts >= 3 ? "#38e094" : activeShifts === 2 ? "#57bce8" : "#f7c774";
      const shiftMultTxt = Number(tel.shiftThroughputMult || 1).toFixed(2) + "x " + shiftCode;
      const execTxt = "ORG " + (tel.orgExecCount || 0) + "/" + (tel.orgTotalRoles || 6) + " | " + (tel.orgHeadcount || (1 + (tel.plantStaffCount || 0))) + " HC";

      g.fillStyle = "#0a0e13";
      g.fillRect(0, 0, w, h);
      g.strokeStyle = "#9c7026";
      g.lineWidth = 5;
      g.strokeRect(8, 8, w - 16, h - 16);

      // Top Title (muted amber-gold industrial LED readout, zero bloom halo!)
      g.fillStyle = "#cfa55c";
      g.font = "bold 20px monospace";
      g.fillText("EPIPHANY | " + tel.facilityName.toUpperCase(), 24, 46);

      // Shift Mode Status Pill (1-SHIFT / 2-SHIFT / 3-SHIFT 24/7)
      g.fillStyle = activeShifts >= 3 ? "#0e221a" : activeShifts === 2 ? "#101f2b" : "#1f1910";
      g.fillRect(408, 18, 178, 40);
      g.strokeStyle = shiftColor;
      g.lineWidth = 2;
      g.strokeRect(408, 18, 178, 40);
      g.fillStyle = shiftColor;
      g.font = "bold 19px monospace";
      g.textAlign = "center";
      g.fillText(shiftCode, 497, 45);
      g.textAlign = "left";

      // Active Product Gen badge on top right
      const genText = pSpec.code + ": " + pSpec.short.toUpperCase() + " ($" + pSpec.aspUsd + ")";
      g.fillStyle = "#101922";
      g.fillRect(598, 18, 402, 40);
      g.strokeStyle = "#3a8c72";
      g.lineWidth = 2;
      g.strokeRect(598, 18, 402, 40);
      g.fillStyle = "#62bf9a";
      g.font = "bold 19px monospace";
      g.fillText(genText, 612, 45);

      const cols = [
        { lbl: "UNITS/HR", val: tel.unitsPerHour.toLocaleString(), sub: shiftMultTxt, col: "#3ab87c" },
        { lbl: "OEE %", val: tel.oeePct.toFixed(1) + "%", sub: "SCRAP " + tel.scrapRatePct.toFixed(2) + "%", col: tel.oeePct >= 75 ? "#3ab87c" : "#cfa358" },
        { lbl: "LIVE PARTS", val: tel.activeParts.toLocaleString(), sub: "GEN " + (tel.productGen || 1) + " FLOW", col: "#4fa2cc" },
        { lbl: "ACTIVE AGVS", val: String(tel.activeAgvs || 0) + " AMR", sub: "AISLE LOOP", col: "#cfa358" },
        { lbl: "PLANT STAFF", val: String(tel.plantStaffCount || 0) + " OPS", sub: execTxt, col: "#68c298" }
      ];
      const boxW = 186;
      const gap = 10;
      for (let i = 0; i < cols.length; i++) {
        const x = 26 + i * (boxW + gap);
        g.fillStyle = "#0e141b";
        g.fillRect(x, 74, boxW, 156);
        g.strokeStyle = "rgba(156, 172, 188, 0.20)";
        g.lineWidth = 1.5;
        g.strokeRect(x, 74, boxW, 156);

        g.fillStyle = "#7a8898";
        g.font = "bold 16px monospace";
        g.fillText(cols[i].lbl, x + 12, 108);

        g.fillStyle = cols[i].col;
        g.font = "bold 32px monospace";
        g.fillText(cols[i].val, x + 12, 168);

        g.fillStyle = "#95a4b4";
        g.font = "bold 15px monospace";
        g.fillText(cols[i].sub, x + 12, 209);
      }

      // Authentic dusty plant LED matrix scanlines & matte anti-glare bezel vignette
      g.fillStyle = "rgba(0, 0, 0, 0.24)";
      for (let y = 0; y < h; y += 5) {
        g.fillRect(10, y, w - 20, 2);
      }
      const vig = g.createRadialGradient(w * 0.5, h * 0.5, h * 0.3, w * 0.5, h * 0.5, w * 0.58);
      vig.addColorStop(0, "rgba(0, 0, 0, 0)");
      vig.addColorStop(1, "rgba(6, 8, 10, 0.36)");
      g.fillStyle = vig;
      g.fillRect(0, 0, w, h);
      andonTex.needsUpdate = true;
    }

    // ===================== Sleek Compact Factory Floor HUD & Inspector =====================
    function injectFactoryStyles() {
      if (styleEl) return;
      styleEl = document.createElement("style");
      styleEl.id = "epiphanyFactoryStyles";
      styleEl.textContent = [
        "#factoryHud { position: fixed; inset: 0; z-index: 22; pointer-events: none; font-family: var(--font-ui); }",
        "#factoryHud button, #factoryHud .fInteractive { pointer-events: auto; }",
        "#fTopHudStack { position: fixed; top: 10px; left: 12px; right: 12px; display: flex; flex-direction: column; gap: 6px; pointer-events: none; }",
        ".fTopBar { display: flex; justify-content: space-between; align-items: center; gap: 5px; flex-wrap: nowrap; }",
        ".fSubBar { display: flex; justify-content: space-between; align-items: center; gap: 6px; flex-wrap: wrap; pointer-events: none; }",
        ".fCluster { display: flex; align-items: center; gap: 4px; flex-wrap: nowrap; pointer-events: auto; }",
        ".fSwitch { display: inline-flex; padding: 2px; border-radius: 10px; background: rgba(11, 16, 23, 0.92); border: 1px solid rgba(186, 204, 224, 0.18); backdrop-filter: blur(8px); }",
        ".fSwitch button { border: 0; background: transparent; color: var(--ink-soft); padding: 5px 8px; border-radius: 7px; font: 600 11px/1 var(--font-ui); white-space: nowrap; transition: background 0.15s ease, color 0.15s ease; }",
        ".fSwitch button.active { background: linear-gradient(180deg, #e9a944 0%, #bd7e1f 100%); color: #120d06; font-weight: 700; }",
        ".fGenBar { display: inline-flex; align-items: center; gap: 5px; padding: 3px 6px; border-radius: 10px; background: rgba(11, 16, 23, 0.92); border: 1px solid rgba(186, 204, 224, 0.18); backdrop-filter: blur(8px); pointer-events: auto; max-width: 100%; }",
        ".fGenLbl { font: 700 9px/1 var(--font-mono); color: var(--ink-dim); text-transform: uppercase; letter-spacing: 0.08em; padding: 0 3px; }",
        ".fGenBtn { border: 1px solid rgba(186, 204, 224, 0.16); background: rgba(18, 25, 34, 0.85); color: var(--ink-soft); padding: 4px 8px; border-radius: 7px; font: 700 10px/1 var(--font-mono); white-space: nowrap; transition: background 0.14s ease, border-color 0.14s ease, color 0.14s ease; }",
        ".fGenBtn:hover { border-color: rgba(230, 162, 60, 0.55); color: var(--ink); }",
        ".fGenBtn.active.g1 { background: rgba(56, 201, 138, 0.22); border-color: rgba(56, 201, 138, 0.72); color: #6ef5b8; }",
        ".fGenBtn.active.g2 { background: rgba(244, 190, 76, 0.24); border-color: rgba(244, 190, 76, 0.78); color: #ffe08a; }",
        ".fGenBtn.active.g3 { background: rgba(56, 216, 255, 0.22); border-color: rgba(56, 216, 255, 0.78); color: #78f2ff; }",
        ".fGenTag { font: 700 11px/1 var(--font-mono); color: #6ef5b8; padding: 0 4px; white-space: nowrap; }",
        ".fGenTag.g2 { color: #ffe08a; }",
        ".fGenTag.g3 { color: #78f2ff; }",
        ".fKpi { display: inline-flex; align-items: center; gap: 4px; padding: 5px 7px; border-radius: 9px; background: rgba(12, 17, 24, 0.90); border: 1px solid rgba(186, 204, 224, 0.16); backdrop-filter: blur(8px); white-space: nowrap; }",
        ".fKpi .l { font: 600 9px/1 var(--font-mono); color: var(--ink-dim); text-transform: uppercase; letter-spacing: 0.05em; }",
        ".fKpi .v { font: 700 11.5px/1 var(--font-mono); color: var(--ink); font-variant-numeric: tabular-nums; }",
        ".fKpi.amber .v { color: var(--amber-hi); }",
        ".fKpi.emerald .v { color: var(--emerald); }",
        ".fKpi.cyan .v { color: var(--cyan); }",
        ".fBtn { display: inline-flex; align-items: center; gap: 4px; padding: 5px 8px; border-radius: 9px; border: 1px solid rgba(186, 204, 224, 0.20); background: rgba(14, 20, 28, 0.90); color: var(--ink); font: 600 11px/1 var(--font-ui); white-space: nowrap; backdrop-filter: blur(8px); transition: border-color 0.14s ease, background 0.14s ease; }",
        ".fBtn:hover { border-color: rgba(230, 162, 60, 0.55); background: rgba(24, 33, 45, 0.95); }",
        ".fBtn.active { border-color: rgba(247, 199, 116, 0.72); background: rgba(230, 162, 60, 0.22); color: var(--amber-hi); }",
        ".fBtn.surge { border-color: rgba(87, 188, 232, 0.55); background: rgba(24, 52, 74, 0.88); color: #bfeaff; }",
        ".fBtn.surge:hover { background: rgba(34, 72, 102, 0.94); }",
        ".fBtn.oem { border-color: rgba(230, 162, 60, 0.62); background: rgba(48, 34, 15, 0.90); color: #f7c774; font-weight: 700; }",
        ".fBtn.oem:hover { border-color: rgba(247, 199, 116, 0.88); background: rgba(66, 46, 18, 0.95); }",
        ".fBtn.oem.active { background: linear-gradient(180deg, #e9a944 0%, #bd7e1f 100%); color: #140f07; }",
        ".fBtn.heatmap { border-color: rgba(56, 216, 255, 0.45); background: rgba(14, 30, 42, 0.90); color: #a8ecff; }",
        ".fBtn.heatmap.active { border-color: rgba(56, 216, 255, 0.90); background: linear-gradient(180deg, rgba(28, 128, 168, 0.92), rgba(16, 82, 114, 0.94)); color: #e8fcff; box-shadow: 0 0 12px rgba(56, 216, 255, 0.35); }",
        ".fBtn.pmsweep { border-color: rgba(245, 166, 35, 0.72); background: rgba(54, 28, 14, 0.92); color: #ffd48a; font-weight: 700; }",
        ".fBtn.pmsweep:hover { border-color: rgba(255, 118, 92, 0.90); background: rgba(74, 34, 18, 0.96); }",
        ".fBtn.pmsweep.critical { border-color: rgba(255, 86, 76, 0.85); background: rgba(68, 18, 18, 0.94); color: #ffb3ae; }",
        ".fBtn.ptPill { border-color: rgba(114, 212, 168, 0.42); color: #b7fae0; }",
        ".fBtn.ptPill.active { background: rgba(56, 201, 138, 0.22); border-color: rgba(56, 201, 138, 0.78); color: #e6fff4; box-shadow: 0 0 12px rgba(56, 201, 138, 0.28); }",
        ".fPmDot { display: inline-block; width: 6px; height: 6px; border-radius: 50%; background: #ff5a52; box-shadow: 0 0 8px rgba(255, 90, 82, 0.9); }",
        "#fBottleneckBanner { pointer-events: auto; padding: 6px 10px; border-radius: 10px; background: rgba(10, 15, 22, 0.92); border: 1px solid rgba(87, 188, 232, 0.36); backdrop-filter: blur(10px); max-width: 100%; box-shadow: 0 8px 24px rgba(0,0,0,0.42); }",
        ".fHmRow { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; }",
        ".fHmLegend { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }",
        ".fHmChip { display: inline-flex; align-items: center; gap: 4px; padding: 3px 7px; border-radius: 999px; font: 700 10px/1 var(--font-mono); background: rgba(18, 26, 36, 0.9); border: 1px solid rgba(186, 204, 224, 0.16); color: var(--ink-soft); }",
        ".fHmChip.starved { border-color: rgba(59, 158, 255, 0.45); color: #88c8ff; }",
        ".fHmChip.optimal { border-color: rgba(36, 224, 138, 0.45); color: #6ef5b8; }",
        ".fHmChip.bottleneck { border-color: rgba(245, 166, 35, 0.52); color: #ffd07a; }",
        ".fHmChip.worn { border-color: rgba(255, 61, 54, 0.55); color: #ff9c96; }",
        ".fHmDot { display: inline-block; width: 7px; height: 7px; border-radius: 50%; }",
        ".fHmDot.starved { background: #3b9eff; }",
        ".fHmDot.optimal { background: #24e08a; }",
        ".fHmDot.bottleneck { background: #f5a623; }",
        ".fHmDot.worn { background: #ff3d36; }",
        ".fHmStat { font: 600 10px/1 var(--font-mono); color: var(--ink-dim); padding-left: 2px; }",
        ".fHmDiag { display: inline-flex; align-items: center; gap: 8px; padding: 4px 9px; border-radius: 8px; font: 700 11px/1.2 var(--font-mono); }",
        ".fHmDiag.bottleneck { background: rgba(62, 40, 12, 0.82); border: 1px solid rgba(245, 166, 35, 0.58); color: #ffd484; }",
        ".fHmDiag.worn { background: rgba(66, 18, 18, 0.86); border: 1px solid rgba(255, 76, 68, 0.64); color: #ffaba6; }",
        ".fHmDiag.optimal { background: rgba(14, 42, 30, 0.82); border: 1px solid rgba(56, 201, 138, 0.48); color: #7ef5be; }",
        ".fHmFocusBtn { border: 1px solid rgba(247, 199, 116, 0.55); background: rgba(230, 162, 60, 0.20); color: #ffe0a3; padding: 3px 7px; border-radius: 6px; font: 700 10px/1 var(--font-mono); cursor: pointer; }",
        ".fHmFocusBtn:hover { background: rgba(230, 162, 60, 0.36); }",
        "#fHeatmapOverlay { position: fixed; inset: 0; pointer-events: none; z-index: 21; overflow: hidden; }",
        ".fHmBadge { position: fixed; left: 0; top: 0; display: none; min-width: 58px; padding: 3px 6px 4px; border-radius: 7px; background: rgba(9, 14, 20, 0.90); border: 1px solid rgba(186, 204, 224, 0.24); box-shadow: 0 4px 14px rgba(0,0,0,0.5); pointer-events: none; }",
        ".fHmBadge.starved { border-color: rgba(59, 158, 255, 0.78); }",
        ".fHmBadge.optimal { border-color: rgba(36, 224, 138, 0.72); }",
        ".fHmBadge.bottleneck { border-color: rgba(245, 166, 35, 0.88); }",
        ".fHmBadge.worn { border-color: rgba(255, 61, 54, 0.92); background: rgba(46, 12, 14, 0.92); }",
        ".fHmBadgeTop { display: flex; justify-content: space-between; align-items: center; gap: 6px; font: 700 9.5px/1 var(--font-mono); color: var(--ink); margin-bottom: 3px; }",
        ".fHmTag { color: var(--ink-soft); }",
        ".fHmBadge.starved .fHmPct { color: #7cc4ff; }",
        ".fHmBadge.optimal .fHmPct { color: #5ef2b0; }",
        ".fHmBadge.bottleneck .fHmPct { color: #ffd07a; }",
        ".fHmBadge.worn .fHmPct { color: #ff8e85; }",
        ".fHmBar { width: 100%; height: 4px; border-radius: 99px; background: rgba(255, 255, 255, 0.12); overflow: hidden; }",
        ".fHmBarFill { height: 100%; border-radius: 99px; transition: width 0.18s ease; }",
        ".fHmBarFill.ok { background: #24e08a; }",
        ".fHmBarFill.warn { background: #f5a623; }",
        ".fHmBarFill.crit { background: #ff3d36; }",
        ".fBpStampsBar { position: fixed; left: 50%; bottom: 82px; transform: translateX(-50%); max-width: calc(100vw - 24px); display: flex; align-items: center; gap: 6px; padding: 5px 8px; border-radius: 11px; background: rgba(10, 15, 22, 0.94); border: 1px solid rgba(87, 188, 232, 0.34); backdrop-filter: blur(10px); overflow-x: auto; pointer-events: auto; box-shadow: 0 10px 28px rgba(0,0,0,0.48); scrollbar-width: thin; scrollbar-color: rgba(230, 162, 60, 0.55) rgba(12, 16, 22, 0.90); }",
        ".fBpStampsBar::-webkit-scrollbar { width: 7px; height: 7px; }",
        ".fBpStampsBar::-webkit-scrollbar-track { background: rgba(11, 16, 23, 0.92); border-radius: 99px; }",
        ".fBpStampsBar::-webkit-scrollbar-thumb { background: linear-gradient(180deg, rgba(230, 162, 60, 0.70), rgba(168, 112, 34, 0.70)); border-radius: 99px; }",
        ".fBpStampLbl { font: 700 9.5px/1 var(--font-mono); color: #78d8ff; letter-spacing: 0.08em; text-transform: uppercase; padding: 0 4px; white-space: nowrap; }",
        ".fStampBtn { flex: 0 0 auto; display: inline-flex; align-items: center; gap: 6px; padding: 5px 9px; border-radius: 8px; border: 1px solid rgba(87, 188, 232, 0.28); background: rgba(16, 26, 38, 0.88); color: var(--ink); font: 600 11px/1.1 var(--font-ui); white-space: nowrap; cursor: pointer; transition: border-color 0.14s ease, background 0.14s ease; }",
        ".fStampBtn:hover { border-color: rgba(230, 162, 60, 0.65); background: rgba(26, 38, 52, 0.94); }",
        ".fStampBtn.active { border-color: rgba(56, 201, 138, 0.88); background: rgba(20, 62, 48, 0.82); color: #a6ffd6; }",
        ".fStampBtn .sk { font: 700 9.5px/1 var(--font-mono); color: #f7c774; }",
        ".fStampBtn .sc { font: 700 10px/1 var(--font-mono); color: #78d8ff; }",
        ".fStampTip { position: fixed; z-index: 26; pointer-events: none; padding: 7px 10px; border-radius: 9px; background: rgba(10, 15, 22, 0.94); border: 1px solid rgba(56, 201, 138, 0.72); box-shadow: 0 10px 24px rgba(0,0,0,0.55); min-width: 210px; }",
        ".fStampTip.blocked { border-color: rgba(224, 90, 79, 0.82); }",
        ".fStampTipTitle { font: 700 11.5px/1.2 var(--font-ui); color: var(--ink); margin-bottom: 3px; }",
        ".fStampTipMeta { font: 700 10px/1.2 var(--font-mono); color: #6ef5b8; margin-bottom: 2px; }",
        ".fStampTip.blocked .fStampTipMeta { color: #ff8e85; }",
        ".fStampTipCost { font: 700 10.5px/1.2 var(--font-mono); color: #f7c774; }",
        ".fHealthCard { padding: 9px 10px; border-radius: 9px; background: rgba(18, 25, 34, 0.88); border: 1px solid rgba(186, 204, 224, 0.16); margin-bottom: 10px; }",
        ".fHealthCard.warn { border-color: rgba(245, 166, 35, 0.56); background: rgba(42, 30, 14, 0.65); }",
        ".fHealthCard.crit { border-color: rgba(255, 61, 54, 0.68); background: rgba(54, 16, 16, 0.76); }",
        ".fHealthTop { display: flex; justify-content: space-between; align-items: center; gap: 6px; margin-bottom: 6px; font: 700 10.5px/1 var(--font-mono); }",
        ".fHealthTrack { width: 100%; height: 7px; border-radius: 99px; background: rgba(255, 255, 255, 0.12); overflow: hidden; margin-bottom: 7px; }",
        ".fHealthFill { height: 100%; border-radius: 99px; transition: width 0.2s ease; }",
        ".fHealthFill.ok { background: linear-gradient(90deg, #24c97e, #5ef2b0); }",
        ".fHealthFill.warn { background: linear-gradient(90deg, #d98218, #f7c774); }",
        ".fHealthFill.crit { background: linear-gradient(90deg, #cc2620, #ff6b60); }",
        ".fHealthSub { font: 500 10px/1.3 var(--font-mono); color: var(--ink-soft); margin-bottom: 7px; }",
        ".fBadge.optimal { background: rgba(56, 201, 138, 0.18); border: 1px solid rgba(56, 201, 138, 0.45); color: #5ef2b0; }",
        ".fBadge.bottleneck { background: rgba(245, 166, 35, 0.22); border: 1px solid rgba(245, 166, 35, 0.55); color: #ffd07a; }",
        ".fBadge.worn { background: rgba(255, 61, 54, 0.24); border: 1px solid rgba(255, 61, 54, 0.65); color: #ff9c96; }",
        ".fOrgBadge { display: inline-flex; align-items: center; gap: 5px; padding: 5px 9px; border-radius: 9px; border: 1px solid rgba(230, 162, 60, 0.56); background: rgba(34, 26, 14, 0.90); color: #f7c774; font: 700 10px/1 var(--font-mono); white-space: nowrap; backdrop-filter: blur(8px); cursor: pointer; transition: border-color 0.14s ease, background 0.14s ease; }",
        ".fOrgBadge:hover { border-color: rgba(247, 199, 116, 0.88); background: rgba(54, 40, 18, 0.94); }",
        ".fOrgBadge.full { border-color: rgba(56, 201, 138, 0.55); background: rgba(14, 38, 29, 0.90); color: #7ef5be; }",
        ".fOrgDot { display: inline-block; width: 6px; height: 6px; border-radius: 50%; background: #e6a23c; box-shadow: 0 0 7px rgba(230, 162, 60, 0.85); }",
        ".fOemDot { display: inline-block; width: 6px; height: 6px; border-radius: 50%; background: #ff6b60; box-shadow: 0 0 8px rgba(255, 107, 96, 0.85); }",
        ".fPaletteWrap { position: fixed; left: 50%; bottom: 12px; transform: translateX(-50%); max-width: calc(100vw - 24px); display: flex; align-items: center; gap: 5px; padding: 6px 8px; border-radius: 12px; background: rgba(11, 16, 23, 0.92); border: 1px solid rgba(186, 204, 224, 0.18); backdrop-filter: blur(10px); overflow-x: auto; pointer-events: auto; box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45); scrollbar-width: thin; scrollbar-color: rgba(230, 162, 60, 0.55) rgba(12, 16, 22, 0.90); }",
        ".fPaletteWrap::-webkit-scrollbar, #fInspector::-webkit-scrollbar { width: 7px; height: 7px; }",
        ".fPaletteWrap::-webkit-scrollbar-track, #fInspector::-webkit-scrollbar-track { background: rgba(11, 16, 23, 0.92); border-radius: 99px; }",
        ".fPaletteWrap::-webkit-scrollbar-thumb, #fInspector::-webkit-scrollbar-thumb { background: linear-gradient(180deg, rgba(230, 162, 60, 0.70), rgba(168, 112, 34, 0.70)); border-radius: 99px; }",
        ".fTileBtn { flex: 0 0 auto; display: flex; flex-direction: column; align-items: flex-start; gap: 2px; min-width: 78px; padding: 6px 8px; border-radius: 8px; border: 1px solid rgba(186, 204, 224, 0.14); background: rgba(18, 25, 34, 0.86); color: var(--ink); text-align: left; transition: border-color 0.12s ease, background 0.12s ease; }",
        ".fTileBtn:hover { border-color: rgba(230, 162, 60, 0.48); background: rgba(26, 36, 48, 0.94); }",
        ".fTileBtn.active { border-color: rgba(247, 199, 116, 0.82); background: rgba(230, 162, 60, 0.20); }",
        ".fTileBtn.danger.active { border-color: rgba(224, 90, 79, 0.85); background: rgba(224, 90, 79, 0.22); }",
        ".fTileBtn .tk { font: 700 9px/1 var(--font-mono); color: var(--amber); letter-spacing: 0.06em; }",
        ".fTileBtn .tn { font: 600 11px/1.1 var(--font-ui); color: var(--ink); white-space: nowrap; }",
        ".fTileBtn .tc { font: 600 10px/1 var(--font-mono); color: var(--ink-dim); }",
        "#fInspector { position: fixed; top: 96px; right: 12px; width: min(352px, calc(100vw - 24px)); max-height: calc(100vh - 182px); overflow-y: auto; padding: 14px; border-radius: 12px; background: rgba(12, 17, 24, 0.94); border: 1px solid rgba(186, 204, 224, 0.22); backdrop-filter: blur(12px); box-shadow: 0 16px 40px rgba(0, 0, 0, 0.55); pointer-events: auto; scrollbar-width: thin; scrollbar-color: rgba(230, 162, 60, 0.55) rgba(12, 16, 22, 0.90); }",
        "#fInspector.withHeatmap { top: 134px; max-height: calc(100vh - 216px); }",
        ".fInspHead { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; margin-bottom: 10px; }",
        ".fInspHead h3 { margin: 0; font-size: 15px; font-weight: 700; color: var(--ink); }",
        ".fInspSub { font: 500 11px/1.3 var(--font-mono); color: var(--ink-dim); margin-top: 2px; }",
        ".fBadge { display: inline-flex; align-items: center; gap: 5px; padding: 4px 8px; border-radius: 999px; font: 700 10px/1 var(--font-mono); letter-spacing: 0.08em; text-transform: uppercase; }",
        ".fBadge.running { background: rgba(56, 201, 138, 0.18); border: 1px solid rgba(56, 201, 138, 0.45); color: #5ef2b0; }",
        ".fBadge.starved { background: rgba(230, 162, 60, 0.18); border: 1px solid rgba(230, 162, 60, 0.45); color: #f7c774; }",
        ".fBadge.blocked { background: rgba(224, 90, 79, 0.22); border: 1px solid rgba(224, 90, 79, 0.55); color: #ff8e85; }",
        ".fStatGrid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; margin-bottom: 10px; }",
        ".fStatBox { padding: 7px 9px; border-radius: 8px; background: rgba(20, 28, 38, 0.85); border: 1px solid rgba(186, 204, 224, 0.12); }",
        ".fStatBox span { display: block; font: 600 9px/1 var(--font-mono); text-transform: uppercase; letter-spacing: 0.08em; color: var(--ink-dim); margin-bottom: 4px; }",
        ".fStatBox b { font: 700 13px/1 var(--font-mono); color: var(--ink); }",
        ".fLadder { display: flex; flex-direction: column; gap: 5px; margin: 10px 0; }",
        ".fTierRow { display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 7px 9px; border-radius: 8px; background: rgba(18, 25, 34, 0.78); border: 1px solid rgba(186, 204, 224, 0.12); }",
        ".fTierRow.current { border-color: rgba(56, 201, 138, 0.60); background: rgba(20, 48, 38, 0.55); }",
        ".fTierRow.next { border-color: rgba(247, 199, 116, 0.58); background: rgba(46, 36, 18, 0.45); }",
        ".fTierRow.locked { opacity: 0.56; }",
        ".fTierRow .tl { font: 600 11px/1.2 var(--font-ui); color: var(--ink); }",
        ".fTierRow .tm { font: 500 10px/1.2 var(--font-mono); color: var(--ink-soft); margin-top: 2px; }",
        ".fTierRow .tr { font: 700 10px/1 var(--font-mono); color: var(--amber-hi); white-space: nowrap; }",
        ".fInspActions { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 10px; }",
        ".fHint { position: fixed; left: 12px; bottom: 80px; padding: 5px 10px; border-radius: 8px; background: rgba(11, 16, 23, 0.80); border: 1px solid rgba(186, 204, 224, 0.14); font: 500 11px/1.2 var(--font-mono); color: var(--ink-soft); }",
        ".fHint.bpMode { bottom: 132px; }",
        ".fCross { position: fixed; left: 50%; top: 50%; width: 10px; height: 10px; margin: -5px 0 0 -5px; border-radius: 50%; border: 1.5px solid rgba(247, 199, 116, 0.85); box-shadow: 0 0 8px rgba(0,0,0,0.7); pointer-events: none; }",
        "@media (max-width: 1380px) {",
        "  #fTopHudStack { top: 8px; left: 8px; right: 8px; gap: 5px; }",
        "  .fTopBar { gap: 4px; }",
        "  .fSubBar { gap: 4px; }",
        "  .fCluster { gap: 3px; }",
        "  .fSwitch button { padding: 4px 6px; font-size: 10px; }",
        "  .fKpi { padding: 4px 5.5px; gap: 3px; } .fKpi .l { font-size: 8px; } .fKpi .v { font-size: 10.5px; }",
        "  .fBtn { padding: 4px 6px; font-size: 10px; }",
        "  .fGenBar { padding: 2px 5px; gap: 3px; } .fGenBtn { padding: 3px 6px; font-size: 9.5px; } .fGenTag { font-size: 9.5px; }",
        "  .fOrgBadge { padding: 4px 6px; font-size: 9.5px; }",
        "}",
        "@media (max-width: 1120px), (max-height: 460px) {",
        "  #fTopHudStack { top: 6px; left: 6px; right: 6px; gap: 4px; }",
        "  .fTopBar { gap: 4px; flex-wrap: wrap; }",
        "  .fSubBar { gap: 4px; }",
        "  .fCluster { flex-wrap: wrap; }",
        "  .fKpi { padding: 4px 6px; } .fKpi .v { font-size: 11px; }",
        "  .fBtn { padding: 5px 7px; font-size: 11px; }",
        "  .fGenBar { padding: 2px 5px; gap: 4px; } .fGenBtn { padding: 3px 6px; font-size: 10px; } .fGenTag { font-size: 10px; }",
        "  .fPaletteWrap { bottom: 6px; padding: 4px 6px; } .fTileBtn { min-width: 68px; padding: 4px 6px; }",
        "  .fBpStampsBar { bottom: 68px; padding: 4px 6px; gap: 4px; } .fStampBtn { padding: 4px 7px; font-size: 10px; }",
        "  #fBottleneckBanner { padding: 4px 7px; } .fHmDiag { font-size: 10px; padding: 3px 6px; }",
        "  .fHint { display: none; }",
        "  #fInspector { top: 82px; right: 6px; width: min(300px, calc(100vw - 12px)); max-height: calc(100vh - 140px); padding: 10px; }",
        "}"
      ].join("\n");
      document.head.appendChild(styleEl);
    }

    function buildFactoryHud() {
      injectFactoryStyles();
      hudRoot = document.createElement("div");
      hudRoot.id = "factoryHud";
      hudRoot.innerHTML = [
        '<div id="fTopHudStack">',
        '  <div class="fTopBar">',
        '    <div class="fCluster">',
        '      <div class="fSwitch">',
        '        <button type="button" id="fGoGarage">Act 1 Garage</button>',
        '        <button type="button" id="fStayFactory" class="active">Act 3+ Factory Floor</button>',
        '      </div>',
        '      <div class="fKpi amber"><span class="l">Stage</span><span class="v" id="fKpiStage">2: Shop</span></div>',
        '      <div class="fKpi emerald"><span class="l">Cash</span><span class="v" id="fKpiCash">$2,400</span></div>',
        '      <div class="fKpi emerald"><span class="l">Units/Hr</span><span class="v" id="fKpiUph">0</span></div>',
        '      <div class="fKpi"><span class="l">OEE</span><span class="v" id="fKpiOee">0%</span></div>',
        '      <div class="fKpi cyan"><span class="l">Live Parts</span><span class="v" id="fKpiParts">0</span></div>',
        '    </div>',
        '    <div class="fCluster">',
        '      <button type="button" class="fBtn oem" id="fBtnOemPnl">OEM &amp; P&amp;L [O]</button>',
        '      <button type="button" class="fBtn heatmap" id="fBtnHeatmap">Heatmap [H]</button>',
        '      <button type="button" class="fBtn" id="fToggleBlueprint">Blueprint [B]</button>',
        '      <button type="button" class="fBtn ptPill" id="fBtnPathTrace" title="Toggle Progressive GPU Path Tracing [P]">[P] Path Trace</button>',
        '      <button type="button" class="fBtn" id="fBtnSave" style="border-color:rgba(230,162,60,0.48);color:#f7c774;" title="Save, Resume &amp; Career Milestones [F5]">Save [F5]</button>',
        '    </div>',
        '  </div>',
        '  <div class="fSubBar">',
        '    <div class="fCluster">',
        '      <div class="fGenBar" id="fProductGenBar">',
        '        <span class="fGenLbl">R&D SKU</span>',
        '        <button type="button" class="fGenBtn g1 active" id="fGenBtn1" data-gen="1">GEN 1</button>',
        '        <button type="button" class="fGenBtn g2" id="fGenBtn2" data-gen="2">GEN 2</button>',
        '        <button type="button" class="fGenBtn g3" id="fGenBtn3" data-gen="3">GEN 3</button>',
        '        <span class="fGenTag g1" id="fGenReadout">GEN 1: ThermoLock-82 ($118)</span>',
        '      </div>',
        '      <div class="fKpi amber fInteractive"><span class="l">AGVs</span><span class="v" id="fKpiAgvs">2</span></div>',
        '      <div class="fKpi emerald fInteractive"><span class="l">Staff</span><span class="v" id="fKpiStaff">6</span></div>',
        '      <button type="button" class="fOrgBadge fInteractive" id="fBtnOrgHud"><span class="fOrgDot"></span>Team 0/6 | 6 Open | 1-SHIFT</button>',
        '    </div>',
        '    <div class="fCluster">',
        '      <div class="fKpi amber"><span class="l">Mkt Share</span><span class="v" id="fKpiMktShare">2.0%</span></div>',
        '      <div class="fKpi"><span class="l">FPS</span><span class="v" id="fKpiFps">60</span></div>',
        '      <button type="button" class="fBtn pmsweep hidden" id="fBtnPmSweep">Plant PM Sweep</button>',
        '      <button type="button" class="fBtn surge" id="fPresetMega">Mega-Line</button>',
        '      <button type="button" class="fBtn" id="fPresetStarter">Starter</button>',
        '      <button type="button" class="fBtn" id="fBtnMute">' + (isMutedOpt() ? "SFX Off" : "SFX On") + '</button>',
        '    </div>',
        '  </div>',
        '  <div id="fBottleneckBanner" class="hidden"></div>',
        '</div>',
        '<div id="fHeatmapOverlay" class="hidden"></div>',
        '<div id="fStampCursorTip" class="fStampTip hidden"></div>',
        '<div class="fCross" id="fCrosshair"></div>',
        '<div class="fHint" id="fHintBar">WASD Walk | Drag Look | Click Machine or E to Inspect/Upgrade | H Heatmap | B Blueprint | O OEM &amp; P&amp;L</div>',
        '<div id="fInspector" class="hidden"></div>',
        '<div class="fBpStampsBar hidden" id="fBpStampsBar"></div>',
        '<div class="fPaletteWrap" id="fPalette"></div>'
      ].join("");

      document.body.appendChild(hudRoot);
      renderBuildPalette();
      renderBlueprintStampsBar();
      updateProductGenHud();

      document.getElementById("fGoGarage").addEventListener("click", function () {
        onExitToGarage();
      });
      document.getElementById("fBtnOemPnl").addEventListener("click", function () {
        toggleOemModal();
      });
      const hmBtn = document.getElementById("fBtnHeatmap");
      if (hmBtn) {
        hmBtn.addEventListener("click", function () {
          setHeatmapEnabled(!heatmapEnabled, false);
        });
      }
      const pmBtn = document.getElementById("fBtnPmSweep");
      if (pmBtn) {
        pmBtn.addEventListener("click", function () {
          runPlantPmSweep();
        });
      }
      const orgHudBtn = document.getElementById("fBtnOrgHud");
      if (orgHudBtn) {
        orgHudBtn.addEventListener("click", function () {
          openOemModal("org", false);
        });
      }
      document.getElementById("fToggleBlueprint").addEventListener("click", function () {
        setViewMode(viewMode === "fp" ? "blueprint" : "fp");
      });
      document.getElementById("fPresetMega").addEventListener("click", function () {
        loadMegaLinePreset();
      });
      document.getElementById("fPresetStarter").addEventListener("click", function () {
        loadStarterPreset();
      });
      hudRoot.querySelectorAll("[data-gen]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          const gNum = parseInt(btn.getAttribute("data-gen"), 10);
          setProductGen(gNum, false);
        });
      });
      const ptBtn = document.getElementById("fBtnPathTrace");
      if (ptBtn) {
        ptBtn.addEventListener("click", function () {
          if (factoryPathTracer) factoryPathTracer.toggle();
        });
      }
      const saveBtn = document.getElementById("fBtnSave");
      if (saveBtn && onOpenSaveDrawer) {
        saveBtn.addEventListener("click", function () {
          closeOemModal(true);
          onOpenSaveDrawer();
        });
      }
      const muteBtn = document.getElementById("fBtnMute");
      if (muteBtn && toggleMuteOpt) {
        muteBtn.addEventListener("click", function () {
          const m = toggleMuteOpt();
          muteBtn.textContent = m ? "SFX Off" : "SFX On";
        });
      }
    }

    function updateFactoryPathTraceHud(ptStatus) {
      const btn = document.getElementById("fBtnPathTrace");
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

    function updateProductGenHud() {
      if (!hudRoot) return;
      const spec = FSIM.getProductGenSpec(activeProductGen);
      for (let g = 1; g <= 3; g++) {
        const b = document.getElementById("fGenBtn" + g);
        if (b) b.classList.toggle("active", g === spec.gen);
      }
      const tag = document.getElementById("fGenReadout");
      if (tag) {
        tag.textContent = spec.tag;
        tag.className = "fGenTag g" + spec.gen;
      }
    }

    function renderBuildPalette() {
      const pal = document.getElementById("fPalette");
      if (!pal) return;
      const items = [
        { id: "inspect", key: "0", name: "Inspect", cost: "Select" }
      ];
      for (let i = 0; i < FSIM.MACHINE_ORDER.length; i++) {
        const type = FSIM.MACHINE_ORDER[i];
        const def = FSIM.MACHINE_CATALOG[type];
        items.push({ id: type, key: def.hotkey, name: def.short, cost: "$" + def.cost.toLocaleString() });
      }
      items.push({ id: "demolish", key: "X", name: "Demolish", cost: "+75% Ref", danger: true });

      let html = "";
      for (let i = 0; i < items.length; i++) {
        const it = items[i];
        const cls = "fTileBtn" + (selectedTool === it.id ? " active" : "") + (it.danger ? " danger" : "");
        html += '<button type="button" class="' + cls + '" data-tool="' + it.id + '">' +
          '<span class="tk">[' + it.key + ']</span>' +
          '<span class="tn">' + it.name + '</span>' +
          '<span class="tc">' + it.cost + '</span>' +
          "</button>";
      }
      html += '<button type="button" class="fTileBtn" id="fBtnRotate">' +
        '<span class="tk">[R] DIR</span>' +
        '<span class="tn">Facing ' + FSIM.DIR_NAMES[buildDir] + '</span>' +
        '<span class="tc">Rotate 90</span>' +
        "</button>";
      pal.innerHTML = html;

      pal.querySelectorAll("[data-tool]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          selectedTool = btn.getAttribute("data-tool");
          hideStampGhost();
          if (selectedTool !== "inspect" && viewMode === "fp") {
            setViewMode("blueprint");
          }
          playSfx("sfx_metal_pick");
          renderBuildPalette();
          renderBlueprintStampsBar();
        });
      });
      const rotBtn = document.getElementById("fBtnRotate");
      if (rotBtn) {
        rotBtn.addEventListener("click", function () {
          rotateBuildOrSelected();
        });
      }
    }

    function renderBlueprintStampsBar() {
      const bar = document.getElementById("fBpStampsBar");
      if (!bar) return;
      bar.classList.toggle("hidden", viewMode !== "blueprint");
      const simS = getSimState();
      const activeStampId = getSelectedStampId();
      let html = '<span class="fBpStampLbl">CAD Stamps</span>';
      for (let i = 0; i < FSIM.BLUEPRINT_STAMPS.length; i++) {
        const st = FSIM.BLUEPRINT_STAMPS[i];
        const ci = FSIM.getBlueprintStampCost(st.id, simS);
        const disc = ci.discountPct > 0 ? (" -" + ci.discountPct + "%") : "";
        const active = activeStampId === st.id ? " active" : "";
        html += '<button type="button" class="fStampBtn' + active + '" data-stamp="' + st.id + '" title="' + st.desc + '">' +
          '<span class="sk">[' + st.hotkey + ']</span>' +
          '<span>' + st.name + ' (' + st.dims + ')</span>' +
          '<span class="sc">$' + ci.effectiveCost.toLocaleString() + disc + '</span>' +
          '</button>';
      }
      html += '<button type="button" class="fBtn heatmap' + (heatmapEnabled ? " active" : "") + '" id="fBpHeatmapBtn">Heatmap [H]</button>';
      bar.innerHTML = html;

      bar.querySelectorAll("[data-stamp]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          const sid = btn.getAttribute("data-stamp");
          selectedTool = (getSelectedStampId() === sid) ? "inspect" : ("stamp:" + sid);
          if (!getSelectedStampId()) hideStampGhost();
          else if (ghostGroup) ghostGroup.visible = false;
          playSfx("sfx_metal_pick");
          renderBuildPalette();
          renderBlueprintStampsBar();
        });
      });
      const bpHmBtn = document.getElementById("fBpHeatmapBtn");
      if (bpHmBtn) {
        bpHmBtn.addEventListener("click", function () {
          setHeatmapEnabled(!heatmapEnabled, false);
        });
      }
    }

    function setHeatmapEnabled(next, silent) {
      const val = !!next;
      const changed = val !== heatmapEnabled;
      heatmapEnabled = val;
      const topBtn = document.getElementById("fBtnHeatmap");
      if (topBtn) topBtn.classList.toggle("active", heatmapEnabled);
      const bpBtn = document.getElementById("fBpHeatmapBtn");
      if (bpBtn) bpBtn.classList.toggle("active", heatmapEnabled);
      const insp = document.getElementById("fInspector");
      if (insp) insp.classList.toggle("withHeatmap", heatmapEnabled);
      const stats = factoryState ? FSIM.getFactoryHeatmapStats(factoryState) : null;
      updateHeatmapBanner(stats);
      updateHeatmapVisuals(factoryState ? factoryState.simTime : 0);
      if (!silent && changed) {
        playSfx("sfx_ui_click");
      }
      return heatmapEnabled;
    }

    function serviceSelectedMachine() {
      if (selectedMachineId === null || !factoryState) return { ok: false };
      const simS = getSimState();
      const res = FSIM.serviceMachine(factoryState, selectedMachineId, simS, { sandbox: sandboxFree });
      if (res.ok) {
        playSfx("sfx_wrench_service");
        onSimStateDelta({ cashDelta: 0 });
        renderInspector();
        const tel = FSIM.getTelemetry(factoryState, simS);
        updateHudTelemetry(tel);
        updateHeatmapBanner(FSIM.getFactoryHeatmapStats(factoryState));
      } else {
        playSfx("sfx_ratchet");
      }
      return res;
    }

    function runPlantPmSweep() {
      if (!factoryState) return { ok: false };
      const simS = getSimState();
      const res = FSIM.serviceAllWornMachines(factoryState, simS, { sandbox: sandboxFree, threshold: 60 });
      if (res.ok) {
        playSfx("sfx_wrench_service");
        onSimStateDelta({ cashDelta: 0 });
        renderInspector();
        const tel = FSIM.getTelemetry(factoryState, simS);
        updateHudTelemetry(tel);
        updateHeatmapBanner(FSIM.getFactoryHeatmapStats(factoryState));
      } else {
        playSfx("sfx_ratchet");
      }
      return res;
    }

    function isOemModalOpen() {
      return !!(root.EPIPHANY_OEM_UI && root.EPIPHANY_OEM_UI.isOpen());
    }

    function syncOemHudButton() {
      const btn = document.getElementById("fBtnOemPnl");
      if (!btn) return;
      const open = isOemModalOpen();
      btn.classList.toggle("active", open);
      const OEM = root.EPIPHANY_OEM_SUPPLY;
      const simS = getSimState();
      const oemS = OEM ? OEM.ensureOemState(simS) : null;
      const hasShock = !!(oemS && oemS.activeShock);
      btn.innerHTML = hasShock ? 'OEM &amp; P&amp;L [O] <span class="fOemDot"></span>' : "OEM &amp; P&amp;L [O]";
    }

    function closeOemModal(silent) {
      if (root.EPIPHANY_OEM_UI && root.EPIPHANY_OEM_UI.isOpen()) {
        root.EPIPHANY_OEM_UI.close(!!silent);
      }
      syncOemHudButton();
    }

    function openOemModal(tab, silent) {
      if (!mounted || !root.EPIPHANY_OEM_UI || !root.EPIPHANY_OEM_SUPPLY) return;
      // Strict Modal Exclusivity: close Machine Inspector and exit Blueprint mode before opening OEM War-Room
      if (selectedMachineId !== null) {
        selectedMachineId = null;
        renderInspector();
      }
      if (viewMode === "blueprint") {
        setViewMode("fp", true);
      }
      if (document.pointerLockElement) {
        try { document.exitPointerLock(); } catch (_) {}
      }
      Object.keys(keys).forEach(function (k) { keys[k] = false; });
      dragging = false;
      root.EPIPHANY_OEM_UI.open(tab, !!silent);
      syncOemHudButton();
    }

    function toggleOemModal(tab) {
      if (isOemModalOpen()) {
        closeOemModal(false);
      } else {
        openOemModal(tab, false);
      }
    }

    function renderInspector() {
      const box = document.getElementById("fInspector");
      if (!box) return;
      const m = selectedMachineId !== null ? factoryState.machines[selectedMachineId] : null;
      if (!m) {
        box.classList.add("hidden");
        return;
      }
      if (isOemModalOpen()) {
        closeOemModal(true);
      }
      box.classList.remove("hidden");
      box.classList.toggle("withHeatmap", heatmapEnabled);
      const def = FSIM.MACHINE_CATALOG[m.type];
      const spec = FSIM.getMachineSpec(m.type, m.tier);
      const fs = m.type === "conveyor" ? m.status : (m.flowState || "optimal");
      const statusLabel = m.type === "conveyor"
        ? (m.status === "running" ? "RUNNING" : m.status === "starved" ? "STARVED" : "BLOCKED")
        : (fs === "worn" ? "WORN -35%" : fs === "bottleneck" ? "BOTTLENECK" : fs === "starved" ? "STARVED" : "OPTIMAL");
      const badgeCls = m.type === "conveyor" ? m.status : fs;

      let healthCardHtml = "";
      if (m.type !== "conveyor") {
        const hp = Math.round(typeof m.health === "number" ? m.health : 100);
        const hCls = hp < 25 ? "crit" : hp < 60 ? "warn" : "ok";
        const svcCost = FSIM.getMachineServiceCost(m);
        const simBonuses = FSIM.computeStaffBonuses(getSimState());
        const needsService = hp < 100 && svcCost > 0;
        const wearNote = hp < 25
          ? "Spindle inserts critically worn (-35% speed throttle active)."
          : simBonuses.wearReductionPct > 0
            ? ("PM Org Bonus active: -" + simBonuses.wearReductionPct + "% spindle wear rate.")
            : "Hire Plant Manager + Lead CNC Engineer to cut wear up to -45%.";
        const svcLabel = needsService
          ? ("Service Carbide Inserts ($" + svcCost.toLocaleString() + (sandboxFree ? " Sandbox" : "") + ")")
          : "Tooling Healthy (100%)";
        healthCardHtml = [
          '<div class="fHealthCard ' + (hCls === "ok" ? "" : hCls) + '">',
          '  <div class="fHealthTop">',
          '    <span>TOOLING HEALTH</span>',
          '    <span style="color:' + (hCls === "crit" ? "#ff8e85" : hCls === "warn" ? "#ffd07a" : "#5ef2b0") + ';">' + hp + '%' + (hp < 25 ? ' (THROTTLED -35%)' : '') + '</span>',
          '  </div>',
          '  <div class="fHealthTrack"><div class="fHealthFill ' + hCls + '" style="width:' + hp + '%;"></div></div>',
          '  <div class="fHealthSub">' + wearNote + '</div>',
          '  <button type="button" class="fBtn' + (needsService ? " pmsweep" + (hCls === "crit" ? " critical" : "") : "") + '" id="fBtnServiceMachine" style="width:100%;justify-content:center;min-height:32px;"' + (needsService ? "" : " disabled") + '>' + svcLabel + '</button>',
          '</div>'
        ].join("");
      }

      let ladderHtml = "";
      if (m.type === "assembly_cell") {
        ladderHtml += '<div style="font:700 10px/1 var(--font-mono);color:var(--amber);letter-spacing:0.1em;text-transform:uppercase;margin:8px 0 4px;">5-Tier Robotics Upgrade Ladder</div><div class="fLadder">';
        for (let i = 0; i < FSIM.ROBOTICS_TIERS.length; i++) {
          const rt = FSIM.ROBOTICS_TIERS[i];
          const cls = rt.tier === m.tier ? "current" : rt.tier === m.tier + 1 ? "next" : rt.tier > m.tier ? "locked" : "";
          const badge = rt.tier === m.tier ? "ACTIVE" : rt.tier < m.tier ? "DONE" : "$" + rt.upgradeCost.toLocaleString();
          ladderHtml += '<div class="fTierRow ' + cls + '">' +
            '<div><div class="tl">T' + rt.tier + ': ' + rt.name + '</div>' +
            '<div class="tm">' + rt.unitsPerHr + ' u/hr | ' + (rt.fpy * 100).toFixed(1) + '% FPY | ' + rt.powerKw + ' kW</div></div>' +
            '<div class="tr">' + badge + '</div></div>';
        }
        ladderHtml += "</div>";
      } else if (def.tiers && def.tiers.length > 1) {
        ladderHtml += '<div style="font:700 10px/1 var(--font-mono);color:var(--amber);letter-spacing:0.1em;text-transform:uppercase;margin:8px 0 4px;">Machine Upgrade Path</div><div class="fLadder">';
        for (let i = 0; i < def.tiers.length; i++) {
          const td = def.tiers[i];
          const cls = td.tier === m.tier ? "current" : td.tier === m.tier + 1 ? "next" : td.tier > m.tier ? "locked" : "";
          const badge = td.tier === m.tier ? "ACTIVE" : td.tier < m.tier ? "DONE" : "$" + td.upgradeCost.toLocaleString();
          const metric = td.ppm ? (td.ppm + " ppm") : (td.unitsPerHr + " u/hr | " + (td.fpy * 100).toFixed(1) + "% FPY");
          ladderHtml += '<div class="fTierRow ' + cls + '">' +
            '<div><div class="tl">T' + td.tier + ': ' + td.name + '</div>' +
            '<div class="tm">' + metric + ' | ' + td.powerKw + ' kW</div></div>' +
            '<div class="tr">' + badge + '</div></div>';
        }
        ladderHtml += "</div>";
      }

      const canUpgrade = m.tier < (def.maxTier || 1);
      const simS = getSimState();
      const baseNextCost = spec.nextUpgradeCost || 0;
      const nextCost = FSIM.getEffectiveUpgradeCost
        ? FSIM.getEffectiveUpgradeCost(m.type, m.tier, simS)
        : baseNextCost;
      const discSuffix = nextCost < baseNextCost ? " (-15% Robotics)" : "";
      const upgLabel = canUpgrade
        ? ("Upgrade to Tier " + (m.tier + 1) + (sandboxFree ? " (Sandbox)" : (" ($" + nextCost.toLocaleString() + discSuffix + ")")))
        : "Max Robotics Tier Reached";

      box.innerHTML = [
        '<div class="fInspHead">',
        '  <div>',
        '    <h3>' + def.name + '</h3>',
        '    <div class="fInspSub">Tile (' + m.x + ', ' + m.z + ') | Facing ' + FSIM.DIR_NAMES[m.dir] + ' | ' + spec.short + '</div>',
        '  </div>',
        '  <div style="display:flex;align-items:center;gap:6px;">',
        '    <span class="fBadge ' + badgeCls + '">' + statusLabel + '</span>',
        '    <button type="button" class="fBtn" id="fCloseInsp" style="padding:4px 8px;">X</button>',
        '  </div>',
        '</div>',
        healthCardHtml,
        '<div class="fStatGrid">',
        '  <div class="fStatBox"><span>Utilization</span><b style="color:' + (fs === "bottleneck" ? "#ffd07a" : fs === "worn" ? "#ff8e85" : fs === "starved" ? "#7cc4ff" : "var(--emerald)") + ';">' + (m.type === "conveyor" ? "-" : Math.round(m.utilization || 0) + "%") + '</b></div>',
        '  <div class="fStatBox"><span>OEE (A x P x Q)</span><b style="color:var(--emerald);">' + (m.oee * 100).toFixed(1) + '%</b></div>',
        '  <div class="fStatBox"><span>Throughput</span><b style="color:var(--amber-hi);">' + (spec.unitsPerHr || spec.ppm || 60) + (spec.ppm ? ' ppm' : ' u/hr') + '</b></div>',
        '  <div class="fStatBox"><span>Quality / FPY</span><b>' + (m.quality * 100).toFixed(2) + '%</b></div>',
        '  <div class="fStatBox"><span>Power Draw</span><b>' + spec.powerKw + ' kW</b></div>',
        '  <div class="fStatBox"><span>Processed / Q</span><b>' + m.processedCount.toLocaleString() + ' / ' + m.inputQueue.length + '</b></div>',
        '</div>',
        ladderHtml,
        '<div class="fInspActions">',
        '  <button type="button" class="btnPrimary" id="fBtnUpgrade" style="flex:1;min-height:36px;font-size:12px;"' + (canUpgrade ? "" : " disabled") + '>' + upgLabel + '</button>',
        '  <button type="button" class="fBtn" id="fBtnRotSel">Rotate [R]</button>',
        '  <button type="button" class="fBtn" id="fBtnDemolishSel" style="border-color:rgba(224,90,79,0.5);color:#ff9b94;">Demolish</button>',
        '</div>'
      ].join("");

      document.getElementById("fCloseInsp").addEventListener("click", function () {
        selectedMachineId = null;
        renderInspector();
      });
      const svcBtn = document.getElementById("fBtnServiceMachine");
      if (svcBtn && !svcBtn.disabled) {
        svcBtn.addEventListener("click", function () {
          serviceSelectedMachine();
        });
      }
      const upBtn = document.getElementById("fBtnUpgrade");
      if (upBtn && canUpgrade) {
        upBtn.addEventListener("click", function () {
          upgradeSelectedMachine();
        });
      }
      document.getElementById("fBtnRotSel").addEventListener("click", function () {
        rotateBuildOrSelected();
      });
      document.getElementById("fBtnDemolishSel").addEventListener("click", function () {
        const res = FSIM.demolishMachine(factoryState, m.x, m.z, { sandbox: sandboxFree });
        if (res.ok) {
          if (res.cashDelta) onSimStateDelta({ cashDelta: res.cashDelta });
          selectedMachineId = null;
          playSfx("sfx_ratchet");
          rebuildFactoryScene();
          renderInspector();
        }
      });
    }

    function updateHudTelemetry(tel) {
      const s = getSimState();
      const stageEl = document.getElementById("fKpiStage");
      if (stageEl) stageEl.textContent = tel.stage + ": " + (tel.stage === 5 ? "Megafactory" : tel.stage === 4 ? "Tier-1" : tel.stage === 3 ? "Pilot Plant" : "Machine Shop");
      const cashEl = document.getElementById("fKpiCash");
      if (cashEl && s) cashEl.textContent = "$" + Math.round(s.cash).toLocaleString();
      const uphEl = document.getElementById("fKpiUph");
      if (uphEl) uphEl.textContent = tel.unitsPerHour.toLocaleString();
      const oeeEl = document.getElementById("fKpiOee");
      if (oeeEl) oeeEl.textContent = tel.oeePct.toFixed(1) + "%";
      const partsEl = document.getElementById("fKpiParts");
      if (partsEl) partsEl.textContent = tel.activeParts.toLocaleString();
      const fpsEl = document.getElementById("fKpiFps");
      if (fpsEl) fpsEl.textContent = String(Math.round(fpsAvg));
      const agvEl = document.getElementById("fKpiAgvs");
      if (agvEl) agvEl.textContent = String(tel.activeAgvs || 0);
      const staffEl = document.getElementById("fKpiStaff");
      if (staffEl) staffEl.textContent = String(tel.plantStaffCount || 0);
      const orgBtn = document.getElementById("fBtnOrgHud");
      if (orgBtn) {
        const ORG = root.EPIPHANY_ORG_HIRING;
        const orgS = ORG && s ? ORG.ensureOrgState(s) : null;
        const mods = ORG && orgS ? ORG.getOrgModifiers(orgS) : null;
        if (mods) {
          orgBtn.classList.toggle("full", mods.vacantCount === 0);
          orgBtn.innerHTML = mods.vacantCount > 0
            ? ('<span class="fOrgDot"></span>Team ' + mods.filledCount + "/" + mods.totalRoles + " | " + mods.vacantCount + " Open | " + mods.shiftCode)
            : ("Team " + mods.filledCount + "/" + mods.totalRoles + " | " + mods.shiftCode);
        }
      }
      const OEM = root.EPIPHANY_OEM_SUPPLY;
      if (OEM && s) {
        const oemS = OEM.ensureOemState(s);
        const shareEl = document.getElementById("fKpiMktShare");
        if (shareEl) shareEl.textContent = Number(oemS.tier1MarketSharePct || 0).toFixed(1) + "%";
        syncOemHudButton();
        if (isOemModalOpen() && root.EPIPHANY_OEM_UI) {
          root.EPIPHANY_OEM_UI.refreshLive();
        }
      }
      if (tel.productGen && tel.productGen !== activeProductGen) {
        applyProductGenVisuals(tel.productGen);
      }
      // Update Plant PM Sweep button & live Heatmap diagnostic banner
      const hmStats = factoryState ? FSIM.getFactoryHeatmapStats(factoryState) : null;
      const pmBtn = document.getElementById("fBtnPmSweep");
      if (pmBtn && hmStats) {
        const showPm = hmStats.needsPmCount > 0;
        pmBtn.classList.toggle("hidden", !showPm);
        pmBtn.classList.toggle("critical", hmStats.wornCount > 0);
        if (showPm) {
          pmBtn.innerHTML =
            (hmStats.wornCount > 0 ? '<span class="fPmDot"></span>' : "") +
            "Plant PM Sweep (" + hmStats.needsPmCount + " | $" + hmStats.pmSweepCost.toLocaleString() + ")";
        }
      }
      if (heatmapEnabled && hmStats) {
        updateHeatmapBanner(hmStats);
      }
      if (selectedMachineId !== null) renderInspector();
    }

    // ===================== Camera & Tool Actions =====================
    function setViewMode(mode, silent) {
      const nextMode = mode === "blueprint" ? "blueprint" : "fp";
      if (nextMode === "blueprint" && isOemModalOpen()) {
        closeOemModal(true);
      }
      const changed = nextMode !== viewMode;
      viewMode = nextMode;
      if (factoryLookdev) {
        if (viewMode === "blueprint") {
          factoryLookdev.setFocusImmediate(Math.max(8.0, bpDist), 2.65);
        } else {
          factoryLookdev.setFocusImmediate(6.2, 1.38);
        }
      }
      if (blueprintGroup) blueprintGroup.visible = viewMode === "blueprint";
      if (roofGroup) roofGroup.visible = viewMode === "fp";
      if (convInstArrows) convInstArrows.visible = viewMode === "blueprint";
      const cross = document.getElementById("fCrosshair");
      if (cross) cross.classList.toggle("hidden", viewMode === "blueprint");
      const btn = document.getElementById("fToggleBlueprint");
      if (btn) {
        btn.classList.toggle("active", viewMode === "blueprint");
        btn.textContent = viewMode === "blueprint" ? "First-Person [B]" : "Blueprint [B]";
      }
      const hint = document.getElementById("fHintBar");
      if (hint) {
        hint.classList.toggle("bpMode", viewMode === "blueprint");
        hint.textContent = viewMode === "blueprint"
          ? "CAD Blueprint Mode: WASD Pan | Scroll Zoom | 1-9 Machine | F1-F3 CAD Stamps | H Heatmap | R Rotate | LMB Place | RMB/X Demolish | B Walk"
          : "First-Person Factory Floor: WASD Walk | Drag Look | Click Machine or E to Inspect/Service | H Heatmap | B Blueprint | O OEM & P&L";
      }
      if (viewMode === "blueprint" && document.pointerLockElement) {
        try { document.exitPointerLock(); } catch (_) {}
      }
      if (viewMode === "blueprint") {
        bpTarget.set(factoryState.width * 0.5, 0, factoryState.height * 0.5);
        bpDist = Math.max(15.5, factoryState.width * 0.88);
      } else {
        if (ghostGroup) ghostGroup.visible = false;
        hideStampGhost();
      }
      renderBlueprintStampsBar();
      updateHeatmapVisuals(factoryState ? factoryState.simTime : 0);
      if (!silent && changed) {
        playSfx("sfx_ui_click");
      }
    }

    function rotateBuildOrSelected() {
      if (selectedMachineId !== null && selectedTool === "inspect") {
        const res = FSIM.rotateMachine(factoryState, selectedMachineId);
        if (res.ok) {
          onSimStateDelta({ cashDelta: 0 });
          playSfx("sfx_ratchet");
          rebuildFactoryScene();
          renderInspector();
        }
      } else {
        buildDir = (buildDir + 1) % 4;
        playSfx("sfx_metal_pick");
        renderBuildPalette();
        const sid = getSelectedStampId();
        if (sid && viewMode === "blueprint" && hoverTile.valid) {
          updateStampGhostPreview(sid, hoverTile.x, hoverTile.z, buildDir);
        }
      }
    }

    function upgradeSelectedMachine() {
      if (selectedMachineId === null) return { ok: false };
      const simS = getSimState();
      const res = FSIM.upgradeMachine(factoryState, selectedMachineId, {
        cash: simS ? simS.cash : 0,
        sandbox: sandboxFree,
        simState: simS
      });
      if (res.ok) {
        onSimStateDelta({ cashDelta: res.cashDelta || 0 });
        playSfx("sfx_order_chime");
        rebuildFactoryScene();
        renderInspector();
      } else {
        playSfx("sfx_ratchet");
      }
      return res;
    }

    function loadStarterPreset() {
      const simS = getSimState();
      factoryState = FSIM.createStarterFactory(Math.max(2, (simS && simS.stage) || 2));
      FSIM.syncProductGenFromSim(factoryState, simS);
      selectedMachineId = null;
      fpPos.set(2.55, 1.68, 6.25);
      fpYaw = -1.42;
      fpPitch = -0.09;
      bpTarget.set(factoryState.width * 0.5, 0, factoryState.height * 0.5);
      bpDist = 17.5;
      buildEnvironment();
      rebuildFactoryScene();
      applyProductGenVisuals(factoryState.productGen);
      syncInstancedParts();
      renderInspector();
      const tel = FSIM.getTelemetry(factoryState, getSimState());
      updateAndonBoard(tel);
      updateHudTelemetry(tel);
      onSimStateDelta({ cashDelta: 0 });
      if (factoryLookdev) factoryLookdev.setFocusImmediate(5.8, 1.35);
      playSfx("sfx_metal_fit");
    }

    function loadMegaLinePreset() {
      factoryState = FSIM.createMegaLineFactory();
      selectedMachineId = null;
      fpPos.set(4.6, 2.5, 9.16);
      fpYaw = -1.46;
      fpPitch = -0.14;
      bpTarget.set(factoryState.width * 0.5, 0, factoryState.height * 0.5);
      bpDist = 30.0;
      buildEnvironment();
      rebuildFactoryScene();
      applyProductGenVisuals(factoryState.productGen);
      syncInstancedParts();
      renderInspector();
      const tel = FSIM.getTelemetry(factoryState, getSimState());
      updateAndonBoard(tel);
      updateHudTelemetry(tel);
      onSimStateDelta({ cashDelta: 0 });
      if (factoryLookdev) factoryLookdev.setFocusImmediate(7.4, 1.40);
      playSfx("sfx_order_chime");
    }

    function setFactoryState(nextFactoryState) {
      factoryState = nextFactoryState || null;
      selectedMachineId = null;
      if (!mounted) return;
      const simS = getSimState();
      if (!factoryState) {
        factoryState = FSIM.createStarterFactory(Math.max(2, (simS && simS.stage) || 2));
      }
      if (root.EPIPHANY_ORG_HIRING) root.EPIPHANY_ORG_HIRING.ensureOrgState(simS);
      if (root.EPIPHANY_PLANTS_NETWORK) root.EPIPHANY_PLANTS_NETWORK.ensurePlantsState(simS);
      if (root.EPIPHANY_OEM_SUPPLY) root.EPIPHANY_OEM_SUPPLY.ensureOemState(simS);
      FSIM.syncProductGenFromSim(factoryState, simS);
      FSIM.computeWorkerAssignments(factoryState, simS);
      if (factoryState.parts && factoryState.parts.activeCount === 0 && factoryState.machineIds && factoryState.machineIds.length > 0) {
        const savedShipped = factoryState.totalShipped;
        const savedScrap = factoryState.totalScrap;
        const savedRev = factoryState.liveRevenueUsd;
        const savedHealths = {};
        for (let hi = 0; hi < factoryState.machineIds.length; hi++) {
          const hm = factoryState.machines[factoryState.machineIds[hi]];
          if (hm) savedHealths[hm.id] = hm.health;
        }
        for (let w = 0; w < 64; w++) {
          FSIM.stepFactory(factoryState, 0.25, simS);
        }
        factoryState.totalShipped = savedShipped;
        factoryState.totalScrap = savedScrap;
        factoryState.liveRevenueUsd = savedRev;
        for (let hi = 0; hi < factoryState.machineIds.length; hi++) {
          const hm = factoryState.machines[factoryState.machineIds[hi]];
          if (hm && typeof savedHealths[hm.id] === "number") {
            hm.health = savedHealths[hm.id];
          }
        }
        FSIM.getFactoryHeatmapStats(factoryState);
      }
      bpTarget.set(factoryState.width * 0.5, 0, factoryState.height * 0.5);
      bpDist = Math.max(17.5, factoryState.width * 0.85);
      buildEnvironment();
      rebuildFactoryScene();
      applyProductGenVisuals(factoryState.productGen);
      syncInstancedParts();
      renderInspector();
      const tel = FSIM.getTelemetry(factoryState, simS);
      updateAndonBoard(tel);
      updateHudTelemetry(tel);
    }

    // ===================== Pointer & Keyboard Controls =====================
    function updateHoverTile(clientX, clientY) {
      pointerNdc.x = (clientX / window.innerWidth) * 2 - 1;
      pointerNdc.y = -(clientY / window.innerHeight) * 2 + 1;
      raycaster.setFromCamera(pointerNdc, camera);
      if (raycaster.ray.intersectPlane(floorPlane, rayHit)) {
        const tx = Math.floor(rayHit.x);
        const tz = Math.floor(rayHit.z);
        const inB = tx >= 0 && tz >= 0 && tx < factoryState.width && tz < factoryState.height;
        hoverTile.x = tx;
        hoverTile.z = tz;
        hoverTile.valid = inB;

        const stampId = getSelectedStampId();
        if (stampId && viewMode === "blueprint" && inB) {
          if (ghostGroup) ghostGroup.visible = false;
          updateStampGhostPreview(stampId, tx, tz, buildDir, clientX, clientY);
          return;
        }
        hideStampGhost();

        if (ghostGroup && viewMode === "blueprint" && selectedTool !== "inspect" && selectedTool !== "demolish" && inB) {
          const occupied = FSIM.getMachineAt(factoryState, tx, tz) !== null;
          ghostGroup.visible = true;
          ghostGroup.position.set(tx + 0.5, 0, tz + 0.5);
          ghostGroup.rotation.y = DIR_ROT_Y[buildDir];
          const mat = occupied ? ghostMatInvalid : ghostMatValid;
          ghostGroup.userData.body.material = mat;
          ghostDirArrow.material = mat;
        } else if (ghostGroup) {
          ghostGroup.visible = false;
        }
      }
    }

    function pickMachineFromPointer(clientX, clientY) {
      pointerNdc.x = (clientX / window.innerWidth) * 2 - 1;
      pointerNdc.y = -(clientY / window.innerHeight) * 2 + 1;
      raycaster.setFromCamera(pointerNdc, camera);
      const hits = raycaster.intersectObjects(machineHitTargets, false);
      if (hits.length > 0) {
        return hits[0].object.userData.machineId;
      }
      if (raycaster.ray.intersectPlane(floorPlane, rayHit)) {
        const tx = Math.floor(rayHit.x);
        const tz = Math.floor(rayHit.z);
        const m = FSIM.getMachineAt(factoryState, tx, tz);
        return m ? m.id : null;
      }
      return null;
    }

    function bindInputEvents() {
      const dom = renderer.domElement;

      addEv(dom, "contextmenu", function (e) { e.preventDefault(); });

      addEv(dom, "pointerdown", function (e) {
        if (!mounted || isOemModalOpen()) return;
        dragging = true;
        dragButton = e.button;
        dragStartX = e.clientX;
        dragStartY = e.clientY;
        dragMoved = false;
      });

      addEv(window, "pointermove", function (e) {
        if (!mounted) return;
        if (viewMode === "blueprint") {
          updateHoverTile(e.clientX, e.clientY);
        }
        if (document.pointerLockElement === dom && viewMode === "fp") {
          fpYaw -= e.movementX * 0.0022;
          fpPitch = Math.max(-1.1, Math.min(0.85, fpPitch - e.movementY * 0.0022));
          return;
        }
        if (!dragging) return;
        const dx = e.clientX - dragStartX;
        const dy = e.clientY - dragStartY;
        if (Math.abs(dx) > 4 || Math.abs(dy) > 4) dragMoved = true;
        dragStartX = e.clientX;
        dragStartY = e.clientY;

        if (viewMode === "fp") {
          fpYaw -= dx * 0.004;
          fpPitch = Math.max(-1.1, Math.min(0.85, fpPitch - dy * 0.004));
        } else {
          if (dragButton === 2 || e.shiftKey) {
            bpYaw -= dx * 0.006;
            bpPitch = Math.max(0.45, Math.min(1.42, bpPitch + dy * 0.005));
          } else {
            const panScale = bpDist * 0.0018;
            const c = Math.cos(bpYaw);
            const s = Math.sin(bpYaw);
            bpTarget.x = Math.max(0, Math.min(factoryState.width, bpTarget.x - (dx * c + dy * s) * panScale));
            bpTarget.z = Math.max(0, Math.min(factoryState.height, bpTarget.z - (dy * c - dx * s) * panScale));
          }
        }
      });

      addEv(window, "pointerup", function (e) {
        if (!mounted || !dragging) return;
        dragging = false;
        if (dragMoved) return;

        if (viewMode === "blueprint" && e.button === 2) {
          updateHoverTile(e.clientX, e.clientY);
          if (hoverTile.valid) {
            const res = FSIM.demolishMachine(factoryState, hoverTile.x, hoverTile.z, { sandbox: sandboxFree });
            if (res.ok) {
              if (res.cashDelta) onSimStateDelta({ cashDelta: res.cashDelta });
              if (selectedMachineId !== null && !factoryState.machines[selectedMachineId]) selectedMachineId = null;
              playSfx("sfx_ratchet");
              rebuildFactoryScene();
              renderInspector();
            }
          }
          return;
        }

        if (viewMode === "blueprint") {
          updateHoverTile(e.clientX, e.clientY);
          if (selectedTool === "demolish") {
            if (hoverTile.valid) {
              const res = FSIM.demolishMachine(factoryState, hoverTile.x, hoverTile.z, { sandbox: sandboxFree });
              if (res.ok) {
                if (res.cashDelta) onSimStateDelta({ cashDelta: res.cashDelta });
                if (selectedMachineId !== null && !factoryState.machines[selectedMachineId]) selectedMachineId = null;
                playSfx("sfx_ratchet");
                rebuildFactoryScene();
                renderInspector();
              }
            }
          } else if (selectedTool === "inspect") {
            const picked = pickMachineFromPointer(e.clientX, e.clientY);
            selectedMachineId = picked;
            if (picked !== null) playSfx("sfx_metal_pick");
            renderInspector();
          } else if (getSelectedStampId()) {
            const sid = getSelectedStampId();
            if (hoverTile.valid) {
              const simS = getSimState();
              const res = FSIM.placeBlueprintStamp(factoryState, sid, hoverTile.x, hoverTile.z, buildDir, {
                cash: simS ? simS.cash : 0,
                sandbox: sandboxFree,
                simState: simS
              });
              if (res.ok) {
                if (res.cashDelta) onSimStateDelta({ cashDelta: res.cashDelta });
                else onSimStateDelta({ cashDelta: 0 });
                playSfx("sfx_stamp_place");
                rebuildFactoryScene();
                updateStampGhostPreview(sid, hoverTile.x, hoverTile.z, buildDir, e.clientX, e.clientY);
                const tel = FSIM.getTelemetry(factoryState, simS);
                updateAndonBoard(tel);
                updateHudTelemetry(tel);
              } else {
                playSfx("sfx_ratchet");
              }
            }
          } else if (hoverTile.valid) {
            const existing = FSIM.getMachineAt(factoryState, hoverTile.x, hoverTile.z);
            if (existing) {
              selectedMachineId = existing.id;
              playSfx("sfx_metal_pick");
              renderInspector();
            } else {
              const simS = getSimState();
              const res = FSIM.placeMachine(factoryState, selectedTool, hoverTile.x, hoverTile.z, buildDir, {
                cash: simS ? simS.cash : 0,
                sandbox: sandboxFree
              });
              if (res.ok) {
                if (res.cashDelta) onSimStateDelta({ cashDelta: res.cashDelta });
                playSfx("sfx_metal_fit");
                rebuildFactoryScene();
              } else {
                playSfx("sfx_ratchet");
              }
            }
          }
        } else {
          const picked = pickMachineFromPointer(e.clientX, e.clientY);
          if (picked !== null) {
            selectedMachineId = picked;
            playSfx("sfx_metal_pick");
            renderInspector();
          }
        }
      });

      addEv(dom, "wheel", function (e) {
        if (!mounted || viewMode !== "blueprint") return;
        e.preventDefault();
        bpDist = Math.max(7.0, Math.min(46.0, bpDist + e.deltaY * 0.014));
      }, { passive: false });

      addEv(window, "keydown", function (e) {
        if (!mounted) return;
        if (isSaveDrawerOpen()) return;
        const tag = e.target && e.target.tagName ? e.target.tagName.toLowerCase() : "";
        if (tag === "input" || tag === "textarea") return;
        const k = e.key.toLowerCase();

        if (k === "o") {
          e.preventDefault();
          toggleOemModal();
          return;
        }
        if (k === "escape" && isOemModalOpen()) {
          e.preventDefault();
          closeOemModal(false);
          return;
        }
        if (k === "b") {
          e.preventDefault();
          if (isOemModalOpen()) {
            closeOemModal(true);
            setViewMode("blueprint");
          } else {
            setViewMode(viewMode === "fp" ? "blueprint" : "fp");
          }
          return;
        }
        if (k === "h") {
          e.preventDefault();
          if (isOemModalOpen()) closeOemModal(true);
          setHeatmapEnabled(!heatmapEnabled, false);
          return;
        }
        if (k === "p" && !isOemModalOpen() && factoryPathTracer) {
          e.preventDefault();
          factoryPathTracer.toggle();
          return;
        }
        if (isOemModalOpen()) return;

        keys[k] = true;
        if (k === "f1" || k === "f2" || k === "f3") {
          e.preventDefault();
          const sIdx = k === "f1" ? 0 : k === "f2" ? 1 : 2;
          if (FSIM.BLUEPRINT_STAMPS[sIdx]) {
            selectedTool = "stamp:" + FSIM.BLUEPRINT_STAMPS[sIdx].id;
            if (viewMode === "fp") setViewMode("blueprint");
            if (ghostGroup) ghostGroup.visible = false;
            playSfx("sfx_metal_pick");
            renderBuildPalette();
            renderBlueprintStampsBar();
          }
          return;
        }
        if (k === "r") {
          rotateBuildOrSelected();
          return;
        }
        if (k === "x") {
          selectedTool = selectedTool === "demolish" ? "inspect" : "demolish";
          hideStampGhost();
          renderBuildPalette();
          renderBlueprintStampsBar();
          return;
        }
        if (k === "escape") {
          if (selectedMachineId !== null) {
            selectedMachineId = null;
            renderInspector();
          } else if (selectedTool !== "inspect") {
            selectedTool = "inspect";
            hideStampGhost();
            renderBuildPalette();
            renderBlueprintStampsBar();
          } else if (viewMode === "blueprint") {
            setViewMode("fp");
          }
          return;
        }
        if (k === "e" && viewMode === "fp") {
          const picked = pickMachineFromPointer(window.innerWidth * 0.5, window.innerHeight * 0.5);
          if (picked !== null) {
            selectedMachineId = picked;
            playSfx("sfx_metal_pick");
            renderInspector();
          }
          return;
        }
        if (k === "0") {
          selectedTool = "inspect";
          hideStampGhost();
          renderBuildPalette();
          renderBlueprintStampsBar();
          return;
        }
        if (k >= "1" && k <= "9") {
          const idx = parseInt(k, 10) - 1;
          if (FSIM.MACHINE_ORDER[idx]) {
            selectedTool = FSIM.MACHINE_ORDER[idx];
            hideStampGhost();
            if (viewMode === "fp") setViewMode("blueprint");
            renderBuildPalette();
            renderBlueprintStampsBar();
          }
        }
      });

      addEv(window, "keyup", function (e) {
        keys[e.key.toLowerCase()] = false;
      });

      addEv(window, "resize", function () {
        if (!mounted || !camera) return;
        camera.aspect = window.innerWidth / window.innerHeight;
        camera.updateProjectionMatrix();
        const pr = Math.min(window.devicePixelRatio || 1, 1.5);
        renderer.setPixelRatio(pr);
        if (factoryLookdev) {
          factoryLookdev.setSize(window.innerWidth, window.innerHeight);
        } else if (factoryComposer) {
          factoryComposer.setPixelRatio(pr);
          factoryComposer.setSize(window.innerWidth, window.innerHeight);
          if (factoryBloomPass) {
            factoryBloomPass.setSize(Math.floor(window.innerWidth * 0.5), Math.floor(window.innerHeight * 0.5));
          }
        }
      });
    }

    // ===================== Unified 35mm DSLR Optics, SSAO, Bokeh DoF & Filmic Lookdev =====================
    function initFactoryPostProcessing() {
      disposeFactoryPostProcessing();
      const LOOKDEV = root.EPIPHANY_LOOKDEV || null;
      const pr = Math.min(window.devicePixelRatio || 1, 1.5);
      renderer.setPixelRatio(pr);
      if (LOOKDEV && LOOKDEV.createCameraOpticsPipeline) {
        factoryLookdev = LOOKDEV.createCameraOpticsPipeline({
          THREE: THREE,
          renderer: renderer,
          scene: scene,
          camera: camera,
          width: window.innerWidth,
          height: window.innerHeight,
          pixelRatio: pr,
          preset: "factory"
        });
        if (factoryLookdev) {
          factoryComposer = factoryLookdev.composer;
          factoryBloomPass = factoryLookdev.bloomPass;
          factoryAcesPass = factoryLookdev.gradePass;
          msaaSamplesActive = factoryLookdev.msaaSamples || 0;
          return;
        }
      }
      if (!THREE.EffectComposer || !THREE.RenderPass || !THREE.UnrealBloomPass || !THREE.ShaderPass) return;
      const isWebGL2 = !!(renderer.capabilities && renderer.capabilities.isWebGL2);
      const hasFloatRt = isWebGL2 && !!(renderer.extensions && renderer.extensions.get("EXT_color_buffer_float"));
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
      factoryComposer = new THREE.EffectComposer(renderer, target);
      factoryComposer.setPixelRatio(pr);
      factoryComposer.setSize(window.innerWidth, window.innerHeight);
      factoryComposer.addPass(new THREE.RenderPass(scene, camera));
      factoryBloomPass = new THREE.UnrealBloomPass(
        new THREE.Vector2(Math.floor(window.innerWidth * 0.5), Math.floor(window.innerHeight * 0.5)),
        0.10,
        0.34,
        2.45
      );
      factoryComposer.addPass(factoryBloomPass);
    }

    function disposeFactoryPostProcessing() {
      if (factoryLookdev) {
        factoryLookdev.dispose();
        factoryLookdev = null;
        factoryComposer = null;
        factoryBloomPass = null;
        factoryAcesPass = null;
        return;
      }
      if (factoryBloomPass) {
        if (factoryBloomPass.dispose) factoryBloomPass.dispose();
        if (factoryBloomPass.basic && factoryBloomPass.basic.dispose) factoryBloomPass.basic.dispose();
        if (factoryBloomPass.compositeMaterial && factoryBloomPass.compositeMaterial.dispose) factoryBloomPass.compositeMaterial.dispose();
        if (factoryBloomPass.materialHighPassFilter && factoryBloomPass.materialHighPassFilter.dispose) factoryBloomPass.materialHighPassFilter.dispose();
        if (factoryBloomPass.separableBlurMaterials) {
          for (let i = 0; i < factoryBloomPass.separableBlurMaterials.length; i++) {
            if (factoryBloomPass.separableBlurMaterials[i] && factoryBloomPass.separableBlurMaterials[i].dispose) {
              factoryBloomPass.separableBlurMaterials[i].dispose();
            }
          }
        }
        factoryBloomPass = null;
      }
      if (factoryAcesPass) {
        if (factoryAcesPass.material && factoryAcesPass.material.dispose) factoryAcesPass.material.dispose();
        factoryAcesPass = null;
      }
      if (factoryComposer) {
        if (factoryComposer.copyPass && factoryComposer.copyPass.material && factoryComposer.copyPass.material.dispose) {
          factoryComposer.copyPass.material.dispose();
        }
        if (factoryComposer.renderTarget1) factoryComposer.renderTarget1.dispose();
        if (factoryComposer.renderTarget2) factoryComposer.renderTarget2.dispose();
        factoryComposer = null;
      }
    }

    // ===================== Mount & Guaranteed +0 Leak Teardown =====================
    function mount(existingFactoryState) {
      if (mounted) return;
      mounted = true;

      // Save host EffectComposer renderer state and enable 4x MSAA + ACESFilmic + HDR bloom
      prevToneMapping = renderer.toneMapping;
      prevToneMappingExposure = renderer.toneMappingExposure;
      prevOutputColorSpace = renderer.outputColorSpace;
      prevShadowAutoUpdate = renderer.shadowMap.autoUpdate;
      prevPixelRatio = renderer.getPixelRatio ? renderer.getPixelRatio() : 1;
      photoPlatesLoaded = false;
      renderer.setRenderTarget(null);
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.08;
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.shadowMap.autoUpdate = false;
      renderer.shadowMap.needsUpdate = true;
      heatmapHiddenApplied = false;

      scene = new THREE.Scene();
      scene.background = new THREE.Color("#06080c");
      scene.fog = new THREE.FogExp2("#06080c", 0.015);

      camera = new THREE.PerspectiveCamera(58, window.innerWidth / window.innerHeight, 0.08, 120);
      pmremTarget = buildFactoryPMREM();
      scene.environment = pmremTarget.texture;
      initFactoryPostProcessing();

      const PERF = getPerfApi();
      if (PERF) {
        // The plant key light is fixed and its shadow map bakes the static layout: redraw it only after a rebuild
        factoryShadowScheduler = PERF.createShadowMapScheduler(renderer, { staticOnly: true });
        factoryPerfGovernor = PERF.createAdaptivePerfGovernor({
          maxDpr: 1.5,
          minDpr: 1.0,
          onScaleChange: function (nextDpr) {
            if (!mounted) return;
            renderer.setPixelRatio(nextDpr);
            if (factoryLookdev && factoryLookdev.setSize) {
              factoryLookdev.setSize(window.innerWidth, window.innerHeight);
            } else if (factoryComposer && factoryComposer.setPixelRatio) {
              factoryComposer.setPixelRatio(nextDpr);
            }
          }
        });
        PERF.registerActiveScene("factory", {
          renderer: renderer,
          governor: factoryPerfGovernor,
          shadowScheduler: factoryShadowScheduler
        });
      }

      // Balanced Industrial Plant Lighting Rig (crisp high-contrast shadow key + zero-cost HemisphereLight ceiling bounce!)
      const hemi = new THREE.HemisphereLight(0xaec4dc, 0x161c24, 0.36);
      scene.add(hemi);

      const dirKey = new THREE.DirectionalLight(0xfff2de, 1.85);
      dirKey.position.set(16, 20, 14);
      if (root.EPIPHANY_LOOKDEV && root.EPIPHANY_LOOKDEV.applyCleanShadowBias) {
        root.EPIPHANY_LOOKDEV.applyCleanShadowBias(dirKey, 2048, {
          near: 2,
          far: 54,
          left: -16,
          right: 16,
          top: 14,
          bottom: -14
        });
      } else {
        dirKey.castShadow = true;
        dirKey.shadow.mapSize.set(2048, 2048);
        dirKey.shadow.camera.near = 2;
        dirKey.shadow.camera.far = 54;
        dirKey.shadow.camera.left = -16;
        dirKey.shadow.camera.right = 16;
        dirKey.shadow.camera.top = 14;
        dirKey.shadow.camera.bottom = -14;
        dirKey.shadow.bias = -0.00035;
        dirKey.shadow.normalBias = 0.024;
      }
      dirKeyLight = dirKey;
      scene.add(dirKey);
      scene.add(dirKey.target);

      const dirRim = new THREE.DirectionalLight(0x527aa6, 0.26);
      dirRim.position.set(-14, 12, -10);
      scene.add(dirRim);

      initSharedAssets();

      const simS = getSimState();
      if (root.EPIPHANY_ORG_HIRING) {
        root.EPIPHANY_ORG_HIRING.ensureOrgState(simS);
      }
      if (root.EPIPHANY_PLANTS_NETWORK) {
        root.EPIPHANY_PLANTS_NETWORK.ensurePlantsState(simS);
      }
      if (root.EPIPHANY_OEM_SUPPLY) {
        root.EPIPHANY_OEM_SUPPLY.ensureOemState(simS);
      }
      if (existingFactoryState) {
        factoryState = existingFactoryState;
      } else if (!factoryState) {
        factoryState = FSIM.createStarterFactory(Math.max(2, (simS && simS.stage) || 2));
      } else if (simS && simS.stage > factoryState.stage) {
        FSIM.expandFactoryGrid(factoryState, simS.stage);
      }
      FSIM.syncProductGenFromSim(factoryState, simS);
      FSIM.computeWorkerAssignments(factoryState, simS);
      if (factoryState.parts && factoryState.parts.activeCount === 0 && factoryState.machineIds && factoryState.machineIds.length > 0) {
        const savedShipped = factoryState.totalShipped;
        const savedScrap = factoryState.totalScrap;
        const savedRev = factoryState.liveRevenueUsd;
        const savedHealths = {};
        for (let hi = 0; hi < factoryState.machineIds.length; hi++) {
          const hm = factoryState.machines[factoryState.machineIds[hi]];
          if (hm) savedHealths[hm.id] = hm.health;
        }
        for (let w = 0; w < 64; w++) {
          FSIM.stepFactory(factoryState, 0.25, simS);
        }
        factoryState.totalShipped = savedShipped;
        factoryState.totalScrap = savedScrap;
        factoryState.liveRevenueUsd = savedRev;
        for (let hi = 0; hi < factoryState.machineIds.length; hi++) {
          const hm = factoryState.machines[factoryState.machineIds[hi]];
          if (hm && typeof savedHealths[hm.id] === "number") {
            hm.health = savedHealths[hm.id];
          }
        }
        FSIM.getFactoryHeatmapStats(factoryState);
      }

      buildEnvironment();
      buildGhostPreview();
      initHeatmapAndStampPools();
      initPartInstancedPools();
      initSparkPool();
      rebuildFactoryScene();
      applyProductGenVisuals(factoryState.productGen);
      syncInstancedParts();
      buildFactoryHud();
      const LOOKDEV = root.EPIPHANY_LOOKDEV || null;
      factoryPathTracer = (LOOKDEV && LOOKDEV.createHybridPathTracer && root.THREE_PT)
        ? LOOKDEV.createHybridPathTracer({
            THREE: THREE,
            THREE_PT: root.THREE_PT,
            renderer: renderer,
            scene: scene,
            camera: camera,
            preset: "factory",
            hdrUrl: "assets/ibl/ibl_factory_floor.hdr",
            bounces: 5,
            transmissiveBounces: 8,
            filterGlossyFactor: 0.45,
            maxSamples: 128,
            enableDenoise: true,
            onStatusChange: updateFactoryPathTraceHud
          })
        : null;
      if (root.EPIPHANY_OEM_UI) {
        root.EPIPHANY_OEM_UI.init({
          getSimState: getSimState,
          getFactoryState: function () { return factoryState; },
          playSfx: playSfx,
          onMutated: function (meta) {
            onSimStateDelta({ cashDelta: 0 });
            const curSim = getSimState();
            if (meta && (meta.shiftChanged || meta.orgChanged)) {
              FSIM.computeWorkerAssignments(factoryState, curSim);
              rebuildWorkerVisuals();
              optimizeFactoryBatches();
              renderBlueprintStampsBar();
            }
            const telNow = FSIM.getTelemetry(factoryState, curSim);
            updateAndonBoard(telNow);
            updateHudTelemetry(telNow);
          },
          onOpenChange: function (isOpen) {
            if (isOpen && root.__EPIPHANY__ && root.__EPIPHANY__.save && root.__EPIPHANY__.save.closeDrawer) {
              root.__EPIPHANY__.save.closeDrawer();
            }
            syncOemHudButton();
          }
        });
      }
      bindInputEvents();

      // Sync spindle plunge state first, then seed sparks ONLY on CNC machines whose tool bit is physically engaged!
      animateMachines(0.016, 0);
      for (let e = 0; e < Math.min(sparkEmitters.length, 6); e++) {
        const em = sparkEmitters[e];
        const m = factoryState.machines[em.id];
        if (m && m.status === "running" && m.cncCutting === true) {
          spawnSparkBurst(em, 5, 0.90, m.cncCutY);
        }
      }
      updateSparks(0.016);

      // Snap camera cleanly on mount
      camera.position.copy(fpPos);
      curLook.set(fpPos.x - Math.sin(fpYaw), fpPos.y + Math.sin(fpPitch), fpPos.z - Math.cos(fpYaw));
      camera.lookAt(curLook);
      setViewMode("fp", true);

      const tel = FSIM.getTelemetry(factoryState, getSimState());
      updateAndonBoard(tel);
      updateHudTelemetry(tel);
    }

    function unmount() {
      if (!mounted) return;
      mounted = false;
      clearEvents();
      if (factoryPathTracer) {
        factoryPathTracer.disable();
        factoryPathTracer = null;
      }

      Object.keys(keys).forEach(function (k) { keys[k] = false; });
      dragging = false;

      if (hudRoot && hudRoot.parentNode) hudRoot.parentNode.removeChild(hudRoot);
      hudRoot = null;
      if (styleEl && styleEl.parentNode) styleEl.parentNode.removeChild(styleEl);
      styleEl = null;
      if (root.EPIPHANY_OEM_UI) root.EPIPHANY_OEM_UI.destroy();

      // Guarantee +0 leaked WebGL geometries, textures, and materials!
      if (dirKeyLight && dirKeyLight.shadow && dirKeyLight.shadow.map) {
        dirKeyLight.shadow.map.dispose();
        dirKeyLight.shadow.map = null;
      }
      dirKeyLight = null;
      for (let i = 0; i < partPools.length; i++) {
        if (partPools[i] && partPools[i].dispose) partPools[i].dispose();
      }
      if (partStage3LedPool && partStage3LedPool.dispose) partStage3LedPool.dispose();
      if (convInstFrame && convInstFrame.dispose) convInstFrame.dispose();
      if (convInstBelt && convInstBelt.dispose) convInstBelt.dispose();
      if (convInstArrows && convInstArrows.dispose) convInstArrows.dispose();
      if (convInstAo && convInstAo.dispose) convInstAo.dispose();
      disposeInstancedBatchList(convFrameBatches);
      disposeInstancedBatchList(convRollerBatches);
      convRollerBatchesByVariant = [[], [], []];
      disposeInstancedBatchList(convEstopBatches);
      disposeInstancedBatchList(envPropBatches);
      disposeMachineBatches();
      if (agvInstancing) {
        agvInstancing.dispose();
        agvInstancing = null;
      }
      if (workerInstancing) {
        workerInstancing.dispose();
        workerInstancing = null;
      }
      optimizedTemplates.clear();
      workerDepthProxyGeos.clear();
      depthProxyMat = null;
      envBatched = false;
      if (factoryShadowScheduler) {
        factoryShadowScheduler.dispose();
        factoryShadowScheduler = null;
      }
      factoryPerfGovernor = null;
      convRollerMeta = null;
      convRollerCount = 0;
      if (volConeInst && volConeInst.dispose) volConeInst.dispose();
      if (dockConeInst && dockConeInst.dispose) dockConeInst.dispose();
      if (sparkMesh && sparkMesh.dispose) sparkMesh.dispose();
      if (heatmapTileInst && heatmapTileInst.dispose) heatmapTileInst.dispose();
      if (heatmapRingInst && heatmapRingInst.dispose) heatmapRingInst.dispose();
      if (stampGhostInst && stampGhostInst.dispose) stampGhostInst.dispose();
      if (pmremTarget) {
        pmremTarget.dispose();
        pmremTarget = null;
      }
      disposeFactoryPostProcessing();
      if (agvGroup && scene) scene.remove(agvGroup);
      if (workerGroup && scene) scene.remove(workerGroup);

      clearEnvResources();
      clearMachineResources();
      for (let i = 0; i < ownedGeos.length; i++) ownedGeos[i].dispose();
      ownedGeos.length = 0;
      for (let i = 0; i < ownedTexs.length; i++) ownedTexs[i].dispose();
      ownedTexs.length = 0;
      for (let i = 0; i < ownedMats.length; i++) ownedMats[i].dispose();
      ownedMats.length = 0;

      partPools = [];
      partStage3LedPool = null;
      agvGroup = null;
      agvVisuals = [];
      workerGroup = null;
      workerVisuals = [];
      convInstFrame = null;
      convInstBelt = null;
      convInstArrows = null;
      convInstAo = null;
      msaaSamplesActive = 0;
      photoPlatesLoaded = false;
      volConeInst = null;
      dockConeInst = null;
      sparkMesh = null;
      sparkEmitters = [];
      cncWorkLights = [];
      heatmapTileInst = null;
      heatmapRingInst = null;
      stampGhostInst = null;
      heatmapBadgePool.length = 0;
      lastStampPreview = null;
      heatmapEnabled = false;
      machineVisuals.clear();
      machineVisualList.length = 0;
      machineHitTargets.length = 0;
      envGroup = null;
      roofGroup = null;
      machineGroup = null;
      blueprintGroup = null;
      ghostGroup = null;
      beltTex = null;
      beltRoughTex = null;
      beltBumpTex = null;
      rollerPoolMaps = null;
      andonTex = null;
      andonCanvas = null;
      andonCtx = null;
      MAT = null;
      GEO = null;
      scene = null;
      camera = null;
      builtLayoutVersion = -1;

      // Restore host renderer state verbatim so Act 1 Garage EffectComposer + CinematicGradePass remain 100% intact
      renderer.setRenderTarget(null);
      if (prevPixelRatio !== null && renderer.setPixelRatio) renderer.setPixelRatio(prevPixelRatio);
      if (prevToneMapping !== null) renderer.toneMapping = prevToneMapping;
      if (prevToneMappingExposure !== null) renderer.toneMappingExposure = prevToneMappingExposure;
      if (prevOutputColorSpace !== null) renderer.outputColorSpace = prevOutputColorSpace;
      if (prevShadowAutoUpdate !== null) renderer.shadowMap.autoUpdate = prevShadowAutoUpdate;
      renderer.shadowMap.needsUpdate = true;
    }

    // ===================== Main Per-Frame Simulation & 60 FPS Render Tick =====================
    function tickAndRender(dt, elapsed) {
      if (!mounted || !scene || !camera) return;
      const frameT0 = performance.now();
      if (dt > 0) fpsAvg = fpsAvg * 0.90 + (1 / dt) * 0.10;

      const simS = getSimState();
      FSIM.syncProductGenFromSim(factoryState, simS);
      if (factoryState.productGen !== activeProductGen) {
        applyProductGenVisuals(factoryState.productGen);
      }
      const stepRes = FSIM.stepFactory(factoryState, dt, simS);
      const OEM = root.EPIPHANY_OEM_SUPPLY;
      if (OEM && simS) {
        const oemS = OEM.ensureOemState(simS);
        const oemStep = OEM.recordFactoryTick(oemS, factoryState, simS, stepRes, dt);
        if (stepRes.shippedDelta > 0 || oemStep.cashDelta !== 0) {
          onSimStateDelta({
            finishedDelta: stepRes.shippedDelta,
            cashDelta: oemStep.cashDelta
          });
        }
        if (oemStep.completedContract) {
          playSfx("sfx_order_chime");
        }
      } else if (stepRes.shippedDelta > 0) {
        onSimStateDelta({
          finishedDelta: stepRes.shippedDelta,
          cashDelta: stepRes.revenueDelta
        });
      }

      if (builtLayoutVersion !== factoryState.layoutVersion || (!usedBlenderMachines && getFactoryMachinesGlb())) {
        if (!usedBlenderMachines && getFactoryMachinesGlb()) {
          buildEnvironment();
        }
        rebuildFactoryScene();
      } else if (factoryState.workerAssignments && factoryState.workerAssignments.length !== workerVisuals.length && getCrewGlb()) {
        rebuildWorkerVisuals();
        optimizeFactoryBatches();
      }

      syncInstancedParts();
      animateMachines(dt, elapsed);

      if (viewMode === "fp") {
        let moveF = (keys["w"] || keys["arrowup"] ? 1 : 0) - (keys["s"] || keys["arrowdown"] ? 1 : 0);
        let moveR = (keys["d"] || keys["arrowright"] ? 1 : 0) - (keys["a"] || keys["arrowleft"] ? 1 : 0);
        if (moveF !== 0 || moveR !== 0) {
          const len = Math.hypot(moveF, moveR);
          moveF /= len; moveR /= len;
          const spd = 4.6 * dt;
          const fx = -Math.sin(fpYaw);
          const fz = -Math.cos(fpYaw);
          const rx = Math.cos(fpYaw);
          const rz = -Math.sin(fpYaw);
          fpPos.x = Math.max(-1.1, Math.min(factoryState.width + 1.1, fpPos.x + (fx * moveF + rx * moveR) * spd));
          fpPos.z = Math.max(-1.1, Math.min(factoryState.height + 1.1, fpPos.z + (fz * moveF + rz * moveR) * spd));
          headBob += dt * 9.0;
        }
        const ptStatic = !!(factoryPathTracer && factoryPathTracer.isEnabled() && moveF === 0 && moveR === 0 && !dragging);
        tmpVec.set(fpPos.x, fpPos.y + (ptStatic ? 0 : Math.sin(headBob) * 0.02), fpPos.z);
        if (ptStatic && camera.position.distanceToSquared(tmpVec) < 1e-4) {
          camera.position.copy(tmpVec);
        } else {
          camera.position.lerp(tmpVec, Math.min(1, dt * 10));
        }
        tmpLook.set(
          camera.position.x - Math.sin(fpYaw) * Math.cos(fpPitch),
          camera.position.y + Math.sin(fpPitch),
          camera.position.z - Math.cos(fpYaw) * Math.cos(fpPitch)
        );
        if (ptStatic && curLook.distanceToSquared(tmpLook) < 1e-4) {
          curLook.copy(tmpLook);
        } else {
          curLook.lerp(tmpLook, Math.min(1, dt * 14));
        }
        camera.lookAt(curLook);
      } else {
        let panF = (keys["w"] || keys["arrowup"] ? 1 : 0) - (keys["s"] || keys["arrowdown"] ? 1 : 0);
        let panR = (keys["d"] || keys["arrowright"] ? 1 : 0) - (keys["a"] || keys["arrowleft"] ? 1 : 0);
        if (panF !== 0 || panR !== 0) {
          const pSpd = bpDist * 0.72 * dt;
          const c = Math.cos(bpYaw);
          const s = Math.sin(bpYaw);
          bpTarget.x = Math.max(0, Math.min(factoryState.width, bpTarget.x + (panR * c - panF * s) * pSpd));
          bpTarget.z = Math.max(0, Math.min(factoryState.height, bpTarget.z + (-panF * c - panR * s) * pSpd));
        }
        if (keys["q"]) bpYaw += dt * 1.1;
        if (keys["e"]) bpYaw -= dt * 1.1;

        const horiz = Math.cos(bpPitch) * bpDist;
        tmpVec.set(
          bpTarget.x + Math.sin(bpYaw) * horiz,
          Math.sin(bpPitch) * bpDist,
          bpTarget.z + Math.cos(bpYaw) * horiz
        );
        const ptStaticBp = !!(factoryPathTracer && factoryPathTracer.isEnabled() && panF === 0 && panR === 0 && !keys["q"] && !keys["e"] && !dragging);
        if (ptStaticBp && camera.position.distanceToSquared(tmpVec) < 1e-4) {
          camera.position.copy(tmpVec);
        } else {
          camera.position.lerp(tmpVec, Math.min(1, dt * 7.5));
        }
        if (ptStaticBp && curLook.distanceToSquared(bpTarget) < 1e-4) {
          curLook.copy(bpTarget);
        } else {
          curLook.lerp(bpTarget, Math.min(1, dt * 8.5));
        }
        camera.lookAt(curLook);
      }

      if (elapsed - lastHudUpdate >= 0.28) {
        lastHudUpdate = elapsed;
        const tel = FSIM.getTelemetry(factoryState, simS);
        updateHudTelemetry(tel);
        if (elapsed - lastAndonUpdate >= 0.55) {
          lastAndonUpdate = elapsed;
          updateAndonBoard(tel);
        }
      }

      updateHeatmapVisuals(elapsed);
      frameDt = dt;
      frameElapsed = elapsed;
      if (factoryShadowScheduler) factoryShadowScheduler.beforeRender(false);
      if (factoryPathTracer && factoryPathTracer.isEnabled()) {
        factoryPathTracer.renderFrame(dt, elapsed, rasterRender);
      } else {
        rasterRender();
      }
      if (factoryPerfGovernor) {
        factoryPerfGovernor.recordFrame(performance.now() - frameT0, dt * 1000);
      }
    }

    // Hoisted out of tickAndRender so the frame loop allocates no closure
    function rasterRender() {
      // Resolve every world matrix once per frame, then copy the animated pivots into the GPU instance buffers.
      // The depth pre-pass and the beauty pass reuse these matrices instead of each walking the scene graph again.
      scene.updateMatrixWorld();
      if (machineInstancing) machineInstancing.sync();
      if (agvInstancing) agvInstancing.sync();
      if (workerInstancing) workerInstancing.sync();
      if (factoryLookdev) {
        if (viewMode === "blueprint") {
          factoryLookdev.setFocus(Math.max(8.0, bpDist), 2.65);
        }
        scene.matrixWorldAutoUpdate = false;
        try {
          factoryLookdev.render(frameDt, frameElapsed);
        } finally {
          scene.matrixWorldAutoUpdate = true;
        }
      } else if (factoryComposer) {
        factoryComposer.render();
      } else {
        renderer.render(scene, camera);
      }
    }

    // ===================== Deterministic Verification & Inspection API =====================
    return {
      mount: mount,
      unmount: unmount,
      isMounted: function () { return mounted; },
      getPathTracer: function () { return factoryPathTracer; },
      onCrewGlbReady: onCrewGlbReady,
      onFactoryMachinesGlbReady: onFactoryMachinesGlbReady,
      getRenderPipelineStatus: function () {
        const ld = factoryLookdev ? factoryLookdev.getStatus() : null;
        return {
          blenderMachinesLoaded: !!getFactoryMachinesGlb(),
          usedBlenderMachines: usedBlenderMachines,
          blenderMachineCount: blenderMachineCount,
          blenderAgvCount: blenderAgvCount,
          spinningRollerCount: convRollerCount,
          bloomActive: !!(factoryComposer && factoryBloomPass),
          msaaSamples: ld ? ld.msaaSamples : msaaSamplesActive,
          ssaoEnabled: ld ? ld.ssaoEnabled : false,
          dofEnabled: ld ? ld.dofEnabled : false,
          focusDistance: ld ? ld.focusDistance : 0,
          preset: ld ? ld.preset : "factory",
          photoPlatesLoaded: photoPlatesLoaded,
          floorNormalMap: !!(MAT && MAT.floor && MAT.floor.normalMap),
          wallNormalMap: !!(MAT && MAT.wall && MAT.wall.normalMap)
        };
      },
      tickAndRender: tickAndRender,
      setViewMode: setViewMode,
      getViewMode: function () { return viewMode; },
      getFactoryState: function () { return factoryState; },
      setFactoryState: setFactoryState,
      getTelemetry: function () { return factoryState ? FSIM.getTelemetry(factoryState, getSimState()) : null; },
      getFps: function () { return Math.round(fpsAvg); },
      loadStarterPreset: loadStarterPreset,
      loadMegaLinePreset: loadMegaLinePreset,
      setProductGen: function (gen) { return setProductGen(gen, true); },
      getProductGen: function () { return activeProductGen; },
      getAgvCount: function () { return agvVisuals.length; },
      getAgvStates: function () {
        return factoryState && factoryState.agvs
          ? factoryState.agvs.map(function (a) {
              return { id: a.id, x: a.x, z: a.z, yaw: a.yaw, state: a.state, cargo: a.cargo, totalTrips: a.totalTrips };
            })
          : [];
      },
      getWorkerCount: function () { return workerVisuals.length; },
      getWorkerStates: function () {
        return factoryState && factoryState.workerAssignments
          ? factoryState.workerAssignments.slice()
          : [];
      },
      setCameraPose: function (pos, look) {
        if (!mounted) return;
        const focusDist = Math.hypot(look[0] - pos[0], look[1] - pos[1], look[2] - pos[2]);
        if (viewMode === "fp") {
          fpPos.set(pos[0], pos[1], pos[2]);
          const dx = look[0] - pos[0];
          const dy = look[1] - pos[1];
          const dz = look[2] - pos[2];
          fpYaw = Math.atan2(-dx, -dz);
          fpPitch = Math.atan2(dy, Math.hypot(dx, dz));
          camera.position.set(pos[0], pos[1], pos[2]);
          curLook.set(look[0], look[1], look[2]);
          camera.lookAt(curLook);
          if (factoryLookdev) {
            factoryLookdev.setFocusImmediate(Math.max(1.8, Math.min(16.0, focusDist)), 1.32);
          }
        } else {
          bpTarget.set(look[0], look[1], look[2]);
          const dx = pos[0] - look[0];
          const dy = pos[1] - look[1];
          const dz = pos[2] - look[2];
          bpDist = Math.hypot(dx, dy, dz);
          bpPitch = Math.asin(Math.max(0.2, Math.min(0.99, dy / Math.max(0.1, bpDist))));
          bpYaw = Math.atan2(dx, dz);
          camera.position.set(pos[0], pos[1], pos[2]);
          curLook.copy(bpTarget);
          camera.lookAt(curLook);
          if (factoryLookdev) {
            factoryLookdev.setFocusImmediate(Math.max(8.0, bpDist), 2.65);
          }
        }
      },
      selectMachineAt: function (x, z) {
        const m = factoryState ? FSIM.getMachineAt(factoryState, x, z) : null;
        selectedMachineId = m ? m.id : null;
        renderInspector();
        return m;
      },
      setToolAndHover: function (tool, tx, tz, dir) {
        selectedTool = tool;
        if (typeof dir === "number") buildDir = ((dir % 4) + 4) % 4;
        renderBuildPalette();
        if (ghostGroup && viewMode === "blueprint" && tool !== "inspect" && tool !== "demolish") {
          const occupied = FSIM.getMachineAt(factoryState, tx, tz) !== null;
          ghostGroup.visible = true;
          ghostGroup.position.set(tx + 0.5, 0, tz + 0.5);
          ghostGroup.rotation.y = DIR_ROT_Y[buildDir];
          const mat = occupied ? ghostMatInvalid : ghostMatValid;
          ghostGroup.userData.body.material = mat;
          ghostDirArrow.material = mat;
        }
      },
      upgradeSelectedMachine: upgradeSelectedMachine,
      setHeatmapEnabled: function (v) { return setHeatmapEnabled(v, true); },
      isHeatmapEnabled: function () { return heatmapEnabled; },
      getHeatmapStats: function () { return factoryState ? FSIM.getFactoryHeatmapStats(factoryState) : null; },
      setSandboxFree: function (v) { sandboxFree = !!v; renderInspector(); return sandboxFree; },
      setStampPreview: function (stampId, tx, tz, dir, sx, sy) {
        if (!mounted || !factoryState) return null;
        if (!stampId) {
          selectedTool = "inspect";
          hideStampGhost();
          renderBuildPalette();
          renderBlueprintStampsBar();
          return null;
        }
        selectedTool = "stamp:" + stampId;
        if (typeof dir === "number") buildDir = ((dir % 4) + 4) % 4;
        if (viewMode !== "blueprint") setViewMode("blueprint", true);
        if (ghostGroup) ghostGroup.visible = false;
        renderBuildPalette();
        renderBlueprintStampsBar();
        return updateStampGhostPreview(stampId, tx, tz, buildDir, sx, sy);
      },
      placeBlueprintStampAt: function (stampId, tx, tz, dir, opts) {
        if (!mounted || !factoryState) return { ok: false, reason: "Not mounted" };
        const simS = getSimState();
        const o = opts || {};
        const useSandbox = typeof o.sandbox === "boolean" ? o.sandbox : sandboxFree;
        const res = FSIM.placeBlueprintStamp(factoryState, stampId, tx, tz, typeof dir === "number" ? dir : buildDir, {
          cash: simS ? simS.cash : 0,
          sandbox: useSandbox,
          free: !!o.free,
          simState: simS
        });
        if (res.ok) {
          onSimStateDelta({ cashDelta: res.cashDelta || 0 });
          playSfx("sfx_stamp_place");
          rebuildFactoryScene();
          const tel = FSIM.getTelemetry(factoryState, simS);
          updateAndonBoard(tel);
          updateHudTelemetry(tel);
        } else {
          playSfx("sfx_ratchet");
        }
        return res;
      },
      serviceMachineById: function (machineId, opts) {
        if (!mounted || !factoryState) return { ok: false, reason: "Not mounted" };
        const simS = getSimState();
        const o = opts || {};
        const useSandbox = typeof o.sandbox === "boolean" ? o.sandbox : sandboxFree;
        const res = FSIM.serviceMachine(factoryState, machineId, simS, { sandbox: useSandbox, free: !!o.free });
        if (res.ok) {
          playSfx("sfx_wrench_service");
          onSimStateDelta({ cashDelta: 0 });
          renderInspector();
          const tel = FSIM.getTelemetry(factoryState, simS);
          updateHudTelemetry(tel);
          updateHeatmapBanner(FSIM.getFactoryHeatmapStats(factoryState));
        }
        return res;
      },
      serviceAllWorn: function (opts) {
        if (!mounted || !factoryState) return { ok: false, reason: "Not mounted" };
        const simS = getSimState();
        const o = opts || {};
        const useSandbox = typeof o.sandbox === "boolean" ? o.sandbox : sandboxFree;
        const res = FSIM.serviceAllWornMachines(factoryState, simS, {
          sandbox: useSandbox,
          free: !!o.free,
          threshold: typeof o.threshold === "number" ? o.threshold : 60
        });
        if (res.ok) {
          playSfx("sfx_wrench_service");
          onSimStateDelta({ cashDelta: 0 });
          renderInspector();
          const tel = FSIM.getTelemetry(factoryState, simS);
          updateHudTelemetry(tel);
          updateHeatmapBanner(FSIM.getFactoryHeatmapStats(factoryState));
        }
        return res;
      },
      placeMachineAt: function (type, tx, tz, dir) {
        if (!mounted || !factoryState) return { ok: false, reason: "Not mounted" };
        const simS = getSimState();
        const res = FSIM.placeMachine(factoryState, type, tx, tz, typeof dir === "number" ? dir : buildDir, {
          cash: simS ? simS.cash : 0,
          stage: simS ? Math.max(2, simS.stage || 2) : factoryState.stage
        });
        if (res.ok) {
          onSimStateDelta({ cashDelta: res.cashDelta || 0 });
          playSfx("sfx_metal_fit");
          rebuildFactoryScene();
        } else {
          playSfx("sfx_ratchet");
        }
        return res;
      },
      demolishMachineAt: function (tx, tz) {
        if (!mounted || !factoryState) return { ok: false, reason: "Not mounted" };
        const res = FSIM.demolishMachine(factoryState, tx, tz, { sandbox: sandboxFree });
        if (res.ok) {
          onSimStateDelta({ cashDelta: res.cashDelta || 0 });
          if (selectedMachineId !== null && !factoryState.machines[selectedMachineId]) selectedMachineId = null;
          playSfx("sfx_ratchet");
          rebuildFactoryScene();
          renderInspector();
        }
        return res;
      },
      getDrawCalls: function () { return renderer.info.render.calls; },
      openOemModal: function (tab) { openOemModal(tab, true); },
      closeOemModal: function () { closeOemModal(true); },
      isOemModalOpen: isOemModalOpen,
      getOemState: function () {
        const OEM = root.EPIPHANY_OEM_SUPPLY;
        return OEM ? OEM.ensureOemState(getSimState()) : null;
      },
      getOemSummary: function () {
        const OEM = root.EPIPHANY_OEM_SUPPLY;
        const s = getSimState();
        return OEM ? OEM.getPnlSummary(OEM.ensureOemState(s), factoryState, s) : null;
      },
      getOrgState: function () {
        const ORG = root.EPIPHANY_ORG_HIRING;
        return ORG ? ORG.ensureOrgState(getSimState()) : null;
      },
      getOrgModifiers: function () {
        const ORG = root.EPIPHANY_ORG_HIRING;
        return ORG ? ORG.getOrgModifiers(ORG.ensureOrgState(getSimState())) : null;
      },
      getPlantsState: function () {
        const PLANTS = root.EPIPHANY_PLANTS_NETWORK;
        return PLANTS ? PLANTS.ensurePlantsState(getSimState()) : null;
      },
      getPlantsModifiers: function () {
        const PLANTS = root.EPIPHANY_PLANTS_NETWORK;
        return PLANTS ? PLANTS.getNetworkModifiers(PLANTS.ensurePlantsState(getSimState())) : null;
      },
      getPlantsSummary: function () {
        const PLANTS = root.EPIPHANY_PLANTS_NETWORK;
        const OEM = root.EPIPHANY_OEM_SUPPLY;
        const s = getSimState();
        if (!PLANTS) return null;
        return PLANTS.getGlobalNetworkSummary(
          PLANTS.ensurePlantsState(s),
          factoryState,
          OEM ? OEM.ensureOemState(s) : (s && s.oemSupply),
          s,
          s && s.orgHiring
        );
      },
      getWebGLMemory: function () {
        return {
          geometries: renderer.info.memory.geometries,
          textures: renderer.info.memory.textures
        };
      }
    };
  }

  root.EPIPHANY_FACTORY_3D = {
    createFactory3D: createFactory3D
  };
})(typeof globalThis !== "undefined" ? globalThis : window);
