/* Epiphany: Photorealistic 3D Interactive Satellite Earth Globe (Three.js r128)
 * Renders inside Global Plants tab with NASA Blue Marble albedo, topographic normal relief,
 * ocean specular sun-glint, twilight Black Marble city lights, drifting clouds, Rayleigh
 * atmospheric Fresnel limb glow, 3D plant/OEM beacons, and elevated great-circle supply arcs.
 * Deterministic, browser (window.EPIPHANY_GLOBE_MAP_3D) + Node CommonJS UMD.
 */
(function (root, factory) {
  const api = factory(root);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  root.EPIPHANY_GLOBE_MAP_3D = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (root) {
  "use strict";

  const DEG2RAD = Math.PI / 180;
  const RAD2DEG = 180 / Math.PI;
  const EARTH_RADIUS = 1.0;

  const TEXTURE_PATHS = {
    albedo: "assets/earth_albedo.webp",
    normal: "assets/earth_normal.webp",
    roughNight: "assets/earth_rough_night.webp",
    clouds: "assets/earth_clouds.webp"
  };

  // Accurate real-world lat/lon coordinates for Detroit HQ + 3 Global Satellite Plants
  const PLANT_GEO_COORDS = {
    detroit_hq: {
      id: "detroit_hq",
      lat: 42.33,
      lon: -83.05,
      camLat: 39.0,
      camLon: -80.0,
      camDist: 3.06,
      accent: "#38c98a",
      shortName: "Detroit HQ"
    },
    stuttgart_annex: {
      id: "stuttgart_annex",
      lat: 48.78,
      lon: 9.18,
      camLat: 45.5,
      camLon: 9.5,
      camDist: 3.02,
      accent: "#f7c774",
      shortName: "Stuttgart Annex"
    },
    aichi_lean: {
      id: "aichi_lean",
      lat: 35.18,
      lon: 136.91,
      camLat: 33.0,
      camLon: 133.5,
      camDist: 3.04,
      accent: "#57bce8",
      shortName: "Aichi Lean Plant"
    },
    monterrey_giga: {
      id: "monterrey_giga",
      lat: 25.69,
      lon: -100.32,
      camLat: 27.5,
      camLon: -98.5,
      camDist: 3.04,
      accent: "#38d8ff",
      shortName: "Monterrey Gigaplant"
    }
  };

  // Accurate real-world lat/lon coordinates for all 4 Tier-1 OEM Customer Hubs
  const OEM_GEO_COORDS = {
    meridian: {
      id: "meridian",
      lat: 42.62,
      lon: -81.85,
      shortName: "Meridian",
      city: "Detroit, MI",
      accent: "#38c98a",
      primaryPlantId: "detroit_hq"
    },
    bavaria: {
      id: "bavaria",
      lat: 48.14,
      lon: 11.58,
      shortName: "Bavaria",
      city: "Munich, Germany",
      accent: "#f7c774",
      primaryPlantId: "stuttgart_annex"
    },
    kuroda: {
      id: "kuroda",
      lat: 34.96,
      lon: 137.48,
      shortName: "Kuroda",
      city: "Nagoya, Japan",
      accent: "#57bce8",
      primaryPlantId: "aichi_lean"
    },
    apex_volt: {
      id: "apex_volt",
      lat: 30.27,
      lon: -97.74,
      shortName: "Apex Volt",
      city: "Austin, TX",
      accent: "#38d8ff",
      primaryPlantId: "monterrey_giga"
    }
  };

  // Default transatlantic orbital overview framing North America, Monterrey, Atlantic, and Europe simultaneously
  const OVERVIEW_VIEW = {
    lat: 35.5,
    lon: -44.0,
    dist: 3.30
  };

  /**
   * Convert geographic (latDeg, lonDeg) to Three.js SphereGeometry 3D Cartesian coordinates.
   * Matches SphereGeometry UV mapping: u = (lon + 180) / 360, v = (lat + 90) / 180.
   */
  function latLonToVec3(latDeg, lonDeg, radius) {
    const r = typeof radius === "number" ? radius : EARTH_RADIUS;
    const lat = Number(latDeg) * DEG2RAD;
    const lon = Number(lonDeg) * DEG2RAD;
    const cosLat = Math.cos(lat);
    return {
      x: r * cosLat * Math.cos(lon),
      y: r * Math.sin(lat),
      z: -r * cosLat * Math.sin(lon)
    };
  }

  /**
   * Shortest angular delta between two longitudes in degrees, in [-180, 180].
   */
  function shortestLonDelta(fromDeg, toDeg) {
    let d = ((toDeg - fromDeg + 540) % 360) - 180;
    if (d < -180) d += 360;
    return d;
  }

  /**
   * Build elevated 3D great-circle orbital supply arc points between two lat/lon endpoints.
   */
  function buildGreatCircleArcPoints(fromLat, fromLon, toLat, toLon, segments, maxAltitude) {
    const segs = Math.max(8, Math.round(segments || 44));
    const a = latLonToVec3(fromLat, fromLon, 1.0);
    const b = latLonToVec3(toLat, toLon, 1.0);
    let dot = a.x * b.x + a.y * b.y + a.z * b.z;
    if (dot > 1) dot = 1;
    if (dot < -1) dot = -1;
    const omega = Math.acos(dot);
    const sinOmega = Math.sin(omega);
    const peakAlt = typeof maxAltitude === "number"
      ? maxAltitude
      : Math.min(0.28, Math.max(0.055, omega * 0.175));

    const pts = [];
    for (let i = 0; i <= segs; i++) {
      const t = i / segs;
      let x, y, z;
      if (sinOmega < 1e-4) {
        x = a.x + (b.x - a.x) * t;
        y = a.y + (b.y - a.y) * t;
        z = a.z + (b.z - a.z) * t;
      } else {
        const wA = Math.sin((1 - t) * omega) / sinOmega;
        const wB = Math.sin(t * omega) / sinOmega;
        x = a.x * wA + b.x * wB;
        y = a.y * wA + b.y * wB;
        z = a.z * wA + b.z * wB;
      }
      const len = Math.sqrt(x * x + y * y + z * z) || 1;
      const lift = EARTH_RADIUS + 0.006 + peakAlt * Math.sin(Math.PI * t);
      pts.push({
        x: (x / len) * lift,
        y: (y / len) * lift,
        z: (z / len) * lift
      });
    }
    return pts;
  }

  // GLSL shaders for hyper-realistic PBR Earth, drifting clouds, Rayleigh atmosphere, and starfield
  const EARTH_VERT = [
    "varying vec2 vUv;",
    "varying vec3 vWorldPos;",
    "varying vec3 vWorldNormal;",
    "varying vec3 vLocalPos;",
    "void main() {",
    "  vUv = uv;",
    "  vLocalPos = position;",
    "  vec4 wp = modelMatrix * vec4(position, 1.0);",
    "  vWorldPos = wp.xyz;",
    "  vWorldNormal = normalize(mat3(modelMatrix) * normal);",
    "  gl_Position = projectionMatrix * viewMatrix * wp;",
    "}"
  ].join("\n");

  const EARTH_FRAG = [
    "precision highp float;",
    "uniform sampler2D uAlbedo;",
    "uniform sampler2D uNormal;",
    "uniform sampler2D uRoughNight;",
    "uniform sampler2D uClouds;",
    "uniform vec3 uSunDir;",
    "uniform float uCloudOffset;",
    "uniform float uNormalScale;",
    "varying vec2 vUv;",
    "varying vec3 vWorldPos;",
    "varying vec3 vWorldNormal;",
    "varying vec3 vLocalPos;",
    "",
    "vec3 acesToneMap(vec3 x) {",
    "  const float a = 2.51;",
    "  const float b = 0.03;",
    "  const float c = 2.43;",
    "  const float d = 0.59;",
    "  const float e = 0.14;",
    "  return clamp((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0);",
    "}",
    "",
    "void main() {",
    "  vec3 N = normalize(vWorldNormal);",
    "  vec3 V = normalize(cameraPosition - vWorldPos);",
    "  vec3 L = normalize(uSunDir);",
    "",
    "  // Analytic spherical tangent basis matching SphereGeometry UV orientation",
    "  vec3 eastRaw = vec3(vLocalPos.z, 0.0, -vLocalPos.x);",
    "  float eastLen = length(eastRaw);",
    "  vec3 T = eastLen > 0.0005 ? normalize(eastRaw) : vec3(0.0, 0.0, -1.0);",
    "  vec3 B = normalize(cross(N, T));",
    "",
    "  vec3 albedoSrgb = texture2D(uAlbedo, vUv).rgb;",
    "  vec3 albedo = pow(max(albedoSrgb, vec3(0.0)), vec3(2.2));",
    "",
    "  vec3 rn = texture2D(uRoughNight, vUv).rgb;",
    "  float roughness = rn.r;",
    "  float cityMask = rn.g;",
    "  float cityWarmth = rn.b;",
    "  float oceanMask = 1.0 - smoothstep(0.24, 0.56, roughness);",
    "",
    "  // Topographic tangent-space normal relief (flat on oceans for crisp sun-glint)",
    "  vec3 nSample = texture2D(uNormal, vUv).xyz * 2.0 - 1.0;",
    "  nSample.xy *= uNormalScale * (1.0 - oceanMask * 0.92);",
    "  vec3 nWorld = normalize(T * nSample.x + B * nSample.y + N * max(nSample.z, 0.25));",
    "",
    "  float NdotLGeo = dot(N, L);",
    "  float NdotLRel = max(dot(nWorld, L), 0.0);",
    "  float dayMask = smoothstep(-0.14, 0.24, NdotLGeo);",
    "",
    "  // Subtle parallax shadow cast by the drifting cloud shell onto sunlit surface",
    "  vec2 shadowUv = vec2(fract(vUv.x + uCloudOffset - 0.0024), clamp(vUv.y + 0.0012, 0.002, 0.998));",
    "  float cloudShadow = texture2D(uClouds, shadowUv).a * 0.30 * dayMask;",
    "",
    "  // Direct solar illumination + cool orbital earthshine ambient on night hemisphere",
    "  vec3 sunColor = vec3(1.16, 1.11, 1.03);",
    "  vec3 ambient = albedo * vec3(0.045, 0.068, 0.115);",
    "  vec3 diffuse = albedo * sunColor * NdotLRel * (1.0 - cloudShadow);",
    "",
    "  // Warm golden-amber sunset scattering band along the day/night terminator",
    "  float twilightBand = exp(-pow((NdotLGeo + 0.025) / 0.145, 2.0));",
    "  vec3 twilightTint = vec3(1.0, 0.42, 0.14) * twilightBand * 0.20 * (0.35 + 0.65 * (1.0 - oceanMask));",
    "",
    "  // Physically-calibrated ocean specular solar glint (tight core + broad orbital shimmer)",
    "  vec3 H = normalize(L + V);",
    "  float NdotH = max(dot(nWorld, H), 0.0);",
    "  float viewFresnel = pow(1.0 - max(dot(N, V), 0.0), 3.6);",
    "  float specTight = pow(NdotH, 84.0) * 1.48;",
    "  float specBroad = pow(NdotH, 14.0) * 0.34;",
    "  float specFade = smoothstep(-0.04, 0.24, NdotLGeo) * (1.0 - cloudShadow * 0.85);",
    "  vec3 oceanSpec = vec3(1.0, 0.92, 0.78) * (specTight + specBroad) * oceanMask * specFade * (0.68 + 0.58 * viewFresnel);",
    "",
    "  // Golden NASA Black Marble urban city lights blooming smoothly across twilight & night",
    "  float nightMask = smoothstep(0.28, -0.14, NdotLGeo);",
    "  vec3 sodiumAmber = vec3(1.0, 0.55, 0.14);",
    "  vec3 hotGold = vec3(1.0, 0.90, 0.60);",
    "  vec3 cityCol = mix(sodiumAmber, hotGold, clamp(cityWarmth * 1.2, 0.0, 1.0));",
    "  float cloudVeil = 1.0 - texture2D(uClouds, vec2(fract(vUv.x + uCloudOffset), vUv.y)).a * 0.42;",
    "  vec3 cityGlow = cityCol * cityMask * nightMask * cloudVeil * 2.55;",
    "",
    "  // Front-side Rayleigh atmospheric scattering along grazing limb",
    "  float rim = pow(1.0 - max(dot(N, V), 0.0), 3.0);",
    "  float rimSun = 0.28 + 0.72 * smoothstep(-0.32, 0.30, NdotLGeo);",
    "  vec3 rayleigh = vec3(0.22, 0.62, 1.0) * rim * rimSun * 0.78;",
    "  vec3 limbWarm = vec3(0.98, 0.46, 0.18) * rim * twilightBand * 0.34;",
    "",
    "  vec3 colorLinear = ambient + diffuse + oceanSpec + twilightTint * albedo + cityGlow + rayleigh + limbWarm;",
    "  vec3 mapped = acesToneMap(colorLinear * 1.08);",
    "  vec3 srgb = pow(mapped, vec3(1.0 / 2.2));",
    "  gl_FragColor = vec4(srgb, 1.0);",
    "}"
  ].join("\n");

  const CLOUD_VERT = [
    "varying vec2 vUv;",
    "varying vec3 vWorldNormal;",
    "varying vec3 vWorldPos;",
    "void main() {",
    "  vUv = uv;",
    "  vec4 wp = modelMatrix * vec4(position, 1.0);",
    "  vWorldPos = wp.xyz;",
    "  vWorldNormal = normalize(mat3(modelMatrix) * normal);",
    "  gl_Position = projectionMatrix * viewMatrix * wp;",
    "}"
  ].join("\n");

  const CLOUD_FRAG = [
    "precision highp float;",
    "uniform sampler2D uClouds;",
    "uniform vec3 uSunDir;",
    "uniform float uCloudOffset;",
    "varying vec2 vUv;",
    "varying vec3 vWorldNormal;",
    "varying vec3 vWorldPos;",
    "void main() {",
    "  vec2 uv = vec2(fract(vUv.x + uCloudOffset), vUv.y);",
    "  vec4 c = texture2D(uClouds, uv);",
    "  if (c.a < 0.02) discard;",
    "  vec3 N = normalize(vWorldNormal);",
    "  vec3 L = normalize(uSunDir);",
    "  vec3 V = normalize(cameraPosition - vWorldPos);",
    "  float NdotL = dot(N, L);",
    "  float lit = smoothstep(-0.14, 0.36, NdotL);",
    "  float twilight = exp(-pow((NdotL + 0.02) / 0.15, 2.0));",
    "  vec3 dayCloud = vec3(0.96, 0.98, 1.0);",
    "  vec3 duskCloud = vec3(0.96, 0.62, 0.38);",
    "  vec3 nightCloud = vec3(0.08, 0.13, 0.22);",
    "  vec3 col = mix(nightCloud, dayCloud, lit);",
    "  col = mix(col, duskCloud, twilight * 0.42);",
    "  float rimFade = 0.85 + 0.15 * max(dot(N, V), 0.0);",
    "  float alpha = c.a * (0.20 + 0.62 * lit) * rimFade;",
    "  gl_FragColor = vec4(col, alpha);",
    "}"
  ].join("\n");

  const ATMO_VERT = [
    "varying vec3 vWorldNormal;",
    "varying vec3 vWorldPos;",
    "void main() {",
    "  vec4 wp = modelMatrix * vec4(position, 1.0);",
    "  vWorldPos = wp.xyz;",
    "  vWorldNormal = normalize(mat3(modelMatrix) * normal);",
    "  gl_Position = projectionMatrix * viewMatrix * wp;",
    "}"
  ].join("\n");

  const ATMO_FRAG = [
    "precision highp float;",
    "uniform vec3 uSunDir;",
    "varying vec3 vWorldNormal;",
    "varying vec3 vWorldPos;",
    "void main() {",
    "  vec3 N = normalize(vWorldNormal);",
    "  vec3 V = normalize(cameraPosition - vWorldPos);",
    "  vec3 L = normalize(uSunDir);",
    "  // BackSide shell: dot(-N, V) approaches 0 at outer silhouette edge, peaks near planet limb",
    "  float facing = clamp(dot(-N, V), 0.0, 1.0);",
    "  float halo = pow(facing, 3.6) * smoothstep(0.0, 0.42, facing);",
    "  float sunFactor = 0.26 + 0.74 * smoothstep(-0.35, 0.45, dot(N, L));",
    "  float dusk = exp(-pow((dot(N, L) + 0.06) / 0.22, 2.0));",
    "  vec3 rayleighBlue = mix(vec3(0.18, 0.56, 1.0), vec3(0.48, 0.82, 1.0), pow(facing, 1.5));",
    "  vec3 col = mix(rayleighBlue, vec3(0.95, 0.56, 0.28), dusk * 0.24);",
    "  float intensity = halo * sunFactor * 0.92;",
    "  gl_FragColor = vec4(col * intensity, intensity);",
    "}"
  ].join("\n");

  const STAR_VERT = [
    "uniform float uPixelRatio;",
    "attribute float aSize;",
    "attribute vec3 aColor;",
    "varying vec3 vColor;",
    "void main() {",
    "  vColor = aColor;",
    "  vec4 mvPos = modelViewMatrix * vec4(position, 1.0);",
    "  gl_PointSize = clamp(aSize * (24.0 / max(1.0, -mvPos.z)) * uPixelRatio, 1.0, 3.2);",
    "  gl_Position = projectionMatrix * mvPos;",
    "}"
  ].join("\n");

  const STAR_FRAG = [
    "precision mediump float;",
    "varying vec3 vColor;",
    "void main() {",
    "  vec2 d = gl_PointCoord - vec2(0.5);",
    "  float r = length(d);",
    "  if (r > 0.5) discard;",
    "  float core = pow(smoothstep(0.5, 0.0, r), 1.9);",
    "  gl_FragColor = vec4(vColor, core * 0.88);",
    "}"
  ].join("\n");

  let activeInstanceCount = 0;
  let lastDebugStats = {
    activeInstances: 0,
    mounted: false,
    focusedPlantId: null,
    camLat: OVERVIEW_VIEW.lat,
    camLon: OVERVIEW_VIEW.lon,
    camDist: OVERVIEW_VIEW.dist,
    fps: 0,
    texturesLoaded: 0,
    rendererInfo: null
  };

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function hexToThreeColor(THREE, hex) {
    return new THREE.Color(hex || "#38c98a");
  }

  function createGlobeInstance(containerEl, initialData, callbacks) {
    const THREE = root.THREE;
    if (!THREE || !containerEl) return null;

    let disposed = false;
    let rafId = null;
    let resizeObserver = null;
    const cb = callbacks || {};

    // Prepare container DOM structure (WebGL canvas + crisp HTML overlay labels + compact HUD controls)
    containerEl.innerHTML = "";
    const canvasHost = document.createElement("div");
    canvasHost.className = "globe3dCanvasHost";
    const labelsLayer = document.createElement("div");
    labelsLayer.className = "globe3dLabelsLayer";
    const hudBar = document.createElement("div");
    hudBar.className = "globe3dHudBar";
    hudBar.innerHTML = [
      '<span class="globe3dHudHint">Drag to Orbit Globe | Click Any 3D Pin</span>',
      '<div class="globe3dHudBtns">',
      '  <button type="button" class="globe3dHudBtn" data-globe-action="overview" title="Frame Transatlantic Network">Overview</button>',
      '  <button type="button" class="globe3dHudBtn" data-globe-action="zoom-in" title="Zoom In">+</button>',
      '  <button type="button" class="globe3dHudBtn" data-globe-action="zoom-out" title="Zoom Out">-</button>',
      '</div>'
    ].join("");

    const legendBar = document.createElement("div");
    legendBar.className = "globe3dLegendBar";
    legendBar.innerHTML = [
      '<span class="globe3dLegItem"><span class="globe3dSwatch solid"></span>Active Supply Arc</span>',
      '<span class="globe3dLegItem"><span class="globe3dSwatch dashed"></span>Planned Corridor</span>',
      '<span class="globe3dLegItem"><span class="globe3dSwatch pin"></span>Plant Hub</span>',
      '<span class="globe3dLegItem"><span class="globe3dSwatch oem"></span>Tier-1 OEM Hub</span>',
      '<span class="globe3dLegNet" id="globe3dNetReadout"></span>'
    ].join("");

    containerEl.appendChild(canvasHost);
    containerEl.appendChild(labelsLayer);
    containerEl.appendChild(hudBar);
    containerEl.appendChild(legendBar);

    // Create dedicated lightweight WebGLRenderer with ACES Filmic & crisp HiDPI
    let renderer;
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: true,
        alpha: false,
        powerPreference: "high-performance",
        preserveDrawingBuffer: false
      });
    } catch (_err) {
      return null;
    }

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    renderer.setPixelRatio(dpr);
    renderer.setClearColor(0x040812, 1);
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.06;
    if (THREE.SRGBColorSpace) {
      renderer.outputColorSpace = THREE.SRGBColorSpace;
    }
    renderer.domElement.className = "globe3dCanvas";
    renderer.domElement.setAttribute("aria-label", "Interactive 3D Satellite Earth Manufacturing Network Globe");
    canvasHost.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(36, 16 / 9, 0.1, 80);

    // Track disposable GPU resources strictly for +0/+0 teardown
    const ownedGeometries = [];
    const ownedMaterials = [];
    const ownedTextures = [];
    const dynamicObjects = [];

    function trackGeo(g) { ownedGeometries.push(g); return g; }
    function trackMat(m) { ownedMaterials.push(m); return m; }
    function trackTex(t) { ownedTextures.push(t); return t; }

    // Camera spherical orbit state (smooth slerp + drag inertia)
    const camState = {
      lat: OVERVIEW_VIEW.lat,
      lon: OVERVIEW_VIEW.lon,
      dist: OVERVIEW_VIEW.dist,
      targetLat: OVERVIEW_VIEW.lat,
      targetLon: OVERVIEW_VIEW.lon,
      targetDist: OVERVIEW_VIEW.dist,
      velLat: 0,
      velLon: 0,
      dragging: false,
      dragMoved: false,
      pointerDownX: 0,
      pointerDownY: 0,
      lastPointerX: 0,
      lastPointerY: 0,
      activePointerId: null,
      focusedPlantId: (initialData && initialData.selectedPlantId) || "stuttgart_annex",
      userHasOrbited: false
    };

    // Sun direction vector: softly slerps to keep cinematic sunlit relief + ocean glint + twilight city lights
    const sunDir = new THREE.Vector3();
    const targetSunDir = new THREE.Vector3();
    function computeIdealSunForOrbit(latDeg, lonDeg, outVec) {
      // Sun positioned ~72 deg west of view azimuth, +16 deg north elevation:
      // Left ~65% shows crisp sunlit Blue Marble relief + gleaming ocean specular sun-glint;
      // Right ~35% rolls cleanly through warm sunset twilight into glowing golden Black Marble city lights
      const sLat = Math.max(-18, Math.min(26, latDeg * 0.36 + 10));
      const sLon = lonDeg - 72;
      const p = latLonToVec3(sLat, sLon, 1.0);
      outVec.set(p.x, p.y, p.z).normalize();
      return outVec;
    }
    computeIdealSunForOrbit(camState.lat, camState.lon, sunDir);
    targetSunDir.copy(sunDir);

    // Load 4 high-res satellite WebP PBR textures with crisp anisotropic filtering
    const texLoader = new THREE.TextureLoader();
    const maxAniso = renderer.capabilities && renderer.capabilities.getMaxAnisotropy
      ? Math.min(8, renderer.capabilities.getMaxAnisotropy())
      : 4;
    let texturesLoadedCount = 0;

    function loadEarthTex(path, isColor) {
      const tex = trackTex(texLoader.load(path, function () {
        texturesLoadedCount += 1;
      }));
      tex.wrapS = THREE.RepeatWrapping;
      tex.wrapT = THREE.ClampToEdgeWrapping;
      tex.anisotropy = maxAniso;
      tex.minFilter = THREE.LinearMipmapLinearFilter;
      tex.magFilter = THREE.LinearFilter;
      if (isColor && THREE.NoColorSpace !== undefined) {
        tex.colorSpace = THREE.NoColorSpace; // Shader decodes sRGB->linear explicitly for deterministic ACES
      }
      return tex;
    }

    const albedoTex = loadEarthTex(TEXTURE_PATHS.albedo, true);
    const normalTex = loadEarthTex(TEXTURE_PATHS.normal, false);
    const roughNightTex = loadEarthTex(TEXTURE_PATHS.roughNight, false);
    const cloudsTex = loadEarthTex(TEXTURE_PATHS.clouds, false);

    // 1. Deep-space starfield backdrop (deterministic seeded star distribution)
    (function buildStarfield() {
      const count = 1150;
      const positions = new Float32Array(count * 3);
      const colors = new Float32Array(count * 3);
      const sizes = new Float32Array(count);
      let seed = 421337;
      function rand() {
        seed = (seed * 1664525 + 1013904223) >>> 0;
        return seed / 4294967296;
      }
      for (let i = 0; i < count; i++) {
        const u = rand();
        const v = rand();
        const theta = 2 * Math.PI * u;
        const phi = Math.acos(2 * v - 1);
        const r = 18 + rand() * 14;
        positions[i * 3] = r * Math.sin(phi) * Math.cos(theta);
        positions[i * 3 + 1] = r * Math.cos(phi);
        positions[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta);

        const tint = rand();
        const bri = 0.45 + Math.pow(rand(), 2.2) * 0.55;
        if (tint < 0.25) {
          colors[i * 3] = 0.72 * bri;
          colors[i * 3 + 1] = 0.85 * bri;
          colors[i * 3 + 2] = 1.0 * bri;
        } else if (tint < 0.82) {
          colors[i * 3] = 0.94 * bri;
          colors[i * 3 + 1] = 0.96 * bri;
          colors[i * 3 + 2] = 1.0 * bri;
        } else {
          colors[i * 3] = 1.0 * bri;
          colors[i * 3 + 1] = 0.86 * bri;
          colors[i * 3 + 2] = 0.68 * bri;
        }
        sizes[i] = 1.1 + Math.pow(rand(), 3.2) * 2.4;
      }
      const geo = trackGeo(new THREE.BufferGeometry());
      geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
      geo.setAttribute("aColor", new THREE.BufferAttribute(colors, 3));
      geo.setAttribute("aSize", new THREE.BufferAttribute(sizes, 1));
      const mat = trackMat(new THREE.ShaderMaterial({
        uniforms: {
          uPixelRatio: { value: dpr }
        },
        vertexShader: STAR_VERT,
        fragmentShader: STAR_FRAG,
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending
      }));
      const stars = new THREE.Points(geo, mat);
      scene.add(stars);
    })();

    // 2. Photorealistic 64x48 Earth Sphere
    const earthGeo = trackGeo(new THREE.SphereGeometry(EARTH_RADIUS, 64, 48));
    const earthUniforms = {
      uAlbedo: { value: albedoTex },
      uNormal: { value: normalTex },
      uRoughNight: { value: roughNightTex },
      uClouds: { value: cloudsTex },
      uSunDir: { value: sunDir.clone() },
      uCloudOffset: { value: 0.0 },
      uNormalScale: { value: 1.45 }
    };
    const earthMat = trackMat(new THREE.ShaderMaterial({
      uniforms: earthUniforms,
      vertexShader: EARTH_VERT,
      fragmentShader: EARTH_FRAG
    }));
    const earthMesh = new THREE.Mesh(earthGeo, earthMat);
    scene.add(earthMesh);

    // 3. Drifting Translucent Cloud Shell (radius 1.012)
    const cloudGeo = trackGeo(new THREE.SphereGeometry(1.012, 64, 48));
    const cloudUniforms = {
      uClouds: { value: cloudsTex },
      uSunDir: { value: sunDir.clone() },
      uCloudOffset: { value: 0.0 }
    };
    const cloudMat = trackMat(new THREE.ShaderMaterial({
      uniforms: cloudUniforms,
      vertexShader: CLOUD_VERT,
      fragmentShader: CLOUD_FRAG,
      transparent: true,
      depthWrite: false
    }));
    const cloudMesh = new THREE.Mesh(cloudGeo, cloudMat);
    scene.add(cloudMesh);

    // 4. Outer Rayleigh Blue Atmospheric Fresnel Limb Halo (BackSide)
    const atmoGeo = trackGeo(new THREE.SphereGeometry(1.105, 64, 48));
    const atmoUniforms = {
      uSunDir: { value: sunDir.clone() }
    };
    const atmoMat = trackMat(new THREE.ShaderMaterial({
      uniforms: atmoUniforms,
      vertexShader: ATMO_VERT,
      fragmentShader: ATMO_FRAG,
      side: THREE.BackSide,
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending
    }));
    const atmoMesh = new THREE.Mesh(atmoGeo, atmoMat);
    scene.add(atmoMesh);

    // Dynamic overlay group for beacons, rings, arcs, and pulsing cargo packets
    const networkGroup = new THREE.Group();
    scene.add(networkGroup);

    // Shared geometries for dynamic beacons & cargo packets (disposed cleanly on teardown)
    const pinHitGeo = trackGeo(new THREE.SphereGeometry(0.055, 10, 8));
    const pinOrbGeo = trackGeo(new THREE.SphereGeometry(0.017, 14, 12));
    const pinBaseGeo = trackGeo(new THREE.CylinderGeometry(0.018, 0.024, 0.009, 16));
    const pinSpireGeo = trackGeo(new THREE.CylinderGeometry(0.0038, 0.0068, 1.0, 10));
    const pinRingGeo = trackGeo(new THREE.RingGeometry(0.024, 0.036, 28));
    const pinSelRingGeo = trackGeo(new THREE.RingGeometry(0.040, 0.050, 32));
    const oemDiamondGeo = trackGeo(new THREE.OctahedronGeometry(0.017, 0));
    const packetGeo = trackGeo(new THREE.SphereGeometry(0.0115, 10, 8));
    const packetGlowGeo = trackGeo(new THREE.SphereGeometry(0.022, 10, 8));

    const dynamicGeometries = [];
    const dynamicMaterials = [];
    const interactiveMeshes = [];
    const animatedRings = [];
    const animatedOems = [];
    const animatedPackets = [];
    const labelEntries = [];

    function clearNetworkOverlays() {
      while (networkGroup.children.length > 0) {
        networkGroup.remove(networkGroup.children[0]);
      }
      for (let i = 0; i < dynamicGeometries.length; i++) {
        dynamicGeometries[i].dispose();
      }
      for (let i = 0; i < dynamicMaterials.length; i++) {
        dynamicMaterials[i].dispose();
      }
      dynamicGeometries.length = 0;
      dynamicMaterials.length = 0;
      interactiveMeshes.length = 0;
      animatedRings.length = 0;
      animatedOems.length = 0;
      animatedPackets.length = 0;
      labelEntries.length = 0;
      labelsLayer.innerHTML = "";
    }

    function addDynMat(m) {
      dynamicMaterials.push(m);
      return m;
    }

    function addDynGeo(g) {
      dynamicGeometries.push(g);
      return g;
    }

    function orientToSurfaceNormal(obj, normalVec) {
      const up = new THREE.Vector3(0, 1, 0);
      obj.quaternion.setFromUnitVectors(up, normalVec);
    }

    function orientRingToSurfaceNormal(obj, normalVec) {
      const zAxis = new THREE.Vector3(0, 0, 1);
      obj.quaternion.setFromUnitVectors(zAxis, normalVec);
    }

    function addArcCorridor(fromLat, fromLon, toLat, toLon, colorHex, online, isTrunk, speedMult) {
      const segs = isTrunk ? 52 : 28;
      const alt = isTrunk ? undefined : 0.055;
      const pts = buildGreatCircleArcPoints(fromLat, fromLon, toLat, toLon, segs, alt);
      const vecs = [];
      for (let i = 0; i < pts.length; i++) {
        vecs.push(new THREE.Vector3(pts[i].x, pts[i].y, pts[i].z));
      }
      const curve = new THREE.CatmullRomCurve3(vecs);

      if (online) {
        const coreTube = addDynGeo(new THREE.TubeGeometry(curve, segs, isTrunk ? 0.0048 : 0.0034, 8, false));
        const coreMat = addDynMat(new THREE.MeshBasicMaterial({
          color: hexToThreeColor(THREE, colorHex),
          transparent: true,
          opacity: isTrunk ? 0.92 : 0.85
        }));
        networkGroup.add(new THREE.Mesh(coreTube, coreMat));

        const glowTube = addDynGeo(new THREE.TubeGeometry(curve, segs, isTrunk ? 0.0115 : 0.008, 8, false));
        const glowMat = addDynMat(new THREE.MeshBasicMaterial({
          color: hexToThreeColor(THREE, colorHex),
          transparent: true,
          opacity: isTrunk ? 0.24 : 0.20,
          depthWrite: false,
          blending: THREE.AdditiveBlending
        }));
        networkGroup.add(new THREE.Mesh(glowTube, glowMat));

        // Animated glowing cargo packets streaming along the great-circle orbital arc
        const packetCount = isTrunk ? 3 : 2;
        for (let p = 0; p < packetCount; p++) {
          const pMat = addDynMat(new THREE.MeshBasicMaterial({
            color: 0xfff8e2
          }));
          const gMat = addDynMat(new THREE.MeshBasicMaterial({
            color: hexToThreeColor(THREE, colorHex),
            transparent: true,
            opacity: 0.55,
            depthWrite: false,
            blending: THREE.AdditiveBlending
          }));
          const grp = new THREE.Group();
          grp.add(new THREE.Mesh(packetGeo, pMat));
          grp.add(new THREE.Mesh(packetGlowGeo, gMat));
          networkGroup.add(grp);
          animatedPackets.push({
            mesh: grp,
            curve: curve,
            phase: p / packetCount,
            speed: (isTrunk ? 0.16 : 0.28) * (speedMult || 1.0)
          });
        }
      } else {
        const lineGeo = addDynGeo(new THREE.BufferGeometry().setFromPoints(vecs));
        const lineMat = addDynMat(new THREE.LineDashedMaterial({
          color: 0x6c86a3,
          dashSize: 0.032,
          gapSize: 0.024,
          transparent: true,
          opacity: 0.62
        }));
        const line = new THREE.Line(lineGeo, lineMat);
        line.computeLineDistances();
        networkGroup.add(line);
      }
    }

    function createLabelEl(opts) {
      const el = document.createElement("button");
      el.type = "button";
      el.className = "globe3dLabel " + (opts.kind === "plant" ? "isPlant" : "isOem") +
        (opts.online ? " isOnline" : " isPlanned") +
        (opts.selected ? " isSelected" : "") +
        (opts.isPo ? " isPo" : "");
      if (opts.plantId) {
        el.setAttribute("data-select-plant", opts.plantId);
        el.setAttribute("data-globe-pin", opts.plantId);
      }
      el.setAttribute("aria-label", opts.ariaLabel || opts.title);
      el.innerHTML =
        '<span class="globe3dLabelDot" style="background:' + esc(opts.accent) + ';"></span>' +
        '<span class="globe3dLabelText">' +
        '  <span class="globe3dLabelTitle">' + esc(opts.title) + '</span>' +
        (opts.sub ? ('  <span class="globe3dLabelSub">' + esc(opts.sub) + '</span>') : "") +
        '</span>';

      if (opts.plantId) {
        el.addEventListener("click", function (e) {
          e.stopPropagation();
          selectPlantFromGlobe(opts.plantId);
        });
      }
      labelsLayer.appendChild(el);
      return el;
    }

    function selectPlantFromGlobe(plantId) {
      if (!plantId || !PLANT_GEO_COORDS[plantId]) return;
      focusPlant(plantId, { immediate: false });
      if (typeof cb.onSelectPlant === "function") {
        cb.onSelectPlant(plantId);
      }
    }

    function updateState(data) {
      if (disposed || !data) return;
      clearNetworkOverlays();

      const plantsApi = data.plantsApi || root.EPIPHANY_PLANTS_NETWORK;
      const plantsState = data.plantsState || {};
      const netSummary = data.netSummary || {};
      const oemState = data.oemState || {};
      const selectedId = data.selectedPlantId || plantsState.selectedPlantId || "stuttgart_annex";
      camState.focusedPlantId = selectedId;

      const readout = document.getElementById("globe3dNetReadout");
      if (readout && typeof netSummary.globalUnitsPerHour === "number") {
        readout.textContent = "NETWORK: " + netSummary.globalUnitsPerHour.toLocaleString() + " u/hr";
      }

      // 1. Trunk great-circle orbital supply arcs (Detroit HQ -> 3 Satellites)
      const detGeo = PLANT_GEO_COORDS.detroit_hq;
      const trunks = [
        { id: "stuttgart_annex", color: "#f7c774" },
        { id: "aichi_lean", color: "#38c98a" },
        { id: "monterrey_giga", color: "#38d8ff" }
      ];
      for (let i = 0; i < trunks.length; i++) {
        const tr = trunks[i];
        const dstGeo = PLANT_GEO_COORDS[tr.id];
        const rec = plantsState.plants ? plantsState.plants[tr.id] : null;
        const tier = rec ? Number(rec.tier || 0) : 0;
        addArcCorridor(detGeo.lat, detGeo.lon, dstGeo.lat, dstGeo.lon, tr.color, tier > 0, true, 1.0 + tier * 0.16);
      }

      // 2. Regional Plant -> OEM Customer Hub feeds
      const oemIds = Object.keys(OEM_GEO_COORDS);
      for (let i = 0; i < oemIds.length; i++) {
        const hub = OEM_GEO_COORDS[oemIds[i]];
        const pGeo = PLANT_GEO_COORDS[hub.primaryPlantId];
        if (!pGeo) continue;
        const isFlagship = hub.primaryPlantId === "detroit_hq";
        const rec = plantsState.plants ? plantsState.plants[hub.primaryPlantId] : null;
        const online = isFlagship || !!(rec && Number(rec.tier || 0) > 0);
        addArcCorridor(pGeo.lat, pGeo.lon, hub.lat, hub.lon, hub.accent, online, false, 1.15);
      }

      // 3. 3D Plant Beacon Spires (Detroit HQ + 3 Satellites)
      const plantIds = ["detroit_hq", "stuttgart_annex", "aichi_lean", "monterrey_giga"];
      for (let i = 0; i < plantIds.length; i++) {
        const pid = plantIds[i];
        const geo = PLANT_GEO_COORDS[pid];
        const def = plantsApi && plantsApi.getPlantDef ? plantsApi.getPlantDef(pid) : null;
        const rec = plantsState.plants ? plantsState.plants[pid] : null;
        const tier = pid === "detroit_hq" ? Math.max(1, Number(netSummary.detroitStage || 2)) : (rec ? Number(rec.tier || 0) : 0);
        const online = pid === "detroit_hq" || tier > 0;
        const isSel = selectedId === pid;
        const accentHex = isSel ? "#f7c774" : (online ? geo.accent : "#7b93ad");

        const pSurf = latLonToVec3(geo.lat, geo.lon, EARTH_RADIUS + 0.003);
        const normal = new THREE.Vector3(pSurf.x, pSurf.y, pSurf.z).normalize();
        const beaconGroup = new THREE.Group();
        beaconGroup.position.set(pSurf.x, pSurf.y, pSurf.z);
        orientToSurfaceNormal(beaconGroup, normal);

        const spireH = isSel ? 0.086 : (online ? 0.072 : 0.048);

        // Base collar
        const baseMat = addDynMat(new THREE.MeshBasicMaterial({
          color: online ? hexToThreeColor(THREE, accentHex) : 0x35495f
        }));
        const baseMesh = new THREE.Mesh(pinBaseGeo, baseMat);
        baseMesh.position.y = 0.004;
        beaconGroup.add(baseMesh);

        // Spire shaft
        const spireMat = addDynMat(new THREE.MeshBasicMaterial({
          color: hexToThreeColor(THREE, accentHex),
          transparent: true,
          opacity: online ? 0.92 : 0.62
        }));
        const spireMesh = new THREE.Mesh(pinSpireGeo, spireMat);
        spireMesh.scale.set(1, spireH, 1);
        spireMesh.position.y = spireH * 0.5;
        beaconGroup.add(spireMesh);

        // Luminous top orb
        const orbMat = addDynMat(new THREE.MeshBasicMaterial({
          color: isSel ? 0xfff3c4 : hexToThreeColor(THREE, accentHex)
        }));
        const orbMesh = new THREE.Mesh(pinOrbGeo, orbMat);
        orbMesh.position.y = spireH + 0.008;
        orbMesh.scale.setScalar(isSel ? 1.24 : (online ? 1.05 : 0.82));
        beaconGroup.add(orbMesh);

        // Invisible generous raycast target for effortless 3D pin clicking
        const hitMat = addDynMat(new THREE.MeshBasicMaterial({ visible: false }));
        const hitMesh = new THREE.Mesh(pinHitGeo, hitMat);
        hitMesh.position.y = spireH * 0.65;
        hitMesh.userData.plantId = pid;
        beaconGroup.add(hitMesh);
        interactiveMeshes.push(hitMesh);

        networkGroup.add(beaconGroup);

        // Pulsing orbital halo ring tangent to Earth surface
        const ringMat = addDynMat(new THREE.MeshBasicMaterial({
          color: hexToThreeColor(THREE, accentHex),
          side: THREE.DoubleSide,
          transparent: true,
          opacity: online || isSel ? 0.78 : 0.36,
          depthWrite: false
        }));
        const ringPos = normal.clone().multiplyScalar(EARTH_RADIUS + 0.006);
        const ringMesh = new THREE.Mesh(isSel ? pinSelRingGeo : pinRingGeo, ringMat);
        ringMesh.position.copy(ringPos);
        orientRingToSurfaceNormal(ringMesh, normal);
        networkGroup.add(ringMesh);
        animatedRings.push({
          mesh: ringMesh,
          mat: ringMat,
          phase: i * 0.9,
          active: online || isSel,
          selected: isSel
        });

        // Label metadata
        let subText = "";
        if (pid === "detroit_hq") {
          const uph = typeof netSummary.detroitUnitsPerHour === "number" ? netSummary.detroitUnitsPerHour.toLocaleString() : "0";
          subText = "HQ S" + tier + " | " + uph + " u/hr";
        } else if (tier > 0 && plantsApi && plantsApi.getTierSpec) {
          const spec = plantsApi.getTierSpec(pid, tier);
          subText = "TIER " + tier + " | +" + (spec ? spec.unitsPerHour.toLocaleString() : "0") + " u/hr";
        } else if (def) {
          subText = "UNBUILT | $" + Math.round(def.commissionCapexUsd / 1000) + "K";
        } else {
          subText = "UNBUILT";
        }

        const anchorWorld = normal.clone().multiplyScalar(EARTH_RADIUS + spireH + 0.032);
        const labelEl = createLabelEl({
          kind: "plant",
          plantId: pid,
          title: geo.shortName,
          sub: subText,
          accent: accentHex,
          online: online,
          selected: isSel,
          ariaLabel: (def && def.name) || geo.shortName
        });

        labelEntries.push({
          el: labelEl,
          worldPos: anchorWorld,
          normal: normal,
          priority: isSel ? 100 : (online ? 80 : 60),
          prefDx: pid === "detroit_hq" ? -34 : (pid === "monterrey_giga" ? -56 : (pid === "stuttgart_annex" ? 18 : 16)),
          prefDy: pid === "monterrey_giga" ? 26 : (pid === "stuttgart_annex" ? -26 : -24)
        });
      }

      // 4. 4 OEM Customer Hub 3D Diamonds
      const activePoOemId = oemState && oemState.activeContract ? oemState.activeContract.oemId : null;
      for (let i = 0; i < oemIds.length; i++) {
        const hub = OEM_GEO_COORDS[oemIds[i]];
        const isPo = activePoOemId === hub.id;
        const pSurf = latLonToVec3(hub.lat, hub.lon, EARTH_RADIUS + 0.024);
        const normal = new THREE.Vector3(pSurf.x, pSurf.y, pSurf.z).normalize();

        const diaMat = addDynMat(new THREE.MeshBasicMaterial({
          color: hexToThreeColor(THREE, hub.accent),
          transparent: true,
          opacity: isPo ? 1.0 : 0.82
        }));
        const diaMesh = new THREE.Mesh(oemDiamondGeo, diaMat);
        diaMesh.position.set(pSurf.x, pSurf.y, pSurf.z);
        diaMesh.scale.setScalar(isPo ? 1.25 : 0.92);
        networkGroup.add(diaMesh);
        animatedOems.push({
          mesh: diaMesh,
          normal: normal,
          baseDist: EARTH_RADIUS + 0.025,
          phase: i * 1.4
        });

        const anchorWorld = normal.clone().multiplyScalar(EARTH_RADIUS + 0.048);
        const labelEl = createLabelEl({
          kind: "oem",
          plantId: hub.primaryPlantId,
          title: hub.shortName + (isPo ? " [PO]" : ""),
          sub: "",
          accent: hub.accent,
          online: true,
          selected: false,
          isPo: isPo,
          ariaLabel: hub.shortName + " OEM Hub (" + hub.city + ")"
        });

        labelEntries.push({
          el: labelEl,
          worldPos: anchorWorld,
          normal: normal,
          priority: isPo ? 70 : 35,
          prefDx: hub.id === "apex_volt" ? 56 : (hub.id === "meridian" ? 44 : (hub.id === "bavaria" ? 32 : 24)),
          prefDy: hub.id === "apex_volt" ? -18 : (hub.id === "bavaria" ? 18 : (hub.id === "kuroda" ? 22 : 14))
        });
      }
    }

    function focusPlant(plantId, opts) {
      if (disposed) return;
      const immediate = !!(opts && opts.immediate);
      let tLat = OVERVIEW_VIEW.lat;
      let tLon = OVERVIEW_VIEW.lon;
      let tDist = OVERVIEW_VIEW.dist;
      if (plantId && plantId !== "overview" && PLANT_GEO_COORDS[plantId]) {
        const g = PLANT_GEO_COORDS[plantId];
        tLat = g.camLat;
        tLon = g.camLon;
        tDist = g.camDist;
        camState.focusedPlantId = plantId;
      }
      camState.targetLat = tLat;
      camState.targetLon = camState.lon + shortestLonDelta(camState.lon, tLon);
      camState.targetDist = tDist;
      camState.velLat = 0;
      camState.velLon = 0;

      // Update ideal sunlight direction smoothly for the target hemisphere
      computeIdealSunForOrbit(tLat, tLon, targetSunDir);

      if (immediate) {
        camState.lat = camState.targetLat;
        camState.lon = camState.targetLon;
        camState.dist = camState.targetDist;
        sunDir.copy(targetSunDir);
      }
    }

    function focusOverview(immediate) {
      focusPlant("overview", { immediate: !!immediate });
    }

    // HUD buttons (Overview, Zoom In, Zoom Out)
    hudBar.querySelectorAll("[data-globe-action]").forEach(function (btn) {
      btn.addEventListener("click", function (e) {
        e.stopPropagation();
        const act = btn.getAttribute("data-globe-action");
        if (act === "overview") {
          focusOverview(false);
        } else if (act === "zoom-in") {
          camState.targetDist = Math.max(1.98, camState.targetDist - 0.28);
        } else if (act === "zoom-out") {
          camState.targetDist = Math.min(3.35, camState.targetDist + 0.28);
        }
      });
    });

    // Pointer drag orbit + 3D pin raycast click
    const raycaster = new THREE.Raycaster();
    const ndcPointer = new THREE.Vector2();

    function onPointerDown(e) {
      if (e.button !== undefined && e.button !== 0) return;
      camState.dragging = true;
      camState.dragMoved = false;
      camState.activePointerId = e.pointerId;
      camState.pointerDownX = e.clientX;
      camState.pointerDownY = e.clientY;
      camState.lastPointerX = e.clientX;
      camState.lastPointerY = e.clientY;
      camState.velLat = 0;
      camState.velLon = 0;
      renderer.domElement.classList.add("isDragging");
      if (renderer.domElement.setPointerCapture) {
        try { renderer.domElement.setPointerCapture(e.pointerId); } catch (_err) {}
      }
    }

    function onPointerMove(e) {
      if (!camState.dragging) return;
      const dx = e.clientX - camState.lastPointerX;
      const dy = e.clientY - camState.lastPointerY;
      camState.lastPointerX = e.clientX;
      camState.lastPointerY = e.clientY;

      if (Math.hypot(e.clientX - camState.pointerDownX, e.clientY - camState.pointerDownY) > 5) {
        camState.dragMoved = true;
        camState.userHasOrbited = true;
      }

      const sens = 0.26 * (camState.dist / 2.65);
      camState.targetLon -= dx * sens;
      camState.targetLat = Math.max(-64, Math.min(72, camState.targetLat + dy * sens));
      camState.velLon = -dx * sens * 0.42;
      camState.velLat = dy * sens * 0.42;
    }

    function onPointerUp(e) {
      if (!camState.dragging) return;
      camState.dragging = false;
      renderer.domElement.classList.remove("isDragging");
      if (renderer.domElement.releasePointerCapture && camState.activePointerId != null) {
        try { renderer.domElement.releasePointerCapture(camState.activePointerId); } catch (_err) {}
      }
      camState.activePointerId = null;

      // If user clicked (did not drag), raycast against 3D plant beacon spheres
      if (!camState.dragMoved && interactiveMeshes.length > 0) {
        const rect = renderer.domElement.getBoundingClientRect();
        if (rect.width > 0 && rect.height > 0) {
          ndcPointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
          ndcPointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
          raycaster.setFromCamera(ndcPointer, camera);
          const hits = raycaster.intersectObjects(interactiveMeshes, false);
          if (hits.length > 0 && hits[0].object && hits[0].object.userData.plantId) {
            selectPlantFromGlobe(hits[0].object.userData.plantId);
          }
        }
      }
    }

    renderer.domElement.addEventListener("pointerdown", onPointerDown);
    window.addEventListener("pointermove", onPointerMove);
    window.addEventListener("pointerup", onPointerUp);
    window.addEventListener("pointercancel", onPointerUp);

    // Responsive sizing
    let viewW = 900;
    let viewH = 380;
    function syncSize() {
      if (disposed) return;
      const rect = canvasHost.getBoundingClientRect();
      const w = Math.max(240, Math.round(rect.width || containerEl.clientWidth || 860));
      const h = Math.max(168, Math.round(rect.height || containerEl.clientHeight || 360));
      if (w === viewW && h === viewH) return;
      viewW = w;
      viewH = h;
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    }

    if (typeof ResizeObserver !== "undefined") {
      resizeObserver = new ResizeObserver(syncSize);
      resizeObserver.observe(canvasHost);
    }
    window.addEventListener("resize", syncSize);

    // Project 3D beacon tips to crisp non-overlapping screen-space HTML labels
    const projVec = new THREE.Vector3();
    const toCamVec = new THREE.Vector3();
    function updateProjectedLabels() {
      if (labelEntries.length === 0) return;
      const placed = [];
      const padX = 8;
      const padTop = 34;
      const padBottom = 30;

      // Sort highest priority first so selected/online plant labels claim optimal positions
      const sorted = labelEntries.slice().sort(function (a, b) {
        return b.priority - a.priority;
      });

      for (let i = 0; i < sorted.length; i++) {
        const item = sorted[i];
        toCamVec.copy(camera.position).sub(item.worldPos).normalize();
        const facing = item.normal.dot(toCamVec);
        if (facing <= 0.04) {
          item.el.style.opacity = "0";
          item.el.style.pointerEvents = "none";
          continue;
        }

        projVec.copy(item.worldPos).project(camera);
        if (projVec.z > 1.0) {
          item.el.style.opacity = "0";
          item.el.style.pointerEvents = "none";
          continue;
        }

        const sx = (projVec.x * 0.5 + 0.5) * viewW;
        const sy = (-projVec.y * 0.5 + 0.5) * viewH;
        const w = item.el.offsetWidth || 108;
        const h = item.el.offsetHeight || 26;

        let x = sx + item.prefDx - w * 0.5;
        let y = sy + item.prefDy - h * 0.5;

        // Deterministic zero-overlap collision solver against already-placed higher-priority labels
        const candidateOffsets = [
          [0, 0],
          [0, -(h + 8)],
          [0, h + 8],
          [w * 0.75 + 10, 0],
          [-(w * 0.75 + 10), 0],
          [w * 0.65 + 8, -(h + 8)],
          [-(w * 0.65 + 8), -(h + 8)],
          [w * 0.65 + 8, h + 8],
          [-(w * 0.65 + 8), h + 8],
          [0, -(h * 2 + 16)],
          [0, h * 2 + 16],
          [w + 18, -(h + 6)],
          [w + 18, h + 6],
          [-(w + 18), -(h + 6)],
          [-(w + 18), h + 6]
        ];
        let bestX = Math.max(padX, Math.min(viewW - w - padX, x));
        let bestY = Math.max(padTop, Math.min(viewH - h - padBottom, y));
        let bestOverlap = Infinity;
        for (let c = 0; c < candidateOffsets.length; c++) {
          const cx = Math.max(padX, Math.min(viewW - w - padX, x + candidateOffsets[c][0]));
          const cy = Math.max(padTop, Math.min(viewH - h - padBottom, y + candidateOffsets[c][1]));
          let overlapArea = 0;
          for (let j = 0; j < placed.length; j++) {
            const p = placed[j];
            const ox = Math.max(0, Math.min(cx + w + 5, p.x + p.w + 5) - Math.max(cx, p.x));
            const oy = Math.max(0, Math.min(cy + h + 5, p.y + p.h + 5) - Math.max(cy, p.y));
            overlapArea += ox * oy;
          }
          if (overlapArea < bestOverlap) {
            bestOverlap = overlapArea;
            bestX = cx;
            bestY = cy;
            if (overlapArea === 0) break;
          }
        }
        x = bestX;
        y = bestY;

        placed.push({ x: x, y: y, w: w, h: h });
        const alpha = Math.min(1, Math.max(0, (facing - 0.04) / 0.22));
        item.el.style.transform = "translate3d(" + Math.round(x) + "px," + Math.round(y) + "px,0)";
        item.el.style.opacity = alpha.toFixed(3);
        item.el.style.pointerEvents = alpha > 0.3 ? "auto" : "none";
      }
    }

    // Initialize state & initial transatlantic framing
    updateState(initialData || {});
    syncSize();

    // Animation loop (strictly 60 FPS smooth, cleanly canceled on dispose)
    let lastNow = performance.now();
    let elapsed = 0;
    let fpsAccum = 0;
    let fpsFrames = 0;
    let currentFps = 60;

    function tick(now) {
      if (disposed) return;
      rafId = requestAnimationFrame(tick);

      const dt = Math.min(0.05, Math.max(0.001, (now - lastNow) * 0.001));
      lastNow = now;
      elapsed += dt;

      fpsAccum += dt;
      fpsFrames += 1;
      if (fpsAccum >= 0.4) {
        currentFps = Math.round(fpsFrames / fpsAccum);
        fpsAccum = 0;
        fpsFrames = 0;
      }

      // Apply subtle drag coasting inertia when released
      if (!camState.dragging) {
        if (Math.abs(camState.velLon) > 0.002 || Math.abs(camState.velLat) > 0.002) {
          camState.targetLon += camState.velLon;
          camState.targetLat = Math.max(-64, Math.min(72, camState.targetLat + camState.velLat));
          const decay = Math.exp(-6.5 * dt);
          camState.velLon *= decay;
          camState.velLat *= decay;
        }
      }

      // Smooth exponential slerp toward target camera coordinates
      const smooth = 1 - Math.exp(-7.2 * dt);
      camState.lat += (camState.targetLat - camState.lat) * smooth;
      camState.lon += (camState.targetLon - camState.lon) * smooth;
      camState.dist += (camState.targetDist - camState.dist) * smooth;

      // Keep camera positioned on exact spherical orbit around Earth center
      const camPos = latLonToVec3(camState.lat, camState.lon, camState.dist);
      camera.position.set(camPos.x, camPos.y, camPos.z);
      camera.lookAt(0, 0, 0);

      // Smoothly slew directional sun to keep dramatic relief + twilight city lights in view
      sunDir.lerp(targetSunDir, 1 - Math.exp(-4.0 * dt)).normalize();
      earthUniforms.uSunDir.value.copy(sunDir);
      cloudUniforms.uSunDir.value.copy(sunDir);
      atmoUniforms.uSunDir.value.copy(sunDir);

      // Drift translucent cloud shell gently eastward across the planet
      const cloudOffset = (elapsed * 0.0028) % 1.0;
      earthUniforms.uCloudOffset.value = cloudOffset;
      cloudUniforms.uCloudOffset.value = cloudOffset;

      // Animate beacon rings, OEM crystals, and streaming orbital cargo packets
      for (let i = 0; i < animatedRings.length; i++) {
        const r = animatedRings[i];
        const pulse = 0.5 + 0.5 * Math.sin(elapsed * (r.selected ? 3.6 : 2.2) + r.phase);
        const s = r.active ? (0.94 + pulse * (r.selected ? 0.36 : 0.24)) : 0.96;
        r.mesh.scale.set(s, s, 1);
        r.mat.opacity = r.active ? (0.34 + (1.0 - pulse) * 0.54) : 0.32;
      }

      for (let i = 0; i < animatedOems.length; i++) {
        const o = animatedOems[i];
        const bob = Math.sin(elapsed * 2.4 + o.phase) * 0.004;
        o.mesh.position.copy(o.normal).multiplyScalar(o.baseDist + bob);
        o.mesh.rotation.y = elapsed * 1.4 + o.phase;
        o.mesh.rotation.x = Math.sin(elapsed + o.phase) * 0.3;
      }

      for (let i = 0; i < animatedPackets.length; i++) {
        const pk = animatedPackets[i];
        const t = (pk.phase + elapsed * pk.speed) % 1.0;
        const pos = pk.curve.getPointAt(t);
        pk.mesh.position.copy(pos);
        const edgeFade = Math.sin(Math.PI * t);
        pk.mesh.scale.setScalar(0.55 + 0.65 * edgeFade);
      }

      renderer.render(scene, camera);
      updateProjectedLabels();

      lastDebugStats = {
        activeInstances: activeInstanceCount,
        mounted: true,
        focusedPlantId: camState.focusedPlantId,
        camLat: Number(camState.lat.toFixed(2)),
        camLon: Number((((camState.lon + 180) % 360 + 360) % 360 - 180).toFixed(2)),
        camDist: Number(camState.dist.toFixed(2)),
        fps: currentFps,
        texturesLoaded: texturesLoadedCount,
        rendererInfo: renderer.info ? {
          geometries: renderer.info.memory.geometries,
          textures: renderer.info.memory.textures
        } : null
      };
    }

    activeInstanceCount += 1;
    rafId = requestAnimationFrame(tick);

    function dispose() {
      if (disposed) return;
      disposed = true;
      activeInstanceCount = Math.max(0, activeInstanceCount - 1);

      if (rafId != null) {
        cancelAnimationFrame(rafId);
        rafId = null;
      }
      if (resizeObserver) {
        resizeObserver.disconnect();
        resizeObserver = null;
      }
      window.removeEventListener("resize", syncSize);
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("pointerup", onPointerUp);
      window.removeEventListener("pointercancel", onPointerUp);
      renderer.domElement.removeEventListener("pointerdown", onPointerDown);

      clearNetworkOverlays();

      for (let i = 0; i < ownedGeometries.length; i++) {
        ownedGeometries[i].dispose();
      }
      for (let i = 0; i < ownedMaterials.length; i++) {
        ownedMaterials[i].dispose();
      }
      for (let i = 0; i < ownedTextures.length; i++) {
        ownedTextures[i].dispose();
      }
      ownedGeometries.length = 0;
      ownedMaterials.length = 0;
      ownedTextures.length = 0;

      if (renderer.renderLists && renderer.renderLists.dispose) {
        renderer.renderLists.dispose();
      }
      if (renderer.forceContextLoss) {
        try { renderer.forceContextLoss(); } catch (_err) {}
      }
      renderer.dispose();

      if (containerEl) {
        containerEl.innerHTML = "";
      }

      lastDebugStats = {
        activeInstances: activeInstanceCount,
        mounted: false,
        focusedPlantId: null,
        camLat: OVERVIEW_VIEW.lat,
        camLon: OVERVIEW_VIEW.lon,
        camDist: OVERVIEW_VIEW.dist,
        fps: 0,
        texturesLoaded: 0,
        rendererInfo: null
      };
    }

    return {
      updateState: updateState,
      focusPlant: focusPlant,
      focusOverview: focusOverview,
      resize: syncSize,
      dispose: dispose,
      isDisposed: function () { return disposed; },
      getCameraState: function () {
        return {
          lat: camState.lat,
          lon: camState.lon,
          dist: camState.dist,
          targetLat: camState.targetLat,
          targetLon: camState.targetLon,
          targetDist: camState.targetDist,
          focusedPlantId: camState.focusedPlantId
        };
      }
    };
  }

  return {
    EARTH_RADIUS: EARTH_RADIUS,
    TEXTURE_PATHS: TEXTURE_PATHS,
    PLANT_GEO_COORDS: PLANT_GEO_COORDS,
    OEM_GEO_COORDS: OEM_GEO_COORDS,
    OVERVIEW_VIEW: OVERVIEW_VIEW,
    latLonToVec3: latLonToVec3,
    shortestLonDelta: shortestLonDelta,
    buildGreatCircleArcPoints: buildGreatCircleArcPoints,
    mount: createGlobeInstance,
    getActiveInstanceCount: function () { return activeInstanceCount; },
    getDebugStats: function () { return Object.assign({}, lastDebugStats); }
  };
});
