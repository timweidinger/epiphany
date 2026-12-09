/* Epiphany: Hyper-Realistic 3D First-Person + CAD Blueprint Factory Engine
 * GPU-Instanced 5,000-Part Conveyor Pipeline, 5-Tier Animated Robotics, Zero-Leak WebGL Teardown.
 */
(function (root) {
  "use strict";

  const FSIM = root.EPIPHANY_FACTORY_SIM;

  // Direction Y-rotations matching DX=[0,1,0,-1], DZ=[-1,0,1,0] where local +Z is forward or +X is forward.
  // Convention for all machine models: local +X is forward (East = rotY 0).
  // dir 0 (N, -Z): rotY = +PI/2
  // dir 1 (E, +X): rotY = 0
  // dir 2 (S, +Z): rotY = -PI/2
  // dir 3 (W, -X): rotY = PI
  const DIR_ROT_Y = [Math.PI * 0.5, 0, -Math.PI * 0.5, Math.PI];
  const DIR_COS = [0, 1, 0, -1];
  const DIR_SIN = [1, 0, -1, 0];

  function createFactory3D(opts) {
    const renderer = opts.renderer;
    const getSimState = opts.getSimState;
    const onSimStateDelta = opts.onSimStateDelta || function () {};
    const onExitToGarage = opts.onExitToGarage || function () {};
    const playSfx = opts.playSfx || function () {};

    let mounted = false;
    let scene = null;
    let camera = null;
    let pmremTarget = null;
    let factoryState = null;

    // Tracked WebGL resources for guaranteed +0 leak dispose()
    const ownedGeos = [];
    const ownedMats = [];
    const ownedTexs = [];

    function trackGeo(g) { ownedGeos.push(g); return g; }
    function trackMat(m) { ownedMats.push(m); return m; }
    function trackTex(t) { ownedTexs.push(t); return t; }

    // Camera & Interaction State
    let viewMode = "fp"; // "fp" | "blueprint"
    let selectedTool = "inspect"; // "inspect" | "demolish" | machine type
    let buildDir = 1; // 0=N, 1=E, 2=S, 3=W
    let selectedMachineId = null;
    let hoverTile = { x: -1, z: -1, valid: false };
    let sandboxFree = true; // Lets player freely build & upgrade during preview or toggle off for strict Cash mode

    // FP camera pose
    const fpPos = new THREE.Vector3(3.2, 1.72, 6.2);
    let fpYaw = -1.32; // Looking East-Northeast down the automated lines
    let fpPitch = -0.11;
    let headBob = 0;

    // Overhead Blueprint CAD camera pose
    const bpTarget = new THREE.Vector3(9.0, 0.0, 6.0);
    let bpDist = 18.5;
    let bpYaw = 0.0;
    let bpPitch = 0.98; // High isometric architectural angle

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

    // Scene groups & pools
    let envGroup = null;
    let roofGroup = null;
    let dirKeyLight = null;
    let machineGroup = null;
    let blueprintGroup = null;
    let ghostGroup = null;
    let ghostMatValid = null;
    let ghostMatInvalid = null;
    let ghostDirArrow = null;

    // Dynamic texture handles
    let beltTex = null;
    let andonCanvas = null;
    let andonCtx = null;
    let andonTex = null;
    let lastAndonUpdate = 0;
    let lastHudUpdate = 0;
    let fpsAvg = 60;

    // Shared Materials & Geometries
    let MAT = null;
    let GEO = null;

    // GPU-Instanced pools
    let partPools = []; // 4 THREE.InstancedMesh (stage 0..3, capacity 5000 each)
    let convInstFrame = null;
    let convInstBelt = null;
    let convInstMag = null;
    let convInstArrows = null;

    // Interactive machine 3D entries (id -> { group, type, tier, parts: {...}, lightMesh })
    const machineVisuals = new Map();
    const machineHitTargets = [];
    let builtLayoutVersion = -1;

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
    // Builds rich multi-part valve & machine components into a SINGLE BufferGeometry (1 draw call!)
    function buildMergedColoredGeo(partsSpec) {
      const positions = [];
      const normals = [];
      const colors = [];
      const tmpColor = new THREE.Color();

      for (let i = 0; i < partsSpec.length; i++) {
        const spec = partsSpec[i];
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
          positions.push(posAttr.getX(v), posAttr.getY(v), posAttr.getZ(v));
          normals.push(normAttr.getX(v), normAttr.getY(v), normAttr.getZ(v));
          colors.push(tmpColor.r, tmpColor.g, tmpColor.b);
        }
        if (nonIdx !== g) nonIdx.dispose();
        g.dispose();
      }

      const merged = new THREE.BufferGeometry();
      merged.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
      merged.setAttribute("normal", new THREE.Float32BufferAttribute(normals, 3));
      merged.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
      return trackGeo(merged);
    }

    // ===================== Procedural Textures =====================
    function makeCanvasTex(w, h, drawFn, repX, repY) {
      const c = document.createElement("canvas");
      c.width = w;
      c.height = h;
      const g = c.getContext("2d");
      drawFn(g, w, h);
      const tex = new THREE.CanvasTexture(c);
      tex.encoding = THREE.sRGBEncoding;
      if (repX || repY) {
        tex.wrapS = THREE.RepeatWrapping;
        tex.wrapT = THREE.RepeatWrapping;
        tex.repeat.set(repX || 1, repY || 1);
      }
      tex.anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy());
      return trackTex(tex);
    }

    function buildFactoryPMREM() {
      const pmrem = new THREE.PMREMGenerator(renderer);
      pmrem.compileEquirectangularShader();
      const envScene = new THREE.Scene();
      envScene.background = new THREE.Color("#141b24");

      const stripGeo = new THREE.PlaneGeometry(14, 1.8);
      const stripMat = new THREE.MeshBasicMaterial({ color: 0xeef6ff, side: THREE.DoubleSide });
      const amberMat = new THREE.MeshBasicMaterial({ color: 0xffb85c, side: THREE.DoubleSide });
      const floorMat = new THREE.MeshBasicMaterial({ color: 0x262d36, side: THREE.DoubleSide });

      for (let z = -5; z <= 5; z += 5) {
        const s = new THREE.Mesh(stripGeo, stripMat);
        s.position.set(0, 6, z);
        s.rotation.x = Math.PI / 2;
        envScene.add(s);
      }
      const side = new THREE.Mesh(stripGeo, amberMat);
      side.position.set(-8, 2.5, 0);
      side.rotation.y = Math.PI / 2;
      envScene.add(side);

      const botGeo = new THREE.PlaneGeometry(20, 20);
      const bot = new THREE.Mesh(botGeo, floorMat);
      bot.position.set(0, -4, 0);
      bot.rotation.x = -Math.PI / 2;
      envScene.add(bot);

      const rt = pmrem.fromScene(envScene, 0.03);
      stripGeo.dispose();
      stripMat.dispose();
      amberMat.dispose();
      floorMat.dispose();
      botGeo.dispose();
      pmrem.dispose();
      return rt;
    }

    function initSharedAssets() {
      // Concrete epoxy floor texture (rich dark industrial slate epoxy with subtle specular grain)
      const floorTex = makeCanvasTex(512, 512, function (g, w, h) {
        g.fillStyle = "#1c222b";
        g.fillRect(0, 0, w, h);
        // Subtle epoxy aggregate speckle
        for (let i = 0; i < 6500; i++) {
          const x = (i * 97) % w;
          const y = (i * 193) % h;
          const v = 24 + ((i * 37) % 18);
          g.fillStyle = "rgb(" + v + "," + (v + 4) + "," + (v + 9) + ")";
          g.fillRect(x, y, 2, 2);
        }
        // Expansion seam grid every 1m (2x2 tiles per texture repeat)
        g.strokeStyle = "rgba(8, 11, 16, 0.65)";
        g.lineWidth = 3;
        g.strokeRect(1.5, 1.5, w - 3, h - 3);
        g.beginPath();
        g.moveTo(w / 2, 0); g.lineTo(w / 2, h);
        g.moveTo(0, h / 2); g.lineTo(w, h / 2);
        g.stroke();
        // Faint technical corner crosshairs
        g.strokeStyle = "rgba(230, 162, 60, 0.16)";
        g.lineWidth = 1.5;
        g.beginPath();
        g.moveTo(w / 2 - 12, h / 2); g.lineTo(w / 2 + 12, h / 2);
        g.moveTo(w / 2, h / 2 - 12); g.lineTo(w / 2, h / 2 + 12);
        g.stroke();
      }, 1, 1);

      // Moving conveyor belt / roller texture
      beltTex = makeCanvasTex(256, 256, function (g, w, h) {
        g.fillStyle = "#1a1f26";
        g.fillRect(0, 0, w, h);
        // Transverse steel rollers / slats
        for (let y = 0; y < h; y += 32) {
          g.fillStyle = "#2b333e";
          g.fillRect(0, y, w, 18);
          g.fillStyle = "#3c4654";
          g.fillRect(0, y + 3, w, 4);
          g.fillStyle = "#11151b";
          g.fillRect(0, y + 20, w, 4);
        }
        // Subtle center lane guide stripes
        g.fillStyle = "rgba(230, 162, 60, 0.35)";
        g.fillRect(w * 0.32, 0, 3, h);
        g.fillRect(w * 0.68, 0, 3, h);
        // Subtle directional chevron
        g.strokeStyle = "rgba(247, 199, 116, 0.32)";
        g.lineWidth = 4;
        for (let y = 16; y < h; y += 64) {
          g.beginPath();
          g.moveTo(w * 0.38, y + 14);
          g.lineTo(w * 0.5, y);
          g.lineTo(w * 0.62, y + 14);
          g.stroke();
        }
      }, 1, 1);

      // Hazard stripe texture (safety yellow + charcoal black)
      const hazardTex = makeCanvasTex(128, 128, function (g, w, h) {
        g.fillStyle = "#e6a825";
        g.fillRect(0, 0, w, h);
        g.fillStyle = "#191c20";
        for (let i = -h; i < w + h; i += 32) {
          g.beginPath();
          g.moveTo(i, 0);
          g.lineTo(i + 16, 0);
          g.lineTo(i - h + 16, h);
          g.lineTo(i - h, h);
          g.closePath();
          g.fill();
        }
      }, 3, 1);

      // Overhead LED Andon Production Scoreboard CanvasTexture
      andonCanvas = document.createElement("canvas");
      andonCanvas.width = 1024;
      andonCanvas.height = 256;
      andonCtx = andonCanvas.getContext("2d");
      andonTex = trackTex(new THREE.CanvasTexture(andonCanvas));
      andonTex.encoding = THREE.sRGBEncoding;

      // Industrial HMI screen texture
      const hmiTex = makeCanvasTex(256, 160, function (g, w, h) {
        g.fillStyle = "#0a1118";
        g.fillRect(0, 0, w, h);
        g.strokeStyle = "#38c98a";
        g.lineWidth = 3;
        g.strokeRect(6, 6, w - 12, h - 12);
        g.fillStyle = "#38c98a";
        g.font = "bold 18px monospace";
        g.fillText("CNC HAAS VF-4", 18, 34);
        g.fillStyle = "#e6a23c";
        g.font = "bold 15px monospace";
        g.fillText("RPM: 12,400 | Cpk 1.72", 18, 60);
        // Mini load waveform
        g.strokeStyle = "#57bce8";
        g.lineWidth = 2.5;
        g.beginPath();
        for (let x = 18; x < w - 18; x += 8) {
          const y = 110 + Math.sin(x * 0.14) * 18 + Math.cos(x * 0.35) * 6;
          if (x === 18) g.moveTo(x, y); else g.lineTo(x, y);
        }
        g.stroke();
      });

      // Shared PBR Materials
      MAT = {
        floor: trackMat(new THREE.MeshStandardMaterial({ map: floorTex, roughness: 0.34, metalness: 0.14 })),
        wall: trackMat(new THREE.MeshStandardMaterial({ color: 0x151c25, roughness: 0.78, metalness: 0.25 })),
        dado: trackMat(new THREE.MeshStandardMaterial({ color: 0x222a34, roughness: 0.70, metalness: 0.15 })),
        truss: trackMat(new THREE.MeshStandardMaterial({ color: 0x181f28, roughness: 0.44, metalness: 0.78 })),
        ledFixture: trackMat(new THREE.MeshStandardMaterial({ color: 0xf4f9ff, emissive: 0xdff0ff, emissiveIntensity: 1.5, roughness: 0.2 })),
        yellowLine: trackMat(new THREE.MeshStandardMaterial({ color: 0xe6a825, roughness: 0.42, metalness: 0.08 })),
        hazard: trackMat(new THREE.MeshStandardMaterial({ map: hazardTex, roughness: 0.42, metalness: 0.12 })),
        steelDark: trackMat(new THREE.MeshStandardMaterial({ color: 0x1e252f, roughness: 0.34, metalness: 0.84 })),
        steelLight: trackMat(new THREE.MeshStandardMaterial({ color: 0xc2ccd8, roughness: 0.22, metalness: 0.88 })),
        cncBody: trackMat(new THREE.MeshStandardMaterial({ color: 0xd6dde6, roughness: 0.28, metalness: 0.40 })),
        cncTrim: trackMat(new THREE.MeshStandardMaterial({ color: 0x1a2028, roughness: 0.36, metalness: 0.70 })),
        robotOrange: trackMat(new THREE.MeshStandardMaterial({ color: 0xf25c14, roughness: 0.24, metalness: 0.45 })),
        cobotBlue: trackMat(new THREE.MeshStandardMaterial({ color: 0x267cc4, roughness: 0.26, metalness: 0.38 })),
        cobotWhite: trackMat(new THREE.MeshStandardMaterial({ color: 0xeaf0f6, roughness: 0.22, metalness: 0.22 })),
        rackBlue: trackMat(new THREE.MeshStandardMaterial({ color: 0x1e4c76, roughness: 0.36, metalness: 0.62 })),
        brass: trackMat(new THREE.MeshStandardMaterial({ color: 0xe2ae48, roughness: 0.20, metalness: 0.94 })),
        woodPallet: trackMat(new THREE.MeshStandardMaterial({ color: 0x8b6743, roughness: 0.84, metalness: 0.02 })),
        cardboard: trackMat(new THREE.MeshStandardMaterial({ color: 0xb68d5e, roughness: 0.86, metalness: 0.02 })),
        glassWindow: trackMat(new THREE.MeshPhysicalMaterial({ color: 0x85cbe8, transparent: true, opacity: 0.30, roughness: 0.06, metalness: 0.12 })),
        coolantGlow: trackMat(new THREE.MeshStandardMaterial({ color: 0x22b8e0, emissive: 0x1298c4, emissiveIntensity: 0.95, roughness: 0.15, metalness: 0.1 })),
        hmi: trackMat(new THREE.MeshStandardMaterial({ map: hmiTex, emissive: 0x1f4034, emissiveIntensity: 0.55, roughness: 0.25 })),
        andonScreen: trackMat(new THREE.MeshBasicMaterial({ map: andonTex })),
        belt: trackMat(new THREE.MeshStandardMaterial({ map: beltTex, roughness: 0.58, metalness: 0.22 })),
        magRail: trackMat(new THREE.MeshStandardMaterial({ color: 0x4dbef0, emissive: 0x2aa0d8, emissiveIntensity: 1.05, roughness: 0.2 })),
        flowArrow: trackMat(new THREE.MeshBasicMaterial({ color: 0xf7c774, transparent: true, opacity: 0.90 })),
        lightGreen: trackMat(new THREE.MeshStandardMaterial({ color: 0x12d972, emissive: 0x0ec466, emissiveIntensity: 1.15, roughness: 0.22 })),
        lightAmber: trackMat(new THREE.MeshStandardMaterial({ color: 0xf59c1a, emissive: 0xe68a00, emissiveIntensity: 1.15, roughness: 0.22 })),
        lightRed: trackMat(new THREE.MeshStandardMaterial({ color: 0xf0382e, emissive: 0xd92118, emissiveIntensity: 1.25, roughness: 0.22 })),
        torqueFlash: trackMat(new THREE.MeshBasicMaterial({ color: 0x7affc8, transparent: true, opacity: 0.0 })),
        visionCyan: trackMat(new THREE.MeshStandardMaterial({ color: 0x42d4ff, emissive: 0x1cb2e8, emissiveIntensity: 1.25, roughness: 0.15 })),
        scrapBinRed: trackMat(new THREE.MeshStandardMaterial({ color: 0xaa3028, roughness: 0.42, metalness: 0.40 })),
        partVertexMat: trackMat(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.24, metalness: 0.82 }))
      };

      ghostMatValid = trackMat(new THREE.MeshBasicMaterial({ color: 0x38c98a, transparent: true, opacity: 0.42, depthWrite: false }));
      ghostMatInvalid = trackMat(new THREE.MeshBasicMaterial({ color: 0xe05a4f, transparent: true, opacity: 0.48, depthWrite: false }));

      // Shared primitive geometries
      GEO = {
        unitBox: trackGeo(new THREE.BoxGeometry(1, 1, 1)),
        poleCyl: trackGeo(new THREE.CylinderGeometry(0.025, 0.025, 0.46, 8)),
        beaconCyl: trackGeo(new THREE.CylinderGeometry(0.055, 0.055, 0.12, 10)),
        spindleCyl: trackGeo(new THREE.CylinderGeometry(0.055, 0.03, 0.24, 10)),
        convFrame: trackGeo(new THREE.BoxGeometry(0.98, 0.14, 0.92)),
        convBelt: trackGeo(new THREE.BoxGeometry(0.98, 0.04, 0.76)),
        convMag: trackGeo(new THREE.BoxGeometry(0.94, 0.04, 0.04)),
        flowArrow: buildMergedColoredGeo([
          { kind: "box", w: 0.28, h: 0.025, d: 0.08, x: -0.06, y: 0, z: 0, color: 0xf7c774 },
          { kind: "box", w: 0.16, h: 0.025, d: 0.07, x: 0.12, y: 0, z: -0.06, ry: -0.65, color: 0xf7c774 },
          { kind: "box", w: 0.16, h: 0.025, d: 0.07, x: 0.12, y: 0, z: 0.06, ry: 0.65, color: 0xf7c774 }
        ]),
        // 4 Distinct ThermoLock-82 Visual Transformation Stages (each 1 draw call via InstancedMesh!)
        partStage0: buildMergedColoredGeo([
          // Raw brushed 6061-T6 aluminum billet block
          { kind: "box", w: 0.14, h: 0.085, d: 0.105, x: 0, y: 0.045, z: 0, color: 0xd6dee8 },
          { kind: "box", w: 0.12, h: 0.012, d: 0.085, x: 0, y: 0.092, z: 0, color: 0xeef3f8 }
        ]),
        partStage1: buildMergedColoredGeo([
          // CNC-machined finned silver valve housing + side barb ports
          { kind: "cyl", rt: 0.052, rb: 0.056, h: 0.105, seg: 10, x: 0, y: 0.052, z: 0, color: 0xcbd4df },
          { kind: "cyl", rt: 0.022, rb: 0.022, h: 0.15, seg: 8, rz: Math.PI / 2, x: 0, y: 0.055, z: 0, color: 0xb7c2cf },
          { kind: "cyl", rt: 0.036, rb: 0.036, h: 0.03, seg: 10, x: 0, y: 0.11, z: 0, color: 0xe5ecf4 }
        ]),
        partStage2: buildMergedColoredGeo([
          // Type III Hard-Anodized dark gunmetal housing + golden C26000 brass wax core!
          { kind: "cyl", rt: 0.054, rb: 0.058, h: 0.105, seg: 10, x: 0, y: 0.052, z: 0, color: 0x3b4450 },
          { kind: "cyl", rt: 0.022, rb: 0.022, h: 0.155, seg: 8, rz: Math.PI / 2, x: 0, y: 0.055, z: 0, color: 0x4b5563 },
          { kind: "cyl", rt: 0.032, rb: 0.032, h: 0.045, seg: 10, x: 0, y: 0.115, z: 0, color: 0xe5b14c },
          { kind: "cyl", rt: 0.044, rb: 0.044, h: 0.012, seg: 10, x: 0, y: 0.098, z: 0, color: 0x16191e }
        ]),
        partStage3: buildMergedColoredGeo([
          // Finished ThermoLock-82: anodized body, brass inlet/bypass barb fittings, stainless cap, emerald QA dot!
          { kind: "cyl", rt: 0.056, rb: 0.06, h: 0.108, seg: 10, x: 0, y: 0.054, z: 0, color: 0x303842 },
          { kind: "cyl", rt: 0.024, rb: 0.024, h: 0.17, seg: 8, rz: Math.PI / 2, x: 0, y: 0.056, z: 0, color: 0xe8b54f },
          { kind: "cyl", rt: 0.052, rb: 0.052, h: 0.028, seg: 10, x: 0, y: 0.118, z: 0, color: 0xdbe3ec },
          { kind: "box", w: 0.032, h: 0.014, d: 0.032, x: 0, y: 0.136, z: 0, color: 0x38e094 }
        ])
      };
    }

    // ===================== Build Industrial Bay Architecture =====================
    function buildEnvironment() {
      if (envGroup) {
        scene.remove(envGroup);
      }
      envGroup = new THREE.Group();
      const W = factoryState.width;
      const H = factoryState.height;
      const wallH = 6.6;

      // Update floor texture repeat to match exact meters (1 repeat = 2m x 2m)
      MAT.floor.map.repeat.set(W * 0.5, H * 0.5);
      MAT.floor.map.needsUpdate = true;

      // Concrete Epoxy Floor Slab
      const floorGeo = trackGeo(new THREE.PlaneGeometry(W + 4, H + 4));
      const floorMesh = new THREE.Mesh(floorGeo, MAT.floor);
      floorMesh.rotation.x = -Math.PI / 2;
      floorMesh.position.set(W * 0.5, 0, H * 0.5);
      floorMesh.receiveShadow = true;
      envGroup.add(floorMesh);

      // Safety-Yellow Painted Perimeter Walkway Aisle Markings
      const lineThick = 0.09;
      const borderConfigs = [
        [W + 0.4, lineThick, W * 0.5, -0.15],
        [W + 0.4, lineThick, W * 0.5, H + 0.15],
        [lineThick, H + 0.4, -0.15, H * 0.5],
        [lineThick, H + 0.4, W + 0.15, H * 0.5]
      ];
      for (let i = 0; i < borderConfigs.length; i++) {
        const b = borderConfigs[i];
        const m = new THREE.Mesh(GEO.unitBox, MAT.yellowLine);
        m.scale.set(b[0], 0.008, b[1]);
        m.position.set(b[2], 0.004, b[3]);
        envGroup.add(m);
      }

      // 4 Bay Perimeter Walls (Dark Corrugated Steel + Concrete Lower Dado)
      const wallDefs = [
        { w: W + 4, d: 0.25, x: W * 0.5, z: -2.0 },
        { w: W + 4, d: 0.25, x: W * 0.5, z: H + 2.0 },
        { w: 0.25, d: H + 4, x: -2.0, z: H * 0.5 },
        { w: 0.25, d: H + 4, x: W + 2.0, z: H * 0.5 }
      ];
      for (let i = 0; i < wallDefs.length; i++) {
        const wd = wallDefs[i];
        const upper = new THREE.Mesh(GEO.unitBox, MAT.wall);
        upper.scale.set(wd.w, wallH, wd.d);
        upper.position.set(wd.x, wallH * 0.5, wd.z);
        envGroup.add(upper);

        const dado = new THREE.Mesh(GEO.unitBox, MAT.dado);
        dado.scale.set(wd.w + 0.04, 1.35, wd.d + 0.04);
        dado.position.set(wd.x, 0.675, wd.z);
        envGroup.add(dado);
      }

      // East Wall Roll-Up Outbound Shipping Truck Dock Doors + Yellow/Black Safety Bollards
      const dockCount = H >= 18 ? 3 : 2;
      for (let d = 0; d < dockCount; d++) {
        const dz = ((d + 1) / (dockCount + 1)) * H;
        const door = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
        door.scale.set(0.18, 3.6, 3.0);
        door.position.set(W + 1.82, 1.8, dz);
        envGroup.add(door);

        const frameTop = new THREE.Mesh(GEO.unitBox, MAT.hazard);
        frameTop.scale.set(0.26, 0.28, 3.3);
        frameTop.position.set(W + 1.78, 3.74, dz);
        envGroup.add(frameTop);

        // Two steel safety bollards flanking the truck dock
        for (let s = -1; s <= 1; s += 2) {
          const bol = new THREE.Mesh(GEO.unitBox, MAT.hazard);
          bol.scale.set(0.18, 1.05, 0.18);
          bol.position.set(W + 1.35, 0.525, dz + s * 1.75);
          envGroup.add(bol);
        }
      }

      // Steel I-Beam Perimeter Columns + Architectural Cutaway Roof Trusses & High-Bay LEDs (hidden in Blueprint mode!)
      roofGroup = new THREE.Group();
      const colStep = 6;
      for (let x = 0; x <= W; x += colStep) {
        // North & South I-beam columns
        for (let side = 0; side < 2; side++) {
          const cz = side === 0 ? -1.75 : H + 1.75;
          const col = new THREE.Mesh(GEO.unitBox, MAT.truss);
          col.scale.set(0.32, wallH, 0.32);
          col.position.set(x, wallH * 0.5, cz);
          envGroup.add(col);
        }
        // Overhead roof truss beam spanning North-to-South (in roofGroup for clean overhead CAD cutaway)
        const beam = new THREE.Mesh(GEO.unitBox, MAT.truss);
        beam.scale.set(0.24, 0.34, H + 3.6);
        beam.position.set(x, wallH - 0.35, H * 0.5);
        roofGroup.add(beam);

        // Hanging High-Bay LED Industrial Light Fixtures
        const fixtureRows = H >= 18 ? 3 : 2;
        for (let r = 0; r < fixtureRows; r++) {
          const fz = ((r + 0.5) / fixtureRows) * H;
          const housing = new THREE.Mesh(GEO.unitBox, MAT.steelDark);
          housing.scale.set(0.55, 0.12, 1.8);
          housing.position.set(x, wallH - 0.65, fz);
          roofGroup.add(housing);

          const led = new THREE.Mesh(GEO.unitBox, MAT.ledFixture);
          led.scale.set(0.42, 0.05, 1.65);
          led.position.set(x, wallH - 0.72, fz);
          roofGroup.add(led);
        }
      }

      // Longitudinal Purlin Beams along roof
      for (let z = 3; z < H; z += 6) {
        const purlin = new THREE.Mesh(GEO.unitBox, MAT.truss);
        purlin.scale.set(W + 3.6, 0.16, 0.16);
        purlin.position.set(W * 0.5, wallH - 0.18, z);
        roofGroup.add(purlin);
      }

      // Giant Suspended Overhead Digital Andon Production Display Board (facing West toward FP spawn!)
      const boardY = 3.95;
      const boardFrame = new THREE.Mesh(GEO.unitBox, MAT.steelDark);
      boardFrame.scale.set(0.22, 1.38, 5.2);
      boardFrame.position.set(W * 0.76, boardY, H * 0.5);
      roofGroup.add(boardFrame);

      const boardFaceGeo = trackGeo(new THREE.PlaneGeometry(4.96, 1.18));
      const boardFaceW = new THREE.Mesh(boardFaceGeo, MAT.andonScreen);
      boardFaceW.rotation.y = -Math.PI / 2;
      boardFaceW.position.set(W * 0.76 - 0.12, boardY, H * 0.5);
      roofGroup.add(boardFaceW);

      const boardFaceE = new THREE.Mesh(boardFaceGeo, MAT.andonScreen);
      boardFaceE.rotation.y = Math.PI / 2;
      boardFaceE.position.set(W * 0.76 + 0.12, boardY, H * 0.5);
      roofGroup.add(boardFaceE);

      // Suspension cables from ceiling truss to Andon board
      for (let s = -1; s <= 1; s += 2) {
        const rod = new THREE.Mesh(GEO.unitBox, MAT.steelDark);
        rod.scale.set(0.05, 1.9, 0.05);
        rod.position.set(W * 0.76, boardY + 1.55, H * 0.5 + s * 2.1);
        roofGroup.add(rod);
      }

      roofGroup.visible = viewMode === "fp";
      envGroup.add(roofGroup);

      scene.add(envGroup);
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

      for (let x = 0; x <= W; x++) {
        pts.push(x, y, 0, x, y, H);
      }
      for (let z = 0; z <= H; z++) {
        pts.push(0, y, z, W, y, z);
      }

      const gridGeo = trackGeo(new THREE.BufferGeometry());
      gridGeo.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
      const gridMat = trackMat(new THREE.LineBasicMaterial({ color: 0x57bce8, transparent: true, opacity: 0.42 }));
      const gridLines = new THREE.LineSegments(gridGeo, gridMat);
      blueprintGroup.add(gridLines);

      // Accent 5-meter major CAD blueprint reference lines in warm amber
      const majorPts = [];
      for (let x = 0; x <= W; x += 5) majorPts.push(x, y + 0.005, 0, x, y + 0.005, H);
      for (let z = 0; z <= H; z += 5) majorPts.push(0, y + 0.005, z, W, y + 0.005, z);
      const majorGeo = trackGeo(new THREE.BufferGeometry());
      majorGeo.setAttribute("position", new THREE.Float32BufferAttribute(majorPts, 3));
      const majorMat = trackMat(new THREE.LineBasicMaterial({ color: 0xe6a23c, transparent: true, opacity: 0.65 }));
      blueprintGroup.add(new THREE.LineSegments(majorGeo, majorMat));

      blueprintGroup.visible = viewMode === "blueprint";
      scene.add(blueprintGroup);
    }

    // ===================== Ghost Placement Preview =====================
    function buildGhostPreview() {
      if (ghostGroup) scene.remove(ghostGroup);
      ghostGroup = new THREE.Group();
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

    // ===================== GPU-Instanced 5,000-Part Pipeline =====================
    function initPartInstancedPools() {
      partPools = [];
      const geos = [GEO.partStage0, GEO.partStage1, GEO.partStage2, GEO.partStage3];
      for (let s = 0; s < 4; s++) {
        const im = new THREE.InstancedMesh(geos[s], MAT.partVertexMat, FSIM.MAX_PARTS);
        im.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
        im.frustumCulled = false;
        im.count = 0;
        scene.add(im);
        partPools.push(im);
      }
    }

    // Zero-allocation tight loop writing exact world matrices directly into InstancedMesh Float32Arrays
    function syncInstancedParts() {
      const pool = factoryState.parts;
      const counts = [0, 0, 0, 0];
      const arrays = [
        partPools[0].instanceMatrix.array,
        partPools[1].instanceMatrix.array,
        partPools[2].instanceMatrix.array,
        partPools[3].instanceMatrix.array
      ];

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

        // Column-major 4x4 rotation-Y + translation matrix (scale = 1.0)
        arr[o]      = c;    arr[o + 1]  = 0; arr[o + 2]  = -sn; arr[o + 3]  = 0;
        arr[o + 4]  = 0;    arr[o + 5]  = 1; arr[o + 6]  = 0;   arr[o + 7]  = 0;
        arr[o + 8]  = sn;   arr[o + 9]  = 0; arr[o + 10] = c;   arr[o + 11] = 0;
        arr[o + 12] = pool.x[i];
        arr[o + 13] = pool.y[i];
        arr[o + 14] = pool.z[i];
        arr[o + 15] = 1;
      }

      for (let s = 0; s < 4; s++) {
        partPools[s].count = counts[s];
        partPools[s].instanceMatrix.needsUpdate = true;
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

    function buildMachine3D(m) {
      const g = new THREE.Group();
      g.position.set(m.x + 0.5, 0, m.z + 0.5);
      g.rotation.y = DIR_ROT_Y[m.dir];
      g.userData.machineId = m.id;

      const anim = {};
      let lightMesh = null;

      if (m.type === "billet_feeder") {
        // Heavy steel base + aluminum billet magazine + stroking pneumatic pusher
        const base = new THREE.Mesh(GEO.unitBox, MAT.steelDark);
        base.scale.set(0.92, 0.84, 0.88);
        base.position.y = 0.42;
        base.castShadow = true;
        g.add(base);

        const chute = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
        chute.scale.set(0.32, 0.14, 0.72);
        chute.position.set(0.36, 0.88, 0);
        g.add(chute);

        // Magazine cage holding stacked 6061-T6 billets
        const mag = new THREE.Mesh(GEO.unitBox, MAT.hazard);
        mag.scale.set(0.46, 0.78, 0.68);
        mag.position.set(-0.18, 1.22, 0);
        g.add(mag);

        for (let b = 0; b < 4; b++) {
          const bil = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
          bil.scale.set(0.36, 0.10, 0.54);
          bil.position.set(-0.18, 0.96 + b * 0.15, 0);
          g.add(bil);
        }

        const pusher = new THREE.Mesh(GEO.unitBox, MAT.robotOrange);
        pusher.scale.set(0.28, 0.14, 0.24);
        pusher.position.set(0.08, 0.94, 0);
        g.add(pusher);
        anim.pusher = pusher;

        lightMesh = addStackLight(g, -0.34, 1.56, -0.32);
      } else if (m.type === "cnc_mill") {
        // Haas-style enclosed CNC Machining Center with viewport glass, interior light, spinning spindle & HMI
        const plinth = new THREE.Mesh(GEO.unitBox, MAT.cncTrim);
        plinth.scale.set(0.96, 0.76, 0.94);
        plinth.position.y = 0.38;
        plinth.castShadow = true;
        g.add(plinth);

        const bodyBack = new THREE.Mesh(GEO.unitBox, MAT.cncBody);
        bodyBack.scale.set(0.94, 1.24, 0.44);
        bodyBack.position.set(0, 1.38, -0.24);
        bodyBack.castShadow = true;
        g.add(bodyBack);

        const roof = new THREE.Mesh(GEO.unitBox, MAT.cncTrim);
        roof.scale.set(0.96, 0.22, 0.94);
        roof.position.set(0, 1.98, 0);
        g.add(roof);

        // Safety orange racing stripe across top canopy
        const stripe = new THREE.Mesh(GEO.unitBox, MAT.robotOrange);
        stripe.scale.set(0.97, 0.07, 0.95);
        stripe.position.set(0, 1.88, 0);
        g.add(stripe);

        // Side pillars flanking polycarbonate viewport
        for (let sx = -1; sx <= 1; sx += 2) {
          const p = new THREE.Mesh(GEO.unitBox, MAT.cncBody);
          p.scale.set(0.16, 1.12, 0.48);
          p.position.set(sx * 0.39, 1.32, 0.22);
          g.add(p);
        }

        // Glowing cyan interior machining cavity + spinning vertical spindle
        const cavityGlow = new THREE.Mesh(GEO.unitBox, MAT.coolantGlow);
        cavityGlow.scale.set(0.56, 0.06, 0.36);
        cavityGlow.position.set(0, 1.80, 0.14);
        g.add(cavityGlow);

        const spindle = new THREE.Mesh(GEO.spindleCyl, MAT.steelLight);
        spindle.position.set(0, 1.38, 0.12);
        g.add(spindle);
        anim.spindle = spindle;

        const glass = new THREE.Mesh(GEO.unitBox, MAT.glassWindow);
        glass.scale.set(0.62, 0.96, 0.04);
        glass.position.set(0, 1.32, 0.44);
        g.add(glass);

        // Operator HMI console mounted on front-right edge
        const hmi = new THREE.Mesh(GEO.unitBox, MAT.hmi);
        hmi.scale.set(0.28, 0.22, 0.05);
        hmi.position.set(0.36, 1.34, 0.48);
        hmi.rotation.y = -0.25;
        g.add(hmi);

        // Tier 2/3 4-Axis / 5-Axis Pallet Changer Carousel Crown
        if (m.tier >= 2) {
          const crown = new THREE.Mesh(GEO.unitBox, m.tier >= 3 ? MAT.magRail : MAT.brass);
          crown.scale.set(0.76, 0.14, 0.74);
          crown.position.set(0, 2.16, 0);
          g.add(crown);
        }

        lightMesh = addStackLight(g, 0.36, 2.08, -0.34);
      } else if (m.type === "swiss_lathe") {
        // Dark gunmetal Swiss precision bar-fed CNC lathe
        const base = new THREE.Mesh(GEO.unitBox, MAT.cncTrim);
        base.scale.set(0.94, 0.86, 0.86);
        base.position.y = 0.43;
        base.castShadow = true;
        g.add(base);

        const hood = new THREE.Mesh(GEO.unitBox, MAT.steelDark);
        hood.scale.set(0.86, 0.88, 0.78);
        hood.position.set(0, 1.28, -0.04);
        g.add(hood);

        const win = new THREE.Mesh(GEO.unitBox, MAT.glassWindow);
        win.scale.set(0.56, 0.46, 0.04);
        win.position.set(0, 1.28, 0.36);
        g.add(win);

        // Spinning brass collet chuck inside window
        const chuck = new THREE.Mesh(GEO.spindleCyl, MAT.brass);
        chuck.rotation.z = Math.PI / 2;
        chuck.position.set(0, 1.18, 0.14);
        g.add(chuck);
        anim.spindle = chuck;

        // Top brass precision accent bar
        const accent = new THREE.Mesh(GEO.unitBox, MAT.brass);
        accent.scale.set(0.88, 0.06, 0.80);
        accent.position.set(0, 1.74, -0.04);
        g.add(accent);

        lightMesh = addStackLight(g, -0.32, 1.76, -0.3);
      } else if (m.type === "wash_anodize") {
        // Ultrasonic Stainless Wash & Type III Hard-Anodize Tank + Fume Hood
        const tank = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
        tank.scale.set(0.94, 0.84, 0.90);
        tank.position.y = 0.42;
        tank.castShadow = true;
        g.add(tank);

        // Glowing aqua-cyan ultrasonic anodize bath
        const bath = new THREE.Mesh(GEO.unitBox, MAT.coolantGlow);
        bath.scale.set(0.82, 0.08, 0.72);
        bath.position.y = 0.86;
        g.add(bath);

        // Stainless overhead exhaust hood on 4 corner struts
        for (let sx = -1; sx <= 1; sx += 2) {
          for (let sz = -1; sz <= 1; sz += 2) {
            const strut = new THREE.Mesh(GEO.unitBox, MAT.steelDark);
            strut.scale.set(0.06, 0.95, 0.06);
            strut.position.set(sx * 0.42, 1.32, sz * 0.40);
            g.add(strut);
          }
        }
        const canopy = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
        canopy.scale.set(0.92, 0.24, 0.88);
        canopy.position.set(0, 1.85, 0);
        g.add(canopy);

        const duct = new THREE.Mesh(GEO.poleCyl, MAT.steelDark);
        duct.scale.set(4.5, 1.4, 4.5);
        duct.position.set(0, 2.28, 0);
        g.add(duct);

        lightMesh = addStackLight(g, 0.36, 1.96, -0.34);
      } else if (m.type === "assembly_cell") {
        // 5-Tier Robotics Visual Evolution!
        const bed = new THREE.Mesh(GEO.unitBox, MAT.steelDark);
        bed.scale.set(0.96, 0.84, 0.94);
        bed.position.y = 0.42;
        bed.castShadow = true;
        g.add(bed);

        // Pass-through conveyor track on top of bed
        const track = new THREE.Mesh(GEO.unitBox, MAT.belt);
        track.scale.set(0.96, 0.05, 0.56);
        track.position.y = 0.86;
        g.add(track);

        // Safety perimeter floor border for automated cells (Tier 2+)
        if (m.tier >= 2) {
          const pad = new THREE.Mesh(GEO.unitBox, MAT.hazard);
          pad.scale.set(1.0, 0.02, 1.0);
          pad.position.y = 0.01;
          g.add(pad);
        }

        if (m.tier === 1) {
          // Tier 1: Manual Assembly Bench + Pneumatic Arbor Press + Task Lamp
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
          // Articulated 6-Axis Industrial Robot Arm (Tier 2 Cobot Blue/White, Tier 3/5 Industrial Orange!)
          const armMat = m.tier === 2 ? MAT.cobotWhite : MAT.robotOrange;
          const jointMat = m.tier === 2 ? MAT.cobotBlue : MAT.steelDark;

          function buildRobotArm(zOffset, mirror) {
            const ped = new THREE.Mesh(GEO.beaconCyl, jointMat);
            ped.scale.set(2.4, 2.2, 2.4);
            ped.position.set(0, 0.96, zOffset);
            g.add(ped);

            const waist = new THREE.Group();
            waist.position.set(0, 1.10, zOffset);
            g.add(waist);

            const turret = new THREE.Mesh(GEO.unitBox, armMat);
            turret.scale.set(0.22, 0.22, 0.22);
            turret.position.y = 0.10;
            waist.add(turret);

            const shoulder = new THREE.Group();
            shoulder.position.set(0, 0.18, 0);
            waist.add(shoulder);

            const lowerArm = new THREE.Mesh(GEO.unitBox, armMat);
            lowerArm.scale.set(0.12, 0.56, 0.14);
            lowerArm.position.y = 0.28;
            shoulder.add(lowerArm);

            const shoulderJoint = new THREE.Mesh(GEO.beaconCyl, jointMat);
            shoulderJoint.rotation.z = Math.PI / 2;
            shoulderJoint.scale.set(1.4, 1.6, 1.4);
            shoulder.add(shoulderJoint);

            const elbow = new THREE.Group();
            elbow.position.set(0, 0.54, 0);
            shoulder.add(elbow);

            const elbowJoint = new THREE.Mesh(GEO.beaconCyl, jointMat);
            elbowJoint.rotation.z = Math.PI / 2;
            elbowJoint.scale.set(1.2, 1.5, 1.2);
            elbow.add(elbowJoint);

            const foreArm = new THREE.Mesh(GEO.unitBox, armMat);
            foreArm.scale.set(0.10, 0.10, 0.46);
            foreArm.position.set(0, 0, (mirror ? -1 : 1) * 0.22);
            elbow.add(foreArm);

            // 3-Spindle Synchronized Nutrunner Wrist End-Effector
            const wrist = new THREE.Mesh(GEO.spindleCyl, MAT.steelLight);
            wrist.position.set(0, -0.10, (mirror ? -1 : 1) * 0.42);
            elbow.add(wrist);

            const flash = new THREE.Mesh(GEO.beaconCyl, trackMat(new THREE.MeshBasicMaterial({ color: 0x62ffba, transparent: true, opacity: 0.0 })));
            flash.scale.set(1.5, 0.7, 1.5);
            flash.position.set(0, -0.22, (mirror ? -1 : 1) * 0.42);
            elbow.add(flash);

            return { waist: waist, shoulder: shoulder, elbow: elbow, flash: flash, mirror: mirror };
          }

          anim.robots = [buildRobotArm(-0.34, false)];
          if (m.tier === 5) {
            // Tier 5 Lights-Out Vision Mega-Cell: Dual opposing 6-axis robots + Vision Ring Light + Glass Canopy!
            anim.robots.push(buildRobotArm(0.34, true));
            for (let sx = -1; sx <= 1; sx += 2) {
              for (let sz = -1; sz <= 1; sz += 2) {
                const post = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
                post.scale.set(0.06, 1.55, 0.06);
                post.position.set(sx * 0.45, 1.62, sz * 0.45);
                g.add(post);
              }
            }
            const crown = new THREE.Mesh(GEO.unitBox, MAT.cncTrim);
            crown.scale.set(0.96, 0.14, 0.96);
            crown.position.set(0, 2.40, 0);
            g.add(crown);

            const visionRing = new THREE.Mesh(GEO.unitBox, MAT.visionCyan);
            visionRing.scale.set(0.42, 0.06, 0.42);
            visionRing.position.set(0, 2.26, 0);
            g.add(visionRing);
            anim.visionRing = visionRing;

            lightMesh = addStackLight(g, 0.38, 2.46, -0.38);
          } else {
            // Corner safety posts for Tier 2/3
            for (let sx = -1; sx <= 1; sx += 2) {
              const post = new THREE.Mesh(GEO.unitBox, MAT.yellowLine);
              post.scale.set(0.05, 1.15, 0.05);
              post.position.set(sx * 0.45, 1.40, -0.45);
              g.add(post);
            }
            lightMesh = addStackLight(g, 0.38, 1.85, -0.38);
          }
        } else if (m.tier === 4) {
          // Tier 4: Dual-Gantry High-Speed Automated Cell!
          for (let sx = -1; sx <= 1; sx += 2) {
            for (let sz = -1; sz <= 1; sz += 2) {
              const leg = new THREE.Mesh(GEO.unitBox, MAT.cncTrim);
              leg.scale.set(0.10, 1.42, 0.10);
              leg.position.set(sx * 0.42, 1.52, sz * 0.42);
              g.add(leg);
            }
            const rail = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
            rail.scale.set(0.08, 0.10, 0.92);
            rail.position.set(sx * 0.42, 2.20, 0);
            g.add(rail);
          }

          const beamA = new THREE.Mesh(GEO.unitBox, MAT.robotOrange);
          beamA.scale.set(0.92, 0.12, 0.12);
          beamA.position.set(0, 2.12, -0.2);
          g.add(beamA);
          const headA = new THREE.Mesh(GEO.spindleCyl, MAT.steelLight);
          headA.scale.set(1.2, 2.4, 1.2);
          headA.position.set(0, -0.42, 0);
          beamA.add(headA);

          const beamB = new THREE.Mesh(GEO.unitBox, MAT.robotOrange);
          beamB.scale.set(0.92, 0.12, 0.12);
          beamB.position.set(0, 2.12, 0.2);
          g.add(beamB);
          const headB = new THREE.Mesh(GEO.spindleCyl, MAT.steelLight);
          headB.scale.set(1.2, 2.4, 1.2);
          headB.position.set(0, -0.42, 0);
          beamB.add(headB);

          anim.gantryA = beamA;
          anim.gantryB = beamB;
          lightMesh = addStackLight(g, 0.38, 2.24, -0.38);
        }
      } else if (m.type === "leak_tester") {
        // Automated 45 PSI Pressure-Decay Leak Test Chamber + Physical Side Quarantine Scrap Bin!
        const base = new THREE.Mesh(GEO.unitBox, MAT.steelDark);
        base.scale.set(0.92, 0.84, 0.88);
        base.position.y = 0.42;
        base.castShadow = true;
        g.add(base);

        // Pressurized stainless test arch
        const arch = new THREE.Mesh(GEO.unitBox, MAT.steelLight);
        arch.scale.set(0.68, 0.92, 0.68);
        arch.position.set(0, 1.32, 0);
        g.add(arch);

        const chamberGlass = new THREE.Mesh(GEO.unitBox, MAT.glassWindow);
        chamberGlass.scale.set(0.54, 0.56, 0.72);
        chamberGlass.position.set(0, 1.20, 0);
        g.add(chamberGlass);

        // Pneumatic seal ram clamping down
        const ram = new THREE.Mesh(GEO.spindleCyl, MAT.brass);
        ram.scale.set(1.5, 1.4, 1.5);
        ram.position.set(0, 1.42, 0);
        g.add(ram);
        anim.pressHead = ram;

        // Pressure gauge bezel
        const gauge = new THREE.Mesh(GEO.unitBox, MAT.hmi);
        gauge.scale.set(0.34, 0.22, 0.06);
        gauge.position.set(0, 1.66, 0.36);
        g.add(gauge);

        // Side Quarantine Scrap Bin mounted physically on right side (+Z)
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
        // Multi-tier inclined gravity-flow WIP buffer rack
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
        // Robotic Palletizer & Outbound Shipping Dock with stacked Euro-pallet cartons
        const base = new THREE.Mesh(GEO.unitBox, MAT.steelDark);
        base.scale.set(0.94, 0.24, 0.94);
        base.position.y = 0.12;
        g.add(base);

        // Wooden Euro-pallet
        const pallet = new THREE.Mesh(GEO.unitBox, MAT.woodPallet);
        pallet.scale.set(0.82, 0.12, 0.82);
        pallet.position.set(0.05, 0.30, 0);
        g.add(pallet);

        // Stacked ThermoLock-82 shipping cartons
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

        // Compact palletizing mast on left side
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

      // Invisible click-pick hitbox for reliable raycasting in FP & Blueprint modes
      const hitBox = new THREE.Mesh(GEO.unitBox, ghostMatValid);
      hitBox.visible = false;
      hitBox.scale.set(0.98, 1.8, 0.98);
      hitBox.position.y = 0.9;
      hitBox.userData.machineId = m.id;
      g.add(hitBox);

      return { group: g, hitBox: hitBox, type: m.type, tier: m.tier, lightMesh: lightMesh, anim: anim };
    }

    // Rebuild all machine meshes + batched InstancedMesh conveyors whenever layoutVersion changes
    function rebuildFactoryScene() {
      if (convInstFrame) { convInstFrame.dispose(); convInstFrame = null; }
      if (convInstBelt) { convInstBelt.dispose(); convInstBelt = null; }
      if (convInstMag) { convInstMag.dispose(); convInstMag = null; }
      if (convInstArrows) { convInstArrows.dispose(); convInstArrows = null; }
      if (machineGroup) {
        scene.remove(machineGroup);
      }
      machineGroup = new THREE.Group();
      machineVisuals.clear();
      machineHitTargets.length = 0;

      // Count conveyors for exact GPU-batched InstancedMesh sizing
      const conveyors = [];
      for (let i = 0; i < factoryState.machineIds.length; i++) {
        const m = factoryState.machines[factoryState.machineIds[i]];
        if (!m) continue;
        if (m.type === "conveyor") {
          conveyors.push(m);
        } else {
          const vis = buildMachine3D(m);
          machineGroup.add(vis.group);
          machineVisuals.set(m.id, vis);
          machineHitTargets.push(vis.hitBox);
        }
      }

      // Batched GPU InstancedMesh for ALL conveyors (renders 300+ conveyors in 4 draw calls!)
      const cCount = Math.max(1, conveyors.length);
      convInstFrame = new THREE.InstancedMesh(GEO.convFrame, MAT.steelDark, cCount);
      convInstBelt = new THREE.InstancedMesh(GEO.convBelt, MAT.belt, cCount);
      convInstMag = new THREE.InstancedMesh(GEO.convMag, MAT.magRail, cCount * 2);
      convInstArrows = new THREE.InstancedMesh(GEO.flowArrow, MAT.flowArrow, cCount);

      const dummy = new THREE.Object3D();
      let magIdx = 0;
      for (let i = 0; i < conveyors.length; i++) {
        const c = conveyors[i];
        const cx = c.x + 0.5;
        const cz = c.z + 0.5;
        const ry = DIR_ROT_Y[c.dir];

        // Frame
        dummy.position.set(cx, 0.78, cz);
        dummy.rotation.set(0, ry, 0);
        dummy.scale.set(1, 1, 1);
        dummy.updateMatrix();
        convInstFrame.setMatrixAt(i, dummy.matrix);

        // Moving belt surface
        dummy.position.set(cx, 0.87, cz);
        dummy.updateMatrix();
        convInstBelt.setMatrixAt(i, dummy.matrix);

        // CAD Blueprint flow arrow hovering slightly above conveyor
        dummy.position.set(cx, 1.18, cz);
        dummy.scale.set(1.15, 1, 1.15);
        dummy.updateMatrix();
        convInstArrows.setMatrixAt(i, dummy.matrix);
        dummy.scale.set(1, 1, 1);

        // Tier 2/3 Magnetic Accumulator glowing side induction strips
        if (c.tier >= 2) {
          const px = -FSIM.DZ[c.dir] * 0.42;
          const pz = FSIM.DX[c.dir] * 0.42;
          dummy.position.set(cx + px, 0.88, cz + pz);
          dummy.updateMatrix();
          convInstMag.setMatrixAt(magIdx++, dummy.matrix);
          dummy.position.set(cx - px, 0.88, cz - pz);
          dummy.updateMatrix();
          convInstMag.setMatrixAt(magIdx++, dummy.matrix);
        }
      }

      convInstFrame.count = conveyors.length;
      convInstBelt.count = conveyors.length;
      convInstMag.count = magIdx;
      convInstArrows.count = conveyors.length;
      convInstArrows.visible = viewMode === "blueprint";

      convInstFrame.instanceMatrix.needsUpdate = true;
      convInstBelt.instanceMatrix.needsUpdate = true;
      convInstMag.instanceMatrix.needsUpdate = true;
      convInstArrows.instanceMatrix.needsUpdate = true;

      machineGroup.add(convInstFrame);
      machineGroup.add(convInstBelt);
      machineGroup.add(convInstMag);
      machineGroup.add(convInstArrows);

      scene.add(machineGroup);
      builtLayoutVersion = factoryState.layoutVersion;
    }

    // ===================== Animate Robotics, Spindles, Stack-Lights & Andon Board =====================
    function animateMachines(dt, elapsed) {
      // Scroll conveyor belt texture smoothly
      if (beltTex) {
        beltTex.offset.y -= dt * (factoryState.surgeDensity ? 3.2 : 1.4);
      }

      machineVisuals.forEach(function (vis, id) {
        const m = factoryState.machines[id];
        if (!m) return;

        // 1. Live Andon Stack-Light beacon color (Green = Running, Amber = Starved, Red = Blocked)
        if (vis.lightMesh) {
          const targetMat = m.status === "blocked" ? MAT.lightRed : m.status === "starved" ? MAT.lightAmber : MAT.lightGreen;
          if (vis.lightMesh.material !== targetMat) vis.lightMesh.material = targetMat;
        }

        const running = m.status === "running";
        const ph = m.animPhase;
        const a = vis.anim;

        // 2. CNC & Swiss Lathe high-speed spindle rotation
        if (a.spindle && running) {
          a.spindle.rotation.y += dt * 18.0;
          a.spindle.rotation.x += dt * 8.0;
        }

        // 3. Billet Feeder pneumatic pusher stroke
        if (a.pusher) {
          a.pusher.position.x = 0.08 + (running ? Math.max(0, Math.sin(ph * 2.2)) * 0.22 : 0);
        }

        // 4. Manual Bench & Leak Tester vertical pneumatic press/seal ram
        if (a.pressHead) {
          a.pressHead.position.y = 1.44 - (running ? (Math.sin(ph * 3.0) * 0.5 + 0.5) * 0.28 : 0);
        }

        // 5. 6-Axis Articulated Robotic Arm Inverse-Kinematics Pick & Torque Arc!
        if (a.robots) {
          for (let r = 0; r < a.robots.length; r++) {
            const rb = a.robots[r];
            const phaseOffset = r * Math.PI;
            const s = running ? Math.sin(ph * 1.9 + phaseOffset) : 0;
            const c = running ? Math.cos(ph * 1.9 + phaseOffset) : 0;
            rb.waist.rotation.y = s * 0.52;
            rb.shoulder.rotation.x = (rb.mirror ? -1 : 1) * (0.28 + c * 0.34);
            rb.elbow.rotation.x = (rb.mirror ? 1 : -1) * (0.24 - c * 0.36);
            if (rb.flash) {
              rb.flash.material.opacity = m.torqueFlash > 0.05 ? m.torqueFlash * 0.92 : 0;
            }
          }
        }

        // 6. Tier 4 Dual-Gantry High-Speed Counter-Phase Linear Servo Heads
        if (a.gantryA && a.gantryB) {
          const swing = running ? Math.sin(ph * 3.4) * 0.22 : 0;
          a.gantryA.position.z = -0.20 + swing;
          a.gantryB.position.z = 0.20 - swing;
          a.gantryA.position.y = 2.08 + (running ? Math.cos(ph * 6.8) * 0.08 : 0);
          a.gantryB.position.y = 2.08 - (running ? Math.cos(ph * 6.8) * 0.08 : 0);
        }

        // 7. Tier 5 Machine-Vision Scanner Pulse
        if (a.visionRing) {
          a.visionRing.material.emissiveIntensity = 1.6 + Math.sin(elapsed * 7.0) * 0.6;
        }

        // 8. Palletizer arm sweep
        if (a.palletArm && running) {
          a.palletArm.position.y = 1.48 + Math.sin(ph * 2.0) * 0.22;
          a.palletArm.rotation.y = Math.cos(ph * 1.4) * 0.35;
        }
      });
    }

    function updateAndonBoard(tel) {
      if (!andonCtx) return;
      const g = andonCtx;
      const w = andonCanvas.width;
      const h = andonCanvas.height;

      g.fillStyle = "#080d13";
      g.fillRect(0, 0, w, h);
      g.strokeStyle = "#e6a23c";
      g.lineWidth = 6;
      g.strokeRect(8, 8, w - 16, h - 16);

      g.fillStyle = "#f7c774";
      g.font = "bold 25px monospace";
      g.fillText("EPIPHANY TIER-1 | " + tel.facilityName.toUpperCase() + " (" + tel.sqft.toUpperCase() + ")", 32, 52);

      // 4 Big LED Telemetry Columns
      const cols = [
        { lbl: "OUTPUT RATE", val: tel.unitsPerHour.toLocaleString() + " U/HR", col: "#38e094" },
        { lbl: "PLANT OEE", val: tel.oeePct.toFixed(1) + "%", col: tel.oeePct >= 75 ? "#38e094" : "#f7c774" },
        { lbl: "LIVE PARTS", val: tel.activeParts.toLocaleString(), col: "#57bce8" },
        { lbl: "BOTTLENECKS", val: tel.blockedCount > 0 ? (tel.blockedCount + " ALERT") : "CLEAR", col: tel.blockedCount > 0 ? "#ff5c52" : "#38e094" }
      ];
      for (let i = 0; i < cols.length; i++) {
        const x = 32 + i * 246;
        g.fillStyle = "#111923";
        g.fillRect(x, 76, 230, 148);
        g.strokeStyle = "rgba(186, 204, 224, 0.22)";
        g.lineWidth = 2;
        g.strokeRect(x, 76, 230, 148);

        g.fillStyle = "#8a99ab";
        g.font = "bold 20px monospace";
        g.fillText(cols[i].lbl, x + 16, 114);

        g.fillStyle = cols[i].col;
        g.font = "bold 40px monospace";
        g.fillText(cols[i].val, x + 16, 182);
      }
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
        ".fTopBar { position: fixed; top: 10px; left: 12px; right: 12px; display: flex; justify-content: space-between; align-items: center; gap: 6px; flex-wrap: nowrap; }",
        ".fCluster { display: flex; align-items: center; gap: 5px; flex-wrap: nowrap; pointer-events: auto; }",
        ".fSwitch { display: inline-flex; padding: 3px; border-radius: 10px; background: rgba(11, 16, 23, 0.92); border: 1px solid rgba(186, 204, 224, 0.18); backdrop-filter: blur(8px); }",
        ".fSwitch button { border: 0; background: transparent; color: var(--ink-soft); padding: 6px 9px; border-radius: 7px; font: 600 11px/1 var(--font-ui); white-space: nowrap; transition: background 0.15s ease, color 0.15s ease; }",
        ".fSwitch button.active { background: linear-gradient(180deg, #e9a944 0%, #bd7e1f 100%); color: #120d06; font-weight: 700; }",
        ".fKpi { display: inline-flex; align-items: center; gap: 5px; padding: 6px 8px; border-radius: 9px; background: rgba(12, 17, 24, 0.90); border: 1px solid rgba(186, 204, 224, 0.16); backdrop-filter: blur(8px); white-space: nowrap; }",
        ".fKpi .l { font: 600 9px/1 var(--font-mono); color: var(--ink-dim); text-transform: uppercase; letter-spacing: 0.06em; }",
        ".fKpi .v { font: 700 12px/1 var(--font-mono); color: var(--ink); font-variant-numeric: tabular-nums; }",
        ".fKpi.amber .v { color: var(--amber-hi); }",
        ".fKpi.emerald .v { color: var(--emerald); }",
        ".fKpi.cyan .v { color: var(--cyan); }",
        ".fBtn { display: inline-flex; align-items: center; gap: 5px; padding: 6px 9px; border-radius: 9px; border: 1px solid rgba(186, 204, 224, 0.20); background: rgba(14, 20, 28, 0.90); color: var(--ink); font: 600 11px/1 var(--font-ui); white-space: nowrap; backdrop-filter: blur(8px); transition: border-color 0.14s ease, background 0.14s ease; }",
        ".fBtn:hover { border-color: rgba(230, 162, 60, 0.55); background: rgba(24, 33, 45, 0.95); }",
        ".fBtn.active { border-color: rgba(247, 199, 116, 0.72); background: rgba(230, 162, 60, 0.22); color: var(--amber-hi); }",
        ".fBtn.surge { border-color: rgba(87, 188, 232, 0.55); background: rgba(24, 52, 74, 0.88); color: #bfeaff; }",
        ".fBtn.surge:hover { background: rgba(34, 72, 102, 0.94); }",
        /* Bottom Compact Build Palette */
        ".fPaletteWrap { position: fixed; left: 50%; bottom: 12px; transform: translateX(-50%); max-width: calc(100vw - 24px); display: flex; align-items: center; gap: 5px; padding: 6px 8px; border-radius: 12px; background: rgba(11, 16, 23, 0.92); border: 1px solid rgba(186, 204, 224, 0.18); backdrop-filter: blur(10px); overflow-x: auto; pointer-events: auto; box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45); }",
        ".fTileBtn { flex: 0 0 auto; display: flex; flex-direction: column; align-items: flex-start; gap: 2px; min-width: 78px; padding: 6px 8px; border-radius: 8px; border: 1px solid rgba(186, 204, 224, 0.14); background: rgba(18, 25, 34, 0.86); color: var(--ink); text-align: left; transition: border-color 0.12s ease, background 0.12s ease; }",
        ".fTileBtn:hover { border-color: rgba(230, 162, 60, 0.48); background: rgba(26, 36, 48, 0.94); }",
        ".fTileBtn.active { border-color: rgba(247, 199, 116, 0.82); background: rgba(230, 162, 60, 0.20); }",
        ".fTileBtn.danger.active { border-color: rgba(224, 90, 79, 0.85); background: rgba(224, 90, 79, 0.22); }",
        ".fTileBtn .tk { font: 700 9px/1 var(--font-mono); color: var(--amber); letter-spacing: 0.06em; }",
        ".fTileBtn .tn { font: 600 11px/1.1 var(--font-ui); color: var(--ink); white-space: nowrap; }",
        ".fTileBtn .tc { font: 600 10px/1 var(--font-mono); color: var(--ink-dim); }",
        /* Machine Inspector & 5-Tier Robotics Upgrade Card (ZERO border-left stripes!) */
        "#fInspector { position: fixed; top: 62px; right: 12px; width: min(352px, calc(100vw - 24px)); max-height: calc(100vh - 150px); overflow-y: auto; padding: 14px; border-radius: 12px; background: rgba(12, 17, 24, 0.94); border: 1px solid rgba(186, 204, 224, 0.22); backdrop-filter: blur(12px); box-shadow: 0 16px 40px rgba(0, 0, 0, 0.55); pointer-events: auto; }",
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
        ".fHint { position: fixed; left: 12px; bottom: 72px; padding: 5px 10px; border-radius: 8px; background: rgba(11, 16, 23, 0.80); border: 1px solid rgba(186, 204, 224, 0.14); font: 500 11px/1.2 var(--font-mono); color: var(--ink-soft); }",
        ".fCross { position: fixed; left: 50%; top: 50%; width: 10px; height: 10px; margin: -5px 0 0 -5px; border-radius: 50%; border: 1.5px solid rgba(247, 199, 116, 0.85); box-shadow: 0 0 8px rgba(0,0,0,0.7); pointer-events: none; }",
        "@media (max-width: 1120px), (max-height: 460px) {",
        "  .fTopBar { top: 6px; left: 6px; right: 6px; gap: 4px; flex-wrap: wrap; }",
        "  .fCluster { flex-wrap: wrap; }",
        "  .fKpi { padding: 4px 6px; } .fKpi .v { font-size: 11px; }",
        "  .fBtn { padding: 5px 7px; font-size: 11px; }",
        "  .fPaletteWrap { bottom: 6px; padding: 4px 6px; } .fTileBtn { min-width: 68px; padding: 4px 6px; }",
        "  .fHint { display: none; }",
        "  #fInspector { top: 46px; right: 6px; width: min(300px, calc(100vw - 12px)); max-height: calc(100vh - 110px); padding: 10px; }",
        "}"
      ].join("\n");
      document.head.appendChild(styleEl);
    }

    function buildFactoryHud() {
      injectFactoryStyles();
      hudRoot = document.createElement("div");
      hudRoot.id = "factoryHud";
      hudRoot.innerHTML = [
        '<div class="fTopBar">',
        '  <div class="fCluster">',
        '    <div class="fSwitch">',
        '      <button type="button" id="fGoGarage">Act 1 Garage</button>',
        '      <button type="button" id="fStayFactory" class="active">Act 3+ Factory Floor</button>',
        '    </div>',
        '    <div class="fKpi amber"><span class="l">Stage</span><span class="v" id="fKpiStage">2: Shop</span></div>',
        '    <div class="fKpi emerald"><span class="l">Cash</span><span class="v" id="fKpiCash">$2,400</span></div>',
        '    <div class="fKpi emerald"><span class="l">Units/Hr</span><span class="v" id="fKpiUph">0</span></div>',
        '    <div class="fKpi"><span class="l">OEE</span><span class="v" id="fKpiOee">0%</span></div>',
        '    <div class="fKpi cyan"><span class="l">Live Parts</span><span class="v" id="fKpiParts">0</span></div>',
        '    <div class="fKpi"><span class="l">FPS</span><span class="v" id="fKpiFps">60</span></div>',
        '  </div>',
        '  <div class="fCluster">',
        '    <button type="button" class="fBtn" id="fToggleBlueprint">B: Blueprint Layout</button>',
        '    <button type="button" class="fBtn surge" id="fPresetMega">2,500+ Mega-Line</button>',
        '    <button type="button" class="fBtn" id="fPresetStarter">Starter Lines</button>',
        '  </div>',
        '</div>',
        '<div class="fCross" id="fCrosshair"></div>',
        '<div class="fHint" id="fHintBar">WASD Walk | Drag Look | Click Machine or E to Inspect/Upgrade | B Overhead CAD Blueprint</div>',
        '<div id="fInspector" class="hidden"></div>',
        '<div class="fPaletteWrap" id="fPalette"></div>'
      ].join("");

      document.body.appendChild(hudRoot);
      renderBuildPalette();

      document.getElementById("fGoGarage").addEventListener("click", function () {
        onExitToGarage();
      });
      document.getElementById("fToggleBlueprint").addEventListener("click", function () {
        setViewMode(viewMode === "fp" ? "blueprint" : "fp");
      });
      document.getElementById("fPresetMega").addEventListener("click", function () {
        loadMegaLinePreset();
      });
      document.getElementById("fPresetStarter").addEventListener("click", function () {
        loadStarterPreset();
      });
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
          if (selectedTool !== "inspect" && viewMode === "fp") {
            setViewMode("blueprint");
          }
          playSfx("sfx_metal_pick");
          renderBuildPalette();
        });
      });
      const rotBtn = document.getElementById("fBtnRotate");
      if (rotBtn) {
        rotBtn.addEventListener("click", function () {
          rotateBuildOrSelected();
        });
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
      box.classList.remove("hidden");
      const def = FSIM.MACHINE_CATALOG[m.type];
      const spec = FSIM.getMachineSpec(m.type, m.tier);
      const statusLabel = m.status === "running" ? "RUNNING" : m.status === "starved" ? "STARVED" : "BLOCKED";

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
      const nextCost = spec.nextUpgradeCost || 0;
      const upgLabel = canUpgrade
        ? ("Upgrade to Tier " + (m.tier + 1) + (sandboxFree ? " (Sandbox)" : (" ($" + nextCost.toLocaleString() + ")")))
        : "Max Robotics Tier Reached";

      box.innerHTML = [
        '<div class="fInspHead">',
        '  <div>',
        '    <h3>' + def.name + '</h3>',
        '    <div class="fInspSub">Tile (' + m.x + ', ' + m.z + ') | Facing ' + FSIM.DIR_NAMES[m.dir] + ' | ' + spec.short + '</div>',
        '  </div>',
        '  <div style="display:flex;align-items:center;gap:6px;">',
        '    <span class="fBadge ' + m.status + '">' + statusLabel + '</span>',
        '    <button type="button" class="fBtn" id="fCloseInsp" style="padding:4px 8px;">X</button>',
        '  </div>',
        '</div>',
        '<div class="fStatGrid">',
        '  <div class="fStatBox"><span>OEE (A x P x Q)</span><b style="color:var(--emerald);">' + (m.oee * 100).toFixed(1) + '%</b></div>',
        '  <div class="fStatBox"><span>Throughput</span><b style="color:var(--amber-hi);">' + (spec.unitsPerHr || spec.ppm || 60) + (spec.ppm ? ' ppm' : ' u/hr') + '</b></div>',
        '  <div class="fStatBox"><span>Quality / FPY</span><b>' + (m.quality * 100).toFixed(2) + '%</b></div>',
        '  <div class="fStatBox"><span>Power Draw</span><b>' + spec.powerKw + ' kW</b></div>',
        '  <div class="fStatBox"><span>Processed</span><b>' + m.processedCount.toLocaleString() + '</b></div>',
        '  <div class="fStatBox"><span>Scrap / Queue</span><b>' + m.scrapCount + ' / ' + m.inputQueue.length + '</b></div>',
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
      if (selectedMachineId !== null) renderInspector();
    }

    // ===================== Camera & Tool Actions =====================
    function setViewMode(mode) {
      viewMode = mode === "blueprint" ? "blueprint" : "fp";
      if (blueprintGroup) blueprintGroup.visible = viewMode === "blueprint";
      if (roofGroup) roofGroup.visible = viewMode === "fp";
      if (convInstArrows) convInstArrows.visible = viewMode === "blueprint";
      const cross = document.getElementById("fCrosshair");
      if (cross) cross.classList.toggle("hidden", viewMode === "blueprint");
      const btn = document.getElementById("fToggleBlueprint");
      if (btn) {
        btn.classList.toggle("active", viewMode === "blueprint");
        btn.textContent = viewMode === "blueprint" ? "B: First-Person Floor" : "B: Blueprint Layout";
      }
      const hint = document.getElementById("fHintBar");
      if (hint) {
        hint.textContent = viewMode === "blueprint"
          ? "CAD Blueprint Mode: WASD Pan | Scroll Zoom | 1-9 Select Machine | R Rotate | LMB Place/Inspect | RMB or X Demolish | B First-Person"
          : "First-Person Factory Floor: WASD Walk | Drag Look | Click Machine or E to Inspect/Upgrade | B Overhead CAD Blueprint";
      }
      if (viewMode === "blueprint" && document.pointerLockElement) {
        try { document.exitPointerLock(); } catch (_) {}
      }
      if (viewMode === "blueprint") {
        bpTarget.set(factoryState.width * 0.5, 0, factoryState.height * 0.5);
        bpDist = Math.max(15.5, factoryState.width * 0.88);
      } else if (ghostGroup) {
        ghostGroup.visible = false;
      }
    }

    function rotateBuildOrSelected() {
      if (selectedMachineId !== null && selectedTool === "inspect") {
        const res = FSIM.rotateMachine(factoryState, selectedMachineId);
        if (res.ok) {
          playSfx("sfx_ratchet");
          rebuildFactoryScene();
          renderInspector();
        }
      } else {
        buildDir = (buildDir + 1) % 4;
        playSfx("sfx_metal_pick");
        renderBuildPalette();
      }
    }

    function upgradeSelectedMachine() {
      if (selectedMachineId === null) return { ok: false };
      const simS = getSimState();
      const res = FSIM.upgradeMachine(factoryState, selectedMachineId, {
        cash: simS ? simS.cash : 0,
        sandbox: sandboxFree
      });
      if (res.ok) {
        if (res.cashDelta) onSimStateDelta({ cashDelta: res.cashDelta });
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
      selectedMachineId = null;
      fpPos.set(3.2, 1.72, 6.2);
      fpYaw = -1.32;
      fpPitch = -0.11;
      bpTarget.set(factoryState.width * 0.5, 0, factoryState.height * 0.5);
      bpDist = 17.5;
      buildEnvironment();
      rebuildFactoryScene();
      syncInstancedParts();
      renderInspector();
      updateAndonBoard(FSIM.getTelemetry(factoryState));
      playSfx("sfx_metal_fit");
    }

    function loadMegaLinePreset() {
      factoryState = FSIM.createMegaLineFactory();
      selectedMachineId = null;
      fpPos.set(5.0, 2.6, 12.0);
      fpYaw = -1.48;
      fpPitch = -0.16;
      bpTarget.set(factoryState.width * 0.5, 0, factoryState.height * 0.5);
      bpDist = 30.0;
      buildEnvironment();
      rebuildFactoryScene();
      syncInstancedParts();
      renderInspector();
      updateAndonBoard(FSIM.getTelemetry(factoryState));
      playSfx("sfx_order_chime");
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
      // Fallback to grid tile lookup (also catches instanced conveyors!)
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
        if (!mounted) return;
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

        // Right-click in Blueprint mode demolishes tile directly!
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
          // First-Person click inspects aimed machine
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
        const k = e.key.toLowerCase();
        keys[k] = true;

        if (k === "b") {
          e.preventDefault();
          setViewMode(viewMode === "fp" ? "blueprint" : "fp");
          return;
        }
        if (k === "r") {
          rotateBuildOrSelected();
          return;
        }
        if (k === "x") {
          selectedTool = selectedTool === "demolish" ? "inspect" : "demolish";
          renderBuildPalette();
          return;
        }
        if (k === "escape") {
          if (selectedMachineId !== null) {
            selectedMachineId = null;
            renderInspector();
          } else if (selectedTool !== "inspect") {
            selectedTool = "inspect";
            renderBuildPalette();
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
          renderBuildPalette();
          return;
        }
        if (k >= "1" && k <= "9") {
          const idx = parseInt(k, 10) - 1;
          if (FSIM.MACHINE_ORDER[idx]) {
            selectedTool = FSIM.MACHINE_ORDER[idx];
            if (viewMode === "fp") setViewMode("blueprint");
            renderBuildPalette();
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
      });
    }

    // ===================== Mount & Zero-Leak Teardown =====================
    function mount(existingFactoryState) {
      if (mounted) return;
      mounted = true;

      scene = new THREE.Scene();
      scene.background = new THREE.Color("#0e141c");
      scene.fog = new THREE.FogExp2("#0e141c", 0.011);

      camera = new THREE.PerspectiveCamera(58, window.innerWidth / window.innerHeight, 0.08, 120);
      pmremTarget = buildFactoryPMREM();
      scene.environment = pmremTarget.texture;

      // Industrial high-bay lighting rig
      const hemi = new THREE.HemisphereLight(0xe4f0ff, 0x262d36, 1.45);
      scene.add(hemi);

      const dirKey = new THREE.DirectionalLight(0xfff4e2, 2.25);
      dirKey.position.set(16, 26, 14);
      dirKey.castShadow = true;
      dirKey.shadow.mapSize.set(1024, 1024);
      dirKey.shadow.camera.near = 2;
      dirKey.shadow.camera.far = 70;
      dirKey.shadow.camera.left = -26;
      dirKey.shadow.camera.right = 26;
      dirKey.shadow.camera.top = 26;
      dirKey.shadow.camera.bottom = -26;
      dirKey.shadow.bias = -0.0008;
      dirKeyLight = dirKey;
      scene.add(dirKey);

      const dirRim = new THREE.DirectionalLight(0x8bc2f5, 0.9);
      dirRim.position.set(-14, 14, -10);
      scene.add(dirRim);

      initSharedAssets();

      const simS = getSimState();
      if (existingFactoryState) {
        factoryState = existingFactoryState;
      } else if (!factoryState) {
        factoryState = FSIM.createStarterFactory(Math.max(2, (simS && simS.stage) || 2));
      } else if (simS && simS.stage > factoryState.stage) {
        FSIM.expandFactoryGrid(factoryState, simS.stage);
      }

      buildEnvironment();
      buildGhostPreview();
      initPartInstancedPools();
      rebuildFactoryScene();
      syncInstancedParts();
      buildFactoryHud();
      bindInputEvents();

      // Snap camera cleanly on mount
      camera.position.copy(fpPos);
      curLook.set(fpPos.x - Math.sin(fpYaw), fpPos.y + Math.sin(fpPitch), fpPos.z - Math.cos(fpYaw));
      camera.lookAt(curLook);
      setViewMode("fp");

      const tel = FSIM.getTelemetry(factoryState);
      updateAndonBoard(tel);
      updateHudTelemetry(tel);
    }

    function unmount() {
      if (!mounted) return;
      mounted = false;
      clearEvents();

      // Clear pressed keys
      Object.keys(keys).forEach(function (k) { keys[k] = false; });
      dragging = false;

      if (hudRoot && hudRoot.parentNode) hudRoot.parentNode.removeChild(hudRoot);
      hudRoot = null;
      if (styleEl && styleEl.parentNode) styleEl.parentNode.removeChild(styleEl);
      styleEl = null;

      // Guarantee +0 leaked WebGL geometries, textures, and materials!
      if (dirKeyLight && dirKeyLight.shadow && dirKeyLight.shadow.map) {
        dirKeyLight.shadow.map.dispose();
        dirKeyLight.shadow.map = null;
      }
      dirKeyLight = null;
      for (let i = 0; i < partPools.length; i++) {
        if (partPools[i] && partPools[i].dispose) partPools[i].dispose();
      }
      if (convInstFrame && convInstFrame.dispose) convInstFrame.dispose();
      if (convInstBelt && convInstBelt.dispose) convInstBelt.dispose();
      if (convInstMag && convInstMag.dispose) convInstMag.dispose();
      if (convInstArrows && convInstArrows.dispose) convInstArrows.dispose();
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

      partPools = [];
      convInstFrame = null;
      convInstBelt = null;
      convInstMag = null;
      convInstArrows = null;
      machineVisuals.clear();
      machineHitTargets.length = 0;
      envGroup = null;
      roofGroup = null;
      machineGroup = null;
      blueprintGroup = null;
      ghostGroup = null;
      beltTex = null;
      andonTex = null;
      andonCanvas = null;
      andonCtx = null;
      MAT = null;
      GEO = null;
      scene = null;
      camera = null;
      builtLayoutVersion = -1;
    }

    // ===================== Main Per-Frame Simulation & 60 FPS Render Tick =====================
    function tickAndRender(dt, elapsed) {
      if (!mounted || !scene || !camera) return;
      if (dt > 0) fpsAvg = fpsAvg * 0.90 + (1 / dt) * 0.10;

      // 1. Step deterministic factory flow sim
      const simS = getSimState();
      const stepRes = FSIM.stepFactory(factoryState, dt, simS);
      if (stepRes.shippedDelta > 0) {
        onSimStateDelta({
          finishedDelta: stepRes.shippedDelta,
          cashDelta: stepRes.revenueDelta
        });
      }

      if (builtLayoutVersion !== factoryState.layoutVersion) {
        rebuildFactoryScene();
      }

      // 2. Sync GPU-instanced moving parts (4 draw calls total for up to 5,000 parts!)
      syncInstancedParts();

      // 3. Animate 6-axis robot arms, CNC spindles, dual gantries, stack lights, belt scroll
      animateMachines(dt, elapsed);

      // 4. Camera locomotion (FP Walk or Smooth CAD Blueprint Isometric Pan/Zoom)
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
        tmpVec.set(fpPos.x, fpPos.y + Math.sin(headBob) * 0.02, fpPos.z);
        camera.position.lerp(tmpVec, Math.min(1, dt * 10));
        tmpLook.set(
          camera.position.x - Math.sin(fpYaw) * Math.cos(fpPitch),
          camera.position.y + Math.sin(fpPitch),
          camera.position.z - Math.cos(fpYaw) * Math.cos(fpPitch)
        );
        curLook.lerp(tmpLook, Math.min(1, dt * 14));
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
        camera.position.lerp(tmpVec, Math.min(1, dt * 7.5));
        curLook.lerp(bpTarget, Math.min(1, dt * 8.5));
        camera.lookAt(curLook);
      }

      // 5. Periodic HUD + Overhead Andon Board refresh (~3 Hz)
      if (elapsed - lastHudUpdate >= 0.28) {
        lastHudUpdate = elapsed;
        const tel = FSIM.getTelemetry(factoryState);
        updateHudTelemetry(tel);
        if (elapsed - lastAndonUpdate >= 0.55) {
          lastAndonUpdate = elapsed;
          updateAndonBoard(tel);
        }
      }

      renderer.render(scene, camera);
    }

    // ===================== Deterministic Verification & Inspection API =====================
    return {
      mount: mount,
      unmount: unmount,
      isMounted: function () { return mounted; },
      tickAndRender: tickAndRender,
      setViewMode: setViewMode,
      getViewMode: function () { return viewMode; },
      getFactoryState: function () { return factoryState; },
      getTelemetry: function () { return factoryState ? FSIM.getTelemetry(factoryState) : null; },
      getFps: function () { return Math.round(fpsAvg); },
      loadStarterPreset: loadStarterPreset,
      loadMegaLinePreset: loadMegaLinePreset,
      setCameraPose: function (pos, look) {
        if (!mounted) return;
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
      getDrawCalls: function () { return renderer.info.render.calls; },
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
