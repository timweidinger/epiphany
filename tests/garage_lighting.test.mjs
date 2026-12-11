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
