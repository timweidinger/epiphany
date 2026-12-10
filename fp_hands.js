/* Epiphany: first-person hands (behind ?hands=1, not shown by default).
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
  //   held() -> null | { object (Object3D), grip: { pos: Vector3, quat: Quaternion }, hand: grip name } }
  function createHands(cfg) {
    const THREE = cfg.THREE;
    const P = cfg.poses;
    const ARM = P.arm;
    const bones = {};
    cfg.hands.traverse(function (o) {
      if (o.isBone) bones[o.name] = o;
      if (o.isMesh) o.frustumCulled = false;
    });
    cfg.hands.visible = false;
    cfg.scene.add(cfg.hands);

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

    function toWorld(eye, p) {
      const c = Math.cos(eye.yaw), sn = Math.sin(eye.yaw);
      return [eye.pos[0] + p[0] * c + p[2] * sn, eye.pos[1] + p[1], eye.pos[2] - p[0] * sn + p[2] * c];
    }
    function yawQuat(eye) { return [0, Math.sin(eye.yaw / 2), 0, Math.cos(eye.yaw / 2)]; }

    function poseSide(s, hand, grip, eye) {
      const sd = sides[s];
      const sh = s === "r" ? ARM.shoulder_r : mirrorPos(ARM.shoulder_r);
      const pole = s === "r" ? ARM.pole_r : mirrorPos(ARM.pole_r);
      const yq = yawQuat(eye);
      const elbow = solveElbow(toWorld(eye, sh), hand.pos, ARM.upper, ARM.forearm, qrot(yq, pole));
      const arm = placeArm(hand, elbow, sd.restAxis);
      const fb = bones["forearm_" + s];
      fb.quaternion.fromArray(arm.fore);
      fb.position.fromArray(vsub(vsub(hand.pos, qrot(arm.fore, sd.wristOffset)), sd.forearmParent));
      bones["wrist_" + s].quaternion.fromArray(arm.wrist);
      if (sd.grip !== grip) { sd.blend.set(P.poses[grip][s].bones); sd.grip = grip; }
      const cur = sd.blend.current();
      for (const name in bones) {
        if (name.endsWith("_" + s) && (name.startsWith("finger") || name.startsWith("metacarpal"))) {
          bones[name].quaternion.fromArray(cur[name] || [0, 0, 0, 1]);
        }
      }
    }

    function idleHand(s, eye) {
      const pos = s === "r" ? idle.pos : mirrorPos(idle.pos);
      const quat = s === "r" ? idle.quat : mirrorQuat(idle.quat);
      return { pos: toWorld(eye, pos), quat: qmul(yawQuat(eye), quat) };
    }

    const _p = new THREE.Vector3(), _q = new THREE.Quaternion();
    function update(dt) {
      const on = cfg.active();
      cfg.hands.visible = on;
      if (!on) return;
      const eye = cfg.eye();
      sides.l.blend.step(dt);
      sides.r.blend.step(dt);
      const h = cfg.held();
      if (h && P.poses[h.hand]) {
        h.object.getWorldPosition(_p);
        h.object.getWorldQuaternion(_q);
        const sock = P.poses[h.hand].r.socket;
        const hand = wristFromPart({ pos: _p.toArray(), quat: _q.toArray() },
          { pos: h.grip.pos.toArray(), quat: h.grip.quat.toArray() }, { pos: sock.pos, quat: sock.quat });
        poseSide("r", hand, h.hand, eye);
      } else {
        poseSide("r", idleHand("r", eye), "relaxed", eye);
      }
      poseSide("l", idleHand("l", eye), "relaxed", eye);
    }

    // Bench events: a regrip switches the finger pose with a blend; grab and release follow held().
    function onEvent(type, data) {
      if (type === "regrip" && data && P.poses[data.to]) sides.r.blend.set(P.poses[data.to].r.bones);
    }

    function dispose() { cfg.scene.remove(cfg.hands); }

    return { update: update, onEvent: onEvent, dispose: dispose };
  }

  // True only with ?hands=1 in the page URL. Read here, not in game.html, which reads no URL parameters.
  function flagOn() {
    return typeof location !== "undefined" && /[?&]hands=1(&|$)/.test(location.search);
  }

  return {
    REGRIP_S: REGRIP_S,
    flagOn: flagOn,
    qmul: qmul, qrot: qrot, qslerp: qslerp, mirrorQuat: mirrorQuat,
    wristFromPart: wristFromPart,
    solveElbow: solveElbow,
    placeArm: placeArm,
    createPoseBlend: createPoseBlend,
    createHands: createHands
  };
});
