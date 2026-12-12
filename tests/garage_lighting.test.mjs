import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const GL = require("../garage_lighting.js");

const vec = () => ({ x: 0, y: 0, z: 0, set(x, y, z) { Object.assign(this, { x, y, z }); return this; }, copy(v) { return this.set(v.x, v.y, v.z); } });
class Light {
  constructor(color, intensity, ...rest) {
    this.intensity = intensity; this.rest = rest; this.visible = true; this.position = vec();
    this.color = { setRGB: (r, g, b) => { this.rgb = [r, g, b]; } };
    this.target = { position: vec(), updateMatrixWorld() {} };
    this.shadow = {};
  }
  lookAt(x, y, z) { this.aim = [x, y, z]; }
}
const THREE = { SpotLight: class extends Light { get kind() { return "spot"; } }, DirectionalLight: class extends Light { get kind() { return "sun"; } } };
const TPT = { ShapedAreaLight: class extends Light { get kind() { return "area"; } } };

test("every fixture emits the same flux in raster and in the path tracer", () => {
  const K = GL.LUMEN_SCALE;
  for (const f of GL.FIXTURES.dawn) {
    if (f.kind === "tube") {
      const down = (1 - f.upFraction) * f.lumens * K, area = Math.PI * f.size[0] * f.size[1];
      assert.ok(Math.abs(GL.rasterIntensity(f) * Math.PI - down) < 1e-9, f.id + " raster");
      assert.ok(Math.abs(GL.areaLuminance(f) * area - down) < 1e-9, f.id + " path traced, down");
      assert.ok(Math.abs((GL.areaLuminance(f) + GL.areaLuminance(f, true)) * area - f.lumens * K) < 1e-9, f.id + " path traced, all");
    } else if (f.kind === "bulb") {
      const cone = 2 * Math.PI * (1 - Math.cos(f.halfAngleDeg * Math.PI / 180));
      const flux = f.shadeEfficiency * f.lumens * K;
      assert.ok(Math.abs(GL.rasterIntensity(f) * cone - flux) < 1e-9, f.id + " raster");
      assert.ok(Math.abs(GL.areaLuminance(f) * Math.PI * Math.PI * f.radius * f.radius - flux) < 1e-9, f.id + " path traced");
    }
  }
});

test("the shop tubes set the white balance and the tungsten lamp renders warmer", () => {
  assert.deepEqual(GL.kelvinRgb(GL.WHITE_BALANCE_K), [1, 1, 1]);
  const lamp = GL.kelvinRgb(2700);
  assert.equal(lamp[0], 1);
  assert.ok(lamp[2] < lamp[1] && lamp[1] < 1);
});

test("the bake's entry format: three shop fixtures in both states, the desk lamp live only", () => {
  assert.equal(GL.FIXTURES.K, GL.LUMEN_SCALE);
  const tubes = GL.FIXTURES.list.filter((f) => f.kind === "tube");
  assert.equal(tubes.length, 3);
  assert.ok(tubes.every((f) => f.baked && f.states.includes("dawn") && f.lumens === 5200), "shop lights are on at 8:10 AM");
  assert.equal(GL.FIXTURES.list.find((f) => f.kind === "bulb").baked, false);
});

test("raster and the path tracer get exactly the fixture list, with the sun only at dawn", () => {
  const added = [];
  const scene = { add: (o) => added.push(o), environmentIntensity: 1 };
  const rig = GL.install({ THREE, scene, lookdev: { applyCleanShadowBias: (l) => { l.castShadow = true; } } });
  const lights = Object.values(rig.lights);
  assert.equal(lights.length, GL.FIXTURES.dawn.length, "one raster light per fixture, no fills");
  assert.ok(lights.every((l) => l.castShadow), "every fixture casts shadows");

  assert.equal(rig.lights.sun.visible, false);
  const upLights = (state) => GL.FIXTURES[state].filter((f) => f.upFraction).length;
  assert.equal(rig.buildPathTracerLights(THREE, TPT).length, GL.FIXTURES.night.length + upLights("night"));
  rig.apply(true);
  assert.equal(rig.lights.sun.visible, true);
  const pt = rig.buildPathTracerLights(THREE, TPT);
  assert.equal(pt.length, GL.FIXTURES.dawn.length + upLights("dawn"), "plus one upward panel per bare-tube fixture");
  assert.equal(pt.filter((l) => l.kind === "sun")[0].intensity, rig.lights.sun.intensity, "same sun in both renderers");
});

test("The contact shadow darkens most under a body on the floor and spreads and fades out as the body rises", async () => {
  const vm = await import("node:vm");
  const fs = await import("node:fs");
  const ctx = { console, performance: { now: () => 0 }, document: { createElement: () => ({}) }, URL };
  ctx.globalThis = ctx; ctx.window = ctx; ctx.self = ctx;
  vm.runInNewContext(fs.readFileSync(new URL("../dist/vendor/three-bundle.js", import.meta.url), "utf8"), ctx);
  const c = GL.createContactShadow(ctx.THREE);
  c.update(1, 2, 0.05, 0, 0);
  assert.deepEqual([c.object.position.x, c.object.position.z], [1, 2]);
  assert.ok(c.object.position.y > 0.05, "just above the floor");
  const standing = c.object.material.opacity;
  const w0 = c.object.scale.x;
  c.update(1, 2, 0.05, 0.45, 0);
  assert.ok(c.object.material.opacity < standing * 0.5 && c.object.scale.x > w0, "seated: wider and fainter");
  c.update(1, 2, 0.05, 1.0, 0);
  assert.equal(c.object.visible, false, "a body a meter up leaves no contact patch");
  assert.equal(c.object.userData.ptIgnore, true);
  c.dispose();
});

test("dawn sun shadow frustum covers the full shell, seals roof/eaves, tightens dyno spill, and enables bubble receiveShadow", () => {
  const shadowCalls = {};
  const bubbleMesh = { isMesh: true, receiveShadow: false, material: { name: "act1_bubble" } };
  const greenLight = {
    isPointLight: true,
    name: "",
    distance: 1.2,
    position: vec().set(0.196, 1.076, -2.326),
    color: { hex: 0x168a28, getHex() { return this.hex; }, setRGB(r, g, b) { this.rgb = [r, g, b]; this.hex = 0x3e4d1c; } }
  };
  const added = [];
  const scene = {
    add: (o) => added.push(o),
    environmentIntensity: 1,
    traverse: (fn) => { fn(bubbleMesh); fn(greenLight); }
  };
  const rig = GL.install({
    THREE,
    scene,
    lookdev: { applyCleanShadowBias: (l, size, opts) => { l.castShadow = true; shadowCalls[l.name || "pending"] = { size, opts, light: l }; } }
  });
  const sunCall = Object.values(shadowCalls).find((c) => c.light === rig.lights.sun);
  assert.ok(sunCall && sunCall.opts, "sun shadow options must be configured");
  assert.ok(sunCall.opts.left <= -4.2 && sunCall.opts.right >= 4.2, "sun shadow frustum covers full shell width");
  assert.ok(sunCall.opts.top >= 3.6 && sunCall.opts.bottom <= -2.1, "sun shadow frustum covers full shell height");
  assert.ok(sunCall.opts.near >= 2.0 && sunCall.opts.far >= 15.0, "sun shadow depth covers shell without clipping");
  assert.ok(sunCall.opts.normalBias <= 0.01, "tight normalBias prevents ceiling and jamb peter-panning");
  assert.equal(bubbleMesh.receiveShadow, true, "act1_bubble receives shadows");
  assert.ok(greenLight.distance <= 0.30, "coolant point light radius stays tight inside the dyno frame");
});

