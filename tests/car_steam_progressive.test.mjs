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
