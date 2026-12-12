import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import crypto from "node:crypto";
import { createRequire } from "node:module";
import { parseGlb } from "../tools/build_collision.mjs";

const require = createRequire(import.meta.url);
const FP = require("../fp_controls.js");
const R = FP.TUNING.bodyRadius;
const repo = new URL("..", import.meta.url).pathname;
const read = (rel) => fs.readFileSync(repo + rel);

// The prologue spaces, each map their contract writes, the spawn node and the spots the story walks the player to.
const SPACES = [
  { contract: "assets/plant_lot.json", spawn: "plant_lot_player_stand",
    spots: { "in front of the employee door": [0.3, 1.2], "beside the player's car": "plant_lot_player_stand", "the smokers' bench": "plant_lot_coworker_smoker" } },
  { contract: "assets/plant_entrance.json", spawn: "plant_entrance_spawn",
    spots: { "the time clock": [0.45, -13.15], "the player's locker": "plant_entrance_locker_stand", "the changing spot": "plant_entrance_locker_change",
      "the locker room door": "plant_entrance_locker_room_zone", "a standing coworker": "plant_locker_talk_1", "the listening spot": "plant_locker_player_listen", "the break room": [-4.3, -7.6],
      "the floor doors": [0.0, -15.7] } },
  { contract: "assets/plant_floor.json", spawn: "plant_floor_spawn",
    spots: { "the station": "plant_floor_station", "the supervisor's stop": "plant_floor_supervisor_stop", "Dale's start": "plant_floor_dale_start",
      "the player's office chair": [22.85, -18.45], "the all-hands player spot": "plant_floor_allhands_player",
      "the all-hands gather point": "plant_floor_allhands_zone", "the all-hands front row": "plant_floor_allhands_crowd_1",
      "the all-hands back row": "plant_floor_allhands_crowd_6" } },
];
const REGEN = (c) => `Rebuild it: blender --background --python tools/blender/${c.replace("assets/", "").replace(".json", ".py")} && node tools/build_collision.mjs ${c}`;

// Plant-frame (x, z) of a top-level marker under the GLB's root.
function nodeXZ(json, name) {
  const n = json.nodes.find((x) => x.name === name);
  assert.ok(n, `node ${name} is missing`);
  const t = n.translation || [0, 0, 0];
  return [t[0], t[2]];
}

function maps(spec) {
  const c = spec.collision;
  return c.sets ? Object.entries(c.sets) : [["default", c.out]];
}

test("each plant collision map was built from the current GLB and spec", () => {
  for (const s of SPACES) {
    const spec = JSON.parse(read(s.contract));
    const sha = crypto.createHash("sha256").update(read(spec.glb)).digest("hex");
    for (const [set, out] of maps(spec)) {
      const map = JSON.parse(read(out));
      assert.deepEqual(map.sources, [{ path: spec.glb, sha256: sha }], `${out} (${set}) is stale. ${REGEN(s.contract)}`);
      assert.equal(map.cell, spec.collision.cell, `${out}: cell size changed. ${REGEN(s.contract)}`);
      assert.ok(Math.abs(map.x0 - spec.collision.bounds.x[0]) < 1e-3 && Math.abs(map.z0 - spec.collision.bounds.z[0]) < 1e-3,
        `${out}: bounds changed. ${REGEN(s.contract)}`);
    }
  }
});

test("the story's spots in each plant space can be walked to from its spawn", () => {
  for (const s of SPACES) {
    const spec = JSON.parse(read(s.contract));
    const { json } = parseGlb(read(spec.glb));
    const [sx, sz] = nodeXZ(json, s.spawn);
    for (const [set, out] of maps(spec)) {
      const nav = FP.createNav(JSON.parse(read(out)), { x: sx, z: sz, yaw: 0, pitch: 0 });
      for (const [label, at] of Object.entries(s.spots)) {
        const [x, z] = typeof at === "string" ? nodeXZ(json, at) : at;
        assert.ok(nav.canStand(x, z, R), `${s.contract} (${set}): cannot reach ${label} at (${x.toFixed(2)}, ${z.toFixed(2)})`);
      }
    }
  }
});

test("the floor's office is closed off by its door, and only by its door", () => {
  const spec = JSON.parse(read("assets/plant_floor.json"));
  const { json } = parseGlb(read(spec.glb));
  const [sx, sz] = nodeXZ(json, "plant_floor_spawn");
  const nav = FP.createNav(JSON.parse(read(spec.collision.out)), { x: sx, z: sz, yaw: 0, pitch: 0 });
  const door = spec.collision.boxes.find((b) => b.dynamic === "plant_floor_office_door");
  assert.ok(door, "the office door's dynamic box is missing");
  // With the door's box as a blocker the doorway is shut; the room behind it is still in the map.
  nav.setBlockers([{ x: door.center[0], z: door.center[2], hx: door.half[0], hz: door.half[2] }]);
  assert.ok(nav.distance(door.center[0], door.center[2]) <= 0, "the closed office door does not block its doorway");
  nav.setBlockers([]);
  assert.ok(nav.distance(door.center[0], door.center[2]) >= R, "the office doorway is blocked even with the door open");
});

test("all prologue patrol and walkout coordinates stay at least 0.50 m clear in plant_floor_collision.json", () => {
  const spec = JSON.parse(read("assets/plant_floor.json"));
  const { json } = parseGlb(read(spec.glb));
  const [sx, sz] = nodeXZ(json, "plant_floor_spawn");
  const nav = FP.createNav(JSON.parse(read(spec.collision.out)), { x: sx, z: sz, yaw: 0, pitch: 0 });
  const coords = [
    [15.2, -19.2],
    [13.2, -19.2],
    [10.8, -19.2],
    [17.2, -21.2],
    [10.2, -24.6],
    [4.8, -28.5],
    [2.6, -21.8],
  ];
  for (const [x, z] of coords) {
    const d = nav.distance(x, z);
    assert.ok(d >= 0.50, `Expected >= 0.50 m clearance at (${x}, ${z}), got ${d.toFixed(3)} m`);
  }
});
