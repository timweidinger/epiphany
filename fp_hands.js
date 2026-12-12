/* Epiphany: first-person hands (behind localStorage.epiphany_dev_hands = "1", not shown by default).
 * Poses assets/fp_hands.glb with assets/fp_hand_poses.json (built by tools/blender/fp_hand_poses.py).
 * A held part stays the master: the hand's wrist is solved from the part, wrist = part * grip * inverse(socket).
 * The elbow comes from two-bone IK from the shoulder; the forearm aims at the wrist and takes the hand's twist
 * (pronation), and the wrist bone bends the rest. Every bone in fp_hands.glb has an identity rest rotation, so
 * pose quaternions go straight onto bone.quaternion. The math core is pure and runs in Node tests.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.EPIPHANY_FP_HANDS = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const REGRIP_S = 0.25;

  const BENCH_SURFACE_Y = 0.904;
  const BENCH_WRIST_CLEARANCE = 0.048;
  const BENCH_ELBOW_CLEARANCE = 0.064;
  const BENCH_SHOULDER_CLEARANCE = 0.072;
  // Right forearm rest direction in fp_hands.glb (from lowerarm01_r to wrist_r).
  const DEFAULT_REST_AXIS_R = [-0.507144, -0.480291, 0.715629];

  // Bench-mode arm anchor: seated camera-side and above the oak workbench plane so the right
  // forearm enters cleanly above the front edge of the bench without dipping through the mat.
  const BENCH_ARM = {
    shoulder_r: [0.24, -0.34, 0.22],
    upper: 0.34,
    forearm: 0.32,
    pole_r: [0.75, -0.38, 0.28]
  };

  // Relaxed down-at-the-sides idle pose for empty-handed walking in FP (out of the chest viewport).
  const IDLE_SIDE_R = {
    pos: [0.30, -0.84, 0.04],
    pitchRad: -1.30
  };

  // Workbench idle rest pose tucked camera-side behind the viewport edge and above the benchtop.
  const BENCH_REST_R = {
    pos: [0.32, -0.34, 0.24],
    pitchRad: -0.40
  };

  // Seated car steering-wheel 10-and-2 hand pose (fallback eye-relative coordinates matching STEERING_CENTER).
  const CAR_WHEEL_R = {
    pos: [0.163, -0.249, -0.60],
    grip: "handle"
  };

  // Seated driver arm anchor: shoulders slightly forward toward the wheel so 10-and-2 elbows bend naturally.
  const CAR_ARM = {
    shoulder_r: [0.21, -0.24, -0.12],
    upper: 0.34,
    forearm: 0.31,
    pole_r: [0.55, -0.82, -0.08]
  };

  // Phone-call left-hand cradle anchor: left shoulder slightly forward-left so the forearm reaches the lifted handset cleanly.
  const PHONE_ARM = {
    shoulder_r: [0.22, -0.24, 0.04],
    upper: 0.34,
    forearm: 0.30,
    pole_r: [0.52, -0.82, 0.14]
  };

  const SLEEVE_STYLES = {
    garage: { color: 0xffffff, roughness: 0.86, label: "garage" },
    street: { color: 0x6b5c4f, roughness: 0.90, label: "street" },
    coveralls: { color: 0x24344d, roughness: 0.84, label: "coveralls" }
  };

  const COVERALLS_PHASES = {
    clock_in: true,
    press: true,
    press_2: true,
    press_3: true,
    all_hands: true,
    follow: true,
    take_envelope: true,
    return_badge: true,
    walk_out: true,
    clear_locker: true
  };

  // Maps game state to cuff sleeve style: street before changing at locker 1147 (and driving home after),
  // dark navy work coveralls during the shift through clear_locker, rolled chambray shirt in the garage.
  function sleeveStyleForState(state) {
    if (!state || state.phase !== "prologue") return "garage";
    const p = state.prologue && state.prologue.phase;
    return COVERALLS_PHASES[p] ? "coveralls" : "street";
  }

  function buildSleeveTexture(THREE, style) {
    if (typeof document === "undefined" || !THREE || !THREE.CanvasTexture) return null;
    const size = 256;
    const c = document.createElement("canvas");
    c.width = size;
    c.height = size;
    const g = c.getContext("2d");
    if (!g) return null;
    if (style === "coveralls") {
      // Heavy industrial dark navy cotton twill work coveralls with subtle diagonal weave and stitched seams.
      g.fillStyle = "#1c2a3f";
      g.fillRect(0, 0, size, size);
      g.strokeStyle = "rgba(44, 62, 92, 0.42)";
      g.lineWidth = 1.5;
      for (let i = -size; i < size * 2; i += 4) {
        g.beginPath();
        g.moveTo(i, 0);
        g.lineTo(i + size, size);
        g.stroke();
      }
      g.strokeStyle = "rgba(10, 15, 24, 0.30)";
      for (let y = 0; y < size; y += 6) {
        g.beginPath();
        g.moveTo(0, y);
        g.lineTo(size, y);
        g.stroke();
      }
      // Faint double-needle topstitching bands typical of workwear sleeves.
      g.strokeStyle = "rgba(72, 92, 120, 0.35)";
      g.setLineDash([5, 3]);
      g.lineWidth = 1.2;
      g.beginPath();
      g.moveTo(0, 28); g.lineTo(size, 28);
      g.moveTo(0, 34); g.lineTo(size, 34);
      g.stroke();
      g.setLineDash([]);
    } else if (style === "street") {
      // Casual street charcoal-brown flannel jacket weave.
      g.fillStyle = "#4a3f36";
      g.fillRect(0, 0, size, size);
      g.fillStyle = "rgba(32, 28, 26, 0.45)";
      for (let x = 0; x < size; x += 64) g.fillRect(x, 0, 22, size);
      for (let y = 0; y < size; y += 64) g.fillRect(0, y, size, 22);
      g.fillStyle = "rgba(118, 86, 62, 0.32)";
      for (let x = 28; x < size; x += 64) g.fillRect(x, 0, 8, size);
      for (let y = 28; y < size; y += 64) g.fillRect(0, y, size, 8);
      g.strokeStyle = "rgba(182, 162, 138, 0.22)";
      g.lineWidth = 1.2;
      for (let k = 10; k < size; k += 64) {
        g.beginPath(); g.moveTo(k, 0); g.lineTo(k, size); g.stroke();
        g.beginPath(); g.moveTo(0, k); g.lineTo(size, k); g.stroke();
      }
    } else {
      return null;
    }
    const tex = new THREE.CanvasTexture(c);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    if (THREE.SRGBColorSpace) tex.colorSpace = THREE.SRGBColorSpace;
    tex.needsUpdate = true;
    return tex;
  }

  // ---------- quaternion and vector math on [x, y, z, w] and [x, y, z] ----------
  function qmul(a, b) {
    return [
      a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
      a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
      a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
      a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2]
    ];
  }
  function qconj(q) { return [-q[0], -q[1], -q[2], q[3]]; }
  function qnorm(q) {
    const l = Math.hypot(q[0], q[1], q[2], q[3]) || 1;
    return [q[0] / l, q[1] / l, q[2] / l, q[3] / l];
  }
  function qrot(q, v) {
    const p = qmul(qmul(q, [v[0], v[1], v[2], 0]), qconj(q));
    return [p[0], p[1], p[2]];
  }
  function vsub(a, b) { return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]; }
  function vadd(a, b) { return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]; }
  function vscale(a, s) { return [a[0] * s, a[1] * s, a[2] * s]; }
  function vdot(a, b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
  function vcross(a, b) { return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; }
  function vlen(a) { return Math.hypot(a[0], a[1], a[2]); }
  function vnorm(a) { const l = vlen(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; }

  // Shortest rotation taking unit vector a onto unit vector b.
  function qFromTo(a, b) {
    const d = vdot(a, b);
    if (d < -0.999999) {
      const axis = vnorm(Math.abs(a[0]) < 0.9 ? vcross(a, [1, 0, 0]) : vcross(a, [0, 1, 0]));
      return [axis[0], axis[1], axis[2], 0];
    }
    const c = vcross(a, b);
    return qnorm([c[0], c[1], c[2], 1 + d]);
  }

  function qslerp(a, b, t) {
    let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3];
    let bb = b;
    if (d < 0) { d = -d; bb = [-b[0], -b[1], -b[2], -b[3]]; }
    if (d > 0.9995) return qnorm([0, 1, 2, 3].map(function (i) { return a[i] + (bb[i] - a[i]) * t; }));
    const th = Math.acos(d), s = Math.sin(th);
    const wa = Math.sin((1 - t) * th) / s, wb = Math.sin(t * th) / s;
    return [0, 1, 2, 3].map(function (i) { return a[i] * wa + bb[i] * wb; });
  }

  // Mirror a right-hand pose across the x = 0 plane (for the left hand).
  function mirrorPos(p) { return [-p[0], p[1], p[2]]; }
  function mirrorQuat(q) { return [q[0], -q[1], -q[2], q[3]]; }

  function eyeToWorld(eye, p) {
    const c = Math.cos(eye.yaw), sn = Math.sin(eye.yaw);
    return [eye.pos[0] + p[0] * c + p[2] * sn, eye.pos[1] + p[1], eye.pos[2] - p[0] * sn + p[2] * c];
  }
  function eyeYawQuat(eye) { return [0, Math.sin(eye.yaw / 2), 0, Math.cos(eye.yaw / 2)]; }

  // ---------- solvers ----------

  // World wrist from a held part: wrist = part * grip * inverse(socket). All transforms are {pos, quat}.
  function wristFromPart(part, grip, socket) {
    const gq = qmul(part.quat, grip.quat);
    const gp = vadd(part.pos, qrot(part.quat, grip.pos));
    const sInv = qconj(socket.quat);
    const quat = qnorm(qmul(gq, sInv));
    const pos = vsub(gp, qrot(quat, socket.pos));
    return { pos: pos, quat: quat };
  }

  // Bench-mode wrist target: rolls about the part's grip +X axis so the forearm axis aligns naturally
  // back toward the camera-side shoulder with gentle upward bias (no wrist kink or upside-down mat clip),
  // then enforces the world-space bench-plane wrist floor.
  function benchWristFromPart(part, grip, socket, eye, benchSurfaceY, armSpec, restAxis, side) {
    const s = side === "l" ? "l" : "r";
    const A = armSpec || BENCH_ARM;
    const axisR = restAxis || (s === "l" ? mirrorPos(DEFAULT_REST_AXIS_R) : DEFAULT_REST_AXIS_R);
    const gq = qmul(part.quat, grip.quat);
    const gp = vadd(part.pos, qrot(part.quat, grip.pos));
    const sInv = qconj(socket.quat);
    const u = vscale(qrot(sInv, axisR), -1);
    const shLocal = s === "l" ? mirrorPos(A.shoulder_r) : A.shoulder_r;
    const shWorld = eye ? eyeToWorld(eye, shLocal) : [gp[0] + (s === "l" ? -0.24 : 0.24), gp[1] + 0.25, gp[2] + 0.45];
    const toSh = vnorm(vsub(shWorld, gp));
    const desiredDir = vnorm(vadd([0, 0.35, 0], toSh));
    const dLocal = qrot(qconj(gq), desiredDir);
    const cosTerm = u[1] * dLocal[1] + u[2] * dLocal[2];
    const sinTerm = u[1] * dLocal[2] - u[2] * dLocal[1];
    let useGrip = grip;
    if (Math.hypot(cosTerm, sinTerm) > 1e-4) {
      const theta = Math.atan2(sinTerm, cosTerm);
      const rollX = [Math.sin(theta / 2), 0, 0, Math.cos(theta / 2)];
      useGrip = { pos: grip.pos, quat: qmul(grip.quat, rollX) };
    }
    const hand = wristFromPart(part, useGrip, socket);
    if (typeof benchSurfaceY === "number" && isFinite(benchSurfaceY)) {
      const minWristY = benchSurfaceY + BENCH_WRIST_CLEARANCE;
      if (hand.pos[1] < minWristY) hand.pos = [hand.pos[0], minWristY, hand.pos[2]];
    }
    return hand;
  }

  // Bench-mode arm solver with world-space clearance guards so wrist, shoulder, and elbow never dip
  // below the oak workbench plane across mat pickups, dome cap seating, vise turns, and torque pulls.
  function solveBenchArm(s, hand, eye, benchSurfaceY, armSpec) {
    const A = armSpec || BENCH_ARM;
    const surfaceY = typeof benchSurfaceY === "number" && isFinite(benchSurfaceY) ? benchSurfaceY : BENCH_SURFACE_Y;
    const minWristY = surfaceY + BENCH_WRIST_CLEARANCE;
    const minElbowY = surfaceY + BENCH_ELBOW_CLEARANCE;
    const minShoulderY = surfaceY + BENCH_SHOULDER_CLEARANCE;
    const wristPos = hand.pos[1] < minWristY ? [hand.pos[0], minWristY, hand.pos[2]] : hand.pos.slice();
    const shLocal = s === "r" ? A.shoulder_r : mirrorPos(A.shoulder_r);
    const poleLocal = s === "r" ? A.pole_r : mirrorPos(A.pole_r);
    const shWorld = eyeToWorld(eye, shLocal);
    if (shWorld[1] < minShoulderY) shWorld[1] = minShoulderY;
    const yq = eyeYawQuat(eye);
    const elbow = solveElbow(shWorld, wristPos, A.upper, A.forearm, qrot(yq, poleLocal));
    if (elbow[1] < minElbowY) elbow[1] = minElbowY;
    return {
      hand: { pos: wristPos, quat: hand.quat },
      shoulder: shWorld,
      elbow: elbow
    };
  }

  // Elbow from two-bone IK. pole: the direction the elbow bends toward.
  function solveElbow(shoulder, wrist, upper, fore, pole) {
    const sw = vsub(wrist, shoulder);
    const dist = Math.min(vlen(sw), (upper + fore) * 0.999);
    const n = vnorm(sw);
    const a = (upper * upper - fore * fore + dist * dist) / (2 * dist);
    const h = Math.sqrt(Math.max(upper * upper - a * a, 0));
    const pp = vnorm(vsub(pole, vscale(n, vdot(pole, n))));
    return vadd(vadd(shoulder, vscale(n, a)), vscale(pp, h));
  }

  // Forearm and wrist rotations that put the hand at hand.quat with the forearm aimed from the elbow. The
  // forearm takes the twist about its own axis, so the wrist only bends. restAxis: forearm direction at rest.
  function placeArm(hand, elbow, restAxis) {
    const aim = vnorm(vsub(hand.pos, elbow));
    let fore = qFromTo(restAxis, aim);
    let wrist = qmul(qconj(fore), hand.quat);
    const proj = vscale(restAxis, vdot([wrist[0], wrist[1], wrist[2]], restAxis));
    const twist = qnorm([proj[0], proj[1], proj[2], wrist[3]]);
    fore = qnorm(qmul(fore, twist));
    wrist = qnorm(qmul(qconj(twist), wrist));
    // Bend: angle between the forearm and the hand's own rest-forearm direction after the wrist rotation.
    const bend = Math.acos(Math.max(-1, Math.min(1, vdot(restAxis, qrot(wrist, restAxis))))) * 180 / Math.PI;
    return { fore: fore, wrist: wrist, bend: bend };
  }

  // A blended finger pose: from a snapshot to a target over REGRIP_S.
  function createPoseBlend(initial) {
    let from = initial, to = initial, t = 1;
    return {
      set: function (target, instant) {
        if (target === to) return;
        from = instant ? target : this.current();
        to = target;
        t = instant ? 1 : 0;
      },
      step: function (dt) { t = Math.min(1, t + dt / REGRIP_S); },
      current: function () {
        if (t >= 1) return to;
        const out = {};
        const k = t * t * (3 - 2 * t);
        for (const name in to) out[name] = qslerp(from[name] || [0, 0, 0, 1], to[name], k);
        for (const name in from) if (!(name in out)) out[name] = qslerp(from[name], [0, 0, 0, 1], k);
        return out;
      }
    };
  }

  // ---------- browser binding ----------

  // cfg: { THREE, scene, hands (the loaded fp_hands.glb scene), poses (fp_hand_poses.json), camera,
  //   eye() -> { pos: [x, y, z], yaw: radians } (the player's unpitched frame), active() -> bool,
  //   mode?() -> "fp" | "workbench", seated?() -> false | "car" | "chair", sleeveStyle?() -> "street" | "coveralls" | "garage",
  //   held() -> null | { object (Object3D), grip: { pos: Vector3, quat: Quaternion }, hand: grip name, kind? } }
  function createHands(cfg) {
    const THREE = cfg.THREE;
    const P = cfg.poses;
    const ARM = P.arm;
    const bones = {};
    const cuffEntries = [];
    cfg.hands.traverse(function (o) {
      if (o.isBone) bones[o.name] = o;
      if (o.isMesh) {
        o.frustumCulled = false;
        // Receive room and sun shadows so interior walls block the dawn sun on the hands and sleeves.
        o.receiveShadow = true;
        const mName = o.material && o.material.name ? o.material.name : "";
        if (/cuff/i.test(o.name || "") || /cuff|shirt/i.test(mName)) {
          const mat = o.material || null;
          cuffEntries.push({
            mesh: o,
            mat: mat,
            baseMap: mat ? mat.map || null : null,
            baseRoughness: mat && typeof mat.roughness === "number" ? mat.roughness : 0.86
          });
        }
      }
    });
    cfg.hands.visible = false;
    cfg.scene.add(cfg.hands);

    let sleeveStyle = "garage";
    const sleeveTextures = {};
    function setSleeveStyle(style) {
      const next = SLEEVE_STYLES[style] ? style : "garage";
      if (next === sleeveStyle && cuffEntries.length && cuffEntries[0]._applied) return sleeveStyle;
      sleeveStyle = next;
      const spec = SLEEVE_STYLES[next];
      if (next !== "garage" && !sleeveTextures[next]) {
        const built = buildSleeveTexture(THREE, next);
        if (built) sleeveTextures[next] = built;
      }
      for (let i = 0; i < cuffEntries.length; i++) {
        const entry = cuffEntries[i];
        entry._applied = true;
        const mat = entry.mat;
        if (!mat) continue;
        const tex = next === "garage" ? entry.baseMap : sleeveTextures[next] || null;
        if (tex) {
          mat.map = tex;
          if (mat.color && typeof mat.color.setHex === "function") mat.color.setHex(0xffffff);
        } else {
          if (entry.baseMap !== undefined) mat.map = entry.baseMap;
          if (mat.color && typeof mat.color.setHex === "function") mat.color.setHex(spec.color);
        }
        if (typeof mat.roughness === "number") mat.roughness = next === "garage" ? entry.baseRoughness : spec.roughness;
        mat.needsUpdate = true;
      }
      return sleeveStyle;
    }
    function getSleeveStyle() { return sleeveStyle; }

    // Rest positions in the hands' own frame (all rest rotations are identity, so positions just add up).
    function restWorld(name) {
      let p = [0, 0, 0];
      for (let b = bones[name]; b && b.isBone; b = b.parent) p = vadd(p, b.position.toArray());
      return p;
    }
    const sides = {};
    ["l", "r"].forEach(function (s) {
      const fore = restWorld("forearm_" + s), wristRest = restWorld("wrist_" + s);
      sides[s] = {
        forearmRest: fore,
        forearmParent: vsub(fore, bones["forearm_" + s].position.toArray()),
        wristOffset: vsub(wristRest, fore),
        restAxis: vnorm(vsub(wristRest, restWorld("lowerarm01_" + s))),
        blend: createPoseBlend(P.poses.relaxed[s].bones),
        grip: "relaxed"
      };
    });

    const idle = P.holds.idle.wrist_r;
    function qPitchX(rad) { return [Math.sin(rad / 2), 0, 0, Math.cos(rad / 2)]; }
    function qRollZ(rad) { return [0, 0, Math.sin(rad / 2), Math.cos(rad / 2)]; }
    const idleSideQuatR = qnorm(qmul(qPitchX(IDLE_SIDE_R.pitchRad), idle.quat));
    const benchRestQuatR = qnorm(qmul(qPitchX(BENCH_REST_R.pitchRad), idle.quat));

    function toWorld(eye, p) { return eyeToWorld(eye, p); }
    function yawQuat(eye) { return eyeYawQuat(eye); }

    let cachedBenchSurfaceY = null;
    let benchBox = null;
    function getBenchSurfaceY() {
      if (typeof cfg.benchTopY === "function") {
        const v = cfg.benchTopY();
        if (typeof v === "number" && isFinite(v)) return v;
      } else if (typeof cfg.benchTopY === "number" && isFinite(cfg.benchTopY)) {
        return cfg.benchTopY;
      }
      if (cachedBenchSurfaceY !== null) return cachedBenchSurfaceY;
      if (cfg.scene && typeof cfg.scene.getObjectByName === "function" && THREE && typeof THREE.Box3 === "function") {
        const mat = cfg.scene.getObjectByName("assembly_mat") || cfg.scene.getObjectByName("workbench");
        if (mat) {
          if (!benchBox) benchBox = new THREE.Box3();
          benchBox.setFromObject(mat);
          if (!benchBox.isEmpty() && isFinite(benchBox.max.y) && benchBox.max.y > 0.4 && benchBox.max.y < 1.5) {
            cachedBenchSurfaceY = benchBox.max.y;
            return cachedBenchSurfaceY;
          }
        }
      }
      return BENCH_SURFACE_Y;
    }

    function poseSide(s, hand, grip, eye, armSpec, benchSurfaceY) {
      const sd = sides[s];
      const A = armSpec || ARM;
      let poseHand = hand;
      let elbow;
      if (typeof benchSurfaceY === "number" && isFinite(benchSurfaceY)) {
        const solved = solveBenchArm(s, hand, eye, benchSurfaceY, A);
        poseHand = solved.hand;
        elbow = solved.elbow;
      } else {
        const sh = s === "r" ? A.shoulder_r : mirrorPos(A.shoulder_r);
        const pole = s === "r" ? A.pole_r : mirrorPos(A.pole_r);
        const yq = yawQuat(eye);
        elbow = solveElbow(toWorld(eye, sh), hand.pos, A.upper, A.forearm, qrot(yq, pole));
      }
      const arm = placeArm(poseHand, elbow, sd.restAxis);
      const fb = bones["forearm_" + s];
      fb.quaternion.fromArray(arm.fore);
      fb.position.fromArray(vsub(vsub(poseHand.pos, qrot(arm.fore, sd.wristOffset)), sd.forearmParent));
      bones["wrist_" + s].quaternion.fromArray(arm.wrist);
      if (sd.grip !== grip) { sd.blend.set(P.poses[grip][s].bones); sd.grip = grip; }
      const cur = sd.blend.current();
      for (const name in bones) {
        if (name.endsWith("_" + s) && (name.startsWith("finger") || name.startsWith("metacarpal"))) {
          bones[name].quaternion.fromArray(cur[name] || [0, 0, 0, 1]);
        }
      }
    }

    function poseFromEye(s, eye, posR, quatR) {
      const pos = s === "r" ? posR : mirrorPos(posR);
      const quat = s === "r" ? quatR : mirrorQuat(quatR);
      return { pos: toWorld(eye, pos), quat: qmul(yawQuat(eye), quat) };
    }

    function idleHand(s, eye) {
      return poseFromEye(s, eye, IDLE_SIDE_R.pos, idleSideQuatR);
    }

    function benchRestHand(s, eye) {
      return poseFromEye(s, eye, BENCH_REST_R.pos, benchRestQuatR);
    }

    const _wp = new THREE.Vector3(), _wq = new THREE.Quaternion();
    let wheelClock = 0;
    function findNearestSteeringWheel(eye) {
      if (!cfg.scene || typeof cfg.scene.traverse !== "function") return null;
      let best = null, bestD2 = 2.25;
      cfg.scene.traverse(function (o) {
        if (o.name !== "steering_wheel" || !o.visible) return;
        let vis = true;
        for (let p = o.parent; p; p = p.parent) if (!p.visible) { vis = false; break; }
        if (!vis) return;
        o.getWorldPosition(_wp);
        const dx = _wp.x - eye.pos[0], dy = _wp.y - eye.pos[1], dz = _wp.z - eye.pos[2];
        const d2 = dx * dx + dy * dy + dz * dz;
        if (d2 < bestD2) { bestD2 = d2; best = o; }
      });
      return best;
    }

    function carWheelHand(s, eye, dt) {
      const wheel = findNearestSteeringWheel(eye);
      if (wheel) {
        wheel.updateWorldMatrix(true, false);
        wheel.getWorldPosition(_wp);
        wheel.getWorldQuaternion(_wq);
        const partTf = { pos: _wp.toArray(), quat: _wq.toArray() };
        // Exact 10-and-2 grip points on the R = 0.188 m rim tilted 24 deg top-toward-windshield.
        const R = 0.188;
        const tilt = 24 * Math.PI / 180;
        const sway = Math.sin(wheelClock * 0.9) * 0.035;
        const ang = (s === "r" ? 30 * Math.PI / 180 : 150 * Math.PI / 180) + sway;
        const rx = R * Math.cos(ang);
        const rUp = R * Math.sin(ang);
        const localPos = [rx, rUp * Math.cos(tilt), -rUp * Math.sin(tilt)];
        // Rim tangent axis pointing upward along the grip at 10 o'clock and 2 o'clock.
        const tx = -Math.sin(ang);
        const tUp = Math.cos(ang);
        const rawTan = [tx, tUp * Math.cos(tilt), -tUp * Math.sin(tilt)];
        const tan = s === "r" ? vnorm(rawTan) : vnorm(vscale(rawTan, -1));
        const gripTf = { pos: localPos, quat: qFromTo([1, 0, 0], tan) };
        const sock = P.poses[CAR_WHEEL_R.grip][s].socket;
        return benchWristFromPart(partTf, gripTf, sock, eye, null, CAR_ARM, sides[s].restAxis, s);
      }
      return poseFromEye(s, eye, CAR_WHEEL_R.pos, idle.quat);
    }

    function vlerp(a, b, t) {
      return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
    }

    let benchReach = 0;
    let lastBenchHand = null;
    let lastBenchGrip = "relaxed";

    const _p = new THREE.Vector3(), _q = new THREE.Quaternion();
    function heldTargetPose(h, eye, benchSurfaceY, armSpec) {
      const side = h.side === "l" ? "l" : "r";
      const useBench = typeof benchSurfaceY === "number" && isFinite(benchSurfaceY);
      h.object.getWorldPosition(_p);
      if (h.kind === "vise") {
        // Grip the vise T-bar handle from the right side with a gentle crank oscillation rather than twisting 900 deg.
        const crank = Math.sin((h.spinValue || 0) * (h.spinTurns || 1) * Math.PI * 2) * 0.36;
        const yq = yawQuat(eye);
        const crankQ = qnorm(qmul(yq, qmul(qRollZ(crank), idle.quat)));
        const sock = (P.poses[h.hand] || P.poses.pinch)[side].socket;
        const gripWorld = vadd(_p.toArray(), qrot(yq, [0.024, 0.008, 0.012]));
        const pos = vsub(gripWorld, qrot(crankQ, sock.pos));
        if (useBench) {
          const minWristY = benchSurfaceY + BENCH_WRIST_CLEARANCE;
          if (pos[1] < minWristY) pos[1] = minWristY;
        }
        return {
          pos: pos,
          quat: crankQ,
          grip: P.poses[h.hand] ? h.hand : "pinch",
          side: side
        };
      }
      h.object.getWorldQuaternion(_q);
      const gripName = P.poses[h.hand] ? h.hand : "pinch";
      const sock = P.poses[gripName][side].socket;
      const partTf = { pos: _p.toArray(), quat: _q.toArray() };
      const gripTf = { pos: h.grip.pos.toArray(), quat: h.grip.quat.toArray() };
      const sockTf = { pos: sock.pos, quat: sock.quat };
      const useRollSolve = useBench || h.kind === "phone" || h.kind === "saw";
      const hand = useRollSolve
        ? benchWristFromPart(partTf, gripTf, sockTf, eye, useBench ? benchSurfaceY : null, armSpec || BENCH_ARM, sides[side].restAxis, side)
        : wristFromPart(partTf, gripTf, sockTf);
      return { pos: hand.pos, quat: hand.quat, grip: gripName, side: side };
    }

    function update(dt) {
      const on = cfg.active();
      cfg.hands.visible = on;
      if (!on) return;
      if (cfg.sleeveStyle) setSleeveStyle(cfg.sleeveStyle());
      const eye = cfg.eye();
      const mode = cfg.mode ? cfg.mode() : "fp";
      const seated = cfg.seated ? cfg.seated() : false;
      const stepDt = Math.max(0, dt || 0);
      wheelClock += stepDt;
      sides.l.blend.step(stepDt);
      sides.r.blend.step(stepDt);
      const h = cfg.held();
      if (mode === "workbench") {
        const benchSurfaceY = getBenchSurfaceY();
        const restR = benchRestHand("r", eye);
        if (h && P.poses[h.hand]) {
          const target = heldTargetPose(h, eye, benchSurfaceY, BENCH_ARM);
          benchReach = benchReach < 0.7 ? 0.78 : Math.min(1, benchReach + (1 - benchReach) * (1 - Math.exp(-stepDt * 22)));
          if (benchReach > 0.995) benchReach = 1;
          lastBenchHand = { pos: target.pos, quat: target.quat };
          lastBenchGrip = target.grip;
          const hand = benchReach >= 1 ? target : {
            pos: vlerp(restR.pos, target.pos, benchReach),
            quat: qslerp(restR.quat, target.quat, benchReach)
          };
          poseSide("r", hand, target.grip, eye, BENCH_ARM, benchSurfaceY);
        } else {
          benchReach = Math.max(0, benchReach - benchReach * (1 - Math.exp(-stepDt * 12)));
          if (benchReach < 0.01) { benchReach = 0; lastBenchHand = null; }
          const hand = lastBenchHand && benchReach > 0 ? {
            pos: vlerp(restR.pos, lastBenchHand.pos, benchReach),
            quat: qslerp(restR.quat, lastBenchHand.quat, benchReach)
          } : restR;
          poseSide("r", hand, benchReach > 0.35 ? lastBenchGrip : "relaxed", eye, BENCH_ARM, benchReach > 0 ? benchSurfaceY : null);
        }
        poseSide("l", benchRestHand("l", eye), "relaxed", eye, BENCH_ARM, null);
        return;
      }
      benchReach = 0;
      lastBenchHand = null;
      if (h && P.poses[h.hand]) {
        const isSaw = h.kind === "saw";
        const isPhone = h.kind === "phone";
        const armUse = isPhone ? PHONE_ARM : (isSaw ? BENCH_ARM : ARM);
        const surfY = isSaw ? getBenchSurfaceY() : null;
        const target = heldTargetPose(h, eye, surfY, armUse);
        const side = target.side;
        const other = side === "l" ? "r" : "l";
        poseSide(side, target, target.grip, eye, armUse, surfY);
        poseSide(other, idleHand(other, eye), "relaxed", eye, ARM);
      } else if (seated === "car" || seated === true) {
        poseSide("r", carWheelHand("r", eye, stepDt), CAR_WHEEL_R.grip, eye, CAR_ARM);
        poseSide("l", carWheelHand("l", eye, stepDt), CAR_WHEEL_R.grip, eye, CAR_ARM);
      } else {
        poseSide("r", idleHand("r", eye), "relaxed", eye, ARM);
        poseSide("l", idleHand("l", eye), "relaxed", eye, ARM);
      }
    }

    // Bench events: a regrip switches the finger pose with a blend; grab and release follow held().
    function onEvent(type, data) {
      if (type === "regrip" && data && P.poses[data.to]) sides.r.blend.set(P.poses[data.to].r.bones);
    }

    function dispose() {
      cfg.scene.remove(cfg.hands);
      for (const k in sleeveTextures) {
        if (sleeveTextures[k] && typeof sleeveTextures[k].dispose === "function") sleeveTextures[k].dispose();
      }
    }

    return {
      update: update,
      onEvent: onEvent,
      setSleeveStyle: setSleeveStyle,
      getSleeveStyle: getSleeveStyle,
      dispose: dispose
    };
  }

  return {
    REGRIP_S: REGRIP_S,
    BENCH_SURFACE_Y: BENCH_SURFACE_Y,
    BENCH_WRIST_CLEARANCE: BENCH_WRIST_CLEARANCE,
    BENCH_ELBOW_CLEARANCE: BENCH_ELBOW_CLEARANCE,
    BENCH_SHOULDER_CLEARANCE: BENCH_SHOULDER_CLEARANCE,
    BENCH_ARM: BENCH_ARM,
    CAR_ARM: CAR_ARM,
    PHONE_ARM: PHONE_ARM,
    IDLE_SIDE_R: IDLE_SIDE_R,
    BENCH_REST_R: BENCH_REST_R,
    CAR_WHEEL_R: CAR_WHEEL_R,
    SLEEVE_STYLES: SLEEVE_STYLES,
    sleeveStyleForState: sleeveStyleForState,
    qmul: qmul, qrot: qrot, qslerp: qslerp, mirrorQuat: mirrorQuat,
    wristFromPart: wristFromPart,
    benchWristFromPart: benchWristFromPart,
    solveElbow: solveElbow,
    solveBenchArm: solveBenchArm,
    placeArm: placeArm,
    createPoseBlend: createPoseBlend,
    createHands: createHands
  };
});
