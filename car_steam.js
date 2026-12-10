// Coolant steam pouring out of a hot engine: from the grille and the hood's front and side seams, rolling along the
// hood before it lifts off. Soft, alpha-blended puffs that leave the openings fast, slow down, widen and drift up, lit only by the light around them (an overcast sky by default): white-gray, thick
// near the seam and thinning to nothing within a couple of meters. Raster only; the path tracer skips it.
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.EPIPHANY_CAR_STEAM = factory();
})(typeof globalThis !== "undefined" ? globalThis : window, function () {
  "use strict";

  const DEFAULTS = Object.freeze({
    count: 220,
    // The hood and grille around car_steam_emitter, in the emitter's frame (x across the car, y up, +z toward the
    // windshield), measured from garage_car.glb: the emitter sits 0.10 m right of the car's center line.
    seamCenterX: -0.10,
    hoodHalfWidth: 0.70,
    hoodLength: 1.06,
    hoodRise: 0.21,            // the hood's back edge is this much higher than its front seam
    grille: { halfWidth: 0.39, y: -0.11, z: -0.09 },
    sources: [0.4, 0.3, 0.3],  // shares of puffs from the front seam, the grille and the two side seams
    speed: 0.5,                // m/s at the openings
    life: [1.4, 2.6],          // seconds
    size: [0.08, 0.62],        // puff diameter at birth and at death, meters
    rise: 0.35,                // buoyant acceleration, m/s^2
    drag: 0.9,                 // 1/s: low enough that steam rolls along the hood for a few tenths of a meter
    wind: [0.15, 0, 0.05],     // world m/s
    albedo: 0.82,              // steam is bright but not paper white
    density: 0.22              // peak opacity of one puff; overlapping puffs make the dense core
  });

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

  // The particle state, independent of three.js so it can be tested in node. frame holds the emitter's origin and
  // local axes in world space.
  function createSim(opts) {
    const o = Object.assign({}, DEFAULTS, opts || {});
    const rand = rng(o.seed || 7);
    const n = o.count;
    const pos = new Float32Array(n * 3), vel = new Float32Array(n * 3);
    const age = new Float32Array(n), life = new Float32Array(n), seed = new Float32Array(n);
    let intensity = 1;
    const frame = { origin: [0, 0, 0], axisX: [1, 0, 0], axisY: [0, 1, 0], axisZ: [0, 0, 1] };

    // Each puff starts at one opening, in emitter-local meters, with a local velocity: the front seam pushes steam
    // back along the hood, the grille pushes it forward and up, the side seams push it out over the fenders.
    function spawn(i) {
      const r = rand(), u = rand() * 2 - 1, sp = o.speed * (0.7 + 0.6 * rand());
      let lp, lv;
      if (r < o.sources[0]) {
        lp = [o.seamCenterX + u * o.hoodHalfWidth, 0, 0];
        lv = [0, 0.35, 1];
      } else if (r < o.sources[0] + o.sources[1]) {
        lp = [o.seamCenterX + u * o.grille.halfWidth, o.grille.y, o.grille.z];
        lv = [0, 0.8, -0.6];
      } else {
        const side = u < 0 ? -1 : 1, s = Math.abs(u);
        lp = [o.seamCenterX + side * o.hoodHalfWidth, o.hoodRise * s, o.hoodLength * s];
        lv = [side, 0.5, 0.1];
      }
      for (let k = 0; k < 3; k++) {
        pos[i * 3 + k] = frame.origin[k] + frame.axisX[k] * lp[0] + frame.axisY[k] * lp[1] + frame.axisZ[k] * lp[2];
        vel[i * 3 + k] = sp * (frame.axisX[k] * lv[0] + frame.axisY[k] * lv[1] + frame.axisZ[k] * lv[2]) + (rand() - 0.5) * 0.12;
      }
      age[i] = 0;
      life[i] = o.life[0] + (o.life[1] - o.life[0]) * rand();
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
      for (let i = 0; i < n; i++) {
        age[i] += dt;
        if (age[i] < 0) continue;
        if (age[i] >= life[i]) { spawn(i); continue; }
        const t = age[i];
        // A slow, seeded swirl so neighboring puffs do not move in lockstep.
        const sw = 0.25 * Math.sin(t * 1.7 + seed[i] * 40.0);
        vel[i * 3] = vel[i * 3] * damp + (o.wind[0] + sw) * (1 - damp);
        // Buoyancy takes hold once the steam has left the hot surface, so it rolls first and rises after.
        const lift = Math.min(1, Math.max(0, (t - 0.15) / 0.5));
        vel[i * 3 + 1] = vel[i * 3 + 1] * damp + o.rise * lift * dt;
        vel[i * 3 + 2] = vel[i * 3 + 2] * damp + (o.wind[2] + 0.6 * sw) * (1 - damp);
        for (let k = 0; k < 3; k++) pos[i * 3 + k] += vel[i * 3 + k] * dt;
      }
    }

    // Per-puff opacity: a quick fade-in at the seam, then a long thinning as it spreads.
    function opacity(i) {
      if (age[i] < 0 || intensity <= 0) return 0;
      const x = age[i] / life[i];
      return o.density * intensity * Math.min(1, x / 0.06) * Math.pow(1 - x, 2.4);
    }
    function size(i) {
      const x = Math.max(0, age[i]) / life[i];
      return o.size[0] + (o.size[1] - o.size[0]) * Math.sqrt(x);
    }

    reset();
    return {
      options: o, frame: frame, pos: pos, age: age, life: life, seed: seed, count: n,
      step: step, reset: reset, opacity: opacity, size: size,
      setIntensity: function (v) { intensity = Math.max(0, Math.min(1, v)); },
      intensity: function () { return intensity; }
    };
  }

  const VERT = [
    "attribute vec3 aCenter;",
    "attribute vec3 aPuff;", // x size, y opacity, z seed
    "varying vec2 vUv;",
    "varying vec2 vPuff;",
    "varying float vSeed;",
    "void main() {",
    "  vUv = uv;",
    "  vPuff = aPuff.xy;",
    "  vSeed = aPuff.z;",
    "  vec4 mv = viewMatrix * vec4(aCenter, 1.0);",
    "  mv.xy += position.xy * aPuff.x;",
    "  gl_Position = projectionMatrix * mv;",
    "}"
  ].join("\n");

  const FRAG = [
    "uniform vec3 uLight;",
    "uniform float uTime;",
    "varying vec2 vUv;",
    "varying vec2 vPuff;",
    "varying float vSeed;",
    "float h(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }",
    "float n2(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);",
    "  return mix(mix(h(i), h(i + vec2(1.0, 0.0)), f.x), mix(h(i + vec2(0.0, 1.0)), h(i + vec2(1.0, 1.0)), f.x), f.y); }",
    "void main() {",
    "  vec2 p = vUv * 2.0 - 1.0;",
    "  float r = length(p);",
    "  if (r > 1.0) discard;",
    "  vec2 q = p * 1.6 + vec2(vSeed * 17.0, vSeed * 31.0 - uTime * 0.15);",
    "  float billow = 0.55 * n2(q) + 0.3 * n2(q * 2.3 + 5.1) + 0.15 * n2(q * 5.2 + 9.7);",
    // Wispy, eroded edges: the noise cuts into the puff instead of only bending its outline.
    "  float puff = smoothstep(0.95, 0.05, r + 0.8 * (billow - 0.5)) * smoothstep(0.25, 0.65, billow);",
    "  float a = vPuff.y * puff;",
    "  if (a < 0.002) discard;",
    // Lit from above (the sky or the ceiling lights): the upper side of each puff is bright, its underside is in
    // the plume's own shadow, and thick cores scatter less toward the viewer than thin edges.
    "  float up = 0.5 + 0.5 * p.y;",
    "  vec3 col = uLight * mix(0.45, 1.0, up) * mix(1.0, 0.75, puff);",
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
    const puff = new THREE.InstancedBufferAttribute(new Float32Array(n * 3), 3);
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
    const camPos = new THREE.Vector3();
    const order = new Array(n).fill(0).map(function (_, i) { return i; });
    const dist = new Float32Array(n);
    let elapsed = 0;

    function readFrame() {
      if (!emitter) return;
      emitter.updateWorldMatrix(true, false);
      m.setFromMatrixPosition(emitter.matrixWorld);
      ax.set(1, 0, 0).transformDirection(emitter.matrixWorld);
      ay.set(0, 1, 0).transformDirection(emitter.matrixWorld);
      az.set(0, 0, 1).transformDirection(emitter.matrixWorld);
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
        puff.array[k * 3] = sim.size(i);
        puff.array[k * 3 + 1] = sim.opacity(i);
        puff.array[k * 3 + 2] = sim.seed[i];
      }
      center.needsUpdate = true;
      puff.needsUpdate = true;
    }

    function update(dt, camera) {
      const d = Math.min(Math.max(dt || 0, 0), 0.1);
      elapsed += d;
      mat.uniforms.uTime.value = elapsed;
      readFrame();
      sim.step(d);
      upload(camera);
    }

    // Runs the plume forward without rendering, so the first frame shows it fully developed.
    function prewarm(seconds, camera) {
      readFrame();
      sim.reset();
      for (let t = 0; t < seconds; t += 1 / 30) sim.step(1 / 30);
      upload(camera);
    }

    readFrame();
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

  return { createCarSteam: createCarSteam, createSim: createSim, DEFAULTS: DEFAULTS };
});
