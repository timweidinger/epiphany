import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { createSim } = require("../car_steam.js");

const seam = (sim) => { sim.frame.origin = [0, 1, 0]; sim.frame.axisX = [1, 0, 0]; sim.frame.dir = [0, 1, 0]; sim.reset(); return sim; };

test("steam leaves along the seam's width and rises", () => {
  const sim = seam(createSim({ halfWidthX: 0.45, wind: [0, 0, 0] }));
  for (let i = 0; i < sim.count; i++) assert.ok(Math.abs(sim.pos[i * 3]) <= 0.45 + 1e-6, "spawns within the seam");
  for (let t = 0; t < 3; t += 1 / 30) sim.step(1 / 30);
  let live = 0, above = 0;
  for (let i = 0; i < sim.count; i++) {
    if (sim.age[i] <= 0.3) continue;
    live++;
    if (sim.pos[i * 3 + 1] > 1.1) above++;
  }
  assert.ok(live > sim.count / 2 && above === live, "older puffs are above the seam");
});

test("puffs thin out as they age and vanish at intensity 0", () => {
  const sim = seam(createSim());
  for (let t = 0; t < 2; t += 1 / 30) sim.step(1 / 30);
  const i = [...Array(sim.count).keys()].find((k) => sim.age[k] > 0.2 && sim.age[k] < sim.life[k] * 0.5);
  const young = sim.opacity(i);
  sim.age[i] = sim.life[i] * 0.95;
  assert.ok(sim.opacity(i) < young * 0.2);
  sim.setIntensity(0);
  assert.equal(sim.opacity(i), 0);
});

test("the same seed gives the same plume", () => {
  const a = seam(createSim({ seed: 3 })), b = seam(createSim({ seed: 3 }));
  for (let t = 0; t < 1; t += 1 / 30) { a.step(1 / 30); b.step(1 / 30); }
  assert.deepEqual(Array.from(a.pos), Array.from(b.pos));
});