test("dawn sun stays calibrated to warm golden low-angle morning lux without grazing closed garage door", () => {
  const sun = GL.FIXTURES.list.find((f) => f.kind === "sun");
  assert.ok(sun, "sun fixture exists");
  assert.ok(sun.lux >= 2500 && sun.lux <= 3500, "warm morning sun lux lights the floor while avoiding car roof/glass blowout");
  assert.ok(sun.kelvin >= 3050 && sun.kelvin <= 3300, "dawn sun kelvin sits in warm golden sunrise range (3050-3300 K)");
  const rgb = GL.kelvinRgb(sun.kelvin);
  assert.equal(rgb[0], 1, "golden dawn sun red channel normalized to 1");
  assert.ok(rgb[1] < 0.85 && rgb[2] < 0.60 && rgb[2] < rgb[1], "dawn sun white-balanced RGB reads distinctly golden");
  assert.ok(sun.aim[0] > 0.8 && sun.aim[1] < -0.3 && sun.aim[1] > -0.38 && sun.aim[2] >= 0, "low-angle sun clears car roof into bay without leaking across closed garage door");
});

test("setBenchLamp and isBenchLampOn toggle fixture_bench_lamp and bulb emissive and persist across apply()", () => {
  const bulbMat = { name: "Mat_PH_desk_lamp_arm_01_light", emissive: { r: 1, g: 0.86, b: 0.56 }, emissiveIntensity: 4.2 };
  const bulbMesh = { isMesh: true, name: "prop_lamp_3", material: bulbMat };
  const propLamp = { name: "prop_lamp", traverse: (fn) => { fn(bulbMesh); } };
  const scene = {
    add: () => {},
    environmentIntensity: 1,
    getObjectByName: (n) => (n === "prop_lamp" ? propLamp : null),
    traverse: (fn) => { fn(bulbMesh); }
  };
  const rig = GL.install({ THREE, scene, lookdev: { applyCleanShadowBias: (l) => { l.castShadow = true; } } });
  assert.equal(rig.isBenchLampOn(), true);
  assert.equal(rig.lights.bench_lamp.visible, true);

  rig.setBenchLamp(false);
  assert.equal(rig.isBenchLampOn(), false);
  assert.equal(rig.lights.bench_lamp.visible, false);
  assert.equal(bulbMat.emissiveIntensity, 0);

  // Switching time of day must preserve the user's bench lamp switch state.
  rig.apply(true);
  assert.equal(rig.isBenchLampOn(), false);
  assert.equal(rig.lights.bench_lamp.visible, false);
  assert.equal(bulbMat.emissiveIntensity, 0);

  rig.setBenchLamp(true);
  assert.equal(rig.isBenchLampOn(), true);
  assert.equal(rig.lights.bench_lamp.visible, true);
  assert.equal(bulbMat.emissiveIntensity, 4.2);
  rig.dispose();
});

test("shop_right_bay ballast modulation stays subtle, non-stroby, and yields to external UV dimming", () => {
  for (let t = 0; t <= 40; t += 0.05) {
    const f = GL.ballastModulation(t);
    assert.ok(f >= 0.88 && f <= 1.0, `ballast factor ${f} at t=${t} stays within [0.88, 1.0]`);
  }
  const scene = { add: () => {}, environmentIntensity: 1 };
  const rig = GL.install({ THREE, scene, lookdev: { applyCleanShadowBias: (l) => { l.castShadow = true; } } });
  const nominal = rig.lights.shop_right_bay.intensity;
  rig.update(0.05);
  assert.ok(rig.lights.shop_right_bay.intensity < nominal && rig.lights.shop_right_bay.intensity >= nominal * 0.88);
  // Simulate UV dark mode dimming shop_right_bay down to 4.5% of nominal.
  const dimmed = nominal * 0.045;
  rig.lights.shop_right_bay.intensity = dimmed;
  rig.update(0.05);
  assert.equal(rig.lights.shop_right_bay.intensity, dimmed, "ballast hum does not fight external UV dimming");
  rig.dispose();
});

