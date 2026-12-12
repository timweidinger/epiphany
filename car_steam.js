// Coolant steam pouring out of a hot engine: progresses from faint curling hood-gap wisps (low intensity) to dense,
// billowing layered radiator plumes rising across the windshield (high intensity). Soft, alpha-blended puffs with
// varied scales, curling rotation, wind shear and overcast daylight scattering. Raster only; the path tracer skips it.
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.EPIPHANY_CAR_STEAM = factory();
})(typeof globalThis !== "undefined" ? globalThis : window, function () {
  "use strict";

  const DEFAULTS = Object.freeze({
    count: 300,
    // The hood and grille around car_steam_emitter, in the emitter's frame (x across the car, y up, +z toward the
    // windshield), measured from garage_car.glb: the emitter sits 0.10 m right of the car's center line.
    seamCenterX: -0.10,
    hoodHalfWidth: 0.70,
    hoodLength: 1.06,
    hoodRise: 0.21,            // the hood's back edge is this much higher than its front seam
    grille: { halfWidth: 0.39, y: -0.11, z: -0.09 },
    sources: [0.44, 0.32, 0.24], // shares of puffs from the front seam, the grille and the two side seams
    speed: 0.62,               // m/s at the openings
    life: [1.5, 3.0],          // seconds
    size: [0.07, 0.86],        // base puff diameter at birth and at death, meters (scaled per layer and intensity)
    rise: 0.78,                // buoyant acceleration, m/s^2 (scaled by layer and intensity)
    drag: 0.82,                // 1/s: lets plumes roll off the hood and surge up across the windshield
    wind: [0.22, 0, 0.14],     // world m/s gentle crosswind and cowl airflow shear
    albedo: 0.90,              // overcast daylight scattering albedo
    density: 0.25              // peak opacity of one puff; overlapping layers build the dense boiling core
  });

  // Layer specs: 0 = curling hood-gap wisps (active early), 1 = mid radiator plumes, 2 = tall upper billowing clouds.
  const LAYERS = Object.freeze([
    Object.freeze({ share: 0.42, minI: 0.02, fullI: 0.26, size: 0.66, rise: 0.86, life: 0.92, density: 1.08 }),
    Object.freeze({ share: 0.36, minI: 0.22, fullI: 0.72, size: 1.04, rise: 1.28, life: 1.05, density: 1.08 }),
    Object.freeze({ share: 0.22, minI: 0.44, fullI: 0.96, size: 1.56, rise: 1.82, life: 1.24, density: 0.88 })
  ]);

  function smoothstep(edge0, edge1, x) {
    const t = Math.max(0, Math.min(1, (x - edge0) / Math.max(1e-6, edge1 - edge0)));
    return t * t * (3 - 2 * t);
  }

  function layerGate(layerIdx, intensity) {
    if (intensity <= 0) return 0;
    const spec = LAYERS[layerIdx] || LAYERS[0];
    return smoothstep(spec.minI, spec.fullI, intensity);
  }

  // Deterministic random numbers, so a capture after prewarm(seconds) always shows the same plume.
  function rng(seed) {
    let s = seed >>> 0;
    return function () {
      s = (s + 0x6d2b79f5) >>> 0;
      let t = s;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // Biased vent placement along the hood seam so plumes form organic billowing columns instead of a flat bar.
  function ventU(rand, layerIdx) {
    if (layerIdx === 0 && rand() < 0.45) return rand() * 2 - 1;
    const pick = rand();
    const center = pick < 0.42 ? -0.28 : pick < 0.78 ? 0.22 : -0.02;
    const spread = layerIdx === 2 ? 0.34 : 0.46;
    const g = (rand() + rand() - 1) * spread;
    return Math.max(-0.98, Math.min(0.98, center + g));
  }

  // The particle state, independent of three.js so it can be tested in node. frame holds the emitter's origin and
  // local axes in world space.
  function createSim(opts) {
    const o = Object.assign({}, DEFAULTS, opts || {});
    const rand = rng(o.seed || 7);
    const n = o.count;
    const pos = new Float32Array(n * 3), vel = new Float32Array(n * 3);
    const age = new Float32Array(n), life = new Float32Array(n), seed = new Float32Array(n);
    const layer = new Uint8Array(n);
    const scaleJitter = new Float32Array(n);
    let intensity = 1;
    const frame = { origin: [0, 0, 0], axisX: [1, 0, 0], axisY: [0, 1, 0], axisZ: [0, 0, 1], emitterVel: [0, 0, 0] };

    for (let i = 0; i < n; i++) {
      const f = i / n;
      layer[i] = f < LAYERS[0].share ? 0 : (f < LAYERS[0].share + LAYERS[1].share ? 1 : 2);
      scaleJitter[i] = 0.74 + 0.52 * rand();
    }

    // Each puff starts at one opening, in emitter-local meters, with a local velocity: the front seam pushes steam
    // up and back along the hood, the grille pushes it forward and up, the side seams curl out over the fenders.
    function spawn(i) {
      const spec = LAYERS[layer[i]];
      const r = rand();
      const sp = o.speed * (0.65 + 0.7 * rand()) * (0.65 + 0.55 * intensity) * (layer[i] === 2 ? 1.25 : 1.0);
      let lp, lv;
      if (r < o.sources[0]) {
        const u = ventU(rand, layer[i]);
        lp = [o.seamCenterX + u * o.hoodHalfWidth, 0, 0];
        lv = [u * 0.16, 0.52 + 0.35 * layer[i], 0.85];
      } else if (r < o.sources[0] + o.sources[1]) {
        const u = ventU(rand, layer[i]);
        lp = [o.seamCenterX + u * o.grille.halfWidth, o.grille.y, o.grille.z];
        lv = [u * 0.14, 0.95 + 0.3 * layer[i], -0.45];
      } else {
        const u = rand() * 2 - 1;
        const side = u < 0 ? -1 : 1, s = Math.abs(u);
        lp = [o.seamCenterX + side * o.hoodHalfWidth, o.hoodRise * s, o.hoodLength * s];
        lv = [side * 0.85, 0.62 + 0.2 * layer[i], 0.18];
      }
      const ev = frame.emitterVel || [0, 0, 0];
      const eSpeed = Math.hypot(ev[0], ev[1], ev[2]);
      const moveK = eSpeed > 0.5 ? Math.min(1, eSpeed / 14.0) : 0;
      if (moveK > 0) {
        // On a moving car, hood-seam steam rides the aerodynamic slipstream up and over the windshield wipers
        // rather than getting left behind below the hood line in a tenth of a second.
        if (layer[i] === 0 && r < o.sources[0] + o.sources[1] && rand() < 0.42) {
          const u = ventU(rand, 0);
          lp = [o.seamCenterX + u * (o.hoodHalfWidth * 0.88), o.hoodRise * (0.78 + 0.22 * rand()), o.hoodLength * (0.74 + 0.24 * rand())];
          lv = [u * 0.14, 0.85 + 0.45 * moveK, 0.55 + 0.35 * moveK];
        } else {
          lv[1] += 0.52 * moveK;
          lv[2] += 0.42 * moveK;
        }
      }
      const carry = moveK > 0 ? (0.94 - 0.05 * rand()) : 0;
      for (let k = 0; k < 3; k++) {
        pos[i * 3 + k] = frame.origin[k] + frame.axisX[k] * lp[0] + frame.axisY[k] * lp[1] + frame.axisZ[k] * lp[2];
        vel[i * 3 + k] = ev[k] * carry + sp * (frame.axisX[k] * lv[0] + frame.axisY[k] * lv[1] + frame.axisZ[k] * lv[2]) + (rand() - 0.5) * 0.16;
      }
      age[i] = 0;
      life[i] = (o.life[0] + (o.life[1] - o.life[0]) * rand()) * spec.life;
      seed[i] = rand();
    }

    // Births are staggered over one lifetime so the plume is continuous from the first frame.
    function reset() {
      for (let i = 0; i < n; i++) {
        spawn(i);
        age[i] = -life[i] * (i / n);
      }
    }

    function step(dt) {
      const damp = Math.exp(-o.drag * dt);
      const heatLift = 0.56 + 0.82 * intensity;
      const ev = frame.emitterVel || [0, 0, 0];
      const eSpeed = Math.hypot(ev[0], ev[1], ev[2]);
      const moveK = eSpeed > 0.5 ? Math.min(1, eSpeed / 14.0) : 0;
      const slipTargetX = ev[0] * 0.86;
      const slipTargetZ = ev[2] * 0.86;
      for (let i = 0; i < n; i++) {
        const prevAge = age[i];
        age[i] += dt;
        if (age[i] < 0) continue;
        if (prevAge < 0 || age[i] >= life[i]) { spawn(i); continue; }
        const t = age[i];
        const spec = LAYERS[layer[i]];
        const x = Math.min(1, t / Math.max(1e-4, life[i]));
        // Dual-frequency seeded curl + gentle height-dependent wind shear so columns weave organically.
        const sw1 = 0.28 * Math.sin(t * 1.85 + seed[i] * 42.0);
        const sw2 = 0.16 * Math.cos(t * 3.7 + seed[i] * 91.0);
        const shear = 0.45 + 1.15 * x;
        vel[i * 3] = vel[i * 3] * damp + (slipTargetX + o.wind[0] * shear + sw1 + sw2) * (1 - damp);
        // Buoyancy accelerates shortly after leaving the hood gap so steam rolls briefly then billows upward.
        const lift = smoothstep(moveK > 0 ? 0.02 : 0.06, moveK > 0 ? 0.22 : 0.42, t);
        vel[i * 3 + 1] = vel[i * 3 + 1] * damp + o.rise * spec.rise * heatLift * lift * (1 + 0.45 * moveK) * dt;
        vel[i * 3 + 2] = vel[i * 3 + 2] * damp + (slipTargetZ + o.wind[2] * shear + 0.55 * sw1 - 0.35 * sw2) * (1 - damp);
        for (let k = 0; k < 3; k++) pos[i * 3 + k] += vel[i * 3 + k] * dt;
      }
    }

    // Per-puff opacity: progressive by layer gate, quick fade-in at the opening, soft wispy tail as it expands.
    function opacity(i) {
      if (age[i] < 0 || intensity <= 0) return 0;
      const spec = LAYERS[layer[i]];
      const gate = layerGate(layer[i], intensity);
      if (gate <= 0) return 0;
      const x = Math.min(1, age[i] / Math.max(1e-4, life[i]));
      const fadeIn = smoothstep(0, 0.05, x);
      const fadeOut = Math.pow(1 - x, 2.15);
      // Early wisps remain clearly legible above the wipers while high intensity builds dense radiator plumes.
      const iCurve = 0.44 + 0.56 * Math.pow(intensity, 0.75);
      return o.density * spec.density * gate * iCurve * fadeIn * fadeOut;
    }

    function size(i) {
      const spec = LAYERS[layer[i]];
      const x = Math.min(1, Math.max(0, age[i]) / Math.max(1e-4, life[i]));
      const iScale = 0.62 + 0.46 * intensity;
      const base = o.size[0] + (o.size[1] - o.size[0]) * Math.pow(x, 0.58);
      return base * spec.size * iScale * scaleJitter[i];
    }

    reset();
    return {
      options: o, frame: frame, pos: pos, age: age, life: life, seed: seed, layer: layer, count: n,
      step: step, reset: reset, opacity: opacity, size: size,
      setIntensity: function (v) { intensity = Math.max(0, Math.min(1, v)); },
      intensity: function () { return intensity; }
    };
  }

  const VERT = [
    "attribute vec3 aCenter;",
    "attribute vec4 aPuff;", // x size, y opacity, z seed, w ageFrac
    "varying vec2 vUv;",
    "varying vec4 vPuff;",
    "void main() {",
    "  vUv = uv;",
    "  vPuff = aPuff;",
    "  vec4 mv = viewMatrix * vec4(aCenter, 1.0);",
    "  mv.xy += position.xy * aPuff.x;",
    "  gl_Position = projectionMatrix * mv;",
    "}"
  ].join("\n");

  const FRAG = [
    "uniform vec3 uLight;",
    "uniform float uTime;",
    "varying vec2 vUv;",
    "varying vec4 vPuff;",
    "float h(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }",
    "float n2(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);",
    "  return mix(mix(h(i), h(i + vec2(1.0, 0.0)), f.x), mix(h(i + vec2(0.0, 1.0)), h(i + vec2(1.0, 1.0)), f.x), f.y); }",
    "float fbm(vec2 p) {",
    "  return 0.52 * n2(p) + 0.30 * n2(p * 2.15 + 5.1) + 0.18 * n2(p * 4.6 + 11.3);",
    "}",
    "void main() {",
    "  vec2 p = vUv * 2.0 - 1.0;",
    "  float r = length(p);",
    "  if (r > 1.0) discard;",
    "  float seed = vPuff.z;",
    "  float age = vPuff.w;",
    // Slow seeded rotation so adjacent puffs roll and curl instead of sliding in lockstep.
    "  float dir = seed > 0.5 ? 1.0 : -1.0;",
    "  float ang = seed * 6.28318 + dir * (age * 1.55 + uTime * 0.18);",
    "  float ca = cos(ang), sa = sin(ang);",
    "  vec2 rp = vec2(p.x * ca - p.y * sa, p.x * sa + p.y * ca);",
    "  vec2 baseQ = rp * mix(1.85, 1.35, age) + vec2(seed * 19.3, seed * 37.7 - uTime * 0.22);",
    "  vec2 warp = vec2(n2(baseQ * 0.9 + 3.1) - 0.5, n2(baseQ * 0.9 + 14.7) - 0.5) * 0.55;",
    "  float billow = fbm(baseQ + warp);",
    // Soft radial falloff carved by multi-octave billow noise: tighter curls when young, softer vapor as it disperses.
    "  float edgeSoft = mix(0.20, 0.42, age);",
    "  float radial = smoothstep(0.98, edgeSoft, r + 0.58 * (billow - 0.48));",
    "  float wisp = smoothstep(0.18, 0.72, billow);",
    "  float puff = radial * mix(0.45, 1.0, wisp);",
    "  float a = vPuff.y * puff;",
    "  if (a < 0.002) discard;",
    // Overcast daylight scattering: luminous cool-white upper crests, softly shadowed undersides, silver-lined thin edges.
    "  float up = clamp(0.5 + 0.52 * p.y + 0.16 * p.x, 0.0, 1.0);",
    "  float crest = clamp(up * 0.72 + billow * 0.28, 0.0, 1.0);",
    "  vec3 shadeTint = mix(vec3(0.72, 0.75, 0.79), vec3(1.06, 1.07, 1.05), crest);",
    "  float rimScatter = smoothstep(0.65, 0.08, puff) * (0.12 + 0.10 * up);",
    "  vec3 col = uLight * shadeTint * mix(1.0, 0.86, puff) + uLight * rimScatter;",
    "  gl_FragColor = vec4(col * a, a);",
    "  #include <colorspace_fragment>",
    "}"
  ].join("\n");

  // The three.js side: one instanced billboard mesh driven by the sim. emitter is the car_steam_emitter Object3D;
  // its world matrix gives the seam's position and orientation each frame, so the plume follows the car.
  function createCarSteam(THREE, opts) {
    const o = Object.assign({}, DEFAULTS, opts || {});
    const sim = createSim(o);
    const emitter = o.emitter;
    const n = sim.count;
    const geo = new THREE.InstancedBufferGeometry();
    const quad = new THREE.PlaneGeometry(1, 1);
    geo.index = quad.index;
    geo.setAttribute("position", quad.attributes.position);
    geo.setAttribute("uv", quad.attributes.uv);
    const center = new THREE.InstancedBufferAttribute(new Float32Array(n * 3), 3);
    const puff = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4);
    center.setUsage(THREE.DynamicDrawUsage);
    puff.setUsage(THREE.DynamicDrawUsage);
    geo.setAttribute("aCenter", center);
    geo.setAttribute("aPuff", puff);
    geo.instanceCount = n;

    // uLight is the light the steam scatters toward the camera: albedo times the surrounding illuminance in scene
    // units. The scene that owns the steam sets it with setLight to match its sky and exposure.
    const mat = new THREE.ShaderMaterial({
      name: "car_steam",
      vertexShader: VERT,
      fragmentShader: FRAG,
      uniforms: { uLight: { value: new THREE.Color(1, 1, 1).multiplyScalar(o.albedo) }, uTime: { value: 0 } },
      transparent: true,
      depthWrite: false,
      blending: THREE.CustomBlending,
      blendSrc: THREE.OneFactor,
      blendDst: THREE.OneMinusSrcAlphaFactor
    });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.name = "car_steam";
    mesh.frustumCulled = false;
    mesh.renderOrder = 10;
    mesh.userData.ptIgnore = true;

    const m = new THREE.Vector3(), ax = new THREE.Vector3(), ay = new THREE.Vector3(), az = new THREE.Vector3();
    const prevOrigin = new THREE.Vector3();
    let hasPrevOrigin = false;
    const camPos = new THREE.Vector3();
    const order = new Array(n).fill(0).map(function (_, i) { return i; });
    const dist = new Float32Array(n);
    let elapsed = 0;

    function readFrame(dt) {
      if (!emitter) return;
      emitter.updateWorldMatrix(true, false);
      m.setFromMatrixPosition(emitter.matrixWorld);
      ax.set(1, 0, 0).transformDirection(emitter.matrixWorld);
      ay.set(0, 1, 0).transformDirection(emitter.matrixWorld);
      az.set(0, 0, 1).transformDirection(emitter.matrixWorld);
      if (hasPrevOrigin && dt && dt > 1e-4) {
        const dx = m.x - prevOrigin.x, dy = m.y - prevOrigin.y, dz = m.z - prevOrigin.z;
        const stepDist = Math.hypot(dx, dy, dz);
        if (stepDist < 4.0) {
          sim.frame.emitterVel = [dx / dt, dy / dt, dz / dt];
        } else {
          sim.frame.emitterVel = [0, 0, 0];
        }
      } else {
        sim.frame.emitterVel = [0, 0, 0];
      }
      prevOrigin.copy(m);
      hasPrevOrigin = true;
      sim.frame.origin = [m.x, m.y, m.z];
      sim.frame.axisX = [ax.x, ax.y, ax.z];
      sim.frame.axisY = [ay.x, ay.y, ay.z];
      sim.frame.axisZ = [az.x, az.y, az.z];
    }

    // Writes the puffs back to front from the camera, so the alpha blending composites correctly.
    function upload(camera) {
      if (camera) camPos.setFromMatrixPosition(camera.matrixWorld);
      for (let i = 0; i < n; i++) {
        const dx = sim.pos[i * 3] - camPos.x, dy = sim.pos[i * 3 + 1] - camPos.y, dz = sim.pos[i * 3 + 2] - camPos.z;
        dist[i] = dx * dx + dy * dy + dz * dz;
      }
      order.sort(function (a, b) { return dist[b] - dist[a]; });
      for (let k = 0; k < n; k++) {
        const i = order[k];
        center.array[k * 3] = sim.pos[i * 3];
        center.array[k * 3 + 1] = sim.pos[i * 3 + 1];
        center.array[k * 3 + 2] = sim.pos[i * 3 + 2];
        puff.array[k * 4] = sim.size(i);
        puff.array[k * 4 + 1] = sim.opacity(i);
        puff.array[k * 4 + 2] = sim.seed[i];
        puff.array[k * 4 + 3] = Math.min(1, Math.max(0, sim.age[i]) / Math.max(1e-4, sim.life[i]));
      }
      center.needsUpdate = true;
      puff.needsUpdate = true;
    }

    function update(dt, camera) {
      const d = Math.min(Math.max(dt || 0, 0), 0.1);
      elapsed += d;
      mat.uniforms.uTime.value = elapsed;
      readFrame(d);
      sim.step(d);
      upload(camera);
    }

    // Runs the plume forward without rendering, so the first frame shows it fully developed.
    function prewarm(seconds, camera) {
      hasPrevOrigin = false;
      readFrame(0);
      sim.reset();
      for (let t = 0; t < seconds; t += 1 / 30) sim.step(1 / 30);
      upload(camera);
    }

    readFrame(0);
    sim.reset();
    upload(null);
    return {
      object: mesh,
      update: update,
      prewarm: prewarm,
      setIntensity: function (v) { sim.setIntensity(v); },
      setLight: function (r, g, b) { mat.uniforms.uLight.value.setRGB(r * o.albedo, g * o.albedo, b * o.albedo); },
      dispose: function () { geo.dispose(); quad.dispose(); mat.dispose(); if (mesh.parent) mesh.parent.remove(mesh); }
    };
  }

  return { createCarSteam: createCarSteam, createSim: createSim, DEFAULTS: DEFAULTS, LAYERS: LAYERS, layerGate: layerGate };
});
