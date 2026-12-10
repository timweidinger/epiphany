import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const GL = require("../garage_lighting.js");

const vec = () => ({ x: 0, y: 0, z: 0, set(x, y, z) { Object.assign(this, { x, y, z }); } });
const col = () => ({ hex: 0, setHex(h) { this.hex = h; } });
const light = () => ({ intensity: 1, position: vec(), color: col(), groundColor: col(), target: { position: vec(), updateMatrixWorld() {} }, shadow: {} });

test("garage lighting puts the key at the shop fixture with shadows and rebalances per time of day", () => {
  const names = ["hemiLight", "benchSpot", "edisonLight", "shelfAccentLight", "windowLight", "dawnDoorLight", "bayWarmLight", "dynoBenchKey"];
  const lights = Object.fromEntries(names.map((n) => [n, light()]));
  const shadowed = [];
  const scene = { environmentIntensity: 1 };
  const rig = GL.install({ scene, lights, lookdev: { applyCleanShadowBias: (l) => { l.castShadow = true; shadowed.push(l); } } });

  assert.deepEqual([lights.bayWarmLight.position.x, lights.bayWarmLight.position.y, lights.bayWarmLight.position.z], GL.SHOP_FIXTURE);
  assert.ok(shadowed.includes(lights.bayWarmLight) && shadowed.includes(lights.benchSpot));
  assert.equal(scene.environmentIntensity, GL.BALANCE.night.environment);
  assert.equal(lights.shelfAccentLight.intensity, 0, "unmotivated fills are off at night");
  assert.equal(rig.lightMapScale, GL.LIGHTMAP_SCALE);

  rig.apply(true);
  assert.equal(scene.environmentIntensity, GL.BALANCE.morning.environment);
  assert.equal(lights.bayWarmLight.intensity, GL.BALANCE.morning.overheadKey);
  assert.equal(lights.windowLight.color.hex, 0xffd9a8, "morning window light is a low-sun warm, not amber");
  const t = lights.windowLight.target.position;
  assert.deepEqual([t.x, t.y, t.z], [0.9, 1.0, -3.0], "the low sun lands where the player sees it");
  assert.equal(lights.windowLight.intensity, GL.BALANCE.morning.windowLight);
  rig.apply(false);
  assert.deepEqual([t.x, t.y, t.z], [0, 0, 0], "night restores the moonlight aim");
});
