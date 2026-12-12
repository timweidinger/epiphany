/* Epiphany: first-person controller for the Act 1 garage.
 * Walking with collision, mouse look, crouch, lean, and the usable target under the crosshair.
 * The navigation map and the controller math are pure and run in Node for unit tests.
 * The browser parts (pointer lock, keys, touch, raycasts) take THREE and DOM objects as arguments.
 * Collision data comes from assets/garage_collision.json, which tools/build_collision.mjs derives from garage.glb.
 * UMD compatible for both Browser and Node unit tests.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  root.EPIPHANY_FP = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const TUNING = {
    bodyRadius: 0.25,     // m, half the shoulder width of a 5 ft 10 in man
    headRadius: 0.14,     // m, keeps the near plane out of anything the head leans toward
    eyeStand: 1.66,       // m, eye height of a 5 ft 10 in man in work boots
    eyeCrouch: 1.0,
    walkSpeed: 1.4,       // m/s, ordinary indoor walk
    carefulSpeed: 0.9,    // m/s, pace within reach of the workbench
    carefulNear: 0.45,    // m from the bench footprint: fully careful
    carefulFar: 1.1,      // m from the bench footprint: full walk speed again
    crouchSpeed: 0.7,
    backpedal: 0.8,       // backward speed as a share of forward speed
    accelTau: 0.11,       // s, crisp boot-push ramp to walking speed
    stopTau: 0.10,        // s, grounded foot-plant deceleration (never floaty)
    crouchTau: 0.1,
    radPerPixel: 0.002,   // look angle per mouse count at sensitivity 1
    touchLookScale: 2.2,  // a finger drag turns this much more than a mouse count
    pitchLimit: 1.45,     // rad, about 83 degrees up or down
    leanForward: 0.26,    // m the head moves forward when looking steeply down (bending at the waist)
    leanDown: 0.13,
    leanStartPitch: 0.35, // rad below the horizon where the lean begins
    leanFullPitch: 1.1,
    leanTau: 0.12,
    strideLength: 0.78,   // m, one natural work-boot step length on concrete or asphalt
    bobHeight: 0.014,     // m, peak-to-peak vertical head travel at full walking speed
    bobMinSpeed: 0.15,    // m/s, motion below this stays calm with no fake walking bob
    swayAmp: 0.008,       // m, half-frequency lateral hip weight-shift sway per step
    gaitRollAmp: 0.004,   // rad, subtle head roll leaning softly over the planted foot
    strafeRollMax: 0.0065,// rad, damped roll when strafing around machinery (<= 0.007 rad)
    strafeRollTau: 0.14,  // s, smooth damping for strafe roll
    breathAmpY: 0.0022,   // m, calm standing and seated vertical chest-rise breathing
    breathAmpPitch: 0.0012,// rad, gentle breathing pitch sway
    breathHz: 0.24,       // Hz, resting human breathing cadence
    reach: 1.2,           // m from the eye: arm's reach including the lean
    aimFar: 8,            // m, how far the crosshair ray looks for the focus distance
    spawn: { x: 0.95, z: 0.35, yaw: 0.32, pitch: -0.1 }
  };

  // Close looks at the car for story beats, in the car node's own frame (nose toward -z), so they follow the car.
  // eye and look are local meters; lookAround is how far the player may look away from look, in radians.
  const CAR_SPOTS = {
    under_car: { eye: [1.2, 0.12, -0.2], look: [0, 0.1, -0.2], lookAround: 0.7 },          // lying beside the right sill
    engine_bay: { eye: [0.75, 1.30, -1.35], look: [-0.43, 0.75, -1.58], lookAround: 0.6 }, // over the right fender, at the valve
    engine_bay_left: { eye: [-0.93, 1.20, -1.48], look: [-0.43, 0.75, -1.58], lookAround: 0.6 }, // the left aisle, at the valve's hose side
    reservoir: { eye: [0.98, 1.1, -1.75], look: [0.53, 0.71, -1.78], lookAround: 0.5 },    // stooped at the right fender
    under_car_front: { eye: [-0.55, 0.3, -2.7], look: [-0.5, 0.1, -1.66], lookAround: 0.6 } // kneeling at the nose, at the leak
  };

  // Close looks at the rest of the garage in garage.glb's authored world meters; moveWith names the node whose
  // layout move (garage_world.js) carries the spot along.
  const GARAGE_SPOTS = {
    vise: { moveWith: "bench_vise", eye: [-0.62, 1.42, -1.74], look: [-1.0, 1.02, -2.16], lookAround: 0.5 },
    garage_door: { eye: [0.5, 1.5, 1.75], look: [0.5, 1.0, 3.08], lookAround: 0.6 }
  };

  // Turns angle a by d toward or past a soft limit: moving outward slows smoothly as a nears lim and never reaches
  // it (no hard stop); moving back toward the center is one to one.
  function softTurn(a, d, lim) {
    if (a * d < 0 && Math.abs(d) <= Math.abs(a)) return a + d;
    if (a * d < 0) { d += a; a = 0; } // crosses the center: the rest moves outward on the other side
    const u = Math.max(-0.999, Math.min(0.999, a / lim));
    return lim * Math.max(-0.999, Math.min(0.999, Math.tanh(Math.atanh(u) + d / lim)));
  }

  function clamp(v, lo, hi) { return v < lo ? lo : v > hi ? hi : v; }
  function smooth01(t) { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); }
  function wrapAngle(a) {
    if (!Number.isFinite(a)) return 0;
    while (a > Math.PI) a -= 2 * Math.PI;
    while (a < -Math.PI) a += 2 * Math.PI;
    return a;
  }

  // ===================== Navigation map =====================

  function unpackField(b64, step) {
    const bin = atob(b64);
    const out = new Float32Array(bin.length);
    for (let i = 0; i < out.length; i++) out[i] = bin.charCodeAt(i) * step;
    return out;
  }

  // data: the parsed garage_collision.json, two grids of distances to the nearest blocking surface (body height
  // and head height). spawn: a point on the open floor; the player can only stand where they can walk from it.
  function createNav(data, spawn) {
    const cols = data.cols, rows = data.rows, cell = data.cell, x0 = data.x0, z0 = data.z0, n = cols * rows;
    const body = unpackField(data.bodyField, data.fieldStep);
    const head = unpackField(data.headField, data.fieldStep);
    const cellIndex = function (x, z) {
      const c = Math.floor((x - x0) / cell), r = Math.floor((z - z0) / cell);
      return c < 0 || r < 0 || c >= cols || r >= rows ? -1 : r * cols + c;
    };
    const flood = function (start, passable) {
      const seen = new Uint8Array(n), queue = new Int32Array(n);
      if (start < 0 || !passable(start)) return seen;
      let head = 0, tail = 0;
      seen[start] = 1; queue[tail++] = start;
      while (head < tail) {
        const i = queue[head++], c = i % cols;
        if (c > 0 && !seen[i - 1] && passable(i - 1)) { seen[i - 1] = 1; queue[tail++] = i - 1; }
        if (c < cols - 1 && !seen[i + 1] && passable(i + 1)) { seen[i + 1] = 1; queue[tail++] = i + 1; }
        if (i >= cols && !seen[i - cols] && passable(i - cols)) { seen[i - cols] = 1; queue[tail++] = i - cols; }
        if (i < n - cols && !seen[i + cols] && passable(i + cols)) { seen[i + cols] = 1; queue[tail++] = i + cols; }
      }
      return seen;
    };

    // Bilinear sample of a distance grid; anything off the grid is solid.
    const sample = function (field, x, z) {
      const fx = (x - x0) / cell - 0.5, fz = (z - z0) / cell - 0.5;
      const c = Math.floor(fx), r = Math.floor(fz);
      if (c < 0 || r < 0 || c >= cols - 1 || r >= rows - 1) return 0;
      const tx = fx - c, tz = fz - r, i = r * cols + c;
      return (field[i] * (1 - tx) + field[i + 1] * tx) * (1 - tz) + (field[i + cols] * (1 - tx) + field[i + cols + 1] * tx) * tz;
    };
    // Moving obstacles on top of the baked map (door leaves): oriented boxes { x, z, hx, hz, yaw } at full height.
    // Their signed distance (negative inside) joins the field, so sliding and push-out work the same way.
    let blockers = [];
    const blockerDistance = function (x, z) {
      let best = Infinity;
      for (let i = 0; i < blockers.length; i++) {
        const b = blockers[i], px = x - b.x, pz = z - b.z;
        const lx = Math.abs(px * b.c + pz * b.s) - b.hx, lz = Math.abs(-px * b.s + pz * b.c) - b.hz;
        const outside = Math.hypot(Math.max(lx, 0), Math.max(lz, 0)), inside = Math.min(Math.max(lx, lz), 0);
        best = Math.min(best, outside + inside);
      }
      return best;
    };
    const staticDistance = function (x, z) { return Math.min(sample(body, x, z), blockerDistance(x, z)); };
    // Dynamic circle/capsule colliders on top of the baked map (NPCs): { x, z, radius, moving?, dirX?, dirZ? }.
    // Accepts an array or a function returning an array. Stationary colliders block and slide like walls;
    // moving colliders nudge the player aside in open space and yield when a narrow doorway or wall would trap them.
    const DEFAULT_DYNAMIC_RADIUS = 0.26;
    let dynamicSource = null;
    const getDynamics = function () {
      if (!dynamicSource) return [];
      const list = typeof dynamicSource === "function" ? dynamicSource() : dynamicSource;
      return Array.isArray(list) ? list : [];
    };
    const dynRadius = function (c) { return Number.isFinite(c.radius) && c.radius > 0 ? c.radius : DEFAULT_DYNAMIC_RADIUS; };
    const dynamicDistance = function (x, z, list, includeMoving) {
      let best = Infinity;
      for (let i = 0; i < list.length; i++) {
        const c = list[i];
        if (!c || !Number.isFinite(c.x) || !Number.isFinite(c.z) || (!includeMoving && c.moving)) continue;
        const d = Math.hypot(x - c.x, z - c.z) - dynRadius(c);
        if (d < best) best = d;
      }
      return best;
    };
    const distance = function (x, z) { return Math.min(staticDistance(x, z), dynamicDistance(x, z, getDynamics(), true)); };
    const headDistance = function (x, z) { return Math.min(sample(head, x, z), blockerDistance(x, z), dynamicDistance(x, z, getDynamics(), true)); };
    // Replaces the moving obstacles. yaw turns the box's x half-extent from +x toward +z.
    const setBlockers = function (list) {
      blockers = (list || []).map(function (b) { return { x: b.x, z: b.z, hx: b.hx, hz: b.hz, c: Math.cos(b.yaw || 0), s: Math.sin(b.yaw || 0) }; });
    };
    const setDynamicColliders = function (fnOrList) {
      dynamicSource = typeof fnOrList === "function" || Array.isArray(fnOrList) ? fnOrList : null;
    };

    const SLOP = 0.005;
    let reachRadius = -1, reach = null;
    // True where a body of this radius can stand and can walk there from the spawn point.
    const canStand = function (x, z, radius) {
      if (radius !== reachRadius) {
        reachRadius = radius;
        // Cell centers can miss the middle of a passage by half a cell, so the flood allows that much.
        reach = flood(cellIndex(spawn.x, spawn.z), function (i) { return body[i] >= radius - cell * 0.5; });
      }
      const i = cellIndex(x, z);
      const dyn = getDynamics();
      return i >= 0 && reach[i] === 1 && Math.min(staticDistance(x, z), dynamicDistance(x, z, dyn, false)) >= radius - SLOP;
    };

    // Moves p (x, z, vx, vz) by (dx, dz), sliding along obstacles. Never ends inside a wall or stationary NPC.
    const move = function (p, dx, dz, radius) {
      const steps = Math.max(1, Math.ceil(Math.hypot(dx, dz) / 0.03));
      const sx = dx / steps, sz = dz / steps, h = cell * 0.5;
      const dyn = getDynamics();
      const resolveAt = function (x0, z0, vx0, vz0, includeMoving) {
        let x = x0, z = z0, vx = vx0, vz = vz0;
        for (let it = 0; it < 6; it++) {
          let pushed = false;
          for (let i = 0; i < dyn.length; i++) {
            const c = dyn[i];
            if (!c || !Number.isFinite(c.x) || !Number.isFinite(c.z) || (!includeMoving && c.moving)) continue;
            const need = radius + dynRadius(c);
            const ox = x - c.x, oz = z - c.z, ol = Math.hypot(ox, oz);
            if (ol >= need) continue;
            let nx, nz;
            const dLen = Number.isFinite(c.dirX) && Number.isFinite(c.dirZ) ? Math.hypot(c.dirX, c.dirZ) : 0;
            if (ol > 1e-6) {
              nx = ox / ol; nz = oz / ol;
              // When a moving NPC approaches nearly head-on, bias the nudge toward the more open side so the
              // player steps cleanly aside instead of being pushed straight down a corridor.
              if (c.moving && dLen > 1e-4) {
                const ux = c.dirX / dLen, uz = c.dirZ / dLen;
                const ahead = ox * ux + oz * uz;
                const cross = ox * uz - oz * ux;
                if (ahead > 0 && Math.abs(cross) < need * 0.45) {
                  const sideA = staticDistance(x - uz * 0.35, z + ux * 0.35);
                  const sideB = staticDistance(x + uz * 0.35, z - ux * 0.35);
                  const sign = sideA >= sideB ? 1 : -1;
                  nx += -uz * sign * 0.55;
                  nz += ux * sign * 0.55;
                  const nl = Math.hypot(nx, nz);
                  if (nl > 1e-6) { nx /= nl; nz /= nl; }
                }
              }
            } else if (dLen > 1e-4) {
              const ux = c.dirX / dLen, uz = c.dirZ / dLen;
              const sideA = staticDistance(x - uz * 0.35, z + ux * 0.35);
              const sideB = staticDistance(x + uz * 0.35, z - ux * 0.35);
              const sign = sideA >= sideB ? 1 : -1;
              nx = -uz * sign; nz = ux * sign;
            } else {
              nx = 1; nz = 0;
            }
            const push = need - ol;
            x += nx * push; z += nz * push;
            const vn = vx * nx + vz * nz;
            if (vn < 0) { vx -= vn * nx; vz -= vn * nz; }
            pushed = true;
          }
          const sd = staticDistance(x, z);
          if (sd < radius) {
            let gx = staticDistance(x + h, z) - staticDistance(x - h, z);
            let gz = staticDistance(x, z + h) - staticDistance(x, z - h);
            const gl = Math.hypot(gx, gz);
            if (gl >= 1e-6) {
              gx /= gl; gz /= gl;
              x += gx * (radius - sd); z += gz * (radius - sd);
              const vn = vx * gx + vz * gz;
              if (vn < 0) { vx -= vn * gx; vz -= vn * gz; }
              pushed = true;
            }
          }
          if (!pushed) break;
        }
        return { x: x, z: z, vx: vx, vz: vz };
      };
      for (let s = 0; s < steps; s++) {
        const startStatDyn = dyn.length ? dynamicDistance(p.x, p.z, dyn, false) : Infinity;
        const tx = p.x + sx, tz = p.z + sz;
        const res = resolveAt(tx, tz, p.vx, p.vz, true);
        const sd = staticDistance(res.x, res.z);
        const statDyn = dyn.length ? dynamicDistance(res.x, res.z, dyn, false) : Infinity;
        const movDyn = dyn.length ? dynamicDistance(res.x, res.z, dyn, true) : Infinity;
        const statOk = statDyn >= radius - SLOP || (startStatDyn < radius - SLOP && statDyn >= startStatDyn - 1e-4);
        if (sd >= radius - SLOP && statOk && movDyn >= radius - SLOP) {
          p.x = res.x; p.z = res.z; p.vx = res.vx; p.vz = res.vz;
          continue;
        }
        // If a moving NPC pinched the player against a wall or inside a narrow doorway, relax moving NPCs
        // while keeping static walls and stationary NPCs solid so the player can never be trapped.
        if (dyn.length) {
          const res2 = resolveAt(tx, tz, p.vx, p.vz, false);
          const sd2 = staticDistance(res2.x, res2.z);
          const statDyn2 = dynamicDistance(res2.x, res2.z, dyn, false);
          const statOk2 = statDyn2 >= radius - SLOP || (startStatDyn < radius - SLOP && statDyn2 >= startStatDyn - 1e-4);
          if (sd2 >= radius - SLOP && statOk2) {
            p.x = res2.x; p.z = res2.z; p.vx = res2.vx; p.vz = res2.vz;
            continue;
          }
        }
        p.vx = 0; p.vz = 0;
        return;
      }
    };

    return { data: data, spawn: spawn, cell: cell, distance: distance, headDistance: headDistance, canStand: canStand, move: move, setBlockers: setBlockers, setDynamicColliders: setDynamicColliders };
  }

  // A plain rectangle of open floor, for when no collision data was built.
  // Whether a close-up camera position (world meters) is in open air: above the floor and below the rafters,
  // inside the room, clear of every named object except `into` (the object the spot looks into), and, outside
  // that object's footprint, clear of every other blocking surface by 5 cm.
  function spotIsClear(nav, x, y, z, into) {
    const d = nav.data, fps = d.footprints || {}, room = d.room, m = 0.05;
    if (!(y > m && y < 1.9)) return false;
    if (room && (x < room.x[0] + 2 * m || x > room.x[1] - 2 * m || z < room.z[0] + 2 * m || z > room.z[1] - 2 * m)) return false;
    for (const k in fps) {
      const f = fps[k];
      if (k !== into && x > f[0] - m && x < f[2] + m && z > f[1] - m && z < f[3] + m) return false;
    }
    const own = fps[into];
    return !!(own && x >= own[0] && x <= own[2] && z >= own[1] && z <= own[3]) || nav.distance(x, z) >= m;
  }

  // One key press, one handler: handlers run in order until one returns true (takes the key); the dispatcher then
  // stops the event, so no later handler or other listener sees that press. A handler may return "pass" to let the
  // press go on to listeners outside the dispatcher (an open overlay that handles its own keys) without anyone in
  // the dispatcher acting on it. handle(e) returns the name of the handler that took the key, "pass", or null.
  function createKeyDispatcher() {
    const handlers = [];
    return {
      add: function (name, fn) { handlers.push({ name: name, fn: fn }); },
      handle: function (e) {
        for (let i = 0; i < handlers.length; i++) {
          const r = handlers[i].fn(e);
          if (r === "pass") return "pass";
          if (r) {
            e.preventDefault();
            e.stopImmediatePropagation();
            return handlers[i].name;
          }
        }
        return null;
      }
    };
  }

  // The blocker for a swinging door leaf. door: { hinge: [x, z], width, thickness, closedYaw, openYaw, open (0 to 1) };
  // the leaf runs from the hinge along (cos yaw, sin yaw), with yaw blended from closedYaw to openYaw by open.
  function doorBlocker(door) {
    const yaw = door.closedYaw + (door.openYaw - door.closedYaw) * clamp(door.open || 0, 0, 1);
    const half = door.width / 2;
    return { x: door.hinge[0] + Math.cos(yaw) * half, z: door.hinge[1] + Math.sin(yaw) * half, hx: half, hz: (door.thickness || 0.045) / 2, yaw: yaw };
  }

  // Collision data for an empty rectangular room with walls at its edges, in the baked map's shape, for stand-in
  // spaces built in code. Door leaves come from setDoor.
  function roomCollision(minX, minZ, maxX, maxZ) {
    const cell = 0.1, step = 0.01, pad = 2;
    const cols = Math.ceil((maxX - minX) / cell) + pad * 2, rows = Math.ceil((maxZ - minZ) / cell) + pad * 2;
    const x0 = minX - pad * cell, z0 = minZ - pad * cell;
    let bin = "";
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
      const x = x0 + (c + 0.5) * cell, z = z0 + (r + 0.5) * cell;
      bin += String.fromCharCode(clamp(Math.round(Math.min(x - minX, maxX - x, z - minZ, maxZ - z) / step), 0, 255));
    }
    const field = btoa(bin);
    return { cols: cols, rows: rows, cell: cell, x0: x0, z0: z0, fieldStep: step, bodyField: field, headField: field, footprints: {} };
  }

  function createBoxNav(minX, minZ, maxX, maxZ) {
    return createNav(roomCollision(minX, minZ, maxX, maxZ), { x: (minX + maxX) / 2, z: (minZ + maxZ) / 2 });
  }

  // ===================== Controller =====================

  // opts: { tuning, onFootstep(speed, crouched, leftFoot, meta), reducedMotion }
  function createController(navIn, opts) {
    const o = opts || {};
    const T = Object.assign({}, TUNING, o.tuning);
    let nav = navIn, bench = nav.data.footprints && nav.data.footprints.workbench;
    let reducedMotion = !!o.reducedMotion;
    const settings = { sensitivity: 1, invertY: false, headBob: true, lookLean: true };
    const s = {
      x: T.spawn.x, z: T.spawn.z, vx: 0, vz: 0, yaw: T.spawn.yaw, pitch: T.spawn.pitch,
      crouching: false, crouch: 0, lean: 0,
      stride: 0.5, bobGain: 0, strafeRoll: 0,
      breathTime: 0, breathGain: 0, breathHold: 0
    };
    const input = { f: 0, r: 0 };
    const eye = { x: s.x, y: T.eyeStand, z: s.z };
    const pose = {
      x: 0, z: 0, eyeX: 0, eyeY: 0, eyeZ: 0, yaw: 0, pitch: 0, roll: 0,
      crouch: 0, speed: 0, stridePhase: 0.5, sway: 0, breathY: 0, breathPitch: 0,
      haulYaw: T.spawn.yaw, hauling: false
    };
    // Optional heavy-load haul constraint (manual pallet jack): disables lateral strafing, restricts
    // steering to straight push/pull + wide rate-limited turns, and enforces a solid multi-point 2D box.
    let haul = null;
    let haulYaw = T.spawn.yaw;
    let haulHeadOffset = 0;

    function haulFootprintClearance(px, pz, yaw, cfg) {
      const fn = cfg && typeof cfg.clearanceFn === "function" ? cfg.clearanceFn : nav.distance;
      const fx = -Math.sin(yaw), fz = -Math.cos(yaw);
      const rx = Math.cos(yaw), rz = -Math.sin(yaw);
      const lead = Number.isFinite(cfg.lead) ? cfg.lead : 0.90;
      const jx = px + fx * lead, jz = pz + fz * lead;
      const samples = Array.isArray(cfg.samples) && cfg.samples.length ? cfg.samples : [[0, -0.86]];
      let mn = Infinity;
      for (let i = 0; i < samples.length; i++) {
        const lx = samples[i][0], lz = samples[i][1];
        const sx = jx + rx * lx - fx * lz;
        const sz = jz + rz * lx - fz * lz;
        const c = fn(sx, sz);
        if (c < mn) mn = c;
      }
      return mn;
    }

    function setHaulConstraint(cfg) {
      if (!cfg) {
        haul = null;
        haulHeadOffset = 0;
        pose.hauling = false;
        pose.haulYaw = s.yaw;
        return;
      }
      haul = Object.assign({}, cfg);
      haulYaw = Number.isFinite(cfg.initialYaw) ? wrapAngle(cfg.initialYaw) : wrapAngle(s.yaw);
      const lim = Number.isFinite(haul.headLookLimit) ? haul.headLookLimit : 0.78;
      haulHeadOffset = clamp(wrapAngle(s.yaw - haulYaw), -lim, lim);
      s.yaw = wrapAngle(haulYaw + haulHeadOffset);
      s.crouching = false;
      pose.hauling = true;
      pose.haulYaw = haulYaw;
    }

    function look(dxPixels, dyPixels) {
      const k = T.radPerPixel * settings.sensitivity;
      if (haul) {
        const lim = Number.isFinite(haul.headLookLimit) ? haul.headLookLimit : 0.78;
        haulHeadOffset = clamp(haulHeadOffset - dxPixels * k, -lim, lim);
        s.yaw = wrapAngle(haulYaw + haulHeadOffset);
        s.pitch = clamp(s.pitch - dyPixels * k * (settings.invertY ? -1 : 1), -T.pitchLimit, T.pitchLimit);
        return;
      }
      s.yaw = wrapAngle(s.yaw - dxPixels * k);
      s.pitch = clamp(s.pitch - dyPixels * k * (settings.invertY ? -1 : 1), -T.pitchLimit, T.pitchLimit);
    }

    function setMove(forward, right) { input.f = clamp(forward, -1, 1); input.r = clamp(right, -1, 1); }

    function maxSpeed() {
      let speed = T.walkSpeed;
      if (bench) {
        const dx = Math.max(bench[0] - s.x, 0, s.x - bench[2]), dz = Math.max(bench[1] - s.z, 0, s.z - bench[3]);
        const t = smooth01((Math.hypot(dx, dz) - T.carefulNear) / (T.carefulFar - T.carefulNear));
        speed = T.carefulSpeed + (T.walkSpeed - T.carefulSpeed) * t;
      }
      return speed + (Math.min(speed, T.crouchSpeed) - speed) * s.crouch;
    }

    // How far the head may lean along (fx, fz) before it meets something at head height.
    function allowedLean(want, fx, fz) {
      const N = 6;
      let prev = nav.headDistance(s.x, s.z);
      for (let k = 1; k <= N; k++) {
        const L = want * k / N, d = nav.headDistance(s.x + fx * L, s.z + fz * L);
        if (d < T.headRadius) return prev <= T.headRadius ? want * (k - 1) / N : want * (k - 1 + (prev - T.headRadius) / (prev - d)) / N;
        prev = d;
      }
      return want;
    }

    // Asymmetric gait vertical waveform in [0, 1]: sharper heel-strike trough at integer stride,
    // softer mid-stance crest (0) at half-integer stride.
    function gaitDip(stride) {
      const theta = 2 * Math.PI * stride;
      return clamp((Math.cos(theta) + 0.22 * Math.cos(2 * theta) + 0.78) * 0.5, 0, 1);
    }

    function resetMotion() {
      s.bobGain = 0;
      s.strafeRoll = 0;
      s.breathTime = 0;
      s.breathGain = 0;
      s.breathHold = 0.35;
      pose.roll = 0;
      pose.sway = 0;
      pose.breathY = 0;
      pose.breathPitch = 0;
    }

    function step(dt) {
      dt = clamp(dt, 0, 0.25); // a long frame moves the player in real time, but a stalled tab cannot teleport them
      if (haul) s.crouching = false;
      s.crouch += ((s.crouching ? 1 : 0) - s.crouch) * (1 - Math.exp(-dt / T.crouchTau));

      const beforeX = s.x, beforeZ = s.z;
      if (haul) {
        const f = input.f, r = input.r;
        const moving = Math.abs(f) > 0.05;
        const minCl = Number.isFinite(haul.minClearance) ? haul.minClearance : 0.12;
        const turnMoving = Number.isFinite(haul.turnRateMoving) ? haul.turnRateMoving : 0.88;
        const turnIdle = Number.isFinite(haul.turnRateIdle) ? haul.turnRateIdle : 0.42;
        const maxMouseTurn = Number.isFinite(haul.maxMouseTurnRate) ? haul.maxMouseTurnRate : 0.88;
        const keySteer = Math.abs(r) > 0.01;
        let wantDYaw = 0;
        if (keySteer) {
          const rate = moving ? turnMoving : turnIdle;
          wantDYaw = -r * rate * dt;
          if (dt > 0) haulHeadOffset *= Math.exp(-dt / 0.28);
        } else if (Math.abs(haulHeadOffset) > 0.10 && (moving || Math.abs(haulHeadOffset) > 0.42)) {
          const limRate = moving ? maxMouseTurn : turnIdle;
          const gain = moving ? 1.65 : 0.85;
          wantDYaw = clamp(haulHeadOffset * gain, -limRate, limRate) * dt;
        }
        // Collision-check wide turns before rotating the pallet jack + box footprint.
        if (Math.abs(wantDYaw) > 1e-6) {
          const rotSteps = Math.max(1, Math.min(6, Math.ceil(Math.abs(wantDYaw) / 0.04)));
          const stepDYaw = wantDYaw / rotSteps;
          for (let rs = 0; rs < rotSteps; rs++) {
            const curCl = haulFootprintClearance(s.x, s.z, haulYaw, haul);
            const candYaw = wrapAngle(haulYaw + stepDYaw);
            const rotCl = haulFootprintClearance(s.x, s.z, candYaw, haul);
            if (rotCl >= minCl || (curCl < minCl && rotCl >= curCl - 1e-4)) {
              haulYaw = candYaw;
              if (!keySteer) haulHeadOffset = wrapAngle(haulHeadOffset - stepDYaw);
            } else {
              break;
            }
          }
        }
        const limHead = Number.isFinite(haul.headLookLimit) ? haul.headLookLimit : 0.78;
        haulHeadOffset = clamp(haulHeadOffset, -limHead, limHead);
        s.yaw = wrapAngle(haulYaw + haulHeadOffset);

        // Straight push/pull ONLY along haulYaw (zero lateral strafe).
        const fwdSpeed = f > 0 ? (haul.forwardSpeed || 1.45) : f < 0 ? (haul.reverseSpeed || 0.92) : 0;
        const hSin = Math.sin(haulYaw), hCos = Math.cos(haulYaw);
        const dirX = -hSin, dirZ = -hCos;
        // Project existing velocity onto the jack axis so turns never carry sideways slip.
        const alongV = s.vx * dirX + s.vz * dirZ;
        const wishV = f * fwdSpeed;
        const tau = Math.abs(f) > 0.01 ? 0.16 : 0.12;
        const decay = Math.exp(-dt / tau);
        const ds = wishV * dt + (alongV - wishV) * tau * (1 - decay);
        let nextV = wishV + (alongV - wishV) * decay;
        if (Math.abs(f) < 0.01 && Math.abs(nextV) < 0.01) nextV = 0;
        s.vx = dirX * nextV;
        s.vz = dirZ * nextV;

        const dx = dirX * ds, dz = dirZ * ds;
        const steps = Math.max(1, Math.ceil(Math.hypot(dx, dz) / 0.03));
        const sx = dx / steps, sz = dz / steps;
        for (let st = 0; st < steps; st++) {
          const curCl = haulFootprintClearance(s.x, s.z, haulYaw, haul);
          const curBody = nav.distance(s.x, s.z);
          const tx = s.x + sx, tz = s.z + sz;
          const nextBody = nav.distance(tx, tz);
          const nextCl = haulFootprintClearance(tx, tz, haulYaw, haul);
          const bodyOk = nextBody >= T.bodyRadius - 0.005 || (curBody < T.bodyRadius - 0.005 && nextBody >= curBody - 1e-4);
          const boxOk = nextCl >= minCl || (curCl < minCl && nextCl >= curCl - 1e-4);
          if (bodyOk && boxOk) {
            s.x = tx;
            s.z = tz;
          } else {
            s.vx = 0;
            s.vz = 0;
            break;
          }
        }
      } else {
        let f = input.f, r = input.r;
        const len = Math.hypot(f, r);
        if (len > 1) { f /= len; r /= len; }
        const top = maxSpeed() * (f < 0 ? T.backpedal + (1 - T.backpedal) * Math.abs(r) : 1);
        const sin = Math.sin(s.yaw), cos = Math.cos(s.yaw);
        const wishX = (-sin * f + cos * r) * top, wishZ = (-cos * f - sin * r) * top;
        // Exact integral of an exponential approach to the wished velocity, so the path does not depend on frame rate.
        const tau = len > 0 ? T.accelTau : T.stopTau, decay = Math.exp(-dt / tau);
        const dx = wishX * dt + (s.vx - wishX) * tau * (1 - decay), dz = wishZ * dt + (s.vz - wishZ) * tau * (1 - decay);
        s.vx = wishX + (s.vx - wishX) * decay;
        s.vz = wishZ + (s.vz - wishZ) * decay;
        if (len === 0 && Math.hypot(s.vx, s.vz) < 0.01) { s.vx = 0; s.vz = 0; }
        nav.move(s, dx, dz, T.bodyRadius);
      }
      const sin = Math.sin(s.yaw), cos = Math.cos(s.yaw);
      const movedX = s.x - beforeX, movedZ = s.z - beforeZ;
      const walked = Math.hypot(movedX, movedZ);
      const speed = dt > 0 ? walked / dt : 0;

      // Stride phase advances strictly from actual ground distance traveled, so walking into a wall never bobs in place.
      const strideLen = T.strideLength * (1 - 0.22 * s.crouch);
      if (walked > 1e-6 && speed > 0.05) {
        const strideBefore = Math.floor(s.stride);
        s.stride += walked / strideLen;
        const strideAfter = Math.floor(s.stride);
        if (strideAfter > strideBefore && o.onFootstep) {
          const leftFoot = strideAfter % 2 === 0;
          o.onFootstep(speed, s.crouch > 0.5, leftFoot, {
            stridePhase: s.stride,
            strideLength: strideLen,
            pitchBias: leftFoot ? 0.985 : 1.015,
            gainBias: leftFoot ? 0.97 : 1.03
          });
        }
      } else if (speed <= 0.05 && s.bobGain < 0.005) {
        s.stride = 0.5;
      }

      const motionOn = settings.headBob && !reducedMotion;
      const bobTarget = motionOn && speed > T.bobMinSpeed
        ? smooth01((speed - T.bobMinSpeed) / Math.max(0.2, T.walkSpeed - T.bobMinSpeed))
        : 0;
      const bobTau = bobTarget > s.bobGain ? 0.12 : 0.10;
      if (dt > 0) s.bobGain += (bobTarget - s.bobGain) * (1 - Math.exp(-dt / bobTau));
      if (!motionOn || (bobTarget === 0 && s.bobGain < 1e-3)) s.bobGain = 0;

      const bob = motionOn && s.bobGain > 0 ? -T.bobHeight * s.bobGain * gaitDip(s.stride) : 0;
      // Half-frequency hip weight-shift wave (slightly lagged past heel strike for a natural figure-8 frontal path).
      const swayWave = Math.sin(Math.PI * (s.stride - 1.08));

      const down = settings.lookLean ? smooth01((-s.pitch - T.leanStartPitch) / (T.leanFullPitch - T.leanStartPitch)) * (1 - s.crouch) : 0;
      const allowed = allowedLean(T.leanForward * down, -sin, -cos);
      s.lean = Math.min(allowed, s.lean + (allowed - s.lean) * (1 - Math.exp(-dt / T.leanTau)));

      const baseEyeX = s.x - sin * s.lean;
      const baseEyeZ = s.z - cos * s.lean;
      let sway = 0;
      if (motionOn && s.bobGain > 0) {
        const headClear = nav.headDistance(baseEyeX, baseEyeZ) - T.headRadius;
        const swayLimit = clamp((headClear - 0.005) * 0.5, 0, T.swayAmp);
        sway = clamp(T.swayAmp * s.bobGain * swayWave, -swayLimit, swayLimit);
      }

      // Damped strafe lean driven by actual lateral ground velocity so blocked strafe input never tilts in place.
      const rightVel = dt > 0 ? (movedX * cos - movedZ * sin) / dt : 0;
      const strafeTarget = motionOn ? -T.strafeRollMax * clamp(rightVel / T.walkSpeed, -1, 1) : 0;
      if (dt > 0) s.strafeRoll += (strafeTarget - s.strafeRoll) * (1 - Math.exp(-dt / T.strafeRollTau));
      if (!motionOn || (strafeTarget === 0 && Math.abs(s.strafeRoll) < 1e-5)) s.strafeRoll = 0;
      const gaitRoll = motionOn && s.bobGain > 0 ? -T.gaitRollAmp * s.bobGain * swayWave : 0;

      // Calm standing/seated breathing micro-life, held at zero right after deterministic setPose/setLook.
      if (motionOn) {
        if (s.breathHold > 0) {
          s.breathHold = Math.max(0, s.breathHold - dt);
          s.breathGain = 0;
        } else {
          const idleTarget = speed < T.bobMinSpeed ? 1 : 0;
          if (dt > 0) s.breathGain += (idleTarget - s.breathGain) * (1 - Math.exp(-dt / 0.55));
          if (idleTarget === 0 && s.breathGain < 1e-4) { s.breathGain = 0; s.breathTime = 0; }
          if (s.breathGain > 0) s.breathTime += dt;
        }
      } else {
        s.breathGain = 0;
        s.breathTime = 0;
      }
      const breathPhase = 2 * Math.PI * T.breathHz * s.breathTime;
      pose.breathY = s.breathGain > 0 ? T.breathAmpY * s.breathGain * Math.sin(breathPhase) : 0;
      pose.breathPitch = s.breathGain > 0 ? T.breathAmpPitch * s.breathGain * Math.sin(breathPhase - 0.35) : 0;

      eye.x = baseEyeX + cos * sway;
      eye.z = baseEyeZ - sin * sway;
      eye.y = T.eyeStand + (T.eyeCrouch - T.eyeStand) * s.crouch - s.lean * (T.leanDown / T.leanForward) + bob;
      pose.speed = speed;
      pose.stridePhase = s.stride;
      pose.sway = sway;
      pose.roll = motionOn ? clamp(gaitRoll + s.strafeRoll, -0.011, 0.011) : 0;
    }

    function getPose() {
      pose.x = s.x; pose.z = s.z; pose.eyeX = eye.x; pose.eyeY = eye.y; pose.eyeZ = eye.z;
      pose.yaw = s.yaw; pose.pitch = s.pitch; pose.crouch = s.crouch;
      pose.haulYaw = haul ? haulYaw : s.yaw;
      pose.hauling = !!haul;
      return pose;
    }

    // Accepts a saved pose. A position that is missing, inside an obstacle or cut off from the floor falls back to spawn.
    function setPose(p) {
      const ok = p && Number.isFinite(p.x) && Number.isFinite(p.z) && nav.canStand(p.x, p.z, T.bodyRadius);
      const src = ok ? p : nav.spawn || T.spawn;
      s.x = src.x; s.z = src.z; s.vx = 0; s.vz = 0;
      s.yaw = Number.isFinite(src.yaw) ? src.yaw : T.spawn.yaw;
      haulYaw = wrapAngle(s.yaw);
      haulHeadOffset = 0;
      s.pitch = clamp(Number.isFinite(src.pitch) ? src.pitch : T.spawn.pitch, -T.pitchLimit, T.pitchLimit);
      s.crouching = !!(ok && p.crouch);
      s.crouch = s.crouching ? 1 : 0;
      s.lean = 0; s.stride = 0.5;
      resetMotion();
      step(0);
      return ok;
    }

    function getSavePose() {
      const r3 = function (v) { return Math.round(v * 1000) / 1000; };
      return { x: r3(s.x), z: r3(s.z), yaw: r3(s.yaw), pitch: r3(s.pitch), crouch: s.crouching };
    }

    step(0);
    return {
      tuning: T, settings: settings, look: look, setMove: setMove, step: step, getPose: getPose, setPose: setPose, getSavePose: getSavePose,
      setHaulConstraint: setHaulConstraint,
      getHaulConstraint: function () { return haul; },
      getStridePhase: function () { return s.stride; },
      getSpeed: function () { return pose.speed; },
      setReducedMotion: function (flag) { reducedMotion = !!flag; if (reducedMotion) resetMotion(); },
      isReducedMotion: function () { return reducedMotion; },
      resetMotion: resetMotion,
      // Points the view at (yaw, pitch), or clamps the current view to within rangeYaw and rangePitch radians of it.
      setLook: function (yaw, pitch, rangeYaw, rangePitch) {
        const ry = rangeYaw || 0, rp = rangePitch === undefined ? ry : rangePitch;
        const dy = Math.atan2(Math.sin(s.yaw - yaw), Math.cos(s.yaw - yaw));
        s.yaw = yaw + clamp(dy, -ry, ry);
        haulYaw = wrapAngle(s.yaw);
        haulHeadOffset = 0;
        s.pitch = clamp(clamp(s.pitch, pitch - rp, pitch + rp), -T.pitchLimit, T.pitchLimit);
        if (!ry && !rp) {
          s.breathTime = 0;
          s.breathGain = 0;
          s.breathHold = 0.35;
          pose.breathY = 0;
          pose.breathPitch = 0;
        }
      },
      // Moves the player into another space's map (the garage, the plant lot); place them with setPose next.
      setNav: function (next) { nav = next; bench = nav.data.footprints && nav.data.footprints.workbench; },
      setCrouching: function (flag) { s.crouching = !!flag; },
      isCrouching: function () { return s.crouching; },
      stop: function () { input.f = 0; input.r = 0; }
    };
  }

  // ===================== Crosshair targeting (browser) =====================

  // cfg: { scene, camera, getTargets(), reach, aimFar }
  // A target is { id, label, mesh: Object3D, live?: [Object3D], hitDistance?(raycaster), action(), reach?, cone?,
  //               center?: Vector3, enabled?() }.
  // mesh is the target's anchor: the target exists only while it is shown. Its distance along the crosshair is the
  // nearest of hitDistance (a prebuilt proxy, used when the prop's meshes were merged into the static shell) and
  // the meshes under mesh and live. The usable target is the nearest one within reach that nothing else hides.
  // Small targets may set cone (radians): they also count when the crosshair passes that close to their center.
  // A target may set acceptHit(worldPoint, mesh): only crosshair hits on its meshes that it accepts count (a region of
  // a large object, such as the car's open engine bay); mesh is null for a hit on a prebuilt proxy. hitBox { object,
  // box: Box3 in object's local frame } also makes the crosshair count when it enters that volume with nothing in
  // front of it (looking into a gap in the bay).
  function createTargeting(THREE, cfg) {
    const ray = new THREE.Ray(), localRay = new THREE.Ray(), inverse = new THREE.Matrix4();
    const sphere = new THREE.Sphere(), point = new THREE.Vector3(), toCenter = new THREE.Vector3(), boxRay = new THREE.Ray();
    const raycaster = new THREE.Raycaster(), hits = [];
    const result = { target: null, distance: Infinity, aimDistance: Infinity };
    // Work done by the last update, for performance checks: meshes whose bounds the ray met, and how many
    // triangles were tested one by one because their mesh had no acceleration tree yet.
    const stats = { meshes: 0, treeCasts: 0, slowCasts: 0, slowTriangles: 0, treesPending: 0 };
    const SAME_SURFACE = 0.03; // m: a target hit this close to the nearest surface is that surface
    let bestDistance = 0, wholeScene = false, acceptHit = null;

    function blocksView(mesh) {
      // The static shell's depth proxies stand in for the merged meshes they cover.
      if (mesh.userData.depthProxy) return wholeScene;
      if (wholeScene && mesh.userData.hasDepthProxy) return false;
      const m = Array.isArray(mesh.material) ? mesh.material[0] : mesh.material;
      return !!m && m.visible !== false && m.depthWrite !== false && !(m.transparent && m.opacity < 0.2);
    }

    function castMesh(mesh) {
      const geo = mesh.geometry;
      if (!geo.boundingSphere) geo.computeBoundingSphere();
      sphere.copy(geo.boundingSphere).applyMatrix4(mesh.matrixWorld);
      if (ray.distanceSqToPoint(sphere.center) > sphere.radius * sphere.radius) return;
      if (sphere.center.distanceTo(ray.origin) - sphere.radius > bestDistance) return;
      if (geo.boundsTree && !mesh.isInstancedMesh && !mesh.isSkinnedMesh) {
        stats.treeCasts++;
        localRay.copy(ray).applyMatrix4(inverse.copy(mesh.matrixWorld).invert());
        // A depth proxy is grouped by its source faces' side: a one-sided wall must not block from behind.
        const side = mesh.userData.depthProxy ? mesh.material.side : THREE.DoubleSide;
        const hit = geo.boundsTree.raycastFirst(localRay, side);
        if (!hit) return;
        point.copy(hit.point).applyMatrix4(mesh.matrixWorld);
        if (acceptHit && !acceptHit(point, mesh)) return;
        const d = point.distanceTo(ray.origin);
        if (d < bestDistance) bestDistance = d;
        return;
      }
      stats.slowCasts++;
      stats.slowTriangles += (geo.index ? geo.index.count : geo.attributes.position.count) / 3;
      hits.length = 0;
      raycaster.far = bestDistance;
      mesh.raycast(raycaster, hits);
      for (let i = 0; i < hits.length; i++) {
        if (acceptHit && !acceptHit(hits[i].point, mesh)) continue;
        if (hits[i].distance < bestDistance) bestDistance = hits[i].distance;
      }
    }

    function visit(obj) {
      if (!obj.visible) return;
      if (obj.isMesh && obj.geometry && blocksView(obj)) { stats.meshes++; castMesh(obj); }
      const kids = obj.children;
      for (let i = 0; i < kids.length; i++) visit(kids[i]);
    }

    function shown(obj) {
      for (let p = obj; p; p = p.parent) if (!p.visible) return false;
      return true;
    }

    // Distance along the crosshair to the nearest surface of a target, or Infinity.
    function targetDistance(t, limit) {
      if (!shown(t.mesh)) return Infinity;
      bestDistance = limit;
      if (t.hitDistance) {
        const d = t.hitDistance(raycaster);
        // The prebuilt proxy reports only its first hit: a region filter checks that point, and the target's own
        // meshes (visited below) still find hits behind it.
        if (d < bestDistance && (!t.acceptHit || t.acceptHit(ray.at(d, point), null))) bestDistance = d;
      }
      if (t.hitBox) {
        const o = t.hitBox.object;
        boxRay.copy(ray).applyMatrix4(inverse.copy(o.matrixWorld).invert());
        if (boxRay.intersectBox(t.hitBox.box, point)) {
          const d = point.applyMatrix4(o.matrixWorld).distanceTo(ray.origin);
          if (d < bestDistance) bestDistance = d;
        }
      }
      acceptHit = t.acceptHit || null;
      visit(t.mesh);
      if (t.live) for (let i = 0; i < t.live.length; i++) if (shown(t.live[i])) visit(t.live[i]);
      acceptHit = null;
      return bestDistance < limit ? bestDistance : Infinity;
    }

    function update() {
      const cam = cfg.camera, targets = cfg.getTargets();
      cam.getWorldPosition(ray.origin);
      cam.getWorldDirection(ray.direction);
      raycaster.ray.copy(ray);
      raycaster.near = 0;
      raycaster.far = cfg.aimFar;
      stats.meshes = stats.treeCasts = stats.slowCasts = stats.slowTriangles = 0;
      bestDistance = cfg.aimFar;
      wholeScene = true;
      visit(cfg.scene);
      wholeScene = false;
      const nearest = bestDistance;
      result.aimDistance = nearest;
      result.target = null;
      result.distance = Infinity;
      for (let i = 0; i < targets.length; i++) {
        const t = targets[i];
        if (t.enabled && !t.enabled()) continue;
        const d = targetDistance(t, Math.min(t.reach || cfg.reach, nearest + SAME_SURFACE, result.distance));
        if (d < result.distance) { result.target = t; result.distance = d; }
      }
      if (result.target) return result;
      let bestAngle = Infinity;
      for (let i = 0; i < targets.length; i++) {
        const t = targets[i];
        if (!t.cone || (t.enabled && !t.enabled()) || !shown(t.mesh)) continue;
        if (t.center) toCenter.copy(t.center); else t.mesh.getWorldPosition(toCenter);
        const dist = toCenter.sub(ray.origin).length();
        if (dist > (t.reach || cfg.reach) || dist < 1e-4) continue;
        const angle = Math.acos(clamp(toCenter.dot(ray.direction) / dist, -1, 1));
        if (angle <= t.cone && angle < bestAngle && nearest >= dist - 0.05) {
          bestAngle = angle;
          result.target = t;
          result.distance = dist;
        }
      }
      return result;
    }

    // Builds ray acceleration trees for the big static meshes under rootObj, one mesh per idle period.
    // Until a mesh has its tree, the ray tests its triangles one by one. Returns a promise that resolves when
    // all of them are built, for a loading screen that wants to wait; opts.sync builds them all at once.
    function prepare(rootObj, MeshBVH, opts) {
      if (!MeshBVH) return Promise.resolve();
      const queue = [];
      rootObj.traverse(function (obj) {
        const geo = obj.isMesh && !obj.isInstancedMesh && !obj.isSkinnedMesh && !obj.userData.hasDepthProxy ? obj.geometry : null;
        if (geo && !geo.boundsTree && geo.attributes.position && geo.attributes.position.count > 300 && queue.indexOf(geo) === -1) queue.push(geo);
      });
      const idle = typeof requestIdleCallback === "function" ? requestIdleCallback : function (fn) { return setTimeout(fn, 30); };
      // Largest first: those are the meshes that cost the most to test triangle by triangle.
      queue.sort(function (a, b) { return b.attributes.position.count - a.attributes.position.count; });
      stats.treesPending += queue.length;
      const build = function (geo) {
        stats.treesPending--;
        if (!geo.boundsTree) geo.boundsTree = new MeshBVH(geo, { indirect: true });
      };
      if (opts && opts.sync) {
        while (queue.length) build(queue.shift());
        return Promise.resolve();
      }
      return new Promise(function (resolve) {
        const next = function () {
          const geo = queue.shift();
          if (!geo) { resolve(); return; }
          build(geo);
          idle(next);
        };
        idle(next);
      });
    }

    return { update: update, prepare: prepare, result: result, ray: ray, stats: stats };
  }

  // ===================== Garage controls (browser) =====================

  const SETTINGS_KEY = "epiphany_fp_settings_v1";

  // cfg: { THREE, MeshBVH, scene, camera, canvas, collision, getTargets(), isActive(), onTarget(target or null),
  //        onFootstep(speed, crouched, leftFoot), onPause(paused), fallbackBox: [minX, minZ, maxX, maxZ] }
  // Call update(dt) every frame while the garage is in first-person mode, and setMode(false / true) when a
  // station view takes the camera away and gives it back.
  function createGarageControls(cfg) {
    const THREE = cfg.THREE, canvas = cfg.canvas, camera = cfg.camera, doc = canvas.ownerDocument;
    const nav = cfg.collision ? createNav(cfg.collision, TUNING.spawn) : createBoxNav.apply(null, cfg.fallbackBox);
    const ctl = createController(nav, { onFootstep: cfg.onFootstep, tuning: cfg.collision ? null : { spawn: { x: (cfg.fallbackBox[0] + cfg.fallbackBox[2]) / 2, z: (cfg.fallbackBox[1] + cfg.fallbackBox[3]) / 2, yaw: 0.14, pitch: -0.13 } } });
    const targeting = createTargeting(THREE, { scene: cfg.scene, camera: camera, getTargets: cfg.getTargets, reach: ctl.tuning.reach, aimFar: ctl.tuning.aimFar });
    const held = { f: 0, b: 0, l: 0, r: 0 };
    // Arrow keys look with smooth angular ease-in and ease-out; pointer-lock mouse look stays 1:1 with zero lag.
    const lookHeld = { l: 0, r: 0, u: 0, d: 0 };
    const keyLookVel = { x: 0, y: 0 };
    let lookKeyMs = 0;
    const reducedMotionQuery = doc.defaultView && typeof doc.defaultView.matchMedia === "function"
      ? doc.defaultView.matchMedia("(prefers-reduced-motion: reduce)")
      : null;
    function syncReducedMotion() {
      ctl.setReducedMotion(!!(reducedMotionQuery && reducedMotionQuery.matches));
    }
    syncReducedMotion();
    if (reducedMotionQuery && typeof reducedMotionQuery.addEventListener === "function") {
      reducedMotionQuery.addEventListener("change", syncReducedMotion);
    }
    // Keyboard play without the mouse: a movement, look or use key starts or resumes first person without a pointer
    // lock, and Esc pauses again.
    let keyMode = false;
    // Whether the player was in play (locked, touch or keyboard) the last time first person ran, and until when the
    // short "Click to look around" hint shows after play resumed without a pointer lock.
    let lastEngaged = false, clickHintUntilMs = 0;
    // Back in first person from a station or close-up: the player stays in play even though the browser will not
    // lock the pointer again from that key press (Esc never counts as a user gesture). Keys work at once; a click
    // brings the mouse look back, and a short hint says so.
    function resumeWithoutLock() {
      if (locked || touchMode) return;
      keyMode = true;
      clickHintUntilMs = performance.now() + 3000;
    }
    const blendFromPos = new THREE.Vector3(), blendFromQuat = new THREE.Quaternion();
    const goalPos = new THREE.Vector3(), goalQuat = new THREE.Quaternion(), goalEuler = new THREE.Euler(0, 0, 0, "YXZ");
    const focusPos = new THREE.Vector3(), focusQuat = new THREE.Quaternion(), focusMatrix = new THREE.Matrix4();
    const BLEND_SEC = 0.4;
    let blend = 1, blendSec = BLEND_SEC, focused = false, focusKeepsLook = false;
    let focusFollow = null; // a node the focus pose rides with (a seat in a moving car)
    let focusKeepE = false, focusExitKeys = true, focusStandAt = null, focusLookAround = 0, focusRangeYaw = 0, focusRangePitch = 0, focusYaw = 0, focusPitch = 0;
    // Phones and tablets have no pointer to lock: they drag to look from the start.
    let touchMode = doc.defaultView.matchMedia("(hover: none) and (pointer: coarse)").matches;
    let active = false, locked = false, lockPending = false, rawLook = true, skipMove = false;
    let shownTarget = null, sinceAim = 0, lastPoseKey = 0, lastUpdateMs = -1e9;
    let touchId = null, touchX = 0, touchY = 0, touchMoved = false;
    // Optional fn(dx, dy) that sees look motion first; returning true keeps it from turning the camera (drags).
    let lookConsumer = null;
    // Look-around at a station view (the dyno): { yaw, pitch, limYaw, limPitch, lastApplyMs }, or null.
    let station = null, lockReleasedMs = -1e9;
    const UP = new THREE.Vector3(0, 1, 0), RIGHT = new THREE.Vector3(1, 0, 0);
    const baseQuat = new THREE.Quaternion(), baseInv = new THREE.Quaternion(), turnQuat = new THREE.Quaternion(), qYaw = new THREE.Quaternion(), qPitch = new THREE.Quaternion();
    const neck = new THREE.Vector3();
    function stationLive() { return !!station && performance.now() - station.lastApplyMs < 250; }

    // Pointer-lock mouse look stays 1:1 with zero artificial buffering lag, while clamping and despiking hardware
    // glitches (such as Chrome macOS pointer-lock spikes). Motion is dropped only after LOOK_IDLE_MS with no frames.
    const LOOK_MAX_COUNTS = 400, LOOK_IDLE_MS = 1000;
    const mousePending = { dx: 0, dy: 0 };
    // Recent report size per axis, for the spike filter: a report far beyond the recent motion (Chrome on macOS
    // sometimes sends one under pointer lock) is cut to LOOK_SPIKE_FACTOR times the recent size plus LOOK_SPIKE_FLOOR
    // counts, so a real flick from rest loses at most a little of its first report.
    const LOOK_SPIKE_FACTOR = 6, LOOK_SPIKE_FLOOR = 150;
    const lookRecent = { x: 0, y: 0 };
    function despike(d, axis) {
      const lim = LOOK_SPIKE_FACTOR * lookRecent[axis] + LOOK_SPIKE_FLOOR;
      const out = clamp(d, -lim, lim);
      lookRecent[axis] += (Math.abs(out) - lookRecent[axis]) * 0.5;
      return out;
    }
    function addMouseLook(dx, dy) {
      dx = despike(clamp(dx, -LOOK_MAX_COUNTS, LOOK_MAX_COUNTS), "x");
      dy = despike(clamp(dy, -LOOK_MAX_COUNTS, LOOK_MAX_COUNTS), "y");
      mousePending.dx += dx;
      mousePending.dy += dy;
    }
    function takeMouseLook() {
      if (!mousePending.dx && !mousePending.dy) return null;
      const out = { dx: mousePending.dx, dy: mousePending.dy };
      mousePending.dx = 0;
      mousePending.dy = 0;
      return out;
    }

    // The camera's turn eases toward the look target (exponential, frame-rate independent, LOOK_SMOOTH_SEC), so an
    // uneven frame or a burst of motion does not show as a jolt; it settles exactly on the target, so small aims stay
    // precise. It snaps during view blends, after setPose or setLook, and on jumps over LOOK_SNAP_RAD (a scripted
    // turn). Walking direction follows the target, not the eased view.
    const LOOK_SMOOTH_SEC = 0.025, LOOK_SNAP_RAD = 0.6;
    function easeView(v, yaw, pitch, dt, snap) {
      let dYaw = yaw - v.yaw;
      while (dYaw > Math.PI) dYaw -= 2 * Math.PI;
      while (dYaw < -Math.PI) dYaw += 2 * Math.PI;
      const dPitch = pitch - v.pitch;
      if (snap || !v.ready || Math.abs(dYaw) > LOOK_SNAP_RAD || Math.abs(dPitch) > LOOK_SNAP_RAD) { v.yaw = yaw; v.pitch = pitch; v.ready = true; return v; }
      const a = 1 - Math.exp(-Math.max(0, dt) / LOOK_SMOOTH_SEC);
      v.yaw += dYaw * a; v.pitch += dPitch * a;
      return v;
    }
    const shownView = { yaw: 0, pitch: 0, ready: false };
    let snapView = true;
    function stationTurn(dx, dy) {
      const k = ctl.tuning.radPerPixel * ctl.settings.sensitivity;
      station.yaw = softTurn(station.yaw, -dx * k, station.limYaw);
      station.pitch = softTurn(station.pitch, -dy * k * (ctl.settings.invertY ? -1 : 1), station.limPitch);
    }

    try {
      const saved = JSON.parse(storage().getItem(SETTINGS_KEY) || "null");
      if (saved) applySettings(saved);
    } catch (_) {}

    function storage() { return doc.defaultView.localStorage; }

    function applySettings(partial) {
      const st = ctl.settings;
      if (Number.isFinite(partial.sensitivity)) st.sensitivity = clamp(partial.sensitivity, 0.2, 4);
      if (typeof partial.invertY === "boolean") st.invertY = partial.invertY;
      if (typeof partial.headBob === "boolean") st.headBob = partial.headBob;
      if (typeof partial.lookLean === "boolean") st.lookLean = partial.lookLean;
    }

    const hint = doc.createElement("div");
    hint.id = "fpLookHint";
    hint.textContent = "Click to look around";
    hint.style.cssText = "position:fixed;left:50%;top:56%;transform:translateX(-50%);z-index:20;pointer-events:none;display:none;" +
      "font:500 14px/1.2 system-ui,sans-serif;letter-spacing:0.02em;color:rgba(255,255,255,0.86);text-shadow:0 1px 3px rgba(0,0,0,0.9);";
    doc.body.appendChild(hint);

    function engaged() { return locked || touchMode || keyMode; }

    // First-person input counts only while update() is being called: other scenes and station views stop calling it.
    function live() { return active && !focused && performance.now() - lastUpdateMs < 250; }
    // Seated (sitIn) the player still aims and uses things within reach, unlike in other close-ups.
    function seatedLive() { return active && focused && !!seat && performance.now() - lastUpdateMs < 250; }

    function refreshHint() {
      const free = active && !focused && !engaged();
      const clickHint = keyMode && !locked && !touchMode && active && !focused && performance.now() < clickHintUntilMs;
      hint.style.display = free || clickHint ? "block" : "none";
      doc.body.classList.toggle("fpLookFree", free || (active && focused && !focusKeepsLook));
      // The player released the mouse (Esc) in first person: the page shows its settings panel and pauses.
      if (free !== doc.body.classList.contains("fpPaused")) {
        doc.body.classList.toggle("fpPaused", free);
        if (cfg.onPause) cfg.onPause(free);
      }
    }

    // Whether the game wants the pointer locked right now. A lock that the browser grants after the game stopped
    // wanting it (a station view that needs the cursor took over while the request was in flight) is released.
    let lockWanted = false;

    function requestLook() {
      if (touchMode || !canvas.requestPointerLock) return;
      lockWanted = true;
      if (locked || lockPending) return;
      lockPending = true;
      let p = null;
      // Raw input skips the operating system's pointer acceleration, so the same hand motion always turns the same angle.
      try { p = rawLook ? canvas.requestPointerLock({ unadjustedMovement: true }) : canvas.requestPointerLock(); } catch (_) {}
      if (p && p.catch) {
        p.catch(function (err) {
          lockPending = false;
          if (!rawLook || !err || err.name !== "NotSupportedError" || !lockWanted) return;
          rawLook = false;
          requestLook();
        });
      }
    }

    function releaseLook() {
      lockWanted = false;
      if (doc.pointerLockElement === canvas) doc.exitPointerLock();
    }

    function clearHeld() {
      held.f = held.b = held.l = held.r = 0;
      lookHeld.l = lookHeld.r = lookHeld.u = lookHeld.d = 0;
      keyLookVel.x = 0;
      keyLookVel.y = 0;
      ctl.stop();
    }

    // Look motion from held arrow keys since the last call, in mouse counts (so sensitivity and invert apply as for
    // the mouse): about 100 degrees a second sideways, 70 up and down, with smooth ease-in (0.11 s) and ease-out (0.08 s).
    function keyLookCounts() {
      const nowMs = performance.now(), dt = Math.min(0.1, Math.max(0, (nowMs - lookKeyMs) / 1000));
      lookKeyMs = nowMs;
      const tx = lookHeld.r - lookHeld.l, ty = lookHeld.d - lookHeld.u;
      if (dt > 0) {
        keyLookVel.x += (tx - keyLookVel.x) * (1 - Math.exp(-dt / (tx !== 0 ? 0.11 : 0.08)));
        keyLookVel.y += (ty - keyLookVel.y) * (1 - Math.exp(-dt / (ty !== 0 ? 0.11 : 0.08)));
      }
      if (!tx && Math.abs(keyLookVel.x) < 0.01) keyLookVel.x = 0;
      if (!ty && Math.abs(keyLookVel.y) < 0.01) keyLookVel.y = 0;
      if (!keyLookVel.x && !keyLookVel.y) return null;
      const rate = 870 * dt;
      return { dx: keyLookVel.x * rate, dy: keyLookVel.y * rate * 0.7 };
    }

    function syncMove() { ctl.setMove(held.f - held.b, held.r - held.l); }

    function useTarget() {
      if (!(live() || seatedLive()) || !engaged()) return false;
      const t = targeting.update().target;
      if (!t) return false;
      t.action();
      return true;
    }

    doc.addEventListener("pointerlockchange", function () {
      lockPending = false;
      if (doc.pointerLockElement === canvas && !lockWanted) {
        // A late lock: the cursor belongs to whatever view took over, so give it straight back.
        doc.exitPointerLock();
        return;
      }
      locked = doc.pointerLockElement === canvas;
      // The player's own Esc (the game still wanted the lock) also ends keyboard play; a release by the game does not.
      if (!locked) { if (lockWanted) keyMode = false; lockWanted = false; }
      // The first motion event after a lock can carry the distance the cursor traveled while it was free.
      skipMove = locked;
      mousePending.dx = 0;
      mousePending.dy = 0;
      if (!locked) { clearHeld(); lockReleasedMs = performance.now(); }
      // Esc under the lock in a close-up leaves the close-up only: the player stays in play, not paused.
      if (!locked && focused && focusLookAround > 0 && focusExitKeys) { leaveFocus(false); resumeWithoutLock(); }
      refreshHint();
    });
    doc.addEventListener("pointerlockerror", function () { lockPending = false; refreshHint(); });

    doc.addEventListener("mousemove", function (e) {
      if (locked && station && performance.now() - station.lastApplyMs < LOOK_IDLE_MS) {
        if (skipMove) { skipMove = false; return; }
        if (!(lookConsumer && lookConsumer(e.movementX, e.movementY))) addMouseLook(e.movementX, e.movementY, e);
        return;
      }
      if (!locked || !active || (focused && !focusKeepsLook) || performance.now() - lastUpdateMs >= LOOK_IDLE_MS) return;
      if (skipMove) { skipMove = false; return; }
      if (lookConsumer && lookConsumer(e.movementX, e.movementY)) return;
      addMouseLook(e.movementX, e.movementY, e);
    });

    canvas.addEventListener("mousedown", function (e) {
      if (e.button === 0 && stationLive() && !locked) { touchMode = false; requestLook(); return; }
      if (e.button !== 0 || !(live() || seatedLive())) return;
      touchMode = false;
      if (!locked) requestLook(); else useTarget();
    });

    doc.addEventListener("pointerdown", function (e) {
      if (e.pointerType === "mouse" || !(live() || stationLive() || (focused && focusLookAround > 0 && active))) return;
      touchMode = true;
      refreshHint();
      if (e.target !== canvas || touchId !== null) return;
      touchId = e.pointerId; touchX = e.clientX; touchY = e.clientY; touchMoved = false;
    }, true);
    doc.defaultView.addEventListener("pointermove", function (e) {
      if (e.pointerId !== touchId) return;
      const dx = e.clientX - touchX, dy = e.clientY - touchY;
      if (Math.abs(dx) + Math.abs(dy) > 6) touchMoved = true;
      if (!touchMoved) return;
      touchX = e.clientX; touchY = e.clientY;
      if (stationLive()) {
        if (!(lookConsumer && lookConsumer(dx, dy))) stationTurn(dx * ctl.tuning.touchLookScale, dy * ctl.tuning.touchLookScale);
        return;
      }
      if (!(live() || (focused && focusLookAround > 0 && active)) || (lookConsumer && lookConsumer(dx, dy))) return;
      ctl.look(dx * ctl.tuning.touchLookScale, dy * ctl.tuning.touchLookScale);
    });
    const endTouch = function (e) {
      if (e.pointerId !== touchId) return;
      touchId = null;
      if (!touchMoved && e.type === "pointerup") useTarget();
    };
    doc.defaultView.addEventListener("pointerup", endTouch);
    doc.defaultView.addEventListener("pointercancel", endTouch);

    const KEY_MOVES = { KeyW: "f", KeyS: "b", KeyA: "l", KeyD: "r" };
    const KEY_LOOKS = { ArrowLeft: "l", ArrowRight: "r", ArrowUp: "u", ArrowDown: "d" };
    const typing = function (el) { return !!el && (el.tagName === "INPUT" || el.tagName === "SELECT" || el.tagName === "TEXTAREA" || el.isContentEditable); };
    // One key press, first person's share: returns true when the controller took the key (the caller then stops
    // the event so no other handler sees it). Without cfg.keyDispatch the controller listens for itself.
    function handleKey(e) {
      if (e.ctrlKey || e.metaKey || e.altKey || typing(e.target)) return false;
      const lookDir = KEY_LOOKS[e.code];
      const lookable = live() || stationLive() || (focused && focusLookAround > 0 && active);
      if (lookDir && lookable) {
        if (!lookHeld.l && !lookHeld.r && !lookHeld.u && !lookHeld.d && !keyLookVel.x && !keyLookVel.y) lookKeyMs = performance.now();
        lookHeld[lookDir] = 1;
        if (!engaged() && live()) { keyMode = true; refreshHint(); }
        return true;
      }
      // Esc from keyboard play pauses, as Esc from a pointer lock does.
      if (e.code === "Escape" && keyMode && !locked && !focused && live()) { keyMode = false; clearHeld(); refreshHint(); return true; }
      if (!engaged() && live() && !e.repeat && (KEY_MOVES[e.code] || e.code === "KeyE" || e.code === "KeyC")) { keyMode = true; refreshHint(); }
      // Seated, E uses what the crosshair is on; with nothing there it stands up as in any close-up.
      if (e.code === "KeyE" && seatedLive() && engaged() && (e.repeat || useTarget())) return true;
      if (focused && focusLookAround > 0 && focusExitKeys && active && !e.repeat && (KEY_MOVES[e.code] || e.code === "KeyC" || (e.code === "KeyE" && !focusKeepE) || (e.code === "Escape" && !locked))) {
        exitFocus();
        return true;
      }
      if (!live() || !engaged()) return false;
      const dir = KEY_MOVES[e.code];
      if (dir) { held[dir] = 1; syncMove(); return true; }
      if (e.code === "KeyE") return e.repeat ? true : useTarget();
      if (e.code === "KeyC") { if (!e.repeat) ctl.setCrouching(!ctl.isCrouching()); return true; }
      return false;
    }
    if (!cfg.keyDispatch) doc.defaultView.addEventListener("keydown", function (e) { if (handleKey(e)) e.preventDefault(); });
    doc.defaultView.addEventListener("keyup", function (e) {
      if (KEY_LOOKS[e.code]) lookHeld[KEY_LOOKS[e.code]] = 0;
      const dir = KEY_MOVES[e.code];
      if (dir) { held[dir] = 0; syncMove(); }
    });
    doc.defaultView.addEventListener("blur", clearHeld);
    doc.addEventListener("visibilitychange", clearHeld);

    function startBlend() {
      blendFromPos.copy(camera.position);
      blendFromQuat.copy(camera.quaternion);
      blend = 0;
    }

    // Tells the controller whether the garage is in first-person mode (false while a station view owns the camera).
    function setMode(firstPerson) {
      if (firstPerson) { startBlend(); if (lastEngaged) resumeWithoutLock(); }
      else { active = false; clearHeld(); releaseLook(); }
      refreshHint();
      // The station view hides the prompt itself, so the next first-person frame must report its target again.
      shownTarget = null;
      if (cfg.onTarget) cfg.onTarget(null);
    }

    // Eases the camera to a close-up pose and holds it. Walking stops; exitFocus() returns to the standing view.
    // opts.keepLook keeps mouse look and the hidden cursor (for hands-on work); the default frees the cursor.
    // opts.lookAround (radians, or { yaw, pitch }) lets the player look around from the pose, up to that far from
    // look; a movement key, C, E or Esc then stands the player back up (kneeling under the car, leaning over the
    // engine bay). opts.blendSec sets how long the camera takes to ease in, and back out on exit (default 0.4 s).
    // opts.keepE leaves E to the caller (hold E to turn a screw) instead of standing the player up.
    // opts.standAt { x, z, yaw } puts the body there when the player leaves (stepping out of a car seat), and
    // opts.exitKeys false keeps the player in the pose until the caller calls exitFocus (driving off at the end).
    // opts.instant starts at the pose with no ease (a scene that opens seated).
    function enterFocus(pos, look, opts) {
      seat = null;
      focusPos.copy(pos);
      focusQuat.setFromRotationMatrix(focusMatrix.lookAt(pos, look, camera.up));
      focused = true;
      const around = (opts && opts.lookAround) || 0;
      focusRangeYaw = typeof around === "number" ? around : around.yaw || 0;
      focusRangePitch = typeof around === "number" ? around : around.pitch || 0;
      focusLookAround = Math.max(focusRangeYaw, focusRangePitch);
      blendSec = opts && opts.blendSec > 0 ? opts.blendSec : BLEND_SEC;
      focusKeepE = !!(opts && opts.keepE);
      focusExitKeys = !(opts && opts.exitKeys === false);
      focusStandAt = (opts && opts.standAt) || null;
      focusFollow = (opts && opts.follow) || null;
      focusKeepsLook = !!(opts && opts.keepLook) || focusLookAround > 0;
      if (focusLookAround > 0) {
        const dx = look.x - pos.x, dy = look.y - pos.y, dz = look.z - pos.z;
        focusYaw = Math.atan2(-dx, -dz);
        focusPitch = Math.atan2(dy, Math.hypot(dx, dz));
        ctl.setLook(focusYaw, focusPitch);
      }
      clearHeld();
      ctl.resetMotion();
      if (!focusKeepsLook) releaseLook();
      startBlend();
      if (opts && opts.instant) { blend = 1; snapView = true; }
      refreshHint();
    }

    function leaveFocus(relock) {
      seat = null;
      focused = false;
      focusFollow = null;
      focusLookAround = 0;
      if (focusStandAt) {
        const yaw = Number.isFinite(focusStandAt.yaw) ? focusStandAt.yaw : ctl.getPose().yaw;
        ctl.setPose({ x: focusStandAt.x, z: focusStandAt.z, yaw: yaw, pitch: ctl.getPose().pitch });
        focusStandAt = null;
      }
      startBlend();
      if (relock) requestLook();
      refreshHint();
    }

    function exitFocus() {
      if (!focused) return;
      leaveFocus(true);
    }

    // Swaps in another space's collision map (the plant lot, its interior) and places the player at pose, or at
    // the space's spawn. space: { collision, spawn: { x, z, yaw, pitch }, pose? }. Doors from the old space go.
    // setSpace(null) goes back to the garage map and spawn this controller started with.
    function setSpace(space) {
      const next = space ? createNav(space.collision, space.spawn) : nav;
      if (!space) space = {};
      doors.clear();
      next.setBlockers([]);
      next.setDynamicColliders(null);
      ctl.setHaulConstraint(null);
      ctl.setNav(next);
      api.nav = next;
      blend = 1;
      return ctl.setPose(space.pose || null);
    }

    // Car seat, from two named nodes: the seated eye (looking down its -z) and the standing spot beside the open
    // door (facing down its -z). sitIn eases into the seat with a seated look-around (about 80 degrees each way,
    // 35 up and down); a movement key, C, E or Esc steps out to the standing spot. opts: instant (open seated),
    // exitKeys false (stay seated until exitFocus, for driving off), follow (the eye rides with the seat node as the
    // car moves; the look-around stays aimed down the heading it had when seated), blendSec. Returns false if the standing spot
    // and everything within 0.6 m of it is blocked.
    // The seat the player sits in (its eye point and facing), from sitIn until they step out; else null.
    let seat = null;
    const seatEye = new THREE.Vector3(), seatLook = new THREE.Vector3(), seatQuat = new THREE.Quaternion(), seatFwd = new THREE.Vector3();
    function standingNear(x, z) {
      const r = ctl.tuning.bodyRadius;
      if (api.nav.canStand(x, z, r)) return { x: x, z: z };
      for (let ring = 0.05; ring <= 0.6; ring += 0.05) {
        for (let k = 0; k < 16; k++) {
          const a = k * Math.PI / 8, px = x + Math.cos(a) * ring, pz = z + Math.sin(a) * ring;
          if (api.nav.canStand(px, pz, r)) return { x: px, z: pz };
        }
      }
      return null;
    }
    function sitIn(seatNode, standNode, opts) {
      seatNode.updateWorldMatrix(true, false);
      standNode.updateWorldMatrix(true, false);
      seatNode.getWorldPosition(seatEye);
      seatLook.copy(seatEye).add(seatFwd.set(0, 0, -1).applyQuaternion(seatNode.getWorldQuaternion(seatQuat)));
      const standPos = standNode.getWorldPosition(new THREE.Vector3());
      standNode.getWorldQuaternion(seatQuat);
      seatFwd.set(0, 0, -1).applyQuaternion(seatQuat);
      const spot = standingNear(standPos.x, standPos.z);
      if (!spot) return false;
      const o = opts || {};
      enterFocus(seatEye, seatLook, {
        lookAround: { yaw: 1.4, pitch: 0.6 }, blendSec: o.blendSec || 0.9, instant: !!o.instant, exitKeys: o.exitKeys,
        follow: o.follow ? seatNode : null,
        standAt: { x: spot.x, z: spot.z, yaw: Math.atan2(-seatFwd.x, -seatFwd.z) }
      });
      const fwd = seatLook.clone().sub(seatEye);
      seat = { x: seatEye.x, y: seatEye.y, z: seatEye.z, yaw: Math.atan2(-fwd.x, -fwd.z) };
      return true;
    }

    // Swinging doors as moving obstacles: setDoor(id, { hinge, width, thickness, closedYaw, openYaw, open }) adds or
    // updates one (see doorBlocker), setDoor(id, null) removes it, and setDoorOpen(id, 0 to 1) swings it.
    const doors = new Map();
    function syncDoors() { api.nav.setBlockers(Array.from(doors.values()).map(doorBlocker)); }
    function setDoor(id, door) {
      if (door) doors.set(id, Object.assign({ open: 0 }, door)); else doors.delete(id);
      syncDoors();
    }
    function setDoorOpen(id, open) {
      const d = doors.get(id);
      if (!d) return;
      d.open = clamp(open, 0, 1);
      syncDoors();
    }

    // Runs one frame. isActive is false while a modal covers the garage. Returns the aim result
    // { target, distance, aimDistance }; do not keep it.
    function update(dt, isActive) {
      if (active !== isActive) {
        active = isActive;
        // A modal took the pointer or gave it back. The browser grants the lock again without a click
        // when the page released it; after the player's own Esc it refuses, and the hint asks for a click.
        if (!active) { clearHeld(); releaseLook(); } else if (!focused) requestLook();
        refreshHint();
      }
      const nowMs = performance.now();
      if (nowMs - lastUpdateMs >= 250) {
        startBlend();
        // First person resumes after another view had the camera (an act1 close-up): stay in play unless paused.
        if (lastEngaged && !doc.body.classList.contains("fpPaused")) resumeWithoutLock();
      }
      if (clickHintUntilMs && nowMs > clickHintUntilMs) { clickHintUntilMs = 0; refreshHint(); }
      if (active && !focused) lastEngaged = engaged();
      if (nowMs - lastUpdateMs >= LOOK_IDLE_MS) { mousePending.dx = 0; mousePending.dy = 0; } // motion from while another view had the camera
      lastUpdateMs = nowMs;
      syncReducedMotion();
      const keyLook = keyLookCounts();
      if (keyLook && (live() || (focused && focusLookAround > 0 && active)) && !(lookConsumer && lookConsumer(keyLook.dx, keyLook.dy))) ctl.look(keyLook.dx, keyLook.dy);
      const mouse = takeMouseLook();
      if (mouse) { ctl.look(mouse.dx, mouse.dy); snapView = true; }
      ctl.step(dt);
      const p = ctl.getPose();
      if (focused) {
        if (focusFollow) focusFollow.getWorldPosition(focusPos);
        goalPos.copy(focusPos);
        if (!seat) {
          // Focus station close-ups stay rock-solid with zero breathing or bob offset.
          ctl.resetMotion();
          if (focusLookAround > 0) {
            ctl.setLook(focusYaw, focusPitch, focusRangeYaw, focusRangePitch);
            const v = easeView(shownView, p.yaw, p.pitch, dt, snapView || blend < 1);
            goalQuat.setFromEuler(goalEuler.set(v.pitch, v.yaw, 0));
          } else { goalQuat.copy(focusQuat); shownView.ready = false; }
        } else {
          // Seated mode allows ultra-subtle calm breathing once settled (never during instant snap or blend).
          const seatedBreath = blend >= 1 && !snapView;
          if (seatedBreath) goalPos.y += p.breathY;
          if (focusLookAround > 0) {
            ctl.setLook(focusYaw, focusPitch, focusRangeYaw, focusRangePitch);
            const v = easeView(shownView, p.yaw, p.pitch, dt, snapView || blend < 1);
            const seatPitch = clamp(v.pitch + (seatedBreath ? p.breathPitch : 0), -ctl.tuning.pitchLimit, ctl.tuning.pitchLimit);
            goalQuat.setFromEuler(goalEuler.set(seatPitch, v.yaw, 0));
          } else { goalQuat.copy(focusQuat); shownView.ready = false; }
        }
      } else {
        const freeBreath = blend >= 1 && !snapView;
        goalPos.set(p.eyeX, p.eyeY + (freeBreath ? p.breathY : 0), p.eyeZ);
        const v = easeView(shownView, p.yaw, p.pitch, dt, snapView || blend < 1);
        const freePitch = clamp(v.pitch + (freeBreath ? p.breathPitch : 0), -ctl.tuning.pitchLimit, ctl.tuning.pitchLimit);
        goalQuat.setFromEuler(goalEuler.set(freePitch, v.yaw, p.roll));
      }
      snapView = false;
      if (blend < 1) {
        blend = Math.min(1, blend + dt / blendSec);
        if (blend === 1 && !focused) blendSec = BLEND_SEC;
        const e = smooth01(blend);
        camera.position.lerpVectors(blendFromPos, goalPos, e);
        camera.quaternion.slerpQuaternions(blendFromQuat, goalQuat, e);
      } else {
        camera.position.copy(goalPos);
        camera.quaternion.copy(goalQuat);
      }
      camera.updateMatrixWorld();

      // The aim ray runs when the view changed, and a few times a second otherwise for things that move by themselves.
      const poseKey = p.eyeX * 7 + p.eyeY * 13 + p.eyeZ * 17 + p.yaw * 29 + p.pitch * 31;
      sinceAim += dt;
      if (poseKey !== lastPoseKey || sinceAim > 0.2 || blend < 1) {
        lastPoseKey = poseKey;
        sinceAim = 0;
        targeting.update();
      }
      const usable = active && (!focused || seat) && engaged() ? targeting.result.target : null;
      if (usable !== shownTarget) {
        shownTarget = usable;
        if (cfg.onTarget) cfg.onTarget(usable);
      }
      return targeting.result;
    }

    const api = {
      nav: nav,
      setSpace: setSpace,
      setDynamicColliders: function (fnOrList) { api.nav.setDynamicColliders(fnOrList); },
      setHaulConstraint: ctl.setHaulConstraint,
      getHaulConstraint: ctl.getHaulConstraint,
      sitIn: sitIn,
      setDoor: setDoor,
      setDoorOpen: setDoorOpen,
      update: update,
      setMode: setMode,
      requestLook: requestLook,
      releaseLook: releaseLook,
      useTarget: useTarget,
      enterFocus: enterFocus,
      exitFocus: exitFocus,
      isFocused: function () { return focused; },
      isEngaged: engaged,
      isLocked: function () { return locked; },
      // { x, z, eyeX, eyeY, eyeZ, yaw, pitch, roll, crouch (0 to 1), speed, stridePhase, sway, breathY, breathPitch }; reused object.
      getPose: ctl.getPose,
      getStridePhase: ctl.getStridePhase,
      getSpeed: ctl.getSpeed,
      isReducedMotion: ctl.isReducedMotion,
      // World-space crosshair ray (THREE.Ray, reused) as of the last aim update.
      getAim: function () { return targeting.ray; },
      // The usable target under the crosshair, or null.
      getTarget: function () { return shownTarget; },
      getSeat: function () { return seat; },
      handleKey: handleKey,
      getSavePose: ctl.getSavePose,
      // Turns the standing view to (yaw, pitch) and puts the camera there at once (loading-screen warm-up).
      setLook: function (yaw, pitch) {
        keyLookVel.x = 0;
        keyLookVel.y = 0;
        mousePending.dx = 0;
        mousePending.dy = 0;
        ctl.setLook(yaw, pitch);
        const p = ctl.getPose();
        camera.position.set(p.eyeX, p.eyeY, p.eyeZ);
        camera.quaternion.setFromEuler(goalEuler.set(p.pitch, p.yaw, 0));
        camera.updateMatrixWorld();
        blend = 1;
        snapView = true;
      },
      setPose: function (pose) {
        keyLookVel.x = 0;
        keyLookVel.y = 0;
        mousePending.dx = 0;
        mousePending.dy = 0;
        blend = 1;
        snapView = true;
        const ok = ctl.setPose(pose);
        if (!focused) {
          const p = ctl.getPose();
          camera.position.set(p.eyeX, p.eyeY, p.eyeZ);
          camera.quaternion.setFromEuler(goalEuler.set(p.pitch, p.yaw, 0));
          camera.updateMatrixWorld();
        }
        return ok;
      },
      setMoveKey: function (dir, down) {
        if (down && focused && focusLookAround > 0 && focusExitKeys) { exitFocus(); return; }
        held[dir] = down && live() ? 1 : 0;
        syncMove();
      },
      setCrouching: ctl.setCrouching,
      getSettings: function () { return Object.assign({}, ctl.settings); },
      setSettings: function (partial) {
        applySettings(partial || {});
        try { storage().setItem(SETTINGS_KEY, JSON.stringify(ctl.settings)); } catch (_) {}
        return Object.assign({}, ctl.settings);
      },
      // Station look-around: begin when a station view takes the camera (limits in radians), end when it leaves.
      // Each frame, after the station's camera code has set its base pose, applyStationLook(camera) turns the head
      // by the player's offset around that base, with a few centimeters of neck motion. The offset stays where
      // the player leaves it until endStationLook.
      beginStationLook: function (limYaw, limPitch) {
        station = { yaw: 0, pitch: 0, limYaw: limYaw, limPitch: limPitch, lastApplyMs: performance.now(), shown: { yaw: 0, pitch: 0, ready: false } };
        refreshHint();
      },
      endStationLook: function () {
        if (!station) return;
        station = null;
        refreshHint();
      },
      applyStationLook: function (cam) {
        if (!station) return;
        const keyLook = keyLookCounts();
        if (keyLook && stationLive() && !(lookConsumer && lookConsumer(keyLook.dx, keyLook.dy))) stationTurn(keyLook.dx, keyLook.dy);
        if (performance.now() - station.lastApplyMs >= LOOK_IDLE_MS) { mousePending.dx = 0; mousePending.dy = 0; }
        const mouse = takeMouseLook();
        if (mouse) stationTurn(mouse.dx, mouse.dy);
        const nowMs = performance.now(), gapSec = (nowMs - station.lastApplyMs) / 1000;
        station.lastApplyMs = nowMs;
        const v = easeView(station.shown, station.yaw, station.pitch, gapSec, !!mouse || gapSec >= 0.25);
        baseQuat.copy(cam.quaternion);
        qYaw.setFromAxisAngle(UP, v.yaw);
        qPitch.setFromAxisAngle(RIGHT, v.pitch);
        cam.quaternion.copy(qYaw).multiply(baseQuat).multiply(qPitch);
        // The head turns about the neck, about 10 cm below and 9 cm behind the eyes.
        turnQuat.copy(cam.quaternion).multiply(baseInv.copy(baseQuat).invert());
        neck.set(0, -0.1, 0.09).applyQuaternion(baseQuat);
        cam.position.add(neck).sub(neck.applyQuaternion(turnQuat));
        cam.updateMatrixWorld();
      },
      getStationLook: function () { return station ? { yaw: station.yaw, pitch: station.pitch } : null; },
      // True when Esc has just freed the mouse (or the mouse is still locked): that Esc must not also leave the station.
      escFreesMouse: function () { return locked || performance.now() - lockReleasedMs < 300; },
      // fn(dx, dy) receives look motion (pointer-lock counts, or touch pixels) before the camera does; it returns
      // true to consume it. Pass null to give the motion back to the camera.
      setLookConsumer: function (fn) { lookConsumer = typeof fn === "function" ? fn : null; },
      // Returns a promise that resolves when the aim ray's trees for rootObj are built; { sync: true } builds them now.
      prepareOccluders: function (rootObj, opts) { return targeting.prepare(rootObj, cfg.MeshBVH, opts); },
      aimStats: targeting.stats
    };
    return api;
  }

  return {
    TUNING: TUNING,
    CAR_SPOTS: CAR_SPOTS,
    GARAGE_SPOTS: GARAGE_SPOTS,
    spotIsClear: spotIsClear,
    doorBlocker: doorBlocker,
    createKeyDispatcher: createKeyDispatcher,
    roomCollision: roomCollision,
    softTurn: softTurn,
    createNav: createNav,
    createBoxNav: createBoxNav,
    createController: createController,
    createTargeting: createTargeting,
    createGarageControls: createGarageControls
  };
});