test("sunlit dust motes, window exterior backplate, and clean dispose teardown work with real Three.js", async () => {
  const vm = await import("node:vm");
  const fs = await import("node:fs");
  const fakeCtx = {
    createLinearGradient: () => ({ addColorStop() {} }),
    createRadialGradient: () => ({ addColorStop() {} }),
    clearRect() {}, fillRect() {}, beginPath() {}, closePath() {}, moveTo() {}, lineTo() {}, ellipse() {}, fill() {}
  };
  const fakeDoc = {
    createElement: (tag) => (tag === "canvas" ? { width: 0, height: 0, getContext: () => fakeCtx } : { addEventListener() {}, removeEventListener() {} }),
    createElementNS: () => ({ addEventListener() {}, removeEventListener() {} })
  };
  const ctx = { console, performance: { now: () => 0 }, document: fakeDoc, URL, Image: class { set src(_) {} } };
  ctx.globalThis = ctx; ctx.window = ctx; ctx.self = ctx;
  vm.runInNewContext(fs.readFileSync(new URL("../dist/vendor/three-bundle.js", import.meta.url), "utf8"), ctx);
  const T = ctx.THREE;

  const scene = new T.Scene();
  const rig = GL.install({ THREE: T, scene, lookdev: { applyCleanShadowBias: (l) => { l.castShadow = true; } } });

  assert.ok(rig.dustMotes, "dust motes object created");
  const count = rig.dustMotes.geometry.attributes.position.count;
  assert.ok(count >= 160 && count <= 200, `mote count ${count} in 160-200 range`);
  assert.ok(rig.dustMotes.geometry.attributes.aDrift, "motes carry warm-air convection drift attribute");
  assert.equal(rig.dustMotes.visible, false, "motes hidden at night");
  assert.equal(rig.dustMotes.material.uniforms.uOpacity.value, 0, "mote opacity is zero at night");
  assert.equal(rig.dustMotes.userData.ptIgnore, true);

  // Verify dawn-only warm floor bounce is completely off at night and golden at dawn.
  const floorBounce = scene.getObjectByName("dawn_floor_bounce");
  assert.ok(floorBounce, "dawn_floor_bounce created");
  assert.equal(floorBounce.userData.ptIgnore, true, "dawn_floor_bounce is raster-only");
  assert.equal(floorBounce.visible, false, "dawn_floor_bounce hidden at night");
  assert.equal(floorBounce.intensity, 0, "dawn_floor_bounce intensity is zero at night");

  // Attach a volumetric window beam mesh and confirm dawn enriches its golden sheen while night restores dim moonlight.
  const beamMat = new T.ShaderMaterial({
    uniforms: {
      uColor: { value: new T.Color(0x465c7a) },
      uOpacity: { value: 0.012 }
    }
  });
  const beamMesh = new T.Mesh(new T.CylinderGeometry(0.46, 1.38, 3.6, 8, 1, true), beamMat);
  scene.add(beamMesh);
  rig.setWindowBeam(beamMesh);
  assert.equal(beamMat.uniforms.uOpacity.value, 0.012, "night window beam opacity stays untouched");

  rig.apply(true);
  assert.equal(rig.dustMotes.visible, true, "motes visible at dawn");
  assert.ok(rig.dustMotes.material.uniforms.uOpacity.value >= 0.4, "dawn motes have boosted visibility");
  const moteColor = rig.dustMotes.material.uniforms.uColor.value;
  const moteRim = rig.dustMotes.material.uniforms.uRimColor.value;
  assert.ok(moteColor.r > moteColor.b && moteRim.r > moteRim.g && moteRim.g > moteRim.b, "dawn motes use golden backlit core and amber rim tint");
  assert.ok(rig.dustMotes.material.uniforms.uSunDir.value.x > 0.8, "motes carry sun direction for backlit scattering");
  assert.equal(floorBounce.visible, true, "dawn_floor_bounce active at dawn");
  assert.ok(floorBounce.intensity > 0, "dawn_floor_bounce radiates warm light at dawn");
  assert.ok(floorBounce.color.r > floorBounce.color.g && floorBounce.color.g > floorBounce.color.b, "dawn_floor_bounce is warm golden amber");
  assert.ok(beamMat.uniforms.uOpacity.value >= 0.04, "dawn volumetric window beam sheen is clearly visible");
  assert.ok(beamMat.uniforms.uColor.value.r > beamMat.uniforms.uColor.value.b, "dawn volumetric window beam is golden");
  rig.update(0.25);
  assert.ok(rig.dustMotes.material.uniforms.uTime.value > 0, "update advances mote shader uTime");

  // Build minimal shell with garage_window, window_glass, window_backdrop, and garage_door_panel_0.
  const shell = new T.Group();
  shell.name = "garage_shell";
  const winGroup = new T.Group();
  winGroup.name = "garage_window";
  winGroup.position.set(-3.4, 1.65, 0.45);
  const frameMat = new T.MeshStandardMaterial({ name: "gw_house_door_paint", roughness: 0.36 });
  const winFrame = new T.Mesh(new T.BoxGeometry(0.24, 0.78, 1.62), frameMat);
  winFrame.name = "garage_window_frame";
  const glassMat = new T.MeshPhysicalMaterial({ name: "gw_window_glass", opacity: 0.3, transparent: true });
  const glass = new T.Mesh(new T.BoxGeometry(0.01, 0.7, 1.54), glassMat);
  glass.name = "window_glass";
  const backdrop = new T.Mesh(new T.PlaneGeometry(2, 2), new T.MeshStandardMaterial({ name: "gw_night_backdrop" }));
  backdrop.name = "window_backdrop";
  winGroup.add(winFrame, glass, backdrop);
  shell.add(winGroup);
  scene.add(shell);

  const prevDoc = globalThis.document;
  const prevImg = globalThis.Image;
  globalThis.document = fakeDoc;
  globalThis.Image = class { set src(_) {} };
  try {
    rig.attachShell(shell);
    assert.equal(backdrop.visible, false, "window_backdrop hidden so exterior backplate is unobstructed");
    const ext = shell.getObjectByName("garage_window_exterior");
    assert.ok(ext, "garage_window_exterior mesh created");
    assert.ok(ext.geometry.parameters.width >= 10 && ext.geometry.parameters.height >= 5, "exterior backplate has generous bleed so zero void border ever appears");
    assert.equal(ext.material.side, T.DoubleSide, "exterior backplate is DoubleSide");
    assert.equal(ext.material.userData.act1NoDim, true, "exterior backplate opts out of room light dimming");
    assert.equal(ext.userData.skipLightmap, true, "exterior backplate opts out of shell lightmap");
    assert.equal(ext.material.lightMap, null, "exterior backplate never samples shell lightmap");
    assert.equal(winFrame.userData.skipLightmap, true, "garage_window frame skips noisy exterior lightmap texels");
    assert.notEqual(winFrame.material, frameMat, "garage_window trim material is cloned cleanly");
    assert.ok(winFrame.material.roughness >= 0.75, "garage_window trim uses matte eggshell roughness to prevent mullion glare streak");
    const dawnR = ext.material.color.r;
    rig.apply(true);
    assert.ok(rig.sunDapple, "window_sun_dapple mesh created");
    assert.equal(rig.sunDapple.visible, true, "sun dapple visible at dawn");
    assert.equal(rig.sunDapple.userData.ptIgnore, true, "sun dapple is raster-only");
    const extZ0 = ext.position.z;
    rig.update(0.8);
    assert.ok(rig.sunDapple.material.uniforms.uTime.value > 0, "update advances sun dapple uTime");
    assert.notEqual(ext.position.z, extZ0, "morning breeze sways exterior foliage backplate gently");

    rig.apply(false);
    assert.equal(rig.sunDapple.visible, false, "sun dapple hidden at night");
    assert.ok(ext.material.color.r < dawnR * 0.5, "night window tint is markedly darker than dawn");
    assert.equal(floorBounce.visible, false, "dawn_floor_bounce turns off on return to night");
    assert.equal(floorBounce.intensity, 0, "dawn_floor_bounce intensity resets to 0 at night");
    assert.equal(rig.dustMotes.visible, false, "dust motes hide on return to night");
    assert.equal(rig.dustMotes.material.uniforms.uOpacity.value, 0, "dust mote opacity resets to 0 at night");
    assert.equal(beamMat.uniforms.uOpacity.value, 0.012, "window beam opacity restores night value on return to night");

    // Verify locker box restenciling (LOCKER 212 -> LOCKER 1147) and assembly_vise upgrade preserve animated children.
    const drawnTexts = [];
    const boxCanvas = {
      width: 256,
      height: 256,
      getContext: () => ({ fillRect() {}, fillText(txt) { drawnTexts.push(txt); } })
    };
    const boxTex = new T.CanvasTexture(boxCanvas);
    const boxMat = new T.MeshStandardMaterial({ map: boxTex });
    const lockerGrp = new T.Group();
    for (let i = 0; i < 5; i++) lockerGrp.add(new T.Mesh(new T.BoxGeometry(0.4, 0.25, 0.008), boxMat));
    lockerGrp.add(new T.Mesh(new T.SphereGeometry(0.11, 8, 6), new T.MeshStandardMaterial()));
    lockerGrp.add(new T.Mesh(new T.CylinderGeometry(0.135, 0.135, 0.008, 8), new T.MeshStandardMaterial()));
    lockerGrp.add(new T.Mesh(new T.CylinderGeometry(0.038, 0.038, 0.27, 8), new T.MeshStandardMaterial()));
    scene.add(lockerGrp);

    const av = new T.Group();
    av.name = "assembly_vise";
    const dummyMat = new T.MeshStandardMaterial();
    av.add(new T.Mesh(new T.BoxGeometry(0.13, 0.01, 0.15), dummyMat));
    av.add(new T.Mesh(new T.BoxGeometry(0.074, 0.013, 0.016), dummyMat));
    av.add(new T.Mesh(new T.BoxGeometry(0.072, 0.012, 0.002), dummyMat));
    const moving = new T.Group();
    moving.add(new T.Mesh(new T.BoxGeometry(0.074, 0.013, 0.016), dummyMat));
    moving.add(new T.Mesh(new T.BoxGeometry(0.072, 0.012, 0.002), dummyMat));
    av.add(moving);
    av.add(new T.Mesh(new T.BoxGeometry(0.034, 0.016, 0.012), dummyMat));
    const screw = new T.Mesh(new T.CylinderGeometry(0.0042, 0.0042, 0.1, 12), dummyMat);
    av.add(screw);
    const handle = new T.Group();
    handle.name = "assembly_vise_handle";
    handle.add(new T.Mesh(new T.CylinderGeometry(0.0032, 0.0032, 0.074, 10), dummyMat));
    av.add(handle);
    scene.add(av);

    // Discovery upright white towel roll sitting on top of bench foam gets relocated onto the blue wall roll as hit proxy.
    const towelRollGrp = new T.Group();
    towelRollGrp.position.set(1.90, 0.90, -2.78);
    const towelMat = new T.MeshStandardMaterial({ name: "act1_paper_towel" });
    const towelBody = new T.Mesh(new T.CylinderGeometry(0.062, 0.062, 0.28, 16, 1, true), towelMat);
    const towelEnd = new T.Mesh(new T.RingGeometry(0.02, 0.062, 16), new T.MeshStandardMaterial({ name: "act1_paper_towel" }));
    const towelCore = new T.Mesh(new T.CylinderGeometry(0.02, 0.02, 0.281, 12, 1, true), new T.MeshStandardMaterial({ name: "core" }));
    towelRollGrp.add(towelBody, towelEnd, towelCore);
    const towelSheet = new T.Mesh(new T.PlaneGeometry(0.26, 0.28, 4, 4), new T.MeshStandardMaterial({ name: "act1_paper_towel" }));
    towelSheet.position.set(1.967, 1.04, -2.755);
    scene.add(towelRollGrp, towelSheet);

    // Discovery under-car cardboard stain upgrades to a wet emerald coolant puddle + damp soak halo;
    // sunken left-fender nut driver & ratchet lift onto car_fender_l; working valve gains crusty weep buildup.
    const cardGrp = new T.Group();
    const cardCanvas = { width: 1024, height: 704, getContext: () => fakeCtx };
    const stainCanvas = { width: 512, height: 512, getContext: () => fakeCtx };
    const cardMesh = new T.Mesh(new T.BoxGeometry(1.16, 0.005, 1.1), new T.MeshStandardMaterial({ map: new T.CanvasTexture(cardCanvas) }));
    const stainMesh = new T.Mesh(new T.PlaneGeometry(0.56, 0.56), new T.MeshStandardMaterial({ map: new T.CanvasTexture(stainCanvas), transparent: true, opacity: 1 }));
    stainMesh.position.set(0.05, 0.0032, -0.03);
    cardGrp.add(cardMesh, stainMesh);
    cardGrp.position.set(-2.12, 0.004, -1.48);
    scene.add(cardGrp);

    const fenderMock = new T.Mesh(new T.BoxGeometry(0.2, 0.02, 1.0), new T.MeshStandardMaterial());
    fenderMock.name = "car_fender_l";
    fenderMock.position.set(-2.36, 0.85, -1.35);
    scene.add(fenderMock);

    const driverMock = new T.Group();
    driverMock.position.set(-2.52, 0.014, -1.45);
    for (let i = 0; i < 4; i++) driverMock.add(new T.Mesh(new T.CylinderGeometry(0.01, 0.01, 0.08, 8), new T.MeshStandardMaterial()));
    const ratchetMock = new T.Group();
    ratchetMock.position.set(-2.52, 0.016, -1.25);
    ratchetMock.add(new T.Mesh(new T.CylinderGeometry(0.01, 0.01, 0.02, 8), new T.MeshStandardMaterial()));
    ratchetMock.add(new T.Mesh(new T.CylinderGeometry(0.016, 0.016, 0.01, 8), new T.MeshStandardMaterial()));
    ratchetMock.add(new T.Mesh(new T.BoxGeometry(0.15, 0.009, 0.014), new T.MeshStandardMaterial()));
    ratchetMock.add(new T.Mesh(new T.BoxGeometry(0.07, 0.013, 0.018), new T.MeshStandardMaterial()));
    scene.add(driverMock, ratchetMock);

    const workingValveMock = new T.Group();
    workingValveMock.position.set(-2.08, 0.73, -1.62);
    workingValveMock.add(new T.Mesh(new T.SphereGeometry(0.03, 8, 6), new T.MeshStandardMaterial()));
    for (let i = 0; i < 9; i++) workingValveMock.add(new T.Mesh(new T.CylinderGeometry(0.012, 0.012, 0.05, 8), new T.MeshStandardMaterial()));
    scene.add(workingValveMock);

    rig.update(0.05);
    assert.equal(lockerGrp.userData.lockerRestenciled, "LOCKER 1147", "locker box is restenciled to LOCKER 1147");
    assert.ok(drawnTexts.includes("LOCKER 1147"), "canvas text updated to LOCKER 1147");
    assert.equal(av.userData.polishedVise, true, "assembly_vise upgraded in-place");
    assert.equal(av.children[3], moving, "moving jaw group identity preserved for setViseClamp");
    assert.equal(av.children[5], screw, "lead-screw mesh identity preserved for setViseClamp");
    assert.equal(av.children[6], handle, "handle group identity preserved for setViseClamp");
    assert.equal(screw.geometry.type, "LatheGeometry", "lead-screw upgraded to threaded LatheGeometry");
    assert.ok(av.children.length > 10, "hex socket bolts, rails, and brass thrust bushing added to assembly_vise");
    assert.equal(towelRollGrp.userData.relocatedToWallShopRoll, true, "redundant upright white towel roll relocated off bench foam");
    assert.equal(towelBody.material.opacity, 0, "towel roll body becomes invisible hit proxy on blue wall roll");
    assert.equal(towelEnd.visible, false, "towel roll end cap hidden");
    assert.equal(towelCore.visible, false, "towel roll core hidden");
    assert.equal(cardGrp.userData.coolantPuddleUpgraded, true, "under-car cardboard stain upgraded to wet emerald puddle");
    assert.equal(cardGrp.userData.corrugatedEdgeUpgraded, true, "under-car cardboard upgraded to beveled corrugated flute-edge geometry");
    assert.ok(Array.isArray(cardMesh.material) && cardMesh.material[1] && cardMesh.material[1].name === "corrugated_cardboard_flute_edge",
      "under-car cardboard uses dedicated corrugated flute-edge side material");
    const cardPerimAo = cardGrp.getObjectByName("cardboard_perimeter_ao");
    assert.ok(cardPerimAo && cardPerimAo.userData.ptIgnore === true, "grounded perimeter contact AO shadow added to cardboard");
    const wetPuddle = cardGrp.getObjectByName("coolant_wet_puddle");
    const soakHalo = cardGrp.getObjectByName("coolant_soak_halo");
    assert.ok(wetPuddle && soakHalo, "wet emerald puddle and damp cardboard soak halo created");
    assert.ok(wetPuddle.material.roughness <= 0.06, "wet coolant puddle uses mirror-wet roughness <= 0.06");
    assert.equal(driverMock.userData.liftedToFender, true, "sunken nut driver lifted off floor onto left fender");
    assert.ok(driverMock.position.y > 0.80, "lifted nut driver sits on fender well above floor");
    assert.equal(ratchetMock.userData.liftedToFender, true, "floor-dropped ratchet lifted onto left fender");
    assert.ok(workingValveMock.getObjectByName("working_valve_coolant_weep"), "working thermostat valve gets crusty coolant weep crust");

    // Verify organic clustered dyno condensation stays strictly inside borosilicate sight glass (below y=0.141 m top rim).
    const dynoFluidMock = new T.Mesh(new T.CylinderGeometry(0.027, 0.027, 0.119, 8), new T.MeshStandardMaterial());
    dynoFluidMock.name = "dyno_fluid";
    dynoFluidMock.scale.set(1, 1.04, 1);
    const condMatMock = new T.MeshPhysicalMaterial({ name: "dyno_condensation_beads", emissiveIntensity: 0.28, transparent: true, opacity: 0.90 });
    const condBeadsMock = new T.InstancedMesh(new T.SphereGeometry(1, 6, 6), condMatMock, 96);
    condBeadsMock.name = "dyno_condensation_beads";
    condBeadsMock.visible = true;
    scene.add(dynoFluidMock, condBeadsMock);
    rig.update(0.15);
    assert.equal(condBeadsMock.userData.organicCondApplied, true, "organic clustered condensation & trickle trails applied");
    assert.ok(condMatMock.emissiveIntensity <= 0.10, "condensation beads emissive toned down from bright chalky glow");
    const mTmp = new T.Matrix4();
    const pTmp = new T.Vector3();
    let maxBeadY = -Infinity;
    for (let bi = 0; bi < 96; bi++) {
      condBeadsMock.getMatrixAt(bi, mTmp);
      pTmp.setFromMatrixPosition(mTmp);
      if (mTmp.elements[0] !== 0 || mTmp.elements[5] !== 0) {
        if (pTmp.y > maxBeadY) maxBeadY = pTmp.y;
      }
    }
    assert.ok(maxBeadY > 0.11 && maxBeadY <= 0.140, `all condensation droplets (maxY=${maxBeadY.toFixed(4)}) stay strictly inside glass below top rim`);

    // Verify clean disposal removes owned objects and leaves zero dangling motes/exterior/caps/dapple/shelf bounces.
    const prevBeforeRender = scene.onBeforeRender;
    assert.equal(typeof prevBeforeRender, "function");
    assert.ok(scene.getObjectByName("garage_ceiling_bounce_car"), "subtle ceiling bounce fill created");
    assert.ok(scene.getObjectByName("garage_upper_wall_bounce"), "subtle upper-wall bounce fill created");
    assert.ok(scene.getObjectByName("garage_shelf_corner_bounce"), "warm recessed shelf corner bounce created");
    assert.ok(scene.getObjectByName("garage_shelf_bay_bounce"), "warm recessed shelf bay bounce created");
    assert.equal(scene.getObjectByName("garage_ceiling_bounce_car").userData.ptIgnore, true);
    assert.equal(scene.getObjectByName("garage_upper_wall_bounce").userData.ptIgnore, true);
    assert.equal(scene.getObjectByName("garage_shelf_corner_bounce").userData.ptIgnore, true);
    assert.equal(scene.getObjectByName("garage_shelf_bay_bounce").userData.ptIgnore, true);
    rig.dispose();
    assert.equal(scene.getObjectByName("window_dust_motes"), undefined, "dust motes removed on dispose");
    assert.equal(scene.getObjectByName("window_sun_dapple"), undefined, "sun dapple removed on dispose");
    assert.equal(scene.getObjectByName("dawn_floor_bounce"), undefined, "dawn floor bounce removed on dispose");
    assert.equal(scene.getObjectByName("garage_ceiling_bounce_car"), undefined, "ceiling bounce removed on dispose");
    assert.equal(scene.getObjectByName("garage_upper_wall_bounce"), undefined, "upper-wall bounce removed on dispose");
    assert.equal(scene.getObjectByName("garage_shelf_corner_bounce"), undefined, "shelf corner bounce removed on dispose");
    assert.equal(scene.getObjectByName("garage_shelf_bay_bounce"), undefined, "shelf bay bounce removed on dispose");
    assert.equal(cardGrp.getObjectByName("cardboard_perimeter_ao"), undefined, "cardboard perimeter AO removed on dispose");
    assert.equal(shell.getObjectByName("garage_window_exterior"), undefined, "window exterior removed on dispose");
    assert.equal(shell.getObjectByName("garage_sun_shadow_cap"), undefined, "shadow cap removed on dispose");

    // Verify createCarReflections clones shared CAR_REFLECTIVE materials so the prologue car's mirror glass keeps envMap=null.
    const sharedMirror = new T.MeshStandardMaterial({ name: "gw_car_mirror_glass", metalness: 0.95, roughness: 0.05 });
    const garageCar = new T.Group();
    const gMirrorMesh = new T.Mesh(new T.BoxGeometry(0.1, 0.06, 0.01), sharedMirror);
    gMirrorMesh.name = "car_mirror_glass_l";
    garageCar.add(gMirrorMesh);
    const fakeProbeTex = { isTexture: true, dispose() {} };
    const fakeThree = Object.assign({}, T, {
      WebGLCubeRenderTarget: class { constructor() { this.texture = {}; } dispose() {} },
      CubeCamera: class { constructor() { this.position = vec(); this.children = [{}]; } update() {} },
      PMREMGenerator: class { compileCubemapShader() {} fromCubemap() { return { texture: fakeProbeTex, dispose() {} }; } dispose() {} }
    });
    const carRefl = GL.createCarReflections({ THREE: fakeThree, renderer: {}, scene });
    const prevRaf = globalThis.requestAnimationFrame;
    globalThis.requestAnimationFrame = (fn) => { fn(); return 0; };
    try {
      await carRefl.captureWhenReady(garageCar);
    } finally {
      globalThis.requestAnimationFrame = prevRaf;
    }
    assert.equal(sharedMirror.envMap, null, "shared prologue gw_car_mirror_glass must stay untouched (envMap=null)");
    assert.notEqual(gMirrorMesh.material, sharedMirror, "garage car gets its own cloned mirror material");
    assert.equal(gMirrorMesh.material.envMap, fakeProbeTex, "garage car clone receives the garage room probe");
    assert.ok(gMirrorMesh.material.metalness >= 0.96, "garage car mirror clone keeps silvered metalness >= 0.96");
    assert.ok(gMirrorMesh.material.roughness <= 0.04, "garage car mirror clone keeps glossy roughness <= 0.04");
    assert.equal(gMirrorMesh.material.emissiveIntensity, 0, "garage car mirror clone has zero fake emission");
    carRefl.dispose();
  } finally {
    globalThis.document = prevDoc;
    globalThis.Image = prevImg;
  }
});

