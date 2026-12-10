import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";
import { loadPartVertices, loadBenchPropVertices, worldBox, overlapDepth } from "./helpers/thermolock_geometry.mjs";

const require = createRequire(import.meta.url);
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const sim = require("../sim.js");
const spec = JSON.parse(fs.readFileSync(path.join(ROOT, "assets/thermolock82.json"), "utf8"));
const part = (i) => spec.parts["part_" + String(i).padStart(2, "0")];
const center = spec.assemblyCenterWorld;
const mat = spec.matCenterWorld;
// The black mat in garage.glb: 0.86 m wide by 0.50 m deep around matCenterWorld (tools/blender/thermolock82.py).
const MAT_HALF_X = 0.43;
const MAT_HALF_Z = 0.25;
const TOUCH = 0.0005; // m of box overlap still counted as touching, not intersecting
const gameHtml = fs.readFileSync(path.join(ROOT, "game.html"), "utf8");
const explodeScale = Number(/CAD_GLB_EXPLODE_SCALE = ([0-9.]+)/.exec(gameHtml)[1]);
const explodeLift = Number(/CAD_GLB_EXPLODE_LIFT = ([0-9.]+)/.exec(gameHtml)[1]);

const vertsPromise = loadPartVertices(ROOT);
const trayBox = async (i) => worldBox((await vertsPromise)[i], part(i).trayPos, part(i).trayRot);
// Part a of the assembly at explode factor f; the whole assembly rises by the eased factor times the lift.
const assembledBox = async (a, f) => {
  const p = sim.computeExplodedPosition(part(a).installedPos, part(a).explodedOffset, f, explodeScale);
  const lift = explodeLift * (f >= 1 ? 1 : f * f * (3 - 2 * f));
  return worldBox((await vertsPromise)[a], [center[0] + p[0], center[1] + lift + p[1], center[2] + p[2]], part(a).installedRot || [0, 0, 0]);
};

test("the assembly never sits on or in a tray part, at any step and through the exploded view", async () => {
  const hits = [];
  for (let step = 0; step <= 20; step++) {
    for (const factor of [0, 0.25, 0.5, 0.75, 1]) {
      for (let a = 1; a <= step; a++) {
        const seated = await assembledBox(a, factor);
        for (let t = step + 1; t <= 20; t++) {
          const depth = overlapDepth(seated, await trayBox(t));
          if (depth > TOUCH) hits.push(`step ${step}, explode ${factor}: part ${a} overlaps tray part ${t} by ${(depth * 1000).toFixed(1)} mm`);
        }
      }
    }
  }
  assert.deepEqual(hits, []);
});

test("the assembled and exploded valve stays clear of the props on the bench", async () => {
  const props = await loadBenchPropVertices(ROOT);
  assert.ok(props.bench_tools && props.bench_tools.length > 100, "bench props decode");
  const hits = [];
  for (const factor of [0, 0.25, 0.5, 0.75, 1]) {
    for (let a = 1; a <= 20; a++) {
      const b = await assembledBox(a, factor);
      for (const [name, verts] of Object.entries(props)) {
        const inside = verts.filter((v) => v.every((c, i) => c > b.min[i] + TOUCH && c < b.max[i] - TOUCH)).length;
        if (inside) hits.push(`explode ${factor}: part ${a} runs into ${name} (${inside} vertices inside)`);
      }
    }
  }
  assert.deepEqual(hits, []);
});

test("every tray part lies on the mat, apart from the others", async () => {
  const problems = [];
  for (let i = 1; i <= 20; i++) {
    const b = await trayBox(i);
    if (Math.abs(b.min[1] - mat[1]) > 0.003) problems.push(`part ${i} rests ${((b.min[1] - mat[1]) * 1000).toFixed(1)} mm off the mat`);
    if (b.min[0] < mat[0] - MAT_HALF_X || b.max[0] > mat[0] + MAT_HALF_X || b.min[2] < mat[2] - MAT_HALF_Z || b.max[2] > mat[2] + MAT_HALF_Z) {
      problems.push(`part ${i} hangs over the mat edge`);
    }
    for (let j = i + 1; j <= 20; j++) {
      const depth = overlapDepth(b, await trayBox(j));
      if (depth > TOUCH) problems.push(`tray parts ${i} and ${j} overlap by ${(depth * 1000).toFixed(1)} mm`);
    }
  }
  assert.deepEqual(problems, []);
});

test("the Blender builder lays out the tray the same way as the manifest", () => {
  const src = fs.readFileSync(path.join(ROOT, "tools/blender/thermolock82.py"), "utf8");
  for (let i = 1; i <= 20; i++) {
    const m = new RegExp(`\\("part_${String(i).padStart(2, "0")}", ${i}, .*?\\n\\s+\\[[^\\]]*\\], \\[[^\\]]*\\], \\[([^\\]]*)\\], \\[[^\\]]*\\], ([0-9.]+)\\),`, "s").exec(src);
    assert.ok(m, `part ${i} spec row`);
    const [x, z] = m[1].split(",").map(Number);
    const local = part(i).trayLocalPos;
    assert.deepEqual([x, Number(m[2]), z], local, `part ${i}`);
  }
});
