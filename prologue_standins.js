/* Epiphany prologue: stand-in spaces for the Halvorsen Stamping plant until epi-plant's models land. Each space
 * mounts into the game's own scene the way plant_3d.js does: mount(spaceId, { THREE, scene, camera }) returns
 * { spaceId, standIn, root, collision, spawn, nodes, contract, toWorld, update, dispose }. Like plant_3d, the
 * space owns the scene while mounted: everything else is hidden and dispose() shows it again. collision has the shape of garage_collision.json (for FP.setSpace),
 * spawn is { x, z, yaw, pitch }, and nodes maps each named anchor to its Object3D. Zone anchors carry
 * userData.radius. The rooms are plain boxes; only the names and the places matter. The names are epi-plant's
 * final ones, so its plant_3d.js mount replaces these without changes elsewhere (the drive's road comes later). */
(function (root, factory) {
  const api = factory(root);
  if (typeof module === "object" && module.exports) module.exports = api;
  root.EPIPHANY_PROLOGUE_STANDINS = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function (root) {
  "use strict";

  // The yaw that faces along (dx, dz): the camera looks down -z at yaw 0 and turns left as yaw grows.
  function faceYaw(dx, dz) { return Math.atan2(-dx, -dz); }

  // Coordinates are relative to the space's origin, which sits far from the garage so the two never overlap.
  // bounds: [minX, minZ, maxX, maxZ] of the walkable floor; walls stand on its edges. boxes: furniture
  // { name, at: [x, z], size: [w, h, d], color, y (center height, default on the floor), solid (default true) }.
  // points: anchors { name, at: [x, y, z], radius (zones), data (userData) }.
  const SPACES = Object.freeze({
    plant_lot: {
      origin: [200, 0],
      bounds: [-15, -10, 15, 10],
      spawn: { x: -7.9, z: 5.3, yaw: faceYaw(1, -1.6), pitch: 0 },
      wallHeight: 0,
      floorColor: 0x2a2b2d,
      boxes: [
        { name: "plant_lot_car", at: [-9.2, 5.3], size: [1.8, 1.4, 4.5], color: 0x6b2a22 },
        { name: "plant_lot_building", at: [0, -10.6], size: [30, 7, 1.2], color: 0x8a8578 }
      ],
      points: [
        { name: "plant_lot_spawn", at: [-9.55, 1.15, 5.5] },
        { name: "plant_lot_player_seat", at: [-9.55, 1.15, 5.5] },
        { name: "plant_lot_car_spot", at: [-9.2, 0, 5.3] },
        { name: "plant_lot_player_stand", at: [-7.9, 0, 5.3] },
        { name: "plant_lot_car_door", at: [-8.25, 1.0, 5.4], radius: 1.4 },
        { name: "plant_lot_car_hood", at: [-9.2, 1.1, 3.4] },
        { name: "plant_lot_exit_path", at: [-9.2, 0, 9.5] },
        { name: "plant_lot_entrance_door", at: [0, 1.1, -9.6], radius: 1.3, data: { openYawDeg: -95 } },
        { name: "plant_lot_badge_reader", at: [1.0, 1.3, -9.95] },
        { name: "plant_lot_smoker_bench", at: [5.0, 0, -8.6] },
        { name: "plant_lot_coworker_smoker", at: [5.0, 0, -8.0] }
      ]
    },
    plant_entrance: {
      origin: [300, 0],
      bounds: [-6, -1.6, 6, 1.6],
      spawn: { x: -5.0, z: 0, yaw: faceYaw(1, 0), pitch: 0 },
      wallHeight: 3.0,
      floorColor: 0x7c7a72,
      boxes: [
        { name: "plant_entrance_locker", at: [-2.0, 1.32], size: [0.6, 1.8, 0.55], color: 0x50606e, data: { openDeg: 105 } },
        // The time clock's display: a thin panel on the north wall, its face toward +z (into the hallway).
        { name: "plant_entrance_time_clock_display", at: [1.0, -1.585], size: [0.22, 0.12, 0.01], y: 1.5, color: 0x1c2a22, solid: false }
      ],
      points: [
        { name: "plant_entrance_spawn", at: [-5.0, 0, 0] },
        { name: "plant_entrance_door_lot", at: [-5.8, 1.1, 0], radius: 1.0 },
        { name: "plant_entrance_door_floor", at: [5.8, 1.1, 0], radius: 1.0 },
        { name: "plant_entrance_door_floor_l", at: [5.95, 1.1, -0.6] },
        { name: "plant_entrance_door_floor_r", at: [5.95, 1.1, 0.6] },
        { name: "plant_entrance_time_clock", at: [1.0, 1.4, -1.55] },
        { name: "plant_entrance_bulletin_board", at: [3.0, 1.5, -1.59] },
        { name: "plant_entrance_flyer", at: [3.0, 1.5, -1.58] },
        { name: "plant_entrance_locker_thermos", at: [-2.0, 1.5, 1.2] },
        { name: "plant_entrance_locker_photo", at: [-2.0, 1.7, 1.25] },
        { name: "plant_entrance_break_room_door", at: [-1.0, 1.1, -1.5] },
        { name: "plant_entrance_allhands_stage", at: [-3.8, 0, 0] },
        { name: "plant_entrance_allhands_player", at: [1.6, 0, 0] },
        { name: "plant_entrance_allhands_dale", at: [3.2, 0, -0.6] }
      ]
    },
    plant_floor: {
      origin: [400, 0],
      bounds: [-12, -8, 12, 8],
      spawn: { x: 0, z: -2.3, yaw: faceYaw(0, 1), pitch: -0.1 },
      wallHeight: 6.0,
      floorColor: 0x6d6a63,
      boxes: [
        { name: "plant_floor_out_conveyor", at: [0, 0], size: [4.0, 0.9, 1.0], color: 0x3d4a3a },
        { name: "plant_floor_tub", at: [0, -1.25], size: [1.2, 0.7, 0.9], color: 0x2f5f8a },
        { name: "plant_floor_press", at: [0, 2.6], size: [3.2, 4.0, 2.2], color: 0x2e3a52 },
        // The supervisor's office in the southeast corner, with its door in the west wall.
        { name: "plant_floor_office_wall_w1", at: [6.05, -6.75], size: [0.1, 2.6, 2.5], color: 0xb9b4a6 },
        { name: "plant_floor_office_wall_w2", at: [6.05, -2.75], size: [0.1, 2.6, 1.5], color: 0xb9b4a6 },
        { name: "plant_floor_office_wall_n", at: [9.05, -1.95], size: [6.1, 2.6, 0.1], color: 0xb9b4a6 },
        { name: "plant_floor_office_desk", at: [9.5, -5.5], size: [1.6, 0.75, 0.8], color: 0x6e5a44 }
      ],
      points: [
        { name: "plant_floor_spawn", at: [0, 0, -2.3] },
        { name: "plant_floor_door_entrance", at: [-11.8, 1.1, 0], radius: 1.0 },
        { name: "plant_floor_station", at: [0, 0, -2.3] },
        { name: "plant_floor_part_spawn", at: [1.6, 0.95, 0] },
        { name: "plant_floor_press_1_ram", at: [-1.2, 3.2, 2.6] },
        { name: "plant_floor_press_2_ram", at: [-0.4, 3.2, 2.6] },
        { name: "plant_floor_press_3_ram", at: [0.4, 3.2, 2.6] },
        { name: "plant_floor_press_4_ram", at: [1.2, 3.2, 2.6] },
        { name: "plant_floor_andon", at: [0, 4.4, 2.6] },
        { name: "plant_floor_andon_red", at: [0, 4.6, 2.6] },
        { name: "plant_floor_andon_yellow", at: [0, 4.4, 2.6] },
        { name: "plant_floor_andon_green", at: [0, 4.2, 2.6] },
        { name: "plant_floor_coworker_1", at: [-4.0, 0, -1.5] },
        { name: "plant_floor_coworker_2", at: [4.0, 0, -1.5] },
        { name: "plant_floor_coworker_3", at: [-7.0, 0, 4.0] },
        { name: "plant_floor_dale_start", at: [-6.0, 0, 2.0] },
        { name: "plant_floor_supervisor_stop", at: [-1.9, 0, -2.9] },
        { name: "plant_floor_office_chair_player", at: [9.5, 0, -4.6] },
        { name: "plant_floor_office_chair_hr", at: [9.5, 0, -6.6] },
        { name: "plant_floor_office_chair_supervisor", at: [10.8, 0, -6.2] },
        { name: "plant_floor_office_door", at: [6.05, 1.1, -4.75], radius: 0.8 },
        { name: "plant_floor_linda", at: [9.5, 0, -6.6] },
        { name: "plant_floor_envelope", at: [9.3, 0.78, -5.35] },
        { name: "plant_floor_badge_drop", at: [9.85, 0.78, -5.35] }
      ]
    }
  });

  const CELL = 0.1;
  const FIELD_STEP = 0.01;
  const PAD = 2;

  function encode(bytes) {
    if (typeof root.btoa === "function") {
      let bin = "";
      for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
      return root.btoa(bin);
    }
    return Buffer.from(bytes).toString("base64");
  }

  // Distance from (x, z) to the nearest solid: the walls on the bounds and every box. Zero inside a box.
  function clearance(def, x, z) {
    const b = def.bounds;
    let d = Math.min(x - b[0], b[2] - x, z - b[1], b[3] - z);
    for (let i = 0; i < def.boxes.length; i++) {
      const bx = def.boxes[i];
      if (bx.solid === false) continue;
      const ox = Math.abs(x - bx.at[0]) - bx.size[0] / 2, oz = Math.abs(z - bx.at[1]) - bx.size[2] / 2;
      d = Math.min(d, Math.hypot(Math.max(ox, 0), Math.max(oz, 0)) + Math.min(Math.max(ox, oz), 0));
    }
    return Math.max(0, d);
  }

  // The space's collision in world coordinates, in the shape FP's createNav reads.
  function buildCollision(spaceId) {
    const def = SPACES[spaceId];
    const ox = def.origin[0], oz = def.origin[1], b = def.bounds;
    const cols = Math.ceil((b[2] - b[0]) / CELL) + PAD * 2, rows = Math.ceil((b[3] - b[1]) / CELL) + PAD * 2;
    const x0 = b[0] - PAD * CELL, z0 = b[1] - PAD * CELL;
    const bytes = new Uint8Array(cols * rows);
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
      const d = clearance(def, x0 + (c + 0.5) * CELL, z0 + (r + 0.5) * CELL);
      bytes[r * cols + c] = Math.max(0, Math.min(255, Math.round(d / FIELD_STEP)));
    }
    const field = encode(bytes);
    return { cols: cols, rows: rows, cell: CELL, x0: x0 + ox, z0: z0 + oz, fieldStep: FIELD_STEP, bodyField: field, headField: field, footprints: {} };
  }

  function worldSpawn(spaceId) {
    const def = SPACES[spaceId];
    return { x: def.spawn.x + def.origin[0], z: def.spawn.z + def.origin[1], yaw: def.spawn.yaw, pitch: def.spawn.pitch };
  }

  function mount(spaceId, opts) {
    const def = SPACES[spaceId];
    if (!def) throw new Error("Unknown prologue space: " + spaceId);
    const THREE = opts.THREE, scene = opts.scene, camera = opts.camera || null;
    const hidden = [];
    scene.children.forEach(function (c) {
      if (c !== camera && c.visible) { c.visible = false; hidden.push(c); }
    });
    const group = new THREE.Group();
    group.name = spaceId;
    group.position.set(def.origin[0], 0, def.origin[1]);
    const owned = [];
    const nodes = {};
    const box = function (name, cx, cy, cz, w, h, d, color) {
      const geo = new THREE.BoxGeometry(w, h, d);
      const mat = new THREE.MeshStandardMaterial({ color: color, roughness: 0.85 });
      owned.push(geo, mat);
      const mesh = new THREE.Mesh(geo, mat);
      mesh.name = name;
      mesh.position.set(cx, cy, cz);
      group.add(mesh);
      return mesh;
    };
    const b = def.bounds, w = b[2] - b[0], d = b[3] - b[1], cx = (b[0] + b[2]) / 2, cz = (b[1] + b[3]) / 2;
    box(spaceId + "_ground", cx, -0.05, cz, w, 0.1, d, def.floorColor);
    if (def.wallHeight > 0) {
      const h = def.wallHeight;
      box(spaceId + "_wall_n", cx, h / 2, b[1] - 0.05, w, h, 0.1, 0xa29d90);
      box(spaceId + "_wall_s", cx, h / 2, b[3] + 0.05, w, h, 0.1, 0xa29d90);
      box(spaceId + "_wall_w", b[0] - 0.05, h / 2, cz, 0.1, h, d, 0xa29d90);
      box(spaceId + "_wall_e", b[2] + 0.05, h / 2, cz, 0.1, h, d, 0xa29d90);
    }
    def.boxes.forEach(function (bx) {
      nodes[bx.name] = box(bx.name, bx.at[0], bx.y !== undefined ? bx.y : bx.size[1] / 2, bx.at[1], bx.size[0], bx.size[1], bx.size[2], bx.color);
      if (bx.data) Object.assign(nodes[bx.name].userData, bx.data);
    });
    def.points.forEach(function (p) {
      const o = new THREE.Object3D();
      o.name = p.name;
      o.position.set(p.at[0], p.at[1], p.at[2]);
      if (p.radius) o.userData.radius = p.radius;
      if (p.data) Object.assign(o.userData, p.data);
      group.add(o);
      nodes[p.name] = o;
    });
    const light = new THREE.HemisphereLight(0xbfc8d8, 0x2a2620, 1.2);
    group.add(light);
    scene.add(group);
    if (group.updateMatrixWorld) group.updateMatrixWorld(true);
    let disposed = false;
    return {
      spaceId: spaceId,
      standIn: true,
      root: group,
      collision: buildCollision(spaceId),
      spawn: worldSpawn(spaceId),
      nodes: nodes,
      contract: { doors: [] },
      toWorld: function (x, z) { return { x: x + def.origin[0], z: z + def.origin[1] }; },
      update: function () {},
      dispose: function () {
        if (disposed) return;
        disposed = true;
        scene.remove(group);
        owned.forEach(function (x) { x.dispose(); });
        hidden.forEach(function (c) { c.visible = true; });
      }
    };
  }

  return { SPACES: SPACES, buildCollision: buildCollision, worldSpawn: worldSpawn, mount: mount };
});