test("garage micro-motion animates pedestal fan spin/oscillation, warm night-to-dawn radio dial glow, and idempotent lifted phone handset acoustic orientation", async () => {
  const vm = await import("node:vm");
  const fs = await import("node:fs");
  const fakeDoc = {
    createElement: () => ({ width: 0, height: 0, getContext: () => ({ createLinearGradient: () => ({ addColorStop() {} }), createRadialGradient: () => ({ addColorStop() {} }), clearRect() {}, fillRect() {}, beginPath() {}, closePath() {}, moveTo() {}, lineTo() {}, ellipse() {}, fill() {} }) }),
    createElementNS: () => ({})
  };
  const ctx = { console, performance: { now: () => 0 }, document: fakeDoc, URL, Image: class { set src(_) {} } };
  ctx.globalThis = ctx; ctx.window = ctx; ctx.self = ctx;
  vm.runInNewContext(fs.readFileSync(new URL("../dist/vendor/three-bundle.js", import.meta.url), "utf8"), ctx);
  const T = ctx.THREE;

  const scene = new T.Scene();
  const fanHead = new T.Group();
  fanHead.name = "prop_fan_head";
  fanHead.rotation.y = 2.8;
  fanHead.userData.baseYawRad = 2.8;
  const fanBlades = new T.Group();
  fanBlades.name = "prop_fan_blades";
  fanHead.add(fanBlades);
  scene.add(fanHead);

  const radio = new T.Group();
  radio.name = "prop_shop_radio";
  const dialMat = new T.MeshStandardMaterial({ name: "Mat_Radio_Dial", emissive: new T.Color(0xff9922), emissiveIntensity: 1.5 });
  const ledMat = new T.MeshStandardMaterial({ name: "Mat_Radio_Power_LED", emissive: new T.Color(0xff2211), emissiveIntensity: 2.0 });
  radio.add(new T.Mesh(new T.BoxGeometry(0.18, 0.024, 0.01), [dialMat, ledMat]));
  scene.add(radio);

  const handset = new T.Group();
  handset.name = "prop_phone_handset";
  handset.position.set(-0.05, 1.56, -3.00);
  scene.add(handset);

  const rig = GL.install({ THREE: T, scene, lookdev: { applyCleanShadowBias: (l) => { l.castShadow = true; } } });
  rig.update(0.10);

  // Fan blades spin and head oscillates gently
  const bladeX0 = fanBlades.rotation.x;
  const headY0 = fanHead.rotation.y;
  assert.ok(bladeX0 > 1.0, "fan blades advance smoothly around local +X");
  rig.update(0.20);
  assert.notEqual(fanBlades.rotation.x, bladeX0, "fan blades keep rotating");
  assert.notEqual(fanHead.rotation.y, headY0, "fan head oscillates smoothly around local +Y");
  assert.ok(Math.abs(fanHead.rotation.y - 2.8) <= 0.31, "fan oscillation sweep stays bounded within +/-0.30 rad");

  // Radio dial glows warmly at night and dims gracefully at dawn
  const dialNight = dialMat.emissiveIntensity;
  const glowLight = radio.getObjectByName("radio_dial_glow");
  assert.ok(glowLight && glowLight.userData.ptIgnore === true, "raster-only radio_dial_glow attached to prop_shop_radio");
  assert.ok(dialNight > 2.0, `night radio dial emissive (${dialNight}) glows warmly > 2.0`);
  const glowNight = glowLight.intensity;
  rig.apply(true);
  assert.ok(dialMat.emissiveIntensity < 1.0 && dialMat.emissiveIntensity < dialNight * 0.5, "radio dial dims gracefully at dawn");
  assert.ok(glowLight.intensity < glowNight * 0.4, "radio_dial_glow point light dims at dawn");

  // Phone handset stays untouched on the cradle, and turns acoustic grilles toward caller idempotently when lifted
  assert.equal(handset.userData.acousticFacingCaller, false, "cradled handset keeps wall-facing rest orientation");
  assert.equal(handset.rotation.y, 0, "cradled handset rotation.y untouched");
  handset.position.set(0.155, 1.502, -2.865);
  handset.rotation.set(0.18, -0.48, -0.24);
  rig.update(0.016);
  const flippedY = handset.rotation.y;
  const flippedZ = handset.position.z;
  assert.equal(handset.userData.acousticFacingCaller, true, "lifted handset turns acoustic hole grids toward caller");
  assert.ok(Math.abs(flippedY - (-0.48 + Math.PI)) < 1e-6, "lifted handset rotates by +PI around Y");
  // Simulate second render pass within the same frame (depth pre-pass + color pass)
  rig.update(0.0);
  assert.equal(handset.rotation.y, flippedY, "lifted handset orientation is idempotent across multi-pass rendering");
  assert.equal(handset.position.z, flippedZ, "lifted handset pivot offset is not double-applied");

  // Clean disposal removes radio_dial_glow with zero dangling objects
  rig.dispose();
  assert.equal(radio.getObjectByName("radio_dial_glow"), undefined, "radio_dial_glow cleanly removed on dispose");
});

