// Writes the garage's canonical light list (garage_lighting.js FIXTURES, the same list raster and the path
// tracer build from) as JSON for tools/blender/shell_lightmap.py.
// Usage: node tools/blender/shell_lightmap_fixtures.mjs <out.json>
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "../..");
const lighting = require(path.join(root, "garage_lighting.js"));
if (!lighting.FIXTURES) {
  console.error("[fixtures] garage_lighting.js has no FIXTURES export yet");
  process.exit(1);
}
// Colors as the game computes them (kelvinRgb, white-balanced like raster and the path tracer)
const out = Object.assign({}, lighting.FIXTURES, {
  list: lighting.FIXTURES.list.map((f) => (f.kelvin ? Object.assign({ color: lighting.kelvinRgb(f.kelvin) }, f) : f)),
});
fs.writeFileSync(process.argv[2], JSON.stringify(out, null, 1));
console.log(`[fixtures] wrote ${process.argv[2]}`);
