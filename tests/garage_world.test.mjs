import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const require = createRequire(import.meta.url);
const world = require("../garage_world.js");

function glb(name) {
  const buf = fs.readFileSync(path.join(ROOT, "assets", name));
  assert.equal(buf.toString("ascii", 0, 4), "glTF");
  const gltf = JSON.parse(buf.subarray(20, 20 + buf.readUInt32LE(12)).toString("utf8"));
  return { bytes: buf.length, gltf, names: new Set(gltf.nodes.map((n) => n.name)) };
}

// Every node the Act 1 game code looks up by name (game.html: getObjectByName and the part_NN regex).
const GAME_NODES = [
  "prop_dyno_rig", "dyno_gauge_needle", "dyno_fluid", "prop_ship_box", "prop_ship_lid", "prop_phone", "prop_phone_handset",
  "prop_car", "prop_house_door", "prop_lamp", "workbench", "assembly_mat",
];
const VALVE_PARTS = Array.from({ length: 20 }, (_, i) => `part_${String(i + 1).padStart(2, "0")}`);
const WORLD_GLBS = { shell: "garage_shell", car: "garage_car" };

test("every node the game looks up exists in garage.glb or in the world GLB that replaces it", () => {
  const garage = glb("garage.glb");
  const replaced = new Map();
  for (const [part, base] of Object.entries(WORLD_GLBS)) {
    const names = glb(base + ".glb").names;
    for (const n of world.SUPERSEDES[part]) replaced.set(n, names);
  }
  for (const name of GAME_NODES) {
    const where = replaced.get(name) || garage.names;
    assert.ok(where.has(name), `${name} is missing from ${replaced.has(name) ? "its world GLB" : "garage.glb"}`);
  }
  const valve = glb("thermolock82.glb").names;
  for (const name of VALVE_PARTS) assert.ok(valve.has(name), `${name} is missing from thermolock82.glb`);
});

for (const [part, base] of Object.entries(WORLD_GLBS)) {
  test(`${base}.glb holds every node in its contract and stays under 25 MiB`, () => {
    const contract = JSON.parse(fs.readFileSync(path.join(ROOT, "assets", base + ".json"), "utf8"));
    const { bytes, gltf, names } = glb(base + ".glb");
    assert.ok(bytes <= 25 * 1024 * 1024, `${base}.glb is ${bytes} bytes`);
    assert.ok(gltf.extensionsUsed.includes("KHR_draco_mesh_compression"));
    for (const name of contract.requiredNodes) assert.ok(names.has(name), `${base}.glb is missing node ${name}`);
    assert.deepEqual([...world.SUPERSEDES[part]].sort(), [...contract.supersedesInGarageGlb].sort());
    for (const box of contract.collisionBoxes) {
      assert.match(box.name, /^col_/);
      assert.ok(box.half.every((h) => h > 0), `${box.name} has an empty extent`);
    }
  });
}

test("the garage door sections stack from the floor and each has its own pivot", () => {
  const { gltf } = glb("garage_shell.glb");
  const contract = JSON.parse(fs.readFileSync(path.join(ROOT, "assets", "garage_shell.json"), "utf8")).garageDoor;
  const y = [0, 1, 2, 3].map((i) => gltf.nodes.find((n) => n.name === `garage_door_panel_${i}`).translation[1]);
  for (let i = 1; i < 4; i++) assert.ok(Math.abs(y[i] - y[i - 1] - contract.sectionHeight) < 1e-3, `section ${i} is not one section above section ${i - 1}`);
  assert.ok(Math.abs(y[3] + contract.sectionHeight - contract.height) < 1e-3, "the top section does not end at the door height");
});