test("night and dawn shop-beam dust motes, workbench lamp cone toggle, ballast warmth, and clean disposal work with real Three.js", async () => {
  const vm = await import("node:vm");
  const fs = await import("node:fs");
  const fakeDoc = {
    createElement: () => ({ width: 0, height: 0, getContext: () => ({ createLinearGradient: () => ({ addColorStop() {} }), createRadialGradient: () => ({ addColorStop() {} }), clearRect() {}, fillRect() {}, beginPath() {}, closePath() {}, moveTo() {}, lineTo() {}, ellipse() {}, fill() {} }) }),
    createElementNS: () => ({})
  };
  const ctx = { console, performance: { now: () => 0 }, document: fakeDoc, URL, Image: class { set src(_) {} } };
  ctx.globalThis = ctx; ctx.window = ctx; ctx.self = ctx;
  vm.runInNewContext(fs.readFileSync(new URL("../dist/vendor/three-bundle.js", import.meta.url), "utf8"), ctx);
  const T = ctx.THREE;

  const scene = new T.Scene();
  const rig = GL.install({ THREE: T, scene, lookdev: { applyCleanShadowBias: (l) => { l.castShadow = true; } } });

  assert.ok(rig.shopDustMotes, "shop_beam_dust_motes object created");
  assert.equal(rig.shopDustMotes.name, "shop_beam_dust_motes");
  assert.equal(rig.shopDustMotes.userData.ptIgnore, true, "shop dust motes are raster-only");
  assert.equal(rig.shopDustMotes.visible, true, "shop dust motes visible at night");
  const count = rig.shopDustMotes.geometry.attributes.position.count;
  assert.ok(count >= 140 && count <= 200, `shop dust mote count ${count} in photographic range`);
  assert.ok(rig.shopDustMotes.geometry.attributes.aIsLamp, "shop motes tag workbench lamp cone particles separately");

  const u = rig.shopDustMotes.material.uniforms;
  const nightShopOp = u.uShopOpacity.value;
  const nightLampOp = u.uLampOpacity.value;
  assert.ok(nightShopOp > 0.15 && nightShopOp <= 0.35, `night shop mote opacity ${nightShopOp} stays subtle`);
  assert.ok(nightLampOp > nightShopOp && nightLampOp <= 0.45, `night lamp cone mote opacity ${nightLampOp} highlights workbench cone`);
  assert.equal(u.uLampOn.value, 1.0, "lamp cone motes enabled when bench lamp is on");

  rig.setBenchLamp(false);
  assert.equal(u.uLampOn.value, 0.0, "turning bench lamp off dims lamp cone motes cleanly");
  rig.setBenchLamp(true);
  assert.equal(u.uLampOn.value, 1.0, "turning bench lamp back on restores lamp cone motes");

  rig.apply(true);
  assert.ok(u.uShopOpacity.value > 0 && u.uShopOpacity.value < nightShopOp, "dawn softens overhead shop motes to complement window shaft");
  rig.update(0.4);
  assert.ok(u.uTime.value > 0, "update advances shop dust mote uTime");

  // Ballast warmth micro-variance stays bounded in [0, 1] and shifts far-bay color subtly warmer without strobing
  for (let t = 0; t <= 30; t += 0.25) {
    const f = GL.ballastModulation(t);
    const w = GL.ballastWarmth(t, f);
    assert.ok(w >= 0 && w <= 1, `ballastWarmth ${w} at t=${t} stays within [0, 1]`);
  }

  // Clean disposal removes shop_beam_dust_motes and leaves zero dangling scene children
  rig.dispose();
  assert.equal(scene.getObjectByName("shop_beam_dust_motes"), undefined, "shop_beam_dust_motes removed cleanly on dispose");
});

