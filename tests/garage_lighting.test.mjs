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
    fillRect() {}, beginPath() {}, moveTo() {}, lineTo() {}, ellipse() {}, fill() {}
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
  const glassMat = new T.MeshPhysicalMaterial({ name: "gw_window_glass", opacity: 0.3, transparent: true });
  const glass = new T.Mesh(new T.BoxGeometry(0.01, 0.7, 1.54), glassMat);
  glass.name = "window_glass";
  const backdrop = new T.Mesh(new T.PlaneGeometry(2, 2), new T.MeshStandardMaterial({ name: "gw_night_backdrop" }));
  backdrop.name = "window_backdrop";
  winGroup.add(glass, backdrop);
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
    assert.equal(ext.material.side, T.DoubleSide, "exterior backplate is DoubleSide");
    assert.equal(ext.material.userData.act1NoDim, true, "exterior backplate opts out of room light dimming");
    assert.equal(ext.userData.skipLightmap, true, "exterior backplate opts out of shell lightmap");
    assert.equal(ext.material.lightMap, null, "exterior backplate never samples shell lightmap");
    const dawnR = ext.material.color.r;
    rig.apply(false);
    assert.ok(ext.material.color.r < dawnR * 0.5, "night window tint is markedly darker than dawn");
    assert.equal(floorBounce.visible, false, "dawn_floor_bounce turns off on return to night");
    assert.equal(floorBounce.intensity, 0, "dawn_floor_bounce intensity resets to 0 at night");
    assert.equal(rig.dustMotes.visible, false, "dust motes hide on return to night");
    assert.equal(rig.dustMotes.material.uniforms.uOpacity.value, 0, "dust mote opacity resets to 0 at night");
    assert.equal(beamMat.uniforms.uOpacity.value, 0.012, "window beam opacity restores night value on return to night");

    // Verify clean disposal removes owned objects and leaves zero dangling motes/exterior/caps.
    const prevBeforeRender = scene.onBeforeRender;
    assert.equal(typeof prevBeforeRender, "function");
    assert.ok(scene.getObjectByName("garage_ceiling_bounce_car"), "subtle ceiling bounce fill created");
    assert.ok(scene.getObjectByName("garage_upper_wall_bounce"), "subtle upper-wall bounce fill created");
    assert.equal(scene.getObjectByName("garage_ceiling_bounce_car").userData.ptIgnore, true);
    assert.equal(scene.getObjectByName("garage_upper_wall_bounce").userData.ptIgnore, true);
    rig.dispose();
    assert.equal(scene.getObjectByName("window_dust_motes"), undefined, "dust motes removed on dispose");
    assert.equal(scene.getObjectByName("dawn_floor_bounce"), undefined, "dawn floor bounce removed on dispose");
    assert.equal(scene.getObjectByName("garage_ceiling_bounce_car"), undefined, "ceiling bounce removed on dispose");
    assert.equal(scene.getObjectByName("garage_upper_wall_bounce"), undefined, "upper-wall bounce removed on dispose");
    assert.equal(shell.getObjectByName("garage_window_exterior"), undefined, "window exterior removed on dispose");
    assert.equal(shell.getObjectByName("garage_sun_shadow_cap"), undefined, "shadow cap removed on dispose");
  } finally {
    globalThis.document = prevDoc;
    globalThis.Image = prevImg;
  }
});
