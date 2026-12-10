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
    carlos_m: { node: "worker_machinist", scale: 1.00 },
    marek_p:  { node: "worker_machinist", scale: 1.02 },
    devon_r:  { node: "worker_mechanic",  scale: 1.00 },
    jules_d:  { node: "worker_mechanic",  scale: 0.98 },
    hector_v: { node: "worker_carpenter", scale: 1.00 },
    elena_s:  { node: "worker_carpenter", scale: 0.95 },
    big_ray:  { node: "worker_packer",    scale: 1.04 },
    toby_k:   { node: "worker_packer",    scale: 0.94 }
  };

  // Curated sidewalk & tailgate hanging spots along the 6:30 AM Contractor Exit curb
  const CURB_SLOTS = [
    { x: -3.45, z: -3.45, rotY: 0.24 },
    { x: -1.35, z: -2.85, rotY: 0.08 },
    { x:  0.85, z: -3.05, rotY: -0.14 },
    { x:  2.75, z: -2.75, rotY: -0.28 },
    { x: -5.25, z: -2.45, rotY: 0.42 },
    { x:  5.45, z: -4.25, rotY: -0.48 },
    { x: -2.25, z: -4.65, rotY: 0.14 },
    { x:  2.20, z: -4.55, rotY: -0.18 }
  ];

  function findPivotByPrefix(rootObj, prefix) {
    let found = null;
    rootObj.traverse(function (o) {
      if (found || !o.name) return;
      if (o.name === prefix || o.name.indexOf(prefix + ".") === 0 || (o.name.indexOf(prefix) === 0 && /^\d+$/.test(o.name.slice(prefix.length)))) {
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
    let prevToneMapping = null;
    let prevToneMappingExposure = null;
    let prevOutputEncoding = null;
    let prevShadowAutoUpdate = null;

    // Owned WebGL resources for guaranteed +0/+0 leak teardown
    const ownedGeos = [];
    const ownedTexs = [];
    const ownedMats = [];
    const boundEvents = [];

    function trackGeo(g) { ownedGeos.push(g); return g; }
    function trackTex(t) { ownedTexs.push(t); return t; }
    function trackMat(m) { ownedMats.push(m); return m; }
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

    // ===================== Procedural Dawn PBR Textures =====================
    function makeAsphaltTextures() {
      const cCol = document.createElement("canvas");
      cCol.width = 512;
      cCol.height = 512;
      const ctx = cCol.getContext("2d");
      ctx.fillStyle = "#262a30";
      ctx.fillRect(0, 0, 512, 512);

      // Fine mineral aggregate speckle
      let seed = 918273;
      function rnd() {
        seed = (seed * 1664525 + 1013904223) >>> 0;
        return seed / 4294967296;
      }
      for (let i = 0; i < 16000; i++) {
        const x = rnd() * 512;
        const y = rnd() * 512;
        const v = Math.floor(24 + rnd() * 42);
        ctx.fillStyle = "rgb(" + v + "," + (v + 2) + "," + (v + 5) + ")";
        ctx.fillRect(x, y, 2, 2);
      }
      // Subtle weathered patches and tar crack seams
      for (let p = 0; p < 18; p++) {
        const px = rnd() * 512;
        const py = rnd() * 512;
        const r = 24 + rnd() * 68;
        const g = ctx.createRadialGradient(px, py, 2, px, py, r);
        g.addColorStop(0, "rgba(14,16,20,0.34)");
        g.addColorStop(1, "rgba(14,16,20,0)");
        ctx.fillStyle = g;
        ctx.beginPath();
        ctx.arc(px, py, r, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.strokeStyle = "rgba(12,13,16,0.68)";
      ctx.lineWidth = 2;
      for (let cr = 0; cr < 6; cr++) {
        ctx.beginPath();
        let cx = rnd() * 512;
        let cy = rnd() * 512;
        ctx.moveTo(cx, cy);
        for (let s = 0; s < 10; s++) {
          cx += (rnd() - 0.5) * 44;
          cy += 18 + rnd() * 34;
          ctx.lineTo(cx, cy);
        }
        ctx.stroke();
      }

      const tex = trackTex(new THREE.CanvasTexture(cCol));
      tex.encoding = THREE.sRGBEncoding;
      tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
      tex.repeat.set(9, 9);
      tex.anisotropy = 4;
      return tex;
    }

    function makeConcreteTexture() {
      const c = document.createElement("canvas");
      c.width = 512;
      c.height = 512;
      const ctx = c.getContext("2d");
      ctx.fillStyle = "#7a7d80";
      ctx.fillRect(0, 0, 512, 512);
      let s = 44123;
      function rnd() { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }
      for (let i = 0; i < 8000; i++) {
        const v = Math.floor(104 + rnd() * 34);
        ctx.fillStyle = "rgb(" + v + "," + v + "," + (v - 2) + ")";
        ctx.fillRect(rnd() * 512, rnd() * 512, 3, 2);
      }
      // Sidewalk expansion joints
      ctx.strokeStyle = "rgba(38,40,44,0.65)";
      ctx.lineWidth = 3;
      for (let gx = 0; gx <= 512; gx += 128) {
        ctx.beginPath();
        ctx.moveTo(gx, 0);
        ctx.lineTo(gx, 512);
        ctx.stroke();
      }
      ctx.beginPath();
      ctx.moveTo(0, 256);
      ctx.lineTo(512, 256);
      ctx.stroke();

      const tex = trackTex(new THREE.CanvasTexture(c));
      tex.encoding = THREE.sRGBEncoding;
      tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
      tex.repeat.set(8, 2);
      return tex;
    }

    function makeWarehouseSignTexture() {
      const c = document.createElement("canvas");
      c.width = 1024;
      c.height = 256;
      const ctx = c.getContext("2d");
      // Iconic Contractor Burnt-Orange Fascia Signboard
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
      tex.encoding = THREE.sRGBEncoding;
      tex.anisotropy = 4;
      return tex;
    }

    function makeLumberTexture() {
      const c = document.createElement("canvas");
      c.width = 256;
      c.height = 256;
      const ctx = c.getContext("2d");
      ctx.fillStyle = "#bfa073";
      ctx.fillRect(0, 0, 256, 256);
      // Stacked pine 2x4 courses
      for (let row = 0; row < 12; row++) {
        const y = row * 21.3;
        const shade = 165 + ((row * 19) % 32);
        ctx.fillStyle = "rgb(" + shade + "," + Math.floor(shade * 0.80) + "," + Math.floor(shade * 0.56) + ")";
        ctx.fillRect(0, y, 256, 19.5);
        ctx.fillStyle = "rgba(55,38,18,0.45)";
        ctx.fillRect(0, y + 19.5, 256, 1.8);
      }
      // Black steel banding straps
      ctx.fillStyle = "#1f2328";
      ctx.fillRect(46, 0, 8, 256);
      ctx.fillRect(202, 0, 8, 256);

      const tex = trackTex(new THREE.CanvasTexture(c));
      tex.encoding = THREE.sRGBEncoding;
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
      tex.encoding = THREE.sRGBEncoding;
      return tex;
    }

    // Dedicated 6:30 AM Golden-Dawn Detroit Sky PMREM (NaN-proof MeshBasicMaterial studio box, zero leaks!)
    function buildDawnPMREM() {
      const pmrem = new THREE.PMREMGenerator(renderer);
      pmrem.compileEquirectangularShader();
      const envScene = new THREE.Scene();
      envScene.background = new THREE.Color("#525f7a");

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
      addEnvPlane(28, 28, 0x5c82b8, 0, 10, 0, Math.PI / 2, 0);
      // Warm golden-amber eastern sunrise wall (+X) & sun core
      addEnvPlane(24, 12, 0xeb9846, 12, 3.0, 0, 0, -Math.PI / 2);
      addEnvPlane(8, 5, 0xffe2a3, 11.5, 3.2, -3, 0, -Math.PI / 2);
      // Soft rose/amber north-south dawn horizon fill
      addEnvPlane(24, 10, 0xb87654, 0, 2.8, -12, 0, 0);
      addEnvPlane(24, 10, 0x996d5c, 0, 2.8, 12, 0, Math.PI);
      // Cool twilight slate western bounce (-X)
      addEnvPlane(24, 12, 0x3b4d68, -12, 3.0, 0, 0, Math.PI / 2);
      // Weathered dark asphalt ground bounce
      addEnvPlane(28, 28, 0x262422, 0, -6, 0, -Math.PI / 2, 0);

      const rt = pmrem.fromScene(envScene, 0.03);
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
      env.add(new THREE.Mesh(skyGeo, skyMat));

      // Shared calibrated PBR materials
      const asphaltTex = makeAsphaltTextures();
      const concreteTex = makeConcreteTexture();
      const signTex = makeWarehouseSignTexture();
      const lumberTex = makeLumberTexture();
      const steamTex = makeSteamSpriteTexture();

      const asphaltMat = trackMat(new THREE.MeshStandardMaterial({ map: asphaltTex, roughness: 0.86, metalness: 0.04, envMapIntensity: 0.35 }));
      const concreteMat = trackMat(new THREE.MeshStandardMaterial({ map: concreteTex, roughness: 0.88, metalness: 0.02, envMapIntensity: 0.28 }));
      const paintYellow = trackMat(new THREE.MeshStandardMaterial({ color: 0xc99c34, roughness: 0.80, metalness: 0.02, envMapIntensity: 0.22 }));
      const depotOrange = trackMat(new THREE.MeshStandardMaterial({ color: 0xc94e18, roughness: 0.62, metalness: 0.12, envMapIntensity: 0.42 }));
      const wallGray = trackMat(new THREE.MeshStandardMaterial({ color: 0x62676d, roughness: 0.82, metalness: 0.10, envMapIntensity: 0.30 }));
      const wallTrim = trackMat(new THREE.MeshStandardMaterial({ color: 0x2c323a, roughness: 0.56, metalness: 0.42, envMapIntensity: 0.48 }));
      const rollupMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x9aa0a8, roughness: 0.52, metalness: 0.45, envMapIntensity: 0.52 }));
      const darkInterior = trackMat(new THREE.MeshStandardMaterial({ color: 0x2a2118, emissive: 0x5c3e1e, emissiveIntensity: 0.42, roughness: 0.90 }));
      const glassMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x2c3c4c, roughness: 0.16, metalness: 0.68, envMapIntensity: 1.15 }));
      const bollardYellow = trackMat(new THREE.MeshStandardMaterial({ color: 0xd9a126, roughness: 0.48, metalness: 0.18, envMapIntensity: 0.40 }));
      const lumberMat = trackMat(new THREE.MeshStandardMaterial({ map: lumberTex, roughness: 0.84, metalness: 0.02, envMapIntensity: 0.24 }));
      const palletMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x6b5236, roughness: 0.90, metalness: 0.02 }));
      const steelPoleMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x2f353d, roughness: 0.46, metalness: 0.72, envMapIntensity: 0.62 }));
      const sodiumGlowMat = trackMat(new THREE.MeshStandardMaterial({ color: 0xffd089, emissive: 0xffa63d, emissiveIntensity: 2.2, roughness: 0.22 }));
      const awningLampMat = trackMat(new THREE.MeshStandardMaterial({ color: 0xfff0d4, emissive: 0xffd699, emissiveIntensity: 1.6, roughness: 0.25 }));
      const signMat = trackMat(new THREE.MeshStandardMaterial({ map: signTex, roughness: 0.52, metalness: 0.08, envMapIntensity: 0.38 }));
      const cartOrange = trackMat(new THREE.MeshStandardMaterial({ color: 0xd65319, roughness: 0.50, metalness: 0.45, envMapIntensity: 0.45 }));
      const tireMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x17191c, roughness: 0.88, metalness: 0.04 }));
      const rimMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x9aa4af, roughness: 0.32, metalness: 0.84, envMapIntensity: 0.85 }));
      const truckNavy = trackMat(new THREE.MeshStandardMaterial({ color: 0x24364a, roughness: 0.44, metalness: 0.48, envMapIntensity: 0.75 }));
      const truckWhite = trackMat(new THREE.MeshStandardMaterial({ color: 0xbec3c7, roughness: 0.46, metalness: 0.32, envMapIntensity: 0.65 }));
      const chromeMat = trackMat(new THREE.MeshStandardMaterial({ color: 0xb8c0c8, roughness: 0.22, metalness: 0.92, envMapIntensity: 1.0 }));
      const headlightMat = trackMat(new THREE.MeshStandardMaterial({ color: 0xfff4d6, emissive: 0xffdf99, emissiveIntensity: 2.1, roughness: 0.2 }));
      const taillightMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x9a1e16, emissive: 0xd42b1c, emissiveIntensity: 1.2, roughness: 0.3 }));
      const cupMat = trackMat(new THREE.MeshStandardMaterial({ color: 0xdcd6cb, roughness: 0.78, metalness: 0.02 }));
      const lidMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x1d2024, roughness: 0.68, metalness: 0.04 }));
      const thermosMat = trackMat(new THREE.MeshStandardMaterial({ color: 0x264b3b, roughness: 0.42, metalness: 0.52 }));

      // 2. Weathered Asphalt Parking Lot Ground (56m x 44m)
      const ground = new THREE.Mesh(trackGeo(new THREE.PlaneGeometry(56, 44)), asphaltMat);
      ground.rotation.x = -Math.PI * 0.5;
      ground.position.set(0, 0, 4);
      ground.receiveShadow = true;
      env.add(ground);

      // Faded yellow parking-stall lines + contractor loading zone stripes
      const stripeGeo = trackGeo(new THREE.PlaneGeometry(0.13, 5.4));
      for (let i = -4; i <= 4; i++) {
        const line = new THREE.Mesh(stripeGeo, paintYellow);
        line.rotation.x = -Math.PI * 0.5;
        line.position.set(i * 3.2 - 1.6, 0.006, 3.2);
        env.add(line);
      }
      // Cross-walk / Pro loading zone stripe along curb
      const curbStripe = new THREE.Mesh(trackGeo(new THREE.PlaneGeometry(34, 0.16)), paintYellow);
      curbStripe.rotation.x = -Math.PI * 0.5;
      curbStripe.position.set(0, 0.007, -1.35);
      env.add(curbStripe);

      // Concrete Sidewalk Apron & Raised Curb along Warehouse Front
      const sidewalk = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(36, 0.15, 7.2)), concreteMat);
      sidewalk.position.set(0, 0.075, -6.1);
      sidewalk.receiveShadow = true;
      env.add(sidewalk);

      const yellowCurb = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(36, 0.155, 0.24)), paintYellow);
      yellowCurb.position.set(0, 0.078, -2.52);
      yellowCurb.receiveShadow = true;
      env.add(yellowCurb);

      // Concrete parking wheel stops
      const wheelStopGeo = trackGeo(new THREE.BoxGeometry(1.85, 0.12, 0.18));
      for (let ws = -3; ws <= 3; ws++) {
        if (ws === 0) continue;
        const stop = new THREE.Mesh(wheelStopGeo, concreteMat);
        stop.position.set(ws * 3.2, 0.06, 0.55);
        stop.castShadow = true;
        stop.receiveShadow = true;
        env.add(stop);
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

      // Protruding Contractor Canopy / Steel Awning + Underside Glowing Downlights
      const canopy = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(22.0, 0.32, 4.2)), wallTrim);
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
      const soffitGeo = trackGeo(new THREE.BoxGeometry(0.95, 0.06, 0.24));
      [-7.2, -2.4, 2.4, 7.2].forEach(function (lx) {
        const lamp = new THREE.Mesh(soffitGeo, awningLampMat);
        lamp.position.set(lx, 4.17, -7.2);
        env.add(lamp);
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

      // Yellow Safety Bollards flanking entrances
      const bolGeo = trackGeo(new THREE.CylinderGeometry(0.085, 0.085, 1.05, 10));
      [-8.7, -4.1, -2.5, 2.5, 4.1, 8.7].forEach(function (bx) {
        const b = new THREE.Mesh(bolGeo, bollardYellow);
        b.position.set(bx, 0.68, -5.65);
        b.castShadow = true;
        env.add(b);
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
      addLumberStack(-10.8, -7.05, 3, -0.03);
      addLumberStack(7.6, -7.25, 2, -0.05);
      addLumberStack(11.1, -7.15, 2, 0.02);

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
        // 4 caster wheels
        const whGeo = trackGeo(new THREE.CylinderGeometry(0.08, 0.08, 0.05, 12));
        [[-0.56, -0.26], [-0.56, 0.26], [0.56, -0.26], [0.56, 0.26]].forEach(function (wp) {
          const wh = new THREE.Mesh(whGeo, tireMat);
          wh.rotation.x = Math.PI * 0.5;
          wh.position.set(wp[0], 0.08, wp[1]);
          cart.add(wh);
        });
        env.add(cart);
      }
      addFlatbedCart(-3.55, -6.15, 0.18);
      addFlatbedCart(3.65, -6.05, -0.22);

      // 6. Two Weathered Contractor Pickup Trucks (Right truck has lowered tailgate + steaming coffee!)
      function addContractorPickup(px, pz, rotY, bodyMat, hasOpenTailgateWithCoffee) {
        const tr = new THREE.Group();
        tr.position.set(px, 0, pz);
        tr.rotation.y = rotY;

        // Lower chassis + hood + cab + cargo bed sides
        const chassis = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.04, 0.64, 5.25)), bodyMat);
        chassis.position.set(0, 0.84, 0);
        chassis.castShadow = true;
        chassis.receiveShadow = true;
        tr.add(chassis);

        // Cab greenhouse + tinted windshield & side glass
        const cab = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.94, 0.78, 1.88)), bodyMat);
        cab.position.set(0, 1.50, -0.35);
        cab.castShadow = true;
        tr.add(cab);

        const windshield = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.80, 0.60, 0.08)), glassMat);
        windshield.position.set(0, 1.50, -1.28);
        windshield.rotation.x = 0.24;
        tr.add(windshield);

        const sideGlass = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.98, 0.54, 1.44)), glassMat);
        sideGlass.position.set(0, 1.51, -0.32);
        tr.add(sideGlass);

        // Front chrome bumper, grille, glowing dawn headlights, rear taillights
        const fBump = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(2.08, 0.22, 0.18)), chromeMat);
        fBump.position.set(0, 0.54, -2.66);
        tr.add(fBump);
        const grille = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.32, 0.34, 0.08)), wallTrim);
        grille.position.set(0, 0.90, -2.63);
        tr.add(grille);
        [-0.78, 0.78].forEach(function (hx) {
          const hl = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.32, 0.18, 0.06)), headlightMat);
          hl.position.set(hx, 0.92, -2.64);
          tr.add(hl);
          const tl = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.16, 0.28, 0.06)), taillightMat);
          tl.position.set(hx * 1.15, 0.92, 2.63);
          tr.add(tl);
        });

        // Open truck bed recess + chrome toolbox + pine 2x4s sticking out
        const bedFloor = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.78, 0.12, 2.05)), wallTrim);
        bedFloor.position.set(0, 1.14, 1.55);
        tr.add(bedFloor);
        const toolbox = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.78, 0.38, 0.52)), chromeMat);
        toolbox.position.set(0, 1.32, 0.86);
        toolbox.castShadow = true;
        tr.add(toolbox);

        // 4 rugged tires & steel rims
        const tireGeo = trackGeo(new THREE.CylinderGeometry(0.41, 0.41, 0.28, 16));
        const hubGeo = trackGeo(new THREE.CylinderGeometry(0.22, 0.22, 0.30, 12));
        [[-1.00, -1.62], [1.00, -1.62], [-1.00, 1.58], [1.00, 1.58]].forEach(function (wp) {
          const ti = new THREE.Mesh(tireGeo, tireMat);
          ti.rotation.z = Math.PI * 0.5;
          ti.position.set(wp[0], 0.41, wp[1]);
          ti.castShadow = true;
          tr.add(ti);
          const hub = new THREE.Mesh(hubGeo, rimMat);
          hub.rotation.z = Math.PI * 0.5;
          hub.position.set(wp[0], 0.41, wp[1]);
          tr.add(hub);
        });

        // Contractor ladder rack on utility pickup
        if (!hasOpenTailgateWithCoffee) {
          const rackGeo = trackGeo(new THREE.CylinderGeometry(0.025, 0.025, 0.85, 8));
          [[-0.92, 0.62], [0.92, 0.62], [-0.92, 2.45], [0.92, 2.45]].forEach(function (rp) {
            const p = new THREE.Mesh(rackGeo, wallTrim);
            p.position.set(rp[0], 1.55, rp[1]);
            tr.add(p);
          });
          const longBar = trackGeo(new THREE.CylinderGeometry(0.025, 0.025, 2.2, 8));
          [-0.92, 0.92].forEach(function (rx) {
            const b = new THREE.Mesh(longBar, wallTrim);
            b.rotation.x = Math.PI * 0.5;
            b.position.set(rx, 1.98, 1.52);
            tr.add(b);
          });
          // Bundle of pine 2x4s resting on bed
          const load = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(0.55, 0.28, 2.65)), lumberMat);
          load.position.set(0.32, 1.38, 1.85);
          load.rotation.x = 0.08;
          tr.add(load);
        }

        // Lowered Tailgate + Steaming Dawn Coffee Cups & Thermos!
        if (hasOpenTailgateWithCoffee) {
          const gate = new THREE.Mesh(trackGeo(new THREE.BoxGeometry(1.88, 0.09, 0.64)), bodyMat);
          gate.position.set(0, 1.06, 2.94);
          gate.castShadow = true;
          tr.add(gate);

          // Steel Thermos + two 6:30 AM contractor coffee cups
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

            // Rising translucent steam wisps (tracked PlaneGeometry billboards -> +0 global Sprite geometry!)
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

        env.add(tr);
      }

      addContractorPickup(-7.8, 2.4, 0.34, truckWhite, false);
      addContractorPickup(6.3, 1.2, -2.55, truckNavy, true);

      // 7. Tall Sodium-Vapor Parking Lot Light Poles (glowing softly at 6:30 AM dawn)
      const poleGeo = trackGeo(new THREE.CylinderGeometry(0.09, 0.15, 7.6, 10));
      const baseGeo = trackGeo(new THREE.CylinderGeometry(0.32, 0.36, 0.72, 10));
      const coneGeo = trackGeo(new THREE.ConeGeometry(2.8, 6.8, 16, 1, true));
      const coneMat = trackMat(new THREE.MeshBasicMaterial({
        color: 0xffb357,
        transparent: true,
        opacity: 0.055,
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
        });
        const cone = new THREE.Mesh(coneGeo, coneMat);
        cone.position.set(0, 4.3, 0);
        g.add(cone);
        // Two warm sodium point lights on the front poles (calibrated for physicallyCorrectLights = true)
        if (idx < 2) {
          const pl = new THREE.PointLight(0xffb45c, 95, 22, 2.0);
          pl.position.set(0, 7.3, 0);
          g.add(pl);
        }
        env.add(g);
      });

      scene.add(env);
    }

    // ===================== Populate Real Blender Day-Laborers Along Curb =====================
    function clearCandidateActors() {
      if (candidateGroup && scene) {
        scene.remove(candidateGroup);
      }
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
      const badgeLayer = hudRoot ? hudRoot.querySelector("#dlBadgeLayer") : null;

      // Show up to 6 candidates standing naturally along the sidewalk curb
      const visibleList = pool.slice(0, Math.min(6, CURB_SLOTS.length));
      for (let i = 0; i < visibleList.length; i++) {
        const cand = visibleList[i];
        const slot = CURB_SLOTS[i];
        const arch = ARCHETYPE_BY_ID[cand.id] || { node: "worker_machinist", scale: 1.0 };

        const holder = new THREE.Group();
        holder.name = "cand_" + cand.id;
        holder.position.set(slot.x, 0.15, slot.z); // Standing on concrete sidewalk apron (y=0.15)
        holder.rotation.y = slot.rotY;

        let armL = null;
        let armR = null;
        let forearmL = null;
        let forearmR = null;
        let head = null;

        const glbSrc = crewGlb ? crewGlb.getObjectByName(arch.node) : null;
        if (glbSrc) {
          const clone = glbSrc.clone(true);
          clone.scale.setScalar(arch.scale);
          holder.add(clone);
          armL = findPivotByPrefix(clone, "arm_l");
          armR = findPivotByPrefix(clone, "arm_r");
          forearmL = findPivotByPrefix(clone, "forearm_l");
          forearmR = findPivotByPrefix(clone, "forearm_r");
          head = findPivotByPrefix(clone, "head");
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

        // Invisible generous raycast hitbox for effortless clicking/E interaction
        const hitBox = new THREE.Mesh(hitGeo, hitMat);
        hitBox.position.y = 0.94;
        hitBox.userData.candidateId = cand.id;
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
          armL: armL,
          armR: armR,
          forearmL: forearmL,
          forearmR: forearmR,
          head: head,
          basePos: new THREE.Vector3(slot.x, 0.15, slot.z),
          baseRotY: slot.rotY,
          phase: i * 1.37 + 0.4,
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
            '<span class="dlPill"><span class="amber">6:30 AM</span><span>Home Supply Depot Lot</span></span>' +
            '<span class="dlPill" id="dlCashCrewPill">Cash <span class="green">$0</span> | Crew <span class="amber">0/4</span></span>' +
          '</div>' +
          '<div class="dlBarGroup">' +
            '<button id="dlBtnRefresh" class="dlBtn" type="button">Refresh Lot</button>' +
            '<button id="dlBtnMute" class="dlBtn" type="button">' + (isMuted() ? "SFX Off" : "SFX On") + '</button>' +
            '<button id="dlBtnExit" class="dlBtn primary" type="button">Back to Garage</button>' +
          '</div>' +
        '</div>' +
        '<div id="dlBadgeLayer"></div>' +
        '<div id="dlCrosshair"></div>' +
        '<div id="dlPrompt" class="hidden"></div>' +
        '<div id="dlHintBar">WASD Walk | Drag or Click to Look | E / Click Worker to Negotiate | Esc Close</div>' +
        '<div id="dlNegCard" class="hidden"></div>';
      document.body.appendChild(hudRoot);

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

    function updateTopPill() {
      if (!hudRoot) return;
      const s = ACT2.ensureAct2State(getSimState());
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
      renderNegCard();
    }

    function closeCandidateCard() {
      activeCandidateId = null;
      camFocusTarget = null;
      lotNotice = null;
      renderNegCard();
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
            '<div style="font:700 10px/1 var(--font-mono,monospace);color:#e6a23c;letter-spacing:0.12em;text-transform:uppercase;">6:30 AM Curbside Negotiation</div>' +
            '<h3 style="margin:4px 0 0;font-size:19px;font-weight:700;color:#f2f5f9;">' + esc(cand.name) + '</h3>' +
            '<div style="font-size:12px;color:#9fb0c2;margin-top:2px;">' + esc(cand.archetype) + '</div>' +
          '</div>' +
          '<button id="dlCloseCardBtn" class="dlBtn" type="button" style="padding:5px 10px;font-size:11px;">Step Back</button>' +
        '</div>' +
        '<div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">' +
          statusText +
          (prefStation ? '<span class="dlPill" style="border-color:rgba(186,204,224,0.22);">Best: ' + esc(prefStation.shortName) + '</span>' : '') +
        '</div>' +
        (lotNotice ? '<div class="dlNoticeBox ' + esc(lotNotice.tone || "") + '">' + esc(lotNotice.text) + '</div>' : '') +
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
        '<div class="dlQuoteBox">&ldquo;' + esc(cand.lastQuote) + '&rdquo;<div style="margin-top:5px;font-size:11px;color:#93a4b7;">' + esc(cand.bio) + '</div></div>' +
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
        });
      }
    }

    // ===================== Raycast & Input Handling =====================
    function raycastCandidate(ndcX, ndcY) {
      if (!raycaster || !camera || candidateActors.length === 0) return null;
      raycaster.setFromCamera(new THREE.Vector2(ndcX, ndcY), camera);
      const boxes = [];
      for (let i = 0; i < candidateActors.length; i++) {
        if (!candidateActors[i].walkingOff || candidateActors[i].walkProgress < 0.85) {
          boxes.push(candidateActors[i].hitBox);
        }
      }
      const hits = raycaster.intersectObjects(boxes, false);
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
      });
    }

    // ===================== Mount & Guaranteed +0 Leak Teardown =====================
    function mount() {
      if (mounted) return;
      mounted = true;

      // Save host EffectComposer renderer state and enable ACESFilmic + sRGB for direct outdoor dawn PBR
      prevToneMapping = renderer.toneMapping;
      prevToneMappingExposure = renderer.toneMappingExposure;
      prevOutputEncoding = renderer.outputEncoding;
      prevShadowAutoUpdate = renderer.shadowMap.autoUpdate;
      renderer.setRenderTarget(null);
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.12;
      renderer.outputEncoding = THREE.sRGBEncoding;
      renderer.shadowMap.autoUpdate = true;
      renderer.shadowMap.needsUpdate = true;

      scene = new THREE.Scene();
      scene.background = new THREE.Color("#3a4052");
      scene.fog = new THREE.FogExp2("#69544e", 0.0115);

      camera = new THREE.PerspectiveCamera(58, window.innerWidth / window.innerHeight, 0.08, 160);
      pmremTarget = buildDawnPMREM();
      scene.environment = pmremTarget.texture;

      // 6:30 AM Detroit Dawn Lighting Rig:
      // Low golden-amber eastern sunrise grazing diagonally across the parking lot onto the facade & workers!
      const hemi = new THREE.HemisphereLight(0xa4c6ee, 0x5c4632, 1.55);
      scene.add(hemi);

      const dirSun = new THREE.DirectionalLight(0xffbe74, 3.65);
      dirSun.position.set(22, 11.5, 16);
      dirSun.castShadow = true;
      dirSun.shadow.mapSize.set(2048, 2048);
      dirSun.shadow.camera.near = 2;
      dirSun.shadow.camera.far = 68;
      dirSun.shadow.camera.left = -22;
      dirSun.shadow.camera.right = 22;
      dirSun.shadow.camera.top = 18;
      dirSun.shadow.camera.bottom = -18;
      dirSun.shadow.bias = -0.0006;
      dirSunLight = dirSun;
      scene.add(dirSun);

      // Cool Detroit dawn sky rim fill from the west so shadows stay rich & readable
      const dirRim = new THREE.DirectionalLight(0x88b4e8, 1.15);
      dirRim.position.set(-18, 13, 12);
      scene.add(dirRim);

      // Warm contractor awning downlight bounce illuminating worker faces cleanly under the canopy
      const awningFill = new THREE.PointLight(0xffe0b2, 48, 18, 2.0);
      awningFill.position.set(0.0, 3.9, -4.4);
      scene.add(awningFill);

      fpPos = new THREE.Vector3(0.0, 1.66, 6.2);
      fpYaw = 0.02;
      fpPitch = -0.04;
      camFocusTarget = null;
      activeCandidateId = null;
      lotNotice = null;
      steamSprites = [];
      raycaster = new THREE.Raycaster();
      tmpVec3 = new THREE.Vector3();

      // Ensure Act 2 daily pool is initialized
      const raw = getSimState();
      if (raw && ACT2) {
        const res = ACT2.depotPool(ACT2.ensureAct2State(raw));
        if (res.ok) setSimState(res.state);
      }

      injectHud();
      buildEnvironment();
      buildCandidates();
      bindInputEvents();

      camera.position.copy(fpPos);
      camera.lookAt(0.0, 1.48, -3.5);
    }

    function unmount() {
      if (!mounted) return;
      mounted = false;
      clearEvents();
      Object.keys(keys).forEach(function (k) { keys[k] = false; });
      dragging = false;
      activeCandidateId = null;
      camFocusTarget = null;

      clearCandidateActors();
      steamSprites = [];

      if (hudRoot && hudRoot.parentNode) hudRoot.parentNode.removeChild(hudRoot);
      hudRoot = null;
      if (styleEl && styleEl.parentNode) styleEl.parentNode.removeChild(styleEl);
      styleEl = null;

      // Dispose EVERY owned WebGL resource for exact +0/+0 leak delta!
      if (dirSunLight && dirSunLight.shadow && dirSunLight.shadow.map) {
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
      if (prevToneMapping !== null) renderer.toneMapping = prevToneMapping;
      if (prevToneMappingExposure !== null) renderer.toneMappingExposure = prevToneMappingExposure;
      if (prevOutputEncoding !== null) renderer.outputEncoding = prevOutputEncoding;
      if (prevShadowAutoUpdate !== null) renderer.shadowMap.autoUpdate = prevShadowAutoUpdate;
      renderer.shadowMap.needsUpdate = true;
    }

    // ===================== Per-Frame Walk, Animation & Render Tick =====================
    function tickAndRender(dt, elapsed) {
      if (!mounted || !scene || !camera) return;
      if (dt > 0) fpsAvg = fpsAvg * 0.90 + (1 / dt) * 0.10;

      // 1. First-person movement or smooth face-to-face negotiation framing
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
        const bobY = Math.sin(headBob) * 0.022;
        camera.position.set(fpPos.x, 1.66 + bobY, fpPos.z);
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

      // 3. Animate standing day-laborer idle motion, face tracking, nods, walk-offs & floating badges
      const halfW = window.innerWidth * 0.5;
      const halfH = window.innerHeight * 0.5;
      for (let i = 0; i < candidateActors.length; i++) {
        const a = candidateActors[i];
        const t = elapsed * 1.8 + a.phase;

        if (a.walkingOff) {
          a.walkProgress = Math.min(1.0, a.walkProgress + dt * 0.18);
          a.root.position.x = a.basePos.x + a.walkProgress * 12.5;
          a.root.rotation.y = Math.PI * 0.5;
          if (a.armL) a.armL.rotation.x = Math.sin(elapsed * 6.5) * 0.32;
          if (a.armR) a.armR.rotation.x = -Math.sin(elapsed * 6.5) * 0.32;
        } else {
          // Turn gently toward player when within 4.5m or talking
          const dx = camera.position.x - a.root.position.x;
          const dz = camera.position.z - a.root.position.z;
          const dist = Math.hypot(dx, dz);
          const targetRot = (dist < 4.8 || activeCandidateId === a.id) ? Math.atan2(dx, dz) : a.baseRotY;
          let diff = targetRot - a.root.rotation.y;
          while (diff > Math.PI) diff -= Math.PI * 2;
          while (diff < -Math.PI) diff += Math.PI * 2;
          a.root.rotation.y += diff * Math.min(1, dt * 3.5);

          // Natural idle posture & talking gestures
          const talking = activeCandidateId === a.id;
          if (a.armL) a.armL.rotation.x = (talking ? -0.26 : -0.06) + Math.sin(t) * (talking ? 0.12 : 0.04);
          if (a.armR) a.armR.rotation.x = (talking ? -0.32 : -0.10) + Math.cos(t * 1.1) * (talking ? 0.14 : 0.05);
          if (a.forearmL) a.forearmL.rotation.x = talking ? -0.32 + Math.sin(t * 1.3) * 0.10 : -0.10;
          if (a.forearmR) a.forearmR.rotation.x = talking ? -0.36 + Math.cos(t * 1.2) * 0.10 : -0.14;
          if (a.head) {
            let nod = 0;
            if (a.nodTimer > 0) {
              a.nodTimer = Math.max(0, a.nodTimer - dt);
              nod = Math.sin(a.nodTimer * 12.0) * 0.18;
            }
            a.head.rotation.x = nod + Math.sin(t * 0.65) * 0.03;
            a.head.rotation.y = Math.sin(t * 0.45) * 0.08;
          }
        }

        // Project floating badge above worker head
        if (a.badgeEl) {
          if (activeCandidateId || a.walkProgress > 0.72) {
            a.badgeEl.style.display = "none";
          } else {
            tmpVec3.set(a.root.position.x, a.root.position.y + 1.98, a.root.position.z);
            tmpVec3.project(camera);
            if (tmpVec3.z < 1.0 && tmpVec3.x > -1.05 && tmpVec3.x < 1.05 && tmpVec3.y > -1.05 && tmpVec3.y < 1.05) {
              a.badgeEl.style.display = "inline-flex";
              a.badgeEl.style.left = Math.round(tmpVec3.x * halfW + halfW) + "px";
              a.badgeEl.style.top = Math.round(-tmpVec3.y * halfH + halfH) + "px";
            } else {
              a.badgeEl.style.display = "none";
            }
          }
        }
      }

      // 4. Update crosshair & interaction prompt when walking freely
      if (hudRoot && !activeCandidateId) {
        const hitId = raycastCandidate(0, 0);
        const cross = hudRoot.querySelector("#dlCrosshair");
        const prompt = hudRoot.querySelector("#dlPrompt");
        if (hitId) {
          const s = ACT2.ensureAct2State(getSimState());
          const c = s.act2.dailyPool.find(function (p) { return p.id === hitId; });
          if (cross) cross.classList.add("hot");
          if (prompt && c) {
            prompt.textContent = "[E] or Click | Talk to " + c.name + " ($" + (c.counterRate || c.askRate) + "/hr)";
            prompt.classList.remove("hidden");
          }
        } else {
          if (cross) cross.classList.remove("hot");
          if (prompt) prompt.classList.add("hidden");
        }
      } else if (hudRoot) {
        const prompt = hudRoot.querySelector("#dlPrompt");
        if (prompt) prompt.classList.add("hidden");
      }

      renderer.render(scene, camera);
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
      getCandidateIds: function () { return candidateActors.map(function (a) { return a.id; }); },
      getStats: function () {
        return {
          mounted: mounted,
          fps: Math.round(fpsAvg),
          candidatesVisible: candidateActors.length,
          activeCandidateId: activeCandidateId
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