test("under-car floor-bounce fill and outdoor wing-mirror sky PMREM sync work cleanly and dispose with zero WebGL leaks", async () => {
  const vm = await import("node:vm");
  const fs = await import("node:fs");
  const fakeDoc = {
    createElement: () => ({ width: 0, height: 0, getContext: () => ({ createLinearGradient: () => ({ addColorStop() {} }), createRadialGradient: () => ({ addColorStop() {} }), clearRect() {}, fillRect() {}, beginPath() {}, closePath() {}, moveTo() {}, lineTo() {}, ellipse() {}, fill() {} }) }),
    createElementNS: () => ({})
  };
  const ctx = { console, performance: { now: () => 0 }, document: fakeDoc, URL, Image: class { set src(_) {} } };
  ctx.globalThis = ctx; ctx.window = ctx; ctx.self = ctx;
  vm.runInNewContext(fs.readFileSync(new URL("../dist/vendor/three-bundle.js", import.meta.url), "utf8"), ctx);
  const T = ctx.THREE;

  let pmremDisposed = 0;
  let rtDisposed = 0;
  const fakeSkyEnvTex = { isTexture: true, isPMREMTexture: true, mapping: T.CubeReflectionMapping };
  const fakeThree = Object.assign({}, T, {
    PMREMGenerator: class {
      compileEquirectangularShader() {}
      fromEquirectangular() {
        return { texture: fakeSkyEnvTex, dispose() { rtDisposed++; } };
      }
      dispose() { pmremDisposed++; }
    }
  });

  const scene = new T.Scene();
  const rig = GL.install({ THREE: fakeThree, scene, lookdev: { applyCleanShadowBias: (l) => { l.castShadow = true; } } });

  // Under-car warm concrete floor-bounce fill exists, is raster-only, and modulates night vs dawn
  const underBounce = scene.getObjectByName("under_car_floor_bounce");
  assert.ok(underBounce && underBounce.isSpotLight, "under_car_floor_bounce SpotLight added to scene");
  assert.equal(underBounce.castShadow, false, "under_car_floor_bounce does not cast shadows");
  assert.equal(underBounce.userData.ptIgnore, true, "under_car_floor_bounce is raster-only");
  const nightIntensity = underBounce.intensity;
  rig.apply(true);
  assert.ok(underBounce.intensity > nightIntensity, "under_car_floor_bounce brightens gently at dawn");

  // Outdoor equirectangular sky triggers hardware-safe U8 PMREM sync onto visible prologue wing mirror glass
  const skyData = new Float32Array(16 * 8 * 4);
  for (let i = 0; i < skyData.length; i += 4) {
    skyData[i] = 0.75; skyData[i + 1] = 0.82; skyData[i + 2] = 0.94; skyData[i + 3] = 1.0;
  }
  const skyBg = new T.DataTexture(skyData, 16, 8, T.RGBAFormat, T.FloatType);
  skyBg.mapping = T.EquirectangularReflectionMapping;
  scene.background = skyBg;

  const prologueMirrorMat = new T.MeshStandardMaterial({ name: "gw_car_mirror_glass", metalness: 0.96, roughness: 0.04 });
  const garageOwnedMirrorMat = new T.MeshStandardMaterial({ name: "gw_car_mirror_glass", metalness: 0.96, roughness: 0.04 });
  garageOwnedMirrorMat.userData.garageCarProbeOwned = true;
  const prologueMirror = new T.Mesh(new T.BoxGeometry(0.1, 0.05, 0.01), prologueMirrorMat);
  prologueMirror.name = "car_mirror_glass_l";
  const garageMirror = new T.Mesh(new T.BoxGeometry(0.1, 0.05, 0.01), garageOwnedMirrorMat);
  garageMirror.name = "car_mirror_glass_l";
  scene.add(prologueMirror);
  scene.add(garageMirror);

  const fakeRenderer = {
    toneMapping: 4,
    outputColorSpace: "srgb",
    autoClear: true,
    getRenderTarget: () => null,
    setRenderTarget: () => {}
  };
  const prevTimeout = globalThis.setTimeout;
  globalThis.setTimeout = (fn) => { fn(); return 0; };
  try {
    scene.onBeforeRender(fakeRenderer, scene, null, null);
  } finally {
    globalThis.setTimeout = prevTimeout;
  }

  assert.equal(prologueMirror.material.envMap, fakeSkyEnvTex, "visible prologue wing mirror receives outdoor sky PMREM envMap");
  assert.ok(prologueMirror.material.metalness >= 0.96 && prologueMirror.material.roughness <= 0.04, "outdoor wing mirror preserves metallic mirror polish");
  assert.equal(garageMirror.material, garageOwnedMirrorMat, "garage-probe-owned mirror material is never overwritten by outdoor sky sync");
  assert.equal(garageOwnedMirrorMat.envMap, null, "garage-probe-owned mirror envMap stays untouched");
  assert.equal(pmremDisposed, 1, "PMREMGenerator disposed immediately after generation");

  // Depth/override pre-pass (which temporarily clears scene.background while overrideMaterial is active) must NOT wipe the mirror envMap
  const prevBg = scene.background;
  scene.overrideMaterial = new T.MeshBasicMaterial();
  scene.background = null;
  scene.onBeforeRender(fakeRenderer, scene, null, null);
  scene.overrideMaterial = null;
  scene.background = prevBg;
  assert.equal(prologueMirror.material.envMap, fakeSkyEnvTex, "depth pre-pass must preserve outdoor sky PMREM envMap on wing mirror");
  assert.equal(rtDisposed, 0, "depth pre-pass must not dispose outdoor sky PMREM render target");

  // Returning indoors (non-equirectangular background) restores original material and disposes RT cleanly
  scene.background = new T.Color(0x0b1224);
  scene.onBeforeRender(fakeRenderer, scene, null, null);
  assert.equal(prologueMirror.material, prologueMirrorMat, "leaving outdoor sky restores original prologue mirror material");
  assert.equal(rtDisposed, 1, "outdoor sky PMREM render target disposed on background change");

  // Full rig teardown removes under_car_floor_bounce and leaves zero leaks
  rig.dispose();
  assert.equal(scene.getObjectByName("under_car_floor_bounce"), undefined, "under_car_floor_bounce cleanly removed on dispose");
});

