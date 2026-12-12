import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { createSim, layerGate } = require("../car_steam.js");

function runAt(intensity, seconds) {
  const sim = createSim({ seed: 11, wind: [0, 0, 0], seamCenterX: 0 });
  sim.frame.origin = [0, 1, 0];
  sim.setIntensity(intensity);
  sim.reset();
  for (let t = 0; t < seconds; t += 1 / 30) sim.step(1 / 30);
  let visible = 0, maxY = 1, sumSize = 0, maxSize = 0, minSize = Infinity;
  const activeLayers = new Set();
  for (let i = 0; i < sim.count; i++) {
    const op = sim.opacity(i);
    if (op > 0.002) {
      visible++;
      activeLayers.add(sim.layer[i]);
      const y = sim.pos[i * 3 + 1];
      if (y > maxY) maxY = y;
      const sz = sim.size(i);
      sumSize += sz;
      if (sz > maxSize) maxSize = sz;
      if (sz < minSize) minSize = sz;
    }
  }
  return { visible, activeLayers, maxY, avgSize: visible ? sumSize / visible : 0, maxSize, minSize };
}

test("overheat steam progresses from faint low hood-gap wisps to tall multi-layer radiator plumes", () => {
  assert.ok(layerGate(0, 0.15) > 0, "wisp layer opens at low overheat intensity");
  assert.equal(layerGate(1, 0.15), 0, "mid radiator plumes stay off at 0.15 intensity");
  assert.equal(layerGate(2, 0.35), 0, "upper billowing clouds stay off below 0.44 intensity");
  assert.ok(layerGate(2, 0.9) > 0.8, "upper billowing clouds open strongly at full overheat");

  const low = runAt(0.18, 2.5);
  const high = runAt(0.95, 2.5);
  assert.ok(low.visible > 15, "low overheat emits visible wisps");
  assert.equal(low.activeLayers.size, 1, "low overheat stays on the hood-gap wisp layer only");
  assert.equal(high.activeLayers.size, 3, "high overheat engages all three plume layers");
  assert.ok(high.visible > low.visible * 2, "high overheat activates far more overlapping puffs");
  assert.ok(high.maxY > low.maxY + 0.5, "high overheat plumes rise much higher across the windshield");
  assert.ok(high.avgSize > low.avgSize * 1.6, "high overheat puffs billow wider than early wisps");
  assert.ok(high.maxSize / high.minSize > 4, "full overheat exhibits wide puff scale variety");
});

test("moving-car early hood steam carries forward slipstream momentum and rises above windshield wipers", () => {
  const sim = createSim({ seed: 19, wind: [0, 0, 0], seamCenterX: 0 });
  sim.setIntensity(0.34);
  sim.frame.origin = [0, 0.745, 0];
  sim.frame.emitterVel = [0, 0, -14];
  sim.reset();
  let z = 0;
  for (let s = 0; s < 60; s++) {
    z -= 14 / 30;
    sim.frame.origin = [0, 0.745, z];
    sim.frame.emitterVel = [0, 0, -14];
    sim.step(1 / 30);
  }
  // Check puffs stay in the visible hood/windshield band ahead of the driver (+0.2..+2.8 m behind front seam) and lift above wipers (y > 1.05 m).
  let visibleOverWipers = 0;
  for (let i = 0; i < sim.count; i++) {
    if (sim.opacity(i) > 0.02) {
      const py = sim.pos[i * 3 + 1];
      const relZ = sim.pos[i * 3 + 2] - z;
      if (py > 1.02 && relZ > 0.1 && relZ < 3.2) visibleOverWipers++;
    }
  }
  assert.ok(visibleOverWipers >= 10, `early moving-car steam rises visibly over wipers (got ${visibleOverWipers} puffs)`);

  // Moving-car hood wisps elongate into directional wind-sheared ribbons (stretch >= 2.0), whereas stationary plumes remain isotropic (stretch === 1.0).
  let shearedCount = 0;
  for (let i = 0; i < sim.count; i++) {
    if (sim.opacity(i) > 0.01 && sim.stretch(i) >= 2.0) shearedCount++;
  }
  assert.ok(shearedCount >= 20, `moving-car wisps form elongated wind-sheared ribbons (got ${shearedCount})`);

  const stat = createSim({ seed: 19, wind: [0, 0, 0], seamCenterX: 0 });
  stat.setIntensity(0.75);
  stat.frame.origin = [0, 0.745, 0];
  stat.frame.emitterVel = [0, 0, 0];
  stat.reset();
  for (let s = 0; s < 45; s++) stat.step(1 / 30);
  for (let i = 0; i < stat.count; i++) {
    assert.equal(stat.stretch(i), 1.0, "stationary radiator steam remains isotropic billowing clouds");
  }
});

test("passenger-side right-cowl hood steam pitches rearward into the windshield airstream on world +X drive heading", () => {
  // Real Drive Home car drives along world +X: emitter axisX = [0,0,1] (passenger/right), axisY = [0,1,0], axisZ = [-1,0,0] (rearward).
  const sim = createSim({ seed: 23 });
  sim.setIntensity(0.40);
  sim.frame.axisX = [0, 0, 1];
  sim.frame.axisY = [0, 1, 0];
  sim.frame.axisZ = [-1, 0, 0];
  let x = 1350;
  sim.frame.origin = [x, 0.747, 55.7];
  sim.frame.emitterVel = [14, 0, 0];
  sim.reset();
  for (let s = 0; s < 65; s++) {
    x += 14 / 30;
    sim.frame.origin = [x, 0.747, 55.7];
    sim.frame.emitterVel = [14, 0, 0];
    sim.step(1 / 30);
  }
  let rightCount = 0, sumRearRight = 0, sumUpRight = 0;
  let leftCount = 0, sumRearLeft = 0;
  for (let i = 0; i < sim.count; i++) {
    if (sim.opacity(i) <= 0.01 || sim.layer[i] !== 0) continue;
    const lat = sim.pos[i * 3 + 2] - 55.7; // dot(pos - origin, axisX)
    const rearComp = -sim.streakDir[i * 3]; // dot(streakDir, axisZ = [-1,0,0])
    const upComp = sim.streakDir[i * 3 + 1];
    if (lat > 0.12) {
      rightCount++;
      sumRearRight += rearComp;
      sumUpRight += upComp;
    } else if (lat < -0.12) {
      leftCount++;
      sumRearLeft += rearComp;
    }
  }
  assert.ok(rightCount >= 10, `passenger right-cowl emits visible wisps (got ${rightCount})`);
  assert.ok(leftCount >= 10, `driver left-cowl emits visible wisps (got ${leftCount})`);
  const avgRearRight = sumRearRight / rightCount;
  const avgUpRight = sumUpRight / rightCount;
  const avgRearLeft = sumRearLeft / leftCount;
  assert.ok(avgRearRight > 0.55, `right-cowl wisps shear strongly rearward along windshield airstream (got rear=${avgRearRight.toFixed(3)})`);
  assert.ok(avgUpRight < 0.60, `right-cowl wisps do not rise as a straight vertical column (got up=${avgUpRight.toFixed(3)})`);
  assert.ok(avgRearRight >= avgRearLeft - 0.05, `right-cowl rearward shear (${avgRearRight.toFixed(3)}) matches or exceeds driver side (${avgRearLeft.toFixed(3)})`);
});
