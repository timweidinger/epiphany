/* Epiphany: hands-on assembly verbs.
 * Grab, carry, line up, press, insert, place, thread (with cross-threading and backing out) and turn a handle.
 * The engagement core (stepEngaged) is pure and runs in Node tests; createBench drives it from pointer input in
 * the browser. Every held thing has a grip point and grip orientation so first-person hands can attach later.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.EPIPHANY_VERBS = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const TAU = Math.PI * 2;
  const clamp = function (v, lo, hi) { return v < lo ? lo : v > hi ? hi : v; };
  const smooth01 = function (t) { const c = clamp(t, 0, 1); return c * c * (3 - 2 * c); };
  const follow = function (cur, want, dt, rate) { return cur + (want - cur) * (1 - Math.exp(-dt * rate)); };

  const TUNING = {
    seatSnap: 0.0015,      // m from the seat at which a part drops home (the only snap)
    followRate: 12,        // 1/s, how quickly a free-sliding part follows the hand along the axis
    crossTilt: 0.05,       // rad: a thread started this far off square cross-threads
    tiltRest: 0.10,        // rad: how crooked a part sits on the mouth while the hand is still moving
    tiltSettleS: 0.22,     // s, time constant for a part resting on the mouth to sit square once the hand is still
    restlessSpeed: 0.08,   // m/s of hand motion that keeps a part from sitting square
    crossBindTurns: 0.4,   // turns a cross-threaded part goes before it binds
    crossTravel: 0.5,      // share of the normal travel per turn while cross-threaded
    crossTilt2: 0.12,      // rad: how cocked a bound part looks (about 7 degrees, readable at bench distance)
    bindCooldownS: 0.35,
    pressGain: 0.6,        // (m/s) of press travel per m the hand pushes past the part
    pressMaxRate: 0.018,   // m/s, fastest a press fit moves
    pressDeadband: 0.003,  // m the hand must push past the part before it moves at all
    creakStep: 0.002,      // m between press creaks
    springBack: 0.005,     // m/s a spring-loaded press rides back out against the hand
    springRate: 0.7,       // share of the press rate left while compressing a spring (a full push nets 7.6 mm/s)
    tickAngle: TAU / 6,    // rad between thread ticks
    exitMargin: 0.03,      // m past the approach point at which the part leaves the hole's line
    keyPushPast: 0.04,     // m past the part a held Space key pushes it (the press rate's cap still limits it)
    keyTurnRate: TAU,      // rad/s a held Space key runs a thread down (one turn a second)
    keyLeverS: 1.8         // s a held Space key takes to work a lever through its travel (vise, torque wrench)
  };

  // How each ThermoLock-82 part goes in by hand. Geometry (axis, approach, pitch, turns) comes from
  // SIM.ASSEMBLY_KINEMATICS; this adds the verb.
  // interference: depth (m) over which a press fit has to be pushed home.
  // symmetric: the part goes in either end first.
  // snap: a circlip; it clicks into its groove as it seats.
  // spring: the press compresses springs under it, which push it back out until it seats.
  // Hand foley profiles for SPATIAL_AUDIO.playFoley (n = noise bursts, t = tones), in audio_spatial.js's profile format.
  const HAND_FOLEY = {
    pickup: { n: [[0.03, 0.02, "bp", 1900, 1400, 1.4, 1, 0, 0.003]], t: [["t", 1320, 1260, 0.05, 0.022, 0, 0.002]] },
    setdown: { n: [[0.025, 0.04, "bp", 900, 600, 1.2, 1, 0, 0.002]], t: [["s", 240, 150, 0.05, 0.05, 0, 0.002], ["t", 1650, 1600, 0.045, 0.02, 0, 0.001]] },
    contact: { n: [[0.012, 0.03, "bp", 2400, 0, 2.2, 0, 0, 0.001]], t: [["t", 1750, 1690, 0.03, 0.03, 0, 0.001]] },
    tick: { n: [[0.009, 0.018, "hp", 3800, 0, 1.2, 0, 0, 0.001]] },
    creak: { n: [[0.06, 0.03, "bp", 620, 540, 4.5, 1, 0, 0.01]], t: [["t", 310, 290, 0.07, 0.016, 0, 0.01]] },
    bind: { n: [[0.09, 0.05, "bp", 1400, 900, 6.0, 0, 0, 0.004]], t: [["t", 880, 640, 0.09, 0.04, 0, 0.004]] },
    blocked: { t: [["s", 420, 260, 0.06, 0.05, 0, 0.002], ["t", 1200, 1100, 0.035, 0.025, 0, 0.001]] },
    clamp: { n: [[0.02, 0.05, "bp", 1200, 0, 1.6, 0, 0, 0.001]], t: [["s", 180, 90, 0.09, 0.07, 0, 0.002], ["t", 1450, 1380, 0.06, 0.03, 0, 0.001]] }
  };

  // hand: the grip pose name for the first-person hands (fp_hands.js).
  const THERMOLOCK_VERBS = {
    1: { verb: "place", hand: "can" },
    2: { verb: "press", interference: 0.012, hand: "pinch" },
    3: { verb: "thread", hand: "pinch" },
    4: { verb: "thread", hand: "pinch" },
    5: { verb: "insert", hand: "bottle" },
    6: { verb: "press", interference: 0.004, hand: "pinch" },
    7: { verb: "insert", hand: "pen" },
    8: { verb: "press", interference: 0.003, snap: true, symmetric: true, hand: "pinch" },
    9: { verb: "insert", hand: "pinch" },
    10: { verb: "insert", hand: "pinch" },
    11: { verb: "press", interference: 0.003, symmetric: true, hand: "pinch" },
    12: { verb: "insert", symmetric: true, hand: "bottle" },
    13: { verb: "insert", symmetric: true, hand: "pinch" },
    14: { verb: "insert", symmetric: true, hand: "pinch" },
    15: { verb: "press", interference: 0.003, symmetric: true, hand: "pinch" },
    16: { verb: "press", interference: 0.010, spring: true, hand: "can" },
    17: { verb: "thread", hand: "pinch" },
    18: { verb: "thread", hand: "pinch" },
    19: { verb: "thread", hand: "pinch" },
    20: { verb: "thread", hand: "pinch" }
  };
  // These lie the other way round on the mat, so the player has to turn them end for end before they fit.
  const TRAY_FLIPPED = [3, 5, 7, 10];

  // ===================== Engagement core (pure) =====================

  // State of a part on its hole's axis. along: distance from the seat (m). spin: angle still to turn (rad, falls as a
  // right-hand thread tightens; along === spin * pitch / 2pi while properly engaged). tilt: how far off square it sits.
  function createEngageState(fit, fromSeat) {
    const full = (fit.turns || 0) * TAU;
    const end = Math.min(fit.endSpin || 0, full);
    if (fromSeat) {
      return { along: 0, spin: end, tilt: 0, cross: false, seated: true, touched: true, blocked: false, bindCool: 0, freeSpin: 0, creakAt: 0, tickAt: end };
    }
    return { along: fit.approach, spin: full, tilt: TUNING.tiltRest, cross: false, seated: false, touched: false, blocked: false, bindCool: 0, freeSpin: 0, creakAt: fit.interference || 0, tickAt: full };
  }

  function threadTravel(fit) { return (fit.turns || 0) * (fit.pitch || 0); }

  // One step of a part on its axis. input: { alongTarget (m, where the hand puts it), turn (rad this step, positive
  // tightens), handSpeed (m/s), flipped (wrong end first) }. Mutates st, returns a list of events
  // ({ type }: contact, blocked, creak, tick, engage, bind, free, seat, unseat, exit).
  function stepEngaged(fit, st, input, dt) {
    const ev = [];
    const T = TUNING;
    const target = input.alongTarget;
    const turn = input.turn || 0;
    st.bindCool = Math.max(0, st.bindCool - dt);

    const settleTilt = function (goal) { st.tilt = follow(st.tilt, goal, dt, 1 / T.tiltSettleS); };
    const canExit = function () { return target > fit.approach + T.exitMargin && st.along >= fit.approach - 0.002; };

    if (input.flipped && !fit.symmetric) {
      // Wrong end first: it stops against the mouth of the hole.
      st.along = follow(st.along, Math.max(target, fit.approach), dt, T.followRate);
      if (target < fit.approach - 0.003 && !st.blocked) { st.blocked = true; ev.push({ type: "blocked" }); }
      if (target > fit.approach + 0.006) st.blocked = false;
      if (canExit()) ev.push({ type: "exit" });
      return ev;
    }

    if (fit.verb === "thread") {
      const full = (fit.turns || 0) * TAU;
      const end = Math.min(fit.endSpin || 0, full);
      const perRad = (fit.pitch || 0) / TAU;
      const travel = threadTravel(fit);
      let started = st.spin < full - 1e-9;
      if (!started) {
        settleTilt(input.handSpeed > T.restlessSpeed ? T.tiltRest : 0);
        st.along = follow(st.along, Math.max(target, travel), dt, T.followRate);
        const atStart = st.along <= travel + 0.0008;
        if (atStart && !st.touched) { st.touched = true; ev.push({ type: "contact" }); }
        if (!atStart) st.touched = false;
        if (turn > 0 && atStart) {
          st.along = travel;
          st.cross = st.tilt > T.crossTilt;
          started = true;
          ev.push({ type: "engage", cross: st.cross });
        } else {
          if (turn !== 0) st.freeSpin -= turn; // turning a part that is not on its thread just turns it in the hand
          if (canExit()) ev.push({ type: "exit" });
          return ev;
        }
      }
      let spin = Math.min(full, st.spin - turn);
      if (st.cross) {
        const bindSpin = full - Math.min(T.crossBindTurns * TAU, full * 0.5);
        if (spin < bindSpin) {
          spin = bindSpin;
          if (turn > 0 && st.bindCool <= 0) { st.bindCool = T.bindCooldownS; ev.push({ type: "bind" }); }
        }
        settleTilt(T.crossTilt2);
        st.along = travel - (full - spin) * perRad * T.crossTravel;
      } else {
        spin = Math.max(spin, end);
        settleTilt(0);
        st.along = spin * perRad;
      }
      while (spin < st.tickAt - T.tickAngle) { st.tickAt -= T.tickAngle; ev.push({ type: "tick" }); }
      while (spin > st.tickAt + T.tickAngle) { st.tickAt += T.tickAngle; ev.push({ type: "tick" }); }
      st.spin = spin;
      if (spin >= full - 1e-9 && turn < 0) {
        // Backed off the first thread: it sits loose and crooked on the mouth again.
        st.spin = full;
        st.tickAt = full;
        st.along = travel;
        st.cross = false;
        st.tilt = T.tiltRest;
        ev.push({ type: "free" });
      }
      if (!st.cross && st.spin <= end + 1e-9 && !st.seated) { st.seated = true; ev.push({ type: "seat" }); }
      else if (st.seated && st.spin > end + 0.05) { st.seated = false; ev.push({ type: "unseat" }); }
      return ev;
    }

    settleTilt(0);
    if (fit.verb === "press") {
      const zone = fit.interference || 0.01;
      if (st.along > zone + 1e-9 || target > st.along + 1e-9) {
        // Free slide up to the start of the interference, or back out when the hand pulls. A hand that holds still
        // (target where the part is, as when a seated part is taken) leaves it where it is.
        st.along = follow(st.along, Math.max(target, zone), dt, T.followRate);
        if (st.along <= zone + 0.0008 && target < zone && !st.touched) { st.touched = true; ev.push({ type: "contact" }); }
        if (st.along > zone + 0.002) st.touched = false;
        if (st.along < zone) st.along = zone;
      }
      if (st.along <= zone + 1e-9) {
        const push = st.along - target; // positive: the hand pushes in past the part
        if (Math.abs(push) > T.pressDeadband) {
          let rate = clamp((push - Math.sign(push) * T.pressDeadband) * T.pressGain, -T.pressMaxRate, T.pressMaxRate);
          if (fit.spring && rate > 0) rate *= T.springRate;
          st.along = clamp(st.along - rate * dt, 0, zone);
        }
        // Springs under it push it back out unless the hand keeps pushing; once seated, it stays.
        if (fit.spring && !st.seated) st.along = Math.min(zone, st.along + T.springBack * dt);
        while (st.along < st.creakAt - T.creakStep) { st.creakAt -= T.creakStep; ev.push({ type: "creak" }); }
        while (st.along > st.creakAt + T.creakStep) st.creakAt += T.creakStep;
      }
    } else {
      // insert and place: slides freely until it stops on its seat.
      st.along = follow(st.along, Math.max(target, 0), dt, T.followRate);
    }
    if (!st.seated && st.along <= T.seatSnap) {
      st.along = 0;
      st.seated = true;
      ev.push({ type: "seat" });
    } else if (st.seated && st.along > T.seatSnap * 2) {
      st.seated = false;
      ev.push({ type: "unseat" });
    }
    if (canExit() && (fit.verb !== "press" || st.along > (fit.interference || 0.01))) ev.push({ type: "exit" });
    return ev;
  }

  // ===================== Bench runtime (browser) =====================

  // cfg: { THREE, camera, frame (Object3D the fits are defined in), carryParent (Object3D with an identity world
  //   transform that holds parts in the hand), carryY (m, world height of the hand), viewport() -> { w, h },
  //   colliders() -> [Box3 in frame coordinates], groundY(x, z, holdable) -> rest height for a part set down there,
  //   bounds: { minX, maxX, minZ, maxZ } (world), onEvent(type, data) }
  // What the bench shows to guide the player. target: what comes next (a part number, "vise", "wrench" for the
  // torque wrench to take to a snug bolt, "torque" for its handle), or null. Nothing shows while the last part
  // settles or while something other than the target is in the hand. glow: the target itself glows on the mat (and
  // in the hand). outline: the part's warm outline at its seat, from the second part on (the housing's place is the
  // vise). arrow: the way in, at the seat. Outline and arrow go once the part is on its hole's axis.
  function benchCue(o) {
    const t = o.target;
    const free = t !== null && t !== undefined && !!o.live && !o.settling && (o.heldId === null || o.heldId === undefined || o.heldId === t);
    const offAxis = o.heldPhase !== "engaged";
    return {
      glow: free,
      outline: free && typeof t === "number" && o.installedCount >= 1 && offAxis,
      arrow: free && (typeof t === "number" || t === "wrench") && offAxis
    };
  }

  // cfg.isSettling() (optional): true while the last installed part is still settling; picking up waits for it.
  function createBench(cfg) {
    const THREE = cfg.THREE;
    const camera = cfg.camera;
    const frame = cfg.frame;
    const holdables = new Map();
    const fits = new Map();
    const knobs = new Map();
    const raycaster = new THREE.Raycaster();
    const ray = new THREE.Ray();
    const plane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0);
    const UP = new THREE.Vector3(0, 1, 0);
    const v1 = new THREE.Vector3(), v2 = new THREE.Vector3(), v3 = new THREE.Vector3(), v4 = new THREE.Vector3();
    const q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), q3 = new THREE.Quaternion();
    const box = new THREE.Box3();
    let held = null;
    let knobDrag = null;
    let autoAction = null; // one-click bench action: { kind: "part" | "vise" | "wrench" | "torque", id? }
    let restingInFit = null; // the last part let go half-way into its hole: the camera stays on it
    let restingKnob = null;  // a handle let go part-way through its travel: the camera stays on it too
    let pendingTurn = 0;
    let rayValid = false;

    function emit(type, data) { if (cfg.onEvent) cfg.onEvent(type, data || {}); }

    // def: { id, object, centroid (Vector3, object frame), radius (m), axisLocal (Vector3), fitId, canGrab(), material }
    // The grip is the centroid with the object's own orientation until hands define their own.
    function registerHoldable(def) {
      const old = holdables.get(def.id);
      const h = Object.assign({
        state: "rest", owned: false, st: null, vy: 0,
        restPos: def.object.position.clone(), restQuat: def.object.quaternion.clone(),
        grip: { pos: def.centroid.clone(), quat: new THREE.Quaternion() }
      }, def);
      if (old && old.object !== def.object && held && held.h === old) held = null;
      holdables.set(def.id, h);
      return h;
    }

    // def: { id, seatPos, seatQuat (frame), axis (unit, frame, pointing out of the hole), verb, approach, pitch, turns,
    //        endSpin, interference, symmetric, captureR, enabled() }
    function registerFit(def) {
      const f = Object.assign({ captureR: 0.03 }, def);
      fits.set(def.id, f);
      return f;
    }

    // A slide is a knob with slide: { from(out), to(out) } (world points, written into out): dragging along the line
    // between them on screen moves its value from 0 to 1 (turns 1); center, axis and radius still frame the camera.
    // def: { id, object, center() -> Vector3 world, axis (unit, world), radius, turns (for value 0 to 1), value,
    //        enabled(), onChange(value), grip() -> Vector3 world (optional: a lever pulled at that point, such as a
    //        wrench handle, instead of a knob turned at its rim) }. Turning it the way that raises value turns it about +axis.
    function registerKnob(def) {
      const k = Object.assign({ value: 0 }, def);
      knobs.set(def.id, k);
      return k;
    }

    function setRest(id, pos, quat) {
      const h = holdables.get(id);
      if (!h) return;
      h.restPos.copy(pos);
      h.restQuat.copy(quat);
    }

    function fitAxisWorld(f, out) { return out.copy(f.axis).transformDirection(frame.matrixWorld); }
    function fitPointWorld(f, along, out) {
      out.copy(f.axis).multiplyScalar(along).add(f.seatPos);
      return frame.localToWorld(out);
    }

    function grabbable(h) {
      if (h.state === "held" || h.state === "falling") return false;
      // The last part is still settling into its seat: nothing new can be picked up yet.
      if (cfg.isSettling && cfg.isSettling()) return false;
      return !h.canGrab || h.canGrab(h.state);
    }

    function pick(r) {
      raycaster.ray.copy(r);
      raycaster.near = 0;
      raycaster.far = 6;
      let best = null;
      let bestD = Infinity;
      knobs.forEach(function (k) {
        if (k.enabled && !k.enabled()) return;
        const hits = raycaster.intersectObject(k.object, true);
        if (hits.length && hits[0].distance < bestD) { bestD = hits[0].distance; best = { knob: k }; }
      });
      holdables.forEach(function (h) {
        if (!h.object.visible || !grabbable(h)) return;
        const hits = raycaster.intersectObject(h.object, true);
        if (hits.length && hits[0].distance < bestD) { bestD = hits[0].distance; best = { h: h }; }
      });
      if (best) return best;
      // Nothing under the cursor: a small part whose center passes close to the ray still counts, as a hand
      // reaching a few millimeters off would still close on it.
      let bestMiss = Infinity;
      holdables.forEach(function (h) {
        if (!h.object.visible || !grabbable(h)) return;
        centroidWorld(h, v4);
        const along = v3.copy(v4).sub(r.origin).dot(r.direction);
        if (along <= 0) return;
        const miss = r.distanceToPoint(v4);
        const reach = Math.max(0.012, h.radius * 0.9);
        if (miss < reach && miss / reach < bestMiss) { bestMiss = miss / reach; best = { h: h }; }
      });
      return best;
    }

    function hover(r) {
      const p = pick(r);
      return p ? (p.knob ? p.knob.id : p.h.id) : null;
    }

    // World center of a part, wherever it hangs (a tray part sits in the bench group, which can be moved).
    function centroidWorld(h, out) {
      h.object.updateMatrixWorld(true);
      return out.copy(h.centroid).applyMatrix4(h.object.matrixWorld);
    }

    function grab(h) {
      frame.updateMatrixWorld(true);
      cfg.carryParent.attach(h.object);
      const fromState = h.state;
      restingInFit = null;
      restingKnob = null;
      h.state = "held";
      h.owned = true;
      held = {
        h: h,
        fit: fits.get(h.fitId) || null,
        phase: "carry",
        a: 0,
        pos: centroidWorld(h, new THREE.Vector3()),
        vel: new THREE.Vector3(),
        quat: h.object.quaternion.clone(),
        target: new THREE.Vector3(),
        lastTarget: new THREE.Vector3(),
        flipped: false,
        alongTarget: 0,
        flip: null,
        s: 0,
        lateral: 1,
        speed: 0
      };
      held.target.copy(held.pos);
      held.lastTarget.copy(held.pos);
      if ((fromState === "fitted" || fromState === "seated") && held.fit) {
        held.phase = "engaged";
        held.a = 1;
        held.flipped = !!h.flippedInFit;
        h.st = h.st || createEngageState(held.fit, true);
        held.alongTarget = h.st.along;
        held.quat.copy(h.restQuat);
      } else {
        h.st = null;
      }
      emit("grab", { id: h.id, from: fromState });
    }

    function pointerDown(r) {
      ray.copy(r);
      rayValid = true;
      const p = pick(r);
      if (!p) return false;
      if (p.knob) { knobDrag = p.knob; restingKnob = null; restingInFit = null; emit("knobGrab", { id: p.knob.id }); return true; }
      grab(p.h);
      return true;
    }

    // Screen motion (pixels per rad) of a point turning about axisW through center: v1 holds center to that point.
    function screenRate(center, axisW, sign, out) {
      const vp = cfg.viewport();
      v2.copy(center).add(v1);
      v3.copy(axisW).cross(v1).multiplyScalar(sign * 0.02).add(v2);
      v2.project(camera);
      v3.project(camera);
      return out.set((v3.x - v2.x) * 0.5 * vp.w / 0.02, -(v3.y - v2.y) * 0.5 * vp.h / 0.02, 0);
    }

    // Pixels per rad on screen of the point the hand drags, for a body turning about axisW through center with the
    // given radius. sign +1: positive turn is a positive rotation about axisW. grip (world, optional): the point the
    // hand pulls on, used while it moves clearly on screen; otherwise (and for knobs) the rim point facing the camera.
    function dragRate(center, axisW, radius, sign, grip, out) {
      let rimRate = null;
      v1.copy(camera.position).sub(center);
      v1.addScaledVector(axisW, -v1.dot(axisW));
      if (v1.lengthSq() < 1e-10) v1.copy(UP).cross(axisW);
      v1.normalize().multiplyScalar(grip ? Math.max(radius, 0.02) : radius);
      rimRate = screenRate(center, axisW, sign, out);
      if (!grip) return out;
      const rimLen = Math.hypot(rimRate.x, rimRate.y);
      v1.copy(grip).sub(center);
      v1.addScaledVector(axisW, -v1.dot(axisW));
      if (v1.lengthSq() < 1e-8) return out;
      const rx = out.x, ry = out.y;
      screenRate(center, axisW, sign, out);
      // A lever seen end-on barely moves on screen: then the hand works it like a knob, at the rim facing the eye.
      if (Math.hypot(out.x, out.y) < rimLen * 0.4) out.set(rx, ry, 0);
      return out;
    }

    // Turn (rad) that makes the dragged point follow a screen drag of (dx, dy) pixels.
    function dragToTurn(center, axisW, radius, dx, dy, sign, grip) {
      dragRate(center, axisW, radius, sign, grip, _rate);
      const len2 = _rate.x * _rate.x + _rate.y * _rate.y;
      if (len2 < 1e-6) return 0;
      return clamp((dx * _rate.x + dy * _rate.y) / len2, -0.8, 0.8);
    }

    // Screen direction (unit) that turns a knob or lever the way that raises its value, for scripted drags.
    function knobDragDir(id) {
      const k = knobs.get(id);
      if (!k) return null;
      if (k.slide) {
        k.slide.from(v2).project(camera);
        k.slide.to(v3).project(camera);
        const vp = cfg.viewport();
        const lx = (v3.x - v2.x) * vp.w, ly = -(v3.y - v2.y) * vp.h, ll = Math.hypot(lx, ly) || 1;
        return { x: lx / ll, y: ly / ll };
      }
      dragRate(k.center(), k.axis, k.radius, 1, k.grip ? k.grip() : null, _rate);
      const l = Math.hypot(_rate.x, _rate.y) || 1;
      return { x: _rate.x / l, y: _rate.y / l };
    }

    function pointerMove(r, dx, dy) {
      ray.copy(r);
      rayValid = true;
      if (knobDrag && knobDrag.slide) {
        // A slide (a tape gun run along a seam): the drag along the run's line on screen moves it.
        const vp = cfg.viewport();
        knobDrag.slide.from(v2).project(camera);
        knobDrag.slide.to(v3).project(camera);
        const sx = (v3.x - v2.x) * 0.5 * vp.w, sy = -(v3.y - v2.y) * 0.5 * vp.h;
        const len2 = sx * sx + sy * sy;
        if (len2 > 1) pendingTurn += clamp((dx * sx + dy * sy) / len2, -0.1, 0.1) * TAU * (knobDrag.turns || 1);
        return;
      }
      if (knobDrag) {
        const t = dragToTurn(knobDrag.center(), knobDrag.axis, knobDrag.radius, dx, dy, 1, knobDrag.grip ? knobDrag.grip() : null);
        // A lever seen end-on barely moves on screen: cap each step so it cannot jump through its travel.
        pendingTurn += knobDrag.grip ? clamp(t, -0.05, 0.05) : t;
        return;
      }
      if (held && held.phase === "engaged" && held.fit && held.h.st) {
        // On the axis the drag splits in two: along the hole's axis on screen pushes or pulls, across it turns.
        const f = held.fit;
        const vp = cfg.viewport();
        fitAxisWorld(f, _dragAxis);
        fitPointWorld(f, held.h.st.along, _dragA);
        fitPointWorld(f, held.h.st.along + 0.01, _dragB);
        _dragA.project(camera);
        _dragB.project(camera);
        const ax = (_dragB.x - _dragA.x) * 0.5 * vp.w;  // pixels per cm outward along the axis
        const ay = -(_dragB.y - _dragA.y) * 0.5 * vp.h;
        const len = Math.hypot(ax, ay);
        if (len > 0.5) {
          const along = (dx * ax + dy * ay) / len;      // pixels of the drag along the axis
          held.alongTarget += (along / len) * 0.01;
          held.alongTarget = clamp(held.alongTarget, held.h.st.along - 0.03, f.approach + 0.12);
          dx -= (ax / len) * along;
          dy -= (ay / len) * along;
        }
        if (f.verb === "thread") {
          const c = fitPointWorld(f, held.h.st.along, _dragC);
          pendingTurn += dragToTurn(c, _dragAxis, held.h.radius * 0.8, dx, dy, -1);
        }
      }
    }

    // Keyboard: takes a part, the wrench or a lever by id, as a click on it would. Refused while it cannot be taken.
    function take(id) {
      const k = knobs.get(id);
      if (k) {
        if (k.enabled && !k.enabled()) return false;
        knobDrag = k; restingKnob = null; restingInFit = null;
        emit("knobGrab", { id: k.id });
        return true;
      }
      const h = holdables.get(id);
      if (!h || held || !h.object.visible || !grabbable(h)) return false;
      grab(h);
      return true;
    }

    // Keyboard: Space held for dt. Pulls a held lever round, or pushes a part on its hole's axis home (and runs a
    // thread down). Returns whether it acted.
    function keyPush(dt) {
      if (knobDrag) { pendingTurn += (knobDrag.turns || 1) * TAU / TUNING.keyLeverS * dt; return true; }
      // Lined up over its hole: Space moves it in onto the axis, as the hand moving toward the hole would.
      if (held && held.phase === "aligning") { held.keyIn = true; return true; }
      if (!held || held.phase !== "engaged" || !held.fit || !held.h.st) return false;
      held.alongTarget = held.h.st.along - TUNING.keyPushPast;
      // A thread starts turning only once the part sits square on it, so a held key never cross-threads it.
      const st = held.h.st, f = held.fit;
      if (f.verb === "thread" && (st.spin < (f.turns || 0) * TAU - 1e-9 || st.tilt < TUNING.crossTilt * 0.5)) pendingTurn += TUNING.keyTurnRate * dt;
      return true;
    }

    // Keyboard: Space held for dt while taking a part back out. Pulls it out along its hole's axis, and turns a
    // thread back. Returns whether it acted.
    function keyPull(dt) {
      if (!held || held.phase !== "engaged" || !held.fit || !held.h.st) return false;
      held.alongTarget = held.h.st.along + TUNING.keyPushPast;
      if (held.fit.verb === "thread") pendingTurn -= TUNING.keyTurnRate * dt;
      return true;
    }

    // Keyboard: Space let go. The hand stops pushing and holds the part where it is (springs can push it back).
    function keyEase() {
      if (held && held.h.st) held.alongTarget = held.h.st.along;
    }

    // Mouse wheel or a two-finger twist: positive deltaY loosens, like turning a knob away.
    function wheel(deltaY) {
      if (knobDrag || (held && held.phase === "engaged")) {
        pendingTurn += clamp(-deltaY * 0.004, -0.6, 0.6);
        return true;
      }
      return false;
    }

    function setDown(h) {
      // Let go in the open: it drops onto whatever is under it.
      const p = held.pos;
      const b = cfg.bounds;
      let x = clamp(p.x, b.minX, b.maxX);
      let z = clamp(p.z, b.minZ, b.maxZ);
      v1.set(x, p.y, z);
      pushOut(v1, h.radius);
      x = v1.x; z = v1.z;
      h.restPos.set(x, p.y, z).sub(v2.copy(h.centroid).applyQuaternion(held.quat));
      h.restQuat.copy(held.quat);
      h.groundY = cfg.groundY(x, z, h);
      h.object.position.copy(h.restPos);
      h.object.quaternion.copy(held.quat);
      h.state = "falling";
      h.vy = held.vel.y;
    }

    function pointerUp() {
      if (knobDrag) {
        emit("knobRelease", { id: knobDrag.id, value: knobDrag.value });
        restingKnob = knobDrag.value > 0 && knobDrag.value < 1 ? knobDrag : null;
        knobDrag = null;
        return;
      }
      if (!held) return;
      const h = held.h;
      if (held.phase === "engaged") {
        h.state = h.st && h.st.seated ? "seated" : "fitted";
        h.flippedInFit = held.flipped;
        restingInFit = h.state === "fitted" ? h : null;
        h.restQuat.copy(h.object.quaternion);
        h.owned = h.state !== "seated";
        emit("release", { id: h.id, state: h.state });
      } else {
        setDown(h);
        emit("release", { id: h.id, state: "falling" });
      }
      held = null;
    }

    function flip() {
      if (!held || held.phase === "engaged" || held.flip) return false;
      v1.copy(held.h.axisLocal).applyQuaternion(held.quat);
      v2.copy(v1).cross(UP);
      if (v2.lengthSq() < 1e-6) v2.set(1, 0, 0).applyQuaternion(camera.quaternion);
      v2.normalize();
      held.flip = { from: held.quat.clone(), axis: v2.clone(), t: 0 };
      emit("flip", { id: held.h.id });
      return true;
    }

    // Keeps a point (world) out of the assembly's boxes, inflated by radius.
    function pushOut(p, radius) {
      const boxes = cfg.colliders ? cfg.colliders() : [];
      if (!boxes.length) return false;
      frame.worldToLocal(p);
      let moved = false;
      for (let i = 0; i < boxes.length; i++) {
        box.copy(boxes[i]).expandByScalar(radius);
        if (!box.containsPoint(p)) continue;
        const opts = [
          [box.min.x - p.x, 0], [box.max.x - p.x, 0],
          [box.min.z - p.z, 2], [box.max.z - p.z, 2],
          [box.max.y - p.y, 1]
        ];
        let best = opts[0];
        for (let k = 1; k < opts.length; k++) if (Math.abs(opts[k][0]) < Math.abs(best[0])) best = opts[k];
        if (best[1] === 0) p.x += best[0]; else if (best[1] === 2) p.z += best[0]; else p.y += best[0];
        moved = true;
      }
      frame.localToWorld(p);
      return moved;
    }

    const _rate = new THREE.Vector3();
    const _dragAxis = new THREE.Vector3();
    const _dragA = new THREE.Vector3();
    const _dragB = new THREE.Vector3();
    const _dragC = new THREE.Vector3();
    const _axisW = new THREE.Vector3();
    const _origin = new THREE.Vector3();
    const _freeQ = new THREE.Quaternion();
    const _axisQ = new THREE.Quaternion();
    const _seatQW = new THREE.Quaternion();
    const _frameQ = new THREE.Quaternion();
    const _cFree = new THREE.Vector3();
    const _cAxis = new THREE.Vector3();
    const _perp = new THREE.Vector3();
    const _closest = new THREE.Vector3();
    const _onAxis = new THREE.Vector3();

    function updateFalling(dt) {
      holdables.forEach(function (h) {
        if (h.state !== "falling") return;
        h.vy -= 9.8 * dt;
        h.object.position.y += h.vy * dt;
        const groundOrigin = h.groundY;
        if (h.object.position.y <= groundOrigin) {
          h.object.position.y = groundOrigin;
          if (h.vy < -0.35) {
            emit("setdown", { id: h.id, speed: -h.vy });
            h.vy = -h.vy * 0.18;
          } else {
            if (h.vy < -0.05) emit("setdown", { id: h.id, speed: -h.vy });
            h.vy = 0;
            h.state = "rest";
            h.restPos.copy(h.object.position);
          }
        }
      });
    }

    function update(dt) {
      frame.updateMatrixWorld(true);
      updateFalling(dt);
      if (knobDrag) {
        const before = knobDrag.value;
        knobDrag.value = clamp(knobDrag.value + pendingTurn / (TAU * (knobDrag.turns || 1)), 0, 1);
        if (knobDrag.value !== before && knobDrag.onChange) knobDrag.onChange(knobDrag.value, knobDrag.value - before);
      }
      if (!held) { pendingTurn = 0; return; }
      const h = held.h;
      const f = held.fit;
      const fitOn = f && (!f.enabled || f.enabled());

      // 1. Where the hand is: on a level plane at hand height under the cursor, kept out of the assembly.
      plane.constant = -cfg.carryY;
      if (rayValid && ray.intersectPlane(plane, v1)) held.target.copy(v1);
      const bnd = cfg.bounds;
      held.target.x = clamp(held.target.x, bnd.minX, bnd.maxX);
      held.target.z = clamp(held.target.z, bnd.minZ, bnd.maxZ);
      // How fast the hand is moving. On an axis only the push counts: turning the part is not an unsteady hand.
      if (dt > 0) {
        const moved = held.phase === "engaged" ? Math.abs(held.alongTarget - (held.lastAlongTarget === undefined ? held.alongTarget : held.lastAlongTarget)) : held.target.distanceTo(held.lastTarget);
        held.speed = follow(held.speed, moved / dt, dt, 10);
      }
      held.lastTarget.copy(held.target);
      held.lastAlongTarget = held.alongTarget;

      // 2. Where the cursor ray passes the part's hole axis.
      let lateral = Infinity;
      let s = 0;
      if (fitOn) {
        fitAxisWorld(f, _axisW);
        fitPointWorld(f, 0, _origin);
        // Closest points between the cursor ray and the axis line.
        const w0 = v1.copy(ray.origin).sub(_origin);
        const b = ray.direction.dot(_axisW);
        const d = ray.direction.dot(w0);
        const e = _axisW.dot(w0);
        const den = 1 - b * b;
        if (den > 1e-6) {
          const tr = Math.max(0, (b * e - d) / den);
          s = e + b * tr;
          _closest.copy(ray.origin).addScaledVector(ray.direction, tr);
          _onAxis.copy(_origin).addScaledVector(_axisW, s);
          lateral = _closest.distanceTo(_onAxis);
        }
      }
      held.s = s;
      held.lateral = lateral;

      const captured = fitOn && lateral < f.captureR * (held.phase === "engaged" ? 2.5 : 1) && s > -0.01 && s < f.approach + 0.08;
      if (!captured || held.phase === "carry") pushOut(held.target, h.radius);

      // 3. The hand carries the part with some weight: a critically damped spring.
      const w = 16;
      v2.copy(held.target).sub(held.pos).multiplyScalar(w * w).addScaledVector(held.vel, -2 * w);
      held.vel.addScaledVector(v2, dt);
      held.pos.addScaledVector(held.vel, dt);

      if (held.flip) {
        held.flip.t = Math.min(1, held.flip.t + dt / 0.32);
        q1.setFromAxisAngle(held.flip.axis, Math.PI * smooth01(held.flip.t));
        held.quat.copy(q1).multiply(held.flip.from);
        if (held.flip.t >= 1) held.flip = null;
      }

      // 4. Phase: carry, lining up near the hole, then on the hole's axis.
      if (held.phase !== "engaged") {
        const aGoal = captured ? smooth01((f.captureR - lateral) / (f.captureR * 0.6)) : 0;
        held.a = follow(held.a, aGoal, dt, 14);
        if (held.a < 0.002) held.a = 0;
        held.phase = held.a > 0 ? "aligning" : "carry";
        if (held.phase === "aligning") {
          v3.copy(h.axisLocal).applyQuaternion(held.quat);
          held.flipped = v3.dot(_axisW) < -0.05;
          if (held.a > 0.95 && (s <= f.approach + 0.012 || held.keyIn) && !held.flip) {
            held.phase = "engaged";
            held.a = 1;
            h.st = createEngageState(f, false);
            held.alongTarget = held.keyIn ? Math.min(Math.max(s, 0), f.approach) : Math.max(s, 0);
            emit("align", { id: h.id, flipped: held.flipped });
          }
        }
      }
      if (held.phase === "engaged") {
        if (!fitOn && !(h.st && h.st.seated)) {
          held.phase = "aligning";
        } else {
          const evs = stepEngaged(f, h.st, { alongTarget: held.alongTarget, turn: pendingTurn, handSpeed: held.speed, flipped: held.flipped }, dt);
          for (let i = 0; i < evs.length; i++) {
            const e = evs[i];
            if (e.type === "exit") {
              // Pulled clear of the hole: the hand is where the part is, and the cursor takes over again.
              held.phase = "aligning";
              held.a = 0.9;
              h.st = null;
              emit("exit", { id: h.id });
              break;
            }
            emit(e.type, { id: h.id, fitId: f.id, cross: e.cross, along: h.st.along });
            if (!held) return; // a seat can end the hold (the game marks the part seated)
          }
        }
      }
      pendingTurn = 0;
      held.keyIn = false;

      // 5. Pose. Free: the part's center follows the hand, swaying a little with its motion.
      _freeQ.copy(held.quat);
      if (held.phase !== "engaged") {
        v3.copy(held.vel).setY(0);
        const sp = v3.length();
        if (sp > 1e-4) {
          _perp.copy(UP).cross(v3).normalize();
          q1.setFromAxisAngle(_perp, clamp(sp * 0.35, 0, 0.18));
          _freeQ.premultiply(q1);
        }
      }
      _cFree.copy(held.pos);
      if (held.a <= 0) {
        h.object.quaternion.copy(_freeQ);
        h.object.position.copy(_cFree).sub(v1.copy(h.centroid).applyQuaternion(_freeQ));
        return;
      }
      // On the axis: origin on the hole's axis, turned by the thread, cocked by the tilt.
      const st = h.st;
      const along = held.phase === "engaged" ? st.along : Math.max(s, f.approach);
      const full = (f.turns || 0) * TAU;
      const spin = st ? st.spin + st.freeSpin : full;
      frame.getWorldQuaternion(_frameQ);
      _seatQW.copy(_frameQ).multiply(f.seatQuat);
      if (held.flipped && !f.symmetric) {
        _perp.copy(h.axisLocal).cross(UP);
        if (_perp.lengthSq() < 1e-6) _perp.set(0, 0, 1);
        q2.setFromAxisAngle(_perp.normalize(), Math.PI);
        _seatQW.multiply(q2);
      }
      _axisQ.setFromAxisAngle(_axisW, spin).multiply(_seatQW);
      const tilt = st ? st.tilt : TUNING.tiltRest;
      _perp.copy(_axisW).cross(UP);
      if (_perp.lengthSq() < 1e-6) _perp.set(1, 0, 0);
      q3.setFromAxisAngle(_perp.normalize(), tilt);
      _axisQ.premultiply(q3);
      fitPointWorld(f, along, v4);
      _cAxis.copy(h.centroid).applyQuaternion(_axisQ).add(v4);
      const a = held.a;
      h.object.quaternion.slerpQuaternions(_freeQ, _axisQ, a);
      v3.lerpVectors(_cFree, _cAxis, a);
      h.object.position.copy(v3).sub(v1.copy(h.centroid).applyQuaternion(h.object.quaternion));
      if (held.phase === "engaged") {
        // The hand stays with the part while it is on the axis, so letting go and grabbing again does not jump.
        held.pos.copy(_cAxis);
        held.vel.set(0, 0, 0);
        held.quat.copy(_freeQ);
      }
    }

    // What the camera should look at: the hole the held part is lining up with.
    function getFocus() {
      const knob = knobDrag || (!held && restingKnob && restingKnob.value < 1 && (!restingKnob.enabled || restingKnob.enabled()) ? restingKnob : null);
      if (knob) {
        // A handle turns in place: move in on it without swinging round (the axis given is vertical for that reason).
        return { point: knob.center().clone(), axis: UP.clone(), fitId: knob.id, phase: "turning", a: 1 };
      }
      if (!held && restingInFit && restingInFit.state === "fitted" && restingInFit.st) {
        const f = fits.get(restingInFit.fitId);
        fitAxisWorld(f, _axisW);
        return { point: fitPointWorld(f, restingInFit.st.along * 0.5, new THREE.Vector3()), axis: _axisW.clone(), fitId: f.id, phase: "fitted", a: 1 };
      }
      if (!held || !held.fit || held.phase === "carry") return null;
      const f = held.fit;
      fitAxisWorld(f, _axisW);
      const along = held.phase === "engaged" && held.h.st ? held.h.st.along : f.approach;
      return { point: fitPointWorld(f, along * 0.5, new THREE.Vector3()), axis: _axisW.clone(), fitId: f.id, phase: held.phase, a: held.a };
    }

    function getHeld() { return held ? held.h.id : null; }
    function getHeldPhase() { return held ? held.phase : null; }
    function isBusy() { return !!(held || knobDrag); }
    function setAutoAction(action) { autoAction = action || null; }
    function getAutoAction() { return autoAction; }

    const _defaultKnobGrip = { pos: new THREE.Vector3(0, 0, 0), quat: new THREE.Quaternion() };
    function knobHandTarget(k) {
      if (!k) return null;
      if (k.id === "torque") {
        const w = holdables.get("wrench");
        if (w) return { object: w.object, grip: w.grip, hand: w.hand || "handle", kind: "torque", id: "torque" };
      }
      return {
        object: k.object,
        grip: k.handGrip || _defaultKnobGrip,
        hand: k.hand || "pinch",
        kind: k.id,
        id: k.id,
        spinValue: k.value,
        spinTurns: k.turns || 1
      };
    }

    // Active object and grip for first-person hands: covers manual part drag, manual knob/lever drag,
    // and one-click auto actions (installing a part, turning the vise handle, placing or pulling the wrench).
    function getHandTarget() {
      if (held) {
        const h = held.h;
        return { object: h.object, grip: h.grip, hand: h.hand || "pinch", kind: h.id === "wrench" ? "wrench" : "part", id: h.id };
      }
      if (knobDrag) return knobHandTarget(knobDrag);
      if (autoAction) {
        if (autoAction.kind === "part") {
          const h = holdables.get(autoAction.id);
          return h ? { object: h.object, grip: h.grip, hand: h.hand || "pinch", kind: "part", id: h.id } : null;
        }
        if (autoAction.kind === "wrench" || autoAction.kind === "torque") {
          const w = holdables.get("wrench");
          return w ? { object: w.object, grip: w.grip, hand: w.hand || "handle", kind: autoAction.kind, id: autoAction.kind } : null;
        }
        if (autoAction.kind === "vise") return knobHandTarget(knobs.get("vise"));
      }
      return null;
    }

    function owns(id) {
      const h = holdables.get(id);
      return !!(h && h.owned);
    }

    // Makes a part the game placed (tray or seat) the bench's again: forgets any hand state.
    function forget(id) {
      const h = holdables.get(id);
      if (!h) return;
      if (restingInFit === h) restingInFit = null;
      if (held && held.h === h) held = null;
      h.state = "rest";
      h.owned = false;
      h.st = null;
    }

    function markSeated(id) {
      const h = holdables.get(id);
      if (!h) return;
      if (restingInFit === h) restingInFit = null;
      if (held && held.h === h) held = null;
      h.state = "seated";
      h.owned = false;
      h.st = null;
    }

    function reset() {
      held = null;
      knobDrag = null;
      autoAction = null;
      restingInFit = null;
      restingKnob = null;
      holdables.forEach(function (h) { h.state = "rest"; h.owned = false; h.st = null; });
    }

    function getState() {
      const out = { held: null, knob: knobDrag ? { id: knobDrag.id, value: knobDrag.value } : null, parts: {} };
      if (held) {
        const st = held.h.st;
        out.held = {
          id: held.h.id, phase: held.phase, a: held.a, flipped: held.flipped, lateral: held.lateral, s: held.s,
          along: st ? st.along : null, spin: st ? st.spin : null, tilt: st ? st.tilt : null, cross: st ? st.cross : null, seated: st ? st.seated : null
        };
      }
      holdables.forEach(function (h) { out.parts[h.id] = h.state; });
      return out;
    }

    return {
      registerHoldable: registerHoldable,
      registerFit: registerFit,
      registerKnob: registerKnob,
      setRest: setRest,
      pointerDown: pointerDown,
      pointerMove: pointerMove,
      pointerUp: pointerUp,
      wheel: wheel,
      take: take,
      keyPush: keyPush,
      keyPull: keyPull,
      keyEase: keyEase,
      flip: flip,
      hover: hover,
      update: update,
      getFocus: getFocus,
      getHeld: getHeld,
      getHeldPhase: getHeldPhase,
      setAutoAction: setAutoAction,
      getAutoAction: getAutoAction,
      getHandTarget: getHandTarget,
      knobDragDir: knobDragDir,
      isBusy: isBusy,
      owns: owns,
      forget: forget,
      markSeated: markSeated,
      reset: reset,
      getState: getState,
      holdables: holdables,
      fits: fits,
      knobs: knobs
    };
  }

  return {
    TUNING: TUNING,
    THERMOLOCK_VERBS: THERMOLOCK_VERBS,
    HAND_FOLEY: HAND_FOLEY,
    TRAY_FLIPPED: TRAY_FLIPPED,
    createEngageState: createEngageState,
    stepEngaged: stepEngaged,
    threadTravel: threadTravel,
    createBench: createBench,
    benchCue: benchCue
  };
});
