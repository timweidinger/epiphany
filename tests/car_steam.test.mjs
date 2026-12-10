import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { createSim } = require("../car_steam.js");

const seam = (sim) => { sim.frame.origin = [0, 1, 0]; sim.reset(); return sim; };

test("steam comes from the grille and the hood's front and side seams, then rises", () => {
  const o = { wind: [0, 0, 0], seamCenterX: 0 };
  const sim = seam(createSim(o));
  const d = sim.options;
  let front = 0, grille = 0, sides = 0;
  for (let i = 0; i < sim.count; i++) {
    const x = sim.pos[i * 3], y = sim.pos[i * 3 + 1] - 1, z = sim.pos[i * 3 + 2];
    assert.ok(Math.abs(x) <= d.hoodHalfWidth + 0.01, "within the hood's width");
    if (y < -0.05) grille++;
    else if (Math.abs(Math.abs(x) - d.hoodHalfWidth) < 1e-6 && z > 0.01) sides++;
    else front++;
  }
  assert.ok(front > 0 && grille > 0 && sides > 0, "all three openings emit");
  for (let t = 0; t < 3; t += 1 / 30) sim.step(1 / 30);
  let live = 0, sum = 0;
  for (let i = 0; i < sim.count; i++) if (sim.age[i] > 0.8) { live++; sum += sim.pos[i * 3 + 1]; }
  assert.ok(live > sim.count / 4 && sum / live > 1.2, "older puffs have lifted off");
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
