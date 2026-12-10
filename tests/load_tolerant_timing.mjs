// Load-tolerant tick timing for the factory stress tests. Wall-clock milliseconds swing several times over
// when the machine is busy, so each tick is timed against a fixed calibration workload run right before it
// in the same process: load slows both alike and cancels out of the ratio. Load only ever adds time, so the
// quietest of several windows is the truest. A ratio near 1.2 is normal here; a 3x slower tick reads 3.5+.
// Only the median is checked: the slowest ticks (tail latency) still swing with load even against the
// calibration, so a tail limit either flakes or is too loose to catch anything.

const calibObjs = Array.from({ length: 3000 }, (_, i) => ({ x: i % 13, y: i % 5, v: 0.2 + (i % 9) * 0.05, stage: i & 3 }));

// Part-like work: move 3,000 objects along a 13 m line, advance their stage at the end, sum a distance.
function calibrate() {
  let acc = 0;
  for (let r = 0; r < 32; r++) {
    for (let i = 0; i < calibObjs.length; i++) {
      const o = calibObjs[i];
      o.x += o.v * 0.016;
      if (o.x > 13) { o.x -= 13; o.stage = (o.stage + 1) & 3; }
      acc += Math.sqrt(o.x * o.x + o.y * o.y) * (o.stage + 1);
    }
  }
  return acc;
}

function at(sorted, q) {
  return sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * q))];
}

// Runs step() for 30 warm-up ticks, then 4 windows of 80 timed ticks. Returns the lowest median of
// (tick time / calibration time) across the windows.
export function measureTickRatio(step) {
  let sink = 0;
  for (let i = 0; i < 30; i++) { step(); sink += calibrate(); }
  const best = { median: Infinity };
  for (let w = 0; w < 4; w++) {
    const ratios = [];
    for (let i = 0; i < 80; i++) {
      const a = performance.now();
      sink += calibrate();
      const b = performance.now();
      step();
      const c = performance.now();
      ratios.push((c - b) / Math.max(1e-3, b - a));
    }
    ratios.sort((x, y) => x - y);
    best.median = Math.min(best.median, at(ratios, 0.5));
  }
  if (!Number.isFinite(sink)) throw new Error("calibration result unused");
  return best;
}

// Limit for the Mega-Line tick against the calibration: about twice the normal ratio. A 3x slower tick fails.
export const MAX_MEDIAN_RATIO = 2.5;
