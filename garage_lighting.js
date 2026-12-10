// Act 1 garage lighting: every direct light comes from a visible source (the overhead shop fixture, the
// bench lamp, the window), with soft shadows that ground props. game.html builds the lights; this file
// places, shadows and balances them, and re-balances after each time-of-day change.
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.EPIPHANY_GARAGE_LIGHTING = factory();
})(typeof globalThis !== "undefined" ? globalThis : window, function () {
  "use strict";

  const SHOP_FIXTURE = [0.0, 2.50, -1.35];

  // The baked Cycles lightmap and the environment map lit every surface evenly from everywhere; both are
  // scaled down so the fixture, the lamp and the window carry the light. The path tracer uses 0.26.
  const LIGHTMAP_SCALE = 0.4;

  // Intensities per time of day. Unlisted lights keep game.html's values.
  const BALANCE = {
    night: {
      environment: 0.32, overheadKey: 12.0, edisonLight: 1.6, lampBounceLight: 0.16, shelfAccentLight: 0.0,
      bayShelfFill: 0.0, engineBayBounce: 0.30, hoodUnderBounce: 0.45, dynoBenchKey: 0.0, hemiLight: 0.10
    },
    // Dawn: the room is dim and lit mostly by cool sky through the window; a low sun lays one bright warm patch.
    morning: {
      environment: 0.45, overheadKey: 2.0, edisonLight: 0.5, lampBounceLight: 0.12, shelfAccentLight: 0.0,
      bayShelfFill: 0.0, engineBayBounce: 0.25, hoodUnderBounce: 0.35, dynoBenchKey: 0.0, hemiLight: 0.22, windowLight: 14.0
    }
  };

  // Morning sun is a warm beam in a cool, dim room, not an amber wash over everything.
  const MORNING_COLORS = { windowLight: 0xffd9a8, dawnDoorLight: 0xffd2a8, hemiLight: 0xbccbe0, hemiGround: 0x2a2621 };

  // The low sun enters through the shell's west window (center below) and lands on the back wall right of the
  // bench, where the player sees it from the bench and the dyno.
  const WINDOW_CENTER = [-3.5, 1.65, 0.45];
  const SUN_PATCH = [0.9, 1.0, -3.0];
  const DAWN_BACKPLATE = "assets/backplates/garage_window_dawn.jpg";

  function install(opts) {
    const L = opts.lights;
    const lookdev = opts.lookdev;
    const key = L.bayWarmLight;
    const shadow = function (light, size, o) {
      if (lookdev && lookdev.applyCleanShadowBias) lookdev.applyCleanShadowBias(light, size, o);
    };

    // The overhead twin-tube fixture: a wide, soft, downward key that casts the room's grounding shadows.
    key.position.set(SHOP_FIXTURE[0], SHOP_FIXTURE[1], SHOP_FIXTURE[2]);
    key.target.position.set(-0.55, 0.0, -1.55);
    key.target.updateMatrixWorld();
    key.color.setHex(0xfff1dc);
    key.angle = Math.PI * 0.36;
    key.penumbra = 1.0;
    key.decay = 2.0;
    key.distance = 0.0;
    shadow(key, 2048, { near: 0.25, far: 4.2, bias: -0.0004, normalBias: 0.02, radius: 7.0 });

    // The bench lamp: tighter shadows so parts on the mat sit on it.
    if (L.benchSpot) {
      L.benchSpot.decay = 2.0;
      L.benchSpot.distance = 0.0;
      L.benchSpot.penumbra = 0.85;
      shadow(L.benchSpot, 2048, { near: 0.08, far: 3.0, bias: -0.0003, normalBias: 0.01, radius: 3.2 });
    }

    const win = L.windowLight;
    const xyz = function (v) { return [v.x, v.y, v.z]; };
    const nightAim = win ? { pos: xyz(win.position), target: xyz(win.target.position) } : null;
    const sunDir = [SUN_PATCH[0] - WINDOW_CENTER[0], SUN_PATCH[1] - WINDOW_CENTER[1], SUN_PATCH[2] - WINDOW_CENTER[2]];
    const sunLen = Math.hypot(sunDir[0], sunDir[1], sunDir[2]);
    let beam = null, nightBeam = null;

    function aimSun(isMorning) {
      if (!win) return;
      const pos = isMorning ? WINDOW_CENTER.map(function (c, i) { return c - sunDir[i] / sunLen * 3.0; }) : nightAim.pos;
      const target = isMorning ? SUN_PATCH : nightAim.target;
      win.position.set(pos[0], pos[1], pos[2]);
      win.target.position.set(target[0], target[1], target[2]);
      win.target.updateMatrixWorld();
      if (!beam) return;
      if (!isMorning) {
        beam.position.copy(nightBeam.pos);
        beam.quaternion.copy(nightBeam.quat);
        beam.scale.copy(nightBeam.scale);
      } else {
        // The dust shaft runs from the window to the sun patch. Sun rays are parallel, so the cone is narrowed
        // to a gentle flare.
        beam.position.set(WINDOW_CENTER[0], WINDOW_CENTER[1], WINDOW_CENTER[2]);
        beam.quaternion.setFromUnitVectors(beam.up.clone().set(0, -1, 0), beam.up.clone().set(sunDir[0] / sunLen, sunDir[1] / sunLen, sunDir[2] / sunLen));
        beam.scale.set(0.7, sunLen / 3.6, 0.7);
      }
      beam.updateMatrixWorld();
    }

    function apply(isMorning) {
      aimSun(isMorning);
      if (exterior) exterior.setTime(isMorning);
      const bal = isMorning ? BALANCE.morning : BALANCE.night;
      key.intensity = bal.overheadKey;
      if (opts.scene) opts.scene.environmentIntensity = bal.environment;
      Object.keys(bal).forEach(function (name) {
        if (L[name]) L[name].intensity = bal[name];
      });
      if (isMorning) {
        if (L.windowLight) L.windowLight.color.setHex(MORNING_COLORS.windowLight);
        if (L.dawnDoorLight) L.dawnDoorLight.color.setHex(MORNING_COLORS.dawnDoorLight);
        if (L.hemiLight) {
          L.hemiLight.color.setHex(MORNING_COLORS.hemiLight);
          L.hemiLight.groundColor.setHex(MORNING_COLORS.hemiGround);
        }
      }
    }


    let exterior = null;
    let lastMorning = false;
    const applyAndRemember = function (isMorning) { lastMorning = !!isMorning; apply(lastMorning); };
    // Called once the shell GLB is in the scene: puts the outdoors behind its window glass.
    function attachShell(shellRoot) {
      if (exterior || !opts.THREE) return;
      exterior = createWindowExterior(opts.THREE, shellRoot);
      if (exterior) exterior.setTime(lastMorning);
      weatherBrick(shellRoot);
    }

    applyAndRemember(false);
    // The window's dust shaft is built after the lights; hand it over once it exists.
    function setWindowBeam(mesh) {
      beam = mesh;
      nightBeam = { pos: mesh.position.clone(), quat: mesh.quaternion.clone(), scale: mesh.scale.clone() };
      aimSun(lastMorning);
    }

    return { apply: applyAndRemember, attachShell: attachShell, setWindowBeam: setWindowBeam, key: key, lightMapScale: LIGHTMAP_SCALE };
  }

  // The shell's brick is one 1.4 m photo tile repeated about five times along each wall, so the repeat reads at a
  // glance. This adds variation that never repeats, in world space: a slow drift in color and roughness, damp and
  // dirt darkening toward the floor, whitish efflorescence on the brick just above the painted band, and faint
  // vertical streaks. It patches only the map and roughness chunks of the gw_brick materials.
  const BRICK_MATERIAL = /^gw_brick_(wall|painted_band)$/;
  const BRICK_NOISE = [
    "varying vec3 vBrickWorld;",
    "float brickHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }",
    "float brickNoise(vec2 p) {",
    "  vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);",
    "  return mix(mix(brickHash(i), brickHash(i + vec2(1.0, 0.0)), f.x), mix(brickHash(i + vec2(0.0, 1.0)), brickHash(i + vec2(1.0, 1.0)), f.x), f.y);",
    "}",
    "float brickFbm(vec2 p) { return 0.5 * brickNoise(p) + 0.3 * brickNoise(p * 2.1 + 3.7) + 0.2 * brickNoise(p * 4.3 + 9.1); }"
  ].join("\n");

  function weatherBrick(shellRoot) {
    const done = new Set();
    shellRoot.traverse(function (o) {
      const m = o.isMesh && o.material;
      if (!m || Array.isArray(m) || done.has(m) || !BRICK_MATERIAL.test(m.name || "")) return;
      done.add(m);
      const painted = /painted_band/.test(m.name) ? "1.0" : "0.0";
      m.onBeforeCompile = function (shader) {
        shader.vertexShader = shader.vertexShader
          .replace("#include <common>", "#include <common>\nvarying vec3 vBrickWorld;")
          .replace("#include <worldpos_vertex>", "#include <worldpos_vertex>\nvBrickWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;");
        shader.fragmentShader = shader.fragmentShader
          .replace("#include <common>", "#include <common>\n" + BRICK_NOISE)
          .replace("#include <map_fragment>", [
            "#include <map_fragment>",
            "vec2 bw = vec2(vBrickWorld.x + vBrickWorld.z, vBrickWorld.y);",
            "float bMacro = brickFbm(bw * 0.6);",
            "float bMid = brickFbm(bw * 2.3 + 5.0);",
            "diffuseColor.rgb *= mix(0.74, 1.02, bMacro) * mix(0.92, 1.03, bMid);",
            "diffuseColor.rgb *= mix(vec3(1.0), vec3(1.04, 0.97, 0.92), smoothstep(0.4, 0.8, brickFbm(bw * 0.35 + 11.0)));",
            "float bFloor = 1.0 - smoothstep(0.0, 0.55, vBrickWorld.y + 0.2 * (bMid - 0.5));",
            "diffuseColor.rgb *= 1.0 - 0.28 * bFloor;",
            "float bStreak = smoothstep(0.55, 0.85, brickFbm(vec2(bw.x * 7.0, bw.y * 0.45) + 2.0));",
            "diffuseColor.rgb *= 1.0 - 0.10 * bStreak;",
            "float bSalt = (1.0 - " + painted + ") * smoothstep(0.68, 0.84, brickFbm(bw * 1.6 + 7.0)) * (1.0 - smoothstep(1.2, 1.7, vBrickWorld.y));",
            "diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.58, 0.56, 0.52), 0.22 * bSalt);"
          ].join("\n"))
          .replace("#include <roughnessmap_fragment>", [
            "#include <roughnessmap_fragment>",
            "roughnessFactor = clamp(roughnessFactor * mix(0.9, 1.1, bMacro) + 0.12 * bSalt - 0.08 * bFloor, 0.0, 1.0);"
          ].join("\n"));
      };
      m.customProgramCacheKey = function () { return "gw_brick_weathered_" + painted; };
      m.needsUpdate = true;
    });
  }

  // The view out of the shell's window: a backplate 3 m outside the glass, so it shifts with the player's head as
  // a real view does. At dawn it is a CC0 photo of a backyard fence and trees under a dawn sky (see
  // assets/backplates/README.md), slightly softened and overexposed as through dirty glass from a dim room. At
  // night it is a dark sky with a faint sodium glow and black silhouettes. The shell's own window_backdrop, a
  // flat dark card 0.33 m behind the glass, is hidden so it does not block the view.
  function createWindowExterior(THREE, shellRoot) {
    let glass = null, backdrop = null;
    shellRoot.traverse(function (o) {
      if (!o.isMesh) return;
      if (!glass && o.name === "window_glass") glass = o;
      if (!backdrop && o.name === "window_backdrop") backdrop = o;
    });
    if (!glass || typeof document === "undefined") return null;
    const box = new THREE.Box3().setFromObject(glass);
    const c = box.getCenter(new THREE.Vector3()), s = box.getSize(new THREE.Vector3());
    const axis = s.x <= s.y && s.x <= s.z ? "x" : s.z <= s.y ? "z" : "y";
    const outward = new THREE.Vector3(); outward[axis] = c[axis] >= 0 ? 1 : -1;
    const w = (axis === "x" ? s.z : s.x) * 4.0, h = s.y * 4.0;

    function paintNight() {
      const cv = document.createElement("canvas");
      cv.width = 512; cv.height = 256;
      const g = cv.getContext("2d");
      const sky = g.createLinearGradient(0, 0, 0, 256);
      sky.addColorStop(0, "#070a12"); sky.addColorStop(0.7, "#121520"); sky.addColorStop(1, "#2a2016");
      g.fillStyle = sky; g.fillRect(0, 0, 512, 256);
      g.fillStyle = "#06070a";
      g.beginPath(); g.moveTo(0, 170); g.lineTo(120, 170); g.lineTo(200, 118); g.lineTo(280, 170); g.lineTo(330, 170); g.lineTo(330, 256); g.lineTo(0, 256); g.fill();
      g.beginPath(); g.ellipse(410, 150, 70, 62, 0, 0, Math.PI * 2); g.ellipse(455, 175, 55, 48, 0, 0, Math.PI * 2); g.fill();
      g.fillRect(404, 190, 10, 66);
      for (let x = 0; x < 512; x += 14) g.fillRect(x, 205, 11, 51);
      g.fillRect(0, 214, 512, 5);
      const r = g.createRadialGradient(150, 200, 0, 150, 200, 90); r.addColorStop(0, "rgba(255,170,80,0.25)"); r.addColorStop(1, "rgba(255,170,80,0)"); g.fillStyle = r; g.fillRect(0, 100, 300, 156);
      const t = new THREE.CanvasTexture(cv);
      if (THREE.SRGBColorSpace) t.colorSpace = THREE.SRGBColorSpace;
      return t;
    }
    const nightTex = paintNight();
    const dayTex = new THREE.TextureLoader().load(DAWN_BACKPLATE);
    if (THREE.SRGBColorSpace) dayTex.colorSpace = THREE.SRGBColorSpace;
    const mat = new THREE.MeshBasicMaterial({ name: "garage_window_exterior", map: dayTex, fog: false });
    if (backdrop) backdrop.visible = false;
    const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat);
    mesh.position.copy(c).addScaledVector(outward, 3.0);
    mesh.lookAt(c);
    mesh.castShadow = false;
    mesh.receiveShadow = false;
    glass.parent.attach(mesh);
    return {
      mesh: mesh,
      setTime: function (isMorning) {
        mat.map = isMorning ? dayTex : nightTex;
        // Daylight outside is far brighter than the room, so the view overexposes slightly, as in a photo. The
        // photo was shot under a cool overcast sky; a warm low-sun tint matches it to the sunbeam in the room.
        if (isMorning) mat.color.setRGB(2.0, 1.62, 1.12);
        else mat.color.setScalar(1.0);
        mat.needsUpdate = true;
      }
    };
  }

  // A reflection of this garage for glossy surfaces such as car paint: the room rendered once into a cube map
  // from `position`, with `hide` objects (the car itself) hidden, then prefiltered for roughness. Call
  // capture() again after the lighting changes; dispose() frees every GPU resource.
  function createRoomProbe(opts) {
    const THREE = opts.THREE;
    const renderer = opts.renderer;
    const scene = opts.scene;
    const cubeTarget = new THREE.WebGLCubeRenderTarget(opts.size || 256, { type: THREE.HalfFloatType });
    const cubeCamera = new THREE.CubeCamera(0.05, 30, cubeTarget);
    const pos = opts.position;
    cubeCamera.position.set(pos[0], pos[1], pos[2]);
    let pmrem = null;
    let envTarget = null;

    function capture(hide) {
      const hidden = (hide || []).filter(function (o) { return o && o.visible; });
      hidden.forEach(function (o) { o.visible = false; });
      cubeCamera.update(renderer, scene);
      hidden.forEach(function (o) { o.visible = true; });
      if (!pmrem) pmrem = new THREE.PMREMGenerator(renderer);
      const next = pmrem.fromCubemap(cubeTarget.texture, envTarget || undefined);
      envTarget = next;
      return envTarget.texture;
    }

    // The first capture compiles every scene material again for rendering into the cube target (linear output,
    // no tone mapping), about 2 s on the main thread. prepare() runs that compile through compileAsync, which
    // uses the browser's parallel shader compile, so the capture afterward costs about 30 ms.
    function prepare() {
      if (!pmrem) {
        pmrem = new THREE.PMREMGenerator(renderer);
        pmrem.compileCubemapShader();
      }
      if (typeof renderer.compileAsync !== "function") return Promise.resolve();
      const prev = renderer.getRenderTarget();
      renderer.setRenderTarget(cubeTarget);
      let pending;
      try { pending = renderer.compileAsync(scene, cubeCamera.children[0]); } finally { renderer.setRenderTarget(prev); }
      return pending.catch(function () {});
    }

    function dispose() {
      cubeTarget.dispose();
      if (envTarget) envTarget.dispose();
      if (pmrem) pmrem.dispose();
      envTarget = null;
      pmrem = null;
    }

    return { prepare: prepare, capture: capture, dispose: dispose, get texture() { return envTarget ? envTarget.texture : null; } };
  }

  // Reflections for the dyno's sight glass, coolant, bubbles and pressure gauge lens: the room seen from the middle of the coolant
  // column, so the glass and the meniscus reflect the shop tubes and the bench instead of a generic sky.
  // Those materials are hidden while capturing so the probe does not see itself.
  const DYNO_REFLECTIVE = /borosilicate|acrylic_tube|dyno_fluid|dyno_meniscus|act1_bubble|gauge_glass/i;

  function createDynoReflections(opts) {
    const THREE = opts.THREE;
    let probe = null;
    let ready = Promise.resolve();

    function probeFor(fluidObject) {
      if (!probe) {
        const c = new THREE.Box3().setFromObject(fluidObject).getCenter(new THREE.Vector3());
        probe = createRoomProbe({ THREE: THREE, renderer: opts.renderer, scene: opts.scene, position: [c.x, c.y, c.z], size: 128 });
      }
      return probe;
    }

    // Compiles off the main thread, then captures on the next frame. The returned promise (also whenReady())
    // resolves once the reflections are in place, for a loading screen to wait on.
    function captureWhenReady(fluidObject) {
      if (!fluidObject) return ready;
      ready = probeFor(fluidObject).prepare().then(function () {
        return new Promise(function (resolve) {
          requestAnimationFrame(function () { capture(fluidObject); resolve(); });
        });
      });
      return ready;
    }

    function capture(fluidObject) {
      if (!fluidObject) return null;
      const mats = new Set();
      opts.scene.traverse(function (o) {
        if (!o.isMesh || !o.material) return;
        (Array.isArray(o.material) ? o.material : [o.material]).forEach(function (m) {
          if (m && DYNO_REFLECTIVE.test(m.name || "")) mats.add(m);
        });
      });
      const tex = probeFor(fluidObject).capture(Array.from(mats));
      mats.forEach(function (m) {
        if (m.envMap !== tex) { m.envMap = tex; m.needsUpdate = true; }
      });
      return tex;
    }

    function dispose() {
      if (probe) probe.dispose();
      probe = null;
    }

    return { capture: capture, captureWhenReady: captureWhenReady, whenReady: function () { return ready; }, dispose: dispose };
  }

  // The car's glass, mirrors and chrome reflect this garage (the shop tubes, the window, the walls) instead of a
  // generic sky, whose bright patch showed as a white blob on the rear glass: the room seen from the middle of
  // the car at door-handle height, with the car hidden. The paint keeps the generic sky for now: with this probe
  // it went dark and muddy, and needs its own tuning.
  const CAR_REFLECTIVE = /^gw_(car_glass|car_mirror_glass|car_chrome|car_bulb_glass|int_chrome|int_mirror)/i;

  function createCarReflections(opts) {
    const THREE = opts.THREE;
    let probe = null;
    let carRoot = null;
    let ready = Promise.resolve();

    function probeForCar() {
      if (!probe) {
        const c = new THREE.Box3().setFromObject(carRoot).getCenter(new THREE.Vector3());
        probe = createRoomProbe({ THREE: THREE, renderer: opts.renderer, scene: opts.scene, position: [c.x, 1.0, c.z], size: 256 });
      }
      return probe;
    }

    function capture() {
      if (!carRoot) return null;
      const tex = probeForCar().capture([carRoot]);
      carRoot.traverse(function (o) {
        if (!o.isMesh || !o.material) return;
        (Array.isArray(o.material) ? o.material : [o.material]).forEach(function (m) {
          if (m && CAR_REFLECTIVE.test(m.name || "") && m.envMap !== tex) { m.envMap = tex; m.needsUpdate = true; }
        });
      });
      return tex;
    }

    // Same contract as the dyno's: compile off the main thread, capture on the next frame.
    function captureWhenReady(root) {
      if (root) carRoot = root;
      if (!carRoot) return ready;
      ready = probeForCar().prepare().then(function () {
        return new Promise(function (resolve) {
          requestAnimationFrame(function () { capture(); resolve(); });
        });
      });
      return ready;
    }

    function dispose() {
      if (probe) probe.dispose();
      probe = null;
    }

    return { capture: capture, captureWhenReady: captureWhenReady, whenReady: function () { return ready; }, dispose: dispose };
  }

  return {
    install: install,
    createRoomProbe: createRoomProbe,
    createDynoReflections: createDynoReflections,
    createCarReflections: createCarReflections,
    BALANCE: BALANCE,
    SHOP_FIXTURE: SHOP_FIXTURE,
    LIGHTMAP_SCALE: LIGHTMAP_SCALE
  };
});
