import test from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const S = require("../prologue_standins.js");
const FP = require("../fp_controls.js");
const sim = require("../sim.js");

// Just enough of three.js for mount(): named objects with positions, children and disposable resources.
class Obj {
  constructor() { this.name = ""; this.children = []; this.userData = {}; this.position = { x: 0, y: 0, z: 0, set(x, y, z) { this.x = x; this.y = y; this.z = z; } }; }
  add(c) { this.children.push(c); c.parent = this; }
  remove(c) { this.children = this.children.filter((x) => x !== c); }
}
class Res { constructor() { this.disposed = false; } dispose() { this.disposed = true; } }
const THREE = { Group: Obj, Object3D: Obj, Mesh: class extends Obj {}, HemisphereLight: class extends Obj {}, BoxGeometry: Res, MeshStandardMaterial: Res };

const BODY = 0.25;

test("Every prologue space mounts with walkable collision, a standable spawn, and every zone reachable on foot", () => {
  const spaces = new Set(sim.PROLOGUE_PHASES.map((p) => p.space).filter((id) => id !== "car"));
  assert.deepEqual([...spaces].sort(), Object.keys(S.SPACES).sort(), "one stand-in for every walkable prologue space");
  for (const id of spaces) {
    const scene = new Obj();
    const m = S.mount(id, { THREE, scene });
    const nav = FP.createNav(m.collision, m.spawn);
    assert.ok(nav.canStand(m.spawn.x, m.spawn.z, BODY), id + ": the spawn is open floor");
    for (const [name, node] of Object.entries(m.nodes)) {
      if (!node.userData.radius) continue;
      const g = scene.children[0].position;
      const cx = g.x + node.position.x, cz = g.z + node.position.z, r = node.userData.radius;
      let reachable = false;
      for (let a = 0; a < 24 && !reachable; a++) {
        for (const f of [0.3, 0.6, 0.9]) {
          if (nav.canStand(cx + Math.cos(a * Math.PI / 12) * r * f, cz + Math.sin(a * Math.PI / 12) * r * f, BODY)) { reachable = true; break; }
        }
      }
      assert.ok(reachable, id + ": zone " + name + " can be walked into from the spawn");
    }
    m.dispose();
    assert.equal(scene.children.length, 0, id + ": dispose removes the space");
  }
});

test("A stand-in owns the scene while mounted, like plant_3d's mount, and gives it back on dispose", () => {
  const scene = new Obj();
  const garage = new Obj(), camera = new Obj(), alreadyHidden = new Obj();
  garage.visible = true; camera.visible = true; alreadyHidden.visible = false;
  [garage, camera, alreadyHidden].forEach((o) => scene.add(o));
  const m = S.mount("plant_floor", { THREE, scene, camera });
  assert.equal(garage.visible, false, "the garage is hidden while the plant is mounted");
  assert.equal(camera.visible, true);
  assert.equal(m.root.name, "plant_floor");
  assert.deepEqual(m.toWorld(1, 2), { x: S.SPACES.plant_floor.origin[0] + 1, z: S.SPACES.plant_floor.origin[1] + 2 });
  m.dispose();
  m.dispose();
  assert.equal(garage.visible, true, "dispose shows the garage again");
  assert.equal(alreadyHidden.visible, false, "what was hidden before stays hidden");
});

test("The stand-ins carry every anchor the prologue's triggers use", () => {
  const scene = new Obj();
  const names = Object.keys(S.SPACES).flatMap((id) => Object.keys(S.mount(id, { THREE, scene }).nodes));
  for (const n of ["plant_lot_player_seat", "plant_lot_player_stand", "plant_lot_car_door", "plant_lot_entrance_door", "plant_lot_badge_reader",
    "plant_entrance_time_clock", "plant_entrance_locker", "plant_entrance_flyer", "plant_entrance_door_lot", "plant_entrance_door_floor",
    "plant_floor_out_conveyor", "plant_floor_tub", "plant_floor_dale_start", "plant_floor_office_door", "plant_floor_office_desk",
    "plant_floor_envelope", "plant_floor_badge_drop", "plant_floor_door_entrance",
    "plant_lot_spawn", "plant_lot_car_spot", "plant_lot_car_hood", "plant_lot_exit_path", "plant_lot_smoker_bench", "plant_lot_coworker_smoker",
    "plant_entrance_spawn", "plant_entrance_door_floor_l", "plant_entrance_door_floor_r", "plant_entrance_time_clock_display",
    "plant_entrance_bulletin_board", "plant_entrance_locker_thermos", "plant_entrance_locker_photo",
    "plant_floor_spawn", "plant_floor_station", "plant_floor_part_spawn", "plant_floor_press_1_ram", "plant_floor_press_4_ram",
    "plant_floor_andon", "plant_floor_andon_red", "plant_floor_andon_yellow", "plant_floor_andon_green",
    "plant_floor_coworker_1", "plant_floor_coworker_3", "plant_floor_supervisor_stop",
    "plant_floor_office_chair_player", "plant_floor_office_chair_hr", "plant_floor_office_chair_supervisor", "plant_floor_linda"]) {
    assert.ok(names.includes(n), "anchor " + n);
  }
});

test("The time clock's display is a panel the runtime can paint, and the supervisor stops 2 m from the station", () => {
  const scene = new Obj();
  const ent = S.mount("plant_entrance", { THREE, scene }).nodes;
  assert.ok(ent.plant_entrance_time_clock_display instanceof THREE.Mesh, "a mesh, not an empty anchor");
  const fl = S.mount("plant_floor", { THREE, scene }).nodes;
  const a = fl.plant_floor_station.position, b = fl.plant_floor_supervisor_stop.position;
  assert.ok(Math.abs(Math.hypot(a.x - b.x, a.z - b.z) - 2) < 0.05);
});

test("The office is closed except for its door: the desk is reached only through the doorway", () => {
  const nav = FP.createNav(S.buildCollision("plant_floor"), S.worldSpawn("plant_floor"));
  const o = S.SPACES.plant_floor.origin;
  assert.ok(nav.canStand(o[0] + 8.0, o[1] - 5.5, BODY), "inside the office, in front of the desk");
  assert.ok(!nav.canStand(o[0] + 6.05, o[1] - 7.0, BODY), "the office wall is solid");
  assert.ok(!nav.canStand(o[0] + 9.5, o[1] - 5.5, BODY), "the desk is solid");
});