test("sealed dawn window casing receives wall shadows with deep brick overlap and tape dispenser gets grounded contact shadow with clean teardown", async () => {
  const vm = await import("node:vm");
  const fs = await import("node:fs");
  const path = await import("node:path");

  // 1. Verify garage_shell.glb seats garage_window_casing deeply into the brick relief (minX <= -0.020) and overlaps the opening
  const shellBuf = fs.readFileSync(path.resolve("assets/garage_shell.glb"));
  const shellJson = JSON.parse(shellBuf.slice(20, 20 + shellBuf.readUInt32LE(12)).toString("utf8"));
  const casingNode = shellJson.nodes.find((n) => n.name === "garage_window_casing");
  assert.ok(casingNode && casingNode.mesh !== undefined, "garage_shell.glb must contain dedicated garage_window_casing child mesh");
  const casingAcc = shellJson.accessors[shellJson.meshes[casingNode.mesh].primitives[0].attributes.POSITION];
  assert.ok(casingAcc.min[0] <= -0.020, `garage_window_casing minX (${casingAcc.min[0].toFixed(4)} m) must seat past deepest -0.018 m mortar recess`);
  assert.ok(casingAcc.max[1] >= 0.848, `garage_window_casing header maxY (${casingAcc.max[1].toFixed(4)} m) must overlap top brick opening`);

  // 2. Verify garage_lighting.js enables brick-wall shadow receiving + matte roughness on garage_window_casing
  //    while keeping thin sashes shadow-acne-free, and adds/toggles/disposes tape_gun_contact_shadow cleanly
  const fakeCtx = {
    createLinearGradient: () => ({ addColorStop() {} }),
    createRadialGradient: () => ({ addColorStop() {} }),
    clearRect() {}, fillRect() {}, beginPath() {}, closePath() {}, moveTo() {}, lineTo() {},
    quadraticCurveTo() {}, arc() {}, ellipse() {}, fill() {}, stroke() {}, save() {}, restore() {},
    translate() {}, rotate() {}, scale() {}, fillText() {}, strokeRect() {}
  };
  const fakeDoc = {
    createElement: () => ({ width: 512, height: 256, getContext: () => fakeCtx }),
    createElementNS: () => ({})
  };
  const ctx = { console, performance: { now: () => 0 }, document: fakeDoc, URL, Image: class { set src(_) {} } };
  ctx.globalThis = ctx; ctx.window = ctx; ctx.self = ctx;
  vm.runInNewContext(fs.readFileSync(new URL("../dist/vendor/three-bundle.js", import.meta.url), "utf8"), ctx);
  const T = ctx.THREE;

  const scene = new T.Scene();
  const shell = new T.Group();
  shell.name = "garage_shell";
  const winGroup = new T.Group();
  winGroup.name = "garage_window";
  const trimMat = new T.MeshStandardMaterial({ name: "gw_house_door_paint", roughness: 0.36 });
  const sashMesh = new T.Mesh(new T.BoxGeometry(0.24, 0.78, 1.62), trimMat);
  sashMesh.name = "garage_window";
  const casingMesh = new T.Mesh(new T.BoxGeometry(0.042, 0.86, 1.76), trimMat);
  casingMesh.name = "garage_window_casing";
  const glassMesh = new T.Mesh(new T.BoxGeometry(0.01, 0.7, 1.54), new T.MeshPhysicalMaterial({ name: "gw_window_glass", transparent: true }));
  glassMesh.name = "window_glass";
  winGroup.add(sashMesh, casingMesh, glassMesh);
  shell.add(winGroup);
  scene.add(shell);

  const tapeGun = new T.Group();
  tapeGun.name = "tape_gun";
  tapeGun.position.set(1.55, 0.90, -2.86);
  scene.add(tapeGun);

  const prevDoc = globalThis.document;
  const prevImg = globalThis.Image;
  globalThis.document = fakeDoc;
  globalThis.Image = class { set src(_) {} };
  try {
    const rig = GL.install({ THREE: T, scene });
    rig.attachShell(shell);
    assert.equal(casingMesh.receiveShadow, true, "garage_window_casing must receive brick-wall shadows to prevent dawn sun bleed");
    assert.equal(sashMesh.receiveShadow, false, "thin window sashes keep receiveShadow=false to avoid grazing sun acne");
    assert.ok(casingMesh.material.roughness >= 0.88, `garage_window_casing roughness (${casingMesh.material.roughness}) must stay matte >= 0.88`);
    assert.ok(casingMesh.material.envMapIntensity <= 0.16, "garage_window_casing envMapIntensity must clamp grazing edge aliasing");

    rig.apply(true);
    rig.update(0.05);
    const tgShadow = tapeGun.getObjectByName("tape_gun_contact_shadow");
    assert.ok(tgShadow, "tape_gun must receive a grounded tape_gun_contact_shadow child mesh");
    assert.equal(tgShadow.visible, true, "tape_gun_contact_shadow is visible when resting on workbench at y=0.90");

    // Lifting the tape gun off the workbench hides the contact shadow immediately
    tapeGun.position.y = 1.12;
    rig.update(0.05);
    assert.equal(tgShadow.visible, false, "tape_gun_contact_shadow hides while tape_gun is lifted off the workbench");

    rig.dispose();
    assert.equal(tapeGun.getObjectByName("tape_gun_contact_shadow"), undefined, "tape_gun_contact_shadow removed cleanly on dispose");
  } finally {
    globalThis.document = prevDoc;
    globalThis.Image = prevImg;
  }
});

