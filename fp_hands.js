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
  const BENCH_ELBOW_CLEARANCE = 0.145;
  const BENCH_SHOULDER_CLEARANCE = 0.155;
  const BENCH_PART16_CLEAR_RADIUS = 0.088;
  const BENCH_PART16_MAT_OFFSET = {
    min: [0.1177, 0.001, 0.1096],
    max: [0.2418, 0.1165, 0.2508]
  };
  const BENCH_MAX_WRIST_BEND_DEG = 38;
  const CAR_MAX_WRIST_BEND_DEG = 20;
  const PHONE_MAX_WRIST_BEND_DEG = 20;
  const STEERING_WHEEL_MAX_DIST = 0.95;
  const PHONE_WRIST_LIFT_Y = 0.016;
  // Right forearm rest direction in fp_hands.glb (from lowerarm01_r to wrist_r).
  const DEFAULT_REST_AXIS_R = [-0.507144, -0.480291, 0.715629];

  // Bench-mode arm anchor: seated camera-side and well above the oak workbench plane so the right
  // forearm arches naturally over the mat parts without dipping through standing assemblies.
  const BENCH_ARM = {
    shoulder_r: [0.28, -0.23, 0.20],
    upper: 0.35,
    forearm: 0.33,
    pole_r: [0.84, 0.04, 0.08]
  };

  // Relaxed down-at-the-sides idle pose for empty-handed walking in FP (out of the chest viewport).
  const IDLE_SIDE_R = {
    pos: [0.30, -0.84, 0.04],
    pitchRad: -1.30
  };

  // Workbench idle rest pose tucked camera-side behind the viewport edge and above the front mat row.
  const BENCH_REST_R = {
    pos: [0.34, -0.22, 0.22],
    pitchRad: -0.40
  };

  // Seated car steering-wheel 10-and-2 hand pose (fallback eye-relative coordinates matching STEERING_CENTER).
  const CAR_WHEEL_R = {
    pos: [0.163, -0.249, -0.60],
    grip: "wheel"
  };

  // Seated driver arm anchor: natural shoulder height and relaxed outward elbow flare for straight, smooth 10-and-2 wrists.
  const CAR_ARM = {
    shoulder_r: [0.24, -0.17, -0.04],
    upper: 0.34,
    forearm: 0.31,
    pole_r: [0.86, -0.38, -0.06]
  };

  // Phone-call left-hand cradle anchor: raised shoulder and high left elbow so forearm clears the coiled cord
  // while Roger's hand grips the middle waist of the handset shaft cleanly below the top earpiece cup.
  const PHONE_ARM = {
    shoulder_r: [0.22, -0.09, 0.06],
    upper: 0.34,
    forearm: 0.30,
    pole_r: [0.54, -0.40, 0.18]
  };

  // Small-component inspection arm anchor: right hand enters naturally from lower-right to hold valve parts up to the light.
  const INSPECT_ARM = {
    shoulder_r: [0.22, -0.24, 0.08],
    upper: 0.34,
    forearm: 0.30,
    pole_r: [0.64, -0.58, 0.16]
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

  // Returns true when workbench assembly hands should retract cleanly out of frame:
  // whenever Exploded View is active or animating, or once all assembly steps (default 20) are seated.
  function shouldRetractWorkbenchHands(cfg, globalRef) {
    const c = cfg || {};
    if (typeof c.workbenchRetract === "function") {
      if (c.workbenchRetract()) return true;
    } else if (c.workbenchRetract === true) {
      return true;
    }
    if (typeof c.exploded === "function") {
      if (c.exploded()) return true;
    } else if (c.exploded === true) {
      return true;
    }
    if (typeof c.assemblyComplete === "function") {
      if (c.assemblyComplete()) return true;
    } else if (c.assemblyComplete === true) {
      return true;
    }
    let st = null;
    if (typeof c.workbenchState === "function") {
      st = c.workbenchState();
    } else if (c.workbenchState && typeof c.workbenchState === "object") {
      st = c.workbenchState;
    }
    if (!st) {
      const g = globalRef || (typeof globalThis !== "undefined" ? globalThis : null);
      const epi = g && g.__EPIPHANY__ ? g.__EPIPHANY__ : null;
      if (epi) {
        if (typeof epi.getExplodedState === "function") {
          const ex = epi.getExplodedState();
          if (ex && (ex.active || (typeof ex.animFactor === "number" && ex.animFactor > 0.01))) return true;
        }
        if (typeof epi.getState === "function") {
          st = epi.getState();
        }
      }
    }
    if (st && typeof st === "object") {
      if (st.explodedView) return true;
      const total = typeof st.totalSteps === "number" && st.totalSteps > 0 ? st.totalSteps : 20;
      if (Array.isArray(st.installedParts) && st.installedParts.length >= total) return true;
      if (typeof st.step === "number" && st.step >= total) return true;
    }
    return false;
  }

  // Returns true while Part #16 (standing Cover Flange) is still resting on the front-right mat slot
  // and is not currently the part being picked up.
  function isPart16OnMat(cfg, globalRef, held) {
    if (held) {
      if (held.id === 16) return false;
      const obj = held.object;
      if (obj && (obj.name === "part_16" || (obj.userData && obj.userData.partIdx === 16))) return false;
    }
    const c = cfg || {};
    if (typeof c.part16OnMat === "function") return !!c.part16OnMat();
    if (typeof c.part16OnMat === "boolean") return c.part16OnMat;
    let st = null;
    if (typeof c.workbenchState === "function") {
      st = c.workbenchState();
    } else if (c.workbenchState && typeof c.workbenchState === "object") {
      st = c.workbenchState;
    }
    if (!st) {
      const g = globalRef || (typeof globalThis !== "undefined" ? globalThis : null);
      const epi = g && g.__EPIPHANY__ ? g.__EPIPHANY__ : null;
      if (epi && typeof epi.getState === "function") st = epi.getState();
    }
    if (st && typeof st === "object") {
      if (Array.isArray(st.installedParts)) return st.installedParts.indexOf(16) === -1;
      if (typeof st.step === "number") return st.step < 16;
    }
    return false;
  }

  // Default world-space AABB of Part #16 resting on the workbench mat relative to matCenter [x, benchY, z].
  function defaultPart16Box(matCenter) {
    const mc = matCenter || [0, BENCH_SURFACE_Y, -2.48];
    return {
      min: [mc[0] + BENCH_PART16_MAT_OFFSET.min[0], mc[1] + BENCH_PART16_MAT_OFFSET.min[1], mc[2] + BENCH_PART16_MAT_OFFSET.min[2]],
      max: [mc[0] + BENCH_PART16_MAT_OFFSET.max[0], mc[1] + BENCH_PART16_MAT_OFFSET.max[1], mc[2] + BENCH_PART16_MAT_OFFSET.max[2]]
    };
  }

  // Closest distance from line segment a->b to an axis-aligned box { min, max }.
  function segmentDistanceToBox(a, b, box) {
    const mn = box.min, mx = box.max;
    let minD = 1e9, minT = 0, closestPt = a;
    const steps = 48;
    for (let i = 0; i <= steps; i++) {
      const t = i / steps;
      const px = a[0] + (b[0] - a[0]) * t;
      const py = a[1] + (b[1] - a[1]) * t;
      const pz = a[2] + (b[2] - a[2]) * t;
      const cx = clamp(px, mn[0], mx[0]);
      const cy = clamp(py, mn[1], mx[1]);
      const cz = clamp(pz, mn[2], mx[2]);
      const d = Math.hypot(px - cx, py - cy, pz - cz);
      if (d < minD) { minD = d; minT = t; closestPt = [px, py, pz]; }
    }
    return { minD: minD, minT: minT, closestPt: closestPt };
  }

  // Lifts and subtly biases the right workbench elbow away from a standing mat obstacle (Cover Flange #16)
  // so the full rolled-sleeve forearm centerline glides cleanly over it with visible daylight while keeping
  // the elbow on the player's side of the wrist and comfortably below eye height.
  function clearBenchObstacleElbow(wristPos, elbowIn, obstacle, eye, clearRadius) {
    if (!obstacle || !obstacle.min || !obstacle.max) return elbowIn;
    const r = typeof clearRadius === "number" && isFinite(clearRadius) ? clearRadius : BENCH_PART16_CLEAR_RADIUS;
    const elbow = elbowIn.slice();
    const baseLen = Math.max(0.24, vlen(vsub(elbow, wristPos)));
    const maxY = eye ? eye.pos[1] - 0.06 : 1.25;
    const c = eye ? Math.cos(eye.yaw) : 1;
    const sn = eye ? Math.sin(eye.yaw) : 0;
    const eyeRight = [c, 0, -sn];
    const eyeBack = [sn, 0, c]; // points toward player/camera
    const clampPlayerSide = function (pt) {
      const rel = vsub(pt, wristPos);
      const backDot = vdot(rel, eyeBack);
      if (backDot < 0.14) {
        const push = 0.14 - backDot;
        pt[0] += eyeBack[0] * push;
        pt[2] += eyeBack[2] * push;
      }
      if (pt[1] > maxY) pt[1] = maxY;
    };
    for (let iter = 0; iter < 16; iter++) {
      const dir = vnorm(vsub(elbow, wristPos));
      const sleeveEnd = vadd(wristPos, vscale(dir, 0.48));
      const res = segmentDistanceToBox(wristPos, sleeveEnd, obstacle);
      if (res.minD >= r) break;
      const deficit = r - res.minD;
      const lever = Math.max(0.10, res.minT * 0.48);
      const scale = (baseLen / lever) * deficit * 0.92;
      const isLeftOfObs = wristPos[0] < obstacle.min[0] - 0.03 && (!eye || eye.yaw < 0.15);
      const rightWeight = isLeftOfObs ? -0.28 : 0.46;
      const upWeight = isLeftOfObs ? 1.40 : 1.12;
      elbow[1] += scale * upWeight;
      elbow[0] += eyeRight[0] * scale * rightWeight - eyeBack[0] * scale * 0.16;
      elbow[2] += eyeRight[2] * scale * rightWeight - eyeBack[2] * scale * 0.16;
      clampPlayerSide(elbow);
      const ndir = vnorm(vsub(elbow, wristPos));
      elbow[0] = wristPos[0] + ndir[0] * baseLen;
      elbow[1] = wristPos[1] + ndir[1] * baseLen;
      elbow[2] = wristPos[2] + ndir[2] * baseLen;
      clampPlayerSide(elbow);
    }
    return elbow;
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
      // Brushed charcoal-brown plaid cotton flannel weave with subtle diagonal twill grain.
      c.width = 512;
      c.height = 512;
      const sz = 512;
      g.fillStyle = "#52463c";
      g.fillRect(0, 0, sz, sz);
      // Primary dark charcoal plaid bands (scaled cleanly for UV_SPAN = 0.78 m).
      g.fillStyle = "rgba(30, 25, 22, 0.40)";
      for (let x = 0; x < sz; x += 52) g.fillRect(x, 0, 17, sz);
      for (let y = 0; y < sz; y += 52) g.fillRect(0, y, sz, 17);
      // Warm rust-tan secondary stripes.
      g.fillStyle = "rgba(118, 82, 54, 0.36)";
      for (let x = 23; x < sz; x += 52) g.fillRect(x, 0, 7, sz);
      for (let y = 23; y < sz; y += 52) g.fillRect(0, y, sz, 7);
      // Fine oatmeal overcheck lines.
      g.strokeStyle = "rgba(178, 158, 134, 0.22)";
      g.lineWidth = 1.3;
      for (let k = 8; k < sz; k += 52) {
        g.beginPath(); g.moveTo(k, 0); g.lineTo(k, sz); g.stroke();
        g.beginPath(); g.moveTo(0, k); g.lineTo(sz, k); g.stroke();
      }
      // Subtle diagonal flannel twill weave so the cuff reads as brushed woven fabric close up.
      g.strokeStyle = "rgba(210, 195, 178, 0.06)";
      g.lineWidth = 1;
      for (let i = -sz; i < sz * 2; i += 3) {
        g.beginPath(); g.moveTo(i, 0); g.lineTo(i + sz, sz); g.stroke();
      }
      g.strokeStyle = "rgba(14, 11, 9, 0.09)";
      for (let y = 0; y < sz; y += 3) {
        g.beginPath(); g.moveTo(0, y); g.lineTo(sz, y); g.stroke();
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

  function qPow(q, p) {
    const s = Math.hypot(q[0], q[1], q[2]);
    if (s < 1e-6) return [0, 0, 0, 1];
    const w = q[3] < 0 ? -q[3] : q[3];
    const sign = q[3] < 0 ? -1 : 1;
    const ang = 2 * Math.atan2(s, w) * p;
    const sn = Math.sin(ang / 2) / s * sign;
    return qnorm([q[0] * sn, q[1] * sn, q[2] * sn, Math.cos(ang / 2)]);
  }

  function clamp(v, lo, hi) { return v < lo ? lo : (v > hi ? hi : v); }

  // Mirror a right-hand pose across the x = 0 plane (for the left hand).
  function mirrorPos(p) { return [-p[0], p[1], p[2]]; }
  function mirrorQuat(q) { return [q[0], -q[1], -q[2], q[3]]; }

  function eyeToWorld(eye, p) {
    const c = Math.cos(eye.yaw), sn = Math.sin(eye.yaw);
    return [eye.pos[0] + p[0] * c + p[2] * sn, eye.pos[1] + p[1], eye.pos[2] - p[0] * sn + p[2] * c];
  }
  function worldToEyeLocal(eye, w) {
    const dx = w[0] - eye.pos[0], dy = w[1] - eye.pos[1], dz = w[2] - eye.pos[2];
    const c = Math.cos(eye.yaw), sn = Math.sin(eye.yaw);
    return [dx * c - dz * sn, dy, dx * sn + dz * c];
  }
  function eyeYawQuat(eye) { return [0, Math.sin(eye.yaw / 2), 0, Math.cos(eye.yaw / 2)]; }

  // Build derived ergonomic finger poses from the loaded pose table:
  // - "wheel": symmetrical 10-and-2 steering grip with both thumbs resting naturally UP along the rim.
  // - "torque_handle": snug 15 mm rubber torque-wrench wrap so the index and middle fingers hug the handle cleanly.
  // - "phone_cradle": snug left-hand handset waist cradle.
  // - "inspect_pinch": natural thumb-pad + index/middle precision hold for small valve parts (zero splayed claw or flat thumb).
  // - "bolt_pinch": tight thumb-index pinch with middle/ring/pinky tucked cleanly clear of the valve housing ribs.
  function buildDerivedPoses(poses) {
    const out = {};
    if (!poses || !poses.handle) return out;
    const wheelBase = poses.wheel || poses.handle;
    const wheelL = wheelBase.l;
    const wheelR = wheelBase.r;
    if (wheelL && wheelR) {
      const wheelRBones = Object.assign({}, wheelR.bones);
      if (wheelL.bones) {
        if (wheelL.bones.finger1_1_l) wheelRBones.finger1_1_r = mirrorQuat(wheelL.bones.finger1_1_l);
        if (wheelL.bones.finger1_2_l) wheelRBones.finger1_2_r = mirrorQuat(wheelL.bones.finger1_2_l);
        if (wheelL.bones.finger1_3_l) wheelRBones.finger1_3_r = mirrorQuat(wheelL.bones.finger1_3_l);
      }
      out.wheel = {
        l: { bones: Object.assign({}, wheelL.bones), socket: wheelL.socket },
        r: { bones: wheelRBones, socket: wheelR.socket }
      };
    }
    const baseSmall = poses.handle_small || poses.handle;
    if (baseSmall && baseSmall.r) {
      const tBonesR = Object.assign({}, baseSmall.r.bones);
      if (tBonesR.finger1_2_r) tBonesR.finger1_2_r = qPow(tBonesR.finger1_2_r, 1.35);
      if (tBonesR.finger1_3_r) tBonesR.finger1_3_r = qPow(tBonesR.finger1_3_r, 1.35);
      if (tBonesR.finger2_1_r) tBonesR.finger2_1_r = qPow(tBonesR.finger2_1_r, 1.45);
      if (tBonesR.finger2_2_r) tBonesR.finger2_2_r = qPow(tBonesR.finger2_2_r, 1.55);
      if (tBonesR.finger2_3_r) tBonesR.finger2_3_r = qPow(tBonesR.finger2_3_r, 1.25);
      if (tBonesR.finger3_2_r) tBonesR.finger3_2_r = qPow(tBonesR.finger3_2_r, 1.35);
      out.torque_handle = {
        l: baseSmall.l,
        r: { bones: tBonesR, socket: baseSmall.r.socket }
      };

      if (poses.inspect_pinch && poses.inspect_pinch.r && poses.inspect_pinch.r.socket) {
        out.inspect_pinch = {
          l: poses.inspect_pinch.l || baseSmall.l,
          r: {
            bones: Object.assign({}, poses.inspect_pinch.r.bones),
            socket: Object.assign({}, poses.inspect_pinch.r.socket)
          }
        };
      } else {
        // Fallback precision inspection pinch if an older pose table lacks inspect_pinch.
        const iBonesR = Object.assign({}, baseSmall.r.bones);
        if (iBonesR.finger1_1_r) iBonesR.finger1_1_r = qPow(iBonesR.finger1_1_r, 0.82);
        if (iBonesR.finger1_2_r) iBonesR.finger1_2_r = qPow(iBonesR.finger1_2_r, 1.85);
        if (iBonesR.finger1_3_r) iBonesR.finger1_3_r = qPow(iBonesR.finger1_3_r, 0.92);
        if (iBonesR.finger2_1_r) iBonesR.finger2_1_r = qPow(iBonesR.finger2_1_r, 0.96);
        if (iBonesR.finger2_2_r) iBonesR.finger2_2_r = qPow(iBonesR.finger2_2_r, 0.84);
        if (iBonesR.finger2_3_r) iBonesR.finger2_3_r = qPow(iBonesR.finger2_3_r, 0.62);
        if (iBonesR.finger4_1_r) iBonesR.finger4_1_r = qPow(iBonesR.finger4_1_r, 0.95);
        if (iBonesR.finger4_2_r) iBonesR.finger4_2_r = qPow(iBonesR.finger4_2_r, 0.72);
        if (iBonesR.finger4_3_r) iBonesR.finger4_3_r = qPow(iBonesR.finger4_3_r, 0.65);
        if (iBonesR.finger5_1_r) iBonesR.finger5_1_r = qPow(iBonesR.finger5_1_r, 0.85);
        if (iBonesR.finger5_2_r) iBonesR.finger5_2_r = qPow(iBonesR.finger5_2_r, 0.72);
        if (iBonesR.finger5_3_r) iBonesR.finger5_3_r = qPow(iBonesR.finger5_3_r, 0.65);
        const pinchRefSocket = (poses.pinch && poses.pinch.r && poses.pinch.r.socket) || baseSmall.r.socket;
        out.inspect_pinch = {
          l: (poses.pinch && poses.pinch.l) || baseSmall.l,
          r: {
            bones: iBonesR,
            socket: { pos: [0.005, -0.091, 0.094], quat: pinchRefSocket.quat.slice(), radius: 0.0095 }
          }
        };
      }

      if (poses.bolt_pinch && poses.bolt_pinch.r && poses.bolt_pinch.r.socket) {
        out.bolt_pinch = {
          l: poses.bolt_pinch.l || baseSmall.l,
          r: {
            bones: Object.assign({}, poses.bolt_pinch.r.bones),
            socket: Object.assign({}, poses.bolt_pinch.r.socket)
          }
        };
      } else {
        const bBonesR = Object.assign({}, baseSmall.r.bones);
        if (bBonesR.finger1_1_r) bBonesR.finger1_1_r = qPow(bBonesR.finger1_1_r, 0.86);
        if (bBonesR.finger1_2_r) bBonesR.finger1_2_r = qPow(bBonesR.finger1_2_r, 2.30);
        if (bBonesR.finger1_3_r) bBonesR.finger1_3_r = qPow(bBonesR.finger1_3_r, 0.84);
        const pinchRefSocket = (poses.pinch && poses.pinch.r && poses.pinch.r.socket) || baseSmall.r.socket;
        out.bolt_pinch = {
          l: (poses.pinch && poses.pinch.l) || baseSmall.l,
          r: {
            bones: bBonesR,
            socket: { pos: [-0.001, -0.088, 0.085], quat: pinchRefSocket.quat.slice(), radius: 0.006 }
          }
        };
      }
    }
    if (poses.phone_cradle && poses.phone_cradle.l && poses.phone_cradle.l.socket) {
      out.phone_cradle = {
        l: {
          bones: Object.assign({}, poses.phone_cradle.l.bones),
          socket: Object.assign({}, poses.phone_cradle.l.socket)
        },
        r: poses.phone_cradle.r || (baseSmall && baseSmall.r)
      };
    } else if (baseSmall && baseSmall.l) {
      const pBonesL = Object.assign({}, baseSmall.l.bones);
      if (pBonesL.finger1_1_l) pBonesL.finger1_1_l = qPow(pBonesL.finger1_1_l, 0.78);
      if (pBonesL.finger1_2_l) pBonesL.finger1_2_l = qPow(pBonesL.finger1_2_l, 2.25);
      if (pBonesL.finger1_3_l) pBonesL.finger1_3_l = qPow(pBonesL.finger1_3_l, 1.35);
      if (pBonesL.finger2_2_l) pBonesL.finger2_2_l = qPow(pBonesL.finger2_2_l, 1.15);
      if (pBonesL.finger2_3_l) pBonesL.finger2_3_l = qPow(pBonesL.finger2_3_l, 1.05);
      out.phone_cradle = {
        l: { bones: pBonesL, socket: baseSmall.l.socket },
        r: baseSmall.r
      };
    }
    return out;
  }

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

  // Computes subtle horizontal shoulder follow-X (and gentle forward reach lean) so reaching across
  // the assembly mat keeps forearm-to-wrist alignment anatomical instead of kinking the wrist.
  function benchShoulderLocal(s, wristPos, eye, armSpec) {
    const A = armSpec || BENCH_ARM;
    const base = s === "r" ? A.shoulder_r.slice() : mirrorPos(A.shoulder_r);
    if (!eye || !wristPos) return base;
    const rel = worldToEyeLocal(eye, wristPos);
    const followX = s === "r"
      ? clamp((rel[0] - base[0]) * 0.34, -0.16, 0.08)
      : clamp((rel[0] - base[0]) * 0.34, -0.08, 0.16);
    const reachDepth = Math.max(0, -rel[2] - 0.48);
    const followZ = -clamp(reachDepth * 0.25, 0, 0.07);
    return [base[0] + followX, base[1], base[2] + followZ];
  }

  // Bench-mode wrist target: rolls about the part's grip +X axis so the forearm axis aligns naturally
  // back toward the follow-X shoulder without over-kinking upward, then enforces the bench-plane wrist floor.
  // When an unassembled mat obstacle (e.g. Part #16) sits in front-right, chooses an ergonomic overhand roll
  // that lifts the wrist & sleeve cleanly over the obstacle while keeping the palm facing downward/left.
  function benchWristFromPart(part, grip, socket, eye, benchSurfaceY, armSpec, restAxis, side, opts) {
    const s = side === "l" ? "l" : "r";
    const A = armSpec || BENCH_ARM;
    const axisR = restAxis || (s === "l" ? mirrorPos(DEFAULT_REST_AXIS_R) : DEFAULT_REST_AXIS_R);
    const obs = s === "r" && opts && opts.obstacle ? opts.obstacle : null;
    if (obs && eye) {
      const surfY = typeof benchSurfaceY === "number" && isFinite(benchSurfaceY) ? benchSurfaceY : BENCH_SURFACE_Y;
      const minWristY = surfY + BENCH_WRIST_CLEARANCE;
      const flips = opts.allowAxisFlip ? [false, true] : [false];
      let bestScore = -1e9;
      let bestHand = null;
      for (let fi = 0; fi < flips.length; fi++) {
        const baseQ = flips[fi] ? qmul(grip.quat, [0, 1, 0, 0]) : grip.quat;
        for (let i = 0; i < 24; i++) {
          const th = (i / 24) * Math.PI * 2;
          const rollX = [Math.sin(th / 2), 0, 0, Math.cos(th / 2)];
          const cand = wristFromPart(part, { pos: grip.pos, quat: qmul(baseQ, rollX) }, socket);
          if (cand.pos[1] < minWristY) continue;
          const slv = solveBenchArm("r", cand, eye, surfY, A, opts);
          const armC = placeArm(slv.hand, slv.elbow, axisR, BENCH_MAX_WRIST_BEND_DEG);
          const dirC = vnorm(vsub(slv.elbow, slv.hand.pos));
          const rObs = segmentDistanceToBox(slv.hand.pos, vadd(slv.hand.pos, vscale(dirC, 0.48)), obs);
          const palmOut = qrot(qmul(slv.hand.quat, socket.quat), [0, 0, 1]);
          const penUp = Math.max(0, palmOut[1] - 0.15) * 180;
          const score = Math.min(rObs.minD, 0.095) * 1600 + (cand.pos[1] - surfY) * 100 - armC.bend * 1.8 - penUp;
          if (score > bestScore) {
            bestScore = score;
            bestHand = cand;
          }
        }
      }
      if (bestHand) return bestHand;
    }
    const gq = qmul(part.quat, grip.quat);
    const gp = vadd(part.pos, qrot(part.quat, grip.pos));
    const sInv = qconj(socket.quat);
    const u = vscale(qrot(sInv, axisR), -1);
    const shLocal = benchShoulderLocal(s, gp, eye, A);
    const shWorld = eye ? eyeToWorld(eye, shLocal) : [gp[0] + (s === "l" ? -0.24 : 0.24), gp[1] + 0.25, gp[2] + 0.45];
    const toSh = vnorm(vsub(shWorld, gp));
    const desiredDir = vnorm(vadd([0, 0.22, 0], toSh));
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

  // Pronated overhand/side torque-wrench wrist solver: grips squarely on the black rubber handle (y = 0.160),
  // evaluates both thumb axes (+Y and -Y) and roll angles around the handle so the palm ALWAYS faces down
  // or inward-left over the rubber handle (never palm-up, never palm-facing-camera) with lowest wrist bend.
  function wrenchWristFromPart(part, grip, socket, eye, benchSurfaceY, armSpec, restAxis) {
    const A = armSpec || BENCH_ARM;
    const axisR = restAxis || DEFAULT_REST_AXIS_R;
    const yq = eye ? eyeYawQuat(eye) : [0, 0, 0, 1];
    const yqInv = qconj(yq);
    const overhandPref = vnorm([-0.68, -0.62, -0.39]);
    const gripPos = [grip.pos[0], Math.min(grip.pos[1], 0.160), grip.pos[2]];
    let bestScore = -1e9;
    let bestHand = null;

    for (let si = 0; si < 2; si++) {
      const sign = si === 0 ? -1 : 1;
      const baseGrip = { pos: gripPos, quat: qFromTo([1, 0, 0], [0, sign, 0]) };
      for (let i = 0; i < 36; i++) {
        const th = (i / 36) * Math.PI * 2;
        const rollX = [Math.sin(th / 2), 0, 0, Math.cos(th / 2)];
        const hand = wristFromPart(part, { pos: gripPos, quat: qmul(baseGrip.quat, rollX) }, socket);
        if (typeof benchSurfaceY === "number" && isFinite(benchSurfaceY)) {
          const minWristY = benchSurfaceY + BENCH_WRIST_CLEARANCE;
          if (hand.pos[1] < minWristY) hand.pos = [hand.pos[0], minWristY, hand.pos[2]];
        }
        const solved = eye ? solveBenchArm("r", hand, eye, benchSurfaceY, A) : { hand: hand, elbow: vadd(hand.pos, [0.22, -0.05, 0.24]) };
        const arm = placeArm(solved.hand, solved.elbow, axisR);
        const palmEye = qrot(yqInv, qrot(qmul(solved.hand.quat, socket.quat), [0, 0, 1]));
        const penUp = Math.max(0, palmEye[1] - 0.04) * 180;
        const penCam = Math.max(0, palmEye[2] - 0.14) * 160;
        const penRight = Math.max(0, palmEye[0] - 0.18) * 130;
        const score = -arm.bend + vdot(palmEye, overhandPref) * 16 - penUp - penCam - penRight;
        if (score > bestScore) {
          bestScore = score;
          bestHand = solved.hand;
        }
      }
    }
    return bestHand;
  }

  // Left-hand wall-phone cradle solver: grips squarely on the middle waist of the cream handset handle
  // (well below the top earpiece speaker cup), angled naturally inward while keeping the wrist & cuff above the coiled cord.
  function phoneWristFromPart(part, grip, socket, eye, armSpec, restAxis) {
    const A = armSpec || PHONE_ARM;
    const axisL = restAxis || mirrorPos(DEFAULT_REST_AXIS_R);
    const waistGrip = {
      pos: [grip.pos[0], grip.pos[1] - 0.018, grip.pos[2] - 0.004],
      quat: grip.quat
    };
    const hand = benchWristFromPart(part, waistGrip, socket, eye, null, A, axisL, "l");
    // Gentle inward cradle tilt (~10 deg around handset +X) toward the ear/camera while preserving socket contact.
    const gripAxisW = qrot(qmul(part.quat, waistGrip.quat), [1, 0, 0]);
    const half = -0.085;
    const sn = Math.sin(half);
    const qInward = qnorm([gripAxisW[0] * sn, gripAxisW[1] * sn, gripAxisW[2] * sn, Math.cos(half)]);
    const gripWorld = vadd(hand.pos, qrot(hand.quat, socket.pos));
    const tiltedQuat = qnorm(qmul(qInward, hand.quat));
    const tiltedPos = vsub(gripWorld, qrot(tiltedQuat, socket.pos));
    return { pos: tiltedPos, quat: tiltedQuat };
  }

  // Right-hand small-component inspection solver: pins the pinch socket cleanly onto the lower barrel of the
  // inspected valve component (spring, top_half, core) with forearm aiming from lower-right, natural three-quarter
  // pinch orientation (thumb pad in front, index/middle cradling behind, ring/pinky softly tucked), and minimal wrist bend.
  function inspectWristFromPart(part, grip, socket, eye, armSpec, restAxis) {
    const A = armSpec || INSPECT_ARM;
    const axisR = restAxis || DEFAULT_REST_AXIS_R;
    const gripWorld = vadd(part.pos, qrot(part.quat, grip.pos));
    const yq = eye ? eyeYawQuat(eye) : [0, 0, 0, 1];
    const shWorld = eye ? eyeToWorld(eye, A.shoulder_r) : vadd(gripWorld, [0.22, -0.20, 0.36]);
    const poleWorld = qrot(yq, A.pole_r);
    const approxElbow = solveElbow(shWorld, gripWorld, A.upper, A.forearm, poleWorld);
    const aim = vnorm(vsub(gripWorld, approxElbow));
    const baseQ = qFromTo(axisR, aim);
    const curPalm = qrot(qmul(baseQ, socket.quat), [0, 0, 1]);
    // Natural three-quarter edge-on pinch angle so the arched thumb pad holds the front-right barrel while index/middle cradle behind.
    const wantPalm = qrot(yq, vnorm([-0.90, 0.16, 0.40]));
    const curP = vsub(curPalm, vscale(aim, vdot(curPalm, aim)));
    const wantP = vsub(wantPalm, vscale(aim, vdot(wantPalm, aim)));
    let quat = baseQ;
    if (vlen(curP) > 1e-4 && vlen(wantP) > 1e-4) {
      const cU = vnorm(curP), wU = vnorm(wantP);
      const ang = Math.atan2(vdot(aim, vcross(cU, wU)), clamp(vdot(cU, wU), -1, 1));
      const sn = Math.sin(ang / 2);
      const twist = qnorm([aim[0] * sn, aim[1] * sn, aim[2] * sn, Math.cos(ang / 2)]);
      quat = qnorm(qmul(twist, baseQ));
    }
    const pos = vsub(gripWorld, qrot(quat, socket.pos));
    return { pos: pos, quat: quat };
  }

  // Right-hand workbench bolt-pinch solver: aligns the thumb-index pinch onto the M6 flange bolt head from
  // slightly above-right so the palm and tucked fingers stay cleanly above and clear of the valve housing ribs.
  function boltPinchWristFromPart(part, grip, socket, eye, benchSurfaceY, armSpec, restAxis, opts) {
    const A = armSpec || BENCH_ARM;
    const axisR = restAxis || DEFAULT_REST_AXIS_R;
    const gripWorld = vadd(part.pos, qrot(part.quat, grip.pos));
    const yq = eye ? eyeYawQuat(eye) : [0, 0, 0, 1];
    const shLocal = benchShoulderLocal("r", gripWorld, eye, A);
    const shWorld = eye ? eyeToWorld(eye, shLocal) : vadd(gripWorld, [0.24, 0.25, 0.45]);
    const surfY = typeof benchSurfaceY === "number" && isFinite(benchSurfaceY) ? benchSurfaceY : BENCH_SURFACE_Y;
    if (shWorld[1] < surfY + BENCH_SHOULDER_CLEARANCE) shWorld[1] = surfY + BENCH_SHOULDER_CLEARANCE;
    const poleWorld = qrot(yq, A.pole_r);
    let approxElbow = solveElbow(shWorld, gripWorld, A.upper, A.forearm, poleWorld);
    if (approxElbow[1] < surfY + BENCH_ELBOW_CLEARANCE) approxElbow[1] = surfY + BENCH_ELBOW_CLEARANCE;
    if (opts && opts.obstacle) {
      approxElbow = clearBenchObstacleElbow(gripWorld, approxElbow, opts.obstacle, eye, opts.clearRadius);
    }
    const aim = vnorm(vsub(gripWorld, approxElbow));
    const baseQ = qFromTo(axisR, aim);
    const curPalm = qrot(qmul(baseQ, socket.quat), [0, 0, 1]);
    // Pronated downward-left palm so knuckles rise slightly above the bolt head and tucked fingers clear the housing ribs.
    const wantPalm = qrot(yq, vnorm([-0.74, -0.60, -0.30]));
    const curP = vsub(curPalm, vscale(aim, vdot(curPalm, aim)));
    const wantP = vsub(wantPalm, vscale(aim, vdot(wantPalm, aim)));
    let quat = baseQ;
    if (vlen(curP) > 1e-4 && vlen(wantP) > 1e-4) {
      const cU = vnorm(curP), wU = vnorm(wantP);
      const ang = Math.atan2(vdot(aim, vcross(cU, wU)), clamp(vdot(cU, wU), -1, 1));
      const sn = Math.sin(ang / 2);
      const twist = qnorm([aim[0] * sn, aim[1] * sn, aim[2] * sn, Math.cos(ang / 2)]);
      quat = qnorm(qmul(twist, baseQ));
    }
    const pos = vsub(gripWorld, qrot(quat, socket.pos));
    if (typeof benchSurfaceY === "number" && isFinite(benchSurfaceY)) {
      const minWristY = benchSurfaceY + BENCH_WRIST_CLEARANCE;
      if (pos[1] < minWristY) pos[1] = minWristY;
    }
    return { pos: pos, quat: quat };
  }

  // Symmetrical 10-and-2 steering wheel hand solver: both left (10 o'clock) and right (2 o'clock) hands
  // grip the upper rim with thumbs pointing naturally UP along the rim, knuckles outward, and neutral wrists (< 25 deg).
  // Steering sway and road/overheat micro-vibration are active ONLY while driving (zero when parked in lot).
  function carWheelHandPose(side, wheelTf, eye, poses, opts) {
    const s = side === "l" ? "l" : "r";
    const o = opts || {};
    const A = o.armSpec || CAR_ARM;
    const restAxis = o.restAxis || (s === "l" ? mirrorPos(DEFAULT_REST_AXIS_R) : DEFAULT_REST_AXIS_R);
    const driving = !!o.driving;
    const t = o.clock || 0;
    const overheat = clamp(o.overheat || 0, 0, 1);

    // Exact 10-and-2 grip points on the R = 0.188 m rim tilted 24 deg top-toward-windshield.
    const R = 0.188;
    const tilt = 24 * Math.PI / 180;
    const sway = driving ? Math.sin(t * 0.9) * 0.024 : 0;
    const ang = (s === "r" ? 26 * Math.PI / 180 : 154 * Math.PI / 180) + sway;
    const rx = R * Math.cos(ang);
    const rUp = R * Math.sin(ang);
    const bumpY = driving ? (Math.sin(t * 17.0) * 0.0014 + Math.sin(t * 31.0) * (0.0005 + 0.0011 * overheat)) : 0;
    const bumpX = driving ? Math.sin(t * 23.0) * (0.0004 + 0.0007 * overheat) : 0;
    const localPos = [rx + bumpX, rUp * Math.cos(tilt) + bumpY, -rUp * Math.sin(tilt)];

    // Both left (10 o'clock) and right (2 o'clock) tangents point symmetrically UP along the rim toward 12 o'clock.
    const tx = -Math.sin(ang);
    const tUp = Math.cos(ang);
    const rawTan = [tx, tUp * Math.cos(tilt), -tUp * Math.sin(tilt)];
    const tan = s === "r" ? vnorm(rawTan) : vnorm(vscale(rawTan, -1));
    const gripBase = { pos: localPos, quat: qFromTo([1, 0, 0], tan) };

    const poseTable = poses && (poses.wheel || poses.handle);
    const sock = poseTable[s].socket;
    const shLocal = s === "r" ? A.shoulder_r : mirrorPos(A.shoulder_r);
    const poleLocal = s === "r" ? A.pole_r : mirrorPos(A.pole_r);
    const yq = eyeYawQuat(eye);
    const shWorld = eyeToWorld(eye, shLocal);
    const poleWorld = qrot(yq, poleLocal);
    const gq = qmul(wheelTf.quat, gripBase.quat);
    const gp = vadd(wheelTf.pos, qrot(wheelTf.quat, gripBase.pos));
    const sInv = qconj(sock.quat);
    const u = vscale(qrot(sInv, restAxis), -1);

    // Iteratively roll around the rim tangent so the forearm aims cleanly at the actual driver elbow.
    let targetBack = vnorm(vsub(shWorld, gp));
    let hand = null;
    let elbow = null;
    for (let it = 0; it < 3; it++) {
      const dLocal = qrot(qconj(gq), targetBack);
      const cosTerm = u[1] * dLocal[1] + u[2] * dLocal[2];
      const sinTerm = u[1] * dLocal[2] - u[2] * dLocal[1];
      let useGrip = gripBase;
      if (Math.hypot(cosTerm, sinTerm) > 1e-4) {
        const theta = Math.atan2(sinTerm, cosTerm);
        const rollX = [Math.sin(theta / 2), 0, 0, Math.cos(theta / 2)];
        useGrip = { pos: gripBase.pos, quat: qmul(gripBase.quat, rollX) };
      }
      hand = wristFromPart(wheelTf, useGrip, sock);
      elbow = solveElbow(shWorld, hand.pos, A.upper, A.forearm, poleWorld);
      targetBack = vnorm(vsub(elbow, hand.pos));
    }
    return { pos: hand.pos, quat: hand.quat, elbow: elbow, shoulder: shWorld };
  }

  // Bench-mode arm solver with world-space clearance guards, subtle horizontal shoulder follow-X,
  // and optional standing-part obstacle avoidance (Part #16 Cover Flange) so the forearm arch glides
  // cleanly over the assembly mat without clipping standing parts.
  function solveBenchArm(s, hand, eye, benchSurfaceY, armSpec, opts) {
    const A = armSpec || BENCH_ARM;
    const surfaceY = typeof benchSurfaceY === "number" && isFinite(benchSurfaceY) ? benchSurfaceY : BENCH_SURFACE_Y;
    const minWristY = surfaceY + BENCH_WRIST_CLEARANCE;
    const minElbowY = surfaceY + BENCH_ELBOW_CLEARANCE;
    const minShoulderY = surfaceY + BENCH_SHOULDER_CLEARANCE;
    const wristPos = hand.pos[1] < minWristY ? [hand.pos[0], minWristY, hand.pos[2]] : hand.pos.slice();
    const shLocal = benchShoulderLocal(s, wristPos, eye, A);
    const poleLocal = s === "r" ? A.pole_r : mirrorPos(A.pole_r);
    const shWorld = eyeToWorld(eye, shLocal);
    if (shWorld[1] < minShoulderY) shWorld[1] = minShoulderY;
    const yq = eyeYawQuat(eye);
    let elbow = solveElbow(shWorld, wristPos, A.upper, A.forearm, qrot(yq, poleLocal));
    if (elbow[1] < minElbowY) elbow[1] = minElbowY;
    if (s === "r" && opts && opts.obstacle) {
      elbow = clearBenchObstacleElbow(wristPos, elbow, opts.obstacle, eye, opts.clearRadius);
      if (elbow[1] < minElbowY) elbow[1] = minElbowY;
    }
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
  // Optional maxBendDeg clamps anatomical wrist bend without disturbing unconstrained callers.
  function placeArm(hand, elbow, restAxis, maxBendDeg) {
    const aim = vnorm(vsub(hand.pos, elbow));
    let fore = qFromTo(restAxis, aim);
    let wrist = qmul(qconj(fore), hand.quat);
    const proj = vscale(restAxis, vdot([wrist[0], wrist[1], wrist[2]], restAxis));
    const twist = qnorm([proj[0], proj[1], proj[2], wrist[3]]);
    fore = qnorm(qmul(fore, twist));
    wrist = qnorm(qmul(qconj(twist), wrist));
    // Bend: angle between the forearm and the hand's own rest-forearm direction after the wrist rotation.
    let bend = Math.acos(Math.max(-1, Math.min(1, vdot(restAxis, qrot(wrist, restAxis))))) * 180 / Math.PI;
    if (typeof maxBendDeg === "number" && isFinite(maxBendDeg) && maxBendDeg > 0 && bend > maxBendDeg) {
      const s = Math.hypot(wrist[0], wrist[1], wrist[2]);
      if (s > 1e-6) {
        const sign = wrist[3] < 0 ? -1 : 1;
        const maxRad = maxBendDeg * Math.PI / 180;
        const half = maxRad / 2;
        const scale = Math.sin(half) / s * sign;
        wrist = qnorm([wrist[0] * scale, wrist[1] * scale, wrist[2] * scale, Math.cos(half)]);
        bend = Math.acos(Math.max(-1, Math.min(1, vdot(restAxis, qrot(wrist, restAxis))))) * 180 / Math.PI;
      }
    }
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
    const poseLib = Object.assign({}, P.poses, buildDerivedPoses(P.poses));
    const ARM = P.arm;
    const bones = {};
    const cuffEntries = [];
    const skinRimShadeUniform = { value: 0.0 };
    const skinWheelCenterViewUniform = {
      value: THREE && typeof THREE.Vector3 === "function" ? new THREE.Vector3(0, -0.25, -0.58) : { x: 0, y: -0.25, z: -0.58, set: function () {} }
    };
    const skinWheelCenterValidUniform = { value: 0.0 };
    let skinCtTex = null;
    let skinAlbedoTex = null;
    function sanitizeSkinAlbedo(srcTex) {
      if (typeof document === "undefined" || !srcTex || !srcTex.image || !THREE || !THREE.CanvasTexture) return null;
      try {
        const srcW = srcTex.image.naturalWidth || srcTex.image.width || 1024;
        const srcH = srcTex.image.naturalHeight || srcTex.image.height || 1024;
        const w = Math.min(2048, Math.max(512, srcW));
        const h = Math.min(2048, Math.max(512, srcH));
        const c = document.createElement("canvas");
        c.width = w; c.height = h;
        const g = c.getContext("2d", { willReadFrequently: true });
        if (!g) return null;
        g.drawImage(srcTex.image, 0, 0, w, h);
        const img = g.getImageData(0, 0, w, h);
        const d = img.data;
        // Preserve authentic warm working-hand midtones, subtle taupe creases and crisp fingernails while calming only hot orange spikes.
        const warmR = 160, warmG = 123, warmB = 98;
        for (let y = 0; y < h; y++) {
          for (let x = 0; x < w; x++) {
            const idx = (y * w + x) * 4;
            const r = d[idx], gg = d[idx + 1], b = d[idx + 2];
            if (r + gg + b < 24) continue;
            const rg = r - gg;
            if (rg > 38) {
              const t = clamp((rg - 38) / 34, 0, 0.42);
              d[idx] = Math.round(r + (warmR - r) * t);
              d[idx + 1] = Math.round(gg + (warmG - gg) * t);
              d[idx + 2] = Math.round(b + (warmB - b) * t);
            }
          }
        }
        g.putImageData(img, 0, 0);
        const tx = new THREE.CanvasTexture(c);
        tx.name = "fp_hands_calibrated_skin_albedo";
        tx.flipY = srcTex.flipY;
        tx.wrapS = srcTex.wrapS;
        tx.wrapT = srcTex.wrapT;
        tx.minFilter = srcTex.minFilter;
        tx.magFilter = srcTex.magFilter;
        if (srcTex.colorSpace) tx.colorSpace = srcTex.colorSpace;
        tx.needsUpdate = true;
        return tx;
      } catch (_e) {
        return null;
      }
    }
    function calibrateSkinMaterial(mat) {
      if (!mat) return;
      // Preserve tactile dorsal tendons, veins, knuckle folds, pores and calm palm creases cleanly in close-up lighting.
      if (mat.normalScale && typeof mat.normalScale.set === "function") {
        const sy = mat.normalScale.y < 0 ? -0.98 : 0.98;
        mat.normalScale.set(0.98, sy);
      }
      // Keep skin matte-satin rather than glossy plastic under overhead garage lamps.
      if (typeof mat.specularIntensity === "number" && mat.specularIntensity > 0.24) {
        mat.specularIntensity = 0.21;
      }
      if (mat.map && !skinAlbedoTex) {
        const cleaned = sanitizeSkinAlbedo(mat.map);
        if (cleaned) {
          skinAlbedoTex = cleaned;
          mat.map = cleaned;
        }
      }
      // Smooth calibrated FP-hand CT texture (R=0.094 gentle pre-integrated SSS warmth, G=0.039 zero wrist edge blowout, B=0.83 cavity).
      const hu = typeof globalThis !== "undefined" ? globalThis.EPIPHANY_HUMAN_SHADERS : null;
      if (hu && typeof hu.setSkinCtMap === "function" && THREE && typeof THREE.DataTexture === "function") {
        if (!skinCtTex) {
          const px = new Uint8Array([24, 10, 212, 255]);
          skinCtTex = new THREE.DataTexture(px, 1, 1, THREE.RGBAFormat);
          skinCtTex.name = "fp_hands_calibrated_skin_ct";
          skinCtTex.flipY = false;
          if (typeof THREE.NoColorSpace !== "undefined") skinCtTex.colorSpace = THREE.NoColorSpace;
          skinCtTex.needsUpdate = true;
        }
        hu.setSkinCtMap(mat, skinCtTex);
      }
      // Photographic soft-knee highlight shoulder, warm chromaticity retention, satin fingernail gloss recovery,
      // inner steering-rim fingertip AO grounding, and baked crease/tendon AO so close-up hands read as real macro anatomy.
      if (!mat.userData) mat.userData = {};
      if (!mat.userData.__fpSkinChromaGuard) {
        mat.userData.__fpSkinChromaGuard = true;
        const prevCompile = typeof mat.onBeforeCompile === "function" ? mat.onBeforeCompile : null;
        const prevKey = typeof mat.customProgramCacheKey === "function" ? mat.customProgramCacheKey : null;
        mat.customProgramCacheKey = function () {
          const base = prevKey ? String(prevKey.call(this) || "") : "";
          return base ? base + "|fp_skin_guard_r8" : "fp_skin_guard_r8";
        };
        mat.onBeforeCompile = function (shader, renderer) {
          if (prevCompile) prevCompile.call(this, shader, renderer);
          if (shader && shader.uniforms) {
            shader.uniforms.uFpRimShade = skinRimShadeUniform;
            shader.uniforms.uFpWheelCenterView = skinWheelCenterViewUniform;
            shader.uniforms.uFpWheelCenterValid = skinWheelCenterValidUniform;
          }
          if (shader && typeof shader.fragmentShader === "string" && shader.fragmentShader.indexOf("uFpRimShade") === -1) {
            shader.fragmentShader =
              "uniform float uFpRimShade;\n" +
              "uniform vec3 uFpWheelCenterView;\n" +
              "uniform float uFpWheelCenterValid;\n" +
              shader.fragmentShader;
          }
          if (shader && typeof shader.fragmentShader === "string" && shader.fragmentShader.indexOf("fpNailGloss") === -1) {
            shader.fragmentShader = shader.fragmentShader.replace(
              "#include <lights_fragment_begin>",
              "#include <lights_fragment_begin>\n" +
              "#ifdef USE_ROUGHNESSMAP\n" +
              "{\n" +
              "  vec3 fpOrm = texture2D(roughnessMap, vRoughnessMapUv).rgb;\n" +
              "  float fpNailGloss = 1.0 - smoothstep(0.24, 0.44, fpOrm.g);\n" +
              "  material.roughness = mix(material.roughness, 0.22, fpNailGloss * 0.92);\n" +
              "  float fpCreaseAo = mix(0.54, 1.0, fpOrm.r);\n" +
              "  float fpSkinGrain = mix(1.06, 0.88, smoothstep(0.45, 0.88, fpOrm.g) * (1.0 - fpNailGloss));\n" +
              "  float fpMicroShade = fpCreaseAo * fpSkinGrain;\n" +
              "  material.diffuseColor *= fpMicroShade;\n" +
              "  material.diffuseContribution *= fpMicroShade;\n" +
              "}\n" +
              "#endif\n"
            );
          }
          if (shader && typeof shader.fragmentShader === "string" && shader.fragmentShader.indexOf("fpHotOrange") === -1) {
            shader.fragmentShader = shader.fragmentShader.replace(
              "#include <opaque_fragment>",
              "{\n" +
              "  float fpLum = dot(outgoingLight, vec3(0.2126, 0.7152, 0.0722));\n" +
              "  float fpMaxC = max(outgoingLight.r, max(outgoingLight.g, outgoingLight.b));\n" +
              "  float fpMinC = min(outgoingLight.r, min(outgoingLight.g, outgoingLight.b));\n" +
              "  float fpSat = (fpMaxC - fpMinC) / max(fpMaxC, 0.001);\n" +
              "  float fpRbRel = (outgoingLight.r - outgoingLight.b) / max(fpMaxC, 0.001);\n" +
              "  float fpHotOrange = smoothstep(0.46, 0.82, fpSat) * smoothstep(0.36, 0.70, fpRbRel);\n" +
              "  vec3 fpWarmNeutral = vec3(fpLum * 1.11, fpLum * 0.96, fpLum * 0.83);\n" +
              "  outgoingLight = mix(outgoingLight, fpWarmNeutral, fpHotOrange * 0.42);\n" +
              "  float fpKnee = 0.130;\n" +
              "  float fpCap = 0.300;\n" +
              "  float fpExcess = max(fpLum - fpKnee, 0.0);\n" +
              "  float fpTargetLum = fpKnee + (fpCap - fpKnee) * (fpExcess / (fpExcess + (fpCap - fpKnee)));\n" +
              "  float fpScale = fpLum > 1e-4 ? (fpTargetLum / fpLum) : 1.0;\n" +
              "  outgoingLight *= fpScale;\n" +
              "  float fpComp = smoothstep(fpKnee, fpCap * 1.6, fpLum);\n" +
              "  float fpNewLum = dot(outgoingLight, vec3(0.2126, 0.7152, 0.0722));\n" +
              "  outgoingLight = max(mix(vec3(fpNewLum), outgoingLight, 1.0 + 0.08 * fpComp), vec3(0.0));\n" +
              "  float fpNailEdgeKeep = 0.0;\n" +
              "#ifdef USE_ROUGHNESSMAP\n" +
              "  vec3 fpOrmPost = texture2D(roughnessMap, vRoughnessMapUv).rgb;\n" +
              "  float fpNailPost = 1.0 - smoothstep(0.24, 0.44, fpOrmPost.g);\n" +
              "  fpNailEdgeKeep = fpNailPost;\n" +
              "  float fpPostAo = mix(0.48, 1.0, fpOrmPost.r);\n" +
              "  float fpPostGrain = mix(1.07, 0.85, smoothstep(0.44, 0.88, fpOrmPost.g) * (1.0 - fpNailPost));\n" +
              "  outgoingLight *= fpPostAo * fpPostGrain;\n" +
              "#endif\n" +
              "  vec3 fpFragView = -vViewPosition;\n" +
              "  float fpWheelRadial = length(fpFragView.xy - uFpWheelCenterView.xy);\n" +
              "  float fpWheelInner = mix(smoothstep(0.174, 0.126, abs(vViewPosition.x)), smoothstep(0.186, 0.146, fpWheelRadial), uFpWheelCenterValid);\n" +
              "  float fpWheelWrap = uFpRimShade * smoothstep(0.198, 0.162, mix(abs(vViewPosition.x), fpWheelRadial, uFpWheelCenterValid));\n" +
              "  float fpInnerRim = uFpRimShade * fpWheelInner;\n" +
              "  vec3 fpRimShadowTint = mix(vec3(0.36, 0.31, 0.28), vec3(0.56, 0.52, 0.49), fpNailEdgeKeep * 0.75);\n" +
              "  outgoingLight *= mix(vec3(1.0), vec3(0.76, 0.73, 0.70), fpWheelWrap * 0.45);\n" +
              "  outgoingLight *= mix(vec3(1.0), fpRimShadowTint, fpInnerRim);\n" +
              "}\n#include <opaque_fragment>"
            );
          }
        };
      }
      mat.needsUpdate = true;
    }
    cfg.hands.traverse(function (o) {
      if (o.isBone) bones[o.name] = o;
      if (o.isMesh) {
        o.frustumCulled = false;
        // Receive room and sun shadows so interior walls block the dawn sun on the hands and sleeves.
        o.receiveShadow = true;
        const mName = o.material && o.material.name ? o.material.name : "";
        if ((/cuff/i.test(o.name || "") || /cuff|shirt/i.test(mName)) && !/button/i.test(mName)) {
          const mat = o.material || null;
          cuffEntries.push({
            mesh: o,
            mat: mat,
            baseMap: mat ? mat.map || null : null,
            baseRoughness: mat && typeof mat.roughness === "number" ? mat.roughness : 0.86
          });
        } else if (/skin|flesh/i.test(mName)) {
          calibrateSkinMaterial(o.material);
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
    let cachedMatCenter = null;
    let benchBox = null;
    let part16Box = null;
    let cachedPart16Obj = null;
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
            if (typeof benchBox.getCenter === "function") {
              const mc = benchBox.getCenter(new THREE.Vector3());
              cachedMatCenter = [mc.x, cachedBenchSurfaceY, mc.z];
            }
            return cachedBenchSurfaceY;
          }
        }
      }
      return BENCH_SURFACE_Y;
    }

    function findBenchPart16() {
      if (cachedPart16Obj && cachedPart16Obj.parent) return cachedPart16Obj;
      if (!cfg.scene || !THREE || typeof THREE.Box3 !== "function") return null;
      const tmpBox = new THREE.Box3();
      let best = null;
      let bestScore = -1e9;
      const consider = function (o) {
        if (!o || o.visible === false) return;
        const isP16 = (o.userData && o.userData.partIdx === 16) || o.name === "part_16";
        if (!isP16) return;
        tmpBox.setFromObject(o);
        if (tmpBox.isEmpty()) return;
        const h = tmpBox.max.y - tmpBox.min.y;
        // Full-scale workbench Cover Flange #16 is ~0.115 m tall; scaled dyno/shipping replicas are <= 0.068 m.
        if (h < 0.085) return;
        let score = h * 100 + (o.userData && o.userData.partIdx === 16 ? 20 : 0);
        if (cachedMatCenter) {
          const cx = 0.5 * (tmpBox.min.x + tmpBox.max.x);
          const cz = 0.5 * (tmpBox.min.z + tmpBox.max.z);
          score -= Math.hypot(cx - cachedMatCenter[0], cz - cachedMatCenter[2]) * 10;
        }
        if (score > bestScore) {
          bestScore = score;
          best = o;
        }
      };
      if (typeof cfg.scene.traverse === "function") {
        cfg.scene.traverse(consider);
      } else if (typeof cfg.scene.getObjectByName === "function") {
        consider(cfg.scene.getObjectByName("part_16"));
      }
      cachedPart16Obj = best;
      return best;
    }

    function getPart16Obstacle(benchSurfaceY, held) {
      if (!isPart16OnMat(cfg, typeof globalThis !== "undefined" ? globalThis : null, held)) return null;
      if (cfg.scene && THREE && typeof THREE.Box3 === "function") {
        const p16 = findBenchPart16();
        if (p16 && p16.visible !== false) {
          if (!part16Box) part16Box = new THREE.Box3();
          part16Box.setFromObject(p16);
          if (!part16Box.isEmpty() && isFinite(part16Box.max.y) && part16Box.max.y > benchSurfaceY + 0.05 && part16Box.max.y < benchSurfaceY + 0.25) {
            return {
              min: [part16Box.min.x, part16Box.min.y, part16Box.min.z],
              max: [part16Box.max.x, part16Box.max.y, part16Box.max.z]
            };
          }
        }
      }
      const mc = cachedMatCenter ? [cachedMatCenter[0], benchSurfaceY, cachedMatCenter[2]] : [0, benchSurfaceY, -2.48];
      return defaultPart16Box(mc);
    }

    function poseSide(s, hand, grip, eye, armSpec, benchSurfaceY, maxBendDeg, benchOpts) {
      const sd = sides[s];
      const A = armSpec || ARM;
      let poseHand = hand;
      let elbow;
      if (typeof benchSurfaceY === "number" && isFinite(benchSurfaceY)) {
        const solved = solveBenchArm(s, hand, eye, benchSurfaceY, A, benchOpts);
        poseHand = solved.hand;
        elbow = solved.elbow;
      } else {
        const sh = s === "r" ? A.shoulder_r : mirrorPos(A.shoulder_r);
        const pole = s === "r" ? A.pole_r : mirrorPos(A.pole_r);
        const yq = yawQuat(eye);
        elbow = hand.elbow || solveElbow(toWorld(eye, sh), hand.pos, A.upper, A.forearm, qrot(yq, pole));
      }
      let arm = placeArm(poseHand, elbow, sd.restAxis, maxBendDeg);
      let finalWristPos = poseHand.pos;
      if (hand.socketPos && typeof maxBendDeg === "number" && isFinite(maxBendDeg)) {
        // Re-pin the grip socket to its exact world anchor when wrist bend is clamped so fingers never drift off handles.
        const gripWorld = vadd(poseHand.pos, qrot(poseHand.quat, hand.socketPos));
        let clampedHandQuat = qnorm(qmul(arm.fore, arm.wrist));
        finalWristPos = vsub(gripWorld, qrot(clampedHandQuat, hand.socketPos));
        if (typeof benchSurfaceY === "number" && isFinite(benchSurfaceY)) {
          const minWristY = benchSurfaceY + BENCH_WRIST_CLEARANCE;
          if (finalWristPos[1] < minWristY) finalWristPos = [finalWristPos[0], minWristY, finalWristPos[2]];
          if (s === "r" && benchOpts && benchOpts.obstacle) {
            const refinedElbow = clearBenchObstacleElbow(finalWristPos, elbow, benchOpts.obstacle, eye, benchOpts.clearRadius);
            if (refinedElbow[1] < benchSurfaceY + BENCH_ELBOW_CLEARANCE) refinedElbow[1] = benchSurfaceY + BENCH_ELBOW_CLEARANCE;
            arm = placeArm(poseHand, refinedElbow, sd.restAxis, maxBendDeg);
            clampedHandQuat = qnorm(qmul(arm.fore, arm.wrist));
            finalWristPos = vsub(gripWorld, qrot(clampedHandQuat, hand.socketPos));
            if (finalWristPos[1] < minWristY) finalWristPos = [finalWristPos[0], minWristY, finalWristPos[2]];
          }
        }
      }
      const fb = bones["forearm_" + s];
      fb.quaternion.fromArray(arm.fore);
      fb.position.fromArray(vsub(vsub(finalWristPos, qrot(arm.fore, sd.wristOffset)), sd.forearmParent));
      bones["wrist_" + s].quaternion.fromArray(arm.wrist);
      const poseEntry = poseLib[grip] || poseLib.handle || P.poses.relaxed;
      if (sd.grip !== grip) { sd.blend.set(poseEntry[s].bones); sd.grip = grip; }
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
    let prevWheelPos = null;
    let wheelMovingSmooth = 0;
    function findNearestSteeringWheel(eye) {
      if (!cfg.scene || typeof cfg.scene.traverse !== "function") return null;
      let best = null, bestD2 = STEERING_WHEEL_MAX_DIST * STEERING_WHEEL_MAX_DIST;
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

    function detectCarDriveMotion(wheelPos, dt) {
      let driving = false;
      let overheat = 0;
      if (typeof cfg.driving === "function") {
        driving = !!cfg.driving();
      } else {
        const epi = typeof globalThis !== "undefined" ? globalThis.__EPIPHANY__ : null;
        const pView = epi && epi.prologue && typeof epi.prologue.view === "function" ? epi.prologue.view() : null;
        if (pView) {
          if (pView.phase === "drive" && typeof pView.drive === "number") {
            driving = pView.drive > 0 && pView.drive < 19.5;
            overheat = clamp((pView.drive - 10) / 8, 0, 1);
          } else if (pView.phase === "lot") {
            driving = false;
            overheat = 0;
          }
        }
        if (!pView && prevWheelPos && dt > 1e-4) {
          const speed = Math.hypot(wheelPos[0] - prevWheelPos[0], wheelPos[2] - prevWheelPos[2]) / dt;
          if (speed > 0.15) driving = true;
        }
      }
      prevWheelPos = wheelPos.slice();
      const target = driving ? 1 : 0;
      const rate = driving ? 6 : 12;
      wheelMovingSmooth += (target - wheelMovingSmooth) * (1 - Math.exp(-Math.max(0, dt) * rate));
      if (wheelMovingSmooth < 0.01) wheelMovingSmooth = 0;
      return { driving: driving && wheelMovingSmooth > 0.05, overheat: overheat };
    }

    function carWheelHand(s, eye, wheel, driveState) {
      if (wheel) {
        wheel.updateWorldMatrix(true, false);
        wheel.getWorldPosition(_wp);
        wheel.getWorldQuaternion(_wq);
        const partTf = { pos: _wp.toArray(), quat: _wq.toArray() };
        return carWheelHandPose(s, partTf, eye, poseLib, {
          armSpec: CAR_ARM,
          restAxis: sides[s].restAxis,
          driving: driveState && driveState.driving,
          overheat: driveState ? driveState.overheat : 0,
          clock: wheelClock
        });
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
    function heldTargetPose(h, eye, benchSurfaceY, armSpec, benchOpts) {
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
      const isWrench = h.kind === "wrench" || h.kind === "torque";
      const isPhone = h.kind === "phone";
      const isInspect = h.kind === "inspect";
      const isBenchPinch = useBench && h.hand === "pinch" && h.kind !== "vise";
      const gripName = isWrench && poseLib.torque_handle
        ? "torque_handle"
        : (isPhone && poseLib.phone_cradle
          ? "phone_cradle"
          : (isInspect && poseLib.inspect_pinch
            ? "inspect_pinch"
            : (isBenchPinch && poseLib.bolt_pinch
              ? "bolt_pinch"
              : (poseLib[h.hand] ? h.hand : "pinch"))));
      const sock = poseLib[gripName][side].socket;
      const partTf = { pos: _p.toArray(), quat: _q.toArray() };
      const gripTf = { pos: h.grip.pos.toArray(), quat: h.grip.quat.toArray() };
      const sockTf = { pos: sock.pos, quat: sock.quat };
      let hand;
      if (isWrench) {
        hand = wrenchWristFromPart(partTf, gripTf, sockTf, eye, useBench ? benchSurfaceY : null, armSpec || BENCH_ARM, sides[side].restAxis);
      } else if (isPhone) {
        hand = phoneWristFromPart(partTf, gripTf, sockTf, eye, armSpec || PHONE_ARM, sides[side].restAxis);
      } else if (isInspect) {
        hand = inspectWristFromPart(partTf, gripTf, sockTf, eye, armSpec || INSPECT_ARM, sides[side].restAxis);
      } else if (isBenchPinch && side === "r") {
        hand = boltPinchWristFromPart(partTf, gripTf, sockTf, eye, benchSurfaceY, armSpec || BENCH_ARM, sides[side].restAxis, benchOpts);
      } else if (h.kind === "saw") {
        // Exact anatomical pistol-grip placement with tactile Beat 10 sawing recoil & wrist follow-through.
        let sawGripUse = gripTf;
        if (h.sawing) {
          const stroke = clamp(h.sawStroke || 0, -1, 1);
          const phase = clamp(h.sawPhase || 0, -1, 1);
          const recoilPitch = stroke * 0.085 + phase * 0.032;
          const recoilRoll = stroke * 0.045;
          const qRecoil = qnorm(qmul(qRollZ(recoilPitch), qPitchX(recoilRoll)));
          sawGripUse = {
            pos: [gripTf.pos[0] - stroke * 0.0055, gripTf.pos[1] - Math.abs(stroke) * 0.0025, gripTf.pos[2]],
            quat: qmul(gripTf.quat, qRecoil)
          };
        }
        hand = wristFromPart(partTf, sawGripUse, sockTf);
        if (useBench) {
          const minWristY = benchSurfaceY + BENCH_WRIST_CLEARANCE;
          if (hand.pos[1] < minWristY) hand.pos = [hand.pos[0], minWristY, hand.pos[2]];
        }
      } else if (useBench) {
        const allowAxisFlip = h.hand === "bottle" || h.hand === "pen";
        const useOpts = benchOpts && benchOpts.obstacle
          ? Object.assign({ allowAxisFlip: allowAxisFlip }, benchOpts)
          : benchOpts;
        hand = benchWristFromPart(partTf, gripTf, sockTf, eye, benchSurfaceY, armSpec || BENCH_ARM, sides[side].restAxis, side, useOpts);
      } else {
        hand = wristFromPart(partTf, gripTf, sockTf);
      }
      return { pos: hand.pos, quat: hand.quat, grip: gripName, side: side, socketPos: sock.pos };
    }

    function shouldRetractBench() {
      return shouldRetractWorkbenchHands(cfg, typeof globalThis !== "undefined" ? globalThis : null);
    }

    function update(dt) {
      const on = cfg.active();
      cfg.hands.visible = on;
      if (!on) {
        skinRimShadeUniform.value = 0.0;
        skinWheelCenterValidUniform.value = 0.0;
        return;
      }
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
        skinRimShadeUniform.value = 0.0;
        skinWheelCenterValidUniform.value = 0.0;
        const benchSurfaceY = getBenchSurfaceY();
        const part16Obs = getPart16Obstacle(benchSurfaceY, h);
        const benchOpts = part16Obs ? { obstacle: part16Obs, clearRadius: BENCH_PART16_CLEAR_RADIUS } : null;
        const restR = benchRestHand("r", eye);
        const retract = shouldRetractBench();
        if (retract) {
          benchReach = Math.max(0, benchReach - benchReach * (1 - Math.exp(-stepDt * 18)));
          if (benchReach <= 0.02) {
            benchReach = 0;
            lastBenchHand = null;
            poseSide("r", restR, "relaxed", eye, BENCH_ARM, null);
            poseSide("l", benchRestHand("l", eye), "relaxed", eye, BENCH_ARM, null);
            cfg.hands.visible = false;
            return;
          }
          const retractHand = lastBenchHand ? {
            pos: vlerp(restR.pos, lastBenchHand.pos, benchReach),
            quat: qslerp(restR.quat, lastBenchHand.quat, benchReach)
          } : restR;
          poseSide("r", retractHand, benchReach > 0.35 ? lastBenchGrip : "relaxed", eye, BENCH_ARM, benchSurfaceY, BENCH_MAX_WRIST_BEND_DEG, benchOpts);
          poseSide("l", benchRestHand("l", eye), "relaxed", eye, BENCH_ARM, null);
          return;
        }
        if (h && (poseLib[h.hand] || h.kind === "wrench" || h.kind === "torque")) {
          const target = heldTargetPose(h, eye, benchSurfaceY, BENCH_ARM, benchOpts);
          benchReach = benchReach < 0.7 ? 0.78 : Math.min(1, benchReach + (1 - benchReach) * (1 - Math.exp(-stepDt * 22)));
          if (benchReach > 0.995) benchReach = 1;
          lastBenchHand = { pos: target.pos, quat: target.quat };
          lastBenchGrip = target.grip;
          const hand = benchReach >= 1 ? target : {
            pos: vlerp(restR.pos, target.pos, benchReach),
            quat: qslerp(restR.quat, target.quat, benchReach),
            socketPos: target.socketPos
          };
          poseSide("r", hand, target.grip, eye, BENCH_ARM, benchSurfaceY, BENCH_MAX_WRIST_BEND_DEG, benchOpts);
        } else {
          benchReach = Math.max(0, benchReach - benchReach * (1 - Math.exp(-stepDt * 12)));
          if (benchReach < 0.01) { benchReach = 0; lastBenchHand = null; }
          const hand = lastBenchHand && benchReach > 0 ? {
            pos: vlerp(restR.pos, lastBenchHand.pos, benchReach),
            quat: qslerp(restR.quat, lastBenchHand.quat, benchReach)
          } : restR;
          poseSide("r", hand, benchReach > 0.35 ? lastBenchGrip : "relaxed", eye, BENCH_ARM, benchReach > 0 ? benchSurfaceY : null, BENCH_MAX_WRIST_BEND_DEG, benchReach > 0 ? benchOpts : null);
        }
        poseSide("l", benchRestHand("l", eye), "relaxed", eye, BENCH_ARM, null);
        return;
      }
      benchReach = 0;
      lastBenchHand = null;
      if (h && poseLib[h.hand]) {
        skinRimShadeUniform.value = 0.0;
        skinWheelCenterValidUniform.value = 0.0;
        const isSaw = h.kind === "saw";
        const isPhone = h.kind === "phone";
        const isInspect = h.kind === "inspect";
        const armUse = isPhone ? PHONE_ARM : (isInspect ? INSPECT_ARM : (isSaw ? BENCH_ARM : ARM));
        const surfY = isSaw ? getBenchSurfaceY() : null;
        const target = heldTargetPose(h, eye, surfY, armUse);
        const side = target.side;
        const other = side === "l" ? "r" : "l";
        const maxBend = isPhone ? PHONE_MAX_WRIST_BEND_DEG : ((isSaw || isInspect) ? BENCH_MAX_WRIST_BEND_DEG : undefined);
        poseSide(side, target, target.grip, eye, armUse, surfY, maxBend);
        poseSide(other, idleHand(other, eye), "relaxed", eye, ARM);
      } else if (seated === "car" || seated === true) {
        const wheel = findNearestSteeringWheel(eye);
        if (wheel) {
          skinRimShadeUniform.value = 1.0;
          wheel.updateWorldMatrix(true, false);
          wheel.getWorldPosition(_wp);
          if (cfg.camera && cfg.camera.matrixWorldInverse && typeof _wp.applyMatrix4 === "function" && skinWheelCenterViewUniform.value && typeof skinWheelCenterViewUniform.value.copy === "function") {
            if (typeof cfg.camera.updateMatrixWorld === "function") cfg.camera.updateMatrixWorld();
            skinWheelCenterViewUniform.value.copy(_wp).applyMatrix4(cfg.camera.matrixWorldInverse);
            skinWheelCenterValidUniform.value = 1.0;
          } else {
            skinWheelCenterValidUniform.value = 0.0;
          }
          const driveState = detectCarDriveMotion(_wp.toArray(), stepDt);
          poseSide("r", carWheelHand("r", eye, wheel, driveState), CAR_WHEEL_R.grip, eye, CAR_ARM, null, CAR_MAX_WRIST_BEND_DEG);
          poseSide("l", carWheelHand("l", eye, wheel, driveState), CAR_WHEEL_R.grip, eye, CAR_ARM, null, CAR_MAX_WRIST_BEND_DEG);
        } else {
          skinRimShadeUniform.value = 0.0;
          skinWheelCenterValidUniform.value = 0.0;
          prevWheelPos = null;
          wheelMovingSmooth = 0;
          poseSide("r", idleHand("r", eye), "relaxed", eye, ARM);
          poseSide("l", idleHand("l", eye), "relaxed", eye, ARM);
        }
      } else {
        skinRimShadeUniform.value = 0.0;
        skinWheelCenterValidUniform.value = 0.0;
        prevWheelPos = null;
        wheelMovingSmooth = 0;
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
      if (skinCtTex && typeof skinCtTex.dispose === "function") {
        skinCtTex.dispose();
        skinCtTex = null;
      }
      if (skinAlbedoTex && typeof skinAlbedoTex.dispose === "function") {
        skinAlbedoTex.dispose();
        skinAlbedoTex = null;
      }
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
    BENCH_PART16_CLEAR_RADIUS: BENCH_PART16_CLEAR_RADIUS,
    BENCH_PART16_MAT_OFFSET: BENCH_PART16_MAT_OFFSET,
    BENCH_MAX_WRIST_BEND_DEG: BENCH_MAX_WRIST_BEND_DEG,
    CAR_MAX_WRIST_BEND_DEG: CAR_MAX_WRIST_BEND_DEG,
    PHONE_MAX_WRIST_BEND_DEG: PHONE_MAX_WRIST_BEND_DEG,
    STEERING_WHEEL_MAX_DIST: STEERING_WHEEL_MAX_DIST,
    PHONE_WRIST_LIFT_Y: PHONE_WRIST_LIFT_Y,
    BENCH_ARM: BENCH_ARM,
    CAR_ARM: CAR_ARM,
    PHONE_ARM: PHONE_ARM,
    INSPECT_ARM: INSPECT_ARM,
    IDLE_SIDE_R: IDLE_SIDE_R,
    BENCH_REST_R: BENCH_REST_R,
    CAR_WHEEL_R: CAR_WHEEL_R,
    SLEEVE_STYLES: SLEEVE_STYLES,
    sleeveStyleForState: sleeveStyleForState,
    shouldRetractWorkbenchHands: shouldRetractWorkbenchHands,
    isPart16OnMat: isPart16OnMat,
    defaultPart16Box: defaultPart16Box,
    segmentDistanceToBox: segmentDistanceToBox,
    clearBenchObstacleElbow: clearBenchObstacleElbow,
    buildDerivedPoses: buildDerivedPoses,
    qmul: qmul, qrot: qrot, qslerp: qslerp, mirrorQuat: mirrorQuat,
    wristFromPart: wristFromPart,
    benchWristFromPart: benchWristFromPart,
    wrenchWristFromPart: wrenchWristFromPart,
    phoneWristFromPart: phoneWristFromPart,
    inspectWristFromPart: inspectWristFromPart,
    boltPinchWristFromPart: boltPinchWristFromPart,
    carWheelHandPose: carWheelHandPose,
    solveElbow: solveElbow,
    solveBenchArm: solveBenchArm,
    placeArm: placeArm,
    createPoseBlend: createPoseBlend,
    createHands: createHands
  };
});
