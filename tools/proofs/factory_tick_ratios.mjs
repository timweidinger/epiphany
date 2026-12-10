// Proof for the load-tolerant factory timing (tests/load_tolerant_timing.mjs): prints the Mega-Line tick
// ratio six times at normal speed and six times with every tick run three times (a 3x slowdown).
// Usage: node tools/proofs/factory_tick_ratios.mjs
import { createRequire } from "node:module";
const root = process.argv[2] || new URL("../..", import.meta.url).pathname;
const { measureTickRatio } = await import(root + "/tests/load_tolerant_timing.mjs");
const fsim = createRequire(import.meta.url)(root + "/factory_sim.js");
const out = [];
for (const slow of [1, 3]) for (let k = 0; k < 6; k++) {
  const f = fsim.createMegaLineFactory();
  const t = measureTickRatio(() => { for (let i = 0; i < slow; i++) fsim.stepFactory(f, 0.016, null); });
  out.push(`x${slow} median ${t.median.toFixed(2)} p90 ${t.p90.toFixed(2)}`);
}
console.log(out.join("\n"));