test("north wall timber header beam seals joist seam, garage door tracks stay flush of house door, and rear-left corner bounce disposes cleanly", async () => {
  const vm = await import("node:vm");
  const fs = await import("node:fs");
  const path = await import("node:path");

  // 1. Verify garage_shell.glb includes matte timber garage_north_header_beam + garage_north_eave_baffle and trims tracks
  const shellBuf = fs.readFileSync(path.resolve("assets/garage_shell.glb"));
  const shellJson = JSON.parse(shellBuf.slice(20, 20 + shellBuf.readUInt32LE(12)).toString("utf8"));
  const headerNode = shellJson.nodes.find((n) => n.name === "garage_north_header_beam");
  const baffleNode = shellJson.nodes.find((n) => n.name === "garage_north_eave_baffle");
  const tracksNode = shellJson.nodes.find((n) => n.name === "garage_door_tracks");
  assert.ok(headerNode && headerNode.mesh !== undefined, "garage_shell.glb must include garage_north_header_beam");
  assert.ok(baffleNode && baffleNode.mesh !== undefined, "garage_shell.glb must include garage_north_eave_baffle");
  assert.ok(tracksNode && tracksNode.mesh !== undefined, "garage_shell.glb must include garage_door_tracks");

  const hdrAcc = shellJson.accessors[shellJson.meshes[headerNode.mesh].primitives[0].attributes.POSITION];
  assert.ok(hdrAcc.min[2] <= -3.17 && hdrAcc.max[2] >= -2.93,
    `garage_north_header_beam z=[${hdrAcc.min[2].toFixed(3)}, ${hdrAcc.max[2].toFixed(3)}] must seal north brick into first joist`);
  assert.ok(hdrAcc.min[1] <= 2.762 && hdrAcc.max[1] >= 3.00,
    `garage_north_header_beam y=[${hdrAcc.min[1].toFixed(3)}, ${hdrAcc.max[1].toFixed(3)}] must cover joist bottom to ceiling`);

  const trackMinZ = Math.min(...shellJson.meshes[tracksNode.mesh].primitives.map((p) => shellJson.accessors[p.attributes.POSITION].min[2]));
  assert.ok(trackMinZ >= -2.42,
    `garage_door_tracks local minZ (${trackMinZ.toFixed(3)} m) must stop cleanly clear of the house-door left casing`);

  // 2. Verify garage_lighting.js configures matte shadow-receiving north header beam, north eave apron, and clean corner bounce teardown
  const fakeDoc = {
    createElement: () => ({ width: 256, height: 128, getContext: () => ({ createLinearGradient: () => ({ addColorStop() {} }), createRadialGradient: () => ({ addColorStop() {} }), clearRect() {}, fillRect() {}, beginPath() {}, closePath() {}, moveTo() {}, lineTo() {}, ellipse() {}, fill() {} }) }),
    createElementNS: () => ({})
  };
  const ctx = { console, performance: { now: () => 0 }, document: fakeDoc, URL, Image: class { set src(_) {} } };
  ctx.globalThis = ctx; ctx.window = ctx; ctx.self = ctx;
  vm.runInNewContext(fs.readFileSync(new URL("../dist/vendor/three-bundle.js", import.meta.url), "utf8"), ctx);
  const T = ctx.THREE;

  const scene = new T.Scene();
  const shell = new T.Group();
  shell.name = "garage_shell";
  const hdrMesh = new T.Mesh(new T.BoxGeometry(6.8, 0.24, 0.25), new T.MeshStandardMaterial({ name: "gw_header_timber", roughness: 0.6 }));
  hdrMesh.name = "garage_north_header_beam";
  shell.add(hdrMesh);
  scene.add(shell);

  const prevDoc = globalThis.document;
  const prevImg = globalThis.Image;
  globalThis.document = fakeDoc;
  globalThis.Image = class { set src(_) {} };
  try {
    const rig = GL.install({ THREE: T, scene });
    rig.attachShell(shell);
    assert.equal(hdrMesh.receiveShadow, true, "garage_north_header_beam receives shadows");
    assert.equal(hdrMesh.castShadow, true, "garage_north_header_beam casts shadows");
    assert.ok(hdrMesh.material.roughness >= 0.92, "garage_north_header_beam stays matte >= 0.92");
    assert.ok(shell.getObjectByName("garage_north_eave_shadow_apron"), "garage_north_eave_shadow_apron seals north eave shadow map");

    const rlBounce = scene.getObjectByName("garage_rear_left_corner_bounce");
    assert.ok(rlBounce && rlBounce.isSpotLight, "garage_rear_left_corner_bounce exists");
    assert.equal(rlBounce.userData.ptIgnore, true, "garage_rear_left_corner_bounce is raster-only");

    rig.dispose();
    assert.equal(scene.getObjectByName("garage_rear_left_corner_bounce"), undefined, "garage_rear_left_corner_bounce removed on dispose");
  } finally {
    globalThis.document = prevDoc;
    globalThis.Image = prevImg;
  }
});
