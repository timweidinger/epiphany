import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

test("player_body.glb is a light shadow body with stand, crouch and seated clips, facing -z", () => {
  const buf = fs.readFileSync(path.join(ROOT, "assets", "player_body.glb"));
  const gltf = JSON.parse(buf.toString("utf8", 20, 20 + buf.readUInt32LE(12)));
  let tris = 0;
  for (const m of gltf.meshes) for (const p of m.primitives) tris += gltf.accessors[p.indices].count / 3;
  assert.ok(tris >= 5000 && tris <= 10000, `${tris} triangles`);
  const clips = gltf.animations.map((a) => a.name.split("|")[1]).sort();
  assert.deepEqual(clips, ["crouch", "seated_car", "stand"]);
  const root = gltf.nodes.find((n) => n.name === "player_body");
  assert.ok(root && root.rotation && Math.abs(Math.abs(root.rotation[1]) - 1) < 1e-4, "root turned 180 degrees about y");
  assert.ok(gltf.skins.length === 1 && gltf.nodes.some((n) => n.name === "hips"), "crew skeleton");
});
