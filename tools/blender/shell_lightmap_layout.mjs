// Writes the garage room layout as JSON for tools/blender/shell_lightmap.py: each LAYOUT move as a column-major
// glTF matrix with its garage.glb node names, the nodes removed at run time, and the garage.glb nodes the world
// GLBs replace. Reads garage_world.js itself, so the bake places everything exactly where the game does.
// Usage: node tools/blender/shell_lightmap_layout.mjs <out.json>
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "../..");
const world = require(path.join(root, "garage_world.js"));
const src = fs.readFileSync(path.join(root, "garage_world.js"), "utf8");
const removedMatch = src.match(/const LAYOUT_REMOVED = (\[[^\]]*\])/);
const removed = removedMatch ? JSON.parse(removedMatch[1].replace(/'/g, "\"")) : [];

const out = {
  moves: world.LAYOUT.map((m) => ({ nodes: m.nodes, matrix: world.moveMatrix(m) })),
  removed,
  supersedes: Object.values(world.SUPERSEDES).flat(),
};
fs.writeFileSync(process.argv[2], JSON.stringify(out, null, 1));
console.log(`[layout] ${out.moves.length} moves, ${out.removed.length} removed, ${out.supersedes.length} superseded`);
